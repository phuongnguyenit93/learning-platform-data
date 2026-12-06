# Defining Benchmark Criteria Before Deciding on a Solution

## 1. Benchmarking Is Part of Architectural Decision-Making

In a Java project accessing NoSQL stores, teams often make statements like "Redis is fast", "Cassandra handles writes well", "MongoDB is flexible", or "Neo4j fits relationships". Such claims only help **build a shortlist of candidates**. They do not prove which candidate satisfies application behavior when data grows, concurrent users spike, or a storage node fails.

For the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we learn how to choose drivers and design reads/writes across document, key-value, wide-column, and graph models—while considering indexes, consistency, transactions, scaling, and error handling. Therefore, **defining benchmark criteria before deciding on a solution** must answer three questions:

1. **Is it correct?** Does the solution preserve business invariants, consistency levels, security, and committed recovery requirements?
2. **Is it good enough?** At projected load and dataset size, do latency, throughput, error rate, storage footprint, and cost stay within allowed limits?
3. **How do we prove it?** What experiment has clear enough data, conditions, measurements, and pass/fail rules for someone else to reproduce?

The goal of benchmarking is not finding "the fastest database" in the abstract, but **eliminating options that violate constraints** and collecting evidence to compare the remaining candidates.

> **Rule:** Write acceptance thresholds and measurement methods **before** looking at benchmark numbers. Adjusting thresholds after seeing results makes it far too easy to rationalize a favorite product.

## 2. Start from Business Contracts, Not Benchmarks

Consider a shipment tracking system written in Java. The application needs to:

- Look up a package's status by `shipmentId`.
- List scan events in a warehouse by `warehouseId` and time range.
- Record new statuses from scanning devices; an event may be resent when networks are unstable.
- Find connecting routes from warehouse A to warehouse B, potentially passing through multiple hubs.
- Preserve confirmed history and restore service after an outage.

Do not turn these requirements into "we must deploy MongoDB, Redis, Cassandra, and Neo4j". First, translate them into **observable operations and conditions**:

| Test ID | Business Task | Input → Output | Characteristics to Measure |
| --- | --- | --- | --- |
| R1 | View one shipment | `shipmentId` → status, last updated timestamp, summary info | Key lookup, freshness, hot keys |
| R2 | View warehouse scan history | `warehouseId`, time range, cursor → 50 latest events | Filtering, ordering, pagination, large partitions |
| W1 | Record scan event | `eventId`, `shipmentId`, timestamp, status → acknowledgement | Write volume, duplicates, retries, durability |
| W2 | Transition shipment state | Current status + valid transition → new status | Concurrent writes, conditional updates, invariants |
| G1 | Find shipping routes | Origin warehouse, destination warehouse, route constraints → path list | Traversal hops, branching factor, result limits |

For example, with **W1**, event delivery from scanners may use *at-least-once* semantics. Consequently, **the same `eventId` must never create two business events**, even if the first request succeeded yet the response was lost. This is a correctness test, not a speed metric.

For **R2**, "view events by warehouse" must specify date bounds, descending chronological order, stable pagination keys, and access permissions. Otherwise, candidates could be evaluated using different queries, making results incomparable.

## 3. Separate Mandatory Gates from Optimization Goals

Two categories of criteria must be published directly in the test plan:

- **Hard gates:** failing even one disqualifies the solution from production, regardless of high benchmark scores. For example: zero loss of acknowledged events within committed scope, no duplicate business events, and zero cross-tenant data leaks.
- **Performance and operational targets:** can be compared across candidates after passing hard gates—such as latency, cost, operational effort, and scaling headroom.

Distinguish **SLO** (service quality objective set by the team), **SLA** (service commitment to consumers, if applicable), and **benchmark thresholds** (specific pass conditions in an experiment). Meeting an SLO in a test environment does not automatically prove the system meets an SLA under all real-world conditions.

### 3.1. Example Criteria Set for a Hypothetical System

The table below contains **illustrative values for design practice only** and is by no means guaranteed performance of MongoDB, Redis, Cassandra, or Neo4j.

| Criterion | Illustrative Scope and Threshold | Measurement or Verification Method | Category |
| --- | --- | --- | --- |
| W1 Correctness | Duplicate `eventId` processing creates no extra business events | Resend after timeout, inspect stored records | Hard gate |
| W2 Invariant | Rejects conflicting state transitions | Run concurrent clients updating the same item, verify final state | Hard gate |
| R1 Freshness | After W2 is acknowledged, consistency-required reads observe the committed version | Measure write → read sequence under chosen consistency config | Hard gate |
| R1 Speed | `p95 ≤ 80 ms`, `p99 ≤ 200 ms` at 1,500 requests/sec | Measure end-to-end across Java → data store at target load | Optimization |
| R2 Speed | `p95 ≤ 150 ms` at target data scale | Measure indexed/partitioned queries with realistic pagination | Optimization |
| Error rate | Under 0.1% failed requests during steady-state test | Distinguish timeouts, bad responses, rejections, and client errors | Optimization |
| Recovery | After node failure, acknowledged data meets RPO; service recovers within RTO | Run fault recovery drill and audit record counts | Hard gate |
| Cost ceiling | Within monthly budget including capacity headroom | Account for compute/storage, backups, network, licenses, and labor | Optimization |

Thresholds are meaningless without **load conditions**. Write "p95 ≤ 80 ms at 1,500 requests/sec on dataset X and config Y", rather than simply "read under 80 ms".

**RPO** (*Recovery Point Objective*) is the maximum tolerable data loss under recovery goals, usually expressed in time; **RTO** (*Recovery Time Objective*) is the maximum target time to restore service. Clearly state the failure class under consideration. Never assume "having replication" means RPO equals zero.

### 3.2. Reading Metrics Properly

- **Throughput:** operations *completed* per second, while also reporting offered load and rejected operations. A high send rate does not prove the system processed an equal rate.
- **Latency:** time from sending an operation to receiving the result at the defined measurement boundary; publish `p50`, `p95`, `p99`, and timeout thresholds. If retries occurred, report end-to-end latency including retries.
- **Error rate:** state the denominator and classification. Returning wrong, missing, or overly stale data is a correctness failure that may not show up as an HTTP 5xx.
- **Resource usage:** CPU, memory, I/O, disk capacity, network, connection counts, cache memory, background tasks, and remaining headroom.
- **Staleness:** time or version lag between an acknowledged write and observed read value, measured under the required consistency scenario.
- **Cost per useful operation:** total cost per volume of successful operations meeting latency and durability targets; avoid looking only at per-server price.

The `p99` percentile indicates the value not exceeded by roughly 99% of observed samples in the measured set. Never extrapolate it from averages or sum multiple services' `p99` values to get an end-to-end `p99`. Set thresholds per critical access path instead of lumping all operations into one aggregate percentile.

## 4. Design Test Data Reflecting Production Pain Points

Benchmarks on a few thousand uniform records rarely uncover issues with indexes, hot partitions, oversized documents, dense relationships, or compaction. Before running tests, declare at minimum:

1. **Current and projected scale:** counts of shipments, events, warehouses, routes, records/day, retention period, and 12–24 month growth.
2. **Size distributions:** small/medium/large payloads, optional fields, very long histories, average and max edge counts on graph nodes.
3. **Access skew:** most IDs are rarely read, while certain shipment IDs or warehouses see extreme traffic (*hot keys/partitions*).
4. **Correlation:** events arriving at one warehouse by shift, recent data read far more than old data, rapid status transitions in short windows.
5. **Mixed workload ratios:** e.g., R1 55%, R2 20%, W1 20%, W2 4%, G1 1%; these are illustrative figures to be replaced with operational data.
6. **Data lifecycle:** creation, updates, pagination, expiration, deletion, cold archiving, reloads, and restores.

Suppose the system receives **5 million events/day**, averaging **800 bytes** each. Raw payload is roughly:

```text
5,000,000 × 800 B ≈ 4 GB/day (decimal)
90 days of raw data ≈ 360 GB
```

This is solely a *raw payload* calculation. Actual storage is impacted by indexes, metadata, encoding, compression, replicas, tombstones, logs, snapshots, backups, and headroom. Do not use 360 GB as the disk size to provision.

**Critical per model:**

| Candidate | Hard Data to Generate in Benchmark | Risk If Omitted |
| --- | --- | --- |
| Document / MongoDB | Large documents, heterogeneous fields, multiple filters and sorts, compound indexes | Small-dataset tests hide index maintenance costs and collection scans |
| Key-value / Redis | Hot key sets, TTL keys, eviction under memory pressure, post-restart data | Artificially high cache hit ratios and unverified persistence settings |
| Wide-column / Cassandra | Highly skewed partition sizes, deep time-series records, deletes/TTLs, tombstones | Good latency on small partitions masks sharp degradation on hot/wide partitions |
| Graph / Neo4j | High-degree nodes, long paths, attributed relationships, multi-hop queries | Traversal time spikes once expanded edge counts exceed expectations |

If candidates use **different data structures**, ensure all of them answer the exact same business question with identical data guarantees. Do not force identical physical schemas across models, which can misrepresent an engine's strengths.

## 5. Write the Test Matrix Before Running

A test case can be specified by this parameter tuple:

```text
test_id
  = business action + operation type + input data
  + data scale & distribution
  + read/write ratio and concurrent clients
  + configured consistency/durability levels
  + normal or fault conditions
  + metrics to measure + pass/fail rule
```

Example matrix for the shipping system:

| Test | Conditions | Expected Evidence |
| --- | --- | --- |
| T1 — R1 steady state | Full dataset loaded; 1,500 req/s steady phase | Meets required `p95`, `p99`, error rate, and CPU/disk bounds |
| T2 — R2 skewed data | Very busy warehouse, 90-day history, first and deep pages | No unexpected scans, accurate pagination, within latency bounds |
| T3 — W1 duplicate sends | 50 clients sending identical `eventId`, with timeouts and retries | Only one business event created; retry outcomes clearly resolved |
| T4 — W2 concurrent writes | Multiple requests updating same shipment from same initial version | Invariant preserved; conflicts resolved deterministically |
| T5 — node failure | Stop one member per allowed fault scenario; sustain load | Errors, recovery behavior, RPO/RTO, and post-recovery data audited |
| T6 — load ramp | Step up 50%, 100%, 150%, 200% of target load | Identify saturation point and how latency/errors degrade |
| T7 — soak run | Mixed load sustained long enough for background tasks to trigger | No runaway degradation from compaction, GC, TTL, or queue buildup |
| T8 — graph queries | G1 across low-degree and high-degree nodes; bounded depth | Valid paths; traversed edges and latency within budget |

Separate **common cases**, **plausible extreme cases**, and **failure cases**. Measure and evaluate each group individually; never average across groups to mask bad cases.

## 6. Repeatable Benchmarking Procedure

### Step 1 — Lock Hypotheses and Acceptance Criteria

Example:

> "With 90 days of data, workload R2 returns the 50 latest events by `warehouseId` and date range with accurate pagination at `p95 ≤ 150 ms` under projected load, even when 10% of warehouses generate 70% of events."

Document thresholds and assumptions, owners, target database and Java driver versions, data verification methods, and abort conditions.

### Step 2 — Standardize Environment and Guarantees

Record completely:

- Java/JDK version, runtime, drivers, frameworks, OS, vCPUs, RAM, disk type, network, deployment regions, and node counts.
- Connection pool sizes, thread counts, retry/timeout policies, batching, concurrency caps, and tracing.
- Replicas, read/write concerns or consistency levels, transaction mechanisms, persistence, backups, and encryption config.
- Schemas, partition keys, indexes, TTLs, query definitions, and cardinality stats.
- Load generation setup: dedicated load generators vs. shared hosts, network hops, and timer start/stop points.

Never compare MongoDB configured with strict write durability against Redis configured purely in RAM and conclude which is "faster" for data that must be durable. If systems offer differing guarantees, classify them as **distinct architectural options** and verify which satisfies the business contract.

### Step 3 — Full Data Load and Warm-Up

Load the dataset prior to steady-state traffic. Then run a warm-up phase so JVM JIT, driver pools, caches, and query plans stabilize appropriately. If production regularly experiences cold caches or fresh restarts, design a **dedicated cold-start test** instead of hiding it with warm-up.

Separate metrics collected right after data load, with warm caches, and after long soak runs. Control test execution order across candidates to minimize environmental interference.

### Step 4 — Generate Load by Plan, Avoid Measurement Bias

Use an **arrival-rate** model when simulating users or devices generating requests independently of response speed. A closed-loop client that waits for each reply before sending the next can **throttle offered load when the server slows down**; latency reports then miss crucial queueing delays (**coordinated omission**).

Verify that **load generators do not saturate** before the system under test. Monitor latency at both client and server; record queued requests, timeouts, retries, incorrect results, and achieved throughput.

Illustrative schedule:

1. Load data, verify record counts and distribution.
2. Warm up for a fixed duration; never use warm-up numbers to claim SLO compliance.
3. Run steady-state load until target sample count and duration are reached.
4. Step up load to find saturation point.
5. Run long enough to observe background tasks and resource drift.
6. Inject predefined faults; record behavior during faults and after recovery.
7. Reconcile data and compile metrics using the exact same template.

### Step 5 — Repeat and Preserve Evidence

Repeat runs under equivalent conditions and report variance rather than cherry-picking the "best run". Archive:

- Version tags of the application and load generator.
- Database/driver configurations, queries/indexes, and data seeds.
- Test timestamps, measurement points, and charts for throughput, latency, errors, CPU, RAM, I/O, and connections.
- Incident logs, fault injection actions, detection times, recovery times, and counts of corrupt/duplicate/lost records.
- Correctness audit results separated from speed reports.

Evidence must give another engineer enough detail to understand **what was actually measured**, beyond a single dashboard screenshot.

## 7. Measuring Correctness, Consistency, and Fault Tolerance

Performance benchmarks do not replace correctness testing. For Java applications accessing NoSQL stores, at minimum cover the following test groups.

### 7.1. Concurrent Writes and Conditional Operations

Have multiple clients read the same state and issue conflicting updates simultaneously. Inspect final state via an independent query. In a shipment workflow, transitions might only advance along valid state rules. If using *optimistic concurrency* via version comparison, verify only one update succeeds for a given prior version while others are rejected or re-processed per rules.

**Never infer atomicity from calling a single Java API.** Know the atomic boundary of the underlying operation: one value, one document, one record set, one transaction, or a cross-service workflow.

### 7.2. Timeouts, Retries, and Idempotency

Simulate cases where the server committed a write yet the client lost the response. Have the client retry with the same `idempotencyKey` or `eventId`. Verify how many business effects were produced. "Driver supports retries" does not mean business operations are naturally deduplicated; unique keys, conditional updates, or request tracking may still be needed.

Separate three outcomes: **completed**, **definitely failed**, and **indeterminate after timeout**. For the last outcome, the application needs a verification mechanism before automatically re-executing side-effecting work.

### 7.3. User-Observed Consistency

Verify behaviors required by the contract:

- **Read-your-writes:** after receiving an update acknowledgement, does the next read observe the new value?
- **Monotonic reads:** can a user observe an older version after already reading a newer one?
- **Reads during network faults:** does the system return stale data, reject reads, or wait for replicas? Which scenarios are business-permitted?
- **Multi-entity transactions:** do coupled changes succeed or fail together as committed?

Test using **real application configurations and routing paths**. "Quorum", "strong consistency", and "transaction" are mechanism names; actual properties depend on consistency settings, replica counts, operation scope, and failure assumptions. For example, setting Cassandra consistency level `QUORUM` does not by itself turn compound read/writes into linearizable transactions; conditional updates must be designed explicitly.

### 7.4. Outages and Recovery

Test dropping client connections, slowing replicas, restarting nodes, storage failures permitted in the test environment, and restoring from backups. Measure across three phases: **before fault**, **during fault**, and **after recovery**.

Measure RTO according to the agreed start/end definition; calculate RPO by comparing acknowledged pre-fault data against recovered data. Never substitute watching a cluster turn "healthy" for real data verification.

## 8. Recording Metrics at the Java Application Boundary

In production applications, observability libraries like Micrometer and OpenTelemetry can separate metrics and traces for paths R1, R2, W1, W2, and G1. Regardless of tooling, measurements must classify the exact same business contract.

The Java 17 snippet below illustrates **wrapping an existing read operation** to time execution and classify outcomes. It is not a complete benchmarking tool:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

record Shipment(String id, String state) {}

interface ShipmentReader {
    Optional<Shipment> findById(String shipmentId);
}

record ReadSample(long elapsedNanos, boolean success, String outcome) {}

class ReadProbe {
    static ReadSample measure(ShipmentReader reader, String knownShipmentId) {
        long started = System.nanoTime();

        try {
            Optional<Shipment> result = reader.findById(knownShipmentId);
            long elapsed = System.nanoTime() - started;
            return new ReadSample(
                elapsed,
                result.isPresent(),
                result.isPresent() ? "ok" : "unexpected_missing"
            );
        } catch (RuntimeException ex) {
            long elapsed = System.nanoTime() - started;
            return new ReadSample(elapsed, false, "exception");
        }
    }

    // Illustrates nearest-rank calculation on collected samples only.
    static long percentileMillis(List<Long> nanos, double p) {
        if (nanos.isEmpty() || p <= 0 || p > 1) {
            throw new IllegalArgumentException("invalid samples or percentile");
        }
        List<Long> sorted = new ArrayList<>(nanos);
        sorted.sort(Long::compareTo);
        int index = (int) Math.ceil(p * sorted.size()) - 1;
        return TimeUnit.NANOSECONDS.toMillis(sorted.get(index));
    }
}
```

This sample times from repository invocation to result or error using an ID **known to exist** so unexpected missing data is surfaced. It omits queue time prior to the call, does not generate concurrent load, does not handle coordinated omission, and does not verify whether returned data has the expected version. To claim SLO compliance, you need a controlled load generator, monotonic clocks, accurate histograms, and independent data validation.

If the API retries at the driver or application layer, measure **total user wait time** in addition to per-attempt duration. Never exclude timeout samples to make `p99` look prettier; document explicitly how they are classified.

### 8.1. Evidence per Candidate

| Technology | Evidence to Collect | What Cannot Be Inferred from Latency Alone |
| --- | --- | --- |
| **MongoDB** | `explain` for key queries; index scans vs. collection scans; write/read concern, transaction times, replication lag | Having an index does not guarantee every filter/sort is optimal; write success does not indicate durability without knowing write concern |
| **Redis** | Cache hit/miss, eviction, memory fragmentation, hot keys, command latency, persistence/restart, replica lag | Fast RAM reads do not prove data durability or consistency with the source of truth |
| **Cassandra** | Partition distribution, partitions touched, read/write latency, compaction, tombstones, pending tasks, consistency levels | High write throughput does not prove queries outside partition keys are efficient |
| **Neo4j** | `PROFILE` plans, intermediate row counts, db hits/relationship expansions, page cache, traversal time on high-degree nodes | Queries on a small graph do not reveal cost on high-degree nodes or long paths |

Do not force every store to run the same artificial query. Use **identical business outputs, identical correctness rules, and equivalent datasets**, allowing each candidate its own sensible schema and indexes.

## 9. Scoring Results Under Published Decision Rules

A disciplined interpretation:

1. **Check hard gates first:** any candidate violating invariants, recovery, authorization, or consistency requirements is eliminated or must be redesigned and re-tested.
2. **Check per-task thresholds:** passing R1 while failing R2 means failing the overall contract, unless the business accepts a measured complementary architecture.
3. **Compare operations and cost:** among qualifying candidates, tally total compute/storage, staffing, backups, upgrades, monitoring, and synchronization complexity.
4. **Report uncertainty:** distinguish real measurements, estimates, and untested areas; major assumptions require follow-up testing.

Example summary table **simulated to illustrate how to read results**, not real product benchmarks:

| Criterion Under Identical Load, Data, and Commitments | Candidate A | Candidate B | Threshold |
| --- | ---: | ---: | ---: |
| R1 p95 | 58 ms | 71 ms | ≤ 80 ms |
| R2 p95 | 184 ms | 92 ms | ≤ 150 ms |
| W1 deduplication and W2 concurrency | Pass | Pass | Mandatory pass |
| RPO/RTO recovery | Pass | Untested | Mandatory pass |
| Projected total monthly cost | 1.0 unit | 1.3 units | ≤ 1.5 units |

From this table, you cannot finalize B immediately because **B's recovery is untested**; A currently misses the R2 threshold. Next steps are testing recovery on B and investigating whether A can optimize R2 while preserving correctness and cost. This is a good example of test results guiding next actions rather than becoming a marketing chart.

**Never use weighted scores to offset correctness failures.** An option scoring 95/100 that loses acknowledged events still fails if zero loss is a hard gate.

## 10. Common Benchmarking Pitfalls

| Pitfall | Why Results Mislead | Fix |
| --- | --- | --- |
| Measuring only a `getById` call | Ignores history, filter, sort, write, and transaction queries | Derive operation ratios from real business flows |
| Dataset too small and uniform | Everything fits in cache; no hot partitions/nodes | Load sufficient volume, long history, and realistic skew |
| Measuring only successful requests | Timeouts, retries, and wrong data are hidden | Report all outcomes; verify correctness independently |
| Comparing durable vs. ephemeral configs | Systems are delivering different guarantees | State exact guarantees and configs for every option |
| Load generator saturates | Measured throughput reflects generator ceiling | Monitor and scale out load generators |
| Evaluating only with warm caches | Misses restarts, cache misses, or working-set shifts | Add cold-start and long soak tests |
| Running once and picking the best number | Hard to separate noise from real differences | Repeat runs; report variance and run conditions |
| Skipping fault tests | Unknown behavior on node loss, retries, lagging replicas | Run fault injection, recovery, and reconciliation tests |
| Looking only at server compute cost | Omits backups, bandwidth, operations, licenses | Compare TCO across projected growth ranges |

## 11. Ready-to-Use Benchmark Plan Template

Each option should have a concise profile. Example for **R2 — warehouse scan history**:

```text
Name:
  Read 50 latest events by warehouse and time range

Contract:
  warehouseId + timeRange + cursor
    -> ordered list of 50 events and nextCursor
  Access permissions must be enforced.
  No skipped or duplicated records when paginating static data.

Data:
  90 days, assuming 5 million events/day.
  Includes very busy warehouses and sparse warehouses.
  Includes late-arriving events, large records, and empty intervals.

Workload:
  Confirmed R1/R2/W1/W2/G1 ratios.
  Measure R2 at target load while background writes run.
  Test first page, next pages, and highest-volume warehouse.

Thresholds:
  p95 R2 <= 150 ms at target load; error rate within SLO.
  Accurate ordering, filtering, and pagination; no unauthorized access.

Candidates:
  Each candidate declares schema, indexes/partitions, driver,
  consistency level, replica count, and query limits.

Fault scenarios:
  Query timeout, lagging replica, node restart, and policy-driven retries.

Evidence:
  Query plans, latency histograms, completed throughput,
  error rates, reconciled data counts, CPU/RAM/IO,
  storage footprint, cost, and reproducible config.

Decision:
  PASS / FAIL / INCONCLUSIVE per criterion.
  Open questions and tests required before finalizing.
```

You can use three statuses: **PASS**, **FAIL**, and **INCONCLUSIVE**. The last status means insufficient evidence—for example, node failures were not tested or the dataset was too small. It never counts as a pass.

## 12. Practice Exercise

A Java team is evaluating MongoDB, Cassandra, and PostgreSQL for event history; Redis is proposed to cache the current-status screen, and Neo4j is proposed for warehouse network analysis. The team has 4 weeks to prove its decision and cannot deploy all five stores in production simply because each has one strength.

Create an experiment plan answering:

1. Choose three **hard gates** and three **performance thresholds** tied directly to R1, R2, W1, W2, or G1. Explain why each threshold is necessary.
2. Describe the test dataset including scale, per-warehouse skew, records/day, and extreme cases.
3. Design two concurrent-write or retry tests to catch bugs a speed benchmark would miss.
4. State how to verify each candidate actually uses proper indexes/partitions or sensible graph traversals.
5. Build a results table with PASS/FAIL/INCONCLUSIVE columns and next-step decisions. What additional evidence is needed before locking the final architecture?

**Self-check hint:** if your solution lists product names and latency numbers without business operations, correctness constraints, data distributions, fault conditions, and reproducibility details, the test plan is incomplete.

## 13. Decision Completion Standard

A store selection proposal should only be considered well-founded when it contains:

- **Business contract:** clear description of critical read/write patterns and invariants that must hold.
- **Pre-defined acceptance criteria:** hard gates and measurement targets at specified load/data scale.
- **Reproducible experiments:** Java/driver config, schemas/indexes/partitions, dataset, load schedule, and fault scenarios.
- **Both correctness and performance evidence:** latency percentiles, completed throughput, errors, reconciliation results, recovery, resources, and cost.
- **Bounded conclusions:** clearly stating what was proven, what remains unproven, and conditions requiring re-evaluation when load or requirements change.

**Technology decisions are the output of criterion-based verification, not a single benchmark number.** What matters most is that the storage solution enables the Java application to uphold user commitments under predictable and controllable operating conditions.
