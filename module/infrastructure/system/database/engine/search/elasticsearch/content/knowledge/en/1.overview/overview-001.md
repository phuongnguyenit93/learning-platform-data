# What Is Elasticsearch and What Search Problem Does It Solve?

## 1. Context: Why Do Applications Need a Dedicated Search Engine?

Suppose an online store stores millions of products. A user types **“tai nghe bluetooth chống ồn”** (noise-canceling Bluetooth headphones) and expects the system to return the most relevant products, even when the product name does not contain the exact phrase verbatim. They also want to filter by price range, brand, and stock availability, and see the number of products in each group. All of this must happen fast enough to support an interactive search experience.

A SQL statement such as `WHERE name LIKE '%tai nghe bluetooth chống ồn%'` only searches for substrings in a relatively rigid way. It does not automatically handle tokenization, relevance scoring, combining multiple content fields, or aggregating results by filters. Relational databases do have their own *full-text search* capabilities (for example, PostgreSQL), but when search and analytics requirements become complex, a dedicated engine is often more convenient.

**Elasticsearch** is a distributed search and analytics engine built on Apache Lucene. It stores and indexes JSON **documents**, providing APIs for full-text search, structured data filtering, result ranking, metric aggregation, and certain types of vector search. Elasticsearch is typically used as a **search-serving index system** alongside the transactional/business database, rather than replacing a transactional database by default.

Within the scope of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we will progress from the concepts of document, mapping, analyzer, Query DSL, and relevance scoring to aggregations, vector search, shard management, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. This lesson establishes the foundation for understanding **what problem Elasticsearch solves, by what mechanism, and when to choose it**.

### After This Lesson, You Will Be Able To

- Distinguish full-text search from substring matching or exact filtering.
- Explain the roles of document, index, mapping, analyzer, inverted index, Query DSL, and `_score`.
- Read a search query with basic filtering, sorting, and aggregations.
- Identify scenarios where Elasticsearch is a good fit, along with the operational costs and data constraints to account for.

## 2. Problems Elasticsearch Solves

| Problem | User Expectation | Related Capability in Elasticsearch |
| --- | --- | --- |
| Full-text search | Find “tai nghe chống ồn” in names and descriptions even without an exact match | `match`, `multi_match`, text analysis via analyzers |
| Relevance ranking | Products closely matching intent appear before results matching only a few words | Relevance scoring, BM25, field boosting, query tuning |
| Conditional search | View only in-stock products priced under 2 million | `bool.filter`, `term`, `range` |
| Multi-dimensional filters | Display counts by category, price range, or brand | Aggregations (commonly used for faceted search) |
| Log/event data | Look up events by content, time, and service, and compute statistics | Document indexing, time filtering, aggregations |
| Search by meaning | Find products with content semantically close to the query | Vector embeddings, kNN, and combining lexical search with vectors |
| Growing data and query volume | Distribute data and serve higher read loads | Shards, replicas, multi-node clusters; requires actual design and performance measurement |

Elasticsearch **does not by default** understand synonyms, Vietnamese diacritics, typos, or semantic intent. Those behaviors require appropriate analyzers, synonyms, fuzzy queries, embedding models, and ranking strategies. Simply “using Elasticsearch” does not by itself guarantee good search quality.

### Example: One Request, Multiple Processing Layers

For the query **“tai nghe chống ồn dưới 2 triệu”** (noise-canceling headphones under 2 million), an application typically needs to split the intent into:

1. **Search content:** “tai nghe chống ồn” → full-text query against `name`, `description`.
2. **Hard conditions:** `price <= 2000000`, `stock > 0` → exact filters.
3. **Result ordering:** prioritize matches in `name` over `description`, optionally incorporating appropriate business signals.
4. **Supporting information:** result counts, category groups, price distribution → aggregations.

This separation is important: **a filter condition** determines whether a document can appear; **relevance score** determines priority ordering among matching documents.

## 3. Data Model and How Search Works

### 3.1. Document, Index, and Mapping

A **document** is a JSON record that can contain text, numbers, dates, arrays, and nested objects. For example:

```json
{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây, pin 30 giờ, phù hợp đi làm",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "created_at": "2026-11-01"
}
```

An **index** is a collection of documents indexed under shared rules; you can think of it roughly as a dataset for search, though it is not identical to a “table” in SQL. A document has an `_id`, source fields are typically stored in `_source`, and the structures used for searching are built separately by Lucene.

**Mapping** describes how fields are processed:

| Field Type | Common Meaning | Example |
| --- | --- | --- |
| `text` | Analyzed into tokens for full-text search | `name`, `description` |
| `keyword` | Whole, unanalyzed value for exact filtering, grouping, and sorting | `category`, product code |
| `integer`, `long`, `float`, `scaled_float` | Numeric data and appropriate filtering/aggregation operations | `stock`, `price` |
| `date` | Range search by time, sorting, and statistics | `created_at` |
| `boolean` | True/false conditions | `active` |
| `dense_vector` | Embedding representation for similarity search | `embedding` |

The field type directly affects how it is queried. For example, with `name` of type `text`, you typically use `match` to search products by words; with `category` of type `keyword`, you use `term` to filter categories exactly. Assigning the wrong type from the start can make queries inefficient or fail to meet requirements; some mapping/analyzer changes require creating a new index and **reindexing** the data.

### 3.2. Analyzer and Inverted Index

When indexing a `text` field, Elasticsearch uses an **analyzer** to transform text into searchable tokens. The steps may include tokenization, lowercasing, normalization, and other filters depending on configuration. Simplified example:

```text
Text:   "Tai nghe Bluetooth chống ồn"
Tokens: ["tai", "nghe", "bluetooth", "chống", "ồn"]
```

This is only an illustration: actual tokens depend on the analyzer and version/configuration. Especially for Vietnamese, word segmentation quality and handling with/without diacritics must be tested on real corpora.

Lucene builds an **inverted index**, meaning that from a token it can look up which documents contain it. Illustration:

| Token | Document List |
| --- | --- |
| `tai` | 101, 103 |
| `nghe` | 101, 103 |
| `bluetooth` | 101 |
| `chống` | 101, 103 |
| `ồn` | 101, 103 |

When searching, the query is also analyzed according to the corresponding rules; the engine looks up candidate documents via the inverted index, applies filter conditions, and computes scores. This is one reason full-text search is usually much more efficient than scanning every record to check substrings.

```mermaid
flowchart LR
    A["Document JSON"] --> B["Mapping + analyzer"]
    B --> C["Inverted index"]
    Q["Search query"] --> D["Query DSL + query analysis"]
    C --> E["Find candidates, filter, score"]
    D --> E
    E --> R["Hits + aggregations"]
```

### 3.3. Relevance and BM25

Full-text search results usually include `_score`: a score computed from the query and the document content. For many full-text queries, Elasticsearch uses the **BM25** relevance model by default. Factors such as how common a term is across documents, term frequency within the document, and field length contribute to the score; applications can also boost a field or add ranking signals.

For example, if “tai nghe” appears directly in `name`, you can boost `name` higher than `description`. However, `_score` **is not a probability of correctness** and has no absolute meaning across different queries. Evaluating quality requires a query set with expected results to measure actual relevance.

### 3.4. Near Real-Time, Shards, and Replicas

Elasticsearch is a **near real-time** system for search: a document that has been written successfully is not guaranteed to appear immediately in `_search` results; it usually needs a **refresh** before becoming searchable. `refresh` is different from ensuring data durability and different from `flush`.

Each index can be divided into **primary shards** to distribute data partitions; **replica shards** hold copies and can assist with queries as well as availability when a node fails. Multiple nodes form a cluster. Increasing the number of shards/nodes can help scale out, but it also incurs memory, coordination, and data transfer overhead; shard counts must be based on actual data size and load—more is not automatically better.

## 4. API Example: Building Basic Product Search

The examples below use Elasticsearch's HTTP/JSON syntax (which can be run in Kibana Dev Tools or a properly configured HTTP client). They demonstrate a new index named `products`.

### Step 1: Create the Index and Mapping

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": { "keyword": { "type": "keyword" } }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "stock": { "type": "integer" },
      "created_at": { "type": "date" }
    }
  }
}
```

`name` supports both full-text search (`name`) and exact operations on the `name.keyword` variant. `price` uses `long` to store integer amounts in VND in this example, avoiding binary floating-point rounding errors.

### Step 2: Add Data

```http
PUT /products/_doc/101
{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây, pin 30 giờ, phù hợp đi làm",
  "category": "audio",
  "price": 1490000,
  "stock": 12,
  "created_at": "2026-11-01"
}

PUT /products/_doc/102
{
  "name": "Ốp lưng điện thoại",
  "description": "Ốp bảo vệ mỏng nhẹ cho điện thoại",
  "category": "accessories",
  "price": 180000,
  "stock": 30,
  "created_at": "2026-11-02"
}

PUT /products/_doc/103
{
  "name": "Tai nghe chụp tai cho văn phòng",
  "description": "Nghe nhạc và gọi điện với micro chống ồn",
  "category": "audio",
  "price": 990000,
  "stock": 7,
  "created_at": "2026-11-03"
}
```

To make documents immediately searchable in this exercise right after writing, you can call:

```http
POST /products/_refresh
```

**Note:** calling manual refresh continuously after every write in a real application can consume significant resources. Usually you should let the automatic refresh mechanism run or choose a refresh policy suited to business requirements.

### Step 3: Full-Text Search, Filtering, and Ranking

```http
GET /products/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ]
}
```

In this query:

- `multi_match` searches across `name` and `description`; `name^3` increases the weight of matches in `name` compared to `description`. This is a boost factor and does not mean the score will increase by exactly three times in every case.
- `bool.must` holds the full-text condition that participates in computing `_score`; `bool.filter` applies exact conditions and does not contribute to relevance score.
- `term` on the `keyword` field filters the `audio` category; `range` filters by price and remaining stock.
- Descending `_score` prioritizes relevance, while ascending `price` breaks ties when scores are equal.

The `_search` response includes `hits.total` (total match count information as reported by Elasticsearch) and `hits.hits` containing the documents, typically with `_id`, `_score`, and `_source`. Do not rely on a specific ordering between document 101 and 103 without running against actual data and analyzers.

### Step 4: Statistics with Aggregations

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "so_luong_theo_danh_muc": {
      "terms": { "field": "category", "size": 10 }
    },
    "gia_trung_binh": {
      "avg": { "field": "price" }
    }
  }
}
```

`size: 0` requests that no hits list be returned in this statistics example. `terms` creates buckets by category, and `avg` calculates the average price. Based on the sample data above, `audio` has 2 documents and `accessories` has 1 document, assuming no other documents exist in the index.

When combining aggregations with `query`, aggregations typically run over the set of documents matching the query; this must be considered when building multi-dimensional filters. Other aggregation types such as `date_histogram`, `range`, `sum`, and `cardinality` extend analytical capabilities, though they do not replace all transactional computation or complex reporting needs in other data systems.

## 5. How Does Elasticsearch Differ from SQL and Other Search Approaches?

| Aspect | Relational Database | Elasticsearch |
| --- | --- | --- |
| Primary goal | Transactional business storage with constraints, relationships, and transactions | Indexing, search querying, and document analytics |
| Data integrity | Transactions, keys, and integrity constraints enforced by the DBMS | Does not provide the same multi-record transactional and relational model as an RDBMS |
| Text search | Can use `LIKE` or the DBMS's built-in full-text search | Analyzers, inverted index, Query DSL, and relevance scoring are core capabilities |
| Combined queries | SQL, joins, B-tree/GIN/... indexes depending on the engine | Document queries, filters, aggregations; data model is usually denormalized |
| Sync and updates | Usually the business source of truth | Often a search-serving replica; requires sync mechanisms and lag/failure handling |
| Operations | Depends on the DBMS; tuning transactions and data structures | Requires attention to shards, replicas, heap, disk, refresh, merge, and snapshots |

Example e-commerce architecture:

```mermaid
flowchart LR
    U["User"] --> API["Application / Search API"]
    API --> ES["Elasticsearch index"]
    DB["Transactional DB"] --> SYNC["Sync stream / indexer"]
    SYNC --> ES
    API --> DB
```

The transactional database can serve as the source of truth for inventory and orders; Elasticsearch serves product search queries. Data synchronization can happen via events, CDC, queues, or scheduled jobs. You must define how to handle duplicate writes, out-of-order writes, failures, and lag so search results do not mislead users about transactional state. For critical workflows, price or inventory may need to be re-verified from the primary data source before placing an order.

If an application is small, data volume is moderate, and search needs are simple, built-in full-text search in PostgreSQL or the existing DBMS may work well at lower cost. Elasticsearch is a better fit when the application needs to combine multiple query types, tune relevance, provide faceted search and analytics, and handle enough traffic to justify dedicated infrastructure. The choice should be based on testing search quality and real load.

## 6. Where Does Vector Search Fit into the Big Picture?

**Lexical** full-text search excels at proper nouns, product codes, and keywords explicitly appearing in documents. However, a user might search for **“thiết bị giúp tập trung khi làm việc ở nơi ồn ào”** (device to help focus when working in a noisy place), while the product description says **“tai nghe chống ồn chủ động”** (active noise-canceling headphones). The two sentences are semantically related without necessarily sharing many tokens.

With **vector search**, product content and queries can be converted by a model into *embeddings* (numeric vectors). Elasticsearch supports storing and searching nearby vectors, typically using approximate nearest neighbor (ANN/kNN) search for efficient retrieval. Embeddings must be generated by an appropriate model or pipeline; merely declaring `dense_vector` does not make the system automatically understand Vietnamese semantics.

In real applications, **hybrid search** combining keyword signals and vector signals can be useful: keywords preserve precision for names/codes, while vectors expand retrieval by meaning. Quality still depends on embeddings, data, score combination methods, and evaluation with real queries. Vector search adds another retrieval method; it does not automatically replace analyzers or structured filters.

## 7. Limitations and Design Decisions to Know Early

**Consistency and visibility timing.** Refresh introduces a lag between writes and search visibility. If the source of truth lives in another system, there is also synchronization lag. Before using search results to make transactional decisions, determine which fields must be read back from the primary source.

**Mapping, analyzers, and content quality.** Field types, tokenization, synonyms, Vietnamese diacritics, numeric units, and date formats must be designed intentionally. Adding fields arbitrarily leads to hard-to-manage mappings and wasted resources. When changing how data is indexed, you usually need to create a new index, reindex, and switch aliases to minimize disruption.

**Resources and distributed nature.** Elasticsearch consumes CPU, RAM, disk space, and bandwidth for indexing, refreshing, merging, searching, and replication. High-cardinality aggregations, overly broad wildcard queries, deep pagination, or too many shards can all cause slowdowns. Latency, throughput, storage, and resource usage must be measured under realistic load before concluding the system meets requirements.

**Security and recovery.** Production deployments require authentication, authorization, encrypted connections, least-privilege application permissions, and secret management. Replicas improve availability but **are not backups**; you must take snapshots, store them appropriately, and periodically test restoration.

**Application connectivity.** In Java/Spring Boot, you can use the Elasticsearch Java API Client or Spring Data Elasticsearch. You need to verify client/server version compatibility, configure secure connections, and clearly define document mapping, index updates, error/timeout handling, and query testing. Details will be covered in the integration lessons of this module.

## 8. Application Scenarios and Thought Exercises

| Scenario | Should You Consider Elasticsearch? | Reason |
| --- | --- | --- |
| Large product catalog, multi-field search, faceted filtering, ranking | Yes | Combines full-text search, relevance, and aggregations |
| Searching logs/events by keyword and time at significant scale | Yes | Document indexing, filtering, and time-based analytics |
| Admin page with a few thousand records, exact code/ID lookups only | Usually not needed yet | Traditional indexes in the primary DB may be simpler and fast enough |
| Money transfers, balance checks with strong transactional guarantees | Do not use as primary transactional store | Cannot replace transactional guarantees and constraints of a suitable DBMS |
| Searching documents by combined semantics and keywords | Possibly | Combines lexical search, embeddings/vectors, and filters |

Try answering these three questions before moving on to mapping and Query DSL:

1. For the search “áo khoác đen dưới 800 nghìn” (black jacket under 800k), which part should be a full-text query and which part should be a filter? If you need to count items per brand, which mechanism do you use?
2. A product just had its price updated in the primary DB, yet search results still show the old price. What are the possible sources of delay, and where should you check first?
3. When a user searches for “máy tính xách tay” but the data only contains “laptop”, does using `match` alone guarantee returning the desired results? What approaches could you experiment with using synonyms or vector search?

**Key takeaway:** Elasticsearch creates value when an application needs to search and rank documents by content, filter structured data, and analyze result sets. Search quality depends on data design, query configuration, synchronization pipelines, and measurements on real data—not just on standing up a cluster.
