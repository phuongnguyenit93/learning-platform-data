# Designing Dashboards and Alerts Tied to Business Tasks

In **SPRING_AI_TOOL_CALLING**, the language model can request running `@Tool`s, `ToolCallback`s, use `ToolContext`, and traverse multiple model rounds before answering the user. Therefore, a dashboard that only shows "the model is up", token counts, or tool call counts **is not enough** to tell whether the product helps users complete their tasks.

A system can have low model latency yet keep selecting the wrong tool; a tool can return HTTP 200 with stale or wrong data; a cheap-token request can force users to retry three times. Good observability design must start from the **business task**, drill down into the `ChatClient` loop, `ChatModel` calls, tool executions, and downstream services called by tools. Alerts must clearly state **user impact**, who owns them, and which remediation actions are safe.

This lesson uses an illustrative task: *a user asks for the shipping status of order ORD-8F31A2*. The application calls the model, invokes tools to look up order and shipment data, and builds an answer. Examples are based on Spring AI 2.1.x, Micrometer, Spring Boot Actuator, and Prometheus/Grafana. Custom metric names in this article are **design examples**, not built-in Spring AI metrics.

## 1. Start from Business Questions

Imagine three distinct questions:

1. **Product:** "How many users successfully looked up their order status on this turn?"
2. **Engineering:** "Which tool was slow or failing and caused lookups to fail?"
3. **Cost:** "How many tokens, model dollars, and shipping API fees does each successful lookup cost?"

A dashboard must answer all three; a token chart cannot answer the first question.

Define a **business task** as an attempt to fulfill a specific user goal, with a server-generated `turnId` and a business outcome recorded at the application boundary. One task may involve:

- One `ChatClient.call()` or `ChatClient.stream()` request.
- One or more `ChatModel` calls.
- Zero, one, or multiple tool calls; the same tool may be called again.
- One or more REST/SDK/database attempts inside a single tool.
- A final answer, valid denial, partial result, or failure.

**Never assume one `ChatClient` request equals one model call or one tool call.** If a flow uses two independent `ChatClient`s (for instance, a router and a primary assistant), both must be tagged with the same business `turnId` if the product measures them as one task.

## 2. Layered Observability Model

~~~mermaid
flowchart TB
    U[HTTP/SSE request from user] --> B[Business task: order_status_lookup]
    B --> CC[ChatClient + Advisor chain]
    CC --> M1[ChatModel call #1]
    M1 --> T1[Tool call: get_order_status]
    T1 --> O[Order API / Database]
    O --> T1
    T1 --> M2[ChatModel call #2]
    M2 --> T2[Tool call: get_shipment_tracking]
    T2 --> S[Shipping REST / SDK]
    S --> T2
    T2 --> M3[ChatModel call #3]
    M3 --> B
    B --> R[Per-task outcome and cost]
    B -. event .-> LEDGER[Ledger / event store]
    CC -. spans, metrics .-> OTEL[Micrometer / OpenTelemetry]
    T1 -. metrics .-> OTEL
    T2 -. metrics .-> OTEL
    OTEL --> DASH[Prometheus / Grafana / Tracing]
    LEDGER --> DASH
    DASH --> ALERT[Alerting + Runbook]
~~~

Each layer serves a distinct purpose:

| Layer | Unit of Measurement | Question |
|---|---|---|
| Business task | `turnId` | Did the user complete their goal? |
| ChatClient | `call()` / `stream()` | How long did the whole chat journey take? |
| ChatModel | Model request | Which model is slow, failing, or burning tokens? |
| Tool callback | Tool execution | Which tool was proposed, run, denied, or returned an error? |
| REST/SDK/database | Request attempt | Which downstream dependency caused errors, retries, or fees? |
| Ledger/billing | Cost event | How much did model + external services + infra cost? |

A dashboard showing only `ChatModel` cannot diagnose tool issues; a dashboard showing only HTTP clients does not know whether the end user's issue was resolved.

## 3. Standardizing Workflow Names and Business Outcomes

Assign stable, server-determined workflow codes, such as:

~~~text
order_status_lookup
shipping_quote
support_ticket_create
payment_status_lookup
~~~

Never construct workflow names from raw user prompts: millions of distinct prompts explode cardinality and risk exposing sensitive content.

Define explicit terminal statuses:

| Outcome | Meaning | Task Evaluation |
|---|---|---|
| `success` | Sufficient data retrieved, goal satisfied | Success |
| `expected_not_found` | Resource not found, answered properly per policy | Valid case, classified separately |
| `expected_denied` | Rejected by permissions; no unauthorized access | Policy worked properly, not a dependency error |
| `partial` | Partial data retrieved; key step missing | Degraded quality |
| `failed` | Unexpected error prevented completion | Failure |
| `cancelled` | Client disconnected, user cancelled, or timed out | Classify by cause |
| `unknown` | Insufficient evidence to determine outcome | Never treat as success |

An HTTP 200 response or the model sending a final answer **does not mean** the business task succeeded. For `order_status_lookup`, the application can verify that an authorized status source was queried, the tool result entered the conversation, and the response respected permissions. Without a reliable oracle confirming complete answer accuracy, record certainty or `unknown` rather than fabricating a fake success KPI.

### Choosing the Success Rate Denominator

There are two perspectives:

- **Business-resolution rate:** out of eligible requests, how many tasks were resolved accurately, including valid "not found" or authorized denials?
- **Happy-path success rate:** out of tasks with valid data and permissions, how many received complete and accurate results?

Decide upfront how `expected_not_found` and `expected_denied` sit in the denominator. Do not lump them into `failed`: otherwise "failure" rate becomes distorted whenever unauthorized traffic spikes.

## 4. Defining SLIs, SLOs, and Error Budgets

An **SLI** (Service Level Indicator) is the measurement; an **SLO** (Service Level Objective) is the target level set for that measurement over a time window.

An **illustrative** set of targets, not a universal recommendation:

| SLI | Formula / Definition | Illustrative SLO |
|---|---|---|
| Eligible task completion rate | `success` tasks / (`success` + `failed` + `partial`) | ≥ 99% over 28 days |
| Completion latency | End-to-end from intake to terminal outcome | p95 ≤ 8 seconds |
| Backend tool error rate | Errored or timed-out tool attempts / attempts with outcomes | `<` 1% |
| Missing usage rate | Tasks lacking sufficient model-usage metadata / measured tasks | `<` 2% |
| Estimated cost per success | Model + external API + allocated infra / successful tasks | Within product budget |
| Unauthorized execution | Number of tool executions outside permissions | **0** |

Here "eligible tasks" must clearly specify how user cancellations, unauthorized resource requests, or out-of-scope queries are treated. An SLO is a measurement contract, not an arbitrary p95 line drawn on a chart.

With a 99% availability target over 28 days, the allowed error budget is 1% of eligible tasks in that period. For 100,000 tasks, the error budget is roughly 1,000 failures. A small, sustained failure wave can exhaust the budget; therefore alerts should track **error budget burn rate**, not just instantaneous error spikes.

## 5. What Signals Does Spring AI Provide?

Spring AI integrates Micrometer Observation for AI steps:

| Observation / Metric | Layer | Meaning |
|---|---|---|
| `spring.ai.chat.client` | ChatClient | One `call()` or `stream()` run |
| `spring.ai.advisor` | Advisor | Advisor chain execution time |
| `gen_ai.client.operation` | ChatModel | Duration, status, and metadata of each model call |
| `gen_ai.client.token.usage` | Model usage | Input/output/total tokens per model call |
| `spring.ai.tool` | Tool calling | Observation of tool execution |
| HTTP/DB observations | REST/SDK/database | Attempts, status, dependency latency |

Normalized Prometheus names can differ from Observation API names. Per the Spring AI observability reference, common examples include:

~~~text
gen_ai_chat_client_operation_seconds_count
gen_ai_client_operation_seconds_count
gen_ai_client_token_usage_total{gen_ai_token_type="input"}
gen_ai_client_token_usage_total{gen_ai_token_type="output"}
gen_ai_client_token_usage_total{gen_ai_token_type="total"}
~~~

Verify exact names and labels via the live metrics endpoint of your running Spring AI/Micrometer version; never assume every exporter or model provider exposes the exact same fields.

**Distinguish two token layers:**

- `gen_ai.client.token.usage` reports usage **per model call** when supported by provider/instrumentation.
- `ChatClient.call().chatResponse().getMetadata().getUsage()` after a `ToolCallingAdvisor` loop can carry **cumulative usage across model calls of the exchange** in Spring AI 2.1.x.

If you use both for per-turn reporting, never add cumulative totals back onto already-recorded model usage events; that double-counts. A workflow spanning multiple `ChatClient`s must also aggregate across all exchanges under the same `turnId`.

## 6. Adding Business Events to Observability

Default metrics do not know "whether the shipping inquiry was answered accurately". The application must actively emit outcome events at the business layer.

Suggested record:

~~~json
{
  "schemaVersion": 1,
  "turnId": "t-5f81",
  "workflow": "order_status_lookup",
  "outcome": "success",
  "reasonCode": "DATA_READY",
  "elapsedMs": 2320,
  "modelCallCount": 3,
  "toolCallCount": 2,
  "toolAttempts": 2,
  "modelTokensTotal": 8200,
  "estimatedModelUsd": "0.0125",
  "estimatedExternalUsd": "0.0030",
  "costQuality": "estimated",
  "traceId": "trace-opaque",
  "completedAt": "2026-11-27T07:15:00Z"
}
~~~

This is an example event, **not a structure auto-generated by Spring AI**. In practice, separate model, tool, and cost events to avoid bundling everything into one object that complicates idempotency; summaries can be aggregated from the ledger.

### Keys and Counting Rules

- `turnId`: one server-identified user attempt.
- `modelCallId` or `providerRequestId`: each model invocation, distinguishing real retries from telemetry replays.
- `toolCallId`: model-returned ID; never use as a system-wide unique key if it is only unique per request/provider.
- `attemptId`: one HTTP/SDK attempt behind a tool.
- `traceId`: links event chains for investigation; kept in traces/logs, never as a Prometheus metric label.

Record **one final outcome per turn**; if an outbox/message is redelivered, the ingestion pipeline must deduplicate by an appropriate key. Incrementing a metric once cannot replace a reliable event ledger when audit/billing accuracy is needed.

## 7. Example Code Measuring a Business Task with Micrometer

Define workflows and outcomes as enums, avoiding taking labels from user input:

~~~java
public enum WorkflowKey {
    ORDER_STATUS_LOOKUP,
    SHIPPING_QUOTE,
    SUPPORT_TICKET_CREATE
}

public enum TaskOutcome {
    SUCCESS,
    EXPECTED_NOT_FOUND,
    EXPECTED_DENIED,
    PARTIAL,
    FAILED,
    CANCELLED,
    UNKNOWN
}

public record TaskFinished(
    String turnId,
    WorkflowKey workflow,
    TaskOutcome outcome,
    Duration duration,
    BigDecimal estimatedCostUsd,
    boolean costKnown
) {}
~~~

Minimal recorder:

~~~java
@Component
public class BusinessTaskMetrics {

    private final MeterRegistry registry;

    public BusinessTaskMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(TaskFinished event) {
        String workflow = event.workflow()
            .name().toLowerCase(Locale.ROOT);
        String outcome = event.outcome()
            .name().toLowerCase(Locale.ROOT);

        Tags tags = Tags.of(
            "workflow", workflow,
            "outcome", outcome
        );

        Counter.builder("assistant.task.completed")
            .tags(tags)
            .description("Completed business tasks by outcome")
            .register(registry)
            .increment();

        Timer.builder("assistant.task.duration")
            .tags(tags)
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofSeconds(3),
                Duration.ofSeconds(8)
            )
            .register(registry)
            .record(event.duration());

        if (event.costKnown()
                && event.estimatedCostUsd() != null
                && event.estimatedCostUsd().signum() >= 0) {

            Counter.builder("assistant.task.cost.known")
                .tag("workflow", workflow)
                .register(registry)
                .increment();

            Counter.builder("assistant.task.estimated.cost.usd")
                .tag("workflow", workflow)
                .register(registry)
                .increment(
                    event.estimatedCostUsd().doubleValue()
                );
        }
    }
}
~~~

This is an **instrumentation example**, not a billing system. Notes:

1. Call `record(...)` only once the task reaches a terminal outcome; never call it again on every tool-calling round.
2. Enforce idempotency/dedup in the event processor if using queues/retries, because incrementing a Counter cannot detect duplicate events automatically.
3. `costKnown=false` must not be treated as zero cost; track coverage.
4. Never put `turnId`, customer names, `orderNumber`, raw prompts, or tenant IDs into metric tags.
5. Histograms create many time series; enable them only on low-cardinality label sets.
6. Monetary amounts may require high precision, invoice adjustments, or credits; persist `BigDecimal` in the ledger. Counters are only for tracking **non-negative estimates** on dashboards.

When instrumentation already uses Spring AI's default metrics, do not re-record model tokens into another Counter unless you have a specific reason and duplicate-prevention logic.

## 8. Collecting Signals Inside the Tool Loop Without Breaking Business Logic

For a request with two tool calls, separate:

~~~text
Business task starts
  ChatClient exchange starts
    ChatModel #1 -> requests get_order_status
    ToolCallingManager -> get_order_status -> Order API
    ChatModel #2 -> requests get_shipment_tracking
    ToolCallingManager -> get_shipment_tracking -> Shipping SDK
    ChatModel #3 -> final answer
  ChatClient exchange finishes
Business task completes, evaluate outcome
~~~

Metrics to record:

- `modelCallCount`: increments when a new model call begins, not on each response chunk.
- `toolCallCount`: increments per executed tool call, linked to the proper ID.
- `toolAttemptCount`: increments per actual backend adapter request; one tool call may retry multiple times.
- `toolDeniedCount`: number of times a tool was denied by policy; never conflate with a successful unauthorized access.
- `modelTokenUsage`: recorded per model request when reported by the provider; never assume it is always present.
- `businessOutcome`: emitted once at the application boundary after determining the result.

For traces, a model `span` sits under `ChatClient`, while tool executions and HTTP calls can become child spans. Traces help answer "why did this task take 12 seconds?" rather than merely showing p95 rising. Nested advisor timings can include durations of deeper steps; **do not sum every span duration** to compute end-to-end latency, as spans overlap.

## 9. Designing a Three-Tier Dashboard

A good dashboard does not cram every metric onto one screen. Split operational views into three tiers.

### Tier A — Product Overview (Product/Business Health)

| Panel | Question | Suggested Visualization |
|---|---|---|
| Task attempts by workflow | Which features are users using? | Time series or bar chart |
| Business resolution rate | What share of tasks are resolved? | Ratio over time |
| Expected denial/not found | How many requests were validly declined? | Stacked outcome chart |
| Failure/partial rate | Is quality degradation rising? | Ratio by workflow |
| End-to-end p50/p95/p99 | How long are users waiting? | Time series |
| Cost per successful task | Has unit economics shifted? | USD/task alongside coverage |
| Budget consumption | Are tasks burning too much budget? | Daily burn-up |
| Manual handoff rate | How many tasks require human intervention? | Daily ratio |

Put **outcomes and latency** at the top of the board, tokens/cost below. Operators should not have to infer product failures from a CPU or model token graph.

### Tier B — AI and Tool Execution (Engineering)

| Panel | Question |
|---|---|
| ChatClient latency and `active_count` | Is the overall chat flow backed up? |
| Model call latency/error rate by provider/model | Is the problem in the model or the adapter? |
| Input/output/total tokens by model | Are prompts, tool schemas, or history bloating? |
| Model calls per business task | Are tool loops running abnormally long? |
| Tool selection breakdown | Which tools are selected, denied, or not found? |
| Tool success/error/timeout by tool | Which callback is causing degradation? |
| Tool attempts per call | Are retries or fan-out rising? |
| Streaming cancel/TTFT | Are users abandoning before completion? |

### Tier C — Dependencies and Investigation (Operations)

| Panel | Question |
|---|---|
| REST/SDK status by dependency | Which Inventory/Shipping API is failing? |
| p95 backend latency by endpoint **template** | Which step is slow? |
| Rate limit 429 and retry counts | Is throttling or a retry storm occurring? |
| DB connection pool/query latency | Is the database the bottleneck? |
| Traces via error exemplars | Which steps did a sample request traverse? |
| Incident events/deployment markers | After which change did errors start? |
| Audit decision summaries | Are policies denying more requests than usual? |

Do not display a list of "all affected customers" on public dashboards; user/tenant-level data must be queried from access-controlled audit systems.

## 10. Dashboard Layout for the Order-Status Workflow

An example layout implementable in Grafana:

~~~text
┌─────────────────────────────────────────────────────────────┐
│ Filters: environment | workflow | release | provider/model  │
├─────────────────────────────────────────────────────────────┤
│ Task attempts  │ Resolution rate  │ p95 latency │ $/success │
├─────────────────────────────────────────────────────────────┤
│ Outcomes over time         │ Error budget burn              │
├─────────────────────────────────────────────────────────────┤
│ Model calls / task         │ Tool attempts / task           │
├─────────────────────────────────────────────────────────────┤
│ Model errors & tokens      │ Tool errors / dependency p95   │
├─────────────────────────────────────────────────────────────┤
│ Unknown usage / coverage   │ Alert history / runbook link   │
└─────────────────────────────────────────────────────────────┘
~~~

This is a functional layout, not a rigid UI requirement. When adding `shipping_quote`, you can reuse the same panels via a bounded `workflow` label instead of building a brand-new dashboard.

## 11. From Micrometer to Prometheus/Grafana

Spring Boot Actuator and the Prometheus registry are a common setup:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

~~~properties
management.endpoints.web.exposure.include=health,info,prometheus
management.metrics.tags.application=order-assistant
~~~

Prometheus scrapes `/actuator/prometheus` over a protected management network; Grafana queries Prometheus. If using OTLP/OpenTelemetry observability, you can export traces/metrics to the corresponding collector; Prometheus is not mandatory in every environment.

Metrics emitted by `BusinessTaskMetrics` can appear in Prometheus as:

~~~text
assistant_task_completed_total
assistant_task_duration_seconds_count
assistant_task_duration_seconds_sum
assistant_task_duration_seconds_bucket
assistant_task_cost_known_total
assistant_task_estimated_cost_usd_total
~~~

Final names depend on naming conventions and registries: **inspect the exported endpoint** before copying PromQL, especially for unit-bearing metrics, `_total` suffixes, and histograms.

## 12. PromQL: Business Success Rate

Suppose eligible tasks include `success`, `failed`, and `partial`, while `expected_denied`, `expected_not_found`, `cancelled`, and `unknown` are charted separately on the dashboard.

~~~promql
sum(
  increase(assistant_task_completed_total{
    workflow="order_status_lookup",
    outcome="success"
  }[15m])
)
/
clamp_min(
  sum(
    increase(assistant_task_completed_total{
      workflow="order_status_lookup",
      outcome=~"success|failed|partial"
    }[15m])
  ),
  1
)
~~~

A result near 1 means a high proportion of eligible tasks completed successfully. `clamp_min(..., 1)` only prevents division by zero; **zero traffic does not mean a 0% success rate**. Dashboards should display `No data` or show volume beside the ratio to avoid misleading viewers.

To count failed tasks:

~~~promql
sum by (workflow) (
  increase(assistant_task_completed_total{
    outcome=~"failed|partial"
  }[1h])
)
~~~

Keep the definition of "partial" consistent. If a task is only considered successful once the model produces the final answer, emit the domain event at that point rather than marking success on a tool's HTTP 200.

## 13. PromQL: End-to-End Task p95 Latency

`Timer.publishPercentileHistogram()` generates histogram buckets for `histogram_quantile` in Prometheus:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(assistant_task_duration_seconds_bucket{
      workflow="order_status_lookup"
    }[15m])
  )
)
~~~

The result is in **seconds**, letting you set a threshold such as 8 s. Never add ChatModel p95 and tool p95 to get task p95: components can overlap, multiple calls can run, and summing percentiles is mathematically invalid.

Notes:

- Compare p95 only when sample counts are representative.
- Keep `workflow` labels small in cardinality, never URLs or free-form user input.
- Histograms produce many buckets and increase series count; tune buckets to your SLOs.
- For streaming, measure latency up to **stream completion**; measuring only HTTP headers / time-to-first-byte measures something else entirely.

You can add a custom timer `assistant.task.first_content_seconds` to measure time-to-first-user-visible-content separately from full completion latency.

## 14. PromQL: Tokens, Model Calls, and Loop Detection

Spring AI metrics can be queried like:

~~~promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type="total"
  }[10m])
)
~~~

This gives **tokens/second** per model over a 10-minute window, not USD/second. Never sum `gen_ai_token_type="total"` together with `input` and `output`, since `total` already includes them.

Model call count per task cannot be accurately inferred from a single `ChatClient` counter when an exchange spans multiple model iterations. The application must record `modelCallCount` into a summary or histogram metric by workflow.

Example custom metrics (conceptual):

~~~text
assistant_task_model_calls_count
assistant_task_model_calls_sum
assistant_task_tool_calls_count
assistant_task_tool_calls_sum
~~~

These names correspond to custom `DistributionSummary` meters, **not built-in** Spring AI metrics. To plot model calls per task:

~~~promql
sum(rate(assistant_task_model_calls_sum[30m]))
/
clamp_min(sum(rate(assistant_task_model_calls_count[30m])), 1)
~~~

If the average jumps from 2 to 6 after a release, inspect tool selection, schemas, retries, prompts, and tool-loop limits. Higher model call counts **do not automatically prove a bug**: an expanded business workflow may legitimately require more turns.

## 15. PromQL: Estimated Cost and Data Coverage

Suppose the recorder emits:

- `assistant.task.estimated.cost.usd`: Counter of estimated USD for tasks with known cost.
- `assistant.task.cost.known`: Counter of tasks whose cost could be calculated.

Average estimated cost for tasks with data:

~~~promql
sum(
  increase(assistant_task_estimated_cost_usd_total{
    workflow="order_status_lookup"
  }[1h])
)
/
clamp_min(
  sum(
    increase(assistant_task_cost_known_total{
      workflow="order_status_lookup"
    }[1h])
  ),
  1
)
~~~

To evaluate the share of tasks with sufficient cost data:

~~~promql
sum(increase(assistant_task_cost_known_total{
  workflow="order_status_lookup"
}[1h]))
/
clamp_min(
  sum(increase(assistant_task_completed_total{
    workflow="order_status_lookup"
  }[1h])),
  1
)
~~~

If coverage is only 60%, the average cost from that 60% **does not reliably represent the remaining 40%**. Dashboards must display coverage, `priceVersion`, and explicitly mark `estimated`, rather than labeling panels "actual billed spend".

Model cost can differ from REST/SDK tool fees or infra costs; maintain a ledger separating `modelUsd`, `externalApiUsd`, `infrastructureAllocatedUsd`, and `billedUsd`. If metrics contain both estimated costs and monthly invoices, never add those two sources into the same total.

## 16. Designing Alerts Around Business Impact

A useful alert includes:

| Component | Meaning |
|---|---|
| **Signal** | Error rate, latency, budget burn, or permission violation |
| **Population** | Which workflow / tenant tier / environment is affected? |
| **Threshold + window** | Threshold and evaluation period |
| **Minimum traffic** | Minimum sample count to reduce noise |
| **Severity** | Immediate page, ticket, or dashboard-only |
| **Owner** | Responsible team |
| **Runbook** | Verification and mitigation steps |
| **Recovery** | When the alert auto-resolves and who closes the incident |

Example alert matrix:

| Alert | Illustrative Condition | Level | Action |
|---|---|---|---|
| Business task failure | Failure+partial `>` 5% / 15m, at least 50 tasks | Page | Inspect traces and top failing tools |
| Task p95 latency | p95 `>` 8 s for 15m, sufficient traffic | Page/Ticket | Break down model/tool/backend latency |
| Provider 429/5xx | Sustained rise in model error rate | Ticket/Page | Check quotas, model/provider, backoff |
| Tool timeout | Dependency timeouts rising and hurting success | Page | Check downstream APIs and circuit breakers |
| Tool loop growth | Model calls/task exceed baseline or policy | Ticket | Inspect schemas, prompts, tool selection |
| Cost per task spike | USD/task `>` baseline over 1h, high coverage | Ticket | Compare tokens, rates, retries, external APIs |
| Budget nearly exhausted | 80% then 95% of daily/monthly budget | Ticket/Page | Throttle non-essential workloads per policy |
| Missing usage | Unknown usage `>` 5% over 30m | Ticket | Check provider metadata and exporters |
| Unauthorized tool execution | **At least one out-of-policy execution** | **P1** | Lock down risky execution path, investigate incident |
| Denial spike | Sudden jump in policy denials | Security triage | Look for abuse signs; avoid confusing with successful breach |
| Telemetry loss | Expected service stopped heartbeating | Ticket | Check collector/scraper before assuming app outage |

Thresholds are **educational examples** and must be tuned to real product traffic, risk tolerance, and SLOs. Never rely on model text to automatically infer safe actions in alert automation.

## 17. Example Prometheus Alert Rules

Assume the `order_status_lookup` workflow has sufficient samples and metrics exported under the illustrative names:

~~~yaml
groups:
  - name: assistant-business-task-alerts
    rules:
      - alert: OrderLookupFailureRatioHigh
        expr: |
          (
            sum(increase(assistant_task_completed_total{
              workflow="order_status_lookup",
              outcome=~"failed|partial"
            }[15m]))
            /
            clamp_min(
              sum(increase(assistant_task_completed_total{
                workflow="order_status_lookup",
                outcome=~"success|failed|partial"
              }[15m])),
              1
            )
          ) > 0.05
          and
          sum(increase(assistant_task_completed_total{
            workflow="order_status_lookup",
            outcome=~"success|failed|partial"
          }[15m])) >= 50
        for: 10m
        labels:
          severity: page
          team: order-assistant
        annotations:
          summary: "Order lookup failure rate exceeds 5%"
          description: "Inspect related tools and downstream APIs."
          runbook_url: "https://example.invalid/runbooks/order-lookup"

      - alert: OrderLookupLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(assistant_task_duration_seconds_bucket{
                workflow="order_status_lookup"
              }[15m])
            )
          ) > 8
          and
          sum(increase(assistant_task_completed_total{
            workflow="order_status_lookup"
          }[15m])) >= 50
        for: 10m
        labels:
          severity: ticket
          team: order-assistant
        annotations:
          summary: "Order lookup p95 exceeds 8 seconds"
          runbook_url: "https://example.invalid/runbooks/order-latency"
~~~

`example.invalid` is a placeholder address that must be replaced with your real runbook URL. Rules must be tested with synthetic data and the Prometheus engine before production rollout. In particular, when traffic is zero, histograms or denominators may produce empty series; configure dedicated `no data`/missing-telemetry alerts rather than interpreting silence as 100% success.

## 18. Using Error Budget Burn Rate Instead of a Single Error Threshold

Suppose the resolution-rate SLO is 99% over 28 days, giving a 1% error budget. **Burn rate** can be defined as:

~~~text
ObservedFailureRate = FailedEligibleTasks / AllEligibleTasks

AllowedFailureRate = 1 - SLO

BurnRate = ObservedFailureRate / AllowedFailureRate
~~~

For example, a 5% failure rate when the SLO is 99%:

~~~text
BurnRate = 0.05 / 0.01 = 5
~~~

That means failures are consuming the budget 5 times faster than the sustainable rate for that SLO period.

You can use multi-window alerts: a short window to catch sudden outages and a longer window to suppress alerts from brief blips. For example:

- Fast alert when error rate is high over both 5 minutes and 1 hour, with sufficient traffic.
- Slow alert when error rate rises steadily over 30 minutes and 6 hours.
- Do not page on-call for a single isolated task failure unless special risk signals exist.

Conversely, **unauthorized execution** is a severe security event: never wait for 50 samples or 15 minutes if evidence shows out-of-policy execution. A spike in `denied` differs from `executed_without_authorization`; measure the two separately.

## 19. Securing Metrics, Traces, and Logs

Good observability does not mean collecting all content. Prompts, JSON arguments, responses, and tool results can contain personal data, trade secrets, or credentials.

**Keep metric tags low-cardinality:**

~~~text
workflow=order_status_lookup
environment=production
provider=example-provider
model=model-family
tool=get_shipment_tracking
outcome=timeout
tenant_tier=enterprise
~~~

Never put these values into Prometheus labels:

~~~text
userId, real tenantId, turnId, conversationId,
orderNumber, rawPrompt, rawToolArguments,
rawToolResult, email, paymentReference
~~~

Use `tenant_tier` only when tiers are clearly defined and cannot identify individual users; dashboard access must be scoped accordingly. When tenant-specific reporting is needed, use an access-controlled ledger or governed analytics store instead of exploding time series.

Per Spring AI documentation, prompt/completion contents are **not logged by default** because they may be sensitive. Do not enable prompt/completion logging properties in production just to simplify debugging. For investigations, rely on correlation IDs and redacted fields with separate retention and auditing.

### Never Confuse Tool Denial with a Successful Breach

Three distinct events:

1. Model **proposes** an unauthorized tool.
2. Authorization **denies** the unauthorized tool.
3. Tool **executes without authorization** due to a policy/implementation bug.

Only the third event proves a breach occurred. The first and second are important for spotting probing/attack attempts, but should not be labeled a "leak" if the backend blocked execution and returned no data.

## 20. Streaming, Cancellation, and Meaningful Latency Measurement

With `ChatClient.stream()`, a request can conclude at different moments:

- **TTFT / first useful content**: the user sees the first meaningful character.
- **First tool activity**: the model proposes the first tool or a tool begins executing.
- **Final complete**: the stream finishes emitting all content and terminates.
- **Cancelled**: client leaves the page, closes SSE, or cancels subscription.
- **Failed**: stream terminates with an error.

Never mark business `success` merely because a `Flux` emitted one chunk. When tools have side effects, client cancellation does not guarantee executed actions were rolled back.

Example observer layer at the application boundary:

~~~java
public Flux<String> streamTask(
        String turnId,
        String question,
        ToolContext context) {

    long started = System.nanoTime();

    return chatClient.prompt()
        .user(question)
        .toolContext(context.getContext())
        .stream()
        .content()
        .doOnComplete(() ->
            taskEvents.markTransportComplete(turnId)
        )
        .doOnError(error ->
            taskEvents.markTransportFailed(
                turnId,
                error.getClass().getSimpleName()
            )
        )
        .doFinally(signal ->
            taskEvents.recordTermination(
                turnId,
                signal.name(),
                Duration.ofNanos(
                    System.nanoTime() - started
                )
            )
        );
}
~~~

`taskEvents` is an illustrative service. `markTransportComplete` only states that **stream transport ended**, not that the task returned accurate information. To record `TaskFinished(SUCCESS)`, the application also needs a business oracle and **exactly-once** terminal handling. This example also needs dedicated handling for resubscription/retries, since a publisher may be subscribed multiple times; in production, initialize timers per subscription with `Flux.defer(...)` and ensure identities are never improperly reused.

If a tool runs blocking I/O, manage timeouts inside the tool/HTTP client itself; never call `collectList().block()` to buffer the entire stream just for metrics.

## 21. Cost and Budgets Must Be Measured per Task

A task's cost can include:

~~~text
TaskEstimatedCost =
    ModelProviderCost
  + ExternalApiVendorFee
  + AllocatedInfrastructureCost
~~~

**Token count is not money.** Model pricing depends on provider/model, input/output/cache, modality, and rate cards; tools can call paid APIs that use no LLM at all. One tool call can issue multiple remote attempts billed by the vendor under separate contracts.

To track budgets:

1. Store model usage per model call; never double-add cumulative `ChatClient` usage.
2. Store tool calls and remote attempts separately with `toolCallId`/`attemptId`.
3. Tag costs with `priceVersion`, currency, and `estimated/observed/reconciled` status.
4. Compute average USD per **successful eligible task** with explicit coverage.
5. Implement budget reservations before model/tool calls when spend caps are required.
6. Alert when nearing period budgets or when USD/task exceeds baseline; never treat estimates as confirmed invoices.

A cost alert is meaningful only when quantities and coverage are trustworthy. For instance, "USD/task doubled" requires inspecting model/token rates, tool rounds, retries, backend changes, and workflow mix—never assume a pricier model is the sole cause.

## 22. Runbooks: Every Alert Must Guide Safe Action

Example runbook for `OrderLookupFailureRatioHigh`:

1. **Verify:** do the error rate and request volume exceed thresholds and minimum traffic? Could telemetry loss or an outcome definition change explain it?
2. **Scope:** is only `order_status_lookup` affected or multiple workflows? Only one provider/model, release, or region?
3. **Isolate layer:** is the fault in the model, tool callback, REST/SDK, database, or policy?
4. **Evidence:** open exemplar traces or ledger events by `turnId` under proper permissions; never look for raw prompts in metric labels.
5. **Mitigate:** enable read-only fallbacks, display degraded-service notices, shift traffic per policy, or roll back a release if correlated.
6. **Guardrails:** never disable authorization, confirmation, or tenant filters just to make error rates drop.
7. **Confirm recovery:** error rate, task success, and latency return to target; verify valid tasks succeed.
8. **Postmortem:** update tests/alerts, classify root cause, and estimate user impact.

Example runbook for a cost spike:

1. Check cost data coverage and rate cards.
2. Compare model calls/turn and tokens per model call before and after recent changes.
3. Inspect bloated catalog schemas, growing history, huge tool outputs, retries, and tool loops.
4. Check external vendor fees and infra allocations.
5. Throttle quotas or defer non-essential workflows per policy; never cut essential tools if doing so degrades quality or disrupts business without evaluation.
6. Reconcile actual invoices before reporting final period financial impact.

### Severity and Ownership

A practical mapping table:

| Severity | Situation | Owner |
|---|---|---|
| P1 / Page | Unauthorized execution, cross-tenant data incident, inability to perform critical tasks | Incident commander + security/service owner |
| P2 / Page | Major task failures or sustained SLO burn with no fallback | Workflow on-call |
| P3 / Ticket | Rising costs, minor tool slowdown, missing usage, quality metrics dipping below baseline | Product owner + engineering |
| Info | Deploy markers, traffic-mix shifts, new experiments | Dashboard / change log |

Never page on-call for every isolated `ToolExecutionException`. A failed API call may have been safely retried while the task still succeeded; alerts must fire on real impact or SLO burn.

## 23. Testing Instrumentation and Alerts Before Production

Tests can run with a fake `ChatModel`, fake tool services, and `SimpleMeterRegistry`:

| Test | Expectation |
|---|---|
| One successful task | `assistant.task.completed` increments by exactly one |
| ChatClient with three model calls | Business task counter increments by one; model counter increments by three |
| One tool retries three HTTP requests | One tool call ID, three attempt records |
| `expected_denied` | Not misclassified as a dependency failure |
| `partial` | Completion rate reflects quality degradation |
| Streaming complete | Transport completion and task outcome are distinct |
| Streaming cancel | No fake success recorded; side-effect audit preserved |
| Provider omits usage | Cost coverage drops; unknown is not treated as $0 |
| Cost event replayed | Ledger/dedup does not double-count |
| Concurrent requests | Metric tags remain clean; actors/tenants never mix |
| Prompt contains PII | No PII emitted in metric labels/logs |
| Low traffic | Failure-ratio alert does not page from 1 case |
| Tool API outage | Failure ratio / SLO burn and alert trigger after configured window |
| Recovery | Alert resolves after recovery threshold |
| Missing scrape | Separate missing-telemetry alert fires; no false "green" |

Example recorder unit test:

~~~java
@Test
void recordsOneBusinessOutcome() {
    SimpleMeterRegistry registry =
        new SimpleMeterRegistry();

    BusinessTaskMetrics telemetry =
        new BusinessTaskMetrics(registry);

    telemetry.record(new TaskFinished(
        "turn-123",
        WorkflowKey.ORDER_STATUS_LOOKUP,
        TaskOutcome.SUCCESS,
        Duration.ofMillis(1200),
        new BigDecimal("0.0042"),
        true
    ));

    double count = registry
        .get("assistant.task.completed")
        .tag("workflow", "order_status_lookup")
        .tag("outcome", "success")
        .counter()
        .count();

    assertThat(count).isEqualTo(1.0);
}
~~~

This test only verifies the recorder when called **once**; it does not prove idempotency. If idempotency is required, also test the event handler with `eventId`/`turnId` deduplicated atomically before calling the recorder.

### Testing Alert Rules

Use synthetic data across multiple windows:

- 0 failures out of 100 tasks → no alert.
- 1 failure out of 2 tasks → traffic guard prevents a false page.
- 20 failures out of 200 tasks in 15 minutes → alerts after the `for` duration.
- Failures return to normal → alert auto-resolves per policy.
- Missing metrics due to stopped exporter → dedicated `no data` alert fires.
- One evidenced unauthorized execution event → escalates immediately without waiting for traffic thresholds.

With Prometheus, run rule tests with an appropriate tool like `promtool test rules` in the CI pipeline, noting that writing this STEP 4 guide **does not execute** that test suite. Whenever instrumentation or metric names change, re-run tests in the dedicated verification step.

## 24. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix It |
|---|---|---|
| Using HTTP 200 as task success | Model can answer wrongly or tools can lack data | Record outcomes at the application boundary |
| Counting one model call = one user turn | Tool loops invoke the model multiple times | Assign `turnId` and separate layers |
| Summing all span durations | Nested/overlapping spans double-count time | Use a dedicated end-to-end timer |
| Adding cumulative and per-model-call usage | Double-counts tokens/cost | Choose one canonical ledger source |
| Putting `orderNumber`/`userId` into labels | Explodes cardinality and leaks data | Use workflow/outcome enums; keep IDs in ACL-protected traces |
| Emitting an event per streamed chunk | Inflates volume and task counts | Emit terminal outcome exactly once |
| Treating `cancelled` as `failed` by default | Valid cancellations inflate outage stats | Classify separately and define eligibility |
| Omitting minimum traffic guards | One failure in two requests triggers a page | Add traffic guards and multi-window rules |
| Alerts containing only metric names | On-call doesn't know what to do | Include business impact, owner, and runbook |
| Treating unknown cost as $0 | Artificially lowers average cost | Show coverage and reconciled status |
| Treating policy denials as security breaches | Denials may show safeguards working | Separate denials from unauthorized execution |
| Disabling permissions/tenant filters to cut errors | Weakens security to game telemetry | Keep policies; fix real root causes |
| Using model answers as the sole oracle | Model can be confident yet wrong | Verify source states and business results |
| Not testing across exporter upgrades | PromQL silently loses data | Verify metric names/labels and absent-series rules |

## 25. Implementation Checklist

- [ ] Identify workflows by server-side codes, never derived from raw prompts.
- [ ] Every business task has a `turnId` and an explicit terminal outcome.
- [ ] Classify `success`, `expected_not_found`, `expected_denied`, `partial`, `failed`, `cancelled`, and `unknown`.
- [ ] Document SLIs/SLOs and eligible populations/denominators.
- [ ] Separate ChatClient, model calls, tool calls, backend attempts, and the cost ledger.
- [ ] Record business outcomes once with deduplication against queues/retries.
- [ ] Track end-to-end p50/p95 latency, plus TTFT/completion for streaming if needed.
- [ ] Track input/output/total tokens without double-counting `total` with its components.
- [ ] Track cost coverage and price/version; never treat estimates as invoices.
- [ ] Plot successes, failures, tool errors, model latency, and dependency latency.
- [ ] Distinguish policy denials from successful authorization breaches.
- [ ] Keep metric labels low-cardinality with no PII or secrets.
- [ ] Attach correlation IDs to traces/logs with strict access controls and retention.
- [ ] Configure alerts with thresholds, windows, minimum traffic, severity, owner, and runbooks.
- [ ] Detect missing telemetry and false-green conditions.
- [ ] Test PromQL/alert rules with synthetic metrics in CI pipelines.
- [ ] Maintain runbooks for business failures, dependency outages, budget spikes, and security incidents.
- [ ] Pilot on one real workflow, measure alert noise, and tune against baselines.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): ChatClient, ChatModel, Advisor, Tool, and token usage observations.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool-calling loop, `ToolCallingManager`, `ToolContext`, results, and error handling.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): multi-turn orchestrating advisor and call/stream path differences.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, meter registries, and exporter integration.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram`, SLO buckets, and histogram aggregation.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerting syntax, `for`, labels, and annotations.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): calculating quantiles from histograms.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets, burn rates, and multi-window alerts.

**Key takeaway:** dashboards for Spring AI Tool Calling must start from **whether users completed their business tasks**, and only then drill down into models, tools, backends, and costs. Metrics reveal symptoms; traces/ledgers pinpoint causes; alerts are only useful when paired with impact, owner, and runbooks. Never trade away access controls or privacy for prettier charts: authorization and tenant isolation are always enforced by the application, never delegated to the model or dashboards.
