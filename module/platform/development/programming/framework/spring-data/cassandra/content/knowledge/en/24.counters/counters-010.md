# Testing Repeated Requests, Network Errors, and Post-Recovery Counts

In **Spring Data Cassandra**, a counter can be updated through `CqlTemplate`, `CqlSession`, or a custom repository. The CQL statement `UPDATE ... SET clicks = clicks + 1` looks simple, yet a test calling it once and observing an increment of 1 **does not prove the system counts accurately in production**. Gateways can resend HTTP requests, consumers can redeliver messages, drivers can time out, coordinators can drop connections after applying mutations, or a replica can leave the cluster and rejoin later.

With **Apache Cassandra counters**, addition is a **delta** operation and is semantically **non-idempotent**: executing the same increment request twice can raise the count by two units. Conversely, skipping a request with an unknown outcome can leave the count lower than actual events. Accordingly, this lesson focuses on **testing repeated requests, network errors, and post-recovery counts**, distinguishing what each test tier actually proves and how to build reconciliation when accuracy matters.

This topic sits in the **Counters** chapter of the `SPRING_DATA_CASSANDRA` module, connecting directly to query-driven table design, partition keys, replication/consistency, hot-key performance, and trade-offs among repositories, `CassandraTemplate`, and `CqlTemplate`.

## 1. Define the Counting Contract Before Writing Tests

Two systems may both call a field "count", yet their correctness contracts can be completely different:

| Product | Counting Contract | Risk When Double-Incrementing or Dropping an Increment |
| --- | --- | --- |
| Informational view dashboard | Tolerates minor drift, can be refreshed | Acceptable if explicitly specified |
| Ad impression stats for billing | Every valid event must be billed accurately per policy | Never use counters as sole source of truth |
| Remaining seats or inventory | Must never go negative or oversell | Pure counters do not enforce invariants |
| Task execution counts | May require auditing event IDs and retries | Needs idempotency/ledger for investigation |
| Total orders per day | Recomputable from orders table or event log | Counter fits better as a reconcilable read model |

Before designing tests, document:

1. **Unit of counting:** one HTTP request, one user action, or one valid event with a unique ID?
2. **Duplicate identity:** are two deliveries with the same `event_id` two units or just one?
3. **Time boundaries:** which UTC day, hour, tenant, and entity determine the bucket?
4. **Convergence lag:** must counts appear immediately after writes, or is eventual reads acceptable?
5. **Failure policy:** are timeouts reported as failed, unknown, or retried automatically?
6. **Rebuildability:** is a canonical event/ledger stored to recompute exact totals?

Without answers to these questions, asserting `count == 10` does not prove the system satisfies business requirements.

## 2. Counter Table Model Used in the Tests

Suppose we need to count page visits by tenant, page, and UTC day:

```sql
CREATE TABLE clicks_by_tenant_page_day (
    tenant_id   text,
    page_id     uuid,
    click_day   date,
    clicks      counter,
    PRIMARY KEY ((tenant_id, page_id, click_day))
);
```

This is a **counter table**: `clicks` has type `counter`, and non-key columns cannot mix `counter` arbitrarily with regular scalar types. A partition is identified by the **full** `(tenant_id, page_id, click_day)` key.

Delta addition:

```sql
UPDATE clicks_by_tenant_page_day
SET clicks = clicks + ?
WHERE tenant_id = ?
  AND page_id = ?
  AND click_day = ?;
```

Read operation:

```sql
SELECT clicks
FROM clicks_by_tenant_page_day
WHERE tenant_id = ?
  AND page_id = ?
  AND click_day = ?;
```

Do not attempt to initialize counts with `INSERT ... clicks = 0` or `UPDATE ... SET clicks = 100`: the `counter` type has **additive/subtractive semantics** and does not support absolute assignments like `bigint`. An `UPDATE clicks = clicks + 1` initializes the count for a non-existent key.

Counters do not support TTL and LWT conditional updates the way regular columns do. To bound retention time, consider **buckets, key lifecycles, and cleanup plans**; to enforce non-negativity or conditions like `IF clicks >= 1`, use a different model.

### Isolate Test Data with Unique Keys

Never share a single `tenant_id/page_id/click_day` across concurrent tests. Each test should generate **unique keys**, such as tenant `test-<UUID>` and a random `page_id`. Tests must not assume `DELETE` on a counter followed by incrementing the same key immediately yields a clean slate: in-flight mutations, replication, tombstones, or delayed retries may still be active.

When testing against a real cluster, use a dedicated keyspace, appropriate RF/consistency, restricted permissions, and post-test cleanup after writers stop. Never use production tables as a playground for network faults.

## 3. Three Outcome States That Must Be Distinguished

A counter increment call can end in one of three observable states from the application side:

| Service-Side State | What Is Known | What **Cannot** Yet Be Claimed |
| --- | --- | --- |
| **Successful ACK** | Cassandra accepted the operation per consistency level and execution path | That the event occurred only once across the whole pipeline |
| **Confirmed pre-send failure** | Mutation was not sent along the observed attempt | That other producers did not send the same event |
| **Timeout / lost ACK / mid-flight disconnect** | Client received no definitive answer | Whether the mutation was unapplied or already applied once |

Specifically, **a timeout is an *unknown outcome***, never meaning the `UPDATE` definitely failed. If the application automatically repeats the increment, it can turn one click into two additions.

```mermaid
flowchart TD
    A["Event E, needs +1"] --> B["Send counter UPDATE"]
    B --> C{"What does client observe?"}
    C -->|ACK| D["Mutation met CL; record send result"]
    C -->|Definite pre-send failure| F["Mutation not sent"]
    C -->|Timeout or lost ACK| U["Unknown outcome"]
    U --> R{"Auto-retry same delta?"}
    R -->|Yes| O["Risk of double-counting if first attempt applied"]
    R -->|No| M["Risk of missing count if first attempt failed"]
    O --> X["Requires error budget contract or source-of-truth reconciliation"]
    M --> X
```

The goal of testing is not "turning unknown into true/false by guessing", but **verifying the service handles unknown outcomes per defined policy**.

## 4. Mandatory Test Scenario Matrix

| ID | Scenario | Method | Observation Criteria |
| --- | --- | --- | --- |
| C01 | One successful increment | Integration test with Cassandra | Total rises by 1 after ACK and proper read |
| C02 | Two distinct events, two increments | Sequential/concurrent test | Total reflects both applied deltas |
| C03 | **Same request** sent twice | Call writer twice with same external event ID | Raw counter can increase **twice** |
| C04 | Definite failure before sending | Fault in adapter before `execute` | No mutation emitted; proper error state |
| C05 | Server applied, client lost ACK | Fault after successful `execute`, before returning response | Service sees error yet total already incremented |
| C06 | Mid-flight timeout, outcome unknown | Transport/fault proxy or controlled scenario | Never equate timeout with `[applied]=false` |
| C07 | Gateway/consumer retry after timeout | Test retry policies and message redelivery | Over/undercount warnings logged; no exactly-once claim |
| C08 | Two concurrent writers on same key | Multiple ACKed requests in stable environment | No read-set lost updates; measure p95/p99 |
| C09 | One replica goes offline and returns | Multi-RF cluster, controlled fault injection | Observe CL, timeouts, and post-convergence values |
| C10 | Service restarts with unACKed messages | Restart consumer around checkpoints | Never claim zero duplicates/losses without proof |
| C11 | Recovery from event ledger | Aggregate unique events and stable checkpoints | Rebuilt snapshot matches source of truth |
| C12 | Day/bucket rollover | UTC boundaries and late-arriving messages | Events land in the right day, not wrong partitions |

This is a **multi-tier matrix**; not every scenario can be genuinely tested on a single-node Cassandra container. C03/C04/C05 can be verified rapidly in an integration/unit harness. C09 requires a multi-replica cluster; C10/C11 require real consumers, message stores, and checkpoint policies.

## 5. Java Driver 4: Building an Explicitly Non-Idempotent Writer

In a Spring Boot app, `CqlSession` is managed across the application lifecycle, while `PreparedStatement` should be prepared once per query shape.

```java
import java.time.LocalDate;
import java.util.OptionalLong;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class ClickCounterGateway {
    private final CqlSession session;
    private final PreparedStatement increment;
    private final PreparedStatement read;

    public record Key(String tenantId, UUID pageId, LocalDate day) {}

    public ClickCounterGateway(CqlSession session) {
        this.session = session;
        this.increment = session.prepare(
            "UPDATE clicks_by_tenant_page_day " +
            "SET clicks = clicks + ? " +
            "WHERE tenant_id = ? AND page_id = ? AND click_day = ?");
        this.read = session.prepare(
            "SELECT clicks FROM clicks_by_tenant_page_day " +
            "WHERE tenant_id = ? AND page_id = ? AND click_day = ?");
    }

    public void increment(Key key, long delta) {
        validate(key);
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be greater than 0");
        }

        BoundStatement statement = increment.bind(
                delta, key.tenantId(), key.pageId(), key.day())
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setIdempotent(false);

        session.execute(statement);
    }

    public OptionalLong read(Key key) {
        validate(key);
        BoundStatement statement = read.bind(
                key.tenantId(), key.pageId(), key.day())
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        Row row = session.execute(statement).one();
        return row == null || row.isNull("clicks")
                ? OptionalLong.empty()
                : OptionalLong.of(row.getLong("clicks"));
    }

    private static void validate(Key key) {
        if (key == null || key.tenantId() == null
                || key.tenantId().isBlank()
                || key.pageId() == null || key.day() == null) {
            throw new IllegalArgumentException("Missing primary key");
        }
    }
}
```

The example uses `LOCAL_QUORUM` to show how CL is configured, **not recommending a universal default for every cluster**. To run it, the test keyspace must have matching replicas and topology; if the test environment has a single Cassandra node with RF=1, adjust consistency for the fixture accordingly.

`setIdempotent(false)` is a crucial signal to Java Driver retry/speculative execution mechanisms: the driver must not treat counter mutations as safe to repeat. **It does not stop duplicate submissions from gateways, HTTP clients, message brokers, or application code itself.** Therefore, tests must cover layers outside the driver.

Likewise, reusing a `PreparedStatement` does not deduplicate two `BoundStatement` calls carrying identical data. Prepared statements avoid re-preparing query shapes; **they do not grant exactly-once**.

## 6. JUnit 5: Testing Single Requests and Repeated Requests

Example integration test using the Spring Boot test context session:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ClickCounterContractIT {

    @Autowired
    private CqlSession session;

    private ClickCounterGateway.Key newKey() {
        return new ClickCounterGateway.Key(
                "test-" + UUID.randomUUID(),
                UUID.randomUUID(),
                LocalDate.of(2026, 11, 25));
    }

    @Test
    void oneAcceptedIncrementAddsOne() {
        ClickCounterGateway gateway = new ClickCounterGateway(session);
        var key = newKey();

        gateway.increment(key, 1);

        assertEquals(1L, gateway.read(key).orElseThrow());
    }

    @Test
    void duplicateDeliveryIsTwoCounterMutations() {
        ClickCounterGateway gateway = new ClickCounterGateway(session);
        var key = newKey();

        // Two mutation deliveries on the same primary key.
        gateway.increment(key, 1);
        gateway.increment(key, 1);

        assertEquals(2L, gateway.read(key).orElseThrow());
    }
}
```

This example **requires a test project with a configured Spring context/`CqlSession` and test schema table**. Each test uses its own key, independent of leftover values from prior tests. Never run tests verbatim against a production keyspace. In a stable cluster without faults or unintended retries, assertions reflect the delta nature of counters.

The second test **intentionally expects 2, not 1**: it demonstrates that two separate counter mutations are not automatically deduplicated by Cassandra just because their payloads match. If the real API requires counting the same `event_id` only once, enforce that contract at a higher layer and verify it with a dedicated test suite.

## 7. Testing Lost ACKs Without Breaking a Real Network

Real network faults are not always reproducible at the exact moment needed. A **fault adapter** creates deterministic scenarios: the write succeeded, yet the caller failed to receive the result.

```java
import static org.junit.jupiter.api.Assertions.*;
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

final class SimulatedAckLoss extends RuntimeException {}

@SpringBootTest
final class CounterAckLossTest {
    @Autowired
    private CqlSession session;

    void applyThenDropAck(ClickCounterGateway gateway,
                          ClickCounterGateway.Key key) {
        gateway.increment(key, 1);  // Already received ACK from Cassandra.
        throw new SimulatedAckLoss(); // Simulate ACK lost before reaching service caller.
    }

    @Test
    void callerCannotInferFailureFromLostAck() {
        var gateway = new ClickCounterGateway(session);
        var key = new ClickCounterGateway.Key(
                "test-ack-loss", java.util.UUID.randomUUID(),
                java.time.LocalDate.of(2026, 11, 25));

        assertThrows(SimulatedAckLoss.class,
                () -> applyThenDropAck(gateway, key));

        assertEquals(1L, gateway.read(key).orElseThrow());
    }
}
```

The code above is an **integration test simulating lost ACKs at the caller boundary**, using `CqlSession` from the Spring test context; to run, the fixture needs a connection to test Cassandra with the declared CQL table present. The key verification is that **from the caller's view an exception occurred, yet underneath the counter already incremented**.

Separate two distinct situations:

- **Pre-send fault:** wrapper rejects before calling `gateway.increment` -> no mutation from that wrapper.
- **Post-apply fault:** wrapper runs `increment` before throwing -> counter incremented even though caller reported failure.

Never use this test to claim "we simulated a Cassandra read timeout or Java Driver network partition". It only **reproduces ambiguity at the call boundary**. To test real network faults, use appropriate proxies/fault injection and a dedicated test cluster.

## 8. Testing Retry Policies and `idempotent=false`

Counter mutations are non-idempotent, so at least three places require retry audits:

| Layer | Example Source of Repeated Requests | What Tests Must Verify |
| --- | --- | --- |
| Java Driver | Retry policy, speculative execution on timeout/slowness | Counter statement marked non-idempotent; verify policy for exact driver version |
| Service/HTTP gateway | Client times out and re-calls endpoint | Does the same intent emit two increments? |
| Message broker/consumer | Redelivery after consumer restart, lost checkpoint/ACK | Is an old event ID added again? |

A service can configure `setIdempotent(false)` properly while **the API gateway still sends the same HTTP request twice**, or the consumer reprocesses the message after a restart. Thus, checking the option on `BoundStatement` alone **is not enough**.

### Anti-Pattern Example

```java
try {
    counterGateway.increment(key, 1);
} catch (RuntimeException timeoutOrNetworkError) {
    // DANGEROUS: unknown whether the first attempt already applied.
    counterGateway.increment(key, 1);
}
```

Even when the retry finally returns an ACK, the total may have increased **twice**. A better policy distinguishes **confirmed pre-send disconnects**, **non-retryable syntax errors**, and **unknown outcomes**. For unknown outcomes, depending on contract, the service can return a pending-reconciliation status, store events for workflow processing, or accept bounded statistical drift.

### Testing the Same `event_id` at the Business Layer

Suppose the API receives `event_id=E-123`. Tests should send **this exact event twice** and observe all of:

1. How many times the counter gateway method was invoked.
2. How the request/event ID state was recorded in the application layer.
3. The response returned on the resent call.
4. The final count.

If the requirement is **counting each valid event once**, the test only passes when the entire workflow achieves that; never conclude from a single counter `UPDATE` that Cassandra provides exactly-once.

## 9. Concurrency Testing: Two Writers and Hot Keys

On a regular table holding `clicks bigint`, `SELECT current` then `UPDATE SET clicks=current+1` loses updates when two writers read the same value. With counters, two `clicks = clicks + 1` mutations apply independently by semantics.

An error-free network test can:

1. Create a fresh key.
2. Have 20–100 independent tasks each issue **one** increment.
3. Wait for all requests to complete and inspect exceptions.
4. Read at the chosen CL and compare the total against ACKed mutations.
5. Record p50/p95/p99 and concurrent in-flight requests on the same key.

**Never use this concurrency test to prove exactly-once under retries.** Passing results under stable network conditions only prove delta accumulation when distinct operations complete cleanly. If timeouts/connection resets occur, classify uncertain requests as **unknown** rather than forcing expected counts to match spawned task counts.

```text
Out of 100 issued requests:
  92 received ACK, 5 definite pre-send failures, 3 unknown timeouts.

Never assume the final total must be exactly 92
or must be exactly 95.

Investigate the three unknown requests and any other retries in the pipeline.
```

In multi-replica setups, concurrency tests are also shaped by consistency level, coordinator choice, latency, and topology. Running a load test on a single-node cluster does not reflect contention/failover on an RF=3 cluster.

## 10. Testing Real Network Faults: Never Confuse Single-Node with Multi-Replica Clusters

To verify coordinator/replica scenarios, you need a **multi-node Cassandra environment** with properly configured replication factors and local datacenters. Never induce faults by shutting down production nodes.

An illustrative scenario with RF=3 in one DC:

```mermaid
sequenceDiagram
    participant App as Spring Service
    participant C as Coordinator
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3
    App->>C: Counter UPDATE +1, CL LOCAL_QUORUM
    C->>R1: Coordinate mutation
    C->>R2: Coordinate mutation
    Note over R3: Slow or temporarily disconnected
    R1-->>C: Response
    R2-->>C: Response
    C--xApp: Response lost
    Note over App: Timeout, outcome unknown
    Note over R1,R3: On recovery, monitor convergence and read results
```

The diagram only shows a **plausible network/ACK scenario**, not the exact internal counter algorithm or step count across every Cassandra version. Counters follow specialized execution paths, and you must not assume every increment broadcasts an identical mutation to all three replicas upfront.

### Valuable Tests to Run

- **Brief disconnect of one replica:** observe updates/reads under `LOCAL_ONE`, `LOCAL_QUORUM`, and real config; never assume every CL has identical latency.
- **Coordinator disconnects from client after operation begins:** catch unknown outcomes; never assume the request did not apply.
- **Service loses connectivity to local DC:** observe routing/failover policies; never silently change local datacenter and assume identical outcomes.
- **Replica recovers after downtime:** observe counts, repair, and convergence time; verify historical data is not misread due to bucket/tenant changes.
- **Consumer restarts mid-checkpoint:** verify the same event can be redelivered and test application-layer dedup policies.

For each run, capture **timestamps, request IDs, event IDs, counter keys, CLs, returned errors, actual send counts, and before/after values**, without logging personal data or sensitive bind values indiscriminately.

## 11. After Recovery, Where Does the "True" Number Come From?

A critical question: if a counter operation times out and the cluster later stabilizes, how do we know the current total is right?

**You cannot deduce the unique event count from the counter value alone.** Counters store mutation-added totals; they do not retain `event_id` lists, business sources, or whether a delta was a duplicate replay.

Example:

| Actual History | Final Counter Value | Unique Event Count |
| --- | ---: | ---: |
| E1, E2, E3, each added once | 3 | 3 |
| E1 added twice, E2 added once | 3 | 2 |
| E1, E2, E3, E4; one event unapplied | 3 | 4 |

**The same value 3 does not prove the same reality.** A post-recovery `LOCAL_QUORUM` read only returns the value observed via a read path satisfying that replica threshold; it cannot reconstruct lost event IDs or remove a double-counted event without external metadata.

Therefore, distinguish:

- **Replica convergence:** counter replicas synchronize/reconcile under Cassandra's mechanism.
- **Business correctness:** the count equals valid, unique events within the specified time window.

Repair and consistency address the first tier; an **event-identified source of truth** and reconciliation workflow evaluate the second tier.

## 12. Event Ledger, Deduplication, and the Gap Between Two Operations

For critical metrics, store accepted events in a table/stream with stable `event_id`s:

```sql
CREATE TABLE accepted_click_by_id (
    tenant_id   text,
    event_id    uuid,
    page_id     uuid,
    click_day   date,
    accepted_at timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
```

The application receives an event and attempts:

```sql
INSERT INTO accepted_click_by_id
    (tenant_id, event_id, page_id, click_day, accepted_at)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
```

When `[applied]=false`, the ledger recognizes an event with the same canonical ID already exists; compare stored payload/identity too so **same event ID with differing content** is caught. In production, partitioning by `(tenant_id,event_id)` is one illustrative option for ID lookups; evaluate partition counts, load, and query patterns.

**Critical trap:** these two operations **are not one atomic transaction**:

```text
Step A: INSERT event E IF NOT EXISTS into ledger -> applied
Step B: UPDATE counter = counter + 1             -> outcome unknown
```

If the service crashes between A and B, the event sits in the ledger while the counter may not have incremented. If the counter incremented yet the consumer checkpoint was not persisted, the same event can be reprocessed. Thus, merely putting `IF NOT EXISTS` before an increment **does not create a cross-table exactly-once guarantee**.

### Testing Transaction Gaps

Design fault injection at four points:

1. Before writing the ledger.
2. After ledger applied, before counter update.
3. After counter update applied, before checkpointing.
4. After checkpointing, before returning client response.

At each point, restart the service and verify whether events were lost, counters double-counted, or states left ambiguous. Tests must validate **recovery behavior**, not merely a single ACK.

## 13. Safe Repeatable Reconciliation Strategy

If exact counts are core, a more verifiable pattern is **treating the valid event ledger/stream as source of truth**, while the counter acts as a fast read projection. When rebuilding:

1. Establish a stable **checkpoint/watermark** on the event stream to identify the closed event set.
2. Filter invalid events and **deduplicate by event ID** using clear business rules.
3. Compute the exact sum for `(tenant_id,page_id,click_day)`.
4. Write the **absolute value** to a **`bigint` snapshot table**, never using counters to "SET the total".
5. Publish the snapshot/checkpoint after a successful write; if writers compete, use versioning/conditional writes so old snapshots never overwrite newer ones.
6. Compare snapshots against existing counters, record drift, and decide display/alert behavior per SLA.

Illustrative snapshot table:

```sql
CREATE TABLE click_total_snapshot_by_day (
    tenant_id         text,
    page_id           uuid,
    click_day         date,
    total_clicks      bigint,
    source_checkpoint text,
    generation        uuid,
    PRIMARY KEY ((tenant_id, page_id, click_day))
);
```

`total_clicks bigint` is an **absolute value**, suited for a finalized aggregation. `generation` or version supports controlled snapshot publication, though it only guards against concurrency if the service uses **conditional updates / proper publishing flows**; a column named `generation` does not create CAS by itself.

**Never try to patch counters with `delta = expectedTotal - observedCounter` and retry until "it looks right".** Counters may still receive writes, reads may still be converging, and repair deltas themselves are non-idempotent on timeouts. Results can oscillate or drift further. When replacing a projection, use **versioned snapshots** or create a **new generation/bucket**, stopping old writers and switching readers safely.

### Post-Recovery Reconciliation Matrix

| Observed Counter | Deduplicated Event Total | Initial Analysis |
| ---: | ---: | --- |
| 100 | 100 | Matches at chosen checkpoint; still verify event source completeness |
| 103 | 100 | Possible duplicate increments, events outside watermark, or wrong bucket |
| 97 | 100 | Possible missed increments, writer errors, or unprojected events |
| Unreadable | 100 | Query/cluster outage; never infer count = 0 |
| 100 | No trusted ledger | Unique event count cannot be proven |

Never compare a **live real-time counter** against an old checkpoint snapshot without aligning scopes; the difference may simply reflect two different measurement times.

## 14. Testing Service Recovery and Message Consumer Replays

For a consumer on a broker with redelivery, recovery tests must control the exact crash point:

```text
Event E is delivered by broker to consumer.

Case A: crash before Cassandra write
  -> after restart, broker can redeliver E.

Case B: counter incremented successfully, crash before broker ACK
  -> after restart, E can be redelivered; double-counts on blind replay.

Case C: ledger write succeeded, crash before counter increment
  -> replay sees E already exists; skipping E entirely undercounts counter.

Case D: snapshot/checkpoint already published
  -> retries must not let an old snapshot overwrite a newer generation.
```

Write assertions on **event IDs, checkpoints, emitted mutations, and rebuilt figures**, not merely on the counter value. If the product accepts approximate stats, tests can verify drift bounds and alerting; if strict exactness is needed, build an architecture supporting deterministic recovery from trusted events.

Tests must also cover **late messages or event-times just before UTC midnight**. If the service computes `click_day = LocalDate.now()` at replay time instead of the event's business date, an old event gets added to **today's partition**, while yesterday's total remains unfixed by retries.

## 15. Observing Replicas After a Node Returns

When a Cassandra node rejoins the cluster, evaluate:

- Does the node belong to the right **datacenter, rack, and token ranges** of the tested keyspace?
- Do test partitions have the expected replica count per replication factor?
- Did the system complete version-appropriate recovery/repair steps?
- Do counter reads at configured consistency levels return expected values once state stabilizes?
- Did any timeouts, unavailable errors, retries, or abnormal coordinator routing happen during recovery?
- Did an event replay re-run a counter mutation?

**Never treat a single successful `SELECT` as proof the whole cluster is repaired**, nor blame replicas automatically when counters diverge from ledgers. Drift can stem from duplicate deliveries, missing events, wrong buckets, or mismatched snapshot checkpoints.

In particular, never run fault injection on production clusters merely to observe node-loss impacts. Use multi-replica test clusters, controlled proxies, proper logs/metrics, and approved node runbooks.

## 16. Tracking Outcomes with Actionable Metrics

| Metric Group | Examples | Purpose |
| --- | --- | --- |
| API/consumer | Received events, duplicate event IDs, retries/redeliveries | Detect duplicate senders |
| Counter writer | Increment ACKs, timeouts, unavailable, pre-send errors | Separate known outcomes from unknown outcomes |
| Driver | Idempotence flag, retry policy, speculative execution, latency | Prevent unintended repeated execution |
| Cassandra | Read/write p95/p99, replica health, coordinator load | Identify hot keys/cluster incidents |
| Reconciliation | Ledger unique total, snapshot total, counter value, checkpoint | Measure drift with verifiable baselines |
| Recovery | Node downtime, repair coverage, consumer lag, checkpoint age | Verify whether the system truly caught up |

Correlate metrics with `request_id`/`event_id` and loggable key identifiers, while keeping PII and sensitive values out of metric labels. High-cardinality labels also overload monitoring; use sampled traces and tenant/stream rollups where appropriate.

A dashboard showing only **rising counter values** without `duplicate_rate`, `unknown_outcome_rate`, or `reconciliation_lag` will fail to catch drift before customers report it.

## 17. Common Mistakes

| Mistake | Why It Is Dangerous | Better Approach |
| --- | --- | --- |
| Sending `UPDATE += 1` twice and expecting count +1 | Counters do not deduplicate by event | Test duplicate deliveries; dedup/ledger at right layer |
| Timeout -> immediately retry counter update | First attempt may already have applied | Preserve unknown outcomes; controlled retry policy |
| Assuming `setIdempotent(false)` blocks all retries | Gateways, HTTP clients, and brokers can still retry | Audit entire pipeline, not just driver |
| Testing single-node and claiming RF>1 resilience | Misses RF>1 fault behavior | Multi-replica cluster / fault proxy |
| Using `SELECT` after timeout to judge which increment ran | Counters lack event IDs | Use event ledger/idempotency and reconciliation |
| Treating ledger `IF NOT EXISTS` + counter update as atomic | Crash window exists between both tables | Snapshot/reconciliation workflow |
| Seeing post-recovery drift -> adding repair delta immediately | Repair deltas are non-idempotent; writers still running | Rebuild absolute snapshot or new generation |
| Asserting only count without counting emitted mutations | Cannot tell which layer double-incremented | Instrument request ID/event ID and retries |
| Computing day bucket from replay time | Late events land in wrong day | Compute buckets from standardized event-time/contract |
| Deleting counter and reusing same key for next test | Late mutations can still add back | Use fresh primary key/generation per test |
| Using counters for hard quotas/money | No LWT `IF clicks >= 1` | Ledger, reservations, or versioned state |

## 18. Pre-Deployment Testing Checklist

1. **Business contract:** events distinguished from requests, with defined accuracy and convergence lag.
2. **Isolated test data:** unique tenant/page/day per test; never reset via `DELETE` and immediately reuse the key.
3. **Proper CQL:** counters incremented via `UPDATE += delta`, never set absolutely or using TTL/LWT on counters.
4. **Explicit idempotency:** increments carry `setIdempotent(false)`; retry/speculative settings verified.
5. **Duplicate tests:** same event sent twice via HTTP and broker, observing actual emitted mutations.
6. **Pre-write and post-write faults:** distinguish guaranteed unsent requests from lost ACKs after apply.
7. **Unknown outcomes:** never equate timeouts with "unapplied"; never blind-retry.
8. **Concurrency:** measure multiple writers sharing keys and p95/p99, separating steady-state from chaos.
9. **Replica recovery:** test CL, node outages, and repair on a multi-replica test cluster.
10. **Consumer restarts:** crash around checkpoints; test redeliveries and idempotency.
11. **Complete ledger:** stable event IDs, validation, checkpoints/watermarks, and dedup capability.
12. **Deterministic reconciliation:** versioned absolute snapshots or generations, avoiding arbitrary repair deltas.
13. **Consistent bucketing:** late events and UTC day rollovers never misroute across partitions.
14. **Monitoring and alerts:** unknown rate, duplicate rate, reconciliation lag, replica/driver health.

## 19. Scenario Exercises

**Scenario A — One click, two requests.** Frontend retries after timeout and sends the same `event_id` twice; backend executes `UPDATE clicks = clicks + 1` both times. How much can the value increase?

**Suggested answer:** It can increase by 2 if both mutations apply. Counters do not know both share an event ID; control duplicate deliveries at the business layer.

**Scenario B — Lost ACK.** A CQL update applied, yet the response dropped. The service catches the exception and retries. Why can a test expecting an exact +1 fail?

**Suggested answer:** The first attempt already added 1 despite the caller seeing an error; the retry adds another delta. Timeouts are unknown outcomes, not guaranteed non-writes.

**Scenario C — Post-recovery read.** Counter reads 102, while the ledger holds 100 unique events. Can you immediately conclude a replica stored bad data?

**Suggested answer:** No. Causes could include duplicate deliveries, differing checkpoints, events outside the day boundary, or repair/replay actions. Cross-check event IDs, watermarks, request logs, and mutation history first.

**Scenario D — LWT on ledger.** A service succeeds on `INSERT IF NOT EXISTS` for an event and crashes before incrementing the counter. A retry sees the event already exists. What happens if it skips the increment?

**Suggested answer:** The counter can be short by 1. Ledger and counter share no atomic transaction; you need a recovery/projection-rebuild workflow rather than treating standalone `IF NOT EXISTS` as exactly-once.

**Scenario E — Repairing counts.** Ledger total is 100 while counter reads 98. A developer proposes `UPDATE clicks = clicks + 2`. Is the count guaranteed to equal 100 afterward?

**Suggested answer:** No. Active writers may exist, reads may be unconverged, or the repair delta itself could retry. A versioned/checkpointed `bigint` snapshot or managed generation is safer when exact figures are required.

**Scenario F — Single-node test.** An integration test against single-node Cassandra passes after restarting the container. Is that enough to prove resilience to losing one replica and recovering in RF=3?

**Suggested answer:** No. It does not simulate routing, quorums, or replica disagreement of a multi-node cluster. Use a multi-replica environment with controlled fault injection.

**Scenario G — Late events.** A click occurred on Nov 25 UTC, yet the consumer replays on Nov 26 using `LocalDate.now()` as the partition key. Consequence?

**Suggested answer:** The click can be added to Nov 26 instead of Nov 25, skewing both daily totals. Bucket keys must be derived from a clearly defined event-time/contract, never default replay time.

## Conclusion

**Testing Cassandra counters does not stop at seeing `clicks + 1` return an incremented number.** Repeated submissions of the same request can increment the count multiple times; timeouts or lost ACKs can mask an already-applied mutation; and when replicas or services recover, converged counts **do not prove** unique events were counted accurately.

With Spring Data Cassandra, follow the sequence: **identify events and keys/buckets -> use counter CQL with accurate semantics -> mark non-idempotent and audit retries -> test duplicates/lost ACKs/timeouts -> test restarts and replica recovery -> reconcile against an event-ID source of truth -> publish versioned snapshots when exactness is needed**. Counters are useful accumulators, while post-network-fault correctness rests on **business contracts, event identity, recovery mechanisms, and intentional distributed testing**.
