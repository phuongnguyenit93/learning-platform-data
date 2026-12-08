# When to Use Elasticsearch and When to Keep the Source of Truth Elsewhere

## Objectives and Context

Elasticsearch is a document indexing, search, and analytics engine built on Apache Lucene. When designing an application, the critical question is not just **"What can Elasticsearch find?"** but also **"Should Elasticsearch be the system of record for business truth, or serve a specialized read projection?"**. That choice directly affects correctness, update lag, operational cost, and disaster recovery.

Within **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, this lesson places Elasticsearch inside real application architectures: using inverted indexes, analyzers, Query DSL, relevance scoring, aggregations, and vector search in the right places, while recognizing when you still need a transactional database, analytics warehouse, or object storage. Subsequent lessons dive deeper into mappings, shards, query optimization, security, snapshots, and Java/Spring Data Elasticsearch integration.

After this lesson, learners will be able to:

- Identify requirements where Elasticsearch delivers genuine advantages.
- Distinguish **system of record**, **search index**, and **read model**.
- Choose how to combine Elasticsearch with PostgreSQL, MySQL, event streams, or other stores.
- Sketch flows for writes, synchronization, search, error handling, and reindexing.
- Evaluate consistency, operational, and security boundaries before moving to production.

## 1. What Problems Does Elasticsearch Solve Well?

### 1.1. Full-Text Search with Relevance Ranking

A query like "tai nghe khử ồn dùng họp online" (noise-canceling headphones for online meetings) is not a simple equality check against product names. Users may make typos, omit diacritics, swap word order, use near-synonyms, or expect the best-fitting results at the top.

Elasticsearch fits well when an application needs to combine multiple capabilities:

- **Full-text search:** analyzing text into tokens, searching across multiple fields, phrases, or variants.
- **Relevance scoring:** ranking results by match quality and extra signals; for lexical queries, BM25 is the common default.
- **Highlighting:** surfacing text snippets matching keywords.
- **Autocomplete / search-as-you-type:** suggestions while typing, designed via suitable mappings and analyzers.
- **Fuzzy search:** tolerating typos within bounds and with controlled query cost.
- **Filtering and sorting:** combining keywords with statuses, labels, price ranges, timestamps, or other attributes.

The inverted index retrieves documents containing matching tokens far more efficiently than repeatedly running substring scans across a large table. Still, real-world advantage must be measured on actual workloads; relational databases also have full-text search and indexes that suffice for many small or medium systems.

**Example:** an e-commerce store needs to search "cà phê rang mộc", prioritize product names, filter by brand and price range, paginate, and show counts per category. Elasticsearch is a strong candidate to evaluate because this combination aligns with its search model.

### 1.2. Fast Filtering and Aggregation on Indexed Data

Elasticsearch supports aggregations: bucket counts, time histograms, numeric statistics, and nested analytics within the same search request.

For example, a product filter sidebar can display:

- How many products exist in each category?
- What is the price range of the current result set?
- How are records distributed by update date?
- How many error events occurred per service within the selected time window?

Fields used for filtering, sorting, and aggregations typically use types like **keyword**, numbers, dates, and booleans, backed by columnar access via **doc values**. A **text** field designed for tokenization is not automatically the right choice for every group/sort operation.

**Important limit:** not every aggregation is exact or cheap. For example, `cardinality` estimates distinct values approximately; distributed `terms` aggregations can have approximation errors or bucket limits depending on query structure. Financial statistics or numbers requiring exact reconciliation must still be verified against the authoritative source and appropriate algorithms.

### 1.3. Log, Event, and Observability Lookup

At high log volumes, operators want to filter by time, service, trace ID, severity, and message, and analyze trends. Elasticsearch can serve as the search layer of an observability pipeline.

This does not require storing all logs indefinitely in Elasticsearch. A common pattern keeps raw archives or long-term retention in object storage, while Elasticsearch holds query-hot datasets sized by retention, storage tiers, and budget.

### 1.4. Geospatial and Semantic Search

Elasticsearch supports geospatial data types and queries by distance, bounding region, or spatial relationships. For vector-represented data, it also supports retrieval based on proximity in vector space, including approximate nearest-neighbor search where features and configuration apply.

Examples:

- Finding stores within a specified radius and filtering by category.
- Retrieving document chunks relevant to a question using embeddings.
- Combining keyword signals, filter conditions, and vector similarity scores in one search system.

**Vector search does not guarantee business-accurate answers.** Quality depends on embeddings, data, access permissions, score fusion methods, and relevance evaluation sets. A vector index does not automatically replace the source database or enforce document read permissions.

## 2. When Should Elasticsearch Not Hold Business Truth?

Separate two responsibilities:

- **System of record:** the authoritative store deciding the true state of an entity under business rules—such as balances, paid orders, committed inventory counts, or ownership relations.
- **Search index / read model:** a representation optimized for search and reads, rebuildable from the system of record and typically updated asynchronously.

Elasticsearch is a storage system with writes, reads, replication, optimistic concurrency, and snapshots. It is **not merely a cache**. However, when an application requires relational constraints, multi-record coordinated transactions, or strict business state control, a transactional database is usually better suited as the primary source.

### 2.1. Multi-Entity Transactions and Business Constraints

Consider placing an order: the system must confirm the order, deduct inventory, record payment, and prevent overselling. A single action can span multiple tables and consistency invariants.

Elasticsearch provides atomicity at the single-document operation level and supports optimistic conflict control, yet **does not provide multi-document ACID transactions equivalent to relational transactions** to commit or roll back all those steps together.

Therefore:

- Recording orders, payments, quotas, authoritative inventory: use a transactional system with appropriate constraints.
- Searching products, filtering active status, fuzzy suggestions: Elasticsearch works well.
- When the user clicks "Place Order": re-verify price, stock, and purchase eligibility against the transactional source; never rely solely on search results for the final decision.

### 2.2. Complex Relationships and Frequently Mutating Data

Elasticsearch handles documents well, but is not a drop-in replacement for arbitrary joins, foreign keys, unique constraints, or multi-table distributed updates. Search data is usually **denormalized**: attributes needed for display or filtering are embedded into the same document.

For instance, a product search document includes brand name and category name. When a brand changes its name, many affected documents may need reindexing. That is a cost of optimizing for reads.

In systems with dense relationships and constant small updates, the cost of syncing, reindexing, and resolving inconsistent views can outweigh search benefits.

### 2.3. Requirements to "Immediately Read Just-Written Values" via Search

Elasticsearch follows a **near real-time search** model: an acknowledged write is not guaranteed to appear immediately in **_search** results; documents typically become searchable after an appropriate refresh. Some get-by-ID APIs have different real-time semantics from search, yet this does not turn the whole engine into a synchronous transactional database.

You can ask to wait for refresh on specific writes when truly necessary, trading off latency and resource overhead. Even then, that does not create an atomic transaction between Elasticsearch and another database.

If a payment confirmation screen must immediately show the newly committed status, read that status from the transactional source. A search results page can usually tolerate updates arriving a few seconds later per a defined SLA.

### 2.4. Authoritative Data Requiring Long-Term Retention, Reconciliation, or Replay

Examples typically belonging elsewhere:

- **Ledgers, payments, and transaction logs:** prioritize correctness, auditability, and constraints.
- **Raw events kept for replay:** can live in an event log or object storage with suitable retention policies.
- **Large-scale historical analytics and BI:** a data warehouse or lakehouse is often better for joins, ETL, columnar scans, and certified reporting.
- **Original files, images, videos, PDFs:** usually stored in object storage; Elasticsearch holds metadata, extracted text, and reference paths or IDs.
- **Sensitive personal data:** requires reviewing access rights, purpose, deletion lifecycle, and replication scope; do not blindly index every field.

### 2.5. Quick Decision Table

| Primary Need | Approach to Evaluate First | Role of Elasticsearch |
|---|---|---|
| Primary-key lookups, simple CRUD, modest data size | Existing database and standard indexes | Likely not needed yet |
| Multi-field full-text search, ranking, suggestions, flexible filters | Elasticsearch or dedicated search engine | Search layer |
| Placing orders, deducting stock, payments, balances | RDBMS or suitable transactional system | Search replica, never transaction arbiter |
| Time-based log/event dashboards | Event pipeline, suitable storage, search/analytics engine | Hot queries within retention |
| Document retrieval via embeddings | Benchmarked vector-capable search engine | Vector indexing and search, optionally hybrid with keywords |
| Complex BI aggregations, certified historical reconciliation | Data warehouse / lakehouse or analytical DB | Can support targeted operational queries |
| Searching metadata of large files | Object storage + metadata source | Stores index and references to files |
| Self-contained search-centric data without complex transactions | Consider Elasticsearch as primary store after evaluation | Can act as primary store if full operational constraints are accepted |

This table guides initial selection and does not replace real benchmarks. Small scales and simple queries should usually test the existing database's indexes and full-text search before operating an additional distributed system.

## 3. Hybrid Architecture: Database as Source of Truth, Elasticsearch as Search Model

Suppose a retail system has:

- PostgreSQL storing products, variants, prices, inventory, and publication status.
- Elasticsearch storing a flattened search document per product or per variant depending on display rules.
- A Search API calling Elasticsearch for relevant matches.
- An Order Confirmation API reading authoritative data and executing transactions in PostgreSQL.

### 3.1. Data Flow Diagram

~~~mermaid
flowchart LR
    U["User"] --> API["Application / Search API"]
    API -->|"Business writes"| DB[("PostgreSQL<br/>System of record")]
    DB -->|"Same transaction"| OUT[("Event outbox")]
    OUT -->|"CDC / publisher"| C["Indexer worker"]
    C -->|"Upsert / Delete"| ES[("Elasticsearch<br/>Search read model")]
    API -->|"Search / filter / rank"| ES
    ES -->|"IDs and search fields"| API
    API -->|"Verify status / permissions / price when needed"| DB
    DB -.->|"Full scan for reindex / reconciliation"| C
~~~

**Why two read paths exist:** when users type keywords, Elasticsearch returns results and relevance scores. When an action needs real-time authoritative accuracy, the application checks or reads back from PostgreSQL. If security or current state cannot tolerate stale data, verifying against the authoritative source is mandatory before exposing sensitive data or committing an action.

### 3.2. Designing Search Documents Around Read Needs

Relational tables might split product, category, brand, and inventory. The search index can consolidate lookup fields into one document:

~~~json
{
  "productId": "P-123",
  "name": "Máy pha cà phê tự động",
  "description": "Có chế độ xay và pha espresso",
  "categoryId": "coffee-machine",
  "categoryName": "Máy pha cà phê",
  "brandName": "Acme",
  "price": 2450000,
  "isActive": true,
  "updatedAt": "2026-11-29T09:00:00Z",
  "sourceVersion": 42
}
~~~

This document is optimized for search and differs from the normalized source schema. **sourceVersion** tracks which business version has been reflected in the index. Rapidly changing attributes like live stock require care: they can be indexed for approximate filtering, yet final checkout must verify against the database.

Modeling one document per product versus one per variant is a business design choice. If users filter by size, color, and per-variant availability, flattening everything onto a single product document without preserving per-variant relationships can return false matches. In that case, choose an appropriate document granularity or `nested` structure and measure query cost.

### 3.3. Illustrative Mapping

The API call below illustrates a minimal product index. It uses **text** for name/description and **keyword** for IDs/categories; **name.raw** supports exact matching/sorting only if business requirements actually call for it.

~~~http
PUT products_search_v1
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "productId": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text", "analyzer": "folded_text" },
      "categoryId": { "type": "keyword" },
      "categoryName": { "type": "keyword" },
      "brandName": { "type": "keyword" },
      "price": { "type": "long" },
      "isActive": { "type": "boolean" },
      "updatedAt": { "type": "date" },
      "sourceVersion": { "type": "long" }
    }
  }
}
~~~

In this example, prices are stored in **whole currency units** (no fractional part). For other currencies, standardize representation and rounding rules; do not pick numeric types blindly from an example.

**Vietnamese language note:** the **standard** tokenizer plus **lowercase/asciifolding** is an illustrative baseline for accentless search; it **does not guarantee strong Vietnamese word segmentation or semantic understanding**. Test with real queries, evaluate version-compatible Vietnamese tokenizers, or design custom analyzers. Changing index mappings/analyzers often requires creating a new index and reindexing.

### 3.4. Example Search Query

~~~http
GET products_search_read/_search
Content-Type: application/json

{
  "_source": ["productId", "name", "price", "categoryId"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "máy pha cà phê",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "isActive": true } },
        { "term": { "categoryId": "coffee-machine" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "productId": "asc" }
  ],
  "aggs": {
    "by_category": {
      "terms": { "field": "categoryId", "size": 10 }
    }
  }
}
~~~

In this example:

- **multi_match** searches across name and description; **name^3** boosts the name weight.
- **filter** applies exact conditions without participating in relevance scoring.
- **_score** prioritizes relevance; **productId** provides deterministic tie-breaking among equal-scoring hits.
- **aggregation** counts matching documents by category within the applied query and filters.
- **_source** limits returned payload fields, though it does not replace application-level authorization.

The name **products_search_read** here is assumed to be an alias pointing to a physical index. When changing mappings, you can create a new versioned index, backfill data, and switch the alias in a planned cutover; callers do not have to rename indexes in every integration point.

### 3.5. A Safer Write Pattern Than Direct Dual-Write

Suppose the application edits a product's name and price.

1. Inside **one PostgreSQL transaction**, update the product row and insert an **outbox** record containing ID, version, event type, and sync metadata.
2. Once the transaction commits, a worker reads the outbox via polling or a properly operated and configured CDC solution.
3. The worker builds the search document and indexes/upserts it under a **stable document ID** (such as P-123), or deletes the document when the product should no longer be searchable.
4. Mark the event processed only after Elasticsearch confirms success under the chosen retry and durability policy.
5. During network errors or Elasticsearch downtime, the worker retries. Database writes can still succeed independently of search index updates.

Minimal outbox record:

~~~json
{
  "eventId": "evt-9001",
  "aggregateType": "Product",
  "aggregateId": "P-123",
  "aggregateVersion": 42,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:00:00Z"
}
~~~

If the worker reads the latest state from the database instead of embedding a snapshot inside the event, clarify sync semantics: an older event might be processed after the entity has already changed again. The goal is usually for the index to reflect the **latest source state**, rather than replaying every intermediate state.

Do not execute "write PostgreSQL, then write Elasticsearch" sequentially inside one request and treat them as atomic. If the database commits and the Elasticsearch write fails, the two systems diverge. If you reverse the order, users might see uncommitted database state.

### 3.6. Preventing Older Events from Overwriting Newer Data

Event-driven systems generally deal with at-least-once delivery, retries, and out-of-order arrivals. Therefore, each entity should carry a monotonically increasing version or another source version identifier.

Example:

~~~text
DB Product P-123: version 42
Event A (version 41): arrives late
Event B (version 42): already indexed

Requirement: Event A must not overwrite version 42.
~~~

Version checks can be enforced in the worker or using Elasticsearch's built-in version control features where suitable. Design **DELETE** cases carefully as well, because delete-then-recreate under the same ID, delayed retries, and tombstone metadata can resurrect stale data without explicit rules.

**Idempotency** is essential: processing the same event twice must neither create duplicate documents nor corrupt state. Stable IDs and version rules are two common tools, yet they must be tested against retries, out-of-order events, and deletions.

## 4. Consistency and Handling Divergence Between Two Systems

When running a database and Elasticsearch together, divergence must be modeled as observable and recoverable behavior.

| Situation | Observable Effect | Design Handling |
|---|---|---|
| DB committed, event not yet indexed | Search results miss recent data | Define indexing lag SLA, monitor backlog |
| Elasticsearch temporarily down | Search fails or slows; DB continues working | Bounded retries, dead-letter queue, alerts, and graceful degradation |
| Same event delivered multiple times | Risk of redundant updates or unintended duplicates | Stable document IDs, idempotency |
| Older event arrives after newer event | Search document could regress to older version | Validate `sourceVersion`, ordering, or external version control |
| Record deleted in source | Search may continue returning deleted items | Emit delete events, tombstone/version rules, and reconciliation |
| Mapping/analyzer change | Old index lacks new structure | Versioned new index, backfill, alias cutover |
| Corrupted index or missing records | Incomplete search results | Reindex from authoritative source with completeness checks |
| User updates price then checks search | Displayed price may be stale | Re-read authoritative source during checkout confirmation |
| Access permission recently revoked | Index with stale ACL might surface restricted docs | Enforce mandatory permission filters; verify at trusted source before exposing sensitive content |

Two crucial metrics are **indexing lag** (delay between a source change and searchability) and **consistency drift** (actual mismatch between indexed records and source records). Monitoring only Elasticsearch request latency can hide severe operational failures: queries respond fast while returning stale or missing data.

### 4.1. Distinguishing Sync Lag from Refresh Lag

There are at least two distinct delays:

1. **Pipeline lag:** time for an event to travel from the database to the worker and be written to Elasticsearch.
2. **Search visibility lag:** time after Elasticsearch receives the write before refresh makes it visible to normal search queries.

Shrinking `refresh_interval` or forcing refreshes aggressively to "guarantee real-time" raises CPU and I/O costs and hurts throughput. Start from UX expectations and SLAs, then measure rather than blindly chasing minimal lag.

### 4.2. Reindexing Is a Mandatory Operational Capability

When mappings are wrong, a pipeline misses events, or Vietnamese text analysis needs updating, you must rebuild data from a trustworthy source of truth.

A common procedure:

1. Create a **new index** with the verified mapping, e.g., `products_search_v2`.
2. Read a consistent source snapshot and **backfill** documents into the new index in controlled batches.
3. During backfill, continue capturing live changes; handle the snapshot-to-stream boundary so updates are neither dropped nor overwritten by older versions.
4. Verify counts, ID sets, versions, sample queries, access-control correctness, and performance metrics.
5. Switch the **read alias** to the new index when ready; transition writers/consumers safely so writes do not go only to the old index.
6. Retain a rollback path and delete the old index only after operational safety checks pass.

Reindexing directly in-place on a live serving index without a clean transition plan often causes inconsistent results mid-cutover.

## 5. Using Elasticsearch Alone: When Is It Viable?

There is no absolute rule that every Elasticsearch application requires a separate database. Elasticsearch can serve as the primary store when the workload centers on storing and searching documents, does not need multi-entity transactions, and the team commits to managing durability, backups, recovery, and consistency at the system level.

Cases worth considering:

- A standalone searchable document archive that can be re-imported from source files without complex transactional business rules.
- An ingestion-only search application with explicitly defined and accepted loss or lag tolerances.
- Simple internal tools where maintaining another database costs more than its value and Elasticsearch's constraints are well verified.

Before deciding, answer concretely:

- If an index is accidentally deleted or the cluster loses data, where is it restored from and how long does it take?
- Do snapshots run regularly to independent storage, and have **restores been tested**?
- Under concurrent updates, what prevents write conflicts and handles deletions?
- Are unique constraints, relational joins, multi-document transactions, or reconciliation reports needed?
- Are near real-time search semantics and schema-change reindexing acceptable?
- Which data must be retained long-term or purged on schedule for compliance?

Even when Elasticsearch is the system of record, replicas **do not replace backups**: replication faithfully copies accidental deletes and logic bugs too. Snapshots, restore drills, and rebuildability must be part of the design.

## 6. Choosing by Business Context

### Case A: Admin Portal Searching Only by Product Code

An application has tens of thousands of products; lookups are mainly exact product codes, status filters, and pagination. The database already has proper indexes on codes and filter columns; queries meet the target p95.

**Recommendation:** keep queries in the database. Adding Elasticsearch here introduces sync pipelines, lag, and operational work without clear value.

### Case B: Natural-Language E-Commerce Product Search

Users search across names and descriptions, apply multi-faceted filters, rank relevant products, use search-as-you-type suggestions, and view facet counts. The dataset is large, and relational queries struggle with quality and latency.

**Recommendation:** use Elasticsearch as the search read model and keep the transactional database as the system of record. Define the authoritative source for pricing, promotions, stock, and visibility; treat search results as discovery inputs, confirming final transactions against the trusted source.

### Case C: Application Log Monitoring System

Millions of events arrive per day, requiring filtering by time, service, trace ID, errors, and per-minute charts. Hot logs stay searchable for a defined window; older logs move to cheaper long-term storage.

**Recommendation:** Elasticsearch can serve fast queries over indexed data. Design ingestion pipelines, lifecycle/retention, shard sizing, storage tiers, and recovery paths. Do not discard raw logs if replay or long-term compliance retention is required.

### Case D: Payment Ledger and Reconciliation Reports

Every transaction must be recorded uniquely per business rules; closing reports must verify entries and balances exactly. Users may also want fast search over transaction notes.

**Recommendation:** keep authoritative data in the transactional/ledger system and use Elasticsearch only as supplemental text search. Settlement figures and monetary balances must come from the controlled source, never from a lagging search index.

### Case E: Vector Document Search for Q&A

Hundreds of thousands of documents sit in object storage, with metadata and read permissions managed elsewhere. The system needs semantic passage retrieval.

**Recommendation:** index chunks, metadata, and vectors into Elasticsearch once benchmarks pass; keep original files in object storage and authoritative permissions/versions in the document management store. Deletions or revoked permissions must take effect on the query path, not merely wait on a batch sync schedule.

## 7. Operational Trade-offs Often Overlooked

### 7.1. Storage and Cost Are More Than Raw JSON Size

Indexed data adds storage overhead for inverted indexes, doc values, metadata, segments, replicas, and merges. Actual disk usage depends on mappings, field counts, document size, repetition, shards, replicas, and retention.

Never size a cluster by multiplying raw JSON size by a fixed factor without benchmarking. Build a representative sample index and measure disk footprint, indexing rate, query p95/p99, and recovery under node failure.

### 7.2. Shards Are the Unit of Work Distribution

Shards partition data and parallelize queries across resources, yet too many shards add heap, metadata, scheduling, and management overhead. Overly large shards make relocation and recovery slower. Replicas boost availability and can assist read throughput, while increasing disk and write replication cost.

No single shard number fits all systems. Index size, write throughput, search patterns, node specs, latency, and recovery times must be evaluated together.

### 7.3. Mappings and Analyzers Are Product Decisions

Choosing wrong field types breaks sorting, aggregations, or full-text matching. Index-time and search-time analyzers must stay compatible; Vietnamese text, diacritics, compound words, synonyms, and typos should be validated against real query suites.

Keep these distinct:

- **text:** full-text search via tokens.
- **keyword:** exact matching, filtering, sorting, and grouping.
- **numeric/date/boolean:** typed conditions and statistics.
- **dense_vector:** vector representation for similarity retrieval, subject to version-specific limits and options.

Do not leave unconstrained dynamic mapping enabled on uncontrolled inputs: field explosion strains cluster metadata and resources. Define explicit mappings for critical flows.

### 7.4. Security Must Span the Entire Pipeline

A search index is a **copy of data**. When the source holds sensitive information, duplicating it can unintentionally widen exposure.

Clarify which fields truly need indexing, who may search and view results, which tenant owns each document, whether sensitive values can enter highlights or query logs, where deletion/retention applies, and how snapshots are protected. Enforce permissions across APIs, indexes, and integration channels; never trust client-supplied filters as a security boundary.

In particular, hiding fields via **_source filtering** only shapes the response payload; it does not replace access control, data minimization, or restricting direct cluster access.

### 7.5. Aggregations and Vector Search Require Proper Evaluation Metrics

For full-text search: measure relevance via labeled query sets or real user feedback (e.g., `precision@k`, `NDCG`), alongside latency and zero-result rate. For vector search: evaluate recall, embedding quality, and cost. For aggregations: verify acceptable approximation bounds, bucket depth, and concurrent load behavior.

A query running fast on 1,000 records does not prove the cluster will hold up as data volume and concurrency grow.

## 8. Decision Process Before Adopting Elasticsearch

Use this checklist during technical design reviews:

**Step 1 — Classify operations.** List each API as transactional write, ID lookup, full-text search, filtering, aggregation, or vector retrieval. Identify read-your-writes and multi-entity transactional needs. Do not force every API onto one engine solely to unify the stack.

**Step 2 — Define the system of record.** For every entity, document where authoritative truth lives, where unique constraints/business rules are enforced, and where index rebuilds read from. If no external source exists and Elasticsearch acts as the primary store, design backups, versioning, consistency, and recovery accordingly.

**Step 3 — Set measurable targets.** For example: search p95 below an agreed threshold at expected load; product updates visible in search within an acceptable lag; acceptable drift rate relative to source; Vietnamese search meeting relevance thresholds on a test set.

**Step 4 — Compare simpler options.** Test existing database indexes and built-in full-text search first if data and business rules permit. Compare accuracy, development complexity, and operational cost—not just the speed of one sample query.

**Step 5 — Design sync and recovery.** If running two systems, pick outbox/CDC or an equally reliable mechanism; design retries, idempotency, out-of-order handling, deletions, reindexing, and fallback behavior when Elasticsearch is unavailable.

**Step 6 — Benchmark realistic workloads.** Build a dataset with realistic field distributions, languages, record counts, update rates, and access permissions. Measure read latency, write throughput, merges, shards, memory, disk, recovery, indexing lag, and drift.

**Step 7 — Prepare production operations.** Configure authentication/authorization, networking, proper TLS, snapshots with restore drills, monitoring, alerts, query limits, retention, runbooks, and cutover/rollback procedures. Account for total infrastructure and staffing costs.

### Architecture Criteria to Finalize

| Question | Points Toward Elasticsearch | Points Toward Another Source |
|---|---|---|
| Search quality | Needs scoring, analyzers, fuzzy matching, highlights, facets, vectors | Primarily ID lookups or exact filters |
| Consistency | Defined visibility lag is acceptable | Must immediately read transactionally committed values |
| Data model | Read-optimized documents, denormalizable | Many relations/constraints requiring synchronous transactions |
| Rebuildability | Authoritative source and reliable reindex pipeline exist | Data exists in only one place without rebuild capability |
| Operations | Team can manage clusters, shards, snapshots, security | Goal is minimizing the number of systems operated directly |
| Performance | Benchmarks show clear gains on target workloads | Current DB meets SLAs at lower cost |

## 9. Misconceptions to Avoid

**"Elasticsearch is faster than SQL for every query."** False. Primary-key lookups or well-indexed joins/transactions in an RDBMS are often better choices. Compare on real queries and data.

**"Once indexed successfully, every `_search` sees the document immediately."** False. Near real-time search depends on refresh as well as the upstream sync pipeline.

**"Just dual-writing from the application keeps both sides identical."** False. Network errors, timeouts, retries, and async changes cause divergence; a recovery strategy is mandatory.

**"With replicas, backups aren't needed."** False. Replicas provide availability copies and do not replace snapshot/restore or a reindex source.

**"Elasticsearch data is read-only so security controls aren't needed."** False. Search indexes can hold sensitive content, tenant info, inferable attributes, and data logged in query logs.

**"Search results are the final authority for billing."** False in architectures with a transactional system of record: re-verify the authoritative source at action execution time.

## 10. Design Conclusion

Elasticsearch creates real value when an application genuinely needs **content search and relevance ranking**, **filtering/aggregation over indexed datasets**, or **geospatial/vector search** with verified performance and quality. It is a strong choice for a read model optimized around search queries.

When business logic demands multi-entity transactions, strict invariants, financial recording, immediate correctness, or auditability, keep the source of truth in the system designed to uphold those properties. Elasticsearch then serves as a **rebuildable search read model**. Reliable synchronization, version control, lag observability, reindexing, authorization, and recovery are inseparable parts of the solution.

Technology selection criteria are **workload characteristics and consistency requirements**, followed by development cost, operational overhead, and recoverability; having a powerful search engine available is never by itself a reason to move all business data into it.
