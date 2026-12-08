# Choosing FLAT or HNSW Vector Indexes in Redis Search

## 1. The Problem: Finding Nearest Vectors to a Query

In a learning platform, Redis can store lesson metadata, caches, sessions, counters, Streams, and vector representations (*embeddings*) of content. An embedding is typically a sequence of numbers produced by a machine learning model. Lessons with similar meanings tend to have nearby vectors under a chosen distance metric.

Suppose a service needs to find the 10 lessons closest to a user's question out of 2 million lessons. Two primary approaches exist:

- **FLAT:** compares the query vector against candidate vectors using exact search (*exact nearest neighbors*).
- **HNSW:** maintains a multi-layer proximity graph to perform faster *approximate nearest neighbor* (ANN) search across many workloads.

Choosing the wrong structure causes two kinds of issues: FLAT computes too many distances at large scale, or HNSW misses the best neighbors due to trading accuracy for speed.

**Learning objectives:** explain the differences between FLAT and HNSW; understand `KNN`, `DIM`, `TYPE`, `DISTANCE_METRIC`, `M`, `EF_CONSTRUCTION`, `EF_RUNTIME`; create sample indexes and queries; evaluate recall, latency, RAM, and metadata filter impacts; and make evidence-based choices for Java applications.

**Scope:** vector search requires a Redis server with **Redis Query Engine / Search vector-indexing capabilities** (such as Redis Stack, RediSearch, or a Redis build integrating those features). Standard Redis offering only String, Hash, Set, and Sorted Set commands **does not automatically include** `FT.CREATE`, `FT.SEARCH`, or vector indexes. Verify deployment capabilities before applying.

## 2. Key Concepts Before Choosing an Algorithm

Query vectors and indexed vectors must have compatible structures:

```text
Document:
  product:42
  title       = "Redis cơ bản"
  category    = "database"
  embedding   = [0.12, -0.35, 0.08, ...]  (d dimensions)

Learner's query
     |
     v
Embedding model -> query vector (also d dimensions)
     |
     v
Vector index + metadata conditions
     |
     v
Top K results with distance/score
```

| Term | Meaning | Implementation Notes |
| --- | --- | --- |
| **Vector/embedding** | Numeric sequence representing an entity. | Vectors must share compatible models and preprocessing. |
| **DIM** | Number of dimensions per vector. | Must match element counts of query and stored vectors. |
| **TYPE** | Numeric element type, e.g. `FLOAT32`. | Determines blob byte size and encoding. |
| **DISTANCE_METRIC** | Proximity measure such as `COSINE`, `L2`, `IP`. | Never swap metrics without re-evaluating results. |
| **KNN K** | Requests K nearest neighbors. | Actual count may be under K if fewer valid candidates exist. |
| **Top-K recall** | Fraction of true neighbors found in ANN results. | Use FLAT as the baseline over identical candidates and metric. |
| **Filter** | Metadata conditions like language, tenant, category. | Can change both latency and search execution strategy. |

**Distinguishing distance from similarity:** many Redis vector queries return **distance**, where **smaller values mean closer**. Never display raw `distance` as "90% similarity." For `COSINE`, converting to cosine similarity must match the server's metric definition; for `L2` or `IP`, do not apply a single shared percentage formula.

## 3. FLAT: Exact Nearest-Neighbor Search

FLAT stores vectors to support direct comparison against queries. For a KNN query unaffected by external constraints, the algorithm can compute distances to **every valid candidate vector** and keep the K best results.

```text
Query q
  |
  +-- distance(q, v1)
  +-- distance(q, v2)
  +-- distance(q, v3)
  +-- ...
  +-- distance(q, vN)
  |
  v
Pick K smallest distances
```

### Advantages

- **Exact results under the metric** across the evaluated candidate set; ideal as *ground truth* when benchmarking an approximate index.
- **Simple model**, easy to explain and test; no graph traversal with recall parameters to tune.
- **Relatively low index-structure overhead** compared to HNSW in many cases, as no neighbor-graph edges are maintained.
- **Strong baseline** for small datasets, infrequent queries, or selective filters leaving very few candidates.

### Trade-offs

With `N` candidates of `d` dimensions each, distance computation scales roughly with **`N × d`**, alongside top-K, filtering, and response serialization costs. As N grows large, latency can rise sharply when scanning most of the dataset.

FLAT **is not automatically faster than HNSW** on every small query, nor does RAM equal the exact raw vector blob size: indexes carry metadata, allocator overhead, and management structures. Measure with identical data and hardware.

**Good fits:** 5,000 passages queried infrequently; queries filtered to one `courseId` with dozens of vectors; or requiring an exact baseline to evaluate ANN quality.

## 4. HNSW: Approximate Nearest Neighbor Graph

**Hierarchical Navigable Small World (HNSW)** organizes vectors into a multi-layer graph structure. Queries start from upper-layer representative nodes and navigate downward toward regions containing nearby neighbors.

```text
                     Upper layer:  A -------- E
                                    \         |
                     Middle layer:   B --- C -- E
                                     |   /    |
                     Lower layer:  [dense vectors and nearby edges]
                                              |
                                              v
                                      Top K candidates near q
```

HNSW usually **avoids comparing every vector**, dramatically improving latency and throughput on large datasets. However, graph traversal may not visit every globally closest vector: results are **approximate** and can differ from FLAT.

### Advantages

- Usually delivers **faster queries** than exhaustive search on large datasets when properly configured.
- Can achieve high recall by increasing candidate exploration, letting apps balance speed vs. quality.
- Well suited for semantic search, lesson/product recommendations, and high-QPS approximate search.

### Trade-offs

- **Consumes extra RAM for graph edges and metadata**, on top of raw vector payloads.
- **Index builds and vector insertions** consume more CPU and time than FLAT due to neighbor search and graph linking.
- **Recall is not 100% by default**; must be evaluated against real data, filters, K, and configs.
- Under heavy continuous updates/deletes, graph maintenance can impact latency and memory footprint.

Never market HNSW as guaranteed `O(log N)` across **all** datasets and configurations. Actual behavior depends on graph structure, parameters, vector distribution, filter selectivity, and Redis execution internals.

## 5. FLAT vs. HNSW Comparison Table

| Criterion | FLAT | HNSW |
| --- | --- | --- |
| Method | Direct comparison across candidate set. | Search across multi-layer neighbor graph. |
| KNN Accuracy | **Exact** for the metric and properly scoped candidates. | **Approximate**; recall must be measured. |
| Latency when N is large, few filters | Can climb steeply due to scanning many vectors. | Usually better if graph/parameters fit workload. |
| Memory | Vectors + index overhead, relatively simple. | Vectors + graph edges + index overhead, usually higher. |
| Index build cost | Generally lower. | Generally higher. |
| Vector add/update cost | Relatively simple. | Must maintain graph links; can cost more CPU. |
| Algorithm tuning | Minimal approximation parameters. | Includes `M`, `EF_CONSTRUCTION`, `EF_RUNTIME`, and related options. |
| Highly selective filters | Can be very efficient with few candidates left. | May lose edge; depends on how Redis runs hybrid queries. |
| Benchmarking role | Ideal exact baseline. | Evaluated against FLAT for recall@K. |
| Starting fit | Small sets, exactness required, narrow filters. | Large sets, high query volume, controlled approximation acceptable. |

These are **general selection tendencies**, not performance guarantees across every Redis version or machine. With 100,000 vectors and a filter leaving 20 matches, FLAT can outperform an HNSW graph traversal; with millions of unfiltered vectors, HNSW is usually worth testing first.

## 6. Parameters Governing Effectiveness

### Common Parameters for Both

| Parameter | Meaning | Consequence of Misconfiguration |
| --- | --- | --- |
| `TYPE` | Vector element type such as `FLOAT32`. | Blob incompatibility and broken query decoding. |
| `DIM` | Vector dimensionality. | Byte length/dimension mismatch; commands may be rejected. |
| `DISTANCE_METRIC` | `L2`, `COSINE`, `IP`. | Ranks by a metric misaligned with business goals. |
| `INITIAL_CAP` | Expected initial capacity (when supported). | Affects initial allocation, not a hard permanent limit. |
| `BLOCK_SIZE` | Storage/allocation detail in certain FLAT configs. | Affects overhead/allocation; avoid tuning without cause. |

### Core HNSW Parameters

| Parameter | What It Tunes | Typical Effect When Increased |
| --- | --- | --- |
| **`M`** | Graph connectivity / neighbor count per node. | Increases RAM and build cost; can improve navigation/recall. |
| **`EF_CONSTRUCTION`** | Candidate exploration effort during graph **build**. | Slower, costlier builds; can improve graph quality. |
| **`EF_RUNTIME`** | Candidate exploration effort during **queries** (when supported). | Higher recall potential, at the expense of CPU/latency. |

`M` and `EF_CONSTRUCTION` are usually set at index creation time. `EF_RUNTIME` applies at query time and can be overridden via server-supported query options. Verify exact syntax and defaults for your Redis Query Engine version; never confuse index-creation settings with per-query options.

**Optimizing HNSW is not simply cranking every knob upward.** Increasing `M` and `EF_CONSTRUCTION` makes builds expensive without helping much on 2,000 vectors. Raising `EF_RUNTIME` can push p99 past budget for tiny recall gains.

## 7. Checking Search Capabilities Before Creating Indexes

On a test Redis instance with appropriate permissions:

```redis
INFO server
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO
```

If authorized and applicable to the Redis distribution:

```redis
MODULE LIST
```

`COMMAND INFO` should confirm Search commands are registered. Do not treat an empty `MODULE LIST` as sole proof that an integrated Search build lacks Search: packaging varies by deployment.

The `FT.CREATE` examples below require **vector indexing** in addition to basic Search commands. Use a Query Engine version supporting `VECTOR` syntax, `KNN`, `PARAMS`, and required dialects. If the server reports `unknown command` or rejects `VECTOR`, sending commands to plain Redis Strings won't fix it; check actual server capabilities.

## 8. Declaring FLAT and HNSW Indexes with FT.CREATE

For fair comparison, use **the exact same logical dataset, embedding model, DIM/TYPE/metric, filters, and queries**. Example using two prefixes to test without two indexes colliding on the same keys:

```text
prod:flat:42    -> data for FLAT index
prod:hnsw:42    -> identical data for HNSW index
```

This is a **test setup**, not a recommendation to duplicate all production data solely to run two indexes.

### Creating a FLAT Index

```redis
FT.CREATE idx:products:flat ON HASH PREFIX 1 prod:flat: SCHEMA category TAG title TEXT embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

Meaning:

- `ON HASH`: reads fields from Hash keys matching the prefix.
- `PREFIX 1 prod:flat:`: indexes only keys starting with this prefix.
- `category TAG`: enables category filtering; `title TEXT`: supports text search when needed.
- `embedding VECTOR FLAT 6 ...`: declares `embedding` as a FLAT vector field.
- `6` is the **count of configuration tokens** following `FLAT`: `TYPE FLOAT32`, `DIM 3`, `DISTANCE_METRIC COSINE`. Not vector size or doc count.

### Creating an HNSW Index

```redis
FT.CREATE idx:products:hnsw ON HASH PREFIX 1 prod:hnsw: SCHEMA category TAG title TEXT embedding VECTOR HNSW 10 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE M 16 EF_CONSTRUCTION 200
```

`10` is the count of configuration tokens following `HNSW`: six base tokens plus four tokens for `M 16` and `EF_CONSTRUCTION 200`. `DIM 3` here is purely for concise illustration; real vectors often have 384, 768, 1,536, or other dimensions dictated by the **embedding model**.

**Never** store 768D vectors in a `DIM 3` index by slicing off the first three values. That destroys semantic meaning and search quality. When changing embedding models or DIM, plan a new index/dataset and re-evaluate rather than silently mutating schemas.

### Using RedisJSON Instead of Hash

When the server supports JSON documents, schemas reference JSONPaths, such as `$.embedding AS embedding VECTOR ...`. Encoding, dimensions, and JSONPath support must be checked for your deployment. **Never** change `ON HASH` to `ON JSON` leaving payloads untouched expecting equivalence; HASH and JSON vector formats differ.

## 9. Ingesting Vectors: Bytes, Byte Order, and Schema Must Match

With `ON HASH`, vector fields are typically stored as **binary blobs**. For `TYPE FLOAT32`, each element occupies 4 bytes; a vector of `DIM d` needs **`d × 4` bytes** for float payload.

```text
Embedding [0.1, 0.2, 0.3]
       |
       v
Float32 x 3 = 12 bytes in the byte order required by Redis
       |
       v
HSET prod:flat:42 embedding <binary 12 bytes>
HSET prod:hnsw:42 embedding <binary 12 bytes>
```

For standard Redis Search FLOAT32 blobs, clients encode **little-endian**. Never run `HSET key embedding "[0.1,0.2,0.3]"` expecting Redis to convert JSON text into 12-byte Float32 for a HASH index. Binary blobs can contain `0x00` bytes, requiring binary-safe clients/codecs.

In Java, verify exact byte lengths:

```text
FLOAT32, DIM=3     -> 12 bytes
FLOAT32, DIM=768   -> 3,072 bytes
FLOAT32, DIM=1536  -> 6,144 bytes
```

**Consistent preprocessing:** all documents and queries must use the same embedding model, model version, dimensionality, metric, and normalization rules. For cosine, reject zero vectors or NaN/Infinity; validate inputs and obey engine constraints. Never mix v1 and v2 model embeddings in one index just because both share the same DIM.

### Metadata Must Be in the Search Schema

To filter by category, tenant, or language, declare filterable fields in `FT.CREATE` (e.g., `TAG`, `NUMERIC`, `TEXT` as needed). Storing `category` inside a Hash while forgetting `category TAG` in the schema prevents filter queries from working as expected.

Separate tenant prefixes or indexed tenant attributes do not replace **authorization**. Before returning results, applications must guarantee queries/routing cannot leak data across tenants.

## 10. KNN Queries: Identical Syntax, Different Candidate Search

On a Redis Query Engine supporting vector KNN, a query for the 3 nearest vectors looks like:

```text
FT.SEARCH idx:products:flat '*=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <12-byte-binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

To run against HNSW, simply swap the index name:

```text
FT.SEARCH idx:products:hnsw '*=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <12-byte-binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

Both lines are **syntax templates**: `<12-byte-binary>` is an explanatory placeholder, **not literal text you can copy and execute**. Real applications pass `query_vec` as a 12-byte binary parameter matching Float32, DIM, and byte order. Typing quotes or `\x00` in Redis CLI **does not automatically produce a valid binary blob**.

Explanation:

- `*=>[KNN 3 @embedding $query_vec AS distance]`: evaluates documents matching `*`, returning the three candidates with lowest distance on `embedding`.
- `PARAMS 2 query_vec ...`: passes one name-value pair; `2` counts arguments in the pair, not dimensionality.
- `SORTBY distance`: sorts ascending by distance; never assume default order matches this without specifying it.
- `RETURN 2 title distance`: returns only needed metadata and distance, avoiding multi-KB embeddings in responses.
- `DIALECT 2`: selects query syntax supporting vector KNN on Search-capable servers.

### KNN Filtered by Category

```text
FT.SEARCH idx:products:flat '(@category:{database})=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

Results include only documents satisfying the category predicate and valid in the index. If the filter leaves only two records, `KNN 3` cannot invent a third. Escape special characters in TAG values, sanitize user input, and verify filter syntax against the query parser.

### Closeness Is Not Absolute Relevance

KNN always picks the closest available candidates, even when the query is unrelated to every document. If your product needs a "no good match" behavior, enforce a distance threshold calibrated with real evaluation data—never assume top-1 is always right.

## 11. Metadata Filters Change the FLAT vs. HNSW Decision

In practice, most queries do not search KNN across the entire index. They also require:

```text
tenant = 42
language = "vi"
courseStatus = "PUBLISHED"
category = "database"
```

Suppose there are 2 million documents, yet a filter retains only 300 lessons in one course. Here **FLAT over 300 candidates** can be both fast and exact, even if FLAT over all 2 million documents is unviable.

Combining metadata filters with vector search is **hybrid vector search**. Redis Search picks execution strategies based on qualifying document counts and vector algorithm; in certain cases it may pre-filter or traverse candidates while checking predicates. Details and optimizers depend on version, configuration, and dataset scale.

| Filter Characteristics | Consequence to Verify |
| --- | --- |
| Unfiltered, many vectors | HNSW generally has a strong latency advantage. |
| Very selective filter | Exact search on few candidates can compete strongly. |
| Filter varies by tenant or document type | HNSW recall and latency may vary widely across groups. |
| Complex TAG/TEXT/NUMERIC conditions | Filter evaluation and list intersection may dominate cost. |
| Filter matches fewer than K docs | Returning fewer than K items is normal, not an index bug. |

**Never** benchmark only `*` queries and extrapolate to all production traffic. Benchmark multiple selectivity tiers: unfiltered, wide, medium, narrow, and realistic filter combinations.

## 12. Estimating Memory Before Choosing HNSW

With `N` vectors, `d` dimensions, and `b` bytes per element:

```text
vectorPayloadBytes = N × d × b
```

Example: `N = 1,000,000`, `DIM = 768`, `TYPE = FLOAT32` (`b = 4`):

```text
1,000,000 × 768 × 4 = 3,072,000,000 bytes
≈ 2.86 GiB vector payload (excluding index and metadata)
```

This counts only raw Float32 numbers. Both algorithms consume additional memory for Redis keys, metadata, index structures, allocators, transient build/query buffers, replication, and updates. HNSW additionally stores **graph edges**, resulting in higher overhead than FLAT.

Conceptual estimate:

```text
FLAT memory ~ vector payload + metadata/index overhead
HNSW memory ~ vector payload + graph edges + metadata/index overhead
```

Never multiply `N × M × sizeof(pointer)` expecting exact HNSW RAM: multi-layer graphs, variable link counts, allocator overhead, and version optimizations affect actual footprints. Measure on real data with your chosen index config.

### Measure at the Right Granularity

```redis
FT.INFO idx:products:flat
FT.INFO idx:products:hnsw
INFO memory
```

Fields in `FT.INFO` vary by version and index type; vector index statistics may be reported. `INFO memory` tracks whole-instance memory without cleanly separating all Search costs from source data.

`MEMORY USAGE prod:flat:42` measures only a single Hash key and its key overhead; it **cannot** reveal Search index RAM when graphs and secondary structures exist separately. To measure relative overhead, build indexes over identical isolated datasets and record before/after baselines under controlled conditions.

## 13. How to Benchmark Recall, Latency, and Throughput

Never pick FLAT vs. HNSW solely from algorithm names or third-party benchmarks. Define **product acceptance criteria** and measure on representative data.

### Step 1 — Standardize Dataset and Queries

Fix embedding model, DIM, FLOAT32 type, metric, document count, and filters. Keep evaluation queries separate from training/tuning sets. For instance, curate 1,000 queries covering Vietnamese prose, short/long inputs, hard queries, and varied tenants/categories.

Ensure document vectors in both indexes are **identical arrays**. If FLAT uses normalized vectors while HNSW uses unnormalized ones, differences prove nothing about the algorithms.

### Step 2 — Collect Ground Truth with FLAT

For each query `q`, compute `topK_exact(q)` via FLAT using **the exact same metric, filter, and K**. Save IDs and distances for comparison.

### Step 3 — Compute HNSW Recall@K

Practical definition:

```text
recall@K = |topK_HNSW ∩ topK_exact| / K
```

Example: `K=10`, HNSW retrieves 9 of FLAT's 10 neighbors:

```text
recall@10 = 9 / 10 = 0.90 = 90%
```

When filters yield fewer than K documents or multiple vectors tie in distance, adjust the ground-truth rule and denominator appropriately; otherwise strict ID matching penalizes tied distances unfairly.

**Recall does not measure semantic answer accuracy.** If the embedding model is poor, both FLAT and HNSW can return irrelevant items even when HNSW achieves 100% recall@10 against FLAT.

### Step 4 — Measure System Cost

| Metric | Meaning | Why Needed |
| --- | --- | --- |
| `p50/p95/p99 latency` | Median and high-percentile latencies. | Tail latency drives perceived slowness. |
| QPS/throughput | Queries processed per second at steady load. | Shows traffic capacity. |
| CPU | Compute for distances, filters, graph traversal. | Can bottleneck before RAM does. |
| Index memory | RAM for source data and Search index. | Dictates headroom and instance cost. |
| Build/rebuild time | Time to create/reconstruct the index. | Impacts deploys and disaster recovery. |
| Insert/update latency | Write cost during live mutations. | Crucial for write-heavy workloads. |
| recall@K | How closely ANN matches exact results. | Quantifies speed-accuracy trade-off. |

Warm up first, run multiple iterations, and maintain steady concurrency. Measure both **read-only** and **mixed read/write** phases. In multi-tenant workloads, inspect per-filter and per-tenant metrics so averages do not mask outliers.

### Step 5 — Find the Balance Point

Illustrative product criteria:

```text
recall@10 >= 0.97
p95 vector search <= 60 ms
RAM fits within operational budget
index rebuild meets recovery targets
```

These numbers are **exercise assumptions**, not default Redis SLOs. If HNSW with higher `EF_RUNTIME` reaches recall targets yet breaches p95 budgets, try tuning parameters, shrinking candidate scopes, adjusting filter strategy, or using FLAT for selective slices.

## 14. Java: Properly Encoding Little-Endian FLOAT32 Vectors

With `ON HASH`, send **`byte[]`**, never JSON text representations of vectors. The Java helper below packs a `float[]` into a little-endian Float32 blob:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class RedisVectorCodec {
    private RedisVectorCodec() {}

    public static byte[] toFloat32LittleEndian(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim || expectedDim <= 0) {
            throw new IllegalArgumentException("Invalid embedding dimension");
        }
        ByteBuffer buffer = ByteBuffer.allocate(expectedDim * Float.BYTES)
                                      .order(ByteOrder.LITTLE_ENDIAN);
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Embedding contains NaN/Infinity");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }

    public static void main(String[] args) {
        float[] embedding = {0.1f, 0.2f, 0.3f};
        byte[] payload = toFloat32LittleEndian(embedding, 3);
        System.out.println(payload.length); // 12 bytes
    }
}
```

This checks dimensionality and finiteness, yet **does not verify model version or normalization compliance**. For `COSINE`, add magnitude validation and reject all-zero vectors where disallowed by model/engine.

### Writing to Hash with Lettuce Byte Codec

Illustrative snippet preserving binary payloads:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.codec.ByteArrayCodec;
import java.nio.charset.StandardCharsets;

public class SaveVectorHashExample {
    private static byte[] bytes(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<byte[], byte[]> connection =
                     client.connect(ByteArrayCodec.INSTANCE)) {
            var redis = connection.sync();
            byte[] vector = RedisVectorCodec.toFloat32LittleEndian(
                    new float[]{0.1f, 0.2f, 0.3f}, 3);

            redis.hset(bytes("prod:flat:42"), bytes("embedding"), vector);
            redis.hset(bytes("prod:flat:42"), bytes("title"), bytes("Redis cơ bản"));
            redis.hset(bytes("prod:flat:42"), bytes("category"), bytes("database"));
        } finally {
            client.shutdown();
        }
    }
}
```

This requires Lettuce and `RedisVectorCodec` above, targeting a test Redis instance; the key matches the FLAT schema prefix `prod:flat:`. It only writes binary Hash data; **it does not create the Search index**, execute `FT.SEARCH`, or verify KNN results.

When querying from Java, choose a client or API supporting Search commands and pass `query_vec` as a **binary parameter**, matching the `FT.SEARCH` syntax of your Search version. Never concatenate raw binary bytes into a Java String and pass it through a UTF-8 codec.

Production requires TLS, ACLs, timeouts, proper connection lifecycle management, and Cluster-compatible clients. For multi-tenant users, check authorization **before** constructing queries and before returning metadata.

## 15. Updating Vectors, Switching Models, and Index Maintenance

Vector search systems are not write-once. Documents are added, edited, deleted, and expired.

### When Content or Embeddings Change

When a document updates, update its embedding consistently with metadata. The Search index updates on writes supported by the engine; do not treat indexed records as immutable. HNSW incurs graph maintenance costs, so benchmark under realistic update/delete rates.

Avoid this broken flow:

```text
1. Update title/metadata
2. New embedding fails to write due to error
3. Search returns new title paired with stale vector
```

Define acceptable consistency levels. If strict synchronization is required, write payload and embedding atomically in one Hash command where valid, or track `embeddingVersion` with reconciliation/rebuild processes; verify indexing semantics for your deployment.

### Upgrading Embedding Models

Never alter `DIM` or mix old and new vectors inside one index expecting meaningful results. Even when two models share 768 dimensions, their vector spaces differ completely.

Safe migration strategy:

1. Name the model/version and define DIM, TYPE, and metric for the new vector set.
2. Create a new key namespace and index, e.g., `idx:lessons:emb-v2`.
3. Backfill v2 vectors from source content in rate-limited batches.
4. Run the identical benchmark suite comparing recall, latency, and result quality.
5. Shift read traffic gradually while monitoring errors and load.
6. Delete v1 index/vectors only after zero clients remain and rollback has been verified.

**Never** treat a vector index as the source of truth for original text. Retain raw content, model version, and pipeline rules needed to rebuild embeddings after failures.

### TTL, Eviction, and Persistence

TTL applies to the **entire** Redis Hash or JSON key, not solely its vector field. Upon expiration/deletion, the document ceases to match Search queries once the engine processes the update. Exact index update timing, persistence/rebuild mechanics, and memory reclamation must be verified against your Redis version/deployment.

In cache systems subject to eviction, never rely on the index for permanent durability. Evaluate RDB/AOF, replication, failover, index recovery, and reindexing plans against service SLAs.

### Cluster and Load Distribution

On Search-capable Redis Clusters, data/index distribution and query routing depend on Redis Query Engine architecture and deployment, **not merely on which hash slot each Hash key lands in**. Verify shard/index coverage, per-node memory, query fan-out, and recovery behavior. Never assume HNSW automatically shards one single index evenly across every node without verification.

## 16. Step-by-Step Index Selection Workflow

```text
Start
   |
   v
Server has Search + VECTOR? --- No ---> Choose supporting deployment
   |
  Yes
   |
   v
Define DIM / TYPE / METRIC / filters / SLO
   |
   v
Need strict exactness? -------- Yes --> Test FLAT first
   |
   No
   |
   v
Candidate set usually small? -- Yes --> Benchmark FLAT + filter
   |
   No
   |
   v
Large set, high QPS, ANN acceptable?
   |
   v
Benchmark HNSW with M/EF_CONSTRUCTION/EF_RUNTIME
   |
   v
Meets recall, p95/p99, RAM, build time?
   |
   +---- No: tune, partition, revisit filters or FLAT
   |
   +---- Yes: deploy with monitoring + rebuild plan
```

**Initial choices by context:**

| Context | Initial Experiment | What to Verify |
| --- | --- | --- |
| 2,000–10,000 vectors, low QPS | FLAT | Latency sufficient; RAM and growth curve. |
| Millions of vectors, continuous semantic search | HNSW | Recall@K, p95/p99, graph memory, build/update cost. |
| `tenantId` filter leaves only ~30 vectors | FLAT or hybrid exact | Proper index filter, planning overhead. |
| Exact results under metric mandatory | FLAT | Embedding quality, tie-breaks, full K coverage. |
| Very tight RAM ceiling | FLAT first, then measure both | **Actual** index memory, not just raw blobs. |
| Heavily mutating dataset | Benchmark both FLAT/HNSW under writes | Insert/update/delete latency, index consistency. |
| Embedding model changes frequently | Versioned index design | Rebuild duration, dual-index memory for v1+v2. |

Never use vector count as a **single hard cutoff**: DIM, metric, CPU, filters, document size, and QPS can yield drastically different outcomes at the same N.

## 17. Common Errors

| Symptom | Cause | Diagnosis / Fix |
| --- | --- | --- |
| Redis reports `unknown command FT.CREATE`. | Server lacks Search capability or command disabled. | Check `COMMAND INFO FT.CREATE`, deployment, and ACLs. |
| Index created yet zero docs indexed. | Wrong PREFIX, mismatched key type/field name, sync lag. | Inspect keys, `FT.INFO`, Hash/JSON data, and indexing state. |
| Writing `"[0.1,0.2]"` triggers index error. | JSON text string is not a HASH FLOAT32 binary blob. | Encode little-endian and verify `d × 4` bytes. |
| KNN returns nonsensical results. | Wrong model version, DIM, metric, normalization, or vector decoding. | Audit pipeline end-to-end from embedding to query. |
| HNSW differs from FLAT. | ANN is non-exact or indexes/filters differ. | Measure recall@K over identical dataset and metadata. |
| HNSW spikes RAM sharply. | Graph overhead, high M, duplicated data/indexes. | Compare index memory, `INFO memory`, test lower M. |
| HNSW builds too slowly. | High M/EF_CONSTRUCTION, heavy writes, or CPU shortage. | Monitor build time, CPU, and ingest rate. |
| Raising EF_RUNTIME slows queries. | Exploring more candidates costs CPU for recall gains. | Plot recall-latency curve rather than raising unboundedly. |
| Very narrow filter yet HNSW isn't fast. | Hybrid search still processes candidate sets/filters. | Benchmark identical filters across FLAT and HNSW. |
| `KNN 10` returns only 3 results. | Only three docs pass filter or remaining data missing/invalid. | Check valid candidate counts and index scope. |
| `SORTBY` produces odd ordering. | Sorting wrong field or treating distance as similarity. | Sort ascending by distance alias and check metric. |
| Java query vector wrong byte count. | Wrong byte order, UTF-8 encoding, DIM mismatch. | Unit test byte round-trips and compare `expectedDim * 4`. |
| FT.INFO RAM low yet Redis RAM high. | Source data, index, overhead, fragmentation differences. | Measure both index and server levels; never rely on one stat. |
| Expired key still appears in results. | Index update, app cache, or read replica lag. | Inspect source key, Search endpoint, TTL, and sync flow. |

## 18. Hands-On Labs

### Exercise A — Build Two Indexes with the Same Schema

On a test Redis with Search VECTOR support, run both `FT.CREATE` commands from Section 8. Explain why FLAT uses `6`, HNSW uses `10`, and how many bytes `DIM 3` FLOAT32 requires per vector. If changing `DIM` to `768`, explain which parts of the index and Java pipeline must change.

### Exercise B — Ingest Vectors and Search

Create three products:

```text
prod A: category=database, embedding=[1, 0, 0]
prod B: category=database, embedding=[0, 1, 0]
prod C: category=network,  embedding=[0, 0, 1]
```

Encode little-endian Float32 and load copies into both FLAT and HNSW namespaces. Query `KNN 2` for `[1, 0, 0]` under `COSINE`; then add filter `category=database`.

Explain why `prod A` must rank closest under cosine, while B and C tie in distance prior to filtering. When only two database candidates remain, observe both indexes' outputs and compare distances.

### Exercise C — Compute Raw Memory Budget

A service stores 5 million 384D FLOAT32 vectors. Compute vector payload:

```text
5,000,000 × 384 × 4 = 7,680,000,000 bytes
≈ 7.15 GiB payload, excluding index metadata
```

Explain why 8 GiB RAM is not a safe budget for an HNSW index on a server also holding other Redis data, replication buffers, and headroom. List metrics to measure before sizing the instance.

### Exercise D — Benchmark by Filter Selectivity and Recall

Design a benchmark at 100,000 and 1,000,000 vectors. For each scale, pick 1,000 queries, K=10, and filter tiers keeping 100%, 10%, 1%, and 0.01% of documents.

1. Run FLAT as baseline.
2. Run HNSW across several `M`/`EF_CONSTRUCTION` pairs; vary `EF_RUNTIME` if supported.
3. Compute recall@10 against identical candidate sets per query.
4. Record p50/p95/p99, QPS, memory, and build time.
5. Select the lowest-cost config meeting illustrative SLOs `recall@10 >= 0.97` and `p95 <= 60 ms`.

Explain why you should not choose HNSW purely because it wins average latency on unfiltered queries.

### Exercise E — Upgrading the Embedding Model

A learning platform upgrades from a 384D embedding model to a 768D model. Design the workflow for creating a new index, ingesting vectors, running in parallel, validating dimensions/metrics, benchmarking recall and content quality, shifting traffic, rolling back, and retiring the old index. Why can't you just change `DIM 384` to `DIM 768` and keep using old vectors?

### Self-Assessment Questions

1. How do FLAT and HNSW differ in finding neighbors?
2. Why is HNSW faster yet not guaranteed to return FLAT's exact top-K?
3. Which phases do `M`, `EF_CONSTRUCTION`, and `EF_RUNTIME` affect?
4. When a filter leaves only 50 vectors, why benchmark FLAT before defaulting to HNSW?
5. How many bytes per vector do `DIM 768` and `TYPE FLOAT32` require?
6. Why must HASH indexing use binary blobs with exact byte order?
7. Does `FT.CREATE` work on every plain Redis server?
8. What does Recall@K measure, and why doesn't high recall guarantee good semantic results?
9. Can `DISTANCE_METRIC COSINE` swap straight in for `L2` without re-evaluation?
10. Why does `MEMORY USAGE` of a single Hash fail to capture total HNSW index RAM?
11. Why does changing embedding models require treating it as a major data/index change even if DIM stays unchanged?
12. In a multi-tenant Redis Cluster setup, what must be verified regarding filters, shards/indexes, and access controls?

## 19. Conclusion

**FLAT** prioritizes exact KNN search over the defined candidate set, is simple, and excels as a baseline. **HNSW** prioritizes approximate search speed on large datasets at the cost of extra memory, build overhead, and recall tuning. The right choice depends on actual scale, metadata selectivity, embedding formats, resource budgets, and quality targets.

For Redis/Java services, verify server Search VECTOR support, declare `TYPE`, `DIM`, and `DISTANCE_METRIC` consistently, pass properly formatted binary vectors, avoid returning unnecessary embeddings, and enforce safe tenant filters. Use **FLAT as ground truth**, measure **recall@K alongside p95/p99, RAM, and build/update times**, and only then choose HNSW or stay with FLAT. As data and models evolve, maintain plans for index rebuilds, source verification, and recovery rather than treating a vector index as zero-maintenance.
