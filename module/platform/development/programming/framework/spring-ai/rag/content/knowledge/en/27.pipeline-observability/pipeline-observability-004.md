# Monitoring Retrieval Scores and Valid Citation Rates on Validation Datasets

A RAG system can generate fluent answers yet still suffer quality degradation that latency dashboards never detect. The vector store still responds quickly, and the chat model still emits full tokens, while retrieved chunks grow steadily less relevant; or answers still contain citations, yet some citations do not point to the evidence actually used, reference the wrong version, or fail to support the corresponding claim. Therefore, RAG observability must track both operational signals and retrieval and citation quality.

This lesson focuses on two signal groups: **retrieval scores** and **valid citation rates**. Retrieval scores reveal the relevance assigned to candidates by the retriever or reranker. Valid citation rates measure whether citations map accurately to evidence and satisfy verification criteria. Both must be measured on a labeled question dataset and cross-checked against production traffic sampled under strict controls.

This lesson belongs to the **Pipeline Observability** chapter of the **SPRING_AI_RAG** module. The module guides building Retrieval-Augmented Generation applications with Spring AI, combining document loading and chunking, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, citation, data protection, pipeline observability, and cost optimization.

After this lesson, you will be able to:

- Distinguish similarity scores, distance scores, and reranker scores.
- Standardize how retrieval scores are interpreted without treating scores as probabilities of correctness.
- Build a labeled validation dataset for queries, evidence, and citations.
- Monitor score distributions, empty-result rates, and Recall@k, Precision@k, MRR, and nDCG metrics.
- Define valid citation rates across verification layers with unambiguous denominators.
- Distinguish citation existence, request membership, source correctness, and claim support.
- Instrument metrics with Micrometer and correlate requests with tracing.
- Detect score drift, retrieval regressions, and citation failures.
- Evaluate retriever, embedding, threshold, or prompt changes on the same validation dataset.

## 1. Why Monitor Both Retrieval Scores and Citations?

Retrieval is the step that selects input evidence for generation. If the retriever returns irrelevant passages, the model can produce wrong answers even with a well-written prompt. If the retriever finds the right passages but citation metadata is lost or mis-mapped, readers cannot verify the answer.

The two signal groups complement each other:

| Signal Group | Question to Answer | Failure Example |
|---|---|---|
| Retrieval score | Do ranked candidates show expected relevance levels? | Scores drop; top-k no longer contains the gold passage |
| Retrieval quality | Does the right evidence appear and rank appropriately? | Recall@k drops after switching embedding models |
| Citation validity | Does the citation point to valid evidence in the request? | Model invents a citation ID outside the evidence set |
| Citation support | Does the cited evidence actually support the claim? | Citation opens the right document but points to the wrong clause |
| Source validity | Are source, version, and location appropriate for the question? | Citation uses an expired policy version |

Monitoring scores alone cannot tell whether answers are right. Monitoring citation format validity alone does not prove claims are supported. A validation dataset with ground truth is needed to connect retrieval, citations, and answer quality.

## 2. Distinguishing Types of Retrieval Scores

Not every backend uses the same meaning or scale for scores. Some return similarity scores, some return distances, and some adapters convert distance into a relevance score. A reranker may use an entirely different model and scale.

| Score Type | Common Meaning | Better Direction |
|---|---|---|
| Cosine similarity | Directional closeness between two vectors | Usually higher is better |
| Dot product | Inner product between two vectors | Usually higher is better, depends on vector normalization |
| Euclidean distance | Geometric distance between two vectors | Usually lower is better |
| Backend relevance score | Score converted or normalized by the adapter | Depends on the backend/adapter contract |
| Reranker score | Query-document relevance rated by a reranker model | Model-dependent; not necessarily on the same scale as vector scores |

Never assume scores lie in 0–1 or can be interpreted as probabilities. A score of `0.82` does not mean the document is correct with 82% probability. Scores also depend on the embedding model, vector normalization, distance metric, index, data, and adapter.

### 2.1. Standardizing Interpretation Before Recording Metrics

In the application, store both the raw value and score metadata:

- `rawScore`: the value returned by the backend.
- `scoreType`: `COSINE_SIMILARITY`, `COSINE_DISTANCE`, `EUCLIDEAN_DISTANCE`, `RERANKER`, or another defined type.
- `normalizedRelevance`: a value converted to a consistent direction if a valid transformation exists.
- `scoreModelVersion`: embedding/reranker model and related configuration.

Only compute `normalizedRelevance` when the exact transformation is known. Do not apply a single generic formula to turn every distance into a similarity. When no reliable normalization exists, monitor raw scores separately per backend and score type rather than merging them into one histogram.

### 2.2. Never Compare Scores Directly Across Models

Changing the embedding model, dimension, or distance metric can shift the score distribution even when retrieval quality stays flat or improves. Likewise, a new reranker can emit scores on a different scale. Therefore:

- Attach model/version and backend to traces or low-cardinality metric groups.
- Compare scores before and after within the same configuration.
- Use ground-truth metrics to compare quality across configurations.
- Recalibrate thresholds whenever changing models, corpus, or indexes.

## 3. Validation Datasets as the Foundation of Quality Observability

An evaluation/validation dataset is a set of labeled questions and expected evidence managed independently from production request data. It lets you replay the exact same questions across different retrieval configurations and compare results.

A test case should contain at least:

| Field | Purpose |
|---|---|
| `caseId` | Stable test case identifier |
| `question` | Query used for retrieval |
| `scope` | Simulated tenant, document type, effective date, or required filters |
| `expectedEvidenceIds` | Gold chunks or evidence capable of answering the question |
| `relevantEvidenceGrades` | Graded relevance labels, e.g., 0–3 |
| `expectedSources` | Expected source ID, version, page/section |
| `expectedClaims` | Claims that must be supported in the answer |
| `expectedStatus` | `ANSWERED`, `PARTIAL`, `INSUFFICIENT`, or `CONFLICTING` |
| `notes` | Scoring guidance and edge cases |

Illustrative test case example:

```json
{
  "caseId": "leave-notice-001",
  "question": "How far in advance must employees submit a leave request?",
  "scope": {
    "policyDate": "2026-11-15",
    "employeeType": "FULL_TIME"
  },
  "expectedEvidenceIds": [
    "HR-LEAVE:v4:chunk:0017",
    "HR-LEAVE:v4:chunk:0018"
  ],
  "relevantEvidenceGrades": {
    "HR-LEAVE:v4:chunk:0017": 3,
    "HR-LEAVE:v4:chunk:0018": 2
  },
  "expectedSources": [
    {"sourceDocumentId": "HR-LEAVE", "sourceVersion": "v4", "page": 12}
  ],
  "expectedStatus": "ANSWERED"
}
```

This example only illustrates data structure. IDs, versions, and dates must point to a managed snapshot in the evaluation suite. Do not use synthetic lookalike data as production ground truth.

### 3.1. Freezing the Corpus and Evaluation Configuration

A fixed set of questions can still yield different results if the corpus or index has changed. Every evaluation run should record:

- Dataset version.
- Corpus snapshot or source versions.
- Parser and chunker versions.
- Embedding model/version and dimension.
- Vector store/backend, distance metric, and index configuration.
- Metadata filters and effective timestamp.
- `topK`, threshold, reranker, and context budget.
- Prompt/evaluator version if measuring citation or answer quality.

Do not treat two runs as a controlled experiment if dataset, corpus, and model all changed simultaneously without recording configuration.

## 4. Tracking Scores by Rank

The score of the first candidate and the score of the tenth candidate carry different meanings. Record scores by rank during validation dataset replays:

| Rank | Score | Ground Truth Label | Interpretation |
|---:|---:|---:|---|
| 1 | 0.91 | 3 | Direct evidence, highly relevant |
| 2 | 0.84 | 2 | Partially supporting evidence |
| 3 | 0.72 | 0 | Irrelevant despite a relatively high score |
| 4 | 0.68 | 1 | Indirectly relevant |

Scores in the table are illustrative. Rank 3 having a high score with label 0 demonstrates that score cannot substitute for relevance judgment. If this pattern increases, the embedding model or corpus may have shifted in a way that reduces discrimination.

Analyze:

- Median and percentile scores by rank.
- Share of queries whose top-1 score falls below a reference threshold.
- Gap between top-1 and top-2 scores (score margin), when scores share the same scale.
- Share of candidates with high scores yet irrelevant labels.
- Share of gold evidence appearing in top-k.
- Score distributions by question type, backend, and model version.

Score margin is only a secondary signal. A top-1 far ahead of top-2 can still be wrong if both candidates are irrelevant.

## 5. Retrieval Metrics on Validation Datasets

Score distributions describe the retriever's internal signal. Retrieval metrics evaluate results directly against ground-truth labels.

### 5.1. Hit Rate@k and Recall@k

`Hit Rate@k` measures the proportion of queries with at least one relevant piece of evidence in top-k. `Recall@k` measures the proportion of gold relevant evidence found in top-k.

\[
HitRate@k = \frac{\text{Number of queries with at least one relevant result in top-k}}{\text{Total number of queries}}
\]

\[
Recall@k = \frac{|Retrieved_k \cap Relevant|}{|Relevant|}
\]

For each query, you can compute Recall@k and average across the dataset. When queries have varying amounts of gold evidence, macro averaging gives every query equal weight; micro averaging pools all evidence together. State the averaging method explicitly in reports.

### 5.2. Precision@k

\[
Precision@k = \frac{|Retrieved_k \cap Relevant|}{k}
\]

If the retriever returns fewer than k results, specify whether the denominator uses k or the actual result count and keep that convention consistent across evaluations. Low precision can introduce noise into context; low recall indicates essential evidence is being missed.

### 5.3. MRR and nDCG

Mean Reciprocal Rank (MRR) emphasizes the rank of the first relevant result:

\[
MRR = \frac{1}{N}\sum_{i=1}^{N}\frac{1}{rank_i}
\]

Normalized Discounted Cumulative Gain (nDCG@k) fits datasets with graded relevance labels, such as 0–3. It evaluates both the rank position and relevance grade of every candidate. When using nDCG, fix the gain and discount formulation in the evaluation harness.

### 5.4. Do Not Use Mean Score as the Sole Proxy

Two retrievers can have identical average scores yet very different top-k quality. A retriever with higher scores does not necessarily achieve better Recall@k or nDCG. Track score distributions alongside ground-truth metrics.

## 6. Calibrating Thresholds from Data

Thresholds can filter out low-relevance candidates, but picking an arbitrary threshold invites two errors:

- Threshold too high: drops valid evidence, lowering Recall.
- Threshold too low: keeps noisy candidates, lowering Precision and context quality.

Calibration workflow:

1. Run retrieval on the validation dataset with a fixed configuration.
2. Label candidates by relevance level.
3. Plot or tabulate precision/recall across candidate thresholds.
4. Select a threshold matching product goals, e.g., maintaining minimum Recall@k while optimizing precision.
5. Check separately by question category and relevant tenant/scope.
6. Re-evaluate on a holdout set not used for threshold selection.
7. Deploy with monitoring and rollback capability.

Do not pick a threshold on the same dataset used to report final results without a holdout, as that risks overfitting the benchmark. Recalibrate whenever changing the embedding model, index, corpus, or filters.

If a backend returns distance where lower is better, thresholds must be interpreted in that direction. Never copy the same numeric value between cosine similarity and Euclidean distance.

## 7. Distinguishing Retrieval Scores from Reranker Scores

In a pipeline with reranking, there are at least two rankings:

1. Initial ranking from vector search or hybrid retrieval.
2. Ranking after the reranker re-scores query-document pairs.

Store `retrievalRank`, `retrievalScore`, `rerankRank`, `rerankScore`, and the corresponding model version separately. Do not overwrite the initial score with the reranker score, or it becomes hard to tell which step improved or degraded quality.

Evaluate both scores:

- Recall@candidate before reranking to see if evidence was found at all.
- MRR/nDCG after reranking to see if evidence moved to better positions.
- Share of gold evidence dropped by a pre-rerank candidate threshold.
- Citation support rate after context selection and generation.

A reranker cannot recover evidence absent from the candidate set. If Recall@candidate is low, investigate query embeddings, filters, `topK`, or the corpus before scaling up the reranker.

## 8. Defining Valid Citation Rates

"Valid citation" can mean several things. Checking only whether a citation ID exists fails to catch citations pointing to the wrong page or failing to support the claim. Separate checks into layers:

| Check Layer | Validity Condition | Question |
|---|---|---|
| Syntax | Citation has parseable structure | Are markers/JSON formatted correctly? |
| Membership | Citation ID belongs to the request's evidence registry | Did the model fabricate an ID outside the evidence set? |
| Source integrity | Source ID and version map to a real snapshot | Does the source exist with the right version? |
| Location integrity | Page/section/offset exists within the snapshot | Does the location open the right passage? |
| Authorization | User is allowed to use and open the source | Does the citation cross tenant/ACL boundaries? |
| Claim support | Evidence actually supports the cited claim | Does the source substantiate the statement? |

Report pass rates per layer rather than collapsing everything into a single number. For mandatory check layers, a citation is considered fully valid only when all required conditions pass.

## 9. Citation Validity Rate Formulas

A basic citation-level definition of valid citations:

\[
CitationValidityRate = \frac{\text{Citations passing all required checks}}{\text{Total generated citations}}
\]

If an answer produces zero citations, do not automatically count the rate as 1. Record `NO_CITATIONS` or `NOT_APPLICABLE`, then evaluate separately whether that question type required citations.

Component rates can also be tracked:

\[
MembershipRate = \frac{\text{Citation IDs belonging to evidence registry}}{\text{Total citations}}
\]

\[
SourceResolutionRate = \frac{\text{Citations resolving to correct source/version}}{\text{Citations requiring resolution}}
\]

\[
LocationValidityRate = \frac{\text{Citations with valid page/section}}{\text{Citations declaring a location}}
\]

\[
ClaimSupportRate = \frac{\text{Citations judged to support claim}}{\text{Semantically evaluated citations}}
\]

`ClaimSupportRate` requires a rubric or semantic evaluation labels. It cannot be inferred merely from a URL opening successfully.

### 9.1. Citation Validity Differs from Citation Coverage

Two metrics answer two different questions:

- **Validity:** are the generated citations accurate and usable?
- **Coverage:** do claims requiring attribution carry appropriate citations?

An answer that cites only one easily verified claim can have 100% validity while omitting four critical claims. Low coverage exposes this gap. Track citation validity, citation precision, and citation coverage together.

On a dataset with labeled claims, you can define:

\[
CitationCoverage = \frac{\text{Required claims with at least one valid citation}}{\text{Total claims requiring citation}}
\]

\[
CitationPrecision = \frac{\text{Citations actually supporting assigned claim}}{\text{Semantically evaluated citations}}
\]

Coverage measures omitted claims; precision measures wrong or irrelevant citations. If a claim requires multiple sources together to be fully supported, replace the "at least one citation" rule with a complete-evidence-set condition and document it in the rubric. When the denominator is 0, the metric must be `NOT_APPLICABLE`, not assigned a value of 1.

## 10. Building a Per-Request Citation Registry

The backend should build a registry from `Document`s that passed retrieval, authorization, version filtering, and context selection. Each piece of evidence has a stable ID scoped to the request:

```java
public record EvidenceReference(
    String evidenceId,
    String sourceDocumentId,
    String sourceVersion,
    String sourceSnapshotId,
    String chunkId,
    String title,
    Integer pageNumber,
    String sectionPath
) {}
```

This is an application-defined DTO. `evidenceId` can be `E1`, `E2`; the backend maintains the mapping to the real source/version/chunk. The model is permitted to reference only issued IDs.

Upon receiving the response, the validator checks that citation IDs belong to the registry of that exact request. Never look up sources by a model-generated title or open URLs returned directly by the model. The resolver must fetch URLs or content from the backend after verifying permissions.

Example membership validator:

```java
public record ClaimResult(
    String text,
    List<String> evidenceIds
) {}

public record AnswerResult(
    String status,
    List<ClaimResult> claims
) {}

public List<String> findUnknownEvidenceIds(
        AnswerResult answer,
        Map<String, EvidenceReference> registry) {

    return answer.claims().stream()
        .flatMap(claim -> claim.evidenceIds().stream())
        .filter(evidenceId -> !registry.containsKey(evidenceId))
        .distinct()
        .toList();
}
```

If the returned list is non-empty, the response contains invalid membership citations. You can refuse to render those citations, flag the answer for review, or ask the model to repair the output within a retry limit. Never guess-map an unknown ID to a "similar" source.

## 11. Checking Source, Version, and Location

After membership, verify source metadata:

- Does `sourceDocumentId` exist in the document registry?
- Does `sourceVersion` match the ingested snapshot?
- Was the version effective at the time of the question?
- Does `chunkId` belong to that source/version?
- Are `pageNumber`, `sectionPath`, or offsets present in the snapshot?
- Has the source been revoked or marked deprecated?

A citation pointing to a real document with the wrong version is still invalid for the current question. For instance, a question about a policy effective on November 15 cannot use version v5 that only takes effect on December 1.

If the parser/chunker changes, chunk locations can shift even while the source version stays unchanged. Store `parserVersion`, `chunkerVersion`, or the source snapshot to investigate citation drift.

## 12. Checking Authorization in Citations

Citation validity must include access permissions. A citation might resolve to a valid source that the current user is not authorized to view.

Rules:

- The registry contains only evidence permitted for the request.
- Citation IDs are validated against the registry of that specific request, never a global registry.
- When resolving a citation, re-check ACLs and tenant on the backend.
- Never reveal titles or the existence of unauthorized sources.
- If permissions change after an answer was generated, source links must enforce current permissions.
- Never trust a model-generated citation URL as an authorization basis.

Track `AUTHORIZATION_DENIED` and `SOURCE_NOT_FOUND` separately; do not collapse them into one generic technical error because they carry different security implications. Aggregate metrics must not use user ID or tenant ID as labels.

## 13. Checking Whether Citations Support Claims

A citation can pass registry membership, match source/version, and open the right page yet still fail to support the claim. For example, a claim states "fees are refunded after two days," whereas the cited page only states "late deliveries receive priority handling."

Evaluating claim support requires:

1. Splitting the answer into verifiable claims.
2. Mapping each claim to one or more evidence IDs.
3. Reading the evidence text together with necessary surrounding context.
4. Assigning labels `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT`, or `IRRELEVANT`.
5. Checking with deterministic rules, calibrated LLM-as-a-judge, or human review.

Do not let an evaluator inspect only titles and metadata. It needs readable passage content or references within appropriate access boundaries.

LLM-as-a-judge can make errors or exhibit stylistic bias. Measure agreement against expert human labels on a sample set and never rely on a judge as the sole layer for high-risk decisions.

## 14. Instrumenting Scores with Micrometer

Micrometer `DistributionSummary` is well suited for recording distributions of numeric values such as retrieval scores. You can create metrics by backend, score type, and stage while keeping tag cardinality bounded.

Example service recording adapter-normalized scores:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class RetrievalScoreMetrics {

    private final MeterRegistry registry;

    public RetrievalScoreMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String backend,
            String scoreType,
            double score) {

        if (!Double.isFinite(score)) {
            registry.counter(
                "rag.retrieval.score.invalid",
                "backend", backend,
                "score_type", scoreType
            ).increment();
            return;
        }

        DistributionSummary.builder("rag.retrieval.score")
            .description("Distribution of retrieval scores")
            .tag("backend", backend)
            .tag("score_type", scoreType)
            .publishPercentileHistogram()
            .register(registry)
            .record(score);
    }
}
```

`backend` and `scoreType` must come from controlled configuration, never arbitrary strings from queries or documents. With histogram metrics, the monitoring backend can compute percentiles over time windows; client-side percentiles on `DistributionSummary` have specific semantics and must be explicitly configured if used.

Never attach `query`, `documentId`, `chunkId`, `userId`, or `tenantId` to metric tags. These values are high-cardinality and potentially sensitive. Use trace IDs or access-controlled logs to investigate individual requests.

### 14.1. Recording Scores by Rank

To analyze scores by position, add a `rank_bucket` with a bounded set of levels such as `1`, `2-5`, `6-10`, `11+`. Avoid creating a tag per individual rank when `topK` is large and variable.

Example:

```java
static String rankBucket(int rank) {
    if (rank == 1) return "1";
    if (rank <= 5) return "2-5";
    if (rank <= 10) return "6-10";
    return "11+";
}
```

When detailed rank analysis is needed on a validation dataset, store individual candidates in evaluation artifacts or offline result datasets rather than creating thousands of metric series.

## 15. Instrumenting Retrieval Quality Metrics

Online metrics can record operational and proxy signals:

- Number of candidates returned.
- Empty-result rate.
- Number of candidates below threshold.
- Number of candidates with invalid scores.
- Top score or score bucket.
- Retrieval duration and retry count.

Metrics such as Recall@k, Precision@k, MRR, and nDCG require ground truth. They cannot be computed accurately for every production request without knowing gold evidence. Compute them periodically on validation datasets and on labeled production samples.

Example empty-result counter:

```java
public void recordResultCount(
        MeterRegistry registry,
        String backend,
        int resultCount) {

    registry.summary(
        "rag.retrieval.result.count",
        "backend", backend
    ).record(resultCount);

    if (resultCount == 0) {
        registry.counter(
            "rag.retrieval.empty",
            "backend", backend
        ).increment();
    }
}
```

To compute the empty-result rate, divide empty retrieval requests by total retrieval requests over the same time window and backend scope. Do not divide empty candidates by total candidates.

## 16. Instrumenting Valid Citation Rates

After the validator classifies a citation, increment a counter with a bounded set of result values:

```java
public enum CitationValidationResult {
    VALID,
    UNKNOWN_EVIDENCE,
    SOURCE_MISMATCH,
    VERSION_INVALID,
    LOCATION_INVALID,
    AUTHORIZATION_DENIED,
    CLAIM_UNSUPPORTED,
    MALFORMED
}

public void recordCitationResult(
        MeterRegistry registry,
        CitationValidationResult result) {

    registry.counter(
        "rag.citation.validation",
        "result", result.name().toLowerCase(Locale.ROOT)
    ).increment();
}
```

From this counter, dashboards can compute:

\[
CitationValidityRate = \frac{VALID}{VALID + INVALID}
\]

Where `INVALID` is the sum of failure outcomes in the same cohort and under the same definition. If a citation can exhibit multiple failures, pick one primary failure reason or record independent dimensions so a single citation is not counted multiple times in the denominator.

Also track answers that require citations yet produce none. Counting only generated citations can hide cases where the model skips attribution altogether.

### 16.1. Separating Validity by Layer

A citation can pass membership yet fail claim support. Maintain separate metrics:

- `rag.citation.membership.valid`.
- `rag.citation.source.valid`.
- `rag.citation.location.valid`.
- `rag.citation.authorization.valid`.
- `rag.citation.claim_support`.
- `rag.answer.citation_required_but_missing`.

Document definitions and denominators for every metric on dashboards. Do not compare rates between two releases if classification rules or denominators changed without annotation.

## 17. Combining Spring AI Document Metadata and Citation Registry

A Spring AI `Document` carries content alongside metadata. During ingestion, keep stable provenance fields so the citation validator can verify them:

```java
Map<String, Object> metadata = Map.of(
    "sourceDocumentId", "HR-LEAVE",
    "sourceVersion", "v4",
    "sourceSnapshotId", "hr-leave-v4-snapshot",
    "chunkId", "HR-LEAVE:v4:chunk:0017",
    "title", "Leave Policy",
    "pageNumber", 12,
    "sectionPath", "Leave > Request Deadline"
);

Document document = Document.builder()
    .id("HR-LEAVE:v4:chunk:0017")
    .text("Leave requests must be submitted in advance ...")
    .metadata(metadata)
    .build();
```

This snippet illustrates application-managed metadata; builders and metadata storage must match your Spring AI version and vector store. Some backends only support scalar metadata or impose type restrictions. You can keep full citation structures in a dedicated metadata store while storing filtering keys and identifiers in the vector store.

After retrieval, the application adapter can construct a `RetrievalHit` holding the `Document`, raw score, score type, and rank. This avoids assuming every vector store exposes scores via the same API or semantics.

```java
public record RetrievalHit(
    Document document,
    double rawScore,
    String scoreType,
    int rank
) {}
```

Never populate `rawScore` from uploader-supplied metadata. Scores must come from retrieval/reranker results verified by the adapter.

## 18. Replaying Validation Datasets and Storing Results

An evaluation runner should execute the same query set against the retriever and record all ranked candidates:

```java
public record CandidateEvaluation(
    String caseId,
    String evidenceId,
    int rank,
    double score,
    int relevanceGrade
) {}

public record RetrievalEvaluationRun(
    String datasetVersion,
    String corpusSnapshot,
    String retrieverVersion,
    List<CandidateEvaluation> candidates
) {}
```

These are illustrative DTOs. For each query, the runner:

1. Applies the same scope/filters as the test case.
2. Calls the retriever with a fixed `topK`.
3. Maps candidates to canonical evidence IDs.
4. Attaches ground-truth relevance grades.
5. Stores rank and raw score along with score type.
6. Computes Hit Rate@k, Recall@k, Precision@k, MRR, and nDCG.
7. Saves model, index, corpus configuration, and run timestamp.

Results should be version-comparable artifacts rather than per-case metric tags. This lets you see which specific queries regressed without inflating production metric cardinality.

## 19. Evaluating Citations on the Same Validation Dataset

After retrieval and generation run on test cases, evaluate citations through these steps:

1. Parse citation IDs from the output.
2. Check membership against the evidence registry.
3. Resolve source/version/page from metadata.
4. Check that source and version match expected sources.
5. Verify access permissions within the test scope.
6. Evaluate claim support using gold labels or an evaluator.
7. Measure citation validity, citation precision, and citation coverage.
8. Record status as `ANSWERED`, `PARTIAL`, `INSUFFICIENT`, or `CONFLICTING`.

The validation dataset should include groups such as:

- Questions with sufficient evidence from a single source.
- Questions requiring multiple sources.
- Questions lacking data that require abstention.
- Questions with duplicate documents or multiple versions.
- Questions with conflicting sources.
- Questions with unauthorized sources to verify tenant isolation.
- Questions with deliberately corrupted citation locations or versions in test fixtures.

Do not use only easy questions answered by a single passage. Missing data, conflicts, and version histories are where citation validators deliver the greatest value.

## 20. Monitoring Score Drift

Score drift is a shift in score distribution over time or between configurations. Causes can include:

- A new embedding model or version.
- Corpus changes, adding many new documents or deleting old sources.
- Parser/chunker changes altering chunk contents.
- Index rebuilds or changed index parameters.
- Changed metadata filters or `topK`.
- Shifts in user query distribution.
- Changes in the reranker model or preprocessing.

Warning signs:

- Median and p10/p90 top-1 scores shift.
- Share of queries with top scores below threshold rises.
- Empty retrieval rate increases.
- Top-1/top-2 score gap changes.
- Scores rise while benchmark Recall@k or nDCG drops.
- Share of high-scoring yet irrelevant candidates increases.

Score drift does not automatically mean quality drift. Replay the validation dataset to determine whether the shift actually affects retrieval quality.

## 21. Monitoring Citation Validity Drift

Citation validity can degrade when:

- Prompt or output schema changes cause the model to emit invalid IDs.
- Context selection drops evidence while the prompt still carries stale citation references.
- Metadata is lost across the vector store or document transformations.
- A new version is ingested while the citation resolver still points to an old snapshot.
- Parser/chunker updates alter page/section offsets.
- The model generates free-form URLs or page numbers instead of evidence IDs.
- Authorization policies change without updating the citation registry.

Break down failure reasons. For instance, rising `UNKNOWN_EVIDENCE` often points to an output mapping bug; rising `VERSION_INVALID` may relate to ingestion or version filtering; rising `CLAIM_UNSUPPORTED` may stem from prompt, context, or generation issues.

Do not collapse all failures into a single `citation_invalid=true` flag when root-cause investigation is needed. You can keep one aggregate metric for SLOs alongside granular counters for diagnostics.

## 22. Combining Metrics, Traces, and Evaluation Artifacts

Three data types answer three questions:

| Data Type | Scope | Used For |
|---|---|---|
| Metrics | Aggregated across many requests over time windows | Tracking trends, SLOs, and alerting |
| Traces | One specific request across stages | Locating bottlenecks and causes of an individual error |
| Evaluation artifacts | One run over a labeled question dataset | Comparing quality across model/config/corpus versions |

Metrics must not carry queries or document IDs as tags. Traces can carry `requestId`, stage, and safe attributes. Evaluation artifacts can store case IDs and evidence IDs in an access-controlled test store.

Spring AI integrates observability via Micrometer for components such as chat models, embedding models, and vector stores depending on version/integration. Applications can add custom timers/counters for scores, evidence registries, and citation validation. Inspect actual spans emitted by your version and avoid duplicating built-in observation metrics.

## 23. Alerts and Thresholds Based on Quality Goals

Do not set alert thresholds from a single run or an arbitrary number. Define SLOs by question category and business risk.

Example alert conditions:

- Retrieval empty rate surges sharply compared to baseline.
- Benchmark Recall@k or nDCG drops beyond allowed tolerance after a release.
- Share of top scores below threshold rises steadily.
- Citation membership failures exceed 0 in flows requiring mandatory attribution.
- Citation source/version/location failures exceed thresholds.
- Claim support rate drops on the validation dataset.
- Rate of answers missing citations rises on question types requiring sources.
- A specific tenant or document group shows clear regression in a dedicated benchmark.

From a security standpoint, a citation pointing to an unauthorized source must be treated as a severe incident even when the overall rate is tiny. For other quality metrics, use sufficiently wide windows and check sample counts to prevent alerts triggered by a handful of requests.

## 24. Example: Reading a Dashboard

Suppose after switching embedding models, a dashboard shows:

| Indicator | Before | After |
|---|---:|---:|
| Median top-1 score | 0.81 | 0.76 |
| Empty retrieval rate | 2.0% | 2.2% |
| Benchmark Recall@5 | 94% | 87% |
| MRR@10 | 0.88 | 0.79 |
| Citation membership rate | 99.8% | 99.8% |
| Claim support rate | 96% | 89% |

Interpretation:

1. The drop in top-1 score is a signal to investigate, though insufficient by itself to conclude the new model is worse.
2. Empty retrieval barely changed, meaning the system still finds results for most queries.
3. Recall@5 and MRR fell noticeably on the validation dataset, indicating gold evidence appears less often or ranks lower.
4. Citation membership remained unchanged because the model still references valid IDs.
5. Claim support fell, showing that valid membership citations do not guarantee the cited passages support claims.

Investigation should focus on embedding quality, preprocessing, dimensions, query/document normalization, and index configuration. Do not simply lower the threshold to admit more candidates if that makes context noisier.

Numbers in the table are illustrative examples, not benchmarks of Spring AI or any specific provider.

## 25. Protecting Data During Observability

Observability can inadvertently capture user data or document contents. Separate aggregated metrics from detailed diagnostic data.

- Never use raw queries, user IDs, tenant IDs, source IDs, or chunk IDs as metric tags.
- Never record full document excerpts, prompts, or sensitive answers in default traces.
- Use internal IDs or trace correlation with appropriate retention and access controls.
- Store validation datasets in managed storage with access controls and retention policies.
- Never mix different tenants' data into the same benchmark unless policy permits.
- With LLM-as-a-judge, audit which data is sent to the provider and apply matching policies.
- Never expose unauthorized source names in dashboards or alerts.

Even without text content, scores can still leak query or source characteristics if linked to sensitive identifiers. Collect only attributes needed for operations and evaluation.

## 26. Testing Instrumentation and Metric Definitions

Metrics need unit tests to prevent wrong denominators or double counting. Cases to verify:

1. Finite scores are recorded under the right backend and score type.
2. NaN or infinite scores are counted as invalid and excluded from histograms.
3. A query with empty results increments the empty counter exactly once.
4. Unknown citation IDs increment `UNKNOWN_EVIDENCE`.
5. Citations with valid IDs but wrong versions are classified as `VERSION_INVALID`.
6. Citations pointing to the right source without supporting the claim are classified separately.
7. Answers not requiring citations are not counted as 100% citation validity.
8. Answers requiring citations that produce none are counted in the missing-citation metric.
9. A citation with multiple errors does not cause the denominator to be counted multiple times outside convention.
10. Metric tags contain only bounded value sets and no sensitive data.

Include tests that compute metrics on a small dataset with manually calculated expected outcomes. For example, with 8 citations and 7 valid across all rules, the validity rate must be 87.5%; if one citation has two failure reasons, specify how the primary failure is counted before summing.

## 27. Operational Workflow After Every Change

When changing embedding models, vector stores, chunkers, rerankers, thresholds, or prompts:

1. Run smoke tests to confirm the pipeline works.
2. Replay the same dataset version and corpus snapshot.
3. Compare score distributions within the same score type.
4. Compare Recall@k, Precision@k, and MRR/nDCG.
5. Run generation and evaluate citation validity, coverage, and claim support.
6. Check insufficient-data and conflict question groups.
7. Compare latency, tokens, throughput, and cost.
8. Deploy only when defined quality gates pass.
9. Monitor canary/production metrics and roll back on regression.

Avoid changing multiple components simultaneously when the goal is root-cause attribution. If simultaneous changes are unavoidable, keep an experiment record and isolate effects through follow-up replays.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A score of 0.9 means 90% accurate | Score is a backend/metric signal, not a probability by default |
| Higher scores are always better | Know the score type and better direction; lower distance may be better |
| Scores can be compared across two embedding models | Scales may change; compare using benchmark metrics |
| Good retrieval score proves the answer is right | Relevance, evidence support, and generation still must be verified |
| Citation ID exists means citation is valid | Source, version, location, authorization, and claim support must also pass |
| Citation validity equals citation coverage | Validity checks generated citations; coverage checks whether claims requiring citations have them |
| Recall@k can be computed from unlabeled production traffic | Ground truth or labeled samples are required |
| One aggregate metric explains failures | Failure reasons and traces are needed for root-cause analysis |
| Metric tags can hold document IDs | Causes high cardinality and data leak risk; use traces/evaluation artifacts |
| Score drift always means quality regression | Re-check Recall@k, MRR/nDCG, and citations on the validation dataset |
| LLM judge can validate citations on its own | Judges need rubrics, calibration, and comparison against human labels |

## 29. Implementation Checklist

- [ ] Documented score types and better directions for each backend.
- [ ] Separated retrieval scores from reranker scores.
- [ ] Saved model/version, corpus snapshot, and index configuration for every evaluation run.
- [ ] Validation dataset includes queries, scopes, expected evidence, source/version, and relevance labels.
- [ ] Measured score distributions by rank and score type.
- [ ] Measured Hit Rate@k, Recall@k, Precision@k, MRR, or nDCG.
- [ ] Calibrated thresholds on a calibration set and verified on a holdout set.
- [ ] Citation registry is constructed from evidence that passed authorization and context selection.
- [ ] Citation IDs are checked for membership against the exact request.
- [ ] Source, version, location, and authorization are verified.
- [ ] Claim support is evaluated separately from citation syntax/membership.
- [ ] Defined citation validity, citation precision, and citation coverage with explicit denominators.
- [ ] Tracked missing citations and `NO_CITATIONS` separately.
- [ ] Micrometer metrics use low-cardinality tags and contain no sensitive data.
- [ ] Traces link stages; evaluation artifacts store per-case details.
- [ ] Alerts exist for retrieval regression and citation failures aligned with risk levels.
- [ ] Tested metric definitions, failure classifications, and denominators.
- [ ] Replayed every model/index/prompt change on the same validation dataset.

Monitoring retrieval scores and valid citation rates requires a labeled validation dataset, unambiguous metric definitions, and the ability to connect retrieval results to each request's evidence and citations. Keep scores scoped by type and backend, evaluate retrieval with Recall@k, Precision@k, MRR, or nDCG, and verify citations across membership, source/version, location, access permissions, and claim support. Micrometer aggregates trends, tracing investigates individual requests, and evaluation artifacts compare configurations on the same data. When all three layers are managed consistently, engineering teams can catch quality degradation early without compromising privacy or answer trustworthiness.
