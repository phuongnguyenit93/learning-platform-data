# Comparing Elasticsearch with Relational Databases and Other Search Engines

## Lesson Objectives

In the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, Elasticsearch is studied as a system for **indexing, full-text search, and document analytics**. To make sound architectural choices, you first need to distinguish Elasticsearch's role from relational databases (RDBMS) and other search engines.

After this lesson, learners will be able to:

- Explain the difference between **transactional storage** and **indexing for search**.
- Compare data structures, querying, consistency, scalability, and operations of Elasticsearch versus PostgreSQL/MySQL.
- Distinguish Elasticsearch from OpenSearch, Apache Solr, PostgreSQL Full Text Search, Meilisearch, Typesense, Algolia, and vector search systems.
- Select a solution based on practical requirements and design a data sync flow from a Java/Spring Boot application to Elasticsearch.

> **Tool selection principle:** Start from query patterns, consistency constraints, scale, operational complexity, and team capability. No system is inherently faster or better in every scenario.

## 1. Why Do Elasticsearch and an RDBMS Often Appear Together?

Consider an e-commerce application with tables for products, brands, categories, inventory, and orders. Users perform two very different kinds of operations:

1. **Transactional:** Order two products, deduct stock, record payment, and create an order. Related changes must satisfy data constraints and roll back on failure.
2. **Exploratory:** Search “tai nghe bluetooth chống ồn”, tolerate spelling variations, rank relevant matches first, filter by price range and brand, and display counts per group.

PostgreSQL or MySQL (with a transactional storage engine such as InnoDB) fits managing orders, inventory, and ACID constraints. Elasticsearch is particularly valuable when an application needs to combine **full-text search + relevance ranking + filters + aggregations** across large document sets.

This does not mean relational databases cannot search text: PostgreSQL offers `tsvector`, `tsquery`, GIN indexes, `pg_trgm`, and vector extensions. The decision to introduce Elasticsearch should be driven by measurable needs rather than merely having a search box in the UI.

### Relational Data vs. Search-Serving Documents

In an RDBMS, a product may link across `products`, `brands`, `categories`, and `inventories`. When searching, the system has to join or look up those tables.

In Elasticsearch, a single document can hold pre-assembled fields tailored to the search screen:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây phù hợp khi di chuyển",
  "brand_id": "brand-a",
  "category_id": "audio",
  "price": 1590000,
  "in_stock": true,
  "tags": ["bluetooth", "chong-on"],
  "updated_at": "2026-11-29T09:00:00Z"
}
```

This document is a **data projection (read model)** optimized for search. Source data can still live in the RDBMS. When a brand name, price, or stock changes, the system must update the corresponding document; that is the cost of denormalization.

## 2. Core Differences in Storage and Querying

### 2.1. Inverted Index and Relevance-Based Search

B-tree indexes in an RDBMS are typically well suited for exact comparisons, value ranges, and sorting by keys. Elasticsearch is built on **Apache Lucene**, where an *inverted index* maps analyzed terms to the documents containing them.

Simplified example:

| Analyzed Term | Matching Documents |
|---|---|
| `tai` | P001, P003 |
| `nghe` | P001, P003 |
| `bluetooth` | P001, P002 |
| `chong`, `on` | P001 |

When a user searches “tai nghe bluetooth”, Elasticsearch locates relevant documents and ranks them using **BM25** (the default in many text search cases), based on signals such as term frequency, field length, and term rarity across the document set. `_score` is used to **rank results for a single query**, not as a probability that a product is right or an absolute metric comparable across different queries.

An Elasticsearch query commonly has two parts:

- **Relevance queries** such as `match` or `multi_match`: analyze text and calculate fitness scores.
- **Exact filters** such as `term` and `range`: narrow the document list without normally adding to relevance scores.

### 2.2. Mapping, Analyzers, and Data Types

Elasticsearch stores documents as JSON, yet still needs a **mapping** to specify how each field is indexed:

| Field Type | Typical Use | Notes |
|---|---|---|
| `text` | Names, descriptions, article content | Tokenized by an analyzer; fits `match`, `multi_match` |
| `keyword` | Identifiers, statuses, brands | Keeps values for exact filtering, grouping, and sorting |
| `long`, `double`, `scaled_float` | Quantities, prices, measurements | Choose type for required precision; integer VND prices can use `long` |
| `date` | Update or publish timestamps | Supports time-range filtering |
| `nested` | Object arrays needing correlation preserved across fields within each element | Semantically accurate but costlier than regular object arrays |
| `dense_vector` | Embeddings for semantic search | Requires evaluating vector dimensions, embedding model, memory, and retrieval quality |

For example, `name` can be `text` for content search while `name.raw` is `keyword` for exact sorting. Text analysis at **index time** and **query time** must be compatible; changing an analyzer on already-indexed data usually requires creating a new index and reindexing.

For Vietnamese, `lowercase` and `asciifolding` normalize letter case and diacritics in simple cases, yet **do not fully solve Vietnamese word segmentation**, synonyms, typos, or semantic context. Test with a realistic Vietnamese query set and consider specialized analyzers/tokenizers when needed.

### 2.3. Consistency and Transactions

A transactional RDBMS supports requirements such as:

- Deducting inventory and creating an order in one transaction.
- Locks, foreign-key constraints, uniqueness, and rollback.
- Queries reflecting committed transactional state depending on isolation level.

Elasticsearch supports document updates, versioning, and concurrency control, but **does not provide multi-document ACID transactions and foreign keys like an RDBMS**. A single document can be replaced/updated atomically, whereas multiple related documents do not form a shared relational transaction.

Elasticsearch also has **near real-time** search semantics: a write may have succeeded, yet the new document only appears in `_search` results after a `refresh`. The `GET` by ID API and `_search` behave differently regarding visibility. Depending on needs, `refresh=wait_for` can be used, though continuous forced refreshes on every write carry performance costs.

**Practical implication:** Checking inventory at checkout or transferring funds must rely on the transactional data source with correctness guards, not solely on an Elasticsearch search result that may lag.

## 3. Comparison Table: Elasticsearch vs. RDBMS

| Criterion | PostgreSQL / MySQL | Elasticsearch |
|---|---|---|
| Typical role | Transactional storage, business data with constraints | Document indexing and retrieval, search, and analytics |
| Data model | Tables, rows, relations; normalized | JSON documents; typically denormalized for read needs |
| Primary queries | SQL: `SELECT`, `JOIN`, `GROUP BY`, transactions | Query DSL, full-text queries, filters, sorting, aggregations |
| Foreign keys and relations | Explicitly enforced in suitable DBMSs | Offers `nested` and `join`/parent-child for narrow scopes; not a general JOIN replacement |
| Multi-record transactions | Strong in transactional RDBMSs | No equivalent multi-document ACID transactions |
| Full-text and ranking | Capable with Full Text Search and suitable extensions | Core capability: analyzers, BM25, highlighting, synonyms, rescoring |
| Analytics/aggregations | Flexible SQL aggregations, especially with JOINs | Aggregations directly over search hit sets, suited for facets and query analytics |
| Search data freshness | Follows DB transaction/isolation semantics | Near real-time, dependent on refresh and sync pipeline |
| Scaling | Replication, partitioning, sharding depending on engine and architecture | Shards and replicas are foundational distributed cluster mechanics |
| Vector search | Supported via extensions/products such as `pgvector` | Supports vector indexing, kNN, and hybrid text search |
| Operational complexity | Tuning transactions, indexes, vacuum/backup, HA | Managing shards, replicas, heap, disk, mappings, reindexing, snapshots, and indexing lag |

Values in this table provide **architectural guidance**, not an absolute speed comparison. A query like `SELECT ... WHERE id = ?` is typically cleaner and much faster directly on an RDBMS. Conversely, searching millions of documents across multiple keywords, scoring relevance, and computing dynamic facets often fits Elasticsearch better. All performance decisions should be grounded in benchmarks using realistic data, hardware, and queries.

## 4. Practice: The Same Requirement in SQL and Elasticsearch

**Requirement:** Find products in the `audio` category, in stock, priced at most 2 million VND, related to “tai nghe không dây”; prioritize keyword matches and return counts by brand.

### 4.1. Initial SQL Approach

Example with PostgreSQL:

```sql
SELECT p.id, p.name, p.price, p.brand_id
FROM products AS p
WHERE p.category_id = 'audio'
  AND p.in_stock = TRUE
  AND p.price <= 2000000
  AND (
    p.name ILIKE '%tai nghe%'
    OR p.description ILIKE '%tai nghe%'
  )
ORDER BY p.price ASC
LIMIT 20;
```

This is relatively simple string filtering; `ILIKE` does not automatically provide relevance ranking, synonym awareness, or typo tolerance. PostgreSQL can be upgraded with `tsvector`/`tsquery`, `ts_rank`, GIN indexes, `pg_trgm`, and `unaccent` (when properly configured). For smaller products or simple requirements, these features can work well without operating a separate search cluster.

### 4.2. Creating an Elasticsearch Index with Explicit Mapping

The example below uses Elasticsearch's HTTP API; commands starting with `PUT` or `GET` can run in Kibana Dev Tools or a compatible HTTP client.

```http
PUT /products_search_v1
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_basic": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "vi_basic",
        "fields": { "raw": { "type": "keyword" } }
      },
      "description": { "type": "text", "analyzer": "vi_basic" },
      "brand_id": { "type": "keyword" },
      "category_id": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Because this example prices items in **VND**, it uses `long` to avoid floating-point errors in basic price operations. For currencies with smaller fractional units, design an appropriate currency representation.

Add a sample document:

```http
PUT /products_search_v1/_doc/P001
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây phù hợp khi di chuyển",
  "brand_id": "brand-a",
  "category_id": "audio",
  "price": 1590000,
  "in_stock": true,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Execute a search combining full-text, filters, and aggregations:

```http
GET /products_search_v1/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe khong day",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category_id": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": { "field": "brand_id", "size": 10 }
    }
  }
}
```

Explanation of components:

- `multi_match` uses the analyzers on `name` and `description` to search text. `name^3` boosts matches in the product name compared to the description.
- `term`/`range` conditions inside `filter` only narrow the result set. `term` fits `keyword` and should not be used as natural keyword search on `text`.
- `_score` ranks relevance; `price` provides secondary tie-break sorting when needed.
- `aggs.brands` counts documents matching the query by `brand_id`; it does not compute solely over the 20 returned hits. Returned buckets are capped by `size: 10`.
- Having only one sample document means results are purely illustrative. Evaluating search quality requires ingesting a diverse dataset and testing many queries.

**Caution:** In this example, `vi_basic` lets accentless queries match accented text via `asciifolding`, yet this is not a full Vietnamese analyzer. If the problem requires word segmentation, typo detection, synonyms, and autocomplete, you must add dedicated analyzer design, field structures, and specialized testing.

## 5. Elasticsearch vs. Other Search Engines

Elasticsearch is one of several options. Key differences usually lie in product focus, deployment complexity, feature set, and operational demands.

| Engine | Strengths / Typical Use Cases | Considerations |
|---|---|---|
| **Elasticsearch** | Advanced full-text, Query DSL, relevance, aggregations, vector/hybrid search, distributed cluster management | Requires understanding shards, mappings, refresh, resources, security, and ops; licensing/product terms depend on version and deployment mode |
| **OpenSearch** | Distributed search and analytics engine on Lucene, forked from Elasticsearch | Developed independently; APIs, plugins, and features are not always compatible across every version |
| **Apache Solr / SolrCloud** | Mature search platform on Lucene with rich faceting, analysis, and query tuning mechanisms | Requires learning SolrCloud configuration, deployment, and administration; compare on concrete workloads |
| **PostgreSQL Full Text Search + `pg_trgm`** | Reuses existing data and transactions; search indexing within a single DB | Query flexibility, relevance, and scaling may require extra design/tuning for complex search tasks |
| **Meilisearch** | Focused on app search experience, simple setup, typo tolerance, and instant search | Compare query/aggregation features, scaling, backup, features, and versions against real requirements |
| **Typesense** | Low-latency product/app search with typo tolerance, facets, and autocomplete | Evaluate query flexibility, ranking, and operations under complex workloads |
| **Algolia** | Managed search service for fast integration and search UX tuning | Usage-based pricing, system control, vendor migration, and data requirements |
| **Vespa** | Serves complex queries and ranking, combining lexical, vector, and ML models | Learning curve and design/ops overhead may be higher for small problems |
| **Vector databases** (e.g., Qdrant, Milvus, Weaviate) | Focused on embedding/k-nearest neighbor retrieval, filtering, and product-specific vector features | Do not assume every product offers Elasticsearch-equivalent full-text, transactions, or aggregations; benchmark functionality and quality |

**Lucene differs from Elasticsearch:** Apache Lucene is an **indexing and search library**, whereas Elasticsearch, Solr, and OpenSearch provide the server layer, APIs, data distribution, and operations. Embedding Lucene directly forces developers to build many features already packaged by a search server.

### 5.1. Elasticsearch and OpenSearch

Both belong to distributed Lucene-based search/analytics engines and share many similar concepts: index, mapping, shard, replica, Query DSL, and aggregations. However, the two projects have evolved separately; syntax, features, clients, and cluster management can differ.

When comparing or migrating, **pin specific versions** and verify compatibility for APIs, mappings, vectors, security, snapshots, Java clients, plugins, and licensing terms. Never assume swapping an endpoint will keep all code working identically.

### 5.2. Elasticsearch and PostgreSQL Full Text Search

PostgreSQL is a strong starting option when data already resides in PostgreSQL, the team knows SQL, and search needs stay manageable with indexes. A small site searching articles by title, tags, and creation date may not need Elasticsearch.

Elasticsearch becomes more compelling when you need custom analyzer pipelines, complex ranking, cross-type document search, dynamic facets/aggregations, or independent scaling for search traffic. The trade-off is sync lag and operating a separate system.

### 5.3. Elasticsearch and Instant Search Engines

Meilisearch, Typesense, and hosted services like Algolia are often attractive when the goal is fast “search-as-you-type” experiences for an application. If a product needs complex Query DSL, flexible ingestion pipelines, custom scoring, or combined analytics, compare directly against Elasticsearch.

Do not pick based on marketing labels like “fast” or “lightweight”: benchmark P95/P99 latency, recall/precision, write throughput, index updates, Vietnamese text handling, and recovery.

### 5.4. Elasticsearch and Vector Databases

Vector search answers “which documents are semantically close to the question?” using embeddings; traditional full-text answers by words/phrases and term statistics. In document search and RAG, the two are often **combined**: lexical retrieval, kNN retrieval, followed by fusion or reranking.

Elasticsearch supports vector search and hybrid retrieval. Dedicated vector databases may fit better when vector retrieval is the primary workload or has specialized requirements for embeddings, ANN indexes, or operations. Conversely, if an application needs attribute filtering, full-text, and aggregations together, Elasticsearch or PostgreSQL + `pgvector` are also strong candidates to test.

## 6. Combining RDBMS and Elasticsearch in Spring Boot Architecture

A common design uses an RDBMS as the **authoritative data source** and Elasticsearch as a **read index for search**:

```mermaid
flowchart LR
    UI[Web / Mobile App] --> API[Spring Boot API]
    API -->|Business writes & transactions| DB[(PostgreSQL)]
    DB -->|Outbox / CDC| EVT[Event stream]
    EVT --> IDX[Indexer worker]
    IDX -->|Upsert / Delete document| ES[(Elasticsearch)]
    API -->|Query DSL search| ES
    ES -->|Document IDs, scores, facets| API
```

Key sequence:

1. The API validates and writes business data inside a PostgreSQL transaction.
2. A change event is persisted via a **transactional outbox** or emitted via a suitable CDC mechanism.
3. A worker consumes events, transforms relational records into search documents, and sends indexing operations to Elasticsearch.
4. The API queries Elasticsearch for search screens; when time-sensitive data must be confirmed (final price, inventory, authorization), the API checks the authoritative source.

**Why use outbox/CDC?** If the application writes to PostgreSQL successfully but the Elasticsearch write fails, the two systems temporarily drift out of sync. Outbox ensures the event is stored in the same business transaction; the worker can retry to converge the search index to the right state.

Requirements to handle explicitly:

- **Identity and idempotency:** Use a stable business key as `_id`. Design upsert/delete operations to be safe under redelivery; handle out-of-order events using versions or ordered update rules.
- **Sync lag:** Measure from DB commit until the document becomes searchable. Communicate clearly in the UI if search data may lag by a few seconds.
- **Deletions:** Delete events must also remove search documents; do not only handle creates/updates.
- **Failures:** Implement bounded retries, dead-letter queues or failed-event persistence, and replay tooling.
- **Mapping changes:** Create a versioned index (`products_search_v2`), reindex, and switch aliases after verification, rather than applying incompatible mapping changes directly to a live index.
- **Java/Spring Data Elasticsearch:** Separate the RDBMS persistence layer from the search model; use Elasticsearch Java API Client or Spring Data Elasticsearch as needed. Distinct models prevent coupling table schemas directly into search indexes.

If the system requires “searchable immediately after write”, design an explicit read-after-write policy; the refresh parameter or falling back to DB reads addresses only parts of that requirement and carries its own cost. Never promise system-wide strong consistency solely on the basis of `refresh=wait_for`.

## 7. Scenario-Based Decision Guide

| Scenario | Reasonable Starting Point | Why |
|---|---|---|
| Money transfers, ledgers, inventory requiring strict invariants | Transactional RDBMS | Transactions, constraints, and write safety matter most |
| Small website searching articles by title/body | PostgreSQL Full Text Search or lightweight app search | Avoids adding a search cluster when existing infra suffices |
| E-commerce marketplace with multi-filters, ranking, facets | RDBMS for transactions + Elasticsearch/OpenSearch/Solr for search | Separates write correctness from search/discovery needs |
| App needing autocomplete, typo tolerance, rapid setup | Evaluate Typesense, Meilisearch, Algolia alongside Elasticsearch | Focuses on search-as-you-type UX, integration cost, and ops |
| Document repository needing keyword + semantic search + metadata filters | Test Elasticsearch hybrid, PostgreSQL + `pgvector`, or vector DB | Retrieval quality and cost must be measured on real queries |
| Logs or event streams needing flexible search and aggregation | Elasticsearch/OpenSearch and dedicated analytics platforms | Full-text, time filters, aggregations, lifecycle, operational analytics |

Before choosing, answer five questions: **(1)** Which system holds the source of truth? **(2)** What are the most important queries? **(3)** How much data lag is acceptable? **(4)** What are the search quality and P95/P99 targets? **(5)** How well can the team operate, back up, secure, and upgrade the system?

## 8. Common Mistakes and Verification Practices

| Mistake | Consequence | Fix |
|---|---|---|
| Using Elasticsearch as a transactional database for everything | Hard to maintain cross-document consistency and relational constraints | Keep transactional logic in RDBMS; define search index clearly as a read model |
| Applying `term` on a `text` field to match a whole sentence | Missing or surprising results because text was tokenized | Use `match`/`multi_match` for full-text, `keyword` + `term` for exact filters |
| Using the default English analyzer for all Vietnamese text | Poor matching for diacritics, compounds, synonyms, and typos | Test analyzers with `_analyze` and real Vietnamese queries |
| Creating too many tiny shards | Wastes memory, metadata, and coordination overhead | Size shards by data volume, write rate, recovery needs, and benchmarks |
| Ignoring updates/deletes from the source system | Search returns stale or already-deleted documents | Implement CDC/outbox, retries, delete handling, and monitor replication lag |
| Evaluating only average query speed | Misses tail latency spikes and poor search quality | Measure P50/P95/P99, throughput, indexing lag, precision/recall, and stability |
| Exposing the search cluster directly to the public Internet | Data leaks, expensive query abuse, security risks | Use TLS, authentication, least-privilege roles, private networks, and API limits |
| Lacking a backup and recovery strategy | May force a full reindex from scratch after an incident | Use snapshot/restore and periodically drill restores; replicas do not replace backups |

### Minimum Benchmark Criteria

To fairly compare PostgreSQL Full Text Search, Elasticsearch, and another engine:

1. Use the **same dataset**, same fields, and realistic queries (with/without diacritics, typos, multi-filters).
2. Measure **quality**: do top-k results match user intent? Use `Precision@k`, `Recall@k`, `nDCG@k` if labeled evaluation sets exist.
3. Measure **performance**: P50/P95/P99 latency, throughput, CPU/RAM/disk usage, index size, and ingestion/update time.
4. Check **freshness and failures**: after updating a price or deleting a document, how quickly does search reflect it? What happens when a node or worker fails?
5. Estimate **lifecycle cost**: service/infra costs, operational expertise, version upgrades, monitoring, security, and recovery.

## 9. Practice Exercises

**Exercise 1 — Data design.** For a course management system, sketch three tables `courses`, `instructors`, `categories` and one `course_search` document. Specify which fields are duplicated for fast search and which events must trigger index updates.

**Exercise 2 — Query comparison.** Write a PostgreSQL query filtering courses by fee and category, then write Query DSL adding a search for “Java Spring Boot”, title boosting, and an aggregation by level. Explain why `match` and `term` serve different roles.

**Exercise 3 — Analyzer inspection.** Use `_analyze` on “tai nghe chống ồn” and “tai nghe chong on” with the default analyzer and then with `vi_basic`. Record the generated tokens and note the limitations of this diacritic handling.

**Exercise 4 — Sync testing.** Simulate updating a price in PostgreSQL and delaying the Elasticsearch consumer. Design how search results are displayed and how price is verified at checkout, while describing retries and out-of-order event handling.

**Exercise 5 — Technology selection.** Among `PostgreSQL FTS`, `Elasticsearch`, and `Typesense`, choose tools for a 20,000-article website and a multi-million-product marketplace. State assumptions about traffic, search quality, operational staffing, and benchmarking—do not decide based solely on record counts.

### Self-Check

- Do I clearly distinguish **transactional source data** from a **rebuildable search index**?
- Can I explain why `text`, `keyword`, analyzers, and BM25 directly impact search outcomes?
- Do I understand the risks when a change in the RDBMS has not yet propagated to Elasticsearch?
- Can I articulate selection criteria across Elasticsearch, other search servers, RDBMS Full Text Search, and vector databases?

**Conclusion:** Elasticsearch shines when applications need document retrieval by relevance, multi-dimensional filtering, and analytics over search results. RDBMSs remain core for transactions and relational integrity; other search tools may fit better depending on scope and cost. Sound architecture starts with workload and data correctness requirements before picking indexing models and technologies.
