# Monitoring the Health of Collectors, Registries, and Result Stores

## 1. Why Monitor the Health of the Entire Pipeline?

A Spring AI application can invoke `ChatModel`, `EmbeddingModel`, `VectorStore`, and evaluators within the same request. These components emit metrics, traces, and evaluation results. Observability data typically crosses several tiers before appearing on a dashboard:

1. Spring AI and Micrometer create observations, meters, or spans.
2. Registries and SDKs hold, aggregate, or queue the data.
3. Exporters ship telemetry outward.
4. OpenTelemetry Collector receives, processes, and forwards it.
5. Metrics/trace backends store and index the data.
6. Evaluators write verdicts to the result store for reporting, comparison, and release gates.

Checking only the application's health endpoint does not tell you whether the Collector is receiving spans. Seeing HTTP 200 from the Collector does not prove its exporter succeeded in sending to the backend. If dashboards show metrics while the evaluation result store fails to persist writes, the quality team still lacks data to analyze regressions.

The lesson **“Monitoring the Health of Collectors, Registries, and Result Stores”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

The goal is to build a multi-layer health model that knows which signals are active, whether data is fresh, whether drops are occurring, and whether evaluation results are durably stored.

## 2. Distinguishing Four Health Layers

| Layer | Components | Question to Answer |
| --- | --- | --- |
| **Instrumentation/SDK** | `ObservationRegistry`, `MeterRegistry`, tracer, batch processor | Is the application creating and buffering telemetry? |
| **Exporter/registry** | Prometheus registry, OTLP exporter, Zipkin reporter | Is data being scraped or pushed? |
| **Collector/backend** | OTel Collector, Prometheus, Tempo, Jaeger | Is data being received, processed, and stored? |
| **Evaluation result store** | Database, object store, or search index | Are verdicts, scores, and metadata read/written properly? |

These layers are relatively independent. For example:

- Spring AI creates spans successfully, yet the `BatchSpanProcessor` queue fills and drops spans.
- The Prometheus registry holds meters, yet Prometheus scrapes fail to reach the endpoint.
- The Collector receives spans, yet the Collector's exporter fails to forward them to the backend.
- The judge model returns a verdict, yet the transaction saving the result rolls back.
- The database is up, yet a missing schema migration column causes evaluation writes to fail.

Therefore, a health dashboard must track **availability**, **throughput**, **freshness**, **errors/drops**, **capacity**, and **durability**.

## 3. End-to-End Health Monitoring Architecture

```mermaid
flowchart LR
    A["Spring AI application"] --> B["Observation / Meter / Span"]
    B --> C["SDK queue + Registry"]
    C --> D["Exporter"]
    D --> E["OpenTelemetry Collector"]
    E --> F["Metrics / Trace backend"]
    A --> G["Evaluator"]
    G --> H["Evaluation result store"]
    I["Health probes + canary"] --> A
    I --> E
    I --> F
    I --> H
    F --> J["Dashboard / Alert"]
    H --> J
    E --> J
```

A canary is a controlled test request or event. It confirms data genuinely flows through every tier rather than merely checking whether a process is alive.

Maintain two separate health groups:

- **Component health:** are individual processes, registries, exporters, collectors, and databases running?
- **Data-path health:** does a telemetry sample or evaluation result travel end-to-end to where it can be queried?

Component health helps localize faults. Data-path health proves the actual data pipeline works.

## 4. Liveness, Readiness, and End-to-End Health Are Not the Same

Three probes are frequently used interchangeably by mistake:

| Probe | Question | Action on Failure |
| --- | --- | --- |
| **Liveness** | Is the process alive and not deadlocked? | Orchestrator may restart it |
| **Readiness** | Is the instance fit to receive business traffic? | Pause routing traffic to the instance |
| **End-to-end synthetic check** | Does data actually arrive at the backend/result store? | Alert and investigate pipeline |

Do not include every dependency in liveness. If the Collector temporarily goes down and the API's liveness fails, the orchestrator may continuously restart instances that are serving business requests fine, amplifying the outage.

Readiness must also classify dependencies. If metrics/traces only serve observability, Collector unavailability should normally not make the serving API unready. If a data store is a mandatory dependency to complete business work, readiness may need to reflect its status.

End-to-end checks should not run too frequently or use real user data. They can run from a dedicated canary worker with timeouts and least-privilege access.

## 5. Checking OpenTelemetry Collector Health

The Collector has multiple components: receivers, processors, exporters, and extensions. The process can be running while the export pipeline is failing.

The health check extension exposes an endpoint to inspect the Collector process. Example configuration:

```yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

This is an illustrative configuration. The `debug` exporter pipeline is only for testing; production needs an appropriate backend exporter. Addresses and components must be verified against your running Collector version.

The health check endpoint generally indicates that the extension/process responds. It **does not prove** receivers accepted telemetry, processors didn't drop items, exporters sent successfully, or backends stored the data.

If probes come from another container, bind the endpoint to a reachable interface restricted by network policies/firewalls. Never expose Collector management endpoints to the public Internet.

## 6. Monitoring Receivers, Processors, and Exporters Separately

Inspect the Collector pipeline layer by layer:

| Layer | Signals to Watch | Question |
| --- | --- | --- |
| Receiver | Accepted/refused spans, metrics, or logs | Are applications reaching the Collector? |
| Processor | Processed/dropped items, batch size, memory | Are items filtered, dropped, or resource-limited? |
| Exporter | Sent/failed items, queue size, retries | Is the target backend accepting data? |
| Extension | Health endpoint, zPages if enabled | Is the Collector process responsive? |

Collector releases emit self-telemetry metrics for accepted/refused data, exporter sent/failed counts, and queue utilization. Exact metric names and labels depend on version, distribution, and configuration; inspect actual emitted series rather than hardcoding names copied from another release.

Example interpretation:

- Receiver accepted rising, exporter sent rising: data is flowing through the pipeline.
- Receiver accepted rising, exporter failed rising: Collector receives data but fails to forward it.
- Receiver refused rising: Collector or receiver is rejecting data due to load or configuration.
- Exporter queue rising continuously: backend is slower than incoming rate.
- Health endpoint green while exporter failed rises: process is alive, data path is broken.

## 7. Collector Self-Telemetry

The Collector can emit metrics about itself. This is a primary signal for detecting growing queues, export failures, CPU/memory pressure, and throughput.

Self-telemetry configuration varies across Collector releases. Some versions use metrics address/level settings; newer versions may use readers and exporters configured under telemetry SDK conventions. Never copy a `service.telemetry` block from an older release without validating its schema.

Implementation steps:

1. Consult documentation for your exact Collector distribution and version.
2. Enable self-telemetry metrics at the needed verbosity level.
3. Choose an internal endpoint or appropriate exporter.
4. Configure Prometheus scraping or OTLP export.
5. Verify metrics are actually exposed with fresh timestamps.
6. Alert on queue depth, refused/failed exports, memory, and export latency.

Avoid enabling the most verbose telemetry level on every Collector without estimating cardinality and cost. The observability system itself can generate noticeable load.

## 8. `MeterRegistry` Health in Spring Boot

`MeterRegistry` is where Micrometer records and aggregates meters. It is not a Collector, nor does having meters guarantee the backend received data.

Common cases:

- **`SimpleMeterRegistry`:** keeps meters in memory for tests or simple local use; does not export to Prometheus/OTLP.
- **`PrometheusMeterRegistry`:** exposes data for Prometheus scraping.
- **OTLP registry/exporter:** pushes metrics periodically to a configured endpoint.
- **`CompositeMeterRegistry`:** forwards meters to child registries; creating a meter does not prove all child registries export cleanly.

Actuator endpoints allow inspecting meters locally. For example:

```text
GET /actuator/metrics
GET /actuator/metrics/gen_ai.client.operation
GET /actuator/prometheus
```

Meter names shown in Actuator and series names in Prometheus may differ due to normalization rules. An Actuator metrics response only proves meters exist on that instance; you still must verify scrape targets or exporter delivery.

### Checking Whether the Registry Contains Meters

You can verify in integration tests or startup diagnostics:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class RegistryDiagnostics {

    private final MeterRegistry meterRegistry;

    public RegistryDiagnostics(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    public int registeredMeterCount() {
        return meterRegistry.getMeters().size();
    }
}
```

A meter count greater than 0 does not prove the backend received metrics. It is only an internal signal that the registry holds meters. Also check exporter/registry type, scrape or push success, and visibility in the backend.

## 9. Verifying Prometheus Scrapes and OTLP Pushes

Prometheus pull and OTLP push have different observation points:

| Mechanism | Suitable Health Check | End-to-End Evidence |
| --- | --- | --- |
| Prometheus scrape | Target up, scrape duration, scrape errors | Fresh canary series is queryable |
| OTLP metrics push | Export success/failure, exporter timeouts | Backend shows fresh samples by resource/service |
| OTLP traces | Batch queue, export success/failure | Canary trace is queryable in backend |
| Zipkin reporter | Reporter errors, endpoint availability | Canary span appears in Zipkin |

Prometheus might scrape successfully yet scrape the wrong instance or miss desired metrics. An OTLP exporter might get transport-level success while the backend processes/indexes slowly. Therefore, check ingestion freshness too.

Do not treat HTTP 200 from an exporter/collector as sole proof. If the backend has indexing lag, set freshness thresholds aligned with scrape interval, batch delay, and ingest time.

## 10. Monitoring Application-Side SDK Queues and Exporters

Even when the Collector is healthy, the SDK queue can fill before spans ever leave the app. For OpenTelemetry `BatchSpanProcessor`, monitor:

- queue capacity and queue utilization;
- dropped span count;
- batch size;
- schedule delay;
- export duration and timeouts;
- export failures/retries;
- shutdown flush results.

For Micrometer registries, monitor export steps, push errors, and latency. For Prometheus pull, inspect scrape frequency and endpoint response duration.

SDK self-telemetry metrics can change across versions. When direct queue/drop metrics are absent, use controlled exporter logging, targeted custom instrumentation, or SDK diagnostics. Never fabricate fake metrics to represent unmeasured states.

## 11. Health of the Evaluation Result Store

The result store may be PostgreSQL, MySQL, MongoDB, Redis, object storage, or a search index. It stores data such as:

- evaluation job ID and request correlation;
- dataset/case ID;
- model, prompt, and pipeline versions;
- evaluator type and judge model;
- controlled verdicts, scores, and rationales;
- start/end timestamps;
- queued/running/completed/failed statuses;
- usage and cost when needed for analysis.

A database connection succeeding on `SELECT 1` does not prove the application can write results. The pool might be connected while the DB role lacks `INSERT` privileges, a schema migration hasn't run, transactions deadlock, or disks are full.

Monitor separately:

- read latency and write latency;
- transaction commits/rollbacks;
- connection pool active/idle/pending counts;
- query errors and timeouts;
- replication lag if using read replicas;
- disk/storage utilization;
- index/partition health;
- queue lag if results are written asynchronously;
- dead-letter counts and retry backlogs.

## 12. Read Probes vs. Write Probes

A lightweight read probe checks connectivity and query permissions. However, if you need to verify the result write path, use a controlled canary write/readback.

| Probe | Verifies | Does Not Prove |
| --- | --- | --- |
| TCP connect | Network path to port | DB authentication/query/write |
| DB ping/`SELECT 1` | Basic connection and query | Write permissions, application schema |
| Read representative row | Read permission and query path | Write transactions |
| Canary insert + readback | End-to-end write/read path | Durability across untested failovers |
| Restore drill | Backup recoverability | Does not replace daily checks |

Canary writes should use a dedicated namespace/table or records with a TTL, idempotency key, and cleanup. Never insert synthetic records into business result tables where they skew quality reports.

If storage writes are costly, run write probes on a sensible schedule with short timeouts. Never run a heavy transaction on every health endpoint call.

## 13. Spring Boot `HealthIndicator` for the Result Store

Spring Boot Actuator supports custom `HealthIndicator` beans for dependency checks. The example below uses an application-defined probe interface:

```java
import java.time.Duration;

public interface EvaluationStoreProbe {
    void verifyReadable(Duration timeout);
}
```

`HealthIndicator`:

```java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

import java.time.Duration;

@Component("evaluationResultStore")
public class EvaluationResultStoreHealthIndicator
        implements HealthIndicator {

    private final EvaluationStoreProbe probe;

    public EvaluationResultStoreHealthIndicator(
            EvaluationStoreProbe probe) {
        this.probe = probe;
    }

    @Override
    public Health health() {
        try {
            probe.verifyReadable(Duration.ofMillis(300));
            return Health.up()
                    .withDetail("check", "read_probe")
                    .build();
        }
        catch (Exception ex) {
            // Do not expose exception messages or connection details on the endpoint.
            return Health.down()
                    .withDetail("check", "read_probe_failed")
                    .build();
        }
    }
}
```

`EvaluationStoreProbe` is an application abstraction; the implementation must actually enforce the timeout at the driver/query layer. Passing a `Duration` without enforcing it underneath provides no time bound.

If you need to verify the write path, build a dedicated probe using canary records, TTLs, and cleanup. Avoid running write probes on every Actuator health call since orchestrators poll frequently.

## 14. Separating Health Groups for Liveness and Readiness

Organize Actuator health groups to distinguish process state from dependencies required for traffic. Example configuration:

```properties
management.endpoint.health.probes.enabled=true
management.endpoint.health.group.liveness.include=livenessState
management.endpoint.health.group.readiness.include=readinessState,db,evaluationResultStore
```

These are illustrative properties; verify `HealthIndicator` bean names and group configuration for your Spring Boot version. If the result store only serves background evaluation, `evaluationResultStore` does not belong in the serving API's readiness group. You can define a separate health group for evaluation workers.

Example split:

- API serving readiness: dependencies required to answer users.
- Evaluation worker readiness: judge provider, queue consumer, and result store if mandatory for job processing.
- Liveness: process state, independent of temporary Collector unavailability.
- Telemetry pipeline health: dedicated dashboard/alerts, not gating business traffic.

A dependency should only fail readiness when the instance genuinely cannot perform its assigned role.

## 15. Checking Registry, Exporter, and Collector Status with a Canary

A telemetry canary should verify the chain end-to-end:

1. Emit a counter or span with a fixed resource/service name.
2. Ship it through the exact SDK/exporter in use.
3. Wait up to one freshness window.
4. Query the backend for the sample/trace.
5. Record canary pass/fail and end-to-end latency.
6. Alert if consecutive runs fail to find data.

Trace canaries can carry an attribute like `canary=true` in traces, but never use unique IDs as metric labels. Canary metrics should keep a fixed series count.

Canaries must never send prompts or customer data. Emit an internal span or a synthetic request free of sensitive content.

If trace sampling is active, ensure canaries are selected by policy or sent via a dedicated canary pipeline; otherwise the sampler may drop them and trigger false alarms.

## 16. Measuring Freshness: When Did the Latest Data Reach the Backend?

Availability and freshness are distinct properties. A backend may respond to queries while the newest data is 20 minutes stale.

Indicators to track:

- time from observation creation to exporter send;
- exporter queue wait time;
- Collector processing/export delay;
- backend ingestion/indexing lag;
- timestamp of the last visible canary sample/trace;
- lag from evaluation job completion until the result becomes queryable.

You can define:

```text
telemetry_freshness_lag =
    backend_visible_timestamp
    - event_observed_timestamp

evaluation_result_lag =
    result_visible_timestamp
    - evaluation_completed_timestamp
```

Ensure consistent timestamps and clock synchronization. If host clocks skew, subtraction can turn negative or inflate. Prefer timestamps from reliable sources and monitor clock skew.

Freshness SLOs should account for scrape intervals, batch schedule delays, exporter timeouts, and backend indexing. Never set a 1-second threshold if the pipeline flushes every 30 seconds.

## 17. SLIs and SLOs per Layer

| Layer | SLI | Example Target |
| --- | --- | --- |
| Application instrumentation | Ratio of model calls creating expected observations | Per operation/provider support |
| SDK/exporter | Export success ratio, dropped spans | Drops stay within budget |
| Collector receiver | Accepted/refused ratio | Refused near 0 under normal load |
| Collector exporter | Sent/failed ratio, queue utilization | Queue does not grow continuously |
| Metrics backend | Scrape success and sample freshness | Data fresh within configured window |
| Trace backend | Trace canary visibility rate | Canary queryable within freshness window |
| Evaluation store | Successful write/readback ratio | Completed results stored durably |
| Evaluation pipeline | Completed/failed/expired jobs | Backlog and oldest job age within budget |

Targets must reflect business SLAs, cost, and measured baselines. Never apply one uniform target across all providers or operations; an adapter lacking usage metadata should not count as a telemetry failure merely for missing token counts.

## 18. What Should the Dashboard Include?

An overview dashboard can be organized into sections:

| Section | Recommended Panels |
| --- | --- |
| Application | Request rate, error rate, latency, model operation count |
| SDK/exporter | Queue utilization, export duration, dropped spans, export failures |
| Collector | Receiver accepted/refused, processor dropped, exporter sent/failed, memory |
| Metrics backend | Target up, scrape duration, sample count, last successful scrape |
| Trace backend | Canary freshness, ingest errors, query availability |
| Evaluation queue | Queue depth, oldest job age, running workers, rejected jobs |
| Result store | Read/write latency, errors, connection pool, replication lag |
| Evaluation outcomes | Completed, failed, skipped, verdict distribution, result lag |

Do not stack unrelated panels on one chart without stating units and denominators. For instance, exporter sent spans measures throughput, whereas successful export requests counts batches; those are two different quantities.

## 19. Alerting: Catching Failures Before Users Report Them

Illustrative PromQL rules:

**Collector target unreachable by scrape:**

```promql
up{job="otel-collector"} == 0
```

**Rising exporter send failure ratio** (verify metric names with your Collector version):

```promql
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  + sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1
)
```

**Evaluation result write failures** with application-defined metric:

```promql
sum(rate(app_evaluation_result_write_failures_total[5m]))
```

**Oldest evaluation job age** with worker-exported gauge:

```promql
app_evaluation_queue_oldest_job_age_seconds > 300
```

Collector metric names vary across versions and distributions; inspect `/metrics` directly. `app_evaluation_*` metrics are application-defined. Alerts need a `for` duration, severity, owner, and runbook; avoid paging on single transient errors that do not breach SLOs.

## 20. Securing Health and Telemetry Endpoints

Health endpoints and self-telemetry can leak topology, dependencies, hostnames, queue sizes, or backend status. Therefore:

- expose only necessary endpoints;
- restrict access via management networks, service meshes, or authentication;
- never return connection strings, usernames, passwords, tokens, or raw exception messages;
- never expose Collector health/debug endpoints publicly;
- never include prompts, responses, transcripts, or document contents in health details;
- separate access permissions between operational dashboards and evaluation results;
- use TLS and credential rotation for exporters/backends;
- cap retention on traces carrying business attributes.

Health responses should state which dependency is unhealthy and which check failed, without revealing connection details.

## 21. Playbook: Collector Healthy Yet No Traces Arrive

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Health endpoint OK, receiver accepted = 0 | App not sending or wrong endpoint | SDK endpoint, network, trace sampling |
| Receiver accepted rising, exporter sent = 0 | Processor/filter or exporter failing | Pipeline config and exporter metrics |
| Exporter failed rising | Backend down, auth, TLS, or quota | Exporter logs, status codes, credentials |
| SDK dropped spans rising | Batch queue full | Queue size, export latency, throughput |
| Exporter sent rising, backend query empty | Backend ingestion/indexing lag or wrong tenant | Resource attributes, project, time range |
| Missing spans for one model only | Adapter uninstrumented or operation unsupported | Spring AI/provider version |
| Trace missing child spans | Sampling/context propagation or drops | Parent-based sampler, async context |
| Canary missing while metrics present | Tracing exporter/path broken separately | Tracing exporter and trace backend |

Investigation sequence:

1. Verify whether the app creates spans.
2. Check SDK queue/drops.
3. Check endpoints and exporters.
4. Check Collector receiver/processor/exporter.
5. Check backend ingestion, tenant, and indexing.
6. Check query time ranges and sampling.
7. Restore each layer and verify fresh canaries appear.

## 22. Playbook: Evaluator Returns Verdict Yet Result Store Has No Record

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Judge call succeeds, write failures rise | DB permissions, schema, or transaction error | DB logs, migrations, role grants |
| Write succeeds yet readback misses record | Read replica lag, cache, or query filter | Primary/replica, tenant, time range |
| Queue job completed yet result missing | State transition before commit | Transaction boundaries and event ordering |
| Duplicate results | Retry after timeout, consumer redelivery | Unique keys and idempotency |
| Oldest job age rising | Insufficient worker capacity or slow judge | Consumer lag, concurrency, quota |
| Connection pool pending rising | DB overloaded or connection leak | Pool metrics and query durations |
| Disk/partition full | Retention/archival not running | Storage capacity, partition maintenance |
| Result payload error | Schema evolution or serialization mismatch | Versions, migrations, compatibility |

Every evaluation job should carry a unique job ID and follow clear transactional state transitions. If results are persisted asynchronously via a queue, only mark completed after the result store commits, or use a state machine/outbox guaranteeing consistency.

## 23. Backup, Retention, and Result Store Recovery

The evaluation result store holds critical data for regression analysis. Ensure:

- scheduled backups and restore verification;
- retention policies by data type;
- partitioning by time or dataset/version where appropriate;
- indexes supporting reporting queries;
- versioned schema migrations;
- idempotency keys preventing duplicates;
- archival/export for older results;
- access controls and audit trails;
- sensitive data deletion policies.

Avoid retaining full rationales or raw contexts indefinitely if unnecessary. Store verdicts, scores, evaluator version, model version, and references to separately managed artifacts.

A successful backup does not prove a successful restore. Run periodic restore drills and measure Recovery Point Objective (RPO) and Recovery Time Objective (RTO).

## 24. Failure Drills for Health Monitoring

Run in staging with synthetic data:

1. Pause the Collector while keeping the application running.
2. Confirm API liveness remains healthy if telemetry is an optional dependency.
3. Verify exporter queue/drop metrics and alerts.
4. Restore the Collector and confirm trace canaries reappear.
5. Block the Collector-to-backend path and confirm process health differs from exporter data-path health.
6. Break Prometheus scraping and verify target-down alerts.
7. Pause the result store or revoke write privileges in a test environment.
8. Confirm evaluation workers do not mark jobs completed when writes fail to commit.
9. Restore the store and verify retry/idempotency behavior.
10. Build up an evaluation backlog and inspect oldest job age.
11. Check dashboard freshness and recovery alerts.
12. Perform a test restore from backup and verify result queries.

### Pass Criteria

- Health endpoints do not report false healthy states without accompanying pipeline alerts when the data path fails.
- Liveness/readiness probes do not trigger restart storms when an optional Collector is unavailable.
- Collector accepted/sent/failed/dropped metrics are clearly distinguished.
- Metrics and traces maintain canary freshness.
- Result store probes enforce timeouts and leak no secrets.
- Evaluation jobs reach completed status only when results are persisted per contract.
- Retries do not create duplicate records.
- Backups restore within defined RPO/RTO.

## 25. Hands-On Exercises

1. **Health layers:** distinguish SDK queues, `MeterRegistry`, Collector health endpoints, and trace backends.
2. **Liveness/readiness:** why should a down Collector not necessarily strip readiness from the serving API?
3. **Collector:** configure the `health_check` extension and explain why this endpoint does not prove exporters succeed.
4. **Self-telemetry:** choose metrics for receiver accepted/refused, exporter sent/failed, and queue utilization.
5. **Registry:** why might Actuator `/metrics` contain meters while Prometheus still lacks the series?
6. **Prometheus:** design a canary metric with fixed series cardinality.
7. **OTLP:** build a trace canary and measure elapsed time from span creation until queryable in the backend.
8. **Result store:** compare `SELECT 1` with a canary write/readback probe.
9. **HealthIndicator:** write a custom probe with a timeout that does not leak exception messages.
10. **Readiness:** decide whether the result store belongs in the serving API's readiness group or only the evaluation worker's.
11. **Freshness:** pipeline flush is 10 seconds, scrape is 15 seconds, indexing is 20 seconds. Propose a freshness threshold with headroom.
12. **Alerts:** write alerts for rising exporter failure ratio and evaluation result write failures.
13. **Data integrity:** design idempotency so retries do not create duplicate evaluation results.
14. **Backup:** define RPO/RTO and a restore drill for the result store.
15. **Failure drill:** simulate a healthy Collector process whose exporter backend is unavailable; what should the dashboard show?

## References

- [OpenTelemetry Collector – Health Check Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckextension): Collector health endpoint and extension configuration.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): Collector self-telemetry metrics and logging.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, memory limiter, and handling backend unavailability.
- [Spring Boot – Actuator Health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health endpoint, `HealthIndicator`, and health groups.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer `MeterRegistry`, registry implementations, and metrics export.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, metrics, and tracing integration.
- [Prometheus – Jobs and Instances](https://prometheus.io/docs/concepts/jobs_instances/): target health and the `up` metric.
- [Spring AI 2.1.0 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): model observations, GenAI metrics/traces, and provider limitations.

> **Version and Verification Note:** Self-telemetry metric names, Collector health extension configurations, registry exporters, and Actuator health groups may change across versions. The `app_evaluation_*` metrics and canaries in this lesson are illustrative application designs. Verify schemas/configs against your exact release, inspect backend ingestion, and run failure/restore drills in staging. This article is an operations guide and does not represent test results on a live system.
