# Configuring Health Checks, Resource Requests, and Resource Limits

## Learning objectives

After this lesson, you can:

1. Explain the role of the health service in the Backstage backend.
2. Distinguish Kubernetes startup, readiness, and liveness probes.
3. Configure probes based on actual application startup times and runtime behavior.
4. Distinguish CPU/memory requests from limits and understand CPU throttling and OOM kills.
5. Estimate resources for the Backstage backend from load and usage metrics.
6. Manage ephemeral storage for workspaces, tasks, and logs.
7. Combine HPA, PodDisruptionBudget, and rolling updates to maintain availability.
8. Monitor health, CPU, memory, restarts, and plugin errors after deployment.
9. Diagnose probe failures, OOMKilled, evictions, and resource starvation.

> **DEVOPS_BACKSTAGE Context:** A developer portal combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience while integrating DevOps tools, identity management, and safe deployments. The backend may simultaneously serve UI requests, sync the Catalog, execute Scaffolder tasks, call CI/CD providers, and serve APIs. Health checks and resource limits must ensure the portal stays responsive when a plugin or background job faces heavy load.

## 1. Why do health checks and resource limits belong together?

Health checks tell the orchestrator whether an instance can accept traffic or needs restarting. Resource requests and limits govern which node places an instance, how much CPU/memory it can consume, and when it faces throttling or OOM kills.

If probes are too aggressive, brief CPU throttling can cause liveness timeouts and Kubernetes container restarts. If the memory limit is too low, the process gets OOM-killed before probes even report errors. If readiness is too permissive, pods may accept traffic before the database or essential plugins are ready. If readiness depends too heavily on external systems, a single CI provider outage can take the entire portal out of rotation.

Three layers must be designed together:

- **Application health:** the Backstage process and core services are capable of serving.
- **Container health:** Kubernetes knows when to wait, stop routing traffic, or restart a container.
- **Resource envelope:** CPU, memory, and ephemeral storage suffice for normal load, reasonable bursts, and startup.

A passing health endpoint does not replace functional validation. Catalog, Scaffolder, TechDocs, and CI integrations still require dedicated post-deployment smoke tests.

## 2. Backstage's health service

### 2.1. Root Health Service

The Backstage new backend includes a Root Health Service exposing two fundamental endpoints:

| Endpoint | Purpose | Usage |
| --- | --- | --- |
| `/.backstage/health/v1/liveness` | Checks whether the backend process is alive | Kubernetes liveness probe |
| `/.backstage/health/v1/readiness` | Checks whether the backend is ready to serve | Kubernetes readiness probe |

These endpoints are served by the backend. In Kubernetes setups, probes typically hit the container port directly via the Pod IP rather than routing through public ingress.

The port in examples is usually `7007`, though it must match your deployment's actual `backend.listen.port` and `containerPort`. If the app sits behind a reverse proxy with a path prefix, distinguish the portal's public URL from the path kubelet calls directly on the container.

### 2.2. Liveness is not a dependency monitor

Liveness answers: is the process healthy enough to keep running? It should detect unrecoverable states, such as a wedged event loop or server unable to respond to the health handler.

Do not fail liveness merely because:

- PostgreSQL is undergoing brief maintenance.
- An SCM provider or CI provider is temporarily unreachable.
- Object storage is slow.
- A scheduled task or non-essential plugin is failing.

If liveness depends on every external service, an external outage can trigger a restart storm: pods restart simultaneously, database connections are recreated en masse, and the system struggles harder to recover.

### 2.3. Readiness reflects traffic readiness

Readiness indicates whether an instance belongs in Service endpoints and should receive new requests. When readiness fails, Kubernetes marks the pod NotReady and stops routing traffic to it; the container is not restarted solely due to a readiness failure.

For Backstage, readiness should reflect core components that normal requests depend on. If the app registers custom readiness checks for databases or internal services, include only truly essential dependencies with short timeouts. Do not turn readiness into an exhaustive test of every integration.

Verify Root Health Service semantics in your Backstage release and check which health indicators your app registers. Do not assume readiness automatically checks all plugins, providers, or databases unless explicitly configured.

## 3. Distinguishing startup, readiness, and liveness probes

Kubernetes provides three probe types with distinct behaviors:

| Probe | Question | On failure |
| --- | --- | --- |
| `startupProbe` | Has the application finished starting? | After exceeding failure threshold, container is restarted |
| `readinessProbe` | Can the Pod accept traffic? | Pod is removed from Service endpoints |
| `livenessProbe` | Does the container need restarting? | Container is restarted |

### 3.1. Startup probe

The startup probe handles slow-starting applications. While `startupProbe` has not yet succeeded, Kubernetes suppresses readiness and liveness probes. This prevents liveness from killing an app that needs extra time to load plugins, read config, or finish initialization.

For example, a startup probe with `periodSeconds: 10` and `failureThreshold: 30` allows up to roughly 300 seconds before declaring a startup failure. Choose the window based on actual startup duration distributions rather than raising it indefinitely to mask startup bugs.

### 3.2. Readiness probe

Readiness may fail temporarily while the backend warms up or essential dependencies are unavailable. The pod receives no new traffic until the probe passes again.

Avoid setting an overly long `initialDelaySeconds` if `startupProbe` already covers initialization. Once the startup probe succeeds, readiness and liveness begin.

### 3.3. Liveness probe

Liveness should tolerate short spikes and CPU throttling. A probe that is too tight, such as a 1-second timeout while the Node.js event loop is busy, can trigger restarts even when the process would recover on its own.

Liveness should not hit every business endpoint or run heavy queries. Health handlers must be lightweight, fast, and avoid adding load when the backend is already stressed.

### 3.4. Example probe configuration

The example below uses the Backstage new backend's Root Health Service. Values are starting points to tune in staging:

```yaml
containers:
  - name: backstage
    image: registry.example.com/devops-backstage@sha256:REPLACE_WITH_DIGEST
    ports:
      - name: backend
        containerPort: 7007

    startupProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: backend
        scheme: HTTP
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 30

    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: backend
        scheme: HTTP
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 3
      successThreshold: 1

    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: backend
        scheme: HTTP
      periodSeconds: 20
      timeoutSeconds: 5
      failureThreshold: 3
```

In this example:

- The startup probe allows roughly up to five minutes for backend startup.
- Readiness marks the pod NotReady after three consecutive probe failures.
- Liveness requires three consecutive failures before restarting.
- Probes reference the named port `backend`, avoiding port duplication.

Kubernetes HTTP probes run from kubelet to the Pod IP. If the backend binds only to localhost, kubelet cannot reach it; the backend must listen on an appropriate container interface. If using HTTPS or a custom port, update scheme and port to match the real endpoint.

## 4. Choosing probe thresholds from data

### 4.1. Measuring startup duration

Measure time from container start until readiness succeeds across multiple deployments:

- Normal startup with warm caches.
- Cold startup after node replacement.
- Startup during high database latency.
- Startup with full plugin set and pending migrations.
- Startup under node CPU contention.

Use p95/p99 startup durations to size the startup probe budget plus deliberate headroom. If startup times spike suddenly, investigate root causes such as slow plugin initialization, migrations, DNS, secret mounts, or CPU starvation.

### 4.2. Calculating the failure window

For periodic probes, the approximate failure window is:

`periodSeconds × failureThreshold`

For instance, `periodSeconds: 10` and `failureThreshold: 6` equals roughly 60 seconds, excluding timeouts and probe scheduling jitter. This serves as a design estimate; actual Kubernetes scheduling and response times shift detection timing.

- Failure window too short: frequent restarts or pod removals on transient spikes.
- Failure window too long: slow failure detection, traffic waits longer.
- `timeoutSeconds` too low: false negatives under CPU throttling or event loop lag.
- `periodSeconds` too low: probes create unnecessary overhead.

### 4.3. Do not replace monitoring with probes

Probes drive traffic routing and restarts, not comprehensive alerting. Also monitor latency, error rates, event loop delay, DB pools, queue/task backlogs, and external provider errors.

If the health endpoint returns 200 while Catalog ingestion stalls, that is a business or plugin issue requiring dedicated alerts, not necessarily a backend restart.

## 5. CPU and memory requests/limits

### 5.1. How do requests and limits differ?

| Attribute | Meaning | Impact |
| --- | --- | --- |
| CPU request | CPU amount used by scheduler to place pods | Pods are scheduled based on total node requests |
| CPU limit | Maximum CPU a container may consume | Container throttled when exceeding quota |
| Memory request | Memory amount used by scheduler for placement | Used in placement and certain eviction decisions |
| Memory limit | cgroup memory cap | Exceeding limit can trigger OOM kill |
| Ephemeral-storage request | Expected local ephemeral disk usage | Scheduler accounts for local storage capacity |
| Ephemeral-storage limit | Local ephemeral storage cap | Container/pod may be evicted when exceeded |

CPU is compressible (throttlable); memory is not compressible in the same way. When exceeding the memory limit, the kernel OOM killer can terminate the process. Setting memory limits too close to normal usage risks container restarts during bursts or heap growth.

### 5.2. CPU request

CPU requests should reflect typical consumption under representative load. Requests set too low cause overpacked nodes and skewed HPA CPU utilization calculations. Requests set too high reduce pod density and can block rollouts or HPA scaling.

Monitor CPU usage across peak hours and batch/scheduled tasks. For Backstage, account for:

- Frontend HTTP requests.
- Catalog ingestion and refreshes.
- Concurrent Scaffolder tasks.
- Search indexing.
- TechDocs metadata or publishing work if handled by the backend.
- Scheduled tasks and plugin background work.

### 5.3. CPU limit and throttling

CPU limits cap container CPU time per quota period. Once quota is exhausted, the container is throttled until the next period.

Consequences can include:

- Elevated request latency even when average CPU looks modest.
- Node.js event loop slowdowns.
- Health handler timeouts.
- Prolonged Catalog processing and Scaffolder tasks.
- Delayed HPA reactions if relying solely on average utilization.

Some platforms set CPU requests without tight CPU limits for latency-sensitive workloads to avoid throttling during brief bursts. That choice depends on cluster policies, quotas, and node protection needs. If enforcing CPU limits, inspect throttling under real load.

### 5.4. Memory request and limit

Memory requests must cover the steady working set and representative load. Memory limits must leave headroom for bursts, garbage collection, buffers, native memory, and startup peaks.

A Node.js process's memory is not just the V8 old-space heap. RSS also includes young generation, code, native allocations, Buffers/external memory, shared libraries, and runtime overhead. Never set `max-old-space-size` equal to the entire container memory limit.

For example, with a 2 GiB container memory limit, you might test a considerably lower heap cap such as `1280` MiB, then measure RSS and GC under load. This is not a universal recommendation; tune based on Node.js version, plugins, concurrency, and observed profiles.

If the heap cap is too low, the process may crash with `JavaScript heap out of memory` before hitting the container limit. If the heap cap is too high, native memory plus buffers can push RSS past the limit and trigger an OOM kill.

### 5.5. Example resource requests and limits

Initial example for one Backstage backend replica:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 1Gi
    ephemeral-storage: 1Gi
  limits:
    cpu: "2"
    memory: 2Gi
    ephemeral-storage: 3Gi
```

These values only illustrate YAML syntax. Never copy them blindly to production. To choose real settings:

1. Load test with representative entity counts, plugins, and concurrent tasks.
2. Collect CPU usage, memory RSS, heap, GC, event loop delay, and ephemeral storage.
3. Establish p50/p95/p99 baselines over time and per workload type.
4. Pick requests reflecting normal usage with headroom.
5. Pick limits based on bursts, node capacity, and cluster policy.
6. Re-test with HPA and rolling updates to confirm new pods schedule cleanly.

## 6. Managing Node.js memory in containers

### 6.1. Heap does not equal container memory

Node.js V8 manages the JavaScript heap separately, whereas container memory limits apply to the entire cgroup. Measure at minimum:

- `process.memoryUsage().rss`
- `process.memoryUsage().heapUsed`
- `process.memoryUsage().heapTotal`
- `process.memoryUsage().external`
- V8 heap size limit.
- GC duration/frequency if instrumented.

RSS is the key metric to compare against the container memory limit. Low `heapUsed` does not guarantee ample container memory if external/buffer/native memory is high.

### 6.2. Setting a heap cap with headroom

You can pass a V8 heap cap via `NODE_OPTIONS`:

```yaml
env:
  - name: NODE_OPTIONS
    value: --max-old-space-size=1280
```

The example number is in MiB. Leave headroom for memory outside old-space, threads, native libraries, buffers, and GC spikes. Measure container RSS before finalizing.

Never raise the heap cap to mask a memory leak. If heap grows continuously across requests or tasks, check object retention, unbounded caches, retained listeners, or large task outputs.

### 6.3. Impact of concurrency

One backend replica may serve many concurrent requests and Scaffolder tasks. Higher concurrency increases live objects, buffers, response payloads, and database result sets in memory.

When memory grows:

- Limit concurrent tasks for heavy actions.
- Paginate queries and process in batches.
- Avoid holding full archives or large files in memory.
- Use streams where appropriate.
- Set timeouts and cap response sizes.
- Consider dedicated workers for heavy workloads instead of raising limits indefinitely.

## 7. Ephemeral storage and workspaces

### 7.1. What consumes ephemeral storage?

Kubernetes local ephemeral storage typically covers the writable container layer, container logs, and volumes like `emptyDir`. Backstage can create temporary files during:

- Scaffolder task repository checkouts and skeleton rendering.
- Custom actions downloading archives or generating files.
- TechDocs local builds if using the local builder.
- Plugins processing exports or artifacts.
- Application logs written to the filesystem instead of stdout.

A file-heavy task can exhaust storage quickly even while CPU and memory remain normal.

### 7.2. Limiting emptyDir and container storage

Example bounded workspace volume:

```yaml
volumes:
  - name: task-workspace
    emptyDir:
      sizeLimit: 2Gi

containers:
  - name: backstage
    volumeMounts:
      - name: task-workspace
        mountPath: /tmp/backstage-workspaces
```

The mount path must match Scaffolder's or the app's workspace/task configuration. Merely declaring an `emptyDir` does not automatically redirect Backstage workspaces to that volume.

If `emptyDir` uses `medium: Memory`, data resides in tmpfs and counts against the container memory limit rather than local ephemeral disk. Never use memory-backed `emptyDir` for large archives or workspaces without accounting for it in the memory budget.

### 7.3. Cleanup and persistence

Task workspaces are typically transient data. Ensure:

- Workspaces are cleaned up after tasks finish per Scaffolder's lifecycle.
- Retention is set for task logs and serialized workspaces if recovery is enabled.
- File sizes, archive sizes, and file counts are bounded.
- Ephemeral storage usage and evictions are monitored.
- Object storage or artifact repositories hold data needing long-term retention.
- The container filesystem is never treated as durable storage.

The Backstage backend should keep persistent state in a database or appropriate storage provider. When a pod is replaced, essential data must never depend on the container's writable layer.

## 8. QoS, scheduling, and eviction

### 8.1. Kubernetes QoS classes

Kubernetes classifies Pods by CPU and memory requests/limits:

| QoS class | General condition | Behavior |
| --- | --- | --- |
| `Guaranteed` | Every container sets CPU and memory requests equal to limits, all declared | Higher protection priority under node pressure |
| `Burstable` | Has requests/limits but does not meet `Guaranteed` criteria | Common for backend applications |
| `BestEffort` | No CPU/memory requests or limits declared | First affected under node pressure |

QoS class does not replace requests/limits; it influences eviction priority ordering in certain pressure scenarios. Ephemeral-storage requests/limits do not determine CPU/memory QoS classes.

### 8.2. Node pressure and eviction

Kubelet can evict pods when a node runs low on memory, disk, or inodes. Pods with misconfigured requests/limits or usage exceeding requests under pressure may be selected for eviction based on QoS and request overages.

Monitor:

- Node available memory and disk pressure.
- Pod/container working set and ephemeral storage.
- Evicted pod reasons.
- Container restart reasons such as `OOMKilled`.
- Node allocatable capacity versus total scheduled requests.

Do not inspect only a single container's limit. Sum requests and limits across all containers/sidecars in the pod against node allocatable capacity.

### 8.3. Placement and topology

With two or more replicas, consider `topologySpreadConstraints` or `podAntiAffinity` to avoid placing all replicas on one node. This reduces the risk of a single node failure taking down the entire backend.

Ensure the cluster retains enough capacity to schedule new pods during rolling updates. With `replicas=2` and `maxSurge=1`, the scheduler needs resources for the new pod before the old pod terminates.

## 9. HPA, PodDisruptionBudget, and rolling updates

### 9.1. Horizontal Pod Autoscaler

HPA adjusts replica counts based on metrics. For CPU utilization targets, the CPU request serves as the denominator. Without a CPU request, HPA cannot compute CPU utilization as expected.

Example:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: backstage
  namespace: backstage
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: backstage
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

This example uses 70% CPU utilization, min 2, and max 6 replicas for illustration. Pick targets from load tests and latency objectives. HPA requires Metrics Server or a working resource metrics API.

High CPU utilization can stem from an overly low CPU request or genuinely higher load. Check both CPU throttling and request latency before blindly scaling replicas.

### 9.2. Scaling on the right metrics

Backstage can be bottlenecked by CPU, memory, database connection pools, or external API rate limits. CPU-based HPA will not solve every bottleneck.

Consider custom/external metrics if instrumented, such as request rate, queue depth, or Scaffolder task backlog. Avoid scaling on unstable metrics or creating feedback loops: adding replicas causes each pod to run additional local scheduled tasks, increasing backlog or API calls.

Inspect plugin scheduler behavior and background jobs before scaling replicas. If workloads are not designed for distributed execution, add proper coordination or worker architectures.

### 9.3. PodDisruptionBudget

A PDB limits how many pods can be disrupted simultaneously by voluntary disruptions via the Eviction API, such as node drains. A PDB does not replace a Deployment's `rollingUpdate` strategy and does not prevent involuntary node failures.

Example for a two-replica deployment:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: backstage
  namespace: backstage
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: backstage
```

The selector must match pod labels. If a PDB is too strict, node drains can block; if too loose, desired availability may not be preserved.

### 9.4. Rolling updates and capacity

Deployment example:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
```

With `maxUnavailable=0`, the Deployment keeps the desired pod count available throughout updates. `maxSurge=1` allows one extra pod temporarily. The cluster must have enough CPU/memory request capacity for the new pod; otherwise, rollouts stall in `Pending`.

The readiness probe determines when a new pod is considered Available. Misconfigured probes can stall rollouts or send traffic to unready pods.

## 10. Graceful shutdown and traffic draining

When a Deployment replaces a pod, Kubernetes sends `SIGTERM` and waits up to `terminationGracePeriodSeconds` before forceful termination. The backend needs time to stop accepting new requests, finish in-flight requests, and close connections.

Example:

```yaml
spec:
  terminationGracePeriodSeconds: 60
```

Choose the duration based on request durations, task execution models, and backend shutdown behavior. Long Scaffolder tasks will not necessarily finish within the grace period; task recovery and workspace providers must be configured properly to resume after restarts.

Notes:

- Readiness must flip to NotReady once the instance stops accepting new traffic.
- Do not let liveness restart the process during graceful shutdown.
- Avoid needlessly long `preStop` sleeps; they eat into the termination budget.
- Ensure the server closes database connections and resources on exit.
- Test behavior during pod deletion, node drains, and rolling updates in staging.

## 11. Monitoring and alerting

### 11.1. Health and Kubernetes state

Monitor:

- Pod readiness and available replica counts.
- Container restart counts and last termination reasons.
- Deployment rollout progress and Pending pods.
- Probe failures broken down by startup/readiness/liveness.
- Node memory pressure, disk pressure, and evictions.
- HPA desired/current replicas and metric availability.

### 11.2. CPU and memory

Inspect these metrics together:

| Metric | Question |
| --- | --- |
| CPU usage | How much CPU is the process consuming? |
| CPU throttling | Is it frequently hitting quota limits? |
| Memory working set/RSS | How much memory does the container actually hold? |
| V8 heap used/limit | Is the JavaScript heap approaching its cap? |
| GC duration/frequency | Is garbage collection inflating latency? |
| Event loop delay | Is Node.js blocked or CPU-starved? |
| OOMKilled | Was the container killed by the kernel for memory? |

### 11.3. Ephemeral storage

Monitor container writable layers, logs, `emptyDir`, and node filesystems. Alert when usage climbs rapidly or nears quota; inspect task workspace cleanup, archive extraction, and log retention.

### 11.4. Backstage application metrics

Combine Kubernetes metrics with Backstage telemetry:

- HTTP request rates, latency, and error rates.
- Catalog entity processing duration and error counts.
- Scaffolder task counts, durations, and failures.
- Database connection pool usage, query latency, and acquire timeouts.
- External provider latency, rate limits, and errors.

Metric names vary by plugin, version, and instrumentation. Verify actual metric names before creating alerts. Root Health endpoints also do not replace business-flow dashboards and alerts.

### 11.5. Meaningful alerts

Alerts should reflect impact and sustained duration:

- Insufficient Ready replicas over a sustained window.
- Continuous restarts or OOMs.
- Prolonged CPU throttling paired with rising latency.
- Memory working set approaching limit and trending upward.
- Ephemeral storage near quota or node disk pressure.
- Rising Catalog/Scaffolder critical flow errors.
- HPA unable to scale due to missing metrics or node capacity.

Avoid alerting on a single transient probe failure. Combine duration, affected pod count, and user-facing errors.

## 12. Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Startup probe fails | Slow app init, config/DB error, CPU starvation | Container logs, startup duration, DB, resource pressure |
| Readiness fails | Backend not ready or essential dependency failing | Root health response, readiness indicators, DB connectivity |
| Repeated liveness restarts | Overly tight probe, blocked event loop, process deadlock | Restart reason, probe timeout, event loop delay |
| `OOMKilled` | Low memory limit, heap/native growth, high concurrency | RSS, heap, external memory, cgroup limit |
| CPU throttling | Low CPU limit or node contention | Throttled periods, CPU usage, latency |
| Pod `Pending` | Insufficient node request capacity, quotas, or affinity | `describe pod`, scheduler events, node allocatable |
| `Evicted` | Node memory/disk/inode pressure or ephemeral quota | Pod status reason, node conditions, filesystem usage |
| Stalled rollout | New pod not Ready or unschedulable | Deployment conditions, events, probes, HPA, capacity |
| HPA not scaling | Missing CPU request, broken metrics server, poor target | HPA conditions, resource requests, metrics API |
| Scaffolder tasks fail on restart | Inadequate workspace/task recovery | Task events, workspace provider, termination behavior |
| Docs builds fill disk | Builder/workspace not cleaning up | `emptyDir` usage, workspace retention, CI artifacts |

### 12.1. Kubernetes diagnostic commands

```bash
kubectl -n backstage get pods -o wide
kubectl -n backstage describe pod <pod-name>
kubectl -n backstage logs <pod-name> -c backstage --previous
kubectl -n backstage get events --sort-by=.lastTimestamp
kubectl -n backstage top pods
kubectl -n backstage top nodes
kubectl -n backstage describe hpa backstage
kubectl -n backstage describe pdb backstage
```

`top` commands require Metrics Server/resource metrics API. `logs --previous` only returns output if the container restarted and the runtime still retains prior logs.

### 12.2. Distinguishing OOM vs. heap exhaustion

- `JavaScript heap out of memory`: V8 hit its heap limit and the process usually exits itself with a heap message.
- `OOMKilled`: the kernel/container runtime killed the process for hitting the memory cgroup limit.
- `Evicted`: kubelet evicted the pod due to node pressure or ephemeral storage policy.

All three require different fixes. Raising the container memory limit does not fix a leak; raising the V8 heap cap can worsen `OOMKilled` if headroom disappears.

## 13. Deployment and tuning workflow

1. Confirm the Backstage release uses Root Health Service and verify endpoints.
2. Measure startup duration, CPU, RSS, V8 heap, event loop delay, and ephemeral storage.
3. Configure startup/readiness/liveness with intentional timeouts and failure windows.
4. Declare CPU/memory/ephemeral-storage requests.
5. Choose limits per cluster policy and burst profile.
6. If using `NODE_OPTIONS`, set the heap cap below the container memory limit with headroom.
7. Configure workspace volumes and cleanup if Scaffolder/TechDocs need local storage.
8. Verify resource requests can schedule during rolling updates.
9. Configure HPA if the workload needs horizontal scaling and has reliable metrics.
10. Configure PDB for desired availability during voluntary disruptions.
11. Run load tests and rolling updates in staging.
12. Observe probe failures, throttling, OOMs, evictions, and business metrics.
13. Tune one variable at a time to understand its impact.
14. Record baselines, manifests, and release evidence before promoting.

### Pre-production checklist

- [ ] Probes target the right Root Health endpoints for the Backstage release.
- [ ] Startup probe allows enough time for p95/p99 startup with headroom.
- [ ] Readiness reflects traffic capability without depending on every external provider.
- [ ] Liveness is lightweight, fast, and does not restart on transient dependency errors.
- [ ] Probe timeouts/failure windows tolerate brief spikes.
- [ ] CPU/memory requests are grounded in workload measurements.
- [ ] CPU limits are checked for throttling.
- [ ] Memory limits leave headroom for non-V8 RSS memory.
- [ ] `NODE_OPTIONS` does not set old-space equal to total container memory.
- [ ] Ephemeral storage covers task workspaces and logs with cleanup.
- [ ] HPA has CPU requests and a working metrics API if enabled.
- [ ] PDB selector matches pod labels and does not unintentionally block drains.
- [ ] Rolling update has enough capacity for `maxSurge`.
- [ ] Graceful shutdown and termination grace period are tested.
- [ ] Dashboards/alerts cover readiness, restarts, OOMs, throttling, and disk pressure.

## 14. Hands-on exercise: health and resources for DEVOPS_BACKSTAGE

**Scenario:** DEVOPS_BACKSTAGE runs two backend replicas in Kubernetes. The portal runs periodic Catalog ingestion, Scaffolder tasks creating repositories, and CI status integrations. During peak hours, pods occasionally experience CPU throttling, slow requests, and heavy Scaffolder workspace disk consumption.

### Tasks

1. Verify Root Health Service is registered in the backend and both readiness/liveness endpoints are reachable.
2. Measure startup duration across at least several restarts in staging.
3. Configure a startup probe budgeted for p95/p99 startup.
4. Configure separate readiness and liveness probes, avoiding health checks that call CI providers.
5. Run a load test with concurrent Catalog refreshes and Scaffolder tasks.
6. Collect CPU usage, throttling, RSS, heap, GC, and event loop delay.
7. Select CPU/memory requests and limits from measurements.
8. Test a heap cap below the memory limit and observe RSS/GC.
9. Measure ephemeral storage during template checkouts and archive processing.
10. Configure `emptyDir.sizeLimit` and verify workspace cleanup.
11. Enable HPA with an appropriate CPU target; verify new pods schedule cleanly.
12. Configure a PDB and test a node drain in staging.
13. Perform a rolling update while traffic and tasks are active.
14. Verify readiness drains old pods from traffic and graceful shutdown preserves recoverable data.
15. Document probe failures, OOM/throttling observations, and resulting adjustments.

Recording template:

```markdown
# DEVOPS_BACKSTAGE Health and Resource Review

## Runtime
- Backstage version:
- Node.js version:
- Backend port:
- Replicas:
- Container image digest:

## Health probes
- Readiness endpoint:
- Liveness endpoint:
- Startup probe budget:
- Startup p95/p99:
- Readiness period/timeout/failure threshold:
- Liveness period/timeout/failure threshold:
- External dependencies included in readiness:

## Resources
- CPU request/limit:
- CPU usage p95:
- CPU throttling:
- Memory request/limit:
- RSS p95/peak:
- V8 heap used/limit:
- GC duration:
- Event loop delay:
- Ephemeral storage request/limit:
- Workspace peak usage:

## Scaling and availability
- HPA min/max:
- HPA target:
- Metrics API:
- PDB:
- Rolling update maxSurge/maxUnavailable:
- Termination grace period:
- Node capacity headroom:

## Validation
- Startup test:
- Readiness removal test:
- Liveness restart test:
- Load test:
- OOM/throttling observation:
- Workspace cleanup:
- HPA scale test:
- Node drain:
- Rolling update with active traffic:

## Decision
- Resource changes:
- Probe changes:
- Known constraints:
- Alerts:
- Rollback plan:
- Owner:
```

### Self-assessment criteria

- Accurately distinguish startup, readiness, and liveness.
- Choose probe paths matching Backstage Root Health Service.
- Explain why liveness must not depend on every external provider.
- Explain CPU throttling and memory OOM kills.
- Size Node.js heap with headroom outside the V8 heap.
- Calculate requests needed during rolling updates and HPA scaling.
- Control ephemeral storage for Scaffolder/TechDocs workspaces.
- Understand QoS, eviction, PDB, and graceful shutdown.
- Maintain baselines, monitoring, and staging load test results.

## 15. Connecting to DEVOPS_BACKSTAGE capabilities

Health and resource management directly impact developer portal capabilities:

- **Software Catalog:** ingestion and entity processing require suitable CPU, database connections, and background windows.
- **Software Templates:** task checkouts, rendering, archives, and custom actions require ephemeral storage, concurrency limits, and cleanup.
- **TechDocs:** build/publish workloads can consume heavy CPU, memory, and disk; offload to CI builders when appropriate.
- **CI/CD integrations:** polling/webhooks and provider latency should be monitored separately rather than turning provider errors into liveness failures.
- **Authentication and Permissions:** auth callbacks, token validation, and policy checks require a ready backend and stable latency.
- **Plugin ecosystem:** plugin initialization and background jobs affect startup time, heap, and CPU.
- **Platform operations:** probes, requests/limits, HPA, PDB, monitoring, and graceful shutdown establish stable operations.

Good configuration relies on observed portal behavior. Probes govern when pods accept traffic or restart; requests/limits govern how pods schedule and are constrained. Both must be validated under real load, rolling updates, and critical self-service flows.

## References

Official documentation:

- [Backstage Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): readiness and liveness endpoints.
- [Deploying Backstage with Kubernetes](https://backstage.io/docs/deployment/k8s/): Kubernetes deployments and container configuration.
- [Backstage Monitoring](https://backstage.io/docs/golden-path/deployment/monitoring/): OpenTelemetry, logs, metrics, and health.
- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): semantics, thresholds, and probe behavior.
- [Kubernetes Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests, limits, and ephemeral storage.
- [Kubernetes Pod Quality of Service](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): Guaranteed, Burstable, and BestEffort.
- [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): HPA and resource utilization.
- [Kubernetes Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): voluntary disruptions and minAvailable/maxUnavailable.
- [Node.js CLI Options](https://nodejs.org/api/cli.html): `NODE_OPTIONS` and `max-old-space-size`.
