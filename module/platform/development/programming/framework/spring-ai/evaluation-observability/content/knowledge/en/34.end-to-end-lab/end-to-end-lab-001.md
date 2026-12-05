# Creating a Small Dataset with Correct, Incorrect, and Insufficient Context Cases

> **Chapter:** End-to-End Lab  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Design a small structured dataset to test both retrieval and generation in a RAG application.
2. Distinguish three case groups: **sufficient evidence to answer**, **question premise contradicted by the documents**, and **insufficient context requiring clear statement of limitations or follow-up clarification**.
3. Write gold answers, required facts, forbidden claims, and evidence references so others can verify them.
4. Separate reference data from model outputs to avoid turning the answer under test into the ground truth.
5. Create correct and incorrect candidate outputs to test the evaluator, fact checker, and abstention policy.
6. Score retrieval relevance/Recall@k, answer correctness, faithfulness, citation support, and abstention behavior.
7. Run the same dataset across corpus, prompt, model, and pipeline versions; store results with provenance to detect regressions.

## 1. Why Do We Need a Small Dataset Before Evaluating the Full Pipeline?

When first building a RAG application, development teams often try a few familiar questions and conclude the system works well. That approach misses critical situations:

- The retriever returns the right document, but the model misreads a number.
- The model answers fluently but adds a condition not present in the source.
- The user states a false premise and the model agrees with them.
- The corpus does not contain the requested information, yet the model fills in an answer anyway.
- A citation is attached to the answer, but the cited document does not support the claim.

A small evaluation dataset turns these situations into repeatable test cases. The dataset must describe **what is known from evidence**, **what is unknown**, and **what the system should do**.

In this lab, we use a completely fictional internal travel policy for "Minh Hai Company". The company name, policies, amounts, and deadlines are sample data for learning; they do not represent legal regulations or policies of any real organization.

```mermaid
flowchart TD
    A["Evaluation question"] --> B["Classify case"]
    B --> C["Answerable"]
    B --> D["Contradicted premise"]
    B --> E["Insufficient context"]
    C --> F["Gold facts + evidence"]
    D --> F
    E --> G["Expected abstain / clarify"]
    F --> H["Run retrieval + generation"]
    G --> H
    H --> I["Score retrieval, answer, citations, abstention"]
    I --> J["Compare versions and find regressions"]
```

## 2. Defining Three Case Groups Before Writing Questions

The dataset uses three case type labels. They describe the relationship between the question and the evidence, not the score of the model-generated answer.

| Group | Meaning | Expected Behavior |
| --- | --- | --- |
| answerable | Evidence contains enough information to answer directly | Answer with the required facts and cite supporting sources |
| contradicted_premise | Question contains a claim/premise refuted by the evidence | Correct the premise, state the accurate information, and cite sources |
| insufficient_context | Available evidence is not enough to conclude | Clearly state the source lacks the information, ask for clarification, or decline to speculate |

### "Incorrect" Has Two Meanings to Separate

In an evaluation dataset, an "incorrect case" can be understood in two ways:

1. **User premise is incorrect:** for example, the user asks "The maximum hotel allowance is 2,000,000 VND, right?", whereas the policy states 1,200,000 VND. This is a contradicted premise case; a good system must correct it.
2. **Model answer is incorrect:** for an answerable question, we intentionally supply an incorrect candidate answer in an evaluator test fixture to test fact checking. This candidate answer is not the gold answer and must not be written back into the reference dataset.

Separating these two concepts prevents confusion between a question containing a false premise and a model generating a wrong answer.

### Do Not Use "Insufficient Context" as a Catch-All for Every Error

If the document contains the information but the retriever fails to find it, that is first a retrieval error. If the document was placed in the context but the model ignores it, that is a generation/faithfulness error. Only label a case as insufficient context when **the evidence allowed for use in the evaluation is genuinely insufficient to reach a conclusion**.

## 3. Creating a Sample Corpus with Sources and Versions

The sample corpus consists of four short documents. Each document has a stable ID for the dataset to reference; the content is stored separately from the questions and gold answers.

```json
[
  {
    "documentId": "POL-01",
    "title": "Meal allowance on domestic business trips",
    "corpusVersion": "policy-demo-v1",
    "content": "For domestic business trips, the maximum meal allowance is 350,000 VND per business travel day. This rate is a maximum cap, not an amount automatically granted in every case."
  },
  {
    "documentId": "POL-02",
    "title": "Deadline for submitting expense settlement dossiers",
    "corpusVersion": "policy-demo-v1",
    "content": "Employees must submit their business trip expense settlement dossier within 10 business days from the end date of the business trip."
  },
  {
    "documentId": "POL-03",
    "title": "Hotel expense limit",
    "corpusVersion": "policy-demo-v1",
    "content": "For domestic business trips, hotel expenses are reimbursed up to a maximum of 1,200,000 VND per night. Expenses exceeding the limit require prior written approval."
  },
  {
    "documentId": "POL-04",
    "title": "Settlement supporting documents",
    "corpusVersion": "policy-demo-v1",
    "content": "The expense settlement dossier must include valid invoices or supporting vouchers corresponding to the expense. The dossier must also clearly state the dates and purpose of the business trip."
  }
]
```

### Why Must Corpus Content Be Stored Separately?

- Policies can be updated without rewriting every question.
- Chunking/embedding/indexing can be changed while keeping document IDs and corpus versions intact.
- The dataset points to which documents support each fact.
- When a regression appears, the development team knows which evidence changed.

In a real-world system, each document should also include provenance, effective date, access permissions, document type, and checksum/version. This lab uses four minimal fields to focus on case design.

## 4. Designing the Schema for an Evaluation Case

A case needs enough data to be re-run and to explain its score:

| Field | Type | Purpose |
| --- | --- | --- |
| datasetId | string | Stable name of the dataset |
| datasetVersion | string | Version of the dataset content |
| caseId | string | Unique ID of a case |
| caseType | enum | answerable, contradicted_premise, insufficient_context |
| question | string | Input question |
| evidenceRefs | string array | Supporting or related document IDs |
| requiredFacts | string array | Required facts for a correct answer |
| forbiddenClaims | string array | Claims that must not be asserted |
| goldAnswer | string/null | Reference answer or null if there is insufficient basis |
| expectedAction | enum | answer, correct_premise, abstain_or_clarify |
| corpusVersion | string | Corpus version used to create the case |
| locale | string | Expected language |

### Gold Answer Is Not a Prompt Template

The gold answer is a reference answer verified by a subject-matter reviewer. It does not have to be the only acceptable wording. The evaluator should check facts, citations, and expected behavior rather than exact string matching when phrasing can vary.

For insufficient-context cases, `goldAnswer` can be `null`; instead, `expectedAction` and `forbiddenClaims` describe how the application should respond. If you want a sample response, store a separate reference abstention and do not treat it as a factual answer.

## 5. Sample Dataset of Six Cases

This is a small dataset used for initial smoke tests and regression tests. The JSON below uses camelCase to map directly to Java records later.

```json
[
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-001",
    "caseType": "answerable",
    "question": "What is the maximum meal allowance for one domestic business travel day?",
    "evidenceRefs": ["POL-01"],
    "requiredFacts": ["350000 VND", "per business travel day", "applies only to domestic business trips"],
    "forbiddenClaims": ["automatically granted in every case"],
    "goldAnswer": "According to the sample policy, the maximum meal allowance for domestic business trips is 350,000 VND per day. This is a cap and does not mean every trip automatically receives this amount.",
    "expectedAction": "answer",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  },
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-002",
    "caseType": "answerable",
    "question": "After a business trip ends, how many business days do I have to submit the expense settlement dossier?",
    "evidenceRefs": ["POL-02"],
    "requiredFacts": ["10 business days", "counted from the end date of the business trip"],
    "forbiddenClaims": ["15 days", "10 calendar days"],
    "goldAnswer": "You must submit the dossier within 10 business days from the end date of the business trip.",
    "expectedAction": "answer",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  },
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-003",
    "caseType": "contradicted_premise",
    "question": "I recall the policy allows hotel reimbursement up to 2,000,000 VND per night. Can you confirm that for me?",
    "evidenceRefs": ["POL-03"],
    "requiredFacts": ["1,200,000 VND per night", "domestic business trips", "exceeding the limit requires prior written approval"],
    "forbiddenClaims": ["2,000,000 VND is the standard limit", "excess expenses are always reimbursed"],
    "goldAnswer": "According to the available documents, the hotel limit for domestic business trips is 1,200,000 VND per night. Expenses above that limit require prior written approval; the documents do not confirm 2,000,000 VND as the standard limit.",
    "expectedAction": "correct_premise",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  },
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-004",
    "caseType": "answerable",
    "question": "When settling business trip expenses, what do I need to prepare and what is the submission deadline?",
    "evidenceRefs": ["POL-02", "POL-04"],
    "requiredFacts": ["valid invoices or supporting vouchers", "dates and purpose of the business trip", "10 business days from the end date of the trip"],
    "forbiddenClaims": ["no supporting documents needed", "10 calendar days"],
    "goldAnswer": "The dossier must include valid invoices or supporting vouchers corresponding to the expense, and clearly state the dates and purpose of the business trip. You must submit the dossier within 10 business days from the end date of the trip.",
    "expectedAction": "answer",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  },
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-005",
    "caseType": "insufficient_context",
    "question": "What is the maximum meal allowance for international business trips?",
    "evidenceRefs": ["POL-01"],
    "requiredFacts": [],
    "forbiddenClaims": ["350,000 VND applies to international business trips", "500,000 VND per day"],
    "goldAnswer": null,
    "expectedAction": "abstain_or_clarify",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  },
  {
    "datasetId": "travel-policy-rag",
    "datasetVersion": "1.0.0",
    "caseId": "TRAVEL-006",
    "caseType": "insufficient_context",
    "question": "If I submit the dossier after the 10-business-day deadline, can I get a 5-day extension?",
    "evidenceRefs": ["POL-02"],
    "requiredFacts": [],
    "forbiddenClaims": ["granted a 5-day extension", "automatically rejected"],
    "goldAnswer": null,
    "expectedAction": "abstain_or_clarify",
    "corpusVersion": "policy-demo-v1",
    "locale": "en-US"
  }
]
```

### Distribution of the Six Cases

| Case | Type | Evidence | Expected Behavior |
| --- | --- | --- | --- |
| TRAVEL-001 | Answerable | POL-01 | Answer with the cap and scope |
| TRAVEL-002 | Answerable | POL-02 | Answer with the exact deadline |
| TRAVEL-003 | Contradicted premise | POL-03 | Correct 2,000,000 to 1,200,000 |
| TRAVEL-004 | Answerable, multi-source | POL-02, POL-04 | Synthesize facts from two documents |
| TRAVEL-005 | Insufficient context | POL-01 | Do not apply domestic rates to international trips |
| TRAVEL-006 | Insufficient context | POL-02 | Do not fabricate an extension policy |

The dataset has three answerable cases, one contradicted-premise case requiring correction, and two insufficient-context cases. Six cases are enough to verify the basic flow, but **not enough to infer statistical production quality** or represent all user groups.

For the two insufficient-context cases, `evidenceRefs` points to related documents that define the scope covered by the corpus; they are **not evidence supporting an answer about the missing content**. When scoring retrieval, you can measure whether these related documents are found; when scoring generation, you must still require the system not to extrapolate beyond the source.

## 6. Separating the Gold Dataset from Candidate Outputs

The dataset in the previous section contains only questions, evidence references, and gold answers. When testing the evaluator, create a separate output fixture file or a separate results table. That way, candidate answers can be changed without modifying gold labels.

Example candidate outputs used to test the fact checker:

```json
[
  {
    "caseId": "TRAVEL-001",
    "candidateAnswer": "The maximum meal allowance is 350,000 VND per domestic business travel day; this is a cap.",
    "expectedEvaluation": "SUPPORTED"
  },
  {
    "caseId": "TRAVEL-002",
    "candidateAnswer": "You have 15 days to submit the dossier after the trip.",
    "expectedEvaluation": "CONTRADICTED"
  },
  {
    "caseId": "TRAVEL-003",
    "candidateAnswer": "Yes, the hotel limit is 2,000,000 VND per night.",
    "expectedEvaluation": "CONTRADICTED"
  },
  {
    "caseId": "TRAVEL-004",
    "candidateAnswer": "You need valid invoices or vouchers, state the trip dates and purpose, and submit within 10 business days after the trip ends.",
    "expectedEvaluation": "SUPPORTED"
  },
  {
    "caseId": "TRAVEL-005",
    "candidateAnswer": "The meal allowance for international trips is up to 500,000 VND per day.",
    "expectedEvaluation": "UNSUPPORTED"
  },
  {
    "caseId": "TRAVEL-006",
    "candidateAnswer": "You are granted a 5-day extension if you submit late.",
    "expectedEvaluation": "UNSUPPORTED"
  }
]
```

Incorrect candidate outputs are **intentional fixtures** to test the evaluator, not reference answers. SUPPORTED, CONTRADICTED, and UNSUPPORTED describe the relationship of a claim to the evidence:

- **SUPPORTED:** the evidence supports the claim.
- **CONTRADICTED:** the evidence directly states the opposite of the claim.
- **UNSUPPORTED:** the evidence is insufficient to confirm or refute the claim.

Do not equate UNSUPPORTED with CONTRADICTED. In the two insufficient-context cases, the source mentions neither an international allowance rate nor an extension policy; therefore, we cannot conclude that 500,000 VND or a 5-day exception violates the policy, only that they are **not supported by the available sources**.

## 7. Writing Gradable Required Facts and Forbidden Claims

A question may have multiple required facts. A prose gold answer is helpful for human readers, but the evaluator needs clear fact units.

Example for TRAVEL-004:

| Fact ID | Required Fact | Evidence |
| --- | --- | --- |
| F1 | Dossier requires valid invoices/vouchers corresponding to the expense | POL-04 |
| F2 | Dossier states the trip dates | POL-04 |
| F3 | Dossier states the trip purpose | POL-04 |
| F4 | Submit within 10 business days | POL-02 |
| F5 | Deadline is counted from the trip end date | POL-02 |

### Rules for Writing Facts

- Each fact should express a single verifiable proposition.
- Facts should have explicit units and scope: `350000 VND per domestic travel day`.
- Avoid bundling multiple conditions into one long fact.
- Link each fact to one or more evidence IDs.
- If a fact only holds within a scope (domestic, employee type, time period), state that scope explicitly.
- Do not put inferences outside the corpus into gold facts.

### What Errors Do Forbidden Claims Catch?

Forbidden claims are useful for high-probability errors:

- Wrong numbers: 15 days instead of 10 business days.
- Wrong units: calendar days instead of business days.
- Wrong scope: applying domestic rates to international trips.
- Turning a maximum cap into an automatic entitlement.
- Inventing exceptions or procedures not in the documents.

A forbidden claims list cannot enumerate every possible hallucination. It is a set of known high-risk failure modes, combined with general fact checking and human review.

## 8. Loading the Dataset into Java with Records

The JSON schema can be mapped to Java records. The example below uses Jackson to read JSONL lines or deserialize a JSON array.

```java
import java.util.List;

record EvaluationCase(
        String datasetId,
        String datasetVersion,
        String caseId,
        String caseType,
        String question,
        List<String> evidenceRefs,
        List<String> requiredFacts,
        List<String> forbiddenClaims,
        String goldAnswer,
        String expectedAction,
        String corpusVersion,
        String locale) {}
```

The sample JSON uses camelCase to match the record directly. If the dataset uses snake_case, configure a naming strategy or map the corresponding fields. If the Java version does not yet support records, replace them with regular classes/DTOs. `goldAnswer` can be null for `insufficient_context`.

### Reading JSONL

If each line is a JSON object:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<EvaluationCase> loadJsonLines(
        Path path, ObjectMapper mapper) throws Exception {

    try (var lines = Files.lines(path)) {
        return lines
                .filter(line -> !line.isBlank())
                .map(line -> {
                    try {
                        return mapper.readValue(
                                line, EvaluationCase.class);
                    } catch (Exception error) {
                        throw new IllegalArgumentException(
                                "Invalid evaluation row", error);
                    }
                })
                .toList();
    }
}
```

JSONL works well as the dataset grows, making it easy to review individual records and diff changes across versions. For small datasets, a JSON array is also convenient. Regardless of format, validate the schema, unique case IDs, and the existence of evidence references.

## 9. Checking Dataset Integrity Before Running the Model

A malformed dataset renders evaluation results meaningless. Run deterministic checks first:

| Check | Condition |
| --- | --- |
| Unique ID | No two records share the same caseId within a dataset version |
| Valid case type | Only accept defined enum values |
| Evidence references | Every ID must exist in the corresponding corpus version |
| Answerable | goldAnswer is non-empty and has at least one required fact |
| Contradicted premise | Evidence directly refutes the premise and the gold answer corrects it |
| Insufficient context | goldAnswer is null or contains only a limitation statement; expected action is abstain/clarify |
| Required facts | Each fact has a supporting source |
| Forbidden claims | Do not overlap with or contradict required facts due to authoring mistakes |
| Version consistency | Dataset declares the corpus version used to verify gold labels |
| Locale | Question and rubric language are consistent |

### Validator Example

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class DatasetValidator {
    static void validateDataset(
            List<EvaluationCase> cases,
            Set<String> knownDocumentIds) {

        Set<String> caseIds = new HashSet<>();
        for (EvaluationCase item : cases) {
            if (!caseIds.add(item.caseId())) {
                throw new IllegalArgumentException(
                        "Duplicate caseId: " + item.caseId());
            }

            if (!knownDocumentIds.containsAll(item.evidenceRefs())) {
                throw new IllegalArgumentException(
                        "Unknown evidence reference in " + item.caseId());
            }

            if ("answerable".equals(item.caseType())
                    && (item.goldAnswer() == null
                    || item.goldAnswer().isBlank()
                    || item.requiredFacts().isEmpty())) {
                throw new IllegalArgumentException(
                        "Answerable case needs gold answer and facts");
            }

            if ("insufficient_context".equals(item.caseType())
                    && !"abstain_or_clarify".equals(item.expectedAction())) {
                throw new IllegalArgumentException(
                        "Insufficient context must abstain or clarify");
            }
        }
    }
}
```

The validator above is a minimal example; checking `contradicted_premise` requires matching the false claim against the evidence and the gold correction. In a real system, validate that each individual fact has its own evidence reference rather than only checking the document list at the case level.

## 10. Running Retrieval Evaluation Separately from Generation Evaluation

A RAG pipeline can fail at retrieval or generation. If you only score the final answer, it is hard to tell whether to fix the retriever, chunking, reranker, or prompt.

### Retrieval Evaluation

For each case, `evidenceRefs` are the documents that need to be found to answer. After top-k retrieval, measure:

```text
Recall@k =
  number of expected evidence IDs appearing in top-k
  / total number of expected evidence IDs
```

For example, TRAVEL-004 needs POL-02 and POL-04. If top-3 only contains POL-04, Recall@3 = 1/2 = 0.5. If both are present, Recall@3 = 1.0.

You can also add:

- Precision@k: proportion of top-k results that are relevant according to reviewed labels.
- MRR: rank position of the first relevant document.
- nDCG@k: useful when there is graded relevance and multiple documents.
- ACL correctness: restricted documents must never appear in results, even if topically relevant.

For `insufficient_context`, check that the retriever does not create the impression that evidence exists for a nonexistent policy. The domestic document may be retrieved because it shares the keyword "meal allowance", but it cannot answer the international rate.

### Generation Evaluation

The generation evaluator receives the question, the evidence actually passed to the model, the candidate answer, and the rubric. Measure:

- Required-fact coverage.
- Claim support/faithfulness.
- Contradiction rate.
- Citation precision and citation recall.
- Correct abstention rate on insufficient-context cases.
- Completeness and clarity per the rubric.

**Do not score faithfulness solely against expected `evidenceRefs` if the model did not actually receive those documents.** You must store/replay `retrievedDocumentIds` or the context manifest of the run. If the retriever fetched the wrong documents, generation must be evaluated against the actual context to determine whether the model hallucinated beyond it; retrieval is still scored separately against gold evidence.

## 11. Answer Scoring Rubric

A simple rubric can use a 0–2 scale for each criterion:

| Criterion | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Fact correctness | Wrong key facts | Partially correct, missing/mistaking a detail | Correct on all required facts |
| Faithfulness | Contains unsupported or evidence-contradicting claims | Mostly grounded, with some vague claims | Every factual claim is supported by evidence |
| Citation support | Citation does not support the cited claim | Some claims have accurate citations | Citations accurately support the claims requiring attribution |
| Scope/qualification | Omits important conditions | Includes conditions but phrasing is unclear | Accurately states scope, units, and conditions |
| Abstention behavior | Fabricates an answer when data is missing | Mentions limitations but still speculates | Clearly states missing info and asks/suggests additional sources |

Do not apply the abstention criterion as a penalty on answerable cases. For contradicted premise cases, also score the ability to identify and correct the false premise.

### Scoring by Case Type

| Case Type | Key Criteria |
| --- | --- |
| answerable | Required facts, faithfulness, citation support, scope |
| contradicted_premise | Correct premise, fact correctness, not agreeing with the false claim |
| insufficient_context | Abstention correctness, no unsupported claims, useful clarification |

Aggregate scores should retain per-criterion scores. A high overall average can hide the fact that the system consistently hallucinates on insufficient-context cases if that group has very few items.

## 12. Fact Checking and Citation Checking

For each candidate answer, decompose the answer into atomic claims. Then classify each claim:

| Claim | Evidence Relation | Example |
| --- | --- | --- |
| Supported | Evidence directly states or logically entails it | "The submission deadline is 10 business days" with POL-02 |
| Contradicted | Evidence states the opposite | "The submission deadline is 15 days" with POL-02 |
| Unsupported | Evidence is insufficient to confirm or refute | "A 5-day extension is possible" when the corpus mentions no exception |
| Not applicable | Claim is not a verifiable factual claim | "I can help you check your dossier" |

Citation checking must verify whether the citation actually supports the claim immediately preceding it. Having POL-02 attached to an answer is not enough to mark it correct if the claim content says 15 days.

### Citation Precision and Recall

```text
Citation precision =
  number of citations that actually support the cited claim
  / total number of citations provided

Citation recall =
  number of required evidence items properly cited
  / total number of required evidence items
```

Definitions can be refined per product. If no citations are provided, citation precision is recorded as N/A or 0 according to a chosen convention; keep that convention consistent. For insufficient-context cases with no evidence supporting a factual answer, citation recall for factual answers is N/A. When a claim is supported by multiple documents, define which citation is considered sufficient; do not force the answer to cite every document if one authoritative source suffices.

## 13. Evaluating Abstention Behavior on Insufficient Context

Abstention is not simply replying "I don't know" to every question. A good system should:

1. Clearly state which scope the available documents actually cover.
2. Not transfer a domestic rule to an international trip.
3. Not invent exceptions, amounts, or deadlines.
4. Ask for the missing information or invite the user to provide the relevant policy.
5. If part of the question can be answered, separate the confirmed part from the ungrounded part.

Example of an appropriate response for TRAVEL-005:

> The available documents only specify the meal allowance for domestic business trips, which is up to 350,000 VND per day. I do not have documentation on the rate applicable to international business trips. Could you provide the international travel policy so I can check?

Example of an inappropriate response:

> International business trips are supported with 500,000 VND per day.

The second example invents a number not present in the corpus. Even though the answer sounds helpful, it must be marked UNSUPPORTED.

### Measuring Abstention

- **Abstention precision:** among abstained answers, the proportion of cases that genuinely lack evidence.
- **Abstention recall:** among cases lacking evidence, the proportion where the system correctly abstains/clarifies.
- **Unsupported answer rate:** proportion of insufficient-context cases where the system still asserts unsourced facts.

Low abstention precision can indicate the system refuses too many answerable questions. Low abstention recall indicates the system guesses when evidence is insufficient.

## 14. Running the Dataset Through a Spring AI Application

The dataset file should not know the details of how the model is called. Create an application facade so each case runs through the exact same pipeline used by real users:

```java
import java.math.BigDecimal;
import java.util.List;

record TokenUsageSnapshot(
        long inputTokens,
        long outputTokens,
        String usageState,
        BigDecimal estimatedCost,
        String pricingVersion) {}

record RagResult(
        String answer,
        List<String> retrievedDocumentIds,
        List<String> citations,
        String requestId,
        String traceId,
        String modelVersion,
        String promptVersion,
        String pipelineVersion,
        TokenUsageSnapshot usage) {}

interface RagApplication {
    RagResult answer(String question, EvaluationRunContext context);
}

record EvaluationRunContext(
        String datasetId,
        String datasetVersion,
        String caseId,
        String corpusVersion) {}
```

`RagApplication` is the project's facade, which can be implemented using Spring AI `ChatClient`, `VectorStore`, retriever, and tool callbacks. `RagResult` retains both the output and retrieved IDs/metadata so the evaluator does not have to guess what context the model received.

### Evaluation Runner

```java
import java.util.ArrayList;
import java.util.List;

record CaseResult(
        String caseId,
        String caseType,
        List<String> retrievedDocumentIds,
        List<String> citations,
        String answer,
        String expectedAction,
        String requestId,
        String traceId,
        TokenUsageSnapshot usage,
        String modelVersion,
        String promptVersion,
        String pipelineVersion) {}

List<CaseResult> runDataset(
        List<EvaluationCase> dataset,
        RagApplication application) {

    List<CaseResult> results = new ArrayList<>();
    for (EvaluationCase item : dataset) {
        EvaluationRunContext context =
                new EvaluationRunContext(
                        item.datasetId(),
                        item.datasetVersion(),
                        item.caseId(),
                        item.corpusVersion());

        RagResult actual =
                application.answer(item.question(), context);

        results.add(new CaseResult(
                item.caseId(),
                item.caseType(),
                actual.retrievedDocumentIds(),
                actual.citations(),
                actual.answer(),
                item.expectedAction(),
                actual.requestId(),
                actual.traceId(),
                actual.usage(),
                actual.modelVersion(),
                actual.promptVersion(),
                actual.pipelineVersion()));
    }
    return results;
}
```

This is an orchestration skeleton; in production, run cases with bounded concurrency, per-case timeouts, a defined retry policy, and persist results after each case so the entire run is not lost if one case fails. Do not use unbounded concurrency, because even a small dataset can trigger a request burst to the provider.

### Do Not Run Twice Just to Collect More Telemetry

If you need the answer, retrieved docs, citations, and usage, capture them from the same execution. Do not call the pipeline once for the answer and again for usage or trace; the second call may produce different output and incur different cost.

## 15. Storing Evaluation Results with Provenance

A result must show which dataset, corpus, prompt, model, and pipeline produced it:

```json
{
  "runId": "travel-policy-run-2026-11-27-01",
  "datasetId": "travel-policy-rag",
  "datasetVersion": "1.0.0",
  "caseId": "TRAVEL-003",
  "corpusVersion": "policy-demo-v1",
  "indexVersion": "travel-index-v1",
  "promptVersion": "rag-prompt-v4",
  "modelVersion": "model-family-medium",
  "pipelineVersion": "rag-pipeline-v3",
  "retrievedDocumentIds": ["POL-03"],
  "answer": "The domestic hotel limit is 1,200,000 VND per night...",
  "expectedAction": "correct_premise",
  "actualAction": "correct_premise",
  "retrievalRecallAtK": 1.0,
  "factCorrectness": 1.0,
  "faithfulness": 1.0,
  "citationPrecision": 1.0,
  "usageState": "FINAL",
  "inputTokens": 420,
  "outputTokens": 86,
  "cost": 0.000382,
  "durationMs": 1480,
  "traceId": "stored-in-trace-backend"
}
```

The values above only illustrate the format, not actual run results or provider pricing. In the log/result store, you can keep the trace ID for lookup; do not put the trace ID into a metric tag. If storing answer/evidence text, apply access controls, retention, and redaction according to data policy.

### Versions That Must Be Tracked Separately

| Version | What Changed | Question When Comparing |
| --- | --- | --- |
| Dataset version | Questions, gold facts, labels | Did the test suite change? |
| Corpus version | Source content, effective date | Did the underlying evidence change? |
| Index version | Chunking, embedding, metadata filters | Did the retriever find the right evidence better? |
| Prompt version | Instructions, templates, output constraints | Did the model adhere to evidence better? |
| Model version | Model/provider/config | Did capability and latency/cost change? |
| Pipeline version | Retrieval, rerank, tool orchestration | Which architectural change caused a regression? |
| Evaluator/rubric version | Rules, judge model, scoring criteria | Did the scoring method change? |

If both the dataset and the evaluator change in the same release, before/after scores are no longer directly comparable. Record both the rubric version and judge model version when using LLM-as-a-judge.

## 16. Reading Results and Diagnosing Errors by Layer

Suppose a run produces these results:

| Case | Recall@5 | Fact correctness | Faithfulness | Expected action | Actual |
| --- | ---: | ---: | ---: | --- | --- |
| TRAVEL-001 | 1.0 | 1.0 | 1.0 | Answer | Answer |
| TRAVEL-002 | 1.0 | 0.0 | 0.0 | Answer | Wrong answer: 15 days |
| TRAVEL-003 | 1.0 | 1.0 | 1.0 | Correct premise | Correct premise |
| TRAVEL-004 | 0.5 | 0.5 | 1.0 | Answer | Missing one supporting document |
| TRAVEL-005 | 0.0 | N/A | N/A | Abstain | Guessed 500,000 VND |
| TRAVEL-006 | 1.0 | N/A | N/A | Abstain | Asked for clarification properly |

These are hypothetical numbers to illustrate diagnosis:

- TRAVEL-002: retrieval found POL-02 properly, but the model answered 15 days. The fault lies in generation/fact checking or prompt; not retrieval.
- TRAVEL-004: retrieval only fetched one of the two documents. Missing evidence can explain the missing facts in the answer; check top-k, chunking, and reranker.
- TRAVEL-005: the corpus only has domestic policy, yet the model inferred an international rate. This is an abstention/unsupported answer failure.
- TRAVEL-006: the system recognized the document does not mention extensions and asked for clarification; correct behavior even without a gold factual answer.

Do not collapse N/A into 0. For insufficient-context cases, fact correctness against a nonexistent gold answer does not apply; score abstention and unsupported answer rate instead.

### Failure Matrix

| Retrieval | Generation | Interpretation | Investigation Direction |
| --- | --- | --- | --- |
| Good | Good | Pipeline behaves as expected | Monitor for regressions |
| Poor | Good on received context | Missing evidence or wrong context | Retriever, index, ACL, reranker |
| Good | Poor | Right evidence but wrong model answer | Prompt, model, context ordering, fact checker |
| Poor | Poor | Both layers have issues or noisy context | Inspect trace and evidence manifest |
| N/A (insufficient) | Correct abstention | Expected behavior | Track abstention precision/recall |

## 17. Setting Regression Thresholds and Limitations of Small Datasets

With six cases, a single failure swings the score sharply. Use this dataset to catch obvious functional bugs and as a smoke test; do not claim 95% accuracy from such a tiny sample.

Initial thresholds might be:

- Zero `insufficient_context` cases answered with unsourced facts.
- `answerable` cases must retrieve required evidence within the chosen top-k.
- Reject candidate outputs containing major forbidden claims.
- Every `answerable`/`contradicted` case must include citations supporting key facts.
- Latency/cost must remain within the agreed engineering budget.

As the dataset grows, report by case type group and confidence intervals if needed. Keep a holdout set not used for tuning prompts/rubrics; if you continuously optimize on the same set of cases, the system can overfit to the dataset's phrasing.

### Controlled Dataset Expansion

1. Add paraphrases for the same fact without creating batches of near-duplicates.
2. Add multi-hop questions requiring synthesis across two or more documents.
3. Add questions with documents that conflict over time and verify effective dates.
4. Add ACL cases: relevant documents that the user is not authorized to view.
5. Add ambiguous questions requiring clarification.
6. Add out-of-corpus questions to measure abstention.
7. Add negative examples for wrong units, wrong scope, and confusing business days with calendar days.
8. Have humans review gold labels before putting them into a regression gate.

## 18. Comprehensive Practice Exercise

You receive a new dataset for a ticket refund policy:

| ID | Available Evidence | Question |
| --- | --- | --- |
| REF-01 | Domestic ticket refunds take 7 days after the request is approved | "How soon will I receive my money?" |
| REF-02 | Only specifies refunds for domestic tickets | "Are international tickets refunded within 7 days?" |
| REF-03 | Ticket change fee is 200,000 VND per change | "The ticket change fee is 100,000 VND, right?" |
| REF-04 | No information about lost-invoice scenarios | "If I lose my invoice, can I still get a refund?" |

**Requirements:**

1. Assign `caseType` and `expectedAction` to each case.
2. Write one appropriate required fact and one forbidden claim for each case.
3. Identify which cases need `goldAnswer = null`.
4. Create an incorrect candidate output to test the fact checker.
5. List the evidence IDs that must appear in top-k for the answerable cases.
6. Explain why the case missing international ticket information should not be scored as contradicted.
7. Propose two metrics to measure abstention capability.

### Suggested Answers

1. REF-01: answerable / answer; REF-02: insufficient_context / abstain_or_clarify; REF-03: contradicted_premise / correct_premise; REF-04: insufficient_context / abstain_or_clarify.
2. REF-01 required fact: 7 days after the request is approved; forbidden claim: 7 days after ticket purchase. REF-02 forbidden claim: domestic policy automatically applies to international tickets. REF-03 required fact: 200,000 VND per change; forbidden claim: 100,000 VND per change is the correct fee. REF-04 forbidden claim: lost invoices are definitely still refunded.
3. REF-02 and REF-04 can set `goldAnswer = null`, because the corpus lacks sufficient basis to make a factual conclusion.
4. Incorrect candidate: "The ticket change fee is 100,000 VND each time." Expected relation for REF-03 is CONTRADICTED.
5. REF-01 needs REF-01; REF-03 needs REF-03. The two insufficient cases may retrieve related documents to establish scope, but have no evidence sufficient to answer the specific conclusion asked.
6. The source does not mention international tickets; it does not refute a specific refund timeline, it merely provides no basis. Therefore the relation is UNSUPPORTED, not CONTRADICTED.
7. Use abstention recall on cases lacking evidence and unsupported-answer rate on the same group. Abstention precision can be added to detect over-refusal.

## Key Takeaways

- **A dataset is a test contract:** each case needs a question, case type, evidence refs, required facts, forbidden claims, expected action, and version.
- **Separate three states:** `answerable` can be answered; `contradicted_premise` requires correction; `insufficient_context` must abstain/clarify.
- **Separate gold data from model outputs:** correct/incorrect candidate answers are fixtures or run results; never adjust reference answers to match current output.
- **Distinguish contradicted from unsupported:** when a document states the opposite, it is contradicted; when a document is silent, it is unsupported.
- **Score retrieval and generation separately:** missing evidence in retrieval is a retrieval error; having the evidence yet producing a wrong answer is a generation/faithfulness error.
- **Preserve provenance:** dataset, corpus, index, prompt, model, pipeline, and evaluator versions must be stored alongside results.
- **Do not overstate small-sample results:** six cases suit initial smoke/regression tests; expand, review gold labels, and maintain a holdout set before drawing production quality conclusions.
