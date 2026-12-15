# PBKDF2-HMAC-SHA512: Key Derivation and Safe Password Storage

## 1. What Is PBKDF2-HMAC-SHA512?

**PBKDF2** (*Password-Based Key Derivation Function 2*) is a password-based key derivation function that pairs a **PRF** (*pseudorandom function*) with many iterations to make each password guess take more time. In **PBKDF2-HMAC-SHA512**, the chosen PRF is **HMAC using SHA-512**.

Unlike calling `SHA512(password)` once, PBKDF2 applies HMAC across many rounds using a **salt** and an **iteration count** to produce an output of specified length. The result can serve as a **password verifier**, or in certain protocols to derive key material from a passphrase. PBKDF2 offers no decryption operation to recover passwords.

The lesson **"PBKDF2-HMAC-SHA512"** belongs to the **PBKDF2** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. The module covers storing and verifying passwords safely against offline guessing, distinguishing password hashing from conventional encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login-flow defense. PBKDF2-HMAC-SHA512 is worth understanding thoroughly because it appears in many applications requiring standards compliance or compatibility with existing systems.

After this lesson, you will be able to:

- Distinguish **SHA-512**, **HMAC-SHA512**, and **PBKDF2-HMAC-SHA512** by goal and mechanism.
- Explain the roles of password, salt, iteration count, PRF, and derived key length.
- Understand how chained HMAC blocks and XOR compose the PBKDF2 output.
- Create and verify password hashes using Python's `hashlib.pbkdf2_hmac` without breaking the salt lifecycle.
- Identify limitations against offline guessing hardware, benchmark parameters, and perform hash upgrades.

## 2. Three Easily Confused Concepts

| Mechanism | Typical inputs | Purpose | Used directly for password storage? |
| --- | --- | --- | --- |
| **SHA-512** | Arbitrary byte message | Fast cryptographic hash producing a 512-bit digest. | **No**: fast and lacks a password-oriented work factor. |
| **HMAC-SHA512** | Secret key and message | Message authentication using a shared key; acts as a PRF inside many constructions. | **Do not use standalone** as a general password-hashing solution. |
| **PBKDF2-HMAC-SHA512** | Password, salt, iteration count, output length | Derives bytes from a password with tunable computational cost. | **Yes**, when configured with proper parameters and storage/verification processes. |

The label `HMAC-SHA512` does not mean encrypting a password with SHA-512. HMAC is a construction using a hash and a key to produce an authentication tag, whereas PBKDF2 uses HMAC as a repeated PRF. The output is derived bytes, not ciphertext that can be decrypted with a "hash secret key."

What matters for password hashing is **how expensive each guess is**. A long 512-bit code does not make `123456` hard to guess: an adversary can try that exact string on their very first guess. PBKDF2 increases guessing cost via the iteration count, rather than adding inherent entropy to the password.

## 3. How Does PBKDF2-HMAC-SHA512 Compute?

PBKDF2 is specified in PKCS #5 / RFC 8018. Let:

- `P`: password represented as bytes, acting as the HMAC key in the PRF step.
- `S`: salt as bytes.
- `c`: positive integer iteration count.
- `dkLen`: number of output bytes to derive.
- `PRF = HMAC-SHA512`: each PRF invocation yields `hLen = 64` bytes.

To compute output block `i` (1-indexed), PBKDF2 calculates:

\[
U_1=\operatorname{PRF}(P,S\mathbin{\|\|}\operatorname{INT}_{32,\mathrm{BE}}(i))
\]

\[
U_j=\operatorname{PRF}(P,U_{j-1}),\quad 2\le j\le c
\]

\[
T_i=U_1\oplus U_2\oplus\cdots\oplus U_c.
\]

Here `||` is byte concatenation, `INT32_BE(i)` is the 32-bit *big-endian* representation of the block index, and `⊕` is bitwise XOR. The `T_i` blocks are concatenated; the system takes the first `dkLen` bytes as the derived key/value.

```text
Password P + salt S + round count c + dkLen
                       |
                       v
         U1 = HMAC-SHA512(P, S || INT32_BE(i))
                       |
         U2 = HMAC-SHA512(P, U1)
                       |
                     ...
                       |
         Uc = HMAC-SHA512(P, U(c-1))
                       |
              T_i = U1 XOR ... XOR Uc
                       |
          Concatenate T1, T2, ... and truncate to dkLen bytes
```

The diagram describes **a single block `i`**; PBKDF2 computes multiple blocks if an output longer than 64 bytes is requested. This is conceptual knowledge to understand the algorithm, **not advice to hand-roll HMAC/XOR in applications**. Standard APIs handle block concatenation, byte ordering, and edge cases.

### Why Does the Iteration Count Matter?

Holding password, salt, PRF, output length, and environment constant, raising `c` from 200,000 to 400,000 typically roughly doubles the HMAC work for one block. Both the verifying server and an offline attacker must pay this cost.

However, an adversary can run many guesses across multiple cores and devices. You cannot take **one verification time on a laptop** and extrapolate the maximum guessing speed of a GPU or attacking cluster.

### SHA-512 Produces 64 Bytes, Yet dkLen Can Be 32 Bytes

One HMAC-SHA512 PRF call returns 64 bytes. PBKDF2 does not require the password verifier output itself to be 64 bytes long:

| `dkLen` | Number of `T_i` blocks needed with HMAC-SHA512 | Key point |
| ---: | ---: | --- |
| 32 bytes | 1 | Uses the first 32 bytes of the derived sequence. |
| 64 bytes | 1 | Uses one full `T_1` block. |
| 65 bytes | 2 | Must compute `T_1` and part of `T_2`; HMAC cost jumps significantly compared to 64 bytes. |

The block count is `ceil(dkLen / 64)` when the PRF is HMAC-SHA512. **Digest length does not equal password entropy**: raising `dkLen` from 32 to 64 bytes does not give a user-chosen password 256 extra bits of secret strength. For password verifiers, 32 or 64 bytes are examples you may encounter; the system must select and store the length under a consistent format.

## 4. Required Parameters and Storage

| Component | Role | Notes when using PBKDF2-HMAC-SHA512 |
| --- | --- | --- |
| **Password (P)** | User-supplied secret. | Must convert string to bytes identically at creation and verification; never log. |
| **Salt (S)** | Unique random data per hash. | Generated fresh via CSPRNG on creation; stored with record; old salt reused on verify. |
| **PRF** | `HMAC-SHA512` | Algorithm must be stored/known explicitly; cannot switch SHA-256 to SHA-512 and expect matches. |
| **Iteration count (c)** | Work factor, PRF rounds. | Chosen via current guidance and benchmarks; stored in record; bound values read from data. |
| **dkLen** | Output length in bytes. | Stored or fixed by a versioned format; do not confuse with entropy. |
| **Derived hash** | Derived result for verification. | Stored as bytes or Base64; not a decryptable password. |
| **Record version** | How metadata is parsed, including supported profiles. | Needed for checking legacy hashes and migrating parameters later. |

Example **illustrative** application record:

```text
scheme:      pbkdf2-hmac-sha512
profile:     v2
iterations:  350000
salt_b64:    <base64-of-16-random-bytes>
dklen:       32
digest_b64:  <base64-of-derived-32-bytes>
```

Values inside `<...>` are placeholders, **not valid hashes**. `350000` illustrates metadata storage, **not a fixed production recommendation**. Standards, hardware, and configuration guidance change over time, requiring periodic review and benchmarking.

### Is a Salt a Secret?

**No.** Salts must be random and unique per hash, yet can be stored publicly next to the derived value. Salts prevent two users with the same password from producing identical results and curb precomputed tables across accounts. When the authentication table leaks, an adversary learns both the salt and digest and can test candidates with the same `c`.

A **pepper** can add a service-managed secret under an evaluated design, but a pepper is not a salt and must not be concatenated ad-hoc into passwords. Peppers need key management/recovery/rotation mechanisms because losing the pepper can make verifying existing records impossible.

## 5. How to Choose the Iteration Count

In PBKDF2-HMAC-SHA512, iteration count `c` raises HMAC work roughly linearly when other factors stay constant. It is a **compute cost** parameter, unlike large RAM allocations such as Argon2id's `m` or scrypt's `N,r`.

To choose an appropriate `c`:

1. Consult maintained security references such as the **OWASP Password Storage Cheat Sheet**, compliance mandates, and current library guidance; never treat one round threshold as permanent.
2. Benchmark on production-representative servers using the **HMAC-SHA512** PRF, actual `dkLen`, and real parameters.
3. Measure hash creation time, single verification time, and p50/p95/p99 latency under concurrent verifications.
4. Inspect CPU usage, throughput, queue depth, wait times, and the impact of failed logins.
5. Pick an iteration count that raises offline guessing cost while staying within operational budgets; record the review date and upgrade plan.

**Higher iterations are not always safer in practice** if they let spoofed login traffic saturate login endpoint CPU. Combine rate limiting and concurrent verification caps to avoid creating a self-inflicted denial-of-service risk.

### Example Relationship Between Rounds and Cost

If one computation at `c=200000` on a **hypothetical machine config** takes time `T`, raising it to `c=400000` may take close to `2T`, though exact proportionality should not be assumed under all conditions.

You cannot infer "a GPU can only test `1/T` passwords per second"; adversaries can parallelize across many processing units, exploit HMAC optimizations, and add hardware. Checking password unpredictability remains essential: weak passwords can be discovered in a handful of attempts even when each attempt is expensive.

## 6. Practice: Creating and Verifying in Python

Python provides the `hashlib.pbkdf2_hmac` API. The library handles all HMAC rounds and XORs per the specification; the application must ensure CSPRNG salt generation, complete metadata storage, and parameter validation before execution.

This example is purely educational, not a full authentication system. Profiles `v1` and `v2` demonstrate accepting old hashes when upgrading work factors; **the iteration numbers are not production recommendations**.

```python
import base64
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha512"
PROFILES = {
    "v1": {"iterations": 200_000, "dklen": 32, "salt_len": 16},
    "v2": {"iterations": 350_000, "dklen": 32, "salt_len": 16},
}
CURRENT_PROFILE = "v2"


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def derive(password: str, salt: bytes, iterations: int, dklen: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha512",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=dklen,
    )


def create_password_record(password: str) -> dict:
    profile = PROFILES[CURRENT_PROFILE]
    salt = secrets.token_bytes(profile["salt_len"])
    derived = derive(password, salt, profile["iterations"], profile["dklen"])
    return {
        "scheme": SCHEME,
        "profile": CURRENT_PROFILE,
        "iterations": profile["iterations"],
        "dklen": profile["dklen"],
        "salt_b64": b64encode(salt),
        "digest_b64": b64encode(derived),
    }


def verify_password_record(password: str, record: dict) -> bool:
    # Accept only allowlisted profiles to limit DoS risk.
    if not isinstance(record, dict) or record.get("scheme") != SCHEME:
        return False
    profile = PROFILES.get(record.get("profile"))
    if profile is None:
        return False

    # Do not trust parameters from the DB if tampered or corrupted.
    if (
        type(record.get("iterations")) is not int
        or type(record.get("dklen")) is not int
        or record["iterations"] != profile["iterations"]
        or record["dklen"] != profile["dklen"]
    ):
        return False

    try:
        salt = b64decode(record["salt_b64"])
        expected = b64decode(record["digest_b64"])
        if len(salt) != profile["salt_len"] or len(expected) != profile["dklen"]:
            return False
        actual = derive(password, salt, profile["iterations"], profile["dklen"])
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError):
        # Production apps should record internal data errors separately,
        # without exposing details or logging passwords.
        return False


example = create_password_record("demo-only-not-a-real-password")
assert verify_password_record("demo-only-not-a-real-password", example)
assert not verify_password_record("wrong-demo-password", example)
```

Key takeaways:

- `secrets.token_bytes(16)` creates a **fresh salt** from a cryptographic random source every time a record is created.
- `hashlib.pbkdf2_hmac("sha512", ...)` selects the HMAC-SHA512 PRF explicitly.
- Passwords convert to UTF-8 **consistently** between creation and verification. Avoid altering Unicode normalization rules or truncating passwords between stages.
- Salt, iteration count, `dklen`, and scheme name are stored with the digest. The verify function reuses the **stored old salt** rather than generating a new salt.
- `hmac.compare_digest` compares bytes in a way that reduces timing leakage; it does not fix data-management flaws, missing rate limits, or broken access control.
- The example accepts only approved profiles. When adding a new profile, keep verifying approved legacy profiles during the migration window.

In Python, `str` and `bytes` objects may remain in memory until the runtime reclaims them; never promise complete RAM erasure simply by reassigning a variable. Limit secret lifetimes, keep them out of logs/telemetry, and use TLS when transmitting passwords.

### Why Not Hash Again With a New Salt and Compare Records?

```text
CORRECT:
  stored_record -> read old salt, PRF, iterations, dklen
  entered password -> PBKDF2-HMAC-SHA512 using old config
  compare_digest against stored digest

WRONG:
  entered password -> generate new salt -> create new record
  compare entire new record against old record
```

With different random salts, the same password normally produces different digests. That behavior is intended when creating hashes, **not** for verifying existing passwords.

## 7. Benchmarking HMAC-SHA512 Iterations

Password hashing latency depends on hardware, HMAC library, process configuration, and load. The example below merely shows how to **measure using dummy data**; never use real user passwords and never run heavy load benchmarks against production services.

```python
from statistics import median
from time import perf_counter
import hashlib
import secrets

demo_password = secrets.token_bytes(24)
demo_salt = secrets.token_bytes(16)

for iterations in (200_000, 350_000):
    samples_ms = []
    for _ in range(8):
        started = perf_counter()
        hashlib.pbkdf2_hmac(
            "sha512",
            demo_password,
            demo_salt,
            iterations,
            dklen=32,
        )
        samples_ms.append((perf_counter() - started) * 1_000)
    print(iterations, "median_ms", round(median(samples_ms), 1))
```

This code does not measure p95/p99 under load and does not model an adversary's throughput limits. In production, also track concurrent verifications, peak CPU, queue latency, and rate-limit errors. A configuration that feels "good" on a developer laptop can differ substantially on actual verification servers.

**Key characteristic to remember:** PBKDF2-HMAC-SHA512 mainly increases **CPU** cost, without imposing a large working-memory footprint like Argon2id/scrypt's memory cost. Adversaries with accelerated hardware can still test many candidates in parallel. When infrastructure permits, consider Argon2id; in environments requiring PBKDF2, pick appropriate iteration counts and layer defenses.

## 8. Comparing With PBKDF2-HMAC-SHA256 and Other KDFs

| Mechanism | Primary PRF/cost | Memory | Practical notes |
| --- | --- | --- | --- |
| **PBKDF2-HMAC-SHA512** | HMAC-SHA512 iterated `c` rounds per 64-byte block. | Relatively small. | Fits certain compatibility/compliance environments; benchmark iteration count. |
| **PBKDF2-HMAC-SHA256** | HMAC-SHA256 iterated `c` rounds per 32-byte block. | Relatively small. | Never swap SHA256 for SHA512 when verifying old hashes. |
| **Argon2id** | Memory cost `m`, time cost `t`, parallelism `p`. | Memory-hard. | Usually preferred for new systems when libraries and infrastructure support it. |
| **scrypt** | `N,r,p`, with substantial memory demands. | Memory-hard. | Suitable option depending on infrastructure and compatibility constraints. |
| **bcrypt** | `cost` scales compute work roughly exponentially. | Lacks large memory parameters like Argon2id/scrypt. | Common in legacy systems; many implementations process only the first 72 password bytes. |
| **Standalone SHA-512** | Single fast hash, no work factor. | Small. | **Never use directly** to store passwords. |

HMAC-SHA512 produces a longer digest than HMAC-SHA256, but that does not make it "twice as strong" when deriving from human-chosen passwords. On some 64-bit systems, SHA-512 operations may have favorable performance; on other hardware, that relationship can shift. PBKDF2-HMAC-SHA512 and PBKDF2-HMAC-SHA256 configurations **cannot be compared by iteration count alone**, because the PRF, implementation speed, block count, and hardware acceleration differ.

### When Should You Use PBKDF2-HMAC-SHA512?

- A legacy system already uses this exact scheme, holds full metadata, and must keep verifying reliably.
- Protocols, libraries, or compliance mandates specify or permit PBKDF2 with HMAC-SHA512.
- Infrastructure does not yet support a suitable memory-hard alternative and risk against attacker hardware has been weighed.

**PBKDF2 appearing in a standard does not automatically certify an entire application for FIPS or any compliance framework.** Compliance also depends on validated cryptographic modules, environment, configuration, and operational procedures. For greenfield systems, Argon2id is typically worth considering first unless other constraints apply.

## 9. Upgrading PBKDF2-HMAC-SHA512 When Legacy Iterations Are Too Low

An iteration count appropriate at account creation time may no longer meet desired protection levels years later. Systems should store version or parameter info per record and plan to **rehash after verifying a valid password**.

```mermaid
flowchart TD
    A["User enters password"] --> B["Read PBKDF2 record with scheme, salt, iterations"]
    B --> C["Check old profile is supported and within resource limits"]
    C --> D["Verify with old PRF, salt, iterations, dklen"]
    D --> E{"Password correct?"}
    E -- "No" --> F["Reject, return generic error, and throttle attempts"]
    E -- "Yes" --> G{"Hash needs upgrade?"}
    G -- "No" --> J["Check account status and MFA"]
    G -- "Yes" --> H["Create new hash with current config and fresh salt"]
    H --> I["Conditional write matching old record"]
    I --> J
    J --> K["Issue session once all auth checks pass"]
```

After `verify_password_record` returns true, you can check `record["profile"] != CURRENT_PROFILE` to create a new hash. If current policy favors Argon2id, instead of raising PBKDF2 rounds you can generate a **new Argon2id hash** from the exact password the user just entered (after verifying successfully under the legacy scheme).

You cannot directly convert an old PBKDF2 digest into a digest for the **same original password** under Argon2id or higher PBKDF2 iterations without knowing the password. "Re-hashing the old hash" creates a verifier with different semantics and complicates the design.

To prevent a login from overwriting a concurrent password change, update conditionally against the read record or version:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

If zero rows are updated, the state may have changed; do not force-overwrite the new hash. Rehashing must use a **fresh salt**. If an account has not logged in for a long time and its old hash is no longer allowed for verification, a secure password reset workflow may be required.

## 10. Protecting the Login Flow When Using PBKDF2

PBKDF2 makes **every verification** CPU-expensive, including failed login attempts. Raising the iteration count without throttling resources lets an attacker flood concurrent requests and overload the service.

A system needs:

1. **Multi-signal rate limiting** by account, request source, and behavior, avoiding easily abused hard account lockouts.
2. **Concurrent KDF limits** and worker caps; enforce timeouts and bounded queues.
3. **Input bounds**: policy-aligned password length, valid record formatting, salt/digest lengths, and allowlisted iteration counts.
4. **Generic error messages**, never revealing to callers whether an account exists. If running a dummy KDF for nonexistent usernames to smooth timing differences, account for it in the CPU budget.
5. **MFA and session management**: a valid password alone should not automatically grant a session; enforce additional factors when policy requires.
6. **Protect credentials and backups** with access controls, appropriate encryption at rest, monitoring, and keeping passwords, hashes, and peppers out of logs.

**Rate limiting protects the online login path; it does not directly block offline guessing** if an adversary steals the hash table. Conversely, raising iterations does not replace MFA or a long, unique, hard-to-guess password policy.

## 11. Common Mistakes

| Mistake | Consequence or misconception | Fix |
| --- | --- | --- |
| "SHA-512 has 512 bits so passwords are very strong." | Long digests do not increase the entropy of user-chosen passwords. | Use hard-to-guess passwords and a proper KDF; never judge strength by digest bit length. |
| Using `SHA512(password)` instead of PBKDF2-HMAC-SHA512. | Omits iteration cost and unique salts, making guesses cheap. | Use standard PBKDF2 APIs with an explicit PRF and random salts. |
| Salting SHA-512 and calling it PBKDF2. | `SHA512(salt || password)` lacks PBKDF2's construction. | Use `pbkdf2_hmac("sha512", ...)` or a trusted library. |
| Generating a new salt at login. | Valid passwords will not match stored digests. | Reuse the stored salt from the record; generate a new salt when creating a new hash. |
| Storing only the digest, omitting PRF, salt, iterations, or dkLen. | Cannot verify legacy records when config changes. | Store full metadata with clear schema/profile and versioning. |
| Accepting iteration counts from the DB without bounds. | Corrupted or tampered records can cause out-of-budget CPU consumption. | Accept only approved profiles/values and enforce execution bounds. |
| Assuming HMAC-SHA512 is always stronger than HMAC-SHA256 at the same round count. | Ignores PRF characteristics, performance, and hardware models. | Compare via standards, configurations, and real benchmarks. |
| Hand-rolling HMAC, XOR, and `T_i` blocks for optimization. | Prone to byte-order, loop-count, and truncation bugs. | Use standard PBKDF2 APIs and test compatibility vectors. |
| Using `==` to compare digest bytes in a verifier. | Can introduce unnecessary timing differences on the auth path. | Use `hmac.compare_digest` or a vetted `verify` API. |
| Raising iterations indefinitely to stop brute force. | Causes high latency and creates a DoS vector via spoofed logins. | Benchmark, rate limit, and bound concurrent KDFs. |
| Treating pepper and salt as having the same role. | Mismanages secrets and breaks verification during key rotation. | Salt is public and per-hash; pepper, if present, is protected and rotation-planned. |

## 12. Hands-On Scenarios

**Scenario A — Two accounts share a password.** A system uses PBKDF2-HMAC-SHA512 with identical `c` and `dkLen`, yet produces two different digests.

*Analysis:* If salts were generated independently, this is expected. Do not try to make the digests match; simply verify passwords against each record's own salt.

**Scenario B — Switching from HMAC-SHA256 to HMAC-SHA512.** A dev team changes the PRF name in code and uses HMAC-SHA512 to verify old PBKDF2-HMAC-SHA256 records, locking out all users.

*Analysis:* PBKDF2-HMAC-SHA256 and PBKDF2-HMAC-SHA512 yield different outputs. Verify with the PRF **recorded in each record**, and only create a hash with the new config once the user supplies the valid password.

**Scenario C — CPU spikes during peak hours.** A service quadruples iterations without adding capacity or bounding concurrent verifications.

*Analysis:* The work factor raises costs for both legitimate logins and bad traffic. Benchmark, bound concurrent KDFs, rate limit, and re-evaluate config against p95/p99.

**Scenario D — Staff concludes 64-byte PBKDF2-HMAC-SHA512 equals 512 bits of password entropy.**

*Analysis:* A 64-byte derived output does not prove the user's password was drawn randomly from a `2^512` space. Adversaries can hit common passwords early; require password managers, long/unique passwords, and breached-password checks.

### Checklist for Implementing PBKDF2-HMAC-SHA512

- [ ] Confirm the use case is password hashing or properly designed key derivation, never confusing hashing with encryption.
- [ ] Use the `HMAC-SHA512` PRF and a maintained PBKDF2 API; never hand-roll HMAC/XOR loops.
- [ ] Generate a unique salt via CSPRNG per password hash, typically at least 16 bytes.
- [ ] Choose iteration counts from current guidance, applicable standards, and real benchmarks.
- [ ] Store scheme/PRF, version, iterations, salt, dkLen, and digest to verify old records.
- [ ] Validate profile/data lengths before running the KDF; compare digests safely.
- [ ] On login, use the **stored salt and PRF**; never generate a fresh hash to string-compare.
- [ ] Rehash after valid verification when an upgrade is needed, generating a fresh salt and writing conditionally.
- [ ] Bound CPU, concurrent verifications, and queues, and apply rate limiting.
- [ ] Protect databases, login sessions, MFA, backups, and secrets.
- [ ] Plan migration to Argon2id if suitable for your platform and security requirements.

## 13. Takeaways

**PBKDF2-HMAC-SHA512** iterates HMAC-SHA512 as a PRF for `c` rounds to derive bytes from a password and salt. It differs from standalone SHA-512 in structure, intent, and tunable compute cost. For password storage, unique random salts, complete metadata, appropriate iteration counts, and safe comparisons are mandatory.

PBKDF2 primarily slows guessing via **CPU**, without the large memory hardness of Argon2id or scrypt. A strong KDF does not replace hard-to-guess passwords, hash-table protection, MFA, or login throttling. When changing PRFs or raising iterations, verify the old hash first, then create a new hash with a fresh salt and write the update safely.

### References

- RFC 8018, [PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 algorithm, PRF, salt, iteration count, and `T_i` block calculation.
- NIST, [SP 800-132: Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — principles for using PBKDF2 to derive key material.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, salts, work factors, and hash migration.
- Python, [`hashlib.pbkdf2_hmac` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — API and parameter meanings.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password protection and authenticator verification workflows.
