# Metrics for Call Counts, Latency, Errors, and Completion Rates

When integrating Spring AI Tool Calling with business services, knowing that an HTTP request returned `200 OK` or that the model generated text is not enough to operate the system. A single request may call the model across multiple rounds, each with multiple tool calls; a callback may return data, request approval, accept a background job, fail due to permissions, or fail to find a resource. To know how well the system is **actually performing**, you need to separately measure call counts, latency, errors, and the rate at which **user goals actually complete**.

Spring AI provides Micrometer observations for `ChatClient`, advisors, `ChatModel`, tools, and other components. These observations show which operations ran, how long they took, which exceptions escaped, and can link traces from the request to the model and tools. However, default observations **do not automatically determine** whether the user received a business-correct result, whether an order was successfully saved, or whether a job succeeded after a tool returned `QUEUED`. The application must add business metrics with consistent definitions and denominators.

## 1. Three Measurement Layers That Must Not Be Mixed

A request like "Check my order and shipping location" might unfold as follows:

1. The user submits a request (user turn).
2. `ChatClient` calls the model the first time (model round #1).
3. The model proposes `getOrder` and `getShipment` in the same response.
4. `ToolCallingManager` executes the two tool calls.
5. The model is called a second time (model round #2) to synthesize the answer.
6. The application returns the final answer.

When measuring, this is **1 user turn, 2 model calls, 2 tool invocations** — not four "completed turns".

```mermaid
sequenceDiagram
    actor U as User
    participant A as API / Turn orchestrator
    participant C as ChatClient + ToolCallingAdvisor
    participant M as ChatModel
    participant T as Tool callbacks
    U->>A: One user request
    A->>C: Start turn
    C->>M: Model call #1
    M-->>C: Two tool calls
    C->>T: getOrder
    T-->>C: OrderData
    C->>T: getShipment
    T-->>C: ShipmentData
    C->>M: Model call #2
    M-->>C: Final assistant answer
    C-->>A: Result
    A-->>U: Response
    Note over A: 1 turn / 2 model calls / 2 tool invocations
```

Measurement unit table:

| Unit | Suggested Name | When Does It Increment? | Not Equivalent To |
| --- | --- | --- | --- |
| User turn | `app.ai.turns` | Each turn from intake until a clear outcome | Tool call count |
| Model invocation | `gen_ai.client.operation` | One model call (including intermediate rounds) | User turn count |
| Tool invocation | `spring.ai.tool` | One observed callback execution | Each time the model merely *proposes* a tool |
| Tool business outcome | `app.ai.tool.business.outcomes` | Business outcome of a tool attempt | Exception count |
| Business operation | `app.ai.operations.terminal` | A workflow/job entering a terminal state | Job acceptance count |
| Retry attempt | `app.ai.dependency.retries` | Dependency retry performed by the application | Model correction retry |

When streaming is used, a stream may emit many chunks yet still remain **one** model invocation. If the model proposes two tools in one response, count two callback attempts when they actually execute. A tool rejected prior to execution (for example, awaiting confirmation) does not naturally become a successful execution observation.

## 2. Questions the Monitoring System Must Answer

Before adding counters, identify the operational decisions you need to support:

- On average, how many model rounds and how many tool calls does a request use?
- Which tool has the highest volume, highest p95 latency, or most timeouts?
- How many validation errors come from model arguments, how many from permissions, and how many from dependencies?
- What share of requests complete their goal, need follow-up questions, await confirmation, fail, or are abandoned?
- For long-running jobs, how many jobs are `QUEUED/RUNNING`, how long do they take to reach `SUCCEEDED`, and what is the terminal success rate?
- Did a specific model/tool/version cause a regression after a release or catalog change?
- Does increasing tool call turns increase cost and latency without improving task completion?

To answer these, every metric must have a clear name, unit, triggering event, allowed tag set, and denominator. Never define a rate using just a counter named "success" without specifying what it is divided by.

## 3. Which Observations Does Spring AI 2.1 Already Record?

Spring AI 2.1.0 records observations via Micrometer. When Spring Boot has an `ObservationRegistry` with metrics and tracing configured, these observations produce timers/counters and spans according to the registry/exporter.

| Observation | Measurement Scope | Key Low-Cardinality Tags |
| --- | --- | --- |
| `spring.ai.chat.client` | Duration of a `ChatClient.call()` or `stream()` call | `spring.ai.chat.client.stream`, `spring.ai.kind` |
| `spring.ai.advisor` | Advisor duration; may include inner advisors | `spring.ai.advisor.name` |
| `gen_ai.client.operation` | Duration of each model call; includes model/provider | `gen_ai.operation.name`, `gen_ai.system`, `gen_ai.request.model` |
| `spring.ai.tool` | Execution duration of a tool call | `spring.ai.tool.definition.name`, `spring.ai.tool.type` |
| `db.vector.client.operation` | Vector store query/write operations if used | `db.operation.name`, `db.system` |

In Spring AI 2.1, tool observations carry `gen_ai.operation.name=execute_tool` and the span name is typically `execute_tool <tool-name>`. Older 1.0 APIs used `framework`; do not hardcode legacy metric filters when building new dashboards.

`spring.ai.tool.call.id` belongs in **high-cardinality span attributes** for looking up a specific call, not as a metric tag. Tool name is a catalog-bounded tag and is suitable for grouping; tool call ID, conversation ID, raw arguments, and customer ID should not be placed in Prometheus labels.

### Advisor Timers Can Be Nested

A `spring.ai.chat.client` timer includes the time spent traversing advisors; an advisor timer includes the inner advisors/models/tools inside it. Therefore, **do not directly sum ChatClient + advisor + model + tool durations** and call that total request time. Measured intervals can overlap. To analyze bottlenecks, use the trace tree or measure non-overlapping segments at the application layer.

## 4. Enabling Actuator, Metrics, and Prometheus

Example Gradle configuration for a Spring Boot application:

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
}
```

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never

spring:
  ai:
    tools:
      observations:
        include-content: false
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
```

Content-logging properties are disabled by default in Spring AI documentation; keeping them explicitly `false` acts as a clear security policy. `/actuator/prometheus` is a monitoring endpoint and should not be exposed to the public Internet. Restrict it via internal networks, authentication/network policies, and appropriate scrape credentials.

After the application generates traffic, inspect metrics at the endpoint or in Prometheus. If metrics are missing, check Actuator/registry dependencies, endpoint exposure, whether the model bean is actually observed, and whether any calls have finished yet. A timer that has never been invoked may not appear yet; do not conclude "the system is not running" simply from an absent time series.

## 5. Understanding Meter Names and Units

Metrics from Spring AI use dot-separated Micrometer names, such as `spring.ai.tool`. Prometheus converts dots to underscores and adds suffixes:

| Micrometer / Observation | Common Prometheus Series | Meaning |
| --- | --- | --- |
| `spring.ai.tool` | `spring_ai_tool_seconds_count` | Number of completed tool executions recorded |
| `spring.ai.tool` | `spring_ai_tool_seconds_sum` | Total duration of completed tool executions in seconds |
| `spring.ai.tool` | `spring_ai_tool_seconds_max` | Maximum duration in the registry window |
| `gen_ai.client.operation` | `gen_ai_client_operation_seconds_count` | Number of completed model operations |
| `gen_ai.client.operation` | `gen_ai_client_operation_seconds_sum` | Total duration of model operations |
| `gen_ai.client.token.usage` | `gen_ai_client_token_usage_total` | Tokens by provider/model and token type |

A long-task timer for an active operation may emit series like `*_active_seconds_count` depending on registry configuration/version. Do not use completed operation counts to infer current concurrency. Exact Prometheus series names can vary across Spring AI/Spring Boot/registry versions; always inspect `/actuator/prometheus` directly before finalizing PromQL queries.

For token usage, Spring AI uses `gen_ai_token_type=input`, `output`, and `total`. When computing totals, use **either** `total` **or** `input+output`; summing all three double-counts. When a provider does not supply usage, counters may miss data: record a `usage_missing` status in an application metric if coverage tracking is needed, rather than treating missing usage as 0 tokens.

## 6. Counting Tool Calls at the Right Layer

Do not confuse how many times the model **proposed** a call with how many times a tool actually **ran**.

| Scenario | Tool Proposed | Tool Executed | Appropriate Recording |
| --- | ---: | ---: | --- |
| Model requests one valid callback | 1 | 1 | Execution count increments |
| Model requests 3 callbacks in one turn | 3 | Depends on how many ran | Count each executed callback |
| Tool awaits human confirmation | 1 | 0 at pause time | `pending_approval`, do not increment "executed" |
| Tool rejected by policy prior to execution | 1 | 0 | `denied_before_execution` |
| Callback throws an exception | 1 | 1 attempt | Execution count increments and records error |
| Callback returns `NOT_FOUND` DTO | 1 | 1 | Technically successful execution, but distinct business outcome |
| User cancels job before worker picks it up | 1 initiating tool | Initiating tool already finished | Separate job status; do not increment a new tool execution |

By default, `spring.ai.tool` is a good metric for observed callback executions. If you want to know **model proposed tool calls**, collect them where `ChatResponse`/`AssistantMessage.ToolCall` is processed, before `ToolCallingManager`. Do not use a tool invocation counter to report "model tool-selection rate" because unexecuted calls may have no observation.

Suggested application-defined metrics:

- `app.ai.tool.proposals`: number of tool calls proposed by the model (including those not yet executed).
- `app.ai.tool.outcomes`: business outcomes returned by callbacks/services, e.g., `success`, `not_found`, `denied`, `partial`.
- `app.ai.turn.tool.calls`: histogram/distribution of callback attempts within a user turn.
- `app.ai.turn.model.calls`: distribution of model rounds within a user turn.
- `app.ai.tool.corrections`: number of model retries aimed at fixing arguments after validation errors.

Clearly define the event source so the same tool is not double-counted by both a callback wrapper and an advisor hook.

## 7. Distinguishing Four Types of Latency

"Latency" is not a single number:

1. **End-to-end user turn latency**: from application intake until the final answer or `WAITING_APPROVAL`/`QUEUED` status is returned.
2. **Model latency**: duration of each `ChatModel.call()/stream()`, which may sum across multiple model rounds in a turn.
3. **Tool execution latency**: duration of callback execution, including network, database, and underlying business logic.
4. **Business job completion latency**: time from job acceptance to terminal state `SUCCEEDED/FAILED/CANCELLED`; this can span minutes and does not equal HTTP response time.

For streaming, there are also:

- **TTFT (time to first token)**: from request start until the user receives the first content token.
- **Time to last token**: until the stream ends.
- **Time spent waiting for tool** and time-to-first-visible-content after a tool round.

Do not take a timestamp right when `.stream()` returns a `Flux` to measure total streaming duration; the reactive pipeline may not have been subscribed yet. Start measuring at the subscribe/request boundary, record TTFT when the first meaningful content token arrives, and end at the terminal signal (complete/error/cancel). If tool responses are streamed/aggregated, do not count each chunk as a tool call.

## 8. Latency p50/p95/p99 and Histograms

Average latency is useful but can hide tail latency. A tool running 99 times in 100 ms and once in 30 s has a low average yet severely impacts users. Track p50, p95, and p99 by tool name/capability alongside volume.

To use `histogram_quantile` in Prometheus, enable histograms on the timers of interest. Example `application.properties`:

```properties
management.metrics.distribution.percentiles-histogram.spring.ai.tool=true
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.metrics.distribution.percentiles-histogram.app.ai.turn.duration=true
```

Compute p95 of tool calls by name (verify the exact series name exported by your application):

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_ai_tool_definition_name) (
    rate(spring_ai_tool_seconds_bucket[5m])
  )
)
```

At low traffic, p99 can be unstable; display sample count, observation window, and widen the window if needed. Enabling histograms on metrics with thousands of tag values multiplies time series count; restrict label cardinality and enable buckets only for key SLOs.

## 9. Defining Technical Errors, Business Errors, and Partial Results

A tool call that "does not throw an exception" **does not guarantee** the user got the expected outcome.

| Case | Technical Outcome | Business Outcome | Metric Recording |
| --- | --- | --- | --- |
| Callback returns valid inventory data | `success` | `success` | Normal tool execution |
| Callback returns `NOT_FOUND` | `success` | `not_found` | Do not count as an exception error |
| Callback returns `PARTIAL` | `success` | `partial` | Track data completeness |
| `ToolExecutionExceptionProcessor` turns validation exception into a tool error string for the model | May be treated as handled, with no uncaught exception | `invalid_arguments` | Record a separate semantic outcome |
| Unauthorized thrown to caller | `error` if the observation sees the exception | `denied` | Security counter + technical error depending on boundary |
| Dependency timeout and caller receives exception | `error` | `failed` | Exception timer and classified error |
| Tool returns `JobAccepted(QUEUED)` | `success` | `accepted_pending` | Do not count as job completed |
| Background job fails after tool returned `QUEUED` | Initial tool call still succeeded | `job_failed` | Recorded in worker's operation metric |

Because Spring AI can convert exceptions into tool responses so the model can fix arguments, some business/validation errors **do not appear under `error!="none"`** on the timer if the exception never escapes the observation. Conversely, an exception does not prove every such call failed at the user turn level: the system may retry and succeed.

Therefore, dashboards should provide at least two views: *exception/transport error rate* and *semantic business outcome rate*.

## 10. Completion Rates Need Consistent Denominators

Any "task completion rate" metric must answer: **which goal**, **which request set**, **which time window**, and **when it counts as completed**.

### 10.1 Turn Completion Rate

Example outcomes for a user turn:

```java
public enum TurnOutcome {
    COMPLETED,
    NEEDS_INPUT,
    WAITING_APPROVAL,
    JOB_ACCEPTED,
    PARTIAL,
    BUSINESS_FAILED,
    TECHNICAL_FAILED,
    CANCELLED,
    TIMED_OUT
}
```

One operational definition could be:

\[
\text{Turn completion rate} =
\frac{\text{turns with outcome = COMPLETED}}
{\text{all turns that reached a final turn-handling outcome}}
\]

When computing the denominator, explicitly state whether `NEEDS_INPUT`, `WAITING_APPROVAL`, and `JOB_ACCEPTED` are included. One option is to treat them as **handled turns whose goal is not yet completed**; this way, completion rate reflects immediate experience without turning accepted into succeeded.

Do not use `HTTP 200`, non-empty `ChatResponse` text, or `model finishReason=stop` as sole proof that the goal succeeded. Use appropriate business rules or evaluators/feedback. For informational queries, you can rely on response format checks, tool results, assertions, or separate quality evaluation; distinguish "the assistant replied" from "the answer is correct".

### 10.2 Business Operation Completion Rate

For background jobs, record outcomes at **terminal states**:

\[
\text{Terminal job success rate} =
\frac{\text{jobs transitioning to SUCCEEDED}}
{\text{jobs transitioning to SUCCEEDED, FAILED, or CANCELLED}}
\]

Jobs still `QUEUED/RUNNING` are excluded from this denominator. This is the success rate of *finished jobs*, not the probability that a newly submitted job will succeed. If a backlog grows rapidly, the terminal rate may stay high while pending jobs pile up.

To measure experience from intake, build **cohorts by job acceptance time** and track the share reaching `SUCCEEDED` within an SLA, such as 15 minutes. A job not finishing within the SLA counts as missing the cohort's SLA even if it succeeds later. Do not divide jobs finished this week by jobs started this week when the pipeline has carry-over or cross-week backlog.

### 10.3 Tool-Call Execution Success Rate

\[
\text{Tool technical success rate} =
\frac{\text{tool invocations with no uncaught error}}
{\text{completed tool invocations}}
\]

This metric is useful for infrastructure monitoring, but it does not replace user or business completion rates. A turn may invoke three tools successfully and still finish with `NEEDS_INPUT`.

## 11. Micrometer Example: Recording Turn Metrics at the Application Layer

Spring AI provides timers for framework components; the application needs to measure the outcome of **a user turn**. Example with Micrometer using enums to bound tag values:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.Locale;

public enum WorkflowKind {
    ORDER_LOOKUP, REPORT_EXPORT, CUSTOMER_SEARCH
}

public final class AiTurnMetrics {

    private final MeterRegistry registry;

    public AiTurnMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordFinishedTurn(
            WorkflowKind workflow,
            TurnOutcome outcome,
            Duration duration,
            int modelCalls,
            int toolCalls) {

        String wf = workflow.name().toLowerCase(Locale.ROOT);
        String oc = outcome.name().toLowerCase(Locale.ROOT);

        Counter.builder("app.ai.turns")
                .description("One completed application handling of a user turn")
                .tags("workflow", wf, "outcome", oc)
                .register(registry)
                .increment();

        Timer.builder("app.ai.turn.duration")
                .description("End-to-end time of one user turn")
                .tags("workflow", wf, "outcome", oc)
                .register(registry)
                .record(duration);

        DistributionSummary.builder("app.ai.turn.model.calls")
                .baseUnit("calls")
                .tags("workflow", wf)
                .register(registry)
                .record(modelCalls);

        DistributionSummary.builder("app.ai.turn.tool.calls")
                .baseUnit("calls")
                .tags("workflow", wf)
                .register(registry)
                .record(toolCalls);
    }
}
```

These are **application-defined** metrics; Spring AI does not emit `app.ai.*` names automatically. `WorkflowKind` and `TurnOutcome` have finite, code-defined values; never use user names, order IDs, prompts, or conversation IDs as tags.

Where the recorder is called:

```java
long startedNanos = System.nanoTime();
TurnOutcome outcome = TurnOutcome.TECHNICAL_FAILED;
TurnExecutionStats stats = new TurnExecutionStats();

try {
    AssistantResult result = orchestrator.handle(userRequest, stats);
    outcome = classifyOutcome(result);
    return result;
}
finally {
    Duration elapsed =
            Duration.ofNanos(System.nanoTime() - startedNanos);
    aiTurnMetrics.recordFinishedTurn(
            WorkflowKind.ORDER_LOOKUP,
            outcome,
            elapsed,
            stats.modelCalls(),
            stats.toolCalls());
}
```

`TurnExecutionStats`, `AssistantResult`, `orchestrator`, and `classifyOutcome` are application components you implement. This snippet shows a synchronous request; for streaming/reactive flows, record at the terminal signal and guard to record only once. Use `System.nanoTime()` to measure duration rather than taking the difference between two clock-dependent `LocalDateTime` values.

**Important:** the denominator increments once per truly finished turn handling, not on every model call. If there are HTTP/controller retries where the client resends the same request, clarify whether `turns` counts *request attempts* or *unique user intents* and use an idempotency key when measuring unique intents.

## 12. Recording Business Tool Outcomes Without Double Counting

A callback can complete technically while returning `NOT_FOUND`, `DENIED`, or `PARTIAL`. You can define a bounded business enum:

```java
public enum BusinessToolOutcome {
    SUCCESS,
    NOT_FOUND,
    INVALID_INPUT,
    DENIED,
    PARTIAL,
    DEPENDENCY_FAILED
}
```

Record one event at the **chosen single boundary**, such as right after the service returns or in a standardized error-mapping wrapper:

```java
public void recordBusinessToolOutcome(
        MeterRegistry registry,
        String toolName,
        BusinessToolOutcome outcome) {

    String allowedTool = toolCatalog.requireKnownMetricName(toolName);

    Counter.builder("app.ai.tool.business.outcomes")
            .tag("tool", allowedTool)
            .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
            .register(registry)
            .increment();
}
```

`toolCatalog.requireKnownMetricName(...)` is an application helper: it only returns a tool name from a bounded catalog; unknown tools can be mapped to `other`. Do not use raw URLs, file names, or resource IDs as the `tool` tag.

Record the semantic outcome after validation, authorization, and error-result mapping have been classified. If `ToolExecutionExceptionProcessor` turns an error into a tool result, place the hook at the layer that sees that error code; relying solely on `catch (Exception)` around the tool method will miss handled errors.

If a tool call is blocked **before** the callback, such as at an approval gate, a separate metric like `app.ai.tool.proposals{decision="waiting_approval"}` is more accurate than pretending an execution outcome occurred. For job-creation operations, a callback returning `accepted_pending` does not emit `job_succeeded`; only the worker records the outcome when the job reaches a terminal state.

## 13. Metrics for Long-Running Jobs and Human Approval

For background business processes, measure multiple independent durations:

| Application Metric | Start | End |
| --- | --- | --- |
| Approval wait | `WAITING_APPROVAL` | `APPROVED/REJECTED/EXPIRED` |
| Queue wait | `QUEUED` | `RUNNING` |
| Execution duration | `RUNNING` | `SUCCEEDED/FAILED/CANCELLED` |
| End-to-end job duration | Job accepted | Terminal state |
| Cancel acknowledgement | `CANCEL_REQUESTED` | `CANCELLED` or another terminal state |

Do not open a Micrometer `Timer.Sample` in JVM memory at job intake and hold it for hours to "measure time" if the worker may run in a different process. Persist durable timestamps in the database, and upon transitioning to a terminal state compute `Duration.between(...)`, validate it is non-negative, and record it to the timer.

To avoid incrementing terminal counters multiple times due to retries or broker duplicates, record the metric only on **a single successful state transition** or use an outbox with an event ID for deduplication. When exact-once delivery between database and metrics exporter is not feasible, compute terminal counts from the authoritative business state or reliable job events and reconcile against metrics.

Example event:

```json
{
  "operationId": "op_58bc",
  "workflow": "report_export",
  "event": "TERMINAL",
  "status": "SUCCEEDED",
  "queuedAt": "2026-11-27T08:00:00Z",
  "startedAt": "2026-11-27T08:00:02Z",
  "finishedAt": "2026-11-27T08:00:14Z"
}
```

`operationId` belongs in audit logs/traces or event stores, **not** in metric labels.

## 14. PromQL: Call Counts, Errors, and Latency

The examples below use Prometheus series names from Spring AI 2.1 documentation. Verify your application's actual exported series before putting them on a dashboard.

**Tool executions per second by tool:**

```promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count[5m])
)
```

**Exception rate of tool executions:**

```promql
sum by (spring_ai_tool_definition_name) (
  rate(spring_ai_tool_seconds_count{error!="none"}[5m])
)
/
clamp_min(
  sum by (spring_ai_tool_definition_name) (
    rate(spring_ai_tool_seconds_count[5m])
  ),
  0.000001
)
```

This is the exception rate seen by the observation, **not** the business failure rate. Display it alongside volume; for very low-traffic tools, do not trigger alerts based on a single sample.

**Model calls per minute:**

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m])
) * 60
```

**Average model latency by provider:**

```promql
sum by (gen_ai_system) (
  rate(gen_ai_client_operation_seconds_sum{gen_ai_operation_name="chat"}[5m])
)
/
clamp_min(
  sum by (gen_ai_system) (
    rate(gen_ai_client_operation_seconds_count{gen_ai_operation_name="chat"}[5m])
  ),
  0.000001
)
```

**Tool p95 latency:** use histograms as in Section 8; do not treat max as p95. For the custom `app.ai.turn.duration` timer, you can similarly configure a histogram to compute end-to-end p95.

## 15. PromQL: Application-Level Completion Rates

Suppose `AiTurnMetrics` in Section 11 records the `app.ai.turns` counter, and Prometheus exports `app_ai_turns_total` with `workflow` and `outcome` tags.

**Turn completion rate over turns with an outcome:**

```promql
sum by (workflow) (
  increase(app_ai_turns_total{outcome="completed"}[1h])
)
/
clamp_min(
  sum by (workflow) (
    increase(app_ai_turns_total[1h])
  ),
  1
)
```

With this completion rate, `waiting_approval` and `job_accepted` sit in the denominator but not in the numerator. If your organization wants to count only turns that reached a terminal "completed/failed" outcome, update the definition and explicitly exclude pending states from the denominator; **never silently alter the formula when reporting SLOs**.

**Semantic tool outcome rate**, when the application records `app.ai.tool.business.outcomes`:

```promql
sum by (tool) (
  increase(app_ai_tool_business_outcomes_total{outcome="success"}[1h])
)
/
clamp_min(
  sum by (tool) (
    increase(app_ai_tool_business_outcomes_total[1h])
  ),
  1
)
```

Check each tool's contract: `NOT_FOUND` is sometimes a valid result answering "does it exist?" and should not necessarily count as a failure. You can separate "semantic success" and "task achieved" instead of forcing every tool into one formula.

**Terminal job success rate** needs a counter such as `app_ai_operations_terminal_total{status="succeeded|failed|cancelled"}` recorded by the worker exactly once per transition:

```promql
sum(increase(app_ai_operations_terminal_total{status="succeeded"}[24h]))
/
clamp_min(
  sum(increase(app_ai_operations_terminal_total[24h])),
  1
)
```

Remember that this metric only describes finished jobs. To track backlog and cohort SLAs, query the job store or export gauges by status, waiting job age, and a histogram of time to terminal state.

## 16. A Pragmatic Dashboard

An operational dashboard for Spring AI Tool Calling can be organized as follows:

| Section | Charts | Why It Matters |
| --- | --- | --- |
| Traffic | User turns/min; model calls/turn; tool calls/turn | Spot abnormal spikes in model/tool loops |
| Latency | Turn p50/p95/p99; model p95; tool p95 by name | Identify bottlenecks and tail latency |
| Reliability | Tool exception rate; timeouts; dependency errors; correction retries | Distinguish validation issues from system failures |
| Quality | Turn completion; business outcomes; needs-input/partial rates | Avoid equating HTTP success with goal completion |
| Long-running flows | Approval pending/expired; job queue depth; job age; terminal success | Detect stuck work |
| Cost-related | Input/output tokens by model and round count | See the impact when the model makes many tool rounds |
| Rollouts | Model version, tool catalog version, release/canary | Compare regressions before and after updates |

Use low-cardinality dimensions such as `workflow`, `environment`, `provider`, `model`, `toolName` (from a bounded catalog), `outcome`, and `riskTier`. If a catalog has thousands of tools, group low-traffic tools under `other` or enforce metric cardinality caps.

Annotate deployments and catalog updates on the dashboard. If wrong-tool attempts or invalid arguments spike after changing descriptions/schemas, that may be a tool-selection issue rather than a backend outage.

## 17. Using Tracing to Investigate Multi-Round Turns

Metrics tell you **there is a problem**; traces help show **where the problem is**. A trace may contain a span tree like:

```text
HTTP POST /assist
└── spring.ai.chat.client
    └── spring.ai.advisor (ToolCallingAdvisor)
        ├── gen_ai.client.operation (model round #1)
        ├── spring.ai.tool (getOrder)
        │   └── HTTP client / DB / service
        ├── spring.ai.tool (getShipment)
        │   └── HTTP client / service
        └── gen_ai.client.operation (model round #2)
```

In Spring AI 2.1, `spring.ai.tool.call.id` can appear on traces to pair tool requests and results; `spring.ai.tool.definition.name` is an appropriate label for filtering by tool. Use trace IDs and request IDs for log correlation, but do not turn them into metric tags.

For asynchronous jobs, the initial trace and worker may run in different processes and at different times. Carry trace context or span links across the message broker/outbox when appropriate; do not assume an HTTP parent span stays active for hours. Link job events using `operationId` in access-controlled logs/audit stores.

Note: context propagation for streaming/async can vary by provider SDK. Test tracing in your production topology rather than assuming every HTTP child span is properly parented simply because the tool observation appeared.

## 18. Preventing Label Cardinality Explosions and Data Leaks

Prometheus metric labels must have **a small, finite set of values**. Fields that should not be used as metric tags:

- `conversationId`, `toolCallId`, `requestId`, `jobId`, or any UUID.
- Arbitrary `userId`, `tenantId` if there are many tenants; use approved tenant groups/tiers instead.
- Raw prompts, tool arguments, query strings, URLs/paths, emails, phone numbers, customer IDs.
- Free-form exception messages or stack traces.
- Unnormalized external tool names outside the catalog.

Spring AI follows the convention of adding low-cardinality keys to metrics/traces while keeping high-cardinality keys on traces only. Tool arguments/results are **not exported by default** because they may contain sensitive data. Configuration:

```properties
spring.ai.tools.observations.include-content=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
```

When debugging requires detailed data, prefer scoped sampling and redaction with strict trace/log access controls and retention. Do not enable `include-content=true` just to build dashboard metrics, as it sends user/tool data into the telemetry backend.

## 19. Alerting on SLOs, Not Isolated Numbers

Example SLOs must be tuned to business requirements rather than treated as Spring AI defaults:

| Suggested SLO | Alert Condition | Avoiding False Positives |
| --- | --- | --- |
| Tool read p95 under 1.5 s | p95 exceeds target for 10 minutes | Require a minimum call count |
| Tool technical error under 1% | Exception rate rises steadily | Separate handled validation errors |
| User turn completion at least 95% | Completion drops over 1h / cohort | Do not count `JOB_ACCEPTED` as completed |
| 99% of jobs reach terminal state in 15 min | Backlog/age grows, cohort SLA drops | Read the job store, not only callback timers |
| Abnormal authorization failures | `denied` spikes over baseline | Do not log raw IDs or raw prompts |
| Sudden spike in tool calls/turn | Model/tool loops exceed baseline | Check recent deploys and request categories |

For alerts, combine **volume thresholds**, **burn rates** or sustained windows, and baseline comparisons. A tool called twice in an hour with one failure shows a "50% error rate", which is insufficient evidence of a system-wide outage.

Track `tool calls per turn` and `model rounds per turn` as runaway-loop signals. Use execution limits in `ToolCallingManager`/the orchestrator to **halt** loops; metrics only observe and alert, never replace safeguards.

## 20. Testing Metrics to Prevent Silent Drift

Tests should verify exact counting units and boundaries:

| Scenario | Expectation |
| --- | --- |
| One turn makes 2 model rounds, 3 tools | 1 turn; modelCalls=2; toolCalls=3 |
| Model returns text without tools | 1 turn; toolCalls=0 |
| Reply proposes 2 tools, one blocked before execution | 2 proposals; only count actual execution |
| Tool returns `NOT_FOUND` | Technical success; business outcome `not_found` |
| Exception processor turns error into tool response | Semantic error count still increments |
| Retrying same dependency inside one callback | One model tool invocation; multiple dependency attempts |
| HTTP client retries entire request | Request attempts increment; unique intent increments per idempotency definition |
| Job returns `QUEUED` | Turn may be `job_accepted`; job success does not increment yet |
| Broker delivers duplicate terminal event | Job terminal counter does not increment twice per business event |
| Stream emits 50 chunks | One model invocation; TTFT and terminal duration measured accurately |
| Two concurrent requests | Counters/turn stats do not mix between requests |
| Tool arguments contain a token | No token/PII exported in metric tags or default trace content |

Example unit test with `SimpleMeterRegistry`:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void shouldCountOneTurnAndThreeToolCalls() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        AiTurnMetrics metrics = new AiTurnMetrics(registry);

        metrics.recordFinishedTurn(
                WorkflowKind.ORDER_LOOKUP,
                TurnOutcome.COMPLETED,
                Duration.ofMillis(320),
                2,
                3);

        assertThat(registry.get("app.ai.turns")
                .tag("workflow", "order_lookup")
                .tag("outcome", "completed")
                .counter()
                .count())
                .isEqualTo(1.0);

        assertThat(registry.get("app.ai.turn.duration")
                .tag("workflow", "order_lookup")
                .tag("outcome", "completed")
                .timer()
                .count())
                .isEqualTo(1);
    }
}
```

You can extend the test to read `DistributionSummary` and assert `totalAmount()=3` for `app.ai.turn.tool.calls` and `totalAmount()=2` for `app.ai.turn.model.calls`. For Spring AI integration tests, use a stub model and callback spy to ensure `spring.ai.tool` observation counts are accurate, then check the `error` tag when an exception escapes. Do not call real models in unit tests just to verify counters.

Write a dedicated test for job state transitions: after two duplicate "SUCCEEDED" messages, the database records only one terminal transition; business events may be duplicated at the broker, but completed job counts must not be doubled in the canonical statistics source.

## 21. Implementation Checklist

- [ ] Distinguish user turn, model round, tool proposal, tool execution, retry, and business operation.
- [ ] Document the exact event incrementing each counter and the denominator of every rate.
- [ ] Use Micrometer/Actuator to observe Spring AI ChatClient, advisors, models, and tools.
- [ ] Verify actual metric names/tags in the exporter for the running version.
- [ ] Measure calls/turn, model rounds/turn, error/validation/denied/partial outcomes, and completion.
- [ ] Separate technical exception rate from semantic business failure rate.
- [ ] Separate responses accepting a `QUEUED` job from terminal `SUCCEEDED` jobs.
- [ ] Track end-to-end turn latency, model/tool latency, job queue/processing time, TTFT, and terminal stream latency.
- [ ] Selectively enable histograms for p95/p99 while avoiding unbounded time series growth.
- [ ] Use finite workflow/outcome/tool tags; never use user/job/call IDs as labels.
- [ ] Keep tool arguments/results and prompts/completions out of default telemetry.
- [ ] Use trace IDs/operation IDs for detailed investigation, not inside metric labels.
- [ ] Use a job store/outbox/idempotency mechanism to count terminal transitions accurately.
- [ ] Build dashboards covering traffic, latency, errors, completion, backlog, and token cost.
- [ ] Set SLOs and alerts using traffic volume, error budgets, and sustained windows.
- [ ] Test sync, streaming, multi-tool, retry, exception processor, confirmation, and async job flows.
- [ ] Monitor metrics after every model change, tool catalog change, or approval policy update.

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI — Metrics Reference (2.1-SNAPSHOT, series names and PromQL examples; check differences with 2.1.0)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html)
- [Spring AI 2.1 — Tool Calling Observability](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor lifecycle hooks](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Upgrade Notes (tool span/tag changes)](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Micrometer — Concepts: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)

A Spring AI Tool Calling system can have plenty of technically "successful" tool executions while still failing to accomplish the user's goal. Therefore, use **Spring AI observations** to measure model/tool durations and exceptions, and add **application metrics** with clear outcomes and denominators to measure business progress. By combining call counts, latency, semantic errors, completion, and tracing without leaking sensitive data, operations teams can pinpoint root causes and assess the impact of every change.
