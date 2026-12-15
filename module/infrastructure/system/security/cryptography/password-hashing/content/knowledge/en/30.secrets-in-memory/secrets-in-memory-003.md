# Byte Arrays: Managing Passwords and Secrets in Application Memory

## 1. Where does a password appear before becoming a password hash?

When a user logs in, the password is entered in the browser, travels over a TLS connection to the application, is parsed by the framework into input data, is converted into bytes for the password hashing algorithm, and is finally **verified** against the stored password hash. Even though the database never contains the cleartext password, **the password must still appear temporarily in memory** on both the client side and the authentication service side.

Example:

```text
User enters passphrase
    |
    v
Browser / password manager
    |
    | POST /login over TLS
    v
HTTP server / framework: body buffer, parsed string
    |
    v
Input policy: Unicode / UTF-8 / length limits
    |
    v
Password hashing library: password bytes + salt + cost
    |
    v
Verify result match/mismatch; then MFA, session, risk policy
```

If code accidentally writes the request body to logs, keeps the password in an object that lives for hours, copies it into an asynchronous queue, or leaks a heap dump, storing hashes properly **does not eliminate the risk of secret exposure while the application is running**.

In the **Secrets and Memory** chapter, the **“Byte array”** lesson of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module explains how to use mutable byte regions to manage sensitive data for short durations. This complements the module's core goal: storing/verifying passwords with Argon2id, scrypt, bcrypt, and PBKDF2 using salts and work factors, defending against offline guessing, and protecting the login flow.

After this lesson, you should be able to:

1. Distinguish **string**, immutable `bytes`, mutable `bytearray`, `memoryview`, and data copies.
2. Understand what **zeroization** (overwriting memory) can do and **what it cannot guarantee** in garbage-collected runtimes.
3. Know how to limit **lifetime, copy count, and access scope** for passwords, tokens, peppers, and keys.
4. Write illustrative Python code and recognize differences with Java `byte[]`/`char[]` and Node.js `Buffer`.
5. Distinguish protecting secrets **in RAM** from password hashing **in the database**, along with practical testing and operations.

**Core principle:** **a byte array is a tool for managing sensitive data, not an automatic security vault**. You can overwrite a buffer you own, but you should never promise that every copy of the password in the operating system, runtime, or libraries has disappeared.

## 2. Threat model: when does RAM become a secret leak vector?

An application can be attacked across multiple layers:

| Surface | Example | Role of byte arrays |
| --- | --- | --- |
| **Logs and tracing** | Middleware logs full `POST /login` or exceptions containing input | Using byte arrays alone does not stop logging; redaction and removing secrets from pipelines are required |
| **Memory dump/heap dump** | Crash dump, debugger, or diagnostic tool reads process memory | Reducing secret lifetime and copies can shrink the exposure window, but cannot guarantee zero residue |
| **Swap/hibernation** | RAM pages that held data are written to disk | Overwriting a buffer does not reliably retract copies already in swap |
| **Core dumps and VM snapshots** | Memory images collected during incidents/operations | Requires infrastructure policies and access control, not just code |
| **Libraries creating copies** | KDF accepts `bytes`, native code/FFI copies input | Wiping the app's `bytearray` does not wipe the library's copy |
| **Queue/cache/closure** | Passing password strings to background tasks or holding long-lived references | Avoid storing/passing secrets unnecessarily; design short-lived flows |
| **RCE or process read access** | Attacker runs code at the same privilege level as the service | Zeroization only reduces opportunity slightly; insufficient against an attacker controlling the process |
| **Database leak** | Attacker obtains hashes/salts/costs | Requires strong password hashing; wiping RAM does not make stored hashes harder to guess |

### 2.1. Focus on practical risks

What matters most is usually **not writing passwords to third-party systems** and **not keeping cleartext passwords longer than needed**. Meticulously zeroing bytes in Python while still configuring a reverse proxy to log bodies or shipping passwords in telemetry fails to address the primary vulnerability.

On the other hand, if a design has high assurance requirements against memory forensics (e.g., workflows handling long-term cryptographic keys), native memory-management APIs, RAM page locking, crash-dump protections, or HSM/KMS may be required. A plain `bytearray` does not offer those guarantees.

## 3. Comparing `string`, `bytes`, `bytearray`, and `memoryview` in Python

Python provides data types with different properties:

| Type | Mutable in place? | Easy to create copies? | Suitable for what? |
| --- | --- | --- | --- |
| `str` | **No** | Multiple strings can arise from parsing, concatenation, normalization, and encoding | APIs typically return passwords as Unicode strings; hard to control zeroization |
| `bytes` | **No** | `bytes(buffer)` typically allocates a data copy from a mutable buffer | Public salts, digests, immutable data; for secrets, use only when an API forces it |
| `bytearray` | **Yes** | Converting from `str`/`bytes` can allocate additional copies | Sensitive buffers owned by the application that it wants to overwrite after use |
| `memoryview` | View sharing original object's memory, if writable | Slicing typically **does not copy content bytes** | Passing data slices without copying when APIs support the buffer protocol |

Key facts to grasp:

- `str` in Python is immutable. `del password` only decrements references; **there is no guarantee content bytes are overwritten**.
- `bytes` is also immutable. `bytes(bytearray_secret)` typically creates a copy **that cannot be wiped via standard Python APIs**.
- `bytearray` has mutable contents; the application can write `0` bytes **within that buffer**.
- `memoryview` is a **window into a memory region**, not an independent secret buffer. Releasing a view via `release()` does not erase the underlying buffer.
- Allocators, GC, native extensions, compilers, and libraries may hold **copies beyond the application's control**.

### 3.1. Example: copy versus view

```python
secret = bytearray(b"demo-password")
copy_as_bytes = bytes(secret)     # Immutable copy.
view = memoryview(secret)         # Shares memory with secret.

secret[0] = ord("X")
assert view[0] == ord("X")
assert copy_as_bytes[0] == ord("d")  # Copy is unchanged.

view.release()  # Does not wipe the memory.
```

This is **simulated data**. In production code, never print or log a variable containing a real password, even to debug the difference between a copy and a view.

### 3.2. Byte arrays can also have aliases

```python
buf = bytearray(b"temporary-secret")
alias = buf
view = memoryview(buf)

assert alias is buf
assert view.obj is buf
```

`alias` and `view` point to the same underlying data: if `buf` is wiped, they also see the altered bytes. By contrast, `copy = bytes(buf)` **is not wiped along with it**, because it occupies separate memory.

Do not equate Python variable count with actual copy count; examine **whether the memory region was duplicated** and **who still retains access**.

## 4. Zeroization: overwriting a byte array after processing

**Zeroization** is replacing the contents of a sensitive memory region with values that no longer contain the secret, usually `0` bytes. The idea is simple: once finished using it, the program overwrites the buffer as early as possible.

An illustrative Python function:

```python
def wipe_owned_buffer(secret: bytearray) -> None:
    """Best-effort wipe of a bytearray whose ownership the caller transfers."""
    if not isinstance(secret, bytearray):
        raise TypeError("Expected an owned bytearray")
    for index in range(len(secret)):
        secret[index] = 0
```

Example:

```python
password_buf = bytearray(b"dummy-password-only-for-test")
wipe_owned_buffer(password_buf)
assert all(value == 0 for value in password_buf)
```

This function proves **the logical contents of the `bytearray` were replaced**, but **does not prove** no secret remains in other memory. The runtime may hold temporary copies, a process dump could have been taken prior to wiping, and CPU/caches/native libraries may retain data outside Python's visibility.

### 4.1. Use `try/finally` to wipe even on errors

Do not place `wipe()` only at the end of the success path:

```python
def process_owned_secret(owned_buf: bytearray) -> None:
    try:
        # Process secret here.
        if not owned_buf:
            raise ValueError("Empty secret")
        # Call KDF or crypto API that may raise exceptions.
    finally:
        wipe_owned_buffer(owned_buf)
```

`finally` runs when the function completes normally or raises an exception in the same thread. However, it **is not guaranteed to run** if the process is killed, power fails, the runtime crashes, or an attacker captures memory mid-execution.

### 4.2. Wipe buffers you own, not shared data

A library might receive a buffer managed by the caller; arbitrarily zeroizing it can corrupt data the caller still needs. Document an explicit **ownership contract**:

```text
verify_password_with_owned_buffer(stored_hash, owned_password_buffer)

Contract:
  - Caller transfers ownership of the buffer to the function.
  - The function may modify/overwrite the buffer.
  - After calling, the caller MUST NOT reuse the old contents.
  - Never share the buffer concurrently across multiple requests/tasks.
```

If a function receives immutable `bytes` or `str` supplied by a framework, **you cannot promise to erase the original memory**. It is better to describe this honestly: you can **reduce lifetime and copy count**, not guarantee “completely erased from RAM.”

## 5. Not every operation erases the underlying data

| Operation | What usually happens | Misconception risk |
| --- | --- | --- |
| `del secret` | Removes a Python reference | Does not overwrite secret contents |
| `secret = None` | Reassigns the variable | Secret may remain in another object or unreclaimed memory |
| `gc.collect()` | Requests the garbage collector to process eligible objects | Not a zeroization command; does not guarantee bytes are erased |
| `bytes(bytearray_secret)` | Creates an immutable copy | The copy is unaffected when the `bytearray` is wiped |
| `str(secret)` / `repr(secret)` | Can create a new string containing data | May leak via logs/exceptions/UI |
| `secret.decode("utf-8")` | Creates a new `str` | New string memory cannot be wiped via standard APIs |
| `secret.hex()` / Base64 encoding | Produces new string/bytes representation | Duplicates secret material and may get logged |
| `memoryview(secret)` | View sharing storage if supported | Releasing the view does not erase storage; a live view can keep memory alive |
| `bytearray.clear()` | Resizes to 0 | Should not be relied on as a guarantee of overwriting old bytes; prefer explicit overwrite first |
| `secret[:] = b"\\x00" * len(secret)` | Writes `0` bytes into the buffer if syntax is used properly | Also wipes **only this buffer**, not other copies |

**Important:** the table uses `b"\\x00"` to depict the zero-byte notation. In actual Python code, `b"\x00"` is a single-byte literal `0`; whereas `b"\\x00"` contains a backslash character and digits, **not a zero byte**. Avoid confusing Markdown rendering, JSON escaping, and binary data.

## 6. Password verification workflow using `bytearray`: PBKDF2 example

The following example demonstrates **receiving a mutable buffer whose ownership is transferred by the caller**, using it for PBKDF2 verification, and wiping the buffer in `finally`. PBKDF2 is not the best default for every system; whenever possible, prefer **Argon2id** tailored to requirements and benchmarks. PBKDF2 is helpful for clearly showing byte-handling steps and metadata storage.

### 6.1. PBKDF2-HMAC-SHA256 verify pattern

```python
import hashlib
import hmac

ALLOWED_MIN_ITERATIONS = 100_000
ALLOWED_MAX_ITERATIONS = 2_000_000
EXPECTED_DIGEST_BYTES = 32


def wipe_owned_buffer(secret: bytearray) -> None:
    if not isinstance(secret, bytearray):
        raise TypeError("Expected an owned bytearray")
    for i in range(len(secret)):
        secret[i] = 0


def verify_pbkdf2_with_owned_buffer(
    password_buffer: bytearray,
    *,
    salt: bytes,
    iterations: int,
    stored_digest: bytes,
) -> bool:
    """
    VERIFY password using historical parameters.
    Consumes and wipes the caller's password_buffer on all branches.
    """
    try:
        if not isinstance(password_buffer, bytearray):
            raise TypeError("Caller must transfer an owned bytearray")
        if not isinstance(iterations, int):
            return False
        if not ALLOWED_MIN_ITERATIONS <= iterations <= ALLOWED_MAX_ITERATIONS:
            return False
        if len(salt) != 16 or len(stored_digest) != EXPECTED_DIGEST_BYTES:
            return False

        # hashlib accepts buffer-protocol objects.
        # May create a NATIVE copy inside the library; unmanaged by Python.
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password_buffer,
            salt,
            iterations,
            dklen=EXPECTED_DIGEST_BYTES,
        )
        return hmac.compare_digest(candidate_digest, stored_digest)
    finally:
        if isinstance(password_buffer, bytearray):
            wipe_owned_buffer(password_buffer)
```

### 6.2. Generating a test record and round-trip

```python
import secrets

salt = secrets.token_bytes(16)
iterations = 600_000  # Pedagogical example; requires real policy and benchmarking.
demo_password = b"demo-passphrase-for-test-only!"

expected_digest = hashlib.pbkdf2_hmac(
    "sha256", demo_password, salt, iterations, dklen=32
)

candidate_buf = bytearray(demo_password)
assert verify_pbkdf2_with_owned_buffer(
    candidate_buf,
    salt=salt,
    iterations=iterations,
    stored_digest=expected_digest,
)
assert all(x == 0 for x in candidate_buf)

wrong_buf = bytearray(b"wrong-password")
assert not verify_pbkdf2_with_owned_buffer(
    wrong_buf,
    salt=salt,
    iterations=iterations,
    stored_digest=expected_digest,
)
assert all(x == 0 for x in wrong_buf)
```

**Honest limitations of the example:** `demo_password` is immutable `bytes` containing a simulated password and still persists. `candidate_digest` is also an immutable `bytes` object; the OpenSSL/native implementation may allocate copies of `password_buffer`. The test **only confirms that the caller-owned `bytearray` was overwritten**, not that the password completely disappeared from RAM.

In real products, enforce password size limits, rate limiting, concurrency limits, and read iteration counts from trusted metadata. Never let clients declare huge iteration counts to exhaust CPU. Never compare secrets with a loop that short-circuits on the first differing byte; `hmac.compare_digest` reduces content-based timing leakage at the verifier comparison step, **without making the entire endpoint constant-time**.

## 7. Argon2id, bcrypt, scrypt, and byte arrays: mind library boundaries

### 7.1. Argon2id is typically the right choice for new password hashing

An API such as `argon2-cffi PasswordHasher` normally accepts `str` or `bytes`. If you hold the password in a `bytearray` and the API only supports `bytes`, calling `bytes(buffer)` **creates an immutable copy**. Wiping the `bytearray` afterward **does not erase that copy**, so you must never advertise a `bytearray` wrapper around `verify()` as “absolute secure memory.”

Example **illustrating the limitation**, not a trace-free erasure solution:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

argon2_hasher = PasswordHasher()


def verify_argon2id_with_owned_buffer(
    stored_hash: str,
    password_buffer: bytearray,
) -> bool:
    try:
        # API typically requires bytes: creates an immutable copy, unwipable
        # via normal Python bytearray operations.
        immutable_copy = bytes(password_buffer)
        try:
            return argon2_hasher.verify(stored_hash, immutable_copy)
        except (InvalidHashError, VerificationError):
            return False
    finally:
        wipe_owned_buffer(password_buffer)
```

The snippet still helps in terms of **wiping the application-managed buffer**, yet **does not guarantee erasing `immutable_copy` or copies in native code**. Even after the function returns, heap/string/request-body buffers may remain. If the threat model demands memory-erasure guarantees, use a specialized solution with appropriate APIs and security audits.

Core password-hashing truths:

- An Argon2id `stored_hash` encodes algorithm metadata, salt, and cost (`m, t, p`) in a library-supported format; there is no need to keep cleartext passwords in the database.
- **Salt is not a secret**; it can be stored publicly alongside the password verifier; there is no need to zeroize salts for security purposes.
- `verify()` must use the stored **historical salt and parameters**, never generating a new salt.
- If an upgrade is needed, call `hash(password)` again with a **fresh salt/new cost only after successful verification**, updating the database conditionally.
- Never lower the work factor just to shorten how long the password sits in RAM: doing so weakens protection against offline guessing.

### 7.2. bcrypt and its byte limit

Many traditional bcrypt implementations process at most the **first 72 input bytes**, not 72 Unicode characters. For passphrases with emoji or Vietnamese diacritics, 72 bytes can be reached quickly.

```python
password_text = "🔒" * 19
encoded = password_text.encode("utf-8")

assert len(password_text) == 19
assert len(encoded) == 76
```

Each `encode()` call can create new unwipable `bytes`; if the input is already `str`, that string itself persists too. Do not try to work around this by **silently truncating bytes**, as two different passwords could then look identical. For modern bcrypt, verify input limits per library version, or choose Argon2id as appropriate. For legacy bcrypt, handle 72-byte compatibility according to the rule used at creation time.

### 7.3. scrypt and PBKDF2

`hashlib.scrypt` and `hashlib.pbkdf2_hmac` accept bytes-like objects, helping applications avoid some unnecessary `str`/`bytes` conversions. However, do not conclude that the library **makes no native copies** or always zeroizes internal memory.

For both:

1. Generate a **fresh salt** via CSPRNG when **creating a password hash**.
2. Store salt, algorithm, and work factor (`N,r,p` or iterations) alongside the verifier.
3. On verify, use the **historical salt and parameters**, never generating a new salt.
4. Bound concurrent KDF tasks and CPU/RAM cost per benchmarks.
5. Wipe application-owned password buffers in `finally`, understanding other copies may still exist.

### 7.4. Pepper lives outside the password database

If the architecture includes a **pepper**, it is a separately protected secret, usually inside a secret manager/KMS/HSM. Public salts and secret peppers serve different roles.

Never fetch the pepper and keep it indefinitely in a global string variable just for convenience. Evaluate KMS/HSM APIs that perform cryptographic operations without exporting raw secret keys, key versioning, access control, and controlled cache lifetimes. Never bypass the pepper step when KMS fails. Likewise, never wipe a **shared buffer belonging to a KMS client** without an ownership contract, which would corrupt secrets used by other requests.

## 8. Java: `byte[]` and `char[]` can be overwritten, `String` cannot

In Java, `String` is immutable; passwords appearing as `String` may persist beyond direct overwrite control. Some APIs accept `char[]` so the application can clear them after use; if the algorithm requires UTF-8, converting to `byte[]` introduces another array to manage separately.

### 8.1. Example of clearing an owned byte array

```java
import java.util.Arrays;

public final class SecretBufferDemo {
    static void consumeOwnedSecret(byte[] passwordBytes) {
        try {
            // Pass to appropriate crypto API; avoid creating a String here.
            // verifyPassword(passwordBytes);
        } finally {
            Arrays.fill(passwordBytes, (byte) 0);
        }
    }
}
```

`Arrays.fill` replaces the contents of the current array; **it does not erase copies** created earlier or inside other APIs. Ownership of `byte[]` must be explicitly transferred by the caller so a shared buffer is not accidentally corrupted.

### 8.2. Using `char[]` and PBKDF2

```java
import java.util.Arrays;
import javax.crypto.spec.PBEKeySpec;

char[] password = new char[] {'d','e','m','o','-','1','2','3'};
PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, 256);
try {
    // SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
    //     .generateSecret(spec).getEncoded();
} finally {
    spec.clearPassword();
    Arrays.fill(password, '\0');
}
```

In this example, `salt` and `iterations` are externally managed metadata; the snippet illustrates array lifecycles, **not a complete program**. `PBEKeySpec` may store an internal copy, and `clearPassword()` clears the password inside the spec per the API contract. Even so, the provider may produce keys/digests in other arrays needing separate handling; a single `clearPassword()` call does not prove the entire JVM is free of secrets.

Regarding Unicode, `char[]` contains **UTF-16 code units**, which do not automatically equal UTF-8 `byte[]`. Never naively cast each `char` to a `byte`, as that corrupts emoji and non-ASCII characters. Use a consistent encoding/normalization API, and test multilingual inputs and error paths.

## 9. Node.js: `Buffer` can be wiped, but `String` and copies remain an issue

Node.js provides `Buffer` as a mutable byte region. When a `Buffer` holds a secret and is no longer needed, you can call `fill(0)`. However, many JavaScript APIs, JSON parsers, and frameworks represent passwords as **immutable strings** before converting to `Buffer`.

```javascript
function handleOwnedPasswordBuffer(passwordBuffer) {
  if (!Buffer.isBuffer(passwordBuffer)) {
    throw new TypeError("Expected Buffer");
  }
  try {
    // Pass Buffer to a supported crypto API.
    // Avoid console.log(passwordBuffer) or .toString().
  } finally {
    passwordBuffer.fill(0);
  }
}

const testPassword = Buffer.from("demo-only", "utf8");
handleOwnedPasswordBuffer(testPassword);
console.assert(testPassword.every((b) => b === 0));
```

Notes:

- `Buffer.alloc(size)` allocates a buffer initialized with `0` bytes; avoid using `Buffer.allocUnsafe(size)` and accidentally exposing uninitialized/unoverwritten contents. `allocUnsafe` can contain old data; use it only when you understand and control full buffer initialization.
- `buffer.subarray(...)` and `buffer.slice(...)` on Node `Buffer` typically create **views sharing memory**; wiping the underlying region affects views pointing to the same bytes. Verify semantics for the specific API/version.
- `Buffer.from(otherBuffer)` creates a separate buffer; wiping the source **does not wipe the copy**.
- `buffer.toString("utf8")` creates an immutable string; never use it for secrets unless an interface requires it and the resulting copy is understood.
- Runtime GC and native addons may retain memory regions that `fill(0)` does not cover.

## 10. Reducing secret copy count and lifetime

A security policy does not start with “use `bytearray` everywhere,” but with asking: **does this process/layer even need to receive the secret?**

### 10.1. At the HTTP boundary

- Use **TLS/HTTPS**; never pass passwords in URLs, analytics headers, or query strings.
- Disable or redact **request-body logging** on login, register, change-password, and password-reset endpoints.
- Enforce body size and password length limits before running the KDF.
- Do not write passwords to middleware traces, exception contexts, error telemetry, request replay tools, or support systems.
- Avoid creating extra copies via `json.dumps(request)`, `repr(form)`, debug snapshots, or string concatenation to “inspect input.”

### 10.2. In application logic

- Keep passwords in the **shortest possible function scope**; never place them in singletons, long-lived caches, queue messages, databases, event buses, or global variables.
- Do not capture passwords in closures, async tasks, or callbacks after verification completes.
- If an API allows passing bytes-like/`memoryview` without copying, that can reduce copies; **never compromise using a proper cryptographic library just to save one copy**.
- Wipe clearly owned buffers in `finally`; never hand the same underlying buffer to multiple callers expecting one function to clear them all.
- Emit minimal events: `login_failed`, `auth_method`, `duration`, `account_key` (protected) — **never emit secrets**.

### 10.3. In processes and infrastructure

- Restrict process memory read permissions, debuggers, and dump tools; enforce strict production access controls.
- Manage core/heap dumps, retention, encryption, and access rights; remove or disable them when unnecessary.
- Evaluate protections for swap, hibernation, and snapshots according to your threat model.
- Avoid ad-hoc secret environment variables or temporary files when a proper KMS/secret manager is available. Secrets in environment variables can also leak via crashes/reports/debugging.
- For high-assurance long-term keys, evaluate page-locked memory, hardened allocators, or HSMs **after assessing feasibility and specific platform guarantees**.

**Major limitation:** if an attacker already has code execution inside the verification process itself, they can intercept the secret **before the wipe**. `bytearray` protections do not replace sandboxing, patching RCE vulnerabilities, service permissions, and monitoring.

## 11. Byte arrays and Unicode: do not alter passwords when encoding

A user-chosen password is a character string that may include Vietnamese diacritics, emoji, whitespace, and combining characters. Practical KDFs operate on bytes, so the application must define an **input policy**.

```text
Client input (Unicode)
    -> parse under defined encoding
    -> if normalized, apply explicit policy (e.g., NFC)
    -> strict UTF-8 encode
    -> password bytes
    -> KDF verify/hash
```

Take care:

- Never automatically `trim()`, `lower()`, `casefold()`, or strip accents before hashing: this collapses distinct passwords into the same input.
- `"é"` can be represented as U+00E9 or U+0065 U+0301. If the system chooses NFC, apply it **consistently** at hash creation and verification.
- For **legacy hashes**, preserve the historical input policy; do not try a suite of normalization variants until one verifies, as that widens acceptance and multiplies KDF load.
- Enforce limits in **UTF-8 bytes** when algorithm costs or limits apply; code point counts, code unit counts, and visible characters are not equivalent.
- Never use `errors="ignore"` or `errors="replace"` when encoding passwords: they can **silently alter the secret**.

Example:

```python
import unicodedata

def encode_password_under_policy(password: str) -> bytearray:
    # Illustrates encoding only; allocates temporary bytes Python cannot wipe.
    normalized = unicodedata.normalize("NFC", password)
    return bytearray(normalized.encode("utf-8", "strict"))

owned = encode_password_under_policy("Cà phê 🔒")
try:
    # Use only with crypto APIs accepting the buffer protocol.
    pass
finally:
    wipe_owned_buffer(owned)
```

Even though the final `bytearray` was wiped, the original `password`, `normalized`, and intermediate `bytes` may remain. This clearly demonstrates why **wrapping an already-created string in a `bytearray` cannot erase copy history**.

## 12. Which secrets need wiping? Distinguishing passwords, salts, verifiers, peppers, and tokens

| Data | Is it secret? | Typical storage | Memory management |
| --- | --- | --- | --- |
| **Candidate password** | Yes | Exists only transiently during hash creation/verify | Avoid logs/copies, keep scope short, best-effort wipe of owned buffers |
| **Salt** | No | Stored alongside hash or metadata | CSPRNG per new hash; no need to hide/wipe for security goals |
| **Password hash/verifier** | Not cleartext password, yet sensitive data | Database, with cost/salt | Protect access and backups; never log arbitrarily, avoid leaks enabling offline guessing |
| **Pepper** | Yes | Secret manager/KMS/HSM outside database | Limit permissions and lifetime, avoid copies, use key-protecting APIs |
| **Reset token** | Yes, bounded bearer secret | Sent to account owner; server stores digest of high-entropy token | Avoid log/URL leaks, TTL, single-use, wipe buffers if possible |
| **MFA recovery code** | Yes, typically single-use | Shown to account owner; server stores digest/HMAC of high-entropy code | Do not re-display, anti-replay, protect buffers and flow |
| **Session token/cookie** | Yes | Secure cookie / session store | Do not log, TTL/revocation, avoid exposure in client storage |
| **KDF output/digest in RAM** | May be useful to attackers | Temporary data during verify or verifier storage | Avoid logs/copies; wipe if API permits, do not confuse with original password |

### 12.1. Why does a salt not need to be secret?

An attacker with a database copy may know the salt and cost parameters, yet still has to test each candidate password through Argon2id, bcrypt, scrypt, or PBKDF2. Unique salts prevent matching identical hashes and shared precomputed tables; the **work factor** is what makes every guess expensive.

Do not treat “hiding the salt inside a byte array” as a primary objective. If an extra secret outside the database is needed, that is a **pepper**, which follows a different key-management policy.

### 12.2. Why not use SHA-256 directly for passwords?

`SHA256(password)` computes hashes very quickly. Even if the code wipes the password buffer, an attacker who obtains the database can guess many candidates rapidly. Wiping RAM does not replace **dedicated password hashing**.

Conversely, for a **256-bit reset token from a CSPRNG**, storing `SHA256(token)` can be appropriate because the source token already has high entropy, provided it has a TTL, single-use semantics, and a protected delivery channel. Do not infer from this that human-chosen passwords have similar entropy.

## 13. Testing zeroization: test the right things that can actually be tested

A unit test can verify a buffer was overwritten after a function finishes, even when an exception occurs. However, that unit test **cannot prove** no copies remain in the heap, swap, native code, or memory snapshots.

### 13.1. Testing `bytearray` and `memoryview` contents

```python
def test_wipe_overwrites_owned_buffer_and_view():
    secret = bytearray(b"test-secret")
    view = memoryview(secret)
    try:
        wipe_owned_buffer(secret)
        assert all(value == 0 for value in secret)
        assert all(value == 0 for value in view)
    finally:
        view.release()
```

### 13.2. Testing wipe on error paths

```python
import pytest


def wipe_even_on_failure(secret: bytearray) -> None:
    try:
        raise RuntimeError("Test failure - no secret in message")
    finally:
        wipe_owned_buffer(secret)


def test_wipe_runs_on_exception():
    owned = bytearray(b"not-a-real-password")
    with pytest.raises(RuntimeError):
        wipe_even_on_failure(owned)
    assert all(value == 0 for value in owned)
```

### 13.3. Testing that copies are not wiped alongside

```python
def test_wiping_one_buffer_does_not_wipe_a_copy():
    original = bytearray(b"dummy-secret")
    copied = bytes(original)

    wipe_owned_buffer(original)
    assert all(x == 0 for x in original)
    assert copied == b"dummy-secret"  # Copy still remains.
```

This is a **cautionary test**, not a pattern for handling real user passwords. It deliberately demonstrates the design's limits rather than misleading readers into thinking zeroization is complete.

### 13.4. Other tests worth running

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| MEM-01 | Successful verify with caller-owned buffer | Verifies per historical KDF/salt/cost, owned buffer wiped in `finally` |
| MEM-02 | Failed verify | No session issued, buffer wiped |
| MEM-03 | KDF raises exception | Secret not logged; best-effort wipe still executes |
| MEM-04 | `memoryview` referencing buffer | View reflects altered bytes when buffer is overwritten |
| MEM-05 | `bytes(buf)` created prior to wipe | Copy does **not** vanish alongside; test records this limit |
| MEM-06 | Unicode input with diacritics/emoji | Consistent UTF-8 policy handling, no inadvertent truncation |
| MEM-07 | bcrypt input exceeding 72 bytes | Handled per version/policy, no silent truncation on new registrations |
| MEM-08 | Legacy hash using old UTF-8 policy | Verifies per historical rule without forcing different normalization |
| MEM-09 | Login from two concurrent requests | Never share/wipe the same buffer across two requests |
| MEM-10 | Password reset/change | New hash with current salt/cost, no secrets sent to logs |
| MEM-11 | Request-logging middleware | Password/OTP/token fields properly stripped/redacted |
| MEM-12 | Error handler and telemetry | Never exposes string, bytes, hex, or `repr` of secret |
| MEM-13 | Rate limiter/KDF quota full | Does not queue KDF unboundedly; rejected request buffers released properly |
| MEM-14 | Core/heap dump in test environment | Policies blocking/restricting and securing diagnostic artifacts enforced |
| MEM-15 | Pepper/KMS failure | Does not bypass protection step; local secrets not retained past limit |
| MEM-16 | Login with incomplete MFA | Does not issue full session even if password verify succeeded |
| MEM-17 | Rehash running concurrently with password change | Does not overwrite new password; KDF still respects resource limits |
| MEM-18 | Adding tracing in production | Does not accidentally enable logging body/password |

**Never use real passwords to take heap dumps or search for strings in memory.** If an organization must test memory exposure under its threat model, do so in an authorized environment with simulated data and procedures to secure/destroy dump files.

## 14. Common design mistakes

| Mistake | Why it is dangerous/wrong | How to fix |
| --- | --- | --- |
| “`bytearray` is secure memory so the password is gone” | Runtimes, frameworks, and native code may keep copies | State best-effort zeroization clearly; reduce lifetime/copies and secure infrastructure |
| Only calling `del` or `gc.collect()` | Does not overwrite data | Wipe owned buffers; do not promise full-heap erasure |
| Calling `bytes(buf)` and thinking wiping `buf` wipes all | Immutable copy remains | Reduce conversions, identify API boundaries |
| Wiping buffer **before** KDF completes | KDF reads altered input or races | Clear ownership, wipe only after use in `finally` |
| Sharing a secret `bytearray` across multiple requests | Request A can wipe while B is using it | Per-request buffers, no global mutable secrets |
| Converting buffer to `str` for logging/debugging | Creates immutable copy and leaks password | Never log secrets; log minimal error codes/events |
| Storing passwords in cache/queue/event bus | Secrets live longer and widen exposure | Pass only outcome/ID or verified claims |
| Disabling TLS because “the server uses safe `bytearray`” | Secrets leak on the wire | Require HTTPS/TLS |
| Storing `SHA256(password)` and wiping RAM | Easy to guess from offline dumps | Use Argon2id/scrypt/bcrypt/PBKDF2 with salt and cost |
| Using a fixed salt and “hiding” it in a byte array | Duplicate hashes and reduced salt benefit | Unique CSPRNG salt per hash, stored publicly |
| Using `Buffer.allocUnsafe` and sending output out | Can leak uninitialized RAM data | Initialize completely; prefer `Buffer.alloc` |
| Skipping MFA once password verifies true | Loses second authentication factor | Issue full session only after MFA/policy |
| Skipping pepper if KMS is unavailable | Downgrades authentication protection | Fail securely; never fall back to weaker path |
| Uploading heap dumps to tickets uncontrolled | Can contain secrets/sessions/tokens | Restrict collection, access control, and purge artifacts per policy |

## 15. Case study: an application used `bytearray` yet still leaked passwords

An authentication service runs:

```python
# ANTI-PATTERN: do not use for real passwords.
def login(request):
    password = request.json["password"]      # str created by framework.
    logger.debug("Login request: %r", request.json)

    password_buffer = bytearray(password.encode("utf-8"))
    success = verify_password(bytes(password_buffer))
    wipe_owned_buffer(password_buffer)

    if success:
        return create_full_session()
    return unauthorized()
```

The development team claims: “The password was placed into a `bytearray` and wiped; therefore no secret-in-RAM risk remains.”

### Issue-by-issue analysis

1. `logger.debug(request.json)` can persist **the entire cleartext password**, especially if log collectors or tracing ship events to external infrastructure.
2. `password` is an immutable `str` created by the framework; application-level wiping cannot erase string contents via standard Python APIs.
3. `password.encode("utf-8")` creates temporary `bytes`; `bytearray(...)` creates a separate buffer; `bytes(password_buffer)` creates yet another **immutable copy**.
4. If `verify_password` raises an exception, `wipe_owned_buffer` **does not run** because `try/finally` is missing.
5. There are no request size limits, rate limits, or KDF concurrency caps: bots can exhaust server resources.
6. `create_full_session()` right after password verification could bypass MFA if the account requires it.
7. There is no visible mechanism for historical salt/cost selection or Unicode password policy handling; ad-hoc encoding does not prove accurate verification in all cases.

### Remediation

- Remove request-body/password logging from logs and telemetry; add endpoint redaction filters.
- Limit body size, password length, and concurrent KDF tasks before starting verification.
- Avoid unnecessary copies, but do not trade away a trusted Argon2id API just to eliminate one `bytes` copy.
- When using owned mutable buffers, wipe in `finally` and document runtime limitations.
- Verify using the stored hash/salt/cost; handle legacy algorithms and Unicode policies explicitly.
- Issue full sessions only **after MFA and account policies succeed**, using generic error messages to avoid account enumeration.
- Audit crash dump, heap dump, and tracing policies in production.

### Discussion questions

1. Why does wiping a `bytearray` not erase the framework-created `str` `password`?
2. When calling `bytes(password_buffer)`, which memory region still holds the secret after the original buffer is wiped?
3. Why are `del`, `gc.collect()`, and `view.release()` not equivalent to zeroization?
4. When the runtime uses native extensions, who is responsible for protecting copies outside the Python heap?
5. Why can logging the request body be far more severe than holding a buffer for a few milliseconds?
6. Which secrets should be managed in KMS/HSM rather than placed in global variables?
7. Why can code use Argon2id properly yet still be vulnerable to credential stuffing via the API?
8. When must an old hash be rehashed, and why does that not require decrypting the password hash?

## 16. Implementation checklist

- [ ] Identify entry/exit points of passwords, peppers, tokens, and keys; map memory data flows.
- [ ] Avoid storing cleartext passwords or password-equivalent secrets in databases, caches, message queues, logs, or analytics.
- [ ] Reduce lifetimes and copy counts; avoid unnecessary `str`/`bytes`/hex/Base64 conversions.
- [ ] Distinguish mutable byte buffers you own from references/views/immutable copies.
- [ ] Use `try/finally` to overwrite owned `bytearray`/`Buffer`/`byte[]` on feasible paths.
- [ ] Never promise zeroization erases all copies retained by GC, runtime, native libraries, swap, or dumps.
- [ ] Maintain access/diagnostic policies for heap dumps, core dumps, debuggers, and snapshots.
- [ ] Never pass secrets in URLs, non-TLS HTTP, logs, error responses, or exception messages.
- [ ] Handle Unicode/UTF-8 input and byte lengths consistently per policy without truncating secrets.
- [ ] Hash passwords using appropriate Argon2id/bcrypt/scrypt/PBKDF2, fresh salt per hash, and benchmarked work factor.
- [ ] Verify using historical salt/cost without generating a new salt; rehash only after successful verification.
- [ ] Protect peppers and long-term keys under secret-management policies outside the database.
- [ ] Enforce rate limiting, KDF slots, generic messages, MFA/step-up, and session revocation.
- [ ] Test wiping on success/error, copy vs. view, Unicode, legacy hashes, concurrency, and log redaction.
- [ ] Never use real passwords in dumps/tests, and never claim stronger security than available evidence supports.

### Self-check questions

1. Why are Python `str` and `bytes` not easily zeroizable?
2. How does a `memoryview` differ from a `bytes(buffer)` copy when the original buffer is wiped?
3. What does `try/finally` accomplish, and why does it still not guarantee wiping if the process is killed?
4. Why can secrets remain in RAM even after all Python variables are `del`eted?
5. Does Java `char[]` hold UTF-16 or UTF-8? How does this affect emoji passwords?
6. Why should `Buffer.allocUnsafe` not be used for data that might be sent out to clients?
7. How do salts and peppers differ in secrecy and memory management?
8. Should SHA-256 be used directly to store passwords if RAM is carefully wiped?
9. Why must bcrypt's byte limit be considered before hashing Unicode?
10. Why does zeroization not replace TLS, MFA, rate limiting, and process memory read access controls?

**Key point:** **byte arrays allow an application to overwrite a memory region it owns**, helping reduce how long secrets persist in that region. However, `bytearray`, `byte[]`, or Node `Buffer` **cannot guarantee erasing every copy** in immutable strings, native libraries, GC, swap, or heap dumps. Strong protection requires reducing copies and logs, keeping data short-lived, using TLS and system permissions, managing KMS/peppers, while continuing to store passwords with **appropriate Argon2id/scrypt/bcrypt/PBKDF2, salts, and work factors**, rate limiting, MFA, and session management.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing, salts, peppers, work factors, and verifier management.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycles, access restrictions, incident handling, and threat-model-based memory protection.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping secrets out of logs, protecting authentication events.
- Python, [Built-in Types: bytearray, bytes, memoryview](https://docs.python.org/3/library/stdtypes.html#binary-sequence-types-bytes-bytearray-memoryview) — mutability and buffer semantics.
- Python, [hashlib.pbkdf2_hmac() and scrypt()](https://docs.python.org/3/library/hashlib.html) — KDFs using salt/cost and bytes-like data.
- Python, [hmac.compare_digest()](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — verifier comparison reducing content-dependent timing leaks.
- Oracle Java, [Arrays.fill](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html) and [PBEKeySpec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html) — clearing array contents and managing password copies in Java.
- Node.js, [Buffer](https://nodejs.org/api/buffer.html) — mutable byte buffers, `fill`, `subarray`, and `allocUnsafe`.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id memory/cost and cryptographic parameters.
