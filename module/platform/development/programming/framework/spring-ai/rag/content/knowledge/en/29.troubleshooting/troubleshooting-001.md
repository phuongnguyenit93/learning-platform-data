# Document Ingested but Retrieval Misses the Required Passage

In a **SPRING_AI_RAG** application, the fact that a document appears in the management UI or ingestion logs does not prove that the retriever can find the required content. The document may have been received, yet the parser extracted it incorrectly, the chunker lost context, embedding failed, the index has not been updated, a metadata filter mistakenly excluded it, or the question was transformed into a query that no longer matches the content. Another case is that the retriever returned the right passage, but the context assembler dropped that passage before calling the chat model.

When encountering an "ingested but not found" incident, you must trace the data across each boundary and identify the exact step where the passage was lost. Do not start by increasing `topK` or removing filters wholesale: those changes can increase noise, raise costs, or expand data scope beyond authorized boundaries without addressing the root cause.

This lesson presents a diagnostic workflow from ingestion to retrieval and context assembly, how to inspect the parser, chunks, embeddings, index, metadata filters, query, similarity threshold, `topK`, and reranker, along with Spring AI examples and an operational checklist. The goal is to turn the incident into a reproducible verification chain, pinpoint the exact failing layer, and restore retrieval capability while preserving security constraints.

## 1. Distinguishing "Ingested", "Indexed", and "Retrieved"

The following states are not synonymous:

| State | What Is Confirmed | What Is Not Yet Confirmed |
|---|---|---|
| File uploaded | The system received the file or URI | The content was read correctly |
| Ingestion succeeded | The loader/parser ran without reporting an overall error | Every page, table, and passage was extracted |
| Chunks created | Text segments exist after the splitting step | Chunks have sufficient context and accurate metadata |
| Embeddings created | Vectors exist for some or all chunks | Vectors were written to the right collection/index |
| Indexed | The store acknowledged the write or upsert operation | Queries are searching the right namespace, tenant, and index generation |
| Retrieval returned results | The retriever returned candidates | The candidates contain the required evidence |
| Evidence entered context | The context assembler kept the passage in the prompt | The chat model used the right passage to answer |

An "ingestion completed" message may only indicate that the workflow finished. You need to determine whether it means all chunks were embedded and upserted successfully, or merely that the job finished running.

You should track status per document and per stage, rather than relying on a single job-level success flag.

## 2. Starting with a Reproducible Incident Sample

Before changing configuration, pick a specific question where the user expects a clearly defined passage to be found. Record:

- Document ID and document version.
- Source ID or source URI.
- Tenant, security scope, and principal used for testing.
- Title, heading, page, or location of the expected passage.
- A verbatim question that should locate that passage.
- The retrieval query after the rewrite/normalization step.
- Corpus snapshot, collection/index, and ingestion timestamp.
- Chunking, embedding, `topK`, threshold, and filter configuration.
- Raw retrieval results before reranking.
- Results after reranking and context selection.

A good sample must be specific enough for someone else to rerun with the same data and the same permissions. Without knowing the exact passage to look for, it is very hard to distinguish a retrieval miss from wrong expectations about the document's content.

### 2.1. Choosing a Reference Passage as a Baseline

Locate the original passage in the source file and identify the information required to understand it: headings, table headers, units, conditions, and preceding/following paragraphs. Save a stable passage ID or location to compare against chunks.

For example, the question "How long is the production log retention period?" requires a passage that includes the subject "logs", the scope "production", and the retention period. A chunk containing only "45 days" may not be sufficient as evidence.

### 2.2. Recording Results at Each Layer

An initial diagnostic table:

| Stage | Verification Question | Evidence to Record |
|---|---|---|
| Source | Is it the right file and version? | URI, checksum, revision |
| Parse | Is the expected content present in the extracted text? | Extracted text, page/section |
| Chunk | Which chunk contains the expected passage? | Chunk ID, text, metadata |
| Embedding | Does the chunk have a valid vector? | Model/version, dimension, status |
| Index | Was the vector written to the right collection? | Upsert result, index generation |
| Filter | Does the document satisfy security/business filters? | Rendered filter, metadata |
| Retrieval | Does the candidate appear in the raw `topK`? | ID, score, rank |
| Rerank | Was the candidate demoted or dropped? | Reranker input/output |
| Context | Is the passage present in the final prompt? | Selected evidence IDs, token count |

Stop at the first stage where the data no longer matches expectations. This is usually where the deepest investigation is needed.

## 3. Checking the Source and Ingestion Status

First, confirm that the system processed the right document source.

Common errors:

- The user uploaded a differently named file with the same display name.
- The URI points to an old version or a draft.
- The connector uses a service account without read permissions on certain folders.
- The job only processed part of the documents and then marked itself complete.
- The document was updated, but ingestion did not rerun.
- An older job finished after a newer job and overwrote the newer revision.
- The file is encrypted, corrupted, or in a format unsupported by the loader.

Check the source revision, checksum, size, update timestamp, and job status. Do not rely solely on the file name.

### 3.1. Checking for Partial Failures

A batch may contain many documents or many pages. The overall job can complete even if some items failed or were skipped.

Metrics to check:

- Input file count.
- Files read successfully/failed.
- Pages or records processed.
- Pages skipped.
- Chunks generated.
- Chunks embedded successfully/failed.
- Vectors upserted successfully/failed.

If the number of generated chunks is 0, investigate the loader/parser before looking at vector search. If the chunk count is unusually low relative to the document size, check page limits, token limits, OCR errors, or empty-content filters.

## 4. Checking the Parser and Extracted Content

A parser can complete while still dropping critical parts of a document. This is a common cause with scanned PDFs, tables, diagrams, multi-column documents, Office files, and dynamic HTML content.

### 4.1. Comparing the Original File with Extracted Text

Open the exact page or section containing the target passage in the source file, then inspect the text returned by the loader. Confirm:

- Was the passage extracted?
- Are Vietnamese diacritics corrupted due to encoding issues or missing?
- Is the column order reversed?
- Are table headers still associated with the data rows?
- Has text inside images or scanned PDFs been OCR'd?
- Were footnotes, callouts, and conditions skipped?
- Is content duplicated or stitched together out of order?

If the passage does not exist in the extracted text, retrieval cannot find it via embeddings. You must fix the loader, OCR, or parsing strategy and rerun ingestion.

### 4.2. Scanned PDFs and OCR

A PDF may display text to a human reader while actually containing only images. A standard text extractor may return an empty string or only capture part of it.

Symptoms:

- High page count but very short extracted text.
- Visually searchable content in the PDF does not appear when extracted.
- Some pages have text while others do not.
- Vietnamese characters are split apart or replaced with garbled characters.

Check OCR per page, recognition language, and reading order. After OCR, verify numbers, identifiers, minus signs, decimal separators, and easily confused characters such as O/0 or I/1.

### 4.3. Tables, Headers, and Multi-Column Layouts

A table row is often not self-contained without its column headers and units. For example:

| Environment | Retention Period |
|---|---:|
| Staging | 7 days |
| Production | 45 days |

If the parser only extracts "Production 45 days" or just "45 days", the retriever might find the chunk, but the model will not know what policy applies to which field.

You can convert tables into text records that include headers:

```text
Log retention policy:
- Environment: Production
- Retention period: 45 days
- Unit: days
```

Preserve links to the table, page, title, and source so citations can be verified.

## 5. Checking Chunking and Segment Boundaries

After confirming the extracted text is correct, inspect the actual chunks created. Do not just look at the splitter configuration; examine the text and metadata of the chunks written to the index.

### 5.1. Is the Target Passage Present in Any Chunk?

Search for a distinctive string or passage ID in the document's chunk set. If it is missing, determine:

- Was the content truncated by a character/token limit?
- Did the splitter drop short segments or duplicate content?
- Is there a filter excluding headings, tables, or code?
- Did chunking stop early due to a file size limit?
- Was the text over-normalized, losing important keywords?

If the content exists in chunks but is split apart, check whether each part has enough context. A condition may sit in the previous chunk while the figure sits in the next chunk.

### 5.2. Chunks Too Small or Too Large

Chunks that are too small can separate a subject from its attributes, a condition from its rule, or a table from its headers. Chunks that are too large can mix multiple topics and make embeddings unfocused.

How to handle this:

- Split by heading, section, paragraph, sentence, or business structure first.
- Limit size by tokens rather than character count alone whenever possible.
- Keep necessary headers and metadata inside the chunk.
- Use just enough overlap to preserve meaning near boundaries.
- For structured documents, consider parent-child retrieval or neighbor chunk expansion.
- Do not set overlap too high if it produces many near-duplicate chunks.

After changing chunking, you must reindex affected documents and verify the new document/chunk mapping. Do not mix old and new chunk generations without explicit versioning.

### 5.3. Checking Metadata Inherited Down to Chunks

Each chunk needs sufficient metadata for retrieval and access control, for example:

- `document_id`, `source_id`, and `chunk_id`.
- `document_version` or `source_revision`.
- `tenant_id` and ACL/security scope.
- `heading`, `page`, or `section`.
- `language` and `document_status`.
- `ingestion_version` and `chunking_version`.

If metadata is missing on a chunk, filters may exclude valid results or unintentionally widen permissions. Compare chunk metadata against the source document, especially tenant, ACL, status, and version.

## 6. Checking the Embedding Model and Vector Consistency

If the passage is present in chunks but not found, verify that embeddings were generated properly.

Questions to ask:

- Does the chunk have a vector?
- Does the vector match the dimension required by the collection?
- Did any chunks fail embedding or get stuck in continuous retries?
- Is the embedding model used during ingestion the same as the one used for queries?
- Was the model or version changed without re-embedding old data?
- Were vectors written to the wrong field/collection?
- Do vectors contain `NaN` or abnormal values?

### 6.1. Do Not Mix Embedding Spaces

Vectors generated by two different embedding models generally cannot be compared directly, even when their dimensions are the same. If you change the embedding model, you must create a new index generation or re-embed the entire corpus under a controlled migration strategy.

Record the provider and model ID, model revision if available, dimension, normalization strategy, similarity metric, embedding configuration version, and index creation timestamp.

The query embedding must be compatible with the stored vectors. Do not check only dimension; having the same dimension does not guarantee the same vector space.

### 6.2. Checking Query Embedding Separately

Save the final retrieval query and the request's embedding metadata. Confirm the query is routed through the right model, preprocessing, and dimension.

If ingestion used model A while queries use model B, results can be very poor even though the vector store operates normally. If the application has multiple embedding beans or multiple collections, check the wiring to avoid using the wrong bean.

### 6.3. Batch Failures and Retries

An embedding provider may impose batch size, rate, or token limits. A large batch might be rejected or have only a subset of items succeed.

You need to store status per chunk, use bounded retries, and perform idempotent upserts. Do not mark a document as fully indexed if any chunk still lacks a vector. When retrying, use stable chunk IDs to avoid creating duplicates.

## 7. Verifying Vectors Were Written to the Right Index

Having a vector for a chunk in memory does not mean the vector was stored where the retriever is searching.

Check the vector store name, collection, namespace, or partition; tenant/database/project; active index generation or alias; vector count before and after ingestion; upsert acknowledgement; document/chunk IDs; metadata; and cleanup jobs.

### 7.1. Collections and Environments

Misconfigurations easily occur when ingestion writes to a staging collection while the query API queries a production collection, or vice versa.

Log the explicit collection/index in both pipelines and verify they match the intended configuration. Do not rely solely on display names in a dashboard; check connection profiles, namespaces, and environments.

### 7.2. Eventual Consistency and Index Refresh

Some systems require time before newly upserted data becomes searchable. If you query immediately after ingestion, results may not yet reflect the new vectors.

Distinguish between write acknowledgement, visibility, and replica consistency. Use indexing status or the refresh/wait mechanism supported by the store. Set reasonable timeouts and monitor indexing lag. Do not add long fixed sleeps if the store provides a readiness confirmation API.

### 7.3. Deletion and Updates by Revision

If a document is re-ingested, there must be a strategy for handling old chunks. Upserting new IDs without deleting old chunks can leave two versions of the content. Conversely, incorrect cleanup by document ID can accidentally delete the new version.

Use document revisions and index generations. When publishing a new version, ensure queries only see valid revisions according to policy.

## 8. Checking Metadata Filters Before Changing `topK`

A valid passage may exist and have a valid vector yet still be excluded by a filter. This is a cause that must be checked early because increasing `topK` usually does nothing if the filter excludes the entire document.

Common cases:

- Missing or wrong `tenant_id`.
- ACL/group membership is out of sync.
- `document_status` is `draft` or `archived`.
- `document_version` is filtered incorrectly.
- Effective dates use the wrong data type or timezone.
- The filter uses `AND` instead of `OR` or vice versa.
- Metadata field names do not match the schema.
- Values are numeric, but the filter performs a string comparison.
- The adapter does not support operators or arrays as expected.
- Null/missing metadata is handled differently across stores.

### 8.1. Comparing the Filter Against Actual Metadata

For a specific chunk, record its actual metadata and evaluate each filter condition:

| Condition | Chunk Metadata | Result |
|---|---|---|
| `tenant_id = tenant-42` | `tenant-42` | PASS |
| `document_status = published` | `published` | PASS |
| `document_version = 4` | `3` | FAIL |
| `group in allowed_groups` | `hr-operations` | PASS |

In this example, the version filter explains why the chunk does not appear. You need to determine whether version 3 was actually superseded or whether the filter is requesting the wrong expected version.

### 8.2. Distinguishing Business Filters and Security Filters

Business filters might include document type, date, or topic. Security filters include tenant, ACL, classification, and active permissions. Do not remove or relax security filters to test retrieval.

You can use a synthetic test document with a controlled ACL to test each condition. If you need to investigate filters, compare expressions on synthetic data within the same security boundary.

Do not run queries that omit tenant/ACL filters on production data just to see if a passage appears. If testing with a broad-permission account is necessary, use an authorized environment and data with auditing enabled.

### 8.3. Checking Filter Serialization

Filter expressions in Spring AI are translated into the syntax specific to the vector store adapter. An expression that is valid at the abstraction layer may be serialized differently or be unsupported by the backend.

Inspect the final filter sent by the adapter to the store, parse errors, field mappings, and data types. If an operator is unsupported, replace it with a tested equivalent expression; never silently drop a condition.

## 9. Checking the Query Before Retrieval

If chunks, embeddings, index, and filters are all correct, check how the actual question is transformed before retrieval.

Possible errors:

- Query rewriting drops product names or identifiers.
- Query expansion adds many unrelated topics.
- Stop-word removal deletes negation words or important conditions.
- Vietnamese diacritic normalization corrupts words or codes.
- Tokenization breaks domain-specific terminology improperly.
- Follow-up questions have not had references resolved properly.
- The query was translated into another language that does not align with the corpus.
- The query embedding was generated from the entire history instead of the clarified question.

Record side by side: the raw user question, selected conversation context if any, the rewritten/normalized retrieval query, query embedding model/version, metadata filter, and retrieval configuration.

Compare the final query with the baseline passage. If the query loses entities, versions, environments, or conditions, fix query preprocessing before increasing `topK`.

### 9.1. Synonyms, Abbreviations, and Identifiers

A document may say "transaction log" while the user asks for "transaction journal". For critical terms, consider a managed synonym dictionary, bounded query expansion, metadata filters for identifiers and versions, hybrid search combining semantic and lexical matching, or aliases for product/system names.

Do not expand every query with a long list of synonyms. Overly broad query expansion can hurt precision.

### 9.2. Language and Vietnamese Diacritics

Check whether normalization preserves diacritics and special characters. Do not assume stripping diacritics always improves retrieval. For proper names, error codes, and technical terms, preserve the original form and optionally generate additional search variants.

If the corpus is multilingual, verify that the embedding model supports the relevant languages and that the query language is compatible with the document language.

## 10. Checking the Similarity Metric, Threshold, and `topK`

Once the query and vectors are compatible, examine how the store ranks results.

### 10.1. Similarity Metric

A vector store may use cosine similarity, dot product, or Euclidean distance. The meaning and better/worse direction of scores depend on the metric and adapter.

Do not compare scores between two collections using different metrics as if they shared the same scale. Inspect the index configuration and how the adapter returns scores.

### 10.2. Similarity Threshold Too High

A threshold may exclude results even when the right passage ranks near the top of the list. If `topK` is large yet returned results are still empty, the threshold or filter may be the cause.

Threshold experiments should only be conducted on benchmarks and authorized data. Measure precision/recall across multiple thresholds; choose a threshold suited to quality and abstention behavior.

Do not lower the threshold in production without evaluating its impact on noise, out-of-scope data, and cost.

### 10.3. `topK` Too Low

If the baseline passage ranks 12th while `topK` is 5, the retriever will not return it. Use gold-passage benchmarks to measure Recall@k across multiple values of k.

Increasing `topK` can help when a question has multiple facets, evidence spans multiple documents, small chunks fragment the content, or a reranker needs a wider candidate pool. However, monitor duplicate rates and reranking costs. `topK` cannot fix a broken parser, missing vectors, or overly restrictive filters.

## 11. When Is Hybrid Search Needed?

Vector search excels at semantic queries but can be weak on exact identifiers, version names, clause numbers, error codes, and rare strings.

Hybrid retrieval combines semantic/vector search to find passages with different wording but the same meaning, keyword/BM25/full-text search to match exact terms and codes, and metadata filtering to restrict tenant, version, status, and scope.

For example, a question about "ERR-2047" may require an exact lexical match; a question like "why is the request rejected after the token expires?" can benefit from semantic search.

If multiple retrievers are used, every branch must apply the same security scope and filters. Never let the keyword branch bypass ACL or tenant filters.

## 12. Checking the Reranker and Context Selection

Sometimes the retriever finds the required passage, yet the pipeline still fails to answer.

### 12.1. Reranker Drops or Demotes the Right Passage

Log the candidate list before and after reranking, including document ID, chunk ID, rank, and score. Check whether the reranker receives the properly rewritten query, whether candidate text is truncated, whether the model supports the language/domain, and whether any rule drops results by score or source.

If the baseline passage appears in raw retrieval but disappears after reranking, the bug lies in reranking or post-filtering.

### 12.2. Context Assembler Truncates Evidence

The context assembler may select top-ranked chunks until the token budget is exhausted. The needed passage may be dropped because chunks are too long, earlier chunks consume the whole budget, a facet is not prioritized, deduplication mistakes two distinct passages for duplicates, or metadata/citation overhead is underestimated.

Log evidence IDs before and after context selection, along with estimated and actual tokens. If the right passage appears in the reranker output but not in the final prompt, investigate context assembly.

### 12.3. Expanding Neighboring Chunks

If the right chunk was split from its heading, definition, or exceptions, you can fetch adjacent chunks from the same document. Expansion must follow document ID, revision, and ACL; do not pull adjacent segments from a different revision or security scope.

## 13. Example Retrieval Verification with Spring AI

Spring AI provides the `VectorStore`, `Document`, and `SearchRequest` abstractions for working with vector stores. You can run a diagnostic query using the same collection, model, and security filters as a live request.

Minimal example:

```java
SearchRequest request = SearchRequest.builder()
        .query("production log retention period")
        .topK(20)
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);

for (int i = 0; i < results.size(); i++) {
    Document document = results.get(i);

    log.info(
            "rank={}, documentId={}, metadataKeys={}",
            i + 1,
            document.getId(),
            document.getMetadata().keySet());
}
```

This is an illustrative example. Package names, builders, and how metadata is accessed depend on the Spring AI version. In real applications, do not log raw content or sensitive ACL metadata; log only IDs and permitted fields.

### 13.1. Running Checks with the Same Security Filters

When diagnosing an actual request, you must use the same principal and mandatory security filters. Do not omit tenant/ACL filters on production data to force results to appear.

A diagnostic request should log the final query, collection/index, `topK` and threshold, filter version/hash, principal scope hash, returned candidate count, ID/rank/score, and stage latencies.

If results are empty, check collection, filter, query embedding, and threshold in order. If results exist but are wrong, check chunks, query formulation, ranking, and corpus quality.

### 13.2. Inspecting Document Metadata

During indexing, you can attach source and location metadata:

```java
Document chunk = new Document(
        chunkText,
        Map.of(
                "document_id", documentId,
                "document_version", documentVersion,
                "source_id", sourceId,
                "section", sectionPath,
                "tenant_id", tenantId,
                "chunking_version", chunkingVersion
        )
);
```

This example only illustrates how to structure metadata. Security metadata must come from an authoritative source and be properly inherited down to every chunk. Never take tenant or ACL values from a self-reported client request body.

## 14. Symptom-Based Diagnostic Flow

The table below helps select which layer to inspect next:

| Symptom | Suspected Layer | First Check |
|---|---|---|
| Extracted text lacks the passage | Loader/parser/OCR | Compare original file and extracted text |
| Text exists, but chunks lack it | Chunking/content filter | Check splitter, limits, and skip rules |
| Chunk exists, but has no vector | Embedding | Batch errors, model, dimension |
| Vector exists, but query returns empty | Index/filter/query/threshold | Collection, filter, embedding compatibility |
| Query returns empty only for one user | ACL/tenant/security context | Principal and policy filters |
| Query returns off-topic results | Query/chunk/embedding | Raw query, chunk boundaries, and similarity |
| Raw retrieval has passage, rerank loses it | Reranker | Rank/score before and after rerank |
| Reranker has passage, prompt lacks it | Context assembler | Token budget, dedup, and facet selection |
| Only new documents are missing | Index freshness/revision | Upsert, alias, refresh, and snapshot |
| Error code missed, semantic query works | Lexical retrieval | Hybrid search and exact terms |
| Old version found instead of new one | Revision/filter/cleanup | Version metadata and stale chunks |
| Some PDF pages lose content | Parser/OCR | Page-level extraction |

Do not jump immediately to model tuning if the passage was already lost at an earlier stage.

## 15. Using a Diagnostic Ladder to Isolate the Issue

You can proceed in the following order, changing only one factor per step in a test environment:

1. Confirm the right source revision and document ID.
2. Search for the passage in the extracted text.
3. Search for the passage in chunk output prior to embedding.
4. Inspect chunk metadata and ACLs.
5. Confirm embeddings exist and are compatible.
6. Confirm vectors were upserted into the right collection/index.
7. Confirm the index is searchable.
8. Run queries with both the raw question and the rewritten query, keeping filters intact.
9. Test each filter condition using an authorized metadata test fixture.
10. Measure Recall@k and thresholds on a benchmark.
11. Compare raw retrieval against reranker output.
12. Compare reranker output against final context.
13. Run answer evaluation to confirm the model uses the evidence properly.

When a step fails, record the cause, fix that specific layer, and rerun the same sample. Do not change chunk size, embedding model, `topK`, and threshold all at once, because you will not know which factor improved or degraded the result.

## 16. Building a Diagnostic Endpoint or Internal Tool

An internal diagnostic endpoint can return per-stage metadata instead of only returning the final answer. This endpoint must be properly authorized and must never become a way to read unauthorized documents.

Information it can return:

- Request ID and principal scope hash.
- Source/document revision.
- Ingestion state and chunk count.
- Raw and rewritten query per logging policy.
- Collection/index generation.
- Filter version/hash.
- Candidate IDs, rank, score.
- Reranker result IDs.
- Selected context IDs and token count.
- Reason code for each excluded candidate.

Do not return raw chunk text or full ACLs to unauthorized callers. For sensitive documents, allow debugging only in audited internal environments.

### 16.1. Reason Codes for Excluded Candidates

Some reason codes you can use:

| Reason Code | Meaning |
|---|---|
| `FILTER_TENANT` | Tenant mismatch |
| `FILTER_ACL` | Read access denied |
| `FILTER_STATUS` | Document not in an allowed status |
| `FILTER_VERSION` | Version mismatch |
| `BELOW_THRESHOLD` | Score below threshold |
| `DUPLICATE` | Duplicate of an already retained candidate |
| `RERANK_CUTOFF` | Dropped after reranking |
| `TOKEN_BUDGET` | Context budget exhausted |
| `INVALID_METADATA` | Missing or wrongly typed metadata |
| `INDEX_NOT_READY` | Index not yet searchable |

Do not expose specific reasons about unauthorized documents to end users. Detailed reason codes are intended only for controlled telemetry.

## 17. Fixing Issues and Controlled Reindexing

Once the cause is identified, choose the corresponding remediation action:

| Cause | Action |
|---|---|
| Loader fails to read file | Fix loader/connector or source read permissions |
| OCR misses pages | Run OCR and re-verify extracted text |
| Parser breaks tables | Adjust parser or convert tables to headered records |
| Wrong chunk boundaries | Regenerate chunks with an explicit version |
| Embedding failed | Retry failed items, verify model and dimension |
| Embedding model changed | Re-embed the entire scope into a new index generation |
| Upserted to wrong collection | Fix configuration and publish the right index |
| Incorrect metadata | Fix metadata source and update all affected chunks |
| Stale ACL | Sync revisions and invalidate cache |
| Wrong query rewrite | Fix query preprocessor and regression tests |
| Unsuitable threshold/`topK` | Tune using a labeled benchmark |
| Reranker drops evidence | Adjust reranker or candidate strategy |
| Context budget cuts evidence | Adjust facet-based selection and token budget |

Reindexing must be idempotent and rollback-capable. Use generations or aliases to build the new index, verify counts and retrieval via smoke tests, and only then switch traffic. Avoid deleting the serving index before the new index is verified.

### 17.1. Avoiding Duplicates on Retry

Use stable IDs based on document revision and chunk position/content identity. Retrying the same chunk should upsert to the same ID rather than creating a new vector. When revisions change, have a strategy to retire/delete old chunks to avoid stale results.

### 17.2. Reindexing a Small Scope First

If the error occurs only in one document or one source, prioritize reprocessing that scope. Only expand after confirming the fix works. If the error stems from a shared embedding model or metadata schema, broader reindexing may be required; prepare a cutover and monitoring plan.

## 18. Regression Testing After the Fix

Every resolved incident should become a regression case. Save:

- Verbatim question.
- Rewritten query.
- Baseline passage and source/version.
- Principal/tenant test fixture.
- Filter expectations.
- Expected retrieval hit within `topK`.
- Expected facet coverage.
- Expected final context inclusion.
- Index configuration and pipeline version.

Rerun scenarios such as: target passage exists in the corpus; wrong document versions are not preferred; queries with Vietnamese diacritics and synonyms; exact error codes or IDs; multi-facet questions; documents with tables or scanned PDFs; users in the same tenant with different ACLs; users in different tenants; recently revoked ACLs; recently updated indexes with eventual consistency.

Evaluate retrieval and answer quality separately. A retrieval hit does not guarantee the model answers correctly; conversely, an accidentally correct answer does not prove the retriever found the authoritative source.

## 19. Required Observability for Ingestion and Retrieval

Per-stage metrics help detect errors before users report them.

**Ingestion**

- File/page/record counts.
- Parse success/failure rates.
- OCR coverage.
- Chunk count and chunk size distribution.
- Empty chunk rate.
- Embedding success/failure.
- Upsert success/failure.
- Index visibility lag.
- Stale revision count.

**Retrieval**

- Candidate count.
- Empty retrieval rate.
- Similarity score distribution.
- Recall@k on benchmarks.
- Filter rejection counts by reason code.
- Duplicate rate.
- Reranker drop rate.
- Final context evidence coverage.
- Context token usage.
- Latency p50/p95 by stage.

Do not place raw document text, tokens, secrets, or sensitive ACL metadata in metric labels. Use pseudonymized IDs and controlled traces. Break down monitoring by document type, language, source, and query type to spot failure-prone data groups.

## 20. Common Mistakes When Troubleshooting

| Mistake | Why It Is Ineffective | Proper Approach |
|---|---|---|
| Increasing `topK` immediately | Does not fix parser, embedding, or filter issues | Find the first stage where the passage is lost |
| Removing all metadata filters | Can widen permissions beyond allowed scope | Test each condition inside a test fixture |
| Reindexing the whole corpus before the bug is clear | Expensive and can cause downtime | Reproduce with a single document/query first |
| Checking only the ingestion dashboard | Can miss partial failures | Inspect actual extracted text and chunks |
| Checking only similarity scores | Does not show whether candidates hold enough evidence | Compare against gold passages and facets |
| Changing embedding models without re-embedding | Mixes vector spaces | Create a new index generation |
| Reducing chunk size without evaluation | Increases fragmentation and candidate count | Benchmark chunk boundaries |
| Disabling the reranker directly in production | Can increase noise and alter quality | Compare raw/reranked results in testing |
| Logging full chunks and prompts | Creates an extra data leak vector | Log IDs, scores, and reason codes |
| Inspecting only the final response | Does not reveal whether data reached the prompt | Trace across every stage |

## 21. Troubleshooting Checklist

- [ ] A specific question and baseline passage exist for reproduction.
- [ ] Correct document ID, source revision, and corpus snapshot are confirmed.
- [ ] Passage appears in the extracted text.
- [ ] OCR and table/column structures have been inspected when applicable.
- [ ] Passage is present in the chunk output.
- [ ] Chunk retains sufficient headings, conditions, units, and metadata.
- [ ] Chunk has a valid embedding from the right model/version.
- [ ] Vector was upserted into the right collection/index.
- [ ] Index is searchable and was not overwritten by a stale revision.
- [ ] Tenant/ACL/status/version filters are verified condition by condition.
- [ ] Final query preserves entities, negations, versions, and scope.
- [ ] Similarity metric, threshold, and `topK` have been measured on benchmarks.
- [ ] Raw retrieval was compared against reranker output.
- [ ] Reranker output was compared against final context.
- [ ] Token budget does not drop mandatory evidence.
- [ ] Security filters were never removed to debug on production data.
- [ ] After fixing, a regression case was added and reindexing was controlled.
- [ ] Metrics, traces, and reason codes are in place to detect recurrence.

When a document has been ingested yet the required passage does not appear, trace one specific passage from source to final prompt. Confirm whether the parser extracted the content, chunks preserved sufficient context, embeddings and index have the right version, filters permit access, the query preserved intent, the retriever ranked the passage within `topK`, and the context assembler retained it. This layer-by-layer workflow identifies the root cause before changing configurations, avoiding unnecessary costs or weakening access control in a Spring AI RAG application.
