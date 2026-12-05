# Threshold Too High, `topK` Too Small, or Filter Type Mismatch

A RAG query can return too few documents even when the vector store is already populated. Three common causes are a similarity threshold set too high, `topK` set too small, and a metadata filter that does not match the actual stored data types. These errors are easily mistaken for poor embeddings or missing corpus documents, because the outward symptoms are all an empty retrieval list, missing evidence, or an incomplete answer.

In Spring AI, diagnose the three parameters in an observable order: first inspect candidates and scores from the vector store; next inspect the impact of threshold and `topK`; finally inspect the filter expression, field names, and stored metadata types. Changing all three at once makes it hard to isolate the root cause. With multi-tenant data, never disable permission filters in production to "see if anything comes back"; use an isolated test corpus and a simulated principal instead.

## 1. Identifying the Three Error Categories

| Symptom | Possible Cause | Signal to Look For |
|---|---|---|
| No results or only one result returned | Similarity threshold too high | Candidates have scores below the threshold despite relevant content |
| Results returned, but required passages are missing | `topK` too small | Relevant evidence sits beyond position K |
| Query returns no documents even after removing threshold | Wrong filter field, type, or logic | Same query returns results with a valid test filter or no filter in a test corpus |
| Only certain tenants or document types fail | Inconsistent metadata | Chunks lack tenant/version/status or store values with a different type |
| Result count changes after switching vector stores | Pre-filter/post-filter or score mapping differences | Adapters/providers handle filters, thresholds, and `topK` differently |
| Retrieval is sufficient, yet answer still lacks info | Context budget, reranker, or deduplication | Documents were dropped after the vector search step |

The three parameters interact. Thresholds may filter candidates before or after the backend selects `topK`; filters may be applied before or after search depending on the provider. Consequently, the final result count does not necessarily equal `topK`.

## 2. Understanding `topK` and Similarity Threshold Properly

`topK` is the maximum number of results a retrieval request wants to receive. If `topK` is 3, the system cannot return evidence at rank 4 or lower even if that document is relevant. In pipelines with a reranker, candidate `topK` usually must be larger than final `topK` so the reranker has enough options.

Similarity threshold is a cutoff for filtering results by similarity or relevance score provided by the adapter. Higher thresholds are generally stricter, but how scores are computed and converted from the vector database's metric depends on the adapter. Do not assume raw cosine distance, inner product, or scores across all providers share the same direction or scale.

| Parameter | Too Low / Too Small | Too High / Too Large |
|---|---|---|
| Threshold | Many weak results, increased context noise | Drops valid evidence, empty context |
| `topK` | Missing evidence, low recall | Many noisy documents, wasted tokens and latency |
| Candidate depth before reranker | Reranker lacks strong candidates | Increases reranking and processing cost |
| Final `topK` after reranker | Insufficient evidence for multi-part questions | Context may exceed token budget |

Do not pick a threshold just because one example has a score of 0.8 or 0.9. Examine the score distribution of queries with relevance labels, check the specific adapter, and evaluate precision/recall across different thresholds.

## 3. Starting Diagnosis with a Reproducible Query

Pick a query known to have matching documents in the corpus. Record the following details before changing configuration:

- Original query and transformed query if any.
- Authenticated tenant/principal and security scope.
- Corpus/index generation and embedding model version.
- Retriever/vector store adapter and version.
- Server-constructed filter expression.
- `topK`, similarity threshold, and candidate depth.
- Returned results list, source ID/version, chunk ID, and scores if provided by the adapter.
- Document counts after each step: filter, threshold, rerank, and context selection.

A fixed query makes runs comparable. Do not use an ambiguous question or change phrasing between attempts, because query rewriting and embeddings will alter the results.

Example diagnostic sheet:

| Attribute | Value to Record |
|---|---|
| `query_id` | `retrieval-debug-017` |
| `query` | "What conditions must be met before the service receives traffic?" |
| `tenant` | `tenant-test` |
| `index_generation` | `kb-test-2026-11-28` |
| `embedding_model` | `embedding-v3` |
| `filter` | `tenant_id == tenant-test AND status == PUBLISHED` |
| `threshold` | `0.78` |
| `topK` | `3` |
| `returned_count` | `0` |
| `expected_source` | `deployment-guide@v4` |

The values in this table are illustrative fixtures. Use synthetic IDs in test logs; never record raw queries, source text, or sensitive user identifiers in metric labels.

## 4. Isolating the Threshold Before Changing `topK` and Filters

First check retrieval on a controlled test corpus using a valid filter and a sufficiently wide `topK`. Lower the threshold to the baseline per the adapter's contract to observe candidates, then raise it incrementally and record both result counts and quality.

Example Spring AI configuration:

```java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(20)
    .similarityThreshold(0.0)
    .filterExpression(filterExpression)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
```

This is an illustrative diagnostic baseline using the `SearchRequest` API; confirm the threshold meaning and score mapping of the exact Spring AI adapter/provider in use. Some vector databases return distance, while some adapters normalize it into a similarity score. Do not compare scores directly across two providers without verifying the conversion.

If the baseline returns relevant candidates while the current threshold configuration does not, the threshold is a highly likely cause. If the baseline still returns no candidates, investigate filters, index, embeddings, and query next instead of endlessly lowering the threshold.

### Threshold Sweep Table

Run the same query, index, filter, and `topK`, varying only the threshold:

| Tested Threshold | Result Count | Relevant Result Count | Observation |
|---:|---:|---:|---|
| 0.00 | 20 | 8 | Broad candidate pool for inspection |
| 0.45 | 16 | 8 | Retains full evidence, includes noise |
| 0.60 | 11 | 7 | Potentially suitable after further evaluation |
| 0.75 | 3 | 2 | One critical piece of evidence was dropped |
| 0.88 | 0 | 0 | Threshold too strict for this query |

These figures only illustrate how to read results, not a universal threshold recommendation. Evaluate across many queries and intent groups; a threshold suited to definitional questions may be too high for long, multilingual, or troubleshooting queries.

## 5. Choosing Thresholds Using Evaluation Data

Thresholds should be chosen on a development/validation set with relevance judgments. For each query, run retrieval at multiple thresholds and compute metrics:

- Recall@k or Evidence Recall@k to verify required documents are retained.
- Precision@k to measure noise in the list.
- MRR/nDCG to measure the ranking position of relevant results.
- Empty-result rate to detect queries losing all candidates.
- Context token count and latency to evaluate cost.

Do not optimize precision by raising the threshold to the point of dropping critical evidence. In RAG, false negatives can leave the model without grounding to answer; false positives can inject noisy documents into the prompt. Choose the trade-off based on risk level and question type.

Report metrics by slice:

| Query Group | Why Split |
|---|---|
| Short/definitional questions | Queries typically carry direct semantic signal |
| Long/multi-condition questions | Embeddings may dilute focus |
| Error codes/APIs/identifiers | Exact token or keyword search may matter more than similarity |
| Vietnamese and multilingual | Embedding quality and normalization may differ |
| Conversational follow-ups | Query rewriting and history affect scores |
| Multi-source questions | Require broad evidence rather than just one top result |

If groups exhibit different score distributions, one global threshold may be unsuitable. Consider per-query-type or per-retriever thresholds, keeping the policy simple, tested, and explainable.

## 6. Diagnosing `topK` Too Small

If retrieval returns one or two valid results yet the answer still lacks information, check whether the required evidence lies beyond `topK`. Increase `topK` in a test environment while keeping threshold and filters fixed, and observe the rankings.

Example:

| `topK` | Relevant Results in List | Sufficient Required Evidence? |
|---:|---:|---|
| 2 | 2 | No, missing the rollback passage |
| 5 | 4 | Yes, covers the main conditions |
| 10 | 6 | Yes, though adds less relevant documents |
| 20 | 7 | Small coverage gain, noisier context and more tokens |

If increasing `topK` surfaces chunks with the required evidence, the initial `topK` was too small. If results are still missing, query transformation, filters, embeddings, or the index may be at fault.

### Distinguishing Candidate `topK` and Final `topK`

In a pipeline with a reranker, configure two limits:

- Candidate `topK`: number of results the retriever passes to the reranker.
- Final `topK`: number of documents selected after reranking to place into context.

For example, candidate `topK` 30, final `topK` 6. If candidate `topK` is only 3, the reranker cannot pick a strong chunk sitting at rank 4. If final `topK` is too large, context can exceed the token budget and degrade generation quality.

Do not merely raise `topK` to fix every issue. When raising it, monitor context tokens, latency, reranking cost, and duplication levels. Deduplicate chunks from the same source and prioritize evidence diversity when questions span multiple parts.

## 7. Checking Filter Field Name or Data Type Mismatches

Metadata filters frequently cause empty results even when vector search can locate relevant content. The cause usually lies in field names, data types, values, or expression logic.

Example actual metadata:

```json
{
  "tenant_id": "tenant-a",
  "status": "PUBLISHED",
  "revision": 12,
  "is_public": true,
  "published_at_epoch": 1795824000
}
```

Filters must use the exact names and types:

| Field | Actual Type | Example Valid Condition | Error-Prone Condition |
|---|---|---|---|
| `tenant_id` | String | `tenant_id == "tenant-a"` | `tenant_id == tenant-a` without quotes |
| `status` | String | `status == "PUBLISHED"` | `status == true` |
| `revision` | Number | `revision >= 12` | `revision >= "12"` |
| `is_public` | Boolean | `is_public == true` | `is_public == "true"` |
| `published_at_epoch` | Number | `published_at_epoch >= 1795824000` | Comparing against ISO string when field is numeric |

A field may be stored as a string in the vector store even though the application originally built the metadata as a number. Inspect the schema and actual values written to the backend, not only the `Document` object prior to indexing.

### Common Data Type Errors

- Integers stored as strings: `"12"` instead of `12`.
- Booleans stored as strings: `"true"` instead of `true`.
- Timestamps inconsistently stored as epoch seconds, epoch milliseconds, or ISO-8601 strings.
- A field stored as `null` on some documents and omitted on others.
- Tags stored as a list at source but flattened into a comma-separated string.
- Inconsistent metadata names: `tenantId`, `tenant_id`, and `tenant`.
- Status values differing in letter case: `PUBLISHED`, `Published`, `published`.

Do not rely on automatic backend type coercion. Conversion behavior can differ across providers or versions and can cause queries to fail or miss matches.

## 8. Using `FilterExpressionBuilder` to Avoid Arbitrary String Concatenation

Spring AI supports representing filters via `FilterExpression` and `FilterExpressionBuilder`. Using the builder with typed values makes code readable and reduces quoting/formatting errors when constructing conditions.

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filterExpression = new FilterExpressionBuilder()
    .eq("tenant_id", tenantId)
    .and()
    .eq("status", "PUBLISHED")
    .and()
    .eq("is_public", true)
    .and()
    .gte("revision", 12)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(15)
    .similarityThreshold(0.0)
    .filterExpression(filterExpression)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

This example illustrates the intended data types. Check imports/packages and supported operators in your exact Spring AI version and vector store adapter. Not every backend supports every operator or every metadata type. If the backend does not support an expression, the adapter may throw an error or limit filtering capabilities.

Never concatenate user-supplied values directly into a filter expression string. Tenant and ACLs must come from the server-side security context; business query values must be schema-validated. A filter builder does not replace authorization.

## 9. Checking Field Names, Operators, and `AND`/`OR` Logic

A filter may be syntactically valid yet logically wrong:

```text
tenant_id == "tenant-a" AND status == "PUBLISHED" OR is_public == true
```

Without parentheses, `AND`/`OR` grouping depends on parser/backend precedence. The expression above could let public documents from another tenant leak into results if the policy intends `tenant-a` in all cases.

Explicitly parenthesize grouped conditions:

```text
(tenant_id == "tenant-a") AND
(status == "PUBLISHED" OR is_public == true)
```

This is purely a logic example; for multi-tenant data, never allow an `OR` branch to expand beyond tenant scope unless policy explicitly permits cross-tenant public sharing. Include negative tests confirming a `tenant-b` document never appears.

Additional checks:

- Is the field indexed/filterable in the backend?
- Are the field name and casing exact?
- Are `eq`, `in`, `gte`, and `lte` operators supported by the adapter?
- Do list/array values match the schema and operator?
- Does the expression use parentheses whenever mixing `AND`/`OR`?
- Does the field exist on every chunk or only on the original `Document`?
- Is the filter applied before retrieval or after retrieval?

## 10. Distinguishing Pre-Filter and Post-Filter

Some vector stores apply metadata filters before vector search; some implementations fetch candidates first and filter afterward. Exact behavior depends on the backend, index, and adapter.

| Application Mode | Impact |
|---|---|
| Pre-filter | Searches only among documents satisfying the conditions; can return a full `topK` within that scope if enough data exists |
| Post-filter | Searches candidates globally and then discards non-matching documents; final results may be fewer than `topK` even when valid documents exist outside the candidate pool |

Post-filter example: vector search takes 10 candidates across the entire corpus; only 2 belong to the current tenant, leaving 2 results. Meanwhile, many more documents for the current tenant may rank slightly lower and miss the candidate pool.

Never drop permission filters to boost result counts. Verify the provider supports pre-filtering properly, raise candidate depth within the filtered scope, or use an appropriate backend/query strategy. If filtering runs in the application after retrieval, ensure unauthorized data never enters prompts, logs, or caches.

## 11. Checking Metadata on the Indexed Chunks Themselves

Metadata can be right on the source `Document` yet get lost or altered after chunking, mapping, serialization, or ingestion retries.

For a test source, verify:

1. The input `Document` has `tenant_id`, `source_id`, `source_version`, `status`, and all required filter fields.
2. After the splitter, every chunk retains mandatory source metadata.
3. After the writer, the backend stores the right data types and field names.
4. After reading back or querying metadata, values remain intact.
5. When updating a source, old chunks are deleted or marked inactive per the version policy.

Do not inspect only a single chunk. A long document may have complete metadata on the first chunk while subsequent chunks miss fields due to a custom transformer or writer mapping.

Example metadata test at the chunking step:

```java
@Test
void everyChunkRetainsTypedFilterMetadata() {
    Document source = new Document(longText(), Map.of(
        "tenant_id", "tenant-a",
        "status", "PUBLISHED",
        "revision", 12,
        "is_public", true
    ));

    List<Document> chunks = splitter.apply(List.of(source));

    assertThat(chunks).isNotEmpty();
    assertThat(chunks).allSatisfy(chunk -> {
        Map<String, Object> metadata = chunk.getMetadata();
        assertThat(metadata.get("tenant_id")).isEqualTo("tenant-a");
        assertThat(metadata.get("status")).isEqualTo("PUBLISHED");
        assertThat(metadata.get("revision")).isInstanceOf(Number.class);
        assertThat(metadata.get("is_public")).isEqualTo(true);
    });
}
```

This tests splitter output. You also need an integration test against the vector store to confirm metadata types are not altered during serialization or index writes.

## 12. Step-by-Step Root Cause Isolation Workflow

Run this in a test corpus or safe environment containing synthetic data:

1. Run the query with a valid filter, baseline threshold, and wide `topK`; record candidates and scores.
2. Keep query/filter/`topK` fixed, vary threshold to see which results are dropped.
3. Restore baseline threshold, keep filter fixed, and vary `topK` to see whether evidence lies beyond the cutoff.
4. Keep query/threshold/`topK` fixed, test each filter field individually.
5. Compare the filter builder against an equivalent filter expression string if the adapter supports both.
6. Inspect metadata types stored in the backend, not only inside Java objects.
7. Check pre-filter/post-filter behavior and provider candidate pool limits.
8. Rerun the full pipeline including reranker and context selection to pinpoint which step drops documents.

Do not run unfiltered queries on live production data to investigate tenant bugs. If an unfiltered baseline is needed, use only a test collection containing synthetic data, free of sensitive information, and disconnected from production sources.

## 13. Quick Diagnostic Matrix

| Observed Outcome | Likely Cause | Next Step |
|---|---|---|
| Baseline without filter has results; adding filter returns empty | Wrong filter field/type/value or logic | Inspect backend metadata and test each condition |
| Baseline threshold has results; current threshold returns empty | Threshold too high or score mapping differs from assumption | Inspect score distribution and calibrate on validation |
| Raising `topK` surfaces missing evidence | Initial `topK` too small | Increase candidate depth under control, evaluate cost/context |
| Vector search has results, empty after reranker | Reranker threshold or wrong score mapping | Log candidates and scores before/after rerank |
| Filter works on one provider but fails on another | Adapter/operator/type/pre-filter differences | Write contract tests per backend |
| Some chunks lack tenant/status | Metadata not inherited or writer mapping error | Fix ingestion, reindex, and check coverage |
| Retrieval has results, context is empty | Context selector/token budget/allow-empty policy | Count documents after each augmentation step |
| Cache hit returns stale results | Cache key missing ACL/index/pipeline revision | Fix key, invalidation, and re-authorization |

## 14. Example Regression Test for Threshold and `topK`

Use a small qrels set with expected source/chunk IDs to ensure configuration changes do not drop critical evidence.

```java
@Test
void thresholdAndTopKKeepRequiredEvidence() {
    SearchRequest request = SearchRequest.builder()
        .query("What are the conditions before receiving traffic?")
        .topK(10)
        .similarityThreshold(0.0)
        .filterExpression(testTenantFilter())
        .build();

    List<Document> results = vectorStore.similaritySearch(request);
    Set<String> sourceIds = results.stream()
        .map(doc -> (String) doc.getMetadata().get("source_id"))
        .collect(Collectors.toSet());

    assertThat(sourceIds).contains("deployment-guide");
}
```

The test above only verifies that the mandatory source appears at baseline. A separate test should check that the active production threshold/`topK` configuration also retains evidence. If tests only use threshold 0.0, they will miss an overly strict production threshold.

For thresholds, run a labeled query set and assert metrics fall within acceptable bounds. Avoid asserting exact raw scores from a backend if score mapping is unstable across versions; instead, verify rankings, relevant results, and metrics on a pinned provider/version.

## 15. Testing Filters with Strictly Typed Data

Create a fixture containing documents for `tenant-a` and `tenant-b`, `PUBLISHED`/`DRAFT` statuses, numeric revisions, and boolean `is_public`. Verify:

| Query Filter | Expected Result |
|---|---|
| `tenant-a AND PUBLISHED` | Only published documents for `tenant-a` |
| `tenant-a AND revision >= 10` | Only `tenant-a` documents with numeric revision >= 10 |
| `tenant-a AND is_public == true` | Only public documents within `tenant-a` if policy requires tenant isolation |
| `tenant-b` | Never appears in results for a `tenant-a` principal |
| `status == "published"` | Does not match `PUBLISHED` if backend compares case-sensitively |
| `revision >= "10"` | Rejected or no match if field is Number; do not rely on implicit casts |

If the application permits shared public documents across tenants, model that with an explicit policy and test it separately. Never use a loose `OR` branch that lets public documents bypass status, source, or other constraints.

## 16. Handling Empty Retrieval Results

Do not let the model fabricate an answer when context is empty or all candidates were filtered out. When retrieval finds no evidence:

- State clearly that the current knowledge base does not provide enough evidence.
- Optionally ask the user to clarify the query if the question is ambiguous.
- Optionally suggest other sources or scopes only if the user is authorized to access them.
- Log reason codes such as `NO_CANDIDATES`, `FILTER_NO_MATCH`, `THRESHOLD_REJECTED`, or `INDEX_NOT_READY`.
- Never automatically drop tenant/ACL filters or lower production thresholds without policy approval.
- Never mask a retrieval failure using stale context caches or answer caches.

In Spring AI, the context augmenter can be configured to handle empty context per policy. Decide explicitly whether the application refuses generation, returns an insufficient-data message, or uses a controlled fallback. Never allow a confident answer generated from chat history or parametric knowledge when the product requires grounded answers.

## 17. Observing Retrieval for Faster Future Root Cause Analysis

Record stage-by-stage metrics rather than logging only the final total count:

| Metric/Log Field | Meaning |
|---|---|
| `retrieval_candidate_count` | Candidates from vector/keyword store |
| `retrieval_after_filter_count` | Candidates after filter if measurable separately |
| `retrieval_after_threshold_count` | Results after threshold |
| `retrieval_after_rerank_count` | Results after reranker |
| `context_document_count` | Documents actually placed into context |
| `requested_top_k` / `candidate_top_k` / `final_top_k` | Cutoffs at each layer |
| `threshold_config` | Threshold and adapter/config version |
| `filter_schema_version` | Metadata/filter policy version |
| `empty_result_reason` | Empty-result reason per stage |
| `score histogram` | Score distribution normalized per adapter |
| `query/index/pipeline version` | Result reproducibility |

Do not place raw queries, source text, or high-cardinality tenant IDs or user IDs in metric labels. Use trace IDs and pseudonymized identifiers in restricted-access logs. For scores, explicitly record the provider, metric, and adapter version so readers do not compare incompatible scales.

## 18. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting a high threshold from one sample query | Many query groups return empty | Select thresholds on labeled validation data |
| Assuming all vector store scores share one scale | Wrong threshold chosen | Check adapter/provider score mapping |
| Setting `topK` equal to final context count | Reranker lacks strong candidates | Separate candidate `topK` from final `topK` |
| Raising `topK` without tracking tokens | Context bloated, higher latency/cost | Measure context budget and rerank/deduplicate |
| Filter compares number with string | No match or backend error | Standardize metadata schema and test types |
| Metadata field missing on some chunks | Only part of a document is retrieved | Validate metadata before writer and reindex |
| `OR` bypasses tenant condition | Cross-tenant leakage | Use parentheses and per-tenant negative tests |
| Building filter strings from concatenated input | Quoting errors or filter injection | Use expression builders and validate values |
| Testing only `Document` objects before indexing | Misses backend serialization type changes | Integration tests reading/querying actual metadata |
| Disabling production filters to debug | May retrieve unauthorized data | Use isolated fixtures and test principals |
| Not separating empty retrieval from empty context | Investigates the wrong layer | Count documents after each pipeline step |

## 19. Controlled Remediation Workflow

1. Select a query and corpus fixture with expected results.
2. Record principal, tenant, index generation, embedding version, filter, threshold, and `topK`.
3. Run a safe baseline with a valid test filter and baseline threshold to observe candidates.
4. Vary threshold alone, measuring count and relevance of dropped candidates.
5. Restore threshold, vary `topK` alone, and inspect evidence beyond the cutoff.
6. Verify each filter field, operator, data type, and `AND`/`OR` logic.
7. Verify metadata after chunking and after writing to the vector store.
8. Check pre-filter/post-filter behavior alongside adapter/provider behavior.
9. Rerun reranker/context selection and measure documents actually entering the prompt.
10. Choose threshold/`topK` on the validation set, record the pipeline version, and add regression tests.
11. Deploy as a canary, monitoring empty-result rate, recall, latency, tokens, and cost.
12. Preserve tenant/ACL enforcement in all runs; never drop permission filters as a production diagnostic technique.

## 20. Checklist Before Concluding the Fix Is Complete

- Query is reproducible and corpus/index snapshot is pinned.
- Scores are interpreted according to the exact adapter/provider and vector metric.
- Threshold is selected from validation data, not a single example.
- Candidate `topK` and final `topK` are configured separately when a reranker exists.
- Metadata field names, types, values, and index schema match the filter.
- Filter expressions use explicit parentheses and clear `AND`/`OR` tests.
- Tenant/ACL filters are constructed from server-side security context.
- Metadata is accurate across all chunks and in the actual vector store.
- Pre-filter/post-filter behavior has been verified.
- Result counts after retrieval, threshold, rerank, and context selection are observed separately.
- Empty context does not produce ungrounded answers.
- Regression tests cover thresholds, `topK`, typed filters, and cross-tenant negative cases.

Threshold, `topK`, and metadata filters can all alter RAG's evidence set. Isolate each factor using a reproducible query, observe results at every stage, and verify metadata persisted in the vector store. Calibrate using a labeled evaluation set while preserving tenant and ACL enforcement in every environment.

## References

- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI API — SearchRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
