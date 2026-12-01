# Differences Between Search Engines and Operational Data Stores

## 1. Why Should Search Not Be Equated with Operational Storage?

In an e-commerce system, a user types **“noise-canceling headphones under 2 million”** and expects to see matching products, filter by brand, and sort by relevance or price. At the same time, the system must guarantee that each order has a unique ID, never oversells inventory, and records the exact finalized price at checkout.

These two sets of requirements differ fundamentally:

- **Search:** Finds items likely to match keywords or criteria, ranks them, and helps users discover data.
- **Business/operational storage:** Stores the authoritative state of entities, enforces update rules, and protects invariants such as inventory counts, ownership, order state, or payment amounts.

Tools such as **Elasticsearch, OpenSearch, and Apache Solr** are optimized for search queries through indexes and ranking mechanisms. The operational database may be PostgreSQL, MongoDB, DynamoDB, Cassandra, or another suitable store; **NoSQL is not synonymous with search engine**, and a search engine cannot automatically replace every capability of an operational database.

A common architecture looks like this:

~~~text
                 WRITE / UPDATE
Application --------------------------------> Operational data store
                                                |
                                                | change events / CDC / outbox
                                                v
                                           Search index
                                                ^
                                                |
User --------> Enter keywords --> Search API ---+
                   |
                   v
             Candidate results
                   |
                   v
         Verify details/price/stock in the
          authoritative data store
                   |
                   v
            Execute business action
~~~

The core point: **A search index is typically a specialized read model built from authoritative data, not the final decision-maker for every business operation.**

After this lesson, you will be able to distinguish the two roles, understand why search indexes excel at text queries and ranking yet incur sync lag, trace the update flow from operational store to search, design handling for stale or missing data, and choose where invariants should be enforced.

> **Scope:** The examples below use Elasticsearch/OpenSearch-style HTTP JSON syntax to illustrate concepts; specific mappings, analyzers, APIs, consistency levels, and features depend on the product, version, and deployment. This lesson does not assume every search product shares the same transactional or retention capabilities.

## 2. Two Different Questions Lead to Two Data Models

### 2.1. Operational Data Answers “What Is the Authoritative State?”

A product record in the operational store might look like:

~~~json
{
  "productId": "P1001",
  "tenantId": "T1",
  "name": "Noise-canceling headphones",
  "priceMinor": 1590000,
  "currency": "VND",
  "status": "ACTIVE",
  "stockAvailable": 3,
  "version": 42
}
~~~

In this example:

- **productId** is the product identifier referenced across services.
- **priceMinor** stores the price in the agreed smallest integer unit. For VND, this example uses đồng, avoiding direct monetary math with binary floating-point numbers.
- **status** reflects sellable status.
- **stockAvailable** is the quantity currently available to sell under finalized business rules.
- **version** helps identify the data version during updates and synchronization.

For an order, deciding “can we reserve three units?” depends on **authoritative inventory at commit time**, not merely the stock flag indexed on the search page.

### 2.2. Search Documents Answer “What Can Users Discover?”

A document in the search index can be structured differently:

~~~json
{
  "productId": "P1001",
  "tenantId": "T1",
  "title": "Noise-canceling headphones",
  "description": "Wireless headphones, ideal for commuting",
  "brand": "AudioNova",
  "categoryId": "HEADPHONE",
  "categoryName": "Headphones",
  "tags": ["wireless", "noise-canceling", "bluetooth"],
  "priceMinor": 1590000,
  "currency": "VND",
  "inStock": true,
  "status": "ACTIVE",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-11-14T08:00:00Z"
}
~~~

This document is **intentionally denormalized**: category name, brand, tags, in-stock status, and price are packed into one document for fast search. Several fields may come from different entities or through a transformer.

For example:

- title/description support full-text search.
- tags/categoryId/brand support filters.
- priceMinor supports range filtering and sorting.
- inStock supports hiding temporarily out-of-stock items.
- sourceVersion indicates which source version the index currently reflects.

**This is a read-optimized copy, not necessarily the complete business record.** Price and inventory in search may lag behind the source; fields are added or trimmed to suit discovery needs.

### 2.3. Role Comparison Table

| Criterion | Search engine | Operational data store |
|---|---|---|
| Primary goal | Find matching documents, filter, rank, aggregate results | Read and write authoritative state, enforce business rules |
| Common access paths | Keywords, tokens, fields, filters, scores, aggregations | Primary keys, business keys, query predicates, and transactions |
| Results | Candidate list, ordered by relevance | Business state/records requiring accuracy under chosen guarantees |
| Updates | May require indexing and refresh phases before becoming searchable | Written via the source store's commit/acknowledgment mechanism |
| Uniqueness | Document ID in an index does not enforce all business unique constraints | Designed constraints, conditional writes, or transactions |
| Consistency | Typically tolerates lag between source and search results | Must select guarantees matching business invariants |
| Denormalization | Common to accelerate search and filtering | Depends on data model and integrity policy |
| Recovery | Can be rebuilt from source and pipeline if source is complete | Must be protected as official data per backup/retention rules |
| Examples | Keyword product search, suggestions, faceted search | Order placement, payment, ownership changes, inventory reservation |

Do not read this table as “search engines cannot persist durably” or “ordinary databases cannot search text.” Many systems have overlapping features. The distinction lies in **the responsibility assigned to each component and the guarantees used in a specific design**.

## 3. Why Do Search Engines Excel at Text Lookup?

### 3.1. Inverted Index

Given the data:

~~~text
D1: "Noise-canceling headphones"
D2: "Wireless headphones"
D3: "Bluetooth speaker"
~~~

A text search engine turns strings into **tokens** and builds an inverted index:

~~~text
token        -> documents containing the token
"noise"      -> D1
"canceling"  -> D1
"headphones" -> D1, D2
"wireless"   -> D2
"bluetooth"  -> D3
"speaker"    -> D3
~~~

Instead of opening every document to scan full strings, the engine starts from query tokens, fetches matching document lists, then intersects/unions, filters, and ranks them.

This is a simplified model. Real search systems may also store term frequencies, token positions, field lengths, and additional structures for phrase queries, highlighting, and scoring.

### 3.2. Analyzers Decide Which “Words” Are Searchable

A string passes through analysis steps such as:

~~~text
Raw text
   |
   v
Character filter (if any)
   |
   v
Tokenizer
   |
   v
Token filters (lowercase, stopwords, stemming, ...)
   |
   v
Tokens stored in inverted index
~~~

For example, a rule can fold “Bluetooth” into “bluetooth” for case-insensitive matching. However, **never assume** a standard analyzer handles Vietnamese, diacritics, multi-syllable compound words, spelling, or synonyms out of the box.

Phrases like “tai nghe chống ồn”, “headphone noise cancelling”, and “tai nghe khử tiếng ồn” may require custom dictionaries, synonyms, word segmenters, or domain-appropriate language pipelines.

**Design consequence:** A search index does not merely copy data; it **interprets and transforms** data for querying. When changing an analyzer, you must typically plan to reindex so older documents are processed under the new rules.

### 3.3. Relevance-Ranked Search

A text query often has multiple matches of varying relevance:

~~~text
Keywords: "noise-canceling headphones"

P1001: "Noise-canceling headphones"                 -> highly relevant
P1002: "Wireless headphones"                        -> partially relevant
P1003: "Noise-canceling accessories for headphones" -> has keywords but different intent
~~~

Search engines like Elasticsearch/OpenSearch typically use relevance scoring mechanisms such as BM25, along with field boosts, match quality, filters, and other settings.

A search score **is not business correctness**. A high score does not mean the item is in stock, the price is locked, or the user is authorized to buy it.

### 3.4. Search Queries Differ from Exact Key Lookups

A query for “name roughly matching headphones” can:

- Match many products.
- Be ordered by score and sort rules.
- Change when analyzers or index data change.
- Be affected by an uncompleted refresh.

A query to “fetch product P1001 by ID and current version” poses a different demand: locating **one exact object** in the exact state required by the application's consistency level.

In many architectures, the search API returns **a list of candidate IDs**; the purchase or sensitive-view step re-verifies by ID against the authoritative source.

## 4. What Does Search Support That Operational Stores May Not Optimize For?

### 4.1. Full-Text, Phrase, Fuzzy, and Prefix

Search engines can support:

- **Full-text search:** Matching tokens across text fields.
- **Phrase search:** Matching phrases with compatible relative token positions.
- **Prefix/autocomplete:** Suggesting completions as users type.
- **Fuzzy search:** Allowing bounded character edits per algorithm rules and settings.
- **Synonym search:** Linking equivalent domain terms.

These capabilities differ from exact key lookups or equality predicates on business columns. They aid **discovery**, yet can broaden or skew results if tokenization and ranking rules are poorly designed.

### 4.2. Facets and Aggregations

When searching for “headphones,” the UI may display:

~~~text
Category
- Over-ear headphones   124
- In-ear headphones     310

Brand
- AudioNova              84
- SoundPeak             112

Price
- Under 1 million       160
- 1–3 million           221
~~~

This is **faceted search**, or aggregations over query matches. Counts are computed over documents matching the index and filters—**not necessarily authoritative transactional figures at that exact instant**.

If the requirement is “total paid revenue this month,” you must define order statuses, refunds, taxes, recognition timestamps, and the authoritative source. An index aggregation can serve analytics or exploration, yet only meets audit standards if sync policies and data match those requirements.

### 4.3. Vector Search and Hybrid Search

Some modern search engines support **vector search**, combining embeddings to find semantically similar items. For instance, “quiet work-from-home gear” may return noise-canceling headphones even without matching all keywords verbatim.

**Hybrid search** can combine lexical search (BM25) with semantic/vector search and rerank results. This improves discovery, yet still does not make the search index an authoritative source for payments, inventory, or access control.

Vector results also carry semantic uncertainty; they need structured filters, scope bounds, sensitive-data controls, and proper quality evaluation.

## 5. Example Search Index Configuration

Suppose products are managed authoritatively by the Catalog service. The Search service receives a projection so users can search.

### 5.1. Illustrative Mapping

Elasticsearch/OpenSearch-style HTTP JSON example:

~~~http
PUT /products_v1
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "productId":    { "type": "keyword" },
      "tenantId":     { "type": "keyword" },
      "title":        { "type": "text" },
      "description":  { "type": "text" },
      "brand":        { "type": "keyword" },
      "categoryId":   { "type": "keyword" },
      "tags":         { "type": "keyword" },
      "priceMinor":   { "type": "long" },
      "currency":     { "type": "keyword" },
      "inStock":      { "type": "boolean" },
      "status":       { "type": "keyword" },
      "sourceVersion": { "type": "long" },
      "sourceUpdatedAt": { "type": "date" }
    }
  }
}
~~~

Meaning:

- **text** is analyzed for full-text search via an analyzer.
- **keyword** suits exact values such as productId, tenantId, categoryId, or status codes.
- **long** stores integers for range filtering and sorting.
- **boolean/date** reflect data types used in filters.
- **sourceVersion** records which version of the source entity the index reflects.

This is a simplified illustrative mapping. For Vietnamese text, verify analyzers/dictionaries, diacritic normalization, synonym rules, and mappings in your target product. Do not turn every field into text; an exact filter on a business status should not pass through a natural-language text analyzer.

### 5.2. Indexing a Document

~~~http
PUT /products_v1/_doc/T1%23P1001
Content-Type: application/json

{
  "productId": "P1001",
  "tenantId": "T1",
  "title": "Noise-canceling headphones",
  "description": "Wireless headphones for commuting",
  "brand": "AudioNova",
  "categoryId": "HEADPHONE",
  "tags": ["wireless", "noise-canceling"],
  "priceMinor": 1590000,
  "currency": "VND",
  "inStock": true,
  "status": "ACTIVE",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-11-14T08:00:00Z"
}
~~~

The document ID here combines tenant and productId so two tenants sharing a productId do not overwrite each other in a shared index. ID encoding must be consistent and avoid ambiguous string concatenation.

**Note:** Indexing a document updates a search projection. It does not create an order or check stock; projection updates usually flow from a sync pipeline rather than direct client calls.

### 5.3. Text Search Combined with Filters

~~~http
GET /products_v1/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "headphones",
            "fields": ["title^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "T1" } },
        { "term": { "status": "ACTIVE" } },
        { "range": { "priceMinor": { "gte": 500000, "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    { "productId": { "order": "asc" } }
  ],
  "size": 10
}
~~~

In this example:

- **multi_match** searches multiple fields; title is weighted higher than description.
- **term** performs exact matches on keyword fields.
- **range** filters by price bounds.
- **_score** ranks by relevance.
- **productId** acts as a tie-breaker for deterministic ordering when scores match.

**Never treat a search hit as confirmation of immediate purchasability.** Price, status, or inventory may have changed at the source right after the index updated.

## 6. A Successful Write Is Not Immediately Searchable

### 6.1. Index Update Lifecycle

In **near-real-time search** engines, accepting a write and making the document visible to search queries can happen at different moments.

~~~text
t0: Business service updates product P1001.
t1: Pipeline receives the change and sends an index request.
t2: Search engine acknowledges the index operation.
t3: Refresh mechanism makes the new version visible to search.
t4: User runs a query and sees the updated data.
~~~

Lag can accumulate across stages:

1. From source commit to event emission.
2. From event emission to worker processing.
3. From worker issuing the index request to completion.
4. From index operation to refresh/search visibility.

**Total lag** is the sum across all stages, not merely the search engine's refresh interval.

### 6.2. Refresh Differs from Commit and Replication

Terms to distinguish:

| Term | Question |
|---|---|
| Acknowledged write | Under what API semantics did the search engine accept and process the write? |
| Refresh | Is the new document visible to matching search queries yet? |
| Flush / persistence | How is state written to durable storage structures? |
| Replica acknowledgment | How many replicas are required/awaited at write time? |
| Source commit | Has the authoritative state in the operational system been committed? |

An index operation returning success does not mean the document appears immediately in every query. Conversely, forcing frequent refreshes to shrink lag increases cost and cuts throughput; balance this against product needs.

### 6.3. Searching vs. Fetching a Document Directly by ID

Some search engines offer direct get-by-ID read paths with different real-time semantics from inverted-index search queries. You can therefore observe:

~~~text
Get by document ID -> sees the latest update.
Search via query   -> temporarily does not see that update yet.
~~~

Do not generalize from one read path to all read paths. Exact behavior and consistency depend on API, routing, replication, and version. Even less should a search record serve as final proof that the operational store committed an order.

## 7. An Architectural Flow: Operational Store → Search Index

### 7.1. Typical Components

~~~mermaid
flowchart TD
    UI["Web / Mobile"] --> API["Catalog API"]
    API --> DB["Operational DB"]
    DB --> OUT["Outbox / CDC"]
    OUT --> BUS["Queue / Event stream"]
    BUS --> WORKER["Search projection worker"]
    WORKER --> INDEX["Search index"]
    UI --> SEARCH["Search API"]
    SEARCH --> INDEX
    SEARCH --> API
    API --> CHECK["Verify price, permissions, stock at source"]
~~~

Write and read flows must be separated:

**Write flow:** Application updates business state in the authoritative database. Changes are emitted and transformed into search documents.

**Discovery read flow:** Search API queries the index to retrieve matching candidates.

**Transaction execution flow:** When a user buys, reserves, or pays, the system verifies required conditions at the authoritative source and executes a protected write.

### 7.2. Why Not Write to Two Independent Systems and Call It Done?

Code that looks simple:

~~~javascript
await businessDatabase.updateProduct(productId, change);
await searchEngine.indexDocument(productId, projection);
return { ok: true };
~~~

carries **dual-write risks**:

- Business DB write succeeds, search write fails → stale index.
- Search write succeeds, business write fails if reordered → results expose invalid data.
- Process crashes between the two calls → nothing automatically recovers the missing step.
- Two concurrent updates arrive at search out of order → older version overwrites newer version.

Never assume two API calls to two separate systems form a transaction just because they run sequentially. You need a recoverable sync mechanism.

### 7.3. Transactional Outbox

A common pattern when the source supports transactions is writing the **business record** and **outbox event** in the same transaction.

Pseudocode example:

~~~text
transaction:
    UPDATE product P1001:
        priceMinor = 1490000
        version = 43

    INSERT outbox:
        eventId = EVT-9081
        entityType = PRODUCT
        entityId = P1001
        entityVersion = 43
        eventType = PRODUCT_CHANGED

commit
~~~

A worker reads the outbox—or a CDC tool tails committed changes—and updates the search index.

Benefit: When the transaction commits, both the business change and the event record exist atomically at the source. This eliminates the gap where “DB committed, but event was lost because the app crashed before publishing.”

**Limitations:** An outbox does not guarantee the worker receives an event only once, does not make search updates instantaneous, and does not replace ordering, retries, or monitoring. Outbox polling/relay must support retries and prevent event loss.

### 7.4. CDC (Change Data Capture)

**CDC** extracts changes from the data source via its native mechanism, such as a database transaction log or change stream. Workers can build search documents from those change records.

Example:

~~~text
Product P1001 / version 42 -> price = 1,590,000
Product P1001 / version 43 -> price = 1,490,000
Product P1001 / version 44 -> status = INACTIVE
~~~

A pipeline consumes these changes, computes the projection, and indexes into a document with a deterministic ID.

**Never assume** every source's CDC gives global ordering across all partitions, exactly-once delivery, or infinite event retention. Check ordering scope, retention, consumer checkpoints, and recovery semantics.

### 7.5. Snapshots and Change Streams

When building an index initially, you may need to:

1. Read a snapshot/scan of the source data.
2. Start capturing changes occurring while the snapshot runs.
3. Resolve overlaps, duplicates, or out-of-order events between snapshot and stream.
4. Verify the index has caught up to the target checkpoint.

Simply scanning the full source and starting event consumption **after the scan finishes** risks missing changes made during the gap. Choose a snapshot + CDC protocol that stitches seamlessly.

## 8. Handling Duplicates, Out-of-Order, and Late Events

### 8.1. An Event Can Be Delivered Multiple Times

In queues or event streams with at-least-once delivery, a worker may see:

~~~text
EVT-9081: Product P1001, version 43
EVT-9081: Product P1001, version 43   // redelivered
~~~

If the projection derives from full state and writes to the **same document ID**, the operation can be made idempotent. If a worker blindly increments counters per event delivery, retries corrupt results.

Distinguish:

- **eventId:** Identifies a delivered event (which may be redelivered).
- **entityId:** Identifies the business entity.
- **entityVersion:** Monotonic version of that entity.
- **projectionVersion/schemaVersion:** Version of the indexing projection logic.

### 8.2. Out-of-Order Events

Suppose:

~~~text
P1001 version 43: price = 1,490,000
P1001 version 44: status = INACTIVE
~~~

Due to retries or parallel workers, version 44 might reach search before version 43. If the worker overwrites unconditionally, the index reverts to an obsolete state.

A sound rule:

> Only apply an entity's projection if its source version is **newer than the version already reflected in the index**, or enforce an equivalent ordering mechanism.

Pseudocode example:

~~~text
onProductChanged(event):
    current = loadLatestProductFromSource(event.productId)
    candidate = project(current)

    conditionalIndexUpsert(
        documentId = current.tenantId + "#" + current.productId,
        payload = candidate,
        version = current.version,
        onlyIfNewerThanIndexedVersion = true
    )
~~~

Some search engines support external versioning or optimistic concurrency; syntax and semantics vary by API. Without suitable compare-and-set support, serialize processing per entity key, track versions in a CAS-capable store, or use an equivalent safeguard.

**Re-reading the source** alone does not eliminate all races: two workers can read two different versions at slightly different times and still write out of order. Protect at the projection apply step or serialize execution.

### 8.3. Delete Events and “Resurrection” Risk

If P1001 is deleted at version 45, the worker removes the document from the index. If an older version 44 event arrives late and re-indexes P1001, the deleted product **reappears**.

Mitigations include:

- Storing a **versioned tombstone** recording deletion and rejecting older events.
- Retaining a versioned DELETED/INACTIVE status in the projection rather than immediate physical removal.
- Using the search engine's versioned delete mechanism if supported, accounting for tombstone/version retention windows.
- Reconciling against the source during reindexes so only eligible entities are included.

Never treat an index DELETE call as a permanent guarantee that an old event cannot recreate the document.

### 8.4. Partial Updates Are Risky When Events Lack Context

Example event:

~~~json
{
  "productId": "P1001",
  "version": 46,
  "changedFields": { "categoryId": "HEADPHONE" }
}
~~~

The search document also holds categoryName, tags, visibility, price, and brand name. A partial event may lack enough context to rebuild all derived fields.

Two strategies:

1. **Full projection:** Worker loads authoritative data and rebuilds the entire document.
2. **Partial projection:** Worker updates affected fields via explicit rules, managing dependencies and version order.

Full projection avoids hybrid states stitched from mixed versions at the cost of extra source reads; partial projection saves payload work in some flows but gets complex when fields depend on one another.

## 9. Which Store Holds Authority for Correctness?

### 9.1. Search Results Are Only Purchase Candidates

Suppose the search index shows:

~~~json
{
  "productId": "P1001",
  "priceMinor": 1590000,
  "inStock": true,
  "status": "ACTIVE"
}
~~~

Meanwhile, the operational source has changed:

~~~json
{
  "productId": "P1001",
  "priceMinor": 1690000,
  "stockAvailable": 0,
  "status": "ACTIVE",
  "version": 48
}
~~~

If the application lets an order succeed solely because search reported inStock = true and price 1,590,000, it risks **overselling** or locking the wrong price.

A safer flow:

1. Search returns candidate productIds and display info that may be briefly stale.
2. When the user opens details or clicks buy, the app fetches current info from the authoritative service.
3. At checkout, the operational service checks price, status, and stock atomically at write time.
4. If values changed, notify the user and ask them to confirm updated terms when required.

Checking on the detail page **still does not replace** checking when reserving stock. Two users can both view “1 left” and buy concurrently. Invariants must be enforced via conditional writes or properly scoped transactions.

### 9.2. Business Uniqueness Must Be Enforced at Write Time

A search index may use productId as its document ID. That does not enforce uniqueness for:

- Order numbers in the Order service.
- Usernames per tenant.
- Seat assignments for a showtime.
- Payment idempotency keys.
- External partner transaction IDs.

For instance, “one username per tenant belongs to one account” must be enforced in the account store via unique constraints, reservation locks, or conditional writes. Querying search for “username not found” before creating an account is a racy **check-then-write**.

### 9.3. Ownership and Legal/Booking State

In a car rental app, a search document might show a car as “available.” Whether it can actually be booked during window X also depends on:

- Confirmed reservations.
- Maintenance blocks or vehicle holds.
- Owner availability rules.
- Cancellation/hold policies and dispute states.

These conditions change rapidly across multiple records. Search helps find vehicles by city, type, amenities, and reference price; the **Booking service** decides whether a reservation succeeds.

Never treat a search hit as a **reservation lock** or proof of transactability.

## 10. Read Architecture: Search, Hydrate, and Verify

### 10.1. Separating “Discovery” and “Execution”

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Search API
    participant I as Search index
    participant C as Catalog/Inventory
    participant O as Order service
    U->>S: Search "headphones" under 2M VND
    S->>I: Full-text + filter
    I-->>S: List of productIds and scores
    S-->>U: Candidate list
    U->>C: View details of P1001
    C-->>U: Current price and status
    U->>O: Place order for P1001
    O->>C: Conditionally check/reserve inventory
    C-->>O: Success or conflict
    O-->>U: Order result
~~~

When displaying results, two common strategies exist:

**A. Return fields directly from the index:** Fast, fewer hops, suitable for descriptive fields tolerating brief staleness.

**B. Search returns IDs; application hydrates top hits from source:** Shows fresher state and tighter access checks, at the cost of extra reads and potential post-search list shifts.

Both can be combined: serve descriptive snippets from the index, while verifying final price, stock, permissions, or sensitive status from the source before critical actions.

### 10.2. Hydration Edge Cases

If the index returns 10 IDs but the source reveals 3 were hidden or deleted, the Search API may be left with 7 items. The application must decide:

- Fetch additional candidates to top back up to 10?
- Preserve the original search score order?
- If stock just hit 0, hide the item or label it “out of stock”?
- If a cross-tenant item leaked into the index due to a filter bug, does the source block it before sensitive fields are returned?

Do not treat hydration as a bandage for broken indexing. The pipeline must still stay accurate, monitored, and recoverable.

### 10.3. Search Results Can Shift Between Pages

While a user views page 1, new documents get indexed or scores shift. If page 2 uses simple offset pagination, results can repeat or be skipped.

Search engines provide deep pagination tools like search_after or point-in-time/snapshot reads depending on the product. Use stable sort tie-breakers, cursors, and query limits.

An index snapshot at time T **never proves price/stock remain valid at order time T+1**. “Consistent pagination” and “correct transactions” are separate problems requiring separate solutions.

## 11. Search Mappings and Models Differ from Business Schemas

### 11.1. Text and Keyword Fields Serve Different Operations

Example:

~~~text
name        = "Noise-canceling headphones" -> text, for full-text search
productId   = "P1001"                      -> keyword, for exact match
categoryId  = "HEADPHONE"                  -> keyword, for filter/facet
priceMinor  = 1590000                      -> long, for range/sort
updatedAt   = ISO timestamp                -> date, for time filter
~~~

Mapping productId as text with an inappropriate analyzer can break exact ID filters. Mapping title solely as keyword limits word search compared to text analysis. A single field can use multi-fields when both full-text search and exact sorting/filtering are needed.

**Business schemas** focus on validity, relationships, and data rules. **Search mappings** focus on query paths, tokenization, scoring, and index structures.

### 11.2. Denormalization Helps Reads but Costs on Updates

Suppose category name “Headphones” is repeated across 100,000 product documents. The search page can display category names immediately without a query-time JOIN.

However, renaming a category may require updating many documents. Some engines support update-by-query or reindexing; account for CPU, I/O, refresh, and latency impacts. Never assume updating one source entity is always a tiny write in the index.

**Practical rule:** Index only fields required for searching, filtering, sorting, faceting, and result display; avoid turning the index into a purposeless full mirror of the entire operational database.

### 11.3. Mapping/Analyzer Changes May Require Reindexing

Some mapping updates can apply on a live index, while many field-type or text-analysis changes require **creating a new index and reindexing data**.

If a team switches from a simple analyzer to a dedicated Vietnamese word segmenter, previously indexed documents are not automatically re-tokenized just because the configuration changed.

Thus, search schemas require **their own versioning and migration workflow**, distinct from operational database migrations.

## 12. Reindexing, Backfilling, and Safe Cutovers

### 12.1. Why Must You Be Able to Rebuild the Index?

A search index may need to be rebuilt when:

- Changing an analyzer or mapping.
- Adding a new searchable field.
- Changing denormalization logic.
- Fixing a projection bug that corrupted indexed data.
- Recovering from index loss.
- Upgrading search engine versions or changing sharding strategy.

If the index is a **rebuildable read model**, the operational source and pipeline must retain enough data to reconstruct valid state.

### 12.2. Blue–Green Index Pattern

Instead of mutating a live serving index riskily:

~~~text
products_v1  <- Search API reads here

Create products_v2 with new mapping
    |
    +-- Backfill source data
    +-- Stream live changes from CDC/outbox
    +-- Reconcile data
    +-- Catch up to target checkpoint
    |
    v
Switch search alias from products_v1 to products_v2
    |
    v
Monitor and keep an appropriate rollback path
~~~

Aliases let you swap target indexes without modifying every client. However, switching the alias is only one step; ensure **the new index is complete and caught up** before cutover.

### 12.3. Pre-Cutover Verification

Do not just check whether document counts match. Check:

- Count of eligible source entities vs. indexed documents.
- Missing IDs, extra IDs, or duplicates from document ID construction.
- Mismatches in critical fields: tenantId, status, price, category.
- Sync lag and pipeline watermark/checkpoint.
- Critical queries: full-text, filters, facets, sorts, autocomplete.
- Projection errors, dead-letter queue backlog, and retry health.
- Whether sensitive or deleted records are leaking.

**Zero count difference is not proof of a 100% accurate index.** Two indexes can have identical document counts while differing in content or ID sets.

### 12.4. Source Changes During Reindexing

If a backfill runs for hours, source data keeps changing. The process must capture a snapshot boundary and consume changes after that boundary.

Example:

~~~text
T0: Record CDC checkpoint.
T1: Start scanning source for products_v2.
T2: During scan, P1001 changes from ACTIVE to INACTIVE.
T3: Reconcile backfill and CDC by sourceVersion.
T4: Verify v2 has caught up to the required checkpoint.
T5: Switch alias to v2.
~~~

If you only backfill and switch aliases, v2 can end up reflecting older versions than v1. A sound procedure reconciles source versions and guards against out-of-order events.

## 13. Data Deletion, Privacy, and Security

### 13.1. Deleting at the Source Does Not Immediately Remove from Search

When a product is removed, an article is hidden, or personal data is erased at the source:

1. A delete/hide event must flow through the pipeline.
2. The worker must delete or update the projection.
3. The search engine must make the change visible via refresh.
4. Result caches, suggestions, snapshots, or old indexes may also retain data needing cleanup.

This lag can be critical for **data requiring immediate removal due to permissions or legal mandates**. Never rely on search eventual consistency if the system promises revoked sensitive documents will never appear after time T.

You may need result-time permission checks, revocation blocklists, priority sync lanes, or audited deletion workflows with verification evidence.

### 13.2. Search Does Not Replace Authorization

A multi-tenant shared index holds a document:

~~~json
{
  "tenantId": "T1",
  "productId": "P1001",
  "title": "Internal product"
}
~~~

The Search API must enforce tenant filters and access rules. Yet relying solely on a client-supplied **term filter** is unsafe if clients can tamper with tenantId.

Principles:

- Derive tenant/identity from trusted authentication context, never untrusted client parameters.
- Read permissions may require verification at the source or through a document-level authorization layer with suitable guarantees.
- Store only necessary fields in the search index; avoid indexing sensitive IDs, tokens, secrets, or unneeded personal data.
- Account for transport encryption, credential scoping, auditing, and data policies.
- Suggestions, highlights, and aggregations can also leak info if security filters are applied inconsistently.

### 13.3. Counts Can Leak Information Too

Suppose a user lacks permission to view confidential documents. If a query returns 0 documents yet a facet still displays “Confidential documents: 120,” the application has leaked restricted metadata.

Therefore, **every form of search output**—hit lists, totals, suggestions, aggregations—must enforce the same authorization boundary.

## 14. Cases Where Search Can Act as the Primary Store

The rule “search is only a projection” is a **very common architectural pattern**, not an absolute law. Some systems use a search engine directly as the primary store for:

- Logs and system observability data.
- Event indexes and documents for exploration or analytics.
- Datasets where search is the dominant workload.

Even when search is the primary store, teams must still answer:

1. Under what contract is data created and stored durably?
2. Are unique constraints needed beyond document ID?
3. Are there multi-entity transactions or money/inventory invariants?
4. Is strong read-after-write consistency required?
5. On node, shard, index, or mapping failure, where is data recovered from?
6. How are retention, backups, snapshots, auditing, and privacy handled?

Storing tolerably bounded logs with a replay pipeline differs from a money-transfer system or ledger requiring strict correctness. **Choose the authoritative store by invariants and responsibilities**, not merely by product name.

## 15. Typical Failure Modes

| Incident | User-visible symptom | Possible cause | Mitigation |
|---|---|---|---|
| New product missing from search | Created item cannot be found | Pipeline lag or pending refresh | Monitor lag; design read-after-write UX |
| Hidden product still appears | Invalid items in results | Delayed or failed delete event | Filter current status/permissions; handle deletes/tombstones |
| Price in search differs from cart | Price changes between screens | Stale index or separate pricing rules | Finalize price at operational source; notify user on change |
| Out-of-stock item still appears | User clicks buy and gets rejected | Inventory changed faster than index | Check/reserve stock atomically at transaction time |
| Old event overwrites new state | Name, price, or status reverts | Out-of-order delivery | Enforce sourceVersion check at apply step |
| Index missing many products | Incomplete search results | Stopped worker, full DLQ, failed backfill | Measure lag, retry, reconcile IDs, reindex |
| Wrong facet counts | Filter counts mismatch | Missing data, lag, wrong scope | Define count semantics; verify pipeline |
| Slow search after analyzer change | Higher latency or altered results | Tokenization/reindex and resource pressure | Benchmark and test new index before cutover |
| Cross-tenant data leak | Unauthorized documents visible | Faulty filter/ACL or over-exposed projection | Enforce trusted authorization at the API |
| Deleted data remains in old snapshot/index | Privacy risk | Incomplete retention and deletion workflow | Extend deletion/retention policies across all copies |

## 16. Designing Operational Metrics for the Search Pipeline

### 16.1. Source-to-Index Lag

A useful metric:

\[
\text{index lag} =
t_{\text{visible in search}} -
t_{\text{source commit}}
\]

Measure percentiles (p50, p95, p99), not averages alone. Measuring only worker-to-index request latency misses queue wait time and refresh delay.

Example:

~~~text
Product P1001 committed at 08:00:00
Event reached worker at    08:00:08
Index request completed at 08:00:10
Document searchable at     08:00:11

Observed commit-to-searchable lag = 11 seconds
~~~

Numbers are illustrative; real lag depends on load, refresh, indexing, replication, and other factors. When requiring “new products appear within 5 seconds,” specify which percentile, which region, and from which starting event the target is measured.

### 16.2. Metrics to Monitor

| Metric | What it detects |
|---|---|
| Event backlog / consumer lag | Pipeline slowing down or stalled |
| Oldest unprocessed event age | Events stuck for too long |
| Projection failures / retries / DLQ | Missing data due to transformation errors |
| Search refresh/searchability lag | Indexed writes not yet query-visible |
| Source–index ID reconciliation | Missing or orphaned documents |
| SourceVersion gap | Index reflecting stale versions |
| Query latency p95/p99 | Search too slow under load |
| Zero-hit rate | Common queries returning no hits |
| Authorization rejections | Permission leaks or misconfigured filters needing investigation |
| Index/storage growth | Shard, segment, and retention cost |

With freshness SLAs, alert on oldest unprocessed event age or stale projection rate—not just search cluster CPU or request rate.

### 16.3. Handling Temporary Search Outages

If the search cluster fails, the application needs an agreed fallback strategy:

- Return a clear search error allowing users to retry.
- Serve cached catalogs or results with explicit freshness bounds.
- Offer simple exact-code lookup against the source if pre-designed.
- Keep existing order creation and order viewing independent if the business allows.

Never blindly convert every search query into a full table scan on the operational database: that can turn a search outage into an operational database overload.

## 17. Practice Exercises

### Exercise 1. Classify Responsibilities

Given these requirements:

1. User searches “bluetooth headphones” and filters by brand.
2. User checks whether a product is in stock.
3. System reserves one unit of stock when a customer clicks buy.
4. User gets suggestions for products matching related keywords.
5. System guarantees order numbers never collide.
6. Customer support checks whether an order has been paid.

Classify: which belong to the **search index**, which require the **authoritative operational store**, and which can use **both at different stages**.

**Hint:** 1 and 4 are discovery tasks. 3 and 5 must be protected at the operational write path. 2 can show approximate stock from search while verifying at the source before ordering; 6 depends on the authoritative state of Order/Payment services.

### Exercise 2. Find Dual-Write Bugs

Given pseudocode:

~~~javascript
await db.updateProduct(productId, { priceMinor: 1200000 });
await search.index(productId, { priceMinor: 1200000 });
~~~

Tasks:

1. List at least three ways the two stores can diverge.
2. Propose a transactional outbox or CDC alternative.
3. If a worker receives the same event twice, what must be protected?
4. If event version 11 arrives after version 12, how do you prevent overwriting newer with older?

**Hint:** A transaction at the source only protects writes inside that source's transaction, not an external search API. An outbox records the change; workers still need retries, idempotency, version checks, and reconciliation.

### Exercise 3. Deleted Data Resurrection

Suppose:

~~~text
v42: P1001 is ACTIVE
v43: P1001 is DELETED

Worker A processes v43 first and deletes the document.
Worker B processes v42 later and re-indexes the ACTIVE document.
~~~

Tasks:

1. Explain why this is an event-ordering bug.
2. Propose a versioned tombstone or versioned delete mechanism.
3. Describe how reindexing avoids recreating deleted items from old snapshots.
4. Explain why calling DELETE and discarding version state can be insufficient.

### Exercise 4. Mappings and Queries

Suppose products must be queried by:

~~~text
title        : full-text
brand        : exact filter
priceMinor   : price range
tenantId     : tenant access filter
createdAt    : sort by recency
~~~

Choose suitable mapping types (text, keyword, number, date), write a bool query structure with one full-text clause and at least two filters, and explain why tenantId must not be accepted directly from unverified client parameters.

### Exercise 5. Zero-Downtime Reindexing

The team wants to change the Vietnamese analyzer on the products index.

Create a plan covering:

1. Creating a new index version with the new mapping/analyzer.
2. Backfilling from the operational source.
3. Capturing live source changes during the backfill.
4. Verifying ID counts, versions, sensitive records, and critical queries.
5. Switching the alias once checks pass.
6. Monitoring and keeping a rollback plan if new results fall short.

Explain why “changing the analyzer on a live index” does not automatically reindex existing documents under the new rules.

### Exercise 6. Car Rental Scenario

A car rental app lists vehicles by location, type, amenities, and reference price. Customers filter “7-seater in Da Nang with child seat” and book from 09:00 to 17:00.

Identify:

- Which fields belong in the search index for searching and filtering?
- Which data must the Booking service verify directly before confirming?
- If an owner hides a vehicle while the search update lags, what should the API do to avoid exposing locked cars?
- If two customers pick the same car for the same slot, why are search results insufficient to prevent double-booking?

**Hint:** Search handles discovery by location/amenities; Booking owns schedule conflicts, booking eligibility, and lock status at confirmation time. Concurrency-safe checks or reservations at the authoritative source are required.

## 18. Summary

**Search engines** and **operational data stores** typically serve two complementary goals:

1. **Search indexes** are optimized for text matching, filtering, ranking, faceting, suggestions, and discovery; data may be transformed, denormalized, and visible after a lag.
2. **Operational stores** hold authoritative state and enforce invariants within what the chosen technology and design genuinely guarantee.
3. **Search results are candidates**, never a guarantee that an item is in stock, priced identically, or safe to transact upon.
4. **Outbox/CDC and projection workers** move data from source to index, yet must address duplicates, version ordering, deletes, lag, and recovery.
5. **Reindexing, security, and privacy** belong in the design from day one: indexes can hold stale data, deleted items, or sensitive fields that must not leak.
6. **Exceptions exist:** Search engines can serve as primary stores for workloads like logs/observability, provided the choice accounts for durability, transactions, consistency, auditing, and recovery needs.

A sound design begins with the question: **“Which component holds authority over business truth, and which component only helps locate potentially relevant items?”** When that boundary is clear, the system gains search speed and flexibility without sacrificing the correctness of orders, payments, inventory, or access control.
