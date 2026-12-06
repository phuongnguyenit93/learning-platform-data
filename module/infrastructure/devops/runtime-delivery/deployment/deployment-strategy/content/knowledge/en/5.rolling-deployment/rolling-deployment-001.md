# Understanding Instance Group Replacement with Rolling Update

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, Rolling Update is a strategy that replaces running instances in small batches. Instead of stopping the entire old version before starting the new version, the system sequentially creates new instances, verifies their ability to serve traffic, brings them into rotation, and only then scales down the old instances.

This mechanism helps maintain serving capacity throughout the release if the team configures sufficient replicas, resources, health checks, and appropriate rollout limits. It also creates a period where the old and new versions coexist. Therefore, the application, API, and data must remain compatible during the transition; having new Pods in the `Ready` state alone is not enough to prove that a release is safe.

This lesson focuses on how the controller replaces instance groups, the meaning of `maxSurge` and `maxUnavailable`, how Kubernetes adds Pods to or removes Pods from the traffic path, how to monitor progress, and how to handle rollouts that fail to meet requirements. Similar principles also apply when replacing VMs or instances in a cloud server group.

## 1. How Does Rolling Update Work?

Rolling Update divides the update process into multiple batches. In each batch, the system creates a number of instances running the new version, waits for them to pass health conditions, and only then removes a number of old instances. This cycle continues until all instances are running the new version.

In Kubernetes, a `Deployment` object manages `ReplicaSet` objects. When the Pod template is updated, the Deployment creates a new ReplicaSet for the new version and adjusts replica counts between the new ReplicaSet and the old ReplicaSets. The new ReplicaSet creates new Pods; the old ReplicaSet gradually scales down its Pods. The controller continuously reconciles the actual state with the desired state, so a rollout is an asynchronous process rather than an immediate command to replace all Pods at once.

Consider a service with six `v1` replicas. When releasing `v2`, the process can proceed as follows:

1. The Deployment creates a ReplicaSet for `v2` and starts a batch of new Pods.
2. New Pods pull the image, start the application, and run startup/readiness checks.
3. Once a Pod meets the serving conditions, it is added to the matching endpoint list of the Service.
4. The controller scales down a portion of `v1` Pods according to the rollout limits.
5. The steps of creating new Pods, waiting for readiness, and scaling down old Pods repeat in batches.
6. Upon completion, the `v2` ReplicaSet has all six desired replicas and the old ReplicaSets are scaled down to 0.

```mermaid
flowchart TD
    A[Deployment receives new Pod template] --> B[Create or scale new ReplicaSet]
    B --> C[Start new version Pod batch]
    C --> D{Do Pods pass startup and readiness?}
    D -- Not yet --> E[Keep old Pods, investigate errors]
    E --> D
    D -- Yes --> F[Add new Pods to serving endpoints]
    F --> G[Scale down a portion of old version Pods]
    G --> H{Are all old Pods replaced?}
    H -- Not yet --> C
    H -- Yes --> I[Rollout complete]
```

The key point is that new Pods must be ready before the system removes too much old capacity. If new Pods fail to start, fail the readiness probe, or cannot be scheduled onto nodes, the rollout can pause in a partial state. This is protective behavior: the controller does not continue replacing instances when progression conditions are not met.

## 2. Two Parameters That Determine Batch Size

For a Deployment using the `RollingUpdate` strategy, the two parameters controlling concurrency and capacity deficit are:

- `maxSurge`: the maximum number of Pods allowed above the desired replica count during an update. This value allows creating new Pods before deleting old Pods.
- `maxUnavailable`: the maximum number of Pods that can be unavailable relative to the desired replica count during an update. This value determines how much serving capacity can be temporarily missing.

Suppose a Deployment has `replicas: 6`, `maxSurge: 2`, and `maxUnavailable: 1`:

| Limit | Meaning during rollout | Example value |
|---|---|---:|
| Desired replicas | Number of Pods required when the rollout completes | 6 |
| Maximum total Pods | Desired replicas plus `maxSurge` | 8 |
| Minimum available Pods under rollout limit | Desired replicas minus `maxUnavailable` | 5 |

The controller can create up to eight Pods during the transition while keeping at least five Pods available under the Deployment's limits. This number is a rollout limit, not a guarantee that every request succeeds: the application may still return errors, Pods may become overloaded, or a dependency such as a database may fail.

### 2.1. Choosing `maxSurge`

A larger `maxSurge` allows creating more new Pods concurrently, thereby shortening rollout duration. In return, the cluster must have enough CPU, memory, IPs, quotas, and node capacity for the extra Pods. New Pods can also increase database connections, cache load, or requests to dependent services.

If the cluster only has room for six Pods and `maxSurge: 2` is configured, two new Pods may remain in the `Pending` state. The rollout will slow down or fail to progress until resources become available. You must account for `requests`, node limits, namespace quotas, autoscaling capability, and the time required for new nodes to become ready.

### 2.2. Choosing `maxUnavailable`

A larger `maxUnavailable` allows the controller to scale down old Pods earlier, reducing the need to run extra new Pods, but it also reduces serving capacity during the update. A value of `0` requires maintaining the full desired number of available Pods; in that case, the system must be able to create new Pods before scaling down old ones, which usually requires setting `maxSurge` greater than 0.

If `maxUnavailable` is set too high, the service may have too few Pods left to handle peak load even though the rollout complies with the configuration. Choose the value based on headroom capacity, SLOs, actual traffic, and application startup time.

### 2.3. Using Integers or Percentages?

Kubernetes supports specifying integers or percentages. When using percentages, `maxSurge` is rounded up, while `maxUnavailable` is rounded down. With six replicas, `maxSurge: 25%` equals at most two additional Pods; `maxUnavailable: 25%` equals one unavailable Pod.

Both `maxSurge` and `maxUnavailable` cannot be set to 0 simultaneously because the controller would have no way to create new Pods or free up capacity to advance the update. Review the effective numbers after rounding, especially for workloads with few replicas.

## 3. Kubernetes Deployment Configuration Example

The following manifest illustrates a service with six replicas, updating with at most two Pods above the desired count and allowing at most one Pod to be unavailable. Probes distinguish startup, traffic readiness, and process health.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Key fields to understand:

- `strategy.type: RollingUpdate` selects the rolling replacement mechanism.
- `maxSurge` and `maxUnavailable` set the limits for extra Pods and unavailable Pods.
- `minReadySeconds` requires a Pod to remain Ready continuously for the specified duration before being counted as Available for rollout progression.
- `progressDeadlineSeconds` sets the maximum time a Deployment is allowed to make no progress before reporting the `ProgressDeadlineExceeded` condition.
- `revisionHistoryLimit` specifies how many old ReplicaSet revisions are retained to support history inspection and rollback.
- `terminationGracePeriodSeconds` gives the application time to shut down gracefully when a Pod is stopped.
- `startupProbe`, `readinessProbe`, and `livenessProbe` serve distinct purposes and should not be used interchangeably.

This is an illustrative configuration. Health endpoint paths, replica counts, resources, probe timings, and rollout limits must be tuned to the application. Do not copy these numbers into production without verifying actual startup time and capacity.

## 4. Health Checks Determine Whether New Pods Receive Traffic

Rolling Update relies on Pod availability status to decide whether it can continue scaling down old Pods. The three probe types commonly used in Kubernetes each have a specific role:

| Probe | Question it answers | On failure |
|---|---|---|
| Startup | Has the application finished starting up? | Kubernetes keeps retrying within configured limits; once exceeded, the container is restarted |
| Readiness | Can the Pod accept requests right now? | The Pod is removed from serving endpoints until readiness succeeds again |
| Liveness | Is the process still functioning properly or does it need a restart? | The container is restarted after the configured number of failures |

Readiness is the most critical signal for adding a Pod to a Service. Do not return Ready merely because the HTTP process has opened its port; the application should be ready to handle requests, have loaded configuration, and have connected to required dependencies as designed.

Liveness probes should not be overly sensitive to an external database or service. If a database experiences a widespread outage, every Pod could fail liveness and restart simultaneously, worsening the incident. Distinguish between a process's ability to self-recover and its temporary ability to serve requests.

For slow-starting applications, a startup probe prevents liveness from checking too early. `minReadySeconds` helps avoid treating a Pod that briefly transitions to Ready as stable. However, probes must still be supplemented by metrics and business-flow checks; a Pod can be Ready yet return errors on a specific business path.

## 5. How Does a Service Shift Traffic While Replacing Pods?

In Kubernetes, a Service selects Pods using a label selector. An EndpointSlice reflects the endpoints eligible to serve traffic; cluster networking components update routes to those endpoints. When a new Pod passes readiness, it can start receiving requests. When an old Pod is marked not ready or terminated, it is gradually removed from the traffic path.

Rolling Update does not by default split requests by an exact percentage between `v1` and `v2`. When both versions are endpoints of the same Service, requests are distributed according to kube-proxy, network dataplane, connection, and client behavior. The actual traffic ratio may differ from the Pod count ratio due to keep-alive, session affinity, long-lived requests, connection pooling, or uneven load.

Therefore, Rolling Update works well for gradually replacing endpoints, but it does not by itself create weighted Canary routing. If a requirement mandates sending only 5% of requests to the new version, you need an ingress controller, service mesh, or rollout tool that supports weighted routing and observes actual traffic ratios.

### 5.1. Terminating Old Pods Safely

When an old Pod is terminated, the application must stop accepting new requests and drain in-flight requests according to its graceful shutdown policy. If the application closes its listener too early, in-flight requests may be dropped. If it exits too slowly, the process may be forcefully killed when the grace period expires.

Coordination points include:

1. Readiness transitions to not receiving traffic when the Pod begins shutting down.
2. Endpoints and routers have time to update and stop sending new requests.
3. The application stops accepting new connections and completes or cleanly cancels in-flight requests.
4. Workers stop picking up new jobs and complete or safely hand off in-progress jobs.
5. The process exits before `terminationGracePeriodSeconds` expires; otherwise, the container may be killed.

A `preStop` hook can assist the shutdown sequence, but hook execution time counts toward the Pod termination window. Test with long-lived requests, WebSockets, gRPC streams, background tasks, and connection pools rather than testing only short HTTP requests.

## 6. Monitoring Progress and Detecting a Stalled Rollout

During a rollout, monitor both Kubernetes state and service quality simultaneously. Common commands include:

```bash
# Monitor rollout progress
kubectl rollout status deployment/checkout

# View replica counts of Deployment and ReplicaSet
kubectl get deployment,replicaset -l app=checkout

# Watch Pods and Ready status
kubectl get pods -l app=checkout -w

# View events and reasons why Pods are not ready
kubectl describe deployment checkout
kubectl describe pod <pod-name>

# View revision history
kubectl rollout history deployment/checkout
```

Dashboards should separate metrics by version or ReplicaSet so the team can compare:

- Desired, updated, ready, available, and unavailable replica counts.
- Newly created Pods, remaining old Pods, Pending Pods, CrashLoopBackOff, and restart counts.
- Request success/error rates, p50/p95/p99 latency, and throughput per version.
- CPU, memory, throttling, network, database connection count, query duration, and queue lag.
- Business metrics such as successful checkouts, order creation, logins, or job processing.

`ProgressDeadlineExceeded` indicates that the Deployment made no progress within `progressDeadlineSeconds`. This status helps detect a stalled rollout, but it does not automatically roll back the Deployment. The team must inspect events and logs to identify the root cause, then decide whether to continue, fix, or roll back according to the runbook.

Common causes include:

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| New Pod `Pending` | Insufficient CPU/memory, quota, IPs, or nodes; incompatible node affinity/taints | `kubectl describe pod`, events, quotas, and node capacity |
| `ImagePullBackOff` | Wrong image tag, unreachable registry, or missing pull permissions | Image reference, registry secret, and event logs |
| `CrashLoopBackOff` | Configuration/secret error, startup failure, or application crash | Container logs, config map, secret, and exit code |
| Pod `Running` but not `Ready` | Readiness endpoint failing, dependency not ready, or misconfigured probe | Probe events, application logs, and health endpoint |
| Rollout not scaling down old Pods | New Pods not yet Available, rollout limits, or insufficient resources | ReplicaSet counts, `maxSurge`, `maxUnavailable`, `minReadySeconds` |
| Request errors when old Pods terminate | Improper graceful shutdown or connection draining | Termination logs, request duration, hooks, and grace period |

## 7. Resources and Operational Limits

Rolling Update generally requires fewer additional resources than Blue-Green because it only runs a fraction of new instances during replacement. However, peak capacity is not simply the desired replica count. You must account for the surge overhead and shared resources.

For example, six Pods with `maxSurge: 2` may temporarily require resources for eight Pods. If each Pod has a 250m CPU request and a 256Mi memory request, the two surge Pods require at least an extra 500m CPU request and 512Mi memory request, excluding system overhead and actual load. If nodes lack space, new Pods will not be scheduled and the rollout will slow down.

In addition to CPU and memory, check:

- Available Pod IPs in the network range or CNI limits.
- Namespace quotas, Pod count limits, and cluster resource limits.
- Maximum connections to databases, caches, message brokers, and dependent APIs.
- Whether the autoscaler has enough time to provision new nodes before the rollout hits its deadline.
- Load spikes when the new version starts up, warms caches, or runs migrations.
- Serving capacity when some old Pods have stopped while new Pods are not yet stable.

A PodDisruptionBudget (PDB) can protect the number of available Pods during voluntary evictions such as node drains. A PDB does not replace a Deployment's `maxUnavailable` and is not a mechanism to limit the Deployment's own rollout process; configure both according to their intended purpose.

## 8. Data Compatibility While `v1` and `v2` Run Concurrently

During a Rolling Update, old and new Pods often access the same database, cache, queue, or API. Consequently, the new version must remain compatible with the old version throughout the entire transition window. If `v2` drops a column that `v1` still reads, changes a message format, or writes data that `v1` cannot understand, the rollout can cause failures even when all new Pods pass readiness.

A common approach to implementing migrations is the **Expand-Migrate-Contract** pattern:

1. **Expand:** add columns or tables in a backward-compatible way while keeping the old structure intact.
2. **Deploy:** release code that can read both old and new data; if needed, write synchronously according to tested rules.
3. **Migrate:** backfill data in batches and verify integrity.
4. **Complete rollout:** wait until all old Pods, workers, and consumers have been replaced.
5. **Contract:** in a subsequent release, remove the old structure once no clients depend on it.

Rolling back an image does not automatically undo migrations or data written by `v2`. Before deploying, verify whether `v1` can read the new data and establish how to recover data if the migration fails. For message queues, verify whether producers and consumers of different versions understand the same message schema; for workers, avoid having two versions concurrently process a non-idempotent task.

## 9. Pausing, Resuming, and Rolling Back

If a rollout encounters errors, first determine the blast radius and stop creating additional new Pods when necessary. Depending on the root cause, you can fix the configuration and resume, or revert the Deployment to a previous revision.

```bash
# Pause rollout progression
kubectl rollout pause deployment/checkout

# Resume after verifying conditions
kubectl rollout resume deployment/checkout

# Roll back to the previous revision
kubectl rollout undo deployment/checkout

# Or select a specific revision after checking rollout history
kubectl rollout undo deployment/checkout --to-revision=3
```

Only use revisions still retained in history. Setting `revisionHistoryLimit` too low can make a needed revision unavailable for rollback. After rolling back, continue monitoring Pod status, endpoints, and metrics; do not treat a successful command return as proof that the service has recovered.

Questions to answer before rolling back:

- Is the previous version still compatible with the current schema and data?
- Has any migration altered data irreversibly?
- Does the previous version still have its required image, secrets, configs, and dependent resources?
- Have all new Pods stopped receiving traffic? Are in-flight requests drained safely?
- Who confirms that error rates, latency, and business metrics have returned to acceptable levels?

A rollback restores the workload version to a prior revision; it does not automatically revert databases, emitted messages, written files, or external side effects. Those require a separate recovery plan.

## 10. Applying Rolling Update Principles in the Cloud

For cloud VM or instance groups, the analogous concept is replacing machines in batches. A new group of machines is created, passed through health checks, registered with the load balancer, and only then is a group of old machines deregistered and terminated. Parameter names vary by platform, but the operational questions are similar to Kubernetes:

- How many new instances are created above the desired count?
- How many old instances can be scaled down at most in a batch?
- How many healthy instances does the system require before proceeding to the next batch?
- How long does the load balancer take to update targets and drain open connections?
- If a new batch is unhealthy, does the rollout stop automatically or require an operator decision?
- Can the previous image or launch template be retained for rollback?

Cloud health checks must verify real serving capability. A VM reporting `running` does not guarantee the application is ready for traffic. Use application-layer or load-balancer health checks, appropriate deregistration/draining timeouts, and per-instance-group monitoring. Before deleting old instances, ensure the new batch meets capacity needs and shows no abnormal error spike.

## 11. Practice: Monitoring a Rolling Update

Assume the `checkout` service has six `v1` replicas. The team is preparing to release `v2` with a manifest configured with `maxSurge: 2` and `maxUnavailable: 1`.

**Step 1 — Pre-rollout checks.** Confirm the Deployment has six Available Pods, the `v1` image is stable, dashboards have a baseline, and the cluster has enough resources for up to two surge Pods. Verify that `v2` is compatible with the current schema.

**Step 2 — Start the update.** Update the image or apply the new manifest:

```bash
kubectl set image deployment/checkout checkout=registry.example.com/checkout:v2
```

**Step 3 — Observe batches.** Open watch commands in separate terminals:

```bash
kubectl rollout status deployment/checkout
kubectl get deployment,replicaset -l app=checkout -w
kubectl get pods -l app=checkout -w
```

Observe `v2` Pods being created, passing readiness, becoming Available, and `v1` Pods gradually scaling down. Verify that the Service maintains sufficient endpoints and metrics stay within thresholds.

**Step 4 — Handle a stalled rollout.** If new Pods remain Pending due to resource shortages, inspect nodes and quotas before increasing surge. If readiness fails, inspect logs and health endpoints. If error rates spike, pause progression, notify the coordinator, and execute a rollback per the approved runbook.

**Step 5 — Verify completion.** Once the rollout reports completion, verify that six new replicas are Available, the old ReplicaSet has scaled down to 0, no unexpected old endpoints remain, and application metrics are stable. Verify both business flows and data written by `v2`.

## 12. Rolling Update Design Checklist

- [ ] Desired replica count and minimum required serving capacity have been defined.
- [ ] `maxSurge` fits available CPU, memory, IPs, quotas, and node capacity.
- [ ] `maxUnavailable` aligns with the service's SLO and peak load.
- [ ] Readiness, startup, and liveness probes are designed for their distinct purposes.
- [ ] `minReadySeconds` and `progressDeadlineSeconds` match startup, warm-up, and rollout durations.
- [ ] The application handles graceful shutdown, long-lived requests, and active workers.
- [ ] Service/Load Balancer updates endpoints and drains connections properly.
- [ ] `v1` and `v2` are compatible across databases, APIs, caches, messages, and shared data.
- [ ] Dashboards track metrics by version, replica, and business indicators.
- [ ] Runbooks for pause, resume, and rollback exist; prior revisions remain available.
- [ ] Rollback has been rehearsed against data modified by the new version.

Rolling Update works effectively when each new batch is admitted into service only after passing health conditions while the system retains sufficient capacity for real load. Deployment quality depends on proper coordination across the controller, resources, routing, graceful shutdown, data compatibility, and operational decisions at each checkpoint.
