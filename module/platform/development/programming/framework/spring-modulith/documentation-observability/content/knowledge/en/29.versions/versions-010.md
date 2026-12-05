# Updating Dashboards and Runbooks by Version

## 1. Why Must Framework Upgrades Include Observability Upgrades?

A Spring Boot system may continue serving requests and domain events normally after an upgrade while dashboards lose certain series, module filters return empty results, or runbooks reference changed event recovery APIs. Worse still, dashboards can **keep plotting numbers** while misinterpreting event publication states across versions.

The lesson **Updating Dashboards and Runbooks by Version** belongs to the **Versions** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to document application module boundaries and observe runtime interactions in Spring Boot: the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on turning a version change into a verifiable operational procedure.

After this lesson, you will:

1. Identify the exact combination of Spring Boot, Spring Modulith, Micrometer, tracing bridge, exporter, and collector **actually running**.
2. Establish an **observability contract** per release: metric names, tags, spans, module identifiers, endpoints, and state semantics.
3. Translate compatibility changes into concrete updates across dashboards, alerts, and runbooks.
4. Handle multiple versions running concurrently during rolling deployments without double-counting or dropping data.
5. Verify post-upgrade health: accurate module graphs, accurate event counts, properly recorded listener failures, valid trace links, and executable recovery procedures.

**Core principle:** the application's version is part of its operational context. Never assume metric names, tag sets, event publication completion timing, or recovery APIs remain unchanged across every upgrade.

## 2. Version Layers That Can Alter Signals

Suppose `orders` uses Spring Modulith to publish `OrderCompleted`, and `billing` handles the event to create an invoice projection.

```mermaid
flowchart LR
    A[Spring Boot / application version] --> B[Spring Modulith]
    A --> C[Spring Boot Actuator]
    B --> G[Module graph / event publication registry]
    B --> D[Module observations / event metrics]
    C --> E[Micrometer / tracing bridge]
    D --> E
    E --> F[Exporter / Prometheus / trace collector]
    F --> H[Dashboards / alerts / runbooks]
```

| Layer | What can change | Where to verify |
|---|---|---|
| Spring Boot / Actuator | Auto-configuration, endpoint exposure, naming conventions, security | `/actuator`, `/actuator/metrics`, `/actuator/prometheus` |
| Spring Modulith | Module detection, event lifecycle, registry API, metric conventions, module entry spans | `/actuator/modulith`, publication registry, spans |
| Micrometer / Tracing | `ObservationHandler`, tags, trace context, span attributes, sampling | `MeterRegistry` and tracing exporter |
| Exporter / collector | Metric name conversion, series labels, histograms, resource attributes, relabeling | Raw scrape or OTLP payload |
| Dashboard / Alert | PromQL, legends, filter labels, thresholds, alert routing | Dashboard revision and alert rules |
| Runbook | Failure detection criteria, retry APIs, publication states, rollback steps | Runbook rehearsed on the real version |

If a metric disappears from a dashboard, the root cause could sit at any layer. Start from data inside the application, then inspect the exporter, pipeline, and queries; never guess solely from dependency names.

## 3. Spring Modulith Change Matrix to Track

This table highlights milestones relevant to dashboards and runbooks. In real deployments, always read the release notes for the **exact version** selected by the BOM and its related patches.

| Version range | Key items to watch | Operational consequences |
|---|---|---|
| **1.x** | Event registry typically accessed around completed/incomplete publications, `IncompleteEventPublications`. | Runbooks must not reference 2.x status enums or APIs when runtime is 1.x. |
| **2.0** | Explicit lifecycle `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, `RESUBMITTED`; adds `FailedEventPublications`, `ResubmissionOptions`, completion attempts, and staleness monitor. | Enables state-based backlog dashboards and conditional retry drills. |
| **2.1** | Release notes report adjusted observability infrastructure, improved metric naming/conventions, and reorganized API/Core artifacts. | Compare actual meters/tags/exporters before and after; re-verify old queries. |
| **2.2** | Adds `ABANDONED` for publications whose retries stopped; marking publication completion participates in the listener's transaction **by default**. | Separate `FAILED` and `ABANDONED` alerts; update runbooks and test commit failures. |

Semantic notes:

- `FAILED` means a publication encountered an error and may still need retries per policy; `ABANDONED` (from 2.2) represents a decision to stop retrying. `COMPLETED` indicates successful listener processing.
- Registry states belong to **a target listener's publication**, not HTTP status, the publisher's transaction, or OpenTelemetry span status.
- The 2.x staleness monitor requires configuring appropriate durations. Zero defaults do not automatically flip hung publications to `FAILED`.
- Resubmission APIs do not guarantee exactly-once delivery. Listeners must remain idempotent when events replay or multiple instances process concurrently.
- In 2.2, a log line at the end of the listener method no longer proves the transaction committed; inspect the registry and data after commit.

As of **2026-11-27**, the official **2026-11-19** announcement lists **Spring Modulith 2.2 GA**, alongside patches **2.1.3** and **2.0.10**. These figures illustrate version transitions for this lesson; in production, always verify the latest changelog and compatibility matrix.

## 4. Establishing a Release-Scoped Observability Contract

An **observability contract** documents the signals an application commits to emit, their meaning, and how to verify them. Use it to coordinate dashboard and runbook updates alongside dependency upgrades.

| ID | Source | Meaning | Verification |
|---|---|---|---|
| `OBS-MOD-01` | `GET /actuator/modulith` | Module list and dependencies | `orders`, `billing`, and `EVENT_LISTENER` relationship |
| `OBS-EVT-01` | `module.events.published` if supported by version | Counter of total published domain events | One controlled `publishEvent` increments delta by 1 |
| `OBS-EVT-02` | Module/event-specific counter | Count of published events of a specific type | Do not sum with the overall counter |
| `OBS-REG-01` | Event Publication Registry | Completed, failed, processing, resubmitted, or abandoned | Queries/APIs match version and completion mode |
| `OBS-TRC-01` | Module entry span | Executions entering a module API or listener | Span carries module identifier/method |
| `OBS-TRC-02` | Custom Observation | Latency/outcome of a dedicated business step | One method invocation produces expected measurements |
| `OBS-CTX-01` | Trace context / event ID | Links execution across `@Async` and retries | Verify traces/logs in-process and after restart |

**Important:** several signals are **optional or require custom instrumentation**. The event registry does not automatically provide a Prometheus gauge for `FAILED` counts; backlog panels require explicit registry instrumentation or an operational query source. Without a tracing bridge/exporter, you cannot expect spans in Zipkin/Tempo merely because Observation is enabled.

### 4.1. Sample Metric Contract

```yaml
# Metric documentation, not application.yml.
contractId: OBS-EVT-01
service: order-service
releaseLine: "2.1"
owner: spring-modulith-observability
micrometerName: module.events.published
prometheusName: module_events_published_total # must verify against raw exporter
semantic: "Count of published domain events"
type: counter
requiredMicrometerTags:
  - module.event.type
  - module.identifier
  - module.name
validation: "Publish one OrderCompleted; count delta for matching tags equals 1"
dashboardRevision: modulith-events-v2.1-r3
runbookRevision: event-publication-v2.1-r2
```

The `prometheusName` in the example is valid only if the raw exporter actually emits that name. `/actuator/metrics` uses **Micrometer names**, whereas PromQL uses **exported series names**. Prometheus label keys may be normalized from original tag keys; inspect raw output before writing queries.

### 4.2. Tagging Signals with Version Labels

Include at least `service`, `environment`, `cluster`, and `app_version`/release ID to compare stable versus canary traffic. Add `pod`/`instance` for debugging and `spring_modulith_version` if library-version breakdown is genuinely needed.

These labels can originate from Kubernetes labels or OTLP resource attributes via relabeling pipelines, avoiding stuffing version metadata into every business call. Never use `eventId`, `orderId`, or trace IDs as low-cardinality metric tags because they explode series counts. In tracing backends, `service.version` is an appropriate resource attribute for tracking deployments; exact configuration depends on the exporter/collector.

## 5. Capturing a Baseline Before Upgrading

A reliable upgrade begins by capturing measurements from the currently running release before touching dependencies or dashboards.

### 5.1. Identifying Actual Running Versions

Distinguish **declared versions**, **resolved versions**, and **running versions**:

- Capture dependency trees for Spring Boot, Spring Modulith, Micrometer, and tracing bridges.
- Record image digests, application release IDs, runtime configs, and rollout timestamps.
- Cross-check Prometheus/OTLP exporter, collector, and dashboard versions.
- Read release notes and compatibility matrices for **the entire combination**, especially across Spring Boot / Spring Framework major upgrades.

Example commands learners can run in their own Gradle project:

```bash
./gradlew dependencyInsight \
  --dependency spring-modulith-observability-core \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency micrometer-tracing \
  --configuration runtimeClasspath
```

Do not treat a version line in a build file as sole proof: BOMs or dependency management may resolve a different artifact version.

### 5.2. Capturing Raw Actuator and Metric Exporter Outputs

In an authorized test environment:

```bash
curl -fsS http://localhost:8080/actuator
curl -fsS http://localhost:8080/actuator/modulith
curl -fsS http://localhost:8080/actuator/metrics
curl -fsS http://localhost:8080/actuator/prometheus
```

`/actuator/modulith` requires Modulith Actuator/Insight support. `/actuator/metrics` and `/actuator/prometheus` may not be exposed yet; the Prometheus endpoint also requires the registry dependency. Protect endpoints according to security policy; do not assume every app listens openly on `localhost:8080`.

The baseline should capture:

| Category | What to record | Comparison purpose |
|---|---|---|
| Module graph | Identifiers, base packages, dependencies, and `EVENT_LISTENER` types | Detect shifted module boundaries |
| Metric catalog | Micrometer names, types, tag keys, Prometheus/OTLP names | Catch broken queries |
| Sample measurements | Single-event delta, listener executions, timer counts | Detect double-counting or dropped metrics |
| Trace schema | Span names, resource attributes, module identifiers, parent-child links | Catch missing spans or broken context |
| Registry | Publication counts by supported state, completion mode | Assess backlog and retry semantics |
| Dashboards/rules | Revisions, queries, and thresholds | Plan dashboard/alert updates |
| Runbooks | Version scope, owners, action links, rollback steps | Prevent running wrong-version APIs |

For Counters, compare **deltas or rates over equivalent time windows**. When a process restarts, cumulative counter values reset to 0. Never compare raw cumulative totals of a freshly started pod against a pod running for days.

### 5.3. Module Graphs Have Versions Too

`GET /actuator/modulith` describes the detected application module structure, not all runtime invocations. Condensed payload example:

```json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.acme.orders",
    "dependencies": []
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.acme.billing",
    "dependencies": [
      {"target": "orders", "types": ["EVENT_LISTENER"]}
    ]
  }
}
```

If an upgrade changes module names, boundaries, or dependency types, dashboards filtering by module identifier can go blank even while business logic still runs. Compare against the baseline and determine whether the shift stems from code, module detection configuration, or the framework; never equate "no module span" with "module no longer called."

## 6. Updating Dashboards for Rolling Deployments

During canary or rolling deployments, old and new versions serve traffic simultaneously. Dashboards must let operators compare them without double-counting shared data.

### 6.1. Splitting Queries by Version

Suppose raw exporter verification confirms both versions emit `module_events_published_total` with `service` and `app_version` labels:

```promql
sum by (app_version) (
  rate(module_events_published_total{service="order-service"}[5m])
)
```

This is an illustrative query. It compares **event rate**, unnormalized for traffic share: a canary receiving 5% of requests naturally exhibits a lower rate than stable. If metric names or label keys differ between versions, build separate queries and verify each side individually.

### 6.2. Query Migration Strategy

| Phase | Dashboard | Acceptance criterion |
|---|---|---|
| Pre-upgrade | `events-v1` | Accurately reads old version data |
| Canary | `events-v1` and `events-v2`, or verified compatibility layer | Both releases emit data with zero double-counting |
| Full rollout | `events-v2` primary, `events-v1` kept for reference | New version has full coverage and accurate alerts |
| Post-retention | Retire legacy queries | Historical data for old version no longer needed |

Do not rename every metric back to its legacy name when semantics changed. Do not write `or` queries merging two names while assuming they cannot overlap: PromQL `or` can emit two series whenever label sets differ.

### 6.3. Never Sum Counters with Different Semantics

Spring Modulith provides the aggregate counter `module.events.published` alongside per-module/event-type counters such as `module.events.published.orders.OrderCompleted` when exported under matching conventions. They can reflect **the same publish action from two perspectives**. Never sum both to compute total events.

`module.events.published` counts **emitted events**, not whether every listener succeeded. If two listeners subscribe to one event or one listener retries twice, listener attempt counts can differ from publish counts. Dashboards should plot both metrics with clear, distinct labels and legends.

### 6.4. Six Essential Panel Groups

| Group | Useful panels | Sources/limitations |
|---|---|---|
| Release overview | HTTP throughput, error rate, latency by `app_version` | HTTP server metrics and version labels |
| Architecture | Link to module graph, changed module IDs and dependencies | Modulith Actuator snapshot |
| Event publishing | Event rate by module/type | Verified Modulith event meters |
| Listener processing | Attempts, duration, success/error, and retries | Custom metrics/Observations if provided by app |
| Event backlog | Incomplete, `FAILED`, `ABANDONED`, and publication age | Explicitly instrumented registry data |
| Tracing | Module entry spans, error spans, and `@Async` context | Micrometer Tracing / exporter; subject to sampling |

Place explanatory notes directly on panels so on-call engineers understand the signal source—for example: "Listener attempt count can exceed published-event count during retries"; "`FAILED` differs from `ABANDONED`"; "A missing trace does not prove the listener did not run."

### 6.5. Custom Metric for Listener Error Rates

Suppose the application **explicitly provides** (not a Spring Modulith default) the `app_modulith_listener_attempts_total` counter with `service`, `app_version`, and `outcome` labels. Query for error rate by version:

```promql
sum by (app_version) (
  rate(app_modulith_listener_attempts_total{
    service="order-service", outcome="error"
  }[10m])
)
/
clamp_min(
  sum by (app_version) (
    rate(app_modulith_listener_attempts_total{service="order-service"}[10m])
  ),
  1e-9
)
```

`clamp_min` prevents division by zero, though it does not make near-empty windows statistically reliable. Alerts need an additional minimum-sample condition. For backlog metrics, if `FAILED` is already included inside `incomplete`, **never add them together** as independent publication counts.

## 7. Updating Alerts Alongside Dashboards

Alerts decide who gets paged and what actions they take. Every alert needs an owner, version scope, verified query, and matching-version runbook.

| Alert | Meaning | What to update on upgrade |
|---|---|---|
| `EventPublishMetricsMissing` | Expected metric absent despite matching traffic | Metric name/tags/exposure may have changed |
| `ListenerErrorRateHigh` | Listener error rate exceeds baseline with sufficient samples | Custom observation/metric conventions |
| `PublicationBacklogGrowing` | Pending or aging publications | 1.x vs. 2.x status interpretation |
| `FailedPublicationAgeHigh` | Long-lived `FAILED` publications needing investigation | Retry policy and 2.0+ APIs |
| `AbandonedPublicationsNonZero` | Publications dropped from retries needing business review | Applies only when runtime supports 2.2+ |
| `TraceCoverageDrops` | Abnormal drop in module spans | Instrumentation, sampling, bridge, context |
| `ModuleGraphUnexpectedChange` | Module boundary snapshot shifted unexpectedly | Module discovery, code, and configuration |

Never alert unconditionally on "event rate = 0" for every service: off-peak hours may legitimately produce zero events. Condition alerts on traffic, synthetic events, or time-of-day baselines.

### 7.1. Sample Prometheus Alert Rule

This illustrative rule is **valid only when the application exports the custom metric** `app_modulith_listener_attempts_total` and the labels in the query. The 5% threshold with a minimum of 20 attempts per 10 minutes is an exercise value and must be tuned to SLOs:

```yaml
groups:
  - name: order-service-modulith
    rules:
      - alert: ModulithListenerErrorsElevated
        expr: |
          (
            sum by (service, app_version) (
              increase(app_modulith_listener_attempts_total{outcome="error"}[10m])
            )
            /
            clamp_min(
              sum by (service, app_version) (
                increase(app_modulith_listener_attempts_total[10m])
              ),
              1
            )
          ) > 0.05
          and on(service, app_version)
          sum by (service, app_version) (
            increase(app_modulith_listener_attempts_total[10m])
          ) >= 20
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High listener error rate on {{ $labels.service }}"
          description: "Inspect app_version={{ $labels.app_version }} and the matching runbook."
```

Validate rules with `promtool check rules` when available, and test queries against live data. Valid syntax does not guarantee semantic correctness. Alerts must link to the exact runbook revision matching the `app_version` label.

### 7.2. Interpreting Canary Fluctuations

When error rates rise, inspect in order: canary traffic share, whether counters reset after restart, whether the exporter changed naming, whether attempt counts rose due to retries, whether backlogs grew, and whether logs/traces show real errors. Place deployment markers on dashboards to separate incidents from rollout events.

## 8. Version-Scoped Runbooks

An event recovery runbook must specify supported releases, runtime versions, and registry states. Never apply one blanket "retry all" command across all branches.

### 8.1. Sample Runbook Structure

```markdown
# Runbook: Event publication backlog

Applies to:
- service: order-service
- application releases: 2026.11.x
- Spring Modulith: 2.2.x
- Event Publication Repository: JDBC
- dashboard revision: events-v2.2-r3

Symptoms:
- Accumulated FAILED publications; elevated listener error rate
- or non-zero ABANDONED count (investigate separately)

Preflight:
- verify pod version, data store, and completion mode
- inspect event ID, completion attempts, and downstream health
- cross-check raw metrics, logs, and traces

Actions:
- resolve root cause of failure first
- verify idempotency, transaction state, and operator permissions
- resubmit eligible FAILED publications in small batches
- do not blindly resubmit ABANDONED or PROCESSING
- wait for COMPLETED status and verify business data

Stop / Escalation:
- halt resubmission if duplicate side effects occur or backlog grows
- escalate to orders/billing owners with event IDs and release version
```

This is an operational documentation template, not framework syntax. Class names and operational commands must be verified against the deployed version.

### 8.2. Runbook for a "Blank Dashboard" Incident

```mermaid
flowchart TD
    A[Dashboard missing data] --> B{Actuator /metrics has meter?}
    B -->|No| C[Check auto-configuration and module detection]
    B -->|Yes| D{Raw exporter has series?}
    D -->|No| E[Check exporter, endpoint exposure, naming]
    D -->|Yes| F{Backend receives series?}
    F -->|No| G[Check scrape, collector, and relabeling]
    F -->|Yes| H[Check PromQL, version labels, and dashboard variables]
```

Procedure:

1. Select a pod running the affected version, noting release ID and rollout timestamp.
2. Query `/actuator/metrics` using the actual Micrometer name; if meters register lazily, trigger a synthetic event first.
3. Query `/actuator/prometheus` if using Prometheus; if the raw exporter has series while the dashboard is blank, inspect the pipeline/queries first.
4. Compare names, tags, and module identifiers against the baseline.
5. Edit queries or instrumentation only after identifying which layer dropped the data.
6. After applying a fix, trigger one event, inspect the metric delta, and confirm alerts/dashboards receive data.

### 8.3. Version-Specific Failed Event Runbook

```mermaid
flowchart TD
    S[Incomplete publication detected] --> V{Spring Modulith version?}
    V -->|1.x| O[Check incomplete publications and 1.x APIs]
    V -->|2.0 - 2.1| R[Check PUBLISHED / PROCESSING / FAILED / RESUBMITTED]
    V -->|2.2+| A[Also check ABANDONED and completion transaction]
    O --> C{Root cause fixed and idempotency verified?}
    R --> C
    A --> C
    C -->|No| X[Investigate; do not bulk resubmit]
    C -->|Yes| Y[Pick small batch; monitor attempts and backlog]
    Y --> Z[Verify COMPLETED and business state]
```

Key points to make explicit in the runbook:

- On 2.0+, `FailedEventPublications.resubmit(ResubmissionOptions)` selectively resubmits `FAILED` publications. Verify the exact API of the running release before acting.
- On 2.2+, `ABANDONED` indicates ordinary retries stopped. "Reopening" requires a dedicated business process/approval; never assume a resubmit call for `FAILED` selects `ABANDONED`.
- Starting in 2.2, completion participates in the listener transaction by default. A "finished processing" log line inside the method does not prove the publication reached `COMPLETED`. Verify after commit.
- Never blindly enable `spring.modulith.events.republish-outstanding-events-on-restart=true` to clear backlogs across multiple concurrent instances. Verify concurrency guards, batch/concurrency policies, and idempotency first.
- The staleness monitor does nothing while its configured duration remains zero; overly short durations can falsely flag healthy in-flight work as stale.
- A single event can target multiple listeners; locate the publication for the **target listener** before deciding whether business impact occurred.

### 8.4. Runbook for Broken Trace Links

When users or operators see `billing` module spans detached from `orders` traces:

1. Verify the Micrometer Tracing bridge and exporter are active in the new version.
2. Compare span names, module identifiers, `service.version`, and attributes before/after upgrade; old dashboard filters may no longer match.
3. If the listener runs via `@Async`, verify the **actual executor** and context propagation. With a compatible Spring Framework version, `ContextPropagatingTaskDecorator` can help.
4. Check sampler, collector, and exporter errors; a trace dropped by sampling does not mean the method did not run.
5. Retries occurring **after a restart** can start a new trace; use durable event IDs / correlation IDs in logs and span attributes to stitch attempts together.
6. Confirm the module graph did not shift unexpectedly; the graph captures static dependencies, whereas traces capture runtime executions.

## 9. Dashboard and Runbook Release Workflow

Do not wait until production is upgraded to update dashboards. Dashboards, alerts, and runbooks should ship in the same reviewable change.

### 9.1. Phase A: Analysis

1. Lock old/new versions of JDK, Spring Boot, Spring Modulith, Micrometer, tracing bridge, and exporter. Use resolved dependency versions, not merely declared versions.
2. Read official changelogs for each release line; identify breaking APIs, metric naming, module detection, and event lifecycle changes.
3. Capture a real baseline and flag contracts that no longer hold.
4. Inventory dashboards, alert rules, runbooks, and module graph docs depending on old contracts.
5. Build a mapping table between old and new, distinguishing **name** changes from **semantic** changes.

Sample mapping table:

| Contract | Old version | New version | Action |
|---|---|---|---|
| Event count | Metric emitted by old version | `module.events.published` when emitted by new version | Check raw exporter and update queries |
| Listener errors | `incomplete` or legacy custom metric | `FAILED` / 2.x custom metric | Update labels and backlog definitions |
| Abandoned | No equivalent state supported | `ABANDONED` from 2.2 | Dedicated panel and procedure |
| Completion semantics | Old version's transaction/completion mode | Completion joins listener transaction by default in 2.2 | Test commit failure and update runbook |
| Module entry tracing | Baseline spans/attributes | New version's spans/attributes | Update filters without guessing names |
| Module graph | Old module ID snapshot | New snapshot | Review intentional changes |

### 9.2. Phase B: Updating Artifacts

- Create a new dashboard revision while retaining the old revision for canary.
- Add breakdowns by verified release/`app_version`.
- Replace queries relying on changed metric names, tags, or semantics.
- Never sum legacy and new counters for the same action.
- Update alert rules, alert annotations, dashboard links, and runbooks.
- Include "applies to version," matching retry commands, and rollback branches in runbooks.
- Verify Actuator access controls and event registry operational permissions.

### 9.3. Phase C: Staging Validation

Using one controlled `OrderCompleted`:

1. Publisher emits exactly once and the transaction commits.
2. Module graph contains `orders`, `billing`, and `EVENT_LISTENER` per approved architecture.
3. Publish counter increments by the expected delta under the actual name/tags.
4. Listener succeeds and publication completes; do not equate published count with completed listener count.
5. Force a listener failure; confirm matching registry state and error span/metric if instrumented.
6. Fix the error and run a controlled resubmission; confirm no duplicate business records.
7. Inspect module entry spans, async context propagation, and resource version attributes.
8. Use the new dashboard and runbook themselves to diagnose a simulated incident. If the runbook fails to guide operators to the right decision, the artifact is not ready.

### 9.4. Phase D: Canary / Rolling Deployment

Mandatory items: release markers; dashboards displaying both stable and canary; traffic-normalized rate comparisons; no false alerts from legacy queries; and a rollback plan covering binaries, configuration, and Event Publication Registry schema assessment.

**Note:** an upgrade may change Event Publication Registry schemas or state persistence. If data migrations occurred, rolling back binaries alone can be unsafe. Verify read/write compatibility between coexisting versions, migration ordering, and database rollback feasibility prior to rollout.

### 9.5. Phase E: Post-Full Rollout

- Monitor across at least one representative traffic and error cycle.
- Promote the new dashboard to default while keeping legacy dashboards per retention policy for forensics.
- Tune alert thresholds against the reviewed new baseline.
- Update runbook links in paging/incident routing and run a listener failure drill.
- Record approver, effective date, and retirement date for legacy dashboards/queries.

## 10. Regression Testing the Observability Contract

Do not stop at business unit tests. A Spring Modulith upgrade can alter signals even while external HTTP APIs continue working.

### 10.1. Testing Module Boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application` represents the Spring Boot main class in this example. This test enforces module rules checked by Spring Modulith; it **does not replace** reviewing `/actuator/modulith` snapshots. A technically valid architectural change can still break dashboards filtering by module name.

### 10.2. Testing Delta Meter Principles

Pure Micrometer example separating meter identity from recording counts:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class EventMeterContractExampleTest {

    @Test
    void oneRecordedPublishChangesCounterByOne() {
        try (var registry = new SimpleMeterRegistry()) {
            Counter counter = registry.counter(
                "demo.event.published", "module", "orders");

            double before = counter.count();
            counter.increment(); // One intentional instrumented call.
            double after = counter.count();

            assertEquals(1.0, after - before, 0.00001);
        }
    }
}
```

This is purely **illustrative**; it does not test Spring Modulith's real instrumentation. In integration tests, wire the `MeterRegistry` used by Modulith, publish events via `ApplicationEventPublisher`, and assert the **delta of the live meter** with matching tags. Avoid measurement skew from concurrent tests writing to the registry or incomplete async handlers.

### 10.3. Testing Metrics via Endpoints

An HTTP test can scrape `/actuator/prometheus` and check verified series names and label keys. Since some meters appear only after the first business action, emit a synthetic event before asserting series existence.

Maintain separate "v2.1 metric contract" and "v2.2 metric contract" fixtures when conventions change. Never hardcode one metric name across all releases if the actual exporter changed.

### 10.4. Testing Traces

In integration tests using an in-memory tracing exporter or staging collector, verify:

- A module entry span exists for operations genuinely crossing a module boundary.
- Module identifier and invocation type match the new version's conventions.
- `@Async` listeners link traces appropriately when in-process context propagation is enabled.
- Post-restart retries may create a new trace while event IDs still allow correlation.
- Failed observations record exceptions; when spans exist and instrumentation marks errors, the span shows `ERROR`.
- Do not require every successful span to carry explicit `OK`: OpenTelemetry permits `UNSET` for normal successful operations.

If a span is missing due to sampling, tests must not infer the listener failed to run. Evaluate the runtime registry and business data separately.

## 11. Hands-On Exercise: Upgrading from Spring Modulith 2.1 to 2.2

### 11.1. Context

An application containing `orders` and `billing` currently runs Spring Modulith **2.1.x**, with a durable Event Publication Registry, `/actuator/modulith`, publish metrics, custom listener attempt counters, and tracing.

The team plans to upgrade to **2.2.x** using a compatible BOM. Acting as both application engineer and operator, update dashboards and runbooks to match the new release.

### 11.2. Tasks

1. Capture the module graph, meter names, and raw exporter output before upgrading.
2. Add dashboard version filters separating **published events** from **listener-processed events**.
3. Update runbooks for `ABANDONED`, ensuring abandoned publications are not treated as immediately retryable failures.
4. Test completion inside the listener's transaction in 2.2, especially commit failure cases.
5. Trigger one successful event and one failing listener event; track registry states and traces.
6. Restore dependencies, test a small-batch resubmission, and verify idempotency.
7. Run a two-version canary drill, confirming dashboards neither drop nor double-count series.
8. Verify alert links point to the runbook matching the running version.

### 11.3. Acceptance Evidence

```text
Application release: 2026.11.27-canary.1
Spring Modulith runtime: 2.2.x
Spring Boot / Micrometer: <resolved versions>
Dashboard revision: modulith-events-v2.2-r1
Runbook revision: modulith-recovery-v2.2-r1

Module graph: PASS / FAIL
One-event published counter delta: 1 / ...
Listener error and recovery: PASS / FAIL
FAILED -> resubmit -> COMPLETED: PASS / FAIL
ABANDONED runbook branch: PASS / FAIL
Listener commit semantics: PASS / FAIL
Trace context across @Async: PASS / FAIL
No duplicate legacy/new event counts: PASS / FAIL
Rollback compatibility reviewed: PASS / FAIL
```

This is a **report template**, not executed test output. Attach actual raw metrics, registry state, traces, and dashboard revisions.

## 12. Quick Post-Upgrade Diagnostics

### Blank Dashboard While App Still Serves Requests

Check `/actuator/metrics`, then the raw exporter, and finally PromQL/collectors. A meter may not exist yet if no events fired; trigger a controlled operation. If the raw exporter has series while dashboards are blank, fix queries/labels. If meters are missing inside the app, inspect starters, auto-configuration, module detection, and instrumentation.

### Event Counter Doubles

Check whether the aggregate `module.events.published` counter and per-event-type counters were summed together. Check for manual instrumentation duplicating auto-instrumentation, double scrapes, duplicate publishes, or listener retries. An event ID and publish/attempt logs distinguish real business activity from double-counting.

### `ABANDONED` Appears After Upgrade

On 2.2+, inspect `AbandonPolicy`, retry attempt limits, and individual publications. Never treat `ABANDONED` as `COMPLETED` or auto-silence alerts. Business owners must decide whether to ignore, handle manually, or trigger a dedicated recovery workflow.

### Listener Logs Success Yet Publication Remains Incomplete

Inspect transaction outcome and registry state post-commit. In 2.2, completion joins the listener transaction by default; in-method logs can emit before commit fails. Verify committed side effects and failure metadata.

### Span Loses Parent Across Async Modules

Inspect the actual executor, context propagation, tracing bridge, exporter, sampling, and attribute renames. If a retry runs after restart, a new trace ID is valid; link history via event ID.

### Code Rolled Back Yet Registry Operations Fail

Check schema migrations, API versions, and data compatibility. Never overwrite or delete publications to hide errors without assessing data impact. Runbooks must specify stop conditions and escalation paths.

## 13. Release Sign-Off Checklist

| Criterion | Required evidence |
|---|---|
| Version inventory | Resolved dependencies, image digest, and release ID |
| Changelog mapping | Table of API, metric, trace, and registry state changes |
| Module graph | Snapshot reviewed; module IDs and dependencies accurate |
| Metric contract | Meter names/tags/exported series verified from live build |
| Canary dashboards | Stable and new versions separated with zero double-counting |
| Alert rules | Valid syntax, live data verified, linked to versioned runbooks |
| Tracing | Module entry spans, `@Async` context, and resource version |
| Publication registry | States and APIs handled properly for 1.x / 2.0+ / 2.2+ |
| Retries | Failure, resubmission, idempotency, and commit failure tested |
| Rollback | Schema/data compatibility and concurrent-version support assessed |
| Ownership | Owner, effective date, and dashboard/runbook revision history recorded |

**Lesson completion criteria:** learners can identify which signals changed after an upgrade, update dashboards and runbooks, back changes with test evidence, and explain how rolling deployments, retries, and transaction semantics affect observability.

## 14. References by Release Line

Prefer official documentation for the **exact release line** being deployed. The default `/reference/` URL can move forward over time, so record the verification date and version in your upgrade log.

- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Actuator, module spans, event metrics, and metric tags.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication lifecycle, staleness, resubmission, and abandoned publications.
- [Spring Modulith – 2.1 Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.1/production-ready.html): observability documentation for the 2.1 line.
- [Spring Modulith 2.1 GA, 2026-06-11](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/): observability infrastructure improvements.
- [Spring Modulith 2.2 GA, 2026-11-19](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/): transactional completion and abandoned publications.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `/actuator/metrics`, Prometheus exporter, and meter naming.
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and access control.
- [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): relationship between Observations, Timers/Counters, and spans.
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): resource attributes such as `service.version` and trace attributes.
- [Prometheus – Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): declaring and validating alert rules.

After every upgrade, link the exact changelog in the release ticket, archive metric/trace snapshots, and record which runbook revision applies. Never reuse a 2.2 runbook on a 1.x application without verifying APIs and publication lifecycle behavior.
