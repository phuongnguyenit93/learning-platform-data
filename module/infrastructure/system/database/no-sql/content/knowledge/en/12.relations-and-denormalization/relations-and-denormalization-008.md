# Consistency Between Business Copies and Bounded Staleness

In NoSQL applications, a single business fact often appears in multiple places. Product details may be stored in a **Product Store**, copied to a **Search Index** for keyword queries, cached in a **cache** for fast display, placed into a **shopping cart**, and written into an **order** when the customer confirms purchase. A product price change can therefore become visible in different copies at **different times**.

This is a natural consequence of **relationships and denormalization**: instead of forcing every read to hit multiple stores and combine data at request time, the system maintains **business copies** optimized for each read path. Duplication enables fast reads and load distribution, yet introduces a new responsibility: knowing **which copy is authoritative, which copies may be stale, how stale at most, how they synchronize, and what happens when limits are breached**.

**Consistency between business copies** does not mean every copy must hold the exact same value at every instant. Some copies must reflect the latest state, while others intentionally preserve **immutable historical snapshots**. Good design starts from the **business semantics of each copy**, and only then selects synchronization techniques.

> Running example: a store has product **P-42**, named "Work Desk", currently priced at 1,500,000 VND. The seller updates the price to 1,390,000 VND. The admin page needs to see it immediately, search may lag briefly, and checkout must determine price under the system's price-locking policy. Lag thresholds in this lesson are **illustrative assumptions**, not guarantees of MongoDB, Redis, Elasticsearch/OpenSearch, Cassandra, or any specific product.

## 1. First: What Is a "Business Copy"?

A business copy is data describing the same entity or fact, stored in a different location or shape to serve a specific purpose. It can live in the same database, another collection, a cache, a search index, or an independent service.

| Stored Copy | Example | Purpose | Must Auto-Update When Source Changes? |
| --- | --- | --- | --- |
| **Authoritative source (source of truth)** | Product Store holding current price | Determines the valid state for business logic | Updated via authoritative write paths |
| **Derived read view (read model / projection)** | Product list by category | Reads via optimized queries | Yes, per freshness contract |
| **Search index** | Search document for name, tags, price | Keyword search, filtering, ranking | Yes, typically asynchronous |
| **Cache** | `product:P-42` in Redis | Reduces latency and source load | Invalidated/refreshed or expires via TTL |
| **Business snapshot** | Locked name, price, tax in order line | Preserves proof of historical transaction | **No**, does not follow live catalog changes |
| **Analytics copy** | Revenue by day/region | Reporting, aggregation | Can lag per batch/stream schedule |
| **Operational database replica** | Replica serving availability/reads | Improves durability and availability | Managed by engine replication |

**Key distinction:** derived read views, caches, and order snapshots are not the same thing. If a seller edits a product name, the search index should update; however, **the product name recorded on a confirmed order generally must stay unchanged**, because it is evidence of what the customer bought at transaction time.

### 1.1. Same Field, Two Different Contracts

~~~json
{
  "productId": "P-42",
  "name": "Work Desk",
  "priceMinor": 1390000,
  "currency": "VND",
  "version": 18
}
~~~

This is **current product state**, e.g., after a price change.

~~~json
{
  "orderId": "O-903",
  "lines": [
    {
      "productId": "P-42",
      "productNameSnapshot": "Work Desk",
      "unitPriceMinorSnapshot": 1500000,
      "quantity": 1
    }
  ],
  "confirmedAt": "2026-11-13T10:00:00Z"
}
~~~

This is **the locked snapshot of yesterday's order**. The 1,500,000 VND price is **not wrong** simply because the Product Store now shows 1,390,000 VND. The right rule is: snapshot data matches **the confirmed transaction**, not necessarily current state.

Thus, the first question when two records differ is not "why aren't they identical?", but rather **"do these two records represent the same point in time and the same fact that ought to agree?"**.

## 2. Defining Data Ownership and Update Paths

Each type of fact should have one place with **final decision-making authority**. Other systems may hold derived copies, yet must not arbitrarily modify them and treat them as primary truth.

Example ownership matrix:

| Business Fact | Authoritative Source | Read Copies | Action When Exact Decision Is Needed |
| --- | --- | --- | --- |
| Current product price | Product Store | Search, cache, listings | Read/verify price in checkout flow |
| Allocatable inventory | Inventory Service/Store | Detail page, "in stock" badge | Conditional stock reservation in Inventory |
| Payment status | Payment Service / ledger | Order summary, dashboard | Reconcile payment reference at source |
| Current customer display name | Customer Profile | CRM search, autocomplete | Use source profile when latest info is required |
| Confirmed shipping address | Order snapshot | Order history page | Preserve snapshot per order state & edit workflow |
| Active access permissions | Auth / Permission Store | Permission cache if policy allows | Check revocation mechanism / authoritative store |

**Data ownership** does not mean every copy must call the source on every read. Know which flows tolerate stale data and which must verify at the source.

### 2.1. Specify Synchronization Direction Explicitly

A common data-flow model:

~~~mermaid
flowchart LR
    W["Product update command"] --> S[("Product Store\nPrimary source")]
    S --> O[("Outbox / Change stream")]
    O --> C["Consumer / Projector"]
    C --> I[("Search index")]
    C --> R[("Product listing read model")]
    C --> K[("Cache invalidation / refresh")]
    Q["Checkout"] --> S
    H["Order history"] --> N[("Order snapshot\nImmutable per transaction")]
~~~

This flow shows **one authoritative source** and multiple derived copies. If the application lets Search Service, Product Service, and Cart Service **independently edit the current price and sync bidirectionally**, the system faces a far harder multi-source conflict problem.

Whenever possible, specify:

- **Who may write which field?**
- **Which event signifies that a change has committed?**
- **Which copies must receive the event and how do they update?**
- **If a copy lags or fails, who detects and repairs it?**
- **When two conflicting versions appear, which rule decides the winner?**

## 3. Three Consistency Levels to Distinguish

### 3.1. Consistent Reads at the Source

For operations requiring exact truth at decision time, the application uses the authoritative read/write path with appropriate consistency guarantees. For instance, deducting one unit from stock requires an **atomic conditional update** or equivalent at the decision point—never deciding from a stock count in a search index.

This does not imply every NoSQL database is linearizable by default. Correctness depends on the product, atomic boundary (single item/document vs. multiple items), consistency settings, transactions, and how the application guards against stale state.

### 3.2. Eventual Consistency Among Derived Copies

For asynchronously updated copies:

~~~text
10:00:00.000  Product Store commits version 18
10:00:00.050  Outbox event delivered to message broker
10:00:00.300  Search projector receives event
10:00:00.700  Index contains version 18
10:00:00.900  Search queries begin seeing version 18
~~~

For a window after commit, Product Store and Search Index can disagree. When the pipeline is healthy, copies gradually **converge** to the new state.

However, **eventual consistency alone provides no time bound**. A consumer stopped for 3 hours will still "eventually" update after restarting, while the product experience has already failed expectations.

### 3.3. Bounded Staleness and Lag Budgets

A **staleness bound / freshness budget** is the maximum allowed or target time between source state and the state of a copy served for reads.

Example contract:

> After a product change commits at the source, at least 99.9% of valid changes must become visible on the search path within 5 seconds, measured when search queries return the new version. If the pipeline breaches the threshold, it must alert and activate appropriate fallback/degradation behavior.

That is a **statistical freshness SLO**, **not a hard guarantee that no record is ever older than 5 seconds**. If a read path must strictly never serve data older than a bound, the system needs a way to **verify freshness at read time** and deterministic behavior when unable to meet it (wait, read source, degrade functionality, or fail).

| Contract | Meaning | Example Use Case |
| --- | --- | --- |
| **Strong / linearizable at decision point** | Operations follow a defined order and atomic scope | Stock reservation, authorization grants, payments |
| **Read-your-writes** | A writer immediately sees their own committed changes | Seller updates price then refreshes admin page |
| **Monotonic reads** | A read session never regresses to a version older than previously seen | User requests routed across replicas/search nodes |
| **Eventual consistency** | Copies converge over time if sync keeps working | Search and reporting |
| **Percentile freshness SLO** | A target share of changes meets visibility lag | 99.9% indexed within 5 seconds |
| **Hard freshness bound on read** | Never serve copies staler than threshold; requires check/fallback | Risk data or strictly bounded prices |
| **Fixed snapshot** | Values reflect a locked historical moment | Order lines, invoices |

**Do not apply a single "consistent" label to all read paths.** A listing page may display 5-second-stale search data, while the "Place Order" button must re-verify price and stock via dedicated correctness mechanisms.

## 4. Building a "Staleness Budget" per Field and Operation

A single copy may contain fields with different sensitivities. Never apply one blanket TTL or SLO to everything.

| Data / Usage Path | Illustrative Lag | Behavior if Exceeded | Reason |
| --- | --- | --- | --- |
| Product name/description in search | 30 seconds at p99 | Alert, read details from source if needed | Usually low immediate harm |
| Price shown on listing | 5 seconds at p99 | Show "price subject to change", verify at checkout | UX needs near-fresh info, but never lock price from cache |
| "In stock" count on listing | 5 seconds at p99 | Display estimate, decide reservation in Inventory | Prevent overselling |
| Locked price inside an order | Per confirmation action | Fail/re-read if state mismatches | Financial accountability |
| Access permission revocation | Per security policy; may need immediate effect | Deny or query authoritative store | Stale data may grant unauthorized access |
| Hourly revenue report | 5 minutes | Stamp "updated as of ...", run reconciliation | Not an instant transactional path |
| Finalized order snapshot | Does not auto-sync with Catalog | Never alter historical price on Catalog updates | Preserve facts of past transaction |

The **5 seconds / 30 seconds / 5 minutes** marks are **examples**, not universal thresholds. Real targets depend on business impact, user SLOs, infrastructure constraints, and observability.

### 4.1. Time Lag Differs From Value Drift

Suppose the source price drops from 1,500,000 to 1,390,000 VND, and search lags by 2 seconds. There are **two distinct quantities**:

- **Time lag:** search receives the change 2 seconds later.
- **Value drift:** 110,000 VND difference during those 2 seconds.

A copy lagging "only 2 seconds" can still cause major damage if it involves inventory or access revocation. Conversely, a 5-minute-old summary report can be fine when users clearly see its last-updated timestamp.

Evaluate time lag alongside **the criticality of the fact**, never in isolation.

### 4.2. Averages Do Not Protect Tail Latency

Suppose 999 updates hit search within 200 ms, while one update takes 10 minutes. The average looks tiny, yet **one product displays an old price for 10 minutes**.

Monitor:

- p50, p95, **p99/p99.9** of visibility latency.
- **Age of the oldest unapplied change**, not just average latency.
- Share of changes exceeding 5s, 30s, 1 minute.
- Count of copies lagging behind source version in audit samples.
- Rates of **missing events, processing errors, retries, dead-letter messages**, and backlog.

Never compute latency solely over completed updates while ignoring events **stuck indefinitely**: that produces falsely optimistic metrics.

## 5. Defining Exactly Which Latency to Measure

Notation:

- **t_commit:** when the change commits at the authoritative source.
- **t_publish:** when the change message leaves the source emission mechanism.
- **t_consume:** when the projector receives the message.
- **t_apply:** when the derived store writes the new state.
- **t_visible:** when **the actual read query path** can return the new version.

With reliable measurement points:

\[
L_{\text{end-to-end}}=t_{\text{visible}}-t_{\text{commit}}
\]

Which decomposes into:

\[
L_{\text{end-to-end}} =
(t_{\text{publish}}-t_{\text{commit}})
+(t_{\text{consume}}-t_{\text{publish}})
+(t_{\text{apply}}-t_{\text{consume}})
+(t_{\text{visible}}-t_{\text{apply}})
\]

This breakdown supports targeted observability. It is especially useful for search indexes because **a projector reporting "write succeeded" does not mean search queries see it immediately**, depending on refresh/indexing semantics. For caches, invalidating an old entry and new requests observing the new value can also happen at different instants.

### 5.1. Do Not Confuse Event Time With Commit Time

An event might be created on a device at 09:00 and reach the server at 09:30. Using the device's **`eventTime`** to measure "source → search sync lag" mixes 30 minutes of **late client delivery** into search projector latency.

Distinguish clearly:

| Timestamp | Where Generated | Used For |
| --- | --- | --- |
| `eventTime` | Business source / device | Event-time ordering |
| `serverAcceptedAt` | Server accepting request | Tracking ingestion time |
| `committedAt` | Authoritative store or tx metadata | Starting post-commit lag clock |
| `publishedAt` | Outbox / CDC / broker | Measuring emission delay |
| `appliedAt` | Consumer / projection | Measuring processing progress |
| `visibleAt` | Probed on actual read query path | Measuring real user visibility |

If timestamps are recorded across **multiple machines with clock skew**, differences between two clocks may lack precision to prove tens-of-milliseconds targets. Synchronize clocks, monitor skew, measure from a single clock where possible, or measure using **sequences/versions and active probes** rather than trusting raw wall-clock diffs across nodes.

### 5.2. Time Lag vs. Record/Version Lag

Two common metrics:

~~~text
Source version product P-42 = 18
Search version product P-42 = 16
=> Search lags by 2 versions for this product.

Source stream checkpoint = 12,000
Consumer checkpoint = 11,800
=> Consumer has 200 pending changes on that stream.
~~~

**Version lag** or **checkpoint lag** reveals missing updates, yet **does not automatically translate into "3 seconds behind"**: 200 events could span 20 ms or 20 minutes. Conversely, an idle stream with zero new events can show a "caught up" checkpoint even if query visibility has not been verified.

To measure real freshness, combine **oldest unapplied event age, offset/checkpoint lag, synthetic probes, and version reconciliation**.

## 6. Why Direct Dual Writes Easily Lose Consistency

A deceptively simple pattern:

~~~text
API updateProduct():
  1. Update Product Store
  2. Update Search Index
  3. Delete cache
  4. Return success
~~~

However, the application can crash after step 1 and before step 2. The Product Store has committed while search was never updated.

~~~text
T0  Product Store: P-42 price=1,390,000, version=18 (COMMITTED)
T1  API process crashes
T2  Search Index: P-42 price=1,500,000, version=17
T3  No reliable record exists showing sync is needed
~~~

Reversing the order to write search before source does not fix it either: search could display a price never committed by the source. Blind retries can emit duplicate events or apply updates out of order.

### 6.1. Transactional Outbox

A common solution **writes the source change and an outbox record inside the same atomic transaction** at the authoritative store, when the engine and storage boundaries support it.

~~~mermaid
sequenceDiagram
    participant API as Product API
    participant DB as Product DB
    participant Relay as Outbox relay
    participant Bus as Event bus
    participant Projection as Search projector
    participant Search as Search index
    API->>DB: Begin transaction
    API->>DB: Update product version=18
    API->>DB: Insert outbox event ProductUpdated v18
    API->>DB: Commit both
    DB-->>API: Commit success
    Relay->>DB: Read pending outbox
    Relay->>Bus: Publish event
    Bus->>Projection: Deliver event (may repeat)
    Projection->>Search: Apply only permitted version
    Projection-->>Bus: Ack after durable apply
~~~

The strength is **never losing sync intent even if the API process crashes right after commit**. The relay can restart and keep reading the outbox.

Gaps still exist:

- The relay may publish successfully and crash **before marking the outbox sent** → event published again.
- The consumer may write to the index and crash **before ACKing** → event redelivered.
- The search index may suffer transient errors or refresh lag.

Therefore, an outbox is paired with **at-least-once delivery, idempotent processing, retries, lag monitoring, and reconciliation**. An outbox **does not create an ACID transaction spanning Product DB, broker, and search index**.

### 6.2. Change Data Capture (CDC)

Another option is **CDC**: reading the source store's change log and turning changes into events for consumers.

Pros:

- Reduces risk of application code forgetting to emit an event after commit.
- Captures all source-write changes observed by CDC.
- Provides resumable log offsets/cursors.

Still verify:

- Does the log carry sufficient business semantics or only changed fields?
- Can consumers reconstruct exact final state?
- How are schema changes, deletes, transaction boundaries, and late events represented?
- Is change-log retention long enough if a consumer goes down for days?
- Does CDC guarantee ordering **per aggregate/key**; if not, how do consumers handle reordering?

**Outbox and CDC can be combined**: the outbox writes domain events inside the transaction, and CDC streams those outbox records. This is a popular architecture that still requires deduplication and recovery.

## 7. Data Versioning Is the Foundation of Convergence

Sending new values without a **version** lets out-of-order events overwrite valid newer state with stale state.

Example:

~~~text
Product P-42:
  version 16: price = 1,590,000
  version 17: price = 1,500,000
  version 18: price = 1,390,000

Consumer receives:
  ProductUpdated(version=18)
  ProductUpdated(version=17)   ← arrives late
~~~

If the consumer blindly writes in **arrival order**, search ends at **1,500,000**, even though the source is at version 18.

### 7.1. Event Schema With Identity and Version

~~~json
{
  "eventId": "evt-8f9d",
  "eventType": "ProductUpdated",
  "schemaVersion": 2,
  "aggregateType": "Product",
  "aggregateId": "P-42",
  "aggregateVersion": 18,
  "committedAt": "2026-11-14T10:00:00Z",
  "payload": {
    "productId": "P-42",
    "name": "Work Desk",
    "priceMinor": 1390000,
    "currency": "VND",
    "active": true
  }
}
~~~

Each field serves a distinct role:

- **`eventId`:** message ID for detecting duplicate processing.
- **`aggregateId`:** identifies the business entity to update.
- **`aggregateVersion`:** monotonically increasing version **scoped to that entity**, issued by an authoritative source.
- **`schemaVersion`:** payload contract version, not the product's state version.
- **`committedAt`:** supports sync-latency observability when clocks are reliable.
- **`payload`:** full state or delta to apply, with clearly defined semantics.

**Never use device timestamps or consumer arrival times to decide which version is newer** when the source provides a reliable sequence/version.

### 7.2. Full-State Events

If the event is a **full-state snapshot** (all fields needed by the read model are in `payload`), the consumer rule is:

~~~text
applyFullState(event):
    current = projection.get(event.aggregateId)

    if current exists and event.version <= current.version:
        return ALREADY_APPLIED_OR_STALE

    atomicUpsertIfNewer(
        key = event.aggregateId,
        newVersion = event.version,
        newState = event.payload
    )
~~~

The **`atomicUpsertIfNewer`** guard must execute atomically or with proper conflict handling. Never just read the version and write unconditionally: two consumers can read the same old version and write out of order.

With full-state events, intermediate version 17 can sometimes be skipped to apply 18 directly, because 18 holds all required fields. However, if the read model triggers side effects like sending emails, counting per-event stats, or per-event business rules, **skipping intermediate versions can be wrong**.

### 7.3. Relative-Change (Delta) Events

Suppose an event only says:

~~~json
{
  "aggregateId": "inventory:SKU-8",
  "aggregateVersion": 18,
  "quantityDelta": -1
}
~~~

If the consumer is at version 16 and receives version 18, **it cannot blindly apply -1 and jump to version 18** if missing version 17 held a -2 change. Doing so drops an update and breaks invariants.

For delta events, you must:

1. Track the expected next version/sequence per aggregate.
2. Apply only the **immediately consecutive** version when step-by-step semantics require it.
3. Buffer early events, or request replay / reload a source snapshot upon detecting a gap.
4. Deduplicate applied events; ACK only after state and checkpoints are durably persisted.

**A higher version is not always immediately applicable**; it depends on whether the payload is **full state** or **a sequential delta requiring all prior steps**.

### 7.4. Per-Aggregate Versions Are Not a Global Order

Version 18 of P-42 does not tell you whether it happened before or after version 7 of P-91. If a report requires global cross-entity ordering, use log offsets/sequences or an appropriate protocol for the event source and requirement—never compare unrelated `aggregateVersion`s.

In systems where multiple sources can modify the same entity, **a single counter per service** also cannot resolve conflicts. Designate one authoritative owner or adopt specialized merge/coordination semantics (version vectors, CRDTs, etc.) explicitly.

## 8. Deleting Data and Preventing "Resurrection" of Old Records

Deletions are where sync bugs surface most visibly.

~~~text
10:00  ProductUpdated version 17
10:01  ProductDeleted version 18
10:02  Search applies Delete v18; product disappears
10:03  ProductUpdated v17 is retried and arrives late
~~~

If the consumer sees no document in the index and **re-inserts from v17**, the deleted product **resurrects** despite being deleted at the source.

One solution is keeping a **tombstone or deleted-version metadata**:

~~~text
Projection state:
    productId: P-42
    version: 18
    deleted: true

When event v17 arrives:
    v17 <= stored v18 → ignore
~~~

In some search engines or caches, physical deletion erases the version metadata needed for comparison. Plan **tombstone/sequence protection**—such as storing separate metadata, using engine-supported external versioning, or routing through an authoritative projection store.

**Tombstone TTLs are dangerous if replay windows are ignored**: expiring a tombstone while stale events can still be replayed reopens the door to resurrection.

### 8.1. Account and Personal Data Deletion

A user deletion request may need to propagate to:

- Profile source.
- Search indexes and caches.
- Read models of other services.
- Analytics/log systems if personal data is present.
- Snapshots, archives, and backups under applicable policy.

Sync lag **must never justify continuing to grant access** once permissions are revoked under a policy requiring immediate effect. Security-critical paths may need to query the authoritative store or use a token/permission mechanism with an explicit revocation contract.

"Search returned zero results" **does not prove data was deleted from every copy**. Maintain retention workflows, deletion tracking, and reconciliation aligned with legal and business obligations.

## 9. Caches and Races: Copies Can Become Stale After Already Being Fresh

Even with write-time invalidation, **cache-aside** has a classic race condition:

~~~text
T1  Reader A: cache miss; starts reading Product Store version 17
T2  Writer B: commits Product Store version 18
T3  Writer B: deletes cache for P-42
T4  Reader A: finishes reading stale version 17
T5  Reader A: writes version 17 into cache with 5-minute TTL
T6  Reader C: reads stale version 17 from cache
~~~

At T3 the cache was invalidated, yet at T5 **Reader A refills stale data**. This is a race between **cache fill and invalidation**; setting a short TTL alone does not cure the root cause.

Techniques to consider:

- **Versioned cache entries:** store version alongside value, allowing updates only for higher versions if infrastructure supports reliable conditional writes.
- **Check version on fill:** compare against an invalidation/generation marker; must execute atomically to avoid opening another race.
- **Versioned keys:** e.g., `product:P-42:v18`; requires a reliable way to learn the current version and clean up old keys.
- **Post-commit invalidation** via durable events with retries and monitoring; still account for in-flight readers holding older data.
- **Read from source** for operations needing the newest value, never treating the cache as authoritative.

Distinguish **a cache entry valid by TTL** from **a cache entry valid by business version**. A 5-minute TTL only caps cache lifetime by clock time; it does not prove the cached value is still current.

## 10. Read-Your-Writes When Copies Lag Behind

An unpleasant UX issue:

~~~text
10:00:00  Seller clicks "Save new price": API returns success
10:00:01  Admin page searches for product via search → sees old price
10:00:03  Search finishes syncing → sees new price
~~~

Technically search may be within a 5-second SLO, yet the person who just saved expects to see **their own edit** immediately.

### 10.1. Return the Committed Version

The write API can return:

~~~json
{
  "productId": "P-42",
  "committedVersion": 18,
  "committedPriceMinor": 1390000
}
~~~

The client carries **`committedVersion=18`** in its interactive context. On subsequent reads, strategies include:

1. **Read directly from the source** for the recently edited item.
2. **Wait for the projection to reach `version >= 18`** up to a short timeout; on timeout, read source or show a "syncing" status.
3. **Update UI from the write response** for instant feedback, without confusing optimistic display with committed state before API confirmation.
4. **Sticky/session routing** to a read path guaranteeing the required version, if infrastructure truly supports it.

Pseudocode example:

~~~text
getProductForEditor(productId, requiredVersion):
    p = searchReadModel.get(productId)
    if p != null and p.version >= requiredVersion:
        return p

    authoritative = productStore.get(productId)
    return authoritative
~~~

Depending on the operation, the source store may need an appropriate read consistency level; if the Product Store itself has lagging read replicas, reading from a lagging replica does not automatically guarantee read-your-writes.

### 10.2. Monotonic Reads

A session can read version 18 and then version 17 if requests route across replicas with differing lag.

~~~text
Read 1: Search node A returns version 18
Read 2: Search node B returns version 17
~~~

If the application requires **no regressions**, track the highest version seen in the session and accept only data meeting that version; otherwise wait or fall back. Keep **versions scoped per entity**, never comparing P-42's version against P-91.

These mechanisms improve UX at the cost of latency and source read traffic. Apply them selectively where the contract requires them.

## 11. Does Updating Multiple Copies in One Transaction Solve Everything?

If multiple copies live **within the same database transaction boundary** and the engine supports suitable transactions, synchronous updates can achieve post-commit consistency per the database's contract.

However, when data flows across **MongoDB → message broker → OpenSearch → Redis → analytics**, no standard database transaction spans all systems. Blocking the API on synchronous RPCs to every store does not provide cross-system atomicity either:

~~~text
Update source: SUCCESS
Update search: SUCCESS
Invalidate cache: TIMEOUT (unknown whether deleted)
=> Should the API report success or failure?
~~~

Once the source commits, returning "whole operation failed" and triggering a client retry can cause duplicate side effects. Returning success accepts that derived copies may lag.

The standard pattern is:

- **Authoritative source commits cleanly.**
- **Change events are durably persisted alongside the source decision.**
- **Derived read stores sync asynchronously and idempotently.**
- **Critical read paths verify/fall back if derived copies are not fresh enough.**
- **The system measures lag, alerts, and supports copy rebuilds.**

Not every system needs every piece; choose based on copy count, business impact, and operational cost.

## 12. When Lag Exceeds Budget: Controlled Degradation Contracts

A freshness SLO is only useful when the system knows **what to do when breached**.

| Usage Path | Copy Exceeds Lag Budget | Appropriate Behavior to Consider |
| --- | --- | --- |
| Search results | Search lags 2 minutes | Show freshness notice, restrict certain price filters, link to live details if needed |
| Admin page after edit | Search has not reached required version | Read source or wait with timeout |
| Product page | Cache slow or failing | Cache miss → read source with rate limits / single-flight protection |
| Checkout | Price/stock may be stale | **Mandatory verification / conditional write at authoritative source** |
| Reports | Rollup lags 10 minutes | Show "as-of" timestamp, keep "updating" status, allow rerun |
| Authorization | Permission copy lags | Per policy, fail closed or query authoritative store safely; never allow by default |

**Not every fallback is automatically safe.** If every request bypasses the cache straight to the source simultaneously, the source can collapse. Configure **timeouts, circuit breakers, request coalescing, rate limiting, backpressure, and capacity headroom** along real paths.

### 12.1. Where to Use "Stale-While-Revalidate"

Stale-while-revalidate serves stale data while refreshing in the background. It fits:

- Article lists or product recommendations.
- Low-sensitivity metadata.
- Non-real-time dashboards displaying data age.

It is unsuitable as a decision source for strong invariants such as:

- Locking checkout prices.
- Allocating inventory.
- Checking recently revoked permissions.
- Preventing double-booking the same slot.

If a cache has physically evicted/expired the value, serving stale data requires **keeping the old copy separately** with a bounded window—never assume an expired key can still be read.

## 13. Consumer Lag, Backlogs, and Catch-Up Capacity

Suppose the source emits **1,000 events/sec**, while the consumer only processes **700 events/sec** for 10 minutes.

The backlog grows by roughly:

\[
(1000-700)\times600=180,000\text{ events}
\]

Next, the team scales consumer capacity to **1,500 events/sec** while the source still emits **1,000 events/sec**. Under steady conditions without extra retry overhead and respecting ordering constraints, the net drain rate is:

\[
1500-1000=500\text{ events/sec}
\]

Ideal time to drain the backlog:

\[
\frac{180000}{500}=360\text{ seconds} = 6\text{ minutes}
\]

Throughout those 6 minutes, older events may still be invisible on derived copies. A consumer "running again" **does not mean it has caught up to the freshness SLO**.

### 13.1. Do Not Count Only Queue Depth

A queue with 5,000 brand-new messages may lag only a few seconds, whereas a queue with 100 messages stuck for hours violates SLOs severely. Track:

- **Oldest unprocessed event age.**
- Consumer progress/checkpoints per stream partition.
- Events committed at source not yet applied to search/read models.
- Ingestion rate, processing throughput, and net backlog drain rate.
- Error, retry, and DLQ rates per event/aggregate.
- Time until **search queries observe** the applied version.
- Events lost/skipped if log retention expires before consumers catch up.

If no new events occur for a long stretch, a metric tracking "lag since last processed event" does not prove the pipeline is alive. Combine **heartbeats/probes** with checkpoint and consumer health monitoring so you never report "lag = 0" when the pipeline is actually stalled.

## 14. Periodic Reconciliation: Why It Is Still Needed Even With an Outbox

An outbox reduces post-commit message loss, yet production operations still encounter:

- Events sent to dead-letter queues and never replayed.
- New schemas incompatible with older consumers.
- Field-mapping bugs corrupting derived copies.
- A reindex run omitting fields.
- Unapplied deletes or lost tombstones.
- Recovery restoring one copy to an older snapshot.
- Consumers "accidentally ACKing" before state is durably persisted.

Therefore, implement **reconciliation** comparing source and copies by **version, checksum, or business invariants**.

### 14.1. Version Audit Example

~~~text
Product Store:
  P-42 version=18 price=1390000
  P-43 version=11 price=800000
  P-44 version=9  deleted=true

Search:
  P-42 version=18 price=1390000    → OK
  P-43 version=10 price=750000     → STALE
  P-44 version=8  active=true      → WRONG / missed delete
~~~

A job can enumerate IDs/versions by shard or change window, compare, and bring mismatched entries up to date. Ensure:

- **Which snapshot/checkpoint is the source read at** so normal live edits during the scan do not raise false mismatches?
- Sampled or full reconciliation? At what frequency and cost?
- Can concurrent live consumers conflict with the repair job?
- Does repair use **upsert-if-newer** so old snapshots never overwrite newer state?
- Are **mismatch counts and mismatch ages** logged to measure effectiveness?

Reconciliation is a **safety net**, not a substitute for reliable sync design and source-level invariant checks.

### 14.2. Rebuilding Projections From Scratch

When a search index or read model must be rebuilt:

1. Pick a source snapshot or checkpoint.
2. Page/batch through source data without holding long locks where avoidable.
3. Simultaneously capture/retain changes occurring after the checkpoint.
4. Write into a **new index/version**, applying post-snapshot events in version order so no updates are lost.
5. Verify counts, versions, key fields, and sample queries.
6. Cut reads over to the new version only after acceptance checks pass.
7. Keep a rollback path to the old index for an appropriate window.

Simply "dumping the source and rebuilding" while writes continue drops concurrent mutations. Use a **snapshot + catch-up workflow** suited to your engine's log and snapshot semantics.

## 15. Relationship Changes and Duplication Also Introduce Moves and Deletes

Suppose product P-42 moves from category **FURNITURE** to **OFFICE**. The search index may maintain two derived structures:

~~~text
products_by_category["FURNITURE"] contains P-42
products_by_category["OFFICE"]    does not yet contain P-42
~~~

The consumer must not just "add P-42 to OFFICE"; it must also **remove P-42 from FURNITURE**. If events only carry the new state without prior category, the consumer needs a way to query/track current membership or rebuild projections cleanly.

This illustrates **duplicated relationships in denormalized data**:

- One source edit can affect **multiple derived records**.
- Non-atomic two-step updates create a window where P-42 appears in both categories or neither.
- Standard UIs may tolerate brief lag; actions needing strong invariants require another decision point.
- Idempotency and versioning drive convergence, yet **do not make all derived records update simultaneously**.

One option is storing projections keyed by **`productId`** and indexing `category`; another is storing per-category documents. Each brings distinct update costs, read paths, and consistency models.

### 15.1. Conflicts From Multiple Writers

If Product Service allows editing names while Search Admin also edits names directly and pushes back to Product:

~~~text
Product source: name = "Desk A", version = 18
Search Admin:   name = "Desk B", localVersion = 5
Product source: name = "Desk C", version = 19
~~~

Comparing versions 5 and 19 **is meaningless** because they come from different counters. **Last-write-wins by timestamp** can also discard valid updates under clock skew or late arrival.

Options to consider:

- Designate **a single write owner** per field.
- Route edits from other UIs as **commands to the authoritative source**, never blind back-syncs.
- If true multi-master is required, define per-field merge/conflict rules and accept the complexity (version vectors, CRDTs, or coordination protocols).

Cross-copy consistency is far easier to govern when **every fact has one clear owner**.

## 16. Schema Evolution for Events and Derived Copies

Source producers and consumers deploy on independent schedules. For instance, `ProductUpdated` v1 carries only `name` and `priceMinor`, while v2 adds `taxCategory` and changes currency encoding.

Never ship a breaking source schema assuming all consumers already understand it. Follow a rollout process:

1. Define event **`schemaVersion`** and compatibility rules.
2. Deploy consumers supporting both old and new schemas before producers emit breaking changes.
3. Assign defaults to new fields only when **semantically valid**—never guess defaults for money or permissions.
4. When stored projection shapes change, backfill/rebuild projections using clean checkpoints.
5. Monitor schema-rejected events, DLQs, and aged messages.
6. Remove legacy compatibility branches only after confirming no replays still emit old schemas.

Never confuse **`event.schemaVersion`** with **`product.aggregateVersion`**. Event v2 of Product v18 means "payload contract version 2, product state version 18".

## 17. Guaranteeing Correctness When One Action Spans Multiple Copies

A booking app may store:

~~~text
Booking Store     : confirmed reservation state
Availability View : room availability calendar for search
Search Index      : rooms matching filters
Cache             : room detail page
~~~

Availability View may lag by a few seconds. If two guests both see room R-08 available, both seeing "available" **is not a bug** at the browse step. A bug occurs only if the system **lets both successfully confirm the same slot** based on that view.

Design an authoritative decision step:

~~~text
Search → Display potentially available rooms
       → User picks room/time slot
       → Booking Authority checks + reserves atomically
       → Returns confirmed or sold out
       → Emits BookingConfirmed/Cancelled
       → Updates availability projection and search
~~~

**Copies may lag** on the discovery path, while the **no-double-booking invariant** is enforced at the atomic write point. This enables high read scale while preserving business correctness.

### 17.1. Never Fix Consistency by "Sleeping N Seconds and Assuming Sync"

Flawed pattern:

~~~text
Update source booking
sleep(5 seconds)
read search, assume synced
~~~

If a consumer crashed, a queue backed up, or index refresh lagged, a fixed 5-second sleep proves nothing. Use **versions, checkpoints, readiness checks**, or query the source when required. Delays can pace retries, **never serve as proof of consistency**.

## 18. Observability and Alerting for Staleness

Monitor every stage, entity group, and **actual read outcomes**, not just broker metrics.

| Metric Group | What to Monitor | Example Action |
| --- | --- | --- |
| Outbox | Age of unpublished records, pending count, relay errors | Restart/fix relay, inspect backlog |
| Broker / CDC | Offset lag, oldest unprocessed age, log retention errors | Scale consumers or fix poison inputs |
| Projector | p95/p99 apply time, retries, DLQ, version gaps | Investigate affected event/aggregate |
| Search | Refresh/query visibility lag, document version mismatches | Check ingest/refresh, run repair |
| Cache | Hit/miss, stale versions, invalidation failures, age | Check fill races, TTL, invalidation |
| Reconciliation | Drift rate, drift age, resurrected deleted records | Backfill/replay, harden tombstones |
| API | Read-your-writes fallback rate, p99 latency, freshness warnings | Balance freshness against source load |
| Data quality | Missing records, duplicates, out-of-order violations | Block side effects at decision points |

### 18.1. Freshness SLIs and Targets

Example SLI per committed update:

~~~text
freshness_5s_success_ratio =
  valid changes visible within <= 5 seconds
  --------------------------------------------
  total valid committed changes in test sample
~~~

When evaluating across an operational window, specify:

- Which changes are included in the sample?
- Does it include **deletes, price edits, category moves**, or only routine updates?
- If a change never becomes visible, is it counted as a **failure**?
- If the source rolls back or immediately applies a newer update, how is intermediate-version visibility scored?
- Which query paths are probed (ID lookup, keyword search, category filter)?
- Is the evaluation window 1 hour, 7 days, or 30 days, with enough sample size?

When updates arrive faster than the search refresh cycle, an intermediate version may **never become visible** because a newer version supersedes it. If the contract only requires **converging to the latest state** rather than rendering every intermediate version, the SLI must reflect that goal. Do not conflate "every event appeared in the UI" with "the read model stays caught up to current state".

### 18.2. Tie Alerts to Business Risk

Examples:

- **Search freshness alert** if oldest pending update exceeds 30s or 5s-visibility ratio drops.
- **Critical alert** if deletes/revocations fail to apply within security bounds.
- **Recovery-capacity alert** when consumer lag climbs steadily and processing throughput falls below ingestion rate.
- **Data-quality alert** when reconciliation detects version regressions or persistent missing records.

Alerts should state not just "high consumer lag", but **expected impact, affected data groups, fallback read paths, and recovery steps**.

## 19. Realistic Testing for Business Copies

A test environment should mirror production stages—source, outbox or CDC, broker, projector, cache/search, and read query paths—at representative scale.

### 19.1. Test Matrix

| Scenario | How to Simulate | Expected Verification |
| --- | --- | --- |
| **Normal flow** | Update 10,000 products at realistic load | p95/p99 lag, all copies at right version |
| **Crash after source commit** | Kill API before publish on dual-write vs. outbox | Zero lost changes with proper outbox |
| **Duplicate delivery** | Deliver same event 2–3 times | Idempotent projection, no duplicate side effects |
| **Out-of-order** | Deliver v18 before v17 | Final state stays at v18 |
| **Missing delta v17** | Deliver delta v18 while projection is at v16 | No blind apply; buffer/replay/resync |
| **10-minute pause** | Pause consumer while source writes continue | Freshness breach measured & alerted; critical paths fall back |
| **Reindex** | Build new index while source keeps receiving writes | Snapshot + catch-up drops zero versions |
| **Delete then stale replay** | Delete v18, then replay update v17 | Deleted item does not resurrect |
| **Category move** | Move P-42 from A to B | Removed from A and present in B |
| **Concurrent updates** | Two writers edit price from same old version | Source stays consistent; projections converge |
| **Read-your-writes** | Write v18 then read immediately across paths | Writer never sees v17 if contract demands v18 |
| **Schema rollout** | Producer v2, consumer v1/v2, replay old events | Zero data loss or silent corruption |
| **Cache fill race** | Reader holds v17 while writer invalidates v18 | Cache does not retain stale v17 against policy |

Tests must observe **both the source and final query paths**, not merely verify that a consumer ACKed.

### 19.2. Experiment Specification Example

~~~yaml
experiment: derived-copy-freshness
source: product-store
targets:
  - search-index
  - product-listing
  - cache
workload:
  updatesPerSecond: 500
  readsPerSecond: 3000
  hotProductSharePercent: 20
  duplicateEventPercent: 5
  outOfOrderEventPercent: 5
  consumerPauseSeconds: 60
sourceContract:
  versionPerProduct: monotonic
  outboxAtomicWithSource: required
exampleSlo:
  searchVisibleWithinSeconds: 5
  targetPercent: 99.9
mustRemainTrue:
  - "no older version overwrites a newer version"
  - "deleted products do not reappear after replay"
  - "checkout uses authoritative price and stock decision"
  - "unapplied changes are detectable and replayable"
measure:
  - "commit-to-visible lag p50/p95/p99/p99.9"
  - "oldest pending update age"
  - "source/projection version mismatch"
  - "error, retry, DLQ and recovery duration"
  - "API read-your-writes fallback and p99"
~~~

This is an **experiment specification template**, not directly runnable config. The 5s/99.9% thresholds and 500 updates/s load are strictly for test design. Add engine versions, topology, replica counts, index refresh/cache settings, hardware specs, key distributions, and evaluation duration.

### 19.3. Illustrative Results

| Scenario | p99 Commit → Visible | Persistent Drift Remaining | Conclusion |
| --- | ---: | --- | --- |
| Normal | 1.2 seconds | 0 after pipeline catches up | Meets sample target |
| Temporary consumer slowdown | 12 seconds | Present during backlog | Breaches freshness SLO |
| Retry/reorder without version check | 2 seconds | Final records stuck on old versions | Fast yet **wrong state** |
| Retry/reorder + conditional versioning | 2.3 seconds | 0 after catch-up | Tolerates duplicates & reordering |
| Delete without tombstones | 1.5 seconds | Deleted products resurrected | Wrong semantics despite low lag |

These numbers are **purely illustrative**. The takeaway is **"fast" does not mean "right"**: a system can propagate updates rapidly yet lose ordering, double-count, or resurrect deleted data. Measure **both staleness duration and final invariants**.

## 20. Decision Checklist Before Duplicating a Field

Before copying a field from source A to read store B, answer:

1. **Why duplicate it?** Which query gets faster or which call disappears?
2. **Is it a historical snapshot?** If so, when is it captured and what immutability rules apply?
3. **If it is a live derived copy, who holds authority to edit the value?**
4. **What staleness budget is allowed?** Is it a p99 target or a hard per-read limit?
5. **If the budget is breached, what does the read path do?** Wait, read source, serve labeled stale data, or reject?
6. **Are change events reliably persisted with the source commit?**
7. **Are versioning and idempotency present to guard against duplicates, reordering, and replays?**
8. **For delta events, are missing intermediate versions detected?**
9. **On deletes and relationship changes, are old entries cleaned up properly?**
10. **Can copies be backfilled/rebuilt from source without dropping concurrent edits?**
11. **Are SLIs in place for query-visible latency and reconciliation?**
12. **Are ownership and runbooks defined for lag breaches?**

If you cannot answer these, a new copy may optimize reads today while leaving unmanageable consistency debt tomorrow.

## 21. Exercise: Profiles, Bookings, and Search in a Hotel-Booking App

Suppose a system has these stores:

~~~text
Customer Profile:
    customerId, fullName, phone, currentAddress, version

Booking:
    bookingId, customerId, guestNameSnapshot,
    contactPhoneSnapshot, roomId, checkIn, checkOut,
    priceSnapshot, status

Room Availability:
    roomId, day, available, version

Search Index:
    roomId, city, priceEstimate, availabilityEstimate,
    projectionVersion
~~~

Requirements:

- Users edit their display name; the profile page must reflect it immediately.
- Name/phone used when confirming a booking must be preserved under transaction snapshot rules.
- Room search may lag by **up to a 5-second p99 target**, yet the system must never confirm two overlapping bookings for the same room/time slot.
- Canceling a booking must restore availability per business rules and emit changes to search.
- Consumers may receive duplicate or out-of-order events, or pause for 2 minutes.
- Personal data deletion requests must propagate across affected systems per policy.

### Part A — Classify Copies

Among **`fullName`**, **`guestNameSnapshot`**, **`availabilityEstimate`**, **`available`**, and **`priceSnapshot`**, which are live facts, which are historical snapshots, and which are derived data allowed to lag? Who is the authoritative source for each?

### Part B — Design Events and Versioning

Propose a **`RoomAvailabilityChanged`** event:

~~~json
{
  "eventId": "evt-301",
  "aggregateId": "room:R-08:2026-12-01",
  "aggregateVersion": 21,
  "eventType": "RoomAvailabilityChanged",
  "payload": {
    "roomId": "R-08",
    "date": "2026-12-01",
    "available": false
  }
}
~~~

Explain how consumers handle v21 arriving before v20, and how **full-state `available=false`** differs from **delta `availableCount=-1`**. Upon receiving duplicate v21, may it emit another booking or alter room availability again?

### Part C — Protect the Decision Point

Two guests both see room R-08 available in search. Design an **atomic reserve/confirm path at the Booking/Availability Authority** so only one request can claim the room/slot. Why does waiting 5 seconds for search to update fail to guarantee correctness?

### Part D — Freshness and Fallbacks

The booking API succeeds and returns **`committedVersion=21`**, while search is still at 20. If the admin page requires read-your-writes, choose between reading the source, waiting for the projection with a timeout, or fallback behavior. Explain how to protect the source from overload if all consumers go down.

### Part E — Faults and Reconciliation

Simulate these scenarios:

~~~text
1. Booking commit succeeds; API crashes before publishing.
2. Event v21 is delivered twice.
3. Event v22 (cancel) arrives before v21 (reserve).
4. Search is disrupted for 2 minutes.
5. Index rebuild runs while users still book/cancel rooms.
6. A canceled booking still appears in a derived copy.
~~~

For each scenario, identify **the true source of evidence**, detection method, recovery mechanism, and allowed staleness bound. Check both final state and **the history of operations reported as successful**.

### Suggested Solution Direction

Customer Profile owns current name/address; Booking holds transaction snapshots locked at confirmation and does not auto-update when Profile changes. Room Availability / Booking Authority enforces atomic room reservations. Search serves **lag-tolerant discovery**; it requires reliable events/CDC, per-aggregate versioning, duplicate/reorder handling, freshness tracking, and fallbacks when needed. For deleted/canceled records, ensure stale events never resurrect removed state.

**Conclusion:** When duplicating data in NoSQL, separate **copies that must converge** from **snapshots meant to remain immutable**. Converging copies require **an authoritative owner, durable change emission, versioning/idempotency, measurable staleness bounds, and reconciliation**. For operations that cannot afford wrong state—such as payments, reservations, and authorization—**never delegate final decisions to a read copy that can be stale**, even if its freshness SLO is usually excellent.
