# Health Checks and Distinguishing Alive, Ready, and Successfully Processing

## Learning Objectives

After this lesson, learners can:

- Distinguish liveness, readiness, and startup probes in Kubernetes.
- Explain what the OpenTelemetry Collector health check endpoint actually verifies.
- Recognize the limitations of the current health check extension and pipeline health reporting.
- Distinguish between Collector running, able to receive telemetry, and successfully exporting telemetry.
- Design probes to avoid restarting Collector solely because a backend is temporarily unavailable.
- Combine health endpoints, Collector self-telemetry, logs, and canary telemetry for end-to-end checks.
- Choose timeout, period, and failure threshold values suited to deployment characteristics.
- Diagnose scenarios where Collector reports healthy yet data never reaches the backend.

## 1. Why Is a Healthy Status Alone Insufficient?

OpenTelemetry Collector is an intermediary process that receives, processes, and forwards traces, metrics, and logs to destination systems. During operation, multiple distinct states exist:

- The Collector process is alive and able to continue running.
- Collector has finished starting up and can accept work.
- The receiver is ingesting telemetry.
- Processors are handling data as configured.
- The exporter is sending data to the destination.
- The backend is receiving and storing data for querying.

An HTTP health endpoint returning success does not automatically prove every step above succeeds. For example, Collector may run normally while the backend loses connectivity; the health endpoint continues responding while the exporter retries and queues grow.

When designing health checks, separate three questions:

1. **Liveness:** is the process still running or hung/corrupted to the point where a restart is needed?
2. **Readiness:** should this instance accept additional work or remain in Service endpoints?
3. **Processing/export success:** is telemetry actually flowing through the pipeline and reaching destination systems?

These three questions serve three distinct operational actions. Collapsing them into one endpoint and using it for every decision can trigger unnecessary restarts or mask data delivery failures.

## 2. Liveness, Readiness, and Startup Probes

Kubernetes provides three commonly used probe types:

| Probe | Question | On Failure |
|---|---|---|
| `startupProbe` | Has the container finished starting up? | Kubernetes delays liveness/readiness checks; if startup fails `failureThreshold` times consecutively, the container restarts |
| `livenessProbe` | Is the container alive and able to continue running? | After the configured number of failures, Kubernetes restarts the container |
| `readinessProbe` | Should the container receive new traffic/work? | The Pod is removed from Service endpoints until readiness succeeds again |

### 2.1. Liveness

Liveness detects hung processes, deadlocks, or unrecoverable states. When liveness fails enough times, kubelet restarts the container.

Do not tie liveness directly to telemetry backends. If a backend goes down temporarily, Collector can keep ingesting data, buffering it in queues, and retrying. Repeated restarts during a backend outage wipe in-memory data and add load to the system.

### 2.2. Readiness

Readiness indicates whether a Pod should continue receiving new work. When readiness fails, Kubernetes removes the Pod from matching Service endpoints. The container keeps running and kubelet continues probing to restore the Pod once ready.

For a gateway Collector, readiness can control whether applications send new telemetry to it. However, if readiness only checks the default HTTP health endpoint, it may reflect only the health state known to the extension rather than guaranteeing backends are receiving data.

For an agent/DaemonSet Collector, traffic is typically sent to the node-local Collector. Using readiness to drop the Pod from a Service may not affect every telemetry sending path. Understand how applications locate endpoints and how traffic is routed.

### 2.3. Startup Probe

Startup probes serve processes with long startup times, such as loading huge configs, initializing many components, or recovering persistent queues. While the startup probe has not yet succeeded, Kubernetes does not run liveness or readiness probes.

This prevents a liveness probe from killing a Collector that is still starting legitimately. Once startup succeeds, readiness and liveness run on their configured schedules.

## 3. OpenTelemetry Collector Health Check Extension

Collector provides a Health Check extension exposing an HTTP endpoint to inspect Collector health status. Configure it under `extensions` and enable it in `service.extensions`. Component documentation currently marks this extension as alpha, so check stability and support in your exact distribution/version before relying on it as a critical operational control.

Basic configuration example:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
    path: /

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration. Configure proper TLS and authentication for exporters; health endpoints must also restrict network access according to deployment topology.

Key points:

- The extension typically uses port `13133` and default path `/`.
- The default endpoint usually binds to `localhost`; setting `0.0.0.0` allows probes from outside the container's network namespace, though it opens the endpoint on all interfaces.
- Declaring the extension under `extensions` alone is not enough; it must be listed in `service.extensions` to activate.
- One extension can serve as the endpoint for liveness or readiness depending on probe design.

The Health Check extension is a diagnostic extension. It does not sit inside traces, metrics, or logs pipelines and does not send synthetic transactions through to backends.

## 4. What Does the Health Endpoint Check?

The health endpoint reflects the status reported by the version and operating mode of the Health Check extension. It can indicate whether the extension/Collector is ready per Collector's published lifecycle.

This endpoint does not independently verify that:

- The OTLP receiver has ingested real telemetry requests.
- Every processor succeeded on every record.
- Exporters successfully delivered every batch.
- Destination backends persisted data to storage.
- No partial success or rejected telemetry occurred.
- No queue backlog or dropped data exists.

Therefore, interpret an HTTP 200 strictly according to the contract of your health endpoint. Never interpret it as end-to-end proof that traces, metrics, and logs were stored in backends.

## 5. Ready/NotReady and Health Check Extension Limitations

In legacy compatibility mode of the Health Check extension, Ready/NotReady state drives the endpoint response:

- `Ready()` causes the health endpoint to return HTTP 200 OK.
- `NotReady()` causes the health endpoint to return HTTP 503 Service Unavailable.

This is a health status reported by Collector or integrated components via lifecycle hooks. It is not a live export test sending a span or log record to the backend.

Some older docs and configs include `check_collector_pipeline` fields such as `enabled`, `interval`, or `exporter_failure_threshold`. Current Collector Contrib documentation warns this feature does not work as expected; in the newer health check transition branch, these fields are deprecated and ignored. Do not rely on those legacy settings to conclude pipelines are exporting successfully.

The Health Check extension is transitioning toward component status reporting. How broadly components emit status remains version-dependent and still evolving. Verify your exact Collector distribution and version before depending on specific status states.

## 6. Health Check Extension V2 and Component Status

Health Check extension V2 is designed to aggregate status across components using status events. Documented states include:

| Component Status | Meaning |
|---|---|
| `Starting` | Component is starting up |
| `OK` | Component is operating normally |
| `RecoverableError` | Component encountered a temporary error and may self-recover |
| `PermanentError` | Component is in a degraded state requiring human intervention |
| `FatalError` | Collector hit a critical error and will terminate |
| `Stopping` | Component is shutting down |
| `Stopped` | Component has stopped |

V2 can expose HTTP and gRPC health services and aggregate health at both Collector and pipeline levels from component status events.

At the time this documentation was written, Health Check extension V2 remains in development and is not included in official distributions; testing it may require building a custom Collector. Component status reporting is also not yet implemented uniformly across all components. Do not assume V2 is available or identically stable across all Collector builds.

### 6.1. Recoverable and Permanent Errors

`RecoverableError` represents conditions from which a component can recover automatically, such as transient send failures. Tying every recoverable error to readiness can cause a brief backend outage to yank many Collectors out of service simultaneously.

`PermanentError` indicates a degraded condition needing human intervention. Collector may stay running, yet restarts might not fix the root cause. Making `PermanentError` fail liveness can cause Kubernetes to restart continuously without resolving the error.

When driving probes from component health, explicitly decide which error classes affect readiness versus liveness. A degraded state may warrant alerts and config fixes rather than automatic restarts.

## 7. Why Shouldn't One Health Check Serve All Purposes?

Suppose Collector ingests OTLP normally while the backend loses connectivity:

~~~text
Spring Boot application
        |
        v
Collector receiver       HTTP health endpoint: 200
        |
        v
Processor
        |
        v
Exporter ----------------> Backend unreachable
        |
        v
Retries / queue / export errors
~~~

In this situation:

- The Collector process remains alive.
- Collector may continue ingesting telemetry.
- The exporter retries while the queue grows.
- Data is not guaranteed to reach the backend.

If liveness depends on the backend and fails while the backend is down, Kubernetes may restart Collector. That can wipe data in in-memory queues, discard retry state, and trigger synchronized reconnect storms.

Conversely, if the health endpoint always returns 200 while receivers are misconfigured, backends receive nothing, and queues fill up, watching only the health endpoint will miss the outage.

The solution is to use probes for process lifecycle, metrics/logs for pipeline visibility, and canaries to verify the end-to-end path.

## 8. Kubernetes Probes Example

The Deployment example below uses startup and readiness probes over the HTTP health endpoint. Liveness uses a TCP socket check to verify the health listener remains open; this does not confirm backends receive telemetry.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.XXX
          args:
            - --config=/etc/otelcol/config.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: health
              containerPort: 13133
          startupProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            tcpSocket:
              port: health
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

The image tag `0.XXX` is a placeholder; replace it with a specific tested Collector tag. ConfigMaps or volume mounts supplying `config.yaml` must be included in actual deployment manifests.

This example demonstrates distinct roles:

- The startup probe waits for the HTTP health endpoint to respond during startup.
- The readiness probe uses health status to decide whether the Pod receives new traffic.
- The liveness probe checks only that the health endpoint TCP listener stays open.

A TCP socket probe does not prove the HTTP handler works or that pipelines export successfully. If detecting a hung HTTP server is needed, an HTTP liveness probe can be used—provided liveness does not flip unhealthy due to recoverable downstream errors.

If the exact same HTTP endpoint serves both liveness and readiness, a single 503 status fails both probes. Readiness pulls the Pod out of the Service; liveness restarts the container after `failureThreshold`. Verify that behavior is intended before sharing one endpoint.

## 9. Designing Probes by Collector Deployment Model

Collector can be deployed in several topologies:

| Model | Role | Considerations |
|---|---|---|
| Agent/DaemonSet | Receives local telemetry from node workloads | Pod readiness may not govern direct `localhost` or host-port paths |
| Gateway/Deployment | Receives telemetry from many apps via a Service | Readiness controls which gateways the Service picks |
| Sidecar | Receives telemetry from one application or Pod | Collector and app share a lifecycle; avoid cascading probe restarts |
| Stateful gateway | Holds queues or persistent state | Startup may need recovery time; liveness should not depend on transient backends |

For gateways, readiness helps load balancers stop sending requests to instances unable to take more work. For agents, check whether applications send via DNS/Service, host port, or `localhost` before expecting readiness to reroute traffic.

## 10. Distinguishing Receiver Accepted from Exporter Success

Collector can accept a batch from an application yet fail to export it to a backend. Observe each stage separately:

1. **Receiver accepted:** the receiver ingested telemetry and handed it to the pipeline per component contract.
2. **Processor outcome:** processors may modify, filter, sample, or refuse data.
3. **Exporter attempt:** the exporter begins sending data to the target.
4. **Exporter success/failure:** the send succeeds or fails per protocol response.
5. **Backend persistence:** the target system processes and stores data via its own mechanisms.

Even exporter success only confirms the next-hop receiver accepted the request at the protocol level. It does not prove data is durably persisted or immediately queryable.

When Collector sends to another Collector, each hop has its own receiver and exporter outcomes. Success at one hop does not prove the final hop completed.

## 11. Using Collector Self-Telemetry to Monitor Pipelines

Collector can export internal metrics tracking receiver, processor, exporter, and resource states. Useful signal groups include:

- Spans, metric datapoints, and log records received by receivers.
- Volume of data refused by receivers.
- Volume of data successfully sent by exporters.
- Number of failed exporter sends.
- Queue size and queue utilization ratio.
- Number of enqueue failures.
- CPU, memory, file descriptors, and garbage collection.
- Processing or export durations where provided by components.

Internal metric names and labels can change by Collector version, distribution, and telemetry config. Inspect the live metrics of your running binary before building dashboards or alerts; do not copy names blindly from another version.

Steady increases in successful sends alongside rising failed sends can indicate active retries or partial exports. Check deltas over time, queues, and logs to assess severity.

### 11.1. Recommended Alerts

Create alerts for:

- Exporter send failures exceeding thresholds over a sustained window.
- Abnormal increases in receiver refused data.
- Queue utilization near capacity or rising continuously.
- Non-zero enqueue failures.
- Zero telemetry exported while receivers still accept data.
- Memory approaching container limits.
- Collector restarts or crash loops.
- Pipeline throughput dropping sharply below baseline.

Do not alert on a single absolute sample. For instance, an exporter may fail a few sends during a backend rollout and then recover on retry. Watch failure rates, duration, and queue impact.

## 12. Canary Telemetry for End-to-End Verification

Health endpoints and self-telemetry report Collector's state, whereas a canary validates the entire path from producer to backend.

Canary telemetry is a synthetic test signal with a stable identifier emitted periodically:

~~~text
Canary producer
      |
      | OTLP trace / metric / log
      v
Collector receiver
      |
      v
Processor pipeline
      |
      v
Exporter
      |
      v
Backend
      |
      v
Canary query / alert
      |
      v
Confirm data appears within expected deadline
~~~

A canary can emit a span, a metric measurement, and a log record carrying a resource attribute such as `telemetry.canary=true`. A backend or periodic checker queries to confirm the data appears within a defined SLA.

When designing a canary:

- Use a dedicated service/resource such as `telemetry-canary` so it is not confused with business traffic.
- Include an identifier or timestamp sufficient to distinguish each run.
- Cap emission frequency and retention.
- Ensure filters and sampling policies do not accidentally drop canary signals.
- Test each signal separately because traces, metrics, and logs traverse distinct pipelines.
- Alert when the canary fails to appear within the allowed window.

Canaries verify the real path better than an HTTP health endpoint, though they have caveats: backend queries can lag due to indexing or batch intervals. Pick realistic timeouts and separate lost telemetry from delayed arrival.

## 13. Distinguishing Transient Errors from Actionable Failures

Not every pipeline error calls for restarting Collector.

| Situation | Typical Appropriate Response |
|---|---|
| Backend temporarily unreachable | Retry, queue, alert; keep Collector running if resources allow |
| Queue growing but capacity remains | Monitor trend and restore backend |
| Queue full | Urgent alert, check throughput/capacity; new data may be rejected |
| Wrong endpoint configuration | Fix config and perform controlled rollout |
| Expired credentials | Update secret/credentials; restart only if component requires reload |
| Collector deadlock or hung process | Liveness probe can trigger restart |
| Component hits `PermanentError` | Investigate and fix root cause; restarts usually do not help |
| Pod starting or recovering queues | Give `startupProbe` sufficient window |

A restart is a process recovery action. It does not fix wrong endpoints, credentials, quotas, schemas, or backend outages.

## 14. Health Endpoint Configuration and Security

Health endpoints can disclose Collector's operational state. Do not expose them to the Internet or untrusted networks.

Recommended practices:

- Bind to `localhost` if probes can access from the same network namespace.
- If Kubernetes probes access via Pod IP, bind only the needed interface and restrict via NetworkPolicy.
- Never expose health ports via a public `LoadBalancer`.
- If required by your environment, configure TLS and authentication on the health service as supported by the extension.
- Separate health ports from OTLP ports and debug ports.
- Do not include secrets or sensitive configs in response bodies.
- Restrict access to pprof, zpages, and other diagnostic endpoints.

Binding `0.0.0.0` in examples only illustrates probing from outside the container. In real deployments, select interfaces and network policies carefully.

## 15. Timeout, Period, and Failure Threshold

Probe parameters should reflect actual startup times and recovery behavior:

| Parameter | Meaning | How to Choose |
|---|---|---|
| `initialDelaySeconds` | Wait before the first probe | Useful when not using a startup probe |
| `periodSeconds` | Interval between probes | Balance sensitivity and probe load |
| `timeoutSeconds` | Wait per probe attempt | Greater than normal latency with headroom |
| `failureThreshold` | Consecutive failures before action | Avoid restarts or Pod eviction on brief glitches |
| `successThreshold` | Consecutive successes to restore readiness | Typically used to prevent flapping |

Startup probes multiply `failureThreshold` by `periodSeconds` for the maximum startup window. For example, `periodSeconds: 5` and `failureThreshold: 24` allow roughly 120 seconds, excluding probe execution time.

Do not inflate timeouts to mask a hung endpoint. Do not make periods so short that kubelet floods Collector with unnecessary health checks. Use `startupProbe` for slow startups rather than setting massive `initialDelaySeconds` on every probe.

## 16. Diagnosing Collector Healthy Yet Telemetry Not Reaching Backend

When the health endpoint returns 200 while the backend lacks data, check stage by stage:

1. Confirm the Java/Spring Boot application exports to the right Collector endpoint.
2. Check whether the receiver is ingesting telemetry.
3. Check whether processors filter, sample, or transform away the data.
4. Inspect exporter endpoint, DNS, TLS, authentication, and quotas.
5. Inspect exporter send failures and retries.
6. Check sending queue occupancy, capacity, and enqueue failures.
7. Verify the backend accepts telemetry without partial-success rejections.
8. Check batching, flushing, indexing delays, and retention.
9. Send a canary and query the backend end-to-end.
10. Compare Collector self-telemetry counts against backend data volumes.

The health endpoint remains useful: it confirms Collector is responsive. To verify data arrives at its destination, inspect pipeline metrics/logs and the backend.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container restarts continuously during backend outage | Liveness tied to exporter status | Decouple liveness from downstream failures |
| Pod healthy yet backend has no traces | Health endpoint reflects only Collector status | Inspect receiver, processors, exporter, and canary |
| Pod fails to become Ready after deploy | Health extension disabled or wrong endpoint/path | Check `service.extensions`, port, and probe path |
| Startup probe fails on slow Collector startup | Startup window too short | Use `startupProbe` with an adequate failure threshold |
| Readiness always passes even when exporter fails | Health endpoint does not check end-to-end exporting | Monitor exporter metrics and canaries |
| Readiness failure evicts entire gateway tier | Probe tied to generic recoverable or backend errors | Tune readiness policies and replica counts |
| Liveness restarts Collector on `PermanentError` | Degraded state used as restart trigger | Handle actionable errors via alerts/runbooks |
| Health endpoint unreachable by kubelet | Bound to `localhost` or mismatched port/path | Check endpoint bind and network namespace |
| Health endpoint exposed publicly | `0.0.0.0` bind without network restrictions | Apply NetworkPolicy/firewall and proper interface binding |
| Canary fails despite 200 health endpoint | Pipeline or backend outage | Trace stage by stage and check indexing delay |

## 18. Probe Implementation Workflow

A practical workflow to apply:

1. Determine whether Collector runs as agent, sidecar, or gateway.
2. Identify the endpoint exposed by the Health Check extension and your version's status contract.
3. Choose liveness conditions reflecting only when the process must restart.
4. Choose readiness conditions aligned with accepting additional telemetry.
5. Add a startup probe if startup can exceed normal probe windows.
6. Never treat transient backend errors as liveness failures.
7. Configure probe paths, ports, timeouts, periods, and thresholds.
8. Restrict health endpoint access with network policies.
9. Enable Collector self-telemetry and build exporter/queue dashboards.
10. Create canaries for end-to-end checks if backend arrival confirmation is required.
11. Test backend outages, full queues, Collector restarts, and bad configs in staging.
12. Confirm each probe drives the right action: restart, Service removal, or alert only.

## 19. Operational Principles

Liveness should answer whether Collector needs restarting. Readiness should answer whether the instance should accept more work. Startup probes give the process time to initialize. Do not use a single endpoint with unclear semantics for all three actions.

The Health Check extension verifies the status Collector publishes, not that telemetry landed in backend storage. To validate pipelines, monitor receiver/exporter metrics, queues, logs, and canary telemetry. Separate transient errors from actionable failures to prevent pointless restarts and avoid losing queued data.

## References

- [OpenTelemetry Collector — Health Check Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckextension)
- [OpenTelemetry Collector — Health Check Extension V2](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckv2extension)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)

## Conclusion

Liveness, readiness, and startup probes trigger three distinct actions in Kubernetes: restarting the process, removing the Pod from Service endpoints, or waiting for Collector initialization. The Health Check extension reports Collector status per its version contract, but HTTP 200 does not prove receivers, processors, exporters, and backends all processed telemetry successfully. Separate process failures from downstream errors, monitor self-telemetry and queues, and use canaries when end-to-end confirmation is needed. Proper probe configuration helps Collector recover cleanly without restarting over temporary backend outages.
