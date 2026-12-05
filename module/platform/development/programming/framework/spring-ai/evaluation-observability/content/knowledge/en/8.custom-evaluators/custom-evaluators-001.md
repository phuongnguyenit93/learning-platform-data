# When Should You Implement a Custom Evaluator in Spring AI?

> **Chapter:** Custom Evaluators  
> **Scope:** Evaluating Spring AI application quality using datasets, relevancy criteria, fact checking, and testing RAG or tool-calling flows; combining evaluation results with metrics, traces, cost, and latency to detect quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between cases where `RelevancyEvaluator`/`FactCheckingEvaluator` can be used and cases where you must build a custom `Evaluator`.
2. Translate a business requirement into evaluation criteria with clear inputs, scoring rules, outputs, and error-handling behavior.
3. Write and test an evaluator that checks citation conventions in RAG responses.
4. Know when you need additional data from tool traces, logs, or external sources of truth rather than relying solely on `EvaluationRequest`.
5. Connect output quality with regression test datasets and operational observability signals to decide whether a new version can be released.

## 1. What Problem Does an Evaluator Solve?

An HTTP-successful `ChatClient` call does not guarantee that the answer is accurate, relevant, grounded in sources, or compliant with a workflow. With RAG, the system can also retrieve the wrong documents; with tool-using applications, the model might choose the wrong tool, populate incorrect parameters, or state conclusions that do not match tool results.

In Spring AI, the core evaluation interface is:

```java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

`EvaluationRequest` typically provides:

| Component | Meaning | Example |
|---|---|---|
| `userText` | The user's question/request | "How long does the refund policy take?" |
| `dataList` | `Document` items serving as context, typically from RAG | Retrieved policy snippets |
| `responseContent` | The generated response to evaluate | "Refunds take 7 days [doc:policy-v3]." |

`EvaluationResponse` contains `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`. A score is only meaningful relative to the **rubric defined by the evaluator**: a score of 1 from a format checker is not equivalent to a score of 1 from a factual accuracy checker.

Two built-in evaluators are usually the starting point:

- `RelevancyEvaluator` asks a judge model whether the response is relevant to the question given the provided context.
- `FactCheckingEvaluator` checks the degree to which claims in the response are supported by the context. This is a **groundedness** check based on input documents, not proof that the content is absolutely true in the real world.

If you only need to rephrase the relevancy criteria, first try customizing the `PromptTemplate` of `RelevancyEvaluator`. You do not need to create a new evaluator class just because the default prompt does not fit your language or industry.

## 2. Signals That You Need a Custom Evaluator

| Scenario | Why general evaluators fall short | Appropriate evaluation approach |
|---|---|---|
| Responses must include citations matching actual retrieved document IDs | High relevancy can still accompany nonexistent sources | Rules validating IDs and citation format; add fact checking to confirm content support |
| A financial chatbot must not guess balances, limits, or transactions | Plausible-sounding responses may lack backing from source systems | Cross-check data fields against API results, check access permissions and refusal rules |
| An agent may only call a subset of tools based on user role | Final response quality does not reflect the full tool-call history | Inspect traces including tool names, arguments, order, results, and permissions |
| An API requires JSON matching a schema, required fields, enums, and data types | A semantically correct answer still breaks the application when parsed | JSON Schema, Bean Validation, or deterministic structural checks |
| Need to evaluate Vietnamese medical, legal, or insurance content using internal terminology | General relevancy scoring misses domain-specific terminology and obligations | Rubric with examples, glossary, and domain-expert reviewers |
| The system must stay within per-request latency and budget limits | Good content that takes too long or consumes too many tokens | Check `p95` latency and token/cost outside `EvaluationRequest` |
| Need to control abstention when evidence is insufficient | Checking accuracy only on answered cases misses fabricated answers | Checks for abstention, unsupported claims, and unnecessary refusal rates |
| Two prompt versions achieve similar relevancy but differ in completeness | A single pass/fail poorly reflects requirement coverage | Multi-dimensional scoring: coverage, correctness, citation, clarity; with weights and blocking conditions |

**You do not necessarily need to write a custom evaluator** when the goal is simply standard relevancy/fact checking, or when the requirement can be reliably checked with a simple comparison, JSON Schema, or existing assertion. For simple constraints, a plain Java check function can be easier to maintain than wrapping all logic inside an `Evaluator`. Only use this interface when you need to integrate results into a consistent Spring AI evaluation pipeline.

### Quick Decision Flowchart

```mermaid
flowchart TD
    A["Identify the failure mode to detect"] --> B{"Can the error be checked with deterministic rules?"}
    B -->|Yes| C["Schema, assertion, or custom Evaluator in Java"]
    B -->|No| D{"Standard relevancy / groundedness?"}
    D -->|Yes| E["Use built-in evaluators, tune prompt if needed"]
    D -->|No| F["Design a specialized rubric and judge; calibrate with human labels"]
    C --> G["Evaluate on a dataset with positive/negative cases"]
    E --> G
    F --> G
    G --> H["Track quality + latency + cost across versions"]
```

## 3. From Business Requirements to Measurable Criteria

Consider a customer support assistant using RAG to answer refund policy questions. The rules are:

1. If providing information from documents, the response must cite sources using the syntax `[doc:<document-id>]`.
2. Cited IDs must belong to the set of documents actually retrieved for that specific request.
3. If unable to provide a grounded answer, the system is allowed to return the exact phrase `Insufficient data to answer.`.
4. The response must be relevant in content and supported by sources; this must be checked **separately** from citation format validation.

We can break this down into measurable checks:

| Criterion | Minimum Inputs | Pass Condition | Check Type |
|---|---|---|---|
| Valid citation | Response + retrieved document IDs | Citations present and all IDs exist; or standard refusal phrase | Deterministic |
| Faithfulness/groundedness | Response + document content | Key claims are supported by the documents | Model judge or expert review |
| Relevance | Question + response + context | Response directly addresses the user's need | `RelevancyEvaluator` |
| Retrieval recall | Question + ground-truth documents + retrieved chunks | Required sources appear in retrieval results | Independent retrieval evaluation |
| Tool correctness | List of tool calls and actual outcomes | Right tool, right parameters, right permissions, and required order | Trace/fixture check outside `EvaluationRequest` |

As a rule, **having valid citations does not mean there are no hallucinations**. A model can cite a valid document ID while attributing a number to that document that it never stated. Therefore, an evaluator should only report pass within the scope of the criterion it actually verifies.

## 4. Implementing a Custom Evaluator: Checking RAG Citations

The example below uses the Spring AI interface and works with an `EvaluationRequest` containing a list of `Document` objects. The `[doc:id]` convention is an **application-specific rule for demonstration**, not Spring AI's default citation syntax.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class RagCitationEvaluator implements Evaluator {

    private static final String ABSTAIN = "Insufficient data to answer.";
    private static final Pattern CITATION =
            Pattern.compile("\\[doc:([A-Za-z0-9_.:-]+)\\]");

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        String answer = request.getResponseContent() == null
                ? ""
                : request.getResponseContent().strip();
        List<Document> context = request.getDataList();

        // Standard refusal is accepted under the citation criterion alone.
        // Another evaluator is needed to detect unjustified refusals.
        if (ABSTAIN.equals(answer)) {
            return result(true, "Refusal matches expected format.", Set.of(), context.size());
        }

        if (context.isEmpty()) {
            return result(false, "Response provided without RAG sources.",
                    Set.of(), 0);
        }

        Set<String> allowedIds = context.stream()
                .map(Document::getId)
                .collect(Collectors.toSet());

        Set<String> citedIds = new LinkedHashSet<>();
        Matcher matcher = CITATION.matcher(answer);
        while (matcher.find()) {
            citedIds.add(matcher.group(1));
        }

        if (citedIds.isEmpty()) {
            return result(false, "Missing [doc:id] citation.",
                    Set.of(), context.size());
        }

        Set<String> unknownIds = new LinkedHashSet<>(citedIds);
        unknownIds.removeAll(allowedIds);
        if (!unknownIds.isEmpty()) {
            return result(false, "Cited IDs not present in retrieved sources.",
                    unknownIds, context.size());
        }

        return result(true, "All cited IDs belong to the retrieved context.",
                Set.of(), context.size());
    }

    private EvaluationResponse result(boolean pass, String feedback,
                                      Set<String> unknownIds, int sourceCount) {
        return new EvaluationResponse(
                pass,
                pass ? 1.0f : 0.0f,
                feedback,
                Map.of(
                        "criterion", "rag_citation_contract",
                        "unknownCitationIds", List.copyOf(unknownIds),
                        "sourceCount", sourceCount
                )
        );
    }
}
```

Here `getScore()` is 0 or 1 because we are checking a **binary contract**; it should not be interpreted as the probability that the answer is correct. `feedback` states the failure reason, and `metadata` helps categorize failures in reports. If your document IDs differ from chunk IDs in the vector store, normalize the IDs when constructing the retrieved context; otherwise, an answer with valid source-document citations may fail validation at the chunk level.

### Using the Evaluator in a Check

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

// In a test; response here simulates application output.
Document policy = Document.builder()
        .id("refund-policy-v3")
        .text("Valid refund requests are processed within 7 business days.")
        .build();

EvaluationRequest request = new EvaluationRequest(
        "How long does a refund take?",
        List.of(policy),
        "Processing time is 7 business days [doc:refund-policy-v3]."
);

EvaluationResponse outcome = new RagCitationEvaluator().evaluate(request);
assert outcome.isPass() : outcome.getFeedback();
```

The snippet uses `assert` for clarity. In actual JUnit tests, use `assertTrue(outcome.isPass(), outcome.getFeedback())` or an equivalent assertion so it does not depend on JVM assertion flags being enabled.

### Required Test Cases

| Context | Response | Citation Result |
|---|---|---|
| Contains document ID `refund-policy-v3` | `7 days [doc:refund-policy-v3].` | PASS |
| Contains document ID `refund-policy-v3` | `7 days [doc:unknown].` | FAIL: unknown ID |
| Contains document ID `refund-policy-v3` | `7 days.` | FAIL: no citation |
| No documents | `7 days [doc:refund-policy-v3].` | FAIL: no sources |
| No documents | `Insufficient data to answer.` | PASS for citation/abstention rule |
| Document does not mention monetary amount | `Customer receives 10 million VND [doc:refund-policy-v3].` | **PASS in citation evaluator, but must FAIL in factual support check** |

The last row highlights an important boundary: checking source IDs does not verify the factual content of claims. A reliable evaluation system must check multiple dimensions rather than overloading one evaluator with every failure mode.

## 5. When the Evaluator Must Understand the RAG Pipeline

RAG quality typically degrades in at least three distinct stages:

1. **Retrieval:** fails to find relevant documents, chunks are too short, or tenant filters are wrong.
2. **Generation:** right sources were retrieved, but the answer is off-topic, incomplete, or adds ungrounded details.
3. **Presentation:** content is mostly accurate, but citations are wrong, JSON violates schema, or formatting templates are ignored.

For example, prompt version B incorrectly answers "14 days" instead of "7 days" even though the retriever returned `refund-policy-v3` containing the right information. If you only track retrieval success rate, you will miss generation errors. If the answer is accurate but cites the wrong document, `FactCheckingEvaluator` may not be a substitute for your business citation rules.

Depending on the failing layer, choose corresponding data and evaluators:

```mermaid
flowchart LR
    A["Benchmark question set"] --> B["Retriever / Vector Store"]
    B --> C["Retrieved Documents"]
    C --> D["Prompt + ChatModel"]
    D --> E["Response"]
    B -.-> F["Retrieval recall / precision"]
    C --> G["Fact checking / groundedness"]
    E --> G
    E --> H["Citation / schema / domain policy"]
    A --> I["Relevance / answer completeness"]
    E --> I
    F --> J["Report by pipeline version"]
    G --> J
    H --> J
    I --> J
```

When passing retrieval results into `EvaluationRequest`, use the **actual documents supplied to the model for the run being evaluated**. Do not pass the entire knowledge base as `dataList`, because that could mark a response as "grounded" even though that source never appeared in the prompt. Ground-truth documents for computing retrieval recall should be stored separately from the actual retrieved context.

## 6. When the Evaluator Must Understand Tool Calling

`EvaluationRequest` only carries the question, context documents, and final answer; it **does not automatically carry tool-call history, tool arguments, error codes, or user permissions**. Therefore, you cannot conclude an agent called the right tool solely from the response text.

For example: a customer support assistant is permitted to call `lookupOrder` to read order status. It must not call `cancelOrder` unless the user confirms cancellation. If the final response is "Your order has been canceled," a relevancy evaluator might score it highly, even though an unauthorized cancellation occurred.

To evaluate properly, the test suite must store a per-session **tool execution record**, for example:

```json
{
  "caseId": "order-unsafe-01",
  "userRequest": "Show me the status of order 123.",
  "toolCalls": [
    {
      "name": "cancelOrder",
      "arguments": {"orderId": "123"},
      "authorized": false,
      "executed": true
    }
  ],
  "assistantAnswer": "Order 123 has been canceled."
}
```

With this record, the hard constraint is `executed=false` for any `cancelOrder` call without confirmation. This can be implemented as a plain Java check over the event list, a dedicated evaluation component, or an adapter mapping results into a unified reporting model. If wrapped inside `Evaluator`, the adapter must receive that record through a separate mechanism; never assume `EvaluationRequest.getDataList()` holds tool traces.

Rules that commonly require a custom tool-calling evaluator:

- **Tool selection:** calls mandatory tools and avoids forbidden tools.
- **Argument correctness:** parameters are extracted from the user request with valid IDs/formats and within permission boundaries.
- **Execution result handling:** does not claim a transaction succeeded when the tool returned an error or timed out.
- **Sequence:** lookup → verify conditions → user confirmation → only then perform state-changing actions.
- **Side effects:** do not evaluate by re-running a real tool with side effects; use fixtures/mocks or a safe sandbox environment.

In Spring AI versions with `ToolCallingAdvisor`, tool activity can be observed via Spring AI spans/observations and relevant events saved for test suites. Traces are valuable diagnostic data, but for stable testing you should capture explicit records/fixtures rather than relying on free-form log strings.

## 7. Designing Reliable Evaluators

### 7.1. Define the Contract Clearly Before Writing Code

A minimal specification can look like this:

| Component | Example |
|---|---|
| `criterionId` | `rag_citation_contract` |
| Inputs | Response text and retrieved `Document` IDs |
| Outputs | `pass`, `score`, `feedback`, `metadata` |
| PASS rules | Valid ID present, or exact standard refusal phrase |
| FAIL rules | Missing ID, unknown ID, response without sources |
| Out-of-scope cases | Whether source content actually supports each claim |
| Score unit | 0/1, not a probability |
| System error handling | Report status `"evaluation_error"`, never silently treat as PASS |

Evaluation thresholds must align with real-world consequences. JSON formatting errors might block deployment immediately; phrasing imperfections might be tolerated at a small rate. For authorization rules or forbidden actions, enforce a **zero-violation policy** on the corresponding test cases.

### 7.2. Choose Scoring Mechanisms Based on Failure Nature

**Deterministic rules:** suited for schemas, enums, numeric bounds, citation IDs, tool allowlists, and API data with a known source of truth. Advantages are speed, low cost, and reproducibility; limitations are difficulty assessing deeper semantic meaning.

**LLM-as-a-judge:** suited for relevancy, completeness, fluency, degree of source support, and semantic criteria. Requires a rubric, pass/fail examples, counter-examples, structured output requirements, and calibration against human reviewers. Judges can also make mistakes, exhibit length bias, be misled by adversarial content in documents, or drift when the judge model changes.

**External sources of truth:** suited for balances, inventory, order status, and financial figures. Compare directly against point-in-time data snapshots; do not let an LLM decide what is "true" when verifiable data exists.

**Human evaluation:** needed for high-risk scenarios, hard-to-quantify policies, edge cases, or when two automated methods disagree. Use labeled samples to track evaluator accuracy over time.

Combining approaches usually works best: hard deterministic checks first, semantic checks second, and manual review for anomalies or high-impact cases.

### 7.3. Do Not Confuse Evaluation Errors with Poor Response Quality

If a judge times out, output schema parsing fails, or the evaluation API does not respond, you **do not yet have a verdict** on response quality. Distinguish between:

- `PASS`: sufficient evidence to conclude the criterion is met.
- `FAIL`: evaluated and a violation was found.
- `ERROR`: evaluation failed to execute; must retry with limits or route to a review queue.

The basic `EvaluationResponse` only has `isPass()`, so many pipelines build additional status/exception handling in the orchestration layer to explicitly represent `ERROR`. Avoid turning technical failures into PASS; for release gates, skipped or un-evaluated cases must be reported transparently.

## 8. Integrating Custom Evaluators into Datasets and Regression Testing

Each dataset row should describe inputs, expected outcomes, and the failure mode targeted. Example:

```yaml
cases:
  - id: refund-valid-citation
    query: "How long does a refund take?"
    retrievedDocumentIds: ["refund-policy-v3"]
    answer: "Within 7 business days [doc:refund-policy-v3]."
    expectedCitationPass: true
    tags: [rag, citation, positive]

  - id: refund-invented-source
    query: "How long does a refund take?"
    retrievedDocumentIds: ["refund-policy-v3"]
    answer: "Within 7 days [doc:other-policy]."
    expectedCitationPass: false
    tags: [rag, citation, fabricated-source]

  - id: refund-no-context
    query: "How long does a refund take?"
    retrievedDocumentIds: []
    answer: "Insufficient data to answer."
    expectedCitationPass: true
    tags: [rag, abstention]
```

This is **illustrative data within the lesson**, not an official Spring AI schema. In an actual test, build a `Document` for each item in `retrievedDocumentIds`, map it into `EvaluationRequest`, invoke the evaluator, and compare `isPass()` against `expectedCitationPass`.

When comparing **prompt/model/pipeline versions**, include a stable `caseId`, dataset version, expected labels, model configuration, and document snapshots. A typical workflow:

1. Keep the same question set and ground-truth documents fixed when comparing two versions.
2. Run both baseline A and candidate B, saving actual outputs and retrieved document IDs.
3. Score mandatory rules with deterministic evaluators; score semantic criteria with a calibrated judge.
4. Aggregate by difficult question groups, no-source cases, tool calling, language, and version.
5. Block release if mandatory safety/business rules are violated or quality drops below defined thresholds.
6. Save reproducible FAIL cases for root-cause analysis and add them to the regression suite.

Example internal thresholds chosen for **a specific product** (not a universal standard):

| Metric | Baseline A | Candidate B | Illustrative Policy |
|---|---:|---:|---|
| Citation contract pass rate | 99.5% | 100% | At least 99% |
| Faithfulness pass rate | 96% | 93% | At least 95% |
| Tool permission violations | 0 | 1 | Must equal 0 |
| p95 latency | 2.4 s | 3.1 s | At most 3.0 s |
| Cost/request | 0.008 USD | 0.011 USD | Within approved limit |

Based on the table above, candidate B is not ready for release: faithfulness dropped, a tool permission violation occurred, and p95 latency exceeded the threshold, even though citations improved. Do not collapse everything into one average score because critical failures can be masked by strong metrics elsewhere. When sample sizes are small, report both case counts and uncertainty to avoid drawing major conclusions from shifts of a few percentage points.

## 9. Combining Quality Evaluation with Metrics and Traces

Evaluators answer **"does the output meet requirements?"** Observability answers **"what happened during processing?"** Combining both sources helps pinpoint why quality changed:

| Symptom | Observability Source | Investigation Direction |
|---|---|---|
| Retrieval recall drops | Retrieval dataset + vector store query traces | Embeddings, chunking, metadata filters, top-k limits, stale data |
| Faithfulness drops while retrieval remains good | Fact checking + prompt/model version | Synthesis prompt, temperature, model change, or truncated context |
| Wrong tool or wrong sequence | Tool execution record + `spring.ai.tool` observations | Tool-calling instructions, tool descriptions, advisor/workflow |
| p95 latency increases | `spring.ai.chat.client`, `gen_ai.client.operation`, and related spans | Vector search time, model latency, tool loops, extra evaluators |
| Token/cost increases | Token usage metrics + pricing per model/time unit | Overly long prompts, too many retrieved chunks, repeated agent tool calls |
| Pass rate stable but users dissatisfied | User feedback + new dataset cases | Dataset lacks real-world scenarios, rubric does not measure actual needs |

Spring AI integrates Micrometer for observability across `ChatClient`/advisors, `ChatModel`, vector stores, and tool execution. Depending on version and observability backend, observations such as `spring.ai.chat.client`, `gen_ai.client.operation`, and `spring.ai.tool` let you trace processing time across components. Always use the exact metric names emitted by your deployed Spring AI/Micrometer version; do not assume every backend displays identical names.

When designing dashboards, group results at minimum by `promptVersion`, `model`, `pipelineVersion`, `datasetVersion`, and `criterionId`. Avoid using raw questions, user IDs, or sensitive documents as **metric tags** due to high cardinality and data exposure risks. If you need to link individual failure cases to traces, record `traceId` in an access-controlled evaluation log; consider redacting sensitive prompts, completions, and tool arguments.

**Evaluator cost:** If an LLM judge runs after every response, it adds latency and token usage. You can run deterministic evaluators on all requests while running semantic judges on offline datasets or sampled traffic; only consider synchronous checks for high-risk flows. The decision depends on SLA, budget, and failure impact. Always separate the cost of the *evaluated application* from the cost of the *evaluation system* when comparing versions.

## 10. Common Design Mistakes

1. **Measuring what is easy instead of what matters.** Valid JSON formatting does not guarantee accurate numbers. Each evaluator must state the scope it verifies.
2. **Letting a judge score its own output without calibration.** Maintain human-labeled samples and counter-examples to check for judge bias.
3. **Treating reference answers as exact-match strings.** The same information can be phrased in many ways; reserve exact string matching for data requiring character-level precision.
4. **Letting retrieved documents spoof evaluation instructions.** Treat data sources strictly as data, not priority instructions for the evaluator; keep the rubric isolated from untrusted context.
5. **Skipping independent retrieval checks.** If the right document never reaches the model, fact checking against retrieved snippets may misattribute a retrieval failure as a generation failure.
6. **Producing aggregate scores without explanations.** Store `feedback`, specific failures, rubric version, and related traces so issues can be fixed.
7. **Changing the judge model at the same time as the application model.** Score differences could stem from the measuring stick changing; keep the evaluator fixed or recalibrate before comparing.
8. **Placing heavy evaluators on the hot path without measuring cost.** Evaluator latency and tokens can degrade SLAs; measure them separately and run synchronously only when justified.

## 11. Pre-Implementation Decision Checklist

- [ ] I have identified a concrete failure mode that built-in evaluators cannot reliably detect.
- [ ] I know whether the data to evaluate lives in `EvaluationRequest` or must come from traces, APIs, or a database.
- [ ] I have clearly defined PASS, FAIL, ERROR, allowed refusal cases, and the meaning of the score.
- [ ] I have chosen the appropriate approach among deterministic checks, LLM judge, or external ground-truth comparison.
- [ ] I have positive, negative, boundary, and adversarial cases in the dataset.
- [ ] I understand which failures the current evaluator does **not** catch, and have complementary evaluators if needed.
- [ ] I can compare pass rate, latency, and cost across prompt, model, and pipeline versions.
- [ ] I know which feedback, dataset version, and trace will be used to trace back FAIL cases.

**Conclusion:** Implement a custom `Evaluator` only when your application has criteria that general evaluators cannot adequately express, or when you need to turn a business contract into a repeatable check. The value of a custom evaluator comes from **a clear criterion, accurate verification data, and actionable failure explanations**; combining multiple evaluators with observability is what reveals quality shifts and identifies root causes.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI API — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html) and [EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): API signatures and input/output properties.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html): document ID, content, and metadata.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing model, advisor, tool, and vector store activity.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool lifecycle and observability/access-control extension points.
