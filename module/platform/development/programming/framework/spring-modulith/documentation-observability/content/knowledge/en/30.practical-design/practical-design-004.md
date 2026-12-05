# Choosing Spans to Keep in a Trace

## 1. Why Must Spans Be Selected Intentionally?

A Spring Boot application using **Spring Modulith** may contain multiple application modules such as `ordering`, `inventory`, `payment`, and `notification`. The module graph describes boundaries and dependency relationships; Actuator, event metrics, and tracing help observe how they interact at runtime. For each request or event, a trace answers: *where did execution flow, which step took time, and where did the error start?*

If you only see a root span `POST /orders: 1.8s`, the operations team cannot tell whether those 1.8 seconds were spent in inventory, the database, the payment gateway, or a listener. Conversely, if you create spans for every getter, mapper, and loop, a single request produces thousands of spans, wasting resources and hurting readability.

The lesson **"Choosing Spans to Keep in a Trace"**, in the **Practical Design** chapter of module `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, explains how to choose the right observation boundaries to capture sufficient diagnostic data at reasonable cost.

Separate two decisions right away:

1. **Which spans should be created?** Instrumentation defines steps that are meaningful for latency, errors, causality, or module ownership.
2. **Which traces should be stored?** Sampling and retention determine which subset of data the backend keeps based on budget and importance.

A well-instrumented span can still be dropped from the backend by sampling. Conversely, keeping 100% of traces helps nothing if instrumentation only emits spans that fail to reflect real bottlenecks.

## 2. Foundational Concepts

A **trace** represents one logical unit of work composed of multiple **spans**. A span typically has an operation name, start/end timestamps, duration, status, attributes, and event markers. Within a trace there can be parent-child relationships; asynchronous work or retries can also be connected via **span links** when that representation fits better.

~~~text
Trace T1
  SERVER POST /orders
    INTERNAL ordering.placeOrder
      INTERNAL inventory.reserve
      CLIENT HTTP payment-gateway/authorize
      DB ordering INSERT
~~~

| Term | Design Meaning |
| --- | --- |
| Root span | Entrypoint of a request, message, or standalone task |
| Child span | An operation occurring within the context of a parent span |
| Span link | Causal relationship between spans/traces that does not fit a standard parent-child tree |
| Span event | An instantaneous milestone inside a span, not measuring a separate duration |
| Span attributes | Attributes supporting categorization and diagnosis |
| Trace ID | Identifier linking spans of the same trace; do not use as a metric label |
| Context propagation | Maintaining context across threads, async events, or processes |
| Sampling | Rules deciding which traces/spans are recorded or kept within system capacity |
| Retention | Policy governing storage duration and access permissions for trace data |

A domain event like `OrderPlaced` **does not automatically have to be its own span**. If you only need to mark the moment an event was published, adding a span event to an existing operation can be enough. In contrast, a listener sending email via an external service in 500 ms usually deserves its own span because it has independent latency and failure modes.

## 3. Start from the Module Graph and Business Path

Suppose a retail system has four modules:

~~~text
com.acme.shop
├── ordering
├── inventory
├── payment
└── notification
~~~

Order placement flow:

~~~mermaid
flowchart LR
    H["HTTP POST /orders"] --> O["ordering.placeOrder"]
    O --> I["inventory.reserve"]
    O --> P["payment.authorize"]
    O --> W["ordering.persist"]
    O --> E["publish OrderPlaced"]
    E --> N["notification.handleOrderPlaced"]
    N --> M["email-provider"]
~~~

Spring Modulith's module graph identifies which APIs of `inventory` and `payment` `ordering` is allowed to depend on, and which events `notification` subscribes to. However, the module graph is a **static** relationship; it does not prove every request traverses every edge.

Before choosing spans, list:

- Entrypoints: HTTP, schedulers, commands, message consumers, or event handlers.
- Module boundaries: which API operations need distinct observation.
- Time-consuming dependencies: databases, HTTP clients, brokers, filesystems, locks, or cache misses.
- Error-prone steps needing classification: timeouts, out-of-stock, payment declined, retries, and publication failures.
- Synchronous/asynchronous segments: listeners running on the same thread, post-commit, or on an executor.
- Existing instrumentation: Spring Boot, Micrometer, HTTP clients, JDBC, OpenTelemetry, or Spring Modulith observability.

**Principle:** before adding manual spans, inspect actual traces from the application alongside architectural documentation. Do not create a second span to measure the exact same HTTP call that already has an informative client span.

## 4. Decision Rules: Keep or Drop a Span

| Operation | Default | Reason |
| --- | --- | --- |
| HTTP server / consumer entrypoint | Keep | Establishes the starting point and request context |
| HTTP client, database, message producer/consumer | Keep existing instrumentation when needed | Isolates latency-causing dependencies |
| Major business operation at a module boundary | Keep if it has distinct ownership/failure modes | Identifies the responsible module |
| Event listener with I/O or retries | Keep | Analyzes asynchronous post-processing |
| Individual retry attempt via HTTP client | Keep if helpful to distinguish attempts | Shows error and duration of each call |
| Simple getters, setters, mappers | Do not create | Noisy, low diagnostic value |
| Utility helper called thousands of times | Do not create per-call spans | Easily causes span explosion |
| Lightweight in-memory validation | Usually use a span event on error | No separate duration needed |
| Frequent cache hits/misses | Prefer aggregate metrics | Avoids one span per lookup |
| A successful publish milestone | Prefer a span event | It is a point in time, not a sustained step |
| Multi-record batch processing | One span per batch/chunk | Cost does not scale linearly per item |

Five questions to review a proposed span:

1. Which diagnostic question does this span answer that its parent span does not?
2. Does it represent **module ownership** or merely an implementation detail?
3. How many times does it appear per request, including retries and loops?
4. Does it carry any sensitive or overly long attributes?
5. Is it already measured redundantly by another instrumentation layer?

If you cannot answer clearly, prefer an aggregate metric or safe log entry over adding a permanent span.

## 5. Three Levels of Trace Granularity

### Minimal Level

~~~text
SERVER POST /orders
  CLIENT payment-gateway/authorize
~~~

Tracks the request and external dependency, but makes it hard to distinguish internal modules.

### Balanced Level

~~~text
SERVER POST /orders
  INTERNAL ordering.placeOrder
    INTERNAL inventory.reserve
    CLIENT payment-gateway/authorize
    DB ordering INSERT
~~~

This is an appropriate starting point for many systems: each span represents a step with clear latency or ownership.

### Deep Investigation Level

~~~text
SERVER POST /orders
  INTERNAL ordering.placeOrder
    INTERNAL ordering.validateRules
    INTERNAL inventory.reserve
      INTERNAL inventory.lockStock
    INTERNAL payment.authorize
      CLIENT HTTP payment-gateway (attempt 1)
      CLIENT HTTP payment-gateway (attempt 2)
    DB ordering INSERT
    EVENT OrderPlaced.published
~~~

Deep investigation level can help when bugs only surface on a rare branch. However, do not add spans by default to every rule or every item when thousands of items are processed routinely.

There is no single optimal span count for every system. Balance **fault localization capability** against spans/request, exporter/backend cost, and trace readability.

## 6. Stable Span Names and Selective Attributes

Span names should describe the operation type, not per-request data:

| Use | Avoid |
| --- | --- |
| `ordering.placeOrder` | `placeOrder-ORD-12345` |
| `inventory.reserve` | `reserve-customer-2001` |
| `payment.authorize` | `payment-Bearer-...` |
| `notification.handleOrderPlaced` | `handle-<toString(event)>` |
| `HTTP POST /orders/{id}` | `HTTP POST /orders/ORD-12345` |

Example custom attribute schema:

~~~text
span.name = inventory.reserve
span.kind = INTERNAL
module.name = inventory
module.operation = reserve
event.type = OrderPlaced
outcome = success
retry.count = 0
~~~

The keys above are **illustrative**; prioritize standard semantic conventions in your tracing stack, adding only application keys that are truly needed. Module names, operations, event types, and outcomes generally form small, stable value sets.

Avoid putting into span names, events, attributes, or baggage: access tokens, customer emails, card numbers, raw payloads, HTTP authorization headers, cookies, passwords, SQL parameters, or exception messages containing user input.

Trace IDs can correlate traces with logs per policy; **never turn trace IDs into Counter/Timer tags**, because every request creates a new value and blows up metric cardinality.

## 7. When Does Spring Modulith Already Provide Enough Spans?

Spring Modulith includes observability components integrating with Spring Boot/Micrometer, and Spring Boot may already emit spans for HTTP, databases, or messaging. Actual span names and counts depend on versions, dependencies, call styles, and configuration.

Before adding manual instrumentation:

1. Inspect the active observability and tracing components in the application.
2. Send a request with test data.
3. Open the trace in your backend and inspect the span tree, durations, attributes, and statuses.
4. Identify which spans already accurately reflect module APIs and called dependencies.
5. Add spans only for critical missing business steps, or where latency/failure isolation is needed.

Do not assume that every edge on the module graph automatically causes Spring Modulith to emit a span in every configuration. A call through a module API may already be measured; a callback or self-invocation may not appear as expected. **Actual runtime traces** are the required proof.

## 8. Example: Creating an Observation for a Business Operation

When an important operation is not yet observed, you can use Micrometer Observation. With compatible `ObservationHandlers` and tracing dependencies, the observation is exported as telemetry per configuration.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderTracingFacade {

    private final ObservationRegistry registry;
    private final OrderService service;

    public OrderTracingFacade(
            ObservationRegistry registry, OrderService service) {
        this.registry = registry;
        this.service = service;
    }

    public OrderReceipt placeOrder(PlaceOrder command) {
        Observation observation = Observation
                .createNotStarted("ordering.placeOrder", registry)
                .lowCardinalityKeyValue("module", "ordering")
                .lowCardinalityKeyValue("operation", "placeOrder")
                .start();

        try (Observation.Scope scope = observation.openScope()) {
            return service.placeOrder(command);
        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        } finally {
            observation.stop();
        }
    }
}
~~~

`OrderService`, `PlaceOrder`, and `OrderReceipt` are illustrative application types. In production, you need Micrometer dependencies and appropriate handlers/exporters.

Key details:

- `start()` and `stop()` measure the operation's lifecycle.
- `openScope()` makes the observation the active context along synchronous execution, then closes the scope safely.
- `observation.error(ex)` records the failure on the observation without swallowing the exception.
- The two low-cardinality values are stable module/operation names, containing no order ID.
- If Spring Modulith already emits a span for this exact operation, consider removing the wrapper to avoid duplicate measurement.

With Reactor or async execution, `ThreadLocal` scope in this snippet does not automatically propagate across all schedulers. Use compatible context propagation integration and verify via traces.

## 9. Module Boundaries Are High-Value Span Placements

Suppose `ordering` calls `inventory.reserve` and `payment.authorize`. These are usually good span candidates because each module has distinct ownership and failure modes.

~~~mermaid
flowchart LR
    O["ordering.placeOrder"] --> I["inventory.reserve"]
    O --> P["payment.authorize"]
    I --> DB["inventory DB"]
    P --> G["payment gateway"]
~~~

If `inventory.reserve` takes 400 ms due to a database lock, the module and database spans localize the bottleneck. If `payment.authorize` takes 800 ms due to a provider timeout, the client and retry spans reveal the slow source.

Conversely, if `ordering` calls 500 `inventory` getters in a loop, keeping 500 tiny spans makes traces unreadable. You can design a batch API and emit a single `inventory.reserveBatch` span with an allowed `batch.size`, paired with aggregate metrics.

**An observable module boundary does not mean an architecturally valid boundary.** If `ordering` calls `inventory.internal.StockRepository` directly, a trace might show the interaction, yet `ApplicationModules.verify()` is still needed to catch the dependency violation and fix the API design.

## 10. Synchronous, Asynchronous, and Post-Commit Events

Domain event interactions in Spring Modulith require separate consideration because **execution timing and causality** can differ from a normal method call.

### Synchronous Listeners

If a listener runs on the same thread as the publisher, trace context can generally be maintained within the synchronous call:

~~~text
Trace T-order
  ordering.placeOrder
    event OrderPlaced.published
    notification.handleOrderPlaced
~~~

If the listener only updates a brief state variable, a span event may suffice. If the listener calls an email provider or performs an expensive query, a listener span isolates its latency and failures.

### Asynchronous Listeners

When a listener runs on another executor, propagation is not guaranteed across every configuration:

~~~text
HTTP request thread
  ordering.placeOrder
    publish OrderPlaced

executor thread
  notification.handleOrderPlaced
    email-provider.send
~~~

You can use a context propagation mechanism compatible with Micrometer, Spring Boot, and your project's executor to carry trace context into the listener. Verify in practice: does the listener span attach to the original trace, appear in a separate trace with a link, or appear completely disconnected?

### Post-Commit, Retry, or Delayed Replay Listeners

An event may be processed after the original transaction finishes or replayed from a publication registry minutes later. Forcing every step into one parent-child tree may misrepresent the true lifecycle.

A **span link** is suitable for representing the relationship between a publication and an independently recovered execution, if the publication mechanism can store and restore appropriate context. Without original context, store a safe correlation identifier in business data/registry for lookup; do not assume a single unbroken trace always spans across long time gaps.

| Event Step | Recording Choice | What to Check |
| --- | --- | --- |
| Creating `OrderPlaced` object | No span | Usually brief in-memory work |
| Event published successfully | Span event on parent operation | Create a dedicated span only if measuring publish latency |
| Writing to publication registry | Rely on DB instrumentation or justified span | Do not log payloads/secrets for debugging |
| Listener sending email | Listener span and HTTP client span | Independent latency and failure modes |
| HTTP client retry | Per-attempt client span when valuable | Avoid duplicate wrapper spans |
| Post-commit retry | Separate trace with span link if supported | Avoid fabricated parent-child links |
| Batch processing N events | Span per batch/chunk if appropriate | Avoid unbounded per-item spans |

Usage of `@ApplicationModuleListener`, `@Async`, transactional listeners, or the event publication registry must be evaluated per the configured mechanism; no single propagation rule fits every listener.

## 11. Context Propagation: Keep Correlation, Don't Leak Data

Tracing context consists of trace ID / span ID and required sampling fields. Depending on configuration, the Micrometer ecosystem can also propagate baggage, MDC, or observation context. These layers have different scopes:

1. **Trace context:** connects or links spans.
2. **Observation/baggage context:** extra context that can travel across threads/processes; keep contents strictly limited.
3. **Security, transaction, and request context:** serve separate purposes; do not automatically propagate them along with traces.

An anti-pattern is copying all HTTP headers or event payloads into baggage to ensure listeners "receive enough info." That can leak authorization tokens, emails, or customer data into logs, traces, and outbound calls.

### Testing Propagation on a Real Executor

1. Send request `A` into `ordering`, capturing the trace ID via tracer with test data.
2. Have request A publish `OrderPlaced` and ensure the listener truly runs asynchronously.
3. Check whether the listener span connects as designed (same trace or span link).
4. Run request `B` on the same executor to confirm none of A's MDC/baggage leaked into B.
5. Simulate listener exceptions, timeouts, or retries to verify context behavior along abnormal exit paths.
6. If traces split, inspect task executor/context propagation configuration before inventing custom IDs and attaching them to metrics.

In reactive models, use Reactor-compatible context integration rather than assuming `ThreadLocal` scopes follow every operator. A missing correlation link does not prove a listener failed to run; event metrics and publication state provide complementary checks.

## 12. Span or Span Event for Validation, Retry, and Cache?

A **span event** fits instantaneous milestones that do not need separate duration tracking:

~~~text
ordering.placeOrder
  event validation.passed
  event OrderPlaced.published
~~~

If validation is just a few comparisons or an in-memory helper, adding a separate span may not help diagnose issues. If validation calls an external rules engine with timeouts and SLO impact, creating a separate operation span makes sense.

### Two Granularity Levels for Retries

If you only need to know retries occurred, record span events:

~~~text
payment.authorize
  event retry.scheduled: attempt=1
  event retry.scheduled: attempt=2
~~~

If you need to know how long each outbound provider request took, leverage client spans:

~~~text
payment.authorize
  CLIENT POST payment-provider (attempt 1, timeout)
  CLIENT POST payment-provider (attempt 2, timeout)
  CLIENT POST payment-provider (attempt 3, success)
~~~

Do not add an extra wrapper span covering the exact same HTTP I/O interval just to display a different name, unless the wrapper represents a broader business operation or carries distinct metadata.

### Cache

Cache hits/misses should generally be tracked with aggregate metrics. Only when a cache miss triggers an expensive query or exhibits specific failure behavior is a span helpful for diagnosis. If needed, attach a low-cardinality attribute such as `cache.result=miss` to an existing operation span.

## 13. Sampling: Which Traces Are Worth Keeping?

Choosing which spans to create is only half the problem. Production systems can handle millions of requests; storing every trace at high detail drives up costs and pressures exporters and backends.

### Head Sampling

Head sampling decides early when a trace begins, typically by probability or parent context. Advantage: reduces volume at the source. Limitation: does not yet know whether the request will ultimately fail or run slow.

Spring Boot configuration example with compatible Micrometer tracing:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
~~~

The value `0.10` is a **10% example**, not a universal recommendation. A rare failure may fall into the 90% of dropped traces; the absence of a trace does not prove an error did not happen.

### Tail Sampling

Tail sampling selects traces after spans arrive or after a wait window in a collector/backend. It can prioritize error traces, high latency, multiple retries, or critical operations. Because it sees final outcomes, it excels at capturing rare failures.

The trade-off is that the collector must buffer spans, receive complete traces, and manage routing and decision timeouts. Long-running traces that finish late or spans split across multiple collectors can lead to incomplete decisions.

**Important:** a collector cannot recover spans already dropped by upstream SDK head sampling before transmission. When deploying tail sampling, ensure sources send the data needed for the collector to decide.

### An Illustrative Trace Selection Policy

| Case | Storage Priority | Purpose |
| --- | --- | --- |
| Failed operation with reliable status | High | Root cause analysis |
| Latency exceeding SLO threshold | High | Pinpointing slow dependencies |
| Event publication error or retry | High | Investigating async flows |
| Common successful request | Sampled by percentage | Baseline latency distribution |
| Routine health checks / polling | Low or drop | Little diagnostic value |
| Very large batches | Per batch/chunk | Bound data per item |
| After rolling out new instrumentation | Temporary bounded increase | Verify context and span names |

Policies only work if the sampling stack has the required attributes/statuses at the decision point. Test against real exporters and monitor drop rates rather than assuming from YAML config.

## 14. Keep Enough Trace Structure to Read Root Causes

A common mistake is ending up with an isolated single span:

~~~text
paymentGateway.authorize ERROR
~~~

Without the root span, caller module, and retry branch, on-call responders cannot tell which request called the provider, how many attempts occurred, or which business flow was impacted.

The target should be a trace preserving enough context:

- Root/server or consumer entrypoint.
- Key business operation in the owning module.
- Module-boundary steps with independent responsibilities.
- Dependencies actually causing latency or failure.
- Status, error category, and meaningful retry/publication milestones.

You do not have to keep every span in every situation; however, **randomly filtering spans without considering parent-child structure** yields confusing trees. Prefer trace-aware sampling policies that retain enough context to draw conclusions.

When a trace is incomplete, causes can include sampling, propagation, exporter failures, pod restarts, backend ingest limits, or missing instrumentation. Cross-check safe logs and metrics before concluding an operation never ran.

## 15. Keep Spans Within Cost Budgets and Data Safety Rules

Trace count is not the only cost driver. A 500-span trace costs far more than a 10-span trace. A span carrying large JSON payloads in attributes also inflates byte volume and data-leak risk.

| Cost / Risk Source | Adjustment |
| --- | --- |
| Too many spans per trace | Stop instrumenting helpers, loops, and individual records |
| Span names varying by orderId | Use stable operation names |
| Overly long attributes/events | Collect minimal, bounded fields |
| Exception messages containing input | Record safe error categories; check how exporters store exceptions |
| Trace ID turned into a metric tag | Remove from low-cardinality key values |
| Manual instrumentation duplicating auto | Remove wrappers adding no new meaning |
| Large async fan-out / retries | Emit spans per batch or key attempt; monitor cost |
| Tail sampling buffering too many traces | Measure RAM/queues; tune thresholds, routing, and wait windows |

**High-cardinality trace attributes do not automatically become Prometheus metric labels.** Cardinality explosions happen if code or collectors derive metrics from dynamic attributes like `customer.id` or `trace.id`. Even as trace-only attributes, personal data and secrets must not be exported to backends.

Track spans/trace by operation, spans/sec, byte volume, dropped spans, exporter queue depth, exporter latency, collector resources, and the percentage of traces sufficient for diagnosis. Use service metrics to confirm tracing does not degrade application behavior.

## 16. Environment-Based Design and Deep-Tracing Runbook

| Environment | Approach |
| --- | --- |
| Local | Can increase span detail with synthetic data to understand flows |
| Staging / integration | Verify span names, propagation, sampling, and context cleanup |
| Normal production | Keep key operations/I/O; bound byte volume and retention |
| Production under investigation | Increase sampling or detail on one flow for a bounded time |
| High-volume batch | Prefer per-batch/chunk spans and aggregate metrics |

When temporarily increasing tracing in production:

1. Define the error to analyze, target module/operation, and time limit.
2. Select the narrowest span or sampling policy providing enough information.
3. Verify attributes contain no tokens, emails, payloads, or payment details.
4. Identify the exporter/backend, authorized viewers, and retention.
5. Watch span count, byte volume, and drop rate while active.
6. Restore normal configuration once findings are captured.
7. Convert findings into tests or stable metrics so deep tracing isn't needed next time.

Sampling is not a security control: a sampled trace containing a token is still leaked sensitive data once exported.

## 17. A Well-Designed Trace for the Order Flow

Expected example, using **illustrative** names and timings:

~~~text
Trace T-order-101
SERVER POST /orders                    490 ms
  INTERNAL ordering.placeOrder         475 ms
    INTERNAL inventory.reserve         105 ms
      DB inventory UPDATE               83 ms
    INTERNAL payment.authorize         290 ms
      CLIENT HTTP payment-provider     275 ms
    DB ordering INSERT                  45 ms
    EVENT OrderPlaced.published
~~~

If `notification` processes the event post-commit with an independent lifecycle:

~~~text
Trace T-event-401
CONSUMER notification.handleOrderPlaced 210 ms
  CLIENT email-provider.send            190 ms
LINK -> context from T-order-101 (if available)
~~~

This design must be verified with real traces; do not assume Spring Modulith automatically generates these exact span names or links out of the box.

From the order trace, operators see payment is the dependency taking most of the time. From the listener trace, they can investigate email-sending errors without wrongly attributing them to HTTP latency when the event actually ran after the request returned. **Event metrics** report how often listeners fail across all traffic; **traces** explain one specific execution.

## 18. Verify Selected Spans and Diagnostic Utility

Run scenarios with synthetic data:

| Scenario | What Must Be Observed |
| --- | --- |
| Successful order | Root span and key module steps in proper hierarchy |
| Out of stock | Clear error category, no leaked payload |
| Payment timeout and retry | Slow dependency/attempts clearly shown |
| Asynchronous listener | Parent/link/correlation matches design |
| Post-commit retry | Lookup works across publication state and related trace |
| Request dropped by sampling | Overall error rate/latency still captured in metrics |
| 1,000-item batch | Span count does not scale 1-to-1 per item |
| Synthetic sensitive data marker | Does not appear in attributes, baggage, or span events |
| Request A then B on same executor | No MDC/context leakage from A to B |

Verify using a real exporter/backend or a test environment capturing emitted spans. A test that only checks `Observation` was called is insufficient to prove spans reach the backend or context propagated properly.

When a listener span is missing, determine whether the listener didn't run, sampling dropped it, context broke, or the exporter failed. Cross-check against event publication state and active metrics.

## 19. Combine Traces with Module Graph, Actuator, and Metrics

| Tool | What It Confirms Well |
| --- | --- |
| `ApplicationModules.verify()` | Static dependencies obey module boundaries |
| `Documenter` / module graph | Which dependency edges modules have by design |
| Actuator / module metadata | How the deployed app recognizes modules and health |
| Event metrics / publication state | How many times events were published/handled/retried/failed |
| Trace | Which steps one request/event traversed and how long each took |
| Context propagation tests | Whether observability context bridges threads/events properly |

For instance, the module graph shows `ordering → payment` is permitted, metrics show payment errors rising, and an error trace reveals `payment.authorize` timing out. These three sources reinforce each other. One trace missing due to sampling cannot prove payment wasn't called; a valid module graph cannot prove the external provider is up.

## 20. Common Mistakes

**A span for every method:** increases noise and cost without improving error isolation.

**Manual spans duplicating HTTP/DB auto-instrumentation:** bloats the span tree and hurts readability; keep wrappers only when they carry broader business meaning.

**Naming spans with orderId or serialized events:** makes names dynamic, increases grouping cost, and risks leaking PII.

**Forcing event replays into the original trace:** misrepresents timing and the independent lifecycle of post-commit execution; consider span links.

**Assuming `@Async` always propagates traces:** new threads require proper propagation, and context cleanup must be tested.

**Treating sampling as security:** sensitive data can still be exported on any trace that gets sampled.

**Attaching `traceId` to Timers:** makes metric cardinality grow with every request.

**Using traces instead of metrics:** tracing is sampled and insufficient for counting all errors/SLOs; aggregate metrics are required.

**Looking only at traces while ignoring the module graph:** a working runtime call does not guarantee modules obey architectural boundaries.

## 21. Lab Exercise: Choosing Spans for OrderPlaced

**Context:** `ordering` calls `inventory`, `payment`, saves the order, and publishes `OrderPlaced`. `notification` receives the event and sends an email post-commit.

1. Draw the module graph and mark critical boundaries.
2. Capture an existing trace; record spans emitted automatically by Spring Boot/Modulith/HTTP clients.
3. Propose only the manual spans truly needed to isolate latency and failure modes; explain which question each span answers.
4. Pick one action needing only a span event and one action needing a listener span.
5. Simulate a payment timeout with retries, inspecting the timing of each attempt.
6. Make the listener asynchronous, verifying propagation and protection against context leakage when threads are reused.
7. Test head sampling in a test environment at a chosen rate and analyze why rare errors may lack traces.
8. Measure spans/trace, exporter volume, and verify no PII/secrets appear in attributes.
9. Compare trace findings against event metrics and the module graph.
10. Remove one redundant span and check whether latency analysis capability degrades meaningfully.

**Self-assessment questions:**

- Why is `inventory.reserve` more valuable than dozens of getter spans?
- When should a span event be used instead of a dedicated span for `OrderPlaced.published`?
- How do parent-child links and span links differ for event replays minutes later?
- Why might an error trace be missing even when metrics report errors?
- Why does raising sampling not fix token leaks in attributes?
- How do you preserve enough telemetry for SLOs without emitting a span for every item in a batch?

## 22. Pre-Production Tracing Checklist

- [ ] Application module boundaries and business operations needing observation are listed.
- [ ] Existing spans from Spring Boot, Modulith, HTTP clients, JDBC, and messaging are audited.
- [ ] Every manual span answers a concrete question about errors, latency, or causality.
- [ ] No default spans are created for getters, helpers, or individual items in large loops.
- [ ] Span names are stable and attributes are minimal; no raw payloads, tokens, or PII.
- [ ] Span events are used for instantaneous points and child spans for timed work.
- [ ] Sync, async, after-commit, retry, and replay listeners are designed appropriately.
- [ ] Context propagation and cleanup are tested on real executors and event listeners.
- [ ] Head/tail sampling limits and collector ingest requirements are understood.
- [ ] Span count, byte volume, exporter queue/drop rates, and collector resources fit budgets.
- [ ] No trace ID, event ID, or customer ID appears in low-cardinality metric tags.
- [ ] Trace structure retains enough context to pinpoint failing dependencies and operations.
- [ ] Module graph, Actuator, and event metrics are cross-checked independently from tracing.
- [ ] Success, error, timeout, retry, batch, and async cases are tested with synthetic data.
- [ ] Retention, backend access controls, and a time-boxed sampling-increase procedure exist for investigations.

**Completion criteria:** Kept traces explain **which request or event** passed through **which module/dependency**, and **which step failed or consumed time**, with reasonable span counts and data volume. Combine tracing with the module graph to verify boundaries, Actuator to inspect the deployed system, and event metrics to measure aggregate behavior—without turning every Java method into a span.
