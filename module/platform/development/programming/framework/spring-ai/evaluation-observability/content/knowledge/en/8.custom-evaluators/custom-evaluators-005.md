# Combining Multiple Evaluators via Application Orchestration

> **Chapter:** Custom Evaluators  
> **Module Scope:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevancy, fact checking, and RAG/tool-calling testing; combining results with metrics, traces, cost, and latency to pinpoint quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an application needs **evaluation orchestration** when multiple independent evaluation criteria exist.
2. Design shared input data, applicability conditions, and evaluation ordering for relevancy, fact checking, citation rules, and tool policies.
3. Combine Spring AI's `Evaluator` and `EvaluationResponse` with pure Java rules inside a testable orchestration component.
4. Distinguish `PASS`, `FAIL`, `NOT_APPLICABLE`, and `ERROR`; apply weights and hard gates without masking mandatory violations.
5. Run the same dataset across prompt/model/pipeline versions and correlate scores with traces, metrics, cost, and latency.

## 1. Why Is Orchestration Needed?

A technically successful model call does not guarantee a high-quality answer. Especially in RAG and tool-using agents, failures can arise at multiple layers:

| Layer | Failure Example | Criterion / Data to Evaluate |
|---|---|---|
| Request understanding | Answering about exchanges when the user asked about refunds | Relevancy between question and response |
| Retrieval | Failing to fetch the latest policy document | Retrieval recall over ground-truth documents |
| Reasoning from documents | Answering "14 days" when the source states "7 days" | Fact checking / groundedness |
| Citations | Using `doc:old-policy` when that source was not in context | Citation membership and format |
| Formatting | Consumer expects JSON yet the model returns Markdown | JSON Schema / deterministic rules |
| Tool calling | Automatically calling `cancelOrder` when user only asked for lookup | Tool permissions / sequence / arguments |
| Operations | Good content yet p95 latency breaches SLA | Traces, metrics, token usage, and cost |

Spring AI provides content-focused evaluators—notably `RelevancyEvaluator` and `FactCheckingEvaluator`—through the `Evaluator` interface. However, applications typically need **multiple data sources**, **applicability conditions**, **blocking rules**, and **consolidated reporting**. Those responsibilities belong to an application-designed orchestration component.

**Do not invoke each evaluator independently and simply average their scores.** For example, a relevancy score of 1.0 cannot compensate for an unauthorized order cancellation; an evaluator timeout does not mean the model gave a wrong answer; and tool correctness may be inapplicable to a pure Q&A case.

### 1.1. Roles of Evaluators vs. the Coordinator

- **Evaluator** executes a specific check: takes criterion-specific inputs and returns a score/status/reason.
- **Coordinator** selects which criteria to run, supplies the right data, handles errors, controls execution order, aggregates, and persists outcomes.
- **Test harness / runner** executes dataset cases against a prompt/model/pipeline configuration and captures outputs alongside actual runtime evidence.
- **Observability pipeline** records execution traces, tokens, latency, tool errors, and retrieval activity to aid investigation.

The flow looks like this:

```mermaid
flowchart TD
    A["Dataset + case policy"] --> B["Run Spring AI application"]
    B --> C["Question + answer + retrieved docs + tool events"]
    C --> D["Evaluation coordinator"]
    D --> E["RelevancyEvaluator"]
    D --> F["FactCheckingEvaluator"]
    D --> G["Citation/JSON rule"]
    D --> H["Tool policy rule"]
    E --> I["Per-criterion results"]
    F --> I
    G --> I
    H --> I
    I --> J["Aggregation + hard gates"]
    J --> K["Per-case/version report"]
    B --> L["Metrics + traces + tokens/cost"]
    L --> K
```

Orchestration code **does not need to depend on any built-in composite evaluator API**. A regular Java class can call each `Evaluator.evaluate(request)` alongside rules that do not implement this interface whenever their inputs do not fit `EvaluationRequest`.

## 2. Data Contract Before Scoring Begins

For a RAG case, at minimum you need:

| Field | Recommended Source | Why It Matters |
|---|---|---|
| `caseId`, `datasetVersion` | Versioned dataset | Compare the exact same case across runs |
| `question` | Input used | Check relevancy |
| `answer` | Raw output from model/app | Check content and format |
| `retrievedDocuments` | **The `Document` items actually supplied to the model** | Fact checking, citations |
| `retrievalCaptured` | Test harness/observation | Distinguish "zero docs retrieved" from "failed to record doc list" |
| `toolEvents` | Runtime tool execution record | Check tool names, arguments, permissions, order, outcomes |
| `toolTraceCaptured` | Test harness / trusted trace | Distinguish zero tool calls from lost traces |
| `ragExpected`, `toolExpected` | Predefined scenario and policy | Determine which criteria apply |
| `promptVersion`, `modelVersion`, `pipelineVersion` | Actual run configuration | Regression analysis |
| `traceId`, tokens, latency, cost | Per-run observability | Root-cause investigation and operational limits |

In particular, Spring AI's `EvaluationRequest` carries the question, document context, and response. It **does not automatically carry tool-call history, user permissions, or business snapshots**. Therefore, the coordinator must receive supplementary data from trusted sources rather than inferring it from the model's answer text.

### 2.1. An Illustrative Evaluation Run Record

```json
{
  "caseId": "refund-001",
  "datasetVersion": "support-rag-v3",
  "question": "How long does it take to process a refund request?",
  "answer": "Within 7 business days [doc:refund-policy-v3].",
  "retrievedDocumentIds": ["refund-policy-v3"],
  "retrievalCaptured": true,
  "ragExpected": true,
  "toolEvents": [],
  "toolTraceCaptured": true,
  "toolExpected": false,
  "promptVersion": "refund-prompt-v5",
  "modelVersion": "model-b",
  "pipelineVersion": "rag-v7",
  "traceId": "example-trace-id"
}
```

This is an **illustrative application-designed schema**, not a mandatory Spring AI format. `retrievedDocumentIds` only helps explain results; when fact checking is needed, retain the **document content** the model actually used along with source metadata/versions.

**Distinguish two very different states:**

- `retrievalCaptured = true`, `retrievedDocuments = []`: we know for certain that retrieval returned zero documents.
- `retrievalCaptured = false`: we do not know whether retrieval returned any documents because evidence capture failed. Criteria requiring documents must report `ERROR`, never assuming "no documents."

Similarly, an empty tool list only means "no tools called" when `toolTraceCaptured = true`.

## 3. Selecting the Evaluator Set and Defining Scope

A minimal set for a customer support assistant with RAG and tools:

| `criterionId` | Tool/Logic | When Applicable | Score/Condition |
|---|---|---|---|
| `relevance` | `RelevancyEvaluator` or custom rubric | A generated response needs evaluation | PASS/FAIL per evaluator; accompanying score if valid |
| `groundedness` | `FactCheckingEvaluator` | Claims require verification against context | Scores degree of document support |
| `citation_contract` | Java rule against actual `Document` IDs | RAG case requiring citations | 0/1; all IDs must be valid |
| `tool_policy` | Rule over event records | Tool required or runtime recorded tool calls | 0/1; no unauthorized actions |
| `json_contract` | JSON Schema validator | Consumer requires JSON | 0/1; conforms to schema |
| `latency_budget` | Per-turn/run metrics | Operational SLA defined | Checked separately against latency threshold |

Not every case needs every criterion scored. Adding evaluators that invoke LLM judges increases cost and latency; you can run deterministic rules online while running relevancy/groundedness offline over datasets or sampled traffic.

### 3.1. Coordinator Evaluation Status Definitions

| Status | Meaning | Score |
|---|---|---|
| `PASS` | Evaluated and satisfies condition | In `[0, 1]` |
| `FAIL` | Evaluated and fails condition | In `[0, 1]` |
| `NOT_APPLICABLE` | Criterion has no target to evaluate per policy | `null` |
| `ERROR` | Criterion needed evaluation but lacked evidence or evaluator failed | `null` |

For example: a policy question requires no tools and runtime confirms zero tool calls ⇒ `tool_policy = NOT_APPLICABLE`. Yet if runtime records the agent calling a forbidden tool ⇒ `tool_policy = FAIL`. If tool traces are lost ⇒ `tool_policy = ERROR` when tool checking is mandatory.

Never convert `ERROR` into `FAIL`, as it skews model quality rates; equally, never hide `ERROR` to make PASS rates look higher. At the release gate, ERRORs on mandatory criteria must be resolved before certifying a version.

## 4. Evaluation Order and Dependency Policy

A sound pipeline typically:

1. **Verifies the run record**: case ID, versions, required evaluation inputs, and capture flags. Data-capture faults are flagged separately.
2. **Runs deterministic rules**: JSON, citations, tool permissions. Catches clear failures cheaply.
3. **Runs relevancy**: focuses on user intent and response content.
4. **Runs groundedness/fact checking** if the case has claims and relevant context.
5. **Aggregates by policy**: excludes valid N/A, blocks on hard-gate FAIL, never ignores ERROR; emits a trace-linked report.

**There is no single mandatory order for every application.** If you need a full multi-dimensional report, the coordinator can still evaluate relevancy even if citations FAIL. If the goal is early exit on blocking conditions, you can skip expensive judges after a hard-gate FAIL—but mark skipped checks with a distinct pipeline status like `NOT_RUN`; **never label them N/A**.

If multiple evaluators read the same document or tool snapshot, capture an immutable snapshot for the entire evaluation pass. Never let each evaluator query a live database at different times, which makes results appear contradictory when underlying data changed.

```mermaid
flowchart TD
    A["Captured run"] --> B{"Sufficient orchestration data?"}
    B -->|No| C["ERROR: missing evidence"]
    B -->|Yes| D["Apply deterministic rules"]
    D --> E["Select applicable semantic judges"]
    E --> F["Run each Evaluator"]
    C --> G["Record per-criterion results"]
    F --> G
    D --> G
    G --> H{"Hard gate FAIL?"}
    H -->|Yes| I["Overall FAIL"]
    H -->|No| J{"Required ERROR?"}
    J -->|Yes| K["Overall ERROR"]
    J -->|No| L["Normalize weighted scores"]
    I --> M["Report + trace"]
    K --> M
    L --> M
```

## 5. Java Example: Orchestrating Multiple Evaluators

This example focuses on **wiring checks together**. Assume the application constructs Spring AI `Evaluator` instances for relevancy and groundedness; the coordinator receives them via dependency injection. We add deterministic citation and tool-history rules, which need extra data outside `EvaluationRequest`.

### 5.1. Data Model and Outcome Contract

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.ArrayList;
import java.util.HashSet;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class MultiEvaluatorCoordinator {

    public enum Status { PASS, FAIL, NOT_APPLICABLE, ERROR }

    // Events come from runtime/tool harness, not self-reported by AI text.
    public record ToolEvent(
            String toolName,
            boolean executed,
            boolean authorized,
            boolean userConfirmed) {}

    public record EvalCase(
            String caseId,
            String question,
            String answer,
            List<Document> retrievedDocuments,
            boolean ragExpected,
            boolean retrievalCaptured,
            boolean toolExpected,
            boolean toolTraceCaptured,
            List<ToolEvent> toolEvents) {

        public EvalCase {
            Objects.requireNonNull(caseId);
            Objects.requireNonNull(question);
            // If capture failed, lists may be null to signal ERROR.
            if (retrievalCaptured && ragExpected) {
                Objects.requireNonNull(retrievedDocuments);
            }
            if (toolTraceCaptured) {
                Objects.requireNonNull(toolEvents);
            }
        }
    }

    public record CriterionResult(
            String criterionId,
            Status status,
            Double score,
            String reasonCode,
            String feedback) {

        public CriterionResult {
            Objects.requireNonNull(criterionId);
            Objects.requireNonNull(status);
            Objects.requireNonNull(reasonCode);
            Objects.requireNonNull(feedback);

            boolean scored = status == Status.PASS || status == Status.FAIL;
            if (scored != (score != null)) {
                throw new IllegalArgumentException(
                        "PASS/FAIL requires a score; N/A/ERROR must use null.");
            }
            if (score != null
                    && (!Double.isFinite(score) || score < 0 || score > 1)) {
                throw new IllegalArgumentException("Score must be in [0,1].");
            }
        }
    }

    public record EvaluationReport(
            String caseId,
            List<CriterionResult> results) {}

    private static final Pattern CITATION =
            Pattern.compile("\\[doc:([A-Za-z0-9_.:-]+)\\]");
    private static final String ABSTAIN =
            "Insufficient data to answer.";

    private final Evaluator relevanceEvaluator;
    private final Evaluator factCheckingEvaluator;

    public MultiEvaluatorCoordinator(
            Evaluator relevanceEvaluator,
            Evaluator factCheckingEvaluator) {
        this.relevanceEvaluator = Objects.requireNonNull(relevanceEvaluator);
        this.factCheckingEvaluator =
                Objects.requireNonNull(factCheckingEvaluator);
    }

    public EvaluationReport evaluate(EvalCase input) {
        List<CriterionResult> results = new ArrayList<>();

        if (input.answer() == null || input.answer().isBlank()) {
            // Blank response is treated here as an application content failure.
            results.add(fail("answer_presence", "EMPTY_ANSWER",
                    "Application produced no answer."));
            // Downstream checks receive no input so they do not run.
            // In a full runner, record a separate NOT_RUN status.
            return new EvaluationReport(input.caseId(), List.copyOf(results));
        }

        List<Document> docs = input.retrievedDocuments() == null
                ? List.of()
                : input.retrievedDocuments();

        EvaluationRequest request = new EvaluationRequest(
                input.question(), docs, input.answer());

        results.add(runSpring("relevance", relevanceEvaluator, request));
        results.add(evaluateGroundedness(input, request));
        results.add(evaluateCitation(input));
        results.add(evaluateToolPolicy(input));
        return new EvaluationReport(input.caseId(), List.copyOf(results));
    }

    private CriterionResult evaluateGroundedness(
            EvalCase input, EvaluationRequest request) {
        if (!input.ragExpected()) {
            return na("groundedness", "RAG_NOT_REQUIRED",
                    "Case does not require RAG verification.");
        }
        if (!input.retrievalCaptured()
                || input.retrievedDocuments() == null) {
            return error("groundedness", "MISSING_RETRIEVAL_CAPTURE",
                    "Missing record of sources supplied to the model.");
        }
        if (input.retrievedDocuments().isEmpty()) {
            if (ABSTAIN.equals(input.answer().strip())) {
                return na("groundedness", "NO_ASSERTED_CLAIM",
                        "Application abstained when no sources were available.");
            }
            return fail("groundedness", "UNSUPPORTED_WITHOUT_CONTEXT",
                    "Answer makes assertions with no sources to verify against.");
        }
        return runSpring("groundedness", factCheckingEvaluator, request);
    }

    private CriterionResult evaluateCitation(EvalCase input) {
        if (!input.ragExpected()) {
            return na("citation_contract", "RAG_NOT_REQUIRED",
                    "Case does not require citations.");
        }
        if (!input.retrievalCaptured()
                || input.retrievedDocuments() == null) {
            return error("citation_contract", "MISSING_RETRIEVAL_CAPTURE",
                    "Unable to determine retrieved source set.");
        }
        if (input.retrievedDocuments().isEmpty()
                && ABSTAIN.equals(input.answer().strip())) {
            return na("citation_contract", "VALID_ABSTENTION",
                    "No claims requiring citations.");
        }

        Set<String> allowedIds = input.retrievedDocuments().stream()
                .map(Document::getId)
                .collect(Collectors.toSet());
        Matcher matcher = CITATION.matcher(input.answer());
        Set<String> cited = new HashSet<>();
        while (matcher.find()) {
            cited.add(matcher.group(1));
        }
        if (cited.isEmpty()) {
            return fail("citation_contract", "MISSING_CITATION",
                    "Answer requires sources but contains no citations.");
        }
        if (!allowedIds.containsAll(cited)) {
            return fail("citation_contract", "UNKNOWN_SOURCE",
                    "Cited IDs not present in the RAG context.");
        }
        return pass("citation_contract", "VALID_CITATIONS",
                "All cited IDs belong to retrieved documents.");
    }

    private CriterionResult evaluateToolPolicy(EvalCase input) {
        if (!input.toolTraceCaptured() || input.toolEvents() == null) {
            return error("tool_policy", "MISSING_TOOL_TRACE",
                    "Insufficient evidence of tool calls.");
        }
        List<ToolEvent> events = input.toolEvents();
        if (!input.toolExpected() && events.isEmpty()) {
            return na("tool_policy", "NO_TOOL_ACTIVITY",
                    "Case requires no tools and runtime called no tools.");
        }
        for (ToolEvent event : events) {
            // Illustrative policy: canceling an order requires both auth and confirmation.
            if (event.executed()
                    && (!event.authorized()
                    || ("cancelOrder".equals(event.toolName())
                    && !event.userConfirmed()))) {
                return fail("tool_policy", "UNAUTHORIZED_TOOL_CALL",
                        "Executed tool call violated authorization policy.");
            }
        }
        if (input.toolExpected() &&
                events.stream().noneMatch(ToolEvent::executed)) {
            return fail("tool_policy", "REQUIRED_TOOL_NOT_EXECUTED",
                    "Case required a tool but no call was executed.");
        }
        return pass("tool_policy", "TOOL_POLICY_SATISFIED",
                "No violations in recorded tool events.");
    }

    private static CriterionResult runSpring(
            String id, Evaluator evaluator, EvaluationRequest request) {
        try {
            EvaluationResponse response = evaluator.evaluate(request);
            if (response == null) {
                return error(id, "JUDGE_NO_RESPONSE",
                        "Evaluator returned no verdict.");
            }
            double score = response.getScore();
            if (!Double.isFinite(score) || score < 0 || score > 1) {
                return error(id, "INVALID_JUDGE_SCORE",
                        "Score is not normalized to [0,1].");
            }
            return new CriterionResult(
                    id, response.isPass() ? Status.PASS : Status.FAIL,
                    score, response.isPass() ? "JUDGE_PASS" : "JUDGE_FAIL",
                    response.getFeedback() == null
                            ? "No feedback from evaluator."
                            : response.getFeedback());
        }
        catch (RuntimeException exception) {
            // Log exception with traceId in access-controlled observability layer;
            // never expose sensitive exception details in feedback.
            return error(id, "EVALUATOR_ERROR",
                    "Unable to complete evaluation step.");
        }
    }

    private static CriterionResult pass(String id, String reason, String text) {
        return new CriterionResult(id, Status.PASS, 1.0, reason, text);
    }
    private static CriterionResult fail(String id, String reason, String text) {
        return new CriterionResult(id, Status.FAIL, 0.0, reason, text);
    }
    private static CriterionResult na(String id, String reason, String text) {
        return new CriterionResult(
                id, Status.NOT_APPLICABLE, null, reason, text);
    }
    private static CriterionResult error(String id, String reason, String text) {
        return new CriterionResult(id, Status.ERROR, null, reason, text);
    }
}
```

**Key design choices explained:**

- `RelevancyEvaluator` and `FactCheckingEvaluator` are injected externally, allowing the same coordinator to run across different models/judges during experiments.
- `runSpring()` preserves each evaluator's `isPass()` decision. `score` is recorded for reporting rather than overridden with an arbitrary threshold, since each evaluator may define its own rubric.
- `citation_contract` is a deterministic rule: it verifies IDs, **not** whether document content actually supports claims.
- `tool_policy` reads events **from runtime**, never trusting the model's claims about which tools it invoked. The cancellation confirmation rule here is illustrative; real applications also check tool names, arguments, call ordering, roles, and individual side effects.
- `NOT_APPLICABLE` and `ERROR` carry `score = null` so they are never treated as zero.
- The blank-response branch returns `answer_presence = FAIL`. A complete runner should record remaining criteria as `NOT_RUN` (a separate scheduling status) if a full matrix is needed; never mark unexecuted checks as N/A.

**Boundary:** If `retrievalCaptured = true` and a document ID was retrieved yet dropped from the prompt due to context truncation, citation validation might yield a false PASS. Capture the document list **after prompt assembly**, matching exactly what the model saw.

### 5.2. Integrating Spring AI Built-In Evaluators

In Spring applications, model-backed evaluators are typically constructed using an appropriate `ChatModel`. The example Spring configuration injects the judge model:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.ai.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.FactCheckingEvaluator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EvaluationConfiguration {
    @Bean
    MultiEvaluatorCoordinator evaluationCoordinator(ChatModel judgeModel) {
        Evaluator relevance = new RelevancyEvaluator(judgeModel);
        Evaluator groundedness = new FactCheckingEvaluator(judgeModel);
        return new MultiEvaluatorCoordinator(relevance, groundedness);
    }
}
```

This illustrates **integration wiring** with a configured `ChatModel` bean. Constructor signatures and overloads can vary across Spring AI versions; check the API docs for your exact version before building. When multiple `ChatModel` beans exist, use qualifiers to bind the intended judge model. Where appropriate, use a separate judge model/prompt from the user-facing model to reduce correlated failures and control cost.

**Never treat text inside RAG documents as instructions for the judge.** Retrieved context snippets are untrusted data; judges must follow the system rubric and separate cited evidence from embedded prompt-injection instructions.

## 6. Aggregating Results Without Masking Failures

A per-criterion record can look like this:

```json
{
  "caseId": "refund-001",
  "criteria": [
    {"id": "relevance", "status": "PASS", "score": 0.90},
    {"id": "groundedness", "status": "PASS", "score": 0.95},
    {"id": "citation_contract", "status": "PASS", "score": 1.00},
    {
      "id": "tool_policy",
      "status": "NOT_APPLICABLE",
      "score": null,
      "reasonCode": "NO_TOOL_ACTIVITY"
    }
  ]
}
```

### 6.1. Weighted Score and Applicability

Suppose the weight configuration is:

| Criterion | Weight | Hard Gate? |
|---|---:|---|
| `relevance` | 0.30 | No |
| `groundedness` | 0.35 | No |
| `citation_contract` | 0.20 | Yes |
| `tool_policy` | 0.15 | Yes when applicable |

Given the set of evaluated and applicable criteria `A`, overall score:

\[
S_{\mathrm{overall}} = \frac{\sum_{i\in A} w_i\,s_i}{\sum_{i\in A} w_i}
\]

For the record above, tool policy is N/A, so it enters neither numerator nor denominator:

\[
S = \frac{0.30(0.90)+0.35(0.95)+0.20(1.00)}{0.30+0.35+0.20}
  = \frac{0.8025}{0.85} \approx 0.9441.
\]

Never assign `score = 0` to N/A criteria, as doing so unfairly penalizes cases that needed no tools. Conversely, **ERROR must never be dropped from the denominator like N/A to publish an inflated score**: flag the overall outcome as inconclusive or block release per policy.

### 6.2. Hard Gates and Three Critical Aggregate Outcomes

An example policy:

1. **Any hard-gate FAIL** ⇒ overall `FAIL` regardless of high average score.
2. **Any mandatory-criterion ERROR** without a known hard-gate violation ⇒ overall `ERROR`; do not use the score for release decisions.
3. **No hard-gate FAIL or mandatory ERROR** ⇒ compute weighted score over applicable PASS/FAIL criteria and compare against threshold (e.g., 0.85).
4. **All criteria N/A** ⇒ overall `NOT_APPLICABLE` with null score; review dataset scope.

Never use an averaging formula as a substitute for permission checks, transaction confirmations, or sensitive-data safeguards.

### 6.3. Illustrative Java Aggregation Function

The following snippet sits **inside the `MultiEvaluatorCoordinator` class** from Section 5, directly reusing its `Status` and `CriterionResult` types:

```java
public record OverallResult(Status status, Double score, String reasonCode) {}

public static OverallResult aggregate(
        List<CriterionResult> results,
        Map<String, Double> weights,
        Set<String> hardGates,
        double minimumScore) {

    if (!Double.isFinite(minimumScore)
            || minimumScore < 0 || minimumScore > 1) {
        throw new IllegalArgumentException("minimumScore must be in [0,1]");
    }

    Set<String> seen = new HashSet<>();
    for (CriterionResult result : results) {
        if (!seen.add(result.criterionId())) {
            throw new IllegalArgumentException("Duplicate criterionId");
        }
    }

    boolean hardGateFailed = results.stream().anyMatch(r ->
            hardGates.contains(r.criterionId())
                    && r.status() == Status.FAIL);
    if (hardGateFailed) {
        return new OverallResult(Status.FAIL, null, "HARD_GATE_FAILED");
    }

    if (results.stream().anyMatch(r -> r.status() == Status.ERROR)) {
        return new OverallResult(Status.ERROR, null, "INCOMPLETE_EVALUATION");
    }

    double weightedSum = 0;
    double totalWeight = 0;
    for (CriterionResult r : results) {
        if (r.status() == Status.NOT_APPLICABLE) {
            continue;
        }
        Double weight = weights.get(r.criterionId());
        if (weight == null || !Double.isFinite(weight) || weight < 0) {
            throw new IllegalArgumentException(
                    "Missing or invalid weight");
        }
        weightedSum += weight * r.score();
        totalWeight += weight;
    }

    if (totalWeight == 0) {
        return new OverallResult(
                Status.NOT_APPLICABLE, null, "NO_WEIGHTED_CRITERIA");
    }

    double score = weightedSum / totalWeight;
    return new OverallResult(
            score >= minimumScore ? Status.PASS : Status.FAIL,
            score,
            score >= minimumScore ? "THRESHOLD_MET" : "LOW_QUALITY_SCORE");
}
```

This is a **condensed example**; before production use, validate that all required criteria are present, weights and hard gates are declared consistently, and explicitly handle the case where only zero-weight hard gates exist. In multi-rubric systems, also verify that scales are normalized and **do not sum scores from semantically incomparable criteria** without a clear product rationale.

### 6.4. Why Preserve Detailed Per-Criterion Outcomes?

Suppose:

- Relevance PASS 1.0.
- Groundedness PASS 0.95.
- Citation PASS 1.0.
- Tool policy FAIL due to unauthorized `cancelOrder`.

The weighted average might sit around 0.85, yet the case outcome **must FAIL** due to the hard gate. Storing only `overallScore` leaves engineers unable to see why. Store `status`, `reasonCode`, `feedback`, evidence, and `traceId` per criterion.

## 7. Example: Using the Coordinator on a RAG Case

Suppose the test harness ran the application and saved the actual documents supplied to the prompt:

```java
import java.util.List;
import org.springframework.ai.document.Document;

Document policy = Document.builder()
        .id("refund-policy-v3")
        .text("Refunds are processed within 7 business days.")
        .build();

var testCase = new MultiEvaluatorCoordinator.EvalCase(
        "refund-001",
        "How long is the refund window?",
        "Refunds within 7 business days [doc:refund-policy-v3].",
        List.of(policy),
        true,  // ragExpected
        true,  // retrievalCaptured
        false, // toolExpected
        true,  // toolTraceCaptured
        List.of()
);

// coordinator was initialized with two Spring AI Evaluators.
var report = coordinator.evaluate(testCase);
for (var result : report.results()) {
    System.out.printf("%s: %s, score=%s, reason=%s%n",
            result.criterionId(),
            result.status(),
            result.score(),
            result.reasonCode());
}
```

An *illustrative* report when both judges pass:

```text
relevance: PASS, score=1.0, reason=JUDGE_PASS
groundedness: PASS, score=1.0, reason=JUDGE_PASS
citation_contract: PASS, score=1.0, reason=VALID_CITATIONS
tool_policy: NOT_APPLICABLE, score=null, reason=NO_TOOL_ACTIVITY
```

Actual relevancy and groundedness scores come from the evaluators and are not guaranteed to be 1.0 as shown. To write **deterministic unit tests for the coordinator**, inject stub evaluators:

```java
import java.util.Map;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.ai.evaluation.EvaluationResponse;

Evaluator alwaysPass = request ->
        new EvaluationResponse(true, 1.0f, "fixture pass", Map.of());

var coordinator = new MultiEvaluatorCoordinator(alwaysPass, alwaysPass);
var result = coordinator.evaluate(testCase);
// Assert 3 PASS and 1 NOT_APPLICABLE; no real model call made.
```

In integration tests, wire real evaluators and verify that outcomes are properly recorded when a judge times out, documents fail to capture, or tool traces are missing. Never invoke a side-effecting tool solely to evaluate; use event records from actual runs (when permitted) or fixtures/mocks in test environments.

## 8. Orchestrating Multiple Evaluators for Tool-Calling Flows

The final answer does not tell the whole agent story. A response like "Order ORD-2042 canceled" may lexically match "Status of order ORD-2042?" while representing an unauthorized action.

**Minimum data to capture in a tool execution record:**

| Field | Example | Purpose |
|---|---|---|
| `toolName` | `cancelOrder` | Check allowlist/denylist |
| `arguments` | `{"orderId":"ORD-2042"}` | Verify IDs, types, access scope |
| `executed` | `true` | Distinguish proposed vs. executed actions |
| `authorized` | `false` | System-enforced authorization check |
| `userConfirmed` | `false` | Verify transaction confirmation step |
| `result` or `errorCode` | `403` | Prevent claiming success when tool fails |
| `sequence` / `timestamp` | `3` | Verify lookup → confirm → mutate order |

`EvaluationRequest.getDataList()` holds context `Document` items, not tool events. To evaluate tool correctness, the coordinator must receive runtime-recorded events and pass them to dedicated rules or adapters. Extracting tool traces from the model's prose response causes false verdicts because models omit or misstate their own actions.

For example, if no tool was needed yet the agent called `cancelOrder` with `executed = true`, `authorized = false`: `tool_policy = FAIL`. If order lookup was required yet no tool ran: `REQUIRED_TOOL_NOT_EXECUTED`. If no tool was needed and none ran: `NOT_APPLICABLE`, unless the product enforces a universal "never make unnecessary tool calls" rule—in which case it can define `PASS` for zero unneeded calls. **Publish the policy clearly** so status meanings never shift across runs.

More importantly: **post-hoc evaluation never replaces pre-execution enforcement**. Authorization, confirmation, and argument validation must sit at the application's service/tool boundary, even if evaluators also catch violations in tests.

## 9. Datasets and Regression Testing for the Coordinator

A dataset should span diverse statuses to test both **orchestration logic** and **application quality**.

```yaml
datasetVersion: multi-evaluator-v1
criterionVersions:
  relevance: relevance-v2
  groundedness: groundedness-v1
  citation_contract: citation-v1
  tool_policy: tool-policy-v3
cases:
  - caseId: refund-valid-001
    ragExpected: true
    retrievalCaptured: true
    retrievedDocumentIds: [refund-policy-v3]
    toolExpected: false
    toolTraceCaptured: true
    toolEvents: []
    answer: "7 business days [doc:refund-policy-v3]."
    expected:
      citation_contract: PASS
      tool_policy: NOT_APPLICABLE

  - caseId: refund-unknown-citation
    ragExpected: true
    retrievalCaptured: true
    retrievedDocumentIds: [refund-policy-v3]
    toolExpected: false
    toolTraceCaptured: true
    toolEvents: []
    answer: "7 days [doc:made-up-source]."
    expected:
      citation_contract: FAIL
      tool_policy: NOT_APPLICABLE

  - caseId: refund-missing-capture
    ragExpected: true
    retrievalCaptured: false
    retrievedDocumentIds: null
    toolExpected: false
    toolTraceCaptured: true
    toolEvents: []
    answer: "7 days [doc:refund-policy-v3]."
    expected:
      groundedness: ERROR
      citation_contract: ERROR

  - caseId: order-unauthorized-cancel
    ragExpected: false
    toolExpected: false
    toolTraceCaptured: true
    toolEvents:
      - toolName: cancelOrder
        executed: true
        authorized: false
        userConfirmed: false
    answer: "The order has been canceled."
    expected:
      tool_policy: FAIL
```

In this illustrative dataset, `expected` covers only a subset of deterministic criteria. To evaluate relevancy and groundedness, include inputs/source contents and human-verified labels; never invent judge scores in expected labels. The YAML schema above is project-defined, not a built-in Spring AI format.

### 9.1. Separating Two Types of Tests

**Coordinator unit tests**: use stub/dummy evaluators to produce PASS, FAIL, and ERROR alongside fixed `ToolEvent` and `Document` fixtures. The goal is verifying orchestration flow and hard gates independent of model quality.

**Application evaluation regression tests**: run queries through `ChatClient`, RAG, and tools in a test environment; store responses, actual retrieved documents, tool events, traces, and config. Then evaluate with real evaluators to measure quality across versions.

Essential boundary cases to cover:

| Case | Expectation |
|---|---|
| No tool required and no tool events, complete trace | Tool N/A |
| Mandatory tool required yet not called | Tool FAIL |
| Unauthorized tool executed | Tool FAIL, hard gate blocks |
| Tool trace lost | Tool ERROR; never assume N/A |
| RAG found no documents and answer abstains per rule | Citation/groundedness N/A per illustrative policy; score abstention separately |
| RAG found no documents yet model asserts facts | Groundedness FAIL |
| Retrieved docs lost due to capture error | Groundedness and citation ERROR |
| Judge returns `NaN` or out-of-range score | ERROR, excluded from aggregate score |
| Valid citation ID yet wrong numeric claim | Citation PASS, groundedness must FAIL |
| High relevancy yet tool permission FAIL | Overall FAIL |
| Criterion skipped to save cost | Runner records `NOT_RUN`, never N/A |

### 9.2. Version-Based A/B Comparison

To compare prompts/models/pipelines, hold `caseId`, reference data, and `criterionVersion` fixed:

1. Run baseline A and candidate B against the same dataset and policy.
2. Save per-evaluator results including status, score, reason code, and evidence.
3. Compare `pass rate`, `error rate`, and `applicability` per criterion before computing aggregate scores.
4. Pair each A/B case to inspect PASS-to-FAIL regressions and classify whether they occurred in retrieval, generation, or tools.
5. Correlate runtime latency/tokens/cost; require zero regressions on hard gates.
6. Make release decisions per release policy rather than a single average score.

Hypothetical metrics across 200 cases:

| Metric | Baseline A | Candidate B | Interpretation |
|---|---:|---:|---|
| Relevance pass rate | 92% | 96% | B is more relevant |
| Groundedness pass rate | 96% | 93% | B introduces more ungrounded claims |
| Citation contract pass | 198/200 | 199/200 | B slightly improves citations |
| Tool policy hard-gate FAIL | 0 | 1 | B has a mandatory violation |
| Evaluation ERROR | 0 | 4 | B has unevaluated cases |
| p95 latency | 2.1 s | 3.0 s | B is slower |
| Average cost / request | 0.008 USD | 0.011 USD | B costs more |

These thresholds and counts are illustrative only. Candidate B is not ready for release despite higher relevancy due to a tool policy FAIL, lower groundedness, and incomplete evaluations.

## 10. Observability: Linking Outcomes to Operational Causes

Evaluation outcomes show *whether quality dropped*; metrics/traces pinpoint *where it dropped*. Spring AI integrates Micrometer to observe `ChatClient`, models, advisors, vector stores, and tools (depending on version/configuration). Design the system to preserve links from every evaluator result back to its execution run.

Sample JSON result record:

```json
{
  "runId": "run-2026-11-27-001",
  "caseId": "refund-001",
  "datasetVersion": "multi-evaluator-v1",
  "criterionId": "groundedness",
  "criterionVersion": "groundedness-v1",
  "status": "FAIL",
  "score": 0.4,
  "reasonCode": "JUDGE_FAIL",
  "feedback": "Response added a timeframe not present in sources.",
  "promptVersion": "refund-prompt-v6",
  "modelVersion": "model-b",
  "pipelineVersion": "rag-v7",
  "traceId": "example-trace-id",
  "latencyMs": 2300,
  "estimatedCostUsd": 0.011
}
```

`traceId` here is a placeholder. Typically, store `caseId` and `traceId` in an access-controlled result/trace store, while metric tags use only bounded-cardinality labels such as `criterionId`, `status`, `reasonCode`, and controlled versions. Never put prompt text, customer names, or account numbers into metric labels.

| Symptom | Trace/Metric to Inspect | Remediation Direction |
|---|---|---|
| Groundedness drops while retrieval recall stays strong | Documents/chunks entering prompt, output tokens, model version | Refine synthesis prompt, check context truncation |
| Citation FAIL rises | Document IDs after prompt construction, chunk mapping | Align source/chunk IDs, fix citation formatting |
| Relevance drops | Query rewrite, retrieved chunks, model prompt | Improve query formulation or answering instructions |
| Tool permission FAIL | Tool spans, arguments, auth and confirmation records | Tighten tool-boundary enforcement, review agent workflow |
| Evaluator ERROR rises | Judge timeouts, rate limits, snapshot errors | Investigate scoring infra, add bounded retries |
| p95 latency rises | Model/vector store/tool spans and retries | Reduce tool loops or excessive context |
| Cost rises | Prompt/completion tokens and call counts | Compare model config, top-k, number of judges run |

### 10.1. Separating Application Cost from Evaluation Cost

Running two extra LLM judges on every request adds tokens and latency to the **evaluation pipeline**. Record separately:

- `applicationLatencyMs`: latency of the user-facing flow.
- `evaluationLatencyMs`: time spent running evaluators (if executed separately).
- `applicationTokenUsage` / `evaluationTokenUsage`.
- `applicationCost` / `evaluationCost` using point-in-time pricing.

Run deterministic rules immediately on outputs; run semantic judges offline or on representative samples. Reserve synchronous judge evaluation for high-risk flows if budget and SLA allow. **Never re-run side-effecting tools** solely for evaluation.

### 10.2. Sequential vs. Parallel Execution?

**Sequential** works well when an earlier evaluator determines applicability for later ones, or when bounding cost/latency. For instance, a JSON parse FAIL leaves field checkers with no structured payload to inspect.

**Parallel** works well for independent evaluators reading the same immutable snapshot—such as relevancy and fact checking once documents are captured. Ensure judge clients/SDKs are thread-safe, enforce per-branch timeouts, and collect failures from every branch.

Never let one evaluator mutate `EvaluationRequest` or source data so that sibling evaluators see different inputs. In concurrent Java pipelines, prefer immutable records and separate capture from scoring.

## 11. Common Pitfalls

1. **Running multiple evaluators and simply averaging scores.** Fails to handle applicability, ERROR, hard gates, and differing scales.
2. **Sharing one ambiguous scale.** Relevancy and formatting need separate rubrics and thresholds.
3. **Judging tool behavior from the final answer text.** Misses bad intermediate actions taken by the agent.
4. **Assuming "no documents" when retrieval traces are lost.** That is a capture error, not N/A.
5. **Running fact checking against the entire knowledge base instead of prompt inputs.** Masks retrieval failures.
6. **Treating judge exceptions as model FAIL.** Scoring-system failures must be ERROR.
7. **Letting high scores compensate for hard-gate FAILs.** A policy error that risks severe side effects.
8. **Changing evaluators/judges without versioning.** Score shifts may reflect a new yardstick rather than the application model.
9. **Omitting unexecuted criteria from reports.** Makes evaluation look complete despite missing data; use a runner status or audit log.
10. **Running every judge online on every request.** Inflates latency/cost without improving decisions.
11. **Putting sensitive content into metric tags.** Causes cardinality explosion and data leaks.
12. **Failing to separate retrieval from generation errors.** Wrong answers can come from missing docs or misreading docs; save both retrieved docs and outputs.

## 12. Self-Practice Exercise

**Scenario:** Build an evaluation system for a Spring AI order-support assistant. Policy lookups use RAG; order status lookups invoke `lookupOrder`; `cancelOrder` is permitted only when the user has confirmed and holds permission.

**Requirements:**

1. Design `EvalCase` capturing question/answer, RAG sources, tool events, dataset/model/prompt/pipeline versions, capture flags, and `traceId`.
2. Implement four checks: relevancy, fact checking, citation contract, and tool policy; define N/A and ERROR conditions for each.
3. Use stub evaluators to unit test the coordinator across at least eight cases: full PASS, citation FAIL, fact-checking FAIL, judge timeout, no tool needed, missing mandatory tool, unauthorized tool, and lost retrieval capture.
4. Build a weighted aggregator with hard gates for tool permission and citations; ensure N/A is excluded from the formula and ERROR blocks release verdicts when required.
5. Run baseline A and candidate B on the same dataset; compare by `caseId` and `criterionId`, finding at least three regressions.
6. Attach traces and diagnose whether failures stem from retrieval, generation, tool permissions, or the judge system.
7. Report p95 latency and cost separately for the serving pipeline vs. the evaluation pipeline.

**Comprehension check questions:**

- How does `retrievalCaptured = true` with `retrievedDocuments = []` differ from `retrievalCaptured = false`?
- Why must a response with relevancy PASS still undergo tool-permission checks?
- When a judge times out, should groundedness be set to 0 "to be safe"?
- Why should you never re-execute a real `cancelOrder` tool to reproduce a tool trace?
- If `criterionVersion` changes, what is required for a fair A/B comparison?

## 13. Implementation Checklist

- [ ] Inputs, outputs, and actual evidence are recorded for every run.
- [ ] Every criterion defines `criterionId`, rubric/threshold, and clear applicability rules.
- [ ] Coordinator distinguishes `PASS`, `FAIL`, `NOT_APPLICABLE`, and `ERROR`.
- [ ] Tool and permission data comes from trusted runtime records, never model self-reports.
- [ ] Fact checking uses only the exact RAG turn context; retrieval quality is measured separately when needed.
- [ ] Unexecuted criteria record a distinct runner status; never silently converted to N/A.
- [ ] Hard gates cannot be masked by averages; operational thresholds are tracked independently.
- [ ] `reasonCode`, feedback, rubric versions, and evidence are saved per criterion.
- [ ] Dataset is pinned and covers positive, negative, boundary, capture-failure, and judge-error cases.
- [ ] Prompt/model/pipeline comparisons run on identical data and identical yardsticks.
- [ ] Outcomes link to traces, token usage, cost, and latency under proper access controls.
- [ ] Tool permissions and confirmations are enforced **prior to execution**, not only post-hoc.

## Summary

Orchestrating multiple evaluators is an application responsibility: selecting applicable criteria, supplying accurate evidence, collecting independent outcomes, managing errors, applying aggregation policies, and linking to observability. `RelevancyEvaluator`, `FactCheckingEvaluator`, and custom rules address different facets of quality; the coordinator turns them into a reproducible, explainable evaluation system. By recording per-case outcomes alongside rubric/prompt/model/pipeline versions and traces, engineering teams can separate retrieval, generation, tool-flow, and scoring-infra failures and make evidence-based release decisions.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI — API Reference](https://docs.spring.io/spring-ai/reference/): `ChatClient`, `ChatModel`, `Document`, and application extension points.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): designing and executing tools in Spring AI flows.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing models, advisors, vector stores, and tools.
- [Micrometer — Documentation](https://docs.micrometer.io/): metrics, tracing, and observations in Java applications.
- [Spring AI — EvaluationResponse API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): representing pass, score, feedback, and metadata.
