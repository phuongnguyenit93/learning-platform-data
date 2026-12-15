# Expired record cleanup

In an account recovery flow, each request may create a password reset token, an ownership verification challenge, a scoped recovery session, or an MFA/passkey replacement request. These records must be retained long enough to handle business logic properly, then cleaned up according to the data retention policy.

**When a record loses usability and when it may be deleted are two separate milestones.** An expired token must be rejected even if the cleanup job is currently stopped. Conversely, a token that can no longer be used may still need minimal retained traces to detect replays, investigate incidents, or complete related work.

This lesson focuses on account recovery persistence: identifying records eligible for deletion, handling concurrency with authentication flows, batch cleanup, and monitoring backlogs. Durations and batch sizes in the examples serve only to illustrate design.

## 1. Expiration must take effect in the request-handling flow

Suppose a password reset link expires at `10:15:00Z`, while the next cleanup run is at `10:20:00Z`.

At `10:17:00Z`, the record may still exist in the database. That does not make the token valid. The endpoint must verify expiration along with other conditions before allowing changes to the account.

A challenge's validity condition can be expressed as:

```text
correct tenant and correct account in processing context
AND correct recovery purpose
AND token evidence matches
AND state is PENDING
AND check timestamp < expires_at
AND risk/policy conditions remain satisfied
```

At exactly `expires_at`, the challenge has expired. Both sides follow the same convention:

```text
Time-valid: now < expires_at
Time-expired: expires_at <= now
```

OWASP requires password reset tokens to be stored securely, be single-use, and expire after an appropriate interval. Cleanup policy must preserve those properties while records remain in storage. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Never use "if token is found, allow" logic. Never treat whether the scheduler has run as a condition for granting recovery authority.

## 2. Three concepts to separate in the data model

| Concept | Meaning | Example |
| --- | --- | --- |
| Expiration | Evidence or session loses usability after a point in time | Password reset token expires |
| Invalidation | Usability is terminated by an event | Token used, revoked, or superseded |
| Purge eligibility | Data satisfies conditions for removal from active storage | Past retention period with no dependent work |

A token successfully used at `10:05Z` may expire naturally at `10:15Z`, yet the record is deleted only later per policy. The cleanup job does not need to run before deletion day to prevent a second use.

The `PENDING` state alone is also insufficient to conclude a token is still valid: a `PENDING` record may already be past `expires_at`. Expiration state can be represented by a time predicate without requiring bulk updates of every row to `EXPIRED`.

If expiration must emit an event, state transition and event emission need their own design. A direct `DELETE` statement cannot replace that business process.

## 3. Building deletion policies by data type

Do not apply a single TTL across every table related to recovery.

| Data type | Conditions to evaluate before cleanup | Mistakes to avoid |
| --- | --- | --- |
| Temporary recovery tokens or challenges | Lost usability, past retention period, no remaining dependencies | Keeping token valid just because the job has not run |
| Scoped recovery sessions | Expired or revoked; dependent tasks processed | Deleting recovery session and assuming other login sessions are also revoked |
| Replay-prevention or revocation markers | All evidence protected by the marker can no longer be accepted | Deleting marker while self-contained tokens remain unexpired |
| Anti-abuse data | Counting window, lockout duration, and retention policy ended | Resetting counters via token cleanup |
| Recovery event audits | Follows separate audit policy; keep only necessary info | Cascading deletes destroying investigation evidence |
| Identity verification dossiers | Follows sensitive data policy and dossier status | Retaining document photos just because the token remains in the table |
| Enrolling MFA/passkey credentials | Follows credential lifecycle | Deleting credential because the challenge used to enroll it expired |

In this lesson's illustrative design, `purge_after` is the earliest time a challenge can be considered for deletion. This value is not a new validity deadline for the token.

```text
expires_at  = latest time before which the token may be accepted
purge_after = earliest time the record may become eligible for deletion
```

Choosing to retain challenge records for a period after `expires_at` to support operations is a design decision. That extra retention interval must never be added to the token acceptance window.

When multiple retention constraints apply, `purge_after` must reflect the longest required retention milestone. Dependencies such as open investigation dossiers or unprocessed outbox events can still block deletion even after that timestamp passes. Policies need owners and periodic review to prevent indefinite data retention.

## 4. Illustrative table model

The example below uses PostgreSQL and describes only the challenge table for lesson purposes:

```sql
CREATE TABLE recovery_challenge (
    tenant_id     uuid        NOT NULL,
    id            uuid        NOT NULL,
    account_id    uuid        NOT NULL,
    purpose       text        NOT NULL,
    token_digest  bytea       NOT NULL,
    state         text        NOT NULL
                              CHECK (state IN ('PENDING', 'USED', 'REVOKED')),
    issued_at     timestamptz NOT NULL,
    expires_at    timestamptz NOT NULL,
    used_at       timestamptz,
    purge_after   timestamptz NOT NULL,
    cleanup_hold  boolean     NOT NULL DEFAULT false,

    PRIMARY KEY (tenant_id, id),
    CHECK (expires_at > issued_at),
    CHECK (purge_after >= expires_at),
    CHECK (
        (state = 'USED' AND used_at IS NOT NULL)
        OR
        (state <> 'USED' AND used_at IS NULL)
    )
);

CREATE INDEX recovery_challenge_cleanup_idx
    ON recovery_challenge (tenant_id, purge_after, id)
    WHERE cleanup_hold = false;
```

Choices in this model have specific rationales:

- `token_digest` stores an appropriate verification value, not the raw bearer token. Protection for low-entropy OTP codes must be designed separately; naming a column "digest" does not automatically make short codes secure.
- `purpose` prevents cross-operation misuse, such as using a password reset token to replace MFA.
- `tenant_id` is part of the primary key and every access predicate in the example.
- `purge_after >= expires_at` is a conservative policy of the illustrative table: keep the record at least until natural expiration, even if used or revoked early.
- `cleanup_hold` blocks deletion under a separate retention-management workflow. Toggling this flag is not at the scheduler's discretion.

Production systems may allow early deletion of the secret portion of used records while keeping only a minimal trace. In that case, model the data lifecycle differently from the table above, rather than dropping constraints without assessing replay-prevention impact.

Never add an `ON DELETE CASCADE` foreign key from challenges to audits just to make cleanup commands convenient. Tables with different lifecycles need explicit relationships and cleanup ordering.

## 5. Choosing a consistent reference time

Timestamps are stored as absolute instants; UIs may display them in the user's time zone. Never rely on local-time dates or browser clocks to decide whether a token is still valid.

In PostgreSQL:

- `CURRENT_TIMESTAMP` and `now()` return the transaction start time.
- `statement_timestamp()` returns the start time of the current statement.
- `clock_timestamp()` returns the actual wall-clock time when called, which can change within a single statement.

This semantic difference matters for long-running transactions. [PostgreSQL: Date/Time Functions](https://www.postgresql.org/docs/16/functions-datetime.html)

For cleanup, fetch a single `cutoff` from the database clock per batch and pass the same value into every predicate in the batch. Candidate selection and deletion then share one boundary.

```text
expires_at <= cutoff
AND purge_after <= cutoff
AND cleanup_hold = false
```

The `cutoff` value must be determined by the trusted backend. Never accept it from user API parameters. A batch using a stale cutoff may clean up slowly; an erroneous cutoff too far in the future could delete challenges still needed for active use.

Clock-skew monitoring remains necessary. Using database time aligns decisions across nodes, yet it does not protect the system from a misconfigured source clock.

## 6. Ensuring cleanup does not create authorization races

### 6.1. Consume challenges with a conditional change

Never implement "SELECT shows unexpired → slow processing → unconditional UPDATE." Between the two operations, the challenge could be consumed by another request or become invalid.

The following example illustrates the challenge consumption step; `:`-prefixed parameters are bind parameters, not strings concatenated into SQL:

```sql
UPDATE recovery_challenge
SET state = 'USED',
    used_at = statement_timestamp()
WHERE tenant_id = :tenant_id
  AND id = :challenge_id
  AND purpose = :expected_purpose
  AND token_digest = :presented_token_digest
  AND state = 'PENDING'
  AND expires_at > statement_timestamp()
RETURNING account_id;
```

Only one updated row signals successful consumption. Zero rows returned means password changes or authentication method updates must not proceed.

In the example, expiration is evaluated when the consumption statement starts. If policy requires checking after lock acquisition or immediately before account updates, add a check at that boundary; the statement above does not prove the token remains unexpired at commit time.

Consumption and account updates should sit inside an appropriate business transaction. Other conditions such as recovery session permissions, account status, and risk policy must still be checked. A single successful UPDATE does not replace full identity verification.

If session revocation is handed off to another system, there must be a durable handoff mechanism and clear authorization boundary. Never let cleanup delete records that the session revocation process still needs to read.

### 6.2. When cleanup runs concurrently

Consider a challenge eligible for cleanup:

- If cleanup deletes it first, consumption finds no challenge and must reject.
- If a business request holds a row lock, cleanup can skip that row and handle it later.
- If a consumption request has already completed, cleanup can delete it per policy; deletion must never restore or re-apply account changes.
- If work spans multiple transactions and still needs the record, the system must express a durable dependency to block deletion. Row locks protect only within the transaction holding the lock.

Never handle "record already cleaned up" by recreating the challenge from client-submitted token data. For flows backed by authorized records, a missing record must lead to rejection.

## 7. Batched cleanup with row locking

Deleting all old data in one giant transaction can hold locks for a long time, generate heavy WAL volume, and contend with recovery endpoints. An illustrative implementation processes a bounded count per transaction.

```sql
WITH candidates AS MATERIALIZED (
    SELECT tenant_id, id
    FROM recovery_challenge
    WHERE tenant_id = :tenant_id
      AND cleanup_hold = false
      AND expires_at <= :cutoff
      AND purge_after <= :cutoff
    ORDER BY purge_after, id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
DELETE FROM recovery_challenge AS target
USING candidates
WHERE target.tenant_id = candidates.tenant_id
  AND target.id = candidates.id
  AND target.cleanup_hold = false
  AND target.expires_at <= :cutoff
  AND target.purge_after <= :cutoff;
```

`DELETE ... USING` is PostgreSQL syntax allowing deletion targets to be joined against another table or result set; the deleted row count is returned via the command result. [PostgreSQL: DELETE](https://www.postgresql.org/docs/16/sql-delete.html)

In the example:

1. The CTE selects at most `batch_size` candidates within the right tenant.
2. Ordering by `purge_after, id` prioritizes older records with a tie-breaking secondary key.
3. Row locks are acquired directly in the CTE.
4. The DELETE statement retains safety predicates rather than deleting by ID list alone.
5. The transaction ends after one batch to release resources promptly.

`SKIP LOCKED` skips rows that cannot be locked immediately, fitting multi-worker job processing. It provides an inconsistent snapshot and does not eliminate every form of lock waiting. [PostgreSQL: SELECT — Locking Clause](https://www.postgresql.org/docs/16/sql-select.html)

Therefore, a batch deleting `0` rows indicates only that that attempt deleted nothing. It does not prove the entire backlog is empty: eligible rows might currently be locked.

`batch_size` must be a bounded positive integer configured on the backend. Never allow a NULL configuration to turn the operation into an unbounded scan. A value like 500 rows can serve as a starting point for measurement, not a universal size for every system.

This SQL pattern assumes records are already business-eligible for deletion. If dependent outbox rows, child tables, or investigation dossiers exist, extend predicates and workflows before applying it.

## 8. Budgeted scheduler loop

A cleanup run should have time and batch budgets rather than trying to chase a completely clean table during peak hours.

Pseudocode:

```text
identify assigned tenant or partition
validate batch_size and run budget

loop while within budget and batch limit:
    fetch cutoff from database clock
    open short transaction
    delete one batch using cutoff and defined scope
    commit
    record committed row count and processing duration

    if zero rows deleted:
        end current run

    if database is overloaded:
        stop or back off per policy

schedule next run per operational mechanism
```

Runtime budgets can be measured using the process's monotonic clock. Business timestamps `expires_at` and `purge_after` still use the agreed absolute time source.

On timeout or deadlock, roll back the current batch. Retry only transient errors with bounded attempts and jittered backoff. Permission errors, schema mismatches, or relational violations must be addressed at their root cause; do not accelerate retries.

Never mark deletion progress before commit. If connectivity drops and commit status is unknown, the next run reuses deletion predicates to find remaining records rather than assuming all prior candidates still exist.

## 9. Multiple instances and safe idempotent re-runs

Cleanup must tolerate duplicate scheduler triggers, process restarts, and redelivered job notifications.

With an operation that deletes only existing rows still meeting the predicates:

```text
first pass: deletes some eligible rows
repeated pass: only un-deleted or newly eligible rows remain
```

That is the safe repeatability of conditional deletion. It does not mean every accompanying side effect automatically occurs exactly once.

If each deleted row must also emit an audit record, update business stats, or publish an event, design transactions/outbox and event identifiers to avoid losing or duplicating side effects.

Either of two coordination models can be chosen:

| Coordination approach | Points to control |
| --- | --- |
| Single worker assigned per tenant or partition | Renewal, expiration, and ownership handoff |
| Multiple workers grabbing batches with row locking | Batch size, concurrency limit, repeatedly skipped rows |

Re-scans remain necessary. A row locked across several runs must not become permanently neglected data. Measure the age of eligible-but-remaining records to detect this case.

## 10. Caches, outbox, and revocation markers

### Caches must not extend usability

If challenge records are cached, the cache must preserve absolute expiration timestamps and required state. Cache TTLs manage only the cached copy's lifecycle.

A token already used in the database must never be re-accepted from a stale cache. The final account-mutation step must consult an authority source with appropriate consistency, such as the conditional UPDATE above.

Cleaning up a database record also does not guarantee every cache copy disappears immediately. Cache design must tolerate stale copies while still rejecting invalid evidence.

### Outbox must contain enough data to finish work

If a consumer receives an event and then looks up a challenge that has already been deleted, the job can fail. Choose one of these designs:

- Events carry the minimal needed snapshot, avoiding copying unused tokens or sensitive info.
- Records are retained until durable dependencies complete.
- Long-lived job data resides in a separate table with an explicit lifecycle.

Never add reverse foreign keys causing challenge deletion to automatically delete unsent outbox events.

### Blocking markers may need to outlive challenges

For self-contained tokens, deleting an arbitrary recovery record does not automatically invalidate the token everywhere it is accepted.

Specifically, if a record's existence signifies "this token was revoked," deleting the record too early can allow an unexpired token to be accepted again. Marker retention must cover the entire period the token could still be accepted, including any system-permitted clock skew.

Distinguish two semantics:

```text
Allow record: not found means reject
Block record: not found may stop blocking
```

Cleanup must never apply the same deletion rule to both types of data.

## 11. Logical deletion, physical deletion, and backups

`DELETE` from an active table does not mean every byte has vanished from all storage media.

In PostgreSQL, old row versions may persist due to MVCC; VACUUM reclaims space for reuse. Standard VACUUM does not guarantee returning all space to the operating system. [PostgreSQL: Routine Vacuuming](https://www.postgresql.org/docs/16/routine-vacuuming.html)

For recovery tables with high insert/delete churn, monitor dead tuples, autovacuum, replica lag, and disk usage. Do not treat `VACUUM FULL` after every cleanup run as default practice due to its locking and resource impact.

Beyond the active database, define lifecycles for backups, logs, exports, and analytics replicas. Minimizing sensitive data created upfront is usually more effective than trying to purge copies everywhere later.

Backup restore procedures must account for stale recovery data and revocation state. Evaluate timestamps, credential/session versions, and markers to restore before re-enabling recovery functionality. Data restoration must never become a way to reactivate revoked authority.

## 12. Observing cleanup with appropriate signals

Operational signals should reflect committed deletions and service impact:

| Signal | Question answered |
| --- | --- |
| Rows deleted per run | Is cleanup actually making progress? |
| Timestamp of last successful run | Has the scheduler stopped or been failing continuously? |
| Eligible records remaining | Is the backlog growing steadily? |
| Lag past oldest `purge_after` | Are records being left behind too long? |
| Batch duration, timeouts, and lock errors | Is cleanup contending excessively for resources? |
| Recovery endpoint and replica latency | Is cleanup impacting the primary processing path? |
| Rows held by reason | Is data held intentionally or due to a forgotten workflow? |

When measuring backlog, separate held records from genuinely purge-eligible records. A dossier held by policy should not trigger a false alarm about scheduler lag.

Never put tokens, recovery URLs, digests, OTPs, document images, or emails into cleanup logs. Avoid high-cardinality labels like challenge IDs or account IDs in metrics systems.

If cleanup stops, alerts should describe the true consequence: backlog accumulation, storage growth, or retention-period breach. The system must still reject expired tokens in the authentication flow. If stopping cleanup allows tokens to keep working, the bug lies at the authorization boundary.

## 13. Illustrative scenario

A challenge has:

```text
issued_at   = 2026-11-24T10:00:00Z
expires_at  = 2026-11-24T10:15:00Z
purge_after = 2026-11-25T10:15:00Z
state       = PENDING
cleanup_hold = false
```

The one-day extra retention window is purely an example choice.

| Time / event | Expected outcome |
| --- | --- |
| User submits valid evidence at 10:10Z | Can be consumed if all other business conditions pass |
| Used token is resubmitted | Rejected even though record still exists |
| Unused challenge is submitted at exactly 10:15Z | Rejected as expired |
| Cleanup runs at 11:00Z same day | Retains record because `purge_after` has not been reached |
| Cleanup runs after `purge_after` with no dependencies | Can be deleted |
| User resubmits token afterward | No allowing record found; rejected |
| Cleanup stops for two days | Data backlog grows; token expiration remains intact |

If the challenge belongs to an MFA replacement or passkey enrollment flow, cleaning up the challenge ends only that temporary record's lifecycle. Enrolled credentials, security notifications, and session state have their own lifecycles.

## 14. Choices that easily lead to defects

| Choice | Consequence | Better design |
| --- | --- | --- |
| Checking only whether token exists | Token stays usable when job lags | Check expiration and state in authorization step |
| Deleting by `issued_at` with one uniform TTL | Ignores each type's lifetime or dependencies | Use lifecycle predicates and defined deletion milestones |
| Deleting all old tokens in one transaction | Holds resources long, hard to control load | Batch, short commits, and budget limits |
| Seeing a batch delete 0 rows and declaring table clean | Misses currently locked rows | Re-scan and monitor backlog independently |
| Deleting block markers before protected tokens expire | Risk of re-accepting revoked tokens | Retain markers for the full protection period |
| Cascading deletes to audits or outbox | Loses evidence or unfinished work | Separate lifecycles and model dependencies explicitly |
| Extending token lifetime to compensate for lagging cleanup | Widens account takeover window | Keep expiration fixed; fix scheduler and load |

Cleanup design succeeds when temporary data is purged in a controlled manner while account recovery decisions always rely on valid evidence at defined business boundaries. Expired records may remain in storage for a time; their usability must end right on schedule.
