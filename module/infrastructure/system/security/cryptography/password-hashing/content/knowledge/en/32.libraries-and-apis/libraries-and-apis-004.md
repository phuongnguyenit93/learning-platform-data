# Salt Generation APIs

When implementing account registration, many developers know not to store passwords in plaintext. Yet after selecting Argon2id, scrypt, bcrypt, or PBKDF2, a practical question arises: **where is the salt generated, with which API, how is it stored, and should it be regenerated during verification?** A single mistake—such as using a static salt for all accounts, deriving the salt from a timestamp, or calling a fresh salt generator during verification—can weaken security or prevent all users from logging in.

A **salt** is a value fed into password hash derivation so every record has a **unique cryptographic input**, even if multiple accounts choose the same password. In modern systems, salts are typically generated **randomly and uniquely for every password verifier** using a cryptographic pseudo-random number generator (*CSPRNG*). A salt **does not need to be secret**; it can be stored alongside the algorithm, cost, and hash. What must remain secret is the **plaintext password**, and, if used, the **pepper**.

The lesson **"Salt Generation APIs"** belongs to the **Libraries and APIs** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, salting practices, cost tuning, hash upgrades, and login protection. This lesson focuses on **safe salt generation APIs**, when to delegate to the library versus calling a CSPRNG directly, how to pass/store/read salts, and tests verifying that registration–login–password-change flows work properly.

## 1. What does a salt do in password hashing?

Suppose two users pick the same password `MatKhauGiongNhau!`. If the application computes an unsalted hash, the two records are identical:

```text
User A: H = fast_hash(password)
User B: H = fast_hash(password)
=> H_A == H_B
```

If each password storage operation uses a distinct salt, the password KDF receives distinct inputs:

```text
User A: salt_A = CSPRNG(...)
        verifier_A = KDF(password, salt_A, cost)

User B: salt_B = CSPRNG(...)
        verifier_B = KDF(password, salt_B, cost)

Store:  algorithm + cost + salt_X + derived_hash_X
Verify: KDF(candidate, salt_X, stored_cost) then compare with hash_X
```

Salt renders precomputed hash tables (*rainbow tables* and similar precomputation attacks) largely ineffective, prevents observers of two identical verifiers from trivially inferring two accounts share a password, and forces guesses to target each record's specific salt. However, **salt does not turn a weak password into a strong password**. Once an attacker obtains a database copy containing salts and verifiers, they can still test offline guesses per record.

| Protection goal | How far does salt help? | What else is required? |
| --- | --- | --- |
| Two accounts with same password having identical verifiers | Different salts yield different verifiers with overwhelming probability | Generate a fresh salt per record |
| Precomputation/rainbow tables across all accounts | Eliminates most shared precomputation advantage | Sufficiently diverse salts, dedicated KDF |
| Offline guessing against a leaked database | Gives each target a distinct input, but **does not stop** password guessing | Argon2id/scrypt/bcrypt/PBKDF2 with appropriate cost |
| Bots guessing passwords at the login API | **Does not directly** limit requests | Rate limiting, MFA, risk controls |
| Plaintext password leaked via logs/email | **Does not** protect secrets already exposed in plaintext | Never log passwords; incident response and password change |
| Attacker already knows the password from another service | **Does not** make that password secret again | Unique passwords, breached-password blocklists, MFA |

**Salt is a property of a single verifier generation, not a "second password" or an encryption key for data.**

## 2. Three core rules for salt generation

A sound design should follow:

1. **Use a CSPRNG:** draw entropy from the OS or a maintained cryptographic API. Never use `random.random()`, timestamps, counters, emails, or plain `user_id` values as salts.
2. **Fresh salt for every new verifier:** registration, resets, password changes, and algorithm/cost rehashes should all generate a new salt; never reuse one fixed salt over an account's lifetime.
3. **Store the salt for verification:** login must read the **stored** salt rather than generating a new salt and comparing two verifier strings.

When using a high-level password hasher API that generates salts automatically, **do not prepend an extra manual salt to the password**, unless explicitly required by a protocol and library. With lower-level APIs like `hashlib.scrypt` or `hashlib.pbkdf2_hmac`, developers generally **must supply** salt bytes from a CSPRNG.

### When should a new salt be created?

| Operation | Create a new salt? | Why? |
| --- | --- | --- |
| Registering a new password | **Yes** | Initial verifier creation |
| User changes to another password | **Yes** | New verifier with new secret |
| Password reset via recovery | **Yes** | Never inherit the old salt |
| Lazy rehash after valid verify to raise cost | **Yes** | This creates a brand-new verifier |
| Verifying password at login | **No** | Use the salt and params inside the stored verifier |
| Wrong password attempt | **No** | Never update the verifier due to an attempt |
| Attacker reads salts from DB | Do not rotate solely because salt leaked | Salt is public; assess verifier/credential breach by risk |
| Passkey-only account without a password | Not applicable | Do not fabricate a password credential |

**A verifier must never be "upgraded" by editing the salt inside the stored string.** Changing the salt without recomputing the KDF from the valid password breaks verification.

## 3. Salt, pepper, nonces, and encryption keys are distinct

These concepts all involve randomness or secrecy, yet are not interchangeable:

| Component | Must be secret? | Usage rules |
| --- | --- | --- |
| **Salt for password KDF** | **No** | Random/unique per verifier; stored alongside derived hash |
| **Pepper** | **Yes**, if deployed | Application/system-level secret, stored outside DB per approved design; versioned/rotated |
| **Encryption nonce/IV** | Protocol-dependent; typically not secret | Has algorithm-specific uniqueness/randomness rules; **do not substitute salt policy as default** |
| **Internal CSPRNG seed** | Must be protected | Managed by OS/library; never hardcode a seed for salts |
| **Reset token / recovery code** | **Yes** prior to consumption | It is itself a single-use temporary credential, not a salt |
| **Password verifier / derived hash** | Not plaintext, yet **sensitive** | Restrict access because it is subject to offline guessing |

For instance, if a pepper is stored in a secret manager and participates in hashing, you **still need a fresh random salt per record**. Pepper exposure requires an incident/rotation plan distinct from salts appearing in a database dump.

**Do not encrypt salts for "extra security" if the sole goal is hiding the salt.** Encryption adds key management and verification-loss risk, whereas salts are designed to be stored non-secretly alongside verifiers. Naturally, DB records containing salt + hash still require protection because **the hash is an offline guessing target**.

## 4. Choosing salt size and understanding collision probability

In practice, **16 bytes (128 bits)** of random salt is a widespread choice and ample for most systems using modern libraries. Certain APIs or standards specify different minimums, so **follow the recommended profile of the algorithm/library** and never shorten salts merely to save a few bytes.

Example:

```text
16 bytes = 16 × 8 = 128 bits
Possible salts: 2^128

24 bytes = 192 bits
32 bytes = 256 bits
```

When a CSPRNG samples uniformly, the approximate collision probability by the birthday problem is:

\[
P(\text{collision}) \approx 1-e^{-n(n-1)/(2\cdot 2^b)}
\]

where `n` is the number of generated salts and `b` is the number of random bits in each salt. When `n` is much smaller than `2^(b/2)`, this approximates to `n(n-1)/(2·2^b)`.

With **one billion** independent random **128-bit** salts, the collision probability is roughly **1.47 × 10⁻²¹** in an ideal model. This is a probabilistic calculation, **not an absolute guarantee** or a test of CSPRNG quality. An 8-byte (64-bit) salt carries significantly higher collision risk at very large scale.

What matters is **the true entropy of the source and per-record generation**, not the display string length. Base64-encoding 16 bytes into roughly 22 characters **does not increase entropy from 128 bits to 176 bits**. A salt built from a timestamp padded with 40 zeros does not become a 40-byte random salt.

### Must you enforce salt uniqueness in the DB?

Normally, **there is no need to loop checking whether a salt already exists before hashing** when using a 128-bit CSPRNG properly. Checking global uniqueness across all users adds queries/races and can create false confidence when the real problem would be a weak RNG.

If a system has specialized uniqueness constraints, the design must evaluate cost/races and key scope; never replace standard randomness with `salt = max(salt) + 1`. Salts may be public, yet **must not rely solely on predictable identifiers**.

## 5. CSPRNG: choosing the right API instead of rolling randomness

| Environment | Safe salt-byte generation API | Avoid using for salts |
| --- | --- | --- |
| **Python** | `secrets.token_bytes(16)`; or `os.urandom(16)` | `random.random()`, `random.randint()` |
| **Node.js** | `crypto.randomBytes(16)` | `Math.random()` |
| **Java** | `new SecureRandom().nextBytes(byte[])` | `java.util.Random` |
| **Go** | `crypto/rand.Read(buffer)` | `math/rand` as a secret/randomness source |
| **Web browser** | `crypto.getRandomValues(...)` for appropriate apps | `Math.random()` |
| **High-level password hashing library** | `PasswordHasher.hash(...)`, `bcrypt.gensalt(...)` per API | Manually seeding and writing custom hash loops |

**Never manually seed a CSPRNG with current time, PID, email, or a counter.** Standard APIs pull randomness from the OS or appropriate cryptographic providers. If the API fails, **do not fall back to a standard PRNG**; verifier creation must fail safely and retry only via controlled workflows.

### Should browsers generate salts for server passwords?

Browsers have valid CSPRNG APIs, yet **the server should remain responsible for creating and storing password verifiers**. If the client chooses the salt, the server must validate it and must never let the client dictate algorithms or weak costs. Sending a client-hashed password instead of the password over TLS **does not replace server-side password hashing**: the client-side hash can become a replayable *password-equivalent secret*.

For standard registration and login, having the server receive the password over HTTPS/TLS and run a vetted high-level password hasher is simpler and less error-prone.

## 6. Generating salts yourself vs. letting the library generate them

This is the most important API decision:

| Library/API | How is the salt created? | Which salt is used during verify? |
| --- | --- | --- |
| **Python argon2-cffi `PasswordHasher.hash(password)`** | Library auto-generates random salt; `salt_len` sets byte length | `PasswordHasher.verify(stored_phc, candidate)` reads salt/params from PHC |
| **Python bcrypt `bcrypt.hashpw(password_bytes, bcrypt.gensalt())`** | `gensalt()` builds a bcrypt salt string carrying cost and prefix | `bcrypt.checkpw(candidate_bytes, stored_hash)` reads from stored hash |
| **Python `hashlib.scrypt(password_bytes, salt=...)`** | **Caller supplies** CSPRNG salt | Pass **stored salt** along with stored `N,r,p` |
| **Python `hashlib.pbkdf2_hmac(...)`** | **Caller supplies** CSPRNG salt | Pass **stored salt** along with stored PRF/iterations |
| **Node `crypto.scrypt(password, salt, ...)`** | **Caller supplies** salt using `crypto.randomBytes()` | Pass the record's stored salt and params |
| **Go `golang.org/x/crypto/argon2.IDKey`** | Function takes caller-generated salt bytes | Pass stored salt/params and compare output |
| **Java `SecretKeyFactory`/`PBEKeySpec` for PBKDF2** | Application generates salt with `SecureRandom` | Construct `PBEKeySpec` from stored salt/iterations |

**There is no single API pattern across all algorithms.** Prefer high-level wrappers to minimize errors where available; when you must supply a salt yourself, use the proper CSPRNG API and pass the salt via the KDF's dedicated parameter rather than ad-hoc string concatenation.

Do not confuse **salt generation** with **work-factor selection**: a longer salt cannot substitute for Argon2id memory cost or PBKDF2 iterations. Conversely, raising cost does not fix using the same salt for every account.

## 7. Python argon2-cffi: high-level API auto-generates salts

Example using `argon2-cffi` to hash and verify. **Do not call `secrets.token_bytes()` separately** in this flow, since the high-level API already generates the salt and encodes the PHC string.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


# LAB configuration to illustrate the API; production must benchmark and approve policy.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,        # 16-byte CSPRNG salt auto-generated by the library.
    hash_len=32,
)

password = "Passphrase-ViDu-Đủ-Dài!"

verifier_a = hasher.hash(password)
verifier_b = hasher.hash(password)

# Two verifier creations normally have different salts:
assert verifier_a != verifier_b

# Verify using the stored verifier; DO NOT generate a new salt:
assert hasher.verify(verifier_a, password) is True
assert hasher.verify(verifier_b, password) is True

try:
    hasher.verify(verifier_a, "SaiMatKhau")
except VerifyMismatchError:
    pass  # Wrong password: verification failed.
except (InvalidHashError, VerificationError):
    # Corrupt verifier or other verification failure: distinct telemetry, fail closed.
    raise
else:
    raise AssertionError("Expected password mismatch")

# When upgrading cost: create a new verifier only AFTER valid verification.
if hasher.check_needs_rehash(verifier_a):
    # Must update via CAS/version in repository.
    proposed_new_verifier = hasher.hash(password)  # Fresh salt.
```

The returned PHC string typically looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<derived-hash>
```

Bracketed segments `<...>` are placeholders. In production, **do not parse PHC via arbitrary string splitting and manually re-hash** if the library provides `verify()`. When resource limits must be checked prior to verification, use a tested parser with an algorithm/format/cost allowlist while leaving cryptographic verification to the library.

The key point is that `salt_len=16` **does not mean manually passing a fixed salt**. It configures the salt length generated by the library for **every new hash**. If an older system stores records in a different format or algorithm, use a compatible adapter or migration instead of replacing old hashes with fake PHC strings.

## 8. Python bcrypt: `gensalt()` is not directly interchangeable with `secrets.token_bytes()`

bcrypt has its own hash and salt format. The Python `bcrypt` API typically uses `gensalt()` to produce an encoded salt string **carrying cost and prefix metadata** understood by `hashpw()`.

```python
import bcrypt

# ASCII demo password; Unicode requires consistent normalization/encoding.
password_bytes = b"Example-Unique-Long-Password!"

# rounds=12 is illustrative only; benchmark and apply policy.
bcrypt_salt = bcrypt.gensalt(rounds=12)
stored_hash = bcrypt.hashpw(password_bytes, bcrypt_salt)

assert bcrypt.checkpw(password_bytes, stored_hash)
assert not bcrypt.checkpw(b"wrong-password", stored_hash)

# New hash, different salt:
second_hash = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))
assert second_hash != stored_hash
```

**Do not generate `raw_salt = secrets.token_bytes(16)` and pass it directly into `bcrypt.hashpw(password, raw_salt)`**: that API expects a **bcrypt-formatted salt**, not 16 raw bytes. `bcrypt.gensalt()` is the right method at this API level.

Watch out for the **traditional 72-byte input limit**: some older implementations truncate, while newer versions may raise an error; exact behavior must be verified against the package in use. **Unicode character count does not equal UTF-8 byte count.** Never silently truncate passwords, change encoding, or add unversioned prehashing when legacy verification is needed.

With bcrypt, both salt and cost live inside `stored_hash`. During verification, call `checkpw` with the stored hash rather than calling `gensalt()` to compute a fresh hash for string comparison.

## 9. Python `secrets.token_bytes` for scrypt

Python's `hashlib.scrypt` is a KDF requiring an explicit `salt` argument. This is a classic case where **the application must explicitly generate the salt**:

```python
import hashlib
import hmac
import secrets


SALT_BYTES = 16

def scrypt_hash_new(password_bytes: bytes):
    salt = secrets.token_bytes(SALT_BYTES)  # CSPRNG.
    derived_key = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=2**14,         # LAB configuration ONLY, not a production recommendation.
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return salt, derived_key


def scrypt_verify(password_bytes: bytes, stored_salt: bytes, stored_key: bytes):
    candidate_key = hashlib.scrypt(
        password_bytes,
        salt=stored_salt,  # DO NOT call secrets.token_bytes() here!
        n=2**14,           # Must use the params stored for that record.
        r=8,
        p=1,
        dklen=len(stored_key),
        maxmem=64 * 1024 * 1024,
    )
    return hmac.compare_digest(candidate_key, stored_key)


salt, key = scrypt_hash_new(b"example-passphrase-demo")
assert scrypt_verify(b"example-passphrase-demo", salt, key)
assert not scrypt_verify(b"wrong", salt, key)
```

This example demonstrates the API call rather than **defining a production work factor**. In real deployments, store `N,r,p`, derived-key length, algorithm, and input policy alongside the salt and hash, and validate parameters before passing them to the library. scrypt's RAM budget grows primarily with `N` and `r`, so never accept `N,r,p` from untrusted requests or tampered metadata.

In addition, `hashlib.scrypt` depends on the OpenSSL backend and environment capabilities; some configurations may hit memory caps. Avoid catching errors and **falling back to fast SHA-256** or silently lowering cost without policy. Ensure legacy verification and new hashing use their respective parameters.

## 10. Python `hashlib.pbkdf2_hmac`: caller generates salt and stores iterations

PBKDF2-HMAC also requires an application-supplied salt. It is useful under specific compatibility or compliance constraints, though choosing `sha256` and an iteration count alone does not prove full system compliance; compliance also depends on the evaluated library, policy, and environment.

```python
import hashlib
import hmac
import secrets


def new_pbkdf2_verifier(password_bytes: bytes):
    salt = secrets.token_bytes(16)
    iterations = 600_000  # Illustrative config; measure and approve.
    result = hashlib.pbkdf2_hmac(
        "sha256", password_bytes, salt, iterations, dklen=32
    )
    return {
        "algorithm": "pbkdf2-hmac-sha256",
        "iterations": iterations,
        "salt": salt,
        "derived_key": result,
    }


def verify_pbkdf2(password_bytes: bytes, stored: dict) -> bool:
    if stored["algorithm"] != "pbkdf2-hmac-sha256":
        return False
    iterations = stored["iterations"]
    # Illustrative resource-protection budget; adjust for legacy policy.
    if not 100_000 <= iterations <= 2_000_000:
        return False
    if len(stored["salt"]) != 16 or len(stored["derived_key"]) != 32:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        stored["salt"],  # STORED salt.
        iterations,       # STORED iterations.
        dklen=32,
    )
    return hmac.compare_digest(actual, stored["derived_key"])


record = new_pbkdf2_verifier(b"demo-password-only")
assert verify_pbkdf2(b"demo-password-only", record)
assert not verify_pbkdf2(b"not-the-password", record)
```

**Use `hmac.compare_digest` on length-validated derived keys**, avoiding hand-written loops whose timing depends on the first differing byte. Safe comparison does not replace validating salt, algorithm, iterations, or account permissions.

Do not treat the example's `iterations` value as the single correct setting forever; PBKDF2 policies must be updated according to applicable standards, CPU benchmarks, and per-service budgets. Salt and iterations serve different roles: **salt creates diversity across verifiers, while iterations raise the cost per guess**.

## 11. Generating salts in Node.js, Java, and Go

When invoking low-level KDFs directly, common runtimes provide supported CSPRNGs. The examples below focus strictly on **generating a fresh salt in the proper byte type**. Never construct secret seeds manually.

### Node.js: `node:crypto.randomBytes`

```javascript
import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";

const scryptAsync = promisify(scrypt);

// LAB example: 16 CSPRNG bytes for each new verifier.
const salt = randomBytes(16);
const password = "demo-passphrase-only";
const params = {
  N: 1 << 14, // LAB ONLY: not a general production configuration
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024,
};

const derivedKey = await scryptAsync(password, salt, 32, params);

// DB: store algorithm, N/r/p, salt, and hash in a versioned format.
// Bytes MAY be base64-encoded, but must be decoded back before verify.
const storedSaltBase64 = salt.toString("base64");
const storedHashBase64 = derivedKey.toString("base64");

const storedSalt = Buffer.from(storedSaltBase64, "base64");
const storedHash = Buffer.from(storedHashBase64, "base64");
const candidate = await scryptAsync(password, storedSalt, storedHash.length, params);

const matched = (
  candidate.length === storedHash.length &&
  timingSafeEqual(candidate, storedHash)
);
if (!matched) throw new Error("verification failed");
```

In production, validate the **base64 format and decoded lengths** of stored fields, parse/bound `N,r,p` before calling `scryptAsync`, and cover all KDF paths with rate limits and concurrency budgets. Node.js async `crypto.scrypt` avoids blocking the event loop directly, but still consumes worker-pool resources and does not bound cluster-wide capacity. Never use `Math.random()` or timestamps to generate salts.

### Java: `java.security.SecureRandom`

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SaltExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int SALT_BYTES = 16;

    public static byte[] newSalt() {
        byte[] salt = new byte[SALT_BYTES];
        RNG.nextBytes(salt); // OS-backed/provider CSPRNG.
        return salt;
    }

    public static void main(String[] args) {
        byte[] salt = newSalt();
        // Base64 is for STORING the salt, not increasing entropy.
        String encodedSalt = Base64.getEncoder().encodeToString(salt);
        System.out.println("Salt demo: " + encodedSalt);
        // Never print password, derived key, or pepper.
    }
}
```

Java PBKDF2 typically uses `SecretKeyFactory` with `PBEKeySpec`; explicitly pass the generated salt, iteration count, and output key length, and define **how `char[]` converts to bytes/Unicode** based on the provider and historical data. Java's `SecureRandom` is the proper API; never replace it with `java.util.Random` or hardcode a seed.

### Go: `crypto/rand.Read`

```go
package main

import (
    "crypto/rand"
    "encoding/base64"
    "fmt"
)

func newSalt() ([]byte, error) {
    salt := make([]byte, 16)
    if _, err := rand.Read(salt); err != nil {
        return nil, err // Never fall back to math/rand.
    }
    return salt, nil
}

func main() {
    salt, err := newSalt()
    if err != nil {
        panic("secure random unavailable")
    }
    fmt.Println("Salt demo:", base64.StdEncoding.EncodeToString(salt))
}
```

With `golang.org/x/crypto/argon2.IDKey` or `scrypt.Key`, applications normally pass salt bytes and parameters directly into the function. Never concatenate salt with password into a string outside the API contract. Check errors from `rand.Read`; if secure randomness is unavailable, **never generate a verifier using a weak source**.

## 12. Where and in what format should salts be stored?

**Salts do not need to be secret**, so the usual location is **alongside the password verifier record**. The record also needs the algorithm, work-factor parameters, and input preprocessing metadata so a future login can reproduce the exact KDF computation.

Two common storage approaches:

| Approach | Structure | Pros | Notes |
| --- | --- | --- | --- |
| **Self-describing verifier** | E.g., Argon2id PHC, bcrypt modular crypt format | Low risk of losing salt/params; high-level APIs verify directly | Needs format parser/allowlist; never let client pick algorithm |
| **Separate fields** | `algorithm`, `salt`, `params`, `derived_hash`, `input_policy` | Fits self-managed KDF adapters and migrations | Must be versioned, encoding-controlled, read/written consistently |

Illustrative record:

```json
{
  "algorithm": "scrypt",
  "format_version": 1,
  "input_policy": "utf8-nfc-v1",
  "n": 16384,
  "r": 8,
  "p": 1,
  "derived_key_len": 32,
  "salt_b64": "<base64-of-random-16-bytes>",
  "derived_key_b64": "<base64-of-derived-32-bytes>"
}
```

The `<...>` values are **illustrative notation**, not actual Base64 strings. In production, validate Base64 and decoded lengths, and validate algorithm/params and input policy against an allowlist **before running the KDF**.

### Base64/hex does not increase strength

```text
Original salt:   16 random bytes (128 bits of entropy)
Hex form:        32 ASCII characters
Base64 form:     ~24 characters possibly with padding
Decoded salt:    still the exact same 16 bytes
```

Never pass an **un-decoded** Base64 string into `hashlib.scrypt(..., salt=...)` if the verifier was originally derived from raw salt bytes. Doing so changes the KDF input and breaks verification. Conversely, some protocols store salts as text and deliberately feed those text bytes; in that case, **explicitly document the historical format** rather than converting because "Base64 looks cleaner."

**Do not turn a salt into a secret kept in global config.** One shared salt across all users fails to individualize verifiers; salts must be per-record or inside an equivalent self-describing format.

## 13. End-to-end example: issuing and verifying a uniquely salted scrypt verifier

The example below shows a minimal lifecycle: accept a Unicode password, apply NFC policy, generate a random salt, call scrypt, and store metadata; at verification, read **that exact stored salt**, validate structure/params, and compare the derived key with an appropriate comparison function.

This code is an **API exercise**, not a full production authentication layer: it omits rate limiting, MFA, blocklists, repository transactions, and legacy dispatch. Parameters `N=2^14,r=8,p=1` are chosen to run easily in a learning environment, **not as a production cost recommendation**.

```python
from dataclasses import dataclass
import base64
import binascii
import hashlib
import hmac
import secrets
import unicodedata


ALGORITHM = "scrypt"
INPUT_POLICY = "utf8-nfc-v1"
SALT_BYTES = 16
DERIVED_BYTES = 32
LAB_N = 2**14
LAB_R = 8
LAB_P = 1
LAB_MAXMEM = 64 * 1024 * 1024
LAB_PASSWORD_BYTE_LIMIT = 4096


@dataclass(frozen=True, repr=False)
class ScryptCredential:
    algorithm: str
    input_policy: str
    n: int
    r: int
    p: int
    salt_b64: str
    hash_b64: str


def _password_bytes(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("invalid password input")
    # Oversized raw strings must not reach deep into KDF processing.
    raw = value.encode("utf-8", errors="strict")
    if len(raw) > LAB_PASSWORD_BYTE_LIMIT:
        raise ValueError("input too large")
    normalized = unicodedata.normalize("NFC", value)
    data = normalized.encode("utf-8", errors="strict")
    if len(data) > LAB_PASSWORD_BYTE_LIMIT:
        raise ValueError("normalized input too large")
    return data


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def create_scrypt_credential(password: str) -> ScryptCredential:
    prepared = _password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.scrypt(
        prepared,
        salt=salt,
        n=LAB_N,
        r=LAB_R,
        p=LAB_P,
        dklen=DERIVED_BYTES,
        maxmem=LAB_MAXMEM,
    )
    return ScryptCredential(
        algorithm=ALGORITHM,
        input_policy=INPUT_POLICY,
        n=LAB_N,
        r=LAB_R,
        p=LAB_P,
        salt_b64=_b64(salt),
        hash_b64=_b64(derived),
    )


def verify_scrypt_credential(
    password: str, record: ScryptCredential
) -> bool:
    # Accept only intentionally supported policy/format.
    # LAB requires exact creation params; production needs an allowlist
    # per version/legacy with a KDF budget before computing.
    if (
        record.algorithm != ALGORITHM
        or record.input_policy != INPUT_POLICY
        or (record.n, record.r, record.p) != (LAB_N, LAB_R, LAB_P)
    ):
        return False
    if len(record.salt_b64) > 128 or len(record.hash_b64) > 128:
        return False

    try:
        salt = base64.b64decode(record.salt_b64, validate=True)
        expected = base64.b64decode(record.hash_b64, validate=True)
        candidate_bytes = _password_bytes(password)
    except (ValueError, UnicodeError, binascii.Error, TypeError):
        return False

    if len(salt) != SALT_BYTES or len(expected) != DERIVED_BYTES:
        return False

    try:
        actual = hashlib.scrypt(
            candidate_bytes,
            salt=salt,  # Salt read from DB, DO NOT generate a new one!
            n=record.n,
            r=record.r,
            p=record.p,
            dklen=len(expected),
            maxmem=LAB_MAXMEM,
        )
    except (ValueError, MemoryError):
        # Classify library/infra errors in internal telemetry.
        return False

    return hmac.compare_digest(actual, expected)


first = create_scrypt_credential("LongPassword-\u00e9-ForLab")
second = create_scrypt_credential("LongPassword-\u00e9-ForLab")
assert first.salt_b64 != second.salt_b64
assert first.hash_b64 != second.hash_b64
assert verify_scrypt_credential("LongPassword-e\u0301-ForLab", first)
assert not verify_scrypt_credential("wrong-password", first)
```

### Points that must not be overlooked

1. `create_scrypt_credential()` must only be called when **authorized to create or change a password**; its output does not grant a session.
2. `secrets.token_bytes(16)` runs only when **creating a new verifier**. `verify_scrypt_credential()` must use the stored `salt_b64` after decoding and validating it.
3. `hashlib.scrypt` operates on **bytes**, making Unicode normalization an **application contract**. Never silently alter a legacy verifier's `input_policy` without properly rehashing.
4. LAB settings are not a production minimum. Production requires parameters updated per security guidance and benchmarks, replacing fixed values with a **managed allowlist**.
5. `hmac.compare_digest` reduces content-dependent comparison timing risks; it does not make the entire endpoint "constant-time" since DB, KDF, and request lifecycles still differ.
6. The demo returns `False` for both wrong passwords and structural/library errors. Production should use an **internal result type** to distinguish these cases, even when unauthenticated public responses remain uniform.
7. Never log `repr(record)`, plaintext passwords, or full derived hashes; production also requires DB access controls and backup protection.

## 14. Why must verification reuse the stored salt and work factor?

The verification principle is:

\[
\operatorname{KDF}(\text{candidate},\ \text{stored salt},\ \text{stored params})
\stackrel{?}{=}\text{stored derived hash}
\]

**Never do this:**

```python
# WRONG: generating a new salt on every verify produces a different output.
candidate_salt = secrets.token_bytes(16)
candidate_key = hashlib.pbkdf2_hmac(
    "sha256",
    password_bytes,
    candidate_salt,
    600_000,
    dklen=32,
)
matches = hmac.compare_digest(candidate_key, stored_derived_key)
```

Even with the right password, a fresh random salt makes the derived key differ from the stored DB record virtually every time. Similarly, calling `PasswordHasher.hash(candidate)` to generate a new PHC string and comparing it to the stored PHC string is meaningless because **the salt and metadata differ**.

```mermaid
flowchart TD
    A[Register or change password] --> B[Generate NEW salt via CSPRNG]
    B --> C[Password KDF with salt + current cost]
    C --> D[(Store algorithm + salt + cost + hash)]
    E[Login: receive candidate] --> F[Read STORED verifier]
    D --> F
    F --> G[Validate format and cost budget]
    G --> H[Apply exact input policy and use old salt]
    H --> I[Verify via KDF using stored params]
    I --> J{Password matches?}
    J -->|No| K[Reject, do not modify verifier]
    J -->|Yes| L[Check account state, MFA, authorize per policy]
```

The KDF alone does not decide **login authorization**; a password match is only one part of authentication. Furthermore, reading salt alongside the hash from the database **does not mean trusting arbitrary bytes**: validate the parser, algorithm, cost, and resource bounds prior to invoking the KDF.

## 15. Salt creation across registration, password change, and reset

The salt creation API lives throughout the **credential lifecycle**, not just on the registration screen:

| Flow | When salt is created | Mandatory surrounding conditions |
| --- | --- | --- |
| **Register** | When hashing a policy-compliant candidate password | UNIQUE account identifier, rate limit, no plaintext storage |
| **Change password** | When creating the verifier for the new password | Reauthentication/MFA, verify old password if policy requires, CAS/transaction |
| **Reset password** | When user sets a new password after recovery | Token/grant bound to account/purpose/TTL, single-use |
| **Forced password change** | When generating verifier for the **new password**; never rehash exposed password and clear flag | Proof independent of exposed password, restricted state, session handling |
| **Login lazy rehash** | After **successful verify**, when upgrading algorithm/cost | Uses verified password, CAS against overwrites, not logged as user-initiated change |
| **Temporary password** | When generating a temporary password via CSPRNG and hashing for storage | Expiry, restricted grant, revoke temp credential upon completion |

```mermaid
flowchart TD
    A[Change password / Reset / Rehash] --> B{Valid authorization proof present?}
    B -->|No| X[Do not replace verifier]
    B -->|Yes| C[Check password policy and input format]
    C --> D[Select algorithm/cost per current policy]
    D --> E[Generate NEW salt or let hasher generate it]
    E --> F[Hash password and build new verifier]
    F --> G[CAS transaction: credential/version/grant]
    G --> H{Commit succeeded?}
    H -->|No| I[Do not overwrite; check latest state]
    H -->|Yes| J[Auth epoch, sessions, audit, and notification]
```

**Never hoist salt generation outside the flow**—such as generating once at service startup and reusing a global value for all hashes. Salt must be drawn fresh from a CSPRNG for **each new hash creation**, not once per instance, server, or account.

## 16. Hash upgrades and migration: new salt, yet legacy metadata still matters

A system may store legacy verifiers created with bcrypt, scrypt, PBKDF2, or low-cost Argon2id. **Never update an old verifier by editing its salt, cost, or algorithm name** and pretending the user has been upgraded.

Migration workflow:

1. Read the old verifier, algorithm, salt/cost, and input policy; validate format and resource bounds.
2. Verify the **candidate password** using the exact scheme that produced the old verifier.
3. Only when verification succeeds, create a new verifier using the current algorithm/cost, a **fresh salt**, and the intended input policy.
4. Use **CAS on `credential_version`** (and related state) to update the verifier without overwriting an in-flight change or reset.
5. If CAS fails, discard the stale rehash; never drop the `WHERE` condition to "force the write."
6. Do not update `password_changed_at` or clear a forced-change flag merely for **rehashing the same password**.

SQL example:

```sql
-- Run in a short transaction after password verification succeeds.
UPDATE password_credentials
SET verifier = :fresh_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND verifier = :old_verifier
RETURNING credential_version;
```

**Every new hash generates a fresh salt**, yet if the user concurrently changes their real password, CAS must protect the new credential from a login rehash flow that read stale data. A good salt **does not solve database race conditions**.

### Do not treat salt disclosure as a reason to force password changes

Salts are public by design, so **an attacker knowing salts alone** does not require forcing all users to change passwords. If **the DB verifier table** is compromised, respond based on algorithm/cost, asset sensitivity, and evidence. If **plaintext passwords** were exposed, rehashing with a new salt does not make those passwords secret again; require **different passwords** along with appropriate auth and session revocation measures.

## 17. Salt and Unicode: password bytes must remain consistent

Many password hashing APIs ultimately operate on **bytes**. Two visually identical Unicode strings can encode to different UTF-8 byte sequences:

```text
Composed:   "é"     = U+00E9        -> UTF-8 C3 A9
Decomposed: "e\u0301" = U+0065 U+0301 -> UTF-8 65 CC 81
```

If an application's policy chooses NFC, the pipeline must be consistent:

```text
Unicode password
   -> validate input + Unicode NFC
   -> encode UTF-8
   -> KDF(password_bytes, random_salt, params) on creation
   -> KDF(candidate_bytes, stored_salt, stored_params) on verification
```

**Do not silently apply `strip()`, `lower()`, `casefold()`, or accent stripping to passwords.** Those transformations differ from NFC and can merge passwords that users consider distinct.

If legacy verifiers used **raw UTF-8** while new verifiers use **NFC**, store `input_policy` per record. During legacy verification, apply the policy that created that record, then rehash once the valid password is available. Simply "changing `input_policy` from RAW to NFC" breaks verification for some accented passwords.

Salts are handled as **random bytes**; never run Unicode normalization on a salt, and never use an email, username, or lowercased string as a "salt" in place of a CSPRNG.

## 18. Defending against resource exhaustion and tampered verifier data

Password KDFs intentionally consume CPU and RAM. Even with properly generated salts, a system can suffer denial of service if requests trigger thousands of Argon2id/scrypt runs or read unbounded `m,t,p,N,r` parameters from abnormal records.

Controls must combine:

| Layer | Responsibility |
| --- | --- |
| **Pre-KDF admission control** | Rate limit by trusted IP/prefix, attempted identifier, account, tenant/global |
| **Input size limit** | Reject passwords or verifiers of unbounded size |
| **Verifier parser and allowlist** | Validate algorithm/version/format, salt length, derived-key length |
| **Cost limits** | Reject out-of-bounds `m,t,p,N,r,iterations` before computation |
| **Bounded KDF worker pool** | Keep concurrent KDF executions within CPU/RAM budgets |
| **Bounded queue** | Avoid unbounded request accumulation; never persist plaintext passwords |
| **MFA and recovery policy** | A valid password alone does not grant a full session, especially for exposed passwords |
| **Minimal telemetry** | Measure p95/p99, peak RAM, fail/rehash rates; never log verifiers/passwords |

For example, Argon2id with `memory_cost=65536 KiB` (~64 MiB) and 100 concurrent hashes can require roughly **6.25 GiB of working memory** in one phase, excluding overhead. This is an illustrative calculation, not a benchmark; actual RAM depends on concurrency, implementation, and scheduling.

**Never deal with bots by removing salts or switching from Argon2id to single-round SHA-256.** Salts and work factors defend against offline guessing; online abuse requires rate limits, concurrency control, backpressure, and MFA.

### Never accept a "client-chosen" salt to weaken entropy

During normal login, the salt comes from the **server-stored verifier**. If an API lets the client specify an arbitrary salt and asks the server to verify with it, an adversary can trigger incompatible paths, waste resources, or try forcing disallowed parameters. Clients may send the **candidate password**, never the account's `algorithm`, `salt`, `iterations`, or `m,t,p`.

During registration, the server generates the salt and verifier; even when an API uses client-side password hashing for specialized purposes, it requires a carefully designed protocol and never treats a client-supplied digest as an automatic replacement for server-side password hashing.

## 19. Logging and incident handling for salt generation APIs

Because salts **do not need to be secret**, engineers sometimes log full PHC strings to "inspect the salt." This is a mistake to avoid: **salt + hash + cost is a complete verifier sufficient for offline guessing** if logs are copied.

| Data | Should it be logged widely? | Reason |
| --- | --- | --- |
| Plaintext password | **Never** | Direct secret |
| Reset token / recovery code | **No** | Can be used for account takeover |
| Pepper / HMAC key | **No** | System-level secret |
| Full PHC or bcrypt hash | **No** | Creates another guessable verifier store |
| Standalone salt | Usually **unnecessary** | Not secret, yet lacks sufficient logging value to justify data-linking risk |
| `RNG_UNAVAILABLE` error code | **Yes**, sanitized | Monitors salt generation failures |
| Algorithm family, policy version, KDF duration | Permissible under data minimization | Benchmarking, rollouts, and migration tracking |
| `credential_version` and correlation ID | Depending on access and retention | Investigates races without storing passwords |

### If the CSPRNG or library fails

There is no fallback strategy like "if salt generation fails, use 16 zero bytes." When the CSPRNG or cryptographic API fails:

1. **Abort verifier creation**; never write temporary plaintext passwords.
2. Return an appropriate system error; **never** issue a session or skip hashing.
3. Log the error code and correlation ID, never secrets or inputs.
4. Alert infrastructure teams and fix the root cause; retry via valid workflows.

Similarly, if a stored verifier has an invalid salt format or length, never replace the salt with a new random one to retry verification; that destroys correctness. Classify corrupt data separately from wrong passwords, **fail closed**, and route to authenticated recovery if evidence-based repair is impossible.

## 20. Test suite for salt generation APIs

Checking once that `salt1 != salt2` is **not sufficient** to prove a cryptographic RNG is healthy, yet it is a sensible lifecycle API test. Combine deterministic format/behavior tests, DB integration tests, and load tests.

### Unit tests for CSPRNG and verifiers

```python
import secrets


def test_salt_length_and_distinct_instances():
    a = secrets.token_bytes(16)
    b = secrets.token_bytes(16)
    assert isinstance(a, bytes)
    assert len(a) == len(b) == 16
    # Collision probability is tiny; not a proof of RNG quality.
    assert a != b


def test_scrypt_uses_stored_salt():
    rec = create_scrypt_credential("Correct-Passphrase-\u00e9")
    assert verify_scrypt_credential("Correct-Passphrase-e\u0301", rec)
    assert not verify_scrypt_credential("Wrong-Passphrase", rec)


def test_scrypt_two_hashes_have_different_salts():
    first = create_scrypt_credential("same-password-demo")
    second = create_scrypt_credential("same-password-demo")
    assert first.salt_b64 != second.salt_b64
    assert first.hash_b64 != second.hash_b64


def test_bad_record_is_not_authenticated():
    rec = create_scrypt_credential("correct-demo")
    corrupt = ScryptCredential(
        algorithm=rec.algorithm,
        input_policy=rec.input_policy,
        n=rec.n,
        r=rec.r,
        p=rec.p,
        salt_b64="not valid base64 ?",
        hash_b64=rec.hash_b64,
    )
    assert not verify_scrypt_credential("correct-demo", corrupt)
```

**Tests use synthetic data**; never put real user passwords or production verifiers in CI logs. A "distinct salts" test carries a minuscule theoretical collision chance; evaluating real RNG quality requires relying on vetted CSPRNG APIs and OS/library operational checks, **not judging entropy from a few sample outputs**.

### Lifecycle test matrix

```text
01. Register user A -> CSPRNG salt A, verifier A, no plaintext stored.
02. Register user B with same password -> CSPRNG salt B, distinct verifier B.
03. Verify user A with right password -> uses stored salt A, MATCH.
04. Verify user A with wrong password -> MISMATCH, salt unchanged.
05. Reset password with valid grant -> fresh salt, fresh verifier.
06. Reset without purpose-bound grant -> no verifier created/updated.
07. Change password with proper auth -> hash before DB, CAS update.
08. Login rehash to new cost -> fresh salt, password_changed_at unchanged.
09. Login rehash meets concurrent password change -> CAS fails, no overwrite.
10. Salt CSPRNG unavailable -> no fallback to timestamp or regular PRNG.
11. Malformed PHC -> fail closed, do not invent salt to repair.
12. Huge PHC cost -> rejected before KDF, prevents OOM.
13. Out-of-bounds scrypt N/r/p -> fail closed.
14. Missing/invalid PBKDF2 iterations -> fail closed or controlled legacy adapter.
15. bcrypt hash uses properly formatted gensalt -> checkpw verifies stored hash.
16. Raw salt bytes Base64-encoded/decoded -> bytes preserved identically.
17. Identical composed/decomposed NFC password -> verifies per input_policy.
18. Legacy raw record verified -> rehashes to new policy when valid.
19. Nonexistent identifier -> no obvious account enumeration via response/timing.
20. Pre-KDF rate limit -> blocks spam triggering thousands of hashes.
21. KDF workers exceed concurrency -> throttle/bounded queue, no OOM.
22. Client submits arbitrary algorithm/salt -> cannot alter stored verifier.
23. Full verifier, salt+derived hash, password in logs -> never appears.
24. Pepper secret manager failure -> prevents bypassing pepper policy.
25. Multi-node cost update -> other nodes still read new verifiers.
26. Old tokens/sessions after password reset -> revoked per policy.
```

## 21. Application scenarios and diagnostics

### Scenario A — Two accounts share the same hash and same salt

A database table shows thousands of accounts sharing `salt=000000...`. Accounts with identical passwords produce identical hashes.

**Analysis:** Most likely a static/global salt or a broken randomness replacement. Fix the generator and verifier creation path. For existing records, **never edit salts directly in the DB**; verify valid passwords and rehash with fresh salts, or run authenticated resets. Assess data exposure and password reset needs based on risk.

### Scenario B — Login failures after switching to fresh salt generation

A development team thinks "salts must always be random" and calls `secrets.token_bytes(16)` during both registration and scrypt verification.

**Analysis:** Only **new hash creation** generates a salt. Verification reads the stored salt. Separate `create_verifier` and `verify_verifier` APIs to make misuse difficult; add unit and existing-record integration tests.

### Scenario C — Passing raw salt bytes to bcrypt `hashpw`

A developer passes 16 raw random bytes into `bcrypt.hashpw`, and the API throws a format error.

**Analysis:** `bcrypt.hashpw` expects a bcrypt-formatted salt; use `bcrypt.gensalt()`. Its salt field encodes cost and variant metadata, unlike raw `byte[16]` inputs in scrypt.

### Scenario D — Migrating bcrypt to Argon2id by editing the prefix

A script rewrites `$2b$...` strings to `$argon2id$...` without having the original passwords.

**Analysis:** You cannot switch KDFs by relabeling strings. Verify bcrypt properly using the old salt/format, then compute a fresh Argon2id hash with a fresh salt and CAS; if no valid password is available, use a reset workflow.

### Scenario E — 64-character salt with very little entropy

A salt is constructed from a 13-digit timestamp followed by 51 `0` characters. The author assumes 64 characters is "very strong."

**Analysis:** Static padding adds zero entropy. Replace it with a proper CSPRNG and an evaluated byte length, such as 16 random bytes when fitting the profile.

### Scenario F — Panic and rotating all hashes after salt exposure

A report states all DB salts were viewed, while it is unconfirmed whether password verifiers were exposed.

**Analysis:** Salts are not secret. Verify what data was actually exposed, access controls, and hash status rather than treating "salt exposure" as password exposure. If the DB verifiers were copied, execute an appropriate incident response plan.

### Scenario G — Node.js stalls under heavy scrypt requests

Node uses async `crypto.scrypt` with proper random salts, yet a credential-stuffing spike saturates the worker pool.

**Analysis:** Proper salts do not prevent DoS. Rate-limit before the KDF, bound concurrent jobs, set CPU/RAM budgets, queues, timeouts, and run load tests; never downgrade the KDF to SHA-256.

### Scenario H — Java/Go using regular PRNGs

A team uses `java.util.Random` or `math/rand` because those also produce "random numbers."

**Analysis:** Statistical PRNGs are not designed as cryptographic secret/salt generators. Switch to `SecureRandom`/`crypto/rand` and never hardcode seeds.

### Scenario I — Changing Unicode normalization breaks old logins

Legacy verifiers used raw UTF-8. The new system applies NFC before verifying without storing metadata or rehashing.

**Analysis:** Salts may still match, yet **password bytes** changed. Store per-record input policies, verify with legacy rules, and migrate safely once valid passwords are supplied rather than blindly trying every normalization.

### Scenario J — Attacker alters cost in a verifier

An Argon2id record contains an enormous `m` value. Login calls the library directly, attempting abnormal RAM allocation.

**Analysis:** Validate algorithm/format/cost/salt-and-hash lengths **before KDF**. Fail closed, investigate DB write permissions, and provide an appropriate recovery path; never generate a new salt and ignore the error.

### Scenario K — Plaintext password exposed, only salt rotated

A password appears in a public breach. An engineer generates a fresh salt and rehashes the same password, assuming it is "safe again."

**Analysis:** Attackers still know the same secret and can guess it directly. Require a **new distinct password**, strong proof of change, blocklist checks, and session revocation evaluation; a fresh salt only individualizes the new verifier.

## 22. Pre-deployment checklist

| Question | Passing criterion |
| --- | --- |
| Is an approved password KDF used? | Never use single-round fast SHA-256 |
| Do high-level APIs generate salts automatically? | No unnecessary manual salt concatenation with `PasswordHasher.hash` |
| Do low-level APIs receive standard salt bytes? | `hashlib.scrypt`/`pbkdf2_hmac` use `secrets.token_bytes` |
| Does bcrypt use `gensalt()` in the proper format? | `hashpw()` and `checkpw()` operate with stored hashes |
| Are salts generated from a CSPRNG? | No timestamps, IDs, `random`, or `Math.random` |
| Does every new verifier get a fresh salt? | Register/change/reset/rehash never share a global salt |
| Does salt length follow standard/profile? | E.g., 16 random bytes; never equate char length with entropy |
| Are salt/params/algorithm stored sufficiently for verify? | Clear PHC or versioned schema format |
| Does login reuse the stored salt and cost? | Never generate a new salt during verify |
| Is Unicode/UTF-8 input policy consistent? | No out-of-policy trimming/casefolding; legacy migration supported |
| Are parser, base64, format, and resource limits checked? | KDF never receives abnormal `m,N,iterations` |
| Are rate limits and KDF concurrency bounded? | Mitigates online brute force and KDF DoS |
| Are pepper and salt separated? | Pepper outside DB if used; salt still unique per hash |
| Are plaintext and full verifiers kept out of logs? | Appropriate DB ACLs, secret hygiene, and backups |
| Are password mismatches distinguished from verifier errors? | Fail closed with distinct error monitoring |
| Does rehashing require prior valid verification? | Never directly edit metadata on old hashes |
| Does rehashing use CAS/credential version? | Never overwrites newer password changes |
| Are reset/recovery rights verified before replacing verifiers? | Grant bound to account/purpose/TTL, single-use |
| Are two accounts with the same password tested? | Distinct salted hashes, both verify accurately |
| Are CSPRNG and dependency failures tested? | No weak-PRNG/fast-hash fallback; safe error handling |
| Are multi-language/multi-node setups covered? | Compatible formats, costs, and byte policies |

## 23. Key takeaways

- **Salt is a public, per-verifier input**, not a pepper or encryption key. It defeats shared precomputation and reduces cross-record correlation, **without stopping offline guessing or online bots by itself**.
- **Right API, right responsibility:** `argon2-cffi.PasswordHasher.hash()` and `bcrypt.gensalt()` generate formatted salts automatically; `hashlib.scrypt`, `hashlib.pbkdf2_hmac`, and many low-level APIs require the application to **supply CSPRNG salts itself**.
- **Use cryptographic randomness APIs:** Python `secrets.token_bytes`, Node `crypto.randomBytes`, Java `SecureRandom`, Go `crypto/rand`. Never use timestamps, regular PRNGs, or global salts.
- **Generate salts when creating new verifiers and store them with algorithm/cost/hash.** Verification always reuses the stored salt; generating a fresh salt during verify is a bug.
- **Length does not equal entropy.** 16 random bytes provide 128 bits of entropy; Base64/hex encoding does not add entropy.
- **Never abandon password KDFs:** keep using Argon2id/scrypt/bcrypt/PBKDF2 with evaluated salts and work factors; plaintext, single-pass SHA-256, and homegrown prehashing are never acceptable solutions.
- **Always validate format/cost before the KDF and cap load**, protect login with rate limiting and MFA, and never let clients pick algorithms/salts to alter server verifiers.
- **Upgrade hashes after valid verification using CAS**, generating a fresh salt without clearing forced-change flags or overwriting newly changed passwords; exposed plaintext passwords must be **replaced with new passwords**, not merely re-salted.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salts, peppers, Argon2id/scrypt/bcrypt/PBKDF2, work factors, verifier storage, and rehashing.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): verifier requirements, salts, password KDFs, and authentication flow protection.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 structure, salts, and memory-hard parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): salts, `N,r,p`, and key derivation requirements.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salts, and iteration counts.
- [Python — secrets](https://docs.python.org/3/library/secrets.html): CSPRNG, `token_bytes()`, and token/secret generation APIs.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): `scrypt()` and `pbkdf2_hmac()`, salt parameters.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): automatic salt generation, PHC hashes, and Argon2id verification.
- [pyca/bcrypt — Python bcrypt](https://github.com/pyca/bcrypt): `gensalt()`, `hashpw()`, and `checkpw()`.
- [Node.js — Crypto](https://nodejs.org/api/crypto.html): `randomBytes()`, `scrypt()`, `timingSafeEqual()`.
- [Java — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographic random source for salt bytes.
- [Go — crypto/rand](https://pkg.go.dev/crypto/rand): secure random byte source for Go cryptographic APIs.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): NFC and normalization for Unicode password inputs when required by policy.
