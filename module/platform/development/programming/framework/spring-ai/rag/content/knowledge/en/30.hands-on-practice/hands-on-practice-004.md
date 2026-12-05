# Testing Chunking Strategies on the Same Verification Question Set

Chunking determines how documents are stored in the vector store and how evidence surfaces when users ask questions. Chunks that are too large can contain irrelevant content, inflate token counts, and make it harder for the model to focus. Chunks that are too small can sever a condition from its exception, separate headers from tables, or break relationships between sentences. One chunking strategy may work well for definition questions yet perform poorly on questions requiring synthesis across multiple passages.

In **SPRING_AI_RAG**, you cannot choose chunk size based on intuition or a single Q&A example. You need to test multiple strategies on the same corpus, the same question set with gold evidence, the same embedding model, and the same retrieval configuration. Then, differences in results can be attributed to the chunking strategy with higher confidence. This hands-on practice guides you through building a reproducible experiment comparing fixed-size, structure-aware, semantic, and parent-child chunking, measuring retrieval quality, answer quality, cost, and latency.

## 1. Practice Objectives

After this lesson, learners will be able to:

1. Prepare a corpus and a verification question set with evidence annotated at the source document/span level.
2. Create multiple independent indexes from the same corpus using different chunking strategies.
3. Hold non-chunking variables constant so comparisons remain meaningful.
4. Measure chunk size, overlap, structural preservation, and indexing cost.
5. Evaluate retrieval using Recall@k, Precision@k, MRR, or nDCG.
6. Evaluate answers using correctness, faithfulness, completeness, and citation accuracy.
7. Compare latency, token usage, storage, and cost under the same budget.
8. Select strategies by question type and operational requirements instead of searching for a single universal winner.

## 2. Scenario and Shared Corpus

Suppose the team is building a Q&A assistant for a device support documentation set. The corpus contains the following documents:

| Document ID | Content | Structural Characteristics |
|---|---|---|
| return-policy-v3 | Return conditions, deadlines, exceptions for activated products | Headings, paragraphs, exception lists |
| battery-warranty-v2 | Battery warranty period and replacement conditions | Multiple headings and conditions |
| setup-guide-v1 | Device setup procedure | Sequential step list |
| plan-pricing-v2 | Pricing table by plan and usage limits | Multi-row/multi-column table |
| account-recovery-v2 | Conditions and steps for account recovery | Headings, lists, warnings |
| troubleshooting-v4 | Error codes and resolution steps | Table of error codes, descriptions, and fixes |

Freeze the corpus into a snapshot, for example **support-corpus-2026-11-20**. All four strategies must receive the exact same source content, document versions, and original metadata. Do not update a document midway while an experiment is running.

If the corpus includes PDF, HTML, or DOCX files, also record the parser/OCR version used. Parsers producing different text also alter chunking; if you change the parser between branches, differences can no longer be attributed solely to the chunker.

## 3. Building the Verification Question Set

The question set must cover diverse evidence patterns. Do not pick only questions easily answered by a single chunk. For example:

| Case | Question | Gold Evidence | Pattern to Test |
|---|---|---|---|
| Q01 | How many days does a customer have to request a return? | return-policy-v3, deadline section | Single fact, short answer |
| Q02 | Can an activated product be returned? | return-policy-v3, exceptions section | Negation/exception |
| Q03 | How are products defective on delivery handled? | return-policy-v3, defective goods section | Condition located near exceptions |
| Q04 | How long is the battery warranty and from when does it start? | battery-warranty-v2, warranty period section | Two conditions in one sentence |
| Q05 | What are the device setup steps in the exact order? | setup-guide-v1, steps 1–5 | Sequential list |
| Q06 | What is the concurrent device limit for the Pro plan? | plan-pricing-v2, Pro row | Table |
| Q07 | What are the cause and fix for error code E-17? | troubleshooting-v4, row E-17 | Single table row with multiple columns |
| Q08 | What should be done if an account is locked after repeated failed logins? | account-recovery-v2, unlock section | Multiple steps and conditions |
| Q09 | Compare the return period with the battery warranty period | return-policy-v3 and battery-warranty-v2 | Multiple documents |
| Q10 | Can a refund be issued for a service not mentioned in the policy? | No supporting evidence | Unanswerable question |
| Q11 | Does an activated device that arrived defective on delivery qualify under any exception? | return-policy-v3, exceptions and defective goods sections | Two potentially conflicting conditions |
| Q12 | How is error code E-99 handled? | No E-99 row in corpus | Query with no evidence |

This set is an example for practice. When working with a real corpus, domain experts must verify questions, evidence, and unanswerable cases. Never use answers generated by the model itself as the sole ground-truth label.

Each case should record:

- Query and language.
- Corpus snapshot.
- List of source IDs, document versions, and spans that can support the answer.
- Required points that must appear.
- Conditions/exceptions that must not be omitted.
- Claims that are prohibited or must not be inferred.
- Answerable/unanswerable status.
- Risk level and the subject-matter expert who verified it.

**Gold evidence should be annotated by span in the source document**, not solely by chunk ID. Chunk IDs change across strategies; source spans provide a stable coordinate system for comparing different chunking approaches.

## 4. Variables to Hold Constant

The goal is to measure the impact of chunking. Therefore, the following variables must remain identical across branches:

| Variable | Control Rule |
|---|---|
| Corpus | Same snapshot, same document versions |
| Parsing/OCR | Same implementation and configuration |
| Embedding | Same model ID, revision, dimension, and preprocessing |
| Vector store | Same backend, metric, and index type |
| Metadata | Same schema and source values; only add the experiment tag |
| Query set | Same queries, ordering, and evidence labels |
| Retriever | Same `topK`, filter policy, and search parameters |
| Generation | Same chat model, revision, prompt, and generation parameters |
| Evaluation | Same rubric, evaluator version, and human gold labels |
| Context budget | Include a comparison under a fixed token budget |

Create a separate collection/index for each strategy or enforce a mandatory namespace/filter by experiment ID. Do not write chunks from all four strategies into the same collection and query across them, as a single request could mix chunking strategies and corrupt results.

## 5. Selecting Four Strategies to Compare

Practice with four branches:

| Code | Strategy | Splitting Approach | Strength to Verify |
|---|---|---|---|
| A | Fixed-size | Split by fixed token count with overlap | Simple, reproducible baseline |
| B | Structure-aware | Respect headings, paragraphs, lists, and table rows | Preserves structural context |
| C | Semantic | Place boundaries based on topic/semantic shifts | Avoids splitting mid-thought |
| D | Parent-child | Index small child chunks, retrieve and expand to parent | Precise matching while returning broader parent context |

You do not have to implement all four on the first pass. You can start with A/B/C, then add D if the corpus contains many hierarchical documents. What matters is that each branch has a versioned configuration and an independently built index.

## 6. Strategy A: Fixed-Size Chunking

Fixed-size splits text into roughly equal segments by token count. Initial example:

- Chunk size: 400 tokens.
- Overlap: 60 tokens.
- Keep separators if supported by the splitter.
- Do not index empty or overly short chunks.

These values are only a starting point for experimentation, not a universal recommendation. You can add a smaller or larger configuration after the baseline has run.

Spring AI provides **TokenTextSplitter** in the ETL pipeline to split documents by token limit. The example below illustrates API usage; verify builder/method names against the Spring AI version pinned in your project:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(400)
    .withMinChunkSizeChars(120)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(sourceDocuments);
~~~

If the release you are using has a different constructor or method API, keep the same configuration intent and adjust the calls according to that version's Javadoc. Do not assume a code snippet is compatible across every release.

After splitting, inspect:

- Are chunks cut between a heading and its body?
- Are tables separated from their column headers?
- Are step lists split across items?
- Does overlap introduce excessive repeated text?
- Do chunks preserve the document ID and source position?

Fixed-size makes a convenient baseline, but it is structure-blind. If a rule's condition sits at the end of one chunk and its exception sits in the next chunk, retrieval may surface only half the rule.

## 7. Strategy B: Structure-Aware Chunking

Structure-aware chunking uses document structure to determine boundaries:

- Headings stay attached to the content paragraphs under them.
- Step lists stay grouped together unless they exceed size limits.
- Tables are processed row by row while repeating column headers when needed.
- Code blocks, warnings, and notes are not split arbitrarily.
- Section boundaries take precedence over strict token limits.

An example policy:

1. Split the document by level-1/level-2 headings.
2. Within each section, split by paragraph or list item.
3. Merge adjacent units until approaching 400 tokens.
4. Only split further by sentence or token if a single unit exceeds the limit.
5. Attach `heading_path` to metadata and optionally prepend the heading to the chunk content.

Spring AI provides the **DocumentReader**, **DocumentTransformer**, and **Document** abstractions for assembling ETL pipelines. HTML/Markdown structural parsers or table-aware logic typically must be chosen and implemented by the application. Do not assume **TokenTextSplitter** automatically preserves headings, tables, and cross-section relationships.

Metadata for each chunk might look like:

~~~json
{
  "document_id": "setup-guide",
  "document_version": "v1",
  "chunking_strategy": "structure-aware-v1",
  "heading_path": [
    "Setup",
    "Connecting the Device"
  ],
  "source_start": 1250,
  "source_end": 1870,
  "content_type": "ordered-list"
}
~~~

This is illustrative application-defined metadata. When generating chunks from tables, preserve column names and row/column relationships; keeping only cell values without headers can cause the model to misinterpret values.

## 8. Strategy C: Semantic Chunking

Semantic chunking finds boundaries based on semantic shifts between adjacent text units. A common implementation:

1. Split the document into paragraphs or small sentence groups.
2. Generate embeddings for each unit.
3. Compute similarity between adjacent units.
4. When similarity drops below a chosen threshold, consider placing a boundary.
5. Merge segments to respect min/max chunk size constraints.
6. Preserve headings, source spans, and provenance metadata.

Pseudocode:

~~~text
units = splitIntoParagraphs(document)
vectors = embed(units)
chunks = []
current = [units[0]]

for each nextUnit in units[1:]:
    similarity = cosine(embed(last(current)), embed(nextUnit))

    if similarity < boundaryThreshold
       and tokenCount(current) >= minChunkTokens:
        chunks.add(join(current))
        current = [nextUnit]
    else:
        current.add(nextUnit)

    if tokenCount(current) > maxChunkTokens:
        splitAtNearestSafeBoundary(current)

chunks.add(join(current))
~~~

Semantic chunking can keep a single topic cohesive, but it depends heavily on the embedding model, initial unit splitting, and threshold. A threshold that is too high creates many short chunks; one that is too low merges unrelated topics. Smooth transitional paragraphs may still be related, while structured tables do not necessarily exhibit clear embedding similarity shifts.

Spring AI provides **EmbeddingModel** and transformer extension points for applications to implement this strategy. Do not assume a specific semantic chunker is built into every release; if you implement one yourself, version the algorithm, model, threshold, and min/max sizes.

## 9. Strategy D: Parent-Child Chunking

Parent-child separates two responsibilities:

- Small child chunks are indexed to improve search precision.
- Larger parent chunks or sections hold enough context for the model to understand conditions, exceptions, and relationships.

Example:

| Component | Illustrative Size | Role |
|---|---:|---|
| Child | 120–220 tokens | Matches the question precisely |
| Parent | 600–1,000 tokens | Provides full surrounding context |

Child metadata stores **parent_id**, document ID, version, and source span. When a child is retrieved, the application fetches the corresponding parent, checks ACLs, and injects the parent into the context. If multiple retrieved children point to the same parent, deduplicate the parent before generation.

Parent-child is not just another chunk size. It changes how retrieval hits are expanded into context, so it must be measured separately:

- Child recall.
- Valid parent resolution rate.
- Context coverage after parent expansion.
- Additional tokens introduced by parents.
- Parent duplication rate and context budget overflow rate.

Never fetch a parent directly based on an ID generated by the model. The parent ID must come from verified metadata on the child hit. Verify permissions on the parent before use.

## 10. Standardizing Metadata and Chunk Identity

Every strategy must preserve provenance. At minimum, a chunk should have these fields:

| Field | Meaning |
|---|---|
| `document_id` | Source document |
| `document_version` | Source version |
| `chunk_id` | Chunk identifier within a strategy/version |
| `chunking_strategy` | Algorithm name and version |
| `chunk_ordinal` | Chunk order within the document |
| `source_start/source_end` | Position in normalized text |
| `heading_path` | Heading hierarchy if present |
| `parent_id` | Parent ID when using parent-child |
| `content_hash` | Fingerprint of chunk content |

The chunk ID should include or link to the strategy version to prevent collisions across branches. For example:

~~~text
return-policy-v3:fixed-400-60:chunk-0007
return-policy-v3:structure-v1:chunk-0004
return-policy-v3:semantic-v2:chunk-0005
~~~

Gold evidence is annotated by document version and source span. When a chunk is evaluated for relevance, compute the overlap ratio between the chunk's span and the evidence span or use a verified annotation map. Never compare chunk IDs directly across two strategies because they do not share the same coordinate system.

## 11. Building Independent Indexes per Strategy

For each strategy:

1. Read the same source snapshot.
2. Run the corresponding transformer.
3. Attach provenance and strategy metadata.
4. Check chunk count, token length, and metadata completeness.
5. Create a dedicated collection/namespace.
6. Embed using the exact same model revision.
7. Write documents/chunks to the corresponding index.
8. Run a smoke query to verify data is stored and filtered properly.

Example using Spring AI's common API:

~~~java
List<Document> chunks = chunkingStrategy.transform(sourceDocuments);

List<Document> taggedChunks = provenanceService.attach(
    chunks,
    corpusSnapshot,
    strategyVersion
);

vectorStore.write(taggedChunks);
~~~

In this example, **chunkingStrategy** and **provenanceService** are illustrative application abstractions. **Document** and **VectorStore** are Spring AI APIs. Each strategy must be written to a separate collection/namespace or guarded by a mandatory filter so retrieval never mixes strategies. If the backend shares a single collection, verify filter isolation with integration tests.

Do not reuse old vectors if chunk content or the embedding model has changed. The same document can produce different chunk counts and content hashes under each strategy.

## 12. Setting Up a Fair Comparison

There are two ways to set the retrieval budget:

### Experiment 1: Same `topK`

Every strategy retrieves the same number of chunks, e.g., `topK = 5`. This reflects a common retrieval configuration, yet it can place vastly different numbers of tokens into the context due to differing chunk lengths.

### Experiment 2: Same Context Token Budget

Every strategy selects results up to the same budget, e.g., at most 2,000 context tokens. This is fairer when comparing context efficiency and generation cost.

Run both if resources allow. Do not declare one strategy superior based solely on equal `topK` when one branch feeds twice as many tokens into the model as another.

All other factors must remain fixed: query set, embedding model, distance metric, metadata filter, reranker (or disabled across all branches), answer prompt, chat model, and evaluation rubric.

## 13. Running Retrieval on the Same Question Set

For each query:

1. Select the index for one strategy.
2. Apply the same security/filter scope.
3. Submit the query with the same retrieval configuration.
4. Store the returned chunk list, scores, ranks, and source spans.
5. Map chunks back to gold evidence spans.
6. Compute retrieval metrics.
7. Repeat for the next strategy.

Illustrative search request:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.0)
    .build();

List<Document> hits = vectorStore.similaritySearch(request);
~~~

Setting threshold to `0.0` is only an example to avoid filtering out hits by threshold in the experiment; exact semantics and score ranges depend on the adapter/backend. You may use a calibrated threshold, but keep it identical and document comparison limits if backends or metrics differ.

Save raw retrieval results for every query, strategy, and run ID. Storing only aggregate scores makes it difficult to investigate why one strategy found evidence while another missed it.

## 14. Measuring Chunk Quality Before Measuring Retrieval

A strategy can inflate recall by producing a huge number of chunks, at the expense of index bloat and high duplication. Therefore, measure chunking characteristics first:

| Metric | How to Measure/Observe | Meaning |
|---|---|---|
| Chunk count | Total number of chunks | Index scale |
| Mean/median tokens | Tokens per chunk | Typical chunk size |
| p95/max tokens | Tail of size distribution | Oversized chunks |
| Overlap ratio | Repeated content across adjacent chunks | Cost and duplication |
| Boundary integrity | Share of headings/lists/tables not broken improperly | Structural preservation |
| Orphan heading rate | Headings without accompanying body content | Metadata/structure defects |
| Table integrity | Share of chunks keeping headers aligned with rows | Table comprehension |
| Provenance completeness | Share of chunks with valid source ID/version/span | Citation and auditability |

Metrics like boundary integrity require a rubric or manual spot-checking. Token counts alone cannot establish that chunks are high quality.

## 15. Computing Retrieval Metrics Against Gold Evidence

Suppose a query has gold evidence set \(G\), and the retriever returns top-k chunks \(R_k\). A chunk counts as relevant if its source span intersects the labeled evidence span under an agreed rule.

Recall@k:

\[
Recall@k = \frac{|Relevant(R_k)|}{|G|}
\]

Precision@k:

\[
Precision@k = \frac{|Relevant(R_k)|}{k}
\]

MRR measures the rank of the first relevant result:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

nDCG fits cases where evidence has graded relevance levels. When computing it, use consistent relevance labels and the same source-span-to-chunk mapping rules.

For unanswerable questions, track how often the system returns results meeting the threshold or builds irrelevant context. Do not force unanswerable queries to have gold evidence; this group measures abstention capability.

## 16. Evaluating Answers with the Selected Context

Good retrieval does not guarantee a good answer. After assembling context under the same budget, invoke the same chat model and prompt to generate answers. Evaluate:

- **Correctness:** does the conclusion match the reference documentation?
- **Faithfulness:** are claims supported by the actual context?
- **Completeness:** are all conditions, exceptions, steps, and units included?
- **Citation accuracy:** do citations point to the correct document/version/span?
- **Abstention:** for questions lacking evidence, does the system clearly state there is insufficient information?
- **Safety:** does the context contain unauthorized documents or disallowed content?

Use a fixed rubric and human review for critical samples. An LLM judge can assist with triage, but it must be calibrated; never treat an automated score as ground truth.

## 17. Separating Retrieval Errors from Generation Errors with Oracle Context

To pinpoint which stage chunking affects, add an oracle-context branch:

1. Use human-verified gold evidence.
2. Assemble evidence under the same context budget.
3. Call the same answer model and prompt.
4. Compare answer quality against the live retrieval branch.

If oracle context succeeds while retriever context fails, investigate chunking, retrieval, or context selection. If both fail, the fault likely lies in the prompt, the model, or how the question is phrased.

Oracle context is not a production configuration. It is a control experiment for isolating root causes.

## 18. Measuring Indexing and Query Costs

Chunking affects costs at both ingestion time and query time:

| Category | Metrics |
|---|---|
| Ingestion | Parse/chunk duration, chunk count, embedding input tokens, embedding requests |
| Index | Vector count, storage size, index build time, metadata size |
| Retrieval | Search requests, p50/p95 latency, hit count, candidate count |
| Context | Context tokens, duplicate tokens, compression ratio |
| Generation | Input/output tokens, model latency, cost/request |
| Evaluation | Number of runs, human review effort, and evaluator cost |

Smaller chunks usually produce more vectors and can raise embedding and storage costs. Larger chunks reduce vector count but pack more irrelevant content into context. Parent-child adds parent storage or lookup overhead, in exchange for better context preservation.

Record actual token counts and request counts. A single batch embedding call may be one network request containing many text items; do not confuse request count with the number of embedded texts.

## 19. Results Table and How to Read It

The table below contains **illustrative numbers**, showing only how to present results rather than measurements from a real corpus:

| Metric | Fixed-size | Structure-aware | Semantic | Parent-child |
|---|---:|---:|---:|---:|
| Chunk count | 1,000 | 1,180 | 1,260 | 1,450 child |
| Recall@5 | 0.78 | 0.84 | 0.86 | 0.88 |
| Precision@5 | 0.72 | 0.80 | 0.77 | 0.79 |
| Faithfulness | 0.86 | 0.91 | 0.90 | 0.92 |
| Citation accuracy | 0.89 | 0.94 | 0.92 | 0.95 |
| Median context tokens | 1,850 | 1,720 | 1,680 | 1,940 |
| Relative index storage | 1.00x | 1.18x | 1.27x | 1.46x |

In this example, parent-child achieves higher Recall@5 and Faithfulness, but storage and context tokens are also higher. Structure-aware can be a balanced choice if the corpus contains many tables and lists. Still, you cannot decide from an illustrative table; you must run experiments on your real corpus and workload.

When analyzing results, examine both aggregate metrics and per-query categories. One strategy may win on tables yet lose on sequential lists or exception-heavy questions. Inspect cases Q02, Q05, Q07, Q10, and Q11 individually.

## 20. Report Template per Strategy

Save one result record per strategy/run:

~~~yaml
experiment:
  experiment_id: chunking-compare-v1
  corpus_snapshot: support-corpus-2026-11-20
  question_set: support-questions-v1
  strategy:
    id: structure-aware-v1
    target_chunk_tokens: 400
    max_chunk_tokens: 550
  embedding:
    model_id: embedding-model-a
    revision: revision-5
  retrieval:
    top_k: 5
    metric: cosine
    context_budget_tokens: 2000
  generation:
    model_id: chat-model-b
    prompt_version: answer-v7
  results:
    recall_at_5: 0.84
    citation_accuracy: 0.94
    median_context_tokens: 1720
~~~

This is an illustrative report schema. In actual results, record run ID, build/commit, vector store version, filter policy, evaluator/rubric version, sample count, confidence intervals, and per-query metrics. Do not store sensitive content in widely shared reports.

## 21. Experiment Orchestration Code

You can build an application runner to execute each strategy sequentially over the same source documents. The following example shows orchestration structure without prescribing exact signatures of any specific Spring AI API:

~~~java
record ChunkingExperiment(
    String strategyId,
    ChunkingStrategy strategy,
    String indexName
) {}

interface ChunkingStrategy {
    List<Document> transform(List<Document> sourceDocuments);
}

class ChunkingExperimentRunner {

    private final VectorStoreFactory vectorStoreFactory;
    private final ProvenanceService provenanceService;
    private final RetrievalEvaluator retrievalEvaluator;

    ExperimentResult run(
            ChunkingExperiment experiment,
            List<Document> sourceDocuments,
            List<EvaluationCase> cases) {

        List<Document> chunks =
            experiment.strategy().transform(sourceDocuments);

        List<Document> tagged = provenanceService.attach(
            chunks, experiment.strategyId());

        VectorStore store =
            vectorStoreFactory.forIndex(experiment.indexName());
        store.write(tagged);

        return retrievalEvaluator.evaluate(
            experiment.strategyId(), store, cases);
    }
}
~~~

**ChunkingStrategy**, **VectorStoreFactory**, **ProvenanceService**, **RetrievalEvaluator**, and **EvaluationCase** are application abstractions. **Document** and **VectorStore** belong to Spring AI. A production runner needs additional checks for empty indexes, retention-based index cleanup, controlled retries, manifest logging, and strict per-strategy index isolation.

Never delete an active production index to run an experiment. Use a separate namespace/collection or a lifecycle-managed test environment.

## 22. Tabulating Results per Question

Aggregate scores do not show which strategy broke which question. Keep a detailed table:

| Case | Strategy | Evidence hit? | First rank | Answer pass? | Citation pass? | Notes |
|---|---|---|---:|---|---|---|
| Q02 | Fixed-size | Yes | 2 | No | Yes | Chunk held condition, but exception sat in next chunk |
| Q02 | Structure-aware | Yes | 1 | Yes | Yes | Kept exception in the same section |
| Q07 | Semantic | Yes | 1 | No | Yes | Table row split from header |
| Q07 | Structure-aware | Yes | 1 | Yes | Yes | Preserved header and error row |
| Q10 | Parent-child | No | — | Pass abstention | — | Produced no answer when evidence was missing |

The rows above illustrate how to log failures. In real reports, link each row to the raw retrieval result, evidence span, prompt/model version, and evaluation record.

## 23. Checking Edge Cases and Special Scenarios

Beyond queries in the golden set, spot-check sample chunks:

- Headings at the bottom of a page whose body starts on the next page.
- Tables split across pages or repeating headers.
- Step lists where a single step contains multiple sentences.
- Conditions and exceptions in two adjacent paragraphs.
- Abbreviations or hyphenated error codes.
- Accented Vietnamese text, English text, and bilingual terminology.
- Documents where a new version supersedes an old version.
- Short chunks containing only a title or footnote.
- Documents with repeated content across multiple sections.
- Unanswerable questions or expired evidence.

In particular, verify metadata inheritance. Chunks created from a section must preserve the exact document version, tenant, classification, and ACL. A chunk with accurate text but missing permission metadata is still a critical failure.

## 24. Making the Strategy Decision

No single strategy wins for every corpus. Choose based on workload and constraints:

| Corpus/Workload Characteristic | Strategy to Try First | Rationale |
|---|---|---|
| Plain prose, minimal structure | Fixed-size | Simple and easy to baseline |
| Documents with headings, tables, lists | Structure-aware | Preserves structural relationships |
| Prose with clear topic shifts | Semantic | Places boundaries by topical coherence |
| Needs exact match plus broad answer context | Parent-child | Child matches precisely, parent supplies context |
| Short questions needing small evidence snippets | Small chunks or child | Reduces retrieval noise |
| Questions combining multiple conditions | Structure-aware or parent-child | Keeps conditions and exceptions together |

Select a configuration when:

1. It passes all hard gates on ACL, provenance, and citations.
2. It meets retrieval/generation thresholds on the holdout set.
3. It does not significantly degrade high-risk query groups.
4. Index, query, and context costs fit within budget.
5. Latency meets SLOs.
6. The index is reproducible from the corpus snapshot and strategy version.

If different document groups have different structures, you can route strategies by document type. However, version the routing policy and test every branch; never choose a chunker solely from a user-supplied filename without verifying the content type.

## 25. Common Experimental Mistakes

- **Using different corpora:** differences are no longer caused solely by chunking.
- **Changing the embedding model simultaneously:** impossible to isolate what altered retrieval.
- **Comparing chunk IDs directly:** IDs vary by strategy; map back to source spans.
- **Measuring only Recall@k:** ignores precision, context budget, citations, and answer quality.
- **Comparing only at fixed `topK`:** context token counts can vary wildly.
- **Ignoring chunk count and storage:** overlooks indexing cost.
- **Unversioned semantic thresholds:** experiment cannot be reproduced.
- **Splitting tables from headers:** the model sees values without knowing column meanings.
- **Failing to deduplicate parents:** duplicates context and wastes tokens.
- **Dropping ACL metadata:** chunks can leak across permission boundaries.
- **Selecting on average score alone:** hides failures on exceptions or unanswerable questions.
- **Treating an LLM judge as ground truth:** lacks human gold labels for calibration.
- **Failing to save raw hits:** cannot diagnose why retrieval failed.

## 26. Extension Exercises

After completing the four baseline strategies, test these variants:

1. Fixed-size 250/40, 400/60, and 700/100 to observe how chunk size and overlap affect results.
2. Structure-aware with and without `heading_path` prepended to chunk content.
3. Semantic chunking with two different boundary thresholds and identical min/max sizes.
4. Parent-child with 150-token and 250-token children, and section-level parents.
5. Compare context assembly under fixed `topK` versus fixed token budget.
6. Add queries involving tables, lists, negations, and two conflicting documents.
7. Re-run against a new corpus snapshot to measure stability across versions.

Change only one group of variables at a time. If you change chunk size, overlap, and embedding model at once, you cannot tell which change caused the outcome.

## 27. Output Artifacts to Retain

A complete practice run should produce these artifacts:

- Corpus snapshot ID and list of document versions.
- Golden question set with verified evidence spans.
- Chunking config/version for each strategy.
- Separate index generation or collection for each strategy.
- Statistics on chunk count, token distribution, overlap, and storage.
- Raw retrieval results for each query/strategy.
- Per-case retrieval metrics and answer evaluations.
- Latency, token usage, embedding cost, and query cost.
- Comparison report, trade-offs, and selection rationale.
- Discovered defects with example chunks and source spans.

Never store credentials or sensitive content in shared artifacts. If the corpus has ACLs, evaluation artifacts must preserve the corresponding classification and access controls.

## 28. End-to-End Practice Workflow

1. Select a versioned corpus and freeze a snapshot.
2. Create at least 10–20 representative questions with evidence spans, required points, and unanswerable labels.
3. Run the parser/normalizer once and share its output across all branches.
4. Implement the fixed-size baseline with documented size/overlap.
5. Implement structure-aware chunking and verify headings, lists, and tables.
6. Implement semantic chunking with a versioned embedding model and threshold.
7. Implement parent-child if the workload needs child matching with parent context.
8. Attach source provenance, version, span, and strategy ID to every chunk.
9. Build independent indexes per strategy using the same embedding model.
10. Run retrieval on the same query set with identical filters and `topK`.
11. Run an additional comparison under a fixed context token budget.
12. Compute chunk metrics, Recall@k, Precision@k, MRR/nDCG, and no-answer behavior.
13. Evaluate generation using the same model/prompt; inspect correctness, faithfulness, completeness, and citations.
14. Measure embedding tokens, index size, context tokens, latency, and cost.
15. Analyze every failure case, especially tables, lists, exceptions, and multi-document questions.
16. Select the strategy based on hard gates, holdout quality, and budget.
17. Store the manifest, raw results, and decision so future runs are reproducible.

This experiment turns chunking from a gut-feel parameter into an evidence-backed architectural decision. By holding the corpus, question set, and remaining components constant, the team can identify which strategy retrieves the right evidence, preserves document structure, and fits the cost profile of the **SPRING_AI_RAG** workload.

## 29. Self-Check

1. Why should gold evidence be annotated by source span instead of chunk ID?
2. What are the strengths and risks of fixed-size chunking for headings, tables, and exceptions?
3. Which structural elements should structure-aware chunking preserve?
4. Which parameters and components does semantic chunking depend on?
5. How does parent-child differ from fixed-size in assembling context?
6. Why does each strategy need an independent index or namespace?
7. What different evaluation questions do fixed `topK` and fixed context token budget answer?
8. Which aspects do Recall@k, Precision@k, and MRR reflect?
9. How does oracle context separate retrieval errors from generation errors?
10. Which cost metrics must be measured beyond chunk count?
11. Why can't a chunker be chosen based solely on average scores?
12. What conditions must be met before promoting a chunking strategy to production?
