# Identifying the Authoritative System of Record and Derived Data Stores

## 1. When a Customer Appears in Five Places, Which One Tells the Truth?

An e-commerce platform has:

- **MongoDB:** stores customer profiles and orders.
- **Redis:** caches customer information for fast API responses.
- **Elasticsearch/OpenSearch:** searches products and orders.
- **DynamoDB:** stores the state of several workflows and an idempotency ledger.
- **Data warehouse:** provides daily revenue reports.
- **Mobile app:** keeps a local copy when network connectivity is weak.

A customer changes their phone number from the old number to a new one. Immediately afterward:

~~~text
MongoDB customer document:      NEW
Redis cached profile:           OLD
Search customer index:          OLD
Warehouse daily snapshot:       OLD
Mobile offline copy:            OLD
~~~

So which system is right? Should the system that returns results the fastest be treated as correct? Should Redis and the search index be edited directly to "re-sync" them? If yesterday's report and today's MongoDB differ, is that a bug or a valid consequence of latency?

To keep the architecture from spinning out of control, you must determine:

> **The authoritative system of record has the authority to decide which state holds; the remaining places are merely derived representations serving queries, search, caching, analytics, or integration.**

This lesson belongs to the **Database No SQL** module, chapter **Integration and Architecture**. Not all data has to live in a single database; the focus is on **ownership, where changes originate, consistency contracts, and the ability to rebuild derived data**.

### Learning Objectives

1. Distinguish **system of record**, **source of truth**, **authoritative owner**, **read model**, **materialized view**, **cache**, **index**, **projection**, and **replica**.
2. Identify authoritative data by **entity, field, command, and business invariant** rather than by database name.
3. Draw the flow authoritative source → changes/events → derived stores, preventing unmanaged reverse writes.
4. Choose CQRS, CDC, transactional outbox, event sourcing, or batch ETL for the right purpose.
5. Design versioning, ordering, idempotency, and convergence when events arrive late or are replayed.
6. Handle rebuilds, reconciliation, schema evolution, data deletion, and security.
7. Establish freshness, latency, durability, and monitoring contracts for each consumer.
8. Migrate an authoritative source without creating two independent write sources.
9. Relate these patterns to MongoDB, DynamoDB, Cassandra, Redis, and Elasticsearch/OpenSearch.

## 2. Defining "Authoritative Data" Precisely

### 2.1. System of record (SoR)

A **system of record** is the place or system assigned responsibility for storing and deciding the authoritative business record within a specific scope.

~~~text
Customer Service / Customer DB
  authoritative for customer.profile

Order Service / Order DB
  authoritative for order state

Payment Service / Payment Ledger
  authoritative for payment settlement state
~~~

This is an **ownership boundary**. They may use different databases or share the same physical platform, but sharing a database does not mean every service has the right to modify every collection.

### 2.2. Source of truth

**Source of truth** is often used broadly to refer to the place holding the trustworthy value for a given question. However, this term is easily ambiguous.

For example:

- The current listed product price may be decided by the **Pricing Service**.
- The committed total amount of **an order** may be a **price snapshot** held by the Order Service after checkout.
- The actual captured amount may be decided by the **Payment Service/ledger**.

You should not make a blanket statement such as "Catalog is the source of truth for all prices" if historical orders must preserve the price locked in at the time of purchase.

### 2.3. Authoritative owner

An **owner** is not merely the place where a record resides. The owner is responsible for:

- Validating business constraints.
- Approving or rejecting state-changing commands.
- Defining the write/transaction protocol.
- Defining state, version, and history.
- Publishing events/CDC for downstream consumers.
- Recovery, retention, and access control.

A Redis cache holding the same profile data is not automatically the owner of the profile.

### 2.4. Derived data store

A **derived data store** contains data computed, copied, transformed, aggregated, or indexed from an authoritative source.

~~~text
Customer DB
   |
   +--> Redis customer cache
   +--> Search customer index
   +--> Warehouse customer dimension
   +--> Mobile profile snapshot
~~~

These stores can be critically important in production, yet that does not give them the right to arbitrarily decide updates to the source state.

### 2.5. Canonical representation

A **canonical representation** is the schema and semantics defined by the owner: IDs, units, timestamps, statuses, versions, and null/missing semantics.

An API or event contract can serve as the **canonical interface** for consumers, while the underlying data spans multiple tables or shards.

Do not equate a canonical schema with a single table holding all data.

## 3. Three Things Often Mistaken for an "Authoritative Data Source"

### 3.1. A replica is not necessarily an independent source

A MongoDB secondary or a Cassandra replica may hold the same source data via a replication protocol. That is a **copy within the same ownership system**, different from a search index built from CDC to serve new query patterns.

Replication has write concern, consistency, and failover semantics; a derived projection can have its own mapping, loss of detail, freshness, and rebuild contract.

### 3.2. A fast-responding cache does not decide truth

Redis shows `stockAvailable=1`, yet the Inventory Service has already confirmed that the last unit was reserved. Checkout must not rely on the cache alone to sell another unit. A cache enables **fast reads**; it does not enforce selling constraints.

### 3.3. A warehouse has accurate metrics but is not a command store

The analytics warehouse may report `Revenue(day)=2.5 billion VND`, accurate under the definition "counting only settled transactions up to end of day." That does not make the warehouse the place to edit order status or issue refunds.

**Being correct by a measurement definition** is different from **having authority to execute business commands**.

## 4. Data Ownership Must Be Scoped

A system usually **does not have a single source for every field**. For example:

| Entity / fact | Authoritative owner | Derived destinations | Who can send change commands? |
|---|---|---|---|
| Customer.profile | Customer Service | Redis, search, warehouse | Customer Service via API |
| Customer.emailVerified | Identity Service | Customer read model | Identity Service |
| Product.description | Catalog Service | Search, CDN, warehouse | Catalog Service |
| Product.currentPrice | Pricing Service | Catalog read model, Redis | Pricing Service |
| Order.totalAtCheckout | Order Service | Reporting, search | Order Service on order creation |
| Inventory.reservableQty | Inventory Service | Availability cache | Inventory Service |
| Payment.settlement | Payment/Ledger Service | Order projection, analytics | Payment Service |
| Search relevance score | Search subsystem | Search index | Search/ranking pipeline |
| Daily revenue KPI | Analytics pipeline per KPI definition | Dashboard cache | Metric owner |

### 4.1. One field can have two semantics

`Price` could mean the current price, member price, locked-in price on an Order Line, or amount paid after promotions. Storing all of them under the name `price` without specifying the owner and effective timestamp makes integration error-prone.

### 4.2. One entity can have multiple owners by slice

~~~text
Identity owns credentials and verification.
CRM owns marketing preferences.
Customer Service owns contact profile.
Compliance owns legal hold/deletion status.
~~~

However, **each business fact/invariant must have a clear authority**. "Multiple services allowed to edit the same field however they want" is an anti-pattern.

### 4.3. Do not use a database name as a substitute for a definition

Vague description:

> "DynamoDB is the authoritative data, Redis is the cache."

A more useful description:

> "Order Service is the authority for the order lifecycle, storing state in the DynamoDB `Orders` table. Redis only caches `OrderSummary` with an illustrative 30-second TTL, which can be rebuilt from the Order API."

The second description specifies **who decides, which data, which API, freshness, and rebuild capability**.

### 4.4. Ownership by command

~~~text
ChangeCustomerContact -> Customer Service
VerifyEmail           -> Identity Service
ReserveStock          -> Inventory Service
SettlePayment         -> Payment Service
CreateSearchDocument  -> Search projection worker (derived only)
~~~

A consumer wanting to change authoritative data must invoke the owner's command or a delegated protocol—not write directly to a projection and expect data to flow backward.

## 5. One-Way Architecture Diagram: Owner → Projections

~~~mermaid
flowchart TD
    UI["Web / Mobile / Partners"] --> API["Business APIs / Commands"]
    API --> O["Authoritative Order Store"]
    O --> OUT["Outbox / CDC"]
    OUT --> BUS["Event transport"]
    BUS --> S["Search projection"]
    BUS --> C["Redis cache / invalidation"]
    BUS --> W["Warehouse / Analytics"]
    S --> Q["Search API"]
    C --> R["Fast read API"]
    W --> B["BI Dashboard"]
~~~

### 5.1. Authoritative update flow

~~~text
1. Client sends ConfirmOrder(O101).
2. Order Service validates invariants and commits.
3. Change event is published reliably.
4. Search index updates the document.
5. Redis cache is invalidated/refreshed.
6. Analytics updates the revenue projection.
~~~

### 5.2. Optimized read flow

~~~text
Search products -> Search index
View popular profile -> Redis cache
Order status requiring newest commit -> Order owner/strong read
Daily sales chart -> Warehouse projection
~~~

Do not force every GET to hit the authoritative source if the query can be served from a projection with an appropriate freshness contract.

### 5.3. Broken flow: projections writing back arbitrarily

~~~text
Search worker updates search document.
Another worker reads search document.
Worker writes inferred status directly into Order DB.
Order Service publishes another change.
Search worker updates search document again.
~~~

Feedback loops can create an **update loop**, overwrite authoritative fields, and drift versions. If downstream detects wrong data, it should send a **correction request/command to the owner** with reason/evidence rather than usurping authority.

## 6. Data Groups That Must Be Modeled Separately

### 6.1. Transactional canonical state

~~~text
Order status
Inventory reservation
Payment ledger
Username claim
~~~

You must define command authority, transaction scope, concurrency control, and durability.

### 6.2. Operational read model

For example, `OrderSummary`:

~~~json
{
  "orderId": "O101",
  "customerName": "An",
  "itemCount": 3,
  "paymentStatus": "PAID",
  "shippingStatus": "PACKING"
}
~~~

It may aggregate from the Order, Customer, Payment, and Fulfillment owners so the API can read it in one call. Fields may update at different times; the read model must document its freshness and composite consistency.

### 6.3. Search index

Search stores tokens, analyzers, denormalized fields, and relevance scores for full-text/filter/sort queries. Do not treat ranking scores as the authoritative source for prices or stock quantities.

### 6.4. Analytics/warehouse

ETL/ELT can aggregate multiple sources daily, retaining history, snapshots, dimensions, and facts. The warehouse serves **KPI definitions**, not direct enforcement of reservations.

## 7. Distinguishing the Authoritative Source from Replicas, Indexes, and Projections

| Type | Written by whom? | What does it hold? | Rebuildable? | Purpose |
|---|---|---|---|---|
| Authoritative store | Owner command path | Business facts/invariants | Backup/event log if available | Transactions |
| Internal DB replica | Replication protocol | Copy within same system | Catch-up/snapshot | HA/reads |
| Cache | Cache writer | Short-lived copy | Usually yes | Fast reads |
| Search index | Indexer/CDC | Tokens/denormalized docs | Usually yes | Search |
| CQRS read model | Projector | Query-optimized view | Should have a plan | Read API |
| Warehouse | ETL/stream analytics | Facts/dimensions/KPIs | Depends on retention | BI |
| Authoritative event log | Domain command handler | Durable domain events | State can be replayed | Event sourcing |
| Mobile local copy | Client sync | Snapshot and pending changes | Re-sync | Offline |

### 7.1. Rebuildable does not mean unimportant

A search index can be rebuilt, but if rebuilding takes two hours, search may also be degraded for two hours. Derived stores still need HA, SLOs, and runbooks.

### 7.2. TTL is not ownership

A 60-second TTL only states how long the cache can retain a copy; it does not specify who is allowed to change the authoritative state.

### 7.3. Internal indexes differ from external search

A MongoDB index belongs to the same engine as the collection; an external search index updated via CDC has different propagation delay and rebuild contracts. Sharing the word "index" does not mean sharing the same consistency.

## 8. A Fact Can Be a Point-in-Time Authoritative Snapshot

~~~text
Current product list price at Pricing: 120,000 VND
Order line price at checkout:         110,000 VND
Payment captured amount:              110,000 VND
~~~

These three numbers do not contradict one another if the order applied a voucher and the current price later changed.

### 8.1. A business snapshot is not a stale cache

`OrderLine.unitPriceAtCheckout` is a **finalized business fact**, not an outdated cache of `Product.currentPrice`.

### 8.2. Preserve provenance

~~~json
{
  "orderId": "O101",
  "productId": "P501",
  "unitPriceMinor": 110000,
  "currency": "VND",
  "pricingRuleVersion": "PR-23",
  "pricedAt": "2026-11-14T03:20:00Z"
}
~~~

Keeping currency, rule version, and timestamp helps explain transaction history when current prices change.

### 8.3. Avoid back-syncing snapshots

Catalog price rising to 120,000 does not mean updating all historical orders to 120,000. Doing so would break invoices, refunds, and financial reconciliation.

## 9. Decision Authority Must Tie to Invariants

### 9.1. Unique username

~~~text
Within each tenant, usernameCanonical may have only one owner.
~~~

An eventually consistent search index might return not found for a newly created username. Do not use it to allocate usernames; use the authority with an atomic conditional claim.

### 9.2. Inventory

~~~text
Do not confirm more reservations than the sellable stock quantity.
~~~

Caches and search may display estimated quantities; `ReserveStock` must go through the Inventory owner.

### 9.3. Payments

~~~text
A payment intent must not be captured repeatedly outside policy.
~~~

You must clearly define how the Payment ledger, provider, and Order status depend on each other. An order projection has no authority to declare settled from an unverified webhook.

### 9.4. Display data vs. decision data

The UI may display `stock≈10` from cache for fast browsing, but checkout must confirm the reservation at the authoritative source. Cached values can be stale without breaking business rules if the command path is correct.

## 10. Process for Identifying the Authoritative System of Record

1. **List business facts:** `ContactEmail`, `MarketingConsent`, `OrderStatus`, `OrderPriceSnapshot`, `ReservationOwner`, `CaptureStatus`, `SearchKeywords`.
2. **List commands:** `ChangeContactEmail`, `ConfirmOrder`, `ReserveStock`, `CapturePayment`.
3. **Choose the authority for each command/invariant:** Who validates and commits?
4. **List consumers and access patterns:** point lookup, full-text, dashboard, offline, batch.
5. **Assign derived representations:** Redis, search index, CQRS view, warehouse, client snapshot.
6. **Define propagation:** CDC, outbox, domain events, stream processing, or batch.
7. **Set freshness contracts:** how long users may see stale data and how lag is surfaced.
8. **Plan rebuild/reconcile:** snapshots, event logs, cursors/checkpoints, and tombstones.
9. **Control access:** who can write the source, who can only write projections.
10. **Test failure modes:** duplicate events, out-of-order delivery, delayed updates, partial outages.

An illustrative ownership contract:

~~~text
Owner: Order Service
Canonical read API: GET /orders/{orderId}
Canonical write API: POST /orders/{orderId}/confirm
Derived index: order-search-v2
Target projection freshness: p99 under 10 seconds (example)
Rebuild source: Order snapshots + durable outbox/CDC
On lag: show delayed-data indicator, never infer order absence
~~~

The 10-second target is only an example; choose and measure targets according to business requirements.

## 11. The Correct Write Lifecycle: Command → Commit → Publish → Project

### 11.1. Client sends command

For example:

~~~json
{
  "operationId": "CONFIRM-O101",
  "orderId": "O101",
  "expectedVersion": 7,
  "action": "CONFIRM"
}
~~~

The client does not write `OrderSearchDocument` directly. It asks the Order Service to perform a business-meaningful action.

### 11.2. Owner protects invariants

The Order Service verifies:

- The caller is authorized.
- Current state permits confirmation.
- `expectedVersion` is not stale.
- `operationId` has not been applied before or can replay its result.
- The transaction can commit within the proper scope.

Then the owner updates canonical state and persists a change that can be published reliably.

### 11.3. Derived consumers process the change

~~~text
Order version 8 committed
    |
    +--> SearchOrderProjector: update O101 to v8
    +--> Redis invalidator: invalidate OrderSummary O101
    +--> Warehouse consumer: update facts / aggregate
~~~

### 11.4. Publish success differs from projection success

The Order API can return `CONFIRMED` after the source commits even if the search index has not received version 8 yet. If the API promises only source commit, this is valid.

If the API promises "search visible immediately," that is a different contract requiring synchronous design or waiting on a watermark.

### 11.5. Do not let projections arbitrarily replay commands

A search projector should not re-send `ConfirmOrder` just because it sees version 7. It should replay **events/projection updates**, not business commands.

## 12. Why Application-Level Dual Writes Easily Lose Data

A naive implementation:

~~~text
1. Update Order DB.
2. Update Search Index.
~~~

If step 1 succeeds and step 2 fails:

~~~text
Order DB: v8 CONFIRMED
Search:   v7 DRAFT
~~~

If the order is reversed and step 2 fails:

~~~text
Search:   v8 CONFIRMED
Order DB: v7 DRAFT
~~~

### 12.1. Two calls do not make one transaction

Two API writes to two different systems do not have atomicity just because they are called back-to-back in a Java method.

### 12.2. Retries can reorder updates

~~~text
t1 Search update v8 times out but actually commits.
t2 Search update v9 succeeds.
t3 Retry of v8 arrives late, overwrites v9.
~~~

If the indexer does not check versions, the projection can **move backward** even though the source only moves forward.

### 12.3. A better contract

Commit at the owner first, then propagate changes over a retryable/replayable channel with idempotent consumers. You do not need to pretend you have a cross-store transaction when only eventual projection is required.

### 12.4. Exceptions require an explicit protocol

During migrations or on systems supporting true distributed transactions, dual-write patterns may appear, but they require clear authority, ordering, idempotency, and reconciliation. Do not treat them as the default choice.

## 13. Transactional Outbox: Binding State and Publishing Intent

### 13.1. The problem with publishing after commit

~~~text
1. Commit Order v8 succeeds.
2. Process crashes before publishing OrderConfirmed.
~~~

Without a durable record to replay from, search and the warehouse may never receive v8.

### 13.2. Transactional outbox

Within the same transaction supported by the database:

~~~text
TRANSACTION:
    update Order O101 from v7 to v8
    insert OutboxEvent EVT-O101-8
COMMIT
~~~

A publisher reads the outbox and forwards the event to the broker. If the publisher dies before ACK, it can replay; consumers need idempotency.

~~~mermaid
flowchart TD
    A["Order command"] --> T["Atomic source transaction"]
    T --> O["Order v8"]
    T --> X["Outbox EVT-O101-8"]
    X --> P["Outbox publisher"]
    P --> B["Broker / Stream"]
    B --> S["Search projector"]
    B --> W["Warehouse projector"]
    B --> C["Cache invalidator"]
~~~

### 13.3. Atomicity is a key requirement

If Order is stored in Database A and the outbox in Database B via two independent calls, you **do not have an atomic transactional outbox**. Both must reside within an appropriate transaction boundary or rely on a proper commit-log/CDC capture protocol.

### 13.4. Publishers can send duplicates

~~~text
Publish EVT-O101-8 succeeds.
Process crashes before published checkpoint.
Restart -> publishes EVT-O101-8 again.
~~~

Consumers must handle duplicate `eventId` or `entityVersion` rather than blindly incrementing on every receipt.

### 13.5. The outbox does not replace business authority

The outbox records **committed changes**; it does not become the decider for Orders. A failing search consumer must not alter the source Order just to adjust the index.

## 14. CDC: Observing the Commit Log Instead of Writing Twice

**Change Data Capture (CDC)** reads changes from the source database via logs, change streams, or supported mechanisms and forwards them to consumers.

~~~text
Canonical source
   |
   v
Committed changes / change log
   |
   v
CDC connector
   |
   v
Event stream
   |
   +--> Search
   +--> Cache
   +--> Analytics
~~~

### 14.1. Benefits

- Avoids application dual writes.
- Captures inserts, updates, and deletes.
- Provides engine-specific resume checkpoints/tokens.
- Integrates legacy sources that lack domain events.

### 14.2. CDC differs from domain events

CDC may state:

~~~text
Orders.status changed from DRAFT to CONFIRMED.
~~~

A domain event may state:

~~~text
OrderConfirmed(orderId=O101, businessVersion=8).
~~~

Storage-level changes differ from **business facts**. Do not assume every status edit made during admin maintenance is a business order confirmation.

### 14.3. Deletes/tombstones matter

If CDC drops deletes, search may retain deleted items forever. Deletes must be propagated and applied even when the source record no longer exists.

### 14.4. Snapshot then stream

When building a new projection with millions of records:

~~~text
1. Take source snapshot at watermark W.
2. Build projection from snapshot.
3. Replay changes after W.
4. Switch traffic once consumer catches up.
~~~

Without a clear watermark/handshake between snapshot and stream, changes occurring during the scan risk being missed.

### 14.5. Retention must cover recovery

If the source retains its change stream for only 24 hours, a projector offline for 3 days may fail to resume from its checkpoint. Adequate log retention or a backfill/resnapshot path is needed.

## 15. Event Schema Is a Contract

An example event:

~~~json
{
  "eventId": "EVT-O101-8",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "aggregateType": "Order",
  "aggregateId": "O101",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-14T03:20:00Z",
  "tenantId": "T17",
  "data": {
    "customerId": "U17",
    "status": "CONFIRMED",
    "totalMinor": 110000,
    "currency": "VND"
  }
}
~~~

### 15.1. IDs and versions

| Field | Meaning |
|---|---|
| `eventId` | Deduplicate messages delivered multiple times |
| `aggregateId` | Entity identifier and routing key |
| `aggregateVersion` | Order of changes for the entity |
| `schemaVersion` | Event structure version |
| `occurredAt` | Timestamp per contract |
| `tenantId` | Ownership and authorization scope |
| `data` | Canonicalized payload |

**Schema version does not replace aggregate version.** An event with `schemaVersion=2` can still be version 9 of the Order.

### 15.2. Units and normalization

Money uses minor units with currency; timestamps use UTC/timezone; quantities carry units. Avoid `amount=100` where it is unclear whether it means VND, cents, or another unit.

### 15.3. Data minimization

Internal events can also contain sensitive fields. Do not push the entire customer document onto a shared broker if consumers only need `customerId` and `displayName`.

### 15.4. Schema evolution

Adding optional fields is usually easier than removing or changing the meaning of an existing field. Renaming, changing types, altering null/missing semantics, or switching currency units requires a migration/versioning and compatibility plan.

### 15.5. Event styles

- **Event notification:** Carries ID/version; consumers read the source when needed.
- **Event-carried state:** Carries enough snapshot fields to update projections.
- **Domain fact:** Carries business meaning, such as `PaymentCaptured`.

Choose based on latency, coupling, retention, volume, and privacy.

## 16. Ordering: Projections Must Never Move Backward

The source processes:

~~~text
Order O101 v7 = DRAFT
Order O101 v8 = CONFIRMED
Order O101 v9 = CANCELLED
~~~

Due to networking or parallel consumers, search receives v9 before v8. If the projector overwrites in arrival order:

~~~text
Search after v9: CANCELLED
Search after v8: CONFIRMED   <-- wrong
~~~

### 16.1. Version-aware apply

~~~text
onEvent(event):
    current = projection.get(event.aggregateId)

    if event.aggregateVersion <= current.aggregateVersion:
        skip duplicate/stale event

    if event is full state snapshot:
        apply with atomic version condition
    else if event requires exact sequence:
        require event.aggregateVersion == current.aggregateVersion + 1
        otherwise wait for missing events or rebuild
~~~

If the event is a delta such as "increase quantity by 3," skipping version 8 and applying version 9 may lose part of the state. Do not assume the latest event alone suffices for recovery.

### 16.2. Stable partition key

Partitioning the stream by `aggregateId` can preserve order for the same aggregate within the broker/producer contract. You still need to handle replays, generations, and late events.

### 16.3. Timestamps are not a universal version

Clock skew between producers can give a later event a smaller timestamp. Do not use last-write-wins based solely on wall-clock time to decide business state that requires authoritative ordering.

### 16.4. Multi-entity projections

`OrderSummary` joins `Order v8`, `Payment v5`, and `Shipping v3`. There is no single shared `aggregateVersion` if the sources are independent.

~~~json
{
  "orderId": "O101",
  "sourceVersions": {
    "order": 8,
    "payment": 5,
    "shipping": 3
  }
}
~~~

Storing a version vector makes version progress transparent, though it **does not automatically create an atomic snapshot across three sources**.

## 17. Idempotency: Handling At-Least-Once Delivery

A broker/CDC pipeline can redeliver:

~~~text
EVT-O101-8
EVT-O101-8
EVT-O101-8
~~~

### 17.1. Idempotent upsert

For events carrying the full state of version 8, the projector can perform a conditional upsert if `incomingVersion` is greater than `storedVersion`. Replaying version 8 leaves the result unchanged.

### 17.2. Deltas need deduplication

If an event is `RevenueIncreasedBy(110000)`, applying it three times adds it three times. You need an inbox/eventId dedup table, a transaction pairing the marker with the aggregate update, or recomputation from facts.

### 17.3. Check-then-write is not atomic

~~~text
A checks eventId absent
B checks eventId absent
A updates revenue
B updates revenue
~~~

Two workers can produce duplicate effects. The dedup marker and the side effect require a real transactional or conditional scope.

### 17.4. Timeout after commit

The projector writes to search successfully, but the response is lost. On retry, `version`/`eventId` checks must prevent creating duplicate records or overwriting newer versions.

### 17.5. Exactly-once has boundaries

A broker's exactly-once feature does not automatically make a payment gateway or email provider exactly-once end-to-end. Every side-effect boundary needs idempotency and reconciliation.

## 18. CQRS: Separating the Command Model from the Query Model

**CQRS (Command Query Responsibility Segregation)** separates the authoritative command path from read-optimized query models.

~~~mermaid
flowchart TD
    Client --> CommandAPI["Command API"]
    CommandAPI --> WriteDB["Authoritative write model"]
    WriteDB --> Stream["Outbox / Change stream"]
    Stream --> Projector
    Projector --> ReadDB["Denormalized read model"]
    Client --> QueryAPI["Query API"]
    QueryAPI --> ReadDB
~~~

### 18.1. Benefits

- Write model prioritizes invariants and transactions.
- Read model prioritizes queries, sorting, filtering, and search.
- Choose storage tailored to each path.
- Scale reads independently from writes.

### 18.2. Trade-offs

- Eventual lag between write and read.
- Must handle rebuilds and catch-up.
- More complex event contracts and versioning.
- Additional operational overhead for brokers/indexers.
- End-to-end testing is harder than with a single database.

### 18.3. Not every project needs physical CQRS

A small application can use one MongoDB collection with indexes for both reads and writes. Splitting write and search stores purely for architectural trends can cost more than it returns.

### 18.4. Queries must not arbitrarily mutate the source

If the Query API needs a modification, it issues a command to the owner. Do not edit a search document and expect the source to update.

## 19. Event Sourcing: When Events Are the Authoritative Source

In **event sourcing**, the authoritative source for an aggregate can be an immutable, ordered sequence of domain events:

~~~text
OrderCreated(O101)
ItemAdded(O101,P501,2)
OrderConfirmed(O101)
OrderCancelled(O101)
~~~

Current state is reconstructed by applying events in order through the aggregate logic.

### 19.1. Authoritative event log differs from CDC log

- **Authoritative event store:** Domain events are the primary persistence model.
- **CDC log:** Records committed changes from another source.
- **Message broker:** Transports events; does not itself guarantee long-term retention for full rebuilds.

If the event store is canonical, you must guarantee retention, ordering, versioning, snapshots, and disaster recovery.

### 19.2. Snapshots are derived, yet speed up reads

~~~text
Authoritative Event Log -> CurrentOrderState snapshot
~~~

Snapshots avoid replaying millions of events on every GET. Do not delete events in disregard of retention, regulatory requirements, and recovery capability.

### 19.3. Commands differ from events

~~~text
Command: CancelOrder(O101)    (can be rejected)
Event:   OrderCancelled(O101) (a fact that has happened)
~~~

Do not emit `OrderCancelled` before the owner decides to cancel; if the command commit fails, an early event tells a lie.

### 19.4. Replays must not trigger external side effects

Replaying events to rebuild search must not automatically resend emails, capture payments, or call external systems. Separate **pure projection handlers** from process managers with side effects.

## 20. MongoDB as Authoritative Source, Elasticsearch as Search Projection

Suppose the Product Service owns the `Products` collection:

~~~json
{
  "_id": "P501",
  "tenantId": "T17",
  "title": "Mechanical keyboard",
  "description": "Keyboard with switch ...",
  "priceMinor": 1200000,
  "currency": "VND",
  "version": 18,
  "deleted": false
}
~~~

### 20.1. Product update command

Edits to title, description, and price belong to their respective domain owners. Assuming the Product Service owns all three fields in this simplified example, the write path is:

~~~text
Admin -> Product Service -> MongoDB Product
                                  |
                                  v
                              Change stream
                                  |
                                  v
                         Search indexer -> Search document
~~~

### 20.2. Source and projection have different schemas

The source document contains fields for domain invariants. The search index may contain:

~~~json
{
  "productId": "P501",
  "title": "Mechanical keyboard",
  "searchTokens": ["mechanical", "keyboard"],
  "priceMinor": 1200000,
  "isSearchable": true,
  "sourceVersion": 18
}
~~~

Search tokens, analyzers, or ranking fields are artifacts of the search pipeline and do not have to live in the canonical Product document.

### 20.3. MongoDB change stream

An application can subscribe to changes at the collection, database, or cluster scope depending on supported configuration, using resume tokens and MongoDB's resume rules.

However:

- Resume tokens only work while change history remains retained/available.
- Deletes must be handled.
- Update events may not carry the full document depending on configuration.
- A source snapshot/backfill must align accurately with the stream to avoid losing changes.

### 20.4. Do not let the search index be where prices are edited

If an admin edits a price via the Search API without the Product Service receiving a command, the two stores diverge. The search document is derived only; price edits must go through the authority, after which the indexing pipeline updates the index.

### 20.5. Search queries differ from inventory confirmation

Search may return product `P501` as available based on its snapshot. At checkout, the Inventory owner must still confirm stock/reservation. A search result is not a placement decision.

### 20.6. Reindexing with aliases

When changing index analyzers or schemas:

~~~text
products-v1 (serving)
products-v2 (building)
~~~

Build v2 from a source snapshot and replay changes up to a sufficiently fresh watermark; reconcile counts, versions, and sample queries; then switch the read alias using the search engine's mechanism.

Do not delete v1 immediately before verifying v2 completeness and keeping a rollback window.

## 21. DynamoDB as Authoritative Store, Redis as Cache

A service manages a workflow:

~~~text
PK = ORDER#O101
status = CONFIRMED
version = 8
~~~

### 21.1. Write via conditional update

Order Service pseudocode:

~~~text
Update order O101
SET status=CONFIRMED, version=8
IF version=7 AND status=DRAFT
~~~

The application does not update Redis first and treat the change as confirmed. The command must commit in DynamoDB under the chosen semantics.

### 21.2. DynamoDB Streams

Streams can supply change records to consumers under the appropriate configuration, used for invalidation or updating projections.

### 21.3. Cache-aside

~~~text
GET order summary:
    try Redis
    if miss:
        query Order owner via API
        cache result with appropriate version/TTL
~~~

This read path works when the API permits staleness per policy.

### 21.4. Race between invalidation and repopulation

~~~text
t1 Reader misses cache, reads source v7.
t2 Writer commits source v8, invalidates cache.
t3 Reader sets cache v7 after invalidation.
~~~

TTL does not prevent the cache from being repopulated with an older version. Mitigations include version-aware cache CAS, tokens/generations, ordered write-through protocols, or explicitly bounding acceptable staleness.

### 21.5. Strong reads only where supported

Do not assume a DynamoDB GSI query will see the latest write. GSIs have eventual consistency; if you must confirm the latest order version, read from the authoritative source or an appropriate strongly consistent API path.

### 21.6. Multi-Region

When using Global Tables in eventual mode, concurrent writes across Regions have specific conflict semantics. You must define the **authority for global business facts** rather than letting last-writer-wins pick a winner when inventory or usernames require uniqueness.

## 22. Cassandra/ScyllaDB and Derived Query Tables

In wide-column NoSQL, a single fact is often represented across multiple tables to serve different access patterns:

~~~text
orders_by_id
orders_by_customer
orders_by_day
~~~

### 22.1. Not every table is an owner

Suppose Order Service is authoritative for Order `O101`. The tables `orders_by_customer` and `orders_by_day` can be query tables/projections, even though they reside in the same Cassandra cluster.

**Sharing the same physical engine does not turn every copy into an independent source.**

### 22.2. Simplified schema example

~~~sql
CREATE TABLE orders_by_id (
  tenant_id text,
  order_id text,
  customer_id text,
  status text,
  total_minor bigint,
  version bigint,
  PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE orders_by_customer (
  tenant_id text,
  customer_id text,
  created_at timestamp,
  order_id text,
  status text,
  total_minor bigint,
  source_version bigint,
  PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
);
~~~

### 22.3. Two writes are not automatically atomic

If the application succeeds writing `orders_by_id` and fails before writing `orders_by_customer`, the read model lags or diverges.

Do not infer from sharing a Cassandra cluster that a multi-partition batch creates an ACID transaction like a relational database. You must distinguish batch atomicity, logged batches, isolation, and LWT semantics within their actual scope.

### 22.4. One authoritative decider and repair

Choose an authoritative state or event store/command layer, then maintain a mechanism to propagate changes and rebuild query tables. If a projection corrupts, reconcile it from the authoritative source.

### 22.5. Cassandra LWT does not make all projections serializable

A conditional mutation for a unique claim in one partition does not automatically keep `orders_by_customer` or analytics tables synchronized. Transaction boundaries and idempotency remain essential.

## 23. Redis: Cache, Queue, Counter, or Authoritative Source?

Redis is commonly used as a cache, yet not everything in Redis is always derived.

### 23.1. Redis as a cache

~~~text
Customer DB authoritative -> Redis customer:U101
~~~

Values can expire via TTL and be rebuilt from the source.

### 23.2. Redis as a source of ephemeral state

An application may decide that Redis holds authoritative state within a bounded scope, such as an admission-control bucket or temporary session, **only if durability, failover, eviction, and consistency contracts genuinely meet requirements**.

Do not assume Redis is always a cache or always a source; classify each key/namespace explicitly.

### 23.3. Counters in Redis

If Redis stores `viewCount` while an event log is the replayable source, the Redis counter is a projection.

If no other source can recreate the count after losing Redis, it is in practice acting as an authoritative state, regardless of whether docs label it a cache. The architecture must account for the durability risk.

### 23.4. Redis Streams

A stream can buffer or transport events, yet it does not automatically qualify as an authoritative event store for multi-year history unless retention, persistence, replication, consumer state, and recovery are guaranteed.

### 23.5. Never let cache decide business rules without the source

If the Checkout API reads Inventory from Redis and commits success without checking the authoritative source, an outage or stale cache can cause overselling. That is an authority design flaw, not merely a TTL bug.

## 24. Elasticsearch/OpenSearch Is a Read Model for Search, Not a Default General-Purpose Database

### 24.1. Optimized for search

An index can flatten/denormalize:

~~~json
{
  "orderId": "O101",
  "customerName": "An",
  "productTitles": ["Mechanical keyboard"],
  "status": "CONFIRMED",
  "sourceVersion": 8
}
~~~

This makes full-text search and filtering fast, though `customerName` may be a snapshot from the Customer owner rather than a field owned directly by Order.

### 24.2. Refresh latency

A committed source write does not mean the search document is immediately visible; indexing, refresh intervals, replicas, and CDC all introduce latency.

### 24.3. Versioned update rules

If v9 arrives before v8, the indexer must ensure v8 does not overwrite v9. Use conditional version control or projection state logic matching the indexing mechanism.

### 24.4. Index aliases and rebuilds

Keep index v1 serving users, build v2 in the background, catch up the stream, reconcile, switch the alias, and then clean up v1 per plan. Avoid downtime or half-built indexes.

### 24.5. Is search the source of truth for relevance scores?

The search engine can be the authoritative system for **ranking output** under a given index/analyzer/model version at query time, while never being the source for product prices or payment settlement.

**Ownership must be evaluated per type of fact**, rather than mechanically labeling "all of Elasticsearch is derived" for every use case.

## 25. Cross-Service Read Models: One Document, Multiple Sources

A Dashboard API wants to return:

~~~json
{
  "orderId": "O101",
  "status": "CONFIRMED",
  "paymentStatus": "CAPTURED",
  "shippingStatus": "IN_TRANSIT",
  "customerName": "An"
}
~~~

Sources:

~~~text
Order Service       -> status
Payment Service     -> paymentStatus
Shipping Service    -> shippingStatus
Customer Service    -> customerName
~~~

### 25.1. An aggregated read model does not become owner of all fields

A document may combine many fields, yet commands changing payment, shipping, and profile still belong to their respective owners.

### 25.2. A view may be temporarily inconsistent across sources

~~~text
Order version 8: CONFIRMED
Payment version 5: CAPTURED
Shipping version 2: LABEL_CREATED
~~~

At the moment `PaymentCaptured` arrives, the Shipping projection may not have caught up yet. This can be a valid intermediate state if the UI presents it clearly.

### 25.3. Do not infer one field from another arrival

A search projector should not automatically flip `shippingStatus` to `SHIPPED` upon seeing `paymentStatus=CAPTURED`, unless an authoritative business rule and event/command protocol explicitly allow it.

### 25.4. Version vectors and provenance

Store:

~~~json
{
  "orderId": "O101",
  "sourceVersions": {
    "order": 8,
    "payment": 5,
    "shipping": 2,
    "customer": 12
  },
  "projectedAt": "2026-11-14T03:25:00Z"
}
~~~

This reveals which consumer is lagging; it does not automatically yield an atomic snapshot across services.

### 25.5. Timestamps and versions need clear semantics

`projectedAt` is when the worker updated the view, not when the business owner committed the data. Use source commit positions/versions to measure **authoritative data freshness**.

## 26. Offline Clients Are a Special Kind of Derived Store

### 26.1. Mobile cache

A mobile app may store:

~~~text
Customer profile v12
Order history snapshot
Pending edits
~~~

While offline, the user edits their address:

~~~text
LOCAL pending command ChangeAddress(...)
~~~

**A pending command is not a canonical change** until the owner confirms it.

### 26.2. Sync on reconnect

~~~text
Client reconnects
 -> sends operationId + expectedVersion
 -> owner accepts/rejects/returns conflict
 -> client updates local projection
~~~

### 26.3. Conflict resolution

If the server profile is already v13 while the client edited based on v12, you need merge rules or optimistic concurrency. Last-write-wins using a phone with a skewed clock can drop changes.

### 26.4. Local-first exceptions

Some collaborative apps use a CRDT/multi-writer model allowing multiple devices to contribute truth via a merge protocol. In that case, authority lies in **the protocol and authorized actors**, rather than a single primary DB.

Do not force a single-writer model onto every app; explicitly document consistency, conflict resolution, and owner permissions.

## 27. Java: Modeling Source Commands and Event Projectors

A conceptual Java structure:

~~~java
import java.time.Instant;

public record OrderConfirmedEvent(
        String eventId,
        String tenantId,
        String orderId,
        long aggregateVersion,
        Instant occurredAt,
        long totalMinor,
        String currency
) {}

public record ConfirmOrderCommand(
        String operationId,
        String tenantId,
        String orderId,
        long expectedVersion
) {}
~~~

### 27.1. Owner executes the command

~~~java
public interface OrderCommandService {
    // Implementation must validate invariants and persist the event
    // together with the canonical change in an appropriate transaction.
    void confirm(ConfirmOrderCommand command);
}
~~~

### 27.2. Projector only writes the derived store

~~~java
public interface OrderSearchProjection {
    void upsertIfNewer(OrderConfirmedEvent event);
}
~~~

An example implementation:

~~~java
public final class OrderSearchProjector {
    private final OrderSearchProjection index;

    public OrderSearchProjector(OrderSearchProjection index) {
        this.index = index;
    }

    public void onEvent(OrderConfirmedEvent event) {
        index.upsertIfNewer(event);
    }
}
~~~

### 27.3. Conditional upsert must be atomic

Pseudocode:

~~~text
upsertIfNewer(event):
    ATOMICALLY:
        storedVersion = index.getVersion(event.orderId)
        if event.aggregateVersion <= storedVersion:
            return ALREADY_APPLIED
        index.replace(event.orderId, toSearchDocument(event))
    return APPLIED
~~~

If `getVersion` and `replace` are two separate requests, workers A and B can race. You must use the destination's version-control/atomic-update API or serialize per aggregate appropriately.

### 27.4. Handling delta events

If an event only states `ItemAdded(quantity=2)`, upserting from a single event cannot build the whole Order document; the projector must apply events in exact sequence or fetch a canonical snapshot.

### 27.5. Do not place business commands inside projectors

A projection handler must not call payment capture or `CancelOrder` during replay, unless it is a dedicated process manager designed with idempotency and clear business responsibility.

## 28. Rebuilding Projections: Derived Data Must Have a Recovery Path

### 28.1. Why rebuildability is an architectural feature

A search index gets deleted by mistake, an analyzer changes, a cache schema evolves, or a warehouse job has a bug. If a projection is truly derived, the system must answer:

> From which authoritative data and change history, and via what procedure, do we rebuild the projection completely and cut it over to serving without losing updates that occur during the rebuild?

If there is no answer, the projection may have become the **sole source for part of the data**, contradicting the intended architecture.

### 28.2. Rebuilding with snapshot + change stream

A procedure:

~~~text
t0 Capture consistent source snapshot at watermark W.
t1 Start/retain CDC consumption from W.
t2 Build products-index-v2 from snapshot.
t3 Apply events after W to v2.
t4 Wait until v2 caught up to required watermark.
t5 Validate coverage, versions and representative queries.
t6 Atomically switch read alias to v2.
t7 Keep v1 for rollback window.
t8 Cleanup v1 after verification.
~~~

Some engines do not support a system-wide snapshot at a single instant; you need a protocol coordinating watermarks, per-partition offsets, or appropriate scan/catch-up mechanisms.

### 28.3. Generation numbering

~~~text
Projection generation=7 (old)
Projection generation=8 (building)
~~~

Adding generations separates v1/v2 data and prevents a worker running an old schema from writing into the new index.

### 28.4. Rebuilds must not trigger side effects

Replaying events to rebuild search or a warehouse must not resend SMS messages, emails, or charges. Handlers must be classified:

- Pure projections can be replayed.
- Process managers with side effects need separate workflows.

### 28.5. What if the source lacks history?

If the source only holds **current state** and does not retain old price history, the warehouse cannot recreate all historical revenues/snapshots simply by scanning current state.

To rebuild history, you need authoritative historical facts, event logs, backups, or appropriate retention. Do not advertise "every projection can be rebuilt" when the original information has been lost.

### 28.6. Tombstone data

If an old snapshot contains record `P101` and that record is later deleted, projector v2 must receive the delete/tombstone. Replaying only upserts can resurrect `P101` in the index.

## 29. Reconciliation: Comparing the Authoritative Source with Projections

### 29.1. Event pipelines are not immune to failure

Even with publisher/consumer retries, you can still encounter:

- Mapper bugs dropping fields.
- Events dropped due to retention expiry.
- A worker skipping a poison message.
- An indexer using the wrong schema.
- Consumers applying updates out of order.
- Stale records lingering in a projection after deletion at the source.

Therefore **independent reconciliation** is needed rather than trusting `consumer lag=0` alone.

### 29.2. Reconciliation by key/version

A verification batch:

~~~text
For each canonical key K:
    canonical = owner.get(K)
    projected = search.get(K)
    compare business fields and sourceVersion
~~~

Do not compare search-only fields such as analyzer tokens against nonexistent source fields.

### 29.3. Checksums

Large systems can compute checksums by bucket or range from canonical representations:

~~~text
Bucket 0:
    source count=10,000
    projection count=10,000
    source hash=H1
    projection hash=H1
~~~

Matching counts **are not enough**; two different sets can have the same count. Hashes/checksums should use consistent canonicalization, ordering, and field selection rules.

### 29.4. Reconciliation needs a watermark

If the source is ahead of the projection within the freshness contract, an instantaneous comparison may see valid mismatches.

For example:

~~~text
Source committed watermark: W105
Search applied watermark:   W100
~~~

Do not flag entries from W101..W105 as data corruption before the allowed lag window expires. However, if W100 fails to advance for 30 minutes, that indicates lag.

### 29.5. Authoritative repair

If a search document is wrong:

~~~text
Read canonical state -> reproject -> upsert search
~~~

If canonical state is wrong, do not treat an eventually consistent search document as sole proof and overwrite the source backward. Use a domain correction command with auditability.

### 29.6. Bounded repair automation

Bulk repairs must not trigger a retry storm or delete valid data due to a buggy comparator. Include dry runs, sampling, rate limits, and audit trails.

## 30. Freshness: Expressing "Correct Yet Delayed" Measurably

### 30.1. Types of latency

~~~text
Source commit time
   |
   v
CDC captured
   |
   v
Event published
   |
   v
Consumer applied
   |
   v
Search refreshed / data visible to user
~~~

Do not measure only consumer ACK time if search has not refreshed and users cannot yet see the document.

### 30.2. Freshness lag

One metric:

\[
\text{ProjectionLagSeconds}
=\text{observed visible time}-\text{source commit time}.
\]

When a consumer has no new data, use an appropriate watermark/heartbeat to measure lag; measuring only the time since the last event can yield overly optimistic numbers.

### 30.3. Example SLOs

~~~text
Search product updates:
  99% visible within 15 seconds under normal conditions.

Order confirmation:
  canonical write ACK after source commit.

Payment settlement:
  status endpoint reads authoritative Payment state.

Warehouse:
  previous UTC day's report ready by 06:00 UTC.
~~~

Illustrative SLOs differ by **business impact**; do not apply one blanket target to every projection.

### 30.4. Returning `dataAsOf`

A dashboard can expose:

~~~json
{
  "revenueMinor": 250000000,
  "currency": "VND",
  "dataAsOf": "2026-11-14T02:00:00Z",
  "isPartial": false
}
~~~

`dataAsOf` must have real meaning: event-time watermark, snapshot cutoff, or the point through which source data is complete—not merely when the UI rendered.

### 30.5. User-facing stale indicators

When an index lags:

~~~text
Search results may not yet include changes from the last few minutes.
~~~

Transparency is better than silently showing a missing order and concluding it was never paid.

## 31. Reading Multiple Sources: Synchronous API Calls or Precompute?

### 31.1. Synchronous API composition

An `OrderSummary` endpoint calls four services:

~~~text
Order
Payment
Shipping
Customer
~~~

Pros:

- Close to source state if each API is fresh enough.
- No durable projection required.

Cons:

- Network fan-out.
- Tail latency depends on the slowest dependency.
- Partial failures are complex.
- No automatic atomic snapshot across calls.

### 31.2. Materialized read model

A projector updates one document from events emitted by the four services. The read path is fast and tolerates transient source outages better, though data can lag and requires rebuilds.

### 31.3. Choosing based on requirements

| Requirement | Option to consider |
|---|---|
| Fast list view of 100 orders | Materialized `OrderSummary` |
| Confirming a payment that just happened | Authoritative Payment API |
| Product catalog pages | Search/cache |
| End-of-day reports | Warehouse |
| Viewing a just-edited profile | Session/strong source read or version-aware cache |
| Multi-domain dashboard | Projection with source versions and lag |

### 31.4. Hybrid

An API can serve most fields from a read model while querying the authoritative owner for a few business-critical fields (such as payment status) when the user performs a sensitive action.

### 31.5. Do not fan out to unbounded sources

API composition requires deadlines, bounded concurrency, timeouts, and partial-result semantics. Being a read path does not justify fanning out to 100 services per request.

## 32. Ownership in Sagas and Multi-Step Workflows

An order workflow:

~~~text
OrderCreated
 -> ReserveInventory
 -> CapturePayment
 -> ArrangeShipment
~~~

No single service necessarily owns all business state of the other services.

### 32.1. The Saga orchestrator owns workflow state

The orchestrator may store:

~~~text
OrderCheckoutWorkflow O101:
  inventoryReservationId=R501
  paymentIntentId=P901
  workflowStatus=PAYMENT_PENDING
~~~

It is the source of truth for **workflow/orchestration progress**, without replacing the Inventory owner for stock counts or the Payment owner for settlement.

### 32.2. Commands and events

~~~text
Orchestrator -> ReserveStock command
Inventory -> StockReserved event
Orchestrator -> CapturePayment command
Payment -> PaymentCaptured event
~~~

You must have correlation/causation IDs, operation IDs, retries, and terminal failure handling.

### 32.3. Compensation is not ACID rollback

If `PaymentCaptured` succeeds but shipping fails, a refund is a **new compensating command** with its own audit trail, latency, and side effects. Do not delete the `PaymentCaptured` record and pretend payment never happened.

### 32.4. Saga read models

`OrderSummary` can display:

~~~text
checkoutStatus=PROCESSING
paymentStatus=CAPTURED
shippingStatus=PENDING
~~~

It must reflect known domain facts rather than guessing that all steps succeeded from a single summary boolean flag.

## 33. Deletion, Anonymization, and Sensitive Data Across Multiple Stores

### 33.1. Deleting at the source does not delete projections

~~~text
Customer Service deletes/erases profile.
Search still holds customerName.
Redis cache still holds old profile.
Warehouse dimension still holds email.
Mobile offline copy remains.
~~~

A valid deletion at the source may still fail system-wide data erasure requirements.

### 33.2. Delete propagation

Inventory all recipients of sensitive data:

- Authoritative canonical store.
- Read replicas/backups per policy.
- Redis/CDN caches.
- Search indexes.
- Warehouse/data lake.
- Event logs/queues.
- Exports and mobile/offline copies where controllable.

Each location needs retention, deletion/anonymization, and audit contracts.

### 33.3. Tombstones and generations

A delete event can carry:

~~~json
{
  "eventType": "CustomerErased",
  "customerId": "U101",
  "aggregateVersion": 37,
  "eraseGeneration": 5
}
~~~

If a consumer later receives a stale update from version 36, it must not resurrect erased data.

### 33.4. Rebuilds can resurrect deleted data

If search rebuilds from a snapshot taken prior to deletion without replaying tombstones or applying an erasure manifest, deleted data can reappear.

Do not design erasure as a single `DELETE` and ignore rebuild/replay paths.

### 33.5. Legal holds and policy exemptions

Some systems have statutory retention obligations for transactions while personal data must be minimized or anonymized per policy. Do not wipe an entire payment ledger over a generic request; define clear policies and legal owners.

### 33.6. Data minimization

Projections should only store needed fields; reducing the number of stores holding PII shrinks the erasure surface, access risk, and compliance cost.

### 33.7. Authorization on read models

A search index may hold multi-tenant data. The Query API must still enforce tenant scoping and authorization; a client must not be able to pass an arbitrary `tenantId` and read another tenant's documents.

## 34. Data Lineage and Ownership Catalog

An internal metadata table:

| Data product | Owner | Upstream | Downstream | Contract | Rebuild |
|---|---|---|---|---|---|
| Orders canonical | Order Service | Commands | Order events | Order schema v3 | Backups + recovery |
| Orders search | Search team | Orders/outbox | Search API | Projection v2 | Snapshot + events |
| Orders cache | API team | Order API | GET endpoints | TTL/version | Cache refill |
| Revenue facts | Analytics | Orders + Payments | BI | KPI definition | Historical events |
| Customer profile | Customer Service | Customer commands | Cache/search | Customer v4 | Backup/event history |

### 34.1. More than just a source name is needed

The catalog can record:

- Data owner and on-call team.
- Canonical identifier.
- Event/API schema version.
- Freshness SLO.
- Allowed consumers and PII classification.
- Retention and delete propagation.
- Backfill/rebuild instructions.
- Recovery point/watermark.
- Where business invariants are enforced.

### 34.2. Avoiding "shadow integration"

A team reading another service's internal tables directly and maintaining an undocumented copy creates coupling and breakage when the source schema changes.

Prefer public APIs, data contracts, or events published by the owner; if direct reads are unavoidable, establish explicit contracts, permissions, and accountability.

### 34.3. A schema registry is not data authority

A registry manages schemas and compatibility; it does not decide which business facts are true. A valid schema does not prove a `PaymentCaptured` event is authentic if the producer is unverified.

### 34.4. Testable data contracts

Constraints:

~~~text
aggregateId not null
aggregateVersion monotonically increases per aggregate
currency always provided with amountMinor
eventId globally unique within producer namespace
delete events contain enough key/version metadata
~~~

Consumers can validate these to prevent silently ingesting corrupted data into projections.

## 35. Migrating the System of Record: Authority Migration

Suppose Customer Service wants to migrate its source from MongoDB to DynamoDB.

### 35.1. Risk of two sources accepting writes simultaneously

~~~text
Old MongoDB accepts update email=A.
New DynamoDB accepts update email=B.
Both report success.
~~~

Without a single decision authority or conflict protocol, you create **split authority**. Eventual sync cannot guarantee the right business fact wins.

### 35.2. Expand–migrate–cutover roadmap

An approach:

~~~text
1. Define canonical API and data contract.
2. Prepare DynamoDB schema and projection.
3. Snapshot/backfill from MongoDB at watermark W.
4. Stream/replay MongoDB changes after W into DynamoDB.
5. Shadow reads / compare results, do not change authority yet.
6. Fence old writers and cut over one authoritative write path.
7. Route new commands to new owner/backend.
8. Keep reconciliation and rollback protocol for an agreed window.
9. Retire old source write permissions after validation.
~~~

### 35.3. Shadow reads

Read old and new in parallel to compare outputs:

~~~text
Production response: Old source result.
Shadow response: New candidate result.
Compare versions/fields/latency.
~~~

Shadow reads must not cause mutations. If results differ due to replication lag within the allowed window, reconcile against watermarks before reporting mismatches.

### 35.4. Cutover requires fencing

If an old process still holds a connection to MongoDB, after cutover it must not continue committing commands whose authority moved to DynamoDB. Use owner epochs, permission revocation, routing switches, and protocols guaranteeing no valid old writer remains.

### 35.5. Rollback is harder than flipping a route

If DynamoDB accepts new writes after cutover, rolling back to MongoDB requires replaying those new changes or an authoritative recovery mechanism—not simply pointing DNS/API routes back to the old backend.

### 35.6. Schema migration differs from owner migration

You can swap internal databases while **Customer Service remains the authority**; that is a storage backend migration. Or you can transfer email verification ownership from Customer Service to Identity Service; that is a **bounded-context/domain-ownership change** requiring updated commands, events, and ACLs.

## 36. Failure Modes of Authoritative-Source and Derived Architectures

### 36.1. Source commit succeeds, publisher fails

~~~text
Order canonical state = v8
Outbox event still pending
Search = v7
~~~

This requires publisher retry/backlog catch-up; do not roll back the source just because search has not received it if the contract does not require synchronous indexing.

### 36.2. Publisher sends duplicates

~~~text
EVT-O101-8 delivered twice
~~~

Consumers need idempotent updates. Delivering twice does not mean confirming the Order twice.

### 36.3. Events arrive out of order

~~~text
Index receives v9 then v8
~~~

Version-aware apply prevents v8 from overwriting v9; delta events require gap detection.

### 36.4. Search loses the entire index

If the source and history suffice, run a v2 rebuild from snapshots/events and cut over the alias. During the rebuild, you may fall back to source queries for limited features without promising full-text parity if the source does not support it.

### 36.5. Source outage while cache remains up

Read caches can serve stale data per contract; commands needing authoritative decisions may become temporarily unavailable. Do not let caches allocate inventory just to keep HTTP success rates high.

### 36.6. Buggy projection with event lag=0

The consumer reports processing every message, yet a mapper drops `totalMinor` or misinterprets currency. Content reconciliation and contract tests are needed, not just lag metrics.

### 36.7. Consumer misses the retention window

If a CDC token expires, resuming fails. Do not jump straight to `latest` and report healthy while silently losing thousands of mutations. Switch to a repair/resnapshot workflow with a grounded new checkpoint.

### 36.8. Delete after snapshot but before cutover

If a rebuild drops tombstones for erased users, the new search index resurrects them. Cutover must verify erasure propagation and event watermarks.

### 36.9. Multi-owner field race

CRM and Customer Service both edit phone numbers in two different stores. A last-write-wins sync job can overwrite valid changes. The root fix is assigning field ownership or a contracted conflict-resolution protocol—not increasing sync frequency.

### 36.10. Schema evolution breaks projections

A producer renames `totalMinor` to `totalDecimal` in a new event; old consumers still read `totalMinor` defaulting to 0. Pipelines may report success while warehouse revenue drops erroneously. Compatibility tests, versioned consumers, and data anomaly alerts are required.

## 37. Metrics for Each Component

| Component | Metric / signal | Meaning |
|---|---|---|
| Source command | Success/reject/timeout, p99, conditional conflicts | Is the authority still processing properly |
| Source storage | Durability, replica/quorum health, capacity | Data loss / availability risk |
| Outbox | Pending count, oldest pending age, publish retries | Events committed but not yet published |
| CDC | Capture lag, expired token, checkpoint age | Lagging or risking replay-window expiry |
| Broker | Consumer lag per partition, DLQ count | Has downstream caught up |
| Search projector | Applied version, failures, indexing lag, refresh lag | Is data searchable yet |
| Cache | Hit rate, stale hit, invalidation lag, eviction | How stale are reads |
| Warehouse | Event-time watermark, load completion, correction count | Up to what point are KPIs complete |
| Reconciliation | Mismatch count/percentage, repair backlog | Is derived data accurate |
| Rebuild | Snapshot completion, replay lag, coverage | Is the new index ready for cutover |
| Privacy | Erasure pending, last deletion age, failed deletes | Where sensitive data still lingers |
| User journey | Incorrect status reports, missing search results, stale-visible duration | Actual impact on users |

### 37.1. Split latency by stage

~~~text
Source commit -> outbox publish
Outbox publish -> consumer receive
Consumer receive -> index commit
Index commit -> search visible
~~~

When search is slow, knowing exactly which stage causes lag beats staring at a single end-to-end metric.

### 37.2. Per-partition watermarks

A consumer has 16 stream partitions. 15 partitions have reached W1000 while partition 7 is stuck at W500. An average metric hides severe shard lag.

Projection-wide watermarks must be defined carefully—for example, minimum progress across relevant partitions—rather than taking the max checkpoint and claiming all data is fresh.

### 37.3. SLOs by business criticality

Search suggestions may tolerate several seconds of lag; payment status must be much tighter. Do not share one freshness SLO across the whole system merely for dashboard convenience.

### 37.4. Alert on data correctness

Add alerts for:

~~~text
source/projection mismatch over threshold
delete not propagated by policy deadline
unrecoverable event gap
rebuild v2 behind cutoff watermark
payment projection showing terminal state inconsistent with ledger
~~~

### 37.5. Do not leak PII in telemetry

Do not put emails, raw phone numbers, or credentials into high-cardinality labels or free-form logs. Use authorized identifiers, appropriate hashing/anonymization, and bounded retention.

## 38. Questions to Ask When Two Systems Report Different Data

A good investigation does not begin with "sync both to the latest copy." Ask:

1. Are the two systems describing the **same business fact** or two point-in-time snapshots?
2. Which service and command hold authority for that fact?
3. What version/watermark has the source committed?
4. Up to what point has the projection applied?
5. Is the delay within the permitted SLO?
6. Are any events missing, duplicated, delayed, or reordered?
7. Does the projection transform fields according to contract?
8. Is there a delete/tombstone or erasure policy involved?
9. Did an unauthorized service write directly to the projection or source?
10. Should repair flow from source to projection, or is a domain correction command needed?

For example:

~~~text
Canonical Order v10: REFUNDED
Search Order v9:    PAID
Payment Ledger v7: REFUNDED
~~~

If Search's applied watermark is still missing Order v10 and remains within the lag budget, it is a **stale projection**. If Search reports v10 yet still says `PAID`, it is likely a **mapping bug or field-ownership error**; investigate and reproject.

## 39. Decision Matrix for Choosing a Derived Store

| Need | Suitable store | Trade-offs / requirements |
|---|---|---|
| Cache popular profiles | Redis or in-process cache | TTL/invalidation, stale reads |
| Full-text search | Elasticsearch/OpenSearch | Async indexing, rebuilds |
| Query by customer/createdAt | Denormalized NoSQL table | Extra writes, ordering, fan-out |
| Historical revenue dashboards | Warehouse/lake | ETL delay, KPI definitions |
| Frequently updated top products | Streaming aggregate/read model | Dedup, watermarks |
| Offline mobile | Local store + sync queue | Conflicts, pending commands |
| Unique decision | Authoritative conditional store | Do not rely on search/cache |
| Payment ledger | Source with suitable invariants/durability | Audit, reconciliation |
| Multi-service summary | CQRS projection/API composition | Freshness vs. network fan-out |
| Store immutable domain events | Event store with contract | Retention, replay, schema evolution |

### 39.1. One source can have multiple read models

~~~text
Order source
  -> orders_by_customer
  -> orders_by_status
  -> order_search_index
  -> revenue_warehouse
  -> customer_order_cache
~~~

Each projection optimizes one query pattern; do not promote it to owner simply because APIs read from it heavily.

### 39.2. Avoid adding stores unnecessarily

A low-volume system with simple queries can use a single database with proper indexes. Factor in the costs of event buses, indexers, backfills, on-call support, and data governance before introducing extra NoSQL systems.

## 40. When Authority Is a Protocol Rather Than One Machine

### 40.1. Leader/quorum in a database

A NoSQL system has multiple replicas, yet authority can be established through a leader/quorum—meaning no single physical node permanently holds the truth.

~~~text
Business owner = Order Service
Canonical state = replicated database group
Write authority = leader/quorum protocol
~~~

When a leader fails over, the service owner and canonical dataset remain intact; only physical coordination shifts nodes.

### 40.2. Intentional multi-source truth?

Some multi-master/CRDT architectures allow multiple replicas to accept concurrent writes and merge via a protocol. You cannot simply "pick one DB as source"; instead define:

- Which actors are permitted to create changes.
- Merge/causal-ordering rules.
- Conflict resolution.
- Which invariants can be preserved vs. which require coordination.
- Read/write permissions and partition limits.

### 40.3. Do not assume CRDTs solve every business constraint

Two users claiming the same username or booking the last seat cannot simply merge arbitrarily and consider both confirmed. Some invariants still require coordination, quotas, or escrow.

### 40.4. Authority across handoff epochs

During a migration:

~~~text
Before cutover epoch 41: old write path authoritative.
After cutover epoch 42:  new write path authoritative.
~~~

Epochs/fencing and routing policies must prevent both paths from simultaneously accepting authoritative writes.

## 41. Data Correctness vs. Operational Availability

### 41.1. Projections stay up when the source fails

Search can continue serving slightly stale data so users can browse products. This is **graceful degradation** if the API tolerates staleness.

### 41.2. Commands must not infer from cached data

If the Inventory source loses quorum, checkout may need to temporarily reject new reservations to avoid overselling, even while Search and Redis still respond fast.

### 41.3. Fail-open or fail-closed?

| Situation | Option typically worth considering |
|---|---|
| Reading product descriptions | Allow staleness with indicator |
| Search suggestions | Can use older index |
| Booking the last ticket | Fail-closed if owner cannot verify |
| Transferring money | Do not confirm if outcome is unclear |
| Warehouse lagging | Mark report partial/as-of |
| Erasing personal data | Do not mark completed while projection erasure is pending |

These are guidelines; specific contracts must be approved by business and risk owners.

### 41.4. Do not accept HTTP 200 as a correctness signal

A Search API returning 200 with stale data is an HTTP success yet may violate its freshness SLO. A Payment API returning 200 based on a wrong cache is a severe business bug.

## 42. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Two services freely writing the same canonical field | Split authority | Single owner/command contract |
| Using a search index to allocate unique usernames | Races due to eventual index | Conditional claim at source |
| Redis stock deciding checkout | Overselling from stale cache | Inventory reservation authority |
| Updating source then search via two calls | Partial failure | Outbox/CDC |
| Publishing events before source commit | Events tell lies | Transactional outbox/domain transaction |
| Treating broker events as domain facts before commit | Consumers trigger wrong side effects | Emit after authoritative decision |
| Consumers replaying side effects during rebuilds | Duplicate emails/charges | Pure projection handlers |
| Projections overwriting in arrival order | State moves backward | Version-aware apply |
| Deduplicating with separate SELECT then UPDATE | Duplicate effects under races | Atomic claim/transaction |
| Dropping tombstones | Deleted data resurrects | Delete propagation/generations |
| Invalidating cache before source commit | Cache reloads stale state | Invalidate after commit + versioning |
| Treating `consumer lag=0` as data correctness | Mapper bugs go undetected | Reconciliation |
| Switching read aliases before index catches up | Missing search results | Watermarks/cutover checks |
| Querying search `NOT_FOUND` after POST to infer non-existence | Double creation | Query authoritative operation status |
| Treating warehouse as the place to fix orders | Loss of authority | Domain correction commands |
| Migrating MongoDB → DynamoDB via dual writes without cutover | Split writes | Snapshot + CDC + fencing |
| Short event-log retention while promising full historical rebuilds | Missing historical data | Historical source/retention |
| Omitting owners from the catalog | Shadow integration | Ownership matrix/lineage |
| Dumping all PII into search/analytics | Expanded leak/erasure surface | Data minimization/access control |
| Multiple DBs with no on-call/rebuild owner | Prolonged incidents | Clear operational ownership |
| Read model joining four sources claiming an atomic snapshot | Misunderstood consistency | Source versions/watermarks |
| Using LWW timestamps for all conflicts | Lost updates/broken invariants | Version/merge protocols |
| Relying solely on TTL to control staleness | Does not prevent all invalidation races | Versioned cache contracts |
| Letting consumers write back to source from another document | Feedback loops | Owner API/commands, ACLs |
| Declaring a "Data Lake" the source of truth for everything | Unclear facts/time/authority | Document ownership per fact |

## 43. Architecture-Level Design Checklist

### 43.1. Ownership

- Is there an owner for each business fact/command?
- Can multiple services freely modify the same field on any entity?
- Where are invariants enforced?
- Are provenance and effective timestamps defined?

### 43.2. Read models

- Which query does each derived store serve?
- Can it be rebuilt from the source or historical logs?
- Are freshness and stale behaviors documented?
- Is sensitive data minimized to only what is necessary?

### 43.3. Change propagation

- Does outbox/CDC have proper durability?
- Are checkpoints, `eventId`, and `aggregateVersion` present?
- Are deletes/tombstones propagated?
- Are duplicates, out-of-order events, and gaps handled?
- Is there a replay/backfill path when exceeding the retention window?

### 43.4. Operations

- Are lag and mismatch dashboards in place?
- Are rebuild, cutover, and rollback runbooks documented?
- Is on-call ownership assigned for projections?
- Are fault-injection tests run to exercise partial failures?

### 43.5. Governance

- Are data lineage and the catalog updated when adding consumers?
- Do ACLs prevent unauthorized direct writes?
- Are PII retention, legal holds, and erasure controlled?
- Are schema/version contracts tested for backward compatibility?

## 44. Exercise 1 — Identifying a Shop's Authoritative Sources

A shop uses:

~~~text
MongoDB: Product, Order
Redis: cached stock, cached product detail
Elasticsearch: product search
DynamoDB: payment workflow state
Warehouse: revenue by day
~~~

Tasks:

1. Assign owners for product name, current price, sellable stock, captured amount, and revenue KPI.
2. Label each store as source, replica, projection, or potentially containing multiple types depending on namespace.
3. Which write path is allowed to modify stock when a customer purchases an item?
4. If Redis `stock=1` while Inventory `source=0`, what must checkout do?
5. Should staff be allowed to edit prices directly from Elasticsearch? Why or why not?

## 45. Exercise 2 — Same Value, Different Points in Time

On Nov 10, a customer buys a product for 110,000 VND. On Nov 14, the list price is 120,000 VND. The search index still displays 115,000 VND due to a pipeline bug.

1. Which price is correct for the Nov 10 invoice?
2. Which price is correct for the current catalog?
3. In what scope is the search index wrong?
4. If the Order Service re-reads the current price and updates historical `OrderLine` records, what are the consequences?
5. Propose fields for price snapshot, currency, `pricingRuleVersion`, and `effectiveAt`.

## 46. Exercise 3 — Dual Write Failure

A service has the code:

~~~text
saveOrderToMongoDB(order)
saveOrderToElasticsearch(order)
return success
~~~

Suppose the MongoDB commit succeeds, and the search index times out.

1. Can the Order be treated as not existing?
2. Should MongoDB be rolled back on the search failure if the contract only requires source commit?
3. What happens if the process crashes before the search step?
4. Propose a transactional outbox or CDC solution.
5. If the outbox publisher emits an event twice, how does the consumer handle it?
6. Sketch the user-visible states when search is slow.

## 47. Exercise 4 — Designing a Transactional Outbox

Order Service needs to:

~~~text
Order O101: DRAFT -> CONFIRMED
Publish OrderConfirmed
~~~

1. Describe the transaction containing both the canonical mutation and the outbox entry.
2. Choose fields for the outbox: `eventId`, `aggregateId`, `version`, `eventType`, `createdAt`.
3. The publisher checkpoints after broker ACK; what does a crash between publish and checkpoint cause?
4. How does the consumer enforce idempotency via `eventId`/`version`?
5. If Order resides in Database A while the outbox is in Database B, is atomicity still automatic?

## 48. Exercise 5 — Out-of-Order Event Arrival

~~~text
Source:
  Order O101 v7 DRAFT
  Order O101 v8 CONFIRMED
  Order O101 v9 CANCELLED

Search receives:
  v9, v8, v9 duplicate
~~~

1. If the projector overwrites in arrival order, how can the final state go wrong?
2. Propose a conditional upsert using `aggregateVersion`.
3. For events carrying full snapshots, how can v9 be handled before v8?
4. If the events are deltas, what must happen when v9 arrives missing v8?
5. Explain why `schemaVersion` is not `aggregateVersion`.

## 49. Exercise 6 — Rebuilding an Index Without Losing Updates

A search index has 10 million documents. You need to change the analyzer, which takes three hours to backfill. During those three hours, products continue to be added, updated, and deleted.

1. How do you use a snapshot and watermark W?
2. During the snapshot scan, which events must be retained?
3. How do you avoid losing DELETEs after the snapshot?
4. When is the new index eligible to serve traffic?
5. How do you switch aliases and handle rollback?
6. Why must you not run replay handlers that have email-sending side effects?

## 50. Exercise 7 — Determining Rebuildability

Three stores:

~~~text
A. Redis customer cache; source Customer DB is intact.
B. Search orders index; source Orders retains current state.
C. Revenue warehouse keeping historical prices; source Orders deleted
   old locked prices and has no event log/backup.
~~~

1. Which store is easiest to rebuild completely?
2. Which store can rebuild current state, though not necessarily history?
3. Which store risks being the sole source for historical facts?
4. If C is deleted, can historical prices be inferred from `Product.currentPrice`?
5. State the retention/history requirements needed to prevent this situation.

## 51. Exercise 8 — Reconciliation

A reconciliation job reports:

~~~text
Source count:           1,000,000
Search count:           1,000,000
Source checksum:        A1
Search checksum:        B7
Consumer applied W1000
Source committed W1000
~~~

1. Does an equal count prove the data is identical?
2. What do differing checksums indicate?
3. Should the source be overwritten with search so the two hashes match?
4. Design a way to locate divergent buckets/keys.
5. If the mismatch came from a mapper changing currency, how do you repair it?

## 52. Exercise 9 — Source Commit and Projection Lag

An order is confirmed at 09:00:00, outbox published at 09:00:01, indexer applied at 09:00:05, and search becomes visible at 09:00:08.

1. How long does source commit → search visible take?
2. If the p99 visibility SLO is under 10 seconds, does this example meet it?
3. Why is measuring only indexer apply at 09:00:05 insufficient?
4. If the user asks right at 09:00:02 whether the order is confirmed, which source should be queried?
5. How should a dashboard display `dataAsOf` so users understand the delay?

## 53. Exercise 10 — Multi-Service Read Model

`OrderSummary` pulls from:

~~~text
Order Service:    O101 v8 CONFIRMED
Payment Service:  P901 v5 CAPTURED
Shipping Service: S801 v2 LABEL_CREATED
Customer Service: U101 v12 displayName=An
~~~

1. Who owns each field of `OrderSummary`?
2. Can the projector directly update the Payment source to fix a join mismatch?
3. Design `sourceVersions`.
4. If Payment v6 `REFUNDED` arrives while Order is still v8 `CONFIRMED`, may it automatically transition Order to `CANCELLED`?
5. Compare synchronous API composition with a materialized read model for a dashboard.

## 54. Exercise 11 — Cassandra Query Tables

An application has:

~~~text
orders_by_id
orders_by_customer
orders_by_day
~~~

1. Why do three tables inside Cassandra not automatically share the same ownership?
2. Choose one canonical operation owner.
3. If writing `orders_by_id` succeeds while `orders_by_customer` fails, how should the system recover?
4. Why is a multi-partition logged batch not automatically equivalent to a general ACID transaction?
5. Propose how to rebuild `orders_by_customer` when the mapper/schema changes.

## 55. Exercise 12 — DynamoDB and Redis

Order v7 is cached. A reader misses the cache and begins loading from the source. A writer transitions Order to v8 and invalidates the cache. The reader finishes late and sets v7 back.

1. Sketch the race timeline.
2. Does a 30-second TTL completely prevent this bug?
3. Propose a version-aware cache update.
4. If the API requires read-your-writes, which read path should it use?
5. If a DynamoDB GSI does not yet reflect v8, can the GSI be used to confirm the commit?

## 56. Exercise 13 — Privacy and Deleted Data

Customer `U101` requests profile deletion. The source has deleted it, yet the search index, warehouse, Redis, and an old backup still hold copies.

1. Build data lineage for `U101`.
2. Which downstream stores require erasure/anonymization per policy?
3. Design a tombstone with `aggregateVersion` and `eraseGeneration`.
4. Why can rebuilding search from an old snapshot cause deleted data to reappear?
5. Explain the role of legal holds and retention exemptions that must be handled per policy.
6. Which metrics indicate an erasure request is complete?

## 57. Exercise 14 — Migrating from MongoDB to DynamoDB

Customer Service keeps profiles in MongoDB and wants to migrate its backend to DynamoDB while continuing to serve writes.

1. Choose the snapshot/capture watermark `W`.
2. How to replay CDC from `W` into DynamoDB.
3. How to perform shadow reads and reconcile data.
4. When to cut over new write authority.
5. How to block old writers using fencing/permissions.
6. If DynamoDB accepts additional writes after cutover, what is required to roll back to MongoDB?
7. State the difference between migrating a storage backend and transferring domain ownership to another service.

## 58. Exercise 15 — Event Sourcing and CQRS

An Order aggregate stores:

~~~text
OrderCreated
ItemAdded
OrderConfirmed
OrderCancelled
~~~

1. If the event store is authoritative, how is current state reconstructed?
2. Is a read-serving snapshot the authoritative source?
3. How do CDC events differ from domain events?
4. When replaying 1 million events to rebuild, why must emails not be re-sent for `OrderConfirmed`?
5. If an event schema changes meaning, what does backward compatibility require?
6. Is physical CQRS necessary for a small app with low query volume?

## 59. Exercise 16 — Saga Architecture

A checkout workflow consists of:

~~~text
Order -> Inventory -> Payment -> Shipping
~~~

1. Which service owns Order state?
2. Who owns reservation quantity?
3. Who owns the capture/refund ledger?
4. What does the Saga orchestrator own?
5. When `PaymentCaptured` succeeds but `ShippingFailed` occurs, how is compensation handled?
6. Can `OrderSummary` combine states without becoming the owner of Payment?

## 60. Exercise 17 — Building a Data Ownership Catalog

For a multi-tenant SaaS product with Customer, Invoice, Subscription, AccessControl, Search, and Analytics:

1. List at least 12 business facts.
2. Assign an owner/command to each fact.
3. List derived consumers and their query purposes.
4. Record rebuild sources, retention, and freshness SLOs.
5. Document PII fields and erasure propagation workflows.
6. Design an access-control policy preventing projections from writing the source.
7. Propose drift/mismatch metrics and a reconciliation runbook.

## 61. Exercise 18 — End-to-End Incident Analysis

On Monday, users report these issues:

~~~text
A. Order API returns CONFIRMED, search cannot find the order.
B. Search shows order CANCELLED while Order API returns CONFIRMED.
C. Warehouse reports more revenue than the payment ledger.
D. Redis shows stock 3 while Inventory is out of stock.
E. A deleted user still appears in a newly rebuilt index.
~~~

Build a table covering:

1. Which fact is decided by which owner?
2. Could this be valid staleness or a correctness bug?
3. Which source version/watermark should be inspected?
4. Which layer needs repair, replay, or a code fix?
5. Should users be shown a partial/stale indicator?
6. Should any business side effect be halted immediately?
7. Which regression/fault-injection tests should be added?

## 62. Summary

A real-world NoSQL system can maintain **multiple representations of the same fact**, yet that must never justify arbitrary business decisions in multiple places.

Core principles:

1. **Define authority by business fact/command/invariant**, not merely by database name. Customer profile, payment settlement, order snapshot, and warehouse KPIs may belong to different owners.
2. **The source of truth need not be a single machine or collection.** It can be a service API, a quorum-replicated group, a ledger, or a well-defined domain event log.
3. **Derived stores serve specific access patterns.** Redis for caching, Elasticsearch for search, NoSQL query tables for keyed reads, warehouses for analytics, and client stores for offline use.
4. **Replicas differ from projections.** An internal copy maintained via a replication protocol is not the same as a denormalized read model fed by CDC/outbox.
5. **Write through the owner, read via the appropriate path.** Search and caches must not decide inventory, usernames, or payments merely because queries are fast.
6. **Naive dual writes cause partial failures.** Transactional outbox or CDC propagates committed changes without pretending to have atomic transactions across stores.
7. **Consumers must tolerate duplicates, out-of-order events, and deletes.** `eventId`, `aggregateVersion`, conditional applies, tombstones, and checkpoints/watermarks are commonly required.
8. **CQRS does not require event sourcing; event sourcing is not a broker.** CQRS separates commands from reads; event sourcing persists domain events as the authoritative source; CDC observes commits in another source.
9. **Projections must have a rebuild plan.** Snapshot + replay with watermarks and controlled read-alias cutovers avoid half-built indexes or lost updates.
10. **Reconciliation verifies data, not just pipeline lag.** Counts, checksums, source versions, business-field comparisons, and repairs from the source catch mapper and retention bugs.
11. **Freshness is a contract.** A committed source with a slightly lagging search index can be acceptable; a payment command must never be decided from an eventually consistent search result.
12. **Privacy/deletion must propagate to all downstream stores.** Erasure, tombstones, retention, and rebuilds are cross-store concerns.
13. **Owner migrations need a clear cutover.** Snapshots, CDC, shadow reads, epochs/fencing, and rollback strategies prevent old and new stores from becoming independent write sources.
14. **Invest in an ownership catalog.** Record owners, contracts, downstreams, SLOs, rebuilds, retention, and on-call duties to avoid shadow integration.

The final architecture sanity-check question is:

> **"For a given fact, which system has the authority to decide and protect invariants; and if every cache, search index, and read model were deleted, could we rebuild them from authoritative data with sufficient history, ordering, and access controls?"**




