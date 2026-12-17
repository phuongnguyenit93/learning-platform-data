# Startup Probe, Readiness Probe, and Liveness Probe

## Objectives and Context

When running Jaeger v2 on Kubernetes, a container may already be created while the application inside is still loading configuration, initializing receivers, opening storage, or starting the Query API. Conversely, a process may still exist yet be deadlocked, no longer processing requests, or temporarily ineligible to receive traffic. Kubernetes needs clear signals to decide when to wait for application startup, when to include a Pod in a Service, and when to restart a container.

The three probe types serve different purposes:

- **Startup probe:** confirms Jaeger has completed its startup phase. Before this probe succeeds, Kubernetes does not run readiness and liveness probes.
- **Readiness probe:** confirms the Pod can receive traffic according to its active role. If it fails, the Pod is removed from the corresponding Service's EndpointSlice while the container keeps running.
- **Liveness probe:** confirms the process is alive and making progress. If consecutive failures exceed the threshold, kubelet restarts the container.

Jaeger v2 includes the `healthcheckv2` extension, which by default exposes an HTTP health endpoint on port `13133` with path `/status`. You must enable the extension in the Jaeger configuration and bind the endpoint to an address reachable by kubelet. This lesson shows how to configure all three probes, pick sensible thresholds, and avoid turning transient storage outages into restart loops.

## Distinguishing the Three Probe Types

| Probe | Question Answered | On Failure | When Appropriate for Jaeger |
|---|---|---|---|
| Startup | Has Jaeger finished starting up? | Container is stopped and restarted after exceeding failure threshold. | Initializing config, extensions, receivers, query, and storage adapters takes time. |
| Readiness | Should the Pod receive traffic right now? | Pod is marked NotReady and receives no traffic via the Service. | Collector/query is ready to serve its role; suitable pipeline checks can be used. |
| Liveness | Is the process still alive and progressing? | Container is restarted after consecutive failures. | Detecting a hung process or an unresponsive health endpoint. |

A common mistake is using the exact same storage dependency check for both readiness and liveness. When Elasticsearch/OpenSearch temporarily loses connectivity, failing liveness can cause Kubernetes to restart every Jaeger Pod. Restarting does not fix a failing backend and can discard in-memory queues, worsening ingestion loss.

Use liveness for internal failures requiring a process restart. Use readiness to stop routing traffic to Pods unable to serve. Startup probes protect initialization phases that take longer than normal.

## Jaeger v2 Health Endpoint

Jaeger v2 is based on OpenTelemetry Collector and includes the `healthcheckv2` extension. In the Jaeger configuration, declare the extension and enable it under `service.extensions`:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: "0.0.0.0:13133"
      status:
        enabled: true
        path: "/status"

service:
  extensions: [healthcheckv2, jaeger_storage, jaeger_query]
```

This is the health check configuration snippet to merge into your existing Jaeger v2 file; the list of `jaeger_storage`, `jaeger_query`, and pipelines must match your deployment's actual role. If the configuration only runs a collector role or query role, enable only the corresponding extensions.

Key points:

- `healthcheckv2` must be declared in the `extensions` section.
- `healthcheckv2` must be listed in `service.extensions`; declaring it without enabling it will not start the endpoint.
- `use_v2: true` enables Health Check v2 behavior on the extension.
- `http.endpoint: "0.0.0.0:13133"` allows kubelet to reach the endpoint via the Pod IP. Binding only `127.0.0.1` usually prevents HTTP probes from kubelet from connecting.
- `status.enabled` enables the status endpoint; `status.path` sets the `/status` path.

In Jaeger v2.23, management port `13133` and path `/status` serve as the health check endpoint via `healthcheckv2`. This port is separate from OTLP/gRPC `4317`, OTLP/HTTP `4318`, Query/UI HTTP (commonly `16686`), and internal metrics (commonly `8888`).

### Verifying the Endpoint Before Configuring Probes

After deploying the configuration, test it from a machine with Pod access:

```bash
kubectl port-forward pod/jaeger-0 13133:13133
```

In another terminal:

```bash
curl -i http://127.0.0.1:13133/status
```

A healthy response is typically HTTP `200` with a JSON body indicating healthy status. While the process is starting or when the health extension reports an error per configuration, the endpoint may return a non-success code. Do not merely check that the port is open; verify the exact path, status code, and body status.

When Jaeger runs in Kubernetes and minimal container images lack `curl`/`wget`, do not assume you can `kubectl exec` to make HTTP calls from inside. Use `kubectl port-forward`, an ephemeral debug container, or an approved debug pod to inspect the endpoint.

## Configuring the Startup Probe

The startup probe covers the initialization phase. When declared, Kubernetes holds off running readiness and liveness probes until the startup probe succeeds for the first time.

Example:

```yaml
startupProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
  successThreshold: 1
```

With `periodSeconds: 5` and `failureThreshold: 36`, the startup probe gives Jaeger up to roughly 180 seconds to become healthy (36 checks spaced 5 seconds apart, excluding timeout duration and scheduling jitter). If Jaeger is still unhealthy after this window, kubelet stops the container and applies the Pod's restart policy.

Choose thresholds based on P95/P99 startup times under real conditions:

- Remote storage backends may take time for initial connections or checks.
- The Query service may need to load UI configuration and initialize storage readers.
- Collector needs to initialize receivers, processors, exporters, and extensions.
- All-in-one initializes multiple components in one process and may take longer than single-role workloads.

Do not set a startup budget too short, causing Pods to restart continuously while storage or the cluster is coming up. Likewise, do not set it excessively long without alerts, as a misconfiguration could leave a Pod stuck failing startup for a long period.

When a startup probe is present, large `initialDelaySeconds` values on liveness/readiness are usually unnecessary. Those probes begin after the startup probe succeeds.

## Configuring the Readiness Probe

The readiness probe determines whether a Pod receives traffic from a Kubernetes Service. If readiness fails, the Pod transitions to NotReady and EndpointSlices remove the Pod IP from the list of ready endpoints. The container is not restarted solely for failing readiness.

Example using the same health endpoint:

```yaml
readinessProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

With this configuration, the Pod is typically marked NotReady after three consecutive failed checks. Once the endpoint returns success again, the readiness probe keeps running and restores the Pod to the Service after meeting `successThreshold`.

### Readiness by Jaeger Role

Not every Jaeger deployment shares the same readiness criteria:

| Role | Readiness Criteria to Consider |
|---|---|
| Collector | Receivers and the `traces` pipeline can accept/process data as designed. If using direct-to-storage with synchronous writes, decide explicitly whether a storage failure should stop the Pod from accepting traffic. |
| Query | Query HTTP/gRPC listeners and the trace storage read path can serve queries. |
| Ingester | Kafka receiver, pipeline, and storage exporter can continue consuming data per offset/retry policies. |
| All-in-one | Both ingestion and query paths meet the Pod's serving requirements. |

The default health endpoint mainly reflects the state of Jaeger/Collector and components participating in health reporting. It does not by default prove all storage read/write operations are succeeding. If backend-dependent readiness is required, design a dedicated, lightweight check with a timeout; never issue heavy storage queries on every probe interval.

With `healthcheckv2`, you can query the state of a specific pipeline via the `pipeline` query parameter on the status endpoint, e.g., `/status?pipeline=traces`, if supported by your extension version. Cross-check results against your component health configuration. Do not assume this endpoint converts every exporter error into HTTP 503 unless the corresponding component health policy is enabled.

### When Should Readiness Not Depend on Storage?

If collectors send data to Kafka before ingesters write to storage, collectors can still accept traces safely during temporary storage failures because Kafka acts as a durable buffer. Marking collectors NotReady merely because ingester storage is failing can disrupt ingestion unnecessarily.

If collectors write directly to storage with no durable buffer, write-dependent readiness may be appropriate to stop taking additional traffic. However, coordinate this with SDK/agent retries and ensure all receivers do not disappear without alerts.

Readiness is a routing decision, not a composite health metric for the entire system. Define clearly which traffic should stop reaching a Pod when a dependency fails.

## Configuring the Liveness Probe

The liveness probe decides when kubelet must restart a container. It should detect a hung process, deadlock, or an unresponsive health endpoint while the container remains running.

Example:

```yaml
livenessProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

With a 10-second period and a threshold of 3 failures, kubelet restarts the container after roughly three consecutive failed checks. Actual elapsed time also depends on timeouts and probe scheduling.

### Do Not Use Liveness to Check Every Dependency

Do not let liveness fail merely because:

- Elasticsearch/OpenSearch is restarting or temporarily unreachable.
- Kafka brokers are rebalancing or briefly unavailable.
- DNS or networking to the backend is flaky.
- A storage query is slower than the probe timeout.
- The backend returns HTTP 429 due to overload.

These issues are rarely fixed by restarting Jaeger. If all Jaeger Pods restart simultaneously during a storage outage, the system can enter a restart storm, lose in-memory queues, and generate load spikes when restarting together.

`healthcheckv2` includes component health options to reflect recoverable/permanent component errors in status codes. Enabling those options makes `/status` sensitive to pipeline or exporter errors. Do not use an endpoint configured to be dependency-sensitive for liveness if restarting is not the right recovery action. Separate readiness and liveness semantics with distinct endpoints/checkers, or keep liveness scoped to process health.

If the Jaeger process exits on unrecoverable errors, Kubernetes can already restart the container via its restart policy; in that case, an extra liveness probe may not even be necessary. Only add a probe when it detects a stuck state that the process does not handle itself.

## Sample Kubernetes Deployment Configuration

The following example illustrates a Jaeger v2 container with a health endpoint on port `13133`, OTLP/gRPC on `4317`, and OTLP/HTTP on `4318`. Actual storage, receiver, and pipeline configuration is loaded from a separate ConfigMap.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
              protocol: TCP
            - name: otlp-http
              containerPort: 4318
              protocol: TCP
            - name: health
              containerPort: 13133
              protocol: TCP
          startupProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
            successThreshold: 1
          readinessProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
```

In this example, all three probes share the `/status` endpoint to demonstrate the simplest setup. They still have distinct actions and thresholds: startup allows a long initialization window, readiness removes the Pod from the Service, and liveness restarts the container on sustained endpoint failure. Because they hit the same endpoint, they also share health semantics; if readiness needs stricter dependency checks than liveness, design separate endpoints/checkers rather than enabling dependency failures for all three.

The ingest Service only needs to expose OTLP ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
```

Health port `13133` does not need to be exposed via a Service or Ingress for applications. Kubelet probes the Pod IP directly. If an external monitoring system must call the health endpoint, expose it only on a controlled management network and never publicly.

## Choosing HTTP, TCP, gRPC, or Exec Probes

Kubernetes supports multiple probe mechanisms:

| Mechanism | How It Works | When Appropriate |
|---|---|---|
| `httpGet` | Kubelet sends HTTP GET to Pod IP/port/path | Fits Jaeger's `healthcheckv2` `/status` endpoint. |
| `tcpSocket` | Kubelet tests a TCP connection to the port | Only verifies port is open; useful when no HTTP health endpoint exists. |
| `grpc` | Kubelet invokes the gRPC Health Checking Protocol | Use only if Jaeger/extensions implement the standard gRPC health service and the probe matches. |
| `exec` | Kubelet runs a command inside the container | Use only if the image includes required tools and checks incur minimal overhead. |

For Jaeger v2, HTTP GET against `healthcheckv2` is usually the simplest option. A TCP probe on `4317` only proves the OTLP listener is open, not that the pipeline is working. `exec` probes invoking `curl`/`wget` can fail because minimal production images lack a shell or HTTP client, and they spawn a new process on every check.

## Choosing Probe Thresholds and Timings

Key fields:

| Field | Meaning | Selection Guidance |
|---|---|---|
| `periodSeconds` | Interval between probes | Startup/readiness typically 5–10s; liveness typically 10–20s depending on recovery needs. |
| `timeoutSeconds` | Max wait time for a probe response | Internal health endpoints should reply fast; pick slightly above normal latency without being overly long. |
| `failureThreshold` | Consecutive failures before marking failed | Higher for startup; lower for readiness/liveness. |
| `successThreshold` | Consecutive successes to recover | Must be 1 for startup/liveness; readiness may exceed 1 to prevent flapping. |
| `initialDelaySeconds` | Wait time before the first probe | Usually unnecessary to set high once a startup probe is used. |
| `terminationGracePeriodSeconds` | Wait time for container shutdown after liveness/startup failure | Coordinate with Jaeger shutdown duration and required flushing. |

Example startup window:

\[
StartupBudget \approx periodSeconds \times failureThreshold
\]

With `5s × 36`, the nominal budget is about 180 seconds. With liveness `10s × 3`, kubelet typically waits roughly 30 seconds of consecutive failures before restarting, plus timeout and execution scheduling overhead.

Do not set `timeoutSeconds` below the normal node latency during CPU throttling. A health endpoint taking over 1 second under node load does not necessarily indicate a deadlock. Conversely, an overly long timeout delays detection of a genuinely wedged process.

## Probe Flapping and Restart Storms

Probe flapping occurs when an endpoint alternates repeatedly between success and failure. Common causes:

- `timeoutSeconds` too low.
- Node CPU throttling or memory pressure.
- Health handler performing heavy storage/network checks.
- Flaky backend with the health endpoint reflecting every transient error.
- `failureThreshold` too low relative to normal variance.
- Too many Pods starting concurrently and competing for resources.

Consequences can include:

- Pods continually cycling in and out of EndpointSlices.
- Traffic piling onto remaining Pods, overloading them too.
- Simultaneous liveness restarts losing in-memory buffers.
- Prolonged startup because the backend is overwhelmed after restarts.
- Increased application retries adding more load onto Jaeger and storage.

To reduce flapping:

1. Use a startup probe with a sufficient budget.
2. Keep liveness simple, checking process health rather than every dependency.
3. Set timeouts based on measured latency.
4. Use readiness to control traffic rather than restarting containers.
5. Tune failure/success thresholds for desired stability.
6. Set sufficient resource requests/limits so the health handler has CPU and memory.
7. Inspect events and metrics before blindly raising thresholds.

## Diagnosing Failed Probes

### Checking Pod Status and Events

```bash
kubectl get pods -n observability -o wide
kubectl describe pod jaeger-0 -n observability
kubectl get events -n observability --sort-by=.lastTimestamp
```

In `kubectl describe`, look for events such as:

- `Startup probe failed`: Jaeger did not return success within the startup budget.
- `Readiness probe failed`: Pod was marked NotReady.
- `Liveness probe failed`: container is about to be restarted.
- `connection refused`: endpoint is not listening on the configured Pod IP/port.
- `HTTP probe failed with statuscode: 404`: wrong path or status endpoint not enabled.
- `HTTP probe failed with statuscode: 503`: health extension reports unready/error state per configuration.
- `context deadline exceeded` or timeout: slow endpoint response, overloaded process, or network path issue.

### Checking Current and Previous Container Logs

```bash
kubectl logs jaeger-0 -n observability
kubectl logs jaeger-0 -n observability --previous
```

`--previous` is useful after a container restart. Look for config parse errors, extensions failing to start, port bind conflicts, storage initialization errors, panics, or out-of-memory kills.

### Checking EndpointSlices

```bash
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-otlp -o wide
```

If a Pod has `Ready=false`, its address is not listed as a ready endpoint on the Service. Verify selectors, labels, and readiness conditions before concluding the Service is misrouting traffic.

### Checking the Health Endpoint and Bind Address

If `kubectl port-forward` reaches `/status` successfully while kubelet probes fail, check whether the endpoint binds `0.0.0.0:13133` or only `127.0.0.1:13133`. Kubelet calls the Pod IP, so a loopback-only listener cannot be probed via Pod IP.

If the endpoint returns 200 while ingestion still fails, the health check may only confirm process/pipeline health rather than backend write health. Also inspect:

- `otelcol_receiver_accepted_spans` and `otelcol_receiver_refused_spans`.
- `otelcol_exporter_sent_spans` and `otelcol_exporter_send_failed_spans`.
- Jaeger storage exporter logs.
- Elasticsearch/OpenSearch cluster health, write rejections, and disk watermarks.
- Kafka consumer lag if using a Kafka buffer/ingester.

Do not adjust probes to mask exporter/storage errors. Investigate the exact failing layer and decide separately whether readiness should reflect that failure.

## Common Configuration Mistakes

| Mistake | Symptom | Fix |
|---|---|---|
| Forgot to enable `healthcheckv2` in `service.extensions` | Connection refused on 13133 | Add the extension to the service list. |
| Bound only `127.0.0.1` | Port-forward/localhost works but kubelet probe to Pod IP fails | Bind `0.0.0.0:13133` or Pod IP. |
| Used path `/` instead of `/status` | HTTP 404 | Set `status.path: /status` and match the probe path. |
| Used port `8888` as health | Probe reads metrics or returns 404 | Use `healthcheckv2` port `13133`; `8888` is metrics. |
| Liveness checks storage directly | Restart loop during backend outage | Keep liveness on process health; handle dependencies via readiness/alerts. |
| Startup threshold too low | Pod restarts before Jaeger finishes initializing | Increase startup budget to match actual startup duration. |
| Readiness not configured | Pod receives traffic immediately on process start | Add a readiness probe tailored to the role. |
| Probe uses `exec` without curl/wget in image | `exec` fails with command not found | Use an HTTP probe against `healthcheckv2`. |
| Probe timeout too short | Flapping under high node load | Measure endpoint latency and raise timeout carefully. |
| Exposing health port via public Ingress | Leaks internal process/pipeline state | Never publish health ports publicly; restrict to admin networks. |

## Deployment Checklist

- [ ] `healthcheckv2` enabled in configuration and `service.extensions`.
- [ ] HTTP health endpoint bound to `0.0.0.0:13133` or suitable Pod IP.
- [ ] Status endpoint enabled with path `/status`.
- [ ] Verified endpoint returns HTTP success before adding probes.
- [ ] Startup probe budget covers P95/P99 startup duration.
- [ ] Readiness probe reflects traffic readiness for the specific Jaeger role.
- [ ] Liveness probe detects only process failures requiring restart.
- [ ] Storage outage does not cause liveness failure by default.
- [ ] `periodSeconds`, `timeoutSeconds`, and `failureThreshold` chosen based on measurements.
- [ ] Probe port is not exposed publicly via Service/Ingress unnecessarily.
- [ ] Appropriate resource requests/limits ensure stable health handler responses.
- [ ] Pod events, logs, and EndpointSlices checked when probes fail.
- [ ] Exporter/storage metrics inspected separately when health returns success yet traces are not persisted.

## Key Takeaways

Startup probes give Jaeger time to finish initialization; readiness probes decide whether Pods receive traffic through a Service; liveness probes decide when to restart a process. Jaeger v2 provides `healthcheckv2` with the commonly used HTTP endpoint `0.0.0.0:13133/status`. Enable the extension, bind the proper address, and align probe ports and paths.

All three probes can hit the same endpoint in simple setups, though their actions differ. If readiness needs deeper dependency or pipeline checks, separate its semantics from liveness. Never let transient storage errors cause liveness to restart every Jaeger Pod. When probes fail, inspect Pod events, logs, bind addresses, status codes, and EndpointSlices; when the endpoint is healthy yet traces are lost, inspect receivers, exporters, Kafka, and storage separately.

## References

- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): management ports and `healthcheckv2` endpoint `13133/status`.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): collector, query, ingester, and all-in-one roles.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): checking pipelines, receiver/exporter metrics, and storage health.
- [Jaeger v2.23 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): methods for deploying Jaeger v2 on Kubernetes.
- [OpenTelemetry Collector – Health Check v2 Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckv2extension): configuring HTTP status, pipeline health, and component health.
- [Kubernetes – Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probe behavior, failure thresholds, and impact on Pods/Services.
