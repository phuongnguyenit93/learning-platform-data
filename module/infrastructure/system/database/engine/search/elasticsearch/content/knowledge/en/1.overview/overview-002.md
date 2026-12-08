# Role of Elasticsearch in the Elastic Stack and Application Systems

Elasticsearch is a distributed document search and analytics engine built on Apache Lucene. In the **Elastic Stack**, Elasticsearch is where indexes are stored, queries are executed, and data is aggregated; the surrounding components help collect, transform, observe, and exploit that data. In **application systems**, Elasticsearch typically serves specialized read workloads such as full-text search, combined filtering, result ranking, event analytics, geospatial search, or vector search.

This lesson explains where Elasticsearch sits in the overall architecture, its relationship with Elastic Stack components, how applications integrate with it, and the trade-offs to understand before putting it into production.

## 1. What Problems Does Elasticsearch Solve?

Consider an e-commerce platform with millions of products. Users might type “tai nghe bluetooth chống ồn”, filter by brand and price range, and then sort by relevance. A SQL query for exact filtering is still useful, but when you simultaneously need **text analysis, relevance scoring, filtering, aggregation, and fast responses** over a large dataset, a dedicated search engine is a better fit.

Elasticsearch organizes data as **documents**, typically sent and received as JSON. Documents with the same purpose reside in an **index**; each field has a data type and indexing behavior determined by a **mapping**. After receiving a document, Elasticsearch builds structures to serve queries:

- **Inverted index:** records which documents contain which terms, enabling efficient text search.
- **Doc values:** a column-oriented storage structure for many field types, supporting sorting and aggregations.
- **Specialized structures:** such as structures for geospatial queries and vector search, depending on the field type.

As a result, Elasticsearch supports several major categories of needs:

| Need | Elasticsearch Capability | Example |
| --- | --- | --- |
| Full-text search | Analyzers, full-text queries, relevance scoring | Searching articles by content and keywords |
| Structured search | Filtering by value, numeric/date ranges, status | Filtering in-stock products below a price threshold |
| Data analytics | Aggregations for counting, statistics, grouping, time distributions | HTTP error counts by service every 5 minutes |
| System observability | Indexing and querying logs, metrics, traces | Finding failed requests by trace ID |
| Semantic search | Vector fields, nearest-neighbor search, combining with lexical search | Finding documents semantically similar to a question |

Elasticsearch's standout capability is **combining** search and filtering operations on the same set of documents. However, it does not automatically understand business logic or guarantee that data is always synchronized instantaneously with the source database.

## 2. Where Does Elasticsearch Sit in the Elastic Stack?

The **Elastic Stack** is an ecosystem of components for collecting, processing, storing, searching, analyzing, and visualizing data. The historical name **ELK Stack** came from Elasticsearch, Logstash, and Kibana; the modern ecosystem also includes collection agents and many other integrations.

| Component | Primary Role | Relationship with Elasticsearch |
| --- | --- | --- |
| **Elasticsearch** | Stores document indexes; searches, filters, scores, and aggregates | Central component for processing data and queries |
| **Kibana** | UI for data exploration, dashboards, administration, observability, and analytics | Sends queries to Elasticsearch and renders results |
| **Logstash** | Pipeline for receiving, filtering, transforming, and forwarding events | Can normalize data before writing to Elasticsearch |
| **Elastic Agent / Beats** | Collects and forwards logs, metrics, and data from sources | Sends data through configured collection routes |
| **Elasticsearch Ingest Pipeline** | Server-side document processing via processors prior to indexing | Transforms documents right on the write path into Elasticsearch |

Not every system needs all components. Applications can call Elasticsearch's REST API directly; Logstash is not a mandatory layer. Conversely, an observability platform may need agents, pipelines, Elasticsearch, and Kibana working together.

~~~mermaid
flowchart LR
    A["Applications, DBs, logs, metrics"] --> B["Agent, CDC, ETL, or Logstash"]
    A -->|Direct write when appropriate| C
    B --> C["Elasticsearch: index, search, aggregation"]
    C --> D["Application Search API"]
    C --> E["Kibana: exploration and dashboards"]
    D --> F["Web / Mobile / Other services"]
~~~

The diagram illustrates two ways to ingest data into Elasticsearch: through a collection/processing layer or directly from the application. On the read path, a search service serves the user interface while Kibana supports exploration and operations. A single Elasticsearch cluster can serve multiple workloads, though their resource requirements and governance policies may differ.

## 3. Four Core Technical Roles

### 3.1. Indexing So Data Can Be Found

When indexing a document, Elasticsearch uses a **mapping** to determine field types and uses **analyzers** to process the content of text fields. For example, a product name fits the **text** type for full-text search, a product SKU fits **keyword** for exact matching, price fits a numeric type, and creation timestamp fits **date**.

Distinguishing these two field groups is very important:

- **text** fields are analyzed into tokens, serving word/phrase search and relevance scoring.
- **keyword** fields keep values for exact matching, filtering, grouping, and sorting; they do not use full text analysis like `text`.

A field can have **multi-fields** to support both full-text search and sorting or grouping on the original value. Result quality depends on language analysis, input data, and query configuration. For Vietnamese, you need to test word segmentation, diacritics, variant spellings, and synonyms; the default analyzer may not meet the desired search experience.

### 3.2. Querying and Ranking by Relevance

Elasticsearch provides **Query DSL**, a JSON-based query structure, to combine search and filter conditions. A single query can simultaneously:

- Search for “tai nghe bluetooth” in the name and description.
- Prioritize matches in the name by boosting that field's weight.
- Return only active, in-stock products within a requested price range.
- Paginate, sort, and return only the fields needed by the UI.

In text contexts, Elasticsearch typically uses **BM25** for default relevance scoring. Conditions in a **filter** context decide whether a document matches and normally do not contribute to the relevance score. The score is a ranking signal within the context of a query, not an absolute probability that a result is “correct”.

### 3.3. Analyzing Data with Aggregations

Beyond a list of search hits, Elasticsearch can compute **aggregations** directly on indexed documents: grouping by category, counting by error code, computing average price, or building time histograms. For instance, a product search page can display result counts by brand alongside the product list; an operations dashboard can show 5xx error counts over time.

Aggregations are especially well suited for properly mapped fields and interactive analytics needs. They do not replace a data warehouse or transactional system when the problem requires complex joins, accounting reconciliation, or multi-step transactions.

### 3.4. Scaling Processing with Distributed Architecture

An index is divided into **primary shards**, each being part of the index implemented using Lucene structures. **Replica shards** can support high availability and part of the query load. The cluster distributes shards across nodes to utilize additional resources.

Distributed architecture does not mean performance scales infinitely on its own: too many shards, overly broad queries, high-cardinality aggregations, or poor mappings all increase CPU, RAM, disk, and network costs. Choosing shard counts, node allocation, and data lifecycle must be based on actual volume.

## 4. Example: Product Search Feature

Suppose an application stores product data in a transactional database. Elasticsearch holds a **search-serving representation** of each product containing the fields users need to query and filter.

### Step 1: Create an Index with Explicit Mapping

The examples below show HTTP methods, paths, and JSON bodies using the Elasticsearch REST API. They omit cluster addresses and authentication details.

~~~http
PUT /products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "double" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

Here, **name** supports full-text search; **name.raw** is used when operations on the original unanalyzed name are needed; **category** serves filtering or grouping; **price** supports range queries. In a real monetary system, choose an exact representation for currency according to business requirements—such as an integer in the smallest currency unit or a scaled numeric type—rather than defaulting to floating-point numbers.

### Step 2: Write a Document

~~~http
PUT /products/_doc/p-1001?refresh=wait_for
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "price": 1290000,
  "in_stock": true,
  "updated_at": "2026-11-29T08:30:00Z"
}
~~~

The stable ID **p-1001** lets the sync pipeline update the right document when the product changes. The **refresh=wait_for** parameter is used here only so search results are easy to observe right after writing: Elasticsearch waits for an appropriate refresh before completing the request. Under heavy write load, consider the Bulk API, batching, and refresh strategies instead of attaching this parameter to every operation.

**Note on real-time visibility:** a successful write request does not mean the document appears instantaneously in all search queries. Elasticsearch is a **near real-time** search engine; visibility of new data depends on refresh cycles. This differs from the immediate consistency expectations of many transactional systems.

### Step 3: Search, Boost, and Filter

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 10,
  "_source": ["name", "category", "price", "in_stock"],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe bluetooth",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 1500000 } } }
      ]
    }
  }
}
~~~

The **multi_match** block searches in name and description; **name^3** increases the influence of the name field on ranking. The **term** and **range** conditions restrict the document set to business requirements. The response contains a **hits** list along with metadata, including **_score** when the query uses scoring. The application service typically transforms this response into its own API format before returning it to the UI.

To display filters like “12 audio products, 8 accessories”, you can add a **terms aggregation** on the **category** field. When working with large datasets, bound result sizes and choose an appropriate pagination strategy.

## 5. Elasticsearch in Application Architecture

A common deployment pattern keeps a relational DBMS as the **system of record**, while Elasticsearch serves as the **read model / search index** for queries. For example:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Product Service
    participant DB as Transactional DB
    participant SYNC as Outbox / CDC / Consumer
    participant ES as Elasticsearch
    U->>S: Update product
    S->>DB: Write transaction
    DB-->>S: Commit succeeded
    DB-->>SYNC: Detect committed change
    SYNC->>ES: Index / Update / Delete document
    U->>S: Search products
    S->>ES: Query DSL
    ES-->>S: Matching documents
    S-->>U: Search results
~~~

Here, users still create or modify products through the **Product Service** and source database. An **outbox, CDC, or event consumer** pipeline propagates committed changes to Elasticsearch. Because this pipeline can run asynchronously, search results may sometimes lag slightly behind transactional data.

There are three common integration options:

| Model | When Suitable | Trade-offs to Handle |
| --- | --- | --- |
| Application calls Elasticsearch directly | Simple search service where data originates in that service | Coupling to Elasticsearch and need to control writes |
| Post-transaction sync via events / outbox / CDC | Authoritative DB exists and a decoupled search index is needed | Sync lag, duplicate handling, out-of-order events, and retries |
| Collection pipeline (Agent, Logstash, ingest pipeline) | Logs, metrics, traces, or multi-source event streams | Pipeline operational overhead and data format normalization |

**Do not treat two writes—one to the database and one to Elasticsearch—as an atomic transaction** simply because they are invoked within the same request. If the DB write succeeds but indexing fails, the system needs event replay, retries, and reconciliation. Document IDs should be stable, updates should tolerate receiving the same event again, and delete events must also propagate to the index. When event ordering matters, design versioning or stale-update guards.

From Java/Spring, you can integrate via the **Elasticsearch Java API Client**, or use **Spring Data Elasticsearch** to manage documents, repositories, and queries at Spring's abstraction level. Regardless of the client used, principles around mapping, sync lag, and Query DSL remain the application's design responsibility.

## 6. Elasticsearch in System Observability and Event Analytics

Beyond product search, Elasticsearch frequently serves as the query layer for operational data:

1. **Elastic Agent / Beats or event producers** collect logs, metrics, and traces.
2. **Ingestion pipelines** can attach timestamps, normalize fields, redact sensitive data, or enrich context.
3. **Elasticsearch** indexes the data, allowing events to be searched by time, service, error code, or trace ID, and analyzed by groups.
4. **Kibana** provides exploration UIs, dashboards, charts, and features per configured solution.

For example, when a payment API experiences a spike in 500 errors, operations teams can filter events by service and time range, bucket error counts per minute, and then inspect logs associated with a trace ID. For continuous time-series data, **data streams** and data lifecycle policies help organize writes, retention, and cost optimization.

Similarly, Elasticsearch can store vector indexes to find nearby documents in embedding space. In a document Q&A application, an embedding model generates vectors for text passages and questions; Elasticsearch retrieves relevant passages, and the application service supplies them to a language model. Elasticsearch handles **retrieval**, while embedding generation, access control, and answer generation are the responsibilities of other components. When needed, vector queries can be combined with keyword queries to leverage both semantic similarity and exact term matching.

## 7. When Should You Choose—or Avoid—Elasticsearch?

| Criterion | Transactional DB, e.g., PostgreSQL | Elasticsearch |
| --- | --- | --- |
| Primary purpose | Writing/reading business data and preserving constraints | Search, ranking, faceted filtering, document analytics |
| Transactions | Strong transactional and data constraint support | Not a replacement for multi-document ACID transactions of an RDBMS |
| Queries | SQL, joins, relational constraints; may support full-text | Query DSL, relevance, aggregations, geospatial/vector queries |
| Data model | Tables, relations, normalized where appropriate | Documents, usually denormalized for search needs |
| Synchronization | Source data updated within transactions | Often a search replica with lag and rebuild mechanisms |
| Cost | Depends on workload and query design | Requires managing mappings, shards, cluster resources, lifecycle |

**Consider Elasticsearch** when a product needs complex text search and ranking, rich filtering, event analytics, centralized logs/metrics/traces, or vector search at sufficient scale for benefits to outweigh deployment cost.

**You may not need Elasticsearch** if the application only performs exact primary-key lookups, a few simple filters, has small data volume, and the existing database already meets requirements well. DBMSs like PostgreSQL also support text search; the decision should be based on relevance needs, latency, scale, operational budget, and real data characteristics.

## 8. Production Principles to Remember

- **Design mappings and analyzers before ingesting large data.** Wrong field types can prevent filters, sorts, or aggregations from working as expected. Some mapping changes require creating a new index, reindexing, and switching aliases.
- **Measure search quality with real queries.** Evaluate relevance, synonyms, Vietnamese diacritics, filter criteria, and unwanted result rates—not just response times.
- **Distinguish indexing from search visibility.** Design UX to tolerate appropriate lag; for asynchronous sync pipelines, monitor both consumer lag and failed event counts.
- **Manage load and resources.** Use batching/Bulk API appropriately, size shards and replicas for data volume, restrict expensive queries, monitor resources, and tune retention policies.
- **Protect data.** Use TLS, authentication, least-privilege authorization, access secret management, and avoid indexing sensitive data unnecessarily.
- **Prepare for recovery.** Replicas improve availability on node failure, but do not replace **snapshots and recovery plans** against accidental deletion or data incidents.
- **Separate the search API from storage infrastructure when possible.** An application service should control query structure, pagination, document access permissions, and response format rather than letting browsers query the cluster freely.

## 9. Self-Check Scenarios

**Scenario A:** A store saves orders in a relational DB and wants to search products by description, with price/brand filters and keyword suggestions. What role should Elasticsearch play?  
**Hint:** As a dedicated search index; the transactional DB still manages the source data. You need a change-sync pipeline, suitable mapping, and a strategy for handling lag.

**Scenario B:** A Kibana dashboard does not show new logs, even though the service is still writing logs to files. Which layers should be investigated?  
**Hint:** Log source → agent/collector → pipeline → index write and refresh → access permissions and time-range query in Kibana; do not assume by default that Elasticsearch lost data.

**Scenario C:** The cluster has replicas—can we skip snapshots?  
**Hint:** No. Replicas provide shard-copy availability, whereas snapshots are a mechanism for backup and recovery when other types of data loss occur.

The core takeaway is: **Elasticsearch provides the document indexing, search, and analytics layer; the Elastic Stack organizes how data flows in and how insights are extracted; the application is responsible for keeping business data accurate, synchronized, and delivering the user experience.** Understanding these responsibility boundaries helps you choose the right architecture before diving into mappings, analyzers, Query DSL, aggregations, vector search, security, and cluster operations.
