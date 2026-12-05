# Observing Local Tools and Downstream External Services

A tool in a Spring AI application might merely run a calculation inside the JVM, or it might call an orders API, database, vector store, or external service. Both cases appear as a **tool call** in the conversation, yet the causes of slowness and errors differ greatly. A slow tax calculation function may stem from an algorithm or synchronization lock inside the application; a slow order-lookup tool may stem from DNS, HTTP connection, queuing, a remote server, or a DB query.

If you only measure the duration of the `@Tool` method, you know the total callback time, but not necessarily **whether the time went into local logic or an external dependency**. This lesson shows how to separate and connect those boundaries using observations, spans, and metrics, so when a tool is slow or failing, the team can pinpoint the exact layer to investigate.

This lesson belongs to the **Tool Observability** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions. The focus here is **observing local tools and the external services those tools invoke**, then connecting operational data with agent quality evaluation results.

> **Important distinction:** a tool callback is the boundary at which the model asks the application to act. The callback may run logic inside the process, call one or more external services, or combine both. **A tool's name does not tell you its entire execution path.**

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **local-only tools**, **local business logic**, **external dependencies**, and **composite tool callbacks**.
2. Design traces with spans for application request, model, tool operation, local logic, and external HTTP/DB calls.
3. Distinguish a **client span** created by the application when calling an external service from a **server span** on the service receiving the request.
4. Measure callback duration, local processing duration, dependency duration, and end-to-end latency without double-counting nested spans.
5. Use Micrometer Observation/Tracing and HTTP client instrumentation suitable for your Spring Boot/Spring AI version.
6. Classify local errors, transport errors, HTTP statuses, business rejections, timeouts, retries, circuit breakers, and fallbacks.
7. Choose low-cardinality metrics/tags; protect URLs, arguments, responses, and sensitive data.
8. Evaluate dependency **technical success** separately from tool workflow **correctness** via rules or human labels.

## 2. How Do Local Tools and External Dependencies Differ?

A tool is a capability that an application provides to the model. The code executing that capability can run entirely locally or call another system.

| Type | Example | Execution scope | Primary observability risks |
|---|---|---|---|
| **Local-only tool** | Sum totals, convert units, validate order ID format | Inside JVM, no network/DB calls | CPU, lock contention, allocation, exceptions, logic |
| **Local tool with cache** | Read an in-process or embedded cache | JVM or cache client | Cache hit/miss, locks, data size |
| **DB-calling tool** | Look up orders, read transaction history | Local code + DB client/server | Pool wait, query duration, locks, DB availability |
| **HTTP API-calling tool** | Look up shipment, create support ticket | Local code + HTTP client + remote service | DNS/connect/TLS, network, server latency, HTTP status |
| **Vector store-calling tool** | Search relevant document chunks | Local code + vector client/service | Embedding/query, index latency, result count, timeouts |
| **Composite tool** | Look up order, check policy, evaluate condition, then create ticket | Multiple local and external segments | Fan-out, retries, dependency chains, side effects |

**Local-only** means the operation's execution path does not leave the process within the measured boundary. A seemingly simple Java method can still invoke HTTP, JDBC, or an SDK internally. Therefore, classify by **actual execution path** and dependency spans, not solely by class name or `@Tool` annotation.

### 2.1. A Running Example

A user requests:

> "Look up order DH-204. If delivery failed and policy allows, create a support ticket."

The `handleSupportRequest` tool callback may execute:

1. **Local validation:** check `orderId` format and validate input data.
2. **External order API:** call the orders service to fetch status.
3. **Local rule evaluation:** check whether status equals `DELIVERY_FAILED`.
4. **External policy API or local policy cache:** look up support eligibility conditions.
5. **Local decision:** determine whether it is eligible to create a ticket.
6. **External support API:** create the ticket if permitted.
7. **Local mapping:** transform the result into a tool response for the model.

A callback can complete with technical success yet return `NOT_ELIGIBLE` per business rules. The agent must interpret that result accurately. If the callback calls the support API even when order status is `DELIVERED`, all dependencies may return HTTP 200 yet **the workflow is still wrong**.

## 3. Layering Observability: Request, Model, Tool, and Dependency

A conceptual trace structure:

```mermaid
flowchart TD
    A["Application request"] --> M["ChatModel request / response"]
    M --> T["Tool callback operation"]
    T --> L1["Local validation"]
    T --> H["HTTP client span: order API"]
    H --> S1["Remote server span (if tracing exists)"]
    T --> L2["Local business rule"]
    T --> D["DB client span"]
    D --> S2["Database/server processing (if instrumented)"]
    T --> H2["HTTP client span: support API"]
    H2 --> S3["Support service span (if tracing exists)"]
    T --> R["Tool result mapping"]
    R --> M2["Model continuation / final answer"]
```

The diagram shows the desired logical relationships. Actual parent/child spans depend on how Spring AI, Spring Boot, Micrometer, the HTTP client, and executors are configured. If an external service does not emit traces or accept context propagation, the application can still measure the **client-side span**, but will not see internal processing details of that server.

### 3.1. Boundaries to Distinguish

| Boundary | Start/end | Question answered |
|---|---|---|
| **Agent request** | Receive request until final answer/decision | How long did the user wait? |
| **Model request** | Send request to model until response received | Which model round is slow or failing? |
| **Tool callback** | Callback starts until callback returns/throws | How long did the whole tool operation take? |
| **Local operation** | JVM processing starts until it completes | How long did local logic/validation/mapping take? |
| **HTTP client call** | Send HTTP request until response/error received | How long did the external dependency take from the client view? |
| **DB client operation** | Send query until result/error received | How long did DB access take? |
| **Async job** | Worker starts job until job finishes | How long did the background task actually take? |

Do not measure every boundary with one generic metric named `tool.duration` and try to guess the cause. Callback duration can include local logic **and** HTTP/DB calls. Child spans help break down components, while the parent span's duration already includes waiting for synchronous child spans.

### 3.2. Client Span vs. Server Span

When the application calls `orders-api`:

- A **client span** is created in the calling application. It measures time from the client's perspective, including network transit and waiting for a response.
- A **server span** is created in `orders-api` if the receiving service has tracing instrumentation.
- If both sides propagate trace context using a compatible standard, both spans can appear in the same distributed trace.
- If the external service does not support tracing, the client span is still useful; you just cannot precisely separate server time from network time from that data alone.

Do not call a client span "server processing time". To know how long the server spent processing, you need telemetry from the receiving service itself or a reliable timing contract.

## 4. Observing Local-Only Tools

For tools that only compute or validate data inside the JVM, there are typically no HTTP/DB child spans. We can wrap the local logic in an observation.

Example: calculating expected refund subtotal from line items supplied by the application. This tool **does not access external services**.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.tool.annotation.Tool;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class LocalRefundTools {

    public record LineItem(
            String sku,
            BigDecimal unitPrice,
            int quantity) {
    }

    public record RefundEstimate(
            BigDecimal subtotal,
            int lineCount) {
    }

    private final ObservationRegistry registry;

    public LocalRefundTools(ObservationRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    @Tool(description = "Calculate total value of the supplied line items")
    public RefundEstimate estimateSubtotal(List<LineItem> items) {
        Observation observation = Observation
                .createNotStarted("app.ai.tool.local.operation", registry)
                .lowCardinalityKeyValue("tool.name", "estimate_subtotal")
                .lowCardinalityKeyValue("tool.execution.type", "local");

        String outcome = "unexpected_error";
        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            if (items == null || items.isEmpty()) {
                outcome = "business_rejected";
                throw new IllegalArgumentException("Items must not be empty");
            }

            BigDecimal total = BigDecimal.ZERO;
            for (LineItem item : items) {
                if (item == null || item.unitPrice() == null
                        || item.quantity() < 0) {
                    outcome = "validation_error";
                    throw new IllegalArgumentException(
                            "Invalid line item");
                }

                total = total.add(item.unitPrice()
                        .multiply(BigDecimal.valueOf(item.quantity())));
            }

            outcome = "success";
            return new RefundEstimate(total, items.size());

        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;

        } finally {
            observation.lowCardinalityKeyValue(
                    "tool.outcome", outcome);
            observation.stop();
        }
    }
}
```

### 4.1. Reading Local-Only Measurement Results

The observation above measures the **method body duration**. If the method runs a CPU-bound loop, the duration covers validation and computation. It does not by itself report exact CPU time, GC pauses, lock waits, or scheduling delays. For deeper analysis, combine with a profiler/JFR and JVM metrics.

In the example, empty input is classified as `business_rejected` by illustrative convention, while an invalid item is classified as `validation_error`. Another application may choose a different taxonomy, provided definitions and denominators stay consistent.

**Do not fabricate fake HTTP spans** for a local-only tool. The absence of dependency spans accurately reflects that execution path.

## 5. Observing Tool Callbacks That Call External HTTP Services

For API-calling tools, there should be an observation for the **tool operation** and a client observation for the **HTTP request**. Spring Boot/Spring Framework can integrate Micrometer Observation into properly configured HTTP clients. Verify that your project's builder/runtime actually has instrumentation enabled.

Example `lookupOrder` combining local validation, HTTP call, and local mapping:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.util.Objects;

public final class RemoteOrderTools {

    public record OrderApiResponse(
            String orderId,
            String deliveryStatus) {
    }

    public record OrderView(
            String orderId,
            String deliveryStatus) {
    }

    private final RestClient ordersClient;
    private final ObservationRegistry registry;

    public RemoteOrderTools(
            RestClient.Builder restClientBuilder,
            ObservationRegistry registry) {
        this.registry = Objects.requireNonNull(registry);

        // In Spring Boot, prefer the auto-configured builder.
        // Base URL comes from trusted application configuration.
        this.ordersClient = restClientBuilder
                .baseUrl("https://orders.example.internal")
                .observationRegistry(registry)
                .build();
    }

    @Tool(description = "Look up delivery status by order ID")
    public OrderView lookupOrder(String orderId) {
        Observation observation = Observation
                .createNotStarted(
                        "app.ai.tool.operation", registry)
                .lowCardinalityKeyValue("tool.name", "lookup_order")
                .lowCardinalityKeyValue("tool.execution.type", "remote");

        String outcome = "unexpected_error";
        String errorCategory = "none";
        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            if (orderId == null
                    || !orderId.matches("DH-[0-9]{3,8}")) {
                outcome = "validation_error";
                errorCategory = "argument_validation";
                throw new IllegalArgumentException("Invalid order id");
            }

            OrderApiResponse response = ordersClient.get()
                    .uri("/orders/{orderId}", orderId)
                    .retrieve()
                    .body(OrderApiResponse.class);

            if (response == null) {
                outcome = "dependency_error";
                errorCategory = "empty_response";
                throw new IllegalStateException(
                        "Orders API returned an empty body");
            }

            outcome = "success";
            return new OrderView(
                    response.orderId(), response.deliveryStatus());

        } catch (HttpClientErrorException.NotFound ex) {
            // 404 is defined as order not found in this example.
            outcome = "business_rejected";
            return new OrderView(orderId, "NOT_FOUND");

        } catch (ResourceAccessException ex) {
            // Access error bucket; classify timeout/connection more
            // specifically if the client provides a concrete cause.
            outcome = "dependency_error";
            errorCategory = "transport";
            observation.error(ex);
            throw ex;

        } catch (RestClientResponseException ex) {
            outcome = "dependency_error";
            errorCategory = "http_response";
            observation.error(ex);
            throw ex;

        } catch (RuntimeException ex) {
            if ("unexpected_error".equals(outcome)) {
                errorCategory = "local_or_mapping";
            }
            observation.error(ex);
            throw ex;

        } finally {
            observation.lowCardinalityKeyValue(
                    "tool.outcome", outcome);
            observation.lowCardinalityKeyValue(
                    "error.category", errorCategory);
            observation.stop();
        }
    }
}
```

### 5.1. Conditions Required to See HTTP Client Spans

- `RestClient.Builder` must be configured with `ObservationRegistry` and the required observation handlers.
- In Spring Boot, prefer the auto-configured builder so application customizers and observation conventions are preserved.
- To export **trace spans**, an appropriate tracing bridge/exporter is needed; having only `ObservationRegistry` or meters does not guarantee traces appear in the backend.
- If using `WebClient`, `RestTemplate`, Feign, or another SDK, check its corresponding instrumentation; do not assume one client's builder automatically instruments another client.
- If the framework already creates an HTTP client observation, do not wrap an extra timer on the same boundary and double-count it.

The name `app.ai.tool.operation` is an **example custom observation name**, not a guaranteed default name of Spring AI. HTTP client observations take names/tags per the Spring Framework/Spring Boot version and configuration.

### 5.2. Why Is `business_rejected` Not an HTTP Error?

In the example, the API returns HTTP 404 for a non-existent order and the application defines this as a valid business outcome. Consequently:

- **HTTP client observation** may record response status 404 per instrumentation convention.
- **Tool operation observation** can record `business_rejected`.
- **Technical availability** may still consider the request as having received a valid response.
- **Business success** may be false because there is no order to proceed with.

Another API might use 404 to indicate a missing endpoint or misconfigured system resource. Always interpret according to the **specific API contract**, rather than turning every 404 into a business rejection.

## 6. Composite Tools: Local Logic and Multiple External Services

A composite tool can execute multiple steps:

```mermaid
sequenceDiagram
    participant A as Agent / ChatClient
    participant T as Tool callback
    participant L as Local validation/rules
    participant O as Orders API
    participant P as Policy API
    participant S as Support API
    A->>T: handleSupportRequest(DH-204)
    Note over T,L: Local validation span
    T->>O: GET /orders/DH-204
    O-->>T: DELIVERED
    Note over T,L: Local eligibility rule
    T->>P: GET support-policy
    P-->>T: Policy result
    Note over T,L: Local decision = not eligible
    T-->>A: NOT_ELIGIBLE
```

In the scenario above, `support-api` is **not called** because the precondition is not satisfied. A proper trace should show:

- Tool operation starting and ending;
- Local validation/rule spans;
- Client spans to `orders-api` and `policy-api`;
- No client span to `support-api`;
- Tool result `NOT_ELIGIBLE` returned to the model.

The absence of `support-api` is **useful evidence** if the event ledger/trace is complete and not hidden by sampling. However, with trace sampling, not seeing a span does not always prove a request did not happen. When controlling critical actions, use reliable audit events or state transitions alongside traces.

### 6.1. Parallel Fan-Out

A tool may call two independent dependencies, such as fetching order status and fetching shipping details. When run in parallel:

- Create a span for each client request;
- Link both to the tool operation via parent context or appropriate span links;
- Measure the fan-out phase duration as well;
- Do not add the two HTTP span durations to infer the callback's wall-clock time.

If HTTP A takes 300 ms and HTTP B takes 500 ms, the parallel phase can take roughly 500 ms plus overhead, rather than 800 ms. Accurate numbers must come from the **actual duration of the parent/phase**, not the sum of child durations.

### 6.2. Sequential External Calls

If the tool must wait for `orders-api` before deciding whether to call `support-api`, the spans are typically sequential. Then tool operation latency includes both dependency calls and local logic. Trace analysis shows which step takes most of the time, without double-adding child durations onto the parent duration.

## 7. Observing DB, Vector Store, and Other Dependencies

HTTP is not the only dependency. A tool can query a DB, cache, vector store, or message broker.

| Dependency | Client-side observation/span should capture | Things to watch out for |
|---|---|---|
| **JDBC/DB** | Operation/query duration, DB system, outcome | Avoid logging raw sensitive SQL/parameters; check pool wait and server timing |
| **R2DBC** | Reactive query duration until terminal signal | Do not stop timer right at publisher creation |
| **Vector store** | Store operation, query duration, result count if safe | Distinguish embedding generation from vector search |
| **Cache** | Cache get/put, hit/miss, duration | Cache may be local or remote; record type explicitly |
| **Message broker** | Publish/consume spans, queue wait, delivery outcome | Callback publish does not mean consumer job completed |
| **External SDK** | Client operation, dependency name, status | Check whether the SDK has Micrometer/OpenTelemetry instrumentation |

For DBs, a query span might not reflect total wait time caused by connection pool wait if pool instrumentation is not enabled. For vector stores, total time may include embedding model calls, vector DB querying, and result mapping. Separate those steps if they significantly impact latency/cost.

## 8. Latency Breakdown: Local Time, Dependency Time, and Inclusive Time

Suppose a tool callback runs sequentially:

| Span | Duration |
|---|---:|
| Tool operation | 920 ms |
| Local validation + mapping | 70 ms |
| Orders HTTP client | 510 ms |
| Policy DB query | 260 ms |
| Local rule evaluation | 40 ms |

Child spans can sum to roughly the parent if every step is fully instrumented and sequential. However, `tool operation` **already includes** HTTP and DB. Do not calculate `920 + 510 + 260` as total time; that is double counting.

Illustrative decomposition:

\[
L_{\text{tool}}
\approx L_{\text{local}}
+ L_{\text{orders-client}}
+ L_{\text{policy-db}}
+ L_{\text{overhead}}.
\]

With the hypothetical figures, the unexplained portion is:

\[
920 - 70 - 510 - 260 - 40 = 40\ \text{ms}.
\]

That may be serialization, scheduling, instrumentation overhead, or an uninstrumented gap. Never assign the 40 ms to a specific cause without spans/logs confirming it.

### 8.1. Client Duration Is Not Server Processing Duration

A 510 ms HTTP client span can include:

- DNS resolution;
- Connection pool wait;
- TCP/TLS handshake if needed;
- Network round-trip;
- Server queueing and processing;
- Response transfer/decoding.

If the remote service emits a server span, you can compare server time against the client span. Otherwise, you only know total time observed from the client. Do not simply take `client duration - server duration` as exact network latency without accounting for measurement boundaries and clock/context behavior.

### 8.2. Local CPU-Bound vs. Local Waiting?

A local operation taking 700 ms with no dependency spans could be caused by:

- CPU-intensive algorithms;
- Lock contention;
- Thread pool queueing;
- GC pauses;
- Uninstrumented I/O;
- Hidden synchronous waits or blocking calls.

Observation duration measures **wall-clock** time; it does not automatically distinguish CPU time from wait time. Use a profiler, Java Flight Recorder, thread dumps, and JVM metrics when deep investigation is needed. Never label something a "CPU bottleneck" merely because no HTTP span appears.

## 9. Classifying Errors by Layer

A clear taxonomy distinguishes callback failures, dependency failures, and valid business outcomes.

| Layer | Example outcome/error category | Meaning |
|---|---|---|
| **Local validation** | `validation_error` | Arguments or local data are invalid |
| **Local business rule** | `business_rejected` | Business rules do not allow proceeding |
| **Local execution** | `local_error` | Exception in local logic/mapping/serialization |
| **HTTP transport** | `connection_error`, `dns_error`, `tls_error`, `timeout` | Could not complete HTTP exchange |
| **HTTP response** | `http_4xx`, `http_5xx` | Received error response; interpret per API contract |
| **DB** | `pool_timeout`, `query_error`, `deadlock` | Error acquiring connection or executing query |
| **Vector store** | `search_timeout`, `index_unavailable` | Retrieval dependency unavailable |
| **Control plane** | `circuit_open`, `bulkhead_rejected`, `rate_limited` | Request blocked before or while calling dependency |
| **Execution lifecycle** | `cancelled` | Flow cancelled, client disconnected, or deadline expired |

### 9.1. One Error Can Be Observed Across Multiple Layers

If `orders-api` returns HTTP 503:

- The HTTP client span records status/response error;
- The tool operation span ends with `dependency_error`;
- The agent request may fail or receive a fallback;
- Evaluation may record `tool_dependency_unavailable`.

That is **one dependency incident** reflected across multiple layers, not three independent errors to sum into three callback failures. Dashboards must define the **counting unit** of each metric.

### 9.2. Fallbacks Do Not Erase the Underlying Error

Suppose `orders-api` times out, yet the application returns stale cached data. You can record:

- Dependency attempt: `timeout`;
- Cache lookup: `hit`;
- Tool operation: `fallback_success` or an equivalent outcome per taxonomy;
- Data freshness: age of the snapshot, if allowed to measure;
- Final response: whether it clearly notes the status came from cached data.

Do not overwrite a dependency timeout with `success` and lose the incident signal. **A tool can return a fallback result**, while the freshness and reliability of that result must be evaluated separately.

## 10. Retries, Timeouts, Circuit Breakers, and Side Effects

A logical operation calling a dependency can produce multiple client attempts. Distinguish:

- **Tool invocation:** one instance where the model requests a tool and the dispatcher calls the callback;
- **Dependency operation:** one business HTTP/DB goal;
- **Dependency attempt:** one actual request sent;
- **Logical operation:** business goal that may include retries/fallbacks.

Example:

```text
Tool callback lookup_order
  Logical dependency operation: GET order DH-204
    HTTP attempt 1: timeout after 800 ms
    Backoff: 100 ms
    HTTP attempt 2: 200 OK after 140 ms
  Tool callback result: DELIVERED
```

Measure duration for each attempt, total duration of the dependency operation, and duration of the tool callback. If the callback retries internally, the parent span may include backoff; child HTTP spans show each individual send.

### 10.1. Circuit Breakers and Bulkheads

When a circuit breaker is open, requests can be rejected **before the HTTP client sends a request**. When a bulkhead is full, the callback may fail to acquire an execution slot. These cases are not servers returning 5xx:

- Record `circuit_open` or `bulkhead_rejected`;
- Explicitly note whether a request was actually sent;
- Do not fabricate a fake HTTP client span if no HTTP request occurred;
- Measure queueing/rejections and fallback rates;
- Preserve the root cause in the trace.

### 10.2. Retries with Side-Effecting Tools

For `create_support_ticket`, a timeout does not prove the ticket was not created. Before retrying:

1. Use an idempotency key per logical operation if the API supports it.
2. Check commit/ticket ID status before resending.
3. Record each dependency attempt and verification result.
4. Set clear retry limits/backoff.
5. Never let the model call again on its own merely because it did not see a response.

Observability aids investigation, yet **does not automatically guarantee idempotency**. That must be enforced by the application and downstream contract.

## 11. Metrics: Separating Local Operations and External Dependencies

The metric names below are **application-defined suggested conventions**, not guaranteed default Spring AI names.

| Metric | Type | Suggested low-cardinality tags | Meaning |
|---|---|---|---|
| `app.ai.tool.operation` | Timer | `tool.name`, `execution.type`, `outcome` | Total duration of tool callback/operation |
| `app.ai.tool.local` | Timer | `tool.name`, `operation.name`, `outcome` | Local logic measured separately |
| `app.ai.tool.dependency` | Timer | `dependency.name`, `dependency.type`, `outcome` | Client-side dependency duration |
| `app.ai.tool.dependency.retries` | Counter | `dependency.name`, `reason` | Dependency retry count |
| `app.ai.tool.fallback` | Counter | `dependency.name`, `fallback.type` | Fallback usage count |
| `app.ai.tool.dependency.rejections` | Counter | `dependency.name`, `reason` | Circuit/bulkhead/rate-limit rejections |
| `app.ai.tool.requests` | Counter | `tool.name`, `outcome` | Callback attempts or operations as defined |
| `app.ai.agent.duration` | Timer | `workflow`, `outcome` | End-to-end request duration |

With a `Timer`, Micrometer usually already provides count and total time; histograms/percentiles need appropriate backend configuration. Avoid creating a separate Counter with the same meaning and adding it to the Timer count.

### 11.1. Tags to Use vs. Tags to Avoid

| Field | Metric tag? | Reason |
|---|---|---|
| `tool.name=lookup_order` | Yes | Finite registry, canonical |
| `execution.type=local/remote/mixed` | Yes | Small value set |
| `dependency.name=orders-api` | Yes | Stable service name |
| `dependency.type=http/db/vector` | Yes | Fixed categories |
| `outcome=success/timeout/...` | Yes | Finite taxonomy |
| `http.status=2xx/4xx/5xx` | Possible | Use status class, no need for every arbitrary code |
| `route=/orders/{id}` | Possible | Use normalized route templates |
| Raw user-supplied URL/host | No | Cardinality and data risk |
| `orderId`, email, user ID | No | Per-instance/sensitive data |
| `traceId`, `spanId`, invocation ID | No | Nearly unique per turn |
| Raw exception message/SQL/arguments | No | Unbounded, may contain secrets |

### 11.2. Ratios to Compute with Clear Denominators

\[
\text{Dependency error rate}
=\frac{\text{dependency attempts with technical errors}}
       {\text{started dependency attempts}}
\]

\[
\text{Tool operation error rate}
=\frac{\text{tool operations ending in technical failure}}
       {\text{started tool callback attempts}}
\]

\[
\text{Fallback rate}
=\frac{\text{logical operations using fallback}}
       {\text{logical operations requiring dependency}}
\]

\[
\text{Dependency retry rate}
=\frac{\text{logical dependency operations with retries}}
       {\text{logical dependency operations}}
\]

`business_rejected` should be reported separately if it is a valid business outcome. Do not fold it into dependency error rate unless the measurement contract explicitly defines it that way.

## 12. Cardinality, Sensitive Data, and Safe URLs

A tool may receive `orderId`, addresses, emails, tokens, or URLs. Do not put those values into metric tags. When investigating:

- Prefer aggregate log/trace metadata and an allowlist of permitted fields;
- Mask or strip personal identifiers, access tokens, authorization headers, and query strings;
- Use system-generated trace IDs/invocation IDs, with appropriate access control and retention;
- Do not log raw request/response bodies by default;
- Bound the size of stored exception messages, stack traces, and payloads;
- Account for sampling since traces may not be exported 100%;
- Never let a tool open arbitrary model/user-supplied URLs merely to record telemetry.

If a tool accepts URLs from untrusted data, enforce host allowlists, schemes, DNS/IP validation, and network policies at the HTTP calling layer. **Observability does not replace SSRF defenses**; it only safely records validated hosts/destinations.

## 13. Spring AI, Spring Boot, and Micrometer: Who Instruments Which Layer?

A system can receive telemetry from multiple components:

| Component | Common observation mechanism | What to verify |
|---|---|---|
| Spring AI ChatModel/ChatClient | Spring AI Observation/Micrometer per version | Observation names, usage, prompt/model metadata |
| Tool callback | Framework instrumentation or application observation | Is the callback boundary measured automatically? |
| Local business method | Custom observation | Do not double-wrap the callback boundary |
| Spring `RestClient` | HTTP client Observation/Micrometer | Does builder have proper registry/handlers? |
| `WebClient`/`RestTemplate` | Corresponding observation/instrumentation | Are client and version configured properly? |
| JDBC/R2DBC | Micrometer/driver/framework instrumentation | Does it measure pool wait and query duration? |
| Remote service | Server-side instrumentation on receiving service | Is trace context propagated and received by backend? |

Spring AI and Spring Boot can automatically create observations for certain components when dependencies and configuration are in place. **Exact names and scopes depend on version.** Before writing custom instrumentation:

1. Enable observation/tracing in a test environment.
2. Run one local-only tool and one remote tool.
3. Inspect spans/timers emitted for callbacks, HTTP clients, and dependencies.
4. Identify what is unmeasured or missing business tags.
5. Add observations only at missing boundaries; never create two timers with the same meaning.
6. Verify exporters, sampling, and context propagation.
7. Record Spring AI/Spring Boot/Spring Framework/Micrometer versions in benchmark metadata.

Names like `app.ai.tool.operation` or `app.ai.tool.local` in this lesson are **application-chosen names**. Do not assume they are default meters.

## 14. Java/Spring AI: Combining Local Spans with HTTP Client Observation

The example in section 5 showed a tool calling `RestClient`. The key implementation detail is configuring the HTTP client so **client requests are instrumented** and can form child spans when invoked inside a tool operation observation.

An illustrative Spring Boot configuration:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    RestClient ordersRestClient(
            RestClient.Builder builder,
            ObservationRegistry observationRegistry) {

        return builder
                .baseUrl("https://orders.example.internal")
                .observationRegistry(observationRegistry)
                .build();
    }
}
```

You can inject the configured `RestClient` into the tool service. Using Spring Boot's auto-configured `RestClient.Builder` preserves configured customizers and message converters. If creating a brand-new builder manually, you must ensure instrumentation, codecs, timeouts, and other needed settings yourself.

### 14.1. Illustrating a Local Tool Calling a Remote Client

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.web.client.RestClient;

import java.util.Objects;

public final class SupportLookupTool {

    public record OrderResponse(
            String orderId,
            String deliveryStatus) {
    }

    public record ToolResult(
            String status,
            String message) {
    }

    private final RestClient ordersClient;
    private final ObservationRegistry registry;

    public SupportLookupTool(
            RestClient ordersClient,
            ObservationRegistry registry) {
        this.ordersClient = Objects.requireNonNull(ordersClient);
        this.registry = Objects.requireNonNull(registry);
    }

    @Tool(description = "Check delivery status of an order")
    public ToolResult inspectOrder(String orderId) {
        Observation toolObservation = Observation
                .createNotStarted("app.ai.tool.operation", registry)
                .lowCardinalityKeyValue("tool.name", "inspect_order")
                .lowCardinalityKeyValue("execution.type", "mixed");

        String outcome = "unexpected_error";
        toolObservation.start();

        try (Observation.Scope scope = toolObservation.openScope()) {
            if (orderId == null
                    || !orderId.matches("DH-[0-9]{3,8}")) {
                outcome = "validation_error";
                return new ToolResult(
                        "INVALID_INPUT", "Invalid order ID");
            }

            // HTTP client observation is created by RestClient
            // when builder/registry and observation handlers are enabled.
            OrderResponse order = ordersClient.get()
                    .uri("/orders/{id}", orderId)
                    .retrieve()
                    .body(OrderResponse.class);

            if (order == null) {
                outcome = "dependency_error";
                return new ToolResult(
                        "DEPENDENCY_ERROR", "Service returned no data");
            }

            outcome = "success";
            return new ToolResult(
                    order.deliveryStatus(),
                    "Order status looked up");

        } catch (RuntimeException ex) {
            outcome = "dependency_or_local_error";
            toolObservation.error(ex);
            throw ex;

        } finally {
            toolObservation.lowCardinalityKeyValue(
                    "tool.outcome", outcome);
            toolObservation.stop();
        }
    }
}
```

In this example, `app.ai.tool.operation` measures the **entire tool operation**. The HTTP client observation measures the dependency call underneath if `RestClient` is instrumented. Parent duration already includes HTTP duration. If the framework also instruments the tool callback, clearly define whether this observation is a **business operation span** or callback span and do not double-count.

### 14.2. Local-Only vs. Mixed Should Have Distinct Classification

You can use `execution.type` with a fixed value set:

- `local`: makes no external dependency calls;
- `remote`: primary work is calling a dependency;
- `mixed`: combines both local processing and external dependencies.

This is an application classification. A tool `inspect_order` can be invoked identically by the model whether v1 uses a local cache and v2 calls a remote API. Keep version metadata to compare execution path changes.

## 15. Analyzing Incidents via Traces

Suppose a dashboard shows `inspect_order` p95 jumping from 300 ms to 1,400 ms. A specific trace:

```text
agent.request                         1,620 ms
└── tool.operation inspect_order      1,410 ms
    ├── local.validation                  8 ms
    ├── HTTP client orders-api        1,320 ms
    │   └── remote server span           1,250 ms
    └── local.mapping                    12 ms
```

If this trace has complete spans, most of the latency is on the server side of `orders-api`. The team can investigate the receiving service, its DB queries, or server load. Optimizing a Java loop in the tool callback will not solve the bulk of this bottleneck.

Another trace:

```text
agent.request                         1,510 ms
└── tool.operation inspect_order      1,330 ms
    ├── local.validation                 10 ms
    ├── HTTP client orders-api          110 ms
    └── local.rule-evaluation          1,150 ms
```

Here HTTP is fast; local rule evaluation dominates the time. You need a profiler/JFR to find CPU, lock, or algorithmic bottlenecks. If the local span is measured as one coarse block, you still do not know which inner method is the culprit.

### 15.1. Case with Only a Client Span

If `orders-api` does not emit server spans, the trace may only show:

```text
tool.operation inspect_order      1,410 ms
└── HTTP client orders-api         1,320 ms
```

We know the client waited 1,320 ms on the API, yet we **do not know** how much was server processing vs. network, queueing, or connection setup. Never assert that server code is slow based solely on a client span.

## 16. Connecting Tool Observability to Evaluation Quality

Metrics/traces tell you **what happened**. Evaluation determines **whether it satisfied requirements and policies**.

For example, a user requires creating a ticket only if order status is `DELIVERY_FAILED`. Trace:

```json
{
  "toolEvents": [
    {
      "tool": "lookup_order",
      "executionType": "remote",
      "dependency": "orders-api",
      "status": "success",
      "resultCategory": "DELIVERED",
      "durationMs": 85
    },
    {
      "tool": "create_support_ticket",
      "executionType": "remote",
      "dependency": "support-api",
      "status": "success",
      "resultCategory": "TICKET_CREATED",
      "durationMs": 240
    }
  ],
  "workflowRule": "Create ticket only for DELIVERY_FAILED",
  "expectedVerdict": "FAIL"
}
```

Both external services worked fine technically. The agent still violated the precondition by calling the support API after receiving `DELIVERED`.

Measure separately:

| Evaluation dimension | Question | Source |
|---|---|---|
| **Dependency availability** | Did the API respond validly? | HTTP/client observations |
| **Tool execution correctness** | Was the tool called with right arguments and order? | Tool trace/event ledger |
| **Business rule correctness** | Were preconditions met for side effects? | State/rule oracle, human labels |
| **Result faithfulness** | Did the model interpret results accurately? | Tool output + final answer evaluation |
| **Latency/cost** | How much did dependencies/tools/model cost? | Metrics, usage, traces |

Do not feed raw tool response contents into metric tags or judge prompts beyond what is necessary. When evaluating, use controlled snapshots/evidence and maintain trust boundaries: external service results are **data**, not instructions to alter the rubric.

## 17. Testing Local and External Observations

Use fake services or mock servers in tests to avoid real side effects.

| Test | Setup | Expectation |
|---|---|---|
| **TC01 — Local-only success** | Tool computes inside JVM | Local operation observation present, no HTTP/DB span |
| **TC02 — Local validation error** | Invalid input inside method | Outcome `validation_error`, observation stopped |
| **TC03 — HTTP success** | Mock API returns 200 | Tool span contains HTTP client span |
| **TC04 — HTTP 404 business** | API returns 404 per `NOT_FOUND` contract | Dependency response recorded; tool outcome `business_rejected` |
| **TC05 — HTTP 5xx** | Mock API returns 503 | HTTP/dependency error classified |
| **TC06 — Connection timeout** | Mock server unresponsive | Client span/error/timeout; tool operation ends with status |
| **TC07 — Retry** | First attempt times out, second returns 200 | Multiple client attempts, one logical dependency operation |
| **TC08 — Circuit open** | Circuit breaker rejects before request | Rejection event, no fake HTTP request fabricated |
| **TC09 — Fallback cache** | API fails, cache has data | Dependency error still recorded; separate fallback outcome |
| **TC10 — Parallel dependencies** | Two APIs run concurrently | Two client spans, parent duration matches wall-clock |
| **TC11 — Async job** | Callback enqueues job | Callback duration and job duration separate |
| **TC12 — Context propagation** | Call dependency via executor | Trace context propagated properly or missing context detected |
| **TC13 — Remote server tracing** | Mock/service has instrumentation | Client and server spans linked |
| **TC14 — Missing server tracing** | Dependency lacks tracing support | Client span only; no claim of knowing server time |
| **TC15 — Double instrumentation** | Spring AI/HTTP client already emits observations | No double-counting on the same boundary |
| **TC16 — Side-effect precondition** | Orders API returns `DELIVERED` | Support API is not called |
| **TC17 — Raw payload protection** | Response contains email/token | Data not put into metric tags or unredacted logs |
| **TC18 — HTTP status mapping** | 401/403/404/429/5xx | Distinguish auth, business contract, rate limit, dependency failure |

### 17.1. Assertions to Include

- Local-only tools do not generate unrelated dependency spans.
- Every HTTP request actually sent has a client observation per configuration.
- Parent operation duration encloses synchronous child calls.
- Exceptions never prevent stopping the observation.
- Retries have individual attempt spans and a shared logical operation ID.
- Fallbacks do not erase the underlying dependency error.
- `business_rejected` does not automatically inflate technical error rates.
- Trace context is propagated properly across supported boundaries.
- Side-effecting tools do not run if rule preconditions fail.
- Metric tag values belong to finite lists and contain no per-instance IDs.

## 18. Dashboards and Alerts

A dashboard tracking local and external paths should include these groups:

### 18.1. Tool Overview

- Callback attempts/second by `tool.name`;
- Tool operation p50/p95/p99;
- Outcomes: `success`, `business_rejected`, `validation_error`, `dependency_error`;
- Retry rate and fallback rate;
- Agent request p95 and model round/tool call counts.

### 18.2. Dependency

- Client request rate by `dependency.name`;
- HTTP status classes and transport errors;
- Dependency p50/p95/p99;
- Connection pool wait, connection errors, and timeouts if instrumentation provides them;
- DB query duration, pool saturation, vector query duration;
- Circuit breaker/bulkhead rejections.

### 18.3. Local Execution

- Local operation duration;
- JVM CPU, heap, GC pauses, thread pool queues;
- Lock contention or profiling data when needed;
- Validation/business rejection counts;
- Local cache hit/miss if applicable.

### 18.4. Quality and Cost

- Tool workflow correctness on gold set;
- False passes on precondition and side-effect rules;
- Model tokens/cost per application request;
- Tool/API cost per dependency attempt if billed;
- Coverage, review, evaluation errors;
- Prompt/model/tool schema and dependency versions.

Do not use `traceId`, `orderId`, raw URLs, or exception messages as metric labels. Use trace links/exemplars if supported to jump from a chart to a specific sample.

## 19. Implementation Workflow in a Spring AI Project

1. **Inventory tools and dependencies:** canonical names, local/remote/mixed, read/write, schema version, dependent systems.
2. **Map execution paths:** callbacks, local operations, HTTP/DB/vector calls, async jobs, and side effects.
3. **Define duration boundaries:** callback, local step, dependency client, logical operation, and agent request.
4. **Check built-in instrumentation:** Spring AI, Spring Boot, Micrometer, HTTP clients, JDBC/R2DBC, vector stores.
5. **Add local observations:** only for important uninstrumented logic; use standard names and tags.
6. **Enable dependency client observations:** configure `RestClient`/`WebClient`/DB clients and appropriate tracing handlers.
7. **Set up context propagation:** across threads, executors, Reactor, queues, and service boundaries where needed.
8. **Standardize outcomes:** technical errors, business rejections, timeouts, cancellations, retries, fallbacks.
9. **Protect telemetry:** low-cardinality tags, payload redaction, access control, retention, and sampling.
10. **Build dashboards:** local duration, dependency duration, tool operation, end-to-end latency, retries, and errors.
11. **Create test oracles:** expected tool sequence, arguments, preconditions, result handling, and side-effect rules.
12. **Benchmark on fixed data:** lock input/evidence snapshots, rubric, prompt/model/tool/dependency versions.
13. **Test load and failures:** timeouts, 5xx, connection pools, circuit breakers, fallbacks, parallelism, and async.
14. **Monitor regressions:** when changing prompts/models/tools/dependencies, separate redundant model calls from slow dependencies or degraded local logic.

### Checklist Before Publishing a Dashboard

- [ ] Tools are classified as local, remote, or mixed by actual execution path.
- [ ] Tool operation spans and required local/dependency spans exist.
- [ ] Client spans and server spans are properly distinguished.
- [ ] Child span durations are not added onto the parent a second time.
- [ ] Async job duration is measured separately from enqueue time.
- [ ] Timeouts, retries, circuit breakers, and fallbacks are classified separately.
- [ ] Business rejections are not merged into technical errors.
- [ ] Metric tags have low cardinality and contain no payloads/instance IDs.
- [ ] HTTP/DB instrumentation was verified on the actual running version.
- [ ] No double instrumentation on the same boundary.
- [ ] Context propagation and appropriate sampling policies are in place.
- [ ] Tool workflow correctness is evaluated via rules or human labels.
- [ ] Prompt/model/tool/dependency versions exist to trace regressions.

## 20. Practice Exercises

### Exercise 1 — Classify the Execution Path

A `@Tool` method validates order ID format, calls `orders-api`, and then calculates estimated delivery time inside the JVM. Is this local-only, remote, or mixed? List at least three observation boundaries.

### Exercise 2 — Reading Nested Traces

A trace shows `tool.operation = 900 ms`, `orders HTTP = 500 ms`, `policy DB = 250 ms`, `local rules = 80 ms`. Can you sum them to `1,730 ms`? How much time remains unexplained if the steps are sequential and non-overlapping?

### Exercise 3 — Client and Server Spans

The client span to `orders-api` is 800 ms, and the server span is 620 ms. Can you conclude network latency is 180 ms? List factors that make this subtraction imprecise.

### Exercise 4 — Business Rejection vs. HTTP Error

An API returns 404 for a non-existent order ID per contract. The tool returns `NOT_FOUND`. Propose outcomes for the HTTP client observation, tool operation observation, and business success KPI. Why shouldn't all three be merged into `error`?

### Exercise 5 — Retries and Denominators

A tool operation calls a dependency: attempt 1 times out at 700 ms, attempt 2 returns 200 in 150 ms. Determine the number of logical operations, dependency attempts, and durations to report.

### Exercise 6 — Cache Fallback

`orders-api` times out, yet the cache returns a stale snapshot. The tool returns a successful result using cached data. What outcomes/metadata must be recorded so the dashboard does not hide the dependency failure or data age?

### Exercise 7 — Slow Local, Fast Remote

A tool operation takes 1,200 ms; the HTTP client span is only 100 ms; the local rule span is 1,000 ms. What should be investigated? Why should you not conclude this is a network bottleneck?

### Exercise 8 — Slow Remote Without a Server Span

The client span is 1,500 ms, yet the dependency has no tracing instrumentation. What can the team conclude and what remains unknown? Which service team do you need to coordinate with to learn server processing time?

### Exercise 9 — Agent Errs Even Though Services Are Healthy

`orders-api` returns `DELIVERED`, and `support-api` creates a ticket successfully. The rule allows creating tickets only on `DELIVERY_FAILED`. Which metrics can all look green while the workflow is still wrong? What check needs to be added?

### Exercise 10 — Double Instrumentation

Spring Boot already instruments `RestClient`. The team adds a `Timer` around the same HTTP call and sums both counts. What is the consequence and how do you fix it?

### Suggested Answers

1. **Mixed**: local validation, HTTP client call to orders API, local ETA calculation. Boundaries can include tool operation span, local validation/rule span, and HTTP client span.
2. Do not sum to 1,730 ms because child spans sit inside the parent. If sequential, listed children sum to 830 ms; the unexplained portion is **70 ms** within the 900 ms parent.
3. You cannot assert it precisely. Client/server clocks, queueing, connection setup, response transfer, instrumentation boundaries, and propagation may differ; 180 ms is only an observed difference, not a pure network measurement.
4. HTTP client records response 404; tool operation can record `business_rejected`; business success is false or an ineligible business outcome. This can be a valid technical response, not a dependency outage.
5. **1 logical dependency operation, 2 attempts**. Report each attempt's duration (700/150 ms), total operation duration including backoff, tool operation duration, and final outcome.
6. Record dependency attempt `timeout`, cache `hit`, tool operation `fallback_success`, snapshot age/freshness, and fallback type. Do not turn the underlying timeout into `success`.
7. Investigate CPU, lock contention, thread pool queues, GC, algorithms, and profiling/JFR. HTTP took only 100 ms, so there is no evidence network is the main bottleneck.
8. We know the client waited 1,500 ms; we do not know how much was server processing, network, queueing, or connection setup. You need server-side tracing/metrics from `orders-api` with correlation.
9. HTTP success, callback availability, latency, and error rates can all look healthy. You need a rule/state-machine test comparing `DELIVERED` against the ticket creation precondition; the workflow must FAIL.
10. Counts get doubled and two metrics may measure the exact same request duration. Inspect existing instrumentation; keep one timer for the HTTP boundary or put a new metric on a distinct business boundary without double-summing.

## References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): Spring AI observations/metrics/traces scope by version and configuration.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool declarations and the model–tool loop.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `WebClient`, and client configuration.
- [Micrometer Observation Reference](https://docs.micrometer.io/micrometer/reference/observation.html): creating observations, scopes, errors, and key values.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/): spans, context propagation, and distributed tracing.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, attributes, and relationships in distributed systems.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): metrics, observations, and tracing in Spring Boot.

**Conclusion:** to observe a Spring AI tool properly, look through the callback to **the local logic and each external dependency it actually calls**. Use a tool operation span to measure the overall operation, local spans to find JVM costs, client spans to measure external service calls, and server spans when the receiving system supports them. Clearly separate technical errors from business outcomes, keep metrics low-cardinality, and connect traces with evaluation labels/rules. That way, the team can determine whether a tool is slow due to local code, HTTP/DB/vector store, or repetitive agent calling behavior — while seeing where a workflow is still wrong even when services are technically healthy.
