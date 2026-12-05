# Creating an Evaluation Query Set and Labeling Relevant Documents

To know whether a semantic search system finds the right documents, you need a representative set of queries and labels indicating which documents are truly relevant to each query. If you only test a few questions and judge results by intuition, the development team cannot objectively compare embedding models, chunking strategies, `topK`, similarity thresholds, or `VectorStore` configurations.

An evaluation dataset consists of queries, search scopes, and pre-determined relevance labels. For a Spring AI application using `EmbeddingModel` and `VectorStore`, this dataset lets you rerun the same group of queries across multiple retrieval configurations, measure quality with metrics such as Precision@k, Recall@k, MRR, and nDCG, and select the configuration best suited to your business needs.

This lesson focuses on building a representative query set, defining the evaluation unit, establishing consistent labeling rules, and managing a reliable label set for long-term use.

## 1. Why do you need an evaluation query set?

A system can return passages that sound relevant yet still fail to answer the question accurately. For example, the query “restore PostgreSQL connection after password change” might retrieve a document about general PostgreSQL configuration, whereas the document detailing how to update the secret and restart the connection pool is what is actually needed.

If reviewers only inspect the top few results, they may miss that the system omitted a critical document or ranked a merely topical document above a directly answering one. An evaluation set turns such observations into testable, comparable data.

A well-labeled query set helps you:

- Compare embedding models or providers on the same corpus.
- Measure the impact of chunk size, overlap, metadata, and preprocessing.
- Tune `topK`, `similarityThreshold`, and metadata filters.
- Identify weak query groups, such as error codes, Vietnamese queries, or questions requiring specific conditions.
- Track quality after updating documents, models, indexes, or Spring AI versions.
- Distinguish which changes genuinely improve retrieval from those that merely make results look different.

An evaluation set does not replace functional testing or security testing. It answers how relevant the retrieved results are across a defined set of scenarios.

## 2. Defining the unit of labeling

Before authoring queries, agree on the granularity at which search results are evaluated. In RAG systems, `VectorStore` typically returns chunks, while users may care about source documents. These two levels are related but not identical.

| Unit | Evaluation question | When appropriate |
|---|---|---|
| Document (document-level) | Does this source document contain the needed information? | System displays or routes to source documents |
| Chunk (chunk-level) | Does this specific passage provide useful evidence for the query? | RAG feeds passages directly into the generative model's context |
| Passage/section-level | Does this section or group of passages have enough context to answer? | Long documents, adjacent related chunks, or conditions that must stay together |

If evaluating at the chunk level, labels must reference stable chunk IDs. If evaluating at the document level, map retrieved chunks back to their source document IDs. Whenever possible, store both `documentId` and `chunkId` so you can analyze results at both levels.

Do not use file paths or display titles as unique identifiers if they can change. Use stable document IDs and record the corpus version. In Spring AI, `Document` metadata can store `sourceId`, `documentVersion`, `chunkIndex`, and position information; ensure these fields are preserved during ingestion.

## 3. Freezing corpus scope before labeling

A query can only be evaluated accurately when you know which dataset it searches over. The same question can have different answers depending on document version, tenant, effective date, or access permissions.

Before building a query set, record a corpus snapshot or at least a reproducible manifest:

- Source document IDs and versions.
- Chunk IDs and chunking version.
- Model ID/revision used to generate embeddings.
- Parser, OCR, or preprocessing pipeline version, if applicable.
- Key metadata used for filtering, such as tenant, status, document type, and effective date.
- Snapshot timestamp and data source.

When running evaluations, use the same snapshot across the configurations being compared. If the corpus changes between runs, metric differences may come from added or deleted data rather than changes in embeddings or retrieval.

For time-sensitive data, record the query reference time or effective date. For instance, a query about a policy applicable in 2024 must be evaluated against the document effective at that time, rather than automatically treating the newest policy as the right answer.

## 4. Collecting representative queries

Evaluation queries should reflect how real users phrase questions. Sources may include properly sanitized search logs, questions from support teams, scenarios created by domain experts, questions from user guides, and queries surfaced during testing.

Combine multiple sources:

1. **Real user queries:** reflect real phrasing, typos, abbreviations, and level of specificity.
2. **Expert-authored queries:** cover important scenarios that rarely appear in logs.
3. **Edge-case queries:** test error codes, API names, versions, negations, temporal conditions, and cases with no matching document.
4. **Multilingual queries:** include Vietnamese, English, or mixed phrasing if the corpus contains multilingual content.

Do not create queries solely by rewording document titles. Such queries are usually too easy and fail to represent how users describe problems when they do not yet know what documents exist.

### Stratifying by query type

Grouping queries helps expose uneven quality across scenarios.

| Query group | Example | What to test |
|---|---|---|
| Natural language | “How do I restore the connection after changing the password?” | Understanding meaning even when wording differs from docs |
| Technical terms | “PGvector HNSW ef_search” | Finding exact technical concepts |
| Identifiers | `ORA-01017`, `INC-2026-0412` | Matching exact codes without confusing similar ones |
| Multi-condition questions | “Guide for currently supported PostgreSQL 16” | Respecting version and scope constraints |
| Negation/opposite | “How to keep the service from restarting automatically” | Avoiding documents describing the opposite behavior |
| Multilingual | Vietnamese question against English documentation | Cross-lingual retrieval capability |
| Unanswerable queries | “Configuring an unimplemented feature” | Avoiding confident wrong answers |
| Filter-required queries | Question scoped to a specific tenant or document type | Whether filters restrict the dataset properly |

Stratification does not mean every group must have equal counts. Prioritize usage frequency, business importance, and the cost of retrieval errors. However, rare but high-impact groups should still have dedicated test queries.

## 5. Writing clear yet user-like queries

A good evaluation query must contain enough detail for annotators to understand the intent, without accidentally leaking the document title or answer when real users would not know them.

Poor example:

```text
Find document "Update secret when rotating database credentials".
```

This query almost copies the document title verbatim, so it mainly tests keyword matching.

More realistic example:

```text
The service cannot connect to the database after operations changed the password. What needs to be checked and updated?
```

The second query describes the situation and goal. Relevant documents might use terms such as “rotate credentials”, “update secret”, or “refresh connection pool”. This is a suitable scenario for evaluating semantic retrieval.

When authoring queries, record the intent or clarification notes for evaluators, but do not include those internal notes in the actual query string sent to `VectorStore`.

## 6. Designing the schema for an evaluation set

Separate the query list from the relevance judgment table. This allows one query to have multiple relevant documents and multiple annotators without duplicating the entire question.

### 6.1. Query set

A query record can store the following fields:

| Field | Meaning |
|---|---|
| `queryId` | Stable identifier of the query |
| `query` | String sent to the search system |
| `queryType` | Query category such as natural-language, identifier, or multilingual |
| `language` | Primary language of the query |
| `intent` | Brief description of search goal for evaluators |
| `filters` | Metadata conditions to apply when executing the query |
| `asOf` | Business reference time if the query is time-dependent |
| `split` | Group: dev, validation, or test |
| `source` | Query origin, containing no sensitive data |

Example `queries.jsonl`:

```json
{"queryId":"q-001","query":"The service cannot connect to the database after a password change. What should be checked?","queryType":"natural-language","language":"en","intent":"Find procedure to update credentials and restore connection","filters":{"tenantId":"tenant-a","status":"PUBLISHED"},"split":"test","source":"support-scenario"}
{"queryId":"q-002","query":"PGvector HNSW ef_search","queryType":"technical-term","language":"mixed","intent":"Find guide for tuning HNSW search parameter","filters":{"tenantId":"tenant-a"},"split":"test","source":"expert-authored"}
{"queryId":"q-003","query":"ORA-01017","queryType":"identifier","language":"en","intent":"Find troubleshooting guide for the exact Oracle authentication error code","filters":{"tenantId":"tenant-b"},"split":"validation","source":"incident-log-sanitized"}
```

Tenant values in the examples are only for illustrating the schema. In real datasets, use approved scopes and ensure annotators only have access to the corresponding corpus.

### 6.2. Relevance judgment table

A qrels (query relevance judgments) table stores relationships between queries and documents/chunks:

| Field | Meaning |
|---|---|
| `queryId` | Query reference |
| `documentId` | Stable source document ID |
| `chunkId` | Chunk ID when evaluating at chunk level |
| `relevance` | Relevance grade on the defined scale |
| `rationale` | Brief, grounded explanation for the label |
| `annotatorId` | Annotator or reviewer identifier |
| `judgmentVersion` | Version of the labeling guidelines |

TSV format example:

```text
query_id	document_id	chunk_id	relevance
q-001	doc-credential-rotation	chunk-04	3
q-001	doc-db-connection-pool	chunk-02	2
q-001	doc-postgresql-installation	chunk-01	1
q-001	doc-backup-policy	chunk-07	0
q-002	doc-pgvector-indexing	chunk-08	3
q-002	doc-vector-distance	chunk-03	2
```

A row with `relevance=0` means the document was reviewed and determined to be irrelevant. If a document has not been evaluated yet, keep its status as unjudged separately; never assume a missing qrels row means grade 0.

## 7. Defining the relevance scale

For many queries, binary labels are too coarse. A multi-level scale distinguishes documents that answer directly from those that merely share a topic.

A 0–3 scale can be used as follows:

| Score | Level | Suggested criteria |
|---:|---|---|
| 0 | Not relevant | Does not help answer the query or addresses a different topic |
| 1 | Weakly relevant | Same topic or provides background, but lacks required information |
| 2 | Partially relevant | Contains evidence or part of the answer, but misses key conditions, steps, or details |
| 3 | Highly relevant | Answers directly, matches scope, and provides sufficient basis for the query goal |

Example for the query “restore database connection after password change”:

- Document explaining how to update the secret and restart the connection pool: can be grade 3.
- Document on datasource configuration that does not cover credential changes: can be grade 2.
- Document on general PostgreSQL installation: can be grade 1.
- Document on database backups unrelated to authentication: grade 0.

Exact scores depend on business criteria. A document containing the exact word “password” that explains how to revoke access would not be considered highly relevant. Annotators must evaluate content and intent, not merely count matching words.

### When to use binary labels?

Binary labels (relevant/irrelevant) are easy to apply when the business only needs to know whether a result meets a minimum threshold. However, if multiple levels of usefulness exist, a graded relevance scale such as 0–3 or 0–4 is better suited for metrics like nDCG.

Pick one scale and keep its definitions consistent across an entire evaluation set version. Do not change the meaning of grade 2 across query groups without documenting explicit rules.

## 8. Writing labeling guidelines before assigning work

If two people interpret “relevant” differently, evaluation results will be unstable. Before bulk labeling, write concise guidelines with positive and negative examples.

Guidelines should answer:

1. Which goal of the query must the evaluator identify?
2. Must the document answer directly or is background information sufficient?
3. If an important condition is missing, what is the maximum score?
4. How should an on-topic document with the wrong version or wrong tenant be scored?
5. Is a chunk containing the answer without parent-chunk context considered useful?
6. When there is insufficient information to decide, which label should be used?
7. If a document conflicts with an authoritative source or is expired, how should it be handled?

Example rules:

- A document belonging to the wrong tenant or one the user lacks permission to view is not a valid result, regardless of content relevance.
- An expired document must not receive grade 3 for a query requesting current policy.
- A document explaining only general concepts without concrete procedures typically does not exceed grade 1 or 2, depending on intent.
- If relevance cannot be determined due to missing source or corrupted content, mark `needs-review` instead of guessing a score.

Guidelines must carry an effective date and version. When modifying definitions, record whether older labels remain valid or require re-labeling.

## 9. Relevance labeling workflow

A labeling workflow can follow these steps:

1. Lock the query set and corpus snapshot.
2. Collect candidate documents for each query.
3. Hide ranking order or candidate generation source whenever possible to reduce bias.
4. Present the query along with document content and necessary metadata to annotators.
5. Annotators read the content, apply guidelines, and assign a relevance grade.
6. Record brief rationales for important or borderline cases.
7. Route uncertain cases to `needs-review`.
8. Aggregate disagreements and perform adjudication.
9. Freeze the qrels version once completed.

Do not ask annotators to judge from titles or overly short snippets if full content is needed to determine relevance. When evaluating at chunk level, provide surrounding context when comprehension depends on adjacent passages, while clearly marking which chunk is being scored.

## 10. Building a diverse candidate pool to avoid bias

It is impossible to label every document in a large corpus for every query. A practical approach is to build a candidate pool from multiple retrieval methods and then label the merged set.

The candidate pool can include:

- Top results from the current embedding configuration.
- Results from an alternative embedding model or chunking baseline.
- Keyword/full-text search results.
- Documents identified by domain experts as authoritative answers.
- Relevant documents discovered in earlier investigations or support tickets.

Combining multiple sources reduces bias toward a single model. If you only label results returned by the model under test, documents missed by that model never enter qrels, artificially inflating Recall.

Record the candidate source and run ID for traceability. When computing metrics, distinguish judged documents from unjudged documents. Use deeper pooling or supplemental sampling whenever a new system returns many unjudged documents.

## 11. Distinguishing irrelevant from unjudged

This is a critical rule when building qrels:

- **Relevant:** an annotator reviewed the document and determined it is useful at some grade.
- **Irrelevant (grade 0):** an annotator reviewed the document and determined it does not help answer the query.
- **Unjudged:** the document has not yet been reviewed by an annotator.
- **Needs review:** reviewed, but evidence was insufficient to decide or there is a dispute.

Do not assign 0 to every document absent from qrels. An unjudged document might still be relevant; treating it as irrelevant distorts Precision/Recall and biases evaluation toward systems that surface already-pooled documents.

When a new retrieval run returns many unjudged documents, expand the candidate pool and label more items before concluding the system is better or worse.

## 12. Quality control and inter-annotator disagreement

For critical queries, assign at least two independent annotators to part or all of the candidate pool. Disagreements uncover unclear guidelines or genuinely ambiguous documents.

Checks you can run:

- Exact agreement percentage between annotators.
- Cohen's kappa for two annotators with categorical labels; use weighted kappa when grades are ordinal.
- Krippendorff's alpha when there are multiple annotators or missing data, configured for the appropriate measurement scale.
- Rate of `needs-review` labels and rate of cases requiring adjudication.
- Disagreement breakdown by query type, document type, and business group.

Do not treat a single agreement coefficient as sole proof of label quality. High agreement can occur when guidelines are trivial or data is imbalanced; low agreement can point to ambiguous questions or documents with closely adjacent relevance grades. Always inspect rationales and concrete examples.

### Adjudication

When two annotators disagree, a domain authority or evaluation committee reviews the query, document, guidelines, and rationales to assign the final label. Avoid mechanically taking an arithmetic average when two scores reflect a fundamental disagreement—for instance, one annotator gave 0 for wrong version while another gave 3 based solely on topical overlap.

Preserve each annotator's original label alongside the adjudicated final label. This helps trace sources of disagreement and refine guidelines without losing history.

## 13. Splitting dev, validation, and test sets

An evaluation set is typically partitioned for distinct purposes:

| Split | Purpose | Usage |
|---|---|---|
| Development | Experimenting with chunking, models, filters, and parameters | Safe for repeated iteration |
| Validation | Choosing among candidate configurations | Used for decision-making before locking config |
| Test | Estimating final quality on queries never used for tuning | Run periodically or for formal evaluation only |

Continuously tuning against test-set results turns the test set into development data, so scores no longer reflect generalization. Restrict access or enforce change controls on the test set.

Avoid placing paraphrased versions of the same scenario in both dev and test if that leaks information. Partition by intent, source, timeframe, or document group to reduce correlation across splits. For corpora updated over time, a time-based test split helps evaluate handling of newly added documents.

## 14. Labeling with access controls and metadata filters

In multi-tenant applications or systems with classified documents, relevance depends on more than content alone. A semantically accurate document that a user is not authorized to view is not a valid result for that query.

Query records should store expected filters/scope, such as tenant, document type, status, or effective date. During labeling, assess relevance strictly within the scope the user is actually permitted to search.

Example:

```json
{
  "queryId": "q-tenant-01",
  "query": "Payment failure handling procedure",
  "filters": {
    "tenantId": "tenant-a",
    "status": "PUBLISHED"
  },
  "scopePolicy": "only-documents-visible-to-tenant-a"
}
```

Do not put confidential data or unnecessary personal information into the evaluation set. If queries come from logs, strip or pseudonymize identifying details according to organizational data policies. Annotators should only view content necessary for their work and within their authorized permissions.

## 15. Complete example of a query set and qrels

Suppose a knowledge base holds three documents:

| ID | Main content |
|---|---|
| `doc-credential-rotation` | Updating secrets after password rotation and restoring connections |
| `doc-connection-pool` | Configuring and refreshing the connection pool |
| `doc-postgresql-backup` | Backing up and restoring PostgreSQL |

Query:

```json
{
  "queryId": "q-001",
  "query": "The service cannot connect to the database after a password change. What should be checked?",
  "queryType": "natural-language",
  "language": "en",
  "intent": "Restore connection after credential change",
  "split": "test"
}
```

Qrels:

| queryId | documentId | relevance | Rationale |
|---|---|---:|---|
| q-001 | doc-credential-rotation | 3 | Directly guides updating secrets after a password change |
| q-001 | doc-connection-pool | 2 | Covers refreshing the connection pool but omits full credential rotation |
| q-001 | doc-postgresql-backup | 0 | Discusses backup/restore only; does not help restore connection authentication |

A query can have multiple grade-3 documents if several independent sources each answer completely. There is no need to force a single top-labeled document if the business accepts multiple valid sources.

## 16. Running the evaluation set with Spring AI VectorStore

Spring AI provides the `VectorStore` abstraction for writing and searching documents. An evaluation harness can store queries and qrels separately from application code, then execute each query against the same configured `VectorStore`.

Example of a simple test harness:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

record EvaluationQuery(
        String queryId,
        String query,
        int topK,
        String filterExpression) {}

class RetrievalRunner {

    private final VectorStore vectorStore;

    RetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> run(EvaluationQuery item) {
        SearchRequest.Builder builder = SearchRequest.builder()
                .query(item.query())
                .topK(item.topK());

        if (item.filterExpression() != null
                && !item.filterExpression().isBlank()) {
            builder.filterExpression(item.filterExpression());
        }

        return vectorStore.similaritySearch(builder.build());
    }
}
```

This is an illustrative skeleton; adapt constructors, builder types, and filter construction to the Spring AI release in use. In a production harness, also record run ID, model ID, corpus snapshot, chunking config, filters, and execution timestamp alongside results.

When running tests, map each returned `Document` to its stable `documentId` or `chunkId`. This may come from the ID or metadata depending on ingestion design and `VectorStore` implementation. If a backend generates new IDs on every ingest without retaining a source mapping, evaluating against qrels becomes difficult.

Retrieval outputs should be saved as a run file:

```text
query_id	rank	document_id	score	model_id	index_version
q-001	1	doc-credential-rotation	0.91	embedding-model-a	corpus-v3
q-001	2	doc-connection-pool	0.84	embedding-model-a	corpus-v3
q-002	1	doc-pgvector-indexing	0.89	embedding-model-a	corpus-v3
```

Scores in the example are solely to illustrate format. Score semantics depend on the vector store and metric; do not compare raw scores directly across different models or backends without normalization and verification of how they are computed.

## 17. Validating qrels completeness

Before calculating metrics, verify:

- Every `queryId` in the query set is unique and has non-empty query text.
- Every qrels record references an existing query.
- Every `documentId` or `chunkId` exists in the corpus snapshot.
- Relevance grades fall within the published scale.
- No duplicate-key qrels rows exist unless explicitly permitted by data rules.
- Unjudged status is preserved separately rather than converted to grade 0.
- Query filters and corpus scope are stored in enough detail to reproduce runs.
- Queries with no matching document are clearly marked as no-answer/known-empty once verified.
- Conflicting labels have been adjudicated or remain flagged for review.

For unanswerable queries, empty qrels are meaningful only once evaluators have confirmed no suitable document exists in the corpus snapshot. Without inspecting an adequate candidate pool, a query cannot be declared no-answer.

## 18. Common mistakes when building an evaluation set

- **Using overly easy queries:** copying document titles as queries produces artificially optimistic results.
- **Sourcing queries from one channel:** misses varied phrasing, user segments, and rare edge cases.
- **Not freezing the corpus:** comparing runs on different data and attributing the change to the model.
- **Inconsistent document-level and chunk-level labels:** qrels reference documents while results score chunks without a mapping.
- **Assigning 0 to unjudged documents:** corrupts labels and skews metrics.
- **No guidelines:** annotators score the same kind of document using different criteria.
- **Lack of a diverse candidate pool:** qrels contain only one model's outputs, biasing Recall.
- **Test set leakage:** repeatedly tuning on test results destroys independence of final scores.
- **Ignoring filters and access rights:** content-relevant documents that are invalid within user scope.
- **Unversioned labels:** impossible to tell whether metric shifts come from model updates or edited relevance judgments.

## 19. Workflow for maintaining an evaluation set

An evaluation set is an asset that should be managed like code and test data. When new documents, queries, or business rules arrive, update it under change control:

1. Log new queries or scenario groups to add.
2. Identify the relevant corpus snapshot and access-control scope.
3. Gather candidates from multiple retrieval methods and domain experts.
4. Label according to versioned guidelines.
5. Adjudicate disagreements and store rationales.
6. Run qrels and split checks to prevent duplicates or leakage.
7. Bump the evaluation set version and record a changelog.
8. Run baselines on the new version before comparing candidate retrieval configurations.

Never silently edit test-set labels to make a specific model score higher. If an erroneous label is found, record the reason, approver, and version change; you may need to rerun prior baselines on the updated version for fair comparison.

## 20. Pre-use evaluation checklist

- [ ] Clearly defined document-level, chunk-level, or passage-level granularity.
- [ ] Frozen corpus snapshot and source/chunk ID mappings.
- [ ] Query set contains both real-world and edge-case queries.
- [ ] Key query groups are stratified and adequately represented.
- [ ] Each query specifies intent, language, and required filter/scope.
- [ ] Relevance scale has definitions and examples for every level.
- [ ] Labeling guidelines are versioned and specify how to handle ambiguity.
- [ ] Candidate pool comes from multiple retrieval sources or experts.
- [ ] Irrelevant, unjudged, and needs-review statuses are kept distinct.
- [ ] Major disagreements have been adjudicated.
- [ ] Dev/validation/test splits prevent leakage.
- [ ] Qrels reference valid IDs and the exact corpus version.
- [ ] Query filters accurately reflect access rights and business scope.
- [ ] Run outputs log model, index, chunking, filters, and retrieval parameters.
- [ ] Evaluation set is versioned with a change history.

## References

- [Stanford Information Retrieval Book – Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [TREC – Text REtrieval Conference](https://trec.nist.gov/)
- [BEIR – A Heterogeneous Benchmark for Information Retrieval](https://github.com/beir-cellar/beir)
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
