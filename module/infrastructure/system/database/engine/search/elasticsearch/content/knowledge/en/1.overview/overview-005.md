# Relationship Between Elasticsearch, Apache Lucene, and the Inverted Index

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the roles of **Elasticsearch**, **Apache Lucene**, and the **inverted index**.
- Explain why full-text search is usually faster than scanning every document.
- Describe how a document moves through an analyzer, Lucene segments, shards, and search queries.
- Understand the differences among keyword search, exact matching, sorting, aggregations, range queries, and vector search.
- Index documents, inspect analyzed tokens, and run several queries using the Elasticsearch REST API.

The scope of this lesson lies in the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module: learning document indexing and search, laying the groundwork for mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, and Java/Spring Data Elasticsearch integration in upcoming lessons.

## 1. Three Concepts at Three Different Layers

| Component | Nature | Primary Responsibility | Example |
|---|---|---|---|
| **Elasticsearch** | Distributed search and analytics system providing a REST API | Receives documents, manages mappings/indexes/shards/replicas, coordinates queries, security, and cluster operations | `PUT /books`, `GET /books/_search` |
| **Apache Lucene** | Java library for indexing and searching | Analyzes content, organizes data on disk, traverses indexes, scores, and retrieves hits within each shard | `IndexWriter`, `IndexSearcher`, segments, posting lists |
| **Inverted index** | Data structure inside a search engine | Maps from a **term** to the list of documents containing that term | `lucene → {doc 1, doc 2}` |

**Core relationship:** Elasticsearch uses Lucene as the search engine inside each shard; Lucene uses the inverted index as one of its primary structures for term-based search. Lucene also uses other structures for other data types and operations, so Lucene cannot be equated solely with an inverted index.

This can be visualized in layers:

```mermaid
flowchart TD
    App["Application / Java / Spring Data Elasticsearch"] --> ES["Elasticsearch: REST API, mapping, query coordination"]
    ES --> S1["Primary shard 0"]
    ES --> S2["Primary shard 1"]
    S1 --> L1["One Lucene index"]
    S2 --> L2["One Lucene index"]
    L1 --> SG1["Lucene segments"]
    L2 --> SG2["Lucene segments"]
    SG1 --> INV1["Term dictionary and postings"]
    SG1 --> OTH1["Doc values, points, stored fields, ..."]
    SG2 --> INV2["Term dictionary and postings"]
```

The diagram is simplified for two primary shards; when replicas are configured, Elasticsearch also maintains copies of each primary shard in separate shard copies. The number of primary shards is determined when creating an index, depending on version and configuration. Do not assume every Elasticsearch index has two shards.

### What Does Elasticsearch Add on Top of Lucene?

Lucene is a **library**: developers can embed it directly in a Java application to create, read, and search a Lucene index. On its own, the library does not provide the full Elasticsearch cluster experience—REST APIs, shard allocation, replicas, multi-node query coordination, cluster management, and security features.

Elasticsearch provides those capabilities on top of Lucene. Consequently, most business applications interact with the Elasticsearch API rather than managing `IndexWriter`, `DirectoryReader`, or `IndexSearcher` directly.

> **Terminology note:** An `index` in Elasticsearch is a logical collection of documents split into shards. A **Lucene index** is the search structure residing inside *one* shard. Both uses of the word “index” are related but operate at different levels.

## 2. Why Do We Need an Inverted Index?

Suppose a system stores the following three documents:

| Sample Document | Title |
|---|---|
| D1 | Elasticsearch dùng Lucene |
| D2 | Lucene tạo chỉ mục đảo |
| D3 | Elasticsearch hỗ trợ tìm kiếm |

The simplest way to find documents containing “Lucene” is to read every document and check the string. When data grows large, this full scan is typically expensive in time and I/O.

With an inverted index, the indexing engine analyzes content into searchable **terms**. Assuming the analyzer in this example only splits words and lowercases them, we get the conceptual table:

| Term | Documents Containing Term (Posting List) |
|---|---|
| `elasticsearch` | D1, D3 |
| `lucene` | D1, D2 |
| `dùng` | D1 |
| `tạo` | D2 |
| `tìm` | D3 |
| `kiếm` | D3 |

When searching for the term `lucene`, Lucene looks up the term dictionary and then accesses only the corresponding posting list to find candidate documents. When a query has multiple terms, Lucene can combine posting lists according to operators and query structure. This dramatically reduces work compared to scanning the contents of all documents in typical full-text search cases.

```mermaid
flowchart LR
    A["Documents D1, D2, D3"] --> B["Analyzer: normalize, tokenize"]
    B --> C["Terms per field"]
    C --> D["Term dictionary"]
    D --> P["Posting lists: term → document"]
    Q["Lucene query"] --> D
    P --> R["Candidate documents"]
    R --> S["Score / filter / return results"]
```

The table above uses human-readable IDs for explanation. **Lucene's internal document ID is not Elasticsearch's `_id` field.** The internal ID is local to a segment, can change after merges, and must not be used as a business key.

### What Does a Posting List Actually Store?

Depending on field configuration and indexing options, each posting can contain:

- The internal ID of the document containing the term.
- **Term frequency:** how many times the term appears in that document's field.
- **Positions:** token positions, useful for phrase queries and proximity queries.
- **Offsets:** original character spans, which can support certain ways of highlighting search results.

This metadata incurs storage overhead. Not every field records frequency, positions, and offsets; the `index_options` setting and field type govern what gets stored.

For example, the query “`lucene` and `elasticsearch`” can intersect two posting lists to retrieve D1. The phrase query “`dùng Lucene`” also needs position information, because knowing two terms co-occur is not enough to confirm they stand next to each other.

## 3. Analyzers Determine What Gets Indexed

The inverted index stores **analyzed terms**, not necessarily the exact sentence a user typed. In Elasticsearch, `text` fields typically pass through an analyzer; an analyzer may consist of:

1. **Character filter:** preprocesses input text before tokenization (if configured).
2. **Tokenizer:** splits text into tokens.
3. **Token filter:** normalizes or transforms tokens, such as lowercasing, stopword removal, or stemming (depending on configuration).

Example with a simple analyzer:

```text
Input:  "Searching with LUCENE"
Tokens: ["searching", "with", "lucene"]
```

If an appropriate stemming filter is enabled, `searching` may be transformed into a different root form. Exact output depends on the analyzer used, so do not assume every analyzer strips stopwords or stems words.

For Vietnamese, compound word segmentation, tone diacritics, synonyms, and typos require designing a custom analyzer tailored to requirements. Do not assume the `standard` analyzer accurately understands all Vietnamese compound words on its own.

| Field Type | Typical Use | Key Points |
|---|---|---|
| `text` | Product names, descriptions, article bodies | Usually analyzed into multiple terms; suited for `match` / `match_phrase` |
| `keyword` | Item codes, statuses, categories | Indexed as a single exact term (unless a normalizer is configured); suited for `term`, filtering, and aggregations |
| `date` / `long` / `float` | Timestamps, quantities, prices | Uses specialized indexing structures for numeric/range queries |
| `dense_vector` | Embeddings for similarity queries | Relies on vector search structures; cannot be represented solely by text posting lists |

A field can be defined as a **multi-field**: e.g., `title` as `text` for full-text search and `title.keyword` as `keyword` for whole-string matching or sorting.

### Index-Time Analysis and Search-Time Analysis

At index time, the analyzer turns field values into terms stored in search structures. When running a `match` query, Elasticsearch also analyzes the query string using the analyzer selected for search. If the two sides are incompatible (for example, one strips diacritics while the other preserves them), results may be missing or unexpected.

A `term` query **does not analyze** the query value the way `match` does. Therefore, `term` is usually better suited for `keyword` fields or an already-known exact term inside `text`; do not use `term` arbitrarily as a substitute for full-text queries.

## 4. Elasticsearch Index → Shard → Lucene Index → Segment

Elasticsearch organizes data across multiple layers:

1. **Elasticsearch index:** logical namespace for documents, mappings, and related settings.
2. **Primary shard:** data partition of the index; each primary shard has an underlying Lucene index.
3. **Replica shard:** copy of a primary shard, improving availability and capable of serving search queries.
4. **Lucene segment:** primary storage and search unit inside a Lucene index. Each segment has its own structures such as term dictionary and postings.

For example, an index with 2 primary shards and 1 replica per primary will have **4 shard copies** (2 primaries + 2 replicas) when all copies are allocated. Each copy has its own Lucene index. Replicas hold the same logical data, though internal segment/file layouts do not necessarily remain identical to the primary at every instant.

Elasticsearch typically uses a `routing` value to determine a document's primary shard. By default, routing is tied to `_id`; if the application supplies custom routing, the path depends on that value. A single document is not “spread across” all primary shards in the same index.

### Segments and Near Real-Time Behavior

Lucene organizes data into multiple segments; once written, a segment is generally **immutable** in its indexed content. New documents and updates create new data, while old versions may be marked deleted and later reclaimed during merges.

In Elasticsearch, three concepts must be kept distinct:

| Operation | Effect | Common Misconception to Avoid |
|---|---|---|
| **Index request** | Records document changes according to Elasticsearch's storage/transaction log mechanism | Success does not always mean the document is immediately searchable |
| **Refresh** | Opens search visibility for recent changes, typically by exposing new segments to search | Not equivalent to a durable Lucene commit on disk |
| **Flush** | Involves Lucene commits and managing the translog for crash recovery | Not an API you call after every document to “enable” search |
| **Merge** | Combines eligible segments, cleans up deleted data, and reduces query overhead | Does not alter the logical meaning of search results |

This is why Elasticsearch is called a **near real-time search** system: there is a delay between acknowledging an update and seeing that update in search. The default or automatic refresh cadence can depend on activity state and index settings; check `index.refresh_interval` in your actual environment rather than assuming every index refreshes continuously on a fixed beat.

When an exercise needs a document visible immediately, you can trigger a manual refresh or use an option such as `refresh=wait_for`. In write-heavy systems, forcing a refresh on every request typically increases segment creation overhead and slows indexing.

## 5. How Does a Search Query Traverse the Layers?

Suppose an application sends a `match` query searching for “Lucene index” on the `title` field.

```mermaid
sequenceDiagram
    participant A as Application
    participant E as Elasticsearch coordinating node
    participant S as Selected shard copies
    participant L as Lucene in each shard

    A->>E: GET /books/_search
    E->>S: Distribute query to relevant shards
    S->>L: Analyze query and execute search
    L-->>S: Top hits, scores, metadata
    S-->>E: Per-shard results
    E->>E: Merge and sort results
    E-->>A: Hits and requested data
```

Main sequence:

1. **Receive query:** Elasticsearch parses the Query DSL, mapping, and determines which shards must participate.
2. **Execute on shards:** Lucene analyzes the search string when required by the query type, inspects each segment's index structures to find matching documents, and applies filters and scoring.
3. **Aggregate results:** Elasticsearch merges top hits from the shards, handles sorting, and merges aggregations if requested.
4. **Return documents:** the system retrieves requested payload fields, typically from `_source` if stored/enabled and requested by the query.

A query can run on an appropriate primary or replica shard copy. It does not need to search both the primary and all replicas of the same data partition simultaneously because those copies represent the same logical document set.

### Where Does Relevance Scoring Happen?

Lucene provides scoring mechanisms, among which **BM25** is typically the default similarity algorithm for `text` fields in Elasticsearch unless configured otherwise. The intuition behind BM25 includes:

- Terms present in a document contribute to matching the query.
- Terms appearing in fewer documents carry stronger distinguishing weight.
- Term frequency within the field and field length affect the score, though not in a simple linear way.

`_score` reflects how the query and similarity function evaluate relevance, not simply “how many times the keyword appeared”. `bool.filter` narrows the document set and normally does not contribute to relevance score; `must` or `should` clauses may contribute depending on the query type.

In distributed queries, term statistics are usually computed per shard during a normal search phase; thus scores can sometimes differ from a globally unified index, especially when data distribution across shards is skewed. This is a useful detail when studying relevance deeply.

## 6. Mini Practice with the Elasticsearch REST API

Assume you have a running Elasticsearch cluster and permissions to create indexes. Use Kibana Dev Tools or an equivalent HTTP client to run each command below. On clusters with authentication enabled, configure credentials accordingly.

### Step 1 — Create a Mapping Suited to Two Search Needs

```http
PUT /books
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "integer"
      }
    }
  }
}
```

- `title` is analyzed for full-text search.
- `title.keyword` preserves the original title string for exact matching or sorting.
- `category` is an exact label; `price` is an integer for range filtering or aggregation.

If the `books` index already exists, `PUT /books` will return an error because an index with the same name cannot be recreated; use a new test name instead of deleting existing data.

### Step 2 — Write Documents

```http
PUT /books/_doc/1
{
  "title": "Học Elasticsearch cho người mới",
  "category": "search",
  "price": 199000
}

PUT /books/_doc/2
{
  "title": "Tìm kiếm dữ liệu với Lucene",
  "category": "search",
  "price": 179000
}

PUT /books/_doc/3
{
  "title": "Cơ sở dữ liệu quan hệ",
  "category": "database",
  "price": 159000
}
```

Running the command multiple times with the same `_id` writes a new version of the document via the index operation; it does not append an unlimited number of duplicate documents with the same ID.

To see the results immediately in this exercise:

```http
POST /books/_refresh
```

### Step 3 — Observe Which Tokens the Analyzer Generates

```http
GET /books/_analyze
{
  "field": "title",
  "text": "Học Elasticsearch cho người mới"
}
```

The response contains a `tokens` list with `token`, `start_offset`, `end_offset`, `position`, etc. The output depends on `title`'s actual analyzer; this is how you verify behavior rather than guessing Vietnamese tokenization.

### Step 4 — Full-Text Search Using `match`

```http
GET /books/_search
{
  "_source": ["title", "category"],
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

Document `1` is a matching candidate if the analyzer produces the corresponding term. The response includes `hits`, `_id`, `_score`, and the requested fields. Ordering depends on the query, data, and scoring; do not treat a specific `_score` value as a fixed result.

### Step 5 — Exact Filtering Using `term`

```http
GET /books/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price": { "lte": 200000 } } }
      ]
    }
  }
}
```

The `category = search` condition matches on the `keyword` field, while the price condition uses numeric query capabilities. Both documents `1` and `2` satisfy the conditions in the sample data. This query primarily filters and does not need keyword relevance scoring.

### Step 6 — Combining Full-Text Search with Filtering

```http
GET /books/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Lucene" } }
      ],
      "filter": [
        { "term": { "category": "search" } }
      ]
    }
  }
}
```

With the data above, document `2` matches because the title contains the target term after analysis and the category matches. `must` participates in matching documents and can contribute to `_score`; `filter` narrows results without term-based scoring.

### Step 7 — Inspect Shards

```http
GET /_cat/shards/books?v=true
```

The output table lists shard copies, primary/replica roles, and assigned nodes. The number of rows depends on your cluster configuration and state. This connects the logical concept of an “Elasticsearch index” to the Lucene units executing queries.

> **Practice tip:** Compare `match` on `title` with `term` on `title.keyword` and try varying uppercase/lowercase in the query. Explain the difference using analyzers/normalizers rather than treating it as a search bug.

## 7. Not Every Operation Relies on the Inverted Index

Calling Elasticsearch “a database that uses an inverted index” is only accurate as a rough summary. Different structures support different needs:

| Need | Related Structure or Mechanism | Meaning |
|---|---|---|
| Word and phrase search in `text` | Lucene term dictionary, posting lists, positions | Finds documents with matching terms and computes relevance |
| Exact filtering on `keyword` | Field term index | Searches by identifier, category, or status values |
| Range queries on numbers, dates, coordinates | Point/BKD tree structures and related mechanisms | Enables efficient range and spatial search |
| Sorting and aggregation computation | `doc_values` and aggregation engines | Reads values per document/column, suited for statistics |
| Returning document content | `_source` or stored fields and retrieval mechanisms | Supplies content for display or downstream processing |
| Approximate vector search | Vector indexes/neighborhood graphs, depending on version, config, and query type | Finds similar embeddings under a chosen distance metric |

**Doc values** are generally column-oriented structures suited for sorting and aggregations; they serve a different purpose than posting lists mapping “term → document”. A single field can use multiple structures in parallel depending on mapping and features.

Similarly, **vector search** in Elasticsearch still executes atop Lucene and related Elasticsearch components, but nearest-neighbor search in vector space differs from looking up a posting list containing a keyword.

## 8. Which Design Decisions Affect Search Effectiveness?

### Choose Mappings Before Ingesting Data

Decide which fields are for full-text search (`text`), which are for filtering/grouping (`keyword`), which are numbers/dates, and whether vectors are needed. If you change a data type or analyzer after documents already exist in an index, you may need to create a new index and **reindex** to rebuild the appropriate structures; updating a mapping does not automatically rewrite previously analyzed data.

### Choose Analyzers from Desired Search Behavior

For Vietnamese data, test real queries: with/without diacritics, proper nouns, compound words, abbreviations, and technical symbols. Use `_analyze` and evaluate search quality on a representative dataset before finalizing an analyzer. A more aggressive analyzer does not automatically yield higher quality; each rule can increase recall while lowering precision.

### Understand the Cost of Shards and Segments

- More primary shards allow distributing data and computation, but increase management and coordination overhead.
- Too many small shards or small segments can raise resource consumption and search latency.
- Replicas improve availability and can add query capacity; at the same time they consume storage and resources to maintain data.
- Refreshing too frequently can increase indexing overhead and the number of segments to search.

There is no single “standard” shard count for every index. Decisions should be based on storage size, read/write rates, node count, latency targets, and load measurements.

### Measure Rather Than Guess

When results are slow or inaccurate, start by inspecting mappings, analyzers, Query DSL, and shard counts. You can then use the `profile` API to inspect query execution cost, alongside metrics for shards, segments, heap, and I/O. The inverted index typically reduces term lookup work, yet queries can still be slow due to combining many clauses, fetching large `_source`, heavy sorting/aggregations, or fanning out across too many shards.

## 9. Common Misconceptions

| Statement | Accurate Understanding |
|---|---|
| “Elasticsearch and Lucene are two independent search products competing at the same layer.” | Elasticsearch uses Lucene internally; Elasticsearch adds APIs, distribution, and cluster operations. |
| “One Elasticsearch index equals one Lucene index.” | One **shard copy** has one Lucene index; an Elasticsearch index can consist of multiple primary and replica shard copies. |
| “The inverted index stores whole sentences for string matching.” | It organizes indexed terms and posting lists; the analyzer decides which terms are produced. |
| “`_id` is the ID stored in Lucene's posting lists.” | Lucene uses segment-local internal document IDs; `_id` is a logical identifier at the Elasticsearch layer. |
| “A successful write is always immediately searchable.” | There is refresh lag; distinguish search visibility from write acknowledgment. |
| “All search types use posting lists.” | Numeric/range queries, aggregations, and vector search use additional specialized structures. |
| “`match` and `term` are equivalent.” | `match` analyzes text according to query analysis; `term` searches for the exact term value provided. |
| “BM25 only counts how many times a word appears.” | Relevance scores also depend on term rarity, field length, and similarity settings. |

## 10. Self-Check

1. Why can we not say Lucene and the inverted index are the same concept?
2. If an index has 3 primary shards, 1 replica per primary, and enough nodes for allocation, how many shard copies will exist? How many Lucene indexes are in those shard copies?
3. When a `match` query fails to find a Vietnamese product name, at what stages should you inspect the analyzer and with what tool?
4. Why is `term` on `category: keyword` suitable for filtering, whereas `match` on `title: text` is more suitable for full-text search?
5. How does refresh differ from flush? Why is calling refresh after every write usually disadvantageous?
6. When sorting by price, is the data in `title`'s posting list sufficient? Which structure can support sorting?

**Suggested answers:** (1) Lucene is a search library, while the inverted index is just one data structure; (2) 6 shard copies, corresponding to 6 Lucene indexes if all copies are allocated; (3) inspect both index-time and search-time analyzers using `_analyze`; (4) because of term analysis and the purpose of each field type; (5) refresh makes data visible to search, while flush relates to commits/translog; (6) no, `doc_values` on the numeric `price` field may be needed.

## 11. Takeaways for Upcoming Lessons

The core pipeline of full-text search is **document → mapping/analyzer → terms → inverted index in Lucene segments → per-shard query → Elasticsearch result merge**. Grasping this pipeline lets you explain why changing an analyzer calls for reindexing, why shards and refreshes affect performance, and why relevance differs from exact filtering.

In upcoming lessons, apply this model when learning **mappings and analyzers**, **Query DSL and BM25**, **aggregations/doc values**, **vector search**, and **shard/replica management**. When integrating with Java or Spring Data Elasticsearch, your application calls APIs at the Elasticsearch layer; the underlying Lucene mechanics still govern most search capabilities and execution costs.
