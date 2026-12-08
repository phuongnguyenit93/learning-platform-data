# Memory Cost, Quantization, and Measuring Effectiveness on Real Data

## 1. Why Must Vector Search Resources Be Sized?

Dense vectors enable Elasticsearch to find documents by semantic relationships, yet each document can carry hundreds or thousands of floating-point numbers. When a corpus grows to millions of vectors, storage, memory, and query costs become central parts of system design.

For example, one million 768-dimensional vectors, each dimension as float32, require over 3 GB for raw vector values alone. That figure excludes approximate search structures such as HNSW, quantized copies, segments, metadata, replicas, and other document fields.

Elasticsearch provides strategies like scalar quantization (int8, int4) and Better Binary Quantization (BBQ) to reduce the memory footprint required during search. These methods compress vectors lossily: shrinking the working set while potentially shifting rankings or missing some neighbors. Elasticsearch can retrieve extra candidates and rescore using original vectors to recover recall.

This lesson guides estimating costs, understanding the difference between disk and RAM, choosing quantization, measuring retrieval quality, and benchmarking on representative data.

### Learning Objectives

After this lesson, you can:

1. Distinguish disk storage, off-heap memory/page cache, and JVM heap.
2. Estimate raw vector storage from document count, dimensions, and element type.
3. Estimate the memory footprint of HNSW graphs and the impact of shards/replicas.
4. Compare int8, int4, BBQ, and DiskBBQ.
5. Understand why quantization reduces RAM yet can increase disk usage.
6. Use oversampling and rescoring to recover lost recall.
7. Read vector statistics and inspect segment/index sizes.
8. Design benchmarks with ground truth and relevance judgments.
9. Measure Recall@k, nDCG, latency, throughput, ingest, and operational cost.
10. Select configurations based on real data, queries, SLOs, and Elasticsearch version.

## 2. Three Resource Concepts to Keep Separate

When sizing vector search, do not lump every number into “Elasticsearch memory”. Separate three layers:

| Component | Meaning | Examples |
| --- | --- | --- |
| Disk storage | Data and structures written to disk | Raw vectors, quantized vectors, HNSW graph, Lucene segments |
| Off-heap working set | Vector files that must reside in OS filesystem cache for stable search | Vector codes, HNSW graph, or DiskBBQ cluster structures |
| JVM heap | Heap memory dedicated to Elasticsearch/JVM | Query execution, metadata, cluster state, aggregations, and Java objects |

Vector files are memory-mapped. The working set serving search typically resides in the **operating system's filesystem cache**, i.e., off-heap memory, not the JVM heap. HNSW performs well when the graph and necessary vector data stay in memory. If the working set exceeds cache capacity, the system must read from disk and latency can spike sharply.

### 2.1. Disk Does Not Equal Required RAM

Quantization can reduce the vectors held in RAM, yet Elasticsearch still keeps original vectors on disk for rescoring, reindexing, and related operations. Consequently, disk usage can rise while off-heap RAM drops.

### 2.2. Do Not Allocate All RAM to JVM Heap

Nodes also need filesystem cache for Lucene and vector files. When sizing, reserve sufficient RAM for heap, the OS, filesystem cache, and other node workloads. Never take expected vector storage and add it entirely to JVM heap.

### 2.3. Calculate Per Shard Copy

Both primary shards and replica shards store copies of shard data. Cluster-wide disk scales with replica count. Off-heap working sets distribute across shard copies on data nodes; calculate per-node load based on actual shard placement.

## 3. Calculating Raw Vector Storage

For vectors with `D` dimensions and `N` documents, raw vector storage depends on bytes per dimension.

General formula:

```text
raw_vector_bytes = N * D * bytes_per_dimension
```

Element type table:

| Element type | Bytes per dimension | Raw bytes per vector |
| --- | ---: | --- |
| float | 4 | D * 4 |
| bfloat16 | 2 | D * 2 |
| byte | 1 | D |
| bit | 1/8 | ceil(D / 8) |

`float` is standard when embedding models return float32. `bfloat16` halves raw bytes compared to float32 while reducing storage precision. `byte` and `bit` should only be used when the model or pipeline already generates matching representations; they are not arbitrary casts for float embeddings.

### 3.1. Single Vector Example

With 768 dimensions:

```text
float32:   768 * 4 = 3,072 bytes
bfloat16:  768 * 2 = 1,536 bytes
byte:      768 * 1 = 768 bytes
bit:       ceil(768 / 8) = 96 bytes
```

This is raw vector storage, excluding metadata and search structures.

### 3.2. One Million Vectors Example

With one million 768-dimensional float32 vectors:

\[
1{,}000{,}000 \times 768 \times 4
= 3{,}072{,}000{,}000 \text{ bytes}
\]

Roughly 3.072 GB in decimal units, or about 2.86 GiB. If the corpus doubles with unchanged dimensions, raw vector storage roughly doubles as well.

### 3.3. Use Actual Document Count Having Vectors

Do not take total documents in the index as vector count if some documents lack embeddings. Conversely, an index with multiple separate vector fields needs calculating per field. Count actual vectors per field and model version.

## 4. HNSW Graphs Also Consume Resources

When enabling approximate kNN with HNSW, Elasticsearch builds graphs to locate nearby vectors without exhaustively comparing against the entire corpus.

A rough estimate for the HNSW graph portion is:

```text
hnsw_graph_bytes ~= N * 4 * m
```

Where `m` is the maximum connections configured for the graph; default is typically 16. This is a sizing estimate, not exact total index size. Actual structures also carry overhead depending on implementation, segments, and version.

With one million vectors and `m = 16`:

```text
1,000,000 * 4 * 16 = 64,000,000 bytes
                         ~= 64 MB
```

### 4.1. m Affects the Graph

- Larger `m` can build a denser graph and improve neighbor discovery.
- Larger graphs require more disk and off-heap memory.
- Graph construction and segment merges can consume extra CPU and time.

Do not raise `m` solely to boost recall. Benchmark on the same corpus and query set.

### 4.2. ef_construction Affects Graph Construction

`ef_construction` controls how many candidates are considered when building graph links. Larger values can improve graph quality at the cost of heavier ingest/indexing. It is an index-build parameter, distinct from `num_candidates` used at query time.

### 4.3. Each Segment Has Its Own Vector Structure

Elasticsearch/Lucene stores vectors per segment. HNSW search must traverse graphs across relevant segments and merge results. Too many small segments increase query work. Frequent refreshes during ingest create many segments; merges consolidate them while consuming resources.

## 5. Estimating Total Disk and Off-Heap RAM

A more complete estimate accounts for:

```text
disk_per_shard_copy =
    raw_vector_bytes
  + quantized_vector_bytes
  + vector_index_structure_bytes
  + other_index_data

cluster_disk =
    disk_per_shard_copy * (1 + number_of_replicas)
```

With HNSW, index structures include the graph. With DiskBBQ, structures include centroids and clusters holding quantized vectors. Exact calculations depend on index type.

Off-heap RAM is the working set that must stay in filesystem cache for stable latency. With HNSW, the graph must stay in memory; vector codes used for searching also need caching. When quantization is enabled, raw float vectors can remain on disk and only be read during rescoring.

### 5.1. Why Not Use Disk Usage as RAM Sizing?

Disk stores raw vectors and other components. Yet search typically does not need every raw vector in RAM if queries use quantized representations and avoid rescoring raw vectors excessively. Conversely, HNSW graphs and quantized codes need a working set fitting the cache.

Size each index type separately rather than assuming disk and RAM are equal.

## 6. Sizing Example: One Million 768-Dimensional Vectors

Suppose:

- 1,000,000 documents have vectors.
- Each vector has 768 dimensions.
- Raw element type is float32.
- HNSW uses `m = 16`.
- Excluding metadata, segment overhead, other fields, and replicas.
- Quantized vector sizes use Elastic's current sizing formulas.

Raw vectors:

```text
1,000,000 * 768 * 4 = 3.072 GB
HNSW graph:           1,000,000 * 4 * 16 = 0.064 GB
```

Estimated quantized copy per vector:

- int8: `D + 16` bytes = 784 bytes.
- int4: `ceil(D / 2) + 16` bytes = 400 bytes.
- BBQ: `ceil(D / 64) * 8 + 14` bytes = 110 bytes.

Approximate summary table:

| HNSW configuration | Quantized copy | Estimated off-heap working set | Disk vectors + quantized + graph |
| --- | ---: | ---: | ---: |
| Unquantized float | — | 3.136 GB | 3.136 GB |
| int8 | 0.784 GB | 0.848 GB | 3.920 GB |
| int4 | 0.400 GB | 0.464 GB | 3.536 GB |
| BBQ 1-bit | 0.110 GB | 0.174 GB | 3.246 GB |

Numbers in the table are illustrative sizing calculations. Off-heap working set sums the search vector representation and the HNSW graph; disk sums raw vectors, quantized copy, and graph. This omits segment metadata, Lucene overhead, translog, source fields, other fields, headroom for merges, and replica copies. Actual footprints can differ by version, index type, and element type.

### 6.1. Reading the Table Correctly

- Quantization drastically reduces the working set needing caching.
- Raw float vectors stay on disk, so total disk does not shrink proportionally with RAM.
- int4 and BBQ compress more aggressively than int8, yet can drop recall further.
- The graph still occupies memory; overall savings are not strictly 4x, 8x, or 32x because graphs and metadata do not compress at the same ratio.

### 6.2. Accounting for Replicas

If the index has one replica, the cluster holds two copies of every shard. In the example above, estimated vector and structure disk for int8 is:

```text
3.920 GB * (1 + 1 replica) = 7.840 GB
```

This figure still excludes other overhead. With more replicas, multiply by total copy count. Off-heap memory must be calculated per node based on shard copies allocated to that node.

## 7. What Is Quantization?

Quantization reduces the number of bits representing each vector dimension. It is lossy compression: continuous float values map onto a more compact representation.

Goals:

- Reduce the working set needed in RAM.
- Reduce similarity computation cost during approximate retrieval.
- Fit more vectors onto the same hardware.
- Trade off some precision and recall.

Elasticsearch can keep original vectors on disk alongside the quantized copy for rescoring, reindexing, or future quantization improvements.

### 7.1. Quantization Differs From element_type

The two concepts are not the same:

- `element_type` defines the data type of stored/ingested vectors, such as float, bfloat16, byte, or bit.
- `index_options.type` defines the vector index and quantization strategy for approximate kNN, such as int8_hnsw, int4_hnsw, or bbq_hnsw.

For example, an embedding model returning float32 can still be indexed using an int8 quantization strategy. Elasticsearch retains raw vectors so it can rescore at original precision.

Automatic quantization strategies for float/bfloat16 vectors create an additional quantized representation. Byte and bit fields are distinct input vector types; they are not automatically quantized via the same mechanism.

### 7.2. Do Not Cast Float to Byte Yourself

If a model returns float vectors, do not cast each value to an integer to save RAM. Arbitrary casting destroys scale and embedding information. Use Elasticsearch-supported quantization or a designed, evaluated, and managed quantization pipeline.

Use `element_type: byte` when the embedding/pipeline genuinely produces byte vectors under a defined contract; every value and query vector must be an integer in [-128, 127].

## 8. Comparing int8, int4, and BBQ

| Strategy | Index representation | Approximate RAM reduction vs. unquantized float | Common quality trade-off |
| --- | --- | ---: | --- |
| int8 | 8 bits per dimension | ~4x | Smallest loss among the three |
| int4 | 4 bits per dimension | ~8x | Larger loss than int8 |
| BBQ | 1 bit per dimension | ~32x | Largest loss, usually requires oversampling/rescoring |

Ratios are comparative guidelines from Elastic documentation; they describe the search vector representation, not total cluster RAM. Graphs, metadata, and other workloads still need resources.

### 8.1. int8

int8 quantizes each dimension to one byte. This is usually a sensible starting point when wanting to save memory while keeping recall close to float vectors.

### 8.2. int4

int4 uses half a byte per dimension. It compresses tighter than int8 yet can alter neighbor ordering more significantly. int4 mappings require an even number of dimensions.

### 8.3. BBQ

Better Binary Quantization (BBQ) represents vector dimensions using bits. It is an aggressive compression option for large corpora. BBQ requires more than 64 dimensions per documented constraints; check your specific Elasticsearch version.

BBQ has variants such as `bbq_hnsw` and `bbq_disk`. BBQ HNSW uses graphs; DiskBBQ uses a clustering strategy to query with a smaller working set in certain workloads.

### 8.4. DiskBBQ and Version/License Prerequisites

`bbq_disk` has support prerequisites by Elastic Stack version and subscription. Per current Elastic Stack documentation, this feature requires an Enterprise subscription. Before selecting it, verify cluster license and version. Do not assume a mapping runs on every Elasticsearch release or tier.

DiskBBQ can use `visit_percentage` to tune the fraction of vectors/clusters visited during search. Raising the percentage usually improves recall at the cost of higher latency. When `visit_percentage` is non-zero, it controls DiskBBQ's query budget in place of `num_candidates` per current semantics.

## 9. Choosing a Strategy by Workload

| Scenario | Starting point to benchmark | Reason |
| --- | --- | --- |
| Medium corpus, ample RAM, recall priority | float/HNSW or int8 HNSW | Preserves high quality, simple operations |
| Large corpus, need clear RAM reduction | int8 HNSW | Moderate compression, typically minimal recall loss |
| Tight RAM, willing to tune carefully | int4 HNSW | Tighter compression than int8 |
| Very large corpus, heavy compression needed | BBQ HNSW | Small working set, requires recall measurement |
| Corpus exceeds HNSW RAM capacity | DiskBBQ if supported by version/license | Can query with only a portion of data cached |

These are starting points, not rigid rules. Outcomes depend on model, corpus, vector distribution, filters, shard count, segments, and query traffic.

## 10. Declaring Mappings for Benchmark Indexes

For fair comparisons, create separate indexes using the exact same corpus, embeddings, and metadata mappings. Vary only the vector index strategy.

### 10.1. Float HNSW as Unquantized Baseline

```http
PUT /knowledge-vectors-float
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "hnsw"
        }
      }
    }
  }
}
```

Specify `hnsw` explicitly so the baseline benchmark is not altered by version-dependent default quantization.

### 10.2. int8 HNSW

```http
PUT /knowledge-vectors-int8
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "int8_hnsw"
        }
      }
    }
  }
}
```

### 10.3. int4 HNSW

```http
PUT /knowledge-vectors-int4
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "int4_hnsw"
        }
      }
    }
  }
}
```

768 is even, satisfying int4's dimension constraint.

### 10.4. BBQ HNSW

```http
PUT /knowledge-vectors-bbq
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "bbq_hnsw"
        }
      }
    }
  }
}
```

### 10.5. DiskBBQ

If your cluster supports `bbq_disk` by version and license:

```http
PUT /knowledge-vectors-diskbbq
{
  "mappings": {
    "properties": {
      "document_id": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "element_type": "float",
        "dims": 768,
        "index": true,
        "similarity": "cosine",
        "index_options": {
          "type": "bbq_disk"
        }
      }
    }
  }
}
```

If the cluster does not support DiskBBQ, exclude this configuration from the benchmark. Do not misinterpret license or version errors as embedding data errors.

### 10.6. Inspecting Mappings After Creation

```http
GET /knowledge-vectors-int8/_mapping
GET /knowledge-vectors-int4/_mapping
GET /knowledge-vectors-bbq/_mapping
```

Verify actual dimensions, similarity, and index options. Do not rely solely on the submitted config; check the mapping persisted on the cluster.

### 10.7. 4-Dimensional Lab Indexes for Illustrative Requests

The kNN and exact scoring requests below use four-dimensional vectors to keep examples short and readable. Create two corresponding lab indexes:

```http
PUT /knowledge-vectors-int8-lab
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "content": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "int8_hnsw" }
      }
    }
  }
}

PUT /knowledge-vectors-float-lab
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "content": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 4,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "hnsw" }
      }
    }
  }
}
```

Ingest identical sample data into both lab indexes:

```http
PUT /knowledge-vectors-int8-lab/_doc/doc-01
{
  "document_id": "doc-01",
  "tenant_id": "tenant-a",
  "content": "Tai nghe chống ồn cho văn phòng",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}

PUT /knowledge-vectors-int8-lab/_doc/doc-02
{
  "document_id": "doc-02",
  "tenant_id": "tenant-a",
  "content": "Loa Bluetooth cho phòng khách",
  "embedding": [0.82, 0.18, 0.15, 0.10]
}

PUT /knowledge-vectors-float-lab/_doc/doc-01
{
  "document_id": "doc-01",
  "tenant_id": "tenant-a",
  "content": "Tai nghe chống ồn cho văn phòng",
  "embedding": [0.90, 0.10, 0.20, 0.05]
}

PUT /knowledge-vectors-float-lab/_doc/doc-02
{
  "document_id": "doc-02",
  "tenant_id": "tenant-a",
  "content": "Loa Bluetooth cho phòng khách",
  "embedding": [0.82, 0.18, 0.15, 0.10]
}
```

When benchmarking the 768-dimensional indexes from the mapping sections, query vectors must have all 768 elements.

To illustrate DiskBBQ, create a 65-dimensional lab index if your cluster supports the feature by version and license:

```http
PUT /knowledge-vectors-diskbbq-lab
{
  "mappings": {
    "properties": {
      "embedding": {
        "type": "dense_vector",
        "dims": 65,
        "index": true,
        "similarity": "cosine",
        "index_options": { "type": "bbq_disk" }
      }
    }
  }
}
```

Index a 65-dimensional sample vector before running the DiskBBQ query:

```http
PUT /knowledge-vectors-diskbbq-lab/_doc/doc-01
{
  "embedding": [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13]
}
```

## 11. Querying Quantized Vectors and Rescoring

Quantization can reduce recall because candidate generation uses compressed vectors. Rescoring fetches extra candidates, then recomputes scores using original vectors for that candidate pool.

Example kNN with oversampling:

```http
POST /knowledge-vectors-int8-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, -0.08, 0.31, 0.04],
    "k": 10,
    "num_candidates": 200,
    "rescore_vector": {
      "oversample": 2.0
    },
    "filter": [
      {
        "term": {
          "tenant_id": "tenant-a"
        }
      }
    ]
  },
  "_source": [
    "document_id",
    "content"
  ]
}
```

The request uses the four-dimensional lab index from section 10.7. When querying the 768-dimensional index from section 10.2, the query vector must have all 768 values produced by the same embedding model.

### 11.1. How Does Oversampling Work?

If `k = 10` and `oversample = 2.0`, the system can fetch extra candidates for rescoring, then re-rank using raw vectors and return top 10. Actual candidate counts also depend on the query and Elasticsearch limits.

### 11.2. Rescoring Cannot Recover Skipped Candidates

Rescoring only reorders candidates already found by retrieval. If the true neighbor never made it into the candidate set, rescoring cannot materialize that result.

Therefore, measure:

- Candidate recall before rescoring.
- Recall after rescoring.
- Additional latency added by oversampling.
- Resource and disk reads when raw vectors are used for scoring.

### 11.3. Do Not Use One Oversample for Every Model

Stronger compression usually requires more oversampling to recover recall, while raising latency and rescoring work. Test multiple levels on a real query set and select by SLO.

## 12. Tuning Query-Time Candidates

For HNSW, `num_candidates` controls how many candidates are examined per shard/segment according to your version's implementation. Increasing candidates typically improves recall while raising latency and CPU.

Example:

```http
POST /knowledge-vectors-int8-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, -0.08, 0.31, 0.04],
    "k": 10,
    "num_candidates": 300
  }
}
```

### 12.1. Choosing Candidates Based on Data

Test an ascending range of values, such as 50, 100, 200, and 300, provided they fit k and version limits. Measure recall and latency at each step. Never assume the largest candidate count is best.

### 12.2. DiskBBQ Uses visit_percentage

For DiskBBQ, you can control how much data is visited using `visit_percentage`:

```http
POST /knowledge-vectors-diskbbq-lab/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.13],
    "k": 10,
    "visit_percentage": 3
  }
}
```

The query vector has 65 components, matching the 65-dimensional lab mapping. Larger percentages visit more data, improving recall while increasing latency. When `visit_percentage` is non-zero, do not assume `num_candidates` still governs the same query budget.

## 13. Dimensions as a Cost-Reduction Lever

Raw vector size and similarity calculation costs scale roughly linearly with dimensions. Dropping from 1024 to 512 dimensions halves float32 raw vector size and multiply-add operations per comparison roughly by half.

However, reducing dimensions can weaken semantic discrimination. Only use smaller output dimensions if the model supports it, or apply a properly fitted and validated dimensionality reduction.

### 13.1. Do Not Truncate Vectors Arbitrarily

Do not take the first 512 elements of a 768-dimensional vector just to save memory. Dimensions are not ordered by simple importance like that. Arbitrary truncation can corrupt the vector space.

### 13.2. Matryoshka and Output Dimensions

Some embedding models are trained to support multiple vector sizes, such as Matryoshka representations. When supported by the provider, follow the documented truncation mechanism and re-evaluate retrieval quality.

### 13.3. PCA and Custom Transforms

PCA can reduce dimensions, yet the transform must be fitted on appropriate data. Apply the exact same transform to both document vectors and query vectors. Version the transform and benchmark on queries not used during fitting.

## 14. Element Types and Raw Storage Footprint

Beyond index quantization, element type affects raw vector storage:

| Element type | Raw bytes/dimension | When to consider |
| --- | ---: | --- |
| float | 4 | Model outputs float32 and original precision is needed |
| bfloat16 | 2 | bfloat16 precision is acceptable and lower raw storage is desired |
| byte | 1 | Pipeline already produces byte embeddings with defined scale/range |
| bit | 1/8 | Binary representation with compatible metrics/operations |

### 14.1. bfloat16

bfloat16 stores each dimension in two bytes. When indexing floats into a bfloat16 field, Elasticsearch rounds to bfloat16 precision. Retrieved values may differ slightly from input values.

Measure retrieval quality after conversion; do not rely solely on halving storage footprint.

### 14.2. byte

With `element_type: byte`, vector values and query vectors must be integers within the signed byte range supported by Elasticsearch. Use when your model or quantization pipeline produces pre-quantized byte vectors under a clear contract.

### 14.3. bit

Bit vectors use binary representations. Regular float embeddings cannot go into a bit field without an appropriate transformation and metric. Evaluate it as a distinct representation rather than treating it as automatic float vector compression.

## 15. _source Size and Indexing Payloads

High-dimensional vectors inflate JSON documents. There are two distinct concerns:

- Payloads sent from the application to Elasticsearch.
- Storage footprint and data returned on search.

Some Elasticsearch versions support ingesting dense vectors as Base64-encoded binary strings, reducing JSON payload size compared to float arrays. This cuts network transfer and request parsing overhead, without automatically eliminating raw vector storage or quantized index storage.

### 15.1. Avoid Returning Vectors in Every Search Response

Applications usually only need document ID, title, content, and metadata; they do not need hundreds or thousands of embedding values returned. Use source filtering or appropriate fields to avoid unnecessary payloads.

### 15.2. Excluding Vectors From _source by Version

Newer versions provide dedicated settings to exclude vectors from `_source` while supporting rehydration for operations such as reindexing/recovery. Default behaviors and specific settings vary across versions.

If excluding vectors from `_source` is needed, prefer vector-aware mechanisms supported by your cluster version. Do not arbitrarily use generic `_source.excludes` without checking impacts on reindexing, updates, and recovery.

### 15.3. Do Not Confuse Small Payloads with Small Indexes

Base64 reduces request bytes. Excluding vectors from responses reduces network bytes. Quantization reduces the search working set. These are three different effects and do not replace one another.

## 16. How Segments, Refreshes, and Merges Affect Performance

Each segment can carry its own vector structure. Continuous indexing and frequent refreshes create many small segments. Search must traverse more structures, and merges must rebuild vector graphs.

Principles:

- Avoid creating excessive small segments.
- Bulk index in appropriate batches.
- Monitor merges and segment counts.
- Avoid running heavy reindexes concurrently with latency-sensitive search traffic when possible.
- Never force merge arbitrarily on traffic-serving indexes.

### 16.1. Initial Bulk Indexing

For massive initial data loads before opening search traffic, you can consider temporarily increasing or disabling refresh per your ingest plan, then re-enabling it and inspecting segments. Only apply this when the application tolerates unsearchable data during that window.

### 16.2. Re-Embedding Models

When changing embedding models, you usually need to re-embed the corpus. Creating a new index version and ingesting fresh data avoids mass document updates on live search indexes. Once benchmarks meet requirements, switch aliases or routing to the new index.

## 17. Shards and Replicas in Vector Sizing

Shards split the corpus into parts distributed across data nodes. Replicas create additional copies for fault tolerance and read capacity.

When sizing:

1. Count total documents containing vectors.
2. Pick primary shard count and calculate average vectors per shard.
3. Estimate raw, quantized, and index structures per shard.
4. Multiply by replica copies to estimate cluster-wide disk.
5. Check shard copy distribution across individual nodes.
6. Reserve headroom for merges, recovery, and growth.

### 17.1. Too Many Shards Can Make Search Heavier

Many shards and segments multiply the number of vector structures to search and merge. Over-sharding does not automatically make vector search faster.

### 17.2. Replicas Do Not Reduce Total Stored Data

Replicas distribute search load and provide resilience on node failures, yet each replica still holds a full copy of data and vector indexes. Calculate disk and off-heap working sets per actual shard copy.

### 17.3. Shard Distribution Across Nodes

Do not calculate only total cluster RAM. One node might host more vector shards than others. Inspect shard allocation and per-node capacity to avoid starving filesystem cache on one node while another has slack.

## 18. Benchmarks Must Use Representative Embeddings and Queries

Benchmarking on random vectors tests only part of technical performance. It cannot tell whether semantic retrieval remains useful to real users.

A good benchmark needs:

- A real corpus or an anonymized copy sharing the same distribution.
- Embeddings generated by the exact production model and pipeline.
- Representative queries by language, length, and user intent.
- Relevance judgments created by human raters or a reliable evaluation system.
- Production-like filters such as tenant, category, language, and permissions.
- Production-like missing-vector rates and per-shard vector distributions.

### 18.1. Separate Two Evaluation Questions

**ANN recall:** does approximate kNN find the neighbors that exact vector search finds?

**Semantic relevance:** are returned documents genuinely useful for the question?

Recall against an exact baseline measures ANN algorithm quality. nDCG/MRR or human judgments measure business relevance. A configuration with high recall relative to exact vector ranking can still yield poor semantic relevance if the embedding model or chunking is weak.

## 19. Creating an Exact Baseline

To measure ANN recall, you need reference results from exact scoring over the exact same dataset, metric, and filters.

Example using `script_score` on a filtered document set:

```http
POST /knowledge-vectors-float-lab/_search
{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "term": {
          "tenant_id": "tenant-a"
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.12, -0.08, 0.31, 0.04]
        }
      }
    }
  },
  "_source": [
    "document_id"
  ]
}
```

The request uses the four-dimensional lab index from section 10.7 to illustrate exact scoring. When building baselines for a production corpus, the query vector must match the index dimensions and share the same model as document vectors.

### 19.1. Exact Scoring Is Resource-Intensive

`script_score` must compute similarity on every document selected by the query. Running it on large corpora can be very expensive. You can build a representative benchmark subset, run exact baselines offline, or use evaluation tools suited to your cluster version.

### 19.2. Identical Metric and Filters

The baseline and ANN must use the exact same model, query vector, similarity metric, tenant filter, permission filter, and document set. If any condition differs, the recall comparison is invalid.

### 19.3. Do Not Confuse Exact Vector Neighbors with Relevance Labels

The exact baseline returns top-k per the embedding metric. It is not human-verified “ground-truth answers”. Supplement with relevance judgments if evaluating business search quality.

## 20. Metrics to Measure

| Metric | Meaning | Answers |
| --- | --- | --- |
| Recall@k | Fraction of exact top-k appearing in approximate top-k | Does ANN miss neighbors? |
| Precision@k | Fraction of top-k results judged relevant | Are top results useful? |
| MRR | Reciprocal rank of the first relevant result | Does a good result appear early? |
| nDCG@k | Ranking quality accounting for relevance grades | Does ranking prioritize better results? |
| p50 latency | Median response time | Typical experience |
| p95/p99 latency | Tail of latency distribution | SLO under heavy load |
| QPS/throughput | Queries processed per second | Serving capacity |
| CPU and page-cache hit | Search resources | Are nodes bottlenecked? |
| Off-heap vector size | Vector index working set | Does it fit filesystem cache? |
| Disk usage | Size of data and structures | How much storage is needed? |
| Indexing throughput | Vectors indexed per second | How long does corpus ingestion take? |
| Merge/recovery time | Operational cost | How does the cluster recover and maintain segments? |

### 20.1. Recall@k Formula

Given exact top-k set `E` and approximate top-k set `A`:

\[
Recall@k = \frac{|A \cap E|}{k}
\]

For example, if exact top 10 and approximate returns 8 documents from that set, Recall@10 equals 0.8.

### 20.2. Measure p95 and p99

Do not measure average latency alone. A configuration with a good average yet high p99 can cause unstable user experiences. Measure under low load, target load, and peak load.

### 20.3. Measure Under Different Cache Conditions

Run warm-cache and cold-cache tests separately if the application can experience restarts or cache evictions. Never compare a warmed-up configuration against a freshly restarted configuration and conclude the second is slower.

## 21. Designing Controlled Experiments

To compare quantization, hold every factor constant except the configuration under test.

Keep fixed:

- Same corpus and document count.
- Same model, version, preprocessing, and chunking.
- Same query vectors and query set.
- Same dimensions and similarity.
- Same shard count, replica count, and hardware.
- Same filter selectivity.
- Same concurrency and warm-up duration.
- Same refresh/merge state during measurement.

Vary one at a time:

1. Index type: float HNSW, int8, int4, BBQ.
2. Query candidates: num_candidates or visit_percentage.
3. Oversample/rescore.
4. Dimensions if supported by the model.
5. Shard/segment strategy after establishing baselines.

Do not change dimensions, metrics, quantization, and candidate counts simultaneously in one run; it becomes hard to tell which factor altered quality or latency.

## 22. End-to-End Benchmarking Workflow

A workflow can proceed in steps:

### Step 1 — Pin Data and Versions

Record Elasticsearch version, license, model ID/version, dimensions, vector count, shards, replicas, element type, and mapping.

### Step 2 — Build Baseline

Create the float/HNSW or exact-scoring baseline index. Save top-k per query and relevance judgments if available.

### Step 3 — Create Quantized Indexes

Create separate indexes for int8, int4, or BBQ. Index identical raw vectors and metadata. Verify zero Bulk API errors and matching document counts.

### Step 4 — Warm Up

Run a warm-up query set before measuring. Separate cold-start and warm-cache metrics if both matter.

### Step 5 — Sweep Candidates and Oversampling

For HNSW, test num_candidates across a suitable range. For quantized vectors, also test `rescore_vector`. For DiskBBQ, test `visit_percentage` if supported.

### Step 6 — Measure Quality and Performance

For each setup, save Recall@k, nDCG/MRR, p50/p95/p99, QPS, CPU, off-heap size, disk usage, and indexing throughput.

### Step 7 — Repeat

Run multiple trials under identical workloads and cluster states. Report medians/percentiles and variance rather than picking configurations from a single run.

### Step 8 — Select Configuration and Test Concurrent Load

Test under mixed traffic: search, ingest, refresh, merge, and replica recovery if present in production. A setup meeting latency in a search-only benchmark may slow down during heavy cluster ingestion.

## 23. Observing Resources via Elasticsearch APIs

Inspect vector field statistics:

```http
GET /knowledge-vectors-int8/_stats?filter_path=indices.*.primaries.dense_vector
```

Responses can provide vector counts and size statistics for vector/off-heap structures depending on version.

Inspect segments:

```http
GET /_cat/segments/knowledge-vectors-int8?v
```

Inspect node stats:

```http
GET /_nodes/stats/fs,indices,os,process
```

These APIs help inspect indexes, segments, filesystems, and nodes. Cross-check against OS metrics and cluster monitoring to see whether filesystem cache is sufficient.

### 23.1. Reading off_heap Statistics

Depending on version, vector stats may show sizes such as:

- Total off-heap vector index.
- Raw vector file size.
- Quantized vector file size.
- HNSW graph size.
- DiskBBQ centroid/cluster size.

Do not assume every version returns identical field names. Read actual cluster responses and cross-check version-specific API docs.

### 23.2. Monitoring Segment Count

Each segment can hold its own vector structure. If segment count climbs rapidly, inspect refresh interval, ingest patterns, and merge backlog. Do not force merge to fix every issue because large merges consume heavy disk I/O and CPU.

### 23.3. Purposeful Profiling

The Search Profile API helps dissect query execution time, yet profiling adds overhead itself. Use it for diagnostics rather than taking profile results as representative latency benchmarks for normal traffic.

### 23.4. Collecting Benchmarks From Java/Spring Data

You can build a benchmark harness using the Elasticsearch Java API Client or the data access layer used in Spring Data Elasticsearch. What matters is that the harness sends the exact request shape and query set of production workloads.

Pseudocode:

```java
for (BenchmarkQuery query : querySet) {
    long startedAt = System.nanoTime();

    SearchResponse<KnowledgeChunk> response =
        executeKnnSearch(query.vector(), k, candidateCount, trustedFilters);

    long elapsedNanos = System.nanoTime() - startedAt;
    latencyHistogram.record(elapsedNanos);
    resultCollector.record(query.id(), response.hits());
}
```

This is pseudocode, not a version-specific client builder API. In a real harness, add warm-up, controlled concurrency, timeouts, retry policies, and error logging. Use histograms to compute percentiles; never average batch percentiles to infer overall p95.

## 24. Choosing a Configuration Within Budget and SLO

You can use an initial decision matrix:

| Priority | Configuration to try | Must verify |
| --- | --- | --- |
| High recall, medium corpus | float/HNSW or int8 | RAM, latency, and quality |
| Save RAM, minimal recall loss | int8 HNSW | Recall@k and p95 |
| Stronger RAM savings | int4 HNSW | Recall drop and rescoring |
| Max compression for huge corpus | BBQ HNSW | Recall, oversampling, latency |
| Working set larger than RAM | DiskBBQ if available | visit_percentage, page cache, disk latency |
| Small corpus or highly selective filters | Appropriate exact scoring/flat | Exhaustive CPU and latency |
| Reduce raw vector disk footprint | bfloat16 if accepted by model/pipeline | Quality after rounding |

The best configuration is the one meeting relevance thresholds and SLOs within budget, not the one with the highest compression ratio.

## 25. Lab: Comparing Quantization on Real Data

The goal is comparing a float baseline against quantized strategies.

### Preparation

- Pick a representative corpus, e.g., 100,000 to 1,000,000 documents with real embeddings.
- Use the same model/version and dimensions.
- Prepare at least several hundred queries representative of traffic.
- Build an exact top-k baseline for the query set.
- Define production-like filters and access permissions.

### Task A — Create Indexes

Create float, int8, int4, and BBQ indexes per section 10. If the cluster does not support one type, note the version/license and skip that configuration.

### Task B — Index Identical Data

Bulk index the exact same document IDs, metadata, and raw vectors into each index. Verify:

- Document counts match.
- Vector dimensions match.
- Model versions match.
- Zero item errors in the Bulk API.

### Task C — Run Fixed Queries

Run identical query vectors and filters on each index. Start with the same k and a suitable candidate budget.

### Task D — Enable Rescoring

On quantized indexes, test multiple oversample levels. Compare Recall@k before and after rescoring along with added latency.

### Task E — Measure Resources

Record vector stats, segment count, disk size, node memory, CPU, and indexing throughput.

### Task F — Test Concurrent Load

Run search alongside ingest/refresh mimicking production workloads. Inspect p95/p99 and recall when the cluster faces resource contention.

### Task G — Summarize

| Index | Compression | Recall@10 | nDCG@10 | p95 ms | p99 ms | QPS | Off-heap | Disk |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Float/HNSW | none | … | … | … | … | … | … | … |
| int8/HNSW | int8 | … | … | … | … | … | … | … |
| int4/HNSW | int4 | … | … | … | … | … | … | … |
| BBQ/HNSW | BBQ | … | … | … | … | … | … | … |

Fill in actual measurements. Do not copy theoretical sizing figures from section 6 as benchmark results.

## 26. Common Mistakes

| Mistake | Why it is wrong | Resolution |
| --- | --- | --- |
| Treating disk size as required RAM | Disk holds raw vectors and structures that do not all need caching | Calculate off-heap working set separately |
| Adding vector bytes to JVM heap | Vector files use filesystem cache/off-heap | Monitor heap and OS page cache separately |
| Thinking quantization shrinks disk | Raw vectors remain; quantized copies increase disk | Sum raw + quantized + graph |
| Blindly multiplying replicas into RAM | Shard copies distribute across nodes | Calculate per node based on actual allocation |
| Measuring average latency only | Hides tail latency | Measure p50/p95/p99 |
| Using random vectors to judge relevance | Does not represent real embeddings and queries | Benchmark with model outputs and real queries |
| Comparing across different models or metrics | Results lose controlled variables | Hold model, dimensions, and similarity fixed |
| Raising num_candidates endlessly | Increases CPU and latency | Sweep candidate ranges and pick per SLO |
| Rescoring with overly large oversample | Wastes time reading raw vectors and recomputing scores | Measure recall gain per oversample level |
| Thinking rescoring recovers all neighbors | Rescore only re-ranks already retrieved candidates | Improve candidate recall first |
| Casting float to byte manually | Destroys scale and breaks embeddings | Use supported quantization or designed byte embeddings |
| Reducing dimensions by truncating vectors | Corrupts the vector space | Use models supporting dimension reduction or evaluated transforms |
| Creating too many small segments | Many graphs/segments must be searched | Optimize ingest, refresh, and merges |
| Preloading every vector file | Can evict needed working sets from cache | Preload only necessary files per index type |
| Running force merge continuously | Consumes I/O, CPU, and disk headroom | Let merge policy operate; intervene only with reason |
| Ignoring version/license | Mapping and default quantization change | Check docs for your running cluster |

## 27. Pre-Production Checklist

- [ ] Count documents actually containing vectors per field.
- [ ] Confirm model ID/version and dimensions.
- [ ] Calculate raw vector bytes per element type.
- [ ] Estimate HNSW graph or DiskBBQ structures.
- [ ] Calculate quantized copy and raw vector disk usage.
- [ ] Multiply disk by replica count.
- [ ] Calculate off-heap working set per data node.
- [ ] Reserve headroom for filesystem cache, JVM, merges, and other workloads.
- [ ] Select index type matching version and license.
- [ ] Verify dimension constraints for int4/BBQ.
- [ ] Retain raw float vectors if rescoring/reindexing is needed.
- [ ] Measure recall before and after rescoring.
- [ ] Benchmark candidate/visit budgets and oversampling.
- [ ] Use representative query sets and relevance judgments.
- [ ] Measure Recall@k, nDCG/MRR, p95/p99, QPS, and ingest throughput.
- [ ] Inspect shard allocation and segment count.
- [ ] Test concurrent search with ingest/merge.
- [ ] Monitor vector stats, disk, filesystem cache, and node metrics.
- [ ] Have a reindex plan for changing models, dimensions, or quantization strategies.
- [ ] Record Elasticsearch version, mapping, model, and benchmark configuration.

## 28. Self-Check Questions

1. How is raw vector storage calculated from dimensions and element type?
2. How many raw bytes do one million 768-dimensional float32 vectors require?
3. How does disk usage differ from off-heap RAM?
4. Why does vector search need filesystem cache?
5. Is the JVM heap where the entire HNSW graph lives?
6. How do HNSW graphs affect memory and disk?
7. How does parameter `m` affect graph structure?
8. How do int8, int4, and BBQ differ in compression and recall?
9. Why can quantization reduce RAM yet increase disk?
10. Why does Elasticsearch keep raw vectors after quantization?
11. How do oversampling and rescoring work together?
12. Can rescoring recover candidates skipped earlier?
13. When should the byte element type be used?
14. Why should float embeddings not be cast arbitrarily to byte?
15. Does reducing dimensions affect semantic relevance?
16. How do shard count and replicas affect sizing?
17. How do many small segments affect approximate kNN?
18. How does Recall@k differ from nDCG@k?
19. Why are an exact baseline and relevance judgments needed?
20. Why measure p95/p99 instead of average latency alone?
21. How do num_candidates and visit_percentage differ?
22. What must be verified when selecting DiskBBQ?
23. Why benchmark under concurrent ingest/search traffic?
24. Which metrics help decide production configurations?

**Key takeaway:** Vector search sizing requires separating raw disk, quantized copies, index structures, and off-heap working sets. Quantization with int8, int4, and BBQ can substantially cut RAM while keeping raw vectors on disk and potentially reducing recall. Use exact baselines, real query sets, and relevance judgments to measure quality; also measure p95/p99, throughput, disk, page cache, ingest, and merges. Choose a setup meeting SLOs at an acceptable cost, then re-verify on the exact Elasticsearch version and license being deployed.

## References

- [Dense vector field type — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Tune approximate kNN search — Elastic production guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/approximate-knn-search)
- [Optimize approximate kNN search performance and accuracy — Elastic Docs](https://www.elastic.co/docs/solutions/search/vector/knn/optimize-performance-accuracy)
- [Better Binary Quantization (BBQ) — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/bbq)
- [Evaluate kNN search settings — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-knn-eval)

Defaults, index types, dimension limits, and license terms may vary by version. Always verify documentation matching your cluster before deployment.
