# Choosing Multiple Systems When Benefits Exceed Coordination Costs

## 1. The Problem: No Single System Excels at Everything, Yet Adding Systems Is Not Free

An e-commerce platform initially stores all of its data in MongoDB. The Java application supports:

- Writing and updating orders conditionally based on status and version.
- Reading orders by customer, date, and status.
- Searching products by keywords, suggestions, and relevance ranking.
- Serving a high-traffic product catalog.
- Generating multi-year aggregated reports.
- Recording events to synchronize other services.

At small scale, one database serves all of these reasonably well. As data grows, the engineering team proposes:

~~~text
MongoDB       : authoritative orders
Redis         : catalog cache and temporary access rate controls
Elasticsearch : product search
Kafka         : change data distribution
Analytics DB  : report aggregations
~~~

Per-function, dividing responsibilities like this looks clean. Yet the new architecture raises hard questions:

- If a price update succeeds in MongoDB before Elasticsearch updates, which price does the user see?
- When Redis returns a deleted record or revoked permission, which layer prevents data leakage?
- If a Kafka consumer receives the same event three times, does it issue three invoices?
- If MongoDB must be restored to yesterday's snapshot, how must Kafka offsets and search indexes be reconciled?
- If one feature requires three systems up simultaneously, is effective availability lower than before?
- Does the team have enough people to operate, monitor, upgrade, back up, manage schemas, and investigate failures across five systems?
- Do gains in latency, query cost, and business capability actually **exceed** the added coordination costs?

This is the core **polyglot persistence** trade-off: combining multiple storage technologies for distinct access patterns, only when the delivered value exceeds the new operational complexity.

This lesson—**"Choosing Multiple Systems When Benefits Exceed Coordination Costs"**—belongs to the **"Evaluation and Selection"** chapter of the **Database No SQL** module. Its focus is not ranking which product is "best," but building an **evidence-based, testable, and reversible decision methodology**.

### Learning Objectives

After this lesson, you will be able to:

1. Identify genuine needs for multiple storage systems rather than adding databases out of trend-chasing.
2. Distinguish an **authoritative system of record** from caches, search indexes, materialized views, and analytical stores.
3. Map workloads, invariants, consistency, security, retention, and SLOs to evaluate architectures.
4. Compare a general-purpose engine, built-in features, supplementary read models, and multiple specialized databases.
5. Quantify business value, latency, throughput, infrastructure cost, and engineering time.
6. Account for **coordination tax**: CDC, event schemas, replay, idempotency, reconciliation, operations, recovery, and testing.
7. Design safe read/write flows that avoid non-atomic dual writes.
8. Define semantics for freshness, event ordering, partial failures, and degraded modes.
9. Structure Java architectures with clean domain boundaries, adapters, and outboxes.
10. Set acceptance gates to decide when to pilot, expand, or retire an added system.
11. Avoid anti-patterns like synchronous "distributed joins" on the hot path or caches accidentally turning into sources of truth.
12. Write decision records, evidence matrices, test plans, and migration/rollback roadmaps.

---

## 2. What is polyglot persistence?

**Polyglot persistence** means combining multiple data storage/retrieval engines with differing strengths to satisfy distinct business needs.

Example:

~~~mermaid
flowchart LR
    APP["Java application"] --> O["Orders authority: MongoDB"]
    APP --> C["Catalog cache: Redis"]
    APP --> S["Product search: Elasticsearch"]
    O --> E["Transactional outbox / CDC"]
    E --> B["Event stream"]
    B --> S
    B --> A["Analytics read model"]
~~~

Here multiple representations of data exist, yet **there should never be uncoordinated duplicate sources of truth for the same business fact**.

### 2.1. Not synonymous with microservices

A monolith can still pair PostgreSQL, Redis, and Elasticsearch. Conversely, ten microservices might all share one database engine separated logically by domain.

### 2.2. Not "more databases is always better"

Every added engine introduces failure modes, network hops, credentials, backups, upgrade paths, and synchronization obligations.

### 2.3. Not every copy of data is authoritative

Having product data inside a search index does not give that index authority to determine the final checkout price.

### 2.4. Specialized stores pay off only on matching workloads

A graph database is not automatically faster than a document store on every relational query; a time-series store cannot replace transactional inventory; a search engine should never serve as a payment ledger merely because it accepts JSON.

---

## 3. Default rule: prefer fewer systems until evidence justifies otherwise

**A sound starting default is one primary data engine with proper modeling, indexes, and queries, adding another engine only when a measurable gap emerges.**

Before adding a second system, try:

- Tuning the data model and query shapes.
- Adding targeted single or compound indexes.
- Adding read replicas or tuning read concerns intentionally.
- Using engine-supported materialized views or aggregations.
- Application-level caching where staleness risk is acceptable.
- Partitioning, sharding, or archiving old data.
- Async/batch queries for reports that do not require real-time execution.
- Built-in search, vector, or time-series features inside the current database if they satisfy contracts.
- Separating hot and cold data inside the same engine.
- Refining API contracts to cut fan-out and payload size.

### 3.1. When optimizing one system is enough

If p99 latency and throughput meet targets with healthy headroom, access patterns stay stable, consistency is easy to enforce, and ops burden is low, adding more systems often delivers negative net value.

### 3.2. When another system warrants evaluation

When a critical workload still violates SLOs or costs far too much after reasonable tuning, **and** another engine demonstrates a clear advantage verified through prototypes, benchmarks, or capabilities the current engine cannot meet cleanly.

### 3.3. "Start simple" does not mean "one database forever"

Preferring simplicity is a reversible starting point, not an ideological ban on multi-store architectures.

---

## 4. Distinguish data needs by access pattern

A single `Product` entity can be accessed in drastically different ways:

| Task | Data Needed | Key Characteristics |
|---|---|---|
| Authoritative price update | Product ID, version, price | Conditional update, auditing |
| View product page | Product ID, display fields | Fast reads, cacheable |
| Keyword search | Text, filters, ranking | Full-text, analyzers, relevance |
| Similar-product recommendations | Features/vectors | Approximate similarity and reranking |
| Revenue reporting | Multi-year order facts | Wide scans, aggregations, columnar |
| Inventory accounting | Stock/reservations | Atomicity, concurrency safety |
| Supplier network analysis | Node–edge relationships | Multi-hop graph traversal |

### 4.1. One engine can satisfy multiple rows

Do not map "one table row = one specialized product" mechanically. An existing engine may already provide adequate full-text indexes, secondary analytics engines, or materialized views.

### 4.2. The biggest divergence usually sits in access paths

An OLTP source tuned for point reads/writes behaves fundamentally differently from an engine aggregating billions of records. That divergence can yield enough benefit to offset added complexity.

### 4.3. Start from requirements, not product names

Specify the workload first:

~~~text
Query: SearchProduct(keyword, filters)
Peak QPS: 3,000
p99 objective: 250 ms
Corpus: 80 million records
Freshness tolerance: 10 seconds
Ordering: relevance + explicit tie-breaker
Tenant isolation: mandatory
~~~

Only then test technologies and synchronization mechanisms.

---

## 5. Classify components: authority, projection, cache, log

| Role | Examples | Permitted to Decide Business State? |
|---|---|---|
| **System of record** | Orders database, inventory ledger | Yes, within its defined boundary |
| **Derived read model** | `orders_by_customer`, search index | No, when another authority owns the fact |
| **Cache** | Redis product detail | Only within freshness and authorization policies |
| **Event/change log** | Outbox, CDC stream, Kafka | Can be authoritative only in true event sourcing |
| **Analytical store** | OLAP/reporting DB | Typically analytical, not transaction-gating |
| **Archive/backup** | Object-storage snapshots | Recovery source per recovery contracts |
| **External authority** | Payment provider | Yes for charge outcomes per integration contract |

### 5.1. Assign authority per fact

A system may treat Orders as authoritative for `order.status`, the Payment Provider as authoritative for `capture result`, and Inventory as authoritative for `available units`.

### 5.2. Avoid accidental split authorities

If the application writes prices to MongoDB while back-office staff edit Elasticsearch directly without conflict resolution, the system has two uncoordinated writers.

### 5.3. Source of truth is an operational commitment

Document who can write, which operations are permitted, which version wins, how projections rebuild, and how divergence is resolved.

---

## 6. What does an architecture look like when one database suffices?

~~~mermaid
flowchart TD
    API["Java API"] --> DB["Primary NoSQL engine"]
    DB --> ID["Indexes / internal projections"]
    DB --> BK["Native backup / PITR"]
    API --> REP["Async report jobs"]
    REP --> DB
~~~

Strengths:

- Smaller operational surface.
- Fewer cross-system consistency bugs.
- Unified backup/restore and primary IAM/RBAC model.
- Easier root-cause isolation.
- Simpler for small teams.
- Easier engine-native transactional changes.

Limitations:

- Heavy query shapes can contend with others.
- Heavy analytics can steal CPU/I/O from critical writes.
- Deep search/vector/graph traversal workloads may fit poorly.
- Indexes and duplication inside one engine still carry write/storage overhead.
- Narrower failure isolation unless partitioned architecturally.

### 6.1. Isolating workloads within the same product

Read replicas, dedicated analytics nodes, online archiving, or built-in search services offer a middle ground between "one shared cluster" and "five separate technologies."

### 6.2. When workload weight stays modest

If nightly reporting runs for 20 minutes without impacting live transactions, standing up a 24/7 OLAP stack rarely pays off.

---

## 7. When does a specialized system create real differentiation?

Common indicators:

1. A core feature demands capabilities the current engine lacks or handles inefficiently.
2. Read and write traffic shapes conflict, saturating shared resources.
3. Indexes needed for one query inflict excessive write amplification or storage cost.
4. The workload is genuinely specialized: relevance search, multi-hop graphs, massive analytics, time-series ingestion, or ultra-low-latency key/value access.
5. Derived read models can cleanly decouple from the write path under an acceptable eventual consistency contract.
6. The team can operate, test, and recover the added technology.
7. Clear post-adoption value metrics and a rollback path exist.

### 7.1. Ignore marketing benchmarks

1 million ops/s on an unrelated synthetic workload proves nothing about your queries and user traffic.

### 7.2. Avoid hype-driven selection

Popularity helps with hiring and docs, yet cannot substitute for requirements alignment or representative benchmarks.

### 7.3. Measure beyond average latency

Peak p95/p99, error rates, resource saturation, hot partitions, consistency, and operational stability determine real user experience.

---

## 8. Common NoSQL roles in polyglot architectures

| System / Category | Typical Strengths Evaluated | What Not to Assume Automatically |
|---|---|---|
| **MongoDB / document** | Document model, rich queries, indexes, transactions per topology | Cross-system atomicity |
| **DynamoDB / key-value / document** | Managed key access, conditional writes, predictable lookups | Strong GSI reads or cheap arbitrary scans |
| **Cassandra / Scylla-like wide-column** | High-scale writes, partition distribution, multi-DC design | General-purpose SQL joins or transactions |
| **Redis** | Low-latency key-value, caches, counters/data structures | Every ACK survives async failover durably |
| **Elasticsearch / OpenSearch** | Full-text, analyzers, relevance, search aggregations | Linearizable transactional ledger guarantees |
| **Graph DB** | Traversals, multi-hop relationship queries | Always beats other models regardless of graph size |
| **Time-series DB** | High ingest, compression, time-window queries | Arbitrary financial uniqueness guarantees |
| **OLAP / columnar** | Huge scans/aggregations, columnar compression | Replacing OLTP order authority |
| **Object storage / data lake** | Low-cost bulk storage, immutable artifacts, batch | Native low-latency transactional lookups |
| **Event broker / log** | Fan-out, buffering, bounded-retention replay | Complete database backup substitute |

Actual capabilities depend heavily on version, configuration, data model, and managed deployment details. Tables never replace PoCs.

---

## 9. Decision model: net benefit must be positive

To evaluate adding system \(H\), start with a rough net-value framing:

\[
V_{\mathrm{net}}(H)
=
V_{\mathrm{business}}
+S_{\mathrm{resource}}
+V_{\mathrm{riskReduced}}
-C_{\mathrm{coordination}}
-C_{\mathrm{operations}}
-C_{\mathrm{migration}}
-C_{\mathrm{residualRisk}}.
\]

Where:

- \(V_{\mathrm{business}}\): added revenue, faster processing, improved UX, faster feature delivery.
- \(S_{\mathrm{resource}}\): CPU/IOPS/storage/compute saved by offloading work from the source.
- \(V_{\mathrm{riskReduced}}\): fewer incidents from workload isolation or stronger resilience.
- \(C_{\mathrm{coordination}}\): CDC, schemas, sync, reconciliation, duplicates, cross-store failure handling.
- \(C_{\mathrm{operations}}\): on-call, security, backups, upgrades, monitoring, training.
- \(C_{\mathrm{migration}}\): backfill, dual running, cutover, and rollback.
- \(C_{\mathrm{residualRisk}}\): stale data, contract breaches, or repair work.

### 9.1. A thinking framework, not an accounting standard

Hard-to-monetize security or privacy requirements must be enforced via **hard gates** first, before weighing dollars.

### 9.2. Compare against a properly tuned single system

Comparing an untuned single database against a heavily tuned multi-store setup biases the answer. Baseline after reasonable tuning first.

### 9.3. Verify benefits after launch

Assign every target a metric owner, horizon, and review date. If realized net value misses targets, keep a path open to simplify back down.

---

## 10. Example quantifying benefits vs. coordination tax

A company forecasts Year 1 impact of adding a dedicated search engine:

| Item | Illustrative Amount |
|---|---:|
| Reduced compute/I/O cost on source | +360 million VND |
| Uplift from search conversion | +1,200 million VND |
| Saved search-feature dev time | +240 million VND |
| Search engine infrastructure | -300 million VND |
| CDC/broker/network/storage | -180 million VND |
| Operations/on-call engineering | -480 million VND |
| Migration/backfill/QA | -420 million VND |
| Risk/reconciliation budget | -180 million VND |

Illustrative total benefit = **1,800 million VND**. Illustrative total cost = **1,560 million VND**. Estimated Year 1 net value = **+240 million VND**.

### 10.1. Still insufficient on its own

If business rules demand 100% accurate prices at checkout while the search index is eventually consistent, architecture must separate **search display prices** from **authoritative checkout prices**. A critical correctness failure cannot simply be "budgeted" away.

### 10.2. Sensitivity to assumptions

If conversion uplift achieves only 50% of forecast (-600 million VND), net value flips to **-360 million VND**.

### 10.3. Never treat illustrative estimates as proof

Numbers above only illustrate analytical structure. Real decisions demand real cloud bills, load tests, engineering hour estimates, backlogs, and business metrics.

### 10.4. Year 2 economics look different

One-time migration spending drops, yet 24/7 operations, version upgrades, security patching, and storage growth continue.

---

## 11. Model full TCO, not just database instance bills

A holistic TCO breakdown:

\[
TCO =
C_{\mathrm{infra}}
+C_{\mathrm{network}}
+C_{\mathrm{storage}}
+C_{\mathrm{personnel}}
+C_{\mathrm{tooling}}
+C_{\mathrm{backupDR}}
+C_{\mathrm{security}}
+C_{\mathrm{migration}}
+C_{\mathrm{incident}}.
\]

### 11.1. Infrastructure

Compute, memory, provisioned/on-demand capacity, disk throughput, backups, replication, shard overhead.

### 11.2. Network

Cross-AZ/cross-region transfers, CDC streams, analytics extracts, client connections, egress.

### 11.3. Storage duplication

One 2-KiB document may live simultaneously in the authoritative store, cache, search index, CDC log, and data lake. Total bytes and cost multiply accordingly.

### 11.4. Operations

More systems mean more runbooks and on-call surface: scaling, dashboards, alert tuning, credentials, patching, incident triage, schema upgrades.

### 11.5. Security/compliance

Tenant isolation across every read path, KMS/IAM, auditing, privacy deletes, retention, legal holds, incident forensics.

### 11.6. DR

Restoring one fast database means little if five systems lack aligned checkpoints, stretching service RTO. Test end-to-end DR rather than isolated backups.

### 11.7. Opportunity cost

Platform engineers spending sprints nursing Kafka connectors, index mappings, and sync bugs cannot build revenue-generating product features.

---

## 12. Weighted evaluation matrix example

Scoring scale 1 (poor) to 5 (excellent):

| Criterion | Weight | Tuned Single Engine | Adding Dedicated Search |
|---|---:|---:|---:|
| Search queries meet SLO | 25% | 3 | 5 |
| Ease of preserving business invariants | 20% | 5 | 4 |
| Low operational cost | 15% | 5 | 2 |
| Workload scalability | 15% | 3 | 5 |
| Availability / degraded modes | 10% | 4 | 4 |
| Restore / migration simplicity | 10% | 5 | 2 |
| Team skill fit | 5% | 5 | 3 |

Illustrative totals:

- Single engine: \(3(0.25)+5(0.20)+5(0.15)+3(0.15)+4(0.10)+5(0.10)+5(0.05)=4.10/5\).
- Adding search: \(5(0.25)+4(0.20)+2(0.15)+5(0.15)+4(0.10)+2(0.10)+3(0.05)=3.85/5\).

Even though multi-store scores higher on search SLOs, weights favoring simplicity and correctness keep the single engine ahead here.

### 12.1. Weighted totals never override hard constraints

If a tuned single engine cannot meet a mandatory search SLO, its high simplicity score does not make it viable. Apply hard gates ahead of weighted scores.

### 12.2. Stakeholders own the weights

Product, SRE, data, security, and finance weigh risks differently. Record owners and justification for every weight.

### 12.3. Scoring guides discussion, not "objective truth"

Attach evidence and confidence per row: benchmark run, observed bill, prototype, or untested assumption.

---

## 13. Test the single system properly before adding another

Establish a clear baseline:

~~~yaml
baseline:
  workload: product-search
  corpusRecords: 80000000
  peakQps: 3000
  resultP99Bytes: 18000
  latencyP99TargetMillis: 250
  freshnessTargetSeconds: 10
  sourceCpuHeadroomPercent: 15
  queries:
    - keyword-ranking
    - filtered-facets
    - prefix-suggest
  evidence:
    - production-query-fingerprints
    - representative-load-test
~~~

### 13.1. Run fair comparisons

Match query semantics, data distribution, load, consistency/freshness, and response payloads. Never compare a source full scan against a tuned search index and credit everything to engine architecture.

### 13.2. Include sync and reindexing in benchmarks

Measure not only query latency on pre-built indexes, but also source-write-to-search-visibility lag and index build/update overhead.

### 13.3. Test cold and warm paths

Warm caches mask bottlenecks. Immediately after a search cluster restart, p99 and throughput can drop dramatically.

### 13.4. Test peaks and skew

Include hot tenants/merchants, popular keywords, oversized documents, and traffic bursts in the test workload.

---

## 14. Design a data and ownership map

Every entity/fact needs an explicit owner and contract:

| Fact | Authority | Copies | Change Rules |
|---|---|---|---|
| Final order price | Pricing/Orders authority | Search/cached catalog | Re-verified at checkout from authority |
| Payment status | Provider + payment ledger | Orders summary | Reconciled against provider receipts |
| Available stock | Inventory authority | Catalog display cache | Reserved via CAS at authority |
| Product description | Catalog authority | Search index, CDN cache | Event-driven updates |
| Session | Session authority per policy | Edge cache | Explicit expiry/revocation rules |
| Search relevance score | Search model | API response | Never becomes authoritative price |
| Event delivery state | Broker/consumer checkpoints | Monitoring projections | Replay/idempotency rules |

### 14.1. Readers must not arbitrarily write back

The search service should not mutate the catalog source directly. Back-office edits go through the catalog command API rather than patching the search index.

### 14.2. Versions and timelines

Copies should carry `sourceVersion`/`updatedAt`, event IDs, or watermarks sufficient to detect staleness and guide replay.

### 14.3. Ownership is both social and technical

Who fixes mapper bugs? Who triggers index rebuilds? Who resolves conflicting records? Who approves breaking schema changes? Without clear owners, coordination cost skyrockets.

---

## 15. An acceptable multi-store architecture

~~~mermaid
flowchart TD
    CLIENT["Client"] --> API["Java Order API"]
    API --> WRITE["Order command service"]
    WRITE --> DB["Authoritative Orders DB"]
    DB --> OUT["Transactional outbox"]
    OUT --> CDC["Outbox relay / CDC"]
    CDC --> BUS["Event broker"]
    BUS --> SEARCH["Search projector"]
    BUS --> ANALYTICS["Analytics projector"]
    SEARCH --> ES["Search index"]
    ANALYTICS --> WH["Analytical store"]
    API --> CACHE["Redis cache-aside"]
    API --> ES
    API --> DB
    API --> PAY["Payment provider"]
~~~

### 15.1. Write through one authority

For any given business fact, route commands exclusively to its owning service/authority. Never let multiple stores accept independent mutations for the same fact.

### 15.2. Copies are strictly projections

Search indexes, analytics warehouses, and caches serve queries under stated freshness contracts; when the source changes, projections catch up or rebuild.

### 15.3. Enforce business invariants at the right store

Never rely on an eventually consistent search index to confirm ticket availability. Reserve directly against the inventory authority.

### 15.4. Event brokers distribute events—they are not cross-DB transactions

Issuing a DB write and a broker publish as two uncoordinated calls invites one succeeding while the other fails.

---

## 16. Anti-pattern: synchronous dual writes without a shared transaction

A service executes:

~~~java
ordersDb.save(order);
searchClient.index(order);
return SUCCESS;
~~~

Failure modes:

| Step 1 — DB | Step 2 — Search | Consequence |
|---|---|---|
| Success | Success | Appears healthy |
| Success | Timeout | Source and search may diverge |
| Success | Definite failure | Search misses the record |
| Timeout yet committed | Success | Client sees an error while both mutated |
| Failure | Not run | No new state |
| Success | Success then client timeout | Retries may duplicate side effects |

### 16.1. `try`/`catch` does not create atomicity

Wrapping `db.save` and `search.save` in `try/catch` rollback logic fails reliably across timeouts and partial failures.

### 16.2. Distributed transactions are not a free default

Many engines and managed services do not share a two-phase commit coordinator; even when supported, lock contention, latency, and coordinator failure modes carry heavy cost.

### 16.3. Decouple search from the commit path unless truly mandatory

An order write should not fail just because search is temporarily down, provided the contract allows asynchronous indexing with durable event delivery.

---

## 17. Outbox: persisting event intent with the business commit

A transactional outbox is a common pattern to prevent lost events after a business write commits.

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Authoritative DB
    participant REL as Outbox relay
    participant BUS as Broker
    participant IDX as Search projector
    API->>DB: Begin supported transaction
    API->>DB: Update order + append outbox intent
    DB-->>API: Commit / authoritative receipt
    REL->>DB: Read pending outbox
    REL->>BUS: Publish event (may retry)
    BUS->>IDX: Deliver (possibly duplicate)
    IDX->>IDX: Idempotent/versioned upsert
~~~

### 17.1. Core prerequisite

Business writes and outbox records must commit atomically **within a transaction boundary genuinely supported by the engine** (or an equivalent single-item atomic model/protocol).

### 17.2. At-least-once delivery

Relays can publish an event and crash before marking it sent, causing duplicate publishes upon restart. Consumers must be idempotent.

### 17.3. No automatic global ordering

Event ordering typically holds per partition or entity key; distinct orders across separate partitions do not guarantee global total order.

### 17.4. Outboxes do not replace reconciliation

If event history breaks, mappers have bugs, or downstream consumers lose checkpoints, detection plus re-snapshot/replay is still mandatory.

---

## 18. Source CDC: convenient yet not free

Change Data Capture streams source mutations without requiring application APIs to write multiple stores.

### 18.1. Strengths

- Decouples producers from downstream consumers.
- Easy to attach new projections later.
- Captures updates and deletes systematically.
- Supports auditing and freshness metrics via source log positions.

### 18.2. Limitations

- Bounded log retention windows.
- Connectors can stall or crash.
- Raw DB updates do not always carry rich business event semantics.
- Snapshot + tail handoff demands aligned watermarks/checkpoints.
- Schema evolution and delete events need explicit mapping.
- Per-partition ordering, duplicates, and re-subscription edge cases.
- Backpressure when slow targets lag.

### 18.3. CDC is not a backup

If the source corrupts or drops records and log retention is short, CDC streams cannot rebuild the entire source. Keep dedicated backup/PITR plans.

### 18.4. Operational overhead

Connector upgrades, least-privilege IAM scopes, consumer backlogs, dead-letter queues, rebalances, and lag alerts all need owners.

---

## 19. Replicating data introduces consistency costs

Suppose a product price updates on the source at 10:00:00:

~~~text
10:00:00 Source commit version 8
10:00:00.1 CDC captures update
10:00:01 Broker delivers
10:00:02 Search index receives
10:00:03 Search refresh exposes version 8
10:00:05 Redis cache entry expires
~~~

A user searching at 10:00:02 sees version 7. Cached pages may show the stale price until 10:00:05.

### 19.1. Separate consistency tiers by use case

- Strong/current authoritative reads for transactional decisions.
- Session read-your-writes where required.
- Bounded staleness for search and catalog browsing.
- Eventual convergence for analytics.
- Fail-closed checks for security revocations rather than trusting stale caches.

### 19.2. Set an explicit freshness budget

For example, search `99.9% updates visible within 10s` under defined load. Treat this as a service target to measure, not an automatic guarantee from Elasticsearch or Kafka.

### 19.3. Eventual consistency is not automatically a bug

If a product contract accepts 5-second lag, reading an older value inside that window is valid. If checkout prices must match the instant of commit, confirm against the authority.

---

## 20. Backpressure and slow consumers falling behind

Suppose the source emits \(\lambda=20{,}000\) events/s while the search projector processes \(\mu=18{,}000\) events/s.

Backlog grows roughly as:

\[
\Delta Q\approx(\lambda-\mu)t.
\]

After 1 hour, ideal backlog grows by:

\[
(20,000-18,000)\times3600=7{,}200{,}000\text{ events}.
\]

### 20.1. A permanently growing backlog is not "eventually synced"

Increase consumer capacity, cut event volume, batch/coalesce updates sensibly, or explicitly relax business freshness targets.

### 20.2. Catch-up capacity

Given backlog \(Q\) and \(\mu>\lambda\):

\[
T_{\text{catchup}}\approx\frac{Q}{\mu-\lambda}.
\]

This is a simplified model; key skew, broker quotas, retries, index refreshes, and hot partitions alter real recovery times.

### 20.3. Use bounded queues

Unbounded queues risk OOM crashes or expired retention. Enforce bounded in-flight counts, batching, retry budgets, and dead-letter policies.

### 20.4. Never let a search outage take down payments

If search is a derived projection, applications need clean degraded modes rather than synchronous retry storms that overwhelm the transactional source.

---

## 21. Duplicate delivery, reordering, and version guards

A consumer might observe:

~~~text
OrderUpdated(id=7, version=12)
OrderUpdated(id=7, version=12)   duplicate
OrderUpdated(id=7, version=11)   late event
OrderDeleted(id=7, version=13)
OrderCreated(id=7, version=10)   old backfill
~~~

Unconditional upserts allow late v11 or old backfill v10 to overwrite v12 or resurrect a deleted order.

### 21.1. Minimum rule

Store `sourceVersion`/epoch and apply incoming events only when strictly newer than current target state, backed by a clear per-entity ordering contract.

### 21.2. Duplicates must be idempotent

Multiple deliveries carrying identical event ID/version must never multiply external side effects.

### 21.3. Tombstones and delete markers

After applying delete v13, late v10 inserts must never revive the record. Retain tombstones/version guards longer than the maximum replay horizon.

### 21.4. Versions are not always plain incrementing integers

If entities can be recreated, schemas reset, multi-region writes branch, or sources lack monotonic versions, include epoch/causal metadata or an explicit ordering protocol. Never rely blindly on wall-clock timestamps.

---

## 22. Privacy and tenant isolation across multiple stores

Copying data into Redis, search indexes, brokers, and analytical warehouses **expands your sensitive-data attack surface**.

### 22.1. Enforce tenant filters on every read path

A search query forgetting `tenantId` leaks Tenant B's records even if the Orders API enforces tenant checks strictly.

### 22.2. Guard Redis keys against collisions

A key `order:123` fails if order IDs are only unique per tenant. Namespace keys by tenant per policy and ensure auth context reaches cache access paths.

### 22.3. Propagate deletions completely

Deleting a user from the source does not automatically scrub caches, search indexes, or warehouses; wire delete events, reconciliation, TTL/retention policies, and audits.

### 22.4. Keys and data residency

Cross-region replication or analytics extracts can violate residency laws. Enforce encryption, KMS/IAM boundaries, RBAC, retention, and backup scopes on every store.

### 22.5. Authorization caching cannot rely solely on TTL

If a permission is revoked right now, a cache entry still sitting around for 10 minutes violates fail-closed security contracts. Use versioned auth tokens, central verification, or fail-closed invalidation.

---

## 23. Availability: synchronous dependencies multiply failure exposure

Suppose one request **must synchronously succeed** across three dependencies, each 99.9% available under an overly simplified independence assumption.

Combined request availability approximates:

\[
0.999^3\approx 0.997003,
\]

or roughly **99.7003%**, lower than each individual component's 99.9%.

### 23.1. Illustrative abstraction only

Correlated failures, retries, circuit breakers, and caches alter real math; never use this simple product as an exact SLA guarantee.

### 23.2. Minimize synchronous hot-path dependencies

If checkout only needs the Inventory authority and Payment provider, search downtime should never break checkout.

### 23.3. Design explicit degraded modes

| Unavailable Dependency | Valid Response | What Must Be Avoided |
|---|---|---|
| Redis derived cache | Fall back to source with rate limits | Cache stampede crushing source |
| Search | Degrade search UI while keeping GET by ID | Letting stale search dictate price/authz |
| Analytics | Delay reporting | Blocking live checkout |
| Broker | Durable outbox buffers for replay | Dropping outbound event intents |
| Inventory authority | Reject reservations safely | Selling based on stale caches |
| Payment provider | Enter pending/unknown outcome flow | Retrying charges endlessly with new IDs |

### 23.4. Never assume fallbacks are automatically safe

Falling back to the source when cache fails can melt down the primary DB; falling back from strong reads to stale replicas can break invariants. Load-test every fallback against clear contracts.

---

## 24. Separate hot transaction, derived read, and analytics paths

~~~text
HOT TRANSACTION:
  API -> Authoritative DB -> durable result

DERIVED READ:
  API -> Search/Cache
            ^ asynchronous events from authority

ANALYTICS:
  Data pipeline -> Analytical store -> Reports
~~~

### 24.1. Hot path

Minimize synchronous dependencies; keep only those strictly required for business correctness.

### 24.2. Derived read path

Accept bounded staleness, maintain version/watermarks, and ensure clean rebuildability.

### 24.3. Analytics path

Run batch or streaming pipelines isolated from write-heavy primaries, under separate SLAs.

### 24.4. Operational transactional reporting vs. offline analytics

A report triggering immediate payouts may demand far tighter consistency than an executive trend dashboard.

---

## 25. When does adding Redis pay off?

Strong candidate traits:

- Hot key/value reads dominate load.
- Data is largely derived with another system acting as authority.
- Hit rate is high enough to justify extra network hops and infrastructure cost.
- Clear TTL/invalidation and stampede protections exist.
- Cache bugs cannot break core invariants.
- Source load under complete cache loss has been tested.

### 25.1. Cache-aside

~~~text
GET product:
  Redis hit -> return if freshness/security valid
  Redis miss -> authoritative DB
               -> put into Redis with TTL
               -> return
~~~

### 25.2. Common pitfall

A price or permission changes while stale cache entries remain live. Define update/invalidation rules, versioning, and authoritative re-validation for financially or security-critical steps.

### 25.3. Redis stops being "just a cache" easily

If Redis stores queues, sessions, counters, or idempotency ledgers as the sole copy, your architecture now holds **authoritative state** there—demanding durability, backups, and failover planning.

### 25.4. Measure real net benefit

Track p99, hit rates, cache memory footprint, invalidation lag, Redis spend, source read reduction, and source peak load during cache outages.

---

## 26. When does adding Elasticsearch/OpenSearch make sense?

Consider adding a dedicated search engine when:

- Full-text relevance, analyzers, synonyms, complex filtering, facets, highlighting, or vector retrieval outstrip your current engine.
- Indexing lag fits an explicit business freshness budget.
- Search queries otherwise degrade transactional OLTP performance.
- You can rebuild indexes reliably from the authority.
- Search failures have defined degraded UX modes.
- The team accepts running clusters, mappings, aliases, refreshes, and backups.

### 26.1. Never price checkouts from search

Search renders browsing results; checkout validates and locks final prices against Pricing/Orders authorities.

### 26.2. Respect ordering and pagination differences

Relevance scores, analyzers, and `search_after`/PIT behavior differ from transactional DB sorts. Verify logical results via contract tests, not just document counts.

### 26.3. Versioned indexes and alias cutovers

Build new indexes offline, replay CDC from a checkpoint, run shadow query comparisons, and flip aliases atomically.

### 26.4. Cost includes write/indexing overhead

New indexes consume shards, storage, and CPU for ingest, refreshes, and reindexing—not just read queries.

---

## 27. When is a graph database warranted?

Patterns such as:

~~~text
Customer -> Account -> Device -> IP -> Merchant -> FraudRing
~~~

often rely on multi-hop traversals, path discovery, or structural pattern matching.

### 27.1. Strong signals

- Multi-hop traversal sits at the core of product behavior.
- Relationship topology changes frequently.
- Queries explore complex paths and neighborhoods.
- Maintaining denormalized multi-hop views in your current DB grows prohibitive.

### 27.2. Do not add a graph DB merely because foreign keys exist

Standard one-to-many joins work efficiently with embedded documents, references, materialized views, or relational tables.

### 27.3. Graph projections rarely serve as payment authorities

Use graphs for fraud scoring or risk detection while isolating strong transactional state in dedicated authorities.

### 27.4. Node–edge synchronization

If a source entity is deleted while graph edges linger without tombstones, traversals expose erased subjects. Maintain lineage, versioning, cleanup, and privacy policies.

---

## 28. When to add a time-series or analytical store?

### 28.1. Time-series

Metrics, telemetry, IoT streams, and rolling time-window aggregations benefit from high-ingest engines with retention partitioning, downsampling, and time-series compression.

### 28.2. Analytical store

Multi-year scans across billions of events with wide group-bys and joins gain substantially from columnar/OLAP storage.

### 28.3. Separate raw authoritative facts from rollups

A revenue dashboard refreshing every 15 minutes differs completely from a financial settlement ledger. Never move operational authority into OLAP just to speed up reporting.

### 28.4. Retention and late-arriving data

Account for late events, corrections, and deletions: append-only analytics pipelines may require retractions, upserts, backfills, and partition rebuilds.

### 28.5. Choose batch over streaming when requirements permit

If analysts only read daily summaries, a scheduled batch export beats operating a continuous streaming pipeline.

---

## 29. When are multiple NoSQL authorities the right design?

Distinct business domains often map naturally to distinct stores:

~~~text
Identity service -> Identity database
Order service    -> Orders database
Inventory        -> Inventory ledger
Search service   -> Search projection
~~~

This works cleanly because each service owns **disjoint business facts**.

### 29.1. Domain ownership

One team owns the schema and command API for its dataset. Consumers call APIs or subscribe to events—never mutate another team's tables directly.

### 29.2. Cross-domain consistency

Orders and Inventory may sit outside a single ACID transaction, requiring reservation protocols, sagas/compensation, and strict idempotency.

### 29.3. When to consolidate instead

If two services constantly require tightly coupled cross-store invariants, splitting them creates excessive workflow complexity. Consider merging the invariant under one authority or redrawing boundaries.

### 29.4. Never split purely along technical read/write lines without clear ownership

Creating one DB for "reads" and another for "writes" where both claim authority over the same fact invites split ownership. CQRS projections must clearly declare their upstream authority.

---

## 30. Distributed transactions, sagas, and compensation

Across Order, Inventory, and Payment domains:

~~~mermaid
flowchart TD
    START["PlaceOrder"] --> RES["Reserve inventory"]
    RES --> PAY["Capture payment"]
    PAY --> CONF["Confirm order"]
    RES -->|Rejected| REJ["Reject order"]
    PAY -->|Failed definite| RELEASE["Release reservation"]
    PAY -->|Unknown| RECON["Check provider receipt / reconcile"]
    CONF --> DONE["Fulfilled state"]
~~~

### 30.1. There is no magic automatic global transaction

A MongoDB transaction does not span a third-party payment gateway and a Redis cache. Cross-service atomicity must be engineered explicitly.

### 30.2. Sagas model stateful business workflows

Each step pairs idempotent commands with state tracking, retries, timeouts, compensations, and exception handlers.

### 30.3. Compensation is not physical rollback

You cannot unsend an email; captured payments require explicit refunds rather than database rollbacks.

### 30.4. Handle unknown outcomes carefully

When a payment gateway times out, never immediately retry with a fresh operation ID. Query provider status or reconciliation ledgers by the original request ID first.

### 30.5. Count coordination costs

Workflow state stores, reconciliation jobs, dead-letter handling, observability, runbooks, and chaos testing all add engineering and operational cost.

---

## 31. Java: separating command authority from read projections

Java 17 interface boundaries:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;

public interface OrderCommandPort {

    // Writes authoritative order + durable outbox intent
    // inside a single adapter-guaranteed atomic boundary.
    WriteReceipt commitOrder(
        String tenantId,
        String requestId,
        BigDecimal total,
        String currency
    );

    record WriteReceipt(
        String orderId,
        long sourceVersion,
        String requestId
    ) {}
}

public interface OrderQueryPort {
    Optional<OrderView> getOrder(
        String tenantId, String orderId
    );

    record OrderView(
        String orderId,
        String status,
        BigDecimal total,
        String currency,
        Instant updatedAt,
        long sourceVersion
    ) {}
}

public interface ProductSearchPort {
    SearchPage search(
        String tenantId,
        String query,
        String continuationToken
    );

    record SearchHit(
        String productId,
        String title,
        long sourceVersion
    ) {}

    record SearchPage(
        java.util.List<SearchHit> hits,
        String nextToken
    ) {}
}
~~~

### 31.1. Purpose of separation

- `OrderCommandPort`: sole gatekeeper modifying authoritative state.
- `OrderQueryPort`: reads orders honoring explicit consistency contracts.
- `ProductSearchPort`: specialized read model carrying its own freshness budget.

### 31.2. Interfaces do not conjure atomicity

The `commitOrder` adapter must enforce real engine guarantees (e.g. MongoDB multi-document transaction for order + outbox, or DynamoDB transaction within item limits). Method signatures alone guarantee nothing.

### 31.3. Keep driver exceptions out of domain code

Translate `ConditionalCheckFailed`, duplicate-key errors, and timeouts/unknown outcomes into explicit domain results instead of string-matching exception messages in business logic.

---

## 32. Java: keeping search off the transaction path

Service example:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public final class PlaceOrderService {

    private final OrderCommandPort commands;

    public PlaceOrderService(OrderCommandPort commands) {
        this.commands = Objects.requireNonNull(commands);
    }

    public OrderCommandPort.WriteReceipt place(
            String tenantId,
            String requestId,
            BigDecimal total,
            String currency) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid tenant");
        }
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        if (total == null || total.signum() < 0) {
            throw new IllegalArgumentException("Invalid total");
        }

        return commands.commitOrder(
            tenantId, requestId, total, currency
        );
    }
}
~~~

Key design choice: this method **never calls Elasticsearch**. Authoritative state plus durable outbox intent commit inside the adapter; search projections update asynchronously downstream.

### 32.1. Enforce idempotency inside the authority

Passing `requestId` is not enough; the adapter/ledger must reject duplicates or return prior receipts per contract.

### 32.2. Never publish events via fire-and-forget API threads

Process crashes drop in-memory events silently. Durable outboxes or event sourcing guarantee recovery while still requiring duplicate-safe consumers.

### 32.3. Keep genuinely mandatory synchronous steps synchronous

If payment authorization is a strict precondition for order acceptance, model that explicitly—not everything can be asynchronous; identify synchronous invariants clearly.

---

## 33. Java: version-guarded event projection consumers

Flow:

~~~text
Broker receives OrderChanged(id=o-7, version=12)
  -> Projector
  -> Target conditional upsert if sourceVersion < 12
  -> ACK/checkpoint after durable target result
~~~

Java contract:

~~~java
import java.util.Objects;

public record OrderChanged(
    String eventId,
    String tenantId,
    String orderId,
    long sourceVersion,
    String status,
    long amountMinor,
    boolean deleted
) {
    public OrderChanged {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(status);
    }
}

public interface VersionedOrderProjection {
    enum ApplyResult {
        APPLIED,
        DUPLICATE_OR_OLD,
        RETRYABLE_FAILURE
    }

    // Adapter must compare versions and update atomically
    // using the chosen target engine's semantics.
    ApplyResult applyIfNewer(OrderChanged event);
}
~~~

### 33.1. Never check version with non-atomic GET then PUT

Two concurrent projector instances can race and corrupt state. Use engine-appropriate conditional writes, CAS, atomic scripts, or versioned updates.

### 33.2. `deleted=true` requires tombstones/retention

Once delete v13 lands, a delayed create v10 must never revive the record. Keep version guards even when records are hidden from normal queries.

### 33.3. Checkpoint only after durable commit

Checkpointing the broker before target write completion loses events on crash; checkpointing afterward can redeliver events, making idempotency essential.

### 33.4. Ensure source versions carry strong semantics

If sources allow branching writes or version resets upon entity recreation, include epochs or stream positions rather than assuming a globally monotonic `long` everywhere.

---

## 34. Java JUnit 5: testing consumers under redelivery and reordering

Contract test targeting a real projection adapter:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public abstract class ProjectionContractTest {

    protected abstract VersionedOrderProjection projection();

    protected abstract long currentVersion(
        String tenantId, String orderId);

    protected abstract boolean isVisible(
        String tenantId, String orderId);

    @Test
    void oldEventCannotOverwriteNewerVersion() {
        String tenant = "test-t";
        String order = "o-7";

        OrderChanged v12 = new OrderChanged(
            "e12", tenant, order, 12,
            "PAID", 10020, false);

        OrderChanged v11 = new OrderChanged(
            "e11", tenant, order, 11,
            "PENDING", 10020, false);

        projection().applyIfNewer(v12);
        projection().applyIfNewer(v11);
        projection().applyIfNewer(v12); // duplicate

        assertEquals(12, currentVersion(tenant, order));
    }

    @Test
    void oldInsertCannotResurrectDelete() {
        String tenant = "test-t";
        String order = "o-8";

        projection().applyIfNewer(new OrderChanged(
            "e13", tenant, order, 13,
            "DELETED", 0, true));

        projection().applyIfNewer(new OrderChanged(
            "e10", tenant, order, 10,
            "CREATED", 10020, false));

        assertFalse(isVisible(tenant, order));
        assertEquals(13, currentVersion(tenant, order));
    }
}
~~~

### 34.1. Run against real adapters

Execute this identical suite against MongoDB read models, DynamoDB GSI models, or Elasticsearch projectors, backed by an independent `currentVersion` oracle and matching consistency.

### 34.2. This does not verify broker delivery guarantees

It verifies ordering/idempotency logic inside the projection adapter. Pair it with broker/CDC integration tests covering retention, checkpoints, and restarts.

### 34.3. Isolate test namespaces

Give concurrent runs distinct tenants/collections so parallel tests never collide.

---

## 35. Java: cache-aside without letting cache become authority

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public final class ProductReader {

    public interface ProductStore {
        Optional<Product> findByTenantAndId(
            String tenantId, String productId);
    }

    public interface ProductCache {
        Optional<Product> get(
            String tenantId, String productId);

        void put(
            String tenantId,
            Product product,
            Duration ttl);
    }

    public record Product(
        String id,
        String title,
        long priceMinor,
        long version
    ) {}

    private final ProductStore authority;
    private final ProductCache cache;

    public ProductReader(
            ProductStore authority,
            ProductCache cache) {
        this.authority = Objects.requireNonNull(authority);
        this.cache = Objects.requireNonNull(cache);
    }

    public Optional<Product> find(
            String tenantId, String productId) {

        Optional<Product> cached =
            cache.get(tenantId, productId);

        if (cached.isPresent()) {
            return cached;
        }

        Optional<Product> source =
            authority.findByTenantAndId(
                tenantId, productId);

        source.ifPresent(product ->
            cache.put(
                tenantId,
                product,
                Duration.ofSeconds(30)));

        return source;
    }
}
~~~

### 35.1. Illustrative display lookup, never checkout price confirmation

Cached prices can lag behind edits. Checkout must confirm current price/version with the authority per contract.

### 35.2. Handle cache failures explicitly

In production, catch specific cache exceptions and fall back under **rate limits and circuit breakers**. Never catch broad exceptions and silently skip authorization.

### 35.3. Stampede protection

Simultaneous misses on a hot key can swamp the source. Use single-flight coalescing or bounded locks—short TTLs alone do not protect against stampedes.

### 35.4. Tenant authorization

Partition cache keys cleanly by tenant and enforce read authorization on `ProductStore` and APIs alike; a cache hit never replaces authorization checks.

---

## 36. MongoDB + Redis + Elasticsearch: realistic evaluation example

### 36.1. Starting state

MongoDB holds both catalog and orders. Basic text queries work, yet advanced search lags and heavy catalog reads burden the primary.

### 36.2. Proposed architecture

- MongoDB as authority for product prices, status, and order state.
- Redis cache-aside for product display.
- Elasticsearch for keyword search, ranking, and facets.
- Outbox/CDC keeping projections synchronized.

### 36.3. Acceptance contracts

- Checkout reads and locks prices and stock strictly from authorities.
- Search freshness stays within a measurable lag budget.
- Deleted/hidden products are suppressed promptly per policy.
- Total Redis loss does not trigger a source stampede.
- Elasticsearch loss leaves `GET product by ID` operational.
- If CDC lag exceeds broker retention, automated re-snapshot/rebuild recovers cleanly.

### 36.4. When NOT to deploy this

If MongoDB's built-in search already meets p99, relevance quality, and TCO; if the team lacks on-call/restore readiness; or if duplication cost outweighs expected gains.

### 36.5. Pilot rollout

Target a controlled slice of products/tenants, comparing shadow queries, conversion, and lag per experiment policy—never letting the pilot search index set live checkout prices.

---

## 37. DynamoDB + OpenSearch + S3: coordinated managed services

An application combines:

~~~text
DynamoDB: authoritative catalog records
Streams / outbox: change delivery
OpenSearch: text search
S3/object storage: media, exports, backups
~~~

### 37.1. Delivered value

Predictable key/query access lands on DynamoDB; flexible text search runs on OpenSearch; bulky blobs/exports live cheaply on S3.

### 37.2. Coordination cost

DynamoDB Streams impose distinct retention, shard-ordering, and record-format rules. GSIs and OpenSearch lag behind base tables, demanding replay, re-snapshotting, and reconciliation.

### 37.3. IAM and service quotas

Managed stacks still demand tight IAM policies, KMS encryption, VPC networking, cost quotas, throttle handling, PITR backups, hot-key analysis, and DR testing.

### 37.4. Do not turn OpenSearch into an "unlimited GSI"

Search indexes carry independent mappings, analyzers, sharding, reindexing, and availability contracts. Every source schema change impacts projectors and index templates.

### 37.5. Validate on real AWS services when needed

DynamoDB Local and LocalStack help verify basic SDK calls, yet cannot replicate managed IAM, throttling, or multi-AZ dynamics—document test limitations clearly.

---

## 38. Cassandra + analytics: isolating opposing workloads

A telemetry platform ingests hundreds of thousands of events/s into Cassandra or a similar wide-column engine.

### 38.1. Workload split

- High-speed ingestion keyed by device partition keys and TTL retention.
- Online lookups by device + recent time window.
- Nationwide 90-day multi-dimensional analytics.

### 38.2. Do not turn OLTP partitions into arbitrary full-cluster analytics scans

Cross-partition ad-hoc scans trigger massive fan-out and I/O spikes. Offloading them to an analytical store/data lake isolates production latency.

### 38.3. Late-arriving data

Event timestamps differ from ingest timestamps. Analytics pipelines need deduplication, watermarks, and late-arrival policies.

### 38.4. Backfill costs

Rebuilding a lost data lake from the OLTP source only works if source retention still holds that data and read capacity survives backfill. Once OLTP TTL drops old events, the data lake becomes an **archive authority** needing its own backup and RPO targets.

### 38.5. Choose batch when cadence allows

If reports run daily and tolerate overnight latency, scheduled exports beat operating continuous streaming OLAP clusters.

---

## 39. Redis and primary relational/NoSQL stores: when caches silently turn authoritative

Redis starts out storing only:

~~~text
product-cache:{tenant}:{sku}
~~~

Two years later, it holds:

~~~text
idempotency:{paymentRequest}
queue:{fulfillment}
lease:{warehouseJob}
session:{user}
ratelimit:{tenant}
~~~

### 39.1. Its architectural role changed

Redis is no longer disposable cache. Several key namespaces now guard side effects, authorization, and distributed job ownership.

### 39.2. Inventory every namespace

| Namespace | Authority? | Rebuildable? | Loss Impact |
|---|---|---|---|
| `product-cache` | No | Yes, from catalog | Higher backend load |
| `session` | Per contract | May force re-login | UX / security impact |
| `idempotency` | Possibly yes | Only if source ledger exists | Risk of double charges |
| `queue` | Possibly yes | Only if outbox/source holds jobs | Lost work |
| `lease` | Coordination state | Needs fencing protocols | Duplicate workers |
| `ratelimit` | Security-sensitive | Needs safe fallbacks | Abuse-control gap |

### 39.3. Watch out for creeping persistence

Every "just add one more key" decision can quietly promote a cache into a critical database without matching backups, DR drills, or clear owners.

---

## 40. Multi-store designs must not break transaction invariants

Suppose 1,000 tickets are on sale. Inventory invariants require:

\[
available + held + sold = capacity
\]

and:

\[
available\ge0.
\]

Storing `available` in Redis and reservations in MongoDB means two separate mutations provide no shared ACID transaction.

### 40.1. Keep invariant state inside one authority

Store enough state in MongoDB/DynamoDB/a single partition owner to reserve atomically, leaving Redis strictly as a cached read hint.

### 40.2. Or build an explicit reservation protocol

Use a durable ledger, unique tokens, leases/expiries, idempotency, and reconciliation—never fire two uncoordinated `save` calls and hope both succeed.

### 40.3. Never check stock availability via search indexes

Eventually consistent projections serve stale counts. Always confirm against the inventory authority at reservation time.

### 40.4. Test concurrency explicitly

Race two buyers for the final unit, inject failover right after commit before ACK, retry duplicate request IDs, race cancel vs. confirm, test lease expiration, and verify post-restore state.

---

## 41. Two meanings of "data sync" to distinguish

### 41.1. Intra-database replication

Cluster replicas mirror identical logical datasets via engine protocols for HA and read scaling under a unified consistency contract.

### 41.2. Cross-system synchronization

MongoDB → Elasticsearch is not database replication preserving transactions, schemas, or query semantics—it is a **transformation pipeline**:

~~~text
source version -> event serialization -> broker
-> mapper -> target index -> search visibility
~~~

### 41.3. Target schema mismatches

A `Decimal128` may become integer minor units or strings; nested documents flatten into searchable fields. Maintain explicit mapping contracts, not raw CDC byte dumps.

### 41.4. Conditional rebuildability

Rebuilding a lost target requires the source, intact event/log history, versioned mappers, and enough target ingestion headroom to finish within RTO.

---

## 42. How multi-store complicates backup and restore

An outage hits at 10:00:

~~~text
Orders DB snapshot:       09:55
Kafka processed offset:   through 09:59
Search index snapshot:    09:58
Redis keys:               current at 10:00
Payment provider:         transactions through 10:00
~~~

Restoring Orders to 09:55 while keeping Kafka consumer offsets at 09:59 causes consumers to skip events tied to rolled-back orders.

### 42.1. Anchor recovery on the authority first

Identify the authoritative recovery point, quantifiable data-loss window, and external receipts requiring reconciliation.

### 42.2. Rebuild derived projections

Search, caches, and analytics rebuild from authoritative snapshots plus aligned CDC once consistency cuts match.

### 42.3. Protect deletions and revocations

Restoring stale backups can resurrect deleted PII or revoked permissions. Apply deletion ledgers and verification gates before opening live traffic.

### 42.4. Measure total service RTO

RTO spans DB restore, backlog replay, reindexing, cache warm-up, permissions setup, driver cutover, and SLO stabilization—not just copying one snapshot file.

### 42.5. Rehearse end-to-end drills

Test more than individual store backups. Rehearse full workflow recovery linking orders, payments, inventory, and search.

---

## 43. Security coordination tax and expanded attack surface

Every added system demands:

- Network segments/VPC endpoints.
- Service identities, credentials, or IAM roles.
- Encryption and KMS key lifecycles.
- RBAC/ACL and tenant isolation rules.
- Audit logging.
- Vulnerability patching cadence.
- Credential rotation.
- Backup access controls.
- Data residency enforcement.
- Privacy deletion and retention automation.
- Incident response and emergency credential revocation.

### 43.1. Least privilege for projectors

A search projector only needs to read events and write allowed indexes—never admin rights to delete the authoritative Orders DB.

### 43.2. Never sync PII indiscriminately "just in case"

Keep search indexes limited to searchable fields; mask or aggregate sensitive fields before writing to analytics.

### 43.3. Keep tenant boundaries inside cache keys

`productId=123` can collide across tenants; namespace keys strictly by tenant and validate API authorization even on cache hits.

### 43.4. Cascading deletes are not a global ACID transaction

Delete events can lag, fail, or drop. For strict privacy compliance, add read-time suppression guards alongside periodic reconciliation.

---

## 44. Observability: tracing one request across multiple systems

When a customer reports "wrong price displayed," trace every hop:

~~~text
Request trace
  -> Cache hit: product version 7
  -> Source authority: product version 8
  -> CDC captured: version 8
  -> Broker publish: event E8
  -> Search projector: processing version 8
  -> Search index visible: version 7
~~~

### 44.1. Correlation identifiers

Propagate `traceId`/`operationId` across services, outboxes, brokers, projectors, and index metadata in compliance with privacy policies.

### 44.2. Essential metrics

- Source commit rate.
- CDC capture lag.
- Broker consumer lag/backlog.
- Consumer attempts, retries, and dead letters.
- Projection freshness watermark.
- Search visibility lag.
- Cache hit/miss and invalidation delay.
- Reconciliation mismatch counts.
- Cross-tenant or authorization violations.
- End-to-end p99 per operation.
- Recovery point freshness and last restore drill age.

### 44.3. Keep user IDs out of high-cardinality metric labels

Use bounded labels (service, operation, environment, status); store PII-scoped troubleshooting traces strictly inside protected trace/audit systems per retention policy.

### 44.4. "Zero errors" can mean broken monitoring

Monitor reconciliation job heartbeats, checker coverage, and silent missed-event symptoms too.

---

## 45. A measurable projection contract

~~~yaml
projection: product-search-v2
owner: search-platform
sourceAuthority: catalog-db
input:
  channel: catalog-events
  key: product-id
  schemaVersion: 3
target:
  engine: Elasticsearch
  indexAlias: products-current
semantics:
  ordering: per-product-version
  dedup: event-id-and-source-version
  deletes: tombstone-and-remove-visible-record
  rebuild: snapshot-plus-tail-events
  sourceOfTruthForPrice: false
freshness:
  targetP99Seconds: 10
  maxAcceptedLagSeconds: 60
security:
  tenantFilterRequired: true
  piiFieldsAllowed: []
validation:
  - shadow-search-compare
  - cross-tenant-negative-test
  - out-of-order-delete-test
  - full-index-rebuild-drill
rollback:
  - route-search-to-old-alias
  - disable-projector-writes-after-approval
~~~

### 45.1. YAML alone enforces nothing

Backed code, automated contract tests, live metrics, and runbooks make the contract real.

### 45.2. Match freshness budgets to data sensitivity

Display prices and promotions tolerate different lag than permission revocations or payment confirmations.

### 45.3. Rollback plans must track data authority

Switching a search alias back is far simpler than rolling back authoritative writes. Never assume one global rollback button covers every tier.

---

## 46. Low-risk pilot progression

Suggested path:

~~~mermaid
flowchart TD
    BASE["Baseline one-store metrics"] --> POC["Isolated proof-of-concept"]
    POC --> SHADOW["Shadow writes / reads"]
    SHADOW --> COMPARE["Correctness + latency + cost comparison"]
    COMPARE --> GATE{"Benefits exceed coordination cost?"}
    GATE -->|No| STOP["Keep one-store / simplify"]
    GATE -->|Yes| CANARY["Small tenant/cohort canary"]
    CANARY --> EXPAND["Gradual rollout"]
    EXPAND --> OPERATE["Operate + audit realized value"]
~~~

### 46.1. PoC

Validate critical domain queries and sync semantics—not just a hello-world connection test.

### 46.2. Shadow mode

Query source and target in parallel to audit diffs **without** trusting unverified targets on critical transactions.

### 46.3. Be cautious with dual writes

If using dual writes temporarily, engineer partial-failure and reverse-sync handling. For derived read models, authoritative writes + outbox/CDC usually minimize risk.

### 46.4. Cohort canary

Enable for an isolated subset of tenants, products, or regions while tracking lag, mismatches, p99, and actual cost.

### 46.5. Gradual expansion

Ramp traffic step-by-step with clean rollback routes and observation windows—never tear down the old path or index right at switch time.

### 46.6. Realized-value audit

After 30/90 days (illustrative checkpoints), verify real TCO and business gains against projections; simplify back down if net value fails expectations.

---

## 47. What must a PoC verify before justifying another store?

A strong PoC tests:

1. Query correctness on representative data distributions.
2. Normal and peak p95/p99 latencies.
3. Throughput and compute/storage cost.
4. Index/update/write amplification.
5. Source-to-target freshness under real write rates.
6. Backlog drain recovery after consumer downtime.
7. Duplicate and out-of-order CDC handling.
8. Security and cross-tenant isolation.
9. Deletes/TTL and schema evolution.
10. Failure and degraded UX modes.
11. Full restore and index-rebuild durations.
12. Operational labor and on-call overhead.
13. Java driver/SDK compatibility.
14. Ease of migration and rollback.
15. Team training and hiring impact.

### 47.1. Small datasets lie

20 ms over 10,000 rows does not prove 250 ms p99 over 80 million rows.

### 47.2. Test failures safely

Use isolated staging clusters and authorized synthetic load; avoid unapproved destructive chaos experiments in live production.

---

## 48. Decision gates: when to approve adding a system

Enforce **hard gates**:

| Gate | Example Requirement |
|---|---|
| Correctness | Zero inventory/payment/tenant invariant violations |
| Authority | Clear owner/source of truth per business fact |
| Query | Target serves required access patterns |
| Freshness | Lag stays inside feature budget |
| Reliability | Verified degraded modes and bounded retries |
| Recoverability | Rebuilds and restores fit inside RTO |
| Security | IAM/TLS/PII/deletion compliance verified |
| Operability | Assigned owners, runbooks, alerts, and SLOs |
| Cost | Year 1–3 TCO fits approved budget |
| Reversibility | Clear canary/rollback paths and point-of-no-return tracking |

Only evaluate weighted value scores once all hard gates pass.

### 48.1. Missing evidence equals `UNKNOWN`

Never award a courtesy `PASS` due to schedule pressure or unrepresentative local emulators.

### 48.2. Scope every `PASS`

"Search freshness p99 < 10 s across 5M records in one region without failover" is a valid scoped pass—it says nothing about 100M records or regional outages.

---

## 49. Anti-pattern: synchronous multi-store fan-out on the hot path

Endpoint pattern:

~~~text
GET /order-page
  -> Orders DB
  -> Payment DB
  -> Inventory DB
  -> Search service
  -> Recommendations
  -> merge response
~~~

### 49.1. Fan-out hurts tail latency and reliability

Response p99 tracks the slowest downstream call; retries and cancellations amplify load during partial brownouts.

### 49.2. Consider a dedicated read model

If one screen frequently aggregates cross-domain views, build a versioned projection under an explicit freshness contract while validating critical state against authorities during mutations.

### 49.3. Separate display from transactional validation

Dashboards tolerate minor lag; stock reservations demand authoritative checks. Keep `GET` views separate from `POST` commit verification.

### 49.4. Circuit breakers and partial degradation

Return an order page without recommendations if the recommender is down rather than throwing 500—yet never disguise an `UNKNOWN` payment state as `PAID`.

---

## 50. Anti-pattern: assuming event-driven eliminates consistency issues

Events decouple synchronous calls while introducing **temporal coupling**:

- Producer schema changes.
- Consumer lag.
- Out-of-order events.
- Dead-letter accumulation.
- Backfill vs. CDC races.
- Duplicate side effects.
- Replays after DB restores.
- Misconfigured log retention.
- Broken checkpoints/watermarks.
- Delayed permission and deletion propagation.

### 50.1. Enforce schema contracts

Use Avro/Protobuf/JSON Schema registries with explicit compatibility checks; never rename fields and silently break downstream read models.

### 50.2. Build deduplication and ordering guards everywhere

At-least-once delivery is standard; every consumer must handle duplicates and stale versions cleanly.

### 50.3. Reconciliation is your safety net

Periodic reconciliation comparing authorities against targets by shard/tenant/time/version catches silent drift that simple health checks (`consumer_connected=1`) miss.

---

## 51. Anti-pattern: copying every field to every store

Mirroring full user profiles, payment details, tokens, and audit records into caches, search, and analytics "for convenience":

- Multiplies network transfer and storage bills.
- Expands PII blast radius.
- Complicates legal/privacy erasure.
- Spreads schema-evolution churn.
- Weakens fine-grained access control.
- Inflates encryption and backup costs.
- Magnifies stale-authorization incidents.

### 51.1. Project strictly what each store needs

Index only searchable/displayable fields; anonymize or aggregate analytics rows; keep Redis cache payloads minimal.

### 51.2. Track data lineage

To update or erase a source record reliably, document every downstream store holding copies and how deletes propagate.

### 51.3. Align retention across copies

Never set a 90-day cache TTL on data the authoritative store erases after 7 days by policy.

---

## 52. Anti-pattern: adding systems with no exit ramp

Costs spike or expected gains fall short six months later—yet every service embeds vendor-specific query DSLs directly with no adapter boundary or owner. Removing the system becomes a rewrite.

### 52.1. Adapter boundaries

Keep engine-specific queries inside repository/port implementations rather than scattering raw SDK calls across business logic.

### 52.2. Versioned data contracts

Version event schemas and transformation mappings so consumers never parse ad-hoc payloads blindly.

### 52.3. Verified rebuild paths

Maintain tested scripts/runbooks to regenerate projections from authorities with measured rebuild times and costs.

### 52.4. Feature flags and canaries

Enable gradual traffic dialing back to safe fallback read paths where SLOs allow.

### 52.5. Track the point of no return

Once a new system becomes the sole source of truth for live writes, rollback complexity jumps. Record exact cutover dates and executive approvals upfront.

---

## 53. Choosing coordination patterns: sync, event, or batch?

| Coordination Mode | Fits When | Trade-Offs |
|---|---|---|
| Synchronous API call | Immediate business invariant required | Latency and availability coupling |
| Async event/outbox | Updating read models, downstream side effects | Lag, duplicates, ordering, replay |
| CDC | Mirroring source changes into projections | Changelog retention and semantics |
| Scheduled batch export | Periodic reports tolerating lag | Batch staleness, rebuild windows |
| Cache-aside | Repetitive reads with clear authority | Invalidation, staleness, stampedes |
| Dual write | Controlled transition windows | Partial failure, reconciliation |
| Global transaction | Multi-record invariant within supported boundary | Cost, scale limits, lock coordination |
| Saga | Long cross-service business flows | Compensation, idempotency, `UNKNOWN` states |
| Query federation | Low-volume ad-hoc BI/reporting | Network fan-out and unpredictable cost |

### 53.1. Pick the weakest coordination that satisfies requirements

If analytics tolerates 1-hour lag, scheduled batch beats operating 24/7 low-latency streaming pipelines.

### 53.2. Near-real-time is never free

Near-zero freshness often demands tighter coordination, higher sync guarantees, and stricter failure recovery—raising both cost and failure coupling.

---

## 54. Polyglot persistence risk register

| Risk | Warning Signal | Mitigation |
|---|---|---|
| Split authority for one fact | Source and search both accept edits | Clear domain ownership, single write path |
| Lost event on dual-write | DB commits yet broker publish fails | Transactional outbox |
| Duplicate consumer effect | Redelivered events trigger twice | Idempotent inbox/receipts |
| Out-of-order overwrite | v7 arrives after v8 | Atomic version guards |
| Tombstone loss | Old backfill v6 revives deleted v9 | Versioned tombstones beyond replay horizon |
| CDC gap | Consumer downtime outlasts log retention | Re-snapshot and reconcile |
| Stale checkout price from search | Checkout skips authority validation | Re-verify price at authority |
| Cache stampede | Redis drop spikes primary QPS | Rate-limited fallback and single-flight |
| Coupled availability drop | Hot path requires 5 sync dependencies | Degraded modes and async boundaries |
| Broken global uniqueness | Independent multi-region accepts | Clear ownership or consensus coordination |
| Cross-tenant leak | Search/cache forgets tenant scope | Negative tenant-isolation tests |
| Privacy erasure gap | Caches/analytics retain deleted PII | Propagated deletes, TTLs, audits |
| Unaligned DR restore | DB rewinds while Kafka offsets stay ahead | Coordinated cross-store recovery runbooks |
| Schema drift | Producer changes event format unannounced | Schema registries and contract tests |
| Runaway cost | Egress, indexing, and ops bills surge | Ongoing TCO tracking and budgets |
| Vendor lock-in | Raw provider SDKs leaked everywhere | Domain ports/adapters and exit drills |
| On-call burnout | No specialized ops owners | Training, runbooks, managed services |
| Overengineered analytics | Live streaming built for daily reports | Simpler batch pipelines |
| Ambiguous unknown outcomes | Payment timeouts blindly retried | Request ledgers and reconciliation |
| Zero catch-up headroom | Consumer throughput stays below ingress | Capacity sizing and load testing |

Mark any unmitigated critical risk without an owner or test as a **blocker** inside the ADR.

---

## 55. Matrix of 36 pre-rollout verification tests

| ID | Scenario | What Must Be Proven |
|---|---|---|
| P01 | Single-engine tuned baseline | Objective baseline before adding complexity |
| P02 | Search PoC on representative corpus | p99, relevance quality, and cost pass |
| P03 | Cache hits at peak load | Measurable source QPS reduction |
| P04 | Total cache outage | Zero destructive stampede on source |
| P05 | Search outage | Checkout and GET by ID stay up in degraded mode |
| P06 | Broker outage | Outbox preserves intents; source writes stay healthy |
| P07 | Relay crash post-publish | Redelivery produces zero duplicate effects |
| P08 | Duplicate CDC delivery | Target remains idempotent |
| P09 | Stale CDC version | Version guard prevents regression |
| P10 | Delete v9 followed by v6 backfill | Record stays deleted |
| P11 | Consumer offline past retention | Re-bootstraps cleanly instead of skipping silently |
| P12 | Target throttling | Queues and backoff remain bounded |
| P13 | Lag breaches freshness SLO | Alerts fire and degraded rules engage |
| P14 | Hot tenant skew | Capacity headroom and tenant isolation hold |
| P15 | Transactional order + outbox | Zero committed orders missing outbox intents |
| P16 | Timeout after source commit | Request ID lookup and reconciliation succeed |
| P17 | Concurrent stock reservation | Zero oversell |
| P18 | Payment gateway retries | Zero double charges |
| P19 | Cross-domain saga failure | Compensation executes cleanly |
| P20 | Search returns stale price | Checkout locks authoritative price |
| P21 | Tenant A searches Tenant B records | Denied with zero leakage |
| P22 | Cross-tenant ID collision in cache | Namespace prevents leakage |
| P23 | Revoked permission + cached token | Fails closed per security policy |
| P24 | PII deletion on source | Propagates cleanly across all projections |
| P25 | Encryption key rotation | Projectors and DR recovery keep working |
| P26 | v2 producer with v1 consumer | Compatibility rules hold |
| P27 | MongoDB → search full rebuild | Full index matches within RTO |
| P28 | DynamoDB Stream expired horizon | Reconciliation and re-seed recover cleanly |
| P29 | Cassandra analytics lag | Batch/CDC throughput catches up |
| P30 | Redis primary failover | Measured durability matches expectations |
| P31 | Search shard relocation | SLO/degraded behavior holds |
| P32 | Primary region recovery | Cutover avoids split-brain authority |
| P33 | Point-in-time DB restore | Offsets, deletions, and payments reconcile |
| P34 | Equal row counts yet mismatched IDs | Diff checker flags divergence |
| P35 | 5× data growth at steady QPS | TCO and rebuild times remain viable |
| P36 | Consolidate back to single store | Exit/rollback path stays feasible |

Assign tests across PR, nightly, release, and DR pipelines. Never inject destructive production faults outside approved programs.

---

## 56. 12-step decision runbook

### Step 1 — Pin down the business problem

Example: "Product search p99 is 900 ms against a 250 ms goal, hurting conversion." Never start from vague complaints like "MongoDB feels dated."

### Step 2 — Document contracts

Workload, dataset size, hot keys, freshness, security, invariants, SLOs, RPO/RTO.

### Step 3 — Exhaust single-system optimizations

Indexes, query tuning, local caching, batching, native engine search/analytics features.

### Step 4 — Enumerate candidate architectures

Single engine; single engine + read replicas; single engine + native search; authority + specialized read store; multiple domain authorities; full multi-store.

### Step 5 — Define hard constraints

Security/privacy, invariants, data authority, latency/throughput, DR.

### Step 6 — Estimate TCO and coordination tax

Infrastructure, egress, replication, operations, engineering, incident overhead, migrations.

### Step 7 — Run representative PoCs

Measure both read queries and write/index sync costs across normal/peak and cold/warm regimes.

### Step 8 — Design end-to-end data flows

Command authority, outbox/CDC/batch, deduplication/versioning, retention, deletes, reconciliation.

### Step 9 — Test failure modes

Cache/search outages, broker lag, partial writes, retries, restores, tenant isolation, `UNKNOWN` outcomes.

### Step 10 — Shadow and canary

Run cohort-based shadow/canary comparisons monitoring business correctness, p99, lag, and cost.

### Step 11 — Go/no-go gate

Owner sign-off reviewing evidence alongside explicit remaining limitations.

### Step 12 — Post-launch audit

Verify realized business value, SLA/cost drift, training/runbooks, and triggers to simplify or expand.

---

## 57. Architecture Decision Record template

~~~markdown
# ADR: Offloading product search from the authoritative catalog DB

## Problem
Search p99 breaches SLO under current peak load;
native index optimizations were tested per attached checklist and evidence.

## Proposed Decision
Keep Catalog DB authoritative;
add Search Engine as a derived read projection via outbox/CDC.

## Scope
In scope: keyword search, facets, autocomplete.
Out of scope: checkout pricing, inventory reservation.

## Contract
Per-productId source versioning, at-least-once event delivery.
Target applies strictly newer versions.
Deletes propagate; tenant filtering strictly enforced.
Search freshness <= business-approved target.

## Alternatives Compared
A: existing single engine, tuned.
B: native integrated search feature.
C: dedicated search service.

## Quantified Benefits
p99 latency, conversion, source CPU headroom, feature velocity.

## Costs / Risks
Infrastructure, CDC pipeline, operations, security, DR, reindexing.

## Validation
Shadow reads, full rebuild drill, replay tests, failure injection.

## Rollback
Feature flag reverting to legacy read path where SLO permits;
source authority stays unchanged.

## Owners
Business, engineering, SRE, security, finance.

## Review
Pilot gate plus 30/90-day realized-value audit.
~~~

### 57.1. ADRs are not set in stone

When data scale, cloud pricing, staffing, or business priorities change, write a new ADR revisiting the architecture.

### 57.2. Decisions require accountable sign-off

Engineering should never unilaterally sign off on privacy, payment, or budget risk without the accountable business/risk owners.

---

## 58. Exercise 1 — One system or multiple?

A Java application has:

~~~text
2 million product records
10 million order records
Peak 800 reads/s
Peak 150 writes/s
Full-text search p99: 200 ms
Business search SLO: 300 ms
Nightly analytics job: 12 minutes
Operational team: 2 engineers
~~~

1. Is there enough evidence yet to add Elasticsearch/OLAP?
2. Which single-engine optimizations belong first?
3. How should correctness, DR, and on-call burden weigh in?
4. When would Redis warrant an experiment?
5. Design baseline metrics and decision gates.
6. Name a workload shift that would reopen the decision.

---

## 59. Exercise 2 — Net benefit and sensitivity calculation

Given:

~~~text
Expected conversion/business gain:    900 million VND/year
Source compute savings:               300 million VND/year
New infrastructure:                   250 million VND/year
CDC/network:                          170 million VND/year
Operations/personnel:                 400 million VND/year
One-time migration:                   300 million VND
Risk/incident reserve:                150 million VND/year
~~~

1. Compute Year 1 net value.
2. Compute recurring annual net value in subsequent years assuming all else stays constant.
3. If business gains land 40% below forecast, does the decision flip?
4. Identify items that are difficult to quantify cleanly.
5. List hard constraints that invalidate the plan even if net value is positive.
6. Propose post-pilot review milestones.

---

## 60. Exercise 3 — Designing an order authority with search projection

System layout:

~~~text
Orders DB: orders, payments summary
Search: orders_search
Broker: order events
~~~

Tasks:

1. Assign authority for `order.status`.
2. Define schemas for `OrderCreated`, `OrderPaid`, and `OrderDeleted`.
3. Design the transactional outbox boundary.
4. Use `sourceVersion` to block out-of-order regression.
5. Design deduplication for redelivered events.
6. Design deletion propagation.
7. Set a measurable search freshness SLO.
8. Plan full reindexing and restore drills.
9. Ensure search outages never jeopardize transaction safety.

---

## 61. Exercise 4 — Analyzing cache correctness

Redis caches product prices:

~~~text
TTL = 15 minutes
Catalog price changes every 10 minutes during promotion
Checkout must never charge stale/unapproved price
~~~

1. Can this cached TTL serve catalog browsing displays?
2. Why can checkout never trust the cached price?
3. Define versioning/ETag/invalidation rules.
4. Separate display freshness from checkout charge correctness.
5. Design a test for complete Redis outage.
6. Design tests for cache stampedes and tenant isolation.
7. Define when caching delivers net positive value.

---

## 62. Exercise 5 — Backlog and recovery math

Source emits 15,000 events/s while the search consumer drains 18,000 events/s. Following an outage, backlog sits at 21,600,000 events.

1. Compute ideal catch-up duration.
2. What happens if failover limits the consumer to 12,000 events/s?
3. If broker retention holds only 1 hour of peak volume, which alerts are mandatory?
4. Design a replay/re-snapshot fallback.
5. With hot partitions, why are global averages misleading?
6. Define watermark-based recovery/cutover gates.

---

## 63. Exercise 6 — Graph engine or denormalization?

A fraud system needs queries matching:

~~~text
Find users connected by 3+ hops
through accounts, devices, phones, merchants, addresses.
~~~

1. Design a comparative PoC between your existing engine and a graph engine.
2. Identify nodes, edges, and mutation rates.
3. Set latency and correctness goals.
4. Estimate graph projection sync costs.
5. Assign authoritative ownership for user/device facts.
6. Verify deletes, PII protection, and tenant boundaries.
7. Design fallback behavior when the graph store is down.
8. When should you decide NOT to add a graph database?

---

## 64. Exercise 7 — Diagnosing multi-store coordination drift

After a deploy:

~~~text
MongoDB order version: 12
Kafka broker backlog: growing
Search index version: 10
Redis cached version: 9
Payment provider: captured
Java checkout API: returning SUCCESS
~~~

Analyze:

1. Which fact sits authoritatively where?
2. Which lag is tolerable, and for how long?
3. If a client searches an order and immediately cancels it, how must the write path respond?
4. What fails if the idempotency ledger lives solely in Redis?
5. Propose alerts and reconciliation jobs.
6. Draft an incident playbook and degraded mode.
7. When must live writes pause?
8. What evidence proves recovery complete?

---

## 65. Exercise 8 — Architecture simplification review

Current five-store stack:

~~~text
MongoDB + Redis + Kafka + Elasticsearch + OLAP
~~~

A 3-engineer data platform team rotates on-call. Search traffic dropped 70%, analytics runs once daily, cache hit rate sits at 12%, and keeping CDC healthy consumes 30% of engineering time.

Tasks:

1. Inventory current workloads and operational costs.
2. Identify which components still deliver clear net value.
3. Evaluate removing caching, streaming analytics, or event pipelines.
4. Assess what capabilities vanish when retiring each store.
5. Plan safe reverse migration and rollback.
6. Pick one complexity-reduction pilot.
7. Re-verify ownership, deletion compliance, security, and DR.
8. Author a new ADR with hard gates and success metrics.

---

## 66. Common misconceptions

| Misconception | Reality |
|---|---|
| "Every feature deserves its own database." | Each added engine must prove positive net value |
| "Single-database designs are always inferior." | Simplicity boosts correctness and ops when it meets requirements |
| "Engine A is faster than B on everything." | Performance depends on specific access patterns and topology |
| "Offloading search makes all writes faster." | Outboxes, CDC, and indexing add write and operational costs |
| "Kafka guarantees exactly-once sync." | Delivery, side effects, and ordering are separate contracts |
| "CDC replaces PITR backups." | Retention windows, gaps, and scope differ from backups |
| "Dual writes inside `try`/`catch` are atomic." | Timeouts and partial failures break consistency |
| "Search indexes can price checkouts." | Checkout must check authoritative state |
| "A cache hit means valid data." | TTLs, permissions, and versions can all go stale |
| "Redis is always just a disposable cache." | Certain namespaces quietly accumulate critical state |
| "Eventual consistency needs no testing." | Requires freshness budgets, versioning, and reconciliation |
| "All events carry global total order." | Ordering usually holds per partition/entity only |
| "Deduplicating on `eventId` solves everything." | Ordering, recreations, and epochs still matter |
| "Higher version integers are always newer." | Requires a monotonic source-version contract |
| "Adding one synchronous dependency barely affects uptime." | Hot-path coupling compounds outages |
| "Falling back to stale replicas always beats failing." | Can violate financial or security invariants |
| "Derived projections never need backups." | Backups may be vital to meet RTO |
| "Any text search demands Elasticsearch." | Engine-native search often suffices |
| "Having relationships requires a graph DB." | Query volume, hop count, and update patterns decide |
| "OLAP must stream in real time." | Batch fits well when freshness budgets allow |
| "Managed DBs eliminate SRE responsibility." | IAM, quotas, DR, schemas, and alerts stay yours |
| "TCO equals the cloud invoice." | Staffing, incidents, migration, and egress count heavily |
| "Median p50 benchmarks decide architectures." | Tail p99, skew, scale, and recovery decide |
| "Matching target vs. source counts proves parity." | IDs, versions, and deletes can diverge silently |
| "Single-engine quorums guarantee cross-store ACID." | Atomic boundaries stop at each system |
| "One Java service method equals one atomic commit." | Uncoordinated calls across stores are not atomic |
| "Deleting PII on the source finishes compliance." | Caches, search, analytics, and backups need handling too |
| "Passing a small PoC proves production scale." | Representative data and explicit limits are required |
| "An ADR lasts forever." | Re-evaluate as data, cost, and risk shift |
| "Rollback is just flipping a feature flag." | Authoritative writes and reverse sync change everything |
| "Zero errors during replay means convergence." | Verify watermarks with an independent oracle |
| "Add databases so the team learns new tech." | Curiosity does not replace ROI or risk management |
| "Five stores is more modern than two." | Store count does not measure architectural quality |
| "Search downtime must block checkout." | Keep unnecessary dependencies off hot paths |
| "Security belongs solely on the source DB." | Every read store widens attack surface |
| "Individual DB RTO equals total app RTO." | Rehearse full end-to-end service recovery |
| "Monitoring reports zero mismatches, so data is clean." | Audit reconciliation coverage and blind spots |
| "Removing a system always lowers risk." | Can strip isolation or key capabilities if rushed |

---

## 67. Pre-adoption checklist for polyglot persistence

- [ ] Business problem and access patterns measured explicitly.
- [ ] Reasonable single-engine optimizations tried or rigorously evaluated.
- [ ] Native index, search, analytics, and replica features checked.
- [ ] Baseline p95/p99, throughput, error rates, and headroom established.
- [ ] Dataset size, growth, peak load, and hot-key skew documented.
- [ ] Hard correctness and security constraints listed.
- [ ] Authoritative owner assigned per business fact.
- [ ] Derived stores blocked from mutating authoritative facts directly.
- [ ] Read/write paths and synchronous dependencies mapped.
- [ ] Freshness budgets set per feature/query.
- [ ] Versioning, deduplication, and out-of-order rules defined.
- [ ] Transactional outbox or equivalent eliminates dual-write gaps.
- [ ] Snapshot + CDC replay/re-bootstrap plan designed.
- [ ] Independent reconciliation oracle and alerts built.
- [ ] Deletes, TTLs, revocations, and PII propagation handled.
- [ ] Tenant isolation enforced in caches, search, and analytics.
- [ ] KMS/IAM/RBAC/TLS and least privilege applied per store.
- [ ] Managed quotas, unit pricing, and scaling assumptions modeled.
- [ ] Failure and degraded modes tested per dependency.
- [ ] Bounded retries, backpressure, and admission controls configured.
- [ ] Search/cache never decide inventory or payment safety.
- [ ] Schema evolution and contract tests automated.
- [ ] Backup/recovery runbooks cover both authorities and projections.
- [ ] End-to-end restore, cutover, and failback rehearsed.
- [ ] Projector and index rebuild durations fit inside RTO.
- [ ] Full TCO spans infra, people, network, DR, and incident budgets.
- [ ] Risk register tracks owners for every critical gap.
- [ ] PoC executed on representative data and workloads.
- [ ] Shadow reads/diffs, cohort canary, and rollback ready.
- [ ] Post-launch metrics verify realized business value.
- [ ] Review schedule and simplification path ready if value misses targets.
- [ ] Ports/adapters isolate domain logic from driver leaks.
- [ ] ADR approved with explicit assumptions and sign-offs.
- [ ] Untested paths or unrepresentative emulators never marked `PASS`.
- [ ] Zero policy-violating PII or production secrets inside benchmarks.
- [ ] If net benefit fails to beat coordination tax, keep the simpler design.

---

## 68. Summary

**Combining multiple NoSQL engines solves genuinely divergent workloads—yet every added store introduces latency, access-control surface, data contracts, synchronization complexity, failure modes, backup/restore coordination, and operational burden.** Sound architecture picks not the most technologies, but the **minimal set of stores meeting mandatory requirements at acceptable total cost and risk**.

Core principles:

1. **Start from measured needs and baselines, not database names.** Add complexity only when simpler designs hit verified limits.
2. **Keep authority boundaries unmistakable.** Never let uncoordinated systems write the same business fact independently.
3. **Reserve projections and caches for suitable reads.** Search, analytics, and display caches tolerate bounded lag; inventory and payments answer to authorities.
4. **Price the full coordination tax.** Outboxes, CDC, schema evolution, deduplication, reordering, reconciliation, security, and DR are real costs.
5. **Eliminate unnecessary synchronous coupling.** Search outages must not break checkouts.
6. **Design for failure paths, not just happy paths.** Post-commit timeouts, consumer lag, duplicates, delete resurrection, and misaligned restores decide system reliability.
7. **Evaluate total TCO alongside business impact.** Cheaper cloud instances mean little if operating them drains engineering headcount.
8. **Preserve reversibility.** Ports/adapters, clear sources of truth, shadow/canary ramps, and rebuildable projections protect against shifting assumptions.
9. **Validate before scaling.** Enforce realistic PoCs covering p99, consistency, recovery, and security gates.
10. **Re-evaluate over time.** Traffic, pricing, staffing, and SLOs evolve—an extra engine worth keeping today may warrant consolidation next year.

**Takeaway: "Every added database must earn its keep—not merely run one query faster, but more than pay back the full cost of keeping data accurate, synchronized, secure, recoverable, and operable under failure."**
