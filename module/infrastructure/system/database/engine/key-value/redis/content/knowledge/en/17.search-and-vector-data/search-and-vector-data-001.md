# Checking Search, Vector Capabilities, and Deployment Requirements in Redis

> **Chapter:** Search and Vector  
> **Scope:** Redis Open Source, Redis Search, and Redis Vector Sets; capability checks, Hash/JSON indexes, full-text and vector queries, version requirements, deployment, security, Java Jedis, performance, and hands-on lab.  
> **Goal:** Make evidence-based decisions proving that **the Redis instance in use** supports the exact required features, rather than inferring from product names or examples on the Internet.

Redis is traditionally known as a key-value data store for caches, counters, sessions, Lists, Hashes, Sets, Sorted Sets, and Streams. However, a product search application, document Q&A system, or content recommendation engine often needs more than `GET key`: keyword search, category filtering, sorting, selecting similar embedding vectors, and combining those conditions in a single query.

These capabilities **depend on the Redis version, distribution package, enabled components, operational setup, and client version**. Redis Open Source 8 integrates the Search/JSON components that previously often had to be installed separately in older versions; Redis 8 also includes the **Vector Set** data type and `VADD`/`VSIM` commands. An older Redis server with only basic data commands does not automatically support `FT.CREATE` or vector indexes, even though it can still store a byte sequence of an embedding in a String/Hash.

This lesson helps learners answer four questions before designing a product:

1. **Is the feature present?** Does the actual server execute the required commands and schema?
2. **How is data stored?** Do you need a Search index on Hash/JSON or a Vector Set?
3. **What are the quality and cost?** Correctness of results, recall, latency, memory, index freshness, and durability?
4. **Is it safe enough to deploy?** Are there tenant boundaries, ACLs, sensitive data protections, versioning, backups, rollout, and rollback?

After this lesson, you will be able to execute a capability checklist, create a trial text/filter index, understand how to define a `VECTOR` field, use `VADD`/`VSIM` on compatible versions, organize Java integration, and determine when a dedicated search engine is needed.

## 1. Distinguishing Key Lookup, Indexed Search, and Vector Search

Three needs look similar in a user interface but have very different natures:

| Need | Example | Suitable Mechanism |
| --- | --- | --- |
| Exact key known | Fetch cache for `product:101` | `GET`, `HGET`, `JSON.GET` by key |
| Find documents by attributes | "Products in category book, price under 200" | Redis Search: `FT.CREATE`, `FT.SEARCH`, and `TAG`/`NUMERIC` schema |
| Search by keywords | "Documents talking about Redis caching" | Search `TEXT` index, query parser, suitable analyzer |
| Search by meaning | "How to reduce response time" close to paragraph "optimize latency" | Embedding + vector similarity search |
| Vector search with metadata filter | "Top 5 similar chunks, only tenant 42, public version" | Search `VECTOR` combined with `TAG`/`NUMERIC`; or suitable Vector Set filter |
| Simple vector recommendation | "Which vector is most similar to this query vector?" | Vector Set `VADD`/`VSIM` on supported versions |

**Redis does not automatically turn text content into embeddings.** Typically, an external embedding model (local or service) produces a floating-point array for documents and queries; Redis stores/indexes them and finds nearby vectors.

### 1.1. Do Not Use KEYS, SCAN, or HGETALL Instead of a Search Index

`KEYS pattern` and `SCAN MATCH pattern` search by **key name**, not ranked full-text search over values. `HGETALL` reads fields of an already known Hash, rather than scanning and indexing millions of Hashes by a predicate.

Example:

```redis
HSET product:101 title "Redis guide" category book price 100
HGET product:101 title
```

`HGET` retrieves `title` when `product:101` is already known. However, the question "Which `product:*` keys have `category=book`?" must not be solved by repeatedly running `SCAN` followed by `HGETALL` on every HTTP request at scale. An appropriate index/filter must be designed.

A Redis instance can be used as a cache **without** Redis Search. Do not enable indexes and load embeddings into RAM just because the technology supports it.

## 2. Three Capability Layers Often Confused Together as "Redis Vector"

| Layer | Data and Operations | Main Requirements | When to Use |
| --- | --- | --- | --- |
| Core Redis key-value | String/Hash/JSON depending on version; `GET`, `HGET`, `SET` | Key and corresponding command available | Direct lookup by ID, caching |
| Redis Search / Query Engine | `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE`; text, tag, numeric, geo, vector indexes on Hash/JSON | Server has Search, command permissions, and index schema | Multi-condition search, KNN + filter, hybrid |
| Redis Vector Sets | `vectorset` type, `VADD`, `VSIM`, `VDIM`, `VINFO` commands | Redis version supporting Vector Sets (from 8.0) and command permissions | Vector similarity search using a dedicated structure with supported attributes/filters |

These layers **do not completely replace each other**. A Vector Set does not natively have a full-text query language like `FT.SEARCH`; a Hash containing a byte string of an embedding is not automatically indexed; and a Redis Search index can serve richer filters/ranking than a standalone vector lookup.

### 2.1. Versions and Packaging History

- In pre-8 Redis deployments, Search/JSON were typically provided via **Redis Stack, Redis Cloud/Software, or corresponding modules**, and were not built into every classic `redis-server` binary.
- Starting with **Redis Open Source 8**, Redis Search, RedisJSON, and several other components are integrated into the distribution. This is a significant product change; you must still verify the actual image/binary and provider policies.
- **Vector Sets** with `VADD` and `VSIM` are available starting in Redis 8.0. Additional commands/options may have higher minimum version requirements.
- Documentation mentioning "RediSearch v2.x" may describe the module system prior to integration. Do not treat the **module** version as always equal to the **Redis server** version across all systems.
- Redis Cloud, Redis Software, protocol-compatible managed Redis, or cloud provider cache services may differ in edition, commands, admin permissions, and feature scope.

**Insufficient evidence:** `PING` returning `PONG`, a dashboard saying "Redis", or a Jedis application connecting successfully. You must test the actual commands used in the target environment.

## 3. Capability Verification Process Before Deployment

Create a checklist per environment: local, CI, staging, and production. The goal is **command-level** results, not guessing from a single version number.

### 3.1. Gathering Server Information

Only on permitted environments and with authorized permissions:

```redis
PING
INFO server
INFO modules
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO JSON.SET VADD VSIM
```

How to interpret:

- `INFO server` helps verify version/build/role, but **does not by itself prove** all Search commands are available.
- `COMMAND INFO` can indicate whether a command is recognized on that endpoint; results also depend on permissions and how a managed service is configured.
- `INFO modules` and `MODULE LIST` are useful on some older versions/modules, but **`MODULE LIST` should not be used as the sole check** to conclude whether built-in Redis 8 features are present or absent.
- ACL permissions can cause a command to exist while the application user is not allowed to execute it. Conversely, a permission-denied message does not mean the binary lacks the command.

**Do not run dangerous admin commands** or alter ACLs just to self-test features. If the application user lacks `COMMAND`/`INFO` permissions, have a DBA run a read-only probe or test with the exact functional commands in an allowed data namespace.

### 3.2. Verification with an Isolated Functional Probe

On a test Redis instance with permissions:

```redis
FT.CREATE lab:search:001:smoke ON HASH PREFIX 1 lab:search:001:smoke-doc: SCHEMA title TEXT
HSET lab:search:001:smoke-doc:1 title "redis search test"
FT.SEARCH lab:search:001:smoke "@title:redis"
FT.INFO lab:search:001:smoke
```

If `FT.CREATE` is unrecognized, or the user is blocked from `FT.*` permissions, Search is not ready for the application **with the current connection**. If the index is created but `FT.SEARCH` does not find the document, inspect index status, prefix, schema, and indexing errors before concluding Search does not work.

The commands above **create data/indexes**: run them only in a test database. Do not create broad-prefix indexes in production; creating a new index can cause Redis to index existing Hashes/JSONs and consume additional CPU/RAM.

### 3.3. Checking Vector Set Separately (Redis 8+)

```redis
VADD lab:search:001:smoke-vs VALUES 2 1 0 item:a
VADD lab:search:001:smoke-vs VALUES 2 0 1 item:b
TYPE lab:search:001:smoke-vs
VDIM lab:search:001:smoke-vs
VCARD lab:search:001:smoke-vs
VSIM lab:search:001:smoke-vs VALUES 2 1 0
```

If fully supported, `TYPE` returns `vectorset`, `VDIM` returns `2`, and `VCARD` returns `2`. `VSIM` can return similar members ranked by similarity score. This is a **different** probe from testing `FT.SEARCH`.

**Do not assume:** "`VSIM` works ⇒ all `FT.CREATE ON JSON VECTOR HNSW` features are supported" or vice versa.

### 3.4. Matrix to Record

| Item | Command/Check | What to Record |
| --- | --- | --- |
| Server build | `INFO server` | Version, build, edition/endpoint |
| Search command | `FT.CREATE`, `FT.SEARCH` | Supported, ACL availability, probe result |
| JSON index | `JSON.SET`, `FT.CREATE ON JSON` | JSONPath/schema support |
| Vector index | `FT.CREATE ... VECTOR FLAT/HNSW` | Algorithm, data type, DIM, metric, schema errors |
| Vector Sets | `VADD`, `VSIM`, `VINFO` | Commands, options, version |
| Java client | Corresponding Jedis API | Dependency version, RESP, TLS, cluster mode |
| Memory | `INFO memory`, `FT.INFO index` | Headroom and index size |
| Operations | ACL, persistence, backup | Rollout, recovery, monitoring approach |

## 4. Redis Search Index: Data, Schema, and Prefix Scope

Redis Search creates a **secondary index** over Hash/JSON data according to a schema. That differs from `HGET`/`JSON.GET`, which read by a known key.

Small catalog example using Hash:

```redis
FT.CREATE lab:search:001:catalog-idx
  ON HASH PREFIX 1 lab:search:001:product:
  SCHEMA title TEXT category TAG price NUMERIC SORTABLE
```

**In Redis CLI, the command must be entered on a single line:**

```redis
FT.CREATE lab:search:001:catalog-idx ON HASH PREFIX 1 lab:search:001:product: SCHEMA title TEXT category TAG price NUMERIC SORTABLE
```

Components:

- `ON HASH`: source documents are Hashes.
- `PREFIX 1 lab:search:001:product:`: only indexes keys with this prefix.
- `title TEXT`: analyzes text for keyword search; not equivalent to exact equality comparison.
- `category TAG`: suitable for membership conditions on a label/category.
- `price NUMERIC SORTABLE`: supports numeric range filtering and sorting by price; `SORTABLE` has memory overhead.
- The index name is a separate administrative object; it is not a Hash key containing a product.

Add demo data:

```redis
HSET lab:search:001:product:101 title "Redis caching handbook" category book price 120
HSET lab:search:001:product:102 title "Java performance notes" category book price 180
HSET lab:search:001:product:103 title "Wireless keyboard" category hardware price 90
```

Query:

```redis
FT.SEARCH lab:search:001:catalog-idx "redis"
FT.SEARCH lab:search:001:catalog-idx "@category:{book} @price:[0 150]"
FT.SEARCH lab:search:001:catalog-idx "@category:{book}" SORTBY price ASC LIMIT 0 10
```

Meaning of results:

- The query `redis` searches for relevant text by keyword in indexed `TEXT` fields.
- `@category:{book} @price:[0 150]` finds documents belonging to tag `book` with price in the requested range.
- `SORTBY price ASC` sorts by the price field indexed for sorting.

**Do not assume a search query is a transactionally consistent read with other business operations.** When you need to confirm current inventory/price/tenant state, verify against authoritative data or choose an appropriate consistency policy.

### 4.1. TEXT vs. TAG, NUMERIC, GEO, and VECTOR

| Field Type | Use Case | Notes |
| --- | --- | --- |
| `TEXT` | Name/description | Tokenization, stemming/stopwords depending on language and configuration |
| `TAG` | Category, status, tenant scope | Exact label lookup, escape special characters |
| `NUMERIC` | Price, age, score | Numeric range, sorting; define units |
| `GEO` | Point coordinates | Geographic syntax and radius, does not replace full GIS |
| `VECTOR` | Embeddings | Requires algorithm, DIM, TYPE, DISTANCE_METRIC |
| `GEOSHAPE` | Geometry supported by version | Do not assume every Search version supports full polygon predicates |

Some query parsers have reserved characters such as `{ } [ ] @ : - ( )`. Never concatenate raw user input directly into a query expression — escape, validate, whitelist fields, and parameterize where supported.

### 4.2. Search on JSON

When RedisJSON is available, JSON can be indexed using JSONPath:

```redis
FT.CREATE lab:search:001:json-idx ON JSON PREFIX 1 lab:search:001:jdoc: SCHEMA $.title AS title TEXT $.category AS category TAG $.price AS price NUMERIC
JSON.SET lab:search:001:jdoc:1 $ '{"title":"Redis in practice","category":"book","price":75}'
FT.SEARCH lab:search:001:json-idx "@category:{book}"
```

`ON JSON` and `$.title AS title` are not drop-in syntax for a Hash if the actual data is not JSON. With nested JSON/arrays, choose appropriate JSONPaths, because only fields defined in the schema are indexed as expected.

For Vietnamese text, specifically test tokenizer/analyzer, diacritics, compound words, stemming, and query quality against real data. **Do not assume** Redis Search automatically solves all Vietnamese search requirements with the accuracy of a specialized linguistic engine.

## 5. What Happens When Creating a Search Index?

Creating a new index can trigger indexing of **existing** documents within the prefix scope. When keys subsequently change, the Search index is maintained according to the engine's mechanism.

Points to check:

1. **Is the prefix narrow enough?** A broad `PREFIX` covering all application keys can mis-index data or increase costs.
2. **Is the data type right?** `ON HASH` does not index keys that only contain JSON.
3. **Is the field type right?** If `price` stores `"unknown"` instead of a number, indexing errors or missing filter results may occur.
4. **Has the index build finished?** During a large index build, queries may not yet reflect all initial data.
5. **Are there indexing errors?** Use `FT.INFO` to view document counts, progress, memory, and indexing errors depending on version.
6. **An index does not replace the source of truth.** Original data in Hash/JSON still needs separate governance.

```redis
FT.INFO lab:search:001:catalog-idx
FT.SEARCH lab:search:001:catalog-idx "*" LIMIT 0 0
```

`FT.SEARCH ... LIMIT 0 0` can be used to get total hit counts without returning full documents in the response. Total hits **do not** by themselves prove there are zero indexing errors; also check `FT.INFO`, update lag, and sample ID reconciliation.

### 5.1. Do Not Change Schema Directly Believing "Each Field Updates Automatically"

An index has a schema and algorithm configuration. When changing a definition from `VECTOR DIM 384` to `DIM 768` or changing tokenizers, old documents/old embeddings **are not automatically compatible**. You need a plan to build a v2 index, regenerate embeddings, backfill, run shadow tests, switch aliases, and roll back.

The `FT.DROPINDEX` command deletes an index. If the **`DD`** option is used, behavior can also involve deleting source documents; therefore never run `FT.DROPINDEX ... DD` on real data unless understood and authorized. The lab exercises only delete **test indexes without DD**.

## 6. Embeddings: What Does a Vector Mean?

An embedding is an array of floating-point numbers generated by a model:

```text
Chunk A: "Optimize Redis latency"
embedding A = [0.12, -0.31, 0.80, ...]

Chunk B: "Reduce cache response time"
embedding B = [0.09, -0.27, 0.78, ...]
```

The concrete numbers are illustrative only, **not actual embeddings computed by a model**. The idea is that chunks with similar content/semantics can have nearby positions under the chosen metric.

### 6.1. Dimension, Data Type, and Metric Are a Contract

When indexing vectors, lock down at least:

| Attribute | Meaning | Common Error |
| --- | --- | --- |
| `DIM` | Number of elements per vector | Querying 768D against a 384D index |
| `TYPE` | Numeric type such as `FLOAT32`, `FLOAT64`, or version-supported types | Blob encoded with wrong type/byte length |
| `DISTANCE_METRIC` | `L2`, `COSINE`, `IP` as supported | Comparing scores from two different metrics on the same scale |
| Embedding model ID/version | Model and tokenizer that generated the vector | Querying with a new model against old model vectors |
| Normalization | L2 normalization or model-defined method | Wrong metric/threshold after changing preprocessing |
| Language and data domain | Vietnamese text, code, images, products | Unsuitable model causing low recall |
| Data permissions | Tenant, classification, security labels | Retrieving documents the user is not allowed to read |

**Do not mix vectors from two different models into the same index expecting a meaningful cosine distance.** Even if both models produce 768 dimensions, there is no reason their coordinate spaces are compatible.

### 6.2. Distance and Similarity Point in Opposite Directions

In `FT.SEARCH` queries using `AS distance`, the result is usually a **distance**: smaller means closer according to the configured metric. Vector Sets' `VSIM` usually returns a **similarity** score: higher means more similar according to Vector Set measurement.

Do not use a single cutoff for both APIs. Do not conclude "0.85 is good" without confirming score semantics, preprocessing, model, and evaluation dataset.

### 6.3. Why Do Embeddings Need Protection?

Vectors can reveal semantic relationships with the original content; accompanying metadata may contain user data, identities, confidential documents, or internal information. Do not assume embeddings are safe, anonymized data that can be sent to any external service.

You must review storage models, retention duration, access permissions, data processing location, model provider policies, and deletion mechanisms upon user request.

## 7. Creating a Vector Index with Redis Search

A `VECTOR` field is declared in `FT.CREATE` with an index algorithm and attribute pairs:

```text
... embedding VECTOR FLAT 6
    TYPE FLOAT32
    DIM 3
    DISTANCE_METRIC COSINE
```

Here, the number `6` is the **number of tokens for the three name-value pairs**, not the dimension. With 3D example data:

```redis
FT.CREATE lab:search:001:vec-idx ON JSON PREFIX 1 lab:search:001:vecdoc: SCHEMA $.title AS title TEXT $.category AS category TAG $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

Add JSON documents with numeric embedding arrays:

```redis
JSON.SET lab:search:001:vecdoc:1 $ '{"title":"Redis caching","category":"infra","embedding":[1,0,0]}'
JSON.SET lab:search:001:vecdoc:2 $ '{"title":"Redis streams","category":"infra","embedding":[0.9,0.1,0]}'
JSON.SET lab:search:001:vecdoc:3 $ '{"title":"Cooking recipes","category":"food","embedding":[0,1,0]}'
FT.INFO lab:search:001:vec-idx
```

**These are hand-picked numeric vectors for technical illustration, not real semantic embeddings.** Redis Search indexes JSON numeric arrays at `$.embedding`; the query vector is still passed as a **binary blob** matching the required `TYPE`.

### 7.1. HASH and JSON Differ in Vector Representation

| Data Source | Storing Embeddings | Vector Query |
| --- | --- | --- |
| `ON HASH` | Vector field value is a binary blob (`FLOAT32` little-endian per client encoding) | Pass binary blob as query parameter |
| `ON JSON` | JSON array of floats at JSONPath | Query vector still uses binary blob as parameter |
| Vector Set | `VADD ... VALUES N ...` or `FP32` blob | `VSIM ... VALUES N ...` or corresponding vector form |

**Do not** write an ASCII string `"0.1,0.2,0.3"` into a Hash `VECTOR FLOAT32` field expecting the engine to interpret it as three floats. You must encode the exact bytes; also do not send a JSON string representation of the query vector for a binary KNN parameter.

### 7.2. FT.SEARCH KNN with Blob Parameters

Vector query structure:

```redis
FT.SEARCH lab:search:001:vec-idx "*=>[KNN 2 @embedding $query_vec AS distance]" PARAMS 2 query_vec <FLOAT32_BINARY_BLOB> SORTBY distance ASC DIALECT 2
```

This is a **syntax template**; `<FLOAT32_BINARY_BLOB>` must be replaced by the application with **actual binary bytes**, not a literal string copied into a terminal. `DIALECT 2` is required for the corresponding vector query syntax.

Metadata can be pre-filtered or combined with KNN using suitable query syntax:

```redis
FT.SEARCH lab:search:001:vec-idx "(@category:{infra})=>[KNN 2 @embedding $query_vec AS distance]" PARAMS 2 query_vec <FLOAT32_BINARY_BLOB> SORTBY distance ASC DIALECT 2
```

Do not pass vector parameters by concatenating user text strings into the search expression. Use the client parameter API, validate K/DIM, and whitelist allowed queryable fields.

## 8. FLAT, HNSW, and Vector Index Choices

Redis Search supports algorithms depending on version/edition, commonly **FLAT** and **HNSW**. Some modern environments also support **SVS-VAMANA** and compression options; check the feature matrix and documentation for your exact version rather than assuming every algorithm exists on every server.

### 8.1. FLAT: Exact Baseline

FLAT is suitable for:

- Small or medium datasets relative to resource configuration.
- Requiring exact nearest-neighbor results for recall benchmarking.
- Frequently changing data where a simple index is desired to verify correctness.
- Cases where HNSW has not yet shown a sufficiently large improvement.

In return, top-K queries may have to compare many vectors, with cost depending on dataset size. Do not equate "FLAT is exact" with "consumes zero RAM/CPU".

### 8.2. HNSW: Approximate Nearest Neighbor (ANN) Search

HNSW builds a multi-layer proximity graph to find candidates faster on large datasets, with trade-offs:

- **Approximate nearest neighbor (ANN)** results may not always match exact results.
- Memory holds not only raw embeddings but also graph/index structures.
- Build/query parameters like `M`, `EF_CONSTRUCTION`, and `EF_RUNTIME` can affect build time, latency, recall, and RAM.
- Heavily updated/deleted datasets require evaluating index maintenance, not just measuring queries on a static dataset.

**There is no absolute threshold** such as "above N documents you must use HNSW." Decide based on recall@K, p95/p99, write rate, and memory budget under real workloads.

### 8.3. Hybrid Search and Filters

Hybrid can mean:

1. **Vector + metadata filter:** select candidates by tenant/category/status, then find nearest vectors.
2. **Keyword/full-text + semantic:** combine BM25 or text scores with vector scores using rank fusion/reranking formulas.
3. **Vector retrieval + LLM (RAG):** fetch relevant chunks and place them into a prompt, while still controlling sources, permissions, and answer quality.

Specialized hybrid commands/features may have specific minimum versions. If you plan to use `FT.HYBRID` or an advanced query dialect, verify that it actually exists on the target endpoint before building an API that depends on it.

**Do not** directly compare a BM25 score and a cosine distance and add the two numbers without proper ranking calibration/normalization.

## 9. Redis Vector Sets: Another Option Alongside FT.SEARCH VECTOR

Redis 8.0 introduces **Vector Sets**, a specialized data type for storing members with vectors and searching for similarity. It provides commands:

```text
VADD, VSIM, VCARD, VDIM, VEMB, VINFO, VREM,
VSETATTR, VGETATTR, ...
```

Commands added in newer versions might not exist in 8.0; do not assume every command starting with `V` is always available across all 8.x releases.

### 9.1. Complete Example Using Only redis-cli (Redis 8+)

```redis
VADD lab:search:001:points VALUES 2 1 0 pt:A
VADD lab:search:001:points VALUES 2 0.9 0.1 pt:B
VADD lab:search:001:points VALUES 2 -1 0 pt:C

TYPE lab:search:001:points
VCARD lab:search:001:points
VDIM lab:search:001:points
VSIM lab:search:001:points VALUES 2 1 0
VSIM lab:search:001:points ELE pt:A WITHSCORES COUNT 3
```

Expected:

- `TYPE` is `vectorset`.
- `VCARD` equals `3`.
- `VDIM` equals `2`.
- Similarity queries favor vectors close to the requested vector; exact ordering/scores depend on representation and algorithm choices.

JSON attributes can be attached to members:

```redis
VSETATTR lab:search:001:points pt:A '{"category":"guide","public":true}'
VGETATTR lab:search:001:points pt:A
```

`VSIM` supports certain attribute filtering forms with `FILTER` using Vector Sets' own expression syntax. Do not confuse it with `FT.SEARCH @category:{guide}`; the two query/filter systems have different semantics and limitations.

### 9.2. Vector Sets and Query Engine Do Not Share a Single Index

A `vectorset` is **a separate data type key**. Running `VADD` does not create a Hash/JSON document to automatically appear in `FT.SEARCH` of another document index. If both mechanisms are used, you must explicitly design member ID synchronization, lifecycle, permissions, and consistency.

| Criterion | Search Index `VECTOR` | Vector Set |
| --- | --- | --- |
| Indexed target | Vector field inside a Hash/JSON document | Member inside a `vectorset` key |
| Creation | `FT.CREATE ... VECTOR ...` | `VADD` can create the key |
| Query | `FT.SEARCH`/suitable query dialect | `VSIM` |
| Combining TEXT/TAG/NUMERIC | Rich Query Engine | Vector Sets attributes/filters have their own scope |
| Operations | Index schema, `FT.INFO`, rebuild/backfill | `VINFO`, `VDIM`, `VCARD`, member metadata |
| When needed | Document search, semantic + rich filtering | Compact similarity set, use cases fitting simple filters |

Do not build dual copies of the data from the start without a concrete requirement. Each copy consumes memory and creates synchronization issues when documents are modified or deleted.

## 10. Deployment Condition #1: Matching Model, Dimension, and Format

A common indexing bug: the old model produced 384D, the new model produces 768D, but the Search index still declares `DIM 384`. Redis may return errors on write/query or fail to index data as expected.

The **vector contract** should be stored in versioned configuration:

```yaml
embeddingModel: example-model-v2
dimension: 384
dtype: FLOAT32
metric: COSINE
normalization: model-defined
chunkPolicy: paragraph-v3
indexSchemaVersion: search-v2
```

This is a **conceptual illustration template**, not a configuration file created in the module. The example value is not the name of a required embedding model.

### 10.1. Bytes per Vector

With `FLOAT32`, each component takes **4 bytes** of raw data. Example:

| DIM | Raw Bytes per Vector | 100,000 Vectors (Excluding Overhead) |
| ---: | ---: | ---: |
| 384 | 1,536 B | ~153.6 MB |
| 768 | 3,072 B | ~307.2 MB |
| 1,536 | 6,144 B | ~614.4 MB |

These numbers only count the raw float32 array, **excluding** keys, fields, documents, FLAT/HNSW indexes, quantization, allocator, snapshot fork, and replication. With HNSW, the graph can add significant RAM. At scale, measure `INFO memory`, `FT.INFO`/`VINFO`, RSS, COW during persistence, and peak memory during index builds.

### 10.2. Little-Endian for Binary Vectors

For Hash vector fields `TYPE FLOAT32` and Vector Set `FP32` blobs, official client examples encode 32-bit floats in **little-endian**. If Java sends a default big-endian `ByteBuffer`, the byte length may still be right while decoded values are wrong; the bug sometimes manifests only as nonsensical rankings.

JSON embeddings are numeric arrays, yet the **KNN query parameter is still a blob**. Standardize the encoding helper once and unit test it with a small deterministic vector.

### 10.3. NaN, Infinity, and Invalid Vectors

Reject NaN/Infinity values; validate dimension, byte count, reasonable magnitude/range, and model version before writing. With cosine, all-zero vectors or vectors lacking proper norms can cause errors or meaningless scores depending on the engine. Design validation around the actual metric and model; never fall back to zero vectors when the embedding service fails and index them into production.

## 11. Deployment Condition #2: Latency and Query Quality

A fast vector index that returns the wrong document chunks still fails the product. Conversely, accurate exact search whose p99 violates the SLO also falls short.

| Metric Group | What It Measures | Why |
| --- | --- | --- |
| Recall@K | How many true neighbors appear in top K | Evaluates ANN against FLAT ground truth |
| Precision@K, NDCG | Relevance of results to the query | Evaluates semantic/product quality |
| p50/p95/p99 | Index query and API latency | Checks SLOs, tail latency |
| Index build/rebuild time | Indexing time over existing data | Estimates downtime, rollout |
| Ingest/update latency | From document write to appearing in search | Data freshness |
| Memory per vector | RAM including data+index+overhead | Capacity planning |
| Throughput and concurrency | QPS, connection count, write throughput | Avoids saturating a shard |
| Filter selectivity | How many documents pass tenant/tag filter | Affects query plan |
| Failure rate | Index errors, timeouts, OOM, OOM kill | Reliability |
| Cost | RAM, CPU, replicas, snapshots, operations | Architectural efficiency |

### 11.1. Benchmark Datasets Must Be Realistic

Benchmark at least:

1. Corpora of 10k, 100k, and 1M documents with realistic length/tenant distributions.
2. Popular queries, rare queries, Vietnamese with/without diacritics, and ambiguous queries.
3. Very selective filters and very broad filters.
4. Concurrent queries while updating/expiring documents.
5. Queries with top-K=5/10/50 and conditions returning zero results.
6. Memory pressure, snapshot/AOF rewrite, failover, and restarts.
7. Text chunk overlap ratios and chunks per document.

Do not compare FLAT and HNSW using only average latency on a 100-vector dataset. Measure **quality** and **resources** simultaneously; keep the same model, metric, corpus, and query set.

## 12. Deployment Condition #3: Index Freshness, TTL, and Lifecycle

A Search index is a query-serving structure, not a replacement for the source data. At certain times, documents have been written but indexing is not yet finished or updates have not settled; queries may miss results.

### 12.1. While an Index Is Building

```redis
FT.INFO lab:search:001:catalog-idx
```

Inspect fields returned by your actual version such as `indexing`, `percent_indexed`, `num_docs`, `indexing failures`, field errors, and memory statistics. Do not declare data complete just because `FT.CREATE` returned `OK`. For large indexes built over existing data, wait for build/backfill completion based on metrics before shifting traffic.

### 12.2. Expiration and Deletion

- Hash/JSON documents have TTL at the Redis key level via `EXPIRE`; when a key is deleted or expires, the index must reflect the change according to the engine.
- If a product is deleted due to a personal data request, delete it from the **authoritative source**, related caches/indexes, and snapshots/backups per policy.
- Vector Set TTL applies to the **entire vectorset key** (under the standard Redis TTL model); do not assume each member has an independent TTL by default.
- `FT.DROPINDEX` is not a retention control mechanism for all source keys; distinguish deleting an index, deleting documents, backups, and source data.

### 12.3. Versioned Indexes and Zero-Downtime Rollout

A safe workflow:

```text
index v1 serving traffic
  ↓
create index v2 with separate PREFIX or new schema/model
  ↓
backfill v2 data/embeddings
  ↓
check FT.INFO, sampling, and quality comparison
  ↓
shadow queries / canary / tenant isolation tests
  ↓
switch alias or routing config to v2
  ↓
maintain bounded rollback window
  ↓
clean up index v1 within proper scope
```

Do not delete `v1` before `v2` has complete data. If the index changes `DIM` or model, both writers and readers must transition versions in a coordinated way.

## 13. Deployment Condition #4: Redis Cluster and Distributed Queries

Redis Cluster partitions Redis keys by hash slot. For Hash/JSON documents, each document key belongs to one slot; the Search/Query Engine has distributed query mechanisms depending on edition/topology and configuration, which must be verified against operational docs and the actual server.

Key implications:

- Do not assume every `FT.SEARCH` on any cluster has the same capabilities/performance as Redis Cloud/Software or standalone.
- When a query has `LIMIT`, `SORTBY`, vector top-K, and distributed filters, cross-shard result merging, fan-out settings, and partial failures can impact p99/quality. Measure recall end-to-end rather than on a single shard.
- A **Vector Set is a single Redis key**; it does not automatically split members of that one key across dozens of nodes simply because the cluster adds nodes. Partition into multiple keys when genuinely needed, then merge/rerank in the application for global top-K.
- Overly broad hash tags can concentrate many keys into one slot; do not put all tenant vectors into `{all}` just to avoid CROSSSLOT.
- When the index/search engine spans multiple shards, verify permissions and client routing according to the supported model; do not assume `MOVED`/`ASK` behaves identically to single-key commands.

Example of Vector Sets partitioning:

```text
vectors:{tenant42:part0}
vectors:{tenant42:part1}
vectors:{tenant42:part2}
```

To find the top 10 across the tenant, query **all relevant partitions**, gather candidates, and merge using a consistent measure. Fetching top 10 from each partition and merging can be a suitable approximation strategy, but you must account for fan-out limits, metrics, and failure modes. There is no native `VSIM` command across multiple keys in different slots that automatically guarantees a cluster-wide snapshot.

## 14. Deployment Condition #5: ACLs, Tenant Isolation, and Sensitive Data

A Search index can read multiple documents by predicate, unlike APIs that only address a single key. Therefore, ACL/tenant filter bugs can cause broad data leaks.

### 14.1. End-to-End Permission Checks

- Authenticate callers at the application layer.
- Determine tenant and role **from the authenticated session/token**, never blindly trusting query parameters.
- Include mandatory tenant fields/namespaces in the Search index; apply filters where possible to restrict retrieval before results are returned.
- After retrieval, verify permissions and deletion/revocation status at the authoritative source for sensitive operations.
- Redis ACLs restrict commands/key patterns of the **Redis client**, not per-end-user authorization.
- Do not let clients submit arbitrary raw query DSL against multi-tenant indexes without a protective query builder/allowlist.
- Do not embed raw PII/secrets into embeddings or log search results unnecessarily.

### 14.2. Vectors Do Not Replace Access Control

A vector query from user A may be semantically close to a confidential document of user B. High similarity only indicates a score in embedding space; **it does not grant permission bypass**. RAG systems also carry the risk of retrieved document content containing untrusted instructions; retrieved data must be kept distinct from system instructions.

### 14.3. Separate Index per Tenant vs. Shared Filter?

| Design | Pros | Cons |
| --- | --- | --- |
| Dedicated index/namespace per tenant | Reduces data mixing risk and eases lifecycle | Very many tenants create index/ops overhead |
| Shared index with tenant field | Easy centralized ops, shared resources | Mandatory filter/authorization, leak risk if query is wrong |
| Partitioned by tenant group | Balances scale and isolation | Complex routing/partition management |

There is no single choice; decide based on compliance requirements, tenant scale, isolation needs, and memory/index costs.

## 15. Java Jedis: Writing Embeddings and Parameterized KNN Queries

Modern Jedis versions support Redis Search APIs and Vector Sets to varying degrees. Because class names and overloads may vary by version, the examples below use **Jedis client style with the `ftSearch` API** per modern Redis Jedis documentation, with connection/TLS/ACL configuration injected externally.

### 15.1. Converting float[] to Little-Endian FLOAT32 Binary

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class Float32Vectors {
    private Float32Vectors() {}

    public static byte[] encode(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim || expectedDim <= 0) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }

        ByteBuffer buffer = ByteBuffer
                .allocate(Math.multiplyExact(expectedDim, Float.BYTES))
                .order(ByteOrder.LITTLE_ENDIAN);

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("NaN/Infinity not permitted");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }
}
```

Standard Java code with no Redis client dependency. Validate model version and metric outside this helper as well.

### 15.2. Writing Hash Vectors with Jedis

```java
import java.nio.charset.StandardCharsets;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class EmbeddingWriter {
    private final JedisPool pool;

    public EmbeddingWriter(JedisPool pool) {
        this.pool = pool;
    }

    public void putDocument(String id, String content, float[] embedding) {
        if (id == null || !id.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid ID");
        }
        byte[] blob = Float32Vectors.encode(embedding, 384);
        String key = "lab:search:001:embed-doc:" + id;

        try (Jedis jedis = pool.getResource()) {
            jedis.hset(key, "content", content);
            jedis.hset(
                key.getBytes(StandardCharsets.UTF_8),
                "embedding".getBytes(StandardCharsets.UTF_8),
                blob
            );
        }
    }
}
```

The example assumes an index has already been created on prefix `lab:search:001:embed-doc:` with `VECTOR TYPE FLOAT32 DIM 384`. Writing the Hash does not automatically create an index. Two separate `HSET` calls can be observed in an intermediate state where the document temporarily lacks the vector; if record-level atomicity is required, design appropriate transactions/pipelines/synchronous writes and verify on the running system.

### 15.3. Calling FT.SEARCH KNN with Binary Parameters

Pattern following common modern Jedis Search API:

```java
import java.util.List;
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.search.Document;
import redis.clients.jedis.search.Query;

public final class EmbeddingSearch {
    private final RedisClient client;

    public EmbeddingSearch(RedisClient client) {
        this.client = client;
    }

    public List<Document> search(float[] queryEmbedding, int k) {
        if (k < 1 || k > 50) {
            throw new IllegalArgumentException("Invalid top K");
        }

        byte[] blob = Float32Vectors.encode(queryEmbedding, 384);

        Query query = new Query("*=>[KNN $K @embedding $BLOB AS distance]")
                .returnFields("content", "distance")
                .addParam("K", k)
                .addParam("BLOB", blob)
                .setSortBy("distance", true)
                .dialect(2);

        return client.ftSearch("lab:search:001:embed-idx", query).getDocuments();
    }
}
```

This is an illustrative example for Jedis APIs with `RedisClient`, `Query`, `Document`, and `ftSearch`; verify actual dependencies and cluster capabilities of the client before use. Returned `content` must still undergo permission/tenant checks at the service layer; never expose unauthorized documents.

**Do not generate embeddings inside Redis:** Java must invoke the corresponding model/service to produce the float array before calling the helper. Implement timeouts and fallbacks when the embedding service is down; do not substitute an all-zero array assuming results remain meaningful.

## 16. Application Architecture: Data Source, Embeddings, and Search

A common deployment flow:

```mermaid
flowchart TD
    A[Source of truth: DB / documents] --> B[Event / outbox / CDC]
    B --> C[Chunking + metadata + embedding model]
    C --> D[Redis Hash/JSON document + Search index]
    E[User query] --> F[Authenticate tenant/permissions]
    F --> G[Generate query embedding]
    G --> H[FT.SEARCH KNN + filter]
    D --> H
    H --> I[Verify permissions, freshness, and source]
    I --> J[Top-K / rerank / return]
```

### 16.1. Source Data and Index Can Drift

If the database updates a document but the index update event is delayed, Redis Search may return stale snippets. If deleted at the source before deleting from the index, users might still find data that should have been revoked.

Solutions:

- Use outbox/CDC with event IDs and retries.
- Idempotent updaters so late events do not overwrite newer models/versions.
- Monitor `index_update_lag`, indexing failures, and reconciliation.
- Support rebuilding/v2 indexing from the authoritative source.
- Apply synchronized deletion workflows per data policy.
- For sensitive data, verify permissions/freshness in a post-retrieval layer.

### 16.2. Redis Search in RAG

Redis Search can serve as the **retrieval layer**: finding relevant chunks along with IDs/source documents. Proper RAG also requires:

1. Context-preserving chunk boundaries without cutting off critical information.
2. Embedding models compatible with the language and document type.
3. Source metadata, update timestamps, tenant, ACLs, and versions.
4. Ranking/reranking and thresholds calibrated against a test set.
5. Chunk count limits, token budgets, and empty-result handling.
6. Citations back to original documents, never assuming retrieved chunks are always right.
7. Prompt injection defenses against untrusted retrieved content.

Redis does not guarantee accurate LLM answers simply because KNN returns top-K results.

## 17. Production Readiness Checklist

| Area | Mandatory Questions | Evidence to Retain |
| --- | --- | --- |
| Version/edition | What build runs on the endpoint; are Search/Vector Sets present? | `INFO server`, `COMMAND INFO`, smoke results |
| Permissions | Can the application user invoke required commands? | ACL review, test results under real identity |
| Schema | Hash or JSON? What are model DIM/TYPE/metric? | `FT.INFO`, schema version, embedding contract |
| Model | Model version, tokenizer, normalization? | Artifact/model ID and pipeline config |
| Index build | Is backfill done; any indexing errors? | `FT.INFO`, index failure metrics, record sampling |
| Correctness | Recall@K, Vietnamese, filter/tenant, empty queries? | Test fixtures and golden dataset |
| Performance | p95/p99, QPS, write load, index memory? | Load tests, `INFO memory`, GC/snapshot metrics |
| Lifecycle | TTL, delete, GDPR/privacy, rebuild/rollback? | Runbooks, backups, and restore tests |
| Cluster | Distributed queries, hot keys, partial failures? | Topology tests/metrics and shard budget |
| Security | TLS, ACLs, tenant isolation, query injection? | Threat model, audit logs, policy tests |
| Resilience | What if Model API/Redis is unavailable? | Circuit breakers, fallbacks, timeout policies |
| Cost | RAM/doc/vector, replication, COW, cloud fees? | Capacity estimates + actual benchmarks |
| Observability | Query latency, parser errors, KNN misses, index lag? | Dashboards, tracing, alerts |

### 17.1. Minimum Gate Before Enabling Traffic

Consider shifting live traffic only when:

- Smoke tests under the exact service identity **PASS**.
- Schema and model contracts are compatible on real data.
- Index build is complete with no unresolved critical errors.
- Tenant isolation and authorization test queries **PASS**.
- Recall/precision/latency/memory are within agreed limits.
- Backfill, rollback, and scoped v1 index cleanup plans exist.
- Failover/restart/timeouts have been tested and data retention/loss behavior is known.

Do not rely solely on local Docker passes to assume production managed Redis has identical command versions/ACLs/topology.

## 18. Hands-On Lab: Verifying Sufficient Capabilities Before Designing

**Prerequisite:** A dedicated test Redis instance allowing index creation/deletion. `FT.*` exercises require Redis Search; `VADD`/`VSIM` exercises require Redis with Vector Sets from 8.0. If a capability is missing, **stop the corresponding exercise and record BLOCKED_BY_CAPABILITY**; do not arbitrarily load modules or upgrade production.

### 18.1. Record Version and Command Info

```redis
PING
INFO server
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO JSON.SET VADD VSIM
```

Record the server version, Search/JSON/Vector Set support, identity/ACLs, and any errors. If command-info is blocked by policy, ask a DBA or run functional probes in a valid environment.

### 18.2. Test Full-Text + TAG + NUMERIC

```redis
FT.CREATE lab:search:001:lab-text-idx ON HASH PREFIX 1 lab:search:001:labdoc: SCHEMA title TEXT category TAG price NUMERIC SORTABLE
HSET lab:search:001:labdoc:1 title "Redis caching tips" category book price 100
HSET lab:search:001:labdoc:2 title "Java backend guide" category book price 150
HSET lab:search:001:labdoc:3 title "Noise cancelling headset" category gadget price 200
FT.SEARCH lab:search:001:lab-text-idx "redis"
FT.SEARCH lab:search:001:lab-text-idx "@category:{book} @price:[0 120]"
FT.SEARCH lab:search:001:lab-text-idx "*" LIMIT 0 0
FT.INFO lab:search:001:lab-text-idx
```

Answer:
- Which document contains the word `redis`?
- Which documents match the filter `book` and price ≤120?
- Does `FT.INFO` show active indexing or any indexing errors?
- Why cannot `LIMIT 0 0` be used to conclude the index is completely accurate?

### 18.3. Test JSON and Vector Schema

```redis
FT.CREATE lab:search:001:lab-vector-idx ON JSON PREFIX 1 lab:search:001:labvec: SCHEMA $.title AS title TEXT $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
JSON.SET lab:search:001:labvec:1 $ '{"title":"Redis topic","embedding":[1,0,0]}'
JSON.SET lab:search:001:labvec:2 $ '{"title":"Java topic","embedding":[0,1,0]}'
FT.INFO lab:search:001:lab-vector-idx
```

This is a **schema creation and document indexing** check, not a complete KNN query because `FT.SEARCH KNN` requires a binary query parameter. To run KNN, use the `Float32Vectors.encode` helper in Section 15 to send a 3D blob from a Search-capable client; do not copy placeholder syntax as a literal.

Sample query (**do not run the placeholder literally**):

```text
FT.SEARCH lab:search:001:lab-vector-idx
  "*=>[KNN 2 @embedding $q AS distance]"
  PARAMS 2 q <binary-FLOAT32-little-endian-of-[1,0,0]>
  SORTBY distance ASC DIALECT 2
```

If the query returns a dimension/type error, check the `3 × 4 = 12 byte` blob format against the schema. If indexing reports errors, inspect `FT.INFO`/field errors.

### 18.4. Test Vector Sets

```redis
VADD lab:search:001:lab-vectors VALUES 2 1 0 doc:1
VADD lab:search:001:lab-vectors VALUES 2 0.8 0.2 doc:2
VADD lab:search:001:lab-vectors VALUES 2 -1 0 doc:3
TYPE lab:search:001:lab-vectors
VCARD lab:search:001:lab-vectors
VDIM lab:search:001:lab-vectors
VSIM lab:search:001:lab-vectors VALUES 2 1 0
VSIM lab:search:001:lab-vectors ELE doc:1 WITHSCORES COUNT 3
VINFO lab:search:001:lab-vectors
```

Record member order, dimensions, cardinality, and similarity values. Compare against official `VSIM` documentation — **do not** compare this similarity score with `FT.SEARCH` distances on the same scale.

### 18.5. Clean Up Only Test Data

Only when **indexes belonging to this lesson** are confirmed not to be used by anyone else:

```redis
FT.DROPINDEX lab:search:001:smoke
FT.DROPINDEX lab:search:001:catalog-idx
FT.DROPINDEX lab:search:001:json-idx
FT.DROPINDEX lab:search:001:vec-idx
FT.DROPINDEX lab:search:001:lab-text-idx
FT.DROPINDEX lab:search:001:lab-vector-idx
```

`FT.DROPINDEX` may return "unknown index" if an index was never created; ignore that error in a test environment after verifying scope. **Do not add `DD`** to those commands.

Delete only keys created by this lesson:

```redis
UNLINK lab:search:001:smoke-doc:1 lab:search:001:smoke-vs
UNLINK lab:search:001:product:101 lab:search:001:product:102 lab:search:001:product:103
UNLINK lab:search:001:jdoc:1
UNLINK lab:search:001:vecdoc:1 lab:search:001:vecdoc:2 lab:search:001:vecdoc:3
UNLINK lab:search:001:points
UNLINK lab:search:001:labdoc:1 lab:search:001:labdoc:2 lab:search:001:labdoc:3
UNLINK lab:search:001:labvec:1 lab:search:001:labvec:2 lab:search:001:lab-vectors
```

Never run `FLUSHDB`, `FLUSHALL`, broad wildcard prefix deletes, or `FT.DROPINDEX ... DD` on a shared environment.

## 19. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Checks |
| --- | --- | --- |
| `ERR unknown command 'FT.CREATE'` | Binary/edition lacks Search or endpoint unsupported | Version, distribution, `COMMAND INFO`, provider |
| `NOPERM` | Connection user lacks Search/index permissions | Redis ACLs and service identity |
| `FT.INFO` reports index does not exist | Not created, wrong index name, wrong database/endpoint | Index name, deployment, and smoke test |
| `FT.SEARCH` misses newly written doc | Wrong prefix/type/schema, indexing error, or indexing incomplete | `FT.INFO`, key `TYPE`, field errors |
| `@category:{book}` returns wrong results | Non-canonical data, wrong TAG escaping/delimiter | TAG schema, data, query parser |
| KNN reports wrong blob size | `DIM` mismatch or wrong `TYPE` encoding | DIM × bytes per element, little-endian |
| Poor KNN results with no errors | Query model/encoder differs from corpus model, wrong metric | Model version, normalization, recall tests |
| ANN is fast but misses true neighbors | Suboptimal HNSW/ANN tuning | Recall@K vs. FLAT, EF, and filter selectivity |
| `VSIM` unknown command | Version lacks Vector Sets or command restricted | Redis 8+ capability, ACLs, and endpoint |
| `TYPE key` is not `vectorset` | Using another Hash/ZSET/String key | Key namespace, creation operation |
| Sharp RAM growth after `FT.CREATE` | Index build and graph overhead | `INFO memory`, `FT.INFO`, benchmark |
| Results contain other tenants' docs | Wrong filter/ACL or shared index lacks isolation | Threat model, integration tests, audit |
| RAG returns stale results after delete | Index/CDC lag, stale cache | Outbox/reconcile, source of truth, delete pipeline |
| Works locally, fails in production | Mismatched Redis version, edition, ACLs, or client | Environment matrix, smoke test with prod identity |

**Prioritize diagnostics in order:** identify endpoint → identify capability → identify index/schema → identify data → identify query format → identify permissions/consistency → finally optimize performance.

## 20. Technology Selection: When Is Redis Enough vs. Another System?

| Scenario | Redis Search/Vector Sets | When to Consider Alternatives/Hybrid |
| --- | --- | --- |
| Cache by ID, key lookup | Core Redis is enough | No Search index needed |
| Moderate full-text and filters on Hash/JSON | Redis Search fits if capability/QA pass | Deep Vietnamese linguistic analysis, complex ranking |
| Semantic retrieval with simple vectors and metadata | Vector Sets or Search vector | Very complex filtering or specialized vector features |
| Semantic + full-text + rich filters/ranking | Search `VECTOR` + query engine | Add reranker/search engine if quality falls short |
| Internal RAG with document-level security | Redis can serve as retrieval index | Need document ACLs, source truth, audit, injection defense |
| Billions of vectors, multi-region, huge capacity | Suitable Redis edition solution possible | Compare against dedicated vector DB/search and real cost |
| Transactional / exactly-once business workflows | Redis index is read-path only | DB transactions/outbox/idempotency |
| GIS polygons / spatial joins / routing | Search supports basic geo | PostGIS/routing engine for advanced spatial requirements |

Do not choose based on slogans like "Redis is a vector database" or "a dedicated vector database is always better." Base decisions on **actual capabilities, retrieval quality, latency, total cost, and data safety**.

## 21. Self-Check Questions

**Q1.** A Redis server returns `PONG` and executes `HSET`. Can we conclude `FT.CREATE` and `VSIM` also work? List the verification steps.

**Q2.** Why cannot `SCAN MATCH product:*` replace `FT.SEARCH` when searching by `category` and `price`?

**Q3.** Redis 8 integrates Search/JSON and includes Vector Sets; what must still be verified before deploying on a specific Redis Cloud or managed Redis offering?

**Q4.** A Hash `embedding` field holds the string `"0.1,0.2,0.3"`. Why is that insufficient for running KNN on a `VECTOR FLOAT32 DIM 3` field?

**Q5.** `FT.CREATE ... VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE`: is the number `6` the dimension or the token count of the attribute pairs?

**Q6.** In Redis Search, how do Hash and JSON vector data differ? What format must the KNN query parameter pass?

**Q7.** Model A and Model B both produce 768D vectors. Can vectors from Model B be used to search a Model A index without re-evaluation?

**Q8.** What advantages does HNSW have over FLAT? What metrics must be measured to know whether ANN is good enough?

**Q9.** Do `VSIM` and `FT.SEARCH ... AS distance` share the same score direction? Why should a single shared threshold not be used?

**Q10.** A vector result is very similar to a document belonging to another tenant. May the system return that content to the current user?

**Q11.** After running `FT.CREATE` on an index with one million existing documents, can the application shift 100% of traffic immediately upon receiving `OK`?

**Q12.** Why does a very large Vector Set not automatically shard its members across Redis Cluster nodes?

**Q13.** How much minimum RAM is needed for raw floats alone for 100,000 `FLOAT32`, `DIM 768` vectors, excluding HNSW/data overhead?

**Q14.** When changing an embedding model from `DIM 384` to `DIM 768`, what steps should a safe migration plan include?

**Q15.** Redis Search is suitable as retrieval in RAG, but what additional components does the system need to avoid returning stale documents, leaking secrets, or generating ungrounded answers?

**Answer hints:** (1) No; check version, `COMMAND INFO`, ACLs, and real smoke tests. (2) `SCAN` matches key names, not indexed content/ranking. (3) Edition/endpoint/ACL/index type/version/client and resources. (4) Requires binary FLOAT32 blob with exact dimension/endianness. (5) Six tokens from three pairs. (6) Hash uses blob, JSON uses numeric array, query param uses blob. (7) No; model vector spaces differ. (8) ANN is faster on suitable datasets but approximate; measure recall@K and latency/memory. (9) No; smaller distance is better, higher similarity is better. (10) No; authorization is mandatory. (11) No; check indexing completion/errors and quality. (12) One key belongs to one slot/node at a time. (13) About 307.2 MB for raw float arrays. (14) Model/index v2, backfill, shadow, switch, rollback. (15) Source of truth, ACLs, outbox, idempotency/updates, citations, reranking, and prompt injection defenses.

## References

- [Redis Search — full-text, metadata, vector, and geospatial overview](https://redis.io/docs/latest/develop/interact/search-and-query/)
- [Redis FT.CREATE — create index and define fields](https://redis.io/docs/latest/commands/ft.create/)
- [Redis FT.SEARCH — query, dialect, and KNN](https://redis.io/docs/latest/commands/ft.search/)
- [Redis FT.INFO — status, size, and indexing errors](https://redis.io/docs/latest/commands/ft.info/)
- [Redis Search indexing — Hash/JSON schemas and vector arrays](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/)
- [Redis vector search concepts — FLAT, HNSW, KNN, metrics](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis vector fields — TYPE, DIM, DISTANCE_METRIC](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/)
- [Redis vector sets — VADD, VSIM, and metadata](https://redis.io/docs/latest/develop/data-types/vector-sets/)
- [Redis VADD — requirements and VALUES/FP32 syntax](https://redis.io/docs/latest/commands/vadd/)
- [Redis Jedis vector search — Java client, binary encoding, query params](https://redis.io/docs/latest/develop/clients/jedis/vecsearch/)
- [Redis Open Source installation — distributions and environments](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/)
- [Redis licensing — Redis 8 components and license terms](https://redis.io/legal/licenses/)
- [Redis COMMAND INFO — inspect command definitions](https://redis.io/docs/latest/commands/command-info/)
- [Redis MODULE LIST — loaded module information](https://redis.io/docs/latest/commands/module-list/)
- [Redis persistence — RDB/AOF and durability limits](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Cluster specification — keys/slots and distributed limits](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

**Takeaway:** "Redis has search/vector" must be verified by **version + distribution + permissions + smoke tests** on the actual target environment. `FT.SEARCH` over Hash/JSON indexes, `VECTOR` fields, and Vector Sets' `VADD`/`VSIM` are related yet distinct mechanisms. Promote to production only after verifying **schema/model, quality/recall, RAM, latency, index freshness, tenant isolation, rollback capability, and authoritative data sources** — never treat a successful demo as an operational guarantee.
