# Evaluating the Cost of LWT, Cross-Partition Batches, and Consistency Levels in Spring Data Cassandra

When using **Spring Data Cassandra** to store data in **Apache Cassandra**, three choices frequently produce dramatic shifts in latency and load capacity:

1. Using **lightweight transactions (LWT)** such as `INSERT ... IF NOT EXISTS` or `UPDATE ... IF ...` for conditional writes.
2. Grouping multiple statements into a **CQL BATCH**, especially when touching **multiple partition keys**.
3. Choosing the **consistency level (CL)** for reads/writes, such as `LOCAL_ONE`, `LOCAL_QUORUM`, or `ALL`.

These three choices do not only affect performance. Each choice also establishes a **different correctness guarantee**. The goal of this lesson is to know when LWT's extra network/CPU/latency cost is worth paying, when batches genuinely help, and how to measure and compare CLs before deciding production configuration. This material stays within the Spring Data Cassandra scope: entity mapping, repositories, `CassandraTemplate`, CQL, **query-driven table design**, partition keys, consistency, paging, and distributed performance management.

## 1. Define Correctness Requirements Before Optimizing

Suppose an application receives order-creation requests. The UI needs to look up an order by `order_id` and list recent orders by `customer_id`. Cassandra typically requires **two tables designed for two queries**:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text
);

CREATE TABLE orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

CREATE TABLE request_claim_by_id (
    request_id uuid PRIMARY KEY,
    payload_hash text,
    state text
);
```

- `orders_by_id` fetches a single order by `order_id` (partition key).
- `orders_by_customer` lists a customer's orders without scanning the whole table.
- `request_claim_by_id` can prevent duplicate request intake via an LWT on **one fixed key**.

Writing one order to two tables introduces a multi-partition update problem. Yet having two `INSERT` statements does not automatically mean they belong in a batch: you must decide **atomicity requirements, intermediate visibility, and how to recover when a partial write fails**.

### Four Guiding Questions

| Business Question | Required Property | Cassandra Mechanism to Consider |
|---|---|---|
"Overwrite order status with new data" | Repeatable upsert | Regular CQL write, choosing CL by SLA. |
"Create request only if this ID does not exist yet" | Serialized conditional check on a key | LWT `IF NOT EXISTS`, reusing the same `request_id` on all retries. |
"Query tables must eventually receive all changes from one command" | Multi-partition write with eventual full-apply guarantee | May consider a **small logged batch**; still design reconciliation and accept lack of cross-table isolation. |
"Multiple systems must commit and roll back together" | ACID transaction across Cassandra and external services | Neither LWT nor CQL BATCH **satisfies this**; design workflows, idempotency, outbox/saga, or another pattern. |

Use business requirements as the **evaluation criterion**. A faster order-write benchmark that exposes half-written orders or double charges cannot be considered a successful optimization.

## 2. LWT: The Cost of Conditional Writes

### 2.1. What Does LWT Guarantee?

CQL supports **conditional mutations**:

```sql
INSERT INTO request_claim_by_id (request_id, payload_hash, state)
VALUES (?, ?, 'RECEIVED')
IF NOT EXISTS;
```

On the first successful insert, Cassandra returns a special column `[applied] = true`. If the row already exists, the condition is not applied and `[applied] = false`. This prevents multiple clients contending on the **exact same key** from simultaneously winning the initial creation check.

LWT relies on the **Paxos consensus protocol** in traditional Cassandra. Compared to a normal write, it performs extra coordination/consensus round-trips with replicas to check and agree on the condition before committing the change. Consequently, LWT usually exhibits:

- More network round-trips and higher latency than regular writes.
- Extra work on both coordinators and replicas.
- **Contention** overhead when multiple requests compete on the same partition/condition, potentially forcing consensus retries.
- Lower throughput ceiling when the same cluster becomes bounded by round-trips, CPU, coordinators, or contention.

Cost **does not have a fixed multiplier** like "LWT is N times slower." It depends on Cassandra version, RF, topology, network latency, load, row size, dataset, and contention rate. Measure on an environment close enough to production.

```mermaid
flowchart LR
    A[Spring service] --> B{Need linearized conditional write?}
    B -->|No| C[Regular CQL write]
    B -->|Yes| D[LWT with IF ...]
    D --> E[Consensus across replicas]
    E --> F{Condition applied?}
    F -->|Yes| G[applied = true]
    F -->|No| H[applied = false]
    F -->|Timeout / lost response| I[UNKNOWN: must reconcile]
```

**Guarantee scope:** LWT fits conditions on the target partition being mutated. It does not create an atomic transaction across multiple partitions, tables, or external APIs. A successful `IF NOT EXISTS` on `request_claim_by_id` does not mean rows in `orders_by_id` and `orders_by_customer` are already written.

### 2.2. Serial Consistency and Regular Consistency Are Two Different Dimensions

When running LWT, configure both:

- **Serial consistency** (`SERIAL` or `LOCAL_SERIAL`): governs the consensus phase of the conditional operation. `LOCAL_SERIAL` restricts the serial phase to the local datacenter; choose it to match replication, multi-DC needs, and access patterns.
- **Regular consistency** (e.g., `LOCAL_QUORUM`): governs acknowledgment of the regular read/write phase attached to the request.

Do not treat `LOCAL_SERIAL` as an alias for `LOCAL_QUORUM`. They serve distinct purposes and are set independently on statements or the driver.

Example with **Java Driver 4.x** managed by Spring:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Service;

@Service
public class RequestClaimService {
    private final CqlSession session;
    private final PreparedStatement claimStatement;

    public RequestClaimService(CqlSession session) {
        this.session = session;
        this.claimStatement = session.prepare(
            "INSERT INTO request_claim_by_id " +
            "(request_id, payload_hash, state) " +
            "VALUES (?, ?, ?) IF NOT EXISTS");
    }

    public boolean tryClaim(UUID requestId, String payloadHash) {
        BoundStatement statement = claimStatement
            .bind(requestId, payloadHash, "RECEIVED")
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        Row result = session.execute(statement).one();
        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
```

This code shows an explicit CQL path. Standard `CassandraRepository.save(entity)` and `CassandraTemplate.insert(entity)` are regular writes; **they do not turn into LWTs** merely by going through Spring Data. When CAS is needed, use the conditional operations supported by your Spring Data version or execute conditional CQL via `CqlSession`.

When receiving `[applied] = false`, read and inspect the existing record before replying "this request has already been processed." The same `request_id` with a different `payload_hash` is a **conflict**, not an idempotent retry. Likewise, a **timeout after an LWT yields an unknown outcome**, because the condition may have succeeded even though the response never reached the client. Never generate a new request ID on retry; reconcile against the original key.

### 2.3. When Is LWT Worth the Cost?

**Consider LWT** when true write contention must be serialized: claiming a request ID once, allocating scarce slots, version-guarded state transitions, or protecting a constraint on a properly keyed row. Verify that the condition truly covers **the exact partition/key** competing writers share.

**Do not use LWT as the default for every write** when a regular upsert suffices: writing telemetry, inserting immutable events with deterministic IDs, or writing rebuildable query tables. LWT on a **hot partition** can become a severe bottleneck even when every other request is lightweight.

## 3. CQL BATCH: Grouping Statements Does Not Mean Bulk Speedup

### 3.1. Single-Partition vs. Cross-Partition Batches

Consider two write scenarios:

**Same partition key:** multiple mutations to rows sharing **the same partition**. Cassandra may handle them more efficiently than separate network calls in some cases, and an unlogged single-partition batch provides partition-level atomicity. Still measure actual mutation size rather than assuming batching is always faster.

**Different partition keys:** for example, writing `orders_by_id` keyed by `order_id` and `orders_by_customer` keyed by `customer_id`. The partitions likely live on **different replica sets**; the coordinator must fan out mutations and can accumulate concentrated network/CPU load.

```sql
BEGIN LOGGED BATCH
    INSERT INTO orders_by_id (order_id, customer_id, created_at, status)
    VALUES (11111111-1111-1111-1111-111111111111,
            22222222-2222-2222-2222-222222222222,
            '2026-01-01T10:00:00Z', 'CREATED');

    INSERT INTO orders_by_customer
      (customer_id, created_at, order_id, status)
    VALUES (22222222-2222-2222-2222-222222222222,
            '2026-01-01T10:00:00Z',
            11111111-1111-1111-1111-111111111111, 'CREATED');
APPLY BATCH;
```

These are **two partitions across two distinct tables**, even though both belong to one order.

### 3.2. How Do Logged and Unlogged Batches Differ?

| Property | `BEGIN LOGGED BATCH` | `BEGIN UNLOGGED BATCH` |
|---|---|---|
| Mechanism | For multi-partition batches, the coordinator writes a **batchlog** to drive mutations to completion after failures. | No batchlog for cross-partition completion guarantees. |
| Cross-partition guarantee | Batch mutations gain **eventual atomic application**, with no instantaneous transactional isolation. | Can leave partial writes on error; no cross-partition atomicity. |
| Cost | Extra batchlog writes/replicas plus multi-replica fan-out; typically raises latency and load. | Avoids batchlog cost, yet still pays fan-out/network/coordinator overhead. |
| Good fit | Small group of business-related mutations genuinely needing eventual all-or-nothing application. | Mutations within a single partition; or independent writes where benchmarks clearly prove benefit. |
| Poor fit | Bulk importing across thousands of partitions or replacing cross-service ACID transactions. | "Committing together" across partitions; large batches disguised as API-call reduction. |

**Logged batches lack cross-partition isolation.** A reader may see the first table updated while the second table has not updated yet; on failure, the batchlog replays asynchronously, so recovery is not instantaneous. Nor does it offer general rollback if workflow steps outside Cassandra fail. Receiving an error at the client does not prove mutations failed or applied; design idempotent retries and reconciliation.

**Unlogged cross-partition batches do not guarantee atomicity.** If you see "batch spanning multiple partitions" or large-batch warnings, never "solve" them by stripping logging while continuing to lump huge workloads together. Revisit your table model and write pattern.

### 3.3. Why Do Large Batches Usually Slow Things Down?

A batch writing to hundreds of partitions does not merge those partitions into one sequential storage write. The cluster must still route and write to every owning replica. Larger batches tend to:

- Concentrate load and heap memory on the coordinator.
- Inflate timeouts, mutation payloads, and network load.
- Amplify batchlog overhead when logging is enabled.
- Stall unrelated requests by saturating CPU, connections, and queues.
- Trigger batch-size warnings or outright rejections above configured limits.

When ingesting large volumes **without cross-partition atomicity requirements**, split into individual key-scoped prepared writes using **bounded concurrency** and watch backpressure. Grouping by partition can help, but only batch when mutation shape and correctness needs align.

```mermaid
flowchart TD
    A[Need to write multiple mutations] --> B{Do mutations share one partition?}
    B -->|Yes| C{Need single-partition atomicity?}
    C -->|Yes| D[Small single-partition batch; benchmark]
    C -->|No| E[Individual writes or small batch after benchmarking]
    B -->|No| F{Must all mutations eventually apply?}
    F -->|Yes| G[Small logged batch + reconciliation]
    F -->|No| H[Individual writes with bounded concurrency]
    G --> I[Accept no cross-partition isolation]
```

### 3.4. Batches and LWTs Do Not Combine into General Transactions

CQL allows certain **conditional batches**, subject to partition-scope and statement-structure limits. Never assume slapping `IF NOT EXISTS` onto a batch spanning two tables across different partitions turns it into a globally serializable Cassandra transaction. If business rules demand "claim request then update multiple views," separate the **single decision point** (e.g., LWT on request ID) from the **view completion/reconciliation workflow**. On failure, workflow state must allow safely resuming the same request without re-running non-idempotent side effects.

## 4. Consistency Level: Trading Latency for Acknowledgment Guarantees

A mutation sent through a coordinator fans out to replicas owning that partition. **Write CL** dictates how many replicas must acknowledge before the write is reported successful; **read CL** governs replica responses for reads. For a keyspace using `NetworkTopologyStrategy` with **RF = 3 full replicas in the local datacenter**:

| CL | Local ACKs Required (RF=3) | Typical Impact |
|---|---:|---|
| `LOCAL_ONE` | 1 | Usually faster happy-path latency and tolerates unresponsive replicas; weaker acknowledgment guarantee. |
| `LOCAL_QUORUM` | 2 | Waits for a local-DC quorum, requiring more replicas to respond. |
| `ALL` | 3 (under assumed RF=3) | Waits for every replica; highly sensitive to slow or unreachable nodes. |

The 1/2/3 numbers hold strictly for the stated RF and topology. In multi-datacenter setups, distinguish `QUORUM` from `LOCAL_QUORUM` and configure the Java Driver's **local datacenter** accurately.

With RF=3, quorum is `floor(3/2)+1 = 2`. A read/write pair in the same datacenter satisfying `R + W > RF` (for example, `LOCAL_QUORUM` reads and `LOCAL_QUORUM` writes: 2+2>3) intersects on at least one replica under healthy conditions. Even so, this **does not turn every read/write into serializable transactions**; concurrent writes, timestamps, last-write-wins, and multi-DC propagation still apply.

### Practical Trade-Offs

- **Latency:** higher CL waits on slower replicas; impact shows up starkly in **`p95/p99`**.
- **Availability:** when required replicas are down, higher CL raises `UnavailableException` or timeouts; lower CL may keep serving.
- **Freshness:** lower CL can read from a replica that has not yet received recent writes. For read-after-write flows, align CL choices and account for concurrent writes.
- **Load capacity:** requiring more ACKs exposes replica/network bottlenecks earlier; no single CL fits every API.

Never lower CL when timeouts appear if doing so breaks business invariants. Find the true cause: replication, data skew, hotspots, GC, I/O, traffic spikes, or networking. Cassandra can eventually heal replicas through repair and anti-entropy mechanisms, yet CL cannot replace deduplication or reconciliation workflows.

### Timeout Does Not Mean the Write Did Not Happen

At any CL, the coordinator's reply can be delayed or lost after one or more replicas already persisted the write. `WriteTimeoutException`, connection drops, or driver timeouts leave an **unknown write outcome**. In benchmarks, report **success rate**, **timeouts**, **errors**, and **retry counts** separately—never report only throughput of succeeded requests while discarding ambiguous outcomes.

## 5. Comparing LWT, Batches, and Consistency Levels on One Cost Axis

| Mechanism | What It Solves | Key Cost | Pitfall |
|---|---|---|---|
| Regular `INSERT/UPDATE`, `LOCAL_ONE` | Low-ACK upsert within local DC | Single write coordination with low ACK requirement, load-dependent | Can read stale data on other replicas; no race protection. |
| Regular write, `LOCAL_QUORUM` | Upsert with local quorum acknowledgment | Waits on more replicas | Does not prevent lost updates across concurrent writers. |
| LWT `IF NOT EXISTS`, regular `LOCAL_QUORUM` & serial `LOCAL_SERIAL` | Conditional claim on a key | Consensus rounds, extra network hops, contention | Does not span workflows or other tables; timeouts remain ambiguous. |
| **Small** cross-partition logged batch | Related mutations eventually apply together | Batchlog, fan-out, coordinator load | No cross-partition isolation or ACID rollback. |
| Cross-partition unlogged batch | Cuts client protocol overhead in narrow cases | Fan-out and partial-write risk | No cross-partition atomicity; can be slower than separate writes. |
| Separate prepared writes with bounded concurrency | Ingesting into many independent partitions | Request count and concurrency pressure to manage | No atomicity across statements; needs retries/idempotency. |

In real systems, a single request may combine LWT with multi-table writes. When evaluating total cost, break down latency by **claim → primary data write → query-view updates → response**, because inspecting only a single `save` timing misses the costliest parts of the workflow.

## 6. Designing Decision-Grade Benchmarks

### 6.1. Fix the Environment and Hypothesis

Comparing LWT on a three-node cluster against upserts on a single-node Cassandra, or `LOCAL_QUORUM` in a nearby DC against `LOCAL_ONE` across regions, is meaningless.

Document at minimum:

| Control Variable | Example Benchmark Configuration |
|---|---|
| Cassandra, Java Driver, Spring Data | Record **exact versions**, never vague "latest." |
| Topology | 3 nodes, single datacenter, identical instance types and network; add multi-DC runs if production uses multi-DC. |
| Replication | RF=3, full replicas, identical keyspace and schema across comparison arms. |
| Data model | Row size, rows/partition, clustering keys, TTLs/tombstones, and partition count tested. |
| Workload | Read/write ratio, new vs. existing key mix, hot-key distribution, LWT applied/not-applied ratio. |
| Client | Identical JVM service, connection pool, prepared statements, timeouts, retry policy, and open connections. |
| Load | Target requests/s or fixed concurrency, warm-up period, and steady-state measurement window. |
| CL | Fix CL for semantically equivalent comparisons; vary only CL when isolating CL cost. |

Run these benchmarks against **real Cassandra**, never mocking repositories or using H2 to extrapolate LWT/batch performance. Testcontainers works well for integration and correctness tests; capacity decisions belong on a topology resembling production.

### 6.2. Tests to Isolate Separately

1. **Regular upsert, identical schema and data:** compare `LOCAL_ONE` vs. `LOCAL_QUORUM`, and `ALL` if business requires it. Isolates CL overhead.
2. **Uncontended LWT:** requests target distinct keys, mostly `[applied]=true`. Compare against regular writes to measure baseline CAS cost.
3. **Contended LWT:** multiple requests hit **the same key**, or a small hot key set; measure contention, timeouts, `[applied]=false` ratio, and retries. Distinguish unmet conditions from technical failures.
4. **Two-partition logged batch:** two fixed-size mutations across two tables; compare against two separate writes. Since atomicity guarantees **differ**, never interpret solely via `p99`.
5. **Scaling partitions per batch:** repeat with increasing partition counts per batch to observe latency, memory, warning, and throughput inflection points. Avoid sizes that disrupt shared environments.
6. **Independent writes with bounded concurrency:** replace large batches with prepared statements carrying the same logical mutations; compare net throughput and error rates.
7. **Read-after-write:** check visibility under target read CL and when a replica lags or goes down; do not benchmark writes alone.

**Separate throughput from concurrency.** Raising concurrent requests can push throughput up to a knee, after which `p99`, queues, and timeouts surge. Sweep across multiple load levels to locate where the cluster stays within SLA—not merely a peak throughput number from a brief burst.

### 6.3. Metrics to Collect

| Category | Metrics to Measure | How to Read Results? |
|---|---|---|
| Client-side | `p50`, `p95`, `p99` latency by **operation type** | Exposes tail latency from LWT, batches, and high CL. |
| Request outcomes | Success, `[applied]=false`, timeouts, unavailable, driver errors | Do not confuse unmet conditions with server failures. |
| Retries | Attempts/operation, retry rate, exhausted retries | "Request" throughput can mask extra physical CQL attempts. |
| Load capacity | Mutations/s, requests/s, concurrency, queue depth | Batches pack multiple mutations; never compare raw requests/s directly across strategies. |
| Coordinator/replica | CPU, heap, GC, network, disk I/O, pending tasks | Pinpoints hot nodes or batch fan-out costs. |
| Cassandra | Read/write latency, CAS/LWT latency, contention, batch warnings, dropped messages | Separates Paxos, batchlog, and storage bottlenecks. |
| Correctness | Missing/duplicate records, stale views, reconciliation duration | Higher throughput never justifies business data corruption. |

For batches, two metrics are often confused:

- **Batch requests/s:** completed `BEGIN ... BATCH ... APPLY` calls per second.
- **Logical mutations/s:** total useful write statements / row mutations per second.

A batch carrying 50 mutations and a single-row request cannot be compared directly on requests/s while ignoring work volume and atomicity differences.

### 6.4. Benchmark Result Template to Fill In

Keep environment conditions fixed and record **actual measurements** after running:

| Workload | Regular CL | Serial CL | `p95` (ms) | `p99` (ms) | Mutations/s | Errors/Timeouts (%) | Notes |
|---|---|---|---:|---:|---:|---:|---|
| 1-partition upsert | LOCAL_ONE | — | measure | measure | measure | measure | Baseline. |
| 1-partition upsert | LOCAL_QUORUM | — | measure | measure | measure | measure | Isolates CL cost. |
| Spread-key LWT | LOCAL_QUORUM | LOCAL_SERIAL | measure | measure | measure | measure | Record applied true/false. |
| Hot-key LWT | LOCAL_QUORUM | LOCAL_SERIAL | measure | measure | measure | measure | Record contention. |
| 2-partition logged batch | LOCAL_QUORUM | — | measure | measure | measure | measure | Batchlog and fan-out. |
| 2 separate writes with bounded concurrency | LOCAL_QUORUM | — | measure | measure | measure | measure | Different atomicity. |

Each "measure" cell is a **placeholder to populate**, not a pre-measured result or speed promise. Then weigh results against latency SLAs and correctness rules. For example, if LWT is mandatory to prevent duplicate claims, optimize around reducing contention, minimizing CAS calls, and sharding keys appropriately—never strip the condition just because baseline upserts look faster.

## 7. Measuring Properly in a Spring Data Cassandra Application

### 7.1. Separating Framework, Driver, and Cassandra Costs

Typical call chain:

```mermaid
flowchart LR
    A[Controller / Consumer] --> B[Service]
    B --> C[Repository / CassandraTemplate / CqlSession]
    C --> D[Java Driver: pool, routing, retry]
    D --> E[Coordinator]
    E --> F[Replica / Paxos / batchlog]
```

End-to-end latency can include validation, entity mapping, serialization, application queuing, driver round-trips, coordinators, replicas, and retries. To isolate bottlenecks, instrument **service operations** and collect driver/server metrics together. Do not declare "Spring Data is slow" just because an LWT endpoint is slower than another endpoint calling `repository.save`.

### 7.2. Name Metrics by Operation and Avoid High Cardinality

Differentiate operations like `order.upsert`, `request.claim_lwt`, and `order.views_logged_batch`, tagging outcome (`applied`/`not_applied`/`timeout`) and the active CL. **Never attach** `request_id`, `order_id`, `partition_key`, or full CQL as metric tags, because cardinality grows without bound. Keep IDs in sampled traces/logs under security policies.

Example timing an LWT call via `CqlSession` in a service:

```java
long started = System.nanoTime();
try {
    boolean applied = requestClaimService.tryClaim(requestId, payloadHash);
    // Record result metric "applied" or "not_applied".
    return applied;
} finally {
    long elapsedNanos = System.nanoTime() - started;
    // Record elapsedNanos in a timer tagged by operation and CL.
    // Do not put requestId into a metric tag.
}
```

For reactive pipelines, measure from subscription start to actual emission/completion—not merely `Mono`/`Flux` assembly time. With `Slice`, `CassandraPageRequest`, and cursor pagination, traversing every page also fires multiple requests: total endpoint latency depends on fetch size and page count. When comparing LWT, batches, or CLs, hold paging conditions identical or measure reads separately to avoid skew.

### 7.3. Separating Retries, Timeouts, and Unknown Outcomes

A timed-out request may have already written to some or all replicas while the reply to the client was lost. Similarly, an LWT may apply its condition before the client loses the response; a logged batch may still finish asynchronously via the batchlog after the caller times out.

When configuring retries in the driver or Spring (e.g., `@Retryable` / Reactor `retryWhen`), retry automatically only when the operation is **genuinely idempotent**, with finite attempts and backoff/jitter. Never treat `setIdempotent(true)` as magic that makes unsafe mutations safe: it merely declares a property promised by the application. Measure **business side effects** after retries, not just successful responses.

## 8. Correctness Experiments to Run Alongside Benchmarks

Pair performance tests with these verification scenarios:

| Scenario | What to Verify |
|---|---|
| Two clients run `INSERT ... IF NOT EXISTS` with the same `request_id` | Only one initial claim applies; the other observes unmet condition or an unknown state requiring reconciliation. |
| Two clients share a request ID with different `payload_hash` | Second payload is rejected as a conflict, never treated as an identical duplicate. |
| Coordinator or network fails after sending an LWT | Caller does not mint a new request ID; it can re-read/reconcile state safely. |
| Logged batch writes two tables then loses connection | Verify recovery/reconciliation policy without assuming both tables become visible simultaneously. |
| Unlogged cross-partition batch hits a node failure | Application detects partial-write exposure and handles it via its own process. |
| One replica slows under `LOCAL_QUORUM` vs. `LOCAL_ONE` | Observe actual latency, timeout rate, and availability across CL changes. |
| Hot partition absorbs concurrent LWTs | Measure `p95/p99`, contention, and retries; spot partition-design bottlenecks. |
| Write and read two tables at target CLs | Ensure the API never promises stronger consistency than Cassandra actually delivers. |

Never use tests on a **single Cassandra container** to conclude multi-replica failover or Paxos behavior in a real topology. Single containers validate mapping and conditional results; distributed measurements require multi-node environments with documented topology.

## 9. Choosing a Solution by Requirement

**Case A — Immutable event log with stable generated IDs.** Regular upsert/insert into a query-partitioned table, selecting CL to match required durability and read visibility. Skip LWT if the business needs no CAS.

**Case B — Accepting a single unique order-creation request.** Use an immutable `request_id` with LWT `IF NOT EXISTS` on a claim record, then execute workflow steps with safe retries and reconciliation. Avoids paying LWT cost on every view table write.

**Case C — Updating several rows inside the same partition.** Consider a small batch if partition-level atomicity is needed; benchmark against separate writes and verify the partition does not bloat.

**Case D — Writing two denormalized tables across two partitions.** Choose a logged batch **only when** eventual completion of all mutations is required and batchlog cost plus lack of isolation are acceptable. If views can be rebuilt from a canonical source, separate idempotent writes plus repair/reconciliation may work well.

**Case E — Importing millions of records across millions of partitions.** Use separate prepared writes, bounded concurrency, bounded payload sizes, and backpressure monitoring. Never abuse giant batches as a bulk-loading accelerator.

**Case F — Sensitive read-after-write flows.** Pair write/read CLs, RF, and local-DC configuration appropriately; test concurrency and timestamp edge cases. LWT is needed only for **conditional writes**, not merely to read back a newly written row.

## 10. Pre-Production Evaluation Checklist

- [ ] **Correctness requirements** are clearly distinguished: upsert, conditional CAS, eventual atomicity, isolation, and cross-system transactions.
- [ ] Queries follow partition keys and query-aligned tables; LWT/batches are not masking flawed data modeling.
- [ ] Every LWT has a concrete business reason, an identified contention key, and proper `[applied] = false` handling.
- [ ] Both LWT and regular-write timeouts are tested as **unknown outcomes**; retries reuse fixed keys and payloads.
- [ ] Every batch is explicitly known to be logged or unlogged, with bounded partitions/mutations and clear justification.
- [ ] Unlogged cross-partition batches are never used where atomicity is required.
- [ ] Logged batches are never mistaken for cross-table/cross-service ACID isolation or rollback.
- [ ] Regular CL, serial CL (if using LWT), RF, and datacenter are explicitly documented.
- [ ] Benchmarks separate **requests/s** from **mutations/s**, alongside `p95/p99`, retries, and error rates.
- [ ] Both spread-key and hot-key patterns, concurrency levels, and load thresholds have been benchmarked.
- [ ] Telemetry covers coordinator/replica load, CAS contention, batch warnings, network, and disk I/O.
- [ ] Every config change is verified via correctness integration tests and near-production load tests.

**Conclusion:** LWT cost stems from consensus before conditional writes; cross-partition batch cost stems from distributing mutations and, for logged batches, maintaining the batchlog; higher consistency level cost stems from waiting on more replicas. In **Spring Data Cassandra**, optimize **queries, partition keys, and business guarantees** first, then pick the lightest mechanism meeting correctness requirements and benchmark latency, throughput, and errors on a representative cluster. A faster option is only worth choosing when it preserves the guarantees your system requires.
