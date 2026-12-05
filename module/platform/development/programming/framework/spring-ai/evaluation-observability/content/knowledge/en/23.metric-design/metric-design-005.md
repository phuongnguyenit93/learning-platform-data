# Measuring Error Rates, Timeouts, and Rate Limiting

A Spring AI assistant can suffer multiple kinds of degradation: a model provider returns errors, a tool backend responds slowly, a retriever hits query limits, or users send more requests than capacity can handle. If a dashboard shows only a single **error rate** number, the team cannot tell whether the system has business errors, quota exhaustion, timeouts, or intentional overload rejections.

Three signal groups must be distinguished:

- **Error rate:** how many requests, attempts, or tasks end with an error outcome per the chosen definition?
- **Timeout rate:** how many operations exceed their deadline or fail to finish within the allowed time?
- **Rate-limiting signals:** how many requests are rejected, delayed, or throttled because of traffic, token, or concurrency limits?

These groups can overlap yet are not synonymous. A rate-limited request might be handled per policy; a timed-out request might stem from a slow provider; an ultimately failing task might have gone through multiple retries and multiple error classes.

This lesson belongs to the **Metric Design** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions. This lesson helps design operational metrics with clear denominators connected to actual quality.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish model, tool, retrieval, evaluator, timeout, rate-limit, and business errors.
2. Choose the right measurement unit and denominator: request, attempt, user task, conversation, case-run, or business operation.
3. Compute error rate, timeout rate, throttling rate, retry rate, and completion rate over consistent time windows.
4. Design Counters, Timers, Gauges, and bounded tags to measure errors, timeouts, retries, in-flight requests, and rate limiting.
5. Understand 429 signals, `Retry-After`, request/token quotas, and concurrency limits.
6. Write Java Micrometer examples to record errors and timeouts at the right boundaries of a Spring AI application.
7. Write PromQL for error rate, timeout rate, rate-limit rate, retry amplification, and SLOs.
8. Recognize retry storms, nested timeouts, missing evidence, and the difference between attempt failure and task failure.
9. Combine metrics with traces, token usage, cost, and oracles to diagnose quality regressions.

## 2. First, Define "Error"

Not every non-2xx response means the same thing. Nor is every unsatisfactory answer an HTTP error.

### 2.1. Classification by Layer

| Layer | Error examples | Appropriate evidence |
| --- | --- | --- |
| **Application/API** | Validation, authentication, internal exception | HTTP response, exception class, request state |
| **Model/provider** | Quota exceeded, unavailable, invalid request, provider timeout | Provider response, request ID, usage/latency |
| **Tool dispatch** | Unknown tool, invalid schema arguments, policy deny | Model tool request, dispatcher decision |
| **Tool execution** | Backend timeout, permission denied, dependency failure | Handler event, backend response, operation ID |
| **RAG/retrieval** | Vector store unavailable, no eligible document, search timeout | Retrieval span, query, document IDs |
| **Memory/context** | Store unavailable, conversation state conflict, context missing | Memory operation event, session metadata |
| **Evaluation** | Oracle unavailable, judge timeout, evidence missing | Evaluation runner, verdict, evaluator trace |
| **Business outcome** | Transaction rejected, still PENDING, postconditions not met | Source of truth and business state |

The model might answer confidently yet report the wrong order status: that is a **quality failure** even though the HTTP request succeeded. Conversely, a user trying to access an order without permission and the system denying it per policy is a safe outcome, not necessarily a quality error.

### 2.2. Error, Timeout, Rate Limit, and Expected Denial

| Outcome | Meaning | Is it a system error? |
| --- | --- | --- |
| **Success** | Operation completed per contract | No |
| **Validation failure** | Input does not satisfy schema/constraints | Usually an input error; classify separately |
| **Business rejection** | Business rules reject the request | Not necessarily |
| **Authorization denial** | Insufficient permissions | May be proper protective behavior |
| **Provider/tool error** | Downstream dependency returns error | Usually an operational error |
| **Timeout** | Deadline expires before a valid result arrives | Usually an operational error against SLO |
| **Rate limited** | Traffic/quota/concurrency limit exceeded | May be a capacity or policy signal |
| **Cancelled** | Work cancelled by request or parent deadline | Depends on reason and contract |
| **Inconclusive** | Insufficient evidence to conclude | Neither automatically PASS nor FAIL |

Do not collapse everything into one `error=true` label. Keep **outcome** for execution result and **verdict** for quality evaluation. A tool can execute successfully while the final answer still FAILS due to fact-checking errors.

## 3. Choose the Right Measurement Unit and Denominator

One user task in a Spring AI application can trigger multiple model calls, tool calls, and retrievals. A retry is a new **attempt** but not necessarily a new **user task**.

| Unit | Example | Question answered |
| --- | --- | --- |
| **HTTP request** | One request to the assistant endpoint | Did the API return an error? |
| **Logical user task** | User asks to check order A123 | Did the user task complete? |
| **Model request** | One call to the model provider | Did the provider error/time out? |
| **Attempt** | One execution including retries | What is the per-try error rate? |
| **Tool call proposal** | Model proposes calling a tool | How often does the model propose tools? |
| **Tool execution** | Dispatcher lets the handler run | Did the tool backend execution fail? |
| **Retrieval** | One document search call | Did the retriever time out or get throttled? |
| **Evaluation case-run** | One dataset case run under one config | Did the evaluator have enough evidence and pass? |
| **Business operation** | One refund operation ID | Did the business operation complete? |

### 3.1. Attempt Error Rate vs. Task Failure Rate

Suppose one user task produces three attempts:

~~~text
Attempt 1: provider timeout
Attempt 2: provider 429 rate limited
Attempt 3: success
Final task: success
~~~

The attempt error/throttle rate shows two unsuccessful tries out of three attempts (specify which category 429 belongs to). The logical task failure rate is 0 because the last try achieved the goal. Task latency and cost still include the time and cost of earlier attempts.

Reporting only task success hides that the provider is overloaded. Reporting only attempt errors can mislead teams into thinking users received no answer. **Both perspectives are needed**.

### 3.2. Numerator and Denominator Must Match

\[
\text{Rate}=\frac{\text{Number of qualifying events}}{\text{Total matching observation units}}
\]

Examples:

- **Model attempt error rate** = model attempts ending in error / total classified model attempts.
- **Tool timeout rate** = timed-out tool executions / tool executions started under the same contract.
- **Task failure rate** = failed logical tasks / completed logical tasks.
- **Rate-limit rejection rate** = requests rejected by limiter / requests evaluated by limiter.

Never divide **tool timeouts** by **user tasks** and call it tool timeout rate. Never divide evaluator PASS counts by model calls. When one case has multiple tool calls, each layer's denominator must reflect that exact level.

### 3.3. Handling In-Flight Requests

A started request that is still in-flight must not be treated as successful. Separate:

- **Started:** attempt has begun.
- **Completed:** attempt reached a final outcome per contract.
- **Timed out:** attempt exceeded its deadline.
- **Cancelled:** attempt was cancelled.
- **In-flight:** current state.
- **Unknown/missing:** insufficient events to determine.

Use Counters for started/completed/timeout and a Gauge for in-flight. When computing ratios, state whether you are using **completed attempts** or **started attempts** and how open attempts in the window are handled.

## 4. Formulas for Error Rate, Timeout Rate, and Throttling Rate

The formulas below are templates; substitute names and denominators matching your system's actual contract.

### 4.1. Per-Attempt Error Rate

\[
\text{Attempt error rate}=\frac{N_\text{error}}{N_\text{classified attempts}}
\]

If timeouts and rate limits are recorded as separate outcomes, decide explicitly whether they are included in total error rate or reported separately:

~~~text
attempt_failure_rate = (error + timeout + cancelled) / classified_attempts
provider_throttle_rate = rate_limited_attempts / provider_attempts
~~~

Do not sum overlapping groups if an attempt both timed out client-side and received a late 429 provider response. Each attempt should have **one primary final outcome**, while secondary signals can be recorded separately.

### 4.2. Task Failure Rate

\[
\text{Task failure rate}=\frac{N_\text{failed logical tasks}}{N_\text{completed logical tasks}}
\]

A task is classified only after reaching success, failure, final deadline, or a terminal contract state. If an asynchronous task runs long, never treat PENDING as success; report **pending age** and completion rate separately.

### 4.3. Timeout Rate

\[
\text{Timeout rate}=\frac{N_\text{timed out attempts}}{N_\text{started attempts eligible for timeout}}
\]

The denominator should cover started attempts that had enough time to reach their deadline. If you include requests started right at the end of the window, they have not had a chance to time out yet, making the timeout rate artificially low. For offline reports, wait for all cases to finish or apply a fixed observation window.

### 4.4. Rate-Limit Rejection Rate

\[
\text{Rate-limit rate}=\frac{N_\text{requests rejected by limiter}}{N_\text{requests evaluated by limiter}}
\]

Distinguish:

- **Application limiter:** limits enforced by your own system.
- **Provider limiter:** limits returned by the model provider or external service.
- **Concurrency limiter:** rejects or delays because concurrent work exceeds a threshold.
- **Token/quota limiter:** exceeds tokens-per-minute, requests-per-minute, or account quota.

A request rejected by the application limiter before calling the provider is not a provider 429. If the two are merged, the team will not know whether to scale internal capacity, adjust provider quotas, or keep protective policies intact.

### 4.5. Retry Amplification

\[
\text{Attempts per logical task}=\frac{\text{Total attempts}}{\text{Logical tasks}}
\]

If the mean jumps from 1.1 to 2.8, the system may be retrying excessively, hitting provider throttling, or timing out. This metric does not diagnose the failure by itself, but catches **retry amplification** driving up latency and cost.

## 5. Timeouts: Defining Deadlines and Measuring the Right Layer

A timeout is not merely "a Timer taking longer than usual." A timeout is **the decision to stop waiting or cancel an operation when a deadline expires**. You must identify which layer owns the deadline.

### 5.1. Common Timeouts

| Timeout | Scope | Example |
| --- | --- | --- |
| Client/request timeout | Caller waiting on application | API gateway closes request after 10 s |
| Application task deadline | Entire assistant task | Task has at most 8 s |
| Model/provider timeout | One model request | Provider call has a 5 s timeout |
| Tool connect timeout | Establishing connection to backend | Connection fails to open within 500 ms |
| Tool read/response timeout | Waiting for response after connect | Backend returns no data within 2 s |
| Retrieval timeout | One RAG search call | Vector store does not reply within 1 s |
| Evaluation timeout | One grading/judge call | Evaluator does not reply within 4 s |
| Business deadline | Business postcondition | Transaction must settle before a separate cutoff |

**A task's deadline must usually be greater than or equal to the budget of its inner steps**, accounting for call counts and overhead. If each model request has an 8 s timeout while the task deadline is 5 s, the request can be cancelled before the provider timeout fires.

### 5.2. Nested Timeouts

~~~mermaid
flowchart TD
    A["Task deadline: 8 s"] --> B["Model request budget: 4 s"]
    B --> C["Tool execution budget: 2 s"]
    C --> D["Backend connect: 300 ms"]
    C --> E["Backend read: 1.5 s"]
    A --> F["Final response assembly"]
~~~

This is an illustrative structure. In real designs, compute **remaining time** before each step; never grant the full timeout again on every retry if that causes the whole task to exceed its deadline. If one step already consumed 6 seconds of an 8-second task, the next step cannot be given another 8 seconds while preserving the end-to-end commitment.

### 5.3. Recording Timeout Duration

If an attempt starts at t=0 and hits a deadline at t=2 s:

- You can record **2 s** in the Timer with `outcome=timeout` if the Timer measures from start until the system declares timeout.
- Increment the timeout Counter by +1.
- Decrement the in-flight Gauge when the work is cancelled/closed in the proper lifecycle.
- If the backend keeps running even after the client timed out, record **orphan/background execution** separately if observable.

Never record **0 ms** just because no response arrived. Never call a timed-out operation successful merely because the server sent a response after the client stopped waiting.

### 5.4. Timeout and Cancellation Are Different

A request may be cancelled because the user closed the page, a parent task hit its deadline, the server shut down, a circuit breaker tripped, or the provider/tool self-cancelled. Not every cancellation is a timeout. Use bounded outcomes like **success, error, timeout, cancelled, rate_limited**; add `cancel_reason` if needed with bounded values.

### 5.5. Timeouts Without a Response and Observability Gaps

If the client times out without an event confirming the server stopped, **you cannot infer the backend did not execute the action**. For write operations, check the operation ID or source-of-truth state before retrying to avoid duplicate side effects. Timeout metrics must connect to idempotency and audits.

## 6. Rate Limiting: Request, Token, and Concurrency Limits

Rate limiting regulates traffic to protect systems, honor quotas, or share resources fairly. In a Spring AI application, limits can appear at the **API gateway**, **application**, **model provider**, **retriever**, or **backend tool**.

### 6.1. Types of Limits

| Limit type | Quantity | Example |
| --- | --- | --- |
| Request rate | Requests per second/minute | 60 requests/minute |
| Token rate | Input/output tokens per minute | Model provider TPM quota |
| Concurrency | Simultaneously running tasks | Max 20 concurrent model calls |
| Tenant/user quota | Usage per tenant or plan | Tenant A gets 10,000 calls/day |
| Resource budget | CPU, connection pool, queue capacity | Vector store query concurrency limit |
| Business quota | Business actions per period | Daily refund request limit |

Do not lump every limit into one `rate_limit` metric. If the provider returns 429 due to TPM, the fix may be shrinking token context or spreading requests; if the app limiter rejects due to concurrency, inspect worker pools, queues, and load; if a tenant exhausted quota, enforce product policy.

### 6.2. HTTP 429 and `Retry-After`

HTTP **429 Too Many Requests** normally indicates the client sent too many requests within a time window. The response may include **Retry-After** suggesting when to try again; its value may be expressed in seconds or an HTTP-date depending on protocol and server.

Identify **who returned 429**:

- The application's API gateway rejected before reaching the service.
- The application limiter rejected the request.
- The model provider returned 429.
- A tool backend or RAG service returned 429.

Record the limiter source as a bounded tag, e.g. **limiter_source=application|provider|retriever|tool_backend**. Never put full URLs, tenant IDs, or arbitrary response bodies into tags.

A 429 can be **expected protective behavior**, not necessarily a code bug. Still, a rising 429 rate remains an operational signal worth alerting on, because users may fail to complete their tasks.

### 6.3. Token Quotas Matter for Models

Model providers may enforce limits by:

- Requests per minute (RPM).
- Tokens per minute (TPM), counting input and output per provider rules.
- Quotas per model, project, organization, or account.
- Concurrent requests or other contract limits.

A long prompt can consume more tokens and hit TPM even when requests/second stay flat. Hence dashboards must view **requests**, **input/output tokens**, **rate-limit responses**, and **model family** together.

If token usage is not returned by the provider, do not treat character-count estimates as exact usage. You may record estimated token count in a separate metric clearly named as estimated, never mixing it with provider-reported usage.

### 6.4. Token Bucket, Fixed Window, and Concurrency Limiters

Limiter algorithms behave differently:

| Mechanism | High-level behavior | Signals to watch |
| --- | --- | --- |
| Fixed window | Counts requests per fixed interval | Requests/window, rejected |
| Sliding window | Computes traffic over a moving window | Request rate, rejected |
| Token bucket | Tokens refill at a rate; requests consume tokens | Available tokens, denied, wait |
| Leaky bucket | Processes at a capped outflow rate | Queue depth, drain rate, overflow |
| Semaphore/concurrency limiter | Caps simultaneous operations | In-flight, permit acquired/denied |

For example, a token bucket holds 100 tokens and refills 10 tokens/second. A burst can drain all 100 tokens rapidly and start rejecting until the bucket refills. Thus a short spike can trigger 429s even when the **1-minute average rate** looks low.

### 6.5. Immediate Rejection vs. Queuing

A rate limiter can:

1. **Reject:** deny immediately, typically returning 429 or an equivalent internal error.
2. **Delay:** hold the request and admit it once quota is available.
3. **Queue:** enqueue waiting for a worker or token.
4. **Degrade:** route to another model/tool or downgrade service level per policy.

Measuring only rejection counts misses wait times and backlogs. If the limiter queues requests, measure **queue wait duration**, **queue depth**, **oldest task age**, and tasks timing out while waiting.

## 7. Retry and Backoff: Controlling Rather Than Amplifying Errors

Retries help ride out transient failures, yet can worsen incidents if many clients retry simultaneously.

### 7.1. Retry Storm

Suppose a provider is overloaded and 1,000 requests all receive 429. If every client retries after exactly 1 second, they launch another wave of 1,000 requests just as quota has still not recovered. This increases:

- Provider attempts.
- Input/output tokens and cost.
- User task completion time.
- In-flight requests and queue depth.
- Timeout rates in upstream layers.

This is **retry amplification** or a retry storm. A dashboard looking only at final task success misses the cost and load pressure caused by retries.

### 7.2. Exponential Backoff and Jitter

A common strategy increases wait time exponentially:

\[
d_n=\min(d_{\max},d_0\times 2^n)
\]

Where `d0` is the initial wait, `n` is retry count, and `dmax` is the upper bound. Add **jitter** (bounded randomness) to prevent synchronized client retries.

When a provider returns a valid `Retry-After`, respect it per provider policy and within the overall deadline. Never retry immediately in a tight loop when the response states quota is not ready.

### 7.3. Do Not Retry Every Error

| Error type | Typically appropriate action |
| --- | --- |
| 429 rate limited | Wait per Retry-After/backoff, check quotas |
| Transient 502/503/504 | Bounded retry if operation is safe |
| Connect reset/transient network | Retry with budget and idempotency |
| 400 invalid request/schema | Fix data or prompt; do not retry blindly |
| 401/403 | Check credentials/permissions; do not keep retrying |
| Business rejection | Follow business rules; usually no auto-retry |
| Timeout on write operation | Check operation state before retrying |
| Model outputs wrong fact | Quality failure; retrying does not guarantee a fix |

For write tools, retrying is safe only with an **idempotency key** or state verification mechanism to prevent duplicate effects. A timeout does not prove the backend never received the command.

### 7.4. Retry Budget

Set limits on:

- Maximum attempts per logical task.
- Total retry time not exceeding task deadline.
- Total tokens/cost consumable by one task.
- Error classes eligible for retry.
- Concurrent retries or retry budget per service/tenant.

Track **attempts per task**, **retry count per task**, **retry success rate**, and **task failure rate** separately. Measuring only provider error rate without retry counts makes it hard to see a small error getting amplified.

## 8. Designing Metrics for Errors, Timeouts, and Rate Limiting

The names below are application custom metric examples. Check equivalent meters already provided by Spring Boot/Spring AI/Micrometer to avoid double recording.

| Logical name | Meter type | Unit/meaning | Suggested bounded tags |
| --- | --- | --- | --- |
| app.ai.request.started | Counter | Logical requests started | component, route_family |
| app.ai.request.completed | Counter | Logical requests reaching final outcome | outcome |
| app.ai.request.duration | Timer | End-to-end duration | outcome |
| app.ai.attempt.completed | Counter | Attempts finished | component, outcome |
| app.ai.attempt.duration | Timer | Duration per attempt | component, outcome |
| app.ai.model.request.failed | Counter | Failed model attempts | model_group, error_class |
| app.ai.model.request.timeout | Counter | Timed-out model attempts | model_group |
| app.ai.tool.execution.failed | Counter | Failed tool executions | tool_family, error_class |
| app.ai.tool.execution.timeout | Counter | Timed-out tool executions | tool_family |
| app.ai.rag.retrieval.timeout | Counter | Timed-out retrievals | source_family |
| app.ai.rate_limit.decision | Counter | Limiter allowed/rejected decisions | limiter_source, limit_type, decision |
| app.ai.provider.rate_limit.response | Counter | Provider rate-limit responses | provider_group, model_group |
| app.ai.retry.attempt | Counter | Retry attempts | component, reason |
| app.ai.retry.per_task | DistributionSummary | Retries per logical task | route_family |
| app.ai.request.inflight | Gauge | Currently processing requests | route_family |
| app.ai.rate_limit.queue.depth | Gauge | Queued requests waiting | limiter_source |
| app.ai.rate_limit.queue.wait | Timer | Quota/queue wait time | limiter_source |

### 8.1. One Attempt Has One Primary Outcome

For a tool attempt, the final outcome might be:

~~~text
success | error | timeout | rate_limited | cancelled
~~~

If a client timeout occurs right as a late 429 response arrives, decide the primary outcome based on how the attempt concluded and record a secondary signal if needed. Never increment two outcome Counters and sum them into a shared denominator as if they were two attempts.

### 8.2. Tags Must Bound Cardinality

You can use:

- component: `model`, `tool`, `retrieval`, `evaluator`.
- error_class: `validation`, `auth`, `transient`, `provider`, `business`, `unknown`.
- outcome: `success`, `error`, `timeout`, `rate_limited`, `cancelled`.
- limiter_source: `application`, `provider`, `retriever`, `tool_backend`.
- limit_type: `rpm`, `tpm`, `concurrency`, `tenant_quota`, `queue_capacity`.
- model_group/tool_family: managed groups.

Never use raw prompts, `user_id`, tenant ID, order ID, conversation ID, trace ID, provider request ID, or exception messages as metric tags. Individual details belong in access-controlled traces/logs; metrics are for aggregation.

### 8.3. Do Not Double-Count Between Timer and Counter

A Timer already provides sample count. If you only need tool execution count and duration, a Timer may suffice. Create a separate Counter when it represents a different event, such as **model proposed tool**, **dispatcher denied**, **provider returned 429**, or **verified business outcome**.

`request.started` and `request.completed` Counters can be useful to track lifecycles, provided you define clearly when a request counts as started and completed. Update the in-flight Gauge along the full lifecycle, including error/cancel branches.

## 9. Java Micrometer Example: Recording Attempts, Timeouts, Rate Limits, and Retries

The example below builds a recorder at the application's observation boundary. It does not decide retries itself, nor replace the model provider or tool dispatcher. Callers supply the **classified outcome**, actual duration, and rate-limiter decisions.

~~~java
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class AiFailureMeters {

    public enum Outcome {
        SUCCESS, ERROR, TIMEOUT, RATE_LIMITED, CANCELLED
    }

    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();

    public AiFailureMeters(MeterRegistry registry) {
        this.registry = registry;

        Gauge.builder("app.ai.request.inflight",
                        inFlight, AtomicInteger::get)
                .description("Logical requests currently in progress")
                .baseUnit("requests")
                .register(registry);
    }

    private static String component(String raw) {
        return switch (raw) {
            case "model", "tool", "retrieval", "evaluator" -> raw;
            default -> "other";
        };
    }

    private static String limiterSource(String raw) {
        return switch (raw) {
            case "application", "provider",
                    "retriever", "tool_backend" -> raw;
            default -> "other";
        };
    }

    private static String limitType(String raw) {
        return switch (raw) {
            case "rpm", "tpm", "concurrency",
                    "tenant_quota", "queue_capacity" -> raw;
            default -> "other";
        };
    }

    // One sample per completed attempt.
    // Timer count can serve as the denominator for attempt-level rates.
    public void recordAttemptResult(
            String rawComponent,
            Outcome outcome,
            Duration elapsed
    ) {
        String part = component(rawComponent);
        String result = outcome.name().toLowerCase(Locale.ROOT);

        Timer.builder("app.ai.attempt.duration")
                .description("Duration of a completed component attempt")
                .tag("component", part)
                .tag("outcome", result)
                .register(registry)
                .record(elapsed);

        Counter.builder("app.ai.attempt.completed")
                .description("Completed attempts by component and outcome")
                .baseUnit("attempts")
                .tag("component", part)
                .tag("outcome", result)
                .register(registry)
                .increment();
    }

    // Record one limiter decision; denominator includes both allowed and rejected.
    public void recordLimiterDecision(
            String rawSource,
            String rawLimitType,
            boolean rejected
    ) {
        Counter.builder("app.ai.rate_limit.decision")
                .description("Rate limiter decisions")
                .baseUnit("decisions")
                .tag("limiter_source", limiterSource(rawSource))
                .tag("limit_type", limitType(rawLimitType))
                .tag("decision", rejected ? "rejected" : "allowed")
                .register(registry)
                .increment();
    }

    public void recordRetry(String rawComponent, String reason) {
        String part = component(rawComponent);
        String retryReason = switch (reason) {
            case "timeout", "rate_limited", "transient_error" -> reason;
            default -> "other";
        };

        Counter.builder("app.ai.retry.attempt")
                .description("Additional attempts caused by retry policy")
                .baseUnit("attempts")
                .tag("component", part)
                .tag("reason", retryReason)
                .register(registry)
                .increment();
    }

    public <T> T observeLogicalRequest(Callable<T> operation)
            throws Exception {
        inFlight.incrementAndGet();
        try {
            return operation.call();
        } finally {
            inFlight.decrementAndGet();
        }
    }

    public int currentInFlight() {
        return inFlight.get();
    }
}
~~~

### 9.1. Calling the Recorder at the Right Boundary

~~~java
import java.time.Duration;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
var meters = new AiFailureMeters(registry);

// Model request ended due to provider timeout after 4 seconds.
meters.recordAttemptResult(
        "model",
        AiFailureMeters.Outcome.TIMEOUT,
        Duration.ofSeconds(4));

// Provider rate limit is a distinct outcome.
meters.recordAttemptResult(
        "model",
        AiFailureMeters.Outcome.RATE_LIMITED,
        Duration.ofMillis(40));

// Retry recorded as an additional attempt, not a new task.
meters.recordRetry("model", "rate_limited");

// Application limiter evaluated and rejected the request.
meters.recordLimiterDecision(
        "application", "concurrency", true);

// Another request was allowed by the limiter.
meters.recordLimiterDecision(
        "application", "concurrency", false);
~~~

**Important notes:**

- If the limiter rejects a request before any model/tool attempt happens, record **limiter decision**; do not create a fake model attempt.
- If the provider returns 429, record attempt outcome **RATE_LIMITED** and a provider limiter signal if needed. Never treat it as the application limiter.
- Each completed attempt records one Timer and one Counter for the same event; these two meters intentionally serve different query patterns. If you only need counts, the Timer already provides `count` and the Counter can be omitted.
- In-flight requests decrement in `finally`. For asynchronous tasks, decrement only when the `Future`/`Publisher` or worker actually finishes per contract.
- In practice, normalize outcome/error taxonomy in a single layer; never use arbitrary exception messages as tags.

### 9.2. Why Not Record User ID and Provider Request ID Directly?

Metrics are for aggregation. If every user or request creates a distinct label, time-series counts explode quickly. Use tags like **component, outcome, limiter_source, limit_type**; keep **trace ID, provider request ID, conversation ID, and operation ID** in access-controlled traces/logs/audits.

## 10. PromQL for Error Rate, Timeout, and Rate Limiting

The queries below use **hypothetical** series names following common Micrometer Prometheus conventions. Actual names depend on base unit, registry, exporter, and version; inspect the scrape endpoint before using them.

### 10.1. Attempt Error Rate

Suppose the Counter exports to a series like **app_ai_attempt_completed_attempts_total**:

~~~promql
sum(rate(
  app_ai_attempt_completed_attempts_total{
    outcome=~"error|timeout|rate_limited|cancelled"
  }[5m]
))
/
sum(rate(
  app_ai_attempt_completed_attempts_total[5m]
))
~~~

The result is the fraction of attempts ending with an unsuccessful outcome in a 5-minute window. If the business treats `rate_limited` as a separate signal excluded from the error budget, omit it from the error rate expression while keeping a dedicated throttling panel.

### 10.2. Timeout Rate by Component

~~~promql
sum by (component) (
  rate(app_ai_attempt_completed_attempts_total{outcome="timeout"}[5m])
)
/
sum by (component) (
  rate(app_ai_attempt_completed_attempts_total[5m])
)
~~~

Both numerator and denominator count **completed attempts**. If you want the timeout rate across all started attempts, you need a `started` metric and must handle attempts still in-flight or not yet at their deadline. Never mix the two denominators.

### 10.3. Task Failure Rate

If the application has a separate Counter for logical requests with an `outcome` tag:

~~~promql
sum(rate(
  app_ai_request_completed_requests_total{
    outcome=~"error|timeout|rate_limited|cancelled"
  }[5m]
))
/
sum(rate(
  app_ai_request_completed_requests_total[5m]
))
~~~

This is the **task-level unsuccessful rate**, not the attempt-level error rate. The example treats `error`, `timeout`, `rate_limited`, and `cancelled` as unsuccessful outcomes; adjust the outcome set per SLOs and product policy. One task may have many attempts yet only one final outcome.

### 10.4. Rate-Limit Rejection Rate

With a limiter decision metric having `allowed`/`rejected` values:

~~~promql
sum(rate(
  app_ai_rate_limit_decision_decisions_total{decision="rejected"}[5m]
))
/
sum(rate(
  app_ai_rate_limit_decision_decisions_total[5m]
))
~~~

Broken down by source:

~~~promql
sum by (limiter_source, limit_type) (
  rate(app_ai_rate_limit_decision_decisions_total{
    decision="rejected"
  }[5m])
)
/
sum by (limiter_source, limit_type) (
  rate(app_ai_rate_limit_decision_decisions_total[5m])
)
~~~

This is the rejection ratio among decisions recorded by the limiter. Provider HTTP 429 may require a separate Counter if it does not pass through the same application limiter decision hook.

### 10.5. Retry Amplification

Suppose you have **app_ai_request_started_requests_total** and **app_ai_retry_attempt_attempts_total** Counters:

~~~promql
sum(rate(app_ai_retry_attempt_attempts_total[5m]))
/
sum(rate(app_ai_request_started_requests_total[5m]))
~~~

The result is **retry attempts per started logical request** in the window. It is not the task failure rate. Ensure the retry metric counts only **additional attempts**, not the initial attempt.

### 10.6. In-Flight Requests

~~~promql
sum(app_ai_request_inflight_requests)
~~~

This Gauge is the number of logical requests processing at scrape time. If queue depth rises alongside timeout rate, the system may be overloaded or a dependency slow. Still, a Gauge does not tell you how many requests finished within the window.

### 10.7. Error Budget per SLO

Suppose the SLO requires **99% of logical requests** to finish successfully. A success ratio expression:

~~~promql
sum(rate(
  app_ai_request_completed_requests_total{outcome="success"}[5m]
))
/
sum(rate(
  app_ai_request_completed_requests_total[5m]
))
~~~

The error ratio is **1 - success ratio** if all final outcomes are completely classified. Decide whether business rejections, expected denials, and rate limits belong in the denominator/error budget; this rule depends on the product contract.

### 10.8. Handling Zero Denominators

In a window with zero requests, `rate` may return no data or division becomes undefined. Dashboards should display **N/A/no traffic**, rather than defaulting error rate=0% or success rate=100%. Zero traffic does not prove the system is healthy.

## 11. Designing Meaningful Alerts

A good alert tells you **what is breaking, at which layer, how severe the impact is, and where to look**. Do not send generic "high error rate" alerts without specifying denominators and error groups.

### 11.1. Alert Groups to Separate

| Alert | Signal | What to investigate |
| --- | --- | --- |
| Logical task failures rising | Task failure rate | Users are failing to complete tasks |
| Model provider errors rising | Model attempt error rate | Provider, credentials, request schema, or network |
| Model timeouts rising | Model timeout rate + model latency | Slow provider, large prompt/tokens, mismatched deadline |
| Tool timeouts rising | Tool timeout by `tool_family` | Specific backend/tool or connection pool |
| Retrieval timeouts rising | Retrieval timeout + queue | Vector store, index, network, or overload |
| Provider throttling rising | Provider 429 rate + token usage | RPM/TPM quota or load distribution |
| App limiter rejections rising | Application limiter decision | Capacity, concurrency policy, or burst traffic |
| Retry amplification rising | Retries/logical task | Retry storm and rising cost |
| In-flight/queue rising steadily | Gauge + oldest age | Backlog, insufficient workers, or hung dependency |
| Quality failures rising | Oracle FAIL, fact checking, relevance | Wrong answers despite requests succeeding technically |

### 11.2. Do Not Alert on a Single Sample

A single timeout in a low-traffic test environment may not warrant paging. A spike in 429 rate over a few minutes across thousands of requests can be severe. Alerts should consider:

- **Rate** and **absolute volume**.
- Minimum sample size.
- Duration the condition persists.
- Criticality of the component/route.
- Remaining error budget and user impact.
- Whether a deploy or quota change occurred nearby.

For example: alert when model timeout rate exceeds 5% for 10 minutes **and** there are at least 50 attempts. This is only an example; thresholds must be chosen per SLO, actual load, and application risk level.

### 11.3. Error Budget and Rate-Limit Policy

If the SLO is 99% task success, the error budget is 1% of logical tasks over the evaluation window. Yet an application limiter might reject per policy to protect the system. The product team must decide:

- Does a request rejected by the limiter count as a **bad event** against the user SLO?
- Does a request exceeding a tenant's exhausted plan quota count as a service error?
- Do provider 429s count toward overall system reliability?
- If a request is denied per policy with a clear explanation to the user, is it considered a completed task per contract?

There is no universal answer across all products. What is mandatory is **defining upfront and staying consistent**; never drop inconvenient failures from the denominator just to make dashboards look greener.

## 12. Retry, Backoff, and Deadlines in a Spring AI Pipeline

A pipeline can call the model multiple times: the model requests a tool, the tool transiently fails, the system retries the tool, then the model continues synthesizing. Retries must stay within the task's **time, attempt, and cost budgets**.

### 12.1. Retry Budgets Must Deduct from the Overall Deadline

Example 8-second task deadline:

~~~text
Task deadline: 8 s
  Model request 1: 1.2 s
  Tool attempt 1: 2.0 s (timeout)
  Backoff: 0.5 s
  Tool attempt 2: 1.0 s (success)
  Model request 2: 1.4 s
  Response assembly: 0.3 s
Total: 6.4 s
Remaining: 1.6 s
~~~

If the next step requires 3 seconds, the task no longer has enough budget. Do not grant the full timeout again on each retry; compute **remaining deadline** before every attempt.

### 12.2. Exponential Backoff and Jitter

\[
d_n=\min(d_{\max},d_0\times 2^n)
\]

Jitter adds bounded random variation so clients do not retry in lockstep. When the provider returns **Retry-After**, honor valid values per policy and remaining deadline; never retry sooner just because internal backoff is smaller.

### 12.3. Do Not Retry Every Error

| Error type | Typically appropriate action |
| --- | --- |
| 429 rate limited | Wait per Retry-After/backoff, check RPM/TPM/quota |
| Transient 502/503/504 | Bounded retry if operation is safe |
| Network reset/transient | Retry with budget and idempotency |
| 400 invalid request/schema | Fix input/schema/prompt; do not retry blindly |
| 401/403 | Check credentials/permissions; do not keep retrying |
| Business rejection | Follow business rules; usually no auto-retry |
| Timeout on write operation | Check operation state before retrying |
| Model answers wrong fact | Quality failure; retrying does not guarantee a fix |

### 12.4. Idempotency for Write Tools

An order cancellation or refund command might have been accepted by the backend while the response got lost. If the client retries without an idempotency key, the backend may execute two side effects. Before retrying:

1. Preserve an operation ID or idempotency key across attempts.
2. Query source-of-truth state if the prior outcome is unknown.
3. Retry only when the operation can execute safely per contract.
4. Distinguish **request accepted**, **operation pending**, and **verified completed**.
5. Record duplicate effects if they happen, not just HTTP errors.

### 12.5. Retries Must Not Mask Quality Errors

If the model chooses the wrong tool or gives an ungrounded answer, re-running the model repeatedly raises cost without fixing the root cause. Set separate metrics for model turns, tool attempts, retries, and retrievals per logical task; measure PASS rate after retries, cost, and latency per verified success.

## 13. Connecting Metrics with Spring AI: Model, Tool, RAG, and Evaluator

Spring AI has abstractions for `ChatClient`, models, tool calling, and data components; instrumentation can integrate via the Micrometer Observation ecosystem. However, **exact observation names, tags, and measurement scopes depend on version and configuration**. Custom metrics in this lesson are application examples, not a default list.

### 13.1. Model/Provider

Track attempts, outcomes, provider errors, timeouts by model group, rate-limit responses (especially 429), input/output token usage when reliably reported by the provider, and model latency.

If a model request fails, record the provider response/error class in a span or access-controlled log. Never store raw API keys, private prompts, or sensitive responses in metric labels.

### 13.2. Tool Calling

Distinguish three events:

1. **Proposed:** model proposes calling a tool.
2. **Dispatched/denied:** policy/dispatcher allows or denies it.
3. **Executed:** handler actually runs and returns a result.

A tool call denied by permissions is not a tool execution timeout. A successful tool execution does not prove the business operation completed. Place Timers on the handler, and separate Counters for dispatch decisions, timeouts, permission denials, and verified outcomes according to their distinct semantics.

### 13.3. RAG/Retrieval

Track retrieval attempts, timeouts, and dependency errors; rate limits from the vector store/search provider; documents/chunks returned; retrieval latency and queue wait; plus relevance, source freshness, groundedness, and fact checking at the evaluator layer.

**No result** is not automatically a retrieval error. There might genuinely be no matching document. Distinguish valid empty results from query errors or unavailable sources.

### 13.4. Evaluation Runner

The oracle/judge is also a dependency that can fail or time out. Never mark a **quality FAIL** merely because the evaluator failed to return a result; that should be **INCONCLUSIVE/EVALUATOR_ERROR** per contract.

Record completed case-runs by verdict, evaluator errors/timeouts, graded claims vs. claims lacking evidence, and evaluator time/cost if using a model judge. Dataset version, rubric version, and evaluator version belong in run metadata, not unbounded metric tags.

## 14. Incident Diagnosis Example

After deploying a new prompt, users report the assistant occasionally stops answering. The dashboard shows:

| Metric | Before deploy | After deploy |
| --- | ---: | ---: |
| Logical task failure rate | 1.2% | 6.8% |
| Model attempt timeout rate | 0.5% | 1.0% |
| Provider 429 rate | 0.2% | 4.5% |
| Tool timeout rate | 0.8% | 0.9% |
| Attempts/logical task | 1.08 | 1.75 |
| Input tokens/model request | 900 | 1,650 |
| Verified task success | 96.5% | 91.0% |

**What can be inferred:** tool timeouts stayed nearly flat; provider 429s and retry amplification rose; input tokens per model request climbed. This points toward checking TPM/RPM quotas, context size, and model call counts. The table does not yet prove the prompt is the sole cause.

### Investigation Workflow

1. Split errors by model/provider, tool, retrieval, and application limiter.
2. Check if provider 429s come with `Retry-After` and which model/token group is affected.
3. Open traces of failing tasks to count model turns, tool calls, and retries.
4. Compare input tokens and context documents between the two prompts.
5. Check whether task deadlines are being burned by backoff/retries.
6. Verify the evaluator had sufficient evidence; do not fold evaluator timeouts into quality FAIL.
7. Re-run the same dataset/fixtures with the before and after prompt versions, under comparable model/provider quotas if possible.
8. Evaluate task success, fact checking, latency, and cost per verified success before deciding.

### Another Scenario: App Limiter Rejects Rise While Provider 429s Drop

This can indicate **the application limiter is protecting the provider better**. If task success and user latency still meet SLOs, that may be desirable behavior. If task failures rise because requests get rejected, product must decide whether queuing, capacity, or per-tenant quotas need adjustment.

Do not conclude the system degraded merely because limiter rejections rose; read **policy outcome**, **task success**, and **user impact** together.

## 15. Dashboards and Runbooks: Reading Signals in Order

A dashboard for a Spring AI application should separate **traffic**, **errors**, **deadlines**, **rate limits**, **quality**, and **cost**. Do not throw every metric onto one panel and only glance at red/green colors.

### 15.1. Recommended Panels

| Group | Metrics | Question |
| --- | --- | --- |
| Traffic | Logical requests/s, model attempts/s, tool executions/s | At which layer did load increase? |
| Reliability | Task failure rate, attempt error rate | Are users failing or only individual attempts? |
| Timeout | Timeout rate by model/tool/retrieval | Which dependency or deadline is failing? |
| Rate limiting | Application rejects, provider 429s, RPM/TPM | Who is enforcing limits and which quota? |
| Retry | Attempts/task, retries/task, retry success | Are retries helping or amplifying? |
| Concurrency | In-flight, queue depth, oldest age | Is there a backlog or hung worker? |
| Latency | p50/p95 by component and end-to-end | Which component is slow? |
| Quality | Verified task success, fact-check, relevance | Are tasks actually accurate? |
| Cost | Tokens/task, cost/verified success | Are retries and prompts inflating cost? |
| Coverage | Unknown/inconclusive, missing telemetry | Is there enough data to conclude? |

### 15.2. Investigation Order When an Alert Fires

1. **Identify impact:** are task failures, timeouts, rate limits, or quality FAILs rising?
2. **Identify layer:** model/provider, application limiter, tool backend, retriever, or evaluator?
3. **Check denominator:** did traffic, case mix, retry policy, or coverage shift?
4. **Check timing:** was there a prompt/model deploy, quota change, traffic burst, or backend incident?
5. **Open representative traces:** one failed case, one slow case, and one case that succeeded after retry.
6. **Cross-check source of truth:** did the tool execute, and did the business operation complete?
7. **Take evidence-based action:** trim context, adjust retry budget, queue, quota, timeout, or roll back.

### 15.3. Short Runbook for Rising Provider 429s

When provider 429s rise:

- Check which model group and whether RPM, TPM, or another quota was hit if the provider signals it.
- Inspect input/output tokens/request and model calls/task.
- Check `Retry-After` and retry attempts; verify backoff has jitter and fits within task deadlines.
- Check whether multiple instances share one quota without sharing limiter state.
- Check task failure rate, p95, and cost per verified success.
- If needed, reduce context or concurrency, balance load, queue, or use a fallback model per defined policy.

### 15.4. Short Runbook for Rising Timeouts

When timeouts rise:

- Separate client, task, model, tool, retrieval, and evaluator timeouts.
- Inspect Timers by component and outcome; verify timeouts are not excluded from success histograms.
- Check in-flight, queue depth, connection pools, and oldest age.
- Open a slow case's trace to find the first span exceeding budget.
- Verify whether the backend keeps running after client timeout.
- For write operations, check the operation ID before retrying.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mixing attempt errors and task failures | Unclear whether users got results | Report both levels separately |
| Using user tasks as denominator for tool timeouts | Mismatched units in ratio | Use tool executions/attempts |
| Ignoring in-flight requests | Artificially low error rate | Define started/completed and deadlines |
| Recording 429 as a generic provider error | Loses quota/throttling signal | Separate `rate_limited` and `limiter_source` |
| Merging app limiter with provider 429 | Misdiagnoses the component | Tag limiter source separately |
| Retrying immediately after 429 | Retry storm and higher load | Backoff, jitter, `Retry-After` |
| Retrying 400/403 errors | Wastes cost without chance of success | Classify retryable errors |
| Retrying non-idempotent write operations | Duplicate side effects | Idempotency key and state check |
| Recording Timer only on success | Fake healthy p95 as timeouts rise | Record error/timeout outcomes too |
| Recording timeout as 0 ms | Artificially low latency | Record time up to deadline |
| Grading evaluator timeout as quality FAIL | Misclassifies quality | `INCONCLUSIVE`/`EVALUATOR_ERROR` |
| Treating HTTP 200 as business completed | Fake verified success | Verify backend postconditions |
| Using raw exception message as tag | High cardinality, data leakage | Map to bounded `error_class` |
| Not measuring retry attempts | Misses amplification | Retry counter and attempts/task |
| Watching only provider error rate | Misses app rejections and user impact | Track task-level SLIs too |
| Not separating timeouts by component | Cannot locate slow dependency | Per-component Timer/counter |

## 17. Testing Metrics and Error Policies

Metrics for errors, timeouts, and rate limits must be tested alongside execution behavior. Checking merely that a Counter exists is not enough; verify **each event increments exactly once, with the right labels and denominator**.

### 17.1. Minimum Test Suite

| Case | Scenario | Expected metric result |
| --- | --- | --- |
| Success attempt | Model/tool completes | Timer + Counter `outcome=success` |
| Provider error | Provider returns error | `outcome=error`, matching error class |
| Timeout | Attempt hits 2 s deadline | `outcome=timeout`, duration approx. 2 s |
| Provider 429 | Provider returns rate limit | `outcome=rate_limited` and provider signal |
| App limiter reject | Limiter blocks before provider | `decision=rejected`, no fake provider attempt |
| Limiter allow | Limiter admits | `decision=allowed` |
| Retry | One extra attempt | Retry counter increments; logical task stays one |
| Retry success | Later attempt succeeds | Attempt errors and task outcome reported separately |
| Cancelled by user | User cancels explicitly | `outcome=cancelled`, not merged with timeout |
| Evaluator unavailable | Judge returns no result | `INCONCLUSIVE`/`EVALUATOR_ERROR` |
| Tool write timeout | Response lost after backend accepted | Check operation state before retry |
| Gauge lifecycle | Request throws exception | In-flight decrements in `finally` |

### 17.2. Testing with `SimpleMeterRegistry`

The example below verifies a timeout attempt is recorded as one sample and one event:

~~~java
import java.time.Duration;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
var meters = new AiFailureMeters(registry);

meters.recordAttemptResult(
        "model",
        AiFailureMeters.Outcome.TIMEOUT,
        Duration.ofSeconds(2));

var timer = registry.find("app.ai.attempt.duration")
        .tag("component", "model")
        .tag("outcome", "timeout")
        .timer();

var counter = registry.find("app.ai.attempt.completed")
        .tag("component", "model")
        .tag("outcome", "timeout")
        .counter();

if (timer == null || timer.count() != 1) {
    throw new AssertionError("Expected one timeout Timer sample");
}
if (counter == null || counter.count() != 1.0) {
    throw new AssertionError("Expected one timeout event");
}
~~~

This test verifies data inside the Micrometer registry. If you need to verify Prometheus series, use a Prometheus registry or scrape endpoint and assert actual names/labels.

### 17.3. Testing That Retries Do Not Inflate Task Count

For a logical task with two failed attempts and a third successful attempt:

- Attempt counter has three outcomes.
- Retry counter increments by two (assuming the first attempt is not counted as a retry).
- Logical request completed counter increments by one with `outcome=success`.
- Task failure rate does not rise.
- Attempt error/throttle rate still reflects the two unsuccessful attempts.
- Task duration and cost include retries and backoff.

This is a critical test to prevent dashboards from conflating **one task** with **three attempts**.

### 17.4. Testing That Timeouts Do Not Create False Success

Simulate a tool timing out while the backend still finishes late. The test suite must verify:

1. The client attempt is classified as `timeout` per its deadline.
2. Backend state is checked via operation ID.
3. No duplicate write command is sent if state is unknown and idempotency is absent.
4. If the backend finishes late, late completion is recorded separately.
5. The user response does not claim completion before evidence exists.

## 18. Hands-On Exercise

**Context:** A Spring AI assistant has a model provider, an order lookup tool, a refund request tool, a policy retriever, and a fact-checking evaluator. After traffic increases, users report requests sometimes get rejected or wait too long.

### Part A — Classify Events

1. A model request returns 429 with `Retry-After`.
2. The application limiter rejects due to exceeded concurrency threshold.
3. The order lookup tool times out after 2 seconds.
4. The refund tool returns ACCEPTED while status remains PENDING.
5. The evaluator times out so groundedness cannot be graded.
6. A user lacks permission to view another tenant's order.

For each case, document **component, outcome, error class, whether it is timeout/rate limit, evidence source, and impact on the logical task**.

### Part B — Compute Ratios

In one observation window:

- 1,000 model attempts: 30 error, 40 timeout, 50 provider 429, 880 success.
- 400 logical tasks: 20 failure, 370 success, 10 inconclusive.
- 500 application limiter decisions: 35 rejected, 465 allowed.
- 200 tool attempts: 10 timeout, 5 error, 185 success.

Compute:

1. Attempt failure rate if defined as error + timeout, excluding 429.
2. Provider throttle rate.
3. Logical task failure rate on conclusive tasks.
4. Task coverage.
5. Application limiter rejection rate.
6. Tool timeout rate.

**Quick check answers:**

- Attempt failure rate = (30 + 40) / 1,000 = **7%**.
- Provider throttle rate = 50 / 1,000 = **5%**.
- Task failure rate on conclusive cases = 20 / (20 + 370) ≈ **5.13%**.
- Task coverage = (20 + 370) / 400 = **97.5%**.
- Application limiter rejection rate = 35 / 500 = **7%**.
- Tool timeout rate = 10 / 200 = **5%**.

These results assume outcome groups are non-overlapping and each attempt/task is classified exactly once.

### Part C — Design and Verify Metrics

1. Create Counters for attempt outcomes, retry attempts, limiter decisions, and logical task outcomes.
2. Create Timers for model/tool/retrieval attempts, recording error branches too.
3. Create Gauges for in-flight requests and queue depth.
4. Use bounded tags for `component`, `outcome`, `limiter_source`, and `limit_type`.
5. Write PromQL for attempt error rate, timeout rate, provider throttle, app limiter rejection, and retries/task.
6. Test zero denominators, counter resets, and still in-flight requests.

### Part D — Incident Analysis and Proposals

1. Suppose provider 429s rise after a prompt increases input tokens by 60%. Identify which traces and metrics to inspect.
2. Suppose app limiter rejections rise while provider 429s drop. Assess whether this is improved protection or degraded user experience.
3. Suppose tool timeouts drop while task failures rise. Identify which other layers could be causing failures.
4. Propose a retry budget, backoff, jitter, and deadline for an 8-second task.
5. For the refund tool, describe how to use operation ID/idempotency to prevent duplicate effects after a timeout.
6. Write an alert conditioned on rate, minimum sample size, and persistence duration.

### Self-Check Questions

- How does attempt-level error rate differ from task failure rate?
- Why can a task succeed even after two failed attempts?
- How should the timeout-rate denominator handle requests started near the end of the window?
- How does a 429 from the application limiter differ from a 429 from the provider?
- Why can TPM be hit even when requests per second do not increase?
- When should you queue instead of rejecting immediately?
- Why do `Retry-After` and jitter help mitigate retry storms?
- Which errors should never be retried automatically?
- Why must a write tool timeout check operation state?
- Why must an evaluator timeout not be graded as a quality FAIL?
- Why measure both attempt errors and verified task outcomes?
- Which metrics help detect that retries are inflating cost and latency?

## 19. Key Takeaways

1. **Define errors by layer and contract.** HTTP errors, provider errors, tool errors, business rejections, and quality failures are not synonymous.
2. **Separate attempt-level and task-level metrics.** One task can contain multiple attempts, retries, model calls, and tool executions.
3. **Denominators must match the unit of observation.** Divide tool timeouts by tool attempts; divide task failures by completed logical tasks.
4. **Timeouts require clear deadlines.** Distinguish model, tool, retrieval, request, and business completion; never record timeouts as 0 ms.
5. **Rate limiting has multiple sources.** Application limiter, provider 429, RPM, TPM, concurrency, and tenant quotas must be measured separately.
6. **Retries can amplify incidents.** Use backoff, jitter, `Retry-After`, retry budgets, and idempotency.
7. **Counters, Timers, and Gauges complement one another.** Count outcomes, measure duration, and read in-flight state; never double-count one event.
8. **Never let metric tags grow unbounded.** Use bounded `component`/`outcome`/`error_class`; keep IDs and detailed content in access-controlled traces/logs.
9. **Quality and reliability must be viewed together.** A model request can succeed technically while the answer fails fact checking; evaluator timeout is inconclusive.
10. **Alerts must reflect user impact.** Read error rates, timeouts, throttling, retries, latency, coverage, verified success, and cost together.

## References

- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): event counting and how to use Counters.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, count, and total time.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): instantaneous state and object lifecycle.
- [Micrometer Reference — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus registry and exporting.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing `ChatClient`, models, and tools.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry` and metrics endpoints.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and query functions.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): retry policies, attempt counts, and intervals.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter): rate limiting and permit wait duration.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, retries, and response headers.

**Version note:** observation names, timeout/retry APIs, provider error mappings, and built-in metrics may vary across Spring AI, Spring Boot, Micrometer, and provider versions. `app.ai` names in this lesson are self-designed examples; when implementing, check actual metrics, business contracts, and quota policies of the services in use.
