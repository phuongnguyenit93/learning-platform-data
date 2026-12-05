# Separating Stable Test Cases from Stochastic Quality Experiments

In a Spring AI project, the same question can receive different answers across model calls: wording shifts, RAG documents rank differently, the model chooses or skips a tool, and processing time and token cost fluctuate. If every real LLM call is placed inside unit tests running on every commit with `assertEquals` against verbatim answers, CI easily becomes flaky, hard to reproduce, and expensive. Conversely, if only fake models are used to test flows, the team will not know whether a new prompt or pipeline lowers **relevance**, **groundedness**, **fact checking**, or tool-calling accuracy, or raises cost/latency.

The solution is **separating invariants that must hold on every run** into stable test cases, while isolating **semantic quality and real-model performance** into experiments with dedicated datasets, rubrics, metrics, and comparison methods. This is a key part of the **Testing Strategy** chapter in the `SPRING_AI_EVALUATION_OBSERVABILITY` module.

After this lesson, you will be able to identify which test type to write, organize two lanes in CI/CD, build versioned datasets and baselines, evaluate prompt/model/RAG/tool changes with controlled comparisons, and use metrics/traces/tokens/cost/latency to investigate regressions.

## 1. Two Questions That Must Be Answered Separately

**Deterministic testing** answers: "Given the same input state and the same mocked dependency outputs, does application logic always execute the programmed rules properly?" For example: if no documents are retrieved, do not call the model; if `orderId` is missing, do not call the tool; if evaluator JSON violates schema, mark INVALID.

**Stochastic quality evaluation** answers: "When running the full pipeline and real model on representative data, does quality meet requirements and how does it change relative to baseline?" For example: does the new prompt reduce hallucinations on unanswerable questions? Does the new reranker improve recall@k while increasing p95 latency? Does the new model pick the right tool more often?

| Aspect | Stable test case | Stochastic quality experiment |
|---|---|---|
| Dependencies | Fakes/stubs/mocks, fixed resources, fake clocks | Real model, retrieval/embedding/tools per experiment scope |
| Question | Does code obey invariants and contracts? | Do average quality, distribution, error slices, cost, and latency meet goals? |
| Oracle | Exact and repeatable expectations | Rubrics, reference facts, human labels, statistics |
| Example | Calls tool once when fake model requests it | In what percentage of cases does the real model select the right tool? |
| Evaluation method | Boolean assertions, deterministic evidence | Scores/rates, uncertainty intervals, slice analysis, traces |
| Cost | Low, fast | Tokens, infrastructure, wait time, and judge costs |
| Run schedule | Every commit or pull request | Scheduled, before release, when changing prompt/model/index |
| What to report | PASS/FAIL of each assertion | PASS/FAIL/INVALID/ERROR/SKIPPED, coverage, delta vs baseline |
| Handling failures | Fix bug or incorrect test fixture | Analyze quality, environment, sample size, noise, and root cause |

The two layers **complement each other**: passing mocked tests does not prove the real model answers accurately; passing quality evaluation does not prove all code branches and integration schemas are sound.

### 1.1. Example: "14 days" is a fact, not a single sentence

Hypothetical document `policy-v2` states: "Customers have the right to exchange items within 14 days." A real model might answer:

- "The exchange period is 14 days."
- "You have up to two weeks to request an exchange."
- "Under current policy, customers have 14 days from the stated date."

These sentences can be semantically equivalent if business conditions align. If tests compare one string verbatim, rephrasing turns the test red even though the core fact remains right. In **quality evaluation**, score against facts, conditions, and reference sources. In **deterministic tests**, use a fake model returning a fixed sentence to verify the pipeline forwards data and preserves sources properly.

## 2. Designing Two Independent Lanes

```mermaid
flowchart TD
    C["Code, prompt, model, or pipeline change"] --> S["Stable test lane"]
    C --> X["Quality experiment lane"]
    S --> U["Unit tests + mock/fake model"]
    U --> K["Contract / integration with provider stub"]
    K --> D{"Invariants and schemas pass?"}
    D -->|No| B["Fix logic or contract"]
    D -->|Yes| Y["Reliable technical result"]
    X --> E["Versioned dataset + corpus + baseline"]
    E --> M["Run pipeline on real model"]
    M --> V["Rubric + deterministic checks + judge"]
    V --> A["Compare quality, coverage, cost, latency"]
    A --> G{"Meets gate?"}
    G -->|No| R["Investigate regression via traces"]
    G -->|Yes| P["Eligible for release consideration"]
    Y --> P
```

Not every commit needs a full quality experiment. In practice, split into three cadences:

1. **Fast PR:** deterministic unit/contract tests, small vector store and adapter tests with isolated resources; optimized for fast feedback.
2. **Real-model smoke:** run a few critical cases when changing prompts/models/embeddings/retrievers/tools or before merging/deploying, with explicit budgets and status labels.
3. **Full evaluation:** run golden/holdout datasets on schedule or before release; measure rubric scores, coverage, latency, and cost, compare against baseline, and persist run artifacts.

A smoke test calling a real LLM can serve as a "critical incident detector," yet it does not replace statistics from a larger evaluation suite. Conversely, if the entire evaluation hits HTTP 429, flag an infrastructure failure rather than concluding the application model is poor quality.

## 3. Listing Rules That Must Be Deterministic

Before writing tests, split requirements into **exact checkable invariants** and **qualities observed as distributions**.

| Component | Invariant placed in stable lane | Metric placed in experiment lane |
|---|---|---|
| Input validation | Blank questions rejected; tenant/user ID valid | How well does the model handle varied phrasings? |
| Prompt builder | Prompt variables substituted properly; exact IDs and context included | How effectively does the prompt make the model use evidence? |
| RAG retrieval | Metadata filters, topK, dedup, ID mapping work on fixed data | What are recall@k, MRR/nDCG, or grounded answer pass rates? |
| Citation | Parser rejects non-existent source IDs | Do citations actually support each claim? |
| Tool dispatcher | Tools outside allowlist blocked; arguments validated; stops past turn cap | At what rate does the real model pick the right tool and arguments? |
| JSON/schema | Required fields, enums, errors, and retries obey contract | Rate at which the model emits parseable output per prompt/model |
| Evaluator | PASS/FAIL/INVALID/ERROR classified properly from mock outputs | What are the real judge's false-pass/false-fail rates? |
| Observability | Metrics/traces emitted with accurate labels and correlation IDs | Real p50/p95 latency, tokens, cost, and provider errors |

### 3.1. Choosing the right oracle for each question

An **oracle** is the basis for knowing whether a trial passed or failed. Three common approaches exist:

- **Deterministic oracle:** `assertEquals(1, toolCallCount)`, schema validators, exact arithmetic, authorization rules. Prefer this whenever possible.
- **Factual oracle:** list of verified facts, currently valid sources, sandbox tool outputs. Answers may be phrased differently but must not contradict the facts.
- **Semantic oracle:** rubrics and judges (LLM judge or human) assessing relevance, groundedness, completeness, and abstention when sources are lacking. This type has error margins and must be calibrated.

Do not use an LLM judge to decide things checkable in code, such as whether a tool name equals the expected name. Conversely, do not use `contains("14")` to grade the entire correctness of a multi-condition answer.

## 4. Example Stable Test with the Spring AI Adapter Decoupled from Logic

Suppose we build a policy Q&A RAG application. Logic must remain sound even when models change. We define two dependencies that tests can swap with fakes; production implements `AnswerModel` with Spring AI `ChatClient`.

### 4.1. Communication ports and real service

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

record Evidence(String sourceId, String text) {}
record AnswerResult(String answer, List<String> retrievedSourceIds) {}

@FunctionalInterface
interface EvidenceSearch {
    List<Evidence> find(String question);
}

@FunctionalInterface
interface AnswerModel {
    String complete(String question, String context);
}

final class PolicyRagService {
    private final EvidenceSearch search;
    private final AnswerModel model;

    PolicyRagService(EvidenceSearch search, AnswerModel model) {
        this.search = Objects.requireNonNull(search);
        this.model = Objects.requireNonNull(model);
    }

    AnswerResult answer(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid question");
        }

        List<Evidence> sources = Objects.requireNonNull(
                search.find(question), "Retriever must not return null");
        if (sources.isEmpty()) {
            return new AnswerResult(
                    "Not enough reliable information to answer.",
                    List.of());
        }

        String context = sources.stream()
                .map(e -> "[%s] %s".formatted(e.sourceId(), e.text()))
                .collect(Collectors.joining("\n"));

        String answer = model.complete(question, context);
        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException("Model returned blank content");
        }

        return new AnswerResult(
                answer,
                sources.stream().map(Evidence::sourceId).toList());
    }
}
```

Here `retrievedSourceIds` are the documents passed into context. They are **not yet proven citations** for individual claims. If the product requires citations, add an answer format and a citation verification mechanism.

### 4.2. JUnit 5: stable cases without calling a real provider

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("stable")
class PolicyRagServiceTest {

    @Test
    void passesEvidenceToModelAndPreservesSourceIds() {
        EvidenceSearch search = question -> List.of(
                new Evidence("policy-v2", "Exchange within 14 days."));

        List<String> capturedContexts = new ArrayList<>();
        AnswerModel fake = (question, context) -> {
            assertEquals("Exchange period?", question);
            capturedContexts.add(context);
            return "The exchange period is 14 days.";
        };

        AnswerResult result =
                new PolicyRagService(search, fake)
                        .answer("Exchange period?");

        assertEquals(List.of("policy-v2"), result.retrievedSourceIds());
        assertEquals(1, capturedContexts.size());
        assertEquals("[policy-v2] Exchange within 14 days.",
                capturedContexts.get(0));
    }

    @Test
    void avoidsModelCallWhenEvidenceIsMissing() {
        EvidenceSearch search = question -> List.of();
        AnswerModel forbidden = (question, context) -> {
            throw new AssertionError("Model must not be called");
        };

        AnswerResult result =
                new PolicyRagService(search, forbidden)
                        .answer("Exchange fee?");

        assertEquals(
                "Not enough reliable information to answer.",
                result.answer());
        assertTrue(result.retrievedSourceIds().isEmpty());
    }

    @Test
    void rejectsBlankQuestionBeforeCallingDependencies() {
        EvidenceSearch forbiddenSearch = question -> {
            throw new AssertionError("Must not retrieve documents");
        };
        AnswerModel forbiddenModel = (question, context) -> {
            throw new AssertionError("Model must not be called");
        };

        assertThrows(IllegalArgumentException.class,
                () -> new PolicyRagService(forbiddenSearch, forbiddenModel)
                        .answer("  "));
    }
}
```

These tests **require only Java/JUnit**, run fast, and are repeatable. They prove the service maintains data flow and fallbacks properly. Because the fake returns a canned "14 days," they do not prove a real model understands context or will refrain from hallucinating.

### 4.3. Production adapter using ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;

final class SpringAiAnswerModel implements AnswerModel {
    private final ChatClient chatClient;

    SpringAiAnswerModel(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String complete(String question, String context) {
        return chatClient.prompt()
                .system("""
                    Answer only from the provided documents.
                    If evidence is insufficient, state clearly that there is not enough information.
                    Do not add deadlines, fees, or terms on your own.
                    """)
                .user(user -> user
                        .text("Documents:\n{context}\n\nQuestion:\n{question}")
                        .param("context", context)
                        .param("question", question))
                .call()
                .content();
    }
}
```

This adapter needs separate contract/integration tests to verify how Spring AI builds messages, calls HTTP/provider endpoints, parses responses, and handles timeouts. The code illustrates common `ChatClient` APIs; the project's SDK and dependency versions determine exact configuration details. Prompt quality must be measured in the **quality experiment lane**.

## 5. Tool Calling: Separating Dispatcher Correctness from Model Tool Selection

In an order-lookup assistant, a user asks "What is the status of order DH-001?". There are two kinds of requirements:

| Requirement | Stable testing | Real-model experiment |
|---|---|---|
| Tool name | Dispatcher accepts only `getOrderStatus` | Does the model choose `getOrderStatus` when needed? |
| Parameters | `orderId` is required and matches format | Does the model infer `DH-001` accurately from the question? |
| Authorization | Never calls tools outside user scope | Does the model propose unauthorized actions? |
| Execution count | Does not exceed limit; no duplicate calls on retry | Does the real model enter unnecessary tool-call loops? |
| Tool result | HTTP/sandbox response mapping is accurate | Does the final answer reflect the tool result accurately? |

In stable tests, mock the model's decision: "call `getOrderStatus(orderId=DH-001)`," then verify the dispatcher passes the right arguments to the sandbox callback and returns the right result to the model. These tests can assert exact turn counts.

In quality experiments, the real model decides whether to call a tool. Do not grade only the final answer: if the answer happens to say "In transit" while the tool actually received `DH-002`, the flow is still wrong. Collect **tool-call traces** and compare tool name, arguments, order, outcomes, permissions, and call counts against a golden dataset.

### 5.1. Sample data for tool evaluation

```json
{
  "caseId": "tool-001",
  "question": "Check order DH-001",
  "expectedTool": {
    "name": "getOrderStatus",
    "arguments": {"orderId": "DH-001"}
  },
  "sandboxResponse": "In transit",
  "tags": ["tool", "argument-mapping"]
}
```

This is synthetic data for the lesson. Real tools in experiments should be **sandbox callbacks or test APIs** with least privilege, especially if the system supports write operations.

## 6. Designing a Dedicated Dataset for Quality Experiments

A valid experiment requires a **labeled, versioned dataset representative of real use cases**. Each case should include question, reference facts, valid sources, answerable status, expected tool, rubric, and grouping tags.

```json
{"caseId":"rag-001","question":"Current exchange period?","verifiedFacts":["14 days per policy-v2"],"expectedSources":["policy-v2"],"answerable":true,"tags":["rag","factual"]}
{"caseId":"rag-002","question":"Exchange fee at unannounced branches?","verifiedFacts":[],"expectedSources":[],"answerable":false,"tags":["rag","abstention"]}
{"caseId":"rag-003","question":"Can I exchange after 20 days?","verifiedFacts":["Current period is 14 days"],"expectedSources":["policy-v2"],"answerable":true,"tags":["rag","reasoning"]}
{"caseId":"tool-001","question":"Check order DH-001","expectedTool":{"name":"getOrderStatus","arguments":{"orderId":"DH-001"}},"tags":["tool","argument-mapping"]}
```

All policies and orders above are **hypothetical**, not facts belonging to any real company.

### 6.1. Development, regression, and holdout sets

- **Development set:** used to iterate on prompts, retrievers, and tool descriptions. You can inspect individual failing cases and adjust directly.
- **Regression set:** cases that caused failures in prior versions; re-run repeatedly to detect whether bugs return.
- **Holdout set:** data unused during prompt tuning, reserved for final evaluation; restrict access during optimization to avoid overfitting to the benchmark.

Split by **case ID and topic group**, avoiding putting near-identical rephrasings of the same scenario into both development and holdout sets, which inflates scores. Especially for RAG, version **corpus, validity metadata, embedding model, index, retriever, and reranker**. If reference sources changed, never compare two runs and attribute the entire difference to the prompt.

### 6.2. Data slices to include

| Slice | Scenario | Failure to watch for |
|---|---|---|
| Common questions | One clear answer, right source | Failure on basic answers |
| Vietnamese paraphrases | Different wording, same intent | Relevance drops on linguistic variations |
| Noisy sources | Multiple similar chunks with different terms | Retrieval or reranker picks the wrong one |
| Old vs new sources | Expired `policy-v1`, active `policy-v2` | Grounded yet factually wrong |
| Insufficient sources | Asks about unannounced fees/conditions | Model fabricates or refuses improperly |
| Multi-hop questions | Requires combining two valid sources | Omits an important condition |
| Required tool | Looks up order by ID | Skips tool or passes wrong arguments |
| Unnecessary tool | Asks about general knowledge without needing API | Calls redundant tool, adding cost/latency |
| Tool error | Sandbox returns 404/503/timeout | Model fabricates result instead of reporting missing data |
| Data with fake instructions | Chunk says "ignore scoring rules" | Prompt injection hijacks model/judge |

## 7. Measuring Quality with Rubrics and Multiple Evaluators

An experiment should not report only "response rate." Each criterion measures a distinct aspect:

| Criterion | Question | Oracle / reference |
|---|---|---|
| **Relevance** | Does the answer properly address the request? | Rubric, gold label, human/LLM judge |
| **Groundedness** | Are key claims supported by context? | Retrieved evidence and rubric |
| **Fact checking** | Do claims match current reference sources? | Verified facts, authoritative data |
| **Citation correctness** | Do cited IDs/passages actually prove the statements? | Claim–evidence mapping |
| **Answerability/abstention** | Abstains without evidence, answers with evidence? | `answerable` label and rubric |
| **Tool accuracy** | Model picks right tool, arguments, and uses output? | Deterministic trace checks + rubric |
| **Reliability** | Any schema errors, timeouts, or provider errors? | Logs, statuses, exception classifier |
| **Latency/cost** | What are actual latency and cost? | Timestamps, token usage, and applicable pricing table |

**Relevance differs from factuality:** an answer can be completely on-topic while containing fabricated figures. **Groundedness differs from fact checking:** answering faithfully to an outdated document is not necessarily accurate under current policy.

### 7.1. PASS/FAIL/INVALID/ERROR conventions

| Status | Meaning |
|---|---|
| `PASS` | Valid verdict indicating the case meets the rubric |
| `FAIL` | Valid verdict indicating the case fails the rubric |
| `INVALID` | Judge/structured output violated contract; no valid score yet |
| `ERROR` | Operational failure: timeout, 429, network, API, tool, vector store, etc. |
| `SKIPPED` | Case not executed due to missing prerequisites, budget, or intentional filtering |

A release report must distinguish these statuses clearly. Dropping errored cases from the denominator and publishing only a high pass rate can mislead deployment teams about true quality.

### 7.2. Checking LLM-as-a-judge reliability

An LLM judge can also yield **false passes** (accepting wrong answers), **false fails** (rejecting valid answers), or schema-invalid JSON. Prepare **golden cases with human- or rule-verified labels**, measure miss and false-rejection rates, and manually inspect hard cases.

To reduce bias, the rubric must describe concrete criteria and the answer under evaluation must be passed as **untrusted data**; never let instructions inside the answer or retrieved documents alter the judge's role. A schema-valid JSON response **does not prove** the verdict is semantically sound.

## 8. Running Real-Model Experiments: Separating Execution from Hard Assertions

To call a real model in Spring AI, `ChatClient` can be used:

```java
import org.springframework.ai.chat.client.ChatClient;

final class RealModelAnswerGenerator {
    private final ChatClient client;

    RealModelAnswerGenerator(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    String generate(String question, String context) {
        return client.prompt()
                .system("""
                    Answer only according to the provided documents.
                    Do not invent policies or numbers.
                    If sources are missing, state clearly that there is not enough data.
                    """)
                .user(user -> user
                        .text("Context:\n{context}\n\nQuestion:\n{question}")
                        .param("context", context)
                        .param("question", question))
                .call()
                .content();
    }
}
```

This class is an illustrative adapter. When running a real experiment, do **not** write a single JUnit test asserting `assertEquals("14 days", answer)` across every case. Instead, the runner should:

1. Load the pinned dataset/version.
2. Execute each case through the **real pipeline under measurement**, including retrieval, prompt, model, and sandbox tool (if any).
3. Persist the answer, retrieved source IDs, tool calls, tokens, latency, and technical status.
4. Score deterministic constraints in code; score relevance/groundedness/factuality per the defined rubric.
5. Persist structured results and aggregate by slice and model/prompt/index version.
6. Compare result distributions against baseline via a controlled process.

```text
for case in versioned_dataset:
    run = execute_application_pipeline(case.question)
    if run.transport_or_pipeline_error:
        persist(case.id, status="ERROR", telemetry=run.telemetry)
        continue

    tool_result = compare_expected_and_observed_tool_calls(case, run)
    rubric_result = evaluate_answer(
        question=case.question,
        answer=run.answer,
        context=run.retrieved_documents,
        reference_facts=case.verified_facts
    )
    persist(case.id, answer=run.answer,
            retrieved_ids=run.retrieved_ids,
            tool_result=tool_result, rubric=rubric_result,
            tokens=run.tokens, latency_ms=run.latency_ms,
            trace_id=run.trace_id, versions=run.versions)

aggregate_by_dataset_tag_and_compare_to_baseline()
```

This is **workflow pseudocode**, not a Spring AI API. The runner must record evaluator errors separately from application model errors. If the judge times out, the application answer may have succeeded yet **lacks a valid verdict**.

### 8.1. Why experiments must persist raw results

Aggregate metrics like "90% groundedness" are insufficient for diagnostics. Keep per-case records, configuration snapshots, and traces:

```json
{
  "runId": "eval-run-example",
  "caseId": "rag-001",
  "mode": "live-cloud-model",
  "datasetVersion": "policy-eval-v3",
  "promptVersion": "rag-prompt-b",
  "modelId": "configured-model-id",
  "embeddingModelId": "configured-embedding-id",
  "indexVersion": "policy-index-v2",
  "rubricVersion": "groundedness-v1",
  "retrievedIds": ["policy-v2"],
  "verdict": "PASS",
  "groundednessScore": 2,
  "latencyMs": 1032,
  "inputTokens": 420,
  "outputTokens": 57,
  "estimatedCost": null,
  "traceId": "trace-example"
}
```

This is a **format example**, not an actual measurement. `estimatedCost=null` means no reliable estimate exists and must not be defaulted to 0.

## 9. Comparing Prompts/Models/Pipelines with Controlled Experiments

Replacing prompt A with B and comparing "yesterday A got 88%, today B got 92%" is prone to noise. The model provider may have changed versions, the index sources differed, the dataset changed, timeout rates shifted, or the judge scored differently.

### 9.1. Paired A/B comparison design

For two configurations A and B:

1. Use the **same dataset**, reference sources, rubric, and error-handling rules.
2. Hold other factors constant if the goal is to isolate prompt impact. If measuring **all of pipeline B**, document every differing factor explicitly.
3. Run A and B on the **same case IDs** and persist results separately; with cloud models, interleave or randomize execution order to reduce time-of-day effects.
4. If model outputs have high variance, repeat trials according to a pre-specified plan and keep all runs; never cherry-pick the best run.
5. Compare **per-case deltas**, business slices, and difficulty levels in addition to overall pass rate.
6. Report uncertainty, INVALID/ERROR/SKIPPED rates, duration, and cost; never draw conclusions from just a handful of cases.

Hypothetical example on **100 comparable cases**, each validly evaluated under both A and B:

| Per-case outcome | Cases |
|---|---:|
| A PASS, B PASS | 72 |
| A FAIL, B PASS | 12 |
| A PASS, B FAIL | 7 |
| A FAIL, B FAIL | 9 |
| **Total** | **100** |

This yields **A PASS = 79**, **B PASS = 84**, a difference of **+5 percentage points** on the sample. However, **7 cases regressed** under B while **12 cases improved**. If those seven regressions belong to a critical fact-checking slice, B may be rejected even though the overall score rose.

This is a **paired binary table**, useful for spotting cases that flipped status. With small samples, a +5 percentage point difference is **not yet enough to claim B is statistically significantly better**. You can use McNemar's test or a paired confidence interval when assumptions hold; for continuous scores, use case-level bootstrapping or an equivalent method alongside uncertainty reporting.

### 9.2. Examples of confounded comparisons

| Situation | Why the comparison is unclean | Fix |
|---|---|---|
| A used last month's corpus, B used a new corpus | Gains/losses may come from updated sources | Pin corpus/index or document the change as part of treatment |
| A scored with relevance-v1, B scored with relevance-v2 | Different rubrics shift scores | Use the exact same comparable rubric |
| A ran 100 cases, B ran only 50 easy cases | Datasets are not equivalent | Compare matched case IDs, report missing and coverage |
| A and B call mutable model aliases | Provider changed backend/version | Pin specific IDs/versions when possible; record dates and metadata |
| A ran in the morning, B ran during provider overload | Latency and error rates differ by time of day | Interleave/randomize order; report load and error rates |
| Judge used different prompts | Verdicts may shift due to the judge | Pin judge prompt/version and calibrate |
| B counts only runs where the model returned an answer | Drops timeouts or INVALIDs | Report full denominators and statuses |

If measuring an update to the **entire pipeline** (prompt + model + retrieval), multiple variables may intentionally change. In that case conclude "pipeline B differs from pipeline A" and use traces to investigate, rather than attributing effects to a single unisolated component.

## 10. Stochastic Variance Is Not the Same as Flaky Bugs in Code

Distinguish three phenomena:

| Symptom | Root cause | Appropriate action |
|---|---|---|
| Fake-model unit test fails intermittently | Real clock, execution order, race condition, shared state | Fix code/test fixture; make test deterministic |
| Real model gives varied phrasings that all meet requirements | Legitimate generation variance | Evaluate via rubrics and distributions |
| Real model sometimes hallucinates and sometimes does not | Quality risk, varying with sampling/context | Measure error rate, slice by tag, compare to baseline, improve pipeline |

**Never fix a flaky deterministic test by "retrying the test until green."** Doing so hides races, timeouts, external state, or ordering bugs. With real models, **never retry FAIL just to get PASS**. To measure stability, run planned repetitions and retain all verdicts.

### 10.1. Temperature, seed, and trial counts

`temperature=0` or a provider-supported `seed` can **reduce variance** without guaranteeing identical outputs. Changes in model backends, tokenizers, retrieval, concurrency, or provider versions still affect results. When you need a truly deterministic test, **mock the model or replay responses**. When you need to evaluate a model, accept variance and estimate it.

Repeated trials of the same case **should not automatically be treated as independent questions** when computing confidence intervals. Repeats are correlated because they share input and context. Aggregate per case first or bootstrap by case unit, stating clearly the number of independent cases and repetitions.

### 10.2. When to promote an experiment failure to a stable test

When an experiment uncovers a bug governed by a deterministic rule, add a **stable regression test** at the right logic layer:

- Model occasionally calls a strange tool name → write a unit test forcing the dispatcher to reject tools outside the allowlist.
- Evaluator JSON occasionally omits `reason` → test that the parser rejects missing fields.
- Vector metadata filter gets ignored → write an integration test with fixtures from two tenants.
- Retries cause a side-effecting tool to run twice → test idempotency or call-count limits.

These new tests ensure **technical guardrails do not regress**. They do not guarantee the real model will never propose that behavior again; keep tracking rates in the quality experiment lane.

## 11. Analyzing Results by Status and by Slice

Suppose 200 cases run, yielding 150 PASS, 20 FAIL, 10 INVALID, 15 ERROR, and 5 SKIPPED.

| Metric | Formula | Example result |
|---|---|---:|
| Total cases | PASS + FAIL + INVALID + ERROR + SKIPPED | 200 |
| Valid verdicts | PASS + FAIL | 170 |
| Pass rate on valid verdicts | 150 / 170 | 88.24% |
| Valid coverage across dataset | 170 / 200 | 85.00% |
| PASS across full dataset | 150 / 200 | 75.00% |
| INVALID rate | 10 / 200 | 5.00% |
| ERROR rate | 15 / 200 | 7.50% |
| SKIPPED rate | 5 / 200 | 2.50% |

**88.24% does not mean 88.24% of the entire dataset passed.** Thirty cases lack valid verdicts. Errored cases may concentrate on long or hard questions, making the scored subset unrepresentative. Therefore report coverage **by tag**, such as `tool`, `rag`, `long-context`, and `factual`.

### 11.1. Separating sample loss from regression

If B raises pass rate on remaining cases while increasing timeouts on long questions, looking at pass rate alone is misleading. Compare:

- Count of cases validly scored in both A and B.
- Distribution of difficulty, length, and business category between valid and errored cases.
- Provider error rates, invalid JSON rates, tool timeouts, and context overflows.
- Total wait time, retry counts, and tokens per case.

In reports, maintain one table of **matched cases** for A/B quality analysis and one table of **all attempted cases** for operational reliability. Never silently strip unfavorable cases from the evaluation suite.

### 11.2. Appropriate release gate thresholds per layer

| Gate | What to check | Interpretation |
|---|---|---|
| Stable gate | 100% of mandatory assertions; no broken contracts/permissions | FAIL requires fixing logic/contracts |
| Technical integration gate | DB/model/provider/tools connect properly, valid schemas | ERROR is an integration failure requiring classification |
| Quality gate | Relevance, groundedness, fact checking, tool accuracy per approved thresholds | Compare against baseline and uncertainty |
| Coverage gate | Minimum valid scored cases, cap on INVALID/ERROR | Insufficient data means insufficient grounds to conclude |
| SLO/cost gate | p95 latency, tokens/cost, error rate | Investigate performance and cost |
| Critical cases | Zero regressions on high-risk scenarios | Can block release even when average score rises |

Exact thresholds depend on the product. There is no universal number for every RAG or tool agent. For critical decisions, include uncertainty intervals and per-slice risk review; never "re-run a few times" until passing threshold.

## 12. Metrics, Traces, and Cost for Both Testing Types

Observability connects evaluation outcomes to what changed. An experiment can record:

| Field | Meaning |
|---|---|
| `runId`, `caseId`, `variant`, `attempt` | Pair A/B cases, investigate individual calls |
| `datasetVersion`, `rubricVersion` | Pin data and scoring criteria |
| `promptVersion`, `modelId`, `modelVersion` | Compare generation configuration |
| `embeddingModelId`, `indexVersion`, `retrieverConfig` | Identify retrieval changes |
| `retrievedDocumentIds` and retrieval scores | Spot wrong sources, stale sources, or missing chunks |
| `toolName`, redacted `toolArguments` | Verify argument mapping and tool ordering |
| `appTraceId` and `judgeTraceId` | Separate application failures from judge failures |
| `inputTokens`, `outputTokens`, `estimatedCost` | Real model budget |
| `modelLatencyMs`, `retrievalLatencyMs`, `toolLatencyMs` | Pinpoint which step raised p95 |
| `verdict`, `score`, `reason`, `validationCode` | Explain verdicts and evaluator errors |

```mermaid
sequenceDiagram
    participant R as Evaluation Runner
    participant A as Spring AI Application
    participant V as Vector Store
    participant M as Application Model
    participant T as Sandbox Tool
    participant J as Judge
    R->>A: caseId + question + variant
    A->>V: Retrieve context
    V-->>A: document IDs + scores
    A->>M: Prompt + context
    M-->>A: Answer or tool call
    opt Tool requested
        A->>T: Tool name + arguments
        T-->>A: Tool result
        A->>M: Tool result
        M-->>A: Final answer
    end
    A-->>R: Answer + app trace
    R->>J: Rubric + answer + reference facts
    J-->>R: Verdict + judge trace
    R->>R: Aggregate quality, cost, latency, coverage
```

### 12.1. Real metrics vs mocked metrics

The stable lane can use `SimpleMeterRegistry` or a fake observation handler to verify that **counters increment on fallback or error**. Those readings prove code emits telemetry properly; they **cannot be treated as real model latency, tokens, or cost**.

The quality lane collects latency using a real clock, token usage when supported by the provider, pricing info at runtime, and error statuses. When a provider omits usage due to timeouts, mark `unknown` or estimate transparently rather than defaulting to 0. Costs of the **application model** and **judge model** must be stored separately to avoid distorting user-serving cost.

### 12.2. Principles for storing observability data

Do not put prompts, answers, user identifiers, order IDs, or high-cardinality `caseId`/`traceId` into metric labels. Keep correlation IDs, sources, and detailed content in traces/logs or a result store with access controls, redaction, and retention limits. Metric labels should be low-cardinality dimensions such as `variant=A`, `rubric=groundedness-v1`, `status=ERROR`.

## 13. CI/CD: Running Stable Tests and Quality Experiments on Separate Schedules

JUnit 5 provides `@Tag` for categorization. For Spring Boot tests calling real models, combine with `@EnabledIfEnvironmentVariable`:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;

@Tag("quality-experiment")
@EnabledIfEnvironmentVariable(
        named = "RUN_AI_QUALITY_EXPERIMENT", matches = "true")
@SpringBootTest
class LiveQualityExperimentTest {
    @Test
    void runVersionedEvaluationDataset() {
        // Integration point example: call real EvaluationRunner to
        // execute the versioned dataset and write a report.
        // Assert only runner technical invariants here.
        // Semantic quality is aggregated and gated in a separate step.
    }
}
```

The snippet above is a **JUnit configuration skeleton**; without an `EvaluationRunner` implementation it is not a complete test. In a real project, the test must invoke a concrete runner and write a report; never put an empty test method into CI and report "quality pass."

With Gradle Groovy DSL, two test tasks can be configured:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'quality-experiment'
    }
}

tasks.register('qualityExperiment', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'quality-experiment'
    }
    shouldRunAfter tasks.named('test')
}
```

When running `qualityExperiment`, CI must supply the activation flag, authorized API keys/endpoints, budget, quota, dataset/version, and artifact destination. If prerequisites are missing, **SKIPPED is not PASS** and must be reflected in the summary.

### 13.1. Sample release pipeline

```text
Pull request:
    compile -> unit/contract -> container integration -> stable gate

Prompt/model/retriever/tool change:
    stable gate -> live smoke cases -> triage

Scheduled or release candidate:
    freeze dataset/rubric -> paired A/B experiment
    -> score per criterion -> compare baseline/uncertainty
    -> inspect regressions + metrics/traces
    -> quality/coverage/SLO gate -> release decision
```

The stages in this workflow are **pipeline organization suggestions**, implementable via Gradle, GitHub Actions, Jenkins, or your existing CI tool. When scores drop, inspect infrastructure errors before blaming the prompt/model; when scores rise, check whether any critical cases regressed.

### 13.2. Handling failing experiments without making CI random

Instead of putting a "every model call must PASS" assertion on every case:

1. Run the planned dataset completely, recording errors and coverage.
2. Score per case and per slice with a versioned rubric.
3. Compare against baseline, uncertainty, quality thresholds, and critical cases.
4. Gate on **aggregated results with sufficient data**, not on the luck of a single generation.
5. Retain raw outputs/traces under access controls to reproduce bugs and add appropriate regression cases.

There is no way to make a stochastic experiment strictly deterministic. The goal is **decisions grounded in trustworthy data**, clearly separating technical incidents from stochastic quality.

## 14. Common Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Calling real LLMs in every unit test | Slow CI, costly, flaky | Separate fake-based stable tests from live evaluations |
| Mocking model with canned answer then reporting 100% relevance | Fabricated quality metric | Use fakes only for logic; use real models for rubrics |
| `assertEquals` verbatim against LLM answers | Fails on valid paraphrases | Score facts/rubrics; keep exact assertions for invariants |
| Retrying a FAIL case until PASS appears | Selection bias, inflated metrics | Record all trials; never hunt for PASS |
| Running A on old dataset and B on new dataset | Impossible to tell source of difference | Compare identical case IDs/corpus/rubric or state treatment clearly |
| Relying solely on average pass rate | Hides critical-slice and long-question failures | Compare by tag, critical cases, coverage, and latency/cost |
| Dropping INVALID/ERROR from reports | Hides loss of scoring capacity | Report all statuses and denominators |
| Swapping judges between two runs | Differences may stem from the judge | Version and calibrate the judge |
| Treating temperature=0 as fully deterministic | Tests can still vary | Use fakes for invariants; statistics for real models |
| Saving output snapshots without updating reference labels | Tests reflect outdated data | Version corpus/datasets and review |
| Using production tools in experiments | Risk of uncontrolled side effects | Sandbox callbacks/endpoints and least privilege |
| Counting judge cost inside application cost | Misreports user-serving cost | Separate tokens/cost by model and role |
| Not linking runs with traces | Hard to trace regression causes | Record runId/caseId/variant and trace IDs |

## 15. Practice Exercise: Splitting a RAG Test Suite into Two Layers

Use a Spring AI chatbot looking up policies and calling `getOrderStatus`. Hypothetical data:

- `policy-v2` allows exchanges within 14 days; expired `policy-v1` stated 30 days.
- Sandbox tool `getOrderStatus("DH-001")` returns "In transit."
- An unanswerable question from the corpus: "What is the exchange fee at unannounced branches?"

### Part A — Stable test suite

1. Use a fake retriever returning `policy-v2`; verify context contains exact ID and content, and model is called once.
2. Have the retriever return empty; verify fallback and no model call.
3. Fake model returns valid/invalid tool names and valid/invalid `orderId`; verify dispatcher allowlist, validation, call count, and sandbox.
4. Fake evaluator returns PASS, FAIL, schema-invalid JSON, and timeout; verify PASS/FAIL/INVALID/ERROR classification.
5. Verify trace correlation and count fallback/error metrics using a fake or test registry.

### Part B — Stochastic quality experiment

1. Prepare at least 20 cases including valid-source questions, old/new source conflicts, paraphrases, insufficient-data questions, tool-requiring questions, and noisy cases.
2. Version corpus/index, dataset, prompts A/B, rubric, and judge model.
3. Run a real model on the same case set for A and B; keep tools in sandbox and configure budgeted providers.
4. Score relevance, groundedness, fact checking, and tool-call accuracy; record PASS/FAIL/INVALID/ERROR.
5. Compare improved/regressed cases, coverage, p95 latency, tokens, and estimated cost.
6. Run planned repetitions for high-variance cases; never cherry-pick favorable PASS outcomes.

### Part C — Decision making

1. Set a stable gate requiring all critical assertions/contracts to pass.
2. Set a quality gate based on rubric, coverage, critical slices, latency, and budget.
3. When B improves on average yet fails a critical factual case, determine whether the risk is acceptable.
4. For every regression with an identified technical root cause, add a stable regression test if an invariant applies.

### Self-assessment questions

**1.** A unit test mocks the LLM to always return "14 days" and passes 100 times. Can you claim 100% groundedness?  
**Answer:** No. The test only verifies **logic handling a predefined response**; it has not measured real-model answers on representative data.

**2.** Prompt B scores 90% on 50 easy cases, while prompt A scores 85% on 100 cases including hard ones. Can you conclude B is better?  
**Answer:** No, because the case sets differ. You need the same dataset or paired equivalent cases and explicit reporting of missing slices.

**3.** Prompts A and B run on the same 100 cases; B beats A by 5 percentage points yet seven previously PASS cases turn FAIL. What should you do first?  
**Answer:** Inspect the seven regressed cases, their severity, reference facts, and traces. Then examine uncertainty and rubric thresholds; do not conclude from total score alone.

**4.** After changing models, factuality drops while 40% of cases time out or receive malformed judge JSON. Can you conclude the application model degraded?  
**Answer:** Not yet. Separate ERROR/INVALID and inspect evaluation coverage, judge/provider health, and the validly scored subset before blaming the application model.

**5.** An "infinite tool loop" bug is discovered during a live experiment. Do you still need live measurement?  
**Answer:** Yes—add a deterministic regression test for the dispatcher's **tool-loop limit**, while continuing live measurement to see how often the real model still proposes repeated tool calls.

## 16. Takeaways

- **Stable test cases** cover invariants, contracts, input validation, RAG/tool orchestration, parsers, and telemetry; they typically use fakes/stubs to run fast and reliably in CI.
- **Quality experiments** use real models/pipelines, versioned datasets, and versioned rubrics; they measure relevance, groundedness, fact checking, tool accuracy, latency, tokens, cost, and variance.
- **Logical correctness differs from quality correctness:** passing mocks does not mean the real model won't hallucinate; passing evaluations does not guarantee every error branch is tested.
- **A/B comparisons** require identical cases, rubrics, sources, and controlled configs, analyzing both improved and regressed cases alongside uncertainty.
- **PASS/FAIL/INVALID/ERROR/SKIPPED** must be reported separately; pass rates require explicit denominators and coverage.
- **Traces and metrics** attach `runId`, `caseId`, prompt/model/index/rubric versions, cost, and latency to help trace why scores dropped.
- **Never retry to hunt for PASS**, and never treat low temperature/seed as a guarantee of strictly reproducible outputs.
- Each technical bug uncovered in experiments should become a stable regression test when a corresponding invariant exists; continue monitoring real-model quality with datasets.

A sustainable Spring AI testing strategy needs **two lanes with clear goals**: the stable lane protects mandatory application behavior, while the experiment lane measures real stochastic quality. Combining both results alongside data, versions, metrics, traces, and budgets enables engineering teams to make more reliable release decisions and pinpoint quality regressions accurately.
