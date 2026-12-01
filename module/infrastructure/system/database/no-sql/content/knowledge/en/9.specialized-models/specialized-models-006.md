# Approximate Vector Indexes, Recall Accuracy, and Cost

When looking up a document by `documentId`, a database can perform a direct key lookup. However, when a user asks **“Which documents have content close to this question?”**, no simple key captures the full meaning of the query. A common solution is to transform text, images, or other objects into **embedding vectors** and search for nearby vectors in a high-dimensional space.

When a system holds millions of vectors, computing distances from a query to **every** vector consumes substantial compute and memory bandwidth. NoSQL databases specialized for vector search typically implement **Approximate Nearest Neighbor (ANN)** indexes to reduce the amount of data examined.

ANN can make queries faster and cheaper, but it does not guarantee returning every exact `k` nearest neighbor under the chosen metric. Therefore, when designing a semantic search application, you must understand three things together:

1. **How are approximate vector indexes organized and queried?**
2. **How is retrieval accuracy (*recall*) measured, and how does it differ from business relevance?**
3. **How do latency, CPU, RAM, storage, index building, and data updates trade off against recall?**

This lesson explains these concepts through an end-to-end example, compares common index families, provides an experimental script, and outlines a workflow for choosing configurations for real workloads.

## 1. Problem Statement: Finding Semantically Similar Documents in a Knowledge Base

Suppose an internal Q&A system holds **1 million document chunks**. Each chunk is represented by an embedding model as a vector of **768 floating-point numbers**:

~~~json
{
  "id": "doc-2026-00042#chunk-03",
  "tenantId": "org-a",
  "documentId": "doc-2026-00042",
  "title": "Refund Process",
  "text": "Refund requests are reviewed after...",
  "embeddingModel": "embedding-model-v1",
  "embedding": [0.012, -0.083, 0.041, 0.097]
}
~~~

The `embedding` field shows only **4 numbers for illustration**; in the real data for this scenario, it has all 768 elements. The model name is likewise a placeholder. Vectors being compared meaningfully must be produced with **the same compatible representation configuration**.

When a user asks:

> “How do we process a refund request after an order is canceled?”

The application generates a vector for the query, then searches for the closest document vectors. The retrieved chunks can serve as search results or as context for a RAG (*retrieval-augmented generation*) system.

~~~mermaid
flowchart LR
    A["Documents"] --> B["Split into chunks"]
    B --> C["Embedding model"]
    C --> D["Vectors + ID + metadata"]
    D --> E["ANN index"]
    Q["User question"] --> F["Query embedding"]
    F --> E
    E --> G["Nearest candidates"]
    G --> H["Permission filter, fetch content, rerank if needed"]
    H --> I["Return results or pass to RAG"]
~~~

A search workload may carry these constraints:

| Attribute | Illustrative value | Impact on design |
| --- | --- | --- |
| Vector count | 1,000,000, projected to grow to 10,000,000 | Memory, sharding, index build time |
| Dimensionality | 768 | Storage and distance computation cost |
| Data type | Float32 | 4 bytes per dimension before overhead |
| Result count | `topK = 10` | Number of neighbors to return |
| Mandatory filters | `tenantId`, document access permissions | Correctness and security |
| Response time | Product-specific p95 target | Search effort settings and hardware sizing |
| Update frequency | Daily inserts, edits, and deletes | Freshness, index updates/rebuilds |

These values are **assumptions for explaining methodology**, not default specs of any vector database product.

## 2. From Embeddings to Distance Between Two Vectors

### 2.1. Embedding Vectors

An embedding is an array of numbers:

\[
\mathbf{x} = (x_1, x_2, \ldots, x_d)
\]

Where `d` is the dimensionality. An embedding model is trained so semantically related objects lie near one another under a corresponding metric.

Two-dimensional intuition:

~~~text
Document A: (0.9, 0.1)
Document B: (0.8, 0.2)
Document C: (-0.7, -0.5)
Query Q:    (1.0, 0.0)
~~~

Geometrically, A and B are closer to Q than C. In practice, a vector has hundreds or thousands of dimensions; 2D sketches cannot capture exact semantic proximity.

### 2.2. Common Metrics

**Euclidean distance (L2):**

\[
d_{L2}(\mathbf{q},\mathbf{x}) =
\sqrt{\sum_{i=1}^{d}(q_i-x_i)^2}
\]

The **smaller** the distance, the closer the vector.

**Dot product / inner product:**

\[
s_{\mathrm{dot}}(\mathbf{q},\mathbf{x}) =
\sum_{i=1}^{d} q_i x_i
\]

When used as a similarity score, **larger** values are better. Vector magnitude affects the dot product score.

**Cosine similarity:**

\[
s_{\cos}(\mathbf{q},\mathbf{x}) =
\frac{\mathbf{q}\cdot\mathbf{x}}
{\|\mathbf{q}\|_2 \|\mathbf{x}\|_2}
\]

Cosine measures similarity in **direction**, independent of magnitude. Cosine distance is often expressed as `1 - cosine_similarity`, though APIs vary in how returned scores are defined.

| Metric | Optimizes for | Watch out for |
| --- | --- | --- |
| L2 | Smallest distance | Sensitive to both direction and magnitude |
| Dot product | Largest inner product | High-norm vectors can dominate |
| Cosine | Angle between vectors | Zero-norm vectors must be handled; verify normalization |

**Key consequence:** choosing the wrong metric changes neighbor ordering, even with a well-built ANN index. The metric must match the embedding model and application objective.

### 2.3. Vector Normalization

For any non-zero vector, L2 normalization:

\[
\hat{\mathbf{x}} = \frac{\mathbf{x}}{\|\mathbf{x}\|_2}
\]

scales the vector to norm 1. When both query and document vectors have norm 1:

\[
\hat{\mathbf{q}}\cdot\hat{\mathbf{x}}
= \operatorname{cosine}(\mathbf{q},\mathbf{x})
\]

and:

\[
\|\hat{\mathbf{q}}-\hat{\mathbf{x}}\|_2^2
= 2 - 2(\hat{\mathbf{q}}\cdot\hat{\mathbf{x}})
\]

Therefore, **on normalized vectors**, ranking by cosine, dot product, and L2 yields the same ordering barring numerical differences. Never extend this conclusion to unnormalized or invalid vectors. If one library auto-normalizes and another does not, benchmarks must enforce identical normalization for fair comparisons.

## 3. Exact Search (Exact kNN) vs. Approximate Search (ANN)

### 3.1. Exact kNN

Given query `q`, `N` stored vectors `x1 ... xN`, and `k = 10`, **exact k-nearest neighbors** computes the metric score against every eligible candidate and selects the top 10.

~~~text
INPUT: query vector q, dataset X, result count k

scores = []
FOR each vector x IN X:
    scores.ADD(distance_or_similarity(q, x))

RETURN top k items according to the chosen metric
~~~

When each vector has `d` dimensions, scoring all `N` vectors requires arithmetic work roughly proportional to:

\[
O(Nd)
\]

This excludes top-`k` selection, metadata filtering, memory/disk reads, and network transfer. When `N` is large, scanning every vector per query becomes a bottleneck even with fast vectorized CPU/GPU operations.

Exact kNN still has real strengths:

- Returns the **exact top-`k` by metric** over the evaluated set, within floating-point precision.
- Requires no tuning of approximation knobs.
- Serves as the **ground truth** for evaluating ANN.
- Can be fast enough for small datasets, tightly filtered subsets, or batch workloads on suitable hardware.

Never assume ANN always beats exact search: if filtering narrows candidates down to 200 vectors, exact scoring over 200 items can be simpler and faster than maintaining a large ANN structure.

### 3.2. ANN

Instead of computing distances to all vectors, ANN uses an index structure to prioritize regions or paths likely to hold the nearest neighbors.

~~~mermaid
flowchart TD
    Q["Query vector q"] --> S{"Search method"}
    S -->|Exact| A["Score all eligible candidates"]
    S -->|ANN| B["Select promising regions/edges/candidates"]
    B --> C["Score smaller candidate set"]
    A --> D["Exact top-k"]
    C --> E["Approximate top-k"]
    E --> F["Compare against exact to measure recall@k"]
~~~

The target benefit is **lower latency or higher throughput within bounded resources**. The trade-off is that the subset ANN inspects may miss one or more vectors from the exact top-`k`.

How much accuracy is lost depends on the algorithm, parameters, vector distribution, metric, dimensionality, filters, and query budget. No universal “ANN is 95% accurate” number applies across datasets and configurations.

## 4. Common Vector Index Families

Many indexing methods exist; three key families for understanding trade-offs are **HNSW neighborhood graphs**, **IVF clustering**, and **PQ/quantization compression**. Some engines combine techniques or optimize for SSD/GPU.

### 4.1. HNSW: Searching via Neighborhood Graphs

**Hierarchical Navigable Small World (HNSW)** builds a multi-layer graph. Each vector is a node; edges link to neighboring vectors according to graph construction rules.

During a query, search typically starts at a sparse upper layer, navigates toward promising regions, and descends into denser lower layers to expand candidate neighbors.

~~~mermaid
flowchart TD
    Q["Query vector"] --> L2["Top layer: few nodes, find nearby region"]
    L2 --> L1["Middle layer: refine navigation"]
    L1 --> L0["Bottom layer: expand candidates"]
    L0 --> TOP["Select k best neighbors found"]
~~~

Parameters commonly exposed in HNSW libraries:

| Parameter | Role | Effect of increasing it |
| --- | --- | --- |
| `M` | Bounds/guides neighbor links per node during graph construction | Can improve search paths at higher RAM and build-time cost |
| `efConstruction` | Candidate list size when inserting vectors into the index | Can improve graph quality while slowing down builds |
| `efSearch` or `ef` | Candidate list size maintained during query search | Usually improves recall while increasing CPU and latency |

Exact names and semantics vary across HNSWlib, Faiss, vector databases, and ANN-enabled engines. Do not equate `M` literally to the exact physical edge count on every node; HNSW has multiple layers and specific linking heuristics.

**Typical strengths:** strong recall at low latency across many workloads, tunable at query time, well suited when the index fits in memory or matching architectures.

**Trade-offs:** significant memory overhead for graph edges and vectors, notable build times, and heavy updates/deletes or fragmentation may require tuning or rebuilding depending on the engine.

### 4.2. IVF: Searching Within Nearby Clusters

An **Inverted File Index (IVF)** partitions vector space into clusters/lists represented by centroids. At query time:

1. Identify the centroids closest to the query vector.
2. Inspect only the vector lists belonging to those selected clusters.
3. Score candidates and select top-`k`.

~~~text
All vectors
  ├── Cluster 0: x1, x8, x20, ...
  ├── Cluster 1: x2, x3, x31, ...
  ├── Cluster 2: x4, x19, ...
  └── Cluster N: ...

Query q
  -> pick a few clusters near q
  -> score vectors inside those clusters
  -> take top-k
~~~

Two common parameters:

- **`nlist`**: number of clusters/lists created.
- **`nprobe`**: number of clusters probed during a query.

With low `nprobe`, queries run faster because fewer vectors are scanned, though neighbors sitting across cluster boundaries may be missed. Raising `nprobe` generally raises recall at higher compute and read cost.

**IVF-Flat** stores full vectors in each list. **IVF-PQ** pairs clustering with compressed vector codes to save memory, adding approximation error to distance calculations.

IVF typically requires a **centroid training** step on a representative vector sample. If data distribution shifts markedly over time, stale centroids degrade quality and call for retraining/rebuilding.

### 4.3. PQ and Quantization Methods

A `d`-dimensional Float32 vector uses roughly `4d` bytes for raw numbers. At scale, storing raw vectors alone can consume tens of gigabytes before indexing overhead.

**Product Quantization (PQ)** splits each vector into subvectors and encodes each subvector as an ID pointing to a codebook centroid. Instead of storing full Float32 values, the engine stores compact code sequences.

Illustrative example:

~~~text
Original 768-dim Float32 vector:
  768 × 4 = 3,072 bytes/vector

Split into 96 subvectors, 256 codes each:
  96 × 1 byte = 96 bytes of codes/vector
~~~

This compares **raw vector payloads vs. pure PQ codes**, excluding codebooks, IDs, centroids, residual vectors, metadata, graph layers, or replicas. PQ drastically shrinks memory/scan size, yet distances computed on compressed codes are **estimates** of true distances.

Related storage/compute options:

| Storage/compute form | Meaning | Trade-off |
| --- | --- | --- |
| Float32 | Full vector, 4 bytes/dim | Accurate scoring, high RAM/storage cost |
| Float16 | ~2 bytes/dim | Smaller footprint, minor numerical error, engine-dependent |
| Scalar quantization (e.g., int8) | Quantizes each dimension individually | Saves memory with slight similarity error |
| Product quantization | Encodes subvectors via codebooks | Stronger compression in some setups, approximate scoring |
| PQ + rerank | Fetch candidates via codes, rescore with full vectors | Improves final recall; must store/read full vectors for reranking |

Quantization is not merely “file compression”: it can **reorder neighbors** because approximate distances shift scores. For high-precision needs, measure ANN traversal loss and quantization error separately.

### 4.4. SSD-Optimized and Hybrid Index Structures

When datasets exceed RAM, some ANN architectures keep lightweight navigation structures in memory while storing vectors/lists on SSD, using caching and prefetching to reduce random I/O.

**Disk-based ANN** designs trade off:

- Less RAM in exchange for more I/O and dependence on SSD latency.
- Potentially longer build and compaction/optimization phases.
- Sensitivity to cache hit rates, concurrency, and hardware traits.

No single HNSW, IVF-PQ, or disk-based ANN configuration wins every workload. The table below summarizes typical design tendencies:

| Option | Typical strengths | Costs/risks to measure |
| --- | --- | --- |
| Exact Flat | Exact baseline, simple implementation | Must score many vectors per query |
| HNSW | High recall via graph navigation | RAM for graph, build time, update maintenance |
| IVF-Flat | Clustered search tuned via `nprobe` | Cluster quality, larger scans as `nprobe` rises |
| IVF-PQ | Balances ANN speed and vector compression | Quantization error, codebook training, rerank cost |
| Disk-based ANN | Capacity well beyond available RAM | I/O latency, caching, storage operations |

## 5. Retrieval Accuracy: What Is Recall@k?

When evaluating **nearest-neighbor retrieval accuracy**, compare ANN output against the exact top-`k` under **the exact same vectors, metric, dataset, and filter constraints**.

Let:

- `G_k(q)`: set of IDs of the `k` nearest neighbors from exact search for query `q`.
- `A_k(q)`: set of IDs of the `k` results returned by ANN for the same query.

When both evaluate the same eligible set and return `k` items:

\[
\operatorname{Recall@k}(q)
= \frac{|G_k(q) \cap A_k(q)|}{k}
\]

### 5.1. Recall@10 Calculation Example

Exact top-10 set:

~~~text
Ground truth:
  A, B, C, D, E, F, G, H, I, J
~~~

ANN results:

~~~text
ANN:
  A, B, C, D, E, F, G, H, X, Y
~~~

The two sets share **8 IDs**, so:

\[
\operatorname{Recall@10} = \frac{8}{10} = 0.8 = 80\%
\]

If another query matches all 10/10 IDs, recall is 100%. If ANN returns the exact 8 matching IDs in a different order than ground truth, **set-based Recall@10 is still 80%**: this metric measures **how many true neighbors were found**, not their internal rank order within top-`k`.

### 5.2. Mean Recall Across a Query Suite

For `Q` representative queries:

\[
\operatorname{MeanRecall@k}
= \frac{1}{Q}
  \sum_{i=1}^{Q} \operatorname{Recall@k}(q_i)
\]

Beyond the mean, inspect the **per-query recall distribution**:

- Do easy queries score high while hard queries drop low?
- Do small tenants behave differently from large tenants?
- Do heavily filtered metadata queries suffer recall drops?
- Do rare languages or niche topics get lower recall?

A 95% average recall can easily mask a critical query segment scoring only 50%.

### 5.3. Name the “Accuracy” Metric Properly

**ANN Recall@k does not mean “95% correct answers.”** It only compares **the approximate index's hits against exact kNN under the chosen distance metric**.

There are at least three distinct quality layers:

| Layer | Question | How to evaluate |
| --- | --- | --- |
| **ANN accuracy** | Did the index find the exact metric neighbors? | Recall@k against exact kNN |
| **Retrieval relevance** | Are the vector-nearest chunks useful to the reader? | Relevance labels, Precision@k, nDCG, MRR, Recall over relevant docs |
| **Application/RAG quality** | Is the final answer accurate and grounded? | Ground-truth Q&A sets, citation checks, expert review |

A poor embedding model can return exact top-10 matches that are **irrelevant**, even with ANN Recall@10 = 100%. Conversely, an ANN query that misses one exact neighbor yet retrieves another helpful chunk can still satisfy the user.

Therefore, measure both **ANN recall** to tune the index structure and **relevance/answer quality** to validate business value.

### 5.4. Edge Cases to Standardize Before Measuring

- **Ties:** if multiple vectors sit at identical distance on the top-`k` boundary, multiple valid top-`k` sets exist. Define tie-breaking rules or tie-aware evaluation.
- **Fewer than k eligible candidates:** define the denominator explicitly, e.g., `min(k, N_eligible)`, so narrow filters are not mis-scored.
- **Duplicate IDs:** normalize results to the target entity ID; chunk IDs and document IDs are not always the same evaluation unit.
- **Mutating data:** exact and ANN runs must evaluate the same snapshot/window, or inserts/deletes will skew recall.
- **Mismatched metrics:** never compare cosine exact search against unnormalized dot-product ANN.
- **Post-processing:** when using a reranker, measure raw ANN recall separately from post-rerank ordering quality.

## 6. Recall, Latency, and Cost Form a Trade-Off Curve

You can usually raise recall by **inspecting more candidates**, at the cost of higher compute and potentially higher latency.

In HNSW:

~~~text
Low efSearch
  -> fewer candidates expanded
  -> typically faster queries
  -> may miss more exact neighbors

High efSearch
  -> more candidates expanded
  -> recall typically rises
  -> CPU and latency typically rise
~~~

In IVF:

~~~text
Low nprobe  -> probe fewer clusters -> faster, potentially lower recall
High nprobe -> probe more clusters  -> higher recall, higher resource cost
~~~

### 6.1. Hypothetical Parameter Table

Suppose a team benchmarks HNSW on their vector dataset and observes these **purely illustrative** numbers:

| `efSearch` | Mean Recall@10 | p95 latency/query | CPU/query (relative) |
| ---: | ---: | ---: | ---: |
| 20 | 0.82 | 12 ms | 1.0× |
| 50 | 0.93 | 22 ms | 1.8× |
| 100 | 0.97 | 39 ms | 3.1× |
| 200 | 0.99 | 73 ms | 5.7× |

These numbers **are not measured benchmarks from this lesson**, nor are they guarantees for HNSW. They illustrate how to tabulate real measurements.

If requirements specify `Recall@10 >= 0.95` and `p95 <= 50 ms`, setting 100 in this illustrative table looks viable; 50 misses recall, while 200 blows the latency budget. You must also factor in throughput, RAM cost, tail latency, freshness, and burst headroom.

### 6.2. The Pareto Frontier

Configuration **A dominates B** if A achieves at least B's quality while costing no more across the evaluated criteria, and strictly beats B on at least one criterion. Non-dominated configurations form the **Pareto frontier**.

For instance, if one configuration hits Recall@10 = 0.95 in 20 ms while another also hits 0.95 in 40 ms using more RAM, the second configuration is unattractive absent some other operational advantage.

Never optimize recall blindly while ignoring cost; equally, never minimize latency blindly while dropping key results without measuring application impact.

## 7. Analyzing Storage and RAM Cost

### 7.1. Raw Vector Footprint

With `N` vectors, `d` dimensions, and `b` bytes per dimension:

\[
S_{\text{raw}} = N \times d \times b
\]

For 1 million 768-dimensional Float32 vectors:

~~~text
N = 1,000,000
d = 768
b = 4 bytes

S_raw = 1,000,000 × 768 × 4
      = 3,072,000,000 bytes
      ≈ 3.072 GB (decimal)
      ≈ 2.861 GiB (binary)
~~~

Scaling up to **10 million vectors** with the same dimensions and format:

~~~text
10,000,000 × 768 × 4
  = 30,720,000,000 bytes
  ≈ 30.72 GB
  ≈ 28.61 GiB
~~~

This is only **raw vector payload**, not total RAM demand or full system footprint.

### 7.2. Additional Components to Add

A fuller estimate:

~~~text
Per-replica footprint ≈
    stored vectors
  + ANN structures (graph edges / centroids / posting lists / codebooks)
  + IDs and metadata
  + secondary/filter indexes
  + text/object payloads if co-located
  + engine and allocator overhead
  + headroom for updates, compaction, and rebuilds

Cluster footprint ≈
    sum across all shards and replicas
  + snapshots/backups per policy
  + operational and temporary scratch overhead
~~~

For example, if each replica holds full Float32 vectors and there are **3 full replicas**, raw vectors alone total:

~~~text
3 × 3.072 GB = 9.216 GB
~~~

Systems may also keep vectors in multiple formats (raw plus quantized), or keep indexes in RAM while holding full vectors on SSD. Hence **vector bytes × replica count is insufficient for RAM sizing**. Check the specific architecture and resident-memory / working-set metrics.

### 7.3. HNSW Graph Overhead

Beyond vectors, HNSW stores neighbor adjacency lists and navigation metadata. A very rough back-of-the-envelope estimate:

~~~text
Graph edges ≈ vector count × average stored edges × bytes per reference
~~~

Illustrative calculation: `1,000,000 × 16 × 8 = 128,000,000 bytes` assuming an average of 16 references at 8 bytes each. This is **not a real HNSW memory formula**: multiple layers, allocator alignment, internal structures, metadata, and link degrees all add up. Use it to see how edge count drives RAM, not to size hardware directly.

### 7.4. Quantized Code Footprint

With PQ using 96 subvectors and 8-bit codes per subvector:

~~~text
PQ codes for 1,000,000 vectors = 1,000,000 × 96 bytes
                               = 96,000,000 bytes
                               ≈ 91.55 MiB
~~~

Compared to **3,072,000,000 bytes** for raw Float32, the codes are dramatically smaller. However, if the system retains full vectors for reranking or export, that full-vector storage still lives somewhere.

### 7.5. Storage Cost Depends on Freshness and Lifecycle

If an index must be rebuilt while the old generation serves traffic, you may need capacity for **two index generations** during transition. Heavy updates and deletes introduce tombstones, fragmentation, delta tables, or merge/rebuild memory spikes.

A setup with “just enough RAM at steady state” often fails during **rolling rebuilds, traffic spikes, failovers, or replica replacements**.

## 8. CPU Cost, Build Time, and Index Updates

ANN typically reduces query-time work by doing extra work **before queries arrive**:

| Phase | Work performed | Potential costs |
| --- | --- | --- |
| Embedding | Convert data and queries into vectors | CPU/GPU, embedding API, preprocessing |
| Train index | Learn IVF centroids / PQ codebooks | CPU/GPU, training sample, training time |
| Build/add | Insert vectors into graph/list structures | CPU, RAM, I/O, higher ingestion lag |
| Query | Locate candidates and score distances | CPU/GPU, RAM/SSD, request latency |
| Filter + rerank | Filter ACLs/metadata, rescore candidates | CPU, source reads, higher processing time |
| Update/delete | Replace vectors, mark deletes, update index | Fragmentation, visibility lag, rebuild cost |
| Replicate/backup | Maintain multiple replicas and restore | Storage, network, recovery time |

High `efConstruction` or large centroid counts can **slow index builds**, trading build effort for better search efficiency on certain workloads. Measure **initial build time** and **sustained update throughput**, not just steady-state query latency.

### 8.1. Read-Heavy vs. Write-Heavy Workloads

An index great for a **mostly static document corpus** may struggle if tens of thousands of vectors are replaced every second. Ask:

- Does the engine support direct **online insertion**?
- On delete, do vectors vanish immediately or only get marked deleted?
- Are embedding updates in-place mutations or delete-plus-insert?
- Does the index need periodic rebuilds to preserve quality/speed?
- Are new writes searchable immediately or after a lag?

HNSW implementations handle deletes differently across libraries; IVF/PQ may need retraining as embedding distributions drift. Never infer **real-time update** capability solely from an algorithm's name.

### 8.2. Upgrading an Embedding Model Reshapes the Entire Space

Suppose a system upgrades from `embedding-model-v1` to `embedding-model-v2`. Even with identical 768 dimensions, new vectors **are not automatically comparable** with old vectors.

A migration workflow typically requires:

1. Tracking the embedding model version alongside documents and indexes.
2. Re-embedding all data with the new model.
3. Building a new-generation index while keeping the old index serving traffic as needed.
4. Running recall and retrieval quality evaluations on representative queries.
5. Cutting query traffic over to the new model per plan while monitoring quality.
6. Retiring the old index once safe and compliant with data policies.

Putting vectors from two incompatible models into the same index produces meaningless distances, even if the engine accepts matching dimensions.

## 9. Metadata Filters Alter Recall and Cost

In a multi-tenant knowledge base, a query commonly requires:

~~~text
tenantId = "org-a"
AND visibility = "PUBLIC_OR_AUTHORIZED"
AND language = "vi"
~~~

The index must return vectors **close to the query while satisfying every filter**.

### 9.1. Pre-Filter vs. Post-Filter

Two conceptual approaches:

**Pre-filter (filter beforehand / inline during search):**

~~~text
1. Identify the vector subset matching valid tenant/language/permissions.
2. Find the nearest top-k within that eligible set.
~~~

**Post-filter (filter after fetching candidates):**

~~~text
1. ANN retrieves candidate neighbors across a broader set.
2. Drop candidates failing the predicates.
3. Return remaining candidates.
~~~

In practice, many engines use **in-traversal filtering**, bitsets, tenant partitions/shards, or hybrid pre/post strategies. The labels above simply contrast the two extremes.

### 9.2. Risk of Under-Filled Results with Post-Filtering

Suppose only **1% of vectors** belong to the authorized tenant. Global ANN fetches 10 nearest neighbors and then filters by tenant. Perhaps 0 or 1 candidate survives, even though plenty of valid matches exist inside that tenant.

To still return `topK = 10`, you can fetch more initial candidates (*overfetch*)—say 100, 500, or more. Yet overfetching raises CPU, temporary memory, and latency, and **still does not guarantee** full results when subsets are tiny or vectors are skewed.

**The valid ground truth for filtered search** is exact kNN **evaluated strictly over the permitted subset**. Comparing filtered ANN top-10 against unfiltered global exact top-10 is an apples-to-oranges measurement.

### 9.3. Permission Filtering Is Mandatory

Regardless of whether the index uses pre-filtering or post-filtering internally, the API **must return only content and metadata the caller is authorized to view**. Never send unauthorized document IDs, titles, or snippets to the client for client-side filtering.

If permissions can change between index build and query time, enforce serving-time authorization checks with consistent policies. ANN recall never outweighs preventing cross-tenant data leaks.

### 9.4. Partitioning or Sharding by Tenant?

For small tenants, store multiple tenants in one shared index with attribute filtering. For huge tenants or strict isolation requirements, consider dedicated partitions/indexes. Trade-offs:

| Strategy | Benefits | Costs/risks |
| --- | --- | --- |
| Shared index, metadata filters | Easy resource sharing, fewer tiny indexes | Very selective filters can hurt latency and recall |
| Per-tenant indexes | Clear isolation and routing | Many indexes, operational and allocation overhead |
| Controlled grouping/sharding | Balances isolation and scale | Complex fan-out, routing, and top-k merging |

Avoid creating thousands of tiny indexes holding very few vectors each if management overhead skyrockets. Size partitions according to actual tenant distributions.

## 10. Reranking and Hybrid Search

ANN excels at **candidate generation**, though final ordering may not yet be optimal for users.

A common pipeline:

~~~text
Question
  -> embed
  -> ANN top-100
  -> enforce permission filters
  -> rerank top-100 with a richer model/metric
  -> return top-10 for display or RAG context
~~~

**Full-vector reranking:** with a PQ-compressed index, retrieve 100 candidates via codes and rescore them accurately using original vectors. This improves ordering **among retrieved candidates**, though it cannot recover a great vector that ANN missed during candidate retrieval.

**Semantic reranking:** a cross-encoder or relevance model scores *query–passage* pairs more deeply. Per-pair compute is much higher than vector distance, so it runs only on a small candidate pool.

**Hybrid search:** combines vector search with keyword/BM25 retrieval. For example:

- “how to handle a refund request” benefits from semantics and ANN.
- Queries with exact error code `ERR-4027` or contract numbers benefit strongly from keyword search.
- Combining branches can use score normalization, weighted fusion, or Reciprocal Rank Fusion (RRF), depending on the system.

Adding branches, candidates, or rerankers raises pipeline cost. Measure **end-to-end latency and actual quality**, not just raw vector-index latency.

## 11. Python Lab: Building HNSW and Measuring Recall@10

To observe how recall shifts with `efSearch`, compare HNSW against exact kNN on **the exact same test vectors**.

This lab uses:

- `numpy` to generate vectors, normalize them, and compute exact top-`k`.
- `hnswlib` to build the HNSW index and query it.
- `time.perf_counter` for in-process timing.

**This practice script is meant to be run in your learning environment; record real measurements from your own machine.** Vectors are randomly generated to demonstrate index measurement and do not represent real document embedding distributions.

### 11.1. Installation

With Python 3.10+:

~~~bash
python -m pip install numpy hnswlib
~~~

`hnswlib` includes compiled native code; some operating systems require build tools or compatible prebuilt wheels.

### 11.2. Evaluation Script

Create `ann_recall_lab.py`:

~~~python
import time
import numpy as np
import hnswlib

SEED = 42
N = 20_000
DIM = 128
QUERY_COUNT = 100
K = 10

rng = np.random.default_rng(SEED)


def unit_normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)


# Float32, same dimensionality; vectors have norm ~1.
base = unit_normalize(
    rng.normal(size=(N, DIM)).astype(np.float32)
)
queries = unit_normalize(
    rng.normal(size=(QUERY_COUNT, DIM)).astype(np.float32)
)

# Exact top-k by cosine:
# Because all vectors are normalized, dot product gives the same ranking.
exact_start = time.perf_counter()
scores = queries @ base.T
exact_ids = np.argsort(-scores, axis=1)[:, :K]
exact_ms = (time.perf_counter() - exact_start) * 1000

# HNSW index with the same metric.
index = hnswlib.Index(space="cosine", dim=DIM)
build_start = time.perf_counter()
index.init_index(
    max_elements=N,
    M=16,
    ef_construction=200,
    random_seed=SEED,
)
index.add_items(base, np.arange(N), num_threads=1)
build_seconds = time.perf_counter() - build_start

print(f"Vectors: {N}, dim: {DIM}, queries: {QUERY_COUNT}, k: {K}")
print(f"Exact total for {QUERY_COUNT} queries: {exact_ms:.1f} ms")
print(f"HNSW build: {build_seconds:.2f} s")


for ef in (10, 40, 120):
    index.set_ef(ef)
    query_recalls = []
    query_latencies_ms = []

    for i, q in enumerate(queries):
        started = time.perf_counter()
        labels, distances = index.knn_query(
            q.reshape(1, -1),
            k=K,
            num_threads=1,
        )
        latency_ms = (time.perf_counter() - started) * 1000
        query_latencies_ms.append(latency_ms)

        ground_truth = set(exact_ids[i].tolist())
        ann_results = set(labels[0].tolist())
        query_recalls.append(len(ground_truth & ann_results) / K)

    print(
        f"ef={ef:3} | "
        f"mean_recall@{K}={np.mean(query_recalls):.3f} | "
        f"mean_ms={np.mean(query_latencies_ms):.3f} | "
        f"p95_ms={np.percentile(query_latencies_ms, 95):.3f}"
    )
~~~

Run:

~~~bash
python ann_recall_lab.py
~~~

### 11.3. Reading the Output

The script prints:

~~~text
Vectors: 20000, dim: 128, queries: 100, k: 10
Exact total for 100 queries: ...
HNSW build: ... s
ef= 10 | mean_recall@10=... | mean_ms=... | p95_ms=...
ef= 40 | mean_recall@10=... | mean_ms=... | p95_ms=...
ef=120 | mean_recall@10=... | mean_ms=... | p95_ms=...
~~~

The `...` placeholders **must be replaced with actual values observed when running**; no fixed values hold across machines. Higher `ef` generally tends to raise recall and query time, though small random samples, warmup, caches, and system jitter can cause minor non-monotonic variations.

Key takeaways from the script:

1. **Exact ground truth** is computed via `queries @ base.T` on normalized vectors.
2. **ANN uses `space="cosine"`**, matching the exact ranking objective.
3. **Vector IDs are assigned deterministically** from `0` to `N-1` so ID sets can be compared.
4. **`ef` varies at query time** while the graph structure and vectors remain fixed.
5. Timings measure **in-process HNSW queries only**, excluding HTTP, metadata queries, network, filtering, storage services, or rerankers.

### 11.4. Limitations of This Experiment

- Vectors are randomly generated and lack the clustering, skew, or correlations of real document embeddings.
- 20,000 128-dimensional vectors is far smaller than 1 million 768-dimensional vectors in our business scenario.
- There are no concurrent inserts/deletes during queries, and no tenant filters.
- Single-threaded single-query timing does not model multi-client concurrency.
- No exact RAM footprint is recorded; at larger scales, measure process resident/peak memory.
- Comparing `numpy` exact search against `hnswlib` ANN is not an apples-to-apples hardware optimization benchmark for product selection, because their execution models differ.

This script is meant to **teach how to measure Recall@k and the effect of efSearch**, not to serve as the sole basis for choosing a production engine.

## 12. Extending Experiments: Evaluating IVF and Quantization

For IVF, an analogous experimental workflow:

~~~text
Source vector set
  -> sample representative training set
  -> train centroids (nlist)
  -> add vectors to IVF index
  -> set nprobe
  -> search top-k
  -> compare with exact top-k
  -> record recall, p95, QPS, peak RAM
~~~

To evaluate IVF-PQ, also record **PQ code size**, quantization loss, and reranking impact. A results table should distinguish:

| Scenario | Tuned parameters | Metrics to observe |
| --- | --- | --- |
| Exact Flat | Batch size, CPU/GPU | 100% reference recall, latency, throughput |
| HNSW | `M`, `efConstruction`, `efSearch` | Recall, build time, RAM, latency |
| IVF-Flat | `nlist`, `nprobe` | Recall, cluster balance, train/build time, latency |
| IVF-PQ | `nlist`, `nprobe`, PQ codes | Recall, bytes/vector, latency, rerank cost |
| SSD-backed index | Cache, I/O depth, concurrency | p95/p99, SSD IOPS, RAM, hit rate |

Never compare two configurations under different metrics or different filters and attribute the difference to the algorithm.

## 13. Designing a Production-Representative Benchmark

A useful benchmark must reflect **realistic data, queries, filters, and operational lifecycle**.

### 13.1. Preparing Data

Before building indexes:

- Generate embeddings from **the exact model and version planned for production**.
- Use data deduplicated, cleaned, and chunked under real application rules.
- Retain filterable metadata: `tenantId`, `language`, `documentType`, `visibility`, `updatedAt`.
- Ensure stable IDs and define handling for document edits and deletes.
- Make the dataset large enough to capture large tenants, hot topics, and long/rare records.

**Separate training and evaluation sets when algorithms train centroids/codebooks**, avoiding parameter overfitting to the same query set.

### 13.2. Representative Query Suite

Do not rely solely on random queries. Include:

- Head queries, tail queries, and long queries.
- Exact keyword queries (doc codes, error IDs) alongside semantic prompts.
- Multilingual queries if supported.
- Queries from both large and small tenants.
- Narrowly filtered queries by permissions, doc type, or date.
- Queries that legitimately have zero matching documents.

Collect test queries in compliance with privacy and permissions, then **anonymize or synthesize** appropriately.

### 13.3. Generating Ground Truth

For each query:

1. Determine the **eligible vector set** per filters and snapshot.
2. Score using the **official metric** with sufficient numerical precision.
3. Extract exact top-`k` as ANN ground truth.
4. Save IDs and (if needed) scores/tie-breakers for reproducibility.
5. Measure ANN recall on the exact same dataset and filter policy.

If N is too large for single-machine exact scoring, run batched scoring on CPU/GPU and merge exact per-batch top-`k` lists. Never treat another ANN algorithm as “absolute ground truth” without knowing its own accuracy.

### 13.4. Measuring Quality and Cost Together

A minimal benchmark scorecard:

| Category | Metrics |
| --- | --- |
| ANN quality | Mean Recall@10, p10 per-query recall, fraction of low-recall queries |
| Search latency | p50/p95/p99 end-to-end and index-only search |
| Throughput | QPS across client concurrency levels |
| Search resources | CPU, RAM, disk I/O, network |
| Index footprint | Bytes/vector, total disk/memory footprint, replica count |
| Build/update | Build duration, insert/update/delete throughput, index lag |
| Filter behavior | Recall and latency across metadata selectivity levels |
| Reliability | Errors/timeouts, recovery/failover, write-to-searchable lag |

When measuring QPS, fix a clear **latency SLA**. A system might sustain high QPS while p99 explodes; standalone throughput numbers cannot prove SLA compliance.

### 13.5. Systematic Tuning

A practical procedure:

~~~text
1. Set targets for recall, p95/p99, QPS, RAM, and freshness.
2. Measure an exact baseline on a tractable subset.
3. Select 2–3 index families fitting memory and write constraints.
4. For each family, sweep parameters over a controlled range.
5. Record recall + latency + resource usage at every point.
6. Eliminate configurations violating mandatory constraints.
7. Compare surviving configurations on operational cost.
8. Re-verify at larger scale, narrow filters, and concurrent load.
9. Evaluate end-to-end relevance/RAG quality beyond ANN recall.
10. Roll out via canary and monitor quality over time.
~~~

Changing multiple parameters simultaneously without logging configurations makes it hard to isolate what actually improved results.

## 14. Concrete Problem: Choosing an Index in Three Scenarios

### 14.1. Scenario A — Small Corpus, Narrow Filters

A service holds 50,000 vectors, yet every query always filters down to a subset of 100–500 vectors.

**Considerations:** exact search over the filtered subset may be fast enough and simple to reason about. Global ANN with post-filtering could drop valid documents under tight filters. Maintaining a complex index may not pay off.

### 14.2. Scenario B — Read-Heavy Corpus, Infrequent Updates

A corpus of 5 million chunks serves hundreds of concurrent queries while updating only in daily batches.

**Considerations:** HNSW or another query-optimized ANN fits well if RAM and latency budgets hold; if RAM is tight, evaluate IVF-PQ or SSD-backed designs. Budget for daily build/rebuild time and overlapping old/new index footprints.

### 14.3. Scenario C — Continuous Data Stream

An event-monitoring system inserts and deletes tens of thousands of embeddings per minute while users expect near-immediate searchability after writes.

**Considerations:** examine engine support for online inserts/deletes, index lag, post-mutation quality degradation, delta-index/rebuild mechanisms, and multi-shard costs. An algorithm with great static-index recall may struggle under continuous write churn.

Never choose an index solely from vector count N; **read/write ratio and freshness requirements** shape the architecture equally.

## 15. Common Mistakes

| Claim or practice | Why it can be wrong | Better approach |
| --- | --- | --- |
| “Vector search has Recall@10 = 100%, so answers are definitely right.” | ANN recall measures agreement with exact kNN, not relevance or factuality. | Measure relevance and answer quality separately. |
| “ANN is always faster than exact search.” | Small datasets or narrow filters can run exact search very efficiently. | Benchmark an exact baseline too. |
| “Just crank efSearch up as high as possible.” | CPU, latency, and throughput degrade. | Tune to target recall and resource budget. |
| “Measure recall on global top-10, then apply tenant filters.” | Ground truth does not match the eligible candidate set. | Compute exact top-k on filtered data. |
| “Cosine and dot product are always equivalent.” | Equivalent in ranking only when vectors are properly normalized. | Standardize preprocessing and metric. |
| “Matching dimensions mean vectors from two models are comparable.” | Two embedding spaces may be incompatible. | Track model versions; re-embed and reindex on upgrade. |
| “PQ compresses 32x, so total storage drops 32x.” | IDs, codebooks, graphs, metadata, replicas, and raw vectors still consume space. | Measure total actual footprint. |
| “LIMIT 10 always returns 10 documents after filtering.” | Post-filtering can eliminate most candidates. | Use validated filtered ANN or overfetching. |
| “Index supports DELETE, so stale results vanish immediately.” | Update lag, tombstones, caches, or replicas may delay removal. | Verify freshness and deletion semantics of the engine. |
| “Benchmarking 10,000 random vectors represents production.” | Real data has clusters, tenant skew, hot queries, and complex filters. | Evaluate on representative datasets and realistic load. |

## 16. Practice Exercises

### Exercise 1 — Compute Vector Storage

A system has 2.5 million vectors, 1,024 dimensions, Float32.

1. Compute raw vector bytes.
2. Convert to GB (10^9 bytes) and GiB (2^30 bytes).
3. Compute raw vector storage alone for 2 full replicas.
4. List at least four additional cost components to add before sizing hardware.

### Exercise 2 — Compute Recall@5

~~~text
Exact top-5:  A, B, C, D, E
ANN top-5:    A, C, E, X, Y
~~~

Compute Recall@5, then explain why merely reordering the three matching IDs does not raise recall. If `X` happens to be very helpful to the user, how might business search quality differ from the ANN recall conclusion?

### Exercise 3 — Tuning HNSW

A team tests `efSearch = 20, 50, 100, 200` on the same index and query suite. Design a table tracking mean Recall@10, p95/p99 latency, CPU/query, and QPS. Given constraints `Recall@10 >= 0.96` and `p95 <= 40 ms`, explain how to pick a configuration rather than blindly choosing the largest efSearch.

### Exercise 4 — Tenant Filtering

An index holds 10 million vectors, of which only 0.2% belong to the logged-in tenant. A query requests top-10 strictly for that tenant.

Analyze:

- What happens if global ANN fetches top-10 and post-filters by tenant?
- Why does overfetching not automatically guarantee 10 valid hits?
- Which subset should ground truth be computed over when measuring recall?
- When might a dedicated per-tenant index/shard be helpful?

### Exercise 5 — Upgrading Embeddings

A system migrates from embedding model A to B. Diagram the flow for re-embedding, building the next-generation index, validating quality, and cutting over queries. Explain why mixing vectors from two incompatible models in one index fails.

### Exercise 6 — ANN and RAG

Suppose ANN Recall@10 rises from 0.90 to 0.97, yet the rate of evaluator-approved RAG answers barely changes. Formulate testable hypotheses:

- Are the newly retrieved neighbors genuinely relevant?
- Is chunking losing essential context?
- Is a reranker altering ordering too aggressively?
- Is the prompt actually using the retrieved passages?
- Do errors originate from retrieval or from answer synthesis?

## Conclusion

Approximate vector indexes help systems locate nearby items in embedding space without scoring every vector. **HNSW** navigates a neighborhood graph, **IVF** narrows search to promising clusters, and **PQ/quantization** shrinks footprint by accepting representation error. Techniques can be combined within one engine.

Index selection must weigh three groups of factors simultaneously:

- **Retrieval accuracy:** Recall@k measured against exact kNN under identical metrics, data, and filters; pair with business relevance evaluation because ANN recall is not answer correctness.
- **Query cost:** p95/p99 latency, QPS, CPU, I/O, and concurrency handling, especially under selective filters and hard queries.
- **Lifecycle cost:** vector footprint, index structures, RAM, train/build time, inserts/edits/deletes, rebuilds, replication, and embedding model migrations.

There is no universal “best ANN configuration” for every workload. The right design is the one that **achieves the retrieval quality your application genuinely needs** within **verifiable latency, resource, and operational budgets**.
