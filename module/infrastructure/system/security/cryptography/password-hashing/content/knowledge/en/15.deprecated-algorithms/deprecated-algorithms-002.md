# Storing Passwords with SHA-1: Why It Is Deprecated and How to Migrate Safely

> **Chapter:** Deprecated Algorithms
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — understand how to store and verify passwords against offline guessing, distinguish password hashing from encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2; practice salting, computational cost tuning, hash upgrades, and login flow protection.
>
> **Objective:** Identify systems still storing passwords with SHA-1, accurately explain why this approach is unsuitable, distinguish hash speed issues from SHA-1 collision attacks, and design a migration path to Argon2id without losing existing accounts.

## 1. What Is SHA-1 and Why Was It Used for Password Storage?

**SHA-1 (Secure Hash Algorithm 1)** is a cryptographic hash function that produces a 160-bit (20-byte) output from variable-length input data. The output is typically displayed as 40 hexadecimal characters. SHA-1 was designed to process data **quickly and deterministically**: the same input always yields the same output.

In legacy systems, developers may have stored passwords using one of these patterns:

~~~text
SHA1(password)
SHA1(salt || password)
SHA1(password || salt)
SHA1(SHA1(password))
SHA1(SHA1(...SHA1(password)...))  # Custom multi-round loop
~~~

Here, **||** denotes byte concatenation in a specific order. These expressions are **implementation patterns to recognize and remediate**, not instructions for new accounts.

SHA-1 appeared in legacy systems because it was easy to call via built-in libraries, fast, and produced a fixed-length string convenient for database columns. However, those traits **are not enough for secure password hashing**. When verifying passwords, an application needs a computation expensive enough to limit an attacker from testing large numbers of predictable passwords.

**Current design conclusion:** Do not create new password hashes with plain SHA-1, even with an added salt, appended secret string, or custom repeated hashing. Use a dedicated password hashing library with an approved algorithm and cost parameters; **Argon2id** is generally preferred for new systems unless specific deployment constraints dictate otherwise.

## 2. Why Is SHA-1 Unsuitable for Password Hashing?

### 2.1. SHA-1 Is Too Fast to Resist Offline Guessing

Suppose an attacker steals an account table containing usernames and SHA-1 password values. They can take a list of common passwords, compute SHA-1 across the candidates on their own hardware, and match against the stolen database. This is **offline password guessing**: the guesses do not go through the login API, so website rate limiting cannot directly stop them.

SHA-1 is optimized for efficient data processing. On modern hardware, SHA-1 operations can be executed at very high throughput compared to dedicated password hashing. An attacker can test many common passwords and predictable variations at relatively low cost.

**SHA-1's 160-bit output length does not mean the password has 160 bits of entropy.** If users choose weak or common passwords, the candidate set to search remains small. A password can be guessed even though its hash representation looks long and random.

### 2.2. One-Wayness Alone Is Not Enough

A hash function is not designed to have a direct inverse decryption operation. Yet **inability to decrypt a hash** is different from **inability to guess the password**. An attacker simply hashes candidate passwords and compares them against the known hash.

Secure password hashing does not rely on hiding the algorithm. The algorithm, salt, and cost parameters are normally included in the stored format; resistance to guessing comes from password strength and the **CPU/RAM cost per guess**.

### 2.3. Do Not Confuse This with SHA-1 Collision Attacks

SHA-1 also fails modern security requirements for **collision resistance**: practical attacks have produced two different inputs with the same SHA-1 digest in certain contexts. This is critical for digital signatures, document certification, and systems relying on collision resistance.

Nevertheless, **the most direct problem with storing passwords using SHA-1 is excessive guessing speed**, not that an attacker needs to construct a SHA-1 collision. When guessing passwords, an adversary looks for a candidate whose hash matches the target account's value based on likely human-chosen passwords; that differs from finding *two* arbitrary colliding messages.

| Concept | Problem | Relevance to SHA-1 Password Storage |
| --- | --- | --- |
| **Collision** | Finding two different inputs with the same hash. | One reason SHA-1 was retired across many cryptographic applications, though it does not fully explain password guessing attacks. |
| **Preimage** | Given a hash, finding an input that produces it. | Preimage resistance of a long hash does not rescue a low-entropy password. |
| **Offline password guessing** | Testing candidate passwords from predictable lists/patterns. | **Core threat:** each SHA-1 evaluation is too cheap to deter massive numbers of guesses. |

Avoid oversimplifying this as "SHA-1 has collisions so every SHA-1 password hash can be immediately reversed." That phrasing is mechanically inaccurate and can lead to wrong remediation choices.

## 3. Does Adding a Salt Make SHA-1 Secure Enough?

**No.** A unique, per-record random salt is a necessary component of password hashing design, but a salt does not turn a fast hash function into a high-cost password hashing algorithm.

If a system stores **SHA1(salt || password)** with a unique salt:

1. Two accounts with the same password will generally have different hashes.
2. Shared precomputed hash tables cannot be applied directly across all salts.
3. An adversary with a database copy usually **already has the salt**, because salts are stored with hashes. They can still compute SHA-1 on each candidate password combined with the right salt.
4. Every guess remains very fast; a weak password can be guessed after only a small number of candidates.

| Design | Unique Salt | Tunable Computational Cost | Suitability for Password Storage |
| --- | --- | --- | --- |
| SHA1(password) | No | No | **Unacceptable for new designs.** |
| SHA1(salt || password) | Yes | No | **Still unsuitable.** |
| Custom multi-round SHA1 loop | Possible | Ad-hoc, hard to evaluate | **Should not be deployed.** |
| Argon2id(password, salt, m, t, p) | Yes | CPU and RAM | **Preferred when library and environment support it.** |
| scrypt(password, salt, N, r, p) | Yes | CPU and RAM | Valuable memory-hard option where appropriate. |
| bcrypt(password, cost) | Built-in salt | CPU, via cost | Can remain usable for existing systems; mind input length limits in many implementations. |
| PBKDF2-HMAC(password, salt, iterations) | Yes | PRF iterations | Suitable for some compliance/compatibility needs; requires strong parameters and an appropriate PRF. |

A **pepper** likewise does not make SHA-1 a safe default choice. A pepper is an additional secret stored outside the database that can help if only the hash table is leaked; however, if the pepper leaks or the system mishandles it, SHA-1 hashes remain too fast. A pepper **does not replace** a salt and a cost-based password hashing algorithm.

## 4. Distinguishing Direct SHA-1 from PBKDF2-HMAC-SHA1

The name SHA-1 can appear inside another key derivation algorithm. Distinguish **direct SHA-1 on a password** from **PBKDF2-HMAC-SHA1**:

- **SHA1(password)** is a fast hash with no work factor; do not use it as a password hash.
- **PBKDF2-HMAC-SHA1** uses HMAC-SHA1 as the pseudorandom function inside PBKDF2, with a salt and iteration count. This is **not** the same mechanism as SHA1(password).
- PBKDF2 increases CPU work via its iteration count, though it is generally not memory-hard like Argon2id/scrypt. For new designs without special compatibility requirements, prefer a modern PRF such as **HMAC-SHA256** in PBKDF2 with iteration counts following current guidance.
- The fact that SHA-1 is no longer suitable for collision-resistant applications does not mean every **HMAC-SHA1** construction immediately suffers the same break as standalone SHA-1; evaluate the exact construction and purpose. Still, newer deployment profiles typically favor updated algorithms and configurations.

If a database record declares **pbkdf2_sha1**, do not route it through a direct SHA-1 verifier or assume a 20-byte digest means SHA1(password). The verifier must read the exact **algorithm, salt, iterations, PRF, encoding, and storage format** of the actual record.

## 5. Identifying SHA-1 Passwords in Legacy Systems

A system audit should start from the **hash creation and verification code paths**, metadata, and deployment history—not merely searching the database for 40-character strings.

| Indicator | What Might It Suggest? | Why Not Conclusive Alone? |
| --- | --- | --- |
| Hash field holds 40 hex chars | Could be a hex-encoded SHA-1 digest. | Many other values are also 40 chars long; could be tokens, IDs, or a custom format. |
| Column named password_sha1 | Shows the intent of a schema version. | Data may have been migrated to another algorithm in earlier migrations. |
| Legacy code calls SHA1(password) | Suggests an insecure password storage path. | Must check whether salts, peppers, or preprocessing happen in other layers. |
| SHA1(salt + password) | Salted, yet still uses an overly fast algorithm. | Must verify byte order, encoding, and salt representation to verify accurately. |
| Accounts show multiple hash shapes | Multiple algorithm generations coexist. | Must store/match explicit scheme metadata rather than arbitrarily trying algorithms. |

Details that must be verified before writing a migration:

1. **Actual function:** single SHA-1, iterated SHA-1, HMAC, or PBKDF2-HMAC-SHA1?
2. **Salt:** none, global salt, or per-record salt? Stored as raw bytes, hex, Base64, or text? Prepended or appended to the password?
3. **Input encoding:** UTF-8, UTF-16, legacy codepage, case folding, Unicode normalization, or whitespace trimming?
4. **Digest representation:** lowercase/uppercase hex, Base64, raw binary bytes; any truncation or version prefix?
5. **Pepper or secret key:** is one used, which secret manager holds it, and is it still accessible?
6. **Data integrity:** which accounts have malformed hashes, missing salts, or unknown provenance?

Being off by a single byte in input encoding or salt concatenation order can reject legitimate logins even when users enter the right legacy password. Therefore, never "guess" a scheme from digest length or try a list of SHA-1 variants until one matches.

## 6. Practicing Verification on a Legacy SHA-1 Record

The sample code below is **strictly for verifying a confirmed legacy format**: SHA1(salt_bytes || UTF8(password)), where the salt is stored as hex and the digest as 40 hex characters. It **does not** use SHA-1 to create new accounts. Production systems should only keep legacy verifiers during a controlled transition window.

~~~python
import hashlib
import hmac
import re


class InvalidLegacyHash(Exception):
    """Legacy hash/salt data does not match an approved format."""


def verify_legacy_sha1(
    candidate_password: str,
    salt_hex: str,
    digest_hex: str,
) -> bool:
    """
    ONLY for verifying a verified legacy record:
    SHA1(salt_bytes || password_utf8), digest stored as hex.
    """
    if re.fullmatch(r"[0-9a-fA-F]{40}", digest_hex) is None:
        raise InvalidLegacyHash("Legacy digest format invalid")

    if re.fullmatch(r"(?:[0-9a-fA-F]{2})+", salt_hex) is None:
        raise InvalidLegacyHash("Legacy salt format invalid")

    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(digest_hex)
    candidate_digest = hashlib.sha1(
        salt + candidate_password.encode("utf-8")
    ).digest()

    # Avoid comparing digests with the standard == operator.
    return hmac.compare_digest(candidate_digest, expected_digest)
~~~

**Limitations of this example:**

- This function only matches **one** confirmed legacy rule. If the legacy system stored unsalted SHA1(password), appended the salt at the end, used a different encoding, or preprocessed passwords, the verifier must match the **real rule**.
- The code neither generates new SHA-1 hashes nor proves SHA-1 safe. It solely lets a user with an old record prove their password so it can be upgraded.
- The function encodes passwords as UTF-8 because the legacy spec explicitly states so; do not silently lowercase, trim whitespace, or fold Unicode characters in systems without a consistent historical normalization rule.
- **hmac.compare_digest** avoids early-exit character-by-character digest comparison, but it does not solve account enumeration, rate limiting, or offline guessing attacks.
- Production code must also handle input size bounds, invalid types, concurrent hashing limits, secret retrieval failures, and logging that never leaks passwords/hashes. If a record lacks a salt or has an unsupported format, **do not** invent a new salt during verification.

An appropriate test suite can use **test vectors from the actual legacy storage algorithm**, generated with synthetic passwords. Avoid testing with real passwords or copying production hash dumps into repositories, reports, or logs.

## 7. Migrating from SHA-1 to Argon2id via the Login Flow

**You cannot convert all SHA-1 hashes into true Argon2id hashes via a single database update**, because the original passwords are not stored. The standard workflow verifies under the legacy algorithm and rehashes from the **password the user just entered**.

~~~mermaid
flowchart TD
    A["User logs in over TLS"] --> B["Rate limiting and resource caps"]
    B --> C["Load user, password_scheme, legacy hash, salt"]
    C --> D{"Record scheme?"}
    D -- "legacy_sha1" --> E["Verify using exact legacy SHA-1 rule"]
    D -- "argon2id" --> F["Verify with Argon2id using stored salt/cost"]
    D -- "unknown/corrupt" --> X["Do not issue session; guide to password reset"]
    E --> G{"Password correct?"}
    F --> G
    G -- "No" --> H["Generic authentication error"]
    G -- "Yes" --> I["Check MFA and account policy"]
    I --> J{"Scheme/cost needs upgrade?"}
    J -- "Yes" --> K["Argon2id-hash submitted password with new salt"]
    K --> L["Update using compare-and-swap"]
    L --> M["Handle concurrent updates before creating session"]
    J -- "No" --> N["Establish secure session"]
    M --> N
~~~

Implementation steps:

1. **Create schema with metadata:** clearly separate **legacy_sha1** and **argon2id**, storing a record version if needed. For legacy records with individual salts, retain the salt until the upgrade completes.
2. **Deploy dual-scheme read capability:** every auth instance must be able to verify Argon2id **before** any instance writes new Argon2id hashes.
3. **Switch new writes to Argon2id:** registration, password changes, and resets must generate dedicated hashes with fresh salts and current costs; never create new SHA-1 password hashes.
4. **At login:** invoke the exact verifier for the stored scheme. Only after successful verification and satisfying mandatory auth checks, rehash the **submitted password** with Argon2id.
5. **Conditional update:** match old scheme/hash/version so you do not overwrite a concurrent password change or reset.
6. **Monitor legacy record count**, verification errors, reset volume, and performance, and enforce a retirement date for SHA-1 support.

### Example: Creating a New Argon2id Hash

Example using the Python **argon2-cffi** library:

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher, Type

# Illustrative parameters; must be validated against security guidance and real benchmarks.
argon2 = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB, in KiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def hash_password_for_new_record(password: str) -> str:
    # The library generates a fresh random salt for each hash call.
    return argon2.hash(password)


def upgrade_after_verified_legacy(password: str) -> tuple[str, str]:
    # Call ONLY AFTER legacy verification and mandatory checks succeed.
    return "argon2id", hash_password_for_new_record(password)
~~~

**Do not** store plaintext passwords in databases or logs for migration purposes. The new hash encodes the algorithm metadata, salt, and cost parameters in PHC format. Use the Argon2id library via its **verify** API rather than hashing again with a new salt and comparing two hash strings.

When moving to Argon2id, benchmark **m, t, p** under realistic load. With **m = 64 MiB**, 40 concurrent verifications can consume roughly **2.5 GiB of hashing memory**, excluding overhead; enforce concurrency caps, input size limits, and rate limits.

### Atomic Writes

Suppose a legacy record has columns **password_scheme**, **password_hash**, **password_salt**, and **password_version**. SQL pseudocode for the upgrade step:

~~~sql
UPDATE users
SET password_scheme = 'argon2id',
    password_hash = :new_argon2id_phc,
    password_salt = NULL,
    password_version = password_version + 1
WHERE id = :user_id
  AND password_scheme = 'legacy_sha1'
  AND password_hash = :old_sha1_digest
  AND password_salt = :old_legacy_salt
  AND password_version = :old_version;
~~~

If the update affects **0 rows**, another request may have changed/reset the password or already upgraded the record. Do not retry with an unconditional overwrite; reload state and re-verify if policy dictates, and never issue a session based on superseded credentials.

In practice, ensure **MFA** handling and login session state remain consistent before and after rehashing. The rehash path should have restricted write permissions and emit aggregate metrics without logging passwords, old hashes, new hashes, or peppers.

## 8. When Should You Force Password Resets Instead of Waiting for Login?

Rehash-on-login works well for active accounts, but it does not migrate accounts that **do not log in for long periods**. Moreover, because SHA-1 is so fast, keeping legacy hashes around creates significant risk if data is exposed.

| Situation | Reasonable Action |
| --- | --- |
| Legacy SHA-1 system still running, no evidence of data exposure | Support legacy verify for a **defined deadline**, rehash on login, announce planned reset for unmigrated accounts. |
| Unsalted SHA-1 or shared static salt | Assess higher risk; prioritize early migration, potentially requiring resets per policy. |
| SHA-1 hashes leaked or suspected stolen | Trigger incident response: assess scope, consider forced password resets, revoke sessions, and monitor anomalous logins. |
| No reliable legacy verifier or lost pepper/format | Do not guess rules or skip checks; **verify identity and reset**. |
| Accounts not returning by the migration deadline | Do not rely on SHA-1 indefinitely; route users to password reset when they return. |

**Key limitation:** Rehashing to Argon2id on the new server does not invalidate copies of SHA-1 hashes already stolen by others. If an old password was cracked, it can still pose risks elsewhere when users reuse passwords. Incident response and advising users to change passwords are tasks separate from migration.

The password reset flow must use **random, short-lived, single-use tokens**, protected from leaking in logs/URLs inadvertently, with proper identity verification. New passwords are hashed directly with Argon2id and a fresh salt; never email old passwords or allow support staff to look them up.

## 9. Common Mistakes When Fixing SHA-1 Systems

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "SHA-1 has 160 bits so passwords are secure." | Conflates digest length with password entropy. | Evaluate guessability of weak passwords and cost per guess. |
| "Adding a salt is enough; keep SHA-1." | SHA-1 remains very fast once the adversary has the salt. | Use Argon2id or a dedicated password hashing algorithm. |
| "Add lots of custom SHA-1 rounds." | Cost and security are hard to standardize/audit. | Use a well-analyzed KDF with salt and appropriate work factor. |
| "SHA-1 has collisions so every password can be reversed." | Wrong mechanism, leading to inaccurate explanations and countermeasures. | Distinguish collisions from password guessing. |
| "Any 40-hex digest goes to the SHA-1 verifier." | May pick the wrong scheme or process non-password data. | Determine scheme from trusted metadata/data source. |
| "Switch new hashes to Argon2id and delete the old verifier immediately." | Users still on SHA-1 hashes cannot log in. | Ship readers for both formats before switching writes, and set a legacy removal date. |
| "Run a batch Argon2id(hash_SHA1) job to migrate everyone." | Does not hash the original password; changes verification semantics. | Rehash **from the verified password** or run a reset flow. |
| "Keep registration passwords intact, trim on login for legacy." | Strings may match inconsistently or be silently altered. | Preserve exact legacy rules for verification; design a transparent transition without silent input guessing. |
| "Roll back all instances to SHA-1-only code." | Accounts already upgraded to Argon2id cannot verify. | Rollbacks must **still be able to read Argon2id**. |
| "Rate limits stop attackers who stole the SHA-1 table." | Offline guessing needs no requests to the server. | Combine a strong hash algorithm, salt, hard-to-guess passwords, and incident response. |

## 10. Deployment and Testing Scenario

A legacy application stores **SHA1(salt || password)** for 50,000 accounts. The team wants to move to Argon2id without forcing everyone to change passwords simultaneously.

**Feasible roadmap:**

1. Inventory SHA-1 and salt formats in real data; confirm byte encoding/normalization, validated against **synthetic test vectors** of the legacy system.
2. Add **password_scheme** metadata, deploy a narrowly scoped legacy SHA-1 verifier and an Argon2id verifier, along with conditional update logic.
3. Test valid/invalid SHA-1 logins, Unicode, whitespace, missing salts, and malformed hashes; ensure errors never become bypasses.
4. Benchmark Argon2id on target infrastructure, enforce verification resource limits; enable **Argon2id-only for new writes**.
5. Rehash after full authentication with a valid password; monitor remaining SHA-1 accounts via aggregate metrics containing no hashes.
6. Set a sunset date for the legacy verifier; move unmigrated accounts into a reset flow, then remove SHA-1 password-storage code.

### Minimum Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Legacy SHA-1 account, correct password | Verifies per legacy rule, computes Argon2id hash with fresh salt, CAS-updates, then completes login. |
| Legacy SHA-1 account, wrong password | Fails; no hash change, no rehash. |
| Argon2id account, correct password | Verifies Argon2id; upgrades cost only when policy requires. |
| Argon2id account, wrong password | Generic error; no account disclosure, no data change. |
| Corrupted SHA-1 hash / missing salt / unknown scheme | Fail closed, internal alert, appropriate reset guidance. |
| Two concurrent login/password-change requests | CAS prevents overwrite; session state verified consistently. |
| Client enters whitespace or Unicode password | Legacy verifies per verified historical policy; new hash follows clear input rules. |
| Non-existent account | Generic response and mitigations to limit account enumeration via timing/response. |
| Endpoint receives burst of concurrent hash requests | Rate limits, concurrency caps, and RAM bounds keep service within budget. |
| Rollback after Argon2id hashes were created | Rollback version still reads Argon2id, does not force revert to SHA-1. |

### Closing Checklist

- **Do not** use direct SHA-1, salted SHA-1, or custom SHA-1 loops for new password hashes.
- Understand that **SHA-1 collisions** are a separate cryptographic issue; for password storage, the core issue is **fast offline guessing**.
- Verify legacy SHA-1 strictly against the real format with narrow scope; do not infer algorithms from digest length.
- Use Argon2id with a unique random salt and benchmarked cost; consider scrypt, bcrypt, or PBKDF2 under appropriate constraints.
- Deploy the Argon2id verifier to all instances before starting new writes; support time-bounded migration.
- Only rehash from **verified passwords**, update records conditionally, and handle long-inactive accounts.
- Maintain TLS, rate limiting, anti-enumeration, MFA where appropriate, session protection, and resource monitoring.
- Have an incident response plan if legacy SHA-1 hashes were exposed; protect users even after migration.

**Key takeaway:** SHA-1 is a fast hash function, not a suitable password storage mechanism. A salt prevents reusing precomputed results but does not slow SHA-1 down. Safe migration requires verifying legacy records accurately, creating new Argon2id hashes from valid submitted passwords, and handling unmigrated accounts through a password reset flow.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [RFC 3174 — US Secure Hash Algorithm 1 (SHA1)](https://www.rfc-editor.org/rfc/rfc3174), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), and [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html). When implementing, verify current recommendations and library versions against organizational operating policy.
