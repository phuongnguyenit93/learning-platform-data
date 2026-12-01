# NoSQL Learning Sequence: From Requirements and Data Models to Experiments, Measurement, and Operations

A NoSQL system does not become suitable simply because you picked MongoDB, Redis, Cassandra, or a graph database. Design value emerges when **the way data is stored matches how the application reads, writes, and evolves data**, while meeting latency, consistency, cost, and operability targets. Therefore, learning NoSQL effectively requires following a verifiable cycle: **understand requirements → identify access patterns → design the model → state hypotheses → experiment → measure → operate → adjust**.

This lesson presents that sequence as a thinking and practice methodology. An order-management scenario runs throughout to connect decisions; numbers, SLOs, and measurement results in the examples are **illustrative assumptions**, not default metrics of any technology.

## 1. The Destination of the Learning Cycle

After completing one learning cycle, you should be able to answer these questions with concrete evidence:

1. What business problem is the application solving, and what constraints apply to the data?
2. Which queries and write operations make up most of the real workload?
3. Why does a given NoSQL model type fit those access patterns, and what trade-offs must be accepted?
4. Which hypotheses about performance, consistency, or scalability need testing?
5. Do measured results confirm the hypothesis, and are the measurements reproducible?
6. Once in production, how will the system be monitored, backed up, recovered, and evolved?

The output of a learning cycle is not just working code. The minimum evidence pack should include a requirements description, an access-pattern matrix, a data diagram, a decision-and-trade-off log, test scripts and benchmark reports, plus an operations plan.

```mermaid
flowchart TD
    A[Understand business domain and constraints] --> B[List read, write patterns and load distribution]
    B --> C[Choose NoSQL family and data model]
    C --> D[State hypotheses and design experiments]
    D --> E[Run load, observe, and measure]
    E --> F{Meets acceptance criteria?}
    F -->|Not yet| G[Analyze root cause, change one decision]
    G --> C
    F -->|Yes| H[Deploy, monitor, and run failure drills]
    H --> I[Collect real workload and new requirements]
    I --> B
```

The feedback loop in the diagram is essential to learning. Measured numbers and operational incidents can reshape even the initial problem framing.

## 2. Start from the Business Problem, Not from the Database Name

Suppose an e-commerce service needs to store orders. Users want to view purchase history, open order details, pay, and track delivery status. Operations staff need to filter pending orders. Initial requirements can be tabularized:

| Question to Clarify | Example Answer in This Practice | Design Consequence |
|---|---|---|
| Who uses the data? | Customers, fulfillment staff, payment service | Different groups have different permissions and queries |
| Most frequent read? | A customer's 20 most recent orders | Must optimize filtering by customer and sorting by time |
| When do writes occur? | Order creation, payment confirmation, delivery status updates | Must define state transitions and duplicate-event handling |
| What correctness must never break? | An order must not record payment twice just from duplicate events | Needs idempotency and concurrency control |
| Where is stale data acceptable? | Total order count stats may lag a few seconds | Can use async projections for analytics |
| What recovery capability is needed? | Never lose orders already confirmed to customers | Must clarify write durability, backups, failover, and restore verification |

Hypothetical parameters for an experiment session: dataset of 1 million orders, history read load of 300 requests/second at peak, order creation rate of 50 requests/second, 95% of history reads completing under 200 ms. These numbers merely shape a test harness; in real projects, gather them from traffic forecasts, telemetry, or business agreements.

### Distinguish Four Requirement Groups

- **Functional:** create orders, fetch details, list by customer, update payment, query orders ready to ship.
- **Data and rules:** relationships across order–customer–product, state lifecycle, immutable fields, retention periods, sensitive data.
- **Non-functional:** target latency, throughput, availability, acceptable data loss, auditability, security, and cost.
- **Future evolution:** total record counts, growth rate, new query patterns, reporting needs, and schema evolution capability.

A statement like "NoSQL must be fast" does not form an engineering criterion. A statement like "under a defined mixed load, p95 of the order-list query stays below 200 ms and error rate below 0.5%" is measurable. Likewise, "data must be consistent" must become "after the payment-confirmation API succeeds, which reads must see the new status, and within what time window?"

**Output of this stage:** a one-page requirements summary with main scenarios, involved data, priorities, and measurable acceptance criteria. Until consistency levels and write-error consequences are clear, do not lock in a storage architecture.

## 3. Translate Requirements into Data Access Patterns

Unlike the habit of designing normalized tables first and figuring out queries afterward, many NoSQL systems encourage **access-pattern-driven design**. Describe every operation with the questions: "Which key is used to look it up, how many records are fetched, how are they sorted, how often does it run, and how fresh must the data be?"

| Code | Operation | Primary Access Criteria | Expected Output | Traits to Observe |
|---|---|---|---|---|
| Q1 | View order list | `customerId` | 20 newest orders, paginated | Read-heavy, sorted, low latency needed |
| Q2 | View order details | `orderId` | One order with purchase-time line items | Single-aggregate read, exact data needed |
| Q3 | Create order | Order and line items | Create unique order, return write result | Writes multiple related fields, durability needed |
| Q4 | Confirm payment | `orderId`, event ID | Single valid state transition | Retries, duplicate events, concurrent writes |
| Q5 | Awaiting shipment list | `status`, creation time | Orders to process in order | Filters across customers, may need dedicated index |
| Q6 | Daily statistics | Time range, status | Aggregated counts and revenue | Can be a separate pipeline, non-instant |

For each pattern, add read/write ratios, key distribution, largest record size, pagination requirements, and data paths. Looking only at average load easily hides *hot keys*: one customer or tenant with disproportionate orders can bottleneck a partition even while the rest of the cluster sits idle.

### Sketch the Lifecycle of a Data Record

```text
Customer places order
  -> create CREATED order
  -> receive payment result
  -> transition to PAID or PAYMENT_FAILED
  -> process shipping
  -> SHIPPED -> DELIVERED
  -> archive / mask data per policy
```

The lifecycle surfaces database-independent questions: who may trigger each transition, how out-of-order events are handled, which fields must remain immutable for auditing, and whether deletions affect financial records. Answering these upfront prevents delegating business rules to a consistency flag or an index.

**Output of this stage:** a read–write matrix, lifecycle diagram, and list of fields accessed together. This provides the basis for evaluating models, choosing indexes, and designing benchmarks.

## 4. Choose a NoSQL Family Based on How Data Is Used

"NoSQL" names a group of data-organization approaches, not one unified model. Engines can have overlapping capabilities, so the table below serves as initial orientation rather than rigid rules.

| Database Family | Data View | Good Starting Point to Investigate When | Trade-Off Question |
|---|---|---|---|
| Key–value | Value lookup by key | Sessions, caches, simple state, direct key mapping | Do you need filtering or joining outside keys? |
| Document | One document holds entity/aggregate with nested fields | Orders, profiles, flexible content, aggregate reads | Will documents grow unboundedly; how are repeated values updated? |
| Wide-column | Organizes data by partition key and predefined queries | Events, logs, time series, massive distributed writes | Do partition key, sort order, and load balance align? |
| Graph | Nodes–edges and relationship traversal | Multi-hop relationships, connection recommendations, dependency/fraud detection | How do traversal depth, edge counts, and distribution affect cost? |

An application may need multiple storage types: document for transactional data, key–value for caching, search index for full-text search, and an analytics store for reporting. What matters is defining **authoritative sources of truth** and synchronization paths; adding technologies also adds risks of data drift, event ordering issues, and operational cost.

Never pick NoSQL with the argument "no relationships needed." If the business demands frequent dynamic JOINs, strict referential constraints, and multi-entity transactions, an RDBMS may be simpler. Decisions should rest on queries, correctness requirements, and comparative measurements.

## 5. Design an Explainable Data Model

Using the order example, try a document model to optimize Q1 and Q2. An order holds item data **at the time of purchase**; this is a snapshot so future price/name changes never alter historical order records.

```json
{
  "_id": "O1001",
  "customerId": "C42",
  "createdAt": "2026-11-01T08:00:00Z",
  "status": "CREATED",
  "items": [
    { "productId": "P7", "nameAtPurchase": "Insulated Flask", "quantity": 2, "unitPrice": 150000 }
  ],
  "totalAmount": 300000,
  "currency": "VND",
  "shippingAddressAtPurchase": {
    "city": "Hanoi",
    "district": "Ba Dinh"
  },
  "version": 1
}
```

In this model, `items` is embedded because Q2 nearly always needs all line items together with the order; a normal order has a bounded line-item count by business rules. `customerId` is a reference because the customer profile is a shared entity updated independently. Store only as much shipping address as required per data-protection policy, and never store payment secrets such as full card numbers inside the order.

### Embed or Reference?

| Criterion | Favor Considering Embedding | Favor Considering Referencing |
|---|---|---|
| Read pattern | Data is usually returned together | Entities are usually read independently |
| Size bounds | Element count has clear upper limits | Child set can grow unboundedly |
| Change lifecycle | Updated together or snapshot needed | Multiple owners update independently |
| Consistency | Want atomic updates inside one document | Accept multi-entity coordination or separate model |
| Data duplication | Little duplication, easily governed | Heavy duplication, bulk updates expensive |

Do not embed every shipping event into an endlessly growing array inside the order. A long event stream may need its own collection, retention limits, or a time-series model. Conversely, splitting every line item into a separate document can force Q2 to execute multiple reads and extra coordination.

### Design Indexes Around Queries

Example using MongoDB shell syntax to illustrate connecting the model to Q1:

```javascript
// Q1: List the 20 newest orders for a customer.
db.orders.createIndex({ customerId: 1, createdAt: -1, _id: -1 });

db.orders.find({ customerId: "C42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

The compound index uses `customerId` as an equality prefix, followed by sort fields. `_id` provides deterministic order when two orders share the exact timestamp. For deep pagination, consider cursor-based pagination on the `(createdAt, _id)` pair instead of large `skip` offsets; define the next-page condition consistently with sort direction and newly inserted records.

For Q5, another index on `status` and `createdAt` may be needed, **only added after verifying query frequency and effectiveness via execution plans**. Every extra index consumes disk, RAM, and write overhead. There is no universal optimal index setup for every workload.

When scale demands partitioning/sharding, design partition keys around **actual distribution** and routing requirements. For example, `customerId` gives customer history queries a clear routing target, yet queries knowing only `orderId` or an exceptionally huge customer create different trade-offs. Skewed distributions, monotonically increasing timestamps, or massive tenants all require dedicated experiments; never infer a good shard key from a single popular query alone.

**Output of this stage:** realistically sized sample documents, entity/aggregate diagrams, candidate index lists, read/write paths for each Q, and a decision note stating "chosen because…; accepted trade-off…".

## 6. Build Consistency and Correctness Into the Model

NoSQL does not mean "always eventually consistent," nor does it guarantee "every operation is a transaction." Scope of atomicity, consistency, and durability depends on each database, read/write settings, partitioning, and replication mechanics. Study the exact contract of the chosen technology.

For orders, requirements can be divided into three tiers:

1. **Mandatory invariants:** never transition `DELIVERED` back to `CREATED`, never double-credit from a repeated payment event, never record negative quantities.
2. **Timely fresh reads:** right after the system reports order creation success, opening that order must return data per API commitment. Specify where reads go and required consistency levels.
3. **Bounded lag acceptable:** daily order totals or analytics dashboards may update asynchronously when business permits.

A conditional update is a first step against invalid state transitions on a single document:

```javascript
// Illustrative example: only CREATED orders may be confirmed PAID.
const result = db.orders.updateOne(
  { _id: "O1001", status: "CREATED" },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);

// matchedCount = 0: order does not exist or status already changed.
// Handle this branch per business rules; do not blindly retry infinitely.
```

However, updating the order status **does not by itself guarantee** a payment event affects the entire system only once. On duplicate events, you need a stable event identifier and deduplication mechanism; if marking the event processed and updating the order sit in two documents, solve multi-document atomicity with supported transactions or an equivalent recoverable design. When publishing events to other services, also plan outbox/inbox tables, retries, and idempotent consumers. These decisions belong to the entire flow, not a single database statement.

Proactively ask about concurrency edge cases: two payment confirmations arriving simultaneously, delivery update arriving before payment, primary node crashing right after replying, client timeout when the server may already have committed. For each scenario, document **what is allowed to happen, who detects it, and how it recovers**.

**Output of this stage:** invariant list, state-transition diagram, consistency levels per read/write path, version/concurrency controls, and retry/duplicate-event handling.

## 7. From Model to Falsifiable Hypotheses

An experiment is meaningful when it states the change and measurable signals upfront. For example:

> H1: On 1 million orders distributed across customers like our simulated data, the compound index `(customerId, createdAt, _id)` will lower p95 latency for Q1 compared to the model without that index, at the same 300 requests/second. Expected trade-off cost is increased index size and write time.

This hypothesis includes conditions, a baseline comparison, and both benefit and cost metrics. If the dataset is tiny and fits entirely in cache, the difference might look negligible—which neither proves nor disproves value at larger scale.

Other hypotheses worth testing:

- Embedding `items` cuts round-trips for Q2, yet orders with huge line-item counts increase read/write payload size.
- An evenly distributed partition key boosts write throughput, yet forces per-customer queries to hit more partitions.
- A dashboard projection offloads aggregation from the transactional path, at the cost of data lag and sync-failure detection.
- Switching from offset pagination to cursor pagination cuts deep-page cost, yet requires strict sort rules and handling newly arriving records.

Do not change model, indexes, node count, hardware, and load-test tool all at once and attribute everything to "NoSQL is faster." Each test iteration should vary one intentional set of variables and archive the configuration.

## 8. Designing Reproducible Experiments

### 8.1. Prepare Representative Data

A 1-million-order dataset spread evenly across 100,000 customers behaves very differently from one where 1% of customers account for 40% of orders. Simulate or sample traits that affect outcomes:

- Order count, per-customer order distribution, and data age.
- `items` count per order, document size, field counts, and rare values.
- Read/write ratio, queries Q1–Q6, concurrent requests, and hot-key fraction.
- Data growth rate, update operations, retries, or duplicate events.
- Read-after-write conditions, replica reads, and environments with network latency.

Document data generation and seeding scripts, DBMS version, index settings, node/replica counts, CPU–RAM–disk resources, and drivers. Prefer anonymized/synthetic data for tests; never put real customer data into inadequately protected test environments.

### 8.2. Define Workload and Measurement Points

A sample scenario can be written as a tool-independent spec:

```yaml
experiment: order-history-index
dataset:
  orders: 1000000
  shape: realistic-customer-skew
workload:
  durationMinutes: 15
  warmupMinutes: 5
  targetReadRps: 300
  targetCreateRps: 50
  queryMix:
    Q1_history: 0.70
    Q2_detail: 0.20
    Q5_pending: 0.10
compare:
  baseline: without_q1_compound_index
  candidate: with_q1_compound_index
measure:
  - throughput
  - p50_p95_p99_latency
  - request_error_rate
  - cpu_memory_disk_io
  - examined_documents_and_index_usage
  - database_storage_and_index_size
```

This is a conceptual description, not a configuration guaranteed to run directly in a specific benchmark tool. `targetReadRps` is the intended rate; record the *actually achieved* rate as well: if the load generator saturates, measurements no longer represent the target.

### 8.3. Controlled Execution Procedure

1. Save baseline schema, data, indexes, and node configs; freeze network/hardware conditions across comparisons.
2. Seed representative data, let the system stabilize, and note explicitly whether warm cache or cold cache is used.
3. Run a dedicated warm-up, then run sustained load long enough to observe tail latency and resource trends.
4. Collect synchronized metrics from **client** (end-to-end latency, timeouts, errors), **database** (query plans, disk reads, queues, replication lag), and **infrastructure** (CPU, memory, I/O, network).
5. Repeat runs enough times to spot natural variance; archive raw data, configs, and timestamps.
6. Change only the single design variable under test, re-run the same load, and compare both benefits and costs.
7. Test ramp-up load, peak spikes, and controlled faults (such as losing one node) where the environment permits.

Measuring `p95` means roughly 95% of requests have latency at or below that value; `p99` exposes slow tails hidden by averages. **Throughput** is completed requests per unit time; **error rate** must include timeouts as well as error responses. You cannot draw conclusions from p95 alone if the system only completed a fraction of sent load. Nor can you take a single run on 100 rows to reliably predict scaling to billions of rows.

In MongoDB, inspect index usage on a query with:

```javascript
db.orders.find({ customerId: "C42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Inspect fields such as `nReturned`, `totalKeysExamined`, `totalDocsExamined`, stages inside `winningPlan`, and reported timing. Execution plans reveal the database's internal path; they **do not replace** end-to-end timing or benchmarks under concurrent load. Depending on version and configuration, a single `explain` call's `executionTimeMillis` also does not accurately represent user-facing latency.

### 8.4. Recording Results and Bounded Conclusions

Suppose the final output of two runs in an **identical hypothetical environment** looks like this:

| Metric at Target Load | A: Without Q1 Index | B: With Q1 Compound Index | Takeaway |
|---|---:|---:|---|
| Q1 p95 | 420 ms | 85 ms | B improves the target query in this test |
| Q1 p99 | 950 ms | 190 ms | Tail latency also improves |
| Completed write rate | 50/s | 50/s | Both still sustain tested write load |
| Q3 p95 | 42 ms | 49 ms | Writes incur extra cost to monitor |
| Index size | 0.6 GB | 0.9 GB | B uses more space |
| Error rate | 0% | 0% | No errors observed in run window; does not prove zero errors |

These numbers solely illustrate **how to interpret results**; they are not an executed benchmark. A valid conclusion is "for the dataset, workload, and environment above, B helps Q1 meet its p95 target while increasing index cost." You cannot conclude B is always optimal or will withstand tenfold load.

A good results table also documents test conditions, duration, iteration count, variance, queries that regressed, and rationale for accepting or rejecting the hypothesis.

## 9. Evaluate the Whole System Rather Than One Isolated Query

NoSQL trade-offs become clearest as load and failures rise. After optimizing one query, practice three additional test layers.

### Scale and Load Distribution

Test varying data sizes, concurrent clients, and node counts; observe whether throughput scales proportionally, whether partitions skew, whether scatter/gather queries grow costly, and when rebalancing starts hurting latency. Distinguish **scale up** (adding resources to one node) from **scale out** (adding nodes); adding nodes does not guarantee speed if partition keys, coordination, or write bottlenecks remain misaligned.

### Correctness Under Concurrency and Failures

Run cases: duplicate event delivery, two concurrent updates, mid-write disconnect, process restarts, primary failover, and replica lag. Inspect final database state and business invariants, not just HTTP status codes. Know whether a client timeout means "write failed" or "outcome unknown"; retries can cause duplicate writes if APIs lack idempotency.

### Sustainability Over Time

Simulate multi-day data growth, shifting read/write ratios, index rebuilds, backup restores, and rolling out a new schema version. A design hitting p95 on day one that causes unbounded document bloat, escalating write amplification, or missed recovery-time targets still fails the overall goal.

## 10. Turning Test Results into an Operations Plan

Operations is not a side stage after "finishing learning NoSQL." It is the final verification of assumptions made in earlier steps.

| Operational Area | Decisions Needed | Evidence to Collect |
|---|---|---|
| Observability | Track p95/p99, throughput, errors, queues, CPU, memory, disk, cache, replication lag | Dashboards per service and Q1–Q6; alerts with clear thresholds |
| Data durability | Write acknowledgment levels, replication config, scheduled backups | Restore drills and verification of critical records |
| Incident recovery | RPO: max acceptable data loss; RTO: target recovery time | Node-loss drill logs, data restore verification, actual timings |
| Consistency | When to read primary/replica; how duplicate events and concurrent writes are resolved | Read-after-write, idempotency, and failover test cases |
| Security | Who reads/writes sensitive fields; encryption, auth, RBAC, auditing | Least-privilege configs, audit logs, permission tests |
| Data lifecycle | Retention, archival, deletion/masking policies, migrations | Schema versioning plans and rollback/reprocess procedures |
| Cost | Data storage, indexes, bandwidth, node count, backups | Growth-based forecasts and actual usage metrics |

### A Safe Schema Change Cycle

Suppose you need to add `deliveryStatus` to order documents. One rollout approach could be:

1. Define a default interpretation when the field is absent and update the API to read both old and new documents.
2. Have the new application version write the new field, with a rollback plan and error monitoring.
3. Backfill older documents in rate-limited batches if needed; track progress and handle failed batches.
4. Only add indexes or remove legacy compatibility branches after confirming query volume, migrated document ratio, and operational impact.

Do not rely on "flexible schema" as an excuse to skip version management. Schema still exists as a contract among data, application code, reports, and event consumers.

### Alerts Must Lead to Action

For instance, if Q1 p95 breaches threshold, the on-call engineer needs a diagnostic checklist: did incoming traffic spike, did the query plan change, did the working set outgrow memory, is a node lagging or disconnected, is a customer causing a hot partition? An alert without an owner, verification steps, and remediation actions does not create operability.

With backups, what holds value is **test-restoring and verifying data usability**, not merely seeing backup jobs report success. With TTL, understand the product's background deletion behavior and do not treat expiration timing as exact to the second; order records subject to retention obligations must follow defined business/legal policies.

## 11. Progressive Practice Roadmap by Increasing Difficulty

Rather than learning disconnected CRUD commands, follow a progressive exercise series:

| Round | Work Done | Deliverable | Gate to Advance |
|---|---|---|---|
| 1. Discovery | Write requirements and sketch order lifecycle; define Q1–Q6 | Requirements and access-pattern matrix | Know which queries are central and which data must be strictly accurate |
| 2. Modeling | Compare at least two embed/reference options, draft sample docs | Aggregate diagram, sample schemas, trade-off table | Can explain how every read/write walks the data |
| 3. Small implementation | Seed data, build minimal CRUD and indexes; test conditional updates | Data-seed scripts, operations, and invariant test results | Queries return right results; duplicate events do not break stated rules |
| 4. Experiment | Formulate H1, generate load, run baseline vs. candidate, read query plans | Run configs, raw metrics, comparison table | Conclusions tied to metrics, with explicit limits and trade-offs |
| 5. Load & resilience | Increase data/load, test hot keys, retries, failover, and restore | Latency, error, consistency, and bottleneck report | Know when and why the design degrades |
| 6. Operations | Build dashboards, alerts, backups, runbooks, and schema-change workflow | Operations handbook with drill results | Can detect, diagnose, and recover from typical failures |

You do not need heavy tooling to begin: a small dataset and two candidate models already teach query reasoning. Yet a small measurement supports conclusions only within that small scope. To generalize about scalability, scale up incrementally under controlled test conditions.

### Engineering Decision Log

For every change, keep a short entry so others can reproduce it:

```text
Decision: Use index (customerId, createdAt DESC, _id DESC) for Q1.
Requirement: 95% of reads for the 20 newest orders finish under 200 ms at target load.
Hypothesis: The index avoids scanning and sorting excessive documents.
Baseline: Current model/index, version, and environment explicitly recorded.
Candidate: Add only one compound index for Q1.
Measure: p50/p95/p99, throughput, errors, keys/docs examined, write/disk cost.
Results: Attach raw logs and iteration counts, not just a single snapshot.
Conclusion: Accept/reject under which conditions; when to re-measure.
```

The log clarifies the boundary between **assumptions**, **evidence**, and **decisions**. It also protects the team from blindly copying an optimization trick from another app without checking real workload.

## 12. Common Learning Mistakes and How to Fix Them

| Learning Habit That Leads Astray | Consequence | How to Fix It |
|---|---|---|
| Learning product names and APIs before having a problem | Hard to explain why a model was chosen | Start from 3–6 read/write scenarios and business invariants |
| Defining "NoSQL is fast" from a single query command | Ignores network latency, concurrency, and error rate | Measure end-to-end plus DB metrics under structured load |
| Embedding all related data into one document | Huge documents, unbounded arrays, expensive updates | Define aggregate boundaries, size caps, and lifecycles |
| Adding indexes on every field | Bloats storage and write cost | Use query frequency, explain plans, and comparative tests |
| Using eventual consistency on every data path | Easily violates payment rules or state ordering | Classify invariants and read/write guarantees per operation |
| Benchmarking only with uniform, tiny, RAM-resident data | Misses hot partitions, disk I/O, and scaling costs | Use skewed data, growing volume, and peak scenarios |
| Testing only happy paths | Unknown behavior on retries, timeouts, or failovers | Inject deliberate faults and verify final state |
| Treating deployment as "done" | No failure detection signals or recovery proof | Establish SLIs/SLOs, dashboards, runbooks, and restore drills |

## 13. Comprehensive Capstone Exercise

**Prompt:** Design storage for an order-management service covering Q1–Q6 above. Use a document engine as the initial option, then critique which parts might fit key–value, wide-column, graph, or SQL better. You do not need to deploy multiple databases just to complete the critique.

**Tasks to complete:**

1. Write at least five business requirements; identify two non-negotiable invariants and two cases where lagged reads are acceptable.
2. Estimate data and traffic distribution; build a Q1–Q6 matrix with keys, frequency, returned payload, and freshness needs.
3. Present two models for `orders` and `items`, explaining how each handles Q1, Q2, and Q3; pick one and justify why.
4. State two falsifiable hypotheses—at least one on indexing and one on embed/reference or partitioning trade-offs.
5. Propose a test dataset, measurements, baseline/candidate setups, and acceptance criteria. If running a real environment, record real metrics and clearly label any simulated estimates separately.
6. Walk through a duplicate payment event scenario and a post-write client timeout scenario: how will the system detect, check, retry, and protect invariants?
7. Write a short runbook for "Q1 p95 latency spikes suddenly" and a restore-drill procedure; specify metrics, diagnostic steps, and incident-closure criteria.

**Self-check questions:**

- If Q1 is blazingly fast while Q4 can double-record a payment, does the model meet requirements? Why or why not?
- If results are only fast on 10,000 documents with one user, how far can the conclusion be generalized?
- Why can adding a single index speed up reads while increasing write latency and storage?
- When Q1 filters by `customerId` and Q5 filters by `status`, does a single shard key serve both well? What else must be measured?
- Is a 5-second dashboard lag acceptable when payment data must be immediately accurate? How do the two flows require different commitments?
- How can you prove a backup actually meets RPO/RTO if you have never test-restored it?

## 14. The Principle Connecting Every Stage of Learning

Learning NoSQL systematically means learning to ask a **connected chain of questions**. Business requirements define access patterns; access patterns lead to aggregates, keys, and indexes; design choices produce hypotheses; measurements reveal within what bounds hypotheses hold; operations test those hypotheses against real growth and real failures. Whenever results fall short, return to the stage causing the issue, make a controlled change, and re-measure.

What you should retain after every cycle is not a slogan like "database X is always best," but the ability to state **what was chosen, based on which requirements, verified by which measurements, accepting which trade-offs, and how you will recognize when the design must change**. That is the foundation for moving from local NoSQL experiments to an operable production data system.
