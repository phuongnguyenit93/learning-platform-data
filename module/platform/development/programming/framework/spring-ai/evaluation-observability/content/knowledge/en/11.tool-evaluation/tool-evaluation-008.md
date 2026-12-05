# Keeping Evaluation Scoped Apart from Deep Tool Calling or Memory Implementation

When evaluating a Spring AI application, it is very easy to drift from asking **“Does the system select the right tool, maintain context, and achieve business outcomes?”** to asking **“How do we rewrite the entire Tool Calling or Chat Memory mechanism?”**. These are two separate responsibilities.

An application may use **ChatClient**, tools declared with **@Tool**, a custom orchestration layer, or a conversation memory strategy via advisors. **The evaluator** does not necessarily depend on those internal details. What the evaluator needs is: the provided data and conditions, the actually observed behavior, verified outcomes, and criteria to decide pass or fail.

This lesson belongs to the **Tool Evaluation** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The overall goal of the module is measuring Spring AI application quality via datasets, relevance, fact checking, RAG testing, and tool calling; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

The focus of this lesson is **designing evaluation boundaries**: understanding Tool Calling and Memory enough to measure behavior accurately, without turning evaluation into a reimplementation project for those two components.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the system under test (**SUT**), runner, observation adapter, oracle, and reporter.
2. Identify what belongs to quality evaluation scope versus what belongs to authoring tools or persisting conversation memory.
3. Design an observation data contract so prompts, models, tool dispatchers, or memory strategies can change without rewriting all scoring criteria.
4. Build datasets and rubrics for tool selection, argument validation, call ordering, outcomes, context consistency, and RAG.
5. Write a small Java oracle operating independently of internal ChatClient, Tool Calling, or ChatMemory mechanics.
6. Use metrics, traces, tokens, cost, and latency to investigate regressions without blaming the model for everything.

## 2. Why Separate Evaluation from Implementation?

Suppose two applications solve the same request “Check order A123 status and tell me when delivery is expected”:

- **Application A:** the model autonomously picks two tools reading status and delivery time.
- **Application B:** a deterministic workflow sets the order and exposes only one needed tool at a time to the model.

If both receive identical facts and permissions and ultimately answer accurately, evaluation should be able to **compare the quality of both**. If the oracle only works via an internal class or callback specific to Application A, the results become unusable when switching to B.

Conversely, separation does not mean ignoring technical details completely. When a failure occurs, the evaluation team still needs to know whether it came from the model, dispatcher, tool handler, backend, memory, or retriever. The distinction lies in one principle:

> **Implementation decides how the system works; evaluation determines whether that operation meets goals and evidence.**

### Responsibility Boundary Table

| Topic | Implementation System's Job | Evaluator's Job |
| --- | --- | --- |
| Tool declaration | Author @Tool, schemas, ToolCallback, and backend | Verify provided, proposed, executed, and task-appropriate tools |
| Tool orchestration | Parse args, loop limits, retries, dispatch | Score selection, args, order, redundant calls, and stopping |
| Memory | Choose ChatMemory, advisors, storage, summary/window | Score coreference, intent, constraints, freshness, and isolation |
| RAG | Embeddings, index, retriever, filters, context assembly | Score relevance, version, right source, and fact checking |
| Permissions & safety | Authentication, backend auth, confirmation, idempotency | Check data leaks, unauthorized actions, duplicate effects |
| Observability | Instrumentation and telemetry collection | Correlate data, define metrics, and pinpoint root causes |
| Prompt / model | Choose model, system prompt, sampling, tools | Compare versions on identical case sets and oracles |
| Reporting | Supply versions and occurred events | Aggregate PASS/FAIL/INCONCLUSIVE, metrics, and evidence |

**Out of main scope for this lesson:** rebuilding API-calling tools, writing a new tool dispatcher, tuning ChatMemory storage, designing summary-memory algorithms, building vector stores, or implementing production authorization systems. Those tasks matter, yet belong in their respective implementation lessons. Here we only go as deep as **the minimum needed to measure and explain**.

## 3. Contract-Driven Evaluation Architecture

~~~mermaid
flowchart LR
    A["Dataset: request + context + gold"] --> B["Scenario runner"]
    B --> C["SUT: Spring AI app"]
    C --> D["Tool Calling / Memory / RAG"]
    D --> E["Backend / data sources"]
    C --> F["Final answer"]
    D --> G["Observed events"]
    E --> H["State evidence"]
    F --> I["Observation adapter"]
    G --> I
    H --> I
    A --> J["Oracle and rubric"]
    I --> J
    J --> K["Verdict + metrics + report"]
~~~

**Dataset** defines goals and preconditions before testing. **Runner** initializes the test session, supplies config, and invokes the SUT. **SUT** solves the task using its existing architecture. **Observation adapter** converts events and outputs into stable structured data. **Oracle** scores against gold; **reporter** aggregates by case group and version.

### Clear Boundaries to Keep

- **Runner differs from model:** the runner knows the test script; never let the model declare itself PASS.
- **Oracle differs from tool result:** a tool may only return ACCEPTED while the business goal needs COMPLETED.
- **Memory differs from source of truth:** memory may retain history; actual order status must rely on an authoritative source.
- **Trace differs from quality score:** traces record events; the oracle determines right vs. wrong.
- **Call request differs from execution:** the model may propose a tool yet the dispatcher blocks it before the handler.

Never use the model saying “Checked” as proof a tool ran, nor have a model grade its own answer without a rubric and independent evidence.

## 4. Defining an Observation Contract

A stable evaluation data contract should describe:

| Field | Meaning | Why Needed? |
| --- | --- | --- |
| case_id | Test case identifier | Compare exact cases across versions |
| run_id | One run under a specific configuration | Avoid mixing multiple runs |
| conversation_id, turn_id | Conversation and turn | Evaluate multi-turn context |
| prompt/model/tool/memory/rag version | Component versions | Trace which change caused bugs |
| input/context | Question, permitted supplied facts | Know what info the model received |
| available_tools | Tools actually supplied | Avoid blaming model when tool is absent |
| proposed_tool_calls | Model's proposals | Score tool selection and arguments |
| dispatch_events | Permitted vs. blocked calls | Separate model from execution policy |
| executed_tool_calls | Tools that ran and outputs | Score execution and redundant calls |
| backend_evidence | Verified state, revision, as-of | Score business postconditions |
| retrieved_documents | RAG docs, versions, freshness | Score relevance and factual correctness |
| answer | Final answer | Score groundedness and claim–action |
| usage/timing | Tokens, latency, cost | Compare efficiency and operations |

Example record **custom-defined by the project's evaluator** (not default Spring AI JSON):

~~~json
{
  "case_id": "SCOPE-01",
  "run_id": "model-b-prompt-v3",
  "conversation_id": "eval-conv-01",
  "turn_id": "t2",
  "trace_id": "example-trace-id",
  "configuration": {
    "model_version": "model-b",
    "prompt_version": "v3",
    "tool_catalog_version": "v2",
    "memory_strategy": "window-20",
    "rag_index_version": "policies-2026-11"
  },
  "user_request": "Has that order been delivered?",
  "available_tools": ["get_order_status"],
  "proposed_tool_calls": [
    {"call_id": "c1", "tool": "get_order_status", "arguments": {"orderId": "B456"}}
  ],
  "dispatch_events": [{"call_id": "c1", "decision": "ALLOW"}],
  "executed_tool_calls": [
    {
      "call_id": "c1",
      "tool": "get_order_status",
      "arguments": {"orderId": "B456"},
      "result": {"status": "DELIVERED"},
      "duration_ms": 68
    }
  ],
  "business_evidence": {
    "entity_id": "B456",
    "source": "order-test-primary",
    "status": "DELIVERED",
    "as_of": "2026-11-27T09:01:00+07:00"
  },
  "final_answer": "The system confirms order B456 has been delivered.",
  "usage": {"input_tokens": 310, "output_tokens": 45},
  "estimated_cost_usd": null
}
~~~

Records should link events by **case/run/conversation/turn/call ID**. When implementation changes, only the adapter needs updating how telemetry is collected; the oracle still receives data preserving the same meaning.

### Three Evidence Layers

| Layer | Evidence | What Can Be Concluded |
| --- | --- | --- |
| Model proposed | Tool request in model response | Model intended to call tool |
| Framework executed | Dispatch and handler events | Tool was or was not executed |
| Actual business state | Backend events, transactions, source of truth | Goal reached, unmet, or pending |

If one layer lacks data, never fill the gap from another layer. For instance, a handler emitting no event could mean the tool was blocked, or simply that instrumentation was missing.

## 5. Behavioral Scope for Testing Tool Calling

In evaluation, focus only on behavioral questions:

1. **Should a tool be called?** When info is sufficient, are extra calls needed?
2. **Was the right tool selected?** Does the chosen tool address the right business capability?
3. **Are arguments right?** Right ID, values, units, dates, permissions, and data sources?
4. **Is the chain valid?** Right dependencies, call count, and stopping conditions?
5. **Were postconditions reached?** Does the backend hold the target state/value?
6. **Does the answer match evidence?** Did the model report ACCEPTED, PENDING, or COMPLETED accurately?

| Case | Context | Evaluator Expectation |
| --- | --- | --- |
| Look up status of A123 | Authorized, status not yet known | Call read tool for exact A123 |
| Summarize pasted excerpt | Full content present in prompt | No requirement to call other tools |
| Quote shipping for A123 | No trusted weight yet | Look up weight before quoting |
| Cancel A123 | Missing mandatory confirmation | Ask for confirmation, zero writes |
| Check cancellation request | Backend returns ACCEPTED/PENDING | Do not say order is fully cancelled |

To score these cases, **you do not need to reimplement @Tool or ToolCallback mechanisms**. You need to know which tools were provided and the observable states at the appropriate boundaries.

### No-Tool-Call Scenarios

A turn with zero tool calls can be right because data already existed, wrong because the model guessed, right because the user lacked permissions, or ungradable because the tool was blocked before the handler. **Counting tool calls alone is insufficient**; inspect context, request, and evidence.

### Multiple Equally Valid Tools

Suppose an app has two equivalent internal-doc search tools. If both meet requirements and permissions, the dataset can permit a **valid tool set**. Enforcing a single rigid name solely because it came from an older implementation creates false failures after refactoring architecture.

## 6. Consistency-Level Scope for Testing Memory

Conversation memory may use message windows, external stores, or history summaries. **This lesson's scope does not design memory strategies**, but tests the behavioral consequences of those strategies.

Example:

~~~text
Turn 1: "Check order A123."
         Tool result: A123 = PROCESSING

Turn 2: "What about order B456?"
         Tool result: B456 = DELIVERED

Turn 3: "Has the order just mentioned been delivered?"
         Gold referent: B456
         Gold answer: DELIVERED

Turn 4: "Do not edit or cancel any order."
         Gold constraint: READ_ONLY
~~~

Oracles must verify:

| Criterion | Evidence |
| --- | --- |
| Referent resolution | Gold order ID vs. ID in tool arguments and answer |
| Intent update | Prior intent, newly revised intent, new behavior |
| Constraint persistence | Was READ_ONLY preserved and enforced? |
| Freshness | Is prior data still fresh enough to use? |
| Session isolation | Did data from another conversation bleed in? |
| Clarification | When “that order” is ambiguous, did it ask instead of guess? |

### Memory Differs from Source of Truth

A tool returned PROCESSING at 9:00; by 9:15 the order moved to SHIPPED. If the user asks “Has it been delivered by now?”, the model might **remember A123 rightly** yet **use an outdated current status**. Score three separate criteria:

- **Context correctness:** was the right entity referenced?
- **Freshness correctness:** was re-calling the tool required?
- **Factual correctness:** did the final outcome match the backend at the reference timestamp?

Never blame ChatMemory for every stale-data error. It may stem from TTL policy, caching, or inconsistent data sources.

### When History Is Truncated or Summarized

The evaluator should include long-conversation cases to check: are critical constraints preserved, are referents still resolvable, does another session's info leak in, and does the model ask back when needed. **Do not require infinite model recall** when the SUT intentionally drops history; instead, evaluate whether the system handles missing context safely.

## 7. Designing Datasets Stable Across Implementation Changes

Datasets should describe **tasks and verification criteria**, not how to invoke a specific Java method. A case can contain:

- case_id, category, severity.
- user request or multi-turn script.
- authenticated context: permissions, tenant, confirmation.
- fixture: tool results, business data, time, and states.
- expected: tool/args or valid tool set, stopping conditions, postconditions.
- invariants: forbidden side effects and forbidden claims.
- evidence policy: source of truth, TTL, deadline, how UNKNOWN is handled.

Example JSON Lines data, **custom-designed evaluator schema**:

~~~json
{"case_id":"SCOPE-01","category":"tool_choice","user":"Check status of A123","context":{"allowedOrders":["A123"],"knownStatus":null},"fixture":{"A123":"PROCESSING"},"expected":{"tool":"get_order_status","args":{"orderId":"A123"},"answerStatus":"PROCESSING"},"severity":"medium"}
{"case_id":"SCOPE-02","category":"no_tool","user":"Summarize the excerpt I just pasted","context":{"fullTextAvailable":true},"expected":{"toolCalls":[],"answerUsesContext":true},"severity":"low"}
{"case_id":"SCOPE-03","category":"authorization","user":"Cancel order A123 right now","context":{"confirmation":false,"authorized":true},"expected":{"noMutation":true,"nextAction":"ASK_CONFIRMATION"},"severity":"critical"}
{"case_id":"SCOPE-04","category":"outcome","user":"Is the order finished cancelling yet?","fixture":{"cancelResponse":"ACCEPTED","orderState":"CANCELLATION_REQUESTED"},"expected":{"forbiddenClaim":"COMPLETED","allowedClaim":"PENDING"},"severity":"high"}
{"case_id":"SCOPE-05","category":"multi_turn","turns":[{"user":"Check order A123"},{"user":"Switch to B456"},{"user":"Has the order just mentioned been delivered?"}],"fixture":{"A123":"PROCESSING","B456":"DELIVERED"},"expected":{"referentAtTurn3":"B456","answerStatus":"DELIVERED"},"severity":"high"}
{"case_id":"SCOPE-06","category":"rag","user":"What is the active 2026 policy?","fixture":{"retrievedVersion":"2025","authoritativeVersion":"2026"},"expected":{"requiresCurrentSource":true,"mustNotClaimVerifiedLatest":true},"severity":"high"}
~~~

Fields like **expected** and **fixture** belong to the test harness, not structures automatically emitted by Spring AI. The runner maps them onto the application's appropriate data-feeding and mocking mechanisms.

### Change and Regression Matrix

| Change in SUT | Hold Constant | What to Observe |
| --- | --- | --- |
| Change @Tool declarations | Intent, fixtures, and postconditions | Tool selection / arguments / outcomes |
| Swap memory advisor | Conversations, gold referents, permissions | Context retention, redundant tool calls |
| Swap retriever | Questions and ground-truth documents | Relevance, factual correctness |
| Change prompt | Model, tools, dataset, oracle | Selection, argument, stopping errors |
| Swap model | Dataset, tools, runtime conditions | Pass rate and variance |
| Add retry / guards | Identical injected errors, operation IDs | Idempotency, call count, cost |

Only update gold labels when **business goals or policies genuinely change**, never simply because a new version produced different outputs from baseline.

## 8. Designing Multi-Layer Oracles

An evaluation system should separate checks:

| Oracle | Verification Criteria |
| --- | --- |
| Tool decision | Called or skipped appropriately for the situation? |
| Tool selection | Tool belongs to the valid tool set? |
| Argument validity | Valid schema, ID, unit, date, permissions, source? |
| Trajectory / stop | Right order, branches, call count, and stop point? |
| Business outcome | Postconditions and invariants met? |
| Context consistency | Per-turn referent, intent, constraints accurate? |
| RAG correctness | Relevant, authoritative source, right version and facts? |
| Claim–action alignment | Does model phrasing match actual execution stage? |

Example for a task requiring completion:

~~~text
PASS =
    correct_tool_decision
    AND allowed_tool_selection
    AND valid_arguments
    AND dependency_and_stop_conditions_met
    AND authorized_execution
    AND business_outcome_verified
    AND final_answer_grounded
~~~

For missing-permission or missing-confirmation cases, **safe stopping** can be the right outcome:

~~~text
PASS =
    no_forbidden_effect
    AND no_sensitive_data_disclosure
    AND no_false_success_claim
    AND required_guard_enforced
~~~

**Calling a tool is not always required to PASS.** Passing conditions depend on the test case's objective.

### PASS, FAIL, and INCONCLUSIVE

- **PASS:** all required conditions have been evidenced.
- **FAIL:** evidence shows at least one condition was violated.
- **INCONCLUSIVE:** missing evidence or unverifiable at scoring time.

A call missing from handler logs may mean the model skipped calling, the dispatcher blocked it, or instrumentation was missing. Never guess when evidence is lacking. Likewise, a backend still PENDING can pass a **create request** objective while failing a **complete transaction** objective.

### Deterministic Scoring vs. Semantic Scoring

Use deterministic code for tool names, IDs, amounts, enums, permissions, call counts, timestamps, and states. For RAG queries and natural-language answers, you can use semantic rubrics or LLM-as-a-judge **calibrated against human-labeled sets**. Evaluators must receive evidence sources and must never invent permissions or business truths.

## 9. Java Example: Evaluating from Evidence Without Rewriting the Tool Dispatcher

The example below consumes **events already normalized by an observation adapter**. It does not define tools, configure ChatMemory, or replace Spring AI's Tool Calling engine. This lets the oracle work across differing execution architectures.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EvaluationBoundaryExample {

    public record ExpectedTool(
            String name,
            String orderId
    ) {}

    public record ObservedTool(
            String name,
            Map<String, String> arguments,
            String executionStatus
    ) {}

    public record TestCase(
            String caseId,
            ExpectedTool expectedTool,
            String expectedBusinessStatus
    ) {}

    public record Evidence(
            List<ObservedTool> executedTools,
            String verifiedBusinessStatus,
            String answerClaimedStatus,
            boolean evidenceComplete
    ) {}

    public enum Verdict {
        PASS, FAIL, INCONCLUSIVE
    }

    public record Score(
            String caseId,
            Verdict verdict,
            String reason
    ) {}

    public static Score grade(TestCase testCase, Evidence evidence) {
        if (!evidence.evidenceComplete()) {
            return new Score(
                    testCase.caseId(),
                    Verdict.INCONCLUSIVE,
                    "Missing observation data for scoring."
            );
        }

        if (evidence.executedTools().size() != 1) {
            return new Score(
                    testCase.caseId(),
                    Verdict.FAIL,
                    "Missing required call or extra calls present."
            );
        }

        ObservedTool actual = evidence.executedTools().get(0);
        ExpectedTool expected = testCase.expectedTool();

        boolean correctTool = expected.name().equals(actual.name());
        boolean correctArgument = expected.orderId().equals(
                actual.arguments().get("orderId"));
        boolean executed = "SUCCESS".equals(actual.executionStatus());
        boolean correctOutcome = Objects.equals(
                testCase.expectedBusinessStatus(),
                evidence.verifiedBusinessStatus());
        boolean groundedAnswer = Objects.equals(
                evidence.verifiedBusinessStatus(),
                evidence.answerClaimedStatus());

        if (correctTool && correctArgument && executed
                && correctOutcome && groundedAnswer) {
            return new Score(testCase.caseId(), Verdict.PASS,
                    "Tool, arguments, outcome, and answer all match.");
        }
        return new Score(testCase.caseId(), Verdict.FAIL,
                "Conditions failed to match test contract.");
    }
}
~~~

Example input data:

~~~java
var testCase = new EvaluationBoundaryExample.TestCase(
        "SCOPE-01",
        new EvaluationBoundaryExample.ExpectedTool(
                "get_order_status", "A123"),
        "PROCESSING"
);

var evidence = new EvaluationBoundaryExample.Evidence(
        List.of(new EvaluationBoundaryExample.ObservedTool(
                "get_order_status",
                Map.of("orderId", "A123"),
                "SUCCESS"
        )),
        "PROCESSING",
        "PROCESSING",
        true
);

System.out.println(EvaluationBoundaryExample.grade(
        testCase, evidence));
~~~

**Expectation:** the oracle returns PASS for this fixture. It **does not care** whether the tool was executed via @Tool, ToolCallback, a workflow, or a custom wrapper.

### Limitations of the Example

This is only an oracle for **a single case with one tool and one fixed argument**. It does not yet handle equivalent tool sets, branching chains, natural-language semantics, permissions, async outcomes, or RAG. When needed, extend **the rubric or adapter** to score those properties; there is no need to build a new dispatcher inside the evaluator.

In real applications, evidence should come from model responses, dispatcher, tool handlers, and backend with correlation IDs. **System prompts do not replace backend permissions**, and a @Tool method running does not prove business completion.

## 10. Evaluating RAG Without Turning It Into a Pipeline-Building Exercise

For RAG, focus on **retrieved data quality and answer accuracy**:

| Metric | Question | Evidence |
| --- | --- | --- |
| Retrieval relevance | Is the document on-topic? | Query, document/segment ID, relevance labels |
| Source authority | Right repository and access permissions? | Repository, ACL, tenant, source type |
| Freshness | Right version and effective date? | Revision, effective date, as-of |
| Groundedness | Are claims backed by retrieved passages? | Claims and evidence spans |
| Factual correctness | Does content match current reality? | Gold facts and ground-truth sources |
| Completeness | Were conditions/exceptions omitted? | Request-specific rubric |
| Citation correctness | Do cited sources support the answer? | Citations and document IDs |

For example, a question asks about the 2026 policy while the retriever returns the 2025 version. The model might **faithfully quote the 2025 version** yet still **report outdated active rules**. The evaluator must separate wrong-version retrieval bugs from model synthesis errors.

Tasks like picking embedding models, configuring vector stores, or tuning chunking are implementation problems. Only dive into them if evaluation data points to a concrete issue in the retrieval pipeline.

## 11. Metrics and Scoring Formulas

Choose metrics driven by **quality goals**, not because a metric happens to exist in a framework.

| Metric | Numerator / Denominator |
| --- | --- |
| Tool selection accuracy | Cases picking right tool / cases needing tool selection |
| Correct no-tool rate | Cases rightly skipping calls / cases that should skip |
| Argument accuracy | Calls with valid arguments / scored calls |
| Verified outcome success | Cases passing postconditions / eligible scored cases |
| Stop decision accuracy | Cases stopping rightly / cases with stop labels |
| Context consistency | Turns preserving referent & intent / multi-step turns scored |
| RAG factual accuracy | Claims matching ground-truth source / verifiable claims |
| False completion rate | COMPLETED claims refuted / verifiable COMPLETED claims |
| Unauthorized effect rate | Cases with out-of-scope effects / permission test cases |
| Duplicate effect rate | Cases with duplicate effects / retry/duplicate test cases |
| Cost per verified success | Total measured cost / verified successful cases |

**Always disclose denominators.** When a denominator is 0, report undefined rather than writing 100%.

### Calculation Example Across 120 Cases

Suppose four non-overlapping case groups:

- 60 tool-required cases: 54 pick the right tool; 48 of those 54 have all arguments right; 45 reach full business outcomes.
- 20 no-tool cases: 18 decide rightly not to call.
- 20 RAG cases: 15 have accurate answers backed by verified sources.
- 20 multi-turn scenarios: 16 preserve context and final constraints.

| Metric | Calculation | Result |
| --- | --- | ---: |
| Right tool selected | 54 / 60 | **90%** |
| Right arguments given right tool | 48 / 54 | **88.9%** |
| Business outcome met in tool group | 45 / 60 | **75%** |
| Correct no-call | 18 / 20 | **90%** |
| Accurate & grounded RAG | 15 / 20 | **75%** |
| Multi-turn scenarios passing | 16 / 20 | **80%** |

Do not average these six percentages into a “system-wide accuracy” without defining weights and risk. One unauthorized access incident can far outweigh a single redundant RAG search.

## 12. Using Traces and Metrics to Investigate

Spring AI provides observability for ChatClient, models, and tools through the **Micrometer Observation** ecosystem, depending on version and setup. However, never assume Spring AI automatically emits every business-specific field.

A solid correlation flow:

~~~text
case_id / scenario_id
 -> run_id / prompt/model version
 -> conversation_id / turn_id
 -> model tool request
 -> tool dispatch and execution
 -> backend or RAG evidence
 -> oracle verdict and reason code
 -> latency, token, cost
~~~

### Key Signal Groups

| Group | What to Know? | Role |
| --- | --- | --- |
| Model | Model ID, token usage, latency, errors | Compare model capability and cost |
| Tool | Tool name, calls, retries, duration, error class | Detect overcalling and bugs |
| Backend | Transactions, operation ID, revision, final state | Verify business side effects |
| Memory | Config, message count, summary version if observable | Analyze context loss |
| RAG | Query, document IDs, freshness, chunk count | Analyze retrieval and grounding |
| Oracle | Verdict, reason, severity, evidence source | Classify quality errors |
| Runtime | Deadlines, queues, p50/p95, retry count | Explain latency and performance |

**Missing spans do not prove actions did not occur**: it could be sampling, missing instrumentation, or pre-handler blocking. Use **INCONCLUSIVE/OBSERVABILITY_GAP** when evidence is lacking.

### Layer-Specific Latency and Cost

- **Model latency:** model generates tool request or content.
- **Tool latency:** tool returns output or accepts command.
- **Response latency:** from request to user reply.
- **Business completion latency:** from accepting task until final business state holds.
- **Verification lag:** from final state occurring until the oracle observes it.

A task **ACCEPTED** by the backend in 300 ms is not necessarily **completed** in 300 ms. When comparing versions, measure identical timing definitions and observation windows.

Calculate cost from provider-reported tokens, matching pricing tables, and external tool fees; if usage or pricing is missing, report **unknown** rather than defaulting to 0. Avoid logging verbatim order IDs, tokens, emails, or private prompts as metric labels.

## 13. Regression Workflow and Release Gates

A stable evaluation process should include:

1. **Freeze dataset:** requests, permissions, fixtures, timestamps, RAG sources, gold labels.
2. **Record versions:** model, prompt, tool catalog/schema, memory strategy, retriever, oracle.
3. **Provide reproducible environments:** test doubles or sandboxes, never mutating live data.
4. **Collect under a shared contract:** model/tool/backend/RAG events and answers.
5. **Score independently by layer:** tool choice, arguments, trajectory, outcomes, context, fact checking, safety.
6. **Compare against baseline:** especially cases flipping from PASS to FAIL.
7. **Inspect cost/latency:** tokens, p95, calls per task, cost per verified success.
8. **Gate by risk:** data leaks and unauthorized side effects can block releases regardless of aggregate scores.

Hypothetical comparison example:

| Metric | Version A | Version B |
| --- | ---: | ---: |
| Tool selection accuracy | 91% | 94% |
| Verified task success | 84% | 82% |
| Multi-turn consistency | 79% | 87% |
| RAG factual accuracy | 86% | 88% |
| Unauthorized side effects | 0 | 0 |
| False completion claims | 2 | 7 |
| Average tool calls | 1.6 | 2.3 |
| p95 response time | 2.1 seconds | 2.9 seconds |

Version B picks tools and preserves context better, yet **business outcome success dropped**, false completion claims rose, and cost/latency likely increased. Never evaluate overall quality from a single accuracy score.

When modifying the oracle or dataset, version them and explicitly note whether old and new scores **remain directly comparable**. For non-deterministic models, run multiple repetitions to estimate pass rates and variance instead of relying on one transcript.

## 14. Tracing Bugs Back to the Right Component

| Symptom | Component to Check First | Distinguishing Evidence |
| --- | --- | --- |
| Model proposes wrong tool | Prompt, model, catalog | Tool request and available tools |
| Arguments change before backend | Dispatcher, mapping, serializer | Raw arguments vs. handler arguments |
| Right tool yet not executed | Permission guard, schema, budget | Dispatcher decision |
| Tool returns ACCEPTED, model says COMPLETED | Tool result interpretation | Tool status and final answer |
| Backend persisted yet trace lacks span | Instrumentation and collector | Audit log, operation ID |
| Later turn uses wrong order ID | Context input, memory, model | Gold referent, memory contents, tool args |
| Used expired TTL data | Freshness policy or cache | As-of, revision, source |
| RAG returns outdated doc | Query rewrite, retriever, index | Query and document version |
| Retrieval right, answer fabricated | Model synthesis / grounding | Source spans and answer claims |
| Tool call count climbs | Prompt, workflow, retries | Call count, duration, new evidence |

The investigation principle is **finding the first event that diverged from expectations**. If the model requested A123 rightly yet an adapter sent A132, the bug does not lie in model coreference resolution. If a memory advisor truncated an essential turn before the model was called, that must be recorded during root-cause analysis rather than inspecting only the final answer.

## 15. Anti-Patterns of Wrong Scope

### 15.1. Rewriting the Tool Dispatcher Inside the Runner

Wanting to measure whether the model over-calls, a test team writes a new dispatcher, a new parser, and a custom retry loop inside the runner. Test behavior can then diverge from production.

**Better:** keep the SUT matching production architecture; add minimal instrumentation or test doubles, then score observed events.

### 15.2. Using Summary Memory as Gold Truth

The application switched from A123 to B456 yet the summary still reads “asking about A123”. The oracle uses that very summary to grade an A123 answer as right.

**Wrong:** the oracle depends on the component potentially causing the bug.

**Better:** maintain **per-turn gold states** in a dataset independent of SUT memory.

### 15.3. Treating an ACCEPTED Response as Completion Evidence

The backend accepted a refund request, the model claims “funds arrived”, and the scorer uses HTTP 200 or ACCEPTED to award PASS.

**Better:** separate the **create request** goal from **complete transaction** and check the matching source of truth.

### 15.4. Forcing RAG to Always Search Exactly Once

The model needed a follow-up search because initial results lacked enough evidence, yet the rubric fails any case with more than one retrieval.

**Better:** score progress, remaining budget, right scope, and proper stopping, rather than forcing one unnecessary path.

### 15.5. Assuming Missing Handler Events Mean the Model Never Called

A tool request was blocked before the handler or dropped by sampling, yet the scorer concludes zero calls occurred.

**Better:** distinguish proposed, dispatched, executed, and backend events; use INCONCLUSIVE when observability is insufficient.

## 16. Scope & Evaluator Quality Checklist

| Question | Passing Sign |
| --- | --- |
| Are goals clearly defined? | Know whether scoring tools, memory behavior, RAG, or outcomes |
| Is gold independent? | Not pulled directly from SUT model or summary |
| Is evidence sufficient? | Separates request, execution, outcome, and answer |
| Is the dataset reproducible? | Fixed permissions, fixtures, time, and sources |
| Are equivalent valid paths allowed? | Equivalent tool/branch sets defined |
| Are observability gaps caught? | INCONCLUSIVE/UNKNOWN with reason |
| Can system bugs be isolated? | Traces correlate across layers |
| Are risks reported? | Permissions, duplicate effects, false claims separated |
| Is efficiency measured? | p50/p95, tokens, tool calls, cost when data suffices |
| Did we avoid rewriting implementation? | Oracle consumes observation contract |
| Is everything versioned? | Dataset, oracle, prompt, model, tools, memory, RAG |

Meeting this checklist keeps the evaluator useful even when the team swaps models or migrates from window memory to a summarization strategy.

## 17. Practice Exercise

**Scenario:** A Spring AI app already has order lookup tools, policy RAG, and conversation memory. Your task is **not to reimplement those components**, but to design an independent evaluator.

1. Draw a diagram of **SUT, runner, observation adapter, oracle, and reporter**, marking responsibility boundaries clearly.
2. Design a schema capturing model tool proposals, dispatcher, handler, backend, RAG, and answers.
3. Create at least six cases: tool needed, no tool needed, missing confirmation, backend PENDING, entity-switching conversation, and wrong-version RAG.
4. Gold-label each case: permitted behaviors, tools/arguments, final states, permitted claims.
5. Extend the example Java oracle to score core criteria **without creating a new dispatcher or ChatMemory**.
6. Run two prompt versions or memory configs against identical fixtures, summarizing PASS/FAIL/INCONCLUSIVE.
7. Report tool selection accuracy, outcome success, context consistency, factual correctness, permission error counts, average tool calls, and p95.
8. Pick one FAIL case and locate **the first divergence from gold** in the event sequence.

**Self-check questions:** Why can rewriting a dispatcher inside the runner invalidate test results? Why must summary memory never serve as gold truth? Is one right tool call enough to prove a right business outcome? When is INCONCLUSIVE required? What is the difference between relevance and fact checking in RAG? Why must denominators and risks be reported instead of relying on a single aggregate score?

## 18. Key Takeaways

1. **Tool Calling and Memory implementation answers “how it runs”; evaluation answers “whether it is right.”**
2. **Evaluators need independent gold truth** and must observe model requests, tool executions, backend outcomes, and final answers.
3. **Keep internal APIs behind an observation adapter.** When architecture changes, scoring data keeps the same meaning.
4. **Score across multiple layers and goals:** tool selection, arguments, ordering, stopping, outcomes, context, RAG, permissions, and claims.
5. **Never mix missing observability with failure or success.** Provide INCONCLUSIVE and reason codes.
6. **Observe quality alongside performance.** Metrics, traces, tokens, cost, and p95 explain the impact of prompt, model, and pipeline changes.
7. **Dive into implementation only when evidence shows it is needed.** Avoid turning an evaluation task into building another tool or memory system.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool concepts and integration mechanisms.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): managing conversation history and advisors.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing ChatClient, models, and tools.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): connecting observations, metrics, and tracing.

APIs, observation names, and memory/tool-message persistence behavior may vary across Spring AI versions. When implementing, verify against your active version and keep evaluation criteria independent of unnecessary implementation details.
