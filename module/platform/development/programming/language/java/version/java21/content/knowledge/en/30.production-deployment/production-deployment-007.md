# Configuring Health Checks and Resource Failure Alerts

## Objectives

A Java 21 service running in production must tell the orchestration platform when the process has finished starting, when it can receive traffic, and when it needs to be restarted. At the same time, operations teams must detect heap exhaustion, container memory limit breaches, CPU throttling, GC pressure, abnormal thread/task growth, or connection pool saturation early.

Health checks and resource alerts serve different purposes. A health check answers whether an instance can keep running or receive traffic. Metrics and alerts detect degradation trends, identify root causes, and trigger operational actions. This lesson covers the liveness/readiness/startup model, examples with Spring Boot Actuator, Kubernetes probe configuration, and how to design actionable alerts for Java 21 applications.

## 1. Distinguishing Health Checks from Monitoring and Alerts

These mechanisms complement one another:

| Mechanism | Question answered | Common action |
|---|---|---|
| Startup probe | Has the application finished initializing? | Delay liveness/readiness checks until startup succeeds |
| Liveness check | Is the process alive and able to make progress? | Restart the instance on repeated failures |
| Readiness check | Can the instance accept new requests right now? | Temporarily stop routing traffic to the instance |
| Metrics | How are resources and performance changing? | Dashboards, trend analysis, and investigation |
| Alert | Is there a condition requiring human or automated response? | Send notifications, open incidents, or trigger runbooks |

Java SE does not define a built-in HTTP health endpoint for all applications. Frameworks or deployment platforms typically provide endpoints and probe mechanisms. Metrics can be exported via Micrometer/Prometheus, JMX, or whichever telemetry system the organization uses.

Do not use a single `/health` endpoint for every purpose if the orchestrator needs to separate restarting from pausing traffic. A transient dependency outage may make an instance unready to serve requests, yet restarting every instance repeatedly because a shared dependency is down can worsen the incident.

## 2. Liveness: Can the Process Still Make Progress?

Liveness checks whether the application is in a state that requires a restart. A liveness check should focus on internal process health, such as:

- The application context is initialized and the main service loop is still running.
- Core components are not deadlocked or in an unrecoverable state.
- The application has not entered shutdown.

Do not include databases, message brokers, or external APIs in liveness checks by default. If a shared database temporarily loses connectivity, every instance could fail liveness simultaneously and undergo mass restarts. This does not restore the database and creates extra load spikes on the dependency right as it recovers.

Liveness should be cheap, fast, use a short timeout, and avoid deep queries. If the liveness endpoint stops responding because the process hung or cannot handle requests, the platform can restart the instance after the configured failure threshold.

## 3. Readiness: Can the Instance Accept Traffic?

Readiness reflects the current ability to serve requests. An instance can be alive yet not ready for traffic, for example when:

- The application is loading caches or finishing required warm-up.
- Connection pools are not ready.
- A mandatory dependency required to process requests is unavailable.
- The instance is draining traffic for an orderly shutdown.
- The system has reached its admission limit and must temporarily stop accepting additional work.

When readiness fails, the orchestrator or load balancer should stop sending new requests to that instance. Failing readiness does not mean the process should be restarted.

Include only dependencies strictly required to handle requests in readiness. If an optional feature or an integration unrelated to the majority of traffic fails, you do not necessarily need to mark the entire instance unready. Track that dependency with separate metrics and alerts, or use per-endpoint readiness if the architecture supports it.

## 4. Startup Probe: Distinguishing Slow Startup from a Hung Process

Some Java applications take time to boot the JVM, load the Spring context, run migrations, or warm up. If liveness starts running too early, the orchestrator might restart the process before the application has a chance to finish starting.

The startup probe exists for this phase. While the startup probe has not yet succeeded, Kubernetes does not run liveness or readiness probes. Once the startup probe succeeds, the remaining probes take over as configured.

The startup probe needs a time budget matching p99 startup time or observed production startup duration. Do not set it overly long just to mask hung startups; monitor startup duration and base thresholds on deployment SLOs.

## 5. Example with Spring Boot Actuator

Spring Boot Actuator provides health endpoints and health indicators. In Java 21 applications, use a still-supported Spring Boot release compatible with Java 21; Java 21 is supported starting from Spring Boot 3.2 in the 3.x line. When building new systems, select a maintained release rather than pinning an older one merely because an example uses the same API. Add the Actuator dependency; to expose a Prometheus scrape endpoint, also include the Micrometer Prometheus Registry:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Dependency versions should be managed via the project's Spring Boot dependency management/BOM. You can then enable health probes and separate liveness/readiness groups in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,db,partner
```

In this configuration:

- `/actuator/health/liveness` serves the liveness group.
- `/actuator/health/readiness` serves the readiness group.
- `readiness` includes application readiness state, the database health indicator, and the `partner` health indicator if registered by the application.
- `show-details: never` avoids leaking internal dependency details and configuration via the health endpoint.
- `prometheus` should only be exposed if the Micrometer Prometheus Registry dependency is present and the endpoint is properly secured.

By default, Spring Boot maps `DOWN` and `OUT_OF_SERVICE` to HTTP 503; `UP` and `UNKNOWN` typically map to HTTP 200. If you customize status mappings, verify the behavior the Kubernetes probe will observe.

The `db` health indicator is usually auto-configured by Spring Boot when a suitable datasource exists. `partner` is a custom indicator in this example; if not registered yet, remove it from the group or implement the corresponding indicator. Never copy configuration blindly without verifying which indicators exist in the application.

With Kubernetes, you can also expose probe paths on the main application port using the appropriate Actuator setting for your Spring Boot version, such as `management.endpoint.health.probes.add-additional-paths=true`. When enabled, Spring Boot exposes `/livez` and `/readyz` on the main server port, allowing probes to test the web server serving application traffic as well. Verify the exact endpoints in your pinned framework version.

## 6. Writing Scoped Health Indicators with Timeouts

Custom health indicators should perform a small operation, enforce a timeout, and return no sensitive data. The following example checks reachability of a mandatory dependency:

```java
import java.time.Duration;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("partner")
class PartnerHealthIndicator implements HealthIndicator {
    private final PartnerClient client;

    PartnerHealthIndicator(PartnerClient client) {
        this.client = client;
    }

    @Override
    public Health health() {
        try {
            boolean available = client.ping(Duration.ofMillis(300));
            if (available) {
                return Health.up().build();
            }
            return Health.down().withDetail("dependency", "partner").build();
        } catch (Exception e) {
            // Do not include exception messages, URLs, credentials, or payloads in health responses.
            return Health.down().withDetail("dependency", "partner").build();
        }
    }
}
```

`PartnerClient` is an application-defined abstraction; `ping(Duration)` must enforce the timeout in the underlying HTTP client or SDK. Applying a timeout solely on the caller side without cancelling or bounding actual I/O can still leave probes holding threads and connections for a long time.

Never invoke a business API with side effects inside a health check. Avoid checks that create orders, send messages, or mutate data. Health checks should call a dedicated health/read-only endpoint or lightweight check supported by the dependency.

If a dependency is slow, you can cache health results briefly and refresh via a background check, provided you bound data staleness and represent stale status clearly. Do not spawn a new thread per probe, and avoid letting concurrent probes amplify load on a struggling dependency.

## 7. Configuring Kubernetes Probes

The following Deployment example uses three separate probes. Replace ports and image with your application's values:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: java-service
  template:
    metadata:
      labels:
        app: java-service
    spec:
      containers:
        - name: app
          image: registry.example.com/java-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

These values are starting examples, not universal thresholds for every service. `failureThreshold` combined with `periodSeconds` determines how long consecutive failures persist before a probe fails. Set timeouts longer than normal response times yet short enough to detect a stalled instance.

With the startup probe above, liveness and readiness do not run until startup succeeds. This allows startup to take a duration aligned with the probe settings without premature liveness restarts.

If using a separate management port, consider probing the main server port or exposing additional probe paths on the main port. A separate management server may still answer health checks even when the primary web server cannot serve traffic; probes must exercise the path clients actually use.

## 8. Monitoring Heap and Process/Container Memory

Do not monitor heap usage alone. Container memory includes many regions beyond the Java heap:

- Metaspace and compressed class space.
- JIT code cache.
- Direct buffers and native allocations.
- Thread stacks and JVM native memory.
- JNI/JNA libraries and any auxiliary processes inside the same container.

A JVM with low heap usage can still be OOM killed by the container if total memory exceeds the limit. Conversely, high heap usage briefly is not necessarily an incident if GC functions normally and SLOs hold.

Monitor all of these together:

| Metric | Meaning |
|---|---|
| Heap used/max | Java heap usage relative to the heap limit |
| Non-heap used | Metaspace, code cache, and non-heap regions reported by the JVM |
| Process/container working set | Actual memory actively used by the container |
| Container memory limit | Memory ceiling enforced by the platform |
| OOMKilled/restart count | Indicators that the container was terminated due to memory pressure |
| Direct buffer usage | Direct buffer consumption if the app uses NIO/Netty |

With Micrometer/JVM metrics, heap metrics typically take the form `jvm_memory_used_bytes` and `jvm_memory_max_bytes` with label `area="heap"`. Container metric names depend on the exporter and platform, such as cAdvisor or the Kubernetes metrics pipeline.

## 9. Alerting on Heap and Container Memory

The PromQL examples below illustrate calculating heap utilization ratio and container working set ratio. Exact metric and label names vary across Micrometer versions, Prometheus exporters, and cAdvisor; verify actual metrics before deploying rules to production.

```promql
sum by (application, instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (application, instance) (
  jvm_memory_max_bytes{area="heap"} > 0
) > 0.85
```

This is a reference alert when heap usage stays above 85%. Add a duration clause such as `for: 10m` and correlate with post-GC trends and allocation rates. A brief spike before a GC cycle does not necessarily warrant paging on-call.

For containers, an example using cAdvisor metrics:

```promql
container_memory_working_set_bytes{container!="", image!=""}
/
container_spec_memory_limit_bytes{container!="", image!=""} > 0.90
```

If the platform does not export `container_spec_memory_limit_bytes` or uses different metric names, substitute the corresponding limit metric. Filter out series lacking a valid memory limit to avoid division errors or noisy alerts.

Create dedicated alerts for:

- Sustained high heap usage across multiple GC cycles.
- Container memory approaching its limit.
- `OOMKilled` events or restarts caused by memory pressure.
- Abnormal growth in direct or native memory if used by the application.

Heap and container memory need separate thresholds. Do not mechanically sum heap and non-heap and compare to the container limit; use actual process/container metrics to catch native memory and other overhead.

## 10. Alerting on CPU and CPU Throttling

High CPU can stem from business workloads, concurrent GC work, serialization, logging, retry storms, or busy loops. A CPU utilization metric alone does not reveal the cause.

In containers, CPU throttling can starve the JVM of CPU time even when the host has idle cores. With cAdvisor, you can observe the ratio of throttled CPU periods:

```promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
rate(container_cpu_cfs_periods_total[5m]) > 0.20
```

Metric names may vary by runtime/cAdvisor and cgroup version. A ratio above 20% over several minutes is an example threshold to start investigation, not a universal production threshold. Correlate with CPU usage, request latency, throughput, and CPU quota.

If CPU is high without throughput increasing, inspect CPU profiles, GC activity, lock contention, and dependency waits. If CPU throttling rises alongside latency, review CPU limits/requests or incoming load. Never increase concurrency unboundedly when CPU is already saturated.

## 11. Alerting on GC and Allocation Pressure

GC metrics reveal when the application spends excessive time or CPU on memory management. Monitor:

- GC pause duration and pause frequency.
- GC CPU/time if exposed by the runtime or exporter.
- Allocation rate and heap occupancy.
- Allocation stalls or collector-specific events in logs/JFR when using ZGC.
- Shifts in p95/p99 latency coinciding with heightened GC pressure.

Not every collector emits identical metrics or events. When running Generational ZGC on Java 21, use GC logs and JFR to investigate allocation stalls, concurrent cycles, and pauses; do not assume a generic Micrometer metric captures every ZGC behavior.

Alerts should be impact-based: GC pauses breaching SLOs, persistent allocation stalls, exhausted heap headroom, or falling throughput. Frequent GC cycles alone are not inherently a fault; GC is normal JVM operation.

## 12. Alerting on Threads, Virtual Tasks, and Schedulers

In Java 21 applications using virtual threads, platform thread counts do not represent live virtual threads or tasks. `ThreadMXBean` measures platform threads; task metrics must be instrumented at the application layer or observed via JFR.

Useful metrics include:

- Live/peak platform threads to catch thread pool or thread leaks.
- Application tasks active, started, completed, and failed when spawning virtual-thread tasks.
- Task duration, queue/wait times, and tasks waiting on semaphores/dependencies.
- JFR `jdk.VirtualThreadPinned` events to investigate pinning on Java 21.
- CPU, scheduler pressure, and task submission errors if recorded by the runtime.

Do not alert solely because virtual thread counts are high. An I/O-bound workload legitimately has many waiting virtual threads. Combine active task counts with task duration, request latency, dependency saturation, heap, and CPU.

## 13. Alerting on Connection Pools and Queues

Connection pools and queues are often the first places dependency saturation surfaces:

| Metric | Signal to monitor |
|---|---|
| Active/max connections | Pool repeatedly hovering near maximum |
| Pending/waiting borrowers | Sustained climb in tasks waiting for a connection |
| Connection acquisition timeouts | Requests failing to obtain a connection before deadline |
| Queue depth | Work accumulating faster than it is drained |
| Queue wait time | Tasks waiting too long before execution |
| Rejected tasks/requests | Admission control shedding incoming work |
| Retry count | Retries potentially amplifying load on a dependency |

When a pool hits maximum, increasing the pool size is not always the right fix. Databases have their own connection limits and processing ceilings; enlarging the pool can overload the database further. Inspect query latency, transaction duration, total connections across all instances, and database configuration.

Unbounded queues can disguise overload by turning failures into wait time and memory consumption. Prefer bounded queues, timeouts, backpressure, and early rejection per the service contract.

## 14. Example Prometheus Alert Rules

An illustrative rule group for heap, container memory, CPU throttling, and HTTP error ratio:

```yaml
groups:
  - name: java-service-resources
    rules:
      - alert: JavaHeapUsageHigh
        expr: |
          sum by (application, instance) (jvm_memory_used_bytes{area="heap"})
          /
          sum by (application, instance) (jvm_memory_max_bytes{area="heap"} > 0) > 0.85
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Java heap usage is high"
          description: "Heap usage has remained above 85% for 10 minutes."

      - alert: ContainerMemoryNearLimit
        expr: |
          container_memory_working_set_bytes{container!="", image!=""}
          /
          container_spec_memory_limit_bytes{container!="", image!=""} > 0.90
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Container memory is near its limit"
          description: "Check heap, native memory, direct buffers and container limit."

      - alert: ContainerCpuThrottlingHigh
        expr: |
          rate(container_cpu_cfs_throttled_periods_total[5m])
          /
          rate(container_cpu_cfs_periods_total[5m]) > 0.20
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Container CPU throttling is elevated"
          description: "Correlate throttling with latency, throughput and CPU quota."
```

These expressions are examples; verify exact metric names, labels, and aggregation logic in your actual system. For containers without a memory limit, filter out those series accordingly. Add `job`, namespace, cluster, or workload labels matching your organization's monitoring model to avoid aggregating unrelated instances.

HTTP error-ratio alerts should use request-count metrics produced by application instrumentation. Example using common Micrometer metrics:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m])) > 0.02
```

The 2% threshold is illustrative only. Low-traffic services may need a minimum request count guard or multi-window burn-rate alerts so a single failed request does not page on-call. For services with SLOs, prefer error-budget burn-rate alerts over a fixed traffic-blind percentage.

## 15. Designing Actionable Alerts

A good alert should communicate:

- Which resource or SLO is affected.
- The instance/service/cluster scope.
- Severity and sustained duration.
- Relevant metrics and dashboards.
- The first action to take or the runbook to open.

Suggested severity tiers:

| Tier | Example | Action |
|---|---|---|
| Info | Heap climbs during bursts but recovers after GC | Observe dashboard; do not page |
| Warning | Sustained rise in CPU throttling or pool waits | Investigate during business hours; review capacity |
| Critical | Container memory near limit, rising `OOMKilled`, or rapid SLO burn | Page on-call and execute the runbook |

Never alert on a single sample. Use `for` clauses, moving windows, or burn-rate logic to filter noise, without making wait durations so long that real incidents go unnoticed. Every alert must have an owner and a clear follow-up action; if nobody needs to act when it fires, a metric/dashboard may suffice.

## 16. Securing Health and Metrics Endpoints

Health and metrics endpoints can expose dependency names, database status, versions, internal configuration, or infrastructure details. In production:

- Expose only strictly necessary endpoints.
- Never return exception messages, connection strings, internal hostnames, or credentials in health details.
- Restrict management endpoint access with network policies, private interfaces, authentication, or appropriate gateways.
- Never expose Prometheus scrape endpoints to the public Internet without an explicit requirement and proper protections.
- Separate permissions for reading metrics from permissions for accessing business APIs if the platform supports it.
- Keep health responses small and fast so probes do not become an additional load source.

If using a dedicated management port, ensure probes still verify the primary server's health. A healthy management endpoint does not prove the user-facing listener is still operational.

## 17. Testing Health Checks and Alerts Before Deployment

Do not merely verify that endpoints return HTTP 200 during normal operation. Verify state transitions:

1. Startup incomplete: startup probe has not succeeded yet, and liveness/readiness do not restart the instance prematurely.
2. Startup complete: liveness and readiness report `UP`.
3. Mandatory dependency disconnected: readiness transitions to `DOWN`, while liveness stays `UP` if the process remains healthy.
4. Optional dependency disconnected: readiness does not necessarily fail the whole instance; dependency-specific alerts still fire.
5. Application begins shutdown: readiness switches to `DOWN` to stop receiving traffic before the process exits.
6. Heap/container memory rises: metrics and alerts fire according to configured thresholds and durations.
7. CPU throttling or pool saturation: dashboards display the relevant metrics and alerts clearly identify scope.
8. Health endpoint hangs: probe timeout and restart/readiness behavior match configuration.

Test alert rules with synthetic data or rule tests in your monitoring CI pipeline. Test both firing and resolution so alerts do not stay stuck after recovery.

## 18. Production Checklist

Before releasing, confirm:

1. Startup, liveness, and readiness have distinct purposes and separate endpoints.
2. Liveness avoids depending on databases or external services.
3. Readiness includes only dependencies mandatory for accepting traffic.
4. Health indicators enforce timeouts, have no side effects, and do not overload dependencies.
5. Probe timeouts and failure thresholds are grounded in real startup times and latencies.
6. Health and metrics endpoints are secured and expose no sensitive data.
7. Heap and container memory are monitored independently.
8. CPU usage, throttling, GC pressure, and request latency are correlated.
9. Virtual task metrics have a clear scope and are not confused with platform thread counts.
10. Connection pools, queue depth, wait times, and rejections have appropriate alerts.
11. Alerts specify owners, severity, sustained duration, and runbooks.
12. Failure and recovery transitions have been tested in a production-like environment.

## Conclusion

Health checks must separate startup, liveness, and readiness so the platform knows when to wait for initialization, when to restart, and when merely to stop routing traffic. Liveness should focus on process progress; readiness evaluates mandatory dependencies and capacity to accept requests. Metrics and alerts must track heap alongside container memory, CPU throttling, GC, threads/tasks, connection pools, and queues. Set timeouts, thresholds, and durations from SLOs and empirical data; secure management endpoints, test both failure and recovery states, and tie every alert to a concrete operational action.
