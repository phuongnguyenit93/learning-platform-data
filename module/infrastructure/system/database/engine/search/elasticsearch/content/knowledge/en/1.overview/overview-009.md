# Roadmap from Document Indexing to Operating a Search System

**Chapter:** Overview  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Elasticsearch in application systems: document indexing, full-text search, data analytics, relevance evaluation, vector search, distributed resource management, security, backup, and Java/Spring Data Elasticsearch integration.

## 1. Destination of the Roadmap

Imagine a learning platform with hundreds of thousands of technical articles and documents. Users want to search for “cấu hình kết nối cơ sở dữ liệu trong Spring Boot”, filter by topic, sort relevant matches, and see highlighted keywords. Administrators want to know which topics are searched most, while operations teams must ensure fast queries, fresh data, and recovery when a node fails.

Elasticsearch addresses the **document search and analytics** part of this problem. Data is written into **indexes**; a document consists of fields whose types and analysis behavior are defined via **mappings**. Elasticsearch uses Lucene to build structures supporting fast search, among which the **inverted index** is especially central for text data. Queries are expressed in **Query DSL**; results can be scored for relevance, filtered, paginated, highlighted, and summarized with **aggregations**.

By the end of the roadmap, learners should be able to:

1. Distinguish search requirements from transactional storage requirements, identifying source data and expected result quality.
2. Design indexes, documents, mappings, and analyzers based on real query requirements.
3. Build reliable indexing pipelines, including creates, updates, deletes, bulk ingestion, and synchronization with source databases.
4. Write search queries from basic to advanced; understand the effects of analyzers, filters, and relevance scoring.
5. Perform data analytics with aggregations and semantic search with vectors where appropriate.
6. Integrate Elasticsearch with Java or Spring Data Elasticsearch, while handling timeouts, retries, and the gap between search and transactions.
7. Operate clusters: shards, replicas, index lifecycle, performance, security, monitoring, snapshots, restores, and controlled upgrades.

**Guiding principle:** A good search system must simultaneously be data-accurate, useful to users, and operable. A query succeeding in a dev sandbox is only the starting line.

## 2. Mind Map: Where Do Documents Go and How Do Results Come Back?

~~~mermaid
flowchart LR
    A["Source database / CMS"] --> B["Sync or ingest"]
    B --> C["Mapping + analyzer"]
    C --> D["Elasticsearch index"]
    U["User"] --> API["Search API"]
    API --> Q["Query DSL"]
    Q --> D
    D --> R["Results + _score + aggregation"]
    R --> API
    API --> U
    D --> OPS["Monitoring + snapshot + security"]
~~~

Reading the diagram from left to right:

- **Data source:** Business systems usually keep authoritative records in PostgreSQL, MySQL, a CMS, or another service. Elasticsearch receives a search-serving copy when the architecture calls for it.
- **Ingest/indexing:** Applications push documents via the Index API or Bulk API, or sync changes through queues and suitable pipelines. Every write path must define rules for creates, updates, and deletes.
- **Mapping/analyzer:** Mapping defines field types; analyzers turn text into tokens at index time and search time. These two decisions directly determine whether documents can be found.
- **Search API:** The application captures user intent, enforces access controls, translates to Query DSL, and presents results.
- **Operations:** Latency, sync errors, disk capacity, heap, shard status, access permissions, and recoverability must be continuously observed.

### Concepts to Distinguish Right from the Start

| Concept | Practical Understanding | Often Confused With |
|---|---|---|
| Document | An indexed JSON record; may contain nested fields | A relational row that can be freely joined |
| Index | Collection of documents with settings and mapping; split into shards | A B-tree index inside an RDBMS |
| `text` field | Used for full-text search; typically tokenized by an analyzer | Fields for exact filtering/sorting |
| `keyword` field | Used for exact matching, filtering, sorting, and aggregations | Approximate word search inside paragraphs |
| Analyzer | Pipeline of character filters, tokenizer, and token filters | Query DSL result filters |
| Query context | Evaluates relevance and can compute scores | Filter context, which normally only checks match conditions |
| Shard/replica | How data is partitioned and copied to distribute load and improve availability | A historical backup capable of point-in-time recovery |
| Refresh | Makes recent changes visible to search | Flush, transactional commit, or snapshot |

Elasticsearch has **near real-time** search behavior: a newly written document may not appear immediately in search queries until a refresh happens. Design data consistency expectations up front; never assume every operation behaves like a transactional database supporting immediate read-after-write in all situations.

## 3. Running Sample Project: Article Library Search

To avoid learning APIs in isolation, the stages below share one consistent problem:

**Context:** A platform holds articles with a source ID, title, body, category, tags, author, publish timestamp, and publication status. Users search by keywords, filter by category or tag, receive suggestions, and paginate; administrators view article distributions by category and indexing activity.

**Minimum requirements for the first version:**

| Requirement Group | Observable Behavior |
|---|---|
| Indexing | Create/update/delete articles by stable ID; ingest batches via bulk |
| Search | Search in title and body; unpublished articles are hidden from readers |
| Quality | Title matches are prioritized sensibly; supports Vietnamese queries on tested datasets |
| Navigation | Category filters, sorting, pagination, and highlighting matched snippets |
| Analytics | Article counts by category/tag and over time intervals |
| Integration | Search API for Java/Spring apps; check permissions before returning data |
| Operations | Metrics for latency, write errors, disk usage, shard health, and a restore plan |

**Suggested data contract:**

~~~json
{
  "source_id": "article-1024",
  "title": "Tối ưu truy vấn Elasticsearch",
  "body": "Giới thiệu filter context, mapping và công cụ profiling.",
  "category": "search",
  "tags": ["elasticsearch", "performance"],
  "status": "published",
  "author_id": "author-17",
  "published_at": "2026-10-15T09:30:00Z"
}
~~~

Fields such as title and body serve full-text search; category, tags, status, source ID, and author ID serve exact matching. Publish date serves time-range filtering and sorting. If an article has multi-attribute sub-items where relationships among attributes inside the same array element must be preserved, consider `nested` rather than relying on default object arrays.

This is a learning map, not a one-size-fits-all production blueprint. Real systems must also decide authorization rules, update rates, data scale, and cost limits.

## 4. Stage-by-Stage Learning Roadmap with Deliverables

Do not learn API names sequentially in a vacuum. Each stage should produce a verifiable output feeding into the next stage.

| Stage | Learning Focus | Practice / Deliverable | Completion Criteria |
|---|---|---|---|
| **0. Requirements design** | Use cases, data sources, SLOs, search quality | Sample queries, filter fields, result evaluation set | Clear definition of what is searched, who sees what, and max data freshness lag |
| **1. Environment & REST API** | Nodes/cluster, auth, indexes, documents, health | Dev environment; cluster check and CRUD commands | Can diagnose errors, cluster status, and document lifecycle |
| **2. Modeling and indexing** | Mapping, field types, multi-fields, analyzers, bulk | Initial index, sample docs, create/update/delete scripts | Accurate queries without relying on guessed dynamic mappings |
| **3. Query DSL** | `term`, `match`, `multi_match`, `bool`, `range`, `sort`, `highlight`, pagination | Search API returning properly filtered results | Query returns the exact permitted document set with bounded fields |
| **4. Relevance & UX** | BM25, boosts, score explanation, suggestions, test queries | Benchmark query set and ranking comparison | Quality evaluated with concrete relevance examples/labels |
| **5. Aggregations & advanced search** | Buckets, metrics, date histogram, geo, vector | Category facets; reports; semantic search prototype | Aggregations explained accurately with scope and limits |
| **6. App integration** | Java client, Spring Data, timeouts, retries, data sync | App endpoint returning consistent errors | Search, update, and delete run through business flows |
| **7. Operations and tuning** | Shards, replicas, ILM, profiling, observability, security, snapshots | Metrics dashboard, capacity plan, backup/restore policy | Can diagnose slowdowns and execute restore drills |
| **8. Testing & rollout** | Data correctness, performance, rolling changes, reindex, upgrades | Test suite and release runbook | Mapping changes/deployments have verified rollback paths |

### Stage 0 — Define the Problem Before Picking Tools

**Design questions:** Are users searching articles, logs, products, or profiles? Do they need word, phrase, exact filter, coordinate, or vector search? What does a “correct” result mean?

Document a concise yet complete specification:

- Real queries users frequently type; e.g., “spring data elasticsearch”, “lỗi indexing”, “hướng dẫn backup”.
- Fields used for filtering, sorting, aggregating, highlighting; sensitive fields prohibited from indexing or returning.
- Latency and freshness expectations. For example, an illustrative target: p95 search under 300 ms at defined load and data changes visible within a few seconds; such numbers only carry meaning when tied to concrete test environments and volumes.
- Availability targets, recoverability, storage costs, and how to re-fetch source data.
- An **evaluation set**: queries, relevant documents, irrelevant cases, and authorization test cases.

**Milestone:** A baseline query set and test criteria exist before writing Elasticsearch commands.

### Stage 1 — Understand Cluster, APIs, and Experiment Rules

Start with a test environment running a known Elasticsearch version, HTTPS connectivity, and valid authentication. Use Kibana Dev Tools or an equivalent HTTP client to send requests.

Foundational inspection commands:

~~~http
GET /
GET /_cluster/health
GET /_cat/indices?v
GET /_cat/shards?v
~~~

Learn cluster health meanings: **green** means all primary and replica shards are allocated; **yellow** means primaries are allocated while at least one replica remains unassigned; **red** means at least one primary is unassigned. On a single-node cluster with an index requesting replicas, `yellow` can appear because a replica cannot be placed on the same node as its primary; understand and handle this per environment goals.

Practice distinguishing cluster management, index management, and document operations. Inspect responses, HTTP status codes, and write-result fields rather than relying solely on a tool displaying “success”.

**Milestone:** Reproducible environment ready; able to write a document, read by ID, check cluster health, and interpret key statuses.

### Stage 2 — Design Mappings and Data Pipelines

Mappings should derive from query patterns, not merely sample JSON. For the article project:

- Use **text** for title/body; consider a **keyword** multi-field when full-string matching or sorting is needed.
- Use **keyword** for category, tags, status, author_id, and source_id.
- Use **date** for published_at; counts use suitable numeric types.
- For Vietnamese, verify tokenization and diacritics with the Analyze API. Standard analyzers do not automatically guarantee quality stemming, diacritic folding, compound segmentation, or Vietnamese synonyms required by business rules.
- Choose stable IDs so repeated writes do not spawn duplicate documents. Bulk flows must inspect **per-item** outcomes and implement retries for recoverable failures.

Document explicit choices: number of primary shards; replica counts in dev vs. prod; which fields allow dynamic mapping; mapping change policy; reindex approach; and which read alias the application queries.

**Milestone:** Intentional mapping defined, sample dataset indexed, and basic filter/sort/aggregate queries return accurate data.

### Stage 3 — Translate Requirements into Query DSL

Progress from exact matching (**term**) and full-text (**match/multi_match**) to **bool**. Use **filter context** for conditions like status, category, and view permissions; use query context for conditions scored for relevance. Learn `range`, `sort`, `highlight`, `search_after`, and point in time (PIT) for deep pagination and consistent views across a search session.

Parse responses including **hits**, **_source**, **_score**, total hits, and aggregation buckets. Keep in mind:

- Queries on `text` fields usually require **match** so text analysis runs; **term** fits `keyword` values or already-normalized exact terms.
- Simple pagination using **from/size** hits limits and grows expensive at depth; for large result sets, learn **search_after** with a deterministic sort order, commonly paired with PIT.
- **_score** is meaningful within a specific query context, not an absolute quality scale across different queries.
- Security filters must run in a trusted execution layer. Never rely on client-submitted filters to enforce authorization.

**Milestone:** Composite queries return the exact authorized document set, sensible ordering, accurate counts, and matching facets.

### Stage 4 — Understand Why One Result Ranks Ahead of Another

Learn BM25 well enough for practical work: term frequency, rarity across the dataset, field length, and related parameters shape the score. Inspect via **explain** and **profile** when diagnosing issues, remembering that profiling adds measurement overhead and does not replace load tests.

Recommended order for improving relevance:

1. Verify the **right documents** are indexed with suitable analyzers.
2. Separate **filtering** needs from **ranking** needs.
3. Apply justified boosts, such as prioritizing title over body.
4. Consider phrase queries, synonyms, search-as-you-type, completion suggesters, or fuzzy handling per real needs.
5. Evaluate on a fixed query set; compare before/after using metrics such as Precision@k, Recall@k, or NDCG@k when relevance labels exist.

Never tune scores purely by cranking up boosts blindly. Without clear inputs, analyzers, and evaluation, boosting can fix one example while degrading many other queries.

**Milestone:** Can explain several ranking anomalies and show measured improvement after fixes.

### Stage 5 — Analyze Data and Expand Search Modes

**Aggregations** answer questions like “how many articles per category?”, “articles per month?”, or “what is the average of a metric?”. Learn to distinguish **bucket aggregations**, **metric aggregations**, and nested aggregations. Check the input document scope: buckets reflect documents matching the query and applied filter contexts.

Extensions after mastering text queries:

- **Geospatial:** store `geo_point`/`geo_shape` for location data; build distance or bounding-area queries.
- **Scripting/runtime fields:** use when query-time calculation is needed, while assessing CPU cost and cacheability.
- **Vector/semantic search:** generate versioned embeddings with stable dimensionality, store vector fields per Elasticsearch version settings, run k-nearest neighbors (kNN) queries or combine with lexical search. Plan embedding regeneration when models change.
- **Hybrid search:** combine keyword and semantic signals and re-evaluate on the same query set; quality depends on data, embeddings, score normalization, and fusion strategy.

Vector search cannot replace filters, access permissions, or data quality. A system may need both exact technical-code matching and semantic search for natural-language questions.

**Milestone:** Semantically accurate facets, basic analytical reports, and an experiment comparing keyword vs. semantic search where genuinely warranted.

### Stage 6 — Connect Java/Spring Applications

Design integration flows around business requirements:

~~~mermaid
sequenceDiagram
    participant W as Write Service
    participant DB as Source Database
    participant O as Outbox/Queue
    participant I as Indexer
    participant ES as Elasticsearch
    participant S as Search API
    participant U as User
    W->>DB: Save article
    DB-->>O: Change event durably recorded
    I->>O: Consume event
    I->>ES: Index/Update/Delete by source_id
    U->>S: Search
    S->>ES: Query DSL + access permission filter
    ES-->>S: Hits + aggregations
    S-->>U: Authorized results
~~~

This is a typical asynchronous sync model, not a mandate that every system must use an outbox. If writing to the source database and indexing in one application step, account for partial failure where one succeeds and the other fails. Outbox, CDC, or checkpointed sync improves replayability and reconciliation.

With **Elasticsearch Java API Client**, learn compatible client initialization, connection config, auth, create/search/bulk document calls, and response handling. With **Spring Data Elasticsearch**, learn entity mapping, repositories, templates/operations, and query translation; verify feature support across your Spring Data and Elasticsearch versions before picking APIs. Do not assume every latest Query DSL feature shares identical high-level APIs across all library versions.

Minimum failure scenarios to handle: timeouts, network drops, mapping errors, partial bulk failures, cluster overload, missing permissions, out-of-order events, and users searching immediately after writes. Retries must be bounded, use backoff, and be idempotent; avoid blindly retrying 4xx data or authorization errors.

**Milestone:** Application cleanly separates search API and indexer responsibilities, with logging sufficient to trace a document from source to index.

### Stage 7 — Turn Practice Labs into an Operable System

Elasticsearch is a distributed system. Each index has **primary shards**; **replica shards** improve fault tolerance and can serve queries, yet do not replace snapshots. Shards carry management overhead, so excessive shards at small scale waste resources.

Operational domains to study concurrently:

| Domain | Questions to Answer | Representative Tools/Concepts |
|---|---|---|
| Capacity | How fast does data grow; are shards too large/small? | shard sizing, disk watermarks, capacity planning |
| Performance | Is search slow due to queries, mappings, GC, or I/O? | slow logs, Search Profile API, thread pools, heap, caches |
| Lifecycle | How is aging data tiered or deleted? | ILM, rollover, data streams where suitable |
| Availability | If a node drops, where do primaries/replicas live? | health, allocation, recovery, cluster roles |
| Security | Who can access indexes, fields, documents? | TLS, authentication, authorization, roles, API keys |
| Backup | What if an index is accidentally deleted or corrupted? | snapshot repository, snapshot policy, restore drill |
| Observability | During incidents, what are the first warning signals? | latency, error rate, indexing lag, heap, disk, rejected tasks |

**Optimize in order:** measure the system first, isolate slow queries and traffic patterns, inspect mappings/analyzers, shard sizes, bulk settings, and returned fields; only then tune hardware or JVM settings. Tuning thresholds depend on version, workload, and resources; never apply “one magic number” to every cluster.

**Security and recovery:** Enforce TLS and least privilege, protecting sensitive data from ingest through response; restrict indexer credentials separately from read credentials. Protect snapshot repositories with independent permissions; regularly test restoration and RPO/RTO targets. Replication guards against certain hardware failures, whereas snapshots enable recovery from accidental deletion, logic corruption, or point-in-time rollbacks.

**Milestone:** Load test executed, core metrics dashboard active, yellow/red cluster runbooks ready, and a documented restore drill completed.

### Stage 8 — Testing, Deployment, and Zero-Downtime Changes

Cap the journey with a repeatable deployment workflow:

1. Validate mappings and analyzers on a representative sample dataset, including Vietnamese with and without diacritics if required.
2. Run integration tests covering indexing, updates, deletes, permission filters, sorting, pagination, and aggregations.
3. Reconcile documents between source and Elasticsearch: total counts, ID sampling, missing/duplicate records, delayed or failed sync events.
4. Measure p50/p95/p99 latency, throughput, error rates, and resource consumption under realistic load, including concurrent bulk indexing.
5. When a mapping change does not support in-place updates, create a new index, reindex/sync data, verify quality, and switch the **alias** so applications read the new index with a rollback plan ready.
6. Verify version compatibility across Elasticsearch, Java client, and Spring Data before upgrading; practice backups and restoration per your running version's documentation.

**Milestone:** Operational runbook, automated tests, relevance evaluation suite, alerts, snapshots, and a reversible index cutover procedure in place.

## 5. First Lab: From JSON Documents to Search Results

This lab illustrates Stages 1–3 in a **development environment** with Elasticsearch and write permissions ready. Requests use Kibana Dev Tools syntax; when using curl or a Java client, supply the host URL, HTTPS, credentials, and content type headers.

### Step 1 — Create an Index with Explicit Mapping

~~~http
PUT /knowledge_articles_v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "source_id":    { "type": "keyword" },
      "title":        { "type": "text" },
      "body":         { "type": "text" },
      "category":     { "type": "keyword" },
      "tags":         { "type": "keyword" },
      "status":       { "type": "keyword" },
      "author_id":    { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

Here, one primary shard and zero replicas are strictly for a single-node lab; this is **not a recommended production configuration**. In production, size shards and replicas for load, storage, and desired fault tolerance.

### Step 2 — Add Documents and Inspect the Analyzer

~~~http
PUT /knowledge_articles_v1/_doc/article-1024
{
  "source_id": "article-1024",
  "title": "Tối ưu truy vấn Elasticsearch",
  "body": "Giới thiệu filter context, mapping và công cụ profiling.",
  "category": "search",
  "tags": ["elasticsearch", "performance"],
  "status": "published",
  "author_id": "author-17",
  "published_at": "2026-10-15T09:30:00Z"
}

PUT /knowledge_articles_v1/_doc/article-1025
{
  "source_id": "article-1025",
  "title": "Sử dụng Spring Data Elasticsearch",
  "body": "Kết nối ứng dụng Spring Boot, tạo repository và xây dựng API tìm kiếm.",
  "category": "integration",
  "tags": ["spring-data", "elasticsearch"],
  "status": "published",
  "author_id": "author-23",
  "published_at": "2026-10-16T11:00:00Z"
}

POST /knowledge_articles_v1/_analyze
{
  "field": "title",
  "text": "Tìm kiếm toàn văn với Elasticsearch"
}
~~~

Inspect the tokens returned by the Analyze API. Test accented, accentless, and domain-specific strings; confirm whether the current analyzer meets Vietnamese search needs. Do not assume the engine handles all Vietnamese variants simply because one short query returned hits.

To ensure consistent immediate results right after writing in the lab, call:

~~~http
POST /knowledge_articles_v1/_refresh
~~~

In normal operation, avoid manually refreshing after every document because of its overhead. Choose a refresh interval or write refresh parameter based on visibility needs and throughput.

### Step 3 — Relevance Search and Business Filtering

~~~http
GET /knowledge_articles_v1/_search
{
  "track_total_hits": true,
  "size": 10,
  "_source": ["source_id", "title", "category", "published_at"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "Elasticsearch",
            "fields": ["title^3", "body"]
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "published_at": "desc" }
  ],
  "highlight": {
    "fields": {
      "title": {}
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category", "size": 10 }
    }
  }
}
~~~

Inspect the parts of the response:

- **hits.hits:** matched documents, restricted **_source** fields as requested, and **_score** when scoring applies.
- **highlight:** matched text fragments generated by the highlighter, which may not appear for every result.
- **aggregations.by_category:** document counts by category within the query scope, serving facet UIs.
- **hits.total:** count of matching documents; here exact counting is requested via `track_total_hits`.

Try changing the filter to a non-existent category and compare results. Try switching the query field from `title` to `category` with a `term` query to observe the difference between **full-text search** and **exact value matching**.

### Step 4 — Bulk Ingestion and Per-Item Error Handling

The Bulk API expects **NDJSON** lines (each JSON object on a single line, ending with a trailing newline). Example:

~~~http
POST /_bulk
{"index":{"_index":"knowledge_articles_v1","_id":"article-1026"}}
{"source_id":"article-1026","title":"Thiết kế mapping","body":"Chọn text và keyword theo nhu cầu truy vấn.","category":"search","tags":["mapping"],"status":"published","author_id":"author-17","published_at":"2026-10-17T00:00:00Z"}
{"index":{"_index":"knowledge_articles_v1","_id":"article-1027"}}
{"source_id":"article-1027","title":"Sao lưu Elasticsearch","body":"Tìm hiểu snapshot và thử khôi phục.","category":"operations","tags":["snapshot"],"status":"published","author_id":"author-31","published_at":"2026-10-18T00:00:00Z"}
~~~

In real HTTP clients, set `Content-Type` to **application/x-ndjson**. A successful HTTP status does not guarantee every item succeeded: inspect **errors** and each element of **items**. Define idempotency, retries with backoff, and how to handle documents that fail indexing due to bad data or mapping conflicts.

### Step 5 — Verify Document Lifecycle

~~~http
GET /knowledge_articles_v1/_doc/article-1024
GET /knowledge_articles_v1/_mapping
GET /knowledge_articles_v1/_stats
DELETE /knowledge_articles_v1/_doc/article-1027
~~~

Verify the deleted document by ID; after refreshing, confirm it no longer appears in search. Discuss why deletes in the source must become delete events in the indexer; syncing only creates and updates leaves deleted records lingering in search results.

**Lab completion criteria:** Be able to explain why `title` is `text`, `category` is `keyword`, why the `status` filter does not contribute to relevance, when refresh affects results, and why bulk responses must be checked item by item.

## 6. Key Architectural Boundaries

### Elasticsearch and Source Databases Have Different Responsibilities

Never assume all data should live exclusively in Elasticsearch. In systems with transactions and rich business relationships, the source database manages correctness and official state; Elasticsearch serves a search index built from that source. This lets you rebuild indexes when changing mappings or analyzers, at the cost of synchronization, reconciliation, and handling lag.

### Mappings Can Be Long-Lived Decisions

Some mapping changes cannot be applied retroactively to already-indexed data as desired. For instance, changing the analyzer on a populated field usually requires a new index and reindexing. Therefore, use **versioned indices** and **aliases** as a stable abstraction for applications—for example, having the app query `knowledge_articles_read` while underlying data moves from `knowledge_articles_v1` to `knowledge_articles_v2`.

### Search Is Tied to Authorization

If documents are scoped by organization, team, or author, the architecture must ensure users only access permitted documents. Consider both application-level authorization rules and Elasticsearch-side controls. Never leak sensitive fields in **_source**, highlights, aggregations, or logs when the user lacks permission to view that content.

### Keyword and Vector Quality Cannot Replace Operational Observability

A highly relevant query whose p95 is too slow or frequently fails still delivers a poor search experience. Conversely, a blazingly fast cluster returning wrong results also fails requirements. Metrics should track **search quality**, **data freshness**, **latency**, and **reliability** together.

## 7. Self-Assessment Criteria After Each Milestone

| Check Question | Required Evidence |
|---|---|
| Why does this field use `text` or `keyword`? | Mapping and at least one query demonstrating the decision |
| How does the analyzer handle Vietnamese? | Analyze API output and real queries with/without diacritics |
| Why didn't a document appear right after writing? | Explanation of refresh and a write-then-search test |
| Why does result A rank ahead of B? | Explanation of query, boosts, and scores on a concrete example |
| Why do facets show these counts? | Input dataset scope and applied filters |
| How are partial bulk failures handled? | Recording failed items, bounded retries, ID reconciliation |
| How to change mappings without search downtime? | New index, reindex, verification, and alias switch |
| What happens if a node goes down? | Interpretation of primary/replica allocation and cluster health |
| If an index is deleted by mistake, where is recovery from? | Snapshot repository and restore drill record |
| How do we prove the system handles load? | Test dataset, p95/p99, error rate, and environment metrics |

If any question lacks evidence, revisit the corresponding stage and practice on a small, reproducible dataset. The goal is understanding root causes, not memorizing endpoint names.

## 8. Capstone Exercise at the End of the Roadmap

Build an **Article Search** service with a source database, an indexer process, and a Search API in Java/Spring Boot. The dataset should cover articles with overlapping keywords, unpublished articles, deleted articles, Vietnamese queries, concurrent updates, and enough volume for performance testing.

**Acceptance criteria:**

1. Versioned index, explicit mapping, ingestion with stable IDs, and a bulk pipeline with error reporting.
2. Endpoint supporting full-text search, filters, sorting, highlighting, pagination, and facets; results respect access permissions.
3. Before/after relevance evaluation across an analyzer or boosting change, with concrete documented outcomes.
4. One aggregation experiment and one vector/semantic search experiment if relevant to real requirements.
5. Tests for create/update/delete synchronization, failed events, and delayed search visibility.
6. Latency metrics under load, cluster/indexing metrics, snapshot policy, and one successful restore drill.
7. Scripted workflow to create a v2 index, reindex, switch the alias, and roll back on a faulty deployment.

From this capstone, learners can branch into two deep specializations: **search engineering** (analysis, relevance, retrieval, vector/hybrid search) and **search operations** (distributed architecture, capacity, lifecycle, security, monitoring, disaster recovery). The core capability is uniting both tracks into a search system with accurate data, helpful results, and safe operations.
