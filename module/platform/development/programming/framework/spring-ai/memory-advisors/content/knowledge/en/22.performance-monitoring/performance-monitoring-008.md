# Avoiding conversationId as a High-Cardinality Metric Label

> **Chapter:** Performance and Monitoring  
> **Scope:** Spring AI Memory Advisors — observing performance, errors, cost, and read/write quality across `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `ChatClient`, streaming, and `VectorStore`. This lesson focuses on **metric label/tag cardinality**, specifically why **you must never use `conversationId` as a meter tag** in multi-user systems.

## Learning Objectives

A Spring AI learning assistant may have only a couple dozen operation types: reading history, writing history, calling the model, searching vector memories, streaming, and deleting conversations. Yet that same application can see **hundreds of thousands of distinct `conversationId`s** per day. If each ID enters a Micrometer `Timer` or `Counter` tag, the monitoring system must allocate and track a separate time series for **every tag combination**.

For example, a single call like:

```java
registry.timer(
    "ai.memory.repository.duration",
    "operation", "find",
    "conversationId", conversationId
).record(duration);
```

looks tempting because it answers "which conversation is slow?". At scale, however, it creates **far more time series than necessary**. The fallout includes high RAM consumption, surging storage/remote-write bills, slow queries, and broken dashboards right when the product is under peak load.

After this lesson, you will be able to:

1. Explain *time series*, *label sets*, *cardinality*, and *churn* with Spring AI examples.
2. Separate **low-cardinality** tags like `operation`, `outcome`, and `backend` from **high-cardinality** identifiers like `conversationId`, `turnId`, and `userId`.
3. Design metrics for memory, Advisors, models, streaming, and Vector Stores **without placing user identifiers in labels**.
4. Use traces/logs or access-controlled audit stores to investigate a single conversation without exploding metric series counts.
5. Write a `ChatMemoryRepository` wrapper measuring latency/errors with Micrometer using bounded tags.
6. Set guardrails via `MeterFilter`, test cardinality, and monitor total series counts before and after deployment.
7. Measure p95/p99, throughput, tokens/cost, backpressure, and consistency without trading away privacy or observability stability.

**API context:** examples use Micrometer, Spring Boot Actuator, and Spring AI interfaces including `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. Names and semantics of metrics emitted automatically by Spring AI or providers depend on **version and instrumentation config**; metrics prefixed with `ai.memory.*` here are **custom practice metrics**, not guaranteed Spring AI defaults.

## 1. What Is Cardinality in a Metrics System?

Typically, a metric has:

- **Measurement name**, e.g., `ai.memory.repository.duration`.
- **Meter type**, such as `Counter`, `Timer`, `Gauge`, or `DistributionSummary`.
- **Tag (label) set**, e.g., `operation=find`, `outcome=success`.
- **Time-ordered samples** within that series.

In Prometheus-style systems, each unique combination of **metric name + all label values** defines one time series. Two recordings differing by even a single label value become two separate time series.

```text
ai_memory_repository_duration_seconds_count{
  operation="find",
  outcome="success",
  backend="jdbc"
}

ai_memory_repository_duration_seconds_count{
  operation="find",
  outcome="error",
  backend="jdbc"
}

=> Two distinct series because outcome differs.
```

If you add `conversationId`:

```text
...{operation="find", outcome="success", conversationId="conv-001"}
...{operation="find", outcome="success", conversationId="conv-002"}
...{operation="find", outcome="success", conversationId="conv-003"}
...
...{operation="find", outcome="success", conversationId="conv-500000"}
```

then every new conversation spawns **a new batch of series** even if it only runs one turn.

### 1.1. One High-Cardinality Tag Multiplies Every Other Dimension

A **theoretical upper bound** for a metric family:

```text
series ≲ operationValues
       × outcomeValues
       × backendValues
       × regionValues
       × instanceValues
       × conversationIdValues
       × series-per-combination (if histograms enabled)
```

Suppose a `Timer` has:

| Dimension | Illustrative Value Count |
| --- | ---: |
| Operation | 4 |
| Outcome | 3 |
| Backend | 2 |
| Region | 2 |
| Instance/pod | 5 |
| **Distinct Conversation IDs in observation window** | **25,000** |

**Without conversation ID**, the combination ceiling is:

```text
4 × 3 × 2 × 2 × 5 = 240 combinations
```

If each combination emits a histogram with **12 buckets + `_sum` + `_count` = 14 series**, the estimate is:

```text
240 × 14 = 3,360 time series
```

Once you attach **25,000** conversation IDs:

```text
240 × 25,000 × 14 = 84,000,000 time series
```

This is a worst-case illustration to show **combinatorial explosion**, **not a literal real-world forecast**: not every conversation hits every operation/outcome on every instance, bucket counts depend on Micrometer/Prometheus, and scrape labels can add more dimensions. Even a fraction of that figure can blow through monitoring budgets.

### 1.2. Do Not Forget Churn

**Active cardinality** and **series churn** are distinct:

- *Active cardinality:* number of series alive/tracked at a given moment.
- *Churn:* rate at which new label sets appear and vanish, e.g., thousands of short-lived IDs daily.

A system handling 50,000 short conversations a day forces in-process registries, scrapers, and storage backends to continuously ingest brand-new series even if only a few thousand users are active concurrently.

Shortening Prometheus retention drops older samples, yet **cannot fix a label design that continuously spawns new series**.

## 2. Why Is `conversationId` an Especially Dangerous Label?

`conversationId` is the key `ChatMemory` uses to select history. It must stay **stable within one conversation** and **distinct across independent conversations**; therefore its value count grows directly with product adoption.

### 2.1. A Familiar Spring AI Scenario

```mermaid
flowchart TD
    U["User sends request with conversationId"] --> A["ChatClient + Memory Advisor"]
    A --> R["ChatMemoryRepository.findByConversationId(id)"]
    R --> M["Meter: ai.memory.repository.duration"]
    M --> Q{"Attach conversationId as tag?"}
    Q -->|Yes| E["Each ID × operation × outcome × pod spawns many series"]
    Q -->|No| S["Aggregate by operation, outcome, backend"]
    E --> P[("TSDB: cardinality/churn and cost spike")]
    S --> P2[("TSDB: bounded series, stable queries/alerts")]
```

A `MessageWindowChatMemory` capped at 10 or 20 messages does not cap **how many conversations** pass through the system. Lowering `maxMessages` helps control context/tokens and part of memory storage, **not tag cardinality for conversation IDs**.

### 2.2. Identifiers That Must Never Become Metric Labels

| Proposed Metric Tag | Why It Is Risky | Alternative |
| --- | --- | --- |
| `conversationId` | New value per conversation | Aggregate by operation/outcome; investigate individually via traces |
| `turnId` | New value per turn | Counters/timers by mode and outcome; correlate in logs/traces |
| `userId` or email | Unbounded values, personal data | Group by approved plan/tier; ACL-protected audit store |
| `sessionId` | Grows continuously across logins/logouts | Gauge of active sessions; never put ID in tags |
| `requestId`, `traceId` | Nearly unique per request | Keep IDs in tracing/logging, never metrics |
| `toolCallId` | Different on every tool invocation | Tag tool category from a bounded list |
| `documentId` or vector row ID | Numerous records; may leak source info | Tag query/index kind from a bounded list |
| Prompt/user text | Practically infinite, contains PII/secrets | Measure length/tokens and categorized errors only |
| Raw URL with path IDs | Every dynamic URL becomes a series | Use route templates, e.g., `/conversations/{id}/messages` |
| Exception message | Varies by input/host/ID and may leak data | Use bounded error groups, e.g., `timeout`/`db_unavailable` |

**Hashing IDs does not solve cardinality.** `hash(conversationId)` still produces roughly one distinct value per conversation, merely changing its representation. Truncating hashes to a few characters causes collisions and still carries privacy risks; never use hashing as a "fix" for label design.

## 3. Consequences of High-Cardinality Tags

| Consequence | Symptom | Common Mistake |
| --- | --- | --- |
| Too many meters in JVM | Rising heap, GC pauses, slow meter registration | Assuming fast meter creation in small tests scales to production |
| Huge scrape payloads | Slow Prometheus scrapes, timeouts, or sample limit rejections | Increasing scrape timeout without fixing labels |
| Bloated TSDB index/head | High RAM/CPU and disk usage | Only shortening historical retention |
| Overloaded remote write | Growing queues, slow writes, surging SaaS bills | Raising quotas indefinitely |
| Slow queries/dashboards | Grafana query timeouts, unreliable alerts | Adding even more `group by (conversationId)` panels |
| Heavy churn | Constant new series, unstable caches/indexes | Checking only active conversation counts |
| Identity leakage | IDs/PII exposed in labels and metrics endpoints | Assuming metrics endpoints are seen only by admins |
| Harder incident triage | Metrics backend chokes right when the app chokes | Adding even more IDs "for extra detail" |

**Observability has its own cost and capacity limits.** Attaching labels for every entity turns your monitoring stack into a failure-inducing dependency instead of a diagnostic tool.

## 4. Label Selection Rules: A Bounded Vocabulary

Instead of asking "what do I want to filter my dashboard by?", ask:

1. Does the value come from a **controlled enum/config**?
2. How many values exist today and a year from now?
3. Can values be **user-controlled** or generated infinitely?
4. Is this label required for system-wide alerting or SLO evaluation?
5. Multiplying with existing labels, how many series does it create?
6. Could the label expose personal data or business secrets?

### 4.1. Example Controlled Tag Set

| Proposed Tag | Pre-Approved Values | Meaning |
| --- | --- | --- |
| `operation` | `find`, `save`, `delete`, `list` | Repository operation type |
| `outcome` | `success`, `error` | Success/failure |
| `backend` | `jdbc`, `redis`, `mongo` | Configured adapter type |
| `memory_kind` | `message_window`, `vector`, `none` | Memory mechanism |
| `mode` | `call`, `stream` | `ChatClient` invocation mode |
| `stage` | `read_memory`, `model`, `write_memory` | Pipeline stage measured |
| `error_kind` | `timeout`, `auth`, `unavailable`, `other` | Error classification |
| `tenant_tier` | `free`, `team`, `enterprise` | Approved product tier |
| `result` | `complete`, `cancel`, `error` | Stream termination outcome |

These values are **illustrative catalogs**; the application must actively enforce bounds and review changes. Writing `backend=custom-store-{user-supplied-name}` or `error_kind=exception.getMessage()` turns an apparently safe tag into a high-cardinality hazard.

### 4.2. "tenantId Has Fewer Values Than conversationId" Can Still Be Too Many

A small B2B app with 20 tenants may notice little pressure from a `tenantId` tag. Yet scaling to tens of thousands of tenants makes it high-cardinality and risks leaking customer identities.

**Prefer `tenant_tier` or bounded configuration groups.** When per-tenant billing/SLOs are genuinely required, use an access-controlled business statistics pipeline aggregating at the source or in a dedicated analytics store—never put every tenant as a label on **every** system `Counter`/`Timer`.

### 4.3. Model Names, Versions, and Error Classes Also Need Allowlists

Attributes that look "low-cardinality" can still grow without bound:

- Dynamically generated model names embedding request IDs or unique per-build hashes.
- Exception names carrying details or dynamic proxy classes.
- Endpoint names taken from raw URIs instead of route templates.
- HTTP status strings constructed arbitrarily instead of standard status groups.

An explicit allowlist or normalization step is a design necessity, not merely a Prometheus relabel rule.

## 5. Metrics, Tracing, Logs, and Audit Serve Different Roles

This boundary matters most when you need to investigate a specific `conversationId`.

| Observability System | Question It Answers Best | Granularity to Store | Cardinality |
| --- | --- | --- | --- |
| **Metrics** | Service-wide error rates, p95 latency, throughput, active streams | Aggregated counts/timings over small categories | **Low, bounded** |
| **Distributed traces** | Did this turn stall in memory, RAG, or model? | Spans per request/turn; correlation IDs if permitted | Potentially high; requires sampling/retention and data limits |
| **Structured logs** | What error happened during this specific execution? | Events and correlation fields with access control | Potentially high; requires quotas, masking, and retention |
| **Audit/analytics store** | What did a specific user/tenant/conversation do? | Business records with clear IDs, ACLs, and retention | Queryable data, never metric labels |

```mermaid
flowchart TD
    Q["Need system observability"] --> A{"Want an overview or one conversation?"}
    A -->|"Overview/SLO"| M["Metrics: operation, outcome, mode, backend"]
    A -->|"One specific request"| T["Trace via traceId, spanId"]
    A -->|"Events/errors"| L["Controlled structured logs"]
    A -->|"Business history by conversationId"| H["ACL-protected audit/analytics store"]
    T --> CORR["Protected correlation by traceId / turnId"]
    L --> CORR
    H --> CORR
```

**Do not dump `conversationId` unconditionally into traces/logs either.** Traces and logs carry costs, data sensitivity, and access-control obligations. When linking to a conversation is needed, prefer non-PII reference tokens, collect only per policy, and enforce masking/sampling, ACLs, and retention.

### 5.1. Correlation IDs Are Not Metric Labels

`traceId` and `turnId` connect logs and traces during triage, yet every request generates fresh IDs. A clean separation looks like:

```text
Metric:
  ai.memory.repository.duration{
    operation="find",
    outcome="error",
    backend="jdbc"
  }

Authorized trace/log:
  traceId = <request-generated id>
  turnRef = <policy-governed internal reference>
  event = "memory_read_failed"
  errorKind = "timeout"
```

Dashboards use metrics to surface rising errors; responders pull a sampled trace or matching request log to dig deeper instead of forcing the metrics store to act as a per-conversation lookup database.

## 6. Micrometer: Anti-Pattern and Fixing It at the Source

### 6.1. Anti-Pattern: Putting `conversationId` in a Timer Tag

```java
// DO NOT USE in multi-conversation systems:
Timer timer = registry.timer(
    "ai.memory.repository.duration",
    "operation", "find",
    "conversationId", conversationId
);

timer.record(() -> repository.findByConversationId(conversationId));
```

Every new ID creates another meter variant with the same name. With five operations and tens of thousands of IDs, meter registration grows continuously.

### 6.2. Right Pattern: Measuring by Operation and Outcome

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    repository.findByConversationId(conversationId);
} catch (RuntimeException failure) {
    outcome = "error";
    throw failure;
} finally {
    sample.stop(registry.timer(
        "ai.memory.repository.duration",
        "operation", "find",
        "outcome", outcome,
        "backend", "jdbc"
    ));
}
```

Result: distinct IDs feed into **the same `Timer`** whenever the remaining tags match. The data suffices for mean latency, p95/p99 (with histograms enabled), total call counts, and error rates per operation.

**Never embed text/conversation IDs into the meter name either**, such as `"ai.memory." + conversationId + ".duration"`. Putting IDs in metric names causes virtually the same time-series explosion as putting them in labels.

## 7. Java Example: Fixed-Cardinality `ChatMemoryRepository` Wrapper

Rather than editing every memory call site, wrap a `ChatMemoryRepository` implementation with a metrics decorator. This example covers the **four repository methods**, without directly timing models or streaming.

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class MeteredChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String backendTag;

    public MeteredChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String backendTag) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
        // Must be a config value from the allowlist;
        // never accept arbitrary values from requests/users/tenants.
        this.backendTag = requireKnownBackend(backendTag);
    }

    @Override
    public List<String> findConversationIds() {
        return timed("list", delegate::findConversationIds);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        return timed("find",
            () -> delegate.findByConversationId(conversationId));
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        timed("save", () -> {
            delegate.saveAll(conversationId, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        timed("delete", () -> {
            delegate.deleteByConversationId(conversationId);
            return null;
        });
    }

    private <T> T timed(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        } catch (RuntimeException failure) {
            outcome = "error";
            throw failure;
        } finally {
            sample.stop(registry.timer(
                "ai.memory.repository.duration",
                "operation", operation,
                "outcome", outcome,
                "backend", backendTag
            ));
        }
    }

    private static String requireKnownBackend(String backend) {
        if (!List.of("jdbc", "redis", "mongo", "other")
                .contains(backend)) {
            throw new IllegalArgumentException(
                "Backend metric tag is not in the allowlist");
        }
        return backend;
    }
}
```

**Notes:**

- `conversationId` is passed solely as a **data lookup argument**, never placed in any tag.
- `operation` takes only four hardcoded strings, never user input.
- `backend` passes a fixed allowlist, never identifying instances or customers.
- `Timer.Sample` records latency for both success and error paths. Repository exceptions are preserved, never silently swallowed into "empty history".
- Since this wraps a synchronous interface, measured duration covers **method return/throw time**, excluding async work continuing outside the method.
- If a serious non-`RuntimeException` `Error` occurs, `finally` still stops the sample, though `outcome` may stay `success`. In production, classify errors/cancellations according to policy rather than treating this sample as covering all JVM failures.

### 7.1. Registering the Wrapper and Avoiding Double Wrapping

An illustrative setup:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository rawRepository = createJdbcRepository();
ChatMemoryRepository meteredRepository =
    new MeteredChatMemoryRepository(
        rawRepository, meterRegistry, "jdbc");

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(meteredRepository)
    .maxMessages(12)
    .build();
```

`createJdbcRepository()` here is a **hypothetical helper** provided by the application, not a standard Spring AI factory. In real Spring Boot apps, wire beans cleanly so the right repository is injected without dependency cycles or ambiguous duplicate beans.

If both a custom wrapper and automatic instrumentation time the same method, you risk **double counting** or emitting duplicate metrics with overlapping meaning. Inventory metric sources and name scopes clearly before adding wrappers.

### 7.2. Distinguishing Message Counts from Conversation Counts

You can track message counts returned per `find` via `DistributionSummary`:

```java
List<Message> history = repository.findByConversationId(id);

DistributionSummary.builder("ai.memory.history.message_count")
    .description("Number of messages read per history fetch")
    .tag("memory_kind", "message_window")
    .register(registry)
    .record(history.size());
```

This measures the **distribution of history sizes** without needing an ID tag. In production, register the summary once at initialization to avoid repeated builder lookups on hot paths. Message count is **not equivalent to token count**; measure tokens using a model-appropriate tokenizer or provider usage.

## 8. Streaming Metrics Without `conversationId`

Streaming holds many requests open over longer durations. Useful measurements include:

- Number of active streams **per instance** or cluster-wide (when summed properly).
- Latency from request start to first content chunk.
- Total stream duration, broken down by `complete/error/cancel`.
- Chunk/token rates across bounded model/mode groups.
- Streams rejected by admission control.
- Timeouts, memory read/write failures, provider 429s, and cancelled subscriptions.

You do not need a separate `Gauge` per `conversationId`. A single `Gauge` for **total active streams** is far more actionable and adds zero per-user series.

### 8.1. Java Pattern: Measuring Stream Lifecycle

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.publisher.Flux;

final class ChatStreamMetrics {
    private final MeterRegistry registry;
    private final AtomicInteger active = new AtomicInteger();

    ChatStreamMetrics(MeterRegistry registry) {
        this.registry = registry;
        Gauge.builder("ai.chat.stream.active", active, AtomicInteger::get)
            .description("Active stream subscriptions on this instance")
            .register(registry);
    }

    Flux<String> instrument(Flux<String> source) {
        return Flux.defer(() -> {
            long start = System.nanoTime();
            AtomicBoolean counted = new AtomicBoolean();
            AtomicBoolean firstContent = new AtomicBoolean();

            return source
                .doOnSubscribe(s -> {
                    active.incrementAndGet();
                    counted.set(true);
                })
                .doOnNext(chunk -> {
                    if (!chunk.isEmpty()
                            && firstContent.compareAndSet(false, true)) {
                        registry.timer("ai.chat.stream.first_content")
                            .record(Duration.ofNanos(
                                System.nanoTime() - start));
                    }
                })
                .doFinally(signal -> {
                    if (counted.get()) {
                        active.decrementAndGet();
                    }
                    registry.timer(
                        "ai.chat.stream.duration",
                        "signal", signal.name().toLowerCase()
                    ).record(Duration.ofNanos(
                        System.nanoTime() - start));
                });
        });
    }
}
```

`Flux.defer(...)` isolates state per subscription. `doFinally` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL` to record total duration and decrement the active gauge.

**Example limitations:**

1. `signal` comes from Reactor's bounded enum; you can normalize it to `complete/error/cancel/other` per your metric contract.
2. `first_content` measures the first content chunk **observed in this `Flux`**, which may not match "first token generated by provider" due to upstream ACL/memory work prior to stream creation.
3. If a stream cancels before emitting any chunk, the first-content timer records no sample; add a separate metric for zero-chunk rate.
4. If an error fires before `onSubscribe`, test cleanup and metrics explicitly; do not treat this example as guaranteeing every failure mode is handled.
5. `active` is measured **per instance** and must be summed across instances for cluster totals. Never allocate a new `AtomicInteger` per request for the same `Gauge` name.
6. Never call `subscribe()` manually just to "collect metrics": leave subscription under WebFlux or the caller.

### 8.2. Stream Count Is Not Thread Count

A WebFlux service can handle many streaming connections on a few event-loop threads if I/O is non-blocking. Conversely, JDBC reads in a Memory Advisor can block unsuitable threads if scheduling is misconfigured.

Metrics to combine:

| Metric | What It Shows |
| --- | --- |
| `activeStreams` | Currently open subscriptions |
| `admissionRejected` | Capacity protection rejecting load before calling providers |
| `repository.duration` | Memory read/write latency |
| Time-to-first-content | Wait before UI displays content |
| Connection pool pending | Whether the database is short on connections |
| Provider 429/timeouts | Model provider rate limits or outages |
| In-flight by **tenant tier group** | Resource distribution across approved service tiers |

Never use per-ID tags to measure per-conversation concurrency. If policy allows **only one stream per conversation**, a keyed gate tracks state internally, while metrics simply count rejections with `reason=conversation_busy`.

## 9. Observing VectorStore and Semantic Memory

`VectorStoreChatMemoryAdvisor` searches semantically and can filter by `conversationId`. To monitor performance, track:

| Illustrative Metric | Appropriate Tags | What to Avoid |
| --- | --- | --- |
| `ai.vector.search.duration` | `store=pgvector/redis/other`, `outcome` | `conversationId` or raw query text |
| `ai.vector.search.results` | `memory_kind=semantic` | `documentId` per result |
| `ai.vector.embedding.duration` | Allowlisted `model_group` | Payloads, user IDs |
| `ai.vector.filter.failures` | `error_kind=unsupported/invalid/other` | Metadata filter expressions containing raw IDs |
| `ai.vector.documents.write_count` | `operation=upsert/delete` | Document IDs or raw source URLs |

**Important:** `filter.failures` does not replace authorization testing. A backend might return results while silently ignoring a filter without throwing an exception. Write integration tests asserting per-document metadata, especially across two distinct conversations with nearly identical text.

When a request is rejected by owner ACLs, increment a `Counter` with `reason=forbidden` using bounded tags, **never placing the targeted `conversationId` in the metric**. Specifics belong in an access-controlled security audit event.

## 10. Observations and Traces: High Cardinality Is Not "Free"

Micrometer `Observation` distinguishes *low-cardinality key values* from *high-cardinality key values* for metrics vs. tracing handlers. The common convention is:

- Low-cardinality keys become metric tags when an `Observation` passes through meter handlers.
- High-cardinality keys may appear in tracing/span contexts depending on handlers/config, **never in metric tags**.

Example **containing zero personal identifiers**:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

String result = Observation
    .createNotStarted("ai.chat.turn", observationRegistry)
    .lowCardinalityKeyValue("mode", "call")
    .lowCardinalityKeyValue("memory_kind", "message_window")
    .observe(() -> chatService.handleAuthorizedTurn());
```

`observationRegistry` and `chatService` here are existing application components. This shows **low-cardinality metric dimensions**, without assuming the framework automatically sanitizes attributes recorded by other instrumentations.

### 10.1. When You Need to Link to a Specific Conversation

A tracing system can record an **internal reference token** as a span attribute if policy permits, paired with appropriate sampling and retention:

```text
Span:
  name = "ai.chat.turn"
  attributes:
    mode = "stream"
    memory.kind = "message_window"
    conversation.ref = "<opaque reference; restricted access>"

Metrics:
  name = "ai.chat.turn"
  labels:
    mode = "stream"
    memory_kind = "message_window"
  // NO conversation.ref
```

Traces containing correlation IDs can still be queried or exported; never record raw conversation IDs, emails, prompts, or tool payloads just because they sit in a "high-cardinality trace attribute". Use an ACL-protected audit store for exact business lookups rather than abusing traces as an unbounded archive.

**Traces carry their own costs and cardinality limits too.** Sampling, span limits, attribute limits, storage retention, and access controls must all be configured intentionally.

## 11. Guardrail: Blocking High-Cardinality Tags with MeterFilter

**Fixing the code that creates meters remains the primary fix.** Still, a defensive guardrail prevents accidental export of ID-tagged metrics.

Example Micrometer `MeterFilter` bean rejecting meters with forbidden tag keys:

```java
import java.util.Locale;
import java.util.Set;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.config.MeterFilterReply;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricCardinalityPolicy {
    private static final Set<String> FORBIDDEN = Set.of(
        "conversationid", "conversation_id", "conversation.id",
        "userid", "user_id", "user.id",
        "turnid", "turn_id", "turn.id",
        "sessionid", "session_id", "session.id",
        "requestid", "request_id", "request.id",
        "traceid", "trace_id", "trace.id"
    );

    @Bean
    MeterFilter denyUnboundedIdentityTags() {
        return new MeterFilter() {
            @Override
            public MeterFilterReply accept(Meter.Id id) {
                boolean forbidden = id.getTags().stream()
                    .map(tag -> tag.getKey()
                        .toLowerCase(Locale.ROOT))
                    .anyMatch(FORBIDDEN::contains);

                return forbidden
                    ? MeterFilterReply.DENY
                    : MeterFilterReply.NEUTRAL;
            }
        };
    }
}
```

**Filter limitations:**

1. It blocks only **known tag names**, missing variants like `conv` or IDs smuggled into other tags or meter names.
2. Denied meters **vanish** from dashboards; alert and fix the registration source rather than silently treating missing metrics as "zero errors".
3. It does not replace instrumentation-level tag allowlists and value bounds.
4. It does not replace collector/TSDB cardinality caps, sampling, or PII policies.
5. Verify the filter attaches to the actual registry/bean used by your exporter; setups with multiple `MeterRegistry` beans can behave differently.

### 11.1. Capping Distinct Values of a Tag

Micrometer also provides `MeterFilter` mechanisms to cap tag values, such as `maximumAllowableTags(...)` in supported versions. This works well as a **circuit breaker** on a monitored metric family and tag—for instance, if `model_group` unexpectedly expands beyond its catalog.

However, "allow the first 100 conversation IDs and drop the rest" is **not** good observability design: metrics become biased, hard to interpret, and blind to live traffic. Always **strip IDs from labels at the source**.

### 11.2. Guardrails at the Collector/Exporter

Depending on your stack, add:

- Per-scrape or per-tenant series/sample limits.
- Allowlists for critical metric families.
- Dropping/relabeling dangerous tags before remote write (when guaranteed not to collide/miscount series).
- Alerts when scrape size, new series rate, rejected samples, or remote-write backlogs spike unexpectedly.

**Caution:** stripping a high-cardinality label **after** the app emitted multiple otherwise-identical series can cause label-set collisions in the collector. Understand relabeling/aggregation semantics and fix instrumentation so it emits **one proper aggregated meter from the start**.

## 12. Budgeting Cardinality Before Deployment

A simple budget table for design reviews:

| Metric Family | Planned Tag Set | Estimated Ceiling | Approving Owner |
| --- | --- | ---: | --- |
| `ai.memory.repository.duration` | operation(4) × outcome(2) × backend(3) | 24 / instance | Backend team |
| `ai.chat.stream.duration` | signal(4) × mode(2) | 8 / instance | API team |
| `ai.vector.search.duration` | store(3) × outcome(2) | 6 / instance | AI platform team |
| `ai.model.calls` | model_group(4) × outcome(3) | 12 / instance | AI platform team |
| `ai.chat.stream.active` | No custom tags | 1 / instance | API team |

Numbers are **illustrative**, before adding `job`, `instance`, cluster labels, or Timer/histogram series. When publishing histograms, multiply by **bucket count + `_sum` + `_count`** per combination.

### 12.1. Layered Budgets

Set ceilings across three layers:

1. **In code:** per-meter tag catalogs, asserting zero arbitrary IDs.
2. **In registry/exporter:** metric allowlists, meter filters, scrape time/cost limits.
3. **In TSDB:** active series and churn projections, ingestion quotas, retention, and remote-write budgets.

A global series cap still helps contain incidents, yet hitting a cap and dropping metrics blinds operations. Catching new cardinality in tests/CI before reaching production is far better.

## 13. Prometheus/PromQL: Investigating with Low-Cardinality Dimensions

The queries below assume `ai.memory.repository.duration` exports to Prometheus as `ai_memory_repository_duration_seconds_count`, `_sum`, and—**if histograms are enabled**—`_bucket`. Exact exported names depend on registry naming conventions and configuration; always verify against your live metrics endpoint.

### 13.1. Repository Call Rate by Operation

```promql
sum by (operation, outcome) (
  rate(ai_memory_repository_duration_seconds_count[5m])
)
```

Returns operations/second grouped by operation and outcome. No conversation ID is needed to tell whether `find`, `save`, or `delete` is failing more frequently.

### 13.2. Mean Latency

```promql
sum(rate(ai_memory_repository_duration_seconds_sum[5m]))
/
sum(rate(ai_memory_repository_duration_seconds_count[5m]))
```

This is **mean latency**, not p95. Watch out for divide-by-zero when traffic is zero; dashboards/alerts should handle empty intervals cleanly.

### 13.3. P95 When Histograms Are Configured

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(ai_memory_repository_duration_seconds_bucket[5m])
  )
)
```

This estimates p95 **per operation** from histogram buckets. It works only if histograms are actually exported; a Timer emitting only count and sum cannot compute cluster-wide p95 with this formula.

In Spring Boot/Micrometer, enable histograms selectively for **timers tied to actual SLOs**:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        ai.memory.repository.duration: true
```

Verify exact property and naming syntax against your Spring Boot version. Enabling histograms on **every** timer with many labels multiplies series counts rapidly—making the section 12 budget essential.

### 13.4. Inspecting Current Series Counts

Exploratory queries:

```promql
count({__name__=~"ai_memory_.*"})
```

```promql
topk(
  10,
  count by (__name__) (
    {__name__=~"ai_.*"}
  )
)
```

These help estimate series counts in Prometheus, though they do not replace TSDB-native metrics on active series, churn, and remote-write ingestion. Avoid running broad regex queries continuously across massive clusters.

### 13.5. Never Depend on `group by (conversationId)`

```promql
# Avoid metric designs forcing queries like this:
sum by (conversationId) (
  rate(ai_memory_repository_duration_seconds_count[5m])
)
```

Beyond slow query costs, **the root problem already happened when `conversationId` was registered and exported**. Removing `group by` from a dashboard never deletes existing series.

## 14. Measuring Cost and Tokens Without Turning Every Turn into a Series

Key AI measurements are easy to misdesign:

| Metric | Suggested Meter Type | Safer Tags |
| --- | --- | --- |
| Model call count | Counter | `mode`, `model_group`, `outcome` |
| Input/output tokens | DistributionSummary or Counter per token type | `model_group`, `token_type` |
| Estimated total cost | Counter/financial aggregator | `model_group`, `environment` |
| Time-to-first-content | Timer | `mode`, `provider_group` |
| Vector search latency | Timer | `store`, `outcome` |
| RAG chunk count | DistributionSummary | `memory_kind`, `retrieval_mode` |
| History length | DistributionSummary | `memory_kind` |
| Retry count | Counter | `retry_reason`, `stage` |
| Tool call count | Counter | `tool_category`, `outcome` |
| Idempotency conflict handling | Counter | `reason` |

**Note:** because model prices change and contracts vary, "estimated cost" is a projection; authoritative billing requires dedicated usage and reconciliation pipelines. Never attach `turnId` to a Counter to generate invoices. When **per-customer** cost is needed, compute it in an ACL-protected business service or usage ledger queryable by tenant; keep aggregated metrics for SLOs and capacity.

### 14.1. Are Tool Names Always Low-Cardinality?

In an app with 8 hardcoded tools, a `tool_name` tag is manageable. If tenants register thousands of custom tools with arbitrary names, `tool_name` becomes high-cardinality. In that case, use a fixed `tool_category` and keep exact tool names inside an authorized event query store.

### 14.2. Token Counting Also Has Inaccuracy

`MessageWindowChatMemory` message counts do not equal token counts; vector memory can inject many long passages into a prompt. Token metrics should come from provider/model usage or an appropriate tokenizer, distinguishing input, output, prompt additions, and tool/media charges when billed.

Never put verbatim prompts or retrieved documents into metrics. Measuring lengths, counts, and durations evaluates cost without storing sensitive content.

## 15. Monitoring Consistency and Data Safety

In Spring AI Memory Advisors, performance is only half the picture. Systems must also detect:

- Duplicate user/assistant writes after retries.
- Concurrent turns on the same `conversationId` causing lost updates.
- Cancelled streams mistakenly marked as complete history.
- Deleted conversations overwritten by stale in-flight requests.
- Vector memory retrieving another tenant's documents due to faulty filters/ACLs.
- Repository decode/timeout errors silently treated as empty memory.

Track these via **violation-type Counters** while logging details to controlled audit logs/traces:

| Illustrative Counter | Bounded Tags | Data Kept Elsewhere |
| --- | --- | --- |
| `ai.memory.consistency.violations` | `kind=duplicate/lost_update/other` | Turn ID, snapshot evidence in audit |
| `ai.memory.write.rejected` | `reason=deleting/conflict/unauthorized` | Affected conversation/owner in authorized store |
| `ai.chat.turn.retries` | `stage=ingress/model/tool` | Correlation and source request |
| `ai.vector.filter.validation_failure` | `reason=wrong_scope/no_filter` | Synthetic document metadata/test fixture |
| `ai.chat.stream.terminated` | `result=complete/cancel/error` | Per-turn state in ledger |

**Never use metrics as sole proof** that sensitive data is gone: validate and reconcile directly against repositories, Vector Stores, media, caches, and backups per policy. Counters show only what the system **detected**, not a guarantee every bug was caught.

### 15.1. Should Security Errors Attach `conversationId` for Fast Triage?

No. Adding per-conversation labels to security errors still creates cardinality explosions and exposes targeted IDs. Emit an aggregate `reason=unauthorized` metric for alerting; place specifics inside a **security audit event** with ACLs, tenant scoping, masking, and appropriate retention.

An attacker can flood arbitrary fake conversation IDs. If every ID becomes a label, untrusted input can overload your monitoring stack—a **cardinality attack**.

## 16. Automated Testing: 10,000 Conversations with Constant Meter Count

Testing across **many unique IDs**—not just repeating one conversation—is essential.

### 16.1. JUnit with SimpleMeterRegistry

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;

class MemoryMetricCardinalityTest {

    @Test
    void distinctConversationsMustNotCreateMoreMeterIds() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            ChatMemoryRepository delegate =
                new InMemoryChatMemoryRepository();
            ChatMemoryRepository observed =
                new MeteredChatMemoryRepository(delegate, registry, "jdbc");

            for (int i = 0; i < 10_000; i++) {
                observed.findByConversationId("conv-" + i);
            }

            long matching = registry.getMeters().stream()
                .filter(meter -> meter.getId().getName()
                    .equals("ai.memory.repository.duration"))
                .count();

            assertThat(matching).isEqualTo(1);
            assertThat(registry.getMeters().stream()
                .flatMap(meter -> meter.getId().getTags().stream())
                .noneMatch(tag -> tag.getKey()
                    .equalsIgnoreCase("conversationId")))
                .isTrue();
        }
    }
}
```

This snippet assumes Micrometer, JUnit 5, AssertJ, and an in-memory repository matching your Spring AI version. Package names or test repository constructors may vary across versions. **In-memory tests verify instrumentation cardinality only**, not durability or backend concurrency.

**Expectation:** 10,000 distinct IDs all fold into **one `Meter.Id`** because `operation`, `outcome`, and `backend` stay constant. Adding `find`/`save`/`delete` and `success`/`error` grows `Meter.Id` count solely by your **bounded catalog**, never by ID count.

### 16.2. Testing Error Cases and Forbidden-Tag Filters

Add tests covering:

1. Delegate throws a test exception; wrapper records `outcome=error` without turning the exception message into a label.
2. Deliberately registering a metric with `conversationId`; `MeterFilter` rejects it.
3. `user_id`, `requestId`, and `session_id` tags are likewise blocked by policy.
4. Passing an arbitrary `backendTag` like `"jdbc-user-42"` is rejected by the allowlist.
5. Reading 10,000 IDs does not grow memory meter counts linearly.
6. With multiple `MeterRegistry` beans, the filter attaches to the actual exported registry.

Never assert against total global meter counts if the framework creates background meters; filter for your specific **metric family** and assert its actual tag set.

### 16.3. Testing from a Real Request Path

After unit tests, wire a `ChatClient` with `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and the repository wrapper. Create `N` distinct conversations and send two turns each using a fake model to avoid API spend:

- Verify history stays isolated per conversation with zero cross-talk.
- Verify meter counts do not scale with `N`.
- Verify Timer counts increment per **repository operation**, not per conversation.
- Test a timed-out/errored request: outcome is categorized without logging raw user text.
- If streaming, verify the active `Gauge` returns to 0 after complete/error/cancel.

Both goals must hold simultaneously: **memory remains accurate per ID**, while **metrics aggregate strictly across bounded operation dimensions**.

## 17. Production Cardinality Incident Runbook

### 17.1. Warning Signs

Related indicators:

- Active series or new series rate spikes right after a deployment.
- Scrape payload size or duration jumps; some targets drop metrics.
- Remote-write backlogs grow and storage bills climb.
- P95/SLO dashboard queries time out.
- App heap or Micrometer registry grows alongside new users/conversations.
- An endpoint accepting arbitrary input IDs spawns unexpected new meters.

### 17.2. Safe Triage Order

1. Check **new metric families** and tag schema changes since the last release.
2. Compare unique tag value counts in staging/production where tooling permits, without exporting sensitive payloads.
3. Identify which tag scales with input: `conversationId`, `userId`, raw URI, exception message…
4. Find the **meter registration site** in code or auto-instrumentation; verify no high-cardinality field is turning into a tag.
5. Apply **controlled** exporter/TSDB mitigations if urgent while fixing source instrumentation.
6. Ship the fix with cardinality tests and verify new-series charts and scrape latency stabilize.
7. Update dashboards/alerts if any series were dropped or tag names changed.

### 17.3. Why "Removing the Tag in Grafana" Does Not Fix It

Even when Grafana charts aggregate by operation, Prometheus still **stores and indexes** every ID-tagged series emitted from the source. A `sum without(conversationId)(...)` query hides the tag visually without reducing ingestion or storage costs.

The real fix is **stopping per-conversation meter registration**, paired with proper tag governance and observability separation.

### 17.4. Moving IDs from Metric Tags to Traces/Logs Requires Care

Never blindly copy the label into every trace/log. Define:

- Which operators/investigators have permission to read it?
- Could the ID expose private details or link to PII?
- How long is it retained, and is on-demand deletion supported?
- What percentage of requests should be sampled?
- Can triage use `traceId`, encrypted/pseudonymized `turnId`, or an audit reference?
- Are per-conversation queries frequent enough to justify a separate analytics store?

**Privacy belongs in observability design from day one**, not bolted on after monitoring is already live.

## 18. Five Hands-On Labs

### Lab A — Reproducing Cardinality Explosion

1. Use `SimpleMeterRegistry` in an isolated test.
2. Generate 5,000 synthetic IDs `conv-1…conv-5000`.
3. Register a `Timer` with a `conversationId` tag on each turn and count `Meter.Id`s.
4. Run the ID-free version using only `operation=find` and `outcome=success`.
5. Compare meter counts, creation time, and heap usage in the test environment; never use real user data.

**Pass:** explain why one dynamic tag grows series linearly with distinct IDs and why hashing IDs fails to solve it.

### Lab B — Wrapping `ChatMemoryRepository` with Low-Cardinality Metrics

1. Implement `MeteredChatMemoryRepository` from section 7.
2. Wire `MessageWindowChatMemory` with the wrapper.
3. Send multiple turns across at least 100 conversations using a fake model.
4. Verify `operation/find/save/delete` and `outcome/success/error` stay bounded.
5. Compare per-conversation history readbacks against `Meter.Id` counts.

**Pass:** histories remain isolated per ID while meter count never scales with conversation count.

### Lab C — Building Guardrails Without Losing Critical Metrics

1. Configure a `MeterFilter` blocking `conversationId`, `user_id`, and `request_id`.
2. Add a negative test intentionally registering a bad metric.
3. Confirm the bad meter is rejected while valid meters still record.
4. Fix the source code rather than treating the filter as the only safeguard.
5. Create a tag schema review checklist for every new metric.

**Pass:** guardrails reject bad series and process catches/fixes violations at the source.

### Lab D — Building Memory and Streaming Dashboards

1. Measure `find/save/delete` via `Timer`, enabling histograms on target SLO metrics as needed.
2. Write PromQL for operation rates, error ratios, and p95 by operation.
3. Add an active-streams `Gauge` and terminate/cancel `Counter` (or equivalents).
4. Build a dashboard highlighting error/latency/active spikes with zero per-ID labels.
5. Use an authorized trace or test log to drill down into a single request.

**Pass:** dashboards pinpoint which stage slowed or failed without needing conversation ID labels.

### Lab E — Security, Scale, and Series Budgets

1. Simulate 10,000 conversations across two tenant tiers.
2. Build a cardinality budget per metric family, factoring in histogram buckets and pod labels.
3. Send adversarial inputs with thousands of random conversation IDs; verify meter count stays flat.
4. Enable policy-compliant tracing/logging and verify zero prompts, raw `conversationId`s, tokens, or tool payloads leak to unauthorized systems.
5. Compare active series, scrape duration, remote-write backlog, and monitoring cost before/after fixes.

**Pass:** tests defend against cardinality attacks while preserving safe incident investigation.

## 19. Common Mistakes

| Misconception or Bug | Consequence | Fix |
| --- | --- | --- |
| "A dedicated Timer per conversation makes debugging easier." | Series grow with conversation count | Aggregate metrics; use traces/logs/audit per ID |
| "Hashing `conversationId` makes it safe as a tag." | Distinct value count stays virtually unchanged | Remove IDs from metric labels |
| "Only putting IDs on error metrics keeps counts small." | Attackers can trigger errors across endless IDs | Use bounded error-type tags |
| "Using `maxMessages=10` guarantees low cardinality." | Window size ≠ conversation count | Govern tags independently of memory policy |
| "`tenantId` always has few values." | Tenant count can grow huge | Use tiers or ACL-protected analytics |
| "`requestId` appears once so it's harmless." | Every request creates a brand-new series | Correlate in traces/logs |
| "Putting IDs in metric names differs from tag IDs." | Both explode time series | Keep names and tags fixed per schema |
| "Histograms are free." | Multiplies series by bucket count | Enable only for needed SLOs and budget them |
| "Dropping labels in Grafana `group by` is enough." | Ingestion still stores every ID series | Fix instrumentation at the source |
| "Denying with `MeterFilter` finishes the fix." | Metrics silently vanish; source still misbehaves | Alert/test and fix source code |
| "We can dump infinite IDs into traces." | Trace costs and privacy exposure climb | Enforce sampling, retention, and ACLs |
| "Zero violation counters prove safety bugs are gone." | Counters record only detected cases | Run data reconciliation and scope tests |
| "Message count equals token count." | Context cost is mismeasured | Use tokenizers/provider usage |
| "Log raw prompts for faster triage." | Leaks personal/secret data | Use synthetic fixtures, masking, and ACLs |

## 20. Review Questions

1. What defines a single time series in a labeled metrics model?
2. Why does `conversationId` cardinality typically grow with product scale?
3. What happens when you multiply operation, outcome, backend, pod, and conversation ID?
4. How does series churn differ from active cardinality?
5. Why doesn't `MessageWindowChatMemory.maxMessages` cap meter counts?
6. Does hashing a conversation ID before attaching it as a tag solve cardinality?
7. Why are `userId`, `turnId`, raw URIs, and exception messages also dangerous tags?
8. Name five bounded tags suited for measuring `ChatMemoryRepository`.
9. What should you measure to diagnose a slow memory repository without knowing individual IDs?
10. How do traces and logs support single-conversation triage where metrics fall short?
11. Why do raw IDs in traces still require privacy, sampling, and retention rules?
12. In a repository wrapper, when must `success/error` outcomes be recorded?
13. Why does PromQL histogram p95 require `_bucket` series?
14. How do you measure active streams without creating one `Gauge` per conversation?
15. Why do backpressure and provider latency need dedicated metrics outside the memory repository?
16. How can a `conversationId` label be exploited as a cardinality attack?
17. What are the benefits and limits of `MeterFilter` for enforcing tag schemas?
18. How do you test 10,000 IDs while asserting `Meter.Id` count does not grow linearly?
19. Why doesn't removing `group by (conversationId)` on a dashboard fix the TSDB?
20. When per-tenant cost reporting is requested, why avoid putting every `tenantId` on every metric by default?

**Key Takeaway:** `conversationId` is a **high-cardinality business key** that must be preserved accurately in `ChatMemory` and checked for authorization in the backend, yet it is **unsuitable as a metric label**. Measure repositories, Advisors, streaming, models, and `VectorStore` by operation, outcome, mode, and **controlled low-cardinality dimensions**; budget series across histograms and instances. When investigating a specific conversation, use traces/logs or an audit store with proper ACLs and retention. Test `Meter.Id` counts against thousands of synthetic conversations, enforce guardrails across source/registry/TSDB, and protect privacy so monitoring stays reliable during both growth and incidents.

## References

- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter identities, tags, and meter types.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): accept/deny filters, tag normalization, and value caps.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/components.html): low- vs. high-cardinality key values and handlers.
- [Spring Boot — Metrics (Actuator)](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, histograms, and observation/metric configuration.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): role of `ChatMemory`, repositories, and Memory Advisors.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model, `ChatClient`, and AI component observations by version.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): designing queryable, maintainable names and labels.
- [Prometheus — Histogram and Summary](https://prometheus.io/docs/practices/histograms/): buckets, quantiles, and histogram cost/accuracy.
