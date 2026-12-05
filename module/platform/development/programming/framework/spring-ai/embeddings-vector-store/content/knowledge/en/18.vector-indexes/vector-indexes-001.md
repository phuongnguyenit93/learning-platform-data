# Why vector indexes determine search cost and speed

As the number of embeddings grows, comparing a query vector against every stored vector can become the most time-consuming part of retrieval. A vector index adds data structures to locate candidates close to the query vector without scanning the entire vector set on every query. In return, the index requires build time, RAM, storage space, and update effort; approximate algorithms can also miss some true results.

Therefore, choosing an index is a decision about operational cost and retrieval quality, not just flipping a switch to make search faster. A suitable index must balance latency, throughput, Recall@K, memory, disk space, ingestion speed, and metadata filter selectivity.

In Spring AI, the application calls `VectorStore` to add `Document`s and search. The `VectorStore` integration delegates operations to the backend; index type, index build process, and search parameters are mainly managed by PostgreSQL/pgvector, Qdrant, or Milvus. Spring AI provides a common retrieval API, but there is no single unified set of vector index parameters across all backends.

After this lesson, you will be able to:

- Explain why exact search becomes expensive as the number of vectors grows.
- Distinguish exact search, approximate nearest-neighbor search, and the role of an index.
- Evaluate trade-offs between latency, recall, RAM, disk, build time, and write throughput.
- Compare HNSW, IVF, FLAT, DiskANN, and quantization at an appropriate level.
- Distinguish vector indexes from metadata/payload/scalar indexes.
- Understand how pgvector, Qdrant, and Milvus organize indexes.
- Tune index and search parameters for your workload.
- Design a benchmark to select an index using real data.

## 1. Search cost without a vector index

Suppose a collection has N vectors, each with D dimensions. For a query vector, exact search computes the distance between the query and every eligible vector in the dataset, then sorts or selects topK.

The number of distance calculations grows with the number of vectors and the number of dimensions. You can think of the main computation cost as proportional to N times D; in addition, there are costs for reading data, filtering metadata, selecting topK, and returning content.

~~~mermaid
flowchart TD
    A[Query vector] --> B[Read candidate vectors]
    B --> C[Compute distance to each vector]
    C --> D[Apply filter conditions]
    D --> E[Select topK]
    E --> F[Return Documents]
    G[All N vectors] --> B
~~~

For small datasets, scanning the entire set can be fast and simple enough. As N grows to millions or tens of millions, exact search can consume significant CPU, memory bandwidth, and I/O. With high query concurrency, total cost scales with system throughput.

Exact search still has value:

- Returns exact nearest neighbors according to the metric and filter conditions.
- Requires no time to build an ANN structure.
- Serves as a baseline to measure the recall of an approximate index.
- Can be effective when a filter narrows the candidate set down to very few items.

Not every workload needs ANN. Measure exact search at your target scale and hardware before adding an index.

## 2. What does a vector index do?

A vector index is a data structure built from vectors to reduce the number of candidates that must be examined during search. Instead of computing distances against the entire collection, the algorithm traverses a graph, selects a few clusters, or uses another search structure to narrow down the candidate set.

~~~mermaid
flowchart TD
    A[Query vector] --> B[Vector index]
    C[Collection vectors] --> B
    B --> D[Candidate vectors]
    D --> E[Exact distance / rerank candidates]
    E --> F[TopK results]
~~~

An index typically improves query time by reducing the work performed per query. However, it introduces upfront and ongoing costs throughout the data lifecycle:

| Cost category | Index impact |
|---|---|
| Query latency | Usually decreases when the index finds a small candidate set |
| Throughput | Can increase the number of queries processed per second |
| Recall | ANN may miss true neighbors |
| RAM | Graphs and index structures require memory |
| Disk | Indexes and compressed data take up storage space |
| Build time | Requires CPU, RAM, and I/O to build the index |
| Ingestion | Inserts/upserts may have to update or rebuild the index |
| Maintenance | May require compaction, rebuild, or optimization |

No single algorithm is always the fastest, cheapest, and most accurate. Each index chooses a different balance point.

## 3. Exact search and approximate search

### 3.1. Exact nearest-neighbor search

Exact search computes distances against every vector in the candidate set after applying query conditions. The topK results are exact according to the metric and filter semantics.

Advantages:

- Full recall relative to the search definition.
- Deterministic results that are easy to use as a baseline.
- No cost to build an ANN graph or train clusters.
- Well-suited for small collections or highly selective filters.

Limitations:

- Work grows with the size of the vector set.
- Consumes CPU and memory bandwidth at high dimensions.
- Latency easily degrades under high concurrent request load.

In pgvector, exact search is the default behavior when no suitable ANN index is used. In Milvus, FLAT is the brute-force exact option. Qdrant can use a full scan for small segments or when the optimizer has not yet built a vector index.

### 3.2. Approximate nearest-neighbor search

ANN search uses an index to find a set of candidates close to the query vector and then ranks those candidates. It is usually faster than exact search on large datasets, though it may not find every exact nearest neighbor.

ANN quality is commonly measured using Recall@K against an exact baseline:

    Recall@K = number of true results appearing in ANN topK
               ----------------------------------------------
               number of exact search topK results

For example, if exact search returns 10 ground-truth IDs and ANN finds 9 of them, Recall@10 is 0.9. This is a basic metric; real evaluation suites may also require relevance labels, Precision@K, MRR, or nDCG.

ANN does not have a single fixed time complexity that applies to every algorithm, dataset, and filter. Latency depends on vector structure, number of visited candidates, search parameters, cache, RAM, disk, and system load.

## 4. Vector index algorithm families

### 4.1. FLAT or brute-force

FLAT stores vectors in a way that allows sequential comparison against the query. It does not build a graph or clusters to skip portions of the data.

- Exact recall.
- No training or ANN graph building required.
- Time-consuming when the number of vectors is large.
- Serves as a good baseline for evaluating HNSW, IVF, or DiskANN.

FLAT suits small collections, very small post-filter candidate sets, or requirements for absolute accuracy. Some systems still require creating an index object per schema, while the search algorithm itself executes brute-force.

### 4.2. HNSW

HNSW (Hierarchical Navigable Small World) builds a multi-layer graph. Upper layers have fewer nodes to traverse space quickly; lower layers are denser to refine the position near the query.

Search typically starts from an entry point at a high layer, moves toward closer nodes, and gradually descends to lower layers. The algorithm explores neighbors in the graph instead of comparing every vector.

Common parameters:

| Parameter | Phase | Effect |
|---|---|---|
| M or m | Build | Maximum links per node; increasing can improve recall at the cost of RAM and build time |
| efConstruction or ef_construct | Build | Candidate list size during graph construction; increasing generally produces a higher-quality graph but slows down builds |
| ef or ef_search | Search | Candidate list size during query; increasing generally improves recall at the cost of higher latency |

HNSW usually offers a strong speed-recall trade-off and fits small-topK queries requiring high recall. In return, the graph requires RAM, builds can be slow, and inserts/updates must maintain the index structure.

### 4.3. IVF

IVF (Inverted File) partitions vectors into clusters. During index building, the algorithm learns or determines centroids for the clusters and assigns vectors to the corresponding lists.

At query time, the system finds centroids close to the query vector and only scans a selected number of lists instead of the entire dataset.

Common parameters:

| Parameter | Phase | Effect |
|---|---|---|
| nlist | Build | Number of clusters; more clusters yield smaller lists but increase build and clustering work |
| nprobe | Search | Number of clusters scanned; increasing generally improves recall at the cost of higher latency |

IVF is suitable when you want to control how many vectors are scanned and can accept a build step based on data distribution. If data shifts significantly, centroids and the index need to be re-evaluated. Creating an IVF index when a table lacks representative data can lead to poor clustering quality.

### 4.4. DiskANN

DiskANN uses a graph structure and SSD storage strategy to serve datasets larger than RAM capacity. It reduces the need to keep the entire vector index in memory, though queries may need to read data from disk.

DiskANN is useful when data size exceeds RAM and the system has adequate SSDs. Performance depends heavily on IOPS, caching, candidate set size, and backend configuration. Do not assume DiskANN is always cheaper than HNSW; compare total RAM, SSD, and latency costs.

### 4.5. Quantization

Quantization compresses vectors or index components to reduce memory and storage footprint. Instead of storing every component as float32, the system can use scalar quantization, product quantization, or binary quantization depending on the backend.

Benefits:

- Reduces vector/index size.
- Can increase the number of vectors that fit in RAM.
- Reduces I/O and storage costs.

Trade-offs:

- Vector values are approximated.
- Recall may drop.
- Requires choosing compression levels and potentially using refinement/rescoring with original vectors.

Quantization is typically an add-on option for an index rather than a standalone search algorithm in most backends. Check whether the backend retains original vectors for refinement.

## 5. Comparing indexes by cost and workload

| Index | Query speed | Recall | RAM | Build time | Best fit |
|---|---|---|---|---|---|
| FLAT | Slow on large sets | Exact | Primarily vector data | Low, no ANN build | Small datasets, exact baseline |
| HNSW | Usually fast for small topK | High when properly tuned | High | Can be long | Low latency and high recall needs |
| IVF_FLAT | Tunable via nprobe | Depends on lists scanned | Medium | Includes clustering step | Large datasets wanting scan control |
| IVF_PQ / quantized IVF | Can be fast and RAM-efficient | Drops depending on compression | Lower than IVF_FLAT | Includes train/encode step | Large datasets, memory-constrained |
| DiskANN | Depends on SSD and cache | Can be high after tuning | Lower than in-memory indexes | Requires graph/disk layout build | Datasets exceeding RAM |

This table describes general trends. Actual results depend on implementation, metric, dimensions, vector count, filters, and parameters. Do not use this table as a substitute for benchmarking.

## 6. Vector indexes do not replace metadata indexes

A RAG query typically requires both conditions:

1. Find vectors close to the query vector.
2. Search only within documents belonging to a valid tenant, type, status, or time range.

A vector index accelerates nearest-neighbor search. A metadata index accelerates filtering on structured fields. With only a vector index, filtering may still have to inspect many records. With only a metadata index, finding nearest neighbors in a large subset remains vector-expensive.

| Backend | Vector index | Metadata/scalar index |
|---|---|---|
| pgvector | HNSW, IVFFlat | PostgreSQL B-tree, GIN, expression indexes, or suitable metadata indexes |
| Qdrant | HNSW for dense vectors; separate sparse index | Payload indexes by field and data type |
| Milvus | FLAT, IVF, HNSW, DiskANN, and others depending on version | Scalar indexes for VARCHAR, numeric, boolean, JSON, or supported fields |

### 6.1. Qdrant: payload indexes and filterable HNSW

Qdrant combines vector indexes with payload indexes. A payload index is created on fields used in filters, speeding up point filtering and estimating condition cardinality. Qdrant can use that information to choose an appropriate query strategy.

For filtered search, a payload index can also add edges to HNSW for more efficient conditional search. Therefore, critical payload indexes should be created early, before large ingestion, so the optimizer builds the graph with those fields in mind. If you add a payload index later, existing graphs may need to be rebuilt by the optimizer to take advantage of the additional edges.

Do not create payload indexes for every field. Indexes increase RAM, disk, and write overhead. Prioritize fields frequently used in filters that significantly narrow the result set, such as tenant_id or document_type.

### 6.2. Milvus: vector indexes and scalar indexes

Milvus builds separate indexes for vector fields and scalar fields. Vector indexes serve nearest-neighbor search; scalar indexes speed up filter conditions like tenant_id, status, or created_at.

Using scalar indexes should be based on cardinality, data type, and filter patterns. Milvus provides several scalar index types such as INVERTED or BITMAP depending on field type and version. Avoid indexing every field by default since indexes consume memory and disk while increasing ingestion cost.

### 6.3. pgvector: vector indexes combined with PostgreSQL indexes

pgvector creates HNSW or IVFFlat on vector columns. Metadata conditions can use standard PostgreSQL indexes. The query planner must weigh the vector index, filters, and execution order.

With filtered ANN search, pgvector may pull candidates from the vector index and then apply the WHERE clause, causing fewer than topK results to remain after filtering. Since pgvector 0.8.0, iterative index scans can continue scanning additional candidates until enough results are gathered or a limit is reached. Benchmark with realistic filters and configure scanning appropriately.

## 7. pgvector: indexes determine the speed-recall trade-off

pgvector performs exact nearest-neighbor search by default. Once an ANN index is created, results may differ because the algorithm no longer traverses every vector.

### 7.1. HNSW in pgvector

Create an HNSW index for cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_hnsw_idx
ON vector_store
USING HNSW (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
~~~

Default parameters are usually a good starting point. Increasing m or ef_construction can improve graph quality at the expense of memory, build time, and insert cost. At query time, increasing hnsw.ef_search generally improves recall while increasing search duration.

~~~sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT id, content
FROM vector_store
ORDER BY embedding <=> :query_vector
LIMIT 10;

COMMIT;
~~~

SET LOCAL scopes the setting to the current transaction. This is useful when certain query types require higher recall without changing the configuration for every request.

### 7.2. IVFFlat in pgvector

Create an IVFFlat index for cosine distance:

~~~sql
CREATE INDEX vector_store_embedding_ivfflat_idx
ON vector_store
USING IVFFlat (embedding vector_cosine_ops)
WITH (lists = 100);
~~~

IVFFlat divides vectors into lists. The ivfflat.probes parameter controls how many lists are scanned during search. Increasing probes generally increases both recall and latency.

IVFFlat should be created after the table has a representative amount of data. Choose lists based on data scale and distribution; tune probes to your recall target. If data changes substantially, re-evaluate index quality.

### 7.3. Monitoring build progress

PostgreSQL provides a view to track index creation progress:

~~~sql
SELECT
    phase,
    round(100.0 * blocks_done / NULLIF(blocks_total, 0), 1) AS progress_percent
FROM pg_stat_progress_create_index;
~~~

Building HNSW on large datasets can consume substantial RAM. pgvector builds indexes faster when the graph fits within maintenance_work_mem; however, do not raise this value to the point of exhausting server memory.

## 8. Qdrant: HNSW, payload indexes, and the optimizer

Qdrant currently uses HNSW as its dense vector index. Key HNSW parameters are:

- m: maximum number of edges per node in the graph.
- ef_construct: candidate list width during graph construction.
- ef: search width during queries.

Increasing parameters can raise recall but usually increases RAM, build time, or query latency. Change one parameter at a time and measure the outcome.

Qdrant stores data in segments. Small segments can use a full scan because building HNSW would cost more than it saves. Once a segment exceeds the indexing threshold, the optimizer builds the vector index in the background and moves data to indexed segments. Therefore, not every point is indexed immediately.

~~~json
{
  "hnsw_config": {
    "m": 16,
    "ef_construct": 100,
    "full_scan_threshold": 10000
  }
}
~~~

This is an illustrative configuration example; HNSW's full_scan_threshold is specified in KB in Qdrant configuration. Do not copy values without checking documentation for your deployed version.

For large datasets, Qdrant also supports on-disk vector storage, on-disk HNSW, quantization, and memory tiers for payload indexes. Moving structures to disk reduces RAM usage but adds I/O and affects latency. Choose this only after measuring your working set, cache hit rate, and SSD speed.

## 9. Milvus: choosing an index by RAM, recall, and data size

Milvus supports multiple vector index types. Common groups include:

| Index | How it works | When to consider |
|---|---|---|
| FLAT | Compares all vectors | Exact search needed or small dataset |
| IVF_FLAT | Clusters data, scans a subset of lists | Balance speed and recall |
| IVF_SQ8 | IVF combined with scalar quantization | Reduce storage footprint compared to raw float vectors |
| IVF_PQ | IVF combined with product quantization | Strict RAM limits, acceptable recall trade-off |
| HNSW | Multi-layer graph | High recall needed and data fits in RAM |
| DiskANN | Search based on disk-stored index | Dataset exceeds RAM capacity |
| AUTOINDEX | Milvus selects index per version/config | Quick start; still requires benchmarking results |

Milvus varies its available index types and parameters across versions, vector types, and deployments. Consult the documentation for your exact version rather than assuming every index type is available in every release.

### 9.1. HNSW

HNSW in Milvus uses M and efConstruction at build time, and ef at search time. Larger M can increase links and graph quality at the cost of memory. Larger efConstruction can improve graph quality at the cost of slower builds. Larger ef at search time generally increases recall and latency.

### 9.2. IVF_FLAT

IVF_FLAT uses nlist to partition data into clusters and nprobe to determine how many clusters are scanned. Higher nprobe evaluates more vectors, usually increasing recall and query time.

~~~json
{
  "index_type": "IVF_FLAT",
  "metric_type": "COSINE",
  "params": {
    "nlist": 1024
  }
}
~~~

At search time, nprobe is specified in search params. The nlist and nprobe values shown are examples and must be tuned to your vector count and recall target.

### 9.3. Quantization and DiskANN

Milvus offers quantized variants such as IVF_SQ8, IVF_PQ, HNSW_SQ, and HNSW_PQ depending on version. Quantization reduces index memory by compressing vectors or intermediate representations. DiskANN fits datasets larger than RAM, using SSD alongside memory for search.

When selecting an index, measure total index size after loading, build speed, p95 latency, and Recall@K. Lower RAM usage alone is insufficient to conclude lower total cost if SSD I/O or query latency spikes excessively.

## 10. Where do indexes impact costs?

The cost of a vector store is more than the duration of a single query:

| Phase | Cost components | How indexes affect it |
|---|---|---|
| Ingestion | Embedding API, CPU, network | Does not reduce embedding token count; indexes can increase write overhead |
| Build | CPU, RAM, I/O, time | Graph construction, clustering, or quantization requires resources |
| Storage | Raw vectors, graph, posting/lists, payload indexes | Indexes increase disk usage; quantization can reduce footprint |
| Search | CPU, RAM, cache, SSD I/O | ANN reduces candidates; on-disk indexes can increase I/O |
| Update/delete | Data writes, tombstones, compaction | Some structures require background updates or rebuilds |
| Operations | Reindex, backup, restore, monitoring | Large indexes increase maintenance and recovery times |

One distinction to keep clear: a vector index does not directly reduce the cost of calling `EmbeddingModel` to convert queries into vectors, nor does it reduce `ChatModel` token usage on its own. Indexes primarily change search costs inside the vector database. If faster retrieval enables smaller context or less reranking, total RAG cost may change indirectly.

### 10.1. Estimating raw vector size

With N vectors, D dimensions, and B bytes per element:

    Raw vector bytes = N × D × B

For example, one million vectors, each with 1,536 dimensions, four-byte float32:

    1,000,000 × 1,536 × 4 = 6,144,000,000 bytes
    approximately 6.14 decimal GB or 5.72 GiB

This covers raw vector values only. It excludes content, metadata, IDs, HNSW graphs, IVF structures, payload/scalar indexes, WAL, replicas, segment overhead, and compaction workspace.

With float16/half precision, raw vector size can drop by about half, provided you confirm the backend and embedding model support that type and measure any impact on recall.

### 10.2. Build and update costs

HNSW must construct graphs and maintain links as new data arrives. IVF requires clustering and list assignment. Quantization requires vector encoding. DiskANN requires building structures suited for disk access.

For continuous-write workloads, index updates and background optimizers can become bottlenecks. Measure ingestion throughput with indexes enabled, not just insert speeds into an empty collection.

## 11. Filter selectivity changes index effectiveness

Filter selectivity is the fraction of data remaining after applying metadata conditions. For instance, if a collection has one million points but a tenant filter retains only 5,000 points, the effective candidate set is much smaller than the full collection.

Filtering can run before, during, or after the vector search step depending on the backend:

- Pre-filter: restricts the dataset before finding nearest neighbors.
- Filter-aware search: the index algorithm incorporates filter information during traversal.
- Post-filter: fetches vector candidates first and then discards records that fail the conditions.

Post-filtering can return fewer than topK results if the initial candidate pool is not wide enough. Pre-filtering can be a better fit for highly selective filters, provided appropriate metadata indexes and query plans exist.

In Qdrant, payload indexes support filters and can add edges for filterable HNSW. In Milvus, scalar indexes and filter expressions affect how many entities are evaluated. In pgvector, metadata indexes and iterative scans can improve filtered ANN results.

Never drop authorization filters just to make queries faster. Optimize metadata indexes, partitions, tenant keys, and scan strategies while preserving authorization checks.

## 12. How does Spring AI participate in index management?

Spring AI provides the `VectorStore` abstraction for adding, deleting, and searching `Document`s. For example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How to optimize semantic document retrieval")
    .topK(10)
    .similarityThreshold(0.72)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

This snippet does not select HNSW or IVF. The `VectorStore` integration sends the query to the backend, and the backend uses the indexes created and configured at the database layer.

Component responsibilities:

| Layer | Responsibility |
|---|---|
| EmbeddingModel | Generates vectors for Documents and queries |
| VectorStore | Common API for add, delete, and similarity search |
| SearchRequest | Query, topK, threshold, and filter |
| Backend integration | Maps Documents and SearchRequest to database API/SQL |
| Vector database | Creates, updates, and uses vector and metadata indexes |
| Operations/migration | Manages index types, parameters, rebuilds, and rollouts |

Parameters like hnsw.ef_search, nprobe, HNSW M, or quantization do not share a uniform property name across every `VectorStore`. You may need starter-specific properties, SQL migrations, administrative APIs, or a native client. Check integration documentation for your specific Spring AI and backend versions.

### 12.1. Managing indexes outside the application lifecycle

In production, create and modify indexes via migrations or controlled deployment workflows. Avoid letting every Spring Boot instance rebuild indexes on startup.

A common workflow:

1. Create the collection/table and schema.
2. Load initial data.
3. Create vector indexes and metadata/scalar indexes.
4. Wait for index builds or optimizer tasks to complete.
5. Run benchmarks and verify recall.
6. Shift traffic to the new index.
7. Monitor latency, recall, and resource usage.
8. Keep a rollback plan ready if results fall short.

With backends that run background optimizers like Qdrant, indexes may appear per segment once data crosses thresholds. Observe index status instead of assuming every point is indexed immediately after upsert.

## 13. Index selection workflow

Select an index based on workload requirements:

### Step 1: Define scale and dimensions

Record current and projected vector counts, dimensions, data types, growth rates, and payload sizes. Estimate raw vector storage before adding index overhead.

### Step 2: Set retrieval targets

Define:

- Minimum Recall@K.
- p95/p99 latency.
- Required throughput.
- Typical topK.
- Percentage of queries with filters.
- Read/write ratio and read-after-write requirements.

### Step 3: Evaluate hardware limits

Determine whether the working set fits in RAM, whether SSD IOPS are adequate, whether CPU suffices for builds and searches, and how much disk space is allocated for indexes and replicas.

### Step 4: Pick index candidates

| Condition | Initial candidate |
|---|---|
| Small dataset, exact results needed | FLAT or exact scan |
| Large dataset, high recall needed, sufficient RAM | HNSW |
| Need control over number of scanned clusters | IVF |
| Dataset exceeds RAM, fast SSD available | DiskANN or on-disk strategy |
| Strict RAM/disk limits | Quantized index |
| Frequent metadata filters on queries | Vector index combined with payload/scalar index |

This is a shortlist for benchmarking, not a rigid rule.

### Step 5: Tune one parameter at a time

For HNSW, start with reasonable build parameters and then increase search breadth to find the sweet spot. For IVF, vary nlist and nprobe in a controlled manner. For quantization, measure post-compression recall and refinement options. Avoid changing multiple parameters simultaneously, as it makes it hard to isolate what helped or hurt.

### Step 6: Evaluate with realistic filters

Benchmark with and without tenant filters, status filters, time ranges, and combined filters. An index that is fast without filters may fail to maintain recall under highly selective metadata conditions.

### Step 7: Check ingestion and operations

Measure add/upsert/delete rates while the index is active, rebuild duration, backup size, and restore time. Choose an index that works across the entire data lifecycle.

## 14. Running meaningful index benchmarks

A solid benchmark uses the same dataset and the same queries to compare:

- Exact search as the baseline.
- Candidate indexes.
- Multiple search breadth configurations.
- Filtered and unfiltered queries.
- Cold cache and warm cache where applicable.
- Single-threaded reads and high-concurrency workloads.

### Metrics to collect

| Metric | Meaning |
|---|---|
| Recall@K | Fraction of true nearest neighbors found by ANN |
| Precision@K | Fraction of topK results that are genuinely relevant |
| p50/p95/p99 latency | Typical response times and tail latency |
| QPS | Queries processed per second |
| Index build time | Time required to construct the index |
| Index size | Storage size of vector and metadata indexes |
| Peak RAM | Maximum memory consumed during build/load/search |
| Ingestion throughput | Add/upsert speed with indexes enabled |
| Update/delete latency | Impact of data mutations |
| Cost per query | Infrastructure and compute cost normalized by workload |

Do not pick a configuration based solely on lowest average latency. If p99 spikes or recall drops sharply, real-world experience can be poor even when simple benchmarks look good.

### Example benchmark matrix

| Configuration | Recall@10 | p95 latency | Index size | Ingest rate |
|---|---:|---:|---:|---:|
| Exact baseline | 1.00 | Measure | No ANN index | Measure |
| HNSW config A | Measure | Measure | Measure | Measure |
| HNSW config B | Measure | Measure | Measure | Measure |
| IVF config A | Measure | Measure | Measure | Measure |
| Quantized index | Measure | Measure | Measure | Measure |

Measured cells must be populated from benchmarks on your own system. Do not treat numbers from another dataset or server as performance guarantees.

## 15. Example index selection scenarios

### Scenario A: Internal knowledge base with tens of thousands of chunks

Start with exact search or FLAT to preserve recall and reduce operational overhead. Measure latency under concurrent load. Only move to HNSW if exact search fails to meet your SLA.

### Scenario B: Knowledge base with millions of chunks requiring small topK and high recall

Test HNSW across different search breadths. Measure graph RAM, index build time, and p95 latency. If the graph exceeds RAM, evaluate quantization or disk-backed indexes.

### Scenario C: Large dataset, constrained RAM, and tenant filtering

Compare IVF or quantized indexes in Milvus, DiskANN if supported by the backend, and metadata filtering/indexing strategies. Check Recall@K per tenant since filters alter the candidate set.

### Scenario D: Qdrant with continuous data ingestion

Monitor segment count, indexing threshold, and the optimizer. Create payload indexes upfront for tenant_id, document_type, and primary filter fields. Track background HNSW builds and ingestion throughput.

### Scenario E: PostgreSQL already storing business data

Use pgvector to leverage SQL and transactions. Start with exact search as a baseline; when needed, compare HNSW and IVFFlat. Inspect query plans and iterative scans if filters leave too few results after ANN.

## 16. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Assuming an index always makes queries faster | Small datasets can be faster with a full scan | Benchmark exact scan vs. indexed |
| Measuring only latency | Unnoticed missing documents due to ANN misses | Measure Recall@K against exact baseline |
| Increasing all HNSW parameters | RAM and build time skyrocket | Tune M, efConstruction, and ef separately |
| Setting nprobe too high | IVF scans most of the data, raising latency | Find the recall/latency balance point |
| Building IVF before data is representative | Clusters fail to match vector distribution | Load data first and re-evaluate |
| Creating only a vector index | Metadata filters remain slow | Create payload/scalar indexes on key fields |
| Indexing every metadata field | Wastes RAM, disk, and update cost | Select fields based on query patterns |
| Ignoring filter selectivity | Recall and returned count drop under filters | Benchmark realistic filters and use filter-aware indexes |
| Forcing the entire index into RAM without capacity | OOM, swapping, or tail latency spikes | Use suitable quantization/on-disk/DiskANN |
| Rebuilding indexes during peak hours | CPU, RAM, and I/O disrupt production queries | Schedule and roll out in a controlled manner |
| Assuming Spring AI picks the optimal index automatically | Backend runs unsuitable default settings | Manage indexes at the backend layer and benchmark |
| Thinking indexes reduce embedding API costs | Misjudges total RAG cost | Separate embedding, vector search, reranking, and LLM costs |

## Key takeaways

- Exact search compares against the entire candidate set and serves as the ground-truth baseline; ANN uses an index to reduce work at the potential cost of recall.
- Vector indexes simultaneously affect latency, throughput, RAM, disk, build time, ingestion, and maintenance.
- HNSW typically fits high-recall needs with sufficient memory; IVF lets you control scanned clusters; DiskANN and quantization address memory limits in different ways.
- Metadata/payload/scalar indexes speed up filtering and must be evaluated alongside vector indexes.
- Qdrant uses HNSW for dense vectors and payload indexes; Milvus offers multiple vector/scalar indexes; pgvector supports HNSW and IVFFlat alongside exact search.
- Spring AI provides `VectorStore` and `SearchRequest`; index types and parameters are mostly managed by the backend.
- Indexes do not directly reduce query embedding generation or LLM answer generation costs.
- Select an index via benchmarks covering exact baseline, Recall@K, p95/p99, QPS, RAM, disk, build time, and ingestion throughput.

## References

- [pgvector – Indexing](https://github.com/pgvector/pgvector#ivfflat): exact search, HNSW, IVFFlat, and build/query parameters.
- [Qdrant – Indexing](https://qdrant.tech/documentation/manage-data/indexing/): dense vector HNSW, payload indexes, filterable HNSW, and sparse indexes.
- [Qdrant – Optimizer](https://qdrant.tech/documentation/ops-optimization/optimizer/): segments, indexing thresholds, and background optimizer.
- [Milvus – Index Explained](https://milvus.io/docs/index-explained.md): role of indexes, build costs, memory, and recall.
- [Milvus – In-memory Index](https://milvus.io/docs/index.md): FLAT, IVF, HNSW, and quantization.
- [Milvus – IVF_FLAT](https://milvus.io/docs/ivf-flat.md): nlist and nprobe.
- [Milvus – HNSW](https://milvus.io/docs/hnsw.md): M, efConstruction, and ef.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, SearchRequest, and Document retrieval.
