# Health Checks and the Difference Between Process Liveness and Serving Readiness

## Objectives

A Jaeger Pod in `Running` state is not necessarily ingesting traces or serving queries successfully. The process may still be alive while its pipeline is congested, Kafka is unreachable, storage rejects writes, or Query cannot read data. Conversely, a temporary storage error does not automatically mean the Jaeger process is wedged and needs a restart. Using a single health check for every purpose easily triggers restart loops or allows traffic to keep hitting an instance that cannot serve requests.

Kubernetes provides three probes with distinct purposes:

- **Startup probe:** determines whether the application has finished initializing before normal checks begin.
- **Liveness probe:** determines whether the process is still alive; consecutive failures cause kubelet to restart the container.
- **Readiness probe:** determines whether the Pod should receive new traffic; failure removes the Pod from Service endpoints without restarting the container.

Jaeger v2 is built on an OpenTelemetry Collector distribution. You can enable the `health_check` extension to expose an HTTP health endpoint for kubelet or monitoring systems. That endpoint reflects the checks evaluated by the extension; it does not by default prove the entire ingest, storage, and Query path is working end-to-end.

After this lesson, you will be able to:

- Distinguish process liveness, startup readiness, and actual serving readiness.
- Enable the health check endpoint in Jaeger v2.
- Configure startup, liveness, and readiness probes for Collector, Ingester, and Query.
- Select appropriate dependency checks without turning transient storage errors into restart loops.
- Use synthetic traces to verify the ingest → storage → Query path.
- Diagnose probe failures, Pod restarts, and `Running` Pods that fail to serve.
- Design shutdowns and rollouts to avoid accepting traffic while an instance stops.

## Three Health Concepts That Must Stay Separate

| Concept | Question | Action on failure |
|---|---|---|
| Startup | Has the application finished starting up? | Kubelet keeps waiting; restarts container if threshold is exceeded |
| Liveness | Is the process alive and free of unrecoverable deadlocks? | Kubelet restarts the container after consecutive failures |
| Readiness | Can the Pod accept and handle new requests for its role? | Kubelet marks Pod unready and removes it from Service endpoints |

Liveness should not depend directly on every external service. If storage or Kafka momentarily loses connectivity, continuously restarting Collectors/Ingesters triggers reconnect storms, wipes caches, and prolongs outages. Liveness should catch dead processes, stuck event loops, or unrecoverable internal states.

Readiness can evaluate work-processing capacity and dependencies required for that role. However, clearly define what "ready" means in your architecture:

- Collector writing directly to storage: if it cannot accept and write traces, readiness may need to reflect write-path availability.
- Collector writing to Kafka: the Collector can keep serving during downstream storage outages as long as Kafka accepts records and has retention capacity.
- Ingester: the process may be alive while offsets stall or storage continuously rejects writes; track consumer lag and write health.
- Query: the process may serve UI pages while unable to query storage; simple health endpoints may miss that.

Readiness depends on design and live signals. Never assign end-to-end semantics to an endpoint that only checks the process.

## Health Check Extension in Jaeger v2

Jaeger v2 uses OpenTelemetry Collector component configuration. The `health_check` extension opens an HTTP endpoint to report service status. Example configuration:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
```

This is a minimal snippet. When merging into a Jaeger configuration, preserve existing extensions and pipelines while adding `health_check` to `service.extensions`. If the extension is omitted from `service.extensions`, the endpoint will not start.

`0.0.0.0:13133` allows kubelet to reach the endpoint via the Pod IP. Open this port only as needed; never expose health endpoints to the Internet. Restrict access with Kubernetes NetworkPolicies or omit public Services for health ports. If enabling TLS or changing the path, ensure probe definitions match the actual endpoint.

### What Does the Health Endpoint Check?

The `health_check` extension reports Collector service status based on checks supported by that extension and version. An HTTP `200` means the health check reports healthy; it does not automatically prove:

- The OTLP receiver ingested an actual span.
- The Kafka producer can publish to a topic.
- The Kafka consumer group is advancing offsets.
- Storage durably committed spans.
- Query can retrieve newly ingested spans.
- Tenant authorization or all UI/API routes work correctly.

Treat this endpoint as a process/component health signal. For external dependencies, use metrics, dependency checks, or separate synthetic transactions. If a Collector version includes pipeline-checking options, verify the schema of your exact built component rather than assuming every Jaeger build supports them.

## Configuring Kubernetes Probes

The following example uses the health endpoint on port `13133`. It illustrates how kubelet applies all three probes; tune timing thresholds to your actual startup latency and load.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-collector
  template:
    metadata:
      labels:
        app: jaeger-collector
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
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
          livenessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1536Mi
```

Here, all three probes hit the same endpoint and therefore receive the same health signal from the extension. Kubernetes still takes different actions: startup protects initialization, liveness triggers restarts, and readiness gates traffic. This config is not yet dependency-aware readiness. If readiness must reflect storage or Kafka, use a dedicated endpoint/check capable of evaluating the serving path; never turn liveness into a dependency check.

### Startup Probe

The startup probe helps when Jaeger needs time to load configs, initialize extensions, establish connections, or warm up. Until the startup probe succeeds, kubelet does not run regular liveness/readiness checks. This prevents liveness probes from killing a process merely because initialization takes longer than the liveness threshold.

In the example, `periodSeconds: 5` and `failureThreshold: 24` provide a maximum startup window of roughly 120 seconds, excluding probe execution time. Pick thresholds based on p95/p99 startup times under busy nodes and slow storage.

### Liveness Probe

Liveness should fail only when the process can no longer recover on its own—for instance, when the HTTP health endpoint stops responding due to a deadlock or stalled internal health handler. Set timeouts and failure thresholds with enough tolerance for CPU throttling or brief GC pauses.

Never configure liveness to fail immediately when Elasticsearch, Kafka, or Cassandra is temporarily unreachable. If liveness depends on backends, one backend outage can trigger simultaneous restart loops across all Jaeger Pods.

### Readiness Probe

Readiness determines whether a Pod receives Service traffic. When the probe fails, the Pod keeps running and can retry dependencies, yet is removed from Service endpoint lists. Once the probe passes again, the Pod returns to Service endpoints.

When pointed at the same process-level health endpoint, readiness only indicates the process/component initialized. To assess actual serving readiness, add role-appropriate checks or external synthetic monitoring. Do not tie readiness to a dependency unnecessary for the current path: for example, a Collector writing to Kafka can stay ready to receive OTLP even when downstream storage behind the Ingester is temporarily down.

## Readiness by Jaeger Role

### Collector Writing Directly to Storage

The Collector receives OTLP and writes to storage. If storage is unavailable without durable buffering, ingest requests may fail. Deep readiness checks can assess the storage write path, though they must avoid overly frequent test queries/writes or creating uncontrolled real data.

Choose one of two policies:

- **Process-only readiness:** keep Pods in the Service so the Collector returns retryable errors to clients when storage fails. Works well when clients retry and avoids pulling all Collectors out of rotation during a backend outage.
- **Write-path-aware readiness:** remove Pods from the Service when storage cannot accept writes and gateways/load balancers can fail over to another backend. Use only if probes accurately check write capability with anti-flapping thresholds/timeouts.

Liveness should still check only the process. A storage outage is not automatically a reason to restart Collectors.

### Collector Writing to Kafka

If Kafka acts as a durable buffer, Collectors can keep accepting and publishing traces while storage is down, provided brokers remain healthy and topics have sufficient retention/capacity. Therefore, Collector readiness should care about publishing to Kafka rather than depending directly on downstream storage behind the Ingester.

If Kafka cannot accept records, Collectors can no longer provide durable ingestion. Monitor producer errors, queue occupancy, and retry capability; readiness may turn false per policy. The default `health_check` extension does not verify Kafka publishing by itself.

### Ingester

The Ingester reads Kafka and writes to storage. A process-level health endpoint can report healthy while consumer lag climbs or offsets stall. Monitor additionally:

- Consumer-group lag by topic/partition.
- Consume rate and storage write rate.
- Exporter queue occupancy and retry errors.
- Paused partitions or stalled offsets.
- Storage backend health, bulk rejections, and latency.

Design Ingester readiness carefully. If no Service routes direct traffic to Ingesters, readiness primarily supports rollouts/orchestration and health dashboards. Do not mark a Pod unready merely because lag is rising while the Pod is actively draining backlog; lag is a capacity signal, not always a serving failure.

### Query

The Query process can stay alive while the storage backend fails to return traces. A process-level health endpoint cannot replace Search/Trace ID lookup checks. A synthetic query can validate read capability, provided it:

- Uses a dedicated, managed canary trace.
- Limits frequency and timeouts.
- Avoids generating heavy load or relying on data subject to early retention deletion.
- Distinguishes auth errors, query errors, and backend outages.
- Never leaks trace data in health responses.

If Query Service lacks a storage-checking readiness endpoint, keep probes at process level and rely on blackbox monitoring for actual queries. Never assume `/` or `13133` executes a Search.

## Health Checks, Dependency Checks, and Synthetic Monitoring

Three testing layers complement each other:

| Layer | Example | Detects | Does not guarantee |
|---|---|---|---|
| Process health | `health_check` extension | Process/component endpoint still responds | Storage or end-to-end ingest/query works |
| Dependency health | Kafka brokers, storage cluster, DNS/TLS | Dependencies are reachable and healthy | Real Jaeger pipelines can process spans |
| Synthetic transaction | Emit canary trace then look up by Trace ID | Ingest → processing → storage → Query path works | All tenants/services/partitions are healthy |

Synthetic tests can run from an external monitoring system or a dedicated job. Use clear canary service/attribute names for easy filtering and isolation from real traffic. If sampling or retention applies to canaries, ensure tests reliably expect traces to be saved and found.

Do not use heavy synthetic transactions as liveness probes. Probes run frequently, adding load and risking restart cascades when storage slows down. Liveness must be fast, cheap, and process-only; synthetic monitoring can run on a schedule with separate timeouts and retries.

## Probe Parameters to Understand

| Parameter | Meaning |
|---|---|
| `initialDelaySeconds` | Wait time before first probe; often unnecessary when using a startup probe |
| `periodSeconds` | Interval between probes |
| `timeoutSeconds` | Maximum duration allowed per probe |
| `successThreshold` | Consecutive successes required to mark healthy; readiness may use values > 1 |
| `failureThreshold` | Consecutive failures before taking action |
| `terminationGracePeriodSeconds` | Grace period allowed for container shutdown after termination begins |

Kubelet evaluates probes periodically, so actual restart/ready transitions are not an exact deadline equal to simple multiplication. Account for probe runtime, scheduling delays, and node pressure.

Do not blindly set `timeoutSeconds: 1` for processes subject to CPU throttling or GC. Overly tight timeouts trigger false negatives. Conversely, overly long timeouts delay deadlock detection and keep Pods unready longer.

## Safe Shutdown and Rollouts

When a Pod is deleted or rolled out, Kubernetes marks its endpoint unready and sends a termination signal per lifecycle rules. Applications need enough time to stop accepting new work and finish in-flight work as supported by components.

For Jaeger:

- Collectors need time to finish active requests and flush/export data per exporter semantics.
- Ingesters need orderly consumer shutdown so offsets are never committed for unpersisted records.
- Query needs to complete active requests or return clean errors during shutdown.
- Gateways/Services must stop routing new requests to terminating Pods.

Set `terminationGracePeriodSeconds` to accommodate p99 request/export latencies and shutdown behavior of your Jaeger version. Never assume every in-memory queue flushes safely on `SIGTERM`; durable Kafka or persistent queues provide recovery independent of Pod lifecycles.

During rollouts, tune `maxUnavailable`/`maxSurge`, configure PodDisruptionBudgets for availability-critical components, and use readiness gates so traffic waits until instances are ready. For Kafka-mode Ingesters, calculate remaining partition-consuming capacity during rolling updates and backlog drain capacity once new Pods join.

## Example Separating Process Health and Synthetic Checks

An operational design can use internal health endpoints for kubelet and a dedicated synthetic job for end-to-end checks:

```mermaid
flowchart TB
    K[Kubelet] -->|GET / on 13133| H[Jaeger health_check]
    H -->|process/component health| K
    M[Monitoring Job] -->|OTLP canary| C[Jaeger Collector]
    C --> S[(Storage)]
    M -->|Search by Trace ID| Q[Jaeger Query]
    Q --> S
    M --> R[Canary result + latency]
```

The health endpoint must respond rapidly without querying storage. The synthetic job testing ingest/query can run slower and alert against SLOs. Dashboard both results separately so operators know whether the process is alive versus whether the system is truly serving.

## Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Pod `Running` yet receives no OTLP | Receiver not bound, wrong Service selector/port, or bad gateway route | Check receiver logs, endpoints, and send test OTLP |
| Health endpoint returns 200 yet traces are missing | Endpoint checks process only; pipeline/Kafka/storage broken | Check exporter errors, Kafka lag, and storage writes |
| Liveness restarts repeatedly during storage outage | Liveness depends on backend or timeout too low | Decouple process-level liveness from dependency health |
| Readiness false while process stays running | Dependency readiness check failing or wrong probe path | Check Pod conditions, probe events, and endpoint response |
| Query UI loads yet Search fails | Query process alive while storage/index fails | Test canary Trace ID; inspect storage and Query logs |
| Ingester health 200 while lag climbs | Health endpoint does not track consumer progress | Check consumer-group lag, partition assignments, and write latency |
| Pod never becomes Ready | Startup probe failing or wrong readiness path/port | `kubectl describe pod`; inspect extension and config |
| Container restarts with `OOMKilled` | Memory limit too low or queue/batch grew too large | Check `lastState`, memory working set, and queue occupancy |
| Probe timeouts under high load | CPU throttling, GC pauses, or overly short timeout | Correlate CPU throttled time, latency, and probe thresholds |
| Restart loop after deploy | Bad `health_check` config or component failed to bind port | Inspect startup logs and mounted config |
| Service keeps routing to failing Pod | Readiness does not reflect serving ability or Service path bypassed | Inspect EndpointSlices and all ingress routes |
| Canary trace not found | Sampling, wrong tenant/service, retention, or indexing delay | Check canary config, Trace ID, storage, and sampling |

### Quick Inspection Commands

```bash
kubectl get pods -n observability
kubectl describe pod jaeger-collector-xxxxx -n observability
kubectl get endpointslices -n observability
kubectl logs jaeger-collector-xxxxx -n observability --previous
kubectl port-forward pod/jaeger-collector-xxxxx 13133:13133 -n observability
curl -i http://localhost:13133/
```

`--previous` reads logs from the prior container instance if the container restarted. EndpointSlice shows which Pods Kubernetes considers ready endpoints for a Service. Use port-forward solely for internal diagnostics; never expose health endpoints to the Internet.

Triage workflow:

1. Check Pod phase, container restart count, and last termination reason.
2. Check events to distinguish probe failures, `OOMKilled`, and node eviction.
3. Call the health endpoint directly via port-forward to verify the process signal.
4. Inspect Services/EndpointSlices and probe paths/ports.
5. Check receiver/exporter errors, Kafka lag, and storage health per role.
6. Emit a canary trace and look it up by Trace ID if end-to-end verification is required.
7. Check CPU throttling, memory usage, queues, and request latency before changing probe thresholds.

## Guided Labs

### Lab 1: Enable the `health_check` Extension

1. Add the `health_check` extension with endpoint `0.0.0.0:13133`.
2. Add the extension to `service.extensions` alongside existing extensions.
3. Mount the config into Jaeger v2 in a test namespace.
4. Port-forward port `13133` and request `/`.
5. Confirm the endpoint returns healthy while the process runs.

### Lab 2: Distinguish Liveness and Readiness

1. Configure startup/liveness/readiness probes as shown in the example.
2. Stop traffic to a Pod by failing readiness in the lab.
3. Observe the Pod keeps running yet disappears from Service endpoints.
4. Trigger a controlled liveness failure and observe the container restart.
5. Restore the probe and confirm the Pod returns to Ready.

### Lab 3: Simulate a Dependency Outage

1. In a test environment, pause storage or Kafka depending on the role.
2. Observe the process-level health endpoint.
3. Check Collector/Ingester/Query metrics and logs.
4. Send a canary trace or execute a Search to verify the serving path fails.
5. Confirm liveness does not trigger restart loops purely from a temporary dependency outage.

### Lab 4: Rollout and Shutdown

1. Configure `terminationGracePeriodSeconds` according to actual processing times.
2. Run a rolling update in a test namespace.
3. Monitor readiness, EndpointSlices, and request failures.
4. In Kafka mode, watch consumer lag and offsets while Ingesters restart.
5. Confirm canary data continues to write and query cleanly after rollout.

**Expected outcome:** distinguish process health from service availability, verify proper probe behavior, and ensure dependency outages do not trigger restart cascades.

## Production Deployment Checklist

- [ ] `health_check` extension is declared and enabled in `service.extensions`.
- [ ] Health endpoint is accessible only on required internal networks.
- [ ] Startup probe allows enough time for initialization and warm-up.
- [ ] Liveness checks only recoverable process state.
- [ ] Readiness accurately reflects traffic-handling capability per role.
- [ ] Liveness never depends directly on Kafka/storage.
- [ ] HTTP 200 from the health endpoint is never treated as proof of end-to-end ingest/query.
- [ ] Collector readiness matches direct-storage or Kafka-buffering mode.
- [ ] Ingesters are monitored via consumer lag, offset progress, and storage write health.
- [ ] Query has a synthetic read check if verifying storage queryability is needed.
- [ ] Synthetic tests use managed canary traces, bounded frequency, and timeouts.
- [ ] Probe timeouts/periods/failure thresholds tolerate reasonable CPU throttling and GC pauses.
- [ ] Shutdown grace periods accommodate in-flight requests and exports.
- [ ] Rolling updates preserve sufficient Collector/Query capacity.
- [ ] Dependency outages and restart behavior have been tested in staging.
- [ ] Dashboards separate Pod health, dependency health, and synthetic availability.

## Key Principles to Remember

Startup probes protect initialization; liveness decides when to restart the process; readiness decides whether a Pod receives new traffic. Jaeger v2's `health_check` extension provides an HTTP signal for service/component health, yet does not automatically prove Kafka, storage, or Query work end-to-end. Keep liveness independent of dependency outages, design readiness around Collector/Ingester/Query roles, and use synthetic traces to test the full ingest → storage → Query path. A `Running` Pod or HTTP 200 health response alone is not enough to conclude the tracing system is serving normally.

## References

- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — semantics, configuration, and behavior of the three probe types.
- [Kubernetes Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — manifest examples and probe thresholds.
- [OpenTelemetry Collector Health Check Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckextension) — health endpoint and extension configuration.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — configuring extensions, receivers, exporters, and service pipelines.
- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — Jaeger deployment models.
