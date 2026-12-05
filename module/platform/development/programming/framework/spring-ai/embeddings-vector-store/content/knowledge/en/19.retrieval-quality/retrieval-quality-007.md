# Analyzing Bad Results Caused by Data Sources, Chunking, Models, or Filters

When a question returns wrong documents, misses the right document, or yields zero results, the cause usually lies in one of several layers of the retrieval pipeline. The source document may not have been ingested or may be outdated; the parser may have dropped content; chunking may have separated conditions from the answer; the embedding model may represent domain terminology poorly; a metadata filter may have excluded valid documents; or an approximate nearest neighbor index may have missed relevant candidates.

If multiple settings change at once, the development team cannot tell which change fixed the issue. A reliable approach starts from a confirmed failing query, traces each layer using data and independent checks, and changes one variable per experiment. With Spring AI, `EmbeddingModel` and `VectorStore` provide the core abstractions; the application must add traceability across sources, chunks, models, filters, and index configurations to explain why a result was returned or omitted.

This lesson presents an evidence-based diagnostic workflow to distinguish data source errors, parse/chunking errors, embedding model errors, filter errors, and index/ranking errors. The goal is to fix the true root cause and verify the outcome with a reproducible query.

## 1. Defining the retrieval failure precisely

Before investigating, describe the failure with a concrete case. Saying “search is bad” is insufficient for diagnosis. Record:

- The verbatim query received by the system.
- User, tenant, access permissions, and query timestamp (using appropriately protected identifiers).
- Metadata filters, `topK`, similarity threshold, and retrieval parameters.
- The corpus snapshot or generation being queried.
- Embedding model ID/revision used for documents and queries.
- Ranked list of returned documents/chunks.
- Documents or evidence that domain experts confirm should have appeared.
- Specific expectation: missing right document, wrong document returned, wrong version, wrong tenant, or poor ranking.

Classify the symptom before hunting for root causes:

| Symptom | First diagnostic question |
|---|---|
| No results | Does the corpus contain eligible documents? Did filters or threshold drop everything? |
| Results returned but right document missing | Was the document ingested and chunked properly? Did the model/index retrieve it? |
| Right document is in `topK` but ranked too low | Is there an issue with ranking, model, or chunk context? |
| Outdated document prioritized | Were source, version, status, or effective date updated properly? |
| Another tenant's document appears | Is a filter or authorization boundary missing or misapplied? |
| RAG answer is wrong despite good retrieval | Is context complete, or were chunks truncated, disordered, or contradictory? |

Distinguish retrieval errors from generation errors. If all right documents were returned properly yet the generative model ignored or misinterpreted them, investigate prompts, context assembly, and generation. This lesson focuses on finding and ranking documents before they enter the context.

## 2. Modeling the pipeline to isolate layers

A typical retrieval flow can be broken into layers:

```mermaid
flowchart TD
    A["Document source"] --> B["Read, parse, OCR, and normalize"]
    B --> C["Chunking and metadata attachment"]
    C --> D["EmbeddingModel generates document vectors"]
    D --> E["VectorStore and vector index"]
    Q["User query"] --> Q1["Normalization / query rewrite if any"]
    Q1 --> Q2["EmbeddingModel generates query vector"]
    Q2 --> F["Search + metadata filter"]
    E --> F
    F --> G["Ranking / reranking / post-processing"]
    G --> H["Context for RAG"]
```

A defect in one layer can mimic symptoms of another. For instance, failing to find a document might stem from failed ingestion, a broken filter, an overly high threshold, or a model failing to rank it into `topK`. Therefore, inspect from the data source forward toward search results rather than immediately swapping models.

A helpful rule separates two questions:

1. **Does the document exist within the dataset this request is permitted to search?** This checks source, ingestion, version, and permissions.
2. **If it exists and is permitted, does retrieval include it in the candidate set and rank it high enough?** This checks chunking, embeddings, filters, index, and ranking.

## 3. Gathering evidence before changing configurations

Every investigation should produce a diagnostic record. Example:

| Attribute | Illustrative value |
|---|---|
| `queryId` | `q-credential-rotation-01` |
| Query | “Service cannot connect to database after password change, what should be done?” |
| Corpus generation | `knowledge-v12` |
| Model | `embedding-model-a@revision-3` |
| Chunking config | `chunk-v4` |
| Filter | `tenantId=tenant-a AND status=PUBLISHED` |
| `topK` | 10 |
| Threshold | 0.70 |
| Expected document | `doc-credential-rotation` |
| Observed result | `doc-postgresql-installation`, `doc-connection-pool` |

Values are illustrative only. When recording real queries and metadata, follow data protection policies; store pseudonymized queries or use `queryId` references to protected records.

Hold the original configuration and corpus snapshot steady to establish a baseline. Change only one factor per test run—for example, remove the threshold in one diagnostic run, then re-enable it and test a different `topK` in another. Never alter chunk size, model, filters, and index simultaneously, as you will lose causal attribution.

## 4. Checking the data source first

If the right document is absent from results, verify it exists in the corpus before investigating embeddings.

### 4.1. Verifying the document was ingested

Check using the stable source ID or document ID:

- Was the source discovered by the ingestion job?
- Did the job complete, or is it `PENDING`, `FAILED`, or `DEAD_LETTER`?
- Was the document written to the right vector store, schema, collection, and generation?
- Was the record deleted, archived, or marked inactive?
- Did ingestion write into a different tenant or namespace than the query searches?

Do not rely solely on job-level “ingestion completed” logs. Confirm that the record or chunks actually exist in the backend under the active generation.

### 4.2. Checking version and freshness

A source may exist while the vector store still holds stale content. Cross-check:

- `sourceVersion` or revision from the origin system.
- `documentVersion`/`chunkVersion` stored alongside the record.
- `contentHash` or fingerprint of the embedded text.
- `ingestedAt`, `publishedAt`, `effectiveFrom`, and `effectiveTo` when business data is time-bounded.
- Deletion or deprecation status of the source.

For example, guide version 3.2 was replaced by 3.3. If both are indexed and the query does not filter versions, the older version may outrank the newer one. That is a data lifecycle or filter issue, not necessarily an embedding model defect.

### 4.3. Checking extracted content

Inspect the text produced after parsing/OCR, not just the raw source file. Parsers can:

- Drop content inside tables, headers/footers, or images.
- Scramble column and row order.
- Merge unrelated paragraphs.
- Strip Vietnamese diacritics or special characters.
- Truncate code blocks, version numbers, or error codes.
- Inject watermarks, page numbers, or navigation text into body content.

If the answer is missing from extracted text, the embedding model cannot find evidence already lost upstream. Fix the parser or source and re-ingest the affected records.

## 5. Inspecting parse and normalization quality

Create a three-way comparison sample:

1. Source content (original file or record).
2. Text after parse/OCR.
3. Final text sent to the chunker/embedding model.

Compare them to detect dropped, duplicated, or distorted content. Check hashes, character counts, page counts, table counts, heading counts, and key markers like error codes or versions.

Example source table:

| Version | Status | Effective date |
|---|---|---|
| 3.2 | Archived | 2025-01-01 |
| 3.3 | Published | 2025-09-01 |

If the parser extracts only “3.2 3.3 Archived Published” without preserving row/column relationships, the resulting chunk can no longer indicate which version is active. Convert tables into clearly structured text before chunking.

Normalization also demands care. Stripping all punctuation can break code, versions, or error codes; lowercasing everything can break case-sensitive identifiers. Apply only normalization rules tested for that data type.

## 6. Inspecting document metadata

Metadata often dictates whether a document falls within search scope. For each expected document, verify:

- `sourceId`, `documentId`, `chunkId`.
- `tenantId`, `visibility`, `accessScope`.
- `status`, `publishedAt`, `effectiveFrom`, `effectiveTo`.
- `language`, `category`, `product`, `version`.
- `generationId` or index namespace.

Compare metadata in three places: the authoritative source, ingestion state, and the actual record in the vector store. A type-mapping mismatch can prevent `status=PUBLISHED` from matching if the database stored a different type or casing.

Never alter authorization metadata just to make a query return results. Access permissions must come from the authoritative source and remain enforced across all tests. When testing filters, use only accounts and tenants permitted to view that data.

## 7. Diagnosing chunking errors

Chunking defines the unit of context embedded and returned. A chunk may contain the right keywords while missing a condition that reverses or alters its meaning.

Example source text:

```text
For PostgreSQL 16, use the HikariCP connection pool.
After changing the database password, update the secret and recreate the connection pool.
Skip recreating the pool if the application uses dynamic credential refresh.
```

If the chunker separates the last sentence from the first two, the system may return the instruction “recreate the pool” without its exception. If chunks are too small, the answer and its qualifying condition can land in two separate chunks.

### 7.1. Checking chunk boundaries

For each failing query, inspect relevant chunks and ask:

- Does the chunk contain complete subject, object, and conditions?
- Are headings or section titles kept together with their body content?
- Are tables split between headers and rows?
- Are code blocks cut between statements and explanations?
- Are negations, exceptions, or applicability conditions separated from the main procedure?
- Is overlap sufficient to preserve context across boundaries?

### 7.2. Checking size and overlap

Chunks that are too small lose context; chunks that are too large blend multiple topics and dilute vector precision. Overlap that is too small severs references; overlap that is too high produces near-duplicate chunks that fill `topK` with repetition.

Do not adjust chunk size by guesswork. Build a representative query group, preserve current chunks, test new settings on the exact same corpus snapshot, and compare:

- Recall@k for target documents/chunks.
- Precision@k and duplicate chunk rate.
- Completeness of returned context.
- Token count entering context.
- Embedding/indexing latency and cost.

### 7.3. Checking parent-child expansion and source mapping

Some systems embed small chunks while retrieving parent sections or neighboring chunks at query time. If the `chunkId → parentDocumentId/sectionId` mapping is broken, the system can return content from the wrong document or fail to fetch surrounding context.

Verify IDs, `chunkIndex`, section paths, parent IDs, and document versions. Ensure expanded chunks belong to the exact same document, version, and access scope.

## 8. Checking the embedding model and vector space

If documents are parsed and chunked cleanly yet still fail to appear in the candidate set, inspect embeddings.

### 8.1. Are document and query models compatible?

Document vectors and query vectors must be produced in compatible embedding spaces. Verify:

- Provider, model ID, and revision.
- Vector dimensions.
- Task type or prefix for documents versus queries if required by the model.
- Normalization and preprocessing rules.
- Supported languages and token limits.
- Whether the model changed while indexing without re-embedding the corpus.

Matching dimensions does not mean two models produce directly comparable vectors. If documents were embedded with model A and queries with model B, similarity scores lose meaning.

### 8.2. Checking language and terminology coverage

In technical corpora, queries often contain API names, Java classes, error codes, versions, abbreviations, or English terms embedded in Vietnamese sentences. A general-purpose model may grasp overall sentence meaning while failing to distinguish exact identifiers or symbols.

Build dedicated test query slices:

- Vietnamese questions on Vietnamese docs.
- Vietnamese questions on English docs.
- Mixed Vietnamese and identifier queries.
- Exact class, method, property, and package names.
- Error codes, versions, model IDs, or index names.
- Synonyms and user phrasing variants.

If the model struggles with exact identifiers, combine keyword/full-text retrieval or exact-match signals rather than expecting semantic embeddings to handle every string type well.

### 8.3. Checking truncation and final input

If a chunk exceeds the model's input limit, the provider or adapter may reject, truncate, or handle it differently depending on the implementation. Log input token counts and verify the actual content embedded—do not inspect text only prior to calling the model.

Check whether prefixes, titles, or metadata are prepended to inputs. If the query path and document path use incompatible formatting templates, quality can suffer even with the exact same model ID.

## 9. Testing metadata filters independently of semantic search

Broken filters can discard valid documents before results ever return. To diagnose, isolate content matching from metadata predicates while preserving authorization boundaries in every test.

Using an authorized account and query:

1. Verify the expected document exists in the right tenant/generation.
2. Inspect each filter field and its data type.
3. Compare filter expressions against actual stored metadata.
4. Check AND/OR operators, nulls, enum values, and effective dates.
5. Verify filters are applied across every query path, including rerankers and fallbacks.

Common failure examples:

| Actual metadata | Intended filter | Potential issue |
|---|---|---|
| `status="PUBLISHED"` | `status = 'published'` | Case mismatch under case-sensitive comparison |
| `tenantId` stored as string | Filter passes UUID or other type | Data type mismatch |
| `publishedAt` stored as timestamp | Filter compares as string | Wrong comparison or adapter rejection |
| `isActive=false` | Filter checks only field existence | Inactive records still selected |
| `generationId=gen-12` | Query omits generation filter | Results from stale generations leak in |

Never disable tenant or ACL filters in production just to “see if results come back.” If unfiltered inspection is needed, perform it in an isolated environment with test data and approved permissions.

## 10. Distinguishing filter errors from overly high thresholds

`topK` and similarity thresholds can produce empty-result symptoms even when valid candidates exist.

- Small `topK` can push the right document outside the returned slice.
- Overly high threshold can discard a valid document whose score falls just below the cutoff.
- Overly narrow filters can eliminate all candidates before or after vector search, depending on the backend.

Run controlled tests:

1. Keep filters fixed and increase `topK` to see whether the right document sits deeper in the ranking.
2. Keep `topK` fixed and temporarily disable the threshold in a safe diagnostic environment to inspect candidate scores/ranks.
3. Test individual filter clauses against controlled test data.
4. Restore policy configuration and confirm final outputs still honor access controls.

If the document appears when the threshold is removed but disappears under the active threshold, the threshold is miscalibrated. If it still fails to appear even with higher `topK` and no threshold, continue investigating corpus, model, filters, or index.

## 11. Checking the approximate nearest neighbor index

A vector index like HNSW or IVFFlat trades recall for latency. If the right document exists and vectors are compatible yet it disappears from ANN results, check whether the index is dropping candidates.

On backends supporting exact search or exact scan mode, compare exact results against ANN on the exact same query, corpus, filters, and metric. If exact search finds the document while ANN misses it, the cause likely lies in index type, build parameters, query-time search effort, or filter-ANN interaction.

With PGvector, query-time settings such as `hnsw.ef_search` or `ivfflat.probes` adjust search breadth. Raising search effort generally improves recall at the cost of latency. Parameter names and usage must match your index type and pgvector version.

Do not conclude the index is broken merely because the planner chose a sequential scan on a small table. Inspect `EXPLAIN`, corpus size, operator class, metric, statistics, and the actual query. When exact and ANN diverge, measure recall across the evaluation set before modifying parameters.

## 12. Checking ranking and duplicate results

When the right document enters the candidate set yet ranks poorly, inspect:

- Do competing chunks share more surface words with the query without actually answering it?
- Is the right chunk overly long and diluted across multiple topics?
- Are near-duplicate chunks from a single document crowding `topK`?
- Are scores across different models or indexes being compared improperly?
- Does the reranker receive sufficient text and metadata?
- Does post-processing mistakenly drop the chunk by ID, version, or deduplication key?

Apply deduplication by `documentId` or per-document chunk caps if suitable for the business case. However, do not mechanically strip distinct chunks from the same document; complex queries sometimes need multiple passages from one source.

When using a reranker, log the candidate list both before and after reranking. That shows whether a document was missed in vector retrieval or demoted during reranking.

## 13. Using Spring AI to reproduce queries

Build a diagnostic harness that calls the same `VectorStore` with the recorded query, `topK`, and filters. Basic unfiltered example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class RetrievalDiagnostic {

    private final VectorStore vectorStore;

    RetrievalDiagnostic(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

This illustrates reproducing vector search at the abstraction layer. Exact `SearchRequest` and filter-builder APIs may vary by Spring AI release. When testing filters, construct requests using expressions supported by your adapter and record those filters in the diagnostic log.

Upon receiving `List<Document>`, log IDs, permitted metadata, ranks, and score details if provided by the adapter. Do not assume every `VectorStore` stores scores under the same metadata key or returns identical score formats.

If you need to inspect query embeddings separately, invoke `EmbeddingModel` in a controlled diagnostic tool. Never log full vectors by default; raw vectors rarely help operational debugging and bloat telemetry storage.

## 14. Comparing configurations via controlled experiments

A sound test holds unrelated factors fixed and varies exactly one variable.

| Test | Held constant | Changed | Conclusion enabled |
|---|---|---|---|
| Source check | Query and retrieval config | Fix/sync source | Identifies ingest or version errors |
| Parser check | Source, model, filters | Parser/normalization | Identifies lost or distorted text |
| Chunking check | Corpus text, model, filters | Chunk size/overlap/boundaries | Identifies chunk context errors |
| Model check | Corpus/chunk/filter/index policy | Embedding model/revision | Compares representation quality |
| Filter check | Query/model/index | One filter clause | Identifies candidate-dropping predicates |
| ANN check | Vectors, query, filters, metric | Exact vs. ANN or search effort | Measures index recall |
| Ranking check | Candidate pool | Reranker/dedup policy | Identifies ranking/post-processing errors |

Every test must record run ID, corpus snapshot, model/config fingerprint, and results. Whenever changing models, regenerate document embeddings accordingly; never query old document vectors with a new model's query vector.

## 15. Example diagnosis of a query missing the right runbook

Suppose the query is:

```text
The service cannot connect to PostgreSQL after operations changed the password. What should be done?
```

The expected document `doc-credential-rotation-v3` describes updating secrets and refreshing the connection pool. Results return only `doc-postgresql-installation` and `doc-db-monitoring`.

Investigate in sequence:

1. **Source:** verify `doc-credential-rotation-v3` exists in the active generation. If only an older version is present, fix ingestion/version selection.
2. **Extracted text:** confirm the passage “after changing the password” and secret-update steps survived parsing intact.
3. **Chunk:** verify the secret-update steps sit in the same chunk as their heading and applicability conditions.
4. **Metadata:** verify the chunk's `tenantId`, `status`, `language`, `version`, and `generationId` match the request.
5. **Filter:** confirm filters do not mistakenly require the wrong category or status.
6. **Embedding:** verify documents and query share the same model revision; try paraphrased queries and related identifiers.
7. **ANN/index:** compare exact vs. ANN if supported by the backend; see if the document appears when increasing search effort.
8. **Ranking:** if the right document already enters the candidate set, check reranker, deduplication, and `topK`.

Suppose step 1 uncovers that the document was never ingested because the source-update event hit a dead-letter queue. The root cause is ingestion/source lifecycle. Increasing `topK`, swapping models, or raising `ef_search` cannot fix missing data.

## 16. Symptom-based diagnostic matrix

| Symptom | Source/ingest | Chunking | Model | Filter/index |
|---|---|---|---|---|
| Right document missing | Check existence/version first | Check for dropped text | Check model only after corpus is verified | Check filters, threshold, ANN |
| Document found but answer passage missing | Check extracted text | Check boundaries/size first | Check embedding input | Check `topK`/ranking |
| Outdated document returned | Check version and status | Rarely the primary cause | Not necessarily | Check effective date/generation filter |
| Wrong tenant's document | Check source metadata | Check metadata copy to chunks | Not the primary cause | Check ACL/filters on all paths |
| Vietnamese query misses English doc | Confirm corpus contains content | Check bilingual context | Check multilingual capability | Compare keyword/hybrid baseline |
| Error code or class name fails | Confirm identifier parsed intact | Avoid splitting identifiers | Assess exact-match capability | Add keyword retrieval if needed |
| Exact search succeeds, ANN fails | Confirm identical vectors/corpus | Hold chunking fixed first | Hold model fixed first | Focus on index/search parameters |
| Valid candidate ranked too low | Confirm version/authority | Check duplicate chunks and context | Compare scores/models | Check reranker/dedup/`topK` |

The matrix helps select a starting point; it does not replace empirical evidence. A failure can have interacting causes, yet you must pinpoint the earliest stage where the right document drops out of the pipeline.

## 17. Measuring quality before and after fixes

A single query reproduces a bug, not overall system health. Use an evaluation set with queries and relevance judgments to measure:

- **Recall@k:** whether relevant documents appear in the top k.
- **Precision@k:** how many top results are relevant.
- **MRR:** rank of the first relevant result.
- **nDCG@k:** ranking quality across graded relevance levels.
- **Empty-result rate:** fraction of queries returning nothing.
- **Stale-result rate:** fraction of results that are expired.
- **Cross-tenant leakage:** count of unauthorized results; target must be zero.

Slice metrics by query type—natural language, identifiers, multilingual, version-specific, and filtered queries. Overall averages can hide regressions in a critical segment.

When modifying parsers or chunking, rerun affected queries and the relevant regression suite. When modifying models, re-embed on the same corpus snapshot before comparing. When modifying filters/ACLs, test both retrieval quality and absence of data leakage.

## 18. Instrumenting the pipeline for production diagnostics

To shorten investigation time, log per-layer telemetry:

| Layer | Operational attributes to track |
|---|---|
| Ingestion/source | `source version`, ingest status, `content hash`, generation |
| Parse/chunk | `parser version`, chunking config, chunk count, token count, chunk IDs |
| Embedding | model alias/revision, dimension, latency, provider error category |
| Vector store | backend, index generation, operation latency, result count |
| Filter | filter profile/version, candidate count before/after filter if backend exposes it |
| Ranking | `topK`, threshold, reranker version, candidate/result count |

Correlate steps with a trace ID or run ID. Never use query text, document content, tokens, user IDs, or high-cardinality chunk IDs as metric tags. Never log sensitive content into traces/logs without proper policies and access controls.

If the backend does not expose pre-filter candidate counts or ANN internals, you may need a dedicated diagnostic query in a controlled environment. Never infer dropped candidate counts solely from the final list.

## 19. Common diagnostic mistakes

- **Swapping the embedding model first:** masks source or filter defects and incurs needless re-embedding cost.
- **Increasing `topK` indefinitely:** bloats context and latency without fixing missing data or broken filters.
- **Disabling filters in production to test:** risks exposing unauthorized data.
- **Changing chunk size and model together:** makes it impossible to tell what drove improvements.
- **Inspecting only titles/snippets:** misses whether parsers or chunks kept complete evidence.
- **Failing to freeze corpus snapshots:** compares two runs on shifting data.
- **Comparing raw scores across models:** similarity scores do not share a universal scale.
- **Blaming ANN for uningested documents:** an index cannot retrieve records that do not exist.
- **Skipping post-reranking path checks:** documents can be dropped in post-processing.
- **Skipping permission checks on fallback paths:** secondary queries can omit security filters.

## 20. Evidence-based diagnostic checklist

- [ ] Recorded query, query ID, timestamp, tenant/scope, and retrieval config.
- [ ] Identified target document or relevance judgment as ground truth.
- [ ] Frozen corpus generation and model/config fingerprint.
- [ ] Confirmed document and chunks exist in the target vector store.
- [ ] Verified source version, status, and effective dates.
- [ ] Compared source file, extracted text, and embedding input.
- [ ] Inspected chunk boundaries, headings, tables, code, and overlap.
- [ ] Confirmed document and query use compatible embedding spaces.
- [ ] Verified dimensions, truncation, prefixes, and language handling.
- [ ] Verified metadata fields, data types, and filter expressions.
- [ ] Checked `topK`, threshold, and generation predicates.
- [ ] Compared exact search vs. ANN when supported by backend.
- [ ] Inspected candidates before and after reranking or deduplication.
- [ ] Changed only one variable per experiment with a distinct run ID.
- [ ] Executed the evaluation/regression suite after applying the fix.
- [ ] Verified access controls and zero cross-tenant leakage.
- [ ] Documented root cause, evidence, and applied changes.

## 21. Step-by-step workflow to resolve a retrieval error

1. Reproduce the failing query on the recorded corpus generation and configuration.
2. Identify the right document/chunk using authoritative sources or relevance judgments.
3. Verify the document was ingested into the active generation and remains valid.
4. Compare source content, extracted text, and the actual chunk.
5. Verify metadata, tenant, version, and filter expressions.
6. Check model/revision, dimensions, preprocessing, and query/document embedding compatibility.
7. Compare exact search against ANN or raise search effort in a controlled environment.
8. Inspect ranking, threshold, reranker, and post-processing.
9. Change one variable, rerun the query, and run the evaluation suite.
10. Document root cause, evidence, impact, and regression prevention steps.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Stanford Information Retrieval Book – Evaluation in Information Retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [pgvector – Indexing and Query Options](https://github.com/pgvector/pgvector)
- [BEIR – A Heterogeneous Benchmark for Information Retrieval](https://github.com/beir-cellar/beir)
