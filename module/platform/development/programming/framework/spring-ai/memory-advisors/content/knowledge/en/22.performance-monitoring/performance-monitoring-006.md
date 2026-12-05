# Advisor Metrics and Traces in Spring AI

A chatbot can **answer accurately yet slowly**, **recall history yet burn too many tokens**, or **retrieve semantic memory successfully yet enforce the wrong authorization filter**. Looking only at the text returned by `ChatClient`, it is hard to tell where time went: reading `ChatMemoryRepository`, executing `MessageChatMemoryAdvisor`, querying `VectorStore`, calling tools, or waiting on `ChatModel`.

Spring AI provides **observability** built on **Micrometer Observation**, emitting **metrics** (aggregated measurements) and **distributed traces** (a request's path across components). This lesson belongs to the **Performance and Monitoring** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. It focuses on Advisors attached to `ChatClient`, combining conversation memory, RAG, tools, and streaming—while controlling sensitive data, cost, and consistency.

After this lesson, you will be able to:

- Distinguish **metrics**, **traces/spans**, **logs**, and provider **usage**.
- Identify the `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, `db.vector.client.operation`, and `spring.ai.tool` observations.
- Read the **inclusive duration** of an Advisor accurately without mistaking it for the Advisor's own self-time.
- Enable Spring Boot Actuator, Prometheus, and tracing; read timer, error, token, and active-call metrics.
- Create custom metrics for `ChatMemory.get/add/clear` and **time-to-first-token** without logging conversation content.
- Design dashboards/SLOs and investigate latency spikes, rising tokens, tool loops, and abnormal vector retrieval.
- Understand the limits of sampling, trace propagation, streaming cancellation, high-cardinality tags, and privacy.

> **Version scope:** observation names and attributes in this lesson align with official **Spring AI 2.1.0** documentation. Prometheus series name examples were cross-checked against **Metrics Reference 2.1-SNAPSHOT**; since that is a development reference, inspect live output from `/actuator/prometheus` on your running version when deploying. Spring AI 2.1.0 marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` *deprecated*, guiding migration toward **Session Memory**; `VectorStoreChatMemoryAdvisor` is not deprecated. This lesson covers both styles because many applications are migrating.

## 1. Four Observability Signals and the Questions They Answer

| Signal | What It Provides | Example Question | Limitations |
| --- | --- | --- | --- |
| **Metrics** | Time-aggregated quantities: call counts, latency, errors, tokens, concurrency. | "How much did ChatClient P95 latency rise in the last 5 minutes?" | Does not reconstruct an individual request end-to-end. |
| **Trace** | Parent–child relationships between **spans/observations** of a request or processing flow. | "Was this chat turn slow because of an Advisor, vector query, tool, or model?" | Subject to sampling; some spans fail to link if context is lost. |
| **Log** | Timestamped event messages, often correlated via trace ID. | "When did the repository return a timeout error?" | Risks leaking PII, prompts, or secrets; never use as an ad-hoc transcript store. |
| **Usage metadata** | Token/consumption details reported by the model provider via `ChatResponse` or telemetry. | "How many input/output tokens did the request consume?" | Not every provider reports full details; may aggregate across multiple model calls. |

**Metrics are not traces**, **traces are not transcripts**, and **provider-reported tokens are not client-estimated tokens**. A solid operations dashboard combines all signals while respecting their distinct scopes and reliability boundaries.

### Example of a Single Request

One question can trigger `MessageChatMemoryAdvisor`, `QuestionAnswerAdvisor`, `ToolCallingAdvisor`, and `ChatModel`:

```text
POST /api/chat
  -> ChatClient
     -> MessageChatMemoryAdvisor: read history, augment prompt
     -> QuestionAnswerAdvisor: vector similarity search
     -> ToolCallingAdvisor: may invoke tools
     -> ChatModel: model call #1
        -> tool execution
        -> ChatModel: model call #2
     -> memory persists assistant reply

Metrics: aggregate request counts, latency, tokens, errors per component
Trace: span-by-span path of this specific request
Log: sanitized system errors/status events
Usage: provider-billed tokens per model call / available total
```

An indicator saying "`ChatClient` took 2.4 seconds" does not mean all 2.4 seconds came from the model; inspect child spans and tool invocation counts.

## 2. Observations and Spans: Spring AI's Core Model

Spring AI relies on the Micrometer ecosystem:

- **Observation** describes an observed operation with a name and key/value pairs. With proper configuration, it emits both metrics and spans.
- **MeterRegistry** stores/exports metrics to Prometheus or other backends.
- **ObservationRegistry** manages observation lifecycles. In Spring Boot apps with Micrometer configured, Spring AI uses the auto-configured registry.
- **Tracer** creates and links spans; an exporter (OTLP, Zipkin…) ships traces to a backend.
- **Trace ID** correlates spans belonging to one journey; **span ID** identifies a single operation. Neither is a business `conversationId` or `requestId`.

```mermaid
flowchart TD
    HTTP["HTTP server observation"] --> CC["spring.ai.chat.client"]
    CC --> A1["spring.ai.advisor — memory"]
    A1 --> A2["spring.ai.advisor — RAG"]
    A2 --> TC["spring.ai.advisor — tool orchestration"]
    TC --> LLM["gen_ai.client.operation — model call"]
    A2 --> VS["db.vector.client.operation — query"]
    TC --> TOOL["spring.ai.tool — tool execution"]
    LLM --> T["gen_ai.client.token.usage — tokens"]
    TOOL --> LLM2["gen_ai.client.operation — next model call"]
```

This is an **illustrative ideal trace**, not a guarantee every request has this exact shape. Ordering and nesting depth depend on Advisor `getOrder()`, version, tool loops, streaming, and which backends are instrumented. Some steps omit spans if no tracing handler is active or if dropped by sampling.

### Low Cardinality vs. High Cardinality

Spring AI distinguishes:

- **Low-cardinality keys**: bounded value sets (Advisor name, model, operation kind…). Placed in both **metrics and traces**.
- **High-cardinality keys**: potentially unbounded values (conversation ID, Advisor list, order…). Per Spring AI docs, these go into **traces**, not default metrics.

| Sample Key | Cardinality | Notes |
| --- | --- | --- |
| `spring.ai.advisor.name` | Low | Groups latency by Advisor name. |
| `spring.ai.kind` | Low | e.g., `advisor`, `chat_client`, `vector_store`. |
| `gen_ai.request.model` | Low on ChatModel | Invoked model; keep model label counts controlled. |
| `spring.ai.chat.client.conversation.id` | High | May be personal/user-identifying data; never turn into a Prometheus tag. |
| `spring.ai.chat.client.advisors` | High | List of Advisors configured for the request. |
| `spring.ai.advisor.order` | High | Shows actual ordering when debugging chains. |

**High cardinality does not mean safe to expose externally.** Trace IDs or conversation IDs inside spans still require access policies, retention limits, sampling, and redaction. Never add `userId`, verbatim questions, or document IDs as timer/counter labels.

## 3. Five Most Important Observations for ChatClient + Advisors

Spring AI 2.1 documentation defines these observation names:

| Observation Name | Created When | What to Inspect |
| --- | --- | --- |
| `spring.ai.chat.client` | `ChatClient.call()` or `stream()` executes. | End-to-end latency inside `ChatClient`, stream mode, errors. |
| `spring.ai.advisor` | Each Advisor in the chain executes. | Advisor name, order, inclusive duration wrapping inner chain. |
| `gen_ai.client.operation` | `ChatModel.call/stream` (and select model operations) runs. | Model latency, provider, model name, token usage. |
| `spring.ai.tool` | A tool executes during a tool-calling round. | Tool name, latency, exceptions. |
| `db.vector.client.operation` | `VectorStore` executes query/add/upsert/delete per implementation. | Vector backend, operation kind, query/write latency. |

**Not every repository method has a built-in standard observation.** Specifically, do not assume every `ChatMemoryRepository.get/saveAll` or JDBC/Redis client automatically emits a `spring.ai.chat.memory.get` metric. Without granular storage metrics, observe the JDBC/Redis backend separately or wrap the service/repository layer with a custom Observation.

### Remember This Key Fact: Advisor Latency Is Inclusive

A `spring.ai.advisor` observation measures **both the Advisor's own processing and all inner Advisors downstream of it**. Suppose:

```text
A = Memory Advisor — 1.80 s (includes RAG + Model)
  B = RAG Advisor — 1.55 s (includes Model)
    C = Model call — 1.20 s
```

Do not say "Memory Advisor spent 1.80s, RAG spent 1.55s, model spent 1.20s" and sum them to 4.55s. That **double-counts nested durations**.

In an ideal example with no parallel branches, subtracting inclusive times hints at where to investigate, yet **never treat simple subtraction as a canonical self-time metric** when tool loops, parallelism, cancellations, multi-query RAG, or partially overlapping spans exist.

To know "how long `ChatMemory.get` alone took", place a **direct observation around `memory.get`**, separate from the outer memory Advisor span.

## 4. Configuring Spring Boot Actuator and Prometheus

Spring AI includes instrumentation, but collecting metrics requires collection infrastructure. For a Spring Boot app using a compatible BOM, e.g., Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Micrometer registry exporting Prometheus scrape endpoint:
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // ChatModel / VectorStore / Session Memory starters
    // selected and managed by the project BOM.
}
```

Never hardcode arbitrary Micrometer starter versions conflicting with the Spring Boot BOM. Spring AI/BOM, Spring Boot, and storage backends must **match the compatibility matrix**.

Lab configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"

  metrics:
    tags:
      application: spring-ai-memory-lab

  tracing:
    sampling:
      probability: 0.10

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
```

The YAML settings intentionally ensure **prompts, completions, tool content, and vector results stay out of telemetry**. Some properties apply only when the corresponding component observation is supported; verify runtime behavior for your exact version.

When running in the lab:

```text
GET http://localhost:8080/actuator/health
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/metrics/spring.ai.advisor
GET http://localhost:8080/actuator/prometheus
```

Before any `ChatClient` call runs, related meter names may not appear yet: many timers register lazily on first measurement. In Spring Boot, the Prometheus endpoint is **not exposed over HTTP automatically** without configuration. Protect management endpoints with network policies/Spring Security so only the monitoring system can scrape them.

### Choosing Tracing Libraries by Spring Boot Line

Spring Boot integrates **Micrometer Tracing** with different exporter starters depending on major version:

- **Spring Boot 4.x**: current docs support `org.springframework.boot:spring-boot-starter-opentelemetry` for OTLP or `spring-boot-starter-zipkin` for Zipkin/Brave. Configure exporter endpoints via the matching properties.
- **Spring Boot 3.x**: commonly uses `io.micrometer:micrometer-tracing-bridge-otel` with `io.opentelemetry:opentelemetry-exporter-otlp`, or the Brave bridge + Zipkin reporter. Endpoint property names may differ from Boot 4.
- **Non-Boot applications**: manually wire `ObservationRegistry`, handlers, and `MeterRegistry`/Tracer and pass the registry into supported components.

Never copy a Boot 4 dependency/config snippet verbatim into a Boot 3 project. Check the tracing guide for your **exact Spring Boot version** and actual dependency tree.

## 5. Timer Metrics: Count, Sum, Max, Active

A Micrometer `Timer` exposes execution counts and duration distributions. Spring AI uses dot-separated observation names; in **Prometheus**, dots become underscores with suffixes appended.

Examples from Metrics Reference 2.1-SNAPSHOT:

| Observation | Typical Prometheus Series | Interpretation |
| --- | --- | --- |
| `spring.ai.chat.client` | `spring_ai_chat_client_seconds_count`, `_sum`, `_max` | Completed `ChatClient` operations and total duration. |
| `spring.ai.advisor` | `spring_ai_advisor_seconds_count`, `_sum`, `_max` | Inclusive duration of each Advisor. |
| `gen_ai.client.operation` | `gen_ai_client_operation_seconds_count`, `_sum`, `_max` | Duration of model operations. |
| `spring.ai.tool` | `spring_ai_tool_seconds_count`, `_sum`, `_max` | Tool execution duration. |
| `db.vector.client.operation` | `db_vector_client_operation_seconds_count`, `_sum`, `_max` | Vector Store operation duration. |
| `*.active` | e.g., `gen_ai_client_operation_active_seconds_count` | Currently active operations depending on registry export. |

**Timer units are seconds** in Prometheus. A `_seconds_count` series measures completed calls, not currently in-flight requests.

Do not assume `_max` reflects the all-time historical peak; max decay depends on registry and step windows. `active` metric names also vary across some Spring AI/registry versions; inspect live `/actuator/prometheus` output for your version before writing alerts.

### Calculating Average Latency

With PromQL:

```promql
sum(rate(spring_ai_chat_client_seconds_sum[5m]))
/
clamp_min(
  sum(rate(spring_ai_chat_client_seconds_count[5m])),
  1e-9
)
```

This returns **average latency of operations completed over the 5-minute window**, not p95. To group by streaming mode:

```promql
sum by (spring_ai_chat_client_stream) (
  rate(spring_ai_chat_client_seconds_sum[5m])
)
/
clamp_min(
  sum by (spring_ai_chat_client_stream) (
    rate(spring_ai_chat_client_seconds_count[5m])
  ),
  1e-9
)
```

Exact labels depend on exporter/version; if `spring_ai_chat_client_stream` is absent, inspect emitted tags rather than guessing another label name.

## 6. Measuring p95/p99: Histograms Required, Never Substitute Averages

LLM latency distributions typically exhibit a **long tail**. Two systems averaging 1.5 seconds deliver vastly different user experiences if one hits a 12-second p95.

Prometheus `histogram_quantile` requires `_bucket` series. Micrometer/Spring Boot **does not automatically enable histogram buckets for every timer by default**. In a lab, enable:

```properties
management.metrics.distribution.percentiles-histogram.gen_ai.client.operation=true
management.metrics.distribution.percentiles-histogram.spring.ai.chat.client=true
management.metrics.distribution.percentiles-histogram.spring.ai.advisor=true
```

Then check `/actuator/prometheus` to confirm `_bucket{le="..."}` exists.

Example p95 by model provider:

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{
      gen_ai_operation_name="chat"
    }[5m])
  )
)
```

For Advisors:

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_bucket[5m])
  )
)
```

**Advisor P95 is still inclusive duration.** To compare the performance of memory loading itself, record an independent `app.ai.memory.get` timer. Adding buckets multiplies time series and storage cost; avoid enabling hundreds of buckets across thousands of label combinations.

## 7. Reading a Real Distributed Trace

Suppose a user asks: "What did I choose to store memory with in the previous turn? Compare it with the company's deployment guide."

A trace might look like:

```text
traceId = a1b2...                 (illustrative)
HTTP POST /api/chat                2.70 s
└─ spring.ai.chat.client           2.58 s
   └─ spring.ai.advisor: Memory    2.55 s   inclusive
      └─ spring.ai.advisor: RAG    2.35 s   inclusive
         ├─ db.vector.client.operation query    0.18 s
         └─ gen_ai.client.operation chat         2.02 s
            └─ spring.ai.tool execute_tool      0.12 s
```

Not every real trace follows this exact shape; if a tool call triggers another model round, **multiple** `gen_ai.client.operation` spans appear, and provider HTTP spans may not nest exactly as drawn.

An investigation workflow:

1. Locate the trace by time/HTTP route/authorized trace ID.
2. Check `spring.ai.chat.client` for overall time spent inside the client.
3. Check count and ordering of `spring.ai.advisor`; confirm memory/RAG Advisors are configured properly.
4. Check `db.vector.client.operation`: query count, slow queries, which backend.
5. Check `gen_ai.client.operation`: model call count, latency, and model name.
6. Check `spring.ai.tool`: which tools ran and whether abnormal tool loops occurred.
7. If all child spans are fast yet the Advisor still shows leftover time, inspect uninstrumented `ChatMemoryRepository` DB calls, compaction, serialization, or scheduling.
8. Check errors/cancellations, sampling, and propagation before assuming a "missing span" means the operation never ran.

### Special Warning About OpenAI Streaming

Spring AI 2.1.0 documentation notes a specific limitation: with **OpenAI streaming**, HTTP-layer observations (`okhttp.requests`) may be recorded yet **not parented as children of the model span** due to thread/context switching inside the SDK, even though `traceparent` may still propagate outbound.

Thus a standalone HTTP span in the trace UI **does not necessarily** mean the request lacked ChatModel instrumentation. Cross-check model provider, streaming mode, and version; verify using model operation counts, log correlation, and backend documentation before altering your tracing setup.

## 8. Observing Advisors vs. Observing Memory Operations Directly

`MessageChatMemoryAdvisor` loads old messages, augments prompts, and saves user/assistant messages. `VectorStoreChatMemoryAdvisor` also performs embeddings and vector queries; `SessionAdvisors` in 2.1 perform event reads/writes/compaction.

Spring AI emits `spring.ai.advisor` covering Advisor execution, but **does not promise a built-in metric for every `ChatMemory.get`, `add`, or `clear` call**. When debugging requires isolating storage, instrument at the service layer or with a repository decorator:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class ObservedMemoryReader {

    private final ChatMemory memory;
    private final ObservationRegistry observations;

    public ObservedMemoryReader(ChatMemory memory,
                                ObservationRegistry observations) {
        this.memory = memory;
        this.observations = observations;
    }

    public List<Message> getForAuthorizedConversation(String conversationId) {

        // Caller must verify owner/tenant before invoking this method.
        Observation observation =
                Observation.createNotStarted("app.ai.memory.get", observations)
                        .lowCardinalityKeyValue("backend", "jdbc")
                        .lowCardinalityKeyValue("operation", "get")
                        .start();

        try (Observation.Scope scope = observation.openScope()) {
            return memory.get(conversationId);
        }
        catch (RuntimeException failure) {
            observation.error(failure);
            throw failure;
        }
        finally {
            observation.stop();
        }
    }
}
```

**This is an application-created class**, not a built-in Spring AI `ObservedMemoryReader` API. The `backend=jdbc` tag is an example assumption and must match your actual implementation. Never add `conversationId` as a `lowCardinalityKeyValue`: one user can create thousands of IDs, triggering a **cardinality explosion** in Prometheus.

**Scope limitation:** this helper only captures `get` calls **passing through it**. If `MessageChatMemoryAdvisor` holds another `ChatMemory` bean and calls `get` directly, helper metrics will **miss** reads inside the Advisor. To instrument everything, use a **shared `ChatMemory`/`ChatMemoryRepository` decorator** injected into the Advisor, or instrument directly at an authorized datasource/backend layer.

### Creating Too Many Spans Hurts Performance

An Advisor might retrieve 10 documents and write 20 entries. Opening 30 tiny spans per message inflates telemetry overhead and trace clutter. Create spans only at **operationally meaningful boundaries**: `memory.load`, `memory.save`, `rag.search`, `session.compact`; use aggregate count/size metrics for items instead of per-token or per-chunk spans.

## 9. Separating Advisor Self-Time from Storage Latency

A helpful observation pattern separates specific operations:

```mermaid
flowchart LR
    A["spring.ai.advisor: Message memory (inclusive)"] --> B["app.ai.memory.get (custom)"]
    A --> C["prompt assembly"]
    A --> D["inner advisor / ChatModel"]
    A --> E["app.ai.memory.add (custom)"]
    X["spring.ai.advisor: semantic memory"] --> V["db.vector.client.operation"]
    X --> EM["gen_ai.client.operation: embedding"]
    X --> XM["ChatModel + other advisors"]
```

Diagnosis:

- If `spring_ai_advisor` rises while `app_ai_memory_get` stays steady and `gen_ai_client_operation` rises: suspect the model/provider, not just memory.
- If `app_ai_memory_get` rises while model latency stays steady: suspect JDBC/Redis/NoSQL backends, locks, pools, or queries.
- If `db_vector_client_operation{db_operation_name="query"}` rises: suspect vector indexes, metadata filters, vector DB load, or query volume.
- If `gen_ai_client_operation` counts rise **faster than HTTP requests**: inspect tool loops, retries, multiple subscribers, or multi-call fallbacks.
- If `app_ai_memory_add` increases after streaming yet users see errors: inspect persistence state separately; timer duration does not prove the user received the full response.

Never deduce "memory lag" simply by computing `Advisor elapsed - model elapsed` and calling the remainder database time: intermediate steps, repeated model calls, and concurrent execution invalidate naive subtraction.

## 10. Token Metrics and Model Cost

Spring AI observes `ChatModel` alongside `gen_ai.client.token.usage` when providers report usage. In Prometheus, the typical counter is:

```text
gen_ai_client_token_usage_total{
  gen_ai_token_type="input" | "output" | "total",
  gen_ai_request_model="...",
  gen_ai_system="..."
}
```

**Never sum `input`, `output`, and `total` together**, because `total` already includes input and output. Choose either summing `total` **or** summing `input` + `output`. Not all providers return usage for every call/stream mode. When usage is absent, **never record 0 and conclude zero tokens were consumed**.

PromQL for tokens/second by model:

```promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
)
```

Tokens per minute (to visualize consumption rate):

```promql
sum by (gen_ai_request_model, gen_ai_token_type) (
  rate(gen_ai_client_token_usage_total{
    gen_ai_token_type!="total"
  }[5m])
) * 60
```

For billing, you need rates per model, input/output tiers, cached tokens, embedding models, and provider billing rules. **Token counts are not automatically money.** Long history increases input tokens via `MessageChatMemoryAdvisor`; RAG and semantic memory add prompt passages and can incur separate embedding/vector search costs.

### Reading Usage in Java

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    Usage usage = response.getMetadata().getUsage();
    if (usage != null) {
        System.out.println("Input: " + usage.getPromptTokens());
        System.out.println("Output: " + usage.getCompletionTokens());
        System.out.println("Total: " + usage.getTotalTokens());
    }
}
```

This snippet is for lab testing with synthetic requests—never log raw prompts or keys. `ChatResponse.getMetadata().getUsage()` may aggregate usage across `ToolCallingAdvisor` rounds at the ChatClient level, whereas model-level metrics measure **per model call**. Compare metrics at **matching scopes**, avoiding treating a full-turn total as a single model call.

## 11. Tool Calling: Why Can One Request Have Multiple Model Spans?

`ToolCallingAdvisor` can operate like this:

```text
ChatClient call #1
  ChatModel call #1 → model requests tool
  spring.ai.tool    → executes tool
  ChatModel call #2 → model consumes tool result
  Final ChatClient response
```

Consequently:

- One `spring.ai.chat.client` does not map 1:1 to one `gen_ai.client.operation`.
- Multiple `spring.ai.tool` spans can occur within a single turn.
- A custom Advisor placed **inside** the tool loop can execute multiple times; incrementing a `business_requests` metric there miscounts user turns.
- Long tool results inflate tokens on subsequent model calls; measure both **per model call** and per turn.
- A succeeding `spring.ai.tool` span does not prove tool side effects were confirmed to the user or rolled back if the request later fails.

Use the `spring.ai.tool.definition.name` tag for tool identity (a small bounded set). Never put tool arguments or results in metric labels. Spring AI allows enabling tool content in observations, yet keeps it **off by default** due to data exposure risks; keep it off in production.

### Detecting Abnormal Tool Loops

A dashboard can compute:

\[
\text{modelCallsPerChat} =
\frac{\text{rate(model call count)}}{\text{rate(ChatClient call count)}}
\]

This is only a **rough average**. If your system runs embeddings, filter by `gen_ai_operation_name="chat"`. Also exclude direct `ChatModel` calls bypassing `ChatClient`, or segment by route/service before interpreting the ratio.

When the ratio jumps unexpectedly, inspect tool retries, recursive advisors, streaming reconnects, and validation/fallback model calls. Do not assume an error automatically; valid tasks may legitimately require multiple tool rounds.

## 12. VectorStore, Semantic Memory, and RAG in Traces

Both `VectorStoreChatMemoryAdvisor` and `QuestionAnswerAdvisor` can use `VectorStore`, with different scopes:

| Flow | Query | Security Requirements | Metrics to Watch |
| --- | --- | --- | --- |
| Semantic memory | Find relevant messages in the same conversation. | Owner-verified `conversationId` and proper metadata filter. | Vector queries/adds, latency, retrieved results; prompt tokens. |
| RAG | Search `Document`s in a corpus. | Tenant/ACL/status/source filters. | `db.vector.client.operation`, document count, topK, threshold, latency. |
| Session Memory | Load active view, append events, compact. | Session ID/owner, concurrency bounds. | Custom session store timings, compaction, event counts; model tokens. |
| Message memory | `get/add/clear` messages by ID. | Conversation ownership and store isolation. | Custom memory read/write, window occupancy, backend errors. |

Spring AI observes `db.vector.client.operation` for Vector Store operations. Typical keys include `db.operation.name` and `db.system`; fields like `db.vector.query.top_k` live in traces, **not as default time-series tags**.

Do not take `db.vector.query.top_k` from traces and assume Prometheus has a `top_k` label. To chart requested topK values, record a separate **`DistributionSummary`** tagged by pipeline kind `memory|rag`, never recording queries or document IDs.

**Never log vector query text/responses into telemetry** in production. `spring.ai.vectorstore.observations.log-query-response` defaults to `false`, because responses can contain user data or private documents.

### When Vector Search Is Slow

1. Confirm `db.vector.client.operation` observations are generated and traces are not dropped.
2. Check operation type (query vs. write).
3. Inspect DB backend, indexes, metadata filters, corpus size, and network latency.
4. Check embedding model latency separately if queries require embedding.
5. Check whether results are capped by `topK`/thresholds.
6. Monitor per-tenant/route volume **via application stores**, never converting tenant IDs into high-cardinality metric labels.
7. When zero hits return, **never disable ACLs** just to force results back.

## 13. Streaming: Measuring TTFT, Total Duration, and Terminal State

With `ChatClient.stream().content()`, users care about **time-to-first-token (TTFT)** or, more practically, **time-to-first-content-chunk**. ChatClient/model metrics capture inclusive stream duration; they **cannot tell how quickly the frontend rendered the first character**.

Three milestones to distinguish:

| Milestone | Measured By | Meaning |
| --- | --- | --- |
| `subscribe` / start | Backend | Server starts observing the stream. |
| First `onNext` | Backend Reactor operator | Server sees the first chunk at the measurement point. |
| Client first render | Browser/client telemetry | User can begin seeing content. |

Backend TTFT ≠ network delivery latency ≠ moment the user reads the screen.

### Java: Measuring First Chunk and Terminal Signal Without Logging Content

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import reactor.core.publisher.Flux;

public final class ObservedStreamService {

    private final ChatClient client;
    private final MeterRegistry meters;

    public ObservedStreamService(ChatClient client, MeterRegistry meters) {
        this.client = client;
        this.meters = meters;
    }

    public Flux<String> stream(String ownedConversationId, String question) {
        // Owner and conversation state must be verified by the service beforehand.
        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicBoolean firstChunk = new AtomicBoolean();

            Timer firstChunkTimer = Timer.builder("app.ai.stream.first_chunk")
                    .description("Time from subscription to first text chunk")
                    .register(meters);

            return client.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            MemoryAdvisor.CONVERSATION_ID,
                            ownedConversationId))
                    .stream()
                    .content()
                    .doOnNext(delta -> {
                        if (firstChunk.compareAndSet(false, true)) {
                            firstChunkTimer.record(
                                    System.nanoTime() - started,
                                    TimeUnit.NANOSECONDS);
                        }
                    })
                    .doFinally(signal ->
                            Counter.builder("app.ai.stream.terminated")
                                    .tag("signal", signal.name())
                                    .register(meters)
                                    .increment());
        });
    }
}
```

Assumes `client` has an appropriate memory Advisor configured and `ownedConversationId` was verified **before subscribing**. The `app.ai.stream.first_chunk` Timer and `app.ai.stream.terminated` Counter are **application-defined metrics**, not default Spring AI exports.

Practical notes:

- `Flux.defer` creates fresh state **per subscription**, avoiding singleton `AtomicBoolean` bugs.
- A source can complete without emitting any text chunk; no first-chunk sample is recorded, which does not mean TTFT equals 0.
- `doFinally` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` at that operator position; it **does not** prove the repository committed or the browser received everything.
- A browser may disconnect while upstream runs briefly longer; compare client and server telemetry.
- Subscribing twice to a cold stream can invoke the model twice and write duplicate memory—never dismiss it as just "two metric samples".
- Measure event sizes/counts if helpful, but **never log raw deltas** or `conversationId` as tags.

## 14. Conversation ID, Trace ID, and Request ID: Three Distinct Roles

| ID | Purpose | Where It Belongs |
| --- | --- | --- |
| `conversationId` / `sessionId` | Partitions conversation memory and enforces ownership. | Advisor context and repositories; may appear as high-cardinality trace attribute. |
| `traceId` | Links spans across one system execution path. | Tracing backend and MDC/log correlation. |
| `requestId` / `turnId` | Idempotency, retries, and auditing one business turn. | Backend registry, API responses per policy; safely linkable to traces. |

One request can emit **many** model spans within a single trace; conversely, a multi-day conversation spans **hundreds of distinct traces**.

**Never use `conversationId` as `traceId`, and never use `traceId` to look up history.** Trace IDs change per request; conversation IDs persist across turns. For streaming reconnects or async jobs, causal links may use trace links or explicit correlation metadata rather than sharing one root trace.

Spring Boot + Micrometer Tracing can populate `traceId` and `spanId` in log MDC when a scope is active. Use correlation IDs to trace errors without dumping full prompts/histories into logs. With async Reactor pipelines, verify context propagation and auto-configured HTTP clients so traces are not dropped across threads/schedulers.

## 15. Observing Errors, Timeouts, Retries, and Cancellations

In timer metrics, the `error` tag typically holds the exception type name or `none`. You can compute error rates per Advisor:

```promql
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_count{error!="none"}[5m])
)
/
clamp_min(
  sum by (spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_count[5m])
  ),
  1e-9
)
```

This measures the **technical operation error rate** seen by observations, not the rate at which users experience "bad answers". If the app catches an exception and falls back cleanly, the outer timer may show `error=none` even though an inner step failed. Conversely, one inner Advisor exception can bubble through several nested observations; **never sum Advisor error counts as "failed user requests"**.

Scenarios to monitor explicitly:

| Scenario | Suggested Metric/Trace | Warning |
| --- | --- | --- |
| Chat provider timeout | Model error rate, timeout counts, retry attempts. | A timed-out attempt does not guarantee the provider did not bill tokens. |
| Vector Store timeout | Query latency/errors per backend. | Never fall back to full-corpus search when filters fail. |
| Memory write failure | Custom memory save failure + uncommitted turn state. | UI receiving text does not guarantee memory persisted. |
| Tool failure | `spring.ai.tool` errors, tool operation IDs. | Never blindly retry side effects. |
| Stream cancellation | `app.ai.stream.terminated{signal="cancel"}` or matching enum name. | Subscriber cancel does not always halt all upstream work instantly. |
| Full-pipeline retries | Attempts per `requestId`, model calls per `ChatClient` call ratio. | Can duplicate user/assistant writes and raise cost. |
| Context overflow | Input estimates, provider error class, history size. | Never log full prompts in production to debug. |

**Do not assume `error=none` means the answer is accurate, safe, or persisted.** Observability tracks technical execution; pair it with explicit quality and consistency assertions.

## 16. Controlling Cardinality and Sensitive Data

In LLM applications, prompts, responses, memories, RAG documents, and tool arguments often contain highly private data. Enabling telemetry never justifies copying that data into monitoring backends.

### Spring AI Configuration Flags to Know

| Property | Default | Purpose |
| --- | --- | --- |
| `spring.ai.chat.client.observations.log-prompt` | `false` | Logs prompts at the `ChatClient` layer. |
| `spring.ai.chat.client.observations.log-completion` | `false` | Logs completions at the `ChatClient` layer. |
| `spring.ai.chat.observations.log-prompt` | `false` | Logs prompts at the `ChatModel` layer. |
| `spring.ai.chat.observations.log-completion` | `false` | Logs completions at the `ChatModel` layer. |
| `spring.ai.chat.observations.include-error-logging` | `false` | Adds error logging inside observations. |
| `spring.ai.tools.observations.include-content` | `false` | Emits tool arguments/results as span attributes. |
| `spring.ai.vectorstore.observations.log-query-response` | `false` | Logs vector search result contents. |

If enabling any flag above, assess who can read logs/traces, retention periods, deletion compliance, and redaction. Enable them only in lab environments with synthetic data when payload inspection is genuinely required.

### Tags to Use vs. Avoid

| Purpose | Safe Low-Cardinality Choice | Avoid in Metric Labels |
| --- | --- | --- |
| Categorize model | Managed set of model/provider names. | Raw prompts or model URLs containing tokens. |
| Categorize Advisor | `spring.ai.advisor.name`. | `conversationId`, `userId`, `sessionId`. |
| Categorize backend | `backend=jdbc/redis/vector`. | Connection strings or hosts embedding tenant IDs. |
| Categorize request | `mode=call/stream`, `status=success/error/cancel`. | Paths with UUIDs, raw query strings, document titles. |
| Categorize tools | Tool name from allowlist. | Tool arguments, results, or private entity IDs. |

**Cardinality explosion** spikes Prometheus RAM/disk usage or drives up series-based vendor bills. A tag holding a million user IDs multiplies across every model/Advisor/status combination. Stick to low-cardinality labels, and use an authorized business/trace store to investigate individual requests.

### High-Cardinality Trace Data Needs Its Own Policy

Spring AI may attach `spring.ai.chat.client.conversation.id` to traces. If your organization treats that ID as personal data, restrict trace viewer access, configure exporter/collector redaction/truncation, or control collection. **"It is not a metric label" does not mean it is safe to broadcast everywhere.**

## 17. Session Memory 2.1 Observability Differs from ChatMemory

Session Memory uses `SessionAdvisors`, `SessionService`, and `SessionRepository`:

- `SessionTurnAdvisor` wraps a full `ChatClient` turn, coordinating completion/compaction.
- `SessionMemoryAdvisor` sits inside the tool loop to manage the active view and events.
- `SessionRepository` uses JDBC/supported stores with query patterns and event counts quite different from `ChatMemoryRepository`.
- Compaction shrinks the active view **without deleting the underlying event log**.

When migrating APIs:

| Before — ChatMemory | After — Session Memory 2.1 | What to Measure |
| --- | --- | --- |
| `memory.get(id)` | `sessionService.getActiveMessages(id)` / event reads. | Read latency, messages/events in active view. |
| `memory.add(id, ...)` | `sessionService.appendMessage` and Session Advisor writes. | Write latency, failures, event counts. |
| `MessageWindowChatMemory.maxMessages` | Window/compaction strategies. | Active view size, compaction frequency, estimated tokens saved (if tracked). |
| `ChatMemory.clear(id)` | `sessionService.delete(id)` to delete whole session. | Deletion attempts/successes and cleanup latency. |
| Legacy memory Advisor outside tools | `SessionMemoryAdvisor` inside tool loop. | Model rounds, tool events, event-store latency. |

**Never build Session metrics by counting every tool round as a user turn.** Per Spring AI 2.1 guidance, only one `ChatClient` call should run on a session at a time to avoid event interleaving. Monitor concurrent calls on the same session at the application layer if concurrency poses a risk.

When instrumenting repositories, **never write event log contents into spans**. For tool-call replay errors, tracing event counts, versions, and statuses suffices without dumping entire tool outputs.

## 18. Designing Operations Dashboards and SLOs

A useful dashboard needs more than a single latency chart. It should answer: **is it fast, stable, cost-effective, actually persisting memory, and enforcing proper scope?**

| Panel | Metric Source | Interpretation |
| --- | --- | --- |
| ChatClient throughput (RPS) | `spring_ai_chat_client_seconds_count` | Completed request rate. |
| ChatClient latency p50/p95 | `spring.ai.chat.client` histogram. | Server-side end-to-end `ChatClient` experience. |
| Advisor latency p95 by name | `spring.ai.advisor` histogram. | **Inclusive** duration per Advisor. |
| Model latency p95 | `gen_ai_client_operation_seconds_bucket`. | Model/provider latency. |
| Model/token usage per minute | `gen_ai_client_token_usage_total`. | Cost forecasting and context growth. |
| Tool call count/errors | `spring_ai_tool_seconds_count`. | Invocation rates, errors, tool-loop anomalies. |
| Vector query p95/errors | `db_vector_client_operation_seconds_bucket`. | RAG and semantic memory performance. |
| Memory repository read/write p95 | Custom `app.ai.memory.get/save`. | Storage latency isolated from the model. |
| In-flight calls | `*_active...` depending on registry. | Concurrency, saturation, pool pressure. |
| Streaming first-chunk p95 | Custom `app.ai.stream.first_chunk`. | Backend time to first chunk. |
| Memory persistence failures | Custom counter + audit. | Silent history loss despite UI output. |

### Sample SLOs to Start Discussions

The targets below are **design exercises only**, not Spring AI standards:

- 99% of chat requests technically succeed over the chosen measurement window.
- P95 `ChatClient` latency stays below the team's baseline target (e.g., 6 seconds for a simple task).
- P95 first-content-chunk stays under the product-validated UX threshold.
- Assistant persistence success rate post-model-completion exceeds business targets.
- Zero cross-tenant document retrievals in security tests.
- Input/output/embedding spend remains within approved quotas.

Crucially: **latency SLOs must never be "met" by skipping ownership checks or cutting required audits**. Evaluate trade-offs across quality, token cost, and privacy.

### Which Alerts Are Actionable?

Prioritize actionable alerts:

1. Model 5xx/timeouts rising, or tool failure ratio exceeding baseline.
2. Vector query latency spiking alongside `memory.get` or RAG latency.
3. Long-lived in-flight operations signaling pool exhaustion/backpressure.
4. Token consumption surging while throughput stays flat.
5. Memory save errors rising, indicating UI output drifting out of sync with persistence.
6. Trace exporter/Prometheus scrapes failing too long (loss of observability).
7. Authorization-denied spikes or filter mismatches in audits (without logging plaintext).

Avoid alerting on **a single** slow AI request if the product serves diverse short and long tasks; categorize routes/models/tasks via controlled low-cardinality labels.

## 19. When Metrics and Traces "Disagree"

These situations are frequently misinterpreted:

| Symptom | Possible Explanation | How to Check |
| --- | --- | --- |
| `ChatClient` count=1, `ChatModel` count=3 | One turn triggered 3 model rounds from tools/validation/retries. | Tool spans, model operation names, retry policies. |
| Model timer rises yet spans look missing | Trace sampling, context lost across scheduler, or exporter failures. | Sampling config, Reactor context, exporter/collector. |
| Advisor timer exceeds sum of model timers | Advisor includes history/RAG/tools; spans can overlap/nest. | Inspect a specific trace; measure memory DB separately. |
| Prometheus lacks `_bucket` series | Histograms not enabled for that timer. | Enable percentile histograms and verify scrape output. |
| All requests report 0 tokens | Provider omits usage or wrong series selected. | `ChatResponseMetadata.Usage`, provider support, `total` label. |
| `spring_ai_advisor` missing after deploy | No traffic yet, missing registry, or Advisor not registered. | `/actuator/metrics`, bean wiring, endpoint exposure. |
| Trace fails to nest HTTP span under model stream | Known propagation limit in OpenAI streaming. | Check version/provider, `traceparent`, documented limitations. |
| Low error ratio yet UI reports many errors | Exceptions caught into fallback success or thrown outside `ChatClient`. | HTTP 5xx, business failure counters, client telemetry. |
| `doFinally(CANCEL)` rises yet provider bills stay high | Cancelling locally does not always halt provider execution immediately. | Provider usage, gateway logs, retry behavior. |
| Good vector search p95 yet poor answers | Metric measures latency, not recall/relevance/ACLs. | Retrieval quality evals, citation checks, security tests. |

Another common mistake: grabbing one sampled trace and concluding the entire system had only one error. Trace sampling **drops part of the distribution**; aggregated metrics in the monitoring backend are better suited for rates and latency distributions.

## 20. Hands-On Lab A: Enabling Metrics and Identifying Advisors

**Context:** A Spring AI learning chatbot uses `ChatClient` and `MessageChatMemoryAdvisor` or `SessionAdvisors`. In the lab you may use a fake `ChatModel` to avoid spend; to observe live provider `ChatModel` metrics, configure a compatible backend.

1. Add `spring-boot-starter-actuator` and `micrometer-registry-prometheus`.
2. Expose `health,metrics,prometheus` on localhost/internal network; never expose all Actuator endpoints publicly.
3. Build a `ChatClient` with one memory Advisor and one RAG Advisor configured with safe filters.
4. Send two turns using the same verified `conversationId`/`sessionId`.
5. Call `GET /actuator/metrics` and locate `spring.ai.chat.client` and `spring.ai.advisor`.
6. Open `GET /actuator/prometheus` and find `spring_ai_chat_client_seconds_count` and `spring_ai_advisor_seconds_count`.
7. Match `spring_ai_advisor_name` labels to your Advisors; if absent, verify how Advisors were registered on the client.
8. Inspect `gen_ai_client_operation_seconds_count` and `db_vector_client_operation_seconds_count` separately when model/vector store are instrumented.
9. Measure after sending a RAG request; do not assume vector queries appear without an actual RAG/vector call.
10. Turn off all prompt/content logging flags before touching real user data.

Success means distinguishing **one `ChatClient` call** from **multiple Advisor/model/vector/tool operations** and verifying proper low-cardinality labels.

## 21. Hands-On Lab B: Tracing Memory + RAG + Tools

Simulate two request types:

- **R1:** follow-up in an existing conversation, using memory without needing RAG.
- **R2:** question about project docs, triggering RAG and a tool querying test data.

Procedure:

1. Enable a tracing exporter matching your Spring Boot major version.
2. In the lab, set sampling probability to `1.0` to inspect every request; **never leave 100% sampling on by default in production**.
3. Run R1 and R2; open Zipkin/Jaeger/Tempo or your OTLP backend.
4. Locate traces by HTTP timestamp/trace ID.
5. For R1, inspect Advisor names, model spans, and response duration.
6. For R2, inspect vector query and tool spans; count model calls.
7. Compare `ChatClient` vs. inclusive Advisor durations; never add nested spans together.
8. Verify trace propagation to external services via `traceparent` when HTTP clients are instrumented.
9. Inspect logs carrying trace IDs (sanitized of sensitive data) to confirm error correlation works.
10. Cancel a stream mid-flight and check the terminal signal; confirm you do not mark "PERSISTED" solely from UI chunks.
11. Slow down a fake RAG backend and confirm latency surfaces in `db.vector.client.operation` or custom observations.
12. Save an observation summary containing span names, durations, tool rounds, and error causes—**never saving raw prompts**.

### Lab Results Table

| Request | ChatClient Latency | Model Calls | Vector Ops | Tool Calls | Memory Read/Write | Status |
| --- | --- | ---: | ---: | ---: | --- | --- |
| R1 — Memory | Measure | Count | Count | Count | From safe custom metric/log | PASS/FAIL |
| R2 — RAG + tool | Measure | Count | Count | Count | From safe custom metric/log | PASS/FAIL |
| R3 — Stream cancel | Measure until cancel | Count | Count | Count | Verify via repository readback | CANCEL/ERROR |
| R4 — Retry | Measure per attempt | Count | Count | Count | Verify duplicate writes | PASS/FAIL |

## 22. Hands-On Lab C: Custom Metrics and Zero-Leak Testing

Implement `ObservedMemoryReader` and `ObservedStreamService` as shown:

1. Create a test `SimpleMeterRegistry` or `ObservationRegistry` without needing external exporters.
2. Call `memory.get(id)` on an authorized synthetic conversation and measure `app.ai.memory.get`.
3. Trigger a fake streaming `ChatClient` request emitting two chunks then completing; verify the first-chunk timer records one sample.
4. Emit `onError` on a fake stream; verify `app.ai.stream.terminated` Counter records the error status.
5. Cancel after the first chunk; verify `SignalType.CANCEL` is recorded.
6. Run two concurrent requests with distinct IDs; verify no per-request state leaks into singleton metric helper fields.
7. Inspect Prometheus scrape text and verify **zero occurrences of `conversationId`, email, raw prompts, or auth tokens**.
8. Temporarily test adding `userId` as a lab tag to observe series growth, then remove it completely before production.
9. Simulate a provider omitting usage; confirm token metrics stay flat while the app marks `usage_unknown` in its authorized ledger if needed.
10. If `memory.get` is measured in a service while the Advisor calls a different bean, diagnose why metrics stay silent and move instrumentation to the shared injection point.

**Pass criteria:** operational metrics pinpoint slowness, errors, and cost without becoming a side-channel copying conversation contents.

## 23. Production Checklist: Fast, Observable, and Private

Before serving many users:

- **Exact metric names:** verified against your Spring AI/Spring Boot version and live `/actuator/prometheus` output.
- **Actuator exposure:** restricted to the monitoring backend or operator accounts.
- **Trace exporter:** backend endpoint, sampling, retries/queues, and retention configured.
- **PII protection:** prompt, completion, tool arguments/results, and vector query logging remain disabled unless strictly intended.
- **Low cardinality:** zero conversation/user/document IDs or raw text in metric tags.
- **High-card traces:** access-restricted, sensitive IDs redacted, exporter/collector secured.
- **Memory granularity:** team knows Advisor timers are inclusive and maintains separate repository metrics where needed.
- **RAG isolation:** metrics never substitute for metadata ACL checks; never relax filters to boost retrieval throughput.
- **Tool calls:** distinguish tool executions from user turns; enforce idempotency on write tools.
- **Streaming:** measure first chunk, complete/error/cancel, and persistence separately; never equate `onComplete` with "browser delivered".
- **Cost:** track actual tokens; explicitly flag gaps when providers omit usage.
- **Concurrency:** avoid concurrent `ChatClient` calls on one session when Session Memory requires serialization.
- **Dashboards/SLOs:** explicitly define denominators, windows, exclusions, models/providers, and request types.
- **Regression tests:** validate changes to Advisor order, model/provider, vector backend, and Spring AI versions.
- **Incident response:** trace IDs locate suspicious requests without exposing unauthorized private contents.

## 24. Self-Check Questions

1. How do metrics, spans/traces, logs, and token usage differ?
2. Where is `spring.ai.advisor` emitted, and does it include downstream Advisors?
3. Why should you never sum all Advisor durations to compute `ChatClient` latency?
4. What are the observation names for `ChatModel` and `VectorStore`?
5. Why can a single `ChatClient` call produce multiple model operation spans?
6. Are Spring AI's high-cardinality keys added to default metric labels? Does excluding them from metrics make them non-sensitive?
7. When do you need a custom `app.ai.memory.get` metric in addition to `spring.ai.advisor`?
8. Why doesn't `MessageWindowChatMemory.maxMessages` tell you token usage?
9. In Prometheus, what distinguishes `_seconds_count`, `_seconds_sum`, and `_seconds_bucket`?
10. What must you configure to compute model p95 latency?
11. Why must you never add `gen_ai_token_type=total` to `input` and `output`?
12. When a provider omits usage, should the system record "0 tokens"?
13. How does TTFT measured in `doOnNext` differ from browser time-to-first-render?
14. Why does `doFinally(CANCEL)` not prove the provider stopped executing the model?
15. What distinct scopes do `conversationId`, `requestId`, and `traceId` belong to?
16. Why should `conversationId` never be a low-cardinality metric label?
17. Does a successful RAG query prove tenant permissions were enforced?
18. When OpenAI streaming produces an `okhttp.requests` span not nested under the model span, what cause should you check?
19. After migrating to Session Memory 2.1, which operations need custom metrics?
20. Why can a technically successful request still cause a memory consistency failure?
21. Can latency/token metrics alone detect prompt injection or hallucinations?
22. How does 10% sampling affect investigating a specific request?
23. Why must `SimpleLoggerAdvisor` be configured carefully in environments holding real data?
24. When dashboard token rates jump while RPS stays constant, what three causes should you check first?
25. In a pipeline with a tool loop, how do you distinguish model errors, tool errors, vector backend errors, and memory write errors?

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observation names, low/high cardinality, `ChatClient`/Advisor/`ChatModel`/Tool/`VectorStore`, and sensitive-data logging flags.
- [Spring AI Metrics Reference — 2.1-SNAPSHOT](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): Prometheus time-series names, active timers, token usage, PromQL examples, and histograms; development branch docs—verify against live exporter output.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, ordering, memory, and Advisor observability.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, `ChatResponse`, loggers, and advisor context.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and deprecation status.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor`, `SessionTurnAdvisor`, tool loops, and schedulers.
- [Spring AI 2.1 — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering and query/add operations.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool-calling loops and managing side effects.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, registries, and Prometheus actuator.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure/security of `/actuator/prometheus` and management endpoints.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, OTLP/Zipkin, sampling, MDC, and context propagation.
- [Spring AI — OpenAI Chat Observability](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): HTTP span trace-parenting limitation during streaming.
