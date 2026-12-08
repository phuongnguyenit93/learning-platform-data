# Vector Data Types, Dimensions, and Distance Metrics in Redis

## 1. Why Do Redis Applications Need Vectors?

A traditional keyword search system can find documents containing the phrase `"cơ sở dữ liệu"`. However, users sometimes ask `"công nghệ lưu trữ dữ liệu nhanh"`, while relevant documents do not contain those exact words. Semantic search systems commonly convert content into **embedding vectors** and query for vectors with nearby meaning.

For example, a Java application managing courses:

```text
Document A: "Học Redis cache và TTL"
Document B: "Sử dụng bộ nhớ đệm để giảm độ trễ"
Document C: "Học làm bánh mì"

                       Embedding model, e.g. version M
             +--------------------------------------------+
Document A --|                                            |--> vector A
Document B --|           same vector space                |--> vector B
Document C --|                                            |--> vector C
Query ------>|                                            |--> vector Q
             +--------------------------------------------+

Redis vector search: find vectors close to Q under a defined metric.
Application: enforce access permissions, exclude stale content, return relevant docs.
```

A vector can represent text, images, audio, or product attributes. However, **Redis does not understand semantics from vectors on its own**: meaning comes from the embedding model, training data, and how the application generates vectors.

This lesson belongs to the **Search and Vector** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, connecting Redis with Strings, Hashes, JSON, Sorted Sets, TTL, persistence, replication, clustering, Java clients, and performance benchmarking. It focuses on answering three questions:

1. **What data types represent vectors**, and where are they stored in Redis?
2. **How does dimensionality (DIM)** affect data, accuracy, and resources?
3. **How do distance metrics** define "close" and "similar"?

### Learning Outcomes

After this lesson, you will be able to:

- Explain embeddings, vectors, dimensions, norms, similarity, and distance.
- Distinguish Redis Search vector fields from Redis **Vector Sets** and Hashes/JSON holding embeddings.
- Choose `FLOAT32`, `FLOAT64`, and lower-bit types per version, and control binary payload lengths.
- Hand-compute `L2`, `COSINE`, and `IP` and determine top-K ordering.
- Create `FLAT` or `HNSW` vector indexes, run KNN queries, and apply metadata filters in Redis Search.
- Use Vector Sets `VADD`, `VDIM`, and `VSIM` where environments support Redis 8+.
- Manage model versions, dimension mismatches, normalization, precision, ANN recall, and Java operations.

## 2. What Is an Embedding Vector?

In a `d`-dimensional space, a vector is written:

\[
\mathbf{x}=[x_1,x_2,\ldots,x_d]
\]

Each element `x_i` is a numeric component. Example:

```text
A = [0.8, 0.1, -0.4]      d = 3
B = [0.7, 0.2, -0.5]      d = 3
C = [-0.1, 0.9, 0.2]      d = 3
```

In an illustrative problem, A and B might be mapped by a model from similar content, while C represents unrelated content. Yet **never assume** that the first dimension always means "importance," the second "sentiment," or that any two models define dimensions identically.

### 2.1. Embeddings Differ from Business Metadata

| Component | Example | Typical Storage | Role |
|---|---|---|---|
| Source text | `"Redis phù hợp cache"` | Database, Redis Hash/JSON | Content for display/verification |
| Embedding | `[0.12,-0.30,...]` | Redis vector field or Vector Set | Measuring similarity in numeric space |
| Model ID/version | `embed-v3` | Metadata + index config | Tracks origin and embedding semantics |
| Category | `database` | TAG/Hash/JSON | Structured filtering |
| Update timestamp | `updatedAt` | NUMERIC/Hash/JSON | Freshness filtering and recovery |
| ACL/tenant | `tenant-42` | Metadata and permission layer | Prevents cross-customer result leaks |

**Vector similarity does not equal content validity.** Two close vectors may belong to an inaccurate, expired, or unauthorized document. You must combine metadata and source data checks.

### 2.2. Embedding Outputs Depend on the Model

Model M may output `d=384` dimensions, while Model N outputs `d=768` or `d=1536`. These sizes are **common examples**, not parameters Redis chooses for the model.

All embeddings in an index sharing one vector field must align on:

1. **Dimensionality**.
2. **Coordinate ordering and vector space** (same model, same version, or compatibility guarantees).
3. **Preprocessing**: text normalization, chunking, tokenization, and content type.
4. **Vector normalization policy** and query metric.
5. **Numeric type, serialization, and endianness** if stored in binary.

Two models both producing 768-dimensional vectors **do not imply** distances between vectors from the two models are meaningful. When changing models, regenerate embeddings and version indexes.

## 3. Ways to Store Vectors in Redis: Do Not Confuse "Field" with "Data Type"

There are **two feature tracks** to distinguish.

### 3.1. Redis Search: VECTOR Field in a Hash/JSON Index

Redis Query Engine / Redis Search creates a **secondary index** over a vector field inside a Redis Hash or JSON document:

```text
Redis Hash: doc:001
    title      -> "Học Redis"
    category   -> "database"
    embedding  -> <binary FLOAT32 blob>
               |
               v
FT.CREATE ... SCHEMA embedding VECTOR FLAT/HNSW ...
               |
               v
FT.SEARCH ... KNN ... -> IDs, distance, metadata
```

Or:

```text
RedisJSON: jdoc:001
{
  "title": "Học Redis",
  "category": "database",
  "embedding": [0.1, 0.2, ...]
}
               |
               v
FT.CREATE ... ON JSON SCHEMA $.embedding AS embedding VECTOR ...
```

Here, **a vector field is a Search-indexed field**, not a Redis key with `TYPE=vector`. The source remains a Redis Hash or RedisJSON document. The index can choose `FLAT`, `HNSW`, and on compatible releases, `SVS-VAMANA`.

### 3.2. Redis Vector Sets: Dedicated Data Type from Redis 8

Redis 8.0 introduces **Vector Sets**, providing commands:

- `VADD key ... element`: adds/updates an element's vector.
- `VDIM key`: reads the dimensionality used in the Vector Set.
- `VEMB key element`: retrieves an approximate reconstructed vector stored for the element.
- `VSIM key ...`: finds elements similar to a query vector or existing element.
- `VCARD key`: counts elements.

Vector Sets use approximate indexing and commonly normalize/quantize vectors to optimize **cosine-style similarity**. This is a **different API and storage type** from `FT.CREATE VECTOR`, without shared schemas or Search's selectable metrics.

| Criterion | Redis Search VECTOR Field | Redis Vector Sets |
|---|---|---|
| Underlying storage | Binary Hash field or JSON array | Vector Set key holding elements |
| Dimension definition | `DIM` in `FT.CREATE` schema | Vector dimension upon Set creation; inspect via `VDIM` |
| Search model | `FT.SEARCH` KNN/range, metadata filters | `VSIM` by vector/element, Vector Set attribute filter |
| Metrics | `L2`, `IP`, `COSINE` | Cosine-oriented similarity |
| Index | `FLAT`, `HNSW`, `SVS-VAMANA` per version | Dedicated vector set indexing structure |
| Returned score | **Distance** per index metric; lower is usually better | **Similarity score**; higher is better |
| Version support | Search-capable Redis deployment | Redis Open Source 8.0+ and supporting environments |

**Never mix syntax across the two:** `FT.SEARCH idx ...` does not automatically query a Vector Set; `VSIM key ...` does not use an `FT.CREATE` schema.

## 4. What Is Dimension (DIM) and How Is It Checked?

If a vector contains 3 numbers, `DIM=3`. If an embedding contains 768 numbers, `DIM=768`. In a Redis Search vector index, the query vector **must match the exact dimensionality declared in the index**.

```text
Index VECTOR ... TYPE FLOAT32 DIM 3

Valid:
  [0.1, -0.2, 0.7]       element count = 3

Invalid:
  [0.1, -0.2]            missing 1 dimension
  [0.1, -0.2, 0.7, 1.0]  1 extra dimension
```

### 4.1. Why Can't You Pad Arbitrarily?

If a model outputs 384 dimensions while an index defines 768, **never append 384 zeros** to "fill DIM." You alter the vector space with no guarantee that distance computations remain meaningful against indexed vectors.

Likewise, truncating 768 down to 384 dimensions by dropping the second half is not a validated dimensionality-reduction technique. To reduce dimensions, use a model supporting configurable output dimensions or a tested projection/reduction method, then **update the entire index** consistently.

### 4.2. DIM and Minimum Memory Payload

With `d` dimensions and `b` bytes per element:

\[
\operatorname{payloadBytes}=d\times b
\]

Example with `d=768`:

| Element Type | Bytes/Dimension | Raw Payload of One 768D Vector |
|---|---:|---:|
| `FLOAT64` | 8 | 6,144 bytes (6 KiB) |
| `FLOAT32` | 4 | 3,072 bytes (3 KiB) |
| `FLOAT16` or `BFLOAT16` | 2 | 1,536 bytes (1.5 KiB) |
| `INT8` or `UINT8` | 1 | 768 bytes |

This is **raw payload only**, excluding indexes, graph edges, metadata, key/Hash/JSON overhead, allocator, replication, persistence, and buffers. With 1 million FLOAT32/768D vectors, raw payloads alone reach nearly **3.07 GB** (decimal) before index overhead.

### 4.3. Is Higher DIM Always Better?

**No.** Higher DIM increases storage, transfer, distance computation, and index build costs; retrieval accuracy also depends on the model, task, data quality, chunking, metric, and training.

| High DIM | Low DIM |
|---|---|
| Can preserve more features with a suitable model | Lower memory and bandwidth |
| Higher distance and index costs | Easier to achieve higher throughput |
| Does not guarantee better semantics | May lose information if reduced improperly |

Base decisions on empirical evaluation metrics like recall@K, precision@K, MRR, nDCG, latency, memory, and total cost—not the slogan "more dimensions are always more accurate."

## 5. Vector Element Types and Numeric Precision

An embedding is a **sequence of numbers**, yet those numbers can be stored in several formats. Redis Search supports types depending on version:

| TYPE | Characteristics | Notes |
|---|---|---|
| `FLOAT32` | 32-bit floating point, broad standard choice | Balances precision and memory |
| `FLOAT64` | 64-bit floating point, higher precision | Double the bytes of FLOAT32 |
| `FLOAT16` | 16-bit, shorter mantissa, less memory | Requires Redis Search 2.10+ or integrated equivalent |
| `BFLOAT16` | 16-bit, retains wide exponent range, lower precision | Requires Redis Search 2.10+ or integrated equivalent |
| `INT8` | 8-bit signed, quantized vectors | Version-dependent, from Redis 8; benchmark recall |
| `UINT8` | 8-bit unsigned, quantized vectors | Version-dependent, from Redis 8; needs matching scale/zero-point |

In Redis Search, not **every index algorithm** supports all TYPEs. For instance, quantized types and `SVS-VAMANA` support carry release-specific constraints. Before deploying, check official documentation for your **exact Redis version, module/Query Engine version, and CPU architecture**.

### 5.1. FLOAT32 and FLOAT64

FLOAT32 fits most model embeddings. Java commonly uses `float[]` for FLOAT32; `double[]` does not match a FLOAT64 blob unless **byte layout matches the schema**.

Example:

```text
float32[3]:  3 x 4 = 12 bytes
float64[3]:  3 x 8 = 24 bytes
```

If an index requires `TYPE FLOAT32 DIM 3`, a 24-byte payload of three doubles is **not** a valid vector for that schema. Redis does not automatically downcast 64-bit values to 32-bit.

### 5.2. FLOAT16/BFLOAT16 and Quantization

FLOAT16 and BFLOAT16 halve payload size relative to FLOAT32, yet the two formats **differ**:

- FLOAT16 allocates more bits to relative precision over a narrower dynamic range.
- BFLOAT16 allocates more bits to the exponent, preserving a magnitude range close to FLOAT32 at the expense of fewer mantissa bits.

INT8/UINT8 typically require **quantization** strategies with scaling and possibly zero-points; naively casting `(byte) x` across embeddings destroys information or overflows. Compression can shift distances and nearest-neighbor rankings. Evaluate recall on a real dataset before switching TYPEs.

### 5.3. NaN, Infinity, and Zero Vectors

A healthy vector for similarity search must have:

- Exact DIM and TYPE.
- Finite components only (no NaN, `+inf`, `-inf`).
- For cosine, **non-zero norm**: the angle with a zero vector is undefined.
- Non-empty data rather than encoder failure outputs.
- Model version matching the index.

Validate in Java before calling Redis; never catch an error and fill the vector with zeros just to "push it through."

## 6. Three Metrics: L2, COSINE, and IP

Redis Search vector indexes support standard `DISTANCE_METRIC` values: `L2`, `COSINE`, and `IP`. Given two vectors `u` and `v` of the same DIM, distances must be interpreted under the **specific metric contract**.

### 6.1. L2 — Euclidean Distance

\[
d_{\mathrm{L2}}(u,v)
=\sqrt{\sum_{i=1}^{d}(u_i-v_i)^2}
\]

L2 treats vectors as points in space, measuring straight-line segment length between them. Smaller L2 ⇒ closer points, factoring in both direction **and magnitude**.

Example:

```text
u = [1, 2]
v = [4, 6]
L2 = sqrt((1-4)^2 + (2-6)^2)
   = sqrt(9+16)
   = 5
```

If two vectors share direction yet one is 10x longer, L2 can be huge; embedding magnitudes produced by the model strongly influence results.

### 6.2. COSINE — Angular Distance

Cosine similarity is defined as:

\[
\mathrm{cosSim}(u,v)
=\frac{u\cdot v}{\|u\|_2\|v\|_2}
\]

Redis Search uses **cosine distance**:

\[
d_{\mathrm{COSINE}}(u,v)=1-\mathrm{cosSim}(u,v)
\]

For non-zero vectors:

| Relationship | Cosine Similarity | Cosine Distance |
|---|---:|---:|
| Same direction | 1 | 0 |
| Orthogonal | 0 | 1 |
| Opposite direction | -1 | 2 |

**Lower distance means more similar.** Never confuse the distance score returned by Redis with cosine similarity: a document with `distance=0.1` means cosine similarity near 0.9, not "only 10% similar" under an arbitrary interpretation. Even 0.9 is **not a probability** that the document is correct.

Cosine usually fits semantic embeddings where **direction** matters more than magnitude; still, the best metric depends on model training and evaluation.

### 6.3. IP — Inner Product and How Redis Turns It Into Distance

Inner product (dot product) is:

\[
u\cdot v=\sum_{i=1}^{d}u_i v_i
\]

In Redis Search, metric `IP` is expressed as a **distance**:

\[
d_{\mathrm{IP}}(u,v)=1-u\cdot v
\]

Thus **smaller IP distance ⇒ larger dot product ⇒ ranked earlier**. IP distance **can be negative** when the dot product exceeds 1, and is not bounded to 0–2 like cosine distance.

Do not see `distance=-9` and assume a bug; that happens under `IP` with unnormalized vectors whose dot product equals 10. Conversely, Vector Sets' `VSIM ... WITHSCORES` reports *similarity* on its own scale, not Redis Search's IP distance formula.

## 7. Numeric Comparison: Same Query, Three Metrics Give Different Rankings

Given a query and three 2D vectors:

```text
q = [1,   0]       norm = 1
A = [10,  0]       norm = 10   (same direction, large magnitude)
B = [0.8, 0.6]     norm = 1    (slight angle offset, close in coordinates)
C = [-1,  0]       norm = 1    (opposite direction)
```

Mathematical results:

| Candidate | L2 from q | Cosine Distance | IP Distance = 1-dot |
|---|---:|---:|---:|
| A | 9 | 0 | -9 |
| B | \(\sqrt{0.4}\approx0.63246\) | 0.2 | 0.2 |
| C | 2 | 2 | 2 |

**Order from nearest to farthest:**

- Under `L2`: **B → C → A**.
- Under `COSINE`: **A → B → C**.
- Under `IP`: **A → B → C**.

This demonstrates why **choosing a metric is not decorative**. On the exact same three vectors, L2 deems A very far because of magnitude 10, while cosine sees A aligned identically with the query.

### 7.1. Intuitive Normalization Example

With `q=[1,0]` and `A=[10,0]`:

```text
cosSim(q,A) = (1*10 + 0*0) / (1*10) = 1
cosDistance(q,A) = 0
L2(q,A) = 9
IPDistance(q,A) = 1-10 = -9
```

Therefore, a threshold such as `distance < 0.3` **cannot be transferred unchanged** across L2, COSINE, and IP. Thresholds must be tied to the metric, model, and evaluation dataset.

## 8. Vector Normalization and Consequences When Changing Metrics

L2 norm of a vector:

\[
\|v\|_2=\sqrt{\sum_i v_i^2}
\]

Normalizing to a unit vector:

\[
\hat v=\frac{v}{\|v\|_2}\quad(\|v\|_2>0)
\]

When **both query and document are normalized to unit length**:

\[
\hat u\cdot\hat v=\mathrm{cosSim}(\hat u,\hat v)
\]

and:

\[
\|\hat u-\hat v\|_2^2
=2(1-\hat u\cdot\hat v)
=2\,d_{\mathrm{COSINE}}(\hat u,\hat v)
\]

Consequently, with consistently normalized data and exact arithmetic, these metrics can **yield identical rankings** while **returned distances remain on different scales**:

- COSINE distance = `1 - dot`.
- IP distance = `1 - dot` for unit vectors.
- L2 distance = `sqrt(2 × cosineDistance)`.

When vectors are unnormalized, rankings can diverge substantially. Additionally, ANN/quantization/numeric rounding can make actual results differ slightly from ideal math.

### 8.1. Zero Vectors Must Be Rejected Before Cosine

For `v=[0,0,0]`, the norm is 0, making cosine's denominator 0. Do not coerce it to similarity 0 and push to Redis. Instead:

1. Detect zero vectors/NaN right after embedding generation.
2. Log the cause: empty input, encoder failure, fallback response.
3. Refuse to create an index entry or fall back to a designed text search.
4. Never synthesize zero vectors to "pad DIM."

### 8.2. Selecting Metrics Aligned with Your Embedding Model

| Case | Option to Test | Why |
|---|---|---|
| Text semantic embeddings | `COSINE` is a common baseline | Direction encodes semantics |
| Models trained for dot-product retrieval | `IP` | Matches the model's training objective |
| Feature vectors on calibrated coordinate scales | `L2` | Per-dimension deviations and magnitude matter |
| L2-normalized embeddings | Test COSINE/IP/L2 | Mathematically order-equivalent; pick by performance |
| Quantization or ANN used | Benchmark all on labeled sets | Measured distances may carry noise |

Never pick a metric simply because "similarity" sounds nicer. Optimize around retrieval goals and real latency/memory constraints.

## 9. Redis Search: Declaring VECTOR Fields with DIM and Metric

For Hash, an example index using `FLOAT32`, 3 dimensions, and `COSINE`:

```redis
FT.CREATE idx:lab:vectors:hash
  ON HASH PREFIX 1 lab:vec:doc:
  SCHEMA
    title TEXT
    category TAG
    embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
```

This is **one Redis command wrapped across lines for readability**; in `redis-cli`, send all arguments in one call or one line. The `6` after `FLAT` is the **count of attribute parameter tokens** (3 name/value pairs), **not DIM**.

For RedisJSON, declare the field via JSONPath:

```redis
FT.CREATE idx:lab:vectors:json
  ON JSON PREFIX 1 lab:vec:jdoc:
  SCHEMA
    $.title AS title TEXT
    $.category AS category TAG
    $.embedding AS embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
```

Create sample documents on a Redis deployment with RedisJSON and Search:

```bash
redis-cli JSON.SET lab:vec:jdoc:001 '$' '{"title":"Cache trong Redis","category":"database","embedding":[1,0,0]}'
redis-cli JSON.SET lab:vec:jdoc:002 '$' '{"title":"Lưu dữ liệu trong bộ nhớ","category":"database","embedding":[0.8,0.6,0]}'
redis-cli JSON.SET lab:vec:jdoc:003 '$' '{"title":"Nấu ăn tại nhà","category":"lifestyle","embedding":[-1,0,0]}'
redis-cli FT.INFO idx:lab:vectors:json
```

These three embeddings were **hand-picked for mathematical illustration**, not output by a real language model. The index has `DIM 3` so query vectors also need three elements. A 384-dimensional embedding model **cannot query** a DIM=3 index merely by changing names.

### 9.1. Distinguishing Hash Binary vs. JSON Numeric Array

| Storage | Embedding Field | How Sent |
|---|---|---|
| `ON HASH` | Hash field containing binary-safe blob | `HSET doc:key embedding <raw FLOAT32 bytes>` |
| `ON JSON` | JSON property is numeric array | `JSON.SET doc:key '$.embedding' '[0.1,0.2,0.3]'` |

With Hash, never send string `"0.1,0.2,0.3"` expecting Redis to interpret three floats. Hash indexes typically expect **raw floating-point bytes matching TYPE and DIM**. With JSON, send a numeric array, not a JSON string containing array brackets like `"[\\"0.1\\",...]"`.

### 9.2. Index Types: FLAT, HNSW, SVS-VAMANA

| Algorithm | Model | Pros | Trade-offs |
|---|---|---|---|
| `FLAT` | Computes exact distance across candidate vectors | Strong ground truth, easy recall evals | Query time typically scales with scanned vector count |
| `HNSW` | ANN (*approximate nearest neighbor*) graph | Lower latency on large sets | Higher memory/build cost; may miss true nearest neighbors |
| `SVS-VAMANA` | ANN graph with optimization/compression options | Fits large memory/throughput workloads on supporting builds | Supported features, TYPEs, and hardware depend on release |

No algorithm is "best for every case." `FLAT` fits small sets or exact baselines; `HNSW` is common for large sets; `SVS-VAMANA` is considered when your Redis version and hardware support compression needs.

Index parameters like `M`, `EF_CONSTRUCTION`, `EF_RUNTIME`, or compression trade off memory, build time, recall, and latency. When benchmarking, always hold **dataset, queries, metric, and model version** constant.

## 10. FT.SEARCH: Vector Queries and Top-K Distances

Once the index exists, a KNN query over a query vector takes the conceptual form:

```text
FT.SEARCH index_name
  "*=>[KNN K @embedding $q AS vector_distance]"
  PARAMS 2 q <raw_vector_blob>
  SORTBY vector_distance ASC
  RETURN 2 title vector_distance
  LIMIT 0 K
  DIALECT 2
```

**Never copy `<raw_vector_blob>` literally** into a terminal: it is a placeholder for the **binary argument** sent by a client to Redis. For `FLOAT32 DIM 3`, the blob must contain exact **12 bytes** encoding three floats, not comma-separated text. Redis Search KNN commands require a query dialect supporting vectors (commonly `DIALECT 2` or higher).

Meaning:

- `KNN K`: picks the K nearest neighbors per the index's declared metric.
- `@embedding`: field name created in the schema (distinct from JSON property name if aliased).
- `$q`: binary query vector parameter; use parameter binding instead of embedding raw bytes inside the query string.
- `AS vector_distance`: aliases the distance score.
- `SORTBY vector_distance ASC`: **smallest distance first**.
- `LIMIT 0 K`: requests all K results; otherwise default pagination limits can truncate returned items.

**Caution:** FT.SEARCH can apply text scoring if not sorted by distance, so never assume default return order is metric-sorted top-K without `SORTBY`.

### 10.1. KNN vs. Vector Range Queries

Two common search patterns:

| Query | Question | Result |
|---|---|---|
| KNN | "Give me the 10 nearest documents" | Up to 10, even if all are relatively far |
| Vector range | "Which documents have distance within radius r?" | Depends on threshold r; may be 0 or more than 10 |

Conceptual range syntax:

```text
FT.SEARCH idx:lab:vectors:json
  "@embedding:[VECTOR_RANGE $radius $q]=>{$YIELD_DISTANCE_AS: vector_distance}"
  PARAMS 4 radius 0.3 q <raw_vector_blob>
  SORTBY vector_distance ASC
  DIALECT 2
```

Threshold `radius=0.3` is interpreted under the **index metric**. For COSINE, 0.3 means something different from L2=0.3 or IP=0.3. Calibrate thresholds using labeled query sets to balance precision and recall.

### 10.2. Combining Metadata Filters (Hybrid Search)

Example finding only `database` documents ranked by vector distance:

```text
FT.SEARCH idx:lab:vectors:json
  "(@category:{database})=>[KNN 3 @embedding $q AS vector_distance]"
  PARAMS 2 q <raw_vector_blob>
  SORTBY vector_distance ASC
  RETURN 3 title category vector_distance
  LIMIT 0 3
  DIALECT 2
```

Metadata filters rely on indexed schema fields (TAG, TEXT, NUMERIC, GEO...), **not scanning arbitrary unindexed fields like SQL JOINs**. This avoids a common bug of "global KNN top-3 first, then filter category": if the global top-3 belong to other categories, the API could return 0 results even when valid database documents sit slightly farther away.

**Authorization and business-data checks remain mandatory** at the proper layer before returning results. A Redis tag filter does not replace ACLs, especially for tenant isolation or permissions that may change between query and response.

### 10.3. Controlling Returned KNN Payloads

If an index holds millions of vectors while the API only needs ID/title/distance, avoid returning 1536-dimensional embeddings in every result. Select specific fields in `RETURN`, cap K, and paginate. Incoming query vectors already consume ingress bandwidth; returning hundreds of large embeddings simultaneously puts heavy pressure on network and Java heap.

With a new model, cosine distances for the exact same document shift due to the new embedding space. Never carry over old model thresholds without re-evaluation.

## 11. Redis Vector Sets: VADD, VDIM, VEMB, and VSIM

Redis Vector Sets (available from Redis 8.0 on supporting deployments) provide a convenient API for **sets of vectors**. No `FT.CREATE` is required prior to using a Vector Set.

### 11.1. Runnable Example with 3D Data

```bash
redis-cli DEL lab:vecset:demo
redis-cli VADD lab:vecset:demo VALUES 3 1 0 0 north
redis-cli VADD lab:vecset:demo VALUES 3 0.8 0.6 0 northeast
redis-cli VADD lab:vecset:demo VALUES 3 -1 0 0 south

redis-cli VCARD lab:vecset:demo
redis-cli VDIM lab:vecset:demo
redis-cli VEMB lab:vecset:demo north
redis-cli VSIM lab:vecset:demo VALUES 3 1 0 0 WITHSCORES COUNT 3
```

These are geometric illustration vectors. The commands report:

- `VCARD`: 3 elements.
- `VDIM`: dimensionality 3, unless supported dimensionality reduction was used.
- `VEMB`: returns an **approximate** stored vector for the element.
- `VSIM`: returns elements by **similarity**, including similarity scores when `WITHSCORES` is passed.

**Do not assert exact numeric equality** with input vectors: Vector Sets may normalize and quantize data (often defaulting to 8-bit quantization). Nearly equidistant points can reflect measurement noise or ANN behavior.

### 11.2. VSIM Score Semantics Differ from FT.SEARCH

Per Vector Sets documentation, `VSIM WITHSCORES` returns a **similarity score** on a 0-to-1 scale where **higher means more similar**. This is neither Redis Search's `d_COSINE=1-cosSim` nor `d_IP=1-dot`.

| Mechanism | Returned Field | Desired Sort Direction |
|---|---|---|
| Redis Search `COSINE` | Distance | **ASC**: smallest first |
| Redis Search `L2` | Distance | **ASC** |
| Redis Search `IP` | Distance = `1-dot` | **ASC** |
| Vector Sets `VSIM WITHSCORES` | Similarity score | **DESC**: largest first |

Never pass a single `0.8` cutoff across both FT.SEARCH and VSIM expecting identical results. Translate/calibrate thresholds per each API's specification and empirical testing.

### 11.3. VADD Input Types and Storage

`VADD` accepts:

- `VALUES N x1 x2 ... xN`: N stringified numbers, convenient when learning in redis-cli.
- `FP32 <binary_blob>`: little-endian FLOAT32 blob, requiring a binary-safe client.
- Quantization options such as `NOQUANT`, `Q8`, `BIN` depending on command and config.

Example first insertion with `NOQUANT` (when supported):

```redis
VADD lab:vecset:noquant VALUES 3 1 0 0 north NOQUANT
```

Storage/quantization options may need to be set **when creating the set**; do not assume passing a new option in a later VADD converts existing elements.

### 11.4. VDIM and REDUCE Differ from Search DIM

`VDIM key` reports the dimensionality stored by the Vector Set. When using `VADD ... REDUCE n ...` for dimensionality reduction, VDIM may return the **reduced dimensionality**; `VSIM` queries must still follow the REDUCE input contract rather than arbitrarily truncating input vectors.

This **differs** from `DIM` in a Redis Search index field. Never use `VDIM` to check the dimensionality of a field created with `FT.CREATE`; check the index schema via `FT.INFO` and model configuration.

### 11.5. TRUTH to Verify Approximate Search

Vector Sets support the `TRUTH` option on `VSIM` to run an exact linear scan as a baseline:

```bash
redis-cli VSIM lab:vecset:demo VALUES 3 1 0 0 WITHSCORES COUNT 3 TRUTH
```

Compare this output against regular VSIM on reasonably sized datasets to evaluate retrieval quality. Never enable TRUTH by default on all production requests over millions of vectors: exact scans cost far more than ANN.

## 12. Binary Format: FLOAT32 Vectors Are Not CSV

A common integration bug:

```text
Index: TYPE FLOAT32 DIM 3
App sends: "0.1,0.2,0.3"
```

This CSV string is not a 12-byte blob of three IEEE-754 float32 numbers—it is ASCII/UTF-8 text characters. For Hash vector fields and query parameters, send a **standards-compliant binary-safe payload**.

### 12.1. Little-Endian Byte Order and Byte Count

Example with three float32 numbers:

```text
[1.0f, 0.0f, -1.0f]

IEEE-754 32-bit:
  1.0f  -> 0x3F800000
  0.0f  -> 0x00000000
 -1.0f  -> 0xBF800000

Little-endian byte sequence:
  00 00 80 3F | 00 00 00 00 | 00 00 80 BF

Total: 3 * 4 = 12 bytes.
```

Java's `ByteBuffer` defaults to **BIG_ENDIAN**, so byte order must be explicitly configured when encoding per client/Redis standards. For Redis Vector Sets `VADD FP32`, official docs require **little-endian**. For Redis Search Hash blobs, confirm the binary format and serializer with your client and apply it consistently across writes and queries.

### 12.2. Hash Fields and JSON Differ in Encoding

| Case | Sent Format | Example |
|---|---|---|
| Redis Search `ON HASH` | Binary blob | `float[]` → ByteBuffer → byte[] |
| Redis Search `ON JSON` | JSON numeric array | `[1.0,0.0,-1.0]` |
| Query `FT.SEARCH ... $q` | Binary blob per index TYPE/DIM | `PARAMS 2 q <bytes>` |
| Vector Sets `VADD VALUES 3` | Stringified numbers per VADD syntax | `VALUES 3 1 0 -1` |
| Vector Sets `VADD FP32` | Little-endian float32 blob | `FP32 <12 bytes>` |

**A JSON array cannot directly substitute for a binary query parameter** in FT.SEARCH. JSON is a document storage format for the field, whereas FT.SEARCH accepts query vectors per the search command/index protocol.

### 12.3. Validate Exact Byte Count

For FLOAT32:

\[
\operatorname{expectedLength}=4\times DIM
\]

If DIM=384, the query blob requires 1,536 bytes; DIM=768 requires 3,072 bytes; DIM=1536 requires 6,144 bytes. These figures are raw payloads excluding RESP protocol overhead.

Never call `String.getBytes(UTF_8)` on text-formatted numbers to construct a vector. Binary payloads must be encoded from **numeric values** matching the index datatype, without CSV stringification.

## 13. Java: Validating DIM and Computing Three Metrics

This pure-Java snippet requires no Redis client and serves to **validate math and inputs prior to integration**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorMathAndCodec {
    private VectorMathAndCodec() {}

    public static void validate(float[] vector, int expectedDim,
                                boolean requireNonZeroNorm) {
        if (vector == null || vector.length != expectedDim
                || expectedDim <= 0) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }
        double sumSquares = 0.0;
        for (float x : vector) {
            if (!Float.isFinite(x)) {
                throw new IllegalArgumentException("NaN/Infinity not allowed");
            }
            sumSquares += (double) x * x;
        }
        if (requireNonZeroNorm && sumSquares == 0.0) {
            throw new IllegalArgumentException("Zero vector not valid for cosine");
        }
    }

    public static byte[] toFloat32Le(float[] vector, int expectedDim) {
        validate(vector, expectedDim, false);
        ByteBuffer buffer = ByteBuffer.allocate(expectedDim * Float.BYTES)
                .order(ByteOrder.LITTLE_ENDIAN);
        for (float x : vector) {
            buffer.putFloat(x);
        }
        return buffer.array();
    }

    public static double l2(float[] a, float[] b) {
        validate(a, b.length, false);
        validate(b, a.length, false);
        double sum = 0.0;
        for (int i = 0; i < a.length; i++) {
            double diff = (double) a[i] - b[i];
            sum += diff * diff;
        }
        return Math.sqrt(sum);
    }

    public static double dot(float[] a, float[] b) {
        validate(a, b.length, false);
        validate(b, a.length, false);
        double result = 0.0;
        for (int i = 0; i < a.length; i++) {
            result += (double) a[i] * b[i];
        }
        return result;
    }

    public static double cosineDistance(float[] a, float[] b) {
        validate(a, b.length, true);
        validate(b, a.length, true);
        double na2 = dot(a, a);
        double nb2 = dot(b, b);
        return 1.0 - dot(a, b) / (Math.sqrt(na2) * Math.sqrt(nb2));
    }

    public static double ipDistance(float[] a, float[] b) {
        return 1.0 - dot(a, b);
    }

    public static void main(String[] args) {
        float[] q = {1f, 0f};
        float[] a = {10f, 0f};
        float[] b = {0.8f, 0.6f};

        System.out.println(l2(q, a));                 // 9.0
        System.out.println(l2(q, b));                 // ~0.63246
        System.out.println(cosineDistance(q, a));     // 0.0
        System.out.println(cosineDistance(q, b));     // ~0.2
        System.out.println(ipDistance(q, a));         // -9.0
        System.out.println(toFloat32Le(q, 2).length); // 8
    }
}
```

Numbers like 0.8 and 0.6 cannot be represented with exact precision in float32; compare using an epsilon tolerance in tests rather than exact string equality.

### 13.1. Catching Dimension Mismatches Before Redis

If a model returns `float[768]` while the index uses DIM=384:

```java
float[] embedding = encoder.embed(text);
VectorMathAndCodec.validate(embedding, 384, true);
```

Validation fails fast inside the application rather than issuing an invalid DIM query. **Never** call `Arrays.copyOf(embedding, 384)` treating a truncated slice as a valid embedding.

In practice, store `expectedDim` and `modelVersion` as immutable configuration for each **embedding pipeline**; at service startup, inspect FT.INFO/index schema and refuse traffic if mismatched.

### 13.2. Sending Binary via Lettuce/Jedis

With Redis Search HASH, the application must use a codec/command path preserving **raw `byte[]` intact**:

```java
// PSEUDOCODE: project-implemented RedisBinaryPort,
// not an official API of RedisCommands<String,String>.
float[] embedding = encoder.embed(content);
byte[] blob = VectorMathAndCodec.toFloat32Le(embedding, 768);

binaryPort.hsetBytes("lab:vec:doc:001", "embedding", blob);
binaryPort.hsetText("lab:vec:doc:001", "category", "database");

// Query parameter q must be a byte[] blob (never converted to UTF-8 String).
SearchResult result = binaryPort.searchKnn(
    "idx:course:embedding", "embedding", blob, 10, "database"
);
```

`encoder`, `RedisBinaryPort`, and `SearchResult` are architectural pseudocode, **not guaranteed Lettuce classes**. Use the binary-safe API of your specific client version, consult Jedis/Redis Query Engine examples, and test `byte[]` round-trips in the lab.

### 13.3. JSON Indexes Are Readable to Store, Queries Still Require Binary

With RedisJSON, stored vectors can be JSON numeric arrays serialized by Jackson in Java:

```java
// Jackson ObjectMapper serializes float[] as a JSON array.
String vectorJson = objectMapper.writeValueAsString(embedding);
// Adapter executes JSON.SET docKey $.embedding vectorJson
jsonPort.setEmbedding("lab:vec:jdoc:001", "$.embedding", vectorJson);
```

This is adapter pseudocode, not a standard Jackson/RedisJSON API. **FT.SEARCH KNN still expects query vectors formatted per schema TYPE/DIM**, not merely passing back a JSON text array.

## 14. Hybrid Search and Semantic Search vs. Filters

Suppose an application manages products:

```text
Query: "compact coffee maker"
Filters:
  category = home-appliance
  stock > 0
  price <= 3000000
  tenant = currentTenant
```

Pure vector search might return semantically close products that are **out of stock** or **unauthorized**. Redis Search supports combining KNN with indexed TAG/NUMERIC/TEXT fields.

```text
(@category:{home-appliance} @stock:[1 +inf] @price:[-inf 3000000])
  =>[KNN 10 @embedding $q AS distance]
```

**Prerequisite:** category/stock/price fields must be declared in the Search schema with compatible types. An index having only a vector field cannot filter arbitrary unindexed fields like an ad-hoc SQL WHERE clause.

### 14.1. Pre-Filtering vs. Post-Filtering Top-K Differ

A common bug:

```text
Global KNN top 10 over dataset
  -> filter category and stock
  -> only 1 matching product remains
```

In reality, many qualifying products might sit at ranks 11–100. If the API contract promises "10 nearest products **matching conditions**", use a **hybrid vector query** or controlled candidate expansion, not arbitrary post-filtering of global top-10.

The query planner can pick filter execution strategies such as candidate batching or brute-force scanning on filtered sets to optimize latency. Do not assume hybrid search "always runs global KNN first."

### 14.2. Re-Ranking and Verification

Vector search excels at candidate generation. In Q&A systems, after retrieving top-K:

1. Verify tenant/ACL and active metadata validity.
2. Check updated source content/revision.
3. Optionally apply a cross-encoder/reranker for sharper ordering.
4. Slice passages and attach required citations/sources.

Never treat low distance as proof that "a document is factually accurate." Similarity is solely a **retrieval signal**.

## 15. FLAT vs. ANN: Recall, Latency, and Memory

### 15.1. Exact Nearest Neighbors

With `FLAT`, Redis computes exact distances to find nearest neighbors **within the indexed, filter-matching candidate set**. It serves as a reliable baseline for validating ANN.

### 15.2. HNSW and Approximate Search

`HNSW` uses a graph to locate candidates efficiently, yet does not always return the exact K nearest neighbors. Parameters include:

- `M`: graph connectivity, affecting memory and recall quality.
- `EF_CONSTRUCTION`: graph-building effort, affecting build quality/speed.
- `EF_RUNTIME`: query-time exploration effort, typically raised for higher recall at higher latency cost.

Parameter tuning cannot be decided from one demo query. Benchmark on representative sets covering hard queries, rare categories, and freshly ingested data.

### 15.3. Recall@K Formula

Using FLAT as "ground truth":

```text
Exact top-5:  {A, B, C, D, E}
ANN top-5:    {A, B, D, F, G}
Intersection: {A, B, D} -> 3 elements

Recall@5 = 3 / 5 = 0.60
```

Across many queries, average recall@K while simultaneously measuring p50/p95/p99 latency, index memory, build time, throughput, and update rate. An ANN setup with high recall that is too slow or exceeds RAM still fails product needs.

### 15.4. Compression Can Alter Rankings

Compressing/quantizing embeddings saves memory, yet distances suffer quantization noise. Therefore:

- Evaluate **post-compression recall@K** against an exact baseline.
- Test vectors with very close distances; rankings flip more easily.
- Never compare raw distances across different TYPEs assuming equal precision.
- If re-ranking, retain full-precision vectors or source text in an accessible tier for re-scoring.

### 15.5. Choosing Which Index to Start With

| Scenario | Starting Direction | What Must Be Verified |
|---|---|---|
| Small dataset, exactness priority | `FLAT` | Memory and p95 latency |
| Large dataset, high QPS | `HNSW` | Recall@K when varying EF_RUNTIME and M |
| Smaller footprint needed | Compression / SVS-VAMANA if supported | TYPE/CPU compatibility, recall, and speed |
| Simple element cosine-style similarity | Vector Sets | Score rules, quantization, and filter features |
| Rich filters/metadata schemas needed | Redis Search VECTOR | Filter selectivity, index design, ACLs, and updates |

## 16. Model Versions, Schemas, and Migration Strategies

A critical bug in vector search is storing embeddings from **two different models** in the same vector field simply because both return 768 numbers. Redis validates dimension and numeric type, yet **cannot tell whether two models share the same semantic space**.

### 16.1. Safe Model Upgrade Steps

Suppose currently running:

```text
Model A: embed-course-v1
DIM: 384
METRIC: COSINE
Index: idx:course:v1
Docs: course:v1:<id>
```

To migrate to 768-dimensional Model B:

1. Build a new embedding pipeline with Model B, explicit version, and preprocessor.
2. Create a new index `idx:course:v2` with `DIM 768`, `TYPE`, and matching metric.
3. Re-embed all required documents using Model B.
4. Write new documents under namespace `course:v2:...`, tracking indexing success rate.
5. Run evaluation queries against both v1 and v2; measure recall@K, MRR, p95, memory, and errors.
6. Once v2 satisfies SLOs, shift traffic safely (canary/dual-read per design).
7. Delete old index/documents only after rollback and retention periods conclude.

**Never simply edit `DIM` on an old index expecting existing data to convert automatically.** Redis does not recompute old embeddings for the new model; an actual backfill migration is mandatory.

### 16.2. Even When Both Models Share the Same DIM

Versioning is still mandatory. Two different models can place the same sentence in completely unrelated regions of vector space. Mixing them degrades search quality **without triggering dimension-mismatch errors**, making it hard to spot if you only check Redis command success.

Store tracking metadata:

```json
{
  "documentId": "course-001",
  "embeddingModel": "course-embed-v2",
  "embeddingDim": 768,
  "contentHash": "sha256:...",
  "updatedAt": "..."
}
```

`contentHash` helps verify whether a vector reflects the latest content; do not use it in place of authorization, source validation, or version checks.

### 16.3. Ingestion Workflow and Sync Considerations

```mermaid
flowchart TD
    A["Source content + version"] --> B["Normalize and chunk"]
    B --> C["Version-pinned embedding model"]
    C --> D{"DIM / finite / norm valid?"}
    D -- No --> E["Quarantine, log error, skip index write"]
    D -- Yes --> F["Write document/hash/JSON + metadata"]
    F --> G["Search index updates"]
    G --> H["Canary queries / metrics / recall checks"]
    H --> I["Serve queries"]
```

Writing a Redis Hash/JSON document does not mean an immediate subsequent query always sees full consistency across every environment/indexing pipeline. Where strict consistency matters, verify your deployment's index update behavior and design retries/observability accordingly. Upon source deletion, ensure index and caches stop returning deleted content within policy bounds.

## 17. Redis Cluster, Persistence, TTL, and Resource Limits

### 17.1. How Much Resource Does a Large Vector Consume?

Suppose 1 million documents each contain a 1536D FLOAT32 vector:

\[
1{,}000{,}000\times1536\times4
=6{,}144{,}000{,}000 \text{ bytes}
\]

Raw payload alone is roughly **6.14 GB decimal**. Actual RAM can be much larger due to graph indexes, Hash/JSON objects, text fields, index structures, allocators, replication buffers, persistence, and other overhead.

For HNSW, graph settings and edge counts affect memory; with compression, footprint shrinks while losing precision and requiring extra benchmarking. Never size Redis instances using `DIM × TYPE × N` alone.

### 17.2. Redis Cluster and Data Placement

Redis Cluster distributes data by **key/hash slot**, not by splitting dimensions of one vector across multiple primaries. One Redis document holding a 1536D vector lives under one key on one data shard.

Distributed Search deployments can run vector queries across shards and merge results per Query Engine architecture. Do not equate this with **atomic multi-key transactions**: updating metadata/vectors across distinct keys requires handling slots, synchronization, and permissions.

Key naming design can use:

```text
course:v2:doc:000001
course:v2:doc:000002
course:v2:doc:000003
...
```

Unless multi-key atomicity is needed, avoid placing one global hash tag on every document, which funnels all load onto a single slot. In multi-tenant designs, balance partitioning, ACLs, and tenant filters; changing key prefixes also impacts `FT.CREATE PREFIX` scope.

### 17.3. TTL, Eviction, and Index Impact

TTL applies to the **source Redis key holding the Hash/JSON or Vector Set**, not independently per embedding dimension inside Hash/JSON. When a document is deleted or expires, index results update per the deployment's lifecycle.

If Redis acts solely as a rebuildable cache/index, evicted keys can be rehydrated from the primary data source. If Redis is the sole data store, eviction/failover/data loss affects both search content and auditability. Evaluate:

- `maxmemory` and eviction policies.
- RDB/AOF and fsync configuration.
- Replication and failover: acknowledged writes may not yet be persisted on replicas.
- Backups and source-rebuild procedures.
- Index rebuild duration, downtime, and fallback capability.

**Atomicity of a Redis command does not guarantee durability across every failover.**

## 18. Common Errors in Vector Search

| Symptom | Cause | How to Check |
|---|---|---|
| FT.CREATE reports missing/unknown command | Deployment lacks Search/Query Engine or missing ACL | `COMMAND INFO FT.CREATE`, version, and permissions |
| FT.SEARCH query dialect error | Dialect does not support vectors | Add `DIALECT 2` or compatible version |
| Cannot index/query 768D vector | Index has DIM 384 or wrong blob length | Check `FT.INFO`, model version, and length |
| Server rejects FLOAT32 blob | Passed CSV, wrong endianness, or 8-byte doubles | Check byte[], TYPE, DIM, and codec |
| Redis errors or invalid distances | NaN/Infinity/zero norm, wrong TYPE | Validate finiteness/norm before sending |
| Unrelated documents returned | Wrong model/version, wrong metric, poor chunking | Labeled queries, test cosine/L2/IP and embeddings |
| Unexpected cosine scores | Confused similarity with distance, wrong normalization | Check `1 - cosine` formula |
| Negative IP distance | Dot product exceeded 1 | For Redis Search IP, `d = 1 - dot`, so negative is valid |
| VSIM score 0.95 differs from distance 0.05 | Two APIs have different semantics | Never compare VSIM vs. FT.SEARCH scores directly |
| Top-K returns fewer than K | Default LIMIT, selective filter, or too few docs | Check `LIMIT 0 K` and filter conditions |
| HNSW misses exact top results | ANN is approximate | Compare with FLAT, tune EF_RUNTIME, measure recall |
| Memory exceeds `d × b × N` | Index/metadata/overhead | Check `FT.INFO`, `INFO memory`, benchmark |
| Missing results after migration | Docs not re-embedded/indexed or prefix mismatch | Check pipeline, key prefix, versions |
| Model A/B same DIM yet bad results | Different embedding spaces despite identical shape | Check model IDs and migration procedure |
| Valid query leaks unauthorized docs | Missing tenant/ACL filter | Enforce authorization in query and post-retrieval |
| p99 latency spikes | Huge queries, rare filters, hot shards, memory pressure | Inspect candidate count, K, filter policy, and shards |

### 18.1. Diagnostic Commands in Redis Search

```bash
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli FT.INFO idx:lab:vectors:json
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO replication
redis-cli SLOWLOG GET 10
```

`FT.INFO` reports schema/index statistics per version capabilities. `INFO memory` tracks Redis instance memory, while `SLOWLOG` measures server-side command execution time. Combine with Java API telemetry: embedding generation time, serialization time, Redis query latency, filter time, rerank time, and end-to-end p95/p99.

### 18.2. Diagnostic Commands for Vector Sets

```bash
redis-cli COMMAND INFO VADD
redis-cli COMMAND INFO VSIM
redis-cli VCARD lab:vecset:demo
redis-cli VDIM lab:vecset:demo
redis-cli VEMB lab:vecset:demo north
redis-cli VSIM lab:vecset:demo ELE north WITHSCORES COUNT 3
```

Run these only when Redis supports Vector Sets (8.0+). If `VADD REDUCE` was used, `VDIM` returns the reduced dimensionality; queries must adhere to the REDUCE input contract rather than assuming raw source embeddings shrunk silently.

## 19. Safety, Security, and Protecting Vector Data

Embeddings are not harmless opaque numbers. They can encode sensitive details about internal documents, users, preferences, or confidential material; in certain systems they can even be inverted or probed to infer unwanted attributes.

Rules:

1. Never let users query **another tenant's** vector space merely because embeddings look similar.
2. Enforce ACLs, TLS, secrets management, and execution permissions for `FT.SEARCH`/`VADD`/`VSIM`.
3. Avoid logging full embeddings or sensitive raw inputs unnecessarily; log safe metadata and diagnostics.
4. Maintain deletion/correction policies propagating across source data, vectors, indexes, and caches.
5. Cap K, DIM, requests/sec, and filters to prevent resource exhaustion.
6. Guard against untrusted embedded inputs; semantic similarity neither verifies factual truth nor stops prompt injection.
7. In RAG, validate document permissions and trustworthiness **before** placing content into answer context.

If calling external embedding services, review data policies, retention terms, and authorization to send content to the model provider.

## 20. Applied Scenario: Semantic Search for Redis Courses

A Java learning platform wants to return Redis lessons matching search intent even without exact keyword overlap. Source lessons:

```text
course-001: "Redis TTL và cache invalidation"
course-002: "Redis Streams consumer groups"
course-003: "Redis Cluster và replication"
course-004: "Tối ưu bộ nhớ Redis"
```

Recommended architecture:

1. **Chunking:** split long lessons into coherent passages; track document ID and chunk ID.
2. **Model version:** pin one embedding model, e.g. DIM=768 per actual model contract.
3. **Validation:** verify length=768, finite floats, non-zero norm for cosine, exclude restricted content.
4. **Storage:** store each chunk with `lessonId`, `language=vi`, `module`, `version`, and `embedding` in Hash/JSON.
5. **Index:** `FT.CREATE ... VECTOR HNSW ... DIM 768 DISTANCE_METRIC COSINE` if scale/latency require ANN; keep FLAT baseline for comparison.
6. **Query:** embed queries using the **same model/pipeline**, run KNN with `language=vi` and appropriate cohort/permission filters.
7. **Postprocess:** group chunks by lesson, deduplicate, rerank using relevance, freshness, and metadata.
8. **Response:** return lesson title, short excerpt, and internal route; never equate low distance with guaranteed factual accuracy.
9. **Monitor:** track recall@K, CTR or labeled relevance evals, latency, error rates, stale chunks, and embedding costs.
10. **Migration:** when changing models, build a versioned index and re-embed rather than mixing old and new vector spaces.

### 20.1. Why Can't You Just Pick DIM=1536 for Higher Quality?

A 1536D embedding model does not automatically outperform a 384D or 768D model on Vietnamese datasets. Results depend heavily on multilingual training, chunking, query distributions, technical vocabulary coverage, and metrics. Blindly increasing DIM raises memory and processing costs.

### 20.2. Why Are Metadata Filters Also Necessary?

If a query asks `"Redis TTL"` against an index mixing English, Vietnamese, other tenants' materials, and unpublished drafts, pure nearest neighbors might surface **unauthorized or unviewable** lessons. Filtering by `language`/`visibility` and enforcing ACLs keeps results within valid boundaries, not merely semantically close.

## 21. Hands-On Exercises

### Exercise 1 — Checking Dimensionality

Given vectors:

```text
A = [0.1, 0.2, 0.3]
B = [0.2, 0.3]
C = [0.1, 0.2, 0.3, 0.4]
```

**Task:** which vector does an index with DIM=3 accept? If B and C come from another model, should you pad/truncate or handle them differently?

**Answer:** A has valid dimensionality; B is too short, C is too long. Never pad or truncate arbitrarily; fix the pipeline or build an index matching the model. Also verify TYPE, finiteness, and model version.

### Exercise 2 — Computing L2, Cosine, and IP by Hand

```text
q = [1, 0]
A = [10, 0]
B = [0.8, 0.6]
C = [-1, 0]
```

**Answer:** L2 distances are 9, ~0.63246, and 2 respectively; cosine distances are 0, 0.2, and 2; IP distances are -9, 0.2, and 2. L2 order is B, C, A; cosine/IP order is A, B, C. Explain why L2 diverges from cosine when magnitudes differ.

### Exercise 3 — Counting Bytes for FLOAT32

An index uses `TYPE FLOAT32 DIM 384`. Compute byte size per embedding, then compare `FLOAT64` and `FLOAT16`.

**Answer:** FLOAT32 = 1,536 bytes; FLOAT64 = 3,072 bytes; FLOAT16 = 768 bytes. These are raw payloads only, excluding Redis Index/Hash/JSON overhead.

### Exercise 4 — Creating a 3D Vector Set

On Redis 8.0+:

```bash
redis-cli DEL lab:vecset:exercise
redis-cli VADD lab:vecset:exercise VALUES 3 1 0 0 a
redis-cli VADD lab:vecset:exercise VALUES 3 0.8 0.6 0 b
redis-cli VADD lab:vecset:exercise VALUES 3 -1 0 0 c
redis-cli VDIM lab:vecset:exercise
redis-cli VCARD lab:vecset:exercise
redis-cli VSIM lab:vecset:exercise VALUES 3 1 0 0 WITHSCORES COUNT 3
```

**Expected:** DIM=3, card=3. `a` is directionally closer than `b`, while `c` points opposite; **read VSIM's similarity scores** rather than equating them to Redis Search cosine distance. Repeat with `TRUTH` to see exact baseline on small data.

### Exercise 5 — Creating a Redis Search Index

On a Redis deployment supporting Query Engine and JSON:

```bash
redis-cli FT.CREATE idx:lab:exercise ON JSON PREFIX 1 lab:vec:exdoc: SCHEMA '$.title' AS title TEXT '$.embedding' AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
redis-cli JSON.SET lab:vec:exdoc:1 '$' '{"title":"A","embedding":[1,0,0]}'
redis-cli JSON.SET lab:vec:exdoc:2 '$' '{"title":"B","embedding":[0,1,0]}'
redis-cli FT.INFO idx:lab:exercise
```

**Task:** identify `DIM`, `TYPE`, `DISTANCE_METRIC`, and why `FLAT 6` does not mean 6 dimensions. Then construct a KNN query using a client capable of passing a raw 12-byte FLOAT32 blob.

### Exercise 6 — Java Codec

Using `VectorMathAndCodec`:

```java
float[] v = {1f, 0f, -1f};
byte[] bytes = VectorMathAndCodec.toFloat32Le(v, 3);
System.out.println(bytes.length); // 12
```

**Task:** verify the little-endian byte sequence in hex, test DIM=4 to confirm validation fails, and test NaN and zero vectors when requiring cosine.

**Answer:** bytes for `[1,0,-1]` equal `00 00 80 3F 00 00 00 00 00 00 80 BF`. DIM=4 or NaN must be rejected; zero vectors must be rejected when `requireNonZeroNorm=true`.

### Exercise 7 — Hybrid Search and Missing Results

Suppose global KNN top-5 yields four `category=music` documents and one `category=database` document, while the API requests five database documents. Explain why post-filtering after KNN returns only one item. Write a hybrid query structure using `(@category:{database})=>[KNN 5 ...]`.

### Exercise 8 — Evaluating ANN Recall

Exact top-5 is `{A,B,C,D,E}`, while ANN returns `{A,B,D,F,G}`. Compute recall@5; then raise ANN search effort and re-measure p95 latency. Never claim one algorithm is faster/better from a single query.

**Answer:** recall@5 = 3/5 = 0.6. Average across many queries with representative distributions.

### Exercise 9 — Model Migration

V1 of a course platform uses 384D, V2 uses 768D. Design:

- Two independent indexes/namespaces.
- Versioned re-embedding and backfill.
- MRR/recall@K and latency comparisons.
- Cutover with rollback without losing metadata/ACLs.
- Handling documents updated mid-backfill.

### Exercise 10 — Distance Thresholds and Normalization

Given `cosineSimilarity=0.85`. Compute cosine distance and explain why `0.85` cannot be treated as the probability that the document answers correctly.

**Answer:** cosine distance = 1 − 0.85 = 0.15. It is a geometric measure requiring threshold calibration against your specific model and real data.

## 22. Self-Check Questions

1. What is a vector embedding and why does Redis not generate semantic meaning by itself?
2. How does a Redis Search VECTOR field differ from Redis Vector Sets in storage and query commands?
3. Does `DIM` in FT.CREATE equal the byte length of a binary vector?
4. Why does a 768D FLOAT32 vector require 3,072 bytes?
5. Can embeddings from two different 768D models be mixed safely?
6. How do FLOAT16 and BFLOAT16 differ in precision and numeric range?
7. Why can INT8 quantization change nearest neighbors?
8. Does L2 account for vector magnitude? What about cosine?
9. What cosine distance formula does Redis Search use?
10. Does Redis Search IP return dot product or distance `1 − dot`?
11. Why can IP distance be less than 0?
12. When both vectors are L2-normalized, what ranking relationship holds across COSINE/IP/L2?
13. Why is a zero vector invalid for cosine?
14. In `VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE`, what is `6`?
15. Why does KNN require `SORTBY distance ASC` and `LIMIT 0 K`?
16. Why does indexing JSON arrays in Query Engine not mean query blobs are passed as JSON arrays?
17. How does `VADD VALUES` differ from `VADD FP32` in input format?
18. Why can't `VDIM` on a Vector Set check the DIM of an `FT.CREATE` index?
19. In `VSIM WITHSCORES`, is higher or lower better?
20. How do FLAT and HNSW differ in exactness, memory, and latency?
21. How is Recall@K computed against exact top-K?
22. Why can filtering after global top-K KNN miss qualifying results?
23. Does a Redis Cluster primary automatically split one vector's dimensions across nodes?
24. Why must model upgrades manage indexes/versions/migrations even when DIM stays unchanged?
25. Does a low Redis Search distance prove a document is accurate and ready to publish?

## 23. Summary

| Question | Design Principle |
|---|---|
| **Where are vectors stored?** | Redis Search vector fields on Hash/JSON, or dedicated Vector Sets |
| **What is DIM?** | Element count of a vector; query and index must match |
| **What is TYPE for?** | Defines bit width/precision and binary payload format |
| **L2** | Euclidean distance, sensitive to coordinate differences and magnitude |
| **COSINE** | Distance = `1 − cosineSimilarity`, compares direction |
| **IP** | Redis Search distance = `1 − dotProduct` |
| **KNN** | Returns K nearest neighbors under metric; lower distance comes first |
| **FLAT** | Exact baseline, fits small sets or strict exact-match needs |
| **HNSW** | Approximate nearest neighbors, requires measuring recall–latency |
| **Vector Sets** | VSIM returns similarity scores, unlike Search distances |
| **Normalization** | Can align metric rankings, yet score scales still differ |
| **Java** | Validate DIM/finiteness/norm, send exact bytes and ByteOrder |
| **Migration** | Model version is part of schema, requiring re-embedding |
| **Security** | Vector similarity does not replace permission/tenant filters |
| **Operations** | Monitor recall, latency, memory, index stats, and stale data |

**Key takeaway:** dimensionality and element type govern **how vectors are represented**, while the metric governs **what counts as close**. Three metrics—`L2`, `COSINE`, and `IP`—can produce different rankings on the exact same data. A sound vector search system goes beyond getting `FT.SEARCH` or `VSIM` to run: it enforces consistent embedding models, exact DIM/TYPE/encoding, recall tests on real data, strict access controls, and disciplined migrations whenever models change.

### Official Redis Documentation

- [Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/) — DIM, TYPE, metrics, and indexing/querying.
- [Vector field options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/) — FLAT/HNSW/SVS-VAMANA and parameters.
- [FT.CREATE](https://redis.io/docs/latest/commands/ft.create/) — schemas, VECTOR, PREFIX.
- [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — KNN, PARAMS, SORTBY, DIALECT.
- [Vector query syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) — KNN, VECTOR_RANGE, hybrid filters.
- [Redis Java/Jedis vector search](https://redis.io/docs/latest/develop/clients/jedis/vecsearch/) — binary Hash vectors, JSON arrays, and Java queries.
- [Vector Sets overview](https://redis.io/docs/latest/develop/data-types/vector-sets/) — Vector Sets and similarity algorithms.
- [VADD](https://redis.io/docs/latest/commands/vadd/), [VSIM](https://redis.io/docs/latest/commands/vsim/), [VDIM](https://redis.io/docs/latest/commands/vdim/), [VEMB](https://redis.io/docs/latest/commands/vemb/) — Vector Set commands from Redis 8.
