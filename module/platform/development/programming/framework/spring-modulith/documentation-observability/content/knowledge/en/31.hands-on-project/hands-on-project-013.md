# Evaluating a Solution by Accuracy, Security, and Overhead

## 1. Lab Objectives

In **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, a Spring Modulith solution typically spans multiple pieces: the application module model, module graph/canvas documentation, Actuator endpoints, event metrics, tracing, and context propagation across threads. In the **Hands-on Project** chapter, the question is not just "is observability turned on?", but also **"is the information accurate, is the data secure, and how much operational overhead does it add?"**

This lesson guides evaluating a solution along three axes:

1. **Accuracy:** how well the graph/canvas reflects source boundaries, which events and listeners metrics accurately capture, and whether traces help reconstruct business journeys.
2. **Security:** whether exposing module structure, logs, metrics, traces, and event records leaks sensitive data or widens access unexpectedly.
3. **Overhead:** how instrumentation increases latency, CPU, memory, GC, telemetry volume, storage, and infrastructure pressure.

**The output of this lab** is an acceptance scorecard containing measured figures, evidence, and a verdict of `PASS`, `CONDITIONAL PASS`, or `FAIL`. Thresholds in the examples are **study assumptions** that must be tuned to your real SLOs/SLAs and resource budgets.

> **Scope distinction:** Spring Modulith supports architectural analysis, documentation, and interaction observability inside a Spring Boot application. The module graph is largely a **static model inferred from code**; event metrics and traces only reveal part of runtime behavior. Never declare an entire solution "correct" from a single evidence source alone.

## 2. Unified Scenario for Evaluation

Assume the `shop` application is a modular monolith with four modules:

| Module | Responsibility | Key contracts/relationships |
|---|---|---|
| `ordering` | Creates orders, publishes `OrderPlaced` after persisting | Publishes domain event for other modules |
| `inventory` | Reserves stock when an order arrives | Listens to `OrderPlaced` |
| `billing` | Issues invoices for valid orders | Listens to `OrderPlaced`; publishes `InvoiceIssued` |
| `notification` | Sends notifications when an invoice is ready | Listens to `InvoiceIssued` |

```mermaid
flowchart LR
    subgraph Business["Business flow (runtime)"]
      O["ordering"] -->|"OrderPlaced"| I["inventory"]
      O -->|"OrderPlaced"| B["billing"]
      B -->|"InvoiceIssued"| N["notification"]
    end
    B -.-> Q["Event Publication Registry if enabled"]
    O -.-> M["Module graph / Actuator"]
    I -.-> T["Metrics & traces"]
    B -.-> T
    N -.-> T
```

**Common confusion about edge direction:** in the module dependency graph, because `inventory` uses the Java type `ordering.OrderPlaced`, the architectural relationship reads **inventory depends on ordering**. In the business event flow, event emission flows **ordering → inventory**. The two diagrams state two different facts; accuracy evaluation must use the right expectation for each view.

Define expected business behavior:

- Creating a valid order successfully triggers accepted or scheduled work in inventory, billing, and notification per design.
- The final invoice must match the order; each `orderId` receives at most one valid invoice, even if a listener is retried.
- When a listener fails, the system must surface the failure/pending state in the right data source, offer recovery, and never falsely report "processed".
- When flows complete, metrics and traces must pinpoint slow or failing steps within documented sampling and context-propagation limits.

## 3. Locking Acceptance Criteria Before Measuring

Upfront criteria prevent mistaking a nice-looking chart for a production-ready solution.

| Axis | Mandatory verification | Example acceptance criterion |
|---|---|---|
| Architecture accuracy | `ApplicationModules.verify()` and approved module/edge list | Zero boundary violations; no missing modules or required business edges |
| Event accuracy | Cross-check business data, event publications, and listener outcomes | Zero lost business outcomes in tests; retries cause zero duplicate side effects |
| Observability accuracy | Metrics carry accurate semantics; traces/context support diagnostics | Distinguishes publish from completion; traces capture full path on sampled requests |
| Endpoint security | Actuator access by role and environment | Outsiders cannot retrieve module topology or detailed metrics |
| Data security | Payloads, tags, logs, spans, exporters, storage | Zero leaked tokens, PII, secrets, or sensitive business fields |
| Operational security | Access controls, TLS, retention, audit | Controls match data sensitivity and organizational policy |
| App overhead | Δ p95/p99, throughput, CPU, memory/GC | Within agreed performance budget |
| Telemetry overhead | Series count, spans/s, bytes/s, storage | Within quota with bounded cardinality |
| Observability resilience | Collector/exporter down, slow exporter | Business flows never fail solely due to telemetry outages |

Example starter budget for practice: p95 latency increases **no more than 10%**, average CPU increases **no more than 5 percentage points**, RSS increases **no more than 15%**, and no critical trace/metric loss from misconfiguration. These are **not Spring Modulith default thresholds**. Latency-sensitive or PII-heavy systems may need tighter budgets.

**Decision rule:** any critical security flaw or major business correctness bug is an **independent FAIL condition**; high accuracy or low overhead scores can never compensate for it.

## 4. Preparing a Reproducible Dataset and Environment

Use the exact same commit, business config, test data, and workload definition across variants under comparison. Record in your test sheet:

| Component | Values to record |
|---|---|
| Source code | Git commit and artifact hash of the build under test |
| Platform | Java/JVM, Spring Boot, Spring Modulith, Micrometer/OTel versions |
| Environment | CPU/RAM limits, container/VM specs, replica count, network zone |
| Data | Order count, success/failure mix, ID uniqueness |
| Workload | Arrival rate/RPS, concurrency, warm-up and steady-state durations |
| Infrastructure | DB, event publication store, broker, collector, exporter |
| Observability | Sampling probability, metric list, histogram buckets, tracing exporter |
| Policy | Actuator AuthN/AuthZ, data masking, TLS, retention, query access |

Prepare at least four independent test scenarios:

1. **Normal:** submit 1,000 valid orders at a steady rate; all listeners expected to succeed.
2. **Failure:** ~5% of events cause `billing` to throw a controlled exception; verify fault detection and publication status.
3. **Slow downstream:** inject artificial latency into `billing` and `notification`; inspect queue/registry backlogs and alerts.
4. **Recovery:** restore the listener and trigger resubmission per supported feature; verify zero duplicate invoices or out-of-policy notifications.

Numbers merely illustrate test set size; verdicts must come from **real measured data**, not assumed percentages.

Evidence collection flow:

```mermaid
flowchart TD
    A["Build + workload + expectations locked"] --> B["Verify module model and business tests"]
    A --> C["Verify endpoint / data / exporter security"]
    A --> D["Benchmark baseline & instrumented"]
    B --> E["Accuracy report"]
    C --> F["Security findings"]
    D --> G["Overhead report"]
    E --> H["Gates & decision"]
    F --> H
    G --> H
```

## 5. Evaluating Module Graph Accuracy

### 5.1. Creating a Reviewed Ground Truth

Before comparing against the auto-generated graph, architecture owners must define the **expected modules** and **expected dependency edges**. Never build ground truth by copying Spring Modulith's own output verbatim, as doing so cannot detect defects.

Example:

| Expected edge in **module dependency graph** | Source evidence |
|---|---|
| `inventory → ordering` | Listener uses `OrderPlaced` type from `ordering` |
| `billing → ordering` | Listener uses `OrderPlaced` type from `ordering` |
| `notification → billing` | Listener uses `InvoiceIssued` type from `billing` |

These are dependency edges from consumers to type-providing modules; business event flows run in the opposite direction. If two components interact purely via HTTP or a broker with payloads lacking explicit Java type references, do not expect the static module graph to invent an edge absent from source.

### 5.2. Automated Boundary Verification

With Spring Modulith core and JUnit, baseline test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks module dependency cycles, unauthorized internal package access, and declared `allowedDependencies` rules. It is a **necessary condition**, not sufficient to prove all expected edges exist. Add explicit assertions or compare the graph against your approved ground truth.

Generate architecture documentation (e.g., with test dependency `spring-modulith-docs`):

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

Generate docs on the exact build/version under test and inspect both raw PlantUML files and rendered images. If differences come purely from layout or `DiagramOptions` filtering, distinguish **presentation** changes from **architectural model** changes.

### 5.3. Measuring Edge Comparison Accuracy

You can compute:

- **True positive (TP):** edge exists in ground truth and is detected by the graph.
- **False positive (FP):** edge appears in the graph yet does not belong in the expected set after review.
- **False negative (FN):** edge is expected yet missing from the graph.

Metrics:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2\,\text{Precision}\,\text{Recall}}
{\text{Precision}+\text{Recall}}
\]

Hypothetical example: the architecture team locks 8 edges; the model reports 7 edges, of which 6 are right, 1 is unexpected, and 2 expected edges are missing. Then:

- Precision = `6/7 ≈ 85.7%`.
- Recall = `6/8 = 75%`.
- F1 = `80%`.

**How to interpret:** precision/recall measures **alignment with an approved expectation set**, not a built-in Spring Modulith quality score. An FP may be a real unintended dependency existing in code; an FN may stem from flawed ground truth or dynamic runtime interactions outside static analysis scope. Review every discrepancy before editing code.

In small graphs, one missing edge shifts percentages sharply; always report the **explicit edge list** alongside TP/FP/FN rather than percentages alone.

## 6. Evaluating Accuracy of Events, Metrics, and Tracing

### 6.1. Distinguishing Four Types of Evidence

| Evidence | What it proves | What it does not prove on its own |
|---|---|---|
| `module.events.published` | Domain event was published through instrumented mechanism | That the listener succeeded |
| Event Publication Registry | Publication to transactional listener was persisted / marked complete, per store/version | That final business state is right in all cases |
| Custom listener metrics | Execution duration and outcome counts recorded by code | That the outer transaction commit always succeeded |
| Trace/span | Certain calls were observed on instrumented paths within sampling bounds | That all events occurred when sampling < 100% |
| Business data | Invoices/orders/inventory reached expected state | Root cause of slowdowns/failures without telemetry |

Spring Modulith docs describe `module.events.published` and per-event-type counters. These are **event publication counters**; to measure backlogs, listener failure rates, or business completion latency, add appropriate data sources. Never label custom-written metrics as "default Spring Modulith metrics".

### 6.2. Event Verification Table Against Business Data

| Scenario | Expected per contract | What to cross-check |
|---|---|---|
| Valid `OrderPlaced` | Inventory and billing handle properly; single invoice | Orders, inventory, invoices tables, listener status |
| Billing throws exception | Invoice not confirmed, error surfaced | Exception, registry outstanding/failed, error metric |
| Slow notification | End-to-end latency rises; publish may still succeed | Listener latency, publication age, business state |
| Retry/resubmit | Recovery works; side effects not duplicated | Attempt counts, invoice uniqueness, idempotency |
| App restarts mid-handling | Pending state recovers per design | Registry store, recovery logs, post-restart processing |
| No new events | Throughput metric can validly be 0 | `up`/freshness, avoid false alerts on idle periods |

When using `@ApplicationModuleListener` and the Event Publication Registry, one domain event can spawn multiple publications for multiple listeners. Thus total `incomplete publications` is **not synonymous** with domain event count or unprocessed order count.

### 6.3. Measuring Telemetry Coverage and Semantic Correctness

Evaluate each test flow in two layers:

- **Instrumentation coverage:** how many required modules/event types and processing segments emit the right metrics/spans? For example, `3/3` critical listeners have duration metrics, while `2/3` have failure metrics means one is missing.
- **Semantic accuracy:** does the counter increment once per handler invocation, does the timer wrap the exact boundary, does `success` mean method return vs. committed transaction, and are event timestamps captured accurately?

With tracing sampled below 100%, **never divide trace count by order count** and conclude events were lost. Verify trace accuracy using explicitly sampled requests in controlled sampling tests; verify business outcomes independently of the tracing system.

If async listeners lose trace context, you may need `spring.task.execution.propagate-context` for auto-configured executors or `ContextPropagatingTaskDecorator` for custom executors, depending on Spring Boot version and runtime setup. Successful trace context propagation is an explicit verification condition, not something to infer merely because spans exist.

## 7. Security: Mapping the Attack Surface Before Enabling Observability

A module observability solution can expose details that business APIs never reveal. Build a minimal threat model:

| Surface | Potentially exposed data | Controls |
|---|---|---|
| `/actuator/modulith` | Module names, Java packages, internal dependencies | Expose only on management network, authN and authZ |
| `/actuator/metrics`, `/actuator/prometheus` | Business names, gauges, and tags hinting at transaction flows | Dedicated monitoring roles; filter or minimize sensitive tags |
| Trace exporter/collector/UI | URLs, parameters, IDs, exception messages, sometimes headers/payloads | Mask/sanitize, TLS, RBAC, data minimization |
| Logs | Stack traces, event payloads, tokens, personal data | Redaction, log classification, retention, access audit |
| Event Publication Registry | Event payloads and processing status, potentially containing PII | Least-privilege DB grants, encryption, TTL and purging |
| Telemetry storage | Operational trails and metadata across days | Retention, per-environment/tenant RBAC, export policies |
| CI artifacts | Graph JSON, module canvases, infrastructure reports | Private artifacts; never push internal topology to public repos |

**Mandatory security gate:** monitoring endpoints need protection independent of simply "exposing the endpoint". Example:

```yaml
# Illustrative configuration for an internal evaluation environment.
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  endpoint:
    health:
      show-details: when_authorized
```

A dedicated management port separates network interfaces, yet **does not enable authentication by itself**. You need Spring Security or equivalent controls at a gateway/sidecar/network policy, restricting source IPs and service accounts. For `/actuator/health`, `show-details: when_authorized` only works when `roles`/authorization rules are properly configured.

In production, expose only endpoints actually needed. Never open `env`, `configprops`, `heapdump`, `logfile`, or `threaddump` to external users; they pose high information-disclosure risk. If using an external trace UI, audit access controls on both the UI and exporter separately.

## 8. Hands-on Security Testing

### 8.1. Role-Based Access Verification

Test with three user classes:

1. **Anonymous/Internet client:** cannot read module graphs or detailed metrics.
2. **Authenticated business user:** can call business APIs but has no default access to internal telemetry.
3. **Authorized monitoring service / on-call:** can access only required endpoints and datasets.

Example status-code check on the management port in a **test environment**:

```bash
# 401/403, or connection blocked from unauthorized networks,
# are all valid outcomes depending on your defense layer.
curl -sS -o /dev/null -w '%{http_code}\n' \
  http://localhost:9001/actuator/modulith

curl -sS -o /dev/null -w '%{http_code}\n' \
  http://localhost:9001/actuator/prometheus
```

When testing from the authorized monitoring network with valid credentials, expect valid payloads; never disable security wholesale just to make a metric scraper work. Also test cross-environment isolation: staging tokens must not read production telemetry.

### 8.2. Sensitive Data Canary Testing

Publish a test event containing distinctive synthetic canary values (never real PII) and search for traces across logs, metrics, spans, dashboards, the registry, and CI reports. Pick a canary set like:

```text
customerEmail = "probe@example.invalid"
accessToken = "test-secret-never-export"
orderId = "test-order-0001"
```

Evaluation criteria:

- `accessToken` **never appears** in logs, metrics, traces, or unauthorized exports.
- Email and `orderId` do not become **high-cardinality metric labels**; if needed for log/trace correlation, follow data-governance and access policies.
- If events are persisted in the publication registry, storage location, read permissions, and retention TTL are controlled.
- Exception messages and stack traces do not accidentally print full sensitive event payloads.
- Keys/credentials for collectors, databases, and tracing exporters come from secret management, never committed source/config.

**Note:** masking in logs does not mean masking in traces or metrics. Verify each pipeline separately.

## 9. Designing Controlled Overhead Measurements

Telemetry always consumes resources: CPU, heap, network, storage, and processing time. No single universal overhead figure applies to every JVM and workload; OpenTelemetry docs recommend measuring directly in your target environment.

### 9.1. Configurations to Compare

| Variant | Contents | Purpose |
|---|---|---|
| **A — baseline** | Working app without the extra instrumentation being evaluated | Baseline p95/p99, throughput, CPU, RAM |
| **B — module metadata + metrics** | Spring Modulith Insight/Actuator + metrics exporter enabled; tracing exporter off or sampling 0 per version | Measure overhead of metrics, metadata, and exporter |
| **C — B + tracing sampling** | Add tracing at e.g. 10% probability, context propagation, and collector | Measure incremental cost of traces and context propagation |
| **D — C + high sampling** | 100% sampling in a controlled load test | Find empirical upper bound and stress-test exporter |

**Control-variable warning:** if moving from A to B also **enables the Event Publication Registry**, the change is no longer purely observability; the registry adds DB I/O and event persistence/recovery semantics. Run a **separate benchmark pair** ("with registry / without registry") to isolate registry cost. Never attribute all overhead to tracing while simultaneously changing event persistence.

Across A/B/C/D, hold replica counts, DB config, JVM heap, JIT warm-up, business code, input datasets, traffic patterns, and network topology constant. Vary only instrumentation/sampling as planned.

### 9.2. Running Reliable Benchmarks

A practical procedure:

1. Warm up the JVM to eliminate JIT compilation, connection pool cold-start, and cache effects; define a fixed warm-up duration before recording numbers.
2. Drive steady load with tools like k6, Gatling, or JMeter. Test at least three load levels: low, normal operating load, and expected peak.
3. Measure at least 10–15 minutes of steady state per load level; for apps with batch cycles, measure long enough to cover a full cycle.
4. Alternate A/B/C/D runs multiple times or randomize order to reduce environmental drift; never compare a morning A run against a peak-hour D run.
5. Record raw numbers, confidence intervals, or run-to-run variance; track p95/p99 latency alongside throughput and error rate.
6. Repeat while throttling/disconnecting the collector to test backpressure, retry queues, dropped telemetry, and impact on business flows.
7. Pin config files and metadata per run to avoid comparing mismatched builds.

Durations and run counts above are **practical guidelines**, not rigid standards for all systems. If p99 fluctuates wildly, extend measurement windows or increase sample sizes.

## 10. Overhead Metrics and Calculations

Measure cost simultaneously **on the application** and **on the observability stack**.

| Metric | Source | How to interpret |
|---|---|---|
| RPS/throughput | Load generator, business counters | Lower throughput at constant concurrency signals rising overhead |
| p50/p95/p99 latency | Load generator and business timers | Tail latency matters more than mean alone |
| Error/timeout rate | Request and listener outcomes | Instrumentation must not raise business error rates |
| CPU usage | Container/JVM/host metrics | Distinguish CPU %, percentage points, and relative delta |
| Heap/RSS, GC pause | JVM, container metrics | Histograms, span buffers, and high cardinality raise RAM usage |
| Span throughput | Tracer/exporter/collector | Spans/s and bytes/s forecast ingestion load |
| Time-series cardinality | Prometheus/TSDB | Series count grows multiplicatively with label combinations |
| Export queue and dropped spans | Collector/exporter | Resilience when backends slow down |
| Registry I/O | DB latency, query/transaction rate | With publication store enabled, separate persistence cost from metrics/tracing |

Relative change formulas:

\[
\Delta_{\mathrm{latency}}(\%)=
\frac{p95_{\mathrm{instrumented}}-p95_{\mathrm{baseline}}}
{p95_{\mathrm{baseline}}}\times 100
\]

\[
\Delta_{\mathrm{throughput}}(\%)=
\frac{RPS_{\mathrm{instrumented}}-RPS_{\mathrm{baseline}}}
{RPS_{\mathrm{baseline}}}\times 100
\]

\[
\Delta_{\mathrm{RSS}}(\%)=
\frac{RSS_{\mathrm{instrumented}}-RSS_{\mathrm{baseline}}}
{RSS_{\mathrm{baseline}}}\times 100
\]

**Hypothetical** example under identical workload:

| Metric | A: baseline | C: metrics + 10% tracing | Change |
|---|---:|---:|---:|
| p95 latency | 180 ms | 198 ms | +10.0% |
| p99 latency | 410 ms | 455 ms | +11.0% |
| Average CPU | 70% | 75% | +5 **percentage points** (≈ +7.1% relative) |
| RSS | 600 MiB | 660 MiB | +10.0% |
| Max sustainable throughput | 500 RPS | 475 RPS | -5.0% |

Do not treat this table as real benchmark output. It illustrates the math: if the budget caps p95 growth at **≤ 10%**, variant C sits right on the boundary; inspect variance and other metrics before deciding.

### Do Not Let Metrics Create Unbounded Cost

Suppose 8 modules × 12 event types × 3 outcomes × 5 replicas = **1,440 time-series combinations** before adding extra labels, histogram buckets, or exporter tags. Attaching a random `orderId` per request scales cardinality with order count and can overwhelm the TSDB. Conventions:

- Restrict metric tags to `module`, `event`, `outcome`, `environment`, and a few bounded dimensions.
- Never put customer IDs, emails, request IDs, or event UUIDs into metric labels.
- Enable histograms only on durations tied to SLOs; bound bucket counts and dimensions.
- Choose trace sampling per investigative need and budget; for rare errors, use targeted error-observability strategies instead of blindly cranking sampling up/down.
- Cap exporter batch/queue sizes and test application behavior when collectors stop responding.

## 11. Example Observability Config for Benchmarking

Use the exact same compatible Spring Boot and Spring Modulith BOM across all variants. Example Gradle dependencies for enabling observability with Actuator and Prometheus:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-docs")
}
```

To export traces to a backend, add the tracing bridge and exporter matching your **Spring Boot release line**; `spring-modulith-starter-insight` alone is not enough to ship traces to a specific backend. Avoid mixing incompatible bridges/exporters.

Illustrative config for a secured benchmark environment:

```yaml
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
  tracing:
    sampling:
      probability: 0.10

spring:
  task:
    execution:
      propagate-context: true
```

Meaning:

- `management.tracing.sampling.probability` adjusts trace sampling rate in compatible stacks; it **does not reduce business event counts** and must never be used directly to estimate listener success rates.
- `spring.task.execution.propagate-context` applies when Spring Boot auto-configures a supported executor; for custom-declared executors, you may need `ContextPropagatingTaskDecorator`. Setting the property does not guarantee every async/broker path propagates context automatically.
- `management.server.port` separates the management port; security policies are still needed to protect it.
- When changing sampling probability, record the version and restart/reload per supported mechanism; verify via live spans since tracing backends may apply secondary sampling.

## 12. Testing Observability Impact During Failures

Normal-state overhead is only half the story. Verify whether the solution keeps business flows healthy when telemetry breaks.

| Simulated failure | What to measure | Evaluation criteria |
|---|---|---|
| Collector temporarily unreachable | Latency, error rate, exporter queue/drops, memory | Business flows stay within SLO; telemetry does not exhaust resources |
| Trace backend responds slowly | Threads, CPU, queue size, network timeouts | Never blocks business requests/threads beyond budget |
| Frequent Prometheus scraping | CPU and metrics endpoint latency | Scraping never triggers heavy per-request DB queries |
| Continuous metric tag growth | Active meter count, TSDB series, RSS | Cardinality caps and dynamic-tag guards hold |
| Registry datastore error | Publish/commit behavior, event durability, retries | App responds per contract; never falsely marks success |
| App restarts mid-event handling | Outstanding publications, business state | Recovers per store/version semantics; zero duplicate side effects |
| Lost trace context across `@Async` | Correlation, trace/span linkage | Isolated via tests, not mistaken for lost events |

Distinguish **telemetry exporter failures** from **event publication registry failures**: metrics/trace exporters should generally never become synchronous blocking dependencies for business logic, whereas the registry can participate in transactions/delivery guarantees, meaning registry failures directly impact business contracts and require explicit design decisions.

During tests, never generate destructive load against or shut down live production systems. Use sandboxes, chaos proxies, or test doubles with synthetic data.

## 13. Building an Evidence-Backed Evaluation Matrix

Example scorecard for an acceptance review:

| ID | Axis | Criterion | Evidence | Result |
|---|---|---|---|---|
| A1 | Accuracy | `verify()` PASS and modules/edges match ground truth | Test output, JSON graph, reviewed diff | PASS / FAIL |
| A2 | Accuracy | Normal/failure/retry events produce accurate business state | DB assertions, registry status | PASS / FAIL |
| A3 | Accuracy | Metrics/traces have accurate semantics and correlation | Prometheus samples, sanitized trace IDs | PASS / FAIL |
| S1 | Security | Internal endpoints not public | HTTP 401/403, network policies, RBAC audit | PASS / FAIL |
| S2 | Security | Zero secret/PII leaks; proper retention and data controls | Canary audit, log/trace/storage review | PASS / FAIL |
| S3 | Security | Proper exporter/TLS and secret management | Config/traffic policy review | PASS / FAIL |
| O1 | Overhead | p95/p99 and throughput within budget | A/B/C load tests under identical conditions | PASS / FAIL |
| O2 | Overhead | CPU/RSS/GC within budget | Container and JVM metrics | PASS / FAIL |
| O3 | Overhead | Stable under exporter/cardinality/collector outages | Collector telemetry, fault injection | PASS / FAIL |

Record **actual measured figures** alongside pass/fail: `"p95 190 ms vs. 180 ms baseline (+5.6%)"` is far more verifiable than `"low overhead"`. Link each cell to an artifact/build ID, owner, and measurement date.

### Decision Model

Apply hard gates before computing any composite score:

1. **Security gate:** zero unresolved high/critical findings without formal risk acceptance; access controls and data masking verified.
2. **Correctness gate:** zero business outcome errors or severe boundary violations; mandatory tests PASS.
3. **Overhead gate:** within p95/p99, error rate, and CPU/memory budgets, or approved mitigation plan before rollout.

Only after clearing all hard gates should you compute a composite score (if ranking multiple options). Example weights **50% Accuracy – 30% Security – 20% Overhead**, scoring each axis 0–100 via an explicit rubric:

\[
\text{Score}=0.5A+0.3S+0.2O
\]

If `A=90`, `S=100`, and `O=80`, the score is `91`. Yet **91 points cannot rescue a solution** if a secret leaks or event retries issue duplicate invoices. Hard gates always hold veto power.

Recommended verdict categories:

- **PASS:** hard gates cleared; measurements and docs sufficient for planned rollout.
- **CONDITIONAL PASS:** zero blocking issues, with approved remediation items, owners, and deadlines; roll out only within controlled scope.
- **FAIL:** missing critical evidence, failed hard gate, or overhead exceeds budget with no mitigation plan.

## 14. Common Evaluation Misconceptions

**"`ApplicationModules.verify()` passes, so the graph is 100% accurate."** `verify()` checks whether existing dependencies violate rules. It does not know every edge the architecture team expects, nor does it detect all dynamic runtime interactions. Maintain an approved architectural baseline and explicit tests.

**"The `module.events.published` counter incremented, so the event was processed."** This counter measures publishing; the listener may still be pending, running, or failing. Cross-check the registry, handler outcomes, and business state.

**"A trace exists for one run, so the entire flow is observable."** Sampling, context propagation, and instrumentation coverage determine which spans appear. Some async steps may spawn separate traces or emit no spans.

**"No PII in logs means security is done."** Traces, metric tags, the registry database, exception messages, collectors, and CI artifacts are independent leak vectors.

**"A separate Actuator port is enough security."** A separate port only isolates the network binding. You still need authentication, authorization, network policies, TLS, and endpoint restrictions.

**"Overhead is just a few extra milliseconds."** CPU, memory, GC, network, storage, cardinality, registry queries, and collector stalls can impact systems far more than mean response latency.

**"100% sampling gives the highest accuracy."** Higher sampling captures more traces yet consumes resources and can overwhelm exporters/collectors. Verify business outcomes from authoritative state; treat tracing as a budgeted diagnostic tool.

**"No metrics means no errors."** A series may be absent due to zero traffic, a dead exporter, or stale snapshots. Use freshness checks, `up`, and tests that distinguish "zero events" from "lost monitoring".

## 15. End-to-End Practice Plan to Acceptance

### Phase 1 — Lock Expected Behavior

1. List modules, public APIs, event contracts, and expected dependency edges; separate the static graph from event flows.
2. Lock test data, success/failure states, idempotency rules, and retry semantics.
3. Define business SLOs (e.g., time to invoice), security policies, and overhead budgets.

### Phase 2 — Gather Accuracy Evidence

1. Run `ApplicationModules.of(ShopApplication.class).verify()` and generate graphs/module canvases.
2. Compare `/actuator/modulith` JSON against source and ground truth on the running version.
3. Run normal, failure, slow, and recovery scenarios; cross-check DB, registry, and listener metrics.
4. Verify trace/context propagation on selected flows; explicitly document sampling rates.

### Phase 3 — Verify Security

1. Test Actuator access from anonymous, business user, and monitoring accounts.
2. Fire canary events with synthetic data; audit logs, metrics, traces, registry, and exporters.
3. Review TLS, RBAC, retention, secrets, artifact sharing, and staging/production isolation.
4. Log findings with severity, owner, fix, and retest evidence.

### Phase 4 — Measure Controlled Overhead

1. Lock benchmark variants A/B/C/D, recording versions/dependencies and run durations.
2. Warm up, drive steady load, and run multiple iterations per load tier; measure p95/p99, RPS, CPU/RSS/GC.
3. Record series counts, spans/s, bytes/s, queues/drops; observe behavior when the collector goes down.
4. Isolate Event Publication Registry cost if persistence semantics changed.
5. Compute deltas against baseline and budget; archive raw data and charts.

### Phase 5 — Make the Decision

Produce the report:

```text
Solution: shop-modulith-observability
Build: <commit/hash>       Environment: <profile/cluster>
Spring Boot: <version>     Spring Modulith: <version>

ACCURACY:
  module boundary tests: <pass/fail>
  expected edges TP/FP/FN: <numbers>
  event correctness / idempotency: <evidence>
  trace coverage & context propagation: <evidence>

SECURITY:
  Actuator access: <evidence>
  sensitive data canary: <evidence>
  exporter/storage RBAC & retention: <evidence>

OVERHEAD:
  p95/p99 delta: <measured %>
  RPS delta: <measured %>
  CPU/RSS/GC delta: <measured values>
  telemetry ingest/cardinality: <measured values>
  collector failure test: <result>

GATES: Accuracy <...>; Security <...>; Overhead <...>
DECISION: PASS / CONDITIONAL PASS / FAIL
OWNER / ACTIONS / RE-TEST: <...>
```

Never fill these fields with guessed numbers. Whenever data is insufficient for a verdict, write `NOT MEASURED` and require the corresponding test.

## 16. Solution Acceptance Checklist

- [ ] Ground truth exists for modules and dependencies, reviewed independently of auto-generated graphs.
- [ ] `verify()` passes and required/forbidden edges are explicitly checked; dependency direction is not confused with event flow.
- [ ] Event correctness is verified against business state, not solely publication counters or traces.
- [ ] Failure, delay, retry, restart, and idempotency tests align with real registry/broker mechanics.
- [ ] Metrics carry accurate semantics, low-cardinality tags, clear units, and reliable data sources.
- [ ] Tracing/context propagation is verified under documented sampling; missing traces are not misread.
- [ ] Actuator endpoints and observability UIs are protected by network, authentication, and authorization controls.
- [ ] Zero unauthorized secrets/PII appear in logs, metrics, traces, registry, dashboards, or CI artifacts.
- [ ] TLS, retention, auditing, secret management, and collector/storage access controls are in place.
- [ ] Baseline vs. instrumented benchmarks run under identical workload/environment using p95/p99, throughput, CPU, and RSS/GC.
- [ ] Ingest/cardinality figures and collector/exporter outage tests are recorded.
- [ ] Event Publication Registry cost is isolated from instrumentation cost where applicable.
- [ ] Acceptance thresholds are agreed upfront; correctness and security hard gates hold veto power.
- [ ] Report archives evidence, commit/version, real measurements, owner, remediation items, and rollout decision.

### References

- [Spring Modulith — Fundamentals and Application Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Production-ready Features, Actuator, Metrics, Tracing](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — Working with Application Events, Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Boot — Actuator Endpoints and Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer — Observations, Metrics, and Tracing](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Performance Overhead of the Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/performance/)
- [Prometheus — Instrumentation and Naming Best Practices](https://prometheus.io/docs/practices/instrumentation/)
