# Recovery record migration

## 1. Recovery records are part of the authorization mechanism

Account recovery record migration is the process of moving stored data to a new structure or interpretation while preserving the exact conditions governing recovery flow usage. A record may hold account identifiers, recovery purpose, verification traces, token digests, expiration, attempt counts, revocation timestamps, and completion state.

In a `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` system, this data serves scenarios involving lost passwords, MFA, passkeys, or authentication devices. Migration mistakes can turn a used link into a reusable one, bypass additional verification steps, or allow a password reset token to be used for MFA replacement.

Therefore, success is not merely every row being readable under the new schema. The critical requirement is that **recovery authority never increases as a result of data transformation**.

For example, the legacy system stores **used = true**, whereas the new system stores **state = CONSUMED**. If the state column defaults to READY, a token that previously completed recovery could appear unused. Type-valid data can still be authorization-invalid.

OWASP requires password reset tokens to be stored securely, be single-use, and expire after an appropriate interval. Migrations must preserve those properties. Parts applying to MFA or passkeys in this lesson are illustrative design; those flows require their own risk-based verification policies. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 2. Identify exactly what data is being migrated

Distinguish table-structure changes, data-semantics changes, and recovery-acceptance policy changes.

| Change type | Example | Question that must be answered |
| --- | --- | --- |
| Storage structure | Splitting JSON columns into typed columns | How are missing or invalid values handled? |
| State model | Converting used/revoked to state | Which states are terminal and must never reopen? |
| Identity binding | Adding tenant_id or purpose | Is there a reliable source for historical values? |
| Token verification method | Adding token_format and key_id | Can the verifier read tokens already in circulation? |
| Recovery policy | Increasing evidence requirements for MFA change | Do old records genuinely satisfy the new conditions? |
| Data operations | Moving tables, shards, or databases | Which source decides token usability at each moment? |

Changing storage location does not mean recovering user secrets. Never recreate passkey private keys, MFA seeds, or passwords from recovery records. If policy allows enrolling a new factor after recovery, that is a separate business action with corresponding verification and session controls.

In this lesson, one recovery record represents **a specific request and purpose**. If a real system separates requests, challenges, evidence, and grants across multiple tables, preserve the relationships among them. One verified challenge does not automatically mean the entire request is eligible for completion.

## 3. Security invariants that must be preserved

A migration plan should state invariants explicitly before choosing backfill tooling.

| Invariant | How to apply during migration |
| --- | --- |
| Right account and tenant | Preserve identity bindings; never use a default tenant for rows missing data |
| Right purpose | PASSWORD_RESET never becomes MFA_REPLACEMENT or PASSKEY_REPLACEMENT |
| Single-use | Consumed states and usage traces continue blocking all subsequent uses |
| Effective revocation | Revoked records never revert to pending or ready |
| No implicit extension | Preserve or shorten existing expiration |
| No verification upgrade | Old evidence is never promoted to stronger evidence |
| No clearing anti-abuse state | Attempt counts, lockouts, and cooldowns are not reset by schema changes |
| Respect account changes | Check current security version when using a token |
| No business side effects | Backfill never changes passwords, attaches MFA, creates sessions, or resends tokens |
| No secret leakage | Logs, staging tables, and error records contain no raw tokens or full identity evidence |

Two especially dangerous transformations are **dropping rejection data** and **fabricating acceptance data**. An example of the first is dropping `revoked_at`; an example of the second is filling `verified_at` with migration run time for rows that were never verified.

For records lacking sufficient evidence, quarantine the record, revoke usage authority, and require the user to start a new flow. New records must go through normal issuance and anti-abuse controls; migrations never synthesize replacement authority.

## 4. Separate different types of versions

A single version field is usually insufficient to express every kind of change.

| Illustrative field | Meaning |
| --- | --- |
| schema_version | Data structure or serialization format |
| migration_version | Transformation version applied to the row |
| token_format | Rules for interpreting and verifying tokens |
| key_id | Key used to verify digests or decrypt data |
| policy_version | Policy applied when issuing or evaluating the request |
| security_epoch | Account security version to which the request is bound |
| row_version | Update version for detecting concurrent overwrites |

For example, incrementing `migration_version` from 1 to 2 must not increment `security_epoch` or treat an old `policy_version` as satisfying a new policy. Incrementing `row_version` because a record was rewritten also does not prove the user just verified identity.

`security_epoch` is useful when password changes, authentication-factor updates, or risk events must invalidate prior recovery requests. If a token carries an old epoch, the handler must reject it even if the row's state is still READY.

A missing historical epoch must not be populated with the current epoch just to make comparisons succeed. Doing so can legitimize an already invalidated request. Either obtain reliable historical evidence or block that request.

## 5. Semantic state mapping

Suppose the target model has the following states:

- **PENDING**: missing required verification steps or conditions.
- **READY**: satisfied the defined workflow's conditions, though token, expiration, and account state must still be checked at completion.
- **CONSUMED**: authority has been used.
- **REVOKED**: authority has been revoked.
- **EXPIRED**: expired.
- **QUARANTINED**: data is not trustworthy enough to continue being used.

These names are an illustrative model, not an enum-naming requirement.

| Historical data | Safe outcome |
| --- | --- |
| Has usage trace | CONSUMED; preserve original timestamp and trace |
| Has revocation trace | REVOKED; preserve reason and timestamp if present |
| Has both usage and revocation traces | Preserve both facts, pick terminal state per published rule; disallow use |
| Expiration passed | EXPIRED, even if cleanup has not run |
| Missing reliable account, tenant, or purpose | QUARANTINED |
| VERIFIED in legacy system meant email-verified only | PENDING if target flow requires additional evidence |
| Unrecognized legacy state | QUARANTINED and record internal reason code |
| READY with compatible semantics and complete data | May remain READY; final decision still checks current conditions |

Do not default an unknown enum value to READY. When replacing evidence types or workflows, map each evidence type and its scope individually rather than merely renaming enums to resemble the new model.

`EXPIRED` status in the database may update lazily. Therefore, every token-acceptance path must check `expires_at` itself. A row not yet labeled `EXPIRED` does not mean the token is unexpired.

## 6. Preserving time and abuse limits

### Expiration is an absolute point in time

Suppose a token was issued at 10:00 and expires at 10:15. A migration running at 10:10 must keep 10:15 or shorten it per policy decision. Setting `expires_at` to migration time plus 15 minutes would extend the token until 10:25.

When applying a shorter new cap, you can design:

~~~text
effective_expires_at =
    min(original_expires_at, issued_at + new_max_lifetime)
~~~

This formula applies only when both the original expiration and issuance time are reliably known. Never substitute missing values with the current time. Timestamps must be converted using defined time-zone conventions; a timestamp without a time zone must have an unambiguous historical interpretation.

`consumed_at`, `revoked_at`, and `verified_at` are business traces. `migrated_at` is a technical trace. Never overwrite the first group with the second.

### Attempt counts and cooldowns must not restart

If a request has already used 4 of 5 attempts, moving tables must not reset `attempt_count` to 0. If the target policy lowers the limit to 3, that request must be blocked under the applicable policy rather than granted additional tries.

Similarly, `not_before` or `cooldown_until` must remain unchanged or become more restrictive per approved decision. Never drop cooldowns simply because the new schema lacks the column yet.

If counters were previously stored in another store, have a plan to retain or transfer decision authority between stores. Never assume copying `recovery_record` automatically migrated anti-abuse data.

## 7. Rolling out via expand — migrate — contract

An illustrative rollout uses the same data row as the decision source during the transition phase.

~~~mermaid
flowchart TD
    A[Add compatible target structure] --> B[Deploy transitional application]
    B --> C[Eliminate all incompatible writers]
    C --> D[Backfill in small batches]
    D --> E[Switch readers to target model]
    E --> F[Reconcile states and relationships]
    F --> G[Deprecate legacy data support]
    G --> H[Remove redundant structures as planned]
~~~

### Expand: add structure without changing data semantics

Add target columns or tables first; the current application must continue operating within the designed compatibility scope. Never rename or drop columns still used by a running version.

The target state column can initially be nullable and paired with `migration_version`. Readers must distinguish unmigrated rows from failed rows. Never use `COALESCE(state_v2, 'READY')`.

On PostgreSQL 17, `CHECK` or foreign key constraints can be added with `NOT VALID` and later verified with `VALIDATE CONSTRAINT`. `NOT VALID` still applies to subsequent inserts/updates; it does not temporarily disable checks for all operations. Still budget for DDL locks and execution time. [Source: PostgreSQL 17 ALTER TABLE](https://www.postgresql.org/docs/17/sql-altertable.html).

### Transitional application: unify all write paths

The transitional version must read both legacy and target data while preserving fields legacy readers still depend on. If two representations must be maintained in the same database, update both within the same transaction.

Account for APIs, queue consumers, admin tools, cleanup jobs, and background handlers. A still-running old consumer can overwrite state with stale values after backfill completes.

In this lesson's design, start backfill only after all incompatible writers have stopped. Alternative mechanisms like triggers or change data capture can be used, but they must be thoroughly designed; periodic data copying alone does not resolve concurrent writes.

### Migrate: convert resumable batches

Each batch should use a short transaction, a bounded row count, and predicates selecting only unmigrated rows. Write the completion marker in the same transaction as the target data. If the transaction rolls back, that batch remains eligible for re-selection.

A process resume cursor avoids excessive table re-scans, yet it is not proof that every row before the cursor finished. Rows previously locked or failing must be re-scanned by `migration_version`.

### Contract: stop accepting the legacy model

Remove legacy columns, parsers, or keys only after no application needs them and no valid tokens depend on them, unless proactively revoked.

A legacy-format support window must have a clear deadline and rejection rule. If historical data has unknown expiration, never treat "waiting a little longer" as proof that all old authority has expired.

## 8. Locked backfill example preserving authorization data

The example below targets PostgreSQL 17 on an existing table. It is illustrative SQL to understand the design, not a complete script for every system.

Assume `recovery_record` already contains:

- `id`, `tenant_id`, `account_id`, `purpose`.
- `legacy_status`, `issued_at`, `expires_at`, `consumed_at`, `revoked_at`.
- `token_digest`, `token_format`, `key_id`, `security_epoch`.
- `attempt_count`, `attempt_limit`.

Timestamps use `timestamp with time zone`. `legacy_status = READY` is defined specifically as having completed verification steps for the **legacy password reset flow**. Transitional writers have already been deployed before running backfill.

### Add migration columns

~~~sql
ALTER TABLE recovery_record
    ADD COLUMN state_v2 text,
    ADD COLUMN migration_version smallint NOT NULL DEFAULT 1,
    ADD COLUMN row_version bigint NOT NULL DEFAULT 0;
~~~

The transitional application must write `migration_version = 2` alongside a valid `state_v2` for new rows. Default 1 serves only to classify unmigrated data; it is not the new application's issuance default.

### Migrate one batch in a transaction

~~~sql
BEGIN;

WITH batch AS (
    SELECT id
    FROM recovery_record
    WHERE migration_version = 1
    ORDER BY id
    LIMIT 200
    FOR UPDATE SKIP LOCKED
)
UPDATE recovery_record AS r
SET state_v2 = CASE
        WHEN r.consumed_at IS NOT NULL
             OR r.legacy_status = 'CONSUMED'
            THEN 'CONSUMED'
        WHEN r.revoked_at IS NOT NULL
             OR r.legacy_status = 'REVOKED'
            THEN 'REVOKED'
        WHEN r.issued_at IS NULL
             OR r.expires_at IS NULL
             OR r.expires_at <= r.issued_at
            THEN 'QUARANTINED'
        WHEN r.expires_at <= statement_timestamp()
            THEN 'EXPIRED'
        WHEN r.legacy_status = 'PENDING'
            THEN 'PENDING'
        WHEN r.legacy_status = 'READY'
             AND r.tenant_id IS NOT NULL
             AND r.account_id IS NOT NULL
             AND r.purpose = 'PASSWORD_RESET'
             AND r.token_digest IS NOT NULL
             AND octet_length(r.token_digest) = 32
             AND r.token_format = 'HMAC_SHA256_V1'
             AND r.key_id IS NOT NULL
             AND r.security_epoch IS NOT NULL
             AND r.attempt_count >= 0
             AND r.attempt_limit > 0
             AND r.attempt_count < r.attempt_limit
            THEN 'READY'
        ELSE 'QUARANTINED'
    END,
    migration_version = 2,
    row_version = r.row_version + 1
FROM batch
WHERE r.id = batch.id
  AND r.migration_version = 1
RETURNING r.id, r.state_v2, r.migration_version;

COMMIT;
~~~

This batch converts only the state representation and technical markers. It does not alter `expires_at`, `tenant_id`, `account_id`, `purpose`, digest, epoch, attempt counts, or terminal traces.

The `READY` branch intentionally applies only to the stated password-reset contract. For MFA or passkey replacement recovery, a separate mapping with full conditions is required; never expand the purpose list and assume that counts as sufficient verification.

Checking digest length and format name validates structure only; it does not verify the token, key availability, or account state. `READY` must still pass through current business handlers before use.

Per PostgreSQL documentation, `SKIP LOCKED` skips rows that cannot be locked immediately and does not provide a consistent view for general queries. Here it serves strictly for batch partitioning. A batch returning 0 rows does not prove the entire migration is done because locked rows may remain. [Source: PostgreSQL 17 SELECT — Locking Clause](https://www.postgresql.org/docs/17/sql-select.html).

If a token-consumption transaction holds a row lock, the migration batch skips that row. If migration holds the lock first, the token handler waits and then re-evaluates current data. This works only when all writers follow the update contract; it cannot fix a legacy writer overwriting data afterward.

### State and marker constraint

Once the application is compatible, an illustrative constraint can be added:

~~~sql
ALTER TABLE recovery_record
ADD CONSTRAINT recovery_record_state_v2_check
CHECK (
    migration_version IN (1, 2)
    AND (
        (migration_version = 1 AND state_v2 IS NULL)
        OR
        (
            migration_version = 2
            AND state_v2 IS NOT NULL
            AND state_v2 IN (
                'PENDING', 'READY', 'CONSUMED',
                'REVOKED', 'EXPIRED', 'QUARANTINED'
            )
        )
    )
) NOT VALID;

ALTER TABLE recovery_record
VALIDATE CONSTRAINT recovery_record_state_v2_check;
~~~

The `state_v2 IS NOT NULL` condition is written explicitly. Do not rely solely on `IN` to exclude `NULL` inside `CHECK`. This constraint protects only state shape; add appropriate constraints and business checks for identifiers, evidence, and state transitions.

If the source contains conflicting data, quarantine must retain reason codes and necessary historical evidence per retention policy. Never write raw tokens into error tables for debugging convenience.

## 9. Single-use enforcement while migration is running

Safe backfill does not replace the atomicity of recovery completion. Handlers still need a transaction to decide authority and update the account.

An illustrative sequence:

1. Resolve the account from trusted bindings; lock the account row in a consistent order.
2. Lock the recovery record and read the latest data.
3. Select the proper interpreter based on `migration_version` and `token_format`.
4. Check tenant, account, purpose, token, expiration, evidence, attempt limits, cooldowns, and current `security_epoch`.
5. If eligible, apply the permitted credential change and mark authority as used in the same transaction.
6. Apply epoch-increment policy, invalidate old authority, or record session revocation requests; for external services, use an appropriate durable handoff mechanism.
7. Commit before emitting external side effects like notifications.

Every operation modifying `security_epoch` must follow compatible synchronization rules. Reading the epoch and dropping the lock before using the token still leaves a window for concurrent modification.

If updating conditionally with `row_version`, a 0-row result means re-reading and re-evaluating or rejecting per contract. Never proceed to change credentials based on stale previously read data.

For sessions in external services, committing an outbox event does not mean every session is already revoked. Specify how access is blocked during the interim, such as checking epoch on session use. Migration must never mark that side effect as already completed.

Backfill must never invoke the "complete recovery" handler. Calling that handler for code reuse could accidentally change passwords, issue sessions, send emails, or increment epochs across bulk accounts.

## 10. When source and target are two tables or two systems

Two independent copies must never both hold authority to accept token usage. If a reader accepts whenever **either legacy or target** is still READY, a lagging replica can resurrect used authority.

Decide authority per phase:

| Phase | Authoritative source | Requirement |
| --- | --- | --- |
| Copying | Legacy source | Target is only a copy and never grants authority |
| Catching up changes | Legacy source | Apply consumes, revokes, expirations, and deletes |
| Cutover | Defined by handoff mechanism | Block legacy writers, sync to handoff point, remove legacy acceptance paths |
| Post-cutover | Target source | Retries, slow consumers, and legacy readers cannot grant from legacy source |

Handoff can use a controlled write pause or an explicit write-authority protocol. Across multiple services, handle in-flight requests, caches, and consumers holding stale data.

Dual-writing to two systems via two independent commands has a failure window: the source updates to `CONSUMED` successfully while the target stays `READY`. Outbox or CDC helps propagate changes durably, yet cannot guarantee single-use across two stores if both remain allowed to decide.

Beyond existing rows, deletions and revocations must also propagate. If the source deletes a record and the target receives no tombstone, the target copy can persist as unblocked legacy authority.

## 11. Token formats, keys, and sensitive data

### Digests cannot be arbitrarily re-computed without the raw token

If the database stores only an HMAC of a token, a new HMAC under a new key cannot be computed from the old HMAC alone. Likewise, hashing an old digest again is not equivalent to the new verifier processing the raw token.

A transitional design can store `token_format` and `key_id`, continue verifying the legacy format for a bounded window, and issue new requests under the new format.

Keeping legacy-format verification is appropriate only while the legacy design and key remain considered secure. If the key is compromised or the legacy format fails security requirements, revoke affected grants and require restarting, rather than preserving compatibility at all costs.

Never skip digest verification on encountering an unknown format. Never try every available key without a clear key-selection contract and limits.

### Re-encryption must preserve bindings

For encrypted evidence, key rotation must be designed as a dedicated cryptographic operation: least-privilege access, plaintext existing only in the minimal required scope, and never logged.

If authenticated encryption uses associated data such as `tenant_id`, `account_id`, `purpose`, or `record_id`, preserve or migrate that associated data under a compatible protocol. Copying ciphertext to a new identifier alone can break decryption or invalidate security bindings.

Never treat a new `key_id` as proof that data has been re-encrypted. Update markers only after target data exists and is technically verified.

## 12. Retries, idempotency, and mid-flight failures

A batch must support safe re-runs without creating extra authority. In the example, `migration_version = 1` prevents re-applying the same transformation to an already completed row.

Failure scenarios to design explicitly:

| Failure | Required behavior |
| --- | --- |
| Process dies before commit | Transaction rolls back; rows remain eligible for selection |
| Commit finishes but process fails to record progress | Next run skips rows already carrying target marker |
| Row locked by recovery handler | Batch skips or waits per policy; processes on a later pass |
| Untrustworthy data detected | Quarantine, preserve trace, and issue no replacement authority |
| Legacy consumer replays after cutover | Blocked from writing or granting via handoff mechanism |
| Log or error report fails to send | Do not repeat business side effects; source state remains authoritative |

Migration idempotency differs from recovery-completion API idempotency. Re-running a migration must never send extra emails, reset credentials, or mint sessions, even if the business API supports idempotency keys.

If the marker is committed before target data in two separate transactions, a process can skip an incompletely migrated row. The marker and corresponding data must commit together or follow an explicitly defined recovery protocol.

## 13. Rollback must not reverse security events

Software rollback and data restoration are two separate actions.

You may roll back to a transitional version that already understands target data. Do not roll back to an application version unaware of the new state yet still allowed to write or accept tokens.

A token consumed during rollout must stay blocked after rollback. Likewise, revocations, epoch increments, attempt increments, and credential changes must never be reversed just to return to the old schema.

Restoring a database snapshot can lose events occurring after the snapshot. For recovery, that can resurrect old tokens. Recovery plans must reconcile security events or invalidate affected grants before reopening acceptance paths.

Never roll back by bulk-changing `CONSUMED` back to `READY`, clearing `revoked_at`, or resetting counters. If a dataset cannot be safely interpreted after restoration, block that set and guide users through a fresh recovery flow.

## 14. Timeline example

A password reset request has the following attributes:

~~~text
record_id          = R-42
purpose            = PASSWORD_RESET
issued_at          = 10:00
expires_at         = 10:15
security_epoch     = 7
attempt_count      = 2
attempt_limit      = 5
legacy_status      = READY
~~~

At 10:10, backfill converts the row to the new model. The result retains `expires_at = 10:15`, `epoch = 7`, and `attempt_count = 2`. `migration_version` changes, but no additional verification evidence is fabricated.

At 10:11, a request uses the token successfully. Within the business transaction, the system changes the password, marks `CONSUMED`, and updates account security state per policy.

At 10:12, the migration process restarts after a crash. It skips the already migrated row and does not alter the consumed trace. A compatible reader must also reject this token.

If at 10:09 the account changed epoch from 7 to 8 due to a security event, the record must be rejected upon use even though unexpired. Migration must never backfill `epoch = 8` into the row just to match the current account.

If by 10:16 nobody has used the token, the recovery completion path must reject it as expired, even if the row's stored status has not yet changed from `READY` to `EXPIRED`.

## 15. Observing migration results

In operations, migrated row counts should be paired with indicators of data semantics:

- Rows remaining on legacy `migration_version`, including previously locked rows.
- Quarantined row counts by reason code.
- Rows in terminal state at source that could potentially be accepted at target.
- Rows whose target expiration exceeds original expiration.
- Rows missing or mismatching tenant, account, or purpose bindings.
- Errors selecting `token_format`, `key_id`, or reading evidence.
- Legacy writers, change-propagation lag, lock errors, and database load.

Never put tokens, OTP codes, full reset links, or identity documents into metric labels. Internal identifiers in reports also require restricted access and retention limits.

Completing migration requires proof that rows were processed, all writers and readers follow the target contract, terminal states remain blocked, and decision authority shifted cleanly. Matching total row counts proves only one part of copying data.

The guiding principle throughout is: **changing how data is stored never alters what the user proved, how long authority remains valid, or whether that authority has already been used**.
