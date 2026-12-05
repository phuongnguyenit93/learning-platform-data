# Load Testing Synchronous, Asynchronous, and Streaming Models

> **Chapter:** Observability and Performance Optimization  
> **Module:** `SPRING_AI_MCP`  
> **Context:** Spring AI implements the Model Context Protocol so AI applications access tools, resources, and prompts through a unified contract. This lesson teaches **reproducible load testing** across three execution models—**synchronous (SYNC), asynchronous (ASYNC), and streaming**—in a stack spanning `ChatClient`, MCP Client, MCP Server, and business services. The goal is not proving one model is always faster, but locating **saturation points, p95/p99 latency, time to first meaningful content, verified goodput, resource usage, fault tolerance, cost, and backpressure limits**.

## Learning Objectives

After this lesson, you will be able to:

1. Separate three independent axes: **MCP Client SYNC/ASYNC**, **MCP Server SYNC/ASYNC**, and **`ChatClient` `call()/stream()`**; never treat them as a single switch.
2. Build controlled benchmark workloads holding model, tool arguments, transport, data, tool-call counts, and authentication constraints constant across comparisons.
3. Measure throughput/RPS, successful completions/s, concurrency, p50/p95/p99, queue wait, initialization overhead, TTFB, **TTFC** (time to first content), time to last content, stream gaps, and cancellation/error rates.
4. Use `spring.ai.chat.client`, `gen_ai.client.operation`, and `spring.ai.tool` observations, Spring Boot Actuator metrics, and custom Micrometer meters where MCP-specific metrics are missing.
5. Identify which parts remain **blocking** when using Spring AI `ToolCallbackProvider` even if the MCP Client has `type=ASYNC`.
6. Write sample Spring MVC/WebFlux endpoints alongside Reactor instrumentation that handles **cold `Flux`, subscription, cancellation, and completion**.
7. Separate model token streaming, MCP SSE transport, server notifications, and HTTP host response streaming.
8. Design **open-loop and closed-loop** load tests while avoiding coordinated omission, warm-up bias, caching bias, token/rate-limit bias, and timing errors on unclosed streams.
9. Analyze thread pools, event loops, Reactor schedulers, connection pools, HTTP/2, DB pools, GC, CPU, memory, sockets, and egress.
10. Build a CI/staging performance gate with ramp, spike, soak, failure-injection, and multi-tenant fairness scenarios plus an acceptance criteria matrix.

## 1. Scenario: Is SYNC Really Slower Than ASYNC or Streaming?

The `support-assistant` app has these MCP connections:

- `orders`: `get_order_status(orderId)`; calls DB/API; simulated latency 100–800 ms.
- `catalog`: `search_products(query)`; may return large JSON payloads.
- `policy`: `get_policy(topic)`; reads resources/cache.

The Host uses Spring AI `ChatClient` to answer: “What is the status of order DH-42, and can it be returned?” One chat turn may execute:

```text
User HTTP request
  → ChatClient / advisor
  → ChatModel (round 1, proposes tools)
  → MCP tools/list (when catalog resolution is needed)
  → MCP tools/call get_order_status
  → MCP tools/call get_policy
  → ChatModel (round 2, synthesis)
  → HTTP response to user
```

The operations team proposes three ideas:

1. Use **SYNC** because the code is simpler.
2. Use **ASYNC** to run multiple tool calls concurrently.
3. Use **streaming** so users see answers sooner.

The right question is not “which one is faster?” but:

> “Under the same user arrival rate, identical workload, and resource limits, which option keeps **verified completion rate**, **tail latency**, **time to first useful content**, **cost**, and **stability** inside SLOs?”

**No empirical benchmark results are implied anywhere in this lesson.** Every latency or configuration number shown here is a fixture or test plan, not a measurement from a live learner environment.

## 2. Three Independent Axes to Separate Before Measuring

| Axis | Choices | What It Governs | What It Does Not Automatically Govern |
|---|---|---|---|
| **MCP Client API** | `spring.ai.mcp.client.type=SYNC` / `ASYNC` | Whether client/handlers expose sync or reactive APIs | Whether `ChatClient` tool callbacks are non-blocking end-to-end |
| **MCP Server API** | `spring.ai.mcp.server.type=SYNC` / `ASYNC` | How the server registers and invokes handlers | Client async choice; turning blocking JDBC into non-blocking I/O |
| **`ChatClient` response** | `.call().content()` / `.stream().content()` | Whether Host receives a complete answer or a `Flux` of chunks | Streaming MCP tool results as tokens; making all tool code non-blocking |
| **MCP transport** | stdio / legacy SSE / Streamable HTTP / modern HTTP | Channel, framing, and connection model for JSON-RPC | Tool side effects and idempotency |
| **Host web stack** | Spring MVC / WebFlux | Servlet worker threads vs. reactive event loops for HTTP | Making internal MCP adapters or DB calls non-blocking |

**Spring AI 2.1 detail:** The MCP Client Starter supports SYNC and ASYNC, yet **`ToolCallbackProvider` and `ToolCallback` still use a blocking contract** when resolving and invoking tools—even with a modern ASYNC client. In WebFlux, resolving or calling tools on an event-loop thread is unsafe and may throw `IllegalStateException`; offload onto an appropriate scheduler. Never flip `type: SYNC` to `ASYNC` alone and call the run a “fully reactive end-to-end benchmark.”

### 2.1. Split Into Two Experiment Groups

**Group A — Direct MCP SDK:** compare `McpSyncClient` vs. `McpAsyncClient` to test concurrency, transport, and I/O without a model in the loop.

**Group B — Spring AI end-to-end:** compare `ChatClient.call()` vs. `ChatClient.stream()` over the same tools and model. When changing MCP Client types, check whether a blocking adapter still sits in between. An “ASYNC MCP” test calling `ToolCallback.call()` may simply be measuring a **blocking bridge**.

To evaluate a `ChatClient` app properly, **both groups are needed**: Group A isolates MCP transport capacity; Group B captures real user-facing behavior.

## 3. Timing Diagram Across Layers

```mermaid
sequenceDiagram
    participant L as Load Generator
    participant H as Host HTTP API
    participant M as ChatModel
    participant C as MCP Client
    participant S as MCP Server
    participant D as DB/API
    L->>H: T0 request sent
    H->>H: Auth + queuing
    H->>M: Model round 1
    M-->>H: Tool calls requested
    H->>C: Resolve tools / tools/list when needed
    C->>S: MCP request
    S-->>C: Tool definitions
    H->>C: tools/call
    C->>S: Tool request
    S->>D: Business IO
    D-->>S: Data
    S-->>C: MCP result
    C-->>H: ToolCallback result
    H->>M: Model round 2
    M-->>H: Streamed or complete response
    H-->>L: T1 headers / first byte
    H-->>L: T2 first meaningful content
    H-->>L: T3 completed response / stream end
```

Never assume `T1=T2`. In streaming, the server may emit HTTP headers or an SSE heartbeat early while the **first useful content** arrives only after tool calls finish.

### 3.1. Four Key Measurement Paths

1. **End-to-end latency:** from when the client sends the request until full content and terminal status arrive; includes queuing and network when tested externally.
2. **Tool-only latency:** from when the Host dispatches `tools/call` until a valid tool result returns, excluding model thinking time.
3. **Model latency:** from sending the model request until the model round completes; for streaming, separate first output from last output.
4. **User-perceived latency:** from user submission to first useful content, and then to final answer; for chatbots this differs from raw throughput.

Measuring only `MCP Server handler execution time` misses queues, TLS, tool discovery, streaming backpressure, and extra model rounds.

## 4. Define Metrics and Units Before Generating Load

| Metric | Operational Definition | Unit | Note |
|---|---|---|---|
| `attempted_rps` | Requests the load generator **attempted** per second | req/s | Does not substitute for successful RPS |
| `completed_rps` | Responses **validly completed** per second | req/s | Timeouts/cancellations do not count as success |
| `tool_calls_s` | Logical MCP tool calls per second | calls/s | Differs from user req/s when one question invokes multiple tools |
| `remote_attempts_s` | Transport-level attempts per second | attempts/s | Retries inflate this count |
| `in_flight` | Concurrent open requests at an instant | count | Track on Host, MCP Server, and load generator |
| `p50/p95/p99 latency` | Latency percentiles over a defined sample set | ms | State explicitly whether errors/timeouts are included |
| `TTFB` | Time to first HTTP byte/header per client definition | ms | Headers or SSE heartbeats are not necessarily content |
| `TTFC` | Time to first **meaningful content** in a streamed answer | ms | Excludes heartbeats, empty chunks, and metadata |
| `TTLC` | Time to last content/chunk of the stream | ms | Does not automatically mean the stream closed cleanly |
| `stream_duration` | Elapsed time from subscribe/request to terminal event | ms | Classify cancellations and errors separately |
| `inter_chunk_gap` | Delay between two consecutive content chunks | ms | p99 gaps capture UX “stalls” |
| `tokens_out_s` | Output tokens/sec using provider-verified token counts | tokens/s | Never treat SSE chunk counts as tokens |
| `success_rate` | Good requests / total offered requests | % | Define “good” by contract, not HTTP 200 alone |
| `cancel_rate` | Streams cancelled by client or server | % | Never treat as success |
| `queue_wait` | Time waiting on worker, scheduler, connection, or DB pool | ms | Requires targeted instrumentation |
| `bytes_out_s` | Payload/transport bytes over the network | B/s | Include SSE/JSON framing overhead when comparing transports |
| `cost_per_success` | Model/infra cost per verified successful request | currency/req | Only when real billing figures exist; never guess |

### 4.1. Percentiles Require Sample Counts and Windows

`p95=1200ms` is meaningful only when readers know:

- What was the workload, concurrency, and arrival rate?
- Sample size, test duration, and warm-up period?
- Is `p95` end-to-end or tool-only, successes-only or including timeouts?
- Measured over **all offered requests** or only completed ones?
- Do histograms use suitable buckets? Are percentiles aggregated across pods properly?

Never substitute mean latency for p95/p99, since queuing causes **tail latency** to spike long before averages look alarming.

## 5. TTFB Differs from TTFC, TTFT, and Time to Last Response

“First token” and “first byte” are frequently conflated:

```text
T0 — Load generator sends request
T1 — HTTP headers / first byte
T2 — First SSE event (possibly just keepalive)
T3 — ChatModel emits first visible content delta
T4 — User receives first meaningful content segment (TTFC)
T5 — ChatModel finishes / final content
T6 — HTTP response / SSE stream closes cleanly
```

- **TTFB** is measured by load tools at the earliest HTTP bytes; an SSE handshake makes it tiny before the model generates a single word.
- **TTFT** (time to first token) refers to tokens **from the model provider**, ideally measured at the model boundary; one streamed chunk does not equal one token.
- **TTFC** measures time to first useful user-visible content (excluding headers, heartbeats, or placeholder “thinking...” banners that carry no answer data).
- **Time to last content** marks the final content chunk; **stream complete time** marks the terminal signal/HTTP close; the two can differ.

When a model must invoke tools before writing its answer, TTFC can be **equal to or greater than** tool-call latency plus the next model round. Streaming therefore does not guarantee lower TTFC than non-streaming in tool-dependent turns.

### 5.1. Measuring Stream Quality

Capture at least:

```text
streamStarted
streamFirstResponseByte
streamFirstSseEvent
streamFirstNonEmptyContent
streamLastContent
streamTerminalSignal (COMPLETE / ERROR / CANCEL)
bytes/chunks/count
maxGapBetweenContentChunks
```

If a response emits 50 heartbeats with zero content and then times out, the test must record **failure / no first content** rather than reporting a “successful TTFB=10ms.”

## 6. Throughput, Concurrency, and Little’s Law

In steady state, Little’s Law states:

```text
L = λ × W

L = average number of requests in the system
λ = average completion throughput (requests/s)
W = average time each request spends in the system (s)
```

**Hypothetical example:** if completion throughput is 40 req/s and average time is 0.5 s, `L ≈ 20` in-flight requests. If 80 req/s arrive while completion capacity remains capped at 40 req/s, queues grow until the system rejects or times out requests; steady-state formulas do not hold while backlogs grow unboundedly.

For long-lived streams, `W` can span many seconds of open connections, so high `in_flight` streams **does not** automatically mean high CPU. Conversely, a server with few active streams can still bottleneck on the model provider or a connection pool.

### 6.1. Goodput Matters More Than Raw RPS

`goodput` = **validly completed business requests** per second within SLOs. High raw RPS with 30% HTTP 429s, 10% timeouts, or truncated answers fails user expectations. Measure:

- Verified successful responses.
- Errors broken down by `401/403/429/5xx/MCP isError/schema`.
- Dropped or client-cancelled requests.
- Requests finishing **within SLO**.
- Write operations whose side effects are verified safe.

## 7. Load Methodologies: Closed-Loop vs. Open-Loop

| Type | How Requests Are Generated | Best Used For |
|---|---|---|
| **Closed-loop** | A virtual user sends the next request **after** the previous one finishes | Benchmarking concurrency, saturation, and resource limits |
| **Open-loop** | Sends on an arrival schedule independent of completion (e.g., 5→20→50 RPS) | Testing SLO compliance under fixed market demand |
| **Step/ramp** | Steps arrival rate or VUs up in stages | Finding knees and breakpoints |
| **Spike** | Sudden surge followed by drop | Testing queues, backpressure, and recovery |
| **Soak** | Sustained load with steady workload | Catching memory, thread, and socket leaks |
| **Failure-injection** | Injects latency, 429/503, SSE drops under load | Measuring resilience and badput |

**Coordinated omission:** If a load generator waits for slow requests to finish before sending the next one, it **throttles demand right when the system slows down**, making percentiles look artificially healthy. When testing SLOs at fixed offered load, use **open-loop arrival rates** or a tool that corrects for coordinated omission, and report scheduled-but-unstarted, queued, and dropped requests.

### 7.1. Setting Up Fair Experiments

- Identical prompts, tool arguments, data, and visible MCP tools.
- Identical real model or deterministic fake model across modes.
- Identical replica counts, CPU/memory limits, DB/pool settings, and transports.
- Identical warm-up, measurement windows, and scheduler/resource quotas.
- Vary **one axis at a time**: sync vs. async client, sync vs. async server, `ChatClient` call vs. stream.
- Repeat runs multiple times and report spread/intervals rather than a single cherry-picked number.
- Never compare “warm-cache ASYNC” against “cold-cache SYNC.”

## 8. Workloads Must Represent Real MCP Flows

Define workload fixtures before measuring:

| ID | Task | MCP Behavior | Target Signal |
|---|---|---|---|
| W0 | `ping`/no-op | 0 tools, 1 response | Baseline host/model overhead |
| W1 | `get_order_status` | 1 tool, small JSON, 50ms IO fixture | Queuing and per-call overhead |
| W2 | `get_policy` | 1 tool, light CPU parsing | CPU serialization overhead |
| W3 | Two independent read tools | 2 calls in one model turn | Parallel vs. sequential execution |
| W4 | `search_products` | Large JSON, 100KB–1MB fixture | Network, serialization, and memory |
| W5 | Slow tool | 1 call, 1–3s IO fixture | Tail latency and fairness |
| W6 | `get_order_status` then model round 2 | 1 tool + 2 model rounds | End-to-end `ChatClient` latency |
| W7 | Multi-chunk streaming | `Flux` content, 50–200 chunks | TTFC, gaps, cancellations |
| W8 | Long-lived listen | MCP catalog/listen stream | Socket/connection occupancy |
| W9 | Failing tool | Fixed rate of 429/503/timeouts | Error budget and retry overhead |
| W10 | Multi-tenant | Multiple actor scopes, per-request listing | Isolation and caching fairness |

All sizes and latencies above are **synthetic workload fixtures**, not benchmark results or default SLOs.

### 8.1. Both Service-Only and E2E Benchmarks Are Needed

**Service-only benchmarks** return deterministic JSON from the MCP Server without calling a live LLM, isolating transport and DB bottlenecks.

**E2E benchmarks** run through `ChatClient` with a model and prompts. Live models introduce non-determinism, shared rate limits, and token costs; use a scripted `ChatModel` for repeatable internal benchmarks and test real providers separately under authorized load budgets.

Never combine results from both groups into one claim like “ASYNC is X% faster” when the underlying workloads differ.

## 9. Pinning Environment Conditions and Run Manifests

Every benchmark run should record a manifest:

```yaml
# Example benchmark metadata tracked by the test team, NOT a Spring AI file.
runId: bench-2026-11-28-a
environment: staging
springAiBom: "<pinned-version>"
mcpJavaSdk: "<pinned-version>"
mcpProtocolRevision: "2025-11-25"
transport: STREAMABLE_HTTP
clientType: SYNC
serverType: SYNC
hostApiMode: CALL
hostReplicas: 2
serverReplicas: 2
cpuLimit: "2 vCPU / pod"
memoryLimit: "1 GiB / pod"
jdk: "Java 21"
modelMode: SCRIPTED
dataset: "orders-fixture-v1"
workloadId: W6
arrivalMode: OPEN_LOOP
offeredRps: 20
warmUpSeconds: 60
steadySeconds: 180
authScope: "tenant-read"
```

This record is a **planning template**, not proof that a run took place.

### 9.1. Variables That Commonly Invalidate Comparisons

- Host A runs JDK 17 while B runs JDK 21 with virtual threads.
- One server runs local to the load generator while another sits across a region.
- HTTP/1.1 keep-alive vs. HTTP/2 multiplexing, or differing DNS/TLS handshakes.
- Legacy MCP uses one session while modern uses `PER_REQUEST` and re-lists tools every request.
- DBs or caches hold different data volumes or hit ratios.
- A live model changes routing, config, context window, or quota limits.
- The load generator is CPU-starved, creating client-side queuing that makes the server look slow.
- Verbose tracing/100% sampling enabled in one mode and disabled in the other.

## 10. Balanced Benchmark Matrix: SYNC / ASYNC / Streaming

| Run | MCP Client | MCP Server | Host API | Workload | Primary Focus |
|---|---|---|---|---|---|
| A1 | SYNC | SYNC | direct MCP SDK | W1 | Blocking baseline |
| A2 | ASYNC | SYNC | direct MCP SDK | W1 | Handling high in-flight I/O |
| A3 | SYNC | ASYNC | direct MCP SDK | W1 | Server scheduling / DB |
| A4 | ASYNC | ASYNC | direct MCP SDK | W1/W3 | Non-blocking SDK path |
| B1 | SYNC | SYNC | `ChatClient.call()` | W6 | End-to-end blocking |
| B2 | ASYNC | ASYNC | `ChatClient.call()` | W6 | ASYNC through blocking `ToolCallback` bridge |
| B3 | SYNC | SYNC | `ChatClient.stream()` | W6/W7 | TTFB / TTFC / gaps |
| B4 | ASYNC | ASYNC | `ChatClient.stream()` | W6/W7 | Stream + async SDK with blocking boundary |
| C1 | same type | same type | HTTP SSE transport vs. JSON | W1/W8 | Transport overhead, not model streaming |

Do not try to force all combinations into one Spring Boot app: the Spring AI MCP Client starter **does not support mixing SYNC and ASYNC clients in the same configuration**. Run equivalent deployments or config profiles. On the server side, SYNC/ASYNC registrations must match handler types too; an ASYNC server does not auto-register sync-annotated methods.

### 10.1. One Clean Comparison Plan Beats Six Mixed Runs

First fix the *protocol and transport*, e.g., legacy Streamable HTTP, and vary only `client.type`. Next fix the host and vary only `server.type`. Finally, take the strongest client/server pairing from each test and compare `call()` vs. `stream()`. This keeps conclusions tied to single variables instead of conflating transport behavior with UI streaming.

## 11. Spring AI MCP Client Configurations Under Test

Example **SYNC client, legacy Streamable HTTP**:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 5s
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders:
              url: https://mcp-staging.example.com
              endpoint: /mcp
```

Switch `type: ASYNC` in the second deployment while holding everything else constant. Both should use the matching Spring AI MCP Client starter (JDK HTTP or WebFlux transport), and **never swap starters unintentionally while benchmarking only `client.type`**.

Per Spring AI 2.1 documentation:

- `spring.ai.mcp.client.type=SYNC` is the default; never mix both types in the same starter.
- `request-timeout` defaults to **20s** and governs a single MCP exchange, not the total chat deadline.
- `spring-ai-starter-mcp-client-webflux` is recommended for WebFlux HTTP transport with legacy SSE/Streamable HTTP; treat starter choice as its own benchmark variable.
- `ToolCallbackProvider` is not automatically attached to every `ChatClient`.
- Auto-configured legacy `McpSyncClient`/`McpAsyncClient` instances are application-scoped and typically shared across requests.

### 11.1. Modern Requires a Separate Experiment

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        request-timeout: 5s
        modern:
          call-timeout: 12s
          unreachable-cool-down: 30s
        streamable-http:
          connections:
            orders:
              url: https://mcp-staging.example.com
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

Modern `2026-07-28` is stateless with no `initialize`. `PER_REQUEST` builds a client when resolving tools; `PER_REQUEST` is the default client scope in Spring AI 2.1. Benchmark **cold/warm tool listing**, `ttlMs`/`cacheScope`, `SHARED` for service identities, and `CUSTOM` per actor as **separate configurations**, never equating them with legacy.

Modern MCP Java SDK requires the `2.2.0`+ line per documentation; the versioned API lives under `io.modelcontextprotocol.modern`, not legacy types. Never switch to modern solely “for speed” unless both server and client fully support it and security behavior is verified.

## 12. MCP Server SYNC/ASYNC: Which Handler Is Actually Running?

Example server using WebMVC Streamable HTTP:

```yaml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        protocol: STREAMABLE
        type: SYNC
        streamable-http:
          mcp-endpoint: /mcp
```

The ASYNC deployment sets `type: ASYNC` and **must supply matching reactive handlers**. Per the Spring AI MCP Server Boot Starter:

- A `SYNC` server registers **synchronous** annotated methods; async methods are ignored.
- An `ASYNC` server registers **asynchronous/reactive** tool specifications; sync methods are ignored.
- Switching between Spring MVC and WebFlux changes the transport/web execution model; measure that variable independently.

**You cannot benchmark ASYNC by keeping a blocking JDBC handler wrapped in `Mono.just(service.blockingCall())` and pretending it is non-blocking.** With JDBC, either offload onto a bounded pool or compare against R2DBC under an equivalent workload. Switching from JDBC to R2DBC is a separate variable beyond `server.type`.

### 12.1. Verify the Catalog Before Benchmarking

Before each run, invoke `tools/list` to confirm the expected tools are registered. If switching server `type` left handlers unregistered, the catalog may be empty, producing meaningless “high throughput” that never called any tool. Verify tool results, schemas, and record permissions before starting load.

## 13. Direct MCP SDK Benchmarks: Designing Fair Tests

At the **direct SDK** layer, the test harness must instantiate the client/transport for the right revision and call `tools/call` with identical arguments. Legacy sync example:

```java
// Legacy SDK skeleton; create and initialize a real client per your BOM.
McpSchema.CallToolRequest request =
    McpSchema.CallToolRequest.builder("get_order_status")
        .arguments(Map.of("orderId", "DH-42"))
        .build();

long t0 = System.nanoTime();
McpSchema.CallToolResult result = syncClient.callTool(request);
long elapsedNanos = System.nanoTime() - t0;

assertFalse(Boolean.TRUE.equals(result.isError()));
metrics.recordToolLatency("orders", "SYNC", elapsedNanos);
```

With the legacy async SDK, calls are reactive:

```java
// Legacy SDK async skeleton: callTool returns Mono<CallToolResult>
// in matching SDK lines; never call block() on an event loop.
Mono<McpSchema.CallToolResult> resultMono =
    asyncClient.callTool(request);

Mono<McpSchema.CallToolResult> measured =
    Mono.defer(() -> {
        long t0 = System.nanoTime();
        return resultMono.doOnSuccess(result ->
                metrics.recordToolLatency(
                    "orders", "ASYNC", System.nanoTime() - t0));
    });
```

**Both snippets are skeletons**; add imports, fixtures, transports, and subscriptions. Because `Mono` is a cold publisher across many SDK paths, constructing it without subscribing **executes nothing**. Measure from subscription time (or arrival time, per metric), not from `Mono` instantiation.

### 13.1. Never Use `.block()` to Benchmark Non-Blocking Async

Measuring:

```java
asyncClient.callTool(request).block();
```

primarily tests an **async-then-block** path on the caller thread. While useful for testing a bridge, it never proves async concurrency or scalability. For direct SDK async benchmarks, use `flatMap(..., concurrency)`, `StepVerifier`, or a fully reactive load harness with bounded `maxConcurrency`.

## 14. `ChatClient` Benchmarks: Measuring True Call Start and Completion

Measuring `ChatClient.call()`:

```java
long start = System.nanoTime();

String content = chatClient.prompt()
    .user("Look up order DH-42 and the return policy.")
    .call()
    .content();

long elapsed = System.nanoTime() - start;
if (content == null || content.isBlank()) {
    throw new IllegalStateException("Empty verified response");
}
metrics.recordE2e(elapsed, "call");
```

With `ChatClient.stream()`:

```java
Flux<String> source = chatClient.prompt()
    .user("Look up order DH-42 and the return policy.")
    .stream()
    .content();

// This is only a publisher description.
// Without subscribing/consuming, no completion is measured.
String fullAnswer = source.collectList()
    .map(chunks -> String.join("", chunks))
    .block();
```

**Never** call `collectList().block()` on a WebFlux event loop in production: this shows an off-event-loop test harness comparing **total completion**. To measure perceived streaming quality, record timestamps per chunk, terminal signals, and cancellations rather than only collecting the final string.

### 14.1. Streaming Output Does Not Automatically Prove Success

A stream can:

- Emit initial text and then fail during a tool call.
- Terminate early because the client cancelled.
- Emit only empty heartbeats.
- Be buffered by a proxy and flushed all at once, erasing streaming benefits.

Verify **`final response status + expected content/tool evidence`**, never counting `HTTP 200` on SSE headers as a completed request.

## 15. Spring AI `ToolCallback` Is a Critical Blocking Point

In Spring AI 2.1 with modern MCP connections:

- `ToolCallbackProvider.getToolCallbacks()` may call `tools/list`; this is **blocking** even when `type` is `ASYNC`.
- Model tool calls execute via `ToolCallback`, a blocking contract; an ASYNC client **does not automatically make tool callbacks non-blocking end-to-end**.
- Resolving tools on a **WebFlux event loop** can cause the starter to throw `IllegalStateException` before even sending an MCP request.
- `ChatClient.stream()` typically resolves tools on the caller thread; later tool execution runs on a Reactor scheduler that may lack `ThreadLocal` principals.

The documented way to offload tool resolution:

```java
Flux<String> answer = Flux.defer(
        () -> chatClient.prompt(question).stream().content())
    .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` has **bounded threads and queues**, and does not turn blocking calls into non-blocking I/O; when saturated, latency shifts into **scheduler wait**. Inspect thread limits, pending queues, and request durations before benchmarking; never use an unbounded scheduler or `Schedulers.parallel()` for blocking I/O.

### 15.1. Why an ASYNC Client Benchmark Might Not Boost Goodput

If 60% of turn latency is the LLM provider, 30% is waiting on MCP tool I/O where an adapter still blocks a worker thread, and 10% is serialization, switching client SDK types may yield **little visible end-to-end gain**. On I/O-bound workloads invoked directly through the reactive MCP client, ASYNC can reduce thread occupancy under high concurrency—yet you must measure the effect rather than inferring it from API names.

## 16. `ChatClient` Streaming Differs from MCP Transport Streaming

This is the single most common confusion when designing tests.

| Stream | Who Emits Data? | Protocol | Used to Measure |
|---|---|---|---|
| `ChatClient.stream().content()` | `ChatModel`/host emits deltas to app | Reactor `Flux`, optionally exposed over HTTP SSE | TTFC, content gaps, UX |
| MCP Streamable HTTP response | MCP Server sends JSON-RPC response or request-scoped SSE events | HTTP POST + JSON/SSE | MCP response/notification latency |
| MCP legacy GET listen/SSE | MCP Server pushes server events | SSE stream (when supported) | Open connections, event delivery |
| MCP modern `subscriptions/listen` | Server pushes catalog-change notifications over listen stream | Long-lived connection | Reconnection/resource occupancy |
| MCP progress notifications | Tool/server reports progress when capabilities allow | MCP notifications | Progress gaps, not final tool results |
| HTTP response streaming | Spring Boot host streams SSE chunks to browser | HTTP `text/event-stream` | User-perceived TTFC |

**Never assume** a `tools/call` returned 100 “tokens” simply because the MCP response used `text/event-stream`. MCP SSE events can carry notifications or JSON-RPC responses, not model tokens. Conversely, `ChatClient` can stream tokens after invoking an MCP tool that executed **synchronously**.

### 16.1. Legacy vs. Modern Streaming

Legacy `2025-11-25` Streamable HTTP can use POST returning `application/json` or SSE, uses sessions/correlation, and may support resumption via event IDs/`Last-Event-ID`. Disconnecting the SSE stream **does not automatically cancel the operation**; cancellation uses protocol notifications as specified.

Modern `2026-07-28` is stateless and passes `_meta` per request; Streamable HTTP uses request-scoped SSE for responses with different close/cancel mechanics. Never extrapolate legacy reconnect/session overhead directly to modern. Keep protocol revision fixed within any comparison group.

## 17. Streaming Benchmarks Must Measure Terminal States and Backpressure

A stream consumes resources while:

- Waiting on the model to generate data.
- Waiting on an MCP tool before model output begins.
- Waiting for a proxy to flush buffers.
- Reading slowly at the consumer.
- Producing items faster in Reactor than downstream can consume.
- Hanging when a browser drops off while an upstream tool keeps running.

**Backpressure** lets subscribers signal demand; it does not guarantee every HTTP client, proxy, or model provider can pause cleanly at every hop. Using an unbounded `onBackpressureBuffer()` lets a slow subscriber grow heap until OOM.

### 17.1. Simulate Slow Consumers

Compare consumer profiles:

- Fast consumer: drains chunks immediately on arrival.
- Slow consumer: intentionally reads 1 chunk every 100–300 ms.
- Disconnecting consumer: closes connection after 3 chunks.
- Stalled consumer: keeps socket open without reading.
- Many idle streams: 1,000 simulated listeners receiving sparse events, where staging allows.

Measure memory, sockets, open streams, buffered bytes, and cancellation propagation—not p95 latency alone. Counts above are **suggested scenarios**; scale to your staging capacity and permissions.

## 18. Reactor Instrumentation: First Content, Last Content, and Cancellation

Example **Spring WebFlux endpoint** for a host using `ChatClient`. In Spring AI 2.1, wrapping the `Flux` in `Flux.defer` with `subscribeOn(boundedElastic)` avoids resolving MCP tools on the event loop when a blocking boundary exists.

```java
@RestController
class AssistantStreamController {

    private final ChatClient chatClient;
    private final MeterRegistry registry;

    AssistantStreamController(ChatClient chatClient,
                              MeterRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    @GetMapping(
        path = "/api/assistant/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<String>> stream(
            @RequestParam String question) {

        return Flux.defer(() -> {
            long startNanos = System.nanoTime();
            AtomicBoolean firstContent = new AtomicBoolean(false);

            Flux<String> chunks = chatClient.prompt()
                .user(question)
                .stream()
                .content();

            return chunks
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isBlank()
                            && firstContent.compareAndSet(false, true)) {
                        record("app.ai.stream.first_content",
                            System.nanoTime() - startNanos);
                    }
                })
                .doFinally(signal -> {
                    record("app.ai.stream.duration",
                        System.nanoTime() - startNanos);
                    registry.counter(
                        "app.ai.stream.terminal",
                        "signal", signal.name()).increment();
                })
                .map(chunk -> ServerSentEvent.<String>builder()
                    .data(chunk).build());
        }).subscribeOn(Schedulers.boundedElastic());
    }

    private void record(String meterName, long elapsedNanos) {
        Timer.builder(meterName)
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

**Imports omitted** (`org.springframework.web.bind.annotation.*`, `org.springframework.http.MediaType`, Reactor, Micrometer `Timer/MeterRegistry`, `AtomicBoolean`, `TimeUnit`). This **illustrates server-side subscription instrumentation**, not browser T0 or network transit. To capture true user TTFC, the load generator must record client-side timestamps too.

### 18.1. Three Fixes Required Before Production

1. Never tag metrics with a PII-containing `question`. Enforce request size limits and authenticate users at ingress; GET query params can end up in access logs and browser history—production typically uses POST per contract.
2. If a stream terminates before emitting first content, record `no_content`/error separately rather than reporting TTFC equal to total duration.
3. `doFinally` receives `CANCEL`, `ON_ERROR`, or `ON_COMPLETE`; **never** lump them all into success. Track output bytes/chunk counts separately and clean up resources.

### 18.2. Measuring Inter-Chunk Gaps

Inside `doOnNext`, use an `AtomicLong lastContentAt` to compute `gap = now - lastContentAt` after the first chunk and record into a custom `Timer`. Measure gaps only between **content-bearing chunks**, excluding SSE heartbeats/keepalives. If proxies coalesce chunks, server and browser gap metrics will differ; measure on both ends.

## 19. Standardizing Measurement Windows and Sample Schemas

Each benchmark request should record:

```text
requestId (in trace/audit, never as a meter tag)
workloadId = W6
runId
transportRevision
clientType = SYNC / ASYNC
serverType = SYNC / ASYNC
hostMode = CALL / STREAM
arrivalScheduledAt
attemptStartedAt
httpFirstByteAt
firstContentAt
lastContentAt
terminalAt
terminalKind = COMPLETE / ERROR / CANCEL / TIMEOUT
toolCallsLogical
remoteAttempts
modelRounds
inputTokens / outputTokens (if supported by provider)
resultValidated = true / false
```

**Never place request IDs, user IDs, raw order IDs, or tokens into low-cardinality Prometheus tags.** Those belong in access-controlled traces and audits. Keep metric labels bounded, such as `workload`, `mode`, `connection` (approved finite set), and `result_class`.

For streaming, any sample still open when the benchmark window ends must be recorded as **censored/in-flight** or timed out per measurement rules, never silently dropped. Counting only completed requests makes an overloaded system look falsely fast because stuck requests are omitted from percentiles.


## 20. What Built-In Spring AI Observability Measures

Per **Spring AI 2.1** documentation, applications can observe these layers:

| Observation | Meaning | Metrics Still Needing Custom Instrumentation |
|---|---|---|
| `spring.ai.chat.client` | `ChatClient` `call()/stream()`, advisor context | Browser-side TTFC, tool discovery |
| `spring.ai.advisor` | Advisor execution time | Queue wait / MCP retries |
| `gen_ai.client.operation` | `ChatModel` latency, provider/model | MCP Server latency and separate model rounds |
| `gen_ai.client.token.usage` | Input/output tokens from provider (when present) | SSE chunks, cost per good request |
| `spring.ai.tool` | Tool execution time during model interaction | Remote attempts and side effects |
| `http.server.requests` (Spring Boot) | HTTP endpoint latency/status | Logical MCP calls per request |
| JVM/process/system meters | CPU, heap, GC, threads, file descriptors | First-content UX perception |

Dotted Micrometer observation names **differ from Prometheus-exported names**: timers can become `_seconds_count`, `_seconds_sum`, and `_seconds_bucket` when histograms are enabled. Always inspect `/actuator/metrics` and `/actuator/prometheus` directly rather than guessing series names.

Useful tags include `spring.ai.chat.client.stream`, `spring.ai.tool.definition.name`, and `gen_ai.request.model`/`gen_ai.response.model`. `spring.ai.tool.call.arguments`, `spring.ai.tool.call.result`, and descriptions can contain sensitive data: **do not export raw contents** by default.

### 20.1. Trace Continuity Across Mixed Imperative/Reactive Stacks

Spring AI 2.1 notes that tool calling includes imperative blocking segments; some streaming paths can lose parent/child spans or context across thread/scheduler hops. Therefore:

1. Never conclude a tool did not run just because a child span is missing.
2. Instrument Host dispatch, MCP HTTP transport, server handlers, and downstream calls independently.
3. Propagate correlation via context/trace headers under policy; never stuff tokens into baggage.
4. Test trace continuity for both `call()` and `stream()`.
5. Cross-check spans against metrics and audits rather than relying on one dashboard.

## 21. Enabling Actuator, Prometheus, and Histograms

Example Maven dependencies for a benchmark environment:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        app.ai.stream.first_content: true
        app.ai.stream.duration: true
        app.mcp.tool.latency: true
  tracing:
    sampling:
      probability: 0.1

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
```

`management.tracing.sampling.probability` applies only once a tracing bridge/exporter is present; this snippet does not enable OTLP on its own. Protect Actuator endpoints with Spring Security/network allowlists—**never** expose metrics or trace endpoints publicly to the Internet.

For fair comparisons, hold sampling and instrumentation constant across all modes. Enabling 100% tracing, raw prompt logs, or a CPU profiler on one run and disabling them on another invalidates the benchmark.

### 21.1. Why Histograms Are Needed for Cluster-Wide p95

Per-pod p95 values cannot be averaged into a cluster-wide p95. With a Prometheus histogram configured:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_ai_stream_first_content_seconds_bucket[5m])
  )
)
```

If `_bucket` does not exist, check registry, histogram config, and labels first. `_seconds_sum / _seconds_count` is the **mean**, not p95; completed-only durations also miss requests still stuck in flight.

## 22. Custom Micrometer Timers at the MCP Boundary

Metrics such as `tools/list` latency, client retry attempts, HTTP pool waits, and TTFC often require explicit instrumentation at the right boundary:

```java
@Component
public class McpPerformanceMeters {

    private final MeterRegistry registry;

    public McpPerformanceMeters(MeterRegistry registry) {
        this.registry = registry;
    }

    public void completedTool(
            String connectionName,
            String resultClass,
            long elapsedNanos) {
        Timer.builder("app.mcp.tool.latency")
            .tags("connection", connectionTag(connectionName),
                  "result", resultClass)
            .publishPercentileHistogram()
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void transportAttempt(String connection, String outcome) {
        registry.counter(
            "app.mcp.remote.attempts",
            "connection", connectionTag(connection),
            "outcome", outcome
        ).increment();
    }

    private String connectionTag(String value) {
        return switch (value) {
            case "orders" -> "orders";
            case "policy" -> "policy";
            default -> "other";
        };
    }
}
```

**Important distinction:** calling `transportAttempt` once at `ToolCallback` measures **logical tool calls**, hiding internal transport retries. To count physical attempts, instrument inside the HTTP/MCP client layer actually sending requests. Keep `connectionTag` values bounded to avoid metric cardinality explosion.

### 22.1. Never Sum Overlapping Durations

A single user request may run two tools in parallel. Summing `toolA` and `toolB` durations can exceed end-to-end wall time; for critical-path analysis, take the **max of parallel branches plus orchestration overhead**, rather than adding spans sequentially.

Measure `queue_wait`, `tool_discovery`, `model_round_1`, `mcp_tool_dispatch`, `model_round_2`, and `serialization` separately. Label unexplained gaps as **unattributed time** rather than blaming the model automatically.

## 23. Non-Streaming Load Testing with k6

Tests the Host HTTP API `POST /api/assistant/query` returning full JSON; this example does **not** speak raw MCP from k6:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Rate, Trend } from "k6/metrics";

const success = new Rate("app_verified_success");
const latency = new Trend("app_verified_latency", true);

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 20,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 50,
      maxVUs: 120
    }
  },
  thresholds: {
    app_verified_success: ["rate>0.99"],
    app_verified_latency: ["p(95)<1500"]
  }
};

export default function () {
  const url = (__ENV.BASE_URL || "http://127.0.0.1:8080")
      + "/api/assistant/query";
  const payload = JSON.stringify({
    workloadId: "W6",
    question: "Check status of DH-42."
  });
  const res = http.post(url, payload, {
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + (__ENV.TEST_TOKEN || "")
    },
    tags: { workload: "W6", mode: "CALL" },
    timeout: "15s"
  });

  let ok = false;
  if (res.status === 200) {
    try {
      const data = res.json();
      ok = data.verified === true
          && typeof data.answer === "string"
          && data.answer.length > 0;
    } catch (_) {
      ok = false;
    }
  }
  success.add(ok);
  if (ok) latency.add(res.timings.duration);
  check(res, { "expected response class": r =>
      r.status === 200 || r.status === 429 || r.status >= 500
  });
}
```

This is a **sample harness**; `data.verified` is an application API field that must be defined and implemented. `rate=20`, thresholds, and durations are illustrative scenarios, **not measurements**. Supply tokens via test environment variables and never commit credentials. Run against authorized staging environments—never load-test third-party services against policy.

**Percentile trap:** `app_verified_latency` records only successful samples. Under overload, timed-out requests drop out of the latency metric, making success p95 look artificially fast. Always report **offered RPS, error/timeout rates, dropped requests, and goodput** alongside success p95.

### 23.1. Do Not Treat Default HTTP Metrics as Streaming TTFC

k6's `http_req_duration`/`http_req_waiting` do not parse individual SSE events to locate **first meaningful content**. On long streams, one HTTP call stays open for seconds while TTFB captures only headers. You need an **incremental SSE-parsing** load generator to measure TTFC.

## 24. Designing an SSE-Aware Streaming Load Generator

A streaming load generator (Java/Node/custom script) needs:

```text
onRequestStart:
  T0 = monotonicClock.now()
  firstContent = null
  previousContent = null
  terminal = null

onResponseHeaders:
  validate status + Content-Type=text/event-stream

onBytesReceived:
  decode UTF-8 incrementally (multibyte chars can split across chunks)
  parse SSE fields data:, event:, id:, retry:, comment
  buffer multiline data of one event
  onCompletedEvent:
    classify HEARTBEAT / METADATA / CONTENT / TERMINAL
    if CONTENT with nonempty meaningful text:
      firstContent ||= now
      record interChunkGap if previousContent != null
      previousContent = now

onTerminal:
  record COMPLETE / ERROR / CANCEL / TIMEOUT
  validate expected output and evidence
  record total duration, bytes, chunk count
```

Test your parser before benchmarking with fixtures covering: empty heartbeats, initial content, multiline `data:`, split multibyte UTF-8, SSE streams missing a final event, HTTP 429 before streaming, client cancel after N events, and slow consumers. **Never** assume every `data:` frame is a model token, since events may carry metadata, progress updates, or application JSON payloads.

## 25. Controlled Benchmarking Procedure

1. **Correctness preflight:** right tools, auth/tenant isolation, valid schemas, clean stream completion, and no tools silently dropped due to type mismatches.
2. **Isolate cold starts:** measure process spawn, legacy `initialize` or modern first-call discovery, TLS, and DB setup separately from steady state.
3. **Warm-up:** bring JIT, connection pools, caches, and model fixtures to identical readiness across modes.
4. **Steady load:** step offered RPS upward, recording E2E p50/p95/p99, TTFC, goodput, failures, CPU, memory, and queues.
5. **Spike:** apply a sudden burst and recovery; inspect 429/backpressure, recovery, timeouts, and fairness.
6. **Soak:** sustain load long enough to expose heap, thread, socket, stream-subscription, or connection leaks.
7. **Failure injection:** slow tools, 429/503 responses, exhausted DB pools, SSE disconnects, model timeouts, and tool catalog refreshes.
8. **Repeat:** run multiple trials and alternate execution order to reduce GC, cache, thermal, and network variance.

At every step, record offered load and dropped/censored requests. Never “polish” p95 by excluding timeouts and ignoring error budgets.

## 26. Measuring Resources Across All Four Layers

| Signal | Host `ChatClient` | MCP Client/Transport | MCP Server | Backend/Model |
|---|---|---|---|---|
| CPU / CPU throttling | Prompt/JSON mapping | Codec/TLS | Tool handler | DB/inference |
| Threads | Servlet + Reactor schedulers | Blocking bridge | Executors | DB workers |
| Heap/GC | Chat context/chunks | HTTP/SSE buffers | JSON output | Cache |
| Connections | Browser SSE | HTTP pool/sockets | Accepted sockets | DB pool |
| Queue wait | `boundedElastic` / host ingress | Pending HTTP acquire | Handler executor | Model/DB queue |
| Network | SSE output | MCP JSON-RPC | Egress | Downstream |
| Errors | Host timeout / 429 | Connect errors | JSON-RPC / `isError` | Rate limits / DB errors |

Low CPU alongside high p95 often indicates waiting on the model provider, connection pools, or DB locks. Many active SSE sockets do not necessarily mean high CPU. Combine signals to locate the bottleneck rather than concluding “async didn't help” from one metric.

### 26.1. Common Diagnostic Signatures

```text
p95 E2E increases
  + CPU throttling rises        → CPU bound / pod limits
  + boundedElastic pending ↑    → blocking bridge / scheduler saturation
  + DB connection pending ↑     → DB pool / slow queries
  + active SSE sockets ↑        → slow consumers / stream leaks
  + provider 429 ↑              → quota / rate limit
  + GC pauses / heap ↑          → excessive buffering / context / memory
```

## 27. Threads, Event Loops, Virtual Threads, and Backpressure

**SYNC on MVC** holds worker threads while waiting on MCP/DB I/O—measure thread occupancy and queues. **Reactive ASYNC** can sustain many in-flight I/O operations with fewer threads when I/O is truly non-blocking, yet a single `.block()` or blocking JDBC call on a Netty event loop stalls everything.

**JDK 21 virtual threads** are an independent experiment for blocking-style code: they can improve concurrent wait capacity in some scenarios without raising model quotas or DB speed, and require checking pinning and resource bounds. Never turn on virtual threads at the same time as switching MCP `type` and credit the gains to ASYNC.

Reactor **backpressure** does not automatically propagate across every HTTP proxy or model provider. Unbounded `onBackpressureBuffer()` lets heap grow to OOM. Track buffered event counts, queue depths, slow-consumer gaps, and cancellations. `Schedulers.boundedElastic()` is not infinite: once threads and queues saturate, requests wait on the scheduler, so a timer started at `MCP send` misses that wait time.

## 28. Connection Pooling and Transport Overhead

Measure independently:

- HTTP/1.1 keep-alive vs. HTTP/2 multiplexing.
- TLS handshakes, DNS lookups, connection reuse, and pending acquire waits.
- Proxy buffering/SSE flushing, compression, and idle timeouts.
- JSON Schema and tool-result payload sizes (bytes in/out).
- `stdio` subprocess spawns, OS pipes, stdout JSON-RPC framing, and stderr logging.
- Modern client creation, shared transport/pools, `PER_REQUEST` vs. `SHARED`/`CUSTOM` scopes.
- `tools/list` frequency, `ttlMs`/`cacheScope`/`listen`, and cache invalidation.

**Never compare local `stdio` against remote HTTPS and claim “stdio beats SYNC”**: the network topologies differ. **Never compare modern `PER_REQUEST` re-listing every request against a warm `SHARED` cache and blame the difference solely on the MCP protocol.** Isolate cold/warm discovery and security boundaries; never share caches across unauthorized users to inflate scores.


## 29. Keep Result Tables Blank Until Actually Measured

Every report table must hold **identical workload, hardware, transport, model, and offered arrival rate**:

| Metric | SYNC + call | ASYNC + call | SYNC + stream | ASYNC + stream |
|---|---|---|---|---|
| Offered RPS | — | — | — | — |
| Verified goodput req/s | — | — | — | — |
| p95 E2E (ms) | — | — | — | — |
| p99 E2E (ms) | — | — | — | — |
| p95 TTFC (ms) | N/A | N/A | — | — |
| p99 content gap (ms) | N/A | N/A | — | — |
| Error/timeout/cancel % | — | — | — | — |
| MCP `tools/list` req/s | — | — | — | — |
| Logical MCP calls/s | — | — | — | — |
| Remote attempts/s | — | — | — | — |
| Host busy threads | — | — | — | — |
| Max active streams | N/A | N/A | — | — |
| Peak heap / GC pause | — | — | — | — |
| Model tokens per good response | — | — | — | — |
| Cost / verified answer | — | — | — | — |

`—` means **unmeasured**, not zero. Never invent numbers like “ASYNC boosts throughput by 40%” or “streaming saves 2 seconds” purely from library descriptions.

### 29.1. Interpreting Results Properly

- `ASYNC` raising goodput while E2E p95 stays flat is a **capacity gain**, not faster single-request latency.
- `STREAM` lowering TTFC while TTLC stays unchanged is a **perceived latency** gain, not shorter total duration.
- `SYNC` having lower p99 at light load yet saturating earlier is a normal trade-off; plot **latency vs. offered load** curves instead of comparing a single load point.
- A mode “winning” by failing faster achieves high raw RPS with **low goodput**.
- A mode holding 3,000 open streams at low CPU is not necessarily bad as long as sockets, memory, and limits stay safe.
- If p95 climbs due to per-request tool listing, properly scoped caching may help far more than switching to WebFlux/ASYNC.

### 29.2. Pragmatic Saturation Thresholds

```text
max offered load such that:
  success_rate >= product_SLO
  p95_E2E <= latency_budget
  p99_E2E <= tail_budget
  p95_TTFC <= streaming_budget (if stream)
  timeout_rate <= error_budget
  pending_queue is bounded and stabilizes
  security/tenant isolation is intact
  resources retain safe headroom
```

These thresholds are set by **product and SRE** from business needs and measurements; never treat sample k6 thresholds as universal industry SLOs.

## 30. Streaming Does Not Automatically Reduce Total Duration

MCP tools typically fetch data before the model writes its final answer:

```text
Step 1: model → "need tool get_order_status"
Step 2: tools/call → wait for MCP Server
Step 3: model → answer text
Step 4: host stream → browser
```

If Step 2 takes 2 seconds, streaming only helps during Steps 3–4—users cannot see verified order content before the tool finishes. The Host may emit **verified progress UI** (“looking up order...”) earlier, yet that is **progress status**, not verified order content. When measuring TTFC, separate UI progress indicators from factual content.

**Never equate MCP progress notifications with final tool results.** Progress events can precede commits, completions, or errors; metrics must separate `progress_event` from `result_verified`.

## 31. Failure Injection Under Load: SYNC vs. ASYNC vs. Streaming

| Injected Fault | Possible Impact | Assertion |
|---|---|---|
| MCP tool slow (3s) | Busy threads/queues or pending I/O rise | Stays within total deadline; p99 explained |
| HTTP 429 from MCP Server | Retries/backoff, lower goodput | No retry storm; errors classified accurately |
| HTTP 503 or server unreachable | Tool temporarily unavailable | Never report “no tool” as “no data exists” |
| HTTP 401/403 | Invalid token/permissions | Never fall back to an admin token |
| Slow-reading browser stream | Buffers/socket occupancy rise | Bounded buffers; zero OOM |
| Browser disconnects mid-stream | Cancellation and cleanup | No unbounded orphan work |
| MCP response sent, client timed out | Tool may have committed side effects | Never auto-retry writes on unknown outcomes |
| Proxy buffers SSE | Browser TTFC spikes despite early host emit | Compare host and load-generator clocks |
| DB connection pool exhausted | Queuing rises, thread/I/O waits climb | DB bottleneck surfaced clearly |
| Model provider rate-limited | Model p95 or 429s climb | Do not blame MCP Server for slowness |
| Modern listen reconnect loop | Socket/connection churn | Separate listen traffic from `tools/call` |
| Tool catalog changes under load | Cache invalidation / re-list burst | Unauthorized tools never exposed |
| Two tenants send concurrent load | Contention / isolation risk | Zero data/tool leaks; acceptable fairness |

Note: cancelling an HTTP stream does not guarantee a DB transaction or external write rolled back. Write tools require operation IDs, idempotency, and independent reconciliation.

## 32. Aligning Timeouts, SLOs, and Tool-Call Budgets

A **hypothetical budget plan**:

```text
User-facing total deadline      = 12s
Reserve for final response      = 2s
MCP request-timeout             = 4s  (per exchange)
MCP transport connect timeout   = 2s
Modern MCP whole-call timeout   = 8s
Allowed model rounds            = 3
Logical tool-call budget        = 5
Remote retry budget             = per tool type
```

Do not set 12s at **every layer** and hope conversations finish under 12s. Streaming also needs TTFC targets, idle-gap thresholds, and absolute stream deadlines. Client timeouts do not stop backend execution automatically.

### 32.1. Tool-Call Loops and Hidden Attempts

Supporting Spring AI versions offer per-turn call limits that stop model loops, yet **do not** automatically bound hidden SDK HTTP retries or repeated calls across **different user requests**. Measure `logical_tool_calls`, `remote_attempts`, and `verified effects` separately.

### 32.2. Never Mask Saturation by Tweaking Timeouts

Shrinking timeouts merely turns slow responses into errors. Adding executor threads helps up to a point, then worsens DB contention and CPU context switching. Tune parameters only after locating the real bottleneck using CPU, queues, pools, traces, and load curves.

## 33. Minimum Dashboard and Alerting

An operational dashboard should organize into four sections:

**User-facing:** offered rate, goodput, E2E p95/p99, TTFC, TTLC, stream gaps, cancel/error rates, and SLO burn.

**Spring AI / model:** `spring.ai.chat.client` and `spring.ai.advisor` observations, model rounds, `gen_ai.client.operation` p95, input/output tokens, tool calls per turn.

**MCP:** per-connection tool-call latency, discovery time, HTTP remote attempts, 401/403/429/503 counts, `CallToolResult.isError`, active sessions/streams, modern listen health, and cache scope.

**Resources:** CPU throttling, heap/GC, blocked threads, `boundedElastic` queue, HTTP/DB pool pending waits, file descriptors/sockets, ingress/egress bytes.

Combine conditions in alerts:

- p95 exceeds SLO **and** minimum sample count holds across multiple windows.
- Goodput drops while offered rate stays steady.
- Browser TTFC rises while Host TTFC stays flat → inspect proxy buffering/flushing.
- Active streams climb while completions/cancellations drop → suspect leaks or stalled consumers.
- Remote attempts per logical call jump → retries or reconnect storms.
- Model token cost per verified response climbs as context or tool catalog expands.

**Never turn raw prompts, bearer tokens, sensitive order IDs, or user IDs into metric labels.** Correlation IDs belong in access-controlled trace/log stores, not high-cardinality Prometheus series.

## 34. Hands-On Lab: Benchmarking Three Execution Modes Against a Mock MCP Server

**Goal:** Build `orders-benchmark` with a Spring Boot host, MCP Server, and mock downstream with configurable latency. Use synthetic test data and model fixtures with zero real side effects.

### Part A — Build Fixtures

1. Create an MCP Server exposing `get_order_status`, `get_policy`, and `search_products`.
2. Provide matching sync and async implementations per API with identical output schemas.
3. Configure downstream fixtures for `50/200/800 ms` latency, configurable 429/503 probabilities, and varying JSON payload sizes.
4. Expose `POST /api/assistant/query` for `ChatClient.call()` and `POST /api/assistant/stream` for SSE from `ChatClient.stream()`.
5. Use a fake/scripted `ChatModel` producing identical tool calls, plus a live-model suite only where authorized for load.
6. Match production MCP revisions, transports, authentication, and tenant scopes.
7. Lock Spring AI BOM and MCP Java SDK versions; create a run manifest per section 9.

### Part B — Instrument

1. Enable Actuator/Prometheus and Spring AI observations.
2. Measure p50/p95/p99 E2E, MCP tools, model rounds, and queue waits.
3. Measure TTFB, TTFC, TTLC, content gaps, and terminal states on the SSE load generator.
4. Measure remote attempts, `tools/list`, connection pools, and modern cache/listen behavior.
5. Measure CPU, RSS/heap, GC, threads, scheduler queues, sockets, and DB pools.
6. Verify tool outputs and arguments never leak into logs when tracing is enabled.

### Part C — Execute the Matrix

1. A1–A4: direct MCP SDK SYNC/ASYNC × MCP Server SYNC/ASYNC.
2. B1–B4: `ChatClient.call()/stream()` × MCP Client type on the identical workload.
3. Warm up, then ramp open-loop offered load across steps; sustain steady duration per step and record every error.
4. Run spike, soak, slow-consumer, and disconnect tests.
5. Repeat each mode across multiple runs in alternating order; report medians and spread rather than cherry-picking the “best run.”
6. When testing modern `PER_REQUEST` vs. `SHARED`, treat it as a **separate cache/lifecycle experiment** with proper service-identity scoping.

### Part D — Report

Populate the table in section 29 with real measurements, attach dashboards/traces, explain bottlenecks, and verify every comparison held offered load, model, and tool fixtures constant.

**Questions to answer:**

- On I/O-bound workloads, did ASYNC reduce blocked threads or queue waits?
- Through `ToolCallbackProvider`, how much did the blocking bridge limit async gains?
- How did streaming change TTFC **with tools** vs. **without tools**?
- At which offered load did p99 spike, and where was saturation?
- Did slow consumers degrade buffers, heap, or percentiles for other users?
- Did modern per-request `tools/list` add notable overhead, and was caching properly scoped?
- Under 429/503 faults, how did goodput and error budgets behave, and did retry storms occur?

### Part E — Acceptance Criteria

| Item | PASS Criterion |
|---|---|
| Fair comparison | Model, workload, transport, and resources held constant |
| Correctness | Goodput counts only verified responses |
| End-to-end | Reports p95/p99, errors/timeouts, and offered load |
| Streaming | True TTFC, heartbeats excluded, accurate terminal states |
| Async | Never blocks event loops; `ToolCallback` bridge accounted for |
| Bottleneck | Evidence pinpoints scheduler, DB, model, CPU, or transport |
| Resilience | Tested against 429/503, disconnects, and slow consumers |
| Security | Actor/tenant isolation intact and zero leaked credentials |
| Reproducibility | Manifests, run IDs, and repeated trials included |
| Reporting | Zero fabricated numbers; no invalid p95 averaging |

## 35. Common Misconceptions

| Misconception | Why It Is Wrong | Right Practice |
|---|---|---|
| “ASYNC is always faster” | Blocking bridges, DBs, or providers still bottleneck | Compare load curves and metrics |
| “`stream()` means MCP tools stream tokens too” | `ChatModel` `Flux` differs from MCP SSE transport | Measure each layer separately |
| “HTTP 200 means the request succeeded” | Streams can fail mid-flight | Check terminal state and result |
| “TTFB equals TTFT” | Headers/heartbeats are not tokens | Measure real TTFC/TTFT |
| “One SSE event equals one token” | Events can carry multiple tokens or metadata | Use provider token usage metrics |
| “`ToolCallback` from an ASYNC client is non-blocking” | The adapter still uses a blocking contract | Offload to scheduler and test |
| “1,000 active streams = high CPU” | Streams can sit idle on I/O | Check CPU, sockets, and buffers |
| “Mean of pod p95s equals global p95” | Percentiles cannot be averaged | Aggregate histogram buckets |
| “Measuring completed requests is enough” | Stuck requests remain in flight | Track dropped/censored requests |
| “1 VU load proves SLO compliance” | Closed-loop hides coordinated omission | Use open-loop workloads |
| “Smaller timeouts boost throughput” | Usually raises error rates | Measure goodput |
| “Unlimited buffers protect streaming” | Can cause OOM | Use bounded backpressure |
| “Tool discovery is free” | Modern `PER_REQUEST` may re-list repeatedly | Measure cold/warm/caching |
| “Use one `SHARED` cache for all users for speed” | Can leak private catalogs | Scope caches by identity |
| “Adding threads fixes every bottleneck” | DB, model, and rate limits stay fixed | Profile and enforce rate caps |
| “Tracing has zero measurement impact” | Instrumentation adds overhead | Fix sampling/config across runs |
| “Stream cancel auto-rolls back write tools” | Backend may already have committed | Use idempotency and reconciliation |
| “One run is enough proof” | GC, cache, and network jitter vary | Repeat and report variance |

## 36. Benchmark Implementation Checklist

- [ ] Separate MCP Client type, MCP Server type, `ChatClient` `call`/`stream`, and transport.
- [ ] Lock BOM, protocol revision, and server/client SDK versions.
- [ ] Verify `tools/list` and response schemas work in every mode.
- [ ] Hold workload, model, test data, topology, and auth scopes identical.
- [ ] Include warm-up, cold-start, steady, spike, and soak runs.
- [ ] Use open-loop arrival rates when testing SLOs under offered load.
- [ ] Count verified goodput, errors, timeouts, cancellations, and dropped requests.
- [ ] Report p50/p95/p99 E2E, per-tool latency, model time, and queue wait.
- [ ] Distinguish TTFB, TTFT, TTFC, TTLC, and terminal completion.
- [ ] Measure TTFC on an SSE-aware client, not just host headers.
- [ ] Parser handles heartbeats, multiline events, split UTF-8, and disconnects.
- [ ] Never call `.block()` from a WebFlux event loop.
- [ ] Monitor `boundedElastic` threads/queues and HTTP/DB pool waits.
- [ ] Collect CPU, GC, heap, RSS, threads, FDs, sockets, and egress per node.
- [ ] Histogram buckets suit p95/p99 targets and include sample counts.
- [ ] Keep tracing/sampling identical; disable raw prompt/tool content logs.
- [ ] Measure `tools/list`, cache scope, and listen behavior separately in modern mode.
- [ ] Test multi-tenant isolation and per-request authorization.
- [ ] Include 429/503/timeout/slow-consumer/disconnect fault injection.
- [ ] Ensure load tests never execute write tools against production.
- [ ] Retain run manifests, repeated trials, and bottleneck analysis.
- [ ] Never publish estimates as benchmark measurements.
- [ ] STEP 6 domain Content QA has not yet been run in this task.

## Conclusion

In `SPRING_AI_MCP`, **load testing SYNC, ASYNC, and streaming** begins with **separating programming models, MCP SDK layers, the Host `ChatClient`, and the transport**. Selecting `ASYNC` on the MCP Client does not make `ToolCallbackProvider` non-blocking; calling `ChatClient.stream()` does not turn `tools/call` into a token stream; and SSE TTFB does not mean the user received useful content.

Results are meaningful only when identical workloads, authentication, and resource budgets are compared using **goodput**, p95/p99, TTFC/TTLC, queue wait, concurrency, CPU/GC/socket usage, token costs, and error rates. Spring AI Observability and Micrometer form the foundation, while MCP tool discovery, transport retries, and perceived streaming require targeted custom instrumentation.

**Takeaway:** *The right mode is whichever produces accurate results and meets SLOs at target load within resource and security boundaries—not necessarily the one labeled ASYNC or STREAMING.*

### References

- [Spring AI 2.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): SYNC/ASYNC, blocking `ToolCallbackProvider`, modern client scopes, timeouts, and streaming threads.
- [Spring AI 2.1 — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): SYNC/ASYNC handlers and STDIO/WebMVC/WebFlux transports.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, Reactor and mixed imperative–reactive notes.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics/tracing for `spring.ai.chat.client`, `gen_ai.client.operation`, and `spring.ai.tool`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks, advisors, and tool budgets.
- [MCP 2025-11-25 — Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports): Streamable HTTP, stdio, SSE/reconnect/cancel.
- [MCP 2026-07-28 — Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports): stateless transport, metadata, request-scoped SSE.
- [MCP Java SDK — Modern Client](https://java.sdk.modelcontextprotocol.io/latest/client-modern/): transport/client lifecycle, sync/async, and timeouts.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Prometheus, JVM/HTTP/percentile histograms.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace context and sampling.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram aggregation.
- [Grafana k6 — Executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/): constant-arrival-rate and open-loop load.
- [Grafana k6 — Built-in Metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): HTTP timings and custom `Trend`/`Rate`.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): schedulers, backpressure, and cancellation.

**Version/scope note:** Descriptions of `spring.ai.mcp.client.modern.*`, blocking `ToolCallbackProvider`, and `ChatClient.stream()` reflect Spring AI **2.1.0** documentation alongside legacy MCP `2025-11-25` and modern `2026-07-28`. Java, YAML, k6, and PromQL snippets are **implementation patterns**, not pre-built binaries or executed benchmarks; verify exact BOM, SDK, and endpoint/test contracts in your project. This lesson completed STEP 4 content authoring and has not yet undergone STEP 6 domain Content QA.
