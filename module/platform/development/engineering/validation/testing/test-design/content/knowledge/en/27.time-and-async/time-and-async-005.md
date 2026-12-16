# Designing Oracles for Eventual Consistency

In distributed systems, a write operation may be accepted by one component before every reading component sees the updated data. Changes may propagate through message brokers, replication, cache invalidation, search indexes, or background workers. Therefore, immediately after a successful write, a read from a replica or projection may still return stale data for a period of time.

This is a common characteristic of **eventual consistency**. Assuming no new updates arrive and the system operates normally, related replicas or projections will converge to a state reflecting the accepted change. Testing this model is harder than testing synchronous systems because outputs cannot always be compared immediately against the latest state.

Test oracles must distinguish what is permitted during the convergence window from what must hold true once converged. If assertions are too strict, tests report false failures before data has time to propagate. If assertions are too loose or wait indefinitely, tests can mask lost events, out-of-order processing, or failure to ever converge.

This lesson guides designing eventual consistency oracles by identifying guarantees, source states, data versions, convergence windows, wait conditions, safety invariants, and traceable evidence. The focus is on building tests that tolerate valid propagation latency while catching violations of consistency commitments.

After this lesson, learners will be able to:

- Explain eventual consistency and distinguish it from stronger consistency guarantees.
- Identify which data is the source of truth versus a replica, cache, or projection.
- Translate consistency commitments into safety properties, liveness properties, and convergence conditions.
- Design oracles using versions, sequence numbers, watermarks, or causal tokens.
- Write bounded eventual assertions instead of fixed sleeps or infinite waits.
- Distinguish permissible stale data within a convergence window from faulty data past the committed deadline.
- Test multiple updates, duplicate handling, out-of-order delivery, retries, and lost events.
- Make asynchronous tests reproducible, diagnosable, and traceable.

## 1. What Is Eventual Consistency?

Eventual consistency is a model in which data replicas or reading components may temporarily observe different states, but given no new updates and sufficient processing time, they converge to a consistent state according to defined rules.

For example, when a user updates their profile address:

1. Profile service writes the new address to the primary database.
2. The transaction commits successfully.
3. An event is emitted to update the search index and cache.
4. API reads directly from the primary database return the new address.
5. The search index or cache may temporarily return the old address.
6. After the event is processed and the index updates, related read paths return the new address.

During this interval, two read paths returning different results is not necessarily a bug. However, if the index never updates, or still returns stale values after the committed deadline, the system has violated its guarantee.

### 1.1. Example Data Flow

```mermaid
flowchart LR
    C[Client] --> W[Write API]
    W --> DB[(Primary database)]
    DB -->|commit + event| B[Message broker]
    B --> P[Projection worker]
    P --> I[(Search index / read model)]
    C --> R[Read API]
    R --> I
    C --> S[Strong read API]
    S --> DB
```

Reads from the primary database can see changes right after commit, while reads from the search index see them only after the worker processes the event. The oracle must know which source the test is reading from.

### 1.2. "Eventually" Does Not Mean Arbitrary Waiting

Eventual consistency does not mean tests must accept infinite delay. Systems usually carry an operational commitment such as:

- Changes typically become visible within a few hundred milliseconds.
- 99% of updates are reflected within a specified duration.
- A projection must catch up to a watermark within a published processing deadline.
- A workflow must reach a terminal state within an SLA.

If a contract merely says "eventually" with no timing, state, or observability criteria, it is very hard to design an automated oracle with clear pass/fail outcomes. Clarify SLOs, timeouts, or convergence criteria with the system owner.

### 1.3. Eventual Consistency Does Not Mean Abandoning Correctness

Within the convergence window, some stale data may be allowed. Yet safety invariants must still hold. Examples:

- A payment transaction must not be charged twice merely because an event was redelivered.
- A record must never appear under another tenant.
- Data versions must never decrease if the contract promises monotonic reads.
- An older event must not overwrite newer state if the system promises versioned processing.

A good oracle separates **data freshness** from **data validity**.

## 2. Identify Consistency Guarantees Before Writing Oracles

Not all eventually consistent systems offer the same guarantees. Some only promise convergence; others guarantee reading back one's own writes within a session, causal ordering, or no version regression. Tests must match actual guarantees rather than assuming stronger behavior than contracted.

### 2.1. Common Guarantees

| Guarantee | Meaning | Testing Question |
|---|---|---|
| Eventual convergence | Related replicas eventually converge if no new updates occur | After the deadline, does the read model reflect the written version? |
| Read-your-writes | A writer can read back their own changes within the promised scope | After a write, does the same session/token see the written version? |
| Monotonic reads | A client never observes a version older than one already observed | After reading version 8, can a subsequent read return version 7? |
| Monotonic writes | Writes from the same client are applied in commit order | Could the second write be applied before the first write? |
| Causal consistency | If operation B causally depends on A, relevant readers never observe B before A | Can a dependent event/record appear before its source data? |
| Bounded staleness | Staleness or lag stays within a published limit | Does the read model catch up within allowed time or version lag? |

These guarantees may be implemented or combined in various ways. Never infer a specific guarantee solely from the label "eventual consistency."

### 2.2. Which Guarantees Are Required vs. Not Required?

Suppose a system only promises eventual convergence for a search index. A read immediately after an update may legitimately return stale data. If a test demands read-your-writes on the search API when the contract makes no such promise, the test enforces out-of-scope behavior.

Conversely, if an API returns a consistency token and documentation promises reads carrying that token see at least the written version, tests must verify that guarantee. Stale reads cannot be excused just because the system uses eventual consistency.

### 2.3. Mapping Guarantees per Read Path

| Read Path | Source | Promised Guarantee | Primary Oracle |
|---|---|---|---|
| `GET /profile/{id}` | Primary database | Read-your-writes after commit | Compare version and updated values |
| Search API | Search index | Eventual convergence within SLO | Poll until target version before deadline |
| Cache-backed API | Cache/replica | Bounded staleness per policy | Verify version lag or staleness duration |
| Analytics dashboard | Event projection | Convergence by watermark | Wait until watermark reaches target sequence |

A single system can provide different guarantees per endpoint. This inventory prevents applying one blanket assertion to every read path.

## 3. Identifying the Source of Truth and Read Models

Before comparing data, clarify which component is the authoritative source and which is a replica or projection.

### 3.1. Source of Truth

The source of truth is the authoritative owner of a piece of data or state. Examples:

- The primary database is the source of truth for order status.
- The payment provider is the external authority confirming charge results.
- The inventory service is the source of truth for stock counts.
- The search index is a projection optimized for search queries, not necessarily a source of truth.

There is not always one single source for the entire business domain. An order and a payment may belong to separate bounded contexts; identify data ownership field by field.

### 3.2. Replicas, Caches, and Projections

- **Replica:** a copy of data serving reads or redundancy.
- **Cache:** temporary storage reducing access cost, governed by its own TTL/invalidation policy.
- **Projection/read model:** data transformed from events or other sources to serve queries.
- **Search index:** an index structure updated asynchronously from source data.
- **Analytics view:** aggregated data updated via batch, stream, or micro-batch pipelines.

Each type has distinct update mechanisms and guarantees. A cache with a long TTL does not necessarily converge on the same timeline as an event-driven projection.

### 3.3. Do Not Compare Two Sources Without Clarifying Semantics

For example, the primary database stores `PAID`, while an analytics view updates `payment_status` only after consuming an event. Before the event is processed, the view may still show `PENDING`. Tests must know:

- Is the event emitted after commit or before commit?
- Within what timeframe does the analytics view commit to updating?
- Can watermarks or processing offsets be inspected?
- Can a retried event be applied more than once?

Without knowing these facts, asserting "both tables must match immediately" produces false failures.

## 4. Designing Oracles with Versions and Sequence Numbers

Comparing values alone is sometimes insufficient to know whether read data is newer than prior data. Versions, revisions, or sequence numbers establish progress.

### 4.1. Record Versions

Suppose a profile has:

```json
{
  "profileId": "P-100",
  "address": "12 Nguyen Hue",
  "version": 7
}
```

After updating to a new address, the source of truth returns version 8. The read-model oracle can require:

```text
observed.version >= targetVersion
AND observed.address == expectedAddress
```

Checking the version distinguishes a coincidental old value from an updated record. If versions increment per write, capture the target version returned by the write response or read it from the source of truth.

### 4.2. Sequence Numbers or Event Offsets

In event-driven systems, each event or partition may carry a sequence/offset. A projection is considered caught up when its watermark or processing offset reaches the target position.

Example:

- A write emits `OrderUpdated` at sequence 1042.
- The projection has currently processed up to sequence 1040.
- Once the watermark reaches at least 1042, the projection must reflect the corresponding change.

Do not compare offsets across different partitions as if they shared a global order. Identify sequence scope and watermark semantics.

### 4.3. Causal Tokens or Consistency Tokens

An API may return a token representing a completed write or minimum required data level. Clients attach that token to subsequent read requests so the system will not return data older than that causal point.

Tests must verify:

- A token is issued after a successful write.
- The token is passed properly to the read path.
- The read path honors the token per contract.
- Invalid, expired, or out-of-scope tokens are handled explicitly.
- A token for one resource is not used to prove convergence for an unrelated resource.

### 4.4. Values and Versions Must Be Checked Together

Checking only `version >= 8` is insufficient if the payload holds wrong values. Checking only that the address equals the new value is also insufficient if an older record happened to share that address. Whenever the contract permits, verify simultaneously:

- Correct resource ID.
- Version or sequence meets the required threshold.
- Business fields updated accurately.
- No related fields were lost or overwritten unintentionally.

## 5. Convergence Oracles: Safety and Liveness

A useful oracle separates two kinds of properties:

- **Safety property:** something bad must never happen at any time.
- **Liveness property:** something good must eventually happen while the system keeps operating.

Under eventual consistency, stale reads may be permitted temporarily, yet safety violations must still be caught. Liveness is typically checked via bounded convergence conditions per the contract.

### 5.1. Examples of Safety Properties

- Observed version never decreases if the API promises monotonic reads.
- Data is never leaked or mixed across two tenants.
- A payment is never recorded as succeeded twice for the same idempotency key.
- A projection never creates records referencing non-existent IDs if referential validity is required.
- Status never regresses from `PAID` to `PENDING` if that transition is forbidden.

### 5.2. Examples of Liveness Properties

- After a write commits without processing errors, the projection eventually reflects the target version.
- A successfully published event is eventually handled by its consumer.
- A cache is eventually invalidated or expired per policy.
- A workflow eventually reaches a terminal state or observable failure state.

### 5.3. Bounded Liveness

In automated tests, unbounded liveness cannot produce a pass/fail verdict. A grounded bound is needed:

```text
Within 5 seconds after write commit,
the read model must expose version >= targetVersion.
```

The 5-second limit is only an example. Actual limits should come from SLOs, SLAs, or environment contracts. If no limit exists, agree on an appropriate test threshold and explicitly note whether it is a test threshold or a product commitment.

## 6. Designing Bounded Eventual Assertions

An eventual assertion repeatedly reads and evaluates a condition until it holds or the deadline expires.

### 6.1. Basic Structure

```text
deadline = monotonic_now() + allowed_window

repeat:
    observed = read_from_target_projection()
    if oracle(observed):
        PASS
    if monotonic_now() >= deadline:
        FAIL with last_observed_state
    wait(next_poll_interval)
```

Key points:

- The deadline must be finite.
- Use a monotonic clock to measure duration, avoiding wall-clock jumps/adjustments.
- The oracle must check concrete conditions, not just "response succeeded."
- On timeout, capture the last observed state and diagnostic context.
- Do not swallow every exception; distinguish retryable transient errors from test bugs or contract violations.

### 6.2. Pseudocode Example of an Eventual Assertion

```javascript
async function eventually(assertCondition, readState, options) {
  const deadline = monotonicNow() + options.timeoutMs;
  let lastObserved;
  let lastError;

  while (monotonicNow() < deadline) {
    try {
      lastObserved = await readState();
      if (assertCondition(lastObserved)) {
        return lastObserved;
      }
      lastError = undefined;
    } catch (error) {
      if (!options.isRetryableReadError(error)) {
        throw error;
      }
      lastError = error;
    }

    await sleep(options.pollIntervalMs);
  }

  throw new Error(
    `Condition not met before deadline; last state=${serialize(lastObserved)}; ` +
    `last retryable error=${String(lastError)}`
  );
}
```

This is illustrative pseudocode, not a drop-in implementation for every framework. In production test helpers, ensure deadlines are checked after each read, individual reads cannot hang indefinitely, and cancellation/cleanup work properly.

### 6.3. Why Avoid Fixed Sleeps?

Tests like the following are poor practice:

```javascript
await sleep(5000);
const result = await readProjection();
expect(result.version).toBe(8);
```

If the projection updates in 100 ms, the test wastes nearly 5 seconds. If it updates in 5.1 seconds due to legitimate lag, the test fails anyway. Fixed sleeps neither prove convergence nor provide progress diagnostics.

Condition-based polling with a deadline finishes early upon success and fails with diagnostics upon expiration. You may use short fixed intervals or bounded backoff, but never drop the deadline.

### 6.4. Choosing Poll Intervals and Backoff

- Intervals that are too short generate unnecessary load on APIs and databases.
- Intervals that are too long slow tests down and detect convergence late.
- Exponential backoff lowers read volume but can increase detection latency.
- Jitter helps prevent synchronized polling storms across concurrent tests, though it makes schedules less reproducible.

Choose intervals based on read cost and expected latency. For deterministic tests, use fixed polling schedules; under heavy load, use capped backoff with clear attempt logging.

## 7. Time-Based Oracles and Freshness Windows

Not every test should demand fresh data immediately. Distinguish the freshness window (how long stale data is tolerated) from the convergence deadline.

### 7.1. Three Time Regions

Suppose the contract allows the read model to lag up to 3 seconds after write commit:

| Time Interval | Expectation |
|---|---|
| Before write commit | Updated data is not expected to appear |
| From commit until before the 3-second deadline | Stale data may be acceptable if permitted by guarantees |
| After deadline | Read model must reflect the target version; otherwise test fails |

This is bounded convergence. If an SLO is expressed as a percentile—such as 99% within 3 seconds—a single test cannot prove system-wide compliance. Load testing or representative sampling is needed to evaluate percentiles.

### 7.2. Defining the Start Timestamp

Where measurement begins matters greatly:

- Request sent from client.
- Server receives request.
- Database commit succeeds.
- Event is published.
- Consumer receives event.

If the commitment is "projection updates within 3 seconds after commit," do not start the clock when the client sends the request if request processing sits outside the SLO definition. Use the appropriate timestamp or observable milestone.

### 7.3. Clocks and Timezones

Measuring elapsed time should use a monotonic clock. Business timestamps or event times require explicit timezones and should not be used directly to measure timeouts if clocks can be adjusted. If tests use a fake clock, verify the component under test actually reads that clock; never assume a fake clock controls external schedulers or brokers.

## 8. Read-Your-Writes and Causal Consistency

Some systems allow clients to read data at least as fresh as their just-completed write. This is stronger than general eventual convergence.

### 8.1. Read-Your-Writes

Example:

1. Client updates a profile and receives version 12.
2. Client sends a read request using the same session or consistency token.
3. API must return at least version 12 with the updated fields.

Oracle:

```text
observed.profileId == targetProfileId
observed.version >= writeResponse.version
observed.address == expectedAddress
```

If a read API does not promise read-your-writes, tests must use the endpoint or token that carries that guarantee rather than enforcing it across every read path.

### 8.2. Monotonic Reads

If a client has already observed version 12, a subsequent read within the same guarantee scope must not return version 11. Tests should track the highest observed version and verify new reads never regress below it.

Do not enforce monotonic reads across separate clients or replicas unless the system promises a global guarantee. Session affinity or tokens may be required.

### 8.3. Causal Consistency

Suppose one operation creates an order, and a second operation adds a note to that order. Because the note causally depends on the order, the system must not let the note appear as if the order did not yet exist on causally consistent read paths.

Tests can:

- Create record A and obtain its version/event token.
- Perform operation B depending on A using the token or reference.
- Read the projection and verify the A-before-B relationship.
- Verify no state displays B while missing A if causal ordering is guaranteed.

## 9. Oracles for Projections, Caches, and Search Indexes

Different read models require oracles tailored to their update mechanisms.

### 9.1. Event-Driven Projections

Verify:

- Events have IDs and sequences/versions.
- Events are written or emitted after the source of truth commits.
- Consumers process events and update the projection.
- The projection watermark reaches the target sequence.
- Projected data matches mapped fields per specification.
- Duplicate events create no duplicate records if handlers must be idempotent.

### 9.2. Cache Invalidation

Verify:

- Cache returns stale data only within allowed limits.
- After invalidation or policy TTL, cache returns the new version.
- A cache miss read does not generate corrupt data.
- Cache keys include tenant/locale/role if those attributes alter responses.
- Failed invalidations are detected or have recovery mechanisms.

Do not force caches to update instantly when the contract allows a TTL. Conversely, if writes require synchronous invalidation, tests must verify that guarantee.

### 9.3. Search Indexes

A search test should use a test record with a unique identifier and a sufficiently specific query. After writing the record:

1. Save the ID and source version.
2. Poll the search API using a bounded condition.
3. Verify the document appears with the target version or fields.
4. Verify filters, tenant scoping, and permissions.
5. On update/delete, verify the document updates or disappears within the SLO.

For deletes, clarify tombstones, soft deletes, or index removal semantics. "Immediately not found" may not yet be the expected outcome while the index is still converging.

## 10. Handling Multiple Updates and Event Ordering

When the same resource is updated multiple times, the oracle must define the correct final state and ordering guarantees.

### 10.1. Two Consecutive Updates

Example:

1. Update address to A, receive version 5.
2. Update address to B, receive version 6.
3. The event for version 6 reaches the consumer before version 5.

If the system allows events to arrive out of order, the projection must prevent older versions from overwriting newer ones. The final oracle can require:

```text
projection.version >= 6
projection.address == "B"
```

Do not only verify that the projection differs from the initial address; that fails to catch version 5 overwriting version 6.

### 10.2. Duplicate Events

Brokers or consumers may deliver messages at least once. If the same event arrives multiple times, handlers must be idempotent or deduplicate by event ID.

Oracles can verify:

- Repeated event IDs do not create duplicate projection records.
- Counters or totals are not incremented twice.
- Final version remains accurate.
- Event processing status is recorded consistently.

### 10.3. Late Events

An older event arriving after a newer event must not cause the projection to roll back state if the contract requires versioned handling. Tests should intentionally reorder events via a broker test harness or consumer test double, then verify the final state and version.

## 11. Deletes, Tombstones, and Disappearing Data

Deleting data in eventually consistent systems is often trickier than updating it. A record may be marked deleted at the source while lingering in a replica or index until a tombstone is processed.

### 11.1. Delete Semantics to Distinguish

- Hard delete: record is removed from the source.
- Soft delete: record remains with a deleted flag or status.
- Tombstone: event/marker indicating deletion so replicas know to remove it.
- Retention: data is kept for a policy-defined duration.
- Search exclusion: document no longer appears in search results even though audit data remains.

### 11.2. Oracles for Deletes

After a delete commits:

- The source of truth reflects deletion per contract.
- Eventual read paths may still return the record during the freshness window if permitted.
- After the deadline, the record must no longer appear in committed projections.
- Tombstones or delete events are processed properly.
- An older update event arriving late does not unintentionally resurrect the record.

Tests must target specific IDs, check versions/tombstones, and poll until "no longer present" within the deadline. Never treat an empty search result from a broad query as proof that a specific record was deleted.

## 12. Designing Reproducible Asynchronous Tests

Eventual consistency tests become flaky when they rely on real wall-clock timing, shared data, or uncontrolled background schedules.

### 12.1. Use Unique IDs per Run

Create isolated resource IDs or test namespaces. This prevents one test from reading another test's data or a consumer from processing leftover events.

### 12.2. Record Correlation and Versions

Log:

- Test run ID.
- Resource/business ID.
- Request ID and correlation ID.
- Event ID or sequence.
- Source version and projection version.
- Commit timestamp and observation timestamp.
- Queried read endpoint, replica, or index.

This data reveals whether latency occurred at publish, queue, consumer, or read layers.

### 12.3. Avoid Arbitrary Sleeps

Use bounded eventual assertions with controlled poll intervals and logged final state. If the system offers reliable notifications or condition waits, use them to reduce polling, while still keeping a deadline.

### 12.4. Distinguish Retryable vs. Fatal Read Errors

For instance, a `404` response may be transient before a document is indexed; however, `401` or an invalid response schema should fail immediately. Classify errors per contract. Never catch all exceptions and poll until timeout, as that turns auth errors or test bugs into hard-to-diagnose timeouts.

### 12.5. Clean Up Data After Verifying Convergence

If fixtures are deleted immediately after a write, consumers may process the create event after the delete event and resurrect test data. Sequence cleanup properly or use expiring namespaces, waiting for delete convergence when needed before ending the test.

## 13. Detailed Example: Testing Profile Updates and Search Projections

Suppose a system has:

- `PATCH /profiles/{id}` writing to the primary database.
- Response returning `profileId` and `version`.
- A Search API reading from an asynchronously updated index.
- A test contract specifying the search index must reflect writes within at most 4 seconds in the test environment.

### 13.1. Preconditions

- Dedicated test profile with a unique ID.
- Test has permissions to update and search that profile.
- No other test modifies the same profile.
- Record initial version `v0`.
- Use the same tenant and filters across all reads.

### 13.2. Actions

1. Send `PATCH` changing `displayName` to `Test Profile 42`.
2. Verify response succeeds and capture target version `v1`.
3. Read primary to confirm the new value committed.
4. Poll the Search API by `profileId` until the document reaches at least version `v1` with the new name.
5. If 4 seconds elapse, record final response, index version, and correlation ID.

### 13.3. Oracle

**Partial oracle on write response:**

- Status matches contract.
- Correct `profileId`.
- `version` greater than initial version.

**Oracle on primary:**

- Profile exists.
- `displayName` equals the new value.
- Version equals `v1` or higher if another controlled valid update occurred.

**Eventual oracle on search:**

- Document has the right profile ID.
- Version reaches at least `v1`.
- `displayName` equals the new value.
- Condition holds before the 4-second deadline.

### 13.4. Error Cases

- Search API returns `401`: fail immediately, do not treat as stale read.
- Search API returns `404` before deadline: keep polling if the contract permits unindexed documents temporarily.
- Search API returns old version: keep polling within convergence window.
- Search API returns version `v1` with old name: inconsistent data; fail immediately if the contract requires atomic version and payload updates.
- Deadline expires with stale version: fail and preserve diagnostics.

## 14. Example Oracle for Balance Updates and Read-Your-Writes

Suppose an API writes account balance to primary and returns a version. A session-token read API promises read-your-writes.

Inputs:

- Account ID: `A-TEST-01`.
- Initial balance: 1,000,000.
- Record a credit transaction of 200,000.
- Write response returns version 31.

Oracle:

1. Write response includes a transaction ID and version 31.
2. Immediate read with the same consistency token must return version at least 31.
3. Balance read must equal 1,200,000 assuming no competing transactions.
4. Subsequent reads in the same session must not regress in version if monotonic reads are promised.
5. Resubmitting the same idempotency key does not add another 200,000.

This example combines read-your-writes, monotonic reads, and idempotency. Do not collapse them into one generic guarantee; each assertion protects a distinct rule.

## 15. Distinguishing Consistency Defects from Business Defects

When stale data is read, determine whether it is an allowed stale read inside the convergence window or an erroneous business state.

| Observation | Analysis |
|---|---|
| Version lower than target but within freshness window | Potentially permitted stale read; keep waiting per oracle |
| Version lower than target after deadline | Bounded convergence violation if test conditions held |
| Target version reached but field values wrong | Mapping bug, event payload error, or non-atomic projection update |
| Version decreases after reading higher version | Monotonic-reads violation if guarantee applies |
| Record appears in another tenant | Safety/security violation; unacceptable even within convergence window |
| Deleted record still appears before deadline | May be permitted depending on delete guarantee |
| Deleted record still appears after deadline | Convergence violation if endpoint promises updates |
| Event processed twice without changing projection | Likely correct idempotent behavior |
| Event processed twice and total added twice | Duplicate-handling/idempotency defect |

Oracles should evaluate timing, version, content, and safety properties together.

## 16. Measuring Convergence and Evaluating SLOs

A functional test normally verifies that a single write converges within a deadline. Evaluating convergence latency SLOs requires larger sample sizes and consistent measurement.

### 16.1. Useful Metrics

- **Time to convergence:** elapsed time from the defined start milestone until the read model reaches the target version.
- **Version lag:** difference between source version and projection version.
- **Event lag:** difference between emitted events/sequences and processed watermark.
- **Stale read rate:** fraction of reads returning stale data over a defined measurement period.
- **Convergence failure rate:** fraction of cases failing to converge by the deadline.
- **Duplicate application rate:** fraction of repeated events/requests causing duplicate business effects.

### 16.2. Measure Accurate Milestones

Capture timestamps across stages if the system supports it:

1. Write request received.
2. Database commit.
3. Event published.
4. Event consumed.
5. Projection committed.
6. Read model first observed at target version.

These milestones reveal where latency lives. Do not subtract timestamps from separate machines unless clocks are synchronized or correlation/clock semantics are clear.

### 16.3. Percentiles vs. Single Tests

If an SLO states 99% of events converge within 2 seconds, a single test timing out after 2 seconds cannot evaluate the system-wide SLO. You need representative sample sizes, realistic load, measurement windows, and percentile statistics. Functional tests may still use a test-specific pass/fail deadline, while distinguishing it from percentile commitments.

## 17. Designing Tests for Failure and Recovery

Eventual consistency often relies on queues, retries, and background workers. Test how the system recovers from failures as well.

### 17.1. Temporarily Unavailable Consumer

- Write source data and confirm commit.
- Pause the consumer or simulate broker unavailability.
- Verify the source remains accurate and the event remains recoverable.
- Restore the consumer.
- Poll the projection until target version.
- Verify no lost or duplicated effects.

### 17.2. Poison Messages or Invalid Payloads

- Identify retry and dead-letter policies.
- Verify one failing message does not block an entire partition indefinitely unless required by design.
- Verify the message transitions state or saves diagnostics.
- Check whether subsequent events continue processing per ordering semantics.
- Verify projection data is not left partially updated.

### 17.3. Event Replay

When replaying older events:

- Projection versions do not regress if handlers must guard versions.
- Repeated events do not double counters or transactions.
- Causal ordering is preserved per guarantees.
- Final state converges to the correct outcome.

## 18. Combining Eventual Oracles with Test Design Techniques

| Technique | How to Combine |
|---|---|
| Equivalence partitioning | Select source states, replica types, cache hits/misses, and event groups |
| Boundary value analysis | Test immediately before, at, and after freshness deadlines or version boundaries |
| Decision tables | Combine write results, consumer states, cache states, and retry policies |
| State transition | Track workflows from accepted to processed, failed, or compensated |
| Data-flow testing | Track versions/sequences from write through projection to read API |
| Stateful property-based testing | Generate write/update/delete/retry sequences and check invariants after every step |
| Metamorphic testing | Compare equivalent read paths or queries under the same snapshot |
| Risk-based testing | Prioritize payments, inventory, permissions, PII, and irreversible workflows |

For example, for inventory updates, generate sequences of increments/decrements, then inspect source versions and projection watermarks. The invariant "never oversell inventory" must hold at all times; eventual convergence applies only to projection read paths per confirmed guarantees.

## 19. Eventual Consistency Test Case Template

```markdown
## Test ID: EC-PROFILE-01

- Requirement/Guarantee ID:
- API/service:
- Source of truth:
- Read model/projection:
- Consistency guarantee:
- SLO/deadline:

### Preconditions
- Resource/test namespace:
- Initial state and version:
- Identity/tenant:
- Configuration/consumer state:

### Write operation
- Request and payload:
- Commit/acceptance evidence:
- Target version/sequence/token:

### Oracle
- Partial assertions on write response:
- Safety properties:
- Eventual condition on read model:
- Required version/watermark:
- Poll interval/backoff:
- Deadline and start time:
- Retryable vs fatal read errors:

### Evidence
- Request/correlation/event ID:
- Source version:
- Last observed projection version:
- Observation timestamps:
- Final payload and error:
- Cleanup/replay instructions:
```

## 20. Common Pitfalls

**Demanding fresh reads immediately across all replicas.** Only do this if the API commits to read-your-writes or equivalent strong consistency. Otherwise, verify within the convergence window.

**Waiting indefinitely.** Tests without deadlines can hang and mask lost-event bugs. Use bounded eventual assertions.

**Using fixed sleeps.** Sleeps waste time or remain too short. Poll on conditions with deadlines and diagnostics.

**Checking values while ignoring versions.** Values may match by coincidence or update out of order. Verify version/sequence alongside content when available.

**Failing to identify the source of truth.** Comparing two read models can yield wrong conclusions if they carry different semantics.

**Treating every stale read as a bug.** Stale data may be legal inside the freshness window. Verify guarantees and timing before asserting.

**Treating every stale read as valid.** Past the deadline or when safety properties break, stale state may be a defect. Do not use eventual consistency to excuse every discrepancy.

**Swallowing all exceptions while polling.** `401` errors, bad schemas, or test bugs are not stale reads. Only retry errors classified as transient by the contract.

**Neglecting duplicate or out-of-order events.** Projections can converge wrongly if older events overwrite newer ones or handlers are non-idempotent.

**Cleaning up too early.** Deleting fixtures before consumers finish can race and resurrect test data.

**Equating test deadlines with percentile SLOs.** A single test does not prove 99% or 99.9% of system traffic meets that latency.

## 21. Eventual Consistency Oracle Review Checklist

- Are write paths and read paths clearly identified?
- Are sources of truth distinguished from projections/replicas/caches?
- Is the exact guarantee eventual convergence, read-your-writes, monotonic reads, causal, or bounded staleness?
- Is that guarantee actually promised by the contract for this endpoint/session?
- Is a target version, sequence, watermark, or causal token defined?
- Does the oracle verify both version and required business fields?
- Are safety properties checked independently of convergence time?
- Is the deadline grounded in an SLO/contract or explicitly noted as a test threshold?
- Does timing start at the right semantic milestone?
- Does polling have clear deadlines, intervals/backoff, and error handling?
- Do timeouts record final state, version, and correlation IDs?
- Do tests distinguish retryable read errors from fatal errors?
- Are duplicates, out-of-order delivery, retries, and recovery tested where relevant?
- Does test data use isolated IDs unaffected by other tests?
- Does cleanup wait for necessary processing to avoid races?
- Are functional tests separated from load/percentile SLO evaluations?
- Are requirements, guarantees, test IDs, and evidence linked?

## 22. Self-Check Knowledge Questions

1. Why is a stale read immediately after a write not necessarily a bug?
2. How does eventual consistency differ from read-your-writes?
3. Why should an oracle check version alongside data values?
4. How do safety properties differ from liveness properties?
5. Why do eventual assertions need deadlines and a monotonic clock?
6. If a projection reaches the target version yet data fields are wrong, how should this be classified?
7. How do you distinguish a timeout caused by an unrun consumer from an authentication error on the read API?
8. Why can't a single test prove a 99% convergence-within-2-seconds SLO?

**Suggested Answers:**

1. Because changes may not have propagated to the replica or projection yet; stale reads may be permitted within the freshness window.
2. Eventual consistency only requires eventual convergence under conditions; read-your-writes requires clients to read at least their own changes within the guaranteed scope.
3. Version proves update level; values prove content accuracy. Either alone can miss bugs.
4. Safety describes what must never happen; liveness describes what must eventually happen, typically checked with a realistic deadline.
5. Deadlines ensure finite pass/fail outcomes; monotonic clocks measure elapsed time reliably even if system clocks adjust.
6. That is an inconsistent state between version and payload, likely a mapping defect or non-atomic projection update; do not consider it properly converged.
7. Classify errors per contract: `404` or unindexed states may be retried inside the window; `401`/`403` or invalid schemas must fail immediately.
8. Percentile SLOs are statistical metrics over a sample and load condition; a single run provides only one observation.

## 23. Key Takeaways for Designing Eventual Consistency Oracles

- Eventual consistency tolerates temporary staleness while requiring convergence under defined guarantees.
- Identify sources of truth, replicas, caches, and projections before comparing.
- Do not impose read-your-writes, monotonic reads, or causal consistency unless promised by the contract.
- Use versions, sequences, watermarks, or tokens to establish update progress.
- Separate safety properties from liveness properties; enforce safety invariants at all appropriate times.
- Eventual assertions must specify deadlines, concrete predicates, polling strategies, and timeout diagnostics.
- Use monotonic clocks to measure elapsed time; avoid fixed sleeps.
- Distinguish permitted stale reads inside the freshness window from stale states past the deadline.
- Test duplicates, out-of-order events, retries, deletes, and recovery per semantics.
- Record source version, observed version, request/event IDs, timestamps, and final state for traceability.
- Never use a single functional test to conclude system-wide percentile SLOs.
