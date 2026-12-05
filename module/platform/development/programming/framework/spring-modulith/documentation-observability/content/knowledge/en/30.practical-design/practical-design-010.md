# Evaluating Trade-offs Between Granularity and Cost

> **Chapter:** Practical Design  
> **Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to generate application module boundary documentation and observe interactions in Spring Boot via module graph, Actuator, event metrics, tracing, and context propagation.  
> **Design Problem:** How deeply should we observe the system to find root causes, verify architecture, and protect SLOs without incurring costs that exceed the value gained?

## 1. Scenario and Design Question

Suppose a Spring Boot e-commerce application has four application modules:

- `ordering`: records and confirms orders.
- `inventory`: reserves and deducts stock upon receiving order events.
- `billing`: handles payments and refunds.
- `notification`: sends emails or notifications.

Spring Modulith can describe dependencies between modules, expose structure through Actuator, instrument interactions as observations/spans, and count published events. The engineering team wants to know whether module boundaries are respected, whether `OrderPlaced` is actually processed, and why payment workflows occasionally run slowly. However, turning on every log, metric, histogram, and trace consumes extra CPU, RAM, network, disk, backend bills, dashboard maintenance effort, and noise-investigation overhead.

**The trade-off is not just "tracing on or off."** It also spans the scope of generated documentation, tag counts on metrics, collection frequency, span and log detail, sampling rates, data retention, and the reliability of context linking across asynchronous tasks.

Learning outcomes for this lesson:

1. Distinguish **static architectural** detail (module graph / Module Canvas), **aggregate health** (metrics), and **single-execution context** (traces/logs).
2. Estimate the cost of each signal and recognize hidden costs—especially cardinality, histogram buckets, Event Publication Registry storage, and operational effort.
3. Choose instrumentation and sampling levels based on SLOs, failure probability, traffic volume, budget, and business criticality.
4. Design production-verifiable configurations and A/B experiments with baselines, resource caps, acceptance criteria, and rollback capability.
5. Explain why reducing trace volume **must never eliminate** the ability to alert on unhandled events, slow modules, or boundary violations.

## 2. Value and Cost Model

An observability signal is valuable if it helps answer a concrete technical/business question or shortens incident detection, isolation, and recovery time. Every signal also consumes resources when **created**, **transported**, **stored**, **queried**, and **maintained**.

| Layer | Information Produced | Highest Value | Cost / Risk Drivers |
|---|---|---|---|
| Module graph, Module Canvas, dependency verification | Module list, valid dependencies, public APIs | Architecture review, coupling detection, onboarding | CI/build time, stale docs, unreadable diagrams |
| Actuator module endpoint | Runtime module structure metadata | Checking which layout the running app actually sees | Startup/metadata collection, endpoint security & access control |
| Published-event counters | Event emission frequency by module/type | Detecting traffic shifts or event-flow imbalance | Tag cardinality, metric series cost |
| Custom counters, gauges, timers/histograms | Listener success/failure, latency, outstanding counts & backlog age | SLOs, alerting, capacity planning | Label combinations, buckets, scraping, retention, and queries |
| Module-interaction traces | Causality and timing of a single pass across modules | Latency analysis, slow dependencies, abnormal paths | CPU/heap, span creation, export, storage, and sampling bias |
| Structured logs | Incident messages, correlation IDs, business state | Investigating a specific event/transaction | Ingest/storage, sensitive data, search cost |
| Persistent Event Publication Registry | Incomplete, completed, retry/failed publications per version | Recovery when async handling fails | Database I/O, record volume, indexes, cleanup/archiving |

There is no single optimal granularity for every flow. `billing` typically needs enough evidence to investigate failed transactions; `notification` may need only backlog alerts plus sampled traces, provided correlation logs exist for retries.

### Four Cost Components to Sum Completely

\[
C_{\text{total}} \approx
C_{\text{app}} +
C_{\text{transport}} +
C_{\text{storage/query}} +
C_{\text{operations}}
\]

- **Application:** creating observations, reading timestamps, building tags/spans, serialization, histogram synchronization, GC, and thread overhead.
- **Transport:** network bandwidth, batch processors, exporter queues, OpenTelemetry Collector CPU, and cross-zone traffic.
- **Storage/query:** metric series count, log/span bytes, indexing, compression, replication, retention, and query compute.
- **Operations:** building and maintaining dashboards, noisy alerts, redaction, schema reviews, library upgrades, engineer onboarding, and investigating confusing telemetry.

Costs must be evaluated during **normal load**, **peak load**, and **collector/backend outages**. An exporter with an unbounded queue or excessive error-storm logging can let observability degrade the very application it was meant to protect.

## 3. Architectural Documentation Granularity: Which Graph Is Enough?

Spring Modulith uses package structure to identify application modules, validates dependencies via `ApplicationModules`, and generates documentation via `Documenter`. Different levels of detail serve different goals:

| Documentation Level | Contents | When to Use | When to Avoid |
|---|---|---|---|
| **Application-wide** | Each application module as a node; primary dependencies as edges | Architecture reviews, onboarding, high-level overview | When too many modules or edges make the graph unreadable |
| **Per-module** | Target module plus its upstream/downstream dependencies | Reviewing module changes, inspecting coupling before refactoring | Generating dozens of diagrams nobody reads |
| **Module Canvas / API** | Public APIs, events, dependencies, related beans/packages | Contract reviews, ownership mapping | Exporting widely without updating as code evolves |
| **Class/method-level graph** | Individual bean/method calls, implementation details | Short-lived targeted debugging sessions | Not a default architecture diagram; noisy and quickly stale |

A reproducible CI/test check using Spring Modulith APIs:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTests {

    @Test
    void verifyAndDocumentModules() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();

        new Documenter(modules).writeDocumentation();
    }
}
```

The snippet assumes `ShopApplication` is the Spring Boot root class and tests include the BOM-aligned `spring-modulith-docs` dependency. Output paths follow `Documenter` and build configuration. You can replace `writeDocumentation()` with methods generating only the overview, individual modules, or canvases depending on purpose and version.

**Lower cost with higher quality:** generate the overview on every merge/release, generate module-level details during reviews as needed, and treat CI architecture verification as a **quality gate**. Rather than drawing every method as an edge, keep module-level diagrams stable; when a runtime incident hits, inspect traces or source code for specific methods.

Key point: documentation cost is primarily **maintenance and human comprehension**, not just diagram rendering CPU. An exhaustive but unreadable diagram is often less useful than a focused diagram paired with clear ownership notes.

## 4. Granularity for Runtime Data

Evaluate real operational questions before selecting signals:

| Operational Question | Minimum Sufficient Data | When to Increase Detail |
|---|---|---|
| How many `OrderPlaced` events were published? | Counter by event/module | Need comparison against listener completions or failures |
| Are orders reserved on time? | `publish_to_start` timer, backlog age, and completion count | p95 degrades; need spans/traces for root cause |
| Which module was called violating boundaries? | `ApplicationModules.verify()`, module graph | Runtime dependency path is unclear; use targeted traces |
| Where did a payment transaction fail? | Error counter, structured logs with correlation ID | Need traces with DB/network/dependency spans |
| Is the email sender failing intermittently? | Failure count, retry count, and oldest outstanding age | Increase trace/detail only if logs cannot pinpoint cause |
| Are there events that were never handled? | Event Publication Registry + age gauge/queries | Need deep inspection of dispatch/transactions/executors |

**Design principle:** use *cheap and complete* measurements to detect anomalies; use *expensive and deep* observation to isolate root causes in targeted areas. When events go completely missing, sampled traces usually lack sufficient proof—you need a durable registry and state checks.

### What Does Spring Modulith Provide vs. Not Provide?

Per Spring Modulith documentation, observability supports cross-module interaction spans and event publication metrics such as:

- `module.events.published`: aggregate counter of published events, with tags identifying the module and event type.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: dedicated counter per specific event, customizable via the corresponding API.

These meters answer **how many events were published**, but do not prove listeners succeeded, how long processing took, or how many items remain outstanding. When those signals are needed, instrument listeners/registries under your own policy. Watch out for dynamic payload tags added via customizers that risk **series explosion**: never put `orderId`, `userId`, `eventId`, tokens, or emails into metric labels.

In Spring Boot, `/actuator/modulith`, `/actuator/metrics`, and `/actuator/prometheus` also depend on dependencies, `access`, `exposure`, and security config. **Exposing more endpoints publicly does not yield better observability.** In production, expose only required operational endpoints with network restrictions and authorization.

## 5. Tracing Costs: From Sampling to Span Counts

Sampling reduces the number of traces retained and exported. In Spring Boot with Micrometer Tracing, a typical setting is:

```yaml
management:
  tracing:
    sampling:
      probability: ${TRACE_SAMPLING_RATE:0.05}
```

Here, `0.05` is an **illustrative design choice**, equivalent to 5% of eligible root traces under a compatible sampler—not a guarantee that any arbitrary 5% of requests produce complete traces. When incoming context carries an upstream sampling decision, parent-based samplers usually respect it; verify the active sampler in your exact stack.

**Three ways to control trace volume:**

1. **Head-based probability:** decides near root trace creation with minimal source overhead; drawback is not knowing beforehand which traces will fail or run slow.
2. **Policy/rule-based:** prioritizes specific operations or critical paths while suppressing noisy endpoints; requires rule reviews, tag hygiene, and valid parent-context handling.
3. **Tail sampling:** the collector decides after observing trace outcomes, keeping errors or slow traces; consumes collector buffer memory and requires complete span delivery. If the application dropped spans at the source, the collector cannot recover them.

Trace utility depends on **connecting spans** across application modules and threads. `@ApplicationModuleListener` runs asynchronously post-commit in a separate transaction; losing context across thread switches creates disconnected traces regardless of high sampling rates. When collectors/exporters fail, low trace counts in the backend do not mean the sampler is configured as intended—measure spans recorded, exported, and dropped at each stage.

### Why Traces Are Not the Sole Evidence for Rare Errors

With independent head sampling at probability \(p\), if there are \(n\) rare failures each in its own trace, the probability of capturing at least one error trace is:

\[
P(\text{capture at least one error}) = 1 - (1-p)^n
\]

For example, with **10 failures** in an interval:

| Sampling Rate | Probability of Capturing at Least One Error Trace |
|---|---:|
| 1% | ~9.6% |
| 5% | ~40.1% |
| 10% | ~65.1% |
| 50% | ~99.9% |

At 1%, the chance of missing all 10 error traces is roughly 90.4% under this independent model. Hence error alerting must rely on **full-coverage metrics and logs**, while traces assist root-cause isolation when samples exist. When sampling follows upstream decisions or rules, this independent formula no longer applies strictly.

### Choose Span Detail by Flow

A `POST /orders` trace may be sufficient with module boundaries and a few critical dependencies. Emitting spans for every getter, mapper, or small loop bloats traces and obscures the path. When suspecting DB or external API slowness, enable instrumentation at those points intentionally. **Never put business payloads, SQL bind values, or personal identifiers into span names/tags**, avoiding sensitive data exposure and indexing costs.

## 6. Estimate Tracing Budgets Quantitatively

Assume a system handling:

- **120 root requests/second** on average, continuously for 24 hours.
- Each kept root trace averages **8 spans**.
- Each span takes roughly **1,500 bytes raw**; this is a budgeting assumption excluding indexes, replicas, compression, and query fees.
- Excludes independent traces from scheduled jobs, consumers, batches, retries, or traffic spikes.

Estimation formulas:

\[
N_{\text{spans/day}} \approx R \times 86\,400 \times S \times p
\]

\[
B_{\text{raw/day}} \approx N_{\text{spans/day}} \times b
\]

With \(R=120\) root traces/s, \(S=8\) spans/trace, \(b=1{,}500\) bytes/span, and sampling probability \(p\):

| Sampling | Estimated Spans/Day | Raw Data/Day | Raw Over 30 Days |
|---|---:|---:|---:|
| `1.0` — 100% | 82,944,000 | 124.42 GB | 3,732.48 GB |
| `0.10` — 10% | 8,294,400 | 12.44 GB | 373.25 GB |
| `0.05` — 5% | 4,147,200 | 6.22 GB | 186.62 GB |
| `0.01` — 1% | 829,440 | 1.24 GB | 37.32 GB |
| `0.005` — 0.5% | 414,720 | 0.62 GB | 18.66 GB |

GB here means **\(10^9\) bytes**, not GiB. Effective sampling rates vary with parent context, rules, exporter drops, and uneven load. This table is **not** a tracing vendor quote; indexing, compression, retention tiers, and unexpectedly large span counts alter real bills considerably.

If the **raw ingest** budget is 2 GB/day, the maximum rate under these assumptions is:

\[
p_{\max} \approx
\frac{2\,000\,000\,000}{120 \times 86\,400 \times 8 \times 1\,500}
\approx 0.0161
\]

Roughly **1.61%**. You could start at `0.01` to leave headroom, then measure actual ingested bytes, dropped spans, and peak-hour load. If `billing` needs richer traces, trim low-value spans, tune retention, or prioritize sensitive flows by policy rather than assuming 1% catches all failures just because it fits the budget.

Spring Boot configuration example (production profile, starting point):

```yaml
management:
  tracing:
    sampling:
      probability: ${TRACE_SAMPLE_RATE:0.01}
```

`management.tracing.sampling.probability` configures Spring Boot's sampler. Changing the environment variable in typical deployments requires a rollout/restart for the JVM to pick up the new setting; if using a custom sampler, verify the effective runtime rate.

**Do not assume "cutting sampling 10x cuts total observability cost 10x":** metrics, logs, registry persistence, CI documentation builds, operational overhead, and baseline instrumentation costs may remain unchanged.

## 7. Cardinality and Histograms: The Hidden Cost of Metrics

Event occurrence rate drives counter increments; in metrics backends, **tag combinations** are what primarily drive active series counts.

Suppose a timer for `app.module.operation.duration` carries three tags:

```text
module    = 6 values
operation = 4 values
outcome   = 3 values
```

That is at most \(6 \times 4 \times 3 = 72\) tag combinations. If each combination exports a histogram with ~10 buckets plus `_count`/`_sum`, series count reaches roughly \(72 \times 12 = 864\), before `+Inf`, instance labels, and exporter variants. Adding a `customerId` tag with 5,000 values jumps combinations to **360,000**; histograms push that into millions of series. **Trace sampling does nothing to reduce metric cardinality.**

| Stable Tags to Use | Labels Never to Put in Metrics |
|---|---|
| `module=inventory` | `customerId`, `orderId` |
| `event=OrderPlaced` | `eventId`, `traceId` |
| `listener=InventoryEventListener` | Email, session ID, phone number |
| `outcome=success/failure` | Full exception message, raw URL with ID |
| `error_category=timeout/validation/...` (bounded set) | Dynamic SQL, payloads, or user data |

Micrometer can emit histograms, percentiles, and SLO buckets per configuration. Enable histograms only on critical latencies like key HTTP paths or `publish_to_start` on SLO-backed events. If an operation has no percentile requirement, counters or timer count/sum suffice. Increasing bucket resolution improves accuracy while multiplying series counts and query cost.

Changing scrape intervals from 15s to 60s cuts per-series sample ingestion roughly fourfold in some setups, yet reduces sensitivity to short spikes; **scrape interval** and **cardinality** are orthogonal axes.

Some vendors bill per ingested sample or active series rather than raw bytes. Measure **active series, new series/day, samples/sec, ingested bytes, query latency, and retention** before declaring costs optimized.

## 8. Instrument at the Right Places: Critical Event Example

Suppose the `ordering` module exposes a public event:

```java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant publishedAt) {}
```

The publisher sets `publishedAt = clock.instant()` right before `publishEvent(...)` inside the source transaction. `inventory` processes it post-commit via `@ApplicationModuleListener`. The two signals to measure are time from publish to handler start, and business execution time inside the handler.

```java
package com.example.shop.inventory;

import com.example.shop.ordering.OrderPlaced;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.time.Duration;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventListener {
    private final Clock clock;
    private final MeterRegistry metrics;
    private final InventoryService inventory;

    public InventoryEventListener(
            Clock clock, MeterRegistry metrics,
            InventoryService inventory) {
        this.clock = clock;
        this.metrics = metrics;
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        Duration age = Duration.between(
            event.publishedAt(), clock.instant());

        if (age.isNegative()) {
            metrics.counter("app.module.event.clock_anomaly",
                "event", "OrderPlaced").increment();
        } else {
            metrics.timer("app.module.event.publish_to_start",
                "event", "OrderPlaced",
                "listener", "InventoryEventListener").record(age);
        }

        Timer.Sample sample = Timer.start(metrics);
        String outcome = "success";
        try {
            inventory.reserveOnce(event.orderId(), event.eventId());
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            sample.stop(Timer.builder("app.module.event.handle_duration")
                .tag("event", "OrderPlaced")
                .tag("listener", "InventoryEventListener")
                .tag("outcome", outcome)
                .register(metrics));
        }
    }
}
```

This is illustrative Java 17+/Micrometer code assuming `InventoryService.reserveOnce` is implemented **idempotently** by event ID and `Clock`/`MeterRegistry` are properly wired. These metrics are **custom metrics**, not all automatic metrics emitted by Spring Modulith.

Define measurement boundaries accurately:

- `publish_to_start` includes the remainder of the source transaction, commit, dispatch, and executor queueing; **it cannot be treated as pure queue wait time** without knowing the intermediate milestones.
- `handle_duration` measures the business body in this example, excluding framework transaction completion or registry updates outside the method.
- `outcome=success` means the method did not throw; it does not prove the registry marked completion or external side effects committed.
- An event retried after 20 minutes records a large `publish_to_start` even if the executor itself wasn't slow during retry. To measure initial-attempt lag separately, use registry attempt metadata or dedicated tracking.
- If a handler **is never invoked**, the timer emits zero samples. Pair it with **outstanding publication counts**, oldest record age, and handler/recovery outcomes.

`eventId` and `orderId` support idempotency and correlation; never put them in metric tags. To look up a specific event, use authorized structured logs and the event registry under appropriate personal-data policies.

## 9. Event Publication Registry Storage Costs and Retention Policies

`@ApplicationModuleListener` combines post-commit async execution with a separate transaction. For critical business events, a durable Event Publication Registry records publications per transactional listener, exposes incomplete work, and enables recovery. It requires matching **persistence starters/stores and transaction setup**; the annotation alone does not guarantee "exactly once."

```mermaid
flowchart TD
    P[ordering: publish event] --> T{Source transaction committed?}
    T -- No --> X[No AFTER_COMMIT handling]
    T -- Yes --> E[Publication persisted if durable registry enabled]
    E --> L[Executor invokes listener]
    L --> S{Succeeded?}
    S -- Yes --> C[Registry marks completed]
    S -- No --> F[Failed / outstanding]
    F --> R[Monitor and resubmit per policy]
    R --> L
```

To forecast storage cost, count **publications per listener**, not just total domain events. For instance, 50 events/sec with two tracked listeners each:

\[
50 \times 2 \times 86\,400 = 8\,640\,000
\]

That is roughly **8.64 million publication records/day**. Retaining completed records for 30 days in update mode can reach **259.2 million records** before purging, excluding indexes and payload bytes. This is a quantitative illustration, not a default Spring Modulith benchmark.

| Completion Mode (per supported line) | Impact | Trade-off |
|---|---|---|
| `UPDATE` | Marks record completed, keeps history in registry | Requires periodic purging and table/index growth control |
| `DELETE` | Deletes record on successful completion | Shrinks completed storage, leaves less history in registry |
| `ARCHIVE` | Moves completed publications to archive store per framework support | Preserves history at the cost of extra I/O and administration |

Detailed APIs and states differ across Spring Modulith 1.x/2.x; verify against your project BOM when choosing completion mode, staleness rules, and resubmission. **Never delete incomplete publications** merely to reclaim disk space. Cleanup schedules must distinguish completed, failed, and in-flight records according to audit, retry, and incident retention needs.

Cost tracking must include **write rate**, query performance for finding outstanding items, index bloat, database locks, oldest backlog age, and purge/archive throughput. The registry exists to protect system correctness; it is not an optional log to toggle off like trace sampling.

## 10. Context Propagation: Trace Detail Must Pair with Continuity

A trace is useful when related spans link properly via trace context. If `ordering` publishes an event and `inventory` runs `@ApplicationModuleListener` on another executor, context can break across the thread boundary. In that case, raising sampling from 5% to 100% **will not fix traces broken by missing context**.

With Spring Framework 6.1+ and compatible Micrometer Context Propagation, attach `ContextPropagatingTaskDecorator` to the executor actually running `@Async` methods:

```java
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class ModuleExecutorConfig implements AsyncConfigurer {

    @Bean
    public ThreadPoolTaskExecutor moduleEventExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(4);
        pool.setMaxPoolSize(8);
        pool.setQueueCapacity(100);
        pool.setThreadNamePrefix("module-event-");
        pool.setTaskDecorator(new ContextPropagatingTaskDecorator());
        pool.initialize();
        return pool;
    }

    @Override
    public Executor getAsyncExecutor() {
        return moduleEventExecutor();
    }
}
```

Test in real runtime context: projects with multiple executors may route listeners to a different bean, and events **resubmitted after a restart** cannot restore an old process's `ThreadLocal` or parent span. Keep a durable `eventId` or correlation ID in appropriate payloads/metadata to connect structured logs and Event Publication Registry state—never put those IDs into metric tags.

This is a high-leverage trade-off: investing once in propagation and correlation IDs usually yields **higher** investigative value than multiplying stored trace volume. Still, task decorators add overhead; benchmark workloads with many tiny tasks rather than wrapping every executor blindly.

## 11. Logs: Filter Noise, Keep Business Evidence

Even if one log line looks cheap, total volume at thousands of events/second grows fast. Example:

- 100 events/second.
- Each event emits 2 INFO lines for start/finish.
- Average serialized line is 600 bytes.

\[
100 \times 2 \times 600 \times 86\,400
=10\,368\,000\,000 \text{ bytes/day}
\]

That is ~**10.37 GB of raw logs/day**, or ~**311 GB over 30 days** before indexes and replicas. Logging full payloads and stack traces at INFO climbs higher still.

Recommended tiering:

| Log Type | Policy | Reason |
|---|---|---|
| Critical business errors | Structured logging, sensibly rate-limited without hiding error signals | Investigation and alerting |
| Retries / failed publications | Log event type, listener, attempt, correlation ID, outcome | Links with registry and recovery |
| Routine successful events | Counters + selective sampling, or mandatory audit records only | Avoids massive log noise |
| Legal / financial audit | Store in dedicated audit system per policy | Never substitute trace sampling for audit trails |
| Sensitive payloads and tokens | Never log verbatim | Cuts breach risk and indexing cost |

Logs carrying `eventId` connect individual executions, yet must still avoid PII and secrets. If you trim success logs to save money, ensure **sufficient counters and business/registry history remain** so silent failures never go undetected.

## 12. Design Three Observability Tiers Aligned with Risk

Instead of one blanket policy for the entire app, tier by **investigative need**, flow, and criticality.

| Tier | When to Use | Always Retained | Increased When Needed |
|---|---|---|---|
| **Basic** | Low-risk, rarely changing modules with obvious failure modes | Module overview, health, error/success counters, error logs | Low-rate sampled traces |
| **Standard** | Core business modules | Module graph + Canvas, event counters, handler latency histograms, backlog, moderate trace sampling | Detailed spans on slow dependencies |
| **Deep Investigation** | Billing/payments, active incidents, or audit-heavy flows | Full metrics, registry state, correlation logs, and independent audit | Detailed traces, elevated/tail sampling, shorter focused retention |

You do not need one tier **for an entire module**. Inside `billing`, reading a price table can stay Basic while `capturePayment` needs Standard or Deep Investigation. Use bounded tags (`operation=capture`) to differentiate without per-order cardinality growth.

### Question-Driven Decision Matrix

| Need | Sound Decision | Design Mistake to Avoid |
|---|---|---|
| Confirm modules don't depend on each other's internals | `ApplicationModules.verify()` and module docs in CI | Waiting for production traces to reveal static coupling |
| Detect events unhandled within 30 seconds | Outstanding count/age from registry, listener metrics | Relying on `publish_to_start` histogram when handler never ran |
| Diagnose p99 of `capturePayment` | Full histogram and sampled traces with DB/API spans | Putting transaction IDs in labels or logging all SQL parameters |
| Investigate a rare failure with a known ID | Structured logs + event ID, trace if captured, error metrics | Assuming 1% sampling always catches rare failures |
| Cut backend cost without sacrificing SLOs | Remove unbounded tags, redundant spans, success logs; tune retention | Disabling error counters or deleting outstanding publications |
| CI runs too slow generating docs | Generate overview by default; module details during reviews | Dropping boundary verification altogether |
| Many events are retrying | Inspect handler idempotency and registry lifecycle | Only scaling executor pool size or raising sampling |

Put **investigative quality** on the same scale as **cost**. True optimization trims data that drives few decisions while preserving detection of critical issues.

## 13. A Safe, Measurable Starting Production Configuration

The example below uses `application-production.yml` for Spring Boot 3.x and must be adapted to your BOM versions:

```yaml
management:
  tracing:
    sampling:
      probability: ${TRACE_SAMPLING_RATE:0.05}

  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"

  endpoint:
    health:
      probes:
        enabled: true
      show-details: never

  metrics:
    tags:
      application: ${spring.application.name}
      environment: production
```

`0.05` illustrates a starting point **once the backend is known to handle the load**. If Prometheus is not configured, do not expose `prometheus` just to add another URL; scraping requires `micrometer-registry-prometheus` and proper access controls. To expose `/actuator/modulith`, include Spring Modulith Actuator or the Insight starter, enable access/exposure, and restrict it to dedicated roles.

Enable module graph/observability support via BOM-compatible starters, e.g., in Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Configure tracing bridge/exporter matching your actual Spring Boot version.
}
```

The Insight starter covers Spring Modulith's Actuator module endpoint and observability, while trace backends require matching Spring Boot/Micrometer bridges and exporters. Spring Boot 3 and Spring Boot 4 differ in exporter dependencies and properties; consult official docs for your BOM instead of copying properties across release lines.

In production, `/actuator/prometheus` is typically restricted to Prometheus scrapers/service accounts over an internal network with appropriate transport security. Endpoints like `env`, `heapdump`, `configprops`, `loggers`, and writable endpoints must **not** be opened merely for convenience. Sampling provides zero confidentiality for spans/logs: mask sensitive data at instrumentation/export time.

### Minimal Dashboard

A sufficient dashboard includes:

1. **Flows:** requests/sec, error rate, latency (full metrics), transaction success rate.
2. **Modules/events:** events published, listener success/failure, `publish_to_start` and `handle_duration`, outstanding count/age from registry.
3. **Infrastructure:** CPU, heap/GC, thread pool active/queue/rejected, DB pool, and dependency latency.
4. **Telemetry:** span export success/error/drop, collector health, ingest volume, and active metric series.
5. **Architectural evidence:** link to the release's module graph/Canvas and sampled incident traces.

Not all of these indicators are generated automatically by Spring Modulith. Published-event counters and module observations come built-in when enabled; **listener completions/failures, backlog age, exporter drops, and business SLOs** may require custom meters, collectors, or queries.

## 14. Controlled Experimentation: Measure Impact Before Changing Policies

State a concrete hypothesis—for example: "Reducing sampling from 10% to 5%, removing low-value internal spans, and keeping full backlog metrics will cut ingestion without increasing incident diagnosis time."

**Establish a baseline** under identical traffic profiles, durations, and application versions:

| Metric | Measure Before and After |
|---|---|
| Business SLA/SLO | Error rate, HTTP & event p95/p99 latency |
| System | CPU, heap, GC pauses, thread pools, DB pools |
| Traces | Root traces/s, spans/trace, exported spans/s, drops/rejections, bytes/day |
| Metrics | Active series, samples/s, histogram bucket counts, query latency |
| Logs | Log lines/s, bytes/day, retention, and incident searchability |
| Registry | Outstanding age, failed/retry counts, table/index size, purge latency |
| Investigative quality | % of incidents with sufficient evidence, MTTR/MTTD, missing trace/ID rate |

With a suitable canary setup, proceed as follows:

1. **Define acceptance criteria:** zero loss of error/backlog metrics, no instrumentation-induced latency/error regression, measurable ingest reduction, and essential traces remain useful.
2. **Verify active runtime configuration:** profile, sampler, tracing bridge/exporter, metrics registry, Actuator security, and runtime versions.
3. **Run canary or staging under representative load:** baseline `p=0.10`, then test `p=0.05` under controlled conditions; compare apples to apples.
4. **Test failure modes:** saturated executor, throwing listener, post-restart event retry, collector outage, and a slow dependency.
5. **Evaluate investigability:** can responders pinpoint root cause from metrics, ID-tagged logs, and a representative trace? If rare error traces vanish, refine selectivity/design instead of blindly lowering rates.
6. **Decide and record:** keep or roll back; update sampling policies, budgets, runbooks, and dashboard owners.

**Never treat fewer collected traces as proof the application is healthier.** Trace counts can drop due to sampling, exporter drops, collector outages, or lower user traffic; always cross-check independent traffic counters.

### Practical Test Scenarios

| Scenario | Expected Observation | What Must Be Proven |
|---|---|---|
| Module graph generated in CI | Version-accurate docs, `verify()` passes | Not replaced by trace sampling |
| Successful `OrderPlaced` flow | Published and handled counters increment; latency sample recorded | Traces are only part of the evidence |
| Listener has not started yet | Outstanding age rises; timer may have no sample yet | Lag detected even before handler metrics record |
| Listener throws and retries | Failures/retries observed; business effect not duplicated | Idempotency and registry work properly |
| Sampling lowered from 10% to 5% | Fewer traces kept probabilistically; metrics remain complete | Zero degradation to SLOs/alerting |
| Collector disconnected | Exporter/drop signal fires; business flow does not hang | Telemetry pipeline fails safely |
| Tracing across `@Async` | Trace/correlation preserved in-process | Decorator/bridge/config works |
| Post-restart retry | Event ID links processing attempts | No reliance on old thread context surviving |
| Inject 5,000 test tag values | Series spike or filter blocks them | Dynamic IDs barred from metric tags |
| Rare `billing` failure | Error counters report accurately | 1% tracing does not blind error alerts |

Module verification and meter logic tests can be automated; ingest/overhead measurements belong in load tests or canaries rather than brittle CPU/GC thresholds in unit tests.

## 15. Applied Exercises and Completion Criteria

### Exercise 1 — Budget Calculation

An app handles 300 root requests/second, averaging 10 spans/trace at an assumed 1,000 bytes/span. Estimate raw trace volume per day at 100%, 10%, and 1%. Then choose a sampling rate if budget caps at 5 GB/day with 2x traffic headroom; list missing assumptions before finalizing production numbers.

**Hint:** at 10%, \(300 \times 10 \times 86\,400 \times 0.1 = 25.92\) million spans/day, or **25.92 GB raw/day**. Still factor in traffic bursts, retention, indexing, and spans from other sources.

### Exercise 2 — Reducing Cardinality

An `event_handle_duration` meter carries tags `module`, `eventType`, `status`, `orderId`, `customerEmail`. Propose how to keep per-module/event p95 capability while slashing series count; specify which fields move to structured logs / correlation IDs.

### Exercise 3 — Goal-Driven Granularity

Given high event volume in `inventory`, low-volume critical transactions in `billing`, and retry-prone failures in `notification`, select module graph usage, counters, histograms, trace sampling, logs, and Event Publication Registry settings per module. Justify choices by SLO, cost, and fault detection rather than debugging convenience alone.

### Exercise 4 — Checking Missing Information

A dashboard shows `publish_to_start p95 = 80 ms`, yet 300 outstanding publications have been sitting for 20 minutes. Why can the timer look healthy during an outage? What additional signals reveal events that never started?

### Exercise 5 — Trade-off Review

A proposal cuts sampling from `0.20` to `0.01` and disables all listener error logs. Identify expected savings, risks to investigating rare errors, and alternative ways to preserve complete failure visibility.

### Completion Criteria

You pass this lesson when you can:

- Compare **static documentation granularity**, metrics, tracing, logs, and the registry within a unified value–cost framework.
- Calculate span/byte projections, understand sampling probability, and recognize estimation limits.
- Distinguish cardinality/histogram costs from trace sampling costs.
- Design asynchronous event monitoring that never misses backlogs or failed publications while respecting idempotency and retention.
- Select granularity aligned with risk/SLO, build a minimal dashboard, and plan before/after validation experiments.
- Explain why module verification, Actuator access/security, context propagation, and correlation IDs remain essential even at very low trace sampling rates.

### References

1. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module Actuator, observability spans, and published-event metrics.
2. [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): Module Canvas, module diagrams, and `Documenter`.
3. [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, registry, lifecycle, and completion modes.
4. [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html): documentation generation options.
5. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing and `management.tracing.sampling.probability`.
6. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and registries.
7. [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): head/tail sampling and cost bounds.
8. [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): views, aggregations, and cardinality.

> **Version compatibility:** This content applies general Spring Modulith and Spring Boot principles. Package names, starters, registry APIs, tracing exporters, and completion mode options can differ across Spring Boot/Modulith branches. Always consult docs matching your project BOM and verify via live telemetry.
