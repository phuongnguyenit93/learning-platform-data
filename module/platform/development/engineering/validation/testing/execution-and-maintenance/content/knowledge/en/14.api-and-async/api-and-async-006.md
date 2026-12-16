# Controlling Eventual Consistency and When Results Become Observable

In distributed systems, a successful write operation does not mean every reader sees the new result immediately. An API may have accepted the command and the primary database may have committed, yet a message has not been processed by a consumer, a read replica has not caught up, a cache has not been invalidated, or a search index has not updated. The interval between when a change is accepted and when its result appears across read components is the convergence delay of eventual consistency.

Testing asynchronous flows therefore requires defining clearly **when a result is considered observable**, querying the right data source, and waiting on a time-bounded condition. A test that simply sleeps for a fixed duration and reads again is typically unstable: it waits too long in fast environments yet still falls short under heavy CI or dependency load.

This article explains how to model eventual consistency, select observation points, design polling and timeouts, verify queues/consumers/replicas/caches/search indexes, ensure idempotency and traceability, and build tests that distinguish normal convergence delay from real defects.

## 1. What is eventual consistency?

Eventual consistency is a model in which replicas or read models of the same data may temporarily differ after an update, yet converge if no further updates occur and change propagation/application operations continue succeeding.

For example, a customer places an order:

1. The API receives the request and writes the order to the primary database.
2. The transaction commits successfully.
3. An `OrderCreated` event is emitted to the message broker.
4. A consumer receives the event and updates the read model for the order history page.
5. The search index ingests the new record.
6. The order list cache refreshes or expires.

Right after step 2, querying the primary database may show the order, while the history page or search results might not show it yet. This can be expected behavior if the contract permits convergence delay.

### 1.1. Eventual consistency does not mean waiting forever

An eventually consistent system must have convergence expectations. Those expectations can be expressed through:

- A business condition that must be reached.
- A maximum deadline for the processing flow.
- A watermark or version that the read model must pass.
- A terminal state such as `COMPLETED`, `REJECTED`, or `FAILED`.
- An SLO on convergence latency, often measured in percentiles.

If the result fails to appear before the deadline, tests must report a timeout or abnormal state with evidence. "It will probably show up eventually" is never a valid reason to wait indefinitely.

### 1.2. Distinguish consistency levels

| Model | Meaning | Testing Implication |
|---|---|---|
| Strong consistency | After a successful write, reads per contract see the new value. | Can assert immediately on the committed read path. |
| Read-after-write consistency | A client sees changes it just wrote itself. | Must keep the same session/token or read from a read-your-writes source. |
| Monotonic reads | A client never reverts to an older version after observing a newer one. | Verify within the same session and routing context. |
| Causal consistency | Causally related changes are observed in logical order. | Use causal tokens, versions, or sequences to verify ordering. |
| Eventual consistency | Replicas converge after a non-fixed delay. | Wait on a convergence condition with a deadline. |

Do not label every asynchronous system as eventual consistency. Some flows offer strong consistency on the primary database while having eventual consistency in the search index; others guarantee read-your-writes without guaranteeing all clients see changes simultaneously.

### 1.3. Establish the contract before writing tests

Before verifying, answer:

- At what moment is a write considered successful?
- Does the response confirm commit or merely request receipt?
- Which read paths are guaranteed to see changes?
- Which components are permitted delayed updates?
- Which intermediate states must be tracked?
- Where is the convergence deadline defined?
- When the deadline expires, what status or signal does the system emit?

When contracts are vague, tests easily invent stronger guarantees than the system commits to and produce false failures.

## 2. Distinguish accepted, committed, processed, and observable

An asynchronous flow typically has multiple success milestones. Distinguish them rather than using one generic status like "done."

### 2.1. Operation milestones

| Milestone | Meaning | Typical Evidence |
|---|---|---|
| Accepted | API or command handler received the request. | HTTP response, request ID, or operation ID. |
| Committed | Change in the primary data store committed. | Commit result, transaction ID, or record version. |
| Published | Event was accepted by the broker. | Broker acknowledgement, message ID. |
| Consumed | Consumer received the message. | Consumer logs, delivery metadata, offset. |
| Processed | Consumer processed and committed the outcome. | Consumer result, aggregate version, database commit. |
| Projected | Read model or search index updated. | Projection version, document version, watermark. |
| Observable | Client querying via designated read path sees results per contract. | Query/API response or business state. |

Milestones may occur closely in time yet remain distinct. Broker acknowledgement does not prove a consumer processed the message. Consumer receipt does not prove the database projection committed. Database commit does not prove caches were invalidated.

### 2.2. Interpret HTTP 202 and 201 properly

`HTTP 202 Accepted` generally means the request was accepted for processing, which has not yet finished. The API may return an operation ID and a URL to track status.

`HTTP 201 Created` indicates a resource was created per the endpoint contract, yet does not automatically guarantee every projection, replica, or search index has updated.

Tests must assert the exact meaning of the response. If an API returns 202, do not immediately expect the search endpoint to return the new item unless the contract explicitly mandates it.

### 2.3. Use operation IDs and resource versions

A well-designed asynchronous response typically provides one or more identifiers:

- Operation ID to track the request.
- Resource ID to read the business object.
- Correlation ID to connect steps within the same flow.
- Version/sequence to determine which changes have been applied.
- Status URL or event reference to query progress.

Tests should preserve these identifiers from the initial response. Avoid searching records by name or non-unique attributes, which can pick up results from another run.

## 3. Choose the right observation point

A test is meaningful only when reading from the exact source required by contract. One resource can have multiple read paths with different latencies.

### 3.1. Distinguish data sources and read models

Example:

~~~text
Command/API
    |
    v
Primary database
    |
    v
Outbox / event publisher
    |
    v
Message broker
    |
    v
Consumer
    |
    v
Read model / search index / cache
    |
    v
Query API / user interface
~~~

- The primary database is typically the authoritative store for writes.
- Read models are query-optimized structures that may update asynchronously.
- Search indexes are replicas serving full-text search that may lag behind consumers.
- Caches can retain stale values until invalidation or TTL expiration completes.
- UIs may maintain local state or separate polling.

Do not query the primary database to conclude the search endpoint has converged. Likewise, do not use the search endpoint to confirm a write transaction committed if the search index lags.

### 3.2. Define the observable condition

Observable conditions should describe the target business state, for example:

- Order has status `CONFIRMED` and version at least equal to the version just written.
- Projection contains the resource ID and new aggregate version.
- Search document returns the same revision as the command.
- Balance read model reflects the specific transaction ID.
- Operation status transitions to `COMPLETED` or `REJECTED`.
- Consumer offset has passed the target message and side effects have committed.

Avoid overly weak conditions like "HTTP status is 200" when the response only confirms request receipt. Avoid overly broad conditions like "record count increased by one" since other records can increment the count.

### 3.3. Observe by version rather than value alone

If the same value could have existed beforehand, checking the value alone does not prove the new write applied. Versions, sequences, event IDs, or update tokens distinguish updates.

For example, an account has status `ACTIVE` both before and after an operation. Asserting status `ACTIVE` does not prove the event processed. Check aggregate version, lastUpdated operation ID, or linked audit events instead.

## 4. Measuring convergence latency

Convergence latency is the elapsed time from a chosen start milestone until the observable condition holds. The start milestone must be defined consistently.

### 4.1. Choose the start milestone

Measurements can start from:

- When the API receives the command.
- When the transaction commits.
- When the broker confirms publish.
- When the consumer receives the message.
- When the projection starts processing.

Each measurement answers a different question. From publish acknowledgement to projection commit measures event processing latency; from HTTP response to UI visibility measures user-perceived latency.

### 4.2. Use a monotonic clock to measure duration

To measure elapsed time within one process, use a monotonic clock such as `System.nanoTime` or the runtime's monotonic clock instead of subtracting two wall-clock timestamps that may jump.

Wall clocks remain helpful for aligning logs across services, provided clocks are synchronized and clock skew bounds are understood. For cross-service tracing, prefer trace timestamps paired with correlation IDs and document clock reliability.

### 4.3. Measure distributions, not single runs

Asynchronous latency fluctuates with load, message size, batching, retries, and deployments. Track:

- Median / p50.
- p90 and p95.
- p99 or tail latency where appropriate.
- Maximum within the observation window.
- Timeout rate.
- Retry and dead-letter counts.
- Per-stage pipeline durations.

A single test run is insufficient to set SLOs. Use multi-run history and representative load to establish deadlines.

## 5. Conditional polling with a deadline

Polling repeatedly evaluates a condition until it passes or a deadline expires. It is a common technique for testing eventual consistency.

### 5.1. Why are fixed sleeps unstable?

Example:

~~~java
Thread.sleep(5000);
assertEquals("CONFIRMED", orderClient.get(orderId).status());
~~~

This approach has two problems:

- If the system converges in 100 ms, the test still wastes nearly 5 seconds.
- If the system needs 8 seconds under load, the test fails despite eventual correctness.

Fixed sleeps also hide what happened during the wait. When waiting is necessary, poll a meaningful condition with a deadline.

### 5.2. Poll with interval and timeout

A polling loop must:

1. Establish the overall deadline.
2. Read the right observation source.
3. Evaluate the business condition.
4. Separate transient errors from non-retryable errors.
5. Wait an appropriate interval before the next read.
6. On deadline expiration, fail with context and the last snapshot.

General Java example:

~~~java
long timeoutNanos = Duration.ofSeconds(20).toNanos();
long deadline = System.nanoTime() + timeoutNanos;
Duration interval = Duration.ofMillis(200);

OrderView lastSeen = null;

while (System.nanoTime() < deadline) {
    lastSeen = orderClient.get(orderId);

    if (lastSeen != null
            && lastSeen.version() >= expectedVersion
            && lastSeen.status() == OrderStatus.CONFIRMED) {
        return lastSeen;
    }

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        break;
    }

    long sleepNanos = Math.min(interval.toNanos(), remaining);
    TimeUnit.NANOSECONDS.sleep(sleepNanos);
}

throw new AssertionError(
    "Order did not become observable before deadline. Last state: " + lastSeen
);
~~~

This is an illustrative example. Real code must handle interruptions, transient network errors, response timeouts, and log metadata. Never swallow every exception indiscriminately, as auth or contract failures can get masked as generic timeouts.

### 5.3. Exponential backoff and jitter

When multiple tests poll concurrently, fixed intervals can create synchronized bursts of requests. Exponential backoff gradually increases wait intervals:

- Initially: short intervals.
- Subsequent attempts: increasing intervals.
- Capped at a maximum interval.
- Bounded random jitter added to spread requests out.

For example, wait intervals could step through 100 ms, 200 ms, 400 ms, 800 ms, capping at 1 second. These are illustrative numbers; tune parameters to actual latency and capacity.

Never let backoff overshoot the deadline. Always clamp wait time to remaining budget.

### 5.4. Polling must be safe and side-effect-free

Polled operations should be read-only. Never resend order-creation commands on every loop iteration. If a command must be retried due to a lost response, use an idempotency key and confirm the server handles duplicates per contract.

Polling must not generate load beyond system capacity. Use lightweight status endpoints, queries by resource ID, or dedicated observable conditions.

### 5.5. Error classification during polling

Transient errors such as certain network timeouts or not-yet-available data responses may be retried if permitted by contract. Do not blindly retry errors such as:

- 401/403 from bad credentials or permissions.
- 400 from invalid requests.
- 404 when the resource ID or endpoint is wrong.
- Schema/contract mismatches.
- Serialization errors.
- Terminal states `FAILED` or `REJECTED`.

Some APIs return 404 while a resource is not yet projected; retry 404 only if the contract defines it as a transient state. Otherwise treat 404 as an error.

## 6. Use an end-to-end deadline instead of additive timeouts

A flow may span several steps: awaiting broker, consumer, database projection, and search index. If each step sets its own 30-second timeout, total runtime can far exceed user or CI expectations.

### 6.1. Propagate remaining deadline

Set one overall deadline for the scenario. Each step receives the remaining time budget instead of starting an independent timeout.

~~~text
Scenario deadline: 30 seconds
  |
  +-- Wait for operation accepted: 2 seconds
  |
  +-- Wait for consumer projection: remaining budget
  |
  +-- Wait for search visibility: remaining budget
  |
  +-- Capture final evidence and cleanup
~~~

When an earlier step consumes most of the budget, subsequent steps see how little time remains. Once the deadline expires, stop polling and collect evidence.

### 6.2. Request timeout vs. condition timeout

Request timeout bounds a single API call. Condition timeout bounds the overall wait until a condition holds. Request timeout must be shorter than or aligned with the overall deadline so a single hung request does not blow the entire budget.

### 6.3. Cleanup still needs time

Do not spend the entire job deadline on polling. Reserve part of the budget to collect logs, traces, final state, and clean up. If a test times out and the process gets killed, root causes can be lost and resources left behind.

## 7. Controlling message broker and consumer flows

Message brokers typically handle asynchronous event delivery. Publish, delivery, processing, and acknowledgement are separate milestones.

### 7.1. Publish acknowledgement is not processing completion

A broker may confirm a message was received and persisted per durability policy. That does not prove a consumer processed it successfully.

Tests must specify their target:

- Testing producer emission: confirm the broker receives the event or use a test consumer.
- Testing consumer processing: confirm side effects committed.
- Testing end-to-end flow: confirm final state via read API or read model.
- Testing delivery guarantees: confirm behavior on redelivery, retry, or consumer restart.

### 7.2. Offsets and acknowledgements

For offset-based brokers, offsets track read position in a partition, yet whether the consumer commits offsets before or after side effects determines message loss or duplication risk.

For queue acknowledgements, acks should be sent per policy only after processing satisfies requirements. Acking too early followed by a consumer crash can drop the message permanently.

Integration tests should verify the transaction boundary between database updates and acknowledgements. Never assume broker and database share one distributed transaction unless the system explicitly implements one.

### 7.3. Consumer lag and watermarks

Consumer lag measures how far a consumer trails the latest partition offset. Zero lag does not always prove the read model is accurate, as a message could be processed while projection commit failed or another flow remains unfinished.

If the system exposes watermarks or processed offsets, combine them with final data conditions. Tests should know the partition, offset, and event ID of the message under observation.

### 7.4. Duplicate delivery and ordering

Many brokers provide at-least-once delivery under standard configurations, so consumers may receive messages multiple times. Ordering is typically guaranteed only within a scope such as a partition or session, not system-wide.

Tests must verify:

- Consumers handle duplicates safely.
- Idempotency keys or event IDs are used accurately.
- Older events do not overwrite newer versions.
- Event ordering is enforced per aggregate key where needed.
- Poison messages are retried or routed to DLQ per policy.
- Partitions are not polluted by other tests.

## 8. Transactional outbox, inbox, and idempotency

A frequent source of eventual consistency bugs is non-atomic coordination between database and broker. Applications might commit the database yet fail to publish the event, or publish successfully before rolling back the database transaction.

### 8.1. Transactional outbox

Transactional outbox writes business changes and an event record within the same database transaction. A separate publisher reads the outbox, sends messages to the broker, and marks them published.

~~~text
Application command
       |
       v
Database transaction
   |              |
   v              v
Business row    Outbox row
   |              |
   +---- COMMIT --+
                  |
                  v
             Outbox relay
                  |
                  v
             Message broker
                  |
                  v
               Consumer
~~~

This reduces the risk of committing database state while losing events. However, the relay may republish if it crashes after publishing yet before marking sent. Consumers still need idempotency.

### 8.2. Inbox or deduplication

Consumers can store processed event IDs in the same transaction as side effects. When receiving that event ID again, the consumer recognizes the duplicate and skips reapplying side effects.

Tests should simulate:

- Sending the same event twice.
- Consumer crashing after side effects yet before ack.
- Publisher retrying after a timeout without knowing whether the message was received.
- Two workers processing the same event nearly simultaneously.
- Old events arriving after new events.

Assert both final state and side-effect counts. Checking only successful responses can miss duplicate charges or duplicate notifications.

### 8.3. Idempotency keys for commands

If the API supports idempotency keys, use a unique key per scenario. Resending the same request with the same key must return a consistent result per contract without creating extra resources.

Do not reuse keys across test runs. Shared keys can cause tests to read stale cached results and produce false passes.

## 9. Read replicas and read-after-write consistency

Databases may write to a primary and read from replicas. Replicas typically lag behind the primary depending on replication mode and load.

### 9.1. Reading from primary or replica?

If an API commits to read-after-write, it may route subsequent reads to the primary or use a session token to wait until a replica catches up. If the API makes no such guarantee, clients may temporarily read stale data.

Tests must know which read endpoint is used. Do not inspect the primary and conclude replica-backed reads are already consistent.

### 9.2. Using replication positions or version tokens

Some databases expose replication positions, log sequence numbers, or equivalent tokens. After a write, the system can return a token; replica reads can wait until the replica surpasses that token.

When such mechanisms exist, tests should verify:

- Tokens are generated post-commit.
- Replicas apply changes at least up to the token.
- Read queries use the right replica/session.
- Timeouts when replicas lag behind are reported clearly.

Never compare tokens across different engines as if they share identical semantics.

### 9.3. Test eventual consistency and session consistency separately

Two distinct tests may be warranted:

- Read-your-writes test: the same client/session must observe updates per contract.
- Eventual convergence test: an eventual read path must observe updates before the deadline.

Separating these expectations isolates routing/session defects from convergence speed defects.

## 10. Cache invalidation and TTL

Caches are another read path that can hold stale values after database updates.

### 10.1. Common caching strategies

- Cache-aside: application checks cache, queries database on cache miss.
- Write-through: writes database and cache synchronously together.
- Write-behind: cache accepts writes first; database updates later.
- TTL: cache entries expire over time.
- Event-based invalidation: events instruct caches to evict or refresh keys.

Each strategy establishes a different contract for when fresh data appears.

### 10.2. Do not rely on long TTLs for vague tests

If a test verifies cache invalidation, define invalidation conditions, keys, versions, and deadlines. Never wait out a long TTL and conclude event invalidation works.

Use dedicated cache namespaces or key prefixes per test. Avoid flushing entire shared caches, which disrupts other tests or services.

### 10.3. Versioned cache keys

Some systems embed versions into cache keys or payloads. When a resource version increments, new reads bypass stale entries. Tests can verify keys/versions changed and responses return the current resource version.

When cache invalidation is asynchronous, track event IDs or invalidation watermarks to distinguish an unrefreshed cache from an uncommitted database write.

## 11. Search indexes and asynchronous read models

Search engines and projections typically update from event streams. They can lag behind databases and represent data differently.

### 11.1. Check document visibility

After resource creation, search indexes may need time to ingest, transform, and refresh segments. Tests should poll by document ID and check version or source event ID.

Search engines often have explicit refresh intervals or refresh policies. Do not assume indexed documents are immediately searchable.

### 11.2. Separate indexing from query semantics

A document present in the index yet absent from search results may stem from analyzers, tokenization, stemming, filters, or permissions. When investigating, split into two steps:

1. Verify the document is indexed at the expected version.
2. Verify query semantics return results per contract.

If tests only validate full-text queries, use data and analyzer configurations matching production targets.

### 11.3. Projection rebuilds and replays

During read model rebuilds, consumers may reprocess the entire event history. Tests should verify final projections match authoritative stores, handle duplicates, and maintain accurate versions. Store snapshot/replay offsets and projection revisions for reproducibility.

## 12. Event ordering, causality, and time

Asynchronous systems involve multiple clocks and processing orders. Timestamps are not always sufficient to determine which event is newer.

### 12.1. Distinguish types of time

- Event time: when the event occurred at the source.
- Ingestion time: when the broker or pipeline received the event.
- Processing time: when the consumer processed it.
- Commit time: when changes committed.
- Observation time: when the read path saw the result.

These timestamps can diverge due to networking, queueing, and clock skew. Document explicitly which timestamps measure latency.

### 12.2. Use sequence/version for ordering

When event order matters for the same aggregate, use aggregate version, sequence numbers, or broker partition ordering. Do not compare wall-clock timestamps alone, as clock skew or coarse precision can invert order.

Consumers should implement policies for stale, duplicate, and out-of-order events. Tests should deliberately exercise those cases.

### 12.3. Causal chains

A command may emit event A, event A triggers service B to emit event B, and then projection C updates. Use correlation IDs, causation IDs, trace IDs, and event IDs to link the chain. Tests can await the terminal condition, yet on timeout must reveal which step stalled.

## 13. Testing negative conditions and non-occurrence

Proving "a result never appeared" is harder than proving "a result appeared." An empty query right now does not prove an event won't arrive shortly later.

### 13.1. Do not assert absence too early

For example, a test sends an order cancellation request and immediately checks that no notification was sent. Notifications might fire a few hundred milliseconds later. One empty read does not prove the system abstained.

If the contract provides a deadline or terminal state, wait until the flow reaches terminal state and then verify forbidden side effects did not happen. When no terminal signal exists, define a meaningful observation window.

### 13.2. Distinguish absence from delayed visibility

Verify via:

- Operation transitioned to terminal state.
- Consumer processed past the relevant watermark.
- Event was rejected or routed to DLQ.
- Projection version surpassed the command's version.
- Authoritative store holds no record once processing finished.

Never treat arbitrary waits as absolute proof of absence.

### 13.3. Negative tests must inspect side effects too

A rejected command might create no order yet still record an audit event. Identify which side effects are forbidden and which are allowed. Tests must verify the exact contract rather than asserting the whole system emitted zero events.

## 14. Building stable asynchronous tests

Stable tests isolate data, use conditional polling, enforce deadlines, and collect intermediate states.

### 14.1. Create dedicated data per test run

Each scenario should have:

- Run ID and test ID.
- Unique resource ID or aggregate ID.
- Correlation ID.
- Unique idempotency key.
- Event ID or operation ID.
- Namespace/topic/partition when needed.

Do not share fixed emails, order numbers, or keys across pipelines when tests can run concurrently.

### 14.2. Wait on the right condition and source

Example test creating an order and awaiting projection:

~~~text
1. Generate unique order ID and correlation ID.
2. Submit command once with an idempotency key.
3. Capture operation ID and expected aggregate version.
4. Poll order status endpoint until terminal/expected state.
5. Poll read model until the expected version is visible.
6. Assert business fields and event linkage.
7. On timeout, capture trace, consumer state and last observed version.
8. Cleanup resources owned by this test.
~~~

Each step needs a sub-timeout inside the overall deadline. Never resend commands inside polling loops.

### 14.3. Use fake clocks and schedulers in unit tests

Unit tests for retry/backoff or timeout logic should not wait in real time unnecessarily. Inject clocks and schedulers so tests control time and verify retry counts.

However, fake clocks cannot verify real brokers, replicas, or caches. Keep separate integration tests for behaviors depending on external systems.

### 14.4. Test layering

| Layer | Dependencies | What to Verify |
|---|---|---|
| Unit | Fake broker, fake clock, in-memory projection. | Retry logic, state machines, timeouts, deduplication. |
| Component | One service and test database/broker. | Transactions, outbox, consumers, schemas. |
| Integration | Multiple services and real/container dependencies. | Event flows, read models, cache/index convergence. |
| End-to-end | Target-like environment. | User experience and convergence deadlines. |
| Resilience | Controlled fault injection. | Redelivery, restarts, lag, timeouts, recovery. |

You do not need the entire stack for every test. Pick the layer suited to the contract and risks.

## 15. Handling flaky tests and failure classification

Flaky tests typically surface when tests depend on timing, shared state, load, or uncontrolled execution order.

### 15.1. Common causes

- Fixed sleeps too short or too long.
- Polling endpoints backed by the wrong read path.
- Polling too frequently and adding load.
- Consumers or replicas not ready yet.
- Tests sharing resource IDs or idempotency keys.
- Unhandled duplicate or out-of-order events.
- Step deadlines adding up past the job deadline.
- Cleanup deleting data while consumers are still processing.
- Retries masking real errors or creating duplicate side effects.
- Clock skew causing tests to miscompare timestamps.

### 15.2. Classifying timeouts

When a deadline expires, do not record only "expected state not found." Record:

- Operation ID and correlation ID.
- Expected state/version.
- Last observed state/version.
- Read endpoint or source polled.
- Elapsed time and poll count.
- Consumer lag/offset or projection watermark if available.
- Most recent error and retry history.
- Related traces/logs.
- Cleanup state.

### 15.3. Distinguish normal slowness from processing failures

Classify outcomes:

- **Transient delay:** final condition met after delay within bounds.
- **Backlog:** queue lag growing, consumer still processing but slowly.
- **Stuck processing:** offset/watermark stops advancing.
- **Poison message:** one message repeatedly failing or entering DLQ.
- **Routing mismatch:** data present in primary store yet read path hits stale replica/cache.
- **Permanent failure:** operation at failed terminal state or contract violation.
- **Test setup failure:** dependencies, fixtures, or configuration unready.

Never raise timeouts automatically for every case. Backlogs can indicate capacity issues; stuck consumers need investigation; routing mismatches require reviewing consistency contracts.

### 15.4. Retries are diagnostic data only

If a test passes upon retry, still record the prior failed attempt. Final pass rates hide flakiness. Track first-attempt failure rate, retry counts, and per-attempt latencies.

## 16. Observability and evidence for eventual consistency flows

Tracking where a change sits in the pipeline requires linking data across services.

### 16.1. Metadata to collect

- Run ID, test ID, and attempt ID.
- Operation ID, resource ID, and aggregate version.
- Correlation ID, causation ID, trace ID, and span ID.
- Event ID, event type, and schema version.
- Broker topic/partition/offset or queue delivery ID.
- Consumer group, retry count, and DLQ reference.
- Appropriate database transaction/commit metadata.
- Projection version or watermark.
- Cache key version or invalidation event ID.
- Read endpoint and last observed value.
- Start/commit/processed/observed timestamps.

Never log tokens, passwords, or sensitive payloads. Redaction and retention must govern traces and event captures too.

### 16.2. Cross-service tracing

Traces link commands, publishing, consumption, and projections. If services start separate traces without context propagation, rely on correlation IDs or trace links for investigation.

On timeout, save trace links and note missing spans. A trace ending right after publish suggests the consumer never received the event; a trace with a consumer span lacking a projection commit points to a processing step failure.

### 16.3. Latency and backlog metrics

Track:

- Publish-to-consume latency.
- Consume-to-commit latency.
- Command-to-observable latency.
- Queue depth and consumer lag.
- Retry and DLQ rates.
- Projection freshness.
- Cache invalidation delay.
- Replica lag.
- Timeout and stale-read rates.

Define metrics with explicit start/end milestones. Never compare two latencies measured from different starting points.

## 17. Practical example: creating an order and awaiting order history update

Suppose the order creation API returns HTTP 202 with an operation ID. The primary database saves the order, an outbox relay publishes `OrderCreated`, and a consumer updates the order history projection and search index.

Tests should proceed as follows:

1. Generate unique customer ID, order ID, correlation ID, and idempotency key.
2. Submit the order creation command exactly once.
3. Verify the response is `Accepted` and store the operation ID.
4. Poll the operation endpoint until terminal state or committed processing state.
5. Poll the order history endpoint until the expected order ID and aggregate version appear.
6. Verify business fields such as amount, currency, and customer ID.
7. If testing search, wait separately for the search document to appear and check query semantics.
8. If the deadline expires, collect traces, event IDs, consumer lag, projection version, and last observed response.
9. Clean up the namespace after preserving required evidence.

Do not assume operation status `COMPLETED` guarantees the search index refreshed unless the contract commits to it. Two separate observable conditions and two sub-deadlines inside one overall scenario deadline may be required.

## 18. Operational workflow and checklist

### Before running

- [ ] Contract explicitly defines accepted, committed, processed, and observable.
- [ ] Read path to check is specified.
- [ ] Observable condition relies on specific resource ID/version/event ID.
- [ ] Overall deadline and request timeouts are defined.
- [ ] Polling has intervals/backoff and load limits.
- [ ] Unique run ID, correlation ID, and idempotency key are generated.
- [ ] Broker, consumer, replica, cache, and projection readiness are checked.
- [ ] Test data is isolated per run/worker.

### During execution

- [ ] Commands are sent strictly per idempotency policy.
- [ ] Polls are read-only and create no side effects.
- [ ] Polling uses a monotonic deadline.
- [ ] Retryable and non-retryable errors are distinguished.
- [ ] Read path and final observed version are recorded.
- [ ] Traces, event IDs, offsets/watermarks, and attempts are linked.
- [ ] Remaining deadline propagates across steps.

### After execution

- [ ] Test report distinguishes timeouts, terminal failures, and setup failures.
- [ ] Last observed state and intermediate evidence are saved.
- [ ] First-attempt failures and retry counts are recorded.
- [ ] Cleanup deletes only test-owned resources.
- [ ] Artifacts are redacted and comply with retention.
- [ ] Convergence latency is measured from accurate milestones.
- [ ] Differences across primary, replica, cache, and projection are documented.

## Conclusion

Controlling eventual consistency begins with defining the contract: when operations are accepted, committed, processed, and observable; which read paths may lag; and which conditions prove convergence. Tests must poll business conditions with deadlines, read from the right sources, avoid fixed sleeps, and never resend commands while waiting.

Across message brokers, replicas, caches, and search indexes, track versions, offsets, watermarks, and event lineage to pinpoint where changes sit. Idempotency, dedicated namespaces, correlation IDs, and traces handle duplicates, retries, and asynchronous errors. When reports retain final states, convergence durations, and per-stage evidence, teams can distinguish normal latency from processing defects, reduce flaky tests, and keep CI/CD results reproducible.