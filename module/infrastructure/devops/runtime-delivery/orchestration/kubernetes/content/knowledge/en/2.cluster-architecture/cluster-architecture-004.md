# kube-controller-manager and Resource Control Loops

Kubernetes operates on **desired state**: users declare what the system should have, while components inside the cluster continuously observe reality and drive the system toward that state. `kube-controller-manager` is a core control plane component that runs multiple **controllers** responsible for performing this reconciliation work.

This lesson belongs to the **Cluster Architecture** chapter. After studying it, you can:

- Explain the position and responsibilities of `kube-controller-manager` in a cluster; distinguish it from `kube-apiserver`, `kube-scheduler`, and `kubelet`.
- Accurately describe a **control loop** (reconciliation loop), from a resource change event to update actions via the API.
- Trace relationships among `Deployment`, `ReplicaSet`, `Pod`, and related controllers.
- Recognize controllers for nodes, workloads, namespaces, storage, networking, and autoscaling.
- Use `kubectl` to inspect `spec`, `status`, `ownerReferences`, events, and signs that a controller has not converged.
- Analyze incidents along responsibility boundaries, avoiding direct edits to resources managed by another controller.

## 1. Where does kube-controller-manager sit in the cluster architecture?

The Kubernetes control plane consists of multiple coordinating components. `kube-controller-manager` is a process bundling many controllers whose job is to watch resources through the **Kubernetes API** and make necessary changes to maintain or converge toward the desired state.

| Component | Primary responsibility | Example |
| --- | --- | --- |
| `kube-apiserver` | API read/write gateway, authentication, authorization, admission, and cluster data store communication | Accepts a `Deployment` declaration with 3 replicas |
| `etcd` | Durable persistence of cluster resource state | Stores records for `Deployment`, `ReplicaSet`, `Pod` |
| **`kube-controller-manager`** | Runs controllers to reconcile resources via the API | Creates a `ReplicaSet` for a `Deployment`, maintains `Pod` count via ReplicaSet controller |
| `kube-scheduler` | Selects an eligible node for an unassigned `Pod` | Assigns a Pod to a worker node |
| `kubelet` | Ensures containers on a node run per PodSpec and reports status | Starts containers, reports Pod Ready/NotReady |
| CNI, `kube-proxy`, or equivalent dataplane | Implements network connectivity and traffic forwarding per cluster deployment | Routes Service traffic to target Pods |

Key distinction: **controllers decide which API objects need to be created/updated/deleted**, whereas the scheduler decides which node a Pod runs on and kubelet executes containers on that node. `kube-controller-manager` does not run containers itself, directly schedule Pods, or write directly to `etcd`.

A typical cluster has the following orchestration flow:

~~~mermaid
flowchart TB
    U["User / CI-CD / GitOps"] -->|"Submit desired state"| API["kube-apiserver"]
    API <-->|"Persist / read state"| ETCD[("etcd")]
    subgraph KCM["kube-controller-manager"]
        DC["Deployment controller"]
        RC["ReplicaSet controller"]
        O["Other controllers"]
    end
    API -->|"Watch Deployment"| DC
    DC -->|"Create / update ReplicaSet"| API
    API -->|"Watch ReplicaSet and Pod"| RC
    RC -->|"Create / delete Pod"| API
    API <-->|"Read / update other resources"| O
    API -->|"Unassigned Pod"| S["kube-scheduler"]
    S -->|"Binding / node assignment"| API
    API -->|"Assigned Pod"| K["kubelet on node"]
    K -->|"Update Pod status"| API
~~~

The diagram illustrates **logical flow**, not that the API server actively pushes a dedicated message to each controller. In practice, controllers use `list/watch` mechanisms and caches to observe changes from the API server.

### Distinguishing from cloud-controller-manager

In clusters integrated with a cloud provider, many control loops tied to cloud infrastructure—such as cloud node lifecycle, routes, or LoadBalancers—can run inside **`cloud-controller-manager`**. Those controllers do not necessarily reside inside `kube-controller-manager` in every cluster. Exact responsibilities depend on the Kubernetes version, distribution, and cloud provider.

## 2. Essence of a control loop: observe, diff, reconcile

A controller typically executes this cycle:

1. **Observe:** read relevant resources from the API or from a local cache synchronized with the API.
2. **Diff:** identify the difference between the desired state and the observed state.
3. **Reconcile:** send create, update, or delete requests through the API to reduce the gap.
4. **Repeat:** process the next event, retry on errors, or resync according to the controller's mechanism.

For example, a `ReplicaSet` has `spec.replicas: 3` while only two valid Pods are active. The ReplicaSet controller observes one Pod is missing and creates a new Pod. If three matching Pods already exist and no update is needed, the control loop can finish **without making any changes**.

### How do spec and status differ?

| Field | Meaning | Who typically updates it? |
| --- | --- | --- |
| `metadata` | Name, namespace, labels, annotations, UID, generation, ownerReferences… | Users and various system components |
| `spec` | **Desired** state or configuration | Users, GitOps, or higher-level controllers; sometimes HPA updates replicas via the Scale API |
| `status` | **Observed** information and execution progress | Responsible controllers or system components |

Not all resources share identical `spec` and `status` structures; refer to each resource type's API definition. For common workloads, reading `spec` and `status` together is foundational for troubleshooting.

For example, on a Deployment:

- `spec.replicas = 3`: the user wants three replicas.
- `status.replicas = 3`: the controller observes three corresponding Pods.
- `status.readyReplicas = 2`: only two Pods have passed readiness checks.
- `status.availableReplicas = 2`: two Pods satisfy the Available condition (taking `minReadySeconds` into account if configured).

**Having enough Pod objects does not mean the application is ready to serve.** A Pod can exist while being Pending, ImagePullBackOff, CrashLoopBackOff, or not Ready.

### Loops must tolerate being re-run

Controllers are designed around several properties:

- **Idempotency:** running `reconcile` multiple times against the same state must not spawn duplicate resources.
- **Eventual consistency:** the system can take time to converge; changes usually do not take effect instantaneously.
- **Level-based reconciliation:** decisions rely on current state rather than strictly depending on receiving every intermediate event.
- **Retries and rate limiting:** transient errors, API timeouts, or update conflicts typically put the resource key back into a queue to retry with rate limiting.
- **Optimistic concurrency:** `metadata.resourceVersion` detects competing updates; controllers must re-read state and recompute rather than blindly overwriting.

The pseudocode below illustrates the general idea and is **not official Kubernetes source code**:

~~~text
When receiving a Deployment change event:
    enqueue key namespace/name into workqueue

For each key dequeued from workqueue:
    read current Deployment state
    if object no longer exists:
        perform required cleanup and return
    find ReplicaSets belonging to Deployment
    compute needed changes from spec, rollout strategy, and current state
    send ReplicaSet/Deployment status update requests via API
    if transient error or resourceVersion conflict occurs:
        schedule retry
    if successful:
        wait for next event or scheduled resync
~~~

In real controllers, **shared informers**, caches, and `workqueue` prevent constantly scanning the entire cluster. Watch events usually **trigger enqueueing**, rather than meaning the controller acts strictly once per event. Do not assume every event arrives once or always follows a simple linear timeline.

### generation and observedGeneration

For a Deployment, `metadata.generation` represents the desired version of the object after changes affecting `spec`. `status.observedGeneration` indicates the configuration generation the Deployment controller has observed/processed. When `observedGeneration` is still lower than `generation`, `status` may not yet reflect the latest configuration.

**Note:** `observedGeneration` catching up to `generation` only indicates the controller observed that version; it **does not prove all Pods are Ready**. Inspect conditions, replica counts, and rollout status as well.

## 3. Major controllers and the resources they reconcile

In upstream Kubernetes, a single `kube-controller-manager` process runs many logically independent controllers. Do not think of it as one monolithic loop handling all object types by the same rules.

| Controller / controller group | Observes and reconciles | How to recognize in practice |
| --- | --- | --- |
| **Deployment controller** | Ensures ReplicaSets match the Deployment update strategy | Deployment template changes → creates/adjusts ReplicaSets for new and old revisions |
| **ReplicaSet controller** | Ensures valid Pod count matches the ReplicaSet's `spec.replicas` | Pod deleted → replacement Pod created |
| **StatefulSet controller** | Orchestrates Pods with stable names/identities, ordered creation/deletion/updates, and PVC templates when applicable | `web-0`, `web-1` with stable identities |
| **DaemonSet controller** | Maintains a Pod on eligible nodes | Log/monitoring agents running per node |
| **Job controller** | Tracks completion counts, task Pods, and retry/backoff policies | Batch Job completes or fails |
| **CronJob controller** | Creates Jobs on a schedule and according to concurrency/history policies | Periodic Jobs running per `schedule` |
| **Node lifecycle / taint-related controllers** | Monitors node health, updates node conditions/taints, and triggers Pod handling per rules | Node loses connectivity, Pods may be affected by `NoExecute` taints |
| **Namespace controller** | Performs resource cleanup workflow when deleting a namespace | Namespace in `Terminating` state |
| **Garbage collector** | Cleans up dependent objects based on `ownerReferences` and deletion policies | Dependent ReplicaSets/Pods cleaned up when owner is deleted |
| **PersistentVolume controller** | Reconciles PV/PVC bindings and storage lifecycle states | PVC binds to a matching PV |
| **EndpointSlice controller** | Maintains EndpointSlices for Services with selectors | Endpoint list updates when target Pods change |
| **HorizontalPodAutoscaler controller** | Reads metrics from appropriate metrics APIs and updates target scale replica counts | HPA instructs Deployment to scale up/down |

This list is for learning orientation, not an exhaustive catalog. Some control loops may be disabled, moved to separate processes, or implemented differently depending on distribution and cluster version.

Common points of confusion:

1. **Deployments do not directly maintain Pods.** The Deployment controller manages ReplicaSets; the **ReplicaSet controller** is what primarily keeps the Pod count aligned.
2. **HPA does not generate CPU/memory metrics.** It requires a metric source such as the Metrics API provided by metrics-server or adapters for custom/external metrics; the HPA controller uses those metrics to compute recommended replica counts.
3. **The EndpointSlice controller does not forward packets.** It maintains endpoint descriptions in the API; the cluster dataplane handles actual traffic routing.
4. **The Node controller does not replace the scheduler/kubelet.** During a node failure, updating node status, taints/eviction, choosing new nodes, and running containers are handled across distinct components.
5. **A bound PVC does not automatically mean data is mounted in the container.** CSI drivers, external controllers, kubelet, and attach/mount mechanisms all participate in the volume lifecycle.

## 4. Full control flow: Deployment → ReplicaSet → Pod

Suppose you declare a Deployment named `web` with three replicas. When submitted as YAML through the API server:

1. The API server authenticates, runs admission checks, and persists resource state.
2. The **Deployment controller** detects the Deployment, creates a new ReplicaSet (if needed), and adjusts ReplicaSet replica counts according to the rollout strategy.
3. The **ReplicaSet controller** observes the Pods owned by the ReplicaSet and creates the required Pods from `spec.template`.
4. The **Scheduler** finds eligible nodes for Pods lacking `spec.nodeName`, considering resources, taints/tolerations, affinity, and related constraints.
5. **Kubelet** on each selected node pulls the image, starts containers, executes health probes, and updates Pod status.
6. **Controllers** continue observing outcomes, updating ReplicaSet/Deployment status, and reconciling new changes.

If a Pod is deleted, the ReplicaSet controller typically creates a **new** Pod with a different name and UID to maintain the count. If a container inside an existing Pod crashes, **kubelet** handles restarts first according to `restartPolicy`; the ReplicaSet does not necessarily create a different Pod just because a container enters CrashLoopBackOff.

### Example manifest

Create `web.yaml` on a machine with `kubectl` to test in a lab namespace:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
~~~

In this example:

- `spec.replicas: 3` is the workload's Pod-count reconciliation target.
- `selector.matchLabels` must match labels in `template.metadata.labels` so the ReplicaSet claims the right Pods.
- `maxSurge: 1` allows temporarily having up to one extra Pod above the desired count during a rolling update; `maxUnavailable: 0` forbids intentionally reducing available Pods below the target during the update. If resources are insufficient for the surge Pod, the rollout may wait.
- `readinessProbe` determines the container's Ready signal; it governs Pod/Deployment readiness and usually determines whether the Pod appears as a ready endpoint in the Service.
- `Service` has selector `app: web`; the EndpointSlice controller maintains matching endpoints. Actual traffic routing is performed by the networking dataplane.
- `nginx:stable` is used for a simple lab; production environments need deterministic image versioning policies, preferring digest pinning to control changes.

Ownership relationships can be inspected via `metadata.ownerReferences`:

~~~text
Deployment/web
  └── ReplicaSet/web-<pod-template-hash>  (owner: Deployment)
        ├── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
        ├── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
        └── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
~~~

Hashes and suffixes are system-generated and not fixed. The `Service` in this example is **not a child of the Deployment**, even though both use the label `app: web`.

### When updating a Deployment version

When `spec.template` changes, the Deployment controller typically creates a new ReplicaSet, scaling up the new revision's replicas and scaling down the old revision's replicas per `strategy`. Every step still goes through the API server and depends on the scheduler, kubelet, readiness, and node resources. Therefore:

- `Deployment.status.updatedReplicas` shows the replica count belonging to the new Pod template.
- `Deployment.status.readyReplicas` reflects Ready Pods.
- `Deployment.status.availableReplicas` reflects Available Pods.
- `Progressing` / `Available` and `reason` inside `status.conditions` show whether a rollout is progressing or blocked.

Checking only that Pods are Running is **not enough** to conclude a rollout succeeded; also use `kubectl rollout status` and status fields.

## 5. Hands-on: observing control loops on a cluster

Prerequisites: a test cluster, accessible `kubectl`, and permissions to create namespaces/workloads. The commands below use a dedicated `kcm-lab` namespace to avoid affecting other applications.

### Step 1: Deploy and observe ownership relationships

~~~bash
kubectl create namespace kcm-lab
kubectl -n kcm-lab apply -f web.yaml
kubectl -n kcm-lab get deployment,replicaset,pod -l app=web -o wide
kubectl -n kcm-lab rollout status deployment/web
kubectl -n kcm-lab describe deployment web
~~~

Expected behavior: Deployment `web` has one ReplicaSet matching the current template, and that ReplicaSet has three Pods if the cluster has enough resources. During convergence, you may temporarily see fewer Pods or unready Pods.

Read detailed status:

~~~bash
kubectl -n kcm-lab get deployment web -o yaml
kubectl -n kcm-lab get replicaset -l app=web -o yaml
kubectl -n kcm-lab get pods -l app=web -o wide
kubectl -n kcm-lab get endpointslices -l kubernetes.io/service-name=web
~~~

In the Deployment, look for `spec.replicas`, `status.replicas`, `status.readyReplicas`, `status.availableReplicas`, `metadata.generation`, and `status.observedGeneration`. In the ReplicaSet and Pods, inspect `ownerReferences` to identify parent controllers.

### Step 2: Delete a Pod to observe self-healing

First list the Pod names:

~~~bash
kubectl -n kcm-lab get pods -l app=web
~~~

Then replace `<TEN_POD>` with an actual Pod name from the output:

~~~bash
kubectl -n kcm-lab delete pod <TEN_POD>
kubectl -n kcm-lab get pods -l app=web -w
~~~

Observe the old Pod transition to Terminating, a new Pod being created, and then moving to Ready if cluster capacity suffices. Press `Ctrl+C` to exit watch mode. **kube-controller-manager does not revive the old Pod itself**; the ReplicaSet controller creates a replacement object to satisfy the desired state.

### Step 3: Change desired state and watch controller convergence

~~~bash
kubectl -n kcm-lab scale deployment/web --replicas=5
kubectl -n kcm-lab get deployment,replicaset,pod -l app=web -w
~~~

In another terminal session, if available, inspect:

~~~bash
kubectl -n kcm-lab describe deployment web
kubectl -n kcm-lab get events --sort-by=.lastTimestamp
~~~

Right after scaling, `spec.replicas` may already be `5` while `readyReplicas` has not reached `5`. When conditions allow, the ReplicaSet controller creates extra Pods, the scheduler assigns nodes, kubelet starts containers and updates status, and the numbers eventually converge.

### Step 4: Observe a rolling update

~~~bash
kubectl -n kcm-lab rollout restart deployment/web
kubectl -n kcm-lab rollout status deployment/web
kubectl -n kcm-lab get replicaset -l app=web
kubectl -n kcm-lab describe deployment web
~~~

`rollout restart` updates an annotation in the Pod template, triggering a new rollout revision. You will see a new ReplicaSet gradually scale up while the old ReplicaSet scales down to 0 according to the update strategy. If surge Pods cannot be scheduled or fail readiness, the rollout may stall or report a progress deadline error.

### Step 5: Clean up the lab

~~~bash
kubectl delete namespace kcm-lab
~~~

This deletes all resources inside the newly created lab namespace. Run it only after finishing the lab and confirming the namespace contains no work that must be kept.

## 6. Workqueues, watches, and how controllers coordinate

Many real controllers follow an architecture composed of these layers:

~~~mermaid
flowchart LR
    API["Kubernetes API"] -->|"LIST + WATCH"| INF["Informer / cache"]
    INF -->|"Resource events"| Q["Rate-limited workqueue"]
    Q --> R["Reconcile(namespace/name)"]
    R -->|"Read current state"| INF
    R -->|"Create / Patch / Update / Delete"| API
    R -.->|"Transient error: requeue"| Q
~~~

**Informer/cache:** controllers can read eventually consistent state from an in-memory cache; caching reduces API load. Because the cache may lag slightly, controllers must tolerate reading stale data and encountering update conflicts.

**Queue keys:** rather than storing the full payload of every event, the workqueue typically stores object keys such as `namespace/name`. A worker dequeues a key and computes actions against the state read at processing time.

**One event can trigger multiple control loops:** creating a Deployment does not finish everything in a single API call. The Deployment controller creates a ReplicaSet; the ReplicaSet's creation triggers the ReplicaSet controller; created Pods drive the scheduler, kubelet, and various other controllers.

**API server issues or queue backlogs:** controllers may not converge immediately. Monitor both workload status and control plane health. A successful `kubectl apply` only proves the API accepted the request, not that the rollout has completed.

### Multiple control loops on the same resource

An object can be read and updated by multiple components, but each controller should own specific parts of state or behavior:

- Deployment controller manages ReplicaSets and rollout status.
- ReplicaSet controller manages the Pod count of a ReplicaSet.
- HPA controller updates desired replicas through the target workload's `scale` subresource.
- Scheduler assigns unscheduled Pods to nodes.
- Kubelet updates Pod status based on container execution.

If you repeatedly run `kubectl scale` while HPA is active, HPA will soon adjust the replica count back based on metrics. Likewise, editing Pods owned by a ReplicaSet directly is usually not durable: when a Pod is replaced, the new Pod is created from the parent controller's **Pod template**.

## 7. High availability of kube-controller-manager

In an HA control plane, multiple `kube-controller-manager` instances can run simultaneously. Controllers must avoid multiple instances concurrently performing conflicting orchestration actions. Kubernetes uses **leader election**, typically backed by `Lease` objects in the API, to choose which instance actively runs leader-elected control loops.

When the current leader can no longer hold its lease, another instance can acquire leadership and continue reconciling. Because control loops inspect current state and can re-run safely, leadership failover does not require replaying all historical events verbatim. Convergence delays can still occur during failover.

To understand the boundaries:

- **Leader election** prevents multiple instances from actively managing the same controller set concurrently; it does not fix application bugs inside Pods.
- **The API server/etcd** must remain available for controllers to observe and persist state; when disconnected, controllers cannot complete normal reconciliation.
- **Instance count and deployment layout** depend on the cluster: kubeadm often runs control plane components as static Pods, while managed Kubernetes may abstract away direct access.
- **Controller manager API permissions** are broad; authentication, authorization, and access to administrative endpoints must follow the control plane security model. Never grant controller-manager-level privileges to learner accounts just to view workload status.

## 8. Reading convergence signals and locating the failing stage

When a workload fails to reach desired state, determine **which stage in the chain** has not completed its work.

| Observed symptom | Stage to inspect | Next checks |
| --- | --- | --- |
| Deployment exists, no ReplicaSet yet | Deployment reconciliation, permissions/admission, control plane health | `kubectl describe deployment`, events, controller manager logs if permitted |
| ReplicaSet exists, but Pod count is short | ReplicaSet reconciliation, quota, admission, Pod creation errors | `kubectl describe rs`, events, and API errors |
| Pod exists, stuck `Pending` | Scheduler, capacity, taints/tolerations, affinity, volume binding | `kubectl describe pod`, `kubectl get nodes`, events |
| Pod `Running`, not `Ready` | Readiness probe, app/dependencies, ports, internal networking | `kubectl describe pod` and `kubectl logs` |
| Container `CrashLoopBackOff` | Process/container failure, configuration, dependencies | `kubectl logs --previous`, exit code, restartCount |
| Low `readyReplicas`, rollout incomplete | Distinguish uncreated Pods, unscheduled, image pull, readiness, or lack of capacity | `rollout status`, `describe deployment`, `get pods` |
| HPA not scaling as expected | Metrics pipeline, HPA conditions, min/max bounds, scaling behavior | `kubectl describe hpa`; Metrics API/adapter |
| Pods disappearing and recreating repeatedly | Workload controller compensating replica count, or failing workload/Job | OwnerReferences, Pod events, logs, Job/backoff |
| Namespace stuck `Terminating` | Remaining resources, finalizers, API discovery, or stuck controllers | Check `status.conditions`, resources, and finalizers |
| Node `NotReady`, Pods not moved elsewhere | Node lifecycle, taints/tolerations, timeouts, scheduler, volume constraints | `kubectl describe node` and individual Pod states |

### Recommended diagnostic workflow

**(1) Read desired state and observed state:**

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> -o yaml
kubectl -n <NAMESPACE> describe deployment <NAME>
~~~

Compare `spec.replicas` with `status.*Replicas`, and `generation` with `observedGeneration`. If status has not updated yet, wait briefly and re-check; if it persists, inspect events or control plane health.

**(2) Trace the owner and child objects:**

~~~bash
kubectl -n <NAMESPACE> get rs,pod -l app=<APP_LABEL> -o wide
kubectl -n <NAMESPACE> describe rs <REPLICASET_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

Labels only help filter quickly; **`ownerReferences` and selectors** establish actual ownership relationships. Avoid assuming every Pod sharing a label is owned by the same ReplicaSet.

**(3) Inspect events, logs, and state at the right layer:**

~~~bash
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> logs <POD_NAME> --all-containers=true
kubectl -n <NAMESPACE> logs <POD_NAME> --previous
kubectl get nodes
~~~

`--previous` only works when a prior terminated container instance exists. Kubernetes Events have finite retention, may be aggregated, and are not an immutable audit log of every change.

**(4) Only inspect controller manager logs when symptoms point to the reconciliation layer:** if workload controllers fail to create/update child resources despite a valid spec stored in the API, check leader/controller-manager status, watch/API errors, quotas/admission, or related events. On self-managed clusters, control plane logs may be read from static Pods/nodes; on managed clusters, use provider-supported logging/monitoring. Do not assume every user has direct control plane access.

### An easily misdiagnosed scenario

A Deployment wants **3 replicas**, and **3 Pods** exist, yet one Pod is in `ImagePullBackOff`. The Deployment/ReplicaSet controller does not create a fourth Pod simply because the third Pod is not Ready. The result may show `status.replicas = 3` and `status.readyReplicas = 2`. The root issue lies in **the Pod's ability to pull its image**, not necessarily in the ReplicaSet controller.

Conversely, if one Pod is completely **deleted**, the count of Pods owned by the ReplicaSet drops; the ReplicaSet control loop will create a new Pod. Both symptoms look externally like "missing one ready replica," yet they require two different remediations.

## 9. Safe operational principles

1. **Modify the object owning desired state:** update the Deployment/StatefulSet/DaemonSet or upstream GitOps config; avoid editing controller-generated Pods directly expecting changes to persist.
2. **Wait for convergence before concluding:** use `rollout status`, conditions, `observedGeneration`, and ready replica counts rather than relying solely on the exit code of `kubectl apply`.
3. **Know field ownership:** when HPA manages replica counts, manual `spec.replicas` changes may be overwritten; when GitOps manages manifests, in-cluster edits may be reverted during sync.
4. **Be cautious with finalizers and ownerReferences:** finalizers can keep an object in terminating state until cleanup completes. Force-removing finalizers can skip dependency cleanup; only use it when consequences are understood.
5. **Account for rolling update capacity:** `maxSurge`, `maxUnavailable`, Pod requests, quotas, and node capacity directly affect convergence speed and service availability.
6. **Monitor the right layer:** controller manager needs its own metrics/logs; scheduler, kubelet, CSI, and networking also have distinct signals. A stalled rollout can originate from any of these layers.
7. **Maintain least privilege:** application accounts and operators should only have necessary RBAC permissions. `kube-controller-manager` uses control plane identities/credentials, not arbitrary workload ServiceAccounts.

## 10. Concept summary

The most important mental model to remember is:

~~~text
Desired state declared (spec)
    → persisted via kube-apiserver
    → controller observes and reconciles
    → child resources / next actions created or adjusted
    → scheduler / kubelet / other components execute their parts
    → status reflects new observations
    → controller continues reconciling until converged or errors require intervention
~~~

**`kube-controller-manager` is the "reconciler" of many resource types, not the executor of all work in the cluster.** Understanding each controller's boundaries, reading gaps between `spec` and `status`, and following the Deployment → ReplicaSet → Pod chain enables deploying, updating, monitoring, and troubleshooting Kubernetes grounded in desired-state principles.
