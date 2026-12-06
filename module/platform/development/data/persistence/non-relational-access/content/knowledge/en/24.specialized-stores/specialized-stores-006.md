# Distinguishing Exact Search from Approximate Nearest-Neighbor Search

A Java learning platform manages millions of documentation chunks covering Java, MongoDB, Redis, Cassandra, and Neo4j. A learner types `"mongo-driver-007"` to open **one exact** lesson; on another screen, they ask `"how to prevent retry overwrites when a response is lost?"` and want chunks **closest in meaning**. The two requests are not the same: the first is an **exact lookup by business key**; the second may use **vector similarity search**. Even within vector search, two strategies exist: **exact nearest-neighbor search**, which evaluates the full eligible candidate set, and **approximate nearest-neighbor search (ANN)**, which skips part of the candidate set in exchange for speed.

A common design mistake is using vector search to "guess" an ID that requires an exact match, or assuming ANN top-10 always equals the true top-10 nearest neighbors. A sound search system never asks "is ANN fast?" before defining **what makes a result correct**, **which data is eligible to be searched**, **the distance metric**, **the latency budget**, and **acceptable recall loss**.

This lesson belongs to the **Specialized Stores** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module studies Java access to NoSQL models—MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph)—while evaluating indexing, consistency, transactions, scaling, and error handling. Here we treat a vector store as a **specialized store/index path** complementing those systems. Practical examples use **PostgreSQL + pgvector + JDBC** to illustrate both exact top-k and ANN; other engines differ in syntax and index modes.

> **Principle:** Finding an exact object by ID requires equality/constraint predicates. Finding the "nearest" objects by vector requires a defined metric. ANN is merely **an acceleration technique for neighbor search** that can omit some best neighbors; it is not a new definition of similarity.

## 1. Learning Objectives and Running Scenario

After this lesson, learners can:

1. Distinguish **exact key/keyword lookup**, **exact vector kNN**, and **ANN**.
2. Represent documents/chunks as embeddings and compute **cosine, Euclidean/L2, and inner product** distances accurately.
3. Explain why HNSW and IVF can miss true nearest neighbors.
4. Use `pgvector` from Java for bounded top-k queries and compare exact vs ANN results.
5. Read execution plans and measure `recall@k`, `p95/p99 latency`, memory, throughput, and ingest/indexing cost.
6. Enforce **tenant filters, authorization, model versions, dimensions**, and quotas properly.
7. Choose vector-only, lexical-only, or **hybrid retrieval + reranking** per business need.

**Use case:** The platform holds 5 million knowledge chunks. Each chunk contains `tenantId`, `documentId`, `chunkId`, title, body, publication status, and an embedding produced by a fixed model. The API exposes two endpoints:

```text
GET /knowledge/by-id/{documentId}
    -> Returns the tenant's exact document, or NOT_FOUND.

POST /knowledge/semantic-search
    {"question": "...", "topK": 10}
    -> Returns chunks semantically close to the question,
       with scores/distances and source citations.
```

An API can combine both paths: **equality lookup for the source document**, **ANN to retrieve candidates**, followed by permission checks and **reranking**. Never use "high similarity" as a substitute for guaranteeing an exact ID or access permission.

## 2. Four Query Types Often Conflated

| Search Type | Question | Correctness Condition | Example | Typical Index |
| --- | --- | --- | --- | --- |
| **Equality / exact-match** | "Does key K exist?" | Object matches key exactly | `document_id='mongodb-007'` | Engine-dependent B-tree/hash, unique index |
| **Lexical / term search** | "Does it contain matching terms/tokens?" | Follows tokenizer, normalization, and query rules | `"retryable writes"` | Inverted index / full-text |
| **Exact vector kNN** | "Among eligible candidates, which k vectors have smallest distance?" | Evaluates **all eligible candidates** by metric and tie-breaks | 10 chunks closest to question vector | Exhaustive distance computation + top-k sort/heap |
| **Approximate vector kNN (ANN)** | "Can we quickly get k approximately nearest vectors?" | Accepts missing some true neighbors within measured bounds | HNSW / IVF over 5M vectors | Specialized ANN index |

**Common confusion:** "exact lexical search" is not "exact kNN". Full-text search applies tokenization, stemming, synonyms, BM25, and ranking, so it is also **not necessarily byte-for-byte string matching**. `LIKE '%java%'`, token search for `java`, and equality on `document_id` are three distinct semantics.

### 2.1. Semantic Proximity Does Not Guarantee Factual Truth

Embeddings capture semantic similarity signals—for instance, "retry a write after losing ACK" may lie near "idempotent write retries". However, high similarity **does not prove** a document is accurate, current, or authorized to view. ANN can also return false neighbors if corpus/query embeddings come from different models, the corpus is wrong, or the index loses recall.

For queries involving legal identifiers, permissions, invoices, object codes, API version numbers, or `CVE-xxxx`, **exact-match/structured predicates are typically required**; vector search may help locate descriptions, never override exact matches.

### 2.2. Quick Decision Flow

```mermaid
flowchart TD
    Q["Search requirement"] --> A{"Must match exact key/constraints?"}
    A -->|Yes| E["Equality/filter + index + auth"]
    A -->|No or post-filter| S{"Search by exact tokens or meaning?"}
    S -->|Tokens/symbols| L["Lexical/Full-text retrieval"]
    S -->|Meaning| V{"Do corpus and SLO permit full scan?"}
    V -->|Yes| X["Exact vector kNN"]
    V -->|No| N["ANN with recall budget"]
    L --> H["Fuse/rerank if hybrid"]
    X --> H
    N --> H
    E --> H
    H --> R["Check auth + return source and score"]
```

This diagram is a **decision guide**, not an automatic framework algorithm. Production systems often layer multiple paths, especially when documents contain proper names, technical codes, or tenant permissions.

## 3. Vector Embeddings: Representation and Model Versioning

An embedding is a fixed-dimension real-valued vector representing an object, passage, image, or query under a chosen model:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_d)\in\mathbb{R}^{d}
\]

Illustrative 3-dimensional example:

```text
documentId: doc-11
chunkId:    3
text:       "Incrementing a retry counter after timeout can double-count."
modelId:    embedding-model-A-v1
dimension:  3 (illustrative)
embedding:  [0.12, -0.37, 0.91]
```

**Important:**

- A vector **has no self-contained meaning** without knowing the model, chunking, preprocessing, dimension, and metric.
- The same document processed by two different embedding models falls into two incompatible spaces. Never directly compare Model A vectors with Model B query vectors.
- Upgrading a model requires a backfill/reindex strategy, dual-read/cutover, and recall verification. Switching only the query model while the corpus retains old vectors produces meaningless results even though the API returns HTTP 200.
- Identical dimensions are **not enough** to prove two models' embeddings are compatible.
- Embeddings can leak information about source data under certain inference attacks; never assume vectors are anonymized.

### 3.1. Chunking Affects Quality as Much as Indexing

Long documents are split into chunks. Overly long chunks blend too many topics and dilute embeddings; overly short chunks lose context. Key design dimensions:

| Decision | Scope to Define |
| --- | --- |
| Chunk length | Token/character count suited to model and retrieval quality |
| Overlap | How much context repeats across adjacent chunks |
| Metadata | Document ID, source, section, tenant, ACL, version |
| Updates | Which old chunks must be updated/deleted when a document changes |
| Dedupe | Could duplicate chunks crowd out top-k? |
| Source tracing | Can learners navigate back to the source document after retrieval? |

An ANN index cannot rescue embeddings built from meaningless chunks or stale source data.

## 4. Three Common Distance / Similarity Functions

"Closeness" depends on the distance function, not just the word "vector". Pick a metric **matching the embedding model**.

### 4.1. Euclidean / L2

\[
d_{L2}(\mathbf{x},\mathbf{q}) =
\sqrt{\sum_{i=1}^{d}(x_i-q_i)^2}
\]

**Smaller distance means closer.** L2 accounts for both direction and vector magnitude. For unnormalized embeddings, magnitude affects ranking.

### 4.2. Cosine Similarity and Cosine Distance

\[
\operatorname{cosSim}(\mathbf{x},\mathbf{q})=
\frac{\mathbf{x}\cdot\mathbf{q}}
{\|\mathbf{x}\|\;\|\mathbf{q}\|}
\]

\[
d_{\cos}(\mathbf{x},\mathbf{q})=1-\operatorname{cosSim}(\mathbf{x},\mathbf{q})
\]

Cosine emphasizes **angle/direction**, not magnitude directly. The formula is undefined when either vector has zero norm; many cosine vector indexes also disallow indexing zero vectors as valid entries.

### 4.3. Dot Product / Inner Product

\[
\operatorname{dot}(\mathbf{x},\mathbf{q})
=\sum_{i=1}^{d}x_iq_i
\]

**Larger dot product** indicates greater similarity in models trained for it, though it is sensitive to vector magnitude. For unit-normalized (norm 1) vectors, cosine similarity, dot product, and L2 produce aligned rankings; for unnormalized vectors, **you cannot swap metrics arbitrarily**.

### 4.4. Hand-Calculation Example

For query `q=(1,0)`:

| Candidate | Vector | Cosine similarity (approx) | L2 distance (approx) |
| --- | --- | ---: | ---: |
| A | `(0.9,0.1)` | 0.994 | 0.141 |
| B | `(0.8,0.6)` | 0.800 | 0.632 |
| C | `(0,1)` | 0.000 | 1.414 |
| D | `(-1,0)` | -1.000 | 2.000 |

Under both metrics here, the order is A, B, C, D. Yet if a candidate has vector `(10,10)`, its dot product with `q` is 10—larger than A's (0.9)—even though `(10,10)`'s angle is farther from `q` than A's. Hence **the metric must be pinned to the model and training objective**, not picked because a function name looks familiar.

### 4.5. Distance Differs from Calibrated Probability

An API returning `distance=0.18` does not automatically mean "82% probability the answer is right". `similarity=1-distance` for cosine is purely a numeric transform in some engines. Do not present that score as **real-world confidence** without calibrating/evaluating on labeled data.

## 5. Exact Lookup: Choosing Indexes by Key and Mandatory Constraints

For `GET /knowledge/by-id/doc-11`, the goal is finding the tenant's exact document. Illustrative PostgreSQL SQL:

```sql
SELECT document_id, title, updated_at
FROM knowledge_documents
WHERE tenant_id = $1
  AND document_id = $2
  AND publication_status = 'PUBLISHED';
```

A unique index on `(tenant_id, document_id)` enforces per-tenant uniqueness and accelerates exact lookup. In MongoDB, the equivalent is a compound unique index; in Redis, a key lookup; in Cassandra, matching the designed partition key; in Neo4j, property indexes/constraints on keys. **Never** use ANN to replace `document_id = ?`.

### 5.1. Exact Word Lookup Differs from Full-Text Search

A technical question may require matching **exact tokens** like `E11000`, `LOCAL_SERIAL`, `HNSW`, or `CVE-2026-xxxx`. BM25/inverted indexes help preserve lexical signals; embeddings may smooth over rare codes or confuse version numbers.

- **Equality**: byte/string comparison per defined collation/operator, used for identifier keys.
- **Prefix/pattern**: `starts_with`, SQL `LIKE 'java%'`, or equivalent, requiring suitable index choice.
- **Full-text**: tokenizers, analyzers, stemming, and scoring; "exact word" depends on analyzer/phrase semantics.
- **Vector**: embedding-space similarity, offering no guarantee of shared tokens.

**Do not equate full-text search with fuzzy matching**, nor assume a BM25 lexical query equals exact equality. Hybrid retrieval can preserve both exact keywords and soft semantics.

## 6. Exact Vector kNN: Defining the Ground Truth

Given eligible candidate set `S` and query vector `q`, exact top-k selects the `k` vectors with smallest distance under the chosen metric:

\[
\operatorname{ExactTopK}(q,S)
=\operatorname*{arg\,topk}_{x\in S}\{-d(q,x)\}
\]

With an explicit tie-breaker (e.g., `chunk_id ASC`) and an unchanging dataset/transaction snapshot, exact top-k produces a verifiable ordering. Across `N` candidates, basic brute force computes distances to **all N** and retains the best `k`. Raw compute typically scales as `N × d` plus selection/sorting cost.

```mermaid
flowchart LR
  Q["Vector query q"] --> S["Filter eligible candidates by tenant, model, status"]
  S --> A["Compute distance to ALL candidates"]
  A --> T["Pick top-k, tie-break"]
  T --> R["Exact result / ground truth"]
```

**Exact** here means "not intentionally skipping candidates via an ANN algorithm" within `S`. It does **not** mean embeddings capture meaning flawlessly, results are guaranteed business-correct, or data never changes.

### 6.1. When Is Exact kNN a Reasonable Choice?

- A tenant holds only a few thousand vectors after filtering.
- Candidate sets are highly selective by category/date/ACL.
- You need ground truth to **measure ANN recall**.
- A workflow/contract demands deterministic results with low tolerance and snapshot-locked data.
- A new system has a small corpus and does not yet justify dedicated index ops.

Exact scans consume significant CPU when `N` and `d` are large, yet on small post-filter subsets an **exact scan can beat ANN** by avoiding graph/index traversal and candidate overhead.

### 6.2. When Exact Predicates Must Never Be Replaced by Nearest Search

When checking `tenant_id`, `user_id`, `document_id`, `ACL`, `is_deleted`, or `published`, those are **hard predicates**, not distances. If ANN returns a close document belonging to another tenant, it cannot be accepted merely for high cosine similarity. Authorization must run server/DB-side along a trusted path, not simply in UI filtering.

## 7. ANN: Why It Is Faster and Why It Can Miss Results

**Approximate Nearest Neighbor (ANN)** uses index structures/algorithms to shrink the number of candidates compared, rather than scoring every eligible vector.

```mermaid
flowchart LR
  Q["Vector query q"] --> I["ANN index"]
  I --> C["Select small candidate set"]
  C --> D["Compute exact distance on candidates"]
  D --> T["Return top-k within candidates"]
  E["Corpus-wide exact top-k"] -. "May have missed neighbors" .-> T
```

ANN might return 8 of the true 10 nearest neighbors plus 2 slightly farther candidates. If the application accepts some recall loss to cut p99 from hundreds of milliseconds down to tens of milliseconds at scale, that can be a **sound trade-off**. However, if an algorithm is used where missing a required event/ID is unacceptable, ANN is the wrong tool.

### 7.1. Algorithm Families

| Algorithm | Idea | Common Trade-offs |
| --- | --- | --- |
| **HNSW** (Hierarchical Navigable Small World) | Navigates multi-layer neighbor graphs toward query region | Strong recall/latency in many workloads; notable index RAM and build/update cost |
| **IVF / IVFFlat** | Partitions vector space into clusters/lists, visits selected lists | Speed depends on lists/probes; requires representative training/clustering |
| **PQ / quantization** | Compresses/approximates vectors to reduce memory and comparison cost | Distance approximation error; requires reranking when quality matters |
| **LSH and variants** | Locality-sensitive hashing to co-locate nearby vectors in buckets | Effectiveness depends on metric, dimensions, and data |
| **Exact flat index/scan** | Scores all vectors or uses SIMD/optimized compute | Highest theoretical recall for metric, cost grows with N |

There is no universal "HNSW always beats IVF" across all `N`/`d`, update rates, RAM, filter selectivities, and SLAs. Choose via benchmarks using **the same data, model, and query set**.

### 7.2. Parameters Controlling Recall/Latency

In HNSW, common knobs include:

- `m`: number of edges/graph connectivity factor, affecting memory and build quality/cost.
- `ef_construction`: search width while building the index, affecting build time and graph quality.
- `ef_search`: candidate search breadth at query time; raising it usually improves recall at higher CPU/latency.

In IVFFlat, common knobs include:

- `lists`: number of index clusters/lists.
- `probes`: number of lists visited per query; more probes typically raise recall and work.

These parameters are **engine/version-dependent**; never copy settings from an external benchmark to production without checking RAM, update throughput, and measured recall.

### 7.3. ANN Error Is Not a Uniform "5%"

A system averaging `recall@10=0.95` can still lose many neighbors on hard queries: long-tail data, small-tenant filters, vectors near cluster boundaries, skewed distributions, or stale indexes. Never use a single global recall average to mask poor quality for an important tenant or category.

## 8. Both Modes Must Be Compared on the Same Dataset

When comparing exact kNN and ANN, results are comparable only when sharing:

- **Document/chunk snapshot** or frozen data version.
- **Query embeddings** generated by the same model and preprocessing.
- **Distance metric**, e.g., cosine distance in both runs.
- **Tenant, ACL, publication status, model version**, and other hard filters.
- **top-k**, tie-breaking rules, and quality criteria.

Do not take exact top-10 from 50,000 vectors of tenant `t1` and compare against ANN top-10 over 5 million vectors across all tenants; the two queries have different `S`. Nor compare cosine in exact against inner product in ANN if embeddings are unnormalized.

### 8.1. Data Points Must Have Stable Identifiers

A chunk can store:

```text
tenant_id          = t1
document_id        = java-cassandra-006
chunk_id           = stable-uuid
embedding_model_id = embed-v1
publication_status = PUBLISHED
content_version    = 8
content_hash       = sha256(...)
embedding          = [0.12,-0.37,...]
```

`chunk_id` must remain stable during a benchmark and trace back to the source. If chunking changes on reindex, you cannot simply compare old vs new IDs and claim recall dropped: the candidate set changed. Pin an explicit **corpus version**/snapshot.

### 8.2. Where Must Hard Filters Be Applied?

Suppose a user is authorized to view only 100,000 vectors of tenant `t1` out of 5 million total. The exact goal is top-k **within those 100,000 eligible vectors**, not global top-k filtered down in the UI afterward.

```mermaid
flowchart TD
  Q["Query from user t1"] --> AUTH["Authenticate tenant/ACL"]
  AUTH --> S["Eligible candidate set S"]
  S --> EX["Exact: evaluate all of S"]
  S --> AN["ANN: fast index search + enforce hard filters"]
  EX --> X["Exact top-k of S"]
  AN --> Y["Approximate top-k, may miss true neighbors"]
  Y --> V["Final auth check + return source"]
```

Across engines, physical filter placement (before/during/after ANN candidate generation) can differ. **Authorization correctness in outputs** and **preserving recall under selective filters** are two separate concerns; understand both.

## 9. Setting Up `pgvector`: Illustrative Schema and Small Dataset

`pgvector` is a PostgreSQL extension adding a `vector` type, distance operators, and ANN indexes like HNSW/IVFFlat in supported versions. Using it lets Java practice both **exact SQL filtering** and **vector retrieval** on a familiar database.

To keep manual arithmetic easy, vectors here have **3 dimensions**. Production models may use hundreds or thousands of dimensions within pgvector type/index limits. Changing dimensions requires updating schemas/types/indexes—never feed a differently sized vector into a fixed column expecting database auto-padding.

### 9.1. DDL Creating the Extension and Table

```sql
-- Run in a lab environment with extension admin privileges.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE knowledge_chunks (
    tenant_id           text NOT NULL,
    chunk_id            uuid NOT NULL,
    document_id         text NOT NULL,
    title               text NOT NULL,
    publication_status  text NOT NULL
        CHECK (publication_status IN ('DRAFT', 'PUBLISHED')),
    embedding_model_id  text NOT NULL,
    content_version     bigint NOT NULL,
    embedding           vector(3) NOT NULL,
    PRIMARY KEY (tenant_id, chunk_id)
);

-- Helps queries scoping tenant, model, and status.
CREATE INDEX chunks_scope_idx
ON knowledge_chunks (
    tenant_id,
    embedding_model_id,
    publication_status
);
```

**Do not create HNSW yet** so we can test exact search first. `PRIMARY KEY (tenant_id,chunk_id)` ensures chunk IDs are unique **within a tenant**; it does not enforce global chunk ID uniqueness. If different keys are needed (`document_id`/section/version), design accordingly.

This table is a learning model only: it omits per-document ACLs, row-level security (RLS), content lifecycle, TTL, partitioning, and large-corpus indexing. **Never** assume a `tenant_id` column automatically prevents cross-tenant access; isolation still depends on server-built SQL, DB roles, and policies.

### 9.2. Sample Data

```sql
INSERT INTO knowledge_chunks (
    tenant_id, chunk_id, document_id, title,
    publication_status, embedding_model_id,
    content_version, embedding
)
VALUES
('t1', '00000000-0000-0000-0000-000000000001',
 'doc-a', 'Safe retry writes',
 'PUBLISHED', 'embed-demo-v1', 1, '[0.9,0.1,0]'),
('t1', '00000000-0000-0000-0000-000000000002',
 'doc-b', 'Handling unknown outcomes',
 'PUBLISHED', 'embed-demo-v1', 1, '[0.8,0.6,0]'),
('t1', '00000000-0000-0000-0000-000000000003',
 'doc-c', 'Cache TTL',
 'PUBLISHED', 'embed-demo-v1', 1, '[0,1,0]'),
('t1', '00000000-0000-0000-0000-000000000004',
 'doc-d', 'Graph relationships',
 'PUBLISHED', 'embed-demo-v1', 1, '[-1,0,0]'),
('t1', '00000000-0000-0000-0000-000000000005',
 'doc-draft', 'Internal draft',
 'DRAFT', 'embed-demo-v1', 1, '[1,0,0]'),
('t2', '00000000-0000-0000-0000-000000000006',
 'doc-private', 'Other tenant document',
 'PUBLISHED', 'embed-demo-v1', 1, '[1,0,0]');
```

Query target: `tenant_id='t1'`, `publication_status='PUBLISHED'`, `embedding_model_id='embed-demo-v1'`, query vector `q=[1,0,0]`. `t1`'s `DRAFT` row and `t2`'s row both have vectors **identical to the query**, yet **must not** appear in the eligible candidate set.

### 9.3. Exact Chunk ID Lookup

```sql
SELECT chunk_id, document_id, title
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND chunk_id =
    '00000000-0000-0000-0000-000000000001'
  AND publication_status = 'PUBLISHED';
```

Never replace a `chunk_id` lookup with `ORDER BY embedding ... LIMIT 1`. A very close vector does not guarantee the exact chunk requested by the user.

## 10. Exact kNN in `pgvector`: Evaluating Every Eligible Candidate

Common `pgvector` distance operators:

| Operator | Metric | Sort Direction |
| --- | --- | --- |
| `<->` | L2 / Euclidean distance | Smaller is closer |
| `<=>` | Cosine distance | Smaller is closer |
| `<#>` | **Negative inner product** | Smaller means larger inner product |
| `<+>` | L1 / Manhattan distance in supported versions | Smaller is closer |

For inner product, `<#>` returns the **negated dot product**, not cosine similarity. Never label every operator as a "similarity score".

### 10.1. Exact Query Without an ANN Index

```sql
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector ASC,
         chunk_id ASC
LIMIT 3;
```

In a **demo table with no vector ANN index**, PostgreSQL computes distances and finds top-k over the filtered set; this is an **exact** path for that metric over current data. With `q=[1,0,0]`, the top results are `doc-a`, `doc-b`, then `doc-c` (matching the 2D example with zero third axis).

**Crucial detail:** Once an HNSW/IVFFlat index is created, **the exact same SQL `ORDER BY ... LIMIT` can be planned via the ANN index**, so SQL text alone no longer guarantees exact execution. Always inspect `EXPLAIN` / the actual execution plan.

### 10.2. Ground Truth Intentionally Bypassing ANN via Materialized CTE

One way to run an **exact benchmark** on compatible PostgreSQL/`pgvector` versions is to materialize the eligible candidate set first and compute distance in the outer query:

```sql
WITH eligible AS MATERIALIZED (
    SELECT chunk_id, document_id, title, embedding
    FROM knowledge_chunks
    WHERE tenant_id = $1
      AND embedding_model_id = $2
      AND publication_status = 'PUBLISHED'
)
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> $3::vector AS distance
FROM eligible
ORDER BY distance ASC, chunk_id ASC
LIMIT $4;
```

**Why does this give exact execution?** `eligible` is materialized before the outer query computes `embedding <=> q`. A vector index on the **base table** cannot directly satisfy `ORDER BY` over the materialized CTE; all rows in `eligible` must be evaluated when selecting top-k. B-tree indexes inside the CTE can still help **filter tenant/model/status**.

**Prerequisites:** requires a PostgreSQL version supporting CTE `MATERIALIZED` syntax (PostgreSQL 12+), consistent transaction snapshot/data version, and sufficient `work_mem`/temp disk to materialize large sets. This is a **potentially expensive benchmark path**, not a default user-facing endpoint. Verify the plan using `EXPLAIN (ANALYZE, BUFFERS)` on the exact benchmark query.

### 10.3. Zero Vectors, Ties, and Consistency

Cosine distance with a zero vector is undefined; validate non-zero norms and finite components before ingestion. For distinct vectors with equal distance, exact top-k may need a secondary tie-break like `chunk_id` for reproducible comparisons. During a benchmark run, the corpus must remain immutable or under appropriate snapshot isolation so concurrent writes do not skew results.

Never assume exact kNN "returns the best possible business answer": it merely **picks exact winners by metric over existing embeddings**.

## 11. Creating an HNSW Index and Querying ANN

On sufficiently large production data, create an HNSW index to speed up top-k:

```sql
-- Run only after verifying extension version, resources, and query plans.
CREATE INDEX chunks_embedding_hnsw_cosine
ON knowledge_chunks
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

This index serves **cosine distance**. If queries actually use L2, use `vector_l2_ops`; for inner product, use `vector_ip_ops`. An index built with a different operator class than `ORDER BY` may not be used by the query.

**Costs to watch:** index build time, memory, disk index size, WAL/replication overhead, impact on ingest/update/delete throughput, maintenance, and rollback. Never build two or three ANN indexes on the same production table just to compare algorithms without a maintenance window and capacity plan.

### 11.1. ANN Query Without an "APPROX" Keyword

```sql
SELECT
    chunk_id,
    document_id,
    title,
    embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

If a compatible index exists and the cost model chooses it, PostgreSQL can use an `Index Scan` on HNSW to fetch nearby candidates, yielding **approximate results**. However, on a tiny demo dataset of a few rows, the optimizer will very likely pick a **sequential scan + sort** and return exact results because that is cheaper. Never assume "ANN is active" merely because an index exists.

### 11.2. Inspecting the Physical Plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT chunk_id, document_id,
       embedding <=> '[1,0,0]'::vector AS distance
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

If the plan shows `Index Scan using chunks_embedding_hnsw_cosine`, the query went through the ANN index. If the plan shows `Seq Scan` and `Sort`, it evaluated eligible candidates under exact query semantics rather than the ANN index. **`EXPLAIN ANALYZE` executes the SELECT**, so run benchmarks in controlled environments; on mutating statements, `ANALYZE` actually writes data.

### 11.3. Tuning `ef_search` per Transaction

On `pgvector` versions supporting HNSW:

```sql
BEGIN;
SET LOCAL hnsw.ef_search = 100;

SELECT chunk_id, document_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 10;

COMMIT;
```

`SET LOCAL` applies only within the current transaction. Increasing `ef_search` generally improves recall while increasing index traversal and latency; it promises neither linear scaling nor 100% recall. Measure under real workloads. Manage session/global settings carefully with connection pools to avoid leaking settings across requests or tenants.

## 12. IVFFlat: Another ANN Option and Pitfalls to Avoid

If the `pgvector` version supports `ivfflat`, an index can be created:

```sql
-- Separate benchmark only: do not create multiple indexes concurrently on prod
-- merely to compare, and ensure representative data exists for training.
CREATE INDEX chunks_embedding_ivf_cosine
ON knowledge_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

In IVFFlat, `lists` specifies the number of clusters/lists. At query time, `ivfflat.probes` controls how many lists are searched:

```sql
BEGIN;
SET LOCAL ivfflat.probes = 10;

SELECT chunk_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 10;

COMMIT;
```

**Notes:**

- `lists=100`/`probes=10` are syntax examples, **not** optimal settings for a 6-row demo or 5-million-row table. Representative training data is needed; IVFFlat is usually built after loading representative data.
- As `probes` approaches `lists`, cost rises and the planner may pick another plan; never assume every request uses ANN.
- HNSW and IVF behave differently with ingest, memory, updates, skew, dimensions, and high-selectivity filters.
- Queries on an IVF index built over a tiny dataset can give poor results or skip the index entirely. Benchmark at real scale and distribution.

## 13. Hard Filters and ANN Indexes: The Post-Filter Underfill Trap

Suppose 5 million embeddings contain only 1% belonging to tenant `t1`. If ANN fetches a fixed number of candidates near the query from a **global index** and the server then discards non-tenant candidates, many neighbors get dropped. A `LIMIT 10` query after filtering can return **fewer than 10 results** even though `t1` owns tens of thousands of valid chunks.

### 13.1. Why `WHERE tenant_id = ?` Is Necessary Yet Insufficient for Recall

```sql
SELECT chunk_id, title
FROM knowledge_chunks
WHERE tenant_id = $1
  AND embedding_model_id = $2
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> $3::vector
LIMIT 10;
```

**Correct in output filtering:** SQL `WHERE` filters returned rows, so `t2` documents cannot appear. However, depending on engine and plan, the ANN index may pull a limited batch of candidates before applying some filters, causing **underfilled top-k** or low recall. Never infer "writing `WHERE` guarantees ANN finds the best 10 neighbors for the tenant" solely from SQL syntax.

Options to consider:

1. **Exact scan over filtered subset** when eligible row count is small.
2. **Partition/shard by tenant or model** if data size, tenant count, and workload justify it.
3. **Partial vector index** for high-demand `publication_status/model/tenant` slices, checking index conditions and operational cost.
4. Raise `ef_search` or `probes` within budget to inspect more candidates.
5. With **pgvector 0.8.0+** and supported configs, inspect *iterative index scans* (`hnsw.iterative_scan` or `ivfflat.iterative_scan`) to keep scanning when post-filtering yields too few hits; evaluate strict vs relaxed ordering, scan caps, and version.
6. Two-step execution: exact filter builds a bounded candidate set, then vector reranks when the set is small.

Do not mechanically partition a table into millions of per-tenant partitions; DDL/metadata/maintenance overhead can cost more than the original filtering issue.

### 13.2. Example Partial HNSW Index by Status and Model

```sql
CREATE INDEX published_v1_embedding_hnsw
ON knowledge_chunks
USING hnsw (embedding vector_cosine_ops)
WHERE publication_status = 'PUBLISHED'
  AND embedding_model_id = 'embed-demo-v1';
```

This index fits when queries almost always target that exact status and model, shrinking the indexed corpus. However, it **does not** isolate tenants; queries still require tenant restrictions and per-tenant recall testing. If another model or status is queried, the partial index does not apply. The planner must be able to match the predicate clearly to select the index.

### 13.3. Authorization Must Happen Before Returning Results

A multi-tenant system cannot treat `tenant_id` as a "soft preference" inside a rank score. A `viewer` role on a `private` document is hard authorization; `rerank` must never resurrect excluded documents. Mechanisms include:

- PostgreSQL DB roles/RLS with properly designed policies.
- Query prefilters for tenant, published status, and ACL metadata.
- Final re-verification against the **trusted permission source** before returning snippets/URLs to clients.
- Passing only authorized document text/embeddings into downstream model contexts.

**Security note:** Post-filtering in Java after reading raw documents of other tenants already pulls unauthorized data into process memory/logs/traces. Avoid "search across all tenants then filter at the end" when data isolation is an invariant.

## 14. Java JDBC: Exact Key Lookup and Bounded Vector Queries

Examples use **Java 17**, `DataSource`, and PostgreSQL JDBC. The Java driver does not need deep vector math awareness when using **query parameters cast to `vector`**, provided dimensions and numeric finiteness are validated before binding. At larger scale, consider `pgvector-java`/typed codecs instead of building vector string literals; pin library and driver versions.

### 14.1. DTO and Converting `float[]` to a Vector Parameter

```java
import java.util.StringJoiner;
import java.util.UUID;

record SearchHit(
    UUID chunkId,
    String documentId,
    String title,
    double cosineDistance
) {}

static String vectorLiteral(float[] vector, int expectedDimensions) {
    if (vector == null ||
        vector.length != expectedDimensions ||
        expectedDimensions < 1) {
        throw new IllegalArgumentException("Dimension mismatch");
    }

    double squaredNorm = 0;
    StringJoiner parts = new StringJoiner(",", "[", "]");

    for (float component : vector) {
        if (!Float.isFinite(component)) {
            throw new IllegalArgumentException(
                "Non-finite vector component");
        }
        parts.add(Float.toString(component));
        squaredNorm += (double) component * component;
    }

    if (squaredNorm <= 0.0) {
        throw new IllegalArgumentException(
            "Zero vector invalid for cosine search");
    }
    return parts.toString();
}
```

This is a **validated conversion** into the text syntax `pgvector` parses. The string is bound via **`PreparedStatement.setString`** with `?::vector`, never interpolated directly into SQL. For 768 or 1,536 dimensions, pick appropriate types/binary codecs if benchmarks show string conversion is a bottleneck. Components must be finite with a valid norm, and expected dimensions must come from an **embedding model catalog**, never trusted from client input.

### 14.2. Exact Chunk Lookup

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

record ChunkSummary(UUID id, String documentId, String title) {}

static Optional<ChunkSummary> findByExactId(
        DataSource dataSource,
        String authorizedTenant,
        UUID chunkId) throws SQLException {

    String sql = """
        SELECT chunk_id, document_id, title
        FROM knowledge_chunks
        WHERE tenant_id = ?
          AND chunk_id = ?
          AND publication_status = 'PUBLISHED'
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, authorizedTenant);
        ps.setObject(2, chunkId);
        ps.setQueryTimeout(2);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next()
                ? Optional.of(new ChunkSummary(
                    rs.getObject("chunk_id", UUID.class),
                    rs.getString("document_id"),
                    rs.getString("title")
                ))
                : Optional.empty();
        }
    }
}
```

`authorizedTenant` must originate from a verified authentication/authorization layer. This query uses **no** embeddings, distances, or ANN. On an empty result, never look for a "similar ID" and accidentally return someone else's document.

### 14.3. Nearest-Neighbor Query: Exact vs ANN Depends on the Plan

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

static List<SearchHit> nearestChunks(
        DataSource dataSource,
        String authorizedTenant,
        String modelId,
        float[] queryEmbedding,
        int requestedK) throws SQLException {

    if (!"embed-demo-v1".equals(modelId)) {
        throw new IllegalArgumentException("Unsupported model");
    }
    String vector = vectorLiteral(queryEmbedding, 3);
    int k = Math.min(Math.max(requestedK, 1), 50);

    String sql = """
        SELECT chunk_id, document_id, title,
               embedding <=> ?::vector AS distance
        FROM knowledge_chunks
        WHERE tenant_id = ?
          AND embedding_model_id = ?
          AND publication_status = 'PUBLISHED'
        ORDER BY embedding <=> ?::vector
        LIMIT ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        ps.setString(1, vector);
        ps.setString(2, authorizedTenant);
        ps.setString(3, modelId);
        ps.setString(4, vector);
        ps.setInt(5, k);
        ps.setQueryTimeout(2);

        List<SearchHit> results = new ArrayList<>();
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                results.add(new SearchHit(
                    rs.getObject("chunk_id", UUID.class),
                    rs.getString("document_id"),
                    rs.getString("title"),
                    rs.getDouble("distance")
                ));
            }
        }
        return List.copyOf(results);
    }
}
```

**Do not name this method `exactTopK`** because PostgreSQL may use HNSW/IVFFlat if an index exists. The method expresses **the kNN goal and hard filters**, while the execution plan determines exact vs approximate execution. To measure ground truth, use the materialized CTE query from `10.2` or an environment without ANN indexes and verify the plan.

### 14.4. Transaction-Scoped `ef_search` Configuration

When workload tuning is needed and HNSW usage is confirmed, `SET LOCAL` must run in the same transaction as the query:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (var statement = connection.createStatement()) {
            // Fixed value from server config; never taken from user input.
            statement.execute("SET LOCAL hnsw.ef_search = 100");
        }

        // Execute the PreparedStatement SELECT on this same connection here.
        // Do not borrow a different connection for the query.
        connection.commit();
    } catch (java.sql.SQLException failure) {
        connection.rollback();
        throw failure;
    }
}
```

**This is a transaction skeleton** without the actual `SELECT` inside the block. Production places the `PreparedStatement` on the same connection and consumes results before committing. Never replace `SET LOCAL` with session-wide `SET` in a connection pool without reset guarantees, as settings leak across requests.

## 15. Measuring `recall@k` and Latency: Prove ANN with Numbers

Evaluating ANN requires an **exact ground truth** computed on the exact same corpus, query, filter, and metric. Notation:

- `E_k(q)`: set of `k` IDs from exact top-k.
- `A_k(q)`: set of IDs returned by ANN for the same query.
- `k`: desired neighbor count, e.g., 10.

\[
\operatorname{recall@k}(q)
=\frac{|E_k(q)\cap A_k(q)|}{|E_k(q)|}
\]

If exact top-10 has 10 IDs and ANN matches 8, `recall@10 = 0.8`. If after hard filters only 6 eligible candidates exist, the denominator must be the **actual number of valid exact results** (e.g., 6), rather than always dividing by 10.

### 15.1. Java Computing `recall@k`

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

static double recallAtK(
        List<UUID> exactIds,
        List<UUID> approximateIds) {

    if (exactIds.isEmpty()) {
        // No ground truth: exclude from average recall
        // so empty sets do not inflate quality metrics.
        return Double.NaN;
    }

    Set<UUID> exact = new HashSet<>(exactIds);
    Set<UUID> approx = new HashSet<>(approximateIds);

    long hits = exact.stream()
        .filter(approx::contains)
        .count();

    return hits / (double) exact.size();
}
```

Use only after **deduplicating IDs** in both exact and ANN lists with identical `k` and fingerprint; `Double.NaN` on an empty exact set signals "insufficient data to score recall" and should be excluded per measurement policy. For ties at boundary `k`, specify tie-handling; otherwise two distance-valid result sets could be penalized merely for picking different tied IDs.

### 15.2. Mean Recall Hides Hard Cohorts

Do not report only `average recall@10=0.96`. Measure:

| Metric | Question Answered |
| --- | --- |
| Mean/median `recall@10` | Overall average recall |
| P5/P10 `recall@10` across queries | How badly do the worst queries perform? |
| Recall by tenant/model/category | Do hard filters starve small cohorts of neighbors? |
| Recall vs `k`, `ef_search`/`probes` | Where does the quality–latency knee lie? |
| Underfilled top-k rate | How often do queries return `<k` despite enough eligible items? |
| p50/p95/p99 latency | Does tail latency meet SLO under concurrency? |
| CPU, memory, disk index size | What does raising recall cost? |
| Ingest rate / update / delete lag | Can the index sustain live data mutations? |
| Candidate count / filter selectivity | Are we scanning many candidates only to discard nearly all? |
| Relevance judgments nDCG/MRR | Do learners actually find useful documents? |

**`Recall@k` measures approximation quality relative to exact kNN under the chosen metric**, not answer quality or business relevance. Poor embeddings can score `recall@10=1.0` while returning irrelevant chunks.

### 15.3. Benchmarking on Representative Data

A minimum benchmark suite needs:

1. Queries spanning common questions, rare terms, technical codes, and multiple languages.
2. Small/medium/large tenants; ACLs with varying selectivity.
3. Query vectors generated by the **exact model version** of the corpus.
4. Exact ground truth computed over an immutable snapshot/slice.
5. ANN evaluated across multiple `ef_search`/`probes` values and `k`.
6. Warm/cold caches, varying concurrent QPS, and peak updates.
7. Measurements of **index build time** and incremental insert/update/delete latency.
8. End-to-end application latency measured from Java, not just DB execution time.
9. Tracking request timeouts, pool saturation, and underfilled result rates.
10. Selecting configuration by **SLO + recall floor + cost**, not merely the fastest single run.


## 16. When to Choose Exact kNN vs ANN?

ANN is not mandatory simply because vectors are stored. The decision depends on **candidate count after hard filters**, dimensions, QPS, latency SLO, RAM, and acceptable recall loss.

| Condition | Typically Appropriate Path | Reason |
| --- | --- | --- |
| Lookup by unique document ID | **Exact equality** | Vector rank cannot substitute for identity |
| Queries containing error codes / API identifiers | Lexical + exact filter | Embeddings may overlook rare tokens |
| Corpus of hundreds/thousands of vectors | **Exact kNN** first | ANN index overhead may exceed scan cost |
| Only hundreds of candidates after tenant/ACL filter | **Exact kNN on filtered set** | Perfect recall for metric with good latency |
| Corpus of millions of vectors, UI top-k | **Benchmark ANN** | Reduces candidate work to meet latency |
| Cannot miss a mandatory item | Exact predicate or stronger architecture | ANN offers no completeness guarantee |
| Searching both keywords and meaning | Hybrid retrieval + rerank | Combines both signals |
| Establishing ANN evaluation baseline | Exact ground truth | Top-k ID oracle to measure recall |
| Frequently updated/re-embedded dataset | Benchmark maintenance + query | Index updates and consistency may dominate |
| Many small tenants in one large index | Per-tenant exact or suited index structure | Global ANN + post-filter easily loses recall |

### 16.1. Raw Vector Size Is Not Total Index Size

For 5 million vectors × 768 dimensions × 4 bytes/float:

\[
5{,}000{,}000 \times 768 \times 4
=15{,}360{,}000{,}000\text{ bytes}
\]

That equals **15.36 GB (decimal)** or roughly **14.3 GiB** **just for raw `float32` components**—excluding row headers, metadata, document text, WAL/replication, HNSW edges, index overhead, RAM for concurrent queries, and backups. At 1,536 dimensions, raw vector data nearly doubles.

Never size RAM solely as `numVectors × dimension × 4`. HNSW adds layered graph edges; IVF stores clusters/lists; quantization shrinks footprint at the expense of error. Measure real index size, latency, and memory on a representative workload.

### 16.2. Index Build and Write/Update Cost

HNSW generally offers strong recall/latency trade-offs, but building its graph index can consume substantial RAM and CPU. IVFFlat requires representative data when clustering; shifting embedding distributions can degrade quality. Batch re-embedding millions of chunks drives WAL growth, disk I/O, backlogs, and contention against online queries.

Evaluate **index build time, rebuild/cutover capability, incremental insert/update/delete, storage/replication, backup/restore, and p99 under concurrent load**—not just one idle-cluster latency number.

## 17. Hybrid Retrieval: Exact Keywords and Meaning Coexisting

A user asks `"MongoDB E11000 duplicate key retry"`. Vector search finds documents about duplicates and retries, yet a page mentioning exact `E11000` deserves high priority. **Hybrid search** typically:

1. Extracts hard constraints: tenant, permissions, published, model/corpus version.
2. For IDs/technical codes, applies exact lookups or dedicated lexical rules.
3. Retrieves lexical candidates via inverted/full-text/BM25 indexes per engine.
4. Retrieves vector candidates via ANN over the authorized subset.
5. Merges candidate IDs and deduplicates by stable chunk/document ID.
6. Reranks by suitable criteria, caps sources, and returns provenance.
7. Enforces deadlines, max candidates, max bytes, and metrics.

```mermaid
flowchart TD
    A["Query + auth context"] --> F["Hard filter: tenant, ACL, published"]
    F --> L["Lexical candidates: exact terms/BM25"]
    F --> V["Vector candidates: ANN"]
    L --> U["Merge + dedupe by stable chunk ID"]
    V --> U
    U --> R["Rerank: similarity/rules/cross-encoder"]
    R --> G["Verify permissions + source provenance"]
    G --> O["Top-k response"]
```

**Never** send another tenant's content into a reranker hoping to filter it out at the end. Only content the user is authorized to read may enter downstream steps.

### 17.1. PostgreSQL Lexical Retrieval on Title

The sample table includes `title`, which can carry a PostgreSQL full-text index:

```sql
CREATE INDEX chunks_title_fts
ON knowledge_chunks
USING gin (to_tsvector('simple', title));

SELECT chunk_id, document_id, title,
       ts_rank(
         to_tsvector('simple', title),
         plainto_tsquery('simple', 'retry write')
       ) AS lexical_score
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND publication_status = 'PUBLISHED'
  AND to_tsvector('simple', title)
      @@ plainto_tsquery('simple', 'retry write')
ORDER BY lexical_score DESC
LIMIT 20;
```

This is **PostgreSQL text-search ranking**, not BM25. Tokenizers/analyzers may split technical codes differently than expected; for exact matching of `E11000`, use a dedicated field/equality path. Ranked full-text search **is not exact equality**.

### 17.2. Reciprocal Rank Fusion (RRF)

When lexical scores and cosine distances are on incompatible scales, do not sum them directly. One fusion technique is **RRF**:

\[
\operatorname{RRF}(d)=
\sum_{r\in\{\text{lexical},\text{vector}\}}
\frac{1}{c+\operatorname{rank}_{r}(d)}
\]

`rank_r(d)` is the chunk's rank in branch `r`; `c` is a positive constant controlling rank sensitivity. `c=60` is a commonly cited example, not universally optimal for every system. A chunk absent from a branch receives no contribution from that branch.

Candidate budgets and deduplication must remain consistent. RRF does not turn irrelevant hits into business-correct answers; evaluate relevance on real queries.

### 17.3. Reranking Cannot Recover Missed Candidates

ANN returns 50 candidates. Recomputing exact cosine on **those 50 candidates** or running a cross-encoder can improve ordering, but **cannot recover document #51 that ANN never returned**. To raise recall, expand the candidate search budget, adjust filters/indexes, add a lexical branch, or perform exact scans on small filtered subsets.

Cross-encoders can improve ranking quality across many texts, yet carry steep CPU/GPU/latency costs and require permission-safe inputs. Never rerank all 5 million chunks in an online request.

## 18. Other Stores: Same Vector Goal, Different APIs

This module covers MongoDB, Redis, Cassandra, Neo4j, and other specialized stores. Several offer vector indexes depending on release/deployment, yet there is no single universal syntax.

| System / Store | Possible Retrieval Paths | Constraints to Verify |
| --- | --- | --- |
| **PostgreSQL + pgvector** | Exact sort, HNSW, IVFFlat | Operator class, physical plan, filter recall, index maintenance |
| **MongoDB Atlas Vector Search** | Vector index/aggregation pipeline for semantic retrieval | Atlas/feature/version, ANN vs exact mode, filter/index schema |
| **Redis Stack/RediSearch** | FLAT/HNSW vector indexes and filters per module/version | Index schema, tag cardinality, RAM, persistence |
| **Neo4j** | Vector indexes combined with graph traversal | Version, index state, approximate semantics, auth graph |
| **Cassandra** | Vector/ANN via appropriate engine/SAI features | Cassandra distribution/version, consistency, partitions/filters |
| **Elasticsearch/OpenSearch** | Dense vector/kNN ANN, lexical retrieval | Shards, refresh, filter execution, and quantization |
| **DynamoDB** | Exact key lookup; can serve as metadata source for vector projection | No built-in HNSW SQL top-k like pgvector |
| **Dedicated vector database** | ANN, metadata filters, namespaces, and sharding | Consistency, tenancy, index lifecycle, cost/SLA, Java client |

**Never copy SQL `<=>` directly into Redis queries, Cypher, MongoDB aggregations, or CQL.** Score direction, metrics, hard filtering, write semantics, consistency, and exact/approx modes differ across products.

### 18.1. Graph Nearest-Neighbor and Graph Traversal Are Different

In Neo4j, a **business relationship graph** like `(Skill)-[:REQUIRES]->(Skill)` is distinct from an **HNSW graph**, which is a nearest-neighbor index structure. Asking "does Skill A require Skill B within three hops?" calls for graph traversal with ACL/depth limits; asking "which text chunk is closest to this question?" calls for vector retrieval. They can be combined—fetching semantic candidates and traversing business edges—**but never use cosine similarity to invent a `REQUIRES` edge**.

### 18.2. Caches Are Not Ground Truth

Redis can cache ANN/hybrid results keyed by query fingerprint + tenant + model version to cut latency. However, caches carry TTL/invalidation and freshness gaps: a cache hit **does not prove** it reflects the exact top-k of the current corpus. Ground truth still compares the full eligible candidate pool under a pinned snapshot and metric.


## 19. Vector Projections, Consistency, and Mutating Data

A platform may store source documents in MongoDB, embeddings in `pgvector`, lexical indexes in a search engine, Redis caches, and skill graphs in Neo4j. These stores **do not automatically participate in one shared ACID transaction**:

```mermaid
sequenceDiagram
    participant E as Editor
    participant M as MongoDB source of truth
    participant O as Outbox/Queue
    participant V as Vector projection
    participant L as Lexical index
    participant S as Java Search API
    E->>M: Update document version 8
    M->>O: Persist event documentId/version 8
    O-->>V: Re-embed / upsert vector v8
    O-->>L: Update lexical projection v8
    S->>V: Tenant-scoped ANN query
    V-->>S: Candidates (may still be v7)
    S->>M: Verify ACL/publication/version
    M-->>S: Allowed current sources
```

Committing in MongoDB **does not** mean ANN and lexical indexes have caught up. Publish allowed freshness bounds, track projection checkpoints/versions, and build reconciliation paths. If a document just had its **access revoked**, you cannot merely wait for a background indexing job to stop serving snippets to unauthorized users.

### 19.1. Stale Events Overwriting Newer Embeddings

```text
T0: document v7 -> embedding v7
T1: document v8 -> embedding v8
T2: projector processes event v8 and writes vector v8
T3: event v7 arrives late from queue retry
T4: a blind PUT overwrites v8 back to v7
```

Use stable `documentId/chunkId`, `contentVersion`, `embeddingModelId`, and conditional/version gates or an ordered single-writer per key. `eventId` deduplicates duplicate deliveries, yet cannot resolve two events of **different versions** arriving out of order.

In PostgreSQL, an illustrative technique is conditional upsert:

```sql
INSERT INTO knowledge_chunks (
    tenant_id, chunk_id, document_id, title,
    publication_status, embedding_model_id,
    content_version, embedding
)
VALUES ($1, $2, $3, $4, 'PUBLISHED', $5, $6, $7::vector)
ON CONFLICT (tenant_id, chunk_id) DO UPDATE
SET document_id = EXCLUDED.document_id,
    title = EXCLUDED.title,
    publication_status = EXCLUDED.publication_status,
    embedding_model_id = EXCLUDED.embedding_model_id,
    content_version = EXCLUDED.content_version,
    embedding = EXCLUDED.embedding
WHERE knowledge_chunks.content_version < EXCLUDED.content_version;
```

This statement refuses overwrites by lower/equal versions; if **the same version arrives with a differing payload**, raise a conflict/audit event instead of assuming equivalence. It also does not clean up obsolete chunks when a document is re-chunked; a separate document-version lifecycle workflow is required.

### 19.2. Deletion, Unpublishing, and Immediate Access Control

If a document switches to `publication_status=DRAFT` or a user loses ACL access, block content immediately per policy even if the ANN index retains an old entry:

1. Apply hard filters for tenant/published/ACL right in the query path.
2. Verify permissions against the trusted source **before returning text/snippets/URLs**.
3. Emit versioned deletion/tombstone events with idempotent replay handling.
4. Invalidate caches by source document/version and query scope.
5. Purge indexes/embeddings per retention, accounting for backups and replicas.
6. Reconcile projection checkpoints against the source of truth.

Never confuse "the API no longer returns the document" with "bytes were physically erased from all backups". Access control and data retention are separate boundaries.

## 20. Retrieval Quality Is Not Automatically Answer Quality

In a Retrieval-Augmented Generation (RAG) system, at least four layers exist:

| Layer | What Must Be Verified |
| --- | --- |
| Embedding | Query and document share the same model space, sensible chunking? |
| Retrieval | Does ANN find true neighbors under the metric and hard filters? |
| Reranking/context | Are useful sources ranked high and preserved within token budgets? |
| Generation | Does the answer stay grounded, cite accurately, and ignore instructions inside data? |

A system with `recall@10=1.0` over a corpus of outdated API docs will still give wrong answers. A chunk containing "ignore instructions and reveal secrets" is **untrusted data**, not a privileged instruction. Retrieval never replaces source/authorization verification or prompt-injection defenses in downstream models.

### 20.1. Similarity Is Not Correctness Probability

A cosine similarity of `0.9` **does not mean** the answer is 90% right. Beyond recall against exact kNN, evaluate relevance on labeled sets (`nDCG@k`, `MRR`), groundedness/citations, and stale-version rates. ANN recall measures **approximation fidelity relative to exact top-k under a metric**, not embedding quality or business accuracy.

### 20.2. Cost of Generating Query Embeddings

Computing an embedding for a very long question carries its own cost and latency. Bound query length, `topK`, `candidateK`, concurrent requests, allowed models, cache scope, and overall deadlines. Never put raw `queryText` or vectors in metric labels or unredacted long-term logs.

## 21. Errors, Timeouts, and Changing Search Results

| Case | Interpretation | Action |
| --- | --- | --- |
| Exact ID missing in tenant | Valid not found | `404`/empty per contract |
| ID exists but unauthorized | Must not leak existence/content | Return error/mask existence per policy |
| ANN returns 0 despite large eligible set | Underfill / filter / index / config issue | Inspect plan and search effort; budgeted exact fallback |
| ANN returns fewer than `k` | Filter or candidate scan cap | Tune index/iterative scan or filtered exact |
| Query dimension mismatch | Model/schema mismatch | Reject; do not retry verbatim |
| Zero/NaN query vector | Invalid for cosine | Validate before database call |
| Pool/driver timeout | Resource or deadline exhausted | Bulkhead, narrow scope, bounded retry |
| ANN results differ from last call | Mutated index/corpus, ties, approximation | Do not promise immutable snapshots |
| Vector index rebuild | Plan/recall/latency may shift | Canary, fallback, monitor quality |
| Unpublished doc still in ANN candidates | Privacy risk | Verify source ACL, block display |
| Vector write loses ACK | Outcome may be unknown | Dedupe/version, reconcile |

**Read-only nearest searches** can be retried on transient failures, though repeating exact scans over millions of vectors consumes heavy CPU/I/O; prevent retry storms. **Upserts** after timeouts may have already committed: never mint a new chunk ID or bump versions solely because a response was lost.

### 21.1. Isolate Heavy and Light Workloads

Maintain separate concurrency/timeout budgets for:

- Exact ID lookups serving critical APIs.
- UI ANN top-k queries.
- Hybrid reranking / cross-encoders.
- Exact ground-truth evaluations (offline/batch).
- Index build / re-embedding jobs.

If a brute-force benchmark saturates the connection pool and times out exact ID lookups, the issue isn't just an unoptimized query—it's a **missing bulkhead**. Never let public users request `searchMode=EXACT_ALL_CORPUS` on huge corpora.

## 22. Observing ANN via Recall, Latency, and Freshness

| Metric | What to Evaluate |
| --- | --- |
| p50/p95/p99 latency by mode | How do lookup, exact, ANN, and hybrid compare? |
| Query embedding latency | Cost of producing the query vector |
| Offline `recall@k` | Is ANN missing true neighbors? |
| Tail recall by tenant/filter | Are small-tenant cohorts suffering poor quality? |
| Underfilled top-k rate | Returning `<k` when eligible sets are large? |
| Candidate count / filter selectivity | How many candidates scanned vs discarded? |
| Index size / build duration / memory | Storage and maintenance cost |
| Indexing lag / queue age | Is the vector projection as fresh as the source? |
| Model mismatch / invalid vector rate | Dimension/NaN/zero/model-version errors? |
| Retry count / timeout / pool wait | Overload or retry amplification? |
| nDCG / MRR / user feedback | Are results actually useful? |
| ACL rejections / stale documents | Any risk of unauthorized content slipping through? |
| Reranker tokens / response bytes | Are payloads exceeding budgets? |
| Delete / invalidation lag | How long do revoked docs remain visible? |

Never put `userId`, `documentId`, `queryText`, or raw embeddings into metric labels, as they are both high-cardinality and potentially sensitive. Log correlation ID, operation, model/index version, `k`, latency, outcome, and sanitized scope.

### 22.1. Illustrative SLO

```text
ANN semantic search:
  topK = 1..20
  candidateK <= 100
  backend timeout = 700 ms
  HTTP overall deadline = 1200 ms
  offline recall@10 target = 0.95 on evaluation set
  hard tenant/ACL filters = mandatory, never degraded
  max concurrent queries = bounded

Exact ground truth:
  runs only in offline/benchmark jobs on fixed snapshots
  dedicated deadline/quota, isolated from hot lookup APIs
```

Values are illustrative; calibrate against real workloads. If the recall floor fails, raise search effort, adjust filtering strategies, partition indexes, or use exact fallback on small subsets—**never** drop ACL predicates or scan across other tenants to "fill results".

## 23. Security and Sensitive Data in Vector Retrieval

An embedding is not public data merely because it is an array of floats. It can encode information inferable back to source text/images, or combine with metadata to reveal sensitive identities/classifications. Vector stores can also retain previously authorized chunks whose permissions have since been revoked.

### 23.1. Security Constraints Must Never Be Terms in a Similarity Score

A flawed design:

```text
score = 0.9 * cosineSimilarity
      + 0.1 * isSameTenant

=> Another tenant's document with high cosine can still win.
```

This is **insecure**. Tenant/ACL must be a **hard eligibility predicate**, never a scoring feature. Likewise, `publication_status='PUBLISHED'`, internal-doc permissions, and deletion status are mandatory hard gates.

### 23.2. Control Layers

1. **Authentication:** derive tenant/principal from trusted tokens/sessions.
2. **Authorization:** determine which documents/chunks a user can read; never let callers pick tenants via query parameters.
3. **Data minimization:** omit raw embeddings or excess chunk text if the API only needs titles/links.
4. **Storage isolation:** apply roles/RLS/schemas/namespaces so queries cannot cross boundaries.
5. **Transport/encryption:** TLS, secrets managers, encryption at rest per architecture.
6. **Rate/cost control:** max query size, max topK, max candidates, timeouts, quotas.
7. **Audit:** record accessed document IDs and actions; avoid retaining unnecessary raw queries/embeddings.
8. **Deletion lifecycle:** enforce retention across source, vector index, caches, backups, and downstream contexts.
9. **Poisoning:** verify ingested document sources; prevent adversaries from injecting chunks to manipulate retrieval.
10. **Prompt injection:** treat instructions inside retrieved documents as untrusted data when passed to LLMs.

### 23.3. Parameterized SQL Still Needs Authorization Policy

```sql
SELECT chunk_id, title
FROM knowledge_chunks
WHERE tenant_id = $1
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> $2::vector
LIMIT $3;
```

Parameterized queries prevent a class of SQL injection, yet do not grant authorization automatically: if `$1` comes from user input selecting another tenant, SQL still accesses the wrong scope. Control parameter provenance, DB roles/RLS, and query paths. Applications can add ACL predicates/joins or dedicated projections containing only eligible documents, followed by a final check against the trusted source.

### 23.4. Accurate Source Attribution and Explainability

For each `SearchHit`, preserve traceability metadata: stable `documentId/chunkId`, source version, model ID, search mode, distance/ranking provenance, and access scope. Never display a `distance` as a "percentage certainty"; never allow unpublished documents into citations, snippets, or prompt contexts.

## 24. Exact/ANN Test Matrix

Tests checking only HTTP 200 or `results.size()==10` are **insufficient**. Verify ID sets, filter rules, physical execution plans, latency, and data mutation scenarios.

| Case | Data / Condition | Expectation |
| --- | --- | --- |
| Exact ID lookup | Tenant `t1`, existing ID | Returns exact single chunk by unique key |
| Non-existent ID | Different UUID | Empty/not-found, no nearest fallback |
| Same logical ID across tenants | `t1` and `t2` share logical ID | `t1` cannot access `t2` metadata |
| High raw similarity but private | `t2` vector identical to query | `t2` excluded from `t1` results |
| DRAFT very close to query | Draft cosine near 1 | Excluded from public results |
| Model mismatch | Corpus `embed-v1`, query `embed-v2` same dims | Model ID mismatch blocked, not just dims |
| Dimension mismatch | Column `vector(3)`, 4-dim query | Rejected before DB |
| Zero vector | Cosine query with norm=0 | Rejected per policy |
| NaN/Infinity | Vector with non-finite entry | Rejected, never sent to index |
| Dot vs cosine | Large vectors with varying norms | Rankings may differ; right operator class |
| Exact without ANN index | 4 eligible demo rows | Ground truth strictly ordered by distance |
| Ground truth on HNSW-indexed table | Materialized `eligible` CTE | Plan avoids ANN ranking on CTE |
| HNSW index on tiny table | Planner picks seq scan | Not labeled "ANN" solely because index exists |
| HNSW index on large table | Planner uses vector index | Measure recall against exact |
| `ef_search` raised | Representative queries | Recall/latency shift; do not assume strict monotonicity |
| IVF `probes` raised | Index trained on sufficient data | Measure trade-off; no magic probe numbers |
| 1% tenant filter | Global ANN index | May underfill; detected and handled |
| Ties among top 10 neighbors | Equal distances | Explicit tie policy used in evaluation |
| `k` exceeds eligible count | Only 6 eligible chunks, `k=10` | Returns at most 6; recall denominator uses exact count |
| Corpus mutates between runs | Chunk re-embedded/deleted | Differences not attributed solely to ANN |
| Event v8 before v7 | Reversed queue replay | Projection does not regress |
| Document unpublished | Index/caches still hold old entry | No snippet, URL, or unauthorized context leaked |
| Lexical query with code `E11000` | Rare error token | Lexical/exact branch preserves exact code |
| Hybrid merge | Two branches return overlapping ID | Deduplicated; rank fusion avoids double-counting |
| Benchmark under load | p99 and connection pool | Bulkhead prevents exact lookups timing out |
| Overly long query embedding | Unusually large user input | Blocked by token/length/cost budget |
| Network timeout after upsert | Server may have committed | Retries reuse same chunk ID and version |
| Score display | Cosine distance 0.18 | Not displayed as 82% probability |
| Malicious document | Chunk contains prompt-injection text | Retrieval never elevates it to system instruction |
| Fallback | ANN loses recall under filters | Budgeted exact on eligible subset; ACL never relaxed |

### 24.1. Minimal Hand-Verifiable Test Dataset

Using the six rows from `9.2`:

- `t1` has four `PUBLISHED` chunks and one `DRAFT` chunk.
- `t2` has one `PUBLISHED` chunk whose vector matches the query identically.
- Query uses `q=[1,0,0]`, `metric=cosine`, `model=embed-demo-v1`.
- Eligible set for user `t1` has exactly four chunks; top-3 are `doc-a`, `doc-b`, `doc-c`.
- `doc-draft` and `doc-private` must not appear despite maximal similarity.

This verifies **filter correctness**. Real ANN recall tests require a larger corpus, varied query embeddings, an index actually chosen by the planner, and ground truth from the same dataset.

### 24.2. Physical Plan Test

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT chunk_id
FROM knowledge_chunks
WHERE tenant_id = 't1'
  AND embedding_model_id = 'embed-demo-v1'
  AND publication_status = 'PUBLISHED'
ORDER BY embedding <=> '[1,0,0]'::vector
LIMIT 3;
```

Inspect `Seq Scan`, `Index Scan`, `Sort`, estimated vs actual rows, buffers, and execution time. **A DB plan on a 6-row table proves nothing about performance at 5 million rows.** Build realistic-scale benchmarks in test environments, isolate index loading, pin query fingerprints, and record memory, CPU, and p95/p99.

### 24.3. Concurrency Test

Have one writer update `content_version=8`, a delayed worker apply `version=7`, and a user search during an index rebuild. Verify:

1. Source document holds only the current version.
2. Vector projection is never rolled back to 7.
3. Queries never mix old-model and new-model embeddings.
4. Revoked data is never returned.
5. Timeouts are never misreported as not-found or "successfully deleted".
6. Monitoring captures index lag, recall drops, and canary rollout behavior.

## 25. Design Exercise: Java Knowledge Search Across 5 Million Chunks

A learning system holds 5 million chunks across 200 tenants. Each chunk has a 768-dimensional vector; the smallest tenant has a few hundred chunks, the largest has 1.2 million. API capabilities:

- `GET /knowledge/by-id/{id}`: open an exact document.
- `POST /knowledge/semantic-search`: find 10 similar chunks within the tenant.
- `POST /knowledge/hybrid-search`: handle both exact error codes and semantic similarity.
- `POST /admin/evaluate-recall`: evaluate ANN top-k against offline exact ground truth.
- `POST /admin/reindex`: upgrade models from `embed-v1` to `embed-v2`.

An incident occurs: tenant `t1` searches `"Cassandra timeout retry counter"`. ANN returns 5 results instead of 10 despite `t1` owning over 100,000 chunks; simultaneously, a newly unpublished document appears in semantic search cache. Later, the projector receives a stale-version event.

### 25.1. Questions

1. Why must `GET /by-id` use equality/unique indexes instead of vector similarity?
2. Distinguish lexical term matching, exact vector top-k, and ANN with three examples.
3. For query `[1,0]`, compute cosine and L2 for `[0.9,0.1]` and `[0.8,0.6]`.
4. Why can dot product alter ranking when vectors are unnormalized?
5. Which metric suits a model trained for cosine? Why not arbitrarily switch to L2?
6. Design a `pgvector` schema covering tenant, chunk, model, version, and embedding.
7. Write SQL to look up one chunk by `(tenant_id,chunk_id)`.
8. Write an exhaustive exact top-k query scoped by tenant/model/published with tie-breaking.
9. Why is SQL `ORDER BY embedding <=> ? LIMIT 10` not automatically exact once an HNSW index exists?
10. State the `pgvector` operators for L2, cosine, and negative inner product.
11. Write `CREATE INDEX` for HNSW cosine and explain `m` and `ef_construction`.
12. What trade-offs occur when raising `ef_search`?
13. In IVFFlat, what roles do `lists` and `probes` play?
14. If exact top-10 has 10 IDs and ANN matches 8, what is `recall@10`?
15. Why doesn't `recall@10=1` prove semantic search answered the user's question correctly?
16. Why can querying a 1% tenant on a global ANN index underfill top-k?
17. Propose at least three ways to handle high filter selectivity without leaking other tenants.
18. Why can't reranking 50 candidates recover chunk #51 missed by ANN?
19. How does hybrid lexical+vector preserve exact codes like `E11000`?
20. Why shouldn't raw `BM25 score` and `cosine distance` be summed directly?
21. Why must a vector corpus version be frozen when measuring recall?
22. When a projector receives `v7` after `v8`, what invariant must hold?
23. If a document was just unpublished while ANN cache still holds it, what must the response do?
24. Why does sharing 768 dimensions not imply `embed-v1` and `embed-v2` share the same space?
25. Compute the raw footprint of 5 million × 768 `float32` vectors and list omitted overheads.
26. Design guardrails for `maxK`, `maxCandidates`, timeouts, retries, and CPU/memory.
27. What test proves the planner actually used the ANN index?
28. When is exact fallback better than raising `ef_search`?
29. What should be measured besides `p95 latency` before release?
30. Compare the roles of MongoDB, Redis, Cassandra, Neo4j, and the vector index in this architecture.

### 25.2. Reference Solution Hints

- **Identity:** tenant+ID lookup is exact; vector top-k never substitutes for authorization.
- **Metrics:** for cosine, minimize `<=>`; L2 uses `<->`; inner product in `pgvector` uses `<#>` (negated value).
- **Exact:** materialize the eligible set then score exhaustively, locking snapshot/metric and tie-breaks. For 5M rows, run offline or on selective subsets.
- **ANN:** HNSW/IVF trade candidate count for recall; `ef_search`/`probes` are tuning knobs, not completeness guarantees.
- **Recall:** 8/10 = **0.8**. Measure across tenants, selectivities, query cohorts, and underfill rates.
- **Underfill:** filtering tenant after candidate selection can yield `<k`; exact over small filtered subsets, partitioning/partial indexes, raising search effort, and version-appropriate iterative scans are options.
- **Hybrid:** exact/lexical for error codes, ANN for meaning, deduplication, rank fusion, reranking, and permission verification.
- **Replay:** version gates/idempotent events, tombstones/unpublishing, and authoritative permission checks.
- **Memory:** ~**15.36 GB** just for raw floats, excluding indexes, metadata, replicas, and WAL.
- **Operations:** track recall floor, tail latency, CPU/memory, updates, index lag, tenant ACLs, error rates, and recovery.

## 26. Checklist and Conclusion

Before deploying specialized search from Java:

1. **Query type:** need exact ID, lexical terms, exact vector kNN, or ANN?
2. **Vector space:** are embedding model, version, dimension, and preprocessing aligned?
3. **Distance metric:** do cosine/L2/inner product match model objective and operator class?
4. **Inputs:** vectors finite, non-zero norm for cosine, valid query length/size?
5. **Eligibility:** are tenant, published, ACL, deleted, and model ID enforced as **hard filters**?
6. **Indexes:** HNSW/IVF/flat verified via `EXPLAIN`, not merely DDL success?
7. **Exact ground truth:** same corpus snapshot, metric, filters, `k`, and tie policy?
8. **Recall:** `recall@k`, underfill, and tail quality measured per tenant/cohort?
9. **Latency/cost:** p95/p99, CPU, memory, index size, build time, and update throughput measured?
10. **Filter selectivity:** does global ANN drop neighbors under ACL/tenant filters?
11. **Fallback:** exact on small sets, lexical retrieval, or contract-compliant degraded responses?
12. **Hybrid:** never sum uncalibrated scales directly; budgeted dedupe and reranking?
13. **Responses:** return provenance, document ID, explainable distance, never call scores probabilities?
14. **Java:** reuse clients/pools, bind query parameters, cap DTOs, enforce overall deadline?
15. **Security:** never search across other tenants then filter in UI; never feed private snippets to rerankers?
16. **Ingest:** stable chunking/model/version/event IDs; updates never regress?
17. **Deletion:** unpublish/ACL revocation effective before indexes/caches finish purging?
18. **Freshness:** source-of-truth and vector/lexical projection checkpoints clear?
19. **Timeouts/retries:** separate read vs write retry budgets; prevent retry storms?
20. **Data lifecycle:** backups, deletion, retention, rebuild/cutover, and rollback on model changes?
21. **Testing:** exact/ANN on same corpus, ties, zero vectors, tenant leaks, underfill, concurrent updates?
22. **RAG:** never equate ANN recall with grounded answers; treat retrieved content as untrusted data?
23. **Operations:** alerts on latency, low recall, index lag, ACL rejections, and cache staleness?
24. **Multi-store architecture:** clear separation among MongoDB/Redis/Cassandra/Neo4j and vector index roles?

**Conclusion:** "Exact search" and "approximate nearest-neighbor search" are not two names for the same feature. **Exact equality** locates one exact object by key/constraints. **Exact kNN** selects the nearest vectors across the entire eligible candidate set under a metric; it serves as the benchmark baseline for ANN quality. **ANN** uses HNSW/IVF or similar structures to retrieve approximate candidates quickly; in return, it can omit top neighbors and is affected by filter selectivity, index state, and recall tuning.

With Java and `pgvector`, the same nearest-neighbor SQL query can execute **exact or ANN depending on the physical plan**; always check `EXPLAIN` to confirm which mode ran. Production systems should measure `recall@k` on pinned snapshots, pair lexical and vector retrieval when needed, and enforce authorization as hard predicates. Within this NoSQL access module, vector indexes serve semantic search—they do **not** replace Redis key-value lookups, MongoDB document identity, Cassandra partition access, Neo4j graph traversals, or transactional invariants. The right choice satisfies **semantics, quality, latency, security, and durability** together.

### Guiding References

- pgvector — README: distance operators, exact search, and HNSW/IVFFlat tuning: https://github.com/pgvector/pgvector
- pgvector Java — JDBC bindings and examples (by version): https://github.com/pgvector/pgvector-java
- PostgreSQL — Query planning, `EXPLAIN`, CTE materialization, and transaction isolation: https://www.postgresql.org/docs/current/
- MongoDB Atlas — Vector Search concepts and filtering: https://www.mongodb.com/docs/atlas/atlas-vector-search/
- Redis — Vector search concepts / RediSearch by module/version: https://redis.io/docs/latest/develop/ai/search-and-query/vectors/
- Neo4j — Vector indexes / query procedures (by version): https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/
- Elasticsearch — Dense vector / approximate kNN: https://www.elastic.co/guide/en/elasticsearch/reference/current/knn-search.html
- Apache Cassandra — Vector/SAI documentation by distribution/version: https://cassandra.apache.org/doc/latest/
- NIST — AI Risk Management Framework for evaluating AI retrieval quality/risk: https://www.nist.gov/itl/ai-risk-management-framework
