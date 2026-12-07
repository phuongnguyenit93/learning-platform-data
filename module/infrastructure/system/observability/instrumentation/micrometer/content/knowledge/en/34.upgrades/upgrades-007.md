# Partial Rollouts with Ground-Truth Comparison and Rollback Plans

## Why Upgrade in Stages?

Upgrading Micrometer, Spring Boot, a registry, or an exporter can change how an application creates meters, normalizes names, attaches tags, records histograms, and sends data. A change that compiles cleanly can still cause dashboards to lose series, alerts to shift thresholds, the Collector to reject payloads, or pre- and post-upgrade metrics to diverge semantically.

Staged rollouts surface discrepancies on a small blast radius before impacting the entire service. Every stage requires ground-truth comparison data, promotion criteria, and rollback triggers. Control/ground-truth data can be a test workload with known outcomes, an event ledger/database, traffic from the currently running version, or a stable group of control instances.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Java applications use `Counter`, `Gauge`, `Timer`, `DistributionSummary`, and controlled tags, integrate with Spring Boot, and export metrics to monitoring systems. Therefore, upgrades must verify both in-process instrumentation and the export pipeline while preserving interpretability in dashboards and SLOs.

A safe workflow typically consists of:

1. Inventory versions, meter contracts, and consumers.
2. Capture a baseline together with ground-truth data.
3. Verify compatibility and run tests in staging.
4. Release a canary to a small fraction of traffic.
5. Compare the new version against the control group and ground truth.
6. Gradually increase rollout percentage through verification gates.
7. Migrate dashboards, alerts, and consumers if the schema changed.
8. Keep prior artifacts/configs ready and roll back if thresholds are breached.

Never treat successful application startup as sufficient proof that an upgrade succeeded. You must prove the metrics remain accurate and operators can still read them.

## Upgrade Scope and Dependent Components

### Inventory the Entire Telemetry Chain

Before modifying dependencies, document every participating component:

| Component | Information to inventory | Upgrade risk |
|---|---|---|
| Java runtime | JDK version, vendor, JVM flags | API/runtime incompatibility |
| Spring Boot | Version, dependency management | Changes to auto-configuration and properties |
| Micrometer core | Actually resolved version | APIs, meter behavior, Observation |
| Registry | Prometheus, OTLP, or other registry | Naming, temporality, histograms, export |
| Instrumentation | HTTP, JDBC, cache, executor, custom binders | Renamed meters or changed binding conditions |
| AOP/Observation | `TimedAspect`, `CountedAspect`, handlers, conventions | Annotations or contexts no longer processed as before |
| OpenTelemetry Collector | Receivers, processors, exporters, pipelines | Incompatible payloads or configurations |
| Backend | Prometheus, metrics backend, retention | Changes in queries, aggregation, and ingestion |
| Consumers | Dashboards, alerts, SLOs, recording rules, scripts | Lost series or shifted semantics |

Do not inspect only the versions declared in the build file. Inspect the resolved dependencies to detect Micrometer versions overridden or pulled in by other libraries.

### Let Spring Boot Manage Compatible Versions

When using Spring Boot dependency management, let Boot's BOM manage the Micrometer versions tested alongside that platform. Do not arbitrarily bump Micrometer core or registries to a different version while staying on an older Boot release.

Example Gradle setup using the Spring Boot plugin and dependency management:

~~~kotlin
plugins {
    id("org.springframework.boot") version "<boot-version>"
    id("io.spring.dependency-management") version "<dependency-management-version>"
    java
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Placeholders must be replaced with the versions chosen in the upgrade plan. With Maven, use the corresponding Spring Boot parent or BOM. If an independent Micrometer override is necessary, document the reason, dependency compatibility matrix, and test evidence; never allow accidental overrides via transitive dependencies.

Use dependency insight/tree to verify resolved versions. Gradle example:

~~~powershell
.\gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
.\gradlew dependencyInsight --dependency micrometer-registry-prometheus --configuration runtimeClasspath
~~~

Save the output in the upgrade record to compare against the previous baseline. Do not rely on a version listed in a build file if actual dependency resolution differs.

### Build a Compatibility Matrix

Document the verified combination before rollout:

| Component | Currently running | Target version | Mandatory checks |
|---|---|---|---|
| JDK | Current version | Target version | Startup, GC, runtime compatibility |
| Spring Boot | Current version | Target version | Auto-configuration, properties, Actuator |
| Micrometer core | Currently resolved version | Boot-managed or tested override | APIs, meter semantics, Observation |
| Registry | Current version | Compatible version | Naming, histograms, temporality, scrape/export |
| Collector | Current config | Target config/version | Receivers, processors, exporters |
| Backend | Current state | Current state or upgraded version | Ingestion and queries |
| Dashboard/alert | Current queries | Compatible queries | Before/after results |

You do not have to upgrade every component simultaneously. Upgrading Boot, Micrometer, Collector, and backend in one step makes diagnosing discrepancies difficult. Separate changes according to compatibility and per-layer rollback capability.

## Freeze the Metric Contract Before Upgrading

### Record the Catalog of Critical Meters

Select operationally or business-critical meters and document:

- Micrometer name and exported backend name.
- Meter type: Counter, Gauge, Timer, DistributionSummary, or Function meter.
- Unit and conversion rules.
- Event that increments the meter or start/stop boundaries of the Timer.
- Tag keys, allow-lists, and expected cardinality.
- Histogram buckets, SLO boundaries, percentiles, and expiry if any.
- Resource attributes such as `service.name`, `service.version`, `environment`.
- Owner, dashboards, alerts, SLOs, and active queries.
- Meter origin: auto-configuration, `MeterBinder`, `Observation`, AOP, or direct code.

This serves as the contract for verification. A meter named `orders.completed` must continue counting the same event type after upgrading. If the new version shifts recording from "request received" to "transaction committed," that is a semantic change even though the meter name stayed identical.

### Classify Changes

| Change type | Example | Compatibility level |
|---|---|---|
| Contract unchanged | Patch dependency bump keeping name, tags, unit, semantics | Usually easy to compare; still requires verification |
| Export format change | Different naming convention or exposition format | Consumers may need updates |
| Finite dimension added | Adding `outcome` tag with a small allow-list | Raises cardinality; queries may need adjustment |
| Histogram changed | Adding/removing buckets or changing SLO boundaries | Pre/post distributions hard to compare directly |
| Semantics changed | Counting completions instead of attempts | Breaking change |
| Name or unit changed | Renaming `orders.processing` to `orders.processing.duration` | Consumers require migration |
| Temporality changed | Cumulative to delta or vice versa | Queries/aggregations must match |

Do not bundle everything into a single "version upgrade" change. Separate dependency upgrades, instrumentation refactors, and metric schema migrations into independently reviewable changes whenever the plan allows.

## Establish a Baseline and Ground-Truth Data

### Production Baseline

Before deploying, capture a baseline from the running version over a representative period. Include both peak hours and low-traffic intervals if behavior differs between them.

Groups to record:

- Request rate and business throughput.
- Error rate by outcome/status.
- p50, p95, p99 latencies of key operations.
- Queue depth, active workers, active/pending connection pools.
- JVM memory, GC pauses, CPU, and thread counts.
- Meter counts, series counts, and cardinality per service.
- Scrape/export duration, payload size, and exporter errors.
- Target/Collector/backend health and data latency.

Save the time window, instance count, traffic volume, application version, registry configuration, and dashboard queries. Without this context, baseline numbers cannot be fairly compared with the canary.

### Independent Ground-Truth Data

Do not compare the new version's metrics only against the old version's metrics. Both could suffer from the same business bug or use the same flawed definition.

Choose an independent source suited to each meter:

| Meter | Ground-truth source |
|---|---|
| `orders.completed` | Count of unique committed orders in the database/event ledger |
| `payments.failed` | Attempt ledger or failed events matching exact semantics |
| `http.server.requests` | Access logs/load generator and actual requests received by the server |
| `orders.processing` Timer | Traces/test harness measuring the exact same operation boundary |
| `jobs.queue.depth` Gauge | Snapshot from the actual queue taken close to scrape time |
| `payload` DistributionSummary | Payload dataset with known sizes |
| `executor.active` | Worker/executor state at the same point in time |

If the metric counts attempts, the ground-truth source must also count attempts; if the metric counts business completions, the ground-truth source must count unique business outcomes. Never force two semantically different quantities to match.

### Deterministic Staging Workload

Prepare a workload with known counts and outcomes, for example:

| Scenario | Input | Expected outcome |
|---|---:|---:|
| Valid orders | 700 | 700 orders committed |
| Validation rejected | 150 | 150 rejected, not committed |
| Dependency failure | 100 | 100 failed attempts |
| Client timeout | 50 | Verify separately whether the server continued processing |
| Total | 1,000 | 1,000 requests sent |

Attach a run ID to the dataset, logs, or test report for querying results. Do not insert a unique run ID into production metric tags solely for comparison. Isolate registries or test environments if separate runs must be kept distinct.

Split the test into baseline, warm-up, load, drain, and snapshot phases. Wait for transactions, queues, registry steps, exporters, and scrapes to complete before finalizing numbers. A client timeout does not prove the server aborted processing; check server-side ground truth.

## Pre-Deployment Testing

### Instrumentation Unit Tests

Use `SimpleMeterRegistry` to test recording logic:

- Counters increment the exact number of times.
- Timer counts and total times match deterministic durations.
- Gauges read the right source state and retain strong references.
- DistributionSummaries record exact counts/total amounts.
- Tags and `MeterFilter` adhere to allow-lists.
- Meter counts do not grow with request IDs or dynamic data.

Create an isolated registry per test so counts do not leak between tests. These tests verify in-process instrumentation, not exporter functionality.

### Spring Boot Integration Tests

Boot a real `ApplicationContext` to verify:

- Dependencies and auto-configuration.
- Required JVM, HTTP, DataSource, cache, or executor binders.
- `management.metrics.enable` and `MeterFilter`.
- `ObservationRegistry`, `ObservationHandler`, and conventions.
- `TimedAspect`/`CountedAspect` and proxies when annotations are used.
- Actuator metrics or Prometheus endpoint exposed properly.
- The injected registry is the same registry used by the exporter.

With AOP, invoke beans through the Spring context; do not instantiate with `new` when testing proxying. With Observation, verify the metrics handler is registered; creating an Observation against an empty registry will not automatically create a Timer.

### Exporter and Backend Integration Tests

Verify exposition or payloads against the backend:

- `PrometheusMeterRegistry.scrape()` emits expected samples and labels.
- `/actuator/prometheus` returns expected exposition.
- Prometheus server scrapes the target and series are queryable.
- OTLP exporter sends the right protocol, endpoint, resource attributes, and metric data.
- Collector receives metrics and passes them through its pipeline.
- Backend queries return names, units, tags, histograms, and temporality properly.

`scrape()` only checks in-application exposition; it does not prove Prometheus server scraped and stored the data. Mock receivers confirm the exporter sends requests; end-to-end tests prove the receiver/backend accepts and queries the data.

## Staging: Parallel Runs and Comparison

### Keep Comparison Conditions Equivalent

Deploy the new version to staging with production-like configuration. Keep workload, dataset, instance count, scrape/export intervals, and backend or receiver equivalent.

Where feasible, send the same deterministic workload to both versions in isolated environments. With production traffic, use an existing instance group as control and a new group as canary. Avoid sending the same live transaction to both versions if side effects occur; use safe replay, read-only shadow traffic, or isolated test data.

### Partition Data by Version

When comparing a canary, you must distinguish which series come from which version. Prefer the `service.version` resource attribute in OTLP or a bounded-cardinality target/deployment label in Prometheus.

Do not add build hashes, request IDs, or unbounded release IDs to meter tags. A release version label can help during transitions, but define retention and drop unnecessary dimensions once rollout completes.

If old and new versions emit metrics with the same name and tags but different semantics, the backend may merge them into a single series. When semantics change, use a new metric name or a clearly designed schema dimension to separate data during migration.

### Compare by Semantics, Not Raw Values Alone

For cumulative Counters, compute `rate`/`increase` per instance first before aggregating to handle resets properly. Do not compare raw counters from two processes with different start times.

For Timers, compare count, total time, and histograms over the same set of operations and units. Never average per-instance p95 values to represent service-wide p95; aggregate buckets properly before computing quantiles.

For Gauges, compare snapshots taken close in time. For DistributionSummaries, compare across the same dataset and unit. For OTLP, verify cumulative/delta temporality before applying the same query or formula.

### Example Version-Split Comparison Queries

If Prometheus has a `version` target label, compute throughput per version:

~~~promql
sum by (version) (
  rate(orders_completed_total[5m])
)
~~~

For histogram latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (version, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Replace the metric and label names in these examples with actual exposition names. If `version` comes from a resource attribute transformed by different rules, query using the backend's actual label name. Never assume every exporter preserves names or attributes verbatim.

## Canary and Progressive Rollout

### Increase Traffic Through Gated Steps

A rollout can step through stages such as 1%, 5%, 10%, 25%, 50%, and 100%. These percentages are examples; step sizes and soak durations must match the service's fault tolerance, traffic rate, and observation latency.

At each step:

1. Shift a fraction of traffic to the new version.
2. Wait for sufficient requests and at least the required number of scrape/export cycles.
3. Check health, error rate, latency, throughput, and saturation.
4. Compare new meters against the control group and ground truth.
5. Inspect the exporter, Collector, backend, and cardinality.
6. Advance the percentage only when all gates pass.

Never jump from 1% to 100% solely because the readiness probe is green. Readiness proves the app can serve traffic; it does not prove metrics are accurate.

### Signals to Monitor

| Group | Signal | What to detect |
|---|---|---|
| Availability | HTTP 5xx, failed operations, health | Error spikes after rollout |
| Latency | p95/p99 per operation | Tail latency increases |
| Throughput | Requests and business completion rate | Dropped or double-counted events |
| Saturation | CPU, memory, GC, queues, pools | Overhead or bottlenecks |
| Metrics quality | Meter count, series count, missing series | Cardinality growth or vanished meters |
| Export pipeline | Scrape failures, export errors, Collector queues | Data failing to reach backend |
| Semantics | Comparison with ledger/test workload | Wrong counts, units, or outcomes |
| Cost | Payload size, ingest rate, storage | Histograms/tags inflating cost |

Define stop thresholds before rollout—for example: error rate breaching SLO or rising sharply over control; p95/p99 exceeding threshold; business counts diverging from ground truth; rising scrape/export failures; cardinality exceeding budget. Specific thresholds must derive from your service's baseline and SLOs rather than generic numbers.

### Decision Gates at Each Stage

| Gate | Promotion criteria | Action on failure |
|---|---|---|
| Build/compatibility | Dependency tree and compile/tests pass | Stop before deployment |
| Staging | Meter contract, endpoint, and exporter valid | Fix or revert dependencies |
| Small canary | No regressions and ground truth matches | Halt traffic increase, roll back canary |
| 25–50% | Telemetry quality and business behavior stable | Shift traffic back to old version |
| 100% | Dashboards, alerts, SLOs, and backend stable | Keep heightened monitoring, roll back if needed |
| Post-rollout | No delayed failures, consumers migrated | Retain rollback path |

Hold each stage long enough to observe peak load, batch cycles, scrape/export intervals, and backend latency. For hourly or daily workloads, a window of a few minutes may be insufficient.

## Safe Metric Schema Transitions

### Never Change Meaning Under the Same Name

If the new version changes semantics, create a new metric. For instance, if the old metric counted attempts while the new metric counts unique committed orders:

- `orders.processing.attempts`
- `orders.completed`

Both can be recorded during a transition period if cost and cardinality permit. Migrate dashboards and alerts to the new metric after verifying values. Then deprecate the old metric and stop recording it on the announced schedule.

Never reuse the same name and tags for two different definitions. Historical data will mix, rendering rates and trends meaningless.

### Tag or Histogram Changes

Adding tags increases cardinality and can cause existing queries to emit more groups. Renaming tag keys can prevent dashboards/alerts from finding series. Changing histogram buckets makes pre/post distributions hard to compare directly.

For each change, document:

- Old and new metric names.
- Old/new tags and allow-lists.
- Units and semantics.
- Histogram/SLO boundaries.
- Queries and dashboards requiring updates.
- Dual-publish start date and old metric retirement date.
- Approving owner and rollback plan.

If only display formatting or naming conventions changed, verify exposition before modifying consumers. If cumulative/delta temporality changed, inspect the pipeline and backend queries because rate/increase formulas may differ.

### Time-Bounded Dual Publishing

Dual publishing means the new version temporarily records both old and new metrics while consumers migrate. Use it only when there is a clear compatibility need. It increases meter count and can raise CPU, memory, series count, and ingest load.

Set an end date for dual publishing, monitor cardinality, and ensure both metrics are never summed as two independent sources on dashboards. Never dual publish indefinitely.

## Prepare a Rollback Plan Before Canary

### Items to Save Before Rollout

Before deploying, preserve:

- Artifact/container image of the current version.
- Lockfile or resolved dependency tree.
- Spring Boot, registry, common tags, and `MeterFilter` configurations.
- Prometheus scrape or OTLP exporter configurations.
- Collector receiver/processor/exporter configurations.
- Current dashboards, alerts, recording rules, and SLO queries.
- Baselines, test reports, and metric catalog.
- Pre-rollout traffic weights, routing rules, and feature flags.
- Redeployment procedure for the previous version and authorized operators.

Never let rollback depend on rebuilding the old version during an incident. Prior artifacts and configurations must be ready and verified deployable.

### Define Rollback Triggers

Triggers must be measurable and agreed upon upfront:

- Error rate or failed business operations exceed threshold.
- p95/p99 latency rises beyond threshold relative to control.
- Throughput or business completions diverge from ground truth.
- Abnormal increases in JVM CPU, allocations, GC, or memory.
- Meter/time series count exceeds cardinality budget.
- Prometheus scrapes fail or OTLP export/Collector queues error.
- Critical dashboards/alerts lose data.
- Backend rejects payloads or required metrics cannot be queried.

Do not wait for every signal to degrade simultaneously before rolling back. A semantic flaw that blinds SLO monitoring can justify halting rollout even while requests succeed.

## Rollback Procedure

### Controlled Rollback Sequence

When a trigger fires:

1. **Halt rollout:** stop increasing traffic or launching new instances.
2. **Preserve evidence:** save logs, deployment versions, registry exposition, Collector status, and query outputs.
3. **Shift traffic back to the old version:** use prepared deployment/traffic controllers or feature flags.
4. **Restore compatible configuration:** registry, exporter, endpoint, Collector, and resource attributes.
5. **Verify old version:** confirm health, request flow, meter counts, scrapes/exports, and dashboards recover.
6. **Check consumers:** revert queries/alerts if they were modified during rollout.
7. **Reconcile data:** note time ranges with missing, duplicated, or semantically shifted data.
8. **Close rollout:** document root cause, timestamps, blast radius, and evidence.

If only the exporter or Collector configuration broke, you can roll back the pipeline configuration independently without rolling back the whole application—provided the application version remains compatible with the prior pipeline. If the fault lies in instrumentation or API incompatibility, revert to the known-good application artifact.

### Rollback Does Not Erase Backend Data

Rolling back the application does not delete time series already ingested. The backend may retain canary data for its retention window. Partitioning by version/resource attributes helps filter canary data out of comparison queries or annotate the impacted window.

Never delete backend history to hide discrepancies. Annotate the rollback timestamp and affected series so dashboards and post-incident reviews interpret the data accurately.

### If the Schema Already Changed

If rollout already started dual publishing or consumers partially migrated:

- Revert queries/alerts prior to or alongside traffic rollback.
- Keep new metrics read-only if needed for investigation, but avoid continuing to emit them if they overload cardinality or exporters.
- Never silently invert the semantics of a new metric under the same name.
- Keep old metrics active if the prior version depends on them.
- Document windows where data is missing or mixed.
- Schedule a fresh migration after fixing the root cause.

If a dashboard already switched to a new metric and the application rolls back to an older version that does not emit it, the dashboard goes blank. Therefore, consumer migrations must be reversible independently of application deployments.

## Example Rollout Plan

| Stage | Traffic to new version | Data to verify | Decision |
|---|---:|---|---|
| Baseline | 0% | Metrics, business ledger, latency, exporter | Lock reference baseline |
| Staging | Test traffic | Unit/integration/E2E, deterministic workload | Approve canary |
| Canary 1 | 1% | Errors, latency, series, ground truth | Hold or roll back |
| Canary 2 | 5–10% | Peak samples, scrape/export, business rate | Advance or halt |
| Progressive | 25–50% | Comparison vs. control and SLOs | Advance or roll back |
| Full rollout | 100% | Dashboards, alerts, backend, consumers | Accept or roll back |
| Stabilization | 100% | One representative business cycle | End heightened monitoring |

Percentages are examples. For low-traffic services, a 1% canary may yield too few samples to conclude; use traffic replay or longer observation windows. For services with side effects, never replay production requests without safety mechanisms.

## Upgrade Record to Archive

Every upgrade should leave a concise report containing:

- Goal and scope of the change.
- JDK, Spring Boot, Micrometer, registry, and Collector versions.
- Pre/post dependency trees.
- Whether the metric contract changed.
- Baseline and ground-truth sources.
- Unit, Spring integration, exporter, and end-to-end test results.
- Canary percentages and hold durations per step.
- Comparison queries, stop thresholds, and results.
- Any incidents or discrepancies discovered.
- Continue or rollback decision.
- Prior artifacts/configs and responsible owners.

This report gives future upgrades historical context instead of forcing guesswork during incidents.

## Pre-Rollout Checklist

1. Was the actual dependency tree saved and the compatibility matrix confirmed?
2. Is Spring Boot managing Micrometer versions via the BOM?
3. Are the registry, exporter, Collector, and backend within test scope?
4. Have the metric contract, units, tags, histograms, and temporality been documented?
5. Have dependent dashboards, alerts, SLOs, and consumers been inventoried?
6. Does the baseline have enough traffic and cover a representative business cycle?
7. Can independent ground truth be queried by test run or time window?
8. Have unit, Spring integration, and exporter/E2E tests passed?
9. Does the canary distinguish versions without creating unbounded tag cardinality?
10. Are stop thresholds and rollback decision-makers clear?
11. Are prior artifacts and configs ready to redeploy?
12. Can prior queries/alerts be restored if schema migration fails?

## During- and Post-Rollout Checklist

1. Did each stage receive enough traffic and scrape/export wait time?
2. Are error rate, p95/p99, throughput, and saturation within thresholds?
3. Do Counters/Timers match semantics and ground truth?
4. Were Gauges compared against contemporaneous snapshots?
5. Are histogram buckets and percentiles aggregated properly?
6. Are meter counts, series counts, and payload sizes within budget?
7. Are the exporter, Collector, scrape targets, and backend healthy?
8. Do dashboards, alerts, and SLOs receive accurate data from the new version?
9. Was dual publishing retired on schedule?
10. Were old metrics deprecated once consumers migrated successfully?
11. If rolled back, can traffic, configs, and consumers return to a known-good state?
12. Does the report record evidence and change timestamps?

## Conclusion

Upgrading Micrometer and the metrics pipeline should be rolled out incrementally with a baseline and independent ground-truth data. Before rollout, inventory dependencies, registries, exporters, Collectors, backends, and consumers; freeze the metric contract; and run unit, Spring integration, and end-to-end tests. During rollout, use canary/progressive delivery, partition data by version, and compare counts, latency, histograms, cardinality, and business ground truth.

If metric names, tags, units, or semantics change, treat it as a contract migration: use time-bounded dual publishing, update dashboards/alerts, and keep old metrics until consumers finish migrating. Prepare prior artifacts, configs, routing, and queries before starting. When thresholds are breached, halt the rollout, revert traffic and configs to the known-good baseline, verify pipeline recovery, and document affected data intervals. This discipline keeps upgrades evidence-driven, limits blast radius, and preserves a practical rollback path.
