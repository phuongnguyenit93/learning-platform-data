# Choosing Similarity Metrics and Metadata Filters Based on System Capabilities

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — examines how Java accesses document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j; practices read/write design, driver selection, index evaluation, consistency, transactions, scaling, and error handling.  
> **Chapter:** Specialized Stores. This lesson focuses on **vector similarity search** in specialized stores and vector-capable search engines: **choosing the right similarity metric**, **filtering on supported metadata**, and **verifying speed, accuracy, and access control** when building Java services.

A document recommendation app stores embeddings of each article to find content semantically close to user questions. However, it must search only articles belonging to `tenant-a`, with `published=true` and `language=vi`. If **dot product** is chosen for unnormalized vectors, documents with large vector norms can rank first even when their semantic direction is not closest. If the engine retrieves 10 nearest neighbors first and Java filters by tenant afterward, the result may shrink to one document or zero—even though thousands of eligible documents have strong similarity. If access filters live only in the UI, documents from other tenants risk exposure.

**Key message:** A production vector query is not merely `embedding + topK`. It is a contract covering **embedding model, vector dimension/normalization, distance function, engine score interpretation, metadata filters, ANN strategy, resource limits, and authorization boundaries**. Filter expressiveness and optimization vary across engines, indexes, versions, and actual data distributions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish vector embeddings, **cosine similarity**, **inner/dot product**, **Euclidean/L2 distance**, and score/distance sort directions.
2. Work through a numerical example showing how the same vectors produce different rankings under different metrics.
3. Explain **L2-normalization** conditions, zero vectors, dimension mismatches, finite values, and why embeddings from different models/versions must not be mixed.
4. Distinguish **exact nearest neighbor** from **approximate nearest neighbor (ANN)**; interpret recall@K, latency, candidates/ef, and memory.
5. Understand metadata filtering: equality, range, Boolean, array/membership, AND/OR/NOT, prefilter/inline filter vs postfilter capabilities, and the effects of highly selective filters.
6. Select storage engines and indexes by **actually supported filters**, not merely the presence of a vector API.
7. Design filters for tenant, published status, locale, ACL, validity windows, and soft deletes, including source permission checks when projections are stale.
8. Write a Java reference implementation for exact filtered topK to serve as an oracle for ANN tests.
9. Call a vector-search API from Java with query vector, filter, limit, and result/timeout controls.
10. Design tests for recall@K, filter selectivity, data drift, versioning, concurrent updates, and error taxonomy; evaluate hybrid lexical–vector retrieval where appropriate.

## 2. Problem and Access Path: Vector + Metadata

An internal-documentation Q&A system:

```mermaid
flowchart LR
    U["User question"] --> A["Java API\nAuthN/AuthZ"]
    A --> E["Embedding model\nversion=v3"]
    E --> Q["Query vector\ndimension=d"]
    A --> F["Trusted filter\ntenant / role / state"]
    Q --> V["Vector index\nANN topK"]
    F --> V
    V --> C["Candidate IDs + scores"]
    C --> R["Source/ACL check\n+ rerank"]
    R --> X["Allowed results\n+ citations"]
```

Indexed document:

```json
{
  "id": "tenant-a|doc-104|chunk-2",
  "vector": [0.15, -0.32, 0.41, 0.08],
  "metadata": {
    "tenantId": "tenant-a",
    "documentId": "doc-104",
    "chunkId": "chunk-2",
    "language": "vi",
    "published": true,
    "category": "security",
    "modelVersion": "embed-v3",
    "sourceVersion": 12
  }
}
```

This is an **illustrative logical JSON**, not a universal payload across all vector DBs. Stores may call metadata `payload`, `attributes`, document fields, or properties; each system has distinct index/filter syntax.

The API goal is not "the 10 nearest vectors across the whole system", but rather:

> Retrieve up to 10 document chunks whose embeddings are closest to the question **within the set of documents the caller is authorized to view, already published, in the right language, and from the matching embedding version**.

This requirement must be translated into a **query contract** before tuning indexes or switching providers.

## 3. What Is a Vector Embedding?

An embedding is a sequence of real numbers representing an object in a multi-dimensional space:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d)\in \mathbb{R}^d.
\]

The object may be text, an image, a code snippet, a product, a user, or an event sequence. Embedding models attempt to place related objects close together **according to the geometry learned by the model**, without guaranteeing every "business-related" concept is represented accurately.

### 3.1. Dimension and Model Are Part of the Schema

A vector index typically requires a **fixed dimension**. If an index is configured for `d=768`, a 384- or 1,536-dimensional vector cannot simply be inserted without schema changes or justified transformations.

Metadata should record:

```text
embeddingModelId   = "text-embed-v3"
embeddingDimension = 768
normalization      = "l2-unit"
distanceMetric     = "cosine"
schemaVersion      = 2
```

These values are examples. They prevent querying a corpus generated by Model B using vectors from Model A. Two models sharing a dimension **do not imply matching coordinate semantics**; a new index, backfill, and verified cutover may be needed.

### 3.2. Input Data Types and Quality

Check at minimum:

- Vector has exactly `d` dimensions and is non-empty.
- No `NaN`, `+Infinity`, `-Infinity`, or values unsafe to serialize.
- No zero vectors when computing cosine (zero norm).
- Consistent normalization rules for both documents and queries.
- Vector store precision/quantization suitable for the model.
- Stable document ID and version for retries/reindexing.

Handle invalid vectors right at the ingestion/query boundary; an index containing embeddings from the wrong model can return bad rankings **without raising an exception**, making it harder to catch than dimension errors.

## 4. Cosine Similarity: Comparing Direction

For two non-zero vectors:

\[
\operatorname{cos}(\mathbf{x},\mathbf{q})=
\frac{\mathbf{x}\cdot\mathbf{q}}
{\|\mathbf{x}\|_2\,\|\mathbf{q}\|_2}.
\]

Where:

\[
\mathbf{x}\cdot\mathbf{q}=\sum_{i=1}^{d}x_i q_i,
\quad
\|\mathbf{x}\|_2=\sqrt{\sum_{i=1}^{d}x_i^2}.
\]

In real space, cosine similarity lies in `[-1,1]` (rounding errors may cause tiny deviations). Larger values indicate closer alignment in direction. Two positive collinear vectors, even with different magnitudes, have cosine equal to 1.

**Example:**

```text
query = [1, 0]
A     = [2, 0]
B     = [0.9, 0.1]
C     = [1, 1]

cos(query, A) = 1.0000
cos(query, B) ≈ 0.9939
cos(query, C) ≈ 0.7071

Cosine ranking: A > B > C
```

Cosine generally fits when **relative direction** matters and magnitude carries no business signal. However, some embedding models are trained/evaluated for **dot product or another metric**; never assume cosine is always best.

### 4.1. Cosine Similarity Differs from Cosine Distance

Some systems store:

\[
d_{\text{cosine}}=1-\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

In that case, **smaller distance is better**. Other engines may return a transformed `score` not bounded in `[-1,1]`. Never compare a `0.8` threshold from one engine directly with another without knowing score semantics.

### 4.2. Zero Vectors and Tiny Magnitudes

If `||x||=0`, cosine is undefined. If the norm is near zero, arithmetic can become unstable. Reject or enforce an explicit policy; **do not** substitute similarity 0 and treat it as valid data unless the model defines it that way.

## 5. Dot Product: Both Direction and Magnitude Matter

Inner product:

\[
\operatorname{dot}(\mathbf{x},\mathbf{q})
=\sum_{i=1}^{d}x_i q_i.
\]

Larger scores are typically considered closer when using **maximum inner product search (MIPS)**, though dot product is not bounded in `[-1,1]` for unnormalized vectors.

In Section 4's example:

```text
dot(query, A) = 2.0
dot(query, B) = 0.9
dot(query, C) = 1.0

Dot product ranking: A > C > B
```

Cosine ranks B above C, whereas dot product ranks C above B. This is **not a bug**: the two metrics optimize different geometric objectives.

### 5.1. When to Consider Dot Product?

- The embedding model was explicitly trained/recommended for inner product.
- Vector norm encodes useful information verified by relevance evaluation.
- The ANN engine supports the corresponding metric/score convention.
- You want to avoid norm division at query time when all vectors are pre-normalized at ingestion.

**Never choose dot product solely for speed in a single benchmark** without checking ranking differences.

## 6. Euclidean/L2 Distance: Absolute Distance

Euclidean distance:

\[
d_{L2}(\mathbf{x},\mathbf{q})=
\sqrt{\sum_{i=1}^{d}(x_i-q_i)^2}.
\]

For L2, **smaller is better**. Some indexes/engines use **squared L2** for performance:

\[
d^2_{L2}=\sum_{i=1}^{d}(x_i-q_i)^2.
\]

Because the square root is monotonically increasing on non-negative numbers, L2 and squared L2 yield identical rankings; however, **threshold values differ**.

In the example:

```text
L2(query, A) = 1.0000
L2(query, B) ≈ 0.1414
L2(query, C) = 1.0000

L2 ranking: B best; A and C tied
```

L2 fits when **magnitude and absolute position** in embedding space carry meaning. If a model generates varying norms without useful signal, L2 can produce undesirable rankings.

### 6.1. Comparison Table on the Same Data

| Vector | Cosine (higher better) | Dot (higher better) | L2 (lower better) |
| --- | ---: | ---: | ---: |
| A = [2,0] | 1.0000 | 2.0 | 1.0000 |
| B = [0.9,0.1] | 0.9939 | 0.9 | 0.1414 |
| C = [1,1] | 0.7071 | 1.0 | 1.0000 |

**Lesson:** Never persist `score` without metadata describing **metric, good/bad direction, transform, and model version**.

## 7. L2 Normalization: How the Metrics Relate

L2-normalization:

\[
\hat{\mathbf{x}}=
\frac{\mathbf{x}}{\|\mathbf{x}\|_2}.
\]

For two unit vectors:

\[
\hat{\mathbf{x}}\cdot\hat{\mathbf{q}}
=\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

And:

\[
\|\hat{\mathbf{x}}-\hat{\mathbf{q}}\|_2^2
=2-2\operatorname{cos}(\mathbf{x},\mathbf{q}).
\]

Therefore, when **both query and documents are normalized to unit norm (norm 1)**, **maximizing dot product**, **maximizing cosine similarity**, and **minimizing squared L2** yield the **exact same mathematical ranking** (ignoring tie-breaks, quantization, and ANN approximation).

However:

- If only the query is normalized while documents are not, this equivalence **does not hold**.
- Some vector stores normalize internally for the cosine metric; verify index behavior and returned scores.
- Quantization/ANN can introduce small differences or flip close rankings.
- Never mix normalized vectors with raw vectors unless schema/engine rules specify otherwise.
- If norm carries signal worth preserving, normalization strips that information.

### 7.1. Follow Model Guidance First, Then Test on Real Data

A sound process:

1. Read the **embedding model's** contract: which metric was it trained with, and are outputs pre-normalized?
2. Check whether the vector store fixes the metric at **index creation time** or per query.
3. Verify the API's score convention and transforms.
4. Build a domain-labeled query–document relevance dataset.
5. Run an **exact baseline** with the same embeddings and filters.
6. Measure ranking quality before choosing ANN index/configuration.
7. Lock model/metric/normalization versions into reproducible configuration.

Never switch cosine to dot in production without revalidating indexes, score thresholds, recall, and downstream ranking.

## 8. From Exact KNN to ANN: Trading Precision for Speed

**Exact nearest neighbor** scores all eligible candidates and sorts for `topK`. With `N` documents of `d` dimensions, a direct scan needs roughly `O(Nd)` arithmetic operations per query (excluding sort/optimizations). When `N` is large, that cost can exceed latency SLOs.

**Approximate nearest neighbor (ANN)** uses indexes to locate vectors **likely** close to the query without scanning the entire corpus:

- **HNSW / graph-based ANN:** traverses a multi-layer neighbor graph; offers search-width/`ef` parameters trading recall, latency, and memory.
- **IVF / cluster-based:** partitions vectors, visits clusters near the query, and inspects candidates; tunes `probes`.
- **Quantization / PQ / disk ANN:** compresses/reduces I/O at the cost of approximation error, system-dependent.
- **Flat / exact index:** fits small corpora or quality baselines; may use SIMD/hardware acceleration.

Parameter names differ across MongoDB Atlas Vector Search, Redis Vector Similarity, Elasticsearch/OpenSearch kNN, Qdrant, Milvus, Weaviate, Pinecone, `pgvector`, and engine versions. Do not look for `efSearch` on an engine supporting only `numCandidates` and assume they are equivalent.

### 8.1. Recall@K Measures How Many True Nearest Neighbors ANN Misses

Given exact results `E_K` and ANN results `A_K` under **the same filter**:

\[
\operatorname{Recall@K}
=\frac{|A_K\cap E_K|}{K}
\]

when at least `K` eligible candidates exist; otherwise set the denominator to `min(K, eligible count)` and state it explicitly. Recall@K only measures how closely ANN matches exact ranking—it does **not** measure whether results are helpful to the user.

### 8.2. The "Right" Metric Is Not Enough if ANN Picks the Wrong Candidates

Cosine may be the right metric, yet an ANN index with too low a candidate budget still misses true nearest neighbors. Adding highly selective metadata filters can cause recall to plummet if the engine does not combine filtering and traversal effectively.

**Two separate evaluation layers:**

1. **Ranking quality/metric:** given the full candidate pool, does ranking match domain relevance?
2. **Retrieval quality/ANN:** given the same metric/filter, does ANN retrieve the nearest candidates that an exact baseline finds?

Keep these two questions separate so you do not "fix" an ANN tuning issue by switching embedding models or vice versa.

## 9. Metadata Is Part of the Search Contract, Not Just Display Data

Metadata typically includes:

```text
tenantId         = "tenant-a"
published        = true
language         = "vi"
category         = "security"
documentId       = "doc-104"
ownerId          = "user-33"
visibility       = "team"
allowedGroupIds  = ["team-7", "team-9"]
validFrom        = 2026-11-01T00:00:00Z
validUntil       = null
sourceVersion    = 12
embeddingModelId = "embed-v3"
```

Example filter:

> `tenantId == tenant-a AND published == true AND language == vi AND (visibility == public OR allowedGroupIds CONTAINS team-7)`.

For each field, specify **type, requiredness, cardinality, indexability, null/missing semantics, and consistency with the source of truth**. Metadata is not merely JSON you can filter over for free.

### 9.1. Common Filter Operations

| Filter Operation | Example | Technical Question |
| --- | --- | --- |
| Equality | `tenantId = "tenant-a"` | Does the field have index/filter support? |
| Boolean | `published = true` | Are missing/null treated as false or unknown? |
| Set membership | `category IN ["sec","infra"]` | Where does the engine support IN/membership? |
| Array contains | `allowedGroupIds contains "team-7"` | Is the array multivalued or a JSON string? |
| Numeric range | `priceMinor >= 1000` | Numeric type, units, range index? |
| Time range | `validFrom <= now` | Timezone, precision, server/client clock? |
| AND/OR/NOT | `tenant AND (public OR team)` | Are Boolean nesting and NOT supported accurately? |
| Exists/null | `expiresAt exists` | How does missing differ from null? |
| Geo | `within radius 5 km` | Does the engine combine geo-indexes with vector search? |
| Full text | keyword on title/content | Is hybrid lexical–vector supported in one query? |

**Note:** Being able to **store metadata** does not mean being able to **filter metadata efficiently inside ANN**. A provider may store nested JSON while only filtering indexed scalar fields.

### 9.2. Design Schema Around Queries

If the service always filters by `tenantId` and `published`, they are not "extra" metadata; they are mandatory retrieval predicates. Index/configure them per engine and monitor selectivity. If safe tenant filtering is unsupported, reconsider a **collection/index per tenant** design or choose a better-suited engine.

## 10. Prefilter, Inline Filter, and Postfilter

Three concepts to distinguish:

- **Logical prefilter:** Determine the eligible document set by metadata first, then select topK within that set.
- **Integrated/inline filtering:** The engine interleaves filtering into ANN candidate generation; logically aiming for valid topK, though the physical plan does not necessarily pre-filter every document up front.
- **Postfilter:** ANN pulls top candidates globally/broadly, then discards candidates failing the filter afterward.

### 10.1. Why Can Postfiltering Underfill Results?

Suppose `K=10` and only 1% of the corpus belongs to `tenant-a`:

```text
ANN finds 10 nearest documents across the whole index
  9 documents from tenant-b
  1 document from tenant-a

Java filters for tenant-a:
  => only 1 result remains

Yet tenant-a's corpus actually has >10 documents close to the query.
```

With proper prefilter/integrated filtering, the engine finds up to 10 matching vectors within `tenant-a` (subject to ANN recall/availability). Postfiltering at `K=10` is **not equivalent** to "top 10 within tenant-a".

### 10.2. Oversampling Is Not a Complete Guarantee

A workaround is fetching `K'=1000` and filtering down to 10. This:

- Increases network, CPU, memory, and latency.
- Can still fall short under extremely selective filters.
- Does not guarantee accurate post-filter topK if ANN missed candidates.
- May pull sensitive IDs/metadata into Java memory or logs prior to filtering.
- Does not replace authorization at a trusted boundary.

Oversampling can be a **measured, controlled** tactic when an engine lacks prefiltering, but should not be the default for multi-tenant search requiring strict isolation.

### 10.3. Logical Filters and Physical Execution Can Differ

An API accepting a `filter` in a vector query does not prove the engine executes "scan full filter then exact search". The engine might use bitmaps, inverted metadata indexes, filtered graph traversal, partition isolation, or hybrid heuristics. Inspect **documented capabilities, index configuration, explain/profiling output, and empirical results**.

## 11. Filter Selectivity, `topK`, and Eligible Candidate Count

**Selectivity** can be thought of as the fraction of documents satisfying the filter in the corpus under consideration:

\[
s=\frac{N_{\text{eligible}}}{N_{\text{total}}}.
\]

Example: 1,000,000 vectors, only 2,000 belong to `tenant-a`:

\[
s=\frac{2{,}000}{1{,}000{,}000}=0.002=0.2\%.
\]

If every request typically filters a small tenant, global ANN with postfiltering very easily underfills. An index structure designed for **filtered ANN** or per-tenant data separation may fit better.

### 11.1. Edge Cases Under Highly Selective Filters

- **0 results:** The eligible set is genuinely empty; distinct from ANN failing to find enough.
- **Fewer than K results:** Valid if only N < K exist; could also reflect recall/candidate budget limits.
- **Filter on absent values:** e.g., `published` missing; may be excluded rather than treated as false.
- **Very large K:** ANN with a broad filter can return huge payloads, raising memory/latency.
- **Small eligible set:** Exact vector scan **over the prefiltered subset** is sometimes cheaper and more accurate than ANN.
- **Large eligible set:** ANN can help, but recall and p99 must be measured.

### 11.2. Know Which Layer `K` Applies To

`K` might refer to:

- Candidates inspected by the ANN engine.
- Maximum hits returned by the engine.
- Candidates passed to a reranker.
- Final results displayed to the user.

These numbers need not be equal. A pipeline might follow `ANN fetch=100 → ACL/source validation=85 → rerank=20 → UI limit=10`. Design budgets explicitly so "10 displayed results" is not confused with "only 10 candidates scored".

## 12. Choosing a Store by Real Filtering Capability

Survey checklist when evaluating tools:

| Requirement | What to Verify in the Engine | Appropriate Evidence |
| --- | --- | --- |
| Cosine/dot/L2 | Is metric set at index or query time? How is normalization handled? | Docs + small-vector ranking tests |
| ANN index | HNSW/IVF/flat, candidate knobs, quantization | Recall@K and p99 benchmarks |
| Metadata filter | Equality/range/boolean/arrays/OR/NOT/exists | Accuracy tests on real data shapes |
| Filtered ANN | Integrated into candidate selection or postfiltered? | Benchmarks at 0.1%, 1%, 50% selectivity |
| Multi-tenancy | What isolation do collections/namespaces/partitions/filters provide? | Cross-tenant leakage tests and DB roles |
| Updates/deletes | When do new vectors/metadata become searchable? | Visibility/consistency tests |
| Hybrid search | BM25 + dense, fusion/rerank supported? | Relevance judgments, latency measurements |
| Data types | Numeric/date/geo/list/missing semantics | Schema contract + negative test cases |
| Consistency | NRT/eventual, read-after-write, replicas | Read freshness under load/failover |
| Java access | SDK, REST/gRPC, type-safe filters? | Integration tests, timeout/retry tracing |
| Lifecycle | Snapshots, migrations, index rebuilds, backups | Recovery drills and operational plans |
| Cost | RAM/vector, index size, storage, query/update pricing | Representative workload benchmarks |

### 12.1. Common System Categories

- **Dedicated vector DBs:** Qdrant, Milvus, Weaviate, Pinecone, and similar systems focusing on ANN + metadata/payload filters; filter expressiveness, partitioning, and consistency vary by product.
- **Vector-capable search engines:** Elasticsearch/OpenSearch combine lexical search and vector/kNN alongside document fields; filtered kNN capabilities depend on version and index engine.
- **Multi-purpose stores with vector indexes:** MongoDB Atlas Vector Search, Redis Search/Vector Similarity, Neo4j vector index, PostgreSQL/`pgvector`, and others; advantageous when data and query patterns already live there, though filtered ANN and transaction/read-model semantics must be checked per engine.

**Do not treat this table as claiming all products share identical APIs or behavior.** A feature existing in a newer release does not mean your running deployment has enabled or indexed it properly.

### 12.2. Pre-Selection Questions

1. Can mandatory filters be pushed down into the ANN query itself?
2. Can `tenantId`, `published`, `language`, and timestamp ranges be indexed as the engine expects?
3. Do `NOT` or array membership work correctly with null/missing values?
4. Does the engine sort by ascending similarity or descending distance?
5. Must the metric be fixed when creating the vector index?
6. Can candidate budgets/ANN parameters be tuned to hit recall targets on filtered subsets?
7. Is version guarding available when updating documents/vectors with the same ID?
8. Is there a separate metadata update path, and when do filter changes become visible?
9. Are namespaces/collections-per-tenant supported if isolation and data residency require them?
10. Does the Java SDK properly handle timeouts, pagination, batching, tracing, auth, and TLS?

## 13. Tenant Filtering, ACLs, and Sensitive Data

**Security must never be delegated to a ranking score.** A vector very close to the query belonging to another tenant must still be excluded before returning data; no similarity threshold substitutes for access control.

### 13.1. Mandatory Tenant Filters

Logical predicate example:

```text
tenantId = authenticatedTenantId
AND published = true
AND embeddingModelId = expectedModelId
AND (visibility = "public" OR allowedGroupIds CONTAINS groupId)
```

- `authenticatedTenantId` comes from a verified JWT/session/identity provider—never blindly accepted from a JSON body.
- Filter both `tenantId` and document-level permissions if the domain uses intra-tenant ACLs.
- If a document's permission list changes, the search index may be **stale** due to ingestion/refresh lag; when serving sensitive content, enforce a **source-of-truth authorization check** or proven isolation/permission mechanisms.
- If metadata ACLs cannot express a required filter operation, never silently drop the condition and claim client-side filtering is equivalent.
- Never log vectors, raw text, or sensitive IDs/ACLs into metric labels.

### 13.2. "TopK First Then Auth Filter" Both Underfills and Raises Risk

Even if Java filters at the end and withholds unauthorized items from the UI, code touching unauthorized candidates may still:
- Emit sensitive logs/traces.
- Run rerankers or LLM prompts over unauthorized content.
- Leak side channels via hit counts and latency.
- Underfill results even when valid documents exist.

Prefer **namespace/collection partitioning or filtered retrieval inside the search store**, plus a final permission check against the authoritative source.

### 13.3. Soft Deletes and Retention

`deleted=true` or `published=false` in metadata are helpful filters, but if the latest deletion hasn't been indexed yet, ANN queries can still surface old vectors. For legal/security deletions, update the authorization system and block content access **immediately at the authoritative source**, without waiting for vector index refreshes.

## 14. Designing Filterable Metadata Schemas

Logical document example:

```json
{
  "id": "tenant-a|doc-104|chunk-2",
  "embedding": [0.15, -0.32, 0.41, 0.08],
  "tenantId": "tenant-a",
  "documentId": "doc-104",
  "chunkOrdinal": 2,
  "language": "vi",
  "published": true,
  "visibility": "team",
  "allowedGroupIds": ["team-7", "team-9"],
  "validFromEpochMs": 1793491200000,
  "validUntilEpochMs": null,
  "sourceVersion": 12,
  "modelVersion": "embed-v3"
}
```

### 14.1. Data Types Must Be Consistent

- `published` is a Boolean, never `"true"` in one record and `true` in another.
- `sourceVersion` is an integer with clear numeric ordering, never lexical strings where `"10" < "2"`.
- Timestamps use UTC/epoch milliseconds or an engine-supported datetime type; avoid ambiguous timezones.
- `allowedGroupIds` is an array of normalized IDs, with membership filter semantics tested.
- What does null/missing `validUntil` mean? Write the exact "not expired" predicate per engine.
- `modelVersion` is part of validation; equal dimensions never guarantee compatibility.
- For chunked documents, every chunk must keep tenant/document ACL metadata consistent with the source.

### 14.2. Metadata Indexes Differ from Vector Indexes

Vector indexes accelerate nearest-neighbor search. Metadata/payload/inverted indexes accelerate predicates like `tenantId` or ranges. A store may permit filtering without metadata indexes, but it must scan/check more candidates, worsening p99. Create metadata indexes aligned with **frequent queries** rather than indexing every field unconditionally.

### 14.3. Do Not Store Private Data in Metadata Merely for Filtering Convenience

Metadata stored in a vector store may have different access, backup, and retention policies than the source. Instead of storing real emails/phones/names, consider internal IDs or non-sensitive group keys. Still verify permissions; hashed identifiers do not automatically anonymize data if re-identification is possible.

## 15. Qdrant Example: Choosing Cosine and Payload Filtering

Qdrant serves as a concrete vector-store example. The REST API and schema here are **illustrative for versions supporting the Query Points API**; verify deployment, auth, network policy, version, and payload index settings before running.

### 15.1. Creating a Collection with a Fixed Metric

```http
PUT /collections/document-chunks
Content-Type: application/json

{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  }
}
```

Dimension 4 is strictly for hand calculation; production embedding models use larger `d`. Qdrant computes cosine according to its own semantics (including corresponding normalization); do not assume from the metric name that raw stored vectors/scores match your Java code digit-for-digit.

Create payload indexes for frequently filtered fields per configuration/version:

```http
PUT /collections/document-chunks/index
Content-Type: application/json

{
  "field_name": "tenantId",
  "field_schema": "keyword"
}
```

```http
PUT /collections/document-chunks/index
Content-Type: application/json

{
  "field_name": "published",
  "field_schema": "bool"
}
```

Payload indexes help the engine plan filters better by data shape; building indexes also consumes resources, so choose based on workload and observed performance.

### 15.2. Vector Query with Engine-Side Filter

```http
POST /collections/document-chunks/points/query
Content-Type: application/json

{
  "query": [0.15, -0.32, 0.41, 0.08],
  "filter": {
    "must": [
      {"key": "tenantId", "match": {"value": "tenant-a"}},
      {"key": "published", "match": {"value": true}},
      {"key": "language", "match": {"value": "vi"}}
    ]
  },
  "limit": 10,
  "with_payload": ["documentId", "tenantId", "language", "sourceVersion"]
}
```

Here **AND** conditions are expressed using `must`. The filter is an input to the vector search engine, unlike Java running an unfiltered query and discarding mismatches afterward. Results carry scores per metric/engine semantics; verify score direction, filter accuracy, and latency bounds in practice.

**Never copy these parameters/responses into Elasticsearch/MongoDB/Redis as if every engine used Qdrant JSON.**

## 16. MongoDB Atlas Vector Search Example: Filter Fields Must Be in the Index

MongoDB can act as the **source of truth** or simultaneously serve vector search when supported by the deployment. An Atlas Vector Search query typically uses an aggregation pipeline with `$vectorSearch`; example:

```javascript
db.documents.aggregate([
  {
    $vectorSearch: {
      index: "document_vector_index",
      path: "embedding",
      queryVector: [0.15, -0.32, 0.41, 0.08],
      numCandidates: 100,
      limit: 10,
      filter: {
        tenantId: "tenant-a",
        published: true,
        language: "vi"
      }
    }
  },
  {
    $project: {
      _id: 0,
      documentId: 1,
      tenantId: 1,
      language: 1,
      score: { $meta: "vectorSearchScore" }
    }
  }
]);
```

To filter those fields, **the vector search index definition must configure each field with type `filter`** (alongside the vector field with matching dimension/similarity). Simply having a field on collection documents does not mean `$vectorSearch.filter` permits filtering on it across all indexes/versions.

### 16.1. ANN Parameter Names Are Not Semantically Equivalent

`numCandidates=100` here controls candidate count per the Atlas Vector Search API/version. It is **not** `topK=100` returned, nor is it bit-for-bit equivalent to HNSW `efSearch` or Qdrant parameters. Evaluate via recall@K/latency rather than carrying over identical numbers during migrations.

### 16.2. Never Port Scores Directly Between Systems

`vectorSearchScore` carries Atlas Vector Search semantics and scale; `score` in Qdrant/Redis/OpenSearch or self-computed `cosine` can differ. When exposing a unified API, attach `metricId` and provenance alongside `score`, or calibrate/normalize **via empirical evaluation**—never assume "0.82 means the same thing on every provider".

## 17. Java: Implementing Exact TopK to Verify Metrics and Filters

This is a **reference implementation** in Java 17 for a small vector set. It applies **metadata filtering first**, then computes exact scores. Use it as an oracle in unit/integration tests, not as an ANN replacement for corpora of millions of documents.

### 17.1. DTOs and Metrics

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

enum Metric { COSINE, DOT, L2_SQUARED }

record VectorDoc(
    String id,
    String tenantId,
    String language,
    boolean published,
    String modelVersion,
    double[] vector
) {}

record VectorHit(String id, double rankScore) {}
```

In this reference code, **`rankScore` is always defined as "higher is better"**. For L2, **negative squared distance** is used for unified sorting; this is **not** the score convention used by every vector DB.

### 17.2. Scoring and Validation Functions

```java
static void validateVector(double[] values, int dimension) {
    if (values == null || values.length != dimension
            || dimension <= 0) {
        throw new IllegalArgumentException("Invalid dimension");
    }
    for (double value : values) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("Non-finite vector");
        }
    }
}

static double rankScore(
    double[] query, double[] doc, Metric metric
) {
    validateVector(query, query.length);
    validateVector(doc, query.length);

    double dot = 0.0;
    double qNorm2 = 0.0;
    double dNorm2 = 0.0;
    double squaredDistance = 0.0;

    for (int i = 0; i < query.length; i++) {
        double q = query[i];
        double d = doc[i];

        dot += q * d;
        qNorm2 += q * q;
        dNorm2 += d * d;
        squaredDistance += (q - d) * (q - d);
    }

    double score = switch (metric) {
        case DOT -> dot;
        case L2_SQUARED -> -squaredDistance;
        case COSINE -> {
            if (qNorm2 <= 0.0 || dNorm2 <= 0.0) {
                throw new IllegalArgumentException(
                    "Cosine undefined for zero vector"
                );
            }
            yield dot / Math.sqrt(qNorm2 * dNorm2);
        }
    };

    if (!Double.isFinite(score)) {
        throw new IllegalArgumentException("Invalid score");
    }
    return score;
}

static double[] normalizeL2(double[] values) {
    validateVector(values, values.length);
    double norm2 = 0.0;
    for (double value : values) {
        norm2 += value * value;
    }
    if (!(norm2 > 0.0) || !Double.isFinite(norm2)) {
        throw new IllegalArgumentException("Invalid norm");
    }
    double norm = Math.sqrt(norm2);
    return Arrays.stream(values)
        .map(x -> x / norm)
        .toArray();
}
```

These functions serve as an educational baseline, not a substitute for vetted math libraries on huge vectors or extreme values. Summing squares in `double` can overflow/underflow on extreme inputs; production should control scaling per embedding model and use numerically stable implementations if needed.

### 17.3. Filtering by Tenant/Language/Published Before Ranking

```java
static List<VectorHit> exactTopK(
    List<VectorDoc> corpus,
    double[] query,
    Metric metric,
    String tenantId,
    String language,
    String expectedModelVersion,
    int k
) {
    if (k <= 0 || k > 100) {
        throw new IllegalArgumentException("Invalid topK");
    }
    validateVector(query, query.length);

    return corpus.stream()
        .filter(doc -> tenantId.equals(doc.tenantId()))
        .filter(VectorDoc::published)
        .filter(doc -> language.equals(doc.language()))
        .filter(doc -> expectedModelVersion.equals(
            doc.modelVersion()
        ))
        .map(doc -> new VectorHit(
            doc.id(), rankScore(query, doc.vector(), metric)
        ))
        .sorted(
            Comparator.comparingDouble(VectorHit::rankScore)
                .reversed()
                .thenComparing(VectorHit::id)
        )
        .limit(k)
        .toList();
}
```

This method assumes `tenantId`, `language`, and `expectedModelVersion` are verified non-null at the API boundary. It illustrates that filtering is a **logical part of nearest-neighbor search**, not an optional cleanup step after slicing `topK`.

### 17.4. Hand-Checkable Example

```java
var docs = List.of(
    new VectorDoc("A", "tenant-a", "vi",
        true, "v3", new double[]{2, 0}),
    new VectorDoc("B", "tenant-a", "vi",
        true, "v3", new double[]{0.9, 0.1}),
    new VectorDoc("C", "tenant-a", "vi",
        true, "v3", new double[]{1, 1}),
    new VectorDoc("D", "tenant-b", "vi",
        true, "v3", new double[]{100, 0}),
    new VectorDoc("E", "tenant-a", "en",
        true, "v3", new double[]{10, 0}),
    new VectorDoc("F", "tenant-a", "vi",
        false, "v3", new double[]{10, 0})
);

var cosine = exactTopK(
    docs, new double[]{1, 0}, Metric.COSINE,
    "tenant-a", "vi", "v3", 3
);
// IDs by score and tie-break: [A, B, C].

var dot = exactTopK(
    docs, new double[]{1, 0}, Metric.DOT,
    "tenant-a", "vi", "v3", 3
);
// IDs: [A, C, B].

var l2 = exactTopK(
    docs, new double[]{1, 0}, Metric.L2_SQUARED,
    "tenant-a", "vi", "v3", 3
);
// IDs: [B, A, C] (A/C equal distance; ID tie-break).
```

D/E/F may have high vector scores, yet must be excluded by tenant/language/published status. If an ANN query ever returns D in `tenant-a`'s results, that is a filtering or mapping/identity bug to investigate—not merely a relevance issue.

## 18. Java: Calling a Vector Store Over HTTP with Typed Filters

Example using **Qdrant Query Points API**, `java.net.http.HttpClient`, and Jackson `ObjectMapper`. It shows how to **build filters from verified data** rather than accepting raw JSON filters from clients. This is a read-only example using an illustrative 4 dimensions.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record QdrantHit(
    String id,
    double score,
    String documentId,
    long sourceVersion
) {}

final class VectorSearchGateway {
    private final HttpClient http;
    private final ObjectMapper json;
    private final URI queryEndpoint;
    private final String apiKey;

    VectorSearchGateway(
        HttpClient http, ObjectMapper json,
        URI queryEndpoint, String apiKey
    ) {
        this.http = http;
        this.json = json;
        this.queryEndpoint = queryEndpoint;
        this.apiKey = apiKey;
    }

    List<QdrantHit> search(
        String authenticatedTenantId,
        String language,
        double[] embedding,
        int limit
    ) throws Exception {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid limit");
        }
        validateVector(embedding, 4);

        List<Double> vector = new ArrayList<>();
        for (double value : embedding) {
            vector.add(value);
        }

        var filter = Map.of(
            "must", List.of(
                Map.of("key", "tenantId",
                       "match", Map.of(
                           "value", authenticatedTenantId)),
                Map.of("key", "language",
                       "match", Map.of("value", language)),
                Map.of("key", "published",
                       "match", Map.of("value", true))
            )
        );

        var body = Map.of(
            "query", vector,
            "filter", filter,
            "limit", limit,
            "with_payload", List.of(
                "tenantId", "documentId", "sourceVersion"
            )
        );

        HttpRequest.Builder builder = HttpRequest.newBuilder()
            .uri(queryEndpoint)
            .timeout(Duration.ofSeconds(2))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(body)
            ));

        if (apiKey != null && !apiKey.isBlank()) {
            builder.header("api-key", apiKey);
        }

        HttpResponse<String> response = http.send(
            builder.build(),
            HttpResponse.BodyHandlers.ofString()
        );

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Vector query HTTP " + response.statusCode()
            );
        }

        JsonNode points = json.readTree(response.body())
            .path("result").path("points");

        if (!points.isArray()) {
            throw new IllegalStateException(
                "Unexpected Qdrant response shape"
            );
        }

        List<QdrantHit> hits = new ArrayList<>();
        for (JsonNode point : points) {
            JsonNode payload = point.path("payload");
            String resultTenant =
                payload.path("tenantId").asText("");

            if (!authenticatedTenantId.equals(resultTenant)) {
                throw new SecurityException(
                    "Unexpected cross-tenant search result"
                );
            }

            hits.add(new QdrantHit(
                point.path("id").asText(),
                point.path("score").asDouble(),
                payload.path("documentId").asText(),
                payload.path("sourceVersion").asLong()
            ));
        }
        return List.copyOf(hits);
    }
}
```

**Limitations of the example:**

- `queryEndpoint` must be configured from **trusted application config**, never assembled from user-entered URLs; enforce HTTPS/TLS and proper credential management.
- `authenticatedTenantId` and `language` must be validated in the controller/service; source authorization remains the final check for sensitive data.
- In production, **never silently accept `asLong()` defaults for missing versions**; add validation on payload/ID/score before accepting hits.
- For `HTTP 429/5xx`, classify errors and apply bounded retry/backoff/jitter, circuit breakers, and request deadlines; never retry endlessly.
- Project minimal payload fields; avoid returning embeddings or full text unnecessarily.
- `QdrantHit.score` must not be presented as a "probability of correctness" or compared against another provider's threshold.
- API response shapes, pagination, and options depend on Qdrant version; verify on the deployed cluster.

A real integration layer should map results to Qdrant-independent DTOs while logging metric ID/version and provenance diagnostics in logs/traces.

## 19. Combining Lexical Search, Vector Search, and Reranking

Vector similarity does not solve every query. For `"CVE-2026-12345"` or a rare SKU code, an **exact keyword match** can matter far more than semantic proximity.

A hybrid pipeline typically looks like:

```mermaid
flowchart LR
    Q["User query"] --> T["Query parsing / authorization"]
    T --> L["Lexical/BM25 retrieval\nfiltered by tenant"]
    T --> V["Vector ANN retrieval\nsame filter"]
    L --> F["Fusion/RRF\ndedupe by documentId"]
    V --> F
    F --> R["Rerank\n+ source ACL check"]
    R --> O["Final topK"]
```

### 19.1. Why Not Add Raw Scores Directly?

BM25 scores, cosine similarities, L2 distances, and vector-store-specific scores lie on **different scales**. Computing `bm25Score + cosineScore` is unfounded without calibrating distributions and weights on labeled data.

One option is **Reciprocal Rank Fusion (RRF)** based on rank positions:

\[
\operatorname{RRF}(d)
=\sum_{r\in\text{rankers}}
\frac{1}{k_{\text{rrf}}+\operatorname{rank}_r(d)}.
\]

This is a rank-fusion method and does not itself enforce permissions/tenancy. Both lexical and vector branches must apply consistent filters before fusion; add a final permission check if projections can be stale.

### 19.2. A Reranker Cannot Fix Retrieval Quality

Cross-encoder/LLM rerankers only reorder **already-retrieved candidates**. If postfiltering dropped 9 valid hits or ANN recall is low, a reranker cannot recover documents missing from the candidate pool. Therefore, evaluate retrieval recall and filter accuracy before tuning rerank models.

### 19.3. Using Graph/Keyword Signals as a Metadata Gate

In this Java NoSQL stack, Neo4j may identify related document IDs via relationships, MongoDB hold authoritative metadata, Redis cache certain permissions/tags, and Cassandra hold key-partitioned projections. Calling multiple stores sequentially introduces varying eventual-consistency races. Establish **one authoritative permission source**, invalidation rules, and query plans limiting N+1 calls; never treat "joining in Java" as a cross-store ACID transaction.

## 20. Choosing Thresholds and Explaining "Not Found"

An API may want to return only "sufficiently similar" hits:

```text
if score >= 0.80:
    return hit
else:
    omit
```

This rule is **meaningful only if**:

- The engine's score genuinely obeys **higher is better**.
- The score scale aligns with the threshold.
- Model, normalization, metric, and index have not changed unexpectedly.
- The threshold was evaluated on a representative domain relevance label set.
- Filters were applied properly; empty results aren't simply from exhausting candidate budgets.
- Different languages, query lengths, or out-of-domain queries have explicit policies.

For raw L2 distance, **smaller is better**, so `score >= 0.8` points in the wrong direction. If the Java baseline uses `rankScore=-L2^2`, thresholds must be converted under that formula—never carry `0.8` over from cosine.

### 20.1. Zero Results Have Many Causes

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Tenant corpus actually empty | No eligible documents | Count with metadata filter |
| Filter overly restrictive | Wrong AND, missing field, null | Print filter logic and test fixtures |
| Metadata not yet indexed | Eventual consistency / CDC lag | Check `sourceVersion` / refresh |
| Query/corpus model mismatch | Embeddings not in same space | Compare `modelVersion` / dimensions |
| Low ANN recall | Very selective filter / small candidate budget | Run exact baseline and raise search budget |
| Wrong threshold | Wrong score scale / direction | Check metric and score distribution |
| Wrong collection/namespace | Multi-tenant routing/alias bug | Inspect target config and traces |
| Authorization blocks everything | User lacks permissions | Legitimate 0 results, never bypass filter |
| Index/search partial failure | Shard/node error | Check response errors/health |
| Data legitimately deleted | Retention / visibility policy | Source-of-truth state and tombstones |

Never "fall back to an unfiltered search" when hit counts are low—that risks widening access beyond granted permissions.

## 21. Updating Metadata, Embeddings, and Cross-Store Consistency

One document can undergo three independent updates:

```text
T0: content changes, sourceVersion=12
T1: ACL changes, permissionVersion=9
T2: embedding model upgraded from embed-v2 to embed-v3
```

If indexers run asynchronously, vectors and metadata can temporarily diverge from source state. Possible states:

- Embedding is already v3 while metadata stays at `permissionVersion` 8.
- ACL was revoked, yet search index still permits the old group.
- Search index has the new vector, but old `chunkId`.
- A worker writes `sourceVersion` 11 after version 12 and regresses metadata.
- Alias switched to index v3 while query encoder still produces v2 vectors.

**These are projection synchronization risks, not merely "low ANN score".**

### 21.1. Attaching Versions and Event Ordering

Each indexed document can store:

```text
sourceVersion
embeddingModelVersion
embeddingGenerationId
permissionVersion
documentId
chunkId
indexedAt
```

Use stable IDs, per-aggregate-key event ordering, version gates on write, and source reconciliation. Reading current version in Java and sending an unconditional write **is not** CAS if two indexers race.

### 21.2. Reindexing When Changing Model/Metric

A controlled cutover workflow:

1. Pin the new embedding model, metric, and normalization.
2. Provision a new index/collection matching dimensions and filter schema.
3. Backfill vectors and metadata/versions with validation.
4. Run dual-reads/evaluation corpus comparing recall@K, precision, and p95/p99.
5. Catch up pending source events.
6. Switch routing/aliases/version selection with a rollback plan.
7. Retain the old index for the rollback window, then purge per retention.

Do not overwrite v2 embeddings with v3 inside the old index while v2 query vectors are still served over an "acceptable" window without an explicit mixed-version design.

### 21.3. TTL / Soft Delete and Revocation

A vector DB may not share the same TTL/transaction semantics as MongoDB/Redis/Cassandra/Neo4j. If a document is deleted, remove or mark the indexed item, invalidate permission caches, and guard against stale events resurrecting data. For sensitive access controls, **stop serving content at source authorization** even before the search index catches up.

## 22. Performance: Accurate Filtering, Sufficient Recall, and Latency Within Budget

A meaningful benchmark must use a **representative** workload:

```text
N documents           = 1,000,000
embedding dim         = 768
topK                  = 10
tenant filter         = 0.2% / 2% / 20% / 100%
published ratio       = 70%
ANN candidate budget  = multiple levels
query distribution    = anonymized real traffic
index state           = steady state + concurrent updates
concurrency           = 1 / 10 / 100 requests
```

Measure at minimum:

- **p50/p95/p99 latency** and query timeout rates.
- **Recall@K** against the exact baseline **under the same filters**.
- **Valid returned result count** and empty/underfilled rate when eligible documents exist.
- **Filter false positives** (must be 0 by contract, especially tenant/ACL).
- CPU, RAM, SSD/I/O, index size, and build/rebuild time.
- Update/delete/metadata freshness lag.
- Network byte cost and payload size returned to Java.
- Impact of index concurrency, filter selectivity, bursts, and replica failover.

### 22.1. Multi-Dimensional Trade-offs

| Optimization | Intended Benefit | Potential Increased Cost |
| --- | --- | --- |
| Raise ANN candidates/ef | Higher recall | CPU/latency/memory |
| Lower candidate budget | Faster queries | Missing true nearest neighbors |
| Exact search after prefilter | Exact recall within small subset | Expensive when subset is large |
| Indexing many metadata fields | Faster filtering | Storage, ingestion/update overhead |
| Quantization | Lower RAM/I/O | Similarity/recall error |
| Per-tenant collections | Isolation / filter selectivity | Many indexes and operational complexity |
| Hybrid BM25 + ANN | Better relevance across query types | Two pipelines and fusion/rerank cost |
| Post-ANN oversampling | Can fill topK after postfilter | No topK guarantee, higher cost |
| Query caching | Lower latency | Stale results, ACL invalidation risk |

Never optimize a single metric in isolation. `p95=15ms` that leaks another tenant or hits `recall@10=0.3` **fails** requirements.

### 22.2. Thresholds and Relevance Evaluation

Curate real queries with `relevant/non-relevant` or 0–3 graded labels and measure `Precision@K`, `nDCG`, and `Recall@K` across user cohorts. Evaluate cosine/dot/L2 with the **same model, dataset, and filters**; never compare disparate configurations and attribute differences purely to the metric.

### 22.3. Query Timeouts and Degraded Mode

If the vector store is unavailable, return a structured error or fall back to **permission-filtered lexical search** if the product contract permits. Never fall back to unfiltered global results; never hang HTTP requests indefinitely. Retries across SDK and network layers must share one deadline; bounded backoff + jitter prevents worsening cluster overload.

## 23. Testing Correctness and Distributed Failures

Integration tests must run against real engine versions, not merely mocked clients. Build a small vector suite for exact Java verification alongside a large dataset with realistic filter selectivity and churn.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Cosine ranking | `q=[1,0]`, A/B/C per example | A > B > C |
| Dot ranking | Same A/B/C | A > C > B |
| L2 ranking | Same A/B/C | B first, A/C tied |
| Normalize both sides | Non-zero vectors, unit norm | Cosine/dot/squared-L2 yield same ranking |
| Zero vector | `q=[0,0]`, cosine | Validation rejects / dedicated path |
| Dimension mismatch | Query `d=3`, index `d=4` | Client/server rejects |
| NaN/Infinity | Non-finite payload | Not indexed or queried |
| Model mismatch | Corpus v2, query v3 | Never mixed; explicit version routing |
| Tenant filter | D very close but `tenant-b` | D never returned to `tenant-a` |
| Published filter | F scores high, unpublished | F never returned |
| Range filter | `updatedAt` in interval | Exact boundaries/types/timezone |
| Missing metadata | `published` absent | Excluded per policy; no guessed default |
| Boolean OR/AND | public or authorized group | OR never turns into AND |
| Array membership | `allowedGroupIds` contains `team-7` | Matches per proper semantics |
| Exact after filter | `tenant-a` has 20 docs, `K=10` | 10 valid results when available |
| Postfilter underfill | Global ANN `K=10`, 1% eligible | Detects missing results vs exact |
| ANN recall | Multiple candidate budgets | Recall@K and p99 meet thresholds |
| Empty tenant | Zero eligible docs | Returns 0 cleanly, no cross-tenant fallback |
| Revoked permission | ACL revoked, index lags | Source check blocks content |
| Duplicate events | Event `sourceVersion` 12 repeated | No duplicate documents or side effects |
| Out-of-order events | V12 indexed before V11 | V11 does not overwrite backward |
| Delete + late upsert | Delete V13, late upsert V12 | No resurrection |
| Index rebuild | Cutover v2→v3 | Query model and index version stay aligned |
| Sparse/high-selectivity | Tenant is 0.1% of corpus | Recall and filtering remain valid |
| Concurrent updates | Metadata/embedding same ID | Version guard stops stale writes |
| HTTP 429/5xx | Controlled mock/proxy faults | Bounded retry/timeout/degraded mode |
| Result mapping | Missing field or invalid score in response | Reject; do not leak data |
| Multi-store lag | MongoDB changes ACL, vector store lags | Search index not treated as auth authority |

### 23.1. Testing Filtered Recall@K

```text
Given:
  1,000 vectors labeled with tenant, published, language.
  Filter: tenant=a AND published=true AND language=vi
  K=10
When:
  Java exactTopK computes cosine over eligible subset.
  Vector store ANN uses same metric and filter.
Then:
  Every ANN hit satisfies the filter.
  Recall@10 = overlap(ANN, EXACT)/10 is measured.
  If >=10 eligible vectors exist, underfilled results are investigated.
  p95/p99 latency and candidate budgets are recorded.
```

### 23.2. Testing Permissions When Metadata Is Stale

```text
Given:
  Doc X originally public, present in vector index.
  Source updates X -> restricted at version 9.
  Search projection still shows public version 8.

When:
  Unauthorized user runs vector search during the lag window.

Then:
  Search layer must NOT expose X's content if policy requires
  immediate revocation.
  Source-level ACL check blocks X before returning text/chunks.
  Metrics record projection lag; authorization is never bypassed.
```

### 23.3. Indexer Fault Injection

Drop ACKs after the vector store writes; replay the event with the same ID/version while concurrently updating the source to a new version. Expected outcome: no duplicate IDs, no overwriting newer versions, no mismatched `modelVersion`, and reconciliation resolves indeterminate first attempts. This tests **operational behavior and consistency**, distinct from ANN metrics.

## 24. Practice Exercises

**Context:** Build a multi-tenant Java API for internal documentation search. MongoDB stores source documents/ACLs, Redis caches metadata, Cassandra stores events by access pattern, Neo4j stores links between topics and documents, and a vector store stores chunk embeddings. Users may view only published documents in their own tenant and authorized groups.

### Exercise A — Choosing Metrics with Concrete Numbers

Given:

```text
q=[1,0]
A=[2,0]
B=[0.9,0.1]
C=[1,1]
```

1. Compute dot/cosine/L2 for A, B, and C.
2. Rank them under each metric.
3. L2-normalize q/A/B/C to norm 1 and verify dot/cosine/squared-L2 yield matching rankings.
4. Explain why a cosine threshold of `0.9` cannot be reused unchanged for L2 distance.
5. Select the metric when the model recommends dot product and vector norms carry meaning.

### Exercise B — Designing Metadata Filters

Corpus fields:

```text
tenantId, published, language,
allowedGroupIds, visibility, validUntil,
modelVersion, sourceVersion
```

Write the predicate:

- User belongs to `tenant-a`, groups `team-7` and `team-9`.
- Document published, `language=vi`.
- `visibility` public **or** `allowedGroupIds` contains an authorized group.
- `validUntil` absent or not expired per a trusted time source.
- `modelVersion` matches the query encoder.

List the filter operators the engine **must support**; if an engine cannot filter array membership/OR, propose an alternative design rather than dropping the condition.

### Exercise C — Exact Java Baseline and ANN Evaluation

Implement `exactTopK` in Java 17. Generate a small labeled dataset with tenant/published fields, then compare against Qdrant or an approved engine. Measure Recall@10 at filter selectivities of 0.1%, 1%, 10%, and 100%, tuning ANN candidates until SLOs are met.

### Exercise D — Java Vector Query with Authorization

Write a gateway with signature:

```java
List<SearchHit> search(
    AuthenticatedPrincipal principal,
    float[] embedding,
    SearchFilter filter,
    int topK
);
```

Requirements:

1. `tenantId` comes from `principal`, never from client request parameters.
2. Validate dimensions, finite values, `modelVersion`, and `K` bounds.
3. Serialize allowlisted filters to the engine's API.
4. Enforce timeouts, bounded retries/backoff, and error classification.
5. Use per-hit IDs to hydrate content from MongoDB or an authoritative source and **verify ACLs**.
6. Log latency/filter-count/recall metrics without exposing raw vectors/PII.

### Exercise E — Choosing an Engine by Filter Capabilities

Compare at least three infrastructure options:

- A dedicated vector database.
- Elasticsearch/OpenSearch with vector search.
- MongoDB Atlas Vector Search or Redis/Neo4j vector index.

Build a capability matrix: metric, dimensions, filtered ANN, Boolean/range/array filters, metadata indexes, tenant isolation, consistency, Java SDK, throughput, recall, cost, and backup/reindex. Every conclusion cell must cite a **real deployed version or integration test**, never marking "supported" based merely on a blog post.

### Exercise F — Eventual Consistency and Access Revocation

Source revokes access to `doc-104` at `permissionVersion=9`, while the vector store remains at version 8. Write a test proving the user receives no stale content even if ANN returns the hit. Design metadata updates, tombstones/reconciliation, and event ordering to prevent late events from restoring revoked permissions.

### Exercise G — Hybrid Lexical + Vector

Given an exact SKU query and a natural-language query, compare lexical/BM25, cosine vector search, and RRF fusion. Evaluate Precision@10/nDCG, p95 latency, and tenant filter correctness. Explain why adding uncalibrated raw BM25 scores to cosine scores is a weak baseline.

**Grading Criteria:** Solutions must demonstrate **consistent metrics/normalization**, **metadata filters aligned with semantics and engine capabilities**, **sufficient recall on filtered subsets**, **zero cross-tenant leaks**, and a Java plan for timeouts, versioning, and index migrations.

## 25. Common Mistakes

1. **"Nearest vector" without stating the metric.** Identical data produces different rankings.
2. **Treating cosine and dot as always equivalent.** They match in ranking only under proper normalization conditions.
3. **Confusing lower L2 distance with higher score.** Reverses sort order and thresholds.
4. **Switching metrics while keeping the old threshold.** Incompatible scales.
5. **Allowing zero/NaN/Infinity vectors.** Undefined cosine or corrupted scores.
6. **Mixing embedding models merely because dimensions match.** Coordinates inhabit incompatible semantic spaces.
7. **Fetching `topK=10` then filtering tenant in Java.** Can return 0–1 results despite plenty of matching docs.
8. **Assuming oversampling always fixes postfiltering.** Still cannot guarantee full topK/recall.
9. **Assuming storing metadata guarantees efficient ANN filtering.** Must verify index/filter support.
10. **Dropping group/OR filters because the engine lacks support.** Critical authorization bug.
11. **Trusting stale index filters for revoked permissions.** Source authorization is required.
12. **Comparing raw Qdrant scores to Atlas scores.** Semantics may differ.
13. **Equating ANN recall@K with user relevance.** Two distinct evaluation metrics.
14. **Evaluating ANN without the same filter as the exact baseline.** Unfair comparison.
15. **Assuming few results means few documents exist.** May reflect ANN/filter/candidate budget issues.
16. **Running `DISTINCT`/dedupe after ranking without checking chunk cardinality.** Can shrink topK documents.
17. **Embedding queries with a new model against an old index.** Silently degrades results.
18. **Storing `sourceVersion` in JSON and calling it CAS.** Races remain without server-side conditional updates.
19. **Deleting a document then replaying an old event.** Can resurrect vectors/ACLs.
20. **Treating similarity scores as answer correctness probabilities.** Requires calibration and relevance testing.
21. **Assuming metadata filters are free.** Index storage/updates and planning carry cost.
22. **Raising candidates unboundedly when recall drops.** Can break latency SLOs.
23. **Sending unauthorized content to a reranker/LLM before filtering.** Data leakage risk.
24. **Creating per-tenant collections without bounding tenant counts.** Operational and index overhead can explode.
25. **Benchmarking small corpora with wide filters and applying numbers to 0.1% tenants.** Unrepresentative workload.
26. **Ignoring timestamp/null/type semantics.** Range and expiration filters misfire.
27. **Not verifying mappings/aliases/index versions after reindexing.** Queries hit the wrong index.
28. **Leaving timeouts, K, and HTTP retries unbounded.** Triggers overload and high tail latency.

## 26. Production Checklist for Vector Similarity + Metadata Filtering

- [ ] Defined contract for embedding model ID, dimension, normalization, and version.
- [ ] Cosine/dot/L2 chosen per model and relevance benchmarks, not intuition.
- [ ] Score confirmed as similarity vs distance; sort direction and thresholds verified.
- [ ] Validation rejects wrong dimensions, zero norm for cosine, and NaN/Infinity.
- [ ] Queries and corpora never mix incompatible embedding spaces.
- [ ] Exact baseline established and ANN Recall@K evaluated under **identical filters**.
- [ ] Metadata fields typed and indexed according to actual engine capabilities.
- [ ] Equality/range/Boolean/array/OR/NOT/exists/null semantics verified for business needs.
- [ ] Tenant and ACL filters come from authenticated principals/trusted policies.
- [ ] TopK-then-postfilter not used as default for selective filters.
- [ ] For integrated filtered ANN, recall and underfill tested across selectivity levels.
- [ ] Per-hit source permission rechecks enforced when ACLs change rapidly or data is sensitive.
- [ ] Clear lifecycle and ordering for `deleted`/`published`/`sourceVersion`/`modelVersion`.
- [ ] Guards prevent stale events from overwriting or resurrecting deleted data.
- [ ] Clear caps on `K`/`topK`/candidate budget/rerank budget/thresholds.
- [ ] Stable document/chunk identities and deduplication logic on retries.
- [ ] Distinct consistency, replication, and SLOs documented for source vs vector store.
- [ ] Java gateway uses HTTPS/auth, parameter validation, timeouts, backoff/circuit breakers.
- [ ] API returns only authorized payload/projections; raw ACL text excluded from metrics/logs.
- [ ] Score/metric provenance retained to debug migrations and A/B tests.
- [ ] Monitoring tracks p95/p99, recall@K, empty/underfill, filter violations, and index/update freshness.
- [ ] Never fall back to unfiltered queries on engine errors or insufficient candidates.
- [ ] Tested for concurrency, out-of-order events, stale ACLs, reindex/cutover, and recovery.
- [ ] Store selected via an empirical capability matrix for the **exact version/configuration**.
- [ ] Strategy in place for index backups/rebuilds, multi-tenant quotas, and retention/erasure.

**Completion criteria:** When tasked with "find 10 documents close to a question, restricted to the caller's tenant and authorized groups", learners must explain **(1)** which metric fits the embeddings and why, **(2)** how cosine/dot/L2 change rankings, **(3)** whether filters run inside ANN or after topK and how that affects recall, **(4)** whether the store genuinely supports required filter operators and metadata indexes, and **(5)** how Java enforces authorization, versioning, latency bounds, and tests. Only when these conditions are proven do **vector similarity and metadata filtering** deliver search that is both useful and safe.
