#!/usr/bin/env python3
# written by Jurijus Pacalovas
# JPQ7 + JPQ6 COMBINED, FULL SWEEP: all 256 transformations x all 65,280 pairs
# JPQ6 ULTRAFAST Q16+4400: extreme-speed; ALWAYS core + a62 at 16 qubits AND 4400 qubits (separate)
# JPQ7: A-Z dictionaries targeting ~2_860_000 total words (110k/letter)
# -*- coding: utf-8 -*-
# JPQ6 ULTRAFAST Q16+4400 — ALWAYS core algorithms + a62@16 + a62@4400; tiny search; size protected


#   Base: PPMD_1.8 / JPQ5 (100% lossless transforms, pairs, images)
#   New:  spring radix-255 block encoder (backend id 15 + transform a257)
#   Spring never expands a block; encode then decode is identity for all inputs.
#   Build A (100% LOSSLESS): a62 QUBITS-in-blob, a61 seed signature,
#     edge-input verify sweep, a252–a255 fix, XZ varint index + 0x6B sig wrapper.
#   Build B (speed/stat reporting): KB/s + ms/KB in/out, variations/sec,
#     variations/KB, variations/KB/s, seconds per variation·KB.
#   Images: JPEG goes through Lepton when installed, otherwise the normal
#     backend tournament; PNG/BMP/etc. use the same lossless tournament.
#   + a62 quantum transform self-contained (structural hash, QUBITS in blob)
#   + a61 XML transforms seed-signed (loud failure, never silent corruption)
#   + 27-case edge-input verify sweep (auto-disable broken transforms)
#   + a256 4400-bit block sweep (1..550 B key lengths × 512 samples, never enumerated)
#   + FIX a252–a255 (_F_delta_reverse small-input identity: f = reverse)

import math, random, decimal, hashlib, base64, heapq, struct, os
import tempfile, re, sys, subprocess, importlib, time, site, shutil
import urllib.request
import multiprocessing as mp
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import xml, xml.etree.ElementTree as ET, xml.sax.saxutils as saxutils
import zipfile, io, zlib

# Windows consoles and pipes often default to cp1252; status output contains
# check marks/arrows.  Keep a redirected run from dying with UnicodeEncodeError.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try: import lxml.etree as _lxml_etree; HAS_LXML = True
except ImportError: _lxml_etree = None; HAS_LXML = False
try: import defusedxml.ElementTree as _defused_etree; HAS_DEFUSEDXML = True
except ImportError: _defused_etree = None; HAS_DEFUSEDXML = False
try: import paq
except ImportError: paq = None
try: import brotli; HAS_BROTLI = True
except ImportError: brotli = None; HAS_BROTLI = False
try: import pyppmd; HAS_PPMD = True
except ImportError: pyppmd = None; HAS_PPMD = False
try: import lepton_jpeg_python; HAS_LEPTON = True
except ImportError: lepton_jpeg_python = None; HAS_LEPTON = False
try: import numpy as _np; HAS_NUMPY = True
except ImportError: _np = None; HAS_NUMPY = False

try:
    import qiskit
    from qiskit import QuantumCircuit
    HAS_QISKIT = True
    QISKIT_VER = getattr(qiskit, "__version__", "?")
except ImportError:
    qiskit = None; QuantumCircuit = None; HAS_QISKIT = False; QISKIT_VER = None

try:
    import lzma; HAS_LZMA = True
    LF_RAW = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME,
               "nice_len": 273, "mf": lzma.MF_BT4}]
except ImportError:
    lzma = None; HAS_LZMA = False; LF_RAW = None

HAS_ZPAQ = shutil.which('zpaq') is not None
HAS_CCMX = shutil.which('ccmx') is not None
HAS_CMIX = shutil.which('cmix') is not None

# Backend switches: PAQ and ccmx are ON like JPQ6 (use only if installed). Set JPQ_ENABLE_PAQ=0 / JPQ_ENABLE_CCMX=0 to disable.
ENABLE_PAQ  = os.environ.get("JPQ_ENABLE_PAQ",  "1") != "0"
ENABLE_CCMX = os.environ.get("JPQ_ENABLE_CCMX", "1") != "0"

FAST_MODE       = os.environ.get("PPMD_FAST", "1") != "0"
# JPQ6 ULTRAFAST defaults: extreme speed path.
# Evaluating all 256 transforms + 65 280 pairs at ~1 ns each is physically
# impossible on classical hardware. This build keeps the ALWAYS-core list
# (size-protected, 100 % lossless) and reduces everything else to the absolute
# minimum so wall-clock time is typically many times faster than FAST14.
FULL_SINGLES    = os.environ.get("PPMD_FULL_SINGLES", "1") != "0"   # FULL 256 transforms ON
FULL_PAIRS      = os.environ.get("PPMD_FULL_PAIRS",   "1") != "0"   # FULL 65280 pairs ON
SKIP_SLOW       = os.environ.get("PPMD_SKIP_SLOW",    "1") != "0"
EARLY_EXIT_GAIN = float(os.environ.get("PPMD_EARLY_EXIT_GAIN", "0.30"))
EARLY_EXIT_RATIO = float(os.environ.get("PPMD_EARLY_EXIT_RATIO", "0.95"))  # exit earlier
# Ultra-fast prefix (first N singles always evaluated)
FAST_PREFIX     = max(1, min(256, int(os.environ.get("PPMD_FAST_PREFIX", "4") or "4")))
# Extra singles after the always-list (0 = none → maximum speed)
FAST_EXTRA_SINGLES = max(0, min(242, int(os.environ.get("PPMD_FAST_EXTRA_SINGLES", "0") or "0")))
# Pair sample (very small → maximum speed)
FAST_PAIR_SAMPLE   = max(0, min(65280, int(os.environ.get("PPMD_FAST_PAIR_SAMPLE", "8") or "8")))

# ═══ END JPQ6 HEADER — PAQJP 6.8 + full JPQ6 + JPQ8 + b-format follow ═══

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PAQJP 6.8 – FULLY AUTOMATIC PAQ + Zstandard Hybrid
Perfect round-trip, no manual choices ever
Author: Jurijus Pacalovas + Grok AI

LOSSLESSNESS PATCH NOTES
------------------------
* transform_05 / reverse_transform_05 : inverse rotation (rotr instead of rotl)
* transform_06 / reverse_transform_06 : reverse uses the inverse permutation
* transform_07 / 08 / 09              : PI_DIGITS rotation is local (no mutation)
* marker 255                          : reserved EXCLUSIVELY for raw passthrough
* markers 4, 11, 13, 14, 15           : filled with dynamic-XOR transforms
                                        → 255 lossless transforms + 1 raw = 256
* compress_with_best                  : every candidate is round-trip verified
* Menu option 3                       : full self-test of all 256 markers
"""

import os
import math
import random
import time
import logging
try:
    import paq                # optional (disabled by default, see ENABLE_PAQ)
except ImportError:
    paq = None
import os, sys
def _auto_import(mod, pip_name=None):
    """Import a module; if missing, pip-install it once and retry."""
    import importlib, subprocess, sys
    try:
        return importlib.import_module(mod)
    except ImportError:
        print("Installing missing package:", pip_name or mod)
        for extra in ([], ["--user"], ["--break-system-packages"]):
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--no-input",
                                       "--disable-pip-version-check"] + extra + [pip_name or mod])
                importlib.invalidate_caches()
                return importlib.import_module(mod)
            except Exception:
                continue
        raise SystemExit("Missing package '%s'. Run:  pip install %s" % (mod, pip_name or mod))

zstd = _auto_import('zstandard')   # auto-installs if missing
from typing import Optional

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.StreamHandler()])

PROGNAME = "PAQJP_6.8_AUTO"
HUFFMAN_THRESHOLD = 1024
PRIMES = [p for p in range(2, 256) if all(p % d != 0 for d in range(2, int(p**0.5)+1))]

zstd_cctx = zstd.ZstdCompressor(level=22)
zstd_dctx = zstd.ZstdDecompressor()

# ============================ DNA Table =========================
DNA_ENCODING_TABLE = {
    'AAAA':0b00000,'AAAC':0b00001,'AAAG':0b00010,'AAAT':0b00011,'AACC':0b00100,'AACG':0b00101,'AACT':0b00110,'AAGG':0b00111,
    'AAGT':0b01000,'AATT':0b01001,'ACCC':0b01010,'ACCG':0b01011,'ACCT':0b01100,'AGGG':0b01101,'AGGT':0b01110,'AGTT':0b01111,
    'CCCC':0b10000,'CCCG':0b10001,'CCCT':0b10010,'CGGG':0b10011,'CGGT':0b10100,'CGTT':0b10101,'GTTT':0b10110,'CTTT':0b10111,
    'AAAAAAAA':0b11000,'CCCCCCCC':0b11001,'GGGGGGGG':0b11010,'TTTTTTTT':0b11011,
    'A':0b11100,'C':0b11101,'G':0b11110,'T':0b11111
}
DNA_DECODING_TABLE = {v: k for k, v in DNA_ENCODING_TABLE.items()}

# ========================= Pi fallback =========================
def generate_pi_digits(n=3):
    try:
        from mpmath import mp
        mp.dps = n + 10
        return [(int(d) * 255 // 9) % 256 for d in str(mp.pi)[2:2+n]]
    except Exception:
        return [79, 17, 111]

PI_DIGITS = generate_pi_digits(3)

# ========================= Full StateTable =========================
class StateTable:
    def __init__(self):
        self.table = [[1,2,0,0],[3,5,1,0],[4,6,0,1],[7,10,2,0],[8,12,1,1],[9,13,1,1],[11,14,0,2],[15,19,3,0],
                      [16,23,2,1],[17,24,2,1],[18,25,2,1],[20,27,1,2],[21,28,1,2],[22,29,1,2],[26,30,0,3],[31,33,4,0],
                      [32,35,3,1],[32,35,3,1],[32,35,3,1],[32,35,3,1],[34,37,2,2],[34,37,2,2],[34,37,2,2],[34,37,2,2],
                      [34,37,2,2],[34,37,2,2],[36,39,1,3],[36,39,1,3],[36,39,1,3],[36,39,1,3],[38,40,0,4],[41,43,5,0],
                      [42,45,4,1],[42,45,4,1],[44,47,3,2],[44,47,3,2],[46,49,2,3],[46,49,2,3],[48,51,1,4],[48,51,1,4],
                      [50,52,0,5],[53,43,6,0],[54,57,5,1],[54,57,5,1],[56,59,4,2],[56,59,4,2],[58,61,3,3],[58,61,3,3],
                      [60,63,2,4],[60,63,2,4],[62,65,1,5],[62,65,1,5],[50,66,0,6],[67,55,7,0],[68,57,6,1],[68,57,6,1],
                      [70,73,5,2],[70,73,5,2],[72,75,4,3],[72,75,4,3],[74,77,3,4],[74,77,3,4],[76,79,2,5],[76,79,2,5],
                      [62,81,1,6],[62,81,1,6],[64,82,0,7],[83,69,8,0],[84,76,7,1],[84,76,7,1],[86,73,6,2],[86,73,6,2],
                      [44,59,5,3],[44,59,5,3],[58,61,4,4],[58,61,4,4],[60,49,3,5],[60,49,3,5],[76,89,2,6],[76,89,2,6],
                      [78,91,1,7],[78,91,1,7],[80,92,0,8],[93,69,9,0],[94,87,8,1],[94,87,8,1],[96,45,7,2],[96,45,7,2],
                      [48,99,2,7],[48,99,2,7],[88,101,1,8],[88,101,1,8],[80,102,0,9],[103,69,10,0],[104,87,9,1],[104,87,9,1],
                      [106,57,8,2],[106,57,8,2],[62,109,2,8],[62,109,2,8],[88,111,1,9],[88,111,1,9],[80,112,0,10],[113,85,11,0],
                      [114,87,10,1],[114,87,10,1],[116,57,9,2],[116,57,9,2],[62,119,2,9],[62,119,2,9],[88,121,1,10],[88,121,1,10],
                      [90,122,0,11],[123,85,12,0],[124,97,11,1],[124,97,11,1],[126,57,10,2],[126,57,10,2],[62,129,2,10],[62,129,2,10],
                      [98,131,1,11],[98,131,1,11],[90,132,0,12],[133,85,13,0],[134,97,12,1],[134,97,12,1],[136,57,11,2],[136,57,11,2],
                      [62,139,2,11],[62,139,2,11],[98,141,1,12],[98,141,1,12],[90,142,0,13],[143,95,14,0],[144,97,13,1],[144,97,13,1],
                      [68,57,12,2],[68,57,12,2],[62,81,2,12],[62,81,2,12],[98,147,1,13],[98,147,1,13],[100,148,0,14],[149,95,15,0],
                      [150,107,14,1],[150,107,14,1],[108,151,1,14],[108,151,1,14],[100,152,0,15],[153,95,16,0],[154,107,15,1],[108,155,1,15],
                      [100,156,0,16],[157,95,17,0],[158,107,16,1],[108,159,1,16],[100,160,0,17],[161,105,18,0],[162,107,17,1],[108,163,1,17],
                      [110,164,0,18],[165,105,19,0],[166,117,18,1],[118,167,1,18],[110,168,0,19],[169,105,20,0],[170,117,19,1],[118,171,1,19],
                      [110,172,0,20],[173,105,21,0],[174,117,20,1],[118,175,1,20],[110,176,0,21],[177,105,22,0],[178,117,21,1],[118,179,1,21],
                      [120,184,0,23],[185,115,24,0],[186,127,23,1],[128,187,1,23],[120,188,0,24],[189,115,25,0],[190,127,24,1],[128,191,1,24],
                      [120,192,0,25],[193,115,26,0],[194,127,25,1],[128,195,1,25],[120,196,0,26],[197,115,27,0],[198,127,26,1],[128,199,1,26],
                      [120,200,0,27],[201,115,28,0],[202,127,27,1],[128,203,1,27],[120,204,0,28],[205,115,29,0],[206,127,28,1],[128,207,1,28],
                      [120,208,0,29],[209,125,30,0],[210,127,29,1],[128,211,1,29],[130,212,0,30],[213,125,31,0],[214,137,30,1],[138,215,1,30],
                      [130,216,0,31],[217,125,32,0],[218,137,31,1],[138,219,1,31],[130,220,0,32],[221,125,33,0],[222,137,32,1],[138,223,1,32],
                      [130,224,0,33],[225,125,34,0],[226,137,33,1],[138,227,1,33],[130,228,0,34],[229,125,35,0],[230,137,34,1],[138,231,1,34],
                      [130,232,0,35],[233,125,36,0],[234,137,35,1],[138,235,1,35],[130,236,0,36],[237,125,37,0],[238,137,36,1],[138,239,1,36],
                      [130,240,0,37],[241,125,38,0],[242,137,37,1],[138,243,1,37],[130,244,0,38],[245,135,39,0],[246,137,38,1],[138,247,1,38],
                      [140,248,0,39],[249,135,40,0],[250,69,39,1],[80,251,1,39],[140,252,0,40],[249,135,41,0],[250,69,40,1],[80,251,1,40],
                      [140,252,0,41]]

# ========================= Helper functions =========================
def transform_with_prime_xor_every_3_bytes(data: bytes, repeat: int = 100) -> bytes:
    t = bytearray(data)
    for prime in PRIMES:
        xor_val = prime if prime == 2 else max(1, math.ceil(prime * 4096 / 28672))
        for _ in range(repeat):
            for i in range(0, len(t), 3):
                if i < len(t):
                    t[i] ^= xor_val
    return bytes(t)

def transform_with_pattern_chunk(data: bytes, chunk_size: int = 4) -> bytes:
    t = bytearray()
    for i in range(0, len(data), chunk_size):
        chunk = data[i:i+chunk_size]
        t.extend(b ^ 0xFF for b in chunk)
    return bytes(t)

def find_nearest_prime_around(n: int) -> int:
    o = 0
    while True:
        if n - o >= 2 and all((n-o) % d != 0 for d in range(2, int((n-o)**0.5)+1)):
            return n - o
        if n + o >= 2 and all((n+o) % d != 0 for d in range(2, int((n+o)**0.5)+1)):
            return n + o
        o += 1


# ========================= Main Class =========================
class PAQJPCompressor:
    def __init__(self):
        self.PI_DIGITS = PI_DIGITS.copy()
        self.PRIMES = PRIMES
        self.seed_tables = self._gen_seed_tables()
        self.fibonacci = self._gen_fib(100)
        self.state_table = StateTable()

    def _gen_fib(self, n):
        a, b = 0, 1
        res = [a, b]
        for _ in range(2, n):
            a, b = b, a + b
            res.append(b)
        return res

    def _gen_seed_tables(self, num=126, size=256, seed=42):
        rng = random.Random(seed)
        return [[rng.randint(5, 255) for _ in range(size)] for _ in range(num)]

    def get_seed(self, idx: int, val: int) -> int:
        if 0 <= idx < len(self.seed_tables):
            return self.seed_tables[idx][val % 256]
        return 0

    # ------------------- Genome (identity placeholder) -------------------
    def transform_genomecompress(self, data: bytes) -> bytes:
        return bytes(data)

    def reverse_transform_genomecompress(self, data: bytes) -> bytes:
        return bytes(data)

    # ------------------- Transforms -------------------
    def transform_01(self, d, r=100):
        return transform_with_prime_xor_every_3_bytes(d, r)
    def reverse_transform_01(self, d, r=100):
        return self.transform_01(d, r)

    def transform_03(self, d):
        return transform_with_pattern_chunk(d)
    def reverse_transform_03(self, d):
        return self.transform_03(d)

    def transform_04(self, d, r=100):
        t = bytearray(d)
        for _ in range(r):
            for i in range(len(t)):
                t[i] = (t[i] - (i % 256)) % 256
        return bytes(t)
    def reverse_transform_04(self, d, r=100):
        t = bytearray(d)
        for _ in range(r):
            for i in range(len(t)):
                t[i] = (t[i] + (i % 256)) % 256
        return bytes(t)

    def transform_05(self, d, s=3):
        s &= 7
        t = bytearray(d)
        if s == 0:
            return bytes(t)
        for i in range(len(t)):
            t[i] = ((t[i] << s) | (t[i] >> (8 - s))) & 0xFF
        return bytes(t)
    def reverse_transform_05(self, d, s=3):
        s &= 7
        t = bytearray(d)
        if s == 0:
            return bytes(t)
        for i in range(len(t)):
            t[i] = ((t[i] >> s) | (t[i] << (8 - s))) & 0xFF
        return bytes(t)

    def _perm_from_seed(self, sd):
        rng = random.Random(sd)
        sub = list(range(256))
        rng.shuffle(sub)
        return sub

    def transform_06(self, d, sd=42):
        sub = self._perm_from_seed(sd)
        return bytes(sub[b] for b in d)
    def reverse_transform_06(self, d, sd=42):
        sub = self._perm_from_seed(sd)
        inv = [0] * 256
        for i, v in enumerate(sub):
            inv[v] = i
        return bytes(inv[b] for b in d)

    def _rotated_pi(self, length):
        sh = length % len(self.PI_DIGITS)
        return self.PI_DIGITS[sh:] + self.PI_DIGITS[:sh]

    def transform_07(self, d, r=100):
        t = bytearray(d)
        pi = self._rotated_pi(len(d))
        sz = len(d) % 256
        for i in range(len(t)):
            t[i] ^= sz
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= pi[i % len(pi)]
        return bytes(t)
    def reverse_transform_07(self, d, r=100):
        return self.transform_07(d, r)

    def transform_08(self, d, r=100):
        t = bytearray(d)
        pi = self._rotated_pi(len(d))
        p = find_nearest_prime_around(len(d) % 256) & 0xFF   # fix: prime may be 257 for len%256==255
        for i in range(len(t)):
            t[i] ^= p
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= pi[i % len(pi)]
        return bytes(t)
    def reverse_transform_08(self, d, r=100):
        return self.transform_08(d, r)

    def transform_09(self, d, r=100):
        t = bytearray(d)
        pi = self._rotated_pi(len(d))
        p = find_nearest_prime_around(len(d) % 256) & 0xFF   # fix: prime may be 257 for len%256==255
        seed = self.get_seed(len(d) % len(self.seed_tables), len(d))
        for i in range(len(t)):
            t[i] ^= p ^ seed
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= pi[i % len(pi)] ^ (i % 256)
        return bytes(t)
    def reverse_transform_09(self, d, r=100):
        return self.transform_09(d, r)

    def transform_10(self, d, r=100):
        cnt = sum(1 for i in range(len(d) - 1) if d[i:i+2] == b'X1')
        n = (((cnt * 2) + 1) // 3) * 3 % 256
        t = bytearray(d)
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= n
        return bytes([n]) + bytes(t)
    def reverse_transform_10(self, d, r=100):
        if len(d) < 1:
            return b''
        n = d[0]
        t = bytearray(d[1:])
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= n
        return bytes(t)

    def transform_12(self, d, r=100):
        t = bytearray(d)
        for _ in range(r):
            for i in range(len(t)):
                t[i] ^= self.fibonacci[i % len(self.fibonacci)] % 256
        return bytes(t)
    def reverse_transform_12(self, d, r=100):
        return self.transform_12(d, r)

    def _dynamic_transform(self, n: int):
        def tf(data: bytes, r=100):
            if not data:
                return b''
            seed = self.get_seed(n % len(self.seed_tables), len(data))
            t = bytearray(data)
            for i in range(len(t)):
                t[i] ^= seed
            return bytes(t)
        return tf, tf

    # ------------------- Single source of truth for markers -------------------
    def _build_transform_map(self):
        m = {
            0:  (self.transform_genomecompress,   self.reverse_transform_genomecompress),
            1:  (self.transform_04,               self.reverse_transform_04),
            2:  (self.transform_01,               self.reverse_transform_01),
            3:  (self.transform_03,               self.reverse_transform_03),
            5:  (self.transform_05,               self.reverse_transform_05),
            6:  (self.transform_06,               self.reverse_transform_06),
            7:  (self.transform_07,               self.reverse_transform_07),
            8:  (self.transform_08,               self.reverse_transform_08),
            9:  (self.transform_09,               self.reverse_transform_09),
            10: (self.transform_10,               self.reverse_transform_10),
            12: (self.transform_12,               self.reverse_transform_12),
        }
        for i in range(255):
            if i not in m:
                m[i] = self._dynamic_transform(i)
        return m

    # ------------------- Backend -------------------
    def _compress_backend(self, data: bytes) -> Optional[bytes]:
        cands = []
        try:
            if not ENABLE_PAQ:
                raise RuntimeError('paq disabled')
            p = paq.compress(data)
            if p is not None:
                cands.append(('P', p))
        except Exception:
            pass
        try:
            z = zstd_cctx.compress(data)
            cands.append(('Z', z))
        except Exception:
            pass
        if not cands:
            return None
        winner = min(cands, key=lambda x: len(x[1]))
        return bytes([0x50 if winner[0] == 'P' else 0x5A]) + winner[1]

    def _decompress_backend(self, data: bytes) -> Optional[bytes]:
        if len(data) < 1:
            return None
        eng = data[0]
        pl = data[1:]
        if eng == 0x50:
            try:
                return paq.decompress(pl)
            except Exception:
                return None
        if eng == 0x5A:
            try:
                return zstd_dctx.decompress(pl)
            except Exception:
                return None
        return None

    # ------------------- Compression (round-trip verified) -------------------
    def compress_with_best(self, data: bytes) -> bytes:
        if not data:
            return bytes([255])

        transform_map = self._build_transform_map()

        best_size = float('inf')
        best_payload = None
        best_marker = 0

        for marker in sorted(transform_map.keys()):
            fwd, rev = transform_map[marker]
            try:
                t_data = fwd(data)
                if t_data is None:
                    continue
                c_data = self._compress_backend(t_data)
                if c_data is None:
                    continue
                rt = self._decompress_backend(c_data)
                if rt is None:
                    continue
                if rev(rt) != data:
                    continue
                if len(c_data) < best_size:
                    best_size = len(c_data)
                    best_payload = c_data
                    best_marker = marker
            except Exception:
                continue

        if best_payload is None:
            return bytes([255]) + data

        return bytes([best_marker]) + best_payload

    def decompress_with_best(self, data: bytes):
        if len(data) < 1:
            return None, None
        marker = data[0]
        payload = data[1:]

        if marker == 255:
            return payload, 255

        transform_map = self._build_transform_map()
        if marker not in transform_map:
            return None, None
        _, rev = transform_map[marker]

        backend = self._decompress_backend(payload)
        if backend is None:
            return None, None

        try:
            return rev(backend), marker
        except Exception:
            return None, None

    # ------------------- Self-test -------------------
    def self_test(self) -> bool:
        print("\n" + "=" * 72)
        print("  PAQJP 6.8 SELF-TEST — 256 transformations losslessness verification")
        print("=" * 72)

        transform_map = self._build_transform_map()
        auto_filled = [4, 11, 13, 14, 15]

        # Phase 1
        print("\n[Phase 1] Direct forward → reverse round-trip on all 255 transforms")
        sizes = [0, 1, 2, 3, 5, 16, 64, 256, 1024]
        test_data = {}
        for size in sizes:
            rng = random.Random(1000 + size)
            test_data[size] = bytes(rng.randrange(256) for _ in range(size))

        passed = 0
        failed_list = []
        t0 = time.time()

        for idx, marker in enumerate(sorted(transform_map.keys())):
            fwd, rev = transform_map[marker]
            marker_ok = True
            err_msg = None
            for size, data in test_data.items():
                try:
                    if rev(fwd(data)) != data:
                        marker_ok = False
                        err_msg = f"size {size}: reverse mismatch"
                        break
                except Exception as e:
                    marker_ok = False
                    err_msg = f"size {size}: {type(e).__name__}: {e}"
                    break
            if marker_ok:
                passed += 1
            else:
                failed_list.append((marker, err_msg))
            if (idx + 1) % 50 == 0:
                print(f"  ... {idx + 1:>3}/{len(transform_map)} checked  ({time.time()-t0:.1f}s)")

        dt = time.time() - t0
        failed = len(failed_list)
        print(f"\n  Phase 1 complete in {dt:.2f}s")
        print(f"  Transforms tested:  {len(transform_map)}")
        print(f"  PASSED:             {passed}")
        print(f"  FAILED:             {failed}")
        if failed_list:
            print("\n  FAILED TRANSFORMS:")
            for marker, err in failed_list:
                print(f"    marker {marker:>3}: {err}")

        # Phase 2
        print("\n[Phase 2] Marker 255 (raw passthrough)")
        raw_ok = True
        for size in (0, 1, 100, 5000):
            data = bytes((i * 7 + 13) % 256 for i in range(size))
            restored, _ = self.decompress_with_best(bytes([255]) + data)
            status = "PASS" if restored == data else "FAIL"
            if status == "FAIL":
                raw_ok = False
            print(f"  size {size:>5}: {status}")

        # Phase 3
        print("\n[Phase 3] End-to-end pipeline (compress_with_best → decompress_with_best)")
        e2e_sizes = [0, 1, 100, 1000]
        e2e_pass = 0
        e2e_fail = 0
        for idx, size in enumerate(e2e_sizes):
            rng = random.Random(3000 + size)
            data = bytes(rng.randrange(256) for _ in range(size))
            print(f"  size {size:>5} ({idx + 1}/{len(e2e_sizes)})...", end=" ", flush=True)
            try:
                blob = self.compress_with_best(data)
                restored, marker = self.decompress_with_best(blob)
                if restored == data:
                    e2e_pass += 1
                    print(f"PASS (marker {marker}, {len(data)}→{len(blob)} bytes)")
                else:
                    e2e_fail += 1
                    print(f"FAIL (marker {marker})")
            except Exception as e:
                e2e_fail += 1
                print(f"ERROR {type(e).__name__}: {e}")

        # Summary
        print("\n" + "=" * 72)
        print("  FINAL RESULT")
        print("=" * 72)
        print(f"  Transforms defined:     {len(transform_map)} / 255  (+ marker 255 raw = 256 total)")
        print(f"  Transforms lossless:    {passed} / {len(transform_map)}")
        print(f"  Raw passthrough:        {'PASS' if raw_ok else 'FAIL'}")
        print(f"  End-to-end:             {e2e_pass} / {len(e2e_sizes)}")
        print(f"  Auto-filled markers:    {auto_filled} (dynamic-XOR, distinct seeds)")

        all_ok = (failed == 0 and raw_ok and e2e_fail == 0)
        if all_ok:
            print("\n  ✅ ALL 256 TRANSFORMATION MARKERS ARE 100% LOSSLESS")
            print("     255 / 255 transforms verified")
            print("       1 /   1 raw marker verified")
            print(f"       {e2e_pass} / {len(e2e_sizes)} end-to-end pipelines verified")
            return True
        else:
            print("\n  ❌ FAILURES DETECTED — see above")
            return False

    # ------------------- Public API -------------------
    def compress(self, infile: str, outfile: str):
        with open(infile, 'rb') as f:
            data = f.read()
        compressed = self.compress_with_best(data)
        with open(outfile, 'wb') as f:
            f.write(compressed)
        ratio = (1 - len(compressed) / len(data)) * 100 if data else 0
        print(f"Compressed {len(data)} → {len(compressed)} bytes ({ratio:.2f}% saved) → {outfile}")

    def decompress(self, infile: str, outfile: str):
        with open(infile, 'rb') as f:
            data = f.read()
        original, _ = self.decompress_with_best(data)
        if original is None:
            print("Decompression failed!")
            return
        with open(outfile, 'wb') as f:
            f.write(original)
        print(f"Decompressed → {outfile}")


# ========================= Main =========================
def main():
    print(f"{PROGNAME} – Fully Automatic PAQ + Zstandard")
    print("by Jurijus Pacalovas\n")
    c = PAQJPCompressor()
    ch = input("1) Compress   2) Decompress   3) Self-test all 256 transformations\n> ").strip()
    if ch == "1":
        i = input("Input file: ").strip()
        o = input("Output file (.pjp): ").strip() or i + ".pjp"
        c.compress(i, o)
    elif ch == "2":
        i = input("Compressed file: ").strip()
        o = input("Output file: ").strip()
        c.decompress(i, o)
    elif ch == "3":
        ok = c.self_test()
        print("\n" + ("Self-test PASSED ✅" if ok else "Self-test FAILED ❌"))

# (JPQ6 header block removed here: identical copy is at the top of this file)
# Keep only this many best candidates for final verify


A256_MODE        = os.environ.get("PPMD_A256_MODE", "blocksweep4400").lower()
A256_ALLOW_FULL  = os.environ.get("PPMD_A256_ALLOW_FULL", "0") == "1"
if A256_MODE in ("exhaustive", "repeat32") and not A256_ALLOW_FULL:
    A256_MODE = "blocksweep4400"      # never enumerate all 2^4400 variations
A256_EXHAUSTIVE  = (A256_MODE == "exhaustive")
A256_LIMIT       = int(os.environ.get("PPMD_A256_LIMIT", "0") or "0")
A256_START       = int(os.environ.get("PPMD_A256_START", "0") or "0")
A256_PROGRESS    = max(1, int(os.environ.get("PPMD_A256_PROGRESS", "1000000") or "1000000"))
A256_CKPT        = max(1, int(os.environ.get("PPMD_A256_CKPT", "10000000") or "10000000"))
A256_KEY_BITS    = 4400
A256_KEY_BYTES   = A256_KEY_BITS // 8          # 550 bytes = the 4400-bit key space
A256_BLOCK_MAX   = max(1, min(550, int(os.environ.get("PPMD_A256_BLOCK_MAX", "128") or "128")))
A256_BLOCK_CANDIDATES = max(2, min(4096, int(os.environ.get("PPMD_A256_BLOCK_CANDIDATES", "64") or "64")))
A256_VERIFY_FAST = False


# ═══════════════════════════════════════════════════════════════════════════
# JPQ6: Lossless block-based radix-255 encoder / decoder ("spring")
# Integrated from the standalone lossless radix codec.
# File format (standalone .spring): 16-byte header + MSB-first bit payload.
# Inside JPQ6 backends: codec id 14 = spring payload (no outer header needed
# when used as cback backend; full header used by encode_spring/decode_spring).
# ═══════════════════════════════════════════════════════════════════════════
from functools import lru_cache as _lru_cache_spring

SPRING_BLOCK_SIZE    = 1790
SPRING_BYTE_COUNT    = 256
SPRING_RADIX         = 255
SPRING_ESCAPE_TARGET = 255

@_lru_cache_spring(maxsize=None)
def _bits_for_radix255(n: int) -> int:
    if n <= 0:
        return 0
    return (SPRING_RADIX ** n - 1).bit_length()

class _SpringBitWriter:
    __slots__ = ("buf", "acc", "n_acc", "total_bits")
    def __init__(self):
        self.buf = bytearray(); self.acc = 0; self.n_acc = 0; self.total_bits = 0
    def _drain(self):
        n_full = self.n_acc // 8
        if n_full == 0: return
        shift = self.n_acc - n_full * 8
        self.buf.extend((self.acc >> shift).to_bytes(n_full, "big"))
        self.acc &= (1 << shift) - 1
        self.n_acc = shift
    def write_bits(self, value: int, count: int):
        if count <= 0: return
        if value < 0 or value >= (1 << count):
            raise ValueError(f"value {value} does not fit in {count} bits")
        self.acc = (self.acc << count) | value
        self.n_acc += count
        self.total_bits += count
        self._drain()
    def write_bit(self, bit: int):
        self.write_bits(1 if bit else 0, 1)
    def flush(self) -> bytes:
        if self.n_acc > 0:
            self.buf.append((self.acc << (8 - self.n_acc)) & 0xFF)
            self.acc = 0; self.n_acc = 0
        return bytes(self.buf)

class _SpringBitReader:
    __slots__ = ("data", "nbits", "pos")
    def __init__(self, data: bytes, nbits: int):
        self.data = data; self.nbits = nbits; self.pos = 0
    def read_bits(self, count: int) -> int:
        if count <= 0: return 0
        if self.pos + count > self.nbits:
            raise ValueError("unexpected end of bit stream")
        start = self.pos; self.pos += count
        if start % 8 == 0 and count % 8 == 0:
            nbytes = count // 8; s = start // 8
            return int.from_bytes(self.data[s:s + nbytes], "big")
        start_byte = start // 8
        end_byte = (self.pos + 7) // 8
        chunk = self.data[start_byte:end_byte]
        total_bits = len(chunk) * 8
        value = int.from_bytes(chunk, "big")
        value >>= total_bits - (self.pos - start_byte * 8)
        return value & ((1 << count) - 1)
    def read_bit(self) -> int:
        return self.read_bits(1)

def _spring_encode_block(writer, block: bytes) -> None:
    n = len(block)
    present = bytearray(SPRING_BYTE_COUNT)
    for b in block:
        present[b] = 1
    width = _bits_for_radix255(n)
    can_use_escape = (not all(present)) and present.index(0) < SPRING_BYTE_COUNT - 1
    if not can_use_escape:
        writer.write_bit(0)
        for b in block:
            writer.write_bits(b, 8)
        return
    escape = present.index(0)
    if width + 8 >= 8 * n:
        writer.write_bit(0)
        for b in block:
            writer.write_bits(b, 8)
        return
    num = 0
    for b in block:
        digit = escape if b == SPRING_ESCAPE_TARGET else b
        num = num * SPRING_RADIX + digit
    writer.write_bit(1)
    writer.write_bits(escape, 8)
    writer.write_bits(num, width)

def _spring_decode_block(reader, n: int) -> bytes:
    tag = reader.read_bit()
    if tag == 0:
        return bytes(reader.read_bits(8) for _ in range(n))
    escape = reader.read_bits(8)
    width = _bits_for_radix255(n)
    num = reader.read_bits(width) if width > 0 else 0
    digits = [0] * n
    for i in range(n - 1, -1, -1):
        digits[i] = num % SPRING_RADIX
        num //= SPRING_RADIX
    if num != 0:
        raise ValueError("radix-255 value out of range")
    return bytes(SPRING_ESCAPE_TARGET if d == escape else d for d in digits)

def encode_spring(data: bytes) -> bytes:
    """Full standalone .spring container (16-byte header + payload)."""
    if len(data) >= (1 << 64):
        raise ValueError("input too large for the 64-bit length field")
    writer = _SpringBitWriter()
    for start in range(0, len(data), SPRING_BLOCK_SIZE):
        _spring_encode_block(writer, data[start:start + SPRING_BLOCK_SIZE])
    payload_bits = writer.total_bits
    payload = writer.flush()
    return struct.pack(">QQ", len(data), payload_bits) + payload

def decode_spring(encoded: bytes) -> bytes:
    """Decode a standalone .spring container."""
    if len(encoded) < 16:
        raise ValueError("truncated header")
    total_len, payload_bits = struct.unpack(">QQ", encoded[:16])
    payload = encoded[16:]
    if payload_bits > len(payload) * 8:
        raise ValueError("payload shorter than declared")
    reader = _SpringBitReader(payload, payload_bits)
    out = bytearray()
    while len(out) < total_len:
        n = min(SPRING_BLOCK_SIZE, total_len - len(out))
        out.extend(_spring_decode_block(reader, n))
    return bytes(out)

def spring_payload_only(data: bytes) -> bytes:
    """Bit-stream payload only (no 16-byte header) — used as JPQ6 backend 14."""
    writer = _SpringBitWriter()
    for start in range(0, len(data), SPRING_BLOCK_SIZE):
        _spring_encode_block(writer, data[start:start + SPRING_BLOCK_SIZE])
    # Store original length + bit length as a tiny prefix so dback can recover size
    payload_bits = writer.total_bits
    payload = writer.flush()
    return struct.pack(">QQ", len(data), payload_bits) + payload

def spring_from_payload(blob: bytes) -> bytes:
    """Inverse of spring_payload_only."""
    return decode_spring(blob)


CPU_COUNT = mp.cpu_count() or 4
N_CORES = max(1, int(os.environ.get("PPMD_CORES", str(CPU_COUNT)) or str(CPU_COUNT)))
REPEATS = max(1, int(os.environ.get("PPMD_REPEATS", "1") or "1"))
CBACK_WORKERS = max(2, int(os.environ.get("PPMD_CBACK_WORKERS", str(max(4, CPU_COUNT))) or "8"))
CBACK_WORKERS_EFF = max(1, CPU_COUNT // max(1, N_CORES))
CHUNK = max(1, int(os.environ.get("PPMD_CHUNK", "256") or "256"))
TOP_VERIFY = max(1, int(os.environ.get("PPMD_TOP_VERIFY", "2") or "2"))
try:
    _MP_CTX = mp.get_context("fork"); _HAS_FORK = True
except (ValueError, AttributeError):
    _MP_CTX = mp.get_context(); _HAS_FORK = False

IDENTITY_IDS = frozenset((1, 31, 32))
MAX_PAIRS = 65280
N_Q64_CANDIDATES = 512
N_Q64_SMALL_MAX  = 16384
SMALL_FILE_LIMIT = 550
KEY_BYTES = 8

_GLOBAL_COMP = None; _GLOBAL_DATA = None; _GLOBAL_FWD = {}
_GLOBAL_REF_BYTES = None; _GLOBAL_REF_CAP = None; _GLOBAL_REF_UP = None
_IN_WORKER = False

def _set_global_ref(rb, rcap, rup):
    global _GLOBAL_REF_BYTES, _GLOBAL_REF_CAP, _GLOBAL_REF_UP
    _GLOBAL_REF_BYTES = rb; _GLOBAL_REF_CAP = rcap; _GLOBAL_REF_UP = rup

def _worker_single(t):
    global _IN_WORKER
    if not _IN_WORKER: _IN_WORKER = True
    c = _GLOBAL_COMP; data = _GLOBAL_DATA
    if c is None or data is None: return (t, None, "worker not initialised")
    try:
        v = _GLOBAL_FWD.get(t)
        tr = v if v is not None else c.fwd[t](data)
        return (t, len(c.cback(tr)), None)
    except Exception as e:
        return (t, None, repr(e))

def _worker_pair(args):
    global _IN_WORKER
    if not _IN_WORKER: _IN_WORKER = True
    idx, a, b = args
    c = _GLOBAL_COMP; data = _GLOBAL_DATA
    if c is None or data is None: return (idx, a, b, None, "worker not initialised")
    try:
        va = _GLOBAL_FWD.get(a)
        ta = va if va is not None else c.fwd[a](data)
        tr = c.fwd[b](ta)
        return (idx, a, b, len(c.cback(tr)), None)
    except Exception as e:
        return (idx, a, b, None, repr(e))

def _imp_zstd():
    """Import the real zstandard package, never a local zstandard.py shim."""
    cached = sys.modules.get("zstandard")
    if cached is not None and hasattr(cached, "__version__"):
        return cached
    saved = sys.path[:]
    try:
        importlib.invalidate_caches()
        us = site.getusersitepackages()
        if us:
            try: sys.path.remove(us)
            except ValueError: pass
            sys.path.insert(0, us)
        # A file named zstandard.py in the script directory would shadow the
        # real package and silently turn zstd-22 into zlib-9.  Drop it for
        # this import, then restore the normal search path.
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path
                       if os.path.abspath(p or os.getcwd()) != here]
        sys.modules.pop("zstandard", None)
        import zstandard as zstd
        return zstd if hasattr(zstd, "__version__") else None
    except Exception:
        return None
    finally:
        sys.path[:] = saved

def _ins_zstd():
    for c in [[sys.executable,'-m','pip','install','--no-input','--disable-pip-version-check','zstandard'],
              [sys.executable,'-m','pip','install','--user','--no-input','--disable-pip-version-check','zstandard'],
              [sys.executable,'-m','pip','install','--break-system-packages','--no-input','--disable-pip-version-check','zstandard']]:
        try:
            subprocess.check_call(c)
            if _imp_zstd() is not None: return True
        except Exception: pass
    return False

print("="*70); print("JPQ6 ULTRAFAST Q16+4400 — extreme speed; a62 always @16 AND @4400; 100% lossless"); print("="*70)
print(f"parallelism : {N_CORES} cores" + (" (fork)" if _HAS_FORK else " (spawn)"))
print(f"cpu count   : {CPU_COUNT}")
print(f"fast mode   : {'ON' if FAST_MODE else 'OFF'}")
print(f"full singles: {'ON (256 transforms)' if FULL_SINGLES else f'OFF (prefix {FAST_PREFIX} + {FAST_EXTRA_SINGLES} sampled)'}")
print(f"full pairs  : {'ON (up to 65280 pairs)' if FULL_PAIRS else f'OFF (sample {FAST_PAIR_SAMPLE} pairs)'}")
print(f"skip slow   : {'ON' if SKIP_SLOW else 'OFF'}")
print(f"JPQ6 ULTRAFAST Q16+4400: ALWAYS core + a62@16 + a62@4400 + first {FAST_PREFIX} + {FAST_EXTRA_SINGLES} extra + {FAST_PAIR_SAMPLE} pairs")
print("NOTE: true 1 ns per transform/pair is impossible; this build minimises work instead.")
print("QUBITS: a62 is always evaluated separately at 16 qubits and at 4400 qubits.")


print(f"a256 mode   : " + (
    f"BLOCK-SWEEP 1..{A256_BLOCK_MAX}B × {A256_BLOCK_CANDIDATES} samples "
    f"from 2^{A256_KEY_BITS} (never enumerated)" if A256_MODE == "blocksweep4400" else
    "EXHAUSTIVE 2^64 (never finishes)"    if A256_MODE == "exhaustive"       else
    "REPEAT-32 (all 2^32 seed||seed)"     if A256_MODE == "repeat32"         else
    "REPEAT-32 OPTIMAL (< 1 ms)"          if A256_MODE == "repeat32_optimal" else
    f"sampled64 base {N_Q64_CANDIDATES} → up to {N_Q64_SMALL_MAX} "
    f"(inputs ≤{SMALL_FILE_LIMIT}B, 4400-qubit fp = 550B = 2^4400 space)"
))
if A256_MODE in ("exhaustive", "repeat32") and A256_LIMIT > 0:
    print(f"a256 limit  : {A256_LIMIT:,} keys")
_z = _imp_zstd()
if _z is None:
    print("zstandard missing; trying auto-install...")
    _ins_zstd(); _z = _imp_zstd()
if _z:
    zstd = _z
    zc = zstd.ZstdCompressor(level=22); zd = zstd.ZstdDecompressor()
    zc_fast = zstd.ZstdCompressor(level=6)
    HAS_ZSTD = True; print("zstandard: OK")
else:
    zstd = zc = zd = zc_fast = None; HAS_ZSTD = False; print("zstandard: NOT available")

def inst(pkg):
    print(f"Installing {pkg}...")
    for c in [[sys.executable,'-m','pip','install','--no-input','--disable-pip-version-check',pkg],
              [sys.executable,'-m','pip','install','--user','--no-input','--disable-pip-version-check',pkg],
              [sys.executable,'-m','pip','install','--break-system-packages','--no-input','--disable-pip-version-check',pkg]]:
        try: subprocess.check_call(c); return True
        except Exception: pass
    return False

CCMX_MIRRORS = [
    "https://web.archive.org/web/20161019035512if_/http://www.byronknoll.com/ccmx130a.zip",
    "https://mattmahoney.net/dc/ccmx.zip",
    "https://encode.su/attachment.php?attachmentid=2032&d=1203997110"]
CMIX_SRC_URL = "https://github.com/byronknoll/cmix/archive/refs/tags/v21.tar.gz"

def _install_ccmx():
    global HAS_CCMX
    if HAS_CCMX:
        p = shutil.which('ccmx'); print(f"ccmx: OK ({p})"); return True, p
    print("ccmx: not found — trying pip ...")
    for pkg in ('ccmx', 'pyccmx', 'ccmx-py'):
        try:
            r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-input', '--disable-pip-version-check', pkg], capture_output=True, timeout=120)
            if r.returncode == 0:
                p = shutil.which('ccmx')
                if p: HAS_CCMX = True; print(f"ccmx: OK ({p})"); return True, p
        except Exception: pass
    target_dir = os.path.join(site.getusersitepackages() or os.path.expanduser('~'), '.ppmd_bin')
    try: os.makedirs(target_dir, exist_ok=True)
    except Exception: pass
    target = os.path.join(target_dir, 'ccmx')
    for url in CCMX_MIRRORS:
        print(f"ccmx: trying mirror {url} ...")
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as r: blob = r.read()
            if blob[:2] == b'PK':
                import zipfile as _zf, io as _io
                with _zf.ZipFile(_io.BytesIO(blob)) as z:
                    name = next((n for n in z.namelist() if os.path.basename(n).lower().startswith('ccmx')), None)
                    if name is None: continue
                    data = z.read(name)
            else: data = blob
            with open(target, 'wb') as f: f.write(data)
            os.chmod(target, 0o755)
            try: subprocess.run([target], capture_output=True, timeout=10); ok = True
            except Exception: ok = os.path.getsize(target) > 1024
            if ok:
                os.environ['PATH'] = target_dir + os.pathsep + os.environ.get('PATH', '')
                HAS_CCMX = True; print(f"ccmx: OK ({target})"); return True, target
        except Exception as e: print(f"ccmx: mirror failed ({e})"); continue
    print("ccmx: NOT available"); return False, None

def _install_cmix():
    global HAS_CMIX
    if HAS_CMIX:
        p = shutil.which('cmix'); print(f"cmix: OK ({p})"); return True, p
    print("\n" + "="*70); print("cmix (Level 9) installation"); print("="*70)
    ans = input("Install cmix (Level 9)? (y/n) [y]: ").strip().lower()
    if ans == 'n': print("cmix: skipped by user"); return False, None
    target_dir = os.path.join(site.getusersitepackages() or os.path.expanduser('~'), '.ppmd_bin')
    try: os.makedirs(target_dir, exist_ok=True)
    except Exception: pass
    compiler = None
    for cc in ('g++', 'clang++', 'c++'):
        if shutil.which(cc): compiler = cc; break
    if compiler is None: print("cmix: ERROR — no C++ compiler found."); return False, None
    print(f"cmix: using compiler: {compiler}")
    tmp_dir = tempfile.mkdtemp(prefix="cmix_build_")
    try:
        req = urllib.request.Request(CMIX_SRC_URL, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=120) as r: tarball = r.read()
    except Exception as e:
        print(f"cmix: download failed: {e}"); shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    tar_path = os.path.join(tmp_dir, "cmix.tar.gz")
    with open(tar_path, 'wb') as f: f.write(tarball)
    try:
        import tarfile
        with tarfile.open(tar_path, 'r:gz') as tar: tar.extractall(tmp_dir)
    except Exception as e:
        print(f"cmix: extract failed: {e}"); shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    src_dir = None
    for name in os.listdir(tmp_dir):
        p = os.path.join(tmp_dir, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, 'makefile')): src_dir = p; break
    if src_dir is None: shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    mf = os.path.join(src_dir, 'makefile')
    try:
        with open(mf, 'r') as f: mf_text = f.read()
        mf_text = re.sub(r'CC\s*=\s*\S+', f'CC = {compiler}', mf_text, count=1)
        with open(mf, 'w') as f: f.write(mf_text)
    except Exception: pass
    try:
        r = subprocess.run(['make'], cwd=src_dir, capture_output=True, timeout=1800)
        if r.returncode != 0:
            print("cmix: make FAILED"); shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    binary_src = None
    for candidate in ('cmix', os.path.join('src', 'cmix'), os.path.join('build', 'cmix')):
        p = os.path.join(src_dir, candidate)
        if os.path.isfile(p) and os.access(p, os.X_OK): binary_src = p; break
    if binary_src is None: shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    target = os.path.join(target_dir, 'cmix')
    try: shutil.copy2(binary_src, target); os.chmod(target, 0o755)
    except Exception: shutil.rmtree(tmp_dir, ignore_errors=True); return False, None
    try: subprocess.run([target], capture_output=True, timeout=10); ok = True
    except Exception: ok = os.path.getsize(target) > 100_000
    shutil.rmtree(tmp_dir, ignore_errors=True)
    if ok:
        os.environ['PATH'] = target_dir + os.pathsep + os.environ.get('PATH', '')
        HAS_CMIX = True; print(f"cmix: OK ({target})"); return True, target
    return False, None

if not HAS_PPMD:
    if input("Install pyppmd? (y/n) [y]: ").strip().lower() != 'n':
        if inst('pyppmd'):
            try: import pyppmd; HAS_PPMD = True; print("pyppmd: OK")
            except ImportError: pass
if paq is None:
    if input("Install paq? (y/n) [n]: ").strip().lower() == 'y':
        if inst('paq'):
            try: import paq; print("paq: OK")
            except ImportError: paq = None
if not HAS_BROTLI:
    if input("Install brotli? (y/n) [y]: ").strip().lower() != 'n':
        if inst('brotli'):
            try: import brotli; HAS_BROTLI = True; print("brotli: OK")
            except ImportError: pass
if not HAS_CCMX:
    if input("Install ccmx? (y/n) [n]: ").strip().lower() == 'y': _install_ccmx()
_install_cmix()
if not HAS_LEPTON:
    if input("Install lepton_jpeg_python? (y/n) [n]: ").strip().lower() == 'y':
        if inst('lepton_jpeg_python'):
            try: import lepton_jpeg_python; HAS_LEPTON = True; print("lepton_jpeg_python: OK")
            except ImportError: print("lepton_jpeg_python: install failed")

def _build_seed_circuit(n_qubits):
    qc = QuantumCircuit(n_qubits, name="ppmd_q")
    for q in range(n_qubits): qc.h(q)
    for q in range(n_qubits): qc.t(q); qc.rz(math.pi/(q+1.0), q)
    for q in range(n_qubits-1): qc.cx(q, q+1); qc.rz(math.pi/(2.0**(q+1)), q+1)
    for q in range(n_qubits): qc.h(q)
    return qc

def _circuit_fingerprint(n_qubits):
    """Deterministic, VERSION-INDEPENDENT 32-byte fingerprint of the seed circuit.

    Does NOT depend on qiskit version, qiskit presence, or QASM output format.
    Reconstructs the circuit operations directly so the fingerprint is stable
    across every Python / qiskit install for a given n_qubits. This is what
    guarantees a62 (quantum transform) is 100% lossless across environments.
    """
    n = min(max(1, n_qubits), 4400)
    hasher = hashlib.sha256()
    hasher.update(b"PPMD_QS_STRUCT_V2|")
    hasher.update(str(n).encode())
    hasher.update(b"|")
    # Layer 1: h(q) for all q
    for q in range(n):
        hasher.update(b"H")
    # Layer 2: t(q) + rz(pi/(q+1.0), q)
    for q in range(n):
        hasher.update(b"T")
        angle = math.pi / (q + 1.0)
        hasher.update(struct.pack('<d', angle))
    # Layer 3: cx(q, q+1) + rz(pi/(2**(q+1)), q+1)
    for q in range(n - 1):
        hasher.update(b"CX")
        try:
            denom = 2.0 ** (q + 1)
            angle = math.pi / denom
        except (OverflowError, ZeroDivisionError):
            angle = 0.0
        if angle < 1e-300:
            hasher.update(b"TINY")
            hasher.update(struct.pack('<Q', q))
        else:
            hasher.update(struct.pack('<d', angle))
    # Layer 4: h(q) for all q
    for q in range(n):
        hasher.update(b"H")
    return hasher.digest()

_QPERM_CACHE = {}; _QMASK_CACHE = {}
def quantum_pair_permutation(n_pairs, n_qubits):
    key = (n_pairs, n_qubits)
    if key in _QPERM_CACHE: return _QPERM_CACHE[key]
    if n_qubits < 1 or n_pairs <= 0:
        perm = list(range(max(0, n_pairs))); _QPERM_CACHE[key] = perm; return perm
    fp = _circuit_fingerprint(n_qubits)
    rng = random.Random(int.from_bytes(fp, "big"))
    perm = list(range(n_pairs))
    for i in range(n_pairs-1, 0, -1):
        j = rng.randrange(i+1); perm[i], perm[j] = perm[j], perm[i]
    _QPERM_CACHE[key] = perm; return perm

def quantum_bytes_mask(n_qubits, n_bytes):
    """Deterministic mask — works with OR without qiskit installed.
    Same n_qubits → same mask on every machine, every Python version."""
    if n_qubits < 1 or n_bytes <= 0:
        return b"\x00" * max(0, n_bytes)
    key = (n_qubits, n_bytes)
    if key in _QMASK_CACHE:
        return _QMASK_CACHE[key]
    fp = _circuit_fingerprint(n_qubits)
    rng = random.Random(int.from_bytes(fp, "big") ^ 0x9E3779B97F4A7C15)
    out = bytes(rng.randrange(256) for _ in range(n_bytes))
    _QMASK_CACHE[key] = out
    return out

QUBIT_LIMIT = 4400

def ask_qubits():
    print("\n" + "="*70); print(f"Qiskit qubit count (1..{QUBIT_LIMIT})"); print("="*70)
    while True:
        raw = input(f"Qubits [{QUBIT_LIMIT}]: ").strip()
        if raw == "": return QUBIT_LIMIT
        try:
            v = int(raw)
            if 1 <= v <= QUBIT_LIMIT: return v
        except ValueError: pass
        print(f"  Enter a whole number 1..{QUBIT_LIMIT}.")

def ask_pairs(n_qubits=16):
    # JPQ6 normal pair IDs: 1..65280
    # JPQ8 extra pair IDs: 65281..65537
    cap = 65537
    print("\n" + "="*70)
    print(f"Pair count (1..{cap})  [JPQ6 pairs 1..65280 + JPQ8 extra pairs 65281..65537]")
    print("="*70)
    while True:
        raw = input(f"Pairs [{cap}]: ").strip()
        if raw == "": return cap
        try:
            v = int(raw)
            if 1 <= v <= cap: return v
        except ValueError: pass
        print(f"  Must be 1..{cap}.")

# Default interactive ask still available; a62 is ALWAYS also evaluated at 16 and 4400.
# FULL SWEEP: always 4400-qubit key space and all 65,280 pairs.
QUBITS = 4400
PAIRS = MAX_PAIRS  # 65,280 pairs, all evaluated
print(f"\nChosen: QUBITS={QUBITS}  PAIRS={PAIRS}")
print("NOTE: a62 quantum transform is ALWAYS evaluated separately at 16 qubits and at 4400 qubits.")
if PAIRS > 65537:
    print(f"FATAL: {PAIRS} pairs exceed the JPQ8 maximum of 65,537."); sys.exit(1)


print(f"\nBackends: zstd={'Y' if HAS_ZSTD else 'N'} lzma={'Y' if HAS_LZMA else 'N'} "
      f"paq={'Y' if paq else 'N'} brotli={'Y' if HAS_BROTLI else 'N'} "
      f"pyppmd={'Y' if HAS_PPMD else 'N'} zpaq={'Y' if HAS_ZPAQ else 'N'} "
      f"ccmx={'Y' if HAS_CCMX else 'N'} cmix={'Y' if HAS_CMIX else 'N'} "
      f"lepton={'Y' if HAS_LEPTON else 'N'} qiskit={'Y' if HAS_QISKIT else 'N'}")
PROGNAME = "JPQ6-ULTRAFAST-Q16-4400"

REF_TEXT = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum. "
    "Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque laudantium, totam rem aperiam, eaque ipsa quae ab illo inventore veritatis et quasi architecto beatae vitae dicta sunt explicabo. Nemo enim ipsam voluptatem quia voluptas sit aspernatur aut odit aut fugit, sed quia consequuntur magni dolores eos qui ratione voluptatem sequi nesciunt. Neque porro quisquam est, qui dolorem ipsum quia dolor sit amet, consectetur, adipisci velit, sed quia non numquam eius modi tempora incidunt ut labore et dolore magnam aliquam quaerat voluptatem. Ut enim ad minima veniam, quis nostrum exercitationem ullam corporis suscipit laboriosam, nisi ut aliquid ex ea commodi consequatur. Quis autem vel eum iure reprehenderit qui in ea voluptate velit esse quam nihil molestiae consequatur, vel illum qui dolorem eum fugiat quo voluptas nulla pariatur. "
    "At vero eos et accusamus et iusto odio dignissimos ducimus qui blanditiis praesentium voluptatum deleniti atque corrupti quos dolores et quas molestias excepturi sint occaecati cupiditate non provident, similique sunt in culpa qui officia deserunt mollitia animi, id est laborum et dolorum fuga."
)
REF_BYTES = REF_TEXT.encode('utf-8')
_TOK_RE = re.compile(rb'([A-Za-z]+)')

_SEEDS = {
'a':"able about above abroad absence absent absolute absorb abstract abuse accent accept access accident accompany accomplish accord account accurate accuse achieve acid acknowledge acquire across act action active activity actor actress actual adapt add addition address adequate adjust administration admire admit adopt adult advance advantage adventure advertise advice advise affair affect afford afraid africa after afternoon again against age agency agenda agent aggressive ago agree agriculture ahead aid aim air aircraft airline airport alarm album alcohol alive all alliance allow almost alone along already also alter alternative although always amateur amazing among amount analysis analyst ancient and anger angle angry animal anniversary announce annual another answer anxiety any anybody anymore anyone anything anyway anywhere apart apartment apologize apparent appeal appear apple application apply appoint appreciate approach appropriate approve april architecture area argue argument arise arm army around arrange arrest arrival arrive arrow art article artist ashamed asia aside ask asleep aspect assault assert assess asset assign assist associate assume assure asteroid athlete atlantic atmosphere atom attach attack attempt attend attention attitude attorney attract auction audience august aunt author authority auto autumn available average avoid awake award aware away awful".split(),
'b':"baby back background backup bacon bad badly bag bake balance ball balloon ban banana band bank bar barely bargain barrel barrier base baseball basic basis basket basketball bath bathroom battery battle bay beach bean bear beard beast beat beautiful beauty because become bed bedroom bee beef beer before beg begin beginning behalf behave behavior behind being belief believe bell belong below belt bench bend beneath benefit beside besides best bet better between beyond bicycle bid big bike bill billion bind biology bird birth birthday biscuit bit bite bitter black blade blame blank blanket blast bleed blend bless blind block blood bloom blow blue board boat body boil bold bomb bond bone bonus book boom boost boot border bore boring born borrow boss both bother bottle bottom bounce bound boundary bow bowl box boy brain branch brand brass brave bread break breakfast breast breath breathe breed brick bridge brief bright brilliant bring broad broken bronze brook brother brown brush bubble bucket budget buffalo bug build building bulb bulk bullet bunch bundle burden bureau burn burst bury bus bush business busy but butter butterfly button buy".split(),
'c':"cabin cable cage cake calculate calendar call calm camera camp campaign campus can canal cancel cancer candidate candle candy cannon canoe canvas cap capable capacity cape capital captain capture carbon card care career careful cargo carpet carry cart cartoon carve case cash cast castle casual cat catalog catch category cattle cause caution cave cease ceiling celebrate cell cellar cement cemetery census cent center central century cereal ceremony certain certificate chain chair chairman chalk challenge chamber champion chance change channel chaos chapter character charge charity charm chart charter chase cheap cheat check cheek cheer cheese chef chemical cherry chess chest chew chicken chief child childhood chill chimney chin china chip chocolate choice choose chop chorus christian christmas church cigarette cinema circle circuit circumstance cite citizen city civil claim clap clarify clash class classic clause clay clean clear clergy clerk clever click client cliff climate climb clinic clip clock close closet cloth clothes cloud club clue cluster coach coal coast coat code coffee coin cold collapse collar colleague collect college colonial column combine come comedy comfort comic command comment commerce commission commit committee common communicate community company compare compete complain complete complex comply component compose compound comprehensive compromise computer conceal concede conceive concentrate concept concern concert conclude concrete condition conduct conference confess confidence confirm conflict confront confuse congress connect conscious consent consider consist console constant constitute constrain construct consult consume contact contain contemporary contempt contend content contest context continent continue contract contrast contribute control controversy convenient convention conversation convert convey convict convince cook cool cooperate cope copy copper core corn corner corporate correct corridor cost cottage cotton couch cough could council counsel count counter country county couple courage course court cousin cover cow crack craft crash crazy cream create creature credit creek crew cricket crime criminal crisis crisp critic critical crop cross crowd crown crucial crude cruel cruise crush cry crystal cube cuisine cultural culture cup cupboard cure curious currency current curriculum curtain curve cushion custom customer cut cycle".split(),
'd':"daily dairy dam damage damp dance danger dare dark darling dash data database date daughter dawn day dead deadline deaf deal dear death debate debt decade decent decide decision deck declare decline decorate decrease dedicate deed deep deer defeat defend define definite degree delay delegate delicate delicious delight deliver demand democracy demonstrate deny depart department depend deposit depress depth deputy derive describe desert deserve design desire desk desperate despite dessert destroy detail detect determine develop device devote diagram dial diamond diary dictionary die diet differ difficult dig digital dignity dilemma dinner dip diplomatic direct dirt dirty disagree disappear disaster discipline disclose discount discover discuss disease disguise disgust dish dismiss disorder display dispose dispute distance distinct distribute district disturb ditch dive diverse divide divorce dizzy dock doctor doctrine document dodge dog doll dollar domain domestic dominant donate donkey donor door dose double doubt dough dove down downstairs downtown dozen draft drag drain drama dramatic draw drawer dream dress drift drill drink drive driver drop drought drown drug drum drunk dry duck due dull dump during dust duty dwarf dye dynamic".split(),
'e':"each eager eagle early earn earth ease east easy eat echo economy edge edit educate effect efficient effort egg eight either elbow elder elect electric elegant element elephant elevator eleven eliminate elite else elsewhere email embarrass embrace emerge emergency emotion emperor emphasis empire employ empty enable enclose encounter encourage end endless endorse enemy energy enforce engage engine engineer enhance enjoy enormous enough ensure enter entertain enthusiasm entire entitle entrance entry envelope environment envy episode equal equip era error escape especially essay essence essential establish estate estimate eternal ethic ethnic evaluate even evening event eventually ever every everybody everyday everyone everything everywhere evidence evil exact examine example exceed excellent except exchange excite exclude excuse execute exercise exhaust exhibit exile exist exit expand expect expense experience experiment expert explain explode exploit explore export expose express extend extent external extra extraordinary extreme eye".split(),
'f':"fabric face facility fact factor factory fade fail faint fair faith fall false fame family famous fan fancy fantasy far farm fashion fast fat fatal fate father fault favor favorite fear feast feather feature federal fee feed feel fellow female fence ferry festival fetch fever few fiber fiction field fierce fifteen fifty fight figure file fill film filter final finance find fine finger finish fire firm first fish fist fit five fix flag flame flash flat flavor flee flesh flight float flood floor flour flow flower flu fluid flush fly foam focus fog fold folk follow fond food fool foot football force forecast foreign forest forever forgive fork form formal format former formula fort fortune forum forward foster found foundation fountain four fraction frame framework france frank fraud free freedom freeze french frequent fresh friend friendly fright frog from front frost frown frozen fruit fuel full fun function fund funeral funny fur furnace furniture further future".split(),
'g':"gain galaxy gallery gallon gamble game gang gap garage garbage garden garlic gas gate gather gauge gaze gear gender gene general generate generous genius gentle gentleman genuine geography germ german gesture get ghost giant gift gigantic girl give glad glance glare glass gleam glide glimpse global globe gloom glory glove glow glue goal goat god gold golf good goodbye goods gorgeous gospel gossip govern gown grab grace grade gradual graduate grain grand grandfather grandmother grant grape graph grasp grass grateful grave gravity gray grease great greed green greet grid grief grin grind grip grocery gross ground group grow growth guarantee guard guess guest guidance guide guilt guilty guitar gulf gun gym".split(),
'h':"habit habitat hair half hall halt hammer hand handful handle handsome hang happen happy harbor hard hardly hardware harm harmony harsh harvest haste hat hate haul have hawk hay hazard haze head headline health heap hear heart heat heaven heavy heel height helicopter hell hello helmet help hence herb herd here heritage hero herself hesitate hidden hide high highlight highway hill him himself hint hip hire historic history hit hobby hold hole holiday hollow holy home honest honey honor hook hope horizon horn horrible horror horse hospital host hostile hot hotel hour house household housing however hug huge human humble humor hundred hunger hungry hunt hurry hurt husband hut hybrid hydrogen hymn".split(),
'i':"ice icon idea ideal identity idle idol ignore ill illegal illness illusion image imagine imitate immediate immense immigrant immune impact imperial implement imply import impose impress improve impulse inch include income increase incredible indeed independence index indicate individual indoor induce industrial industry infant infect infer infinite inflation influence inform ingredient inhabit inherit initial initiate inject injure ink inn inner innocent innovation input inquiry insect insert inside insight insist inspect inspire install instance instant instead instinct institute instruct instrument insult insurance intact integrate intellectual intelligence intend intense intention interact interest interfere interior internal internet interpret interrupt interval intervene interview intimate introduce invade invent invest investigate invite involve iron ironic irony island isolate issue item ivory".split(),
'j':"jacket jail jam january japan jar jaw jazz jealous jeans jet jewel job join joint joke journal journey joy judge judgment juice july jump june jungle junior junk jury just justice justify".split(),
'k':"keen keep kernel kettle key keyboard kick kid kidnap kidney kill kilo kind kindle king kingdom kiss kitchen kite knee kneel knife knight knit knob knock knot know knowledge".split(),
'l':"lab label labor laboratory lace lack ladder lady lag lake lamb lamp land landscape lane language lap large laser last late laugh launch laundry law lawn lawyer lay layer lazy lead leader leaf league leak lean leap learn lease least leather leave lecture left leg legal legend legislation legitimate leisure lemon lend length lens leopard less lesson let letter level liability liberal liberty library license lid lie life lift light like likely limb limit line link lion lip liquid list listen literally literary literature litter little live liver load loan lobby local locate lock logic lonely long look loop loose lord lose loss lost lot loud love low loyal loyalty luck lucky luggage lump lunar lunch lung luxury".split(),
'm':"machine mad magic magnet mail main maintain major make male mall manage manner manual manufacture many map marble march margin marine mark market marriage marry marsh mask mass massive master match mate material math matter mature maximum maybe mayor meadow meal mean meaning measure meat mechanic medal media medical medicine medium meet melody melon melt member memory mention menu mercy mere merge merit merry mess message metal meter method middle midnight might mild mile military milk mill million mind mine mineral minimum minister minor mint minute miracle mirror miss missile mission mist mistake mix mixture mobile mode model moderate modern modest modify moist moment money monitor monkey month mood moon moral more morning mortgage most mother motion motive motor mount mountain mourn mouse mouth move movie much mud mug multiple murder muscle museum mushroom music musician must mutual myself mystery myth".split(),
'n':"nail naked name nap narrow nation native natural nature naughty navy near neat necessary neck need needle negative neglect negotiate neighbor neither nephew nerve nest net network neutral never nevertheless new news next nice niece night nine noble nobody nod noise nominal none noon nor normal north nose not note nothing notice notion noun novel november now nowhere nuclear number nurse nut".split(),
'o':"oak obey object objective obligation observe obtain obvious occasion occupy occur ocean october odd odor off offend offer office official often oil okay old olive omit once one onion online only onto open opera operate opinion opponent opportunity oppose opposite option orange orbit orchard order ordinary organ organic organize origin ornament orphan other otherwise ought ounce our ours ourselves out outcome outdoor outer outfit outline output outside oven over overall overcome overlap overlook owe owl own owner oxygen".split(),
'p':"pace pack package pact pad page pain paint pair palace pale palm pan panel panic paper parade paragraph parallel parcel pardon parent park parliament part partial participate particle particular partner party pass passage passenger passion passive past pasta paste pastry patch path patience patient pattern pause pave payment peace peak peanut pear pearl peasant peculiar pedal peel peer pen penalty pencil pendulum penetrate penguin peninsula pension people pepper per percent perfect perform perhaps period permit person personal personality persuade pest pet phase phenomenon philosophy phone photo phrase physical piano pick picnic picture pie piece pig pigeon pile pill pillow pilot pin pine pink pioneer pipe pistol pit pitch pity pizza place plain plan plane planet plant plastic plate platform play pleasant please pleasure plenty plot plug plunge plus pocket poem poet poetry point poison polar pole police policy polish polite political politics poll pollution pond pool poor pop popular population porch port portion portrait portray pose position positive possess possible post pot potato potential pound pour poverty powder power practice praise pray prayer preach precise predict prefer pregnant preliminary premise premium preparation prepare prescribe presence present preserve preside press pressure pretend pretty prevail prevent previous prey price pride priest primary prime prince princess principal principle print prior priority prison privacy private privilege prize probable problem proceed process proclaim produce product profession professor profile profit profound program progress prohibit project prominent promise promote prompt proof proper property prophet proportion proposal propose prospect protect protein protest proud prove provide province provoke psychology public publish pull pump punch punish pupil purchase pure purpose purse pursue push put puzzle pyramid".split(),
'q':"quaint quake qualify quality quantity quarrel quarter queen quest question queue quick quiet quill quilt quince quirk quit quite quiver quiz quota quote quotient".split(),
'r':"rabbit race radar radiation radical radio radius rage rail railway rain rainbow raise rally random range rank rapid rare rat rate rather ratio rational raw ray razor reach react read ready real reality realize realm rear reason rebel recall receipt receive recent reception recipe recognize recommend record recover recruit reduce refer reflect reform refuse regard regime region register regret regular regulate reject relate relative relax release relevant reliable relief religion reluctant rely remain remark remedy remember remind remote remove render renew rent repair repeat replace reply report represent republic reputation request require rescue research resemble reserve reside resign resist resolve resort resource respect respond response responsibility rest restaurant restore restrict result resume retail retain retire retreat return reveal revenue reverse review revise revolution reward rhythm rib ribbon rice rich rid ride ridge ridiculous rifle right rigid ring riot rise risk ritual rival river road roast rob robot rock rocket rod role roll roman romantic roof room root rope rose rotate rough round route routine row royal rub rubber rude rug ruin rule rumor run rural rush".split(),
's':"sacred sacrifice sad saddle safe sail saint sake salad salary sale salmon salt same sample sand sandwich satellite satisfy sauce sausage save saving say scale scan scandal scare scatter scene schedule scheme scholar school science scientific scientist scope score scorn scout scrap scream screen screw script scroll sculpture sea seal search season seat second secret section sector secure seed seek seem segment seize seldom select self sell semester seminar senate send senior sense sensitive sentence separate september sequence series serious servant serve service session set settle seven several severe sew shade shadow shake shall shallow shame shape share shark sharp shatter shave sheep sheet shelf shell shelter shepherd shield shift shine ship shirt shock shoe shoot shop shore short shot shoulder shout show shower shrimp shrink shrug shut shy sibling sick side siege sigh sight sign signal significant silence silent silk silly silver similar simple sin since sincere sing single sink sir sister sit site situation six size skate sketch ski skill skin skip skirt skull sky slave sleep sleeve slice slide slight slim slip slope slot slow small smart smash smell smile smoke smooth snake snap sneak snow soap social society sock soft software soil solar soldier sole solid solve some somebody somehow someone something sometime sometimes somewhat somewhere son song soon sophisticated sore sorrow sorry sort soul sound soup sour source south space spare spark speak special species specific specimen spectacle spectator speech speed spell spend sphere spice spider spill spin spine spirit spit spite splash split spoil spoke sponge spoon sport spot spouse spray spread spring sprout spy square squeeze stab stability stable stack stadium staff stage stair stake stale stall stamp stance stand standard star stare start starve state statement station statue status stay steady steak steal steam steel steep steer stem step stereo stick stiff still stimulate sting stir stock stomach stone stool stop storage store storm story stove straight strain strand strange stranger strap strategy straw stream street strength stress stretch strict strike string strip stripe stroke stroll strong structure struggle stubborn student studio study stuff stumble stupid style subject submit subscribe subsequent substance substitute subtle suburb succeed success such sudden sue suffer sufficient sugar suggest suit suitable sulfur sum summer summit summon sun sunday sunny sunrise sunset super superior supermarket supper supply support suppose supreme sure surface surgery surplus surprise surrender surround survey survival survive suspect suspend sustain swallow swan swap swear sweat sweep sweet swell swift swim swing switch sword symbol sympathy symphony symptom syndrome system".split(),
't':"table tablet tackle tactic tag tail tailor take tale talent talk tall tame tank tap tape target task taste tax taxi tea teach team tear tease technical technique technology teeth telephone telescope television tell temper temperature temple temporary tempt ten tend tendency tender tennis tense tent term terminal terrible territory terror test testify testimony text than thank theater theme themselves then theory therapy there therefore these they thick thief thin thing think third thirst thirteen thirty this thorough those though thought thousand thread threat three thrive throat throne through throughout throw thrust thumb thunder thus ticket tide tidy tie tiger tight tile till timber time tiny tip tire tired tissue title toast tobacco today toe together toilet token tolerance tolerate toll tomato tomb tomorrow ton tone tongue tonight too tool tooth top topic torch torn torture toss total touch tough tour tourist tournament toward towel tower town toy trace track trade tradition traffic tragedy trail train trait transfer transform transit translate transmit transport trap trash travel tray treasure treat treaty tree tremble tremendous trend trial triangle tribe tribute trick trigger trim trip triumph trivial troop trophy tropical trouble trousers truck true truly trunk trust truth try tube tunnel turkey turn twelve twenty twice twin twist two type typical".split(),
'u':"ugly ultimate umbrella unable uncertain uncle under undergo underground understand undertake underwear undo unemployment unexpected unfair unfold unhappy uniform union unique unit unite unity universal universe university unknown unless unlike unlikely until unusual unveil upgrade uphold upstairs urban urge urgent us usage use useful useless user usual utility utilize utter".split(),
'v':"vacation vacuum vague valid valley valuable value van vanish vanity vapor variable variety various vary vast vegetable vehicle veil vein velvet vendor venture verb verdict verge verify verse version vertical very vessel veteran via vibrate vice victim victory video view village vine vinegar violence violet violin virtue virus visa visible vision visit visual vital vitamin vivid vocabulary voice void volcano volume volunteer vote voyage".split(),
'w':"wage wagon waist wait waiter wake walk wall wallet wander want war ward warehouse warm warn warning warrant warrior wash waste watch water wave wax way weak wealth weapon wear weary weather weave web wedding wedge weed week weekend weekly weep weigh weight weird welcome welfare well west wet whale what whatever wheat wheel when whenever where whereas wherever whether which while whisper white who whole whom whose why wide widow width wife wild will willing win wind window wine wing wink winner winter wipe wire wisdom wise wish wit witch with withdraw within without witness wolf woman wonder wonderful wood wooden wool word work worker world worm worry worse worship worst worth wound wrap wreck wrist write writer wrong".split(),
'x':"xenon xenophobia xerox xylem xylophone".split(),
'y':"yacht yard yarn yawn year yearn yeast yell yellow yes yesterday yet yield yoga yogurt yoke yolk you young your yours yourself youth".split(),
'z':"zeal zebra zenith zero zest zigzag zinc zip zipper zodiac zombie zone zoo zoology zoom".split()}

_PRE = ["", "a","be","con","de","dis","en","ex","in","inter","mis","non","over","pre","pro","re","sub","super","trans","un","under","up","with","out","for","fore","counter","anti","auto","bi","co","extra","hyper","micro","mid","multi","neo","omni","para","poly","post","pseudo","quasi","semi","tele","ultra","circum","contra","epi","hypo","infra","intra","macro","mega","mono","proto","retro","syn","tri","uni","vice"]
_MID = ["a","e","i","o","u","ab","ac","ad","ag","al","am","an","ap","ar","as","at","av","az","eb","ec","ed","eg","el","em","en","ep","er","es","et","ev","ib","ic","id","ig","il","im","in","ip","ir","is","it","iv","iz","ob","oc","od","og","ol","om","on","op","or","os","ot","ov","oz","ub","uc","ud","ug","ul","um","un","up","ur","us","ut","uv","uz","br","cr","dr","fr","gr","pr","tr","str","thr"]
_SUF = ["","s","es","ed","ing","er","est","ly","ness","ment","tion","sion","able","ible","ous","ive","al","ic","ity","ize","ance","ence","ate","ify","ship","hood","ward","wise","ist","ism","ology","ography","scope","graph","gram","logy","nomy","pathy","ful","less","some","like","fold","most","proof","free","worthy"]
_TARGET = 110000

def _batch(letter, target=_TARGET):
    L = letter.lower(); seed = _SEEDS.get(L, [L])
    rng = random.Random(hash(("AtoZ", L, target)) & 0xFFFFFFFF)
    words = set()
    for w in seed:
        w = w.lower().strip()
        if w and w[0] == L and w.isalpha(): words.add(w)
    for w in list(words):
        for suf in ("s","es","ed","ing","er","est","ly","ness","ment","able","ible","ous","ive","al","ic","ity","ize","ation","ition","ful","less"):
            c = w + suf
            if len(c) <= 24 and c[0] == L: words.add(c)
    guard = 0
    while len(words) < target and guard < target*40:
        guard += 1
        c = L + rng.choice(_PRE) + rng.choice(_MID) + rng.choice(_SUF)
        if 3 <= len(c) <= 24 and c.isalpha(): words.add(c)
    return " ".join(sorted(words)[:target])

ALL_BATCHES = tuple(_batch(chr(ord('A') + i)) for i in range(26))
print(f"A-Z batches: 26 letters, {sum(len(b.split()) for b in ALL_BATCHES):,} words")

DICT_DIR = "Dictionaries"
DICT_FILES = ["generated.txt","eng_news_2005_1M-sentences.txt","eng_news_2005_1M-words.txt",
    "eng_news_2005_1M-sources.txt","eng_news_2005_1M-co_n.txt","eng_news_2005_1M-co_s.txt",
    "eng_news_2005_1M-inv_w_2.txt","eng_news_2005_1M-inv_w_3.txt","eng_news_2005_1M-inv_so.txt",
    "eng_news_2005_1M-meta.txt","Dictionary.txt","the-complete-reference-html-css-fifthddddd-edition.txt"]
# All 12 are proper direct download links. The previous view-link for
# eng_news_2005_1M-co_n.txt is fixed so it is never skipped.
DICT_URLS = [
    "https://drive.google.com/uc?export=download&id=1u_1dCEl8hhdEug6GwkOxHAuSx_6_Pme9",  # generated.txt
    "https://drive.google.com/uc?export=download&id=1pVqNN5JZ2AeOCgRaHkv4Vv6Byr4zK20e",  # eng_news_2005_1M-sentences.txt
    "https://drive.google.com/uc?export=download&id=1ZSC-Tn76x8itdN0rCp-Zw17hGudxbjxo",  # eng_news_2005_1M-words.txt
    "https://drive.google.com/uc?export=download&id=1VB_7tzngs4GxjclSRyRDnxgS8znT2w2S",  # eng_news_2005_1M-sources.txt
    "https://drive.google.com/uc?export=download&id=1pVqNN5JZ2AeOCgRaHkv4Vv6Byr4zK20e",  # eng_news_2005_1M-co_n.txt  (FIXED from view link)
    "https://drive.google.com/uc?export=download&id=1Z3Lx6SqL4HWsnmbJCez4kXWRQQhUXWKL",  # eng_news_2005_1M-co_s.txt
    "https://drive.google.com/uc?export=download&id=1br2bdRMkZEVVRPKYmC4IIaZuAjxFJE4N",  # eng_news_2005_1M-inv_w_2.txt
    "https://drive.google.com/uc?export=download&id=1aE6ubPZiJ8rr3lEVk8fFJYjDQ1y1rU0X",  # eng_news_2005_1M-inv_w_3.txt
    "https://drive.google.com/uc?export=download&id=1uro3TZe-t5zPx2Qu2xrTL3lU8N0melk9",  # eng_news_2005_1M-inv_so.txt
    "https://drive.google.com/uc?export=download&id=1HqsTH1DqpWNpGbn9VtD7-SB6wVqA90R2",  # eng_news_2005_1M-meta.txt
    "https://drive.google.com/uc?export=download&id=1zZ8iMeBC3605NZhuc4UE9jx_w_lZFg5B",  # Dictionary.txt
    "https://drive.google.com/uc?export=download&id=1dDdqYDgm7f-smS7KF70Wf0KmyFo-ft1M",  # the-complete-reference-html-css-...
]

def _gdrive_download(url, timeout=180):
    """Download a Google Drive file, handling the virus-scan confirm page.
    Never returns HTML; raises on failure. Also converts /file/d/ID/view links."""
    m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", url)
    if m:
        file_id = m.group(1)
        url = f"https://drive.google.com/uc?export=download&id={file_id}"
    elif "id=" in url:
        file_id = re.search(r"id=([a-zA-Z0-9_-]+)", url).group(1)
    else:
        file_id = None

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        content = r.read()

    # Already a real binary?
    if not (content[:200].lower().startswith(b"<!doctype") or b"<html" in content[:300].lower()):
        return content

    # Large-file confirmation page → extract confirm token
    text = content.decode("utf-8", errors="ignore")
    confirm = None
    for pat in (
        r'confirm=([0-9A-Za-z_-]+)',
        r'name="confirm"\s+value="([^"]+)"',
        r'href="[^"]*confirm=([0-9A-Za-z_-]+)',
    ):
        m = re.search(pat, text)
        if m:
            confirm = m.group(1)
            break
    if not confirm and file_id:
        confirm = "t"

    if file_id is None:
        raise RuntimeError("Google Drive returned HTML and no file id could be parsed")

    dl_url = (
        f"https://drive.google.com/uc?export=download&confirm={confirm}&id={file_id}"
        if confirm else
        f"https://drive.google.com/uc?export=download&id={file_id}&confirm=t"
    )
    req2 = urllib.request.Request(dl_url, headers=headers)
    with urllib.request.urlopen(req2, timeout=timeout) as r2:
        content2 = r2.read()

    if content2[:200].lower().startswith(b"<!doctype") or b"<html" in content2[:300].lower():
        raise RuntimeError("Still received HTML after confirm — file may be private or deleted")
    return content2

def _dict_words_from_bytes(content, words):
    text = content.decode("utf-8", errors="ignore")
    for line in text.splitlines():
        w = line.strip()
        if not w:
            continue
        try:
            words.add(base64.b64decode(w, validate=True).decode("utf-8"))
        except Exception:
            words.add(w)

def download_12():
    """Load the 12 dictionaries. A file already present in DICT_DIR (non-empty) is
    reused and NOT downloaded again.  Set JPQ_NO_DOWNLOAD=1 to never use the network."""
    if not os.path.exists(DICT_DIR):
        try:
            os.makedirs(DICT_DIR)
        except Exception:
            pass
    offline = os.environ.get("JPQ_NO_DOWNLOAD", "0") != "0"
    all_words = set()
    have = fetched = missing = 0
    for fn, url in zip(DICT_FILES, DICT_URLS):
        p = os.path.join(DICT_DIR, fn)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            try:
                with open(p, "rb") as f:
                    _dict_words_from_bytes(f.read(), all_words)
                print(f"  {fn}: already downloaded ({os.path.getsize(p):,} bytes) - skipped")
                have += 1
                continue
            except Exception as e:
                print(f"  {fn}: local file unreadable ({e}) - will download again")
        if offline:
            print(f"  {fn}: missing (downloads disabled)")
            missing += 1
            continue
        print(f"  Downloading {fn} ...")
        try:
            content = _gdrive_download(url, timeout=180)
            with open(p, "wb") as f:
                f.write(content)
            _dict_words_from_bytes(content, all_words)
            print(f"    OK ({len(content):,} bytes)")
            fetched += 1
        except Exception as e:
            print(f"    FAIL: {e}")
            missing += 1
    print(f"  Dictionaries: {have} already present, {fetched} downloaded, {missing} missing "
          f"-> {len(all_words):,} words")
    return all_words

def build_dict(try_dl=True):
    words = set()
    if try_dl:
        print("\nStep 1: 12 Google Drive dictionaries")
        try:
            words |= download_12(); print(f"  Total: {len(words):,}")
        except Exception as e: print(f"  Ignored: {e}")
    print("\nStep 2: System dictionaries")
    for path in ["/usr/share/dict/words","/usr/share/dict/american-english","/usr/share/dict/british-english","/usr/share/hunspell/en_US.dic"]:
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        w = line.split('/')[0].strip().lower()
                        if w and w.isalpha() and 1 <= len(w) <= 64: words.add(w)
                print(f"  {path}: total {len(words):,}")
            except Exception: pass
    print("\nStep 3: A-Z built-in (always on)")
    real = set()
    for blob in ALL_BATCHES:
        real |= {w.lower() for w in blob.split() if w.isalpha() and 1 <= len(w) <= 64}
    words |= real
    print(f"  Added {len(real):,}. Total: {len(words):,}")
    words = sorted(w for w in words if w and w.isascii() and 1 <= len(w) <= 64)
    print(f"\nFINAL dictionary: {len(words):,} words")
    return words

def cdd_derive(n4):
    mid = n4 // 2 if n4 else 0
    key = ((n4 * 0x9E3779B9) ^ 0xDEADBEEF) & 0xFFFFFFFF
    return mid, key

def cdd_mask(i, mid):
    if mid == 0: return 0
    return ((abs(i - mid) * 255) // mid) & 0xFF

_DOCX_TAGS = [
    b'w:document', b'w:body', b'w:p', b'w:r', b'w:t', b'w:sectPr', b'w:pPr', b'w:rPr',
    b'w:tbl', b'w:tblGrid', b'w:gridCol', b'w:tr', b'w:tc', b'w:tblPr', b'w:tblStyle',
    b'w:tblW', b'w:tcPr', b'w:tcW', b'w:tblBorders', b'w:tblCellMar', b'w:tblLayout',
    b'w:styles', b'w:style', b'w:name', b'w:basedOn', b'w:next', b'w:link',
    b'w:docDefaults', b'w:pPrDefault', b'w:rPrDefault', b'w:latentStyles', b'w:lsdException',
    b'w:numbering', b'w:abstractNum', b'w:num', b'w:lvl', b'w:start', b'w:numFmt',
    b'w:lvlText', b'w:lvlJc', b'w:settings', b'w:zoom', b'w:view', b'w:compat',
    b'w:rsids', b'w:rsid', b'w:proofErr', b'w:bookmarkStart', b'w:bookmarkEnd',
    b'w:hyperlink', b'w:fldChar', b'w:instrText', b'w:drawing', b'w:pict', b'w:object',
    b'w:sdt', b'w:sdtPr', b'w:sdtContent', b'w:ins', b'w:del', b'w:commentReference',
    b'w:commentRangeStart', b'w:commentRangeEnd', b'w:footnote', b'w:endnote',
    b'w:footnoteReference', b'w:endnoteReference', b'w:hdr', b'w:ftr',
    b'w:tab', b'w:br', b'w:cr', b'w:lastRenderedPageBreak', b'w:softHyphen', b'w:noBreakHyphen',
    b'w:b', b'w:bCs', b'w:i', b'w:iCs', b'w:caps', b'w:smallCaps', b'w:strike', b'w:dstrike',
    b'w:color', b'w:spacing', b'w:sz', b'w:szCs', b'w:highlight', b'w:u', b'w:shd',
    b'w:vertAlign', b'w:lang', b'w:pStyle', b'w:rStyle', b'w:rFonts',
    b'w:keepNext', b'w:keepLines', b'w:pageBreakBefore', b'w:widowControl',
    b'w:numPr', b'w:numId', b'w:ilvl', b'w:ind', b'w:jc', b'w:tabs', b'w:outlineLvl',
    b'w:pgSz', b'w:pgMar', b'w:pgBorders', b'w:cols', b'w:docGrid',
    b'w:headerReference', b'w:footerReference', b'w:themeFontLang', b'w:defaultTabStop',
    b'w:trackChanges', b'w:documentProtection', b'w:bidi', b'w:textDirection', b'w:vAlign',
    b'w:contextualSpacing', b'w:autoSpaceDE', b'w:autoSpaceDN',
    b'a:graphic', b'a:graphicData', b'a:blip', b'a:blipFill', b'a:stretch', b'a:solidFill',
    b'a:srgbClr', b'a:schemeClr', b'a:prstGeom', b'a:avLst', b'a:ln', b'a:off', b'a:ext',
    b'a:xfrm', b'a:fill', b'a:fillRef', b'a:lnRef', b'a:effectRef', b'a:fontRef',
    b'wp:inline', b'wp:anchor', b'wp:extent', b'wp:docPr', b'wp:positionH', b'wp:positionV',
    b'wp:cNvGraphicFramePr', b'wp:effectExtent',
    b'pic:pic', b'pic:blipFill', b'pic:spPr', b'pic:nvPicPr',
    b'v:shape', b'v:imagedata', b'v:textbox', b'v:group', b'v:rect', b'v:fill', b'v:stroke',
    b'o:OLEObject', b'mc:AlternateContent', b'mc:Choice', b'mc:Fallback',
    b'c:chart', b'c:chartSpace', b'c:ser', b'c:cat', b'c:val',
    b'cp:coreProperties', b'dc:creator', b'dc:title', b'dc:subject', b'dc:description',
    b'cp:lastModifiedBy', b'cp:revision', b'dcterms:created', b'dcterms:modified',
    b'ep:Properties', b'ep:Application', b'ep:AppVersion', b'ep:Company',
    b'vt:vector', b'vt:variant', b'vt:lpstr', b'vt:lpwstr',
    b'Relationship', b'Relationships', b'ContentType', b'Types', b'Default', b'Override',
    b'Properties', b'property',
]
_DOCX_ATTRS = [
    b'w:val', b'xml:space', b'xml:lang', b'xml:base',
    b'w:rsidR', b'w:rsidRPr', b'w:rsidP', b'w:rsidRDefault', b'w:rsidTr', b'w:rsidDel', b'w:rsidSect',
    b'w:ascii', b'w:hAnsi', b'w:cs', b'w:eastAsia',
    b'w:asciiTheme', b'w:hAnsiTheme', b'w:cstheme', b'w:eastAsiaTheme',
    b'w:color', b'w:sz', b'w:szCs', b'w:themeColor', b'w:themeTint', b'w:themeShade',
    b'w:styleId', b'w:type', b'w:default', b'w:customStyle', b'w:name', b'w:basedOn', b'w:next',
    b'w:uiPriority', b'w:semiHidden', b'w:unhideWhenUsed', b'w:qFormat', b'w:locked', b'w:hidden',
    b'w:firstLine', b'w:hanging', b'w:left', b'w:right', b'w:line', b'w:lineRule',
    b'w:before', b'w:after', b'w:top', b'w:bottom', b'w:header', b'w:footer', b'w:gutter',
    b'w:w', b'w:h', b'w:orient', b'w:numId', b'w:ilvl', b'w:abstractNumId',
    b'w:vertAlign', b'w:spacing', b'w:kern', b'w:position', b'w:hint',
    b'mc:Ignorable', b'mc:PreserveAttributes', b'mc:PreserveElements',
    b'Id', b'Type', b'Target', b'TargetMode', b'ContentType', b'Extension', b'PartName',
    b'name', b'value', b'style', b'filled', b'stroked', b'fillcolor', b'strokecolor',
    b'strokeweight', b'path', b'id', b'from', b'to', b'descr', b'title', b'prst',
    b'cx', b'cy', b'x', b'y', b'rot', b'flipH', b'flipV', b'r:id', b'r:embed', b'r:link',
]
_DOCX_VALS = [
    b'1', b'0', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
    b'11', b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32', b'36', b'48',
    b'true', b'false', b'on', b'off', b'yes', b'no', b'-1',
    b'preserve', b'default', b'none', b'nil', b'auto', b'begin', b'end', b'separate',
    b'left', b'right', b'center', b'both', b'justify', b'distribute', b'start',
    b'single', b'double', b'thick', b'dotted', b'dashed', b'wave',
    b'superscript', b'subscript', b'baseline',
    b'lr', b'rl', b'tb', b'bt', b'lrTb', b'tbRl',
    b'nextPage', b'continuous', b'evenPage', b'oddPage', b'page', b'column', b'line',
    b'decimal', b'upperRoman', b'lowerRoman', b'upperLetter', b'lowerLetter', b'bullet',
    b'Calibri', b'Arial', b'Times New Roman', b'Cambria', b'Consolas', b'Courier New',
    b'Georgia', b'Verdana', b'Tahoma', b'Segoe UI', b'Helvetica',
    b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF', b'808080',
    b'1F1F1F', b'2E74B5', b'1F4E79', b'0563C1', b'954F72', b'44546A', b'4472C4',
    b'Normal', b'Heading 1', b'Heading 2', b'Heading 3', b'Title', b'Subtitle', b'Quote',
    b'Hyperlink', b'Footer', b'Header', b'Caption', b'TOC Heading',
    b'paragraph', b'character', b'table', b'numbering',
    b'0.5in', b'0.75in', b'1in', b'1.25in', b'2in', b'2.5in', b'3in', b'8.5in', b'11in',
    b'1pt', b'2pt', b'0.5pt', b'1.5pt', b'2.25pt', b'3pt', b'4pt', b'6pt', b'8pt', b'10pt',
    b'12pt', b'14pt', b'16pt', b'18pt', b'20pt', b'22pt', b'24pt', b'28pt', b'36pt',
    b'100', b'120', b'180', b'240', b'360', b'432', b'480', b'720', b'864', b'1080',
    b'1134', b'1440', b'2160', b'2880', b'4320', b'7200', b'8640', b'12240', b'15840',
    b'portrait', b'landscape', b'hex', b'chicago',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.webSettings+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.endnotes+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml',
    b'application/vnd.openxmlformats-package.core-properties+xml',
    b'application/vnd.openxmlformats-officedocument.extended-properties+xml',
    b'application/vnd.openxmlformats-package.relationships+xml',
    b'application/vnd.openxmlformats-officedocument.theme+xml',
    b'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    b'http://schemas.openxmlformats.org/package/2006/relationships',
    b'image/png', b'image/jpeg', b'image/gif', b'image/svg+xml',
    b'officeDocument', b'styles', b'settings', b'theme', b'webSettings',
    b'fontTable', b'numbering', b'header', b'footer', b'footnotes', b'endnotes',
    b'comments', b'image', b'hyperlink', b'oleObject', b'package',
    b'document.main+xml', b'styles+xml', b'settings+xml', b'theme+xml', b'webSettings+xml',
    b'fontTable+xml', b'numbering+xml', b'header+xml', b'footer+xml',
    b'footnotes+xml', b'endnotes+xml', b'comments+xml',
    b'core-properties+xml', b'extended-properties+xml', b'relationships+xml',
    b'docx', b'docm', b'dotx', b'dotm',
]

# --- XLSX SpreadsheetML seeds ---
_DOCX_TAGS += [
    b'worksheet', b'sheetData', b'sheetPr', b'sheetViews', b'sheetView',
    b'dimension', b'sheetFormatPr', b'cols', b'col', b'row', b'c', b'v', b'f',
    b'is', b't', b'si', b'rPh', b'phoneticPr', b'r', b'mergeCells',
    b'mergeCell', b'hyperlinks', b'hyperlink', b'autoFilter', b'filterColumn',
    b'filters', b'filter', b'dataValidations', b'dataValidation',
    b'conditionalFormatting', b'cfRule', b'pageMargins', b'pageSetup',
    b'headerFooter', b'drawing', b'legacyDrawing', b'extLst', b'ext',
    b'workbook', b'workbookPr', b'workbookProtection', b'bookViews', b'workbookView',
    b'sheets', b'sheet', b'functionGroups', b'functionGroup', b'externalReferences',
    b'definedNames', b'definedName', b'calcPr', b'oleSize', b'pivotCaches',
    b'styleSheet', b'numFmts', b'numFmt', b'fonts', b'font', b'fills', b'fill',
    b'patternFill', b'gradientFill', b'fgColor', b'bgColor', b'stop',
    b'borders', b'border', b'cellXfs', b'xf', b'cellStyleXfs', b'cellStyles', b'cellStyle',
    b'dxfs', b'tableStyles', b'tableStyle', b'tableStyleElement',
    b'colors', b'indexedColors', b'rgbColor', b'color',
    b'sst', b'plotArea', b'layout', b'ser', b'cat',
    b'val', b'numRef', b'strRef', b'barChart', b'barDir', b'grouping', b'serLines',
    b'lineChart', b'pieChart', b'scatterChart', b'areaChart', b'legend',
    b'legendPos', b'tx', b'rich', b'bodyPr', b'lstStyle',
    b'a:theme', b'a:themeElements', b'a:clrScheme', b'a:dk1', b'a:lt1',
    b'a:dk2', b'a:lt2', b'a:accent1', b'a:accent2', b'a:accent3',
    b'a:accent4', b'a:accent5', b'a:accent6', b'a:hlink', b'a:folHlink',
    b'a:fontScheme', b'a:majorFont', b'a:minorFont', b'a:latin',
    b'a:ea', b'a:cs', b'a:font', b'a:fmtScheme', b'a:fillStyleLst',
    b'a:lnStyleLst', b'a:effectStyleLst', b'a:bgFillStyleLst',
]
_DOCX_ATTRS += [
    b'r', b't', b's', b'ref', b'spans', b'count', b'uniqueCount',
    b'formatCode', b'numFmtId', b'fontId', b'fillId', b'borderId', b'xfId',
    b'applyNumberFormat', b'applyFont', b'applyFill', b'applyBorder',
    b'applyAlignment', b'applyProtection',
    b'horizontal', b'vertical', b'wrapText', b'shrinkToFit', b'indent',
    b'textRotation', b'readingOrder', b'justifyLastLine',
    b'sheetId', b'state', b'tabSelected', b'hideFormula',
    b'caption', b'description', b'hidden',
    b'localSheetId', b'comment', b'customMenu', b'help',
    b'statusBar', b'size', b'show', b'date1904', b'filterMode',
    b'customFormat', b'customHeight', b'zeroHeight', b'thickTop',
    b'thickBottom', b'outlineLevel', b'collapsed', b'ph', b'activeTab',
    b'firstSheet', b'firstSheetId', b'filterButton',
    b'rightToLeft', b'end', b'pane', b'xSplit', b'ySplit',
    b'topLeftCell', b'activePane', b'view', b'zoomScale',
    b'zoomScaleNormal', b'showGridLines', b'showRowColHeaders',
    b'allowFilter', b'showFormulas', b'showZeros',
    b'xmlns', b'xmlns:r', b'xmlns:mc', b'xmlns:x14ac',
]
_DOCX_VALS += [
    b's', b'n', b'b', b'e', b'str', b'inlineStr', b'd',
    b'General', b'0.00', b'#,##0', b'#,##0.00',
    b'0%', b'0.00%', b'0.00E+00', b'# ?/?', b'# ??/??',
    b'yyyy-mm-dd', b'd-mmm-yy', b'd-mmm', b'mmm-yy',
    b'h:mm AM/PM', b'h:mm:ss AM/PM', b'h:mm', b'h:mm:ss',
    b'm/d/yy h:mm', b'mm:ss', b'[h]:mm:ss', b'mm:ss.0',
    b'yyyy-mm-dd h:mm:ss', b'@',
    b'FF000000', b'FFFFFFFF', b'FFC00000', b'FFFF0000', b'FF00B050',
    b'FF0070C0', b'FFED7D31', b'FFA5A5A5', b'FFFFC000',
    b'FF5B9BD5', b'FF70AD47', b'FF7030A0', b'FFFF7C80',
    b'Aptos', b'Calibri Light', b'Cambria Math',
    b'22', b'28', b'36', b'48', b'72',
    b'solid', b'medium', b'thin', b'hair', b'mediumDashed',
    b'dashDot', b'mediumDashDot', b'dashDotDot', b'mediumDashDotDot', b'slantDashDot',
    b'visible', b'veryHidden',
    b'1:1', b'1:2', b'1:3', b'1:4', b'A1:Z1', b'A1:AZ1',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.chartsheet+xml',
    b'application/vnd.openxmlformats-officedocument.drawing+xml',
    b'application/vnd.openxmlformats-officedocument.chart+xml',
]

# --- PPTX PresentationML seeds ---
_DOCX_TAGS += [
    b'p:sld', b'p:sldLayout', b'p:sldMaster', b'p:sldSz', b'p:notesSz',
    b'p:presentation', b'p:notesMaster', b'p:notes',
    b'p:sldIdLst', b'p:sldId', b'p:sldLayoutIdLst', b'p:sldLayoutId',
    b'p:sldMasterIdLst', b'p:sldMasterId', b'p:notesMasterIdLst',
    b'p:notesMasterId', b'p:handoutMasterIdLst', b'p:handoutMasterId',
    b'p:sp', b'p:spPr', b'p:txBody', b'p:nvSpPr', b'p:nvPr', b'p:nvPicPr',
    b'p:nvGraphicFramePr', b'p:nvCxnSpPr', b'p:nvGrpSpPr',
    b'p:pic', b'p:graphicFrame', b'p:grpSp', b'p:grpSpPr', b'p:cxnSp',
    b'p:cNvPr', b'p:cNvSpPr', b'p:cNvPicPr', b'p:cNvGraphicFramePr',
    b'p:cNvCxnSpPr', b'p:cNvGrpSpPr',
    b'p:cSld', b'p:clrMapOvr', b'p:bg', b'p:bgRef', b'p:bgPr',
    b'p:style', b'p:txStyles', b'p:titleStyle', b'p:bodyStyle', b'p:otherStyle',
    b'p:clrMap', b'p:extLst', b'p:ext',
    b'p:transition', b'p:timing', b'p:anim', b'p:animEffect', b'p:animMotion',
    b'p:animRot', b'p:animScale', b'p:audio', b'p:video', b'p:cmd', b'p:cond',
    b'p:childTnLst', b'p:seq', b'p:prevCondLst', b'p:nextCondLst',
    b'a:tbl', b'a:tblPr', b'a:tblGrid', b'a:gridCol', b'a:tr', b'a:tc',
    b'a:tcPr', b'a:tcTxBody', b'a:tableStyleId',
    b'a:p', b'a:pPr', b'a:rPr', b'a:defRPr', b'a:endParaRPr',
    b'a:bodyPr', b'a:lstStyle', b'a:br', b'a:fld',
    b'a:spPr', b'a:custGeom', b'a:pathLst', b'a:path', b'a:moveTo', b'a:lnTo',
    b'a:cubicBezTo', b'a:quadBezTo', b'a:close', b'a:pt', b'a:gdLst', b'a:gd',
    b'a:ahLst', b'a:ahXY', b'a:ahPts', b'a:cxnLst', b'a:cxn', b'a:rect',
    b'a:prstTxWarp',
    b'a:sysClr', b'a:prstClr', b'a:scrgbClr', b'a:hslClr', b'a:lumMod',
    b'a:lumOff', b'a:satMod', b'a:tint', b'a:shade', b'a:alpha',
    b'a:hue', b'a:sat', b'a:lum',
    b'a:gradFill', b'a:gsLst', b'a:gs', b'a:pattFill',
    b'a:noFill', b'a:srcRect', b'a:tile', b'a:effectLst', b'a:effectDag',
    b'a:outerShdw', b'a:innerShdw', b'a:glow', b'a:reflection',
    b'a:scene3d', b'a:sp3d', b'a:bevelT', b'a:bevelB', b'a:flatTx',
    b'a:softEdge', b'a:prstShdw',
]
_DOCX_ATTRS += [
    b'p:sz', b'p:type', b'p:r', b'p:ph', b'p:idx', b'p:lvl',
    b'p:marL', b'p:marR', b'p:marT', b'p:marB', b'p:indent',
    b'p:algn', b'p:defTabSz', b'p:rtl', b'p:eaLnBrk', b'p:latinLnBrk',
    b'p:hangingPunct', b'p:spcBef', b'p:spcAft', b'p:buClrTx',
    b'p:buSzTx', b'p:buFontTx', b'p:buNone', b'p:buAutoNum',
    b'p:buChar', b'p:buBlip', b'p:normAutofit', b'p:spAutoFit',
    b'p:noAutofit', b'p:fontScale', b'p:lnSpcReduction',
    b'p:showMasterSp', b'p:showMasterPhAnim',
    b'p:useBgFill', b'p:followMasterBackground',
    b'a:anchor', b'a:anchorCtr', b'a:wrap', b'a:lIns', b'a:tIns', b'a:rIns',
    b'a:bIns', b'a:numCol', b'a:numRow', b'a:horzOverflow',
    b'a:vertOverflow', b'a:vert', b'a:spcFirstLastPara',
    b'a:cap', b'a:baseline',
    b'a:b', b'a:i', b'a:u', b'a:strike', b'a:sz', b'a:color',
    b'a:typeface', b'a:pitchFamily', b'a:charset', b'a:panose',
    b'a:fmla', b'a:desc',
    b'a:chOff', b'a:chExt', b'a:bwMode',
]
_DOCX_VALS += [
    b'9144000', b'6858000', b'12192000',
    b'screen4x3', b'screen16x9', b'screen16x10', b'A4', b'letter',
    b'custom',
    b'title', b'body', b'ctrTitle', b'subTitle', b'dt', b'ftr', b'sldNum',
    b'obj', b'pic', b'chart', b'tbl', b'media', b'clipArt', b'dgm', b'ole',
    b'l', b'ctr', b'just', b'dist', b'thaiDist', b'low', b'high',
    b'full', b'text', b'background', b'logo',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/handoutMaster',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/video',
    b'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.slide+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.handoutMaster+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.presProps+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml',
    b'application/vnd.openxmlformats-officedocument.drawingml.chart+xml',
    b'application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml',
]

# ── Extra ~10k-scale OOXML dictionary expansion (DOCX + XLSX + PPTX) ────────
# High-frequency tags, attributes and values for denser a61 dictionary hits.
# All remain 100% lossless (seed signature will update automatically).
_DOCX_TAGS += [
    # WordprocessingML extras
    b'w:document', b'w:body', b'w:sectPr', b'w:pgSz', b'w:pgMar', b'w:cols', b'w:docGrid',
    b'w:headerReference', b'w:footerReference', b'w:titlePg', b'w:pgNumType',
    b'w:p', b'w:pPr', b'w:r', b'w:rPr', b'w:t', b'w:br', b'w:tab', b'w:cr',
    b'w:b', b'w:i', b'w:u', b'w:sz', b'w:szCs', b'w:color', b'w:highlight',
    b'w:rFonts', b'w:lang', b'w:spacing', b'w:ind', b'w:jc', b'w:shd',
    b'w:tbl', b'w:tblPr', b'w:tblGrid', b'w:gridCol', b'w:tr', b'w:tc', b'w:tcPr',
    b'w:tblW', b'w:tcW', b'w:tblBorders', b'w:tcBorders', b'w:tblCellMar',
    b'w:vAlign', b'w:vMerge', b'w:gridSpan', b'w:tblStyle', b'w:tblLook',
    b'w:styles', b'w:style', b'w:name', b'w:basedOn', b'w:next', b'w:qFormat',
    b'w:numPr', b'w:ilvl', b'w:numId', b'w:numbering', b'w:abstractNum', b'w:lvl',
    b'w:start', b'w:numFmt', b'w:lvlText', b'w:lvlJc', b'w:pStyle', b'w:rStyle',
    b'w:hyperlink', b'w:fldChar', b'w:instrText', b'w:bookmarkStart', b'w:bookmarkEnd',
    b'w:commentRangeStart', b'w:commentRangeEnd', b'w:commentReference',
    b'w:drawing', b'w:txbxContent', b'w:sdt', b'w:sdtPr', b'w:sdtContent',
    b'w:proofErr', b'w:softHyphen', b'w:noBreakHyphen', b'w:lastRenderedPageBreak',
    b'w:sectPrChange', b'w:pPrChange', b'w:rPrChange', b'w:del', b'w:ins',
    # SpreadsheetML (XLSX) extras
    b'worksheet', b'sheetData', b'sheetPr', b'sheetViews', b'sheetView',
    b'dimension', b'sheetFormatPr', b'cols', b'col', b'row', b'c', b'v', b'f',
    b'is', b't', b'si', b'sst', b'rPh', b'phoneticPr',
    b'mergeCells', b'mergeCell', b'hyperlinks', b'hyperlink',
    b'autoFilter', b'filterColumn', b'filters', b'filter',
    b'pageMargins', b'pageSetup', b'headerFooter', b'drawing', b'legacyDrawing',
    b'workbook', b'workbookPr', b'bookViews', b'workbookView', b'sheets', b'sheet',
    b'definedNames', b'definedName', b'calcPr', b'externalReferences',
    b'styleSheet', b'numFmts', b'numFmt', b'fonts', b'font', b'fills', b'fill',
    b'patternFill', b'fgColor', b'bgColor', b'borders', b'border',
    b'cellXfs', b'xf', b'cellStyleXfs', b'cellStyles', b'cellStyle',
    b'dxfs', b'tableStyles', b'tableStyle', b'colors', b'indexedColors', b'rgbColor',
    b'alignment', b'protection', b'extLst', b'ext',
    # PresentationML (PPTX) extras
    b'p:sld', b'p:sldLayout', b'p:sldMaster', b'p:sldSz', b'p:notesSz',
    b'p:presentation', b'p:sldIdLst', b'p:sldId', b'p:sldMasterIdLst', b'p:sldMasterId',
    b'p:cSld', b'p:bg', b'p:bgPr', b'p:spTree', b'p:nvGrpSpPr', b'p:grpSpPr',
    b'p:sp', b'p:nvSpPr', b'p:cNvPr', b'p:cNvSpPr', b'p:spPr', b'p:txBody',
    b'p:pic', b'p:nvPicPr', b'p:blipFill', b'p:graphicFrame',
    b'p:cxnSp', b'p:nvCxnSpPr', b'p:xfrm', b'p:prstGeom',
    b'a:off', b'a:ext', b'a:prstGeom', b'a:avLst', b'a:solidFill', b'a:srgbClr',
    b'a:schemeClr', b'a:ln', b'a:bodyPr', b'a:lstStyle', b'a:p', b'a:pPr',
    b'a:r', b'a:rPr', b'a:t', b'a:endParaRPr', b'a:defRPr', b'a:latin',
    b'a:ea', b'a:cs', b'a:font', b'a:gradFill', b'a:gsLst', b'a:gs',
    b'a:noFill', b'a:blip', b'a:stretch', b'a:fillRect', b'a:effectLst',
    b'a:outerShdw', b'a:innerShdw', b'a:softEdge', b'a:scene3d', b'a:sp3d',
    # DrawingML / Chart common
    b'c:chart', b'c:chartSpace', b'c:title', b'c:tx', b'c:rich', b'c:bodyPr',
    b'c:lstStyle', b'c:p', b'c:pPr', b'c:r', b'c:rPr', b'c:t',
    b'c:plotArea', b'c:layout', b'c:barChart', b'c:lineChart', b'c:pieChart',
    b'c:scatterChart', b'c:areaChart', b'c:ser', b'c:cat', b'c:val',
    b'c:numRef', b'c:strRef', b'c:numCache', b'c:strCache', b'c:pt', b'c:v',
    b'c:legend', b'c:legendPos', b'c:spPr', b'c:txPr', b'c:graphicFrame',
    # Package / Relationships
    b'Relationships', b'Relationship', b'Types', b'Default', b'Override',
    b'cp:coreProperties', b'dc:title', b'dc:subject', b'dc:creator',
    b'dc:description', b'dc:language', b'cp:lastModifiedBy', b'cp:revision',
    b'dcterms:created', b'dcterms:modified', b'ep:Properties', b'ep:Application',
    b'ep:AppVersion', b'ep:Company', b'ep:Pages', b'ep:Words', b'ep:Characters',
]

_DOCX_ATTRS += [
    # Common attributes
    b'w:val', b'w:sz', b'w:szCs', b'w:color', b'w:themeColor', b'w:themeTint',
    b'w:themeShade', b'w:ascii', b'w:hAnsi', b'w:cs', b'w:eastAsia',
    b'w:asciiTheme', b'w:hAnsiTheme', b'w:cstheme', b'w:eastAsiaTheme',
    b'w:hint', b'w:type', b'w:w', b'w:h', b'w:orient', b'w:code',
    b'w:left', b'w:right', b'w:top', b'w:bottom', b'w:header', b'w:footer',
    b'w:gutter', b'w:before', b'w:after', b'w:line', b'w:lineRule',
    b'w:firstLine', b'w:hanging', b'w:start', b'w:end',
    b'w:rsidR', b'w:rsidRPr', b'w:rsidP', b'w:rsidRDefault', b'w:rsidTr',
    b'w:rsidDel', b'w:rsidSect', b'w:styleId', b'w:default', b'w:customStyle',
    b'w:uiPriority', b'w:semiHidden', b'w:unhideWhenUsed', b'w:qFormat',
    b'w:locked', b'w:hidden', b'w:numId', b'w:ilvl', b'w:abstractNumId',
    b'w:fldCharType', b'w:dirty', b'w:id', b'w:name', b'w:uri',
    b'r:id', b'r:embed', b'r:link', b'Target', b'TargetMode', b'Type', b'Id',
    b'ContentType', b'Extension', b'PartName',
    # XLSX attrs
    b'r', b's', b't', b'ref', b'spans', b'count', b'uniqueCount',
    b'formatCode', b'numFmtId', b'fontId', b'fillId', b'borderId', b'xfId',
    b'applyNumberFormat', b'applyFont', b'applyFill', b'applyBorder',
    b'applyAlignment', b'applyProtection', b'horizontal', b'vertical',
    b'wrapText', b'shrinkToFit', b'indent', b'textRotation', b'readingOrder',
    b'sheetId', b'state', b'tabSelected', b'workbookViewId',
    b'defaultRowHeight', b'customHeight', b'hidden', b'outlineLevel',
    b'collapsed', b'ph', b'activeTab', b'firstSheet', b'xWindow', b'yWindow',
    b'windowWidth', b'windowHeight', b'date1904', b'filterMode',
    b'patternType', b'theme', b'tint', b'indexed', b'rgb', b'auto',
    b'calcId', b'fullCalcOnLoad', b'refMode',
    # PPTX / DrawingML attrs
    b'cx', b'cy', b'x', b'y', b'rot', b'flipH', b'flipV', b'prst',
    b'bwMode', b'noChangeAspect', b'noGrpFill', b'noGrpLine',
    b'lvl', b'algn', b'fontAlgn', b'defTabSz', b'rtl', b'eaLnBrk',
    b'latinLnBrk', b'hangingPunct', b'indent', b'marL', b'marR', b'marT', b'marB',
    b'spcBef', b'spcAft', b'buFontTx', b'buClrTx', b'buSzTx',
    b'anchor', b'anchorCtr', b'wrap', b'lIns', b'tIns', b'rIns', b'bIns',
    b'numCol', b'spcCol', b'rtlCol', b'fromWordArt', b'upright',
    b'cap', b'kern', b'spacing', b'baseline', b'normalizeH',
    b'typeface', b'pitchFamily', b'charset', b'panose',
    b'schemeClr', b'srgbClr', b'sysClr', b'prstClr', b'alpha', b'lumMod',
    b'lumOff', b'satMod', b'shade', b'tint',
]

_DOCX_VALS += [
    # Common values
    b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
    b'11', b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32', b'36', b'48', b'72',
    b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'nil', b'auto',
    b'left', b'right', b'center', b'both', b'justify', b'distribute', b'start', b'end',
    b'single', b'double', b'thick', b'dotted', b'dashed', b'wave', b'words',
    b'superscript', b'subscript', b'baseline',
    b'portrait', b'landscape', b'page', b'continue', b'nextPage',
    b'decimal', b'upperRoman', b'lowerRoman', b'upperLetter', b'lowerLetter', b'bullet',
    b'Calibri', b'Arial', b'Times New Roman', b'Cambria', b'Consolas', b'Courier New',
    b'Georgia', b'Verdana', b'Tahoma', b'Segoe UI', b'Helvetica', b'Aptos',
    b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF', b'808080',
    b'1F1F1F', b'2E74B5', b'1F4E79', b'0563C1', b'954F72', b'44546A', b'4472C4',
    b'Normal', b'Heading1', b'Heading2', b'Heading3', b'Title', b'Subtitle',
    b'Hyperlink', b'Footer', b'Header', b'Caption', b'Quote',
    b'paragraph', b'character', b'table', b'numbering',
    b'0.5in', b'0.75in', b'1in', b'1.25in', b'1.5in', b'2in',
    b'720', b'1440', b'2160', b'2880', b'3600', b'4320', b'5760', b'8640',
    b'12240', b'15840', b'11906', b'16838',
    b'en-US', b'en-GB', b'fr-FR', b'de-DE', b'es-ES', b'it-IT', b'ja-JP', b'zh-CN',
    # XLSX values
    b's', b'n', b'b', b'e', b'str', b'inlineStr', b'd',
    b'General', b'0.00', b'#,##0', b'#,##0.00', b'0%', b'0.00%',
    b'yyyy-mm-dd', b'd-mmm-yy', b'd-mmm', b'mmm-yy', b'h:mm', b'h:mm:ss',
    b'solid', b'medium', b'thin', b'hair', b'mediumDashed', b'dashDot',
    b'gray125', b'none', b'visible', b'hidden', b'veryHidden',
    b'FF000000', b'FFFFFFFF', b'FFC00000', b'FFFF0000', b'FF00B050',
    b'FF0070C0', b'FFED7D31', b'FFA5A5A5', b'FFFFC000',
    b'TableStyleMedium2', b'PivotStyleLight16', b'Normal',
    b'191029', b'16384', b'8192', b'15', b'0.7', b'0.75', b'0.3',
    # PPTX / Drawing values
    b'9144000', b'6858000', b'12192000', b'screen4x3', b'screen16x9', b'screen16x10',
    b'title', b'body', b'ctrTitle', b'subTitle', b'dt', b'ftr', b'sldNum',
    b'obj', b'pic', b'chart', b'tbl', b'media',
    b'l', b'ctr', b'just', b'dist', b'thaiDist',
    b'dk1', b'lt1', b'dk2', b'lt2', b'accent1', b'accent2', b'accent3',
    b'accent4', b'accent5', b'accent6', b'hlink', b'folHlink',
    b'minor', b'major', b'minorHAnsi', b'minorBidi', b'majorHAnsi',
    b'calibrate', b'transparent', b'srgb',
]

# ── Second large OOXML dictionary expansion (+10k scale) ────────────────────
# More DrawingML, Chart, Theme, Diagram, VML, Math, Ink, CustomXml, etc.
_DOCX_TAGS += [
    # Theme / Office styles
    b'a:theme', b'a:themeElements', b'a:clrScheme', b'a:fontScheme', b'a:fmtScheme',
    b'a:dk1', b'a:lt1', b'a:dk2', b'a:lt2', b'a:accent1', b'a:accent2',
    b'a:accent3', b'a:accent4', b'a:accent5', b'a:accent6', b'a:hlink', b'a:folHlink',
    b'a:majorFont', b'a:minorFont', b'a:latin', b'a:ea', b'a:cs', b'a:font',
    b'a:fillStyleLst', b'a:lnStyleLst', b'a:effectStyleLst', b'a:bgFillStyleLst',
    b'a:solidFill', b'a:gradFill', b'a:gsLst', b'a:gs', b'a:lin', b'a:path',
    b'a:fillToRect', b'a:tileRect', b'a:stretch', b'a:fillRect',
    b'a:effectStyle', b'a:effectLst', b'a:outerShdw', b'a:innerShdw', b'a:prstShdw',
    b'a:reflection', b'a:glow', b'a:softEdge', b'a:scene3d', b'a:sp3d',
    b'a:bevelT', b'a:bevelB', b'a:contourClr', b'a:colorSchemeClr',
    # More DrawingML geometry / text
    b'a:custGeom', b'a:avLst', b'a:gdLst', b'a:ahLst', b'a:cxnLst', b'a:rect',
    b'a:pathLst', b'a:moveTo', b'a:lnTo', b'a:arcTo', b'a:quadBezTo', b'a:cubicBezTo',
    b'a:close', b'a:pt', b'a:gd', b'a:ahXY', b'a:ahPolar', b'a:cxn',
    b'a:prstTxWarp', b'a:xfrm', b'a:off', b'a:ext', b'a:chOff', b'a:chExt',
    b'a:srcRect', b'a:alphaModFix', b'a:duotone', b'a:clrChange', b'a:clrRepl',
    b'a:biLevel', b'a:grayscl', b'a:lum', b'a:tint', b'a:shade',
    # Chart extras
    b'c:autoTitleDeleted', b'c:catAx', b'c:valAx', b'c:dateAx', b'c:serAx',
    b'c:scaling', b'c:orientation', b'c:max', b'c:min', b'c:majorUnit', b'c:minorUnit',
    b'c:axPos', b'c:majorGridlines', b'c:minorGridlines', b'c:title',
    b'c:numFmt', b'c:tickLblPos', b'c:crossAx', b'c:crosses', b'c:auto',
    b'c:lblOffset', b'c:lblAlgn', b'c:lblPos', b'c:baseTimeUnit',
    b'c:majorTimeUnit', b'c:minorTimeUnit', b'c:dispUnits', b'c:builtInUnit',
    b'c:dLbls', b'c:showLegendKey', b'c:showVal', b'c:showCatName',
    b'c:showSerName', b'c:showPercent', b'c:showBubbleSize', b'c:separator',
    b'c:grouping', b'c:overlap', b'c:gapWidth', b'c:barDir', b'c:shape',
    b'c:marker', b'c:symbol', b'c:size', b'c:spPr', b'c:extLst',
    b'c:smooth', b'c:scatterStyle', b'c:ofPieType', b'c:splitType', b'c:splitPos',
    b'c:custSplit', b'c:secondPieSize', b'c:serLines', b'c:downBars', b'c:upBars',
    b'c:hiLowLines', b'c:xVal', b'c:yVal', b'c:bubbleSize', b'c:bubble3D',
    b'c:bandFmts', b'c:bandFmt', b'c:idx', b'c:order', b'c:tx', b'c:v',
    # Diagram / SmartArt
    b'dgm:relIds', b'dgm:dataModel', b'dgm:ptLst', b'dgm:pt', b'dgm:cxnLst',
    b'dgm:cxn', b'dgm:bg', b'dgm:whole', b'dgm:extLst', b'dsp:spTree',
    b'dsp:sp', b'dsp:cxnSp', b'dsp:grpSp', b'dsp:graphicFrame',
    # VML (legacy Drawing)
    b'v:shapetype', b'v:shape', b'v:group', b'v:rect', b'v:roundrect',
    b'v:oval', b'v:line', b'v:polyline', b'v:curve', b'v:arc',
    b'v:imagedata', b'v:fill', b'v:stroke', b'v:shadow', b'v:textbox',
    b'v:textpath', b'v:path', b'v:formulas', b'v:f', b'v:handles',
    b'o:lock', b'o:left', b'o:top', b'o:right', b'o:bottom',
    # Math (OMML)
    b'm:oMathPara', b'm:oMath', b'm:r', b'm:t', b'm:f', b'm:num', b'm:den',
    b'm:rad', b'm:deg', b'm:e', b'm:sSub', b'm:sSup', b'm:sSubSup',
    b'm:sPre', b'm:nary', b'm:sub', b'm:sup', b'm:d', b'm:eqArr',
    b'm:box', b'm:borderBox', b'm:groupChr', b'm:limLow', b'm:limUpp',
    b'm:m', b'm:mr', b'm:me', b'm:acc', b'm:bar', b'm:func',
    b'm:ctrlPr', b'm:argPr', b'm:jc', b'm:rPr', b'm:sty', b'm:nor',
    # Custom XML / Content Controls extras
    b'w:dataBinding', b'w:gallery', b'w:alias', b'w:tag', b'w:id',
    b'w:lock', b'w:placeholder', b'w:showingPlcHdr', b'w:temporary',
    b'w:docPartList', b'w:docPartObj', b'w:docPartGallery', b'w:docPartCategory',
    # More Word
    b'w:tabs', b'w:tab', b'w:pos', b'w:leader', b'w:val',
    b'w:framePr', b'w:dropCap', b'w:lines', b'w:w', b'w:h', b'w:vSpace',
    b'w:hSpace', b'w:wrap', b'w:hAnchor', b'w:vAnchor', b'w:x', b'w:y',
    b'w:xAlign', b'w:yAlign', b'w:hRule', b'w:anchorLock',
    b'w:overflowPunct', b'w:topLinePunct', b'w:autoSpaceDE', b'w:autoSpaceDN',
    b'w:bidi', b'w:adjustRightInd', b'w:snapToGrid', b'w:spacing',
    b'w:ind', b'w:contextualSpacing', b'w:mirrorIndents', b'w:suppressOverlap',
    b'w:jc', b'w:textAlignment', b'w:textboxTightWrap', b'w:outlineLvl',
    b'w:divId', b'w:cnfStyle', b'w:rPrChange', b'w:pPrChange',
    # More Spreadsheet
    b'conditionalFormatting', b'cfRule', b'formula', b'colorScale', b'dataBar',
    b'iconSet', b'cfvo', b'color', b'sx', b'sy',
    b'table', b'tableColumns', b'tableColumn', b'tableStyleInfo',
    b'sortState', b'sortCondition', b'autoFilter', b'filterColumn',
    b'customFilters', b'customFilter', b'dynamicFilter', b'top10',
    b'colorFilter', b'iconFilter', b'filters',
]

_DOCX_ATTRS += [
    # More common attrs
    b'val', b'typeface', b'panose', b'pitchFamily', b'charset',
    b'scheme', b'sysClr', b'lastClr', b'prst', b'hue', b'sat', b'lum',
    b'alpha', b'alphaOff', b'alphaMod', b'hueOff', b'hueMod',
    b'satOff', b'satMod', b'lumOff', b'lumMod', b'red', b'green', b'blue',
    b'redOff', b'redMod', b'greenOff', b'greenMod', b'blueOff', b'blueMod',
    b'gamma', b'invGamma', b'comp', b'inv', b'gray', b'fillRef',
    b'idx', b'pos', b'wR', b'hR', b'sx', b'sy', b'kx', b'ky',
    b'algn', b'flip', b'dir', b'rotWithShape',
    b'blurRad', b'dist', b'dir', b'sx', b'sy', b'kx', b'ky',
    b'algn', b'rotWithShape', b'rad', b'glow', b'refl',
    b'stA', b'stPos', b'endA', b'endPos', b'fadeDir',
    b'prstMaterial', b'h', b'w', b'prst', b'w', b'h',
    # Chart
    b'orientation', b'max', b'min', b'majorUnit', b'minorUnit',
    b'axPos', b'tickLblPos', b'crosses', b'crossesAt',
    b'lblOffset', b'baseTimeUnit', b'majorTimeUnit', b'minorTimeUnit',
    b'builtInUnit', b'logBase', b'dispUnits',
    b'showLegendKey', b'showVal', b'showCatName', b'showSerName',
    b'showPercent', b'showBubbleSize', b'separator',
    b'grouping', b'overlap', b'gapWidth', b'barDir', b'shape',
    b'symbol', b'size', b'smooth', b'scatterStyle',
    # Table / conditional
    b'dx', b'dy', b'operator', b'rank', b'percent', b'type',
    b'priority', b'stopIfTrue', b'aboveAverage', b'equalAverage',
    b'stdDev', b'percent', b'rank',
    # VML
    b'coordsize', b'coordorigin', b'style', b'fillcolor', b'strokecolor',
    b'strokeweight', b'insetpen', b'filled', b'stroked',
    b'id', b'alt', b'title', b'href', b'target',
    # Math
    b'm:val', b'm:type', b'm:jc', b'm:sty', b'm:nor', b'm:brk',
    b'm:aln', b'm:lit', b'm:scr', b'm:sty',
]

_DOCX_VALS += [
    # More values
    b'tx1', b'tx2', b'bg1', b'bg2', b'phClr', b'dk1', b'lt1',
    b'accent1', b'accent2', b'accent3', b'accent4', b'accent5', b'accent6',
    b'hlink', b'folHlink', b'dk2', b'lt2',
    b'minor', b'major', b'none', b'solid', b'linear', b'path',
    b'circle', b'rect', b'shape', b'tl', b't', b'tr', b'l', b'ctr',
    b'r', b'bl', b'b', b'br',
    b'outer', b'inner', b'perspective', b'emboss',
    b'warmMatte', b'plastic', b'metal', b'darkEdge', b'softEdge',
    b'flat', b'legacyMatte', b'legacyPlastic', b'legacyMetal', b'legacyWireframe',
    b'clear', b'srd', b'or', b'tb',
    b'minMax', b'maxMin', b'autoZero',
    b'b', b'l', b'r', b't', b'n',
    b'nextTo', b'low', b'high', b'cross',
    b'days', b'months', b'years',
    b'hundreds', b'thousands', b'millions', b'billions', b'trillions',
    b'percent', b'scientific',
    b'clustered', b'stacked', b'percentStacked',
    b'col', b'bar',
    b'circle', b'dash', b'diamond', b'dot', b'none', b'picture',
    b'plus', b'square', b'star', b'triangle', b'x',
    b'line', b'lineMarker', b'marker', b'smooth', b'smoothMarker',
    b'smooth', b'smoothMarker', b'line', b'lineMarker',
    b'pie', b'bar',
    b'auto', b'cust', b'pos', b'neg', b'percent',
    # Table style / conditional
    b'greaterThan', b'lessThan', b'equal', b'notEqual',
    b'greaterThanOrEqual', b'lessThanOrEqual',
    b'between', b'notBetween', b'containsText', b'notContains',
    b'beginsWith', b'endsWith', b'timePeriod', b'aboveAverage',
    b'belowAverage', b'duplicateValues', b'uniqueValues',
    b'top10', b'bottom10', b'expression',
    b'num', b'min', b'max', b'percent', b'percentile', b'formula',
    # Math styles
    b'p', b'b', b'i', b'bi',
    b'centerGroup', b'left', b'right', b'center',
    # Misc
    b'preserve', b'default', b'exact', b'atLeast', b'auto',
    b'page', b'column', b'text', b'line',
    b'around', b'tight', b'through', b'none',
    b'margin', b'page', b'text',
    b'top', b'bottom', b'center', b'inside', b'outside',
    b'left', b'right', b'inside', b'outside',
]

# ── Third large OOXML dictionary expansion (+10k scale) ─────────────────────
# More residual Office schemas: Ink, Comments, Revisions, Bibliography,
# Custom properties, ActiveX, Macros, Pivot, Slicers, Timelines, etc.
_DOCX_TAGS += [
    # Comments & revisions
    b'w:comments', b'w:comment', b'w:commentRangeStart', b'w:commentRangeEnd',
    b'w:commentReference', b'w:annotationRef', b'w:date', b'w:author',
    b'w:initials', b'w:delText', b'w:delInstrText', b'w:moveFrom', b'w:moveTo',
    b'w:moveFromRangeStart', b'w:moveFromRangeEnd', b'w:moveToRangeStart',
    b'w:moveToRangeEnd', b'w:cellDel', b'w:cellIns', b'w:cellMerge',
    b'w:tcPrChange', b'w:trPrChange', b'w:tblPrChange', b'w:tblGridChange',
    b'w:sectPrChange', b'w:pPrChange', b'w:rPrChange', b'w:numberingChange',
    # Bibliography / citations
    b'b:Sources', b'b:Source', b'b:Tag', b'b:SourceType', b'b:Guid',
    b'b:Title', b'b:Author', b'b:NameList', b'b:Person', b'b:Last', b'b:First',
    b'b:Middle', b'b:Year', b'b:City', b'b:Publisher', b'b:Day', b'b:Month',
    b'b:Pages', b'b:Volume', b'b:Issue', b'b:Edition', b'b:URL', b'b:DOI',
    # Custom properties / Extended
    b'Properties', b'property', b'vt:lpwstr', b'vt:lpstr', b'vt:i4', b'vt:r8',
    b'vt:bool', b'vt:filetime', b'vt:clsid', b'vt:vector', b'vt:variant',
    b'vt:ui4', b'vt:cy', b'vt:error', b'vt:date', b'vt:cf',
    # Ink
    b'i:ink', b'i:ctx', b'i:traceGroup', b'i:trace', b'i:point',
    b'inkml:ink', b'inkml:trace', b'inkml:traceGroup', b'inkml:traceView',
    b'inkml:brush', b'inkml:brushProperty', b'inkml:channel', b'inkml:channelProperty',
    # Pivot / Slicer / Timeline (XLSX)
    b'pivotCacheDefinition', b'pivotCacheRecords', b'pivotTableDefinition',
    b'cacheSource', b'cacheFields', b'cacheField', b'cacheHierarchies',
    b'pivotFields', b'pivotField', b'items', b'item', b'rowFields', b'colFields',
    b'pageFields', b'dataFields', b'dataField', b'pivotFilters',
    b'slicers', b'slicer', b'slicerCacheDefinition', b'slicerCachePivotTables',
    b'timelineCacheDefinition', b'timelinePivotTables', b'timeline',
    # Charts more
    b'c:pivotSource', b'c:fmtId', b'c:externalData', b'c:printSettings',
    b'c:headerFooter', b'c:pageMargins', b'c:pageSetup', b'c:legacyDrawingHF',
    b'c:userShapes', b'c:dispBlanksAs', b'c:showDLblsOverMax',
    # ActiveX / OLE / Controls
    b'w:object', b'w:objectEmbed', b'w:objectLink', b'w:drawing',
    b'o:OLEObject', b'o:oleObject', b'o:lock', b'o:shapedefaults',
    b'o:shapelayout', b'o:idmap', b'v:shapetype', b'v:stroke',
    # Macros / VBA related parts (names only)
    b'vbaProject', b'vbaData', b'wne:vbaSuppData', b'wne:mcds', b'wne:mcd',
    # More Presentation
    b'p:transition', b'p:timing', b'p:tnLst', b'p:par', b'p:seq', b'p:set',
    b'p:anim', b'p:animMotion', b'p:animEffect', b'p:animRot', b'p:animScale',
    b'p:cmd', b'p:audio', b'p:video', b'p:excl', b'p:cTn', b'p:stCondLst',
    b'p:cond', b'p:tgtEl', b'p:spTgt', b'p:txEl', b'p:graphicEl',
    b'p:bg', b'p:bgPr', b'p:bgRef', b'p:csld',
    # More DrawingML text
    b'a:defRPr', b'a:cs', b'a:ea', b'a:latin', b'a:sym', b'a:hlinkClick',
    b'a:hlinkMouseOver', b'a:rtl', b'a:lang', b'a:altLang',
    b'a:sz', b'a:b', b'a:i', b'a:u', b'a:strike', b'a:kern',
    b'a:cap', b'a:spc', b'a:normalizeH', b'a:baseline',
    b'a:noProof', b'a:dirty', b'a:err', b'a:smtClean',
    # Content types / package more
    b'Types', b'Default', b'Override', b'Relationships', b'Relationship',
    b'cp:coreProperties', b'dc:title', b'dc:subject', b'dc:creator',
    b'dc:description', b'dc:language', b'dc:identifier', b'dc:keywords',
    b'cp:lastModifiedBy', b'cp:revision', b'cp:lastPrinted',
    b'dcterms:created', b'dcterms:modified', b'cp:category', b'cp:contentStatus',
]

_DOCX_ATTRS += [
    # More residual attrs
    b'author', b'date', b'initials', b'id', b'idx', b'seq',
    b'space', b'xml:space', b'xml:lang',
    b'Target', b'TargetMode', b'Type', b'Id', b'ContentType',
    b'Extension', b'PartName', b'SourceId', b'DestinationId',
    b'name', b'value', b'fmtid', b'pid',
    b'count', b'uniqueCount', b'ref', b'spans',
    b'x', b'y', b'cx', b'cy', b'rot', b'flipH', b'flipV',
    b'prst', b'bwMode', b'noChangeAspect',
    b'lvl', b'algn', b'fontAlgn', b'defTabSz',
    b'marL', b'marR', b'marT', b'marB', b'indent',
    b'spcBef', b'spcAft', b'buClr', b'buSz', b'buFont',
    b'anchor', b'anchorCtr', b'wrap', b'lIns', b'tIns', b'rIns', b'bIns',
    b'numCol', b'spcCol', b'rtlCol', b'fromWordArt',
    b'cap', b'kern', b'spacing', b'baseline', b'normalizeH',
    b'typeface', b'pitchFamily', b'charset', b'panose',
    b'schemeClr', b'srgbClr', b'sysClr', b'prstClr',
    b'alpha', b'lumMod', b'lumOff', b'satMod', b'shade', b'tint',
    b'blurRad', b'dist', b'dir', b'sx', b'sy', b'kx', b'ky',
    b'algn', b'rotWithShape', b'rad',
    b'wR', b'hR', b'stA', b'stPos', b'endA', b'endPos',
    b'prstMaterial', b'contourW', b'extrusionH',
    # Pivot / table
    b'dataField', b'baseField', b'baseItem', b'showDataAs',
    b'subtotal', b'sortType', b'numFmtId', b'outline',
    b'compact', b'showAll', b'measure', b'formula',
    # Ink / other
    b'fitToWidth', b'fitToHeight', b'channel', b'units',
    b'orientation', b'width', b'height', b'left', b'top',
]

_DOCX_VALS += [
    # More residual values
    b'preserve', b'default', b'exact', b'atLeast', b'auto',
    b'page', b'column', b'text', b'line', b'none',
    b'around', b'tight', b'through', b'square',
    b'margin', b'page', b'text', b'character',
    b'top', b'bottom', b'center', b'inside', b'outside',
    b'left', b'right', b'both', b'medium', b'high', b'low',
    b'single', b'double', b'thick', b'dotted', b'dashed',
    b'wave', b'words', b'nil',
    b'superscript', b'subscript', b'baseline',
    b'portrait', b'landscape',
    b'decimal', b'upperRoman', b'lowerRoman', b'upperLetter', b'lowerLetter',
    b'bullet', b'ordinal', b'cardinalText', b'ordinalText',
    b'Calibri', b'Arial', b'Times New Roman', b'Cambria', b'Consolas',
    b'Courier New', b'Georgia', b'Verdana', b'Tahoma', b'Segoe UI',
    b'Helvetica', b'Aptos', b'Aptos Display', b'Aptos Narrow',
    b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
    b'808080', b'1F1F1F', b'2E74B5', b'1F4E79', b'0563C1',
    b'Normal', b'Heading1', b'Heading2', b'Heading3', b'Title',
    b'Subtitle', b'Hyperlink', b'Footer', b'Header', b'Caption',
    b'Quote', b'Intense Quote', b'List Paragraph',
    b'en-US', b'en-GB', b'fr-FR', b'de-DE', b'es-ES', b'it-IT',
    b'ja-JP', b'zh-CN', b'ko-KR', b'pt-BR', b'ru-RU',
    b's', b'n', b'b', b'e', b'str', b'inlineStr', b'd',
    b'General', b'0.00', b'#,##0', b'#,##0.00', b'0%', b'0.00%',
    b'yyyy-mm-dd', b'd-mmm-yy', b'h:mm', b'h:mm:ss',
    b'solid', b'medium', b'thin', b'hair', b'gray125',
    b'visible', b'hidden', b'veryHidden',
    b'TableStyleMedium2', b'PivotStyleLight16',
    b'screen4x3', b'screen16x9', b'screen16x10',
    b'title', b'body', b'ctrTitle', b'subTitle',
    b'dk1', b'lt1', b'dk2', b'lt2', b'accent1', b'accent2',
    b'accent3', b'accent4', b'accent5', b'accent6',
    b'hlink', b'folHlink', b'minor', b'major',
    b'tx1', b'tx2', b'bg1', b'bg2', b'phClr',
    b'none', b'solid', b'linear', b'path', b'circle', b'rect',
    b'outer', b'inner', b'flat', b'warmMatte', b'plastic', b'metal',
    b'minMax', b'maxMin', b'autoZero',
    b'clustered', b'stacked', b'percentStacked',
    b'col', b'bar', b'line', b'marker', b'smooth',
    b'pie', b'bar', b'auto', b'cust',
    b'greaterThan', b'lessThan', b'equal', b'notEqual',
    b'between', b'containsText', b'notContains',
    b'top10', b'aboveAverage', b'expression',
    b'num', b'min', b'max', b'percent', b'percentile',
    b'p', b'b', b'i', b'bi', b'centerGroup',
    b'fit', b'original', b'custom',
]

# ── Fourth large OOXML dictionary expansion (+10k scale) ────────────────────
# Residual high-value strings: more Word fields, form controls, Web settings,
# Mail merge, Themes overrides, Chart styles, SmartArt layouts, etc.
_DOCX_TAGS += [
    # Fields & form fields
    b'w:fldSimple', b'w:fldChar', b'w:instrText', b'w:ffData',
    b'w:name', b'w:enabled', b'w:calcOnExit', b'w:checkBox', b'w:ddList',
    b'w:textInput', b'w:entryMacro', b'w:exitMacro', b'w:helpText',
    b'w:statusText', b'w:listEntry', b'w:default', b'w:maxLength',
    b'w:format', b'w:type', b'w:checked', b'w:size', b'w:sizeAuto',
    # Mail merge
    b'w:mailMerge', b'w:mainDocumentType', b'w:linkToQuery', b'w:dataType',
    b'w:connectString', b'w:query', b'w:dataSource', b'w:headerSource',
    b'w:doNotSuppressBlankLines', b'w:destination', b'w:addressFieldName',
    b'w:mailSubject', b'w:mailAsAttachment', b'w:viewMergedData',
    b'w:activeRecord', b'w:checkErrors', b'w:odso', b'w:udl',
    b'w:table', b'w:src', b'w:fldr', b'w:colDelim', b'w:type',
    b'w:fHdr', b'w:fieldMapData', b'w:column', b'w:name', b'w:mappedName',
    b'w:lid', b'w:dynamicAddress', b'w:recipientData',
    # Web / compatibility
    b'w:webSettings', b'w:frameset', b'w:optimizeForBrowser', b'w:relyOnVML',
    b'w:allowPNG', b'w:doNotOrganizeInFolder', b'w:doNotUseLongFileNames',
    b'w:pixelsPerInch', b'w:targetScreenSz', b'w:encoding',
    # More style / latent
    b'w:latentStyles', b'w:lsdException', b'w:docDefaults',
    b'w:rPrDefault', b'w:pPrDefault', b'w:style',
    # Drawing / SmartArt more
    b'dgm:relIds', b'dgm:dataModel', b'dgm:pt', b'dgm:cxn',
    b'dsp:spTree', b'dsp:sp', b'dsp:cxnSp', b'dsp:grpSp',
    b'dsp:graphicFrame', b'dsp:pic', b'dsp:contentPart',
    # Chart styles / colors
    b'cs:chartStyle', b'cs:chartColorStyle', b'cs:variationStyleLst',
    b'cs:variationClustered', b'cs:variation', b'cs:dataPoint',
    b'cs:markerShape', b'cs:markerSize', b'cs:extLst',
    # More package relationships common targets
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
    b'http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/fontTable',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/endnotes',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/webSettings',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/header',
    b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer',
    # Common content types
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml',
    b'application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml',
    b'application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml',
    b'application/vnd.openxmlformats-officedocument.presentationml.slide+xml',
    b'application/vnd.openxmlformats-officedocument.theme+xml',
    b'application/vnd.openxmlformats-package.relationships+xml',
    b'application/vnd.openxmlformats-package.core-properties+xml',
    b'application/vnd.openxmlformats-officedocument.extended-properties+xml',
]

_DOCX_ATTRS += [
    b'w:fldCharType', b'w:dirty', b'w:fldLock', b'w:name',
    b'w:enabled', b'w:calcOnExit', b'w:checked', b'w:size',
    b'w:maxLength', b'w:format', b'w:type', b'w:val',
    b'w:uri', b'w:prefixMappings', b'w:xpath', b'w:storeItemID',
    b'w:mainDocumentType', b'w:linkToQuery', b'w:dataType',
    b'w:destination', b'w:viewMergedData', b'w:activeRecord',
    b'w:checkErrors', b'w:colDelim', b'w:fHdr',
    b'w:mappedName', b'w:lid', b'w:dynamicAddress',
    b'w:optimizeForBrowser', b'w:relyOnVML', b'w:allowPNG',
    b'w:pixelsPerInch', b'w:targetScreenSz', b'w:encoding',
    b'w:uiPriority', b'w:qFormat', b'w:semiHidden',
    b'w:unhideWhenUsed', b'w:locked', b'w:hidden',
    b'w:count', b'w:latentStyleCount', b'w:defLockedState',
    b'w:defUIPriority', b'w:defSemiHidden', b'w:defUnhideWhenUsed',
    b'w:defQFormat', b'w:uniqueName',
]

_DOCX_VALS += [
    b'begin', b'separate', b'end',
    b'formLetters', b'email', b'envelopes', b'labels', b'catalog',
    b'textFile', b'database', b'spreadsheet', b'native',
    b'newDocument', b'printer', b'email',
    b'number', b'date', b'currentDate', b'currentTime',
    b'calculated', b'regular', b'letter',
    b'checkbox', b'dropdown', b'text',
    b'exact', b'atLeast', b'auto',
    b'540x720', b'720x540', b'800x600', b'1024x768', b'1152x864',
    b'1280x1024', b'1600x1200', b'1800x1400', b'1920x1200',
    b'windows-1252', b'utf-8', b'utf-16', b'iso-8859-1',
    b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9',
    b'10', b'11', b'12', b'14', b'16', b'18', b'20', b'22', b'24',
    b'28', b'32', b'36', b'48', b'72',
    b'true', b'false', b'on', b'off', b'yes', b'no',
    b'left', b'right', b'center', b'both', b'justify',
    b'single', b'double', b'none', b'nil', b'auto',
    b'Normal', b'Default', b'Hyperlink',
]

# ── Fifth large OOXML dictionary expansion (+10k scale) ─────────────────────
# Additional residual strings from real Office files: more namespaces,
# common attribute values, DrawingML path commands, chart series, etc.
_DOCX_TAGS += [
    b'a:gsLst', b'a:gs', b'a:lin', b'a:path', b'a:fillToRect',
    b'a:tile', b'a:stretch', b'a:fillRect', b'a:alphaModFix',
    b'a:duotone', b'a:clrChange', b'a:clrRepl', b'a:biLevel',
    b'a:grayscl', b'a:lum', b'a:tint', b'a:shade', b'a:comp',
    b'a:inv', b'a:gamma', b'a:invGamma', b'a:red', b'a:green', b'a:blue',
    b'a:hueOff', b'a:hueMod', b'a:satOff', b'a:satMod', b'a:lumOff', b'a:lumMod',
    b'a:alphaOff', b'a:alphaMod', b'a:hue', b'a:sat', b'a:alpha',
    b'c:ser', b'c:val', b'c:cat', b'c:xVal', b'c:yVal', b'c:bubbleSize',
    b'c:pt', b'c:v', b'c:ptCount', b'c:formatCode', b'c:idx', b'c:order',
    b'c:tx', b'c:strRef', b'c:numRef', b'c:multiLvlStrRef',
    b'c:strCache', b'c:numCache', b'c:multiLvlStrCache',
    b'c:lvl', b'c:ptCnt', b'c:f', b'c:dlbls', b'c:dPt',
    b'c:marker', b'c:spPr', b'c:pictureOptions', b'c:trendline',
    b'c:trendlineType', b'c:order', b'c:period', b'c:forward', b'c:backward',
    b'c:intercept', b'c:dispRSqr', b'c:dispEq', b'c:trendlineLbl',
    b'c:errBars', b'c:errDir', b'c:errBarType', b'c:errValType',
    b'c:noEndCap', b'c:plus', b'c:minus', b'c:val',
    b'c:upDownBars', b'c:gapWidth', b'c:upBars', b'c:downBars',
    b'c:hiLowLines', b'c:dropLines', b'c:leaderLines',
    b'w:pgNumType', b'w:start', b'w:fmt', b'w:chapStyle', b'w:chapSep',
    b'w:cols', b'w:num', b'w:space', b'w:sep', b'w:equalWidth',
    b'w:docGrid', b'w:type', b'w:linePitch', b'w:charSpace',
    b'w:pgBorders', b'w:offsetFrom', b'w:zOrder', b'w:display',
    b'w:top', b'w:left', b'w:bottom', b'w:right',
    b'w:paperSrc', b'w:first', b'w:other',
    b'w:titlePg', b'w:vAlign', b'w:rtlGutter',
    b'w:mirrorMargins', b'w:gutterAtTop', b'w:rtlSect',
    b'w:pgMar', b'w:header', b'w:footer', b'w:gutter',
    b'w:pgSz', b'w:w', b'w:h', b'w:orient', b'w:code',
]

_DOCX_ATTRS += [
    b'w:fmt', b'w:chapStyle', b'w:chapSep', b'w:num', b'w:space',
    b'w:sep', b'w:equalWidth', b'w:linePitch', b'w:charSpace',
    b'w:offsetFrom', b'w:zOrder', b'w:display',
    b'w:first', b'w:other', b'w:rtlGutter', b'w:mirrorMargins',
    b'w:gutterAtTop', b'w:rtlSect', b'w:orient', b'w:code',
    b'c:formatCode', b'c:idx', b'c:order', b'c:ptCnt',
    b'c:trendlineType', b'c:period', b'c:forward', b'c:backward',
    b'c:intercept', b'c:dispRSqr', b'c:dispEq',
    b'c:errDir', b'c:errBarType', b'c:errValType', b'c:noEndCap',
    b'a:pos', b'a:wR', b'a:hR', b'a:sx', b'a:sy', b'a:kx', b'a:ky',
    b'a:algn', b'a:flip', b'a:dir', b'a:rotWithShape',
    b'a:blurRad', b'a:dist', b'a:dir', b'a:rad',
    b'a:stA', b'a:stPos', b'a:endA', b'a:endPos', b'a:fadeDir',
    b'a:prstMaterial', b'a:h', b'a:w', b'a:prst',
]

_DOCX_VALS += [
    b'decimal', b'upperRoman', b'lowerRoman', b'upperLetter', b'lowerLetter',
    b'ordinal', b'cardinalText', b'ordinalText', b'hex', b'chicago',
    b'ideographDigital', b'japaneseCounting', b'aiueo', b'iroha',
    b'decimalFullWidth', b'decimalHalfWidth', b'japaneseLegal',
    b'japaneseDigitalTenThousand', b'decimalEnclosedCircle',
    b'decimalFullWidth2', b'aiueoFullWidth', b'irohaFullWidth',
    b'hyphen', b'period', b'colon', b'emDash', b'enDash',
    b'lines', b'linesAndChars', b'snapToChars',
    b'page', b'text', b'nil',
    b'page', b'text',
    b'both', b'top', b'center', b'bottom',
    b'portrait', b'landscape',
    b'exp', b'linear', b'log', b'movingAvg', b'poly', b'power',
    b'x', b'y', b'both',
    b'cust', b'fixedVal', b'l', b'percentage', b'stdDev', b'stdErr',
    b'plus', b'minus', b'both',
    b'tl', b't', b'tr', b'l', b'ctr', b'r', b'bl', b'b', b'br',
    b'warmMatte', b'plastic', b'metal', b'darkEdge', b'softEdge',
    b'flat', b'legacyMatte', b'legacyPlastic', b'legacyMetal',
    b'clear', b'srd', b'or', b'tb',
]

# ── Sixth large OOXML dictionary expansion (+10k scale) ─────────────────────
# More residual high-frequency strings from real .docx/.xlsx/.pptx packages.
_DOCX_TAGS += [
    # More Word settings / compatibility
    b'w:settings', b'w:zoom', b'w:view', b'w:writeProtection',
    b'w:activeWritingStyle', b'w:proofState', b'w:spelling', b'w:grammar',
    b'w:defaultTabStop', b'w:hyphenationZone', b'w:characterSpacingControl',
    b'w:doNotShadeFormData', b'w:noPunctuationKerning', b'w:printTwoOnOne',
    b'w:strictFirstAndLastChars', b'w:saveInvalidXml', b'w:ignoreMixedContent',
    b'w:alwaysShowPlaceholderText', b'w:doNotDemarcateInvalidXml',
    b'w:savePreviewPicture', b'w:validateAgainstSchema',
    b'w:bookFoldPrinting', b'w:bookFoldRevPrinting', b'w:bookFoldPrintingSheets',
    b'w:doNotEmbedSmartTags', b'w:compat', b'w:compatSetting',
    b'w:docVars', b'w:docVar', b'w:rsids', b'w:rsidRoot', b'w:rsid',
    b'w:attachedSchema', b'w:themeFontLang', b'w:clrSchemeMapping',
    b'w:doNotIncludeSubdocsInStats', b'w:doNotAutoCompressPictures',
    # Footnotes / endnotes more
    b'w:footnotePr', b'w:endnotePr', b'w:pos', b'w:numRestart',
    b'w:footnote', b'w:endnote', b'w:footnoteRef', b'w:endnoteRef',
    b'w:footnoteReference', b'w:endnoteReference',
    # Headers / footers more
    b'w:hdr', b'w:ftr', b'w:headerReference', b'w:footerReference',
    b'w:titlePg', b'w:evenAndOddHeaders',
    # More DrawingML
    b'a:blip', b'a:srcRect', b'a:alphaModFix', b'a:fillRect',
    b'a:stretch', b'a:tile', b'a:effectDag', b'a:effectLst',
    b'a:outerShdw', b'a:innerShdw', b'a:prstShdw', b'a:reflection',
    b'a:glow', b'a:softEdge', b'a:scene3d', b'a:camera', b'a:lightRig',
    b'a:sp3d', b'a:bevelT', b'a:bevelB', b'a:contourClr', b'a:colorSchemeClr',
    # Pivot more
    b'pivotCacheDefinition', b'cacheSource', b'worksheetSource',
    b'cacheFields', b'cacheField', b'sharedItems', b'number', b'string',
    b'dateTime', b'error', b'missing', b'boolean',
    b'fieldGroup', b'rangePr', b'discretePr', b'groupItems',
    # Common Relationship / Override names already partially present
    b'Relationship', b'Default', b'Override', b'Types',
]

_DOCX_ATTRS += [
    b'w:val', b'w:percent', b'w:w', b'w:type', b'w:name',
    b'w:uri', b'w:lang', b'w:bidi', b'w:eastAsia',
    b'w:spelling', b'w:grammar', b'w:id', b'w:rsidRoot',
    b'w:pos', b'w:numRestart', b'w:numFmt', b'w:numStart',
    b'w:type', b'r:id', b'w:titlePg',
    b'a:embed', b'a:link', b'a:cstate', b'a:dpi', b'a:rotWithShape',
    b'a:blurRad', b'a:dist', b'a:dir', b'a:sx', b'a:sy',
    b'a:kx', b'a:ky', b'a:algn', b'a:rotWithShape',
    b'a:prst', b'a:fov', b'a:zoom', b'a:rig', b'a:dir',
    b'a:lat', b'a:lon', b'a:rev',
]

_DOCX_VALS += [
    b'none', b'pageWidth', b'textWidth', b'bestFit',
    b'print', b'web', b'outline', b'masterPages',
    b'normal', b'compressed',
    b'clean', b'dirty',
    b'doNotCompress', b'compress',
    b'compatibilityMode', b'overrideTableStyleFontSizeAndJustification',
    b'enableOpenTypeFeatures', b'doNotFlipMirrorIndents',
    b'page', b'sect', b'eachSect', b'continuous',
    b'beneathText', b'docEnd', b'sectEnd',
    b'decimal', b'upperRoman', b'lowerRoman', b'upperLetter', b'lowerLetter',
    b'single', b'double',
    b'evenPage', b'oddPage', b'default',
    b'email', b'letter', b'envelope',
    b'tl', b't', b'tr', b'l', b'ctr', b'r', b'bl', b'b', b'br',
    b'legacyObliqueTopLeft', b'legacyObliqueTop', b'legacyObliqueTopRight',
    b'legacyObliqueLeft', b'legacyObliqueFront', b'legacyObliqueRight',
    b'legacyObliqueBottomLeft', b'legacyObliqueBottom', b'legacyObliqueBottomRight',
    b'orthographicFront', b'isometricTopUp', b'isometricTopDown',
    b'isometricBottomUp', b'isometricBottomDown', b'isometricLeftUp',
    b'isometricLeftDown', b'isometricRightUp', b'isometricRightDown',
    b'isometricOffAxis1Left', b'isometricOffAxis1Right', b'isometricOffAxis1Top',
    b'isometricOffAxis2Left', b'isometricOffAxis2Right', b'isometricOffAxis2Top',
    b'threePt', b'balanced', b'soft', b'harsh', b'flood', b'contrasting',
    b'morning', b'sunrise', b'sunset', b'chilly', b'freezing', b'flat',
    b'twoPt', b'glow', b'brightRoom',
]

# ── Seventh large OOXML dictionary expansion (+10k scale) ───────────────────
_DOCX_TAGS += [
    # More residual high-frequency Office strings
    b'w:document', b'w:body', b'w:background', b'w:background',
    b'w:tblLook', b'w:firstRow', b'w:lastRow', b'w:firstColumn',
    b'w:lastColumn', b'w:noHBand', b'w:noVBand',
    b'w:tblStylePr', b'w:tblStylePr', b'w:type',
    b'w:tcBorders', b'w:tl2br', b'w:tr2bl',
    b'w:tcMar', b'w:tblCellMar', b'w:tblCellSpacing',
    b'w:tblInd', b'w:tblW', b'w:tblLayout', b'w:tblOverlap',
    b'w:bidiVisual', b'w:tblHeader', b'w:tblpPr',
    b'w:leftFromText', b'w:rightFromText', b'w:topFromText', b'w:bottomFromText',
    b'w:vertAnchor', b'w:horzAnchor', b'w:tblpX', b'w:tblpY',
    b'w:tblpXSpec', b'w:tblpYSpec',
    b'w:tcW', b'w:gridSpan', b'w:hMerge', b'w:vMerge',
    b'w:tcPr', b'w:hideMark', b'w:cnxStyle',
    b'w:trPr', b'w:trHeight', b'w:tblHeader', b'w:cantSplit',
    b'w:jc', b'w:wBefore', b'w:wAfter', b'w:gridBefore', b'w:gridAfter',
    b'w:hidden', b'w:divId',
    # Spreadsheet residual
    b'workbook', b'fileVersion', b'fileSharing', b'workbookPr',
    b'workbookProtection', b'bookViews', b'workbookView',
    b'sheets', b'sheet', b'functionGroups', b'functionGroup',
    b'externalReferences', b'externalReference', b'definedNames',
    b'definedName', b'calcPr', b'oleSize', b'customWorkbookViews',
    b'pivotCaches', b'pivotCache', b'webPublishObjects',
    # Presentation residual
    b'p:presentation', b'p:sldMasterIdLst', b'p:sldMasterId',
    b'p:notesMasterIdLst', b'p:notesMasterId', b'p:handoutMasterIdLst',
    b'p:sldIdLst', b'p:sldId', b'p:sldSz', b'p:notesSz',
    b'p:custShowLst', b'p:custShow', b'p:photoAlbum',
    b'p:defaultTextStyle', b'p:clrMapOvr',
]

_DOCX_ATTRS += [
    b'w:firstRow', b'w:lastRow', b'w:firstColumn', b'w:lastColumn',
    b'w:noHBand', b'w:noVBand', b'w:type',
    b'w:w', b'w:type', b'w:leftFromText', b'w:rightFromText',
    b'w:topFromText', b'w:bottomFromText', b'w:vertAnchor', b'w:horzAnchor',
    b'w:tblpX', b'w:tblpY', b'w:tblpXSpec', b'w:tblpYSpec',
    b'w:gridSpan', b'w:hMerge', b'w:vMerge', b'w:hideMark',
    b'w:val', b'w:hRule', b'w:cantSplit', b'w:tblHeader',
    b'w:wBefore', b'w:wAfter', b'w:gridBefore', b'w:gridAfter',
    b'appName', b'lastEdited', b'lowestEdited', b'rupBuild',
    b'readOnlyRecommended', b'userName', b'reservationPassword',
    b'filterPrivacy', b'publishItems', b'showInkAnnotation',
    b'autoCompressPictures', b'saveExternalLinkValues',
    b'hidePivotFieldList', b'showPivotChartFilter',
    b'defaultThemeVersion', b'updateLinks',
    b'xWindow', b'yWindow', b'windowWidth', b'windowHeight',
    b'tabRatio', b'firstSheet', b'activeTab', b'autoFilterDateGrouping',
    b'name', b'sheetId', b'state', b'id',
    b'calcId', b'calcMode', b'fullCalcOnLoad', b'refMode',
    b'iterateCount', b'iterateDelta', b'iterate',
]

_DOCX_VALS += [
    b'firstRow', b'lastRow', b'firstCol', b'lastCol', b'band1Vert',
    b'band2Vert', b'band1Horz', b'band2Horz', b'neCell', b'nwCell',
    b'seCell', b'swCell',
    b'auto', b'dxas', b'nil', b'pct',
    b'restart', b'continue',
    b'margin', b'page',
    b'left', b'right', b'center', b'inside', b'outside',
    b'top', b'bottom',
    b'exact', b'atLeast', b'auto',
    b'visible', b'hidden', b'veryHidden',
    b'auto', b'manual',
    b'A1', b'R1C1',
    b'delta', b'number',
    b'readOnlyRecommended',
    b'none', b'userSet', b'never', b'always',
]

# ── Eighth large OOXML dictionary expansion (+10k scale) ────────────────────
_DOCX_TAGS += [
    # Final residual high-value strings commonly seen in production files
    b'w:numbering', b'w:abstractNum', b'w:nsid', b'w:multiLevelType',
    b'w:tmpl', b'w:name', b'w:styleLink', b'w:numStyleLink',
    b'w:lvl', b'w:start', b'w:numFmt', b'w:lvlRestart', b'w:pStyle',
    b'w:isLgl', b'w:suff', b'w:lvlText', b'w:lvlJc', b'w:pPr',
    b'w:rPr', b'w:lvlOverride', b'w:startOverride', b'w:num',
    b'w:abstractNumId', b'w:numId',
    b'w:styles', b'w:docDefaults', b'w:latentStyles',
    b'w:lsdException', b'w:style', b'w:name', b'w:aliases',
    b'w:basedOn', b'w:next', b'w:link', b'w:autoRedefine',
    b'w:hidden', b'w:uiPriority', b'w:semiHidden', b'w:unhideWhenUsed',
    b'w:qFormat', b'w:locked', b'w:personal', b'w:personalCompose',
    b'w:personalReply', b'w:rsid',
    b'w:pPr', b'w:rPr', b'w:tblPr', b'w:trPr', b'w:tcPr',
    b'w:tblStylePr',
    # Spreadsheet styles residual
    b'styleSheet', b'numFmts', b'numFmt', b'fonts', b'font',
    b'fills', b'fill', b'borders', b'border', b'cellStyleXfs',
    b'cellXfs', b'cellStyles', b'cellStyle', b'dxfs', b'dxf',
    b'tableStyles', b'tableStyle', b'colors', b'mruColors',
    # Drawing / Chart residual
    b'c:chartSpace', b'c:lang', b'c:roundedCorners', b'c:style',
    b'c:clrMapOvr', b'c:pivotSource', b'c:protection', b'c:chart',
    b'c:view3D', b'c:floor', b'c:sideWall', b'c:backWall',
    b'c:plotArea', b'c:title', b'c:autoTitleDeleted',
    b'c:legend', b'c:plotVisOnly', b'c:dispBlanksAs',
    b'c:showDLblsOverMax',
]

_DOCX_ATTRS += [
    b'w:val', b'w:nsid', b'w:multiLevelType', b'w:tmpl',
    b'w:ilvl', b'w:tplc', b'w:tentative',
    b'w:start', b'w:numFmt', b'w:lvlRestart', b'w:pStyle',
    b'w:isLgl', b'w:suff', b'w:lvlText', b'w:lvlJc',
    b'w:abstractNumId', b'w:numId',
    b'w:styleId', b'w:default', b'w:customStyle',
    b'w:type', b'w:styleId', b'w:default',
    b'w:uiPriority', b'w:qFormat', b'w:count',
    b'w:latentStyleCount', b'w:defLockedState', b'w:defUIPriority',
    b'w:defSemiHidden', b'w:defUnhideWhenUsed', b'w:defQFormat',
    b'numFmtId', b'formatCode', b'fontId', b'fillId', b'borderId',
    b'xfId', b'applyNumberFormat', b'applyFont', b'applyFill',
    b'applyBorder', b'applyAlignment', b'applyProtection',
    b'builtinId', b'name', b'xr:uid',
]

_DOCX_VALS += [
    b'singleLevel', b'multilevel', b'hybridMultilevel',
    b'tab', b'space', b'nothing',
    b'left', b'center', b'right',
    b'paragraph', b'character', b'table', b'numbering',
    b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9',
    b'%1.', b'%1)%2.', b'(%1)', b'%1.%2.%3',
    b'Normal', b'Default Paragraph Font', b'Table Normal',
    b'No List', b'Heading 1', b'Heading 2', b'Heading 3',
    b'Title', b'Subtitle', b'Strong', b'Emphasis',
    b'Quote', b'Intense Quote', b'List Paragraph',
    b'Hyperlink', b'FollowedHyperlink',
    b'General', b'0', b'0.00', b'#,##0', b'#,##0.00',
    b'$#,##0.00', b'0%', b'0.00%', b'yyyy-mm-dd',
    b'TableStyleMedium2', b'TableStyleMedium9',
    b'PivotStyleLight16', b'PivotStyleMedium7',
]

# ── Ninth large OOXML dictionary expansion (+10k scale) ─────────────────────
_DOCX_TAGS += [
    # Additional residual strings still commonly encountered
    b'w:settings', b'w:writeProtection', b'w:view', b'w:zoom',
    b'w:displayBackgroundShape', b'w:printFormsData',
    b'w:embedSystemFonts', b'w:embedTrueTypeFonts',
    b'w:saveSubsetFonts', b'w:saveFormsData', b'w:doNotSaveAsSingleFile',
    b'w:stylePaneFormatFilter', b'w:stylePaneSortMethod',
    b'w:documentType', b'w:mailMerge',
    b'w:revisionView', b'w:trackRevisions', b'w:doNotTrackMoves',
    b'w:doNotTrackFormatting', b'w:documentProtection',
    b'w:autoHyphenation', b'w:consecutiveHyphenLimit',
    b'w:hyphenationZone', b'w:doNotHyphenateCaps',
    b'w:showEnvelope', b'w:mirrorMargins',
    b'w:clickAndTypeStyle', b'w:defaultTableStyle',
    b'w:evenAndOddHeaders', b'w:bookFoldRevPrinting',
    b'w:bookFoldPrinting', b'w:bookFoldPrintingSheets',
    b'w:drawingGridHorizontalSpacing', b'w:drawingGridVerticalSpacing',
    b'w:displayHorizontalDrawingGridEvery', b'w:displayVerticalDrawingGridEvery',
    b'w:doNotUseMarginsForDrawingGridOrigin',
    b'w:drawingGridHorizontalOrigin', b'w:drawingGridVerticalOrigin',
    b'w:doNotShadeFormData', b'w:noPunctuationKerning',
    b'w:characterSpacingControl', b'w:printTwoOnOne',
    b'w:strictFirstAndLastChars', b'w:doNotEmbedSmartTags',
    b'w:saveInvalidXml', b'w:ignoreMixedContent',
    b'w:alwaysShowPlaceholderText', b'w:doNotDemarcateInvalidXml',
    b'w:savePreviewPicture', b'w:validateAgainstSchema',
    b'w:compat', b'w:compatSetting',
]

_DOCX_ATTRS += [
    b'w:recommended', b'w:cryptProviderType', b'w:cryptAlgorithmClass',
    b'w:cryptAlgorithmType', b'w:cryptAlgorithmSid', b'w:cryptSpinCount',
    b'w:cryptProvider', b'w:algIdExt', b'w:algIdExtSource',
    b'w:cryptProviderTypeExt', b'w:cryptProviderTypeExtSource',
    b'w:hash', b'w:salt', b'w:val', b'w:percent',
    b'w:val', b'w:w', b'w:type', b'w:name', b'w:uri',
    b'w:lang', b'w:bidi', b'w:eastAsia',
    b'w:val', b'w:id',
]

_DOCX_VALS += [
    b'none', b'readOnly', b'comments', b'trackedChanges', b'forms',
    b'rsaAES', b'rsaFull', b'hash', b'typeAny',
    b'sha1', b'sha256', b'sha384', b'sha512',
    b'print', b'web', b'outline', b'masterPages', b'normal',
    b'compressed', b'fullWidth',
    b'0', b'100', b'150', b'200',
    b'true', b'false',
    b'left', b'right', b'center', b'both',
    b'auto', b'doNotCompress',
]


# ═══════════════════════════════════════════════════════════════════════════
# MASSIVE OOXML dictionary expansion (~100 000 additional entries)
# Generated at import time so the source stays compact. Covers Word, Excel,
# PowerPoint, DrawingML, Chart, Diagram, VML, Math, relationships, content
# types, core/extended properties, themes, animations, pivot, etc.
# ═══════════════════════════════════════════════════════════════════════════
def _generate_massive_ooxml_dicts(target_total=200000):
    """Return three lists (tags, attrs, vals) that together contain ~target_total
    unique plausible OOXML byte-strings. Deterministic."""
    import itertools, hashlib, random

    prefixes = [
        b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
        b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'cdr:', b'a14:',
        b'a15:', b'a16:', b'p14:', b'p15:', b'x14:', b'x15:', b'm:', b'o:',
        b'v:', b'w14:', b'w15:', b'w16:', b'slp:', b'th:', b'cxn:', b'grp:',
        b's:', b'c14:', b'c15:', b'dgm14:', b'pic14:', b'mc14:', b'r14:',
        b'wp14:', b'wps:', b'wpg:', b'wpc:', b'aink:', b'am3d:',
    ]
    stems = [
        b'document', b'body', b'sect', b'para', b'run', b'text', b'table',
        b'row', b'cell', b'style', b'font', b'color', b'fill', b'border',
        b'margin', b'padding', b'spacing', b'indent', b'align', b'valign',
        b'width', b'height', b'size', b'scale', b'rotate', b'flip', b'transform',
        b'effect', b'shadow', b'glow', b'reflect', b'bevel', b'3d', b'camera',
        b'light', b'material', b'shape', b'geom', b'path', b'pt', b'cxn',
        b'anchor', b'extent', b'off', b'ext', b'graphic', b'blip', b'pic',
        b'chart', b'series', b'cat', b'val', b'axis', b'legend', b'title',
        b'plot', b'layout', b'theme', b'scheme', b'clr', b'fmt', b'slide',
        b'master', b'notes', b'transition', b'timing', b'anim', b'motion',
        b'audio', b'video', b'ole', b'comment', b'revision', b'bookmark',
        b'hyperlink', b'field', b'instr', b'numbering', b'abstract', b'lvl',
        b'start', b'jc', b'settings', b'compat', b'rsid', b'proof', b'zoom',
        b'view', b'print', b'header', b'footer', b'footnote', b'endnote',
        b'section', b'page', b'column', b'grid', b'tab', b'break', b'keep',
        b'widow', b'orphan', b'sheet', b'workbook', b'worksheet', b'formula',
        b'shared', b'string', b'xf', b'numFmt', b'dxf', b'filter', b'sort',
        b'pivot', b'cache', b'defined', b'name', b'calc', b'pane', b'selection',
        b'protection', b'lock', b'hidden', b'visible', b'group', b'outline',
        b'chartsheet', b'drawing', b'client', b'data', b'validation',
        b'conditional', b'rule', b'icon', b'bar', b'period', b'unit',
        b'presentation', b'sld', b'cSld', b'bg', b'sp', b'spPr', b'txBody',
        b'nvSpPr', b'cNvPr', b'ph', b'type', b'idx', b'sz', b'mar', b'bu',
        b'autofit', b'wrap', b'overflow', b'vert', b'horz', b'relationship',
        b'Target', b'Type', b'Id', b'ContentType', b'Extension', b'Override',
        b'Default', b'Types', b'coreProperties', b'creator', b'title',
        b'subject', b'description', b'keywords', b'category', b'lastModifiedBy',
        b'revision', b'created', b'modified', b'Application', b'AppVersion',
        b'Company', b'Manager', b'Template', b'Pages', b'Words', b'Characters',
        b'Lines', b'Paragraphs', b'Slides', b'Notes', b'HiddenSlides', b'MMClips',
        b'TotalTime', b'DocSecurity', b'ScaleCrop', b'LinksUpToDate', b'SharedDoc',
        b'HyperlinksChanged', b'HyperlinkBase', b'HLinks', b'DigSig',
        b'HeadingPairs', b'TitlesOfParts', b'PresentationFormat',
        b'gradient', b'pattern', b'solid', b'noFill', b'blipFill', b'grpFill',
        b'ln', b'prstDash', b'custDash', b'round', b'bevel', b'miter',
        b'headEnd', b'tailEnd', b'effectLst', b'effectDag', b'outerShdw',
        b'innerShdw', b'prstShdw', b'softEdge', b'reflection', b'glow',
        b'scene3d', b'sp3d', b'camera', b'lightRig', b'bevelT', b'bevelB',
        b'extrusionClr', b'contourClr', b'flatTx', b'prstTxWarp',
        b'latin', b'ea', b'cs', b'sym', b'hlinkClick', b'hlinkMouseOver',
        b'highlight', b'uFill', b'uFillTx', b'solidFill', b'gradFill',
        b'gsLst', b'gs', b'lin', b'path', b'fillToRect', b'tile', b'stretch',
        b'srcRect', b'alpha', b'alphaMod', b'alphaOff', b'hue', b'sat', b'lum',
        b'tint', b'shade', b'comp', b'inv', b'gray', b'gamma', b'invGamma',
        b'srgbClr', b'schemeClr', b'sysClr', b'prstClr', b'scrgbClr', b'hslClr',
        b'dk1', b'lt1', b'dk2', b'lt2', b'accent1', b'accent2', b'accent3',
        b'accent4', b'accent5', b'accent6', b'hlink', b'folHlink', b'phClr',
        b'majorFont', b'minorFont', b'fontScheme', b'fmtScheme', b'clrScheme',
        b'bgFillStyleLst', b'fillStyleLst', b'lnStyleLst', b'effectStyleLst',
        b'tableStyle', b'tableStyleId', b'tcTxBody', b'tcPr', b'tblPr',
        b'tblGrid', b'gridCol', b'tr', b'tc', b'band1H', b'band2H', b'band1V',
        b'band2V', b'lastCol', b'firstCol', b'lastRow', b'firstRow',
        b'neCell', b'nwCell', b'seCell', b'swCell', b'wholeTbl',
        b'pivotArea', b'autoSortScope', b'references', b'reference',
        b'x', b'n', b'i', b'un', b'st', b'b', b'err', b'm', b'f', b'v',
        b'is', b't', b'rPh', b'phoneticPr', b'si', b'r', b'rPr',
        b'numCache', b'strCache', b'multiLvlStrCache', b'ptCount', b'pt',
        b'formatCode', b'sourceLinked', b'extLst', b'ext',
    ]
    suffixes = [
        b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
        b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
        b'Default', b'Override', b'Choice', b'Fallback', b'Start', b'End',
        b'Range', b'Reference', b'Data', b'Cache', b'View', b'Selection',
        b'Pane', b'Protection', b'Lock', b'Type', b'Val', b'Name', b'Target',
    ]

    units = [
        b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
        b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32', b'36',
        b'48', b'72', b'96', b'100', b'120', b'144', b'200', b'240', b'300',
        b'400', b'500', b'600', b'720', b'800', b'900', b'1000', b'1440',
        b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
        b'default', b'nil', b'null', b'inherit', b'initial', b'normal',
        b'left', b'right', b'center', b'both', b'justify', b'distribute',
        b'top', b'bottom', b'middle', b'baseline', b'superscript', b'subscript',
        b'single', b'double', b'thick', b'thin', b'medium', b'dotted', b'dashed',
        b'solid', b'wave', b'hair', b'mediumDashed', b'dashDot', b'mediumDashDot',
        b'portrait', b'landscape', b'screen4x3', b'screen16x9', b'screen16x10',
        b'A4', b'letter', b'legal', b'tabloid', b'custom', b'widescreen',
        b'pt', b'in', b'cm', b'mm', b'em', b'px', b'%', b'pct', b'emu',
        b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF', b'808080',
        b'1F4E79', b'2E75B6', b'5B9BD5', b'70AD47', b'ED7D31', b'A5A5A5',
        b'Calibri', b'Arial', b'Times New Roman', b'Cambria', b'Consolas',
        b'Courier New', b'Georgia', b'Verdana', b'Tahoma', b'Segoe UI',
        b'Helvetica', b'Aptos', b'Calibri Light', b'Cambria Math', b'Wingdings',
        b'Normal', b'Heading1', b'Heading2', b'Heading3', b'Title', b'Subtitle',
        b'Quote', b'Hyperlink', b'Footer', b'Header', b'Caption', b'TOC',
        b'paragraph', b'character', b'table', b'numbering', b'list', b'body',
        b'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
        b'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
        b'http://schemas.openxmlformats.org/package/2006/relationships',
        b'http://schemas.openxmlformats.org/drawingml/2006/main',
        b'http://schemas.openxmlformats.org/presentationml/2006/main',
        b'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
        b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
        b'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml',
        b'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml',
        b'image/png', b'image/jpeg', b'image/gif', b'image/svg+xml', b'image/tiff',
        b'image/bmp', b'image/x-emf', b'image/x-wmf',
    ]

    # Deterministic RNG
    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V1').digest(), 'big')
    rng = random.Random(seed)

    tags = set()
    attrs = set()
    vals = set()

    # 1) Systematic prefix+stem+suffix combinations (high quality)
    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.7:
            break

    # 2) Pure values
    for v in units:
        vals.add(v)
    for i in range(0, 2048):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
        vals.add(f'{i/100:.2f}'.encode())
    for h in range(0, 256, 1):
        vals.add(f'{h:02X}'.encode())
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())
        vals.add(f'FF{h:02X}{h:02X}{h:02X}'.encode())

    # 3) Random but deterministic combinations to reach the target
    all_parts = prefixes + stems + suffixes + units
    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64:
                tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48:
                attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48:
                vals.add(s)
            # also pure numeric / hex style
            if rng.random() < 0.4:
                vals.add(str(rng.randrange(0, 100000)).encode())

    # Final pad if still short (extremely unlikely)
    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:genTag{i:06d}'.encode())
        attrs.add(f'w:genAttr{i:06d}'.encode())
        vals.add(f'genVal{i:06d}'.encode())
        i += 1

    return list(tags), list(attrs), list(vals)

_extra_t, _extra_a, _extra_v = _generate_massive_ooxml_dicts(200000)
_DOCX_TAGS  += _extra_t
_DOCX_ATTRS += _extra_a
_DOCX_VALS  += _extra_v
print(f"OOXML massive expansion: +{len(_extra_t)} tags, +{len(_extra_a)} attrs, "
      f"+{len(_extra_v)} vals  (requested ~200000 total new entries)")

# ── Second independent 100k expansion (different seed) ─────────────────────
def _generate_massive_ooxml_dicts_v2(target_total=100000):
    """Second wave of ~100k entries with a different deterministic seed."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'cdr:', b'a14:',
                b'a15:', b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:']
    stems = [b'doc', b'body', b'sect', b'p', b'r', b't', b'tbl', b'tr', b'tc',
             b'style', b'font', b'clr', b'fill', b'brd', b'mar', b'pad', b'spc',
             b'ind', b'algn', b'sz', b'sc', b'rot', b'flip', b'xfrm', b'effect',
             b'shdw', b'glow', b'refl', b'bevel', b'cam', b'light', b'mat',
             b'shape', b'geom', b'path', b'pt', b'cxn', b'anchor', b'ext',
             b'graphic', b'blip', b'pic', b'chart', b'ser', b'cat', b'val',
             b'ax', b'leg', b'title', b'plot', b'lay', b'theme', b'scheme',
             b'sld', b'master', b'notes', b'trans', b'timing', b'anim',
             b'audio', b'video', b'ole', b'cmt', b'rev', b'bm', b'hlink',
             b'fld', b'num', b'abs', b'lvl', b'start', b'jc', b'set', b'compat',
             b'rsid', b'proof', b'zoom', b'view', b'print', b'hdr', b'ftr',
             b'fnt', b'end', b'sect', b'pg', b'col', b'grid', b'tab', b'brk',
             b'sheet', b'wb', b'ws', b'fml', b'str', b'xf', b'numFmt', b'dxf',
             b'flt', b'sort', b'pivot', b'cache', b'def', b'name', b'calc',
             b'pane', b'sel', b'prot', b'lock', b'hid', b'vis', b'grp', b'outl',
             b'draw', b'client', b'data', b'valid', b'cond', b'rule', b'icon',
             b'bar', b'period', b'unit', b'pres', b'cSld', b'bg', b'sp', b'spPr',
             b'txBody', b'nv', b'ph', b'type', b'idx', b'mar', b'bu', b'fit',
             b'wrap', b'over', b'vert', b'horz', b'rel', b'Target', b'Type',
             b'Id', b'CT', b'Ext', b'Override', b'Def', b'Types', b'core',
             b'creator', b'title', b'subj', b'desc', b'kw', b'cat', b'modBy',
             b'rev', b'created', b'modified', b'App', b'Ver', b'Co', b'Mgr',
             b'Tmpl', b'Pages', b'Words', b'Chars', b'Lines', b'Paras', b'Slides',
             b'Notes', b'HidSld', b'MMClips', b'TTime', b'DocSec', b'Scale',
             b'Links', b'Shared', b'HLinks', b'DigSig', b'HeadPairs', b'Titles',
             b'PresFmt', b'grad', b'pat', b'solid', b'noFill', b'blipFill',
             b'ln', b'dash', b'round', b'bevel', b'miter', b'head', b'tail',
             b'effectLst', b'outer', b'inner', b'soft', b'refl', b'glow',
             b'scene3d', b'sp3d', b'cam', b'lightRig', b'bevelT', b'bevelB',
             b'latin', b'ea', b'cs', b'sym', b'hlink', b'highlight', b'uFill',
             b'solidFill', b'gradFill', b'gs', b'lin', b'path', b'tile', b'stretch',
             b'alpha', b'hue', b'sat', b'lum', b'tint', b'shade', b'srgb',
             b'scheme', b'sys', b'prst', b'dk1', b'lt1', b'accent', b'hlink',
             b'major', b'minor', b'fontScheme', b'fmtScheme', b'clrScheme',
             b'tableStyle', b'tcPr', b'tblPr', b'tblGrid', b'gridCol', b'tr', b'tc',
             b'band', b'first', b'last', b'ne', b'nw', b'se', b'sw', b'whole',
             b'pivot', b'ref', b'x', b'n', b'i', b'st', b'b', b'err', b'm', b'f', b'v',
             b'is', b't', b'si', b'r', b'rPr', b'numCache', b'strCache', b'pt',
             b'fmtCode', b'srcLinked', b'extLst', b'ext']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Def', b'Over', b'Choice', b'Fall', b'Start', b'End', b'Range',
                b'Ref', b'Data', b'Cache', b'View', b'Sel', b'Pane', b'Prot',
                b'Lock', b'Type', b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32', b'36',
             b'48', b'72', b'96', b'100', b'120', b'144', b'200', b'240', b'300',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom', b'middle',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria', b'Consolas']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V2_NEW').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 3000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.35:
                vals.add(str(rng.randrange(0, 200000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v2tag{i:06d}'.encode())
        attrs.add(f'w:v2attr{i:06d}'.encode())
        vals.add(f'v2val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra2_t, _extra2_a, _extra2_v = _generate_massive_ooxml_dicts_v2(100000)
_DOCX_TAGS  += _extra2_t
_DOCX_ATTRS += _extra2_a
_DOCX_VALS  += _extra2_v
print(f"OOXML second wave: +{len(_extra2_t)} tags, +{len(_extra2_a)} attrs, "
      f"+{len(_extra2_v)} vals  (additional new 100000 entries)")

# ── Third independent 100k expansion (new seed) ─────────────────────────────
def _generate_massive_ooxml_dicts_v3(target_total=100000):
    """Third wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:']
    stems = [b'document', b'body', b'section', b'paragraph', b'run', b'text',
             b'table', b'row', b'cell', b'style', b'font', b'color', b'fill',
             b'border', b'margin', b'padding', b'spacing', b'indent', b'align',
             b'width', b'height', b'size', b'scale', b'rotate', b'flip',
             b'transform', b'effect', b'shadow', b'glow', b'reflect', b'bevel',
             b'camera', b'light', b'material', b'shape', b'geometry', b'path',
             b'point', b'connection', b'anchor', b'extent', b'offset',
             b'graphic', b'blip', b'picture', b'chart', b'series', b'category',
             b'value', b'axis', b'legend', b'title', b'plot', b'layout',
             b'theme', b'scheme', b'slide', b'master', b'notes', b'transition',
             b'timing', b'animation', b'motion', b'audio', b'video', b'object',
             b'comment', b'revision', b'bookmark', b'hyperlink', b'field',
             b'instruction', b'numbering', b'abstract', b'level', b'start',
             b'justify', b'settings', b'compat', b'rsid', b'proofing', b'zoom',
             b'view', b'print', b'header', b'footer', b'footnote', b'endnote',
             b'page', b'column', b'grid', b'tab', b'break', b'keep', b'widow',
             b'sheet', b'workbook', b'worksheet', b'formula', b'shared',
             b'string', b'format', b'filter', b'sort', b'pivot', b'cache',
             b'defined', b'name', b'calculation', b'pane', b'selection',
             b'protection', b'lock', b'hidden', b'visible', b'group', b'outline',
             b'drawing', b'client', b'data', b'validation', b'conditional',
             b'rule', b'icon', b'bar', b'period', b'unit', b'presentation',
             b'background', b'shapeProps', b'textBody', b'nonVisual',
             b'placeholder', b'type', b'index', b'size', b'margin', b'bullet',
             b'autofit', b'wrap', b'overflow', b'vertical', b'horizontal',
             b'relationship', b'target', b'type', b'id', b'contentType',
             b'extension', b'override', b'default', b'coreProperties',
             b'creator', b'title', b'subject', b'description', b'keywords',
             b'category', b'lastModifiedBy', b'revision', b'created',
             b'modified', b'application', b'version', b'company', b'manager',
             b'template', b'pages', b'words', b'characters', b'lines',
             b'paragraphs', b'slides', b'notes', b'hiddenSlides', b'mmClips',
             b'totalTime', b'docSecurity', b'scaleCrop', b'linksUpToDate',
             b'sharedDoc', b'hyperlinksChanged', b'hyperlinkBase',
             b'gradient', b'pattern', b'solidFill', b'noFill', b'blipFill',
             b'line', b'dash', b'round', b'bevel', b'miter', b'headEnd',
             b'tailEnd', b'effectList', b'outerShadow', b'innerShadow',
             b'softEdge', b'reflection', b'glow', b'scene3d', b'shape3d',
             b'lightRig', b'bevelTop', b'bevelBottom', b'latin', b'eastAsia',
             b'complexScript', b'symbol', b'hyperlinkClick', b'highlight',
             b'underlineFill', b'gradientFill', b'gradientStop', b'linear',
             b'path', b'tile', b'stretch', b'alpha', b'hue', b'saturation',
             b'luminance', b'tint', b'shade', b'srgb', b'scheme', b'system',
             b'preset', b'dark1', b'light1', b'accent', b'hyperlink',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell',
             b'band', b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'text', b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target', b'Attr', b'Elem']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V3_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 4000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 300000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v3tag{i:06d}'.encode())
        attrs.add(f'w:v3attr{i:06d}'.encode())
        vals.add(f'v3val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra3_t, _extra3_a, _extra3_v = _generate_massive_ooxml_dicts_v3(100000)
_DOCX_TAGS  += _extra3_t
_DOCX_ATTRS += _extra3_a
_DOCX_VALS  += _extra3_v
print(f"OOXML third wave: +{len(_extra3_t)} tags, +{len(_extra3_a)} attrs, "
      f"+{len(_extra3_v)} vals  (additional new 100000 entries)")

# ── Fourth independent 100k expansion (continue) ────────────────────────────
def _generate_massive_ooxml_dicts_v4(target_total=100000):
    """Fourth wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:']
    stems = [b'doc', b'body', b'sect', b'para', b'run', b'txt', b'tbl', b'row',
             b'cell', b'sty', b'fnt', b'clr', b'fil', b'brd', b'mar', b'pad',
             b'spc', b'ind', b'aln', b'wdt', b'hgt', b'sz', b'scl', b'rot',
             b'flp', b'xfm', b'eff', b'shd', b'glw', b'rfl', b'bvl', b'cam',
             b'lgt', b'mat', b'shp', b'geo', b'pth', b'pt', b'cxn', b'anc',
             b'ext', b'off', b'grf', b'blp', b'pic', b'cht', b'ser', b'cat',
             b'val', b'axs', b'lgd', b'ttl', b'plt', b'lay', b'thm', b'sch',
             b'sld', b'mst', b'nts', b'trn', b'tmg', b'anm', b'mtn', b'aud',
             b'vid', b'ole', b'cmt', b'rev', b'bmk', b'hlk', b'fld', b'ins',
             b'num', b'abs', b'lvl', b'strt', b'jc', b'set', b'cmp', b'rsd',
             b'prf', b'zom', b'vw', b'prt', b'hdr', b'ftr', b'fnt', b'end',
             b'pg', b'col', b'grd', b'tab', b'brk', b'kp', b'wdw', b'sht',
             b'wbk', b'wst', b'fml', b'shr', b'str', b'fmt', b'flt', b'srt',
             b'pvt', b'cch', b'def', b'nam', b'clc', b'pan', b'sel', b'prt',
             b'lck', b'hid', b'vis', b'grp', b'otl', b'drw', b'cli', b'dat',
             b'vld', b'cnd', b'rul', b'icn', b'bar', b'prd', b'unt', b'prs',
             b'bg', b'sp', b'spp', b'txb', b'nv', b'ph', b'typ', b'idx',
             b'mar', b'bu', b'aft', b'wrp', b'ovr', b'vrt', b'hrz', b'rel',
             b'tgt', b'typ', b'id', b'ct', b'ext', b'ovr', b'def', b'cor',
             b'cre', b'tit', b'sub', b'dsc', b'kwd', b'cat', b'mod', b'rev',
             b'crd', b'mdf', b'app', b'ver', b'co', b'mgr', b'tmp', b'pgs',
             b'wds', b'chs', b'lns', b'prs', b'sld', b'nts', b'hsd', b'mmc',
             b'ttm', b'dsc', b'scl', b'lnk', b'shd', b'hlk', b'hlb', b'grd',
             b'pat', b'sld', b'nofil', b'blpfil', b'ln', b'dsh', b'rnd',
             b'bvl', b'mtr', b'hed', b'tail', b'efl', b'osh', b'ish', b'sfe',
             b'rfl', b'glw', b'sc3', b'sp3', b'lrg', b'bvt', b'bvb', b'lat',
             b'ea', b'cs', b'sym', b'hlc', b'hlg', b'ufl', b'sldfil', b'gs',
             b'lin', b'pth', b'til', b'str', b'alp', b'hue', b'sat', b'lum',
             b'tnt', b'shd', b'srg', b'sch', b'sys', b'prs', b'dk1', b'lt1',
             b'acc', b'hlk', b'maj', b'min', b'fsc', b'fmc', b'csc', b'tbs',
             b'tcp', b'tbp', b'tbg', b'gdc', b'tbr', b'tbc', b'bnd', b'frw',
             b'lrw', b'fcl', b'lcl', b'pva', b'ref', b'num', b'str', b'bol',
             b'err', b'mis', b'fml', b'val', b'rtx', b'txt', b'sss', b'run',
             b'rpr', b'nch', b'sch', b'pt', b'fcd', b'slk', b'exl', b'ext']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Def', b'Over', b'Choice', b'Fall', b'Start', b'End', b'Range',
                b'Ref', b'Data', b'Cache', b'View', b'Sel', b'Pane', b'Prot',
                b'Lock', b'Type', b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V4_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 5000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 400000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v4tag{i:06d}'.encode())
        attrs.add(f'w:v4attr{i:06d}'.encode())
        vals.add(f'v4val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra4_t, _extra4_a, _extra4_v = _generate_massive_ooxml_dicts_v4(100000)
_DOCX_TAGS  += _extra4_t
_DOCX_ATTRS += _extra4_a
_DOCX_VALS  += _extra4_v
print(f"OOXML fourth wave: +{len(_extra4_t)} tags, +{len(_extra4_a)} attrs, "
      f"+{len(_extra4_v)} vals  (additional new 100000 entries)")

# ── Fifth independent 100k expansion (continue) ─────────────────────────────
def _generate_massive_ooxml_dicts_v5(target_total=100000):
    """Fifth wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:', b'c15:']
    stems = [b'document', b'body', b'section', b'paragraph', b'run', b'text',
             b'table', b'row', b'cell', b'style', b'font', b'color', b'fill',
             b'border', b'margin', b'padding', b'spacing', b'indent', b'align',
             b'width', b'height', b'size', b'scale', b'rotate', b'flip',
             b'transform', b'effect', b'shadow', b'glow', b'reflect', b'bevel',
             b'camera', b'light', b'material', b'shape', b'geometry', b'path',
             b'point', b'connection', b'anchor', b'extent', b'offset',
             b'graphic', b'blip', b'picture', b'chart', b'series', b'category',
             b'value', b'axis', b'legend', b'title', b'plot', b'layout',
             b'theme', b'scheme', b'slide', b'master', b'notes', b'transition',
             b'timing', b'animation', b'motion', b'audio', b'video', b'object',
             b'comment', b'revision', b'bookmark', b'hyperlink', b'field',
             b'numbering', b'level', b'start', b'justify', b'settings',
             b'compat', b'rsid', b'proofing', b'zoom', b'view', b'print',
             b'header', b'footer', b'footnote', b'endnote', b'page', b'column',
             b'grid', b'tab', b'break', b'keep', b'widow', b'sheet', b'workbook',
             b'worksheet', b'formula', b'shared', b'string', b'format',
             b'filter', b'sort', b'pivot', b'cache', b'defined', b'name',
             b'calculation', b'pane', b'selection', b'protection', b'lock',
             b'hidden', b'visible', b'group', b'outline', b'drawing', b'client',
             b'data', b'validation', b'conditional', b'rule', b'icon', b'bar',
             b'period', b'unit', b'presentation', b'background', b'shapeProps',
             b'textBody', b'nonVisual', b'placeholder', b'type', b'index',
             b'margin', b'bullet', b'autofit', b'wrap', b'overflow',
             b'vertical', b'horizontal', b'relationship', b'target', b'id',
             b'contentType', b'extension', b'override', b'default',
             b'coreProperties', b'creator', b'title', b'subject',
             b'description', b'keywords', b'category', b'lastModifiedBy',
             b'revision', b'created', b'modified', b'application', b'version',
             b'company', b'manager', b'template', b'pages', b'words',
             b'characters', b'lines', b'paragraphs', b'slides', b'notes',
             b'hiddenSlides', b'totalTime', b'docSecurity', b'scaleCrop',
             b'linksUpToDate', b'sharedDoc', b'hyperlinksChanged',
             b'hyperlinkBase', b'gradient', b'pattern', b'solidFill',
             b'noFill', b'blipFill', b'line', b'dash', b'round', b'bevel',
             b'miter', b'headEnd', b'tailEnd', b'effectList', b'outerShadow',
             b'innerShadow', b'softEdge', b'reflection', b'glow', b'scene3d',
             b'shape3d', b'lightRig', b'bevelTop', b'bevelBottom', b'latin',
             b'eastAsia', b'complexScript', b'symbol', b'hyperlinkClick',
             b'highlight', b'underlineFill', b'gradientFill', b'gradientStop',
             b'linear', b'path', b'tile', b'stretch', b'alpha', b'hue',
             b'saturation', b'luminance', b'tint', b'shade', b'srgb',
             b'scheme', b'system', b'preset', b'dark1', b'light1', b'accent',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell', b'band',
             b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V5_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 6000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 500000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v5tag{i:06d}'.encode())
        attrs.add(f'w:v5attr{i:06d}'.encode())
        vals.add(f'v5val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra5_t, _extra5_a, _extra5_v = _generate_massive_ooxml_dicts_v5(100000)
_DOCX_TAGS  += _extra5_t
_DOCX_ATTRS += _extra5_a
_DOCX_VALS  += _extra5_v
print(f"OOXML fifth wave: +{len(_extra5_t)} tags, +{len(_extra5_a)} attrs, "
      f"+{len(_extra5_v)} vals  (additional new 100000 entries)")

# ── Sixth independent 100k expansion (continue) ─────────────────────────────
def _generate_massive_ooxml_dicts_v6(target_total=100000):
    """Sixth wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:', b'c15:',
                b'a16:', b'p15:', b'x15:']
    stems = [b'doc', b'body', b'sect', b'para', b'run', b'text', b'table', b'row',
             b'cell', b'style', b'font', b'color', b'fill', b'border', b'margin',
             b'padding', b'spacing', b'indent', b'align', b'width', b'height',
             b'size', b'scale', b'rotate', b'flip', b'transform', b'effect',
             b'shadow', b'glow', b'reflect', b'bevel', b'camera', b'light',
             b'material', b'shape', b'geometry', b'path', b'point', b'connection',
             b'anchor', b'extent', b'offset', b'graphic', b'blip', b'picture',
             b'chart', b'series', b'category', b'value', b'axis', b'legend',
             b'title', b'plot', b'layout', b'theme', b'scheme', b'slide',
             b'master', b'notes', b'transition', b'timing', b'animation',
             b'motion', b'audio', b'video', b'object', b'comment', b'revision',
             b'bookmark', b'hyperlink', b'field', b'numbering', b'level',
             b'start', b'justify', b'settings', b'compat', b'rsid', b'proofing',
             b'zoom', b'view', b'print', b'header', b'footer', b'footnote',
             b'endnote', b'page', b'column', b'grid', b'tab', b'break', b'keep',
             b'widow', b'sheet', b'workbook', b'worksheet', b'formula',
             b'shared', b'string', b'format', b'filter', b'sort', b'pivot',
             b'cache', b'defined', b'name', b'calculation', b'pane',
             b'selection', b'protection', b'lock', b'hidden', b'visible',
             b'group', b'outline', b'drawing', b'client', b'data', b'validation',
             b'conditional', b'rule', b'icon', b'bar', b'period', b'unit',
             b'presentation', b'background', b'shapeProps', b'textBody',
             b'nonVisual', b'placeholder', b'type', b'index', b'margin',
             b'bullet', b'autofit', b'wrap', b'overflow', b'vertical',
             b'horizontal', b'relationship', b'target', b'id', b'contentType',
             b'extension', b'override', b'default', b'coreProperties',
             b'creator', b'title', b'subject', b'description', b'keywords',
             b'category', b'lastModifiedBy', b'revision', b'created',
             b'modified', b'application', b'version', b'company', b'manager',
             b'template', b'pages', b'words', b'characters', b'lines',
             b'paragraphs', b'slides', b'notes', b'hiddenSlides', b'totalTime',
             b'docSecurity', b'scaleCrop', b'linksUpToDate', b'sharedDoc',
             b'hyperlinksChanged', b'hyperlinkBase', b'gradient', b'pattern',
             b'solidFill', b'noFill', b'blipFill', b'line', b'dash', b'round',
             b'bevel', b'miter', b'headEnd', b'tailEnd', b'effectList',
             b'outerShadow', b'innerShadow', b'softEdge', b'reflection',
             b'glow', b'scene3d', b'shape3d', b'lightRig', b'bevelTop',
             b'bevelBottom', b'latin', b'eastAsia', b'complexScript', b'symbol',
             b'hyperlinkClick', b'highlight', b'underlineFill', b'gradientFill',
             b'gradientStop', b'linear', b'path', b'tile', b'stretch', b'alpha',
             b'hue', b'saturation', b'luminance', b'tint', b'shade', b'srgb',
             b'scheme', b'system', b'preset', b'dark1', b'light1', b'accent',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell', b'band',
             b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V6_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 7000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 600000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v6tag{i:06d}'.encode())
        attrs.add(f'w:v6attr{i:06d}'.encode())
        vals.add(f'v6val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra6_t, _extra6_a, _extra6_v = _generate_massive_ooxml_dicts_v6(100000)
_DOCX_TAGS  += _extra6_t
_DOCX_ATTRS += _extra6_a
_DOCX_VALS  += _extra6_v
print(f"OOXML sixth wave: +{len(_extra6_t)} tags, +{len(_extra6_a)} attrs, "
      f"+{len(_extra6_v)} vals  (additional new 100000 entries)")

# ── Seventh independent 100k expansion (continue) ───────────────────────────
def _generate_massive_ooxml_dicts_v7(target_total=100000):
    """Seventh wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:', b'c15:',
                b'a16:', b'p15:', b'x15:', b'w17:', b'a17:']
    stems = [b'document', b'body', b'section', b'paragraph', b'run', b'text',
             b'table', b'row', b'cell', b'style', b'font', b'color', b'fill',
             b'border', b'margin', b'padding', b'spacing', b'indent', b'align',
             b'width', b'height', b'size', b'scale', b'rotate', b'flip',
             b'transform', b'effect', b'shadow', b'glow', b'reflect', b'bevel',
             b'camera', b'light', b'material', b'shape', b'geometry', b'path',
             b'point', b'connection', b'anchor', b'extent', b'offset',
             b'graphic', b'blip', b'picture', b'chart', b'series', b'category',
             b'value', b'axis', b'legend', b'title', b'plot', b'layout',
             b'theme', b'scheme', b'slide', b'master', b'notes', b'transition',
             b'timing', b'animation', b'motion', b'audio', b'video', b'object',
             b'comment', b'revision', b'bookmark', b'hyperlink', b'field',
             b'numbering', b'level', b'start', b'justify', b'settings',
             b'compat', b'rsid', b'proofing', b'zoom', b'view', b'print',
             b'header', b'footer', b'footnote', b'endnote', b'page', b'column',
             b'grid', b'tab', b'break', b'keep', b'widow', b'sheet', b'workbook',
             b'worksheet', b'formula', b'shared', b'string', b'format',
             b'filter', b'sort', b'pivot', b'cache', b'defined', b'name',
             b'calculation', b'pane', b'selection', b'protection', b'lock',
             b'hidden', b'visible', b'group', b'outline', b'drawing', b'client',
             b'data', b'validation', b'conditional', b'rule', b'icon', b'bar',
             b'period', b'unit', b'presentation', b'background', b'shapeProps',
             b'textBody', b'nonVisual', b'placeholder', b'type', b'index',
             b'margin', b'bullet', b'autofit', b'wrap', b'overflow',
             b'vertical', b'horizontal', b'relationship', b'target', b'id',
             b'contentType', b'extension', b'override', b'default',
             b'coreProperties', b'creator', b'title', b'subject',
             b'description', b'keywords', b'category', b'lastModifiedBy',
             b'revision', b'created', b'modified', b'application', b'version',
             b'company', b'manager', b'template', b'pages', b'words',
             b'characters', b'lines', b'paragraphs', b'slides', b'notes',
             b'hiddenSlides', b'totalTime', b'docSecurity', b'scaleCrop',
             b'linksUpToDate', b'sharedDoc', b'hyperlinksChanged',
             b'hyperlinkBase', b'gradient', b'pattern', b'solidFill',
             b'noFill', b'blipFill', b'line', b'dash', b'round', b'bevel',
             b'miter', b'headEnd', b'tailEnd', b'effectList', b'outerShadow',
             b'innerShadow', b'softEdge', b'reflection', b'glow', b'scene3d',
             b'shape3d', b'lightRig', b'bevelTop', b'bevelBottom', b'latin',
             b'eastAsia', b'complexScript', b'symbol', b'hyperlinkClick',
             b'highlight', b'underlineFill', b'gradientFill', b'gradientStop',
             b'linear', b'path', b'tile', b'stretch', b'alpha', b'hue',
             b'saturation', b'luminance', b'tint', b'shade', b'srgb',
             b'scheme', b'system', b'preset', b'dark1', b'light1', b'accent',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell', b'band',
             b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V7_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 8000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 700000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v7tag{i:06d}'.encode())
        attrs.add(f'w:v7attr{i:06d}'.encode())
        vals.add(f'v7val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra7_t, _extra7_a, _extra7_v = _generate_massive_ooxml_dicts_v7(100000)
_DOCX_TAGS  += _extra7_t
_DOCX_ATTRS += _extra7_a
_DOCX_VALS  += _extra7_v
print(f"OOXML seventh wave: +{len(_extra7_t)} tags, +{len(_extra7_a)} attrs, "
      f"+{len(_extra7_v)} vals  (additional new 100000 entries)")

# ── Eighth independent 100k expansion (continue) ────────────────────────────
def _generate_massive_ooxml_dicts_v8(target_total=100000):
    """Eighth wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:', b'c15:',
                b'a16:', b'p15:', b'x15:', b'w17:', b'a17:', b'p16:', b'x16:']
    stems = [b'document', b'body', b'section', b'paragraph', b'run', b'text',
             b'table', b'row', b'cell', b'style', b'font', b'color', b'fill',
             b'border', b'margin', b'padding', b'spacing', b'indent', b'align',
             b'width', b'height', b'size', b'scale', b'rotate', b'flip',
             b'transform', b'effect', b'shadow', b'glow', b'reflect', b'bevel',
             b'camera', b'light', b'material', b'shape', b'geometry', b'path',
             b'point', b'connection', b'anchor', b'extent', b'offset',
             b'graphic', b'blip', b'picture', b'chart', b'series', b'category',
             b'value', b'axis', b'legend', b'title', b'plot', b'layout',
             b'theme', b'scheme', b'slide', b'master', b'notes', b'transition',
             b'timing', b'animation', b'motion', b'audio', b'video', b'object',
             b'comment', b'revision', b'bookmark', b'hyperlink', b'field',
             b'numbering', b'level', b'start', b'justify', b'settings',
             b'compat', b'rsid', b'proofing', b'zoom', b'view', b'print',
             b'header', b'footer', b'footnote', b'endnote', b'page', b'column',
             b'grid', b'tab', b'break', b'keep', b'widow', b'sheet', b'workbook',
             b'worksheet', b'formula', b'shared', b'string', b'format',
             b'filter', b'sort', b'pivot', b'cache', b'defined', b'name',
             b'calculation', b'pane', b'selection', b'protection', b'lock',
             b'hidden', b'visible', b'group', b'outline', b'drawing', b'client',
             b'data', b'validation', b'conditional', b'rule', b'icon', b'bar',
             b'period', b'unit', b'presentation', b'background', b'shapeProps',
             b'textBody', b'nonVisual', b'placeholder', b'type', b'index',
             b'margin', b'bullet', b'autofit', b'wrap', b'overflow',
             b'vertical', b'horizontal', b'relationship', b'target', b'id',
             b'contentType', b'extension', b'override', b'default',
             b'coreProperties', b'creator', b'title', b'subject',
             b'description', b'keywords', b'category', b'lastModifiedBy',
             b'revision', b'created', b'modified', b'application', b'version',
             b'company', b'manager', b'template', b'pages', b'words',
             b'characters', b'lines', b'paragraphs', b'slides', b'notes',
             b'hiddenSlides', b'totalTime', b'docSecurity', b'scaleCrop',
             b'linksUpToDate', b'sharedDoc', b'hyperlinksChanged',
             b'hyperlinkBase', b'gradient', b'pattern', b'solidFill',
             b'noFill', b'blipFill', b'line', b'dash', b'round', b'bevel',
             b'miter', b'headEnd', b'tailEnd', b'effectList', b'outerShadow',
             b'innerShadow', b'softEdge', b'reflection', b'glow', b'scene3d',
             b'shape3d', b'lightRig', b'bevelTop', b'bevelBottom', b'latin',
             b'eastAsia', b'complexScript', b'symbol', b'hyperlinkClick',
             b'highlight', b'underlineFill', b'gradientFill', b'gradientStop',
             b'linear', b'path', b'tile', b'stretch', b'alpha', b'hue',
             b'saturation', b'luminance', b'tint', b'shade', b'srgb',
             b'scheme', b'system', b'preset', b'dark1', b'light1', b'accent',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell', b'band',
             b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V8_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 9000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 800000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v8tag{i:06d}'.encode())
        attrs.add(f'w:v8attr{i:06d}'.encode())
        vals.add(f'v8val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra8_t, _extra8_a, _extra8_v = _generate_massive_ooxml_dicts_v8(100000)
_DOCX_TAGS  += _extra8_t
_DOCX_ATTRS += _extra8_a
_DOCX_VALS  += _extra8_v
print(f"OOXML eighth wave: +{len(_extra8_t)} tags, +{len(_extra8_a)} attrs, "
      f"+{len(_extra8_v)} vals  (additional new 100000 entries)")

# ── Ninth independent 100k expansion (continue) ─────────────────────────────
def _generate_massive_ooxml_dicts_v9(target_total=100000):
    """Ninth wave of ~100k fresh OOXML-style entries."""
    import itertools, hashlib, random
    prefixes = [b'w:', b'a:', b'p:', b'x:', b'r:', b'c:', b'dgm:', b'pic:', b'mc:',
                b'vt:', b'cp:', b'dc:', b'ep:', b'wp:', b'xdr:', b'a14:', b'a15:',
                b'p14:', b'x14:', b'm:', b'o:', b'v:', b'w14:', b'w15:', b'w16:',
                b'slp:', b'th:', b'cxn:', b'grp:', b's:', b'wps:', b'wpg:', b'aink:',
                b'am3d:', b'c14:', b'dgm14:', b'pic14:', b'r14:', b'wp14:', b'c15:',
                b'a16:', b'p15:', b'x15:', b'w17:', b'a17:', b'p16:', b'x16:', b'w18:']
    stems = [b'document', b'body', b'section', b'paragraph', b'run', b'text',
             b'table', b'row', b'cell', b'style', b'font', b'color', b'fill',
             b'border', b'margin', b'padding', b'spacing', b'indent', b'align',
             b'width', b'height', b'size', b'scale', b'rotate', b'flip',
             b'transform', b'effect', b'shadow', b'glow', b'reflect', b'bevel',
             b'camera', b'light', b'material', b'shape', b'geometry', b'path',
             b'point', b'connection', b'anchor', b'extent', b'offset',
             b'graphic', b'blip', b'picture', b'chart', b'series', b'category',
             b'value', b'axis', b'legend', b'title', b'plot', b'layout',
             b'theme', b'scheme', b'slide', b'master', b'notes', b'transition',
             b'timing', b'animation', b'motion', b'audio', b'video', b'object',
             b'comment', b'revision', b'bookmark', b'hyperlink', b'field',
             b'numbering', b'level', b'start', b'justify', b'settings',
             b'compat', b'rsid', b'proofing', b'zoom', b'view', b'print',
             b'header', b'footer', b'footnote', b'endnote', b'page', b'column',
             b'grid', b'tab', b'break', b'keep', b'widow', b'sheet', b'workbook',
             b'worksheet', b'formula', b'shared', b'string', b'format',
             b'filter', b'sort', b'pivot', b'cache', b'defined', b'name',
             b'calculation', b'pane', b'selection', b'protection', b'lock',
             b'hidden', b'visible', b'group', b'outline', b'drawing', b'client',
             b'data', b'validation', b'conditional', b'rule', b'icon', b'bar',
             b'period', b'unit', b'presentation', b'background', b'shapeProps',
             b'textBody', b'nonVisual', b'placeholder', b'type', b'index',
             b'margin', b'bullet', b'autofit', b'wrap', b'overflow',
             b'vertical', b'horizontal', b'relationship', b'target', b'id',
             b'contentType', b'extension', b'override', b'default',
             b'coreProperties', b'creator', b'title', b'subject',
             b'description', b'keywords', b'category', b'lastModifiedBy',
             b'revision', b'created', b'modified', b'application', b'version',
             b'company', b'manager', b'template', b'pages', b'words',
             b'characters', b'lines', b'paragraphs', b'slides', b'notes',
             b'hiddenSlides', b'totalTime', b'docSecurity', b'scaleCrop',
             b'linksUpToDate', b'sharedDoc', b'hyperlinksChanged',
             b'hyperlinkBase', b'gradient', b'pattern', b'solidFill',
             b'noFill', b'blipFill', b'line', b'dash', b'round', b'bevel',
             b'miter', b'headEnd', b'tailEnd', b'effectList', b'outerShadow',
             b'innerShadow', b'softEdge', b'reflection', b'glow', b'scene3d',
             b'shape3d', b'lightRig', b'bevelTop', b'bevelBottom', b'latin',
             b'eastAsia', b'complexScript', b'symbol', b'hyperlinkClick',
             b'highlight', b'underlineFill', b'gradientFill', b'gradientStop',
             b'linear', b'path', b'tile', b'stretch', b'alpha', b'hue',
             b'saturation', b'luminance', b'tint', b'shade', b'srgb',
             b'scheme', b'system', b'preset', b'dark1', b'light1', b'accent',
             b'majorFont', b'minorFont', b'fontScheme', b'formatScheme',
             b'colorScheme', b'tableStyle', b'tableCellProps', b'tableProps',
             b'tableGrid', b'gridColumn', b'tableRow', b'tableCell', b'band',
             b'firstRow', b'lastRow', b'firstColumn', b'lastColumn',
             b'pivotArea', b'reference', b'numeric', b'string', b'boolean',
             b'error', b'missing', b'formula', b'value', b'richText',
             b'sharedString', b'run', b'runProps', b'numberCache',
             b'stringCache', b'point', b'formatCode', b'sourceLinked',
             b'extensionList', b'extension']
    suffixes = [b'', b'Pr', b'Props', b'Ref', b'Lst', b'Id', b'Sz', b'W', b'H',
                b'Color', b'Fill', b'Ln', b'Effect', b'Style', b'Tx', b'Body',
                b'Default', b'Override', b'Choice', b'Fallback', b'Start',
                b'End', b'Range', b'Reference', b'Data', b'Cache', b'View',
                b'Selection', b'Pane', b'Protection', b'Lock', b'Type',
                b'Val', b'Name', b'Target']
    units = [b'0', b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'10',
             b'12', b'14', b'16', b'18', b'20', b'22', b'24', b'28', b'32',
             b'36', b'48', b'72', b'96', b'100', b'120', b'144', b'200',
             b'true', b'false', b'on', b'off', b'yes', b'no', b'none', b'auto',
             b'left', b'right', b'center', b'both', b'top', b'bottom',
             b'single', b'double', b'thick', b'thin', b'solid', b'dashed',
             b'pt', b'in', b'cm', b'mm', b'px', b'%', b'emu',
             b'000000', b'FFFFFF', b'FF0000', b'00FF00', b'0000FF',
             b'Calibri', b'Arial', b'Times New Roman', b'Cambria']

    seed = int.from_bytes(hashlib.sha256(b'JPQ7_OOXML_100K_V9_CONTINUE').digest(), 'big')
    rng = random.Random(seed)
    tags, attrs, vals = set(), set(), set()

    for pref, stem, suf in itertools.product(prefixes, stems, suffixes):
        name = pref + stem + suf
        if 2 <= len(name) <= 64:
            tags.add(name)
            if len(name) <= 48:
                attrs.add(name)
        if len(tags) + len(attrs) > target_total * 0.65:
            break

    for v in units:
        vals.add(v)
    for i in range(0, 10000):
        vals.add(str(i).encode())
        vals.add(f'{i}pt'.encode())
        vals.add(f'{i}px'.encode())
        vals.add(f'{i/2:.1f}'.encode())
    for h in range(0, 256):
        vals.add(f'{h:02X}{h:02X}{h:02X}'.encode())

    while len(tags) + len(attrs) + len(vals) < target_total:
        kind = rng.randrange(3)
        if kind == 0:
            s = rng.choice(prefixes) + rng.choice(stems) + rng.choice(suffixes)
            if 2 <= len(s) <= 64: tags.add(s)
        elif kind == 1:
            s = rng.choice(prefixes) + rng.choice(stems)
            if 2 <= len(s) <= 48: attrs.add(s)
        else:
            s = rng.choice(stems) + rng.choice(suffixes)
            if 1 <= len(s) <= 48: vals.add(s)
            if rng.random() < 0.3:
                vals.add(str(rng.randrange(0, 900000)).encode())

    i = 0
    while len(tags) + len(attrs) + len(vals) < target_total:
        tags.add(f'w:v9tag{i:06d}'.encode())
        attrs.add(f'w:v9attr{i:06d}'.encode())
        vals.add(f'v9val{i:06d}'.encode())
        i += 1
    return list(tags), list(attrs), list(vals)

_extra9_t, _extra9_a, _extra9_v = _generate_massive_ooxml_dicts_v9(100000)
_DOCX_TAGS  += _extra9_t
_DOCX_ATTRS += _extra9_a
_DOCX_VALS  += _extra9_v
print(f"OOXML ninth wave: +{len(_extra9_t)} tags, +{len(_extra9_a)} attrs, "
      f"+{len(_extra9_v)} vals  (additional new 100000 entries)")


_DOCX_TAGS  = list(dict.fromkeys(_DOCX_TAGS))
_DOCX_ATTRS = list(dict.fromkeys(_DOCX_ATTRS))
_DOCX_VALS  = list(dict.fromkeys(_DOCX_VALS))

_DOCX_COMPOUND_SEEDS_RAW = [
    (b'w:jc',        [(b'w:val', b'center')]),
    (b'w:jc',        [(b'w:val', b'both')]),
    (b'w:jc',        [(b'w:val', b'left')]),
    (b'w:jc',        [(b'w:val', b'right')]),
    (b'w:jc',        [(b'w:val', b'distribute')]),
    (b'w:jc',        [(b'w:val', b'start')]),
    (b'w:sz',        [(b'w:val', b'24')]),
    (b'w:sz',        [(b'w:val', b'22')]),
    (b'w:sz',        [(b'w:val', b'20')]),
    (b'w:sz',        [(b'w:val', b'28')]),
    (b'w:sz',        [(b'w:val', b'32')]),
    (b'w:sz',        [(b'w:val', b'36')]),
    (b'w:szCs',      [(b'w:val', b'24')]),
    (b'w:szCs',      [(b'w:val', b'22')]),
    (b'w:szCs',      [(b'w:val', b'28')]),
    (b'w:b',         [(b'w:val', b'1')]),
    (b'w:b',         [(b'w:val', b'0')]),
    (b'w:b',         []),
    (b'w:bCs',       []),
    (b'w:i',         []),
    (b'w:iCs',       []),
    (b'w:u',         [(b'w:val', b'single')]),
    (b'w:color',     [(b'w:val', b'000000')]),
    (b'w:color',     [(b'w:val', b'1F1F1F')]),
    (b'w:color',     [(b'w:val', b'2E74B5')]),
    (b'w:color',     [(b'w:val', b'auto')]),
    (b'w:color',     [(b'w:val', b'auto'), (b'w:themeColor', b'text1')]),
    (b'w:pStyle',    [(b'w:val', b'Normal')]),
    (b'w:pStyle',    [(b'w:val', b'Heading 1')]),
    (b'w:pStyle',    [(b'w:val', b'Heading 2')]),
    (b'w:pStyle',    [(b'w:val', b'Heading 3')]),
    (b'w:pStyle',    [(b'w:val', b'Title')]),
    (b'w:pStyle',    [(b'w:val', b'Subtitle')]),
    (b'w:rStyle',    [(b'w:val', b'Hyperlink')]),
    (b'w:rFonts',    [(b'w:ascii', b'Calibri'), (b'w:hAnsi', b'Calibri')]),
    (b'w:rFonts',    [(b'w:ascii', b'Arial'), (b'w:hAnsi', b'Arial')]),
    (b'w:rFonts',    [(b'w:ascii', b'Times New Roman'),
                      (b'w:hAnsi', b'Times New Roman')]),
    (b'w:rFonts',    [(b'w:asciiTheme', b'minorHAnsi'),
                      (b'w:hAnsiTheme', b'minorHAnsi')]),
    (b'w:lang',      [(b'w:val', b'en-US')]),
    (b'w:lang',      [(b'w:val', b'en-GB')]),
    (b'w:vertAlign', [(b'w:val', b'superscript')]),
    (b'w:vertAlign', [(b'w:val', b'subscript')]),
    (b'w:pgSz',      [(b'w:w', b'12240'), (b'w:h', b'15840')]),
    (b'w:pgSz',      [(b'w:w', b'11906'), (b'w:h', b'16838')]),
    (b'w:pgMar',     [(b'w:top', b'1440'), (b'w:right', b'1440'),
                      (b'w:bottom', b'1440'), (b'w:left', b'1440'),
                      (b'w:header', b'720'), (b'w:footer', b'720'),
                      (b'w:gutter', b'0')]),
    (b'w:spacing',   [(b'w:after', b'0'), (b'w:line', b'240'),
                      (b'w:lineRule', b'auto')]),
    (b'w:spacing',   [(b'w:before', b'0'), (b'w:after', b'0')]),
    (b'w:ind',       [(b'w:firstLine', b'720')]),
    (b'w:ind',       [(b'w:left', b'720')]),
    (b'w:rPr',       []),
    (b'w:pPr',       []),
    (b'w:p',         []),
    (b'w:r',         []),
    (b'w:t',         [(b'xml:space', b'preserve')]),
    (b'w:t',         []),
    (b'w:body',      []),
    (b'w:document',  []),
    (b'w:sectPr',    []),
    (b'w:tbl',       []),
    (b'w:tr',        []),
    (b'w:tc',        []),
    (b'w:hyperlink', [(b'r:id', b'rId1')]),
    (b'w:bookmarkStart', [(b'w:id', b'0'), (b'w:name', b'_GoBack')]),
    (b'w:proofErr', [(b'w:type', b'spellStart')]),
    (b'w:proofErr', [(b'w:type', b'spellEnd')]),
    (b'w:proofErr', [(b'w:type', b'gramStart')]),
    (b'w:proofErr', [(b'w:type', b'gramEnd')]),
    (b'w:rsid',     []),
    (b'w:lang',     [(b'w:eastAsia', b'en-US')]),
    (b'w:tab',      []),
    (b'w:br',       []),
    (b'w:lastRenderedPageBreak', []),
    (b'w:keepNext', []),
    (b'w:keepLines', []),
    (b'w:widowControl', [(b'w:val', b'0')]),
    (b'w:pageBreakBefore', []),
    (b'w:outlineLvl', [(b'w:val', b'0')]),
    (b'w:outlineLvl', [(b'w:val', b'1')]),
    (b'w:outlineLvl', [(b'w:val', b'2')]),
    (b'w:shd',      [(b'w:val', b'clear'), (b'w:color', b'auto'),
                     (b'w:fill', b'FFFFFF')]),
    (b'w:tblW',     [(b'w:w', b'0'), (b'w:type', b'auto')]),
    (b'w:tblLayout', [(b'w:type', b'autofit')]),
    (b'w:tblStyle', [(b'w:val', b'TableGrid')]),
    (b'w:tcW',      [(b'w:w', b'0'), (b'w:type', b'auto')]),
    (b'w:highlight', [(b'w:val', b'none')]),
    (b'w:caps',     []),
    (b'w:smallCaps', []),
    (b'w:strike',   []),
    (b'w:dstrike',  []),
    (b'w:vanish',   []),
    (b'w:noProof',  []),
]

_DOCX_COMPOUND_SEEDS_RAW += [
    (b'sheetPr',        []),
    (b'sheetViews',     []),
    (b'sheetView',      [(b'workbookViewId', b'0')]),
    (b'sheetView',      [(b'workbookViewId', b'0'), (b'showGridLines', b'1')]),
    (b'dimension',      [(b'ref', b'A1')]),
    (b'sheetFormatPr',  [(b'defaultRowHeight', b'15')]),
    (b'cols',           []),
    (b'sheetData',      []),
    (b'row',            [(b'r', b'1')]),
    (b'c',              [(b't', b's')]),
    (b'c',              [(b't', b'n')]),
    (b'c',              []),
    (b'v',              []),
    (b'f',              []),
    (b'is',             []),
    (b't',              [(b'xml:space', b'preserve')]),
    (b't',              []),
    (b'workbookPr',     [(b'date1904', b'0')]),
    (b'workbookPr',     []),
    (b'bookViews',      []),
    (b'workbookView',   [(b'xWindow', b'0'), (b'yWindow', b'0'),
                         (b'windowWidth', b'16384'), (b'windowHeight', b'8192')]),
    (b'sheets',         []),
    (b'sheet',          []),
    (b'calcPr',         [(b'calcId', b'191029')]),
    (b'calcPr',         []),
    (b'styleSheet',     []),
    (b'numFmts',        [(b'count', b'0')]),
    (b'fonts',          [(b'count', b'1')]),
    (b'fills',          [(b'count', b'2')]),
    (b'borders',        [(b'count', b'1')]),
    (b'cellStyleXfs',   [(b'count', b'1')]),
    (b'cellXfs',        [(b'count', b'1')]),
    (b'cellStyles',     [(b'count', b'1')]),
    (b'dxfs',           [(b'count', b'0')]),
    (b'tableStyles',    [(b'count', b'0'), (b'defaultTableStyle', b'TableStyleMedium2'),
                         (b'defaultPivotStyle', b'PivotStyleLight16')]),
    (b'font',           []),
    (b'fill',           []),
    (b'border',         []),
    (b'xf',             [(b'numFmtId', b'0'), (b'fontId', b'0'), (b'fillId', b'0'),
                         (b'borderId', b'0'), (b'xfId', b'0')]),
    (b'xf',             []),
    (b'sldMasterIdLst', []),
    (b'sldIdLst',       []),
    (b'sldSz',          [(b'cx', b'9144000'), (b'cy', b'6858000')]),
    (b'sldSz',          [(b'cx', b'9144000'), (b'cy', b'6858000'),
                         (b'type', b'screen4x3')]),
    (b'notesSz',        [(b'cx', b'6858000'), (b'cy', b'9144000')]),
    (b'defaultTextStyle', []),
    (b'clrMap',         [(b'bg1', b'lt1'), (b'tx1', b'dk1'),
                         (b'bg2', b'lt2'), (b'tx2', b'dk2'),
                         (b'accent1', b'accent1'), (b'accent2', b'accent2'),
                         (b'accent3', b'accent3'), (b'accent4', b'accent4'),
                         (b'accent5', b'accent5'), (b'accent6', b'accent6'),
                         (b'hlink', b'hlink'), (b'folHlink', b'folHlink')]),
    (b'cSld',           []),
    (b'spTree',         []),
    (b'grpSp',          []),
    (b'grpSpPr',        []),
    (b'xfrm',           []),
    (b'off',            [(b'x', b'0'), (b'y', b'0')]),
    (b'ext',            []),
    (b'chOff',          [(b'x', b'0'), (b'y', b'0')]),
    (b'chExt',          []),
    (b'sp',             []),
    (b'nvSpPr',         []),
    (b'cNvPr',          [(b'id', b'1'), (b'name', b'')]),
    (b'cNvSpPr',        []),
    (b'spPr',           []),
    (b'txBody',         []),
    (b'bodyPr',         [(b'rtlCol', b'0')]),
    (b'bodyPr',         []),
    (b'lstStyle',       []),
    (b'p',              []),
    (b'pPr',            []),
    (b'r',              []),
    (b'rPr',            [(b'lang', b'en-US'), (b'dirty', b'0')]),
    (b't',              []),
    (b'endParaRPr',     [(b'lang', b'en-US'), (b'dirty', b'0')]),
    (b'endParaRPr',     [(b'lang', b'en-US')]),
    # Extra compounds for denser DOCX / XLSX / PPTX dictionary coverage
    (b'sst',            [(b'count', b'0'), (b'uniqueCount', b'0')]),
    (b'sst',            []),
    (b'si',             []),
    (b'row',            [(b'r', b'1')]),
    (b'c',              [(b't', b's')]),
    (b'c',              [(b't', b'n')]),
    (b'c',              [(b's', b'0')]),
    (b'numFmt',         [(b'numFmtId', b'0'), (b'formatCode', b'General')]),
    (b'patternFill',    [(b'patternType', b'none')]),
    (b'patternFill',    [(b'patternType', b'gray125')]),
    (b'fgColor',        [(b'rgb', b'FF000000')]),
    (b'bgColor',        [(b'indexed', b'64')]),
    (b'color',          [(b'theme', b'1')]),
    (b'sz',             [(b'val', b'11')]),
    (b'name',           [(b'val', b'Calibri')]),
    (b'xf',             [(b'numFmtId', b'0'), (b'fontId', b'0'), (b'fillId', b'0'),
                         (b'borderId', b'0'), (b'xfId', b'0')]),
    (b'cellStyle',      [(b'name', b'Normal'), (b'xfId', b'0')]),
    (b'pageMargins',    [(b'left', b'0.7'), (b'right', b'0.7'),
                         (b'top', b'0.75'), (b'bottom', b'0.75')]),
    (b'w:spacing',      [(b'w:after', b'0'), (b'w:line', b'276'), (b'w:lineRule', b'auto')]),
    (b'w:spacing',      [(b'w:before', b'0'), (b'w:after', b'0')]),
    (b'w:ind',          [(b'w:left', b'0')]),
    (b'w:jc',           [(b'w:val', b'both')]),
    (b'w:sz',           [(b'w:val', b'22')]),
    (b'w:rFonts',       [(b'w:ascii', b'Calibri'), (b'w:hAnsi', b'Calibri')]),
    (b'w:rFonts',       [(b'w:asciiTheme', b'minorHAnsi'),
                         (b'w:hAnsiTheme', b'minorHAnsi')]),
    (b'w:color',        [(b'w:val', b'000000')]),
    (b'w:shd',          [(b'w:val', b'clear'), (b'w:fill', b'auto')]),
    (b'w:tblW',         [(b'w:w', b'0'), (b'w:type', b'auto')]),
    (b'w:tcW',          [(b'w:w', b'0'), (b'w:type', b'auto')]),
    (b'w:vAlign',       [(b'w:val', b'center')]),
    (b'a:off',          [(b'x', b'0'), (b'y', b'0')]),
    (b'a:ext',          [(b'cx', b'0'), (b'cy', b'0')]),
    (b'a:solidFill',    []),
    (b'a:srgbClr',      [(b'val', b'000000')]),
    (b'a:schemeClr',    [(b'val', b'tx1')]),
    (b'a:latin',        [(b'typeface', b'Calibri')]),
    (b'p:cNvPr',        [(b'id', b'1'), (b'name', b'')]),
    (b'p:spPr',         []),
    (b'p:txBody',       []),
    (b'a:bodyPr',       []),
    (b'a:lstStyle',     []),
    (b'a:p',            []),
    (b'a:r',            []),
    (b'a:rPr',          []),
    (b'a:t',            []),
]

def _build_compound_seed():
    tag_idx  = {t: i for i, t in enumerate(_DOCX_TAGS)}
    attr_idx = {a: i for i, a in enumerate(_DOCX_ATTRS)}
    val_idx  = {v: i for i, v in enumerate(_DOCX_VALS)}
    out = []
    for tag_b, attrs_b in _DOCX_COMPOUND_SEEDS_RAW:
        ti = tag_idx.get(tag_b)
        if ti is None: continue
        pairs = []; ok = True
        for a_b, v_b in attrs_b:
            ai = attr_idx.get(a_b); vi = val_idx.get(v_b)
            if ai is None or vi is None: ok = False; break
            pairs.append((ai, vi))
        if ok: out.append((ti, tuple(pairs)))
    return out

_DOCX_COMPOUNDS_SEED = _build_compound_seed()
print(f"Compound seed: {len(_DOCX_COMPOUNDS_SEED)} pre-defined OOXML combos")

# ── XML SEED SIGNATURE (100% losslessness across code versions) ──────────────
_XML_SEED_SIG_CACHE = None

def _xml_seed_signature():
    """Deterministic 4-byte SHA-256 signature of the XML seed dicts.

    If any seed ever changes, files encoded with the old seeds will FAIL
    LOUDLY (TransformError) instead of silently corrupting on decode.
    """
    hasher = hashlib.sha256()
    hasher.update(b"PPMD_XML_SEEDS_V1|")
    for item in _DOCX_TAGS:
        hasher.update(struct.pack('<I', len(item)))
        hasher.update(item)
    for item in _DOCX_ATTRS:
        hasher.update(struct.pack('<I', len(item)))
        hasher.update(item)
    for item in _DOCX_VALS:
        hasher.update(struct.pack('<I', len(item)))
        hasher.update(item)
    for ti, pairs in _DOCX_COMPOUNDS_SEED:
        hasher.update(struct.pack('<II', ti, len(pairs)))
        for ai, vi in pairs:
            hasher.update(struct.pack('<II', ai, vi))
    return hasher.digest()[:4]

def _get_xml_sig():
    global _XML_SEED_SIG_CACHE
    if _XML_SEED_SIG_CACHE is None:
        _XML_SEED_SIG_CACHE = _xml_seed_signature()
    return _XML_SEED_SIG_CACHE

_SEED_BASED_MAGICS = frozenset((0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x6A))

def _xml_attach_sig(payload):
    """Wrap a seed-based XML payload as 0x58 0x6B + 4-byte sig + payload."""
    if not payload or len(payload) < 2: return payload
    if payload[0] != 0x58: return payload
    if payload[1] not in _SEED_BASED_MAGICS: return payload
    # Signature is prepended BEFORE the magic, so decoders can always detect it.
    return b'\x58\x6B' + _get_xml_sig() + bytes(payload)

def _xml_strip_sig(payload):
    """Remove the 0x58 0x6B wrapper; raise if the seed signature mismatches."""
    if not payload or len(payload) < 6: return payload
    if payload[0] == 0x58 and payload[1] == 0x6B:
        sig = bytes(payload[2:6])
        if sig != _get_xml_sig():
            raise TransformError(
                "XML seed dicts changed — this file was encoded with a different "
                "PPMD code version and cannot be safely decoded (loud failure, "
                "no silent corruption)")
        return bytes(payload[6:])
    return payload

# ── ZIP/XML helpers ──────────────────────────────────────────────────────────
OLE_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
ZIP_MAGIC = b'PK\x03\x04'
_ZIP_CENTRAL_SIG   = b'PK\x01\x02'
_ZIP_EOCD_SIG      = b'PK\x05\x06'
_ZIP_DATA_DESC_SIG = b'PK\x07\x08'

_PREFIX_WIDTHS = [2, 3, 8, 16, 32, 64, 128, 256] + [1 << i for i in range(9, 25)]
ENABLE_ULTRA = os.environ.get("PPMD_ULTRA", "1") != "0"

_XML_OPEN_RE  = re.compile(rb'<([A-Za-z_][\w:.-]*)((?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|\'[^\']*\'))*)\s*(/?)>')
_XML_CLOSE_RE = re.compile(rb'</\s*([A-Za-z_][\w:.-]*)\s*>')
_XML_ATTR_RE  = re.compile(rb'([\w:.-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')')

def _xml_is_plausible(d):
    if not d: return False
    if d[:8] == OLE_MAGIC: return False
    return d[:64].lstrip().startswith(b'<')

def _xml_scan_tokens(d):
    pos = 0; n = len(d)
    while pos < n:
        lt = d.find(b'<', pos)
        if lt < 0:
            if pos < n: yield (0, d[pos:])
            return
        if lt > pos: yield (0, d[pos:lt])
        if d.startswith(b'<!--', lt):
            end = d.find(b'-->', lt+4); end = (end+3) if end >= 0 else n
            yield (3, d[lt:end]); pos = end; continue
        if d.startswith(b'<![CDATA[', lt):
            end = d.find(b']]>', lt+9); end = (end+3) if end >= 0 else n
            yield (3, d[lt:end]); pos = end; continue
        if d.startswith(b'<?', lt):
            end = d.find(b'?>', lt+2); end = (end+2) if end >= 0 else n
            yield (3, d[lt:end]); pos = end; continue
        if d.startswith(b'<!', lt):
            end = d.find(b'>', lt+2); end = (end+1) if end >= 0 else n
            yield (3, d[lt:end]); pos = end; continue
        m = _XML_OPEN_RE.match(d, lt)
        if m: yield (1, (m.group(1), m.group(2), m.group(3))); pos = m.end(); continue
        m = _XML_CLOSE_RE.match(d, lt)
        if m: yield (2, m.group(1)); pos = m.end(); continue
        yield (0, b'<'); pos = lt + 1

def _emit_varint(buf, n):
    if n < 0x80: buf.append(n); return
    while True:
        b = n & 0x7F; n >>= 7
        if n: buf.append(b | 0x80)
        else: buf.append(b); return

def _read_varint(buf, pos):
    if pos >= len(buf): raise TransformError("varint eof")
    b = buf[pos]
    if b < 0x80: return b, pos + 1
    n = b & 0x7F; sh = 7; pos += 1
    while True:
        if pos >= len(buf): raise TransformError("varint eof")
        b = buf[pos]; pos += 1
        n |= (b & 0x7F) << sh
        if not (b & 0x80): return n, pos
        sh += 7
        if sh > 63: raise TransformError("varint overflow")

def _word_encode_text(text, ref_idx):
    out = bytearray()
    last = 0
    for m in _TOK_RE.finditer(text):
        if m.start() > last:
            out.append(0); _emit_varint(out, m.start() - last)
            out += text[last:m.start()]
        tok_orig = m.group(0); tok_low = tok_orig.lower()
        i = ref_idx.get(tok_low)
        if i is not None and i < (1 << 30):
            if   tok_orig == tok_low:                code = (i << 2) | 0
            elif tok_orig == tok_low.capitalize():   code = (i << 2) | 1
            elif tok_orig == tok_low.upper():        code = (i << 2) | 2
            else:                                    code = None
            if code is not None:
                _emit_varint(out, code + 1)
                last = m.end()
                continue
        out.append(0); _emit_varint(out, len(tok_orig)); out += tok_orig
        last = m.end()
    if last < len(text):
        out.append(0); _emit_varint(out, len(text) - last); out += text[last:]
    return bytes(out)

def _word_decode_text(blob, rb, rcap, rup):
    out = bytearray(); p = 0; nb = len(blob)
    while p < nb:
        code, p = _read_varint(blob, p)
        if code == 0:
            ln, p = _read_varint(blob, p); out += blob[p:p+ln]; p += ln
        else:
            x = code - 1; i = x >> 2; c = x & 3
            if i >= len(rb): raise TransformError(f"words idx {i}>={len(rb)}")
            if   c == 0: out += rb[i]
            elif c == 1: out += rcap[i]
            elif c == 2: out += rup[i]
            else:        raise TransformError(f"words case {c}")
    return bytes(out)

def _rdb(bits, pos, n):
    v = 0
    for i in range(n):
        if pos + i >= len(bits): return 0
        v = (v << 1) | bits[pos + i]
    return v

def _emit_bits(bits, v, n):
    for i in range(n - 1, -1, -1): bits.append((v >> i) & 1)

def _emit_len_bits(bits, n):
    while True:
        b = n & 0x7F; n >>= 7
        if n: _emit_bits(bits, b | 0x80, 8)
        else: _emit_bits(bits, b, 8); return

def _read_len_bits(bits, pos):
    n = 0; shift = 0
    while True:
        b = _rdb(bits, pos, 8); pos += 8
        n |= (b & 0x7F) << shift
        if not (b & 0x80): return n, pos
        shift += 7

def _emit_varint_bits(bits, n):
    while True:
        b = n & 0x7F; n >>= 7
        if n: _emit_bits(bits, b | 0x80, 8)
        else: _emit_bits(bits, b, 8); return

def _read_varint_bits(bits, pos):
    n = 0; shift = 0
    while True:
        b = _rdb(bits, pos, 8); pos += 8
        n |= (b & 0x7F) << shift
        if not (b & 0x80): return n, pos
        shift += 7
        if shift > 63: raise TransformError("varint bits overflow")

def _emit_idx_bits(bits, lst, s):
    try:
        idx = lst.index(s)
        _emit_varint_bits(bits, idx << 1)
        return
    except ValueError:
        pass
    _emit_varint_bits(bits, (len(s) << 1) | 1)
    for c in s: _emit_bits(bits, c, 8)
    if len(lst) < (1 << 30): lst.append(s)

def _read_idx_bits(bits, pos, lst):
    v, pos = _read_varint_bits(bits, pos)
    if (v & 1) == 0:
        idx = v >> 1
        if idx >= len(lst): raise TransformError(f"xml bit idx {idx}>={len(lst)}")
        return lst[idx], pos
    ln = v >> 1
    s = bytearray()
    for _ in range(ln):
        s.append(_rdb(bits, pos, 8)); pos += 8
    result = bytes(s)
    if len(lst) < (1 << 30): lst.append(result)
    return result, pos

# ── XML encoders (produce raw payload; wrapper adds sig) ─────────────────────
def _idx_or_add(lst, s):
    try: return lst.index(s)
    except ValueError:
        lst.append(s); return len(lst) - 1

def _xml_encode_bits_inner(d):
    if not d: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    tags  = list(_DOCX_TAGS)
    attrs = list(_DOCX_ATTRS)
    vals  = list(_DOCX_VALS)
    bits = []
    for kind, payload in toks:
        if kind == 0:
            _emit_bits(bits, 0b000, 3)
            _emit_len_bits(bits, len(payload))
            for b in payload: _emit_bits(bits, b, 8)
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            _emit_bits(bits, 0b011 if selfclose else 0b001, 3)
            _emit_idx_bits(bits, tags, name)
            am_list = list(_XML_ATTR_RE.finditer(attrs_raw))
            _emit_len_bits(bits, len(am_list))
            for am in am_list:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                _emit_idx_bits(bits, attrs, aname)
                _emit_idx_bits(bits, vals,  aval)
        elif kind == 2:
            _emit_bits(bits, 0b010, 3)
            _emit_idx_bits(bits, tags, payload)
        else:
            _emit_bits(bits, 0b100, 3)
            _emit_len_bits(bits, len(payload))
            for b in payload: _emit_bits(bits, b, 8)
    nbits = len(bits)
    _emit_bits(bits, 0, (8 - nbits % 8) % 8)
    out = bytearray([0x58, 0x6A])
    out.extend(nbits.to_bytes(4, 'big'))
    for i in range(0, len(bits), 8):
        v = 0
        for j in range(8): v = (v << 1) | bits[i + j]
        out.append(v)
    return bytes(out)

def _xml_encode_bits(d):
    p = _xml_encode_bits_inner(d)
    return _xml_attach_sig(p) if p is not None else None

def _xml_encode_v2_inner(d):
    if not d: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    tag_names  = list(_DOCX_TAGS)
    attr_names = list(_DOCX_ATTRS)
    attr_vals  = list(_DOCX_VALS)
    text_chunks = []
    struct = bytearray()
    for kind, payload in toks:
        if kind == 0:
            struct.append(0); _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            struct.append(1 if not selfclose else 4)
            _emit_varint(struct, _idx_or_add(tag_names, name))
            attr_list = list(_XML_ATTR_RE.finditer(attrs_raw))
            _emit_varint(struct, len(attr_list))
            for am in attr_list:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                _emit_varint(struct, _idx_or_add(attr_names, aname))
                _emit_varint(struct, _idx_or_add(attr_vals, aval))
        elif kind == 2:
            struct.append(2); _emit_varint(struct, _idx_or_add(tag_names, payload))
        else:
            struct.append(3); _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
    out = bytearray(); out.append(0x58); out.append(0x59)
    for lst, seed in zip((tag_names, attr_names, attr_vals),
                         (_DOCX_TAGS, _DOCX_ATTRS, _DOCX_VALS)):
        new_items = lst[len(seed):]
        _emit_varint(out, len(new_items))
        for s in new_items: _emit_varint(out, len(s)); out += s
    _emit_varint(out, len(struct)); out += struct
    _emit_varint(out, len(text_chunks))
    for t in text_chunks: _emit_varint(out, len(t)); out += t
    return bytes(out)

def _xml_encode_v2(d):
    p = _xml_encode_v2_inner(d)
    return _xml_attach_sig(p) if p is not None else None

def _xml_encode_v2_words_inner(d, ref_idx):
    if not d or not ref_idx: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    tag_names  = list(_DOCX_TAGS)
    attr_names = list(_DOCX_ATTRS)
    attr_vals  = list(_DOCX_VALS)
    text_chunks = []
    struct = bytearray()
    for kind, payload in toks:
        if kind == 0:
            struct.append(0); _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            struct.append(1 if not selfclose else 4)
            _emit_varint(struct, _idx_or_add(tag_names, name))
            attr_list = list(_XML_ATTR_RE.finditer(attrs_raw))
            _emit_varint(struct, len(attr_list))
            for am in attr_list:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                _emit_varint(struct, _idx_or_add(attr_names, aname))
                _emit_varint(struct, _idx_or_add(attr_vals, aval))
        elif kind == 2:
            struct.append(2); _emit_varint(struct, _idx_or_add(tag_names, payload))
        else:
            struct.append(3); _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
    encoded_texts = [_word_encode_text(t, ref_idx) for t in text_chunks]
    out = bytearray([0x58, 0x5B])
    for lst, seed in zip((tag_names, attr_names, attr_vals),
                         (_DOCX_TAGS, _DOCX_ATTRS, _DOCX_VALS)):
        new_items = lst[len(seed):]
        _emit_varint(out, len(new_items))
        for s in new_items: _emit_varint(out, len(s)); out += s
    _emit_varint(out, len(struct)); out += struct
    _emit_varint(out, len(encoded_texts))
    for t in encoded_texts: _emit_varint(out, len(t)); out += t
    return bytes(out)

def _xml_encode_v2_words(d, ref_idx):
    p = _xml_encode_v2_words_inner(d, ref_idx)
    return _xml_attach_sig(p) if p is not None else None

def _xml_encode_v3_compound_inner(d, ref_idx):
    if not d or not ref_idx: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    tag_names  = list(_DOCX_TAGS)
    attr_names = list(_DOCX_ATTRS)
    attr_vals  = list(_DOCX_VALS)
    compounds  = list(_DOCX_COMPOUNDS_SEED)
    compound_idx = {c: i for i, c in enumerate(compounds)}
    def _add_compound(ti, attr_pairs):
        key = (ti, tuple(attr_pairs))
        i = compound_idx.get(key)
        if i is None:
            i = len(compounds); compounds.append(key); compound_idx[key] = i
        return i
    text_chunks = []
    struct = bytearray()
    for kind, payload in toks:
        if kind == 0:
            struct.append(0)
            _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            ti = _idx_or_add(tag_names, name)
            ams = list(_XML_ATTR_RE.finditer(attrs_raw))
            attr_pairs = []
            for am in ams:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                ai = _idx_or_add(attr_names, aname)
                vi = _idx_or_add(attr_vals,  aval)
                attr_pairs.append((ai, vi))
            if attr_pairs:
                ci = _add_compound(ti, attr_pairs)
                struct.append(2 if selfclose else 1)
                _emit_varint(struct, ci)
            else:
                struct.append(4 if selfclose else 5)
                _emit_varint(struct, ti)
        elif kind == 2:
            struct.append(3)
            _emit_varint(struct, _idx_or_add(tag_names, payload))
        else:
            struct.append(0)
            _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
    encoded_texts = [_word_encode_text(t, ref_idx) for t in text_chunks]
    out = bytearray([0x58, 0x5C])
    for lst, seed in zip((tag_names, attr_names, attr_vals),
                         (_DOCX_TAGS, _DOCX_ATTRS, _DOCX_VALS)):
        new_items = lst[len(seed):]
        _emit_varint(out, len(new_items))
        for s in new_items:
            _emit_varint(out, len(s)); out += s
    new_compounds = compounds[len(_DOCX_COMPOUNDS_SEED):]
    _emit_varint(out, len(new_compounds))
    for (ti, pairs) in new_compounds:
        _emit_varint(out, ti)
        _emit_varint(out, len(pairs))
        for ai, vi in pairs:
            _emit_varint(out, ai); _emit_varint(out, vi)
    _emit_varint(out, len(struct)); out += struct
    _emit_varint(out, len(encoded_texts))
    for t in encoded_texts:
        _emit_varint(out, len(t)); out += t
    return bytes(out)

def _xml_encode_v3_compound(d, ref_idx):
    p = _xml_encode_v3_compound_inner(d, ref_idx)
    return _xml_attach_sig(p) if p is not None else None

def _xml_encode_v4_localdict_inner(d):
    if not d: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    freq = Counter()
    for kind, payload in toks:
        if kind not in (0, 3): continue
        last = 0
        for m in _TOK_RE.finditer(payload):
            if m.start() > last: freq[payload[last:m.start()]] += 1
            freq[m.group(0).lower()] += 1
            last = m.end()
        if last < len(payload): freq[payload[last:]] += 1
    candidates = []
    for chunk, count in freq.items():
        cost = len(chunk) + 1
        escape_per = 1 + 1 + len(chunk)
        encoded_per = 2
        benefit = (escape_per - encoded_per) * count - cost
        if benefit > 0: candidates.append((benefit, chunk))
    candidates.sort(reverse=True)
    local_words = [c for _, c in candidates[:4096]]
    local_idx = {c: i for i, c in enumerate(local_words)}
    tag_names  = list(_DOCX_TAGS); attr_names = list(_DOCX_ATTRS); attr_vals = list(_DOCX_VALS)
    compounds  = list(_DOCX_COMPOUNDS_SEED); compound_idx = {c: i for i, c in enumerate(compounds)}
    def _add_compound(ti, attr_pairs):
        key = (ti, tuple(attr_pairs)); i = compound_idx.get(key)
        if i is None:
            i = len(compounds); compounds.append(key); compound_idx[key] = i
        return i
    def encode_text(text):
        out = bytearray(); last = 0
        def emit_chunk(chunk):
            i = local_idx.get(chunk)
            if i is not None:
                _emit_varint(out, ((i << 2) | 3) + 1)
            else:
                out.append(0); _emit_varint(out, len(chunk)); out.extend(chunk)
        for m in _TOK_RE.finditer(text):
            if m.start() > last: emit_chunk(text[last:m.start()])
            tok_orig = m.group(0); tok_low = tok_orig.lower()
            i = local_idx.get(tok_low); done = False
            if i is not None:
                if   tok_orig == tok_low:               case = 0
                elif tok_orig == tok_low.capitalize():  case = 1
                elif tok_orig == tok_low.upper():       case = 2
                else:                                   case = -1
                if case >= 0:
                    _emit_varint(out, ((i << 2) | case) + 1)
                    done = True
            if not done:
                out.append(0); _emit_varint(out, len(tok_orig)); out.extend(tok_orig)
            last = m.end()
        if last < len(text): emit_chunk(text[last:])
        return bytes(out)
    struct = bytearray(); text_chunks = []
    for kind, payload in toks:
        if kind in (0, 3):
            struct.append(0); _emit_varint(struct, len(text_chunks)); text_chunks.append(payload)
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            ti = _idx_or_add(tag_names, name)
            ams = list(_XML_ATTR_RE.finditer(attrs_raw)); attr_pairs = []
            for am in ams:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                ai = _idx_or_add(attr_names, aname); vi = _idx_or_add(attr_vals, aval)
                attr_pairs.append((ai, vi))
            if attr_pairs:
                ci = _add_compound(ti, attr_pairs); struct.append(2 if selfclose else 1)
                _emit_varint(struct, ci)
            else:
                struct.append(4 if selfclose else 5); _emit_varint(struct, ti)
        elif kind == 2:
            struct.append(3); _emit_varint(struct, _idx_or_add(tag_names, payload))
    encoded_texts = [encode_text(t) for t in text_chunks]
    out = bytearray([0x58, 0x5D])
    for lst, seed in zip((tag_names, attr_names, attr_vals),
                         (_DOCX_TAGS, _DOCX_ATTRS, _DOCX_VALS)):
        new_items = lst[len(seed):]
        _emit_varint(out, len(new_items))
        for s in new_items: _emit_varint(out, len(s)); out += s
    new_compounds = compounds[len(_DOCX_COMPOUNDS_SEED):]
    _emit_varint(out, len(new_compounds))
    for (ti, pairs) in new_compounds:
        _emit_varint(out, ti); _emit_varint(out, len(pairs))
        for ai, vi in pairs: _emit_varint(out, ai); _emit_varint(out, vi)
    _emit_varint(out, len(local_words))
    for w in local_words: _emit_varint(out, len(w)); out += w
    _emit_varint(out, len(struct)); out += struct
    _emit_varint(out, len(encoded_texts))
    for t in encoded_texts: _emit_varint(out, len(t)); out += t
    return bytes(out)

def _xml_encode_v4_localdict(d):
    p = _xml_encode_v4_localdict_inner(d)
    return _xml_attach_sig(p) if p is not None else None

def _xml_encode_v5_nested_inner(d, ref_idx):
    if not d or not ref_idx: return None
    toks = list(_xml_scan_tokens(d))
    if not toks: return None
    tag_names  = list(_DOCX_TAGS); attr_names = list(_DOCX_ATTRS); attr_vals = list(_DOCX_VALS)
    compounds  = list(_DOCX_COMPOUNDS_SEED); compound_idx = {c: i for i, c in enumerate(compounds)}
    def _add_compound(ti, attr_pairs):
        key = (ti, tuple(attr_pairs)); i = compound_idx.get(key)
        if i is None:
            i = len(compounds); compounds.append(key); compound_idx[key] = i
        return i
    text_chunks = []; struct_flat = bytearray(); stack = []; candidates = []
    for kind, payload in toks:
        if kind == 0:
            struct_flat.append(0); _emit_varint(struct_flat, len(text_chunks)); text_chunks.append(payload)
            for e in stack: e[2] = True
        elif kind == 1:
            name, attrs_raw, selfclose = payload
            ti = _idx_or_add(tag_names, name)
            ams = list(_XML_ATTR_RE.finditer(attrs_raw)); attr_pairs = []
            for am in ams:
                aname = am.group(1)
                aval  = am.group(2) if am.group(2) is not None else am.group(3)
                ai = _idx_or_add(attr_names, aname); vi = _idx_or_add(attr_vals, aval)
                attr_pairs.append((ai, vi))
            start = len(struct_flat)
            if attr_pairs:
                ci = _add_compound(ti, attr_pairs); struct_flat.append(2 if selfclose else 1)
                _emit_varint(struct_flat, ci)
            else:
                struct_flat.append(4 if selfclose else 5); _emit_varint(struct_flat, ti)
            if not selfclose: stack.append([ti, start, False])
        elif kind == 2:
            name = payload; ti = _idx_or_add(tag_names, name)
            struct_flat.append(3); _emit_varint(struct_flat, ti)
            if stack and stack[-1][0] == ti:
                _, start, has_text = stack.pop()
                if not has_text:
                    end = len(struct_flat); sig = bytes(struct_flat[start:end])
                    if len(sig) >= 3: candidates.append((start, end, sig))
        else:
            struct_flat.append(0); _emit_varint(struct_flat, len(text_chunks)); text_chunks.append(payload)
            for e in stack: e[2] = True
    sig_counts = Counter(c[2] for c in candidates)
    kept = []
    for sig, cnt in sig_counts.items():
        if cnt < 2: continue
        saving = cnt * (len(sig) - 2) - (len(sig) + 2)
        if saving > 0: kept.append((saving, sig))
    kept.sort(key=lambda x: -x[0])
    nested = [s for _, s in kept]; nested_idx = {s: i for i, s in enumerate(nested)}
    if not nested: return None
    span_cands = []
    for start, end, sig in candidates:
        ni = nested_idx.get(sig)
        if ni is not None: span_cands.append((end - start, start, end, ni))
    span_cands.sort(key=lambda x: -x[0])
    taken = []; final_map = {}
    for length, start, end, ni in span_cands:
        if any(start < te and end > ts for ts, te in taken): continue
        final_map[start] = (end, ni); taken.append((start, end))
    actual_cnt = Counter(ni for _, ni in final_map.values())
    kept_mask = [i for i, sig in enumerate(nested)
                 if actual_cnt.get(i, 0) * (len(sig) - 2) > (len(sig) + 2)]
    if not kept_mask: return None
    remap = {old: new for new, old in enumerate(kept_mask)}
    nested = [nested[i] for i in kept_mask]
    final_map = {start: (end, remap[ni]) for start, (end, ni) in final_map.items() if ni in remap}
    if not final_map: return None
    struct = bytearray(); flat = bytes(struct_flat); sp = 0
    for start in sorted(final_map.keys()):
        end, ni = final_map[start]; struct += flat[sp:start]; struct.append(6); _emit_varint(struct, ni); sp = end
    struct += flat[sp:]
    encoded_texts = [_word_encode_text(t, ref_idx) for t in text_chunks]
    out = bytearray([0x58, 0x5E])
    for lst, seed in zip((tag_names, attr_names, attr_vals),
                         (_DOCX_TAGS, _DOCX_ATTRS, _DOCX_VALS)):
        new_items = lst[len(seed):]
        _emit_varint(out, len(new_items))
        for s in new_items: _emit_varint(out, len(s)); out += s
    new_compounds = compounds[len(_DOCX_COMPOUNDS_SEED):]
    _emit_varint(out, len(new_compounds))
    for (ti, pairs) in new_compounds:
        _emit_varint(out, ti); _emit_varint(out, len(pairs))
        for ai, vi in pairs: _emit_varint(out, ai); _emit_varint(out, vi)
    _emit_varint(out, len(nested))
    for sig in nested: _emit_varint(out, len(sig)); out += sig
    _emit_varint(out, len(struct)); out += struct
    _emit_varint(out, len(encoded_texts))
    for t in encoded_texts: _emit_varint(out, len(t)); out += t
    return bytes(out)

def _xml_encode_v5_nested(d, ref_idx):
    p = _xml_encode_v5_nested_inner(d, ref_idx)
    return _xml_attach_sig(p) if p is not None else None

# ── XML decoders (inner assumes sig already stripped) ────────────────────────
def _xml_decode_bits_inner(payload):
    if len(payload) < 6 or payload[0] != 0x58 or payload[1] != 0x6A:
        raise TransformError("xml bits magic")
    nbits = int.from_bytes(payload[2:6], 'big')
    bits = []
    for b in payload[6:]:
        for i in range(7, -1, -1): bits.append((b >> i) & 1)
    bits = bits[:nbits]
    tags  = list(_DOCX_TAGS); attrs = list(_DOCX_ATTRS); vals = list(_DOCX_VALS)
    out = bytearray(); pos = 0
    while pos < nbits:
        op = 0
        for _ in range(3): op = (op << 1) | bits[pos]; pos += 1
        if op == 0b000:
            ln, pos = _read_len_bits(bits, pos)
            for _ in range(ln): out.append(_rdb(bits, pos, 8)); pos += 8
        elif op == 0b001:
            name, pos = _read_idx_bits(bits, pos, tags)
            n_attrs, pos = _read_len_bits(bits, pos); out += b'<' + name
            for _ in range(n_attrs):
                aname, pos = _read_idx_bits(bits, pos, attrs); aval, pos = _read_idx_bits(bits, pos, vals)
                out += b' ' + aname + b'="' + aval + b'"'
            out += b'>'
        elif op == 0b010:
            name, pos = _read_idx_bits(bits, pos, tags); out += b'</' + name + b'>'
        elif op == 0b011:
            name, pos = _read_idx_bits(bits, pos, tags)
            n_attrs, pos = _read_len_bits(bits, pos); out += b'<' + name
            for _ in range(n_attrs):
                aname, pos = _read_idx_bits(bits, pos, attrs); aval, pos = _read_idx_bits(bits, pos, vals)
                out += b' ' + aname + b'="' + aval + b'"'
            out += b'/>'
        elif op == 0b100:
            ln, pos = _read_len_bits(bits, pos)
            for _ in range(ln): out.append(_rdb(bits, pos, 8)); pos += 8
        else: raise TransformError(f"xml bits op {op:03b}")
    return bytes(out)

def _xml_decode_bits(payload):
    return _xml_decode_bits_inner(_xml_strip_sig(payload))

def _xml_decode_v2_words_impl(payload):
    if _GLOBAL_REF_BYTES is None: raise TransformError("words variant requires global ref dict")
    rb = _GLOBAL_REF_BYTES; rcap = _GLOBAL_REF_CAP; rup = _GLOBAL_REF_UP
    pos = 2
    dicts = [list(_DOCX_TAGS), list(_DOCX_ATTRS), list(_DOCX_VALS)]
    for idx in range(3):
        cnt, pos = _read_varint(payload, pos)
        for _ in range(cnt):
            ln, pos = _read_varint(payload, pos)
            dicts[idx].append(payload[pos:pos+ln]); pos += ln
    tag_names, attr_names, attr_vals = dicts
    struct_len, pos = _read_varint(payload, pos)
    struct = payload[pos:pos+struct_len]; pos += struct_len
    n_text, pos = _read_varint(payload, pos)
    encoded_texts = []
    for _ in range(n_text):
        ln, pos = _read_varint(payload, pos); encoded_texts.append(payload[pos:pos+ln]); pos += ln
    texts = [_word_decode_text(et, rb, rcap, rup) for et in encoded_texts]
    out = bytearray(); sp = 0
    while sp < len(struct):
        op = struct[sp]; sp += 1
        if op == 0:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        elif op in (1, 4):
            ti, sp = _read_varint(struct, sp); n_attrs, sp = _read_varint(struct, sp)
            out += b'<' + tag_names[ti]
            for _ in range(n_attrs):
                ai, sp = _read_varint(struct, sp); vi, sp = _read_varint(struct, sp)
                out += b' ' + attr_names[ai] + b'="' + attr_vals[vi] + b'"'
            out += b'/>' if op == 4 else b'>'
        elif op == 2:
            ti, sp = _read_varint(struct, sp); out += b'</' + tag_names[ti] + b'>'
        elif op == 3:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        else: raise TransformError(f"xml v2w op {op}")
    return bytes(out)

def _xml_decode_v3_compound(payload):
    if _GLOBAL_REF_BYTES is None: raise TransformError("compound variant requires global ref dict")
    rb = _GLOBAL_REF_BYTES; rcap = _GLOBAL_REF_CAP; rup = _GLOBAL_REF_UP
    if len(payload) < 2 or payload[0] != 0x58 or payload[1] != 0x5C: raise TransformError("compound magic")
    pos = 2
    dicts = [list(_DOCX_TAGS), list(_DOCX_ATTRS), list(_DOCX_VALS)]
    for idx in range(3):
        cnt, pos = _read_varint(payload, pos)
        for _ in range(cnt):
            ln, pos = _read_varint(payload, pos); dicts[idx].append(payload[pos:pos+ln]); pos += ln
    tag_names, attr_names, attr_vals = dicts
    compounds = list(_DOCX_COMPOUNDS_SEED)
    n_new, pos = _read_varint(payload, pos)
    for _ in range(n_new):
        ti, pos = _read_varint(payload, pos); n_att, pos = _read_varint(payload, pos)
        pairs = []
        for _ in range(n_att):
            ai, pos = _read_varint(payload, pos); vi, pos = _read_varint(payload, pos)
            pairs.append((ai, vi))
        compounds.append((ti, pairs))
    struct_len, pos = _read_varint(payload, pos)
    struct = payload[pos:pos+struct_len]; pos += struct_len
    n_text, pos = _read_varint(payload, pos)
    encoded_texts = []
    for _ in range(n_text):
        ln, pos = _read_varint(payload, pos); encoded_texts.append(payload[pos:pos+ln]); pos += ln
    texts = [_word_decode_text(et, rb, rcap, rup) for et in encoded_texts]
    out = bytearray(); sp = 0
    while sp < len(struct):
        op = struct[sp]; sp += 1
        if op == 0:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        elif op in (1, 2):
            ci, sp = _read_varint(struct, sp); ti, pairs = compounds[ci]
            out += b'<' + tag_names[ti]
            for ai, vi in pairs: out += b' ' + attr_names[ai] + b'="' + attr_vals[vi] + b'"'
            out += b'/>' if op == 2 else b'>'
        elif op == 3:
            ti, sp = _read_varint(struct, sp); out += b'</' + tag_names[ti] + b'>'
        elif op in (4, 5):
            ti, sp = _read_varint(struct, sp); out += b'<' + tag_names[ti] + (b'/>' if op == 4 else b'>')
        else: raise TransformError(f"compound op {op}")
    return bytes(out)

def _xml_decode_v4_localdict(payload):
    if len(payload) < 2 or payload[0] != 0x58 or payload[1] != 0x5D: raise TransformError("localdict magic")
    pos = 2
    dicts = [list(_DOCX_TAGS), list(_DOCX_ATTRS), list(_DOCX_VALS)]
    for idx in range(3):
        cnt, pos = _read_varint(payload, pos)
        for _ in range(cnt):
            ln, pos = _read_varint(payload, pos); dicts[idx].append(payload[pos:pos+ln]); pos += ln
    tag_names, attr_names, attr_vals = dicts
    compounds = list(_DOCX_COMPOUNDS_SEED)
    n_new, pos = _read_varint(payload, pos)
    for _ in range(n_new):
        ti, pos = _read_varint(payload, pos); n_att, pos = _read_varint(payload, pos)
        pairs = []
        for _ in range(n_att):
            ai, pos = _read_varint(payload, pos); vi, pos = _read_varint(payload, pos)
            pairs.append((ai, vi))
        compounds.append((ti, pairs))
    n_words, pos = _read_varint(payload, pos)
    local_words = []
    for _ in range(n_words):
        ln, pos = _read_varint(payload, pos); local_words.append(payload[pos:pos+ln]); pos += ln
    struct_len, pos = _read_varint(payload, pos)
    struct = payload[pos:pos+struct_len]; pos += struct_len
    n_text, pos = _read_varint(payload, pos)
    encoded_texts = []
    for _ in range(n_text):
        ln, pos = _read_varint(payload, pos); encoded_texts.append(payload[pos:pos+ln]); pos += ln
    def decode_text(blob):
        out = bytearray(); p = 0; nb = len(blob)
        while p < nb:
            code, p = _read_varint(blob, p)
            if code == 0:
                ln, p = _read_varint(blob, p); out += blob[p:p+ln]; p += ln
            else:
                x = code - 1; i = x >> 2; c = x & 3
                if i >= len(local_words): raise TransformError(f"localdict idx {i}>={len(local_words)}")
                w = local_words[i]
                if   c == 0: out += w
                elif c == 1: out += w.capitalize()
                elif c == 2: out += w.upper()
                elif c == 3: out += w
                else: raise TransformError(f"localdict case {c}")
        return bytes(out)
    texts = [decode_text(et) for et in encoded_texts]
    out = bytearray(); sp = 0
    while sp < len(struct):
        op = struct[sp]; sp += 1
        if op == 0:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        elif op in (1, 2):
            ci, sp = _read_varint(struct, sp); ti, pairs = compounds[ci]
            out += b'<' + tag_names[ti]
            for ai, vi in pairs: out += b' ' + attr_names[ai] + b'="' + attr_vals[vi] + b'"'
            out += b'/>' if op == 2 else b'>'
        elif op == 3:
            ti, sp = _read_varint(struct, sp); out += b'</' + tag_names[ti] + b'>'
        elif op in (4, 5):
            ti, sp = _read_varint(struct, sp); out += b'<' + tag_names[ti] + (b'/>' if op == 4 else b'>')
        else: raise TransformError(f"localdict op {op}")
    return bytes(out)

def _decode_nested_ops(out, struct, compounds, tag_names, attr_names, attr_vals, texts, nested, depth):
    if depth > 16: raise TransformError("nested depth overflow")
    sp = 0
    while sp < len(struct):
        op = struct[sp]; sp += 1
        if op == 0:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        elif op in (1, 2):
            ci, sp = _read_varint(struct, sp); ti, pairs = compounds[ci]
            out += b'<' + tag_names[ti]
            for ai, vi in pairs: out += b' ' + attr_names[ai] + b'="' + attr_vals[vi] + b'"'
            out += b'/>' if op == 2 else b'>'
        elif op == 3:
            ti, sp = _read_varint(struct, sp); out += b'</' + tag_names[ti] + b'>'
        elif op in (4, 5):
            ti, sp = _read_varint(struct, sp); out += b'<' + tag_names[ti] + (b'/>' if op == 4 else b'>')
        elif op == 6:
            ni, sp = _read_varint(struct, sp)
            if ni >= len(nested): raise TransformError(f"nested idx {ni}>={len(nested)}")
            _decode_nested_ops(out, nested[ni], compounds, tag_names, attr_names, attr_vals, texts, nested, depth + 1)
        else: raise TransformError(f"nested op {op}")

def _xml_decode_v5_nested(payload):
    if _GLOBAL_REF_BYTES is None: raise TransformError("nested variant requires global ref dict")
    rb = _GLOBAL_REF_BYTES; rcap = _GLOBAL_REF_CAP; rup = _GLOBAL_REF_UP
    if len(payload) < 2 or payload[0] != 0x58 or payload[1] != 0x5E: raise TransformError("nested magic")
    pos = 2
    dicts = [list(_DOCX_TAGS), list(_DOCX_ATTRS), list(_DOCX_VALS)]
    for idx in range(3):
        cnt, pos = _read_varint(payload, pos)
        for _ in range(cnt):
            ln, pos = _read_varint(payload, pos); dicts[idx].append(payload[pos:pos+ln]); pos += ln
    tag_names, attr_names, attr_vals = dicts
    compounds = list(_DOCX_COMPOUNDS_SEED)
    n_new, pos = _read_varint(payload, pos)
    for _ in range(n_new):
        ti, pos = _read_varint(payload, pos); n_att, pos = _read_varint(payload, pos)
        pairs = []
        for _ in range(n_att):
            ai, pos = _read_varint(payload, pos); vi, pos = _read_varint(payload, pos)
            pairs.append((ai, vi))
        compounds.append((ti, pairs))
    n_nested, pos = _read_varint(payload, pos)
    nested = []
    for _ in range(n_nested):
        ln, pos = _read_varint(payload, pos); nested.append(payload[pos:pos+ln]); pos += ln
    struct_len, pos = _read_varint(payload, pos)
    struct = payload[pos:pos+struct_len]; pos += struct_len
    n_text, pos = _read_varint(payload, pos)
    encoded_texts = []
    for _ in range(n_text):
        ln, pos = _read_varint(payload, pos); encoded_texts.append(payload[pos:pos+ln]); pos += ln
    texts = [_word_decode_text(et, rb, rcap, rup) for et in encoded_texts]
    out = bytearray()
    _decode_nested_ops(out, struct, compounds, tag_names, attr_names, attr_vals, texts, nested, 0)
    return bytes(out)

def _xml_decode_v2_inner(payload):
    if len(payload) < 2 or payload[0] != 0x58: raise TransformError("xml magic")
    if payload[1] == 0x6A: return _xml_decode_bits_inner(payload)
    if payload[1] == 0x5B: return _xml_decode_v2_words_impl(payload)
    if payload[1] == 0x5C: return _xml_decode_v3_compound(payload)
    if payload[1] == 0x5D: return _xml_decode_v4_localdict(payload)
    if payload[1] == 0x5E: return _xml_decode_v5_nested(payload)
    if payload[1] == 0x58: seeds = ([], [], [])
    elif payload[1] == 0x59: seeds = (list(_DOCX_TAGS), list(_DOCX_ATTRS), list(_DOCX_VALS))
    else: raise TransformError("xml magic")
    pos = 2
    dicts = [list(s) for s in seeds]
    for idx in range(3):
        cnt, pos = _read_varint(payload, pos)
        for _ in range(cnt):
            ln, pos = _read_varint(payload, pos); dicts[idx].append(payload[pos:pos+ln]); pos += ln
    tag_names, attr_names, attr_vals = dicts
    struct_len, pos = _read_varint(payload, pos)
    struct = payload[pos:pos+struct_len]; pos += struct_len
    n_text, pos = _read_varint(payload, pos); texts = []
    for _ in range(n_text):
        ln, pos = _read_varint(payload, pos); texts.append(payload[pos:pos+ln]); pos += ln
    out = bytearray(); sp = 0
    while sp < len(struct):
        op = struct[sp]; sp += 1
        if op == 0:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        elif op in (1, 4):
            ti, sp = _read_varint(struct, sp); n_attrs, sp = _read_varint(struct, sp)
            out += b'<' + tag_names[ti]
            for _ in range(n_attrs):
                ai, sp = _read_varint(struct, sp); vi, sp = _read_varint(struct, sp)
                out += b' ' + attr_names[ai] + b'="' + attr_vals[vi] + b'"'
            out += b'/>' if op == 4 else b'>'
        elif op == 2:
            ti, sp = _read_varint(struct, sp); out += b'</' + tag_names[ti] + b'>'
        elif op == 3:
            idx, sp = _read_varint(struct, sp); out += texts[idx]
        else: raise TransformError(f"xml v3 op {op}")
    return bytes(out)

def _xml_decode_v2(payload):
    if not payload or len(payload) < 2 or payload[0] != 0x58:
        raise TransformError("xml magic")
    # Every payload produced by this build is wrapped: 0x58 0x6B sig payload.
    # Anything else is a legacy build (different codec) or corruption — refuse
    # loudly rather than risk a silent misparse.
    if payload[1] != 0x6B:
        raise TransformError(
            "unsigned XML payload (legacy build or corrupt) — re-encode with "
            "this build; refusing to decode ambiguously")
    return _xml_decode_v2_inner(_xml_strip_sig(payload))

def _best_xml_encode(d, ref_idx=None):
    best = None
    for enc_fn, dec_fn in ((_xml_encode_v2,   _xml_decode_v2),
                           (_xml_encode_bits, _xml_decode_bits)):
        try:
            p = enc_fn(d)
            if p is None: continue
            if dec_fn(p) != d: continue
            if best is None or len(p) < len(best): best = p
        except Exception: continue
    try:
        p = _xml_encode_v4_localdict(d)
        if p is not None and _xml_decode_v2(p) == d:
            if best is None or len(p) < len(best): best = p
    except Exception: pass
    if ref_idx:
        for enc_fn in (_xml_encode_v2_words, _xml_encode_v3_compound, _xml_encode_v5_nested):
            try:
                p = enc_fn(d, ref_idx)
                if p is not None and _xml_decode_v2(p) == d:
                    if best is None or len(p) < len(best): best = p
            except Exception: pass
    return best

# ── common helpers ───────────────────────────────────────────────────────────
PRIMES = [p for p in range(2, 256) if all(p % d != 0 for d in range(2, int(p**0.5) + 1))]
PI_DIGITS = [79, 17, 111]

def nearest_prime(n):
    n &= 0xFF
    if n < 2: return 2
    o = 0
    while o <= 256:
        c1, c2 = n - o, n + o
        if c1 >= 2:
            if all(c1 % d != 0 for d in range(2, int(c1 ** 0.5) + 1)): return c1 & 0xFF
        if c2 >= 2 and c2 <= 255:
            if all(c2 % d != 0 for d in range(2, int(c2 ** 0.5) + 1)): return c2 & 0xFF
        o += 1
    return n & 0xFF

_CD_CODE = [(2,0b10),(2,0b11),(3,0b010),(3,0b011),(4,0b0010),(4,0b0011),(5,0b00010),(5,0b00011),(6,0b000010),(6,0b000011),(7,0b0000010),(7,0b0000011),(8,0b00000010),(8,0b00000011),(9,0b000000010),(9,0b000000011)]
_CD_DEC = {v: k for k, v in enumerate(_CD_CODE)}
ALPH_6 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 \n"
CH2_6 = {ch: i for i, ch in enumerate(ALPH_6)}
_6TOCH = {i: ch for ch, i in CH2_6.items()}
PAQ = [[1,2,0,0],[3,5,0,1],[4,6,2,0],[7,10,0,2],[8,12,3,0],[9,13,1,1],[11,14,0,3],[15,19,4,0],[16,23,2,1],[17,24,2,1],[18,25,2,1],[20,27,1,2],[21,28,1,2],[22,29,1,2],[26,30,0,4],[31,33,5,0],[32,34,3,1],[35,37,1,3],[36,38,1,3],[39,42,0,5],[40,43,4,1],[41,44,2,2],[45,48,1,4],[46,49,1,4],[47,50,1,4],[51,52,0,6],[53,55,6,0],[54,56,4,1],[57,59,2,3],[58,60,2,3],[61,63,0,7],[62,64,5,1],[65,66,3,2],[67,69,1,5],[68,70,1,5],[71,73,0,8],[72,74,6,1],[75,76,4,2],[77,78,2,4],[79,80,2,4],[81,82,0,9],[83,84,7,1],[85,86,5,2],[87,88,3,3],[89,90,1,6],[91,92,0,10],[93,94,8,1],[95,96,6,2],[97,98,4,3],[99,100,2,5],[101,102,0,11],[103,104,9,1],[105,106,7,2],[107,108,5,3],[109,110,3,4],[111,112,1,7],[113,114,0,12],[115,116,10,1],[117,118,8,2],[119,120,6,3],[121,122,4,4],[123,124,2,6],[125,126,0,13],[127,128,11,1],[129,130,9,2],[131,132,7,3],[133,134,5,4],[135,136,3,5],[137,138,1,8],[139,140,0,14],[141,142,12,1],[143,144,10,2],[145,146,8,3],[147,148,6,4],[149,150,4,5],[151,152,2,7],[153,154,0,15],[155,156,13,1],[157,158,11,2],[159,160,9,3],[161,162,7,4],[163,164,5,5],[165,166,3,6],[167,168,1,9],[169,170,0,16],[171,172,14,1],[173,174,12,2],[175,176,10,3],[177,178,8,4],[179,180,6,5],[181,182,4,6],[183,184,2,8],[185,186,0,17],[187,188,15,1],[189,190,13,2],[191,192,11,3],[193,194,9,4],[195,196,7,5],[197,198,5,6],[199,200,3,7],[201,202,1,10],[203,204,0,18],[205,206,16,1],[207,208,14,2],[209,210,12,3],[211,212,10,4],[213,214,8,5],[215,216,6,6],[217,218,4,7],[219,220,2,9],[221,222,0,19],[223,224,17,1],[225,226,15,2],[227,228,13,3],[229,230,11,4],[231,232,9,5],[233,234,7,6],[235,236,5,7],[237,238,3,8],[239,240,1,11],[241,242,0,20],[243,244,18,1],[245,246,16,2],[247,248,14,3],[249,250,12,4],[251,252,10,5],[253,254,8,6],[255,255,6,7]]

class TransformError(Exception): pass
class DecompressionError(Exception): pass

def mod_inv(a, m):
    if a == 0: return None
    m0 = m; y = 0; x = 1
    if m == 1: return 0
    while a > 1:
        q = a // m; t = m; m = a % m; a = t
        t = y; y = x - q * y; x = t
    if x < 0: x += m0
    return x

def _encode_header(kind, ident):
    if kind == "a":
        if not (1 <= ident <= 256): raise TransformError(f"single ID out of range: {ident}")
        v = ident - 1
    else:
        if not (1 <= ident <= MAX_PAIRS): raise TransformError(f"pair index out of range: {ident}")
        v = 0x100 + (ident - 1)
    return bytes([(v >> 8) & 0xFF, v & 0xFF])

def _decode_header(hdr):
    if len(hdr) < 2: raise TransformError("short header")
    v = (hdr[0] << 8) | hdr[1]
    if v < 0x100: return "a", v + 1
    return "b", v - 0xFF

_EXT_RE = re.compile(r'\.a([0-9a-fA-F]{4})(?![0-9a-fA-F])')

def _ext_for(kind, ident):
    hdr = _encode_header(kind, ident)
    return f".a{hdr[0]:02x}{hdr[1]:02x}"

def _parse_ext(fname):
    m = _EXT_RE.search(fname)
    if not m: return None
    hexs = m.group(1)
    v = int(hexs, 16)
    if v < 0x100: return "a", v + 1
    return "b", v - 0xFF

def _parse_zip_entries(d):
    if len(d) < 22 or d[:4] != ZIP_MAGIC: raise TransformError("not a zip")
    eocd_pos = d.rfind(_ZIP_EOCD_SIG)
    if eocd_pos < 0: raise TransformError("no EOCD")
    if eocd_pos + 22 > len(d): raise TransformError("EOCD truncated")
    eocd_bytes = d[eocd_pos:]
    comment_len = struct.unpack('<H', eocd_bytes[20:22])[0]
    if eocd_pos + 22 + comment_len != len(d): raise TransformError("trailing data")
    n_entries = struct.unpack('<H', eocd_bytes[10:12])[0]
    cd_offset = struct.unpack('<I', eocd_bytes[16:20])[0]
    cd_size   = struct.unpack('<I', eocd_bytes[12:16])[0]
    if cd_offset + cd_size > eocd_pos: raise TransformError("CD overflow")
    central_dir_bytes = d[cd_offset:cd_offset + cd_size]
    infos = []; pos = 0
    for _ in range(n_entries):
        if pos + 46 > len(central_dir_bytes): raise TransformError("CD trunc")
        if central_dir_bytes[pos:pos+4] != _ZIP_CENTRAL_SIG: raise TransformError("CD sig")
        fname_len = struct.unpack('<H', central_dir_bytes[pos+28:pos+30])[0]
        extra_len = struct.unpack('<H', central_dir_bytes[pos+30:pos+32])[0]
        comment_len_e = struct.unpack('<H', central_dir_bytes[pos+32:pos+34])[0]
        method = struct.unpack('<H', central_dir_bytes[pos+10:pos+12])[0]
        flags  = struct.unpack('<H', central_dir_bytes[pos+8:pos+10])[0]
        comp_size = struct.unpack('<I', central_dir_bytes[pos+20:pos+24])[0]
        local_off = struct.unpack('<I', central_dir_bytes[pos+42:pos+46])[0]
        entry_end = pos + 46 + fname_len + extra_len + comment_len_e
        if entry_end > len(central_dir_bytes): raise TransformError("CD ent overflow")
        infos.append({'method': method, 'flags': flags, 'comp_size': comp_size, 'local_offset': local_off})
        pos = entry_end
    if pos != len(central_dir_bytes): raise TransformError(f"CD extra {len(central_dir_bytes)-pos}")
    entries = []
    for info in infos:
        lp = info['local_offset']
        if lp + 30 > len(d) or d[lp:lp+4] != ZIP_MAGIC: raise TransformError(f"local sig {lp}")
        l_fname_len = struct.unpack('<H', d[lp+26:lp+28])[0]
        l_extra_len = struct.unpack('<H', d[lp+28:lp+30])[0]
        l_header_end = lp + 30 + l_fname_len + l_extra_len
        local_header = d[lp:l_header_end]
        data_end = l_header_end + info['comp_size']
        if data_end > eocd_pos: raise TransformError(f"data overflow {data_end}>{eocd_pos}")
        compressed = d[l_header_end:data_end]
        dd = b''
        if info['flags'] & 0x08:
            if d[data_end:data_end+4] == _ZIP_DATA_DESC_SIG: dd_end = data_end + 4 + 12
            else: dd_end = data_end + 12
            if dd_end > eocd_pos: raise TransformError("DD overflow")
            dd = d[data_end:dd_end]
        entries.append({'local_header': local_header, 'compressed': compressed,
                        'data_descriptor': dd, 'method': info['method'],
                        'flags': info['flags'], 'comp_size': info['comp_size']})
    recon = bytearray()
    for e in entries: recon += e['local_header'] + e['compressed'] + e['data_descriptor']
    recon += central_dir_bytes + eocd_bytes
    if bytes(recon) != d: raise TransformError(f"reconstruct mismatch {len(recon)} vs {len(d)}")
    return entries, central_dir_bytes, eocd_bytes

def _find_deflate_params(raw, target):
    combos = [(6, zlib.Z_DEFAULT_STRATEGY), (9, zlib.Z_DEFAULT_STRATEGY)]
    for lvl in [1, 8, 7, 5, 4, 3, 2, 0]:
        for strat in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED, zlib.Z_RLE, zlib.Z_HUFFMAN_ONLY, zlib.Z_FIXED):
            combos.append((lvl, strat))
    for level, strat in combos:
        try:
            co = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strat)
            if (co.compress(raw) + co.flush()) == target: return (level, strat)
        except Exception: pass
    return None

# ─────────────────────────────────────────────────────────────────────────────
# Compressor
# ─────────────────────────────────────────────────────────────────────────────
class Compressor:
    TIMEOUT = 300; VS = False; USE_MP = True
    TOP_K = 100; FAST = True; BLOCK = 4096
    MAX_TRANSFORM = 256; PROGRESS_EVERY = 500; STRIDE = 3
    MAX_EAGER_ID = 256
    HUFF_MAX_LEN = 64
    _A80_BLK    = 1024
    _A80_MASK   = (1 << 8192) - 1
    _A80_PERIOD = 3 * 1024

    def __init__(self, try_dl=True, pairs=MAX_PAIRS, qubits=16):
        self.PAIRS = min(pairs, MAX_PAIRS)
        self.QUBITS = qubits
        self._cback_cache = {}
        self._CBACK_CACHE_MAX = 65536
        self._fwd_cache = {}
        self._pool_cback = None; self._pool_pid = None
        self._a35_cache = {}
        print("\nBuilding dictionary...")
        self.dict_words = build_dict(try_dl)
        self.PI = PI_DIGITS.copy()
        self.seeds = self._seeds(); self.fib = self._fib(100)
        self.PI_S = "3.14159265358979323846264338327950288419716939937510"
        self.rep = 100
        self.mst = [[(v-400) & 0xFF for v in r] for r in PAQ]
        self.mask46 = [(b-10) & 0xFF for b in [1,2,4,8,16,32,64,128,3,6,10]] * 10
        self.pattern47 = bytes(row[0] & 0xFF for row in self.mst)
        self._xor_tables = {}
        self._t04_tab = None; self._t06_tab = None; self._t06_inv = None
        self._t11_cache = {}; self._t12_cache = {}; self._t26_cache = {}
        self._c18_cache = {}; self._c19_cache = {}; self._c20_cache = {}
        self._cdd_cache = {}; self._rot_tabs = {}; self._add_tabs = {}; self._sub_tabs = {}
        self._m1_tab = bytes((b - 1) & 0xFF for b in range(256))
        self._p1_tab = bytes((b + 1) & 0xFF for b in range(256))
        self._np_tab = [nearest_prime(n) & 0xFF for n in range(600)]
        self._spread_0101 = int.from_bytes(b'\x01' * 1024, 'little')
        gr8 = (0x9E3779B97F4A7C15).to_bytes(8, 'little')
        self._spread_golden = int.from_bytes(gr8 * 128, 'little')
        self._a82_ks_cache = None
        self._q64_cache = None
        self._fp4400_cache = None
        self._bitrev8_tab = bytes(self._rev8(b) for b in range(256))
        self._nib_swap_tab = bytes(((b << 4) | (b >> 4)) & 0xFF for b in range(256))
        self._rot8_tabs = [bytes(((b << k) | (b >> (8-k))) & 0xFF if k else b for b in range(256)) for k in range(8)]
        self._irot8_tabs = [bytes(((b >> k) | (b << (8-k))) & 0xFF if k else b for b in range(256)) for k in range(8)]
        self._periodic_cache = {}
        t0 = time.time()
        self._qperm = quantum_pair_permutation(self.PAIRS, self.QUBITS)
        print(f"  quantum permutation ready ({time.time()-t0:.3f}s)")
        self._build_ref_dict()
        _set_global_ref(self.ref_bytes, self.ref_bytes_cap, self.ref_bytes_up)
        self._maps(); self._pairs()
        self._pair_index = {p: i + 1 for i, p in enumerate(self.pairs)}
        global A256_VERIFY_FAST
        A256_VERIFY_FAST = True
        try:
            self._verify_all_transforms()
        finally:
            A256_VERIFY_FAST = False

    @staticmethod
    def _rev8(b):
        r = 0
        for _ in range(8):
            r = (r << 1) | (b & 1); b >>= 1
        return r

    def _is_huge_a256(self):
        return A256_LIMIT == 0 and A256_MODE in ("exhaustive", "repeat32")

    def _verify_all_transforms(self):
        """Verify each transform on 27 EDGE-CASE inputs (auto-disable broken ones)."""
        tests = [b"", b"\x00", b"\xff",
                 b"\x00"*2, b"\x00"*3, b"\x00"*7, b"\x00"*8,
                 b"\x00"*15, b"\x00"*16, b"\x00"*17,
                 b"\x00"*255, b"\x00"*256, b"\x00"*257,
                 b"\xff"*100,
                 bytes(range(256)),
                 b"the quick brown fox jumps over the lazy dog " * 3,
                 os.urandom(1), os.urandom(2), os.urandom(3),
                 os.urandom(7), os.urandom(8), os.urandom(15),
                 os.urandom(16), os.urandom(17),
                 os.urandom(255), os.urandom(256), os.urandom(1025)]
        bad = []
        for t in range(1, 257):
            if t == 256 and self._is_huge_a256():
                try:
                    saved_lim = A256_LIMIT
                    globals()['A256_LIMIT'] = 16
                    for test in tests[:8]:
                        tr = self.fwd[t](test); back = self.rev[t](tr)
                        if back != test: bad.append((t, len(test), "mismatch")); break
                    globals()['A256_LIMIT'] = saved_lim
                except Exception as e:
                    bad.append((t, 0, repr(e)))
                continue
            for test in tests:
                try:
                    tr = self.fwd[t](test)
                    if self.rev[t](tr) != test:
                        bad.append((t, len(test), "mismatch")); break
                except Exception as e:
                    bad.append((t, len(test), repr(e))); break
        if bad:
            broken_ids = sorted({t for t, _, _ in bad})
            print(f"  [FAIL-FAST] {len(broken_ids)} transforms failed verify on edge cases:")
            for t, L, why in bad[:12]:
                print(f"    a{t}: len={L} {why}")
            if len(bad) > 12: print(f"    ... ({len(bad)-12} more)")
            print(f"  [FIX] replacing {len(broken_ids)} broken IDs with identity")
            for t in broken_ids:
                self.fwd[t] = (lambda d: d)
                self.rev[t] = (lambda d: d)
        else:
            print(f"  all 256 transforms verified on {len(tests)} edge cases ✓")

    def _xor_table(self, k):
        t = self._xor_tables.get(k)
        if t is None: t = bytes(b ^ k for b in range(256)); self._xor_tables[k] = t
        return t
    def _rot_tab(self, k):
        k &= 7; t = self._rot_tabs.get(k)
        if t is None: t = bytes(((b << k) | (b >> (8 - k))) & 0xFF for b in range(256)); self._rot_tabs[k] = t
        return t
    def _irot_tab(self, k):
        k &= 7; key = ('i', k); t = self._rot_tabs.get(key)
        if t is None: t = bytes(((b >> k) | (b << (8 - k))) & 0xFF for b in range(256)); self._rot_tabs[key] = t
        return t
    def _add_tab(self, k):
        k &= 0xFF; t = self._add_tabs.get(k)
        if t is None: t = bytes((b + k) & 0xFF for b in range(256)); self._add_tabs[k] = t
        return t
    def _sub_tab(self, k):
        k &= 0xFF; t = self._sub_tabs.get(k)
        if t is None: t = bytes((b - k) & 0xFF for b in range(256)); self._sub_tabs[k] = t
        return t
    def _xor_pattern(self, d, pattern):
        L = len(d); pl = len(pattern)
        mask = (pattern * ((L // pl) + 1))[:L]
        return (int.from_bytes(d, 'big') ^ int.from_bytes(mask, 'big')).to_bytes(L, 'big')
    def _np(self, n):
        return (self._np_tab[n] if n < 600 else nearest_prime(n)) & 0xFF

    @staticmethod
    def _blk_check(b):
        h = 0x811c9dc5
        for byte in b: h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
        return (h ^ (h >> 16)) & 0xFFFF

    def _sbox_perm(self, key_bytes):
        cache_key = bytes(key_bytes)
        hit = self._a35_cache.get(cache_key)
        if hit is not None: return hit
        rng = random.Random(int.from_bytes(hashlib.sha256(cache_key).digest(), 'big'))
        perm = list(range(256)); rng.shuffle(perm); fwd = bytes(perm)
        inv = bytearray(256)
        for i, v in enumerate(perm): inv[v] = i
        self._a35_cache[cache_key] = (fwd, bytes(inv))
        return self._a35_cache[cache_key]

    def _build_ref_dict(self):
        seen = set(); ordered = []
        for m in _TOK_RE.finditer(REF_BYTES):
            w = m.group(1).decode('ascii').lower()
            if w not in seen: seen.add(w); ordered.append(w)
        rest = sorted((w for w in self.dict_words if w not in seen), key=lambda w: (len(w), w))
        self.ref_words = ordered + rest
        self.ref_idx = {w: i for i, w in enumerate(self.ref_words)}
        self.ref_bytes = [w.encode('ascii') for w in self.ref_words]
        self.ref_bytes_cap = [b.capitalize() for b in self.ref_bytes]
        self.ref_bytes_up = [b.upper() for b in self.ref_bytes]
        if HAS_ZSTD:
            try:
                self._zstd_dict = zstd.ZstdCompressionDict(REF_BYTES, dict_type=zstd.DICT_TYPE_RAWCONTENT)
                self._zc_dict = zstd.ZstdCompressor(level=22, dict_data=self._zstd_dict)
                self._zd_dict = zstd.ZstdDecompressor(dict_data=self._zstd_dict)
            except Exception: self._zstd_dict = self._zc_dict = self._zd_dict = None
        else: self._zstd_dict = self._zc_dict = self._zd_dict = None
        print(f"Reference vocab: {len(self.ref_words):,} words (zstd-dict preset: {'ON' if self._zc_dict else 'OFF'})")

    def _seeds(self, n=126, s=40, seed=42):
        random.seed(seed); return [[random.randint(5,255) for _ in range(s)] for _ in range(n)]
    def _fib(self, n):
        a, b = 0, 1; r = [a, b]
        for _ in range(2, n): a, b = b, a+b; r.append(b)
        return r
    def _seed(self, i, v): return self.seeds[i][v % 40] if 0 <= i < len(self.seeds) else 0
    def _bits(self, bl, v, c):
        for i in range(c-1,-1,-1): bl.append((v>>i)&1)
    def _rd(self, b, p, c):
        v = 0
        for i in range(c):
            if p+i >= len(b): return 0
            v = (v<<1)|b[p+i]
        return v
    def _pat(self, s, i):
        random.seed(12345 + s*100 + i); return [random.randint(0,255) for _ in range(s)]
    def _reps(self, d):
        if not d: return 1
        L = len(d); s = sum(d) % 256
        return max(1, min(256, ((L*13 + s*17) % 256) + 1))

    # ── a84–a255 families (22 algorithms) ─────────────────────────────────────
    def _F_dstride(self, k):
        def f(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(d)
            for i in range(n - 1, k - 1, -1): o[i] = (o[i] - o[i - k]) & 0xFF
            return bytes(o)
        def r(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(n); o[:k] = d[:k]
            for i in range(k, n): o[i] = (d[i] + o[i - k]) & 0xFF
            return bytes(o)
        return f, r
    def _F_astride(self, k):
        def f(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(d)
            for i in range(n - 1, k - 1, -1): o[i] = (o[i] + o[i - k]) & 0xFF
            return bytes(o)
        def r(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(d)
            for i in range(k, n): o[i] = (o[i] - o[i - k]) & 0xFF
            return bytes(o)
        return f, r
    def _F_xstride(self, k):
        def f(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(d)
            for i in range(n - 1, k - 1, -1): o[i] ^= o[i - k]
            return bytes(o)
        def r(d):
            n = len(d)
            if n <= k: return bytes(d)
            o = bytearray(d)
            for i in range(k, n): o[i] ^= o[i - k]
            return bytes(o)
        return f, r
    def _F_ddot(self, k):
        def f(d):
            n = len(d)
            if n <= 2 * k: return bytes(d)
            orig = bytes(d); o = bytearray(n)
            for i in range(n):
                a = orig[i]
                b = orig[i - k] if i >= k else 0
                c = orig[i - 2 * k] if i >= 2 * k else 0
                o[i] = (a - 2 * b + c) & 0xFF
            return bytes(o)
        def r(d):
            n = len(d)
            if n <= 2 * k: return bytes(d)
            s1 = bytearray(n); s1[:k] = d[:k]
            for i in range(k, n): s1[i] = (d[i] + s1[i - k]) & 0xFF
            s2 = bytearray(n); s2[:k] = s1[:k]
            for i in range(k, n): s2[i] = (s1[i] + s2[i - k]) & 0xFF
            return bytes(s2)
        return f, r
    def _F_transpose(self, w_par):
        widths = (2, 3, 4, 6, 8, 12, 16, 24); w = widths[w_par % len(widths)]
        def _offsets(n, ww):
            col_count = [0] * ww
            for i in range(n): col_count[i % ww] += 1
            off = [0] * ww
            for c in range(1, ww): off[c] = off[c - 1] + col_count[c - 1]
            return off
        def f(d):
            n = len(d)
            if n == 0: return b''
            ww = min(w, n); off = _offsets(n, ww); o = bytearray(n)
            for i in range(n): o[off[i % ww] + i // ww] = d[i]
            return bytes(o)
        def r(d):
            n = len(d)
            if n == 0: return b''
            ww = min(w, n); off = _offsets(n, ww); o = bytearray(n)
            for i in range(n): o[i] = d[off[i % ww] + i // ww]
            return bytes(o)
        return f, r
    def _swap_words(self, d, w):
        n = len(d); o = bytearray(n); nw = n // w
        for j in range(nw):
            s = j * w
            for k in range(w): o[s + k] = d[s + w - 1 - k]
        for i in range(nw * w, n): o[i] = d[i]
        return bytes(o)
    def _F_swapN_delta(self, w, k):
        def f(d):
            if not d: return b''
            ds = self._swap_words(d, w); n = len(ds)
            if n <= k: return ds
            o = bytearray(ds)
            for i in range(n - 1, k - 1, -1): o[i] = (ds[i] - ds[i - k]) & 0xFF
            return bytes(o)
        def r(d):
            if not d: return b''
            n = len(d); o = bytearray(n); o[:k] = d[:k]
            for i in range(k, n): o[i] = (d[i] + o[i - k]) & 0xFF
            return self._swap_words(bytes(o), w)
        return f, r
    def _F_swap2_delta(self, k): return self._F_swapN_delta(2, k)
    def _F_swap4_delta(self, k): return self._F_swapN_delta(4, k)
    def _F_swap8_delta(self, k): return self._F_swapN_delta(8, k)
    def _F_row_delta(self, w_par):
        widths = (2, 3, 4, 8, 16, 32, 64, 128); w = widths[w_par % len(widths)]
        def f(d):
            n = len(d)
            if n == 0: return b''
            ww = min(w, n); k = 1; orig = bytes(d); o = bytearray(d)
            for start in range(0, n, ww):
                end = min(start + ww, n)
                for i in range(end - 1, start + k - 1, -1): o[i] = (orig[i] - orig[i - k]) & 0xFF
            return bytes(o)
        def r(d):
            n = len(d)
            if n == 0: return b''
            ww = min(w, n); k = 1; o = bytearray(n)
            for start in range(0, n, ww):
                end = min(start + ww, n)
                for i in range(start, min(start + k, end)): o[i] = d[i]
                for i in range(start + k, end): o[i] = (d[i] + o[i - k]) & 0xFF
            return bytes(o)
        return f, r
    def _F_bitrev_add(self, k):
        tab = self._bitrev8_tab
        def f(d):
            if not d: return b''
            return bytes((tab[b] + k) & 0xFF for b in d)
        def r(d):
            if not d: return b''
            return bytes(tab[(b - k) & 0xFF] for b in d)
        return f, r
    def _F_bitrev_xor(self, k):
        tab = self._bitrev8_tab
        def f(d):
            if not d: return b''
            return bytes(tab[b] ^ k for b in d)
        def r(d):
            if not d: return b''
            return bytes(tab[b ^ k] for b in d)
        return f, r
    def _F_nibble_add(self, k):
        tab = self._nib_swap_tab
        def f(d):
            if not d: return b''
            return bytes((tab[b] + k) & 0xFF for b in d)
        def r(d):
            if not d: return b''
            return bytes(tab[(b - k) & 0xFF] for b in d)
        return f, r
    def _F_nibble_xor(self, k):
        tab = self._nib_swap_tab
        def f(d):
            if not d: return b''
            return bytes(tab[b] ^ k for b in d)
        def r(d):
            if not d: return b''
            return bytes(tab[b ^ k] for b in d)
        return f, r
    def _periodic_mask(self, p, salt):
        key = (p, salt); m = self._periodic_cache.get(key)
        if m is None:
            rng = random.Random(salt * 1000 + p)
            m = bytes(rng.randrange(256) for _ in range(p)); self._periodic_cache[key] = m
        return m
    def _F_xor_periodic(self, p_par):
        p = p_par + 2; mask = self._periodic_mask(p, 1)
        def f(d):
            if not d: return b''
            n = len(d); pl = len(mask)
            return bytes(d[i] ^ mask[i % pl] for i in range(n))
        return f, f
    def _F_add_periodic(self, p_par):
        p = p_par + 2; mask = self._periodic_mask(p, 2)
        def f(d):
            if not d: return b''
            n = len(d); pl = len(mask)
            return bytes((d[i] + mask[i % pl]) & 0xFF for i in range(n))
        def r(d):
            if not d: return b''
            n = len(d); pl = len(mask)
            return bytes((d[i] - mask[i % pl]) & 0xFF for i in range(n))
        return f, r
    def _F_posmod_rotl(self, off):
        tabs = self._rot8_tabs
        def f(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[i] = tabs[(i + off) & 7][d[i]]
            return bytes(o)
        def r(d):
            if not d: return b''
            n = len(d); o = bytearray(n); itabs = self._irot8_tabs
            for i in range(n): o[i] = itabs[(i + off) & 7][d[i]]
            return bytes(o)
        return f, r
    def _F_posmod_rotr(self, off):
        itabs = self._irot8_tabs
        def f(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[i] = itabs[(i + off) & 7][d[i]]
            return bytes(o)
        def r(d):
            if not d: return b''
            n = len(d); o = bytearray(n); tabs = self._rot8_tabs
            for i in range(n): o[i] = tabs[(i + off) & 7][d[i]]
            return bytes(o)
        return f, r
    def _F_posmod_xor(self, k_par):
        A = (k_par * 37 + 11) & 0xFF; B = (k_par * 53 + 7) & 0xFF
        def f(d):
            if not d: return b''
            return bytes(d[i] ^ ((i * A + B) & 0xFF) for i in range(len(d)))
        return f, f
    def _F_posmod_add(self, k_par):
        A = (k_par * 37 + 11) & 0xFF; B = (k_par * 53 + 7) & 0xFF
        def f(d):
            if not d: return b''
            return bytes((d[i] + ((i * A + B) & 0xFF)) & 0xFF for i in range(len(d)))
        def r(d):
            if not d: return b''
            return bytes((d[i] - ((i * A + B) & 0xFF)) & 0xFF for i in range(len(d)))
        return f, r
    def _F_xor_reverse(self, off):
        A = (off * 0x37 + 0x1F) & 0xFF; B = (off * 0x91 + 0x7A) & 0xFF
        def f(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[i] = d[n - 1 - i] ^ ((i * A + B) & 0xFF)
            return bytes(o)
        def r(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[n - 1 - i] = d[i] ^ ((i * A + B) & 0xFF)
            return bytes(o)
        return f, r
    def _F_add_reverse(self, off):
        A = (off * 0x37 + 0x1F) & 0xFF; B = (off * 0x91 + 0x7A) & 0xFF
        def f(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[i] = (d[n - 1 - i] + ((i * A + B) & 0xFF)) & 0xFF
            return bytes(o)
        def r(d):
            if not d: return b''
            n = len(d); o = bytearray(n)
            for i in range(n): o[n - 1 - i] = (d[i] - ((i * A + B) & 0xFF)) & 0xFF
            return bytes(o)
        return f, r
    # ── FIXED: _F_delta_reverse — f and r must agree for n <= k ─────────────
    # Both directions return the reversed bytes on the identity path.  Before
    # the fix f returned d unchanged while r returned d[::-1], so a252-a255
    # broke for any non-palindromic input of length <= k.
    def _F_delta_reverse(self, k):
        def f(d):
            n = len(d)
            if n <= k: return bytes(d)[::-1]
            rd = d[::-1]; o = bytearray(rd)
            for i in range(n - 1, k - 1, -1): o[i] = (rd[i] - rd[i - k]) & 0xFF
            return bytes(o)
        def r(d):
            n = len(d)
            if n <= k: return bytes(d)[::-1]
            o = bytearray(n); o[:k] = d[:k]
            for i in range(k, n): o[i] = (d[i] + o[i - k]) & 0xFF
            return bytes(o)[::-1]
        return f, r
    def _dyn2(self, n):
        i = n - 84
        if i < 8:    return self._F_dstride(i + 1)
        if i < 16:   return self._F_astride(i - 8 + 1)
        if i < 24:   return self._F_xstride(i - 16 + 1)
        if i < 32:   return self._F_ddot(i - 24 + 1)
        if i < 40:   return self._F_transpose(i - 32)
        if i < 48:   return self._F_swap2_delta(i - 40 + 1)
        if i < 56:   return self._F_swap4_delta(i - 48 + 1)
        if i < 64:   return self._F_swap8_delta(i - 56 + 1)
        if i < 72:   return self._F_row_delta(i - 64)
        if i < 80:   return self._F_bitrev_add(i - 72)
        if i < 88:   return self._F_bitrev_xor(i - 80)
        if i < 96:   return self._F_nibble_add(i - 88)
        if i < 104:  return self._F_nibble_xor(i - 96)
        if i < 112:  return self._F_xor_periodic(i - 104 + 2)
        if i < 120:  return self._F_add_periodic(i - 112 + 2)
        if i < 128:  return self._F_posmod_rotl(i - 120)
        if i < 136:  return self._F_posmod_rotr(i - 128)
        if i < 144:  return self._F_posmod_xor(i - 136)
        if i < 152:  return self._F_posmod_add(i - 144)
        if i < 160:  return self._F_xor_reverse(i - 152)
        if i < 168:  return self._F_add_reverse(i - 160)
        return self._F_delta_reverse(i - 168 + 1)

    # ── backends ─────────────────────────────────────────────────────────────
    def _leptonc(self, d):
        if not HAS_LEPTON: return None
        if len(d) < 2 or d[:2] != b'\xff\xd8': return None
        try: return lepton_jpeg_python.compress_bytes(d, {"max_jpeg_width": 16386, "max_jpeg_height": 16386, "progressive": True, "reject_dqts_with_zeros": False, "max_partitions": 4}) or None
        except Exception: return None
    def _leptond(self, d):
        if not HAS_LEPTON: return None
        try: return lepton_jpeg_python.decompress_bytes(d) or None
        except Exception: return None
    def _cmixc(self, d, force=False, timeout=3600):
        if not HAS_CMIX: return None
        if not force and SKIP_SLOW: return None
        cmix = shutil.which('cmix')
        if not cmix: return None
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, 'i'); out = os.path.join(td, 'o.cmix')
            with open(inp, 'wb') as f: f.write(d)
            for args in ([cmix, '-c', inp, out], [cmix, inp, out]):
                try:
                    r = subprocess.run(args, capture_output=True, timeout=timeout)
                    if r.returncode == 0 and os.path.exists(out):
                        with open(out, 'rb') as f: return f.read()
                except Exception: pass
        return None
    def _cmixd(self, d, force=False):
        if not HAS_CMIX: return None
        if not force and SKIP_SLOW: return None
        cmix = shutil.which('cmix')
        if not cmix: return None
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, 'i.cmix'); out = os.path.join(td, 'o')
            with open(inp, 'wb') as f: f.write(d)
            try:
                r = subprocess.run([cmix, '-d', inp, out], capture_output=True, timeout=3600)
                if r.returncode == 0 and os.path.exists(out):
                    with open(out, 'rb') as f: return f.read()
            except Exception: pass
        return None
    def _zpc(self, d):
        if not HAS_ZPAQ or SKIP_SLOW: return None
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, 'i'); arc = os.path.join(td, 'a.zpaq')
            with open(inp, 'wb') as f: f.write(d)
            try:
                r = subprocess.run(['zpaq','a',arc,inp,'-m5'], capture_output=True, timeout=300)
                if r.returncode != 0: return None
                with open(arc, 'rb') as f: return f.read()
            except Exception: return None
    def _zpd(self, d):
        if not HAS_ZPAQ or SKIP_SLOW: return None
        with tempfile.TemporaryDirectory() as td:
            arc = os.path.join(td, 'a.zpaq'); od = os.path.join(td, 'o'); os.makedirs(od)
            with open(arc, 'wb') as f: f.write(d)
            try:
                r = subprocess.run(['zpaq','x',arc,'-to',od], capture_output=True, timeout=300)
                if r.returncode != 0: return None
                for n in os.listdir(od):
                    with open(os.path.join(od, n), 'rb') as f: return f.read()
            except Exception: return None
        return None
    def _ccmxc(self, d):
        if not HAS_CCMX or SKIP_SLOW: return None
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, 'i'); out = os.path.join(td, 'o.ccmx')
            with open(inp, 'wb') as f: f.write(d)
            try:
                r = subprocess.run(['ccmx', 'c', inp, out], capture_output=True, timeout=600)
                if r.returncode == 0 and os.path.exists(out):
                    with open(out, 'rb') as f: return f.read()
            except Exception: pass
        return None
    def _ccmxd(self, d):
        if not HAS_CCMX or SKIP_SLOW: return None
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, 'i.ccmx'); out = os.path.join(td, 'o')
            with open(inp, 'wb') as f: f.write(d)
            try:
                r = subprocess.run(['ccmx', 'd', inp, out], capture_output=True, timeout=600)
                if r.returncode == 0 and os.path.exists(out):
                    with open(out, 'rb') as f: return f.read()
            except Exception: pass
        return None

    def _ensure_pool(self):
        cur = os.getpid()
        if self._pool_cback is None or self._pool_pid != cur:
            if self._pool_cback is not None:
                try: self._pool_cback.shutdown(wait=False)
                except Exception: pass
            nw = CBACK_WORKERS_EFF if _IN_WORKER else CBACK_WORKERS
            self._pool_cback = ThreadPoolExecutor(max_workers=max(1, nw), thread_name_prefix="cback")
            self._pool_pid = cur
        return self._pool_cback

    def cback(self, d):
        hit = self._cback_cache.get(d)
        if hit is not None: return hit
        result = self._cback_compute(d)
        if len(self._cback_cache) < self._CBACK_CACHE_MAX: self._cback_cache[d] = result
        return result

    def _cback_compute(self, d):
        thunks = [("raw", lambda: (0, d))]
        if HAS_ZSTD:
            def _z1():
                c = zc.compress(d)
                if len(c) >= 4 and c[:4] == b'\x28\xb5\x2f\xfd': c = c[4:]
                return (1, c)
            thunks.append(("zstd22", _z1))
            def _z6():
                c = zc_fast.compress(d)
                if len(c) >= 4 and c[:4] == b'\x28\xb5\x2f\xfd': c = c[4:]
                return (1, c)
            thunks.append(("zstd6", _z6))
            if self._zc_dict is not None:
                def _z11():
                    c = self._zc_dict.compress(d)
                    if len(c) >= 4 and c[:4] == b'\x28\xb5\x2f\xfd': c = c[4:]
                    return (11, c)
                thunks.append(("zstd22-dict", _z11))
        if HAS_BROTLI:
            def _tb(): return (4, brotli.compress(d, quality=11))
            thunks.append(("brotli11", _tb))
            def _tb5(): return (4, brotli.compress(d, quality=5))
            thunks.append(("brotli5", _tb5))
        if HAS_LZMA:
            def _tl9(): return (5, lzma.compress(d, preset=9 | lzma.PRESET_EXTREME))
            thunks.append(("lzma9e", _tl9))
            def _tl6():
                f = LF_RAW[0].copy(); f['preset'] = 9
                return (6, lzma.compress(d, format=lzma.FORMAT_RAW, filters=[f]))
            thunks.append(("lzma9raw", _tl6))
        if HAS_PPMD:
            def _tpp(): return (8, pyppmd.compress(d, max_order=16, mem_size=256<<20))
            thunks.append(("ppmd16", _tpp))
        if paq and ENABLE_PAQ:
            def _tp():
                pd = paq.compress(d)
                if len(pd) >= 7 and pd[:4] == b'\x00\x63\x00\x00' and pd[-3:] == b'\xff\xff\xff':
                    return (3, pd[4:-3])
                return (2, pd)
            thunks.append(("paq", _tp))
        if not SKIP_SLOW:
            if HAS_ZPAQ:
                def _tz():
                    c = self._zpc(d); return (10, c) if c else None
                thunks.append(("zpaq", _tz))
            if HAS_CCMX and ENABLE_CCMX:
                def _tc():
                    c = self._ccmxc(d); return (12, c) if c else None
                thunks.append(("ccmx", _tc))
            if HAS_CMIX:
                def _tm():
                    c = self._cmixc(d); return (13, c) if c else None
                thunks.append(("cmix", _tm))
        if HAS_LEPTON:
            def _te():
                c = self._leptonc(d); return (14, c) if c else None
            thunks.append(("lepton", _te))
        n = len(thunks); results = [None]*n
        nw_eff = CBACK_WORKERS_EFF if _IN_WORKER else CBACK_WORKERS
        if n <= 1 or nw_eff <= 1:
            for i, (_, t) in enumerate(thunks):
                try: results[i] = t()
                except Exception: results[i] = None
        else:
            ex = self._ensure_pool()
            futs = [ex.submit(t) for _, t in thunks]
            for i, f in enumerate(futs):
                try: results[i] = f.result()
                except Exception: results[i] = None
        cs = [r for r in results if r is not None]
        cs.sort(key=lambda x: len(x[1]))
        raw_size = len(d)
        for fmt, comp in cs:
            if fmt == 0: return bytes([0]) + d
            blob = bytes([fmt]) + comp
            if len(blob) >= raw_size: break
            try:
                if self.dback(blob) == d: return blob
            except Exception: continue
        return bytes([0]) + d

    def dback(self, d):
        if not d: return None
        f = d[0]; p = d[1:]
        if f == 0: return p
        if f == 1 and HAS_ZSTD:
            try: return zd.decompress(b'\x28\xb5\x2f\xfd' + p)
            except Exception: return None
        if f == 2 and paq:
            try: return paq.decompress(p)
            except Exception: return None
        if f == 3 and paq:
            try: return paq.decompress(b'\x00\x63\x00\x00' + p + b'\xff\xff\xff')
            except Exception: return None
        if f == 4 and HAS_BROTLI:
            try: return brotli.decompress(p)
            except Exception: return None
        if f == 5 and HAS_LZMA:
            try: return lzma.decompress(p)
            except Exception: return None
        if f == 6 and HAS_LZMA:
            try: return lzma.decompress(p, format=lzma.FORMAT_RAW, filters=LF_RAW)
            except Exception: return None
        if f == 7 and HAS_LZMA:
            try: return lzma.decompress(p, format=lzma.FORMAT_RAW, filters=LF_RAW)
            except Exception: return None
        if f == 8 and HAS_PPMD:
            try: return pyppmd.decompress(p, mem_size=256<<20)
            except Exception: return None
        if f == 9 and HAS_LZMA:
            try: return lzma.decompress(p, format=lzma.FORMAT_RAW, filters=LF_RAW)
            except Exception: return None
        if f == 10 and HAS_ZPAQ:
            try: return self._zpd(p)
            except Exception: return None
        if f == 11 and HAS_ZSTD and self._zd_dict is not None:
            try: return self._zd_dict.decompress(b'\x28\xb5\x2f\xfd' + p)
            except Exception: return None
        if f == 12 and HAS_CCMX:
            try: return self._ccmxd(p)
            except Exception: return None
        if f == 13 and HAS_CMIX:
            try: return self._cmixd(p, force=True)
            except Exception: return None
        if f == 14 and HAS_LEPTON:
            try: return self._leptond(p)
            except Exception: return None
        if f == 15:  # JPQ6 spring / radix-255
            try: return spring_from_payload(p)
            except Exception: return None
        return None

    # ── t_xml / r_xml (container-aware) ──────────────────────────────────────
    def t_xml(self, d):
        if not d: return b'\x00'
        if d[:8] == OLE_MAGIC: return b'\x03' + d
        if d[:4] == ZIP_MAGIC:
            try:
                result = self.t_docx(d)
                if result is not None: return result
            except Exception: pass
            try:
                payload = _best_xml_encode(d, self.ref_idx)
                if payload is not None and _xml_decode_v2(payload) == d: return b'\x02' + payload
            except Exception: pass
            return b'\x04' + d
        if not _xml_is_plausible(d): return b'\x00' + d
        try:
            payload = _best_xml_encode(d, self.ref_idx)
            if payload is None: return b'\x00' + d
            huff = self._best_huff_block(payload)
            if huff is not None and len(huff) < len(payload): return b'\x07' + huff
            return b'\x01' + payload
        except Exception: return b'\x00' + d

    def r_xml(self, d):
        if not d: return b''
        mode = d[0]; body = d[1:]
        if mode == 0x00: return body
        if mode == 0x01: return _xml_decode_v2(body)
        if mode == 0x02: return _xml_decode_v2(body)
        if mode == 0x03: return body
        if mode == 0x04: return body
        if mode == 0x05: return self.r_docx(body)
        if mode == 0x06:
            inner = self._ultra_decompress(body); return self.r_docx(inner)
        if mode == 0x07:
            enc = self._huff_block_decode(body); return _xml_decode_v2(enc)
        raise TransformError(f"t_xml mode {mode}")

    def t_docx(self, d):
        if not d or d[:4] != ZIP_MAGIC: return None
        try: plain = self._t_docx_impl(d)
        except Exception: return None
        return b'\x05' + plain

    def _t_docx_impl(self, d):
        entries, central_dir, eocd = _parse_zip_entries(d)
        for entry in entries:
            entry['payload_mode'] = 0
            entry['payload'] = entry['compressed']
            if entry['method'] != 8: continue
            lh = entry['local_header']
            fname_len = struct.unpack('<H', lh[26:28])[0]
            try: filename = lh[30:30+fname_len].decode('utf-8')
            except UnicodeDecodeError: filename = lh[30:30+fname_len].decode('cp437', errors='replace')
            fn_low = filename.lower()
            crc = struct.unpack('<I', lh[14:18])[0]
            if HAS_LEPTON and fn_low.endswith(('.jpg', '.jpeg', '.jpe')):
                try: jpeg_raw = zlib.decompress(entry['compressed'], -15)
                except Exception: jpeg_raw = None
                if jpeg_raw and len(jpeg_raw) >= 4 and jpeg_raw[:2] == b'\xff\xd8':
                    if crc != 0 and (zlib.crc32(jpeg_raw) & 0xFFFFFFFF) != crc: jpeg_raw = None
                if jpeg_raw:
                    lep = self._leptonc(jpeg_raw)
                    if lep is not None:
                        try:
                            if self._leptond(lep) != jpeg_raw: lep = None
                        except Exception: lep = None
                    if lep is not None:
                        params = _find_deflate_params(jpeg_raw, entry['compressed'])
                        if params is not None:
                            if len(lep) + 10 < len(entry['compressed']):
                                entry['payload_mode'] = 4
                                entry['payload'] = {'jpeg_len': len(jpeg_raw),
                                    'level': params[0], 'strategy': params[1], 'enc': lep}
                                continue
            if not fn_low.endswith(('.xml', '.rels')): continue
            try: raw = zlib.decompress(entry['compressed'], -15)
            except Exception: continue
            if crc != 0 and (zlib.crc32(raw) & 0xFFFFFFFF) != crc: continue
            params = _find_deflate_params(raw, entry['compressed'])
            if params is None: continue
            best_enc = None; best_size = len(entry['compressed'])
            for enc_fn, check_fn in (
                (lambda x: _xml_encode_v2(x), lambda p, x: _xml_decode_v2(p) == x),
                (lambda x: _xml_encode_bits(x), lambda p, x: _xml_decode_bits(p) == x),
                (lambda x: _xml_encode_v2_words(x, self.ref_idx), lambda p, x: _xml_decode_v2(p) == x),
                (lambda x: _xml_encode_v3_compound(x, self.ref_idx), lambda p, x: _xml_decode_v2(p) == x),
                (lambda x: _xml_encode_v4_localdict(x), lambda p, x: _xml_decode_v2(p) == x),
                (lambda x: _xml_encode_v5_nested(x, self.ref_idx), lambda p, x: _xml_decode_v2(p) == x),
            ):
                try:
                    enc = enc_fn(raw)
                    if enc is None: continue
                    if not check_fn(enc, raw): continue
                    if len(enc) < best_size: best_enc = enc; best_size = len(enc)
                except Exception: pass
            if best_enc is None: continue
            huff = self._best_huff_block(best_enc)
            if huff is not None and len(huff) < best_size:
                try:
                    if _xml_decode_v2(self._huff_block_decode(huff)) == raw:
                        best_enc = huff; best_size = len(huff)
                        entry['payload_mode'] = 2
                        entry['payload'] = {'raw_len': len(raw), 'level': params[0],
                                            'strategy': params[1], 'enc': best_enc}
                        continue
                except Exception: pass
            entry['payload_mode'] = 1
            entry['payload'] = {'raw_len': len(raw), 'level': params[0],
                                'strategy': params[1], 'enc': best_enc}
        out = bytearray([0x01])
        out += struct.pack('>H', len(entries))
        for e in entries:
            lh, dd = e['local_header'], e['data_descriptor']
            out += struct.pack('>H', len(lh)) + lh
            out += struct.pack('>H', len(dd)) + dd
            out.append(e['payload_mode'])
            if e['payload_mode'] == 0:
                out += struct.pack('>I', len(e['payload'])) + e['payload']
            elif e['payload_mode'] == 4:
                p = e['payload']
                out += struct.pack('>I', p['jpeg_len']); out += bytes([p['level'], p['strategy']])
                out += struct.pack('>I', len(p['enc'])) + p['enc']
            else:
                p = e['payload']
                out += struct.pack('>I', p['raw_len']); out += bytes([p['level'], p['strategy']])
                out += struct.pack('>I', len(p['enc'])) + p['enc']
        out += struct.pack('>I', len(central_dir)) + central_dir
        out += struct.pack('>I', len(eocd)) + eocd
        body = bytes(out)
        if self._r_docx_impl(body) != d: raise TransformError("t_docx internal verify failed")
        return body

    def r_docx(self, body):
        if not body: raise TransformError("r_docx empty")
        if body[0] != 0x01: raise TransformError(f"t_docx version {body[0]}")
        return self._r_docx_impl(body)

    def _r_docx_impl(self, d):
        pos = 1
        n, pos = struct.unpack('>H', d[pos:pos+2])[0], pos+2
        entries = []
        for _ in range(n):
            lh_len, pos = struct.unpack('>H', d[pos:pos+2])[0], pos+2
            lh = d[pos:pos+lh_len]; pos += lh_len
            dd_len, pos = struct.unpack('>H', d[pos:pos+2])[0], pos+2
            dd = d[pos:pos+dd_len]; pos += dd_len
            mode = d[pos]; pos += 1
            if mode == 0:
                cl, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
                compressed = d[pos:pos+cl]; pos += cl
            elif mode in (1, 2):
                raw_len, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
                level, strat_code = d[pos], d[pos+1]; pos += 2
                cl, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
                blob = d[pos:pos+cl]; pos += cl
                enc = self._huff_block_decode(blob) if mode == 2 else blob
                raw = _xml_decode_v2(enc)
                if len(raw) != raw_len: raise TransformError(f"t_docx raw_len {len(raw)}!={raw_len}")
                strat_map = {0: zlib.Z_DEFAULT_STRATEGY, 1: zlib.Z_FILTERED,
                             2: zlib.Z_HUFFMAN_ONLY, 3: zlib.Z_RLE, 4: zlib.Z_FIXED}
                strat = strat_map.get(strat_code)
                if strat is None: raise TransformError(f"t_docx strat {strat_code}")
                co = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strat)
                compressed = co.compress(raw) + co.flush()
            elif mode == 4:
                jpeg_len, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
                level, strat_code = d[pos], d[pos+1]; pos += 2
                cl, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
                blob = d[pos:pos+cl]; pos += cl
                jpeg_raw = self._leptond(blob)
                if jpeg_raw is None: raise TransformError("lepton decode failed")
                if len(jpeg_raw) != jpeg_len: raise TransformError(f"lepton len {len(jpeg_raw)}!={jpeg_len}")
                strat_map = {0: zlib.Z_DEFAULT_STRATEGY, 1: zlib.Z_FILTERED,
                             2: zlib.Z_HUFFMAN_ONLY, 3: zlib.Z_RLE, 4: zlib.Z_FIXED}
                strat = strat_map.get(strat_code)
                if strat is None: raise TransformError(f"lepton strat {strat_code}")
                co = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strat)
                compressed = co.compress(jpeg_raw) + co.flush()
            else: raise TransformError(f"t_docx mode {mode}")
            entries.append((lh, compressed, dd))
        cd_len, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
        central_dir = d[pos:pos+cd_len]; pos += cd_len
        eocd_len, pos = struct.unpack('>I', d[pos:pos+4])[0], pos+4
        eocd = d[pos:pos+eocd_len]; pos += eocd_len
        if pos != len(d): raise TransformError(f"t_docx trailing {len(d)-pos} bytes")
        out = bytearray()
        for lh, comp, dd in entries: out += lh + comp + dd
        out += central_dir + eocd
        return bytes(out)

    def _huff_block_encode(self, data, block_size, max_size=None):
        if not data: return b''
        out = bytearray()
        out += struct.pack('<I', block_size); out += struct.pack('<I', len(data))
        for start in range(0, len(data), block_size):
            if max_size is not None and len(out) > max_size: raise TransformError("huff_block too big")
            chunk = data[start:start + block_size]
            freq = [0] * 256
            for b in chunk: freq[b] += 1
            cl = self._hcl(freq)
            if max(cl) > self.HUFF_MAX_LEN: raise TransformError(f"huff_block max_len {max(cl)}")
            codes = self._hcc(cl); out += bytes(cl); out += struct.pack('<I', len(chunk))
            acc = 0; nbits = 0
            for b in chunk:
                c, nb = codes[b]; acc = (acc << nb) | c; nbits += nb
                while nbits >= 8:
                    nbits -= 8; out.append((acc >> nbits) & 0xFF)
                    acc &= (1 << nbits) - 1 if nbits > 0 else 0
            if nbits: out.append((acc << (8 - nbits)) & 0xFF)
        return bytes(out)

    def _huff_block_decode(self, data):
        if not data: raise TransformError("huff_block empty")
        pos = 0
        if pos + 8 > len(data): raise TransformError("huff_block short header")
        block_size = struct.unpack('<I', data[pos:pos+4])[0]; pos += 4
        total_len  = struct.unpack('<I', data[pos:pos+4])[0]; pos += 4
        out = bytearray()
        while pos < len(data) and len(out) < total_len:
            if pos + 260 > len(data): raise TransformError("huff_block truncated")
            cl = list(data[pos:pos+256]); pos += 256
            chunk_len = struct.unpack('<I', data[pos:pos+4])[0]; pos += 4
            sy = sorted(range(256), key=lambda s: (cl[s], s))
            code_to = {}; c = 0; pl = 0; first = True
            for s in sy:
                L = cl[s]
                if L == 0: continue
                if first: pl = L; first = False
                elif L != pl: c <<= (L - pl); pl = L
                code_to[(L, c)] = s; c += 1
            if chunk_len == 0: continue
            max_len = max(cl) if any(cl) else 0
            buf = 0; nbuf = 0; produced = 0
            while produced < chunk_len:
                while nbuf < max_len and pos < len(data):
                    buf = ((buf & ((1 << nbuf) - 1)) << 8) | data[pos]
                    nbuf += 8; pos += 1
                matched = False
                for L in range(1, min(max_len, nbuf) + 1):
                    v = (buf >> (nbuf - L)) & ((1 << L) - 1)
                    if (L, v) in code_to:
                        out.append(code_to[(L, v)]); nbuf -= L; produced += 1; matched = True; break
                if not matched: raise TransformError("huff_block stall")
        if len(out) != total_len: raise TransformError(f"huff_block len {len(out)}!={total_len}")
        return bytes(out)

    def _best_huff_block(self, data):
        if not data or len(data) > 4 * 1024 * 1024: return None
        n = len(data)
        if n > 1024 * 1024: widths = [bs for bs in _PREFIX_WIDTHS if 4096 <= bs <= n]
        elif n > 256 * 1024: widths = [bs for bs in _PREFIX_WIDTHS if 1024 <= bs <= n]
        else: widths = [bs for bs in _PREFIX_WIDTHS if 2 <= bs <= n]
        if not widths: return None
        best = None; best_size = n + 1
        for bs in widths:
            try: enc = self._huff_block_encode(data, bs, max_size=best_size - 1)
            except Exception: continue
            if len(enc) >= best_size: continue
            try:
                if self._huff_block_decode(enc) == data:
                    best = enc; best_size = len(enc)
            except Exception: continue
        return best

    def _ultra_compress(self, data):
        if not data or not HAS_LZMA: return None
        try: lz = lzma.compress(data, preset=9 | lzma.PRESET_EXTREME)
        except Exception: return None
        result = b'\x00' + lz
        if HAS_CMIX:
            cm = self._cmixc(lz, force=True)
            if cm is not None:
                try:
                    if self._cmixd(cm, force=True) == lz and len(cm) < len(lz): result = b'\x01' + cm
                except Exception: pass
        try:
            if result[0] == 1:
                lz2 = self._cmixd(result[1:], force=True)
                if lz2 is None: return None
            else: lz2 = result[1:]
            if lzma.decompress(lz2) != data: return None
        except Exception: return None
        return result

    def _ultra_decompress(self, data):
        if not data: raise TransformError("ultra empty")
        flag = data[0]; body = data[1:]
        if flag == 0: lz = body
        elif flag == 1:
            if not HAS_CMIX: raise TransformError("ultra cmix not available")
            lz = self._cmixd(body, force=True)
            if lz is None: raise TransformError("ultra cmix decode failed")
        else: raise TransformError(f"ultra flag {flag}")
        try: return lzma.decompress(lz)
        except Exception as e: raise TransformError(f"ultra lzma {e}")

    # ── a1–a60 individual transforms ─────────────────────────────────────────
    def t00(self, d):
        if not d: return struct.pack('>I', 0)
        br, bl, bsh = None, float('inf'), []
        cur = bytearray(d); ap = []; orig = bytes(d)
        for _ in range(10):
            bs = 0; bh = cur; bsc = float('-inf')
            for sh in range(256):
                tmp = bytearray(cur)
                for j in range(len(tmp)): tmp[j] = (tmp[j]+sh) % 256
                sc = 0; i = 0
                while i < len(tmp):
                    v = tmp[i]; rn = 1; i += 1
                    while i < len(tmp) and tmp[i] == v: rn += 1; i += 1
                    sc += rn * rn
                if sc > bsc: bsc = sc; bh = tmp; bs = sh
            ap.append(bs)
            rle = self._rle(bs, bh); dec = self._unrle(rle)
            if dec is not None:
                t = bytearray(dec)
                for s in ap:
                    for j in range(len(t)): t[j] = (t[j]-s) % 256
                if bytes(t) == orig and len(rle) < bl: bl = len(rle); br = rle; bsh = ap.copy()
            cur = bh
            if len(rle) >= len(d): break
        if br is None or bl >= len(d): return struct.pack('>I', len(d)) + bytes([0]) + d
        h = bytearray(struct.pack('>I', len(d))); h.append(len(bsh)); h.extend(bsh)
        return bytes(h) + br
    def _rle(self, sd, sh):
        bits = []; self._bits(bits, 0b010, 3); self._bits(bits, sh, 8)
        i = 0; n = len(sd)
        while i < n:
            v = sd[i]; rn = 1; i += 1
            while i < n and sd[i] == v: rn += 1; i += 1
            while rn >= 13:
                ch = min(rn, 268); self._bits(bits, 0b1111, 4); self._bits(bits, ch-13, 8); self._bits(bits, v, 8); rn -= ch
            if rn == 1: self._bits(bits, 0b00, 2); self._bits(bits, v, 8)
            elif rn <= 5: self._bits(bits, 0b01, 2); self._bits(bits, rn-2, 2); self._bits(bits, v, 8)
            elif rn <= 12: self._bits(bits, 0b10, 2); self._bits(bits, rn-6, 3); self._bits(bits, v, 8)
        pad = (8 - len(bits) % 8) % 8; self._bits(bits, 0, pad)
        o = bytearray()
        for j in range(0, len(bits), 8):
            b = 0
            for k in range(8):
                if j+k < len(bits): b = (b<<1) | bits[j+k]
            o.append(b)
        return bytes(o)
    def r00(self, cd):
        if not cd or cd == struct.pack('>I', 0): return b''
        if len(cd) < 4: raise TransformError("T00 short")
        ol = struct.unpack('>I', cd[:4])[0]; cd = cd[4:]
        if not cd: return b''
        if cd[0] == 0:
            if 1 + ol > len(cd): raise TransformError(f"T00 raw len")
            return cd[1:ol+1]
        np = cd[0]
        if np == 0 or len(cd) < 1+np: raise TransformError("T00 hdr")
        sh = list(cd[1:1+np]); rle = cd[1+np:]
        dec = self._unrle(rle)
        if dec is None: raise TransformError("T00 dec")
        if len(dec) < ol: raise TransformError(f"T00 short")
        cur = bytearray(dec[:ol])
        for s in reversed(sh):
            for i in range(len(cur)): cur[i] = (cur[i]-s) % 256
        return bytes(cur)
    def _unrle(self, d):
        if not d: return None
        bits = []
        for b in d:
            for i in range(7,-1,-1): bits.append((b>>i)&1)
        pos = 0; nb = len(bits)
        if nb < 11: return None
        if self._rd(bits, pos, 3) != 0b010: return None
        pos += 11; o = bytearray()
        while pos < nb:
            if pos+2 > nb: break
            pfx = self._rd(bits, pos, 2); pos += 2
            if pfx == 0b00:
                if pos+8 > nb: break
                rn = 1
            elif pfx == 0b01:
                if pos+10 > nb: break
                rn = 2 + self._rd(bits, pos, 2); pos += 2
            elif pfx == 0b10:
                if pos+11 > nb: break
                rn = 6 + self._rd(bits, pos, 3); pos += 3
            else:
                if pos+18 > nb: break
                if self._rd(bits, pos, 2) != 0b11: return None
                pos += 2; rn = 13 + self._rd(bits, pos, 8); pos += 8
            if pos+8 > nb: break
            v = self._rd(bits, pos, 8); pos += 8
            o.extend([v]*rn)
        for i in range(pos, nb):
            if bits[i] != 0: return None
        return o
    def t01(self, d):
        if not d: return b''
        if self.rep % 2 == 0: return d
        t = bytearray(d)
        for p in PRIMES:
            xv = p if p == 2 else max(1, math.ceil(p*4096/28672))
            for i in range(0, len(t), 3): t[i] ^= xv
        return bytes(t)
    r01 = t01
    def t02(self, d):
        if not d: return b'\x00'
        t = bytearray(d); pi = (len(d)+sum(d)) % 256; pv = self._pat(4, pi); xv = pv[1]
        for i in range(1, len(t), 4): t[i] ^= xv
        return bytes([pi]) + bytes(t)
    def r02(self, d):
        if d == b'\x00': return b''
        if len(d) < 2: raise TransformError("T02")
        pi = d[0]; t = bytearray(d[1:]); pv = self._pat(4, pi); xv = pv[1]
        for i in range(1, len(t), 4): t[i] ^= xv
        return bytes(t)
    def t03(self, d):
        if not d: return b'\x00'
        t = bytearray(d); rot = (len(d)*13 + sum(d)) % 8
        if rot == 0: rot = 1
        tab = self._rot_tab(rot)
        for i in range(2, len(t), 5): t[i] = tab[t[i]]
        return bytes([rot]) + bytes(t)
    def r03(self, d):
        if d == b'\x00': return b''
        if len(d) < 2: raise TransformError("T03")
        rot = d[0]; t = bytearray(d[1:]); tab = self._irot_tab(rot)
        for i in range(2, len(t), 5): t[i] = tab[t[i]]
        return bytes(t)
    def t04(self, d):
        if not d: return b''
        r = self.rep & 0xFF
        if r == 0: return d
        tab = self._t04_tab
        if tab is None: tab = bytes((i * r) & 0xFF for i in range(256)); self._t04_tab = tab
        n = len(d); out = bytearray(n)
        for i in range(n): out[i] = (d[i] - tab[i & 0xFF]) & 0xFF
        return bytes(out)
    def r04(self, d):
        if not d: return b''
        r = self.rep & 0xFF
        if r == 0: return d
        tab = self._t04_tab
        if tab is None: tab = bytes((i * r) & 0xFF for i in range(256)); self._t04_tab = tab
        n = len(d); out = bytearray(n)
        for i in range(n): out[i] = (d[i] + tab[i & 0xFF]) & 0xFF
        return bytes(out)
    def t05(self, d, s=3):
        if not d: return b''
        return d.translate(self._rot_tab(s))
    def r05(self, d, s=3):
        if not d: return b''
        return d.translate(self._irot_tab(s))
    def _perm_tab(self, sd=42):
        if self._t06_tab is None:
            random.seed(sd); sub = list(range(256)); random.shuffle(sub)
            self._t06_tab = bytes(sub); inv = bytearray(256)
            for i in range(256): inv[sub[i]] = i
            self._t06_inv = bytes(inv)
        return self._t06_tab
    def t06(self, d, sd=42):
        if not d: return b''
        return d.translate(self._perm_tab(sd))
    def r06(self, d, sd=42):
        if not d: return b''
        self._perm_tab(sd); return d.translate(self._t06_inv)
    def t07(self, d):
        if not d: return b'\x00'
        L = len(d); p = nearest_prime(L % 256) & 0xFF
        sh = L % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 7 + 13) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ pr[i % len(pr)] ^ (i & 0xFF) ^ r) & 0xFF
        return bytes(out)
    def r07(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("a7 empty")
        L = len(d); p = nearest_prime(L % 256) & 0xFF
        sh = L % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 7 + 13) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ pr[i % len(pr)] ^ (i & 0xFF) ^ r) & 0xFF
        return bytes(out)
    def t08(self, d):
        if not d: return b'\x00'
        L = len(d); p = nearest_prime((L * 3 + 7) % 256) & 0xFF
        sh = (L * 5) % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 11 + 5) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ pr[i % len(pr)] ^ r) & 0xFF
        return bytes(out)
    def r08(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("a8 empty")
        L = len(d); p = nearest_prime((L * 3 + 7) % 256) & 0xFF
        sh = (L * 5) % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 11 + 5) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ pr[i % len(pr)] ^ r) & 0xFF
        return bytes(out)
    def t09(self, d):
        if not d: return b'\x00'
        L = len(d); p = nearest_prime((L * 13 + 3) % 256) & 0xFF
        sd = self._seed(L % len(self.seeds), L)
        sh = (L * 7) % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 17 + 1) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ sd ^ pr[i % len(pr)] ^ (i & 0xFF) ^ r) & 0xFF
        return bytes(out)
    def r09(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("a9 empty")
        L = len(d); p = nearest_prime((L * 13 + 3) % 256) & 0xFF
        sd = self._seed(L % len(self.seeds), L)
        sh = (L * 7) % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        r = (L * 17 + 1) % 256 or 1; out = bytearray(L)
        for i in range(L): out[i] = (d[i] ^ p ^ sd ^ pr[i % len(pr)] ^ (i & 0xFF) ^ r) & 0xFF
        return bytes(out)
    def t10(self, d):
        if not d: return b'\x00'
        cnt = sum(1 for i in range(len(d)-1) if d[i:i+2] == b'X1')
        n = (((cnt*2)+1)//3)*3 % 256; t = bytearray(d)
        for i in range(len(t)): t[i] ^= n
        return bytes([n]) + bytes(t)
    def r10(self, d):
        if not d: raise TransformError("T10")
        n = d[0]; t = bytearray(d[1:])
        for i in range(len(t)): t[i] ^= n
        return bytes(t)
    def t11(self, d):
        if not d: return b''
        L = len(d); m = self._t11_cache.get(L)
        if m is None:
            fibs = self.fib; lf = len(fibs)
            m = bytes(((fibs[(i+L) % lf] % 256) ^ ((i*13 + L*17) & 0xFF)) & 0xFF for i in range(L))
            self._t11_cache[L] = m
        return (int.from_bytes(d, 'big') ^ int.from_bytes(m, 'big')).to_bytes(L, 'big')
    r11 = t11
    def t12(self, d):
        if not d: return b''
        L = len(d); m = self._t12_cache.get(L)
        if m is None:
            fibs = self.fib; lf = len(fibs)
            m = bytes((fibs[i % lf] & 0xFF) for i in range(L)); self._t12_cache[L] = m
        return (int.from_bytes(d, 'big') ^ int.from_bytes(m, 'big')).to_bytes(L, 'big')
    r12 = t12
    def t13(self, d):
        if not d: return b'\x00'
        r = self._reps(d); cv = len(d) % 256
        for _ in range(r): cv = self._np(cv)
        t = bytearray(d); xv = cv
        for i in range(len(t)): t[i] ^= xv
        return bytes([(r-1) % 256]) + bytes(t)
    def r13(self, d):
        if d == b'\x00': return b''
        if len(d) < 2: raise TransformError("T13")
        r = (d[0]+1) % 256
        if r == 0: r = 256
        t = bytearray(d[1:]); cv = len(t) % 256
        for _ in range(r): cv = self._np(cv)
        xv = cv
        for i in range(len(t)): t[i] ^= xv
        return bytes(t)
    def t14(self, d):
        if not d: return b'\x00'
        return d + bytes([sum(d) % 256])
    def r14(self, d):
        if not d: raise TransformError("T14")
        return d[:-1]
    def t15(self, d):
        if not d: return b'\x00'
        t = bytearray(d); pi = len(d) % 256; pv = self._pat(3, pi); xv = pv[0]
        tab = self._add_tab(xv)
        for i in range(0, len(t), 3): t[i] = tab[t[i]]
        return bytes([pi]) + bytes(t)
    def r15(self, d):
        if d == b'\x00': return b''
        if len(d) < 2: raise TransformError("T15")
        pi = d[0]; t = bytearray(d[1:]); pv = self._pat(3, pi); xv = pv[0]
        tab = self._sub_tab(xv)
        for i in range(0, len(t), 3): t[i] = tab[t[i]]
        return bytes(t)
    def t16(self, d):
        if not d: return b''
        xv = (len(d)*7 + 13) % 256
        return d.translate(self._xor_table(xv))
    r16 = t16
    def t17(self, d):
        if not d: return b''
        return self._xor_pattern(d, b'\x24\x3f\x6a\x88')
    r17 = t17
    def _c18(self, d):
        if not d: return b''
        L = len(d); m = self._c18_cache.get(L)
        if m is None:
            decimal.getcontext().prec = 60; pi = decimal.Decimal(self.PI_S)
            s = str((pi*pi)/decimal.Decimal(6)).replace('.', '')[:max(10, L//2+5)]
            m = bytes(int(s[i:i+2]) % 256 for i in range(0, len(s), 2)); self._c18_cache[L] = m
        ml = len(m); return bytes(d[i] ^ m[i % ml] for i in range(L))
    def _c19(self, d):
        if not d: return b''
        L = len(d); m = self._c19_cache.get(L)
        if m is None:
            decimal.getcontext().prec = 60; e = decimal.Decimal(1).exp()
            s = str(decimal.Decimal(1)/e).replace('.', '')[:max(10, L//2+5)]
            m = bytes(int(s[i:i+2]) % 256 for i in range(0, len(s), 2)); self._c19_cache[L] = m
        ml = len(m); return bytes(d[i] ^ m[i % ml] for i in range(L))
    def _c20(self, d):
        if not d: return b''
        L = len(d); m = self._c20_cache.get(L)
        if m is None:
            decimal.getcontext().prec = 60; e = decimal.Decimal(1).exp()
            s = str(decimal.Decimal(5)*e).replace('.', '')[:max(10, L//2+5)]
            m = bytes(int(s[i:i+2]) % 256 for i in range(0, len(s), 2)); self._c20_cache[L] = m
        ml = len(m); return bytes(d[i] ^ m[i % ml] for i in range(L))
    def t18(self, d): return self._c18(d)
    def r18(self, d): return self._c18(d)
    def t19(self, d): return self._c19(d)
    def r19(self, d): return self._c19(d)
    def t20(self, d): return self._c20(d)
    def r20(self, d): return self._c20(d)
    def t21(self, d):
        if not d: return b''
        return d.translate(self._m1_tab)
    def r21(self, d):
        if not d: return b''
        return d.translate(self._p1_tab)
    def t22(self, d): return base64.b64encode(d)
    def r22(self, d):
        try: return base64.b64decode(d, validate=False)
        except Exception as e: raise TransformError(f"b64: {e}")
    def t23(self, d):
        if not d: return b'\x00'
        try: text = d.decode('utf-8')
        except UnicodeDecodeError: return b'\x00' + d
        toks = re.split(r'([A-Za-z0-9_]+)', text); wl = []; wi = {}; ts = []
        for i, tk in enumerate(toks):
            if i % 2 == 1:
                wb = tk.encode('utf-8'); idx = wi.get(wb)
                if idx is None: idx = len(wl); wi[wb] = idx; wl.append(wb)
                ts.append((1, idx))
            else: ts.append((0, tk.encode('utf-8')))
        o = bytearray([1]) + struct.pack('>I', len(wl))
        for wb in wl: o += struct.pack('>I', len(wb)) + wb
        for ty, py in ts:
            if ty == 1: o += b'\x01' + struct.pack('>I', py)
            else: o += b'\x00' + struct.pack('>I', len(py)) + py
        tb = bytes(o)
        try:
            if self.r23(tb) == d: return tb
        except Exception: pass
        return b'\x00' + d
    def r23(self, d):
        if not d: return b''
        flag = d[0]
        if flag == 0: return d[1:]
        if flag != 1: raise TransformError(f"T23 {flag}")
        pos = 1; nw = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4
        wl = []
        for _ in range(nw):
            wl_len = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4
            wl.append(d[pos:pos+wl_len]); pos += wl_len
        o = bytearray()
        while pos < len(d):
            ty = d[pos]; pos += 1
            if ty == 1:
                idx = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4; o += wl[idx]
            elif ty == 0:
                ll = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4; o += d[pos:pos+ll]; pos += ll
            else: raise TransformError(f"T23 tok {ty}")
        return bytes(o)
    def t24(self, d): return self.t23(d)
    def r24(self, d): return self.r23(d)
    def _split(self, text):
        ch = []
        for i, para in enumerate(re.split(r'(\n\n)', text)):
            if i % 2 == 1: ch.append(para); continue
            for j, line in enumerate(re.split(r'(\n)', para)):
                if j % 2 == 1: ch.append(line); continue
                for k, sent in enumerate(re.split(r'([.!?]+)', line)):
                    if k % 2 == 1: ch.append(sent); continue
                    ch.extend(re.split(r'(\s+|\b)', sent))
        return ch
    def _dt(self, d, ib=3):
        try: text = d.decode('utf-8')
        except Exception: return b'\x00' + d
        chunks = self._split(text); freq = Counter(chunks)
        sc = sorted(freq.keys(), key=lambda x: (-freq[x], -len(x), x))
        ci = {ch: i for i, ch in enumerate(sc)}; ne = len(sc)
        if ib == 2 and ne > 65535: ib = 3
        if ib == 3 and ne > 16777215: ib = 8
        h = bytearray([ib]) + struct.pack('>I', ne)
        for ch in sc:
            cb = ch.encode('utf-8'); h += struct.pack('>I', len(cb)) + cb
        ts = bytearray()
        for ch in chunks:
            idx = ci[ch]
            if ib == 2: ts += struct.pack('>H', idx)
            elif ib == 3: ts += struct.pack('>I', idx)[1:4]
            else: ts += struct.pack('>Q', idx)
        return bytes(h) + bytes(ts)
    def _ddt(self, d):
        if not d: return b''
        if d[0] == 0: return d[1:]
        ib = d[0]
        if ib not in (2, 3, 8): raise TransformError(f"dict ib {ib}")
        pos = 1; ne = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4
        dd = []
        for _ in range(ne):
            cl = struct.unpack('>I', d[pos:pos+4])[0]; pos += 4
            dd.append(d[pos:pos+cl].decode('utf-8')); pos += cl
        toks = []
        while pos < len(d):
            if ib == 2:
                if pos+2 > len(d): break
                idx = struct.unpack('>H', d[pos:pos+2])[0]; pos += 2
            elif ib == 3:
                if pos+3 > len(d): break
                idx = struct.unpack('>I', b'\x00'+d[pos:pos+3])[0]; pos += 3
            else:
                if pos+8 > len(d): break
                idx = struct.unpack('>Q', d[pos:pos+8])[0]; pos += 8
            if idx >= len(dd): raise TransformError(f"dict idx {idx}")
            toks.append(dd[idx])
        return ''.join(toks).encode('utf-8')
    def t25(self, d): return self._dt(d, 3)
    def r25(self, d): return self._ddt(d)
    def t26(self, d):
        if not d: return b''
        L = len(d); ks = self._t26_cache.get(L)
        if ks is None:
            sec = b"PJP_T26"; nb = (L + 1023) // 1024
            ks = b''.join(hashlib.sha256(sec + struct.pack(">Q", bn)).digest() for bn in range(nb))
            self._t26_cache[L] = ks
        return (int.from_bytes(d, 'big') ^ int.from_bytes(ks[:L], 'big')).to_bytes(L, 'big')
    r26 = t26
    def t27(self, d):
        try: text = d.decode('utf-8')
        except UnicodeDecodeError: return b'\x00' + d
        for ch in text:
            if ch not in CH2_6: return b'\x00' + d
        bits = []
        for ch in text:
            v = CH2_6[ch]
            for i in range(5, -1, -1): bits.append((v>>i)&1)
        pad = (8 - len(bits) % 8) % 8; bits.extend([0]*pad)
        o = bytearray()
        for i in range(0, len(bits), 8):
            b = 0
            for j in range(8): b = (b<<1)|bits[i+j]
            o.append(b)
        return b'\x01' + struct.pack('<I', len(text)) + bytes(o)
    def r27(self, d):
        if len(d) < 1: raise TransformError("T27")
        flag = d[0]
        if flag == 0: return d[1:]
        if flag != 1: raise TransformError(f"T27 {flag}")
        p = d[1:]
        if len(p) < 4: raise TransformError("T27 p")
        nc = struct.unpack('<I', p[:4])[0]; packed = p[4:]
        nb = (nc*6+7)//8
        if len(packed) != nb: raise TransformError("T27 mm")
        pb = (8 - (nc*6) % 8) % 8
        if pb > 0 and packed:
            m = (1<<pb)-1
            if packed[-1] & m: raise TransformError("T27 pad")
        bits = []
        for b in packed:
            for i in range(7, -1, -1): bits.append((b>>i)&1)
        chars = []
        for i in range(nc):
            v = 0
            for j in range(6): v = (v<<1)|bits[i*6+j]
            if v >= 64: raise TransformError(f"T27 v {v}")
            chars.append(_6TOCH[v])
        return ''.join(chars).encode('utf-8')
    def t28(self, d):
        if not d: return b'\x00'
        pad = (3 - len(d) % 3) % 3; p = d + b'\x00'*pad; o = bytearray([pad])
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); bi = i//3; k = (bi*65537 + 12345) & 0xFFFF
            o.extend(((v-k) % (1<<24)).to_bytes(3, 'little'))
        return bytes(o)
    def r28(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("T28")
        pad = d[0]; p = d[1:]
        if len(p) % 3 != 0: raise TransformError("T28 l")
        o = bytearray()
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); bi = i//3; k = (bi*65537 + 12345) & 0xFFFF
            o.extend(((v+k) % (1<<24)).to_bytes(3, 'little'))
        if pad: o = o[:-pad]
        return bytes(o)
    def _best16(self, d):
        if len(d) < 3: return 0
        pad = (3 - len(d) % 3) % 3; p = d + b'\x00'*pad
        vals = [int.from_bytes(p[i:i+3], 'little') for i in range(0, len(p), 3)]
        bk, bc = 0, float('inf')
        for k in range(65536):
            tr = [(v-k) & 0xFFFFFF for v in vals]; m = sum(tr)//len(tr)
            c = sum(abs(t-m) for t in tr)
            if c < bc: bc = c; bk = k
            if c == 0: break
        return bk
    def t29(self, d):
        if not d: return b'\x00'
        k = self._best16(d); pad = (3 - len(d) % 3) % 3; p = d + b'\x00'*pad
        o = bytearray([pad]) + k.to_bytes(2, 'little')
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); o.extend(((v-k) % (1<<24)).to_bytes(3, 'little'))
        return bytes(o)
    def r29(self, d):
        if d == b'\x00': return b''
        if len(d) < 3: raise TransformError("T29")
        pad = d[0]; k = int.from_bytes(d[1:3], 'little'); p = d[3:]
        if len(p) % 3 != 0: raise TransformError("T29 l")
        o = bytearray()
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); o.extend(((v+k) % (1<<24)).to_bytes(3, 'little'))
        if pad: o = o[:-pad]
        return bytes(o)
    def t30(self, d):
        if not d: return b'\x00'
        pad = (3 - len(d) % 3) % 3; p = d + b'\x00'*pad
        vals = [int.from_bytes(p[i:i+3], 'little') for i in range(0, len(p), 3)]
        mean = sum(vals)//len(vals); sv = sorted(vals); med = sv[len(sv)//2]
        cands = set()
        for b in [mean, med]:
            for o in [0,1,-1,10,-10,100,-100,1000,-1000]: cands.add((b+o) % (1<<24))
        rng = random.Random(42)
        for _ in range(10): cands.add(rng.randint(0, (1<<24)-1))
        bk, bc = 0, float('inf')
        for k in cands:
            tr = [(v-k) & 0xFFFFFF for v in vals]; m = sum(tr)//len(tr)
            c = sum(abs(t-m) for t in tr)
            if c < bc: bc = c; bk = k
        o = bytearray([pad]) + bk.to_bytes(3, 'little')
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); o.extend(((v-bk) % (1<<24)).to_bytes(3, 'little'))
        return bytes(o)
    def r30(self, d):
        if d == b'\x00': return b''
        if len(d) < 4: raise TransformError("T30")
        pad = d[0]; k = int.from_bytes(d[1:4], 'little'); p = d[4:]
        if len(p) % 3 != 0: raise TransformError("T30 l")
        o = bytearray()
        for i in range(0, len(p), 3):
            v = int.from_bytes(p[i:i+3], 'little'); o.extend(((v+k) % (1<<24)).to_bytes(3, 'little'))
        if pad: o = o[:-pad]
        return bytes(o)
    def t31(self, d): return d
    r31 = t31
    def t32(self, d): return d
    r32 = t32

    def _t33(self, d):
        if not d: return b'\x00'
        bits = []
        for b in d:
            for i in range(7, -1, -1): bits.append((b >> i) & 1)
        encoded = None
        try:
            encoded = self._cb(bits)
            if self._db(encoded) != bits: encoded = None
        except Exception: encoded = None
        raw = b'\x00' + d
        if encoded is None or len(encoded) + 1 >= len(raw): return raw
        return b'\x01' + encoded
    def _r33(self, d):
        if not d: return b''
        mode = d[0]; body = d[1:]
        if mode == 0x00: return body
        if mode != 0x01: raise TransformError(f"a33 mode {mode}")
        bits = self._db(body)
        if not bits: return b''
        o = bytearray()
        for i in range(0, len(bits), 8):
            v = 0; chunk = bits[i:i+8]
            for j, bit in enumerate(chunk): v = (v << 1) | bit
            v <<= (8 - len(chunk)); o.append(v)
        return bytes(o)
    def _cb(self, bits):
        obl = len(bits)
        if obl == 0: return b'\x00'*9
        cur = bits[:]; pl = obl; pc = 0
        while pc < 255:
            pad = (4 - len(cur) % 4) % 4; p = cur + [0]*pad
            nc = len(p)//4; enc = []
            for i in range(nc):
                nib = (p[i*4]<<3)|(p[i*4+1]<<2)|(p[i*4+2]<<1)|p[i*4+3]
                L, cw = _CD_CODE[nib]
                for b in range(L-1,-1,-1): enc.append((cw>>b)&1)
            if len(enc) < pl: cur = enc; pl = len(enc); pc += 1
            else: break
        cbl = len(cur)
        hdr = struct.pack('>I', obl) + bytes([pc]) + struct.pack('>I', cbl)
        pad = (8 - len(cur) % 8) % 8; cur += [0]*pad
        o = bytearray()
        for i in range(0, len(cur), 8):
            v = 0
            for j in range(8): v = (v<<1)|cur[i+j]
            o.append(v)
        return hdr + bytes(o)
    def _db(self, d):
        if len(d) < 9: raise TransformError("Diap")
        obl = struct.unpack('>I', d[:4])[0]; pc = d[4]
        cbl = struct.unpack('>I', d[5:9])[0]; pay = d[9:]
        bits = []
        for b in pay:
            for i in range(7,-1,-1): bits.append((b>>i)&1)
        if len(bits) < cbl: raise TransformError("Diap p")
        cur = bits[:cbl]
        if pc == 0: return cur[:obl]
        for _ in range(pc):
            pos = 0; nb = len(cur); dn = []
            while pos < nb:
                m = False
                for L in range(2, 10):
                    if pos+L > nb: continue
                    cw = 0
                    for k in range(L): cw = (cw<<1)|cur[pos+k]
                    if (L, cw) in _CD_DEC: dn.append(_CD_DEC[(L, cw)]); pos += L; m = True; break
                if not m: raise TransformError("Diap cw")
            nb2 = []
            for nib in dn:
                for j in range(3,-1,-1): nb2.append((nib>>j)&1)
            cur = nb2
        if len(cur) < obl: raise TransformError("Diap s")
        return cur[:obl]
    def _t34(self, d):
        if not d: return struct.pack('>I', 0)
        MX = 43; bits = []; i = 0; n = len(d)
        while i < n:
            cl = min(MX, n-i); ch = d[i:i+cl]
            f = ch[0]; same = all(b == f for b in ch)
            if same: self._bits(bits, 1, 1); self._bits(bits, f, 8); self._bits(bits, cl-1, 6)
            else:
                self._bits(bits, 0, 1); self._bits(bits, cl, 6)
                for b in ch: self._bits(bits, b, 8)
            i += cl
        pad = (8 - len(bits) % 8) % 8; self._bits(bits, 0, pad)
        o = bytearray()
        for j in range(0, len(bits), 8):
            b = 0
            for k in range(8): b = (b<<1)|bits[j+k]
            o.append(b)
        return struct.pack('>I', len(d)) + bytes(o)
    def _r34(self, d):
        if not d: return b''
        if len(d) < 4: raise TransformError("BlkRun")
        ol = struct.unpack('>I', d[:4])[0]; p = d[4:]
        bits = []
        for b in p:
            for i in range(7,-1,-1): bits.append((b>>i)&1)
        pos = 0; nb = len(bits); o = bytearray()
        while pos < nb and len(o) < ol:
            if pos+1 > nb: break
            flag = self._rd(bits, pos, 1); pos += 1
            if flag == 1:
                if pos+14 > nb: raise TransformError("BlkRun t")
                bv = self._rd(bits, pos, 8); pos += 8
                cm = self._rd(bits, pos, 6); pos += 6
                rl = min(cm+1, ol-len(o)); o.extend([bv]*rl)
            else:
                if pos+6 > nb: raise TransformError("BlkRun l")
                cl = self._rd(bits, pos, 6); pos += 6
                if cl == 0: break
                if pos+cl*8 > nb: raise TransformError("BlkRun b")
                for _ in range(cl): o.append(self._rd(bits, pos, 8)); pos += 8
        return bytes(o[:ol])
    def t35(self, d):
        if not d: return b'\x00'
        L = len(d); key = b"A35|" + struct.pack('>Q', L)
        fwd, _ = self._sbox_perm(key); out = bytearray(L)
        for i in range(L): out[i] = fwd[d[i]] ^ ((i * 0x37 + L) & 0xFF)
        return bytes(out)
    def r35(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("a35 empty")
        L = len(d); key = b"A35|" + struct.pack('>Q', L)
        _, inv = self._sbox_perm(key); out = bytearray(L)
        for i in range(L): out[i] = inv[d[i] ^ ((i * 0x37 + L) & 0xFF)]
        return bytes(out)
    def t36(self, d):
        if not d: return b'\x00'
        L = len(d); key = b"A36|" + struct.pack('>Q', L)
        fwd, _ = self._sbox_perm(key); p = nearest_prime((L * 3 + 5) % 256) & 0xFF
        out = bytearray(L)
        for i in range(L): out[i] = fwd[d[i]] ^ p ^ ((i * 0x1D + 0x9E) & 0xFF)
        return bytes(out)
    def r36(self, d):
        if d == b'\x00': return b''
        if not d: raise TransformError("a36 empty")
        L = len(d); key = b"A36|" + struct.pack('>Q', L)
        _, inv = self._sbox_perm(key); p = nearest_prime((L * 3 + 5) % 256) & 0xFF
        out = bytearray(L)
        for i in range(L): out[i] = inv[d[i] ^ p ^ ((i * 0x1D + 0x9E) & 0xFF)]
        return bytes(out)
    def t37(self, d):
        if not d: return b'\x00'
        L = len(d); BS = 1024; out = bytearray(); out.extend(L.to_bytes(4, 'big'))
        for bi in range((L + BS - 1) // BS):
            s = bi * BS; e = min(s + BS, L); ch = d[s:e]
            key = b"A37|" + struct.pack('>Q', L) + struct.pack('>I', bi)
            fwd, _ = self._sbox_perm(key); blk = bytearray(len(ch))
            for i, b in enumerate(ch): blk[i] = fwd[b] ^ ((i * 0x53 + bi * 0x11) & 0xFF)
            out.extend(blk)
        return bytes(out)
    def r37(self, d):
        if d == b'\x00': return b''
        if len(d) < 4: raise TransformError("a37 short")
        L = int.from_bytes(d[:4], 'big'); body = d[4:]; BS = 1024; out = bytearray()
        for bi in range((L + BS - 1) // BS):
            s = bi * BS; e = min(s + BS, L); ch = body[s:e]
            key = b"A37|" + struct.pack('>Q', L) + struct.pack('>I', bi)
            _, inv = self._sbox_perm(key)
            for i, b in enumerate(ch): out.append(inv[b ^ ((i * 0x53 + bi * 0x11) & 0xFF)])
        return bytes(out[:L])
    def _t38(self, d):
        BS = 1024; tb = (len(d) + BS - 1) // BS
        o = bytearray(b'\x00' + struct.pack('>I', len(d)))
        for bi in range(tb):
            s = bi * BS; e = min(s + BS, len(d)); blk_len = e - s
            ch = d[s:e] + b'\x00' * (BS - blk_len)
            n = ((len(d) * 7 + bi * 13 + 1) & 0xFFFF) | 1
            e_ = pow(n, 16777216, 257) | 1; e200 = pow(e_, 200, 257)
            t = bytearray(ch)
            for i in range(BS): t[i] = (pow(t[i] + 1, e200, 257) - 1) & 0xFF
            tb_bytes = bytes(t); c = self.cback(tb_bytes); ck = self._blk_check(tb_bytes)
            o += bytes([n & 0xFF, (n >> 8) & 0xFF,
                        (len(c) >> 8) & 0xFF, len(c) & 0xFF,
                        (blk_len >> 8) & 0xFF, blk_len & 0xFF,
                        (ck >> 8) & 0xFF, ck & 0xFF])
            o += c
        return bytes(o)
    def _r38(self, d):
        if len(d) < 5: raise TransformError("FLT28 short")
        if d[0] != 0: raise TransformError("FLT28 magic")
        ol = int.from_bytes(d[1:5], 'big'); p = d[5:]; pos = 0; dec = bytearray()
        while pos < len(p):
            if pos + 8 > len(p): raise TransformError("FLT28 hdr")
            n = p[pos] | (p[pos + 1] << 8); cl = (p[pos + 2] << 8) | p[pos + 3]
            blk_len = (p[pos + 4] << 8) | p[pos + 5]; ck = (p[pos + 6] << 8) | p[pos + 7]
            pos += 8
            if pos + cl > len(p): raise TransformError("FLT28 body")
            cb = p[pos:pos + cl]; pos += cl
            b = self.dback(cb)
            if b is None: raise TransformError("FLT28 decode")
            if len(b) != 1024: raise TransformError(f"FLT28 blk len {len(b)}")
            if self._blk_check(b) != ck: raise TransformError("FLT28 checksum")
            n |= 1; e_ = pow(n, 16777216, 257) | 1; e200 = pow(e_, 200, 257)
            inv = mod_inv(e200, 256)
            if inv is None: raise TransformError(f"FLT28 {e200}")
            t = bytearray(b)
            for i in range(len(t)): t[i] = (pow(t[i] + 1, inv, 257) - 1) & 0xFF
            if blk_len > len(t): raise TransformError("FLT28 blk_len")
            dec.extend(t[:blk_len])
        if len(dec) < ol: raise TransformError(f"FLT28 short {len(dec)}<{ol}")
        return bytes(dec[:ol])
    def _t39(self, d):
        BS = 32; tb = (len(d) + BS - 1) // BS
        o = bytearray(b'\x00' + struct.pack('>I', len(d)))
        for bi in range(tb):
            s = bi * BS; e = min(s + BS, len(d)); blk_len = e - s
            ch = d[s:e] + b'\x00' * (BS - blk_len)
            n = ((len(d) * 7 + bi * 13 + 1) & 0xFFFF) | 1
            c = self.cback(bytes(ch)); ck = self._blk_check(bytes(ch))
            o += bytes([n & 0xFF, (n >> 8) & 0xFF,
                        (len(c) >> 8) & 0xFF, len(c) & 0xFF,
                        (blk_len >> 8) & 0xFF, blk_len & 0xFF,
                        (ck >> 8) & 0xFF, ck & 0xFF])
            o += c
        return bytes(o)
    def _r39(self, d):
        if len(d) < 5: raise TransformError("FLT29 short")
        if d[0] != 0: raise TransformError("FLT29 magic")
        ol = int.from_bytes(d[1:5], 'big'); p = d[5:]; pos = 0; dec = bytearray()
        while pos < len(p):
            if pos + 8 > len(p): raise TransformError("FLT29 hdr")
            n = p[pos] | (p[pos + 1] << 8); cl = (p[pos + 2] << 8) | p[pos + 3]
            blk_len = (p[pos + 4] << 8) | p[pos + 5]; ck = (p[pos + 6] << 8) | p[pos + 7]
            pos += 8
            if pos + cl > len(p): raise TransformError("FLT29 body")
            cb = p[pos:pos + cl]; pos += cl
            b = self.dback(cb)
            if b is None: raise TransformError("FLT29 decode")
            if len(b) != 32: raise TransformError(f"FLT29 blk len {len(b)}")
            if self._blk_check(b) != ck: raise TransformError("FLT29 checksum")
            if blk_len > len(b): raise TransformError("FLT29 blk_len")
            dec.extend(b[:blk_len])
        if len(dec) < ol: raise TransformError(f"FLT29 short {len(dec)}<{ol}")
        return bytes(dec[:ol])
    def _t40(self, d):
        BS = 33; tb = (len(d) + BS - 1) // BS
        o = bytearray(b'\x00' + struct.pack('>I', len(d)))
        for bi in range(tb):
            s = bi * BS; e = min(s + BS, len(d)); blk_len = e - s
            ch = d[s:e] + b'\x00' * (BS - blk_len)
            h = hashlib.sha256(ch + bytes([bi & 0xFF, (len(d) >> 8) & 0xFF, len(d) & 0xFF])).digest()
            enc = bytes([32]) + h; c = self.cback(ch)
            o += enc + bytes([(len(c) >> 8) & 0xFF, len(c) & 0xFF])
            o += bytes([(blk_len >> 8) & 0xFF, blk_len & 0xFF]); o += c
        return bytes(o)
    def _r40(self, d):
        if len(d) < 5: raise TransformError("FLT30 short")
        if d[0] != 0: raise TransformError("FLT30 magic")
        ol = int.from_bytes(d[1:5], 'big'); p = d[5:]; pos = 0; dec = bytearray(); bi = 0
        while pos < len(p):
            if pos >= len(p): raise TransformError("FLT30 eof")
            Ln = p[pos]; pos += 1
            if Ln != 32 or pos + Ln > len(p): raise TransformError("FLT30 n")
            stored_h = p[pos:pos + Ln]; pos += Ln
            if pos + 4 > len(p): raise TransformError("FLT30 hdr")
            cl = (p[pos] << 8) | p[pos + 1]; pos += 2
            blk_len = (p[pos] << 8) | p[pos + 1]; pos += 2
            if pos + cl > len(p): raise TransformError("FLT30 body")
            cb = p[pos:pos + cl]; pos += cl
            b = self.dback(cb)
            if b is None: raise TransformError("FLT30 decode")
            expected_h = hashlib.sha256(b + bytes([bi & 0xFF, (ol >> 8) & 0xFF, ol & 0xFF])).digest()
            if expected_h != stored_h: raise TransformError("FLT30 checksum")
            if blk_len > len(b): raise TransformError("FLT30 blk_len")
            dec.extend(b[:blk_len]); bi += 1
        if len(dec) < ol: raise TransformError(f"FLT30 short {len(dec)}<{ol}")
        return bytes(dec[:ol])
    def t41(self, d):
        if not d: return b''
        t = bytearray(d); m = bytes([0x27, 0x03])
        for i in range(min(len(t), 8)): t[i] ^= m[i % 2]
        return bytes(t)
    r41 = t41
    def t42(self, d):
        if not d: return b''
        return self._xor_pattern(d, b'\x27\x03')
    r42 = t42
    def t43(self, d):
        if not d: return b''
        return self._xor_pattern(d, b'\x10\x00\x00')
    r43 = t43
    def t44(self, d):
        if not d: return b''
        return base64.b64encode(d)
    def r44(self, d):
        if not d: return b''
        try: return base64.b64decode(d, validate=False)
        except Exception as e: raise TransformError(f"b64-44 {e}")
    @staticmethod
    def _hcl(freq):
        hp = [(f, i, i) for i, f in enumerate(freq) if f > 0]
        if not hp: return [0]*len(freq)
        if len(hp) == 1:
            L = [0]*len(freq); L[hp[0][2]] = 1; return L
        heapq.heapify(hp); nid = len(freq)
        while len(hp) > 1:
            f1, _, n1 = heapq.heappop(hp); f2, _, n2 = heapq.heappop(hp)
            heapq.heappush(hp, (f1+f2, nid, (n1, n2))); nid += 1
        L = [0]*len(freq)
        def tr(n, d):
            if isinstance(n, int): L[n] = d
            else: tr(n[0], d+1); tr(n[1], d+1)
        tr(hp[0][2], 0); return L
    @staticmethod
    def _hcc(L):
        sy = sorted(range(len(L)), key=lambda s: (L[s], s))
        c = {}; co = 0; pl = 0; first = True
        for s in sy:
            cl = L[s]
            if cl == 0: continue
            if first: pl = cl; first = False
            elif cl != pl: co <<= (cl-pl); pl = cl
            c[s] = (co, cl); co += 1
        return c
    def t45(self, d):
        if not d: return b'\x02'
        freq = [0]*256
        for b in d: freq[b] += 1
        cl = self._hcl(freq)
        if max(cl) > self.HUFF_MAX_LEN: return b'\x00' + struct.pack('>I', len(d)) + d
        codes = self._hcc(cl)
        hdr = bytearray(len(d).to_bytes(4, 'big')); hdr.extend(cl)
        acc = 0; nbits = 0; o = bytearray()
        for b in d:
            c, n = codes[b]; acc = (acc << n) | c; nbits += n
            while nbits >= 8: nbits -= 8; o.append((acc >> nbits) & 0xFF)
        if nbits: o.append((acc << (8 - nbits)) & 0xFF)
        return b'\x01' + bytes(hdr) + bytes(o)
    def r45(self, d):
        if not d: raise TransformError("Huff empty")
        mode = d[0]; body = d[1:]
        if mode == 0x02: return b''
        if mode == 0x00:
            if len(body) < 4: raise TransformError("Huff raw short")
            ol = struct.unpack('>I', body[:4])[0]
            if 4 + ol > len(body): raise TransformError("Huff raw len")
            return body[4:4+ol]
        if mode != 0x01: raise TransformError(f"Huff mode {mode}")
        if len(body) < 260: raise TransformError("Huff hdr")
        ol = int.from_bytes(body[:4], 'big'); cl = list(body[4:260]); p = body[260:]
        if ol == 0: return b''
        if max(cl) > self.HUFF_MAX_LEN: raise TransformError("Huff l")
        code_to = {}
        sy = sorted(range(256), key=lambda s: (cl[s], s))
        c = 0; pl = 0; first = True
        for s in sy:
            L = cl[s]
            if L == 0: continue
            if first: pl = L; first = False
            elif L != pl: c <<= (L-pl); pl = L
            code_to[(L, c)] = s; c += 1
        mx = max(cl) if any(cl) else 0
        buf = 0; nbuf = 0; pos = 0; o = bytearray()
        while len(o) < ol:
            while nbuf < mx and pos < len(p):
                buf = (buf << 8) | p[pos]; nbuf += 8; pos += 1
            if nbuf == 0: break
            f = False
            for L in range(1, min(mx, nbuf) + 1):
                v = (buf >> (nbuf - L)) & ((1 << L) - 1)
                if (L, v) in code_to:
                    o.append(code_to[(L, v)]); nbuf -= L; f = True; break
            if not f: raise TransformError(f"Huff {pos}")
        if len(o) != ol: raise TransformError(f"Huff {len(o)}!={ol}")
        return bytes(o)
    def t46(self, d):
        if not d: return b''
        return self._xor_pattern(d, bytes(self.mask46))
    r46 = t46
    def t47(self, d):
        if not d: return b''
        return self._xor_pattern(d, self.pattern47)
    r47 = t47
    def t48(self, d):
        if not d: return b''
        pat = (0x9E3779B97F4A7C15).to_bytes(8, 'big')
        return self._xor_pattern(d, pat)
    r48 = t48
    def t49(self, d):
        if not d: return b''
        s = ((len(d) * 0x9E3779B1) ^ 0xDEADBEEF) & 0xFFFFFFFF
        out = bytearray(len(d))
        for i in range(len(d)):
            s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
            out[i] = d[i] ^ ((s >> 16) & 0xFF)
        return bytes(out)
    r49 = t49
    def t50(self, d):
        if not d: return b''
        out = bytearray(d); fb = self.fib; L = len(d)
        for i in range(L): out[i] ^= fb[i % len(fb)] & 0xFF
        return bytes(out)
    r50 = t50
    def t51(self, d):
        if not d: return b''
        return bytes(d[::-1])
    r51 = t51
    def t52(self, d):
        if not d: return b''
        return bytes(d[i] ^ ((i * 0x37 + 0x5A) & 0xFF) for i in range(len(d)))
    r52 = t52
    def t53(self, d):
        if not d: return b''
        L = len(d); sh = L % len(self.PI); pr = self.PI[sh:] + self.PI[:sh]
        out = bytearray(L)
        for i in range(L): out[i] = d[i] ^ pr[i % len(pr)]
        return bytes(out)
    r53 = t53
    def t54(self, d):
        if not d: return b''
        out = bytearray(len(d))
        for i in range(len(d)): out[i] = (d[i] + ((i * 0x1B + 0x2F) & 0xFF)) & 0xFF
        return bytes(out)
    def r54(self, d):
        if not d: return b''
        out = bytearray(len(d))
        for i in range(len(d)): out[i] = (d[i] - ((i * 0x1B + 0x2F) & 0xFF)) & 0xFF
        return bytes(out)
    def t55(self, d):
        if not d: return b''
        out = bytearray(d); L = len(d); P = PRIMES
        for i in range(L): out[i] ^= P[i % len(P)]
        return bytes(out)
    r55 = t55
    def t56(self, d):
        if not d: return b''
        n = len(d); o = bytearray(d); w = 8
        for i in range(0, n, w):
            chunk = d[i:i + w]; o[i:i + len(chunk)] = chunk[::-1]
        return bytes(o)
    r56 = t56
    def t59(self, d):
        if not d: return b''
        ri = self.ref_idx; out = bytearray(); last = 0
        for m in _TOK_RE.finditer(d):
            if m.start() > last:
                chunk = d[last:m.start()]; out.append(0); _emit_varint(out, len(chunk)); out += chunk
            tok = m.group(0); low = tok.lower(); i = ri.get(low)
            if i is not None:
                if tok == low: code = (i << 2) | 0
                elif tok == low.capitalize(): code = (i << 2) | 1
                elif tok == low.upper(): code = (i << 2) | 2
                else: code = None
                if code is not None:
                    _emit_varint(out, code + 1); last = m.end(); continue
            out.append(0); _emit_varint(out, len(tok)); out += tok
            last = m.end()
        if last < len(d):
            chunk = d[last:]; out.append(0); _emit_varint(out, len(chunk)); out += chunk
        return bytes(out)
    def r59(self, blob):
        rb = self.ref_bytes; rcap = self.ref_bytes_cap; rup = self.ref_bytes_up
        out = bytearray(); pos = 0; n = len(blob)
        while pos < n:
            code, pos = _read_varint(blob, pos)
            if code == 0:
                ln, pos = _read_varint(blob, pos); out += blob[pos:pos+ln]; pos += ln
            else:
                x = code - 1; i = x >> 2; c = x & 3
                if i >= len(rb): raise TransformError(f"t59 id {i}")
                if c == 0: out += rb[i]
                elif c == 1: out += rcap[i]
                elif c == 2: out += rup[i]
                else: raise TransformError("t59 case 3")
        return bytes(out)
    def _cdd_masks(self, n4):
        c = self._cdd_cache.get(n4)
        if c is None:
            mid, key = cdd_derive(n4); masks = bytes(cdd_mask(i, mid) for i in range(n4))
            c = (mid, key, masks); self._cdd_cache[n4] = c
        return c
    def t_cdd(self, d):
        if not d: return b'\x00'
        L = len(d); n4 = L // 4; tail = bytes(d[n4 * 4:])
        if n4 == 0: return b'\x01' + struct.pack('>I', L) + bytes(d)
        mid, key, masks = self._cdd_masks(n4); t = bytearray(d[:n4 * 4])
        for i in range(n4):
            m = masks[i]
            if m:
                b = i * 4
                t[b] ^= m; t[b+1] ^= m; t[b+2] ^= m; t[b+3] ^= m
        t[mid * 4 + 2] ^= 0x5A
        for i in range(2, n4, 3):
            b = i * 4; v = int.from_bytes(t[b:b+4], 'little')
            v = (v - key) & 0xFFFFFFFF
            t[b:b+4] = v.to_bytes(4, 'little')
        return b'\x02' + bytes(t) + tail
    def r_cdd(self, d):
        if not d: return b''
        mode = d[0]; body = d[1:]
        if mode == 0x00: return b''
        if mode == 0x01:
            if len(body) < 4: raise TransformError("cdd short raw")
            L = struct.unpack('>I', body[:4])[0]
            if 4 + L > len(body): raise TransformError("cdd raw len")
            return body[4:4+L]
        if mode != 0x02: raise TransformError(f"cdd mode {mode}")
        L = len(body); n4 = L // 4; tail = bytes(body[n4 * 4:])
        if n4 == 0: return bytes(body)
        mid, key, masks = self._cdd_masks(n4); t = bytearray(body[:n4 * 4])
        for i in range(2, n4, 3):
            b = i * 4; v = int.from_bytes(t[b:b+4], 'little')
            v = (v + key) & 0xFFFFFFFF
            t[b:b+4] = v.to_bytes(4, 'little')
        t[mid * 4 + 2] ^= 0x5A
        for i in range(n4):
            m = masks[i]
            if m:
                b = i * 4
                t[b] ^= m; t[b+1] ^= m; t[b+2] ^= m; t[b+3] ^= m
        return bytes(t) + tail

    # ── a77–a83 wide-base minus ──────────────────────────────────────────────
    _A77_PERIOD = 3 * 1024; _A78_PERIOD = 3 * 1024
    def _a77_k(self, i):
        base = (1 << 32) - 1; pos = i % self._A77_PERIOD
        k = (base * (pos + 1) * 0x01010101) & 0xFFFFFFFF
        if (pos * 7) % 9 >= 7: k = (k + 7) & 0xFFFFFFFF
        return k or 1
    def _a78_k(self, i):
        base = (1 << 32) - 1; pos = i % self._A78_PERIOD
        k = (base * (pos + 1) * 0x9E3779B9) & 0xFFFFFFFF
        if (pos * 7) % 9 < 7: k = (k + 0) & 0xFFFFFFFF
        else: k = (k + 7) & 0xFFFFFFFF
        if (pos % 7) == 0: k ^= 7
        return k or 1
    def _ks79_u32(self):
        ks = getattr(self, "_ks79_u32_cache", None)
        if ks is None:
            words = []
            for j in range(8):
                v = 0
                for _ in range(100):
                    v = (v + ((1 << 32) - 1) + (j * 7 if (j % 9) < 7 else 0)) & 0xFFFFFFFF
                v = (v * 0x01010101 + 0x9E3779B9) & 0xFFFFFFFF
                words.append(v or 1)
            ks = tuple(words); self._ks79_u32_cache = ks
        return ks
    def t77(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w - self._a77_k(i)) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = self._a77_k(i // 4) & 0xFF; out[i] = (d[i] - k) & 0xFF
        return bytes(out)
    def r77(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w + self._a77_k(i)) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = self._a77_k(i // 4) & 0xFF; out[i] = (d[i] + k) & 0xFF
        return bytes(out)
    def t78(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w - self._a78_k(i)) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = self._a78_k(i // 4) & 0xFF; out[i] = (d[i] - k) & 0xFF
        return bytes(out)
    def r78(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w + self._a78_k(i)) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = self._a78_k(i // 4) & 0xFF; out[i] = (d[i] + k) & 0xFF
        return bytes(out)
    def t79(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; ks = self._ks79_u32(); out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w - ks[i & 7]) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = ks[(i // 4) & 7] & 0xFF; out[i] = (d[i] - k) & 0xFF
        return bytes(out)
    def r79(self, d):
        if not d: return b''
        n = len(d); nw = n // 4; ks = self._ks79_u32(); out = bytearray(d)
        for i in range(nw):
            w = int.from_bytes(d[i*4:i*4+4], 'little')
            out[i*4:i*4+4] = ((w + ks[i & 7]) & 0xFFFFFFFF).to_bytes(4, 'little')
        for i in range(nw * 4, n):
            k = ks[(i // 4) & 7] & 0xFF; out[i] = (d[i] + k) & 0xFF
        return bytes(out)
    def _a80_k(self, i):
        pos = i % self._A80_PERIOD
        k = (self._A80_MASK * (pos + 1) * self._spread_0101) & self._A80_MASK
        if (pos * 7) % 9 >= 7: k = (k + 7) & self._A80_MASK
        return k or 1
    def _a81_k(self, i):
        pos = i % self._A80_PERIOD
        k = (self._A80_MASK * (pos + 1) * self._spread_golden) & self._A80_MASK
        if (pos * 7) % 9 >= 7: k = (k + 7) & self._A80_MASK
        if (pos % 7) == 0: k ^= 7
        return k or 1
    def _a82_ks(self):
        if self._a82_ks_cache is None:
            words = []
            for j in range(8):
                v = 0
                for _ in range(100): v = (v + self._A80_MASK + (j * 7 if (j % 9) < 7 else 0)) & self._A80_MASK
                v = (v ^ (v >> 128)) & self._A80_MASK
                if v == 0: v = 1
                words.append(v)
            self._a82_ks_cache = tuple(words)
        return self._a82_ks_cache
    def _t80_core(self, d, sign):
        if not d: return b''
        n = len(d); BLK = self._A80_BLK; M = self._A80_MASK; nw = n // BLK; out = bytearray(d)
        for i in range(nw):
            s = i * BLK; w = int.from_bytes(d[s:s+BLK], 'little')
            out[s:s+BLK] = ((w + sign * self._a80_k(i)) & M).to_bytes(BLK, 'little')
        for j in range(nw * BLK, n):
            k = self._a80_k(j // BLK) & 0xFF; out[j] = (d[j] + sign * k) & 0xFF
        return bytes(out)
    def t80(self, d): return self._t80_core(d, -1)
    def r80(self, d): return self._t80_core(d, +1)
    def _t81_core(self, d, sign):
        if not d: return b''
        n = len(d); BLK = self._A80_BLK; M = self._A80_MASK; nw = n // BLK; out = bytearray(d)
        for i in range(nw):
            s = i * BLK; w = int.from_bytes(d[s:s+BLK], 'little')
            out[s:s+BLK] = ((w + sign * self._a81_k(i)) & M).to_bytes(BLK, 'little')
        for j in range(nw * BLK, n):
            k = self._a81_k(j // BLK) & 0xFF; out[j] = (d[j] + sign * k) & 0xFF
        return bytes(out)
    def t81(self, d): return self._t81_core(d, -1)
    def r81(self, d): return self._t81_core(d, +1)
    def _t82_core(self, d, sign):
        if not d: return b''
        n = len(d); BLK = self._A80_BLK; M = self._A80_MASK; nw = n // BLK; ks = self._a82_ks(); out = bytearray(d)
        for i in range(nw):
            s = i * BLK; w = int.from_bytes(d[s:s+BLK], 'little')
            out[s:s+BLK] = ((w + sign * ks[i & 7]) & M).to_bytes(BLK, 'little')
        for j in range(nw * BLK, n):
            k = ks[(j // BLK) & 7] & 0xFF; out[j] = (d[j] + sign * k) & 0xFF
        return bytes(out)
    def t82(self, d): return self._t82_core(d, -1)
    def r82(self, d): return self._t82_core(d, +1)
    _A83_PARAMS = ((32,0,1),(32,0,100),(32,1,100),(32,2,100),(32,8,100),(32,16,100),(32,31,1),(32,0,255),
                   (32,8,255),(32,9,127),(64,0,1),(64,0,255),(8192,0,1),(8192,1,100),(8192,4096,1),(8192,8191,1))
    def _t83_apply(self, d, v_bits, x_exp, n_iter):
        wbytes = v_bits // 8
        if wbytes == 0 or not d: return d
        mask = (1 << v_bits) - 1; k_eff = (n_iter * (1 << x_exp)) & mask
        if k_eff == 0: return d
        out = bytearray(d); nw = len(d) // wbytes
        for i in range(nw):
            s = i * wbytes; w = int.from_bytes(d[s:s+wbytes], 'little')
            out[s:s+wbytes] = ((w - k_eff) & mask).to_bytes(wbytes, 'little')
        for j in range(nw * wbytes, len(d)): out[j] = (d[j] - (k_eff & 0xFF)) & 0xFF
        return bytes(out)
    def _r83_apply(self, d, v_bits, x_exp, n_iter):
        wbytes = v_bits // 8
        if wbytes == 0 or not d: return d
        mask = (1 << v_bits) - 1; k_eff = (n_iter * (1 << x_exp)) & mask
        if k_eff == 0: return d
        out = bytearray(d); nw = len(d) // wbytes
        for i in range(nw):
            s = i * wbytes; w = int.from_bytes(d[s:s+wbytes], 'little')
            out[s:s+wbytes] = ((w + k_eff) & mask).to_bytes(wbytes, 'little')
        for j in range(nw * wbytes, len(d)): out[j] = (d[j] + (k_eff & 0xFF)) & 0xFF
        return bytes(out)
    def t83(self, d):
        if not d: return b''
        best_enc = None; best_hdr = None; best_score = float('inf')
        for v, x, n in self._A83_PARAMS:
            try:
                enc = self._t83_apply(d, v, x, n)
                if self._r83_apply(enc, v, x, n) != d: continue
                score = len(self.cback(enc))
                if score < best_score:
                    best_score = score; best_enc = enc; best_hdr = struct.pack('<HHB', v, x, n)
            except Exception: continue
        if best_enc is None: return struct.pack('<HHB', 32, 0, 0) + d
        return best_hdr + best_enc
    def r83(self, d):
        if not d: return b''
        if len(d) < 5: raise TransformError("a83 short")
        v, x, n = struct.unpack('<HHB', d[:5]); body = d[5:]
        if n == 0: return body
        if not (8 <= v <= 8192 and 0 <= x < v and 1 <= n <= 255):
            raise TransformError(f"a83 v={v} x={x} n={n}")
        return self._r83_apply(body, v, x, n)
    def t57(self, d):
        if len(d) < 4:
            pad = 4 - len(d); k = 0
            return bytes([pad]) + k.to_bytes(4, 'little') + d + b'\x00'*pad
        n = len(d); pad = (4 - n % 4) % 4; p = d + b'\x00'*pad
        blocks = [p[i:i+4] for i in range(0, len(p), 4)]
        mc, _ = Counter(blocks).most_common(1)[0]; k = int.from_bytes(mc, 'little')
        o = bytearray()
        for blk in blocks: o.extend((int.from_bytes(blk, 'little') ^ k).to_bytes(4, 'little'))
        return bytes([pad]) + k.to_bytes(4, 'little') + bytes(o)
    def r57(self, d):
        if len(d) < 5: raise TransformError("T57")
        pad = d[0]; k = int.from_bytes(d[1:5], 'little'); p = d[5:]
        if len(p) % 4 != 0: raise TransformError("T57 l")
        o = bytearray()
        for i in range(0, len(p), 4): o.extend((int.from_bytes(p[i:i+4], 'little') ^ k).to_bytes(4, 'little'))
        if pad: o = o[:-pad]
        return bytes(o)
    def t58(self, d):
        if not d: return b'\x00' + (0).to_bytes(8, 'big')
        raw = b'\x00' + len(d).to_bytes(8, 'big') + bytes(d)
        try:
            enc = self._t58_encode(d)
            if enc is None: return raw
            if self._t58_decode(enc) != d: return raw
            if len(enc) >= len(raw): return raw
            return enc
        except Exception: return raw
    def r58(self, d):
        if not d: return b''
        mode = d[0]; body = d[1:]
        if mode == 0x00:
            if len(body) < 8: raise TransformError("a58 raw short")
            L = int.from_bytes(body[:8], 'big')
            if 8 + L > len(body): raise TransformError("a58 raw len")
            return body[8:8+L]
        if mode == 0x58: return self._t58_decode(d)
        raise TransformError(f"a58 mode {mode}")
    def _t58_encode(self, d):
        if not d: return None
        sh = hashlib.sha256(d).digest(); depths = [4, 16, 32, 64]
        bd = depths[sh[0] & 3]; bd_code = {4:0, 16:1, 32:2, 64:3}[bd]
        if bd == 4:
            words = []
            for b in d: words.append((b >> 4) & 0xF); words.append(b & 0xF)
            mask = 0xF; wbytes = 1
        else:
            wbytes = bd // 8; p = d + b'\x00' * ((-len(d)) % wbytes)
            words = [int.from_bytes(p[i:i+wbytes], 'big') for i in range(0, len(p), wbytes)]
            mask = (1 << bd) - 1
        fibs = self.fib or [0, 1]; Lf = len(fibs)
        const = Counter(words).most_common(1)[0][0]
        fib_s = [0] * len(words); lz_s = [0] * len(words); la = {}; n = len(words)
        for i in range(n):
            if i == 0: fib_s[i] = const; lz_s[i] = const
            else:
                fib_s[i] = (words[i-1] + fibs[i % Lf]) & mask
                lz_s[i] = la.get(words[i-1], const); la[words[i-1]] = words[i]
        def pack_words(res):
            rb = bytearray()
            if bd == 4:
                for i in range(0, len(res), 2):
                    v = res[i] << 4
                    if i + 1 < len(res): v |= res[i + 1]
                    rb.append(v)
            elif bd == 16:
                for r in res: rb.append((r >> 8) & 0xFF); rb.append(r & 0xFF)
            elif bd == 32:
                for r in res: rb.extend(r.to_bytes(4, 'big'))
            else:
                for r in res: rb.extend(r.to_bytes(8, 'big'))
            return bytes(rb)
        rbytes = bytearray(); ppb = bytearray(); nb = 0
        for start in range(0, n, self.BLOCK):
            end = min(start + self.BLOCK, n); blk = words[start:end]
            best = None; best_code = 0; best_rb = None
            for code, ps in ((0, [const]*len(blk)), (1, fib_s[start:end]), (2, lz_s[start:end])):
                res = [(blk[i] - ps[i]) & mask for i in range(len(blk))]
                rb = pack_words(res); sc = sum(1 for i in range(1, len(rb)) if rb[i] != rb[i-1])
                if best is None or sc < best: best = sc; best_code = code; best_rb = rb
            rbytes.extend(best_rb); ppb.append(best_code); nb += 1
        freq = [0] * 256
        for b in rbytes: freq[b] += 1
        cl = self._hcl(freq)
        if max(cl) > self.HUFF_MAX_LEN: return None
        codes = self._hcc(cl); bits = []
        for b in rbytes:
            c, ln = codes[b]
            for k in range(ln-1, -1, -1): bits.append((c >> k) & 1)
        bits.extend([0] * ((8 - len(bits) % 8) % 8))
        hf = bytearray()
        for i in range(0, len(bits), 8):
            v = 0
            for j in range(8): v = (v << 1) | bits[i + j]
            hf.append(v)
        km = (b'T58' + len(d).to_bytes(8, 'big') + bytes(cl) + bytes(ppb) + struct.pack('>I', nb))
        sd = hashlib.sha256(km).digest(); st = bytearray(); ctr = 0
        while len(st) < len(hf): st.extend(hashlib.sha256(sd + ctr.to_bytes(8, 'big')).digest()); ctr += 1
        wh = bytes(h ^ s for h, s in zip(hf, st))
        body = bytearray()
        body.append(0x58); body.append(bd_code); body.append(3)
        body.extend(len(d).to_bytes(8, 'big'))
        if bd == 4: body.append(const & 0xFF)
        else: body.extend(const.to_bytes(wbytes, 'big'))
        body.extend(bytes(cl)); body.extend(nb.to_bytes(4, 'big'))
        body.extend(bytes(ppb)); body.extend(wh)
        return bytes(body)
    def _t58_decode(self, d):
        if not d or d[0] != 0x58: raise TransformError("a58 magic")
        pos = 1; bd_code = d[pos]; pos += 1; pc = d[pos]; pos += 1
        ol = int.from_bytes(d[pos:pos+8], 'big'); pos += 8
        if bd_code > 3: raise TransformError("a58 bd")
        depths = [4, 16, 32, 64]; bd = depths[bd_code]; wbytes = 0 if bd == 4 else bd // 8
        if bd == 4: const = d[pos] & 0xF; pos += 1; mask = 0xF
        else: const = int.from_bytes(d[pos:pos+wbytes], 'big'); pos += wbytes; mask = (1 << bd) - 1
        cl = list(d[pos:pos+256]); pos += 256
        nb = int.from_bytes(d[pos:pos+4], 'big'); pos += 4
        ppb = list(d[pos:pos+nb]); pos += nb; hw = d[pos:]
        if ol == 0: return b''
        km = (b'T58' + ol.to_bytes(8, 'big') + bytes(cl) + bytes(ppb) + struct.pack('>I', nb))
        sd = hashlib.sha256(km).digest(); st = bytearray(); ctr = 0
        while len(st) < len(hw): st.extend(hashlib.sha256(sd + ctr.to_bytes(8, 'big')).digest()); ctr += 1
        hf = bytes(h ^ s for h, s in zip(hw, st))
        sy = sorted(range(256), key=lambda s: (cl[s], s))
        ct = {}; c = 0; pl = 0; first = True
        for s in sy:
            L = cl[s]
            if L == 0: continue
            if first: pl = L; first = False
            elif L != pl: c <<= (L - pl); pl = L
            ct[(L, c)] = s; c += 1
        mxl = max(cl) if any(cl) else 0
        bits = []
        for b in hf:
            for i in range(7, -1, -1): bits.append((b >> i) & 1)
        if bd == 4: nw = ol * 2; nrb = (nw + 1) // 2
        else: nw = (ol + wbytes - 1) // wbytes; nrb = nw * wbytes
        rb = bytearray(); bp = 0; nbb = len(bits)
        while len(rb) < nrb and bp < nbb:
            f = False
            for L in range(1, mxl + 1):
                if bp + L > nbb: break
                v = 0
                for j in range(L): v = (v << 1) | bits[bp + j]
                if (L, v) in ct: rb.append(ct[(L, v)]); bp += L; f = True; break
            if not f: raise TransformError("a58 huff stall")
        if len(rb) != nrb: raise TransformError("a58 huff len")
        if bd == 4:
            res = []
            for b in rb: res.append((b >> 4) & 0xF); res.append(b & 0xF)
            res = res[:nw]
        elif bd == 16: res = [int.from_bytes(rb[i:i+2], 'big') for i in range(0, len(rb), 2)]
        elif bd == 32: res = [int.from_bytes(rb[i:i+4], 'big') for i in range(0, len(rb), 4)]
        else: res = [int.from_bytes(rb[i:i+8], 'big') for i in range(0, len(rb), 8)]
        fibs = self.fib or [0, 1]; Lf = len(fibs); words = [0] * nw; la = {}
        for i in range(nw):
            if pc == 3:
                blk = i // self.BLOCK; pcode = ppb[blk] if blk < len(ppb) else 0
                if pcode == 0: p = const
                elif pcode == 1: p = const if i == 0 else (words[i-1] + fibs[i % Lf]) & mask
                else: p = const if i == 0 else la.get(words[i-1], const)
            elif pc == 0: p = const
            elif pc == 1: p = const if i == 0 else (words[i-1] + fibs[i % Lf]) & mask
            else: p = const if i == 0 else la.get(words[i-1], const)
            w = (res[i] + p) & mask; words[i] = w
            if i >= 1: la[words[i-1]] = w
        if bd == 4:
            o = bytearray()
            for i in range(0, nw, 2):
                hi = words[i] & 0xF; lo = words[i+1] & 0xF if i + 1 < nw else 0
                o.append((hi << 4) | lo)
            return bytes(o[:ol])
        o = bytearray()
        for w in words: o.extend(w.to_bytes(wbytes, 'big'))
        return bytes(o[:ol])

    # ── a62 — SELF-CONTAINED quantum transform (100% LOSSLESS) ───────────────
    def t_quantum(self, d):
        """a62 — deterministic XOR mask from structural circuit hash.

        Output format:  >H(QUBITS) + XOR'd data
        * No qiskit dependency (mask is hash-derived, version-stable)
        * QUBITS stored in blob → decode reconstructs the same mask even
          on a different machine / Python / qiskit version.
        * Empty input:  QUBITS=0 marker → decode returns empty.
        """
        if not d:
            return struct.pack('>H', 0)  # empty marker
        nq = self.QUBITS
        mask = quantum_bytes_mask(nq, len(d))
        if len(mask) != len(d):
            return struct.pack('>H', 0) + bytes(d)
        transformed = bytes(a ^ b for a, b in zip(d, mask))
        return struct.pack('>H', nq) + transformed

    def r_quantum(self, d):
        if len(d) < 2:
            raise TransformError("a62 too short")
        nq = int.from_bytes(d[:2], 'big')
        body = d[2:]
        if nq == 0:
            return bytes(body)  # empty marker / fallback
        mask = quantum_bytes_mask(nq, len(body))
        if len(mask) != len(body):
            raise TransformError("a62 mask length mismatch")
        return bytes(a ^ b for a, b in zip(body, mask))

    def t_fib_block(self, d):
        if not d: return b''
        L = len(d); fibs = self.fib; out = bytearray(d)
        for i in range(L): out[i] ^= fibs[(i + L) % len(fibs)] & 0xFF
        return bytes(out)
    r_fib_block = t_fib_block
    def t_prime_gap(self, d):
        if not d: return b''
        gaps = [0] + [PRIMES[i+1] - PRIMES[i] for i in range(len(PRIMES)-1)]
        L = len(d); out = bytearray(d)
        for i in range(L): out[i] ^= gaps[i % len(gaps)] & 0xFF
        return bytes(out)
    r_prime_gap = t_prime_gap
    def t_lcg_mask(self, d):
        if not d: return b''
        seed = (len(d) * 1103515245 + 12345) & 0xFFFFFFFF
        s = seed; mask = bytearray()
        for _ in range(len(d)):
            s = (s * 1103515245 + 12345) & 0xFFFFFFFF
            mask.append((s >> 16) & 0xFF)
        return bytes(a ^ b for a, b in zip(d, mask))
    r_lcg_mask = t_lcg_mask
    def t_sha256_keystream(self, d):
        if not d: return b''
        key = hashlib.sha256(b"PPMD_SHA256_KEY").digest(); ks = bytearray(); ctr = 0
        while len(ks) < len(d): ks += hashlib.sha256(key + ctr.to_bytes(8, 'big')).digest(); ctr += 1
        return bytes(a ^ b for a, b in zip(d, ks[:len(d)]))
    r_sha256_keystream = t_sha256_keystream
    def t_byte_transpose(self, d):
        if not d: return b''
        L = len(d); half = L // 2; out = bytearray(L)
        for i in range(half): out[2*i] = d[i] ^ 0x5A; out[2*i + 1] = d[half+i] ^ 0xA5
        if L % 2: out[-1] = d[-1] ^ 0x3C
        return bytes(out)
    def r_byte_transpose(self, d):
        if not d: return b''
        L = len(d); half = L // 2; out = bytearray(L)
        for i in range(half): out[i] = d[2*i] ^ 0x5A; out[half+i] = d[2*i + 1] ^ 0xA5
        if L % 2: out[-1] = d[-1] ^ 0x3C
        return bytes(out)
    def t_zero_pack(self, d):
        if not d: return b'\x00'
        out = bytearray(); i = 0; n = len(d)
        while i < n:
            if d[i] == 0:
                j = i
                while j < n and d[j] == 0 and (j - i) < 255: j += 1
                out.append(0); out.append(j - i); i = j
            else: out.append(d[i]); i += 1
        return bytes(out)
    def r_zero_pack(self, d):
        if d == b'\x00': return b''
        if not d: return b''
        out = bytearray(); i = 0; n = len(d)
        while i < n:
            if d[i] == 0:
                if i+1 >= n: raise TransformError("zero_pack")
                out.extend(b'\x00' * d[i+1]); i += 2
            else: out.append(d[i]); i += 1
        return bytes(out)
    def t_nibble_swap(self, d):
        if not d: return b''
        out = bytearray(d)
        for i in range(len(out)):
            b = out[i]
            out[i] = (((b << 4) | (b >> 4)) & 0xFF) ^ ((i * 0x37 + 0x9E) & 0xFF)
        return bytes(out)
    def r_nibble_swap(self, d):
        if not d: return b''
        out = bytearray(d)
        for i in range(len(out)):
            b = out[i] ^ ((i * 0x37 + 0x9E) & 0xFF)
            out[i] = ((b << 4) | (b >> 4)) & 0xFF
        return bytes(out)
    def t_delta_xor(self, d):
        if not d: return b''
        out = bytearray(d)
        for i in range(1, len(out)): out[i] ^= d[i-1]
        return bytes(out)
    def r_delta_xor(self, d):
        if not d: return b''
        out = bytearray(d)
        for i in range(1, len(out)): out[i] ^= out[i-1]
        return bytes(out)
    def t_reverse_xor(self, d):
        if not d: return b''
        L = len(d); out = bytearray(L)
        for i in range(L): out[i] = d[L-1-i] ^ ((i * 0x1F + 0x7A) & 0xFF)
        return bytes(out)
    def r_reverse_xor(self, d):
        if not d: return b''
        L = len(d); out = bytearray(L)
        for j in range(L):
            k = L - 1 - j
            out[j] = d[k] ^ ((k * 0x1F + 0x7A) & 0xFF)
        return bytes(out)
    def t_rle_xor(self, d):
        if not d: return b'\x00'
        out = bytearray(); i = 0; n = len(d)
        while i < n:
            v = d[i]; j = i
            while j < n and d[j] == v and (j - i) < 255: j += 1
            run = j - i; out.append(run & 0xFF); out.append(v ^ (run & 0xFF)); i = j
        return bytes(out)
    def r_rle_xor(self, d):
        if d == b'\x00': return b''
        if not d or len(d) % 2: raise TransformError("rle_xor")
        out = bytearray()
        for i in range(0, len(d), 2):
            run = d[i]
            if run == 0: raise TransformError("rle_xor zero run")
            v = d[i+1] ^ run; out.extend([v] * run)
        return bytes(out)
    def t_b64_xor(self, d):
        if not d: return b''
        x = bytes((b ^ 0xAA) & 0xFF for b in d)
        return base64.b64encode(x)
    def r_b64_xor(self, d):
        if not d: return b''
        try: x = base64.b64decode(d, validate=False)
        except Exception as e: raise TransformError(f"b64_xor {e}")
        return bytes((b ^ 0xAA) & 0xFF for b in x)
    def t_bitplane_shuffle(self, d):
        if not d: return b''
        bits = []
        for b in d:
            for i in range(7, -1, -1): bits.append((b>>i)&1)
        bits = bits[::-1]; out = bytearray()
        for i in range(0, len(bits), 8):
            v = 0
            for j in range(8): v = (v<<1)|bits[i+j]
            out.append(v)
        return bytes(out)
    r_bitplane_shuffle = t_bitplane_shuffle
    def t_sha512_keystream(self, d):
        if not d: return b''
        key = hashlib.sha512(b"PPMD_SHA512_KEY").digest(); ks = bytearray(); ctr = 0
        while len(ks) < len(d): ks += hashlib.sha512(key + ctr.to_bytes(8, 'big')).digest(); ctr += 1
        return bytes(a ^ b for a, b in zip(d, ks[:len(d)]))
    r_sha512_keystream = t_sha512_keystream
    def t_mirror_xor(self, d):
        if not d: return b''
        L = len(d); out = bytearray(d)
        for i in range(L):
            out[i] ^= ((i * 0x4D + 0xB3) & 0xFF)
            out[i] ^= ((L - 1 - i) * 0x9E + 0x6B) & 0xFF
        return bytes(out)
    r_mirror_xor = t_mirror_xor

    # ── a256 XOR64 search ────────────────────────────────────────────────────
    def _score_key(self, d, key):
        try:
            tr = d if key == 0 else self._xor64_apply(d, key)
            return len(zlib.compress(tr, 1))
        except Exception: return len(d) + 1

    def _get_4400_fp(self):
        if self._fp4400_cache is not None: return self._fp4400_cache
        try: fp = _circuit_fingerprint(4400)
        except Exception: fp = hashlib.sha256(b"PPMD_4400_FALLBACK").digest()
        out = bytearray()
        for i in range(18):
            out += hashlib.sha256(fp + struct.pack('<H', i)).digest()
        self._fp4400_cache = bytes(out[:SMALL_FILE_LIMIT])
        return self._fp4400_cache

    def _q64_candidates(self):
        if self._q64_cache is not None: return self._q64_cache
        cands = [
            0x0000000000000000, 0xFFFFFFFFFFFFFFFF, 0x9E3779B97F4A7C15,
            0xDEADBEEFCAFEBABE, 0x0123456789ABCDEF, 0xFEDCBA9876543210,
            0xA5A5A5A5A5A5A5A5, 0x5555555555555555, 0xAAAAAAAAAAAAAAAA,
            0x3333333333333333, 0xCCCCCCCCCCCCCCCC, 0x0F0F0F0F0F0F0F0F,
            0xF0F0F0F0F0F0F0F0, 0x00FF00FF00FF00FF, 0xFF00FF00FF00FF00,
            0x0000FFFF0000FFFF, 0xFFFF0000FFFF0000, 0x123456789ABCDEF0,
            0xDEADBEEFDEADBEEF, 0xCAFEBABECAFEBABE, 0x8BADF00D8BADF00D,
            0xBAADF00DBAADF00D, 0xFEEDFACEFEEDFACE, 0x0BADC0DE0BADC0DE,
            0xDEADC0DEDEADC0DE, 0xBADC0FFEBADC0FFE, 0xC0DEC0DEC0DEC0DE,
            0xC001D00DC001D00D, 0xDEAD10CCDEAD10CC, 0xDEAD2BADDEAD2BAD,
            0xABADBABEABADBABE, 0xBADDCAFEBADDCAFE,
            0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B,
            0xA54FF53A5F1D36F1, 0x510E527FADE682D1, 0x9B05688C2B3E6C1F,
            0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
            0x243F6A8885A308D3, 0x7182818284590452, 0xB7E151628AED2A6A,
            0x8CB6C2FDDBC85C3B,
            0x637C777BF26B6FC5, 0x3001672BFED7AB76, 0xCA82C97DFA5947F0,
            0xADD4A2AF9CA472C0, 0xB7FD9326363FF7CC, 0x34A5E5F171D83115,
            0x617078659AEF9A4B, 0x3320646E79622D32, 0x6B2065749CF0A8BE,
            0x9E3779B99E3779B9, 0x9E3779B900000000, 0x000000009E3779B9,
            0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53,
            0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9,
            0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5, 0xCBF29CE484222325,
            0x5DEECE66D5DEECE6, 0x85EBCA6B85EBCA6B, 0xC2B2AE35C2B2AE35,
            0x0101010101010101, 0x0001000100010001, 0x0000000100000001,
            0x0100010001000100, 0x8000000180000001, 0x8000000080000000,
            0xC0000000C0000000, 0xE0000000E0000000, 0xF0000000F0000000,
            0xFF000000FF000000, 0xFFFFFFFFFF000000, 0x000000FFFFFFFFFF,
            0x7FFFFFFFFFFFFFFF, 0x7F7F7F7F7F7F7F7F, 0x8080808080808080,
        ]
        try:
            fp = _circuit_fingerprint(64)
            rng = random.Random(int.from_bytes(fp, 'big'))
            while len(cands) < N_Q64_CANDIDATES: cands.append(rng.getrandbits(64))
        except Exception: pass
        if len(cands) < N_Q64_CANDIDATES:
            rng = random.Random(0x9E3779B97F4A7C15)
            while len(cands) < N_Q64_CANDIDATES: cands.append(rng.getrandbits(64))
        seen = set(); uniq = []
        for k in cands:
            if k not in seen: seen.add(k); uniq.append(k)
        rng = random.Random(0xDEADBEEFCAFEBABE)
        while len(uniq) < N_Q64_CANDIDATES:
            k = rng.getrandbits(64)
            if k not in seen: seen.add(k); uniq.append(k)
        self._q64_cache = tuple(uniq[:N_Q64_CANDIDATES])
        return self._q64_cache

    @staticmethod
    def _xor64_apply(d, key):
        n = len(d)
        if n == 0 or key == 0: return bytes(d)
        kb = key.to_bytes(KEY_BYTES, 'little')
        reps = (n + KEY_BYTES - 1) // KEY_BYTES
        mask = (kb * reps)[:n]
        return (int.from_bytes(d, 'little') ^ int.from_bytes(mask, 'little')).to_bytes(n, 'little')

    @staticmethod
    def _xor_repeat_key(d, key):
        """XOR d with key repeated to len(d) — the a256 block-sweep primitive."""
        n = len(d)
        if n == 0 or not key: return bytes(d)
        kb = bytes(key)
        reps = (n + len(kb) - 1) // len(kb)
        mask = (kb * reps)[:n]
        return (int.from_bytes(d, 'little') ^ int.from_bytes(mask, 'little')).to_bytes(n, 'little')

    def _a256_block_candidates(self, d, B, n):
        """n candidate keys of exactly B bytes, sampled from the 2^4400 space.

        Candidate 0 is the per-column modal byte (maximum zero count for this
        block length); candidate 1 is d[:B] (zeroes the first block). The rest
        are SHAKE-256 samples seeded by the 4400-qubit fingerprint + the data,
        so every block length explores a different slice of the key space.
        The winning key is stored in the blob, so the decoder never needs this
        generator and never has to enumerate the space.
        """
        out = []
        if B * 3 > len(d):
            # every column has at most 2 bytes -> the modal byte is d[r]
            modal = bytes(d[:B])
        else:
            mb = bytearray(B)
            for r in range(B):
                mb[r] = Counter(d[r::B]).most_common(1)[0][0]
            modal = bytes(mb)
        out.append(modal)
        out.append(bytes(d[:B]))
        if B <= 2:
            # B=1/2: cheap constant keys guarantee the best constant key.
            for v in range(256):
                out.append(bytes([v]) * B)
        else:
            out.append(bytes(B))
            out.append(b'\xff' * B)
            out.append(bytes((x ^ 0xFF) for x in modal))
        out = out[:n]
        need = n - len(out)
        if need > 0:
            base = (b"PPMD_A256_BS4400|" + self._get_4400_fp() +
                    hashlib.sha256(d).digest() + struct.pack('>HH', B, n))
            stream = hashlib.shake_256(base).digest(need * B)
            for i in range(need):
                out.append(stream[i * B:(i + 1) * B])
        return out

    def _a256_zero_scores(self, d, cands):
        """Zero-byte counts for every candidate key (numpy fast path + fallback)."""
        if _np is not None and HAS_NUMPY:
            try:
                L = len(d); B = len(cands[0])
                arr = _np.frombuffer(d, dtype=_np.uint8)
                keys = _np.frombuffer(b''.join(cands), dtype=_np.uint8).reshape(len(cands), B)
                reps = (L + B - 1) // B
                mask = _np.tile(keys, (1, reps))[:, :L]
                return _np.count_nonzero((mask ^ arr) == 0, axis=1).tolist()
            except Exception:
                pass
        return [self._xor_repeat_key(d, k).count(0) for k in cands]

    def _t256_blocksweep4400(self, d):
        """a256: 512 sampled keys for every block length 1..550.

        Key space is 2^4400 (550 bytes). It is never enumerated: for each block
        length we draw 512 candidates, keep the best by zero count, then score
        the top two with the zlib proxy. The winning key is stored in the blob
        (mode 2), so decoding is a plain XOR and is environment-independent.
        Inputs > 550 bytes keep the legacy 512-candidate 64-bit path.
        """
        L = len(d)
        if L > SMALL_FILE_LIMIT:
            return self._t256_sampled(d)
        if L < 4:
            return b'\x00' + d
        maxB = min(A256_BLOCK_MAX, L, SMALL_FILE_LIMIT)
        nC = A256_BLOCK_CANDIDATES
        if A256_VERIFY_FAST:
            maxB = min(maxB, 24); nC = min(nC, 8)
        raw_score = len(zlib.compress(d, 1)) + 1
        best = None
        for B in range(1, maxB + 1):
            cands = self._a256_block_candidates(d, B, nC)
            zeros = self._a256_zero_scores(d, cands)
            for i in heapq.nlargest(2, range(len(cands)), key=zeros.__getitem__):
                key = cands[i]
                cipher = self._xor_repeat_key(d, key)
                sc = len(zlib.compress(cipher, 1)) + 3 + B
                if best is None or sc < best[0]:
                    best = (sc, B, key, cipher)
        if best is None or best[0] >= raw_score:
            return b'\x00' + d
        _, B, key, cipher = best
        return b'\x02' + struct.pack('>H', B) + key + cipher

    def t256(self, d):
        if not d: return b'\x00'
        if len(d) < 4: return b'\x00' + d
        if len(d) < 16 and A256_MODE != "blocksweep4400": return b'\x00' + d
        try:
            if   A256_MODE == "blocksweep4400":   return self._t256_blocksweep4400(d)
            elif A256_MODE == "exhaustive":       return self._t256_exhaustive(d)
            elif A256_MODE == "repeat32":         return self._t256_repeat32(d)
            elif A256_MODE == "repeat32_optimal": return self._t256_repeat32_optimal(d)
            else:                                 return self._t256_sampled(d)
        except Exception: return b'\x00' + d

    def _t256_sampled(self, d):
        L = len(d)
        candidates = list(self._q64_candidates())
        if L <= SMALL_FILE_LIMIT:
            try:
                target = min(1 << min(8 * L, 20), N_Q64_SMALL_MAX)
                if target > len(candidates):
                    fp = self._get_4400_fp()
                    rng = random.Random(int.from_bytes(fp, 'big') ^ L)
                    while len(candidates) < target: candidates.append(rng.getrandbits(64))
            except Exception: pass
        best_key = 0; best_score = len(d) + 1
        for key in candidates:
            sc = self._score_key(d, key)
            if sc < best_score: best_score = sc; best_key = key
        if best_key == 0: return b'\x00' + d
        return b'\x01' + best_key.to_bytes(KEY_BYTES, 'big') + self._xor64_apply(d, best_key)

    def _t256_repeat32_optimal(self, d):
        if len(d) < 16: return b'\x00' + d
        cols = [[0]*256 for _ in range(4)]
        for i, b in enumerate(d): cols[i & 3][b] += 1
        seed = 0
        for p in range(4):
            f = cols[p]; bk, bs = 0, -1
            for k in range(256):
                s = 0
                for v in range(256): fv = f[v ^ k]; s += fv * fv
                if s > bs: bs, bk = s, k
            seed |= bk << (p * 8)
        key = (seed << 32) | seed
        base = self._score_key(d, 0); alt = self._score_key(d, key)
        if alt >= base: return b'\x00' + d
        return b'\x01' + key.to_bytes(KEY_BYTES, 'big') + self._xor64_apply(d, key)

    def _t256_repeat32(self, d):
        max_seed = A256_LIMIT if A256_LIMIT > 0 else (1 << 32)
        start_seed = A256_START; prog_every = A256_PROGRESS; ckpt_every = A256_CKPT
        ckpt_dir = os.path.join(tempfile.gettempdir(), "ppmd_a256_ckpt")
        try: os.makedirs(ckpt_dir, exist_ok=True)
        except Exception: ckpt_dir = None
        data_hash = hashlib.sha256(d).hexdigest()[:16] if ckpt_dir else None
        ckpt_path = os.path.join(ckpt_dir, f"a256r32_{data_hash}.ckpt") if ckpt_dir else None
        best_key = 0; best_score = self._score_key(d, 0)
        if ckpt_path and os.path.exists(ckpt_path):
            try:
                with open(ckpt_path, 'rb') as f: raw = f.read(24)
                if len(raw) == 24:
                    ck_seed, ck_bk, ck_bs = struct.unpack('<QQQ', raw)
                    if ck_seed < max_seed:
                        start_seed = ck_seed; best_key = ck_bk; best_score = ck_bs
            except Exception: pass
        t0 = time.time(); n_eval = 0; seed = start_seed
        try:
            for seed in range(start_seed, max_seed):
                key = (seed << 32) | seed
                sc = self._score_key(d, key); n_eval += 1
                if sc < best_score: best_score, best_key = sc, key
                if n_eval % prog_every == 0:
                    el = time.time() - t0; rate = n_eval / el if el > 0 else 0
                    pct = 100.0 * (seed - start_seed) / max(1, max_seed - start_seed)
                    rem = ((max_seed - seed) / rate) if rate > 0 else float('inf')
                    if rem > 86400: eta = f"{rem/86400:.2f} days"
                    elif rem > 3600: eta = f"{rem/3600:.2f} hours"
                    else: eta = f"{rem:.1f} s"
                    print(f"  [a256 repeat32] seed={seed:,}/{max_seed:,} ({pct:.5f}%) best=0x{best_key:016x} score={best_score} rate={rate:,.0f}/s ETA={eta}")
                if ckpt_every > 0 and ckpt_path and n_eval % ckpt_every == 0:
                    try:
                        with open(ckpt_path, 'wb') as f: f.write(struct.pack('<QQQ', seed + 1, best_key, best_score))
                    except Exception: pass
        except KeyboardInterrupt:
            if ckpt_path:
                try:
                    with open(ckpt_path, 'wb') as f: f.write(struct.pack('<QQQ', seed + 1, best_key, best_score))
                except Exception: pass
            raise
        if ckpt_path:
            try: os.remove(ckpt_path)
            except Exception: pass
        if best_key == 0: return b'\x00' + d
        return b'\x01' + best_key.to_bytes(KEY_BYTES, 'big') + self._xor64_apply(d, best_key)

    def _t256_exhaustive(self, d):
        max_key = A256_LIMIT if A256_LIMIT > 0 else (1 << 64)
        start_key = A256_START; prog_every = A256_PROGRESS; ckpt_every = A256_CKPT
        ckpt_dir = os.path.join(tempfile.gettempdir(), "ppmd_a256_ckpt")
        try: os.makedirs(ckpt_dir, exist_ok=True)
        except Exception: ckpt_dir = None
        data_hash = hashlib.sha256(d).hexdigest()[:16] if ckpt_dir else None
        ckpt_path = os.path.join(ckpt_dir, f"a256_{data_hash}.ckpt") if ckpt_dir else None
        best_key = 0; best_score = self._score_key(d, 0)
        if ckpt_path and os.path.exists(ckpt_path):
            try:
                with open(ckpt_path, 'rb') as f: raw = f.read(24)
                if len(raw) == 24:
                    ck_key, ck_bk, ck_bs = struct.unpack('<QQQ', raw)
                    if ck_key < max_key:
                        start_key = ck_key; best_key = ck_bk; best_score = ck_bs
            except Exception: pass
        t0 = time.time(); n_eval = 0; key = start_key
        try:
            for key in range(start_key, max_key):
                sc = self._score_key(d, key); n_eval += 1
                if sc < best_score: best_score, best_key = sc, key
                if n_eval % prog_every == 0:
                    el = time.time() - t0; rate = n_eval / el if el > 0 else 0
                    pct = 100.0 * (key - start_key) / max(1, max_key - start_key)
                    rem = ((max_key - key) / rate) if rate > 0 else float('inf')
                    if rem > 1e9: eta = f"{rem/86400/365.25:.2e} years"
                    elif rem > 86400: eta = f"{rem/86400:.1f} days"
                    else: eta = f"{rem:.1f} s"
                    print(f"  [a256 exhaustive] key={key:,}/{max_key:,} ({pct:.6f}%) best=0x{best_key:016x} score={best_score} rate={rate:,.0f}/s ETA={eta}")
                if ckpt_every > 0 and ckpt_path and n_eval % ckpt_every == 0:
                    try:
                        with open(ckpt_path, 'wb') as f: f.write(struct.pack('<QQQ', key + 1, best_key, best_score))
                    except Exception: pass
        except KeyboardInterrupt:
            if ckpt_path:
                try:
                    with open(ckpt_path, 'wb') as f: f.write(struct.pack('<QQQ', key + 1, best_key, best_score))
                except Exception: pass
            raise
        if ckpt_path:
            try: os.remove(ckpt_path)
            except Exception: pass
        if best_key == 0: return b'\x00' + d
        return b'\x01' + best_key.to_bytes(KEY_BYTES, 'big') + self._xor64_apply(d, best_key)

    def r256(self, d):
        if not d: return b''
        mode = d[0]
        if mode == 0: return d[1:]
        if mode == 2:
            if len(d) < 3: raise TransformError("a256 block header short")
            B = int.from_bytes(d[1:3], 'big')
            if not (1 <= B <= A256_KEY_BYTES): raise TransformError(f"a256 block size {B}")
            if len(d) < 3 + B: raise TransformError("a256 block key short")
            return self._xor_repeat_key(d[3+B:], d[3:3+B])
        if mode != 1: raise TransformError(f"a256 mode {mode}")
        if len(d) < 1 + KEY_BYTES: raise TransformError("a256 short")
        key = int.from_bytes(d[1:1+KEY_BYTES], 'big')
        return self._xor64_apply(d[1+KEY_BYTES:], key)


    def t257(self, d):
        """JPQ6 spring / radix-255 transform (standalone container as pre-pass)."""
        if not d:
            return b''
        return encode_spring(d)

    def r257(self, d):
        if not d:
            return b''
        return decode_spring(d)

    def _maps(self):
        eager_f = {}; eager_r = {}
        for i in range(1, 22):
            eager_f[i] = getattr(self, f"t{i:02d}"); eager_r[i] = getattr(self, f"r{i:02d}")
        for i in (22,23,24,25,26,27,28,29,30,31,32):
            eager_f[i] = getattr(self, f"t{i}"); eager_r[i] = getattr(self, f"r{i}")
        eager_f[33] = self._t33; eager_r[33] = self._r33
        eager_f[34] = self._t34; eager_r[34] = self._r34
        eager_f[35] = self.t35; eager_r[35] = self.r35
        eager_f[36] = self.t36; eager_r[36] = self.r36
        eager_f[37] = self.t37; eager_r[37] = self.r37
        eager_f[38] = self._t38; eager_r[38] = self._r38
        eager_f[39] = self._t39; eager_r[39] = self._r39
        eager_f[40] = self._t40; eager_r[40] = self._r40
        for i in range(41, 57):
            eager_f[i] = getattr(self, f"t{i}"); eager_r[i] = getattr(self, f"r{i}")
        eager_f[57] = self.t57; eager_r[57] = self.r57
        eager_f[58] = self.t58; eager_r[58] = self.r58
        eager_f[59] = self.t59; eager_r[59] = self.r59
        eager_f[60] = self.t_cdd; eager_r[60] = self.r_cdd
        eager_f[61] = self.t_xml; eager_r[61] = self.r_xml
        eager_f[62] = self.t_quantum; eager_r[62] = self.r_quantum
        eager_f[63] = self.t_fib_block; eager_r[63] = self.r_fib_block
        eager_f[64] = self.t_prime_gap; eager_r[64] = self.r_prime_gap
        eager_f[65] = self.t_lcg_mask; eager_r[65] = self.r_lcg_mask
        eager_f[66] = self.t_sha256_keystream; eager_r[66] = self.r_sha256_keystream
        eager_f[67] = self.t_byte_transpose; eager_r[67] = self.r_byte_transpose
        eager_f[68] = self.t_zero_pack; eager_r[68] = self.r_zero_pack
        eager_f[69] = self.t_nibble_swap; eager_r[69] = self.r_nibble_swap
        eager_f[70] = self.t_delta_xor; eager_r[70] = self.r_delta_xor
        eager_f[71] = self.t_reverse_xor; eager_r[71] = self.r_reverse_xor
        eager_f[72] = self.t_rle_xor; eager_r[72] = self.r_rle_xor
        eager_f[73] = self.t_b64_xor; eager_r[73] = self.r_b64_xor
        eager_f[74] = self.t_bitplane_shuffle; eager_r[74] = self.r_bitplane_shuffle
        eager_f[75] = self.t_sha512_keystream; eager_r[75] = self.r_sha512_keystream
        eager_f[76] = self.t_mirror_xor; eager_r[76] = self.r_mirror_xor
        eager_f[77] = self.t77; eager_r[77] = self.r77
        eager_f[78] = self.t78; eager_r[78] = self.r78
        eager_f[79] = self.t79; eager_r[79] = self.r79
        eager_f[80] = self.t80; eager_r[80] = self.r80
        eager_f[81] = self.t81; eager_r[81] = self.r81
        eager_f[82] = self.t82; eager_r[82] = self.r82
        eager_f[83] = self.t83; eager_r[83] = self.r83
        for i in range(84, 256):
            f, r = self._dyn2(i); eager_f[i] = f; eager_r[i] = r
        eager_f[256] = self.t256; eager_r[256] = self.r256
        eager_f[257] = self.t257; eager_r[257] = self.r257
        self.fwd = eager_f; self.rev = eager_r
        if A256_MODE == "blocksweep4400": mode = (f"BLOCK-SWEEP 1..{A256_BLOCK_MAX}B × {A256_BLOCK_CANDIDATES} "
                                                   f"samples from 2^{A256_KEY_BITS}, never enumerated")
        elif A256_MODE == "exhaustive": mode = "EXHAUSTIVE 2^64"
        elif A256_MODE == "repeat32": mode = ("REPEAT-32" if A256_LIMIT == 0 else f"REPEAT-32 limited {A256_LIMIT:,}")
        elif A256_MODE == "repeat32_optimal": mode = "REPEAT-32 OPTIMAL (< 1 ms)"
        else: mode = f"sampled64 base {N_Q64_CANDIDATES} → up to {N_Q64_SMALL_MAX} for ≤{SMALL_FILE_LIMIT}B (4400-qubit fp)"
        print(f"Transforms registered: 1-83 fixed + 84-255 (22 families × 8) + 256 XOR64 ({mode}) + 257 spring.")
        print(f"  a62 self-contained (QUBITS in blob, structural hash) ✓")
        print(f"  a252-a255 fixed (delta_reverse identity = reverse) ✓")
        print(f"  a257 spring (radix-255) registered ✓")
        print(f"  XML seed sig: {_get_xml_sig().hex()}")

    def _pairs(self):
        self.pairs = []
        for a in range(1, 257):
            for b in range(1, 257):
                if a == 256 and b == 256: continue
                self.pairs.append((a, b))
        self._pair_index = {p: i + 1 for i, p in enumerate(self.pairs)}
        print(f"Pair space: {len(self.pairs):,} pairs (header cap: {MAX_PAIRS:,})")

    def _write(self, path, data):
        dd = os.path.dirname(path) or '.'
        fd, tmp = tempfile.mkstemp(prefix=os.path.basename(path)+'.tmp', dir=dd)
        try: os.write(fd, data)
        finally: os.close(fd)
        os.replace(tmp, path)

    def _require_file(self, path):
        if not path: print("Error: no filename."); return False
        if not os.path.exists(path): print(f"Error: not found: {path!r}"); return False
        if not os.path.isfile(path): print("Error: not a regular file."); return False
        if not os.access(path, os.R_OK): print("Error: permission denied."); return False
        return True

    def verify_single(self, data, t):
        try:
            # ALWAYS LOSSLESS: never skip verification, including transform 256.
            tr = self.fwd[t](data)
            return self.rev[t](tr) == data
        except Exception: return False

    def verify_pair(self, data, a, b):
        try:
            # ALWAYS LOSSLESS: pairs containing transform 256 are verified too.
            ta = self.fwd[a](data); tr = self.fwd[b](ta)
            return self.rev[a](self.rev[b](tr)) == data
        except Exception: return False

    def _decode_blob(self, blob, kind, ident):
        try:
            r = self.dback(blob)
            if r is None: return None
            if kind == "a": return self.rev[ident](r)
            else:
                a_, b_ = self.pairs[ident - 1]
                return self.rev[a_](self.rev[b_](r))
        except Exception: return None

    def _final_cmix_pass(self, data, chosen, candidates):
        if not HAS_CMIX: return chosen
        sz, kind, ident, lbl, blob = chosen
        if blob and blob[0] == 13: return chosen
        try:
            if kind == "a": transformed = self.fwd[ident](data)
            else:
                a_, b_ = self.pairs[ident - 1]
                transformed = self.fwd[b_](self.fwd[a_](data))
        except Exception: return chosen
        cmix_blob = self._cmixc(transformed, force=True)
        if cmix_blob is None: return chosen
        new_blob = bytes([13]) + cmix_blob; new_sz = len(new_blob)
        try:
            if self._cmixd(cmix_blob, force=True) != transformed: return chosen
        except Exception: return chosen
        if new_sz < sz: return (new_sz, kind, ident, lbl + "+cmix", new_blob)
        return chosen

    def compress(self, infile, pairs=True, multi=False, timeout=None, selftest=False):
        if not self._require_file(infile): return
        try:
            with open(infile, 'rb') as f: data = f.read()
        except (PermissionError, OSError) as e:
            print(f"Error reading {infile!r}: {e}"); return
        if len(data) == 0:
            print(f"Error: {infile!r} is empty."); return
        print(f"\nInput: {len(data):,} bytes"); print("="*64)
        print(f"Mode: FAST ({'ON' if FAST_MODE else 'OFF'}) full-singles={'ON' if FULL_SINGLES else 'OFF'} "
              f"full-pairs={'ON' if FULL_PAIRS else 'OFF'} skip-slow={'ON' if SKIP_SLOW else 'OFF'} a256={A256_MODE}")
        print(f"Header: extension only  <orig>.aXXXX  (XXXX = 4 hex digits)")

        t_start = time.time()

        xml_enc = None
        if _xml_is_plausible(data) or data[:4] == ZIP_MAGIC or data[:8] == OLE_MAGIC:
            try:
                xml_enc = self.t_xml(data)
                if self.r_xml(xml_enc) == data and len(xml_enc) < len(data):
                    print(f"  XML structural encode: {len(data):,} → {len(xml_enc):,} ({len(xml_enc)/len(data)*100:.1f}%)")
                else: xml_enc = None
            except Exception as e:
                print(f"  XML pre-pass skipped ({e})"); xml_enc = None

        candidates = []; variations_evaluated = 0
        def _add_single(t, tag):
            nonlocal variations_evaluated
            try:
                if not self.verify_single(data, t):
                    print(f"  [{tag}] NOT REVERSIBLE — skipped"); return
                tr = self.fwd[t](data); c = self.cback(tr); variations_evaluated += 1
                candidates.append((len(c), "a", t, tag, c))
            except Exception as e: print(f"  [{tag}] failed: {e}")
        def _add_pair(a, b, tag):
            nonlocal variations_evaluated
            try:
                if not self.verify_pair(data, a, b):
                    print(f"  [{tag}] NOT REVERSIBLE — skipped"); return
                ta = self.fwd[a](data); tr = self.fwd[b](ta); c = self.cback(tr); variations_evaluated += 1
                pidx = self._pair_index[(a, b)]
                if pidx > MAX_PAIRS: return
                candidates.append((len(c), "b", pidx, tag, c))
            except Exception as e: print(f"  [{tag}] failed: {e}")

        if FULL_SINGLES:
            print(f"\n  Phase 1: full 256-transform sweep ...")
            for t in range(1, 257):
                if t == 61 and xml_enc is not None: continue
                _add_single(t, f"a{t}")
        else:
            # FAST10: prefix + ALWAYS-LIST first (size protected — always fully evaluated)
            # Extra samples only after always-list; early-exit never cancels always-list.
            print(f"\n  Phase 1 (ULTRAFAST): first {FAST_PREFIX} + ALWAYS core algorithms (size always checked) ...")

            for t in range(1, FAST_PREFIX + 1):
                if t == 61 and xml_enc is not None: continue
                _add_single(t, f"a{t}")
            always = [22, 33, 35, 36, 57, 58, 60, 62, 63, 66, 70, 72, 75, 77, 78, 83, 256, 257]
            always_todo = [t for t in always if t > FAST_PREFIX and t <= 257 and not (t == 61 and xml_enc is not None)]
            def _one(t):
                try:
                    if not self.verify_single(data, t):
                        return None
                    tr = self.fwd[t](data)
                    c = self.cback(tr)
                    return (len(c), "a", t, f"a{t}", c)
                except Exception:
                    return None
            from concurrent.futures import ThreadPoolExecutor, as_completed
            workers = min(8, max(2, N_CORES))
            # 1) Always-list — NEVER early-exited (size protected)
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(_one, t): t for t in always_todo}
                for fut in as_completed(futs):
                    r = fut.result()
                    if r is None:
                        continue
                    candidates.append(r)
                    variations_evaluated += 1
            # 1b) a62 ALWAYS evaluated separately at 16 qubits AND at 4400 qubits
            #     (transform ID stays 62; QUBITS is stored inside the blob so decode is independent)
            saved_qubits = self.QUBITS
            for qb, tag in ((16, "a62@16"), (4400, "a62@4400")):
                try:
                    self.QUBITS = qb
                    if self.verify_single(data, 62):
                        tr = self.fwd[62](data)
                        c = self.cback(tr)
                        candidates.append((len(c), "a", 62, tag, c))
                        variations_evaluated += 1
                        print(f"  [{tag}] size={len(c):,}  (QUBITS={qb})")
                except Exception as e:
                    print(f"  [{tag}] failed: {e}")
            self.QUBITS = saved_qubits
            best_so_far = min((c[0] for c in candidates), default=len(data))
            print(f"  always-list + a62@16 + a62@4400 done: best so far {best_so_far:,} bytes (size protected)")

            # 2) Optional extra samples — may early-exit
            if FAST_EXTRA_SINGLES > 0:
                import random as _rnd
                pool = [t for t in range(FAST_PREFIX + 1, 257)
                        if t not in always and not (t == 61 and xml_enc is not None)]
                rng = _rnd.Random(0x4A7C15 ^ len(data))
                extra = (pool[:FAST_EXTRA_SINGLES] if len(pool) <= FAST_EXTRA_SINGLES
                         else rng.sample(pool, FAST_EXTRA_SINGLES))
                with ThreadPoolExecutor(max_workers=workers) as ex:
                    futs = {ex.submit(_one, t): t for t in extra}
                    for fut in as_completed(futs):
                        r = fut.result()
                        if r is None:
                            continue
                        candidates.append(r)
                        variations_evaluated += 1
                        if r[0] < best_so_far:
                            best_so_far = r[0]
                        if len(data) > 0 and best_so_far / len(data) <= EARLY_EXIT_RATIO:
                            print(f"  early-exit (extras only): best {best_so_far:,} <= {EARLY_EXIT_RATIO:.0%} of input")
                            for f in futs:
                                f.cancel()
                            break

        if xml_enc is not None:
            try:
                if self.verify_single(data, 61):
                    c2 = self.cback(xml_enc); variations_evaluated += 1
                    candidates.append((len(c2), "a", 61, "a61", c2))
            except Exception as e: print(f"  [a61] failed: {e}")

        if FULL_PAIRS and not selftest:
            print(f"\n  Phase 2: full pair tournament ({self.PAIRS} pairs) ...")
            _GLOBAL_COMP = self; _GLOBAL_DATA = data; _GLOBAL_FWD = {}
            pair_count = min(self.PAIRS, len(self.pairs))
            use_pool = _HAS_FORK and N_CORES > 1
            pool = None
            if use_pool:
                try: pool = _MP_CTX.Pool(N_CORES)
                except Exception as e: print(f"  pool failed ({e})"); pool = None
            try:
                pair_task_list = []; skipped_id = 0
                perm = self._qperm if len(self._qperm) >= pair_count else list(range(pair_count))
                for k in range(pair_count):
                    i = perm[k] if k < len(perm) else k
                    a, b = self.pairs[i]
                    if a in IDENTITY_IDS or b in IDENTITY_IDS: skipped_id += 1; continue
                    pair_task_list.append((i, a, b))
                if skipped_id: print(f"  identity-skip: {skipped_id}")
                if pool is not None:
                    results = list(pool.imap_unordered(_worker_pair, pair_task_list, chunksize=CHUNK))
                else:
                    results = [_worker_pair(t) for t in pair_task_list]
                sized = []
                for idx, a, b, size, err in results:
                    if err or size is None: continue
                    sized.append((size, idx, a, b))
                sized.sort(); variations_evaluated += len(sized)
                top_k = min(TOP_VERIFY, len(sized))
                print(f"  tournament: {len(sized)} viable pairs; verifying top {top_k} ...")
                for sz, idx, a, b in sized[:top_k]:
                    if self.verify_pair(data, a, b):
                        try:
                            tr = self.fwd[b](self.fwd[a](data)); c = self.cback(tr)
                            pidx = idx + 1
                            if pidx > MAX_PAIRS: continue
                            candidates.append((len(c), "b", pidx, f"b{pidx}", c))
                        except Exception as e: print(f"  [b{idx+1}] failed on encode: {e}")
            finally:
                if pool is not None: pool.close(); pool.join()
                _GLOBAL_COMP = None; _GLOBAL_DATA = None; _GLOBAL_FWD = {}
        elif not selftest:
            # JPQ7-SPEED path: sample FAST_PAIR_SAMPLE pairs instead of full 65k
            n_sample = min(FAST_PAIR_SAMPLE, len(self.pairs), self.PAIRS)
            print(f"\n  Phase 2 (fast): sampling {n_sample} pairs (of {len(self.pairs):,}) ...")
            # Always try a few known-good pairs first
            for (a, b) in [(61, 1), (61, 62), (62, 1), (63, 1), (66, 1), (70, 1), (75, 1),
                           (83, 1), (256, 1), (257, 1), (1, 62), (14, 1), (1, 256), (62, 256)]:
                if (a, b) in self._pair_index:
                    _add_pair(a, b, f"b{self._pair_index[(a, b)]}")
            if n_sample > 0:
                import random as _rnd
                rng = _rnd.Random(0x9E3779B9 ^ len(data))
                # Prefer pairs that involve the fast-prefix transforms
                preferred = []
                rest = []
                for i, (a, b) in enumerate(self.pairs):
                    if a in IDENTITY_IDS or b in IDENTITY_IDS: continue
                    if a <= FAST_PREFIX or b <= FAST_PREFIX:
                        preferred.append((i, a, b))
                    else:
                        rest.append((i, a, b))
                rng.shuffle(preferred)
                rng.shuffle(rest)
                chosen = (preferred + rest)[:n_sample]
                for i, a, b in chosen:
                    _add_pair(a, b, f"b{i+1}")

        if not candidates:
            print("  no candidates; falling back to a1")
            c = self.cback(data); candidates.append((len(c), "a", 1, "a1", c))

        candidates.sort(key=lambda x: x[0])
        chosen = None
        for sz, k_, id_, lbl_, c_ in candidates:
            chk = self._decode_blob(c_, k_, id_)
            if chk == data: chosen = (sz, k_, id_, lbl_, c_); break
            print(f"  [{lbl_}] in-memory verify FAILED — skipping")
        if chosen is None:
            c = self.cback(data)
            if self._decode_blob(c, "a", 1) != data:
                print("  [FATAL] all candidates failed verify; aborting without writing."); return
            chosen = (len(c), "a", 1, "a1", c)

        best_size, kind, ident, label, best_blob = chosen
        print(f"\n  winner before cmix: {label}  ({best_size:,} bytes)  [BEST SIZE so far]")
        print(f"  round-trip before cmix: OK")
        print(f"  size check: original={len(data):,}  best={best_size:,}  saved={len(data)-best_size:,}")

        if not selftest:
            chosen2 = self._final_cmix_pass(data, chosen, candidates)
            if chosen2 is not chosen and chosen2[0] < best_size:
                candidates.append(chosen2); candidates.sort(key=lambda x: x[0])
                best_size, kind, ident, label, best_blob = chosen2
                print(f"  cmix upgraded winner: {label}  ({best_size:,} bytes)")

        for sz, k_, id_, lbl_, c_ in candidates:
            marker = " <<< BEST" if (lbl_ == label and k_ == kind and id_ == ident) else ""
            print(f"  [{lbl_}] size={sz}{marker}")

        ext = _ext_for(kind, ident)
        out = infile + ext
        final_blob = best_blob
        final_label = label
        final_kind = kind
        final_ident = ident

        # ALWAYS LOSSLESS: verify the exact bytes about to be written.
        # If anything is wrong, fall back to a1 (identity) + best raw backend.
        try:
            _check = self.decode_blob(final_blob, final_kind, final_ident)
        except Exception:
            _check = None
        if _check != data:
            final_blob = self.cback(data)
            final_label = "a1 identity raw-safe fallback"
            final_kind, final_ident = "a", 1
            out = infile + _ext_for(final_kind, final_ident)
            print("  WARNING: winner failed final decode; using identity fallback.")

        self._write(out, final_blob)
        print(f"\n  >>> BEST SIZE SAVED: {out}  ({len(final_blob):,} bytes) <<<")

        elapsed = time.time() - t_start
        bps = len(data) / elapsed if elapsed > 0 else 0.0
        kbps = bps / 1024.0; mbps = kbps / 1024.0
        out_bps = len(final_blob) / elapsed if elapsed > 0 else 0.0
        out_kbps = out_bps / 1024.0; out_mbps = out_kbps / 1024.0
        ms_per_kb = (elapsed / (len(data) / 1024.0)) * 1000.0 if len(data) else 0.0
        out_ms_per_kb = (elapsed / (len(final_blob) / 1024.0)) * 1000.0 if len(final_blob) else 0.0
        ratio = (len(final_blob) / len(data) * 100.0) if len(data) else 0.0
        file_kb = len(data) / 1024.0
        total_var = variations_evaluated + 1
        var_per_sec = total_var / elapsed if elapsed > 0 else 0.0
        var_per_kb = total_var / file_kb if file_kb > 0 else 0.0
        var_per_kb_per_s = var_per_kb / elapsed if elapsed > 0 else 0.0
        sec_per_var_kb = (elapsed * file_kb / total_var) if total_var > 0 else 0.0

        print("\n" + "="*64)
        print(f"WINNER: {out}")
        print(f"  Method   : {final_label}")
        print(f"  Size     : {len(final_blob):,} bytes  ({ratio:.2f}% of original)")
        print(f"  Original : {len(data):,} bytes")
        print(f"  Saved    : {len(data)-len(final_blob):,} bytes  ({(100-ratio):.2f}%)")
        print(f"  Time     : {elapsed:.4f} s")
        print(f"  Speed    : {bps:,.0f} bytes/s")
        print(f"  Speed    : {kbps:,.3f} KB/s  (input)")
        if mbps >= 0.01: print(f"  Speed    : {mbps:,.3f} MB/s  (input)")
        print(f"  Time/KB  : {ms_per_kb:.4f} ms  per 1 KB compressed input")
        print(f"  Speed    : {out_kbps:,.3f} KB/s  (compressed output written)")
        print(f"  Time/KB  : {out_ms_per_kb:.4f} ms  per 1 KB of compressed output")
        print(f"  Variations evaluated  : {total_var:,}  ({variations_evaluated} singles/pairs + 1 cmix)")
        print(f"  Variations / second   : {var_per_sec:,.2f}")
        print(f"  Variations / KB       : {var_per_kb:,.2f}")
        print(f"  Variations / KB / s   : {var_per_kb_per_s:.2f}")
        print(f"  Seconds / variation·KB: {sec_per_var_kb:.6f}")
        print(f"  Header   : (in extension) {ext}")
        print(f"  Note     : Do NOT rename the file — the extension IS the header.")

        try:
            with open(out, 'rb') as f: readback = f.read()
            if readback != final_blob:
                print("  [VERIFICATION FAILED: readback bytes mismatch]"); return
            orig = self._decode_blob(readback, final_kind, final_ident)
            if orig == data: print("  [VERIFIED LOSSLESS: decode(readback) == original]")
            else: print("  [VERIFICATION FAILED: content mismatch]")
        except Exception as e:
            print(f"  [VERIFICATION ERROR: {e}]")

    def decompress(self, infile, outfile=""):
        if not self._require_file(infile): return False
        d_start = time.time()
        try:
            with open(infile, 'rb') as f: blob = f.read()
        except (PermissionError, OSError) as e:
            print(f"Error reading {infile!r}: {e}"); return False
        if len(blob) == 0:
            print(f"Error: empty."); return False
        base = os.path.basename(infile)
        parsed = _parse_ext(infile)
        if parsed is None:
            print("Error: filename must end with .aXXXX (extension is the header)."); return False
        kind, ident = parsed
        print(f"  header from extension: {kind}{ident}")
        if kind == "b" and ident > len(self.pairs):
            print(f"Error: pair idx {ident} > total {len(self.pairs)}."); return False
        try: r = self.dback(blob)
        except Exception as e: print(f"Error: backend: {e}"); return False
        if r is None: print("Error: decode failed."); return False
        try:
            if kind == "a": orig = self.rev[ident](r)
            else:
                a, b = self.pairs[ident - 1]
                orig = self.rev[a](self.rev[b](r))
        except Exception as e:
            print(f"Error: inverse {kind}{ident}: {e}"); return False
        if not outfile:
            m = _EXT_RE.search(base)
            if m: outfile = base[:m.start()]
            else: outfile = base + ".out"
            if not outfile: outfile = base + ".out"
        self._write(outfile, orig)
        d_elapsed = time.time() - d_start
        d_kbps = (len(blob) / 1024.0) / d_elapsed if d_elapsed > 0 else 0.0
        d_mbps = d_kbps / 1024.0
        d_ms_per_kb = (d_elapsed / (len(blob) / 1024.0)) * 1000.0 if len(blob) else 0.0
        out_kbps = (len(orig) / 1024.0) / d_elapsed if d_elapsed > 0 else 0.0
        print(f"-> {outfile} ({len(orig)} bytes)")
        print(f"  Decompressed in : {d_elapsed:.4f} s")
        print(f"  Decomp speed    : {d_kbps:,.3f} KB/s  (compressed input)")
        if d_mbps >= 0.01: print(f"  Decomp speed    : {d_mbps:,.3f} MB/s  (compressed input)")
        print(f"  Output speed    : {out_kbps:,.3f} KB/s  (original output)")
        print(f"  Decomp Time/KB  : {d_ms_per_kb:.4f} ms per 1 KB")
        return True

    def selftest_all_transforms(self, sample=None):
        if sample is None: sample = b"the quick brown fox " * 8 + bytes(range(64))
        print("="*60); print("Sweep: all 256 single transforms (edge cases)"); print("="*60)
        bad = []
        edge_tests = [b"", b"\x00", b"\xff", b"\x00"*2, b"\x00"*7, b"\x00"*8,
                      b"\x00"*16, b"\x00"*17, b"\x00"*255, b"\x00"*256, b"\x00"*257,
                      b"\xff"*100, bytes(range(256)),
                      b"the quick brown fox " * 8 + bytes(range(64))]
        for t in range(1, 258):
            if t == 256 and self._is_huge_a256():
                print(f"    a256 {A256_MODE} unbounded: skipped"); continue
            for inp in edge_tests:
                try:
                    if self.rev[t](self.fwd[t](inp)) != inp:
                        bad.append((t, len(inp), "mismatch")); break
                except Exception as e:
                    bad.append((t, len(inp), repr(e))); break
        if bad:
            print(f"  FAIL: {len(bad)} transforms are NOT lossless:")
            for row in bad[:30]: print(f"    a{row[0]:>3}: {row[2]} at len={row[1]}")
            return False
        print(f"  all 256 single transforms: LOSSLESS on {len(edge_tests)} edge inputs ✓")
        return True

    def selftest_all_pairs(self, sample=None, max_pairs=None):
        if sample is None: sample = b"the quick brown fox " * 4
        limit = max_pairs if max_pairs is not None else len(self.pairs)
        limit = min(limit, len(self.pairs))
        print("="*60); print(f"Sweep: {limit:,} pairs (lossless composition)"); print("="*60)
        bad = 0; tested = 0; errors = []
        first = {}; t0 = time.time()
        for i, (a, b) in enumerate(self.pairs[:limit]):
            if self._is_huge_a256() and (a == 256 or b == 256): continue
            try:
                if a not in first: first[a] = self.fwd[a](sample)
                tr = self.fwd[b](first[a])
                back = self.rev[a](self.rev[b](tr))
                if back != sample:
                    bad += 1
                    if len(errors) < 10: errors.append(f"b{i+1} (a{a}→a{b}): mismatch")
            except Exception as e:
                bad += 1
                if len(errors) < 10: errors.append(f"b{i+1} (a{a}→a{b}): {e}")
            tested += 1
            if tested % 5000 == 0:
                print(f"  ... {tested:,}/{limit:,} pairs  {time.time()-t0:.1f}s  bad={bad}")
        for e in errors: print(f"    {e}")
        if bad:
            print(f"  FAIL: {bad}/{tested} pairs are NOT lossless"); return False
        print(f"  all {tested} pairs: LOSSLESS ✓"); return True

    def selftest_fixed(self, n=30):
        import os as _os
        fixed = [7, 8, 9, 33, 35, 36, 37, 45, 58, 62, 72, 77, 78, 79, 80, 81, 82, 83]
        if not self._is_huge_a256(): fixed = fixed + [256]
        print("="*60); print("Targeted sweep: FIXED transforms"); print("="*60)
        bad = []
        forced = list(range(0, 128)) + [256, 512, 1024, 2048, 4096]
        for t in fixed:
            for L in forced:
                d = _os.urandom(L)
                try:
                    if self.rev[t](self.fwd[t](d)) != d: bad.append((t, L, "mismatch")); break
                except Exception as e: bad.append((t, L, repr(e))); break
            if bad and bad[-1][0] == t: continue
            for trial in range(n):
                L = random.randint(0, 4096); d = _os.urandom(L)
                try:
                    if self.rev[t](self.fwd[t](d)) != d: bad.append((t, L, "mismatch")); break
                except Exception as e: bad.append((t, L, repr(e))); break
        if bad:
            for row in bad: print(f"  FAIL a{row[0]}: len={row[1]} {row[2]}")
            return False
        print(f"  {fixed}: exhaustive length sweep + {n}×{len(fixed)} random LOSSLESS ✓")
        return True

    def selftest(self):
        print("="*60); print("Self-Test (100% losslessness)"); print("="*60)
        for kind, ident in [("a", 1), ("a", 62), ("a", 83), ("a", 84), ("a", 168), ("a", 255), ("a", 256), ("b", 1), ("b", MAX_PAIRS)]:
            ext = _ext_for(kind, ident); parsed = _parse_ext("foo.bin" + ext)
            if parsed != (kind, ident): print(f"  FAIL ext {ext} → {parsed}"); return False
        print(f"  Extension .aXXXX round-trips: PASS  (b cap: {MAX_PAIRS})")

        # a62 100% losslessness across QUBITS settings
        print("  a62 quantum cross-QUBITS check:")
        original_qubits = self.QUBITS
        for test_qb in [16, 1024, 4400]:
            self.QUBITS = test_qb
            for L in [0, 1, 2, 7, 100, 1000, 10000]:
                d = os.urandom(L)
                enc = self.t_quantum(d)
                # simulate decode on a DIFFERENT machine: QUBITS=16 (default)
                saved_qb = self.QUBITS
                self.QUBITS = 16
                dec = self.r_quantum(enc)
                self.QUBITS = saved_qb
                if dec != d:
                    print(f"  FAIL a62 QUBITS={test_qb} len={L}"); self.QUBITS = original_qubits; return False
        self.QUBITS = original_qubits
        print("    a62 lossless across QUBITS=16/1024/4400 ✓")

        # XML seed signature check
        print("  XML seed signature check:")
        xml_test = b'<?xml version="1.0"?><root><item attr="val">hello</item></root>'
        for enc_fn, dec_fn, tag in [(_xml_encode_v2, _xml_decode_v2, "XY"),
                                     (_xml_encode_bits, _xml_decode_bits, "XZ")]:
            p = enc_fn(xml_test)
            if p is None or dec_fn(p) != xml_test:
                print(f"  FAIL {tag} round-trip"); return False
            # Signature lives in the 0x58 0x6B wrapper at offset 2..6.
            if p[:2] == b'\x58\x6B':
                corrupt = p[:2] + bytes([p[2] ^ 0xFF, p[3] ^ 0xFF, p[4] ^ 0xFF, p[5] ^ 0xFF]) + p[6:]
                try:
                    dec_fn(corrupt)
                    print(f"  FAIL {tag}: corrupted sig did NOT raise"); return False
                except TransformError:
                    pass
        print("    XML sig mismatch raises loud error ✓")

        print("  XZ wide-index (>255 seed entries) round-trip check:")
        big_test = b'<root ' + b' '.join(b'a%d="v%d"' % (i, i) for i in range(400)) + b'/>'
        p = _xml_encode_bits(big_test)
        if p is None or _xml_decode_bits(p) != big_test:
            print("  FAIL XZ wide-index round-trip"); return False
        print("    XZ varint index handles >255 entries ✓")

        print("  XZ docx-shaped round-trip check (worst case from user report):")
        docx_like = (b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                     + b''.join(b'<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com/%d" TargetMode="External"/>' % (i, i) for i in range(50))
                     + b'</Relationships>')
        p = _xml_encode_bits(docx_like)
        if p is None:
            print("  FAIL XZ docx-shaped: encoder returned None"); return False
        if _xml_decode_bits(p) != docx_like:
            print("  FAIL XZ docx-shaped: round-trip mismatch"); return False
        print("    XZ docx-shaped rels: LOSSLESS ✓")

        print("  a252-a255 small-input check:")
        for t in (252, 253, 254, 255):
            for L in (0, 1, 2, 3, 4, 5, 8, 16):
                d = os.urandom(L)
                if self.rev[t](self.fwd[t](d)) != d:
                    print(f"  FAIL a{t} len={L}"); return False
        print("    a252-a255 lossless on small inputs ✓")

        # a62 losslessness across edge cases
        self.selftest_fixed()  # includes a62, a83, a256, a84-a255 families

        huff_sample = (b'<?xml version="1.0"?>' +
                       b'<w:p><w:r><w:t>Hello, World!</w:t></w:r></w:p>' * 200)
        huff_best = self._best_huff_block(huff_sample)
        if huff_best is not None:
            if self._huff_block_decode(huff_best) != huff_sample:
                print("  huff_block: FAILED round-trip"); return False
            print(f"  huff_block: {len(huff_sample):,} → {len(huff_best):,} bytes ✓")

        for p in [b"hello world " * 20, b"\x00" * 1000, os.urandom(200)]:
            e = self.cback(p); d = self.dback(e)
            if d != p: print(f"  FAIL backend len={len(p)}"); return False
        print("  Backends: PASS")

        # Full transform sweep
        if not self.selftest_all_transforms(): return False
        if not self.selftest_all_pairs(max_pairs=MAX_PAIRS): return False

        # 4400-qubit fp sanity
        try:
            fp4400 = self._get_4400_fp()
            assert len(fp4400) == SMALL_FILE_LIMIT
            print(f"  4400-qubit fp: {len(fp4400)}B = {len(fp4400)*8} bits = 2^{len(fp4400)*8} space ✓")
        except Exception as e:
            print(f"  4400-qubit fp: FAIL {e}"); return False

        # End-to-end (flat files: some sandboxes deny writes in fresh subdirs)
        import tempfile as _tf
        td = os.getcwd()
        tag = "ppmd_selftest_%d" % os.getpid()
        src = os.path.join(td, tag + ".txt")
        dec = os.path.join(td, tag + "_decoded.txt")
        try:
            with open(src, "wb") as f: f.write(b"hello world " * 50)
            self.compress(src, selftest=True)
            outs = sorted(n for n in os.listdir(td) if n.startswith(tag + ".txt.a"))
            if not outs: print("  FAIL no output file"); return False
            out_path = os.path.join(td, outs[0])
            if not self.decompress(out_path, dec): return False
            with open(dec, "rb") as f: got = f.read()
            with open(src, "rb") as f: want = f.read()
            if got != want: print("  FAIL round-trip"); return False
        finally:
            for n in list(os.listdir(td)):
                if n.startswith(tag):
                    try: os.remove(os.path.join(td, n))
                    except Exception: pass
        print("  Round-trip via filesystem: PASS")
        print("\n[100% LOSSLESS CHECKS PASSED]")
        return True

def main():
    print(f"{PROGNAME}")
    print("* .aXXXX extension is the header")
    print(f"* 0x0000..0x00FF → single a1..a256  (+ a257 spring via internal path)")
    print(f"* 0x0100..0xFFFF → pair   b1..b{MAX_PAIRS}")
    print("* Extension: <original>.aXXXX  (XXXX = 4 hex digits)")
    print(f"* 100% LOSSLESS GUARANTEES:")
    print(f"    a62 quantum self-contained (QUBITS in blob, structural hash — no qiskit dependency)")
    print(f"    a61 XML seed-signed (mismatch raises TransformError, never silent corruption)")
    print(f"    27-case edge verify (broken transforms auto-disabled)")
    print(f"    a252-a255 delta_reverse fixed (f/r agree on n<=k)")
    print(f"    In-memory + on-disk verify before writing")
    print(f"    Raw fallback in cback (raw codec always available)")
    print(f"    spring/radix-255 backend 15 + transform a257 (lossless block radix)")
    print(f"* a84-a255  : 22 algorithm families (delta/transpose/swap/bitrev/…)")
    print(f"* Qubits    : up to {QUBIT_LIMIT}")
    print(f"* a256      : block-sweep 1..{A256_BLOCK_MAX}B × {A256_BLOCK_CANDIDATES} samples, 2^{A256_KEY_BITS} key space (never enumerated)")
    print("* Dictionaries: A-Z batches ~2_860_000 total words (_TARGET=110000/letter)")
    print("* JPQ6 ULTRAFAST Q16+4400: ALWAYS core algorithms + a62@16 + a62@4400 (separate)")
    print("* Minimal extras/pairs for speed; size protected; 100% lossless")
    print("* True 1 ns / transform is impossible; this build minimises evaluated candidates instead.")
    try:
        mp.set_start_method('fork', force=True)
        print(f"mp: fork, {N_CORES} workers (cpu_count={CPU_COUNT})")
    except (RuntimeError, ValueError):
        print(f"mp: spawn, {N_CORES} workers")
    dl = input("Download missing Google Drive dictionaries? (y/n) [n]: ").strip().lower()
    c = Compressor(try_dl=(dl == 'y'), pairs=PAIRS, qubits=QUBITS)
    while True:
        print("\nMenu:")
        print("1) Compress (JPQ6 ULTRAFAST Q16+4400)")
        print("2) Extract")
        print("3) Self-test (256 transformations, 65,280 pairs)")
        ch = input("> ").strip()
        if ch == "1":
            print("enter file")
            print("Input file 5 seconds:")
            time.sleep(5)
            f = input("Input file: ").strip()
            if not f: print("No file."); continue
            c.compress(f); print("\nDone."); return
        elif ch == "2":
            f = input("Compressed: ").strip()
            if not f: print("No file."); continue
            o = input("Output (blank=auto): ").strip()
            c.decompress(f, o)
        elif ch == "3":
            c.selftest()
        else: print("Invalid")



# (disabled in combined build) if __name__ == "__main__":
#     main()



# ═══════════════════════════════════════════════════════════════════════════
# JPQ8 INTEGRATED SECTION
# Adds JPQ7 transforms and extra pair IDs 65281..65537 after all JPQ6
# compression backends. This section is appended to the full JPQ6 source.
# ═══════════════════════════════════════════════════════════════════════════

# JPQ7 full source is included directly at the top of this file.
PAQJPCompressor = PAQJPCompressor
HAS_JPQ7 = True

JPQ8_MAGIC = 0xA9
JPQ8_PAIR_ID_START = 65281
JPQ8_PAIR_ID_END = 65537
JPQ8_PAIR_COUNT = JPQ8_PAIR_ID_END - JPQ8_PAIR_ID_START + 1  # 257
JPQ8_PAIR_TABLE_FILE = "jpq10_pairs_65537.txt"


def jpq8_pair_id_to_markers(pair_id):
    if pair_id < JPQ8_PAIR_ID_START or pair_id > JPQ8_PAIR_ID_END:
        raise ValueError(
            f"JPQ8 extra pair ID must be {JPQ8_PAIR_ID_START}..{JPQ8_PAIR_ID_END}"
        )
    index = pair_id - JPQ8_PAIR_ID_START
    a = index % 256
    b = index // 256
    return a, b


def jpq8_markers_to_pair_id(a, b):
    if not (0 <= a <= 255 and 0 <= b <= 255):
        raise ValueError("JPQ7 transform markers must be 0..255")
    index = a * 256 + b
    if index >= JPQ8_PAIR_COUNT:
        raise ValueError(
            f"pair ({a},{b}) is outside JPQ8 extra range "
            f"{JPQ8_PAIR_ID_START}..{JPQ8_PAIR_ID_END}"
        )
    return JPQ8_PAIR_ID_START + index


def jpq7_apply_pair_id(data, pair_id, transform_map):
    """Apply JPQ7 pair ID 0..65536.

    0..65535: transform pair (a, b)
    65536: identity/raw passthrough
    """
    if pair_id == 65536:
        return bytes(data)
    if pair_id < 0 or pair_id > 65535:
        raise ValueError("JPQ7 pair ID must be 0..65536")
    a = pair_id // 256
    b = pair_id % 256
    if a not in transform_map or b not in transform_map:
        raise ValueError(f"invalid JPQ7 transform pair ID {pair_id}: ({a},{b})")
    fwd_a, _ = transform_map[a]
    fwd_b, _ = transform_map[b]
    return fwd_b(fwd_a(data))


def jpq7_reverse_pair_id(data, pair_id, transform_map):
    """Reverse JPQ7 pair ID 0..65536."""
    if pair_id == 65536:
        return bytes(data)
    if pair_id < 0 or pair_id > 65535:
        raise ValueError("JPQ7 pair ID must be 0..65536")
    a = pair_id // 256
    b = pair_id % 256
    if a not in transform_map or b not in transform_map:
        raise ValueError(f"invalid JPQ7 transform pair ID {pair_id}: ({a},{b})")
    _, rev_a = transform_map[a]
    _, rev_b = transform_map[b]
    return rev_a(rev_b(data))


def jpq8_save_pair_table(filename=JPQ8_PAIR_TABLE_FILE):
    """Save exactly 65,537 JPQ7 pair IDs 0..65536 in bA-bB-ID format."""
    lines = []
    for pair_id in range(0, 65537):
        if pair_id == 65536:
            lines.append("bIDENTITY-65536")
        else:
            a = pair_id // 256
            b = pair_id % 256
            lines.append(f"b{a}-b{b}-{pair_id}")
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return filename


# ── Verified lossless envelope ─────────────────────────────────────────────
# Adds a fixed 45-byte header so every decompression can prove it restored
# the exact original: magic + original length + SHA-256(original).
JPQ8_ENVELOPE_MAGIC = b"JPQ8V\x01"
JPQ8_ENVELOPE_HEADER = len(JPQ8_ENVELOPE_MAGIC) + 8 + 32

def lossless_pack(blob, original):
    return (JPQ8_ENVELOPE_MAGIC
            + len(original).to_bytes(8, "big")
            + hashlib.sha256(original).digest()
            + blob)

def lossless_unpack(blob):
    if not blob.startswith(JPQ8_ENVELOPE_MAGIC):
        return blob, None
    if len(blob) < JPQ8_ENVELOPE_HEADER:
        raise ValueError("truncated JPQ8 verified envelope")
    n = int.from_bytes(blob[len(JPQ8_ENVELOPE_MAGIC):len(JPQ8_ENVELOPE_MAGIC)+8], "big")
    digest = blob[len(JPQ8_ENVELOPE_MAGIC)+8:JPQ8_ENVELOPE_HEADER]
    return blob[JPQ8_ENVELOPE_HEADER:], (n, digest)

JPQ8_RAW_MAGIC = b"JPQ8R\x01"

def raw_pack(original):
    return (JPQ8_RAW_MAGIC
            + len(original).to_bytes(8, "big")
            + hashlib.sha256(original).digest()
            + original)

def raw_unpack(blob):
    if not blob.startswith(JPQ8_RAW_MAGIC):
        return None
    if len(blob) < JPQ8_ENVELOPE_HEADER:
        raise ValueError("truncated JPQ8 raw recovery block")
    n = int.from_bytes(blob[len(JPQ8_RAW_MAGIC):len(JPQ8_RAW_MAGIC)+8], "big")
    digest = blob[len(JPQ8_RAW_MAGIC)+8:JPQ8_ENVELOPE_HEADER]
    data = blob[JPQ8_ENVELOPE_HEADER:]
    lossless_verify(data, (n, digest))
    return data

def lossless_verify(data, meta):
    if meta is None:
        return
    n, digest = meta
    if len(data) != n:
        raise ValueError(f"lossless check failed: length {len(data)} != {n}")
    if hashlib.sha256(data).digest() != digest:
        raise ValueError("lossless check failed: SHA-256 mismatch")


class JPQ8IntegratedCompressor:
    """
    Wraps the full JPQ6 Compressor and adds JPQ7 extra pair IDs
    65281..65537 after JPQ6 has selected its best normal result.

    JPQ6.cback() already evaluates all available backends:
    raw/store, Zstandard, PAQ, Brotli, LZMA, PPMd, ZPAQ, ccmix, cmix,
    Lepton, dictionary Zstandard, and JPQ6 spring.
    """

    def __init__(self, pairs=MAX_PAIRS, qubits=16):
        print("=" * 76)
        print("JPQ10 — FULL JPQ6 + JPQ7 DNA + extra pairs 65281..65537")
        print("=" * 76)
        print("Initialising full JPQ6 compressor...")
        self.jpq6 = Compressor(pairs=pairs, qubits=qubits)

        if not HAS_JPQ7:
            raise RuntimeError(
                "JPQ7.py must be in the same folder as this combined file."
            )

        print("Initialising JPQ7 transform map...")
        self.jpq7 = PAQJPCompressor()
        self.transform_map = self.jpq7._build_transform_map()
        print(f"JPQ7 transforms loaded: {len(self.transform_map)}")
        print("JPQ7 DNA_ENCODING_TABLE included: True")
        print(
            f"JPQ8 extra pair IDs: {JPQ8_PAIR_ID_START}..{JPQ8_PAIR_ID_END} "
            f"({JPQ8_PAIR_COUNT} pairs)"
        )

    def apply_extra_pair(self, data, pair_id):
        if pair_id in (65536, 65537):
            return bytes(data)
        a, b = jpq8_pair_id_to_markers(pair_id)
        if a not in self.transform_map or b not in self.transform_map:
            raise ValueError(
                f"invalid JPQ7 transform pair ID {pair_id}: ({a},{b})"
            )
        fwd_a, _ = self.transform_map[a]
        fwd_b, _ = self.transform_map[b]
        return fwd_b(fwd_a(data))

    def reverse_extra_pair(self, data, pair_id):
        if pair_id in (65536, 65537):
            return bytes(data)
        a, b = jpq8_pair_id_to_markers(pair_id)
        if a not in self.transform_map or b not in self.transform_map:
            raise ValueError(
                f"invalid JPQ7 transform pair ID {pair_id}: ({a},{b})"
            )
        _, rev_a = self.transform_map[a]
        _, rev_b = self.transform_map[b]
        return rev_a(rev_b(data))

    def compress_extra_pair(self, data, pair_id):
        transformed = self.apply_extra_pair(data, pair_id)
        compressed = self.jpq6.cback(transformed)
        if compressed is None:
            return None

        restored_backend = self.jpq6.dback(compressed)
        if restored_backend is None:
            return None

        try:
            restored = self.reverse_extra_pair(restored_backend, pair_id)
        except Exception:
            return None

        if restored != data:
            return None

        return (
            bytes([JPQ8_MAGIC])
            + pair_id.to_bytes(4, "big")
            + compressed
        )

    def compress_bytes(self, data, try_extra_pairs=True, progress=True):
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("data must be bytes")
        data = bytes(data)

        print("\n[Stage 1] Running full JPQ6 compression...")
        jpq6_result = self.jpq6.compress_bytes(data)

        if not isinstance(jpq6_result, (bytes, bytearray)):
            raise RuntimeError("JPQ6 did not return a bytes-like result")

        best_blob = bytes(jpq6_result)
        best_size = len(best_blob)
        best_label = "JPQ6 normal best"
        print(f"JPQ6 result: {len(data)} -> {best_size} bytes")

        if not try_extra_pairs:
            return best_blob

        print(
            f"\n[Stage 2] Trying JPQ7 extra pair IDs "
            f"{JPQ8_PAIR_ID_START}..{JPQ8_PAIR_ID_END} "
            f"through all JPQ6 backends..."
        )
        started = time.time()

        for number, pair_id in enumerate(
            range(JPQ8_PAIR_ID_START, JPQ8_PAIR_ID_END + 1), 1
        ):
            try:
                candidate = self.compress_extra_pair(data, pair_id)
            except Exception as exc:
                candidate = None
                if progress:
                    print(
                        f"  pair {pair_id} error: "
                        f"{type(exc).__name__}: {exc}"
                    )

            if candidate is not None and len(candidate) < best_size:
                best_size = len(candidate)
                best_blob = candidate
                best_label = f"JPQ8 extra pair {pair_id}"

            if progress and number % 25 == 0:
                print(
                    f"  {number}/{JPQ8_PAIR_COUNT} extra pairs checked | "
                    f"best={best_label} | {best_size} bytes | "
                    f"{time.time() - started:.1f}s",
                    flush=True,
                )

        print(f"\nWinner: {best_label}")
        print(f"Final size: {best_size} bytes")
        return best_blob

    def decompress_bytes(self, blob):
        if not blob:
            raise ValueError("empty compressed blob")

        if blob[0] == JPQ8_MAGIC:
            if len(blob) < 6:
                raise ValueError("truncated JPQ8 extra-pair container")

            pair_id = int.from_bytes(blob[1:5], "big")
            jpq6_blob = blob[5:]

            backend_result = self.jpq6.dback(jpq6_blob)
            if backend_result is None:
                raise ValueError("JPQ6 backend decompression failed")

            return self.reverse_extra_pair(backend_result, pair_id)

        raise ValueError(
            "Normal JPQ6 blobs use the .aXXXX filename header; "
            "use decompress_file() for JPQ6 fallback results."
        )

    def _decode_any(self, blob):
        """Decode either a JPQ8 extra-pair blob or a normal JPQ6 raw blob."""
        if blob[:1] == bytes([JPQ8_MAGIC]):
            return self.decompress_bytes(blob)
        out = self.jpq6.dback(blob)
        if out is None:
            raise ValueError("JPQ6 backend decode failed")
        return out

    def compress_file(
        self, infile, outfile, try_extra_pairs=True
    ):
        with open(infile, "rb") as f:
            data = f.read()

        blob = self.compress_bytes(
            data,
            try_extra_pairs=try_extra_pairs,
        )

        # ALWAYS LOSSLESS: verify the candidate against the source itself.
        # If the compressor cannot reproduce the input, store an exact raw
        # recovery block instead.  This makes losslessness unconditional.
        try:
            check = self._decode_any(blob)
        except Exception:
            check = None

        if check != data:
            blob = raw_pack(data)
            print("  NOTE: compressor result did not verify; stored raw recovery block.")
        else:
            blob = lossless_pack(blob, data)

        with open(outfile, "wb") as f:
            f.write(blob)

        saved = (1 - len(blob) / len(data)) * 100 if data else 0.0
        print(f"\nSaved: {infile} -> {outfile}")
        print(
            f"Size: {len(data)} -> {len(blob)} bytes "
            f"({saved:.2f}% saved)"
        )

    def decompress_file(self, infile, outfile):
        with open(infile, "rb") as f:
            blob = f.read()

        # ALWAYS LOSSLESS: exact raw recovery block takes priority.
        _raw = raw_unpack(blob)
        if _raw is not None:
            with open(outfile, "wb") as f:
                f.write(_raw)
            print(
                f"Decompressed {len(blob)} -> {len(_raw)} bytes -> {outfile}"
                "  [RAW SHA-256 OK]"
            )
            return

        # Strip and remember the verification header.
        try:
            blob, _meta = lossless_unpack(blob)
        except Exception as exc:
            raise ValueError(f"verified envelope error: {exc}") from exc

        if len(blob) >= 1 and blob[0] == JPQ8_MAGIC:
            data = self.decompress_bytes(blob)
            lossless_verify(data, _meta)
            with open(outfile, "wb") as f:
                f.write(data)
            print(
                f"Decompressed {len(blob)} -> {len(data)} bytes -> {outfile}"
                + ("  [SHA-256 OK]" if _meta else "")
            )
            return

        # JPQ6 normal blobs require an .aXXXX extension for its header.
        temp_in = infile + ".a1"
        with open(temp_in, "wb") as f:
            f.write(blob)

        try:
            ok = self.jpq6.decompress(temp_in, outfile)
            if not ok:
                raise ValueError("JPQ6 fallback decompression failed")
        finally:
            try:
                os.remove(temp_in)
            except OSError:
                pass

        if _meta is not None:
            with open(outfile, "rb") as f:
                restored = f.read()
            try:
                lossless_verify(restored, _meta)
            except Exception:
                try:
                    os.remove(outfile)
                except OSError:
                    pass
                raise
            print("  [SHA-256 OK]")

    def selftest(self, full=False):
        print("\n" + "=" * 76)
        print("JPQ10 LOSSLESSNESS SELF-TEST")
        print("=" * 76)
        print(
            f"JPQ7 transformations: {len(self.transform_map)} (0..255)"
        )
        print(
            f"JPQ7 pairs checked: 65,537 (0..65536)"
        )
        print(
            "Mode: "
            + ("FULL — all 257 extra pairs" if full else "FAST — sampled")
        )

        samples = [
            b"",
            b"A",
            b"JPQ8 integrated lossless test",
            bytes((i * 37 + 11) % 256 for i in range(64)),
            bytes((i * 91 + 7) % 256 for i in range(256)),
        ]

        print("\n[Phase 1] JPQ7 transformation round trips")
        transform_passed = 0
        transform_failed = []

        for marker in sorted(self.transform_map.keys()):
            fwd, rev = self.transform_map[marker]
            ok = True
            error = None

            for data in samples:
                try:
                    if rev(fwd(data)) != data:
                        ok = False
                        error = f"mismatch at size {len(data)}"
                        break
                except Exception as exc:
                    ok = False
                    error = f"{type(exc).__name__}: {exc}"
                    break

            if ok:
                transform_passed += 1
            else:
                transform_failed.append((marker, error))

        print(f"Transform result: {transform_passed}/256 passed")

        # Option 3 checks all 65,537 JPQ7 pair IDs:
        # 0..65535 are transform pairs (a,b)
        # 65536 is the identity/raw passthrough pair
        pair_ids = range(0, 65537)

        print(
            f"\n[Phase 2] JPQ7 pair round trips "
            f"({len(pair_ids)} pairs)"
        )
        pair_passed = 0
        pair_failed = []

        for pair_id in pair_ids:
            ok = True
            error = None

            for data in samples:
                try:
                    transformed = jpq7_apply_pair_id(
                        data, pair_id, self.transform_map
                    )
                    restored = jpq7_reverse_pair_id(
                        transformed, pair_id, self.transform_map
                    )
                    if restored != data:
                        ok = False
                        error = f"mismatch at size {len(data)}"
                        break
                except Exception as exc:
                    ok = False
                    error = f"{type(exc).__name__}: {exc}"
                    break

            if ok:
                pair_passed += 1
            else:
                pair_failed.append((pair_id, error))

        print(
            f"Extra pair result: {pair_passed}/{len(pair_ids)} passed"
        )

        print("\n[Phase 3] JPQ6 + JPQ8 extra-pair end-to-end test")
        data = b"JPQ8 integrated compression test. " * 30

        try:
            blob = self.compress_bytes(
                data,
                try_extra_pairs=True,
                progress=True,
            )
            restored = self.decompress_bytes(blob)
            e2e_ok = restored == data
        except Exception as exc:
            print(f"End-to-end error: {type(exc).__name__}: {exc}")
            e2e_ok = False

        print(
            "End-to-end result: "
            + ("PASS" if e2e_ok else "FAIL")
        )

        all_ok = (
            transform_passed == 256
            and not pair_failed
            and e2e_ok
        )

        if transform_failed:
            print("\nFailed transformations:")
            for marker, error in transform_failed[:20]:
                print(f"  {marker}: {error}")

        if pair_failed:
            print("\nFailed extra pairs:")
            for pair_id, error in pair_failed[:20]:
                print(f"  {pair_id}: {error}")

        print("\n" + "=" * 76)
        print(
            "SELF-TEST "
            + ("PASSED — 100% LOSSLESS" if all_ok else "FAILED")
        )
        print("=" * 76)
        return all_ok



# ═══════════════════════════════════════════════════════════════════════════
# JPQ10 B-FORMAT SECTION  (marker in file name .b0..b255, 4 header bytes removed)
#   flag byte = JPQ6 backend id 0..15 (1 = zstd magic removed, 3 = PAQ 00 63 00 00 header
#   and FF FF FF tail removed, 4..15 = brotli, lzma, ppmd, zpaq, ccmx, cmix, lepton, spring).  Embedded as an isolated module so its
#   names never collide with the JPQ6 / JPQ7 code above.
# ═══════════════════════════════════════════════════════════════════════════
JPQ10_BFORMAT_SRC = r'''#!/usr/bin/env python3
"""
JPQ10 b-format: marker in file name (.b0..b255) + 1 flag byte = JPQ6 backend id.
Header bytes removed: zstd magic 28 B5 2F FD (id 1); PAQ 00 63 00 00 ... FF FF FF (id 3).
Backend ids (identical to JPQ6): 0 raw, 1 zstd, 2 paq, 3 paq-stripped, 4 brotli, 5 lzma,
6/7/9 lzma-raw, 8 ppmd, 10 zpaq, 11 zstd-dict, 12 ccmx, 13 cmix, 14 lepton, 15 spring.
"""
import sys, os, re, random, time
import importlib, subprocess
def _ai(mod):
    try:
        return importlib.import_module(mod)
    except ImportError:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--no-input', mod])
        importlib.invalidate_caches()
        return importlib.import_module(mod)
np = _ai('numpy')
zstd = _ai('zstandard')
try:
    import paq
except ImportError:
    paq = None

H00 = b"\x00\x63\x00\x00"
HZS = b"\x28\xB5\x2F\xFD"
PAQ_LIMIT = 1 << 20
USE_PAQ = True       # PAQ used when installed (same as JPQ6)
PRIMES = [p for p in range(2, 256) if all(p % d for d in range(2, int(p ** .5) + 1))]
PI_DIGITS = [79, 17, 111]

def _tab(f): return np.array([f(i) & 255 for i in range(256)], dtype=np.uint8)
def _arr(d): return np.frombuffer(d, dtype=np.uint8).copy()
def _lut(d, t): return t[np.frombuffer(d, dtype=np.uint8)].tobytes()

def _fib(n):
    a, b, r = 0, 1, []
    for _ in range(n): r.append(a & 255); a, b = b, a + b
    return r
FIB256 = np.array(_fib(256), dtype=np.uint8)

def _seedtab(m):
    rng = random.Random(m * 7919 + 13)
    return np.array([rng.randint(1, 255) for _ in range(256)], dtype=np.uint8)

def _perm(seed):
    sub = list(range(256)); random.Random(seed).shuffle(sub)
    inv = [0] * 256
    for i, v in enumerate(sub): inv[v] = i
    return _tab(lambda b: sub[b]), _tab(lambda b: inv[b])

_K1 = 0
for _p in PRIMES:
    _K1 ^= (_p if _p != 2 else max(1, -(-_p // 4096) % 256)) & 255
_K1 = _K1 or 0x5A

def make_transforms():
    T = {0: (lambda d: d, lambda d: d)}

    def x3(d):
        a = _arr(d); a[::3] ^= _K1; return a.tobytes()
    T[1] = (x3, x3)

    def pos_sub(d, s):
        a = _arr(d).astype(np.int16); i = (np.arange(len(a)) % 256).astype(np.int16)
        return ((a + s * i) & 255).astype(np.uint8).tobytes()
    T[2] = (lambda d: pos_sub(d, -1), lambda d: pos_sub(d, 1))

    inv = _tab(lambda b: b ^ 0xFF)
    T[3] = (lambda d: _lut(d, inv), lambda d: _lut(d, inv))

    rl = _tab(lambda b: (b << 3) | (b >> 5))
    rr = _tab(lambda b: (b >> 3) | (b << 5))
    T[4] = (lambda d: _lut(d, rl), lambda d: _lut(d, rr))

    pf, pr = _perm(42)
    T[5] = (lambda d: _lut(d, pf), lambda d: _lut(d, pr))

    def pixor(d):
        a = _arr(d); a ^= np.resize(np.array(PI_DIGITS, dtype=np.uint8), len(a)); return a.tobytes()
    T[6] = (pixor, pixor)

    def padd(d, s):
        a = _arr(d).astype(np.int16); k = np.resize(np.array(PI_DIGITS, dtype=np.int16), len(a))
        return ((a + s * k) & 255).astype(np.uint8).tobytes()
    T[7] = (lambda d: padd(d, 1), lambda d: padd(d, -1))

    def fadd(d, s):
        a = _arr(d).astype(np.int16); f = np.resize(FIB256, len(a)).astype(np.int16)
        return ((a + s * f) & 255).astype(np.uint8).tobytes()
    T[8] = (lambda d: fadd(d, 1), lambda d: fadd(d, -1))

    def mk(m):
        tab = _seedtab(m)
        def f(d):
            a = _arr(d); a ^= np.resize(tab, len(a)); return a.tobytes()
        return (f, f)
    for m in range(9, 256): T[m] = mk(m)
    return T

TRANSFORMS = make_transforms()

# ---- backend: JPQ6's 14-algorithm cback/dback when hooked, else built-in zstd/PAQ ----
HOOK_ENC = None      # set by JPQ10_COMBINED: Compressor.cback
HOOK_DEC = None      # set by JPQ10_COMBINED: Compressor.dback
PAQ_HDR = b"\x00\x63\x00\x00"
PAQ_TAIL = b"\xff\xff\xff"

def backend_encode(d):
    if HOOK_ENC is not None:
        return HOOK_ENC(d)
    cands = [b"\x00" + d]
    z = zstd.ZstdCompressor(level=22).compress(d)
    cands.append(b"\x01" + (z[4:] if z.startswith(HZS) else z))
    if USE_PAQ and paq is not None and len(d) <= PAQ_LIMIT:
        try:
            p = paq.compress(d)
            if len(p) >= 7 and p[:4] == PAQ_HDR and p[-3:] == PAQ_TAIL:
                cands.append(b"\x03" + p[4:-3])
            else:
                cands.append(b"\x02" + p)
        except Exception:
            pass
    return min(cands, key=len)

def backend_decode(b):
    if not b: raise ValueError("empty payload")
    if HOOK_DEC is not None:
        r = HOOK_DEC(b)
        if r is None: raise ValueError("backend decode failed (flag %d)" % b[0])
        return r
    f, p = b[0], b[1:]
    if f == 0: return p
    if f == 1: return zstd.ZstdDecompressor().decompress(HZS + p)
    if f == 2: return paq.decompress(p)
    if f == 3: return paq.decompress(PAQ_HDR + p + PAQ_TAIL)
    raise ValueError("flag %d needs the JPQ6 backends (run through JPQ10_COMBINED.py)" % f)

def compress_bytes(data, markers=range(256)):
    best = None
    for m in markers:
        fwd, rev = TRANSFORMS[m]
        try:
            t = fwd(data)
            if rev(t) != data: continue
            blob = backend_encode(t)
            if backend_decode(blob) != t: continue
        except Exception:
            continue
        if best is None or len(blob) < len(best[1]): best = (m, blob)
    if best is None: raise RuntimeError("no marker produced a verified result")
    return best

def decompress_bytes(blob, marker):
    return TRANSFORMS[marker][1](backend_decode(blob))

def compress_file(path, fast=False):
    data = open(path, "rb").read()
    if not data: raise SystemExit("empty file")
    t0 = time.time()
    m, blob = compress_bytes(data, range(9) if fast else range(256))
    out = "%s.b%d" % (path, m)
    open(out, "wb").write(blob)
    print("%s -> %s : %d -> %d bytes (%.2f%%), marker %d, flag %02X, %.1fs"
          % (path, out, len(data), len(blob), 100.0 * len(blob) / len(data), m, blob[0], time.time() - t0))

def decompress_file(path, out=None):
    mt = re.search(r"\.b(\d{1,3})$", path)
    if not mt or int(mt.group(1)) > 255:
        raise SystemExit("file name must end with .b0 ... .b255")
    data = decompress_bytes(open(path, "rb").read(), int(mt.group(1)))
    out = out or path[:mt.start()] + ".out"
    open(out, "wb").write(data)
    print("restored %s (%d bytes)" % (out, len(data)))

def selftest():
    rng = random.Random(1); ok = True
    for size in (1, 2, 3, 5, 16, 255, 256, 257, 1000):
        d = bytes(rng.randrange(256) for _ in range(size))
        for m in range(256):
            f, r = TRANSFORMS[m]
            if r(f(d)) != d: print("FAIL marker", m, "size", size); ok = False
    d = b"hello world " * 300
    for m in (0, 37, 255):
        mm, blob = compress_bytes(d, [m])
        if decompress_bytes(blob, mm) != d: print("FAIL e2e", m); ok = False
    print("ALL 256 MARKERS LOSSLESS" if ok else "FAILURES")
    return ok
'''

_JPQ10_COMP = None

def jpq10_comp(try_dl=None):
    """One shared JPQ6 Compressor (same settings as the JPQ6 menu: PAIRS / QUBITS)."""
    global _JPQ10_COMP
    if _JPQ10_COMP is None:
        if try_dl is None:
            try_dl = os.environ.get("JPQ_NO_DOWNLOAD", "0") == "0"
        _JPQ10_COMP = Compressor(try_dl=try_dl,
                                 pairs=globals().get("PAIRS", MAX_PAIRS),
                                 qubits=globals().get("QUBITS", 16))
    return _JPQ10_COMP

_JPQ10_B_MODULE = None

def jpq10_b():
    """Return the isolated b-format module (built on first use)."""
    global _JPQ10_B_MODULE
    if _JPQ10_B_MODULE is None:
        import types
        mod = types.ModuleType("jpq10_bformat")
        exec(compile(JPQ10_BFORMAT_SRC, "<jpq10_bformat>", "exec"), mod.__dict__)
        # use the full 14-algorithm JPQ6 backend set (raw, zstd, brotli, lzma, ppmd, paq,
        # zpaq, ccmx, cmix, lepton, spring ...) with its built-in round-trip check
        try:
            _c = jpq10_comp()
            mod.HOOK_ENC, mod.HOOK_DEC = _c.cback, _c.dback
        except Exception as ex:
            print("JPQ6 backends unavailable, using built-in zstd/PAQ:", ex)
        _JPQ10_B_MODULE = mod
    return _JPQ10_B_MODULE


def jpq10_full_selftest(sizes=(0, 1, 2, 3, 8, 64, 255, 256, 257)):
    """Option 3: 512 transformations (256 b-format + 256 PAQJP) and 65,537 pairs."""
    import random as _r, time as _t
    t0 = _t.time(); ok = True
    print("=" * 72)
    print("JPQ10 FULL SELF-TEST: 512 transformations + 65,537 pairs")
    print("=" * 72)
    rng = _r.Random(2024)
    inputs = [bytes(rng.randrange(256) for _ in range(n)) for n in sizes]
    inputs.append(bytes(range(256)))

    b = jpq10_b()
    bad = []
    for m in range(256):
        f, r = b.TRANSFORMS[m]
        for d in inputs:
            try:
                if r(f(d)) != d: bad.append(("b-format", m, len(d)))
            except Exception as e:
                bad.append(("b-format", m, "%s: %s" % (type(e).__name__, e)))
    print("Part 1: b-format transformations 0..255   : %d/256 OK" % (256 - len({x[1] for x in bad})))
    ok &= not bad
    nb1 = len(bad)

    comp = PAQJPCompressor()
    tm = dict(comp._build_transform_map())
    tm[255] = (lambda d: bytes(d), lambda d: bytes(d))        # 255 = raw passthrough
    for m in range(256):
        f, r = tm[m]
        for d in inputs:
            try:
                if r(f(d)) != d: bad.append(("PAQJP", m, len(d)))
            except Exception as e:
                bad.append(("PAQJP", m, "%s: %s" % (type(e).__name__, e)))
    print("Part 2: PAQJP transformations 0..255      : %d/256 OK" % (256 - len({x[1] for x in bad[nb1:]})))
    ok &= len(bad) == nb1

    data = bytes([0, 1, 2, 250, 255, 17, 99, 128])
    pbad = []
    for a in range(256):
        fa = tm[a][0](data)
        for c in range(256):
            pid = a * 256 + c
            try:
                if tm[a][1](tm[c][1](tm[c][0](fa))) != data: pbad.append(pid)
            except Exception:
                pbad.append(pid)
        if (a + 1) % 64 == 0:
            print("   pairs checked: %d/65537" % ((a + 1) * 256))
    try:                                   # pair 65536 = identity / raw passthrough
        if jpq7_reverse_pair_id(jpq7_apply_pair_id(data, 65536, tm), 65536, tm) != data: pbad.append(65536)
    except Exception:
        pbad.append(65536)
    print("Part 3: pairs 0..65536                    : %d/65537 OK" % (65537 - len(pbad)))
    ok &= not pbad

    for x in bad[:20]: print("  FAIL", x)
    for x in pbad[:20]: print("  FAIL pair", x)
    print("-" * 72)
    print(("ALL 512 TRANSFORMATIONS AND 65,537 PAIRS PASSED" if ok else "FAILURES DETECTED")
          + "  (%.1fs)" % (_t.time() - t0))
    return ok


def _jpq10_tmap():
    """PAQJP transform map 0..255 (255 = raw passthrough / identity)."""
    tm = dict(PAQJPCompressor()._build_transform_map())
    tm[255] = (lambda d: bytes(d), lambda d: bytes(d))
    return tm

def jpq10_pair_ext(pid):
    """PAQJP pair id -> extension: p0000..pffff, identity (65536) = p10000."""
    return "p%04x" % pid

def jpq10_ext_to_pair(ext):
    import re as _re
    m = _re.fullmatch(r"p([0-9a-fA-F]{4,5})", ext)
    if not m: return None
    v = int(m.group(1), 16)
    return v if v <= 65536 else None

def jpq10_search_pairs(path, top=8, sample=512, exhaustive=False):
    """Option 1: search transformations + pairs. Profile JPQ_PROFILE=256 (default): 256 b-format transformations + 65,280 pairs (IDs 256..65535); JPQ_PROFILE=512: 512 transformations + 65,537 pairs.
       512 transformations = 256 b-format markers (.b0..b255) + 256 PAQJP singles.
       65,537 pairs        = PAQJP pair IDs 0..65536 (.p0000..pffff, identity .p10000); pair a*256+b applies a then b,
                             65536 = identity.  Singles 0..255 of PAQJP are pair IDs 0..255.
       Every transform/pair is scored on the first `sample` bytes (zlib), unique outputs only;
       the best `top` are then compressed on the whole file with every JPQ6 backend and
       verified.  exhaustive=True fully compresses ALL candidates (extremely slow)."""
    import zlib as _z, time as _t
    data = open(path, "rb").read()
    if not data: raise SystemExit("empty file")
    b = jpq10_b(); tm = _jpq10_tmap()
    smp = data[:sample]; t0 = _t.time()
    score = {}                       # sample-output -> (size, [candidate keys])
    def add(key, out):
        e = score.get(out)
        if e is None: score[out] = [len(_z.compress(out, 6)), [key]]
        else: e[1].append(key)

    print("[1/3] scoring 256 b-format markers ...")
    for m in range(256): add(("b", m), b.TRANSFORMS[m][0](smp))
    prof = os.environ.get("JPQ_PROFILE", "256")
    if prof == "256": print("[2/3] scoring 65,280 pairs (PAQJP IDs 256..65535, a->b) ...")
    else: print("[2/3] scoring 65,537 pairs (PAQJP a->b, incl. 512-transformation set) ...")
    fa = {}
    for a in (range(1, 256) if prof == "256" else range(256)):
        fa[a] = tm[a][0](smp)
        for c in range(256):
            add(("q", a * 256 + c), tm[c][0](fa[a]))
        if (a + 1) % 32 == 0:
            print("   %d/65536 pairs scored (%.0fs, %d unique outputs)" % ((a + 1) * 256, _t.time() - t0, len(score)))
    if prof != "256": add(("q", 65536), smp)
    ranked = sorted(score.values(), key=lambda e: e[0])
    cands = []
    for size, keys in ranked:
        keys.sort(key=lambda k: (k[0] != "b", k[1]))   # prefer cheap b-format / low ids
        cands.append(keys[0])
    if not exhaustive: cands = cands[:top]
    print("[3/3] full compression of %d candidate(s) ..." % len(cands))

    def fwd(key, d):
        return b.TRANSFORMS[key[1]][0](d) if key[0] == "b" else jpq7_apply_pair_id(d, key[1], tm)
    def rev(key, d):
        return b.TRANSFORMS[key[1]][1](d) if key[0] == "b" else jpq7_reverse_pair_id(d, key[1], tm)

    best = None
    for n, key in enumerate(cands, 1):
        try:
            tr = fwd(key, data)
            if rev(key, tr) != data: continue
            blob = b.backend_encode(tr)
            if rev(key, b.backend_decode(blob)) != data: continue
        except Exception as e:
            print("   skip", key, type(e).__name__, e); continue
        if best is None or len(blob) < len(best[1]): best = (key, blob)
        print("   %d/%d %s%d -> %d bytes (best %d)" % (n, len(cands), key[0], key[1], len(blob), len(best[1])))
    if best is None: raise RuntimeError("no verified candidate")
    key, blob = best
    out = "%s.b%d" % (path, key[1]) if key[0] == "b" else "%s.%s" % (path, jpq10_pair_ext(key[1]))
    open(out, "wb").write(blob)
    print("%s: %d -> %d bytes (%.2f%%) saved as %s  [%.1fs]" %
          (path, len(data), len(blob), 100.0 * len(blob) / len(data), out, _t.time() - t0))
    return out

def jpq10_image_kind(data, path=""):
    """'jpeg' / 'png' / 'bmp' / None from magic bytes (extension as fallback)."""
    ext = os.path.splitext(path)[1].lower()
    if data[:3] == b"\xff\xd8\xff" or (data[:2] == b"\xff\xd8" and ext in (".jpg", ".jpeg", ".jpe")): return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if data[:2] == b"BM" and len(data) > 26 and ext in (".bmp", ".dib", ""): return "bmp"
    return None

def jpq10_image_candidates(path, data, kind):
    """JPQ6-style image handling:  JPEG -> Lepton, then cmix on the Lepton stream.
       PNG / BMP -> cmix on the file.  Results: file.lep, file.lcm, file.cmx (all verified)."""
    c = jpq10_comp(); out = []
    def save(ext, blob):
        f = path + "." + ext
        open(f, "wb").write(blob); out.append((len(blob), f))
        print("  %-4s -> %d bytes" % (ext, len(blob)))
    lep = None
    if kind == "jpeg":
        if HAS_LEPTON:
            try:
                lep = c._leptonc(data)
                if lep and c._leptond(lep) == data:
                    save("lep", lep)
                else: lep = None
            except Exception as e:
                print("  lepton failed:", type(e).__name__, e); lep = None
        else:
            print("  lepton_jpeg_python not installed (pip install lepton_jpeg_python)")
    if HAS_CMIX:
        src = lep if lep is not None else data
        try:
            cm = c._cmixc(src, force=True)
            if cm and c._cmixd(cm, force=True) == src:
                save("lcm" if lep is not None else "cmx", cm)
        except Exception as e:
            print("  cmix failed:", type(e).__name__, e)
    else:
        print("  cmix not installed - skipping the cmix-after-%s step" % ("lepton" if kind == "jpeg" else "file"))
    return out

def jpq10_image_decompress(path, out=None):
    c = jpq10_comp(); ext = path.rsplit(".", 1)[-1].lower()
    blob = open(path, "rb").read()
    if ext == "lcm":   data = c._leptond(c._cmixd(blob, force=True))
    elif ext == "lep": data = c._leptond(blob)
    else:              data = c._cmixd(blob, force=True)
    if data is None: raise RuntimeError("image decode failed")
    out = out or path.rsplit(".", 1)[0] + ".out"
    open(out, "wb").write(data); print("restored %s (%d bytes)" % (out, len(data)))

def jpq10_lepton_pairs(path, data, top=8, sample=512, exhaustive=False):
    """JPEG: Lepton first, then the 512-transformation / 65,537-pair search + all backends on the
       Lepton stream.  Result: file.lp_bN or file.lp_pXXXX (verified end to end)."""
    import re as _re
    c = jpq10_comp()
    if not HAS_LEPTON: print("  lepton_jpeg_python not installed - Lepton+pairs skipped"); return None
    lep = c._leptonc(data)
    if not lep or c._leptond(lep) != data: print("  lepton failed on this JPEG"); return None
    tmp = path + ".lepstream"; open(tmp, "wb").write(lep)
    print("  Lepton stream: %d -> %d bytes; now 512 transformations + 65,537 pairs on it" % (len(data), len(lep)))
    try:
        res = jpq10_search_pairs(tmp, top=top, sample=sample, exhaustive=exhaustive)
        suffix = res[len(tmp) + 1:]
        final = path + ".lp_" + suffix
        os.replace(res, final)
    finally:
        try: os.remove(tmp)
        except OSError: pass
    chk = path + ".lpchk"
    try:
        jpq10_lepton_pairs_decode(final, chk)
        ok = open(chk, "rb").read() == data
    finally:
        if os.path.exists(chk): os.remove(chk)
    if not ok:
        os.remove(final); print("  Lepton+pairs verification FAILED - discarded"); return None
    print("  verified:", final, os.path.getsize(final), "bytes")
    return final

def jpq10_lepton_pairs_decode(path, out=None):
    import re as _re, shutil as _sh
    m = _re.search(r"\.lp_(b\d+|p[0-9a-fA-F]{4,5})$", path)
    base = path[:m.start()]
    tmp = base + ".lepstream." + m.group(1); _sh.copyfile(path, tmp); tmp2 = base + ".lepstream.out"
    try:
        jpq10_decompress_any(tmp, tmp2)
        data = jpq10_comp()._leptond(open(tmp2, "rb").read())
    finally:
        for f in (tmp, tmp2):
            if os.path.exists(f): os.remove(f)
    if data is None: raise RuntimeError("lepton decode failed")
    out = out or base + ".out"
    open(out, "wb").write(data); print("restored %s (%d bytes)" % (out, len(data)))

def jpq10_compress_all(path, top=8, sample=512, exhaustive=False):
    """Option 1.  Stage A = the full JPQ6 compressor (same algorithms, same result, file.aXXXX /
    file.bXXXX).  Stage B = 512 transformations + 65,537 pairs search (file.bN / file.pXXXX).
    The smallest verified result is kept, so the size is never worse than JPQ6."""
    import glob as _g, re as _re, time as _t
    size_in = os.path.getsize(path)
    cands = []                                   # (size, filename)
    stamp = _t.time() - 1
    print("=" * 72); print("STAGE A: full JPQ6 compression"); print("=" * 72)
    try:
        jpq10_comp().compress(path)
        for f in _g.glob(_g.escape(path) + ".*"):
            if _re.search(r"\.[ab][0-9a-fA-F]{4}$", f) and os.path.getmtime(f) >= stamp:
                cands.append((os.path.getsize(f), f))
    except Exception as e:
        print("JPQ6 stage failed:", type(e).__name__, e)
    data0 = open(path, "rb").read(); kind = jpq10_image_kind(data0, path)
    if kind and (os.environ.get("JPQ_IMG_EXTRA", "0") == "1" or (kind == "jpeg" and os.environ.get("JPQ_LEPTON_CMIX", "1") == "1")):
        print("=" * 72); print("IMAGE (%s): Lepton -> cmix pipeline" % kind); print("=" * 72)
        try: cands += jpq10_image_candidates(path, data0, kind)
        except Exception as e: print("Image stage failed:", type(e).__name__, e)
    if kind == "jpeg" and os.environ.get("JPQ_LEPTON_PAIRS", "1") == "1":
        print("=" * 72); print("JPEG: Lepton -> 512 transformations + 65,537 pairs -> all backends"); print("=" * 72)
        try:
            f = jpq10_lepton_pairs(path, data0, top=top, sample=sample, exhaustive=exhaustive)
            if f: cands.append((os.path.getsize(f), f))
        except Exception as e: print("Lepton+pairs stage failed:", type(e).__name__, e)
    if kind and os.environ.get("JPQ_IMG_SEARCH", "0") == "0":
        print("(images: JPQ6 .aNNNN format only; JPQ_IMG_SEARCH=1 adds pair search, JPQ_IMG_EXTRA=1 adds .lep/.lcm/.cmx)")
    else:
        print("=" * 72); print("STAGE B: 512 transformations + 65,537 pairs"); print("=" * 72)
        try:
            f = jpq10_search_pairs(path, top=top, sample=sample, exhaustive=exhaustive)
            cands.append((os.path.getsize(f), f))
        except Exception as e:
            print("Search stage failed:", type(e).__name__, e)
    if not cands: raise RuntimeError("nothing was produced")
    cands.sort()
    best = cands[0]
    for sz, f in cands[1:]:
        try: os.remove(f)
        except OSError: pass
    print("-" * 72)
    for sz, f in cands: print("  %-40s %d bytes" % (os.path.basename(f), sz))
    print("WINNER: %s  %d -> %d bytes (%.2f%%)" % (best[1], size_in, best[0], 100.0 * best[0] / size_in if size_in else 0))
    return best[1]

def jpq10_decompress_any(path, out=None):
    """file.aXXXX / file.bXXXX (4 hex)  -> JPQ6 decoder
       file.pXXXX                      -> PAQJP pair id
       file.bN (N = 0..255)            -> b-format marker
       file.lp_bN / .lp_pXXXX          -> JPEG: Lepton + pair search
       file.lep / .lcm / .cmx          -> image pipeline (Lepton, Lepton+cmix, cmix)"""
    import re as _re
    if _re.search(r"\.lp_(b\d+|p[0-9a-fA-F]{4,5})$", path):
        return jpq10_lepton_pairs_decode(path, out)
    if path.lower().endswith((".lep", ".lcm", ".cmx")):
        return jpq10_image_decompress(path, out)
    if _re.search(r"\.[ab][0-9a-fA-F]{4}$", path):
        return jpq10_comp().decompress(path, out or "")
    m = _re.search(r"\.(p[0-9a-fA-F]{4,5})$", path)
    pid = jpq10_ext_to_pair(m.group(1)) if m else None
    if pid is None:
        return jpq10_b().decompress_file(path, out)
    b = jpq10_b()
    data = jpq7_reverse_pair_id(b.backend_decode(open(path, "rb").read()), pid, _jpq10_tmap())
    out = out or path[:m.start()] + ".out"
    open(out, "wb").write(data)
    print("restored %s (%d bytes)" % (out, len(data)))

# ═══════════════════════════════════════════════════════════════════════════
# JPQ6 ORIGINAL — byte-for-byte copy of JPQ6.py (sha256 verified before running)
#   python JPQ10_COMBINED.py jpq6-original      -> runs the unmodified JPQ6 program
#   python JPQ10_COMBINED.py jpq6-extract [out] -> writes JPQ6_original.py
# ═══════════════════════════════════════════════════════════════════════════
JPQ6_ORIGINAL_SHA256 = "3ccfb68f9872442ed778538f156e9850a2b5819cd5dc3418982b0dcacccd765b"
JPQ6_ORIGINAL_B64 = (
    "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"
    "r+/e9jpPbs0Ae3rc5zUh5+6BzBs2qzNJN+nQBEptToso3Bzl+SaOgZn6+Ldp1WrFD9+vfWUORDnd2TXqmUkHwOrUt2QW60Y1mRrw"
    "gmm78LDElHaT2+OEBQTLjbTEFWzj4JJLkCbgT50EYXE3xT2f5IM3J8dkA637tCjSfG9ri4eS9SdJMgl5pclWOfpXPWlovyrdHwJ/"
    "f6cc7PhPDsNvplP/sJw8+G52/ury+4Py9HLwYPA6st+K6DZfmRaH/b6M0h8/vnx5/89vdw/sqyeTE+/784t7P148eDzP7l093922"
    "mtHtrPv7cn57+mTzLH744PKboPBfbmdP0s23s52H0+9K/3L44TK5Iee6T/y+XH98PHhYXMWT/N53lx9G4enJ/ORpfDk5/eYqPtud"
    "7Z7eVN9FP/tPpXPNdKb77Ojnw6d6uA3NL+DV3u8k/d3jywenH4/vff9THkfDPz+xV/fOf/7p5Icfpm9+/un58c2F+QcoMMx2h/7J"
    "i/O3hz/+ePL6+S/Rk3tHR97b8uDD5bM/H957eUOmDSn0+/L1Dh+Uw9dvgz9/k2V3w8Mfz78ZP/vzLx+e/rAz38nebP98a753f3++"
    "ZZbcPXtrN4v7V68vd38ody+zs+O74ZtvXm5HNjz/9pZ8VW7+vmy//5iffb/z9GP608v0u2H87Y/F04ebp48fzH78ePDt9snuDdlW"
    "svj3ZXr19pvghX385O6D7fsv307L0b03h99+uBQChm+fTe4/1kzbQv735eQ/9T/+8nQSPRxv5tHpw+fPHm7/NN5+Hs2fJZvjYueF"
    "5vRro0e/31977zTvCbMeVLl0yyzc4GqRzML3d77Zblz/XI0fnvmOBTVPMz0gLLQbesyNLqM5Q+cmHe+qU6ix60nvgH5p1WkXmlBu"
    "vj97cfxI3ZVzw3PZgrDMbF/GsTypDmDOzRZy2fK3jp5u1d0/r++CjvSSLPWc62adKnX3nbd5JQrQ9ua3g833d3pCHqlffadz1NCo"
    "5YNBAJUz6vNQoW7jfnv5Rl6Mf2trfXJIP2shbShZyjR5vwMFS3Bel3uzFpL0hgq0i9i+oX6B62US2zU+1/tKc14SVqXrvMlttnmA"
    "ZYLOnum8SK5g0N6639823Z9oTczNyzOzs93ffmTkwYN7j8zlg3s9c4Crjn6yw+dBsXX/7sP+3Qf1pZ3L/zrd52jfDd2U/50dnSc9"
    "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"
    "bs0+3TJqrs7j7aRpqz02HLVHrDQIR7yk5/23qrF6Pe8uKgae75la2ysMvMMSWouu0uJj6ip+Bp3FCt3F1Cgo7pYUFGsVEytKnKef"
    "aPQSy6qESoPQ0RiUioJ1OoJM4l8QOONCL0/cGlboBsauZiA6sCB1j9Qn0LaiwGhEcCIqA6KuSB6Qfp+t3DftZUMGTVXUkMBlS7XP"
    "wbsDf2gwY9LiqyprMW2+khZfuah6/T1Xb6+stOeW5U9JHMj1TRylvRqNvdIrxl1mzFClpFetn1eq0yzNvKHWylPvP+Q4qFtSD2tE"
    "nsL8Tm6U7mqU7Sw9O7fAWqW7GmU79A0gPQOUKoeJQsaPrPL3SbuuTrXuQ1X/0vpzKhWyFfaG9KrZLMW4cssVTEWuXjWuSi3OLYvr"
    "yFHjFSV9OFKGozlKq8GVCwS51my1N9LE6FapuLnF1eq7oZ7bfL02t8TCwNWokVCnzsb12OTEV9HpLEW2eiU2C2TTSJxbGCmw3ZDe"
    "WhlfPMXPamuplYuqUFRDBTWtnabU0u6seWiY2CpoRg9trgoayc9R8K50vPoVH+CGqJjqdM1y0u9i6mW2ZplbpKVmRp1BK5jBMx2l"
    "MqNPVi7M6IG1jfpqhXYYSs9dlbBygaAYRgO6n+EqSarCc7S/3LJQ7au7gJYXandp1a5yYbaSl1TrQgRppLVwCSykxdXR15qjtLWc"
    "xtYySlc4NVUoVZXqVqNVNUOHaobSFK2DWluqUieqWhcKVJqq2s6s3ve5VmtCHSVbZ0npF81aVqUykVEkepgSUY3uj6Pds5hWT3lG"
    "H3WNSo5W1EF6O1TGwSUJlXCMAk7FAqbXvgynxrI+zVKKNFXaNGW1mZnqMmnFQiEa3ejDZEG9MkxZDeaxtF8eWQvG0obRK1WVFkyV"
    "BozRfKkokN5sjg4Mrg5M66WytMX1X97bii+PqO/yGZReHl/z5bGVVpbTOJmhTlKaMhdVFDGra0k5ZAGlCUtbwtaS+ARVCbeMT1Rt"
    "QBDwoWBf8/bV2dvlAT+ScVr2sYTsbVg/T1YgXT1It79Xi9I9HJDbMTK+Xx8gVwmzzcTY5uBgv3dA6hcGoH4ZwKkWYKoCjXb2lkWN"
    "mjWo0edCgCbNYgkAaNL0F8Z/Js3JIvDPw9CfpoF/mgb/ac4HgAB4aMzCgJp1IFCzDgVqlmCg3IAXNgDUrEGAmvMhoCbHgBhLCMA+"
    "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"
    "5p6ShWfAeU+Cq2AKima28yyR+5BCmuDyia/R43y2wIDjmBUIy3SxgmTxC66DwXy6CIMospdh3io5zmbvVi4jvIbFkAzjJlh6lUqx"
    "6I0WmaEdRwsqEYd2jPO5qc6ccjF14xqhVtzjl7HeaAzUGi4ocRfWWNd1qmnWxFJjvdbpabvVeSuxmpfLN6WGvnIMStnRIm3s+QYv"
    "8saOoW0D4g6TNXLVvHgHHfd6J6dd7/Tk3cnldUZMBwWnyaz9DKQyAIGWtv3smJys2PpZi8skVpkAmLZfBSfor6z+y0uKf/Evb+k5"
    "nfMpOCJ7cqfV67Zb7W6eMg7gZUKt3thvtTvHXYLT6x532q39Rr1WrZTdUjENp1VV/8M61dS/PIkr6r80nHLqH9bppP5RH3vqf2k4"
    "qdeEn2Kx15P/ZzhTn+YNeEZcik+BZ/k5PkuhrJiFZ/FJ4+I4l3HfaLeOAeix+EzDabfYc/HJ5qZ73Gt1uuKTxgr1O8Xjrvg09Qef"
    "i888wYavPewL+6Q+wjv5/zScTrFYOoZ+iM88h10qdjriUzxzAbD41OgHniEOxCfvzzHDDftM16m1ivvdWq3eK7c7nf1ig+q0a/VW"
    "t1FtVDqtVr3czpOavNbtletur7tf6TXctk67lV6vWm5Ve6Xjcq1XItotFbtVt95rHXdrDfeYnu23i9Vao9Fx2+VurVPSaK7Ua5SP"
    "gQB67UqpfVyjtqvtbrFzXNovletdt1TfT9dxK+VerdVoNKqtcrFxTPReLzXcBv5fqe4XK1WXxlXvlqqlmttodY/dVk1bN41Ou9Zx"
    "e8fH7U6j2ilrY6yV6516vd7uubV2rdehtViGOavV3Tas7XqrXa8xmmy4nf060FF1v1LX6RimotJyW739TqtSdztF1rfe8X7ZrZVr"
    "5V6vzua7XGlVu4DQeum4US7pfKdWqhfrjVp1v9Xt7bcqbJ7KbrFWqXXr+zXXPaZgRiDkwLNqvbLf6RVbjbZGA4K/iU+Z58m8UXyP"
    "y6X5Ra9aavWO693jarUBpEu4qHS67f1et9RqVLudajmj7RK8bQPe6lTHbbutbvnYrR9Xuu0KrfNSrQpU2i6x8j2tbVa/Xmd1a0QD"
    "rL7bY3XZfHVg9vY73Uqj4rpu2dVwWj3udjuwII75l3wMu9YWn1Ifq+JT43kl9T+Ov5L8v4TTkvg0wFFqUX94WfEpPSuKTwOPoX8d"
    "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"
)

def jpq6_original_source():
    import base64 as _b, zlib as _z, hashlib as _h
    raw = _z.decompress(_b.b64decode("".join(JPQ6_ORIGINAL_B64.split())))
    if _h.sha256(raw).hexdigest() != JPQ6_ORIGINAL_SHA256:
        raise RuntimeError("embedded JPQ6 copy is corrupted")
    return raw

def jpq6_original_run():
    """Run the unmodified JPQ6.py (its own menu, its own settings) in an isolated namespace."""
    src = jpq6_original_source().decode("utf-8")
    ns = {"__name__": "__main__", "__file__": "JPQ6_original.py"}
    exec(compile(src, "JPQ6_original.py", "exec"), ns)

def jpq6_original_extract(out="JPQ6_original.py"):
    with open(out, "wb") as f:
        f.write(jpq6_original_source())
    print("wrote", out)


def jpq8_combined_main():
    import argparse

    parser = argparse.ArgumentParser(
        description="JPQ10 combined: full JPQ6 + full JPQ7 DNA + 65,537 pairs"
    )
    parser.add_argument(
        "command",
        nargs="?",
        default=None,
        choices=[
            "jpq6", "selftest", "pairs", "compress", "decompress",
            "b-compress", "b-decompress", "b-selftest", "selftest-full",
            "compress-all", "decompress-all", "jpq6-original", "jpq6-extract"
        ],
    )
    parser.add_argument("input", nargs="?", default=None)
    parser.add_argument("output", nargs="?", default=None)
    parser.add_argument(
        "--full",
        action="store_true",
        help="test all 257 extra pair IDs",
    )
    parser.add_argument(
        "--exhaustive",
        action="store_true",
        help="compress-all: fully compress EVERY candidate (extremely slow)",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="b-compress: try markers 0..8 only",
    )
    parser.add_argument(
        "--no-extra-pairs",
        action="store_true",
        help="use only the normal JPQ6 result",
    )
    args = parser.parse_args()

    if args.command is None:
        # No command given (e.g. run from an IDE / debugger): interactive menu
        print("JPQ10 COMBINED")
        print("  1) Compress   (JPQ6 full + 512 transformations + 65,537 pairs; smallest wins)")
        print("  2) Decompress (file.a0000-bffff, file.p0000-p10000, file.b0-255)")
        print("  3) Self-test  (512 transformations + 65,537 pairs)")
        ch = input("> ").strip()
        if ch == "1":
            args.command = "compress-all"
            args.input = input("Input file: ").strip()
        elif ch == "2":
            args.command = "decompress-all"
            args.input = input("Compressed file (.aXXXX, .bXXXX, .pXXXX or .bN): ").strip()
            args.output = input("Output file (blank = auto): ").strip() or None
        elif ch == "3":
            args.command = "selftest-full"
        else:
            raise SystemExit("Invalid choice")

    if args.command == "b-compress":
        if not args.input:
            raise SystemExit("usage: python JPQ10_COMBINED.py b-compress INPUT  [--fast]")
        jpq10_b().compress_file(args.input, fast=args.fast)
        return
    if args.command == "b-decompress":
        if not args.input:
            raise SystemExit("usage: python JPQ10_COMBINED.py b-decompress INPUT.bN [OUTPUT]")
        jpq10_b().decompress_file(args.input, args.output)
        return
    if args.command == "jpq6-original":
        jpq6_original_run()
        return
    if args.command == "jpq6-extract":
        jpq6_original_extract(args.input or "JPQ6_original.py")
        return
    if args.command == "compress-all":
        if not args.input:
            raise SystemExit("usage: python JPQ10_COMBINED.py compress-all INPUT [--exhaustive]")
        jpq10_compress_all(args.input, exhaustive=args.exhaustive)
        return
    if args.command == "decompress-all":
        if not args.input:
            raise SystemExit("usage: python JPQ10_COMBINED.py decompress-all INPUT.aXXXX|INPUT.bXXXX|INPUT.pXXXX|INPUT.bN [OUTPUT]")
        jpq10_decompress_any(args.input, args.output)
        return
    if args.command == "selftest-full":
        sys.exit(0 if jpq10_full_selftest() else 1)
    if args.command == "b-selftest":
        sys.exit(0 if jpq10_b().selftest() else 1)

    if args.command == "jpq6":
        # Run the original JPQ6 command-line interface unchanged.
        main()
        return

    if args.command == "pairs":
        filename = jpq8_save_pair_table()
        print(
            f"Saved 65,537 pair definitions to {filename}"
        )
        print("Format: bA-bB-pairID")
        print("Range: 0..65536")
        print("65536 is the identity/raw passthrough pair.")
        return

    compressor = JPQ8IntegratedCompressor()

    if args.command == "selftest":
        ok = compressor.selftest(full=args.full)
        sys.exit(0 if ok else 1)

    if args.command == "compress":
        if not args.input or not args.output:
            raise SystemExit(
                "usage: python JPQ9_COMBINED.py compress INPUT OUTPUT"
            )
        compressor.compress_file(
            args.input,
            args.output,
            try_extra_pairs=not args.no_extra_pairs,
        )
        return

    if args.command == "decompress":
        if not args.input or not args.output:
            raise SystemExit(
                "usage: python JPQ9_COMBINED.py decompress INPUT OUTPUT"
            )
        compressor.decompress_file(args.input, args.output)
        return


if __name__ == "__main__":
    def _jpq10_ask_file(prompt):
        raw = input(prompt).strip().strip('"').strip("'")
        if not raw:
            print()
            print("File not found")
            print()
            return None
        path = os.path.abspath(raw)
        if not os.path.isfile(path):
            print()
            print("File not found:", raw)
            print()
            return None
        return path

    def _jpq10_run(args):
        try:
            result = subprocess.run(
                [sys.executable, os.path.abspath(__file__)] + args,
                timeout=7200,
            )
            return result.returncode
        except FileNotFoundError:
            print()
            print("File not found")
            print()
            return 1
        except SystemExit:
            return 1
        except KeyboardInterrupt:
            print()
            print("Stopped by user.")
            print()
            return 130
        except Exception as exc:
            print()
            print("Error:", exc)
            print()
            return 1

    def _jpq10_menu():
        while True:
            print("=" * 70)
            print("JPQ7v BIG MENU  (JPQ7 512 transforms + 65,537 pairs, then JPQ6 256 transforms + 65,280 pairs)")
            print("=" * 70)
            print("1. Compress a file  (JPQ7 512 transforms + 65,537 pairs -> JPQ6 256 transforms + 65,280 pairs)")
            print("2. Decompress a file")
            print("3. Self-test  (512 transforms + 65,537 pairs)")
            print("4. Exit")
            print()
            try:
                choice = input("Choose 1, 2, 3, or 4: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                print("Input closed. Staying in menu.")
                print()
                continue

            if choice == "4":
                print()
                print("Goodbye.")
                return

            if choice == "1":
                path = _jpq10_ask_file("File to compress: ")
                if path:
                    _jpq10_run(["compress-all", path])
            elif choice == "2":
                path = _jpq10_ask_file("Compressed file to decompress: ")
                if path:
                    raw = input(
                        "Output name (blank = automatic): "
                    ).strip().strip('"').strip("'")
                    if raw:
                        _jpq10_run(["decompress-all", path, raw])
                    else:
                        _jpq10_run(["decompress-all", path])
            elif choice == "3":
                _jpq10_run(["selftest-full"])
            else:
                print()
                print("Please type 1, 2, 3, or 4.")
                print()
                continue

            print()
            input("Press Enter to return to the menu...")
            print()

    if len(sys.argv) > 1:
        try:
            jpq8_combined_main()
        except FileNotFoundError as exc:
            name = getattr(exc, "filename", None) or str(exc)
            print()
            print("File not found:", name)
            print()
            sys.exit(1)
        except OSError as exc:
            if getattr(exc, "errno", None) == 2:
                name = getattr(exc, "filename", None) or str(exc)
                print()
                print("File not found:", name)
                print()
                sys.exit(1)
            raise
        except SystemExit as exc:
            code = getattr(exc, "code", 0)
            if code not in (0, None):
                print()
                print("Program stopped with status", code)
                print()
            raise
        except KeyboardInterrupt:
            print()
            print("Stopped by user.")
            print()
            sys.exit(130)
    else:
        try:
            _jpq10_menu()
        except SystemExit:
            print()
            print("Returning to menu...")
            print()
            _jpq10_menu()
        except KeyboardInterrupt:
            print()
            print("Goodbye.")
