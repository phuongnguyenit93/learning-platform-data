# Exceptions for legacy systems: managing password policy exceptions safely

## 1. Concept and objectives

A **legacy password-policy exception** is a **scoped, risk-grounded, approved, and time-bounded exception** for accounts, applications, or protocols deployed before current password policy took effect. Exceptions exist to preserve availability or support system migration—**never as a default excuse to keep creating weak passwords**.

Example: a system previously stored hashes using PBKDF2-HMAC-SHA256 with fewer iterations than current standards require. Existing users still need to sign in to transition to Argon2id. The service may allow **verifying identified historical records** during a transition window, then rehash the newly verified password using the new configuration. That is completely different from letting newly registered accounts use weak PBKDF2.

The **"Exceptions for legacy systems"** lesson belongs to the **Password Policy** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. The module covers storing and verifying passwords safely against offline guessing, distinguishing password hashing from general-purpose encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, cost tuning, hash upgrades, and login protection. Legacy exceptions must be framed around **password KDF properties, stored hash data, password representation rules, offline guessing risk, and online access controls**.

After this lesson, you can:

- Distinguish exceptions for **verifying legacy data** from exceptions for **creating new passwords**.
- Classify risks from weak hashes, byte limits, encodings, length rules, and apps that cannot upgrade immediately.
- Build an **exception register** specifying scope, owner, compensating controls, expiration date, and closure criteria.
- Design dual-verifier / legacy-verifier flows **without automatic fallbacks to weak algorithms**.
- Upgrade hashes after valid verification using **fresh salts, current KDFs, and conditional updates**.
- Choose how to respond when an exception expires or verification is no longer safe, rather than dropping controls.

## 2. Why do real-world systems have exceptions?

Organizations often operate a new application alongside several older ones:

- Accounts created before minimum password length standards existed.
- Databases retaining bcrypt, low-cost PBKDF2, or records missing complete self-describing algorithm/salt metadata.
- Older clients using different encodings or Unicode handling than modern clients.
- Applications bound to older libraries capping input bytes, or integration protocols with character limits.
- Third-party appliances/apps unable to swap auth mechanisms immediately due to maintenance windows, contracts, or compatibility.
- Millions of infrequently signing-in accounts that **cannot be rehashed immediately without knowing the original password**.

These constraints can be **reasons to evaluate an exception**, yet do not automatically prove an exception is safe. For every case, ask: **can we fix it completely right away, what new attack surface does the exception expose, and who owns retiring it?**

### Distinguishing policy requirements from technical state

| Concept | Example | Consequence |
| --- | --- | --- |
| **Current policy** | New passwords must pass breached checks and use an approved KDF. | Enforced on registration, password change, and reset. |
| **Legacy backlog** | Older PBKDF2 records still back active accounts. | May be verified under a legacy profile during a transition window. |
| **Constrained technical capability** | Legacy client sends at most 16 password bytes. | Analyze upgrading the client/gateway rather than lowering system-wide standards. |
| **Approved exception** | System X may use legacy verifiers until date T with compensating controls. | Narrow scope, monitored, time-bounded, with exit criteria. |
| **Unacceptable vulnerability** | API falls back to MD5 whenever Argon2id fails verification. | Must be blocked; never a valid exception. |

**Exceptions do not erase underlying risk.** If old hash data leaks, adversaries can still guess offline at the strength of the legacy algorithm; an approval form does not make low-iteration PBKDF2 stronger.

## 3. Common types of exceptions

| Exception category | Legacy situation | Risk | Mitigation / migration path |
| --- | --- | --- | --- |
| **Historical KDF/cost** | Low-cost bcrypt, low-iteration PBKDF2, low scrypt/Argon2id profile. | Lower offline guessing cost if hashes leak. | Permit only for **verifying existing records**; rehash after valid login. |
| **Fast or unsalted hashes** | Direct MD5/SHA-1/SHA-256, static salt, or missing metadata. | Very fast offline cracking, precomputed table reuse. | Minimize support window; consider forced password resets over retaining weak verifiers long-term. |
| **Length limits** | Legacy app accepts only 8, 16, or 32 characters. | Forces short/weak passwords or silent truncation. | Fix client/protocol; never truncate passwords in the new backend. |
| **bcrypt input limits** | Some bcrypt implementations inspect only the first **72 bytes**. | Distinct long passwords can collide on prefix. | Capture exact legacy semantics without arbitrary slicing; migrate safely after verify. |
| **Encoding/normalization** | Old system used Latin-1, UTF-8, or inconsistent Unicode normalization. | Old accounts fail verification, or distinct inputs collide. | Version representation rules; apply exact historical rule only to old records. |
| **Legacy complexity rules** | Old passwords lack uppercase/special chars while new policy favors length + blocklists. | Rejects old logins against creation rules, causing lockouts. | Never enforce new-password creation criteria during login verification. |
| **Apps lacking MFA/SSO** | Legacy app cannot integrate with IdP/modern auth. | Weaker login path exposed to exploitation. | Gateway, network segmentation, reduced privilege, monitoring, and replacement plan. |
| **Third-party integrations** | API/appliance enforces short password limits. | Weak passwords reused across systems, credential stuffing risk. | Isolate service identities/accounts, rotate secrets, upgrade protocol, or replace vendor. |

**Never lump everything into a single `legacy=true` flag.** Each category carries distinct verification semantics and blast radius; a blanket flag can accidentally disable breach checks, MFA, and login limits just because a hash is old.

## 4. Core principles when approving exceptions

### 4.1. Secure by default, narrow scope for exceptions

An exception should be bounded by **application, identified account/record set, operation type, and expiration time**:

```text
ALLOW:
  verify pre-cutover legacy password-hash records,
  using an allowlisted algorithm/profile bound to eligible accounts.

DENY:
  creating legacy hashes for new accounts;
  downgrading Argon2id to fast hashes upon verification failure;
  permitting weak new passwords on registration/change/reset;
  bypassing rate limits/MFA because a record is legacy.
```

Example: an exception to "verify PBKDF2-v0 until migration cutover" **does not mean** letting users set 4-character new passwords or use breached passwords. Rules enforced at **login** differ from rules enforced at **registration, change, and reset**.

### 4.2. Named owner and expiration date

Every exception requires an **accountable** person or team. If the deadline arrives before migration finishes, policy must trigger action: disable the legacy path, require recovery/reset, or perform a **fresh risk review and bounded renewal**. Never auto-renew indefinitely.

### 4.3. Residual risk must be explicitly accepted

Controls like MFA, rate limiting, network segmentation, and monitoring reduce **online exploitation likelihood**, yet **cannot eliminate the low offline guessing cost** of stolen weak MD5/PBKDF2 hashes. Exception records must document unmitigable residual risk.

### 4.4. Never add automatic downgrade paths

Never interpret "Argon2id verification failed" as "try SHA-256/MD5 next". **Wrong password**, **unsupported format**, **corrupted hash record**, and **resource failure** are distinct outcomes. Invoke a legacy verifier only when the account/record itself declares it via **trusted schema/version**, never from a client-supplied "legacy mode" parameter.

## 5. Exception register: evidence and approval conditions

Before enabling an exception, record a structured governance entry. Illustrative example:

```yaml
exception_id: "AUTH-LEGACY-042"
service: "legacy-portal"
scope:
  account_population: "accounts_created_before_cutover"
  credential_scheme: "pbkdf2-sha256-v0"
  operation: "verify_existing_password_only"
owner_team: "identity-platform"
security_reviewer: "security-architecture"
reason: "Existing credentials require user password for migration"
residual_risk: "Offline guessing cost lower than current baseline"
compensating_controls:
  - "MFA enforced for interactive access"
  - "Account and source throttling"
  - "Restricted credential database and backups"
  - "Monitoring of remaining legacy records"
expires_on: "2027-03-31"  # Illustrative date, not a standard deadline.
exit_criteria: "No eligible legacy records or forced recovery completed"
status: "approved"
```

This is an **example exception register entry**, **not a lesson YAML metadata file** and not standalone deployable config. Production requires formal approval workflows, approver traceability, linked evidence, and auditable change control.

### Mandatory questions before approval

1. Exactly **how many accounts/records** and applications are affected? Were counts measured before enabling the exception?
2. Does the weakness lie in algorithm, cost, salt, encoding, length, or an **un-MFA'd login path**?
3. Can the client be fixed or passwords reset immediately instead of supporting legacy verifiers?
4. If the hash database leaked today, is the offline cracking cost acceptable?
5. Which compensating controls are **actually running** with tests and metrics?
6. When users sign in successfully, does migration complete automatically?
7. When does the exception end, who approves extensions, and what are the criteria to **delete legacy verifier code**?
8. What is the operational impact when turning off the exception: support staffing, reset/recovery/MFA readiness, and user notices?

An exception backed only by "the app is too old to fix" with no metrics, owner, expiry, or mitigations is **unmanaged security debt**.

## 6. Layering policy by operation

| Operation | Governing principle | Reasonable exception to consider |
| --- | --- | --- |
| **New account registration** | Enforce current policy and breached-password blocklist; store with current KDF/cost. | **Never create weak verifiers/hashes** for new credentials. |
| **Legacy account login** | Verify exact original password representation and stored hash; rate-limit attempts. | Verify historical profiles in a **bounded allowlist** if approved. |
| **Password change** | Verify change authority, validate new password under current policy, hash anew with fresh salt. | May verify **old password** via legacy profile, never save new password with it. |
| **Password reset** | Verify recovery factor, validate new password, hash anew. | **No need to recreate legacy hash** since a fresh password is supplied. |
| **Rehash after valid verification** | Compute new hash from verified password; CAS against races. | Permit legacy verifier on read; target is always current approved config. |
| **MFA recovery or unlock** | Require independent proof and proportionate authority. | Never waive MFA simply because an account holds an old password hash. |

Example: if current policy requires at least 15 characters for new password-only accounts, **do not reject logins** for a historical 10-character password using current creation rules. After verifying against the old record, prompt/require upgrading per product rules while keeping recovery paths intact for users lacking proof.

**NIST SP 800-63B** recommends screening chosen passwords against common/breached lists and avoiding unwarranted periodic changes. Every concrete enterprise policy must be checked against actually applicable standards/regulations; numbers in this lesson illustrate concepts rather than prescribing universal NIST thresholds.

## 7. Designing verifiers by algorithm and version

### 7.1. Never infer algorithms from verification failures

Records should carry an explicit **scheme/version** or trustworthy self-describing format such as PHC/MCF. If an account is Argon2id, the verifier calls **only** Argon2id. If a record is an allowed legacy `pbkdf2-v0`, the PBKDF2 verifier uses the exact stored salt, PRF, and iterations.

```mermaid
flowchart TD
    A["Login: account + password candidate"] --> B["Check schema, byte limit, rate limit"]
    B --> C["Lookup account and credential record"]
    C --> D{"Record scheme/version?"}
    D -- "Current Argon2id" --> E["Validate profile, verify Argon2id"]
    D -- "Allowlisted legacy" --> F{"Account, profile, expiry valid?"}
    F -- "No" --> X["Safe rejection / recovery"]
    F -- "Yes" --> G["Verify with exact legacy KDF parameters"]
    D -- "Unknown/corrupt" --> X
    E --> H{"Password matches?"}
    G --> H
    H -- "No" --> I["Generic auth error, throttle"]
    H -- "Yes" --> J["MFA, account state, session policy"]
    J --> K{"Sufficient authentication?"}
    K -- "No" --> L["Hold pending MFA, do not issue session"]
    K -- "Yes" --> M["Optionally rehash to current KDF + fresh salt"]
```

**There is no branch** saying "if Argon2id mismatches, retry MD5". Nor may callers pass `{"algorithm":"legacy"}` to force a weaker backend check. Server-side records and policy are sole authorities.

### 7.2. Four internal outcome categories

| Outcome | Meaning | Action |
| --- | --- | --- |
| `MATCH` | Password matches valid record under exact verifier. | Advance to MFA/account checks; do not issue session before all factors pass. |
| `MISMATCH` | Technically verified cleanly, password does not match. | Generic login error, rate limit per policy. |
| `UNSUPPORTED_LEGACY` | Scheme/profile expired, retired, or not allowlisted. | Fail closed, route to safe reset/recovery; never try another algorithm. |
| `VERIFY_ERROR` | Corrupted record, library error, timeout, or resource exhaustion. | Neither wrong-password count nor bypass; log internal error and respond appropriately. |

These classifications are for **internal observability**. Public responses must not reveal whether an account exists, belongs to legacy, or which algorithm it uses, preventing account enumeration.

### 7.3. Allowlist both legacy profiles and resource budgets

Suppose corrupted or tampered legacy records carry huge costs. Passing raw `m,t,p`, bcrypt cost, scrypt `N,r,p`, or PBKDF2 iterations straight from the DB into libraries can trigger CPU/RAM DoS. Enforce:

- Length and syntax bounds on records before parsing.
- Only **actual historical versions and profiles**; never arbitrary costs.
- Compatible candidate password byte bounds and edge body limits.
- KDF concurrency caps, timeouts, queues, and rate limits.
- Metrics by **scheme/profile** to track backlog, without logging passwords or full hashes.

## 8. Illustrative code: time-bounded legacy verification gate

The Python example below supports only **current Argon2id** and one **hypothetical legacy PBKDF2-HMAC-SHA256 format**. Its goal is demonstrating policy boundaries: legacy verification applies solely to pre-cutover enrolled accounts/records and expires at a deadline. **Never use illustrative PBKDF2 profiles to hash new passwords.**

```python
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type


@dataclass(frozen=True)
class AccountCredential:
    account_id: str
    scheme: str
    stored_hash: str
    legacy_enrolled: bool  # Trusted value from migration, never from request.
    password_version: int


class UnsupportedCredential(RuntimeError):
    pass


class CredentialVerifyError(RuntimeError):
    pass


# Example policy solely for an approved migration window.
LEGACY_END = datetime(2027, 3, 31, tzinfo=timezone.utc)
LEGACY_PBKDF2_ITERS = {100_000, 160_000}  # Present only in legacy records.
LEGACY_RECORD = re.compile(
    r"\Apbkdf2-sha256-v0\$([0-9]{1,7})\$([0-9a-f]{32})\$([0-9a-f]{64})\Z"
)

# In production, also validate Argon2id PHC version, m/t/p,
# and salt/hash lengths against approved profiles before verifying.
current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_legacy_pbkdf2(candidate: str, stored_hash: str) -> bool:
    if type(stored_hash) is not str or len(stored_hash) > 256:
        raise UnsupportedCredential("invalid_legacy_record")
    match = LEGACY_RECORD.fullmatch(stored_hash)
    if match is None:
        raise UnsupportedCredential("unknown_legacy_format")

    iterations = int(match.group(1))
    if iterations not in LEGACY_PBKDF2_ITERS:
        raise UnsupportedCredential("disallowed_legacy_cost")

    salt = bytes.fromhex(match.group(2))
    expected = bytes.fromhex(match.group(3))
    actual = hashlib.pbkdf2_hmac(
        "sha256", candidate.encode("utf-8", "strict"),
        salt, iterations, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def verify_existing_password(
    credential: AccountCredential,
    candidate: str,
    now: datetime,
) -> bool:
    # Check candidate size before KDF; never trim/lowercase.
    if type(candidate) is not str:
        raise ValueError("invalid_password_type")
    try:
        candidate_bytes = candidate.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise ValueError("invalid_encoding") from exc
    if len(candidate_bytes) > 1024:  # Illustrative threshold.
        raise ValueError("password_too_large")

    if credential.scheme == "argon2id-current":
        try:
            return current_hasher.verify(credential.stored_hash, candidate)
        except exceptions.VerifyMismatchError:
            return False
        except (exceptions.InvalidHashError, exceptions.VerificationError) as exc:
            raise CredentialVerifyError("current_verify_failed") from exc

    if credential.scheme == "pbkdf2-sha256-v0":
        if not credential.legacy_enrolled or now >= LEGACY_END:
            raise UnsupportedCredential("legacy_exception_expired")
        return verify_legacy_pbkdf2(candidate, credential.stored_hash)

    raise UnsupportedCredential("unrecognized_credential_scheme")
```

### Limitations and additions needed for production

- This is a **partial illustration**, not a complete login endpoint or tested production code. Verify `AccountCredential` comes from trusted storage, restrict credential store access, and validate Argon2id schemas/costs before passing records to the library.
- `legacy_enrolled` must come from **migrating pre-cutover accounts**, never from client attributes or casually toggled flags.
- `LEGACY_END` is a demo date. Production policies require approved configs, uniform timezones, and post-expiry actions—never client-sent clocks.
- Iteration set `{100_000, 160_000}` is a **hypothetical assumption about legacy data**, not recommended counts for new PBKDF2 deployments. Never add unverified profiles just to make an outlier record "work".
- The snippet assumes UTF-8, 16-byte salts, and 32-byte digests for PBKDF2-v0. If legacy systems used different conventions, verify exact rules from implementation evidence; **never brute-force arbitrary encodings/normalizations**.
- `VerifyMismatchError` differs from verifier/record errors. Never swallow all errors with `except Exception: return True` or `return False`, hiding operational issues.
- Gateway size limits, rate limits, anti-enumeration, MFA, sessions, concurrency budgets, rehash/CAS, and user messaging are not implemented here.

### Why not treat all PBKDF2 records equally?

A record could declare `iterations = 1` or hundreds of millions; accepting arbitrary values either destroys offline security or overloads backend CPUs. Exceptions must restrict verification to **concrete historical profiles**. When records lack salts or PRFs and cannot be verified safely, route to **reset/recovery** rather than inventing parameters.

## 9. Migrating out of exceptions: verify → rehash → commit

For verifiable legacy records, the standard strategy is **rehashing upon successful authentication**:

```mermaid
flowchart TD
    A["Legacy account within exception scope"] --> B["User submits password over TLS"]
    B --> C["Validate request, rate limit, KDF budget"]
    C --> D["Verify against exact legacy record"]
    D --> E{"Matches?"}
    E -- "No" --> F["Generic error; no migration"]
    E -- "Yes" --> G["Complete MFA/reauthentication per policy"]
    G --> H["Generate new Argon2id record with random salt"]
    H --> I["UPDATE conditioned on old hash + password_version"]
    I --> J{"CAS succeeded?"}
    J -- "Yes" --> K["Mark migrated, audit metadata"]
    J -- "No" --> L["Do not overwrite; reload new version"]
```

### Implementation steps

1. **Inventory:** quantify accounts per algorithm/profile and impacted user groups without logging full hashes.
2. **Prepare new verifier:** configure/benchmark the current KDF library; Argon2id is commonly preferred where suitable, subject to environment constraints.
3. **Verify exact legacy record:** extract stored salt/cost and apply creation-time encoding; never generate a new salt during **verification**.
4. **Enforce additional factors:** if MFA applies, complete all factors before finalizing authentication or issuing sessions after password match.
5. **Compute new hash:** pass the **just-verified plaintext password** with a fresh random salt into the current KDF profile.
6. **Conditional write:** update only if `password_version` and the old record match, preventing overwrites of concurrent changes/resets.
7. **Retire exception for migrated record:** switch account to `current` with no future fallback to legacy.
8. **Track remaining backlog:** migration rate, dormant accounts, record errors, reset counts, and time left until expiry.

**Legacy hashes cannot be upgraded simply by hashing the old digest with Argon2id** and pretending that represents the original password. Without plaintext at valid user authentication, options are **waiting for valid login or executing a verified reset/recovery**.

### CAS pseudocode for password migration

```sql
-- Execute after valid verification and computing new_hash per policy;
-- all :... are bound parameters, never manual SQL string concatenation.
UPDATE account_credentials
SET password_hash_record = :new_hash,
    password_scheme = 'argon2id-current',
    password_version = password_version + 1,
    password_updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_scheme = :expected_legacy_scheme
  AND password_hash_record = :old_hash
  AND password_version = :expected_version;

-- 1 row: migration succeeded.
-- 0 rows: state changed; reload, DO NOT blindly retry write.
```

If password history is retained per policy, moving the old record into history and updating current must happen **atomically** under controlled retention. Legacy weak-hash records remain sensitive; do not keep them indefinitely just to "fill history".

### When legacy verifiers are no longer available

If an algorithm is far too weak, passwords cannot be verified safely, or the deadline passed, route users to an **authenticated password reset/account recovery flow**. Turning off legacy password paths may disrupt access briefly, yet is safer than "guessing" or skipping verification. Prepare options beforehand for users lacking email/MFA access without turning manual support into a backdoor.

## 10. Special edge cases: bcrypt, Unicode, null bytes, and old clients

### Bcrypt and the 72-byte limit

In many bcrypt implementations, **only the first 72 bytes** of a password participate in hashing. Two distinct long passwords sharing those 72 bytes may verify identically. Newer libraries may **reject** oversized inputs instead of truncating silently, causing compatibility failures on library upgrades.

For legacy records:

- Determine the exact library version that created the hashes and how it handled **UTF-8 bytes**, NUL bytes, Unicode, and input limits.
- Never do `password[:72]`, which slices **72 characters** rather than 72 bytes; nor blindly slice 72 bytes and decode improperly.
- Never add pre-hashing in front of bcrypt if older hashes were computed differently—it will fail to verify legacy records.
- If legacy accounts still verify via truncation, recognize the risk and require resets/migration to a newer KDF per policy; never carry truncation forward into new-password creation.

### Unicode, whitespace, and encoding

Strings like `"é"` and `"e" + combining mark` appear nearly identical yet use different code points/bytes. Legacy systems may have applied NFC normalization or none at all; one may have called `trim()` while another preserved spaces.

**Legacy login flows must match the exact rules used when records were created**, never silently lowercasing, stripping, removing accents, or probing every normalization to "boost match rates". Trying multiple candidate interpretations widens the set of accepted passwords. If exact historical rules are unclear, verify against deployment evidence and **authorized test vectors** before enabling—never guess using real passwords from logs.

### Clients allowing only short passwords

For an old app capping passwords at 16 characters, the ideal fix is **upgrading the client or protocol**. If an identity gateway can sit in front, evaluate token/SSO delegation rather than forwarding weak passwords from modern apps down to legacy backends.

Do not store a second "shortened" password in the DB, create SHA-256 shadows, or ask users to reuse weak passwords across new and legacy apps. When operating service accounts tied to weak protocols is unavoidable, **isolate dedicated identities/secrets** with least privilege, rotation, monitoring, and a retirement plan.

## 11. Compensating controls: what can and cannot they do?

| Control | What it mitigates | Remaining limit |
| --- | --- | --- |
| **MFA / FIDO2/WebAuthn** | Prevents guessed/leaked passwords alone from succeeding on standard login. | Does not strengthen old hashes when the DB leaks; weak recovery can bypass MFA. |
| **Rate limits / account throttling** | Slows online guessing and credential stuffing; bounds KDF load. | Cannot stop offline cracking; hard locks risk account DoS. |
| **Network / conditional access limits** | Restricts where legacy apps or privileged accounts can be reached. | Attackers may pivot inside trusted networks or hijack active sessions. |
| **Least-privilege DB/backups and monitoring** | Lowers hash theft likelihood and speeds detection of unusual reads. | Cannot repair weakness of already-exposed records. |
| **Breach screening on create/change** | Blocks common/leaked passwords in the active dataset. | Does not prove absence from all leaks; cannot scan plaintext from old hashes. |
| **Reauthentication before sensitive actions** | Reduces impact of hijacked sessions during password/MFA changes. | Cannot substitute for session, recovery, and verifier hygiene. |
| **Network segmentation / least privilege** | Contains blast radius if legacy systems/accounts are compromised. | Does not protect users reusing the same password elsewhere. |

Risk assessments must state explicitly **which controls mitigate online attacks** and **why remaining offline risk is or is not acceptable**. Never write "we have MFA, so MD5 is safe".

## 12. Exception retirement plan

An exception is acceptable only with an exit path:

```text
Inventory -> Approve time-bounded exception -> Add safe legacy verifier
         -> Enforce compensating controls -> Migrate on successful login
         -> Notify/reset dormant accounts -> Disable weak verifier
         -> Remove obsolete secrets/code -> Audit and close exception
```

### Proposed governance milestones

| Milestone | Observable outcome | Verification artifact |
| --- | --- | --- |
| **M0 — Inventory** | Legacy record counts, algorithms/costs, traffic, and impacted cohorts. | Baseline metrics, risk assessment, owner. |
| **M1 — Stop debt growth** | Zero new/changed passwords produce legacy hashes. | Registration/change/reset tests and code-path audit. |
| **M2 — Automatic migration** | Valid legacy verification triggers rehash after full auth. | Migration success, CAS conflict, and error metrics. |
| **M3 — Handle dormant accounts** | Inactive users receive clear reset/recovery paths. | Communication/support plan and backlog counts. |
| **M4 — Revoke exception** | Legacy schemes/profiles disabled; obsolete keys/configs/code removed. | Fail-closed tests and documented safe rollback plan. |
| **M5 — Audit closure** | Zero unapproved legacy exceptions remain. | Exception marked `closed` with sign-off evidence. |

**Never delete or switch off legacy verifiers blindly** while accounts remain unhandled with no viable recovery. Equally, never extend exceptions indefinitely for "a handful of infrequent users" when a forced reset and vetted ownership verification can resolve them.

### Metrics free of sensitive data

- Account counts aggregated by `password_scheme` and `cost_profile`.
- Legacy verify success/failure counts and categorized support errors.
- Rehash success rate, CAS conflict rate, and accounts exited from exception scope.
- Time remaining until `exception_expiry`, dormant account count needing reset.
- KDF latency p95/p99, peak RAM/CPU, in-flight KDF counts, and overload rejections.
- Impacted login/recovery rates and rate-limit false positives.

Never log **passwords, peppers, full hash records, recovery tokens, or OTPs** in logs, metric labels, analytics, or support tickets while tracking migration.

## 13. Handling exception expiration and failures

| Situation | Safe decision | Avoid |
| --- | --- | --- |
| Valid legacy record within window | Bounded verification per exact scheme/profile, complete MFA, rehash per policy. | Creating new legacy hashes or skipping rate limits. |
| Legacy exception expired | Stop verification per policy; guide users to protected reset/recovery. | Silent extensions or unmonitored fallbacks. |
| Corrupted record / missing salt | Alert on data error and use recovery flow. | Fabricating salts, skipping verification, or letting parser errors pass. |
| Cost tampered to extreme values | Block before KDF, raise internal alert, investigate. | Passing arbitrary costs directly to libraries. |
| New library changes bcrypt/encoding semantics | Halt release, verify test vectors / controlled rollback. | Unapproved multi-truncation or multi-normalization retries. |
| Legacy hash leak | Trigger incident response, assess offline guessing, reset passwords/sessions as needed. | Claiming MFA eliminates all risk. |
| CAS rehash fails | Reload version/record; never overwrite newer changes. | Retrying unconditional `UPDATE`. |
| Infra error, OOM, or DB timeout | Separate from `MISMATCH`, grant no access, alert operations. | Collapsing everything into "wrong password" or "verified". |

Reset/recovery paths require random tokens, scope, expiry, single-use, rate limiting, MFA protection where applicable, and anti-enumeration. An expired legacy exception **never authorizes helpdesk staff to strip MFA solely from publicly searchable personal details**.

## 14. Testing exceptions before and during migration

| Test scenario | Expected result |
| --- | --- |
| New account created while legacy verifier active | Hashes strictly with current KDF/cost; no path writes `PBKDF2-v0`. |
| Legacy account changes/resets password | New record gets fresh random salt and current scheme, never recreates legacy hash. |
| Login with valid enrolled legacy record before expiry | Verifies cleanly, advances to MFA; rehashes once conditions pass. |
| Login with legacy record lacking enrollment | Rejected; never enables exception purely from hash prefix. |
| Expired legacy exception | Rejected cleanly; recovers via legitimate reset/recovery. |
| Unrecognized record / missing salt / non-allowlisted cost | Fails closed; never runs KDF with unchecked parameters. |
| Wrong password on Argon2id account | Never tries PBKDF2/MD5; returns generic error. |
| Legacy bcrypt with Unicode / >72 bytes | Matches proven semantics with migration plan; no ad-hoc slicing. |
| Old password fails new-creation rules | Still logs in against legacy verifier; new-password rules apply on change. |
| Proposed new password found in breach dataset | Rejected on registration/change/reset per breach policy. |
| Password matches while MFA incomplete | No full session issued, no sensitive actions permitted. |
| Rehash racing with password change/reset | CAS preserves newer record; conflict handled safely. |
| 100+ concurrent logins on memory-hard records | Rate limits and KDF budgets keep RAM/CPU bounded. |
| Information leakage in logs/traces/error trackers | Zero passwords, full salts/hashes, peppers, OTPs, or tokens. |
| Dormant accounts approaching deadline | Notification/recovery plan and accurate backlog metrics exist. |
| Closing the exception | Legacy verifier uncallable; obsolete configs/keys retired per policy. |

### Conceptual policy-gate test example

```python
# Policy-check pseudocode (not standalone runnable):
assert register_new_password(...).scheme == "argon2id-current"
assert verify_existing_password(legacy_allowed, correct_password, before_expiry)
assert raises_unsupported(
    lambda: verify_existing_password(legacy_allowed, correct_password, after_expiry)
)
assert raises_unsupported(
    lambda: verify_existing_password(legacy_not_enrolled, correct_password, before_expiry)
)
assert not verify_existing_password(current_argon2id, wrong_password, before_expiry)
# Plus verify the PBKDF2 verifier is never invoked on Argon2id mismatches.
```

Unit tests must be paired with **integration tests** covering real database records, historical library encoding quirks, transactions, MFA, APIs, and observability. Never use real user passwords as test vectors or commit them into repositories.

## 15. Common mistakes

| Mistake | Why dangerous? | Right approach |
| --- | --- | --- |
| Global `legacy_mode` flag applied across all accounts. | Weak paths spill onto new users. | Scope strictly by scheme/account/operation/expiry. |
| Retrying MD5 or PBKDF2 when Argon2id fails. | Unclear downgrade logic widens accepted inputs. | Select verifier strictly from trusted record/schema. |
| Accepting fast SHA-256 for new passwords during an exception. | Rapid offline cracking on DB breach. | Never create new weak hashes; only verify old records under controls. |
| Hashing an old digest with Argon2id and calling it migrated. | New record does not hash the actual password. | Rehash from freshly verified plaintext or reset. |
| Disabling MFA for legacy cohorts to avoid compatibility work. | Single password leak enables account takeover. | Maintain/add compensating controls or safe access alternatives. |
| Auto-trimming, lowercasing, or probing encodings before verify. | Alters secrets or expands accepted password set. | Document and match exact versioned semantics. |
| Slicing passwords to fit bcrypt limits without testing. | Collides distinct long passwords into one secret. | Analyze historical byte-limit semantics and manage migration. |
| Passing unchecked DB PBKDF2 iterations or Argon2id `m`. | Triggers CPU/RAM DoS. | Profile allowlists and concurrency budgets. |
| Declaring an exception safe because rate limiting is enabled. | Rate limiting does not protect offline dumps. | Assess residual risk and protect DBs/backups. |
| Omitting deadline, owner, or exit criteria. | Legacy lingers forever and scope creeps. | Approved exception register with closure evidence. |
| Logging full hashes/secrets to debug legacy accounts. | Exposes material for offline cracking. | Log only aggregated schemes/profiles/metrics and safe request IDs. |
| Enforcing new creation policy at login, blocking old passwords. | Locks out legitimate users before migration. | Separate login verification from password-creation validation. |
| Rehashing `UPDATE` without version checks. | Overwrites a password the user just changed. | CAS on version and old hash; handle conflicts cleanly. |

## 16. Practical scenarios

**Scenario A — Legacy PBKDF2 with 100,000 iterations.** The service now uses Argon2id; engineering wants to purge all old records immediately, yet many users have not signed in all year.

*Analysis:* Enable a time-bounded legacy verifier for the inventoried historical set, paired with MFA/rate limits and rehash on valid login. Prepare reset/recovery for dormant accounts, and block any new PBKDF2-v0 creation post-cutover.

**Scenario B — Old bcrypt client truncated passwords at 72 bytes.** A library upgrade rejects long passwords, locking out some users.

*Analysis:* Verify legacy semantics and affected scope via authorized test vectors; never slice 72 **characters** or change encodings arbitrarily. Provide a bounded compatible verification path followed by mandatory password replacement, or reset if safe verification is impossible.

**Scenario C — New accounts hashed with MD5 because one service set `LEGACY_AUTH=true`.** An exception meant for one old cohort leaked into registration.

*Analysis:* Policy isolation failure. Block MD5 creation immediately, restrict exceptions strictly to migration-marked verifiers, identify and remediate wrongly created records, check audits, and update tests.

**Scenario D — After MFA, two requests update `password_hash` simultaneously.** One is a password change and the other is a legacy rehash.

*Analysis:* Both must use version/CAS. A losing rehash must never overwrite a newly set password; reload state safely without minting sessions on stale policy state.

**Scenario E — Legacy device supports only 8-character passwords.** Product wants to lower length rules for all accounts so the device works.

*Analysis:* Never weaken system-wide policy. Evaluate gateways/SSO or isolated device-specific accounts with least privilege, network segmentation, and device replacement schedules. If risk stays unacceptable, retire the integration.

**Scenario F — User with an older short password blocked at login by new creation rules.** Validator demands 15 characters on every submitted password before calling the verifier.

*Analysis:* New-password creation rules should not reject login candidates for historical accounts holding valid older secrets. Verify against the record; after authentication and required factors pass, prompt/require setting a compliant new password.

**Scenario G — Part of an old database lacks salts.** Code invents a static salt to "restore" verification.

*Analysis:* Legacy verifiers cannot be reconstructed by fabricating metadata. Investigate record provenance and check for valid backups/metadata; otherwise require recovery/reset—never grant access via fabricated matches.

**Scenario H — Exception expired with no accountable owner.** The app keeps legacy endpoints because "removing them might break something".

*Analysis:* Assign an owner, measure backlog, make a risk decision, and prepare user support. Any genuinely necessary extension must undergo a **fresh, time-bounded approval with compensating controls**—never automatic renewal.

### Pre-approval checklist for an exception

- [ ] Defined **system, account population, scheme/profile, operation, and expiration date**.
- [ ] Assigned owner, risk approver, technical evidence, and closure criteria.
- [ ] Exception never creates weak new hashes or permits non-compliant new passwords.
- [ ] Historical verifier and profile allowlist enforced; no fallback on verification failure or client flags.
- [ ] Bounded request bodies, password sizes, record formats, work factors, rate limits, and KDF concurrency.
- [ ] Verified encoding, Unicode, and bcrypt byte-limit semantics from documented evidence.
- [ ] MFA/conditional access, least privilege, and DB/backup controls scaled to risk.
- [ ] Distinguished password mismatch, unsupported record, infra failure, and expired exception.
- [ ] Rehash on valid verification uses current KDF and fresh salt; CAS prevents overwriting password changes.
- [ ] Reset/recovery paths ready for unverifiable and dormant accounts.
- [ ] Metrics tracked by scheme/profile and expiry; **never log passwords or full hash records**.
- [ ] Tests block creating new legacy credentials and disallow MD5/SHA-1 fallbacks.
- [ ] Plan verified for disabling old verifiers, cleaning keys/configs, notifying users, and closing the exception.

## 17. Key takeaways

**A legacy system exception is a temporary risk-governance decision, not a parallel password standard.** Supporting verification of pre-policy records may be necessary, but must stay strictly bounded by **record, account, operation, deadline, and approver**. All new passwords must satisfy current policy and be stored using an appropriate password KDF, random salts, and benchmarked costs.

The ultimate goal is **retiring the exception**: verify valid legacy records, complete MFA requirements, rehash the user-supplied password with a fresh salt via CAS, and provide safe recovery for unmigrated accounts. Compensating controls like rate limiting, MFA, and network segmentation cut online risk, yet **never eliminate offline guessing risk** if weak hashes leak.

### References

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password policies, common/breached password lists, and authenticator management.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, salts, work factors, and upgrading password hashes.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, login throttling, error handling, and account protection.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA and protecting login/recovery flows.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens and safe recovery when legacy records cannot verify.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — structure, variants, and parameters of Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — APIs for verifying and rehashing password hash records.