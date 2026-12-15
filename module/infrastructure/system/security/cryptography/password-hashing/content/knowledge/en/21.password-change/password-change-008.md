# Checking Password History on Password Change

## 1. What Is Password History and What Problem Does It Solve?

**Password history checking** (*password history check*) compares a user's proposed new password against their **current password and a bounded set of previously used passwords**, preventing the reuse of authentication secrets that organizational policy prohibits repeating.

For example, if policy forbids reusing the **previous 5 passwords**, each password change must check the new password against the current password and up to 5 hashes stored in history. Those stored hashes **are not raw passwords** and must follow the exact same security principles as the active password hash.

The lesson **"Checking Password History"** belongs to the **Password Change** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords safely against offline guessing, distinguishing password hashing from general-purpose encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salt usage, tuning costs, upgrading hashes, and protecting login flows. Here, the focus is **checking for reuse without ever storing plaintext passwords**, while ensuring the change remains safe under concurrent requests or multiple generations of password KDFs.

After completing this lesson, you will be able to:

- Distinguish **current password**, **historical passwords**, and **reuse-prevention policy**.
- Explain why two hash strings with random salts cannot be compared directly.
- Use the proper verifier for Argon2id, bcrypt, scrypt, or PBKDF2 to check a candidate against old records.
- Design a history table with bounded record counts, strict access controls, and appropriate retention periods.
- Cap CPU/RAM cost across multiple historical verifications, avoid mutating passwords, and handle legacy hashes safely.
- Update the password and history inside a version-checked transaction to prevent race conditions.

## 2. Why Check Password History? And When Is It Unnecessary?

Some systems prohibit reusing recent passwords, particularly in managed account environments with explicit policies. If a password was ever shared, shoulder-surfed, or exposed in an incident, switching back to it can reintroduce the old risk.

However, **never assume every application must force periodic password rotation or retain unbounded history**. Modern authentication guidance, including NIST SP 800-63B, discourages forcing password changes purely on a schedule without evidence of compromise. Frequent forced changes encourage predictable patterns like `Example-2025!` followed by `Example-2026!`.

A sound policy distinguishes:

| Goal | Appropriate Measure | What to Avoid |
| --- | --- | --- |
| Block reusing the last few passwords | Store at most `N` old password hash records and check candidates before replacing. | Storing plaintext passwords or comparing two hash strings directly. |
| Block common or breached passwords | Check prohibited/compromised password lists using a privacy-preserving mechanism. | Assuming per-account history covers external data breaches. |
| Respond to evidence of account compromise | Require password change/reset and handle sessions, tokens, and MFA per risk assessment. | Merely increasing history depth and treating the incident as resolved. |
| Improve offline-guessing resistance | Use Argon2id, scrypt, bcrypt, or PBKDF2 with proper salts and costs. | Treating password history checks as a substitute for a password KDF. |
| Prevent credential stuffing | Unique passwords, MFA, rate limiting, and login monitoring. | Believing blocking repeats within one account prevents reuse on other websites. |

**There is no single right value of `N` for every product.** If policy blocks reusing the last `N=5` passwords, explicitly specify whether checks cover **current password + up to 5 prior passwords**, totaling up to **6 records**. This convention avoids confusion between "5 records including current" and "5 previous passwords."

## 3. Why Can't Two Hashes Be Compared Directly?

A proper password KDF uses a **unique random salt for every password hash generation**. Even if a user types the exact same password twice, the derived encodings differ:

```text
Password: "mat-khau-minh-hoa"

Record A:
  salt_A = first CSPRNG generation
  hash_A = Argon2id(password, salt_A, m, t, p)

Record B:
  salt_B = second CSPRNG generation
  hash_B = Argon2id(password, salt_B, m, t, p)

Normally: salt_A != salt_B, so hash_A != hash_B.
```

Consequently, both approaches below are **wrong**:

```python
# WRONG: directly comparing the current PHC string to an old string.
reused = (current_hash_record == historical_hash_record)

# WRONG: hash() generates a fresh salt then compares string against old hash.
reused = (hasher.hash(candidate_new_password) == historical_hash_record)
```

The right approach **passes the proposed new password to the verification API against each stored hash record**:

```python
# Correct idea: verify() uses salt/cost from historical_hash_record itself.
reused = hasher.verify(historical_hash_record, candidate_new_password)
```

The last snippet only depicts the matching case; many libraries like `argon2-cffi` **raise an exception** on mismatch, which the caller must handle. Never deploy a single line like that without handling wrong passwords, corrupted records, or resource exhaustion.

**Salts need not be secret**, yet a historical record holding salt, KDF cost, and hash still gives an adversary everything needed for offline guessing if leaked. Therefore password history is **security-sensitive data** that must be protected at least as strictly as the current record.

## 4. What Must a Password History Record Contain?

Each history entry must preserve **all information needed to verify** the password used at that time:

| Field | Role | Notes |
| --- | --- | --- |
| `user_id` or `account_id` | Links record to the account. | Use internal identifiers with subject-level access controls. |
| `password_version` / sequence number | Defines change order. | Must come from a consistent monotonic source, not just wall-clock time. |
| `hash_record` | Stores algorithm, cost, salt, and derived hash. | Usually full PHC string for Argon2id; MCF for bcrypt; dedicated schema for legacy. |
| `retired_at` | Timestamp when hash ceased to be current. | For auditing/retention rules—**not a salt**. |
| `schema_version` | When defining a multi-algorithm envelope. | Helps parsers recognize legacy layouts accurately. |
| `pepper_key_id` | If a pepper was used. | Store only key version ID when required; **never store pepper** with history. |

Example Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<derived_hash_b64>
```

Segments inside `<...>` are **placeholders**. Real records hold base64-encoded salt and hash per PHC format. A single account can hold historical hashes with different `m,t,p` parameters as work factors increased over time.

Never strip salts or "upgrade" parameters inside historical strings by text editing. Doing so breaks alignment with the original derivation. **Raising the cost of a password requires the original password itself to re-hash**; it cannot be reconstructed from an old digest.

### What Is Unnecessary or Dangerous to Store?

- **Never store** plaintext passwords, decryptable password ciphertexts for history, or lists of candidate passwords.
- **Never use** `SHA256(password)` or a fast, fixed-salt digest as a "fingerprint" for history matching. If the history table leaks, attackers can guess far faster than against Argon2id.
- **Never write** full historical hashes into access logs, crash reports, analytics, or audit events.
- **Never retain** unbounded history unless policy truly requires it; every extra record adds sensitive data and verification cost.
- If using **pepper**, keep secrets separate from the database and maintain a lifecycle for old keys; never assume peppers can rotate without affecting historical verification.

## 5. Correct Workflow on Password Change

A typical signed-in password-change flow includes:

1. **Verify the requester:** valid session, CSRF protection for cookies, and **reauthentication/step-up MFA** commensurate with risk. If current password is required, verify against the current hash.
2. **Validate the new password input:** string type, encoding, resource limits, length policy, and common/breached password checks. Never `trim`, lowercase, or Unicode-normalize inconsistently with hashing rules.
3. **Read a consistent snapshot** of the current record, version, and up to `N` most recent history records ordered by a reliable sequence number.
4. **Check for reuse:** verify `candidate_new_password` against the **current record and each history record** using each record's own algorithm, salt, and cost.
5. If it matches **any record**, reject the change with an appropriate response. Do not disclose which historical password matched.
6. If there is no match, **create a new hash** with the current password KDF and cost, using a **fresh random salt**.
7. **Update atomically:** move the old current hash into history, write the new hash as current, and prune history beyond `N` records; use version checks to prevent races.
8. **Post-commit:** dispatch password-change notifications and revoke/adjust sessions per security policy, keeping passwords and hashes out of logs/notices.

```mermaid
flowchart TD
    A["Valid session, CSRF, and reauthentication as needed"] --> B["Validate new password per policy"]
    B --> C["Read current hash, password_version, N historical records"]
    C --> D["Bound format/cost of each record"]
    D --> E["Verify new candidate against current + history"]
    E --> F{"Matches previously used password?"}
    F -- "Yes" --> G["Reject; do not modify DB"]
    F -- "No" --> H["Hash candidate with new KDF + fresh salt"]
    H --> I["Transaction: CAS version, move current to history, write new"]
    I --> J{"Commit succeeded?"}
    J -- "No, state changed" --> K["Re-read, re-check, or prompt retry"]
    J -- "Yes" --> L["Notify and apply session policy"]
```

Do not mix **signed-in password change** with **forgot-password reset**: the reset flow cannot demand the current password and instead relies on an authenticated recovery mechanism. However, if supported history exists, the new candidate during a reset can still be checked per policy; when a historical hash is corrupted, never silently skip it just because the flow is a reset.

## 6. Python Practice: Checking Argon2id History with the Verifier

The snippet below focuses on **reuse checking** and is not a complete password-change endpoint. It uses `argon2-cffi` and supports only a few illustrative Argon2id profiles. Systems holding bcrypt/scrypt/PBKDF2 history need a verifier router dispatched by algorithm—**never pass every format to `PasswordHasher.verify`**.

```python
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

HISTORY_LIMIT = 5  # Up to 5 old records, plus 1 current record.
CURRENT_COST = (65536, 3, 1)  # m KiB, t, p: illustrative
ALLOWED_COSTS = {
    (32768, 2, 1),  # Hypothetical approved legacy profile
    CURRENT_COST,
}

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT_COST[0],
    time_cost=CURRENT_COST[1],
    parallelism=CURRENT_COST[2],
    salt_len=16,
    hash_len=32,
)

# Narrow parser for example: accepts only Argon2id v=19, 16-B salt,
# 32-B hash, parameters in m,t,p order.
ARGON2ID_RECORD = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)


class UnsupportedHistoryRecord(ValueError):
    pass


def validate_history_record(record: str) -> None:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedHistoryRecord("invalid_history_format")
    match = ARGON2ID_RECORD.fullmatch(record)
    if match is None:
        raise UnsupportedHistoryRecord("unsupported_history_format")
    cost = tuple(int(v) for v in match.group(1, 2, 3))
    if cost not in ALLOWED_COSTS:
        raise UnsupportedHistoryRecord("disallowed_history_cost")


def matches_stored_password(candidate: str, record: str) -> bool:
    validate_history_record(record)  # Bound work factor before KDF.
    try:
        return hasher.verify(record, candidate)  # Old salt/cost from record.
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError) as exc:
        # Never skip corrupted records as if the password did not match.
        raise UnsupportedHistoryRecord("history_verify_failed") from exc


def was_used_recently(
    candidate: str, current_hash: str, previous_hashes: list[str]
) -> bool:
    if type(candidate) is not str or type(previous_hashes) is not list:
        raise ValueError("invalid_input")
    if len(previous_hashes) > HISTORY_LIMIT:
        raise ValueError("history_limit_exceeded")

    # Do not return early on match; reduces KDF-count variance by
    # match position, without claiming full constant-time behavior.
    reused = False
    for record in [current_hash, *previous_hashes]:
        reused = matches_stored_password(candidate, record) or reused
    return reused


current = hasher.hash("old-demo-password-02")
previous = [
    hasher.hash("old-demo-password-01"),
    hasher.hash("old-demo-password-00"),
]

assert was_used_recently("old-demo-password-01", current, previous)
assert was_used_recently("old-demo-password-02", current, previous)
assert not was_used_recently("entirely-new-demo-password", current, previous)
```

### Limitations of This Example

- **Does not perform the password change.** The code only returns whether the candidate matches any record. It omits current-password verification, MFA, breached-password policy, DB transactions, rate limiting, and session revocation.
- The regex intentionally accepts a narrow subset of PHC strings. Valid Argon2id strings with different salt/tag lengths or formats from other libraries may be rejected. Production systems should use library-supported parsers paired with an allowlist of actually deployed profiles.
- `matches_stored_password` **returns `False` only on genuine mismatch errors**. Corrupted records or unexpected verification failures must surface to internal error handling rather than being ignored to permit reuse.
- The code intentionally checks every record instead of returning early, yet varying record counts and KDF costs still cause timing differences. **Never claim the entire flow is constant-time.**
- With many records and parallel requests, one check calls Argon2id multiple times. Bound KDF iterations, timeouts, memory, and concurrency.
- If policy retains `N` prior records, the DB layer must fetch **exactly the `N` most recent records in reliable order**. This snippet does not query the DB or validate snapshot consistency.

### Why Not Use a "Fast" Auxiliary Hash for Comparison?

Storing `SHA256(candidate)` to find duplicates looks convenient, yet if that table is stolen, attackers can test candidates rapidly, bypassing Argon2id/scrypt defenses. A keyed fingerprint/HMAC design can exist in specialized architectures, provided separate key storage, rotation, access controls, and multi-store exposure risks are thoroughly evaluated. It is **not a default substitute for password KDFs**.

## 7. Multi-Algorithm History: Argon2id, bcrypt, scrypt, and PBKDF2

A long-lived system may hold:

```text
Current password: Argon2id PHC, current m/t/p
Old password #1:  Argon2id PHC, lower m/t/p
Old password #2:  bcrypt MCF, legacy cost
Old password #3:  PBKDF2-HMAC-SHA-256, old iterations and salt
Old password #4:  scrypt, old N/r/p and salt
```

Checking a candidate against these records requires a **per-record verifier dispatcher**:

| History Record | Data to Read | How to Verify |
| --- | --- | --- |
| **Argon2id** | Version, `m,t,p`, salt, and tag. | Use Argon2id verifier with the PHC record itself. |
| **bcrypt** | Variant/prefix, cost, salt, and hash. | Use bcrypt verifier supporting legacy variants; mind implementation input-length limits. |
| **scrypt** | `N,r,p`, salt, `dklen`, and digest. | Derive with exact old config and compare bytes via timing-safe API. |
| **PBKDF2-HMAC** | PRF (`SHA-256`/`SHA-512`…), iterations, salt, `dklen`, and digest. | Derive with exact old PRF/cost and compare bytes safely. |

**Never** feed an old PBKDF2 or bcrypt digest into Argon2id and treat it as an upgraded hash of the original password. **Never** convert an old hash string to a new algorithm by editing prefixes or cost. Creating a new hash of the original password requires the original password itself; for **history lacking plaintext**, usually only retaining the old hash until retention expiry is possible.

### bcrypt Issues and Password Representation

Some bcrypt implementations cap input at **72 bytes**. If the system ever truncated inputs, two distinct long strings sharing a 72-byte prefix become indistinguishable to the old verifier. In history checks, this can cause **false rejections of new candidates**. Understand exactly how legacy library versions handled encoding, byte caps, and special characters; never alter rules ad hoc to "fix" historical hashes.

If a legacy algorithm can no longer be verified reliably or an **old pepper was lost**, never silently skip the record and conclude the candidate is unused. The application layer needs policy for indeterminate outcomes: reject the change, use recovery/security review, or handle legacy records per an approved decision. `False` must strictly mean **verified mismatch** against a valid record.

## 8. Storage Design and Atomic Updates

An **illustrative** relational schema in PostgreSQL syntax:

```sql
CREATE TABLE account_credentials (
    user_id               UUID PRIMARY KEY,
    password_hash_record  TEXT NOT NULL,
    password_version      BIGINT NOT NULL DEFAULT 1,
    password_changed_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE account_password_history (
    user_id          UUID NOT NULL REFERENCES account_credentials(user_id),
    password_version BIGINT NOT NULL,
    hash_record      TEXT NOT NULL,
    retired_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, password_version)
);
```

Assume policy retains at most **5 retired hashes** per account. Query the current record and the 5 prior records ordered by `password_version DESC`; **never rely on physical row order**.

### Why Prevent Race Conditions?

Two nearly simultaneous password-change requests can read the same snapshot:

```text
T0: current = A; history = [B, C]; version = 7
Request X wants to change to D; verifies D != A/B/C
Request Y wants to change to E; verifies E != A/B/C
X writes current = D, moves A into history
Y writes current = E, moves A into history
```

Without concurrency control, Y can overwrite D and omit D from history; records or sessions may no longer reflect actual change order. Worse, if both requests change to the **same new password**, both can pass history checks against the stale snapshot.

### Conditional Updates Inside a Transaction

A safe pattern:

1. Read `current_hash`, `password_version`, and the **history snapshot** at a consistent logical account state.
2. Execute expensive KDF checks **outside long DB transactions**.
3. Generate `new_hash` with a fresh salt once the candidate passes uniqueness checks.
4. Begin a transaction; use **compare-and-swap (CAS)** predicated on `password_version` and the old record.
5. Only if CAS succeeds, insert the **old current hash** into history, delete entries exceeding `N`, and commit atomically.
6. If CAS fails, **do not overwrite**; re-read the new snapshot, re-verify the candidate against the updated history, and require reauthentication if policy dictates.

```sql
-- PostgreSQL transaction PSEUDOCODE; :... parameters are bound by application.
BEGIN;

UPDATE account_credentials
SET password_hash_record = :new_hash,
    password_version = password_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_version = :expected_version
  AND password_hash_record = :old_hash;

-- Application MUST verify UPDATE row count:
-- if 0: ROLLBACK; do not execute statements below.

INSERT INTO account_password_history
    (user_id, password_version, hash_record)
VALUES
    (:user_id, :expected_version, :old_hash);

DELETE FROM account_password_history
WHERE user_id = :user_id
  AND password_version NOT IN (
    SELECT password_version
    FROM account_password_history
    WHERE user_id = :user_id
    ORDER BY password_version DESC
    LIMIT :max_previous_passwords
  );

COMMIT;
```

This is an **illustrative conditional-update pattern**, not a standalone runnable script. Use parameterized queries, check row counts, and keep UPDATE/INSERT/DELETE in one transaction; if INSERT or DELETE fails, **rollback**. If other flows can alter history, coordinate all edits through the **same version/locking protocol**. If the history snapshot was inconsistent, re-read before accepting the candidate.

Avoid holding DB locks across six Argon2id verifications whenever possible: long locks create contention. Moving KDF work outside the transaction means **CAS and history controls must be strict enough** never to commit decisions based on a stale snapshot.

### Post-Commit: Sessions, Tokens, and Notifications

- Consider revoking other sessions, refresh tokens, and suspicious sessions per policy and risk assessment; optionally let users confirm the current session after reauthentication.
- Send password-change notifications over a verified channel with **timestamp and anomaly-reporting guidance**, never including passwords or password hashes in emails.
- Record audit events with safe metadata only—event code, request ID, protected account ID, and outcome—never logging `new_password`, `old_password`, full history, or cookies.
- If post-transaction side effects like sending email fail, never write the password twice or blindly repeat the change; use outbox/idempotency and status monitoring.

## 9. Resource Limits and Denial-of-Service Risks

History checking is not cheap string matching: every valid entry requires a password KDF verification. If blocking the **previous 5 passwords**, checking a candidate against history may take **6 verifications** (1 current + 5 historical).

Suppose each entry uses Argon2id with 64 MiB main working memory:

- Checked **sequentially**, the primary KDF buffer for one request can be reused across verifies, yet total latency approaches the sum of 6 runs.
- Run **in parallel**, simultaneous memory demand across all 6 verifies climbs sharply; `6 × 64 MiB` alone equals **384 MiB**, excluding process/library overhead.
- With **10 concurrent password-change requests** each running sequential verifies, primary working memory across 10 active KDFs sits around **640 MiB**, excluding other services, differently configured history records, or overhead.

These numbers are for capacity planning only, **not benchmarks**. Actual usage depends on libraries, `p`, allocator behavior, load, and legacy algorithms.

Required controls:

- Bound the number of history records read and KDF runs allowed per password change.
- Validate **algorithm/version/cost** of every record before calling the verifier; reject arbitrary `m`, `N`, iterations, or bcrypt costs.
- Cap request body and password length per compatibility policy, preventing huge payloads from prolonging processing.
- Rate-limit change/reset flows and **cap concurrent KDFs** per account and system-wide.
- Measure p50/p95/p99, CPU, peak RAM, and rejected requests under load tests; never mistake single-verify laptop latency for server throughput.
- Track expensive or unverifiable legacy records to plan policy-compliant support and retirement.

**Never** expand history depth to hundreds of entries just to feel "stronger." Large histories inflate CPU/RAM, slow password changes, and enlarge the exposed hash set during a breach.

## 10. Privacy, Retention, and Record Lifecycle

Old password hashes remain targets for offline guessing. Users may have reused those passwords elsewhere, so leaked historical hashes still hold value for adversaries.

Retention policies must define:

1. **Purpose:** solely to prevent reuse among the last `N` passwords, never password recovery.
2. **Quantity and time bounds:** do not keep old hashes forever without valid justification and data-processing basis.
3. **Access control:** restrict history reads strictly to the check flow; never expose old hashes to APIs, support staff, or users.
4. **Backups and replicas:** remember historical records persist in backups, snapshots, and replicas even after deletion from primary tables.
5. **Account deletion:** history must follow organizational deletion/retention workflows rather than lingering as an orphaned table.
6. **Observability:** aggregate metrics may record entry counts or cost groups, never passwords, full hashes, salts, or peppers.

If a hash/history store leaks, assess breach scope and execute incident response. **Adding salts or raising work factors on the current password post-incident does not erase previously stolen historical hashes**.

## 11. UX: How to Return Reuse Errors?

In a properly authenticated password-change flow, display feedback such as:

> This new password was used recently. Please choose a different password that has not been used within the required history window.

Never disclose **which** password matched, record index, old password length, salt, algorithm name, or hash details. Keep entered candidates out of error messages, logs, and analytics.

If users forget prior passwords, do not prompt them to cycle through variations using system hints. Encourage **long, unique passwords** managed by password managers, supporting paste and autofill.

**Never enforce arbitrary periodic rotation** merely to "flush" history. When compromise is suspected, use safe change/recovery flows, session checks, and MFA instead of treating change frequency as a security metric.

## 12. Common Mistakes Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing `new_hash == old_hash` for reuse. | Random salts make strings differ even for identical passwords. | Verify the **new candidate** against each old record with its KDF. |
| Storing old passwords in plaintext or two-way encryption. | Anyone with DB/key access recovers historical passwords. | Store only password KDF records with proper salts and costs. |
| Storing `SHA256(password)` for fast checks. | Creates offline guessing weakness if auxiliary table leaks. | Avoid fast digests; verify with KDF or carefully vetted designs. |
| Skipping check against the current password. | User can "change" to the exact active password. | Check current record **alongside** history records. |
| Omitting salt or cost from old records. | Cannot verify history after algorithm upgrades. | Retain full KDF/PHC/MCF metadata or legacy schema. |
| Using Argon2id verifier on bcrypt/PBKDF2 hashes. | Format errors, false rejections, or skipped history. | Dispatch verifier by scheme/version and allowlist. |
| Ignoring unverifiable records and permitting change. | Allows reuse of historical passwords that went unchecked. | Fail closed, log internal error, use recovery/legacy workflow. |
| Growing history to hundreds of entries unbenchmarked. | Slow responses, CPU/RAM exhaustion, larger sensitive dataset. | Keep `N` justified, cap concurrent KDFs, and benchmark. |
| Running KDFs inside long DB transactions. | Holds locks long and causes contention. | Compute outside transaction, then CAS in short transaction. |
| Checking history before DB write with no version control. | Concurrent requests overwrite and skip history entries. | Version/CAS + transaction; retry against fresh snapshot. |
| Revoking sessions before change transaction commits. | Failed transaction still drops user sessions. | Trigger post-commit via reliable events/outbox. |
| Logging `password` or `history` for debugging. | Leaks secrets or hashes for offline cracking. | Log safe metadata only; restrict log/backup access. |

## 13. Practice Scenarios

**Scenario A — Same password, two different Argon2id hashes.** A user tries to switch back to last month's password. The app hashes it with a fresh salt, compares strings against history, and concludes it wasn't reused.

*Analysis:* A common bug. Call `verify(historical_hash, candidate)` so the library reads the old salt/cost. On match, reject per policy regardless of differing PHC strings.

**Scenario B — History mixes bcrypt and Argon2id.** A system migrated to Argon2id, yet 2 of the previous 5 records are bcrypt with different prefixes.

*Analysis:* Each record needs a trusted scheme/version and matching verifier. Never swap prefixes or feed bcrypt records to Argon2id. Account for legacy bcrypt byte limits and encoding; if safe verification is impossible, follow an approved legacy path.

**Scenario C — Two browser tabs change password concurrently.** Tab A and B both read current `P1`, history `[P0]`; A changes to `P2`, and B also changes to `P2` before seeing A's commit.

*Analysis:* Without CAS, both can succeed and corrupt history. With CAS on `password_version`, only one commits; the loser must re-read current/history and re-check the candidate, discovering `P2` is already active.

**Scenario D — Checking cost spikes.** Each Argon2id record takes roughly 64 MiB, and the service runs all 6 verifies in parallel per password-change request.

*Analysis:* One request can demand roughly 384 MiB of primary working buffers, before overhead. Bound history depth, avoid blind parallelization, cap concurrent KDFs, and load-test.

**Scenario E — Old password leaked, user increments only the year suffix.** User swaps `Example-2025!` for `Example-2026!`; history check reports no reuse.

*Analysis:* History detects only **exact verifier matches**, not every guessable variation of old passwords. Pair with breached/common-password checks, password manager guidance, and MFA; never store old plaintexts to compute similarity.

**Scenario F — PBKDF2 history record missing salt.** A partial migration corrupted data; code skips unparseable records and marks the candidate safe.

*Analysis:* There is no basis to claim the candidate didn't match that record. Fail closed, alert internally, and apply recovery/investigation policy; never synthesize salts or guess parameters.

### Essential Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Candidate matches current password | Rejected, no DB write. |
| Candidate matches one of `N` previous passwords | Rejected without disclosing record position. |
| Completely new candidate | Hash generated with fresh salt, transaction succeeds. |
| Same password hashed twice with different salts | Reuse still detected via `verify`. |
| Old and new use different Argon2id costs | Verified accurately under allowed legacy cost. |
| Legacy bcrypt/scrypt/PBKDF2 record | Uses matching verifier/params and specific bounds. |
| Record missing salt, malformed digest, or excessive cost | Fail closed, internal error; password unchanged. |
| History has 0, 1, N, or >N records | Retains exact permitted count; bounded queries. |
| Two concurrent identical/different password-change requests | CAS prevents overwrite; history consistent post-commit. |
| DB fails after UPDATE but before INSERT/DELETE | Full rollback, no partial state. |
| Password contains spaces/Unicode | Never `trim` or normalize differently from hashing time. |
| KDF timeout / rate limit / worker cancellation | Never treated as "not reused"; no new hash without complete checks. |
| Post-change notifications and session management | No password/hash leaked; post-commit actions follow policy. |

## 14. Implementation Checklist

- [ ] Clearly define the `N` historical passwords scope and **always check the current password too**.
- [ ] Avoid arbitrary scheduled password rotation merely to populate history; distinguish from compromise response.
- [ ] Store only complete password hash records; **never store plaintext, ciphertext, or fast auxiliary digests**.
- [ ] Use CSPRNG for a fresh salt on every hash creation; never directly compare two differently salted hash strings.
- [ ] Verify candidates against current and historical records using each record's stored algorithm/version/cost.
- [ ] Maintain an allowlist of supported legacy algorithms and costs; never silently skip invalid/unsupported records.
- [ ] Validate length, format, salt, digest, and KDF cost bounds before execution.
- [ ] Bound `N`, concurrent KDFs, rate limits, and timeouts; measure CPU/RAM/latency under real load.
- [ ] Verify change authority, CSRF, and reauthentication/MFA when required by policy.
- [ ] Validate the new password against current policy, including blocking common or breached passwords.
- [ ] **Atomically** move current into history, write the new hash, and prune history within a transaction.
- [ ] Use version/CAS to prevent races; on CAS loss, re-read and re-verify history.
- [ ] Never log passwords, password confirmations, full hash records, salts, peppers, or recovery tokens.
- [ ] Govern history read access, retention, backups, account deletion, and breach response.
- [ ] Post-commit, handle sessions/tokens and send safe notifications, using an outbox if appropriate.
- [ ] Test current-match, history-match, legacy migration, corrupted records, Unicode, and concurrent changes.

## 15. Takeaways

**Password history checking is not comparing hash strings.** Because Argon2id, bcrypt, scrypt, and PBKDF2 use distinct salts and parameters, the right approach is **verifying the proposed new password against each password hash record** for the current and historical passwords, using each record's exact algorithm and configuration.

Systems must retain **bounded** history, validate format and work factors before running KDFs, handle legacy errors **fail closed**, and apply **atomic version/CAS updates** so concurrent password changes never skip history entries. Combined with reauthentication, MFA, breached-password policies, session management, and secret-free logging, this protects the entire password-change lifecycle.

### References

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password policies, avoiding unjustified periodic changes, and authenticator secret validation.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — password-change workflows, reauthentication, anti-abuse, and session management.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — password recovery and secure token management.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, and hash upgrades.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 versions, inputs, and parameters.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify` and Argon2id format handling.
