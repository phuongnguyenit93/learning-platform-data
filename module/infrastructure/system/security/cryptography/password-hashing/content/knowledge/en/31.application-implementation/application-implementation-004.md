# Parameter Configuration

**Parameter configuration** in password hashing is the practice of selecting, storing, enforcing, monitoring, and upgrading the **password key derivation algorithm (password KDF) and its computational cost** for an application. An implementation that calls `hash()` or `verify()` properly can still be insecure or fragile if cost is set too low, concurrent requests over-allocate RAM, salts are generated improperly, hash metadata is omitted, or clients control parameters.

This lesson belongs to the **Application Implementation** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords securely against **offline guessing**, distinguishing one-way password hashing from reversible encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, applying per-record salts, tuning cost, upgrading hashes, and protecting login flows. This lesson focuses on **operable configuration**: from policies for new records to verifying historical records, measuring latency/RAM, and handling changes under load.

> **Principle:** choose a benchmarked **current hashing policy**; every password record must carry enough **algorithm, version, salt, and parameter** metadata for future verification. The library generates salts with a CSPRNG; the verifier uses **stored metadata**, never substituting newer default costs. Every parameter must be validated and resource-bounded; upgrade hashes **only after successful password verification**.

## 1. Why Is Password KDF Configuration a Security Decision?

Human-chosen passwords are not uniformly random. When a database containing password hashes is stolen, an attacker can run guesses:

```text
Password candidate -> password KDF(salt, params) -> compare to stolen hash
       |
       +-- Wrong -> try next candidate
       +-- Right -> recovered or guessed an authentication secret
```

Attackers run these guesses **offline** on their own hardware without sending requests to your server. API rate limiting **does not** slow down these guesses. A password KDF is designed to make each candidate cost much more work than a fast hash like `SHA-256(password)`.

However, cost also impacts the legitimate server: every login must run the KDF using the **parameters of the record being verified**. Raising cost without accounting for hardware capacity lets bots trigger **DoS** via mass verification requests. Thus:

- **Cost too low:** dumped password hashes are cracked faster.
- **Cost too high:** server CPU/RAM usage, login latency, and infrastructure costs climb; risk of overload under concurrency.
- **Inconsistent cost:** some accounts remain on weak historical settings; the verifier must handle history safely.
- **Client-chosen cost:** attackers can specify resource-exhausting costs or weak algorithms.
- **Missing metadata:** changing default config leaves the server unable to verify hashes created under older profiles reliably.

### Two Attack Vectors to Distinguish

| Threat | Primary controls needed | Role of KDF parameters |
| --- | --- | --- |
| **Offline guessing after DB leak** | Dedicated password KDF, unique salts, strong passwords | Directly determines work per candidate |
| **Credential stuffing / online brute force** | Rate limiting, MFA/passkeys, anomaly detection, generic public errors | Cost adds server work; does not replace rate limits |
| **KDF exhaustion / DoS** | Parameter validation, concurrency limits, admission control | Must block dangerous parameters and concurrent overload |
| **Plaintext/pepper leaks at runtime** | Secret management, log redaction, OS hardening | High cost cannot erase plaintext or protect a leaked pepper |
| **Phishing / session hijacking** | Phishing-resistant MFA, session and recovery protections | KDF does not directly prevent phishing |

**Password hashing is not encryption:** there is no "decryption" operation to recover old passwords, regardless of raising or lowering cost. When changing policies, the system needs a freshly verified password from the user or a secure password reset workflow.

## 2. Distinguishing Algorithm, Parameters, Salt, Pepper, and Output

Before writing a configuration file, define the role of each element:

| Element | Example | Secret? | Role |
| --- | --- | --- | --- |
| **Algorithm/scheme** | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` | No | Specifies the password derivation mechanism |
| **Algorithm version** | Argon2 `v=19` in PHC | No | Ensures matching version rules during verification |
| **Cost parameters** | Argon2 `m,t,p`; bcrypt `cost`; scrypt `N,r,p`; PBKDF2 `iterations` | No | Controls computational and/or memory cost |
| **Salt** | Random byte string unique per record | **No** | Prevents identical passwords from yielding identical hashes and thwarts precomputation |
| **Derived tag/digest** | Stored KDF output | Not plaintext, yet highly sensitive | Value used to verify candidates |
| **Pepper**, if used | Secret in KMS/HSM/secret manager | **Yes** | Extra protection layer under a designed scheme |
| **Encoding profile** | `unicode-nfc-utf8-v1` | No | Defines how Unicode passwords map to bytes |
| **Policy version** | `password-hash-policy-v4` | No | Tracks the config used for new hashes and rehash decisions |

Salts must be generated by a **CSPRNG**, be long enough per policy, and differ across records with overwhelming probability. When using a library's high-level API, let the library generate salts; with low-level APIs, use a secure primitive like `secrets.token_bytes()`. **Never use usernames, timestamps, IPs, or passwords as salts**, and never reuse a constant salt across accounts.

**Pepper is neither salt nor public parameter.** Never store pepper in PHC strings, databases, logs, or public config files. If pepper rotation is required, store a non-secret key ID/version and server-side secret management logic, with outage/recovery plans for KMS disconnects. Do not invent ad-hoc schemes to mix pepper into passwords without design review.

## 3. Selecting an Algorithm for the Application

The four commonly referenced password KDFs do not share the same parameter model:

| Algorithm | Key config parameters | Resource profile | Key considerations |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism`, `hash_len`, `salt_len` | Memory and CPU; memory-hard capability | Balance RAM per verify, passes, and parallelism |
| **bcrypt** | `cost`/`rounds`, salt from `gensalt` | Primarily CPU work scaling with cost | Many implementations cap input at **72 bytes**; check legacy behavior |
| **scrypt** | `N`/`n`, `r`, `p`, `dklen`, API `maxmem` budget | Memory-hard at roughly `128 × N × r` bytes basic working memory | `N` is typically a power of two; validation/budgets are critical |
| **PBKDF2** | PRF (e.g., HMAC-SHA-256), `iterations`, `dklen`, salt | Primarily repeated HMAC computation | Not memory-hard like Argon2id; fits compatibility/compliance needs |

**Argon2id** generally fits new deployments when maintained libraries exist and infrastructure supports bounded memory usage. **scrypt** is also memory-hard. **bcrypt** is widespread in existing systems, though byte limits and library history require attention. **PBKDF2-HMAC** remains relevant in compatibility or compliance environments, despite lacking the memory-hardness of Argon2id/scrypt.

Selection must not rely solely on "fastest algorithm" or "highest iteration count." Parameters use **different units and cost models**, so you cannot look at `Argon2 t=3` vs. `PBKDF2 iterations=600000` and judge relative strength by raw numbers alone.

### Do Not Treat Illustrative Values as Universal Rules

Code snippets in this lesson use **illustrative configurations for learning and measurement**. No single parameter set fits every library version, hardware profile, traffic load, regulatory constraint, or threat model. Prior to release, check applicable security/compliance standards and benchmark on production-like infrastructure.

## 4. Argon2id: Understanding `m`, `t`, and `p` Before Configuring

Argon2id encoded hashes typically use PHC format:

```text
$argon2id$v=19$m=65536,t=3,p=1$<base64-salt>$<base64-tag>
```

Fields in the example:

- `argon2id`: algorithm variant to use.
- `v=19`: Argon2 version encoded in the record, not a cost parameter.
- `m=65536`: Argon2 memory budget, typically expressed in **KiB**; `65536 KiB = 64 MiB`.
- `t=3`: number of passes (*time cost*) as defined by the library; raising `t` increases work.
- `p=1`: parallelism/lanes parameter; raising `p` can change CPU thread utilization.
- `salt`: random salt bytes, typically Base64-encoded in the record.
- `tag`: derived password output matched by the verifier.

**Common misconception:** assuming `p=4` means four independent "rounds of protection," or `m=65536` means 64 MiB **per lane**. In Argon2, `memory_cost` specifies the **total memory budget per the algorithm's definition**—do not simply multiply `m × p` to estimate RAM. Meanwhile, execution threads and real library overhead can exceed theoretical working memory, so measure inside the real process.

### Strength vs. Operational Impact

| Change | Intended effect | Risk if unmeasured |
| --- | --- | --- |
| Increase `memory_cost` | Forces more memory per guess | RAM exhaustion under concurrent verifications, swapping/OOM |
| Increase `time_cost` | Increases work per candidate | Higher p95/p99 login latency and longer CPU saturation |
| Adjust `parallelism` | Changes lane/CPU usage, may improve latency on some hosts | CPU contention under load, excessive thread spawning |
| Increase `salt_len` | Expands random salt space | Does not substitute for work cost; slightly longer metadata |
| Increase `hash_len` | Alters derived tag length | Does not strengthen weak passwords; verifiers must agree |

An **illustrative benchmark starting point** might be `m=65536 KiB, t=3, p=1, salt_len=16 bytes, hash_len=32 bytes`. This is **not a fixed minimum or universal recommendation**. For instance, on memory-constrained hosts serving hundreds of concurrent logins, a 64 MiB/verify budget may be infeasible without strict admission control.

### Python `argon2-cffi` Example

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# ILLUSTRATIVE policy; benchmark and follow organizational policy before production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,       # KiB = 64 MiB
    parallelism=1,
    hash_len=32,             # Tag length (bytes).
    salt_len=16,             # Library-generated random salt.
    type=Type.ID,            # Argon2id.
)

encoded = hasher.hash("Example password for learning only")

def verify_candidate(candidate: str, stored_phc: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except VerifyMismatchError:
        return False           # Wrong password.
    except (InvalidHashError, VerificationError):
        # Do not expose format/algorithm error details to the client.
        # Production: fail closed, log safe technical error code.
        return False

assert verify_candidate(
    "Example password for learning only", encoded
)
assert not verify_candidate("wrong password", encoded)
```

**Key points:**

1. `hasher.hash()` **generates a new salt** for new records. `hasher.verify()` reads parameters **and salt from `stored_phc`**, rather than overriding old metadata with new `m/t/p` defaults.
2. `Type.ID` selects Argon2id; do not confuse it with Argon2i/Argon2d, and never let clients pick the algorithm type.
3. `InvalidHashError`/`VerificationError` must **fail closed** and remain internally distinct from password mismatches; public responses should avoid revealing account hash types.
4. The educational code above lacks rate limiting, MFA, sessions, input-size caps, timeouts, and system error handling; **do not treat it as a complete login endpoint**.
5. If the KDF runs on native/worker threads, add **concurrent verification caps** and RAM limits beyond what `PasswordHasher` provides alone.

## 5. bcrypt: `cost` Is Not Password Character Count

bcrypt embeds a **cost parameter** in the encoded hash, such as:

```text
$2b$12$<salt-and-hash-encoded>
      ^^
      cost = 12 (illustrative)
```

bcrypt work grows **roughly exponentially (by powers of two)** for each +1 step in cost, so changing from `12` to `13` roughly **doubles** computation per attempt under identical conditions. That **does not mean latency always doubles exactly** under all loads: caches, CPU scheduling, and runtime affect real timing.

```python
import bcrypt

def bcrypt_bytes(password: str) -> bytes:
    # Illustrates a pre-selected NFC/UTF-8 profile only.
    # Different systems may have different profiles requiring versioning.
    import unicodedata

    data = unicodedata.normalize("NFC", password).encode("utf-8")
    if len(data) > 72:
        raise ValueError("Password exceeds 72-byte bcrypt policy")
    return data

def create_bcrypt_hash(password: str) -> bytes:
    return bcrypt.hashpw(
        bcrypt_bytes(password),
        bcrypt.gensalt(rounds=12),  # Illustrative value.
    )

def verify_bcrypt(password: str, encoded: bytes) -> bool:
    try:
        return bcrypt.checkpw(bcrypt_bytes(password), encoded)
    except (ValueError, TypeError):
        # Format/input errors must never turn into login success.
        return False
```

### The **72-Byte** Limit, Not 72 Characters

Many bcrypt implementations carry a historical **72-byte** input limit. For instance, an emoji can take 4 UTF-8 bytes; 19 identical emojis take 76 bytes even though the UI shows 19 characters. Older bcrypt libraries may **silently truncate past 72 bytes**, whereas newer versions may reject long inputs.

**Never abruptly switch all legacy accounts** to the rejecting branch and lock users out. Determine historical hash creation behavior, Unicode/encoding profiles, long-password handling, and a password-update plan. If a legacy verifier only proved the first 72 bytes matched, never assume **the entire long candidate string** was verified when upgrading to Argon2id.

Beyond cost, account for bcrypt prefixes/versions such as `$2a$`, `$2b$`, or library-specific historical variants. **Never rewrite prefixes via string editing**; use a vetted compatible verifier and post-verification upgrade workflow.

## 6. scrypt: `N`, `r`, `p`, and Memory Budgets

In Python, `hashlib.scrypt()` takes:

- `n`: cost parameter, typically a power of two greater than 1; raising `n` increases memory/work.
- `r`: *block size*, affecting memory and computation.
- `p`: *parallelization parameter*, affecting total work—do not assume it always spawns exactly `p` threads.
- `dklen`: derived key output length.
- `maxmem`: API/implementation memory cap, **not a cryptographic strength parameter equivalent to `N/r/p`**.

Primary scrypt working memory is commonly estimated as:

\[
M_{\mathrm{scrypt}}\approx128\times N\times r\ \text{bytes}.
\]

For example, `N=2^15, r=8` corresponds to roughly `128 × 32768 × 8 = 33,554,432 bytes`, or **32 MiB of primary working memory** excluding overhead. This figure **is not a cap on total process RSS**.

### Python Example Using Metadata Records

```python
import base64
import binascii
import hashlib
import hmac
import secrets

SCRYPT_POLICY = {
    "algorithm": "scrypt",
    "n": 2**15,
    "r": 8,
    "p": 1,
    "dklen": 32,
    "maxmem": 64 * 1024 * 1024,  # Illustrative API ceiling.
}

def new_scrypt_record(password_bytes: bytes) -> dict:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=SCRYPT_POLICY["n"],
        r=SCRYPT_POLICY["r"],
        p=SCRYPT_POLICY["p"],
        dklen=SCRYPT_POLICY["dklen"],
        maxmem=SCRYPT_POLICY["maxmem"],
    )
    return {
        "algorithm": "scrypt",
        "n": SCRYPT_POLICY["n"],
        "r": SCRYPT_POLICY["r"],
        "p": SCRYPT_POLICY["p"],
        "dklen": SCRYPT_POLICY["dklen"],
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(digest).decode("ascii"),
    }

def verify_scrypt(password_bytes: bytes, record: dict) -> bool:
    # Enforce strict bounds BEFORE allocating memory from record metadata.
    if record.get("algorithm") != "scrypt":
        return False
    n, r, p, dklen = (
        record.get("n"), record.get("r"),
        record.get("p"), record.get("dklen"),
    )
    if any(type(x) is not int for x in (n, r, p, dklen)):
        return False
    if not (2**14 <= n <= 2**17 and n & (n - 1) == 0):
        return False
    if not (1 <= r <= 16 and 1 <= p <= 4 and dklen == 32):
        return False
    if 128 * n * r > 64 * 1024 * 1024:
        return False
    try:
        salt = base64.b64decode(record["salt"], validate=True)
        expected = base64.b64decode(record["digest"], validate=True)
        if len(salt) != 16 or len(expected) != dklen:
            return False
        actual = hashlib.scrypt(
            password_bytes, salt=salt,
            n=n, r=r, p=p, dklen=dklen,
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
```

**Limitations of this example:** the `n/r/p`, `maxmem`, and `dklen` bounds illustrate **resource control on accepted records**, not a universal policy. Parameter combinations close to `maxmem` may be rejected by libraries due to overhead; benchmark and test on your actual runtime/OpenSSL version. Production also needs **type/length checks before Base64 decoding**, password size caps, rate limits, concurrency bounds, and internal error classification.

**Never take `n/r/p` or `maxmem` from an HTTP client.** Parameters may be read from stored password records, yet they must still be treated as **bounded data**: corrupted DB rows, buggy migrations, or records tampered with by an attacker could cause excessive allocation if trusted blindly.

## 7. PBKDF2: PRF, Iterations, and Derived-Key Length

With PBKDF2, minimum parameters typically include **PRF**, `iterations`, unique salt, and `dklen`. For example:

```text
scheme = PBKDF2-HMAC-SHA256
iterations = 600000             # ILLUSTRATIVE.
salt_len = 16 bytes
dklen = 32 bytes
text_profile = unicode-nfc-utf8-v1
```

Iteration counts increase work per guess, though they do not provide **memory-hardness** like Argon2id or scrypt. Pick a PRF (e.g., HMAC-SHA-256), set `iterations` per policy, and compare outputs with a mechanism that minimizes byte-wise timing leaks.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

PBKDF2_ITERATIONS = 600_000       # Illustrative example.
PBKDF2_MAX_VERIFY_ITER = 2_000_000
DERIVED_KEY_LEN = 32

def new_pbkdf2_record(password_utf8: bytes) -> dict:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password_utf8,
        salt, PBKDF2_ITERATIONS, dklen=DERIVED_KEY_LEN,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "iterations": PBKDF2_ITERATIONS,
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(derived).decode("ascii"),
    }

def verify_pbkdf2(password_utf8: bytes, record: dict) -> bool:
    if record.get("scheme") != "pbkdf2-hmac-sha256":
        return False
    count = record.get("iterations")
    if type(count) is not int:
        return False
    if not (100_000 <= count <= PBKDF2_MAX_VERIFY_ITER):
        return False
    try:
        salt_text = record["salt"]
        digest_text = record["digest"]
        if not isinstance(salt_text, str) or not isinstance(digest_text, str):
            return False
        if len(salt_text) > 128 or len(digest_text) > 128:
            return False
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        if len(salt) != 16 or len(expected) != DERIVED_KEY_LEN:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password_utf8,
            salt, count, dklen=DERIVED_KEY_LEN,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, binascii.Error):
        return False
```

### Three Non-Negotiable Points

1. **Never use raw `SHA256(password)` in place of PBKDF2.** Fast hashes make candidate testing cheap and typically lack proper password-KDF salting.
2. `hmac.compare_digest()` only reduces timing leaks **over the bytes being compared**; it does not make the entire login endpoint constant-time, since username lookups, format errors, and legacy KDFs still vary in duration.
3. The `100000–2000000` bounds in code are **examples of parameter validation**. If legacy records fall outside that range, do not silently disable verification across the board: design a controlled legacy verifier or password reset plan. Allowing massive iteration counts from corrupted records risks DoS.

For new systems, prefer APIs supporting **encoded records, salt/iteration metadata, schema validation, and maintained verifiers**. Low-level code clarifies parameters but makes full-lifecycle implementation error-prone.

## 8. Policy for New Hashes Differs from Stored Hash Parameters

**This is the single most important distinction when changing configuration.**

Suppose yesterday the system generated Argon2id hashes with `m=32768,t=3,p=1`. Today operations updates policy to `m=65536,t=3,p=1`. When a user logs in:

1. Server retrieves the **old record** with `m=32768`.
2. Verifier uses the **parameters encoded inside the old record** to verify the candidate password.
3. If wrong, return a generic error and **do not** create a new hash.
4. If right, check whether the record needs upgrading to current policy.
5. If needed, create a **new hash from the freshly verified password** using a fresh salt and new settings.
6. Persist the new hash via a conditional update, then proceed with MFA/session policy.

```mermaid
flowchart TD
    A["Read password record"] --> B["Select verifier by stored scheme/profile"]
    B --> C["Validate cost and record structure"]
    C --> D["Verify using OLD salt and params"]
    D -->|Mismatch| E["Generic authentication failure"]
    D -->|Match| F{"Policy upgrade needed?"}
    F -->|No| G["Proceed to MFA/session"]
    F -->|Yes| H["Re-hash candidate password with NEW salt and params"]
    H --> I["Conditional DB update / compare-and-swap"]
    I --> G
```

**Never compute `new_hasher.hash(candidate)` and compare strings against `stored_hash`:** fresh salts ensure the strings differ even when the password is right. Never try to "raise cost" by rewriting `m/t/p` characters inside a PHC record: the KDF tag was derived under the old parameters, so editing metadata breaks verification or corrupts records.

### `check_needs_rehash` Example

```python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

CURRENT_POLICY = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=1,
    hash_len=32, salt_len=16, type=Type.ID,
)

def login_verify_and_maybe_rehash(user, password, repository):
    # user.password_hash is a stored, parsed/validated record.
    old_encoded = user.password_hash
    try:
        if not CURRENT_POLICY.verify(old_encoded, password):
            return False
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Record error or library cannot verify: fail closed.
        # Audit technical incident via code, log neither plaintext nor hash.
        return False

    if CURRENT_POLICY.check_needs_rehash(old_encoded):
        replacement = CURRENT_POLICY.hash(password)
        # Conditional update prevents overwriting concurrent resets/changes.
        repository.replace_hash_if_unchanged(
            user_id=user.id,
            expected_old_hash=old_encoded,
            replacement_hash=replacement,
        )
    return True  # Only confirms password factor; MFA may still be required.
```

**Important:** the snippet above is **application pseudocode**: `repository.replace_hash_if_unchanged` is not part of `argon2-cffi`. It must be implemented via DB transactions/compare-and-swap with appropriate retry and monitoring. If rehashing fails after password verification succeeds, enforce an explicit policy for login/telemetry without leaking plaintext, losing the old hash, or overwriting newer password changes.

This snippet does not yet handle **legacy bcrypt/PBKDF2/scrypt**: you need an algorithm-specific legacy verifier dispatcher and planned migration. Never assume `PasswordHasher.verify()` reads every hash format. The library handles cost changes within the Argon2 family, not bcrypt strings.

## 9. Designing a Versioned Configuration Policy

Do not scatter KDF cost literals across signup, login, reset, and background workers. A system should maintain:

- **Current policy:** used for hashing new accounts, password changes, and authorized rehashes.
- **Accepted legacy profiles:** older formats/algorithms that verifiers may still check **within resource caps**.
- **Record metadata:** exact algorithm, version, salt, cost, text encoding profile, and pepper key ID if used.
- **Operational guardrails:** caps on input/record sizes, KDF concurrency, total RAM, timeouts, and rate limiting.
- **Policy version/audit:** tracks which revision is active, enabling safe rollbacks/canaries without corrupting records.

**Illustrative** configuration content:

```yaml
password_hashing:
  current_policy: "argon2id-v3"
  policies:
    argon2id-v3:
      algorithm: "argon2id"
      time_cost: 3
      memory_cost_kib: 65536
      parallelism: 1
      salt_len_bytes: 16
      hash_len_bytes: 32
      text_profile: "unicode-nfc-utf8-v1"
  verification_guards:
    max_password_utf8_bytes: 1024
    max_encoded_record_bytes: 4096
    kdf_inflight_per_instance: 8
    request_body_limit_bytes: 8192
  legacy:
    accept_profiles:
      - "argon2id-v2"
      - "bcrypt-v1"
      - "pbkdf2-sha256-v1"
```

**This is not a file to create for the user** nor a drop-in schema for every framework. It illustrates the boundary between **hash creation policy**, **legacy record metadata**, and **operational guardrails**.

Illustrative values such as `kdf_inflight_per_instance=8` or `max_password_utf8_bytes=1024` must be tuned for features, concurrency, UX expectations, and RAM budgets rather than copied verbatim.

### Never Put Secrets in Versioned Config

Peppers, HMAC keys, or KMS credentials **must not** appear in plaintext inside developer-readable config files or source code. Configs may hold **secret references** or key IDs, while secrets live in access-controlled secret managers. Never dump all environment variables on startup, as that can leak secrets.

## 10. Configuration from Environment Variables: Validate at Startup

For operations, parameters may come from environment/deployment configs, but **must be validated on startup**. If invalid, fail configuration loading and refuse to serve logins under an unknown policy rather than silently lowering cost.

```python
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Argon2idPolicy:
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_len: int
    hash_len: int

def required_int_env(name: str) -> int:
    # Reject floats, negatives, malformed strings, or silent defaults.
    raw = os.environ[name]
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 9:
        raise ValueError("Invalid integer config: " + name)
    return int(raw)

def load_policy() -> Argon2idPolicy:
    p = Argon2idPolicy(
        memory_kib=required_int_env("AUTH_ARGON2_MEMORY_KIB"),
        time_cost=required_int_env("AUTH_ARGON2_TIME_COST"),
        parallelism=required_int_env("AUTH_ARGON2_PARALLELISM"),
        salt_len=required_int_env("AUTH_ARGON2_SALT_LEN"),
        hash_len=required_int_env("AUTH_ARGON2_HASH_LEN"),
    )

    # Ranges are ONLY for startup-validation illustration, not a standard.
    if not (8192 <= p.memory_kib <= 262144):
        raise ValueError("Configured memory out of validated range")
    if not (1 <= p.time_cost <= 10):
        raise ValueError("Configured time cost out of validated range")
    if not (1 <= p.parallelism <= 8):
        raise ValueError("Configured parallelism out of validated range")
    if not (16 <= p.salt_len <= 32 and 16 <= p.hash_len <= 64):
        raise ValueError("Invalid salt/hash length")
    return p

# Config errors must halt startup/deployment:
# never silently fall back to SHA-256(password) or weak cost.
```

**Note:** a validator alone does not prove a config is **strong enough**. Values inside these bounds still require security review and benchmarking. Additionally, `os.environ` is not a perfect vault, and **environment variables can be exposed via tooling/dumps**; public KDF parameters are fine there, while peppers/keys need dedicated protection.

### Disallow Client Overrides

Requests shaped like this must **never dictate runtime cost**:

```json
{
  "username": "user@example.test",
  "password": "example",
  "algorithm": "pbkdf2",
  "iterations": 1,
  "memory_cost": 999999999
}
```

Client-supplied `algorithm`, `iterations`, or `memory_cost` are untrusted. The server must determine **algorithm/parameters from the stored record and managed config**, enforcing bounds on valid records. Never let registration endpoints accept `rounds=1` for testing convenience.

## 11. Benchmarking: Choose Cost by Measurement, Not Intuition

You cannot pick reliable parameters by reading someone else's machine benchmark. Environments differ in CPU, RAM, cgroup limits, schedulers, VM/containers, CPU throttling, co-located workloads, and concurrency.

### Step 1 — Define Requirements

- **Risk:** account sensitivity, DB exposure risk, applicable standards/policies.
- **Latency budget:** acceptable duration for valid logins, p50/p95/p99, including peak hours.
- **Throughput:** logins/second, password resets/changes, expected bursts.
- **Capacity:** CPU cores, RAM available to auth service, container memory limits, worker layout.
- **Abuse exposure:** botnets, username spraying, credential stuffing, KDF DoS, edge rate limiting.
- **Compatibility:** legacy algorithms, Unicode/byte lengths, weak client devices if relevant.

### Step 2 — Measure Single Hash and Verify Cost

In an authorized test environment, using **synthetic** passwords and random salts, measure hash creation and verification with a monotonic clock. Measure **cold/warm**, machine types, and library versions separately. Example **benchmark harness**:

```python
import statistics
import time

# Pseudocode; functions are supplied from test verifier.
def measure_ms(fn, repeats: int = 20) -> dict:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    p95_index = min(len(samples) - 1, int(0.95 * len(samples)))
    return {
        "median_ms": statistics.median(samples),
        "p95_sample_ms": samples[p95_index],
        "max_ms": max(samples),
    }

# Pass operations using synthetic passwords and test records only.
# Measure concurrency and RSS separately; this snippet measures latency only.
```

**Note:** 20 samples are for measurement-code illustration only, **insufficient for stable p95/p99 numbers**. Production-grade benchmarks require warm-ups, many iterations, concurrent load testing, resource profiling, controlled configuration comparisons, and variance analysis.

### Step 3 — Measure Under Concurrent Load

Single-verify latency **does not predict** latency when 50 requests arrive together. With Argon2id `memory_cost=65536 KiB`, allowing 16 concurrent operations already requires a working memory budget of roughly:

\[
16\times64\,\mathrm{MiB}=1024\,\mathrm{MiB}=1\,\mathrm{GiB}.
\]

That excludes runtime, stacks, DB clients, caches, KDF copies, and overhead. If each node only has 1 GiB of free RAM, permitting 16 concurrent KDF calls risks OOM even if sequential benchmarks look fast.

**Measure:** RSS/heap, peak memory, CPU throttling, in-flight KDFs, queue depth, timeouts, p95/p99, and policy-rejected requests. For CPU-heavy bcrypt/PBKDF2, measure CPU/worker contention; for Argon2id/scrypt, measure both RAM and CPU together.

## 12. KDF Capacity Planning and Admission Control

Think of every verification as a job requiring a **resource permit**:

```text
HTTP request
    |
    v
Input validation / request body limit
    |
    v
Rate limit by source + identifier + route
    |
    v
Load record / validate scheme + params + encoding profile
    |
    v
Acquire KDF slot from bounded semaphore/queue
    |
    +-- No slot / wait timeout -> controlled rejection
    |
    v
Verify using record's exact KDF
    |
    v
Release slot in finally
    |
    v
MFA / risk policy / session or generic error
```

If a node's KDF RAM budget is `M_budget` and each policy KDF takes roughly `M_one`, a rough upper bound is:

\[
N_{\mathrm{concurrent}}\leq
\left\lfloor \frac{M_{\mathrm{budget}}}{M_{\mathrm{one}}+\mathrm{overhead}} \right\rfloor .
\]

**This is only an estimation model**; measure actual RSS. Never assign all host RAM to the KDF budget; OS, app heap, DB connections, TLS, caches, and other workers need headroom. When multiple instances share a host, budget across **all containers/processes**, not just one process.

### Why Rate Limit **Before the KDF**?

If the system only records "too many requests" after running Argon2id, bots have already forced the server to spend RAM and CPU before getting blocked. Apply layered defenses:

1. **Edge/API gateway:** cheap limits by source signals, body size, and bursts.
2. **Auth service:** limits by canonicalized identifier, behavior, and account policy, avoiding account enumeration.
3. **KDF admission control:** cap on concurrent heavy tasks; bounded queues and timeouts.
4. **Security controls:** MFA/passkeys, credential-stuffing detection, anomaly alerts.

For non-existent usernames, skipping the KDF can introduce a **timing discrepancy**; dummy hashes reduce this gap but still consume resources and must pass through the same admission control. Never claim an entire endpoint is "constant-time" just because bytes are compared with `hmac.compare_digest`.

## 13. Validating Parameters from Password Records Before Verification

Even though metadata lives in the database, **it is not exempt from validation**. Records can be corrupted by serialization bugs, imports, migrations, DBA actions, or an attacker who gained DB write access. Extreme values can force the server to burn excessive CPU/RAM before even deciding whether the password matches.

```text
Valid record:
  argon2id, m=65536 KiB, t=3, p=1 -> Verified within measured budget

Tampered record:
  argon2id, m=1073741824 KiB, t=999999, p=999 -> OOM / DoS
```

Those extreme values are **examples of invalid input**, not permitted configs. The verifier must reject out-of-bounds parameters **before allocation**.

| Data | Check | Risk if skipped |
| --- | --- | --- |
| `scheme`, version | Algorithm/version in allowlist | Fallback to weak algorithm or misparsing |
| `Argon2 m/t/p` | Integer type, bounds, and relational validity | OOM or prolonged CPU lockup |
| `bcrypt cost/prefix` | Prefix and cost within supported profile | Excessive cost, invalid records |
| `scrypt N/r/p` | `N` power of two, bounds, and RAM estimate | Over-budget memory allocation |
| `PBKDF2 PRF/iterations` | PRF allowlist and bounded iteration count | CPU tied up by massive iteration counts |
| Salt/derived key | Encoding, size, and data type | Parser abuse or record errors |
| Text profile | Server-supported, read from record | Misencoded Unicode, unbounded fallbacks |
| Pepper key ID | Valid reference to managed secret | Arbitrary key selection or skipping secret |

**Legacy compatibility does not mean accepting unbounded costs.** If old records sit outside current policy, define an explicit **bounded legacy profile** rather than opening limits to arbitrary values. PHC/bcrypt parsing is security-sensitive: prefer maintained libraries; if a library lacks pre-allocation validation, add app-layer guards and worker limits.

Record errors should **fail closed**—never switch to `SHA256(password)` or lower cost for a "temporary" login. Never return messages like `Invalid PHC m_cost for account user@example.test` to clients: that leaks account status and system internals. Emit sanitized internal incident codes and appropriate generic public responses.

## 14. Unicode, Byte Length, and Input Profiles

Password KDFs operate on bytes. Before invoking the KDF, the application needs a consistent policy mapping Unicode strings to **UTF-8**, with or without a Unicode normalization step per policy.

```text
User-submitted password
    -> Record's Unicode profile (e.g., NFC / raw)
    -> Strict UTF-8 encode
    -> Validate byte length against KDF/policy
    -> Verify with record's salt/cost
```

Decisions to make deliberately:

- **Normalization:** NFC, another policy, or none. Precomposed `é` and `e + U+0301` have different byte representations before normalization.
- **Encoding:** explicit UTF-8; do not rely on server/mobile default charsets.
- **Error handling:** reject invalid Unicode/UTF-8 instead of stripping characters with `ignore` or replacing with `?`.
- **Bounds:** enforce request body caps before parsing and password byte caps after applying profile; never silently truncate.
- **Legacy bcrypt:** many versions cap at 72 **bytes**, not 72 characters; emojis or Vietnamese diacritics cross that line quickly.
- **Profile versioning:** verify old records the way they were created; never force new NFC rules across all historical hashes.

```python
import unicodedata

def password_to_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Password must be Unicode string")
    if profile == "unicode-nfc-utf8-v1":
        value = unicodedata.normalize("NFC", password)
    elif profile == "unicode-raw-utf8-v1":
        value = password
    else:
        raise ValueError("Unsupported text profile")
    data = value.encode("utf-8", "strict")
    if not (1 <= len(data) <= 1024):
        raise ValueError("Password byte length outside policy")
    return data
```

The 1024-byte ceiling is **illustrative**, not a universal rule. Never silently `trim()`, `lower()`, casefold, or strip Vietnamese diacritics. When libraries take `str` directly, verify how they encode internally to avoid applying conflicting policies. **UTF-8 encoding adds no password entropy**; it merely preserves exact input bytes.

## 15. Salt, Hash Length, and Pepper Are Distinct Configurations

**Salt** is unique random data per password hash, normally non-secret. A 16-byte CSPRNG salt is a common illustrative choice across KDFs; exact length should follow API and policy. Let high-level libraries generate salts whenever possible. Never reuse a constant salt across accounts or derive it from timestamps, usernames, or IPs.

`hash_len`/`dklen` is the byte length of the **derived tag**. Increasing it from 32 to 64 bytes does not make a weak password strong; when changing output length, ensure verifiers understand older record formats. Never truncate tags arbitrarily to fit DB column sizes.

**Pepper** is a server-side secret, distinct from salt. If pepper is used under a reviewed scheme, manage it via secret manager/KMS/HSM with key rotation policies and failure controls. A non-secret key ID may be stored to pick the right pepper version at verification, but **never store the pepper value in PHC strings, hash databases, logs, or public configs**.

| Configuration item | Proper storage location | Properties |
| --- | --- | --- |
| Scheme/cost/salt & tag lengths | Versioned policy and record metadata | Non-secret, change-controlled |
| Per-record salt | Password record | Public, CSPRNG, unique |
| Pepper secret | Secret manager/HSM/KMS, strict ACLs | Secret, requires rotation and outage response |
| Pepper key ID | Record or non-secret metadata | References the right secret version |
| Encoding profile | Record and verifier code | Determines password bytes before KDF |

If a pepper is compromised, raising Argon2id cost on new hashes **does not erase exposure** of older hashes. If KMS is unavailable, never "skip pepper so users can still log in"; fail closed and follow availability procedures.

## 16. Rolling Out Policy Changes Across Service Versions

Raising `m/t/p` or switching KDFs affects **security, data, and operations**. A rollout plan typically includes:

1. **Inventory:** count records by scheme, cost, text profile, and compatibility; never export full hashes to dashboards.
2. **Benchmark:** measure latency and CPU/RAM/concurrency on production-like hardware.
3. **Define versions:** establish the new current policy and permitted verifiers for historical records.
4. **Roll out verifiers first:** ensure the entire fleet can read/verify the new format before generating new hashes under the new policy.
5. **Canary hash creation:** enable the new policy on signup/reset/change for a controlled slice of traffic.
6. **Rehash on verify:** upgrade logins conditionally with fresh salts, guarding against overwriting concurrent resets.
7. **Handle dormant accounts:** consider secure recovery resets rather than trying to transform old hashes directly.
8. **Monitor:** p95/p99, OOMs, login failure rates, KDF queues, upgraded record percentages, and support tickets.
9. **Rollback:** rollback code must still read new hashes or prevent incompatible writes; do not assume rolling back an image reverts database records.
10. **Evaluate legacy retirement:** disable weak verifiers only after addressing remaining old accounts and support paths.

**You cannot run an offline batch rehash directly on a DB dump** to turn millions of old password hashes into new Argon2id hashes while keeping users' passwords intact: the server lacks plaintext to re-derive. A batch job can only inventory/flag records needing upgrades or coordinate reset workflows; new hashes must come from verified candidate passwords or user-set new passwords.

### Cost Downgrade Risk During Rolling Deployments

Suppose node A runs the new policy `m=65536` while node B still runs `m=32768`. Node A rehashes a record to the new policy, and the next request hits node B. If node B runs `check_needs_rehash()` and interprets "differs from B's config" as "needs rehash," B could **downgrade the record back to a lower `m`**.

A library's `check_needs_rehash` may only test whether parameters **differ from the running instance's config**, unaware of your organization's security precedence. Roll out in order, **prevent downgrades**, version policies, or temporarily pause rehashing on older nodes. Never let two node groups ping-pong a single account's hash.

## 17. Concurrent Rehash vs. Password Reset: Preventing Overwrites

A race scenario:

```text
t0  Account holds H_old
t1  Login A verifies H_old successfully, begins computing H_rehash
t2  User resets password, writes H_reset successfully
t3  Login A runs unconditional UPDATE password_hash=H_rehash
=>  H_reset is overwritten; the new password stops working.
```

**Solution:** use conditional updates on record or version fields, never blind writes:

```sql
-- SQL PSEUDOCODE, adapt to your real DBMS.
UPDATE users
SET password_hash = :new_hash,
    hash_policy_version = :new_policy_version,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :old_record_version
  AND password_hash = :old_hash;

-- row_count=1: rehash succeeded; row_count=0: concurrent change occurred,
-- discard rehash instead of overwriting the newer credential.
```

Distinguish **`password_record_version`** (technical change to the encoded hash) from **`credential_version`** (which can drive session revocation when secrets or authentication rights change). Rehashing the same password at a higher cost **does not necessarily require revoking every session**, whereas a password reset changes the secret and typically calls for session revocation per policy.

Rehash only **after successful verification**, generate a fresh salt, and never enqueue plaintext passwords into durable job queues. For legacy bcrypt truncated at 72 bytes, trailing characters of long inputs were never verified; handle migration via a safe password change where ambiguity exists, rather than blindly rehashing the full long input as a proven secret.

## 18. Observability and Alerting for Active Policies

Password hashing configuration should not live solely in code or deployment docs. Detect when **runtime cost diverges from intent**, request volume spikes, hosts run low on RAM, or logins break after a rollout.

| Illustrative metric/log event | Meaning | What to avoid |
| --- | --- | --- |
| `auth_kdf_verify_duration_ms{scheme,policy}` | Latency by algorithm/profile | Putting email, hash, or token in metric labels |
| `auth_kdf_inflight{instance}` | Active concurrent verifications | Confusing throughput with concurrency |
| `auth_kdf_queue_depth{instance}` | Requests waiting for a slot | Unbounded queues leading to DoS |
| `auth_kdf_memory_rss_bytes` | Actual process RAM usage | Watching only theoretical `memory_cost` |
| `auth_kdf_failures_total{reason_class}` | Parse, resource, format, or mismatch failures | Logging raw exceptions with records/secrets |
| `auth_hash_rehash_total{from_policy,to_policy,outcome}` | Policy upgrade progress | High-cardinality per-account labels |
| `auth_hash_record_inventory{scheme,policy}` | Share of accounts still on legacy | Exporting full password hashes to count |
| `auth_rate_limit_denied_total{route,policy}` | Requests blocked prior to KDF | Rate limiting only existing accounts |
| `auth_login_fail_ratio{client_cohort}` | Spot post-rollout breakages | Assuming all login failures are attacks |

Never log plaintext passwords, wrong guesses, full encoded PHC/bcrypt strings, reset tokens, MFA codes, peppers, or derived keys "for easier debugging." Salts are non-secret but still do not belong in telemetry. Use **event codes, correlation IDs, and policy versions** with proper access controls and retention.

### Alerts Worth Considering

- Sharp p95/p99 KDF latency spikes after raising cost.
- Container OOMs, CPU throttling, saturated KDF queues, or rising timeouts.
- Increased `VerificationError`/`InvalidHashError` after a migration.
- New hashes failing verification on older nodes, or mobile/Unicode failure spikes.
- Nodes still writing **weaker** hash policies during a rolling deploy.
- Redis/rate-limiter outages triggering a degraded mode that increases KDF load.
- Legacy account share dropping slower than planned or spiking unexpectedly.

Metrics provide signals, not automatic root causes. Cross-check releases, legitimate traffic, record profiles, and infrastructure health. Internal error classification **must not translate into exposing individual hash states in HTTP responses**.

## 19. Pre-Deployment Test Matrix

All tests should use **synthetic passwords**. With multiple legacy verifiers, test record formats, verification semantics, and concurrent performance:

| Test case | Expectation |
| --- | --- |
| Create new hash under current policy | Correct scheme/version, fresh salt, params, and profile |
| Hash same password twice | Encoded hashes normally differ due to unique salts |
| Verify correct password | Succeeds using metadata **from the record** |
| Verify wrong password | Fails, no hash upgrade, message reveals no account existence |
| Change Argon2id `m/t/p` policy | Old records still verify; new records use new policy |
| Rehash on successful verify | Fresh salt, conditional update, no downgrade |
| Rehash on failed verify | No replacement hash generated or written |
| bcrypt exactly 72 bytes | Runs per policy and library version |
| bcrypt 73 bytes or multiple emojis | New policy never silently truncates; legacy handled explicitly |
| Unicode NFC/NFD passwords | Consistent encoding per stored profile |
| Argon2id record with huge `m` | Rejected prior to dangerous allocation |
| Negative/massive PBKDF2 iterations | Rejected safely |
| Invalid or over-RAM scrypt `N/r/p` | Rejected before KDF computation |
| Corrupted or wrong-length Base64 salt/tag | Fail closed, no exception leaked to client |
| Pepper/KMS unavailable | Secret check is never skipped |
| 100 concurrent login requests | Admission control prevents overload, OOM, and unbounded queues |
| Non-existent username vs. wrong password | No clear oracle via body/status/headers/timing |
| Two nodes running different policies | Both verify new hashes; older node never rehashes down |
| Code rollback after policy upgrade | Compatibility plan handles newly written formats |
| Concurrent password reset and login rehash | New reset password is not overwritten |
| MFA incomplete after password verify | No full session issued |

### Testing Real Cost and Capacity

A single unit test running `hasher.verify()` once on a laptop is insufficient. Test under **concurrency**, burst traffic, container memory limits, Redis timeouts, autoscaling nodes, mixed legacy/new traffic, and measure p95/p99 impact. Watch RSS/OOM for Argon2id/scrypt, and CPU saturation for bcrypt/PBKDF2. Enforce request thresholds before the KDF; never let clients dictate huge costs before rate limiting runs.

**Do not turn testing into a contest for the biggest numbers.** Asserting only `memory_cost >= 65536` without testing 50 concurrent verifications can ship an OOM-prone system. Asserting only fast logins without assessing breach risk can yield overly weak costs. Testing must cover **both offline attack resistance and legitimate availability**.

## 20. Practical Scenario: Raising Argon2id Cost Overloads Logins

**Hypothetical context:** a service runs four auth replicas, each capped at **2 GiB RAM**. Previously, Argon2id used `m=65536 KiB` (64 MiB), `t=3`, `p=1`. Following a security review, the team increased `memory_cost` to `262144 KiB` (256 MiB) **without updating worker limits**, and deployed to only half the nodes.

The system began experiencing:

- Upgraded nodes spiked in RSS and suffered OOM kills under concurrent logins.
- Old nodes rehashed some records back down to the lower cost, even after new nodes had upgraded them.
- Some legacy bcrypt accounts failed to log in because the newer library rejected >72-byte inputs that the old version had silently truncated.
- When the Redis rate limiter timed out, the app defaulted to bypassing the limiter and ran unbounded Argon2id calls.
- Error logs for some failures captured full `password_hash` strings.

### Diagnosis

**RAM issue:** going from 64 MiB to 256 MiB **quadrupled working memory per operation**. With 8 concurrent verifications, `8 × 256 MiB = 2048 MiB = 2 GiB` alone, before the app, OS, stacks/allocators, and library overhead. A 2 GiB container will easily OOM.

**Policy inconsistency issue:** `check_needs_rehash` compares against the instance's config. If older nodes are permitted to write rehashes without directional strength checks, they downgrade records created by newer nodes.

**Legacy issue:** the bcrypt verifier changed its 72-byte behavior; never fix that by truncating new passwords or changing Unicode profiles across the board.

**DoS issue:** unbounded fail-open behavior on Redis outages turns the auth service into a KDF exhaustion target. A capped degraded mode and alerting are required.

**Operational issue:** password hashes remain sensitive authentication data and must not appear in broadly accessible logs or telemetry.

### Remediation Plan

1. **Stabilize the service** with bounded KDF concurrency, pre-KDF rate limiting, resource guards, and controlled limiter-failure policies.
2. **Re-benchmark `m/t/p`** on production-like hosts; size RAM budgets for concurrent verifications plus full process overhead, not theoretical `memory_cost` alone.
3. **Roll out new verifiers across the entire fleet first**, before enabling new-policy hash issuance; block all paths from rehashing down to lower costs.
4. **Isolate legacy bcrypt**, verify historical input pipelines, and prompt users to set new passwords when needed.
5. **Use conditional updates** so stale logins never overwrite concurrent password resets/changes.
6. **Redact logs**, retaining policy metadata and event IDs rather than raw hashes/secrets; track error rates per release.
7. **Canary and monitor** p95/p99, RAM, CPU, login success rates, and legacy record counts before expanding rollout.

### Discussion Questions

- Raising `m` from 64 MiB to 256 MiB while keeping 8 workers can consume how many GiB of working memory?
- Why does changing only the default cost **not** raise the cost of existing hashes?
- How can two nodes with different policies cause a **reverse rehash (downgrade)**?
- If legacy bcrypt truncated at 72 bytes, can you trust that every byte of a long candidate was verified?
- When a user resets their password while an old login rehashes, what SQL condition is required?
- When the rate limiter fails, why can't the system default to running unbounded KDF operations?

## 21. Common Misconceptions

**"Using Argon2id makes things automatically secure."** False. Salt, parameters, RAM concurrency, metadata, and verifiers all affect security.

**"Higher cost is always better."** False. Legitimate verification cost rises too and can cause OOM/DoS.

**"New config automatically upgrades stored hashes."** False. Each record must verify with old parameters and rehash upon valid password entry or reset.

**"Verification should generate a new salt to be safer."** False. Fresh salts apply only when creating **new hashes**; verifiers use the stored salt.

**"Both salt and pepper are secrets."** False. Salts are usually public; pepper is a server-side secret when used.

**"You can convert bcrypt to Argon2id by hashing the encoded bcrypt hash."** False. That input is not the user's known password.

**"Editing `$2b$12` to `$2b$14` raises cost."** False. The KDF must be recomputed over a verified candidate password.

**"Argon2id `p=4` always uses four times the RAM of `p=1`."** False. `memory_cost` is the algorithm's total budget; real consumption must be benchmarked.

**"Higher scrypt `maxmem` makes hashes harder to crack."** False. `maxmem` is a resource guard; cryptographic work comes from `N/r/p`.

**"PBKDF2 at 600,000 iterations is always stronger than 3-pass Argon2id."** You cannot compare iteration counts across algorithms with fundamentally different cost models.

**"Records come from our DB so cost metadata needs no validation."** False. Records can be corrupted or tampered with; bound parameters before allocation.

**"Enabling rehash on every node automatically upgrades everything to the strongest policy."** False. In mixed rollouts, older nodes can downgrade newer hashes.

**"Rate limiting after KDF protects resources just as well as before KDF."** False. Expensive CPU/RAM work has already executed before blocking occurs.

**"API rate limiters protect against offline cracking of a leaked DB."** False. Attackers never touch your server; strong salted KDFs and strong passwords are required.

**"bcrypt has a 72-character limit."** False. Many implementations have a **72-byte** limit, and UTF-8 character byte lengths vary.

**"Strong password hashing eliminates the need for MFA."** False. KDFs do not stop phishing, session hijacking, or password reuse.

## 22. Implementation Checklist and Self-Check Questions

### Security Configuration Checklist

- [ ] Select the **current scheme** based on threat model, library support, hardware, and compliance needs.
- [ ] Benchmark **p50/p95/p99, CPU/RAM, concurrency, and bursts** in a production-like environment.
- [ ] Understand Argon2id `m/t/p`, bcrypt `cost`, scrypt `N/r/p`, and PBKDF2 PRF/iterations accurately.
- [ ] Generate **unique CSPRNG salts per hash**, freshly created and stored with each record.
- [ ] Store scheme/version/cost/salt/tag/text-profile metadata needed for historical verification.
- [ ] Separate **current policy** from **accepted legacy verifier profiles**.
- [ ] Validate all record parameters **before allocating KDF CPU/RAM**.
- [ ] Validate deployment configs at startup; never silently fall back to weak algorithms/costs.
- [ ] Prevent clients from specifying algorithm/cost in requests.
- [ ] Handle Unicode/UTF-8 and the bcrypt **72-byte** limit with dedicated legacy rules.
- [ ] Manage peppers/KMS as secrets; never write them to PHC/logs and never skip them on KMS errors.
- [ ] Apply rate limiting **before KDF**, with bounded concurrency/queues and RAM/CPU guards.
- [ ] Prevent login from leaking account existence; enforce MFA/passkeys and session policies after password verification.
- [ ] Rehash **only after valid verification**, with a fresh salt, compare-and-swap, and downgrade protection.
- [ ] Ensure rollouts/canaries/rollbacks let the entire fleet verify newly created hashes.
- [ ] Keep metrics, audits, and traces free of plaintext, full encoded hashes, OTPs, reset tokens, and peppers.
- [ ] Test corrupted records, extreme costs, OOMs, Redis/KMS outages, Unicode, legacy formats, and rehash/reset races.
- [ ] Assign policy versioning, change ownership, evaluation criteria, and review procedures.

### Self-Check Questions

1. Why does raising KDF cost protect against offline cracking while increasing KDF exhaustion risk?
2. What unit is Argon2id `memory_cost=65536` measured in, and how many MiB is that?
3. How do Argon2id `time_cost` and `parallelism` differ in role?
4. How does raising bcrypt cost from 12 to 13 typically affect computation work?
5. With scrypt `N=2^15, r=8`, roughly how many MiB of primary working memory are required?
6. Is `maxmem` in `hashlib.scrypt` a primary cryptographic cost parameter providing KDF strength?
7. What metadata must PBKDF2 store so records remain verifiable after changing iteration counts?
8. Why must you never generate a new salt and compare the newly encoded hash against a stored hash?
9. When changing default Argon2id `m/t/p`, how will a record created last month be verified?
10. When a database row contains an extreme Argon2id parameter, at which step should the verifier block it?
11. How can `check_needs_rehash` cause a downgrade during a rolling deployment?
12. When login rehashing runs concurrently with a password reset, how do conditional updates help?
13. Why must the bcrypt 72-byte limit be checked **after UTF-8 encoding**?
14. In a 2 GiB container, why do eight Argon2 verifications using 256 MiB each risk an OOM kill?
15. If pepper/KMS fails, why can't logins skip the pepper?
16. Does API rate limiting stop an attacker from cracking hashes from a stolen DB on their own hardware?
17. Name three metrics to monitor immediately after raising cost and explain why.
18. How should you roll out and roll back a policy so older nodes never generate weaker hashes?
19. How do you test a scrypt/PBKDF2 schema to ensure it does not allocate resources from corrupted cost records?
20. Why doesn't strong password hashing replace MFA/passkeys and session protections?

**Key takeaway:** configuring password hashing is a **lifecycle policy**, not a handful of constants in source code. Choose, measure, and monitor costs for **Argon2id, bcrypt, scrypt, and PBKDF2**; generate **unique CSPRNG salts**, store metadata so verifiers apply exact historical parameters, bound costs/concurrency prior to KDF execution, and **rehash conditionally after verification**. Combine consistent Unicode handling, rate limiting, MFA/passkeys, reset workflows, and secret management to protect both the hash database and the live login service.
