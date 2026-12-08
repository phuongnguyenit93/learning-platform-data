# Trade-Offs Among Consistency, Availability, Latency, and Cost

> **Chapter:** Reliability Design  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building and operating Alibaba Cloud applications across VPC, ECS/ACK, ALB, OSS, RDS/PolarDB, Tair, queueing services, observability, and cost control.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **consistency**, **availability**, **latency**, and **cost** in distributed systems design.
2. Explain the exact scope of the **CAP theorem**, understand why "pick two of three" misleads, and apply **PACELC** as a complementary lens.
3. Describe **strong/linearizable consistency**, **session/read-your-writes**, **bounded staleness**, **eventual consistency**, transactional consistency, and **replication lag**.
4. Select tailored consistency strategies for **payments, inventory, orders, carts, catalogs, recommendations, and analytics**.
5. Evaluate impacts on p95/p99 latency, success rates, behavior under partitions/replica lag, RPO/RTO requirements, and total cost.
6. Relate concepts to Alibaba Cloud **ApsaraDB RDS read/write splitting**, **PolarDB consistency levels/GDN**, **OSS strong consistency and CRR**, **Tablestore**, **Tair**, and **Simple Message Queue**.
7. Design controlled tests and measurements verifying data freshness, business correctness, fault tolerance, and budgets.
8. Author an **Architecture Decision Record (ADR)** documenting trade-offs, limits, recovery paths, and monitoring signals.

**Running scenario:** An online store runs Spring Boot on ECS or ACK behind ALB. Orders and inventory live in ApsaraDB RDS MySQL or PolarDB; images reside on OSS; catalog data is cached in Tair; asynchronous events flow through Simple Message Queue (SMQ, formerly MNS). Customers shop in one region while the system prepares to expand elsewhere. The core questions: **where must data be strictly accurate immediately, where are a few seconds of lag acceptable, and is extra fault tolerance worth the added cost?**

## 2. Four Design Properties to Evaluate Together

| Property | Central question | Order-processing example |
| --- | --- | --- |
| **Consistency** | Do different readers see data obeying the consistency contract? | After deducting stock, does the next buyer see the updated quantity? |
| **Availability** | Does a valid request get a meaningful response under defined faults? | When a read replica fails, can shoppers still place orders? |
| **Latency** | How long do users wait, especially at tail percentiles p95/p99? | From clicking "Place Order" until confirmation appears, how long does it take? |
| **Cost** | How much do compute, storage, network, HA/replication, ops, and business risks cost? | Does adding a read replica cut latency enough to justify its spend? |

These four properties interact closely yet **are never synonymous**. A service hitting 99.99% HTTP 200s can still violate business rules by serving stale data. A system guaranteeing fresh reads may add latency or reject requests when status is uncertain. A multi-replica setup may still fail together on a single bad configuration.

**Key definition:** "Availability" in **CAP** carries a theoretical meaning: every request reaching a non-failing node must receive a response—not a 99.9% uptime SLA nor a promise to return **the latest write**. In operations, define **request success rates** alongside **business success metrics**.

### 2.1. No Single Setting Fits Every Piece of Data

- **Double-recording a payment:** severe bug. Prioritize idempotency, accurate state, and reconciliation, even if users wait longer.
- **Displaying reference price/stock:** briefly stale numbers are fine provided checkout re-validates.
- **Reading a newly created order:** users expect to see it right away; requires read-your-writes or primary reads.
- **Product recommendations:** data lagging several minutes is acceptable if privacy holds.
- **Analytics dashboards:** can lag to protect transactional databases from heavy queries.

Accordingly, **consistency contracts belong at the business operation and access-path level**, never slapping one "AP" or "CP" label onto an entire system.

## 3. CAP Theorem: Accurate Framing Instead of "Pick Two of Three"

**CAP** relates three properties of a distributed data system:

- **C – Consistency:** **atomic/linearizable consistency** in CAP terms: operations appear to execute in a single global order consistent with real time.
- **A – Availability:** every non-failing node responds to requests without waiting forever.
- **P – Partition tolerance:** the system keeps operating per its chosen policy when network partitions drop or delay messages between node groups.

In real distributed networks, **partitions can happen**; when one strikes, a design cannot simultaneously guarantee linearizable reads/writes everywhere while letting every live node answer successfully. Systems must define explicit partition behavior.

~~~mermaid
flowchart LR
    C["Client group A"] --> A["Replica A"]
    D["Client group B"] --> B["Replica B"]
    A -.->|Link partitioned / timed out| B
    A --> E{"Write request to A?"}
    B --> F{"Write request to B?"}
    E --> G["Favor consistency: block/reject writes lacking quorum"]
    F --> H["Favor availability: accept independent writes"]
    H --> I["Require conflict resolution once link heals"]
~~~

This diagram illustrates two **possible design policies**, not a specific Alibaba Cloud service.

### 3.1. Why "Pick Two of Three" Falls Short

1. **Without a partition**, systems can achieve both strong consistency and high availability across many conditions, trading off latency and cost.
2. **During a partition**, the design must choose between answering immediately or refusing results that violate global write order.
3. Systems can **choose per operation**: serve cached catalog reads even when stale, while gating order writes on strict transactions that reject if unverified.
4. CAP **does not quantify** timeouts, latency, cost, staleness bounds, or acceptable outage minutes.
5. "CP" and "AP" describe behavior under a specific fault model, **not permanent certification stickers** for all modes of RDS, Tair, or OSS.

### 3.2. Two Illustrative Partition Scenarios

**Favoring consistency for inventory deduction:** if a node cannot confirm sole write authority or reach leader/quorum per system mechanics, it **rejects or pauses writes**. Customers may have to retry, avoiding unmergeable overselling.

**Favoring availability for catalog views:** one region keeps **serving cached catalogs** despite missed updates. Shoppers keep browsing with notice that prices might lag, while checkout re-verifies prices and stock at the authoritative source.

**Lesson:** never apply "AP for checkout" if the consequence is overselling or double charging without reconciliation and hard constraints.

## 4. PACELC: Trade-Offs Persist Even Without Partitions

**PACELC** broadens the lens:

- **P:** Under a **Partition**, choose between **Availability and Consistency**.
- **E:** **Else** (normal unpartitioned operation), designs still trade off **Latency and Consistency**.

This matters because systems spend most of their lives **unpartitioned**, yet applications still decide whether to wait for replicas to catch up or return faster reads.

~~~text
If partitioned:
    prioritize immediate response?  ↔  respond only when consistency is guaranteed?

If networking is normal:
    read nearby, possibly stale?    ↔  wait for sync, increasing latency?

Cost:
    extra replicas + networking + observability
    or accept higher latency / outages / lost revenue
~~~

**Never attach PACELC labels to Alibaba Cloud services without specifying engine, edition, version, and read/write mode.** An RDS primary transaction differs fundamentally from a read-only proxy endpoint; an OSS bucket differs from its cross-region CRR copy.

## 5. Consistency Levels in Applications

### 5.1. Concept Table

| Level/property | Expected guarantee | Example | Potential technical cost |
| --- | --- | --- | --- |
| **Linearizability / strong read** | After a write commits, subsequent reads reflect real-time order | Reading authoritative balance/stock | Node/leader coordination or sync waits |
| **Transaction isolation** | Concurrent transactions obey defined isolation bounds | Deducting stock and creating order in one DB | Locks, conflicts, retries, lower throughput |
| **Session consistency** | Within one session, reads observe all prior writes by that session | Customer updates address then views it | Tracking session/GTID state |
| **Read-your-writes** | Writer immediately observes its own committed write | "Order just placed" confirmation page | Primary reads, sticky routing, or replica wait |
| **Monotonic reads** | Within a session, reads never jump backward to older versions | Tracking shipment status updates | Version tracking or pinned routing |
| **Bounded staleness** | Data may lag within a measured/defined window | Analytics table lagging at most N seconds | Lag tracking and fallback on breach |
| **Eventual consistency** | Once updates stop and sync heals, replicas converge | Caches, search indexes, cross-region replicas | Handling stale reads and conflicts |
| **Causal consistency** | Preserves cause-and-effect ordering per model | Comments/replies appear after parent posts | Tracking causal metadata |

**Caution:** "Strong consistency" varies subtly across products and APIs. When strict correctness matters, read the **exact contract for your endpoint, mode, and operation** rather than marketing summaries.

### 5.2. ACID Transactions Do Not Make Read Replicas Linearizable

RDS MySQL enforces ACID transactions and isolation at the DB, yet **read-only instances receive updates via replication**, lagging the primary. Querying a read-only replica right after a primary commit can return stale values.

Likewise, **isolation level** is just one facet: `READ COMMITTED` alone does not prevent every concurrency anomaly across overlapping transactions. For stock or money, enforce explicit constraints and atomic updates.

## 6. ApsaraDB RDS: Read/Write Splitting and Data Freshness

A common pattern for Spring Boot web apps:

~~~mermaid
flowchart LR
    U["Users"] --> ALB["ALB"]
    ALB --> APP["ECS / ACK: shop-api"]
    APP --> W["Writes & critical reads"]
    W --> P["RDS primary"]
    APP --> R["Read-heavy queries"]
    R --> PX["RDS read/write splitting proxy"]
    PX --> RO1["Read-only replica 1"]
    PX --> RO2["Read-only replica 2"]
    P -. "Async / semi-async replication per instance type" .-> RO1
    P -. "Replication lag" .-> RO2
~~~

**Important:** an **HA standby/secondary** is not the same as a **read-only instance** provisioned to scale reads. RDS provides read-only instances for eligible engines/plans; read/write splitting architectures and options depend on engine and edition.

### 6.1. The Stale-Read Window

Hypothetical timeline:

~~~text
t = 10:00:00.000  Client A writes new address to primary (COMMIT).
t = 10:00:00.020  Primary returns success.
t = 10:00:00.040  Client A calls GET /profile; proxy picks read replica.
t = 10:00:00.050  Replica hasn't applied log yet; returns old address.
t = 10:00:00.150  Replica catches up; next GET sees new data.
~~~

The bug here is not a **"failed COMMIT"**, but a **read path lacking read-your-writes guarantees**.

### 6.2. MySQL Proxy Consistency Levels

ApsaraDB RDS for MySQL documentation defines three modes for **database proxy read/write splitting**:

| Documented level | General meaning | Trade-off |
| --- | --- | --- |
| **Eventual consistency** | Reads may hit a lagging replica | Typically lower latency; maximizes replica offload |
| **Session consistency** | Guarantees a session reads its own writes via GTID/proxy support | May wait briefly or reroute |
| **Global consistency** | Provides fresher reads per proxy contract in supported versions | Can raise latency, primary load, and cut throughput |

Docs note **eventual consistency is the default** in this mode, and higher levels require verifying **MySQL/proxy versions, feature support, and wait times**.

For MySQL, docs also describe **routing queries requiring fresh data to the primary** using the `/*FORCE_MASTER*/` hint with compatible proxies. That is a **product/config feature**, not universal standard SQL across all drivers, engines, or proxies.

~~~sql
-- Illustrative syntax documented by RDS MySQL
-- for compatible read/write splitting proxies:
SELECT order_status FROM orders WHERE order_id = 1001;

-- When primary read is required right after a write:
/*FORCE_MASTER*/ SELECT order_status
FROM orders
WHERE order_id = 1001;
~~~

**Do not blindly slap this hint onto every `SELECT`.** Doing so defeats read replicas, hammers the primary, and drives up cost/contention. Classify endpoints needing fresh reads instead, and verify provider, driver, and proxy versions in test environments.

### 6.3. RDS Metrics to Watch

- **Replica replication latency:** lag behind primary in seconds/minutes as reported by the service.
- **Read vs. write QPS** and share of reads falling back to primary.
- **p95/p99 query latency**, connection counts, and transaction lock waits.
- **CPU, IOPS, storage, and binlog backlog** on primary and read-only instances.
- **App-measured stale-read rate** via explicit markers/versions rather than inferring from one `Seconds_Behind_Master` sample.
- **Error rates and timeouts** when replicas drop, proxies fall back, or consistency modes shift.

RDS exposes `Seconds_Behind_Master` for MySQL read replicas; note its resolution and measurement limits—**it never proves every query lags by exactly N seconds**.

## 7. PolarDB: Consistency Levels and Cross-Region GDN

PolarDB for MySQL offers read/write splitting with **eventual, session, and global consistency**, plus version-specific optimizations. Official docs emphasize **stricter consistency can stall reads waiting for replicas to catch up**, increasing latency or shifting load to the primary.

### 7.1. Choosing Per Access Path

| Business endpoint | Recommended minimum requirement | Read path to consider |
| --- | --- | --- |
| GET catalog details | Short staleness tolerable | Read-only node/cache |
| GET newly created order | Session read-your-writes or strong read | Primary or compatible proxy session consistency |
| GET stock for checkout | Authoritative read/transaction | Primary paired with atomic deduction |
| GET multi-month order history | Slight lag acceptable | Read-only node if policy allows |
| Aggregate dashboards | Controlled multi-minute lag | Replica/analytics pipeline |

**Never equate global consistency with "linearizable everywhere across every region"** unless docs and config explicitly guarantee it. Understand exact endpoint, replication, and timeout boundaries.

### 7.2. PolarDB Global Database Network (GDN)

GDN provides a **primary cluster** for writes and **cross-region secondary clusters** for low-latency local reads; multi-write capabilities vary by edition/mode. In the baseline setup, **cross-region physical replication is asynchronous**, so secondary reads may miss the newest writes. Docs note lag is typically very low normally, **yet never guarantees 0-second lag under faults or heavy load**.

Example:

~~~mermaid
flowchart LR
    V["Shop API Region A"] --> P["PolarDB primary: writes & strong reads"]
    P -. "Async cross-region replication" .-> R["PolarDB secondary Region B"]
    S["Shop API Region B"] --> R
    S --> W["Write requests"]
    W --> P
    R --> X["Fast local reads, possibly stale"]
~~~

**Trade-offs:**
- Reads in B feel faster due to proximity, yet may return stale data.
- Writes from B to primary A pay cross-region RTT, magnified by chatty multi-roundtrip transactions.
- Secondary clusters add compute, storage, replication, and observability costs.
- Role switches/failovers are not instantaneous and drop connections; test reconnects and idempotency.
- Cross-region replication requires verifying **regional availability, data residency, security, and transfer fees**.

Never cobble together **dual writes into two independent primaries** just to trim latency without ownership models, conflict resolution, and duplicate guards—divergent inventory/order conflicts can become unresolvable.

## 8. OSS: Bucket Strong Consistency vs. Cross-Region Eventual Replication

This distinction frequently trips up reliability designs.

### 8.1. Object Operations Within OSS

OSS documentation specifies **atomicity and strong consistency** for object operations: once `PUT Object` succeeds, subsequent reads retrieve the written object, never returning partial uploads. After successful deletes, read behavior matches versioning, endpoint, and operation semantics.

This **does not mean** every replica or cache worldwide updates instantly.

### 8.2. Cross-Region Replication (CRR)

OSS CRR operates **asynchronously** across buckets in different regions. CRR docs specify **eventual consistency between source and destination buckets by default**.

~~~text
Region A / source bucket:
  PUT invoice/1001.pdf succeeds.
  Immediate GET at source → returns new version per OSS consistency contract.

Region B / CRR destination:
  Immediate GET right after PUT in A → invoice/1001.pdf may still be missing.
  Once replication catches up → destination converges.
~~~

Operational implications:

- If an app uploads a file then immediately reads it in Region B, **never assume CRR already completed**; check replication status or read from source during the sync window.
- **Object metadata, ACLs, versioning, and delete markers** obey specific sync rules—check docs for enabled settings.
- Never write directly to the same object key in the **destination** while CRR syncs without a conflict strategy, or eventual convergence breaks.
- **RTC (Replication Time Control)** carries regional/tier conditions and fees rather than 0-lag guarantees—never assume 100% of objects arrive instantly.
- CRR adds **request, cross-region transfer, and storage charges**, and target regions may carry distinct data regulations.

### 8.3. CDNs and Caches Are Separate Consistency Layers

Even with strong consistency at the OSS source, **CDN edge nodes** still hold cached copies per TTL. Therefore:

- Use **versioned asset URLs** like `/assets/app.abcd1234.js` for rarely changing static assets to avoid relying on cache purges.
- For mutable paths, design TTLs, `Cache-Control`, invalidation, and hit/miss monitoring.
- When content requires access control, validate cache keys, tokens, and leak risks—never cache private responses in public CDNs.
- For prices, stock, or transactions, never rely solely on edge caches as final truth.

**Summary:** consistency at the **source object store**, **CRR destination**, and **CDN edge** are three distinct scopes.

## 9. Tablestore, Tair, and Search: Do Not Assume Uniform Read Paths

### 9.1. Tablestore SQL/Query Engine

In certain Tablestore SQL mapping table configurations, docs describe a `consistency` attribute taking `strong` or `eventual` (defaulting to **eventual**). Selecting `strong` may prevent the engine from **using search indexes**, since search indexes follow eventual consistency.

This shows how **demanding strong consistency restricts execution paths and alters latency/cost**. Never assume all Tablestore APIs/queries share one consistency mode; distinguish **Primary Key operations, Search Indexes, SQL mappings, and API versions**.

~~~sql
-- Example SQL mapping syntax documented for Tablestore,
-- NOT general SQL runnable on RDS MySQL:
CREATE TABLE exampletable2 (
  id BIGINT(20),
  colvalue VARCHAR(1024),
  content MEDIUMTEXT,
  PRIMARY KEY(id, colvalue)
) ENGINE_ATTRIBUTE='{"consistency": "strong"}';
~~~

Apply only after verifying **schema, primary-key order/types**, engine, and exact syntax in an authorized environment—never use this snippet as an RDS migration.

### 9.2. Tair (Redis OSS-Compatible)

Tair/Redis powers caches, sessions, rate limits, and hot key-value state. Per Alibaba Cloud docs:

- Some Tair modes default to **asynchronous master–replica replication**, meaning replicas may lag recent writes.
- Select editions/instances offer **semi-synchronous replication** for stronger switchover protection, at the cost of writes waiting on replica acknowledgments.
- If replicas go unreachable or RTT exceeds thresholds, sync may **degrade to async**—meaning semi-sync RPO guarantees do not hold during degraded links.

**Never treat caches as the sole authoritative source for balances or stock.** Cached keys expire, evict, drop on failover, or lag the DB. When using atomic Redis/Tair ops, understand failure bounds and reconciliation back to the source DB.

### 9.3. Elasticsearch / Search Indexes / Analytics

Search indexes and analytics pipelines typically update **after the primary transaction**. Right after placing an order, dashboards or search indexes may not show it yet—often intentionally.

Publish explicit **freshness targets**, e.g. "95% of events appear in search within 5 seconds"—chosen and tested by the engineering team rather than assumed as an Alibaba Cloud SLA.

## 10. Simple Message Queue: Availability via Asynchrony and the Price of Consistency

One way to cut HTTP latency is moving secondary steps off the synchronous path:

~~~mermaid
flowchart LR
    C["Client POST /orders"] --> APP["Spring Boot API"]
    APP --> DB["RDS: write order + outbox"]
    DB --> PUB["Publisher"]
    PUB --> Q["SMQ queue"]
    Q --> W["Worker: email / search index / reports"]
    W --> R["Downstream state"]
    APP --> ACK["202 Accepted or 201 Created per contract"]
~~~

**Crucial:** returning `201 Created` requires defining **where the order was durably persisted**. Enqueuing a message alone does not prove the business DB transaction committed. `202 Accepted` signals work was accepted for deferred processing, not completed immediately.

### 10.1. At-Least-Once Delivery and Idempotency

Alibaba Cloud Simple Message Queue (formerly MNS) delivers **at-least-once** semantics: the same message can be redelivered when workers stall, drop connections before deletion, or brokers/consumers restart.

Consumers must be **idempotent**:

1. Pick a **business idempotency key**, such as `orderId + "capture-payment"`, not solely the broker's message ID.
2. Record processing state via a **UNIQUE** constraint or atomic check-and-insert in durable storage.
3. Trigger side effects only after confirming non-duplication, or pass partner idempotency tokens to payment gateways.
4. If work completed before ACKing, redeliveries must recognize completion and skip re-execution.
5. Configure backoff retries, **dead-letter policies** where supported, and operational handling for poison messages.

**"At-least-once" ≠ "exactly-once business effect."** Business-level exactly-once emerges only from deduplication, database constraints, and idempotent integrations.

### 10.2. Transactional Outbox Closes the Event-Loss Gap

A dangerous failure window:

~~~text
App commits order to RDS → calls SMQ to send message
           ↑
       App crashes right here
    Outcome: order exists, yet event was never sent.
~~~

Solution via **transactional outbox**:

- Within the **same DB transaction**, insert `orders` and `outbox_events`.
- An independent worker/publisher polls unsent events, publishes to the queue, and marks them dispatched.
- On retry duplicates, consumers stay idempotent.
- Monitor **queue age, outbox lag, retry counts, and dead-letter counts**.

An outbox **does not turn a multi-service workflow into one ACID transaction**; it bridges the DB-to-broker gap while requiring deduplication, ordering awareness, and handling for stuck failures.

## 11. Checkout Design: Correctness First, Controlled Latency Optimization

### 11.1. Classifying Operations by Consistency Contract

| Operation | Data contract | Recommendation |
| --- | --- | --- |
| Browse catalog & images | Several seconds of lag acceptable | Cache/Tair/OSS/CDN with intentional TTLs |
| Show reference stock | Lag allowed with labels if business permits | Cache/read-only for display; re-verify at checkout |
| Reserve/deduct inventory | Must never exceed sellable stock | Transaction/constraints at authoritative DB |
| Create unique order | Zero duplicates on client retries | UNIQUE keys + idempotency |
| Record payment status | Zero double-recording + reconciliation | DB transactions + provider idempotency + state machine |
| View newly created order | Read-your-writes or direct create response | Primary read or session consistency |
| Confirmation email | Seconds/minutes delay acceptable | Queue/outbox/idempotent retries |
| Revenue analytics | Lag per analytics SLA | Async pipeline |

### 11.2. Atomic Inventory Deduction

Given `inventory(sku, available)` in **RDS MySQL**, a conditional update is far safer than "read quantity then write new value":

~~~sql
-- SQL pseudocode for a business transaction; omits full schema.
START TRANSACTION;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-1001'
  AND available >= 1;

-- Check affected_rows == 1 in application code.
-- If 0, ROLLBACK and return out-of-stock.

INSERT INTO orders(order_id, idempotency_key, sku, status)
VALUES ('ORDER-1001', 'checkout-key-xyz', 'SKU-1001', 'PENDING_PAYMENT');

COMMIT;
~~~

**Conditions:** the table needs proper keys, `idempotency_key` needs a UNIQUE constraint, and application code must handle **duplicate key / rollback / deadlock** errors per business rules. If `INSERT` fails, roll back cleanly so stock isn't leaked. Adapt carefully for multi-warehouse stock, reservations, payment timeouts, and cross-service workflows.

**Anti-pattern to avoid:**

~~~text
Client A reads available=1.
Client B reads available=1.
A writes available=0 and creates an order.
B also writes available=0 and creates an order.
→ Two orders for one unit in stock.
~~~

Adding read replicas or caches never solves **lost updates/overselling**. Enforce transactions, conditional updates, version checks, or invariants at the authoritative store.

### 11.3. Read-Your-Writes in User Experience

After `POST /orders` succeeds, the UI should rely on:

- **The response carrying `orderId` and committed state**, or
- **`GET /orders/{id}`** routed to primary / supported session consistency, or
- Bounded waits for replicas with a **defined fallback**.

Never insert an arbitrary `sleep(200ms)` assuming replicas caught up—lag fluctuates with write bursts, network jitter, I/O pressure, and failovers.

### 11.4. Third-Party Payments and Business Consistency

A local DB rollback cannot undo **a completed charge at a payment gateway**. Use a state machine and reconciliation:

~~~text
ORDER_CREATED
  → PAYMENT_PENDING
  → PAYMENT_CONFIRMED
  → STOCK_COMMITTED / FULFILLMENT_PENDING

If payment times out:
  → PAYMENT_UNKNOWN
  → query status via API/provider events
  → update idempotently; never blindly re-charge
~~~

Use **Saga/compensating actions** when distributed ACID transactions don't span services. Compensations aren't instantaneous rollbacks—e.g., refunds are separate business transactions with latency, cost, and state tracking.

## 12. Caching: Lowering Latency and DB Spend at the Cost of Staleness Surface

### 12.1. Common Patterns

| Pattern | Read/write path | Trade-off |
| --- | --- | --- |
| **Cache-aside** | App reads cache; on miss queries DB and populates cache | Easy to control; invalidation races are subtle |
| **Read-through** | Cache tier loads from backing store on miss | Simplifies app code; depends on platform support |
| **Write-through** | Writes synchronously through cache and backing store | Higher write latency; requires clear commit semantics |
| **Write-behind** | Cache acks fast and flushes to DB later | Low write latency; risks data loss/inconsistency |
| **TTL cache** | Serves entries until expiration or invalidation | Cheap and simple; stale window must be measured |
| **Versioned keys** | Embed version in key or URL | Clean cutovers; requires cleaning old keys |

Example: `catalogue:SKU-1001:v42` instead of bare `catalogue:SKU-1001`. Still, if version numbers come from an inconsistent source, versioned keys don't eliminate stale reads completely.

### 12.2. Two Classic Cache Hazards

**Cache stampede:** a hot key expires and thousands of misses slam RDS simultaneously. Mitigate with TTL jitter, request coalescing, stale-while-revalidate for tolerably stale data, pre-warming, or concurrency caps.

**Cache invalidation race:** app updates DB and deletes cache key, while an in-flight reader loading old data writes the stale value back after invalidation. Address via ordering, version tokens, key serialization policies, or short TTLs—never assume a bare `DEL` eliminates races.

### 12.3. Never Drop Authoritative DB Checks When Using Tair

Even if Tair reports 5 in stock while the DB holds 0, checkout must **reject or apply backorder rules** inside the DB transaction. Caches boost **UI availability**, never replacing authoritative correctness guards.

## 13. Multi-AZ and Multi-Region: Different Reliability Profiles

### 13.1. Intra-Region Multi-AZ

- **ALB** supports multi-zone deployment per region, reducing single-AZ risk.
- ECS/ACK replicas should spread across AZs where supported, verifying capacity, vSwitches, schedulers, and storage affinity.
- RDS/PolarDB offer zone-aware HA modes; test **failover, endpoints, and reconnects**.
- **HA is not backup:** logical errors, accidental deletes, and corruption replicate across zones.

Multi-AZ adds costs across standby instances/volumes, cross-zone transfer, ALB usage, egress, and operations. Exact pricing varies by service—never assume "every ALB AZ adds a flat fee"; check individual billing items.

### 13.2. Multi-Region

~~~mermaid
flowchart LR
    U["Region A users"] --> ALBA["ALB A"]
    V["Region B users"] --> ALBB["ALB B"]
    ALBA --> APPA["App A"]
    ALBB --> APPB["App B"]
    APPA --> D1["DB primary A"]
    APPB --> D2["Read replica B"]
    D1 -. "Async" .-> D2
    APPB --> W["Authoritative writes"]
    W --> D1
~~~

**Pros:** lower local read latency in B, regional recovery path, stronger resilience against regional outages.

**Cons:** writes from B pay cross-region RTT to A; link outages can pause writes in B; replica B can lag; DNS/traffic shifting, identity, and data require failover reconciliation.

### 13.3. RPO/RTO During Failover

- **RPO:** maximum data loss from last protected point until failure.
- **RTO:** maximum time to restore target functionality.
- **Replication lag** is a helpful signal **yet never identical to actual RPO** across all failovers.
- Under async sync, primary-committed writes **may not have reached Region B** when A fails; prepare business recovery, reconciliation, and user communication rules.
- **Split brain** (dual concurrent writers) creates unmergeable conflicts; enforce clear leadership, fencing, and ownership.

A tidy two-region diagram never proves RTO/RPO: **drill failovers** and verify both data and business invariants.

## 14. Availability and Graceful Degradation on Dependency Failure

A system returning "always 200" while recording bad payments isn't available in any meaningful business sense. Classify responses:

| Function | When DB primary cannot confirm | Safe behavior |
| --- | --- | --- |
| Checkout/stock deduction | Correctness unverifiable | Pause writes, return clear status, or accept pending only via engineered durable design |
| Browse catalog | Cache valid per policy | Serve bounded stale data labeled clearly |
| View past orders | Replica up with lag | Allow reads with staleness notices/bounds per policy |
| Send emails | Queue unavailable | Retry via outbox without failing committed orders if design allows |
| Recommendations | Auxiliary service down | Fall back to default curated list |
| Supporting analytics | Warehouse lagging | Display last-updated timestamp |

### 14.1. Circuit Breakers, Timeouts, Retries, and Bulkheads

- **Timeouts:** enforce bounded waits inside latency budgets; align timeouts across layers.
- **Retries:** retry only safe or idempotency-keyed operations with exponential backoff + jitter and bounded attempts to prevent retry storms.
- **Circuit breakers:** pause calls to failing dependencies to save threads/connections; fall back only where data integrity holds.
- **Bulkheads:** isolate thread pools/quotas between core and auxiliary paths so recommendation faults can't down checkout.
- **Load shedding:** shed excess load intentionally while prioritizing critical transactions.

**Never blindly retry a timed-out payment call:** the gateway may have succeeded. Check status via business keys first.

### 14.2. Degradation Needs an Explicit Contract

Example catalog API payload:

~~~json
{
  "sku": "SKU-1001",
  "displayPrice": 125000,
  "updatedAt": "2026-11-29T02:45:00Z",
  "dataFreshness": "STALE_ALLOWED",
  "warning": "Price and stock are confirmed at checkout"
}
~~~

This is an **illustrative app-defined JSON contract**, not a default Alibaba Cloud format. Never expose internal metadata or sensitive fields. Where stale pricing could cause disputes, display and handle per business and legal rules.

## 15. Latency Budgets: From User Experience to Dependencies

### 15.1. End-to-End Latency Is Not Just DB Latency

A request traverses:

~~~text
Client ↔ DNS/TLS/Network ↔ ALB ↔ App queue/CPU ↔ DB/cache/SMQ ↔ Response

Component P95s do NOT simply add up to end-to-end P95.
Measure end-to-end distributions and correlated traces.
~~~

Illustrative budget breakdown for `POST /orders`:

| Component | Hypothetical budget |
| --- | ---: |
| Client → ALB round trip (network) | 80 ms |
| ALB ↔ app/queue | 30 ms |
| Business logic excluding DB | 50 ms |
| RDS transaction | 140 ms |
| Variance reserve | 100 ms |
| **Total design budget** | **400 ms** |

These are **illustrative target budgets**, not measurements or Alibaba Cloud SLAs. They **do not guarantee p95 = 400 ms**; measure full distributions and tail outliers.

### 15.2. Why Can Stronger Consistency Cost Latency?

When reads wait for replicas to catch up to a transaction/GTID, or writes await multi-node/multi-region acks:

- Extra **network round trips, log replay waits, disk flushes, or coordination** occur.
- Lagging replicas inflate **tail latency**, while timeouts/fallbacks shift load onto the primary.
- Under partitions, operations must **pause or time out** rather than return bad results.
- Retrying during slow periods amplifies load and worsens congestion.

Still, **consistency doesn't always slow every call**: a primary read close to the app can beat a congested read replica or complex proxy hop. Measure per topology and load.

### 15.3. p50, p95, p99, and the Trap of Averages

| Metric | Meaning | Why it matters |
| --- | --- | --- |
| p50 | 50% of requests finish within this bound | Typical experience |
| p95 | 95% of requests finish within this bound | Performance under load |
| p99 | 99% of requests finish within this bound | Tail latency, timeouts, rare stalls |
| Average | Arithmetic mean | Masks slow request cohorts |
| Error rate | Share of failed requests per definition | Timeouts often vanish from success latency |
| Timeout rate | Share exceeding deadlines | Reveals dependency stalls and retry pressure |

**Measure both successes and failures**: excluding timed-out requests from latency charts can make dashboards claim "latency improved" purely because slow calls failed.

## 16. SLOs, Error Budgets, and Business Consistency

### 16.1. Multi-Dimensional SLIs/SLOs

- **Availability SLI:** successful valid requests / total valid requests, carefully excluding client-side invalid input per definition.
- **Latency SLI:** share of requests under the latency target.
- **Freshness SLI:** share of reads meeting staleness bounds.
- **Correctness SLI:** share of transactions preserving invariants (zero overselling, zero double charges).
- **Recovery SLI:** share of failover/restore drills meeting RPO/RTO.

A service hitting **99.99% availability** yet routinely showing stale unpaid statuses after checkout still **fails user-experience SLOs** due to missing freshness/correctness SLIs.

### 16.2. Computing Error Budgets

Over a 30-day window (43,200 minutes) under a simple time-based availability SLO:

| SLO | Simple max allowed non-compliant minutes |
| --- | ---: |
| 99.9% | 43.2 min / 30 days |
| 99.95% | 21.6 min / 30 days |
| 99.99% | 4.32 min / 30 days |

This is a **time-percentage model**, not directly equivalent to request-based SLOs or vendor SLAs. Request-based SLOs count valid requests in the window. Burning error budget too fast signals slowing feature releases, prioritizing reliability fixes, or tightening change controls.

### 16.3. Data Staleness Budgets

Alongside error budgets, define freshness budgets:

~~~text
Catalog:
  99% of GETs return snapshots no older than 30 seconds.
Order details:
  99.99% of GETs immediately after a successful POST see the new order.
Stock reservation:
  100% of committed ops preserve available >= 0 in authoritative DB.
Analytics:
  95% of events reflect within 5 minutes.
~~~

These are **product-proposed objectives**, not built-in guarantees from RDS, PolarDB, OSS, or SMQ. A "100% correctness" target requires constraint testing and incident reconciliation—never assuming code is bug-free.

## 17. Cost Modeling: Don't Optimize Infrastructure Bills in Isolation

### 17.1. Direct and Indirect Costs

| Cost category | Drivers | Examples |
| --- | --- | --- |
| Compute | ECS/ACK nodes, PolarDB/RDS compute, gateways | Adding read replicas or cross-region clusters |
| Storage | DB/OSS snapshots, indexes, cache persistence | Extra copies or retained backups |
| Network | Cross-zone, cross-region, EIP/egress, replication | GDN/CRR, apps querying remote DBs |
| Managed services | ALB, Tair, SMQ, monitoring | Multi-layered cloud footprint |
| Operations | On-call, backup drills, conflict resolution | Active-active/multi-writer complexity |
| Business losses | Lost orders, overbooking, double charges, slow UX | Refunds, support load, brand damage |

**Total cost optimization** might pick eventual-consistency read replicas for catalog browsing paired with a guarded transactional primary for payments, rather than paying for global strong consistency everywhere.

### 17.2. Hypothetical Quantitative Comparison

An online store handles **8,000 req/s**: **7,600 catalog reads** and **400 transactional calls** (hypothetical). Options:

| Design | Benefit | Risk/cost |
| --- | --- | --- |
| Every read hits primary RDS | Simple freshness reasoning from one source | Overloads primary; costly DB upgrades and worse tail latency |
| Catalog from Tair/cache; orders on primary | Offloads reads while checkout keeps invariants | Cache staleness/invalidation; needs TTLs and telemetry |
| Read-only replicas for all GETs | Scales general reads | Newly created order GETs may read stale; needs routing/freshness rules |
| Multi-region GDN for all paths | Local reads across regions | Cross-region fees, write RTT, replication lag, harder DR |

Compare options using **per-endpoint QPS, hit ratios, revenue impact, p95/p99, replica lag, connection counts, and cost per successful order** rather than total aggregate RPS.

### 17.3. Simple Evaluation Formulas

~~~text
Total cost of ownership (TCO)
  ≈ compute + storage + managed services + network
    + observability + operations + expected failure loss

Expected failure loss
  ≈ probability of incident × business impact per incident

Cost per successful order
  = total relevant spend / number of completed valid orders
~~~

This is an **estimation framework**, not an Alibaba Cloud billing formula. Business incident costs are hard to pinpoint—use ranges and sensitivity analysis, and never let averages obscure rare, catastrophic double-charge or data-loss events.

## 18. Decision Matrix by Workload Type

| Workload | Consistency | Availability on dependency fault | Latency target | Cost priority |
| --- | --- | --- | --- | --- |
| Payments | Zero double charges, authoritative state, idempotent | Pause new charges; hold pending state | Accuracy outranks raw speed | Invest in guardrails and reconciliation |
| Stock deduction | Strong transactions/invariants | Reject if unverifiable | Optimize within region | Primary DB and proper indexes |
| GET new order | Read-your-writes | Fall back to primary / commit response | Below UX threshold | Avoid routing all reads to primary |
| Cart | Session/merge rules; eventual if business permits | Show prior state with reconciliation | Low | Cache/TTL; multi-device testing |
| Catalog | Eventual/TTL with explicit policy | Stale-while-revalidate, fallbacks | Very low | Cache/OSS/CDN |
| Product images | Strong OSS source, CDN cache policy | Serve from edge if valid | Very low | CDN + object storage |
| Analytics | Eventual, batch/window delays | Backlog tolerable | Never block checkout | SMQ/streams/warehouse |
| Multi-region reads | Bounded eventual; redirect when fresh needed | Local reads when source lags | Low RTT to local secondary | GDN/CRR per real demand |
| Audit/security events | Zero loss of critical events; idempotent processing | Backlog acceptable within retention | Async processing viable | Durable queues and monitoring |

This table is an **illustrative starting point**—adapt to legal rules, contracts, domain logic, regions, editions, and measured load.

## 19. Controlled Trade-Off Measurement

Never deliberately partition production networks. Compare designs in **dev/staging with synthetic data**.

### 19.1. Scenario A — Read-After-Write on RDS

1. Create a test table `consistency_lab` on an authorized test RDS with a primary key and monotonic `version` column.
2. Have a writer insert/update on primary, logging `commit_timestamp` and `version`.
3. Immediately issue **reads** through supported read-replica/proxy endpoints.
4. Record `observed_version` and read timings across available policies (eventual/session/primary).
5. Measure **stale-read rate**, observed staleness duration, and p50/p95/p99.
6. Compare primary load, replica load, and proxy settings.
7. Confirm zero schema or load impact on production data.

**Note:** clocks across hosts skew; use **monotonic clocks** for intra-process latency and monotonic versions/GTIDs to detect stale reads. Across hosts, synchronize clocks or use bounded relative checks.

### 19.2. Scenario B — Catalog Caching

1. Define `SKU-TEST-001` in test DB and update prices/versions on a controlled schedule.
2. Run cache-aside with hypothetical 5 s and 30 s TTLs.
3. Measure hit rate, freshness, GET p95, primary query load, and errors.
4. Add invalidation/version checks on writes; test stale readers repopulating cache.
5. Compare estimated total cost across QPS and cache footprint.

**Never alter real production product prices.** Checkout correctness still validates against the authoritative DB even when display caches tolerate staleness.

### 19.3. Scenario C — OSS CRR

1. Create two lab buckets in two regions **authorized for synthetic data**, enabling CRR under approved permissions/budgets.
2. Upload small objects with unique `version-id` or hashed content to source; log PUT completion time.
3. Gently poll (without spamming) destination until new versions appear; record observed delay.
4. Repeat across sample object sizes within lab cost bounds; inspect errors, metadata, and replication status.
5. Compare source-readable vs. destination-readable times rather than assuming one fast run means "always syncs under N seconds."
6. Tear down buckets/CRR cleanly, checking versioning/retention to stop leftover charges.

### 19.4. Scenario D — Queues and Idempotency

1. Create a test message carrying stable business key `ORDER-LAB-01/CAPTURE`.
2. Simulate duplicate sends/deliveries using test fixtures—**never trigger real payments**.
3. Have the consumer persist the key under a UNIQUE constraint or equivalent durable store.
4. Invoke the consumer twice; verify **only one business effect** runs.
5. Measure queue age, retry counts, handler latency, and completion delay.

### 19.5. Scenario E — Failure Modes

Conduct **tabletops** or authorized fault injections in dev/test for:

- High read-replica lag.
- Primary unreachable.
- Stale cache or Tair unavailable.
- SMQ redelivery and consumer restarts.
- Rising cross-region RTT.
- Single AZ loss with ALB shifting to healthy backends.
- Application rollback after a newer version already wrote data.

Record per scenario: **did business invariants hold?** and **did users receive accurate, timely statuses?**—never merely whether processes restarted.

## 20. Operational Metrics and Dashboards

### 20.1. Four Signal Groups

| Group | Suggested metrics | Sources |
| --- | --- | --- |
| **Correctness/freshness** | Stale read %, read age, duplicate effects, oversell events, ordering violations | App instrumentation, DB/tests |
| **Availability** | Per-endpoint success rates, timeouts, health checks, queue availability | ALB, app, CloudMonitor, ARMS |
| **Latency** | End-to-end p50/p95/p99, DB/query times, queueing, replication catch-up | ARMS APM, RDS/PolarDB metrics |
| **Cost/capacity** | CPU/IOPS, replica counts, cache hits, cross-region transfer, storage, queue requests | Billing, CloudMonitor, OSS/ACR/Tair/RDS |

Organize dashboards **by critical path**:

- **Order checkout:** `orders_created`, invariant violations, p99, unknown-payment counts.
- **Read freshness:** `replica_stale_reads_total`, `read_after_write_violation_total`, `replica_lag_seconds`.
- **Caching:** hit ratio, key evictions, `stale_served_total`, refresh errors.
- **Async:** `outbox_oldest_age_seconds`, queue backlog age, retries, DLQ depth.
- **Regions:** cross-region RTT, sync lag, primary read fallback rate, failover state.
- **Cost:** per-component spend and delta after enabling replicas/HA.

Metric names above are **suggested custom metrics**, not pre-built Alibaba Cloud names. Guard label cardinality so order IDs aren't turned into expensive Prometheus labels.

### 20.2. Impact-Based Alerting Without Noise

| Severity | Illustrative condition | Action |
| --- | --- | --- |
| Critical | Confirmed oversell or duplicate charge | Block risky path; open business incident |
| Critical | Checkout success rate below SLO sustainably | Page on-call + DB/app owners |
| Warning | Replica lag causes impactful stale reads | Adjust routing/fallbacks; check I/O |
| Warning | p99 jumps after enabling global/session consistency | Inspect replica waits and primary load |
| Warning | Outbox backlog age breaches business threshold | Inspect workers/queues/DB |
| Operational | CloudMonitor/ARMS telemetry gaps | Fix instrumentation; never mistake gaps for health |
| FinOps | Cross-region spend spikes abnormally | Audit GDN, CRR, routing, and retention |

Thresholds derive from **your organization's SLOs and baselines**, not Alibaba Cloud defaults.

## 21. ADR: Documenting Architecture Decisions for Maintainability

Concise, evidence-backed Architecture Decision Record:

~~~yaml
# Decision document template; NOT Alibaba Cloud service config.
id: "ADR-SHOP-010"
title: "RDS read consistency for order details"
status: "proposed"
date: "2026-11-29"
context:
  application: "shop-api"
  users: "Southeast Asia region"
  critical_paths:
    - "POST /orders"
    - "GET /orders/{id}"
constraints:
  checkout_invariant: "Zero overselling and zero duplicate charges"
  read_your_writes: "Must observe newly committed orders immediately"
  latency_slo: "p95 GET < 300 ms (hypothetical target)"
  availability_slo: "99.95% over defined window"
options:
  - "All reads from primary"
  - "Read-only replicas for GETs; primary for critical reads"
  - "Proxy session consistency per engine/edition"
decision: "Read-only for catalog; primary/session for newly created order GETs"
consequences:
  benefits:
    - "Offloads catalog read traffic from primary"
  costs:
    - "Replica + networking + operational observability"
  risks:
    - "Misrouted queries serve stale orders"
verification:
  - "Read-after-write integration tests"
  - "Per-path p95/p99 and replica lag tracking"
  - "Stale-read rate <= team-approved bound"
fallback: "Route critical reads back to primary where needed"
owner: "commerce-platform"
review_trigger: "Changes to engine/proxy/region or workload"
~~~

**All SLO numbers in this ADR are illustrative.** Production rollouts need **baselines, measurements, and named owners**. Revisit trade-off decisions whenever load grows, regions expand, products change, or data rules shift.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "CAP always forces picking two of three" | Misjudges unpartitioned behavior | Separate partition rules; add PACELC |
| Slapping one CP/AP label onto a whole cloud service | Ignores per-endpoint and per-mode differences | Analyze per access path and mode |
| Equating ACID transactions with strong read replicas | Newly placed orders appear missing | Enforce read-your-writes or primary reads |
| Routing every read through read/write splitting | Stale order detail views | Classify critical reads and track lag |
| Treating caches as authoritative inventory | Overselling | Conditional DB transactions |
| Assuming strong OSS source = strong CRR destination | Newly uploaded files missing in Region B | Track replication state |
| Assuming strong OSS source = fresh CDN edges | Customers see old prices/images | Manage TTLs, versioned keys, invalidations |
| Treating at-least-once queues as exactly-once | Duplicate charges or emails | Idempotency + outbox + unique constraints |
| Retrying timed-out payments indefinitely | Duplicate transactions | `UNKNOWN` state + reconciliation |
| "Multi-AZ equals cross-region DR" | Regional outage still downs service | Map failure domains, RPO/RTO, drill |
| Enabling global consistency on every endpoint | Higher latency and primary overload | Match consistency level to each endpoint |
| Tracking only p50 latency | Misses p99 stalls and timeouts | Monitor tail latency and error rates |
| Judging availability solely by HTTP 200 | Corrupt data under a green dashboard | Measure business correctness/freshness SLIs |
| Dual-region sync without fencing | Split-brain and conflicts | Enforce ownership/leadership and reconciliation |
| Using `sleep(100ms)` to wait for replicas | No freshness guarantee | GTID/version-aware waits or primary reads |
| Enabling CRR/GDN without checking residency | Budget overruns or compliance breaches | Verify regions, fees, and data flows |
| Skipping failover drills | Unproven paper RTO/RPO | Run restore/failover drills with evidence |

## 23. Self-Check Questions

1. Why cannot **CAP** be simplified to "every system picks two of C/A/P" at all times?
2. Is **Consistency** in CAP identical to **ACID consistency** in RDS transactions?
3. What trade-off does **PACELC** add when there is no network partition?
4. Why can `GET /orders/{id}` right after `POST /orders` return 404 when hitting a read replica?
5. How do **session consistency** and **eventual consistency** differ from a single user's perspective?
6. Why should you not use a fixed `sleep(500ms)` to guarantee read-after-write?
7. In RDS MySQL, when should you favor primary reads or stricter proxy consistency?
8. OSS guarantees immediate reads after a PUT at the source; does that guarantee the object exists in a CRR destination bucket?
9. Why do local GDN reads lower latency in a remote region while writes still pay cross-region RTT?
10. Tair cache shows 1 unit left and two shoppers check out together. What constraint must the authoritative store enforce?
11. Why do **at-least-once** queues demand idempotent consumers and stable business keys?
12. Which gap between DB and message queue does a transactional outbox close?
13. Why can an API returning continuous 200s still breach reliability SLOs?
14. Two services both report 99.9% uptime. Can you tell which serves checkout better without checking correctness and latency?
15. How do p95, p99, and averages behave differently during timeouts?
16. What distinct failure modes do CRR, HA replicas, and backups address?
17. Which costs rise when adding read replicas, GDN, CRR, and observability?
18. When should you fall back to stale catalogs instead of returning 503, and when is that unacceptable?
19. What risks arise when increasing availability by letting two regions accept writes simultaneously?
20. Which measurements belong in an ADR proposing offloading reads from primary to read-only replicas?

**Answer hints:** (1) Trade-offs bite during partitions rather than being fixed forever. (2) Different semantics. (3) Latency vs. consistency. (4) Replica lag. (5) Session guarantees reading your session's writes per contract; eventual may lag. (6) Lag varies dynamically. (7) Critical/read-after-write paths. (8) No, CRR is async. (9) Writes travel to primary. (10) Transactions/atomic conditional updates. (11) Messages can redeliver. (12) DB commits then app crashes before publish. (13) 200s with wrong data. (14) No. (15) Tail exposes stalls; timeouts must be counted. (16) Distinct failure domains. (17) Compute/network/storage/ops. (18) Bounded-stale catalogs yes, payments no. (19) Split-brain/conflicts. (20) Freshness, p95/p99, success rates, lag, costs, invariants.

## 24. Practice Exercise: Choosing Trade-Offs for an Alibaba Cloud Store

**Context:** A Spring Boot store serves 2,000 req/s at peak (hypothetical): ~90% catalog reads, ~7% cart/order reads, and ~3% writes. Primary RDS is saturated by read QPS while remote users experience high p99 latency.

**Part A — Classify:**

1. List 8 APIs: catalog browse, images, stock view, create order, payment, view new order, order history, analytics dashboard.
2. For each API document **read/write**, critical invariants, max staleness, error behavior, and SLO.
3. Separate **business correctness SLIs** from availability/latency SLIs.

**Part B — Design:**

1. Diagram ALB → ECS/ACK → RDS primary/read-only → Tair → OSS and queues.
2. Decide which endpoints read replicas/caches vs. primary/session consistency.
3. Design read-after-write handling and conditional stock deduction.
4. If using OSS CRR across regions, specify how to detect replication completion.
5. For SMQ-backed emails, specify idempotency and outbox design.
6. Specify behavior when primary fails, cache fails, SMQ lags, or cross-region links partition.

**Part C — Measure and Verify:**

1. Using synthetic data, measure p50/p95/p99, stale-read %, replica lag, QPS, and timeouts.
2. Compare 5 s vs. 30 s cache TTLs on freshness and RDS QPS.
3. Test 20 concurrent order writes on synthetic stock to verify zero overselling.
4. Deliver a test message twice to confirm only one business effect executes.
5. Run a tabletop simulation where read replicas lag 10 s and Region B misses recent writes (never break production).
6. Estimate added spend for replicas, caches, cross-region traffic, and monitoring vs. business incident costs.

**Part D — Report:**

| Evidence | What to present |
| --- | --- |
| Architecture diagram | Primary, replicas, cache, queue, OSS/CRR, regions |
| Decision matrix | Per-endpoint consistency/availability/latency/cost |
| Measurements | p95/p99, success, stale rate, lag, QPS |
| Correctness | Zero overselling, zero duplicate charges/effects |
| Failure behavior | Fallbacks, timeouts, retries, idempotency |
| Costs | Compute, storage, network, monitoring, ops |
| ADR | Decision, rationale, alternatives, and limitations |
| Recovery | Failover/rollback plan, RPO/RTO evidence |

**Pass criteria:** learner justifies **not using one uniform consistency level everywhere**, protects critical write paths, quantifies cache/replica latency or cost benefits with measurements, and clearly defines when to fail cleanly rather than serve wrong data.

## 25. Official References

Sources below were checked against the **Alibaba Cloud Documentation Center** as updated in 2026. **Product names, limits, versions, regions, editions, and pricing** change over time; verify during actual configuration.

1. [ApsaraDB RDS — Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) — eventual/session/global consistency on MySQL proxies.
2. [ApsaraDB RDS — Read/write splitting and read-only instances](https://www.alibabacloud.com/help/en/rds/support/does-apsaradb-for-rds-support-read-only-instances-and-read-or-write-splitting) — distinguishing standbys from read-only instances.
3. [ApsaraDB RDS — Causes and solutions for replica lag](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-my-read-only-apsaradb-rds-for-mysql-instance-synchronizes-data-from-its-primary-instance-at-a-latency) — replication delay causes and metrics.
4. [ApsaraDB RDS — Force queries to the primary](https://www.alibabacloud.com/help/en/rds/support/how-do-i-ensure-the-timeliness-of-reading-data-on-an-apsaradb-rds-for-mysql-instance-when-the-read-or-write-splitting-feature-is-enabled) — using MySQL hints for fresh reads.
5. [PolarDB for MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) — consistency vs. latency trade-offs.
6. [PolarDB for MySQL — Global Database Network](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/global-database-network) — cross-region reads and asynchronous sync.
7. [OSS — What is OSS?](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss) — atomicity and strong consistency of object operations.
8. [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — cross-bucket eventual consistency and CRR limits.
9. [OSS — Cross-region replication within an account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — rule prerequisites, replication progress, and cost impacts.
10. [Tablestore — SQL mapping DDL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/ddl-statements) — `consistency=strong/eventual` and search index behavior.
11. [Tair (Redis OSS-compatible) — Replication consistency](https://www.alibabacloud.com/help/en/redis/support/do-a-replica-node-and-the-corresponding-master-node-receive-data-and-perform-updates-simultaneously) — asynchronous replication and stale reads.
12. [Tair — Change synchronization mode](https://www.alibabacloud.com/help/en/redis/user-guide/modify-the-synchronization-mode-of-a-persistent-memory-optimized-instance) — semi-sync, latency, and degradation.
13. [Simple Message Queue — Consumption idempotence](https://www.alibabacloud.com/help/en/mns/use-cases/consumption-idempotent) — at-least-once delivery and deduplication design.
14. [Simple Message Queue — Prevent loss or duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time) — visibility timeouts and delete/ack mechanics.
15. [Application Load Balancer — What is ALB?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb) — availability zones and traffic distribution.
16. [Cloud Monitor 2.0 — Alert rules](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/alert-rules-cms-2-0) — service and application alerts.
17. [Cloud Monitor — Cloud service monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloud-service-monitoring) — per-service metrics monitoring.

Further foundational reading: **CAP/linearizability**, **PACELC**, **transaction isolation**, **distributed sagas**, **idempotency**, and **SRE SLI/SLO**. These provide analytical frameworks, **never replacing version-specific technical docs and service SLAs**.

---

**Remember:** reliability design does not try to maximize **strong consistency, absolute availability, lowest latency, and minimum cost** simultaneously on every request. Start from **business invariants**, pick **appropriate consistency and degradation levels** per read/write path, **measure p95/p99 and freshness**, **drill faults and failovers**, and weigh **total cost against business risk** before committing.
