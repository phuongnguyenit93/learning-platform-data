# Hash Creation APIs: Selecting Libraries and Generating Password Hashes Properly

When building registration, password change, or password reset features, developers need to call a **password hashing API** to turn a user's password into a record suitable for future verification. What matters most is not writing a function named `hashPassword()`, but **choosing the right kind of API, configuring the algorithm and computational cost, generating a fresh random salt, storing sufficient metadata, and avoiding password exposure during processing**.

Do not use a fast hash function like `SHA256(password)` simply because the language provides a built-in API. Password KDFs such as **Argon2id, bcrypt, scrypt, and PBKDF2-HMAC** are designed or configured so that every password attempt consumes resources, slowing down **offline guessing** if the password hash database is compromised. **A unique random salt for each hash creation** prevents precomputed results from being reused across records.

This lesson belongs to the **Libraries and APIs** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers securely storing and verifying passwords, distinguishing one-way password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, practicing salt usage, tuning work factors, upgrading hashes, and protecting login flows. The focus of this lesson is the **hash creation API** and the engineering contracts an application must uphold around that API.

**Practical principle:** prefer a **proven high-level password hashing library** with `hash`/`verify` APIs, safe automatic salt generation, and metadata-bearing hash strings. Use low-level KDFs only when required by environmental constraints and when the team clearly understands its responsibility for managing salts, parameters, formats, and safe comparisons.

## 1. Password "hash creation" differs from general data hashing

A general-purpose cryptographic hash function like SHA-256 is useful for many other problems, but it is **far too fast** to directly protect human-chosen passwords. If an adversary copies `SHA256(password)`, they can test common passwords at high speed on their own hardware.

A password KDF requires a different contract:

~~~text
register / change / reset:
    candidatePassword
         |
         v
    Normalize/encode per defined policy
         |
         v
    passwordHasher.hash(passwordBytes, currentPolicy)
         |
         +--> generate fresh CSPRNG salt
         +--> run password KDF with work factor
         +--> encode algorithm, version, cost, salt, digest
         |
         v
    storedEncodedPasswordHash

login:
    passwordHasher.verify(storedEncodedPasswordHash, candidatePassword)
         |
         +--> read OLD salt and cost from record
         +--> compute and compare per library
         |
         v
    true / false
~~~

**The hash creation API is not the verification API.** Each time a new hash is created, the library must generate a fresh salt. During verification, the server **must use the salt from the stored hash**. Calling `hash(candidatePassword)` again with a new salt and comparing the two hash strings will normally reject the correct password.

| Need | Appropriate API | What not to do |
|---|---|---|
| Create initial credential | `passwordHasher.hash(newPassword)` | `sha256(newPassword)` |
| Verify login | `passwordHasher.verify(storedHash, candidate)` | `hash(candidate) == storedHash` with a freshly generated salt |
| Change password | Verify old, hash **new** password with fresh salt | Arbitrarily extracting and reusing the old salt |
| Reset password | Verify reset authorization, create new hash with fresh salt | Storing the reset token as a permanent password |
| Upgrade hash parameters | Verify successfully, then rehash from valid plaintext | Hashing the old hash string as if it were plaintext |
| Compare low-level KDF output | Timing-safe comparison primitive | Hand-written byte comparison loop stopping at the first mismatch |

## 2. Three API tiers commonly confused

### 2.1. Fast hashing APIs

Examples: `crypto.createHash('sha256')`, `hashlib.sha256(...)`, `MessageDigest.getInstance("SHA-256")`.

These APIs **do not generate salts or password-appropriate work factors**. They have legitimate uses in integrity checks or other protocols, but **must not be used directly to store user passwords**.

### 2.2. Low-level password KDF APIs

Examples: `hashlib.scrypt`, `hashlib.pbkdf2_hmac`, `crypto.scrypt`, `crypto.pbkdf2`.

These APIs execute the KDF algorithm, but **typically require the caller to supply** the salt, cost parameters, and storage convention. Developers must also design a record format, parse safely, enforce cost bounds, and compare digests with an appropriate primitive.

### 2.3. High-level password hasher APIs

Examples: `argon2.PasswordHasher` in Python `argon2-cffi`, `argon2.hash` in Node.js `argon2`, or `bcrypt.hash`/`bcrypt.compare` from a compatible library.

These APIs typically encapsulate key responsibilities:

- Generating a random salt from a suitable source.
- Executing the algorithm with configured parameters.
- Outputting a self-describing hash or standardized format.
- Verifying a stored hash using the salt and cost embedded in the record.
- Potentially supporting checks for whether an old hash needs rehashing under the current policy.

**Not every API named `hash` is a password hashing API.** Always inspect the library's contract, algorithm type, salt generation, and storage requirements rather than deciding by function name.

## 3. Input and output contracts of a hash creation API

A `PasswordCredentialService` layer might expose a conceptual interface:

~~~text
hashNewPassword(
    newPassword,
    approvedPolicy
) -> EncodedPasswordHash

verifyPassword(
    candidatePassword,
    storedEncodedHash,
    storedEncodingPolicy
) -> true / false

needsRehash(
    storedEncodedHash,
    approvedPolicy
) -> true / false
~~~

**Inputs** include:

- The password just set by the user, within a protected handling scope.
- A versioned encoding/Unicode policy applied consistently.
- The **server-approved** algorithm and work-factor policy.
- A fresh CSPRNG salt, usually **generated automatically by the high-level library**.
- If pepper is used, the integration method and pepper version defined by a separate policy.

**Outputs** should not be just a raw hex digest lacking metadata. They must tell the system how to verify the record in the future:

~~~text
algorithm      = "argon2id"
algorithm_ver  = "... per KDF format ..."
parameters     = { memoryCost, timeCost, parallelism }
salt           = random bytes, encoded for storage
digest         = derived password hash bytes
encodingPolicy = "utf8_policy_v1"
~~~

Not every algorithm uses the exact fields `memoryCost`, `timeCost`, or `parallelism`. Those field names illustrate the idea of storing **the metadata required for that specific algorithm**; for PBKDF2 that would be PRF/iterations/derived-key length, while bcrypt primarily encodes cost and salt in its own format.

**The output must not contain the plaintext password.** Salt and work factors do not need to be kept secret; pepper, if used, **must not** be placed in the database record or returned to the client.

## 4. Prefer self-describing hash strings

Self-describing formats prevent the system from forgetting which parameters created a hash. For Argon2id, an illustrative PHC-style string looks like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

This is a **schematic format**, not a valid password hash to pass into verification. It shows the algorithm name, version, memory cost, time cost, parallelism, salt, and digest together in one record.

With bcrypt, the encoded string typically conveys the version, cost, salt, and digest:

~~~text
$2b$12$<salt-and-hash-encoded>
~~~

Some libraries also provide dedicated formats for scrypt or PBKDF2. Without a high-level format, store a record with an explicit schema version:

~~~json
{
  "schemaVersion": 1,
  "algorithm": "scrypt",
  "n": 16384,
  "r": 8,
  "p": 1,
  "dkLen": 32,
  "salt": "<base64url-random-salt>",
  "digest": "<base64url-derived-key>",
  "passwordEncodingPolicy": "utf8_raw_v1"
}
~~~

The numbers in the example merely illustrate the schema, **not a fixed recommended cost choice**. When storing records, use a consistent format with typed constraints, parameter bounds policies, and schema migrations; avoid comma-concatenated parameters parsed loosely.

### Why must you never store only the digest?

If the database only contains:

~~~text
password_hash = "4fbb..."
~~~

later you will not know whether the digest was generated by SHA-256, PBKDF2-HMAC with some iteration count, or another algorithm; the salt may be lost; and raising costs becomes complicated. **Storing full metadata from the start is a prerequisite for safe verification and upgrades.**

## 5. Salt: who generates it, when, and where is it stored?

A **salt** is a random value combined into each password hash computation. In common deployments, a **16-byte (128-bit)** salt generated from a **CSPRNG** is a widespread choice; follow the specific requirements of the algorithm/library and application policy.

| Practice | Right/wrong | Explanation |
|---|---|---|
| Let `argon2.hash(password)` or `PasswordHasher.hash(password)` generate the salt | **Right** | The high-level API manages salt and record encoding |
| With low-level PBKDF2/scrypt, call a CSPRNG for **each new hash** | **Right** | The caller is responsible for supplying the salt |
| Store the salt alongside the password hash | **Right** | Salt is public; the verifier needs it at verification time |
| Generate a salt during **verify**, then rehash to compare strings | **Wrong** | A new salt yields a different output even for the right password |
| Use email, account ID, or timestamp as the salt | **Wrong** | Predictable and lacks per-hash uniqueness/randomness |
| Share a single salt across the entire database | **Wrong** | Allows precomputation reuse across many records |
| Reuse the old salt on password change or rehash | **Not recommended** | Each newly created credential record needs a fresh random salt |
| Hide the salt like a password or pepper | **Unnecessary** | Confuses the role of a salt with a secret key |

With independent 128-bit CSPRNG sampling, collision probability between randomly generated salts is negligible; there is no need to scan the entire database for duplicate salts on every registration.

**Salt does not increase a password's inherent randomness.** A very common password can still be guessed; salt isolates computations across records, while the work factor governs the cost of each guess.

## 6. Comparing Argon2id, bcrypt, scrypt, and PBKDF2-HMAC APIs

| Algorithm | Common hash creation API | Who generates the salt? | Important metadata | Key considerations |
|---|---|---|---|---|
| **Argon2id** | `PasswordHasher.hash` / `argon2.hash` | High-level library usually auto-generates | `m`, `t`, `p`, version, salt, digest | Memory-hard; bound RAM and concurrency |
| **bcrypt** | `bcrypt.hash(password, cost)` | High-level library usually auto-generates | Prefix/version, cost, salt, digest | Many implementations process only 72 input **bytes** |
| **scrypt** | `hashlib.scrypt`, `crypto.scrypt` | Caller usually provides salt for low-level API | `N/n`, `r`, `p`, salt, `dkLen` | Memory-hard; watch memory limits and CPU cost |
| **PBKDF2-HMAC** | `hashlib.pbkdf2_hmac`, `crypto.pbkdf2` | Caller usually provides salt | PRF, iterations, salt, `dkLen` | Primarily CPU-bound; iterations must be calibrated |

**Argon2id** is generally the preferred choice in new password hashing designs when libraries and infrastructure meet requirements; **bcrypt, scrypt, and PBKDF2-HMAC** each have valid roles in different systems, compatibility constraints, and compliance environments. Selection also depends on security policy, platform requirements, operational capabilities, and real hardware.

You cannot directly compare `bcrypt cost = 12` with `Argon2id t = 3` and call them equivalent. Those work factors have different meanings, consume different resources, and must be **benchmarked and reviewed by security owners**.

## 7. Python example: high-level API with argon2-cffi

The Python package `argon2-cffi` provides `PasswordHasher`, which outputs self-describing Argon2id strings. The example below focuses on the hash creation, verification, and rehash-detection APIs. Parameters are **illustrative for learning only**, not a blanket production configuration for every environment.

~~~python
from argon2 import PasswordHasher, Type, exceptions

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # Units in KiB: ~64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def create_password_hash(new_password: str) -> str:
    # Each call to hash() generates a NEW random salt.
    return hasher.hash(new_password)


def verify_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        # In a real service: report data/infra errors to ops,
        # return a generic error to the client, never expose encoded hash.
        return False


def should_upgrade_hash(encoded_hash: str) -> bool:
    return hasher.check_needs_rehash(encoded_hash)


def example():
    password = "correct horse battery staple -- DEMO"
    stored_hash = create_password_hash(password)

    assert verify_password(stored_hash, password)
    assert not verify_password(stored_hash, "not-the-password")

    # Even the same plaintext usually produces different hashes due to new salt.
    another_hash = create_password_hash(password)
    assert another_hash != stored_hash
    assert verify_password(another_hash, password)
~~~

Because the salt is random, `another_hash != stored_hash` is the practical expectation with a sufficiently large salt, **not a theorem that salt collision probability is zero**. In stable unit tests, assert record format, expected salt length, and valid verification; do not rely on a fixed hash string when every call generates a new salt.

### Notes when using PasswordHasher

- **Never store plaintext** in databases, logs, queues, or test snapshots.
- Validate input types, byte sizes, Unicode, and request limits **before** the resource-intensive KDF.
- Hashing is heavy work: cap concurrent operations, including during registration and reset.
- Read old hashes using allowed algorithms/formats; do not trust unbounded costs or algorithms from unverified data.
- `check_needs_rehash` **only reports parameter differences** and does not update the database; verify success first and perform a conditional update.
- When changing policy post-deployment, benchmark and verify that older records still verify.

**Example scope:** this is not yet a complete registration/password-change endpoint. A real design also requires TLS, authorization checks, rate limiting, atomic storage updates, MFA, and error-handling policies.

## 8. Node.js example: high-level API with argon2

In Node.js, the `argon2` package provides a Promise-based API for creating and verifying hashes. An application should wrap this inside a service rather than calling it directly from every controller.

~~~javascript
import argon2 from 'argon2';

const CURRENT_HASH_OPTIONS = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, illustrative: ~64 MiB
  timeCost: 3,
  parallelism: 1,
  hashLength: 32,
});

export async function createPasswordHash(password) {
  // Library generates a fresh salt; DO NOT pass a fixed salt.
  // Controller must validate input and enforce load limits beforehand.
  return argon2.hash(password, CURRENT_HASH_OPTIONS);
}

export async function verifyPassword(storedHash, candidatePassword) {
  // Metadata of storedHash must pass validation/allowlist,
  // especially when supporting multiple algorithms and legacy parameters.
  try {
    return await argon2.verify(storedHash, candidatePassword);
  } catch (error) {
    // Separate infra/format errors for internal monitoring.
    // Never return storedHash or password to client/logs.
    return false;
  }
}

export async function demo() {
  const examplePassword = 'demo-only--long-and-unique';
  const storedHash = await createPasswordHash(examplePassword);
  const valid = await verifyPassword(storedHash, examplePassword);
  if (!valid) throw new Error('Unexpected verification failure');
}
~~~

**The code only illustrates the library contract.** Do not treat `memoryCost=65536, timeCost=3` as right for every system. Measure CPU, RAM, latency, and load tolerance on your specific infrastructure; ensure the actual deployed library version supports the exact options and input types used.

In a Node.js application, CPU/RAM-intensive hash generation must not run unbounded when many Promises are created concurrently. A **bounded KDF semaphore/work queue** prevents resource exhaustion; excess requests must be rejected or handled within explicit limits, without persisting plaintext passwords in durable queues.

## 9. bcrypt example: a simple API with a byte limit

With the `bcrypt` library in Node.js, a typical flow is:

~~~javascript
import bcrypt from 'bcrypt';

// Cost value here is illustrative only and must be benchmarked.
const approvedBcryptCost = 12;

async function createBcryptPasswordHash(newPassword) {
  const bytes = Buffer.byteLength(newPassword, 'utf8');
  if (bytes > 72) {
    throw new Error('Password exceeds this bcrypt policy');
  }

  // bcrypt.hash generates a new salt and encodes cost into the string.
  return bcrypt.hash(newPassword, approvedBcryptCost);
}

async function verifyBcryptPassword(encodedHash, candidate) {
  // Verify using the stored hash's salt/cost.
  return bcrypt.compare(candidate, encodedHash);
}
~~~

The **72-byte** limit applies to many traditional bcrypt implementations—**not 72 Unicode characters**. A single emoji can occupy four bytes in UTF-8; checking JavaScript's `newPassword.length` does not count bytes accurately. Some libraries or wrappers handle this differently, so check the documentation and behavior of **the exact version running**.

If a system already holds bcrypt records from years ago created with byte truncation, adding a 72-byte check directly on **verify** could lock out users entering valid old passwords longer than 72 bytes. Design legacy compatibility, testing, and an appropriate password change/reset plan; do not blindly apply new hash-creation policies to every old record.

**Do not automatically prehash passwords with SHA-256 before passing to bcrypt** without an audited, versioned protocol. An ad-hoc prehash wrapper can alter bytes, create compatibility risks, or cause binary-input bugs. When long passphrases must be supported, consider a more suitable KDF rather than chaining hash functions manually.

## 10. Low-level scrypt: taking responsibility for salt and metadata

In Python, `hashlib.scrypt` is a low-level KDF API. It **does not generate a salt automatically and does not return a self-describing PHC string**. The caller must define both policy and storage schema:

~~~python
import base64
import hashlib
import secrets


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def hash_with_scrypt(new_password: str) -> dict:
    password_bytes = new_password.encode("utf-8")
    salt = secrets.token_bytes(16)  # FRESH SALT from CSPRNG.

    # Parameters only illustrate the API; benchmark before production use.
    n, r, p, dklen = 2 ** 14, 8, 1, 32

    derived = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=dklen,
    )
    return {
        "algorithm": "scrypt",
        "schemaVersion": 1,
        "n": n, "r": r, "p": p, "dkLen": dklen,
        "salt": b64u(salt),
        "digest": b64u(derived),
        "encodingPolicy": "utf8_raw_v1",
    }
~~~

This is **half of the protocol**: to verify, the application must read the record, validate schema/algorithm/cost/byte lengths, decode the salt/digest, compute `hashlib.scrypt` with the **stored parameters**, and use a timing-safe digest comparison such as `hmac.compare_digest`.

Common mistakes with low-level KDFs:

- Hardcoding `salt` to the same string in source code.
- Failing to store `n/r/p/dkLen`, breaking verification after upgrades.
- Allowing a tampered record to declare a huge `n`, causing the server to allocate unbounded RAM.
- Omitting input length limits, allowing unauthenticated requests to consume excessive CPU/RAM.
- Misusing base64, truncating bytes in storage, or swapping salt and digest.
- Comparing digests with a hand-written early-exit comparison instead of a safe primitive.
- Failing to version Unicode normalization or byte encoding.

**Both scrypt and Argon2id provide memory hardness**, but their parameters and costs on specific infrastructure cannot be assumed equivalent solely because they configure the same amount of RAM.

## 11. Low-level PBKDF2-HMAC: explicitly store PRF and iterations

`hashlib.pbkdf2_hmac` or an equivalent API requires a CSPRNG salt and an iteration count. Example:

~~~python
import base64
import hashlib
import secrets


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def hash_with_pbkdf2(new_password: str) -> dict:
    salt = secrets.token_bytes(16)

    # Iteration count illustrates parameter passing, not a fixed
    # recommendation; compliance/benchmarks may require another value.
    iterations = 300_000
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        new_password.encode("utf-8"),
        salt,
        iterations,
        dklen=32,
    )
    return {
        "algorithm": "pbkdf2-hmac",
        "schemaVersion": 1,
        "prf": "sha256",
        "iterations": iterations,
        "dkLen": 32,
        "salt": b64u(salt),
        "digest": b64u(digest),
        "encodingPolicy": "utf8_raw_v1",
    }
~~~

**PBKDF2-HMAC-SHA-256 is different from raw SHA-256.** PBKDF2 applies HMAC across many iterations to increase the cost per attempt; seeing `sha256` in the PRF parameter does **not** mean the stored record is `SHA256(password)`.

Metadata that must accompany the record: **PRF, iterations, salt, output length**, encoding policy, and schema version. Verification must use the **stored** parameters, whereas creating a new hash under current policy uses the new iteration count. Never overwrite `iterations` in an old record without having the password to recompute the digest.

### Why should you not design your own "repeated SHA256"?

A homegrown loop such as:

~~~text
digest = SHA256(password + salt)
repeat N times:
    digest = SHA256(digest)
~~~

is not equivalent to standardized, vetted PBKDF2-HMAC. It can suffer from input concatenation bugs, lack of domain separation, encoding errors, or structures easier for attackers to optimize than intended. **Use the standard PBKDF2-HMAC API; do not build a custom KDF.**

## 12. Safely comparing outputs from low-level KDFs

In high-level APIs, the library's `verify` should be the primary comparison mechanism. When using low-level KDFs directly, the application must compare the **derived digests** after validating parameters.

~~~python
import hashlib
import hmac


def verify_pbkdf2_record(candidate: str, record: dict) -> bool:
    # validate_record() must check:
    # - algorithm/schema/PRF are allowed,
    # - iterations and dkLen are within bounds,
    # - salt/digest decode cleanly and have valid lengths,
    # - encoding policy is in the supported list.
    validated = validate_record(record)  # Illustrative function, not implemented.

    derived = hashlib.pbkdf2_hmac(
        validated.prf,
        candidate.encode("utf-8"),
        validated.salt_bytes,
        validated.iterations,
        dklen=validated.dk_len,
    )
    return hmac.compare_digest(derived, validated.digest_bytes)
~~~

This snippet is **Python-like pseudocode**: `validate_record` is intentionally unimplemented because a production function must explicitly define the schema, PRF allowlist, cost bounds, and error handling. Never omit `validate_record` and pass untrusted parameters directly into execution.

**Timing-safe comparison does not make the entire login endpoint constant-time.** Differences between existing and nonexistent accounts, old vs. new hash costs, database queries, logic branches, and rate limits can still leak information; analyze the system end-to-end.

## 13. Unicode, length, and input bytes

Password KDFs ultimately operate on bytes. If a system accepts Unicode passwords, visually identical strings can be represented by different code points and encode to different bytes—for example, precomposed `é` versus `e` + combining accent.

Policy should specify:

1. **Whether input passwords undergo Unicode normalization**, and if so, whether NFC/NFKC or another approved rule is used.
2. **Byte encoding**, such as UTF-8 or a versioned legacy encoding.
3. Whether rules **prohibit automatic transformations** such as trimming, lowercasing, stripping accents, or removing zero-width characters.
4. Which input limits are checked **before and after** normalization.
5. When verifying legacy hashes, whether the **exact legacy encoding/normalization policy** is applied.

**Do not apply email-handling rules to passwords.** Emails/usernames may need trimming or identifier canonicalization; passwords are secrets where altering characters can completely change authentication semantics.

| Control | Incorrect example | Proper handling |
|---|---|---|
| Whitespace | Arbitrary `password.trim()` | Preserve per policy, or explicitly reject if disallowed by policy |
| Casing | `password.toLowerCase()` | Do not casefold unless a specific evaluated policy requires it |
| NFC/NFKC | Register uses NFC, login uses NFKC | Single backend-versioned policy for both create and verify |
| bcrypt length | Checking JS `string.length <= 72` | Check **UTF-8 bytes** and library behavior |
| Abnormally large strings | Passing straight into Argon2id unbounded | Request/byte limits and resource admission before KDF |
| Legacy encoding | Verifying all records with new encoding | Store `encodingPolicyId`, support exact version |

Changing Unicode policy can be a **change to password semantics**. Never silently change the policy across all legacy hashes, as this can lock users out or accept previously distinct strings.

## 14. Choose work factors by benchmarking, not guesswork

Argon2id, bcrypt, scrypt, and PBKDF2-HMAC all have parameters that make computation more expensive. However, the hash creation API runs on **real servers** with CPU limits, RAM limits, timeouts, request concurrency, and bot traffic exposure.

A selection process:

1. **Identify hardware** and infrastructure constraints: CPU, memory quotas, instance count, language, runtime, and library.
2. **Select policy candidates** from the security/compliance guidance applicable to your organization.
3. **Benchmark `hash` and `verify`** with representative inputs; measure p50/p95/p99 latency, CPU, and memory/RSS.
4. **Run concurrent load** across login/registration/change/reset, not only isolated single-hash calls.
5. **Bound concurrent KDF tasks** and use bounded queues to prevent resource exhaustion.
6. **Evaluate incident resilience** when mass reset emails go out or bots spike failed logins.
7. **Record the policy version and review schedule**; new parameters apply only to new hashes or post-verification rehashes.

### Argon2id RAM budget example

Suppose **purely for illustration**:

- One Argon2id call is configured with `memoryCost = 65_536 KiB` (approximately 64 MiB).
- An instance allows up to **6** concurrent KDF operations.
- Memory for the HTTP parser, heap, caches, workers, and OS is excluded.

Configured KDF working memory when all six slots are active is approximately:

\[
M_{\text{KDF}} \approx 6 \times 64\,\mathrm{MiB} = 384\,\mathrm{MiB}.
\]

**384 MiB is not total process RSS.** KDF memory may reside in native/external allocations outside a managed heap, and overhead plus memory-bandwidth contention can increase latency. Measure actual metrics rather than calculating solely from configuration.

A login endpoint receiving wrong passwords can still execute a KDF **before reaching MFA**. MFA, CAPTCHA, or rate limits do not replace **admission control and KDF concurrency limits**.

### What to avoid during overload?

- Do not automatically fall back to fast SHA-256 to "save CPU."
- Do not dynamically reduce the cost of hashes created during traffic spikes.
- Do not enqueue plaintext passwords into a durable queue to hash hours later.
- Do not raise `m/t/p` or `N/r/p` so high that the system cannot serve legitimate users.
- Do not allow an arbitrarily tampered record to drive near-unbounded KDF memory allocation during verification.

## 15. Configure hashing via server policy, not client input

A design flaw is allowing a request to send:

~~~json
{
  "password": "<user-input>",
  "algorithm": "sha256",
  "cost": 1,
  "salt": "fixed"
}
~~~

and having the server obey those fields. An adversary could force creation of very weak or unsalted hashes.

**Correct approach:** the client supplies only the password to set over an authenticated channel or valid reset authorization. The server decides:

~~~text
currentPasswordHashPolicy:
    algorithm: Argon2id
    memory/time/parallelism: configured and approved
    salt: randomly generated by password library
    encodingPolicy: configured and versioned
    pepperPolicy: separate if enabled
~~~

When verifying legacy hashes, the server reads parameters from **schema-trusted records** and validates them against an allowlist and bounds. Do not trust a record tampered to declare an unexpected algorithm, excessive cost, wrong salt length, or abnormal string size.

**Never "fall back to a weak algorithm" when the KDF fails.** If Argon2id or the KMS/pepper provider is unavailable, failures must be handled safely with operational observability rather than writing SHA-256 to complete registration quickly.

## 16. Pepper when using a hash creation API

**Pepper** is a server-side secret, distinct from a public salt. It can provide defense-in-depth when **only the hash database is exposed** and the pepper is stored/controlled separately via a secret manager, KMS, or HSM under an appropriate design.

| Attribute | Salt | Pepper |
|---|---|---|
| Goal | Provide independence across hashes | Add a secret not stored alongside hash records |
| Must be secret? | **No** | **Yes** |
| Who generates it? | CSPRNG per hash | Server key/secret management policy |
| Stored beside hash? | Typically **yes** | **No** |
| Replaces work factor? | No | No |
| Needs rotation plan? | Generated fresh per hash; not kept secret | Yes; can affect verification and migration |

**Do not concatenate `password + pepper` and pass it to an arbitrary API without evaluation.** Pepper integration must match the algorithm, input limits, encoding, and verification protocol; for instance, a pre-hash or post-hash construction must be designed so it **does not accidentally store an unprotected KDF output where an adversary could guess passwords without the pepper**.

A high-level Argon2id API does not natively support **every** pepper pattern. When a system requires pepper, use an audited, versioned integration that clearly defines:

- Where the pepper lives and whether raw key material is returned to application heap memory.
- Which `pepperKeyVersion` each record uses and how legacy records are verified.
- Whether the system fails closed if the pepper/KMS is unavailable.
- When rotation is needed, whether a path exists to rehash from verified plaintext or perform a secure reset.
- What additional protection remains if both the database and a memory dump are compromised.

Never include pepper in URLs, logs, database records, or API responses.

## 17. Integrating the hash API into registration, change, and reset flows

~~~mermaid
sequenceDiagram
    actor U as User
    participant API as Credential API
    participant Policy as Password Policy
    participant KDF as Password Hashing Library
    participant DB as Credential Store
    participant Sess as Session/Token Manager

    U->>API: Register, change, or reset with new password over TLS
    API->>API: Check authorization and request limits
    API->>Policy: Check length, Unicode, breached-password list
    Policy-->>API: Accept or reject
    API->>KDF: hash(newPassword, approvedServerPolicy)
    Note over KDF: Generate fresh CSPRNG salt, run costed KDF
    KDF-->>API: Encoded hash containing metadata
    API->>DB: Write hash + encoding policy + credential version
    DB-->>API: Commit succeeded or conflict
    alt Commit succeeded
        API->>Sess: Handle sessions and security epoch per policy
        API-->>U: Confirm completion
    else Conflict or error
        API-->>U: Do not report success; handle retry safely
    end
~~~

### Registration

1. Validate input/format, rate limits, account eligibility, and password policy.
2. Hash the password **once when actually creating the credential**, with a fresh salt and current cost.
3. Store the encoded hash and version metadata; never store plaintext.
4. Avoid holding long database transactions while the KDF runs; handle account/identifier races with unique constraints or conditional updates.
5. If email verification is required, design `PENDING` states/quotas so bots cannot force unbounded KDF work.

### Password change

1. Verify session and **recent reauthentication/MFA** based on risk.
2. Verify the current password using the **stored hash and parameters**.
3. Validate the new password, disallowing reuse of old secrets when required by policy.
4. Hash the new password with a **different CSPRNG-generated salt** and current cost.
5. Use `credential_version`/CAS to avoid overwriting concurrent change/reset/rehash requests.
6. Handle sessions, refresh tokens, and change notifications per policy.

### Password reset

1. Verify reset authority via a **high-entropy random token with TTL and single-use semantics** or an approved recovery mechanism.
2. Never issue a full session merely for opening a reset link or holding a reset code.
3. Enforce password policy on the new password and hash with a fresh salt.
4. **Re-check the token before commit**, as the token may expire while the KDF runs.
5. Consume the token and update the credential in an atomic transaction; roll back on failure.
6. Revoke/restrict sessions and preserve MFA/recovery requirements per policy; never silently disable the second factor.

**Knowing the current password is not required to reset via valid recovery authorization**, which makes the reset flow and support privileges a sensitive attack surface. A strong hashing API cannot save a predictable or expired reset token that is still accepted.

## 18. Rehashing and algorithm upgrades

Stored password hashes may span multiple generations:

~~~text
user A -> low-cost bcrypt from an older app version
user B -> PBKDF2-HMAC with legacy iterations
user C -> current Argon2id m/t/p
~~~

Typical upgrade path:

~~~text
function verifyAndMaybeRehash(account, candidatePassword):
    stored = loadCredentialWithVersion(account)
    requireAllowedStoredHashFormatAndCost(stored)

    if not passwordVerifier.verify(stored, candidatePassword):
        return INVALID

    # Required MFA/account policy steps must complete
    # before using the verification result to grant access.
    if not shouldMigrate(stored, currentPolicy):
        return VERIFIED

    newHash = passwordHasher.hash(
        preparePasswordWithApprovedPolicy(candidatePassword)
    )  # Fresh CSPRNG salt, current cost.

    updateCredentialIfVersionMatches(
        account,
        expectedVersion = stored.credentialVersion,
        encodedHash = newHash,
        encodingPolicyId = currentEncodingPolicyId
    )
    return VERIFIED
~~~

The snippet above is **pseudocode** and does not capture all constraints when **changing Unicode/encoding policy**. If byte rules change, rehashing may alter the set of accepted strings; a separate migration plan is required. When upgrading only cost, you can **keep the legacy encoding policy** to avoid unintentionally changing the secret.

### Why use compare-and-swap (CAS)?

Suppose a login request verifies the old password and prepares to rehash. Meanwhile, the user changes their password on another device. If the rehash unconditionally overwrites after the password change, the old password could be **inadvertently restored**.

Conditional update example:

~~~sql
UPDATE account_credentials
SET password_hash = :replacement_hash,
    encoding_policy_id = :encoding_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version;
~~~

If affected rows equals 0, abort the rehash because the record changed; do not treat this as a reason to force an overwrite or assume the account is corrupt. **Only rehash from newly verified plaintext**, never rehash the old digest directly as if it were a password.

## 19. Combining with MFA and session management

**Password KDF** protects hashes if the database is compromised; **MFA** controls online login authorization; **session management** governs issued access. These three layers do not replace one another.

A login flow:

~~~text
Input password
    -> rate limit
    -> passwordHasher.verify(storedHash, candidate)
    -> if matched: create very narrowly scoped pre-MFA state
    -> verify MFA challenge if required by policy
    -> check account/risk/force-reset state
    -> issue full-privilege session only after all conditions pass
~~~

Do not issue a full access token immediately after the password step while merely showing an OTP screen on the client. If the MFA service fails, do not automatically bypass MFA to reduce downtime; fail closed or use a controlled recovery path.

When changing/resetting credentials due to an incident, **updating the password hash does not automatically revoke existing sessions/refresh tokens**. The system needs session invalidation, security epochs, or equivalent mechanisms enforced by token-accepting services.

## 20. Do not leak secrets when calling hash creation APIs

A strong password KDF can still be paired with an insecure application deployment if passwords are written to other systems before hashing:

| Potential leak location | Common mistake | Required control |
|---|---|---|
| HTTP logs/tracing | Logging full request bodies containing passwords | Redact/exclude password fields, raw tokens, OTPs |
| Crash reports | Attaching request objects or heap dumps | Restrict captured data and access to diagnostic artifacts |
| Queues/background jobs | Enqueueing plaintext passwords for deferred hashing | Never place plaintext in durable queues; bound KDF pool |
| Monitoring | Using passwords, digests, or secrets as labels | Use only non-sensitive metrics with bounded cardinality |
| Exception handlers | Printing inputs or credential objects | Return generic external errors, log safe error codes |
| Client-side analytics | Recording password form field contents | Block sensitive field capture, harden client |
| Source code/config | Hardcoding pepper or global salt | Secret manager/approved key policy, CSPRNG salt |
| Memory artifacts | Heap/core dumps containing passwords/peppers/tokens | Minimal debug privileges, encryption, and retention limits |

**Password hashing is one-way, not general encryption.** Never store passwords as ciphertext to decrypt at login; that creates exposure if the decryption key is stolen. If other secrets such as TOTP seeds or API keys must be read back later, key management design differs; do not use password hashes as a substitute for all encryption needs.

### Is clearing temporary buffers enough?

If the application uses mutable buffers, zeroing a buffer after the KDF reduces the lifetime of **that copy**. However, JavaScript/Python strings, HTTP parsers, and native libraries may retain other copies. Never promise that calling `fill(0)` or GC erases all plaintext from RAM. Protecting heap dumps, restricting debug access, and minimizing copying remain essential.

## 21. Common anti-patterns when using hash creation APIs

| Anti-pattern | Consequence | Proper design |
|---|---|---|
| Using `SHA256(password)` directly | Very fast offline guessing | Password KDF with salt and cost |
| Chaining repeated SHA-256 loops manually | Flawed KDF protocol, hard to evaluate | Standard Argon2id/bcrypt/scrypt/PBKDF2 |
| Using email, timestamp, or fixed salt | Loses unique/random salting | Fresh CSPRNG salt for every hash |
| Creating a new hash at verification | Different salt rejects legitimate users | Use `verify(storedHash, candidate)` |
| Storing only digest without metadata | Cannot verify/migrate cleanly when policy changes | Self-describing hash string or versioned schema |
| Letting the client choose cost/algorithm | Allows weak hashes or DoS | Server policy and allowlist |
| Using identical cost everywhere without benchmarking | Overload or under-protection on specific hardware | Measure in practice and review periodically |
| Accepting arbitrarily large costs from records | Can cause OOM/DoS during verify | Validate cost/format before KDF |
| Treating bcrypt as "72 characters" | Silent truncation due to byte-level limit | Check UTF-8 bytes and legacy behavior |
| Auto-trimming/lowercasing passwords | Alters secrets unintentionally | Versioned encoding/Unicode policy |
| Homegrown bcrypt prehashing | Risk of encoding/binary bugs and contract drift | Audited solution or another KDF |
| Rehashing old digest as plaintext | Does not match user's actual password | Rehash from verified plaintext or reset |
| Unconditional rehash overwrite | Race condition resurrects old password | CAS/`credential_version` |
| Dropping pepper when KMS errors | Silently lowers protection | Fail closed, rotation policy |
| Hashing plaintext in unbounded queues | Secret exposure and resource exhaustion | Admission control, bounded queue, no plaintext persistence |
| Keeping all refresh tokens after ATO reset | Adversary retains active sessions | Risk-based revocation/epoch |
| Only testing `hash != password` | Fails to verify KDF, salt, or verify logic | Test metadata, algorithm, verify, random salt |
| Editing cost directly inside stored hash strings | Digest no longer matches actual computation | Generate replacement hash from verified plaintext |

## 22. Practical scenarios

### Scenario A — "SHA-256 API is already built in, so use it for passwords"

A team uses `crypto.createHash('sha256')` and stores the hex digest because the system already enforces MFA.

**Assessment:** Direct SHA-256 does not make each offline guess sufficiently expensive. MFA reduces online account takeover risk, but does not protect a leaked hash dump when the adversary runs computations offline. A password KDF with proper salt and work factor is required.

### Scenario B — Hashing the same password produces different outputs

A developer calls `argon2.hash("demo-pass")` twice, sees two different strings, and assumes the library is unreliable.

**Assessment:** This is expected behavior due to distinct random salts. Use `verify` to check each string; never compare two newly generated hashes against each other to determine password validity.

### Scenario C — bcrypt and emoji

The frontend enforces a 72 `string.length` limit and assumes passwords cannot exceed bcrypt's limit, but users enter emoji.

**Assessment:** `string.length` in JavaScript counts UTF-16 code units, not UTF-8 bytes. Check byte counts according to the encoding policy and library behavior, avoid silent truncation, and maintain a plan for legacy hashes.

### Scenario D — Using `hashlib.scrypt` without storing N/r/p

The application stored only the digest and salt. After increasing `N` in code, older accounts cannot log in.

**Assessment:** Verification must use the **stored** `N/r/p/dkLen` for each record. Create new records with the new cost, retain legacy verification capability, and rehash safely after verification.

### Scenario E — Accepting cost from client requests

The registration request accepts `{"cost": 1}` or `{"memory": 999999999}`, and the server passes the values straight to the library.

**Assessment:** Clients can force weak hashes or memory exhaustion. Cost must be determined by server policy; only accept parameters from legacy records after allowlist/bounds validation.

### Scenario F — Password changed, then stale rehash overwrites it

Request A changes the password while Request B just finished verifying the old password and prepares to upgrade its cost. B writes the final hash.

**Assessment:** Without CAS in B, the old password hash can come back. Use `credential_version` or a record-matching condition, and abort the rehash on conflict.

### Scenario G — Reset token expires while KDF runs

The backend confirms the reset link is valid, runs Argon2id, and by commit time the token's TTL has expired.

**Assessment:** Checking early is not enough; **re-check inside the final transaction**. If expired, do not update the credential and do not consume the token as a successful reset.

### Scenario H — Pepper stored in secret manager loses connectivity

When KMS errors out, the service falls back to hashing without pepper so users can still register.

**Assessment:** This is a **silent security downgrade**, creating inconsistent records and complicating verification. Fail closed or use an approved contingency workflow with incident observability and a rotation plan.

### Scenario I — Mass registrations trigger OOM

The application allows hundreds of Argon2id operations concurrently matching incoming requests, with no RAM cap.

**Assessment:** Hashing is strong, yet the service is vulnerable to DoS. Enforce rate limits, admission control, a KDF semaphore, and bounded queues; never lower the cost to handle unbounded request counts.

### Scenario J — Changing NFC/NFKC alongside upgrading Argon2id

A team raises the work factor and changes Unicode normalization in the same deployment. Some existing users can no longer log in.

**Assessment:** These are two distinct changes: **KDF policy** and **password-to-bytes policy**. Version the encoding, verify against the legacy record's rule, and migrate safely; never assume all normalizations are equivalent and safe to swap silently.

## 23. Acceptance test suite for hash creation APIs

| Test case | Expected behavior |
|---|---|
| Hash new password with Argon2id | Valid encoded hash with current salt, cost, and metadata |
| Hash same password twice | Two independently generated salts; two records normally differ |
| Verify correct password against stored hash | Returns valid match using stored salt/cost |
| Verify wrong password | Returns mismatch; does not create or alter credential |
| Corrupt hash string | Handled safely as error, grants no access, no unhandled crash |
| Record using unapproved algorithm | Does not run arbitrary fallback or accept unknown hash |
| Record declaring cost above limit | Rejected / fails closed before large RAM/CPU allocation |
| Register multiple accounts with same password | Distinct salts and distinct hashes with practical probability |
| Hash accented UTF-8 input | Encoding/normalization consistent with policy |
| Password with leading/trailing whitespace | Not trimmed outside policy |
| Overly long input | Bounded before KDF; plaintext never stored in queues |
| bcrypt at 72 bytes | Clear boundary behavior; no silent truncation on new hashes |
| bcrypt longer than 72 bytes in legacy | Defined compatibility or recovery handling; no accidental lockouts |
| scrypt/PBKDF2 record missing salt or params | Schema validator prevents blind verification |
| PBKDF2-HMAC iteration change | Legacy records still verify with legacy iterations |
| Argon2id m/t/p upgrade | New records use new policy; legacy records verify and can rehash |
| Password KDF creates new hash on reset | Fresh salt and current policy; reset token is single-use |
| Reset token expires during KDF run | Re-checked at commit; credential is not updated |
| DB write error for new hash | Never reports success; never logs plaintext |
| Two concurrent password change requests | CAS/version prevents overwrites |
| Rehash concurrent with password change | Does not restore old password |
| Pepper/KMS failure (if used) | Fails closed; never creates weak fallback hash |
| KDF pool overloaded | Concurrency/queue capped; never lowers work factor |
| Client sends arbitrary algorithm/cost/salt | Ignored or rejected; server enforces policy |
| Password valid on login but MFA incomplete | Full session not issued yet |
| Credential change/reset with existing sessions | Revocation/epoch enforced per policy |
| Logs, traces, exceptions, and analytics | No plaintext passwords, tokens, peppers, or unnecessary hashes |
| Using a new library version | Compatibility tested against old records and formats |
| KDF library scope/syntax checks | Package pinned and dependencies controlled per process |
| Concurrent benchmarks | Measured p95/p99, CPU/RAM, and realistic reg/login/reset load |

**Do not use a fixed hash string to test "hash creation" when the API always generates a fresh salt.** Instead, assert algorithm/cost structure, verification success, salt independence, and wrong-password handling. Fixed-salt test vectors are useful for **isolated algorithm-level tests**, but **must never turn into production credential-creation behavior**.

## 24. Pre-production checklist for hash creation APIs

- [ ] Selected API is a proper **password KDF**, not direct fast SHA-256/MD5.
- [ ] Prefer a maintained, vetted high-level library rather than custom KDFs or parsers unless necessary.
- [ ] Explicitly choose Argon2id/bcrypt/scrypt/PBKDF2 per infrastructure, security, and compliance requirements.
- [ ] Every new hash generates a **fresh CSPRNG salt**; never derive salt from email/timestamp or use a global salt.
- [ ] Store an encoded hash or record with full algorithm/version/cost/salt/digest and encoding policy.
- [ ] Verification uses stored metadata rather than hashing with a new salt and comparing two strings.
- [ ] Hash creation parameters are server-managed and benchmarked; clients never choose algorithm/cost.
- [ ] Cost/algorithm in legacy records are validated before executing heavy KDF work.
- [ ] Inputs enforce byte/Unicode/type bounds; passwords are never auto-trimmed or lowercased.
- [ ] If using bcrypt, 72-byte limits and legacy policies are properly controlled.
- [ ] If using low-level scrypt/PBKDF2, salt, schema, version, PRF/iterations or N/r/p, and timing-safe comparison are properly managed.
- [ ] If using pepper, integration is audited with key versioning, rotation, and fail-closed behavior.
- [ ] No plaintext passwords, reset tokens, peppers, or TOTP secrets appear in logs, queues, exceptions, or debug artifacts.
- [ ] Rate limits and bounded KDF concurrency/queues protect registration, login, change, and reset.
- [ ] Work factor is never lowered and weak-hash fallback is never used during overload or KMS failures.
- [ ] Password change verifies the old hash before creating the new hash, using CAS against races.
- [ ] Password reset uses narrowly scoped, TTL-bound, single-use tokens and atomic credential updates.
- [ ] Rehashing runs from verified plaintext with a fresh salt; old digests are never rehashed as passwords.
- [ ] MFA and session revocation are enforced per policy; strong password hashing alone does not secure every access path.
- [ ] Plans exist for legacy hash migration, encoding policies, and library/version differences.
- [ ] Test suite covers hash/verify, random salts, cost bounds, concurrency, memory, and dependency failures.
- [ ] Monitoring tracks CPU/RAM/KDF latency with appropriate auditing and periodic work-factor review.

**Conclusion:** A **hash creation API** is a small yet critical component of the password lifecycle. Using `argon2.hash`, `PasswordHasher.hash`, `bcrypt.hash`, or a properly integrated low-level KDF turns a **new password** into a **one-way** verification record with a **fresh random salt**, an **appropriate work factor**, and **sufficient metadata for verification, migration, and upgrades**. High-level APIs reduce errors in managing salts and formats; low-level APIs require callers to take ownership of all those details. Still, a good library does not secure the whole application by itself: **encoding policies, resource bounds, in-memory secret hygiene, change/reset authorization, MFA, session management, and atomic updates** must all be engineered at the system level. The most important rule in practice is to **create new hashes with fresh salts, verify using stored data, and never trade away password protection just to make an API faster**.
