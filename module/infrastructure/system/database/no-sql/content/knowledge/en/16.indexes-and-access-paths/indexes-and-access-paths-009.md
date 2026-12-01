# Synchronous vs Asynchronous Index Freshness

An e-commerce application might store products in a **Product Store** and use indexes to look up products by name, category, price, or stock status. When a seller updates a price from 1,500,000 VND to 1,390,000 VND, the write in the Product Store may already have succeeded while search results still display the old price for some window of time.

This scenario raises a central question in NoSQL **index and access path** design:

> After source data is written successfully, **how soon does a query through an index observe the change**, and what happens before it does?

**Synchronous index maintenance** typically updates as part of the write path, allowing certain queries to observe the new state under tighter consistency contracts while increasing write latency and cost. **Asynchronous index maintenance** updates via queues, CDC, streams, or background pipelines, decoupling write load while introducing **lag between source data and query paths**.

The key point is not that synchronous is always right or asynchronous is always fast. You must design **the freshness level required per API**, measure **time from commit to query-visible**, and protect business decisions from acting on stale data.

> Timings, volumes, and benchmark numbers in this lesson are **hypothetical examples**, not SLAs or guarantees from MongoDB, DynamoDB, Cassandra, OpenSearch, or other products. Consistency depends on index configuration, replicas, read modes, transactions, and specific engine versions.

## 1. What Do Indexes Do in a NoSQL Access Path?

An **index** is an auxiliary structure that locates data to read without scanning every record. For instance, a document contains:

~~~json
{
  "productId": "P-42",
  "category": "office",
  "name": "Office Desk",
  "priceMinor": 1500000,
  "active": true,
  "version": 17
}
~~~

Query paths might include:

- **Primary-key point lookup**: fetch `P-42` by identifier.
- **Category index**: find `office` products.
- **Price index**: filter or sort by `priceMinor`.
- **Full-text / search index**: search `"office desk"`, supporting tokenization and ranking.
- **Derived read model**: top-selling products per category.

Not every index shares the same update mechanism. Some indexes are maintained inside the database, while others live in an external service such as a search engine; some reflect changes atomically within a transaction, while others receive changes later over a stream.

### 1.1. Three Access Paths, Three Freshness Requirements

| Access path | Core question | Freshness contract potentially needed |
| --- | --- | --- |
| Read product by `productId` | What is P-42's current price? | May require reading from the authoritative source |
| Product list by category | Which products should appear on the listing page? | Can tolerate index lag of a few seconds |
| Checkout confirmation | Are the locked price and stock valid? | Must verify and write at a trusted decision point |

If a stale search result shows P-42 at 1,500,000 VND for two seconds, that is a UX issue. If **checkout takes that stale price directly from the search index to charge the customer**, that is a severe design flaw.

**An index is a query optimization path, not automatically an authoritative source for enforcing every business invariant.**

## 2. Distinguishing Synchronous, Asynchronous, and Replica Consistency

Commonly conflated terms:

| Concept | Question it answers | What it does NOT automatically guarantee |
| --- | --- | --- |
| **Synchronous index maintenance** | Is the index updated on the write path or within the engine's commit boundary? | That a distant read replica has already caught up |
| **Asynchronous index maintenance** | Does a pipeline update the index after source commits? | Any hard upper bound on maximum lag |
| **Synchronous replication** | When are replicas acknowledged as part of a write? | That an external search index is already searchable |
| **Eventual consistency** | Can copies converge once sustained faults stop? | That a copy is fresh within exactly 5 seconds |
| **Strongly consistent read** | Which consistency guarantee does a read have relative to committed writes? | That every index or external service supports that mode |
| **Read-your-writes** | Does the writer see its own write immediately? | That other readers or external indexes have caught up |
| **Index visibility / refresh** | Does the live search path actually return the data? | That the source wrote validly under business transactions |

For example, **an index may update synchronously inside the primary database** while an API reads from a **lagging secondary replica**, causing users to still see old data. Conversely, an asynchronously fed search index that supports waiting on refresh can let a specific operation know when a just-written doc is searchable—without turning the entire pipeline from the source into an atomic transaction.

### 2.1. Synchronous in What Sense?

Never say "synchronous index" without specifying:

1. **Are the source write and index update inside the same atomic transaction?**
2. **Which steps finish before the write call returns success?**
3. **Do reads hit the primary, a replica, or a separate search system?**
4. **Once the index is durable, can queries see it immediately?**
5. **If the index update fails, does the source write roll back or record an error for retry?**

Those answers determine the real guarantees.

## 3. Timeline of a Write

Suppose P-42's price updates from version 17 to version 18:

~~~text
T0: Client calls updateProduct(P-42, price=1390000)
T1: Product Store commits version 18
T2: ProductUpdated v18 event is published
T3: Indexer consumes the event
T4: Indexer applies version 18 to the index
T5: Queries through the index actually return version 18
~~~

In an asynchronous pipeline, **T1 to T5** can span milliseconds to many minutes during faults, retries, or backlogs.

In a synchronous index maintenance path, index updates may happen **before the source commit is acknowledged**; even then, T5 still depends on query, replica, and refresh contracts.

### 3.1. From Commit to Query-Visible

Define:

- **t_commit**: when the source commits the new version.
- **t_publish**: when the change/outbox event is published.
- **t_consume**: when the indexer receives the change.
- **t_applied**: when the indexer confirms writing to the index.
- **t_visible**: when the live query path returns the new data.

User-perceived freshness lag:

\[
L_{\text{freshness}}=t_{\text{visible}}-t_{\text{commit}}
\]

With reliable clocks, this decomposes as:

\[
\begin{aligned}
L_{\text{freshness}} = {} &
(t_{\text{publish}}-t_{\text{commit}})\\
&+(t_{\text{consume}}-t_{\text{publish}})\\
&+(t_{\text{applied}}-t_{\text{consume}})\\
&+(t_{\text{visible}}-t_{\text{applied}})
\end{aligned}
\]

**A consumer ACK does not mean queries already see the new version.** Some search engines require a refresh or internal snapshot publication before queries see the update.

### 3.2. Clocks and Versions

When commit timestamps come from host A, consume timestamps from host B, and query timestamps from host C, **clock skew** distorts measurements. For targets in tens of milliseconds:

- Synchronize clocks and monitor clock skew.
- Measure using co-located probes where feasible.
- Propagate **aggregateVersion** or **sequence** numbers to compare freshness without relying solely on wall-clock timestamps.
- Distinguish client/device **eventTime** from database **commit time**.

An event generated at 09:00 that reaches the server at 09:30 does not prove the indexer lagged by 30 minutes. Measure post-commit lag from **commit time**, not untrusted origin timestamps.

## 4. Synchronously Maintained Indexes: Benefits and Costs

Conceptual model:

~~~mermaid
sequenceDiagram
    participant Client
    participant DB as NoSQL database
    participant Data as Primary record
    participant Index as Internal index
    Client->>DB: Update P-42 to version 18
    DB->>Data: Write new record
    DB->>Index: Maintain index entries
    DB-->>Client: Commit / write acknowledgment
    Client->>DB: Query via index
    DB-->>Client: Result subject to read contract
~~~

When source and index sit inside the **same engine-enforced atomic boundary**, a write cannot half-succeed under that contract: if an update rolls back, the index does not reflect the failed commit.

Typical advantages:

- Data and index are managed on the same write path.
- Fewer separate pipelines, queues, projectors, and reconciliation jobs.
- Some read paths can guarantee immediate read-after-commit consistency under suitable read settings.
- Index queries can have clearer semantics inside transactions.

Typical costs:

- **Write amplification:** one mutation updates primary data plus multiple index entries.
- **Higher write latency:** index maintenance finishes before write acknowledgment.
- **CPU/RAM/IOPS:** multi-field, array, or nested indexes multiply entries.
- **Update contention:** hot indexes or multi-key updates can limit throughput.
- **Schema/index overhead:** creating, rebuilding, or backfilling indexes incurs heavy I/O.

### 4.1. Category and Price Index Example

Document:

~~~json
{
  "_id": "P-42",
  "category": "office",
  "priceMinor": 1500000
}
~~~

Suppose the database maintains an index on `(category, priceMinor)`. When price changes from 1,500,000 to 1,390,000:

~~~text
Old index entry:
  ("office", 1500000) -> P-42

New index entry:
  ("office", 1390000) -> P-42
~~~

After commit, matching queries should no longer return the old index entry as live state. When the engine wraps index updates in the transaction, queries at the appropriate consistency level can rely on it; **reading from a lagging replica remains a separate issue**.

### 4.2. More Indexes Make the Write Path Heavier

Suppose a product has five secondary indexes. Changing price might:

- Update the base document.
- Replace the entry in the category/price index.
- Replace the entry in an active/price index if present.
- Leave indexes unaffected by price untouched if the engine skips unchanged keys.
- Write replication logs and metadata.

Do not assume a rigid "5 indexes = 5 disk I/Os" rule, as actual work depends on mutated fields and engine design. Yet **every index carries maintenance and storage costs**, so indexes must not be added endlessly just to speed up rare queries.

## 5. Asynchronous Indexes: Decoupling Writes, Adding Convergence Work

Common architecture:

~~~mermaid
flowchart LR
    W["Product write API"] --> S[("Primary store")]
    S --> O[("Outbox / CDC stream")]
    O --> Q["Message broker / change log"]
    Q --> C["Indexer / projector"]
    C --> I[("Search index / read model")]
    R["Search API"] --> I
    V["Checkout"] --> S
~~~

After the source commits, the indexer reads changes and updates derived views. Indexers deploy and scale independently.

Advantages:

- Avoids blocking source writes on external index systems.
- Makes it easy to use specialized engines for full-text, ranking, geo-search, or analytics.
- Supports batching, retries, throttling, and building multiple read models from one source.
- Background pipelines scale horizontally by partition/consumer when designed well.

Costs:

- Search indexes can be stale after source commits.
- Must handle **lag, retries, duplicate messages, out-of-order delivery, and missed events**.
- Requires lag/health monitoring plus **reconciliation/backfill** mechanisms.
- Schema changes or index rebuilds require coordinating snapshots with change streams.
- Adds components and operational failure modes.

### 5.1. Eventual Consistency Is Not a Time Bound

Saying "the index is eventually consistent" means copies converge **when the pipeline is healthy**, not that updates always land within two seconds.

Example:

~~~text
10:00  Source commits v18
10:01  Broker receives v18
10:02  Consumer crashes
10:03  Search still shows v17
10:30  Consumer recovers
10:31  Search catches up to v18
~~~

The system eventually converges after recovery, yet **31 minutes of staleness** may be unacceptable. Define **freshness SLOs** and explicit behavior when breached.

## 6. Product Examples: MongoDB, DynamoDB, Search Engines

### 6.1. MongoDB: Built-In Indexes and Replica Read Lag

Creating and updating an indexed collection:

~~~javascript
db.products.createIndex(
  { category: 1, priceMinor: 1 },
  { name: "category_price_idx" }
);

db.products.updateOne(
  { _id: "P-42", version: 17 },
  {
    $set: { priceMinor: 1390000 },
    $inc: { version: 1 }
  }
);

db.products.find({
  category: "office",
  priceMinor: { $lte: 1400000 }
});
~~~

These illustrate **standard MongoDB indexes**. For writes committed per contract and reads targeting the **primary** at an appropriate read concern, standard indexes are maintained as part of database writes.

However, if a query routes to a **lagging secondary replica**, it can still observe stale state. Never conclude "MongoDB indexes are synchronous, so every request on every replica always gets read-your-writes."

**Clear distinction:** standard MongoDB indexes are not **MongoDB Search / Atlas Search**, which runs via a separate search indexing subsystem and can exhibit its own synchronization lag. Consult product-specific documentation.

### 6.2. DynamoDB: Base Table and Global Secondary Index

A table keyed by `productId` with a GSI by category:

~~~text
Table Products:
  PK = PRODUCT#P-42
  category = office
  priceMinor = 1390000
  version = 18

GSI CategoryPrice:
  GSI_PK = CATEGORY#office
  GSI_SK = PRICE#0000001390000#PRODUCT#P-42
~~~

This is an application-designed key model; note that encoding prices as strings in sort keys requires **fixed-width zero-padded formatting and proper numeric sign handling**.

**DynamoDB Global Secondary Indexes (GSIs)** are maintained **asynchronously** relative to the base table; GSI queries use **eventually consistent reads**. You cannot make a GSI query strongly consistent by passing the flag used for base-table reads.

**Local Secondary Indexes (LSIs)** follow a different model and support strongly consistent reads per service capabilities, subject to LSI limits and read rules. Never treat GSIs and LSIs as having identical consistency semantics.

A workflow needing fresh state:

~~~text
1. Query GSI to retrieve candidate productIds.
2. For critical actions, GetItem from base table
   using the authoritative key and required consistency.
3. Verify price/active/inventory before committing business state.
~~~

If a **newly created** product has not appeared in the GSI yet, base-table `GetItem` cannot discover that missing candidate. This fallback **verifies already-found candidates**, not **completeness of search results**.

### 6.3. OpenSearch/Elasticsearch: Applied Does Not Mean Searchable

Near-real-time search engines typically expose a **refresh** concept before indexed data becomes searchable. Conceptual API:

~~~http
PUT /products/_doc/P-42?refresh=wait_for
Content-Type: application/json

{
  "productId": "P-42",
  "name": "Office Desk",
  "priceMinor": 1390000,
  "version": 18
}
~~~

`refresh`/`refresh=wait_for` behavior depends on version and API; the idea is that **a direct write to the search engine can wait for an appropriate refresh**.

Yet when the architecture is:

~~~text
Product Store commit
   -> outbox
   -> broker
   -> consumer
   -> search index write
   -> search refresh
~~~

waiting for refresh only covers **the final hop after the consumer sends the index write**. It **does not guarantee** that unpublished, broker-queued, or retrying events have reached search.

Some ID-based real-time get APIs also have different visibility semantics from full-text search. **Probe the exact query path users rely on**, rather than treating a get-by-ID hit as proof that all term/range queries see the document.

### 6.4. Cassandra and Query-Serving Indexes

In Cassandra, primary/partition keys, clustering columns, traditional secondary indexes, and other indexing mechanisms differ in routing, query scope, writes, and consistency. An engine-integrated index does not automatically provide a global transactional search view.

When using Cassandra indexes or materialized/denormalized read models:

- Identify where and when the index updates.
- Specify write/read consistency levels and replica health.
- Check whether queries fan out across multiple nodes/partitions.
- Measure p99 and results during replica/repair delays.
- Never extrapolate DynamoDB GSI or MongoDB index semantics onto Cassandra.

**Product documentation and empirical tests on your exact engine/version** are the authority for detailed guarantees.

## 7. One Record Change Can Affect Multiple Index Entries

Suppose P-42 changes category from **office** to **home**. A category-list projection might store:

~~~text
products_by_category["office"] contains P-42
products_by_category["home"] does not yet contain P-42
~~~

On update, the consumer must:

1. Remove P-42 from `office`.
2. Add P-42 to `home`.
3. Record the applied version.

If the first two steps are not atomic together, there can be **a brief window where the product appears in both categories or in neither**.

An alternative read model stores **one document per productId** holding its current category and uses an internal index on category, when queries and technology fit. That cuts down derived records to mutate without eliminating all freshness concerns.

Decide:

- Must derived copies **converge eventually**, or must overlap windows **never** occur?
- Is search purely for discovery, or a financially binding decision step?
- Is displaying a stale listing for a few seconds tolerable?
- On category changes, is deletion of the old entry verified?

## 8. Freshness SLOs Differ From Hard Guarantees

Suppose Product Search has a target:

> **99.9%** of valid committed changes become visible in search within **5 seconds**.

This is a **statistical SLO**, not a guarantee that every query always returns data fresher than 5 seconds. Across 100,000 tracked changes in an evaluation window, a 99.9% target permits up to **100 changes** to miss the 5-second mark.

If the business requires:

> **Never** allocate an out-of-stock product.

a search freshness SLO is insufficient. You need an **authoritative write point** with conditional updates or reservations. That is a **business invariant**, not a problem solved by tuning lag from 5 seconds down to 500 ms.

### 8.1. Example Freshness Budgets by API

| Index usage | Illustrative lag target | On breach | Real guarantee level |
| --- | --- | --- | --- |
| Keyword product search | p99 under 5 seconds | Alert on lag, verify source on detail page | Eventual freshness SLO |
| Admin page right after edit | Must see just-written version | Read source or wait for version with timeout | Read-your-writes |
| Product recommendations | Few minutes lag tolerable | Show data with known refresh time | Eventual, low sensitivity |
| Stock availability badge | p99 under 3 seconds | Label as estimated | Never used for allocation |
| Checkout price/stock verification | Transactional at source | Reject if check/reserve fails | Enforces invariant |
| Permission revocation | Immediate per security policy | Verify source or fail closed | Never trust stale index |
| Analytics dashboard | 10-minute lag tolerable | Display last-updated and lag | Batch/stream eventual |

These thresholds are purely illustrative; choose based on the impact of stale reads, system capacity, and cost.

### 8.2. An Index Can Be Stale in Two Ways

**Value mismatch:** source P-42 is v18 at 1,390,000, while search still shows v17 at 1,500,000.

**Missing or extra items:** a newly created product has not appeared in search yet, or a deleted product still shows up in results.

Monitor not only whether **get-by-ID returns the right fields**, but also **query membership** across category, active, price range, and keyword filters.

### 8.3. Time-Based vs Version-Based Freshness

Two independent metrics:

~~~text
Source version: 18
Search version: 16
Version lag: 2

Committed at: 10:00:00.000
Searchable at: 10:00:02.400
Freshness lag: 2.4 seconds
~~~

**Version lag** tracks ordering and state gaps, yet hides elapsed wall time if update rates fluctuate. **Time lag** reflects user-experienced delay, yet relies on trustworthy timestamps. Both are valuable.

## 9. Measuring Freshness From the Live Query Path

An end-to-end measurement flow:

1. Write a change with a **unique ID and version** to the source.
2. Record commit timestamp.
3. Poll the exact user-facing API/index until the target version or membership appears.
4. Compute **commit-to-visible latency**.
5. Count updates **not visible before deadline** as SLO misses.

Pseudocode:

~~~text
probeIndexVisibility(productId, targetVersion, committedAt, deadline):
    while now() < deadline:
        result = searchApi.queryByExpectedFilter(productId)
        if result.contains(productId)
           and result[productId].version >= targetVersion:
            return VISIBLE(now() - committedAt)
        sleep(probeInterval)

    return NOT_VISIBLE_WITHIN_DEADLINE
~~~

This is illustrative logic. For **DELETE** mutations, the probe checks that the item **disappears**; for category moves, it checks both **removal from the old category** and **appearance in the new category**. Because ID lookups may follow a different read path from full-text search, probe the exact path users hit.

### 9.1. Avoiding Measurement Bias

Common pitfalls:

- Measuring latency only on **successfully processed** events, ignoring stuck or dropped events.
- Using **consumer ACK** timestamps instead of query-visible timestamps.
- Using client `eventTime` instead of DB commit time.
- Probing one random ID and assuming every category/filter is equally fresh.
- Watching only averages while ignoring p99/p99.9 and oldest pending updates.
- Equating **message count lag** with lag in seconds.

If an event stays invisible for over 5 minutes, it must not vanish from metrics simply because no end timestamp exists yet. Track **age of oldest pending** and **deadline miss counts**.

### 9.2. Example SLI

\[
\text{Freshness}_{5s} =
\frac{\text{Changes reaching query-visible within 5 seconds}}
{\text{Total valid committed changes in evaluation set}}
\]

An SLO might read:

~~~text
Over a 7-day rolling window:
  freshness_5s >= 99.9%
  oldest_pending_age has dedicated alerting
  zero events lost due to log retention
~~~

Define explicitly:

- Are `DELETE`s and changes removing items from a filter included?
- If an event is superseded rapidly by a newer version, must the intermediate version appear?
- If the source rolls back or bursts updates, what counts as "seen"?
- Which search node/query is considered representative?
- How do counters and timers account for in-flight incomplete updates?

For example, indexes usually only need to **reflect the latest state**. If P-42 moves v17→v18→v19 faster than a refresh interval, v18 may never appear in search while v19 is already accurate. SLIs should reflect **final-state convergence**, not force unnecessary intermediate states to materialize.

## 10. Protecting Read-Your-Writes

A seller edits a price and returns to the search page:

~~~text
10:00:00  Product API commits v18 and returns success
10:00:01  Admin page searches P-42 via index -> sees v17
10:00:03  Index updates to v18
~~~

Search may meet its 5-second freshness SLO while **the writer's experience** still feels broken. One mitigation returns the committed version from the write API:

~~~json
{
  "productId": "P-42",
  "committedVersion": 18,
  "priceMinor": 1390000
}
~~~

The client passes **requiredVersion=18** on subsequent reads.

~~~text
getForEditor(productId, requiredVersion):
    indexed = searchReadModel.get(productId)
    if indexed != null && indexed.version >= requiredVersion:
        return indexed

    authoritative = productStore.get(
        productId,
        readConsistency = requiredConsistency
    )
    return authoritative
~~~

This is pseudocode. Reading the source must use matching consistency; hitting a lagging source replica could also return v17.

Options:

1. **Read from the authoritative source immediately after writes** for admin screens.
2. **Wait briefly for the index to reach the required version** up to a tight timeout, then fall back.
3. **Display committed state from the write response** where appropriate, without confusing unconfirmed optimistic UI.
4. **Session version tokens** so reads within a user session never step backward.

Never insert a **fixed 5-second sleep** assuming the index will surely be fresh by then. Consumers can crash or build a 30-minute backlog.

### 10.1. Monotonic Reads Across Multiple Replicas

If a user saw v18 from node A, and the next request hits node B holding only v17, the UI appears to "go backward."

Track **maxObservedVersion** per `productId`:

~~~text
requiredVersion[P-42] = 18
If read returns version < 18:
    wait / retry another node / read source / show syncing state
~~~

**Per-aggregate versions** cannot serve as a global ordering number across two different products.

## 11. Why Direct Dual Writes Easily Drop Index Updates

Suppose an API runs:

~~~text
1. Write Product Store
2. Write Search Index
3. Invalidate cache
4. Return success
~~~

If the process crashes after step 1 and before step 2:

~~~text
Source P-42: version 18 (committed)
Search P-42: version 17
No durable event records the dropped update
~~~

Reversing the order to write search before the source brings its own hazard: search displays changes **never committed in the source**. Client retries after partial failures can also emit duplicate or reordered updates.

### 11.1. Transactional Outbox

When the database supports it, write **source update + outbox event in the same transaction**:

~~~mermaid
sequenceDiagram
    participant API as Product API
    participant DB as Product DB
    participant Relay as Outbox relay
    participant Bus as Event bus
    participant Indexer as Indexer
    participant Search as Search Index
    API->>DB: Begin transaction
    API->>DB: Update product to v18
    API->>DB: Insert ProductUpdated v18 into outbox
    API->>DB: Commit both
    DB-->>API: Success
    Relay->>DB: Read pending outbox
    Relay->>Bus: Publish event
    Bus->>Indexer: Deliver event (may repeat)
    Indexer->>Search: Conditional index update
    Indexer-->>Bus: Ack after durable apply
~~~

An outbox reduces the chance of losing change notifications if the API dies post-commit. Still:

- The relay can publish and crash before marking sent → **duplicate publishes**.
- The indexer can write to search and crash before ACK → **duplicate deliveries**.
- The search engine can accept writes that queries cannot see until refresh.

Therefore, you still need **idempotency, retries, versioning, and visibility monitoring**. An outbox does not create an ACID transaction spanning Product DB, broker, and search engine.

### 11.2. Change Data Capture (CDC)

CDC tails committed changes from the source log and feeds the pipeline. It prevents application code from forgetting to emit events, yet requires verifying:

- Does the event carry all fields needed for indexing?
- How are transaction boundaries and deletes represented?
- Is ordering preserved within an aggregate/key?
- Is log retention long enough when consumers stop?
- When schemas change, can older consumers still parse events?

Another pattern writes **outbox rows inside transactions** and uses **CDC to stream outbox rows**. Monitor checkpoints and replayability.

## 12. Idempotency and Out-of-Order Events: Indexes Must Never Regress

Suppose:

~~~text
Product P-42:
  v16 = price 1590000
  v17 = price 1500000
  v18 = price 1390000

Consumer receives:
  v18 first
  v17 later due to retry
~~~

If the indexer writes **blindly in arrival order**, search ends up showing 1,500,000 even though the source is at v18.

Events should carry:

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
    "name": "Office Desk",
    "priceMinor": 1390000,
    "category": "office",
    "active": true
  }
}
~~~

Where:

- **eventId** identifies duplicate deliveries.
- **aggregateId** identifies the entity.
- **aggregateVersion** is the authoritative sequence number emitted by the source.
- **schemaVersion** governs payload parsing.
- **committedAt** supports lag measurement when clocks are reliable.

### 12.1. Full-State Events

When payloads carry **full state**, the rule can be:

~~~text
apply(event):
    current = index.getMetadata(event.aggregateId)

    if current exists and event.version <= current.version:
        return ALREADY_APPLIED_OR_STALE

    atomicUpsertIfNewer(
        id = event.aggregateId,
        version = event.version,
        document = event.payload
    )
~~~

**`atomicUpsertIfNewer`** must genuinely enforce atomicity or server-side version comparison. Never read the version and then write unconditionally in two separate calls, as concurrent consumers will race. With full-state events, applying v18 safely supersedes v17 whenever v18 holds all indexed fields and intermediate versions carry no mandatory side effects.

### 12.2. Delta Events

If an event carries only a delta:

~~~json
{
  "aggregateId": "inventory:SKU-8",
  "aggregateVersion": 18,
  "quantityDelta": -1
}
~~~

and the projection sits at v16, **you cannot safely jump straight to v18**. Version 17 may hold a missing `-2` delta. Detect gaps, wait/replay v17, or reload from a source snapshot.

**A higher version number alone does not prove a delta can be applied immediately**; payload semantics decide.

### 12.3. Deletes and Tombstones

~~~text
10:00  ProductUpdated v17
10:01  ProductDeleted v18
10:02  Index deletes P-42
10:03  Retried ProductUpdated v17 arrives
~~~

If the indexer inserts v17, the deleted record **resurrects**. Retain **deleted version/tombstone metadata** or an equivalent guard to reject stale events.

One option:

~~~text
P-42:
  version: 18
  deleted: true

When v17 arrives:
  17 <= 18 -> ignore
~~~

If the index physically purges documents along with version metadata, store version guards elsewhere or use appropriate external versioning/retention. Never set tombstone TTL shorter than the maximum window old events can replay.

## 13. Consequences of Stale Search Indexes

### 13.1. Stale Price

Search displays an old price. The fix is not forcing all search to be strongly consistent at any cost, but rather:

- Note that prices may update if business rules permit.
- Re-read live price from the source on detail view or checkout.
- Snapshot the locked price inside the order per business rules.
- Track UX errors and search lag duration.

### 13.2. Stale Stock

Search still displays "in stock" after inventory hits zero. A customer may click buy, yet the **Inventory Authority** must perform conditional reservation/allocation rather than trusting a Boolean in search.

### 13.3. Stale Permissions

A permission index or cached result can retain **revoked** access. For security decisions, never rely on an eventually consistent index as the sole source when policy requires immediate revocation. Check authoritative permissions, use tokens with clear revocation contracts, or fail closed if verification fails.

### 13.4. Stale Search Membership

Product P-42 moves from `office` to `home`, yet search:

- May still show it under `office`.
- May not yet show it under `home`.
- May briefly show two entries if the projection fails to remove the old entry properly.

Validating values by `productId` alone is **insufficient**; test query membership under **category, active, and range** filters.

## 14. Fallbacks When Indexes Are Too Stale

A core rule is **critical decision paths must protect themselves**, rather than blindly trusting search SLOs.

| Usage path | When index is too stale | Mitigation options |
| --- | --- | --- |
| Search page | High consumer lag | Label freshness, disable sensitive actions, show updating notice |
| Admin page after update | Lacks `requiredVersion` | Wait briefly with timeout then read source |
| Product detail | Search/cached projection stale | Read authoritative record by ID |
| Checkout | Stale index price or stock | Enforce authoritative source verification/transaction |
| Dashboard | Index lags 15 minutes | Show last-updated timestamp, avoid claiming real-time |
| Authorization | Index lags revocation policy | Verify source or fail closed |

### 14.1. Fallbacks Do Not Solve Every Query

If a newly created P-99 has not appeared in a search GSI/index yet, the API cannot verify P-99 via `GetItem` if it **does not know its ID**. ID fallbacks validate **discovered candidates**, not **completeness of search results**.

To guarantee completeness for "all products in a newly created category," you may need to:

- Wait until the index reaches an explicit checkpoint.
- Read via a different synchronously indexed path.
- Use a read model matching the consistency requirement.
- Warn that results may be incomplete rather than claiming completeness.

### 14.2. Preventing Thundering Herds on the Source

If the indexer stops and every search request falls back directly to Product Store, the source can collapse under load. Combine:

- Sensible timeouts and retries with backoff/jitter.
- Rate limiting and admission control.
- Request coalescing / single-flight per ID.
- Circuit breakers and explicit degraded modes.
- Reserved source headroom for mandatory live checks.

Test fallback paths **under simulated index failure**, not merely on a single happy-path request.

## 15. Backlogs and Catch-Up Capacity

Suppose Product Store emits 1,000 changes/sec while the indexer processes only 700 changes/sec for 10 minutes.

\[
B_{\text{backlog}}=(1000-700)\times600=180{,}000\text{ events}
\]

Then indexer capacity is scaled to 1,500 events/sec while the source keeps emitting 1,000 events/sec.

\[
R_{\text{net drain}}=1500-1000=500\text{ events/s}
\]

Ideal catch-up time:

\[
T_{\text{catch-up}}=\frac{180{,}000}{500}=360\text{ seconds}=6\text{ minutes}
\]

These are idealized numbers ignoring retries, schema errors, index refreshes, hot keys, or segment merges. Throughout those 6 minutes of catch-up, some results remain stale.

**Restarting a consumer does not mean the index has returned within its freshness SLO.**

### 15.1. Tracking Both Event Count and Event Age

Two queues both hold 1,000 events:

- Queue A holds 1,000 events emitted in the last second.
- Queue B holds 1 event stuck for 2 hours plus 999 fresh events.

Their queue depths match while **their staleness profiles differ completely**.

Measure:

- Oldest unprocessed update age.
- Broker lag/offset per stream partition.
- Source-to-index throughput.
- Retries and dead-letter queues (DLQ).
- Missing/version-gap rates.
- Commit-to-query-visible p95/p99 and deadline misses.
- Source/index version drift across reconciled records.

### 15.2. Heartbeats and Low-Traffic Sources

If no product updates occur for an hour, "lag = 0 events" does not prove the indexer is alive. A consumer that crashed on an empty queue may go unnoticed until new events arrive.

Use **heartbeats, synthetic writes/probes, checkpoint health checks**, and liveness monitoring to distinguish **no work** from **a stalled pipeline**.

## 16. Rebuilding Indexes: Snapshots and Catch-Up

A corrupted index or mapping change may require a rebuild. Scanning Product Store blindly into a new index while sellers update prices risks:

~~~text
T0: Rebuild reads P-42 v17
T1: Seller updates P-42 to v18
T2: Stream already applied v18 to the new index
T3: Rebuild overwrites P-42 with v17 from stale snapshot
=> New index regresses to v17
~~~

A conceptually safer workflow:

1. Take a snapshot or establish a **source checkpoint** covering the rebuild scope.
2. Build a **new index** with the updated mapping/version instead of overwriting the live index blindly.
3. Batch-backfill source data from the snapshot.
4. Consume post-checkpoint changes via CDC/outbox with version-aware upserts.
5. Ensure events arriving during backfill are never dropped.
6. Reconcile counts, versions, deletes, and sample queries.
7. Wait until the new index catches up to checkpoint/freshness targets.
8. Switch read routing/alias to the new index once verified; retain rollback capability.

### 16.1. Rebuilds Must Never Overwrite With Older Snapshots

Using **upsert-if-newer** guarded by source version in both backfill and stream consumers prevents snapshot v17 from overwriting stream event v18. For delta events, maintain ordering and gap rules explicitly.

### 16.2. Deletes Require Explicit Handling

If P-42 was deleted after the checkpoint yet existed in the snapshot, a naive backfill can re-introduce it. Replay deletes, enforce tombstones/version guards, and verify **zero resurrected deletes** before switching traffic.

### 16.3. Rebuild Cost

Reindexing consumes:

- CPU/tokenization and search write I/O.
- Product Store read bandwidth.
- Storage for **two indexes** concurrently during migration.
- Consumer catch-up capacity.
- Timeout/error handling if snapshots or streams shift versions.

Rebuilds are heavy background workloads needing **headroom and API p99 protection**, similar to compaction or repair.

## 17. Reconciliation to Catch Non-Converging Indexes

Even with outbox/CDC, mapping bugs, misplaced ACKs, or expired log retention can leave parts of an index permanently wrong.

Example:

~~~text
Product Store:
  P-42 v18 price=1390000
  P-43 v11 category=home
  P-44 v9 deleted=true

Search Index:
  P-42 v18 price=1390000    -> OK
  P-43 v10 category=office  -> STALE
  P-44 v8 active=true       -> MISSED DELETE
~~~

A reconciliation job can:

- Compare versions and field checksums by ID.
- Verify category/active/filter query membership.
- Sample continuously and run scheduled full reconciliations when appropriate.
- Repair stale entries via **version-guarded newer updates**.
- Report mismatch counts, mismatch age, root causes, and repairs.

### 17.1. Reconciliation Must Avoid False Positives

If the source mutates mid-scan, reading source and index at slightly different checkpoints creates transient mismatches. Use consistent snapshots/checkpoints or allow a "pending freshness window" before flagging an alert.

Furthermore, repair jobs must never take snapshot v17 and **overwrite** index v18 written concurrently by consumers. Enforce version checks on repairs too.

## 18. Freshness Also Involves Query Routing and Replicas

A database with synchronous index updates on the primary node can still return stale data when queries hit a lagging replica. A multi-shard, multi-replica search cluster can also show visibility skew over time.

Questions to ask:

- Which replicas can serve read requests?
- Which replicas acknowledged writes under the configured write concern?
- What do read concern / consistency levels guarantee on your exact product?
- If shard A sees the new index version before shard B, can fan-out queries return mixed views?
- Across multi-page pagination, can ordering or membership shift?

### 18.1. Pagination Results Can Shift While Indexes Update

Suppose a user views page 1, and within one second the search index refreshes many new products. Page 2 can show duplicates or skip items under offset pagination on a mutating index.

Mitigations per requirements:

- Keyset/cursor pagination with stable tie-breakers.
- Snapshots / search contexts (PIT) when supported by the engine.
- Accepting real-time drift and noting results may update.
- Never treating an ordinary cursor as a global snapshot guarantee.

**Freshness and pagination stability** often trade off against each other: combining continuously fresh updates with an immutable snapshot requires an explicit design choice.

## 19. Cost: Synchronous Write Latency vs Asynchronous Operational Complexity

Suppose an API handles:

~~~text
10,000 product updates/sec at peak
5 search queries per update
3 indexes/read models serving different read paths
~~~

**Synchronous index maintenance** lengthens the write path while keeping data and index aligned within the commit boundary. **Asynchronous event-driven updates** shorten source commits while paying for queues, consumers, retries, index refreshes, reconciliation, and fallbacks.

| Criterion | Synchronous index maintenance | Asynchronous index maintenance |
| --- | --- | --- |
| Source write | Maintains index within the operation | Usually commits before projections catch up |
| Write latency | Can grow with index count and contention | Less coupled to external index speed |
| Index freshness | Tightly bound to transaction/read semantics | Has lag; requires SLOs and monitoring |
| Failure handling | Index failure can fail/roll back write in atomic scope | Retries, DLQs, outbox/CDC, reconciliation |
| Scaling | Coupled to engine storage/index nodes | Consumers and search scale independently |
| Specialized full-text/ranking | Limited to built-in engine capabilities | Easy to adopt dedicated search engines |
| Operational complexity | Fewer moving parts in simple setups | More components and convergence states |
| Fixing corrupt indexes | Engine rebuild/reindex tools | Snapshots, catch-up, versioning, alias switch |
| Read cost | Optimized via internal indexes | Fast via specialized projections |

**Do not assume async always delivers higher write throughput.** If the source still writes an outbox, or bottlenecks shift to brokers, consumers, or hot GSIs, the ceiling merely moves. Measure both read and write paths end-to-end.

### 19.1. Write Amplification of Synchronous Indexes

When updating a document forces updates across many index entries, write cost rises. Updating price in a `(category, price)` index deletes the old key and inserts the new key.

Costs to measure:

- p50/p95/p99 write latency.
- CPU, disk I/O, index bytes, and write amplification.
- Lock contention or retries.
- Peak throughput when keys/indexes run hot.

### 19.2. Costs of Asynchronous Indexes

Beyond source write cost:

- Outbox/CDC/broker storage and network traffic.
- Indexer compute and retry traffic.
- Search storage, index refreshes, and segment merges.
- Backfills, rebuilds, and temporary dual-index storage.
- Source fallback reads during lag.
- Monitoring, DLQ triage, reconciliation, and incident response.

Never compare two designs solely by **product-update API p99**, ignoring **query-visible lag, operational overhead, and correctness**.

## 20. Designing a Benchmark for Index Freshness

A solid benchmark drives **concurrent** writes, realistic search queries, and background faults—not an isolated update followed by one lookup.

### 20.1. Sample Workload

~~~yaml
experiment: synchronous-vs-asynchronous-index
dataset:
  products: 10000000
  categories: 120
  hotCategoryWriteSharePercent: 35
  activeProductsPercent: 85
workload:
  peakWritesPerSecond: 5000
  readsPerSecond: 20000
  updates:
    - price
    - category
    - active
    - delete
  queries:
    - by_product_id
    - by_category_and_price
    - full_text
    - newly_created_products
exampleSlo:
  indexVisibleWithinSeconds: 5
  targetPercent: 99.9
  adminReadYourWrites: required
failureScenarios:
  - consumer_pause
  - broker_replay
  - out_of_order_events
  - missing_event
  - index_rebuild
  - slow_replica
  - write_burst
measure:
  - commit_to_query_visible_p50_p95_p99
  - oldest_pending_update_age
  - deadline_miss_ratio
  - index_source_version_mismatch
  - query_membership_errors
  - API_read_write_p99
  - offered_achieved_RPS
  - queue_depth_retry_DLQ
  - indexer_CPU_IO_storage
  - fallback_rate_and_latency
~~~

This is an **illustrative specification**, not an executable config file. Add exact engine/version, topology, shard/index layout, read/write consistency, hardware/network details, and verification steps.

### 20.2. Scenario Matrix

| Scenario | How to inject | What to observe |
| --- | --- | --- |
| Baseline | Steady writes/reads, no faults | Commit-to-visible, write p99, query p99 |
| Burst | 3x write spike for one minute | Index backlog and catch-up duration |
| Hot category | 35% of updates hit one category | Index hot key/shard, p99 |
| Consumer pause | Pause indexer 2 minutes in test env | Freshness violations and fallback behavior |
| Out-of-order | Deliver v18 before v17 | Index does not regress |
| Duplicates | Deliver the same event multiple times | Idempotency, zero duplicate entries |
| Delete then replay | Delete at v18, replay update v17 | Document does not resurrect |
| Category move | `office → home` | Disappears from `office`, appears in `home` on convergence |
| Search refresh lag | Indexed but not yet searchable | Distinguish apply vs visibility |
| Replica lag | Read via lagging replica | Read-your-writes / monotonic reads |
| Index rebuild | Concurrent snapshot + change stream | Zero lost updates, zero regressions |
| Backpressure | Indexer slower than producer | Queue age, resource usage, recovery time |

Run **the exact same query suite** across synchronous and asynchronous options for fair comparison. Record **errors and timeouts** rather than filtering them out of p99 numbers.

### 20.3. Correctness Verification Sequence

A simple mutation chain:

~~~text
P-42 v17: category=office, price=1500000, active=true
P-42 v18: category=office, price=1390000, active=true
P-42 v19: category=home,   price=1390000, active=true
P-42 v20: deleted=true
~~~

Verify:

1. Source updates sequentially with valid versions.
2. Search does not end up on v18 after v19 was applied.
3. P-42 disappears from `office` when category changes.
4. P-42 appears under `home` after v19.
5. After delete v20, P-42 never resurrects when replaying v18/v19.
6. Checkout never treats search v17 as authoritative price.
7. Read-your-writes with `requiredVersion` never returns an older version.

### 20.4. Illustrative Results

Suppose the target is **99.9% of updates searchable within 5 seconds**, with checkout verifying prices at the source:

| Hypothetical design | p99 write | p99 commit→query-visible | p99 search | Behavior if indexer stops |
| --- | ---: | ---: | ---: | --- |
| Internal index updated on write path, primary reads | 110 ms | 120 ms | 80 ms | No external consumer for this index |
| Outbox → search, normal load | 55 ms | 1.8 s | 45 ms | Index stays stale, lag grows |
| Outbox → search, 3x burst | 60 ms | 8.5 s | 75 ms | Backlog must drain after burst |
| Outbox → search with admin fallback | 65 ms | 1.8 s for search | 55 ms | Admin reads source; search can lag |

**Numbers are purely hypothetical** and must not be used to rank real products. Under a 5-second search p99 requirement, the 3x burst scenario breaches despite great write p99. As long as checkout integrity is enforced at the source, brief search lag may be acceptable for discovery UX.

## 21. Runbook When an Index Updates Too Slowly

### Step 1 — Determine Blast Radius

- All products or only one category/tenant?
- Only stale prices, or also deletes and permission changes?
- Which query path: primary index, GSI, full-text, replica, or cache?
- Are queries returning **old versions**, **missing items**, or **deleted items**?

### Step 2 — Verify Source and Checkpoints

- Which version did the source commit?
- Does outbox/CDC contain the corresponding record?
- Did the broker receive it, and where is the consumer checkpoint?
- Are events stuck in retry queues or DLQs?
- Are event schemas failing validation?

### Step 3 — Separate Applied From Visible

- Did the indexer persist the new version?
- Did the search engine refresh so queries see it?
- Are reads hitting a lagging replica or shard?
- Are query filters or mappings excluding the updated item or generating wrong results?

### Step 4 — Protect Sensitive Paths

- Checkout verifies price and inventory at the source.
- Admin read-your-writes uses source reads or fallback.
- Authorization paths fail closed or verify the source per policy.
- Search surfaces staleness/degraded notices where appropriate rather than pretending completeness.

### Step 5 — Recover and Reconcile

- Fix the root cause in relay, broker, consumer, indexer, or refresh config.
- Scale drain capacity carefully without triggering retry storms.
- Replay missing events with idempotency and version guards.
- Run reconciliation against the source and verify deletes and membership.
- Confirm **oldest pending age drops**, query-visible p99 meets SLO, and persistent drift clears.

## 22. Common Misconceptions

1. **"The index is synchronous, so every read copy sees new data immediately."** False if reads hit lagging replicas or a separate visibility layer.
2. **"A GSI is just an internal index, so strongly consistent reads apply."** False: DynamoDB GSIs have distinct consistency rules.
3. **"Consumer ACK means search already sees it."** Not necessarily; query visibility/refresh may happen afterward.
4. **"Eventually consistent means at most 5 seconds."** No hard bound exists without explicit contracts and monitoring.
5. **"Sleeping a few fixed seconds guarantees freshness."** Consumers can crash or lag behind backlogs.
6. **"Re-reading the source for every search hit guarantees complete results."** It cannot find items missing from the index when their IDs are unknown.
7. **"Index lag is just broker delivery time."** Include publish, processing, apply, and visibility.
8. **"Counting queued messages is enough to measure lag."** Track oldest pending event age and deadline misses.
9. **"Indexers can write events in arrival order."** Retries and reordering cause version regressions.
10. **"After DELETE, all version metadata can be discarded."** Replayed older events can resurrect deleted documents.
11. **"Rebuilding an index from a snapshot is always enough."** Concurrent edits during rebuild can be lost or overwritten.
12. **"Search can decide stock because it is almost always accurate."** Allocation invariants require an authoritative write point.
13. **"A faster async write API means the whole system uses fewer resources."** Account for queues, indexers, reconciliation, and fallbacks.
14. **"Good p99 lag proves zero corrupt records."** Mapping bugs or lost events cause silent permanent drift; reconcile.

## 23. Case Study Exercise: Product Search and Order Confirmation

An e-commerce platform has:

- **10 million products**, 120 categories.
- **5,000 updates/second** at peak.
- **20,000 queries/second** serving search and listings.
- Product Store is the authority for product prices and statuses.
- Search Index supports full-text and category/price filtering.
- Sellers must see their newly edited prices in the admin portal.
- Customers tolerate a few seconds of search lag, yet checkout must never lock stale prices or oversell inventory.
- Consumers retry, some events arrive out of order, and the indexer may pause for 2 minutes.

### Part A — Choosing Access Paths

Classify each need:

1. Query by `productId` needing exact price.
2. Full-text search across millions of products.
3. Listing by `category + price`.
4. Checkout reserving inventory.
5. Admin reading right after editing price.

For each path, specify which source/index to read, whether sync or async is appropriate, and when fallback is needed.

### Part B — Designing the Freshness Contract

Set a search freshness SLO, e.g., 99.9% of updates visible within 5 seconds. Specify **how to capture `t_commit`, how to probe `t_visible`, when deletes/category moves count as visible**, and how stuck updates are handled.

Explain the difference between **p99 lag under 5 seconds** and the requirement **never oversell inventory**.

### Part C — Designing the Pipeline

Sketch:

~~~text
Product API
  -> Product Store + Outbox (same transaction if supported)
  -> Relay / CDC
  -> Broker
  -> Indexer with idempotency/versioning
  -> Search Index
  -> Query visibility probe
~~~

Include `eventId`, `aggregateId`, `aggregateVersion`, `schemaVersion`, and indexed fields. Explain why **tombstone markers** are needed on deletes and how to handle v18 arriving before v17.

### Part D — Backlog Math

The source emits 1,000 events/sec while the indexer processes 700 events/sec for 10 minutes. Capacity is then raised to 1,500 events/sec while the source stays at 1,000 events/sec.

Compute the accumulated backlog and ideal catch-up time. List factors that can lengthen real catch-up: retries, index refreshes, hot shards, schema failures, compaction/merges, and network limits.

### Part E — Faults and Testing

Test these scenarios:

1. Source commits, then API process crashes before publishing.
2. Consumer receives duplicate events twice.
3. v18 arrives before v17.
4. `ProductDeleted` v20 arrives before a retried `v19` update event.
5. Search indexer pauses for 2 minutes.
6. Index rebuild runs while sellers keep updating prices.
7. Search wrote the document, yet full-text queries do not see it yet.
8. Search returns a candidate with a stale price during checkout.

For each scenario, state **the invariant that must hold**, observability signals, recovery steps, and acceptable staleness window.

### Solution Hints

Use **the authoritative source for prices and inventory**, internal database indexes for supported queries under suitable read contracts, and asynchronous search indexes for full-text/listings where lag is acceptable. Apply outbox/CDC, versioning/idempotency, commit-to-query-visible monitoring, read-your-writes fallbacks, reconciliation, and snapshot + catch-up rebuilds. **Never turn "nearly fresh search" into a correctness guarantee for payments or inventory allocation.**

**Conclusion:** The freshness of a NoSQL index is not determined merely by the label "synchronous" or "asynchronous," but by **commit boundaries, replication paths, index maintenance mechanics, query-visible timing, read routing, and how applications handle stale reads**. Synchronous indexes typically shift cost onto the write path for tighter consistency within supported scopes; asynchronous indexes decouple load yet demand **freshness SLOs, versioning/idempotency, lag monitoring, fallbacks, and reconciliation**. Choose per query and business invariant, and verify freshness **on the exact APIs users actually call**.
