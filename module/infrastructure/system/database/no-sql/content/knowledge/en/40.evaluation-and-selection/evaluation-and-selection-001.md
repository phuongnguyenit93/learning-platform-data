# Building Evaluation Criteria from Queries, Data, and Target Service Levels

When choosing a NoSQL database for a Java application, engineering teams often receive conflicting recommendations: "Redis is fast", "MongoDB is flexible", "Cassandra handles heavy writes", "DynamoDB reduces operations", "A graph database solves relationships", or "Keep SQL because transactions matter". These statements are only useful when tied to **actual queries, data distribution, quality-of-service targets, and business invariants**. The same product may fit key-based lookups very well yet be poorly suited for a screen requiring many filters; it may fit a projection that tolerates lag yet fail to qualify as the source of truth for payment transactions.

This lesson in **Database NoSQL → Evaluation and Selection** guides you in building a **verifiable evaluation matrix** instead of a generic list of pros and cons. The method starts from three requirement groups:

1. **Queries and operations:** what needs to be read/written, by which keys, how pagination/sorting works, whether there are many JOINs/traversals, how many concurrent operations occur, and which queries are most critical.
2. **Data:** how many records, how sizes are distributed, what relationships and lifecycles exist, how many tenants, the share of large tenants, updates/deletes/TTL, schema versions, and data sensitivity.
3. **Target service levels:** p95/p99 latency, throughput, correctness, consistency, freshness of derived data, availability, RPO/RTO, security, cost, and operability.

From there, the team defines **mandatory conditions (hard gates)**, identifies viable storage models, sets up experiments/PoCs, and only then scores **trade-off criteria using weights**. The lesson includes example evaluation matrices, scoring formulas, Java 21 code, comparisons across SQL and key-value/document/wide-column/graph/search families, benchmarking methodology, fault experiments, and an Architecture Decision Record (ADR) structure.

> **Principle:** **Do not pick a technology first and look for a matching workload afterward.** Start from business and data contracts, give each candidate an opportunity to design its optimal access model, measure against the same end-to-end requirements, and eliminate options that fail mandatory conditions. A high total score **cannot compensate** for double-booking bugs, leaking another tenant's data, or failing to recover within targets.

> **Scope:** QPS, latency, sizes, weights, evaluation scores, and limits in this lesson are educational examples, **not benchmarks from any vendor**. Transaction, index, backup, consistency, quota, and region mechanisms of a product depend on version, configuration, tier, topology, and SDK; when applying them, you must verify documentation and measure in an authorized environment.

## 1. Expected Outputs

A proper evaluation effort should produce:

- **Query catalog** with IDs, filters, sorts, keys, outputs, frequency, and SLOs.
- **Data profile** with cardinality, size, skew, growth, and retention.
- **Invariant map**: who owns the truth, atomic boundaries, uniqueness, authorization, idempotency.
- **Hard gates list** and pass/fail tests.
- **Candidate architectures list** not restricted to a single DB.
- **Weighted criteria matrix**, anchored rubric, and evidence IDs.
- **PoC results** covering correctness, p99, timeouts, resource usage, and cost.
- **Sensitivity analysis** when workload/requirements change.
- **ADR** documenting the choice, rejected options, risks, migration, rollback, and revisit triggers.

The final document must answer: **Why is this option a better fit within what scope, where is the evidence, and when might this conclusion no longer hold?**

### 1.1. Do Not Evaluate One Engine for Every Role

A booking system might keep:
- SQL as the write authority for booking/inventory/payment.
- Document projection for the booking detail screen.
- KV cache for point reads.
- Wide-column for long customer timelines.
- Search index for keyword-based property search.
- Graph projection for multi-hop recommendations.

These are **different roles**. The fact that a cache is faster than a transactional source does not prove it can replace the transactional source.

### 1.2. "Correct" Must Come Before "Fast"

A query returning in 3 ms while missing a tenant predicate is a critical bug. A write reporting success in 15 ms where a retry creates two bookings for the same operationId is equally unacceptable. Performance only matters when **results, permission scope, and durability have already been defined**.

## 2. Process Map

~~~~mermaid
flowchart TD
    Q["Inventory queries and commands"] --> C["Query catalog"]
    D["Data profile, growth and skew"] --> P["Data constraints"]
    S["SLI/SLO, invariants, RPO/RTO"] --> H["Hard gates and measurable rubrics"]
    C --> A["Candidate data models"]
    P --> A
    A --> E["Representative PoC and tests"]
    H --> E
    E --> F{"Mandatory gates pass?"}
    F -->|No| R["Reject or require redesign"]
    F -->|Yes| W["Weighted matrix and uncertainty"]
    W --> T["Sensitivity, cost and operations review"]
    T --> ADR["Architecture Decision Record"]
~~~~

The process can loop back to the modeling step if a PoC reveals a flawed shard key or read pattern; **do not stick with an initial option merely because time has already been invested**.

## 3. Running Scenario: Multi-Tenant Booking Platform

Suppose the system has:
- 30 million bookings; projected to reach 300 million in three years.
- 10,000 tenants; one tenant accounts for roughly 35% of traffic.
- Average booking size of 1 KB, with some large records of tens of KB.
- A customer can have anywhere from 0 to millions of bookings.
- A booking has multiple line items, mostly just a few items.
- Property title, city, and amenities are used on the search screen.
- An inventory slot must not be double-booked.
- Payment callbacks may arrive duplicated or out of order.
- Search is allowed up to 5 seconds of lag.
- Personal data requires tenant isolation, retention, and erasure.
- Java 21 services currently use a relational DB for core transactions.

These are **assumptions for the evaluation exercise**. Do not infer a selection outcome without measuring load/cost and verifying quotas.

### 3.1. Features Have Different Requirements

| Feature | Primary Access | Invariant/Freshness |
| --- | --- | --- |
| Get booking by ID | Tenant + bookingId | Correct scope; may need read-your-writes |
| Booking list | Tenant + customer + sort time | Stable pagination, bounded freshness |
| Create booking | Insert + reserve inventory | No duplicate slot; durable commit |
| Confirm/cancel | Compare version, state transition | No lost updates |
| Payment callback | Lookup operationId + update | Idempotency, audit |
| Property search | Text + filters + ranking | Eventual freshness acceptable |
| Recommendation | Customer–tag–property traversal | Bounded graph query; privacy |
| Financial report | Aggregate by date/tenant | Exactness/reconciliation |
| Privacy deletion | Remove/tombstone multiple sources | No PII resurrection |
| Restore | Snapshot/PITR + verification | RPO/RTO meets contract |

Evaluating a "general-purpose database" using an average score can mask the fact that booking creation is more critical than recommendations.

## 4. Build the Query Catalog Before Designing Storage

A sufficient query inventory records more than just endpoint names. It records:
- Operation ID.
- Source endpoint / caller.
- Lookup keys.
- Filters and operators.
- Sort and pagination.
- Number of records/bytes read and returned.
- Read/write proportion.
- Normal/peak RPS.
- Deadline and latency target.
- Consistency/freshness contract.
- Tenant/field authorization.
- Transaction/invariant if applicable.
- Query owner.

Example:

| ID | Operation | Keys/Conditions | Shape | Illustrative Load |
| --- | --- | --- | --- | --- |
| Q1 | bookingById | tenantId + bookingId | Point read | 1,500 RPS |
| Q2 | bookingsByCustomer | tenantId + customerId; createdAt DESC | Ordered range, cursor | 600 RPS |
| Q3 | calendarByProperty | tenantId + propertyId + date range | Range | 400 RPS |
| Q4 | searchProperties | city + tags + text | Compound/filter/search | 250 RPS |
| Q5 | recommendProperties | Customer, tags, relation depth | Graph traversal | 50 RPS |
| W1 | createBooking | tenant, slot, operationId | Conditional multi-entity workflow | 200 RPS |
| W2 | changeStatus | bookingId + expectedVersion | Versioned update | 100 RPS |
| W3 | reconcilePayment | providerOperationId | Idempotent mutation | 50 RPS |
| E1 | publishEvent | sourceVersion/eventId | CDC/outbox | Follows writes |

### 4.1. Do Not Forget Hidden Queries

Frequently overlooked operations:
- Admin export.
- Compliance erasure.
- Backfill and reindex.
- Repair/backups.
- List entities for background jobs.
- CDC snapshot.
- Analytics.
- Incident reconciliation.
- Cache warm-up.
- Periodic cleanup.

A store that serves Q1/Q2 well but cannot support recovery/backfill within RTO can be the wrong choice.

## 5. Analyzing a Query Deeply Enough

Q2: fetch the 30 latest bookings of C-9 in tenant T-7.

~~~~yaml
queryId: Q2
name: listBookingsByCustomer
requiredKeys: [tenantId, customerId]
filters:
  status: optional
sort:
  - createdAt DESC
  - bookingId ASC
pageSize: 30
maxDateRangeDays: 365
consistency: eventual-with-session-fallback
target:
  p99Milliseconds: 120
  searchProjectionLagSeconds: 5
workload:
  peakRps: 600
  topTenantTrafficShare: 0.35
~~~~

The sheet should document these questions:
- How many bookings does a customer have at p99?
- Do queries typically span 30 days or 5 years?
- Is there significant status filtering?
- Should it return the current propertyTitle or the snapshot at booking time?
- Can createdAt have tied values?
- When an insert occurs between two pages, does the API promise snapshot or live pagination?
- Can it read from a lagging replica/index?
- Is the paging token bound to tenant/filter/version?
- Which index or partition provides the ordering?

### 5.1. Query Shape Suggests a Model Without Prescribing a Product

Q2 can be:
- Served by a SQL compound index.
- Served by a document store compound index.
- Served by a wide-column partition keyed by customer/time bucket.
- Served by KV + a separately synchronized ordered index.

Both the read path and the write/maintenance cost of the proposed model must be measured.

## 6. Classifying Query Shapes

| Access Shape | Example | Commonly Considered Options |
| --- | --- | --- |
| Point key | GET bookingId | KV, document key, row key, SQL PK |
| Ordered range within partition | Customer/day timeline | Wide-column, compound index |
| Multi-attribute query | City + amenities + price | Document indexes, SQL, search |
| Full-text/ranking | Property description | Search index |
| Multi-hop relationship | Customer → tag → property | Graph or precompute |
| Append/event history | Per-entity event stream | Wide-column/event store |
| Counter/conditional write | Inventory | DB supporting atomic/conditional semantics |
| Multi-record business transaction | Booking + reservation | SQL/transaction-capable NoSQL + protocol |
| Analytical aggregation | Finance/BI | Analytical store/warehouse |
| Cache/session | Key with TTL | KV/cache |

The table only helps build a shortlist. A feature advertised as "has indexes" does not prove Query Q4 will be efficient with real filter combinations.

## 7. Data Inventory: Volume and Distribution

A data profile should capture:

| Dimension | Question | Selection Impact |
| --- | --- | --- |
| Total count | Current/future records? | Capacity/index/storage |
| Item size | p50/p99/max bytes? | Document/item limits, IO |
| Tenant count | How many tenants? | Partition/isolation |
| Skew | Top tenant % writes/reads? | Noisy neighbor |
| Cardinality | Unique customers/properties/tags? | Key/index selectivity |
| Relationship | One-to-many or many-to-many? | Embed/reference/graph |
| Update frequency | Which fields change frequently? | Denormalization fan-out |
| Retention | Years, TTL, legal hold? | Storage/compaction/backup |
| Delete patterns | Soft/hard/erasure? | Tombstone/replay |
| Schema versions | How many versions coexist? | Codec/migration |
| Geographic | Region/residency? | Multi-region topology |
| Sensitivity | PII/finance/audit? | Security compliance |

### 7.1. "Having 1 TB of Data" Is Not Enough

One TB containing a few million very large documents behaves differently from one TB containing billions of tiny events. Query performance/backup/index/compaction depend on shape and access patterns.

### 7.2. Measure Distributions, Not Just Averages

Record p50/p95/p99/max of:
- Rows/customer.
- Items/booking.
- Writes/tenant.
- Document/row bytes.
- Update frequency.
- Query result cardinality.
- Partition size.

A tenant accounting for 35% of writes can turn a partition key on tenantId alone into a hotspot despite having many other tenants.

### 7.3. Relationships and Lifecycles Matter

Booking items are typically read and updated together with the booking, so they can be embedded if bounded. Customer profiles are shared across many bookings, so referencing may be preferable to repeating the entire object. Property title may represent a historical snapshot or a current value; these two semantics lead to different synchronization strategies.

## 8. Data Growth and Model Evolvability

Do not only ask whether it scales to 300 million bookings, but also:
- Will the chosen partition/shard key need to change?
- Is online repartition/reshard supported?
- Is double storage temporarily required?
- How long does copying/rebuilding indexes take?
- What is the rollback capability?
- Will clients routing by the old key continue to work?
- Can a large hot tenant be isolated?
- How will cross-bucket queries fan out?

### 8.1. High Cardinality Can Still Hotspot

There are 10,000 tenants, yet one tenant drives most of the traffic. Partitioning by tenantId has a cardinality of 10,000, yet the skew is very high.

### 8.2. Hash vs Range

- Hashing can distribute keys more evenly, but range scans become difficult and cause heavy fan-out.
- Range partitioning helps locality, but writes on monotonically increasing time keys can become hot.
- Time bucketing reduces wide partitions, yet increases merging across multiple partitions when querying long histories.

Choose based on queries, distribution, and experiments rather than a blanket rule that "hash is always good".

## 9. Translating Requirements into Measurable SLIs and SLOs

A statement like "must be fast" lacks meaning. Better examples:

- 99.9% of valid GET booking requests must complete with accurate data within 120 ms end-to-end latency over a 30-day window.
- Timeline query Q2 p99 under 150 ms at 600 requests/s, page size 30, with representative skew.
- 99% of booking changes visible in search within 5 seconds by sourceVersion.
- Booking writes must not create duplicate logical operationIds under retry/lost ACK scenarios.
- Target availability defined per endpoint, accounting for timeouts/correctness.
- Restore achieves 5-minute RPO and 60-minute RTO for defined scenarios.

The numbers above are **example targets**, not any product's SLA.

### 9.1. Latency Must Have a Start and End Point

Measure:
- End-to-end HTTP or driver-only?
- Does it include TLS/auth/serialization?
- Does it include queue/connection-pool wait?
- Does it include retries and timeouts?
- At what load level?
- For which tenant?
- In which region?
- Under which read consistency?

Do not compare driver-only p99 of candidate A against HTTP p99 of B.

### 9.2. Availability Requires Correct Results

An HTTP 200 returning another tenant's record cannot count as a successful request. The SLI must measure **correct successful requests within deadline**, along with error types.

### 9.3. Freshness Differs from Response Latency

Search responding in 20 ms with 10-minute stale data fails a 5-second freshness SLO. Separate:
- Query response latency.
- Source-to-projection lag.
- Read-your-writes behavior.
- Time to convergence after recovery.

### 9.4. RPO Differs from RTO

- RPO: maximum acceptable data loss according to the recovery point.
- RTO: time required for the system to return to an acceptable service level.
- Replication/failover can improve availability, yet cannot replace backups against logical deletion/corruption.
- A backup job reporting SUCCESS is not enough: you must test restore/decrypt/verify.

## 10. Business Invariants Are Hard Gates

Before scoring, explicitly state what **must never be violated**:

1. Never create two CONFIRMED bookings for a slot that allows only one allocation.
2. Never double-charge for the same payment operationId.
3. A conditional update with an old expectedVersion must not overwrite a newer version.
4. Tenant A cannot read/write tenant B.
5. Privacy deletion cannot be resurrected by stale backfill/CDC events.
6. Internal fields must not be exposed via unauthorized projection/sort/filter.
7. An ACKed write must have durability according to a specific contract.
8. Client timeouts where server commit is UNKNOWN must be reconcilable.
9. Actual RPO/RTO must meet approved targets or have an approved exception.
10. Data residency/encryption/retention must satisfy policy.

### 10.1. Hard Gates Cannot Be Compensated by Speed

An engine with 5 ms p99 whose booking creation workflow can double-book under a network partition must **FAIL** for the booking source role, even if its overall performance/cost score is high.

### 10.2. "Supports Transactions" Does Not Prove an Invariant

You must ask:
- Is atomicity per key/document/partition or across multiple records?
- What isolation level?
- How are conditional conflicts handled?
- What happens on retry after timeout?
- How do transactions work across shards/regions?
- How are external payment provider actions outside the database transaction handled?

### 10.3. Not Every Read Needs to Be Linearizable

Search/recommendations can be eventual, whereas booking details immediately after confirmation may require read-your-writes. The evaluation matrix should distinguish per operation rather than applying one blanket consistency label to the entire system.

## 11. Mandatory Conditions vs Trade-off Criteria

Divide into three groups:

**A. Hard gates:** If not met, reject or require redesign. Examples: tenant isolation, inventory invariant, legal residency, restore capability.

**B. Scored preferences:** Can be traded off after passing gates. Examples: cost, latency headroom, simplicity, developer productivity.

**C. Unknowns/assumptions:** Lacking evidence; require a PoC or sensitivity test. Examples: hot tenant growth, vendor regional quotas, rebuild speed at 300M records.

Do not turn **UNKNOWN** into a 3/5 score to fill empty cells; that hides risk behind false precision.

### 11.1. Illustrative Hard Gate Table

| ID | Gate | Verification Test | Pre-PoC Status |
| --- | --- | --- | --- |
| G-01 | Cross-tenant isolation | Auth read/write/export tests | UNKNOWN |
| G-02 | No double-book | Two-writer, retry/lost ACK | UNKNOWN |
| G-03 | Payment idempotency | Duplicate callback + ledger | UNKNOWN |
| G-04 | Stable pagination | Same-time keys, cursor test | UNKNOWN |
| G-05 | Durability semantics | Failover after ACK | UNKNOWN |
| G-06 | Restore RPO/RTO | Full restore drill | UNKNOWN |
| G-07 | Residency/encryption | Security review | UNKNOWN |
| G-08 | Data erasure | Tombstone + rebuild test | UNKNOWN |
| G-09 | Critical query capacity | Peak/skew benchmark | UNKNOWN |

You may record PASS, FAIL, UNKNOWN, or CONDITIONAL, but CONDITIONAL must include a risk mitigation design, an owner, and the missing experiment.

### 11.2. Apply Gates to the Right Role

A recommendation graph projection does not need to directly handle payment idempotency if the payment authority lives elsewhere. However, the **overall architecture** must still pass that gate. Do not score a technology outside its scope and use an aggregate score to draw the wrong conclusion.

## 12. Measurable Evaluation Matrix Template

| ID | Category | Measurement | Unit / Oracle | Evidence |
| --- | --- | --- | --- | --- |
| Q-1 | Query | Lookup tenant+bookingId | p99, exact ID, RPS | Benchmark + integration |
| Q-2 | Query | Customer timeline | Ordered IDs/cursor, p99 | Query test |
| Q-3 | Query | Compound filters/search | Selectivity, latency, relevance | Search PoC |
| D-1 | Data | Hot partition | Max saturation/latency | Skew test |
| D-2 | Data | Large items/partitions | Max bytes, read amp | Size tests |
| W-1 | Writes | Conditional booking | Duplicate violations | Concurrency fault |
| W-2 | Writes | Idempotent retries | Effects per operationId | Lost ACK test |
| C-1 | Consistency | Session read | Min version seen | RYW test |
| C-2 | Consistency | Derived freshness | Source-to-index lag | CDC measurement |
| R-1 | Reliability | Failover correctness | Recovery time + data | Chaos test |
| R-2 | Reliability | Backup/restore | Actual RPO/RTO | DR drill |
| S-1 | Security | Authorization | Violations | Security integration |
| O-1 | Operations | Monitoring/repair readiness | Rehearsed runbook | Ops drill |
| T-1 | Cost | Three-year TCO | Currency/time | Cost scenarios |
| M-1 | Migration | Reversible cutover | Time/data drift | Pilot |

This is where opinions become **testable questions**.

## 13. Designing the Candidate Architecture Shortlist

Avoid putting Redis, MongoDB, Cassandra, and SQL in one table and asking "who wins everything". Instead, select architectural options:

- A. Current SQL with indexing/partitioning.
- B. SQL source + Redis cache Q1.
- C. SQL source + document booking summary Q1/Q2.
- D. SQL source + wide-column timeline Q2/Q3.
- E. SQL source + search index Q4.
- F. SQL source + graph projection Q5.
- G. Migrate source writes to a transaction-capable NoSQL candidate, along with designed idempotency/conditional invariant workflows.

### 13.1. Each Candidate Must Have Clear Boundaries

Document:
- Which features move?
- Where is the source of truth?
- Where is data duplicated?
- Are updates via CDC/outbox or synchronous writes?
- What staleness is permitted?
- Which query APIs call the store?
- Who owns backup/rebuild/DR?

### 13.2. Multi-Store Models Must Also Account for Cost

An option with 5 services/DBs must also account for:
- Broker/CDC.
- Auth/IAM.
- Backfill and replay.
- Monitoring.
- Operational complexity.
- Schema compatibility.
- Incident response.
- Cross-store consistency.

Do not locally optimize a single GET while ignoring system-wide impact.

## 14. Qualitative Table for Storage Model Families

| Storage Family | Starting Access Pattern | Mandatory Checks |
| --- | --- | --- |
| SQL/relational | Transactions, flexible JOINs, indexes | Scaling, cost, connection limits |
| KV/cache | Point key, TTL, session, simple counters | Multi-key consistency, hot key, index maintenance |
| Document | Aggregates, nested fields, compound indexes | Document size, embedding, shard/index costs |
| Wide-column | Partition-local ranges, ordered timeline | Hot/wide partitions, bucketing, tombstones |
| Graph | Multi-hop traversal, relationships | Supernodes, depth/fan-out, auth per edge |
| Search | Text/ranking/compound discovery | Index freshness, rebuild, query cost |
| Analytical | Cross-domain reports, columnar scans | ETL freshness, not write authority |

This is a **hypothesis map**, not a 1–5 scorecard. Engines within the same family also differ in transactions, consistency, indexing, regional replication, and pricing.

## 15. Comparing Query Capability via Physical Access Paths

For each Q, require the team to answer:

1. Input keys and schema type?
2. Starting partition/shard/row/document?
3. Which index is used?
4. How many partitions are accessed?
5. Is there a scan before filtering?
6. Is sorting done in the index or in memory?
7. Which fields does the keyset cursor use?
8. Can the query hit a hot tenant/partition?
9. Does it read from primary/follower/index, and with what consistency?
10. If data grows 10×, how does cost scale?

### 15.1. Q1 Point Lookup

The key tenantId+bookingId enables direct routing in many models. If indexed only by customerId+date, looking up by bookingId may require an additional index or scan. The scorecard must reflect the actual path, not just the database name.

### 15.2. Q2 Timeline

Partitioning by tenant/customer/day makes single-day queries easy, yet 5 years of history require merging many buckets. A compound index on tenant/customer/createdAt has different properties. Sorting, pagination, fan-out, hotspots, and cost must be measured.

### 15.3. Q4 Search

A query on city+amenities+keyword may require an inverted index/ranking rather than a simple key GET. A database offering secondary indexes does not guarantee every filter combination is efficient.

### 15.4. Q5 Graph

If recommendations rely only on 5 fixed tags, a precomputed KV list may suffice. If queries traverse multiple hops with changing traversal paths, a graph engine is worth testing. Measure actual degree distribution and supernodes.

## 16. Authorization and Sensitive Data

The evaluation matrix must include:
- IAM, authn/authz.
- Multi-tenant isolation.
- Field-level visibility.
- Encryption in transit/at rest.
- KMS/key recovery.
- Audit logs.
- Private networking.
- Data residency.
- Backup access.
- Retention/erasure.
- Query DSL/operator allowlist.
- Resource quotas against abusive queries.

### 16.1. Auth Must Not Be Excluded When Measuring End-to-End Benchmarks

A PoC without TLS/auth/tenant checks can look faster than production. When deciding based on user experience, test a path equivalent to production.

### 16.2. Hidden Fields Can Still Leak

Sorting/filtering/aggregating on internalScore can leak information through ordering or counts. Evaluate query permissions as well as response projection, not just JSON output.

### 16.3. Privacy Deletion Is an Architectural Test

When deleting a customer at the source, copies in:
- Document projection.
- KV cache.
- Wide-column read table.
- Search index.
- Graph edges.
- Backup/staging per policy.

must be handled. Tombstone/version-aware application prevents stale events or backfills from resurrecting deleted data.

## 17. Separating Performance and Correctness Criteria

Example:

| Criterion | How Measured | Is Gate? |
| --- | --- | --- |
| Booking unique | Double booking violations | Yes |
| Tenant isolation | Cross-tenant accesses | Yes |
| Q1 p99 ≤ 120 ms at peak | Latency distribution + timeout | Yes or threshold |
| Q2 p99 as low as possible | Headroom vs target | Scored if gate passed |
| Search freshness ≤ 5 s | SourceVersion age lag | Yes if contract required |
| Compression ratio | Storage saved | Scored |
| Cost per 1M operations | Billing estimate/test | Scored |
| Deployment simplicity | Rehearsed time/runbook | Scored |
| RPO/RTO | Actual restore drill | Yes |

A target can have both a **gate threshold** and a **headroom score** beyond the gate. Do not award 5/5 for p99 to compensate for 10% request timeouts.

## 18. Weighted Matrix After Hard Gates

A weight set for a read projection:

| Category | Weight |
| --- | ---: |
| Query fit + p99 | 25 |
| Growth/skew scalability | 20 |
| Freshness/consistency | 15 |
| Recovery/reliability | 15 |
| Security/governance | 10 |
| Three-year TCO | 10 |
| Team/operational fit | 5 |
| **Total** | **100** |

This is an **example for a read projection**, not to be applied verbatim to a payment source. For payments, correctness/durability are typically hard gates and risk priorities may differ.

### 18.1. Lock Weights Before Viewing Scores

Adjusting weights after seeing a preferred candidate win or lose easily turns the matrix into a tool for rationalizing a predetermined decision.

### 18.2. Involve Stakeholders

Include product, engineering, SRE, security, finance, and data teams. The weight 25 for queries is a **policy priority**, not a measured technical metric.

### 18.3. Avoid Double-Counting

Latency, throughput, and scalability are interrelated. If listing three separate items, clearly define:
- Latency at target load.
- Max sustainable throughput.
- Scale growth and skew tolerance.

## 19. Anchored Scoring Scale Instead of Gut Feel

A 1–5 rubric:

| Score | Illustrative Meaning |
| --- | --- |
| 1 | Fails to meet, far from target |
| 2 | Partially meets with major workarounds/risks |
| 3 | Meets minimum threshold, low headroom |
| 4 | Meets with clear headroom and appropriate evidence |
| 5 | Exceeds well with proven headroom, recoverability, and operations |

Each score requires evidence, workload, configuration, and owner, for example:

> Q2: 600 req/s, top tenant 35%, pageSize=30, compound index built; p99=95 ms, timeout=0.02%, exact sorted IDs; RUN-Q2-007. Score 4/5 per rubric.

This is a **hypothetical data sample**, not an executed test.

### 19.1. UNKNOWN Must Not Default to Average 3

Missing a hot partition experiment? Record UNKNOWN, LOW confidence, and an action item. Filling in 3 turns missing evidence into a fake average score.

### 19.2. N/A Differs from UNKNOWN

If a graph projection does not perform payment writes by scope, payment-source criteria may be N/A for that component, yet the hard gate of the **overall architecture** still requires the payment source to satisfy it.

### 19.3. Scores Have an Expiration Date

A PoC from an older schema/driver version or traffic distribution before a tenant grew rapidly may no longer be representative. Record the evidence date and revisit triggers.

## 20. Scoring Formula

For criteria with weights \(w_i\), scores \(s_i\) on 1–5, and total weight 100:

\[
S = \sum_{i=1}^{n} w_i \frac{s_i}{5}
\]

For example, a Q-fit criterion with weight 25 and score 4 contributes \(25\times4/5=20\) on a 100-point scale.

**Only compare total scores among candidates that passed hard gates and have complete data across the same scope.** S=84 does not mean an "84% probability of success" and does not replace approval authority.

### 20.1. Score the Architecture, Not an Isolated DB

If the candidate is SQL+Redis:
- The Q1 cache hit path must account for both hit rate and miss fallback.
- TCO must include SQL, Redis, and invalidation.
- Recovery must include cold-cache behavior.
- Correctness must check stale fill/tenant namespacing.

### 20.2. Small Score Differences May Be Insignificant

A=82 and B=80 can flip when the cost model or skew changes. Do not declare a decisive winner if experiments carry high uncertainty.

## 21. Illustrative Scorecard with Evidence Status

Scope: **customer timeline read projection**. SQL remains the write authority.

| Criterion | Weight | SQL indexed | Document projection | Wide-column timeline | KV ordered index |
| --- | ---: | --- | --- | --- | --- |
| Q2 sort/cursor | 25 | PoC required | PoC required | PoC required | PoC required |
| Hot tenant scaling | 20 | Skew test needed | Shard test needed | Partition test needed | Hot-index test needed |
| Freshness | 15 | Source read per contract | CDC lag to measure | CDC lag to measure | Multi-key view lag |
| Recovery | 15 | Restore drill | Rebuild/restore | Rebuild/repair | Cache/index rebuild |
| Security | 10 | Authz tests | Authz tests | Authz tests | Key namespace tests |
| Cost | 10 | Index/query cost | Cluster+CDC+indexes | Partitions+repair | Source+ordered index |
| Operations | 5 | Team readiness | Team readiness | Team readiness | Team readiness |
| **Decision** | **100** | **UNKNOWN** | **UNKNOWN** | **UNKNOWN** | **UNKNOWN** |

This table intentionally **leaves unmeasured scores blank**. To choose, run PoCs under the same contract.

### 21.1. NoSQL Might Not Be Needed

If SQL query Q2 already meets p99, scales to target, has backup/DR, and is cost-effective, adding a NoSQL store just to change technology may not be worthwhile. "Keep SQL" is a valid candidate.

## 22. PoCs Must Start with Falsifiable Hypotheses

Example:

> With 100 million bookings, top tenant at 35% traffic, pageSize 30, and 600 Q2 req/s, architecture X achieves p99 ≤120 ms, timeout rate within error budget, exact tenant/order, and stays within hot-partition quotas.

Another PoC:

> When two booking requests contend for the same slot, a lost ACK occurs after commit, and the client retries with the same operationId, a source-write workflow still creates only one logical booking, inventory never goes negative, and payment is never double-charged.

### 22.1. PoC Plan Template

- Hypothesis ID.
- Candidate data model.
- Query/command contract.
- Synthetic data generator and seed.
- Data size/shape/skew.
- Driver/engine version.
- Index/partition definition.
- Workload arrival rate.
- Timeout/retry/consistency settings.
- Correctness oracle.
- Metric collection.
- Pass/fail threshold.
- Fault cases.
- Cleanup/repro instructions.

### 22.2. Prioritize Hard-Gate Experiments Early

If an architecture might violate uniqueness or residency, test that before optimizing p99. An experiment that detects infeasibility early saves significant effort.

### 22.3. Do Not Assume a Simplified PoC Remains Fair

Skipping auth, encryption, replication, or business payloads to benchmark one candidate skews the comparison. Document differences and re-measure end-to-end before finalizing.

## 23. Representative Synthetic Dataset for Distribution

An illustrative configuration:

~~~~yaml
dataset: booking-evaluation
generatorVersion: 1
seed: 565001
recordCount: 10000000
bookingBytes:
  p50: 1200
  p99: 8000
tenantDistribution:
  tenantCount: 2000
  largestTenantRequestShare: 0.35
queryMix:
  bookingPointRead: 0.50
  timelineRead: 0.20
  propertyCalendar: 0.10
  conditionalWrite: 0.10
  search: 0.10
specialCases:
  - sameBookingIdAcrossTenants
  - sameCreatedAtSortTie
  - tombstoneAfterUpsert
  - legacySchema
  - hotCustomer
  - largeDocument
~~~~

This is a sample dataset, not a required standard. Generate **synthetic data** to avoid bringing real PII into PoCs.

### 23.1. Large Data Volume Is Not Enough Without Skew

A uniform random generator giving every tenant nearly equal writes will not reproduce a hot tenant driving 35% of traffic.

### 23.2. Two Fixture Levels

- **Small logic fixture:** verifies exact keys/tenants/sorting/versions/deletes.
- **Large scale fixture:** verifies indexes/partitions/compaction/hotspots/throughput.

Do not use 10 million records to replace a 3-record test with explicit tie-breakers; likewise, do not use 3 records to draw conclusions about scale.

### 23.3. Boundary Cases Can Be Tested

Include:
- Max document/item size per policy.
- Long/numeric overflow.
- Null/missing.
- TTL expiry.
- Large IN/filter.
- Deep pagination.
- High-degree graph node.
- Very wide partition.

## 24. Fair Benchmarking Across Models

Common conditions to maintain:
- Same business query semantics.
- Same logical data and skew.
- Same offered load.
- Same response payload.
- Same availability/consistency contract where possible.
- Same TLS/auth scope.
- Same test window and success definitions.
- Same fault cases.
- Index/schema readiness verified.
- Warm-up and compaction/GC observed.

### 24.1. Do Not Force Identical Physical Schemas

A SQL compound index, a document compound index, and a query-driven Cassandra table have different structures. A fair comparison keeps **the same end-to-end functionality**, allowing each store to design its appropriate access path.

### 24.2. Account for All Extra Components

If Cassandra needs three materialized tables and CDC, count storage, writes, lag, and repair/rebuild across all three. If Redis relies on SQL fallback, count source QPS during cache misses and network outages.

### 24.3. Correct Results Matter as Much as Latency

Report:
- Exact IDs/order.
- Tenant scope.
- Stale/duplicate/missing.
- Write invariants.
- Error/timeout fraction.
- p50/p95/p99.
- Achieved throughput.
- CPU/IO/memory.
- Retry amplification.

## 25. Do Not Fall into Coordinated Omission

In a closed-loop load generator, the next request is only sent after the previous one completes. When the database slows down, the arrival rate drops automatically; completed requests may show a "nice" p99 because the load that should have arrived was never sent.

To test a fixed-arrival workload:
- Planned arrivals.
- Actual sent.
- Completed.
- Dropped/queued.
- Timeout.
- Scheduler lag.
- End-to-end latency including queuing per contract.

### 25.1. Do Not Report "Achieved 2,000 RPS" When Only 1,000 Executed

You must prove the generator actually sent the full rate and the database completed the expected operations within deadline. If slow, evaluate overload behavior as well.

### 25.2. Report Timeouts Alongside p99

If 10% of requests time out and p99 is computed only over the 90% successes, the metric hides the issue. Set a timeout budget and measure all outcomes.

### 25.3. Test Bursts and Skew

Stable average RPS does not mean the system withstands:
- Tenant bursts.
- Cache stampedes.
- Reindex/catch-up.
- Compaction spikes.
- Node failovers.
- Cross-region reconnects.

## 26. Benchmarking Query and Storage Cost

An access pattern can return correct results while reading far too much:
- Full scan followed by filter.
- Scatter-gather across many shards.
- Secondary index with low selectivity.
- Graph traversal through a supernode.
- KV requiring N+1 fetches.
- Wide-column querying too many buckets.
- Complex aggregation.

Measure:
- Database items/bytes scanned.
- Items returned.
- Network round trips.
- Index read cost.
- CPU per query.
- Hot partition utilization.
- Number of fan-out branches.
- Compaction/write amplification.
- Memory allocations.

### 26.1. Read Amplification

If returning 30 records scans hundreds of thousands of records, that signals a flawed query model even if a single run on a small dataset does not look slow yet.

### 26.2. Write Amplification

If a booking appears in source + customer timeline + property calendar + search + cache, one write can trigger multiple updates and retries. The cost of maintaining those copies must be counted.

### 26.3. Query Plans Can Change as Data Grows

An index optimal at 100,000 records may behave differently at 300 million records. Test growth stages and inspect explain plans/metrics per engine.

## 27. Testing Consistency, Failover, and Network Faults

A candidate performing well under normal networking does not yet prove:
- Lost ACK after commit does not create duplicates.
- Leader failover does not lose writes beyond the durability contract.
- Old leader is fenced.
- Reads via replica/index do not violate freshness requirements.
- Stale CDC events do not overwrite newer sourceVersions.
- Delete tombstones are not resurrected.
- Partitions do not cause double-booking.
- Recovery lag does not exceed targets.

### 27.1. Quorum per Operation

Evaluate consistency level, read/write concern, and quorum against the actual topology. Do not label a database "CP" or "AP" and assume all reads/writes share the same behavior.

### 27.2. UNKNOWN Commit

Client timeouts can happen after server commit. You must have a logical operationId and reconciliation, rather than retrying with a new ID and assuming the old write rolled back.

### 27.3. CDC/Index Recovery

If a source write succeeds while search fails to update due to a network partition:
- Source remains authoritative.
- Search freshness may be violated.
- Consumers must replay idempotently.
- Old backfills must not overwrite newer versions.
- Catch-up time and cost must be measured.

## 28. RPO/RTO and Backup Recovery as Measurable Criteria

A DR drill includes:
1. Defining the incident and recovery boundary.
2. Selecting snapshot/PITR/log chain.
3. Provisioning an isolated target environment.
4. Restoring and replaying per supported procedure.
5. Verifying schema/index/ACL.
6. Comparing key membership/versions/canonical digests.
7. Checking business invariants.
8. Cutover/routing/fencing.
9. Measuring actual RPO/RTO.
10. Post-recovery cleanup and evidence.

### 28.1. Replication Is Not Backup

An erroneous DELETE command can replicate to all replicas. Backups must have independent retention/restore per the threat model and be verified.

### 28.2. RTO Consists of Multiple Phases

\[
RTO_{\mathrm{actual}}=
T_{\mathrm{detect}}+T_{\mathrm{decide}}+
T_{\mathrm{provision}}+T_{\mathrm{restore}}+
T_{\mathrm{verify}}+T_{\mathrm{cutover}}
\]

Measuring only the duration of the restore command is incomplete.

### 28.3. Selective Restore

If only one collection or 100 records are corrupted, staging restores, selective export, and conditional patching can help avoid rolling back the entire cluster to an older snapshot.

## 29. Team/Operational Readiness

The matrix should include:
- Monitoring for p99, hot partitions, and replication lag.
- Alerts and per-tenant diagnostics.
- Backup age and last verified restore.
- Failover/repair/reindex runbooks.
- On-call ownership.
- Training time.
- Schema/partition tuning skills.
- Incident response cost.
- Vendor support/escalation.
- Upgrade/migration automation capability.

### 29.1. Managed Services Still Require Operations

The provider may manage nodes, yet the application must still manage:
- Data model.
- Queries/indexes.
- IAM.
- Retry/idempotency.
- Quotas/cost.
- CDC.
- Security.
- Backups/restore policy.
- Business reconciliation.

### 29.2. Score "Team Fit" with Evidence

For example, rehearsed runbooks, useful dashboards, and successful incident drills are better evidence than "the team likes this technology".

## 30. Three-Year TCO

A model:

\[
TCO =
C_{\mathrm{compute}} + C_{\mathrm{storage}} +
C_{\mathrm{read/write}} + C_{\mathrm{network}} +
C_{\mathrm{replication}} + C_{\mathrm{backup}} +
C_{\mathrm{observability}} + C_{\mathrm{people}} +
C_{\mathrm{migration}} + C_{\mathrm{risk}}
\]

Components have different units and uncertainties; do not arbitrarily convert "risk points" into currency without explicit assumptions and methodology.

### 30.1. Do Not Look Only at Instance Price

Include:
- Index storage.
- Replication copies.
- CDC broker throughput.
- Cross-zone/region egress.
- PITR/backup.
- Restore drill/rebuild.
- Request charges.
- Headroom for peak/failover.
- Operations/staff.
- Observability/log retention.
- Migration and decommissioning.
- Vendor exit cost.

### 30.2. Model Multiple Scenarios

At minimum:
- Current baseline.
- Traffic 3×, data 3×.
- Data 10×, traffic 5×.
- Top tenant 70% writes.
- Region loss/rebuild.
- Increased compliance retention.

An option that is cheap in steady state yet lacks enough capacity to reindex/restore within RTO carries high operational risk.

### 30.3. Record Pricing by Current Region/Tier

Do not use outdated price tables or promotional pricing as confirmed cost; record quote date, region, tier, and quotas.

## 31. Sensitivity Analysis Before Finalizing

Test changing assumptions:

| Change | What to Re-test? |
| --- | --- |
| Top tenant 35% → 70% | Hot partition, fairness, throttling |
| Q2 p99 target 120 → 60 ms | Latency headroom |
| Search freshness 5 → 1 s | CDC/index throughput |
| Data 30M → 300M | Index, backup, partition, cost |
| RTO 60 → 10 minutes | Restore capacity/quorum strategy |
| More dynamic filters | Index flexibility vs query cost |
| Region outage | Failover, conflict, RPO |
| Stricter security retention | Erasure/backup lifecycle |
| Team size halved | Operational burden |

### 31.1. A 2-Point Score Gap Is Not Enough Under High Uncertainty

Candidate A=82 and B=80 may flip when growth or cost assumptions change. Document sensitivity results across scenarios rather than turning 82 into an "82% chance of success".

### 31.2. Turn Important UNKNOWNs into Action Items

If rebalancing time at 300M records is unknown:
- Mark UNKNOWN.
- Pick an experiment.
- Assign an owner.
- Set a deadline.
- Note gate dependency.
- Do not draw firm conclusions before obtaining evidence.

## 32. Java 21: Scorecard Representation Structure

A set of typed records avoids mixing up metrics, scores, and evidence:

~~~~java
import java.util.List;
import java.util.Map;

public record Criterion(
        String id,
        String description,
        int weight,
        boolean mandatory
) {
    public Criterion {
        if (id == null || id.isBlank()
                || description == null || description.isBlank()
                || weight < 0 || weight > 100) {
            throw new IllegalArgumentException("invalid criterion");
        }
    }
}

public record Assessment(
        int score,
        boolean demonstrated,
        String evidenceId,
        String explanation
) {
    public Assessment {
        if (score < 1 || score > 5) {
            throw new IllegalArgumentException("score");
        }
        if (evidenceId == null) {
            evidenceId = "";
        }
    }
}

public record Candidate(
        String name,
        Map<String, Assessment> assessments
) {
    public Candidate {
        if (name == null || name.isBlank()
                || assessments == null) {
            throw new IllegalArgumentException("candidate");
        }
        assessments = Map.copyOf(assessments);
    }
}

public record Evaluation(
        String candidateName,
        boolean eligible,
        double weightedScore,
        List<String> blockers
) {}
~~~~

### 32.1. An Evaluator for Illustration Only

~~~~java
import java.util.ArrayList;
import java.util.List;

public final class MatrixEvaluator {
    private MatrixEvaluator() {}

    public static Evaluation evaluate(
            List<Criterion> criteria,
            Candidate candidate
    ) {
        int totalWeight = criteria.stream()
                .mapToInt(Criterion::weight)
                .sum();

        if (totalWeight != 100) {
            throw new IllegalArgumentException(
                    "weights must sum to 100"
            );
        }

        double points = 0.0;
        List<String> blockers = new ArrayList<>();

        for (Criterion criterion : criteria) {
            Assessment a = candidate.assessments()
                    .get(criterion.id());

            if (a == null || !a.demonstrated()
                    || a.evidenceId().isBlank()) {
                blockers.add(
                        criterion.id() + ": missing evidence"
                );
                continue;
            }

            if (criterion.mandatory() && a.score() < 4) {
                blockers.add(
                        criterion.id() + ": hard gate not met"
                );
            }

            points += criterion.weight() *
                    (a.score() / 5.0);
        }

        return new Evaluation(
                candidate.name(),
                blockers.isEmpty(),
                points,
                List.copyOf(blockers)
        );
    }
}
~~~~

**Important limitation:** This is an example scoring scale; using a score of 4 as a gate is merely an illustrative policy. In a real system, a hard gate should have an **independent pass/fail assertion**, not rely solely on a subjective score. If any criterion lacks evidence, weightedScore is only partial and must not be used for ranking.

### 32.2. Scores Are Evidence Metadata, Not Evidence Generators

You can add:
- Measurement run ID.
- Engine/driver/config version.
- Dataset seed.
- Test date.
- Reviewer.
- Confidence.
- Pass/fail.
- Artifact link.
- Known limitations.

Scorecard code does not run benchmarks; it only organizes decisions based on collected results.

## 33. Java 21: Example Creating a Candidate

~~~~java
import java.util.List;
import java.util.Map;

public final class ExampleScorecard {
    public static void main(String[] args) {
        List<Criterion> criteria = List.of(
                new Criterion("QUERY", "Query fit", 25, true),
                new Criterion("SCALE", "Skew scaling", 20, false),
                new Criterion("FRESH", "Freshness", 15, true),
                new Criterion("RECOVER", "Recovery", 15, true),
                new Criterion("SEC", "Security", 10, true),
                new Criterion("COST", "TCO", 10, false),
                new Criterion("OPS", "Operations", 5, false)
        );

        Candidate option = new Candidate(
                "Document-timeline-projection",
                Map.of(
                        "QUERY", new Assessment(
                                4, true, "RUN-Q2-007", "Measured p99"),
                        "SCALE", new Assessment(
                                3, true, "RUN-SKEW-011", "Moderate headroom"),
                        "FRESH", new Assessment(
                                4, true, "RUN-CDC-004", "Bounded lag"),
                        "RECOVER", new Assessment(
                                4, true, "RUN-DR-002", "Rebuild drill"),
                        "SEC", new Assessment(
                                5, true, "RUN-AUTH-006", "Tenant checks"),
                        "COST", new Assessment(
                                3, true, "COST-003", "Forecast scenario"),
                        "OPS", new Assessment(
                                4, true, "OPS-005", "Runbook practiced")
                )
        );

        Evaluation result =
                MatrixEvaluator.evaluate(criteria, option);

        System.out.println(result);
    }
}
~~~~

**RUN-Q2-007** and the evidence IDs here are completely **hypothetical**; do not claim an option has PASSED without experiments. A real evaluation needs stored artifacts, version logs, and independent review.

## 34. From Scorecard to Architecture Decision Record

An ADR should contain:

1. **Context:** features, workload, data, and constraints.
2. **Scope:** source, projection, cache, or search.
3. **Mandatory conditions:** business/security/recovery.
4. **Options:** both keeping SQL and candidate architectures.
5. **Design of each option:** keys/indexes/partitions, consistency.
6. **Evidence:** PoC run IDs, pass/fail, dataset/config.
7. **Score matrix:** pre-locked weights and rubric.
8. **Uncertainty:** UNKNOWNs and remaining risks.
9. **Trade-offs/cost:** scale, TCO, team.
10. **Decision:** selection, scope, rationale.
11. **Migration:** backfill/CDC/shadow/canary.
12. **Rollback/failback:** when possible, when not.
13. **Monitoring:** SLO, drift, backup, cost.
14. **Revisit triggers:** load, data, compliance, tech changes.

### 34.1. Example Conditional Decision

> Keep the relational DB as the source for booking/payment because it currently satisfies inventory/uniqueness invariants and has rehearsed runbooks. Evaluate a read projection partitioned by customer/time bucket for Q2. Only shift read traffic once tenant isolation, exact pagination, p99, freshness, rebuild, and hot-tenant tests pass. Search remains a derived index. Do not move payment authority in the same phase.

This is an **example of presenting reasoning**, not a mandatory choice for every system.

### 34.2. Good Decisions Record Why Other Options Were Not Chosen

If the KV projection requires a more complex ordered index than the document projection, document the cost/maintenance reasons. If wide-column fails to meet hot-tenant latency, record the test and improvement conditions. Do not erase data about losing options from the ADR.

## 35. Migration/Rollback Is a Criterion of Its Own

### 35.1. Read Projection

A roadmap:
1. SQL source remains authoritative.
2. Capture snapshot H.
3. Backfill projection.
4. CDC/outbox events with sourceVersion/eventId.
5. Version-aware apply; tombstones.
6. Shadow reads and canonical diff.
7. Canary traffic 1%→100% gated by checks.
8. Roll back reads to SQL if drift/p99 violates SLOs.
9. Rebuild/repair when needed.

### 35.2. Source-of-Truth Migration

Harder:
- Must migrate uniqueness/transactions.
- Single writer authority and fencing.
- Idempotency keys.
- UNKNOWN commit reconciliation.
- External payment side effects.
- Reverse sync/failback.
- SQL can become stale once NoSQL accepts writes.

You cannot safely "flip a feature flag back to SQL" if the old source missed writes after cutover.

### 35.3. Estimating Real Backfill Volume

Calculate:
- Data to copy.
- Source read capacity.
- Destination write capacity.
- Index build time.
- CDC rate/chasing lag.
- Retries.
- Error/quarantine handling.
- Compatibility.
- Validation time.
- Cutover window.
- Temporary doubled storage.

## 36. Observing the System After the Decision

A scorecard is only valuable if assumptions are measured post-rollout:
- p99 by query/tenant.
- Hot partitions.
- Index/CDC lag.
- Stale projection counts.
- Unknown commits.
- Retry amplification.
- Quorum/failover events.
- Backups/last verified restore.
- Costs and growth.
- Error budget burn.
- Privacy erasure reconciliation.
- Query mix drift.

### 36.1. Revisit Triggers

Examples:
- Q2 p99 exceeds 120 ms consecutively per SLO.
- Top tenant > 60% of traffic.
- CDC freshness p99 > 5 seconds.
- Number of wide partitions exceeds policy.
- RTO drill fails.
- Cost per million operations exceeds budget.
- An unplanned query pattern emerges.

### 36.2. Do Not Treat a Choice as Permanent

Even if today's decision is right, workloads and regulations can change. Store evidence/versions so you can re-evaluate rather than starting from zero.

## 37. Example Decision Criteria for Three Features

### 37.1. Booking Source

Priorities:
- Durable writes.
- Inventory uniqueness.
- Idempotent operation IDs.
- Transaction/conditional scope.
- Tenant security.
- RPO/RTO.
- Data lineage/audit.

An ultra-fast candidate that cannot protect these does not pass.

### 37.2. Customer Timeline

Priorities:
- Tenant+customer partition routing.
- Stable sort/cursor.
- Bounded range.
- High-cardinality/skew handling.
- Projection freshness.
- Rebuild from source.
- TCO across long history.

You may choose SQL indexed queries, document, or wide-column based on measured results.

### 37.3. Property Recommendation

Priorities:
- Multi-hop query fit.
- Graph degree distribution.
- Bounded depth.
- Privacy/tenant scope.
- Versioned freshness.
- Rebuild cost.

If the need is only "top 20 similar properties" computed in batch, a precomputed list can be used instead of a graph engine.

## 38. How a Technical Evaluation Session Typically Runs

### Step 1 — Define the Decision

Are we choosing:
- A new store replacing the source?
- A read model?
- A cache?
- Search?
- Graph recommendations?

Do not use one matrix for an unclear scope.

### Step 2 — Lock Query/Data/Service Contracts

Product + engineering + SRE + security confirm the query inventory, data distribution, SLOs, and invariants.

### Step 3 — Build the Shortlist

Include keeping the current system alongside alternatives. Each architecture has a concrete data model.

### Step 4 — Hard Gate Review

Start with security, correctness, durability, recoverability, and operational feasibility. Any Fail or critical Unknown must generate an action item.

### Step 5 — High-Risk-First PoCs

Run:
- Key/index query correctness.
- Concurrency/idempotency.
- Hot tenant benchmark.
- CDC/backfill.
- Lost ACK/leader failure.
- Restore drill.

### Step 6 — Score from Evidence

Apply the pre-locked rubric, recording run IDs/confidence. Do not score based on product names.

### Step 7 — TCO/Sensitivity

Test growth, traffic skew, region loss, tightened freshness/retention, and team capacity.

### Step 8 — ADR and Migration Plan

Selection, consequences, rollback/failback, and review triggers.

## 39. Common Misconceptions

1. **"NoSQL is always better than SQL for big data."** Depends on workload and scaling strategy.
2. **"If a database has indexes, every query is efficient."** Selectivity and access path matter.
3. **"A point GET benchmark is enough to pick booking storage."** Does not test write invariants.
4. **"Record count represents data distribution."** Skew, size, and cardinality differ.
5. **"Average latency matters more than p99."** The tail can break SLOs.
6. **"p99 of successes alone reflects all user traffic."** Hides timeouts.
7. **"Closed-loop benchmarks prove fixed offered RPS."** Suffers from coordinated omission.
8. **"All tenants are evenly distributed."** A hot tenant can dominate.
9. **"Adding nodes solves every hot key."** Not guaranteed.
10. **"Hash partitioning is best for every range query."** Causes fan-out.
11. **"Range keys are best for every write workload."** Causes hotspots.
12. **"One database must serve every use case."** Polyglot is an option.
13. **"Adding more NoSQL stores is always better."** Increases CDC/operations.
14. **"Just give Redis a 5 because it's super fast."** Must fit the query/role.
15. **"Graph is always better than JOINs."** Only when traversal fits.
16. **"Wide-column has high throughput so multi-filter queries are easy."** Access patterns are constrained.
17. **"Embedding lots of data eliminates all JOINs."** Unbounded documents/fan-out.
18. **"Denormalization is free."** Write amplification/lag.
19. **"Having transactions means all business workflows are atomic."** Must examine scope.
20. **"Having replicas means RPO=0."** Not by default.
21. **"Backup job succeeded means RTO is met."** Requires a restore drill.
22. **"A timed-out write definitely rolled back."** Can have an UNKNOWN outcome.
23. **"Driver retries guarantee idempotent payments."** No.
24. **"GSI/search indexes always reflect writes immediately."** There is eventual lag.
25. **"Freshness is latency."** Two distinct metrics.
26. **"A fast HTTP 200 means correct."** Could be wrong tenant/version.
27. **"p99 SLOs don't need error accounting."** Biased sample.
28. **"A hard gate fail can be offset by cost score."** No.
29. **"Unmeasured criteria get a score of 3."** Fabricates fake evidence.
30. **"N/A and UNKNOWN are the same."** Different.
31. **"Same weights for source and cache."** Wrong scope.
32. **"Total score is probability of success."** No.
33. **"A 1–2 point difference is decisive."** Needs sensitivity analysis.
34. **"Cost equals instance pricing."** Misses many components.
35. **"Managed DBs need no operations."** Applications still do.
36. **"Knowing the driver means ready for on-call."** Needs drills.
37. **"Handle data residency later."** Can be a blocker.
38. **"Backup data needs no security."** May contain PII.
39. **"Projections don't need erasure tests."** Risk of resurrection.
40. **"A fast projection with slow rebuild is fine."** DR may fail.
41. **"Benchmark only current scale."** Leaves no future headroom.
42. **"Uniform load adequately tests tenant skew."** No.
43. **"One proxy fault proves the entire cluster is fault-tolerant."** No.
44. **"Read and write cutovers have identical rollbacks."** Different.
45. **"SQL fallback is always fresh."** Becomes stale after source switch.
46. **"Weights can be adjusted after seeing the winner."** Selection bias.
47. **"Feature docs count as a PoC."** Workload unmeasured.
48. **"A decision needs no ADR/evidence."** Hard to maintain.
49. **"A green scorecard finishes data QA."** Needs verification.
50. **"A decision stays right forever."** Revisit when assumptions change.

## 40. Comprehensive Exercise

A Booking API system has 30M bookings, 10,000 tenants, top tenant at 35% traffic, projected 300M bookings in three years. Java 21 services currently write to SQL; many Q1/Q2 requests read bookings. Search may be stale by 5 seconds; inventory/payment must be exact, target RPO is 5 minutes and RTO is 60 minutes.

### A. Query Catalog

Design at least 8 entries for:
- Booking by ID.
- Customer timeline.
- Property calendar.
- Property text search.
- Recommendation.
- Create booking.
- Confirm/cancel.
- Payment callback.

State keys, filters, sorts, pagination, RPS, p99, consistency, and owner for each entry.

### B. Data Profile

Create a table covering:
- Customer/property/tenant cardinality.
- Booking size p50/p99/max.
- Tenant skew.
- Bounded/unbounded booking items.
- Retention and deletes.
- Schema versions.
- Query selectivity.

Explain why a total of 30M records is not enough to choose a partition key.

### C. Hard Gates

Design at least eight gates with expected tests:
- Tenant isolation.
- Inventory uniqueness.
- Payment idempotency.
- Pagination correctness.
- Search freshness.
- Durability.
- RPO/RTO.
- Privacy erasure.

Which gates belong to the source, the projection, and the overall architecture?

### D. Shortlist

Compare SQL indexed, SQL+KV cache, SQL+document summary, SQL+wide-column timeline, SQL+search, and SQL+graph. Do not require every component to handle payment transactions on its own.

### E. Weights and Rubric

Design weights summing to 100 for the read timeline. Distinguish:
- Hard gates.
- Scored preferences.
- Unknown assumptions.
- N/A.

Score one candidate using hypothetical evidence, explicitly marking untested statuses.

### F. PoC Q2

Set the workload:
- 600 requests/s.
- Page size 30.
- Top tenant 35%.
- Sort createdAt DESC, bookingId ASC.
- 100M bookings dataset.

Specify tests for exact ordered IDs, p99/timeouts, per-partition load, and cost.

### G. Fault Test

When a booking commits but the ACK is lost:
1. What is the client outcome?
2. How does retrying with the same operationId behave?
3. How are duplicates detected?
4. How does this affect source selection scoring?
5. When must a candidate be rejected for a gate FAIL?

### H. TCO

Build a three-year cost formula covering compute, storage/index, network, CDC, replicas, backups, monitoring, staff, migration, and rebuilds.

### I. Sensitivity

Change top tenant share to 70%, data grows 10×, RTO drops to 10 minutes, and search freshness drops to 1 second. Which candidates face new risks and which PoCs need to be re-run?

### J. ADR

Write an ADR covering:
- Context.
- Scope.
- Hard gates.
- Candidates.
- Evidence.
- Scores/confidence.
- Choice.
- Consequences.
- Migration.
- Rollback/failback.
- Revisit triggers.

### K. Critique

A colleague says:

> "Redis scored 96 because GET is fast at 1 ms, while SQL only scored 78 because JOINs are slow at 20 ms. Move both booking and payment to Redis. Give every criterion equal weight to be objective. No need to test network partitions; having replicas means RPO=0. If anything breaks, just flip the feature flag back to SQL."

Critique this regarding **scope, hard gates, consistency/durability, idempotency, replicas vs backups, write-authority cutover, and evidence-based scoring**.

### Solution Approach

A sound solution:
1. Assigns the **right role** to each database.
2. Derives criteria from queries/data/SLOs.
3. Writes hard gates for correctness/security/recovery.
4. Designs access paths/keys/indexes/partitions for each candidate.
5. Runs PoCs with data skew/peak load/faults.
6. Records p99, errors, accuracy, retries, cost, and recovery evidence.
7. Only scores candidates passing gates; Unknowns require further experiments.
8. Tests growth scenarios and SLO changes.
9. Documents the ADR and migration/canary/rollback with clear ownership.

## 41. Decision Checklist

1. **Is the scope clearly defined as source, projection, cache, search, or graph?**
2. **Does the query catalog include keys/filters/sorts/pagination/owners?**
3. **Are write commands and invariants listed?**
4. **Do RPS/peak/latency/error rates have measured sources?**
5. **Are data sizes p50/p99/max known?**
6. **Has tenant/key skew been measured?**
7. **Are relationship lifecycles/denormalization clear?**
8. **Are retention/TTL/delete/privacy requirements captured?**
9. **Are schema version/codec constraints documented?**
10. **Is the p99 SLO defined end-to-end including timeouts?**
11. **Is the freshness SLO separate for projections?**
12. **Is availability defined by correct results?**
13. **Is the durability/ACK contract explicit?**
14. **Are RPO/RTO approved by the business owner?**
15. **Are hard gates documented with tests?**
16. **Are tenant isolation/field auth hard gates?**
17. **Are inventory/payment idempotency hard gates?**
18. **Does every query have a physical access path?**
19. **Have index/partition keys been designed?**
20. **Have hot partitions/fan-out been measured?**
21. **Does the shortlist include keeping SQL where appropriate?**
22. **Do candidates represent full architectures?**
23. **Does the PoC use synthetic/skewed/scaled data?**
24. **Does the benchmark measure offered/sent/completed?**
25. **Is p99 accompanied by errors/timeouts?**
26. **Are there fault/retry/UNKNOWN commit tests?**
27. **Are there CDC/tombstone/backfill tests for projections?**
28. **Did a backup/restore drill measure actual RPO/RTO?**
29. **Have security/regional/tier limitations been verified?**
30. **Does TCO include data movement, ops, and migration?**
31. **Were weights locked before knowing scores?**
32. **Does the rubric have anchors?**
33. **Are Unknowns prevented from becoming scores?**
34. **Are evidence IDs and confidence recorded?**
35. **Is a hard gate FAIL never offset by scores?**
36. **Was sensitivity run for skew/growth/failover?**
37. **Are migration/canary/rollback/failback designed?**
38. **Does the ADR record reasons for both chosen and rejected options?**
39. **Are post-rollout monitoring/revisit triggers in place?**
40. **Can the decision be re-verified from artifacts?**

**Conclusion:** A solid NoSQL evaluation matrix does not start from product names or advertised features. It starts from the **query catalog, data profile, and target service levels**, then turns those requirements into **mandatory invariants, designable access paths, and explicit measurements**. First eliminate options that cannot protect correctness, tenant isolation, durability, or RPO/RTO; next compare performance, scalability, flexibility, cost, and operations using **evidence-backed weights**. Evaluations must use workloads with representative skew/growth, include fault/restore tests, and never hide timeouts or unknowns. The outcome may be keeping SQL, choosing a NoSQL store for a specific role, or combining multiple stores with CDC/reconciliation and proper rollback. A trustworthy decision is one that is **explainable, re-measurable, operable, and has revisit conditions when assumptions change**.
