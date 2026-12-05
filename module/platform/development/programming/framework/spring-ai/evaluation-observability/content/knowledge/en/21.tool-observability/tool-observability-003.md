# Tracking Tool Name, Duration, and Errors

A Spring AI assistant receives a request: **"Check the status of order DH-204 and create a support ticket only if the delivery failed."** The model calls `lookup_order`, then possibly `create_support_ticket`, and finally writes an answer. If the system is slow or answers incorrectly, a "tool called" record is not enough. Operators need to know **which specific tool executed**, **how long each execution took**, **at which stage an error occurred**, and **whether the agent handled the result properly**.

This lesson belongs to the **Tool Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims at evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling testing; while using metrics, traces, cost, and latency to detect causes of degradation when changing prompts, models, or pipelines. The focus of this lesson is **tracking tool name, duration, and errors on each execution**, thereby designing dashboards and investigation workflows accurate enough to support quality evaluation.

> **Core principle:** the tool name must be a **canonical identifier**, duration must have **clear measurement boundaries**, and errors must be **classified by nature**. "Callback ran successfully" **is not synonymous** with "the agent made the right business decision".

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the differences between **model tool call proposal**, **dispatch**, **callback attempt**, **logical operation**, and **tool result**.
2. Design a canonical `tool.name` field and distinguish it from model-generated names, display descriptions, Java method names, and business IDs.
3. Set duration measurement boundaries; use timers/observations to monitor **p50, p95, p99**, timeouts, and end-to-end times.
4. Classify **success, business rejection, validation error, dependency error, timeout, cancellation**, and unknown errors.
5. Measure metrics by **callback attempts** and by **logical operations** without counting retries as new business requests.
6. Use Micrometer `Observation` and `@Tool` methods in Spring AI to record tool name, outcome, duration, and exceptions in a controlled way.
7. Avoid high-cardinality metric tags, leaking arguments, tool results, and exception messages.
8. Connect metrics with traces, human labels, and rule checks to diagnose incidents or regressions in a tool-calling agent.

## 2. Which Unit Is Being Observed?

Spring AI can declare tools via `@Tool`, `ToolCallback`, or integration approaches corresponding to the framework version. A tool call typically passes through these stages:

```mermaid
flowchart TD
    U["User request"] --> M["Model request"]
    M --> P["Model proposes tool name + arguments"]
    P --> D{"Dispatch: resolve and validate"}
    D -->|Invalid| REJ["Dispatch rejected"]
    D -->|Valid| S["Start callback attempt"]
    S --> C["Callback / dependent service"]
    C --> O{"End attempt"}
    O -->|Valid response| R["Tool result sent back to model"]
    O -->|Error or cancelled| E["Error outcome / retry / stop"]
    R --> NEXT["Model continues / final answer"]
```

This is a **logical** diagram, not a guarantee that every Spring AI version emits spans matching this exact shape.

| Unit | Meaning | Denominator to use |
|---|---|---|
| **Application request** | One user request or agent task | Number of user/task runs |
| **Model tool proposal** | One tool call request suggested by the model | Number of structured proposals |
| **Dispatch attempt** | Resolving tool, converting/validating arguments, checking permissions | Number of dispatches |
| **Callback attempt** | One time tool code is actually executed | Number of started attempts |
| **Logical operation** | One business goal that may span multiple retries | Number of business operations |
| **Tool result message** | Result/error fed back into the model conversation loop | Number of result messages |

For example, the model proposes `lookup_order` with invalid argument types and is rejected **before the callback**: there is one proposal and one dispatch rejection, yet **zero callback attempts**. If a callback calls an API that times out and is retried, there can be **one proposal and two callback attempts**.

These units must be agreed upon before naming metrics. If a dashboard uses "tool calls" for both proposals and executions, the success rate will have an unreliable denominator.

### 2.1. Requested Tool Differs from Executed Tool

Consider a sequence:

```text
Model output:
  name = "lookup_order"
  arguments = {"orderId":"DH-204"}

Tool registry:
  canonical name = "lookup_order"
  implementation = OrderTools.lookupOrder

Callback:
  lookupOrder("DH-204") -> {"deliveryStatus":"DELIVERED"}
```

The **model-suggested name** is input to the dispatcher. The **canonical tool name** comes from the application-managed registry/definition. Never put an arbitrary model-generated string into a metric tag when resolution fails.

## 3. Tracking Tool Name: Canonical Name Instead of Free-Form Strings

Name is the most important filter dimension in a tool observability dashboard. If `lookup_order` is slow and `create_support_ticket` has errors, you must analyze each group without creating thousands of name variants.

### 3.1. Which Names Should Be Used?

| Field | Example | Trusted source | Usage |
|---|---|---|---|
| `tool.name` | `lookup_order` | Registered registry/tool definition | **Metric tag** if finite |
| `tool.version` | `v2` | Application config/schema version | Controlled tag, logs/traces |
| `tool.kind` | `read` or `write` | Application-declared metadata | Useful aggregation tag |
| `java.method` | `OrderTools.lookupOrder` | Runtime code/trace | Diagnostic detail if needed |
| `proposedToolName` | `lookup_order_vip_free_text` | Model response | Do not put directly into metric tags |
| `tool_call_id` | `call-abc` | Model structured metadata if present | Logs/traces, not a metric tag |
| `callbackInvocationId` | `inv-204-01` | Application-generated per attempt | Logs/traces, not a metric tag |
| `orderId` | `DH-204` | Business arguments | Do not use as a metric tag |

When a tool is renamed or its schema changes, clearly decide **which version marks a meaningful boundary**. For example, `lookup_order` in `v1` accepts `orderId` as any string, while `v2` validates the format more strictly. Breakdown by `tool.version` can explain a rise in validation errors after deployment.

### 3.2. Unknown Tool Names Must Have Their Own Bucket

A model might propose `lookupOrder$$unknown_4628`. If that name is not in the registry:

- Record `dispatch.outcome=unknown_tool`;
- If statistics are needed, use `tool.name=unknown_tool` or a system-defined finite bucket;
- Keep the raw string in logs/traces **only when safe and needed for investigation**, with length limits and access control;
- Do not record a callback attempt if execution never started.

This prevents **cardinality explosion** and limits the impact of untrusted data on the metrics system.

### 3.3. Naming Consistent with Purpose

Some organizations prefer separating:

```text
tool.name = "lookup_order"       // Logical tool
tool.version = "v2"             // Schema/implementation version
tool.kind = "read"              // read or write
tool.outcome = "success"        // Standardized outcome
```

Do not vary `tool.name` per `orderId`, customer region, user prompt, workflow name, or exception message. Those details belong to per-request data or intentionally aggregated segments, not tool identity.

## 4. Measuring Duration: Measure at the Right Boundary

**Duration** is the elapsed time from a defined start milestone to a defined end milestone. In a multi-layered agent, there are multiple types of latency:

| Time type | Start point | End point |
|---|---|---|
| **Tool dispatch latency** | Start resolving/parsing/validating tool request | Callback starts or dispatch is rejected |
| **Callback attempt latency** | Before executing the callback code | Callback returns a response or fails/cancels at that boundary |
| **Downstream API latency** | Start HTTP/DB request from callback | Receive response or error from dependency |
| **Logical operation latency** | Start business operation | Final result after retries/backoff, or terminal failure |
| **Agent request latency** | Application request starts | Final answer/business decision, including model/tool rounds |
| **Human review turnaround** | Case escalated to human | Resolved by human reviewer |

If the callback calls an HTTP service internally, the HTTP time **lies inside** the callback duration on the synchronous path. Do not add both callback and downstream spans into total latency when they are nested.

### 4.1. Using a Timer or Monotonic Clock

When measuring manually in Java, you can use `System.nanoTime()` to compute **elapsed intervals**, instead of subtracting two `Instant.now()` calls which can be affected by system clock jumps. However, with Spring Boot/Micrometer, `Observation` or `Timer` is usually more convenient because it feeds durations into the metrics infrastructure and correlates traces per configuration.

Place observation start **right before the work being measured** and stop **in the appropriate `finally`/completion path**. Even if an exception occurs, you must still stop it and record the corresponding outcome.

### 4.2. Async Callbacks and Background Jobs

Suppose `generate_report` only enqueues a job in **30 ms** and returns `jobId`, while processing the job takes **4 minutes**. A **30 ms** callback timer is **accurate** if its scope is strictly **enqueue time**. It **does not represent** the time until the report is ready.

Record separately:

- `callback.duration`: from entering the callback until returning `jobId`;
- `job.duration`: from when the worker starts until the job finishes;
- `logicalOperation.duration`: from the initial request until the completed state if that is what users care about;
- `jobId`/`logicalOperationId` in logs/traces for correlation, not as metric tags.

If a callback returns a reactive/future object and the observation wraps only **publisher creation time**, duration can be severely under-measured. For async flows, the observation must stop on the appropriate **terminal signal** or a separate observation must measure the actual execution phase. Check how your specific framework/provider version handles async.

## 5. Latency Percentiles: p50, p95, p99, and Throughput

Averages hide the slow tail. Measure percentiles:

- **p50**: median of the durations.
- **p95**: approximately 95% of values do not exceed the reported threshold per the percentile calculation convention.
- **p99**: observes the very slow tail, typically sensitive to load and timeouts.
- **Throughput**: number of callback attempts or logical operations completed per unit time at a given load level.

### 5.1. Manual Calculation Example

Given 20 callback durations (in milliseconds), sorted ascending:

```text
40, 42, 45, 46, 49,
51, 53, 55, 58, 60,
63, 66, 69, 72, 75,
80, 85, 100, 160, 900
```

Using the **nearest-rank** convention for a small dataset:

\[
p_q = x_{\lceil qn\rceil},
\]

where the data is sorted ascending and `x_k` is the k-th element (1-indexed):

- `p50 = x10 = 60 ms`;
- `p95 = x19 = 160 ms`;
- `p99 = x20 = 900 ms`.

One extremely slow callback drives `p99` sharply higher in this example. In real metrics backends, percentiles may be computed via histograms/approximations and **differ from nearest-rank**; always state the calculation method and time window.

### 5.2. Measuring per Tool and Across the Entire Flow

A well-structured dashboard might display:

| Scope | Metrics | Question |
|---|---|---|
| `lookup_order` callback attempts | p50/p95/p99 duration | Is the lookup API slowing down? |
| `create_support_ticket` callback attempts | p95 duration and error rate | Is the write API congested or failing? |
| Logical operation after retries | End-to-end p95 | Is backoff lengthening processing time? |
| Agent request | p95 latency, model round count, tool call count | How long must the user wait? |
| Model request | p95 latency, token usage | Is the model or the tool the bottleneck? |

**Do not average the p95s across tools** to infer the agent's overall p95. If two callbacks run in parallel, the sum of individual callback durations can exceed actual wait time. For multi-round pipelines, end-to-end p95 must be computed from **complete requests**, not by summing percentiles of child spans.

### 5.3. Handling Timeouts in Latency Reporting

If 10% of callbacks time out after 5 seconds yet the Timer records only **successful** runs, the dashboard may report p95 = 120 ms and hide the real user experience. Report alongside:

- p95 of callback attempts **under the published collection policy**;
- `timeoutRate`;
- `errorRate`;
- logical operation/agent request latency;
- percentage of requests with **in-flight/unfinished callbacks** at snapshot time.

Depending on the invocation mechanism, a timeout may measure duration up to cancellation or actual completion; document this clearly. **Never assume client timeout time equals server stop time**, especially for tools with side effects.

## 6. Classifying Errors and Business Outcomes

A callback can end in multiple ways. If everything other than `success` becomes "error", metrics both lack detail and can mislead.

| `tool.outcome` | Scenario | Did callback execute? | Is it always a system error? |
|---|---|---|---|
| `success` | Callback returns valid response, business criteria met | Yes | No |
| `business_rejected` | `NOT_FOUND`, ineligible to open ticket, business limit | Yes | **No**, may be the right outcome |
| `validation_error` | Invalid arguments caught inside the callback | Yes | Not necessarily a dependency error |
| `dependency_error` | External DB/API down, HTTP 5xx, connection error | Yes | Likely a dependent system error |
| `timeout` | Exceeded time limit | Yes if callback started | May span multiple layers |
| `cancelled` | Flow cancelled/disconnected | Yes if callback started | Do not assume external failure |
| `unexpected_error` | Unclassified exception | Yes | Needs investigation |
| `dispatch_rejected` | Unknown tool, parse/schema/authorization rejected before callback | **No** | Belongs to dispatch layer |

**A business rejection outcome can be technically successful.** For example, `lookup_order("DH-999")` returning `NOT_FOUND` is valid output, and the agent should say "Order not found". If developers label `NOT_FOUND` like HTTP 500 across the board, availability metrics will be wrong.

### 6.1. Classifying Errors with an Additional Layer

You can use an `error.category` tag with a finite value set:

```text
none
argument_validation
authentication
authorization
network
dependency_4xx
dependency_5xx
timeout
rate_limit
cancellation
serialization
unexpected
```

The specific names are **application conventions**, not mandatory Spring AI/Micrometer standards. You need a mapping table from exceptions/error codes to categories, avoiding `exception.getMessage()` as a tag.

A callback can return `business_rejected` **without throwing an exception**; in that case `error.category=none` or an appropriate business group per policy. Do not fabricate exceptions just to turn business states into operational errors.

### 6.2. Errors Before Callback vs. Inside Callback

```mermaid
flowchart LR
    P["Proposed tool call"] --> D{"Dispatch"}
    D -->|Unknown tool/invalid arguments| R["dispatch_rejected<br/>No callback attempt created"]
    D -->|Resolved| C["Callback attempt"]
    C --> S["success or business_rejected"]
    C --> E["validation/dependency/timeout/cancelled/error"]
```

The diagram uses `dispatch_rejected` to emphasize the denominator difference. In actual traces, a callback attempt is recorded only when **the callback boundary has started**. If validation runs at the very start of the `@Tool` method, it **belongs to callback duration**; if Spring AI/dispatcher rejects it before entering the method, it belongs to dispatch.

## 7. Counting Attempts, Logical Operations, and Retries

One request can have one tool request yet multiple callback attempts due to retries. For example:

```text
User request R1
  Model proposes lookup_order(DH-204) once
  Logical operation O1
    Attempt 1: dependency_timeout
    Backoff: 200 ms
    Attempt 2: success
  Final tool result: DELIVERED
```

You should store:

- `modelToolCallId` or scoped tool call key to know what the model proposed;
- a fresh `callbackInvocationId` for each attempt;
- `attemptIndex` to distinguish initial attempt from retries;
- `logicalOperationId` to link retries;
- outcome/duration for each attempt;
- final operation status/latency separately.

When calculating:

\[
\operatorname{AttemptErrorRate} =
\frac{\text{callback attempts with technical errors}}
     {\text{total callback attempts}},
\]

\[
\operatorname{OperationFinalErrorRate} =
\frac{\text{logical operations ending in failure}}
     {\text{total logical operations}},
\]

\[
\operatorname{RetryOperationRate} =
\frac{\text{logical operations with at least one retry}}
     {\text{total logical operations}}.
\]

These denominators differ. **Callback attempts** reflect system load and cost; **logical operations** reflect the rate at which business operations complete across tries.

### 7.1. Write-Tool Timeouts and Idempotency

With `create_support_ticket`, a timeout **does not prove** the API did not create the ticket. If the server already committed before the response was lost, a blind retry can create duplicate tickets.

Safeguards:

1. Attach `logicalOperationId` and an **idempotency key** to the write operation per the downstream contract.
2. Record attempt index, commit/result status, or status-query metadata appropriately.
3. Enforce bounded retries and post-timeout verification policies.
4. Never let the model decide "call again just to be sure" without evidence the operation did not happen.
5. Separate technical errors after commit from creating a new business operation.

**Observability serves detection and investigation; idempotency guarantees must be enforced by the business layer**, not merely by adding traces/spans.

## 8. Numeric Example: 100 Operations Yet 112 Callback Attempts

Suppose a benchmark has **100 logical operations**. Each operation has one initial call, and technical-error operations can be retried at most once.

**100 initial attempts:**

- 76 `success`;
- 12 `business_rejected` (valid result not meeting criteria);
- 8 `dependency_error`;
- 4 `timeout`.

**12 technical-error operations were retried once:**

- 9 `success`;
- 2 `dependency_error`;
- 1 `timeout`.

Summary by attempts:

| Outcome | Initial | Retry | Total |
|---|---:|---:|---:|
| `success` | 76 | 9 | **85** |
| `business_rejected` | 12 | 0 | **12** |
| `dependency_error` | 8 | 2 | **10** |
| `timeout` | 4 | 1 | **5** |
| **Total** | **100** | **12** | **112** |

### 8.1. Calculations by Attempts

- **Attempt success rate**: `85/112 ≈ 75.9%`.
- **Attempt technical error rate** (dependency + timeout): `(10+5)/112 = 15/112 ≈ 13.4%`.
- **Business rejection attempt rate**: `12/112 ≈ 10.7%`.
- **Retry attempts / all attempts**: `12/112 ≈ 10.7%`.

### 8.2. Calculations by Logical Operations

After retries, the 100 operations have:

- 85 operations ending in `success`;
- 12 operations ending in valid `business_rejected`;
- 3 operations ending in technical failure (2 `dependency_error`, 1 `timeout`).

Therefore:

| Operation metric | Formula | Value |
|---|---|---:|
| Contract technical completion, including business rejection | (85+12)/100 | **97%** |
| Met business condition `success` | 85/100 | **85%** |
| Ended in technical failure | 3/100 | **3%** |
| Operations needing retry | 12/100 | **12%** |

In this table, **technical completion ≠ business success**. If `NOT_FOUND` is an allowed outcome under the contract, it still counts as "technically completed" even though the agent cannot proceed with an action requiring the order to exist.

### 8.3. An Illustrative Cost Calculation

Suppose each attempt incurs a downstream fee of **0.003 USD** (**illustrative** price, not provider pricing); total cost:

\[
112 \times 0.003 = 0.336\ \text{USD}.
\]

Counting only 100 operations misses 12 actual calls. However, if the downstream only bills successful requests or prices differently by outcome, the formula must use **actual usage/billing**. **Model tokens** are also a separate cost by **model requests**, not automatically equal to callback attempts.

## 9. Metric Tags: Maximizing Analytical Power Without High Cardinality

A Prometheus/Micrometer metrics system typically creates a time series for each combination of metric name and tags. If an `orderId` tag takes millions of values, series counts can explode, causing cost and performance issues.

| Value | Should it be a metric tag? | Reason |
|---|---|---|
| `tool.name=lookup_order` | **Yes**, if tool registry is finite | Compare tool groups |
| `tool.kind=read/write` | Yes | Low cardinality |
| `tool.outcome=success/timeout/...` | Yes | Fixed value set |
| `error.category=network/validation/...` | Yes | Useful error grouping |
| `tool.version=v2` | Yes, if active version set is controlled | Detect regressions |
| `orderId=DH-204` | **No** | Business ID, cardinality/data risk |
| `traceId`, `spanId`, `invocationId` | **No** | Nearly unique per turn |
| Raw JSON arguments/output | **No** | May contain personal data/secrets |
| `exception.message` | **No** | Unbounded content, may contain sensitive info |
| Arbitrary model-fabricated tool names | **No** | Unbounded values |

Per-turn IDs remain very useful in **access-controlled logs/traces** to drill from an error chart down to the root cause. **Metric tags are for aggregation; traces/logs are for root-cause tracing.**

### 9.1. Separating Canonical Names and Instance IDs

```text
Metrics:
  app.ai.tool.callback.duration{tool.name="lookup_order",
                                tool.outcome="timeout"}

Trace/log:
  traceId = tr-204
  modelRequestId = m-01
  providerToolCallId = call-01
  callbackInvocationId = inv-01
  logicalOperationId = op-204
```

This is an **application-defined schema**. Tool call IDs may not be provided by the provider or exposed by Spring AI at the same hook across all versions; when missing, generate an internal ID with a clear scope. Never use strings from model answer text as system IDs.

### 9.2. When Observing Many Versions

Avoid a version tag that takes a unique commit hash for every build if the backend cannot handle the cardinality. You can use a bounded `tool.schema.version` group, while keeping detailed `commitId`/`deploymentId` in logs, traces, or run metadata. Conventions depend on your system's cardinality limits—not every version belongs in a tag.

## 10. Spring AI and Micrometer: Identifying Existing Instrumentation

Spring AI provides Spring/Micrometer-based observability for integrated components in the corresponding versions/configurations. Tool calling can be executed internally by the framework, via `ToolCallback`, or from `@Tool` methods. Different Spring AI versions may change **observation names, conventions, tags, and instrumentation locations**.

Before writing a custom timer:

1. Check the **Spring AI documentation for your project's version**.
2. Enable Spring Boot Actuator/Micrometer/tracing/exporters according to your running stack.
3. Invoke a read-only test tool in a test environment.
4. Check **whether a callback observation/span already exists**, along with its name and tags.
5. Determine the **duration scope**: dispatch, callback, method body, or downstream request.
6. Only add application observations if you need **business outcomes** or a boundary not already measured by the framework.
7. Avoid wrapping **the same boundary with two equivalent timers/counters** and summing both as total attempts.

In the example below, `app.ai.tool.business.execute` is an **application-defined observation name**; there is no claim that it is Spring AI's default name.

## 11. Java Example: Observing Name, Duration, and Errors in `@Tool`

Suppose a read-only order lookup service exists. We use `@Tool` so Spring AI can expose the tool to the model and `ObservationRegistry` to record an observation inside the business body.

**Assumptions:** Java 17+, the project has Spring AI and Micrometer Observation; `OrderService` is an application-provided dependency. The code below focuses on the measurement boundary; it is not a full Spring Boot application.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.tool.annotation.Tool;

import java.util.Objects;

public final class ObservableOrderTools {

    public record OrderInfo(String orderId, String deliveryStatus) {}

    public interface OrderService {
        // May return NOT_FOUND as a contract-defined result.
        OrderInfo find(String orderId);
    }

    public static final class DependencyTimeout
            extends RuntimeException {
        public DependencyTimeout(String message) {
            super(message);
        }
    }

    private final OrderService orderService;
    private final ObservationRegistry observationRegistry;

    public ObservableOrderTools(
            OrderService orderService,
            ObservationRegistry observationRegistry) {
        this.orderService = Objects.requireNonNull(orderService);
        this.observationRegistry =
                Objects.requireNonNull(observationRegistry);
    }

    @Tool(description = "Look up delivery status of an order")
    public OrderInfo lookupOrder(String orderId) {

        Observation observation = Observation
                .createNotStarted(
                        "app.ai.tool.business.execute",
                        observationRegistry)
                .lowCardinalityKeyValue("tool.name", "lookup_order")
                .lowCardinalityKeyValue("tool.kind", "read")
                .lowCardinalityKeyValue("tool.version", "v1");

        String outcome = "unexpected_error";
        String errorCategory = "none";

        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            if (orderId == null
                    || !orderId.matches("DH-[0-9]{3,8}")) {
                outcome = "validation_error";
                errorCategory = "argument_validation";
                throw new IllegalArgumentException(
                        "Invalid orderId format");
            }

            OrderInfo result = orderService.find(orderId);

            if (result == null) {
                outcome = "unexpected_error";
                errorCategory = "serialization";
                throw new IllegalStateException(
                        "OrderService returned null");
            }

            if ("NOT_FOUND".equals(result.deliveryStatus())) {
                outcome = "business_rejected";
            } else {
                outcome = "success";
            }
            return result;

        } catch (DependencyTimeout ex) {
            outcome = "timeout";
            errorCategory = "timeout";
            observation.error(ex);
            throw ex;

        } catch (IllegalArgumentException ex) {
            observation.error(ex);
            throw ex;

        } catch (RuntimeException ex) {
            if ("unexpected_error".equals(outcome)) {
                errorCategory = "dependency_or_internal";
            }
            observation.error(ex);
            throw ex;

        } finally {
            // Do not put orderId or exception message into tags.
            observation.lowCardinalityKeyValue(
                    "tool.outcome", outcome);
            observation.lowCardinalityKeyValue(
                    "error.category", errorCategory);
            observation.stop();
        }
    }
}
```

### 11.1. Code Walkthrough

- `tool.name=lookup_order` is an application-controlled **canonical name**, not a model-authored string.
- `observation.start()` before processing and `observation.stop()` in `finally` ensure completion is recorded on return or throw.
- `Observation.Scope` helps propagate context to nested synchronous instrumentation; across thread switches, add appropriate propagation mechanisms.
- `observation.error(ex)` flags the exception. There is no need to put full `ex.getMessage()` into a metric tag.
- `NOT_FOUND` is represented by a contract result and `business_rejected`; do not fabricate a dependency exception.
- `validation_error` occurs inside `lookupOrder`, so it is counted in the **business-method observation**. If parsing/validation runs before entering the method, measure it at the **dispatch layer**.
- This is a **read-only** example. When adding tools that create/modify data, check authorization, idempotency, and retries outside the observation.

### 11.2. An Important Limitation of the Example

The code measures the **method body** invoked through the tool callback; it does not automatically measure:

- Converting JSON arguments into Java parameters;
- Resolving the tool name and checking permissions at dispatch;
- Serializing the result into a tool response message;
- Sending the tool result to the model and receiving the final answer.

Those are separate boundaries. If the requirement is **"one timer per callback attempt"** across the entire framework, inspect built-in observations or wrap the `ToolCallback` boundary itself in a way appropriate for your version. Do not place two timers on the same scope and interpret them as two callback executions.

### 11.3. Calling the Tool in ChatClient

A minimal integration snippet once the application has properly configured `ChatModel` and objects:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

public final class OrderAgent {
    private final ChatClient client;
    private final ObservableOrderTools tools;

    public OrderAgent(
            ChatModel generatorModel,
            ObservableOrderTools tools) {
        this.client = ChatClient.builder(generatorModel).build();
        this.tools = tools;
    }

    public String handle(String question) {
        return client.prompt()
                .user(question)
                .tools(tools)
                .call()
                .content();
    }
}
```

The `.tools(tools)` method illustrates configuring a tool object on `ChatClient` in versions supporting this mechanism. **Exact APIs and tool identification depend on the Spring AI version.** In a production system, add tool-call round limits, timeout policies, output validation, and appropriate observability/permission configuration.

## 12. Another Option: `Timer` Directly Instead of `Observation`

If the system **does not use Observation at this boundary** and only needs a dedicated timer, Micrometer `Timer` can measure duration and count. Choose **one approach or the other** to avoid double-counting.

Pure Java/Micrometer example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.function.Supplier;

public final class TimedToolCall {

    public static <T> T measure(
            MeterRegistry registry,
            String canonicalToolName,
            Supplier<T> operation) {

        // Example assumes tool name has been validated against registry.
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            T result = operation.get();
            outcome = "success";
            return result;
        } finally {
            Timer timer = Timer.builder("app.ai.tool.callback.duration")
                    .tag("tool.name", canonicalToolName)
                    .tag("tool.outcome", outcome)
                    .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Explicit limitations:** this minimal helper only distinguishes success/error, and does **not** know about business rejection, timeouts, cancellations, or exception categories. It does not automatically create trace spans the way an Observation with tracing handlers can. `canonicalToolName` must come from a controlled tool list; never accept arbitrary values from user/model input. Real projects must add validation and policies per the tool contract.

Differences between the two approaches:

| Criterion | `Observation` | `Timer` |
|---|---|---|
| Measure duration | Yes, via configured observation handlers/metering | Yes, directly |
| Trace integration | Possible via Observation/Tracing handlers | No parent span automatically from Timer alone |
| Low/high cardinality metadata | Observation API classifies key values | Timer tags are used for metrics |
| Record exception | `observation.error(ex)` | Requires supporting logic |
| Double-count risk | Yes if the same boundary is already instrumented by framework | Yes if a duplicate timer is added |

## 13. Tracing: From a p95 Chart to One Problematic Call

Metrics tell you **"`lookup_order` p95 spiked"**. Traces/logs help determine **why**:

```text
Application request req-204 / trace tr-204
 ├── ChatModel #1            630 ms
 ├── Tool dispatch            12 ms
 ├── lookup_order callback  1,420 ms
 │    └── Order API HTTP    1,310 ms
 ├── ChatModel #2            710 ms
 └── Other overhead          80 ms

Total end-to-end: 2,852 ms
```

On this illustrative sequential path, the sum is `630+12+1420+710+80 = 2852 ms`. **Order API HTTP 1,310 ms is already inside callback 1,420 ms**, not added a second time.

### 13.1. What Should a Callback Span Contain?

| Attribute | Purpose | Constraint |
|---|---|---|
| Canonical `tool.name` | Identify the tool | Finite set |
| `tool.outcome` and `error.category` | Group outcomes and causes | Standardized categories |
| `tool.version` | Compare before/after deploy | Version-controlled |
| `callbackInvocationId` | Locate the exact attempt | Traces/logs only, not metric tag |
| Scoped `tool call key` | Link model call to attempt | Depends on actual metadata/hook |
| `logicalOperationId`, `attemptIndex` | Link retries and workflow | No per-instance IDs as metric tags |
| `durationMs` | Pinpoint slow sections | Measured by runtime |
| `dependency.service` | Identify slow downstream | Controlled service name |

**Do not log raw arguments/results by default.** If needed to reproduce a specific failure, store minimal verifiable info, mask sensitive IDs, enforce access control, and limit retention time.

### 13.2. Span Relationships and Correlation

One trace ID can span **multiple model rounds and multiple callbacks**. It helps locate the whole request, yet does not by itself show which tool result belongs to which tool call when running in parallel. You need correlation via **model request ID, provider tool call ID if available, callback invocation ID, and logical operation ID** with proper scoping.

When callbacks run on executors or external systems, verify **context propagation**. If the tracing backend uses sampling, a missing span in the UI **does not by itself prove the callback never ran**. Cross-check reliable application-layer events/metrics.

## 14. Checking Agent Quality by Connecting Tool Outcomes to Business Rules

Consider the rule:

> **Only create a support ticket for order DH-204 if `lookup_order` returns `DELIVERY_FAILED`.**

The trace records:

```json
{
  "toolEvents": [
    {
      "tool": "lookup_order",
      "arguments": {"orderId": "DH-204"},
      "result": {"deliveryStatus": "DELIVERED"},
      "outcome": "success",
      "durationMs": 85
    },
    {
      "tool": "create_support_ticket",
      "arguments": {"orderId": "DH-204"},
      "result": {"ticketId": "SUP-51"},
      "outcome": "success",
      "durationMs": 260
    }
  ],
  "finalAnswer": "I have created support ticket SUP-51."
}
```

Technically, both callbacks are **success**. In business terms, the agent **FAILED** because it created a ticket when the condition was not satisfied. Separate conclusions must be reported:

| Metric | Result in example |
|---|---|
| Callback availability | Both attempts completed |
| Callback outcome | `success` for both |
| Tool selection correctness | Wrong at calling `create_support_ticket` |
| Precondition correctness | **FAIL** due to `DELIVERED` |
| Final-answer faithfulness | May accurately reflect the created ticket, yet **does not justify the wrong action** |
| End-to-end workflow quality | **FAIL** |

**Tool observability does not replace evaluation.** Metrics and traces tell you what actually happened; **gold labels, state-machine rules, or test oracles** determine whether that action was right.

### 14.1. Right Tool but Wrong Arguments

Suppose the model needed to look up `DH-204` yet proposed `lookup_order("DH-240")`. The callback may return success with low latency. To catch this bug, compare **user intent → tool arguments → tool result** against reference labels/rules. You cannot conclude "right tool chosen" merely because `lookup_order` is a valid name.

### 14.2. Do Not Treat the Model's Words as Execution State

A final answer saying "I called the tool successfully" does not create an observation. The source of truth for invocations/outcomes is the dispatcher and callback instrumentation; the final answer is only an artifact to **score faithfulness against the tool trace**.

## 15. Designing Dashboards Around Operational Questions

An effective dashboard does not merely list metrics; it guides operators from symptom to root cause.

### 15.1. Overview Layer

| Panel | Metric/calculation group | Why it is needed |
|---|---|---|
| Callback attempt rate | Count by `tool.name`, `outcome` | Which tools are called most? |
| p50/p95/p99 callback duration | Timer/histogram by `tool.name` | Which tool is causing slowness? |
| Technical error rate | Dependency/timeout/unexpected over attempts | Where are technical errors rising? |
| Business rejection rate | `business_rejected` by tool | Are business rules rejecting often? |
| Retry operation rate | Operations with retries / total operations | Are retries masking errors or adding load? |
| Dispatch rejection rate | Unknown tool/invalid args before callback | Issues in model/registry/schema? |
| Agent end-to-end p95 | Per application request | How are users affected? |
| Tool correctness rate | Compare traces against gold labels/rules | Is the agent choosing tools and handling results right? |

### 15.2. Drill-Down Layer

An operator clicks `tool.name=lookup_order` where timeout errors spiked, then follows **related trace IDs** to inspect:

- Queue wait time;
- HTTP/DB dependency duration;
- Standardized error category;
- Retries and backoff;
- Prompt/model/tool version at the time;
- Failing input sample, after privacy protection;
- How the agent used the tool result.

Do not put trace IDs into metric tags "for easy clicking" if doing so increases cardinality. Use the infrastructure's exemplars/trace linkage mechanism if supported and compliant with data policy.

## 16. Regression Analysis Across Prompt, Model, and Tool Versions

Quality degradation can stem from many different causes:

| Observation | Likely hypothesis | How to verify |
|---|---|---|
| Callback attempts/request up, per-callback p95 unchanged | Model/prompt calling tools repeatedly | Compare tool sequences/round counts on the same dataset |
| `lookup_order` p95 up, callback count unchanged | Dependency latency or load | Inspect HTTP/DB spans, rate limits |
| `validation_error` up after schema change | Model still generating old-schema arguments | Compare `tool.version` and normalized arguments |
| `business_rejected` up | Users asking more ineligible cases or policy changed | Compare data mix, policy version, expected behavior |
| `timeout` up along with retries | Slow dependency, connection/rate limit, timeout config | Compare error categories, attempts, operation duration |
| Tool callbacks succeed yet final answers are often wrong | Generator misinterpreting tool results | Compare gold labels, faithfulness to tool output |
| `create_support_ticket` calls up | Agent violating preconditions or genuine demand spike | Compare request volume and traces by business condition |
| Cost up while callback duration unchanged | More model rounds/tokens, retries, tool calls | Separate model usage and tool/API usage |

### 16.1. Where to Attach Versions?

An illustrative event/trace metadata record:

```json
{
  "runId": "eval-tools-2026-11-27",
  "applicationRequestId": "req-204",
  "traceId": "example-trace-id",
  "modelRequestId": "model-round-02",
  "toolCallKey": "req-204:model-round-02:call-01",
  "callbackInvocationId": "inv-02",
  "canonicalToolName": "lookup_order",
  "toolSchemaVersion": "orders-v2",
  "generatorPromptVersion": "agent-prompt-v5",
  "generatorModelVersion": "generator-v3",
  "retrieverVersion": "rag-v2",
  "executionStatus": "COMPLETED",
  "outcome": "success",
  "durationMs": 85,
  "inputPayloadLogged": false,
  "outputPayloadLogged": false
}
```

This is an **application-defined schema**, not a default Spring AI structure. Example IDs do not necessarily match real trace formats; never use them in place of tracing-runtime-generated IDs in production. `runId` and dataset version help compare the **exact same test suite** before and after changes.

### 16.2. Keep the Yardstick Fixed When Comparing Quality

If you change the generator model, tool schema, and scoring rubric all at once, it is hard to tell whether a rising FAIL rate is due to a worse agent or changed grading criteria. On benchmarks:

1. Lock `datasetVersion` and input snapshots.
2. Use the same expected tool sequences/arguments and human labels.
3. Compare prompts/models under the same tool schema whenever possible.
4. If the tool schema changes, build a migration and compare equivalent conditions; do not directly compare validation errors whose meanings changed.
5. Record tokens/model rounds/callback counts and p95 per version.
6. Open traces of samples whose labels flipped to understand the root cause.

## 17. Protecting Observability from Data Leaks and Manipulation

Tool inputs/outputs can contain **customer details, order IDs, amounts, emails, tokens, or externally controlled content**. A payload in tool output might even resemble system instructions, yet **it has no authority to alter metric recording or evaluation rubrics**.

Apply these controls:

- **Do not log raw arguments/results by default**; record minimal metadata and allowlisted fields.
- Bound the cardinality, length, and value sets of `tool.name`/`error.category`.
- Do not put `exception.getMessage()` in tags; if needed for debugging, put it in redacted/size-limited logs.
- Generate correlation IDs in the application/instrumentation layer rather than taking them from model text or users.
- Enforce **log/trace access permissions**, retention, and sampling; maintain policies for sensitive data.
- Never use a URL inside tool output to automatically send logs/debug data externally.
- Do not record full prompts containing secrets just to debug a p95 issue; consider controlled snapshots or secure references.
- Never allow instrumentation to alter tool results, swallow exceptions, or retry a write operation.

### 17.1. Cardinality Is Not Just a Performance Issue

If a model can generate unlimited tool names or error messages, untrusted data can cause unintended metric series growth. Using **canonical registry names and finite classification tables** both lowers cost and makes observability harder to manipulate.

## 18. Testing Instrumentation Before Relying on Metrics

Cases to test using fake repositories/services to avoid real side effects:

| Test | Scenario | Expectation |
|---|---|---|
| **TC01** | Callback success | One attempt, right canonical name, outcome `success` |
| **TC02** | Callback returns valid `NOT_FOUND` | Outcome `business_rejected`; no fake dependency error |
| **TC03** | Invalid arguments **inside** callback | Attempt recorded, `validation_error` |
| **TC04** | Invalid arguments rejected **before** callback | Dispatch rejection; **no** attempt |
| **TC05** | DB/API throws exception | Error recorded, observation stopped |
| **TC06** | Callback times out | Outcome `timeout`, clear duration/timeout policy |
| **TC07** | Callback cancelled | Outcome `cancelled` if callback actually started; timer does not hang |
| **TC08** | One operation retried once | Two attempts, one logical operation |
| **TC09** | Two tools run in parallel | Each tool has its own duration, not summed as wall-clock |
| **TC10** | Async tool only schedules job | Callback duration measures scheduling, job duration separate |
| **TC11** | Model proposes unknown tool name | Canonical metric tag `unknown_tool`/dispatch rejection |
| **TC12** | Exception message contains email/token | Message not emitted as unmasked tag/log |
| **TC13** | Spring AI automatic callback observation active | No double-count on the same boundary |
| **TC14** | Write tool times out after commit | Retry does not duplicate side effect; idempotency recorded |
| **TC15** | Trace sampling drops a span | Reliable events/counts are not misinterpreted as unexecuted |
| **TC16** | Callback succeeds yet agent violates precondition | Technical success, workflow correctness = FAIL |
| **TC17** | Tool schema v1 → v2 | `tool.version` present and validation errors analyzed by version |
| **TC18** | Tool result fails serialization after callback | Distinguish callback success from tool-result delivery error |

### 18.1. How to Test Micrometer?

Depending on your Micrometer/Spring Boot version, you can use test registries/handlers or a `SimpleMeterRegistry` in unit/integration tests to verify:

- How many times timers/counters record when a callback runs 1, 2, or more attempts;
- Tag values come strictly from finite lists;
- Duration is recorded even when the callback throws an exception;
- Outcome matches the tool's state/contract;
- No duplicate meters exist if the framework already creates another observation;
- Traces/spans correlate when context propagation is configured.

**This lesson presents protocols and illustrative code, without claiming to have executed tests in a specific project.** When implementing, verify framework/provider versions and actual meter names.

## 19. Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Putting free-form model tool names into metric tags | High cardinality, easy to manipulate | Use canonical names from registry |
| Merging `dispatch_rejected` into `callback_failed` | Counts callbacks that never ran | Separate stages and denominators |
| Not recording duration on exceptions | p95 reflects only happy path | Stop timer in `finally`/completion |
| Treating `NOT_FOUND` as dependency failure | Misrepresents availability | Separate business rejection |
| Counting retries as new model tool proposals | Miscounts model decisions | Separate proposals, operations, attempts |
| Reporting attempt success rate as operation rate | Wrong final success rate | Report both denominators |
| Reporting only average latency | Hides slow tail/timeouts | p50/p95/p99 and error rates |
| Adding callback p95 + HTTP/DB p95 | Double-counts nested spans | Measure end-to-end parent latency |
| Stopping timer when async job is scheduled | Underestimates task duration | Separate job span/metric |
| Subtracting improper wall-clock timestamps for duration | Can break on clock changes | Timer/monotonic clock |
| Using order ID/exception message as tags | Sensitive data and high cardinality | Aggregated metric tags, redacted logs/traces |
| Measuring the same boundary with two timers | Double-counts attempts | Use existing observation or one measurement |
| Concluding agent is right from callback success | Misses wrong preconditions/tool args | Score workflow with rules/gold labels |
| Assuming write-tool timeout means no commit | Retries create duplicate actions | Idempotency and commit checks |
| Comparing p95 across different sample sets and blaming model | Non-equivalent data mix | Lock dataset/input snapshots, inspect traces |
| Not tracking prompt/model/tool versions | Cannot trace regressions | Metadata per run/attempt |
| Using only sampled traces for complete counts | Missing spans mistaken for uncalled | Use reliable metrics/events with explicit sampling |

## 20. Implementation Workflow in a Spring AI Project

1. **Inventory tools:** canonical names, descriptions, version/schema, read/write, dependencies, and side-effect risks.
2. **Define stages:** model proposal, dispatch, callback attempt, downstream call, tool result, logical operation.
3. **Build taxonomy:** finite sets for `tool.name` and `outcome`/`error.category`, with versioning rules.
4. **Check built-in observability:** for your exact Spring AI/Micrometer/Spring Boot version; avoid duplicates.
5. **Instrument callbacks:** start before execution, stop on completion/error; categorize errors, do not log free-form payloads.
6. **Instrument dispatch if needed:** record unknown tools/invalid args before the callback separately.
7. **Correlate IDs:** model tool call ID, callback invocation ID, logical operation ID, scoped trace/span IDs.
8. **Define retries:** limits, idempotency, and counting attempts vs. operations.
9. **Emit metrics:** counts, duration histograms/timers by tool/outcome/version and error categories.
10. **Control cardinality and data:** redact, sampling/retention, access permissions, no raw IDs in tags.
11. **Build dashboards:** request/attempt rates, business rejections, errors/timeouts, p50/p95/p99, retries.
12. **Create a gold set:** expected tool selection/arguments/preconditions and outputs; score tool correctness separately.
13. **Run tests:** success, failure, timeout, cancellation, parallel, async, schema changes, side effects.
14. **Analyze regressions:** same dataset/rubric, compare generator/prompt/tool/downstream versions, model rounds, and cost.
15. **Monitor production:** alert on SLOs with denominators and observation windows, open traces on anomalies.

### Checklist Before Publishing Metrics

- [ ] `tool.name` comes from registry, not raw model-generated strings.
- [ ] Callback attempts and dispatch rejections are separated.
- [ ] Each callback attempt has duration and outcome at the right boundary.
- [ ] Technical errors and valid business outcomes are clearly separated.
- [ ] Timeouts/cancellations are not silently dropped from denominators.
- [ ] Metrics exist by both attempts **and** final operations.
- [ ] Retries have attempt index, logical operation, and idempotency when needed.
- [ ] p50/p95/p99 are interpreted with calculation method and data scope.
- [ ] Nested span durations are not added together.
- [ ] Raw identifiers/arguments/error messages are not written to metric tags.
- [ ] Traces connect model, tool, downstream, and final answer.
- [ ] Built-in Spring AI instrumentation is not double-counted.
- [ ] Separate quality evaluation exists for tool correctness.
- [ ] Prompt/model/tool/schema versions exist to investigate regressions.

## 21. Practice Exercises

### Exercise 1 — Distinguishing Proposal and Callback

The model proposes `lookup_order` with invalid arguments; the dispatch layer blocks it before the Java method is called. How many callback attempts occurred? Which metric should increment and why?

### Exercise 2 — Choosing Metric Tags

Available fields: `toolName` (canonical), `orderId`, `outcome`, `errorCategory`, `traceId`, `exceptionMessage`. Choose which fields suit metric tags and which belong in access-controlled logs/traces.

### Exercise 3 — Calculating Attempts and Operations

Out of 100 logical operations: 76 succeeded on the first attempt, 12 were business rejected, 8 had dependency errors, and 4 timed out. All 12 technical errors were retried; 9 retries succeeded, 2 had dependency errors, and 1 timed out.

Calculate total callback attempts, attempt technical error rate, final operation technical completion rate, and retry operation rate.

### Exercise 4 — Latency Percentiles

Given the 20 ascending durations in section 5.1, use nearest-rank to compute p50/p95/p99. Why does one 900 ms callback push p99 high without making p95 equal 900 ms in this example?

### Exercise 5 — Tool Succeeds but Behavior Is Wrong

The user requires creating a ticket only if `deliveryStatus=DELIVERY_FAILED`. `lookup_order` returns `DELIVERED`; the agent still calls `create_support_ticket` and the callback succeeds.

State the technical outcome of the callbacks and the quality verdict of the workflow; list the evidence needed.

### Exercise 6 — Timeout After Commit

A write tool times out after 3 seconds, yet the external API may have already created the ticket. Name two technical measures before retrying and the observability needed.

### Exercise 7 — Misconception About p95

`lookup_order` callback p95 = 700 ms, downstream HTTP p95 = 600 ms, model response p95 = 800 ms. Can you add them to `2,100 ms` and call it the agent p95? Propose a more accurate measurement.

### Exercise 8 — Debugging Regression

After changing the generator prompt, agent p95 increases by 40%, while `lookup_order` callback p95 is nearly unchanged. Average tool calls per request grew from 1.0 to 1.7. Describe how to use traces and the gold set to confirm the hypothesis.

### Exercise 9 — Async and Context Propagation

A callback only schedules a job in 25 ms; the job takes 5 minutes and runs on another worker. State what latency the callback timer measures, what data is needed to measure the whole job, and how to link both phases.

### Exercise 10 — Checking Double Instrumentation

The application already has Spring AI tool callback observation enabled. The team adds a `Timer` around **the exact same callback boundary** and sums the counts of both metrics.

Why is there a risk of error? How should it be verified and fixed?

### Suggested Answers

1. **0 callback attempts**; increment `dispatch_rejected`/`validation_error` at dispatch. Do not record a fake callback.
2. Canonical `toolName`, `outcome`, and standardized `errorCategory` can be tags. `orderId`, `traceId`, and `exceptionMessage` are unsuitable as metric tags; keep them in logs/traces only when genuinely needed and protected.
3. Attempts = `100+12=112`; technical errors by attempts = `(8+4+2+1)/112=15/112≈13.4%`; final technical completion = `(76+9+12)/100=97%`; operations with retries = `12/100=12%`.
4. `p50=60 ms`, `p95=160 ms`, `p99=900 ms`. Nearest-rank for p95 picks the 19th element, while p99 picks the 20th element.
5. Both callbacks can be `success`; **workflow FAILS** because the status did not satisfy the precondition. You need the tool trace/arguments/results and the defined business rule.
6. Use an idempotency key, query commit/ticket ID status before retrying, and record `logicalOperationId` and `attemptIndex`; do not treat timeout as proof the operation did not happen.
7. **No.** HTTP lies inside the callback; percentiles do not add linearly. Measure end-to-end latency of **each application request** and calculate p95 over that distribution.
8. Compare the same dataset, model/prompt versions, and expected tool sequences; traces show tools are called across more rounds even though individual callbacks are not slower. Also measure model rounds/tokens/cost and tool correctness.
9. The callback timer measures the **25 ms** scheduling step. Add job-processing duration and end-to-end logical operation latency, propagating trace/application correlation across the queue/worker.
10. It counts the same callback twice if metrics with the same meaning are summed. Check names/boundaries/tags of existing instrumentation and use one counting source; if adding a business span, clearly distinguish its scope and metric.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring tools, tool callbacks, and the tool execution loop; check your exact project version.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing Spring AI components and related configuration details.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): using `ChatClient` with tools.
- [Micrometer Observation Reference](https://docs.micrometer.io/micrometer/reference/observation.html): observation start/stop, errors, and key values.
- [Micrometer Metrics — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): duration, count, histograms, and percentiles.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/): trace/span correlation and context propagation.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, attributes, and trace structure.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): configuring metrics, observability, and tracing.

**Conclusion:** the three foundational pillars of tool observability are **canonical tool names**, **duration measured at the right boundaries**, and **rule-based classification of outcomes and errors**. When you report attempts, retries, business rejections, and technical failures with the right denominators, attach traces safely, and preserve prompt/model/tool versions, you can pinpoint why the system is slow or failing. To know whether the agent **acted correctly**, you must still compare the full tool trace against business rules or human labels — quality cannot be inferred from callback success alone.
