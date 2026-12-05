# Vector Store Selection Criteria by Scale, Data, Operations, and Filtering Capabilities

When building a Spring AI application, `VectorStore` is the component that stores embeddings and provides the ability to search for `Document`s close to a query. Choosing a vector store directly affects retrieval quality, latency, metadata filtering capabilities, operational costs, and how the system scales as data grows.

There is no single vector store suitable for every system. An internal application with a few thousand document chunks that already operates PostgreSQL might choose PGvector to leverage SQL, transactions, and existing infrastructure. A system requiring searches across hundreds of millions of vectors, continuous writes, and independent scaling might need a dedicated vector database. If the data requires combined text, filter, and vector search, a search engine supporting hybrid search might be more appropriate. Managed services reduce administrative burden, though you must evaluate costs, service limits, and potential vendor lock-in.

This article presents a selection framework based on scale, data types, workload, filtering, operations, security, and cost; introduces common solution categories; and explains how to evaluate them in a Spring AI application through the `VectorStore` abstraction.

## 1. The Role of VectorStore in Spring AI Architecture

In a RAG pipeline, an application typically extracts documents into `Document`s, splits them into chunks, generates embeddings, and stores them in a `VectorStore`. When a user submits a question, the system generates a query embedding and searches for `Document`s whose vectors are close to the query vector.

~~~text
                    Ingestion
Document Source -> Reader -> Chunking -> EmbeddingModel
                                           |
                                           v
                                        VectorStore
                                           |
                                           v
                                       Vector Index

                     Retrieval
User -> Query -> EmbeddingModel -> VectorStore Search
                                           |
                                    Metadata Filter
                                           |
                                      Top-k Results
                                           |
                                      Reranking
                                           |
                                     Context / RAG
~~~

`VectorStore` is not just a container for vectors. A practical choice must consider:

- How vectors, `Document` content, and metadata are stored.
- Distance metrics and supported vector types.
- Exact or approximate nearest neighbor (ANN) search indexes.
- Metadata filtering and how filters combine with vector search.
- Hybrid search between vectors and keywords.
- Ingestion and query throughput.
- p50, p95, and p99 latency under concurrent load.
- Availability, backup, restore, replication, and scaling.
- Security, tenant isolation, and access permissions.
- Storage, compute, network, and operational costs.

In Spring AI, the `VectorStore` interface lets the business layer use common operations such as add, similarity search, and delete. Each provider has its own integration module and capabilities. The abstraction reduces direct coupling to backend APIs, but it does not give every backend identical semantics or identical features.

## 2. Start from the Workload, Not the Product Name

Before comparing providers, describe what the system will do. A short workload table helps rule out unsuitable options.

### 2.1. Data Scale

Estimate these metrics:

- Number of source documents.
- Current number of chunks/vectors.
- Projected number of vectors in 6, 12, and 24 months.
- Embedding dimensions.
- Average content and metadata size.
- Daily data growth rate.
- Update and deletion rates.
- Number of tenants, collections, or namespaces.

Do not rely solely on the number of source documents. One PDF document can produce hundreds of chunks; one FAQ record might produce only a single vector. Capacity and cost depend heavily on the number of vectors, dimensions, metadata, indexes, and data replicas.

You can estimate raw vector size:

\[
M_{\text{raw}} \approx N \times D \times B
\]

Where:

- \(N\): number of vectors.
- \(D\): number of dimensions per vector.
- \(B\): bytes per element, for example 4 bytes for float32.

This covers only the vector values themselves. Total storage also includes content, metadata, IDs, indexes, WAL, replication, and backend overhead.

### 2.2. Read and Write Workloads

Classify the system by its primary operations:

| Workload | Characteristics to Consider |
|---|---|
| Initial batch ingestion | Writing many vectors in a short time, index builds, and WAL |
| Incremental ingestion | Continuous writes as new or modified documents arrive |
| Query-heavy | High QPS, requiring low p95/p99 latency |
| Mixed read/write | Search must remain stable during ingestion |
| Update/delete-heavy | Deleting old revisions, updating metadata, and maintaining indexes |
| Multi-tenant | Multiple data scopes, filters, and isolation requirements |

A store optimized for batch ingestion might not be the best choice for query latency. Similarly, a backend with high query speed under low load can degrade sharply when multiple writers update the index concurrently.

### 2.3. Query Characteristics

Document actual question types:

- Finding chunks semantically close to the question.
- Searching by code, class name, ID, reference number, or exact keyword.
- Filtering by tenant, access permissions, document type, or version.
- Combining date, status, and validity range conditions.
- Combining vector and full-text search.
- Searching across multiple collections or namespaces.
- Retrieving multiple relevant chunks while avoiding duplicates.
- Multimodal queries such as text, images, or structured data if the application requires them.

If users frequently search for API names, error codes, contract numbers, or product codes, pure vector similarity may not be enough. Verify support for combining lexical search, exact match, and vector search.

## 3. Common Categories of Vector Stores

Options can be grouped into four main architectural categories. The products listed below are representative examples; features, versions, and Spring AI integration modules must be checked against specific releases.

### 3.1. Vector Extensions in Relational Databases

Example: PostgreSQL with PGvector.

Characteristics:

- Vectors reside in the same relational database management system as business data.
- Can combine SQL, transactions, joins, and metadata filters.
- Easily leverages existing backups, replication, monitoring, and DBA skills.
- Suitable when the system already uses PostgreSQL and vector scale remains within the database's operational capacity.
- Supports exact search or ANN indexes depending on configuration and extension version.

Considerations:

- Vector workloads compete for CPU, memory, I/O, and connections with other SQL workloads.
- Requires managing indexes, vacuuming, WAL, and table size.
- Scaling vector search independently from relational workloads can be harder than with a dedicated service.
- Complex filters require appropriate query plans and indexes.
- Large batch ingestion can affect the latency of business transactions.

PGvector is often a sensible choice when you want to minimize the number of systems to operate, need consistency with relational data, and already have PostgreSQL in your architecture.

### 3.2. Search Engines with Vector Support

Examples: Elasticsearch and OpenSearch.

Characteristics:

- Built on text search foundations, inverted indexes, and vector search.
- Can combine lexical relevance with vector similarity.
- Supports filtering across many fields and diverse search query types.
- Suitable for systems requiring full-text, facets, ranking, and vectors within a single search experience.

Considerations:

- Requires understanding mappings, shards, replicas, refresh intervals, and index lifecycle.
- Vector index and filter configurations can impact recall, latency, and memory usage.
- Cluster costs and shard administration can grow as data scales.
- Search engines have their own scoring and filtering semantics; do not assume thresholds or scores transfer unchanged from another backend.

This category is worth considering when the application needs both keyword search and semantic search, especially when users search for codes, proper nouns, and exact phrases alongside semantically similar content.

### 3.3. Dedicated Vector Databases

Examples: Qdrant, Milvus, and Weaviate.

Common characteristics:

- Focused on vector storage and nearest-neighbor search.
- Provide index structures and mechanisms optimized for vector workloads.
- Often support payload/metadata filtering, collections, partitions, or multi-tenancy.
- Offer distributed deployment and scaling options tailored to each product's architecture.

Considerations:

- Requires operating an additional system alongside the business database.
- Each product has distinct filtering, consistency, replication, and scaling semantics.
- Must understand dimension limits, vector types, index types, and how data updates work.
- Requires planning for backups, restores, upgrades, monitoring, and capacity.
- Filter quality combined with ANN must be benchmarked on real data.

This category fits when vector search is a core workload, when you need deep control over indexing, scaling, and performance, or when you want to isolate vector resources from transactional databases.

### 3.4. Managed Vector Services

Examples: Pinecone and vector/search services offered by cloud providers.

Characteristics:

- The provider manages part or most of the infrastructure.
- Can reduce setup, upgrade, backup, and cluster operations work.
- Can provide scaling, availability, and monitoring according to service tiers.
- Typically come with their own APIs, quotas, pricing models, and limits.

Considerations:

- Costs based on storage, compute, requests, throughput, or tiers.
- Data egress, network region, and latency to your application.
- Limits on vector count, dimensions, payload size, namespaces, or queries.
- Ability to export data and migrate to another provider.
- Dependency on vendor APIs, features, and policies.
- Data residency, compliance, and service contract requirements.

Managed services fit when teams want to offload database operations and accept the cost model, service limits, and degree of vendor dependency.

### 3.5. Redis and Other Vector-Capable Systems

Redis can provide vector search within the Redis Stack ecosystem or corresponding services. This group is worth considering when the application already uses Redis for caching, real-time data, or lightweight search.

Evaluate:

- Whether memory is a major cost driver.
- Whether the dataset fits within memory and replication budgets.
- Whether persistence and durability meet requirements.
- Whether filter, index, and query syntax are suitable.
- Whether vector workloads compete with cache or session workloads.

Do not choose a system solely because it already exists in your architecture. Adding vectors to Redis can impact cache workloads if resources are not isolated or proper limits are not set.

## 4. Comparison Matrix by Criteria

The table below describes architectural trends, not a product ranking. Actual results depend on version, configuration, data, and workload.

| Criterion | Relational + Vector Extension | Search Engine | Dedicated Vector DB | Managed Vector Service |
|---|---|---|---|---|
| SQL/transaction integration | Strong | Limited by search model | Product-dependent | Service-dependent |
| Full-text search | PostgreSQL full-text search; can combine SQL/tsvector | Typically a core strength | Possible, product-dependent | Service-dependent |
| Vector index | Provided by extension | Yes | Primary focus | Primary focus |
| Metadata filter | SQL/JSON and indexes | Query/filter search | Payload filter | Custom API filter |
| Independent vector scaling | Limited by database | Via shards/cluster | Typically a primary goal | By tier/service |
| Operations | Leverages existing DBAs | Requires operating a search cluster | Requires operating a vector cluster | Vendor-managed in large part |
| Backup/restore | Database-level | Snapshot/index lifecycle | Product-specific | Service-tier-specific |
| Cost | DB infrastructure and indexes | Cluster, shards, storage | Nodes, memory, storage | Service-based pricing |
| Best fit | SQL + vectors, moderate scale | Hybrid lexical/vector | Vector search as core workload | Minimizing operational burden |

No single column is always best. Filter by mandatory requirements first, then benchmark the remaining candidates.

## 5. Evaluating by Scale and Scalability

### 5.1. Small Scale

Characteristics:

- Few `Document`s and limited vector counts.
- Low or moderate QPS.
- Few concurrent writers.
- No need for a standalone vector cluster yet.
- Small team aiming to keep operations simple.

Options to consider:

- `SimpleVectorStore` for demos, tests, or ephemeral single-process data.
- PGvector if the application already uses PostgreSQL and requires persistent data.
- A small managed service if you want to avoid operating a database.

`SimpleVectorStore` is an in-memory store and should not be treated as a production database for data that must survive restarts or be shared across multiple instances.

### 5.2. Medium Scale

Characteristics:

- Steadily growing vector count.
- Concurrent queries and periodic ingestion.
- Reliable metadata filtering needed.
- Backup/restore and monitoring requirements.
- Need to control costs.

PGvector, a search engine, or a dedicated vector DB can all fit. The decision should rest on query patterns, filters, indexes, read/write load, and operational capability.

If business data already lives in PostgreSQL, keeping vectors in the same database can reduce integration complexity. If the application relies heavily on hybrid search and complex text ranking, a search engine may have an advantage.

### 5.3. Large Scale or Rapid Growth

Characteristics:

- Large and rapidly growing vector count.
- High QPS, with p95/p99 latency as a critical requirement.
- Multiple ingestion workers.
- Need for horizontal scaling or workload isolation.
- Requirements for HA, disaster recovery, and multi-region support.
- Need to control index builds, compaction, and data lifecycle.

At this stage, benchmark dedicated vector DBs or managed services, and compare them against the scalability of tuned search engines and PostgreSQL deployments.

Do not set a fixed vector-count threshold to decide when to switch backends. One million small, low-dimension, infrequently queried vectors behave completely differently from one million large vectors with heavy metadata and high QPS. Consider dimensions, indexes, filter selectivity, concurrency, update rate, and hardware together.

### 5.4. Estimating Growth

A simple model:

\[
N_{\text{future}} =
N_{\text{current}} +
G_{\text{daily}} \times T
\]

Where:

- \(N_{\text{current}}\): current number of vectors.
- \(G_{\text{daily}}\): average daily vector growth.
- \(T\): forecast horizon in days.

If deletions or revision replacements occur, subtract removed vectors and account for old data retained under your retention policy.

Forecasts should cover at least three scenarios: low, baseline, and high. Do not rely solely on averages if ingestion experiences spikes.

## 6. Evaluating by Data Type

### 6.1. Plain Text and Technical Documentation

Consider:

- Does the content contain many headings, tables, code blocks, and structure?
- Are questions mostly semantic or exact-keyword based?
- Do users need to search for class names, method names, packages, or error codes?
- Are passage highlighting and page/section citations required?
- Are multiple languages involved?

For technical documentation, hybrid search is often worth testing because API names, versions, and error codes carry exact meaning. Vector search helps match differently phrased questions; lexical search catches identifier strings.

### 6.2. Heavy Metadata and Complex Filters

For example, a `Document` might contain:

~~~text
tenantId
department
documentType
language
version
effectiveDate
status
classification
sourceSystem
projectId
~~~

Verify whether the backend supports:

- Equality and range filters.
- `AND`/`OR`/`NOT` and nested expressions.
- Filtering on strings, numbers, booleans, and timestamps.
- Arrays, nested objects, or JSON.
- Filters combined with ANN search.
- Dedicated indexes for frequently filtered metadata.
- High cardinality of distinct values.
- Filtering across multiple tenants and permission scopes.

If filtering is a mandatory requirement, do not check syntax alone. Measure recall and latency under low, medium, and high filter selectivity.

### 6.3. Code, Logs, and Identifier Data

Code and logs often contain many strings requiring exact matching, such as:

- Class and method names.
- Stack traces.
- Error codes.
- Request IDs and trace IDs.
- Versions, timestamps, and metrics.

Vector similarity can help find similarly described errors, but exact search and filtering may be more essential for locating a specific ID or error code. Check support for hybrid search or multi-step queries.

### 6.4. Multimodal Data

If the application needs images, audio, video, or multi-modality vectors, check:

- Supported vector types and how modalities are distinguished.
- Dimensions and corresponding models.
- Whether multiple vectors per record are supported.
- Whether filtering by modality or source type is supported.
- Whether cross-modal querying is possible.
- Whether payload and metadata sizes have limits.

Do not choose a backend solely on dense text embedding support if your roadmap requires multi-vector or multimodal retrieval.

## 7. Metadata Filtering as an Architectural Criterion

### 7.1. Pre-Filtering vs. Post-Filtering in Vector Search

Filters may be applied before, during, or after the vector search step depending on the backend and index.

- **Pre-filter:** restricts the dataset by metadata before or during the search. Keeps results within the required scope, though performance depends on how the index integrates filtering.
- **Post-filter:** retrieves vector candidates first and then filters by metadata. May require fetching more candidates because some results will be discarded.
- **Integrated filter:** the index/search engine optimizes combining vectors with metadata conditions through its own mechanism.

Not all backends share the same semantics. With ANN, filters can affect recall because approximate vector-space search and filter application interact to change the candidate set.

### 7.2. Filter Selectivity

Selectivity is the proportion of records remaining after applying a condition.

For example:

- Filter `language=vi` might retain 70% of the corpus.
- Filter `tenantId=tenant-01` might retain 5%.
- Filter `status=active` and `version=latest` might retain 1%.

A backend that performs well with broad filters may become slow or return too few results when filters are highly selective. Benchmarks must include both common filters and rare cases.

### 7.3. Filtering and Security

If data is access-controlled, filters must be constructed from authenticated identity and server-side policies.

For example, an internal request might require:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(userQuery)
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-01' && status == 'active'"
    )
    .build();
~~~

This expression is an illustrative example. Actual `tenantId` and access permissions must be obtained from the security context or policy engine, never trusting values sent directly by the client.

Metadata filters do not replace authorization on their own. Ensure that:

- Filters are enforced on every query path.
- No auxiliary API bypasses the filter.
- Citation and source lookups also verify permissions.
- Metadata from other tenants is never leaked.
- Retrieval cache keys include the appropriate permission scope.

### 7.4. Testing Filters at Scale

Create test suites with varying selectivity levels and measure:

- p50/p95/p99 latency.
- Recall@k after filtering.
- Number of candidates evaluated.
- Final result count.
- CPU and memory usage.
- Impact of filtering on the ANN index.
- Behavior when metadata has missing values or mismatched types.

If filtering is a core requirement, make it a hard gate before selecting a product.

## 8. Metrics, Dimensions, and Indexes

### 8.1. Similarity Metrics

Common metrics:

| Metric | Interpretation | When to Verify |
|---|---|---|
| Cosine similarity/distance | Compares vector direction | Model or pipeline commonly uses cosine |
| Dot product / inner product | Scalar product | Model is trained or configured for inner product |
| Euclidean/L2 distance | Geometric distance | Model and ranking requirements use L2 |

Whether higher or lower scores are better depends on the metric and how the backend represents distance. Never transfer a similarity threshold from one backend to another without recalibrating.

### 8.2. Dimensions and Vector Types

Check:

- Maximum dimensions supported by the backend.
- Numeric types such as float32, float16, binary, or quantized formats if available.
- Support for sparse vectors.
- Support for multiple vector fields on a single record.
- Payload and metadata size limits.
- Whether vectors must be normalized before storage.

Dimensions must match the `EmbeddingModel`. When changing models or dimensions, you usually need to create a new index or re-embed the data.

### 8.3. ANN Indexes and Trade-offs

Backends may offer HNSW, IVF, or other ANN algorithms. Examine:

- Recall compared to exact search.
- Build time.
- Insert/update/delete cost.
- Memory overhead.
- Index size.
- Query latency under load.
- Index compatibility with filtering.
- Index rebuild and recovery time.

ANN reduces comparisons at scale, but typically trades off recall, latency, and resources. Measure on a representative corpus and query set rather than relying on vendor-published benchmarks.

## 9. Hybrid Search and Reranking

When queries combine exact keywords and semantic meaning, hybrid search can improve retrieval.

For example, a user asks:

~~~text
Why does error PGVEC-042 appear when the dimension is 1536?
~~~

Vector search can find documents explaining dimension errors. Lexical search helps match the exact code `PGVEC-042`. Combining both candidate sources can yield better results.

A reference flow:

~~~text
                  User Query
                      |
              +-------+-------+
              |               |
              v               v
        Dense Vector       Lexical Search
           Search            Search
              |               |
              +-------+-------+
                      |
                Candidate Merge
                      |
                 Deduplication
                      |
                   Reranker
                      |
                 Final Top-k
                      |
                   RAG Context
~~~

When comparing backends, check:

- Is native hybrid search supported?
- Can BM25/lexical search be combined with dense vectors?
- Are sparse vectors or learned sparse retrieval supported?
- Is score fusion or reranking built in?
- Can metadata filters be applied consistently across all branches?

If a backend lacks native hybrid search, the application can still run two separate queries and merge candidates, though you must handle score normalization, deduplication, and ranking yourself.

## 10. Latency, Throughput, and Availability

### 10.1. Query Latency

Measure p50, p95, and p99. Averages mask tail spikes of slow queries.

Distinguish between:

- Query embedding latency.
- Network latency.
- Vector search latency.
- Metadata filter latency.
- Reranking latency.
- Context assembly latency.

Measuring only total request time makes it hard to tell whether the backend or the embedding provider is the bottleneck.

### 10.2. Throughput

Measure separately:

- Vector inserts per second.
- Queries per second.
- Update/delete throughput.
- Ingestion batches completed per minute.
- Tokens or `Document`s processed per second.

Run mixed workloads if production serves search while ingesting data. A backend with high write throughput when idle can severely impact query latency when real users are active.

### 10.3. Availability and Recovery

Evaluate:

- Multi-node or replication setups.
- Failover time.
- Snapshot/backup frequency.
- Restore time and Recovery Point Objective (RPO).
- Recovery Time Objective (RTO).
- Index recovery capability.
- Behavior when a node or zone loses connectivity.
- Data durability after write acknowledgment.

Do not merely ask whether a vendor supports backups. Test restoring a backup and measure recovery time in a production-like environment.

## 11. Operations and Security

### 11.1. Self-Hosted vs. Managed

| Factor | Self-Hosted | Managed |
|---|---|---|
| Installation and upgrades | Team is fully responsible | Vendor manages a portion |
| Configuration customization | Deeper control | Subject to service limits |
| Backup/restore | Self-designed and tested | Based on features/service tier |
| Capacity planning | Team monitors directly | May include autoscaling or tiers |
| Cost | Infrastructure and ops staffing | Service and usage-based pricing |
| Vendor dependency | Tied to project and ecosystem | May depend on APIs, formats, and contracts |

Self-hosted fits when you need control over infrastructure, data, and configuration; managed fits when reducing operational overhead outweighs service fees and vendor dependency.

### 11.2. Security and Data Governance

Evaluate:

- Authentication and authorization.
- TLS in transit and encryption at rest.
- Secret rotation.
- Network isolation and private connectivity.
- Audit logging.
- Tenant isolation.
- Data residency and retention.
- On-demand data deletion.
- Backup encryption and backup access controls.
- Industry and contractual compliance.

Vector embeddings can still leak information about source content in certain scenarios. Converting text into vectors should not be treated as a data anonymization technique.

### 11.3. Monitoring and Alerting

Maintain dashboards for:

- Query count and latency percentiles.
- Insert/update/delete throughput.
- Error rates and timeouts.
- Active connections or client sessions.
- CPU, memory, disk, and network.
- Index size and build status.
- Replication lag.
- Queue depth and ingestion backlog.
- Filter selectivity and returned result counts.

A backend with poor observability makes incident investigation and capacity planning expensive.

## 12. Total Cost of Ownership (TCO)

Do not compare based solely on price per GB or per million vectors. Total cost can include:

\[
TCO =
C_{\text{compute}} +
C_{\text{storage}} +
C_{\text{network}} +
C_{\text{backup}} +
C_{\text{operations}} +
C_{\text{support}}
\]

Beyond direct fees, account for:

- DBA/SRE operational time.
- Time spent on upgrades and incident response.
- Reindexing costs when changing models or metrics.
- Backup and restore costs.
- Data egress when transferring data.
- Cost growth with vector count and QPS.
- Costs from missing latency SLAs or downtime.

A managed service with higher unit pricing can have a lower TCO if it significantly reduces operational staffing. Conversely, if the workload is small and the team already runs PostgreSQL, adding a separate vector service can increase both cost and complexity.

## 13. Integrating with Spring AI

Spring AI provides the `VectorStore` abstraction for working with multiple backends. Each integration is typically supplied through a corresponding dependency or starter, with its own connection settings and options.

A service can depend on the interface:

~~~java
@Service
public class SemanticSearchService {

    private final VectorStore vectorStore;

    public SemanticSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

The business layer can share basic call patterns when switching backends. However, check these differences:

- Does `FilterExpression` support the same syntax and operators?
- Do similarity scores share the same meaning?
- Are thresholds supported?
- Does delete by ID have identical semantics?
- Does `add` exhibit upsert or insert behavior?
- Where are batch size and embedding batching configured?
- Is native hybrid search or reranking supported?
- How are metadata types and nested fields stored?
- Are collections/namespaces and tenant isolation supported?

Do not assume swapping a dependency completes a migration. Backend-specific features may require adapters or custom logic.

### 13.1. Keep Backend Configuration Outside Business Logic

Example environment configuration:

~~~yaml
app:
  search:
    backend: pgvector
    top-k: 8
    default-language: vi
~~~

The application can select the `VectorStore` bean configuration via profiles or conditional properties. Avoid scattering backend names, endpoints, or vendor-specific filter syntax across business services.

### 13.2. Decouple Capabilities from the Generic Abstraction

You can define an application-level interface for advanced features:

~~~java
public interface HybridSearchService {
    List<Document> search(String query, SearchContext context);
}
~~~

If one backend supports native hybrid search while another must merge two queries, that difference can live inside an adapter. Business services invoke the application's capability rather than depending directly on vendor APIs.

Do not force every backend into an overly narrow abstraction if doing so sacrifices critical capabilities. Identify the minimum required capability set and verify each provider against it.

### 13.3. Managing Embedding Models and Dimensions

Each collection/index should record:

- Embedding model ID and version.
- Dimensions.
- Metric.
- Chunking pipeline version.
- Metadata schema version.
- Index creation date.

When changing models or dimensions, do not write new vectors into the same index if they are incompatible. Create a new collection/index, re-embed the data, benchmark, and then switch traffic.

## 14. Sample Decision Matrix

The table below illustrates a scoring approach for a technical documentation RAG application. Weights must be adjusted to match actual requirements.

| Criterion | Sample Weight | Evaluation Focus |
|---|---:|---|
| Retrieval quality | 25% | Recall@k, nDCG, hybrid, and reranking |
| Filter/authorization | 20% | Complex filters, tenant, and ACL |
| Latency/throughput | 15% | p95/p99 and mixed load |
| Operations/availability | 15% | Backup, restore, HA, monitoring |
| Cost/TCO | 15% | Infrastructure, managed fees, and staffing |
| Integration/migration | 10% | Spring AI support, API, and export |

Example post-benchmark evaluation table:

| Candidate | Retrieval | Filter | Latency | Ops | TCO | Integration |
|---|---:|---:|---:|---:|---:|---:|
| PGvector | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric |
| Search engine | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric |
| Vector DB | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric |
| Managed service | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric | Enter metric |

A weighted score can be calculated as:

\[
Score_{\text{total}} =
\sum_{i=1}^{m} w_i \times score_i
\]

Where the weights \(w_i\) sum to 1. Scores must be grounded in test results and predefined criteria rather than intuition or marketing claims.

Certain requirements should be treated as mandatory gates rather than weighted points—for example, data residency, tenant isolation, backup/restore, or ACL filtering. If a candidate fails a mandatory requirement, a high latency score must not compensate for it.

## 15. Benchmarking Process Before Deciding

### Step 1: Build a Representative Corpus

The corpus should include:

- Short and long documents.
- Markdown, PDF, HTML, code, and structured data.
- Both Vietnamese and English content.
- Metadata across multiple data types.
- Updates, duplicates, and versioned documents.
- Cases with high and low filter selectivity.

Keep extraction, chunking, and the embedding model fixed when comparing backends.

### Step 2: Prepare Queries and Relevance Labels

Organize queries into groups:

- Semantic questions.
- Exact keywords, API names, and error codes.
- Filtered queries.
- Queries requiring multiple pieces of evidence.
- Multilingual queries.
- Queries with no matching results.

Label relevant documents or content spans. Keep the evaluation query set separate from data used to tune configuration where possible.

### Step 3: Measure Retrieval Quality

Common metrics:

- Recall@k.
- Precision@k.
- MRR.
- nDCG@k.
- Context precision/recall.
- Duplicate rate in top-k.
- Empty result rate.
- Rate of results violating filters or ACLs.

If the application uses hybrid search or a reranker, benchmark the full end-to-end pipeline rather than raw vector search alone.

### Step 4: Measure Performance

Run across varying load levels:

- Low, medium, and high query concurrency.
- Small and large batch ingestion.
- Mixed read/write.
- Broad and narrow filters.
- Cold cache and warm cache where measurable.

Record p50/p95/p99, QPS, write throughput, error rate, CPU, memory, disk, network, and index size.

### Step 5: Test Operations

Exercise:

- Node or instance restarts.
- Transient connection loss.
- Backup and restore.
- Reindexing.
- Deleting and updating a large set of `Document`s.
- Scaling vector counts.
- Changing models or metadata schemas.
- Switching traffic to a new index.

Benchmarking speed alone without testing recovery overlooks a major part of production cost.

### Step 6: Calculate TCO and Decide

Calculate costs for projected 12-month or 24-month workloads, including growth, backups, compute, support, and operational staffing. Select the candidate that satisfies all mandatory requirements and delivers strong retrieval and operational outcomes within budget.

## 16. Migration Plan Between VectorStores

When switching backends, follow controlled steps:

1. Record the current metadata schema, model version, dimensions, metric, and chunking version.
2. Export source data and source-to-chunk mappings from your management system.
3. Create the new collection/index on the target backend.
4. Re-embed if the model or dimensions changed; if keeping existing embeddings, verify vector format compatibility.
5. Ingest in batches and verify counts, IDs, and metadata.
6. Run the same benchmark query suite against both old and new backends.
7. Compare ranking, filtering, latency, cost, and citations.
8. Use shadow queries or canary traffic if the architecture supports it.
9. Cut over traffic once acceptance criteria are met.
10. Retain the old backend during the rollback window.
11. Delete old data only after confirming retention and backups.

Do not migrate by merely copying vectors if metadata, IDs, metrics, or filter semantics differ. Ensure every new result remains traceable to its source and respects access permissions.

## 17. Common Mistakes When Choosing a Vector Store

### 17.1. Choosing Based on Vendor-Published Benchmarks

Published benchmarks may use different datasets, dimensions, query distributions, indexes, and hardware than your system. Run a representative workload.

### 17.2. Looking Only at Maximum Vector Count

Maximum capacity reveals nothing about latency, recall, filter performance, or cost at actual load levels.

### 17.3. Ignoring Metadata Filtering

A backend with fast vector search whose ACL filtering fails your requirements will not work for a multi-tenant application.

### 17.4. Ignoring Hybrid Search

For technical docs, code, and identifiers, semantic search can miss exact strings. Test lexical/vector hybrid search if queries combine both forms.

### 17.5. Choosing Managed Solely to Avoid Administration

Managed services still require capacity planning, security, cost monitoring, backup policies, and export/restore verification.

### 17.6. Choosing an Existing Database Without Measuring Shared Load

PGvector in PostgreSQL shares resources with business transactions. If vector workloads impact the primary database, consider workload isolation or a separate backend.

### 17.7. Failing to Check Portability

Vector data can become tightly coupled to vendor APIs, filter expressions, and metadata schemas. Verify export, IDs, and migration paths before data becomes a major asset.

## 18. VectorStore Selection Checklist

- [ ] Estimated current vector count and 12–24 month growth.
- [ ] Measured dimensions, metadata size, and index storage.
- [ ] Classified batch ingestion, incremental writes, query-heavy, and mixed workloads.
- [ ] Defined target QPS, concurrency, and p95/p99 latency.
- [ ] Identified similarity metrics and required vector types.
- [ ] Verified equality, range, boolean, nested, and array filters if needed.
- [ ] Benchmarked low, medium, and high filter selectivity.
- [ ] Confirmed server-side filter/ACL enforcement on every query.
- [ ] Determined need for lexical/hybrid search, sparse vectors, or reranking.
- [ ] Checked update/delete, upsert, and retry semantics.
- [ ] Evaluated backup, restore, HA, failover, and disaster recovery.
- [ ] Checked monitoring, alerting, upgrades, and capacity planning.
- [ ] Evaluated self-hosted vs. managed options.
- [ ] Calculated TCO including compute, storage, network, backup, and staffing.
- [ ] Checked Spring AI integration modules and version-level feature parity.
- [ ] Verified export, migration, and rollback capabilities.
- [ ] Run benchmarks on a representative corpus and query set.
- [ ] Tested concurrent read/write workloads and failure scenarios.

## 19. Takeaways

- Choose a `VectorStore` based on workload, data, filtering, operations, and TCO; there is no single best backend for every system.
- PGvector fits when combining SQL/transactions and vectors in PostgreSQL; search engines fit when full-text and hybrid search matter; dedicated vector databases focus on vector workloads; managed services reduce infrastructure burden but carry distinct pricing and vendor dependencies.
- Scale calculations must account for vector count, dimensions, metadata, indexes, QPS, growth rate, and update/delete rates.
- Filtering must be evaluated on semantics, selectivity, latency, and interaction with ANN indexes.
- Metadata filters do not replace authorization; tenant and ACL rules must come from server-side policies.
- Metrics, dimensions, vector types, and indexes must be compatible with your `EmbeddingModel` and query workload.
- Hybrid search helps when questions contain both semantic intent and exact keywords such as APIs, error codes, or IDs.
- Evaluate p50/p95/p99, throughput, recall, filter quality, and mixed read/write load on representative data.
- Calculate TCO across compute, storage, network, backups, support, and operational staffing.
- Spring AI's `VectorStore` standardizes basic operations, yet filter syntax, scoring, upserts, batching, hybrid search, and lifecycle behavior still vary across providers.
- Before switching backends, verify metadata, IDs, dimensions, model versions, migration, rollback, and source traceability.

## References

- [Spring AI Reference – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [pgvector](https://github.com/pgvector/pgvector)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Milvus Documentation](https://milvus.io/docs)
- [Weaviate Documentation](https://docs.weaviate.io/)
- [Elasticsearch Vector Search](https://www.elastic.co/guide/en/elasticsearch/reference/current/knn-search.html)
- [OpenSearch Vector Search](https://docs.opensearch.org/latest/vector-search/)
- [Pinecone Documentation](https://docs.pinecone.io/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)

Features, limits, and support levels in Spring AI vary by provider version. Before finalizing your choice, cross-check documentation for your exact version and benchmark on your application's data.
