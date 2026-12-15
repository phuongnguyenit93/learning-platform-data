# Migrating to Argon2: Transitioning a Password Storage System Safely

> **Chapter:** Argon2
>
> **Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords safely against offline guessing; distinguishing password hashing from encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning costs, upgrading hashes, and protecting logins.
>
> **Lesson Objective:** Design and implement a workflow to transition existing password hashes to **Argon2id** while still verifying legacy passwords during the transition period, without knowing or storing original passwords, and without inadvertently locking users out of their accounts.

## 1. What Is Migration to Argon2?

An authentication system may already store passwords using bcrypt, scrypt, PBKDF2, or older algorithms such as SHA-256. As security requirements evolve, engineering teams want to adopt **Argon2id**, the Argon2 variant commonly preferred for password hashing due to its *memory-hard* design: every password guess requires substantial memory alongside computational cost.

**Migrating to Argon2id** involves two distinct tasks:

1. **All new passwords** (registrations, changes, password resets) are hashed using Argon2id with unique random salts and current cost parameters.
2. **Existing stored hashes** are migrated gradually by verifying the user-submitted password with the legacy algorithm, then creating an Argon2id hash **from that exact verified password**.

This is not like renaming a column or altering a hash prefix string. Password hashing is a one-way transformation; **the original password cannot be recovered from an old hash**. For example:

~~~text
Old hash = bcrypt(password, old_salt, old_cost)
New hash = Argon2id(password, new_salt, m, t, p)

You cannot compute the right New hash from Old hash alone.
~~~

Without the original password re-entered by the user, the application generally cannot migrate a record to true Argon2id. Hashing the old hash again with Argon2id creates a *nested hash* mechanism with different verification semantics and a different risk model; it must not be treated as a direct replacement for `Argon2id(password)` and should not be used as a default migration strategy.

### Why Migrate?

| Current situation | Risk or limitation | Recommended action |
| --- | --- | --- |
| SHA-256/MD5 passwords (even with manual salts) | General-purpose hashes run very fast; attackers with the hash table can test massive candidate volumes offline. | Prioritize an urgent migration path; consider forced password resets based on risk severity. |
| bcrypt | Widely used but not memory-hard like Argon2id; many implementations process only the first 72 input bytes. | Maintain the old verifier for a bounded window, resolve the 72-byte rule explicitly, and rehash at login. |
| PBKDF2-HMAC | May satisfy compliance rules but is mainly CPU-bound; not memory-hard like Argon2id. | Check FIPS/certification mandates before switching; keep PRF, salt, and iteration metadata when verifying legacy hashes. |
| scrypt | Already memory-hard, though parameter tuning and library support differ from Argon2id. | Migrate if operational or policy reasons warrant it; keep the legacy verifier format as needed. |
| Argon2id with overly low m/t/p | Fails current policy despite being the right algorithm. | **Upgrade parameters** by rehashing after successful verification; no algorithm change needed. |

Migration does not erase already-leaked passwords. If the hash table was previously stolen, adversaries can still retain and attack the old copy. Depending on the incident, users may need password resets, sessions may need revocation, and defensive layers may need strengthening.

## 2. Inventorying and Classifying Data Before Migrating

You cannot write one universal legacy verifier for every system. Before modifying code, map the **actual algorithms, formats, and behaviors** of existing records.

Questions to answer:

- Do records use bcrypt, PBKDF2, scrypt, Argon2i/Argon2id, or a custom homegrown format? Have multiple generations of the system written records?
- Do hashes contain full salt, algorithm, iteration/cost, and version details? If stored across multiple columns, what are their names and data types?
- Were passwords transformed before hashing: whitespace trimming, lowercasing, Unicode normalization, UTF-8/UTF-16 encoding, byte truncation, or pre-hashing?
- Does the system use a **pepper** or external secret outside the DB? Which records depend on which key version, and is the old verifier still functional?
- Are there length limits (especially bcrypt's 72-byte limit), unreasonable input lengths, or malformed hashes?
- How many accounts are active, long-inactive, locked, unverified by email, or pending password reset?
- Are there mandatory compliance standards, such as FIPS-validated cryptographic modules, that affect choosing Argon2id?

If the system already has a **password_scheme** column, store/verify an explicit identifier per record. If not, you may need to **backfill metadata from verified hash formats** before enabling a dual verifier; never guess arbitrarily based solely on string length or username data.

Expected data layout example:

~~~text
user_id | password_scheme | password_hash
------- | --------------- | -------------------------------
1001    | bcrypt          | $2b$... (salt + cost + hash)
1002    | pbkdf2_sha256   | legacy format with salt + iterations
1003    | argon2id        | $argon2id$v=19$m=...,t=...,p=...$...
~~~

This is an **illustrative model**, not complete hash strings. Prefixes can help route among approved standard formats; **never** trust an arbitrary prefix sent by a client or chosen dynamically. Algorithm and verification data must come from a write-protected, trusted storage record.

### Classification for Choosing Migration Paths

| Account group | Verifiable with legacy system? | Strategy |
| --- | --- | --- |
| Standard hash with salt/params and working verifier | Yes | Rehash to Argon2id upon successful login. |
| Well-formed Argon2id hash with low cost | Yes | Verify using parameters in the hash, then raise m/t/p. |
| Legacy hash missing salt, overly fast hash, or evidence of breach | Possibly | Assess urgency; consider forcing a password reset rather than waiting for normal login. |
| Unknown algorithm, corrupted data, missing legacy pepper | Unreliable | Use identity recovery and password reset workflows. |
| Accounts not returning within the migration window | No submitted password | Restrict/disable legacy verification per policy and require a reset on return. |

Do not try to "repair" incomplete hashes by guessing salts or forcing another algorithm to verify them.

## 3. Selecting the Target Argon2id Format

**Argon2** includes Argon2d, Argon2i, and **Argon2id**. For web application password hashing, Argon2id is typically the right choice because it balances parallel-hardware guessing resistance with reduced side-channel risks. Use a library offering a high-level API to create/verify hashes rather than implementing Argon2 yourself.

Example PHC format:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

| Field | Meaning | Principle |
| --- | --- | --- |
| **v** | Format/algorithm version. | Keep inside the hash so the library knows how to verify. |
| **m** | Memory footprint of one hash (KiB in example APIs). | Pick based on RAM capacity and desired protection level. |
| **t** | Number of passes over the memory region. | **Not seconds**; measure real latency. |
| **p** | Number of lanes/parallelism. | Balance with CPU cores and concurrent verification count. |
| **salt** | Random value unique to each hash creation. | Let the library generate via CSPRNG; never share across accounts. |
| **hash** | Output derived from password and parameters. | Store only the hash, never the plaintext password. |

An **illustrative configuration for benchmarking**, not a universal default for every system:

~~~text
Argon2id: m = 65536 KiB (64 MiB), t = 3, p = 1, salt = 16 bytes
~~~

Check current OWASP baselines and RFC 9106 parameter profiles, then evaluate actual resources. Factor in **concurrency**: 30 hashes at m = 64 MiB can require roughly 1.875 GiB of hashing memory before overhead. High `t` increases how long resources are held; pushing costs too high can turn the login API into a denial-of-service bottleneck.

Do not manually concatenate salt with password and run SHA-256 instead of Argon2id. General-purpose hashes like SHA-256 are fast hashes, unlike **cost-intensive password hashing**; symmetric encryption like AES is key-decryptable and does not replace a one-way password verification mechanism.

## 4. Transition Strategy: Write New First, Read Both Old and New

A controlled migration typically runs a **dual verifier** for a bounded period: the verification layer reads both legacy hashes and Argon2id, while all **new hash writes** use Argon2id.

~~~mermaid
flowchart TD
    A["Receive login request over TLS"] --> B["Apply rate limits and resource controls"]
    B --> C["Look up account, fetch stored scheme + hash"]
    C --> D{"Stored scheme?"}
    D -- "argon2id" --> E["Verify with Argon2id using stored salt/cost"]
    D -- "Legacy bcrypt or PBKDF2/scrypt" --> F["Verify using legacy algorithm and rules"]
    D -- "Unsupported or corrupted data" --> G["Do not issue session; recover/reset password"]
    E --> H{"Password valid?"}
    F --> H
    H -- "No" --> I["Return generic login error"]
    H -- "Yes" --> J["Complete MFA and mandatory checks"]
    J --> K{"Scheme/cost meets new policy?"}
    K -- "No" --> L["Hash submitted password with Argon2id + new salt"]
    L --> M["Update hash via compare-and-swap"]
    K -- "Yes" --> N["Complete secure login session"]
    M --> O{"Record changed concurrently?"}
    O -- "No" --> N
    O -- "Yes" --> P["Recheck state; reject if no longer valid"]
~~~

States to distinguish:

1. **New accounts:** Argon2id from the start; never write new hashes with legacy algorithms.
2. **bcrypt/PBKDF2/scrypt accounts:** verify using the exact algorithm, salt, cost, and input preprocessing matching the stored hash. Generate a new Argon2id hash only when the password is valid.
3. **Low-cost Argon2id accounts:** verify using parameters in the old hash, then check whether a rehash is needed to raise costs.
4. **Non-existent account / wrong password:** return the same failure response; protect against account enumeration and credential stuffing.
5. **Missing algorithm / required secret:** fail verification for that record in a controlled manner; never bypass legacy checks just to "rescue" login.

Some systems choose to rehash **after all MFA and login policies succeed** to avoid database writes for unauthenticated or incomplete requests. In that case, the password is kept only ephemerally in request-scoped memory for rehashing; never place it in queues, logs, or durable storage. If rehashing right after password verification but before MFA, document the rationale and impact bounds clearly.

## 5. Python Practice: From bcrypt to Argon2id

Suppose the legacy system used bcrypt and now stores two fields: **password_scheme** and **password_hash**. The goal is to verify bcrypt when needed, while **all new hashes** are created with Argon2id. This example omits database calls and session issuance; atomic updates are covered separately.

Install libraries:

~~~bash
pip install argon2-cffi bcrypt
~~~

~~~python
from dataclasses import dataclass

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class StoredPassword:
    scheme: str
    encoded_hash: str


class PasswordRecordError(Exception):
    """Invalid hash or unsupported algorithm."""


class PasswordResetRequired(Exception):
    """Cannot verify safely and compatibly."""


argon = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def hash_new_password(raw_password: str) -> StoredPassword:
    # The library generates a new salt for each hash.
    return StoredPassword("argon2id", argon.hash(raw_password))


def verify_and_prepare_upgrade(
    raw_password: str,
    stored: StoredPassword,
) -> tuple[bool, StoredPassword | None]:
    """Returns: (password matched, replacement record if upgrade needed)."""

    if stored.scheme == "argon2id":
        if not stored.encoded_hash.startswith("$argon2id$"):
            raise PasswordRecordError("Argon2id record has invalid format")
        try:
            argon.verify(stored.encoded_hash, raw_password)
        except VerifyMismatchError:
            return False, None
        except (InvalidHashError, VerificationError) as exc:
            raise PasswordRecordError("Invalid Argon2id hash") from exc

        if argon.check_needs_rehash(stored.encoded_hash):
            return True, hash_new_password(raw_password)
        return True, None

    if stored.scheme == "bcrypt":
        encoded_input = raw_password.encode("utf-8")

        # Many legacy bcrypt systems silently truncated input after 72 bytes.
        # Do not truncate during migration without knowing the original rule.
        if len(encoded_input) > 72:
            raise PasswordResetRequired("Legacy bcrypt input exceeds 72 bytes")

        try:
            matched = bcrypt.checkpw(
                encoded_input,
                stored.encoded_hash.encode("ascii"),
            )
        except (ValueError, UnicodeEncodeError) as exc:
            raise PasswordRecordError("Invalid legacy bcrypt hash") from exc

        if not matched:
            return False, None
        return True, hash_new_password(raw_password)

    raise PasswordRecordError("Unknown password scheme")
~~~

Points to verify in this example:

- For **Argon2id** records, the library verifies using the salt/m/t/p embedded in the hash string. **check_needs_rehash** compares against current configuration to decide whether an upgrade is needed.
- For **bcrypt** records, the library verifies the legacy hash; if valid, the newly entered password is hashed **directly** with Argon2id and a fresh salt. The legacy bcrypt hash is never fed as the password input to Argon2id.
- Only the two explicitly designed schemes are accepted. If your system has PBKDF2 or scrypt, implement dedicated verifiers matching the **real** formats along with compatibility tests; never write an arbitrary "guess the algorithm" branch.
- Corrupted hashes or missing algorithms differ operationally from wrong passwords: raise internal alerts and route to password reset, while external responses never leak account state.
- **bcrypt 72-byte limit:** older versions/libraries may have silently truncated bytes. An application unsure of exact legacy rules must not arbitrarily truncate current passwords and migrate under guesswork. This example routes inputs exceeding 72 bytes to a reset flow; if data and tests prove the legacy preprocessing rule, design a dedicated, risk-reviewed migration path.
- If bcrypt previously received a **pre-hash**, pepper, or normalized Unicode string, this snippet cannot be used verbatim: preserve exact legacy verification rules before computing Argon2id from the user's password.

For new systems, check against weak/leaked passwords, permit long passphrases and spaces, bound input size to prevent resource exhaustion, enforce consistent Unicode normalization if required by policy, and pass **the exact password value per published policy** into hash/verify functions.

### Quick Checks of Basic Properties

These tests use a synthetic password and assume legacy bcrypt processed inputs under the 72-byte limit:

~~~python
test_password = "ViDuMatKhauDuDai2026!"

legacy_hash = bcrypt.hashpw(
    test_password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")
legacy = StoredPassword("bcrypt", legacy_hash)

ok, upgrade = verify_and_prepare_upgrade(test_password, legacy)
assert ok and upgrade is not None
assert upgrade.scheme == "argon2id"

ok_again, another_upgrade = verify_and_prepare_upgrade(
    test_password, upgrade
)
assert ok_again and another_upgrade is None

bad, none_upgrade = verify_and_prepare_upgrade("mat-khau-sai", legacy)
assert not bad and none_upgrade is None

assert hash_new_password(test_password).encoded_hash != (
    hash_new_password(test_password).encoded_hash
)  # Unique salt for each hash.
~~~

The assertion checking two hashes differ has a tiny mathematical chance of salt collision, making it suitable for illustration rather than an absolute mathematical guarantee. Actual strength still depends on passwords, parameters, libraries, and login-flow defenses.

## 6. Atomic Data Updates: Preventing Overwrites During Concurrent Logins

If two devices log in simultaneously, or a user resets their password while a login request is rehashing, a plain write keyed only on **user_id** can overwrite a newer hash with a password verified from an **older record**.

The common solution is a conditional update (*compare-and-swap*, CAS) matching the full scheme/hash and/or record version:

~~~sql
UPDATE users
SET
    password_scheme = 'argon2id',
    password_hash = :new_hash,
    password_version = password_version + 1
WHERE id = :user_id
  AND password_scheme = :old_scheme
  AND password_hash = :old_hash
  AND password_version = :old_version;
~~~

**Only when exactly one row is updated** does migration apply to the verified record. If 0 rows are updated, the system must recheck state: the user may have changed/reset their password, or another request already upgraded the hash. **Never** blindly overwrite afterward; never issue a session based on superseded authentication state without revalidating against policy.

In real applications, a **password_version** column also marks password changes and coordinates session revocation. Design version-increment, re-authentication, and active-session policies consistently across all APIs.

### For Legacy and New Argon2id Hashes

A **password_hash** column sized to store the full PHC string already contains salt, parameters, and Argon2id output. You can store **password_scheme** to route across multiple algorithms, without duplicating salts or splitting PHC strings into segments unless required by a library. **Never store plaintext passwords or decryptable ciphertexts of passwords for migration convenience**.

## 7. Inactive Accounts, Password Resets, and Incident Handling

Login-driven migration only happens for accounts whose passwords were **successfully verified**. Long-inactive accounts keep legacy hashes until the user returns or the system executes a valid password reset flow.

Practical options:

| Group | Handling |
| --- | --- |
| Regularly active users | Rehash to Argon2id on completed login; track progress via record counts per scheme. |
| Infrequent users | Allow legacy verifiers for an approved window; notify ahead of end-of-support deadlines. |
| Long-inactive accounts | On return, route to a password reset or policy-compliant re-verification flow rather than retaining legacy algorithms indefinitely. |
| Unverifiable hashes or missing legacy pepper | Use account recovery channels; never skip hash checks or fall back to default salts/peppers. |
| High-risk algorithm/hash compromise | Consider forced resets, session revocation, risk containment, and incident response notifications. |

Password resets **must never** email original passwords or allow support staff to view passwords. Reset flows use strong random, short-lived, single-use tokens protected and validated for their exact purpose. The new password after reset must be hashed **directly with Argon2id** and a new salt.

**Peppers require dedicated handling:** If the legacy system applied an HMAC with an external pepper outside the DB, verifying legacy hashes may still require that key. When switching to Argon2id and rotating peppers simultaneously, manage **pepper_version**, store keys in a secret manager/HSM, and plan for accounts that do not return. Losing or leaking a pepper may force resets; neither pepper nor password can be inferred from old hashes.

### Avoid Confusing Migration with "Re-Encryption"

Symmetric encryption allows decryption when holding the key; data can be re-wrapped under a new key by design. **One-way password hashing** has no decryption operation. Therefore, you cannot take a table of bcrypt hashes and "run a batch job converting them to Argon2id" by reading the table without user passwords. Handling inactive accounts in bulk generally requires a **password reset campaign**, not a background hash-conversion job.

## 8. Phased Rollout and Safe Rollback

A multi-step deployment strategy reduces compatibility bugs and mass lockouts.

| Phase | Action | Transition criterion |
| --- | --- | --- |
| **0. Preparation** | Inventory schemes, design schema, benchmark Argon2id, test login and recovery performance. | Legacy hash variants and target policy clearly identified. |
| **1. Deploy read capability** | Roll out app version able to **verify both legacy and Argon2id**, temporarily keeping old write mode if fleet sync is needed. | Every instance, password job, and login API understands Argon2id. |
| **2. Switch new writes** | Enable Argon2id for registration, changes/resets; enable rehash on successful login. | No instances remain on read paths that only understand legacy hashes. |
| **3. Monitor migration** | Watch scheme ratios, rehash counts, verification errors, CAS conflicts, latency, and resources. | Error rates normal; load capacity meets targets. |
| **4. Sunset legacy** | Set deadlines for unmigrated records; prompt resets or enforce resets where needed. | No active accounts depend on legacy verifiers, or valid reset paths exist. |
| **5. Remove legacy** | Stop writing, remove legacy verifiers/libraries/secrets and obsolete transition data. | Compatibility policy, backups, and recovery runbooks approved. |

**Rollbacks must remain compatible with already-written data.** Once any instance creates an Argon2id hash, rolling back to an app version that **only understands bcrypt/PBKDF2** will lock that account out of logging in. Deploying Argon2id read support before enabling writes is therefore crucial. If a deployment incident occurs, you can pause **automatic rehashing** or throttle traffic while keeping Argon2id verification enabled; **never downgrade new Argon2id hashes back to weaker algorithms** solely for rollback convenience.

During migration, registration services, password-change endpoints, mobile flows, support workers, and admin APIs may all share the user table. Every code path that **writes or verifies passwords** must follow consistent policy. If one old write path continues creating bcrypt hashes after cutover, legacy records will creep back up even while the main web flow works properly.

## 9. Pre-Release Testing

When migration touches the authentication layer, test both **functional correctness** and **operational behavior under load**.

| Case | Expected result |
| --- | --- |
| Legacy bcrypt account, valid password | Verifies via bcrypt, creates new Argon2id hash, CAS succeeds, completes auth. |
| Legacy bcrypt account, wrong password | Fails; **no** rehash or record modification. |
| New Argon2id account, valid password | Verifies successfully; no rehash if parameters meet policy. |
| Low-cost Argon2id account | Verifies using old PHC params, then rehashes with current params. |
| Different salts for identical password | Two Argon2id hashes normally yield different strings; both verify successfully. |
| Concurrent password change during rehash | CAS fails for the stale record; does not overwrite newer password or issue session from stale state. |
| Corrupted hash / unknown scheme | Fails closed without arbitrary algorithm guesses; internal alert and reset flow. |
| Non-existent account | Generic failure message; handle timing differences to reduce account enumeration. |
| Legacy whitespace/Unicode | Verifies accurately per actual legacy data rules; new hash stores verified password per clear policy. |
| Legacy bcrypt with input over 72 bytes | Compatible/password-reset path per tested rule; never silently truncate input. |
| Many concurrent login requests | Bounded CPU/RAM, rate limiting, bounded queues, and no severe error spikes. |
| Rollback while Argon2id hashes exist | Rolled-back version's verifier still reads Argon2id. |

Do not measure security by how many milliseconds a single hash request takes. Verify **p95/p99 latency**, CPU, RAM, concurrent hashes, rehash rates, and queue wait times. With Argon2id m = 64 MiB, 40 concurrent operations can require nearly **2.5 GiB of RAM** for hashing memory alone, excluding service overhead.

For login protection, maintain HTTPS/TLS, rate limiting, account-enumeration mitigations (generic messages and timing parity), appropriate MFA, secure cookies/sessions, and input bounds so oversized requests cannot exhaust resources. **API rate limiting does not prevent offline hash cracking** if a database copy is stolen.

### Metrics to Monitor

- **Hash distribution by scheme/cost:** bcrypt, PBKDF2, scrypt, Argon2id, upgraded-parameter Argon2id.
- **Successful rehashes and CAS conflicts:** helps spot write paths still creating legacy hashes or concurrency issues.
- **Safely grouped error types:** wrong password, corrupted hash, missing secret, rate limited, reset required; never log passwords or full hashes into telemetry.
- **Latency and resources:** verify p50/p95/p99, CPU, RSS RAM, concurrent verifications, and timeout rate.
- **Long-inactive account ratio:** informs deadlines for retiring legacy verifiers and sizing recovery channels.

## 10. Real-World Scenario: Moving from bcrypt to Argon2id

A service has used bcrypt for years and wants to adopt Argon2id. The development team plans to swap the hash function in the registration API and immediately delete the bcrypt library.

That approach would break logins for **all existing users**: the database still holds bcrypt hashes, and an Argon2id verifier cannot validate them. Instead, the service must support reading both formats during a transition period.

Suppose user Minh has a bcrypt record:

~~~text
Before migration:
password_scheme = bcrypt
password_hash   = <old-bcrypt-hash>
~~~

Minh logs in with the right password. The server verifies via bcrypt exactly as the legacy app did. After completing authentication, the server invokes Argon2id on the **newly submitted** password, generates a new salt, and writes:

~~~text
After migration:
password_scheme = argon2id
password_hash   = <new-PHC-Argon2id-with-salt-and-m-t-p>
~~~

On the next login, the system uses Argon2id directly. If m/t needs raising a few years later, the application simply verifies the old Argon2id hash and rehashes with the new parameters when appropriate. Minh does not need to know the backend algorithm changed; however, users who do not log in during the migration window may be required to reset their passwords before bcrypt support is retired completely.

### Migration Implementation Checklist

1. **Inventory** all legacy algorithms, salts, parameters, input preprocessing, and peppers.
2. **Select Argon2id and benchmark** m/t/p on target infrastructure, including concurrent load.
3. **Deploy dual verifiers first** before the application starts writing Argon2id hashes.
4. **Write new hashes using Argon2id**, generating fresh salts and storing standard formats with complete metadata.
5. **Rehash only after valid password verification**, using the newly submitted password, never using the old hash as a password.
6. **Update via CAS**, handling password change/reset races and never issuing sessions on stale state.
7. **Time-box legacy support**, providing a reset flow for inactive or unverifiable accounts.
8. **Monitor and maintain compatible rollbacks**, never putting passwords, peppers, or hashes into logs.
9. **Keep login defenses intact:** rate limits, MFA, TLS, session protection, and DoS controls.

**Key takeaway:** Migrating to Argon2id is a transition in **how passwords are verified and how hashes are written**, not a one-way batch conversion from old hashes. Success requires time-bounded compatibility with legacy data, creating new hashes from verified passwords, well-benchmarked cost parameters, and a plan for accounts that have not yet returned.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Consult library documentation, security requirements, and current operational policies before finalizing deployment parameters.
