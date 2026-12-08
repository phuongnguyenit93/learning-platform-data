# Index Lifecycle, Result Quality, and Memory Cost in Redis Search and Vector

When using Redis for text search, attribute filtering, or vector embedding queries, a fast search command does not by itself guarantee **accurate results, stability during data mutations, or reasonable memory consumption**. Indexes have their own lifecycle: schema design, initial ingestion of existing data, maintenance during key updates, coverage verification, embedding/model upgrades, index versioning, performance monitoring, and safe retirement.

At the quality layer, keyword search and vector search solve different problems: a `TAG` filter may be syntactically valid yet miss products lacking that field; an approximate nearest neighbor (**ANN**) query may return close matches yet miss the exact global top-k. At the resource layer, both **source values in Redis** and **secondary index structures** consume memory, especially with high-dimensional vectors or HNSW.

This lesson belongs to the **Search and Vector** chapter of the Redis module, connecting Strings, Hashes, JSON, Sets, Sorted Sets, Streams, caching, TTL, persistence, Redis Cluster, Java clients, and performance diagnostics. Three core questions run throughout:

1. **Does the index cover all and only the right data to be searched?**
2. **Are results genuinely relevant to business needs?**
3. **Do RAM, CPU, network, and operational costs of the index fit within budget?**

> **Deployment requirement:** `FT.CREATE`, `FT.SEARCH`, `FT.INFO`, and vector search require a Redis instance with **Search capability**, such as Redis Stack or a compatible Redis distribution. A Redis server without Search will reject `FT.*` commands. Option names, vector algorithms, and statistics fields vary by version; examples below focus on foundational semantics without assuming every feature exists on every Redis build.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source documents**, **indexes**, **index schemas**, **aliases**, and **embedding models**.
2. Describe the full lifecycle: design → create index → backfill existing data → update → monitor → version switch → rollback → retire.
3. Use `FT.CREATE`, `FT.INFO`, `FT.SEARCH`, `FT.ALIASADD`, `FT.ALIASUPDATE`, and `FT.DROPINDEX` within proper boundaries.
4. Understand why schema or embedding model changes typically require a **new index** rather than mutating the live index in place.
5. Evaluate quality using labeled query sets, distinguishing **precision**, **recall**, **Recall@k**, **MRR**, **nDCG@k**, and business metrics.
6. Explain trade-offs between **FLAT** and **HNSW**, and how `DIM`, `TYPE`, and graph settings impact RAM/latency/recall.
7. Estimate raw vector memory and understand why **source data + indexes + overhead + buffers** exceed raw calculations.
8. Design document, index, hot-query, TTL, and resource limits so updates and rebuilds never cause outages.
9. Identify Redis Cluster considerations, Java binary vector handling, freshness handling, and search authorization.

## 2. Architecture: Source Data vs. Search Indexes

Suppose an application stores products:

```text
Redis Hash / JSON documents
  demo:search:product:1001
    title     = "Tai nghe không dây"
    category  = "audio"
    price     = 590000
    embedding = <binary vector>

  demo:search:product:1002
    title     = "Bàn phím cơ"
    category  = "keyboard"
    price     = 990000
    embedding = <binary vector>

Redis Search index: idx:product:v1
  TEXT field: title
  TAG field:  category
  NUMERIC:    price
  VECTOR:     embedding
```

**Hash/JSON keys hold application-managed documents; the index is a search structure built from declared fields.** Under this data model:

- `HGETALL` or `JSON.GET` reads data **by a known key**.
- `FT.SEARCH` locates documents matching predicates from the **index**, returning IDs and requested fields.
- Indexes maintain auxiliary structures: inverted mappings from tokens/tags/numbers to documents, plus vector structures when configured.
- Not every field inside a Hash/JSON enters the index automatically; fields must be declared in the schema.
- Key updates/deletes propagate to the index per your Redis Search implementation, yet coverage and freshness must be **verified across builds/migrations**, especially right after creating an index over legacy data or changing schemas.

```mermaid
flowchart LR
    Write["App writes HSET / JSON.SET"] --> Data["Source document<br/>Hash / JSON"]
    Data --> Indexer["Search indexing mechanism"]
    Indexer --> Text["Inverted index<br/>TEXT / TAG / NUMERIC"]
    Indexer --> Vector["Vector index<br/>FLAT / HNSW"]
    Query["FT.SEARCH"] --> Text
    Query --> Vector
    Text --> Result["Matching document list"]
    Vector --> Result
    Result --> API["App checks permissions / business rules"]
```

### 2.1. Indexes Are Not the Sole Business Source of Truth

To rebuild an index after errors or when switching embedding models, the application must know the **source documents** and which **model version** generated each vector. Ideally an authoritative source maintains titles, categories, visibility, and statuses; Redis can serve as operational storage or a serving/cache layer depending on architecture.

Index results can be wrong even when source documents are clean due to schema errors, wrong field types, wrong vector dimensions, or incomplete rebuilds. Measure **index completeness** rather than looking only at query speed.

## 3. Field Types and Index Cost Implications

| Field Type | Query Purpose | Costs/Characteristics to Consider |
| --- | --- | --- |
| `TEXT` | Keyword, phrase, full-text matching | Tokenization, postings, token positions, and scoring per config |
| `TAG` | Filter categories, statuses, tenants, discrete labels | Doc/member lists per tag; well suited for exact filtering |
| `NUMERIC` | Range filters on prices, timestamps, scores | Value indexing for range scans; extra cost when sortable |
| `GEO` | Location/radius filters via Search | Spatial indexing and coordinate rules; distinct from `GEOADD` |
| `VECTOR` | Nearest neighbors in embedding space | Many float elements per vector; potentially large ANN graphs |
| `SORTABLE` | Sort results by a field | Maintains auxiliary sorting data, consuming extra RAM |

**Index only fields truly needed for searching, filtering, or sorting.** A Hash with 40 fields does not require declaring all 40 in the Search schema. Display-only fields retrieved once keys are known can be read at the application layer.

### 3.1. Redis Hash vs. Redis JSON as Source?

- **Hash:** handy for flat fields, moderate attribute counts, updates via `HSET`; vectors usually stored as client-compatible binary blobs.
- **Redis JSON:** suited for nested documents and JSONPaths, requiring JSON capability alongside Search; schemas must declare proper paths/aliases.
- **String containing JSON text:** does not automatically act as a JSONPath-indexable document merely because its payload is JSON.
- **Set/ZSET/Streams structures:** can serve complementary business logic, yet never replace Search schemas on Hash/JSON.

Two indexes covering the exact same Hash/JSON keys can coexist for testing/migration, yet **both consume memory** and increase write overhead on document mutations.

## 4. Index Lifecycle: From Build to Retirement

A controlled workflow includes:

```mermaid
flowchart TD
    Design["Design schema and resource budget"] --> Build["FT.CREATE idx:v1"]
    Build --> Backfill["Index existing data<br/>and absorb live updates"]
    Backfill --> Check["FT.INFO + sample queries<br/>verify coverage/relevance"]
    Check --> Go{"Meets criteria?"}
    Go -->|"Not yet"| Fix["Fix data/schema,<br/>rebuild or tune"]
    Fix --> Check
    Go -->|"Pass"| Serve["Alias serves API"]
    Serve --> Monitor["Monitor latency, recall,<br/>RAM, indexing failures"]
    Monitor --> Upgrade{"Need schema/model change?"}
    Upgrade -->|"Yes"| New["Build idx:v2, backfill,<br/>verify before switching"]
    New --> Switch["FT.ALIASUPDATE -> v2"]
    Switch --> Monitor
    Upgrade -->|"No"| Monitor
    Switch --> Retire["Keep v1 for rollback,<br/>drop when safe"]
```

No single command performs all these steps. Crucially, **`FT.CREATE` succeeding does not prove all pre-existing documents are indexed**.

### 4.1. Four Critical Control Pillars

1. **Correctness:** accurate schema, valid document and field counts, embeddings matching model contract.
2. **Relevance:** representative queries return accurate, complete documents per business expectations.
3. **Performance/capacity:** RAM headroom preserved; CPU/latency within SLAs for both queries and updates.
4. **Operational safety:** alias cutover, rollback, old index retirement, and error-tracking plans in place.

## 5. Creating a Sample Search and Vector Index

Example using a **Redis Hash** index with an experimental **4-dimensional FLOAT32** vector field for compact syntax. In real semantic search, embedding models use far higher dimensions; **4D vectors in a lab do not yield meaningful semantic quality**.

Prerequisite: Redis with Search supporting VECTOR HNSW.

```bash
redis-cli FT.CREATE idx:product:v1 \
  ON HASH \
  PREFIX 1 'demo:search:product:' \
  SCHEMA \
    title TEXT WEIGHT 2.0 \
    category TAG \
    price NUMERIC SORTABLE \
    embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

Meaning:

- `idx:product:v1` is the **index name**, distinct from document keys.
- `ON HASH` selects source type; `PREFIX 1 ...` scopes keys included in the index.
- `title TEXT` enables keyword search; `WEIGHT 2.0` adjusts ranking weight.
- `category TAG` enables label filtering, e.g., `@category:{audio}`.
- `price NUMERIC SORTABLE` enables price range filtering and sorting, with some overhead.
- `embedding VECTOR HNSW 6 ...` declares a 4D `FLOAT32` vector using `COSINE`.
- `6` after `HNSW` is the **argument count of the vector definition** in this example: three pairs `TYPE/FLOAT32`, `DIM/4`, `DISTANCE_METRIC/COSINE`; **not dimensionality or parameter M**.

Production configurations must set `DIM` from the **exact embedding model**, never altering it arbitrarily to fit broken inputs. A 768-element vector cannot be sent to a `DIM 4` field expecting all 768 dimensions to be understood.

### 5.1. Creating Sample Documents with Text Fields

To test TEXT/TAG/NUMERIC first:

```bash
redis-cli HSET demo:search:product:1001 \
  title 'Tai nghe khong day' category audio price 590000

redis-cli HSET demo:search:product:1002 \
  title 'Ban phim co' category keyboard price 990000

redis-cli HSET demo:search:product:1003 \
  title 'Loa Bluetooth' category audio price 790000
```

These Hashes do not yet hold `embedding`; thus **text/attribute search** works, yet they are not ready for vector KNN queries. When adding vectors, the application must encode embeddings with exact type and byte length.

### 5.2. Searching and Filtering with Result Limits

```bash
redis-cli FT.SEARCH idx:product:v1 '@category:{audio}' LIMIT 0 10
redis-cli FT.SEARCH idx:product:v1 '@price:[0 800000]' LIMIT 0 10
redis-cli FT.SEARCH idx:product:v1 '@category:{audio}' RETURN 2 title price LIMIT 0 10
```

`FT.SEARCH` returns indexed hits without scanning the whole keyspace via `KEYS`. `LIMIT` caps only **returned documents**, without guaranteeing the server evaluates only that many candidates while searching or sorting.

**Vietnamese note:** sample data uses accent-stripped strings to avoid depending on text analyzer behaviors across Search versions. Real products must evaluate word segmentation, Unicode, diacritics, and user typing habits; never assume one analyzer handles every language.

## 6. Build/Backfill Phase and Index Completeness

When `FT.CREATE` runs **after keys already exist**, Search must process initial documents to populate the index. Depending on version and deployment mode, the index may still be scanning/building in the background after creation returns.

Inspect status:

```bash
redis-cli FT.INFO idx:product:v1
redis-cli FT.SEARCH idx:product:v1 '*' LIMIT 0 10
```

In `FT.INFO`, look for fields such as:

- Indexed document count, commonly exposed as `num_docs` or an equivalent metric.
- Active indexing status and progress percentage, **if provided by your version**.
- Indexing failure counts, record counts, or index statistics.
- Memory metrics for inverted indexes, vector indexes, and related structures when reported.

**Do not hard-code parsers assuming all `FT.INFO` keys listed above exist identically.** Metric names and availability vary by version/engine; inspect actual output schemas in your environment before asserting values.

### 6.1. Verifying Coverage Against Source Data

Suppose 1 million product keys exist while `FT.INFO` reports 930,000 documents. The gap can come from:

- Initial indexing is still running.
- Keys fail to match `PREFIX` or `ON HASH`/`ON JSON` type.
- Fields are missing, mistyped, or schema-invalid.
- Documents expired via TTL or were deleted mid-build.
- Write/indexing errors caused by data, resource limits, or deployment constraints.
- Source counts cover a broader scope than the index's intended filter.

Never automatically treat every discrepancy as a bug. If business logic indexes only `status=active` products while source counts include hidden ones, valid totals differ. Coverage checks must use **identical scopes and filter rules**.

### 6.2. Avoid Scanning Keyspaces with `KEYS *` in Production

For audits, use batched verification, authoritative source counters, or properly bounded `SCAN` if Redis keys must be inspected directly. `KEYS *` can block or spike latency on large keyspaces; merely listing keys **cannot catch field-level indexing failures**.

### 6.3. When Data Mutates During Index Builds

A system continuously writing products may alter titles/categories/embeddings while a new index is building:

1. Ensure source documents carry consistent versions/revisions.
2. Monitor indexing progress and error counts.
3. Run a fixed test query suite covering recently added/updated/deleted records.
4. For async embedding jobs, track lag from source write to vector indexing.
5. Cut over only when gaps and lag fall within business SLAs.

An index can return **syntactically valid yet business-stale results** if the embedding pipeline falls behind or source documents fail to update promptly.

## 7. Keeping Indexes Synchronized on Document Changes

When applications call `HSET` or `JSON.SET` on indexed fields, Search updates index structures per the deployment's engine. This is not free: updating many fields or rewriting embeddings triggers **index maintenance**.

| Data Change | Typically Affected Structures | Verification Question |
| --- | --- | --- |
| Edit `title` | TEXT tokens and postings | Did old terms stop matching? Do new terms appear? |
| Edit `category` | TAG index | Do queries for the old tag still return the ID? |
| Edit `price` | NUMERIC and SORTABLE data | Do filters/sorts reflect the new value? |
| Replace `embedding` | Vector index | Did the new vector replace the old one and become retrievable? |
| Delete/expire key | Document ID and related postings | Did the document vanish from Search results? |
| Edit unindexed field | Source doc changes, query unaffected | Should this field be indexed or read via lookup? |

**Hot updates** can cost more than expected: if a document's vector mutates constantly, ANN graph maintenance competes for CPU against search queries. Avoid recomputing/writing embeddings unless **semantic content actually changed**, or separate fast-mutating status fields from vector documents where sync rules permit.

### 7.1. Idempotency and Out-of-Order Update Events

An async embedding job can finish out of order:

```text
Version 10: old product description -> embedding A
Version 11: new product description -> embedding B

Job B finishes first and writes vector B.
Job A finishes later and overwrites with vector A.
Result: new title paired with stale embedding.
```

Never let async workers blindly issue `HSET embedding ...` without version checks. Track **`embedding_version`**, **`source_content_hash`**, or **`document_version`**, and apply conditional writes if vectors must strictly match the latest content.

Because pipelines typically span external databases, embedding services, and Redis index updates, **Redis transactions alone cannot cover external pipeline stages**.

## 8. Schema or Model Changes: Build New Index and Switch Alias

Changing `DIM`, `TYPE`, `DISTANCE_METRIC`, FLAT/HNSW algorithms, or tokenizers can alter the meaning of an entire index. Switching embedding models usually requires **regenerating every vector**; merely altering schema while reusing old vectors does not create the new semantic space.

A lower-risk deployment strategy is **index versioning**:

```text
idx:product:v1   -> currently serving
idx:product:v2   -> building/testing

Stable alias:
product:search:active -> idx:product:v1
                       -> idx:product:v2 once accepted
```

### 8.1. Creating a Query Alias

```bash
redis-cli FT.ALIASADD product:search:active idx:product:v1
redis-cli FT.SEARCH product:search:active '@category:{audio}' LIMIT 0 10
```

An alias is the logical name queried by the application. If the alias already exists, `FT.ALIASADD` does not overwrite it automatically; manage alias lifecycles according to your Redis version's rules.

### 8.2. Building `v2` in Parallel

In the lab, to illustrate adjusting title weight **without changing embedding DIM/model**, create a new index reading **the exact same source keys**:

```bash
redis-cli FT.CREATE idx:product:v2 \
  ON HASH \
  PREFIX 1 'demo:search:product:' \
  SCHEMA \
    title TEXT WEIGHT 1.0 \
    category TAG \
    price NUMERIC SORTABLE \
    embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

While both indexes coexist, Redis maintains **two sets of index structures** over the same documents. Search memory and write costs rise; never spin up a second index when RAM is near capacity without verifying headroom.

If changing **embedding model or dimensionality**, a safer approach is adding a new versioned vector field (`embedding_v2`) or creating a new key namespace/set, completing v2 backfills, and only then switching aliases. **Reindexing does not generate new embeddings automatically** from text; that belongs to the embedding pipeline.

### 8.3. Pre-Cutover Verification

Switch only after defined criteria pass:

- Coverage/indexing completed per version and data scope.
- Indexing failure counts and missing docs fall within thresholds.
- v2 text/vector/hybrid quality meets or beats v1 baseline.
- p95/p99 query latency and index update times meet SLAs.
- Memory/CPU/replica lag stay within budget even while v1 and v2 coexist.
- Clear rollback steps and bounded v1 retention window exist.

### 8.4. Switching Alias and Rollback

```bash
redis-cli FT.ALIASUPDATE product:search:active idx:product:v2
redis-cli FT.SEARCH product:search:active '@category:{audio}' LIMIT 0 10
```

`FT.ALIASUPDATE` redirects the alias in one admin command. This minimizes API changes (code only queries the alias), yet does not form a cross-system atomic release transaction; requests started before the switch may execute against the previous index depending on runtime internals.

If issues appear:

```bash
redis-cli FT.ALIASUPDATE product:search:active idx:product:v1
```

Alias rollback is safe only if **v1 remains intact** and underlying data/embeddings stay compatible with v1. Once v1 or old vector fields are deleted, switching aliases back cannot restore correctness.

### 8.5. Retiring the Old Index Without Deleting Source Documents

After observation, when rollback is no longer needed:

```bash
redis-cli FT.DROPINDEX idx:product:v1
```

**Never append `DD` to the command above if preserving source Hashes/JSONs.** On supporting Search builds, `FT.DROPINDEX index DD` **deletes indexed documents too**, potentially breaking other indexes sharing those keys or wiping application data. This is a destructive data operation requiring separate approval.

Do not drop the old index until confirming:

1. The alias points to the new index and no clients still query the old physical name.
2. Rollback guarantees are either superseded by backup/recovery plans or past retention window.
3. No workload relies on the old index/documents.
4. Memory will actually reclaim as expected after dropping and allocator cleanup.

## 9. Text Result Quality: Matching Words Doesn't Guarantee Intent

Text search relies on tokenization, stemming, stopwords, field weights, and version-specific scoring rules. For instance, a query **"tai nghe chống ồn"** might match products phrased as:

- "Tai nghe khử tiếng ồn"
- "Headphone ANC"
- "Tai nghe không dây"
- "Ốp tai chống ồn cho công trường"

Quality cannot be judged merely by "did the command return non-empty results." Define what **relevant** means for user intent.

### 9.1. Common Sources of Relevance Bugs

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Fails to find accented product names | Analyzer/tokenization or normalization mismatch | Test accented/unaccented, Unicode NFC |
| Brand search returns unrelated items | Poor field weights and ranking | Compare queries on title/brand/tag |
| Synonyms fail to match | Missing synonym handling or preprocessing | Design controlled query expansion |
| Cross-tenant results | Missing filter or unindexed tenant field | Enforce backend authorization, not just Search filters |
| New documents missing | Indexing incomplete, missing fields, stale source | FT.INFO, key lookups, indexing errors |
| Deleted/old items still appear | TTL/delete/update lag or stale app cache | Inspect source, index, and cache |
| Keyword matches yet results unhelpful | Lexical matching misses semantics | Consider semantic/hybrid search or reranking |

For Vietnamese, curate a **representative query set** covering compound words, proper names, typos, loanwords, unaccented/accented variants, and domain phrasing. Never assume word segmentation or normalization works uniformly across Redis Search releases.

### 9.2. Search Relevance Does Not Equal Business Eligibility

A product may match semantically yet be out of stock, hidden, or unauthorized for that user. Relevance ranking and **permission/eligibility filtering** are distinct layers:

```text
Retrieve candidates (keyword/vector/hybrid)
      -> filter business eligibility and authorization
      -> rank/rerank by objective
      -> return qualified list
```

Filtering after fetching a tiny top-k can starve the final list even when plenty of valid documents exist deeper down. Push safe filters into the query where possible and measure **end-to-end pipeline quality**, not raw ANN output alone.

## 10. Vector Quality: Embeddings, Distances, and ANN

An embedding is a numeric sequence generated by a model from text, images, or other inputs. Example:

```text
Product A -> [ 0.12, -0.25, 0.31, ... ]
Product B -> [ 0.14, -0.21, 0.34, ... ]
Query     -> [ 0.13, -0.20, 0.33, ... ]
```

Meaningful retrieval requires **the same embedding space** and consistent processing:

- Same model or explicitly compatible models.
- Same dimensionality `DIM`.
- Same element order and binary numeric format.
- Model-compatible normalization and distance metric.
- Explicit embedding versioning across model changes.
- Distinguishing text the model encodes from structured business metadata.

**Two vectors of equal dimensionality cannot be semantically compared if produced by different models.**

### 10.1. Three Common Distance Metrics

| Metric | General Interpretation | Notes |
| --- | --- | --- |
| `L2` | Euclidean distance in vector space | Sensitive to vector magnitude |
| `COSINE` | Directional/angular similarity | Normalization rules should match model; avoid invalid zero vectors |
| `IP` | Inner product | Sensitive to vector magnitude/norm |

**Smaller distance** is usually preferred when Redis returns a distance field in KNN queries, yet exact formulas and semantics depend on metric. Never directly mix **text scores**, **cosine distance**, **L2 distance**, and **business boosts** as if they shared units.

### 10.2. FLAT vs. HNSW: Exact Top-k vs. Approximate Top-k

- **FLAT**: compares vectors in the candidate set to return exact nearest neighbors per metric; simpler index with higher CPU cost at large vector counts.
- **HNSW**: builds a multi-layer proximity graph for **approximate nearest neighbors**, trading extra memory and build cost for faster large-scale queries.
- On the exact same query, HNSW can **miss true nearest neighbors**. Fast queries do not imply Recall@k meets targets.

When reading docs for your deployed Redis version, check HNSW parameters such as **`M`**, **`EF_CONSTRUCTION`**, and **`EF_RUNTIME`** and how they affect graphs, build times, RAM, recall, and latency. Never copy one "optimal" parameter set blindly across datasets.

### 10.3. Key HNSW Trade-offs

| Change | Potential Impact | What to Measure |
| --- | --- | --- |
| Increase `M` | More graph links; usually higher RAM and better neighbor connectivity | Memory/vector, build time, recall |
| Increase `EF_CONSTRUCTION` | More graph-building work; potential structural quality gain | Build time/CPU and recall |
| Increase `EF_RUNTIME` | Scans more candidates at query time; higher recall and latency | Recall@k vs. p95/p99 |
| Increase `K` | Returns more neighbors | Response size, CPU, rerank cost |
| Increase `DIM` | More floats per vector | RAM, network, CPU, and real quality |
| Switch FLAT → HNSW | Lower large-scale query latency, adds graph overhead | TCO and post-filter quality |

Impact magnitude depends on data. A 10,000-vector dataset and a 20-million-vector dataset dictate very different architectures.

## 11. Hybrid Queries: Filtering Attributes and Finding Nearest Vectors

Commercial systems often need queries like:

> Find the three most semantically similar products to the question, **restricted to category=audio and currently available**.

This is **hybrid retrieval**: combining structured/lexical predicates with KNN. Redis Search supports vector KNN queries under compatible dialects.

Conceptual template:

```text
FT.SEARCH idx:product:v1
  '(@category:{audio})=>[KNN 3 @embedding $q AS vector_distance]'
  PARAMS 2 q <raw-FLOAT32-vector-bytes>
  SORTBY vector_distance ASC
  DIALECT 2
```

This is a **protocol illustration template, not copy-pasteable into a shell**: `<raw-FLOAT32-vector-bytes>` must be passed by a client as a **binary blob** matching exact dimension, type, and byte order. Passing text `"[0.1,0.2,...]"` to a binary FLOAT32 field does not create a valid vector.

Section 5's lab only populated text fields **without loading embedding blobs**; compatible vectors must be ingested before expecting KNN matches.

### 11.1. Filter Before or After KNN?

Two design approaches:

1. **Filtering inside the Search query** by category/tenant/status lets the engine narrow candidates via supported optimizer paths.
2. **Fetching global KNN then filtering in Java** is simple conceptually yet risks losing valid hits: if all global top-3 belong to another category, Java returns empty even when valid audio items sit right below.

Actual hybrid query efficiency depends on engine, filter selectivity, vector index type, and query strategy. Under very selective filters or tiny valid subsets, do not assume HNSW is automatically as fast or high-recall as on the unfiltered set.

### 11.2. Combining Text and Vector Scores Requires Rules

A hit may carry:

```text
textScore = 7.3
vectorDistance = 0.18
businessBoost = 1.2
```

Never sum these three numbers directly without normalizing them onto compatible scales and meanings. Common combination patterns:

- Apply **hard filters** for permissions/status, then vector KNN within valid docs.
- Run lexical and vector queries separately and combine ranks via **rank fusion** (e.g., Reciprocal Rank Fusion).
- Statistically normalize scores and apply weighted combinations.
- Run a dedicated reranker over top candidates with strict latency/cost caps.

Measure quality on real queries; a formula that looks clean on one query can hurt accuracy on others.

## 12. How Is Result Quality Measured?

### 12.1. Curating a Labeled Evaluation Set

An evaluation suite should include:

- Real questions/contexts spanning varied lengths, languages, and intents.
- Ground-truth document IDs or graded relevance labels.
- **Zero-valid-answer** cases, stale items, synonyms, and typos.
- Cases exercising filters, tenants, out-of-stock states, and access controls.
- Hard queries: long-tail phrasing, semantically similar items serving different purposes.
- Pinned corpus and embedding model versions for reproducibility.

Never cherry-pick examples where the new index shines. Separate development/tuning sets from held-out acceptance sets to avoid overfitting.

### 12.2. Core Metrics

| Metric | Question Answered | Limitation |
| --- | --- | --- |
| **Precision@k** | Among top k results, how many are relevant? | Ignores how many relevant docs were missed |
| **Recall@k** | Among all relevant docs, how many appear in top-k? | Requires reasonably complete relevance labels |
| **MRR** | How early does the first right answer appear? | Best suited to single-answer tasks |
| **nDCG@k** | Are documents of graded relevance ordered well? | Requires graded relevance labels |
| **ANN Recall@k** | How many exact top-k neighbors did ANN recover? | Measures ANN approximation, not semantic quality |
| **p50/p95/p99 latency** | How fast do queries actually run? | Does not assess relevance |
| **Coverage / freshness** | How many valid docs are indexed and up to date? | Does not replace ranking evaluations |
| **CTR/conversion/deflection** | Did users achieve product goals? | Confounded by UI, pricing, traffic mix, etc. |

### 12.3. Distinguishing ANN Recall from Business Recall

Two distinct questions:

- **ANN Recall@10**: did HNSW find the exact same 10 nearest vectors as FLAT/exact KNN on **identical embeddings, corpus, and metric**?
- **Business Recall@10**: do those 10 results include the documents users actually need?

If the embedding model is poor, HNSW can hit **nearly 100% ANN recall** while business relevance remains poor. Raising `EF_RUNTIME` cannot fix an unsuitable embedding model.

### 12.4. Precision and Recall Calculation Example

Suppose a query has **5 labeled relevant documents**, and top-3 returns:

```text
Top-3: [A, B, C]
Relevant: {A, C, D, E, F}
```

Top-3 contains 2 correct documents:

\[
\mathrm{Precision@3} = \frac{2}{3} \approx 0.667
\]

\[
\mathrm{Recall@3} = \frac{2}{5} = 0.4
\]

Achieving 0.667 precision does not imply complete answer coverage. Evaluate quality, latency, memory, and business rules together when swapping indexes.

## 13. Estimating Vector Memory Before Selecting an Index

Suppose each vector has:

- `N`: documents containing vectors.
- `D`: embedding dimensions.
- `B`: bytes per dimension per `TYPE`; e.g., `FLOAT32` uses 4 bytes.
- `O`: index structure, allocator, and metadata overhead.
- `S`: source document memory, including vector blob/JSON and other fields.

A **minimum estimate for raw vector payloads**:

\[
\mathrm{VectorRawBytes} = N \times D \times B
\]

This is **not** total Redis RAM, because HNSW adds graph edges and metadata, source docs consume RAM, and operational buffers exist.

### 13.1. Example: 1 Million Vectors, 1,536 Dimensions, FLOAT32

\[
1{,}000{,}000 \times 1{,}536 \times 4
= 6{,}144{,}000{,}000\ \text{bytes}
\]

Equals roughly **6.144 GB** (decimal) or **5.72 GiB** (binary) **for raw vector payloads alone**.

Total cost can include:

- Vectors stored inside **source documents**.
- Vector/index representations maintained by Search depending on engine and index type.
- HNSW graphs, neighbor lists, doc-ID mappings, allocator overhead.
- `TEXT`/`TAG`/`NUMERIC` indexes and `SORTABLE` structures.
- Key metadata and remaining Hash/JSON fields.
- Concurrent query memory, buffers, client output buffers.
- RDB/AOF, replicas, and rebuild headroom.

Never assume "6.144 GB RAM suffices for 1 million vectors" or double numbers arbitrarily without measuring your real deployment.

### 13.2. Comparing Dimensionalities and Data Types

| Hypothetical Payload Config | Bytes/Vector | Payload for 1 Million Vectors |
| --- | ---: | ---: |
| 384D, FLOAT32 | 1,536 | ~1.536 GB |
| 768D, FLOAT32 | 3,072 | ~3.072 GB |
| 1,536D, FLOAT32 | 6,144 | ~6.144 GB |
| 1,536D, FLOAT64 | 12,288 | ~12.288 GB |

This table covers **numeric representation only**, excluding Search indexes, source docs, and overhead. Smaller quantized types can shrink footprint where supported, yet alter accuracy, speed, or model requirements; never swap to a smaller `TYPE` assuming identical quality.

### 13.3. Why Vectors in JSON Differ from Hash Blobs

- Hashes store vectors as **binary blobs** matching schema dimension/type.
- Redis JSON represents vectors using JSON structures compatible with your enabled version/features.
- Storing vectors in a **JSON array of numbers** can have vastly different source memory cost than raw FLOAT32 bytes.
- The Search index may maintain its own internal query representation alongside the source document.

Therefore, inspect **`MEMORY USAGE key`** on documents alongside **index RAM stats** rather than sizing solely from embedding file size at generation time.

## 14. FLAT, HNSW, and Resource Budget Allocation

### 14.1. When to Consider FLAT?

FLAT makes sense when:

- The vector dataset is small.
- **Exact KNN** results are critical.
- Highly selective filters shrink compared vectors to a small count.
- You need an exact baseline to measure HNSW ANN Recall@k.
- You want to avoid building/maintaining HNSW graphs.

Even so, "FLAT has less overhead than HNSW" **does not** mean FLAT uses little CPU. With many vectors and high QPS, full scans can produce severe latency.

### 14.2. When to Consider HNSW?

HNSW is worth considering when:

- The corpus has many vectors with frequent KNN queries.
- Latency SLAs are tight and approximate retrieval is acceptable.
- Sufficient RAM exists for the graph and headroom.
- Processes exist to tune/measure Recall@k instead of optimizing speed blindly.
- Build and vector update costs match the write workload.

Parameter choices only carry meaning once measured on the actual vector distribution. Clustered data, near-duplicates, or strict filters can make ANN behave very differently from generic benchmarks.

### 14.3. Benchmarks Must Balance Quality Against Resources

Build a comparison matrix:

| Option | Recall@10 vs. Exact | p95 Query | Memory/Index | Build Time |
| --- | --- | --- | --- | --- |
| FLAT baseline | ~100% by definition on same set/metric | Measured | Measured | Measured |
| HNSW Config A | Measured | Measured | Measured | Measured |
| HNSW Config B | Measured | Measured | Measured | Measured |

Never fabricate placeholder latency/recall figures. The goal is not the fastest possible HNSW, but the **trade-off meeting SLAs, quality targets, and RAM budget**.

## 15. Index Memory, Redis Memory, and Rebuild Costs

### 15.1. Observing Index and Document Metrics

Suggested commands:

```bash
redis-cli FT.INFO idx:product:v1
redis-cli MEMORY USAGE demo:search:product:1001
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Use metrics strictly within their scope:

- `MEMORY USAGE key` estimates RAM for the queried **source key**.
- `FT.INFO` reports **index** details, including version-dependent memory/statistics like vector index size and engine-reported overhead.
- `INFO memory` summarizes the **Redis instance**, spanning all data/indexes and overhead.
- `SLOWLOG` reflects server command execution time, **excluding network RTT and application-side embedding generation**.
- `INFO commandstats` tracks call counts and cumulative execution time per command type, without directly proving result quality.

**Avoid mechanically summing** every memory field from `FT.INFO` and `INFO memory` to compute total RAM; some numbers overlap as subsets. Sum only when exact measurement boundaries and field definitions are known.

### 15.2. Building a New Index Requires Higher Peak Headroom Than Steady State

During migration, the instance may simultaneously hold:

```text
Hash/JSON source documents
 + idx:product:v1
 + idx:product:v2 under construction
 + backfill CPU/buffers
 + concurrent update writes
 + RDB/AOF/replication overhead
 + live query traffic
```

**Peak resources during rebuilds** can far exceed steady-state single-index usage. If RAM sits close to `maxmemory`, building a second index risks memory pressure, eviction, or OOM depending on configuration.

Preparation checklist:

1. Measure baseline memory while v1 serves traffic.
2. Estimate v2 footprint from a representative small trial and growth factor.
3. Reserve headroom for v1+v2, replication, snapshots, and query buffers.
4. Throttle ingest/update rates if necessary.
5. Watch CPU, RAM, p99, and indexing errors during build.
6. Define abort/rollback thresholds.

### 15.3. `maxmemory` and Eviction Are Not "RAM Management" for Indexes

Redis can evict keys under memory pressure, yet key eviction **is undesirable for most Search applications**. Evicting source documents alters search results and coverage; Search engines may also impose specific index memory requirements.

Never design a completeness-critical search system assuming "when Redis fills up it will safely evict old index entries without hurting results." Maintain verified capacity, retention, and rebuild policies.

## 16. Redis Cluster, Hot Indexes, and Load Distribution

In Redis Cluster, document keys distribute by hash slot. Yet Search queries may span multiple shards/partitions and merge results, depending on **distributed Search** support in your version and deployment.

Never assume:

> "The cluster has ten primaries, so one HNSW index automatically uses one-tenth RAM and one-tenth query time."

Check in reality:

- Whether the index is a global logical view or node/partition-local.
- How the engine routes queries and **merges top-k** across shards.
- Network overhead shipping candidates and fields to coordinators.
- Document/vector balance across shards and skew levels.
- Cost of resharding, failover, rebuilds, and alias/schema synchronization.
- Search/Vector feature limits on the specific Cluster topology.

### 16.1. One Large Document Remains on One Redis Key

A huge product document or a hot key taking thousands of updates/sec still bottlenecks the node owning that single key. Adding primaries does not split **one key**.

For massive corpora, plan partitioning by tenant/entity group, cross-partition query constraints, and per-node index resources; never force every tenant under a single `{global}` hash tag without valid business cause.

### 16.2. Aliases and Schemas Must Align Cluster-Wide

In distributed Search setups, alias operations and index management must follow the **exact platform/version workflow**. Prior to cutover, verify the index exists with full coverage across relevant shards—never check `FT.INFO` on one endpoint assuming the entire Cluster is synced.

### 16.3. Replication and Result Freshness

Redis replication is typically asynchronous; reading from replicas can lag behind primaries. If an application writes a document/vector and queries immediately, clarify read paths and read-after-write requirements.

If the embedding pipeline lags, vector results appear stale **even when Redis replicas are completely caught up**: that is **embedding/indexing pipeline lag**, not replica lag. Track those two latencies with separate metrics.

## 17. Java: Representing FLOAT32 Vectors Properly

One of the hardest bugs to spot is passing vectors as **text strings** when the schema expects a `FLOAT32` blob. For `DIM = 4`, you need exact **4 32-bit numbers**—i.e., **16 bytes** excluding headers.

Java prepares the byte array:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorCodec {
    private VectorCodec() {}

    public static byte[] toFloat32LittleEndian(float[] vector,
                                               int expectedDim) {
        if (vector == null || vector.length != expectedDim) {
            throw new IllegalArgumentException("Wrong vector dimension");
        }

        ByteBuffer buffer = ByteBuffer
                .allocate(expectedDim * Float.BYTES)
                .order(ByteOrder.LITTLE_ENDIAN);

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite embedding");
            }
            buffer.putFloat(value);
        }

        return buffer.array();
    }

    public static void main(String[] args) {
        float[] example = {0.5f, -0.25f, 0.1f, 0.75f};
        byte[] blob = toFloat32LittleEndian(example, 4);

        System.out.println("Embedding bytes: " + blob.length); // 16
    }
}
```

For Redis Search `FLOAT32` vectors, little-endian packing is standard per Search docs; still **verify actual byte order required by your client/engine version** before deploying to production.

### 17.1. Writing Blobs into Hashes

Java Redis clients must use APIs/codecs supporting **binary-safe values**. Using a String codec that decodes arbitrary bytes into Unicode characters will corrupt the vector.

Logical workflow:

```text
embedding = model.embed(productText)
validate vector length == DIM
validate every float finite
blob = encode as FLOAT32 bytes

HSET demo:search:product:1001 embedding <binary_blob>

FT.SEARCH idx:product:v1
  '(@category:{audio})=>[KNN 3 @embedding $q AS vector_distance]'
  PARAMS 2 q <binary_query_blob>
  SORTBY vector_distance ASC
  DIALECT 2
```

Here `<binary_blob>` is a **placeholder describing raw bytes**, not a string to paste literally into redis-cli. In Lettuce or Jedis, select binary-safe byte-array APIs/codecs and check signatures for your dependency version. In many applications, embedding generation runs in a separate service from the search API to isolate CPU/GPU load and freshness controls.

### 17.2. Verifying the Vector Contract

Before writing:

1. Exact `DIM`, even across model upgrades.
2. Exact `TYPE`: FLOAT32, not decimal text strings.
3. Exact byte order and blob length.
4. No NaN or infinity; reject zero vectors for cosine.
5. Same model/preprocessing for documents and queries.
6. Store `modelVersion` or metadata tying vectors to source content.
7. Never log full embeddings if sensitive-data risks apply.

Incompatible vectors may be rejected by Redis or silently ruin search quality; **a query returning without error** does not guarantee meaningful embeddings.

## 18. Lab: Observable Index Lifecycle and Quality Checks

This lab uses **Search on Hash + text/attribute fields**, so no binary vector encoding is needed to run the index lifecycle commands. The VECTOR field in the schema illustrates syntax while lab documents populate TEXT/TAG/NUMERIC.

### Step 1. Create Index v1

```bash
redis-cli FT.CREATE idx:product:lab:v1 \
  ON HASH PREFIX 1 'demo:search:lab:' \
  SCHEMA title TEXT category TAG price NUMERIC
```

If the index exists, pick a fresh lab namespace instead of dropping indexes casually on shared instances.

### Step 2. Ingest Documents

```bash
redis-cli HSET demo:search:lab:1 title 'Tai nghe Bluetooth' category audio price 600000
redis-cli HSET demo:search:lab:2 title 'Loa mini' category audio price 400000
redis-cli HSET demo:search:lab:3 title 'Ban phim co' category keyboard price 900000
```

### Step 3. Check Metadata and Coverage

```bash
redis-cli FT.INFO idx:product:lab:v1
redis-cli FT.SEARCH idx:product:lab:v1 '*' LIMIT 0 10
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{audio}' LIMIT 0 10
```

Expected once the index finishes processing all three docs: `num_docs` (or equivalent metric) is 3; the audio query returns **two documents**. Output details and RESP format vary by version.

### Step 4. Update an Indexed Field

```bash
redis-cli HSET demo:search:lab:2 category speaker
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{audio}' LIMIT 0 10
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{speaker}' LIMIT 0 10
```

After updating, doc 2 leaves audio and appears under speaker per engine indexing; check indexing status if your environment has async delay.

### Step 5. Create v2 and Switch Alias

```bash
redis-cli FT.CREATE idx:product:lab:v2 \
  ON HASH PREFIX 1 'demo:search:lab:' \
  SCHEMA title TEXT WEIGHT 2.0 category TAG price NUMERIC

redis-cli FT.INFO idx:product:lab:v2
redis-cli FT.ALIASADD demo:product:lab:active idx:product:lab:v1
redis-cli FT.SEARCH demo:product:lab:active '@category:{speaker}' LIMIT 0 10
redis-cli FT.ALIASUPDATE demo:product:lab:active idx:product:lab:v2
redis-cli FT.SEARCH demo:product:lab:active '@category:{speaker}' LIMIT 0 10
```

Before live cutover, wait for v2 full coverage and evaluation checks. In this small lab, switching aliases illustrates the mechanism. When rerunning exercises, aliases/indexes may already exist; switch lab namespaces rather than blaming `Index already exists` on Redis.

### Step 6. Drop v1 While Keeping Documents

```bash
redis-cli FT.DROPINDEX idx:product:lab:v1
redis-cli HGETALL demo:search:lab:1
redis-cli FT.SEARCH demo:product:lab:active '*' LIMIT 0 10
```

Expect source Hashes to remain intact and the alias pointing to v2 to remain queryable. **Never add `DD`** when dropping an index in the lab if preserving source data.

### Step 7. Clean Up Lab Intentionally

Delete only lab keys and indexes once testing finishes:

```bash
redis-cli FT.ALIASDEL demo:product:lab:active
redis-cli FT.DROPINDEX idx:product:lab:v2
redis-cli UNLINK demo:search:lab:1 demo:search:lab:2 demo:search:lab:3
```

Never use `FLUSHDB`/`FLUSHALL` on shared Redis instances. Never drop external indexes or run `FT.DROPINDEX ... DD` without explicit authorization to wipe data.

## 19. Common Error Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ERR unknown command 'FT.CREATE'` | Redis lacks Search capability | Check distribution/module and ACLs |
| `FT.SEARCH` reports index not found | Wrong name/alias or uncreated | Verify index/alias name and deployment plan |
| Key exists yet doc missing in search | Wrong `PREFIX`, `ON HASH/JSON`, schema, or indexing incomplete | FT.INFO, read source, inspect index errors |
| KNN returns no results | Missing vectors, wrong blob dim/type, or overly tight filter | Verify DIM/TYPE, valid vectors, and query |
| Vietnamese queries perform poorly | Analyzer/normalization, data, or embedding gaps | Labeled queries, test accents/unaccented, rerank |
| HNSW fast yet wrong top-k | ANN approximation or low runtime effort | Measure ANN Recall@k vs. FLAT, tune per SLA |
| Post-filtering top-5 KNN in Java returns empty | All top-5 filtered out while valid items sit lower | Push filters into query or expand candidates safely |
| Redis RAM jumps when building v2 | Dual indexes coexisting, backfill/buffers | Plan headroom, watch FT.INFO/memory, keep rollback |
| Key memory small yet instance RAM huge | Index/graph, allocator, buffers omitted from per-key check | Measure source, index, and instance together |
| Vector index uses excessive RAM | High DIM, large N, wide TYPE, HNSW overhead | Revisit DIM/model, FLAT/HNSW, sharding, budget |
| v2 swaps model yet reuses old vectors | Embeddings live in incompatible spaces | Re-embed with new model and version fields |
| `FT.ALIASUPDATE` runs yet quality drops | Cutover skipped evaluation/backfill | Roll back alias while v1 exists, diagnose root cause |
| `FT.DROPINDEX ... DD` wipes documents | Misunderstood `DD` as metadata-only cleanup | Separate index vs. data deletion, backups, controls |
| Query p99 climbs under steady updates | Hot keys, vector reindexing, GC/buffers, overloaded node | Suppress redundant writes and measure CPU/memory/query |
| Query returns unauthorized docs | Missing filters or access control | Enforce API authorization; indexes don't replace business ACLs |
| One slow shard drags Cluster queries | Data skew, hot shard, coordinator overhead | Measure per-node/shard and rebalance corpus |
| Stale embeddings after text edits | Async embedding lag or out-of-order version overwrites | Track modelVersion/sourceHash, conditional updates |
| Blending vector scores like text relevance | Two different scales and semantics | Use disciplined rank fusion and offline/online evals |

## 20. Applied Exercises with Answers

**Q1.** A Hash document has `title` and `embedding` fields, while the index declares only `title TEXT`. Will `FT.SEARCH` vector KNN on `embedding` work?

**Answer:** No under that schema. KNN requires indexing the vector field with `VECTOR`, type, dimensionality, and metric, plus valid binary blobs in source data.

**Q2.** `FT.CREATE` succeeds over 1 million existing keys. Can we immediately assume `num_docs = 1,000,000`?

**Answer:** No. Monitor build/backfill status per version, source counts, valid fields, and indexing errors; index creation succeeding does not guarantee complete coverage.

**Q3.** HNSW matches FLAT across 20 test queries yet user satisfaction stays low. What do you conclude?

**Answer:** HNSW achieves good ANN recall on that tiny test, yet the embedding model, data, filters, or ranking fail user intent. Build a diverse labeled relevance set rather than comparing only HNSW against FLAT.

**Q4.** How many minimum bytes of raw payload do 500,000 768-dimensional FLOAT32 vectors require?

**Answer:**

\[
500{,}000 \times 768 \times 4 = 1{,}536{,}000{,}000\ \text{bytes}
\]

Roughly **1.536 GB** decimal, excluding source documents, graphs, metadata, and other index structures.

**Q5.** Does increasing HNSW `M` always reduce RAM and latency?

**Answer:** No. Larger `M` increases graph overhead; it can improve search quality yet raises memory and build/maintenance cost. Measure recall–latency–RAM on your real corpus.

**Q6.** A service upgrades embeddings from 768 to 1,536 dimensions. Can it merely edit `DIM` on the index and reuse existing vectors?

**Answer:** No. Vectors have different dimensionality and semantic space; regenerate embeddings with the new model, build a new schema/index, and switch aliases after acceptance testing.

**Q7.** Why shouldn't `FT.DROPINDEX idx DD` be used to drop v1 when v2 shares the same source Hashes?

**Answer:** `DD` can delete the **source documents**, breaking v2 and the application. Drop old indexes with `FT.DROPINDEX idx` without `DD` to preserve documents.

**Q8.** Even after Search finds exact IDs, the system calls `JSON.GET '$'` to fetch entire huge documents. What remains expensive?

**Answer:** Network transfer, JSON serialization/parsing, Java heap, and GC. Project smaller field subsets or read only fields actually displayed.

**Q9.** An API fetches global top-10 KNN and filters `tenantId` in Java. Could it drop valid documents?

**Answer:** Yes. All 10 initial hits might belong to other tenants while valid documents sit further down. Enforce hard tenant filters, permission checks, and proper query strategies.

**Q10.** If Redis Cluster has 8 primaries, is a 10 MB JSON key automatically split into 8 pieces?

**Answer:** No. Each key belongs to one hash slot. Distributed Search/indexing has its own mechanisms depending on deployment, yet never splits one document key across multiple primaries.

**Q11.** `MEMORY USAGE product:1` returns 2 KB; can we conclude the Search index over the corpus uses little RAM?

**Answer:** No. That measures a single **source key**, excluding inverted indexes, vector graphs, overhead, and total corpus size. Check `FT.INFO`, `INFO memory`, and representative benchmarks.

**Q12.** Should index v1 be deleted immediately after switching the alias to v2?

**Answer:** Not by default. Keep an observation window checking legacy client traffic, v2 quality, fallback/rollback readiness, and RAM budget before dropping.

## 21. Production Deployment Checklist

Before shipping Search/Vector into a Java application:

1. **Versions & capabilities:** Redis Search and Vector supported, `FT.`/Vector commands match dialect and client APIs?
2. **Source documents:** Hash or JSON? Single source of truth and rebuild plan defined?
3. **Schema:** searched/filtered/sorted fields declared; unnecessary fields excluded?
4. **Embedding contract:** model version, dimensionality, data type, byte order, metric, and preprocessing unified?
5. **Lifecycle:** v1/v2 indexes, backfills, coverage checks, alias cutover, rollback, and safe drops ready?
6. **Relevance:** labeled query set including zero-answer cases, Vietnamese, multi-tenancy, and quality metrics?
7. **ANN:** HNSW compared against FLAT/exact on identical corpus, queries, and metrics; Recall@k/p95 meeting SLAs?
8. **Hybrid:** permission/status filters accurate without starving results via small post-filtered top-k?
9. **RAM:** budgeted vector payloads, docs, inverted indexes, HNSW graphs, allocators, buffers, and rebuild headroom?
10. **Durability:** AOF/RDB, replicas, backups, and index/vector recovery after failures verified?
11. **Cluster:** distributed Search, top-k merging, shard skew, and alias rollouts verified?
12. **Updates:** async embedding jobs guarded against stale version overwrites; deletions/TTLs reflected in index?
13. **Security:** tenant/user authorization enforced; sensitive metadata and embeddings protected?
14. **Monitoring:** `FT.INFO`, `INFO memory`, commandstats, p95/p99, model freshness, indexing failures, and online quality tracked?
15. **Abort rules:** memory/latency/coverage thresholds defined to pause or roll back builds/cutovers?

## 22. Key Takeaways

- **An index is a secondary search structure over Hash/JSON documents**, distinct from source data and never free in RAM.
- **Actively manage the lifecycle:** `FT.CREATE` → backfill/verify → query via alias → monitor → build new version → `FT.ALIASUPDATE` → rollback/retire.
- **Omit `DD` on `FT.DROPINDEX`** when preserving documents; `DD` can wipe source data and disrupt sibling indexes.
- **Text relevance, semantic relevance, ANN recall, and business quality are distinct quantities.** Evaluate with labeled query sets and user outcomes, not latency alone.
- **FLAT** suits exact baselines or small sets; **HNSW** trades graph memory and build/update cost for faster large-scale ANN queries.
- **Raw vector payload = vector count × dimensions × bytes per dimension** is only one slice of RAM; add documents, text/tag/numeric indexes, HNSW graphs, buffers, persistence, and replicas.
- **Dual v1 and v2 indexes during migration raise memory and update overhead**, requiring headroom and controlled builds.
- **One document remains one Redis key**; Redis Cluster never splits a single key, and distributed Search behavior must be verified per version.
- **Embeddings must align on model/dimension/type and carry versions.** Model swaps demand re-embedding, relevance validation, and safe cutovers.
- **Security does not stop at Search filters.** Backends must enforce business authorization, eligibility checks, and sensitive-data protections.

A reliable Redis Search/Vector system does more than return fast answers. It **indexes the right data completely, surfaces genuinely useful results, withstands updates and version upgrades**, and stays within measured RAM, CPU, and operational budgets.
