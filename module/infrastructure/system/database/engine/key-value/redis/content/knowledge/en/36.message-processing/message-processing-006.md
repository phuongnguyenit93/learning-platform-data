# Dead-Letter Queues and Replay Operations

A message can fail repeatedly even when workers and Redis are healthy: malformed schema payload, a missing business record, changed downstream permissions, or a software bug triggered only by specific data. Retrying indefinitely wastes resources and hides progress of valid messages. Acknowledging and dropping it abandons processing responsibility.

A dead-letter queue, commonly called DLQ, receives cases that cannot complete under normal processing policy. With Redis, a dedicated Stream can serve as a DLQ. A DLQ's value lies in the full workflow of triage, evidence retention, fixing root causes, controlled replay, and outcome verification; simply creating an extra Stream key is not enough.

## 1. Distinguishing Retry, DLQ, and Replay

Three operations serve different purposes:

| Operation | Purpose | When Appropriate |
|---|---|---|
| Automatic retry | Re-attempt the same job when failure is likely self-healing | Transient timeouts, rate limits, brief downstream outages |
| Move to DLQ | Separate cases needing different handling from the normal path | Invalid payload, retry limit exceeded, errors needing investigation |
| Replay or redrive | Reintroduce retained work into a designated processing path | After fixing bugs, supplying missing data, or recovering downstream |

DLQ does not mean a message is worthless, nor is it proof the business completed it. It indicates responsibility has shifted to another process.

For instance, the invoice service processes `OrderPaid`. If the database is temporarily unreachable, backoff retries are usually appropriate. If the payload lacks `orderId`, immediate retries with the same payload will almost certainly fail. If the current consumer version misreads a special tax case, the message must be retained until a fix is ready and replayable.

Stream commands do not inherently provide full DLQ policy, business retry counters, backoff schedules, or replay loops. The application must design those parts.

## 2. Scoping the DLQ by Responsible Party

Suppose the order stream has two consumer groups: `invoice-v1` and `analytics-v1`. A record may succeed in analytics yet fail in invoicing.

Because failures belong to a specific processing step, the DLQ must retain the associated handler or group identity. A key convention by partition and handler:

```text
msg:{prod|commerce|orders|p07}:stream
msg:{prod|commerce|orders|p07}:dlq:invoice-v1
msg:{prod|commerce|orders|p07}:replay:invoice-v1
```

Keys sharing hash tag `prod|commerce|orders|p07` land in the same hash slot in Redis Cluster. This supports multi-key coordination via transactions or Lua within the partition scope.

Do not share one hash tag across all partitions solely for convenience. Doing so forces all keys into one slot and concentrates load in one place. Different hash tags also do not guarantee different nodes; inspect actual slot and load distribution.

A shared DLQ can be used if it stores full topic, partition, handler, and ownership metadata. In return, access control, retention, search, and replay coordination grow more complex. Creating one DLQ per message or individual error causes key explosion. Decide based on pipeline count, operational isolation needs, and expected failure volume.

## 3. Envelope of a Failed Record

Storing only payload and exception string is usually insufficient for proper recovery. A failure record should include these groups of metadata:

| Group | Example Fields | Purpose |
|---|---|---|
| Business identity | `eventId`, `eventType`, `schemaVersion` | Recognize the same event and choose decoder |
| Source | `sourceStream`, `sourceMessageId`, `sourceGroup` | Trace the failing delivery |
| Failure identity | `failureId`, `rootFailureId` | Deduplicate failure records and link replay attempts |
| Processing | `handlerName`, `handlerVersion`, `attemptCount` | Know who processed and how it was retried |
| Timestamps | `firstFailedAt`, `lastFailedAt` | Track error age and retry time bounds |
| Cause | `errorCode`, `errorCategory`, `errorSummary` | Classify and search |
| Data | `payload`, `payloadRef`, `payloadHash` | Recover content and verify integrity |
| Routing | `routingKey`, `partitionVersion`, `correlationId` | Route back properly and link to business request |

Not every field must reside directly inside Redis. For large payloads, store a reference to a durable store. That store's retention and access rights must span the entire DLQ lifecycle; a URL expiring in minutes is not viable for multi-day investigations.

Distinguish these IDs:

- `eventId` identifies an immutable business event across retries and replays.
- `sourceMessageId` identifies a record in a source Stream; two `XADD *` calls can create two IDs for the same event ID.
- `failureId` identifies a failure handoff, which can be derived deterministically from source Stream, group, and source message ID.
- `replayOperationId` identifies a replay request; retries of the same request must keep this ID.
- `rootFailureId` links post-replay failures back to the same incident so loops do not lose history.

Error messages must suffice for diagnosis without exposing tokens, passwords, or unnecessary personal data. Do not copy raw stack traces and all HTTP headers into the DLQ by default. Store error codes, scrubbed summaries, and links to appropriately secured log systems.

## 4. Policy Deciding When to Route to Failure

Policy should weigh error type, attempt count, and job age. Do not rely on a single retry count for every scenario.

| Error Type | Typical Suitable Handling | What to Avoid |
|---|---|---|
| Intermittent downstream connection | Backoff retries, total time limit | Burst retrying across all workers |
| Downstream returns rate limit | Respect wait window and throttle | Treating as bad payload and dumping en masse to DLQ |
| Unsupported schema | Retain for upgrade or route to right handler | Repeatedly re-parsing the same data |
| Missing required field | DLQ with explicit reason | Acknowledging and dropping without evidence |
| Missing dependency data that may arrive late | Bounded retries or wait for business condition | Declaring corrupt immediately under eventual consistency |
| Ambiguous API outcome due to timeout | Reconcile by stable ID | Blindly retrying dangerous side effects |
| Deterministic software bug | DLQ and fix consumer | Infinite retries keeping CPU hot |

An illustrative policy could be up to 8 processing attempts within 6 hours, with exponential backoff and jitter. This example clarifies policy dimensions, not a universal fit for every domain.

```text
cap = min(maxDelay, baseDelay * 2^(attempt - 1))
delay = random(0, cap)
```

Cap exponents to avoid integer overflow. Persist next-attempt timestamps if schedules must survive restarts. Never keep thousands of Java threads sleeping for long retry waits.

Redis Streams has no visibility field hiding a message until `nextAttemptAt`. For scheduled retries, a Sorted Set can store due timestamps alongside a scheduler moving jobs back onto the processing path. Fetching due work, handoff, deduplication, and scheduler recovery still require design; calling `ZREM` before successful dispatch can lose work.

Pending delivery counts help observability, yet do not always equal actual downstream calls by the application. Re-reads, claims, partial processing, and internal retries differ. If policy needs exact business execution counts, maintain a clearly defined counter.

## 5. Moving to DLQ Without Losing the Original

Failing messages typically sit in the source group's Pending Entries List. Acknowledge the source only after the DLQ or next receiver holds enough information to assume responsibility.

Basic order:

```text
1. Determine message qualifies for failure transfer.
2. Generate stable failureId and failure envelope.
3. Write failure record to DLQ, verify result.
4. XACK source message ID in the exact source group.
```

Example using `redis-cli`:

```redis
XADD msg:{prod|commerce|orders|p07}:dlq:invoice-v1 * failureId fail-p07-invoice-1795900000000-0 eventId evt-order-815-paid-1 sourceStream msg:{prod|commerce|orders|p07}:stream sourceMessageId 1795900000000-0 sourceGroup invoice-v1 errorCode UNSUPPORTED_SCHEMA schemaVersion 4 attemptCount 1
```

After writing succeeds and full payload or durable reference is persisted:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

IDs and fields here are illustrative; in real code use actual message fields. Do not omit payload just because example commands abbreviate for readability.

### 5.1. Failure Window Between the Two Commands

If writing to the DLQ succeeds and the process dies before `XACK`, the original stays pending. Recovery may write another DLQ entry for the same failure. Therefore, DLQ management must recognize entries sharing `failureId`, or the transfer layer must provide reliable duplicate prevention.

If `XADD` times out, the outcome is ambiguous. Do not acknowledge the original merely because the command was sent. Query status by failure ID or retry with the same failure ID while accepting potential duplicate physical records representing one logical incident.

If you acknowledge first and then write to the DLQ, crashing in between leaves the original no longer pending and the DLQ empty. Avoid that order.

### 5.2. Transactions or Lua Do Not Replace Error Handling

Keys in the same slot allow coordinating DLQ writes and source acks in a Redis transaction or script. This prevents other clients from observing partial progress mid-operation.

However, Redis provides no general rollback for writes executed before a runtime error. In `MULTI/EXEC`, one command failing at execution does not undo the remaining commands. For example, if the DLQ write fails due to wrong key type while the application still acknowledges the source, work can be missed.

A Lua design must validate inputs, key types, group, source state, and preconditions before mutating. A transaction design must inspect every command result, not merely whether `EXEC` replied. Both must still handle ambiguous timeouts, replication, persistence, and duplicate request deliveries.

For Redis Cluster, you cannot arbitrarily combine a source Stream and DLQ in two different slots into one transaction or script. If intentionally placing the DLQ elsewhere to isolate load or raise durability, implement a handoff across that boundary with retries and deduplication.

## 6. Processing Boundaries in a Java Application

The pseudocode below illustrates failure transfer ordering. `appendFailure` returns success only upon write confirmation; on ambiguous results, it must report an appropriate status for orchestration retries or reconciliation.

```java
void moveToDlq(StreamMessage message, FailureReason reason) {
    FailureEnvelope failure = FailureEnvelope.from(
            message,
            "invoice-v1",
            stableFailureId(message, "invoice-v1"),
            reason);

    DlqReceipt receipt = dlqPublisher.appendFailure(failure);
    if (!receipt.confirmed()) {
        throw new TransferNotConfirmedException(failure.failureId());
    }

    // By this point the DLQ holds responsibility per publisher contract.
    // If ack fails, the source may be recovered and routed to failure again.
    redis.ack(message.streamKey(), "invoice-v1", message.id());
}
```

The publisher and DLQ manager must resolve duplicates by failure ID under at-least-once transfer. Never turn `receipt.confirmed()` into a flag set right after placing the command into an in-memory queue.

Also do not place `ack` in `finally`, as DLQ writing can fail. When using `CompletableFuture`, chain acknowledgement onto successful write completion, not onto future creation.

If the handler already committed partial side effects before deciding to route to failure, the envelope must capture that potential state. Replay must enforce idempotency or reconciliation. A DLQ does not roll back an already issued invoice, sent email, or executed transfer.

## 7. Separate Immutable Data from Investigation State

A Stream works well as a log of failure records. However, an incident's current status changes over time: newly detected, triaged, replay approved, running, succeeded, or failed again.

Use a Redis Hash or an operational database to store state by `failureId`, keeping the original failure record as immutable evidence. Example:

```text
NEW
  -> TRIAGED
  -> REPLAY_REQUESTED
  -> REPLAY_DISPATCHED
  -> SUCCEEDED
```

Other branches can include:

```text
TRIAGED -> IGNORED_WITH_REASON
REPLAY_DISPATCHED -> FAILED_AGAIN
REPLAY_DISPATCHED -> OUTCOME_UNKNOWN
```

`REPLAY_DISPATCHED` only states the job was sent to the processing path. It does not mean the side effect succeeded. `OUTCOME_UNKNOWN` helps when timeouts or missing responses prevent certainty; avoid forcing every case into definite success or definite failure.

State transitions should check versions or expected state so two operators or two workers do not concurrently emit unintended replay commands. Use compare-and-set in the database, Lua, or `WATCH` matching the state store.

If adding a consumer group on the DLQ to share triage work, `XACK` in that group only closes the DLQ group's pending entry. It does not prove replay succeeded and does not delete the failure record. Triage groups, main processing groups, and replay groups are distinct scopes.

## 8. Choosing the Replay Path by Impact Scope

Three common approaches:

| Replay Path | Advantage | What Must Be Controlled |
|---|---|---|
| Write back to source Stream | Reuses standard processing infrastructure | Every group following the source may receive the new event |
| Write to handler-specific replay Stream | Limits recipients, easy to rate-limit | Requires separate read loop and operational policy |
| Create repair job in another durable system | Fits reconciliation or special data fixes | Requires cross-system handoff and outcome tracking |

If only the invoice service needs reprocessing, writing to the source Stream may cause analytics and notifications to re-receive the event. Pick that path only when all affected handlers tolerate replay and implement suitable idempotency.

A dedicated replay Stream can be:

```text
msg:{prod|commerce|orders|p07}:replay:invoice-v1
```

Create a group serving replay:

```redis
XGROUP CREATE msg:{prod|commerce|orders|p07}:replay:invoice-v1 invoice-replay-v1 0 MKSTREAM
```

Starting point `0` reads retained data in the Stream. Using `$` when replay jobs already exist in the Stream can skip jobs created before the group.

The replay group may carry a different name, yet business idempotency identity must remain accurate. If the primary handler deduplicates by `(invoice-v1, eventId)`, the replay path must not switch to `(invoice-replay-v1, eventId)` just because the consumer group name changed. Changing namespaces like that can reapply completed side effects.

## 9. Preserve Original Events and Distinguish Corrective Requests

Replaying the same event should keep the original event ID and business content. New operational metadata can include:

```text
replayOperationId
rootFailureId
replayRequestedAt
replayReason
replayAttempt
```

If payload fixes are required because the producer emitted bad data, do not silently alter content while keeping the same immutable identity. Use a separate rule: emit a new corrective event with a new ID linked to the original event, or run an audited data-fix workflow with an explicit contract.

Corrective events and replays may require different business logic. For example, replaying an old `OrderPaid` to create a missing invoice differs from emitting an amount-adjustment event after an invoice already exists.

If business rules changed since the original event, determine whether replay applies current rules or rules from occurrence time. Feeding old payloads into a new consumer without semantic checks can produce unexpected results without technical errors.

## 10. Workflow for Replaying an Incident

A workflow can follow these steps:

1. **Define scope.** Select a failure ID or set of failures sharing the same root cause; avoid selecting everything merely sharing a generic error code.
2. **Verify preconditions.** Payload remains accessible, schema supported, root cause fixed, downstream ready, and deduplication markers still valid.
3. **Check prior side effects.** Query event ID, business state, or request ID in target systems to see whether work partially or fully completed.
4. **Persist replay request.** Record replay operation ID, requesting user or system, reason, target path, and rate limit.
5. **Canary a small batch.** Observe business outcomes, not just Redis write acceptance.
6. **Scale within bounds.** Increase speed within downstream limits without starving live traffic.
7. **Reconcile outcomes.** Tie success, repeated failure, or unknown outcome back to the exact operation ID and failure ID.
8. **Close incident with evidence.** Retain history per defined retention and audit policies.

A replay operation ID stays stable when the operational tool retries the same request after a network drop. Minting a new ID on every click makes it hard to distinguish a retried operation from an intentional new replay batch.

Do not mark `SUCCEEDED` immediately after `XADD` to the replay Stream. At that point you only know Redis accepted the record per connection guarantees, not that the handler committed the result. Obtain outcomes via a durable status record, result event, or querying processed markers in the business database.

## 11. Replay and Per-Entity Ordering

An old event brought back from the DLQ can arrive after many newer events. Sharing a routing key puts them in the same partition without restoring the old event to its original historical position.

Example:

```text
OrderCreated version 1: succeeded
OrderPaid version 2: moved to DLQ
OrderCancelled version 3: already processed
Later replay OrderPaid version 2
```

If the consumer applies every event without state checks, replay can regress order status or create invalid side effects.

Possible strategies include:

- Check aggregate version and reject stale updates already superseded.
- Pause or hold subsequent events for the same entity when a mandatory gap must be filled.
- Rebuild state from the source of truth and issue a deliberate corrective action.
- Run compensation if the side effect already occurred and the business supports compensation.

Choose strategy by business semantics. Never assume replaying old records is always the right recovery.

## 12. Rate Limiting and Preventing Error Loops

Replaying millions of records into a newly recovered system can trigger another outage. Limit at least records per second, concurrent tasks, and in-flight unconfirmed replays.

Reserve part of capacity for live traffic and part for replay. When sharing a downstream, monitor downstream latency, errors, and limits to tune speed. `COUNT` on Stream reads only bounds fetch batches, not thread-pool concurrency.

Track the failure chain:

```text
root error -> replay 1 -> failed again -> replay 2 -> ...
```

Preserve `rootFailureId`, total replay count, and reason per attempt. After a threshold or when root cause has not changed, escalate to manual intervention instead of bouncing endlessly.

Never mint a new business event ID on each round to bypass deduplication markers. Doing so can repeat side effects and destroy traceability.

For widespread failures such as total downstream disconnect, throttle or pause intake per designed recovery capacity and retention. Dumping all messages into the DLQ immediately can turn a brief outage into a massive replay campaign.

## 13. Retention, Memory, and Durability of the DLQ

DLQs typically have longer data lifetimes than normal processing paths because investigation and software fixes take time. Retention policies must reflect operational response times, replay needs, and business-permitted processing windows.

Minimum payload capacity estimate:

```text
failed records per second × retention duration in seconds × average payload size
```

Add Stream overhead, metadata, groups, operational indexes, and replicas. During a major outage, error rates can surge many times above normal; sizing by average failure rate risks running out of memory.

Never set a short TTL on a DLQ key holding unresolved incidents. Upon expiration, both data and associated groups vanish. `MAXLEN` can also trim unresolved records. Avoid treating max length as a guarantee that unresolved data is always preserved.

If the DLQ lives solely in Redis, its durability depends on Redis persistence, replication, failover, and memory policy. Writing to the DLQ does not mean storage in a long-term immutable archive. Higher history requirements may warrant archiving or storing failure evidence in another durable store.

Streams carrying critical work must also avoid unintended eviction when sharing Redis with cache. Under `noeviction`, handle out-of-memory write errors: failed DLQ transfers must never trigger source acknowledgement.

Resolved records can be purged or archived per policy. Do not delete all traces immediately after replay, as misreported outcomes, disputes, or reconciliation needs may emerge later.

## 14. Observe Both Error Intake and Fix Outcomes

Operational metrics should cover:

| Metric | What to Know |
|---|---|
| Error rate by handler and error code | Is there a new bug or widespread incident? |
| Open incident count and max age | Is responsibility being neglected? |
| DLQ write failure rate | Is the error handoff path broken? |
| Duplicate entries by failure ID | Are transfer retries or missing deduplication rising? |
| Pending, running, and unknown-outcome replays | Is execution keeping up with coordination? |
| Post-replay success rate | Did the fix solve the root cause? |
| Re-failure rate by root failure | Are there loops or misclassifications? |
| Live traffic latency and errors | Is replay impacting primary service? |
| Missing payloads or expired references | Is recovery data still usable? |

DLQ Stream length does not always equal open incidents. A Stream can hold duplicates, resolved history, or multiple failures of one incident. Durable investigation state answers how much unresolved responsibility remains.

An incident should be searchable by event ID, failure ID, replay operation ID, and business ID. Links among them distinguish repeated failures of one message from many independent failing events.

Replay permissions must match potential side effects. Operational tooling should log who requested it, scope, reason, consumer version executing it, and outcome. For high-impact actions, controlled workflows must be predefined business procedures rather than ad-hoc commands editing payloads and replaying at will.

## 15. Scenarios to Test the DLQ Workflow

Use these scenarios to verify design before production:

1. Write to DLQ succeeds, then stop process before `XACK`: system detects the logical duplicate failure and preserves responsibility.
2. Drop DLQ write response: original is not acknowledged merely because the publisher sent the request.
3. Give the DLQ key the wrong data type or reject writes: error is observed and source retains a recovery path.
4. Two operators resubmit the same replay operation ID: no two unintended logical requests are created.
5. Replay a previously committed event: handler idempotency prevents duplicate side effects.
6. Replay an old event after newer state: versioning or reconciliation yields the correct business result.
7. Replay into a source Stream with multiple groups: all affected parties handle duplicates per contract.
8. Referenced payload expired: system reports missing data rather than faking success.
9. Replay hits the same failure: root failure tracking and loop limits stop infinite runs.
10. Downstream slows as replay accelerates: coordinator sheds load before severely impacting live traffic.

A useful DLQ is a managed processing path with clear ownership, sufficient recovery data, lossless handoffs, and verifiable replay outcomes. When those pieces are designed alongside Redis Streams, idempotency, and retention policy, failed messages become managed work rather than a forgotten graveyard of data.
