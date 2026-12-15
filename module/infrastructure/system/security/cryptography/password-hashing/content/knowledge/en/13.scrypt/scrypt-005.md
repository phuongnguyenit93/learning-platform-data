# Salt in scrypt

**Salt** is a byte sequence generated uniquely for each password hash creation, then fed alongside the password into the password-based key derivation function. With **scrypt**, a salt ensures two users with the same password still produce different hash outputs, reduces the reuse of precomputed hash tables, and forces an offline attacker to process each salt individually.

The lesson **“Salt in scrypt”** belongs to the **scrypt** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its objective is to understand precisely where salt enters the algorithm, how to generate, store, and verify salts with standard libraries, how salt pairs with computational and memory cost, and key considerations during hash upgrades. It situates scrypt within secure password storage and verification, distinguishes password hashing from general encryption, and compares scrypt with Argon2id, bcrypt, and PBKDF2.

> **Remember:** Salt is **not a secret** and **does not turn a weak password into a strong one**. Its value lies in separating individual hash outputs; scrypt supplies additional computational and memory cost per attempt.

## 1. Why Does scrypt Need a Salt?

Suppose two accounts both use the password `mau-mat-khau`. If a system uses a fast hash without salt, both hashes match and an attacker only has to compute that candidate once:

```text
Account A: SHA256("mau-mat-khau")  -> H
Account B: SHA256("mau-mat-khau")  -> H
                         Both hashes are identical
```

When using scrypt with **distinct salts**, we get:

```text
Account A:
  password = "mau-mat-khau"
  salt     = S_A (random, unique)
  hash     = scrypt(password, S_A, N, r, p, dkLen) -> H_A

Account B:
  password = "mau-mat-khau"
  salt     = S_B (random, unique)
  hash     = scrypt(password, S_B, N, r, p, dkLen) -> H_B

Typically S_A != S_B and H_A != H_B.
```

An attacker with the database still **knows each account's salt**; they can recompute scrypt with a candidate password and that salt. However, precomputed entries for `S_A` cannot directly substitute for computing against `S_B`. This is a critical difference from using one system-wide salt.

### 1.1. What Does Salt Protect Against?

| Threat or Scenario | No Salt / Shared Salt | Unique Random Salt in scrypt |
| --- | --- | --- |
| Two users choose the same password | Can yield identical hashes under matching algorithm and parameters | Generally yields distinct hashes |
| Precomputed hash lookup tables | A single precomputed dataset can be applied across many accounts | Must target a specific salt; impractical to share one table |
| Rainbow tables | Tables built for unsalted formulas can be reused | Those tables do not match directly; building tables for every salt is infeasible over a large salt space |
| Offline password guessing against **one** account | Can test candidates using stolen hash | **Still possible** once salt is known; each guess must run scrypt with matching parameters |
| Easily guessable passwords | Easily guessed early | **Still easily guessed** despite salt |
| Online login attacks | Flood requests at the server | Salt does not replace rate limiting, MFA, or anti-abuse controls |

Salt prevents **cross-record computation reuse** far better than merely enforcing fixed-pattern password length rules. Nevertheless, for a single record with a known salt, an attacker can still run dictionary or prioritized candidate searches. It is **scrypt's memory-hard work factor** that makes each such attempt far costlier in resources than plain SHA-256.

## 2. Where Does Salt Enter scrypt?

scrypt is a password-based key derivation function; its primary inputs are commonly written as:

\[
\operatorname{scrypt}(P,S,N,r,p,dkLen)\longrightarrow DK
\]

Where:

- `P` (*password/passphrase*): input password data, converted to bytes under a consistent policy.
- `S` (*salt*): additional byte sequence, normally randomly generated per hash creation.
- `N`: CPU/memory cost parameter; in common APIs, must be a power of 2 greater than 1.
- `r`: block size parameter, influencing memory usage and workload.
- `p`: parallelization/workload parameter per scrypt's structure.
- `dkLen`: number of output bytes derived (`DK`, *derived key*).

In scrypt's RFC 7914 structure, **salt `S` enters the initial PBKDF2-HMAC-SHA-256 stage**, producing input data for the memory-mixing steps such as `ROMix`; the result is then processed to derive the final output. Never think of scrypt simply as “multiple rounds of SHA-256 plus salt” or “hashing with SHA-256 and appending a salt.”

An important consequence is that **the exact same salt must be supplied** when verifying a password. Even a single-byte difference in the salt generally produces a different output and causes verification to fail.

### 2.1. Salt and Memory Cost Serve Different Roles

**Salt** varies outputs across records; **N/r/p** govern how much work a single derivation performs. For scrypt, core working memory is commonly approximated as:

\[
\text{Memory}\approx128\times N\times r\ \text{bytes}
\]

This is an estimate of the core component, **not exact total process RAM**: implementation details, `p`, overhead, buffers, and concurrency all affect actual consumption.

Illustrative example with `N=2^{14}=16384`, `r=8`:

\[
128\times16384\times8=16\,777\,216\ \text{bytes}\approx16\ \text{MiB}.
\]

Running 20 concurrent hashes under this simple model requires roughly **320 MiB** of core memory alone, before overhead. Increasing `salt` from 16 bytes to 32 bytes **is not equivalent** to raising `N` and does not double core memory.

These numbers are for **explanation**, not an optimal production configuration or fixed security recommendation. Evaluate current guidance, offline guessing resistance, and real infrastructure capacity.

### 2.2. Why Is scrypt Called Memory-Hard?

scrypt uses a mixing structure with a large intermediate buffer; if an adversary tries to reduce RAM for a single guess, they may have to recompute intermediate values and pay additional computation time. This curtails the advantage of scaling massive concurrent attempts on GPUs or ASICs that pack many compute units behind limited memory and bandwidth.

Memory-hard **does not mean** GPUs or ASICs cannot run scrypt. Specialized hardware can still be built to satisfy memory demands, and efficiency depends on hardware, `N/r/p` settings, bandwidth, power cost, and parallelism. Salt solves **shared precomputed tables**; memory hardness addresses **per-guess resource cost**.

## 3. Generating Salts Properly for scrypt

### 3.1. Using a CSPRNG

When hashing a password initially (registration, reset, or password change), the application must generate a **fresh** salt using a cryptographically secure pseudorandom number generator (*CSPRNG*). A length of **16 bytes = 128 bits** is a common practical choice for salts; use a size aligned with your library and policy, and do not assume longer salts add entropy to the password itself.

An independently generated 128-bit random salt spans a massive value space, making accidental collisions across typical account counts vanishingly unlikely. A fresh salt should be generated **every time a new hash is created**, even when the same user re-hashes an existing password.

Python illustration for salt generation:

```python
import secrets

salt = secrets.token_bytes(16)  # 16 bytes of fresh salt; not a password
assert len(salt) == 16
```

**Never use** any of the following in place of a CSPRNG:

- A fixed global salt shared across all accounts, e.g., `"system-salt-2026"`.
- Email, username, user ID, or date of birth directly as the salt.
- Timestamps, sequential database IDs, or hostnames, as they are predictable and/or can collide.
- `random.random()` or non-cryptographic pseudorandom number generators.
- A salt copied from one account and reused when hashing another account.

**Salts do not have to be secret.** Salts can and generally should be stored alongside the hash; keeping salts secret is not a primary defense. What requires strict confidentiality are **plaintext passwords**, additional secret keys (if any), and access to the database/hash store itself.

### 3.2. Storing Salt as Raw Bytes or Base64/Hex?

A CSPRNG salt consists of **arbitrary bytes** that may contain non-printable characters. In a database, it can be stored in a binary column or encoded as Base64/hex for safe text representation. Both Base64 and hex are **encoding formats**, not security encryption.

| Representation | Advantage | What to Remember |
| --- | --- | --- |
| Binary (`BLOB`/`BYTEA`) | Preserves exact bytes without text conversion | DB/driver must handle binary types properly |
| Base64 | More compact than hex for the same data | Decode accurately before passing into scrypt |
| Hex | Easy to inspect in tooling, simple implementation | Uses two characters per byte |

Inconsistent Base64 representations can cause confusion, so always define **one consistent storage format**, validate strictly, and never transform salts like user text. When using Base64, the `salt_b64` string must be **decoded back to its original bytes** before calling the API.

## 4. Hashing, Storing, and Verifying with Python Libraries

Python provides `hashlib.scrypt` to derive output bytes, yet unlike some high-level password-hashing APIs, it **does not automatically generate salts** and **does not format a self-contained record string with parameters**. The application must carefully store records containing the algorithm, format/version, `N`, `r`, `p`, salt, and digest.

> **Example Scope:** The code below illustrates API usage and salt checks in a **learning environment**, not a complete production authentication module. `N=2^{14},r=8,p=1` is chosen only so the example runs quickly; production policy must follow current security guidance and infrastructure benchmarks. The example accepts only **one permitted parameter set** to avoid executing arbitrary record costs, so it does not demonstrate full legacy hash verification.

### 4.1. Creating a Record with Full Parameters and Salt

```python
import base64
import hashlib
import hmac
import secrets


# ILLUSTRATIVE POLICY ONLY; replace with reviewed/benchmarked values.
N = 1 << 14
R = 8
P = 1
DK_LEN = 32
SALT_LEN = 16
MAXMEM = 64 * 1024 * 1024  # API resource limit, not cryptographic cost


def encode_b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def derive(password: str, salt: bytes) -> bytes:
    # Always encode passwords under one consistent byte policy.
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=N,
        r=R,
        p=P,
        dklen=DK_LEN,
        maxmem=MAXMEM,
    )


def create_password_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(SALT_LEN)  # fresh salt on EVERY hash creation
    digest = derive(password, salt)
    return {
        "algorithm": "scrypt",
        "format_version": 1,
        "n": N,
        "r": R,
        "p": P,
        "dklen": DK_LEN,
        "salt_b64": encode_b64(salt),
        "hash_b64": encode_b64(digest),
    }
```

The returned record stores **both parameters and salt**, because storing `hash_b64` alone makes verifying logins impossible. In real applications, use a versioned data format with a tested schema; **do not treat this dictionary as a cross-platform standard**. Choosing a maintained library or wrapper with a high-level password-hashing interface and stable format significantly reduces integration errors.

### 4.2. Verifying with the Stored Salt

```python
def verify_password_record(password: str, record: dict[str, object]) -> bool:
    try:
        if record.get("algorithm") != "scrypt":
            return False
        if record.get("format_version") != 1:
            return False

        # Example allows ONLY the approved policy.
        # Production requires an allowlist/bounds for valid legacy configs.
        if any(type(record.get(key)) is not int for key in ("n", "r", "p", "dklen")):
            return False
        if (record["n"], record["r"], record["p"], record["dklen"]) != (
            N, R, P, DK_LEN
        ):
            return False

        salt_text = record["salt_b64"]
        hash_text = record["hash_b64"]
        if not isinstance(salt_text, str) or not isinstance(hash_text, str):
            return False
        if len(salt_text) > 128 or len(hash_text) > 256:
            return False  # avoid decoding oversized payloads in example

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(hash_text, validate=True)
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False

        # DO NOT generate a new salt during verification.
        candidate = derive(password, salt)
        return hmac.compare_digest(candidate, expected)
    except (KeyError, ValueError, TypeError, OverflowError, MemoryError):
        # In production services, log safe error codes to detect corrupt records.
        # Never log passwords or record contents.
        return False
```

**Why use `hmac.compare_digest`?** When comparing two digests, using an appropriate comparison API avoids introducing observable timing differences that naive manual comparisons can leak. It is an extra defensive layer, not a substitute for anti-guessing controls. The example verifies both digest lengths before comparing.

**Why restrict parameters?** A corrupted or tampered hash record with an enormous `N` can force excessive RAM allocation. Production must protect data integrity, validate schemas, enforce resource caps, and **explicitly support** legacy policies still permitted for verification. The example function rejects everything outside the current profile for simplicity, so it cannot directly verify records with different `N/r/p` during rehashing.

### 4.3. Verifying Key Properties

```python
example_password = "only-a-classroom-example-do-not-use"

record_a = create_password_record(example_password)
record_b = create_password_record(example_password)

assert record_a["salt_b64"] != record_b["salt_b64"]
assert record_a["hash_b64"] != record_b["hash_b64"]

assert verify_password_record(example_password, record_a)
assert verify_password_record(example_password, record_b)
assert not verify_password_record("different-password", record_a)

changed_salt = dict(record_a)
changed_salt["salt_b64"] = record_b["salt_b64"]
assert not verify_password_record(example_password, changed_salt)
```

Two records for the same password having different salts and different hashes is **expected behavior**. When record A's salt is replaced with record B's salt while keeping record A's hash, verification fails because scrypt no longer receives the exact input used to produce hash A.

This only verifies API behavior, not cryptographic security or benchmark performance. Never run these exercises with real account passwords, and never log hash records to telemetry or logs because they remain valuable for offline attacks if leaked.

## 5. Using scrypt in Node.js

In Node.js, `node:crypto` provides `randomBytes` and `scrypt`. The standard `scrypt` function uses a callback-based asynchronous interface; `promisify` can be used to await results. The following example focuses on salt generation and preserving parameters for storage:

```javascript
const { randomBytes, scrypt } = require("node:crypto");
const { promisify } = require("node:util");

const scryptAsync = promisify(scrypt);

// Illustrative values only; review/benchmark before production use.
const parameters = {
  N: 1 << 14,
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024,
};

async function createPasswordRecord(password) {
  const salt = randomBytes(16);
  const digest = await scryptAsync(password, salt, 32, parameters);
  return {
    algorithm: "scrypt",
    formatVersion: 1,
    n: parameters.N,
    r: parameters.r,
    p: parameters.p,
    dklen: digest.length,
    saltBase64: salt.toString("base64"),
    hashBase64: digest.toString("base64"),
  };
}

// Verification must read saltBase64 and n/r/p from the stored record,
// validate them against an allowlist, re-derive, and compare digests safely.
// Never call randomBytes() to generate a new salt during verification.
```

Parameter names and default bounds can differ across libraries or runtime versions. `maxmem` is a **resource limit on the library call**, not a substitute for `N`, `r`, or `p`, and should not be used to infer attack cost.

In real Node.js deployments, use a comparison API with appropriate safety properties (e.g., `timingSafeEqual` after length validation), guard against input errors, and establish a versioned storage format. Never assume a scrypt string produced by framework A automatically works with framework B merely because both say `scrypt`.

## 6. Why Must You Not Generate a New Salt on Login?

This is a common integration mistake when developers remember “salt must be random” without understanding the data lifecycle.

```text
ON HASH CREATION:
  password + NEW_salt -> scrypt -> hash
  store: algorithm | N | r | p | salt | hash

ON VERIFICATION:
  submitted_password + STORED_salt -> scrypt -> candidate
  compare candidate with STORED_hash

INCORRECT:
  submitted_password + NEW_salt -> scrypt -> different_candidate
  compare with STORED_hash => always fails in practice
```

Each fresh salt yields a distinct derivation. Therefore, **registration, password change, password reset, and rehashing** are the moments to generate a new salt; **password verification** must reuse the salt stored with that hash. When upgrading policy, verify first with legacy parameters, then rehash with a fresh salt once verified.

Never replace a record's salt in the database while leaving the digest unchanged: this corrupts consistency and locks the user out even with the right password.

## 7. Salt and Rainbow Tables: The Cost of Reusing Computation

**Rainbow tables** are precomputed hash/reduction chains trading precomputation effort for storage space. If many accounts share an unsalted hashing formula, a prebuilt table can be reused to recover candidate passwords.

With sufficiently large, independent salts, a table computed for `scrypt(password, S_A, ...)` cannot be applied directly to `scrypt(password, S_B, ...)`. Covering every possible salt value requires an infeasible amount of precomputation when salts are drawn randomly from a large space.

| Illustrative Assumption | Unsalted Accounts | Accounts with Unique Random Salts |
| --- | --- | --- |
| 1,000,000 candidate passwords, 1,000 accounts | Can precompute the same formula once and look up across many records | Testing **all** one million candidates against **all** 1,000 distinct salts can require roughly one billion separate derivations |
| Two users choose the same password | Identical hashes if algorithm and parameters match | Hashes generally differ; cannot deduce matching passwords by string comparison |
| One account's password is cracked | Matching hashes in other records are immediately exposed | Does not automatically reveal whether other accounts share that password |

These figures are **not crack-time forecasts**: an attacker may target a single account, prioritize common candidates, or stop early. Even though salts eliminate shared precomputed tables, guessing a weak password can still succeed; thus you need **unique salts**, **scrypt with proper cost parameters**, and **unpredictable input secrets**.

## 8. How Do Salt, Pepper, and Encryption Differ?

| Component | Must Be Secret? | Role in Password Storage |
| --- | --- | --- |
| **Password/passphrase** | Yes | Secret known by the user or generated by a password manager; should be unpredictable |
| **Salt** | No | Differentiates hash creations, defeating shared precomputed lookups |
| **scrypt cost `N/r/p`** | No | Controls computational and memory work per candidate |
| **Pepper** (if used) | Yes | Additional secret kept outside the DB under an evaluated design; does not replace salt |
| **Hash/digest** | Not plaintext, but access must be protected | Verification proof; if stolen, attackers can guess offline |
| **Encryption key** | Yes | Used to decrypt recoverable data; does not replace password hashing |

**Password hashing is not general encryption.** For website authentication, the system needs to `verify` submitted passwords; it never needs to decrypt digests back into plaintext. For password vaults that must autofill service passwords, authenticated encryption and dedicated key management are required. scrypt can also serve as a KDF to derive encryption keys in an appropriate design, but **key derivation alone does not supply encryption, nonces, integrity, or key lifecycle management**.

A pepper must not be ad-hoc concatenated into password/salt strings using a homemade formula. It must be managed as a secret with lifecycle controls, rotation policy, and loss/exposure impact analysis, while still maintaining an independent salt per hash.

## 9. Upgrading scrypt Hashes and Salts During Migration

Over time, hardware and attack capabilities advance; an `N/r/p` profile that once sufficed can become too cheap. Applications must store enough metadata to identify each record's policy and regenerate hashes when needed.

### 9.1. A Safe Rehashing Workflow

```text
1. Read stored record: algorithm, version, N/r/p, salt, hash.
2. Validate format and verify parameters fall within permitted limits.
3. Compute scrypt from submitted password using STORED salt and parameters.
4. Compare outputs using an appropriate comparison API.
5. If mismatch: do not generate a replacement hash; do not issue a session.
6. If match and policy is legacy:
      generate a NEW salt via CSPRNG
      compute a NEW hash using current N/r/p policy
      update DB conditionally to avoid overwriting concurrent changes
7. Proceed with account checks, MFA, and session issuance per policy.
```

**Conditional update** (*compare-and-swap*) means writing the new hash only if the current database record still equals the record read and verified. If the user changed their password in a parallel request before rehashing completed, never overwrite the new password's hash with a hash of the old password.

Pseudocode example:

```text
old_record = db.read_password_record(account_id)
verified = verify_using_approved_legacy_policy(input_password, old_record)

if verified:
    if record_needs_upgrade(old_record):
        new_record = hash_with_current_scrypt_policy(input_password)
        db.replace_password_record_if_unchanged(
            account_id,
            expected=old_record,
            replacement=new_record,
        )
    continue_login_checks_and_mfa()
else:
    deny_with_generic_message()
```

`verify_using_approved_legacy_policy` must enforce valid formats and **approved** legacy parameters; never accept huge `N` values from corrupted records to trigger unbounded RAM allocations. The Python example in section 4 supported one policy for simplicity; migration systems should explicitly separate legacy policies, restrict allowed algorithms, and test thoroughly.

### 9.2. Migrating from Other Algorithms

- **Argon2id:** if adopting it as the new target policy, verify legacy scrypt hashes with a proper scrypt library; upon success, create a new Argon2id hash with a fresh salt.
- **bcrypt:** legacy hashes have their own encoding format and input limits; you cannot swap a bcrypt prefix for scrypt or vice versa.
- **PBKDF2:** verify using the stored record's PRF, iteration count, and salt; only then create a new hash when permitted.
- **Fast/unsalted hashes:** assess risk and require password resets. You cannot transform a legacy hash into an equivalent strong hash of the original password merely by relabeling, appending a salt, or re-hashing the old hash string.

Never alter **only** `salt` or `N` in a stored record while keeping the digest intact. Both values are inputs to the digest calculation, so the altered metadata will no longer verify. Nor do leaked legacy hashes vanish simply because the live database is rehashed; incident response must address the exposed copy.

## 10. Login Controls for Operating scrypt Safely

Memory-hard scrypt raises offline cracking cost but imposes real cost on your servers. Deployers must enforce:

1. **Multi-signal rate limiting** by account, request source, and behavior to curb online attacks; enforce concurrency caps on RAM-heavy verifications.
2. **Reasonable input size limits** to reject requests carrying huge passwords before consuming resources; never silently truncate passwords.
3. **Consistent byte/Unicode rules:** explicitly decide encoding, normalization (or lack thereof), and whitespace preservation; registration and verification must use identical policies.
4. **Generic error responses:** never reveal whether an account exists via distinct messages. If performing a dummy KDF for nonexistent accounts to reduce timing differences, include its RAM cost in capacity planning to prevent resource exhaustion abuse.
5. **Never log secrets:** strip plaintext passwords, hashes, tokens, and peppers from request logs, APM/tracing, exceptions, crash dumps, and debug exports.
6. **Protect databases and backups:** enforce access controls and manage hash copies; although salts are not secret, leaked hash tables enable offline guessing.
7. **Monitor costs:** benchmark p50/p95/p99 latency, CPU, RAM/peak RSS, throughput, OOM errors, and concurrent verification jobs in production-like environments.
8. **Review regularly:** libraries and parameters age; plan hash upgrades rather than assuming one configuration stays safe indefinitely.

Never resolve load bottlenecks by automatically creating **weaker hashes** for users registering during peak hours. Control request admission, resources, and scaling capacity instead of unpredictably weakening password storage policy.

## 11. Misconceptions to Eliminate

| Statement | True or False? | Explanation |
| --- | --- | --- |
| “scrypt is only secure if the salt is kept hidden.” | **False** | Salt is stored alongside the hash; security relies on salt uniqueness and KDF cost |
| “The same password must yield the same hash for easy verification.” | **False** | Unique salts yield distinct hashes; verify using the stored salt |
| “On login, generate a fresh salt for extra security.” | **False** | Changing the salt prevents matching the stored hash |
| “A 128-bit salt adds 128 bits of entropy to the password.” | **False** | Password entropy comes from how the password is chosen, not the public salt |
| “With salted scrypt, a common password cannot be cracked.” | **False** | Salt does not prevent guessing common candidates; `N/r/p` makes each guess costlier |
| “maxmem=64 MiB means scrypt is using 64 MiB of cost.” | **False** | `maxmem` is a library resource limit; working memory is determined by parameters and implementation |
| “Storing just the scrypt digest is sufficient.” | **False** | You need salt, `N/r/p`, `dkLen`, and format/algorithm metadata to verify and upgrade |
| “One 256-bit random salt fixed system-wide is fine.” | **False** | Shared salts eliminate isolation and allow computation reuse across accounts |
| “Doubling salt length makes scrypt twice as slow.” | **False** | No such cost doubling exists; adjust work factors using the proper parameters |

## 12. Applied Exercises

### Scenario A: Two Users with the Same Password

A system uses `scrypt(P,S,N,r,p,dkLen)` with identical `N/r/p`. Two users pick the same password, but each gets a distinct 16-byte salt.

**Question:** should two different hashes be treated as a library bug?

**Explanation:** No. That is the expected outcome when salts differ. Each hash must be verified with the exact salt used when it was created.

### Scenario B: Memory Budget Calculation

For illustration, a service uses `N=2^{15}`, `r=8`. Estimate core working memory for one scrypt call and for 12 concurrent calls, ignoring `p` and implementation overhead.

**Explanation:**

\[
128\times32768\times8=33\,554\,432\ \text{bytes}=32\ \text{MiB/hash}.
\]

For 12 concurrent calls: `12 × 32 MiB = 384 MiB`. This is a core estimate, not total actual RAM; benchmark and bound concurrent tasks to avoid OOM.

### Scenario C: Passing Base64 Salt Improperly

An application stores the salt in Base64, but during verification passes **the ASCII bytes of the Base64 string** directly into scrypt instead of decoding the Base64 first.

**Explanation:** scrypt receives a different byte sequence than the original salt, so verification fails. Define the storage format clearly and decode consistently; Base64 is not a security layer.

### Scenario D: Editing Parameters Directly in the DB

A team updates `N=16384` to `N=32768` in legacy records while keeping the old salt and digest, hoping to raise cost without waiting for users to log in.

**Explanation:** Invalid; old digests were derived with the original `N`. You must verify with the old parameter set first, and once the password is confirmed correct, generate a new hash with a fresh salt and new parameters — or perform a secure reset.

### Scenario E: Attacker Has a Database Copy

An engineer proposes enabling only CAPTCHA and rate limiting because hashes are already salted, claiming `N/r/p` tuning is unnecessary.

**Explanation:** CAPTCHA and rate limiting curb **online** guessing, whereas an adversary with a database copy tests candidates **offline**. Salt blocks shared precomputed tables; properly tuned scrypt makes each attempt expensive. Both are necessary.

### Design and Code Review Checklist

- [ ] A fresh salt is generated via CSPRNG for **every hash creation**, meeting at least policy/library length requirements.
- [ ] No shared salts; emails, usernames, or timestamps are never used directly as salts.
- [ ] Salt is stored accurately (binary/Base64/hex) alongside algorithm, version, `N/r/p`, `dkLen`, and hash.
- [ ] Verification always uses the **stored record's** salt and parameters, never generating a new salt.
- [ ] Record parameters are validated against a schema/allowlist and resource bounds; corrupted data is never trusted.
- [ ] Digests are compared with a timing-safe API such as `hmac.compare_digest`, not custom variable-time comparisons.
- [ ] Salt, pepper, work factors, and encryption keys are clearly distinguished; plain SHA-256 is never used for password hashing.
- [ ] scrypt parameters are benchmarked under concurrent load on production-like hardware, measuring RAM and OOM behavior.
- [ ] Policy covers verifying permitted legacy hashes, rehashing with a fresh salt upon verification, and conditional DB updates.
- [ ] Passwords, hashes, tokens, and peppers are never exposed in logs, debug output, tracing, or unprotected backups.

**Conclusion:** salt in scrypt is a public input that **must be freshly generated and virtually unique for every hash creation**. Salt prevents detecting identical passwords and reusing precomputed results, while `N/r/p` and the memory-hard structure determine the cost of each guess. A secure system stores complete salt/metadata, verifies with stored values, enforces resource bounds, upgrades hashes when valid passwords are available, and layers anti-abuse protections across the entire authentication flow.