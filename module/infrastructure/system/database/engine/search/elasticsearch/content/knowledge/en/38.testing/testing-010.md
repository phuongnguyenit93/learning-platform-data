# Setting Acceptance Criteria for Correctness, Quality, and Performance

An Elasticsearch query returning HTTP 200 is not enough to conclude a search feature works properly. Results may miss documents, rank poorly, miscount aggregation scopes, fail to surface updated data, or suffer steep latency spikes under concurrent traffic. A test pass that only verifies request success misses most of these defects.

Acceptance criteria define observable, measurable conditions for deciding whether an Elasticsearch feature meets requirements. Criteria must span three dimensions:

- **Correctness:** the system returns the right datasets, fields, ordering, aggregated numbers, and consistent state according to the defined contract.
- **Search quality:** results align with query intent, useful documents appear early enough in the list, and search behavior remains stable across a representative query set.
- **Performance:** the system meets committed latency, throughput, and resource usage targets under a clearly described load.

Criteria must tie back to specific use cases, test datasets, cluster configurations, and measurement methods. Statements like "search must be fast" or "results must be accurate" cannot serve as acceptance criteria because there is no way to prove they are met.

## 1. Writing verifiable acceptance criteria

Good criteria answer: which feature is tested, on which dataset, under which conditions, measured by which metric, and against what passing threshold.

### 1.1. Structure of a criterion

You can use the following structure:

| Component | What to describe |
|---|---|
| Target | API, index, alias, query, or ingest pipeline under test |
| Preconditions | Mapping, analyzer, data, permissions, and cluster state |
| Action | Specific request or sequence of operations |
| Expected outcome | Observable IDs, fields, ordering, aggregations, or state |
| Measurement | Assertion, metric, log, or evaluation report |
| Threshold | Minimum/maximum value or exact match condition |
| Environment | Elasticsearch version, node count, shards, replicas, and resources |
| Scope | Dataset, queries, load, and run duration |
| Evidence | Requests, responses, measurements, config versions, and relevant logs |

For example, "product search is fast" is too vague. Instead, write:

> With a 2-million-product test dataset, after ingestion and refresh complete on a 3-data-node cluster matching standard staging sizing, running the mixed search workload at 100 requests/second over a 20-minute steady-state window must achieve p95 latency ≤ 250 ms, p99 ≤ 500 ms, and request error rate < 0.1%.

Numbers in this example are illustrative thresholds. In a real project, base thresholds on product requirements, existing SLOs, and infrastructure baselines. Without documenting dataset, workload, and cluster configuration, measurements cannot be compared reliably.

### 1.2. Distinguishing requirements, acceptance criteria, and test steps

- **Requirement:** users can search products by name and product code.
- **Acceptance criterion:** searching by exact code must return exactly one product; searching by name must return relevant products meeting the agreed relevance evaluation threshold.
- **Test step:** send an exact-code query and verify ID and hit count; then run the name query suite and compute nDCG@10.

Requirements express goals. Acceptance criteria define passing states. Test steps specify the actions that produce evidence for those states.

### 1.3. Setting thresholds by criticality

Not every API needs the same threshold. Order-code lookups may demand exact results; full-text search may tolerate relative ordering as long as relevant items stay in the top K; analytics dashboards may allow approximate cardinality counts if business rules permit.

Categorize accordingly:

- **Must be exact:** access control, tenant isolation, identifiers, payment statuses, business counts requiring exact reconciliation.
- **Approximation permitted:** search ranking, vector ANN, `cardinality` aggregations, or estimated statistics where error margins are approved by product.
- **Time-bounded:** time until newly ingested data appears in search, reindex completion time, recovery time after node failures.
- **Load-bounded:** latency, throughput, error rates, and resource consumption under a specified workload.

Do not apply a uniform threshold across data with vastly different failure consequences. Suboptimal product recommendations have very different impact from leaking another tenant's orders.

## 2. Preparing test environments and data

Test results are only meaningful when environments and datasets are representative and reproducible.

### 2.1. Recording environment configuration

Every test report should record at least:

- Elasticsearch version and client version.
- Node count, node roles, and CPU, RAM, and heap sizing.
- Primary shard count, replica count, and shard allocation.
- Mappings, analyzers, normalizers, ingest pipelines, and templates.
- Queried aliases or data streams.
- Settings affecting search/indexing such as refresh interval, query cache, thread pools, and query limits.
- Dataset snapshot or version identifier.
- Cluster health, shard allocation, and background load status.

Never compare two benchmark runs if one ran on a 3-node cluster and the other on 1 node, or if shard counts, replicas, heap, and datasets changed without notation. Those differences can dwarf the effect of the code change being evaluated.

### 2.2. Building representative datasets

Datasets need both common records and boundary cases. For a product search system, include:

| Data group | Examples to include | Purpose |
|---|---|---|
| Common text | Everyday product names | Evaluate frequent queries |
| Rare text | Low-frequency names, domain jargon | Verify precision on niche items |
| Diacritics and Unicode | Accented/unaccented Vietnamese, special characters | Verify analyzers and normalization |
| Identifiers | SKUs, order codes, IDs | Verify exact matching |
| Missing fields | Missing descriptions, images, or optional attributes | Verify missing/`null` behavior |
| Boundary values | Zero price, huge numbers, boundary dates | Verify types and range queries |
| Nested relationships | Variant or attribute lists | Verify nested queries/aggregations |
| Multi-tenant | Identical names or codes across tenants | Verify filtering and data isolation |
| Duplicate-like data | Near-identical documents | Verify deduplication and ranking |
| Updated data | Documents updated repeatedly | Verify versioning and visibility lag |

Do not rely purely on random generation. Datasets must mirror realistic distributions: text lengths, field counts, missing-value rates, cardinalities, tenant skew, and update rates. Production data should only be used after scrubbing sensitive information and receiving organizational approval.

### 2.3. Building benchmark queries and relevance labels

To evaluate search quality, maintain a representative query set and labels indicating which documents are relevant to each query—commonly called relevance judgments or qrels.

Example:

| Query ID | Query | Relevant documents | Relevance ratings |
|---|---|---|---:|
| Q01 | tai nghe bluetooth | P100, P105, P108 | 3, 2, 1 |
| Q02 | SKU-A100 | P100 | 3 |
| Q03 | điện thoại pin lâu | P210, P215 | 3, 2 |
| Q04 | áo khoác chống nước | P330, P331 | 3, 2 |
| Q05 | sản phẩm không tồn tại | None | 0 |

A 0–3 scale works well: 0 is irrelevant, 1 is weakly relevant, 2 is relevant, and 3 is highly relevant. Assessors need consistent guidelines. With multiple assessors, measure agreement and adjudicate disagreements before using qrels as acceptance criteria.

Never generate ground-truth labels directly from Elasticsearch's current result ordering. Doing so turns the system under test into its own answer key.

### 2.4. Managing fixtures and reproducibility

Datasets, qrels, queries, mappings, and thresholds must be versioned. Reports must cite the exact version of every artifact. When benchmark datasets change, document the reason and re-establish baselines; never silently edit qrels to make a run pass.

For integration tests, create a fresh index per test run or include a run ID in index names. Clean up fixtures per lifecycle policy afterward. Avoid running tests on shared indices touched by other users or jobs.

## 3. Acceptance criteria for data and query correctness

Correctness must be verified from the moment data enters the index until the API returns results.

### 3.1. Mappings and field types

Criteria should cover:

- Identifier fields are mapped appropriately, usually as **keyword** when exact matching is needed.
- Text fields are mapped as **text** with purpose-built analyzers; multi-fields are created when both full-text search and exact filtering/sorting are required.
- Monetary amounts, quantities, and scores use suitable numeric types; avoid converting business decimals into imprecise types.
- Dates specify clear formats and consistent timezones.
- Nested fields are queried with `nested` queries when relationships within the same array element must hold.
- Dynamic mapping cannot infer inconsistent types on heterogeneous input.
- Required fields and reject/quarantine rules for malformed data are defined.

Inspect mappings with:

```http
GET /products-v1/_mapping
```

And check field type compatibility across multiple indices:

```http
POST /products-*/_field_caps?fields=product_id,name,name.keyword,price,created_at
```

A criterion might state: every backing index read through an alias must share compatible types for all sorted, filtered, and aggregated fields. If one index maps **price** as `keyword` and another maps it as `double`, range queries or aggregations can fail or yield inconsistent outcomes.

### 3.2. Analyzers and text normalization

Analyzers govern how text is tokenized and normalized. Therefore, verify both analyzer configurations and live query outputs.

Example analyzer check:

```http
POST /products-v1/_analyze
Content-Type: application/json

{
  "analyzer": "standard",
  "text": "Tai nghe Bluetooth chống ồn"
}
```

Criteria to verify:

- Input strings tokenize according to the chosen rules.
- Lowercasing, stemming, synonyms, and stopword rules yield expected results.
- Accented and unaccented Vietnamese strings behave according to product requirements.
- Tokenizers do not strip identifiers or meaningful characters.
- Analyzer changes do not break existing supported queries.

Do not assume stripping Vietnamese diacritics is always right. Accent-insensitive search can be helpful, yet it requires a dedicated analyzer or normalized field tested for term collisions and relevance impact. For instance, two distinct names may collapse into the same form once accents are stripped; criteria must define how ranking or display behaves in such cases.

### 3.3. Query results and filter conditions

For queries with deterministic answers, verify the returned ID set rather than only checking hit counts. Example:

```http
POST /products-v1/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "active": true } }
      ],
      "must": [
        { "term": { "sku": "SKU-A100" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Assertions should verify:

1. Only expected IDs appear.
2. Zero documents from other tenants appear.
3. Status, time, and authorization filters apply properly.
4. Required fields are present with accurate types/values.
5. Total hits match when exact counting is required.
6. Ordering is deterministic when sorting on the defined key.

When using **track_total_hits** with its default cap or a bounded limit, the response may return only a lower bound. When exact totals are required, enable exact counting in tests or assert the `total.relation`; never interpret a lower bound as an exact total.

### 3.4. Pagination and result stability

Pagination tests must ensure no documents are skipped or duplicated across pages. For offset pagination, test pages within supported limits and `index.max_result_window`. For large datasets, prefer PIT combined with **search_after**.

Example criteria:

- Union of IDs across all pages equals the expected ID set.
- Zero duplicate IDs appear across pages.
- Sorts include a deterministic tie-breaker when multiple documents share sort values.
- PIT contexts close upon completion and are not held longer than necessary.
- When a PIT expires, the application returns a handleable error and reinitializes pagination per the API contract.

Never test pagination on the first page alone. Sorting or tie-breaker defects typically appear only when multiple documents tie or when underlying data updates mid-pagination.

### 3.5. Aggregations and statistics

Verify aggregations on small datasets where answers can be calculated independently—for instance, product counts by status, daily revenue totals, or counts per category.

```http
POST /products-v1/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": { "tenant_id": "tenant-a" }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category.keyword",
        "size": 20
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
```

Verify:

- Buckets contain expected keys and document counts.
- Sums or averages match independent calculations.
- Aggregation filters match the intended business scope.
- Pipeline aggregations handle empty buckets and `null` values properly.
- Results are not silently truncated by `size` or bucket caps.

Some aggregations are approximate or distributed across shards. For example, **cardinality** estimates unique counts, and **terms** across shards can incur bucket-count error. If exact counts are required, pick an exact method or specify an acceptable error margin. For `composite` aggregations, paginate across all buckets via **after_key** rather than inspecting only the first page.

### 3.6. Ingest, updates, and deletes

Write-flow tests must verify:

- Valid documents index into the right index or alias.
- Invalid documents are rejected or routed to error handling per contract.
- Retrying the same event creates no duplicates.
- Stale events do not overwrite newer versions when external versioning is used.
- Bulk responses are inspected per item; HTTP 200 does not mean every item succeeded.
- Updates and deletes become visible within the committed consistency window.
- Tombstones or deletion policies prevent old data from resurrecting during event replays.

Elasticsearch is near-real-time. When tests need documents immediately searchable after indexing, use **refresh=wait_for** in tests or poll with a bounded timeout. Avoid forcing refreshes after every document in performance benchmarks, as that distorts behavior relative to normal operation.

## 4. Criteria for search quality and relevance

A syntactically valid result can still be unhelpful to users. Evaluating relevance requires representative queries, relevance labels, and ranking metrics.

### 4.1. Choosing the right metrics

| Metric | Meaning | Best suited when |
|---|---|---|
| Precision@K | Share of top-K results labeled relevant | Limiting irrelevant results is critical |
| Recall@K | Share of all relevant documents found in top K | Avoiding missed documents is critical |
| MRR | Average reciprocal rank of the first relevant result | Users typically click the first good match |
| nDCG@K | Graded ranking quality accounting for position | Multiple relevance grades and ordering matter |
| Zero-result rate | Share of queries returning zero hits | Tracking empty-result queries |
| Query success rate | Share of queries returning at least one acceptable result | Tracking baseline fulfillment |

Precision@K:

\[
Precision@K = \frac{\text{relevant results in top K}}{K}
\]

Recall@K:

\[
Recall@K = \frac{\text{relevant documents in top K}}{\text{total relevant documents}}
\]

MRR:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

Where \(rank_q\) is the position of the first relevant result for query \(q\). If no relevant result appears, that query contributes 0.

nDCG@K works well when relevance labels have multiple grades. It compares the discounted cumulative gain of the actual ordering against the ideal ordering; highly relevant documents appearing early contribute much more than weakly relevant ones.

Do not pick one metric for every product. A commercial search page may track both Precision@10 and Recall@50; an internal support lookup tool may prioritize Recall@20; autocomplete/quick-suggest may prioritize MRR.

### 4.2. Setting relevance thresholds

Example criteria for a search product:

- Mean nDCG@10 across the benchmark query set ≥ 0.82.
- Recall@50 ≥ 0.93.
- MRR drops by no more than 2% compared to the approved baseline.
- Zero-result rate on queries with known answers ≤ 1%.
- Exact-identifier queries always return the right document in rank 1.

These thresholds are examples only. Group queries by intent and set per-group thresholds. Never let a high-volume query group mask regressions in a smaller but business-critical query cohort.

### 4.3. Validating ranking changes

Whenever changing analyzers, synonyms, boosts, `function_score`, or `script_score`, run the exact same query set and qrels before and after the change. Reports should present:

- Overall metrics and per-intent-group metrics.
- Queries with major gains.
- Queries with regressions.
- Relevant documents pushed out of top K.
- Impact on query latency and CPU.

Never accept a change just because a handful of sample queries look better. Evaluate the entire benchmark query suite and inspect regressions.

### 4.4. Testing vector and hybrid search

For vector search, ANN results can differ from exact kNN results because approximate algorithms optimize speed. You can build a small query set, compute exact results as a baseline, and evaluate ANN using Recall@K.

For hybrid search, evaluate separately:

1. Lexical results.
2. Vector results.
3. Combined results after fusion or reranking.

Criteria must evaluate the final quality delivered to users. Do not assume hybrid is better merely because hit counts rise; added candidates may lower precision or push highly relevant documents downward.

## 5. Performance and scalability criteria

Performance must be evaluated under workloads resembling real usage. Running a lone query on a tiny index does not represent a multi-shard, multi-tenant system undergoing continuous updates.

### 5.1. Metrics to measure

| Metric | Interpretation | Role in acceptance |
|---|---|---|
| Throughput | Requests completed per second | Confirms processing capacity |
| p50 latency | Half of requests complete faster than this | Represents typical experience |
| p95 latency | 95% of requests complete at or below this | Exposes latency tail |
| p99 latency | 99% of requests complete at or below this | Tracks slowest requests |
| Error rate | Share of requests failing or timing out | Measures stability |
| Rejection rate | Share of requests rejected due to limits or overload | Detects saturation |
| CPU and heap | Compute and JVM memory consumption | Identifies node pressure |
| Disk I/O and merges | Read/write load and segment merge activity | Detects storage/indexing bottlenecks |
| Indexing lag | Delay from source until data becomes searchable | Evaluates freshness |
| Queues/rejected tasks | Queued and rejected thread pool tasks | Detects backpressure |

Never use mean latency as the sole metric. A few extremely slow requests can be hidden when most requests are fast. p95 and p99 surface tail latency.

### 5.2. Describing the workload

A workload specification must describe:

- Share of full-text, exact match, filter, aggregation, and vector/hybrid queries.
- Page size and returned hit counts.
- Read/write ratio and Bulk batch size.
- Tenant count and request distribution across tenants.
- Cardinality of aggregated fields.
- Target concurrency or arrival rate.
- Warm-up, steady-state, and soak durations.
- Cache model: cold cache vs. warm cache.
- Refresh frequency, rollovers, and background jobs.

If real traffic is 70% full-text, 20% filters, and 10% aggregations, a benchmark running only exact matches cannot represent production load.

### 5.3. Reproducible benchmark procedure

A benchmark run should follow this sequence:

1. Provision a cluster matching the documented configuration.
2. Load the exact dataset snapshot and wait for indexing to finish.
3. Wait for refresh, verify document counts, and check shard states.
4. Run warm-up to stabilize caches and the JVM.
5. Run the workload for the defined steady-state window.
6. Collect latency percentiles, throughput, errors, CPU, heap, disk, and rejections.
7. Repeat enough times to assess run-to-run variance.
8. Compare against the baseline under identical conditions.
9. Archive workloads, configurations, results, and version identifiers.

Do not mix data-loading time with search measurement windows if the goal is measuring query latency. To evaluate mixed load, explicitly define a concurrent read/write workload and report both indexing throughput and search latency.

### 5.4. Example performance thresholds

| Criterion | Illustrative threshold |
|---|---|
| Search p95 | ≤ 250 ms |
| Search p99 | ≤ 500 ms |
| Sustained throughput | ≥ 100 requests/second |
| Request error rate | < 0.1% |
| Rejections | 0 during steady state |
| Post-warmup heap | No continuous upward trend across GC cycles |
| Freshness | 99% of updates searchable within 5 seconds |
| Soak test | No unbounded upward trend in latency or heap |

These are examples for a specific system, not universal Elasticsearch standards. Derive thresholds from SLOs, hardware, dataset size, and feature criticality.

### 5.5. Load, stress, and soak testing

- **Load test:** run expected traffic to confirm the system meets SLOs.
- **Stress test:** push past expected traffic to identify saturation points and degradation behavior.
- **Spike test:** apply sudden bursts to test burst absorption.
- **Soak test:** sustain load over long periods to detect climbing heap, cache churn, merge backlogs, or resource leaks.

In stress tests, define acceptable overload behavior: controlled rejections, bounded timeouts, client retries with backoff, and cluster recovery once traffic drops. A cluster that never returns errors in a brief test yet fails to recover after high load still fails operational readiness.

## 6. Durability, freshness, and recovery criteria

Search indices typically mirror a source-of-truth system. Acceptance criteria must define visibility timelines and error-handling guarantees.

### 6.1. New-data visibility lag

Define clear timestamps:

- Source transaction commit time.
- Event emission time.
- Consumer processing time.
- Bulk item success time.
- Time document becomes searchable after refresh.

Freshness can be measured as:

\[
Freshness\ lag = t_{searchable} - t_{source\ commit}
\]

Example criterion: 99% of valid create/update events appear in search results within 5 seconds under normal load; p99 freshness lag ≤ 15 seconds under the defined peak workload.

Measuring from source commit captures the entire pipeline. Measuring only Bulk request duration ignores queue, consumer, and refresh delays.

### 6.2. Retries and partial failures

Test these scenarios:

- Bulk request times out after part of the batch has been processed.
- One item fails mapping inside a batch containing valid items.
- Consumer reprocesses the same event after a restart.
- An older event arrives after a newer event.
- Elasticsearch returns 429 due to overload.
- Connection drops while the client is sending a request.

Criteria must ensure failed items are classified, retries use backoff, DLQs capture failure reasons, duplicate events never corrupt data, and stale events never overwrite newer versions. Never check only the HTTP status of Bulk requests; inspect per-item outcomes.

### 6.3. Partial results and timeouts

When searches span multiple shards, responses can include failed or timed-out shards. Criteria must specify which endpoints may return partial results and which must return errors on incomplete data.

Examples:

- Autocomplete/suggestions may return partial results if the response clearly flags partial status.
- Financial reports or lookups requiring completeness may require all shards to succeed.
- On timeout, the application must return an appropriate status and message rather than treating a shard-incomplete response as full data.

Test by making shards unavailable in a test environment or simulating failures at the client layer. Verify both the Elasticsearch response and how the application maps it into the API contract.

### 6.4. Reindexing and alias cutover

Mapping or analyzer changes may require creating a new index and reindexing. Acceptance criteria should include:

- Post-reindex document counts match source counts and scope.
- No IDs are lost or duplicated under the read alias.
- Benchmark queries still pass correctness and relevance criteria.
- Freshness is maintained during delta synchronization.
- Alias cutover executes per plan with a tested rollback path.
- Old indices are deleted only after verifying health and retention policies.

Do not sign off merely because an alias points to the new index. Verify data integrity, queries, and latency after cutover.

## 7. Data protection and authorization testing

A search result can be accurate in content yet violate access scope. For multi-tenant systems, data isolation testing is a mandatory correctness criterion.

Cases to cover:

- Users of tenant A never see documents belonging to tenant B.
- Tenant filters apply across search, aggregations, suggest, and auxiliary endpoints.
- Aliases or index patterns never broaden access beyond granted scopes.
- User-supplied queries cannot bypass tenant conditions.
- API keys or roles grant only necessary read/write privileges.
- Sensitive fields are stripped from responses per field-level access contracts.

Isolation criteria are typically absolute: unauthorized documents in responses must equal 0. Never apply an error budget percentage to tenant isolation. Test both direct queries and application pathways, as the application layer often injects tenant filters.

## 8. Building a layered test suite

Not every criterion needs to run on a full cluster. Layering tests keeps feedback fast and manages cost.

| Test layer | Objective | Examples |
|---|---|---|
| Unit | Verify query-building logic, mapping contracts, and input normalization | DTOs, query builders, tenant filters |
| Component | Verify serializers, ingest pipelines, or adapters | Documents serialize to valid JSON |
| Integration | Verify real behavior with Elasticsearch | Mappings, analyzers, queries, aggregations, pagination |
| System/E2E | Verify end-to-end flow from API or source to search output | Ingest → refresh → search |
| Relevance evaluation | Evaluate ranking quality on qrels | nDCG@10, Recall@50, MRR |
| Performance | Verify load and resource behavior | Load, stress, spike, soak |
| Resilience | Verify timeouts, retries, shard failures, and recovery | Bulk partial failures, node restarts |

Unit tests can mock the client to verify query builders, but they do not prove analyzers or scoring work as intended. Behaviors relying on Elasticsearch require integration tests against a version aligned with deployment.

### 8.1. Separating exact data tests from relevance tests

Correctness tests usually have deterministic answers: ID A must be present, ID B must be absent, aggregation equals 7. Relevance tests permit multiple valid orderings and evaluate metrics over an entire qrels suite. Mixing the two makes assertions either too brittle or too loose.

### 8.2. Avoiding flaky tests

Common causes:

- Parallel tests sharing the same index.
- Querying search without waiting for refresh.
- Sorting without a tie-breaker.
- Randomly generated datasets without a fixed seed.
- Using current timestamps, shifting time-range boundaries.
- Asserting exact floating-point scores.
- Skipping post-test cleanup.
- Background jobs running on shared clusters.

Isolate indices, use fixed-seed fixtures, wait on refresh with bounded timeouts, and compare floating-point scores using reasonable tolerances. When ordering matters, assert business-defined ordering or relevance metrics rather than exact float scores.

## 9. Example acceptance criteria suite for product search

Suppose an application exposes a product search API synced from a database to Elasticsearch. An acceptance suite could look like:

| ID | Category | Criterion | Verification method |
|---|---|---|---|
| AC-01 | Correctness | Exact SKU returns exactly one product | Compare ID and total hits |
| AC-02 | Correctness | Returns only active products in current tenant | Assert every hit |
| AC-03 | Correctness | Price and time range filters match exact boundaries | Fixtures with boundary values |
| AC-04 | Correctness | Category aggregation matches independent count | Compare buckets and `doc_count` |
| AC-05 | Pagination | No duplicate or missing IDs across pages | Union page IDs vs. expected set |
| AC-06 | Freshness | 99% of updates searchable within 5 seconds | Measure source commit to search |
| AC-07 | Relevance | nDCG@10 meets approved threshold | Run versioned qrels |
| AC-08 | Relevance | Recall@50 meets approved threshold | Run benchmark query set |
| AC-09 | Performance | p95/p99 meet SLOs at target load | Standard workload load test |
| AC-10 | Performance | Error and rejection rates below threshold | Client metrics and node stats |
| AC-11 | Reliability | Bulk partial failures classified and retried properly | Fault injection |
| AC-12 | Isolation | Zero cross-tenant documents | Check both search and aggregations |

### 9.1. Concrete test case examples

**AC-01 — Exact SKU**

Given:

- Index contains product P100 with `SKU-A100`.
- Index contains product P200 with `SKU-A200`.
- Both documents belong to tenant A and are active.

When:

- Send exact-match query for `SKU-A100`.

Then:

- Only P100 appears.
- Total hits equal 1.
- Document has expected tenant and status.
- Request returns no shard errors or timeouts.

**AC-05 — Pagination**

Given:

- 2,500 documents exist within tenant A.
- Every document has a unique `entity_id`.
- Sort by `entity_id` using PIT.

When:

- Read sequential pages of 500 documents.

Then:

- Exactly 2,500 unique IDs returned.
- Zero duplicate IDs across pages.
- Resulting ID set equals the reference dataset.
- PIT closes after reading completes.

**AC-07 — Relevance**

Given:

- A qrels set of 100 queries with relevance labels per query.
- Versioned dataset, analyzers, and ranking configuration.

When:

- Execute the full query set against the search API.

Then:

- Compute nDCG@10 per query and mean across the set.
- Mean score meets acceptance threshold.
- No critical intent group drops below its own threshold.
- Report lists top regressed queries for review.

**AC-09 — Performance**

Given:

- Cluster and dataset match benchmark sizing.
- Workload blends full-text, filters, exact matches, and aggregations at documented ratios.
- System is warmed up.

When:

- Run target load over steady state.

Then:

- p95 and p99 stay within SLOs.
- Throughput meets target.
- Errors/rejections stay below thresholds.
- Heap, CPU, disk, and queues show no sustained saturation trend.

## 10. Measuring and archiving evidence

A criterion can only be signed off when evidence allows others to reproduce the measurement.

### 10.1. Evidence for correctness

Archive:

- Sanitized requests and responses.
- Expected ID sets vs. actual IDs.
- Mapping, analyzer, and pipeline versions.
- Source counts, target counts, and checkpoints.
- Per-item Bulk outcomes when testing ingestion.
- Failed assertions, query IDs, and relevant fixtures.

### 10.2. Evidence for relevance

Archive:

- Query set and qrels versions.
- Analyzer, synonym, and ranking configuration versions.
- Overall and per-intent-group metrics.
- Table of improved and regressed queries.
- Rules handling queries with zero relevant documents.

### 10.3. Evidence for performance

Archive:

- Workload scripts and seeds.
- Cluster and dataset configurations.
- Warm-up, steady-state duration, concurrency, and request rates.
- p50, p95, p99, throughput, and error rates.
- CPU, heap, GC, disk I/O, indexing pressure, thread pool queues/rejections, and shard distribution.
- Baseline, current results, and deltas.

If benchmarking with Elasticsearch Rally, archive the track, challenge, pipeline, flags, and summary report so future runs use identical workloads. Rally standardizes benchmarks, yet it does not define product SLOs; the project team must establish acceptance thresholds.

### 10.4. Result report

Reports can be stored in a structured format:

~~~json
{
  "run_id": "search-acceptance-2026-11-29-01",
  "environment": {
    "elasticsearch_version": "8.x",
    "cluster_nodes": 3,
    "dataset_version": "products-v4",
    "query_set_version": "product-search-qrels-v2"
  },
  "correctness": {
    "cases": 120,
    "passed": 120,
    "failed": 0
  },
  "relevance": {
    "ndcg_at_10": 0.86,
    "recall_at_50": 0.95,
    "mrr": 0.91
  },
  "performance": {
    "throughput_rps": 105,
    "p95_ms": 218,
    "p99_ms": 442,
    "error_rate": 0.0004
  },
  "decision": "PASS"
}
~~~

Values are illustrative. Real reports must include expected thresholds, workloads, measurement durations, and supporting evidence. Never mark `PASS` simply because numbers look good; compute decisions strictly from approved criteria.

## 11. Acceptance workflow and handling failures

A concise, repeatable workflow:

~~~mermaid
flowchart TD
    A["Finalize requirements and SLOs"] --> B["Write acceptance criteria"]
    B --> C["Version dataset, qrels, and workload"]
    C --> D["Prepare cluster and configuration"]
    D --> E["Run correctness and integration tests"]
    E --> F{"Correctness passed?"}
    F -->|No| G["Investigate data or query bugs"]
    G --> E
    F -->|Yes| H["Run relevance evaluation"]
    H --> I{"Relevance passed?"}
    I -->|No| J["Review analyzers and ranking"]
    J --> H
    I -->|Yes| K["Run load, stress, and soak"]
    K --> L{"Performance passed?"}
    L -->|No| M["Analyze queries, shards, and resources"]
    M --> K
    L -->|Yes| N["Archive evidence and sign-off decision"]
~~~

When a criterion fails:

1. Record the query, dataset, configuration, and timestamp to reproduce.
2. Categorize the failure: mapping, analyzer, query logic, relevance, freshness, cluster, or client.
3. Reproduce in an isolated environment.
4. Change one factor at a time during root-cause analysis.
5. Re-run affected tests and related regression suites.
6. Update baselines or thresholds only with an approved decision and clear rationale.

Never lower thresholds just to turn a build green. If requirements or infrastructure change, update criteria prior to running acceptance and keep a change log.

## 12. Pre-sign-off checklist

**Requirements and data**

- [ ] Every critical requirement has measurable criteria.
- [ ] Datasets, query sets, and qrels are versioned.
- [ ] Boundary cases, duplicates, missing/`null`, and multiple tenants are covered.
- [ ] Mappings, analyzers, pipelines, and aliases are documented.

**Correctness**

- [ ] IDs, fields, filters, and sorting match the contract.
- [ ] Pagination has zero missing or duplicate documents.
- [ ] Aggregations are reconciled against independent calculations.
- [ ] Bulk item failures, retries, updates, and deletes are tested.
- [ ] Freshness and partial-result behavior meet requirements.
- [ ] Tenant isolation has zero breaches.

**Search quality**

- [ ] Qrels are labeled by domain-qualified assessors.
- [ ] Relevance metrics match search intents.
- [ ] Regression evaluations run before and after analyzer or ranking changes.
- [ ] Vector/hybrid search has dedicated baselines and criteria.

**Performance and operations**

- [ ] Workloads represent real traffic.
- [ ] Benchmark clusters and datasets are fixed.
- [ ] Warm-up, steady state, and sufficient repetitions are executed.
- [ ] p95/p99, throughput, errors, and rejections meet SLOs.
- [ ] CPU, heap, GC, disk, queues, and shards are recorded.
- [ ] Stress/soak tests include outcomes and acceptable limits.

**Evidence**

- [ ] Reports archive requests, responses, and assertions.
- [ ] Configurations, data versions, and workloads are attached.
- [ ] Every failed criterion has an owner and remediation plan.
- [ ] PASS/FAIL decisions derive strictly from approved thresholds.

An Elasticsearch feature should be accepted only when data correctness, result relevance, and performance criteria all pass on a representative test suite. Clear criteria help teams catch regressions early, compare releases fairly, and justify sign-off decisions with reproducible evidence.
