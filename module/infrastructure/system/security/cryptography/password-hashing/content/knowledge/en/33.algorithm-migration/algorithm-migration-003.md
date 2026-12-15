# Rehash on Login: Upgrading Password Hashes Safely Per Account

## 1. What Is Rehash on Login?

**Rehash on login** (*opportunistic rehash*) is a strategy that **upgrades a password hash record immediately after the application successfully verifies the plaintext password entered by the user**. Rather than forcing everyone to change passwords simultaneously just to switch algorithms, the system uses a valid authentication event to compute a **new hash from the verified plaintext password just received**, using the current algorithm, a fresh salt, and current cost parameters.

For example, an account holds a bcrypt record from years ago. When the user enters the correct password, the server verifies it using **bcrypt and the old record's cost/salt**. The server can then generate an **Argon2id record with a fresh random salt** and replace the bcrypt record via a conditional update. Subsequent logins use Argon2id; the user's password **remains unchanged**.

The **"Rehash on Login"** lesson belongs to the **Algorithm Migration** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, tuning computational cost, upgrading hashes, and securing login flows. Rehash on login turns that knowledge into a **controlled, incremental transition plan** without requiring users to hand over passwords for batch jobs.

### After This Lesson, You Will Be Able To

- Explain **when a rehash is needed**, when only verification is needed, and why hashes cannot be upgraded without the original password.
- Design a **verifier that reads multiple formats** while a **writer creates only the current format**, never falling back to weak algorithms.
- Distinguish upgrading an **algorithm**, increasing a **work factor**, changing a **salt**, rotating a **pepper**, and **changing a password**.
- Use **CAS/optimistic locking** so rehashing never overwrites concurrent password changes or resets.
- Decide when to rehash relative to **MFA** without storing plaintext passwords in pending sessions.
- Build a reader-first rollout plan, canary, rollback strategy, inactive-account handling, and metrics.
- Test malformed formats, Unicode inputs, KDF load, credential races, KMS outages, and login sessions.

## 2. Why Not Use a Batch Command to Convert All Hashes?

In a properly designed system, the database **does not contain plaintext passwords**. It contains records such as:

```text
Argon2id: algorithm + version + m,t,p + salt + tag
bcrypt:   variant + cost + salt + digest
PBKDF2:   PRF + iterations + salt + derived key
scrypt:   N,r,p + salt + derived key
```

Password KDFs are **one-way functions**: from an old record, you cannot reverse-derive the original password to compute a hash under a different algorithm. Therefore:

```text
Wrong: new_hash = Argon2id(old_bcrypt_hash, new_salt)
Right: verify(old_record, candidate_password) == MATCH
       new_hash = Argon2id(candidate_password, fresh_salt, new_profile)
```

In the wrong approach, `Argon2id(old_bcrypt_hash)` hashes the **old hash string**, not the user's password. It cannot be verified with the original password under the new protocol unless a complex, separate layered scheme is implemented—which is not standard migration.

### Comparing Migration Strategies

| Strategy | Needs Plaintext Password? | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Rehash on successful login** | Yes, from the valid request itself. | Gradual transition, usually avoids forcing users to change secrets. | Accounts rarely logging in keep old hashes. |
| **Rehash on password change/reset** | Yes, the **new** password the user sets. | Applies new policy and fresh salt immediately; no need to preserve old algorithm for the reset record. | Requires valid password change/recovery flows. |
| **Force reset for legacy cohort** | Yes, when the user sets a new password. | Eliminates records that cannot/should not be verified. | User friction, increased helpdesk load, and recovery risk. |
| **Batch KDF over old hashes** | No plaintext. | Can add complexity protecting an old verifier in specialized architectures. | **Not** a direct password rehash; must not be counted as standard migration. |
| **Wait indefinitely** | No. | Minimal immediate system changes. | Preserves security debt; weak records may persist forever. |

For most applications, the practical solution combines **rehash on login**, **a writer creating only new hashes**, **controlled resets for inactive accounts**, and an approved **legacy algorithm retirement milestone**.

## 3. When Does a Record Need Rehashing?

A hash does not require updating merely because it is "old"; compare it against the **approved writer policy** and actual protective strength.

| Signal | Example | Decision |
| --- | --- | --- |
| **Old algorithm** | Legacy bcrypt/scrypt/PBKDF2 while current writer is Argon2id. | Rehash after legacy verifier matches. |
| **Work factor below current standard** | Old Argon2id `m,t,p` or low bcrypt cost. | Create a new record under current profile after verification. |
| **Old format/algorithm version** | PHC Argon2id version/profile no longer issued. | Verify under control, then transition via new writer. |
| **Historical salt or format** | Format missing metadata or overly short salt yet still safely verifiable. | If verification is still allowed, rehash with fresh salt; otherwise reset. |
| **Pepper/key version changed** | Record references an old key ID. | Architecture-dependent; requires original password or separate rotation process. |
| **Hash already matches current writer profile** | Argon2id v19 with approved parameters. | Do not rehash just because a login occurred. |
| **Corrupted/unrecognized record** | Missing salt, abnormal cost, or unknown scheme. | **Fail closed**; do not guess an algorithm and rehash. |

**Rehashing differs from changing passwords:** the user continues using the same secret. Only when evidence shows password compromise, policy non-compliance, or account takeover should you consider **forcing a different password**. Rehashing does not make an easily guessed or leaked password stronger; it only **raises offline guessing cost against the new record**, provided the secret isn't exposed elsewhere.

## 4. Standardizing Formats and Separating Reader from Writer

A secure migration system has **two roles**:

- **Reader/verifier**: supports existing records, each bound to its exact scheme/version/salt/cost and resource bounds.
- **Writer**: creates new records using only **one approved current profile**. Never fall back to an old hash on errors or missing libraries.

### Self-Describing Format

A PHC-formatted Argon2id string looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
```

`<...>` are merely placeholders; real records are generated by the cryptographic library. Store enough algorithm, version, parameter, salt, and digest info for the verifier to parse. Bcrypt normally uses a prefix/cost format, whereas PBKDF2/scrypt may need an explicit custom schema depending on the application.

| Record Field | Purpose | Pre-Verify Checks |
| --- | --- | --- |
| `scheme` / `version` | Select right verifier and encoding rules. | Accept allowlist only; never trust client-supplied fields. |
| `salt` | Restore KDF input used when record was created. | Validate format and valid length per historical profile. |
| `cost` / `m,t,p` / `N,r,p` | Apply exact stored cost. | Bound profile to prevent oversized/invalid DoS parameters. |
| `hash/tag` | Compare verification output. | Valid length/encoding; never expose in API/logs. |
| `password_version` | Guard against concurrent updates. | Server-updated trusted version number. |
| `pepper_key_id` (if any) | Pick verification key still in transition window. | Constrained by policy; missing key must fail closed. |

**Mistake to avoid:** if Argon2id verification mismatches, trying bcrypt/PBKDF2/MD5 "just in case." Every account/record must identify its scheme from **server-side metadata**; verification failure is not a signal to try weaker algorithms.

## 5. Standard Rehash-on-Login Flow

```mermaid
flowchart TD
    A["POST login: account + password over TLS"] --> B["Rate limit, body limit, load credential"]
    B --> C["Validate scheme/cost/format in allowlist"]
    C --> D["Verify candidate against old hash record"]
    D --> E{"Password matches?"}
    E -- "No" --> F["Generic login error, log safe metadata"]
    E -- "Yes" --> G{"Record needs upgrade?"}
    G -- "No" --> H["Complete MFA/account policy"]
    G -- "Yes" --> I["Create new hash from verified password, fresh salt"]
    I --> J["CAS old record + password_version"]
    J --> K{"CAS succeeded?"}
    K -- "Yes" --> L["Record migration, containing no secrets"]
    K -- "No" --> M["Do not overwrite; reload state if needed"]
    L --> H
    M --> H
    H --> N["Issue session only after all factors pass"]
```

**Processing order must align with MFA policy:** the diagram shows rehashing **right after password match**, while the plaintext password is still in scope. **Rehashing a credential record does not grant login access.** If MFA is mandatory, the system still issues only a **least-privilege pending challenge** until MFA passes.

### Why Rehash Before MFA Completes?

Plaintext passwords are only available right when submitted. Waiting until MFA finishes before rehashing often leads applications into **storing passwords in pending MFA states, sessions, Redis, queues, or cookies** for several minutes—extending secret exposure and creating extra copies.

A pragmatic, policy-approved approach:

1. **Verify password** against the stored record.
2. If the hash is outdated, **compute the new Argon2id hash immediately while the password is in memory** and CAS-update the record.
3. **Clear/minimize the lifetime** of application-controlled password buffers.
4. Start/continue the MFA flow; **never** issue a full session until all factors pass.

An attacker who knows the correct password without MFA might trigger a single hash upgrade, yet **gains no access**. This is acceptable for some systems; combine it with auditing, anti-DoS controls, and handling for account locks/password changes during MFA wait.

**If policy forbids changing credentials before full MFA:** never keep plaintext around while waiting. You can **prompt the user to re-enter the password** after completing MFA, or migrate only inside authenticated password-change flows, accepting that some sessions remain unmigrated. Never persist plaintext passwords in pending state by default.

### What Not to Do After a Password Match

- Never write the password to `pending_mfa`, sessions, job queues, or telemetry "to rehash later."
- Never treat a password match as enough to issue a data-access JWT/session while MFA is unfinished.
- Never require rehash write success to permit login if the failure is solely a **migration write issue**, unless policy mandates it; separate verification errors, KMS errors, and CAS conflicts.
- Never emit events containing plaintext or full hash records.
- Never assume rehash succeeded just because the hash function didn't throw; confirm the DB update **committed**.

## 6. Python Example: Legacy Verifier and Argon2id Writer

The snippet below illustrates **verifier selection and rehash detection**. It includes a current scheme `argon2id-current` and a historical PBKDF2-HMAC-SHA256 record in a **known hypothetical format**. The old PBKDF2 parameters here are **not recommended for new passwords**.

```python
from dataclasses import dataclass
import hashlib
import hmac
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type


@dataclass(frozen=True)
class Credential:
    account_id: str
    scheme: str
    password_hash_record: str
    password_version: int
    legacy_eligible: bool


@dataclass(frozen=True)
class VerifyOutcome:
    matched: bool
    needs_rehash: bool


class UnsupportedCredential(ValueError):
    pass


class CredentialVerifierUnavailable(RuntimeError):
    pass


writer = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # 64 MiB; illustrative profile.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Two specific Argon2id profiles assumed to exist.
# Production must approve allowlists from real data inventory.
ARGON2_PROFILES = {(65536, 3, 1), (32768, 3, 1)}
ARGON2_PHC = re.compile(
    r"\A\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]{16,64}\$[A-Za-z0-9+/]{20,128}\Z"
)

# Hypothetical format: pbkdf2-sha256-v0$100000$<32 hex salt>$<64 hex dk>
PBKDF2_RECORD = re.compile(
    r"\Apbkdf2-sha256-v0\$(\d{1,7})\$([0-9a-f]{32})"
    r"\$([0-9a-f]{64})\Z"
)
LEGACY_PBKDF2_ITERATIONS = {100_000}  # Only to verify old records.


def check_argon2_profile(record: str) -> None:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedCredential("malformed_argon2_record")
    match = ARGON2_PHC.fullmatch(record)
    if match is None:
        raise UnsupportedCredential("unsupported_argon2_format")
    profile = tuple(map(int, match.groups()[:3]))
    if profile not in ARGON2_PROFILES:
        raise UnsupportedCredential("disallowed_argon2_cost")


def verify_legacy_pbkdf2(candidate: str, record: str) -> bool:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedCredential("malformed_legacy_record")
    match = PBKDF2_RECORD.fullmatch(record)
    if match is None:
        raise UnsupportedCredential("unsupported_legacy_format")
    iterations = int(match.group(1))
    if iterations not in LEGACY_PBKDF2_ITERATIONS:
        raise UnsupportedCredential("disallowed_legacy_cost")

    salt = bytes.fromhex(match.group(2))
    expected = bytes.fromhex(match.group(3))
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8", "strict"),
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected)


def verify_existing(credential: Credential, candidate: str) -> VerifyOutcome:
    if type(candidate) is not str:
        raise ValueError("invalid_candidate_type")
    candidate_bytes = candidate.encode("utf-8", "strict")
    if len(candidate_bytes) > 1024:  # Illustrative cap, do not truncate.
        raise ValueError("candidate_too_large")

    if credential.scheme == "argon2id-current":
        check_argon2_profile(credential.password_hash_record)
        try:
            ok = writer.verify(credential.password_hash_record, candidate)
        except exceptions.VerifyMismatchError:
            return VerifyOutcome(False, False)
        except (exceptions.InvalidHashError, exceptions.VerificationError) as exc:
            raise CredentialVerifierUnavailable("argon2_verify_error") from exc
        return VerifyOutcome(ok, ok and writer.check_needs_rehash(
            credential.password_hash_record
        ))

    if credential.scheme == "pbkdf2-sha256-v0":
        if not credential.legacy_eligible:
            raise UnsupportedCredential("legacy_not_allowed")
        ok = verify_legacy_pbkdf2(candidate, credential.password_hash_record)
        return VerifyOutcome(ok, ok)

    raise UnsupportedCredential("unknown_password_scheme")


def create_new_argon2_record(verified_password: str) -> str:
    # Call only with verified password or policy-compliant new password.
    # argon2-cffi generates a salt using a secure random source.
    return writer.hash(verified_password)
```

### Limitations of the Illustrative Code

- Requires `argon2-cffi`; **not a complete production endpoint**. Lacks database, TLS, MFA, rate limits, resource synchronization, CAS, logging policy, or migration deadlines.
- `ARGON2_PROFILES` shows only an example allowlist; production must verify decoded salt/tag lengths, PHC version, library policy, and **actual approved profiles**. Regex does not replace full library parsers/verifiers.
- `legacy_eligible` must be metadata **from trusted inventory/migration tracking**; clients must never pass a flag enabling legacy.
- `100_000` is a **hypothetical old profile**, not a recommended PBKDF2 iteration count for new systems.
- Never try multiple encodings/normalizations merely because verification failed. Legacy record input rules must reflect how the old system hashed passwords.
- Real implementations must enforce legacy time limits; once expired or untrusted, use protected reset/recovery.
- Limit concurrent KDF operations, avoid overly RAM/CPU-hungry profiles, and never log candidate passwords, peppers, or hash records.

### Why Doesn't `check_needs_rehash` Handle Every Case?

`argon2-cffi`'s `PasswordHasher.check_needs_rehash(record)` compares an Argon2 record against the hasher object's current profile. It **does not auto-convert** PBKDF2/bcrypt/scrypt records; you need **scheme branching** and custom policy logic.

For records that used special peppers/prehashes/encodings, checking `m,t,p` alone is insufficient. When key IDs, normalization rules, or input preprocessing change, metadata and migration logic must account for them. Conversely, avoid rehashing on every login by mistakenly comparing random salts against a "canonical string."

## 7. Updating Records with CAS to Prevent Races

Suppose:

```text
Request A: Logs in with valid old password -> prepares Argon2id rehash
Request B: Valid password reset -> saves hash of new password
Request A: Unconditional UPDATE -> overwrites new password
```

This is a critical bug: a user who just changed/reset their password can have their old password restored, even though the application never stored plaintext. Use **compare-and-swap (CAS)** or optimistic locking on version and current record.

### Suggested Schema

```sql
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_scheme     TEXT NOT NULL,
    password_hash_record TEXT NOT NULL,
    password_version    BIGINT NOT NULL DEFAULT 1,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This is merely a **schema skeleton**, lacking foreign keys, scheme constraints, auditing, or encryption at rest; add those controls per actual architecture.

### Conditional UPDATE

```sql
-- :... must be bound parameters; run only after verifying old record
-- and computing new_hash with current writer.
UPDATE account_credentials
SET password_scheme = 'argon2id-current',
    password_hash_record = :new_hash,
    password_version = password_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_old_scheme
  AND password_hash_record = :expected_old_record
  AND password_version = :expected_old_version;

-- 1 row: migration committed successfully.
-- 0 rows: record changed mid-flight; never blindly UPDATE.
```

**Avoid holding a DB transaction/row lock for the entire duration of Argon2id computation** whenever possible. Compute the new hash outside long locks, then perform a brief CAS. If the app stores password history, audit events, or other migration state, update consistent components within the **same transaction** or a tightly bound workflow.

### When CAS Returns 0 Rows

Another login may have rehashed first, or a password change/reset modified the credential. You must:

1. **Never overwrite** the new record.
2. Re-read state and distinguish an already-migrated record from a password change or account lock.
3. Evaluate whether the active login is still eligible for a session. If the password was reset or the account was just locked, never issue a session based on the stale snapshot.
4. Never re-verify with another KDF or use the old password to revert a reset.
5. Emit a `rehash_cas_conflict` metric containing no plaintext/digests.

**Do not treat a CAS conflict as "wrong password"** if the password actually verified earlier; equally, do not assume it means login can proceed regardless of credential changes.

## 8. Creating a New Hash Requires a Fresh Salt and Current Profile

Rehashing must use the **just-verified** original password, not the old digest. Argon2's `PasswordHasher.hash` API generates a random salt automatically; if using another library, verify its salt-generation rules. Never reuse the old record's salt just to "keep the hash consistent."

| Target Algorithm | Key Parameters | Operational Notes |
| --- | --- | --- |
| **Argon2id** | Memory `m`, time `t`, parallelism `p`, salt/tag length, version. | Control peak RAM and concurrent tasks. |
| **scrypt** | `N,r,p`, salt, and dkLen. | Memory-hard; bound `N,r,p` to prevent DoS. |
| **bcrypt** | Cost, prefix/version, salt; library-dependent input limits. | Many implementations examine only the **first 72 bytes**; plan special migration checks. |
| **PBKDF2-HMAC** | PRF, iteration count, salt, derived-key length. | CPU cost and compatibility/compliance requirements; requires benchmarks and policy. |

**No single immutable cost figure** is right for every production setup. Choose profiles from approved security guidelines, current libraries, hardware, and benchmarks. During periodic cost bumps, rehash on login can run even **without changing algorithms** (e.g., older Argon2id m/t/p to a higher profile).

### Distinguishing Salting, Peppering, and Migration

- **Salt:** a **non-secret** random value unique to each new hash record; stored alongside the record.
- **Pepper:** a service-level secret if used by the architecture, typically stored outside the credential database; may have a key ID/version and requires key-rotation management.
- **Hash record:** sensitive data, not plaintext; avoid dumping full values to logs/tracing.
- **New password:** when a user changes their password, it is not a rehash; enforce new password policies and generate a new hash.

Changing a pepper may require the **original password** to regenerate the verifier depending on pre-hash/post-hash design; some HMAC constructions allow separate key rotation if needed materials are preserved. **Do not assume** `rehash on login` serves as a complete rotation mechanism for every pepper design.

## 9. Performance Challenge: Verify + Rehash in the Same Request

Normally a login only runs a KDF **verify**. When an upgrade is needed, the app computes an additional **new KDF**; during some phases it may also check password history or complete MFA. Hence migration increases CPU/RAM and latency.

### RAM Budget Example

Suppose the writer uses Argon2id with `m=65536 KiB` (64 MiB). With **8** concurrent rehashes, primary working memory alone can reach:

\[
8 \times 64\ \mathrm{MiB} = 512\ \mathrm{MiB}.
\]

That excludes legacy KDF verification, application heap, TLS, thread stacks, GC, DB drivers, and native runtime overhead. If container RAM limits are near this level, OOM risk arises.

### Required Controls

1. **Rate-limit before KDF** by account, network source, and risk signals to defend against online guessing and forced mass-rehash triggers.
2. **Shared KDF concurrency budget** across login, registration, change/reset, and rehash; avoid separate per-endpoint semaphores whose sum exceeds RAM.
3. **Bounded queues** with timeouts/load shedding; never enqueue plaintext passwords into unprotected distributed queues.
4. Benchmark **legacy verify + Argon2id writer** combined, not Argon2id in isolation.
5. Monitor p50/p95/p99 latency, CPU, RSS, queue depth, CAS conflicts, and DB impact.
6. Deploy **canary/feature-flagged rehash** or upgrade rate-limiting with explicit policies when budgets are exhausted.
7. Never silently lower the **target** cost to "boost migrated percentage"; that leaves new records weak.

### What If Verification Succeeds But Resources Are Insufficient to Rehash?

Policy may allow **proceeding with login per MFA rules and deferring migration** if the error is strictly resource exhaustion for the upgrade step, logging an event to retry next time. **Never** defer password verification or MFA, and never issue sessions when account/credential state is invalid.

If KDF writer or KMS/pepper failures threaten **overall verification capability**, classify them separately and **fail closed** when authentication cannot be assured. Approve policies before incidents occur instead of catching errors arbitrarily and returning success.

## 10. Special Cases: bcrypt, Unicode, Prehashing, and Legacy

### bcrypt and Input Limits

In many bcrypt versions, at most **72 input bytes** are processed; some libraries **reject** longer passwords instead of truncating. If records were created by a truncating library, **you cannot simply take a long password just verified by bcrypt and claim all bytes were proven**: bytes past the limit may not have participated in the legacy check.

Accounts with this exposure require a **special migration workflow**. For example, ask users to **set a new password** after appropriate authentication, rather than automatically treating the full long candidate as a secret proven by the old record. Policy must document handling of oversized passwords, Unicode, and user messaging.

### Unicode and Password Representations

Two visually identical strings can have different code point/byte sequences. Older systems might have applied NFC, NFKC, trimming, or another encoding, while the new system uses raw UTF-8. Safe migration requires:

- Knowing the **exact old rule** when verifying legacy records, without trying every normalization to boost match chances.
- Maintaining a **documented, consistent input rule** for the new writer.
- Avoiding silent `trim()`/lowercase/truncation before hashing.
- Testing passwords with Vietnamese diacritics, combining characters, leading/trailing spaces, NUL per library limits, and byte lengths.
- Considering a **forced password reset** when equivalence between old and new rules cannot be proven.

### Overly Weak Legacy Hashes or Missing Metadata

With unsalted MD5/SHA-1 or records missing metadata, offline guessing risk may outweigh what MFA or rate limits can compensate. Evaluate whether to allow verification during a **very brief exception window** or force an immediate reset. Never "guess" salts/encodings/PRFs and let users through.

**A strong password KDF does not protect against credential stuffing** if adversaries already have plaintext from another service. Keep MFA, rate limits, and anomaly detection active during rehashing rather than treating migration as a replacement.

## 11. Multi-Version Deployment: Reader First, Writer Later

Rehash on login can create **records in the new format mid-request**. If a subset of app servers still runs code that understands only the old format, users will experience **intermittent login failures** depending on which node handles their request.

```mermaid
flowchart LR
    A["Inventory current records/schemes"] --> B["Deploy reader supporting old + new"]
    B --> C["Confirm all nodes/workers/regions compatible"]
    C --> D["Enable new writer + rehash canary"]
    D --> E["Monitor verify errors, migrations, RSS"]
    E --> F{"Stable?"}
    F -- "Yes" --> G["Gradually increase rehash percentage"]
    F -- "No" --> H["Disable writer/rehash, keep reader compatible"]
    G --> I["Handle unmigrated accounts"]
    I --> J["Retire legacy verifier once eligible"]
```

### Rollout Plan

1. **Inventory:** count accounts by scheme/profile, active/inactive breakdown, writer versions, and required metadata.
2. **Reader-first:** ship verifiers reading both legacy and new Argon2id, keeping **new-format writes disabled** until every relevant consumer is upgraded.
3. **Canary:** enable rehash for a small slice; inspect KDF costs, CAS, MFA, API errors, database impact, and logging.
4. **Gradual rollout:** ramp up per region/instance, preventing writer config drift outside policy.
5. **Catch-up:** track infrequently logging-in accounts; prepare controlled reset/recovery campaigns before deadlines.
6. **Decommission:** once few or no legacy records remain, disable old verifiers and retire dependent configs/keys through an approval workflow.

### Rollback Is More Than Reverting to an Old Binary

Once the new build writes Argon2id hashes, rolling back to a binary understanding only bcrypt will **fail to read newly created credentials**. Therefore:

- Keep **dual-format reader compatibility** throughout the rollback window.
- Allow disabling **new hash creation/rehashing** via protected feature flags without disabling verification of already-created hashes.
- Avoid "rolling back the database to a backup," which discards valid password changes/resets since the snapshot.
- If schema changes are needed, design multi-version compatibility or explicit migrations; never drop old salt/cost metadata early.
- Rehearse rollbacks using test accounts that are **already rehashed** and accounts **not yet rehashed**.

## 12. Accounts Not Logging In: An Unavoidable Limit

Rehash on login upgrades only accounts that **actually supply the right password**. For users inactive for months or years, old records remain untouched.

| Account Group | Appropriate Measures | Risks to Avoid |
| --- | --- | --- |
| Frequent logins | Rehash after valid verify and CAS. | Sudden KDF/rehash load spikes. |
| Long inactive | Notify, prompt recovery/reset before legacy cutoff. | Phishing emails impersonating reset notices. |
| Admin/high-privilege accounts | Prioritize phishing-resistant MFA, evaluate early reset and risk review. | Leaving extremely weak hashes alive because rarely used. |
| Service/non-interactive accounts | Review credential type and move to tokens/keys/mTLS/managed identities. | Assuming bots will "log in" to auto-rehash. |
| Suspected compromised accounts | Incident response, revoke sessions, reset credentials as needed. | Rehashing a leaked password and considering the incident closed. |

There is no need to force **arbitrary periodic password changes** based solely on time; however, when an old algorithm is disallowed or high-risk evidence exists, **targeted migration or reset** is justified. Provide protected recovery channels and avoid bypassing MFA on dormant accounts via easily researched personal questions.

## 13. Combining with Breached Password Detection

Rehashing addresses **how passwords are stored**, while breach-list checking addresses **how guessable or already-exposed the password itself is**.

- When users **register/change/reset** passwords, check new candidates against breached/common password feeds per policy.
- If a password verified at login also appears on a breach list, prompt/require a password change via a secure flow—**do not merely rehash the exposed secret**.
- You cannot scan Argon2id/bcrypt DB records by comparing strings against a SHA-1 corpus; you need the **candidate plaintext at a valid interaction point**, or use other incident signals.
- Never store extra unsalted `SHA256(password)`/SHA-1 columns alongside accounts for periodic scanning; that recreates a fast offline-crackable verifier store.
- If the breach API errors out, distinguish `MATCH`, `NO_MATCH`, and `UNAVAILABLE`; never treat source failures as "password is safe."

### Does Rehashing Protect Against an Already-Exposed Password?

No. If attackers already possess plaintext from phishing, logs, or another breach, upgrading bcrypt to Argon2id **does not make that password secret again**. You need password changes, session management, MFA, rate limits, and incident response.

## 14. Login Sessions, MFA, and Concurrent Credential Changes

A real application flow must separate **three events**:

```text
password verified
    |
    +--> optional rehash record with CAS (no privileges granted)
    |
    v
pending MFA / risk checks
    |
    v
fully authenticated session
```

Upon completing MFA, the server must verify **the account still has login permission**, the challenge belongs to that exact account, and credential version/session conditions remain valid. If the password was just reset, the account was locked, or the MFA factor was revoked, never issue a session from stale pending state without re-evaluating.

### Concurrency Cases to Consider

| Concurrent Events | Risk | Mitigation |
| --- | --- | --- |
| Two logins rehash same record simultaneously | Double KDF cost; one CAS hits 0 rows. | CAS, idempotent outcome, rate limit, avoid false failure reporting. |
| Login rehash and password change | Rehash overwrites new password. | CAS on old hash + version; recheck state before issuing session. |
| Login rehash and reset/recovery | Pending MFA from old password grants access after reset. | Credential version/session policy, revoke pending challenges, recheck account. |
| Login rehash and account lock | Rehash commits yet session shouldn't be granted. | Rehash grants no privilege; auth policy checks status at final step. |
| Mixed instances with different writer profiles | Hashes ping-pong up/down or diverge. | Shared policy version, startup validation, config drift alerts. |
| Rehash and pepper rotation | Unclear which key ID verifies/writes. | Versioned verifiers, rotation plan, keep valid keys through transition. |

**Do not mechanically use `password_version` for session validity.** A rehash increments version **without changing the password**; if the system treats every version bump as a password reset and revokes all sessions, it can cause unnecessary mass logouts. Distinguish **credential material version**, **secret-changed/authentication epoch**, and **hash-migration version** architecturally, and define clearly which invalidates pending states/sessions.

## 15. Logging, Monitoring, and Migration Closure Plan

Metrics should track progress and detect issues **without collecting secrets**:

| Metric / Event | Meaning | Must Never Log |
| --- | --- | --- |
| `credential_count_by_scheme` | Remaining ratio of Argon2id/bcrypt/scrypt/PBKDF2 records. | Full password hash record, salt, user password. |
| `rehash_attempted` | Number of decisions to generate a new record. | Plaintext candidate, OTP, pepper. |
| `rehash_committed` | Successful CAS count, with version/profile metadata. | Full new PHC string. |
| `rehash_cas_conflict` | Contention with concurrent logins/changes/resets. | Old/new hashes or secret data. |
| `legacy_verify_error` | Unsupported, malformed, or abnormal-cost records. | Full record; avoid account enumeration in public responses. |
| `kdf_latency_p95/p99` | Verification/rehash latency per profile. | Passwords or request bodies. |
| `kdf_peak_rss` / `jobs_inflight` | Monitor instance memory/concurrency. | Secrets in heap dumps/diagnostics. |
| `migration_deadline_remaining` | Time left before disabling legacy. | Emails or account lists in metric labels. |

### Evaluating and Retiring Legacy Verifiers

A migration plan can be divided into milestones:

1. **Start:** inventory records, owners, risk assessment, writer profile, and permitted legacy profiles.
2. **Reader stability:** every node reads old and new records, with no fallbacks outside the allowlist.
3. **Upgrade:** enable rehash on login, monitor conversion rates and KDF budgets.
4. **Backlog cleanup:** notify dormant cohorts, support resets/recovery, and handle privileged accounts.
5. **Retire legacy:** halt weak-scheme verification once approved conditions are met; don't preserve old code forever for a handful of inactive accounts.
6. **Audit closure:** prove writers produce only new records, legacy readers are disabled, old keys/configs are properly retired, and rollback builds are updated.

**No single default completion percentage** (like 99%) suits every system. One unmigrated critical admin account can matter far more than many inactive customer accounts. Closure criteria must rest on **risk owners and sensitivity**, not raw counts alone.

## 16. Common Mistakes When Implementing Rehash on Login

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Rehashing the old hash string instead of the password. | New record cannot verify original password under the new scheme. | Rehash only from the verified candidate. |
| Using current writer profile to directly verify legacy records, ignoring old cost/salt. | Legitimate users rejected or parser errors. | Select exact verifier, profile, and salt from the record. |
| If Argon2id fails, try MD5/bcrypt. | Introduces downgrades and ambiguous logic. | Pick scheme from trusted metadata, never fall back on failure. |
| Rehash regardless of `needs_rehash`. | Extra KDF load and DB writes on every login. | Compare against policy profile/version; upgrade only when needed. |
| Keeping plaintext password in pending MFA for minutes. | Secret leaks via sessions/caches/dumps/logs. | Rehash inside password stage or prompt re-entry after MFA. |
| Issuing full session right after password stage because rehash committed. | Bypasses MFA. | Record rehash does not mean authentication completed. |
| Rehash UPDATE without version checks. | Overwrites newly changed/reset passwords. | CAS on old record + version; handle conflicts. |
| Treating CAS conflict as wrong password and locking account. | False lockouts and helpdesk surge. | Reload state; separate races from mismatches. |
| Rolling back to a binary supporting only the old algorithm. | Cannot verify newly written hashes. | Reader-first; rollback maintains new-format support. |
| Keeping old hashes forever "just to be safe." | Expands exposed weak-verifier surface. | Controlled retention; keep data only under explicit rules. |
| Reusing old salt when generating new hash. | Loses fresh-salt protection and complicates formats. | Generate fresh CSPRNG salt on rehash. |
| Accepting arbitrary record costs and running KDF. | Vulnerable to DoS on oversized parameters. | Validate profile/size before KDF. |
| Migrating long bcrypt passwords without evaluating the 72-byte rule. | Unintentionally accepts suffixes never verified by the old record. | Check byte/encoding behavior; may require new password setup. |
| Declaring "migration complete" with dormant accounts left. | Legacy verifiers survive indefinitely. | Enforce deadlines and reset/recovery for backlog. |
| Lowering target KDF cost when migration load rises. | New password hashes remain weak. | Cap concurrency, slow rollout, or add capacity. |
| Logging PHC strings/peppers/passwords to debug migration. | Creates sensitive data exposure and leak risk. | Log only profile IDs, states, and safe metrics. |

## 17. Practical Scenarios

**Scenario A — Old PBKDF2 to Argon2id.** An account holds `pbkdf2-sha256-v0` with historical cost. On valid login, the app decides to upgrade.

*Analysis:* The PBKDF2 verifier uses only the old record's salt/iterations; upon matching, the entered password generates Argon2id with a fresh salt. CAS updates scheme + hash + version, preserves MFA, and bounds concurrent KDFs.

**Scenario B — Calling `argon2.hash(stored_bcrypt_hash)`.** A developer thinks this avoids touching plaintext passwords.

*Analysis:* Argon2id receives the old digest rather than the password, so it cannot verify the original password like standard Argon2id. You need the original password at login/change/reset, or an explicitly analyzed layered design—never call it direct migration.

**Scenario C — User resets password while another login is rehashing.** The rehash finishes after the reset and attempts to write the old record.

*Analysis:* Unconditional UPDATE overwrites the reset. Use CAS and check credential version; on conflict, avoid blind retries and never issue sessions against the superseded credential.

**Scenario D — TOTP MFA incomplete, yet rehash committed.** User enters the right password but abandons the OTP prompt.

*Analysis:* The hash may have upgraded per policy, yet **no full session is issued**. Never store plaintext in pending MFA, and never equate `rehash_committed` with `login_success`.

**Scenario E — System wants to rehash only after MFA.** A developer proposes caching plaintext passwords in Redis for 10 minutes awaiting OTP.

*Analysis:* This expands secret-exposure risk. If policy requires full MFA before changing credentials, require **password re-entry** inside the authenticated session or defer rehash to another login; never store plaintext in pending state.

**Scenario F — Shipped Argon2id then rolled back to a bcrypt-only build.** A subset of accounts already rehashed and now fail to log in.

*Analysis:* Reader compatibility must arrive **before** the new writer; rollbacks must retain verifiers for already-created Argon2id records. Never tamper with hash prefixes to force old verifiers to read them.

**Scenario G — bcrypt and long Unicode passwords.** The old library had a 72-byte cap; the new library hashes all bytes into Argon2id.

*Analysis:* Old bcrypt verification may not have validated the long suffix. A dedicated migration policy is needed, potentially requiring users to pick a new password after proper authentication; never equate strings sharing only their first 72 bytes.

**Scenario H — Raising Argon2id cost while targeted by bots.** Valid successful verifications trigger extra rehashes; p99 latency and RSS surge.

*Analysis:* Enforce KDF concurrency caps and pre-KDF rate limits, canary rollouts, and benchmarks. If capacity falls short, apply a controlled deferral policy rather than lowering work factors unapproved.

**Scenario I — 3% of accounts remain inactive after many months.** The team suggests keeping the PBKDF2-v0 verifier forever.

*Analysis:* Assess sensitivity, send notices, and provide controlled reset/recovery paths with deadlines and risk owners. Rehash on login cannot upgrade accounts that never supply passwords; remaining backlog must be addressed directly.

## 18. Migration Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Argon2id record matches current profile, valid password | Verifies successfully, **no** rehash/DB write. |
| Argon2id record on older profile, valid password | Rehashes to current profile with fresh salt. |
| Allowed legacy PBKDF2/bcrypt record, valid password | Verifies under old profile, creates new record, and CAS updates. |
| Wrong password on any scheme | No rehash, no session, appropriate rate limiting. |
| Unrecognized scheme or expired legacy | Fail closed or route to recovery per policy; no fallback. |
| Record with excessive/invalid cost | Rejected before calling resource-heavy KDF. |
| Two concurrent logins on same old record | At most one CAS succeeds; no overwrites. |
| Concurrent rehash and password change | Rehash CAS returns 0; new password is not overwritten. |
| Password reset during pending MFA | Do not issue session based on stale credential version. |
| Right password, wrong/expired MFA | May rehash per policy, yet **no** full session issued. |
| DB failure while writing new hash | Classified as migration failure, not conflated with wrong password. |
| Missing KMS/pepper key | Never verify via unpeppered path; fail closed. |
| Unicode/NUL/whitespace/bcrypt >72 bytes | Compatibility rules tested; no arbitrary truncation/normalization. |
| Two hashes generated from same plaintext | Random salt produces two distinct records, both verifiable. |
| Mixed-version deployment/readers | All active serving nodes understand records created by writers. |
| Rollback after canary | Rollback build reads both existing new and old hashes. |
| High concurrent login and rehash load | RSS/CPU/latency stay within measured bounds; KDF limit triggers. |
| Inactive account reaches deadline | Reset/recovery path available; legacy not kept indefinitely. |
| Logs/APM/proxies/error trackers | Contain no plaintext passwords, full hashes, peppers, cookies, or OTPs. |

### Application-Level Test Example

```python
# Pseudocode describing expectations, not standalone runnable:
legacy = fixture_pbkdf2_record_for_test_user()
outcome = verify_existing(legacy, "TEST-ONLY-CORRECT-PASSWORD")
assert outcome.matched and outcome.needs_rehash

candidate_new_hash = create_new_argon2_record(
    "TEST-ONLY-CORRECT-PASSWORD"
)
assert writer.verify(candidate_new_hash, "TEST-ONLY-CORRECT-PASSWORD")

# Simulated transaction/CAS repository.
assert repository.cas_update(
    account_id=legacy.account_id,
    expected_version=legacy.password_version,
    expected_hash=legacy.password_hash_record,
    new_hash=candidate_new_hash,
) is True

# If a password reset incremented version, stale rehash cannot overwrite.
assert repository.cas_update(
    account_id=legacy.account_id,
    expected_version=legacy.password_version,
    expected_hash=legacy.password_hash_record,
    new_hash=create_new_argon2_record("TEST-ONLY-CORRECT-PASSWORD"),
) is False
```

`fixture_pbkdf2_record_for_test_user` and `repository.cas_update` are purely **illustrative interfaces**. Real tests must use an actual database and KDF library, simulating competing transactions, MFA, session revocation, KMS states, and feature flags—never using real user passwords.

## 19. Rehash-on-Login Implementation Checklist

- [ ] Maintain a record **inventory** by scheme/profile with a risk owner per legacy exception.
- [ ] Current writer creates hashes only with an approved KDF/cost; never issues fast MD5/SHA-1/SHA-256 for passwords.
- [ ] Reader selects verifier from trusted metadata, validates profiles before KDF, and never falls back on mismatch.
- [ ] Test Argon2id, bcrypt, scrypt, PBKDF2, and legacy encodings matching records actually stored.
- [ ] Rehash only after **password verify matches**; never rehash old hashes and never upgrade on wrong passwords.
- [ ] Keep original password in short scope, use fresh CSPRNG salt, and apply current writer parameters.
- [ ] Decide policy timing for rehash vs MFA; never keep plaintext in pending MFA/sessions/queues.
- [ ] Issue full sessions **only after** MFA/account policies complete.
- [ ] CAS on old record + `password_version`; check CAS conflicts and account state before issuing sessions.
- [ ] Do not retain old credential hashes forever; if keeping password history, enforce dedicated retention and policies.
- [ ] Verify KDF concurrency, rate limits, CPU/RAM budgets, and benchmarks with combined verify + rehash load.
- [ ] Handle pepper/key IDs, KMS outages, and rotations by design—never drop secrets on errors.
- [ ] Rehearse reader-first rollout, canary, and rollback with newly written hashes.
- [ ] Establish strategy for infrequent accounts, deadlines, and protected reset/recovery flows.
- [ ] Monitor migration rates, verify errors, CAS conflicts, and KDF latency/RSS without logging secrets.
- [ ] Handle bcrypt >72 bytes/Unicode/special normalizations with compatible verification policy or forced password change.
- [ ] Separate algorithm upgrades from breached-password handling: **password change**, MFA, and session revocation may be required.
- [ ] Test races with password change/reset, MFA, account lock, multi-region setups, and rollback.

## 20. Key Takeaways

**Rehash on login** upgrades password hashes when the application receives a **validly verified** password. The workflow must **verify against the old record first**, check whether an upgrade is truly needed, **rehash the original password with a fresh salt and current profile**, and finally commit via **CAS** so concurrent updates are never overwritten.

In MFA-protected systems, **rehash success is not login success**. You can rehash during the password stage to avoid persisting plaintext across MFA wait times, yet access privileges are granted only after all factors pass and account status is verified. Finishing a migration also requires addressing **inactive accounts, KDF load under pressure, reader/rollback compatibility, peppers, and previously exposed password risk**.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — upgrading algorithms/work factors, Argon2id, bcrypt, scrypt, PBKDF2, salts, and peppers.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, reauthentication, and handling verification outcomes.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, authentication steps, and factor management.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — password reset, recovery tokens, and session controls.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secret storage/verification and authenticator assurance.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 mechanics, parameters, and format.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify`, `hash`, and `check_needs_rehash`.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — pepper, key management, and secret lifecycles.
