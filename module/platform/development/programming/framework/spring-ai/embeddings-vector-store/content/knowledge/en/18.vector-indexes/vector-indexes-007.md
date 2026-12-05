# Impact of metadata filters and partitioning on ANN quality

In a vector search system, ANN indexes such as HNSW or IVFFlat help locate vectors close to a query without computing distances against the entire corpus. However, applications typically need to restrict results by tenant, status, document type, effective date, or access permissions. When combining metadata filters with ANN, the number of explored candidates and the order in which filters are applied can change recall, actual returned counts, and latency.

Data partitioning is a way to organize a corpus into smaller subsets by a meaningful key, such as tenant bucket, region, or data type. If a query includes the partition key, the database can eliminate irrelevant partitions before searching vectors. This reduces search scope and acts as a storage-level pre-filter. However, partitions that are too small, too numerous, or heavily skewed can raise management overhead, starve indexes of data, and degrade retrieval efficiency.

This lesson explains the relationship between metadata filters, candidate sets, ANN recall, and partition pruning; how to apply them in Spring AI/pgvector; and how to benchmark to pick an appropriate design.

## 1. Concepts to distinguish

### 1.1. Metadata filter

A metadata filter is a condition restricting which documents may participate in or remain in search results. Examples:

- Search only documents belonging to the current tenant.
- Retrieve only documents with status ACTIVE.
- Retrieve only runbooks belonging to the platform team.
- Retrieve only documents effective at query time.
- Retrieve only documents the user is authorized to view.

Filters can execute inside the database/vector store or in the application layer after receiving candidates. When and how they execute depends on the adapter, backend, and query plan.

### 1.2. Filter selectivity

In this lesson, filter selectivity is expressed as the **fraction of records retained** after filtering:

\[
p = \frac{\text{Vectors matching filter}}{\text{Total vectors}}
\]

For example, if a corpus has 1,000,000 vectors and 100,000 belong to the querying tenant, the retention ratio is p = 0.1 (10%). The smaller the fraction, the more narrowly the filter restricts the dataset.

Some literature uses selectivity to mean the fraction excluded rather than retained. When benchmarking, state the exact formula and figures explicitly rather than just writing "high/low selectivity".

### 1.3. Candidate set and top K

- **Candidate set** is the set of vectors explored by ANN or the search layer for ranking.
- **topK** is the maximum number of results requested by the application.
- **Filtered result** is the set of candidates remaining after applying metadata conditions.

If filtering runs after the candidate set is capped, final results may be fewer than topK. If filtering applies beforehand or is integrated into index traversal, the system can locate topK within the eligible set, though performance and recall still depend on the backend.

### 1.4. Partitioning

Partitioning splits a table or corpus into partitions based on a partition key. Queries filtering on that key can benefit from database partition pruning to access only relevant partitions. Each partition can have its own index or corresponding sub-index.

Partitioning is a storage-layer data organization technique. A metadata filter is a query condition. A metadata field enables pruning only if it is mapped to a partition key usable by the query plan.

## 2. How do filters affect ANN?

An ANN index explores part of the vector space to find candidates near the query. When a filter is applied after exploration or after pulling a fixed number of candidates, non-matching candidates are discarded. If most candidates are discarded, final results may fall short even though the corpus still holds many qualifying documents slightly farther down in global ranking.

~~~mermaid
flowchart TD
    A[Query embedding] --> B[ANN index explores candidates]
    B --> C[Cap candidate set]
    C --> D[Apply metadata filter]
    D --> E{Enough results?}
    E -->|Yes| F[Return matching topK]
    E -->|No| G[Underfill: fewer than topK]
    G --> H[Over-fetch / iterative scan / partition pruning]
~~~

Suppose a query requests 10 results. ANN finds the 20 closest candidates, but only 4 belong to the allowed tenant and status. If the system only filters across those 20 candidates, the final result contains just 4 documents. A valid document ranked 21st globally may never be explored.

Therefore, distinguish two questions:

1. **Relevance within the eligible set:** are the returned documents relevant to the query?
2. **ANN coverage within the eligible set:** did ANN recover the best exact neighbors within the filter scope?

A system can have high precision yet low recall: every returned result is good, while many other good results are missed.

## 3. Pre-filter, post-filter, and filter-aware ANN

### 3.1. Pre-filter

Pre-filtering restricts the eligible document set before ranking or before searching vector candidates. The goal is to find topK within the filtered set:

\[
R_{pre}=TopK_{d \in D,\ F(d)=true}(sim(q,d))
\]

Advantages:

- TopK is selected strictly from qualifying documents.
- Prevents out-of-scope candidates from occupying slots in the candidate list.
- Suited for tenant, ACL, classification, and validity status checks when the backend enforces filters safely.

Limitations:

- Highly selective filters can make it hard for ANN to gather enough candidates if the index lacks strong filter support.
- The backend may need to scan wide regions of the index or fall back to a different scan.
- Filters without suitable metadata indexes can increase cost.

### 3.2. Post-filter

Post-filtering fetches vector candidates first and then discards documents failing the condition:

\[
R_{post}=\{d \in TopM(sim(q,d)) \mid F(d)=true\}
\]

M is the number of candidates retrieved prior to filtering. If M equals K, final result counts are often below K. If M exceeds K (over-fetch), it can partially compensate for discarded candidates.

Post-filtering may be acceptable for non-sensitive display rules, but should not be used at the application layer as a tenant/ACL security boundary. Out-of-scope documents have already entered the application process and could leak into logs, traces, caches, or other code paths.

### 3.3. Filter-aware or iterative ANN

Some vector databases and pgvector versions support integrating filters into candidate exploration, continuing to scan the index when post-filter results fall short. Exact mechanisms vary by backend:

- The backend may push metadata filters down to the storage engine.
- ANN may continue exploring additional candidates instead of stopping at a fixed cap.
- Strict ordering or relaxed ordering modes may be available.
- Some backends use filter-aware graphs or hybrid metadata-vector index structures.

Do not infer physical execution behavior solely from the Spring AI filter API. Check adapter/backend documentation, query plans, and observed results.

## 4. Why can returned results be fewer than topK?

Suppose:

- K is the desired number of results.
- M is the number of candidates ANN explores before post-filtering.
- p is the fraction of candidates in the query's neighborhood matching the filter.

The expected result count can be approximated as:

\[
E[\text{results}] \approx M \times p
\]

To expect K results:

\[
M \approx \frac{K}{p}
\]

For example, with K = 10 and an observed local filter match rate of 20%:

\[
M \approx \frac{10}{0.2}=50
\]

An application might start by fetching 50 candidates and filtering down to 10. This is only an estimate. The match rate in a query's neighborhood can differ from the corpus-wide metadata ratio and vary from query to query.

### 4.1. Fill rate

A simple metric for tracking underfill:

\[
FillRate = \frac{\text{Actual result count}}{K}
\]

If 10 results are requested and only 6 arrive, the fill rate is 60%. Track this across filter types, tenant sizes, query categories, and backends.

Never automatically drop filters or lower similarity thresholds just to hit a 100% fill rate. When filters enforce access control or mandatory business rules, fewer results can be the correct outcome.

### 4.2. Bounded over-fetch

Over-fetching increases M to compensate for discarded candidates:

~~~java
int requestedK = 10;
int candidateK = 50; // Illustrative value; benchmark according to filter selectivity.

SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .filterExpression(trustedFilter)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);
~~~

This snippet illustrates fetching a wider candidate pool. If `filterExpression` is executed by the backend before picking topK, over-fetching may be unnecessary. If an adapter/backend uses different semantics, behavior will differ. Never assume raising topK always fixes underfill.

Place an upper bound on `candidateK` to prevent uncontrolled spikes in payload size, latency, and memory. Measure the local match ratio near queries rather than applying a single fixed multiplier to every filter.

## 5. Filter selectivity and ANN recall

When a filter retains a tiny fraction of the corpus, ANN may have to explore many more candidates to locate enough qualifying vectors. If candidate counts or search breadth are capped, recall within the filtered set can drop.

Contributing factors:

- Fraction of vectors matching the filter.
- Whether the filter correlates with vector positions in embedding space.
- ANN candidate budget.
- HNSW search breadth or IVFFlat probes.
- Backend iterative scan / filter-aware search mechanisms.
- Metadata indexes and query plans.
- Partition sizes and data skew across partitions.

For instance, two filters each retaining 10% of the corpus can behave very differently:

- Filter A retains documents from a single topic cluster grouped closely in embedding space.
- Filter B retains documents scattered evenly across the entire embedding space.

Retention rates are identical, yet ANN's ability to locate enough candidates differs. Knowing global p alone is therefore insufficient to predict recall; measure on a representative query set.

## 6. Partitioning narrows the search scope

### 6.1. Partition pruning

If a table is partitioned by a column such as `tenant_bucket` or `region`, queries constraining that column allow PostgreSQL to skip irrelevant partitions before touching data. This is partition pruning.

~~~mermaid
flowchart TD
    A[Query with partition key] --> B[PostgreSQL partition pruning]
    B --> C[Select matching partitions only]
    C --> D[Local ANN index per partition]
    D --> E[Candidates in smaller scope]
    E --> F[TopK / merge results]
~~~

For example, if the corpus is partitioned by `tenant_bucket`, a query for bucket A only visits partition A provided the partition key condition is included in SQL and the planner can prove it.

Partition pruning shrinks the number of vectors or index regions accessed. However, if a query omits the partition key, the database may have to fan out across many partitions and merge results.

### 6.2. The partition key must appear in the query

A metadata filter inside JSON does not automatically ensure PostgreSQL prunes partitions. If the partition key is a separate column, the query must contain a matching condition on that column.

Example table:

~~~sql
CREATE TABLE knowledge_vectors (
    id uuid NOT NULL,
    tenant_bucket text NOT NULL,
    tenant_id text NOT NULL,
    content text NOT NULL,
    metadata jsonb NOT NULL,
    embedding vector(1536) NOT NULL
) PARTITION BY LIST (tenant_bucket);

CREATE TABLE knowledge_vectors_a
PARTITION OF knowledge_vectors
FOR VALUES IN ('bucket-a');

CREATE TABLE knowledge_vectors_b
PARTITION OF knowledge_vectors
FOR VALUES IN ('bucket-b');
~~~

Creating an HNSW index on each partition:

~~~sql
CREATE INDEX knowledge_vectors_a_hnsw
ON knowledge_vectors_a
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX knowledge_vectors_b_hnsw
ON knowledge_vectors_b
USING hnsw (embedding vector_cosine_ops);
~~~

Query with partition key:

~~~sql
SELECT id, content
FROM knowledge_vectors
WHERE tenant_bucket = 'bucket-a'
  AND tenant_id = 'tenant-17'
ORDER BY embedding <=> :query_embedding
LIMIT 10;
~~~

PostgreSQL can prune partition B and search only within partition A. Verify with `EXPLAIN (ANALYZE, BUFFERS)`, as pruning depends on query expressions, parameterization, partitioning scheme, and PostgreSQL version.

### 6.3. Mapping from Spring AI

Spring AI provides `SearchRequest.filterExpression` to express metadata filters at the abstraction level:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(
                "tenantId == 'tenant-17' && status == 'ACTIVE'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

This expression alone does not prove a `tenant_bucket` column condition was added to SQL. With the default PGvector schema, metadata is typically stored in a single metadata column; if you want to partition by a dedicated attribute, design the schema and adapter/custom query so the partition key becomes an explicit column predicate. You may store `tenantBucket` in metadata for traceability, while still ensuring queries filter on the partition key column.

Never concatenate client-supplied tenants or filters directly into SQL. Obtain tenant identity from the server-side security context, validate values, and use parameter binding in custom queries.

## 7. Choosing partition keys and partition sizes

Partitioning can improve locality and shrink ANN scope, but the wrong partition key creates more overhead than benefit.

### 7.1. Partition key selection criteria

- Queries frequently constrain that key.
- The key has a moderate, stable cardinality.
- Data distribution is not overly skewed, or large partitions have dedicated handling.
- Business-meaningful and aligned with access boundaries.
- Reliably available to pass into queries.
- Operational plans exist for indexing, vacuuming, backing up, and migrating partitions.

### 7.2. Avoid mechanically partitioning every single tenant

Creating one partition per tenant can produce thousands or tens of thousands of partitions. This increases:

- Number of relations and indexes to manage.
- Planning and catalog lookup overhead.
- Migration, vacuum, analyze, and backup work.
- Risk of tiny partitions having too few vectors for ANN indexes to work well.
- Complexity when onboarding or removing tenants.

With many tenants, you can hash-partition by tenant ID into a fixed number of buckets. If large tenants have distinct workloads, isolate large tenants and group smaller tenants into shared buckets.

### 7.3. Partition skew

If one partition holds 70% of the corpus while others hold minor shares, partitioning fails to eliminate the large partition's bottleneck. Monitor:

- Vector count per partition.
- Growth rate.
- ANN index size.
- Per-partition Recall@K and latency.
- Query traffic distribution across partitions.

Do not evaluate partitioning solely by partition count. Inspect real data distributions and workloads.

## 8. Impact on HNSW and IVFFlat

### 8.1. HNSW

HNSW builds a multi-layer graph to search neighboring vectors. Common parameters:

- m: maximum links maintained per node across graph layers.
- ef_construction: candidate count evaluated during graph construction.
- ef_search: search breadth at query time.

When filters discard many candidates after ANN exploration, you may need wider search breadth or iterative scanning if supported by the backend. Raising `ef_search` can boost recall at the cost of higher latency and CPU.

With partitioning, each partition gets its own graph. Smaller partitions can lighten queries, but if a partition is too small or lacks variety, index/maintenance overhead may offer little benefit over an exact scan. Large or skewed partitions still require dedicated tuning.

### 8.2. IVFFlat

IVFFlat assigns vectors to inverted lists based on centroids. Queries scan a subset of lists controlled by `probes`. Filters can discard many candidates within a list; raising `probes` can uncover more valid vectors at higher cost.

Partitioning gives each partition its own vector set and centroids. Enough data is required to train meaningful lists. Undersized partitions can yield unstable clustering or too many lists relative to vector counts. After substantial data changes, re-evaluate the index and rebuild schedule.

### 8.3. No single universal configuration

| Condition | HNSW | IVFFlat |
|---|---|---|
| Filter retains a small fraction | Needs suitable search breadth/iterative scan | Can raise probes and inspect scanned list counts |
| Small partition | Consider exact scan if graph gives little benefit | Avoid creating too many lists relative to data |
| Large partition | Tune `ef_search` and index memory | Tune list count/probes to vector distribution |
| Frequently updated data | Monitor graph/index maintenance | Monitor drift and rebuild needs |
| High recall requirement | Increase search effort and benchmark | Increase probes or compare against exact baseline |

Exact parameters and filtering/iterative scan capabilities depend on pgvector or backend versions. Never copy configurations from another workload without re-measuring.

## 9. Metadata indexes and vector indexes solve two different problems

A vector index finds vectors near a query. A metadata index finds documents matching attribute conditions. The two index types complement each other.

### 9.1. B-tree for common filter columns

If `tenant_id` is a separate column:

~~~sql
CREATE INDEX knowledge_vectors_tenant_idx
ON knowledge_vectors (tenant_id);
~~~

B-trees suit equality and range comparisons on supported types. When queries include a partition key, partition pruning removes irrelevant partitions first; a B-tree inside the partition narrows rows further.

### 9.2. Indexes for JSONB metadata

If the schema uses JSONB:

~~~sql
CREATE INDEX knowledge_vectors_metadata_gin
ON knowledge_vectors
USING gin (metadata jsonb_path_ops);
~~~

GIN with `jsonb_path_ops` fits certain containment queries like `@>`. Not every JSON operator or adapter-emitted expression can use this index. For a field frequently filtered via equality, an expression index may fit better:

~~~sql
CREATE INDEX knowledge_vectors_status_idx
ON knowledge_vectors ((metadata ->> 'status'));
~~~

If the adapter's metadata column is `JSON` instead of `JSONB`, `GIN jsonb_path_ops` cannot be applied as-is. Verify the actual DDL and column type before creating indexes or designing a custom schema.

### 9.3. Avoid indiscriminate indexing

Every index adds storage footprint and write/update/delete overhead. Create indexes only for filters with clear frequency and benefit. Use `EXPLAIN (ANALYZE, BUFFERS)` to verify whether an index is actually used.

## 10. Partition fan-out and result merging

If a query does not specify a single partition key and must search multiple partitions, the system can query multiple partitions and merge results.

Example querying across three regions:

~~~text
Query
  -> Search partition A: fetch candidates
  -> Search partition B: fetch candidates
  -> Search partition C: fetch candidates
  -> Merge by distance/score
  -> Select global topK
~~~

Considerations:

- Latency may be bounded by the slowest partition under parallel fan-out.
- Enough candidates must be pulled from each partition so global topK is not starved.
- Partitions may have differing vector distributions and ANN quality.
- Scores/distances must use the same metric and convention to merge validly.
- Filters and permissions must be enforced consistently across all partitions.

If each partition returns too few candidates, global merging might miss a document that is closest overall in one partition yet missed locally by ANN. Benchmark global post-merge recall, not just per-partition recall.

## 11. Tenant security and ACLs with filters or partitions

Partitioning helps isolate data, but by itself it is not an authorization policy. If an application queries the parent table without a tenant condition, PostgreSQL can access multiple partitions.

Principles:

1. Tenant ID and ACLs must come from a server-authenticated identity.
2. Queries must include required partition key predicates and authorization filters.
3. Never trust arbitrary tenant IDs or filter expressions from a request body.
4. RLS (Row-Level Security), separate schemas/roles, or separate partitions can add defense-in-depth depending on architecture.
5. Any fetch of neighboring chunks, parent documents, or source content must enforce the same permissions.
6. Never post-filter out-of-tenant data in Java after reading it from the database.

If using Row-Level Security, verify the database role used by the connection pool, how tenant context is set, and the risk of context leaking across pooled connection reuse. Test RLS as an independent security boundary.

## 12. Measuring ANN quality on filtered subsets

The exact baseline must use the exact same eligible document set, query vector, and metric. Never compare tenant-filtered ANN against whole-corpus exact topK.

Let:

- \(G_K^F\): exact topK within the set matching filter F.
- \(A_K^F\): ANN results within the same filtered set F.

Filtered Recall@K:

\[
Recall@K_F = \frac{|A_K^F \cap G_K^F|}{|G_K^F|}
\]

If the eligible set has fewer than K documents, the denominator is the actual exact result count. Also report `result_count` and fill rate so missing data is not confused with ANN underfill.

### 12.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| Filtered Recall@K | Fraction of exact results recovered by ANN within the eligible set |
| Precision@K | Fraction of top results that are truly relevant and valid |
| Fill rate | Actual returned count divided by K |
| Candidate rejection ratio | Fraction of candidates discarded by the filter |
| p50/p95/p99 latency | Retrieval latency |
| Candidate count | Number of vectors/documents explored or processed |
| Partition fan-out | Number of partitions touched by a query |
| Index size | Storage footprint of vector and metadata indexes |
| Build/maintenance time | Time to create, update, and maintain indexes |

Filtered Recall@K evaluates ANN relative to exact search. Precision and relevance labels evaluate content quality. Neither replaces the other.

### 12.2. Benchmark matrix

Include at least these cases:

| Case | Retention ratio | Objective |
|---|---:|---|
| No filter | 100% | Full-corpus baseline |
| Common filter | High | Measure light filter overhead |
| Moderate filter | Roughly 10–50% | Measure impact on candidates |
| Highly selective filter | Below 1–5% | Measure underfill and recall under heavy filtering |
| Small tenant | Very low | Compare partition pruning vs. global ANN |
| Skewed partition | Uneven | Detect bottleneck caused by oversized partition |
| Zero-result query | 0% eligible | Confirm safe empty response |

These percentages are illustrative test buckets. Choose filter levels matching your corpus's real distribution.

### 12.3. Fair benchmarking

Hold constant:

- Same embedding model/version and query vector.
- Same corpus snapshot and vector dimensionality.
- Same metric and normalization.
- Same filter, tenant context, and ground-truth set.
- Same K.
- Same infrastructure, or document hardware differences explicitly.

Compare at least three setups:

1. Exact search within the eligible set.
2. ANN with filters and no partitioning.
3. ANN with partition pruning or partition-local indexes.

Measure both latency and recall after partition merging. When using over-fetch or iterative scans, record candidate budgets and parameters explicitly.

## 13. Design workflow for filters and partitioning

1. **Classify filters:** separate mandatory security filters from display filters.
2. **Measure metadata distribution:** retention ratios, cardinality, skew, and query frequency.
3. **Choose filter execution:** pre-filter, filter-aware ANN, or bounded post-filter depending on backend.
4. **Define partition key:** pick an attribute frequently present in queries with manageable cardinality.
5. **Size partitions:** avoid partitions that are too small, too large, or severely skewed.
6. **Build appropriate indexes:** vector indexes for ANN, B-tree/GIN/expression indexes for metadata where beneficial.
7. **Ensure queries include the partition key:** verify the planner performs partition pruning.
8. **Generate exact ground truth:** use the exact same filters and corpus snapshot.
9. **Benchmark ANN:** measure filtered recall, fill rate, latency, candidate count, and partition fan-out.
10. **Tune:** adjust `ef_search`, `probes`, iterative scan, over-fetch, or partition layout.
11. **Security test:** verify tenant/ACL isolation prevents cross-access.
12. **Operational monitoring:** watch skew, index growth, vacuum/analyze, query plans, and recall drift.

## 14. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Assuming `filterExpression` is always a physical pre-filter | Misjudges recall and performance | Check adapter, query plan, and benchmark |
| Fetching topK then post-filtering | Final results may underfill | Use pre-filter or bounded candidate expansion |
| Raising over-fetch without bounds | Latency, payload, and memory explode | Cap candidates and measure local match rates |
| Partitioning every tenant | Too many tiny partitions/indexes | Use buckets or selectively isolate large tenants |
| Partition key missing from query | Partition pruning does not trigger | Include the key in queries and inspect `EXPLAIN` |
| Storing partition key only in JSON metadata | Queries fail to map to partition key column | Use a dedicated column or custom adapter/query |
| Skewed partition data | One partition remains a bottleneck | Track vector counts and query distribution |
| IVFFlat partition too small | Unstable centroids/lists | Adjust list counts or use exact/HNSW instead |
| Measuring only whole-corpus recall | Hides underfill on small tenants | Measure filtered Recall@K per filter group |
| Merging partitions across mismatched metrics | Broken global ranking | Standardize metrics and distance conventions |
| Post-filtering tenants in Java | Unauthorized data enters the application | Enforce filters at database/partition/RLS level |
| Looking only at average latency | Misses tail latency | Measure p50/p95/p99 and concurrency |

## 15. Production checklist

- [ ] Security filters and display filters are classified separately.
- [ ] Pre-filter/post-filter semantics of adapter/backend are verified.
- [ ] Retention ratios of key metadata filters are measured.
- [ ] Exact ground truth exists within the same filter scope.
- [ ] Filtered Recall@K, Precision@K, and fill rate are measured.
- [ ] Candidate cap is enforced when over-fetching.
- [ ] Partition key appears in queries and partition pruning is confirmed.
- [ ] Partition sizes and skew are monitored.
- [ ] Each partition has an appropriate vector index or uses exact scan where sensible.
- [ ] Metadata indexes match actual column types and operators.
- [ ] Partition fan-out and global merge are benchmarked.
- [ ] Tenant/ACL isolation is enforced at the data boundary, not just post-filtered in application code.
- [ ] Query plans are inspected via `EXPLAIN (ANALYZE, BUFFERS)`.
- [ ] p50/p95/p99 latency, candidate counts, index sizes, and maintenance times are measured.
- [ ] Tests cover small tenants, highly selective filters, skewed partitions, and zero-result queries.

## 16. Key takeaways

- Metadata filters can starve ANN of candidates if applied after candidate exploration is capped.
- Filter selectivity should be clearly defined as the fraction of vectors retained; corpus-wide ratios do not always reflect ratios near a query.
- Pre-filtering finds topK inside the eligible set; post-filtering can underfill and requires bounded over-fetching when used.
- Partition pruning narrows data scope when queries include the partition key; metadata inside JSON does not automatically trigger pruning.
- Too many, too small, or skewed partitions raise management overhead and degrade ANN effectiveness.
- HNSW search breadth, IVFFlat probes, and iterative scans govern candidate exploration and require tuning alongside filters and partitions.
- Vector indexes and metadata indexes solve two separate parts of a query.
- Exact ground truth must share the same query vector, metric, corpus snapshot, and filter to compute filtered Recall@K.
- Tenant and ACL checks must be enforced at a trusted data boundary.

Metadata filters and partitioning must be designed together with your ANN strategy. By measuring on the exact eligible subset, confirming partition pruning, and benchmarking post-filter recall, engineering teams can organize data to retrieve complete results, keep latency within budget, and strictly protect access boundaries.

## References

- pgvector – Filtering and iterative index scans: https://github.com/pgvector/pgvector
- PostgreSQL – Table Partitioning: https://www.postgresql.org/docs/current/ddl-partitioning.html
- PostgreSQL – EXPLAIN: https://www.postgresql.org/docs/current/sql-explain.html
- Spring AI – Vector Store API: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
