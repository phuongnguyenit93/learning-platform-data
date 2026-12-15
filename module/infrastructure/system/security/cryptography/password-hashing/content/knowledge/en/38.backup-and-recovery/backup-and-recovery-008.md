# Post-restore hash verification: verifying integrity and login capability after recovery

## 1. Why can authentication still fail after a database is restored?

A learning platform suffers a storage outage and restores its database from a 02:00 backup. Account tables, password hashes, and salts all appear intact after the restore. Yet users still cannot sign in: several Argon2id records were truncated by an older schema, the service cannot reach the pepper inside KMS, or the DR application build no longer supports a legacy bcrypt format.

Another scenario is even more dangerous: the backup predates users changing their passwords. Upon recovery, old verifiers return to the database and old passwords start working again. Redeemed reset tokens or revoked sessions can also resurrect if related tables are restored from the stale snapshot.

Therefore, **post-restore hash verification** means more than counting rows in the credential table. You must confirm:

1. The backup came from the right source, is intact, authenticated, and decrypts cleanly with the right key.
2. Schemas and verifier data restored completely without truncation, encoding shifts, or metadata skew.
3. The application can parse and verify permitted historical formats: Argon2id, bcrypt, scrypt, and PBKDF2.
4. Peppers/KMS, secret versions, and cryptographic dependencies match the restored data.
5. Login, MFA, reset, and session flows preserve proper post-restore state.
6. Side effects like emails, SMS, webhooks, and notifications are never fired unintentionally inside test environments.

The **"Post-Restore Hash Verification"** lesson belongs to the **Backup and Recovery** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id/bcrypt/scrypt/PBKDF2, applying salts, tuning computational cost, upgrading hashes, and protecting login flows.

**Core point:** a structurally valid hash proves only that it parses cleanly under its format; it **does not prove** user passwords still match. To test actual verification behavior, use canary credentials or synthetic fixtures with separately managed test passwords.

## 2. Three distinct questions when checking password hashes post-restore

Never collapse every check into a single "hashes OK" label.

| Check type | Question to answer | Appropriate evidence |
| --- | --- | --- |
| **Backup integrity/authenticity** | Is this backup the exact artifact created and free of substitution/tampering? | Manifest signature or MAC, checksums, AEAD authentication, provenance |
| **Verifier structure/metadata** | Do hash records have complete fields, valid formats, bounded costs, and zero truncation? | Official parsers, schema constraints, metadata statistics, format audits |
| **Password verification behavior** | Does the application accurately verify candidate passwords across historical formats? | Canary credentials or synthetic fixtures with known test passwords verified via the real library |

A backup file checksum does not prove the backup came from a trusted database if attackers could replace both file and checksum. Similarly, successfully parsing a PHC string does not prove the digest wasn't altered. **Backup integrity and verifier correctness are two separate layers.**

### 2.1. What cannot be inferred from a database dump alone

- You cannot recover original passwords from Argon2id/bcrypt/scrypt/PBKDF2 hashes.
- You cannot verify every user's password without valid candidate passwords.
- You cannot conclude a hash is safe simply because it has a salt or looks like PHC/MCF.
- You cannot know whether an active pepper is recoverable merely from `pepper_key_id`; verify KMS access and key versions.
- You cannot assume revoked sessions/tokens stayed revoked post-restore without checking session state and post-backup security events.

Never brute-force hashes to test backups. Never run common password lists against real user records. Checks must rely on **metadata, synthetic fixtures, and approved canaries**.

## 3. Threat model: password hash backups remain sensitive data

Password hashes are one-way verifiers, yet attackers holding a dump can guess passwords offline on private hardware. Login endpoint rate limits never protect a stolen backup copy.

| Risk | Example | Required control |
| --- | --- | --- |
| Stolen backup read | Database snapshot downloaded to a personal laptop | Backup encryption, access control, download audits, retention |
| Substituted backup | Attacker swaps backup file and checksum together | Manifest signed/MACed under independently protected keys, provenance |
| Corrupt backup | Truncated file, lost blocks, storage corruption | Checksums, size checks, restore drills |
| Version mismatch on restore | Newer code misreads legacy record formats | Versioned schemas, legacy fixtures, compatibility matrix |
| Missing pepper | Database restores while KMS key version is unavailable | Independent secret backup/recovery, key availability checks |
| Malicious KDF metadata | `m`, `t`, `N`, or iterations set excessively high | Profile allowlists, bounds checks before running KDFs |
| Credential rollback | Old passwords or consumed reset tokens resurrect | Credential versions/epochs, event logs, and session invalidation |
| Leaks during restore testing | Canary hashes/passwords logged or shipped to SaaS | Isolated environments, synthetic data, log allowlists |
| Unintended side effects | Restore test sends real reset emails | Block egress, disable workers/webhooks, fake providers |

**Backup encryption does not replace password hashing.** If an attacker steals both decrypted backups and related peppers/keys, offline guessing exposure rises sharply. Conversely, an encrypted-at-rest database still needs proper KDFs because the app decrypts data during normal operations and dumps can leak at other layers.

## 4. Preparing backup artifacts: authenticate before restoring

Before running a restore, confirm the exact artifact, timestamp, provenance, schema version, and dependencies.

### 4.1. What should a backup manifest describe?

| Field | Purpose |
| --- | --- |
| `backup_id` | Unique backup identifier |
| `source_environment` | Source production/staging/region/cluster |
| `created_at_utc` | Snapshot start/end timestamps |
| `database_name` and scope | Backed-up databases/schemas/tables |
| `schema_version` | Migration/schema version |
| `application_release` | Application version creating or managing the data |
| `crypto_profile_registry_version` | Supported verifier profiles at backup creation |
| `object_size` and checksum | Detect file truncation or modification |
| `encryption_key_id` | Backup encryption key identifier, never key material |
| `manifest_signature` or MAC | Authenticate manifest from trusted origin |
| `restore_point` / WAL range | Define recovery point and transactional consistency |

Manifests are metadata and must never hold password hashes, passwords, peppers, or tokens. Signing/MAC keys must be protected separately from artifact write permissions; if one principal can both alter backups and re-sign manifests, authentication is defeated.

### 4.2. Checksums differ from signatures

- **File checksums/hashes** like SHA-256 catch accidental corruption when the reference digest is protected.
- **MACs/digital signatures** prove origin authenticity when signing keys are managed independently.
- **AEAD authentication tags** verify ciphertext authenticity/integrity under the key and associated data; key management and provenance still apply.

Never drop checksums into the same writable directory as backups and treat that as attacker-resistant proof. Store manifests/signatures in systems with separate write rights, auditing, and retention.

### 4.3. Checking backup encryption and keys

Prior to restore:

1. Confirm `encryption_key_id` exists and the restore principal holds properly scoped permissions.
2. Test decryption / verify authentication tags using approved workflows.
3. Never write backup encryption keys to logs or unprotected temp files.
4. Check rotation/retention: are old key versions still retained per policy to decrypt older backups?
5. Audit who accessed the artifact and when.

Backup encryption keys and **password hashing peppers are distinct secret types**. Never assume recovering one key enables verifying every password hash.

## 5. Restore in an isolated environment before returning to service

Never test production backup restores in an environment capable of dispatching emails, SMS, webhooks, push notifications, or reaching live services.

### 5.1. Isolation checklist

- Dedicated target cluster/database, isolated network segment, and constrained service identity.
- Default-deny outbound network; open only approved endpoints for artifacts, KMS, and internal telemetry.
- Disable schedulers, email/SMS workers, webhooks, event consumers, and side-effect background jobs.
- Wire fake providers for password resets, MFA delivery, and notifications.
- Block real users or employees from logging into the restore-test environment using production accounts.
- Protect snapshots, logs, terminal output, and reports; never paste full verifiers into tickets.
- Set a clear TTL for test environments and purge artifacts cleanly post-verification.

### 5.2. Why never connect restore tests to production?

Backups may hold unexpired reset tokens, queued background jobs, webhook events, or active sessions from snapshot time. Connecting a test environment to live providers lets workers resend notifications, redeem tokens, trigger transactions, or issue unintended sessions.

**Network and identity isolation** provide the real boundary. Setting `APP_ENV=test` alone fails if production credentials sit in environment variables.

## 6. Post-restore schema and credential data validation

Before executing expensive KDFs, verify schema and foundational data integrity:

1. Credential, account, and metadata tables exist at expected versions.
2. Primary/foreign keys and account–credential links remain intact.
3. Verifiers are untruncated, free of unexpected nulls, and free of encoding conversions.
4. Scheme/profile IDs match prefixes/formats and the server registry.
5. Cost parameters sit within approved allowlists.
6. Input policy versions, pepper key IDs, and timestamps remain intact.
7. Zero orphaned, duplicate, or policy-violating active verifiers exist.

### 6.1. Aggregate queries, never dump verifiers

PostgreSQL example (adapt table/column names to your schema):

```sql
-- Count records by profile; never return password hashes.
SELECT scheme_id, input_policy_version, COUNT(*) AS total
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY total DESC;

-- Detect missing required fields.
SELECT
    COUNT(*) FILTER (WHERE verifier IS NULL) AS missing_verifier,
    COUNT(*) FILTER (WHERE scheme_id IS NULL OR scheme_id = '') AS missing_scheme,
    COUNT(*) FILTER (
        WHERE input_policy_version IS NULL OR input_policy_version = ''
    ) AS missing_input_policy,
    COUNT(*) FILTER (WHERE password_secret_version < 1) AS bad_secret_version,
    COUNT(*) FILTER (WHERE hash_revision < 1) AS bad_hash_revision
FROM password_credentials;

-- Check verifiers exceeding technical bounds; return counts only.
SELECT COUNT(*) AS oversized_records
FROM password_credentials
WHERE octet_length(verifier) > 1024;
```

The `1024` threshold, table names, and columns are examples. **Never enforce a fixed ceiling if valid system formats run longer.** Align queries to your exact schema and test in isolation beforehand.

### 6.2. Checking account–credential relationships

```sql
-- Credentials lacking a matching account.
SELECT COUNT(*) AS orphan_credentials
FROM password_credentials pc
LEFT JOIN accounts a ON a.account_id = pc.account_id
WHERE a.account_id IS NULL;

-- Accounts requiring password auth yet lacking a credential.
-- Condition depends on actual account model.
SELECT COUNT(*) AS missing_required_credentials
FROM accounts a
LEFT JOIN password_credentials pc ON pc.account_id = a.account_id
WHERE a.password_auth_enabled = TRUE
  AND pc.account_id IS NULL;
```

If the app supports SSO/passkey-only users, do not flag every account without a password credential as broken. Queries must match your **real authentication model** without forcing default passwords.

### 6.3. Verify verifiers were never mangled

PHC/MCF strings can be case-sensitive and encoding-sensitive. Never apply `LOWER()`, `TRIM()`, Unicode normalization, or collation conversions to verifiers. If data passed through CSV or spreadsheets, check for type coercion, truncation, stripped `$`, `+`, `/` characters, or altered whitespace.

## 7. Format validation and cost bounds before invoking KDFs

Restores may hold legacy hashes or tampered data. Never pass arbitrary strings from the `verifier` column straight into a KDF.

### 7.1. Profile allowlist

| Profile | Metadata to parse | What to verify |
| --- | --- | --- |
| Argon2id PHC | Variant, version, `m/t/p`, salt, digest | Supported version, lengths, memory/time/parallelism within bounds |
| bcrypt | Prefix/variant, cost, payload | Supported library variant, cost inside approved legacy profile set |
| scrypt | `N/r/p`, salt, output length | Valid parameters, memory cap, and concurrency limits |
| PBKDF2 | PRF, iterations, salt, digest length | Permitted PRF, bounded iterations, exact output length |
| Unknown/ambiguous | Insufficient provenance | Never guess algorithms or trial-run multiple verifiers |

**Cost bounds protect both availability and security.** An Argon2id string with massive `m` can OOM the process; astronomical PBKDF2 iterations can stall CPUs; malformed/oversized scrypt `N/r/p` values can exhaust resources. Only server-approved profiles may execute.

### 7.2. Official parsers and application validation

- Use library-provided parsers/verify APIs; never hand-roll Argon2/bcrypt/scrypt.
- Parse metadata per defined format/version and match against the allowlist.
- Cap total concurrent KDF operations during scans/canary checks.
- Never let backup-supplied data demand unbounded RAM/CPU.
- For malformed records, record internal error codes and handle via recovery; never fall back to guessing MD5/SHA-1 or trying alternate encodings.

### 7.3. Checking hashes is not checking passwords

A parser can confirm an Argon2id string is structurally sound with valid salt and digest lengths. Yet if a single byte of the digest flipped while keeping valid length, the parser still succeeds. **Only verification against a known candidate password proves the password–verifier pair works.** For real users, we don't know their passwords and must never try to guess them.

## 8. Canary credentials and synthetic fixtures: verifying real verification behavior

To confirm the restored app can verify passwords accurately, maintain pre-built test data.

### 8.1. Characteristics of a canary account

- A technical/synthetic account belonging to no real human and holding zero learning/admin privileges.
- Distinctly tagged and blocked from public login or restricted to internal verification harnesses.
- Assigned a random test password unused on any real service.
- Canary password stored in a test/DR secret store, **never inside the database backup alongside its verifier**.
- Canary hashes generated using active profiles; legacy checks use separate historical fixtures built by older library releases.
- Post-restore, only authorized harnesses invoke verification; never print passwords or hashes to outputs.
- Subject to rotation/revocation and protected from acting as a backdoor.

Never turn an admin account with a known password into a canary. Never share identical canary passwords across production, staging, and DR.

### 8.2. What canaries prove

| Outcome | Evidence |
| --- | --- |
| Correct canary password verifies | Library, parser, schema, encoding, and canary verifier align |
| Wrong canary password fails | Negative verification behaves accurately |
| Legacy canary verifies | Adapters still handle corresponding historical fixtures/formats |
| KMS/pepper canary works | Key-version permissions and integration path verified |
| Post-restore canary fails | Indicates regression in artifact, schema, dependencies, input policy, or secrets |

Canaries **do not prove every user password is intact**; they are controlled smoke tests. Pair them with metadata inventories, historical fixtures, and restore drills.

### 8.3. Python example: verifying an Argon2id canary

Illustrative snippet using `argon2-cffi`. Read `CANARY_PASSWORD` from a secret store inside an isolated environment; never hardcode into repos or logs.

```python
import os
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher()


def verify_restored_canary(stored_verifier: str, canary_password: str) -> bool:
    # Caller must validate format/profile and cost bounds from registry
    # before calling verify; never run KDFs on arbitrary backup metadata.
    try:
        return hasher.verify(stored_verifier, canary_password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Record reason code in caller; never log verifier or password.
        return False


def run_canary_check(restored_record: dict[str, str]) -> None:
    canary_password = os.environ["DR_CANARY_PASSWORD"]
    ok = verify_restored_canary(
        restored_record["verifier"],
        canary_password,
    )
    if not ok:
        raise RuntimeError("RESTORE_CANARY_VERIFY_FAILED")
```

Not production-complete: secret stores should deliver passwords via API rather than environment variables; restrict permissions, lifetimes, and process-environment inspection. Callers should log only `RESTORE_CANARY_VERIFY_FAILED` and a run ID, never `restored_record`.

### 8.4. Historical fixtures for bcrypt, scrypt, and PBKDF2

Active canaries test only the current profile. If production holds legacy verifiers, generate **synthetic fixtures** using the exact historical library versions that originally created them:

| Fixture | Contents | What it tests |
| --- | --- | --- |
| `legacy_bcrypt_v1` | bcrypt hash created by legacy library/version | Positive/negative verification, prefix/cost, and input byte policy |
| `legacy_scrypt_v1` | Legacy salt, `N/r/p`, digest, and format | Verification within memory cap |
| `legacy_pbkdf2_v1` | Historical PRF, iterations, salt, digest length | Verification under exact historical parameters |
| `legacy_unicode_raw_v0` | Unicode password using raw UTF-8 | No unintended NFC normalization during verify |
| `legacy_bcrypt_long_input` | Inputs >72 bytes under legacy behavior | Bounded compatibility without silently truncating new hashes |

Never use real user hashes as fixtures. Password hashes remain subject to offline cracking if checked into public repositories or CI artifacts.

## 9. Peppers, KMS, and secrets must recover in sync

When password hashing uses a pepper, the database holds only hashes/verifiers and **key IDs/versions**. Actual peppers live outside the database in KMS/HSM/secret managers.

### 9.1. What happens if the DB backup is newer than the secret backup?

```text
Database snapshot:
  account A -> pepper_key_id = password-pepper-v3

KMS recovery:
  only recovered keys v1 and v2

Result:
  cannot execute the proper verification formula for account A.
```

Never work around this by dropping the pepper and testing passwords directly against the hash. That alters the protocol and risks authentication bypasses. Maintain synchronized **key-version backup/retention/restore plans**, or verified recovery/reset flows for unverifiable accounts.

### 9.2. Secret recovery matrix

| Component | Where managed | Post-restore check |
| --- | --- | --- |
| Backup encryption key | KMS/HSM/key vault | Decrypts artifacts and verifies tags |
| Password pepper | KMS/HSM/secret manager | Historical key IDs/versions usable and service authorized |
| Token signing key | Secret manager/KMS | Can verify/rotate tokens; consider invalidating old tokens |
| Session signing/encryption key | KMS/secret store | Does not resurrect revoked sessions |
| TOTP encryption key | KMS/HSM | Decrypts seeds per policy; never logs seeds |
| TLS/private keys | PKI/secret manager | Certificates/keys match recovery environment |

Keys do not all need to live in one backup domain. Separating permissions and recovery workflows shrinks blast radius, provided you preserve **consistency between DB snapshots and dependent key versions**.

### 9.3. KMS outages must fail closed

When KMS is unavailable, pepper-dependent verifiers cannot be verified as designed. Return temporary service unavailability and continue recovering KMS; **never drop peppers, substitute incompatible new keys, or permit logins**.

## 10. Credential rollback risk after restoring an old snapshot

This risk is easily overlooked when checking only "can hashes verify?"

Suppose a 02:00 backup holds an old password hash. At 09:00, a user discovers exposure, changes their password, and revokes all sessions. At 10:00, the system restores the 02:00 backup. Restoring only the password table brings back the old hash; **the revoked password becomes valid again**.

Similarly, old snapshots can resurrect:

- Redeemed or revoked reset tokens.
- Sessions/refresh tokens revoked after backup time.
- Consumed MFA recovery codes.
- `must_reset_password` flags, compromise flags, or stale credential versions.
- Recently revoked privileges.

### 10.1. Restores can roll back security state

Backups restore point-in-time data; they have no knowledge of subsequent security events. When restoring credential and session tables from older snapshots, treat **credential rollback** as a core DR risk.

### 10.2. Mitigations

1. Maintain a **security event log / credential change ledger** in a separate protected store or replayable post-restore.
2. Maintain a **monotonic credential epoch/version** outside the primary DB rollback boundary where architecture allows; post-restore, reject credentials/sessions carrying stale epochs.
3. If post-backup revocations cannot be proven restored, **invalidate potentially affected sessions and refresh tokens**.
4. Revoke/reset tokens and recovery codes based on authoritative state; never let consumed tokens resurrect.
5. Identify accounts with password changes/resets/compromises between backup and outage; apply appropriate resets/step-up auth.
6. Lacking a trustworthy event ledger, consider **forcing re-authentication or credential resets across risk-scoped cohorts** prior to opening service.

Not every restore demands resetting all passwords. Scope depends on RPO, independent audit sources, event replay capability, and integrity evidence. Yet without proof that credential revocations held, **never claim security state fully recovered**.

### 10.3. Look beyond `password_hash`

| Data | Rollback risk | Check/recovery |
| --- | --- | --- |
| Password verifier | Old passwords accepted again | Credential epoch/change ledger, risk-based resets |
| `password_secret_version` | Stale sessions appear valid | Check external monotonic version or invalidate sessions |
| Session/refresh tokens | Revoked sessions return | Revoke all or by epoch/time window |
| Reset tokens | Consumed tokens work again | Invalidate old tokens; issue fresh ones via valid flows |
| Recovery codes | Used codes accepted again | Rotate/revoke and ask users to generate new sets as needed |
| MFA state | Removed/added devices roll back | Reconcile enrollment/recovery events |
| Account status/roles | Locked accounts or revoked rights return | Replay audit/security events and review privileges |
| Pepper key ID | Records point to unavailable keys | Restore matching key version or verified recovery |

## 11. Phased post-restore verification workflow

```mermaid
flowchart TD
    A["Select verified backup + manifest"] --> B["Verify checksum/signature and decrypt"]
    B --> C["Restore into isolated environment"]
    C --> D["Check schema, row counts, and relationships"]
    D --> E["Validate verifier formats/metadata/cost bounds"]
    E --> F["Restore and verify pepper/KMS/key versions"]
    F --> G["Verify canary and synthetic fixtures"]
    G --> H["Reconcile post-backup credential events"]
    H --> I["Reconcile sessions, reset tokens, MFA, and revocations"]
    I --> J["Smoke test login/MFA/reset without side effects"]
    J --> K{"All guardrails pass?"}
    K -->|No| L["Hold system isolated; resolve blockers"]
    K -->|Yes| M["Approve opening service per runbook"]
```

### 11.1. Stage A — Artifact and provenance

- Confirm exact backup ID, source, timestamp, and restore point.
- Verify manifest signature/MAC, checksum, and size.
- Confirm backup decrypts under an approved key version.
- Audit actor, timestamp, and artifact ID.

### 11.2. Stage B — Restore and schema

- Restore into an isolated DB/cluster.
- Apply schema migrations in order; avoid blindly running new production migrations against old data without testing.
- Verify row counts, account–credential links, null/truncated records, and profile distributions.
- Check collations/encodings; never alter verifiers.

### 11.3. Stage C — Cryptographic compatibility

- Confirm profile registry supports every format needing verification.
- Check parsers and cost bounds before KDF execution.
- Verify KMS permissions and pepper key versions.
- Verify active canary and synthetic historical fixtures.
- Measure CPU/RAM/latency and concurrency during smoke tests.

### 11.4. Stage D — Credential freshness and auth state

- Replay/reconcile post-backup password change/reset/compromise events.
- Verify credential epochs/versions.
- Invalidate sessions/refresh tokens not proven valid.
- Verify one-time state on reset tokens/recovery codes.
- Verify MFA enrollments/revocations and account privileges.

### 11.5. Stage E — End-to-end and approval

- Smoke test canary login, wrong password, MFA, reset, and password change.
- Ensure email/SMS/webhooks still route to fake providers during DR tests.
- Confirm responses leak neither account existence nor exceptions.
- Verify metrics/logs contain no passwords/verifiers/tokens/peppers.
- Record results, blockers, achieved RPO/RTO, and go-live approver.

## 12. RPO, RTO, and recovery priorities for credentials

**RPO** (*Recovery Point Objective*) is acceptable data loss measured in time; **RTO** (*Recovery Time Objective*) is target service recovery duration. Both tie directly to authentication data:

| Data | RPO/RTO question |
| --- | --- |
| Password credentials | If post-snapshot password changes are lost, could old passwords resurrect? |
| Credential change ledger | Can all post-backup events replay within target time? |
| Peppers/KMS | Are historical key versions available within RTO? |
| Sessions/revocations | Can stale sessions be invalidated rapidly? |
| Reset/MFA state | Can reused tokens/codes be prevented reliably? |
| Application/crypto registry | Is a compatible build ready to verify every backed-up hash? |

A fast RTO achieved by **dropping peppers or accepting arbitrary hashes** fails security requirements. Conversely, overly slow checks extend outages; prepare canaries, fixtures, backup manifests, and runbooks ahead of incidents.

### 12.1. Dependency recovery matrix

| Component | Dependencies | Readiness evidence |
| --- | --- | --- |
| Database backup | Encryption key, storage, schema version | Manifest authenticated and restore succeeded |
| Password verifiers | Crypto library/provider, profile registry, input policy | Fixtures/canaries verify accurately |
| Peppers | KMS key version, IAM, networking | Key access tested in isolation |
| MFA secrets | KMS encryption key, provider config | Challenge tested via synthetic account |
| Sessions/revocations | Signing keys, epoch/event ledger | Stale sessions invalidated per policy |
| Reset delivery | Email/SMS provider, templates, rate limits | Fake provider and one-time token tested |
| Application | Image, config, dependencies | Build provenance and compatibility tested |

## 13. Per-algorithm compatibility after restore

### 13.1. Argon2id

- PHC strings hold variant, version, `m`, `t`, `p`, salt, and digest.
- Requires libraries/parsers supporting used versions; never write naive custom parsers.
- Validate memory/time/parallelism bounds **before execution** so tampered hashes cannot cause DoS.
- Test positive/negative canaries and fixtures built by historical versions.
- Confirm newer profiles can still verify old hashes; never batch-rehash accounts during restore.

### 13.2. bcrypt

- Check historical prefixes/variants and costs.
- Many bcrypt implementations enforce a **72-byte** limit, not 72 characters; version behavior differs (silent truncation vs. rejection).
- Fixtures must include Unicode, long inputs, and exact historical input policies.
- Never silently truncate new passwords to "make the canary pass."

### 13.3. scrypt

- Preserve/parse exact `N`, `r`, `p`, salt, output length, and serialization version.
- Enforce memory caps; scrypt can consume substantial RAM depending on parameters.
- Limit concurrent verifications during smoke tests and post-cutover.

### 13.4. PBKDF2

- Identify exact PRF (e.g., HMAC-SHA256), iterations, salt, and digest length.
- Verify under historical parameters rather than substituting new default iteration counts.
- For framework-specific self-describing formats, use exact matching adapters/versions.

### 13.5. Legacy fast or unknown hashes

If backups hold MD5/SHA-1 or homegrown formulas:

- Never approve them for creating new hashes.
- Never trial-run arbitrary formulas hoping one matches.
- With reliable provenance and policy approval, retain legacy verifiers solely under controlled migration paths.
- If format is unknown or compromise is evidenced, use verified recovery/resets instead of guessing algorithms.
- Rehash to modern KDFs only upon **verified candidate passwords**, never by hashing old digests.

## 14. Inventory and canary harness examples

### 14.1. SQL returning profile counts only

```sql
SELECT
    scheme_id,
    input_policy_version,
    COUNT(*) AS credential_count,
    MIN(hash_updated_at) AS oldest_hash_update,
    MAX(hash_updated_at) AS newest_hash_update
FROM password_credentials
GROUP BY scheme_id, input_policy_version
ORDER BY credential_count DESC;
```

Never include `verifier`, `salt`, `digest`, email, or password in reports. Timestamps can disclose operational patterns; restrict viewers and retention.

### 14.2. Python: secret-free smoke test

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class CanaryResult:
    name: str
    passed: bool
    reason_code: str


def check_argon2id_canary(
    stored_verifier: str,
    canary_password: str,
    *,
    hasher: PasswordHasher,
) -> CanaryResult:
    try:
        hasher.verify(stored_verifier, canary_password)
        return CanaryResult("argon2id_current", True, "VERIFY_OK")
    except VerifyMismatchError:
        return CanaryResult("argon2id_current", False, "PASSWORD_MISMATCH")
    except (InvalidHashError, VerificationError):
        return CanaryResult("argon2id_current", False, "VERIFIER_INVALID")


def assert_restore_canary(result: CanaryResult) -> None:
    if not result.passed:
        # Never embed passwords/verifiers in exceptions.
        raise RuntimeError(f"RESTORE_CANARY_FAILED:{result.reason_code}")
```

Callers retrieve `stored_verifier` from the restored database and `canary_password` from the test secret store. Never serialize record objects or dataclasses holding secrets; `CanaryResult` contains only profile name, boolean, and reason code.

### 14.3. Negative tests

Canaries test more than matching passwords:

```python
def test_canary_wrong_password_is_rejected(
    restored_verifier: str,
    hasher: PasswordHasher,
) -> None:
    try:
        hasher.verify(restored_verifier, "Definitely-wrong-test-password")
    except VerifyMismatchError:
        return
    raise AssertionError("Negative password verification did not reject")
```

This is an illustrative harness; the wrong password must be synthetic. Never test wrong passwords against real user accounts.

### 14.4. Why not run verification across all users?

Without each user's password, digests cannot be verified. Running a KDF over hashes without candidate passwords proves nothing. Batch parsers can validate **structure/metadata** across all records, provided CPU/RAM are bounded and it never turns into brute-forcing.

## 15. Common mistakes in post-restore checks

| Mistake | Why it is wrong | Remediation |
| --- | --- | --- |
| Counting rows and concluding logins work | Fails to check verifiers, KMS, schema, or auth flows | Combine structural audits, canaries, and end-to-end tests |
| Comparing hashes against pre-backup strings | Salts may differ; strings can look valid yet hold altered contents | Use backup checksums/signatures and canary verification |
| Treating successful PHC parse as password validity | Parsing does not prove password matching | Verify using controlled canary candidates |
| Using real user passwords to test | Expands exposure and risks lockouts | Synthetic fixtures/canaries |
| Dumping all hashes to CSV | Enables offline guessing and uncontrolled copies | Aggregate metadata reports |
| Restoring DB backup while forgetting peppers/KMS | Cannot verify pepper-dependent credentials | Restore key versions and KMS permissions |
| Dropping peppers during KMS errors | Alters protocol and risks bypasses | Fail closed and recover secrets |
| Skipping KDF cost checks | Malicious hashes / bad metadata can cause OOM | Allowlists and bounds prior to KDF |
| Upgrading libraries without testing legacy hashes | Breaks bcrypt/PBKDF2/scrypt compatibility | Historical fixtures and compatibility matrix |
| Enabling workers during restore tests | Fires real emails/SMS/webhooks | Isolate networks, fake providers |
| Restoring sessions from old snapshots | Revoked sessions can resurrect | Invalidate or reconcile via epoch/event ledger |
| Failing to replay post-backup password changes | Old passwords return to validity | Credential change ledgers and recovery policies |
| Logging canary passwords/hashes | Turns tests into secret leaks | Emit reason codes only; never log inputs/verifiers |
| Running unbounded batch KDF scans | Exhausts CPU/RAM and extends outages | Semaphores, quotas, bounded queues |
| Auto-rehashing everything post-restore | Lacks candidate passwords; risks corrupting formats | Rehash-on-login or verified resets |
| Editing cost metadata to "upgrade" | Digests aren't recomputed | Verify passwords before generating new hashes |

## 16. Backup and restore tests for password credentials

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| BR-01 | Manifest with valid signature | Artifact origin and integrity authenticated |
| BR-02 | Checksum mismatch | Restore halts; corrupt artifact rejected |
| BR-03 | Manifest tampered, invalid signature | Artifact rejected |
| BR-04 | Truncated backup ciphertext | Decryption/authentication fails |
| BR-05 | Legacy backup key version | Decrypts cleanly under approved permissions |
| BR-06 | Restore into isolated environment | Zero out-of-scope production provider connections |
| BR-07 | Old schema version | Tested migrations execute in sequence |
| BR-08 | Credential row counts and relations | Reconciled against manifest/source |
| BR-09 | Truncated/oversized verifier | Caught by audit without invoking KDF |
| BR-10 | Scheme ID mismatches prefix | Record rejected and corruption flagged |
| BR-11 | Legacy Argon2id PHC | Parser and fixture verification succeed |
| BR-12 | Argon2id cost out of bounds | Blocked prior to RAM allocation |
| BR-13 | Historical bcrypt prefix/cost | Verifies under supported library/variant |
| BR-14 | Legacy bcrypt input >72 bytes | Matches released input policy |
| BR-15 | Legacy scrypt N/r/p | Verifies within memory cap |
| BR-16 | Legacy PBKDF2 PRF/iterations | Verifies under exact historical salt/cost |
| BR-17 | Legacy MD5/SHA-1 hash | Blocked from new hash creation; handled per migration policy |
| BR-18 | Unknown/ambiguous format | Algorithm not guessed; recovery path invoked |
| BR-19 | Argon2id canary, right password | Verifies cleanly without logging secrets |
| BR-20 | Argon2id canary, wrong password | Verification fails |
| BR-21 | Legacy bcrypt/PBKDF2/scrypt canaries | Matching adapters succeed |
| BR-22 | Canary secret store unavailable | Restore check fails clearly without hardcoded fallbacks |
| BR-23 | Pepper key version restored | Peppered canary verifies cleanly |
| BR-24 | Pepper KMS unavailable | Pepper never dropped; login denied |
| BR-25 | Password changed post-backup | Old password fails to resurrect post-reconciliation |
| BR-26 | Reset token consumed post-backup | Token cannot be reused |
| BR-27 | Session revoked post-backup | Session invalidated/reconciled |
| BR-28 | MFA enrollment/recovery changed post-backup | State replayed or entered into policy recovery |
| BR-29 | External credential epoch exceeds snapshot | Stale epoch records/sessions rejected |
| BR-30 | Restore test starts workers | Fake providers used; zero real notifications sent |
| BR-31 | Multi-profile KDF smoke test | CPU/RAM/concurrency stay within guardrails |
| BR-32 | Restore harness logs/traces | Zero passwords, verifiers, peppers, tokens, or OTPs |
| BR-33 | Inventory query | Returns counts/profile buckets only |
| BR-34 | App version rollback | App build reads every written format |
| BR-35 | Old backup restored a second time | Credential revocation/replay policy still enforced |
| BR-36 | Post-DR service launch | MFA, rate limits, session policy, and error handling pass smoke tests |

### 16.1. Sign-off evidence matrix

| Gate | Mandatory evidence | Confirming owner/team |
| --- | --- | --- |
| Artifact | Manifest, signature/checksum, backup ID | Backup/platform owner |
| Restore | Redacted restore logs, schema version, row counts | DBA / DB reliability |
| Crypto | Profile inventory, parser audits, canary/fixture results | Auth/security owner |
| Secrets | KMS key IDs, access checks, pepper canary | Secrets/KMS owner |
| Credential freshness | Event replay, epochs, reset/session invalidations | Identity/security owner |
| Isolation | Egress rules, fake providers, worker states | Platform/SRE |
| Go-live | Smoke tests, RPO/RTO, blockers, rollback plan | Incident commander / service owner |

Never mark "password hashes healthy" simply because the database came online. Sign-off demands proof of **verification behavior, secret availability, and credential freshness**.

## 17. Case study: valid backup, yet users cannot log in

A learning platform restores its database after a storage failure. Backup manifest is valid, checksums match, and restore finishes. The dashboard reports:

```text
accounts restored: 1,200,000
password_credentials restored: 1,198,400
database status: healthy
```

Once service opens, many users report their valid passwords fail to sign in. Operations examines three possibilities:

1. A pre-incident migration moved hashes to a new Argon2id profile, yet the DR app build only supports bcrypt/PBKDF2.
2. The database snapshot contains `pepper_key_id=v4`, while KMS recovery only restored keys v1–v3.
3. The backup predates an incident-driven password reset batch; credential/session states were never replayed.

### 17.1. Evidence-driven investigation

- **Never ask users to submit passwords or hashes** in support tickets.
- Inspect profile distributions and verifier errors via aggregate codes—never export password hashes.
- Verify KMS key versions/permissions using synthetic canaries.
- Compare the restore point against credential change ledgers and post-backup security events.
- Run historical fixtures under the exact DR library/build.
- Confirm revoked sessions/reset tokens did not resurrect.

### 17.2. Remediation

If library compatibility is missing, deploy a tested image supporting all required reader formats. If a pepper key is missing, recover the exact key version per KMS procedures; if unrecoverable, execute verified resets/recovery for affected users—never drop peppers.

If the snapshot rolled back password state, replay event ledgers/credential epochs and invalidate stale sessions/tokens. When reliable evidence is missing, apply risk-scoped protections before reopening service.

Finally, rerun canary, MFA, reset, session, and log-leak tests; update RPO/RTO records and backup secret documentation so the gap doesn't recur.

### 17.3. Discussion questions

1. Does a valid checksum prove an attacker didn't swap the backup? What additional evidence is needed?
2. Why doesn't successful Argon2id parsing prove passwords still verify?
3. Can you verify every user's hash without knowing their passwords?
4. If the DB restores while a pepper key version is missing, how should the application respond?
5. Why can restoring old snapshots resurrect old passwords or redeemed reset tokens?
6. Where should credential epochs live so they don't roll back alongside the database?
7. Why shouldn't you run KDFs across the entire credential table just to "check hashes"?
8. How should canary accounts be isolated and where should their passwords reside?
9. Why must restore tests block outbound emails/SMS/webhooks?
10. Which conditions must pass before approving service reopening?

## 18. Post-restore runbook and checklist

### 18.1. Short runbook

1. Select artifact by backup ID/restore point; verify manifest, checksum/signature, and encryption.
2. Restore into an isolated environment; disable workers and outbound side effects.
3. Verify schema, row counts, relationships, verifier lengths/formats, and metadata.
4. Validate profile allowlists/cost bounds; never invoke KDFs on anomalous records.
5. Restore KMS/peppers and verify key versions using canaries.
6. Run historical fixtures and positive/negative canaries for Argon2id/bcrypt/scrypt/PBKDF2.
7. Replay post-backup credential change/security events; inspect epochs, password resets, MFA, sessions, and revocations.
8. Smoke test login/MFA/reset/rehash with synthetic data; confirm zero secrets in logs.
9. Review CPU/RAM/latency, RPO/RTO, blockers, and rollback compatibility.
10. Open service only upon owner sign-off; increase post-go-live monitoring.

### 18.2. Checklist

- [ ] Artifact matches backup ID, source, timestamp, schema version, and restore point.
- [ ] Manifest authenticated by signature/MAC or equivalent trusted mechanism; checksum valid.
- [ ] Backup decrypted under approved key version; zero key material logged.
- [ ] Restore test runs in an isolated environment with outbound side effects blocked.
- [ ] Schemas, row counts, foreign keys, and account–credential links verified.
- [ ] Verifiers untruncated, free of encoding/collation shifts, and untouched by export/import conversions.
- [ ] Scheme/profile IDs match formats; official parsers and cost bounds verified.
- [ ] Zero brute-forcing, zero real user passwords in tests, and zero bulk verifier exports.
- [ ] Positive/negative synthetic canaries verify under target library/build.
- [ ] Historical fixtures validate bcrypt, scrypt, PBKDF2, and Argon2id across supported versions.
- [ ] Pepper/KMS key versions and access rights recovered and tested.
- [ ] Post-backup credential change ledgers/epochs replayed or mitigated cleanly.
- [ ] Sessions, refresh tokens, reset tokens, recovery codes, and MFA state not resurrected illegally.
- [ ] Rehash/restore tests enforce CPU/RAM/concurrency limits; zero unbounded batch KDF runs.
- [ ] Logs, traces, and metrics hold zero passwords, full verifiers, peppers, OTPs, or reset/session tokens.
- [ ] Login, MFA, password reset/change, and session revocation smoke tests pass.
- [ ] RPO/RTO and blockers documented; named owner sign-off recorded.
- [ ] Periodic backup/restore drills scheduled with retention and test-environment cleanup workflows.

**Key takeaway:** post-restore hash verification must prove **trusted artifacts, intact verifier data, application verification compatibility across supported profiles, ready pepper/key versions, and unrolled-back credential state**. Use metadata inventories and parsers for structural audits, and synthetic canaries/fixtures for real password verification—never brute-force or export user hashes. A backup can restore a database flawlessly yet still resurrect old passwords, reset tokens, or revoked sessions. Consequently, **credential freshness, KMS/peppers, MFA, session revocation, and security event replay are integral parts of DR**, alongside Argon2id/bcrypt/scrypt/PBKDF2, salts, and work factors.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDFs, salts, work factors, peppers, and password hash upgrades.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — key/secret management, access control, rotation, and lifecycles.
- OWASP, [Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) — access control, database hardening, and sensitive data.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping passwords, tokens, and authentication data out of logs.
- NIST, [SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — contingency planning, backups, restores, RTO/RPO, and testing.
- NIST, [SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — managing lifecycles and protecting cryptographic keys.
- PostgreSQL, [Backup and Restore](https://www.postgresql.org/docs/current/backup.html) — backup/restore strategies and consistency.
- PostgreSQL, [Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) — WAL, restore points, and PITR.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — generating and verifying Argon2id verifiers.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id and parameters.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt and cost parameters.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets, authentication, and authenticator management.
