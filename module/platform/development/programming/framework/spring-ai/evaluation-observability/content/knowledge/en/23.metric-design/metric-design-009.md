# Linking Operational Metrics to Business Goals

A Spring AI dashboard might show model latency dropping, tool executions succeeding, and HTTP 5xx rates near zero. Those signals show the system is running stably, yet they do not answer what the product actually cares about: are users finishing tasks faster, finding more accurate information, or contacting human support less often?

To answer that, you must link **operational metrics** to **business outcomes** through a testable causal chain. For instance, retrieval latency can affect task completion time; retrieval relevance can affect answer accuracy; tool execution success rate can affect completed order lookup rate. These links must be measured in the right units and verified via authoritative business events.

This lesson belongs to the **Metric Design** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance and fact-checking criteria, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to uncover regression causes across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate a product goal into KPIs and relevant operational metrics.
2. Build a KPI tree connecting business outcomes with task, quality, and system signals.
3. Distinguish leading indicators, lagging indicators, and guardrail metrics.
4. Choose the right measurement unit: task, session, conversation, user action, tool call, or evaluation case.
5. Design metric contracts for task completion, resolution time, verified success, and cost per successful task.
6. Distinguish technical success from business success confirmed by a source of truth.
7. Use controlled cohorts, funnels, and segmentation to locate bottlenecks.
8. Write PromQL to track completion rate, resolution duration, errors, and cost per successful outcome.
9. Design SLOs/guardrails so optimizing one KPI never degrades quality, safety, or reliability.
10. Interpret correlations and attribution cautiously when assessing the impact of model, prompt, or pipeline changes.

## 2. Start from Business Goals

Good metrics start with a concrete business question, a clear owner, and a way to verify outcomes.

Example goals for a Spring AI assistant:

| Business goal | Outcome to observe | Measurable unit |
| --- | --- | --- |
| Reduce order lookup time | Users receive the accurate status in less time | One order lookup task |
| Increase self-service rate | Users finish requests without escalating to an agent | One eligible support task |
| Reduce cost per successful task | Total model/tool/evaluator cost per verified task | One completed task |
| Improve policy answer quality | Accurate, grounded answers relevant to the question | One answer task or criterion |
| Reduce failed operations | Fewer requests requiring retries or manual handling | One business operation |

Do not start with "let's measure tokens, latency, and tool calls." Start with "what must the user accomplish, what counts as done, and where can the system verify it?".

### 2.1. Turn Goals into Verifiable Outcomes

A vague goal:

> Improve the AI assistant experience.

A measurable goal:

> Increase the share of order lookup requests verified as resolved in a single support interaction, while keeping wrong-status rate from rising and keeping p95 resolution time within the chosen budget.

The second goal specifies task scope, verified outcome, single-contact efficiency, quality guardrails, and a time budget.

## 3. KPI Tree: From Business Outcome to Operational Signals

A KPI tree breaks a top-level goal down into measurable outcomes and operational drivers. It does not claim every branch is strictly causal; it helps form hypotheses and pinpoint what data to collect.

Example goal "increase first-contact verified resolution rate":

~~~mermaid
flowchart TD
    A["First-contact verified resolution rate"] --> B["Task eligibility and completion"]
    A --> C["Correctness and quality"]
    A --> D["User effort"]
    B --> E["Task completion rate"]
    B --> F["Business verification rate"]
    C --> G["Groundedness / fact-check pass"]
    C --> H["Tool selection and argument accuracy"]
    D --> I["Turns per task"]
    D --> J["Time to verified resolution"]
    G --> K["Retrieval relevance and coverage"]
    H --> L["Tool execution outcome"]
    H --> M["Dependency availability"]
    J --> N["Model / retrieval / tool latency"]
~~~

In this tree, verified resolution is the product-level outcome; task completion and business verification are the direct steps forming the outcome; groundedness, tool selection, and user effort are quality/effort factors; latency, retrieval, and dependency availability are operational signals that may partly explain shifts.

### 3.1. Do Not Mistake Every Node in the Tree for a KPI

Not every node is an executive KPI:

- KPI: verified resolution rate.
- Supporting metric: tool selection accuracy.
- Diagnostic metric: p95 vector-store latency.
- Guardrail: unsupported answer rate.

Keep few top-level KPIs to guide decisions; keep enough diagnostic metrics to locate root causes.

### 3.2. Every Branch Needs a Hypothesis

For example: if retrieval p95 spikes, task resolution time may rise because users wait longer for context. If retrieval relevance drops, groundedness and verified resolution may drop.

Hypotheses must be tested within the same cohort, timeframe, and task type using traces and evaluation records. Two charts moving up or down together do not by themselves prove causality.

## 4. Leading Indicators, Lagging Indicators, and Guardrails

Different indicator types play different roles in decision-making.

| Type | Meaning | Spring AI example |
| --- | --- | --- |
| Leading indicator | Early signal predictive of downstream outcomes | Retrieval relevance, tool argument validation |
| Lagging indicator | Business outcome that has already occurred | Verified task completion, support escalation |
| Guardrail | Constraint that must hold while optimizing outcomes | Unsupported answer rate, p95 latency, cost ceiling |

### 4.1. Leading Indicators

Leading indicators typically sit closer to the pipeline:

- Retrieval recall@k on a dataset with ground truth.
- Tool selection accuracy rate.
- Argument validity rate.
- Answer groundedness PASS rate.
- Rate of evaluator runs yielding valid verdicts.

These metrics provide early warnings when a prompt/model version changes, before cumulative effects show up in business outcomes.

### 4.2. Lagging Indicators

Lagging indicators require completed business events:

- Order lookup verified accurate.
- Support request resolved without reopening within a defined window.
- User completes the workflow without a handoff.
- A transaction confirmed COMMITTED by the backend.

Lagging indicators are usually more trustworthy for measuring outcomes, yet slower and influenced by external factors.

### 4.3. Guardrails

Never optimize one KPI by degrading other vital dimensions. For example, boosting containment rate by blocking users from reaching human agents can spike unresolved rates.

Guardrails for an AI assistant may include unsupported/contradicted answer rate, business action error rate, policy violation rate, p95/p99 end-to-end latency, cost per verified successful task, handoff failure rate, and privacy/security incident count.

Every guardrail must have an owner, threshold, and action upon breach.

## 5. Choosing Business Units and Denominators

A ratio is meaningful only when numerator and denominator share the same unit, scope, and window.

### 5.1. Task Differs from Conversation and Turn

One conversation can contain multiple tasks. One task can require multiple model turns, retrieval queries, and tool calls.

For example, a user opens one conversation:

1. Asks for the status of order A.
2. Asks to change the delivery address for order A.
3. Asks about the refund policy.

This may represent three tasks inside a single conversation. Dividing successful conversations by task count yields a broken ratio.

### 5.2. Defining the Task Lifecycle

A task may have states:

- `started`: task created and eligible to be counted.
- `in_progress`: pipeline is processing.
- `completed`: task finished per workflow.
- `verified_success`: source of truth confirmed postconditions.
- `failed`: task finished without meeting postconditions.
- `abandoned`: user left or timed out without conclusion.
- `not_applicable`: task type outside KPI scope.

`completed` and `verified_success` are different. Sending an answer does not prove the business operation succeeded.

### 5.3. Eligibility-Conditioned Denominators

Example verified resolution rate:

\[
\text{Verified resolution rate}
\frac{\text{Eligible tasks verified successful in a mature cohort}}
{\text{Eligible tasks in that cohort with a terminal outcome}}
\]

If a KPI requires all started eligible tasks as the denominator, wait until the cohort is mature enough for tasks to reach terminal states or apply a defined censoring policy. Never treat still `in_progress` tasks as failures immediately. PromQL formulas later in this lesson illustrate ratios over terminal outcomes.

### 5.4. Measurement Windows and Delayed Outcomes

Some outcomes arrive after the request: refunds settle minutes later, users reopen tickets 24 hours later, or transactions confirm only after backend reconciliation runs.

Define the outcome window before computing KPIs. "No reopen within 7 days" differs from "no reopen within 24 hours." Never change the window between two versions and compare them directly.

## 6. Metric Contract for Business Outcomes

Before recording metrics, specify the event and source of truth.

| Field | Meaning | Where stored |
| --- | --- | --- |
| `task_type` | Bounded task category | Event and metric label |
| `outcome` | `verified_success`/`failed`/`abandoned` | Event and metric label |
| `verification_source` | System confirming outcome | Event; metric label if bounded set |
| `task_id` | Unique task ID | Business event store |
| `conversation_id` | Conversation containing task | Trace/store per policy |
| `started_at` | When task began | Event store |
| `verified_at` | When outcome was verified | Event store |
| `duration` | Time to outcome per definition | Timer or event store |
| `model_version` | Model/pipeline version | Run metadata or bounded release cohort |
| `prompt_version` | Prompt version | Run metadata |

### 6.1. Source of Truth

Only authoritative components may emit business outcomes:

- Order service confirms order status.
- Payment/refund service confirms transactions.
- Ticketing system confirms ticket resolution or reopening.
- Workflow engine confirms step commitment.

The model saying "completed" is not a source of truth. A tool returning HTTP 200 may only mean the request was received.

### 6.2. Single-Event Recording and Idempotency

A task may undergo retries, queue redeliveries, or repeated status polls. The business outcome counter must increment only when the task transitions into a terminal state per contract, not on every webhook delivery.

Use unique keys/idempotency in the event store. Metrics reflect committed events only. Never use a Prometheus Counter to deduplicate events.

### 6.3. Unknown Outcomes

If the backend times out and the transaction cannot yet be verified, the state is `unknown`/`pending_verification`, not verified failure or verified success. Measure pending/verification latency separately and monitor the backlog.

## 7. Connecting Operational Signals to Business Outcomes

A mapping table clarifies which metrics explain outcomes and which merely describe system behavior.

| Business outcome | Quality/flow signals | Operational signals |
| --- | --- | --- |
| Verified order lookup | Answer correctness, tool selection, fact-check PASS | Model latency, order API latency, timeout rate |
| Self-service resolution | Resolution verdict, handoff decision, user effort | Token usage, tool latency, retrieval latency |
| Correct policy answer | Relevance, groundedness, citation correctness | Vector-store latency, model errors, context size |
| Successful refund workflow | Argument validity, policy decision, verified transaction | Tool execution latency, dependency availability |
| Cost per successful task | Quality PASS and verified success counts | Model/token cost, retrieval cost, evaluator cost |

### 7.1. Diagnostic Chain for One Task

Example of a task that failed verification:

1. Business event indicates task `failed` or `pending`.
2. Trace shows which `ChatClient`, retriever, and tools the task passed through.
3. Evaluation result shows answer relevance/groundedness.
4. Operational metrics show model/tool latency, timeouts, and token usage.
5. Business source of truth shows whether postconditions committed.

Each source answers one piece. Aggregate metrics point to which group to investigate; traces and event records explain a specific task.

### 7.2. Never Attribute Causality from a Single Metric

If verified resolution rate drops at the same time model latency rises, latency may contribute, yet traffic mix shifts, backend business errors, or rubric updates might also be responsible. Segment and inspect traces before concluding.

## 8. Example KPIs for an Order Lookup Assistant

Suppose the goal is helping users learn accurate order statuses quickly with minimal agent assistance.

### 8.1. Primary KPI

**Verified order lookup success rate**

\[
\frac{\text{Tasks with order status verified accurate in a mature cohort}}
{\text{Eligible order lookup tasks in cohort with a terminal outcome}}
\]

Define "accurate" by comparing the answer against the order service at query time, with explicit rules for statuses changing mid-flight.

### 8.2. Supporting Metrics

- Tool selection accuracy: model picks the right order lookup tool.
- Argument validity rate: order ID and filters are valid.
- Business verification rate: returned result matches the source of truth.
- Answer factual correctness: final text does not contradict tool results.
- First-contact resolution: task needs no follow-up/handoff per contract.
- Turns per task: interaction turns to completion.

### 8.3. Operational Diagnostics

- `order_api` latency p95.
- Tool timeout/error rate.
- Model request latency p95.
- Prompt + completion tokens per task.
- Retry count per task.
- Queue/verification backlog.

### 8.4. Guardrails

- Wrong order status rate.
- Unauthorized order access count.
- Handoff failure rate.
- p95 end-to-end latency.
- Cost per verified successful lookup.

A release improves the system only if the primary KPI increases or meets its target while all guardrails stay within bounds.

## 9. Example KPIs for a Policy Support Assistant

The goal is increasing self-service resolution while keeping answers accurate and grounded.

### 9.1. Self-Service Resolution Rate

\[
\frac{\text{Eligible support tasks in mature cohort verified resolved without handoff}}
{\text{Eligible support tasks in mature cohort with a terminal outcome}}
\]

Define what counts as resolved: user confirmation, workflow state, or no reopen within an observation window. Never assume silence after an answer equals success.

### 9.2. Supporting Quality Metrics

- Retrieval recall@k on a dataset with gold relevant documents.
- Context relevance.
- Answer relevance.
- Groundedness/faithfulness.
- Citation correctness.
- Unsupported answer rate.
- Correct handoff rate when evidence is insufficient.

### 9.3. Operational Metrics

- Retrieval latency and vector-store error rate.
- Model latency, token usage, and provider errors.
- Context tokens per task.
- Tool call count and tool execution duration.

### 9.4. Guardrail

Never optimize containment by forcing answers to every question. When evidence is weak or policy requires escalation, proper handoff is the safe outcome. Track unsupported answers and incorrect refusals/handoffs separately.

## 10. Computing Efficiency Metrics by Successful Outcome

Average cost per request does not tell you the cost of producing one useful business outcome.

### 10.1. Cost per Verified Successful Task

\[
\text{Cost per verified success}
=\frac{\text{Total cost of tasks in cohort}}
{\text{Number of verified successful tasks in cohort}}
\]

The numerator can include model input/output token cost, tool/API usage cost, retrieval/vector database cost allocated per policy, and evaluator/judge cost if included in cost-to-serve.

Define cost allocation clearly. If a shared retrieval query serves multiple tasks, allocate cost consistently.

### 10.2. Cost per Successful Task Is Not Cost per Request

One task may generate multiple model calls and tool calls. If a task takes 3 model calls and succeeds only on the third, the cost of all 3 attempts belongs to that task.

Do not take the cost of the final call divided by task count when measuring end-to-end cost.

### 10.3. Cost with Zero Verified Successes

If a cohort incurs cost with zero verified successes, cost per success is undefined because the denominator is 0. Never display cost per success as 0 or an arbitrary misleading infinity. Display N/A while also inspecting failure rate and incurred cost.

### 10.4. Time per Verified Successful Task

This can be measured from `task started` to `verified_at`. Do not sum model latency alone; user wait time, tools, queues, and business verification often dominate.

Report p50/p95 so the mean does not hide the tail. Agree explicitly on whether user think/wait time is included or only server processing time.

## 11. Funnel Analysis and Drop-Offs in the Task Lifecycle

Funnels pinpoint which step causes tasks to fail. Every step must have a clear event and belong to the same cohort.

Example order-lookup funnel:

~~~text
Eligible task started           10,000
Assistant response produced      9,700
Tool selected correctly          9,300
Order service response received  9,100
Answer verified correct          8,850
Task verified successful         8,600
~~~

Step conversion rates:

- Response production / started = 97%.
- Correct tool selection / started = 93%.
- Order service response / correct selection ≈ 97.85%.
- Correct answer / service response ≈ 97.25%.
- Verified task success / started = 86%.

These figures are illustrative only. For real funnels, join steps by `task_id` in the event store and handle multiple attempts; never sum independent Counters assuming each event belongs to a unique task.

### 11.1. Funnels Are Not Always Linear Sequences

A task might:

- Need no tool.
- Call multiple tools.
- Retry a tool.
- Hand off to an agent.
- Be verified after the HTTP request finishes.

Define valid branches and eligibility conditions. For no-tool tasks, do not count missing tool calls as failures.

### 11.2. Separate Task Attempts from Terminal Outcomes

Measure attempts to see how often the pipeline retries. Measure terminal outcomes once per task to know final results. Never use attempt count as the denominator for task success rate.

### 11.3. Duration at Each Step

Measure:

- Time to first response.
- Retrieval duration.
- Model generation duration.
- Tool execution duration.
- Queue wait duration.
- Time to business verification.
- End-to-end time to verified resolution.

Every duration must have crisp start/end boundaries. The sum of component durations can exceed wall-clock task duration when steps run in parallel.

## 12. Segmentation and Cohorts for Fair Comparison

Business outcomes vary by task type, traffic source, difficulty, and time of day. An aggregate rate can shift solely because the task mix shifted.

### 12.1. Cohort by Task Type

Segment using a bounded taxonomy:

- `order_lookup`.
- `policy_question`.
- `refund_request`.
- `account_support`.
- `other`.

Comparing models/prompts per group prevents an easier task group from masking regressions in a harder group.

### 12.2. Cohort by Release

To evaluate rollouts, compare:

- `baseline` release.
- `canary` release.
- `stable` release.

Release cohorts must be a small, time-bounded set. Keep detailed build/prompt/model versions in evaluation run metadata; place only cardinality-controlled release channels or versions into metric labels when truly needed.

### 12.3. Cohort by Time

Compare matching weekdays/hours if traffic has seasonality. For ticket reopens or delayed task resolutions, compare only cohorts that have completed their full observation window.

### 12.4. Avoiding Simpson's Paradox

Suppose release B improves success rates in both simple and complex task groups, yet the share of complex tasks spikes. Release B's aggregate success rate can still be lower than A's. Check breakdowns by `task_type` and consider normalizing to a fixed task mix before concluding.

### 12.5. Do Not Put Unbounded Cohort IDs into Prometheus

Every campaign, user, conversation, or experiment assignment could create a new label value. Those IDs belong in event stores/analytics warehouses. Metrics backends should keep low-cardinality, governed dimensions.

## 13. Attribution: Connecting Tasks to Models, Prompts, and Pipelines

When business outcomes shift, you need to know which versions a task traversed. Attribution must follow a contract without exploding cardinality.

### 13.1. Store Lineage in Task/Run Records

A task record can store:

- Model provider/model family and model version.
- Prompt template/version.
- Retrieval index/config version.
- Embedding model version.
- Reranker version.
- Tool schema/policy version.
- Application build/release.
- Evaluator model/rubric version.

Detailed values belong in the evaluation/business event store or trace attributes. Metrics retain only controlled release cohorts/versions when dashboard comparison requires them.

### 13.2. Tasks with Multiple Model Calls

One task might invoke multiple model versions or prompt variants. Do not assign a single model version if the task actually used several.

You can:

- Store the list of attempts in trace/run records.
- Identify the version responsible for the final answer per explicit rules.
- Use attempt-level metrics for each model call.
- Use task-level outcomes for business success.

Never mix a model-call denominator with a task-level numerator.

### 13.3. Correlation IDs for Drill-Down

Use trace IDs/task references to join business events, evaluation records, logs, and traces. These IDs are not metric labels. Dashboards can link to query/log explorers by trace reference if supported.

### 13.4. Attribution Is Not Causal Proof

If a new release has lower verified success, that alone does not prove the new model caused the regression. Traffic mix, backend dependencies, user behavior, policy changes, and evaluator calibration could all have shifted.

To estimate causal impact, use canaries/randomized assignment or appropriate quasi-experiments, hold other conditions steady, and check sample sizes. Monitor guardrails throughout the test.

## 14. Java Instrumentation for Business Outcomes

Business metrics should be recorded once outcomes are verified. The example below uses `MeterRegistry` and bounded enum taxonomies.

### 14.1. `BusinessOutcomeMetrics`

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class BusinessOutcomeMetrics {

    public enum TaskType {
        ORDER_LOOKUP("order_lookup"),
        POLICY_QUESTION("policy_question"),
        REFUND_REQUEST("refund_request"),
        OTHER("other");

        private final String tag;

        TaskType(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    public enum Outcome {
        VERIFIED_SUCCESS("verified_success"),
        FAILED("failed"),
        ABANDONED("abandoned");

        private final String tag;

        Outcome(String tag) {
            this.tag = tag;
        }

        public String tag() {
            return tag;
        }
    }

    private final MeterRegistry registry;

    public BusinessOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordTerminalOutcome(
            TaskType taskType,
            Outcome outcome
    ) {
        Counter.builder("app.ai.business.task.outcome")
                .tag("task_type", taskType.tag())
                .tag("outcome", outcome.tag())
                .register(registry)
                .increment();
    }

    public void recordVerifiedResolutionDuration(
            TaskType taskType,
            Duration duration
    ) {
        if (duration == null || duration.isNegative()) {
            throw new IllegalArgumentException(
                    "Task duration must be non-negative");
        }

        Timer.builder("app.ai.business.task.time_to_verified_success")
                .tag("task_type", taskType.tag())
                .register(registry)
                .record(duration);
    }
}
~~~

### 14.2. Recording at the Business Verification Boundary

Call `recordTerminalOutcome(VERIFIED_SUCCESS)` after the source of truth confirms the final state. If the backend returns only ACCEPTED/PENDING, do not record verified success; track pending state with a Gauge/backlog snapshot or a separate transition metric if required by contract.

If a task is checked multiple times, the event store must guarantee only one valid terminal transition occurs. Call the meter recorder after the transaction/event commits or via a transactional outbox to avoid dropping events on process crashes.

### 14.3. Do Not Treat Non-Terminal States as Terminal Failures in Outcome Enums

Pending-verification state does not belong in the example's terminal outcome enum. If you need current pending task counts, use a Gauge/backlog snapshot or query the event store. If using a Counter, name it a transition/event counter and increment only per transition; never call it terminal outcomes.

To keep the example clear, production implementations should separate:

- Task `started` Counter.
- Task terminal outcome Counter strictly for `verified_success`/`failed`/`abandoned`.
- Pending-verification Gauge or transition Counter.
- Timer from `started` to verified terminal outcome.

## 15. PromQL Connecting Business Outcomes with Operational Signals

Prometheus metric names below follow common Micrometer normalization rules. Inspect your actual registry exposition, as names and suffixes can vary by registry/configuration.

### 15.1. Verified Success Rate

~~~promql
sum by (task_type) (
  rate(app_ai_business_task_outcome_total{
    outcome="verified_success"
  }[15m])
)
/
sum by (task_type) (
  rate(app_ai_business_task_outcome_total{
    outcome=~"verified_success|failed|abandoned"
  }[15m])
)
~~~

The denominator includes only tasks reaching a terminal state per contract. Never fold pending verification into the denominator as failure. If no terminal tasks occurred in the window, show No data/N/A rather than 100%.

### 15.2. Task Outcome Volume

~~~promql
sum by (task_type, outcome) (
  increase(app_ai_business_task_outcome_total[1h])
)
~~~

Helps view hourly task counts by outcome. Use `increase` only with sufficient samples and stably exported series.

### 15.3. Time to Verified Success p95

When Timer histograms are enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, task_type) (
    rate(app_ai_business_task_time_to_verified_success_seconds_bucket[15m])
  )
)
~~~

This Timer measures from task start to verified success only if code records that exact duration. It is not equivalent to model latency or server request latency.

### 15.4. Operational Tool Error Rate

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_total{outcome="error"}[5m])
)
/
sum by (tool_family) (
  rate(app_ai_tool_execution_total[5m])
)
~~~

This metric helps explain part of business failures. Rising tool error rates do not imply business failures rise by the same ratio; retries or fallbacks may succeed.

### 15.5. Cost per Verified Success

Suppose the application has a Counter for total cost converted to the same currency/unit per task cohort:

~~~promql
sum by (task_type) (
  rate(app_ai_business_task_cost_amount_total[1h])
)
/
sum by (task_type) (
  rate(app_ai_business_task_outcome_total{
    outcome="verified_success"
  }[1h])
)
~~~

This is valid only if numerator and denominator aggregate over the exact same completed task cohort, `task_type`, and currency. A rate window at cost-incurrence time and a rate window at verification time may belong to different cohorts when outcomes arrive late; two independent Counters in Prometheus cannot natively establish task-level joins. For exact billing or complex per-run allocation, computing KPIs by joining task records in a warehouse/evaluation store is usually better suited than Prometheus.

### 15.6. Comparing Business Outcomes with Retrieval Latency

You can display verified success rate alongside retrieval p95 for the same `task_type` and cohort. Avoid directly joining series with mismatched labels without clear mappings; PromQL vector matching does not replace an event-store attribution model.

## 16. SLOs and Guardrails from Business Goals

SLOs should describe meaningful experiences/outcomes while relying on data trustworthy enough to measure.

### 16.1. Example SLOs

An order lookup assistant might set internal targets:

- 99% of requests processed within the technical latency budget.
- 95% of eligible tasks in mature cohorts verified with accurate status within the defined window.
- Unsupported answer rate below the approved risk threshold.
- Cost per verified success within budget.

These numbers are examples only. Pick targets based on baselines, user needs, business risk, and operational capability.

### 16.2. Business SLIs vs. Operational SLIs

| SLI | Measures | Source |
| --- | --- | --- |
| Verified success | `verified_success` tasks / eligible terminal tasks | Business event store |
| Correctness | Accurate answers / conclusive evaluated answers | Evaluation store |
| Latency | Task start to verified outcome | Timer/event timestamps |
| Availability | Successful requests / valid requests | HTTP/Actuator metrics |
| Cost efficiency | Cost / verified successful task | Cost ledger + business events |

Business SLIs can lag due to delayed outcomes. Operational SLIs provide early signals and root-cause diagnostics.

### 16.3. Error Budget vs. Quality Budget

If the verified success SLO is breached, a release may need to halt rollout even if technical latency looks great. If evaluator coverage is low, quality SLIs are not reliable enough to judge a release; restore the evaluator or slow down rollout.

Never use a single technical error budget to represent quality risk.

### 16.4. Guardrails Must Measure Safe Actions Too

A policy-compliant handoff must not count as a model failure. A safe refusal when evidence is lacking can be a good outcome. Distinguish:

- Correct refusal.
- Correct handoff.
- Incorrect refusal.
- Failed handoff.
- Unsupported answer.

This prevents a self-service KPI from incentivizing the system to hallucinate answers instead of escalating appropriately.

## 17. Sampling, Representativeness, and Missing Outcomes

Online evaluation usually grades only a fraction of traffic to control cost. Sampled results do not automatically represent all traffic.

### 17.1. Record Sampling Rates

Store sampling policy/version and sample rate in evaluation run metadata. If sampling depends on task type or risk score, report by strata.

For instance, grading 10% of routine tasks yet 100% of refund tasks: an aggregate quality score cannot be treated as a simple random sample without proper weighting.

### 17.2. Coverage

Track:

\[
\text{Evaluation coverage}
=\frac{\text{Eligible tasks with a valid verdict}}
{\text{Eligible tasks selected for evaluation}}
\]

Distinguish selected-for-evaluation from completed-evaluation. Evaluator timeouts reduce coverage; they do not make quality verdicts automatically FAIL.

### 17.3. Delayed Verification and Censoring

If a new cohort is not yet 7 days old to observe whether tickets reopen, that cohort is immature. Do not compare it against an older cohort that completed its full 7-day window as if both had complete data.

You can display:

- Mature cohort outcomes.
- Pending verification.
- Evaluator incomplete.
- Not eligible/not sampled.

Never drop missing outcomes without publishing coverage.

### 17.4. Weighting When Task Mixes Differ

To compare two releases on a standardized task mix, define standard weights by business mix or a standard dataset. Compute rates per stratum first, then combine with weights. Disclose the weighting method since it changes KPI interpretation.

## 18. Correlation, Attribution, and Rollout Experiments

Linked metrics help form hypotheses; experiments evaluate changes.

### 18.1. Before/After Is Not Enough to Conclude

For example, after switching models:

- Verified success rate increases.
- Token cost drops.
- Traffic shifts toward simpler tasks.

You cannot conclude the new model produced all the gains without controlling for task mix.

### 18.2. Canary or Randomized Assignment

Where appropriate, split eligible tasks between baseline and candidate:

- Same task taxonomy.
- Same eligibility rules.
- Same business verification.
- Same rubric/evaluator version.
- Same timeframe/observation window.

Compare primary KPIs and guardrails. For tasks with delayed outcomes, finalize conclusions only after cohorts mature.

### 18.3. Do Not Change Evaluator Version Simultaneously While Measuring the Model

If you change both the answer model and the judge model, business/quality metrics can shift due to judge calibration. Hold evaluator/rubric steady or run a calibration bridge on a human-labeled set.

### 18.4. Statistical Uncertainty

A small shift on a small sample size may simply be noise. Report numerators, denominators, confidence intervals, or appropriate uncertainty; avoid showing only rounded percentages.

## 19. Testing Metric Contracts

Tests must verify that metrics increment only when authoritative events commit and in the right unit.

### 19.1. Unit Tests with `SimpleMeterRegistry`

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class BusinessOutcomeMetricsTest {

    @Test
    void recordsVerifiedSuccessAndNotAnAttempt() {
        var registry = new SimpleMeterRegistry();
        var metrics = new BusinessOutcomeMetrics(registry);

        // Call only after the source of truth verifies the task.
        metrics.recordTerminalOutcome(
                BusinessOutcomeMetrics.TaskType.ORDER_LOOKUP,
                BusinessOutcomeMetrics.Outcome.VERIFIED_SUCCESS);

        var success = registry.find("app.ai.business.task.outcome")
                .tag("task_type", "order_lookup")
                .tag("outcome", "verified_success")
                .counter();
        var failure = registry.find("app.ai.business.task.outcome")
                .tag("task_type", "order_lookup")
                .tag("outcome", "failed")
                .counter();

        assertEquals(1.0, success.count(), 0.000001);
        assertNull(failure);
    }

    @Test
    void recordsTimeToVerifiedOutcomeSeparately() {
        var registry = new SimpleMeterRegistry();
        var metrics = new BusinessOutcomeMetrics(registry);

        metrics.recordVerifiedResolutionDuration(
                BusinessOutcomeMetrics.TaskType.ORDER_LOOKUP,
                Duration.ofMillis(420));

        var timer = registry.find(
                        "app.ai.business.task.time_to_verified_success")
                .tag("task_type", "order_lookup")
                .timer();

        assertEquals(1L, timer.count());
        assertEquals(420.0, timer.totalTime(java.util.concurrent.TimeUnit.MILLISECONDS),
                0.001);
    }
}
~~~

This test assumes the metrics class is in the same package or imported; keep `import java.time.Duration` for the duration fixture.

### 19.2. Integration Tests with the Business Event Store

1. Create a task and emit a `started` event.
2. Simulate the tool returning ACCEPTED/PENDING.
3. Verify `verified_success` has not recorded yet.
4. Simulate the source of truth transitioning to terminal success.
5. Verify the business outcome counter increments by exactly one.
6. Re-send the same webhook/event.
7. Verify idempotency prevents incrementing the metric a second time.
8. Verify trace/task records link operational metrics and evaluation evidence.

### 19.3. Testing Tasks Requiring No Tool

Create a chat-only task with no expected tool. Verify the task can reach `verified_success` without incrementing tool execution counts and without being counted as a tool-selection failure.

### 19.4. Testing Delayed Outcomes

Simulate a task still in pending verification. Verify dashboards do not treat it as a failed terminal task and exclude it from the terminal success rate denominator if defined that way by contract.

## 20. Hands-On Exercise

**Context:** A Spring AI assistant handles three task types: order lookup, policy question, and refund request. Product wants to increase self-service rate, cut resolution time, and keep costs reasonable.

### Part A — Choose Business Outcomes

1. Define eligible tasks for each task type.
2. Identify the source of truth confirming success.
3. Define terminal states and pending verification.
4. Pick the window determining whether a task is resolved or reopened.
5. Identify who owns the KPI and who owns the source events.

### Part B — Build a KPI Tree

1. Choose one primary KPI.
2. Choose 3–5 supporting metrics.
3. Choose operational diagnostics for model, retriever, tool, and queue.
4. Choose at least three guardrails.
5. Draw a Mermaid KPI tree and write a hypothesis for each branch.

### Part C — Metric Contract

1. Choose task/conversation/turn units.
2. Define numerator and denominator.
3. Choose the single-write event and idempotency key.
4. Specify bounded label taxonomies.
5. Specify which data belongs in the event store/traces instead of metric labels.

### Part D — PromQL

1. Compute verified success rate by `task_type`.
2. Compute hourly terminal outcome volume.
3. Compute p95 time to verified success.
4. Compute tool error rate.
5. Compute cost per verified success and handle zero denominators.

### Part E — Reading Rollout Results

A candidate release yields:

- Verified success increases from 84% to 88%.
- Tool error rate drops from 3% to 2%.
- p95 task resolution time rises from 4.2 seconds to 5.1 seconds.
- Cost per verified success drops 8%.
- Unsupported answer rate rises from 0.7% to 1.4%.
- The candidate has a higher share of policy tasks than baseline.

Answer:

1. Can we conclude the candidate is better?
2. Which guardrail must be investigated before broader rollout?
3. How should task mix be normalized?
4. Which traces/evaluation records should be inspected to find why p95 rose?
5. How much data and what observation window are needed before deciding?

### Self-Check Questions

- Why does low latency not prove a good business outcome?
- How does a KPI tree help when investigating regressions?
- How do leading indicators differ from lagging indicators?
- Why does a task differ from a conversation and a model turn?
- Which source of truth is authorized to emit `verified_success`?
- When should pending verification be excluded from the denominator?
- How does cost per successful task differ from cost per request?
- How do you avoid Simpson's paradox when task mix shifts?
- Why should `run_id` not be a Prometheus label?
- Does correlation between retrieval latency and resolution rate prove causality?
- Why must unsupported answer rate be kept as a guardrail?
- How do you handle delayed outcomes and low evaluator coverage?

## 21. Key Takeaways

1. **Start from business outcomes.** Define what the user must complete and how the source of truth verifies it.
2. **Use a KPI tree to connect outcomes with quality and operational signals.** Branches are hypotheses to test, not assumed causal links.
3. **Separate leading indicators, lagging indicators, and guardrails.** A higher KPI must not come at the expense of correctness, safety, or cost.
4. **Choose the right unit and denominator.** Task, conversation, turn, attempt, and evaluation case are not interchangeable.
5. **Business success requires evidence.** Model responses or HTTP 200 are insufficient to confirm business postconditions.
6. **Record outcomes exactly once.** Use idempotency/event stores or transactional outboxes; metrics are not deduplication sources.
7. **Link metrics to traces and event records.** Aggregate metrics detect issues; traces/evaluation records explain them.
8. **Cost per success counts the full cost of the task.** When the denominator is zero, the result is N/A.
9. **Cohorts and task mix affect aggregate KPIs.** Segment and normalize before comparing releases.
10. **Attribution does not automatically prove causal impact.** Use canaries/randomized assignment or suitable experiment designs.
11. **Sampling and delayed outcomes must be disclosed.** Track coverage, maturity, and uncertainty.
12. **Maintain guardrails throughout rollouts.** Verified success, quality, latency, safety, and cost must be reviewed together.

## References

- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): turning reliability goals into SLIs/SLOs.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): selecting indicators and service targets.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): choosing metrics and instrumentation.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): quantiles and histograms.
- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting cumulative events.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration and execution counts.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): measuring instantaneous state.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries and custom metrics.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): traces and metrics for `ChatClient`/models/tools.
- [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): measurement semantics and aggregation.

**Version note:** Prometheus metric names, histogram exports, Spring AI observations, and Micrometer APIs depend on version/configuration. `app.ai` metrics in this lesson are custom examples. Before deploying, verify scrape exposition, event contracts, sources of truth, and measurement windows in your real environment.
