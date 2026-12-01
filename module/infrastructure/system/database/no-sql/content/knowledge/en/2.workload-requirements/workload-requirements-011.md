# Translating Requirements into Measurable Metrics and Acceptance Criteria

When designing a NoSQL-backed system, statements like “fast queries,” “high throughput,” “zero lost orders,” or “near-real-time sync” express only **wishes**. They are not concrete enough to pick data structures, partition keys, indexes, replica counts, consistency levels, or cluster sizing. Two engineering teams might both say “fast,” while one means 100 ms for a single lookup by ID and the other means 2 seconds for a multi-criteria search across millions of documents.

To design and accept a system rigorously, prose wishes must be converted into a **verifiable contract**: what the system must do, under what workload and dataset, measured from where, meeting what thresholds, over what window, and how errors and edge cases are counted. For NoSQL, that contract must also specify **consistency scope, replication lag, key distribution, and behavior when a node or Region fails**.

> For example, instead of “Product reads must be very fast,” write: “At 1,200 product-view requests/second over 4 million products with the documented access distribution, client-request-to-full-response latency achieves p95 ≤ 120 ms in a 60-minute load test; infrastructure error rate ≤ 0.1%.” Figures in this lesson are **illustrative assumptions for a hypothetical system**, not universal benchmarks for all NoSQL applications.

## 1. Distinguishing Requirements, Metrics, and Acceptance Criteria

A complete translation chain includes the following concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business need** | Outcome desired by users or the organization | Buyers receive trustworthy order status. |
| **System requirement** | Behavior or constraint the system must satisfy | Never reserve more stock than sellable inventory. |
| **SLI** (*Service Level Indicator*) | Actual measured quantity, with measurement point and formula | Ratio of reserve requests hitting infra errors, measured at API gateway. |
| **SLO** (*Service Level Objective*) | Target range for an SLI over an evaluation window | Infrastructure error rate below 0.1% over a 30-day window. |
| **SLA** (*Service Level Agreement*) | Contractual service commitment, potentially carrying remedies on breach | Contracted availability guarantee to customers. |
| **Acceptance criterion** | Pass/fail gate for a feature or release | Run 10,000 competing reservation requests with zero oversells and zero duplicate reservations. |
| **Acceptance evidence** | Data and reproducible proof of measurement | Load test reports, latency histograms, trace logs, record reconciliation metrics. |

An **SLI** is what you measure; an **SLO** is the target to hit; an **acceptance criterion** states which test proves readiness. Certain long-term operational SLOs (such as 99.9% availability over 30 days) **cannot be proven** by a single 60-minute load test. Separate pre-release test verification from ongoing production observability metrics.

A strong acceptance criterion reads like a complete sentence:

> **Given** a specified environment and dataset, **when** running a specified scenario/load, **the system must** produce specified outputs and metrics, **measured by** specified tools/methods, **over** a specified duration; violating any mandatory condition fails acceptance.

To avoid false confidence, never treat “100% HTTP 200 responses” as proof of correctness. An app can return `200` with corrupt data, return a valid `409` when out of stock, or return a valid `202` when orders process asynchronously. Classify outcomes by **business semantics**, not solely by HTTP status codes.

## 2. Why Must NoSQL Define Concrete Workloads and Observable Outcomes?

NoSQL is not a uniform family sharing one access model and one consistency guarantee. Across engines, performance and correctness shift with data layout and workload shape:

- **Document databases:** ID lookups behave very differently from multi-field filters, sorts, and pagination. Indexes, document sizes, and multi-document updates drive cost.
- **Key–value databases:** Key lookups differ from scans; a single key with abnormal traffic can become a hot spot even when overall RPS is modest.
- **Wide-column databases:** Partition keys and clustering keys dictate both data placement and query feasibility; partition row count and size matter more than total table rows alone.
- **Search-oriented stores:** Acknowledged writes and visibility in search results can occur at two different times. Measure **index freshness** alongside query latency.
- **Distributed multi-replica / multi-Region systems:** Leader vs. follower reads, strong vs. eventual reads, and varying write acknowledgment levels create distinct latency and failure profiles.

Hence, “the database hits 50,000 ops/sec” alone cannot prove suitability. You must specify **which operations, on which dataset, under what key skew, with what correctness rules, and at what resource footprint**.

### Eight Workload Dimensions to Clarify

| Dimension | Probing Questions | Why It Affects Acceptance |
| --- | --- | --- |
| Operation types | Key reads, filters, search, inserts, updates, deletes, batches, transactions? | You cannot lump latencies of disparate operations into one number. |
| Frequency | Average, peak, bursts, hourly/daily cycles? | Peak load usually dictates node and partition sizing. |
| Read/write mix | What share of operations belongs to each type? | Indexes help reads yet raise write and storage costs. |
| Key distribution | Uniform, Zipf, top 1% keys taking most traffic, monotonically increasing keys? | Hot keys/partitions can bottleneck even at low cluster-wide RPS. |
| Data sizes | Record count, per-record size, result payload size, growth over time? | Scans, I/O, cache fit, and network scale with real sizes. |
| Access scope | Single partition or cross-partition, single Region or multi-Region? | Fan-out, coordination, and cross-region RTT can dominate p99. |
| Consistency | Need read-your-writes, conditional writes, transactions, bounded convergence lag? | Fast responses never substitute for correctness. |
| Failure scenarios | Timeouts, retries, failovers, network partitions, replica lag, duplicate events? | Behavior must remain well-defined outside happy paths. |

## 3. Workflow: Turning Prose Requirements into Measurable Criteria

```mermaid
flowchart TD
    A[State business requirement] --> B[Identify actions and invariants]
    B --> C[Define data and workload]
    C --> D[Choose SLI and measurement point]
    D --> E[Set thresholds, windows, and environment]
    E --> F[Write pass or fail criteria]
    F --> G[Design tests and evidence]
    G --> H[Verify and record results]
```

### Step 1 — Capture the Requirement in Business Language

Preserve the stakeholder’s intent before picking technologies. Examples:

- Shoppers opening product detail pages must not wait long.
- Shoppers must never buy more than available inventory.
- When staff edit descriptions, search results reflect changes soon enough.
- Losing one node must not lose confirmed orders.

Do not silently translate “not wait long” into 100 ms or “soon enough” into 1 second without stakeholder agreement. Propose thresholds informed by UX expectations, baseline metrics, and cost budgets, then lock them in as **owned design decisions**.

### Step 2 — Identify Objects, Operations, and Invariants

Example for “never oversell inventory”:

```text
Entities: SKU, sellable inventory, reservation, order.
Operation: reserve(sku, quantity, orderId).
Invariant: available >= 0.
           Each orderId creates at most one active reservation.
Write path: may arrive concurrently from multiple user sessions.
Response: success once inventory is reserved per contract, otherwise return
          valid rejection; timeouts must support an outcome lookup path.
```

This is a **strict binary pass/fail rule**, not a small error percentage to wave away. Never turn “no oversells” into “under 0.1% oversells” unless the business explicitly permits it.

### Step 3 — Specify Data and Workload Profiles

Parameterize both baseline and peak operation: record counts, size distributions, access paths, hot-key rules, client concurrency, update frequency, response sizes, batches, background jobs, and run duration. Distinguish **offered load** from **achieved throughput**. A system can keep latency low by dropping or rejecting requests; in that case it fails capacity goals.

### Step 4 — Choose Metrics and Formulas

Every metric needs units, start/end boundaries, sample scope, timeout/retry accounting, and aggregation rules. “p99 latency 200 ms” is incomplete unless you state whether it is measured at the client or the database and under what conditions.

### Step 5 — Set Thresholds, Windows, and Applicability Conditions

Example: “p95 ≤ 120 ms when driving 1,200 requests/second for 60 minutes, after a 10-minute warm-up, against 4 million products, from the designated network zone.” Specifications should state whether numbers evaluate **the entire run** and whether sub-window rules (e.g., 5-minute windows) also apply.

### Step 6 — Define Exclusion Criteria and Anomaly Handling

Explicitly list failures that render a test **invalid** (such as load-generator CPU saturation or incomplete test data) versus failures that make the system **fail** (such as SUT timeouts or invariant violations). Never trim slow requests out just to make p95/p99 look prettier.

### Step 7 — Design Evidence and Sign-Off Owners

Link each requirement to tests, logs/traces, charts, reconciliation outputs, and sign-off owners. When a test misses targets, you must know whether the culprit was an overly ambitious requirement, a flawed data design, or an invalid test setup so you fix the right thing.

## 4. End-to-End Example: An E-Commerce System Using NoSQL

Suppose a team must choose and configure a datastore for a product catalog, inventory, and ordering flow. The numbers below are **agreed illustrative assumptions for writing criteria**, not forecasts from an existing product:

| Workload Attribute | Agreed Assumption |
| --- | --- |
| Initial dataset | 4 million products; average product record 2 KiB; per-SKU inventory stored separately. |
| Growth | +50% products over 12 months; also benchmark at projected scaled volume. |
| Deployment location | One primary Region; load generators placed in a defined network zone reporting baseline RTT. |
| Access distribution | Top 20% SKUs receive ~80% of views; dataset includes both hot and cold keys. |
| Workload mix | Product views, product search, stock reservations, background description updates. |
| Latency evaluation window | 60-minute peak run following a separate 10-minute warm-up. |
| Resource discipline | Keep cluster config, node count, indexes, replication, and autoscaling caps fixed as documented in the test profile. |

Note: 4 million × 2 KiB is roughly **7.6 GiB of raw product data**, **before** indexes, metadata, fragmentation, replication, inventory records, logs, and growth headroom. Never multiply document sizes alone to declare real disk requirements; measure actual storage footprint after loading data.

### 4.1. Hypothetical Load Profile

| Operation Code | Action | Average Load | Target Peak Load | Characteristics |
| --- | --- | ---: | ---: | --- |
| `GET_PRODUCT` | Read by product ID | 400 req/s | 1,200 req/s | Mostly popular keys, plus cold keys. |
| `SEARCH_PRODUCT` | Filter/search with pagination | 100 req/s | 300 req/s | Realistic filter and sort combinations. |
| `RESERVE_STOCK` | Reserve stock by `orderId` | 40 req/s | 120 req/s | Contention on shared SKUs; zero oversells allowed. |
| `UPDATE_CATALOG` | Update descriptions, prices | 25 req/s | 75 req/s | Runs alongside reads; must measure search visibility lag. |

If all four peak simultaneously, **offered load** is 1,695 logical requests/second. Never test only `GET_PRODUCT` at 1,200 req/s, because concurrent writes and index updates shift read latency. Nor should you add cache-served read throughput to DB write throughput and claim the sum as standalone database capacity.

### 4.2. Turning Requirements into an Acceptance Matrix

| ID | Business Requirement | Target Metrics / Conditions | Context, Scope, and Evidence |
| --- | --- | --- | --- |
| `AC-01` | Product details open quickly | `GET_PRODUCT` p95 ≤ 120 ms; p99 ≤ 250 ms; infra error rate ≤ 0.1%. | 1,200 req/s inside 60-min mixed workload; measured end-to-end at client; histograms and error logs. |
| `AC-02` | Search stays responsive during updates | `SEARCH_PRODUCT` p95 ≤ 300 ms; p99 ≤ 600 ms; infra errors ≤ 0.1%. | 300 req/s, defined filters/sorts/pages; concurrent with `UPDATE_CATALOG`; latency histograms. |
| `AC-03` | Product edits appear in search | p99 lag from **acknowledged write** to **search seeing new version** ≤ 5 seconds. | Issue versioned updates, poll at fixed frequency; compute across all update samples. |
| `AC-04` | Never oversell stock | Active successful holds ≤ initial + restocks − prior allocations; zero `available < 0`. | Many clients racing for final SKU units; verify ledger/reservations after all requests finish. |
| `AC-05` | Retries never create extra holds | Each `orderId` creates at most one active reservation; same-payload retries return consistent state. | Inject timeouts/retries, query back by idempotency key; run final data reconciliation. |
| `AC-06` | Stock reservation is not too slow | `RESERVE_STOCK` p99 ≤ 200 ms at 120 req/s and infra errors ≤ 0.1%. | Inside mixed load including hot contended SKUs; measured at client, separating valid rejects. |
| `AC-07` | Cluster survives node faults per commitment | Zero loss of writes acknowledged under chosen durability policy; writes recover within defined RTO. | Kill/failover drills, `orderId` write-ack audits, recovery timeline; depends on replication and write concern. |
| `AC-08` | Headroom for 12-month growth | At projected 12-month volume, latency and correctness targets still pass. | Load projected dataset maintaining access ratios and workload rules; rerun relevant checks. |

Thresholds `AC-01` through `AC-08` illustrate **the shape of an agreed contract**, not a promise that every NoSQL system meets them out of the box. IDs provide traceability from requirements to test scenarios, benchmark outputs, bugs, and sign-off decisions.

## 5. Defining Measurements Precisely Enough That Two Teams Agree

### 5.1. Latency: Measure at the Right Boundary

For user-facing APIs, end-to-end latency should measure from when the client initiates a logical request until receiving the complete response or ending in error/timeout. That covers networking, gateways, app logic, DB calls, serialization, and caches. Measuring driver-to-DB call latency is also useful, yet represents only **part** of the journey.

```text
Client  ── network ──>  API  ── driver ──>  NoSQL / replica / index
  |                      |                       |
  |<───── end-to-end latency (SLI) ──────────────|
                         |<── DB operation ─────>|  (measured separately)
```

**p95 = 120 ms** means roughly 95% of latency samples in the measured set do not exceed 120 ms. **p99** exposes the slower tail. Averages can look fine even while a subset of users endures multi-second timeouts. Never average per-node p95 values to compute system-wide p95; merge histograms or raw samples properly.

Definitions to agree upon:

- Measured from realistic external load clients or inside the service; are connection setup, TLS, and payload download included?
- Measured per **logical request** or per **retry attempt**? Report both; never let retries mask user wait time.
- Timeouts are failures—never exclude them from error evaluation. When reporting percentiles, state how timeout-censored samples are handled and report timeout rates separately.
- Do p95/p99 thresholds span the entire 60 minutes, per request type, or per result-size bucket? A search returning 10 items costs far less than scanning millions.
- Do you also guard against a single terrible 5-minute window? If so, add an explicit sub-window rule beforehand rather than changing rules post-run.

### 5.2. Throughput: Offered vs. Successfully Processed Differ

Report these concepts together:

```text
Offered RPS = logical requests started / test duration in seconds

Completed RPS = logical requests finished (including errors) / seconds

Successful RPS = logical requests meeting the contract / seconds

Infrastructure error ratio
    = logical requests hitting infra errors or timeouts / total logical requests
```

Misleading example: a load generator targets 1,200 req/s but stalls and sends only 850 req/s; server dashboards show 845 req/s processed at p95 = 90 ms. That **does not prove** the server handles 1,200 req/s. Verify offered RPS hit the target and the load generator was never saturated.

A **logical request** represents one business action; an **attempt** represents each transmission to the backend. If one request retries three times, backend counters may log three attempts, yet it remains **one** business request. For writes, evaluate idempotency overhead alongside raw capacity.

### 5.3. Error Rates: Classify by Business Semantics

| Outcome | Suggested Classification | Rationale |
| --- | --- | --- |
| Reservation succeeded, stock decremented properly | Business success | Meets contract. |
| Out of stock, returns defined rejection status | Valid business rejection | Not an infra failure if accurate and timely. |
| Query timed out or connection dropped | Infra / timeout error | Counts toward error SLI even if server happened to write. |
| API returned 200 yet `available = -1` | Correctness violation | Never count as success based solely on HTTP status. |
| Retry with same `orderId` created two reservations | Invariant violation | Severe bug even if both responses were 200. |
| Search returned stale data within agreed lag bound | Potentially valid per freshness contract | Must verify lag bound, version, and chosen SLO. |
| Search returned stale data past freshness limit | Freshness violation | Distinct from search query latency. |

Not every `4xx` is a system failure, and not every `2xx` is correct. Enumerate valid statuses **for each operation**.

### 5.4. Freshness and Consistency: Measure What Was Promised

When using async-updated indexes or replica reads, define:

```text
Freshness lag of update i
    = timestamp when designated read path observes version i
      - timestamp when update i was acknowledged
```

A freshness test should attach a reliable `version` or `updatedAt` to records, capture exact write acknowledgment time, poll the target read path, and log when the new version appears. If measuring across separate machines, control clock skew—or simpler, have a single coordinator record both timestamps or declare clock-skew bounds.

For example, “a user editing their profile sees changes right away” maps to **read-your-writes** on the designated session/read path—different from “every client in every Region sees new data immediately.” Meanwhile, “only one person gets the last ticket” requires **atomic/transaction race protection**, which p99 latency alone cannot verify.

### 5.5. Availability, Recovery, and Durability

Common metrics:

- **Availability:** Ratio of eligible requests served per contract over the window; specify which probes or traffic count, any exclusions, and dependency failures.
- **RTO** (*Recovery Time Objective*): Target time for service to return to acceptable functional levels after a defined failure.
- **RPO** (*Recovery Point Objective*): Acceptable data loss window upon recovery; aiming for RPO = 0 on acknowledged writes requires verifying specific durability mechanics.
- **Durability of acknowledged writes:** Which acknowledgment levels survive node/leader loss; examine write policies, replica counts, journaling/persistence, and covered failure modes.

An SLO like “99.9% availability over 30 days” is an operational objective; a 5-minute failover drill only gives **evidence for one recovery scenario**, not a substitute for 30 days of production measurement. RPO/RTO must define start/stop clocks and exact failure modes: single node loss, disk loss, Availability Zone loss, or full Region loss are very different scenarios.

## 6. Writing Executable Acceptance Criteria

A practical format is **Given–When–Then** or scenario tables listing inputs, measurements, expected outcomes, and required evidence.

### Scenario A — Read Performance Under Mixed Workload

```gherkin
Feature: Product catalog reads meet peak traffic targets

Scenario: Lookup by productId during simulated retail traffic
  Given a dataset of 4 million products with agreed hot/cold key distribution
  And indexes, node count, replication, and cache settings are recorded
  And a mixed workload with GET_PRODUCT 1200 req/s,
      SEARCH_PRODUCT 300 req/s, RESERVE_STOCK 120 req/s,
      UPDATE_CATALOG 75 req/s
  When running a 10-minute warm-up followed by 60 minutes of continuous measurement
  Then offered RPS for each operation stays within published tolerance
  And GET_PRODUCT achieves p95 <= 120 ms and p99 <= 250 ms
  And GET_PRODUCT infrastructure error ratio <= 0.1%
  And all metrics, histograms, and test configurations are archived
```

Replace “published tolerance” with a concrete threshold prior to execution. For example, the contract might allow ±2% offered-load variance around the target; if offered rate falls short, the run is invalid for proving throughput.

### Scenario B — Never Oversell Under Concurrent Contention

```gherkin
Feature: Protect inventory invariants

Scenario: 200 clients simultaneously order the last SKU with available = 1
  Given SKU-P has available = 1 and zero active reservations
  And 200 clients with distinct orderIds concurrently send reserve(SKU-P, 1)
  When all requests finish or time out and state reconciliation completes
  Then total active reservations for SKU-P equal 1
  And available for SKU-P equals 0
  And no orderId holds more than one active reservation
  And every rejected request returns an accurate status/reason
```

Verification must inspect **final persisted state and change history**, not just count HTTP success replies. If a request timed out yet actually reserved stock, the system needs an `orderId` lookup API so clients know whether to retry. Repeat contention runs across varied SKUs and timings to flush out rare races; one lucky run is not mathematical proof that every interleaving is safe.

### Scenario C — Updated Data Appears in Search Within Budget

```gherkin
Feature: Search index freshness

Scenario: Updating product descriptions under peak load
  Given products carrying monotonically increasing versions per update
  And search and update streams running concurrently at specified rates
  When an update is acknowledged as succeeded
  Then the harness records ack timestamp and search-visibility timestamp
  And p99 visibility lag for new versions <= 5 seconds
  And stale cache hits are never mistaken for the new version
```

Acceptance specs must define polling intervals and observation timeouts. Polling every 2 seconds lacks resolution for sub-second freshness; giving up after 30 seconds must record missing updates as violations or timeouts rather than silently dropping them from samples.

## 7. Designing Realistic Test Datasets

Generating 4 million identical-size documents with uniformly random keys yields misleadingly rosy benchmarks. For acceptance metrics to mean anything, test data must preserve real access-cost drivers:

1. **Field cardinality and distribution:** Distinct counts for categories, statuses, regions, tags; missing and null rates. Rare vs. common filters exhibit very different selectivity.
2. **Record sizes:** Median, p95, huge outliers, arrays with many elements; measure returned payload sizes and page counts too.
3. **Hot-key skew:** Share of traffic hitting top SKUs or top tenants; generate Zipf distributions or replay appropriately anonymized traces.
4. **Data growth:** Initial baseline, 12-month forecast, cold historical partitions, and fresh writes clustering onto leading key ranges.
5. **Index state:** Indexes fully built and statistics current; test update overhead under concurrent writes and search.
6. **Background churn:** TTL sweeps, compaction, GC, rebalancing, snapshots/backups, index refreshes, and background jobs if present in production.
7. **Cache states:** Measure warm caches during steady traffic plus a cold/partially cold run if restarts, failovers, or shifting key sets can spike misses.
8. **Partition layout:** Partition counts, large vs. small partitions, and keys co-located per partition; audit actual distribution post-load.

In multi-tenant systems, explicitly test the largest tenant or busiest tenant cohort if partitioning or quotas depend on tenant ID. Averages across hundreds of tiny tenants easily hide a single choked large tenant.

## 8. Test Plan: Which Test Proves Which Claim?

No single benchmark proves every requirement. Acceptance suites combine targeted test types:

| Test Type | Goal | Primary Outputs | Scope Limits of Conclusions |
| --- | --- | --- | --- |
| Functional / invariant checks | Accurate results, write guards, uniqueness, state transitions | Invariant violation count, traces/reconciliation | Does not prove high-load capacity on its own. |
| Steady-state load test | Target load with realistic mix and dataset | Offered/successful RPS, p95/p99, errors, resources | Does not prove extreme spike survival or fault resilience. |
| Spike test | Sudden jump from baseline to peak | Burst latency, queue growth, recovery time | Does not replace multi-hour soak tests. |
| Stress test | Locate degradation/overload threshold | Breaking point, failure modes, backpressure | Exceeding target thresholds is not automatically a production criterion. |
| Soak test | Multi-hour steady load | Memory growth, compaction, disk, p99 drift over time | Does not replace crash/failover testing. |
| Contention test | Many workers racing one key/partition | Invariant safety, retries, per-hot-key throughput | Does not represent full traffic mix. |
| Failure injection | Node/replica crash, network lag, link drop | Measured RTO, preserved acked writes, errors/timeouts | Proves only the tested failure modes and configs. |
| Consistency / freshness test | Audit read paths and convergence lag | Anomalies, stale reads, freshness p95/p99 | Meaningful only for tested session/config modes. |
| Capacity test | Projected data/traffic growth | Disk, CPU/memory/I/O/network, latency | Needs growth model and infra cost tracking. |

A sound sequence: lock contract → load dataset → verify functional/invariants → run baseline → run mixed load → test contention/hot keys → verify freshness → run failover/soak/capacity → compile evidence. Whenever configs or numbers change, log exact run metadata; never cherry-pick “best p95” from run A and “lowest errors” from run B into one synthetic report.

### Avoid Pitfalls That Invalidate Measurements

- Driving all load from one underpowered load generator, then blaming or praising the backend without checking generator saturation.
- Reporting only server-side throughput while ignoring client-side rejections/timeouts.
- Benchmarking only warm caches when production sees frequent new keys or cold failovers.
- Running read-only benchmarks and claiming readiness for concurrent writes and index refreshes.
- Spreading operations uniformly across distinct keys while ignoring stock contention or hot partitions.
- Watching only average cluster CPU while one hot shard/partition sits pinned at 100%.
- Dropping timeouts from latency analysis, or misclassifying valid `4xx` rejections as infra errors.
- Tweaking cluster size, indexes, or quorum/read concerns mid-test without recording config versions.
- Testing with tiny datasets fitting wholly in RAM and extrapolating to disk-bound scale.
- Declaring “zero errors” from clean API logs without reconciling final persisted state.

## 9. Acceptance Criterion Specification Template for Projects

Teams can store each criterion as documentation or structured data. The template below is an *illustrative schema* showing required fields—**not an official config for a specific benchmark tool**:

```yaml
id: AC-01
title: "Product detail reads at peak load"
sourceRequirement: "Product detail page must respond quickly"
owner: "Product + Backend + SRE"
operation: GET_PRODUCT
businessSemantics:
  expectedResult: "Return accurate productId and contract-compliant version"
  validBusinessRejects: ["PRODUCT_NOT_FOUND"]

dataset:
  products: 4000000
  avgDocumentSizeKiB: 2
  hotKeyDistribution: "20% of SKUs receive 80% of views"
  indexes: "Locked index list from design specification"

environment:
  region: "Exact test region recorded at execution"
  topology: "Record node, shard, replica counts and client placement"
  consistency: "Record read and write concern levels actually used"
  cacheState: "Warm after 10 minutes of load"

traffic:
  workload: "Mixed GET_PRODUCT, SEARCH_PRODUCT, RESERVE_STOCK, UPDATE_CATALOG"
  targetOfferedRps: 1200
  offeredRpsTolerancePercent: 2
  warmupMinutes: 10
  measurementMinutes: 60

indicators:
  latency:
    boundary: "Client logical request start to full response"
    p95MsMax: 120
    p99MsMax: 250
  infrastructureErrorRatioMax: 0.001
  correctness: "Never return wrong productId/version per read contract"

evidence:
  - "Offered/completed/successful RPS report by operation type"
  - "Latency histograms with measurement window metadata"
  - "Timeout logs, error classification, retry counts"
  - "Cluster config, indexes, dataset seed, and application commit SHA"
passRule: "Meet all thresholds with zero correctness violations; test run must be valid"
```

In real projects, fill `topology`, `consistency`, `indexes`, and `region` with concrete values rather than leaving placeholders. The same metadata can feed test automation, while keeping a human-readable contract aligns Product, Backend, Data, and SRE sign-offs.

## 10. Pseudocode for Measuring Requests and Capturing Evidence

A load harness must capture timestamps around every **logical request**, operation type, payload tier, retry attempts, response codes, business outcome, and latency. The pseudocode below illustrates measurement responsibilities without tying to MongoDB, DynamoDB, or any specific driver:

```javascript
async function runLogicalRequest(operation, payload, requestId) {
  const startedAt = monotonicNow();
  let attempts = 0;
  let finalOutcome;

  try {
    // Executor enforces declared timeouts, retry policy, and response classification.
    // Retries of write commands must reuse the same requestId/idempotency key.
    finalOutcome = await executeWithDeclaredRetryPolicy({
      operation,
      payload,
      requestId,
      onAttempt: () => { attempts += 1; }
    });
  } catch (error) {
    finalOutcome = classifyFailure(error); // timeout/transport/unknown result...
  }

  const elapsedMs = monotonicNow() - startedAt;
  recordLogicalRequest({
    operation,
    requestId,
    elapsedMs,
    attempts,
    outcome: finalOutcome.category,
    businessValid: finalOutcome.businessValid
  });
}
```

`monotonicNow()` represents a monotonic clock suitable for elapsed durations. Helpers like `executeWithDeclaredRetryPolicy` and `recordLogicalRequest` are placeholders to implement in your harness. Measuring at the logical-request level prevents three retry attempts from masquerading as three separate customer purchases; attempt-level latency/throughput can still be reported separately for backend cost analysis.

For correctness tests, beyond request logs, query and reconcile final persisted state:

```text
acceptedReservations = count of active reservations for SKU
remainingStock = sellable stock remaining
totalStock = initial stock + restocks - allocations outside test

No-oversell condition:
    acceptedReservations + remainingStock <= totalStock

Idempotency condition:
    count(active reservation per orderId) <= 1

Other business condition (if no cancellations/refunds/holds outside test):
    acceptedReservations + remainingStock == totalStock
```

Define `effective reservation`, `allocations outside test`, snapshot timing, and cancellation/release paths clearly. If the system auto-expires holds, the reconciliation equation must account for those transitions; naive counting without context triggers false alarms.

## 11. Acceptance Also Requires Resource and Cost Budgets

Two configs can both hit 120 ms p95 while one consumes 8× the hardware. Database suitability must also pass **operational capacity constraints**, not latency alone:

| Constraint | How to Turn into Criteria |
| --- | --- |
| CPU, RAM, disk I/O | Per-node and cluster-wide utilization caps under test; watch hot shards, GC/compaction. |
| Storage capacity | Data + indexes + replicas + headroom at 12-month scale; verify disk usage after real loading. |
| Network traffic | Per-node, cross-AZ/Region bandwidth, request/response sizes; test under heavy replication. |
| Scalability | Still meets metrics after projected data or traffic growth; state whether nodes were added. |
| Cost | Estimated total cost per load unit and billing period, covering compute, storage, I/O, backups, and cross-region traffic. |
| Operability | Failover recovery time, error visibility, replay/reconciliation capability, and backlog alerting. |

An example cost criterion: “Under the approved deployment architecture, pass `AC-01`…`AC-08` within an estimated monthly operating cost not exceeding the approved budget.” Budgets need currency, billing period, traffic assumptions, and pricing terms. You cannot deduce cost from RPS alone without knowing the service, Region, storage class, replication, and data transfer.

**Headroom** also needs a criterion. A cluster hitting 99% CPU that barely scrapes past p95 for 30 minutes will collapse under bursts, compaction, or failover; set headroom targets reflecting peak spikes and surviving-node capacity, then verify them explicitly.

## 12. From Test Reports to Acceptance Sign-Off

After every run, the report must document *what ran* and *why it passed or failed*:

| Report Field | Minimum Contents |
| --- | --- |
| Build & dataset | App commit SHA, DB/driver versions, dataset seed/version, document count, sizes, distribution. |
| System config | Node/shard/replica counts, Region, indexes, caches, consistency/read-write settings, autoscaling, quotas. |
| Test scenario | `AC-*` IDs, per-operation offered workload, client concurrency, warm-up/run durations, fault injections. |
| Results | Offered/completed/successful RPS, p50/p95/p99, timeouts, classified errors, correctness violations, resource metrics. |
| Validity | Did the load generator sustain offered rate? Were clocks and network stable? Were data, indexes, and config accurate? |
| Per-AC verdict | `PASS`, `FAIL`, or `INVALID/NOT_TESTED` paired with evidence. |
| Sign-off | Approver names, approval date, and conditions or open waivers recorded. |

Each criterion must be judged independently. If latency passes yet the inventory invariant breaks, stock-reservation acceptance **fails**; great throughput never excuses correctness bugs. If the harness failed to sustain offered load or used the wrong dataset, the run is **invalid**—it proves neither success nor failure at target load.

### Distinguishing Three Kinds of Findings

**(1) Under-specified requirement:** “Return the latest result” without stating latest on primary, all replicas, or search index. Clarify the contract before ruling pass/fail.

**(2) Clear requirement, unmet by design:** E.g., requiring immediate read-your-writes after updates while the API reads from eventual replicas and returns stale data. Change the read path, configuration, or design—or get stakeholder sign-off to revise the requirement.

**(3) Design may be sound, test run invalid:** Dataset fit entirely in RAM, hot keys omitted, load generator bottlenecked, or indexes unfinished. Fix the test setup and rerun—never massage numbers to force a pass.

### Root-Cause Triage When a Metric Fails

```mermaid
flowchart TD
    A[AC metric failed] --> B{Test valid?}
    B -->|No| C[Fix dataset / load generator / test config]
    B -->|Yes| D{Wrong business outcome?}
    D -->|Yes| E[Fix atomic boundary, write guards, idempotency]
    D -->|No| F{Where is the bottleneck?}
    F --> G[API / connections / queues]
    F --> H[Queries / indexes / hot partition]
    F --> I[Replicas / disk / CPU / network / compaction]
    G --> J[Propose fix, rerun relevant AC]
    H --> J
    I --> J
    E --> J
    C --> J
```

If thresholds must be adjusted due to cost or real product behavior, **revise the contract and document the decision** before treating the new threshold as the acceptance bar. Seeing p95 = 170 ms and quietly moving the goalpost from 120 to 180 ms defeats the purpose of acceptance testing.

## 13. Question Checklist for Requirements Sign-Off Meetings

In joint sessions with Product, Backend, Data, and SRE, walk through these questions in order:

1. **Who performs which actions?** ID lookups, multi-condition filters, single-record writes, multi-record writes, or full-text search?
2. **Which invariants must never break?** Zero oversells, zero duplicate payments, zero lost confirmed transactions, or bounded eventual convergence?
3. **What is peak load, duration, and shape?** Steady traffic, spikes, bursts, or campaign hot keys?
4. **What does the dataset look like?** Document count, sizes, growth rate, key skew, cache hit ratio, and query selectivity?
5. **Where do we measure and what is included?** Client-to-response end-to-end, DB-only, or write-ack-to-search-visibility?
6. **What counts as success vs. failure?** How are business rejections, timeouts, retries, stale results, and write-ack milestones classified?
7. **Which failure domains must be survived?** Single node, one AZ, or an entire Region; how much data loss and recovery time are allowed?
8. **Are there resource or cost ceilings?** Node limits, budget caps, headroom, and projected growth capacity?
9. **Who signs off, and what evidence suffices?** Load tests, logs, data audits, failure drills, or long-term SLO tracking?

Once answers fill the `Requirement → SLI → Workload → Threshold → Test → Evidence → Decision` matrix, the team can pick and validate a NoSQL solution against agreed targets and empirical data—rather than slogans like “horizontal scale,” “blazing fast,” or “consistent.”

## Conclusion

**A requirement becomes an acceptance criterion only when target, metric, unit, threshold, time window, workload, dataset, environment, and verification method are explicit.** For NoSQL, add access patterns, partitioning, replicas, consistency modes, convergence lag, and failure scenarios. Together, these criteria answer both critical questions: **does the system respond fast enough under realistic load, and do results stay accurate under contention and faults?**
