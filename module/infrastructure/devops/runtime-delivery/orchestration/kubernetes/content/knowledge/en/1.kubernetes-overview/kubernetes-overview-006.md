# Distinguishing Container Restarts, Pod Replacement, and Horizontal Autoscaling

Suppose a web application runs on Kubernetes with three Pods serving users. During operations, the engineering team encounters three situations:

1. The web process inside one container crashes and restarts automatically while the Pod name stays unchanged.
2. A Pod is deleted; shortly after, another Pod appears with a new name and IP address.
3. Traffic increases; the system proactively increases Pod count from three to five, even though no Pod crashed.

All three can alter the list of running containers, yet their **causes, controlling components, and intended outcomes are completely different**. If we lump them all together as “Kubernetes restarted it,” it becomes difficult to pinpoint root causes, choose fixes, or assess capacity.

This lesson belongs to the **Kubernetes Overview** chapter. It connects **desired-state** thinking with how Kubernetes operates containers, Pods, and workloads across a cluster. These distinctions form the basis for studying Deployments, Services, scheduling, networking, storage, monitoring, RBAC, and autoscaling—and for deploying and troubleshooting safely.

## 1. The Three Mechanisms at a Glance

| Mechanism | Goal | Responsible/orchestrating component | Primary thing that changes |
| --- | --- | --- | --- |
| **Container restart** | Recover a process inside the existing Pod | `kubelet` on the node, per `restartPolicy` and probe results | **Container instance** is recreated; the Pod usually keeps its name and UID |
| **Pod replacement** | Maintain the Pod set requested by a workload controller | `ReplicaSet`, usually managed by `Deployment`; scheduler and kubelet coordinate | A **new Pod** with a new UID; desired replica count usually stays unchanged |
| **Horizontal autoscaling** | Adjust serving capacity based on metrics | **Horizontal Pod Autoscaler (HPA)** modifies the workload's replica count | **Desired replica count** increases or decreases; controllers create/delete Pods accordingly |

These three mechanisms are **separate control loops**, though they can run concurrently. For example, HPA might increase replicas while kubelet is restarting a crashing container in another Pod. Kubernetes does not have one monolithic “self-heal everything” operation; each component owns a specific layer of state.

### Three quick diagnostic questions

- **Do Pod name and UID remain unchanged while only `RESTARTS` increases?** Inspect container restarts first.
- **Did an old Pod disappear and a new Pod appear with a different UID while desired replicas stayed unchanged?** Inspect the controller replacing the Pod and why the old Pod terminated.
- **Did desired replica count change with load/metrics?** Inspect HPA, the workload scale target, and resource capacity for new Pods.

Do not rely solely on the `STATUS` display column of `kubectl get pods`. For example, `CrashLoopBackOff` is a container-level waiting/reason state aggregated into that display table; the **Pod phase** in the API may still be `Running`.

## 2. First Layer: Container Restarts Inside the Same Pod

### 2.1. Who performs it and when?

A **Pod** is the smallest deployable and schedulable unit. A Pod can contain one or more containers sharing the Pod's network and declared shared volumes. **Kubelet** is the node agent monitoring Pods assigned to that node. When a container exits, kubelet checks the Pod's `restartPolicy` to decide whether to launch a fresh container instance.

Possible Pod `restartPolicy` values for standard application containers:

| Value | Basic behavior | Common use cases |
| --- | --- | --- |
| `Always` | Restarts the container after it exits, even if exit code is 0 | Pods owned by Deployment, ReplicaSet, StatefulSet |
| `OnFailure` | Only restarts if the container exits with a non-zero status | Finite workloads that complete tasks, such as Jobs |
| `Never` | Never restarts an exited container | One-off tasks whose result needs recording once |

If omitted, the Pod-level default is `Always`. **Deployments require their Pod template to use `restartPolicy: Always`**; setting `OnFailure` or `Never` in a Deployment Pod template is invalid. Do not tweak restart policies to hide recurring application crashes.

Illustration of a Pod containing a web container:

~~~text
Node A
└── Pod web-abc (UID: P1, IP: 10.x.x.8)
    ├── Container instance C1: process crashed
    └── Container instance C2: created by kubelet to restart

After a typical restart:
  Pod UID: P1 (unchanged)
  Pod assigned to Node A (unchanged)
  Container ID: C1 → C2
  restartCount: incremented
~~~

During a normal container restart, the Pod retains its UID, name, and assigned node; the Pod IP usually stays intact while the network sandbox remains. **Never assume Pod IP is guaranteed immutable across every network/sandbox failure.** Data written solely to the previous container's writable layer generally does not persist into the new instance; `emptyDir` survives container restarts inside the **same** Pod, but is deleted when the Pod is removed from the node.

### 2.2. Restarts occur when processes exit—not always due to errors

With `Always`, a PID 1 process exiting with code 0 still gets restarted. For example, running a command that stops the main process inside a container can cause kubelet to recreate the container even without a failing liveness probe. Conversely, with `OnFailure`, exit code 0 does not trigger a restart under basic policy.

Kubernetes applies **exponential backoff** when containers fail repeatedly: retry delays grow progressively instead of restarting nonstop immediately. At that point `kubectl get pods` may display `CrashLoopBackOff`. This is a **symptom of a crash loop**, not a diagnosis of root cause; check exit codes, logs, events, configuration, and probes.

A container may restart repeatedly because:

- The application crashes due to code bugs or misconfiguration.
- The kernel terminates it for exceeding memory limits (`OOMKilled`).
- The main process finishes its work and exits inside a Pod configured with `Always`.
- Kubelet restarts it because a **liveness probe** or **startup probe** failed past its threshold.
- The container runtime or related node components hit an issue.

Kubelet tries to recover the process, yet cannot fix invalid configurations, corrupted data, broken dependencies, or persistent resource shortages.

### 2.3. How readiness, liveness, and startup probes differ

Health checks are not simply “does the app return HTTP 200?” Each probe answers a distinct question:

| Probe | Question answered | When failing repeatedly |
| --- | --- | --- |
| **Liveness** | Is the container still healthy in a state where restarting isn't needed? | Kubelet may terminate and restart the container per restart policy |
| **Readiness** | Is the container currently **ready to receive traffic** from a Service? | Pod is marked unready; excluded from serving new Service endpoints, **does not directly restart the container** |
| **Startup** | Has the application finished starting up? | Once threshold is exceeded, kubelet may restart the container; while startup probe hasn't succeeded, liveness/readiness probes do not run |

**Practical example:** An API needs 40 seconds to warm its cache after startup. If a liveness probe is configured to start after 5 seconds with a low failure threshold, kubelet may restart it continuously before the API ever initializes. Design startup probes for initialization duration, readiness probes to reflect serving ability, and liveness probes only for states where restarting genuinely helps.

Specifically, never let a liveness probe fail merely because a database is temporarily unreachable: restarting every API replica can worsen a shared outage. Readiness can signal that the app should stop taking requests while liveness continues passing.

### 2.4. When restarting is not enough

Kubelet can only act on containers in **Pods assigned to the node it manages**. If the entire node powers off or disconnects, kubelet on that node cannot restart containers to serve users. If a config file is wrong, restarted containers simply reload the same broken config. If the Pod lacks resources, new containers may keep hitting OOM or CPU throttling.

Takeaway at this layer: **restarting is an in-place process recovery mechanism**, not moving a Pod to another machine and not increasing replica count.

## 3. Second Layer: Replacing a Pod with a New Pod

### 3.1. A Pod has a specific identity and placement

Once the scheduler binds a Pod to a node, that Pod is never “live-migrated” to another node. To run the workload elsewhere, Kubernetes creates a **new Pod** with a new UID and usually a new IP. A standalone Pod created manually without a managing controller will **not automatically be recreated** after deletion simply because it existed earlier.

For Deployment-managed workloads, the relationship chain is:

~~~mermaid
flowchart TD
    D["Deployment<br/>replicas: 3"] --> R["ReplicaSet"]
    R -- "maintains count" --> P1["Pod P1"]
    R -- "maintains count" --> P2["Pod P2"]
    R -- "maintains count" --> P3["Pod P3"]
    P2 -- "deleted / terminated" --> X["ReplicaSet observes missing Pod"]
    X --> P4["Creates Pod P4 (new UID)"]
    P4 --> S["Scheduler picks node"]
    S --> K["Kubelet runs new Pod's containers"]
~~~

Controllers continuously compare actual Pod count against desired `replicas`. When a Pod disappears from the eligible matching set, the ReplicaSet creates a new Pod to compensate. If the old Pod terminated or was evicted, the replacement usually gets a different name; the scheduler then chooses an eligible node.

**Observation:** desired replicas can remain 3 while one Pod's identity changes from `P2` to `P4`. Cases that create new Pods without increasing capacity include:

- Deleting a test Pod: controller creates a Pod to restore count.
- A Pod is evicted or a node fails: after failure detection and handling, the controller can create a replacement Pod.
- Updating the Deployment's Pod template (e.g., changing image, env vars, or running `kubectl rollout restart`): Deployment performs a rollout, creating Pods with the new template/revision and gradually replacing old ones.

During a node failure, marking the old Pod unavailable, processing it via the node controller, and replacing it can **take time**. Speed depends on cluster state, taints/tolerations, eviction timeouts, healthy node count, and remaining capacity. Kubernetes **does not guarantee instantaneous failover to another node**.

### 3.2. Key differences compared to container restarts

| Aspect to observe | Container restart in Pod | Controller creates replacement Pod |
| --- | --- | --- |
| Pod name and Pod UID | Usually unchanged | UID is always new; name is usually new |
| Container ID | New | New |
| `restartCount` | Increments on current Pod | New Pod usually starts at 0; may increment if new container fails |
| Node | Stays on current node | May land on the same node or a different node |
| Pod IP | Usually retained if sandbox stays intact | Allocated to new Pod; do not rely on old IP |
| `emptyDir` | Data persists across Pod lifetime | Data from old Pod does not carry over to new Pod |
| Desired replicas | Unchanged | Usually unchanged when only replacing a missing Pod |
| Owner | Kubelet | Workload controller creates Pod; scheduler and kubelet start it |

**Note:** data on a PVC can survive independently of a Pod if storage and lifecycle are properly configured. However, reattaching a volume on another node depends on access modes, drivers, and storage infrastructure. Never equate Pod replacement with automatic data replication or synchronization.

### 3.3. Deployment, ReplicaSet, and Service have separate responsibilities

Deployment manages update strategies and replica counts for typically stateless workloads; ReplicaSet maintains the Pod set matching a selector and Pod template. **Service** provides a stable name and access point to Pods with matching labels via endpoints updated as Pods are created, deleted, or change readiness.

~~~text
Client → Service "web" → Pod A (ready)
                        → Pod B (ready)
                        → Pod C (ready)

Pod B is deleted:
Client → Service "web" → Pod A (ready)
                        → Pod C (ready)
               ReplicaSet creates Pod D
               Pod D ready → Service can add D to endpoint list
~~~

When a Pod is unready, it is normally excluded from serving new connections through a standard Service; existing connections may behave differently depending on protocol and data plane. **Services do not create Pods and do not scale replicas.** They let callers use a stable name without tracking replacement Pod IPs.

### 3.4. Multiple replicas on one node still carry risk

If all three Pods sit on one node, a failure on that node takes down all three. The scheduler **does not guarantee by default** placing each replica on a separate node. To improve availability, consider:

- Sufficient node capacity and spread across nodes/zones.
- `topologySpreadConstraints` or pod anti-affinity to prefer or enforce placement spread.
- Reasonable resource requests so the scheduler can place new Pods.
- PodDisruptionBudgets for **voluntary** disruptions (such as node drains); PDBs cannot prevent unexpected node crashes.
- Readiness probes, graceful shutdown, and fault tolerance in the Service and downstream dependencies.

Pod replacement maintains desired state, yet **does not by itself prove high availability**. Real availability depends on whether remaining replicas can absorb traffic and whether shared dependencies stay healthy.

## 4. Third Layer: Horizontal Autoscaling with HPA

### 4.1. HPA modifies desired state

**Horizontal Pod Autoscaler (HPA)** is a controller that decides **how many Pod replicas should exist** based on configured metrics. HPA typically targets a Deployment or StatefulSet exposing the scale subresource; it does not wait for Pods to crash to act.

~~~mermaid
flowchart LR
    M["Metrics source<br/>CPU / memory / custom"] --> H["HPA Controller"]
    H -- "writes scale target" --> D["Deployment<br/>replicas: 3 → 5"]
    D --> R["ReplicaSet"]
    R --> P["Creates 2 more Pods"]
    P --> N["Scheduler places Pods<br/>on eligible nodes"]
    N --> E["Pods ready → Service endpoints"]
~~~

Typical CPU-based flow:

1. Metrics Server or an appropriate metrics source provides measurements.
2. HPA reads actual usage and compares it against the target.
3. HPA computes a recommended replica count, bounded by `minReplicas`, `maxReplicas`, and stabilization/scaling-rate policies.
4. HPA updates the Deployment's scale subresource.
5. ReplicaSet creates or removes Pods to match the new desired replica count.

Thus, **HPA directly adjusts the replica count**, while **Deployment/ReplicaSet actually creates or deletes Pods**. HPA does not add CPU/RAM to running containers and does not provision new nodes.

### 4.2. Example CPU-based replica calculation

For HPA targeting CPU utilization, a conceptual formula is:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas} \times
\frac{\text{current CPU utilization}}{\text{target CPU utilization}}
\right\rceil
\]

Suppose there are **3 replicas**, average CPU per HPA metrics is **80% of CPU request**, and the target is **50%**:

\[
\left\lceil 3 \times \frac{80}{50} \right\rceil
= \left\lceil 4.8 \right\rceil = 5
\]

HPA may propose scaling to **5 replicas**, provided it stays within `maxReplicas` and satisfies stabilization policies. This is a simplified model to grasp the mechanism; the actual controller also considers cooldowns, tolerance bands, missing metrics, unready Pods, and scale-up/down policies.

**80% CPU utilization** in this example is current CPU usage relative to the **CPU request**, **not** 80% of total node CPU and not 80% of CPU limit. If containers lack appropriate CPU requests, utilization-based HPA cannot compute a ratio to scale on.

### 4.3. Autoscaling does not scale Pods infinitely

| Limit or condition | Impact |
| --- | --- |
| Missing Metrics Server / adapter | HPA may show `<unknown>` metrics and fail to calculate scaling as expected |
| Missing appropriate CPU requests | Utilization targets cannot be calculated accurately for the relevant Pods/containers |
| Reached `maxReplicas` | HPA will not scale beyond the declared cap even under continued high load |
| Nodes out of capacity | HPA raises desired replicas, yet new Pods may sit in `Pending` |
| Slow-starting workload | New Pods must pull images, initialize, and pass readiness before serving |
| Database, cache, network, or quota bottleneck | Adding app replicas may not improve latency and can even increase downstream pressure |
| Session/state kept only in Pod RAM | Scaling down or routing requests across Pods can drop sessions or break state |

Related concepts **not identical to HPA**:

- **Vertical Pod Autoscaler (VPA):** recommends or adjusts CPU/memory requests for workloads under separate rules and config; changing resources often requires recreating Pods depending on mode and cluster support.
- **Cluster Autoscaler** or equivalent node provisioning tool: adds/removes **nodes** to satisfy pending scheduling demand; only works when infrastructure integration is configured.
- **Manual scaling:** operator invokes `kubectl scale` to set a fixed replica count. This is an explicit manual change, not metric-driven HPA reaction.

HPA raising desired replicas does not mean new Pods run immediately. HPA may be functioning properly while the Deployment remains short on ready replicas because the scheduler finds no eligible node.

## 5. How Do the Three Control Loops Interact?

A practical example avoids confusing objects:

~~~text
Initial state:
  Deployment replicas=3
  Pod A: ready
  Pod B: ready
  Pod C: ready

Event 1: container in Pod A crashes
  → kubelet restarts Pod A's container
  → Pod A keeps UID, RESTARTS increments
  → desired replicas remains 3

Event 2: Pod B is deleted
  → ReplicaSet creates Pod D to compensate
  → Pod D has a new UID, scheduler picks a node
  → desired replicas remains 3

Event 3: CPU rises above target
  → HPA sets desired replicas = 5
  → ReplicaSet creates Pod E and Pod F
  → once eligible, Deployment has 5 ready Pods
~~~

In reality, the order and timing of Pods appearing depend on health checks, scheduling, and networking. To trace causes, observe **who changed what**:

| Indicator | Most likely mechanism | What to verify |
| --- | --- | --- |
| Pod keeps UID, `RESTARTS` increases | Kubelet restarted container | `lastState`, reason, exit code, probes, logs |
| Old Pod deleted, new Pod has new UID; Deployment `spec.replicas` unchanged | ReplicaSet replaced Pod | Pod events, ReplicaSet/Deployment events, node status |
| `Deployment.spec.replicas` fluctuates within HPA bounds | HPA scaled workload | HPA events, target/current metrics, scaling policies |
| New Pods created but all `Pending` | Scheduler unable to place Pods | Requests, quotas, node capacity, taints, affinity/topology |
| Pod `Running` yet Service receives no traffic | Pod unready or selector/endpoint mismatch | Readiness, labels, Service, EndpointSlice |

**The first two mechanisms are reactive recovery; the third adapts to demand.** All three contribute to reliability, yet cannot substitute for one another: HPA does not fix crash bugs, container restarts do not absorb excess load, and replacing Pods on a single node gives no protection if that node fails.

## 6. Hands-On in a Test Namespace

This section uses **the same NGINX Deployment** to sequentially observe container restarts, Pod replacement, and replica scaling. You need `kubectl` and permissions to create namespaces and workloads in a test cluster. To observe Pods running across multiple machines, the cluster needs multiple eligible nodes; a single-node cluster still suffices to see the difference among the three mechanisms.

### 6.1. Preparation and context check

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace demo-recovery
~~~

Verify your context points to a test cluster. Create the namespace only once; if `demo-recovery` already exists and holds someone else's resources, pick a different test namespace you control.

Create `web-demo.yaml` on the machine running `kubectl`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      restartPolicy: Always
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

Explanation:

- `replicas: 2` sets the initial desired Pod count.
- `restartPolicy: Always` instructs kubelet to restart exited containers; this is appropriate and required for Deployments.
- `readinessProbe` gates adding the Pod to Service endpoints; `livenessProbe` allows kubelet to restart the container if checks fail persistently.
- `requests.cpu: 100m` gives the scheduler a CPU request and gives HPA a denominator when calculating CPU utilization.
- Service `web-demo` selects Pods carrying label `app: web-demo`, regardless of changing Pod names and IPs.

Apply the manifest:

~~~bash
kubectl -n demo-recovery apply -f web-demo.yaml
kubectl -n demo-recovery rollout status deployment/web-demo
kubectl -n demo-recovery get deployments,replicasets,pods,services -o wide
kubectl -n demo-recovery get pods -l app=web-demo -o wide
~~~

Expected result: Deployment shows **2 ready replicas**, two ReplicaSet-generated Pods, and a Service with a `CLUSTER-IP`. If Pods aren't ready yet, inspect Events or `kubectl describe pod` before triggering failures.

### 6.2. Experiment A: restart a container while keeping the Pod

From `get pods`, pick **one actual Pod name** and substitute it for `POD_NAME` below. Record its UID, restart count, IP, and node:

~~~bash
kubectl -n demo-recovery get pod POD_NAME -o wide
kubectl -n demo-recovery get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n demo-recovery describe pod POD_NAME
~~~

In the sample NGINX image, the NGINX master process runs as PID 1. You can terminate the main process to watch kubelet restart it under `Always`:

~~~bash
kubectl -n demo-recovery exec POD_NAME -c web -- sh -c 'kill -TERM 1'
~~~

`exec` may return a disconnect error or process termination message when the container stops; this is expected in this experiment. Wait for kubelet to restart the container, then read status:

~~~bash
kubectl -n demo-recovery get pod POD_NAME -o wide
kubectl -n demo-recovery get pod POD_NAME -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n demo-recovery describe pod POD_NAME
kubectl -n demo-recovery logs POD_NAME -c web --previous
~~~

**Expected:** Pod name and UID remain unchanged; `restartCount` for container `web` increments. `describe` can show `Last State: Terminated` and exit code details. `logs --previous` reads logs from the previous container instance in that Pod if still retained by the runtime.

If `exec` is blocked by security policies or your image uses a different PID 1, do not force failures on a shared cluster; simply inspect an existing Pod with an incremented restart count to compare UID and Events. This intentionally disrupts **one** replica, so only perform it in a test namespace.

### 6.3. Experiment B: delete a Pod and observe controller replacement

List Pods after Experiment A; pick a Pod name and note its UID and node:

~~~bash
kubectl -n demo-recovery get pods -l app=web-demo -o wide
kubectl -n demo-recovery delete pod POD_NAME
kubectl -n demo-recovery get pods -l app=web-demo -w
kubectl -n demo-recovery get replicaset
kubectl -n demo-recovery describe deployment web-demo
~~~

Compare:

- The deleted Pod is gone; ReplicaSet creates a **new Pod** with a new UID to keep desired replicas at 2.
- The new Pod typically initializes with restart count 0. If it errors during runtime, that count may still rise.
- The new Pod's node may match or differ from the previous node depending on the scheduler and capacity.
- `kubectl get deployment` still shows `spec.replicas = 2` because this is **replacement**, not autoscaling.

If the new Pod fails to reach `Running/Ready`, check for `Pending` Pods, image pull errors, scheduling constraints, node capacity, and Events. Having a ReplicaSet does not guarantee an eligible node exists to run the replacement.

**Extra check:** run `kubectl -n demo-recovery rollout restart deployment/web-demo`. This proactively triggers a rollout by modifying the Deployment's Pod template; hence it creates **new Pods** replacing old ones per the rollout strategy, rather than merely restarting containers inside existing Pods. Watch progress with `kubectl -n demo-recovery rollout status deployment/web-demo`.

### 6.4. Experiment C: change replica count and configure HPA

First, scale manually to observe the distinction:

~~~bash
kubectl -n demo-recovery scale deployment/web-demo --replicas=3
kubectl -n demo-recovery rollout status deployment/web-demo
kubectl -n demo-recovery get deployment web-demo
kubectl -n demo-recovery get pods -l app=web-demo -o wide
~~~

Desired replicas changed from 2 to 3 via **operator action**; ReplicaSet creates an extra Pod. This is not autoscaling yet.

Next, create `web-hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web-demo
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

Apply and inspect:

~~~bash
kubectl -n demo-recovery apply -f web-hpa.yaml
kubectl -n demo-recovery get hpa
kubectl -n demo-recovery describe hpa web-demo
kubectl -n demo-recovery get deployment web-demo
~~~

**Requirement:** the cluster must have CPU metrics available, typically supplied by Metrics Server. If the TARGETS column reads `<unknown>/60%` or Events report failure fetching metrics, HPA lacks sufficient data to make scaling decisions. This does not imply the Deployment or kubelet is broken.

Even when metrics work, idle static NGINX consumes minimal CPU; **do not expect HPA to scale up automatically**. With a suitable load-generation tool in a test environment, generate controlled load and observe CPU metrics, desired replicas, and ready Pod count:

~~~bash
kubectl -n demo-recovery get hpa
kubectl -n demo-recovery describe hpa web-demo
kubectl -n demo-recovery get deployment web-demo
kubectl -n demo-recovery get pods -l app=web-demo -o wide
kubectl -n demo-recovery get events --sort-by=.lastTimestamp
~~~

If HPA increases `desiredReplicas` yet new Pods sit in `Pending`, the root cause may be **insufficient scheduler capacity**. HPA does not add nodes automatically; provisioning nodes requires a separate configured node autoscaler/infrastructure mechanism.

**Configuration note:** `web-demo.yaml` still declares `replicas: 2`. While HPA manages replica count, avoid having an automated process repeatedly reapply that file and fight HPA over the `replicas` field. In declarative/GitOps workflows, clarify ownership of the scale field and adjust manifests accordingly.

### 6.5. Clean up lab resources

Once finished and you have verified the namespace holds only your test resources:

~~~bash
kubectl delete namespace demo-recovery
~~~

This deletes resources in the `demo-recovery` namespace. Never run it against a namespace holding workloads used by others.

## 7. Diagnostic Scenarios: Picking the Right Mechanism and Next Step

### Scenario 1: container restarts repeatedly

**Symptom:** a Pod's `RESTARTS` rises from 0 to 20, showing `CrashLoopBackOff`.

1. Run `kubectl describe pod POD_NAME` to check `Last State`, exit code, `Reason`, and events.
2. Run `kubectl logs POD_NAME -c CONTAINER_NAME --previous` to inspect logs before restart.
3. Inspect config, environment variables, Secret/ConfigMap, memory limits, probe endpoints, and dependencies.
4. Only adjust probes or resource limits when measurements support the cause; **scaling up replicas does not fix crash bugs**.

If the Pod retains the same UID, this is primarily a container/kubelet-layer failure. If a controller replaces the entire Pod due to a rollout, also inspect Pod template changes.

### Scenario 2: old Pod vanished, new Pod is `Pending`

**Symptom:** Deployment still targets 3 replicas; a replacement Pod appears yet receives no node assignment.

1. Read `kubectl describe pod NEW_POD_NAME` and any `FailedScheduling` events.
2. Check CPU/memory requests, node taints, node affinity, topology constraints, and namespace quotas.
3. Verify the cluster has healthy nodes with capacity; scaling replicas or creating replacement Pods **cannot bypass resource constraints**.
4. Adjust scheduling conditions or add resources/nodes per operational procedures.

Do not restart healthy running containers when a newly created Pod has never been scheduled onto a node.

### Scenario 3: HPA reports higher replicas, service remains slow

**Symptom:** HPA requests 8 replicas instead of 4, yet response times stay high.

1. Run `kubectl get hpa` and `kubectl describe hpa` to check which metrics triggered scaling.
2. Compare **desired, current, and ready replicas** on the Deployment.
3. Check whether new Pods are `Pending` or `NotReady`; if so, investigate scheduling or probes.
4. Measure latency on the database, cache, network, bandwidth, connection pools, and per-Pod load.
5. Determine whether the bottleneck lies outside the web Pods. If so, adding replicas can overload the database further.

HPA adjusts scale; it cannot guarantee latency SLAs if the chosen metric does not reflect the true system bottleneck.

### Scenario 4: deleting a Pod still causes downtime

**Symptom:** after deleting one Pod, the application becomes unreachable for some time.

The cluster may have only one replica, requiring the new Pod to pull the image and start. Or there may be multiple replicas running on the same node, sharing one failing database, or failing readiness, still causing downtime. Check **ready** replica count, node spread, endpoints, and startup/shutdown durations. Add a PodDisruptionBudget for voluntary maintenance, tune rolling update strategies, and configure meaningful health checks; these measures **do not replace** an overall fault-tolerant architecture.

## 8. Layer-by-Layer Observation Commands

During an incident, rather than running commands randomly, inspect from controller down to workload and node/networking:

| What you need to know | Suggested command | Why it helps |
| --- | --- | --- |
| How many replicas Deployment wants and how many are ready | `kubectl -n demo-recovery get deployment web-demo` | Distinguishes desired changes from creation/readiness progress |
| Which ReplicaSet is creating Pods | `kubectl -n demo-recovery get rs` | Checks revisions and Pod counts per ReplicaSet |
| Which node Pods run on and restart counts | `kubectl -n demo-recovery get pods -o wide` | Identifies newly created Pods, node distribution, and restarts |
| Pod UID and container state | `kubectl -n demo-recovery describe pod POD_NAME` | Checks identity, last state, probes, and events |
| Why the previous container crashed | `kubectl -n demo-recovery logs POD_NAME --previous` | Views logs from the prior container instance in the same Pod |
| Which metrics HPA acts on | `kubectl -n demo-recovery describe hpa web-demo` | Checks current/target metrics, desired replicas, and Events |
| Recent events | `kubectl -n demo-recovery get events --sort-by=.lastTimestamp` | Correlates failure, scheduling, and rollout timing |
| Which Pods the Service targets | `kubectl -n demo-recovery get endpointslices -l kubernetes.io/service-name=web-demo` | Verifies the Service's endpoint list |

For node issues, add `kubectl get nodes -o wide` and `kubectl describe node NODE_NAME` (if RBAC permits). In clusters with multiple namespaces or workloads, always pass explicit selectors/namespaces to avoid misinterpreting unrelated Pods.

## 9. Common Misconceptions

**“The Pod restarted itself.”** This phrasing is imprecise. Kubelet restarts **containers inside a Pod**; controllers create **new Pods**. Distinguish them via UID, restart count, and Events.

**“CrashLoopBackOff means Kubernetes gave up.”** Typically kubelet keeps retrying with backoff. Fix the root cause preventing the process from staying up; backoff only throttles retry frequency.

**“A failed readiness probe restarts the container.”** Readiness governs traffic serving through endpoints; liveness or startup probes trigger restarts when thresholds fail.

**“Deleting a Pod moves it to another node.”** A deleted Pod never migrates. When a workload controller restores replica count, a **different** Pod is created and scheduled—potentially onto the exact same node.

**“HPA creates new nodes when resources run low.”** HPA adjusts workload replica counts. Provisioning new nodes belongs to a separate infrastructure autoscaling layer if configured.

**“Having three Pods guarantees tolerating one node failure.”** Only true if enough ready replicas sit across distinct failure domains, networking and dependencies remain intact, and surviving replicas can carry the remaining load.

**“`kubectl rollout restart` restarts containers just like a liveness probe.”** `rollout restart` mutates the Pod template to trigger a rollout creating new Pods; liveness probes restart containers inside existing Pods.

**“HPA always improves performance.”** HPA helps only if the bottleneck is resolved by adding instances, capacity exists to schedule them, and metrics accurately reflect incoming load.

## 10. Self-Check Exercises

1. A Deployment has 3 replicas. Pod `api-1` keeps the same UID while its restart count rises from 0 to 4. Which component is taking the primary action? Which fields/states should you inspect to find the cause?
2. A node loses power. Two Pods from the same Deployment were running on it. Explain why kubelet on that node cannot “restart” containers to serve users, and what conditions are required for replacement Pods to run on other nodes.
3. HPA increases replicas from 4 to 7. Running `kubectl get pods` shows 4 Ready Pods and 3 `Pending` Pods. Is HPA necessarily broken? How do you inspect scheduler and capacity state?
4. An application has a liveness probe hitting the database directly. When the database blips, every replica restarts continuously. Propose a sensible separation between liveness and readiness endpoints.
5. Why can data in `emptyDir` survive a container restart yet vanish when the Pod is replaced? If durable storage is needed, what storage requirements must be evaluated?
6. A Service uses selector `app: api`, while newly rolled-out Pods carry `app: api-v2`. Deployment still reports all replicas ready. Why can't clients reach the application, and which layer owns this error?
7. With 3 Pods averaging 80% of their CPU request and an HPA target of 50%, how many replicas does the basic formula propose? Why might the real number differ?

### Suggested answers for review

- Question 1: kubelet/container restart; inspect `Last State`, `Reason`, `Exit Code`, probes, `--previous` logs, and Events.
- Question 2: the node is down so local kubelet cannot serve; controllers must detect/replace missing Pods and create new ones, and the scheduler needs other eligible nodes with sufficient capacity.
- Question 3: HPA may have scaled properly; inspect `Pending` Pods for `FailedScheduling`, requests, taints, quotas, affinity, and node capacity.
- Question 4: liveness checks process health recoverable by restarting; readiness decides whether new requests should route to the Pod when dependencies are unavailable.
- Question 5: `emptyDir` is bound to Pod lifecycle; durable persistence requires PV/PVC, storage class/driver, access modes, backups, and suitable data consistency.
- Question 6: Service has no endpoints matching its selector even though Deployment manages healthy Pods; align selector/labels consistently.
- Question 7: `ceil(3 × 80 / 50) = 5` by the basic formula; actual behavior depends on metrics, tolerance, min/max bounds, policies, and Pod states.

## Summary

Always view three distinct levels of state:

1. **Container:** kubelet restarts processes inside the **same Pod** per policy and probes; restart count typically increments.
2. **Pod:** Deployment/ReplicaSet maintains **desired Pod count**; when replacement is needed, they create a **new Pod UID** and scheduler/kubelet bring it up.
3. **Replica count:** HPA adjusts **desired Pod count based on metrics**; workload controllers create or remove Pods.

These three control loops move Kubernetes closer to desired state and adapt to changing load, yet outcomes still depend on node health, scheduling, networking, resources, Services, data, and application design. During operations, combine **Pod UID, restart count, desired/ready replicas, Events, probes, and metrics** to identify the active mechanism before intervening.
