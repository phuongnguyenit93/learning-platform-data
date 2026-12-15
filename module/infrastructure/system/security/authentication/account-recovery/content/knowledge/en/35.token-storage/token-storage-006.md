# Token cleanup schedule

## 1. What problem does a token cleanup schedule solve?

In account recovery, password reset tokens, MFA verification continuation tokens, and temporary passkey re-registration grants can generate many records that outlive their useful life. A token cleanup schedule is the schedule and mechanism for processing data eligible for cleanup, in order to limit retained sensitive data and sustain the operational health of the token store.

A good design answers: which data is cleaned up, starting from when, in what batch sizes, which dependencies must be preserved, and what happens if the job runs slowly or is interrupted. “Run `DELETE` every night” does not capture those decisions completely.

OWASP requires recovery tokens to be single-use and expire after an appropriate period. A cleanup schedule supports backend data management; token validity must still be checked at the redemption endpoint. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 2. Separating authority expiration from data deletion

Three activities must be distinguished:

| Activity | Goal | Decision time |
| --- | --- | --- |
| Validity check | Block expired, used, or revoked tokens | Every time a token is presented |
| Lifecycle normalization | Record `EXPIRED` and related events if needed | When an endpoint or worker detects expiration |
| Data cleanup | Delete eligible verifiers, delivery payloads, or metadata | Per retention policy and dependencies |

For example, a token expires at `10:10:00Z`, a worker records `EXPIRED` at `10:10:18Z`, and the record is cleaned up the next day. The token must not be usable during the 18 seconds waiting for the worker or during the metadata retention period afterward.

For opaque tokens looked up in a data store, the endpoint must reject when the record does not exist. There must be no branch saying “not found because it was cleaned up, so allow based on the token.” Cleanup must also not recreate an `ISSUED` record when a user presents an old secret.

Token cleanup does not mean locking the account, changing the password, removing MFA, or logging out all sessions. Those security changes must be decided by the recovery flow and separate policies.

## 3. Defining distinct data units and retention periods

Do not apply a single retention period to all data surrounding a token:

| Data type | Cleanup conditions to consider |
| --- | --- |
| Raw token in delivery queue | Delivery/retry need ended, canceled, or token no longer permitted to be delivered |
| Verifier and token metadata | Lifecycle ended, retention period elapsed, no mandatory dependencies remaining |
| Recovery grant or restricted session | That authority itself expired or was revoked, on its own schedule |
| Outbox and pending messages | Delivery contract completed or handled as a controlled exception |
| Anti-replay / idempotency markers | Passed the replay and retry window still accepted by the protocol |
| Audit | Per dedicated tracing policy, retaining only necessary fields |

An email payload containing a raw token should have an appropriate retry-cutoff and cleanup schedule, rather than being retained long-term merely because audit metadata is still needed. Conversely, deleting a verifier should not drag along the deletion of all audit records for a suspicious recovery attempt.

Manual-entry tokens and long link tokens may have different validity lifetimes. However, that difference does not automatically dictate retention periods for outboxes, tombstones, or backups. Each category requires a concrete retention rationale.

## 4. Computing cleanup eligibility timestamps

An illustrative data model has fields:

```text
status              : ISSUED | CONSUMED | EXPIRED | REVOKED | SUPERSEDED
expires_at          : absolute token expiration timestamp
effective_end_at    : timestamp when authority actually ended
terminal_recorded_at: timestamp when the system recorded terminal state
purge_after         : earliest timestamp eligible for cleanup consideration
retention_hold      : whether currently held for separate handling
retention_policy    : policy version used to calculate retention timestamp
```

For natural expiration, `effective_end_at` may equal `expires_at`; for tokens used or revoked early, it is the timestamp of that state transition. `terminal_recorded_at` may be later, especially if workers were interrupted.

Policy must explicitly choose whether metadata retention is measured from when authority ended or from when it was recorded. If investigation requires minimal data after the system detects an event, measuring solely from `expires_at` might cause a record to be purged right as it is discovered late.

Example formula, with timestamps defined by policy:

```text
metadata_not_before = chosen_retention_origin + metadata_retention
purge_after = max(metadata_not_before, replay_protection_not_before)

eligible = terminal_status
           AND purge_after <= trusted_cutoff
           AND retention_hold == false
           AND required_dependencies_are_satisfied
```

Dependencies must be checked at cleanup time, because a precomputed timestamp does not automatically reflect outbox state or newly placed holds. Missing `purge_after` or invalid policy data should route the record for review, not default to eligible for deletion.

For self-contained signed tokens verified independently, a revocation record may be the very condition preventing the token from working. Deleting revocation markers too early can allow old tokens to be accepted again. Blockers must be kept for the full validity window and clock skew actually permitted by the verifier.

## 5. Choosing cadence and capacity for real load

Parameters that usually need configuration include:

| Parameter | Meaning |
| --- | --- |
| Activation interval | Time between worker wakeups |
| `batch_size` | Limit on records per transaction |
| Batch count or time budget | Prevents a single run from consuming resources indefinitely |
| Timeouts and retry limits | Keeps the job stoppable and recoverable |
| Per-tenant/shard limit | Prevents one high-volume scope from exhausting capacity |

Suppose an average of 20 records per second newly become eligible for cleanup. If in practice a worker commits four batches of 500 records every 60 seconds, the average throughput is:

```text
mu = 4 * 500 / 60 ≈ 33.3 records/sec
lambda = 20 records/sec
```

Average throughput exceeding arrival rate leaves headroom to drain backlogs, yet query time, peak load, and dependencies keeping some rows unpurged must also be considered. These numbers only illustrate the calculation, not a standard configuration.

Use the actual interval between runs to compute throughput. If a scheduler waits an additional minute after a job finishes, the actual cycle includes the job runtime. Do not use a “60 seconds” setting to infer throughput while ignoring that execution time.

Short intervals generally reduce retained eligible data and spread out load. Intervals that are too frequent with unindexed queries can waste resources instead. Pick a starting point from operational goals, then tune using run duration, backlog, and DB load.

## 6. A bounded cleanup run

Pseudocode for the worker:

```text
on scheduled activation:
    establish authorized tenant/shard scope
    set run budget and maximum batch size

    while run budget remains:
        cutoff = trusted_database_time()
        begin short transaction
            select and lock an eligible batch
            recheck lifecycle, hold and dependency rules
            delete or minimize permitted token data
            record minimal cleanup evidence
        commit

        if no rows were processed:
            stop this run

    report committed counts, duration and outstanding blockers
```

A job normalizing expired `ISSUED` records can run beforehand or in a separate worker. If expiration events must be emitted, it must write the state together with a durable outbox before eligible records are purged. Do not directly delete expired `ISSUED` records and hope to reconstruct events from lost data.

Each batch should be a short transaction. Never open one transaction covering millions of tokens or call external email services while holding row locks. When the run budget is exhausted, the worker stops between committed batches and resumes on the next activation.

Scans should be based on current eligibility criteria rather than only “since the last run.” If a schedule is missed or a process stops, the next run still picks up old unpurged rows.

## 7. Batch deletion example in PostgreSQL

The following example is for an opaque token model where records are required during verification. `:tenant_id`, `:cutoff`, and `:batch_size` are bound parameters at the data-access layer, not SQL string concatenation. `batch_size` must be a bounded positive integer, never `NULL`.

```sql
WITH candidates AS (
    SELECT t.id
    FROM recovery_token AS t
    WHERE t.tenant_id = :tenant_id
      AND t.status IN ('CONSUMED', 'EXPIRED', 'REVOKED', 'SUPERSEDED')
      AND t.purge_after <= :cutoff
      AND t.retention_hold = false
      AND NOT EXISTS (
          SELECT 1
          FROM recovery_outbox AS e
          WHERE e.tenant_id = t.tenant_id
            AND e.token_id = t.id
            AND e.delivery_state <> 'PUBLISHED'
      )
    ORDER BY t.purge_after, t.id
    LIMIT :batch_size
    FOR UPDATE OF t SKIP LOCKED
)
DELETE FROM recovery_token AS t
USING candidates AS c
WHERE t.id = c.id
  AND t.tenant_id = :tenant_id
RETURNING t.id;
```

The illustrative schema assumes status and hold fields are non-`NULL`, token IDs are unique, and dependencies beyond the outbox have been resolved per policy. `PUBLISHED` here means fulfilling the producer's delivery obligation under the chosen contract; it does not prove every consumer has finished processing.

If foreign keys still force keeping the token, the statement will fail rather than silently resolving dependencies. Relationship lifecycles must be designed upfront: keep minimal audit/outbox records independent where appropriate, or clean up child relations within proper scope. Do not add `ON DELETE CASCADE` merely to avoid errors if doing so drops events or trails that must be kept.

PostgreSQL supports using a CTE to select a batch combined with `DELETE ... USING`; `DELETE` itself has no `LIMIT`. `RETURNING` provides the rows actually deleted to tally processed outcomes. [Source: PostgreSQL DELETE](https://www.postgresql.org/docs/current/sql-delete.html).

## 8. Indexes and concurrency handling

An illustrative index for per-tenant queries:

```sql
CREATE INDEX recovery_token_cleanup_idx
    ON recovery_token (tenant_id, purge_after, id)
    WHERE status IN ('CONSUMED', 'EXPIRED', 'REVOKED', 'SUPERSEDED')
      AND retention_hold = false;
```

The outbox dependency check also needs an access path matching tenant, token ID, and delivery state. Limiting deleted rows does not necessarily limit scanned rows; a large unindexed table can still be heavily scanned on every run.

`SKIP LOCKED` skips currently locked rows, which helps when multiple workers pull work concurrently. It does not provide a complete snapshot from which to conclude the entire store has zero backlog. A batch returning no rows may simply mean remaining rows are held by another worker. [Source: PostgreSQL SELECT — Locking Clause](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE).

In the SQL model above, outbox obligations are created atomically with lifecycle state transitions and are never newly created after a token enters a terminal state. If the system allows adding late dependencies, proper locking and re-read protocols are needed; do not assume `NOT EXISTS` on a snapshot automatically blocks writes in another table.

The token consumption endpoint, expiration worker, and cleanup worker must agree on locking or version checks. If the endpoint locks a still-valid token first, cleanup cannot delete that token as a finished row. If cleanup deletes a genuinely eligible row first, the endpoint must reject due to the missing record.

Avoid `OFFSET` pagination over a set of rows being deleted because positions shift after each batch. You can repeatedly take the first eligible batch along a stable key. If using a cursor on `(purge_after, id)`, include a rescan pass so rows previously locked or newly released from hold with older timestamps are not missed.

## 9. Schedulers in multi-instance environments

A local schedule typically runs on every instance configured with that schedule. If the application runs multiple replicas, never assume a job runs only once across the cluster.

Choose one of two approaches:

| Coordination approach | Safety conditions |
| --- | --- |
| Single coordinating worker at a time | Claim mechanism with proper lease/lock, plus recovery on worker death |
| Multiple workers sharing batches | Atomic row locking or work claiming, resource limits, and idempotent operations |

An expired lease does not prove the old process has stopped. If relying solely on a lease to permit destructive tasks, you need a way to fence the old holder or a data protocol that remains safe when two workers overlap. Deletion batches with proper locking and predicates help contain this risk.

Jobs starting after deployments or incidents should have rate/capacity caps. Do not let every replica simultaneously scan the entire store to “catch up on the schedule.” Sharding, jittered activation times, and concurrency limits on active batches can be used.

If the schedule uses time-of-day rules, configure time zones explicitly. Validity and cleanup timestamps are stored as absolute instants, typically in UTC. Clocks used to compute thresholds must be synchronized and monitored; fast-drifting clocks can cause premature deletion, so do not compensate by dropping retention conditions.

## 10. Outbox, grants, and anti-replay markers need coordinated schedules

Before cleaning up a token, know which components still depend on that data. Events can carry minimal metadata sufficient for consumers to process without re-reading an expired-lifecycle token. Do not attach raw tokens or digests to events merely to avoid retaining the source row.

If consumers strictly must read the token record, retention must cover the actual processing contract or use an explicit acknowledgment mechanism. Deleting immediately after producer publish is insufficient in that case. A retrying event must not be flipped to `PUBLISHED` just to clear the way for cleanup.

Stuck outboxes need alerts and resolution procedures, neither holding secrets indefinitely nor ignoring failures. Reconciliation metadata can be separated from secret-bearing payloads so each part is purged on its own schedule.

An issued recovery grant may outlive the original consumed token. The system must explicitly decide whether the grant depends directly on the token row or has an independent authority record. Cleanup must preserve transactional constraints and grant revocability; never cascade-delete in a way that alters temporary authority unintentionally.

Consumer deduplication markers and endpoint idempotency keys must also not be purged earlier than the redelivery window the system allows. If a broker replays an event after deduplication markers are gone, side effects can recur. Retention of these components must be coordinated with replay policies.

## 11. Interruptions, retries, and partial deletion

| Failure point | How to proceed |
| --- | --- |
| Process stops before batch commit | Transaction rolls back; still-eligible rows are reconsidered |
| Commit succeeds but response lost | Rerun cleanup predicates; deleted rows no longer appear |
| Timeout or deadlock encountered | Roll back batch, retry with bounds and appropriate backoff |
| Data store unreachable | Leave data untouched, record job failure, and retry later |
| One tenant has stuck dependencies | Isolate cause and scope, continue other tenants if orchestration allows |
| One row remains persistently locked | Track backlog age and lock holder; do not count it as purged |

Add deleted counts to success totals only after the transaction commits. `RETURNING` from an uncommitted statement is not proof data was durably purged. If durable per-batch auditing is needed, write minimal audit records in the same transaction or via a mechanism with a clear recovery contract.

Cleanup jobs should be rerunnable based on current conditions. Avoid a single “ran today” flag that lets an incomplete run block all subsequent runs that day.

Interrupted cleanup must never extend token authority: endpoints still check state and expiration. If the authoritative state store required for authorization decisions fails, endpoints must not continue modifying accounts based on guesses from cache.

## 12. Data copies and storage space maintenance

Deleting rows on the primary DB does not prove tokens have vanished from replicas, snapshots, backups, WALs, caches, or delivery queues. Each layer needs corresponding expiration and access controls.

In PostgreSQL, `DELETE` does not immediately remove old row versions from storage due to MVCC. Vacuuming reclaims space for reuse; routine vacuuming also does not necessarily return all space to the operating system. Thus, reducing live rows and shrinking disk file size are two different things. [Source: PostgreSQL Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html#VACUUM-FOR-SPACE-RECOVERY).

Monitor deletion impact on I/O, dead tuples, WAL volume, and replica lag. Do not run `VACUUM FULL` during every small cleanup run: it carries locking and cost characteristics distinct from batch deletes. Database maintenance must be coordinated with real load. [Source: PostgreSQL Vacuuming Basics](https://www.postgresql.org/docs/current/routine-vacuuming.html#VACUUM-BASICS).

If using time-based partitioning, drop a partition only when every row inside it satisfies lifecycle, hold, and dependency criteria. Partitions based on issuance date may not align with purge eligibility dates, especially when token types have different retention periods.

Backup restores can revert used tokens to `ISSUED` or restore revoked authority markers. Before reopening recovery, reconcile consumption/revocation markers from a still-trusted source or invalidate affected token ranges via a mechanism checked by the verifier. Do not simply run cleanup and assume a snapshot is safe.

## 13. Observing progress and reasons rows remain unpurged

A job that “runs successfully” yet deletes 0 rows for days may have broken predicates or all data stuck on a dependency. Observe both job execution and data state.

Useful metrics include:

- Timestamp of the last activation and last successful commit.
- Rows inspected, rows actually deleted, batches committed, and per-batch duration.
- Remaining eligible rows and lag age of the oldest row.
- Rows retained due to holds, outbox, grants, locks, or invalid policy data.
- Error, timeout, and retry rates alongside relevant DB load and replica lag.

Cleanup lag can be measured from `now - purge_after` for rows past their threshold yet still present. Distinguish rows past threshold that are legitimately held from purgable rows the worker has not yet reached, so alerts reflect the actual cause.

Batch logs should record run ID, permitted tenant/shard scope, policy version, cutoff, and committed row count. Never log raw tokens, verifiers, or URLs containing secrets; avoid logging individual identifiers in bulk unless needed for investigation.

If backlog grows, determine whether the cause is insufficient capacity, slow queries, long locks, or stuck dependencies before increasing frequency. Adding more workers while the DB is overloaded can slow progress further. The cleanup schedule can be tuned, while conditions on token validity, retained authority, and data dependencies must continue to be enforced.
