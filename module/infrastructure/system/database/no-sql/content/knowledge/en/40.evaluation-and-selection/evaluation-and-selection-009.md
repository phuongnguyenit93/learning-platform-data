# Designing Feasible PoCs with Representative Data and Load

A development team wants to choose a NoSQL database for an ordering system. They run 10,000 writes of a small document, see database X reach 40,000 ops/s and Y reach 30,000 ops/s, and decide to choose X. After going to production, queries to view a customer's order history are slow, large tenants heat up certain partitions, TTL/deletes create a huge number of tombstones, and a single node loss causes the application to retry too aggressively and breach its SLO.

The issue is not that the measured QPS number was "fake"; the issue is that the test did **not represent the work the system actually has to do**. A feasible test (proof of concept, PoC; or proof of value, PoV when emphasizing practical business value) is only useful if it validates the critical hypotheses and risks needed to make a decision.

This lesson belongs to the **Evaluation and Selection** chapter of the **Database No SQL** module. It guides you on how to design a PoC with representative data and load, define acceptance criteria, maintain fairness across candidates, measure correctness alongside performance, estimate costs, and turn results into an evidence-based engineering decision.

> **Principle:** Do not choose NoSQL based on the "prettiest benchmark." Choose based on the ability to meet the **right access patterns, right data, and right consistency guarantees under realistic load and failure conditions**, at an acceptable cost and risk.

The load levels, datasets, APIs, and products in the examples are hypothetical for learning purposes. Conclusions must be verified against actual versions, configurations, deployment regions, service pricing, topologies, and applications. The code examples illustrate the methodology and are not a complete benchmark framework usable as-is in production.

## 1. How do PoC, benchmark, pilot, and production rollout differ?

| Activity | Goal | Output |
|---|---|---|
| **Spike/technical exploration** | Explore unfamiliar APIs and technical assumptions | Prototype, risk notes |
| **Feasible PoC** | Validate critical requirements/hypotheses | Evidence for GO/NO-GO |
| **Benchmark** | Measure one or more performance aspects methodically | Latency, throughput, cost, resource metrics |
| **PoV** | Evaluate overall value relative to cost/risk | Techno-economic recommendation |
| **Pilot** | Put a subset of real load/users into controlled operation | Real operational signals, rollout gates |
| **Production rollout** | Change the live serving system | Runbook, migration, monitoring, recovery |

A benchmark is **one component** of a PoC, not a replacement for the entire PoC. Conversely, a working CRUD demo application does not prove load capacity, durability guarantees, authorization, or restore capability.

### 1.1. The decision question must come before testing

Instead of asking:

> "Is MongoDB or Cassandra faster?"

Ask:

> "Under our order structure, which candidate maintains read/write API p99, data freshness, ordering invariants, recovery upon losing an AZ, and total cost below defined thresholds at 3× traffic growth?"

The second question creates a **falsifiable** test with specific measurements to collect.

## 2. Start with business scenarios, not product names

An initial mapping table:

| Business Flow | Data Path | PoC Implications |
|---|---|---|
| Create Order | Conditional stock reserve + Order + outbox | Check atomicity/idempotency, contention, and commit |
| View customer Orders | Lookup by tenant/customer, sort by time | Composite key, pagination, p99, and index |
| View product details | Key lookup, read-heavy | Cache hit/miss, hot product, and latency |
| Search | Text/filter/rank | Search index, data updates, and freshness |
| Event tracking | Append event, time-range query | Write throughput, retention, partitioning |
| Run reporting | Long aggregations, large range scans | Read amplification or separate read model |
| Privacy data deletion | Delete/tombstone/TTL | Correctness, lag, and retention |
| Failure recovery | Backup/PITR, replica/region failover | RPO/RTO, unknown writes, and resync |

The PoC should prioritize requirements with **high business impact, high risk, or unproven feasibility**. You do not need to implement every minor endpoint to reach a conclusion about an architecture.

## 3. Distinguish hard gates, SLO targets, and soft priorities

### 3.1. Hard gates: any violation is NO-GO

Examples:

- Lacks the level of atomic conditional update required to prevent overselling without a viable workaround.
- Fails mandatory data residency/storage compliance requirements.
- Lacks a way to manage tenant/identity permissions according to policy.
- Lacks backup/restore meeting mandatory RPO/RTO limits.
- Lacks permissible features, licensing terms, or APIs.
- Cannot deploy a topology meeting required failure-domain availability.
- Cannot execute deletion/retention according to business obligations.

A candidate with superior throughput must still be rejected if it **violates a hard gate**.

### 3.2. SLOs/SLAs and measurable criteria

Hypothetical example:

| SLI | Target Chosen for PoC |
|---|---|
| Checkout p99 | No more than 350 ms at peak |
| Order detail p99 | No more than 180 ms at peak |
| Business correctness | 0 acknowledged intents lost; 0 duplicate charges |
| Search freshness p99 | No more than 10 seconds |
| Monthly restore drill | Completes within 60-minute RTO |
| Availability under one-node fault | Degraded window within error budget |
| Tenant isolation | Zero cross-tenant access |
| Peak load | 3× normal traffic for 15 minutes |

These are **illustrative thresholds only**; a real PoC must derive targets from business SLOs and capacity plans. Results must record the exact workload, dataset, engine, config, and measurement timestamp.

### 3.3. Soft criteria

These may include infrastructure cost, developer productivity, operability, hiring availability, ecosystem/driver maturity, portability, and migration complexity. Soft criteria should only be compared **after hard gates are met**—never use a strength here to mask a serious data bug.

## 4. Write falsifiable hypotheses

A good hypothesis takes this form:

> "With 80 million Orders, 15% of customers generating 70% of reads, and three large tenants accounting for 60% of write traffic, Candidate A's tenant–customer–createdAt schema will keep Order-list p99 below 180 ms at 2,000 reads/s, with no more than 1% throttled requests."

Avoid vague statements like "Database A scales well."

Each hypothesis records:

- **Input conditions:** dataset/version/topology/load.
- **Expectation:** metric, threshold, confidence, and observation window.
- **Possible failure mechanisms:** hot partition, index miss, replica lag.
- **Measurement method:** client, driver, server, and data oracle.
- **Decision rule:** PASS, FAIL, or INCONCLUSIVE.
- **Next step:** remediation/retest or candidate elimination.

The PoC can maintain a hypothesis registry table rather than collecting hundreds of charts disconnected from decisions.

## 5. Representative data is not just "similar document count"

A representative dataset must reflect multiple dimensions:

| Dimension | Why It Matters |
|---|---|
| Record/byte count | Affects storage, indexes, cache, compaction |
| Per-record size | Network/CPU/serialization, tail latency |
| Document depth/structure | Query projection, nested indexes, update cost |
| Key cardinality | Partition distribution and index selectivity |
| Skew/hot keys | A few keys absorb excessive requests |
| Tenant distribution | One large tenant can dominate resources |
| Time distribution | Newer records are read/written more often |
| Record lifecycle | Insert/update/delete/TTL, tombstones |
| Index coverage | Working set and write amplification |
| Relationship graph | Fan-out, application JOINs, denormalization |
| Type/encoding | Decimal, int64, binary, null/missing, collation |
| Data compression | Disk, CPU, egress, and restore time |
| Value distributions | Query selectivity, filter/sort cardinality |

**One million identically sized documents with uniformly random keys do not represent** 100 million orders with highly skewed customer activity where most traffic targets recent data.

## 6. Obtaining representative data without security risk

There are three approaches:

1. **Synthetic dataset with structure and distributions based on real measurements.** Usually safest for repeatable tests and sharing.
2. **Anonymized/transformed from production data** per policy, though re-identification risks, keys, free text, and cross-table linkage must be assessed.
3. **Sampling from real sources in an approved environment**, only when privacy/security allows; requires protecting data, permissions, logs, and retention.

Synthetic data must preserve **distributions**, not necessarily raw PII. Emails can be replaced with fake IDs, names with synthetic strings, and monetary amounts drawn from realistic ranges without keeping identifying values. Do not treat a simple hash of email/phone as guaranteed anonymization: it can be reversed via dictionaries or linked via metadata.

### 6.1. Biased data sampling patterns

- Taking only the newest 10,000 records → misjudges historical depth.
- Sampling uniformly by row → misses very large/small tenants.
- Taking only active records → misses tombstones/expired records.
- Taking only small documents → underestimates disk/network/GC tail.
- Using uniformly distributed IDs → eliminates real hot partitions.
- Exporting only cleaned data → fails to test malformed/legacy schemas.
- Loading only 1% of records → indexes/cache may fit completely in RAM even though production will not.

Use **stratified sampling** by tenant, record age, size, and hot-key frequency, then validate input distributions against approved statistical profiles.

## 7. Estimate working set, not just total storage

Suppose 100 million records occupy 1 TiB on disk, but most requests read the newest 8 million records whose data plus indexes occupy about 140 GiB. If the PoC only creates 5 GiB of data, everything fits in RAM and latency looks better than production.

Account for:

- **Total logical data:** total bytes before storage overhead.
- **Physical storage:** compression, replicas, indexes, logs, metadata.
- **Hot working set:** frequently accessed pages/index data.
- **Cache budget:** RAM available for cache after OS, process, buffers, and heap.
- **Cold data access:** accessing older/infrequently used data.
- **Growth:** data and index growth under the retention policy.

A test should consider scaling the **dataset closer to the target system's working-set/physical ratio**. If running only a smaller subset, explicitly document extrapolation limits.

## 8. Key distributions and hotspot phenomena

NoSQL partitioning can react very differently to different key patterns:

- **Uniform:** each key has roughly equal probability.
- **Zipf-like:** a small subset of keys is accessed far more than the majority.
- **Time-correlated:** writes concentrate in the current bucket.
- **Sequential IDs:** can create hot ranges in certain storage/routing models.
- **Tenant-skewed:** a few large tenants.
- **Event bursts:** a single SKU/product turns hot during a campaign.

Example:

~~~text
Uniform test:
  1,000,000 keys, each receives roughly similar load.

Production-like:
  Top 1% of product keys receive 45% reads.
  One tenant produces 30% of writes.
  80% order lookups target last 7 days.
  A flash-sale SKU receives 3,000 concurrent reservation attempts.
~~~

The PoC must not measure uniform QPS alone: a hot key can bottleneck on a single logical item/partition or lock contention even while total cluster CPU remains low.

## 9. Data has a lifecycle: updates, deletes, TTL, and backfill

An insert-only test ignores:

- Repeated updates to the same document.
- Partial updates vs. full replacements.
- Deletes, soft deletes, tombstones.
- TTL/expiry, background cleanup, and compaction.
- CDC/outbox/consumer lag.
- Index builds and schema evolution.
- Batch imports/backfills.
- Queries over recently expired or recently updated data.
- Growth of storage/indexes/commit logs over time.

If production TTL is 90 days but the PoC runs for 30 minutes, you cannot extrapolate real-load tombstone cleanup/compaction cost directly. You can **pre-seed aged data**, use test-appropriate TTL windows, and observe background behavior, but you must document differences from production.

## 10. Multi-tenant workloads and noisy neighbors

In SaaS, an average of 2,000 requests/s may hide one tenant generating over half the traffic while thousands of other tenants use very little.

The PoC should test:

- **Large tenants:** high data volume and traffic, with bursts.
- **Medium tenants:** common access patterns.
- **Small tenants:** many tenants sharing resources.
- **Noisy neighbor:** one tenant causing hot partitions, throttling, or GC pressure.

Questions: Does a large tenant push small tenants' p99 past their SLO? Are there quotas/circuit breakers/per-tenant concurrency limits? Does the partition key create an oversized dataset for one tenant? Do tenant-wide queries require fan-out? Are tenant deletion and restore isolated?

**Fairness and tenant isolation are feasibility requirements**, not mere performance optimizations.

## 11. Access-pattern catalog with frequencies and requirements

Each critical operation needs a specification:

| Attribute | Example |
|---|---|
| Operation | `ListOrdersByCustomer` |
| Input | tenantId, customerId, cursor, pageSize |
| Output | 20–50 Order summaries/page, sort time descending |
| Normal/peak rate | 800/2,400 requests/s |
| High-cardinality group | One customer has 50,000 Orders |
| Consistency | Read-your-writes for new Orders |
| SLO | p99 ≤ 180 ms |
| Time locality | 80% of requests access the last 7 days |
| Authorization | Tenant-scoped/customer owner |
| Failure | Retries do not drop or duplicate pages |

Also record GET-by-ID, range, update, delete, aggregation, scan, search, and cross-partition operations the application actually runs. A benchmark repeating the same key only measures cache hits, not diverse ID distributions.

## 12. Designing workload mixes from business flows

Example e-commerce application:

| Operation | Normal (%) | Peak (%) | Target P99 |
|---|---:|---:|---:|
| GetProduct | 28 | 35 | 70 ms |
| ListOrdersByCustomer | 18 | 12 | 180 ms |
| CreateOrder | 10 | 14 | 350 ms |
| ReserveStockConditional | 12 | 18 | 200 ms |
| UpdateOrderStatus | 12 | 8 | 200 ms |
| SearchCatalog | 12 | 8 | 500 ms |
| ReportingAggregation | 5 | 3 | 3 s |
| Delete/TTL-related | 3 | 2 | Per contract |
| **Total** | **100** | **100** | |

If Candidate A uses a separate cache and search engine while Candidate B must run search/analytics directly on the transactional database, that is not an apples-to-apples comparison unless **architecture, cost, and request paths** are explicitly accounted for.

A user journey requires causal relationships:

~~~text
Browse product
 -> Reserve stock with condition
 -> Create Order + outbox
 -> Immediately GET Order
 -> Update status later
 -> Search projection catches up
~~~

The PoC measures both **end-to-end business latency** and individual database operations. A GET after POST cannot be counted as correct if it returns a stale 404 when the API promised read-your-writes.

## 13. Query shapes to test

- **Point lookup:** by full key.
- **Range scan:** by time, token/range, pagination.
- **Compound filter + sort:** must have an appropriate index.
- **Secondary-index lookup:** trades read benefit against write/storage cost.
- **Nested document query:** arrays/objects and projections.
- **Aggregations:** sum/count/group/distinct, fan-out.
- **Full-text/search/geo/vector:** if a real use case, may require a sidecar engine.
- **Graph traversal:** multi-hop, relationship-based reads.
- **Cross-partition operations:** transactions/consistency and contention.
- **Read merge:** combining multiple buckets/shards with stable ordering.

A PoC measuring only point lookups cannot inform a decision for a system that fetches the 20 newest Orders across 32 time buckets. You must account for query plans, fan-out, bytes transferred, merge CPU, and top-K correctness.

## 14. Write patterns to test

| Write | Risk |
|---|---|
| Insert unique key | Collision, index amplification, throttling |
| Partial update | Atomicity, lost update |
| Replace document | Overwrite under concurrent writes |
| Conditional write/CAS | Conflict retries and serial contention |
| Append event | Hot partition, time bucket growth |
| Increment counter | Non-idempotent retries |
| Batch write | Partial success and unprocessed entries |
| Multi-item transaction | Commit p99, limits, conflicts |
| Delete/TTL | Tombstones, cleanup, visibility |
| Upsert | Version constraints, duplicate intents |

For ordering, 100,000 writes/s does not matter if the system **cannot enforce stock >= 0**. You must generate concurrency targeting the same SKU/partition and verify the invariant against final state.

## 15. Offered load, completed load, and concurrency

Definitions:

- **Offered arrival rate:** requests/s the generator intends to send.
- **Completed throughput:** requests/s completed.
- **Concurrency:** number of requests currently in-flight/waiting.
- **Latency:** duration from scheduled/actual start to response/error/timeout.
- **Queue time:** waiting in threads, pools, network, server.

Example one-second snapshot:

~~~text
Offered:       4,000 requests/s
Success:       3,100 requests/s
Timeout:         850 requests/s
Rejected:         50 requests/s
~~~

In real measurements, use aligned windows and account for in-flight requests; do not assume the sum always equals offered rate in every short interval. Reporting only 3,100 successful throughput while hiding 900 failures misleads the selection.

### 15.1. Using Little's Law carefully

In steady state:

\[
L=\lambda W
\]

`L` is average work items in the system, `λ` is average throughput, and `W` is average residence time. At 2,000 requests/s and 50 ms average response time, average concurrency is about 100 requests.

This is a **steady-state average relationship**, not a formula for p99 or guaranteed-sufficient connection counts. When arrival rate exceeds service rate, queues grow and the system is no longer stable.

## 16. Open-loop, closed-loop, and coordinated omission

**Closed-loop:** each virtual user waits for a request to finish before sending the next; when the DB slows down, offered load automatically drops.

**Open-loop:** requests are scheduled by arrival rate, with bounded queues and safety limits. It reveals saturation clearly, though poorly controlled tests can cause overload.

~~~text
Closed-loop:
  100 users send -> wait -> next
  Slower server -> fewer arrivals.

Open-loop:
  2,000 arrivals/s
  Slower server -> backlog and timeouts rise.
~~~

A PoC should use both where appropriate: closed-loop for user journeys, open-loop for capacity/peak. Record scheduled start and actual result, not only latency of successful requests.

**Coordinated omission**: if the load generator waits on each slow request before issuing the next, an outage generates few samples, artificially lowering measured p99. Record offered/completed rates, timeouts, error budgets, scheduled-start latency, and success-only distributions clearly labeled.

## 17. Time-varying load and bursts

Real traffic has hourly/daily cycles and sudden spikes:

- Flash sale at 3× normal peak.
- Off-peak batch import/ETL.
- Thousands of clients reconnecting after deploy.
- Cache miss storm when a cache is flushed.
- Daily TTL/compaction/backup jobs.
- A tenant bulk-uploading many documents.
- Retry storm after a network hiccup.

A hypothetical time profile:

~~~text
00-05 min: warm-up at 30% peak
05-20 min: normal traffic 60%
20-35 min: sustained peak 100%
35-40 min: burst 300%
40-55 min: back to 100%, observe recovery
55-85 min: soak at 70%, background jobs active
~~~

A 30-second 3× burst differs from a 45-minute 3× burst. Use historical/forecast data—or explicitly state assumptions—to define **burst length, arrival shape, and recovery window**.

## 18. Correlations between operations

Requests do not arrive independently at random:

- A customer views multiple products before placing an order.
- Certain SKUs appear together in many carts.
- Customers create multiple orders close together.
- A large tenant imports records and immediately queries them.
- Payment webhooks update status after a few seconds.
- CDC/search projections lag behind the source.
- Privacy deletions occur in batches or via lifecycle rules.

A simulator can use a state machine:

~~~mermaid
flowchart TD
    A["Browse"] --> B{"Add to cart?"}
    B -->|Yes| C["Reserve stock"]
    B -->|No| A
    C --> D["Create Order"]
    D --> E["GET Order immediately"]
    E --> F["Fulfil and update later"]
    F --> G["Search/report projection"]
~~~

Each step has dependencies, expected statuses, deadlines, and assertions. **Independent random GET/PUT calls** do not simulate contention, retries, or read-after-write behavior of a real journey.

## 19. Fair comparison: same contract, not necessarily identical statements

Two NoSQL engines may have different defaults for replication, durability, consistency, compression, caching, and logging. Comparing defaults without fixing the contract favors whichever system **returns ACKs with weaker guarantees**.

Standardize or explicitly document:

| Factor | What Must Be Recorded |
|---|---|
| Dataset | Same seed, size, and distribution |
| Business operations | Same inputs, outputs, correctness assertions |
| Durability | What ACK means under the fault model |
| Read consistency | Equivalent freshness, read-your-writes |
| Index support | Queries return accurate results without dangerous full scans |
| Topology | Corresponding replicas, zones, network hops |
| Driver | Versions, pools, retries, serialization |
| Security | TLS/auth/encryption under the same policy |
| Infrastructure | Resource allocation, storage/IOPS/region |
| Warm-up | Cache state and background jobs |
| Dependencies | Whether sidecar cache/search/CDC/queue costs are included |
| Cost | Compute, storage, network, backup, license, and operations |

**Fairness does not mean forcing every engine into the same partition key or schema.** Document, wide-column, and key-value stores model data differently. Let each candidate use a **well-suited design for its strengths** to serve the same business flow, while disclosing added cost/complexity.

## 20. Comparing at fixed resources vs. fixed SLO budget

Two complementary experiment types:

1. **Fixed resources:** use normalized CPU/RAM/IOPS/network allocations to measure efficiency and bottlenecks.
2. **Fixed SLO/functional contract:** let each engine scale/tune to meet requirements, then compare total cost and complexity needed.

For example, Candidate A needs 3 nodes while B needs 5 nodes. If each node of A costs more than B, the compute bill might match; yet network egress, backup, multi-AZ replication, and on-call hours can still differ.

Do not compare 3 nodes of each and declare B unviable if Engine B recommends a different topology. Equally, do not give B 10 extra nodes without counting their cost. Reports should show **performance per resource** and **cost to meet SLO**.

## 21. Confounding factors in benchmarks

- VM sharing CPU with unrelated tasks.
- Kubernetes CPU throttling or pod rescheduling.
- Cloud disk/quota burst credits.
- Unequal cache warmth.
- One system running compaction/repair/backup while the other is idle.
- Different autoscaling reaction times.
- Unwarmed driver pools or JVM/JIT.
- Background index builds running on one candidate.
- Different cross-region/AZ network hops.
- Different dataset versions/seeds.
- Unlogged mid-run configuration changes.

Practices:

1. Record an environment/config fingerprint.
2. Use a sufficiently isolated environment to reduce noise.
3. Match warm-up, or include dedicated cold-start tests.
4. Repeat runs and alternate A/B order when appropriate.
5. Report variation, not just the single fastest run.
6. Log background events, GC, and autoscaling.
7. Classify infrastructure anomalies and mark runs inconclusive.
8. Never drop bad results from the report without explanation.

A PoC does not need a sterile laboratory, but it must have a **reproducible setup and telemetry**.

## 22. Topology must resemble production

Production plans for three AZs with replicas, API TLS, outbox, and backup; a single-node PoC sharing a VM with the load generator misses quorum/network/replication costs.

Example:

~~~text
Region R1:
  AZ-1: DB replica 1
  AZ-2: DB replica 2
  AZ-3: DB replica 3

Application:
  API pods across AZs
  real driver pooling and TLS

Supporting:
  metrics/logging, backup, CDC/search
~~~

Define:

- Replication factor/voting members/data placement.
- Read/write consistency/durability modes.
- Disk tier, I/O limits, memory, and NIC.
- App driver/client count and placement.
- Network hops/AZ latency.
- Backup/compaction/index/CDC overhead.
- Provider quotas and autoscaling.

Single-node microbenchmarks remain useful for debugging, but **do not base production HA decisions on them**.

## 23. Each candidate's data model is part of the PoC

An Order domain can be represented as:

- Document with embedded OrderItems.
- Two collections, Orders and OrderItems, with appropriate indexes.
- Wide-column partitioned by tenant/customer, clustered by time.
- Key-value point record plus secondary read projection.
- Separate search index for full text.
- Time buckets, salted shard keys for hot write streams.

For each candidate, define:

1. Partition/key strategy and cardinality.
2. Index/query plan for top access patterns.
3. Transaction/conditional-write model.
4. Denormalization and write fan-out.
5. TTL/tombstones/retention.
6. Tenant/auth boundaries.
7. Backup, CDC, and restore/migration plan.
8. Growth and hot-key mitigation.

A candidate losing due to a poorly designed PoC schema does not prove the engine is weak. Capture an ADR for schema choices, trade-offs, and tuning applied.

## 24. Inspect query plans instead of only checking output correctness

An order listing query:

~~~text
Input: tenant=t01, customer=c19, pageSize=20
Output: 20 newest Orders, stable tie-breaker
SLO: p99 <= 180ms at peak
~~~

If the system scans 1 million Orders and sorts in application code, it may look fast on 1,000 records yet fail to scale.

Record:

- Query/explain plan or equivalent.
- Rows scanned vs. returned.
- Read units, bytes, and round trips.
- Index coverage, write amplification.
- Number of partitions/shards touched.
- Client merge/sort CPU and memory.
- Pagination semantics under concurrent writes.
- Cold-cache and warm-cache p99.

**A query that works functionally is not automatically production-ready**, especially if speed relies on a tiny dataset fitting entirely in RAM.

## 25. Denormalization increases cost and convergence lag

An Order stored across multiple read models:

~~~text
ordersById/O1
ordersByCustomer/t01-c19/...
ordersByStatus/t01-PENDING/...
searchIndex/O1
~~~

When an Order moves from PENDING → CONFIRMED, the system may need to:

- Write the source Order.
- Update the customer view.
- Delete the PENDING status entry and insert the CONFIRMED entry.
- Emit an outbox event and update search.
- Invalidate caches.
- Handle retries, duplicate events, TTL, and delayed updates.

The PoC should count **total writes and bytes** triggered by a business operation, not just one primitive write. When failure occurs mid-way between projections, does the business read contract still hold?

An engine with native indexes may trade write/storage cost for lower application complexity; another engine requires custom projections/CDC. Factor both into solution TCO.

## 26. Seeded, manifest-driven reproducible data generators

Illustrative manifest:

~~~yaml
dataset:
  seed: 20261114
  domain: commerce-orders
  tenants: 2000
  customers: 1500000
  products: 400000
  orders: 80000000
  avgItemsPerOrder: 3.2
  sizes:
    smallPercent: 70
    mediumPercent: 25
    largePercent: 5
  skew:
    topOnePercentProductsReadShare: 45
    topTenantsWriteShare: 60
  recency:
    lastSevenDaysReadShare: 80
  retention:
    days: 90
    includeExpiredAndTombstoneStates: true
  numericPrecision: exact-integer-minor-units
  noRealPersonalData: true
~~~

This is a descriptive model, not a specific tool's input format. Real projects need:

- Generator version and fixed random seed.
- Logical/physical bytes, counts, indexes, compression.
- Post-generation distribution of record sizes/keys/ages.
- Stable business IDs for reconciliation.
- Optionally multiple seeds to test sensitivity, reporting each run accordingly.
- Isolation of synthetic data from production PII.
- Backfill/index-build timing included in initial load time.

A large yet uniform dataset does not become "representative" through row count alone.

## 27. Candidate-independent test oracle

An **oracle** specifies expected correctness:

- Every ACKed Order is readable according to the consistency contract.
- One idempotency key never produces two effects.
- Stock is always non-negative.
- Sum of OrderItems equals Order total in integer minor units.
- Zero cross-tenant data access.
- Privacy deletes remain effective after event replay.
- Pagination neither drops nor duplicates records per stated snapshot semantics.
- Search projections converge within the freshness window.
- TTL/retention retains nothing beyond policy.

If a shared bug sits inside the generator, both candidates could emit the same wrong output. The oracle should rely on **expected business facts** generated and stored independently, asserting against the authoritative source rather than merely checking that two databases return identical output.

## 28. Consistency/durability as acceptance criteria

| Operation | Contract | Test |
|---|---|---|
| Reserve last unit | Conditional atomic business invariant | 100 concurrent intents, no oversell |
| Create Order | Durable ACK per policy | Failover after ACK, no lost acknowledged Order |
| Read own Order | Read-your-writes | GET immediately after write ACK |
| Catalog browse | Bounded eventual staleness | Distribution of source→visible lag |
| Permission revoke | Security freshness policy | Deny revoked identity as contract requires |
| Analytics report | Snapshot/historical semantics | Stable counts and cutoff |
| Privacy delete | Propagation and suppression policy | Deletion not resurrected after replay |

Do not use abstract labels like "strong" or "eventual." Specify the **key/partition/transaction/index/region scope**, failure modes, and expected visibility.

## 29. Java: modeling workload as business intents

Example using Java records and interfaces to decouple intent from individual attempts; engine-specific adapters are not included:

~~~java
import java.time.Instant;

public enum Operation {
    GET_PRODUCT,
    LIST_ORDERS,
    CREATE_ORDER,
    RESERVE_STOCK,
    UPDATE_STATUS,
    DELETE_CUSTOMER
}

public record WorkloadIntent(
    String operationId,
    String tenantId,
    Operation operation,
    String targetKey,
    long expectedVersion,
    Instant scheduledAt
) {}

public enum Outcome {
    ACKNOWLEDGED, BUSINESS_REJECTED, UNKNOWN, ERROR
}

public record AttemptTrace(
    String operationId,
    int attempt,
    Outcome outcome,
    long latencyNanos,
    String errorClass
) {}

public interface NoSqlAdapter {
    AttemptTrace execute(WorkloadIntent intent) throws Exception;
}

public interface BusinessOracle {
    void assertFinalState(WorkloadIntent intent) throws Exception;
}
~~~

Benefits:

1. `operationId` stays stable across retries.
2. `tenantId` and `targetKey` shape distributions and hot keys.
3. `scheduledAt` measures latency from intended request issue time.
4. `expectedVersion` supports conditional semantics.
5. `Outcome.UNKNOWN` is not misclassified as a rejection.
6. `BusinessOracle` is independent of API success counters.

Each engine adapter encodes and queries in its native idiom, while preserving the same **operation logic and contract**.

## 30. Java: generator with tenant skew

Simple illustrative code. Does not model true Zipf; merely simulates hot tenants receiving higher selection probability:

~~~java
import java.util.SplittableRandom;

public final class TenantSampler {
    private final SplittableRandom random;
    private final int tenantCount;
    private final int hotTenantCount;
    private final double hotShare;

    public TenantSampler(
            long seed,
            int tenantCount,
            int hotTenantCount,
            double hotShare) {
        if (tenantCount < 1 ||
            hotTenantCount < 1 ||
            hotTenantCount > tenantCount ||
            hotShare < 0.0 || hotShare > 1.0) {
            throw new IllegalArgumentException("Invalid profile");
        }
        this.random = new SplittableRandom(seed);
        this.tenantCount = tenantCount;
        this.hotTenantCount = hotTenantCount;
        this.hotShare = hotShare;
    }

    public String nextTenant() {
        boolean chooseHot =
            random.nextDouble() < hotShare;
        int index;
        if (chooseHot) {
            index = random.nextInt(hotTenantCount);
        } else {
            index = random.nextInt(tenantCount);
        }
        return "tenant-" + index;
    }
}
~~~

**Technical note:** in this snippet, the hot group can also be selected in the `else` branch, so the actual share going to hot tenants is **higher than `hotShare`**. If you want exact `hotShare` for the hot group and the remainder for cold tenants, the `else` branch must draw IDs from `[hotTenantCount, tenantCount)`, handling the case where no cold tenants exist. This must be documented when comparing empirical profiles; you cannot simply label a parameter "45%" and assume the realized distribution matches.

Simplified pseudocode for an exact two-group split:

~~~text
if hotTenantCount == tenantCount:
    choose uniformly among all tenants
else if random() < requestedHotGroupShare:
    choose uniformly in [0, hotTenantCount)
else:
    choose uniformly in [hotTenantCount, tenantCount)
~~~

In a PoC, measure the **empirical histogram** after generation. The generator can also add correlations for customers, hot SKUs, time, record sizes, and bursts.

## 31. Load harness: log both inputs and outcomes

A measurement record:

~~~json
{
  "runId": "nosql-poc-a-r03",
  "candidate": "candidate-A",
  "workload": "mixed-peak",
  "intentId": "op-000019",
  "operation": "CREATE_ORDER",
  "scheduledAt": "2026-11-14T10:00:00.000Z",
  "startedAt": "2026-11-14T10:00:00.004Z",
  "finishedAt": "2026-11-14T10:00:00.118Z",
  "attempts": 2,
  "outcome": "ACKNOWLEDGED",
  "errorClass": null,
  "payloadBytes": 1280,
  "serverRole": "coordinator"
}
~~~

Fields serve to:

- Compute offered vs. completed throughput.
- Compute end-to-end latency from scheduled start and service latency from actual start.
- Inspect queue delay.
- Count attempts per logical intent.
- Distinguish rejected/timeout/unknown outcomes.
- Correlate with server metrics, config versions, and injected faults.

Do not log raw customer PII/credentials or full payment payloads. At high volume, use histograms and sampled traces while preserving **complete counters/errors** so tail failures are not missed.

## 32. Metric suite: latency is only one part

| Group | Metric |
|---|---|
| End user | p50/p95/p99, success rate, business outcome |
| Workload | Offered/completed ops/s, concurrency, queued/in-flight |
| Retry | Attempts/intent, timeout, throttling, backoff |
| Read | Rows scanned/returned, read units, fan-out, cache hit |
| Write | Write units, conditional conflicts, index updates |
| Storage | Disk bytes/IOPS/latency, compaction backlog, tombstones |
| Runtime | CPU, RSS/heap, GC, page faults, disk saturation |
| Cluster | Replica lag, quorum, election/rebalance/streaming |
| Query | Plan, index coverage, full scan, pagination |
| Consistency | Read-your-writes violations, staleness distribution |
| Correctness | Duplicates, missing acknowledged writes, invariant violations |
| Recovery | RPO/RTO, restore duration, CDC catch-up |
| Cost | Storage, compute, network, requests, backup, operations |

A pretty dashboard with low p50 yet rising **write conflicts/unknown outcomes** cannot be called a success. Reports must tie metrics to defined business intents and hard gates.

## 33. Multi-phase PoC execution instead of a single measurement

A run can be structured into phases:

~~~mermaid
flowchart TD
    A["Provision and validate topology"] --> B["Seed representative data"]
    B --> C["Verify schema and distributions"]
    C --> D["Warm-up / cold-start baseline"]
    D --> E["Normal workload"]
    E --> F["Steady peak workload"]
    F --> G["Burst and recovery"]
    G --> H["Long soak + maintenance"]
    H --> I["Fault and scale tests"]
    I --> J["Data reconciliation + restore"]
    J --> K["Collect evidence and decide"]
~~~

Each phase specifies:

- When it starts, duration, scope, and dataset.
- Offered arrival rate/concurrency, operation mix, seed.
- Stop/restart conditions for the run.
- Metrics and evidence to retain.
- No silent mid-measurement changes to configuration/topology.
- Criteria marking a run invalid or inconclusive.
- How to reset/re-seed before repeat runs.

A 30-second light-load run may miss compaction, GC, autoscaling, or cache exhaustion; equally, a long soak without a business oracle is insufficient.

## 34. Warm-up and cold-start must be measured separately

A freshly provisioned system behaves differently from one running for a day:

- Page cache lacks the hot working set.
- JVM/JIT is cold if the app/engine runs on the JVM.
- Connection pools are unpopulated.
- Compaction/index builds may still be settling.
- Managed capacity/autoscaling has not scaled to target.
- Driver DNS/topology discovery incurs cold-start cost.

Practice:

1. **Cold-start test:** measure time from deploy to serving requests and recovery after restart.
2. **Warm steady-state test:** let the workload stabilize long enough, then measure SLOs.
3. **Cache flush/test:** only if it is a designed failure scenario, never dropping one candidate's cache while another keeps its cache.
4. **State record:** record cache hit rate, memory working set, and index/compaction state during measurement.

Do not erase a product's cold-start penalty with infinite warm-up, nor compare Candidate A cold p99 against Candidate B warm p99. You may need both since production undergoes deploys and failovers.

## 35. Finding the saturation point in a controlled way

A **load staircase** identifies headroom:

~~~text
10% target peak -> stabilize and record.
30% target peak -> stabilize and record.
50% target peak -> stabilize and record.
75% target peak -> stabilize and record.
100% target peak -> stabilize and record.
125% target peak -> if safe.
150% target peak -> if safe.
Beyond -> stop when safety threshold reached.
~~~

At each step, record:

- Offered/completed throughput.
- Success/error/timeout rates.
- p95/p99 latency, queue/pool wait.
- CPU/disk/network saturation.
- Read/write units/throttling.
- Replica lag/GC/compaction.
- Hot partition/tenant fairness.
- Business correctness.

**The saturation point** is not necessarily the maximum QPS right before the process dies. It may be the first level where p99 breaches SLO, errors climb, write freshness misses target, or CPU/disk exceeds safe utilization thresholds.

### 35.1. Two throughput curve shapes

~~~text
A) Healthy scaling:
   Offered load ↑ -> completed throughput ↑
   Latency roughly stable until near capacity.

B) Saturation:
   Offered load ↑ -> completed throughput plateaus
   Queue, retries, p99 and timeouts ↑.
~~~

If retries generate additional physical work, server QPS can climb even though **completed business intents/s stop rising**. Measure value in completed **valid business operations**, not physical DB commands.

## 36. Percentiles, sample size, and statistics

In critical workloads, p99 matters because it reflects the tail, but:

- p99 of 100 samples reflects almost nothing beyond the last couple of cases.
- p99 of 1 million samples is statistically tighter, yet still requires the same workload.
- Different APIs need separate p99s—never lump point reads together with 3-second reports.
- Never compute a "global p99" by averaging per-minute p99s.
- Always report errors/timeouts alongside latency.
- Run-to-run variance can be large on noisy cloud infrastructure.
- Evaluate confidence/uncertainty rather than over-interpreting a meaningless 2 ms difference.

Reports should include:

| Metric | Example |
|---|---|
| Samples | 150,000 completed `CreateOrder` |
| Offered intents | 156,000 |
| Errors/timeouts | 6,000 |
| p50/p95/p99 successful calls | 42/120/310 ms |
| Scheduled-start p99 across all attempts | Computed per methodology |
| Repeated runs | 5 seeds or 5 runs |
| Range/variation | Per-run distribution, not cherry-picking the best run |
| Violation count | Requests exceeding deadline/SLO |

A comparison like "A p99 = 180 ms, B p99 = 185 ms" can be **inconclusive** if standard run-to-run noise is ±20 ms. Never declare certainty just because one run shows a smaller number.

## 37. Correctness under contention: testing goes beyond reading QPS numbers

For example, only 1 unit remains and 1,000 users click place order concurrently:

~~~text
Initial stock = 1
1,000 unique intent IDs attempt reserve 1.
Expected:
  at most one confirmed reservation
  final stock = 0 if one succeeds
  no duplicate charge per intent
~~~

Test:

1. Synchronize start to force contention.
2. Use the engine's conditional update/transaction mechanism.
3. Give each intent a stable ID.
4. Distinguish conflicts from transient timeouts.
5. Retry with the same ID when appropriate, under a bounded budget.
6. Once settled, read the authoritative source.
7. Verify stock, reservations, ledger, and outbox.
8. Repeat under node failover/packet loss.
9. Measure conditional success rate: do not expect all 1,000 to succeed.
10. Check latency and throughput of valid requests.

A system with low p99 that writes two reservations is a **correctness FAIL**.

## 38. Failover/chaos in PoC: validating beyond steady state

Candidates must be tested against the expected failure model:

- Loss of a replica/node in one AZ.
- Primary/leader step-down during in-flight writes.
- Network partition altering quorum/routing.
- Replica lag and read-after-write.
- Driver reconnect when DNS/topology changes.
- CDC consumer restart/lag.
- Backup restore or region failover per DR plan.
- Worker lease expiration and retry.
- Cache failover triggering a source miss storm.

Tag a set of **known business intent IDs** during the test and reconcile after the fault:

- Do acknowledged writes hold per the durability contract?
- Are timeouts classified as UNKNOWN rather than definitely failed?
- Do retries produce duplicate effects?
- Does a read-only fallback serve stale permissions/Orders?
- How quickly do p99 and availability recover?
- Do replicas and CDC converge once the node recovers?

**Never kill random production nodes** just to create a benchmark. Fault injection requires authorization, blast-radius bounds, cleanup, and stop thresholds.

## 39. Measuring recovery across multiple milestones

Example:

~~~text
T0: Inject node failure.
T1: Leader/quorum reconfigured.
T2: Driver discovers new topology.
T3: First correct new write acknowledged.
T4: API p99/errors return inside SLO.
T5: Replica and CDC lag return to safe levels.
~~~

Measure T1−T0, T2−T0, T3−T0, T4−T0, and T5−T0 separately. Leader election finishing in 5 seconds does not prove the application accepts valid writes at 5 seconds if drivers are still reconnecting or hitting backpressure.

An HA PoC should evaluate:

- Time-to-recover-availability.
- Error-budget burn during the fault window.
- Acknowledged-write safety.
- Data freshness and convergence.
- Recovery resource pressure.
- Operator intervention required.

## 40. Backup/restore and data recovery belong in the decision

A candidate with strong throughput that takes many hours to restore a few TiB may violate RTO.

Test:

1. Create a full backup at representative data scale.
2. Record consistency cut, metadata, checksums, and key references.
3. Restore into an isolated environment with matching topology/version.
4. Replay logs/PITR if required.
5. Restore indexes/schemas/roles/TTL and dependencies.
6. Run the business oracle against restored data.
7. Measure data transfer, index rebuild, replica resync, and app cutover.
8. Verify decryption keys and permissions in the DR region.
9. Verify privacy deletion/suppression after restore.
10. Report actual RPO/RTO and uncertainty.

**A `SUCCESS` backup job does not equal a recoverable system.** A physical snapshot on a single node does not by itself prove a globally consistent cluster backup.

## 41. Scale-out, scale-in, and rebalance

NoSQL is often chosen for scalability, so the PoC should not test only a single cluster size.

| Scenario | What to Measure |
|---|---|
| Scale 3 → 6 nodes | Duration, data movement, peak p99, and throughput |
| Scale-in 6 → 3 | Data drain, availability, safe utilization |
| Add a hot tenant | Skew, quotas, partition split |
| Change partition/bucket count | Migration/cursor/dual-read costs |
| Node failure during rebalance | Recovery and quorum |
| Autoscaling reaction | Time to new capacity, hysteresis |
| Add GSI/index | Backfill/load and write amplification |
| 3× schema/data growth | Index/cache/compaction and cost |

Adding nodes does not always scale throughput linearly. Hot keys/counters, coordinator bottlenecks, cross-shard networking, and global constraints can remain bottlenecks.

### 41.1. Elasticity has state-transition costs

A test run only **after scale-out completes** misses:

- Data bootstrapping/streaming.
- Rebalancing/repair.
- Cache cold starts.
- Index/replica rebuilds.
- Application reconnects.
- Temporary storage/network peaks.

Measure **time and cost to transition from old capacity to new capacity**, especially if the application relies on auto-recovery during sudden traffic spikes.

## 42. Soak testing: running long enough to surface slow-developing issues

A soak test over several hours/days (as required) can expose:

- Memory leaks/GC degradation.
- Steadily growing compaction backlogs.
- Disk fragmentation/tombstone bloat.
- Long-running scans pinning snapshot versions.
- Application connection leaks.
- Rising CDC backlog when consumers lag behind the source.
- Abnormal TTL cleanup behavior.
- Unexpected index/storage growth.
- Quota/burst credit exhaustion.
- Backup/repair colliding with peak load.

If long soaks cannot be run yet, explicitly note that **long-term stability is unverified**; you can simulate aged data/compaction and follow up with a production pilot, but never use a 10-minute test to extrapolate 2-year operational cost.

## 43. Security, compliance, and access control

Tests needed:

- Tenant isolation at both read and write paths.
- Service-identity RBAC/ACL/IAM.
- TLS/mTLS, certificate validation, credential rotation.
- Encryption at rest and KMS recovery.
- Secret handling keeping tokens out of logs.
- Network segmentation/public endpoint policy.
- Audit logs for write/delete/export/restore.
- Data residency and cross-region replication controls.
- TTL/deletion/retention, backup privacy suppression.
- Operator vs. application roles, least privilege.

Never benchmark a candidate with TLS/auth disabled and use those numbers as production expectations when production mandates security. **Security is part of the real workload configuration**, not an add-on after picking an engine.

## 44. Evaluate operability, not only developer APIs

A technology may make CRUD easy to write yet be painful to operate at target scale and SLA. The PoC should answer:

- How long do provisioning, upgrades, and config rollbacks take?
- What do patching/security updates and version compatibility look like?
- What automation exists for replica placement, repair, and rebalancing?
- Are backup/PITR/restore drills rehearsed?
- Which alerts expose hot partitions, lag, tombstones, and throttling?
- Can on-call distinguish application issues from DB issues?
- When queries slow down, are explain/trace/slow-query logs adequate?
- Are there managed service quotas or request burst limits?
- Can data be exported/migrated if exiting the product becomes necessary?
- Does the vendor support required versions, regions, and enterprise features?
- What does the current team need to learn, and how long until they operate it safely?
- Can config/driver changes be tested in CI/staging?

**Operational feasibility** covers incident steps, manual risk, team expertise, and on-call burden. "Managed" reduces certain duties but never removes responsibility for key design, schema, retries, IAM, backups, or application SLOs.

## 45. Developer experience and ability to model correctly

A PoC can ask two developer pairs to implement the same business flow:

1. Create/Update Order with preconditions.
2. List Orders by customer/time.
3. Update status and outbox.
4. Delete/TTL/restore a dataset.
5. Add a new query and corresponding index.
6. Handle transient errors, unknown commits, and idempotency.
7. Write integration tests with the official SDK.
8. Build dashboards/query tracing.

Measure:

- Time to working feature (without sacrificing correctness).
- LOC/complexity of query logic and manual denormalization.
- Number of places needing updates during schema evolution.
- Availability of client drivers for current runtimes/languages.
- Testability, mocks, local environment, tracing.
- Stability of contracts/cursors/query APIs.
- Learning curve for operators/developers.

Do not decide on LOC alone: terse code that breaks under concurrent writes is far riskier than slightly longer, verified code.

## 46. Cost: look at TCO, not just instance price lists

Total cost to consider:

\[
C_{\mathrm{TCO}} =
C_{\mathrm{compute}}+
C_{\mathrm{storage}}+
C_{\mathrm{requests}}+
C_{\mathrm{network}}+
C_{\mathrm{backup}}+
C_{\mathrm{observability}}+
C_{\mathrm{operations}}+
C_{\mathrm{migration}}+
C_{\mathrm{risk}}
\]

This is a **classification framework**, not a rigid accounting formula; terms may overlap depending on pricing models. Avoid double counting.

### 46.1. Commonly overlooked cost items

- Multiple replicas/AZs/regions and cross-region egress.
- Secondary indexes and replicated indexes.
- Write amplification from denormalized read models.
- Background compaction/repair/index builds.
- CDC/stream consumers and search engines.
- PITR/backup/cross-region object storage.
- Long-term retention, TTL cleanup, and compliance.
- Network requests, query planning, and serverless request units.
- Monitoring, logs/traces, backup restore drills.
- Operations/on-call/security patching.
- Migration/reindexing/application rewrites.
- Commitment discounts, quota/burst pricing, support tiers.
- Extra load hitting the source when cache hit rate drops.

The PoC should report cost at **equivalent workload and achieved SLOs**. Never extrapolate monthly cost from a 5-minute run while ignoring index/storage growth and operations.

## 47. Cost per business operation

Count real units:

~~~text
One CreateOrder journey:
  1 conditional stock update
  1 Order write
  1 Outbox write
  2 secondary-index updates
  1 GET read-after-write
  1 CDC event
  1 search projection update
~~~

At a business throughput of 1,000 Orders/s, physical writes/requests can be several times higher than 1,000. One candidate bills by request units while another bills by nodes/IOPS; comparisons must normalize to **valid, completed Orders** or **one million business journeys** meeting identical semantic requirements.

Example:

\[
\text{Cost per 1M orders}
=
\frac{\text{total attributable cost during measured window}}
{\text{valid completed orders}/1{,}000{,}000}
\]

Define a sufficiently long measurement window, amortization rules, and fixed-cost allocation. Never count failed or duplicate Orders as useful throughput.

## 48. Sensitivity analysis: what happens if assumptions are wrong?

A choice is only sound if you understand **which assumptions it is sensitive to**.

Build a sensitivity matrix:

| Variable | Baseline | Stress |
|---|---:|---:|
| Dataset | 1× | 3× and 10× forecast |
| Offered QPS | 1× | 2×/5× |
| Hot-key share | 10% | 40% |
| Largest tenant share | 20% | 60% |
| Average record size | 1 KiB | 4 KiB |
| Read/write ratio | 80/20 | 40/60 |
| TTL/retention | 30 days | 180 days |
| Replica count | 3 | 5 with one node lost |
| Search freshness | 30 s | 5 s |
| Query complexity | Point lookup | Cross-partition aggregate |

You do not need to test all \(2^{10}\) combinations if budget prevents it. Choose **risk-driven experiments**, such as hot-key × burst, TTL × compaction, failover × write contention, and scale-out × CDC.

Results should reveal: if the largest tenant grows from 20% to 60%, which candidate needs a data model redesign? Does changing the partition key force a migration/reindex? A technology with low upfront cost can carry an extremely high **re-architecture cost** when assumptions miss.

## 49. Estimating migration and rollout feasibility

Selecting a candidate does not end at "it runs in a fresh environment." If existing data is live, test:

- Extract/backfill speed and cost from the source.
- Data type/schema transformation fidelity.
- CDC handoff from snapshot to live stream.
- Index/constraint creation on the target.
- Shadow/canary reads and reconciliation.
- In-flight write cutover/unknown outcomes.
- Idempotency and cross-source operation IDs.
- Reverse sync/rollback feasibility after target writes begin.
- Downtime windows and source/target capacity.
- Old-resource decommissioning with backup/privacy safeguards.

An engine requiring major data-model refactoring to hit SLOs might still pay off long term, but **migration cost/risk** must be weighed before choosing. Never treat importing a static 1 GiB file as proof of production cutover readiness.

## 50. Two-tier candidate evaluation

### 50.1. Tier 1: hard gates

Each candidate gets a status:

- **PASS:** verified evidence meeting the requirement.
- **FAIL:** verified evidence of violation.
- **INCONCLUSIVE:** insufficient data or invalid test.
- **NOT_APPLICABLE:** requirement does not apply, with rationale.

A candidate that **FAILS** a hard gate cannot be rescued by a high weighted score. An **INCONCLUSIVE** candidate must never default to PASS.

### 50.2. Tier 2: weighted trade-offs once qualified

Hypothetical example:

| Criterion | Weight | Candidate A (1–5) | Candidate B (1–5) |
|---|---:|---:|---:|
| Normal/peak performance | 20% | 4 | 5 |
| Operational resilience | 20% | 5 | 3 |
| Data-model fit | 20% | 4 | 4 |
| Cost to meet SLO | 15% | 3 | 4 |
| Team maintainability | 15% | 5 | 2 |
| Migration effort | 10% | 4 | 2 |
| **Total** | **100%** | **4.20** | **3.50** |

Illustrative scores: Candidate A = 0.2×4 + 0.2×5 + 0.2×4 + 0.15×3 + 0.15×5 + 0.1×4 = 4.20. Candidate B = 0.2×5 + 0.2×3 + 0.2×4 + 0.15×4 + 0.15×2 + 0.1×2 = 3.50. **A scoring table is only meaningful when each score has evidence and formulas are applied consistently**; totals in illustrative rows must be computed via the chosen formula, never entered manually by gut feel.

To avoid subjective weights, you can present a **Pareto frontier**: which technologies trade cost for latency or operational simplicity for flexibility. Still, hard gates come first.

## 51. When results are close: do not force a "winner"

Two candidates may pass all hard gates with p99 differing by just a few milliseconds inside the noise floor, small TCO gaps, and one fitting the team's skills better.

Valid conclusions include:

- Both are viable; choose the easier one to operate.
- PoC lacks multi-region/backup evidence; run a targeted pilot next.
- Candidate A fits the transactional core while Candidate B fits search/events; adopt polyglot persistence while explicitly noting added complexity.
- Do not migrate yet because benefits do not outweigh migration cost/risk.
- Pick the cheaper option at current load with a re-evaluation trigger when hot tenants pass a threshold.

A high-quality PoC **does not have to crown a single supreme product**. Its job is to reduce uncertainty and establish credible trade-offs.

## 52. GO/NO-GO rules including unknown states

Example hard-gate decision:

~~~text
GO if all are true:
  1. Critical queries meet SLO at normal and peak.
  2. No acknowledged-write loss or duplicate business effect.
  3. Tenant isolation and privacy tests pass.
  4. Replica/node failure recovery within agreed budget.
  5. Restore drill meets RPO/RTO and correctness.
  6. Target capacity has documented headroom.
  7. Cost at target SLO fits business budget.
  8. Migration/rollback risk is acceptable.

NO-GO if any mandatory gate fails.
INCONCLUSIVE if critical evidence is missing or invalid.
~~~

Explicitly name **decision owners** (engineering lead, SRE/DBA, security/compliance, product/business sponsor), risk acceptance sign-offs, and review dates. Never let a composite score substitute for explicit sign-off on correctness risks.

## 53. Case study: three NoSQL models running the same CRUD with different fit

Suppose an Orders/Inventory system evaluates:

- **Candidate D:** document store with flexible indexes.
- **Candidate W:** wide-column store optimized for partition/clustering-key queries.
- **Candidate K:** managed key-value/document service with request/capacity-based pricing.

These are **three hypothetical models**, not real evaluations of any actual product.

### 53.1. Shared dataset and workload

~~~text
50 million Orders
2 million Customers
250,000 Products
5% large Orders, 20% medium, 75% small
Top 1% product keys receive 40% reads
One tenant produces 35% writes

Normal:        2,000 business ops/s
Peak:          6,000 business ops/s
Flash burst:  12,000 business ops/s for 3 minutes

Critical paths:
  CreateOrder, ReserveStock, GetOrder, ListOrders
~~~

Compare normal/peak/burst, tenant size, cold/warm reads, and business invariants under the same contract.

### 53.2. Purely hypothetical results

| Test | Candidate D | Candidate W | Candidate K |
|---|---|---|---|
| CreateOrder p99 peak | 240 ms | 190 ms | 220 ms |
| ListOrders p99 peak | 160 ms | 140 ms | 175 ms |
| Checkout invariant | PASS | PASS | PASS |
| Hot SKU contention | PASS | FAIL | PASS |
| One-node failure safety | PASS | PASS | PASS per contract |
| Restore RTO 60 min | PASS | FAIL, 110 min | PASS, 45 min |
| Tenant isolation | PASS | PASS | PASS |
| Relative TCO index | 1.00 | 0.88 | 1.12 |
| Migration complexity | Medium | High | Low–medium |

Although Candidate W had the lowest p99 and best TCO in this hypothetical table, it **FAILED hard gates** on hot-SKU contention and RTO, making it NO-GO under the tested configuration. Candidates D and K remain viable; choose between them based on cost, operations, and change risk.

Do not generalize a hypothetical table into real claims about document/wide-column/managed NoSQL products. The table illustrates that **hard gates take precedence over weighted scores**.

### 53.3. Allowing bounded, fair tuning

If W fails on a hot partition, you can try time buckets, salt keys, or a different reservation design. However, you must record:

- How much does query fan-out grow?
- How is the stock invariant still guaranteed?
- How extensively must schema/index/update code change?
- Do data migration/cutover costs increase?
- After tuning, re-benchmark **all affected operations**.
- Give every candidate an appropriate, equal tuning budget/timebox.

Never spend all your time optimizing a favorite candidate and compare it against an untuned default configuration of another.

## 54. Experiment specification template for repeatable runs

~~~yaml
experiment:
  id: nosql-poc-peak-v1
  owner: backend-reliability
  question: "Can candidate meet checkout and order-list SLO?"
  candidates: [document-candidate, wide-column-candidate]
  hardGates:
    noOversell: true
    noAcknowledgedWriteLoss: true
    tenantIsolation: true
  dataset:
    manifestRef: orders-v3
    seed: 20261114
    orders: 50000000
    hotTenants: true
    ttlAndTombstones: true
  workload:
    profileRef: mixed-peak-v2
    arrivalModel: open-loop-bounded
    offeredBusinessOpsPerSecond: 6000
    durationMinutes: 30
    mix:
      createOrder: 15
      reserveStock: 20
      listOrders: 20
      getOrder: 35
      deleteAndMaintenance: 10
  sLO:
    createOrderP99Ms: 350
    listOrdersP99Ms: 180
    maxCriticalCorrectnessViolations: 0
  metrics:
    - offered-and-completed-ops
    - error-and-timeout-count
    - latency-by-operation
    - retries-per-business-intent
    - disk-cpu-network
    - replica-and-index-lag
    - correctness-oracle
    - estimated-cost
  repetitions: 3
  stop:
    noQuorum: true
    criticalInvariantViolation: true
    tenantLeakage: true
  artifacts:
    - run-metadata
    - metrics
    - traces
    - oracle-results
    - config-fingerprint
    - cost-model
~~~

This is a **documentation template**, not valid input for any specific benchmark tool. You still need to implement adapters, secret handling, environment protection, and versioned result storage.

## 55. PoC runbook from requirements to decision

**Phase A — Problem definition**

1. List critical business operations and queries.
2. Define hard gates, SLOs, and business correctness assertions.
3. Select candidates based on real architectural requirements.
4. Write falsifiable hypotheses.
5. Agree on testing budget, owner, and decision date.

**Phase B — Data and environment**

6. Collect approved production profiles without copying PII into tests.
7. Generate seeded synthetic data matching skew/age/size distributions.
8. Design candidate-appropriate partitions/indexes/schemas.
9. Provision replicas, AZ placement, TLS/IAM, observability, and backups.
10. Record fingerprints and metadata for dataset/topology.

**Phase C — Benchmark and correctness**

11. Verify semantic correctness before measuring throughput.
12. Run normal, warm/cold, peak, and burst tests with explicit offered rates.
13. Test hot-key contention and session/read-your-writes.
14. Run soak tests alongside compaction/index/CDC/background maintenance.
15. Test failover and reconcile operation IDs.
16. Test restore/recovery and privacy/security.
17. Test scale-out/rebalance if the business roadmap needs it.
18. Repeat runs and save latency/errors/metrics/cost.

**Phase D — Decision**

19. Evaluate hard gates as PASS/FAIL/INCONCLUSIVE.
20. Compute cost at equivalent SLO and load.
21. Compare operations, developer ergonomics, and migration risk.
22. Document results, limitations, and alternatives in a decision record.
23. Choose GO/NO-GO/next pilot with an assigned owner.
24. Define triggers to re-evaluate when workloads change.

The destination is not a pretty chart, but an **evidence-backed decision with re-testable conditions**.

## 56. Failure story: tiny benchmark keeps all data in cache

A team generates 100,000 Orders (~0.5 GiB), runs point reads, and sees a candidate reach 100,000 ops/s. Cluster cache vastly exceeds the dataset, so nearly all reads hit RAM. Production expects 500 million Orders, up to 1 TiB of indexes, and a 100 GiB hot working set.

Gaps:

- No cold reads or index scans.
- Does not preserve realistic working-set/cache ratios.
- No concurrent compaction.
- No cross-AZ network/replication cost.
- Fails to model very large tenants.
- No bursts causing cache churn.

Remediation: test a dataset exceeding the cache budget with realistic locality and cold reads, then measure index/CPU/disk I/O. If budget blocks full-scale testing, explicitly state the **unverified extrapolation range** and measure intermediate steps to check trends rather than assuming linearity.

## 57. Failure story: uniform keys hide hot partitions

A benchmark creates 10 million uniform IDs and achieves 20,000 writes/s at only 40% average cluster CPU. Yet production sees a flash-sale SKU receiving 4,000 conditional decrements/s against a single business item.

The system can suffer:

- Hot keys driving high serial contention.
- Conditional-write conflicts and retries.
- Partition throttling despite low global CPU.
- Steep checkout p99 spikes.
- Counting physical retry attempts instead of valid reservations.
- Forced inventory reservation redesign (sharding/escrow/token pre-allocation) introducing new correctness risks.

Remediation:

1. Test uniform **and** Zipf/hot-key profiles.
2. Focus concurrent writes onto the same item.
3. Monitor per-key/partition metrics or equivalent signals.
4. Count valid business outcomes; never count failed retries as successes.
5. Verify stock invariants and idempotency.
6. Measure the cost of any proposed bucketing/escrow scheme.

## 58. Failure story: measuring cost by QPS alone

Candidate A serves `ListOrders` with a single indexed query. Candidate B must fan out across 12 buckets, merge/sort in the app, and update two denormalized indexes on write.

Both hit 5,000 **logical queries/s**, yet differ drastically in:

- Physical requests per logical operation.
- Bytes scanned vs. bytes returned.
- Cache hit rate and hot partitions.
- Cross-AZ network bytes.
- Application merge CPU and memory.
- Write amplification and index growth.
- Retry/throttled request volume.
- Serverless capacity/IOPS bills.
- CDC/search/maintenance overhead.

For a fair comparison, compute **cost per valid business journey** and TCO to meet the same SLO, not just per-node list prices.

## 59. Post-PoC risk register

A PoC rarely eliminates every uncertainty. Track:

| Risk | Existing Evidence | Uncertainty Level | Action |
|---|---|---|---|
| Peak-season hot key | Tested 2× traffic | 5× peak unverified | Controlled burst pilot |
| 10 TiB restore | 1 TiB restore passed | 10 TiB duration unknown | Larger-scale benchmark test |
| Multi-region writes | Local region tested only | Conflict policy unclear | Define contract and fault test |
| TTL/compaction | 2-hour soak | 90-day retention not modeled | Pre-seed aged records, extended soak |
| Tenant isolation | Tests pass | Admin export perms unchecked | Security review |
| Cost | Resource estimate | Egress/backup variance | Sensitivity model |
| Migration | Static backfill passed | Live CDC/cutover untested | Isolated cutover rehearsal |

Status values should be **RESOLVED, ACCEPTED_RISK, ACTION_REQUIRED, BLOCKER** with an owner and due date. Never turn "untested" into "default PASS."

### 59.1. INCONCLUSIVE is not a technology failure

If a misconfigured test-network fault controller breaks both candidates, or the load generator saturates CPU before the database does, that is an **experiment limitation**. Fix the harness and rerun; do not blame the engine. Conversely, if a candidate fails because a core query pattern is unsupported, do not erase the evidence by rewriting business requirements after seeing the numbers.

## 60. Common misconceptions

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "Highest QPS is best" | Query mix and correctness unmeasured | Contract + business operations |
| "A CRUD demo finishes the PoC" | Lacks load, failover, restore | Risk-driven test plan |
| "Same row count means representative data" | Skew/size/age/cardinality differ | Representative profiles |
| "Uniform random equals real traffic" | Misses hot keys and tenant skew | Distribution-driven generator |
| "100× smaller than prod scales linearly" | Cache/compaction/indexes behave nonlinearly | Scale and sensitivity tests |
| "Keep old schema across engines for fairness" | Data models follow different access patterns | Comparable logical contracts |
| "Turning off TLS in benchmarks is fine" | Production cost/latency differ | Same security requirements |
| "One node suffices to evaluate HA" | Missing quorum/replication | Production-like topology |
| "All requests carry equal weight" | Critical checkout differs from reporting | Per-operation SLO |
| "Success-only p99 is enough" | Drops errors/timeouts | Full attempt reporting |
| "Closed-loop is unbiased" | Coordinated omission | Scheduled arrivals + errors |
| "DB throughput equals business throughput" | Fan-out, retries, projections | Valid business ops |
| "NoSQL scales linearly with added nodes" | Hot keys/global invariants bottleneck | Scale test and hotspot test |
| "Good latency means correct data" | Stale reads/oversell | Consistency oracle |
| "Enabled backups mean RTO is met" | Unrehearsed restore | Measured recovery |
| "One benchmark run is enough" | Noisy neighbor/run variance | Repetitions and uncertainty |
| "Server price equals TCO" | Storage, egress, ops, migration | Full cost model |
| "Managed means no DBA/SRE needed" | Key design, IAM, backup, SLO still needed | Operational ownership |
| "Missing test data can still PASS" | Hard gate lacks evidence | INCONCLUSIVE |
| "High total score rescues a data bug" | Correctness is a hard gate | Gate before scoring |
| "PoC must pick one winner" | Candidates may tie or need more evidence | Decision with uncertainty |
| "Test failover in prod to move faster" | Data and user risk | Isolated or approved scope |
| "A working query plan is enough" | Full scans degrade nonlinearly | Explain/IO/fan-out |
| "Endlessly tuning one candidate is fair" | Unequal tuning budgets/timeboxes | Controlled iteration |
| "Same consistency API name means same guarantee" | Scope and failure semantics differ | Contract-specific tests |
| "Skip TTL/deletes since it is just cleanup" | Retention and privacy are functional requirements | Data lifecycle in PoC |
| "Pretty idle metrics prove peak readiness" | No saturation/backlog | Load staircase |
| "Successful pilot means no rollback needed" | Migration and future load remain risky | Recovery/stop plan |

## 61. Exercise A — Designing a dataset for a NoSQL PoC

Suppose a system has:

~~~text
200 tenants
5,000,000 Order records
100,000 Product records
Order size: 0.5 KiB to 32 KiB
One tenant stores 40% of Orders
Top 2% Products receive 50% reads
90% Order reads target last 30 days
Orders older than 180 days are archived/deleted by policy
~~~

Tasks:

1. Write the dataset manifest and fixed random seed.
2. Distribute record counts across large/medium/small tenants.
3. Use a skewed generator for product keys instead of uniform random.
4. Generate timestamps with recency locality.
5. Generate varied Order sizes and nested items.
6. Create consistent index/query inputs across candidates.
7. Include updated/deleted/TTL records and outbox state.
8. Preserve exact monetary and timestamp types.
9. Ensure data is strictly synthetic with zero real PII.
10. Add an empirical histogram check after seeding.
11. Calculate the target working set and cache ratio for tests.
12. List at least three dataset limitations compared to production.

**Expected output:** manifest, pseudocode/Java generator, profile histogram, and assumptions document.

## 62. Exercise B — Designing workload and acceptance criteria

System requirements:

~~~text
Normal: 1,500 business ops/s
Peak:   4,500 business ops/s
Burst:  9,000 business ops/s for 2 minutes
Critical API: checkout p99 <= 300ms
Noncritical read: p99 <= 500ms
Read-your-writes is mandatory for Order details
No acknowledged Order loss; no duplicate payment charge
~~~

Design:

1. Normal and peak operation mix tables.
2. Data-key distributions/hot tenants and hot SKUs.
3. Open-loop vs. closed-loop load for each scenario?
4. Concurrency/backpressure and timeout budgets.
5. Warm-up, steady peak, burst, soak, and recovery windows.
6. Oracle for acknowledged Orders and idempotency.
7. Contention tests for conditional stock writes.
8. Failover while a request is committing and its ACK is lost.
9. Client/DB/CDC/replica/tenant metrics to collect.
10. GO/NO-GO thresholds, sample counts, and owners.
11. Environment protection and cleanup plan.
12. Formula for cost per valid checkout journey.

## 63. Exercise C — Analyzing hypothetical PoC results

Two candidates ran against the validated dataset:

| Metric | Candidate A | Candidate B |
|---|---:|---:|
| Peak offered requests/s | 6,000 | 6,000 |
| Peak completed valid requests/s | 5,820 | 5,900 |
| Checkout success-only p99 | 260 ms | 220 ms |
| Timeout/error % | 2.8% | 1.5% |
| Hot-key oversell violations | 0 | 2 |
| Tenant isolation test | PASS | PASS |
| Backup restore time | 48 min | 42 min |
| RTO threshold | 60 min | 60 min |
| TCO relative index | 1.0 | 0.9 |
| Failover ACKed loss | 0 | 0 |

Questions:

1. Which candidate currently passes hard gates? Why?
2. Why can B still be NO-GO despite better p99 and TCO?
3. Must success-only p99 be read alongside errors and offered load?
4. Do the two error percentages match the request counts?
5. Could the oversell check be an oracle bug or a real defect? How would you verify?
6. Does A already have enough capacity headroom for a 9,000 requests/s burst?
7. Were the 48/42-minute RTO figures measured end-to-end or only raw byte copy?
8. If B fixes oversell via contended CAS, which tests must be re-run?
9. How should team operations and migration cost be factored in?
10. Write a three-part conclusion: verified facts, remaining risks, proposed action.

**Hint:** Any "no oversell" violation is a hard blocker for B before considering total score. Still, B can be retested with a valid model if a clear fix exists and timebox permits.

## 64. Evidence bundle to preserve for reproducibility

A solid PoC should produce at least:

| Artifact | Contents |
|---|---|
| **Decision brief** | Problem, candidates, selection, conditions |
| **Requirements matrix** | Hard gates, SLOs, soft criteria, and owners |
| **Hypothesis registry** | Conditions, measurement method, results, confidence |
| **Dataset manifest** | Generator version, seed, counts, bytes, skew, TTL |
| **Workload profile** | Arrival process, mix, hot-key distribution, durations |
| **Schema/index ADR** | Key strategy, query plan, write fan-out, caveats |
| **Environment fingerprint** | Engine/SDK versions, topology, AZs, resources, settings |
| **Run logs/results** | Start/end, metrics, errors, repeats, inconclusive runs |
| **Correctness report** | Idempotency, invariants, freshness, data comparison |
| **Fault/restore results** | RPO/RTO, client recovery, backup, and failover |
| **Cost model** | Billable units, TCO assumptions, scaling sensitivity |
| **Risk register** | Gaps, owners, mitigations, decision deadlines |
| **Migration plan** | Backfill/CDC/cutover/rollback/forward-repair |
| **Approval record** | Risk sign-off owners and pilot conditions |

Artifacts can live in various formats, provided they are referenced by explicit ID/version. Never publish raw PII, credentials, or cluster access tokens in reports.

A PoC report should answer: **"If someone else provisions the same data and configuration, can they repeat the tests, verify the hypotheses, and understand why we chose this solution?"**

## 65. Self-check questions

1. How does a PoC differ from a CRUD demo?
2. Is a benchmark the whole PoC or one part of it?
3. When should a result be marked INCONCLUSIVE rather than PASS?
4. Why write hypotheses with explicit measurable conditions?
5. How does a hard gate differ from a weighted criterion?
6. How can high QPS hide a business logic error?
7. Why does equal row count alone not make a dataset representative?
8. How do working set and total logical data differ?
9. What gets hidden when the cache fits the entire test dataset?
10. How do hot-key distributions affect partition performance?
11. How does tenant skew create noisy neighbors?
12. Why preserve realistic data-age ratios?
13. When must deletes/TTL/tombstones be included in a PoC?
14. Why does sampling only the newest 10,000 rows introduce bias?
15. Why does hashing emails not guarantee anonymization by itself?
16. Which fields belong in an access-pattern catalog?
17. How does a percentage query mix differ from a journey mix?
18. Why measure READ-your-WRITES together with POST?
19. Do point reads represent range/fan-out queries?
20. How do index read benefits trade off against write/storage costs?
21. How does a conditional write differ from a blind overwrite?
22. How do offered throughput and completed throughput differ?
23. Is concurrency equivalent to offered QPS?
24. Under what assumption does Little's Law apply?
25. How do open-loop and closed-loop load generators differ?
26. How does coordinated omission skew conclusions?
27. What consequences can sustained bursts trigger?
28. Why do independent random requests miss correlations?
29. Is benchmark fairness about identical schemas or identical business contracts?
30. How do fixed-resource and fixed-budget/SLO comparisons differ?
31. Which noise sources cause p99 to fluctuate?
32. Why can a single-node topology never prove HA?
33. Is it still a fair comparison if one candidate requires a different data model?
34. When a query must do a full scan, what must the PoC measure?
35. Why does denormalization increase write fan-out?
36. Why must a synthetic generator record its seed and manifest?
37. What is a database-independent test oracle?
38. Why can data correctness not be checked by record counts alone?
39. Which scopes must a consistency contract specify?
40. How does a load staircase locate the saturation point?
41. What happens to p99's meaning when timeouts are excluded from samples?
42. Is a 2 ms difference always statistically meaningful?
43. Which invariant should a hot-SKU test verify?
44. How must acknowledged writes be verified across failovers?
45. Why does election time differ from user-facing recovery time?
46. What must a restore drill cover beyond copying bytes?
47. What temporary costs accompany scale-out?
48. What issues do soak tests catch that short runs miss?
49. Does toggling security on/off make benchmarks unfair?
50. Does operational readiness affect a NoSQL selection decision?
51. Which major TCO items are commonly forgotten?
52. Why compute cost per valid business journey?
53. What decisions does sensitivity analysis inform?
54. For live migrations, is a one-time backfill enough?
55. Why must reverse sync/failback be designed upfront?
56. Can a candidate that FAILS a hard gate win via total score?
57. Can two candidates both qualify?
58. Why can hypothetical case studies not substitute for real product benchmarks?
59. Which artifacts should accompany every result for reproducibility?
60. What should the re-evaluation trigger be when real workload grows 3×?

## 66. Summary: a feasible PoC is representative and decision-oriented

In **NoSQL evaluation and selection**, the hardest part is not scripting a million requests—it is choosing the exact **hypotheses, data, and business operations** whose outcomes will change the decision. A fast benchmark using uniform keys, cache-resident data, and zero correctness checks can lead to worse decisions than running no benchmark at all.

A trustworthy process:

~~~text
1. Start from business goals, access patterns, and hard gates.
2. Define SLOs, consistency/durability, and correctness assertions.
3. Select candidates and write falsifiable hypotheses.
4. Gather approved data/load profiles while protecting privacy.
5. Generate data with representative size, skew, age, and lifecycle.
6. Design schema/partitions/indexes suited to each engine.
7. Provision production-like topology, TLS/IAM, replicas, and recovery.
8. Run workload mixes with correlation, hot keys, bursts, and concurrency.
9. Measure offered/completed rates, p95/p99, errors, retries, and queues.
10. Measure resource saturation, query plans, and write/read amplification.
11. Run contention, failure, scale-out, soak, and backup/restore tests.
12. Reconcile business intents, idempotency, security, and freshness.
13. Compute TCO at equivalent SLOs, including migration/ops/risk.
14. Repeat runs and report uncertainty alongside unverified gaps.
15. Enforce hard gates first, then weigh trade-offs/criteria.
16. Store the decision record, artifacts, risk owners, and pilot next steps.
~~~

A good PoC does not have to crown an absolute technological winner. It must clarify **which candidate meets specific requirements**, the conditions under which it stops fitting, and what cost/risk the organization accepts.

**Core principle:** *Trust a NoSQL selection conclusion only when input data, load, and failure scenarios adequately represent the system being built; measurements reflect valid business outcomes; and someone else can reproduce the results using the same contract, configuration, and methodology.* That is the difference between a quick demo and a feasible PoC fit for architectural decisions.













