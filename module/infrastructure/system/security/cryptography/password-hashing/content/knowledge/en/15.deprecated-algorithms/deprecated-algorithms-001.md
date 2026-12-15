# Storing Passwords with MD5

**MD5** (*Message Digest Algorithm 5*) is an older general-purpose hash function that produces a **128-bit** output (commonly represented as **32 hexadecimal characters**). Some legacy systems used to store passwords as `MD5(password)` because it was easy to implement and avoided storing plaintext passwords. However, **MD5 must not be used to store passwords in new systems**, and a plan must be put in place to phase out any remaining MD5 records.

The lesson **"Storing Passwords with MD5"** belongs to the **Deprecated Algorithms** chapter in the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its focus is on explaining why MD5 does not meet the password protection model against **offline guessing**, why adding a salt or hashing with MD5 multiple times is not a compliant fix, and how to perform **scoped compatibility verification for migration** to Argon2id or another dedicated password hashing function without locking users out of their accounts.

> **Principle:** Passwords must be stored using a dedicated password hashing function with a **unique random salt**, an **appropriate computational cost**, and a **hash upgrade mechanism**. MD5 does not provide a work factor or memory-hardness mechanism designed for this problem.

## 1. What Does MD5 Do, and What Does It Not Do?

MD5 takes an input message of arbitrary length and returns a deterministic **128-bit digest**. Given the same input bytes, it always produces the same output:

```text
password bytes ── MD5 ──> 128-bit digest
                                   │
                                   └── typically displayed as 32 hex characters

MD5("same-input") == MD5("same-input")
```

MD5 is a **hash function**, not an encryption algorithm:

- **Hashing** is a one-way computation by design; there is no decryption key or API to decrypt a digest back into the original password.
- **Encryption** is a transformation that can recover data using the appropriate key; it is used when the system genuinely needs to read the secret back.
- **Password hashing** also needs to make testing each candidate **expensive** and isolate each hash computation with a salt; a general-purpose hash function like MD5 is not designed for that requirement.

"Cannot be directly decrypted" must not be treated as proof that a password is secure. Attackers generally **do not need to invert MD5 mathematically**: they try likely passwords, compute MD5, and compare digests.

### 1.1. In What Ways Is MD5 Deprecated?

MD5 has two distinct issues that should be distinguished when explaining it:

1. **MD5's *collision resistance* is broken.** Techniques exist to construct different messages with the same MD5 digest. This makes MD5 unsuitable for digital signatures, certificates, and cases requiring integrity against an active adversary.
2. **MD5 is too fast and lacks a tunable slowdown parameter suitable for password storage.** Because human-chosen passwords typically have low entropy, an adversary can compute MD5 for massive numbers of candidates on parallel hardware. **This is the primary risk** when using MD5 to store passwords.

Do not confuse collision attacks with "being able to instantly recover the original password from any MD5 digest." Finding an **arbitrary collision** is not the same as finding a **preimage** for a given digest; in practice, password attackers exploit **candidate dictionaries, password selection habits, and hashing speed**.

## 2. What Happens When a Database Containing MD5 Is Leaked?

Consider a legacy system with an authentication table:

```text
users
--------------------------------------------------------
account_id   password_hash         hash_scheme
alice        MD5(password_alice)   md5-unsalted
bob          MD5(password_bob)     md5-unsalted
carol        MD5(password_carol)   md5-unsalted
```

If an adversary obtains the table, they can work on their own machines:

```mermaid
flowchart TD
    A[Steal MD5 hash table] --> B[Select candidate password]
    B --> C[Compute MD5 of candidate]
    C --> D{Does digest match leaked hash?}
    D -->|Yes| E[Found matching candidate for record]
    D -->|No| F[Try next candidate]
    F --> C
```

This process is **offline guessing**. It sends no requests to the login API, so website controls such as CAPTCHA, rate limiting, temporary account lockouts, and error responses **do not limit how fast the adversary computes MD5 on their own hardware**.

Attackers can prioritize passwords leaked from other incidents, common passwords, variations with appended years/characters, or typical selection patterns. A short or predictable password can be found very early even though MD5 remains a one-way function.

### 2.1. Unsalted MD5 Magnifies the Risk

With the formula `H = MD5(P)`:

- Two users with the same password will have the **same hash**. An adversary can spot groups of accounts sharing a hash without knowing the password yet.
- A single **precomputed** hash table or candidate list can be applied across many users, many records, and many systems using the same formula.
- Once a matching candidate password is found, the adversary can immediately identify other records with the same hash.

A **rainbow table** is a time-memory trade-off structure for a chosen set of passwords and algorithm. It is not a mechanism for "decrypting" MD5. For unsalted hashes, rainbow tables or precomputed lookup sets can be reused across many targets. However, many modern attacks run dictionary searches and mangling rules directly; **a rainbow table is not required** to attack MD5.

### 2.2. A 128-Bit Output Does Not Mean a 128-Bit Strong Password

An MD5 digest is 128 bits long, but the unpredictability of the **password** does not automatically become 128 bits. The password `123456` remains among the candidates tried earliest. Digest length and password entropy are two different concepts.

If candidates come from a set `D` of size `|D|`, checking the entire set with unsalted MD5 may take roughly `|D|` hash computations for a single shared formula; that does not mean the password will be found if it lies outside the set, nor that the set must be checked in a fixed order.

## 3. Can MD5 Be "Saved" by Adding a Salt?

**Not enough.** A salt is a random value generated uniquely for each hash creation, usually stored right alongside the hash. For example:

```text
record_A: salt_A | MD5(salt_A || password_A)
record_B: salt_B | MD5(salt_B || password_B)
```

If `salt_A` and `salt_B` differ, two accounts with the same password generally yield different outputs. This reduces the effectiveness of shared precomputed tables and makes identifying duplicate passwords harder.

Yet MD5 is still **very fast**. When a database is stolen, the salt is usually stolen with it; the adversary can compute `MD5(salt_A || candidate)` for each candidate targeting record A. Thus, a salt prevents **reusing computations across records**, but it does not make **each individual guess** sufficiently expensive.

| Storage Method | Real Benefit | Remaining Problem |
| --- | --- | --- |
| `MD5(password)` | Does not store plaintext in the hash column | Too fast, no salt, easy to reuse precomputed tables |
| `MD5(randomSalt || password)` | Isolates hashes per salt, defeats shared precomputed tables | Each MD5 guess is still far too fast |
| `MD5(globalSalt || password)` | Prevents direct match against standard unsalted tables | A global salt still allows building a shared table; identical passwords yield identical hashes |
| `MD5(MD5(password))` | Adds one extra computation | No designed/tunable work factor, not memory-hard |
| Iterating MD5 in a custom `for` loop | May increase CPU time on a given setup | Lacks a standard password KDF design and cryptographic review; error-prone in encoding, salt, and round count |
| **Argon2id/scrypt/bcrypt/PBKDF2 with unique salt and appropriate cost** | Purpose-built design and parameters for password hashing | Still requires hard-to-guess passwords, proper operations, and periodic upgrades |

A deprecated algorithm does not become suitable merely because an application manually concatenates a salt, adds a pepper, or runs an arbitrary number of iterations.

### 3.1. Distinguishing Salt and Pepper

| Property | Salt | Pepper |
| --- | --- | --- |
| Must it be secret? | **No** | **Yes**, if used |
| Scope | Practically unique per hash generation | Design-dependent; may be shared across a group of accounts |
| Purpose | Isolate hashes, defeat precomputed tables | Add an off-database secret under an appropriate threat model |
| Storage location | Alongside the hash or in a standard formatted string | Secret vault / key management system separate from the database |
| Replaces dedicated password hashing? | **No** | **No** |

A pepper can reduce part of the risk when **only the database is leaked**, but it introduces secret storage, loss handling, distribution, and rotation challenges. Do not simply append a "secret string" and conclude that MD5 is now compliant.

## 4. Comparing MD5 with Modern Password Hashing Options

| Algorithm | Primary Cost Mechanism | Salt | Suitability for Password Storage |
| --- | --- | --- | --- |
| **MD5** | General-purpose hash, fast computation, no standard work factor for password storage | Must be managed manually if used | **Unsuitable** |
| **Raw SHA-1/SHA-256** | General-purpose hash, also fast | Adding a salt does not turn it into a password KDF | **Unsuitable if used directly** |
| **Argon2id** | Tunable `m` (RAM), `t` (iterations), `p` (parallelism); memory-hard | High-level libraries typically generate and store salt | Usually the preferred choice for new systems when libraries and environment support it |
| **scrypt** | Tunable `N`, `r`, `p`; memory-hard | Unique random salt | Suitable option when the implementation is vetted and parameters are properly set |
| **bcrypt** | `cost` scales work factor nearly exponentially | Typically encodes salt and cost in the hash string | Valid in appropriate environments; watch the byte-length limit of many implementations |
| **PBKDF2-HMAC** | Iteration count of a PRF such as HMAC-SHA-256 | Unique salt, stores PRF/iterations | May be needed for compatibility/compliance; not memory-hard like Argon2id/scrypt |

There is no universal iteration count to directly compare across all algorithms. For instance, Argon2id `time_cost=3` is **not equivalent** to bcrypt `cost=12` or a given PBKDF2 iteration count. Choosing cost parameters should be based on **current** security guidance, load modeling, and real infrastructure benchmarks.

### 4.1. Why Does Memory Hardness Matter?

A single MD5 guess requires only a tiny amount of state, making it ideal for evaluating many candidates in parallel. **Argon2id** and **scrypt** are designed to require a substantial working memory region and structured memory accesses. To run massive numbers of guesses, an adversary must contend with memory capacity/bandwidth, device count, and hardware cost, rather than simply multiplying compute cores.

Memory-hard **does not mean** it cannot run on GPUs or ASICs. It shifts the cost trade-offs in hardware models. Regardless of the algorithm, weak passwords can still be guessed with a small number of candidates.

## 5. How to Identify Whether a Legacy System Stores MD5

In a legacy system, you might find a column named `password`, `passwd_hash`, `password_digest`, or `md5()` calls in code. However, **a 32-character hex string is not enough to conclude with certainty that it is MD5**. Other applications may also use a 32-hex format for different purposes or have truncated the digest of another algorithm.

An appropriate inventory workflow:

1. **Identify the legacy hash creation flow** from application versions, configuration, or authoritative data specifications. Distinguish unsalted MD5, MD5 with a specific salting rule, iterated MD5, and other legacy formats.
2. **Identify password encoding and normalization** at creation time: UTF-8 or another character encoding, whether whitespace is trimmed, whether Unicode normalization is applied, and whether the digest is stored as lowercase/uppercase hex or raw binary bytes.
3. **Identify where the salt and parameters are stored** if present: a separate column, a prefix string, or other metadata; do not assume the salt is human-readable or placed before/after the password in an arbitrary order.
4. **Assess data scope and access:** which environments still use MD5, which backups/logs contain hashes, and whether the DB may have been exposed in the past.
5. **Add explicit format version metadata** for migration: `md5-unsalted-v1`, `argon2id`, or an identifier corresponding to an approved algorithm, avoiding algorithm guessing from string length.

Do not "try every possible formula" on each input password and silently pick the first one that matches. Such logic is hard to govern, prolongs the life of weak mechanisms, and can introduce authentication bugs. If the legacy format is not reliably known, verify the system design or use a **password reset flow**.

## 6. Migrating Away from MD5 Without Losing Accounts

A system **cannot recover the original password from a hash to automatically generate a true Argon2id hash**. The standard technique is **rehash on successful login**: the user enters their password; the system verifies the legacy record during a transition period; if valid, it uses the just-entered password to generate a new secure hash.

### 6.1. Recommended Migration Flow

```mermaid
flowchart TD
    A[Receive login credentials] --> B[Rate limit, validate input, look up account]
    B --> C{Is hash format allowed?}
    C -->|Argon2id| D[Verify using stored salt and parameters]
    C -->|Confirmed legacy MD5| E[Verify with scoped compatibility checker]
    C -->|Other or unknown| F[Do not authenticate; route to recovery flow]
    E --> G{Password correct?}
    D --> G
    G -->|No| H[Generic failure response]
    G -->|Yes| I{Legacy hash or outdated cost?}
    I -->|Yes| J[Argon2id-hash the submitted password with a new salt]
    J --> K[Conditional DB update]
    K --> L[Check MFA/status and issue session]
    I -->|No| L
```

Mandatory requirements:

- **Accept only confirmed legacy formats.** If MD5 used a salt or a multi-round formula, you must verify using that exact legacy construction; do not assume every 32-hex record is `MD5(password)`.
- **Only rehash after successful verification.** Never pass a wrong password or an old digest string as the "password" input to compute a new hash.
- **Generate a fresh salt when creating the new hash.** Use the Argon2id library API or an approved algorithm; store the full self-describing string including algorithm, parameters, salt, and hash.
- **Update the DB conditionally.** A slow rehash request must not overwrite the hash of a concurrent password change.
- **Do not keep MD5 forever.** Set a sunset deadline for legacy verification, handle inactive accounts, and provide a secure password reset flow.
- **If hashes have been exposed in an incident**, evaluate the need for mandatory resets and other incident response measures: rehashing the current database **does not revoke MD5 copies that were already stolen**.

### 6.2. Python Example: Scoped Legacy MD5 Verifier Only for Migration

The snippet below illustrates **exclusively** the **`md5-unsalted-v1`** format, where system history has been confirmed to use `MD5(password.encode("utf-8"))` and store a **32-hex** digest. It **does not** handle other MD5 formulas and **must not be used to create new passwords**.

```python
import hashlib
import hmac
import re


LEGACY_MD5_HEX = re.compile(r"[0-9a-fA-F]{32}")


def verify_legacy_md5_only(
    password: str, stored_hex: str
) -> bool:
    """
    ONLY for reading legacy MD5 records with an exact known format.
    Do not use MD5 to create new hashes or replace secure hashes.
    """
    if not isinstance(stored_hex, str):
        return False
    if LEGACY_MD5_HEX.fullmatch(stored_hex) is None:
        return False

    # The encoding rule must match the verified legacy system behavior.
    candidate_hex = hashlib.md5(
        password.encode("utf-8")
    ).hexdigest()
    return hmac.compare_digest(candidate_hex, stored_hex.lower())
```

**Why is `hmac.compare_digest` needed?** When comparing digests normalized for length and format, a dedicated comparison API reduces timing-difference risks compared to naive comparisons. It **does not make MD5 harder to crack**. MD5 comparison still exists solely to verify legacy records, after which a new hash must be generated.

In compliance-regulated cryptographic environments, using MD5 may be restricted or prohibited even for legacy verification; organizational policy and an appropriate reset roadmap are required. Do not attempt to silently bypass runtime controls if the library rejects MD5.

### 6.3. Python Example: Format-Aware Verification and Preparing Argon2id Rehash

The next example uses the `argon2-cffi` package; in a learning environment it can be installed with `python -m pip install argon2-cffi`. The parameters are **illustrative only** and are not fixed production recommendations.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type


current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def verify_and_plan_upgrade(
    password: str,
    scheme: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    """
    Returns (verified, replacement_hash_if_needed).
    Does not write to DB or issue sessions itself.
    """
    if scheme == "argon2id":
        try:
            current_hasher.verify(stored_hash, password)
        except (InvalidHashError, VerificationError):
            return False, None

        if current_hasher.check_needs_rehash(stored_hash):
            return True, current_hasher.hash(password)
        return True, None

    if scheme == "md5-unsalted-v1":
        if not verify_legacy_md5_only(password, stored_hash):
            return False, None
        # Only here create a new hash from the JUST-VERIFIED password.
        return True, current_hasher.hash(password)

    # Do not guess the algorithm from the length of stored_hash.
    return False, None
```

In production, you must also add authorization, resource exception handling, input length limits, consistent Unicode policy, and bounds on Argon2 parameters read from stored hashes. If the database contains a hash with forged excessive cost parameters, calling `verify` without bounds can exhaust RAM; data integrity must be protected and only approved formats/policies allowed.

**This function is not a complete login endpoint.** A single successful verification is not enough to issue a session if the account is disabled, requires MFA, or is under risk controls. Conversely, format errors or corrupted hashes should be monitored internally using **non-secret event codes**, while public responses should remain generic enough to avoid leaking account existence.

### 6.4. Writing the New Hash with Conditional Updates

The system must ensure a login request cannot clobber a newer password change. Pseudocode example:

```text
record = database.find_account_by_login(login)
if record is None:
    handle_failure_without_account_enumeration()
else:
    ok, replacement_hash = verify_and_plan_upgrade(
        password_from_request,
        record.hash_scheme,
        record.password_hash,
    )

    if not ok:
        deny_with_generic_message()
    else:
        if replacement_hash is not None:
            database.update_password_if_unchanged(
                account_id=record.id,
                expected_scheme=record.hash_scheme,
                expected_hash=record.password_hash,
                new_scheme="argon2id",
                new_hash=replacement_hash,
            )
        apply_account_policy_and_mfa_before_issuing_session()
```

`update_password_if_unchanged` corresponds to a **compare-and-swap** update: write only if both `hash_scheme` and `password_hash` still match what was read. If another operation has already changed the password, do not overwrite the result of the newer operation. DB write failures require explicit handling and monitoring rather than silently pretending migration succeeded.

### 6.5. Cases Where Login-Time Migration Is Not Possible

Not every user logs in soon enough to be rehashed. For legacy MD5 records that have not been converted, a **password reset** via verified channels and short-lived tokens can be used. The reset process must not send back the old password, since the system should not have the data to recover it.

If an MD5 database has ever been leaked, consider **mandatory resets**, revoking relevant sessions/tokens depending on the incident, assessing password reuse, and issuing appropriate notifications. Waiting for users to log in to rehash is not enough: an adversary may already hold an MD5 copy and continue guessing against it.

## 7. Why Not "Wrap" MD5 in Argon2id for a Quick Migration?

A common idea when lacking original passwords is to feed the stored MD5 string into Argon2id:

```text
old = MD5(password)
new = Argon2id(old, newSalt, params)
```

This approach is **not equivalent** to `Argon2id(password, newSalt, params)`. If the old MD5 hash was ever leaked or still exists in backups, an attacker can exploit that copy; the new formula also forces a multi-layered verification path and adds migration complexity.

In certain specialized designs, temporary multi-layered upgrade approaches may be studied on a case-by-case basis, but **they should not be promoted as an equivalent substitute for rehashing from the verified password**. For typical applications, the auditable path is: verify an approved legacy format, **rehash from the submitted password**, then sunset the legacy format and reset remaining accounts.

**Never** alter the algorithm name or cost in metadata while keeping the MD5 digest unchanged; the result is not a hash of the new algorithm and will cause verification failures or vulnerabilities.

## 8. Protecting the Login Flow During Migration

Migration is a period prone to authentication bugs and edge cases. A sound design must address all of these areas:

| Area | Required Control | Why Especially Important for Legacy MD5? |
| --- | --- | --- |
| **Rate limiting** | Limit across multiple signals such as account, traffic source, device, and behavior; monitor failed logins | Reduces **online** guessing on the compatibility branch |
| **MFA/passkey** | Protect login sessions when passwords may already be compromised | Legacy MD5 hashes may already have been cracked from a prior backup leak |
| **Error messages** | Return generic responses; do not reveal "MD5 account" or whether an account exists | Prevents helping adversaries classify targets |
| **Logging** | Never log passwords, request bodies, hashes, peppers, or tokens; log only safe metrics/events | Migration debugging can accidentally leak secrets into logs |
| **Encoding** | Preserve the exact legacy password interpretation during verify; enforce UTF-8/Unicode policy for new hashes | Wrong encoding or arbitrary normalization can lock users out |
| **Resource limits** | Cap concurrent Argon2id operations, control RAM/CPU and queues | The rehash branch incurs extra cost after MD5 verification |
| **Atomic updates** | Compare-and-swap, saving the matching algorithm and hash in one transaction | Prevents losing a new password during concurrent writes |
| **Rollout monitoring** | Track remaining MD5 percentage, login/reset error rates, latency, and RAM | Detects conversion issues and signals when to close the legacy branch |

Using Argon2id with large working memory requires benchmarking on real infrastructure, especially under concurrent logins. Weakening hash parameters **just for peak hours** is not a safe option; prefer concurrency caps, admission control, and capacity planning.

### 8.1. Protecting Against Online Guessing Does Not Fix Weak Hashes

CAPTCHA, rate limiting, MFA, and monitoring remain necessary to curb unauthorized logins. However, if the MD5 table is leaked, adversaries can test passwords **offline** without server restrictions. Both the **hash storage format** and **exposed data risks** must be addressed, not just controls on the login page.

### 8.2. Exit Criteria for a Migration Policy

A migration program should define up front:

1. Start date for writing all new hashes using the approved password KDF.
2. Which legacy formats remain temporarily verifiable, with scope limits and an end date.
3. Metrics tracking migrated account share and unverifiable cases.
4. Secure password reset channel for inactive accounts.
5. Cutoff milestone for retiring the MD5 branch, backup audits, and retention policies.
6. Response plan if past exposure of the MD5 table is discovered.

Turning on a `verify_legacy_md5` function without a deprecation milestone will keep the weak algorithm alive indefinitely in the system.

## 9. Common Misconceptions

**"MD5 is encryption, so it can be decrypted if you know the key."** False. MD5 is a hash function with no decryption key. The issue is how easily **guessable passwords can be checked**, not a standard MD5 decryption operation.

**"MD5 has a 128-bit output, so passwords have 128-bit security."** False. Password entropy depends on how passwords are generated/chosen; many user passwords fall within a candidate space tiny compared to 128 bits.

**"MD5 is only dangerous because of collisions; collisions don't matter for passwords."** Incomplete. MD5 is also far too fast and lacks password-oriented cost/memory hardness; this is an independent and decisive reason not to use it.

**"Just adding a salt to MD5 makes it compliant."** False. Salt helps, but it does not make each MD5 guess resource-intensive the way a password KDF does.

**"Hashing with MD5 1,000 times equals 1,000 rounds of PBKDF2."** False. PBKDF2 has a defined structure and PRF; an ad-hoc MD5 loop does not share the same properties, format, or security evaluation basis.

**"Any 32-character hex string is MD5."** False. You must confirm from metadata or a known hash creation process; guessing by length can introduce verification flaws.

**"Convert all MD5 to Argon2id by hashing the MD5 string and you're done."** False. That is not equivalent to rehashing from the original password and does not mitigate risks from leaked MD5 hashes.

**"Once rehashed, a previously stolen MD5 database is no longer dangerous."** False. Attackers still hold the old copy and can keep cracking passwords from it; incident response, resets, and appropriate account actions are needed.

**"MD5 works for checksums, so it works for password hashes."** False. **Detecting accidental corruption** in a file and **resisting active attacks against passwords** are different goals; a legacy system using MD5 checksums does not make MD5 suitable for password protection.

## 10. Scenario Exercises

### Scenario A: "We Salted MD5"

A system stores `MD5(uniqueSalt || password)` with a unique 16-byte salt per user. An engineer concludes that all cracking risks are solved.

**Analysis:** A unique salt is a meaningful improvement: it hinders reusing precomputed hashes and spotting duplicate accounts. However, each MD5 computation is still very fast; a leaked database still allows per-salt dictionary guessing. Migration to a dedicated KDF with an appropriate work factor is still required.

### Scenario B: Inferring from a 32-Hex Digest

A record has a 32-character hex hash value, but legacy docs do not specify the algorithm or encoding. Should automatic MD5 verification be enabled for all such records?

**Analysis:** No. A 32-hex string does not prove the algorithm and may cause the application to accept unintended formats. Trace the confirmed hash generation mechanism, or require a password reset if it cannot be determined safely.

### Scenario C: Rehash Racing with Password Change

Thread 1 verifies MD5 and starts computing an Argon2id hash. Thread 2 successfully changes the password and writes the new hash. Thread 1 overwrites the record immediately afterward.

**Analysis:** Thread 1 can restore the **old** password as valid. Check `expected_hash` and `expected_scheme` on update, and do not overwrite if the record has changed.

### Scenario D: MD5 Database Already Made Public

The team migrated all accounts to Argon2id, but a copy of the old MD5 table was leaked earlier and may still exist externally.

**Analysis:** The new hashes protect current storage, but do not revoke information exposed in the old copy. Assess whether passwords may have been cracked or reused, and apply resets/session revocation/monitoring and notifications appropriate to incident severity.

### Scenario E: Why Aren't bcrypt and PBKDF2 "Just as Broken as MD5"?

A developer sees that bcrypt or PBKDF2 mainly consume CPU and claims they are no different from MD5.

**Analysis:** Both bcrypt and PBKDF2 are **parameterized password hashing/KDF mechanisms** with work factors and salts, and cannot be equated with raw MD5. Argon2id/scrypt offer memory-hard design advantages in many models, though the exact choice also depends on requirements and deployment configuration.

## 11. Checklist for Removing MD5 from Password Storage

- [ ] **Stop creating new MD5 hashes** for registration, password changes, and resets; use an approved password hashing algorithm.
- [ ] Inventory the exact legacy MD5 format: salted/unsalted, concatenation order, encoding, digest representation; never infer from 32 hex chars alone.
- [ ] Scope the compatibility `verify` branch strictly to confirmed legacy formats and set a retirement deadline.
- [ ] Generate new hashes from the **successfully verified password**, never using the MD5 string as a substitute password.
- [ ] Generate a fresh random salt and store full cost parameters in the new hash format.
- [ ] Update algorithm + hash atomically with a conditional operation to avoid overwriting concurrent password changes.
- [ ] Provide a reset flow for unmigrated accounts; consider mandatory resets if MD5 data was leaked.
- [ ] Benchmark Argon2id/scrypt/bcrypt/PBKDF2 on real infrastructure, measuring latency, CPU/RAM, and concurrency.
- [ ] Protect the login flow with rate limiting, MFA/strong authentication, generic responses, and security monitoring.
- [ ] Never log passwords, hashes, peppers, or tokens in logs/debug/traces; protect DB and backup access.
- [ ] Track remaining legacy hash share and audit backup/MD5 hash retention when closing the migration phase.

**Conclusion:** Storing passwords with MD5 is a deprecated design because MD5 has both known cryptographic weaknesses and is **far too fast** to resist offline password guessing. A unique salt reduces reuse of precomputed results but does not fix MD5's speed; standard encryption is likewise not a proper substitute for password verification. The right path is **Argon2id or dedicated password hashing with a unique salt and configured work factor**, controlled migration from legacy records, remediation of leaked-hash risks, and end-to-end protection of the login flow.
