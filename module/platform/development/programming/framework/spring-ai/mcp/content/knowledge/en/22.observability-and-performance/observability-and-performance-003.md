# Tracking Call Counts, Latency, Error Rates, and Timeouts per Tool

## 1. Why Observe Each MCP Tool Individually?

In the **SPRING_AI_MCP** module, Spring AI lets AI applications integrate the **Model Context Protocol (MCP)** to consume **tools**, **resources**, and **prompts** through a unified contract. When a `ChatClient` lets a model select tools, a request may cross multiple layers: Host, model provider, Spring AI `ToolCallback`, MCP Client, STDIO or HTTP transport, MCP Server, and then business services.

A system can return the right answer yet still suffer from serious hidden issues:

- `orders.lookup` is slow due to the Orders Service, even though overall model response time looks normal;
- `shipping.quote` is called three times for the same question due to retries;
- `payments.refund` executed, but the MCP Client timed out, leaving the Host unsure of transaction status;
- `catalog.search` on an external Server has a high error rate even while overall system request SLAs appear green;
- after a Server updates `tools/list`, a stale callback keeps calling a tool that no longer exists;
- one tenant consumes excessive tool capacity, starving other tenants.

If you only measure how long `ChatClient.call().content()` takes, you cannot tell **which tool is being called, how many times it ran, which stage was slow, what kind of error occurred, or where timeouts happened**.

This lesson belongs to the **Observability and Performance Optimization** chapter and focuses on building four core **per-tool** metrics:

1. **Call count:** distinguish one logical user request from MCP retry attempts and backend calls.
2. **Latency:** measure each stage, p50/p95/p99 percentiles, and end-to-end budgets.
3. **Error rate:** define exact numerators, denominators, and error classes; never mix `CallToolResult.isError` with JSON-RPC/HTTP errors or timeouts.
4. **Timeout rate:** pinpoint timeouts across the model, MCP Client, MCP Server, and downstream services; preserve unknown business outcome states when required.

After this lesson, you will be able to design metrics, traces, logs, and tests that reveal **which tools affect user experience**, without leaking sensitive data through telemetry.

> **Guiding principle:** measure at exact boundaries, define unambiguous outcomes, and never confuse “the Client stopped waiting” with “the Server definitely did not execute the action.”

## 2. One Conversation Turn Can Generate Multiple Kinds of Calls

Suppose a user asks:

> “What is the status of order DH-2048 and what is the shipping fee to my area?”

The model may propose two tools: `orders.lookup` and `shipping.quote`. The Host may retry on network errors. Meanwhile, `shipping.quote` itself calls both Orders Service and Shipping API.

```mermaid
flowchart LR
    U[User] --> H[Host / ChatClient]
    H --> M[Model provider]
    M -. proposes tools .-> H
    H --> G[ToolCallback + Execution Gate]
    G --> C[MCP Client]
    C --> S[MCP Server]
    S --> O[Orders Service]
    S --> P[Shipping API]
    C -. result / error .-> G
    G -. tool result .-> H
    H --> M
    M --> H
    H --> U
```

We must define clear **units of counting**:

| Unit | Question It Answers | Example |
| --- | --- | --- |
| **User request / workflow** | How many user request turns occurred? | One question about order DH-2048. |
| **Model call** | How many requests did the Host send to the provider? | One turn to select tools, one turn to synthesize the final answer. |
| **Logical tool invocation** | How many times did the Host decide to run a tool for a business need? | One order lookup, one shipping quote. |
| **MCP tool attempt** | How many `tools/call` requests were actually sent/awaited? | `shipping.quote` retried once: 2 attempts. |
| **MCP Server handler execution** | How many times did the Server start executing the handler? | Possibly 2 if both attempts reached the Server. |
| **Downstream attempt** | How many calls did the backend receive? | Shipping API tried 3 times by the Server. |
| **Tool result seen by model** | How many tool results did the model receive? | Possibly only one final aggregated result. |

**Never sum these distinct counters into one “call count.”** They measure different layers. A Client timeout does not tell you whether the Server started its handler; a Server may re-execute due to a Client retry even though the Host sees only one logical result.

### 2.1. Counting Example with Retries

Suppose one workflow calls `shipping.quote` once, the MCP Client tries up to two attempts, and both reach the Server. On each execution, the Server tries calling the Shipping API up to two attempts. Theoretical counts if every retry triggers:

```text
User workflow count          = 1
Logical shipping.quote count = 1
MCP tools/call attempts      = 2
Server handler executions    = 2
Shipping API attempts        = 4
Model calls                  = 2 (one tool-selection call and one final call)
```

Actual counts depend on whether errors happen early or late, gateway retries, caching, and Server idempotency handling. Only **instrumentation at each boundary** verifies reality; never infer backend attempt counts by multiplication in general.

### 2.2. Count at Start or at Completion?

A counter incremented at **start** shows incoming demand. A counter incremented at **completion** with an `outcome` label shows the success/failure breakdown. These two counters need not match at any instant because requests may still be in flight.

An easy-to-follow model:

- `app.mcp.tool.attempts.started`: incremented when the gateway begins an MCP attempt.
- `app.mcp.tool.attempts.completed`: incremented **exactly once** when an attempt reaches a terminal outcome.
- `app.mcp.tool.inflight`: gauge of attempts currently waiting, incremented on start and decremented in `finally`.
- `app.mcp.tool.logical.calls`: incremented once per logical Host tool need, **not** incremented on retries.
- `app.mcp.tool.retry.attempts`: counts extra attempts; can be derived from attempts minus logical calls when scopes align, but better tracked explicitly when policy needs it.

These are **application-proposed metric names**, not default metrics built into Spring AI or the MCP Java SDK.

## 3. Measurement Boundaries: Host, Client, Server, and Downstream

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / Spring AI
    participant M as Model
    participant C as MCP Client
    participant S as MCP Server
    participant D as Backend
    U->>H: Question
    Note over H: workflow span starts
    H->>M: Model turn 1
    M-->>H: Tool proposal
    H->>H: Policy/validation
    H->>C: Tool invocation
    Note over H,C: Client attempt timer starts
    C->>S: tools/call
    Note over S: Server handler timer starts
    S->>D: Downstream attempt
    D-->>S: Data or error
    S-->>C: CallToolResult or error
    Note over S: Server handler timer stops
    C-->>H: Result or exception
    Note over H,C: Client attempt timer stops
    H->>M: Model turn 2
    M-->>H: Answer
    H-->>U: Response
    Note over H: workflow span stops
```

A single call involves distinct latency intervals:

| Measurement Point | Time Included | Not Guaranteed to Include |
| --- | --- | --- |
| **Host workflow duration** | From receiving user request until response/stream close. | Backend work continuing after Host timeout. |
| **Model request duration** | Model/provider round trip, including streaming if applicable. | Time tools execute inside the application. |
| **Tool callback duration** | Policy checks, queueing, MCP call, and response mapping. | Model time spent before proposing the tool. |
| **MCP Client attempt duration** | Sending request over transport and waiting for response/error/timeout. | Backend processing **after** the Client gives up waiting. |
| **MCP Server handler duration** | Validation, authorization, service calls, and near-handler serialization. | Time before reaching the handler or after client receives response. |
| **Downstream call duration** | Waiting for Orders/Shipping API, DB, or gRPC. | Model overhead or other callbacks. |
| **Queue/acquire wait duration** | Waiting for a semaphore, worker, or connection pool. | Business logic after acquiring the resource. |

If the Client sees 12 seconds while the Server handler only took 2 seconds, inspect transport, proxies, queueing, and serialization. If the Server handler took 11 seconds with 10 seconds in the Shipping API, optimize the backend or tune timeout/retry policies instead of just tweaking the model prompt.

### 3.1. Do Not Assume Every Span Propagates Automatically Across MCP

Spring Boot/Micrometer can create trace spans within the same application and across instrumented HTTP clients. However, **MCP over STDIO or Streamable HTTP does not guarantee end-to-end trace context propagation by default** across every Spring AI/MCP Java SDK release.

If the Host, Client, and Server support context propagation for your transport and instrumentation, you can get a cross-component trace. If not, link them via appropriate **correlation IDs and span links**, without inventing non-existent standard JSON-RPC fields or stuffing trace headers into model-controlled `arguments`.

### 3.2. Where Root Traces Originate

A trace usually starts at the Host's inbound HTTP request or an internal job/message handled by the Host. Record internal user workflow IDs and identify the MCP Server connection via `configuredServerId`. An MCP Server may start its own root trace if it receives no incoming context; never assume both traces share an ID without a verified propagation mechanism.

## 4. Defining Consistent Outcomes Before Measuring Error Rates

Error rates only make sense when every team agrees on what constitutes success, error, and timeout.

An **application-defined** enum:

| Outcome | Meaning at the MCP Client Boundary | Is It Business Success? |
| --- | --- | --- |
| `success` | Client receives a non-error `CallToolResult` matching the expected contract. | Only after business/authorization checks pass. |
| `tool_error` | Receives `CallToolResult.isError=true`. | No; handler/tool reported an error. |
| `rpc_error` | Receives a JSON-RPC `error` (e.g., invalid method/params). | No. |
| `transport_error` | Broken HTTP/STDIO/stream, session failure, no valid MCP response. | Unknown for write operations. |
| `timeout` | Client or boundary deadline expired. | Unknown for write operations. |
| `cancelled` | Host/Client requested cancellation and stopped waiting per policy. | Does not prove Server rollback. |
| `unknown` | Insufficient information to classify or outcome disputed. | Cannot conclude yet. |
| `denied` | Host policy blocked the call **before** sending `tools/call`. | No MCP attempt occurred; record in a separate policy metric. |

**Important:** `denied` should not enter the `MCP attempts` denominator if the Host never **sent a request**. It belongs on a separate counter, such as `app.mcp.tool.policy.decisions` with `decision=deny`. Mixing pre-call policy blocks into “MCP success rate” distorts the denominator.

### 4.1. Three MCP Error Surfaces Are Not the Same

Example **tool execution error**:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {"type": "text", "text": "SHIPPING_API_TIMEOUT: unable to compute rate."}
    ],
    "isError": true
  }
}
```

Example **JSON-RPC error**:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

A **transport error** may produce no JSON-RPC message at all—for example, an STDIO process exiting or an HTTP connection closing while the Client waits. A **timeout** may also produce no `CallToolResult`.

Therefore, outcome counters must sit at a layer that **knows exactly which surface was received**. Do not parse text like `SHIPPING_API_TIMEOUT` as a standard protocol error; that is merely an illustrative business error code.

### 4.2. Which Layer Timed Out?

A workflow can time out at:

- the model provider while selecting tools;
- the Host overall deadline before the callback even runs;
- the MCP Client while waiting on `tools/call`;
- the MCP Server while waiting on a backend;
- the Shipping API HTTP client or database;
- a reverse proxy due to stream idle limits.

These events can be **causally related, so they must not be blindly summed as independent MCP timeouts**. A downstream timeout may be returned by the Server as `CallToolResult.isError=true` before the Client's deadline expires. At the Client, the outcome is **`tool_error`**, while the Server records a **downstream timeout**; the same incident yields two distinct boundary observations.

Solution: preserve **layer/source labels** and keep each component's metrics distinct. Do not also record `timeout` on the Client if the Client received an error `CallToolResult` within its own deadline.

## 5. Formulas for Call Counts, Error Rate, and Timeout Rate

Suppose we are measuring **completed MCP Client attempts** over a 5-minute window for configured Server `orders-prod` and tool `orders.lookup`.

**Call counts:**

```text
attempts_started_total = actual attempts dispatched
attempts_completed_total = attempts reaching a terminal outcome
logical_calls_total = Host logical tool requests
retry_attempts_total = additional attempts after the first
```

At any instant, `started - completed` can be positive due to in-flight requests or dropped telemetry. Never rely on that difference as a permanent in-flight gauge across process restarts, counter resets, or partially aggregated pods.

**Error rate over completed attempts:**

```text
error_rate =
  (tool_error + rpc_error + transport_error + timeout)
  / all_completed_attempts
```

Decide explicitly whether `cancelled` and `unknown` belong in the **denominator** or are tracked separately. This example includes **all terminal outcomes** in the denominator, while **excluding cancelled/unknown from the error-rate numerator** and tracking their own rates. If your product treats system-initiated cancellations as errors, create **a separate SLI** and name it explicitly rather than silently changing the definition.

**MCP Client timeout rate:**

```text
client_timeout_rate =
    completed_attempts{outcome="timeout"}
    / all_completed_attempts

client_timeout_share_of_failures =
    completed_attempts{outcome="timeout"}
    / completed_attempts{outcome in ERROR_OUTCOMES}
```

These two formulas answer different questions: timeouts as a fraction of **total traffic** vs. timeouts as a share of **failures**.

### 5.1. Concrete Calculation Example

Over 5 minutes, a tool records:

| Outcome | Attempts |
| --- | ---: |
| `success` | 920 |
| `tool_error` | 30 |
| `rpc_error` | 5 |
| `transport_error` | 10 |
| `timeout` | 25 |
| `cancelled` | 8 |
| `unknown` | 2 |
| **Total completed** | **1,000** |

Using the **definitions above**:

- Error attempts = 30 + 5 + 10 + 25 = **70**.
- Error rate = 70 / 1,000 = **7%**.
- Timeout rate = 25 / 1,000 = **2.5%**.
- Timeout share of failures = 25 / 70 ≈ **35.7%**.
- Cancelled rate = 8 / 1,000 = **0.8%**.
- Unknown rate = 2 / 1,000 = **0.2%**.

Counting only `tool_error` would yield a 3% error rate, **missing** JSON-RPC, transport, and timeout failures. Conversely, adding downstream timeouts to the Client error count would **double-count the same attempt**.

### 5.2. Windows and Denominators Must Align

Do not compute p95 over a 1-hour window while computing error rate over a 1-minute window and then claim they moved together. Specify:

- time window (`1m`, `5m`, `1h`);
- whether each metric measures **logical calls**, **MCP attempts**, or **Server handler executions**;
- scope across `configuredServerId`, tool, environment, and region;
- handling of retries, cancellations, and in-flight requests;
- handling of counter resets during process restarts.

On low-traffic systems, 1 error out of 2 attempts yields a 50% error rate without proving a sustained trend; alerts need a **minimum volume threshold** or a longer evaluation window.

## 6. Latency: Averages, Percentiles, and Distributions

### 6.1. From When to When Do We Measure?

An `MCP client attempt latency` needs a crisp boundary:

> Elapsed time from **right before the Client sends `tools/call`** until the Client receives a complete response or stops waiting due to timeout/exception.

It may include serialization, transport, Server queueing, handler execution, and response delivery, but **excludes** model thinking time before proposing the tool.

A `Server handler latency` begins when the Server dispatches the request to the handler and ends when the handler returns or throws per the SDK. Measuring both lets you inspect the gap, but do not simply subtract Server p95 from Client p95 to estimate p95 network latency; **percentiles do not add or subtract like durations of a single trace**.

### 6.2. Why Do We Need p50/p95/p99?

| Metric | Interpretation | Limitation |
| --- | --- | --- |
| **Average (mean)** | Mean latency across all observations. | Easily masked by skewed tails; hides the slowest user experience. |
| **p50** | Roughly 50% of observations have latency ≤ this value. | Hides tail latency. |
| **p95** | Roughly 95% of observations ≤ this value. | Requires enough samples to be meaningful. |
| **p99** | Roughly 99% of observations ≤ this value. | Sensitive to small sample sizes, yet vital for tail latency. |
| **Histogram bucket** | Counts observations within duration thresholds. | Buckets must be chosen to align with SLAs. |
| **Max** | Highest latency observed in the window/aggregation. | Depends heavily on backend reset/window semantics. |

Suppose `orders.lookup` has p50 = 110 ms, p95 = 650 ms, p99 = 1.8 s. If the tool SLA is “95% within 500 ms,” a fast p50 **does not compensate** for missing the p95 target.

### 6.3. Never Collapse Timeouts into Low Latency

If the MCP Client waits 10 seconds and times out, that attempt's latency is **around 10 seconds**, not 0. Recording the `Timer` only in the success branch can make measured p95 look artificially fast even while 10% of requests time out.

Therefore, record the timer in `finally` for **every terminal attempt**, regardless of success, tool error, timeout, or transport failure. Meanwhile, if the backend continues running after a Client timeout, the `Client timer` stops when the Client expires while the `Server timer` may keep running until the Server finishes. Each metric retains its own scope.

### 6.4. Histograms vs. Client-Side Percentiles

Use histogram buckets when you need to **aggregate across multiple instances/pods** and compute cluster-wide p95/p99. Never average per-pod p95 values; that math does not produce the true system-wide p95.

Micrometer `Timer` can publish histogram/SLO buckets tailored to your registry. Configure thresholds aligned with real targets—such as 100 ms, 300 ms, 1 s, 3 s, 10 s—and evaluate overhead/cardinality before enabling fine-grained buckets for every tool.

## 7. Recommended Per-Tool Metric Set

The names below are **application-proposed conventions**, with no guarantee that Spring AI or the MCP Java SDK emits them by default.

| Micrometer Metric | Type | Low-Cardinality Labels | Purpose |
| --- | --- | --- | --- |
| `app.mcp.tool.attempts.started` | Counter | `server_id`, `tool` | Rate at which MCP attempts begin. |
| `app.mcp.tool.attempts.completed` | Counter | `server_id`, `tool`, `outcome` | Success/error/timeout per finished attempt. |
| `app.mcp.tool.duration` | Timer + histogram | `server_id`, `tool` | Client attempt latency, including errors. |
| `app.mcp.tool.inflight` | Gauge/LongTaskTimer | `server_id`, `tool` | Requests currently waiting at Client. |
| `app.mcp.tool.logical.calls` | Counter | `server_id`, `tool` | Host-initiated logical tool demand. |
| `app.mcp.tool.policy.decisions` | Counter | `server_id`, `tool`, `decision` | Tools blocked before MCP dispatch. |
| `app.mcp.server.handler.duration` | Timer | `server_id`, `tool` | Server handler execution latency. |
| `app.mcp.downstream.duration` | Timer | `service`, `operation` | Dependent service latency. |
| `app.mcp.downstream.failures` | Counter | `service`, `failure_kind` | Distinct backend errors. |
| `app.mcp.tool.late_responses` | Counter | `server_id`, `tool` | Responses arriving after timeout/close. |
| `app.mcp.catalog.refresh.duration` | Timer | `server_id`, `kind` | Latency of `tools/list`, `resources/list`, `prompts/list`. |
| `app.mcp.connection.state` | Gauge | `server_id`, `state` per design | Ready vs. disconnected state. |

**Never share the exact same metric name between Client and Server if they measure different boundaries or definitions.** The table explicitly separates `app.mcp.tool.duration` (Client side) from `app.mcp.server.handler.duration`.

### 7.1. Choosing Labels Before Instrumenting

Useful labels:

- `server_id`: value from **Host configuration**/registry, never an arbitrary string from a response.
- `tool`: tool name mapped from an **approved catalog**.
- `outcome`: stable enum such as `success`, `tool_error`, `rpc_error`, `transport_error`, `timeout`, `cancelled`, `unknown`.
- `transport`: small closed set such as `stdio`, `streamable_http` when meaningful.
- `environment`: dev/staging/prod configured by deployment.
- `service` and `operation` downstream: finite sets.

Never turn `orderId`, `ticketId`, user ID, unbounded tenant ID, raw URI, prompt, exception message, session ID, JSON-RPC ID, request ID, or free-form tool arguments into **metric labels**. Per-request values cause **high cardinality**, driving up time-series counts, memory, cost, and data exposure risks.

### 7.2. Cardinality Explosion Example

Suppose you have:

```text
8 MCP Servers
× 20 tools/server
× 7 outcome values
× 4 environments
= 4,480 label combinations for a single counter
```

And that is before counting histogram buckets, regions, pods, and other tags. Adding a per-request `orderId` lets time-series counts grow linearly with order volume, **no longer bounded by your finite tool catalog**.

Restrict Server/tool labels using an allowlist; for unapproved dynamic tools, group under `other` and log controlled details to traces/logs rather than creating unbounded series.

## 8. Three-Signal Architecture: Metrics, Traces, and Logs

```mermaid
flowchart TD
    A[Spring AI Host + MCP Client] --> M[Metrics: Counter Timer Gauge]
    A --> T[Traces: workflow/model/tool spans]
    A --> L[Structured Logs: request phase & error]
    B[MCP Server + Backend] --> M
    B --> T
    B --> L
    M --> O[Monitoring backend: time series]
    T --> R[Tracing backend]
    L --> G[Log storage]
    O --> D[Dashboard + Alerts]
    R --> D
    G --> D
```

The three signals complement each other:

| Signal | Best Question Answered | Weakness Alone |
| --- | --- | --- |
| **Metrics** | “Which tool errored most in the last 5m? Did p95 rise?” | Does not always pinpoint where a specific request got stuck. |
| **Traces** | “Did this request spend its time in the model or Shipping API?” | Sampling can omit requests; cannot replace full system counters. |
| **Logs** | “Why did policy deny or the tool reject args?” | Easy to leak sensitive data and unreliable for SLIs if sampled. |

### 8.1. Suggested Tracing Span Topology

```text
host.workflow
  ├── model.call (tool selection)
  ├── tool.logical.invoke: orders.lookup
  │    └── mcp.client.tools_call: orders-prod / orders.lookup
  │         └── mcp.server.tools_call (if context propagation exists)
  │              └── downstream.orders.get
  ├── tool.logical.invoke: shipping.quote
  │    └── mcp.client.tools_call: shipping-prod / shipping.quote
  │         └── mcp.server.tools_call (if context propagation exists)
  │              ├── downstream.orders.get
  │              └── downstream.shipping.quote
  └── model.call (final response)
```

These are **illustrative span names**, not a default Spring AI span catalog. Verify the tracing instrumentation of your active release; if the MCP Server does not receive trace context, both sides will record separate traces that you link using permitted correlation metadata instead of assuming automatic parent/child hierarchy.

### 8.2. Traces Do Not Replace Counters Under Sampling

If trace sampling retains only 10% of requests, you cannot count tool invocations by multiplying span counts by 10—especially when error sampling differs from success sampling. Official call counts and error rates must come from **metrics instrumented on every attempt**, unless your system explicitly designs statistically sound sampled estimators.

## 9. Building a Baseline Dashboard Before Optimizing

Your dashboard should guide operators from system overview down to a specific tool.

| Panel | Scope | Measurement |
| --- | --- | --- |
| **Calls/min by tool** | `server_id` + `tool` | `rate(attempts.started)` or counter increase over window. |
| **Outcome breakdown** | Tool and outcome | Counts of `success`, `tool_error`, `rpc_error`, `transport_error`, `timeout`, etc. |
| **Error rate** | Tool | Sum of error outcomes / all completed attempts. |
| **Timeout rate** | Tool | `timeout` / all completed attempts. |
| **p50/p95/p99 latency** | Tool | Derived from agreed histogram/SLI. |
| **In-flight requests** | Tool | Gauge of waiting requests or `LongTaskTimer`. |
| **Retry amplification** | Tool | MCP attempts / logical tool calls over aligned windows. |
| **Client vs. Server latency** | Tool and Server | Compare aligned measurements with traces to explain gaps. |
| **Downstream errors/latency** | Service/operation | Separates slow backends/APIs from transport. |
| **Top contributors** | Tool | Ranked by total error attempts, timeout attempts, or latency budget. |

### 9.1. Two Error Rankings Mean Different Things

- **High error rate:** tool A fails 50 of 100 requests = 50%; severe proportionally, small volume.
- **High absolute error count:** tool B fails 1,000 of 50,000 requests = 2%; may impact far more users.

Inspect **both rates and absolute counts**, weighted by business criticality. Two failures on a refund tool may deserve higher priority than 100 failures on a public search tool if they leave transactions in an unknown state.

### 9.2. Watching for Retry Surges

If `logical_calls` stays flat while `attempts.started` spikes, either the retry policy changed or backend health degraded. Note that the ratio of two counters can be skewed over very short windows if logical calls and attempts finish in different buckets. For reliable diagnosis, use wider windows, trace correlation, or a dedicated `retry_attempts` metric.

## 10. Per-Tool SLI/SLO and Error Budgets

An **SLI (service level indicator)** measures service quality; an **SLO (service level objective)** sets the target over a time window. An SLA is a product/contract commitment, not synonymous with internal SLOs.

Example SLOs for `orders.lookup` (illustrative, not MCP defaults):

- **Availability SLI:** 99.5% of completed MCP attempts succeed over a 30-day rolling window. Policy must specify how `cancelled` and `unknown` are treated.
- **Latency SLI:** 95% of completed attempts return a valid result in ≤ 600 ms.
- **Timeout SLI:** ≤ 0.2% of completed attempts end with an MCP Client timeout.
- **Data integrity SLI:** 100% of business-consumed results pass authorization and validation; this is not a latency metric.

For `payments.refund`, SLIs may prioritize **correctness, duplicate transaction rate, `UNKNOWN` outcome count, and reconciliation time** over raw p95 latency.

### 10.1. Error Budget

If the success-rate SLO is 99.5% over a window of 100,000 completed attempts, the error budget is:

```text
Allowed unsuccessful attempts
= total attempts × (1 − target success rate)
= 100,000 × 0.005
= 500 attempts
```

This formula works for burn-rate tracking only when success and error are crisply defined. If user-initiated `cancelled` should not count as an error, exclude it in the SLI policy from day one. Never change the formula mid-window just to make a dashboard look greener.

### 10.2. Alert on Burn Rate, Not Tiny Spikes

A low-traffic tool can hit a 100% 1-minute error rate from a single failed request. Consider:

- a minimum completed-attempt count in the window;
- paired short and long windows to separate brief bursts from sustained incidents;
- severity tiers matched to tool criticality;
- tracking absolute error counts alongside percentages;
- SLO burn-rate alerts instead of context-free static thresholds;
- dedicated alerts on `UNKNOWN` outcomes for write tools.

Latency thresholds should rest on **baselines and business context**, never arbitrarily applying 500 ms to both a lookup tool and a report generator that legitimately runs for tens of seconds.

## 11. Labeling Hygiene, Security, and Cardinality Limits

Observability can become a **data exfiltration channel** if metrics, logs, or traces store values supplied by models or external Servers.

### 11.1. Values That Must Never Be Metric Tags

- API keys, Bearer tokens, OAuth sessions, passwords, and HTTP authorization headers;
- `Mcp-Session-Id`, raw request/correlation IDs, user addresses;
- `orderId`, `customerId`, emails, phone numbers, personal ticket IDs;
- tool arguments and raw `CallToolResult.content[]` outputs;
- prompt text, resources, and URIs containing sensitive query parameters;
- exception messages that may embed user inputs, URLs, or tokens.

Such values may need **redaction** or complete omission from logs/traces too. Only place correlation IDs into access-controlled logs with proper retention; never turn them into time-series labels.

### 11.2. Tool Names from External Servers Also Need Guardrails

Tool metadata advertised by an external MCP Server can contain unusual or ever-changing names. Never turn **arbitrary** server-returned names into unbounded labels. Maintain a Host registry/allowlist of approved tool names; fold unapproved names into `unknown_tool` or `other` and log controlled details separately.

If per-tenant visibility is needed, prefer **access-controlled log/trace queries** over embedding individual customer tenant IDs in Prometheus metrics. Coarse bounded tiers (`tier=enterprise/smb`) are acceptable only if non-sensitive and cardinality-bounded.

### 11.3. Sampling, Retention, and Dashboard Access Control

Detailed traces can reveal resource paths or business operations. Policy must govern viewer permissions, TTL, redaction, and sampling. Aggregated metrics typically live longer than raw traces, yet labels must still avoid personal identifiers.

A dashboard shared across teams must not inadvertently expose admin tool names, customer lists, or internal resource catalogs. **Observability access control is part of security.**

## 12. Spring Boot Actuator and Micrometer: Emitting Metrics in Code

Spring Boot provides the **Micrometer** and **Actuator** ecosystem for counters, timers, gauges, and metric export. Depending on version, Spring AI may also publish built-in observations/metrics; inspect what your release already instruments so you avoid **double-recording the same call** by stacking custom wrappers over auto-instrumentation.

Illustrative dependencies for a Spring Boot app exposing a Prometheus endpoint:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Example `application.yml` in a secured deployment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: never
```

In production, **never expose `/actuator/prometheus` to the public Internet**. Restrict network access, authentication/authorization, and scope appropriately. In Kubernetes/Prometheus setups, let internal scrapers pull via a protected endpoint per policy.

**Version note:** Spring Boot properties, registry names, Spring AI observation support, and Prometheus metric name conversion can vary across releases. The examples below are **custom application metrics** with app-chosen names; adding starters alone does not guarantee these exact names appear.

### 12.1. Distinguishing Counter vs. Timer

- **Counter:** monotonically increasing; ideal for attempt counts, error counts, and timeouts. Never decrement a counter when a request finishes.
- **Timer:** records duration of a bounded start/stop interval; usually provides count and total time, plus optional histograms.
- **Gauge:** reflects current state, such as in-flight MCP calls or `READY` connections; never use a gauge for cumulative call counts.
- **LongTaskTimer:** useful for long-running active tasks, though registry and version behavior must be verified.

When tracking error rates via a counter labeled by `outcome`, increment **exactly once in the terminal branch**. Incrementing `timeout` when the Client expires and then incrementing `success` if a late response arrives **double-counts the same attempt**. Late responses deserve **their own event metric**, never altering the Client's recorded terminal outcome.

## 13. Java 17 + Micrometer: Instrumenting an MCP Attempt

The pattern below measures **one physical MCP attempt**, not the entire logical tool invocation or workflow. It serves three goals: bounding tool keys, recording latency even on exceptions, and assigning **one terminal outcome per attempt**.

Types like `ToolRef`, `ToolReply`, `McpRpcFailure`, and `McpTransportFailure` below are **application-defined domain/adapter types**. They are **not** mandatory classes or exceptions from the MCP Java SDK.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

record ToolRef(String configuredServerId, String originalToolName) {}

record ToolReply(boolean isError, String safeSummary) {}

interface ToolWireCaller {
    // Adapter must map SDK errors to clear exception categories.
    ToolReply send(ToolRef ref, Map<String, Object> arguments)
            throws Exception;
}

class McpRpcFailure extends Exception {
    McpRpcFailure(String message) { super(message); }
}

class McpTransportFailure extends Exception {
    McpTransportFailure(String message) { super(message); }
}

final class MeteredMcpAttemptGateway {

    private final MeterRegistry registry;
    private final ToolWireCaller wireCaller;
    private final Set<ToolRef> approvedToolKeys;

    MeteredMcpAttemptGateway(
            MeterRegistry registry,
            ToolWireCaller wireCaller,
            Set<ToolRef> approvedToolKeys) {
        this.registry = Objects.requireNonNull(registry);
        this.wireCaller = Objects.requireNonNull(wireCaller);
        this.approvedToolKeys = Set.copyOf(approvedToolKeys);
    }

    ToolReply callOnce(
            ToolRef tool,
            Map<String, Object> arguments) throws Exception {

        // Never create metric series for arbitrary model-supplied tool names.
        // Per-caller/workflow authorization must still exist on the Host
        // and be re-checked on the MCP Server.
        if (!approvedToolKeys.contains(tool)) {
            throw new SecurityException("Tool not approved by Host");
        }

        String serverId = tool.configuredServerId();
        String toolName = tool.originalToolName();

        Counter.builder("app.mcp.tool.attempts.started")
                .tags("server_id", serverId, "tool", toolName)
                .register(registry)
                .increment();

        long started = System.nanoTime();
        String outcome = "unknown";

        try {
            ToolReply result = wireCaller.send(tool, arguments);
            if (result == null) {
                throw new IllegalStateException("MCP adapter returned null");
            }

            // Adapter must validate response/structuredContent
            // before constructing a ToolReply considered successful.
            outcome = result.isError() ? "tool_error" : "success";
            return result;

        } catch (TimeoutException ex) {
            outcome = "timeout";
            throw ex;

        } catch (McpRpcFailure ex) {
            outcome = "rpc_error";
            throw ex;

        } catch (McpTransportFailure ex) {
            outcome = "transport_error";
            throw ex;

        } finally {
            long elapsedNanos = Math.max(0L,
                    System.nanoTime() - started);

            Timer.builder("app.mcp.tool.duration")
                    .tags("server_id", serverId, "tool", toolName)
                    .description("MCP Client attempt latency")
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300),
                            Duration.ofSeconds(1),
                            Duration.ofSeconds(3),
                            Duration.ofSeconds(10))
                    .register(registry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);

            Counter.builder("app.mcp.tool.attempts.completed")
                    .tags("server_id", serverId,
                          "tool", toolName,
                          "outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
```

### 13.1. Why Does This Java Snippet Not Retry Internally?

`callOnce(...)` records **one physical MCP attempt**. An outer orchestrator may retry a read tool, making each `callOnce(...)` call produce a fresh observation. If the wrapper retried internally while incrementing only one counter, `attempts` would **undercount** actual requests sent to the Server.

Conversely, to measure a **logical invocation**, wrap outside the retry loop:

```text
start logical invocation counter/timer
    attempt #1 -> meteredMcpGateway.callOnce(...)
    if transient read-only failure and budget remains:
        attempt #2 -> meteredMcpGateway.callOnce(...)
end logical invocation with aggregate outcome
```

Never give the logical metric and the attempt metric the same name when their meanings differ.

### 13.2. Adding the `cancelled` Outcome When Needed

The example covers `TimeoutException`, RPC, and transport errors; other exceptions fall into `unknown`. If your adapter exposes a verified cancellation type, add a `catch` before `finally` setting `outcome="cancelled"`. **Never assume every interruption or closed connection means user cancellation**; it may be a technical failure or SDK shutdown.

The adapter must also separate `CallToolResult.isError=true` from output serialization/validation failures. A result with `isError=false` that omits promised `structuredContent` can be classified as a **contract error** in your adapter rather than silently counted as `success`.

### 13.3. Tracking an In-Flight Gauge Without Unbounded Series

You can maintain an `AtomicInteger` per approved `ToolRef`. Increment on attempt start and decrement in `finally`. Register the gauge **once per tool**—never create a new gauge per request or add `requestId` as a tag.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class ToolInflightRegistry {
    private final ConcurrentHashMap<ToolRef, AtomicInteger> values =
            new ConcurrentHashMap<>();

    ToolInflightRegistry(MeterRegistry meters, Set<ToolRef> knownTools) {
        for (ToolRef ref : knownTools) {
            AtomicInteger value = new AtomicInteger(0);
            values.put(ref, value);

            Gauge.builder("app.mcp.tool.inflight", value, AtomicInteger::get)
                    .tags("server_id", ref.configuredServerId(),
                          "tool", ref.originalToolName())
                    .register(meters);
        }
    }

    void started(ToolRef ref) {
        AtomicInteger value = values.get(ref);
        if (value != null) {
            value.incrementAndGet();
        }
    }

    void finished(ToolRef ref) {
        AtomicInteger value = values.get(ref);
        if (value != null) {
            value.decrementAndGet();
        }
    }
}
```

This snippet assumes a **static registry**; when Servers dynamically add or remove tools, manage gauge/meter lifecycles and cap cardinality. Never allow `finished` to run twice or without a matching `started`, or the gauge will turn negative; production code should tie scopes to a guaranteed once-only close/`finally` guard.

### 13.4. Do Not Measure Latency with Wall-Clock System Time

Use `System.nanoTime()` for elapsed time **within the same process**. Avoid `System.currentTimeMillis()` for short durations where clock adjustments can skew readings. Never pass raw `nanoTime()` values from Host to Server to subtract them, as monotonic clocks across processes do not share an origin.

## 14. Java/JUnit 5: Verifying Metrics Never Double-Count

You can test instrumentation **without a live MCP Server or model** using Micrometer's `SimpleMeterRegistry` and a fake `ToolWireCaller`.

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeoutException;

import static org.junit.jupiter.api.Assertions.*;

class MeteredMcpAttemptGatewayTest {

    private final ToolRef tool =
            new ToolRef("orders-prod", "orders.lookup");

    @Test
    void successCountsOneCompletedAttemptAndOneTimerRecord()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            ToolWireCaller fake = (ref, args) ->
                    new ToolReply(false, "OK");

            var gateway = new MeteredMcpAttemptGateway(
                    meters, fake, Set.of(tool));

            gateway.callOnce(tool, Map.of("orderId", "DH-2048"));

            double successes = meters
                    .get("app.mcp.tool.attempts.completed")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup",
                          "outcome", "success")
                    .counter()
                    .count();

            Timer timer = meters.get("app.mcp.tool.duration")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup")
                    .timer();

            assertEquals(1.0, successes);
            assertEquals(1L, timer.count());
        }
    }

    @Test
    void timeoutHasOneTerminalOutcomeAndLatencyRecord()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            ToolWireCaller fake = (ref, args) -> {
                throw new TimeoutException("client deadline exceeded");
            };

            var gateway = new MeteredMcpAttemptGateway(
                    meters, fake, Set.of(tool));

            assertThrows(TimeoutException.class,
                    () -> gateway.callOnce(tool, Map.of()));

            double timeouts = meters
                    .get("app.mcp.tool.attempts.completed")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup",
                          "outcome", "timeout")
                    .counter()
                    .count();

            long observations = meters.get("app.mcp.tool.duration")
                    .tags("server_id", "orders-prod",
                          "tool", "orders.lookup")
                    .timer()
                    .count();

            assertEquals(1.0, timeouts);
            assertEquals(1L, observations);
        }
    }

    @Test
    void unapprovedToolDoesNotProduceMcpAttempt()
            throws Exception {

        try (var meters = new SimpleMeterRegistry()) {
            var gateway = new MeteredMcpAttemptGateway(
                    meters,
                    (ref, args) -> new ToolReply(false, "OK"),
                    Set.of(tool));

            var notApproved =
                    new ToolRef("admin-prod", "admin.exportAllOrders");

            assertThrows(SecurityException.class,
                    () -> gateway.callOnce(notApproved, Map.of()));

            assertNull(meters.find("app.mcp.tool.attempts.started")
                    .tags("server_id", "admin-prod",
                          "tool", "admin.exportAllOrders")
                    .counter());
        }
    }
}
```

This is a sample JUnit test and requires Micrometer/JUnit/Jackson/SDK dependencies aligned with your project. The example classes are lesson domain/test types; when splitting into real Java files, organize imports, visibility, and packages to match your project structure.

**Limitation:** `SimpleMeterRegistry` proves counters and timers update, **not that Prometheus scrapes them, histogram buckets export properly, or traces connect across MCP**. Those require dedicated exporter and transport integration tests.

## 15. PromQL: Querying Call Counts, Error Rate, Timeout Rate, and p95

When exporting the lesson's custom metrics through a **Prometheus registry**, Micrometer typically converts dots to underscores and appends suffixes like `_total` for counters or `_seconds_bucket` for timer histograms. **Verify actual metric names at the protected `/actuator/prometheus` endpoint**, as naming conventions and exporter versions can differ.

The queries below assume these series names:

- `app_mcp_tool_attempts_started_total`
- `app_mcp_tool_attempts_completed_total`
- `app_mcp_tool_duration_seconds_bucket`

### 15.1. Requests/sec and 5-Minute Counts

```promql
sum by (server_id, tool) (
  rate(app_mcp_tool_attempts_started_total[5m])
)
```

```promql
sum by (server_id, tool) (
  increase(app_mcp_tool_attempts_started_total[5m])
)
```

The first query computes average **attempts/sec over a 5-minute window**; multiply by 60 for attempts/min. The second shows attempts increased over the window; Prometheus may extrapolate fractional values due to scraping alignment or counter resets, so it is not guaranteed to match exact integer business log counts.

### 15.2. Per-Tool Error Rate

```promql
sum by (server_id, tool) (
  rate(
    app_mcp_tool_attempts_completed_total{
      outcome=~"tool_error|rpc_error|transport_error|timeout"
    }[5m]
  )
)
/
clamp_min(
  sum by (server_id, tool) (
    rate(app_mcp_tool_attempts_completed_total[5m])
  ),
  0.000001
)
```

This query reflects the policy in section 5: `cancelled` and `unknown` are included in the **denominator** and excluded from the numerator. If your operations team adopts a different SLI definition, **update both the query and dashboard annotations together**.

`clamp_min` prevents division by near-zero denominators, **but does not make low-sample metrics statistically reliable**. At zero traffic, a series may disappear entirely; configure alerts to handle missing data per policy.

### 15.3. Timeout Rate

```promql
sum by (server_id, tool) (
  rate(
    app_mcp_tool_attempts_completed_total{outcome="timeout"}[5m]
  )
)
/
clamp_min(
  sum by (server_id, tool) (
    rate(app_mcp_tool_attempts_completed_total[5m])
  ),
  0.000001
)
```

This measures **MCP Client attempt timeouts** recorded by the wrapper, not all model or downstream timeouts. If the Shipping API times out and the Server returns `isError=true` in time, the Client outcome is `tool_error`, not `timeout`.

### 15.4. p95 Latency from Histograms

When the Timer/exporter emits configured buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, server_id, tool) (
    rate(app_mcp_tool_duration_seconds_bucket[5m])
  )
)
```

Results are in **seconds** per Prometheus Timer histograms. Multiply by 1,000 in dashboards to display milliseconds. Classic histograms require keeping the `le` label; native histograms or other registries use different syntax.

**Never compute cluster-wide p95 via `avg(per_instance_p95)`.** Aggregate histogram buckets first, then apply `histogram_quantile`. If histograms are not enabled, `_bucket` series will not exist; plain counter/timer metrics cannot yield true p95 on their own.

### 15.5. Top Tools by Absolute Errors

```promql
topk(
  10,
  sum by (server_id, tool) (
    increase(
      app_mcp_tool_attempts_completed_total{
        outcome=~"tool_error|rpc_error|transport_error|timeout"
      }[1h]
    )
  )
)
```

Pair this with top error-rate panels so low-traffic tools with high failure rates are not overlooked.

### 15.6. Filter Queries by Environment

If monitoring covers dev, staging, prod, or multiple clusters, filter by your deployment's `environment`/`cluster` labels (when configured) so environments never mix. Never let a “prod p95” dashboard accidentally aggregate staging load tests.

## 16. OpenTelemetry/Tracing: Correlating Model, MCP, and Backend

A useful trace lets you isolate:

- Was the first model turn slow or was the tool phase slow?
- Was the tool callback waiting on a semaphore or had it already sent `tools/call`?
- Did the MCP Server spend time in its handler or in the Shipping API?
- Did retries generate extra attempts?
- Did the timeout happen on the Host or downstream?
- Did a response arrive late after the deadline or before the Host stopped waiting?

### 16.1. Span Names and Permitted Attributes

Example attributes with **sensible cardinality**:

```text
span: app.mcp.client.tools_call
  mcp.server.id = "shipping-prod"
  mcp.tool.name = "shipping.quote"
  mcp.transport = "stdio"
  mcp.protocol.version = "2025-06-18"
  app.tool.attempt.number = 2
  app.tool.outcome = "timeout"
  app.workflow.class = "shipping_quote"
```

These span and attribute names are **application conventions**, not mandatory OpenTelemetry semantic conventions. Only use trusted `configuredServerId`; never place raw order IDs, customer emails, tokens, prompts, or structured content in span attributes.

**Note:** `attempt.number` should stay a small bounded integer on spans rather than a metric tag; request IDs and correlation values can appear in access-controlled trace metadata if policy permits, but must never become metric dimensions.

### 16.2. Wrapping Adapters with Observation

Micrometer `Observation` can create spans and timers according to your configured instrumentation and registry. A **Java pseudocode sketch using the Observation API**:

```java
// Illustrative example in an app with a configured ObservationRegistry.
// Do not reuse the same metric name as a custom Timer if it double-counts.

Observation observation =
        Observation.createNotStarted("app.mcp.client.tools_call",
                observationRegistry)
            .lowCardinalityKeyValue("mcp.server.id", configuredServerId)
            .lowCardinalityKeyValue("mcp.tool.name", originalToolName);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    return mcpGateway.callTool(arguments);
} catch (Exception exception) {
    observation.error(exception);
    throw exception;
} finally {
    observation.stop();
}
```

Check against your **exact Micrometer/Spring AI version**, `ObservationHandler`/tracing bridge setup, export sampling, and how the MCP SDK forwards context. Starting an `Observation` on the Host **does not automatically make the Server-side span a child** across STDIO or HTTP.

### 16.3. Never Assume Context Automatically Crosses MCP

Over HTTP, tracing can travel via headers if an instrumented HTTP client/server supports it and the header is permitted. Over STDIO, use an SDK/protocol-compatible correlation mechanism; never inject `traceparent` into tool `params.arguments` unless it is an explicit business parameter. If you use an extension, document its contract and version clearly.

When propagation is unavailable, instrument both sides independently and correlate via **timestamps, configured server IDs, appropriate request correlation, and controlled logs**. Never fabricate a trace graph claiming parent/child links the system never propagated.

### 16.4. Model Spans Differ from Tool Spans

A model call can consume many tokens and seconds regardless of MCP Server speed. Separate `model.provider.request` from `mcp.client.tools_call`. If the final model turn times out **after a write tool already committed**, the trace must show the tool succeeded and the model failed; the application must never automatically retry the write tool just because an overall chat exception occurred.

## 17. Tying Metrics to Retries, Cancellations, and Late Responses

### 17.1. One Attempt Has Exactly One Terminal Outcome

An instrumentation state machine pattern:

```mermaid
stateDiagram-v2
    [*] --> STARTED: Send MCP attempt
    STARTED --> SUCCESS: Result isError!=true & valid contract
    STARTED --> TOOL_ERROR: Result isError=true
    STARTED --> RPC_ERROR: JSON-RPC error
    STARTED --> TRANSPORT_ERROR: Disconnect/transport parse error
    STARTED --> TIMEOUT: Client deadline exceeded
    STARTED --> CANCELLED: Cancellation confirmed at Host
    STARTED --> UNKNOWN: Unclassifiable
    TIMEOUT --> LATE_RESULT: Late response (separate event)
    SUCCESS --> [*]
    TOOL_ERROR --> [*]
    RPC_ERROR --> [*]
    TRANSPORT_ERROR --> [*]
    CANCELLED --> [*]
    UNKNOWN --> [*]
    LATE_RESULT --> [*]
```

**This is an application telemetry model**, not the MCP protocol state machine. An attempt that already recorded terminal `TIMEOUT` never flips to `SUCCESS` in the completed counter if a late response arrives; instead, emit `late_response` and reconcile if side effects occurred.

### 17.2. Late Responses Must Be Measured Separately

If the Server returns a result after the Client timed out, you can track:

- `app.mcp.tool.late_responses` incremented once;
- delta between timeout expiration and late-result arrival, if the transport still observes it;
- actual backend outcome once verified;
- count of operations needing reconciliation and reconciliation duration.

Not every Client or transport retains visibility into late responses once the pending request is discarded. When absent, **never report `late_response=0` as proof the Server stopped working**; it only means the Client could not observe the event.

### 17.3. Retry Amplification

One logical call can spawn multiple attempts. Track:

```text
retry_amplification =
    mcp_attempts_started
    / logical_tool_calls_started
```

A ratio of 1.0 normally means one attempt per logical call. A ratio of 1.6 may reflect retries or extra calls; verify exact mapping and aligned windows. Do not apply this formula blindly if one logical operation intentionally fans out into multiple distinct MCP calls without separating the concepts.

A single user question can invoke several independent tools; that is **not retry amplification**. Carry a `logicalInvocationId` in internal traces (never as a metric label) to confirm which attempts belong to the same logical action.

### 17.4. Cancellation Does Not Prove Rollback

When the Host times out and sends `notifications/cancelled` (if supported by your SDK/version), track two distinct signals:

- Client requested cancellation: `cancellation_requested`.
- Backend confirmed stopping before side effects: `cancellation_effective` or equivalent business state, only when backed by evidence.

Never group both as `cancelled` and assume no transaction happened. For `orders.cancel`, `payments.refund`, and `email.send`, `UNKNOWN` outcomes must be reconciled via operation IDs/idempotency rather than blind retries.

## 18. Observing Catalog, Session, and Server Changes

Per-tool tracking is not keyed by tool name alone. In a multi-Server Host, maintain explicit keys:

```text
ToolKey = (configuredServerId, originalMcpToolName)
ConnectionIdentity = (configuredServerId, connectionEpoch)
```

A Server may update its tool list, schemas, or session connection. When the Client receives `notifications/tools/list_changed` in a session that advertised `listChanged`:

1. Record a refresh metric/event (when the Host handles it).
2. Re-fetch `tools/list` across all paginated pages.
3. Validate results and atomically publish the new snapshot.
4. Rebuild/adjust callbacks for subsequent requests after policy checks.
5. Record `catalogGeneration` in internal traces/logs when needed.
6. Prevent stale-epoch callbacks from passing the execution gate.

**Do not infer from `list_changed` that the Server renegotiated capabilities**; protocol versions and capabilities belong to the handshake. If the Server reconnects or reinitializes, log the new `connection_epoch` in **traces/logs**, never as an unbounded incrementing Prometheus label.

### 18.1. Supporting Lifecycle Metrics

| Metric | Why It Helps |
| --- | --- |
| `app.mcp.client.connections.ready` | Shows which Servers are currently available. |
| `app.mcp.client.reconnects` | Detects flapping connections. |
| `app.mcp.catalog.refresh.failures` | Surfaces catalog refresh or pagination errors. |
| `app.mcp.catalog.tools.count` | Tracks published tool count per Server. |
| `app.mcp.tool.policy.decisions` | Reveals which tools the Host/model tries and gets blocked on. |
| `app.mcp.tool.schema.violations` | Catches contract drift after deployments. |

Keep session/epoch numbers in **log/trace fields** or Server-level aggregate metrics; never attach an unbounded epoch as a Prometheus label.

### 18.2. Multiple Servers with Colliding Tool Names

`orders-prod/search` and `catalog-external/search` are **two completely different tools**. If dashboards group only by `tool="search"` without `server_id`, one healthy Server can mask a failing one. Group and filter by both, adding transport/environment where useful.

Never use a self-reported `serverInfo.name` to decide whether a Server has internal privileges; that is metadata, not a security identity.

## 19. Load Testing and Identifying Bottlenecks

Metrics only pay off when they drive real optimization decisions, not blind chasing of a p95 number without understanding root cause.

### 19.1. Three Load Profiles to Test

| Load Profile | Goal | What to Watch |
| --- | --- | --- |
| **Steady state** | Relatively stable traffic. | Baseline throughput, p50/p95, error/timeout rates. |
| **Burst traffic** | Sudden spike in tool calls. | Queue wait, in-flight counts, pool saturation, load shedding. |
| **Fault/degradation** | Downstream latency or errors spike. | Retry amplification, timeout classification, circuit breakers, recovery. |

For STDIO Servers, process counts, CPU/RAM usage, and concurrent request limits behave very differently from centralized HTTP Servers. Never assume all transports share the same throughput or overhead profile.

### 19.2. Measurement and Optimization Loop

1. **Establish a baseline**: calls/s, p50/p95/p99, success/timeout rates per tool.
2. **Reproduce load**: test-appropriate request/tenant volume without production credentials or sensitive data.
3. **Inspect traces**: pinpoint the slowest segment across model/provider, callback queue, transport, and downstream.
4. **Optimize the right layer**: reduce DB queries, add indexes, cap retries, tune pools, cache safely, or eliminate redundant tool calls.
5. **Re-run the identical workload**: compare throughput, p95, errors, CPU/memory, and timeout rates.
6. **Check side effects**: lowering p95 while raising error rates or hurting data consistency is not a successful optimization.

### 19.3. Do Not Cheat Latency by Shrinking Timeouts Too Far

If `shipping.quote` has p95 = 1.8 seconds, setting the MCP Client timeout to 500 ms can make a success-only “response time” dashboard look faster while spiking the timeout rate; that is **truncating work**, not improving performance.

Valid optimization improves **both speed and useful completion rate**. Always evaluate p95 **alongside success/error rates** and timeout definitions. Measuring latency solely on successes misleads dashboards.

### 19.4. Read Tools and Write Tools Have Different Policies

A read tool like `catalog.search` may tolerate bounded retries on transient errors while budget remains. A write tool like `payments.refund` must never automatically retry just because the Client timed out. Key KPIs for write tools include:

- `unknown` outcome rate;
- reconciliation duration;
- idempotency deduplication hits;
- permission/approval failures;
- duplicate side effects (target is usually 0);
- verified completion p95, not just client timeout duration.

Never sacrifice transaction correctness to optimize aggregate latency.

## 20. Per-Tool Metrics, Tracing, and Timeout Test Matrix

Observability tests do not need a live natural-language model. Use **fake MCP Clients/Servers**, scripted tool results, a fake clock, `SimpleMeterRegistry`, and call-counting spies. Then add STDIO/Streamable HTTP integration tests to verify exporters and trace propagation.

| ID | Scenario | Required Metrics and Assertions |
| --- | --- | --- |
| MET-01 | One successful `tools/call`. | Started +1, completed `success` +1, Timer count +1. |
| MET-02 | Calls to two distinct tools. | Separated by `server_id`/`tool`, never merged. |
| MET-03 | One logical call, two MCP attempts via retry. | Logical calls +1, attempts started +2, each attempt gets its own outcome. |
| MET-04 | Server retries downstream three times. | Downstream attempts +3; MCP Client attempt does not become +3. |
| MET-05 | `CallToolResult.isError=true`. | `tool_error` +1, never `success`. |
| MET-06 | JSON-RPC `error`. | `rpc_error` +1, not `tool_error` when no `CallToolResult` exists. |
| MET-07 | STDIO process EOF while waiting. | `transport_error` +1, Timer count +1. |
| MET-08 | HTTP session failure. | `transport_error` or appropriate class; never fake business success. |
| MET-09 | MCP Client deadline expires. | `timeout` +1, Timer records roughly the actual wait time. |
| MET-10 | Shipping API times out, Server returns tool error in time. | Server downstream timeout +1; Client records only `tool_error` +1. |
| MET-11 | First model turn times out before calling tools. | Model timeout metric increments; MCP tool attempts stay unchanged. |
| MET-12 | Final model turn times out after tool succeeds. | Tool `success` remains intact; model timeout recorded separately without re-invoking write tools. |
| MET-13 | Tool blocked by policy before MCP. | Policy deny +1; MCP attempt started/completed stay unchanged. |
| MET-14 | Input/schema fails before MCP call. | Validation metric increments; zero MCP attempts if Host blocked it. |
| MET-15 | Server tool handler fails validation after MCP call. | Client records RPC or tool error matching the actual surface. |
| MET-16 | Attempt throws an unexpected exception. | Completed `unknown` +1, Timer count +1, exception preserved. |
| MET-17 | Host sends cancellation. | Logs `cancellation_requested`; never assumes backend rolled back. |
| MET-18 | Response arrives late after Client timeout. | Does not record a second `success`; `late_response` increments if observable. |
| MET-19 | Late response unobservable because transport closed. | Never infer backend never ran just because `late_response == 0`. |
| MET-20 | Write tool times out after committing. | Marked `UNKNOWN`/reconciled; no blind retry; audit accurate. |
| MET-21 | Two Servers expose `search`. | Metrics separated by `configuredServerId`. |
| MET-22 | External Server advertises ever-changing tool names. | No unbounded labels; grouped as `other` or blocked by registry. |
| MET-23 | Users A/B share one Host. | No user/order IDs in metric tags; no trace leakage. |
| MET-24 | Host reconnects after Server restart. | Server/tool metrics continue; connection epoch does not explode labels. |
| MET-25 | `tools/list_changed` triggers refresh. | Catalog refresh metrics stay separate from tool execution attempts. |
| MET-26 | Stale callback invoked after connection `CLOSED`. | Execution gate blocks it; zero actual MCP attempts. |
| MET-27 | Fast tool stuck in long queue. | High callback duration, low Server handler duration; trace shows queue span. |
| MET-28 | Histogram has 100 samples. | Total count accurate; p95 derived from buckets when exporter supports it. |
| MET-29 | Histogram buckets not enabled. | Dashboard p95 does not fabricate numbers; alerts warn on missing series. |
| MET-30 | Low traffic with a single error. | Alert requires min volume/window instead of paging noisily. |
| MET-31 | Pod restart resets counters. | `rate`/`increase` respect counter resets instead of subtracting raw counters across timestamps. |
| MET-32 | Deployment spans dev/staging/prod. | Production queries never accidentally aggregate test environments. |
| MET-33 | Trace sampling at 10%. | Metrics still count 100% of attempts; never estimate totals from raw spans. |
| MET-34 | Prometheus scrape fails. | Tests distinguish missing data from metric value 0. |
| MET-35 | `/actuator/prometheus` exposed to Internet. | Security test blocks unauthorized access; only permitted scrapers read it. |
| MET-36 | Backend returns sensitive data inside exception text. | Redaction/log policy blocks secrets from metrics, logs, and traces. |
| MET-37 | Caller loses permission between turns. | Policy metrics reflect current deny; no unauthorized write tools run. |
| MET-38 | Concurrent tool attempts. | In-flight gauge increments/decrements accurately; never negative or leaked after timeout. |
| MET-39 | Error serializing structured output. | Never marks `success` when contract validation fails. |
| MET-40 | Tool output contains prompt injection. | External data never turns into metric labels or execution policy. |

### 20.1. Testing the Retry Flow at the Right Layer

```text
given logicalInvocation = "shipping.quote"
and retryPolicy permits one retry for a transient read-only failure
and fakeMcpCaller first attempt -> transport_error
and fakeMcpCaller second attempt -> success

when Host invokes logical tool once

then logical_calls_started == 1
and mcp_attempts_started == 2
and mcp_completed{outcome="transport_error"} == 1
and mcp_completed{outcome="success"} == 1
and mcp_duration_timer_count == 2
and model_final_result_uses_successful_second_attempt
```

Real tests should use a **spy** to verify two `tools/call` requests were actually dispatched, rather than merely seeing +2 from a counter bug.

### 20.2. Testing Timeout + Late Response Without Double Counting

```text
given MCP Client attempt id=41 and client timeout at t=10s
and Server returns a response for id=41 at t=12s

when Client timeout is emitted

then completed_attempts{outcome="timeout"} increases by exactly 1
and attempt_latency is recorded near 10s
and Host does not mark business success

when late response arrives and is observable

then completed_attempts{outcome="success"} does not increase for id=41
and late_response_event_count increases by 1
and business reconciliation is performed if action had side effects
```

Lifecycle tracking must recognize that **an attempt is already terminal**. Even if the SDK discards pending responses and never surfaces late results to the Host, integration tests must still verify **no double counting** on the Client; the Server can keep its own metrics on handler completions.

### 20.3. Testing Histograms and a Real Prometheus Exporter

`SimpleMeterRegistry` does not emit the same export format as a Prometheus registry. To validate a p95 dashboard, write an integration test:

1. Boot a Spring Boot test context with a Prometheus registry.
2. Invoke several fake MCP attempts with controlled latencies.
3. Scrape the endpoint in an authorized test environment.
4. Inspect actual series and labels: `_count`, `_sum`, and `_bucket` series when histograms are enabled.
5. Verify PromQL/dashboard queries against post-conversion metric and label names.
6. Assert that no `orderId`, `userId`, raw arguments, or tokens appear.

Never assert exact p95 via ad-hoc formulas on tiny samples: histogram p95 is **interpolated from buckets**, and `rate()` over time series follows window semantics.

## 21. Operational Scenario: Investigating a Slowdown and Finding Root Cause

Suppose the dashboard reports for `shipping-prod / shipping.quote`:

| Metric | Before Deploy | After Deploy |
| --- | ---: | ---: |
| MCP calls/sec | 20 | 20 |
| p50 Client latency | 170 ms | 180 ms |
| p95 Client latency | 800 ms | 3.5 s |
| Timeout rate | 0.1% | 4.2% |
| Tool error rate | 0.8% | 1.0% |
| Retry amplification | 1.04 | 1.60 |
| Downstream Shipping API p95 | 500 ms | 3.1 s |
| MCP Server queue p95 | 30 ms | 60 ms |

These numbers are **illustrative data**. They suggest Shipping API slowness drove timeouts and retries up, though you still verify root cause using traces and change logs.

### 21.1. Evidence-Driven Investigation Workflow

1. **Determine scope:** is only `shipping.quote` slow, or every tool on that Server?
2. **Check timing:** did degradation coincide with a deployment, timeout/retry config change, or downstream incident?
3. **Compare Client vs. Server:** if both p95s rose similarly, the cause likely lies in the handler/downstream; if only Client rose, check transport, queues, or network.
4. **Inspect slow traces:** examine model time, callback wait, Server handler, Shipping API, and retries.
5. **Check retry volume:** is rising retry amplification overloading the Shipping API further?
6. **Mitigate safely:** cap retries/concurrency, trip circuit breakers, tune reasonable timeouts, or roll back if needed.
7. **Verify recovery:** confirm p95, timeout rate, error rate, and completed business requests all improve together.

### 21.2. Three Wrong Conclusions to Avoid

- **“p50 didn't move, so the system is fine.”** Rising p95 and timeouts still hurt many users.
- **“Lowering the Client timeout will fix p95.”** Cutting requests short simply turns latency into failures.
- **“High tool errors mean the model chose the wrong tool.”** Backend timeouts or business rejections may be the real cause; traces and error surfaces tell you which.

### 21.3. Post-Incident Report

A solid report covers: start/end timestamps, affected Servers/tools, sample counts, before/after p95/error/timeout charts, evidence-backed root cause, mitigation, business impact, count of `UNKNOWN` transactions, and regression tests to prevent recurrence.

Never include screenshots or raw tool results containing user data when sharing incident reports.

## 22. Exercises and Discussion

### Exercise 1. Call Counts Inflated by Retries

A user request causes the model to select `orders.lookup` once. The MCP Client makes two attempts because the first timed out; the Server receives both. `logical_calls=1`, `client_attempts=2`, `server_handlers=2`.

Distinguish all three counters. Which measures **business demand**, and which measures **load hitting the MCP Server**?

### Exercise 2. Computing Error Rate and Timeout Rate

Over a 10-minute window, `catalog.search` records: 400 successes, 20 tool errors, 5 RPC errors, 10 transport errors, 15 timeouts, 30 cancelled, and 20 unknown. Compute the error rate and timeout rate using this lesson's rules (all terminal outcomes in the denominator; cancelled/unknown excluded from the error numerator).

**Hint:** total completed = 500; errors in numerator = 50; error rate = 10%; timeout rate = 3%.

### Exercise 3. Downstream Timeout Without Client Timeout

The Shipping API times out, and the Server returns `CallToolResult.isError=true` before the Client's deadline expires. The team increments both `client_timeout_count` and `tool_error_count` for that single attempt.

Explain the double-counting error. How should downstream timeouts and Client outcomes be measured separately across the two boundaries?

### Exercise 4. Cluster-Wide p95

Three pods handle different request volumes, and each pod exports its own p95 value. The ops team averages the three p95 numbers as the system-wide p95.

Why is that mathematically wrong? Describe how to use histogram buckets and `histogram_quantile` to compute cluster-wide p95.

### Exercise 5. Lowering Timeouts Raises Failure Rate

`orders.lookup` has p95 = 1.2 seconds. A developer lowers the MCP Client timeout to 500 ms; afterwards, the p95 dashboard for fast completed requests drops, while timeout rate jumps from 0.2% to 15%.

Can we conclude the application got faster and more reliable? Which SLOs must be compared?

### Exercise 6. Dynamic Tool Names Causing Cardinality Explosion

An external MCP Server continuously advertises `report_001`, `report_002`, ... on every run, and the Host puts the raw tool name directly into a Prometheus label.

What happens to time-series cardinality? Design a catalog/allowlist bound and an `other` policy to prevent label explosion.

### Exercise 7. Late Result After Timeout

The Client waits 10 seconds on `payments.refund` and times out; the Server returns success at second 12. Should we flip the `timeout` counter to `success` when the late response arrives? Distinguish the Client's terminal outcome metric from the reconciled business outcome.

### Exercise 8. Final Model Call Fails After Tool Succeeds

`orders.cancel` succeeds and commits on the backend. Then the model provider fails while generating the final answer. The Host logs the whole workflow as failed and retries `orders.cancel` as well.

Propose separate trace spans, persisting the tool outcome, blocking blind retries of write actions, and reporting accurate status.

### Exercise 9. Personal Data in Metric Tags

A developer puts `orderId`, `customerEmail`, and raw `arguments` into `Counter.tags(...)` for debugging. Why is this dangerous for both security and performance? Which values belong in metrics, and which belong only in redacted logs?

### Exercise 10. Two Servers Both Expose `search`

The Host has `orders-prod/search` and `knowledge-external/search`. The dashboard groups only by `tool="search"`. The external Server fails 90% of the time, yet the combined error rate for `search` shows only 3%.

How should keys and grouping change to surface the failing Server? Why shouldn't `serverInfo.name` be used as a security identity?

### Exercise 11. Counting Policy Denials

The Host blocks `admin.exportAllOrders` because the user lacks permission and never sends `tools/call`. Should `MCP attempts` increment? Design a separate policy counter and a test proving no actual request is sent.

### Exercise 12. Missing Data vs. Zero

After a deploy, a dashboard shows no p95 data for `shipping.quote`. An SRE reads it as “latency = 0 ms.” What are the alternative explanations: broken scrape, tool never called, histograms disabled, renamed metric, or datasource failure?

### Exercise 13. Tracing Across STDIO

The Host has OpenTelemetry spans, but the STDIO MCP Server receives no trace context. Can we claim the Server trace is a child of the Host trace? State verified correlation mechanisms and what must never be added to tool arguments.

### Exercise 14. Load Test After a Retry Change

After an optimization pass, `shipping.quote` p95 drops slightly, yet retry amplification rises from 1.1 to 2.2, downstream CPU hits 95%, and timeouts increase. Should you declare the optimization a success? Explain how to compare useful throughput, p95, error/timeout rates, and resource saturation.

### Exercise 15. Designing Write-Tool SLOs

`payments.refund` has 300 ms Client p95 latency, yet 1% of attempts time out in `UNKNOWN` state and 2 duplicate transactions occurred. Pick SLIs/SLOs that take priority over p95, explain how idempotency/reconciliation fit in, and describe tests against duplicate execution.

## 23. Checklist for MCP Observability in Spring AI

Before releasing a Spring AI + MCP application with monitoring, verify:

- [ ] **Logical calls**, MCP Client attempts, Server executions, and downstream attempts are explicitly separated as distinct counting units.
- [ ] Started/completed counters and in-flight gauges have consistent definitions, scopes, and lifecycles.
- [ ] Every terminal MCP attempt records **exactly one** outcome; late responses are tracked as separate events.
- [ ] `CallToolResult.isError`, JSON-RPC errors, transport errors, timeouts, and cancellations are classified distinctly.
- [ ] Callback, Client, Server, downstream, and model timings are **never collapsed** into one ambiguous metric.
- [ ] Timers record **failures and timeouts too**, not only successful requests.
- [ ] Appropriate histogram/SLO buckets exist to compute p95/p99 across multiple instances.
- [ ] Dashboards clearly separate **error rate, timeout rate, cancelled rate, and unknown rate** with explicit definitions.
- [ ] PromQL queries are verified against **actual exported metric names**.
- [ ] Dashboards show per-tool calls, absolute errors, error rate, p95, in-flight calls, and retry amplification.
- [ ] Labels use only `configuredServerId`, approved tool names, outcome enums, and other bounded values.
- [ ] User/order/ticket/transaction/session IDs, tokens, and raw arguments are never used as metric tags.
- [ ] Tracing is verified at every layer; never assume Spring AI/MCP SDK propagates automatically across every transport.
- [ ] Traces and logs enforce access control, redaction, sampling, and retention per data policy.
- [ ] Actuator/Prometheus endpoints are **never exposed** to unauthorized callers.
- [ ] Policy denials are metered separately and **never counted as MCP attempts** when no request was sent.
- [ ] Metrics reflect retries, timeouts, and cancellations at their exact boundaries.
- [ ] Alerts exist for write tools hitting `UNKNOWN` outcomes and delayed reconciliation.
- [ ] Server reconnects and catalog refreshes cannot push tool names/labels past cardinality limits.
- [ ] Micrometer unit tests, exporter/transport integration tests, and fault-injection tests are in place.
- [ ] Load tests measure latency, error rate, timeout rate, throughput, and backend saturation together.
- [ ] Spring AI, MCP Java SDK, Spring Boot/Micrometer versions, and transport modes are recorded in before/after comparisons.
- [ ] Every instrumentation change has an owner and clear dashboard/SLI definitions to prevent double counting.

## 24. Summary

**Tracking per-tool call counts, latency, error rates, and timeouts** in Spring AI + MCP requires understanding that **one logical tool invocation can span multiple layers and multiple attempts**. Measure logical calls on the Host, MCP attempts on the Client, handler executions on the Server, and downstream attempts on the backend; never substitute one counter for all of them.

For every MCP attempt, record **one terminal outcome** such as `success`, `tool_error`, `rpc_error`, `transport_error`, or `timeout`. Define error rates and timeout rates with crisp numerators and denominators; record Timers for failed attempts as well; and use histogram buckets to compute cluster-wide p95/p99 instead of averaging per-pod percentiles.

Spring Boot Actuator and Micrometer handle metric emission well, while tracing and logging pinpoint slow segments and specific errors. Always **verify instrumentation for your exact Spring AI/MCP Java SDK release and transport**, because spans and trace contexts do not automatically propagate across every STDIO or HTTP boundary. Verify PromQL queries and dashboards against actual exported metric names too.

Ultimately, metrics are not only for performance tuning—they also protect **reliability and safety**: distinguish Client timeouts from backend business state, never blindly retry write tools, track late results and reconciliation, control cardinality, keep sensitive data out of labels and logs, and test against double counting. A well-observed system knows not just **which tool is slow or failing**, but **where it is slow, how many real calls occurred, how users are affected, and which layer needs fixing**.
