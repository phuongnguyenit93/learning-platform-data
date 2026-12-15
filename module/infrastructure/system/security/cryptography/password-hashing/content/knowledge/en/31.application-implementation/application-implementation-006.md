# Don't Roll Your Own Crypto: Using the Right Libraries and Designing Safely Around Password Hashing

**Chapter:** Application Implementation  
**Topic:** Don't Roll Your Own Crypto  
**Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understand how to store and verify passwords securely against offline guessing; distinguish password hashing from regular encryption; compare Argon2id, bcrypt, scrypt, and PBKDF2; practice salting, tuning computation cost, upgrading hashes, and protecting login flows.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the practical meaning of **"don't roll your own crypto"** and distinguish implementing custom algorithms/protocols from **integrating vetted library APIs**.
2. Choose the right primitive for **password storage**: Argon2id, scrypt, bcrypt, or PBKDF2-HMAC based on context; never equate password hashing with single-pass SHA-256 or two-way encryption.
3. Create and verify password verifiers with **unique salts**, metadata/versions, and work factors; use **library hash/verify functions** instead of writing custom comparisons.
4. Recognize mistakes when assembling custom crypto: weak RNGs, static salts, weak-algorithm fallbacks, custom PHC parsers, nonce/key reuse, missing error checks, and timing leaks.
5. Design a **password service adapter** layer with allowlists, format versioning, cost controls, and safe migration paths.
6. Integrate **peppers/secret managers**, rate limiting, MFA, anti-enumeration, session management, and KDF resource bounds.
7. Plan reviews, tests, fuzzing, dependency checks, and incident response when a library discloses a vulnerability.

## 1. What Does "Don't Roll Your Own Crypto" Actually Mean?

"Don't roll your own crypto" does not mean applications cannot use cryptography. It means:

**Do not invent or implement cryptographic algorithms or protocols yourself when a trustworthy, maintained API exists that fits your requirements.**

In a login system, two layers of responsibility must stay cleanly separated:

| Layer | Delegate to library/provider | Application must still design |
| --- | --- | --- |
| Password KDF | Implementation of Argon2id, scrypt, bcrypt, or PBKDF2-HMAC | Choosing scheme, parameters, benchmarking, storing metadata |
| Salt | Cryptographic random generator via OS/library API | Ensuring fresh salt per hash, never static values |
| Hash/verify | Vetted hash and verify APIs | Routing verifiers per record, classifying errors, login authorization |
| Constant-time primitives | Library MAC/digest comparison or verify APIs | Reducing timing leaks across DB, KDF, and user enumeration paths |
| Random tokens | CSPRNG API or suitable authentication library | TTL, purpose, single-use, session management, and revocation |
| Key management | Secret manager/KMS/HSM where appropriate | Access control, rotation, auditing, outage handling |
| Authentication policy | Tested framework/provider | MFA, rate limits, recovery, step-up, session revocation |

An application still requires **integration and business code**. The issue is not having lines of code that call a library; the issue is whether that code **replaces what the library solves** with a custom mechanism or breaks the primitive's security guarantees.

### What to Do

- Call the high-level API of a reputable password hashing library.
- Rely on the library's built-in salt generation instead of writing your own RNG.
- Store the encoded verifier produced by the library alongside scheme/version/parameters.
- Call `verify` according to the stored record, accepting legacy schemes only via an explicit allowlist.
- Update work factors when policy changes by rehashing **after successful verification**.
- Bound resource cost, concurrent KDFs, and login attempts.

### What to Avoid

- Re-implementing Argon2id or bcrypt from a spec in application code.
- Hashing passwords with single-pass SHA-256 and treating that as safe password storage.
- Concatenating passwords with a secret "pepper" or salt using an unreviewed formula.
- Using `Math.random`, standard non-crypto `random`, or timestamps to generate salts/tokens.
- Writing custom password-hash comparisons using byte loops with early exit.
- Guessing algorithms with fallback loops when metadata is absent.
- Building a custom "crypto layer" merely because a library API looks verbose.

## 2. Why Is Implementing Algorithms from a Spec Easy to Get Wrong?

Cryptography is not merely applying a few mathematical equations correctly.

A safe implementation must handle **input formatting, integer arithmetic, memory management, side channels, errors, parameters, cross-platform testing, and historical variants**. Getting even one detail wrong can break security.

| Error category | Examples of what can go wrong |
| --- | --- |
| **Algorithmic** | Wrong step order or KDF constants |
| **Arithmetic** | Overflows, signed/unsigned casts, or confusing KiB with bytes |
| **RNG** | Salts/tokens generated from non-cryptographic PRNGs |
| **Encoding** | Hashing UTF-8 at signup, UTF-16 or NFKC at login |
| **Formatting** | Misparsing versions, costs, salts, or bcrypt prefixes |
| **Side channel** | Digest comparison returning false at the first differing byte |
| **Resource exhaustion** | Accepting extreme Argon2id memory costs from corrupted DB records |
| **Compatibility** | Unintentionally accepting untested bcrypt variants |
| **Operational error** | Catching all exceptions and returning "login succeeded" or falling back to MD5 |
| **Supply chain** | Installing a typosquatted package impersonating the real library |

An implementation can **pass a handful of test vectors** while still harboring timing leaks, undefined behavior, secret logging, Unicode bugs, or concurrency hazards.

Thus, reading an RFC and translating it into code does not make a custom implementation equivalent to a library that has been reviewed, fuzzed, benchmarked, and maintained over years.

## 3. Choosing the Right Primitive: Password Hashing Is Not Encryption

For password storage, the goal is not hiding plaintext so the server can decrypt it later. The goal is storing a **one-way password verifier** to check candidates at high guessing cost.

~~~text
Correct:
  password candidate + salt + KDF parameters
            ↓
    Argon2id / scrypt / bcrypt / PBKDF2
            ↓
       stored verifier

Login:
  submitted password
            ↓
  library.verify(stored_verifier, candidate)
            ↓
        match or mismatch

Never: decrypt(stored_verifier) → original password
~~~

### Comparing Options

| Option | Suitable for password storage? | Properties and notes |
| --- | --- | --- |
| **Argon2id** | Generally preferred for new systems | Memory-hard; memory/time/parallelism parameters |
| **scrypt** | Suitable when appropriate | Memory-hard; `N/r/p` parameters, needs RAM bounds |
| **bcrypt** | Suitable for compatibility/legacy with clear policy | Exponential cost; many implementations cap input at 72 bytes |
| **PBKDF2-HMAC** | Suitable for certain platform/compliance constraints | CPU-hard via iterations; not memory-hard like Argon2id/scrypt |
| **Single-pass SHA-256/SHA-512** | **No** | Too fast against offline password guessing |
| **Direct HMAC-SHA256** | Does not replace password KDF | HMAC authenticates messages, does not impose high guessing cost |
| **AES encrypt(password)** | **Do not use as normal password verifier** | Two-way encryption requires decryption key management and cannot replace KDFs |
| **Single-pass MD5/SHA-1** | **No** | Unsuitable for password storage |

**Key distinction:** having "hash" in the name does not make something a **password hashing function**.

Fast hashes like SHA-256 are essential for checksums, fingerprints, and many protocols. Yet because human-chosen passwords have low entropy, an attacker with a DB dump can test huge numbers of candidates **offline**. Password KDFs deliberately consume CPU/RAM to raise the cost per guess.

### Do Not Pair a Valid KDF with Arbitrary Parameters

The same algorithm provides vastly different protection depending on work factor:

- Argon2id: memory cost, time cost, parallelism.
- scrypt: `N`, `r`, `p`.
- bcrypt: cost.
- PBKDF2-HMAC: PRF and iteration count.

Parameters must be **benchmarked for your deployment environment, RAM/CPU budget, and security target**. Never copy numbers of unknown age or hardware lineage without testing. Parameter metadata must travel with the verifier so older hashes verify with the exact settings used when created.

## 4. Do Not Invent Custom Password Hash Formats

Many libraries use structured formats holding algorithm name, version, salt, and parameters. Example Argon2id PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Example bcrypt:

~~~text
$2b$12$<encoded-salt-and-hash>
~~~

These strings illustrate syntax only; bracketed parts are placeholders, not real verifiers.

**Do not assemble delimited fields manually and assume a library parser will accept them.** When a library supports encoded hashes, let the library **create and verify that format**.

### When the Application Maintains Its Own Metadata

A real record might include:

~~~text
account_id         : stable ID
password_scheme    : argon2id
encoded_verifier   : $argon2id$...
input_profile      : utf8-nfc-v1
credential_version : 17
pepper_id          : if used, key version ID only
~~~

Two sources of truth must remain consistent:

- Application-stored metadata selecting scheme and version.
- Scheme/version/parameters embedded inside the encoded verifier.

If `password_scheme` says **argon2id** while the verifier string is **bcrypt**, treat it as a **conflicting record**—never try both until one matches.

**Syntax-valid parsing does not prove a record came from a legitimate source.** If an attacker gains DB write privileges, they can write a syntactically valid hash for a password they know. Write permissions, integrity controls, and auditing are required, not just format regexes.

## 5. High-Level APIs Matter More Than Raw Cryptographic Primitives

A good library may expose multiple API levels:

~~~text
Low-level:
  pick primitive, generate salt, encode, derive key,
  store metadata manually, compare manually, manage versions

High-level:
  PasswordHasher.hash(password)
  PasswordHasher.verify(encoded_hash, candidate)
  PasswordHasher.check_needs_rehash(encoded_hash)
~~~

**Prefer high-level APIs when they meet your requirements.** Low-level APIs may be needed inside reviewed adapters or for legacy PBKDF2/scrypt records, but they shift more responsibility onto the implementation team.

### Hash, Verify, and Rehash Are Three Separate Operations

- **hash:** creates a new verifier from a password and fresh salt.
- **verify:** takes candidate password and stored verifier, returning match or mismatch.
- **check needs rehash:** indicates whether the verifier's parameters/format lag behind current creation policy.

Common mistake:

~~~text
registration:
  hash(password) → gets random salt

login:
  hash(candidate) → gets new random salt
  compare the two encoded hashes with ==

=> Fails even when candidate is right because the new salt differs.
~~~

Always call **verify** with the stored salt and parameters rather than hashing anew and comparing encoded strings.

## 6. Python Example: Argon2id via a Trusted Library

Illustrative example using **`argon2-cffi`**. Assumes the package is installed from a trusted source with a reviewed compatible version; never implement Argon2 yourself.

~~~python
# Install from official registry per project dependency pinning and
# dependency control procedures.
# python -m pip install argon2-cffi

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# These parameters are illustrative only.
# Production must benchmark and follow organizational policy.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ~64 MiB
    time_cost=3,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def hash_new_password(password: str) -> str:
    # Apply separate Unicode input profile and password policy.
    # Never silently trim or lowercase passwords.
    return hasher.hash(password)

def verify_existing_password(encoded_hash: str, candidate: str) -> bool:
    # Production: verify scheme/version, cost bounds, and record size
    # via a reviewed format-validation layer BEFORE calling KDF.
    try:
        return hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Corrupted hash / infra failure DIFFERS from wrong password.
        raise RuntimeError("Invalid password verifier") from exc

def needs_password_upgrade(encoded_hash: str) -> bool:
    # Call only after format has been identified/validated.
    return hasher.check_needs_rehash(encoded_hash)

# Use SYNTHETIC passwords only in tests.
stored = hash_new_password("test-only-strong-passphrase")
assert verify_existing_password(
    stored, "test-only-strong-passphrase"
)
assert not verify_existing_password(stored, "wrong-input")
assert not needs_password_upgrade(stored)
~~~

### What the API Handles for Us

- Computes Argon2id using the library's implementation.
- Generates salts when creating new hashes.
- Encodes version, salt, parameters, and digest into a PHC string.
- Verifies candidates against the encoded hash's metadata.
- Provides a check for whether the verifier needs a work-factor upgrade.

### What the API Does Not Handle for Us

- Session/MFA checks or deciding whether to issue a session.
- Rate limiting and credential-stuffing defense.
- Validating cost/length on corrupted records before burning expensive resources.
- Protecting peppers, databases, RAM secrets, logs, and dumps.
- Enforcing consistent Unicode input profiles across signup/login/reset.
- Handling concurrent password changes.
- Checking whether dependencies come from trusted sources or have disclosed vulnerabilities.

**Important warning:** some verify APIs accept multiple Argon2 variants even when the object is configured with `Type.ID` for new hashes. Applications must enforce a separate **scheme/version allowlist** if policy permits only Argon2id or controlled legacy variants. Instantiating `Type.ID` alone does not guarantee every verified record is Argon2id.

## 7. Why Not Write Your Own PHC Parser and Cost Validator?

Encoded verifiers can be corrupted by migrations, bugs, or unauthorized edits. Running Argon2id with an extreme memory cost can trigger **CPU/RAM DoS**.

However, the answer is **not writing a massive custom PHC parser out of a few regexes and calling it audited**.

Priority order:

1. Use **format/metadata validation** provided by a reviewed library or framework.
2. Constrain formats and schemes in **DB schemas, adapters, and allowlists**.
3. Enforce **resource bounds** on work factors before the KDF.
4. Bound total **concurrent KDFs** with semaphores/pools and bounded queues.
5. If custom parsing is strictly required to bound costs, build a **minimal, tested/fuzzed adapter** anchored in the format spec and official library rather than re-implementing primitives.
6. Fail closed on conflicting metadata or out-of-bounds costs; never skip checks and try verifying anyway.

Example risk:

~~~text
Real record:
  $argon2id$v=19$m=65536,t=3,p=1$...

Abnormal record:
  $argon2id$v=19$m=999999999,t=999,p=1$...

Even a single request passing account rate limits
can demand massive RAM/CPU.
~~~

Cost bounds for **legacy verification** and **new hash creation** do not have to match. Older accounts with lower parameters may still need verification and upgrade; however, parameters exceeding resource budgets must be blocked or routed through recovery/dedicated upgrade paths.

Never "fix" records by lowering `m/t/p` directly inside the encoded string; changing parameters without recomputing the verifier invalidates it.

## 8. Salt and CSPRNG: Never Invent Your Own Randomness

Salt is random data **unique to each password verifier creation**. Salts are usually stored alongside encoded hashes and need not be secret. They defeat rainbow tables and ensure identical passwords produce different hashes across accounts and password changes.

Common mistakes:

- Using email, username, or timestamp as salt.
- Reusing one salt across all accounts.
- Using non-cryptographic pseudo-random generators.
- Using the same password + same salt + same work factor and expecting different output.
- Generating salts client-side and trusting client-supplied values blindly.
- Deleting the salt field thinking "salts must be hidden like peppers."

Better:

~~~text
new password hash:
  library.hash(password)
       ├─ library pulls salt from CSPRNG
       ├─ runs password KDF at policy cost
       └─ returns encoded verifier with scheme, params, salt, and hash
~~~

When a library exposes only low-level APIs requiring caller-provided salts, draw from the **platform CSPRNG or `secrets` module**—never build an RNG yourself.

### Salt Differs from Pepper

**Salt:** public, unique per verifier, randomly generated.

**Pepper:** secret managed outside the database, used in a specific scheme for an extra defense layer if the DB leaks. Pepper requires key versioning, rotation, access controls, and outage handling.

Never "add pepper" via ad-hoc concatenation:

~~~text
custom_hash = SHA256(password + "secret-pepper" + salt)
~~~

That remains a single-pass fast hash, prone to encoding/delimiter ambiguity, and is not equivalent to a password KDF. If an organization requires pepper, adopt a **reviewed, versioned scheme** based on HMAC or an appropriate primitive, matching creation and verification identically at login.

## 9. When Must Low-Level Primitives Be Used?

Some environments require **scrypt** or **PBKDF2-HMAC** via key-derivation APIs lacking a high-level password-hash wrapper. That still does not mean implementing the algorithm yourself.

For example, Python includes standard APIs:

~~~python
import hashlib
import hmac
import secrets

# Synthetic fixture for PBKDF2-HMAC-SHA256,
# illustrating how to call a built-in primitive.
candidate = b"test-only-passphrase"
salt = secrets.token_bytes(16)
iterations = 600_000  # Example; production requires benchmarked policy.
dklen = 32

derived = hashlib.pbkdf2_hmac(
    "sha256", candidate, salt, iterations, dklen=dklen
)

# In real verification, expected comes from a DB record
# whose scheme/PRF/iterations/salt/dkLen were validated.
expected = derived  # API illustration only, NOT real verification.
assert hmac.compare_digest(derived, expected)
~~~

If storing PBKDF2 verifiers, the app must have an **explicitly defined, versioned format** or adopt a framework's standard format. It must store PRF (e.g., HMAC-SHA256), iterations, salt, and derived key, verifying against those exact stored values.

**Never convert PBKDF2-HMAC-SHA1 to PBKDF2-HMAC-SHA256 by editing only the scheme name in the DB.** The PRF changed; the verifier must be regenerated from a verified candidate password.

With scrypt, preserve exact `N/r/p`, salt, and `dkLen`; use `hashlib.scrypt` or a trusted library with RAM caps. Never write custom ROMix loops or hand-optimize primitives for speed without expert cryptographic review.

## 10. Do Not Mistake "Using a Library" for "Secure Configuration"

Two systems both calling Argon2id can have vastly different security postures.

~~~text
Application A:
  password → Argon2id, unique salt,
  benchmarked m/t/p, explicit format,
  account rate limit + MFA + safe rehash

Application B:
  password → Argon2id, yet:
  uses static salt,
  lets client choose cost,
  skips record validation,
  bypasses MFA on provider error,
  logs request bodies and issues session before verify

=> Application B remains insecure despite using the right core algorithm.
~~~

**Inspect the API contract:**

| Question | Why it matters |
| --- | --- |
| Does `hash` auto-generate salts? | Avoids static/repeated salts |
| Does hash output encode scheme, version, and cost? | Enables accurate verification and migration |
| Does `verify` accept the full encoded verifier? | Avoids custom parsing/comparison bugs |
| Which policy does `check_needs_rehash` compare against? | Determines when to upgrade |
| What units do memory/time/iterations use? | Avoids confusing KiB with bytes or cost with rounds |
| Does the library distinguish mismatch errors clearly? | Prevents masking DB/infra outages as wrong passwords |
| Are input/cost bounds and concurrency enforced? | Mitigates KDF DoS |
| Are Unicode/UTF-8/bytes handled as expected? | Prevents signup/login mismatches |
| Does it run on target OS/CPU architectures? | Ensures availability and cross-env testing |
| Is the package/provider maintained and advisory-free? | Reduces supply-chain risk |

An easy-to-call API **is not enough**. Read the documentation for the exact version in use, verify output formats, and test actual behavior rather than guessing.

## 11. Separate the Password Service from HTTP Handlers

A sound architecture places password hashing policy inside a centralized adapter:

~~~mermaid
flowchart TD
    A["HTTP / login / signup / reset / change"] --> B["Account policy + rate limits"]
    B --> C["Password service adapter"]
    C --> D{"Operation"}
    D -->|Create| E["Hash with current KDF + fresh salt"]
    D -->|Verify| F["Scheme/version allowlist + format/cost bounds"]
    F --> G["Library verify per record"]
    G --> H{"Match?"}
    H -->|No| I["Authentication rejected"]
    H -->|Yes| J["MFA / risk / session"]
    J --> K{"Needs rehash?"}
    K -->|Yes| L["Create new verifier + DB CAS"]
    K -->|No| M["Keep current record"]
~~~

The adapter typically exposes conceptual operations:

~~~text
PasswordService.hash_new(password, input_profile) -> CredentialRecord

PasswordService.verify(
    candidate_password,
    stored_credential
) -> PasswordVerificationResult

PasswordService.needs_upgrade(stored_credential) -> bool

PasswordService.rehash_after_verified_password(
    candidate_password, observed_credential
) -> new_credential
~~~

**Verification results** should distinguish:

- Password mismatch.
- Corrupted record / forbidden scheme.
- Library backend or KMS/pepper failure.
- KDF parameters exceeding budget.
- Password matched and eligible for upgrade.

The HTTP layer can return generic responses to prevent account enumeration, while **internal telemetry records the exact failure category** without logging secrets.

### Avoid Generic Multi-Purpose "Crypto Helpers"

A catch-all function named **`hash(anything)`** easily gets misused for passwords, reset tokens, API keys, and file checksums. Those use cases have **different entropy, speed, and single-use requirements**.

For example:

- User passwords: high-cost password KDF.
- 128–256-bit random recovery tokens: digest/HMAC may fit, paired with TTL, purpose, and atomic consumption.
- Session tokens: CSPRNG or trusted framework, rotation, and revocation.
- Data encryption: AEAD mode with key/nonce management—completely separate from password hashing.

**Never cram them all into one homemade utility just because they all output hex strings.**

## 12. Never Compare Digests or Passwords in Ways That Leak Timing

A hand-written comparison might look like:

~~~python
# WRONG: illustrates comparison with early exit.
def insecure_equals(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for i in range(len(a)):
        if a[i] != b[i]:
            return False
    return True
~~~

Execution time can depend on the first differing byte position. For MACs, tokens, or derived keys, that can create a **timing side channel** under suitable conditions.

Prefer:

~~~python
import hmac

matched = hmac.compare_digest(actual_digest, stored_digest)
~~~

For Argon2id/bcrypt, call the **library's `verify` function**. Do not manually compute digests and run standard comparisons when the official API already handles it.

**Caveat:** `compare_digest` reduces leaks only from the content of **that comparison step**; it does not make an entire login endpoint constant-time. DB lookups, missing-account branches, KDF cost, MFA, and rate limits still create timing variance.

Never write a homemade "constant-time" function and declare it safe without analyzing compilers, runtimes, JITs, caching, and exception paths.

## 13. Unicode, Length, and Legacy Bcrypt Are Also Integration Risks

KDFs process whatever bytes the application hands them. Thus, **input profiles** are part of the password scheme.

Example of two representations of `é`:

~~~text
"é"              → U+00E9           → UTF-8 C3 A9
"e" + U+0301      → U+0065 U+0301    → UTF-8 65 CC 81

If NFC is chosen consistently:
  both canonical-equivalent forms yield identical bytes.
If legacy used raw UTF-8:
  verify using the record's exact old profile.
~~~

Never **trim, lowercase, casefold, strip diacritics, or apply NFKC** in one handler when another handler does not. Maintain versioned profiles such as **`utf8-nfc-v1`** or **`utf8-raw-v0`**, bound to verifiers or an explicit contract.

### Legacy 72-Byte Bcrypt

Many historical bcrypt implementations process only the **first 72 bytes** of a password, not 72 characters. A Unicode passphrase can exceed 72 bytes faster than users expect.

If a legacy library truncated passwords during verification, a candidate sharing the first 72 bytes with a different suffix would be accepted. **Never automatically rehash the full long candidate into Argon2id as if the suffix had been verified.** Apply a legacy policy, step-up, or password change when needed.

Do not manually pre-hash with SHA-256 and pass hex into bcrypt as an unversioned, unreviewed "fix." For new systems with a choice, Argon2id or scrypt is usually better suited to long passphrases.

## 14. Hash Upgrades Must Preserve Atomicity

A real deployment may hold multiple verifier types:

~~~text
New accounts       -> current Argon2id
Older accounts     -> legacy bcrypt
Imported accounts  -> legacy scrypt
Special cohort     -> PBKDF2-HMAC per valid constraint
~~~

**Never re-implement every algorithm inside one custom crypto helper.** Use approved libraries/providers for each, route by **stored scheme/version**, and generate new hashes per policy once verified.

### Verify First, Rehash Afterward

~~~text
1. Read record and credential_version.
2. Validate scheme, format, cost.
3. Call verifier matching old algorithm and Unicode profile.
4. If mismatch: generic rejection, no rehash.
5. If match: complete authentication checks per policy.
6. If upgrade needed: create new verifier with fresh salt.
7. Conditional update (CAS) keyed on observed version and record.
8. If version changed: do not overwrite.
9. Issue session when current credential/account state permits.
~~~

### Why Not Blind UPDATE?

Suppose request A is verifying legacy bcrypt while request B completes a password change to new Argon2id. Request A then finishes and overwrites with a hash of the old password. Without CAS, the system **reverts the new password change**.

An illustrative conditional update:

~~~sql
UPDATE account_credentials
SET password_verifier = :new_hash,
    password_scheme = 'argon2id',
    input_profile = :new_profile,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
~~~

If 0 rows update, never force-write. Distinguish upgrading a password verifier from an **actual password change** so you do not send misleading "Your password was changed" alerts when merely rehashing the same secret.

## 15. Pepper and Key Management Cannot Be Solved with String Concatenation

If used, pepper is a system secret, not a public salt. Never hardcode pepper in source code, committed configs, log variables, or the same DB as password hashes.

Principles:

1. Store peppers/keys outside the database in a **secret manager, KMS, or HSM** per requirements.
2. Grant access only to services that require it, under least privilege.
3. Version **`pepper_id`** and the exact scheme; never let clients supply arbitrary key IDs.
4. Define reviewed pre-hashing/post-hashing constructions—for example, HMAC within a clear scheme—avoiding ad-hoc byte concatenation.
5. If KMS is unavailable, **fail closed**; never verify without pepper to "keep users from getting stuck."
6. Audit key access, rotation plans, and key-compromise incident responses.
7. Limit lifetime and copies of secrets in RAM; never log peppers or candidate passwords.
8. Evaluate KMS latency/quota dependencies to avoid introducing DoS risks during login spikes.

Salt and pepper address different threats. **Pepper does not replace salt**, nor does having pepper permit weakening the KDF to single-pass SHA-256.

### Never Invent an Encryption Protocol for Passwords

Using AES-GCM or ChaCha20-Poly1305 properly to encrypt data is **completely different** from password hashing. User passwords never need server-side decryption for verification, so two-way encryption is unnecessary.

If another feature genuinely requires encrypting data, use a reviewed AEAD API with proper key/nonce management, and **keep that logic out of password verifiers**.

## 16. Rate Limiting and KDF Resource Bounds Are Mandatory Parts of the Solution

Even with an excellent Argon2id library, an application can suffer **denial of service** if hundreds of KDFs execute concurrently.

For example, if one Argon2id verify uses roughly **64 MiB** of working memory and 40 run concurrently:

~~~text
40 × 64 MiB ≈ 2.5 GiB
(excluding Python/JVM, request buffers, DB, and overhead)
~~~

Per-account limiters stop repeated guesses against one account, yet **40 requests across 40 accounts** can still exhaust RAM. Layer defenses:

| Layer | Goal |
| --- | --- |
| Source/global admission | Block abuse traffic prior to lookup and KDF |
| Account attempt limiter | Aggregate guesses across IPs targeting one account |
| KDF concurrency/semaphore | Cap active RAM/CPU usage |
| Queue timeout/backpressure | Avoid holding password candidates indefinitely |
| Per-record cost bounds | Block hash metadata requesting massive resources |
| MFA/passkeys | Reduce impact if a password is leaked |
| Logging/monitoring | Detect saturation, spraying, KMS/crypto backend faults |

If a newer library version changes default costs, that can affect **capacity and login latency**. Benchmark before upgrading dependencies rather than assuming "new defaults always fit production."

### Where to Place Gates

~~~text
POST /login
  → validate request size and source/global limits
  → identity lookup
  → atomic account admission limit
  → validate stored KDF scheme/cost
  → acquire KDF concurrency slot
  → library.verify
  → MFA, account status, risk policy
  → session issuance / optional rehash
~~~

Never increment counters **only after a wrong password**, as concurrent bursts can launch many KDFs before counters update.

## 17. Preventing Account Enumeration During Crypto Integration

An application can inadvertently reveal existing accounts through differences:

~~~text
Existing account:
  DB lookup → Argon2id verify → wrong password

Non-existent account:
  DB lookup → immediate error
~~~

Beyond timing, **HTTP status codes, response bodies, email sends, headers, and throttling states** can also reveal account existence.

Never add "sleep 200 ms" and claim constant time. Fixed delays rarely mask real timing distributions and increase DoS susceptibility.

If using a dummy verifier for unknown accounts to shrink timing leaks, you must:

- Select policy and dummy records within resource thresholds.
- Apply source/global gates before the KDF.
- Enforce KDF concurrency limits.
- Test p50/p95 and other signals rather than spot-checking a few calls.
- Avoid letting attackers trigger expensive KDFs with unbounded random usernames.

**Generic responses do not replace internal monitoring.** The server must still separate wrong passwords, corrupted records, throttled requests, provider outages, and incomplete MFA.

## 18. Language and Framework Integration Notes

### Python

Prefer a maintained password KDF library (e.g., `argon2-cffi`) or a framework with a clear **password hasher abstraction**. For PBKDF2/scrypt, `hashlib` provides standard primitives, while the app must enforce format/cost validation and timing-safe comparison.

**Never build a custom wrapper** assuming `PasswordHasher.hash(password)` always yields 64 characters or that every hash version looks identical. Store the full encoded verifier intact.

### Node.js / TypeScript

Use reputable Argon2/bcrypt libraries and `crypto` module CSPRNG APIs. Evaluate native bindings, async APIs, worker threads, `Buffer`/string handling, and concurrency. Never use `Math.random` for salts/tokens; never send passwords into logs/metrics.

Packages with lookalike names can differ completely in maintainers, code, and APIs. Inspect publisher, release history, integrity, and advisories before integrating.

### Java / Kotlin

Use community- or organization-reviewed KDF providers/libraries, or authentication frameworks supporting password encoding. Never implement PBKDF2 via millions of manual SHA-256 loop iterations. Understand UTF-8 encoding from Java `String`/`char[]` and how buffers are handled.

### .NET

Use maintained libraries/providers and official KDF APIs, verifying format compatibility and salt/work factors. Do not use a framework SHA-256 helper as a password verifier. For compliance environments, use only **evaluated providers, modes, and configurations**; never infer compliance from algorithm names alone.

### Go / Rust

Use reviewed cryptographic packages and check APIs, input encoding, memory/cost bounds, contexts/timeouts, and secure buffer handling. Memory-safe languages do not eliminate the need for side-channel and password-KDF reviews.

### Regulated Compliance Environments

In some environments, PBKDF2-HMAC is driven by certification or compatibility mandates. **Never claim Argon2id is "FIPS-certified" or that calling PBKDF2 alone makes the entire system compliant.** Verify exact module/provider boundaries, versions, operational modes, and certification documentation.

## 19. Library Selection: Checklist Before Adding a Dependency

Choosing a library is a security and operational decision, not just an install command.

| Criterion | Evaluation question |
| --- | --- |
| Origin | Official repository/registry and clear publisher? |
| Maintenance | Active releases, issue triage, and timely security advisories? |
| API | Provides hash/verify, encoded formats, rehash checks, or documented params? |
| Algorithms | Supports required schemes with explicit versioning? |
| Memory safety | Native bindings present? Reviewed with safe error handling? |
| Side channels | Proper verify/compare primitives and constant-time guidance? |
| Interoperability | Official test vectors and cross-platform tests? |
| Performance | Benchmarked on target hardware and under load? |
| Configuration | Have defaults changed across versions? |
| Dependencies | Transitives, native binaries, or install scripts requiring review? |
| License | Compatible with organizational policy? |
| Compliance | If needed, does the actual provider/mode carry required certifications? |
| Migration | Verifies legacy hashes and creates new hashes per policy? |
| Incident readiness | Clear upgrade/rollback path if a vulnerability is disclosed? |

### Download Counts and Names Are Not Enough

A malicious package can mimic a legitimate name. A famous package may be abandoned. Even a well-written dependency can have bugs. Therefore, enforce **version pinning**, lockfiles, origin checks, and approved update processes.

Never pin a vulnerable old version forever just because "it's working fine." Production stability must be balanced against security advisories.

## 20. Dependency Pinning, SBOMs, and Upgrades

A crypto library is a long-lived dependency. Policy should include:

1. **Pin/lock dependency versions** in builds to avoid unpredictable installs.
2. Use approved registries or artifact mirrors; check integrity/signatures when supported.
3. Maintain a **Software Bill of Materials (SBOM)** or dependency inventory to know which versions run where.
4. Track **security advisories**, CVEs, and API/config breaking changes.
5. Test version upgrades with legacy password hash fixtures; never alter formats or Unicode profiles implicitly.
6. Benchmark KDF performance and new RAM/CPU usage.
7. Perform canary rollouts and monitor auth failures, latency, CPU/RAM, and resource errors.
8. Maintain controlled rollbacks; ensure hashes created by the new version remain **verifiable by the old version**, or phase compatibility beforehand.
9. Audit secret handling, native binary provenance, and permissions when dependencies change.
10. Keep crypto dependency incident runbooks current.

### Common Rollout Bug

Suppose instance A runs a newer library creating Argon2id hashes with a format/parameters older instance B cannot understand. When a load balancer routes a login to B, newly registered or password-changed users are rejected.

Before rolling out, test **forward/backward compatibility** as applicable, or phase in verifying the new format **before** enabling writing it.

**Never edit encoded hashes manually to force an older version to accept them.** If real incompatibility exists, plan deployment phasing or migration rather than falsifying metadata.

## 21. Testing: Don't Test Just One Valid Password

A password hashing implementation needs testing across its full integration contract, not only the primitive.

### Functional and Security Matrix

| Scenario | Expected result |
| --- | --- |
| Hash same password twice | Produces distinct encoded verifiers due to fresh salts |
| Verify right Argon2id password | Succeeds |
| Verify wrong password | Mismatch, no session issued |
| Input differs in Unicode normalization profile | Follows stored profile without guessing variants |
| Argon2id `m/t/p` too large | Blocked before KDF by resource bounds |
| Truncated/corrupted encoded verifier | Fails closed, appropriate internal telemetry |
| Scheme column conflicts with encoded hash prefix | Never tries both; flags record conflict |
| Permitted legacy bcrypt cost | Verified by proper bcrypt provider |
| Unsupported bcrypt prefix/variant | Fails closed or uses reviewed legacy path |
| Legacy bcrypt password > 72 bytes | Never rehashes unverified suffix |
| Abnormal scrypt `N/r/p` | Never allocates RAM for unchecked parameters |
| Invalid PBKDF2 PRF or iterations | Fails closed, no fallback |
| KMS/pepper failure | Never skips pepper, never issues session |
| Right password, incomplete MFA | Pre-auth only, no full session |
| Password changed concurrently with rehash | CAS does not overwrite new credential |
| Two accounts with same password | Distinct salts yield distinct verifiers |
| Login to unknown account | No obvious enumeration via body/status/timing |
| Online brute force on one account across IPs | Account limiter aggregates across sources |
| Password spraying across many accounts | Source/global limits detect or throttle |
| High concurrent KDF load | Concurrency/RAM budget protected |
| Oversized input | Rejected early, generates no KDF load |
| Library/native memory failure | Never swallowed as success |
| Logs/debug/telemetry | No plaintext passwords, peppers, or raw reset tokens |
| Library upgrade | Old hashes still verify or planned migration runs |
| Load test / canary | KDF p95/p99, RSS, throughput within budget |
| Account recovery/reset | No plaintext stored and no unintended MFA bypass |

### Vector- and Fixture-Based Testing

- Use **official test vectors** or library corpora to validate low-level integrations.
- Use fixed synthetic passwords and synthetic salts (where test APIs allow) to check compatibility.
- Fuzz input formatters/parsers/metadata if an adapter parses formats itself.
- Test malformed encoded strings: wrong prefixes, missing fields, extreme lengths, bad Base64, out-of-cap costs.
- Test across environments: CPU architectures, OSes, runtimes, Unicode profiles.
- Test races across login rehash, password change, reset, and session issuance.
- Never use real user passwords as test fixtures.

A test proving "hashing outputs the right bytes" **does not prove safety against side channels, CPU/RAM DoS, or supply-chain attacks**. Those require separate testing and review.

## 22. Timing Tests and Avoiding Constant-Time Misconceptions

A constant-time comparison primitive helps, yet a login endpoint still depends on:

- Whether the account exists.
- The record's algorithm/cost.
- Warm caches vs. DB queries.
- MFA/pepper provider failures.
- Rate limits and KDF queue state.
- Session issuance, logging, and network jitter.

When measuring timing:

1. Define the hypothesis and suspect branch.
2. Separate primitive microbenchmarks from integration and end-to-end tests.
3. Include **positive/negative controls** to confirm the test can detect a timing leak.
4. Warm up environments, interleave samples, and control load.
5. Take many measurements; inspect medians, p95, distributions, and noise.
6. Never extrapolate a few measurements into a **whole-system constant-time** claim.
7. For specialized primitives, rely on reviewed implementations and dedicated tools rather than writing "fixed-step" loops and assuming safety.

Never use arbitrary sleeps as a substitute for safe verification APIs, generic responses, and rate limits.

## 23. Error Handling: "Wrong Password" Differs from "System Error"

A dangerous anti-pattern:

~~~python
# WRONG: swallows all errors and falls back arbitrarily.
try:
    result = argon_verify(hash_record, candidate)
except Exception:
    result = sha256_fallback(candidate)

if result:
    issue_session()
~~~

If a record is corrupted or the Argon2id backend fails, that code activates an unapproved weak verification path.

Internal design should classify explicitly:

| Internal result | Behavior |
| --- | --- |
| `PASSWORD_MISMATCH` | No session, record failed attempt |
| `UNKNOWN_ACCOUNT` | Generic response and anti-enumeration |
| `INVALID_HASH_RECORD` | Fail closed, alert corruption/integrity |
| `UNSUPPORTED_SCHEME` | Never try MD5/SHA-256; separate migration/recovery |
| `KDF_RESOURCE_LIMIT` | Reject and alert on abnormal parameters |
| `PEPPER_UNAVAILABLE` | Fail closed, trigger outage handling |
| `KDF_BACKEND_ERROR` | Service error, no session |
| `MFA_REQUIRED` | Continue partial authentication session only |
| `SUCCESS` | Only when all policies pass, issue session |

Clients may receive generic messages to prevent account disclosure, yet that consistency is no excuse to **hide errors from internal logs**. Telemetry needs error codes operations can act on without exposing passwords or hashes.

## 24. Security Review: Questions to Answer Before Production

A password hashing integration review should check:

### Algorithms and Formats

- Why was Argon2id/scrypt/bcrypt/PBKDF2 selected?
- Are there policies for new hash creation, legacy verification, and retiring deprecated schemes?
- Are salts genuinely unique per hash?
- Were work factors benchmarked on target hardware and expected load?
- Do encoded verifiers preserve complete version/cost/PRF/salt metadata?
- Are alerts raised when disallowed scheme records appear?

### Application and Authentication Flow

- Are high-level hash/verify APIs used?
- Does the server—not the client—dictate algorithm and Unicode profile?
- Are account/source/global limits and a KDF semaphore enforced?
- Are MFA/step-up and session revocation implemented?
- Do recovery codes and reset tokens enforce TTL and atomic single-use?
- Were user enumeration and timing leaks tested?
- Are concurrency/CAS handled for rehash and password change/reset?

### Secrets and Environment

- Where are peppers/keys stored? Who can access them and when?
- What happens if KMS fails?
- Could request-body logging, heap dumps, crash reports, or APM capture secrets?
- Are dependency inventory, advisories, canary, and rollback processes defined?
- Is there a runbook for compromised hash DBs, leaked peppers, or compromised packages?

**No one should sign off merely because the code calls something named Argon2id.** Reviews must cover the entire system.

## 25. Case Studies

An engineering team is building a login system. They propose:

- **A:** Implement Argon2id from scratch to optimize for internal CPUs.
- **B:** Use `argon2-cffi` or a vetted framework/password provider; pick cost via benchmarks; store PHC strings.
- **C:** Use single-pass SHA-256 because bcrypt is "too slow" on login.
- **D:** Generate salts from email and timestamp for easier debugging.
- **E:** Try Argon2id first, and if it fails, automatically try SHA-256 or MD5 for compatibility.
- **F:** Upgrade old hashes after valid login via CAS; bound KDF concurrency and rate limits.
- **G:** Put pepper in source code and log it when verification errors occur.
- **H:** Pin library versions, monitor advisories, and run compatibility tests before rollout.

### Question 1. Which proposals are most sound?

**Hint:** B, F, and H form a solid foundation. B still requires selecting a truly trustworthy library/provider and handling input profiles, rate limits, and error handling. F and H add safe migration and supply-chain controls.

### Question 2. Why avoid A even with strong developers on the team?

**Hint:** Implementing a KDF from a spec requires handling algorithmic details, arithmetic, side channels, memory safety, portability, and fuzzing. Absent a validated extraordinary need, risks outweigh benefits.

### Question 3. What is wrong with C?

**Hint:** Single-pass SHA-256 is far too fast against dictionary/offline guessing. Password KDFs are intentionally costly; manage load with benchmarks, rate limits, and concurrency caps instead of downgrading to a fast hash.

### Question 4. Is D random enough as a salt?

**Hint:** No. Emails and timestamps are predictable and do not guarantee adequate uniqueness across models. Use the library's CSPRNG salt.

### Question 5. Why does E create an authentication downgrade?

**Hint:** Library errors or corrupted metadata must never open a weaker verification path. Support only legacy schemes explicitly identified by records and an allowlist, never ad-hoc guessing.

### Question 6. Why does F require CAS?

**Hint:** A concurrent password reset or change can complete after login starts. Rehashing must never overwrite a newer credential.

### Question 7. Why is G dangerous even if pepper is not in the DB?

**Hint:** Hardcoding and logging pepper leaks it via source, binaries, and logs, breaking secret isolation. Use a secret manager/KMS with least privilege and never log secrets.

### Question 8. What risk can H introduce if versions are pinned without ever updating?

**Hint:** Pinning makes builds reproducible, yet holding a vulnerable version too long remains dangerous. Monitor advisories, test, and upgrade regularly via policy.

### Question 9. If compliance mandates PBKDF2-HMAC, should you implement the HMAC loop yourself?

**Hint:** No. Use an approved PBKDF2-HMAC provider/API; verify PRF, iterations, salt, `dkLen`, and exact certification/configuration scope—never infer compliance from the algorithm name alone.

### Question 10. If hashes are made by a great library, yet the app logs passwords to APM, is the system secure?

**Hint:** No. Libraries cannot erase secret copies in logs, traces, or dumps. Protect the entire data flow so plaintext is never captured at the source.

## 26. Self-Check Questions

**1. Does "don't roll your own crypto" mean applications cannot use cryptographic algorithms?**  
No. Use maintained, reviewed APIs and libraries; avoid implementing primitives or protocols yourself unnecessarily.

**2. Is SHA-256 a good password hashing function just because it is a cryptographic hash?**  
No. It is too fast for human-chosen passwords; use a password KDF with a work factor.

**3. Why does `hash(password)` twice normally produce two different encoded strings?**  
Each call generates a fresh random salt. Always verify against the stored verifier rather than comparing two newly generated hashes.

**4. Can one shared salt be used across all accounts?**  
No. Salts must be unique per verifier; high-level libraries normally generate them automatically.

**5. If the encoded verifier indicates Argon2id while the scheme column says bcrypt, what should happen?**  
Fail closed and classify as a conflicting record. Never try both until one matches.

**6. Does a good Argon2id library automatically prevent all KDF DoS attacks?**  
No. The application must enforce cost-metadata bounds, rate limits, concurrency caps, and RAM/CPU budgets.

**7. Should you use a custom `compare_digest` for every password hash?**  
No. Use the Argon2id/bcrypt library's `verify`; `compare_digest` applies when comparing fixed MACs/digests in PBKDF2/scrypt adapters.

**8. If KMS fails to fetch the pepper, can verification skip the pepper?**  
No. Fail closed; never create a downgrade path.

**9. Why must dependencies be both pinned and updated?**  
Pinning ensures reproducible builds; tracking advisories and updating prevents staying stuck on vulnerable releases.

**10. Is automatic rehash on login safe with an unconditional UPDATE that skips version checks?**  
No. Use CAS/transactions so concurrent password changes or resets are never overwritten.

## Core Takeaways

**Don't roll your own crypto means choosing the right library and honoring its full security contract—not merely calling a function with "hash" in its name.** For password storage, use **Argon2id** (or scrypt/bcrypt/PBKDF2 where appropriate), unique CSPRNG salts, benchmarked work factors, explicit formats/versions, and **proper `verify` APIs**. Never write algorithms from scratch, use single-pass SHA-256, invent RNGs, hand-roll constant-time comparisons, or fall back to weak hashes. Protect the application layer with **cost bounds, rate limits, KDF concurrency caps, MFA, session management, pepper/key management, and CAS migrations**. Maintain dependencies, test vectors, fuzzing, benchmarks, and vulnerability response procedures. A strong primitive helps only when **the entire authentication flow** uses it properly.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper, work factors, and migration.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — primitive selection and cryptographic implementation principles.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login, throttling, MFA, and anti-enumeration.
- [OWASP Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html) — dependency governance, provenance, and supply-chain risks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — key/pepper management and secret lifecycles.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id design and parameters.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — memory-hard KDF and `N/r/p`.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 and parameters.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — hash, verify, and `check_needs_rehash` APIs.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC and scrypt.
- [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — MAC/digest comparison reducing timing leaks.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication, memorized secrets, and rate limiting.
