# Closing Old Formats During Password Hashing Algorithm Migration

## 1. What Does "Closing Old Formats" Mean?

When a system upgrades password storage from **direct MD5/SHA-1, PBKDF2, or older bcrypt** to a current approach such as **Argon2id** (or another organization-approved algorithm), multiple **password verifier formats** usually coexist for a period. The system must read old formats to verify users while writing all new passwords under the new standard. The hard problem arrives at the final step: **when can you stop accepting old formats without losing access, losing data, or reopening vulnerabilities?**

This is the topic **"Closing Old Formats"** in the **Algorithm Migration** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module aims to store and verify passwords securely against **offline guessing**, distinguish password hashing from encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, use salts, tune costs, upgrade hashes, and protect login flows.

**Closing an old format** (*retiring/decommissioning a legacy verifier format*) is the controlled set of changes to:

1. **Stop creating** new verifiers in the legacy algorithm/format across every write path.
2. **Stop accepting login verification** under the legacy format after a cutoff milestone, except under an explicitly approved transition mechanism.
3. Handle **unmigrated accounts**, especially long-inactive accounts, via recovery/reset or another approved plan.
4. **Remove legacy code paths, dependencies, and configurations** through an evidence-backed rollout.
5. Control legacy artifacts remaining in **password history, backups, replicas, snapshots, analytics systems, and logs**, never claiming complete removal without proof.

> **Separate two decisions:** "Stop creating old hashes" can happen **before** "stop verifying old hashes." And "stop verifying old hashes on login" **does not mean** every trace of old verifiers has vanished from storage or backups.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **verifier format**, **KDF algorithm**, **version**, **work factor**, **acceptance policy**, and **residual legacy data**.
- Design a **dual-reader/single-writer** phase: controlled reading of old formats while writing solely the target format.
- Define readiness criteria for closing legacy based on **record counts, usage levels, recovery plans, and deployment evidence**.
- Handle long-inactive accounts **without plaintext passwords**, avoiding "upgrading costs" by editing or re-hashing old verifiers.
- Build a **server-side policy verification gate**: deciding `VERIFY_CURRENT/VERIFY_LEGACY/RESET_REQUIRED/INVALID_VERIFIER` before invoking KDFs, then separating `MATCH/MISMATCH/ERROR`.
- Execute **versioned/CAS** rehashing to prevent restoring old passwords via races with password changes/resets.
- Plan rollbacks, monitoring, retention, and post-cutoff incident handling **without silently downgrading security**.
- Design checklists, test suites, and verification exercises for the closure phase.

## 2. "Format" and "Algorithm" Are Not the Same

**Algorithm** defines the calculation creating/verifying passwords: Argon2id, bcrypt, scrypt, or PBKDF2-HMAC-SHA-256. **Format** defines how a verifier is encoded and stored: prefix, version, salt, cost, digest, encoding scheme, and sometimes key/pepper metadata.

Examples:

| Record | Algorithm | Data Needed to Verify | What to Watch When Closing |
| --- | --- | --- | --- |
| `$argon2id$v=19$m=...,t=...,p=...$...` | Argon2id | PHC containing version, `m/t/p`, salt, and digest | Permitted formats/params need resource bounds |
| `$2b$12$...` | bcrypt | Cost and salt embedded in string | Prefixes and legacy **72-byte** input behavior |
| `pbkdf2_sha256$iterations$salt$key` | PBKDF2-HMAC-SHA-256 | PRF, iterations, salt, and derived key | Illustrative custom string, not a universal cross-library format |
| `scrypt$N$r$p$salt$key` | scrypt | `N/r/p`, salt, key, and encoding | Multiple record versions may share the same algorithm |
| `sha1_hex_without_salt` | Direct SHA-1 | Fast digest | **Unsuitable** for storing new password verifiers |

Strings in the table are **structural examples**; not all are verbatim parseable verifiers. One application might hold **two different legacy formats both using PBKDF2**, e.g., one with hex salts and another with Base64 salts, or one storing iterations in a separate column. When "closing an old format," know the exact **format ID/version**, not just the algorithm family.

### 2.1. Often-Overlooked Differences

- **Raising cost within the same algorithm:** PBKDF2 100,000 iterations → 600,000 iterations, or Argon2id changing `m/t/p`. This is a **parameter policy migration**, potentially keeping the same format.
- **Swapping algorithms:** bcrypt → Argon2id. This is an **algorithm migration** and usually changes format.
- **Changing encoding/verifier wrappers:** PBKDF2 hex salt → PBKDF2 Base64 salt; adding a version field; migrating custom strings to PHC. The algorithm may stay identical while the old parser still needs closing.
- **Changing pepper/key versions:** can affect verification even when algorithm and encoded string stay identical; needs a dedicated key rotation plan.
- **Changing password input processing:** UTF-8, Unicode normalization, legacy 72-byte bcrypt, or pre-hashing. If migration breaks the old contract during verification, valid users can be locked out despite right passwords.

**Closing a format** is an **acceptance and storage-lifecycle decision**, not a direct byte transformation between two hash strings.

## 3. Why Can't Old Hashes Be Bulk-Converted Into New Hashes?

A verifier like `bcrypt(password, salt, cost)` or `PBKDF2(password, salt, iterations)` is a **one-way result**. From it, the system **has no plaintext password** to compute `Argon2id(password, fresh_salt, new_cost)`.

Never write:

```text
new_hash = Argon2id(old_bcrypt_hash)
new_hash = Argon2id(old_pbkdf2_digest)
new_hash = edit(old_phc_string, "m=65536,t=3,p=1")
```

These **do not produce an Argon2id verifier of the original password**. They verify the *old hash string* or corrupt metadata. If building a custom multi-layer hashing design, document its own protocol and threat model; **never treat it as standard migration from bcrypt/PBKDF2 to Argon2id**.

### 3.1. Three Ways to Bring Accounts to the New Standard

1. **Rehash-on-login:** user supplies valid password; legacy verifier checks it using stored salt/cost; app creates a **new verifier from the verified plaintext** and writes conditionally.
2. **Password change/reset:** after securely proving authority to change/reset, user sets a new password; app creates a new verifier using current algorithm and fresh salt while handling reset tokens/sessions transactionally.
3. **Authentication method shift:** accounts may adopt passkeys/SSO or other organization-approved methods. When retiring password login for an account, close the legacy verifier via a **disable password credential** model rather than pretending to rehash a password absent from memory.

For accounts **inactive for years**, no universal safe way exists to auto-rehash from stored verifiers. The system must keep legacy verifiers until the transition deadline or **route accounts through an approved recovery flow** before allowing further password logins.

### 3.2. Password History Also Holds Old Formats

An account might already hold a **current Argon2id verifier** while `password_history` still contains legacy bcrypt/PBKDF2 entries. Disabling legacy verification in **login** differs from dropping **password reuse checks** against historical verifiers. Make an explicit choice:

- Retain a legacy adapter authorized **strictly for password-history checks** during the retention window;
- Expire old history per policy and accept the reduced reuse-check window;
- Or design another approved recovery/migration path.

Never let an `unsupported history verifier` error turn into "new password doesn't match history," as that silently weakens reuse enforcement. Conversely, keeping old code forever solely to read expired history records needlessly preserves legacy surface.

## 4. Separating Two Closure Points: No New Writes vs. No More Verifications

A safe migration pattern uses **dual-reader/single-writer** during transition:

```text
Transition phase
----------------
READ / VERIFY:
    Current Argon2id    -> allowed
    Old bcrypt/PBKDF2   -> allowed per legacy allowlist and cost bounds
    Unknown format      -> controlled error

WRITE / NEW HASH:
    Only Argon2id under current policy, fresh salt
```

At closure:

```text
Closure phase
-------------
READ / VERIFY:
    Current Argon2id    -> allowed
    Old bcrypt/PBKDF2   -> NOT allowed for login; route to recovery/reset
    Unknown format      -> controlled error

WRITE / NEW HASH:
    Only Argon2id under current policy, fresh salt
```

**Note:** Argon2id is used here as a common target example; where compliance or infrastructure dictates, the target algorithm may be **approved scrypt or PBKDF2** with matching salt/cost. Old-format closure mechanics **do not depend exclusively on Argon2id**.

### 4.1. Never Rely on Client-Supplied Flags

Clients must never send `allow_legacy=true`, `algorithm=sha1`, `skip_migration=true`, or a "special" prefix to unlock old verifiers. Acceptance decisions come from:

- **Verifier/format ID** in server-managed storage;
- **Release rollout policy** at the auth service;
- **Account credential state** and migration deadline;
- **Recovery workflows with proven authority**.

Both "user adding a prefix to password to force legacy mode" and "HTTP request specifying verification algorithm" must be blocked.

## 5. Inventory: Close Only When You Know What Is Still in Use

The first step is not deleting bcrypt code or PBKDF2 parsers—it is **measuring how many verifiers still depend on each format**.

| Data Category | Questions to Answer | Safe Collection Method |
| --- | --- | --- |
| **Current password verifier** | How many accounts still hold old formats? How many are active? | Aggregate by format ID/version from permissioned DB |
| **Password history** | How many old entries need reuse checking? What is retention? | Aggregate by format + retention policy |
| **Reset/password change** | Do any flows still **write** old verifiers? | Internal `hash_created_format` telemetry + integration tests |
| **Import/onboarding** | Do batch workers, admin tools, or old systems still create legacy hashes? | Test all write paths and running code versions |
| **Backups/replicas/snapshots** | Which copies still hold legacy verifiers? | Inventory backup metadata and retention; never dump raw secrets |
| **Dependent services** | Do any services or cron jobs still call old verifiers? | Dependency inventory, tracing events per format family |
| **Inactive accounts** | Who missed rehash-on-login? | Age buckets, counts, and verified recovery channels |
| **Pepper/key versions** | Which keys do old formats depend on? When can keys retire? | Version metadata and KMS runbooks; never export key material |

### 5.1. SQL Format Counts — Only in Authorized Environments

Illustrative schema assuming a consistently updated `verifier_format` column:

```sql
-- Sample aggregate; adapt tables/columns to real schema.
SELECT verifier_format, COUNT(*) AS accounts
FROM users
WHERE password_login_enabled = TRUE
GROUP BY verifier_format
ORDER BY verifier_format;

-- Inactivity breakdown; timestamps and active definitions
-- must be approved; never export account IDs in reports.
SELECT verifier_format,
       CASE
           WHEN last_successful_password_login_at IS NULL THEN 'never'
           WHEN last_successful_password_login_at < :cutoff THEN 'dormant'
           ELSE 'recent'
       END AS activity_bucket,
       COUNT(*) AS accounts
FROM users
WHERE password_login_enabled = TRUE
GROUP BY verifier_format,
         CASE
             WHEN last_successful_password_login_at IS NULL THEN 'never'
             WHEN last_successful_password_login_at < :cutoff THEN 'dormant'
             ELSE 'recent'
         END;
```

These are **illustrative queries**, not meant to run directly on production. `last_successful_password_login_at` differs from `last_login_at` if SSO/passkeys exist; accounts without recent password logins **are not necessarily inactive**. Additionally, `password_login_enabled=false` records may still hold legacy verifiers in DBs/backups despite no longer serving logins: **count storage exposure separately**.

### 5.2. Do Not Look Only at Recent Traffic

Seeing zero successful bcrypt verifications for 30 days **does not prove** zero bcrypt accounts remain. Reasons include:

- Infrequent users or extended absences;
- Accounts with password login temporarily disabled;
- Batch workers that haven't run or deployment regions still on old builds;
- SSO/passkey logins masking old local password credentials;
- Legacy code surviving inside standby images or DR environments.

To close safely, combine **data inventory, usage metrics, recovery readiness, deployment state, and risk criteria**. **Never rely solely on the absence of log events** as proof.

## 6. Defining Explicit Migration States

A state machine prevents ops teams from interpreting "migrated" differently.

| State | New Writes | Legacy Login Verify | Legacy Data Remaining | Goal |
| --- | --- | --- | --- | --- |
| `LEGACY_ACTIVE` | May still write old | Yes | Yes | Initial pre-start state only; end promptly |
| `NEW_WRITES_ONLY` | **New format only** | Yes per allowlist | Yes | Close all legacy write paths |
| `DRAINING_LEGACY` | New format only | Yes, temporary, time-bound | Declining | Rehash-on-login, change/reset, handle dormant |
| `CUTOFF_ENFORCED` | New format only | **No legacy login** | May remain | Redirect to verified recovery/reset |
| `FORMAT_CLOSED` | New format only | No; old code/flags removed | May remain in backups/history | Close code paths + monitor |
| `RETENTION_COMPLETE` | New format only | No | Data handled per retention | Confirm deletion/backup bounds; never guess |

**`CUTOFF_ENFORCED` differs from `FORMAT_CLOSED`.** You can halt legacy acceptance at the policy gate while keeping a release with parsers/telemetry to classify records and route users to recovery. Remove old libraries/adapters completely only once zero valid dependencies remain. **`FORMAT_CLOSED` also differs from `RETENTION_COMPLETE`** since backups may not yet have expired.

### 6.1. Lifecycle Diagram

```mermaid
flowchart TD
    A["Inventory format/cost/usage and set target"] --> B["Close all legacy WRITE paths"]
    B --> C["Dual-reader / single-writer"]
    C --> D["Rehash-on-login after MATCH; CAS"]
    D --> E["Authorized change/reset; handle dormant accounts"]
    E --> F{"Cutoff criteria met?"}
    F -- "Not yet" --> G["Remeasure coverage, fix writers/readers, recovery"]
    G --> E
    F -- "Yes" --> H["CUTOFF: legacy password logins rejected"]
    H --> I["Canary, metrics, recovery/DR tests"]
    I --> J{"Anomalies?"}
    J -- "Yes" --> K["Halt rollout/restore service safely, no silent downgrade"]
    K --> I
    J -- "No" --> L["Remove legacy adapters, dependencies, keys conditionally"]
    L --> M["Handle history, backups, and retention"]
```

### 6.2. "Closed" Must Be Stated with Evidence

An auditable statement:

> "Since deployment version X, all new password verifiers use Argon2id policy P. Since cutoff C, logins do not run legacy bcrypt/PBKDF2; unmigrated accounts require verified recovery. Legacy code and keys serving only old logins were removed in release Y. Old verifiers in backups are retained until retention expiration R."

This beats claiming "all bcrypt was deleted" when in reality a flag was toggled on one service or copies remain in backups.

## 7. Locking the Target Format and Acceptance Policy

The new format must store sufficient information to **verify accurately when policy changes next**:

- **Algorithm/variant and version**, e.g., Argon2id version 19.
- **Independent salt**, sufficiently random, preserved inside the encoded verifier.
- **Cost parameters**: Argon2id `m/t/p`, bcrypt cost, scrypt `N/r/p`, PBKDF2 PRF/iterations.
- **Digest/derived key** and library-supported encoding.
- **Policy version** or migration metadata if the system spans multiple phases.
- **Pepper/key version** if using external secrets; never store key material alongside verifiers.

Never hard-code doc cost numbers as guaranteed safe across every infrastructure. Argon2id `m=65536 KiB, t=3, p=1` is an illustrative record format example; production choices require approved guidance and **p95/p99 and RAM/concurrency** benchmarks, especially under high login volume.

### 7.1. When the New Policy Changes Mid-Closure

If an organization already moved bcrypt → Argon2id yet bumps `m/t/p` before cutoff, separate:

- **New format** with **insufficient cost**: continue `check_needs_rehash` within Argon2id.
- **Old format**: still relies on legacy verifiers.
- **Corrupt/unparseable verifier**: never treat as "old" and run a weak fallback.

Too many simultaneous changes hinder debugging. Keep **explicit policy versions**, per-change rollouts/metrics, and recovery plans. Never apply the **new policy's** cost to verify an old verifier; libraries must read the **stored cost**.

## 8. Safe Dual-Reader/Single-Writer During Draining

**Invariant 1:** all credential write paths—signup, change/reset, admin recovery, batch/import, legacy system flows—must emit the **current format**, with zero legacy writers left.

**Invariant 2:** while legacy verification remains active during transition, permit only **allowlisted algorithms and format IDs** with cost/length/encoding checks. Never let clients pick algorithms.

**Invariant 3:** **rehash-on-login** runs only after `verify` against the old verifier truly matches. Never generate a fresh salt to compare two encoded hashes, and never re-hash the old hash.

**Invariant 4:** when credential version changes, background/login rehashing **must never overwrite** a new password with a verifier from the old password.

**Invariant 5:** a matching `verify` is **just one factor**; MFA/step-up, account policies, and session issuance must still complete. Rehashing does not prove login succeeded.

### 8.1. Illustrative Request Flow

```mermaid
sequenceDiagram
    participant U as User
    participant S as Auth service
    participant DB as Credential store
    U->>S: Password candidate over HTTPS
    Note over S: Early throttling + KDF concurrency gate
    S->>DB: Fetch verifier + credential_version
    DB-->>S: Snapshot with format ID
    alt Current format
        Note over S: Verify Argon2id using stored cost/salt
    else Legacy format in transition allowlist
        Note over S: Verify exact legacy scheme with cost bounds
        opt Candidate MATCH
            Note over S: New hash from candidate + fresh salt
            S->>DB: CAS on credential_version/snapshot
            DB-->>S: Updated or conflict
        end
    else Closed / unsupported format
        Note over S: Do not verify legacy password; recovery per policy
    end
    Note over S: MFA/policy and session; never report success early
    S-->>U: Safe public result
```

### 8.2. Special Legacy Verifier Cases

| Legacy Format | Migration Issue | Handling While Permitted |
| --- | --- | --- |
| **bcrypt** `$2a$/$2b$` | Cost and version; older libraries use only 72 bytes | Use `checkpw` matching old version contract; never truncate arbitrarily |
| **PBKDF2** | PRF, iterations, salt/dklen, and encodings vary | Derive with exact record params; use constant-time digest comparison |
| **scrypt** | `N/r/p`, memory, custom record formats | Validate bounds before KDF; use exact old parameters |
| **Direct fast SHA-1/MD5** | Very fast offline guessing; possibly unsalted | Short transition only if approved; prioritize reset and early closure |
| **Low-cost Argon2id** | Right algorithm, old policy cost | `verify` with stored params; rehash after match |
| **Old pepper version** | Needs exact old key for scheme | Controlled KMS/version lookup; never omit pepper on error |

In very weak legacy cases, continuing verification is a **temporary accepted risk**; some systems should require immediate resets instead of prolonging draining. Base this on **risk severity and security duties**, not on chasing pretty migration percentages.

## 9. Illustrative Python Code: State-Based Format Acceptance Gate

The snippet below **does not execute password KDFs**; instead it implements a **policy gate** ahead of calling a `verify` library. It distinguishes current `format`, transition-only legacy, closed formats, and invalid metadata. Production systems require trusted parsers for encoded verifiers, resource bound checks, and DB read controls.

```python
from dataclasses import dataclass
from enum import Enum


class MigrationMode(str, Enum):
    TRANSITION = "transition"
    CUTOFF = "cutoff"


class GateDecision(str, Enum):
    VERIFY_CURRENT = "verify_current"
    VERIFY_LEGACY = "verify_legacy"
    RESET_REQUIRED = "reset_required"
    INVALID_VERIFIER = "invalid_verifier"


@dataclass(frozen=True)
class VerifierRecord:
    # Fields fetched from server-managed DB, NEVER from client.
    format_id: str
    encoded_verifier: str
    credential_version: int


CURRENT_FORMAT = "argon2id-phc-v19"
LEGACY_FORMATS = frozenset({
    "bcrypt-2b-legacy",
    "pbkdf2-sha256-v1",
    "scrypt-v1",
})


def decide_verifier_gate(
    record: VerifierRecord, mode: MigrationMode
) -> GateDecision:
    if not isinstance(record, VerifierRecord):
        return GateDecision.INVALID_VERIFIER
    if (not isinstance(record.format_id, str)
            or not isinstance(record.encoded_verifier, str)
            or not isinstance(record.credential_version, int)
            or isinstance(record.credential_version, bool)
            or record.credential_version < 1):
        return GateDecision.INVALID_VERIFIER
    if len(record.encoded_verifier) > 512:
        return GateDecision.INVALID_VERIFIER
    if not isinstance(mode, MigrationMode):
        return GateDecision.INVALID_VERIFIER

    if record.format_id == CURRENT_FORMAT:
        # Does not verify here: decides only if current adapter may run.
        if not record.encoded_verifier.startswith("$argon2id$v=19$"):
            return GateDecision.INVALID_VERIFIER
        return GateDecision.VERIFY_CURRENT

    if record.format_id in LEGACY_FORMATS:
        if mode == MigrationMode.TRANSITION:
            return GateDecision.VERIFY_LEGACY
        return GateDecision.RESET_REQUIRED

    return GateDecision.INVALID_VERIFIER
```

**Important boundaries of this code:**

1. `VERIFY_CURRENT` means only **permitted to invoke** the Argon2id verifier; zero conclusion on password match yet.
2. `VERIFY_LEGACY` occurs only in `TRANSITION`; production must limit who may invoke it, policy deadlines, strict parsers, and cost bounds.
3. `RESET_REQUIRED` **is not a mismatch**: the account requires a verified recovery flow, not reopening the old verifier.
4. `INVALID_VERIFIER` must never auto-login or bypass; route to investigation/authorized support.
5. `startswith` and length bounds here **do not replace a KDF parser**: Base64, salt, digest, `m/t/p`, bcrypt cost, PBKDF2 iterations, or pepper schemes are not yet validated.
6. `format_id` strings are **illustrative metadata**; real systems must record exact formats, including legacy prehashing and Unicode normalization where applicable.

### 9.1. Unit Tests Evaluating Policy Only, Without Real Passwords

```python
current = VerifierRecord(
    format_id="argon2id-phc-v19",
    encoded_verifier="$argon2id$v=19$EXAMPLE_PLACEHOLDER_NOT_A_HASH",
    credential_version=10,
)
legacy = VerifierRecord(
    format_id="bcrypt-2b-legacy",
    encoded_verifier="$2b$EXAMPLE_PLACEHOLDER_NOT_A_HASH",
    credential_version=3,
)
unknown = VerifierRecord(
    format_id="unrecognized-fast-digest",
    encoded_verifier="EXAMPLE_NOT_A_VERIFIER",
    credential_version=2,
)

assert decide_verifier_gate(
    current, MigrationMode.TRANSITION
) == GateDecision.VERIFY_CURRENT
assert decide_verifier_gate(
    current, MigrationMode.CUTOFF
) == GateDecision.VERIFY_CURRENT
assert decide_verifier_gate(
    legacy, MigrationMode.TRANSITION
) == GateDecision.VERIFY_LEGACY
assert decide_verifier_gate(
    legacy, MigrationMode.CUTOFF
) == GateDecision.RESET_REQUIRED
assert decide_verifier_gate(
    unknown, MigrationMode.TRANSITION
) == GateDecision.INVALID_VERIFIER
```

`EXAMPLE_PLACEHOLDER_NOT_A_HASH` is intentionally **invalid**. These tests check policy-gate logic only and **must not be used to prove KDF verification or parser safety**. Real Argon2id/bcrypt/PBKDF2/scrypt tests must use **synthetic verifiers generated by real libraries** and organization-approved legacy samples.

### 9.2. Pseudocode Combining Gate, Verifiers, and Recovery

```text
PSEUDOCODE — not a complete endpoint:

flow  = load_authorized_login_flow(request)
check_early_rate_limit_and_kdf_capacity(flow)
record = credential_store.load_by_identifier(request.identifier)

if record is None:
    verify_controlled_dummy_kdf_under_limits(request.password)
    return generic_login_failure()

decision = decide_verifier_gate(record, server_migration_mode)

if decision == VERIFY_CURRENT:
    outcome = verify_argon2id_with_limits(
        record.encoded_verifier, request.password
    )
elif decision == VERIFY_LEGACY:
    outcome = verify_exact_legacy_scheme_with_limits(
        record.format_id, record.encoded_verifier, request.password
    )
elif decision == RESET_REQUIRED:
    # Never verify legacy; never leak account/format to
    # unverified callers.
    register_recovery_requirement_for_authorized_flow(flow)
    return generic_login_failure_with_safe_recovery_options()
else:
    audit_safe_error("invalid_verifier")
    return generic_login_failure_or_controlled_error()

if outcome == MISMATCH:
    return generic_login_failure()
if outcome == ERROR:
    return safe_failure_and_internal_alert()

assert outcome == MATCH

if decision == VERIFY_LEGACY:
    replacement = hash_password_with_current_policy(request.password)
    changed = credential_store.compare_and_swap(
        user_id=record.user_id,
        expected_version=record.credential_version,
        replacement=replacement,
    )
    if not changed:
        # Password may have changed/reset concurrently.
        return revalidate_current_credential_state_safely()

continue_with_mfa_account_policy_and_session_commit()
```

**Never tell strangers "this account still uses bcrypt."** Format/recovery classification is internal data; exposing KDF type or account existence leads to **account enumeration** and leaks security posture. Legitimate users can be guided to reset over verified channels without disclosing unauthorized details.

## 10. Rehash-on-Login Requires Transactions and Conflict Policies

Suppose:

1. A logs in with legacy password and verifies successfully.
2. A computes a new Argon2id hash without writing DB yet.
3. B resets the password via valid token, writing a new current verifier.
4. A tries writing the verifier from the **old** password.

If A executes an unconditional `UPDATE users SET password_hash = :replacement`, the system can **resurrect the old password** after B's reset.

### 10.1. Using `credential_version`/CAS

```sql
-- Illustrative SQL pseudocode; hash creation occurred in application layer.
UPDATE users
SET password_hash = :new_argon2id_verifier,
    verifier_format = 'argon2id-phc-v19',
    credential_version = credential_version + 1
WHERE id = :account_id
  AND credential_version = :observed_credential_version
  AND verifier_format = :observed_format;

-- Only 1 row updated => migration CAS succeeded.
-- 0 rows updated => conflict or credential changed;
-- never overwrite; reload and apply session decision per policy.
```

For consistency, update **format ID and verifier in the same transaction**. If password history, reset tokens, or audit/outbox tables sit in separate transactions, design matching **atomicity/reconciliation**.

### 10.2. When Should Rehashing Happen?

Rehashing can run **right after verification succeeds** or attach to an appropriate login step, while managing:

- The cost of **two KDFs** (old verify + new hash), memory peaks, timeouts, and concurrent volume.
- Never skewing MFA/step-up logic: **password matched is not session issued**.
- Never endlessly retrying rehash on CAS failure; cap retries or handle via session/policy rules.
- Never pushing **plaintext passwords** into queues/buses to "rehash asynchronously when idle," which creates a new secret store.
- Never replacing the old verifier if verification yields **MISMATCH/ERROR** or access was revoked.
- If credential state changed mid-flow, **revalidate** before issuing a session.

For deferred workflows, pass **metadata without plaintext**; actual rehashing from plaintext must complete while the value stays validly within a single trusted scope.

## 11. Un-Logged-In Accounts: Recovery Plans Instead of Fake Rehashes

**Dormant accounts** are the primary reason rehash-on-login never reaches 100% on its own.

| Group | Risk | Approvable Handling |
| --- | --- | --- |
| Infrequent users with verified recovery email | Legacy hash lingers | Send safe guidance notice; require reset upon return |
| Users who lost access to email/phone | May get locked out post-cutoff | Account recovery with commensurate assurance, not public personal info |
| Accounts with passkey/SSO | Password credential may be unnecessary | Can **disable password login**, after confirming no recovery impact |
| Legacy machine/service accounts | May not use interactive forms | Migrate machine credentials via dedicated mechanisms (service identities/API keys), never email plaintext passwords |
| Locked/suspended accounts | Cannot rehash-on-login yet | Preserve suspension; allow recovery only when authorized |
| Accounts lacking reliable recovery channels | Cutoff causes loss of access | Risk/UX/legal decision; specialized support where appropriate |

**Never email plaintext temporary passwords** for mass migration. Use **CSPRNG reset tokens, TTL, single-use, HTTPS, and anti-enumeration**, letting users pick policy-checked new passwords stored via the current KDF.

### 11.1. Recovery Must Not Become a Weak Shortcut

Closing legacy formats must not lead an organization to replace secure verification with "verify via date of birth/full name" or unprotected OTPs. Attackers target recovery mechanisms because they are **an alternate path to login**.

- Rate-limit reset requests, code/email sends, and token attempts;
- Use only **verified recovery channels** and step-up policies where warranted;
- Never disclose account existence in public responses;
- Never consume reset tokens before the new password passes policy and the transaction commits;
- Revoke old sessions, emit post-commit alerts, and audit safely;
- Support users missing recovery channels via risk-assessed workflows rather than bypassing legacy verifiers.

### 11.2. Completion Percentage Is Not the Only Criterion

`legacy_count = 0` is a very strong signal **if queries cover every active credential store and consistency is proven**. Yet if cutoff arrives with old records remaining, document an **approved decision**: move those accounts to `RESET_REQUIRED`, notify them, and maintain recovery support.

Never silently turn `legacy_count > 0` into "migration failed so keep old logins forever." And never report "100% migrated" when only **100% of recent requests** used the new format.

## 12. Pre-Cutoff Readiness Checklist

### 12.1. Data and Code Evidence

1. **Every writer** confirmed to create only the target verifier: signup, password change/reset, admin tools, import jobs, old workers, and DR deployments.
2. **Complete inventory** of current credentials by format/version/cost and password-login status. Do not rely solely on traffic metrics.
3. **Accounts still on legacy** have clear recovery paths, counts/risk tiers, and approvals.
4. **Password history** has explicit decisions on legacy verification and retention.
5. **Algorithm allowlist** can disable legacy without breaking Argon2id/current, MFA, or sessions.
6. **Cost bounds** enforced before KDFs so old verifiers with absurd parameters cannot cause DoS.
7. **Format parsers** never confuse unrecognized/malformed values with permitted legacy.
8. **Rollback plans** do not default to re-enabling insecure algorithms.

### 12.2. Operational Evidence

1. Login SLOs, KDF p50/p95/p99, peak memory, and error rates measured per format.
2. Telemetry distinguishes `legacy_verify_attempt`, `legacy_verify_success`, `rehash_cas_success`, `legacy_cutoff_denied`, and `recovery_started/completed`.
3. Canary/feature rollouts can **halt deployment** on error spikes without needing public legacy toggles.
4. Support/recovery channels have capacity for returning inactive users.
5. Tested multi-region, replica lag, failover, deploy rollbacks, and older app versions.
6. Reviewed security/privacy impact, backup retention, pepper/KMS keys, and third-party dependencies.

### 12.3. Illustrative Go/No-Go Decision Matrix

| Question | Go When | No-Go When |
| --- | --- | --- |
| Any legacy writers left? | **No**, proven across every write path | Any job or app version still writes old formats |
| Any current legacy left? | **No**, or remaining covered by approved, supported recovery | Unknown count or missing recovery path |
| Is history controlled? | Explicit policy and adapter/retention ready | Disabling login adapter silently skips history checks |
| Tested on DR/other regions? | Tested against actual running images/configs | Tested only on a single staging pod |
| Does rollback weaken auth? | Plan preserves cutoff/fail-closed | Plan relies on re-enabling SHA-1/MD5 indefinitely |
| Are account statuses leaked? | Error/recovery responses resist enumeration | Responses disclose algorithm/format or account existence |
| Sufficient observability? | Counts, latency, errors without secrets | Relies on logging full passwords/hashes |

**Go/no-go must be signed off by authorized risk owners** with concrete evidence and timestamps. Tables are reference frameworks, not automatic production approval.

## 13. Rollout Runbook: Close in Phases, Never Flip Everything Off at Once

### Phase A — Standardize and Lock Legacy Write Paths

- Lock target scheme/format and policy version; standardize approved libraries.
- Consolidate all hash creation to a **single writer**; test secondary paths like imports and reset/admin recovery.
- Emit format metrics **on successful writes**, not just code branches entered.
- Alert on any **new legacy writes**; any occurrence after writer lock is a regression.

### Phase B — Drain Legacy Accounts

- Verify legacy **only within a controlled allowlist**, with deadlines and cost bounds.
- After MATCH, create current verifier with fresh salt, CAS-updating `credential_version`.
- Route all resets and password changes exclusively to the new scheme.
- Keep MFA, rate limits, anti-enumeration, and KDF pool caps active.
- Measure account coverage and categorize dormant accounts; don't measure verify counts alone.

### Phase C — Communicate with Unmigrated Cohorts

- Prepare official recovery channels; instruct users **never to send passwords to support**.
- For suitable account types, consider passkeys/SSO replacing password logins per policy.
- Safely notify users of the cutoff without leaking account status on public APIs.
- Model expected peak load on resets, email/OTP providers, and support when users return together.

### Phase D — Enable Cutoff Gate Under Control

- Deploy policy from the **server**, across approved canaries/cohorts.
- Current-format logins proceed normally; legacy redirects to **recovery** without verifying.
- Watch login failures, `legacy_cutoff_denied`, recovery completions, support tickets, and KDF resources.
- On incident, pause rollout and respond per plan; **never reopen legacy via client flags**.

### Phase E — Remove Legacy Code and Control Residuals

- Once zero permitted dependencies remain, remove legacy adapters, dependencies, and verify-only configs from login.
- Decouple retiring **history verifiers**, old pepper keys, and recovery methods based on real retention needs.
- Scan for **unclosed write paths** via regression tests; inspect images, rollouts, regions, and DR.
- Enforce data/backup retention workflows; assess any **inactive** legacy verifiers remaining in storage.
- Add regression tests ensuring **legacy formats never reappear** in future releases.

### 13.1. Do Not Remove the Library Too Early

Simply **deleting the bcrypt library** while the DB still holds many bcrypt accounts without recovery causes mass errors. First **close acceptance policy**, measure impact, and guarantee recovery; remove dependent code only once operations stabilize. **Library removal** must also check other consumers like password-history checks that might use the bcrypt adapter.

## 14. Rollbacks and Feature Flags: Avoid Reviving Weak Paths

Good rollout plans need escape hatches, yet **not every rollback is security-valid**.

### 14.1. Different Types of Rollbacks

| Action | Acceptable When | Risk |
| --- | --- | --- |
| Roll back buggy UI/recovery wizard | Server policy stays unchanged; fixes UX only | Users may need temporary support |
| Roll back buggy parser/current verifier adapter | Revert target still **blocks legacy** and verifies current properly | Loses compatibility if revert binary is too old |
| Pause cutoff rollout to additional regions | Cutoff not yet active there; approved and controlled | Extends legacy-verify window |
| **Re-enable weak MD5/SHA-1/bcrypt** post-cutoff | Only under strict org exception review, never by default | **Downgrade** and extended attack surface |
| Restore old DB snapshot | Only with approved version/credential reconciliation | Can **restore old hashes, old reset tokens, or revoked access** |

**Prohibition:** If users changed/reset passwords, restoring a DB snapshot that inadvertently makes **old passwords valid again** is a major breach. DR plans must account for credential versions, revoked tokens, session states, and post-snapshot mutations.

### 14.2. Close via Immutable Milestone Policy Versions

To stop an admin from accidentally flipping `allow_legacy=true` in production:

- Deploy controlled, approved **policy versions** via IaC or change management.
- Document cutoff timestamps in runbooks and reflect them in configuration audits.
- Disallow config regressions back to weak formats without an **exception workflow**.
- CI/QA tests enforce legacy rejection post-cutoff, even under misconfigured feature flags.
- Any exception must carry scope, TTL, monitoring, and a removal plan; **never client-triggerable**.

The goal is preserving **operational rollback** while breaking the habit of **security rollback**.

## 15. Backups, Password History, Distributed Data, and Storage Lifecycles

After disabling legacy login, old copies may persist in:

- Scheduled backups or immutable snapshots;
- Lagging DB replicas, CDC/event stores, or DR environments;
- Support or analytics exports;
- Password history within retention;
- Caches/queues and logs that accidentally recorded encoded verifiers;
- Test artifacts, dumps, or manual copies.

**Never promise "old verifiers are completely erased" without inventorying these locations.** Equally, never cite old backups as an excuse to reopen legacy verifiers for login.

### 15.1. What Risk Do Legacy Verifiers in Backups Pose?

If backups are stolen, adversaries can run **offline guessing** even when production no longer uses old hashes. Direct SHA-1/MD5 or low-cost PBKDF2/bcrypt can be cracked far faster than target Argon2id. If users reuse old passwords elsewhere, **credential stuffing** risk persists.

Mitigate by:

1. Least-privilege access, encrypted backups, download audits, and tight retention.
2. Expiring/purging copies on approved schedules without violating legal data-preservation duties.
3. Never restoring old backups into production in a way that **re-enables old formats** unchecked.
4. Running post-restore **password reset/credential-state reconciliation** if data rolled back in time.
5. Handling incidents according to legacy exposure severity; "format closed" does not erase old-data risk.

### 15.2. Password History and Reuse Policies

With `HISTORY_LIMIT=N`, policy may compare new passwords against the current and N previous verifiers. If history holds old formats and you strip the adapter, **never silently skip the check**.

Make explicit choices:

- Keep a **history-only legacy verifier** bounded by retention, unreachable from login, with resource bounds;
- Expire legacy history under an approved policy acknowledging reduced reuse coverage;
- Or design an alternative verification/recovery step.

Test that **closed login** cannot invoke the history adapter as a side door for online password guessing.

### 15.3. Copies Kept "Just to Roll Back" Become Security Debt

Keeping old libraries/secrets/DB snapshots indefinitely "in case we need to re-enable them" sustains weak surfaces and audit burden. Set **explicit retirement dates**, accountable owners, and removal evidence; where regulations require long retention, restrict privileges and isolate copies.

## 16. Post-Cutoff Monitoring and Auditing

Migration programs don't end on the last deploy; you must **catch old paths returning**.

| Suggested Metric / Event | Purpose | Never Record |
| --- | --- | --- |
| `credential.verifier_format.inventory` | Total current records by format/version and activity bucket | Raw verifiers, passwords, emails in labels |
| `credential.hash_created` | Detect any **legacy writer** after new policy | New hashes, salts, peppers |
| `auth.password.legacy_verify_attempt` | Measure legacy dependency during transition | Passwords / encoded hashes |
| `auth.password.rehash_completed` | Count accounts upgraded after MATCH | Candidates or intermediate KDF outputs |
| `auth.password.rehash_conflict` | Spot CAS/races | Raw candidates, reset tokens |
| `auth.password.legacy_cutoff_denied` | Count accounts blocked due to closed format | Exposing format/account to clients |
| `auth.recovery.started/completed` | Evaluate post-cutoff UX/readiness | OTPs/tokens and sensitive fields |
| `deployment.legacy_adapter_present` | Track container images/runtimes still carrying old code | Config secrets/credentials |

**Labeled metrics are frequent leak vectors** if sensitive `user_id`, `email`, `password`, verifier, or `pepper_version` values enter time series. Use format/policy groups and aggregates, backed by restricted-access audit events for investigations.

### 16.1. Key Alerts

- **Legacy writer detected after write cutoff:** treat as a critical regression.
- **Unexpected legacy verify after reader cutoff:** an unclosed code path, region, or instance may remain.
- **Unknown verifier format spike:** possible migration parser bug or bad storage write.
- **Password reset completion drops / abandonment spikes:** dormant cohorts lack workable recovery.
- **Rehash CAS conflict spike:** abnormal races or concurrent credential mutations.
- **KDF p99/RAM spike:** draining verify + rehash exceeding resource budgets.
- **DR deploy/recovery permits old formats:** backups/rollbacks resurrected legacy.

**Do not treat every legacy event as an attack.** It may stem from inactive accounts, unmigrated data, or a stale deployment; investigate in context.

## 17. Post-Closure Regression Testing

### 17.1. Functional Test Matrix

| Test | During TRANSITION | Post-CUTOFF |
| --- | --- | --- |
| Current Argon2id right password | Verify + MFA/policy | **Still** verifies + MFA/policy |
| Current Argon2id wrong password | Mismatch | Mismatch |
| Legacy bcrypt/PBKDF2 right password | Verifies, rehashes per allowlist | **Not verified for login**; routed to safe recovery |
| Legacy bcrypt/PBKDF2 wrong password | Mismatch per policy | No legacy KDF run; no format leak |
| Unknown/malformed hash | Internal error and recovery | Internal error and recovery; no fallback |
| Nonexistent account | Generic response, timing controls | Generic response, timing controls |
| Legacy account, valid reset | New password creates target verifier | New password creates target verifier |
| Password changed mid-rehash | CAS conflict, no overwrite | Version/credential still protected |
| MFA failed after MATCH | No session issued | No session issued |
| Legacy writer from old job/import | **Test must block immediately** | Test must block immediately |
| Legacy password history | Explicit reuse policy | Never silently bypass reuse |
| Backup restore or DR | Approved format policy | Never reopens legacy verification |

### 17.2. Abuse and Resource Tests

- PHC strings with huge `m/t/p`, absurd PBKDF2 iterations, non-allowlisted bcrypt cost, or oversized scrypt `N/r/p`: **never run KDF** before bounding cost/format.
- Nonexistent accounts vs. post-cutoff legacy accounts: public messages never let adversaries distinguish existence or format.
- Client sending `algorithm=md5`, `allow_legacy=true`, or odd headers: **never alters server policy**.
- Hundreds of concurrent logins and rehash-on-logins during transition: rate limits, queues/backpressure, and memory/CPU do not exhaust.
- Used, expired, or replayed reset tokens: create no new verifier and write no bad history.
- Accounts hitting legacy pepper/KMS outages: never omit pepper or treat errors as mismatch.
- Different languages/Unicode and legacy bcrypt over 72 bytes: tested against stored behavior, no arbitrary truncation/normalization.
- Multi-region/CDN/caches/stale configs: cutoff policy applies uniformly with zero nodes accepting legacy hashes.

### 17.3. Testing "Zero Legacy Code Paths"

After removing legacy libraries/adapters, tests should confirm:

1. Production builds/artifacts contain zero legacy dependencies or call paths **for login**.
2. Password history paths (if keeping a dedicated adapter) cannot be invoked via login.
3. All images/regions/DR enforce current policy; old versions cannot accidentally return.
4. No writers emit legacy strings, including support/batch tools.
5. Policy gates block legacy records and route to recovery without crashing or leaking raw formats.
6. Old backups follow safe restore processes so changed passwords never reactivate.

## 18. Common Design Mistakes

| Mistake | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| "Argon2id is enabled for new users, so kill bcrypt now." | Unmigrated users lose access | Inventory, draining, recovery, controlled cutoff |
| "Only checked 7 days with zero bcrypt logins." | Dormant accounts still hold old hashes | Aggregate current records, history, and backups |
| "Bulk rehash via `Argon2id(bcrypt_hash)`." | Not a verifier of the original password | Rehash after MATCH or valid reset |
| "Disable writer via frontend flag." | Other APIs/workers can still write old formats | Lock **every server-side writer** and test |
| "Client-sent algorithm selects verifier." | Forces downgrades or opens oracles | Dispatch from trusted storage and allowlist |
| "Format error? Try SHA-1/MD5 just in case." | Fallback revives weak paths | Internal error/recovery; never try off-policy algorithms |
| "Closing legacy login erased hashes from backups." | Backups/history still yield offline cracking material | Separate retention/inventory/restore controls |
| "Removing bcrypt adapter keeps history reuse working." | May silently skip checks on old hashes | History-only plan or approved retention |
| "All unmigrated accounts reset via security questions." | Weak recovery enables account takeover | Verified channels and risk-based recovery |
| "Rehash succeeded so issue session immediately." | Skips MFA/account policies | Session only after all factors and commit |
| "Rehash needs no version lock." | Races can resurrect old passwords | CAS/recheck on `credential_version` |
| "Need rollback? Leave legacy verify on forever." | Sustains weak surface indefinitely | Operational rollback, no default downgrades |
| "Restore old DB snapshot with no extra steps." | Old passwords/reset tokens can revive | DR/credential-state reconciliation |
| "Legacy count=0 means old data is gone." | History, backups, and copies remain | Separate active login from retention |
| "Just raising Argon2id cost completes migration." | Legacy format/parser/dependencies persist | Address readers, writers, data, recovery, and rollout |
| "Log full verifiers to audit migration." | Creates an offline-crackable hash hoard | Audit format/version/aggregates; never store raw hashes |
| "Every target everywhere must be Argon2id." | Specialized/compliance environments exist | Use policy-approved algorithm matching threat model |

## 19. Case Scenarios and Solutions

### Exercise 1 — Stop Writing First or Stop Reading First?

**Prompt:** 15% of accounts still use bcrypt. The team wants to delete bcrypt verifiers immediately, while new signups in an import job still write bcrypt. Correct order?

**Solution:** Close **all legacy write paths** first; then keep old readers under control during draining, rehash/reset, and measure coverage; close readers only once cutoff/recovery is ready. If writers still emit bcrypt, legacy counts keep climbing and migration never ends.

### Exercise 2 — Two Hashes of the Same Password Differ by Salt

**Prompt:** User enters valid old password; app computes `Argon2id(candidate)` and compares it to the DB's bcrypt string. Why does it always fail?

**Solution:** Different algorithm, salt, and format. Verify candidate with the **old bcrypt verifier and metadata**; on MATCH, compute a **new Argon2id verifier from the candidate** using fresh salt/cost and CAS-update.

### Exercise 3 — Dormant Accounts

**Prompt:** After 90 days with zero PBKDF2 verifications, the DB still holds tens of thousands of current PBKDF2 verifiers. Can you claim 100% migration?

**Solution:** **No.** You proved only zero traffic during the observation window. Inventory current DB records, classify dormant accounts, and prepare recovery/resets or alternatives; if cutting off with legacy remaining, report explicitly how many accounts are **unmigrated**.

### Exercise 4 — Login Closed Yet History Still Holds bcrypt

**Prompt:** All current accounts use Argon2id, yet password history contains bcrypt. Removing all bcrypt functions, the password-change handler catches errors and treats them as non-matching. What is wrong?

**Solution:** Reuse policy can be **bypassed**. Decide on a bounded history-only legacy adapter or approved retention with documented policy impact; never turn unsupported history into a mismatch.

### Exercise 5 — Race with Password Reset

**Prompt:** Request A verifies bcrypt and prepares to write Argon2id. Request B completes a password reset first. A overwrites DB with the old password. What needs to change?

**Solution:** Add `credential_version`/CAS or snapshot checks; if version changed, **do not write** and revalidate policy/session. Never let old rehashes restore reset passwords.

### Exercise 6 — Post-Cutoff Rollback

**Prompt:** Post-cutoff, a UI bug hides the recovery page for some users. The team proposes re-enabling SHA-1 login globally for a week. Should they?

**Solution:** Not as a default choice. Prioritize fixing/rolling back the **UI and recovery flow** while the **server still blocks SHA-1**. Any exception reopening weak formats (if even permitted by org policy) needs risk assessment, tight scope, and expiration—never a broad public flag.

### Exercise 7 — Restoring Old Backups

**Prompt:** DR restores a snapshot predating a password change, returning an old verifier to the DB. Why is this dangerous even though the algorithm is still Argon2id?

**Solution:** The flaw is **credential state rollback**, not just algorithm. Changed or revoked passwords can revive; reset tokens or session state may also revert. Apply reconciliation, reauth/reset policies, and session guards per DR plan.

### Exercise 8 — Old Format with Abnormal Cost

**Prompt:** The DB contains a PBKDF2 record declaring unusually huge iterations. Should we verify to see if the password matches before deciding cutoff?

**Solution:** Not if it exceeds approved **resource bounds**. Validate format/cost **before** KDF; route the record to error/recovery per policy. Never let metadata DoS the service.

### Exercise 9 — Legacy Pepper Key

**Prompt:** Most accounts migrated, yet some legacy credentials depend on pepper version `K0`. The team wants to delete `K0` immediately to "close the format." Considerations?

**Solution:** Deleting `K0` makes remaining dependent credentials **unverifiable**, and history/backups may still depend on it. Inventory by scheme/key version, plan cutoff/recovery, retention, and rotation rather than deleting or keeping keys indefinitely without review.

### Exercise 10 — Measuring Only Successful Logins

**Prompt:** Dashboard shows `legacy_successful_logins=0` for 30 days while `unsupported_format` errors rise. Safe to remove the parser?

**Solution:** Not yet. Rising errors could indicate parser bugs, returning dormant accounts, or deployment drift. Reconcile DB inventory, error categories, coverage, recovery, and running code versions; zero successes do not prove the reader is unneeded.

### Exercise 11 — Unknown Format

**Prompt:** A record has an unknown prefix. The adapter sequentially tries MD5, SHA-1, PBKDF2, and bcrypt to "help the user." Consequence?

**Solution:** Can trigger **fallback downgrades**, bypass format classification, and widen the trial surface. Dispatch strictly from allowlisted metadata/formats and verified schemes; unknown => internal error/recovery, never blind guessing.

### Exercise 12 — Cutoff Reached Before 100% Migration

**Prompt:** An organization must disable direct SHA-1 verifiers on date C due to risk, yet 0.3% of accounts haven't returned. Keep SHA-1 login open until 100%?

**Solution:** Not necessarily, especially for weak formats. After impact assessment and preparing secure recovery channels, enforce **`CUTOFF_ENFORCED`**: block SHA-1 logins and require remaining accounts to reset/recover. Report accurately "reader closed; *n* accounts require recovery," never claiming all rehashed.

### Exercise 13 — Stale DR Image

**Prompt:** Primary production closed bcrypt, yet a DR cluster runs a pre-migration image still allowing bcrypt logins. Has the system "closed the old format"?

**Solution:** Not completely. Control **every deployment zone able to receive traffic**, including DR/failover, batch workers, and rollout rollbacks; verify cutoff gates, image versions, and policies on every active zone.

### Exercise 14 — Classifying Verifiers in Telemetry

**Prompt:** To count remaining bcrypt/PBKDF2 records, an engineer suggests shipping full `password_hash` and `email` to analytics. Necessary?

**Solution:** **No.** Aggregate `format_id`, policy version, activity bucket, and counts inside a permissioned system; telemetry must never store plaintext, verifiers, salts/peppers, or unnecessary identifiers.

## 20. Implementation Checklist and Completion Criteria

- [ ] Cataloged **algorithm, format/version, cost, encoding, and pepper scheme** of all active verifiers.
- [ ] Agreed on **target format** and salt/cost policy, with CPU/RAM benchmarks and concurrent KDF caps.
- [ ] All **new write** paths emit only target format; alerts trigger on any legacy writer.
- [ ] Inventoried **current credentials** by format, not merely success logs or short-term traffic.
- [ ] Inventoried **password history**, backups/replicas/DR, and key versions still tied to legacy.
- [ ] During transition, legacy verifiers run only from **allowlisted, cost-bounded, server-side** adapters, never client flags.
- [ ] Separated internal `MATCH`, `MISMATCH`, `INVALID_VERIFIER`, and `RESET_REQUIRED` states.
- [ ] Rehash runs only after MATCH with verified plaintext; **fresh salt, new policy**, never hashing old hashes.
- [ ] Rehash uses **CAS/`credential_version`** preventing old-password resurrection after concurrent changes/resets.
- [ ] Never treats KDF match as login success prior to MFA/account policy/session commit.
- [ ] Dormant accounts have recovery plans with CSPRNG/TTL/single-use tokens and anti-enumeration.
- [ ] Post-cutoff, **legacy password logins are not verified**; remaining legacy accounts route to policy recovery.
- [ ] Password reuse policies are never bypassed when old history verifiers retire.
- [ ] Rollbacks/deploys/DR never auto-reactivate weak SHA-1/MD5/bcrypt or restore revoked credentials.
- [ ] Controlled feature flags, policy permissions, cutoff dates, and scoped/TTL exception workflows.
- [ ] Removed legacy code/dependencies once zero permitted use cases remain; isolated any separate history readers.
- [ ] Controlled backups/retention: encryption, access rights, expiration schedules, restore policies, and purge evidence where applicable.
- [ ] Metrics/audits record only format/policy/outcome aggregates; never log passwords, verifiers, peppers, OTPs, or reset/session tokens.
- [ ] Tested positive/negative current logins, post-cutoff legacy, unknown formats, invalid costs, dormant recovery, concurrency, and rollbacks.
- [ ] Maintained go/no-go runbooks, canaries, alerts, escalations, and final sign-off; verified closure evidence across all regions/images.
- [ ] Progress reports clearly separate **no legacy writes**, **no legacy verifications**, **no current legacy records**, and **no retained legacy data**.

**Completion criteria:** You can design how to **close old password verifier formats** without confusing "new users get new hashes" with "migration is done": lock old writers, run dual-reader/single-writer during transition, perform safe CAS rehash-on-login or trusted resets, handle inactive accounts, enforce cutoff gates, strip readers/dependencies with evidence, protect password history/backups/DR, and **prevent downgrades or account enumeration** throughout closure.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salt/cost, pepper, and verifier upgrades.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): protecting login, reauthentication, neutral errors, and anti-enumeration.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, TTL, single-use, anti-abuse, and safe recovery.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): defending against reused or leaked passwords.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication/password verifier requirements and handling exposed secrets.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash`, and migration costs.
- [Python hashlib](https://docs.python.org/3/library/hashlib.html): `pbkdf2_hmac` and `scrypt` (verifying with exact record parameters).
- [pyca/bcrypt](https://github.com/pyca/bcrypt): legacy bcrypt verification and version compatibility.
