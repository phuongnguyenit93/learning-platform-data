# Coordinating Rollouts, Readiness, Graceful Termination, and Capacity Headroom

## 1. Why must these four factors be designed together?

In Kubernetes, a Deployment pursues **desired state**: replica count, image version, and update strategy. Yet a rollout marked successful by Kubernetes does not by itself guarantee users experience zero errors. Service continuity depends simultaneously on four conditions:

1. **Safe replacement order during rollout:** controlling how many old Pods are stopped and how many new Pods are created.
2. **Readiness reflecting real traffic-handling ability:** Pods become serving endpoints only after the application satisfies readiness requirements.
3. **Graceful termination:** old Pods stop accepting new work and finish or hand off in-flight work within a bounded time window.
4. **Sufficient capacity to execute the plan:** the cluster still has CPU, memory, IP addresses, volume attachment capability, and scheduling conditions for surge or replacement Pods.

Missing even one condition can stall a rollout, reduce usable endpoints, return 502/503 errors, sever in-flight connections, or prevent Pod relocation during node maintenance.

**Running scenario:** a simple API runs 4 replicas behind a Service. The team wants to upgrade the version while keeping all 4 Pods ready to serve. This requires a strategy that creates an extra Pod, waits until it is truly ready, and only then removes an old Pod—while reserving enough resources for the fifth Pod to schedule.

## 2. Easily Confused States

| Concept | Operational Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| Pod **Running** | The Pod is assigned to a node and has running containers. | That the application finished initializing or can handle requests. |
| Pod **Ready** | The Pod's Ready condition is satisfied; Services normally route traffic only to eligible endpoints. | That external dependencies will remain healthy forever, or that errors cannot occur. |
| Deployment **available** replica | A replica that has been continuously Ready for at least **minReadySeconds**; if 0, no extra wait applies. | That a newly Ready endpoint has stabilized long enough when minReadySeconds is greater than 0. |
| **Liveness** | A signal for kubelet to consider restarting a stuck or broken container. | A signal controlling traffic routing. |
| **Startup** | Gives the application startup time; while this probe has not succeeded, kubelet does not run liveness or readiness probes. | A replacement for readiness logic once the app has started. |
| **PDB** | Limits voluntary evictions through the Eviction API, such as during node drains. | That it blocks Deployment rolling updates or protects against sudden node failures. |

Specifically, **readinessProbe** controls when a Pod is deemed able to receive traffic. **minReadySeconds** is an *additional* condition before the Deployment counts a replica as available and advances the rollout. They govern two different checkpoints in the same process.

## 3. Path of a Rolling Update

For a Deployment, the **RollingUpdate** strategy uses two parameters:

- **maxSurge:** the number of Pods allowed to be created above the desired replica count during rollout; percentages round up.
- **maxUnavailable:** the number of replicas allowed to be unavailable during rollout; percentages round down.

Suppose replicas = 4, maxSurge = 1, maxUnavailable = 0, and minReadySeconds = 10:

| Phase | Old Available Pods | New Pods | Key Events |
| --- | ---: | ---: | --- |
| Initial | 4 | 0 | Service serves traffic through old Pods. |
| Create new Pod | 4 | 1 initializing | Scheduler must place the new Pod; image pull and startup may take time. |
| New Pod Ready | 4 | 1 Ready | Service can send traffic to the new Pod; Deployment waits for minReadySeconds. |
| New Pod available | 4 | 1 available | Controller can scale down one old Pod under maxUnavailable = 0. |
| Repeat | Old Pods drop one by one | New Pods grow gradually | Every replacement depends on readiness, stabilization time, and capacity. |
| Complete | 0 | 4 available | New version occupies the full desired replica count. |

**Note:** Pods still in **Terminating** state can continue consuming resources while the Deployment creates new Pods. Therefore, `replicas + maxSurge` is useful for estimating deploying Pods, but it **is not an absolute ceiling on Pods occupying CPU/memory** at every instant.

With `maxUnavailable = 0`, the rollout prioritizes keeping enough available replicas, though it cannot conjure capacity out of thin air: if the surge Pod goes Pending, replacement stalls. With `maxUnavailable > 0`, the rollout can proceed with fewer endpoints; accept this only if actual traffic and headroom permit.

## 4. Sample Deployment, Service, and PodDisruptionBudget

The manifest below illustrates an API exposing three endpoints: **/live** (process alive), **/ready** (ready to handle requests), and **/startup** (initialization finished). Replace the image, probe paths, and requests to match your real application before use.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  revisionHistoryLimit: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: orders-api
~~~

**How these settings work together:**

- **startupProbe** gives the application up to roughly 60 seconds to start answering probes, depending on actual execution intervals and timeouts. If the app normally takes longer to start, measure it and raise the threshold appropriately.
- **readinessProbe** should return HTTP 2xx–3xx only when the instance can actually serve. Initialization data, mandatory cache warm-up, request-serving connections, or consumer registration must finish per the application's contract.
- **minReadySeconds: 10** keeps the controller from immediately treating a flapping newly Ready Pod as available.
- **maxSurge: 1, maxUnavailable: 0** requires room for a fifth Pod during the first replacement; subsequent steps also need capacity for both new Pods and exiting old Pods.
- **preStop** provides a buffer window for traffic routes to update when a Pod is deleted. This command requires `/bin/sh` and `sleep` in the image; distroless images may lack them and must use another mechanism, such as an HTTP hook.
- **terminationGracePeriodSeconds: 50** is the total budget for Pod shutdown, **including `preStop` execution time**. With a 10-second sleep, the application has about 40 seconds left to handle SIGTERM and finish requests, excluding execution overhead.
- **PDB minAvailable: 3** permits at most one voluntary eviction when all four Pods are considered healthy and no other blockers exist. A PDB **does not govern** the Deployment's `maxUnavailable`.

Liveness should not depend strictly on transient database or external API health: if a temporary dependency blip causes kubelet to restart every Pod, the whole service loses even more availability. Readiness can perform lightweight checks on essential dependencies with timeouts, sensible state caching, and safeguards against probe storms.

## 5. Graceful Termination Must Handle Both Network Paths and In-Flight Work

When a Pod is deleted, Kubernetes initiates a time-bounded termination sequence. Endpoint state updates as well: in EndpointSlices, a terminating Pod's endpoint is marked **terminating** and **ready = false** for regular serving paths. Components such as kube-proxy, ingress controllers, load balancers, and clients may observe these changes at different times.

Design a realistic sequence as follows:

1. **Begin removing the Pod from serving paths:** Kubernetes marks the Pod terminating and updates endpoints; network controllers sync changes asynchronously via their own mechanisms.
2. **Run preStop if configured:** provides a bounded buffer for routing convergence. `preStop` execution and endpoint updates have no strict synchronous ordering guarantee.
3. **Application receives SIGTERM:** transitions into draining mode; stops accepting new work, finishes in-flight requests, and closes consumers/connections according to protocol.
4. **Controlled exit:** the process exits cleanly before the grace period expires. If it has not exited, kubelet may send SIGKILL, cutting off unfinished requests.

A **sleep inside `preStop` does not create graceful shutdown by itself**. The application must trap SIGTERM, stop accepting new work, and drain open resources. If a framework provides graceful shutdown, set its internal timeout **shorter than the remaining grace period**.

Handle different workload flows appropriately:

| Workload Type | Actions Required While Draining |
| --- | --- |
| Short HTTP requests | Stop accepting new connections/requests, finish in-flight requests before timeout; verify server and client keep-alive settings. |
| HTTP streaming, WebSocket, gRPC | Send close/GOAWAY frames where protocol supports it, enforce deadlines; account for connections outliving the grace period. |
| Queue consumer/worker | Stop polling new jobs, ack only after work finishes; configure retries, visibility timeouts, and idempotency for unfinished jobs. |
| Scheduled background tasks | Stop launching new tasks; persist checkpoints or use leader election/leases when single execution is required. |
| Stateful workloads | Handle flushing, replication, quorum, and member ordering; do not blindly copy stateless API policies. |

**Example:** an API has a maximum request timeout of 25 seconds, `preStop` waits 10 seconds, and the grace period is 50 seconds. That leaves roughly 40 seconds for handlers after `preStop`, with margin for connection closing. If real requests can take 2 minutes, a 50-second configuration cannot guarantee completion: shorten request durations, support resume/retry, or increase the grace period based on testing.

Some ingress controllers or load balancers enforce their own deregistration times, connection draining, or idle timeouts. Measure convergence times and align them with the application; no single default sleep fits every cluster. Across scale-downs, node drains, rolling updates, and manual Pod deletions, termination limits must be tested under realistic traffic.

## 6. Actual Capacity Determines Whether a Rollout Can Run

The scheduler relies primarily on **resource requests** and scheduling constraints, not a Pod's current CPU utilization. Never glance at "free CPU" graphs and assume Pods will schedule.

With the example above:

- **N = 4** replicas and **S = 1** surge: space is needed for at least **5 Pods** of this workload during the rollout step.
- Each Pod requests **250m CPU** and **256Mi memory**: 5 Pods require total requests of **1.25 CPU** and **1280Mi memory** (*for this workload alone*).
- If HPA raises desired replicas to **8**, with fixed maxSurge = 1, the rollout may need **9 Pods**, totaling **2.25 CPU** and **2304Mi memory** in requests.
- **Terminating** Pods can still occupy resources beyond the surge count planned. Reserve extra headroom for this and for other workloads.

This is the **total requests that must fit**, not a formula to calculate node count from nominal CPU/memory. Use remaining **allocatable** resources per node after subtracting running workloads, DaemonSets, system components, and operational reserves.

Other conditions that leave Pods Pending or unable to serve:

| Signal | Possible Cause | What to Check |
| --- | --- | --- |
| **Pending: Insufficient cpu/memory** | Nodes lack schedulable resources for requests. | Pod requests, node allocatable, quotas, surge headroom, node scaling capability. |
| **Pending due to affinity/taint/topology** | Pods are restricted to a limited group of nodes or zones. | nodeSelector, affinity, tolerations, topologySpreadConstraints, eligible node count. |
| **Pending due to volume** | PVC unbound, PV cannot attach in node/zone, or attach limit reached. | PVC/PV, StorageClass, topology zone, attach limits. |
| **ContainerCreating/ImagePullBackOff** | Pod is scheduled on a node but container cannot start. | Registry, image tag, secrets, pull policy, networking, Pod events. |
| **Running but NotReady** | Probe failing, app still warming up, or missing dependency. | Pod conditions, probe endpoint, app logs, path/port config, startup duration. |
| **Rollout stalled despite Ready new Pods** | minReadySeconds not elapsed, controller waiting on old Pods exiting, or other conditions. | Deployment conditions, rollout status, Terminating Pods, events. |

**Capacity planning** must account for maintenance as well: if up to four Pods pack onto one node, a drain may require another node to absorb those replacements. Minimum spare headroom depends on node/zone fault tolerance goals, per-replica throughput, requests, and scheduling constraints. For applications needing single-node fault tolerance, spread replicas via **topologySpreadConstraints** or anti-affinity, and verify remaining resources if that node disappears.

**Cluster Autoscaler** (or an equivalent node provisioner) can add nodes for unschedulable Pods when configured to do so. However, this introduces provisioning delay, node pool caps, infrastructure quotas, and topology constraints; do not assume autoscaling guarantees instant rollouts. Meanwhile, **HPA** scales replicas with metrics, so surge planning must account for peak replica counts, not just quiet-hour baselines.

## 7. PDB Supports Maintenance, Does Not Replace Rollout Strategy

**PodDisruptionBudget** applies to voluntary evictions, commonly triggered by **`kubectl drain`**. A PDB does not protect against all node losses and does not directly throttle **Deployment RollingUpdate** progress. It is **`maxSurge`**, **`maxUnavailable`**, readiness, and replica count that control how many replicas remain available during updates.

Example with PDB **minAvailable: 3** on a 4-replica workload:

- When 4 Pods are healthy, one voluntary eviction can be permitted.
- When 3 Pods remain healthy, subsequent evictions may be blocked until healthy count recovers.
- If multiple nodes are drained concurrently, the PDB can force some evictions to wait. That is expected behavior, not a PDB bug.
- If the PDB specifies **minAvailable: 4**, drains can remain blocked for a long time until replacement Pods start and turn healthy; design PDBs alongside replica count and capacity.

During maintenance, use the Eviction API via standard drain workflows to respect PDBs; avoid force-deleting Pods merely because eviction waits, unless impact has been analyzed and an explicit operational decision made.

## 8. Deploying and Verifying in a Single Cycle

The commands below assume the manifest is in **orders-api.yaml** in the current namespace.

~~~bash
# Apply sample manifest (after substituting real image and probes)
kubectl apply -f orders-api.yaml

# Verify replicas, rollout status, Service, and PDB
kubectl get deployment orders-api
kubectl rollout status deployment/orders-api --timeout=5m
kubectl get pods -l app=orders-api -o wide
kubectl get service orders-api
kubectl get pdb orders-api-pdb

# Inspect endpoints and orchestration events
kubectl get endpointslices -l kubernetes.io/service-name=orders-api
kubectl describe deployment orders-api
kubectl get events --sort-by=.lastTimestamp

# Example version update in an authorized environment
kubectl set image deployment/orders-api api=registry.example.com/orders-api:1.2.1
kubectl rollout status deployment/orders-api --timeout=5m

# If regression is detected and rollback is decided
kubectl rollout undo deployment/orders-api
~~~

If a rollout stalls, investigate in order: **Can new Pods schedule → do containers start → does readiness pass → does minReadySeconds pass → do old Pods exit on time**. Additional diagnostic commands:

~~~bash
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c api --previous
kubectl get deployment orders-api -o yaml
kubectl get pods -l app=orders-api -w
~~~

**progressDeadlineSeconds** lets a Deployment report the **ProgressDeadlineExceeded** condition when it fails to make progress on time. It **does not automatically roll back** a broken version. Operators or deployment pipelines must decide to continue, fix the cause, or run **rollout undo**. A single **`kubectl rollout status`** timeout is not enough to diagnose why a rollout stalled; check conditions and events.

To confirm zero-downtime behavior, generate realistic test traffic during updates and observe:

- 5xx rates, timeouts, connection resets, p95/p99 latency, and active in-flight requests.
- Ready endpoint counts, Deployment available replicas, Pending/Terminating Pods, and step timings.
- Application logs on SIGTERM, actual drain duration, reprocessed jobs, and severed connections.
- Stability when a node is drained **within the planned PDB and capacity budget**; test in environments capable of load simulation and recovery.

Test scenarios should include **slow-starting new Pods**, **failing readiness**, **insufficient surge space**, **longer-than-expected requests**, and **node drains during peak load**. Each test should have measurable acceptance criteria, such as 5xx thresholds, p99 latency, and minimum serving endpoints.

## 9. Design Decision Rules

| Requirement or Risk | Preferred Configuration / Mechanism | Question to Prove |
| --- | --- | --- |
| Keep available replicas unchanged during upgrades | maxUnavailable = 0, maxSurge > 0, accurate readiness, deliberate minReadySeconds. | Is there enough space for surge and terminating Pods? |
| Prevent traffic to uninitialized Pods | Appropriate startupProbe + readinessProbe. | Does readiness match actual request handling? |
| Avoid dropping requests when Pods delete | SIGTERM handler, deliberate preStop, sufficient grace period, ingress/app draining. | What happens to the longest request, long-lived connections, and background jobs? |
| Controlled node maintenance | PDB, spread replicas, replacement capacity, standard eviction. | If a node is lost, can replacement Pods schedule and turn Ready? |
| Roll out safely while scaled up at peak load | Sensible requests, HPA/cluster autoscaling, capacity for max replicas + surge. | Can node pools/quotas/topology handle peak load plus node provisioning time? |
| Detect and handle bad releases | Rollout monitoring, events, SLOs, rollback plan. | Who or what triggers rollback, and are database migrations backward-compatible? |

**Remember:** a safe rollout is a verifiable chain of conditions: **room to create new Pods → new Pods become genuinely Ready and stable → traffic shifts cleanly → old Pods exit gracefully → capacity and redundancy remain adequate during disruptions**. Kubernetes orchestrates desired state, but readiness contracts, SIGTERM handling, per-replica throughput, and resource budgets still belong to the system builders to design and measure.
