# Vector quantization and the trade-off between footprint and accuracy

`EmbeddingModel` typically outputs vectors as 32-bit floating-point numbers (FP32). When a repository holds millions of vectors, the vector data and search indexes can consume substantial RAM, disk space, and read bandwidth. Quantization reduces the number of bits used to represent each component, shrinking memory usage and potentially speeding up comparisons.

In return, quantized vectors only approximate the original vectors. Distances and document rankings can shift, lowering Recall@k or causing some relevant results to be missed. This lesson covers common quantization types, footprint estimation, candidate retrieval and rescoring mechanisms, and backend-specific configuration when using Spring AI `VectorStore`.

## 1. What is vector quantization?

`EmbeddingModel` produces vectors composed of floating-point components. For example, a four-dimensional vector:

~~~text
[0.1274, -0.5831, 0.0318, 0.7442]
~~~

With FP32, each component takes 32 bits, or 4 bytes. Quantization maps these values into a representation with fewer bits, such as FP16, INT8, or a single bit per dimension.

General workflow:

~~~mermaid
flowchart TD
    A["FP32 Embedding"] --> B["Quantizer"]
    B --> C["Compressed vector"]
    C --> D["Index and approximate search"]
    D --> E["Candidate list"]
    E --> F["Rerank with original vectors if available"]
    F --> G["Top-k results"]
~~~

Quantization reduces stored vector size and data-reading cost. It does not reduce embedding dimensionality: a 1536-dimensional vector still has 1536 positions, but each position uses fewer bits or is encoded via a short code.

Distinguish three concepts:

- **Quantization:** reducing bits per component or encoding groups of dimensions using a codebook.
- **Dimensionality reduction:** lowering the number of vector dimensions, such as PCA or an embedding model outputting fewer dimensions.
- **ANN indexing:** organizing an approximate search structure like HNSW or IVF to avoid comparing against every vector.

A system can combine all three, but they solve different problems and must be evaluated independently.

## 2. Estimating vector footprint

With N vectors, D dimensions per vector, and B bytes per dimension, approximate raw size is:

\[
S = N \times D \times B
\]

For a one-bit-per-dimension representation:

\[
S_{bit} = N \times \left\lceil \frac{D}{8} \right\rceil
\]

For example, one million vectors, each with 1536 dimensions:

| Representation | Bits per dimension | Approximate raw size | Relative to FP32 |
|---|---:|---:|---:|
| FP32 | 32 bits | 6.144 GB (5.72 GiB) | 1× |
| FP16 | 16 bits | 3.072 GB (2.86 GiB) | 2× smaller |
| INT8 | 8 bits | 1.536 GB (1.43 GiB) | 4× smaller |
| Binary | 1 bit | 192 MB (183 MiB) | 32× smaller |

These figures cover raw vectors only, excluding metadata, payloads, IDs, HNSW/IVF structures, codebooks, allocator overhead, backups, and replication. Actual database or index size therefore will not shrink by the exact table ratios.

Some backends retain both original vectors and quantized vectors to enable reranking. Total storage then includes both representations. The benefit may lie in reducing what must stay resident in RAM or be read during search, rather than shrinking total storage by the theoretical maximum ratio.

## 3. Common quantization methods

### Floating-point precision reduction: FP32 to FP16

FP16 uses 16 bits to represent each component instead of 32 bits. Vectors keep the same dimensionality, with lower numerical precision.

Advantages:

- Simple to understand and usually alters vector geometry less than aggressive quantization.
- Cuts vector component storage in half.
- May be natively supported by backend data types or indexes.

Limitations:

- Still requires 2 bytes per dimension.
- Very large, very small, or specially distributed values may suffer rounding or range overflow.
- Not every vector store or query path supports FP16 identically.

In pgvector, the `halfvec` type stores half-precision vectors. You can create an expression index casting to `halfvec` to search at lower precision while retaining the original vector column. See [pgvector — Half-Precision Vectors](https://github.com/pgvector/pgvector#half-precision-vectors).

### Scalar quantization: FP32 to INT8

Scalar quantization quantizes each component individually. Instead of keeping 32-bit floats, the system maps values to 8-bit integers, typically using scale and offset or thresholds estimated from the data distribution.

A continuous value is mapped to one of the discrete levels:

~~~text
FP32 value   ->  quantization  ->  INT8/UINT8 code
  0.1274                           143
 -0.5831                            21
  0.0318                           132
  0.7442                           255
~~~

The numbers in this example merely illustrate mapping; they are not computed from a specific scale/offset pair.

Scalar INT8 typically shrinks raw vectors by roughly 4× compared to FP32. Error depends on how the quantization range is chosen, component distributions, and outliers. If the value range is dominated by a few outliers, the remaining values get squeezed into fewer quantization levels.

Qdrant supports scalar quantization with INT8. The `quantile` parameter can exclude a fraction of extreme values from the quantization range; test it on your collection's actual embedding distribution. See [Qdrant — Scalar Quantization](https://qdrant.tech/documentation/quantization/).

### Binary quantization: one bit per dimension

Binary quantization maps each component to a single bit, usually based on the sign of the value:

~~~text
FP32:   [ 0.42, -0.18, 0.05, -0.71, 0.33 ]
Binary: [   1,     0,    1,     0,    1   ]
~~~

Each dimension needs only one bit, making raw vectors roughly 32× smaller than FP32. Distance between binary codes can be computed using Hamming distance, the count of differing bits.

Binary quantization is highly compact but discards magnitude information. Both 0.01 and 4.0 may become bit 1; both -0.01 and -4.0 may become bit 0. Components near 0 are particularly sensitive to sign noise.

This method generally works better for high-dimensional vectors with well-centered distributions. Never enable binary quantization solely for the appealing 32× compression ratio; measure Recall@k and assess whether reranking is required.

### Product quantization (PQ)

Product quantization splits a vector into multiple subvectors. Each subvector is represented by the code of a centroid in a codebook learned from data.

For example, an 8-dimensional vector split into four groups of two dimensions each:

~~~text
Original vector:
[x1, x2 | x3, x4 | x5, x6 | x7, x8]

Each group -> find nearest centroid -> store centroid code

Stored codes:
[c17 | c03 | c91 | c22]
~~~

Instead of storing all floating-point numbers, the system stores short codes. The codebook holds centroids used to approximately decode or estimate distances.

Advantages:

- Can achieve higher compression ratios than scalar quantization.
- Fits very large vector counts where memory is the primary bottleneck.
- Can estimate distances rapidly via lookup tables.

Limitations:

- Requires training or building a codebook from a data sample.
- Quality depends on whether the training sample represents real data.
- Encoding and distance computation are more complex.
- Approximation error can exceed FP16 or INT8, especially if incoming data drifts from the training distribution.

Both Qdrant and Milvus provide Product Quantization options. Milvus describes PQ by splitting vectors into subvectors and encoding via codebooks; some indexes support an FP32 refiner to rerank candidates using higher-precision vectors. See [Milvus — Index Explained](https://milvus.io/docs/index-explained.md).

## 4. Trade-offs between size, speed, and quality

Quantization affects more than data size. It also affects disk reads, RAM residency, distance computation speed, and result ranking.

| Method | Typical raw compression | Information loss | When to test |
|---|---:|---|---|
| FP16 | 2× | Low to moderate, data-dependent | Want memory savings with minimal change |
| Scalar INT8 | 4× | Typically low to moderate | Need lower RAM and faster comparisons |
| Binary 1-bit | 32× | Higher | High-dimensional vectors with oversampling and rescoring |
| Product Quantization | Codebook-dependent, can be very high | Data- and config-dependent | Memory is the primary constraint and tuning is acceptable |

These are experimentation guidelines, not quality guarantees. The same method can behave differently across two embedding models, two languages, or two datasets.

In addition to accuracy, measure:

- Recall@k relative to exact search on original vectors.
- Precision@k, MRR, or nDCG when relevance labels exist.
- p50/p95 latency and throughput.
- Actual RAM footprint of vectors and indexes.
- Disk space, index build time, and update time.
- Cost of reading original vectors during rescoring.
- Increase in candidate count needed to offset quantization error.

## 5. Oversampling and reranking to recover quality

A common way to limit recall loss is to use quantized vectors to fetch more candidates than the final top-k, then recompute distances using original vectors.

For example, if the application needs 10 results:

1. Search over the quantized representation and retrieve 50 candidates.
2. Read the original FP32 vectors for those 50 candidates.
3. Recompute cosine similarity or distance using the primary metric.
4. Re-sort and return the top 10 results.

~~~mermaid
flowchart TD
    A["Query vector"] --> B["ANN on quantized vectors"]
    B --> C["50 candidates"]
    C --> D["Read original FP32 vectors"]
    D --> E["Recompute exact distance"]
    E --> F["Re-sort"]
    F --> G["Top 10"]
~~~

The oversampling factor is the ratio between initial candidates fetched and final results returned. If top-k is 10 and oversampling is 5×, the system pulls 50 candidates before reranking.

Too little oversampling can drop relevant documents in the first pass; reranking cannot recover a candidate that was never retrieved. Excessive oversampling increases reads of original vectors and recomputation cost. Test several levels on a validation set.

Qdrant supports `rescore` to re-evaluate candidates using original vectors and `oversampling` to adjust the initial candidate count. Specific options depend on Qdrant version and query method. See [Qdrant — Quantization Search Parameters](https://qdrant.tech/documentation/quantization/).

## 6. Examples with pgvector: halfvec and binary quantization

Spring AI `PgVectorStore` provides the `VectorStore` API to add `Document`s and search. Quantized storage types or indexes are native pgvector capabilities; there is no single unified `VectorStore` property to enable every quantization mode across all backends.

### Searching over halfvec

Suppose the table still stores original embeddings as `vector(1536)`. You can create an HNSW index on an expression casting to `halfvec`:

~~~sql
CREATE INDEX items_embedding_half_hnsw
ON items
USING hnsw ((embedding::halfvec(1536)) halfvec_cosine_ops);
~~~

Querying candidates in half precision:

~~~sql
SELECT id, embedding
FROM items
ORDER BY embedding::halfvec(1536) <=> CAST(:query_vector AS halfvec(1536))
LIMIT 50;
~~~

You can then rerank using the original `embedding` column:

~~~sql
SELECT id
FROM (
    SELECT id, embedding
    FROM items
    ORDER BY embedding::halfvec(1536)
        <=> CAST(:query_vector AS halfvec(1536))
    LIMIT 50
) AS candidates
ORDER BY embedding <=> CAST(:query_vector AS vector(1536))
LIMIT 10;
~~~

Table names, columns, data types, and cast syntax must match your actual schema. If the application uses cosine distance, the index operator class must also correspond to cosine.

### Searching with binary quantization

pgvector provides the `binary_quantize` function and `bit` type. You can create an expression index using Hamming distance:

~~~sql
CREATE INDEX items_embedding_binary_hnsw
ON items
USING hnsw (
    (binary_quantize(embedding)::bit(1536)) bit_hamming_ops
);
~~~

Fetching candidates using binary representation:

~~~sql
SELECT id, embedding
FROM items
ORDER BY
    binary_quantize(embedding)::bit(1536)
    <~>
    binary_quantize(CAST(:query_vector AS vector(1536)))::bit(1536)
LIMIT 50;
~~~

Reranking candidates with original vectors:

~~~sql
SELECT id
FROM (
    SELECT id, embedding
    FROM items
    ORDER BY
        binary_quantize(embedding)::bit(1536)
        <~>
        binary_quantize(CAST(:query_vector AS vector(1536)))::bit(1536)
    LIMIT 50
) AS candidates
ORDER BY embedding <=> CAST(:query_vector AS vector(1536))
LIMIT 10;
~~~

These examples illustrate the two-stage query pattern. Verify your pgvector version, operator classes, and execution plans with `EXPLAIN (ANALYZE, BUFFERS)` on a real database. See [pgvector — Binary Quantization](https://github.com/pgvector/pgvector#binary-quantization).

With Spring AI, you can use `PgVectorStore.getNativeClient()` to access `JdbcTemplate` for native queries or settings not expressed by the generic abstraction. Keep backend-specific SQL isolated in a dedicated repository or adapter; avoid scattering native queries across business services.

## 7. Examples with Qdrant and Milvus

### Qdrant

Qdrant configures quantization at the collection or named-vector level. Example scalar INT8 configuration in API payload format:

~~~json
{
  "quantization_config": {
    "scalar": {
      "type": "int8",
      "quantile": 0.99,
      "memory": "pinned"
    }
  }
}
~~~

This is an illustrative quantization snippet; when creating or updating a collection, combine it with your vector size, distance metric, and collection structure. Supported values and update behavior depend on your Qdrant version.

You can enable binary or product quantization if suited to your workload. Qdrant maintains quantized vectors alongside original vectors per its configuration, allowing compressed representations for candidate search and original vectors for rescoring.

With Spring AI, create the collection via the native Qdrant API with the desired quantization settings first, then configure `QdrantVectorStore` to connect to that collection. Do not rely on the adapter's `initialize-schema` to infer quantization: the generic adapter only initializes basic structures it supports. You can use `QdrantVectorStore`'s native client for backend-specific operations. See [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html) and [Qdrant — Quantization](https://qdrant.tech/documentation/quantization/).

### Milvus

Milvus offers multiple index types and compression techniques such as scalar quantization (e.g., SQ8) and product quantization. SQ8 represents each dimension in one byte, cutting raw vectors by roughly 75% relative to FP32. PQ divides vectors into subvectors and stores codebook IDs, achieving stronger compression while accuracy depends on data and configuration.

Some Milvus indexes support a refiner to recompute candidate distances in FP32. This follows the same principle of cheap candidate generation followed by higher-precision reranking.

When using Spring AI `MilvusVectorStore`, create schemas and indexes according to your Milvus version's capabilities before connecting if quantization settings fall outside the adapter's abstraction. Read the native API and index docs for your deployed Milvus version; never copy index parameters across different versions. See [Milvus — Index Explained](https://milvus.io/docs/index-explained.md).

## 8. Boundary between Spring AI VectorStore and native quantization

`VectorStore` gives applications common operations like adding `Document`s, deleting, and similarity search. Quantization choices typically live in each backend's collection, index, or column configuration.

| Layer | Responsibility |
|---|---|
| EmbeddingModel | Produces input vectors, defines dimensionality and embedding space |
| Spring AI VectorStore | Writes Documents, embeds via adapter, and searches through a common API |
| Backend native configuration | Selects compressed vector types, quantization, indexes, and rescoring |
| Retrieval evaluation | Measures recall, latency, footprint, and post-config effectiveness |

A sensible integration sequence:

1. Select the embedding model and fix dimensions.
2. Create the collection/table/index using the native API with quantization configured.
3. Point the Spring AI adapter to that collection or table.
4. Load data and verify vectors are stored with the expected dimensionality.
5. Run searches through `VectorStore` and confirm the backend uses the expected index/quantization.
6. If native oversampling or rescoring is needed, build a dedicated adapter/repository for that query path.
7. Evaluate quality and cost before rolling out to full traffic.

Do not assume `spring.ai.vectorstore.*` has a universal `quantization` property shared across pgvector, Qdrant, and Milvus. Each backend has distinct data models, index settings, and native capabilities.

## 9. Selecting a method by workload

| Workload characteristic | First option to test | Reason |
|---|---|---|
| Medium corpus, accuracy prioritized | FP32 | Keeps original representation as baseline |
| Constrained RAM, minimal disruption | FP16/halfvec | Cuts vector footprint roughly in half |
| Large corpus, balanced trade-off | Scalar INT8 | Cuts raw vectors roughly 4× |
| Tens of millions of vectors, high dimensions | Binary or PQ | Dramatic memory reduction; requires thorough benchmarking |
| High recall needed after heavy compression | Quantized ANN + oversampling + reranking | Compressed vectors fetch candidates, original vectors rerank |
| Continuously shifting dataset | Method less reliant on codebook training or with clear retrain flow | Avoids stale codebooks |

Never choose solely on storage size. If data is small enough that FP32 fits comfortably in RAM, quantization's operational cost and complexity can outweigh its benefits.

## 10. Evaluating quality before and after quantization

Establish a baseline using original vectors and a labeled query set. Hold the model, chunking, metadata filters, and metric constant when comparing quantization settings.

Benchmark workflow:

1. Assemble a representative set of documents and queries for your workload.
2. Run exact search on FP32 vectors to produce top-k ground truth.
3. Build FP16, INT8, binary, or PQ setups in separate test collections/indexes.
4. Run ANN with the same query set, metric, and top-k.
5. Measure Recall@k against ground truth, plus Precision@k, MRR, or nDCG if relevance labels exist.
6. Test multiple oversampling factors and toggle reranking with original vectors.
7. Record RAM, disk size, index build time, p50/p95 latency, and throughput.
8. Select a configuration meeting quality and latency SLOs, then validate on an independent test split.

Results table should record:

| Configuration | Recall@10 | p95 latency | Index RAM | Disk | Notes |
|---|---:|---:|---:|---:|---|
| FP32 + HNSW | Baseline | Measure | Measure | Measure | Reference mark |
| FP16 + HNSW | Measure | Measure | Measure | Measure | Check rounding error |
| INT8 + ANN | Measure | Measure | Measure | Measure | Test quantile/calibration |
| Binary + rerank | Measure | Measure | Measure | Measure | Test oversampling |
| PQ + refiner | Measure | Measure | Measure | Measure | Include codebook overhead |

Never treat benchmark numbers from vendor documentation as guarantees for your application's data. Results depend on model, vector distribution, language, metric, corpus size, and hardware.

## 11. Common mistakes

**Looking only at compression ratio.** A 32× vector size reduction is useless if Recall@k collapses or rescoring pushes p95 latency past your SLO. Measure quality, RAM, disk, and latency together.

**Dropping original vectors too early.** When reranking is needed, original vectors are what restore ranking accuracy. Decide whether to keep original vectors before selecting storage modes.

**Insufficient oversampling.** If the first pass fetches only exact top-k, relevant documents can be dropped due to quantization error. Fetch more candidates and rerank.

**Using binary on poorly distributed vectors.** Values near 0 easily flip signs and lose magnitude information. Inspect per-dimension distributions and evaluate on real data.

**Failing to update codebooks after data shifts.** Product quantization depends on the data used to train the codebook. If vector distribution shifts, re-evaluate and retrain following your backend's workflow.

**Confusing quantization with dimensionality reduction.** Quantization changes representation precision; dimensionality reduction changes embedding space size. Both have distinct impacts and may require rebuilding indexes.

**Keeping old thresholds after compression.** Distance scores can shift. Recalibrate similarity thresholds and top-k on a validation set.

**Assuming Spring AI has one shared config for every backend.** Quantization is usually a native feature. Check adapters, collections/indexes, and backend versions before deployment.

## 12. Checklist before enabling quantization

- [ ] FP32 baseline and labeled or ground-truth query set are ready.
- [ ] Primary objective is clear: reduce RAM, reduce disk, boost throughput, or cut cost.
- [ ] Quantization method matches vector distribution and metric.
- [ ] Raw vector footprint and index/metadata overhead are estimated.
- [ ] Decision made on whether original vectors are retained for reranking.
- [ ] Oversampling and rescoring tested on realistic data.
- [ ] Recall@k, Precision@k, MRR, or nDCG measured.
- [ ] RAM, disk, build time, p50/p95 latency, and throughput measured.
- [ ] Quantization verified on native backend and Spring AI adapter capabilities checked.
- [ ] Similarity thresholds recalibrated after representation change.
- [ ] Reindexing, rollback, and post-deploy monitoring plan in place.
- [ ] Tested on an independent test split before shifting production traffic.

Quantization helps vector stores scale better when RAM, disk capacity, or read speed becomes the bottleneck. FP16 and INT8 are generally lower-risk starting points; binary and product quantization can save more space but require careful inspection of data distributions and retrieval quality. For high-recall requirements, combine candidate generation on compressed representations with reranking on original vectors. In Spring AI, manage quantization at the backend's native layer while keeping `VectorStore` as your common retrieval API.

## References

- [pgvector — Half-Precision Vectors](https://github.com/pgvector/pgvector#half-precision-vectors)
- [pgvector — Binary Quantization](https://github.com/pgvector/pgvector#binary-quantization)
- [Qdrant — Quantization](https://qdrant.tech/documentation/quantization/)
- [Milvus — Index Explained](https://milvus.io/docs/index-explained.md)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI — Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
