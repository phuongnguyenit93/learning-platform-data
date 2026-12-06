# Distinguishing Declarative State from Observed State in Kubernetes

## Learning Objectives

Kubernetes orchestrates workloads by storing **desired state**, tracking **observed state**, and continuously trying to close the gap between the two. Understanding this distinction is fundamental when creating Pods, Deployments, and Services, and also supports safe updates, monitoring, scheduling, storage, access governance, and autoscaling.

After this lesson, you will be able to:

1. Distinguish intent in a manifest, declarative state accepted by the API, state reported by controllers/kubelet, and actual state occurring on nodes.
2. Recognize the roles of `spec`, `status`, `metadata.generation`, `status.observedGeneration`, `metadata.resourceVersion`, and `conditions`.
3. Explain how `kube-apiserver`, controllers, the scheduler, kubelet, and the container runtime collaborate in the reconciliation loop.
4. Read `kubectl apply`, `get`, `describe`, and `rollout status` outputs to determine whether a resource has merely been recorded or is operating as targeted.
5. Investigate cases where Pods are not Ready, rollouts are incomplete, or status is delayed without directly editing `status` or tampering with Kubernetes internal data.

## 1. Four State Layers to Keep Separate

Imagine an operations team wants a web application to have **three Pods ready to serve**. A YAML file declares `replicas: 3`, but the cluster can only run two Pods due to insufficient resources or an image pull failure. The declarative file is still valid; orchestration simply has not reached its target yet.

In practice, there are four layers of information:

| Layer | Question Answered | Example |
|---|---|---|
| **Intent outside the cluster** | What configuration do dev/CI-CD/GitOps teams want? | A manifest in Git contains `spec.replicas: 3`. |
| **Declarative state in the Kubernetes API** | What desire does the API server currently record? | The stored Deployment has `spec.replicas: 3`. |
| **Observed state via the Kubernetes API** | What have Kubernetes components reported? | `status.readyReplicas: 2`, `status.availableReplicas: 2`. |
| **Actual system state** | What are processes, networking, and resources actually doing at that exact moment? | A container just suffered OOM or just passed its readiness probe but has not updated the API yet. |

The first two layers are not necessarily identical. For instance, the Git file still wants three replicas, but someone ran `kubectl scale` or an HPA modified the configuration in the API to four replicas. In that case, you need to identify the **source managing desired state** and who has permission to write that field.

The last two layers are also not necessarily identical millisecond-by-millisecond. State recorded in the API reflects information that components have observed **and successfully submitted**. It can lag behind actual events on the node.

> **Principle:** `spec` expresses what Kubernetes should try to produce; `status` describes what responsible components have observed and reported. `status` is not an absolute real-time measurement.

### Desired State Model Diagram

~~~mermaid
flowchart TB
    G["Manifest in Git / CI-CD<br/>operator intent"]
    U["kubectl apply / GitOps / API client"]
    A["kube-apiserver<br/>authentication, admission, object storage"]
    D[("API Object<br/>spec + status")]
    C["Controller / scheduler<br/>watch and reconcile"]
    K["Kubelet / container runtime<br/>create and run workload"]
    O["Observed state<br/>Ready, replicas, conditions, events"]
    G --> U --> A
    A <--> D
    D -->|"watch / list"| C
    C -->|"create/update objects via API"| A
    A --> K
    K -->|"report status via API"| A
    O -.->|"represented in status"| D
    K -.-> O
~~~

The diagram illustrates the conceptual flow; in actual operation, kubelet watches Pods assigned to its node via the API, the scheduler assigns Pods, and controllers act on API objects. Components do not pass execution commands directly down a single linear path as shown in the diagram.

## 2. Where Do `spec`, `status`, and `metadata` Live?

A Kubernetes object typically has the structure:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: state-lab
spec:
  replicas: 3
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
            initialDelaySeconds: 2
            periodSeconds: 5
~~~

This is an **input Deployment manifest**. It does not contain `status` yet because the application has not been observed. Once accepted by the API server, the controller can create a ReplicaSet and Pods; kubelet starts launching containers and reporting results.

When inspecting with `kubectl get deployment web -o yaml`, you may encounter an excerpt like the following (**illustrative** figures, not output from a live cluster):

~~~yaml
metadata:
  generation: 2
  resourceVersion: "18420"
spec:
  replicas: 3
status:
  observedGeneration: 2
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
  unavailableReplicas: 1
  conditions:
    - type: Available
      status: "False"
      reason: MinimumReplicasUnavailable
    - type: Progressing
      status: "True"
      reason: ReplicaSetUpdated
~~~

The excerpt above expresses: the API records a desire for **three replicas**; the controller has processed declarative generation 2; three Pods belonging to the new version are counted in the update progress, but only two Pods are Ready/Available as of the latest observation. It does **not** prove one Pod has stopped running: that Pod could be starting up, not yet Ready, or encountering an issue.

### Comparing Fields

| Field | Who Provides / Role | What Can Be Inferred? |
|---|---|---|
| `metadata.name`, `namespace` | Resource identity in the API | Know the exact object being inspected. |
| `spec.replicas` | User, higher-level controller, or HPA modified via API | Number of replicas the Deployment **currently desires**. |
| `status.replicas` | Aggregated by Deployment controller | Number of Pods belonging to the Deployment counted in observed state. |
| `status.updatedReplicas` | Deployment controller | Number of replicas matching the Deployment's new Pod template. |
| `status.readyReplicas` | Deployment controller, based on Pod status | Number of replicas that have reached the Ready condition. |
| `status.availableReplicas` | Deployment controller | Number of replicas meeting the Available condition, factoring in `minReadySeconds` if configured. |
| `status.conditions` | Corresponding controller | Signals of progress, availability, error, or reason; specific meaning depends on `kind`. |
| `metadata.generation` | Managed by API server | Generation of declarative state; typically increments when `spec` changes. |
| `status.observedGeneration` | Reported back by controller, if the resource type supports it | Declarative generation that the controller has observed/processed. |
| `metadata.resourceVersion` | API server | Object version token used for conditional updates and LIST/WATCH; must be treated as **opaque**. |

**Do not equate `readyReplicas` with `availableReplicas`:** if the Deployment sets `minReadySeconds: 20`, a Pod may already be Ready without having been Ready continuously long enough to count as Available. Additionally, during a rolling update, `updatedReplicas` may not yet equal `status.replicas` because Pods from the old ReplicaSet still exist.

Some status fields may be **absent** rather than zero, especially before any report arrives. Therefore, do not conclude a resource is broken just because YAML lacks `readyReplicas` immediately after creation.

## 3. Reconciliation: What Happens After Declaration?

Orchestration does not happen as a synchronous transaction that finishes creating all containers before returning to the command. The reconciliation loop receives changes from the Kubernetes API, compares observed state with the target, performs an adjustment step, and continues watching.

~~~mermaid
flowchart LR
    A["Read spec / watch changes"]
    B["Observe related objects"]
    C{"Target reached?"}
    D["Create / modify / delete objects<br/>via Kubernetes API"]
    E["Update status, conditions"]
    F["Wait for events / retry / resync"]
    A --> B --> C
    C -->|"Not yet"| D --> E --> F --> A
    C -->|"Yes"| E --> F
~~~

For the Deployment in the example:

1. The operator submits YAML via `kubectl apply`. `kube-apiserver` checks identity, RBAC permissions, admission, and schema, then accepts or rejects the change.
2. Upon successful write, the Deployment in the API has `spec.replicas: 3`. The `configured` or `created` message reflects that the resource change was accepted, **not a guarantee that three Pods are Ready**.
3. The Deployment controller observes `spec` and manages a ReplicaSet matching the Pod template; the ReplicaSet controller proceeds to create the required number of Pods.
4. The scheduler finds nodes for unassigned Pods; the outcome depends on requests, taints/tolerations, affinity, topology, resources, and other constraints.
5. Kubelet on the chosen node executes the Pod through the container runtime and sends Pod status to the API. Readiness/liveness/startup probes, image pull capability, volumes, and networking affect the outcome.
6. Controllers aggregate Pod status, write Deployment status, and continue reconciling if discrepancies remain.

Key point: observed state is **not a knob to edit directly**. Usually, the operator fixes `spec` or the underlying cause, while controllers/kubelet update `status`.

### Why Might the Reconciliation Loop Not Converge?

Kubernetes tries to reach desired state but **cannot guarantee convergence**. For example, if the cluster lacks CPU, traffic is blocked by a NetworkPolicy, or no matching storage class exists, a Pod may stay Pending indefinitely. A wrong image can put a Pod into `ImagePullBackOff`. A misconfigured readiness probe can leave a container running while the Pod is not ready to receive traffic.

When discrepancies persist, Kubernetes surfaces them through status fields, conditions, and Events; sometimes status itself lags due to connectivity or control-component issues. Troubleshooting must rely on specific signals.

## 4. Update Timing: `generation` and `observedGeneration`

When a user changes a Deployment's declarative settings, such as scaling from 3 to 4 replicas, the API server typically increments `metadata.generation`. The controller processes the new spec version and then reports the corresponding `status.observedGeneration`.

Example read immediately after a change:

~~~yaml
metadata:
  generation: 7
spec:
  replicas: 4
status:
  observedGeneration: 6
  readyReplicas: 3
~~~

At this moment, the controller **has not yet reported observing generation 7**. The `readyReplicas: 3` figure may still reflect the state before the new scale request was processed. Waiting briefly and rechecking makes more sense than immediately concluding the controller is broken.

Once `status.observedGeneration: 7`, we only know the controller has processed the new declarative generation **to the point of acknowledging it**. That does **not mean** the rollout succeeded or the application is ready. You must continue checking `readyReplicas`, `updatedReplicas`, `availableReplicas`, `conditions`, and Pod health.

Some resources do not provide `status.observedGeneration` like Deployment does; do not apply the same check mechanically to every `kind`.

### How Does `resourceVersion` Differ from `generation`?

- `metadata.generation` typically represents the **generation of desired state**. It is useful for comparing the spec version seen by the controller against `observedGeneration`.
- `metadata.resourceVersion` serves synchronization and update conflict detection in the Kubernetes API, including metadata or status changes. Kubernetes requires clients to treat this value as **opaque**: do not add 1, do not infer timestamps, and do not sort it to compare across different objects.
- `creationTimestamp` and `managedFields` are other metadata fields; `managedFields` helps track field managers/ownership, but does not replace workload health checks.

If a user edits `spec` and a controller updates `status` nearly simultaneously, `resourceVersion` may change even when `generation` does not increment. Seeing different values for the two is normal.

## 5. Conditions and Events: Reading Signals Properly

Status is not just a single word like "Running" or "Ready". Many objects declare **conditions** as status indicators containing `type`, `status`, `reason`, `message`, and usually a transition timestamp.

Deployment examples:

- `Available=True` indicates the Deployment meets minimum availability requirements as evaluated by the controller; **it does not automatically prove all replicas are Ready or that the application meets its SLO**.
- `Progressing=True` indicates the rollout has made progress or completed depending on `reason` and timing; read `reason` rather than looking only at the boolean.
- `Progressing=False` with `reason=ProgressDeadlineExceeded` indicates the rollout did not make expected progress within the allowed deadline. The Deployment controller reports this condition; it does not automatically roll back the Deployment to an earlier version.
- `ReplicaFailure=True` may reflect controller errors when creating/deleting replicas, such as quota errors.

Pod examples:

| Field/Condition | Question to Answer |
|---|---|
| `status.phase` | Is the Pod Pending, Running, Succeeded, Failed, or Unknown per Pod phase definitions? |
| `conditions[Ready]` | Is the Pod currently considered ready to serve traffic? |
| `conditions[ContainersReady]` | Are the evaluated containers Ready? |
| `containerStatuses[*].state` | Is the container Waiting, Running, or Terminated, and for what reason? |
| `restartCount` | How many times has the container restarted as reported? |
| Events | Are there scheduling, pulling, volume mount, or probe failure events? |

**A `Running` Pod is not necessarily `Ready`.** `Running` typically means the Pod has been bound to a node and its containers have been created, with at least one container running or in the process of starting/restarting. Ready also depends on readiness conditions and gates.

**Events** help show developments like `FailedScheduling`, `FailedMount`, `BackOff`, and `Unhealthy`. However, Events have a retention window and may be aggregated; they are useful diagnostic data, not a complete immutable audit log. Container logs and metrics also belong to different observability layers and are not automatically stored in full inside `status`.

## 6. Same Principle Across Different Resource Types

Not all objects share the same `spec/status` structure. Read the schema and semantics of each type instead of mechanically applying Deployment fields.

| Resource | Declarative State (Example) | Observed State (Example) | Discrepancy to Watch |
|---|---|---|---|
| **Deployment** | `spec.replicas: 3`, Pod template | `readyReplicas: 2`, `conditions` | Not enough ready replicas; rollout incomplete. |
| **Pod** | Containers, resources, volumes, scheduling constraints | `phase`, `conditions`, `containerStatuses`, `podIP` | Bad image, container crashing, probe failing. |
| **Service** | Selector, `ports`, `type` | For LoadBalancer, may have `status.loadBalancer.ingress` | Service created but lacks external address or lacks endpoints. |
| **PersistentVolumeClaim (PVC)** | Size, access modes, storage class | `status.phase` (Pending/Bound/...) | Suitable volume not yet provisioned/bound. |
| **Job** | Template, `completions`, `parallelism` | `active`, `succeeded`, `failed`, `conditions` | Task declared to run but target not yet completed. |
| **Node** | Intentional settings such as `spec.unschedulable`, taints | Node conditions, capacity, allocatable | Node NotReady or insufficient resources for new Pods. |
| **HorizontalPodAutoscaler (HPA)** | Target object to scale, min/max replicas, target metrics | Current/desired replicas and metrics in HPA status | HPA wants to scale but is capped, missing metrics, or has not converged. |

### Service Is a Special Example

A `ClusterIP` Service has `spec.clusterIP` typically assigned by default by the API server. Having a `clusterIP` **does not prove any Pod is Ready**. To check the path to backends, cross-check:

~~~bash
kubectl -n state-lab get svc web -o wide
kubectl -n state-lab get pods -l app=web --show-labels
kubectl -n state-lab get endpointslices -l kubernetes.io/service-name=web
~~~

EndpointSlices are updated by controllers from Service/Pod state and are separate API resources. A Service cannot turn a non-running Pod into a ready application simply by declaring a selector.

### HPA Can Modify the Very `spec` Being Observed

When an HPA manages a Deployment, the HPA controller can change desired replicas on the scale subresource based on metrics and policy. When that happens, `spec.replicas` in the API no longer necessarily equals the number in the Git manifest. If GitOps or a `kubectl apply` command repeatedly reapplies a different replica field, the two sides can fight over field ownership and cause oscillation. You must determine who owns the replica count and configure the pipeline accordingly.

Therefore, when seeing "drift", distinguish:

- **Drift between Git and `spec`:** another actor modified desired state in the cluster.
- **Drift between `spec` and `status`:** the controller has not finished or cannot finish orchestration.
- **Drift between `status` and reality:** observation/reporting is delayed or failing to update, requiring checks of kubelet, API, probes, and telemetry.

## 7. Hands-On: Observing a Deployment's Convergence Journey

**Environment:** a test cluster (kind, minikube, or an authorized lab cluster), `kubectl` configured, and permissions to create namespaces/Deployments/Pods and delete resources you create. The exercise does not require direct etcd access or editing control state.

### Step 1 — Confirm Cluster Context

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Proceed only if `current-context` points to the test environment. If you lack permission to create namespaces, ask an administrator for an appropriate lab namespace and adjust `metadata.namespace` in the manifest accordingly.

~~~bash
kubectl create namespace state-lab
~~~

Save the Deployment manifest from Section 2 into a file named **web.yaml** on your lab machine. Since the manifest already includes `namespace: state-lab`, do not implicitly change namespaces when running commands.

### Step 2 — Validate and Declare Desired State

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl apply -f web.yaml
kubectl -n state-lab get deployment web
kubectl -n state-lab get deployment web -o yaml
~~~

Observe:

- `kubectl apply` returns `created`, `configured`, or `unchanged`: the result of the **API request**, not proof that the rollout met its target.
- `spec.replicas` will be 3, unless another actor modifies the configuration.
- `status` may initially be empty or not yet reflect all Pods in the first few seconds.
- `metadata.generation` and `status.observedGeneration` help tell whether the controller has processed the new declarative generation when those fields are present.

`--dry-run=server` still calls the Kubernetes API and is subject to RBAC/admission; it requires a reachable cluster. Depending on permissions, it may be rejected.

### Step 3 — Watch the Reconciliation Loop

Open a first terminal:

~~~bash
kubectl -n state-lab get deployment web --watch
~~~

In a second terminal:

~~~bash
kubectl -n state-lab get replicasets
kubectl -n state-lab get pods -l app=web -o wide
kubectl -n state-lab rollout status deployment/web --timeout=180s
kubectl -n state-lab get deployment web -o yaml
~~~

Record three points in time: immediately after `apply`, when part of the Pods are Ready, and when `rollout status` finishes. If the rollout fails to complete within the timeout, that is a result to investigate; do not assume a lab cluster always has sufficient resources or networking to succeed.

Example interpretation of hypothetical output:

| Time Point | `spec.replicas` | `readyReplicas` | `availableReplicas` | Notes |
|---|---:|---:|---:|---|
| Immediately after apply | 3 | not yet populated | not yet populated | API accepted target; controller has not reported full count yet. |
| During rollout | 3 | 1 | 1 | One Pod Ready/Available; discrepancy remains. |
| After rollout stabilizes | 3 | 3 | 3 | Matches target at replica level per current observations. |

In this example `minReadySeconds` is not set, so Ready and Available may coincide when other conditions are satisfied; in other configurations the two numbers can differ.

### Step 4 — Change Desired State, Observe Generation

In the second terminal:

~~~bash
kubectl -n state-lab scale deployment/web --replicas=4
kubectl -n state-lab get deployment web -o yaml
kubectl -n state-lab rollout status deployment/web --timeout=180s
kubectl -n state-lab get pods -l app=web
~~~

Before and after scaling, compare:

1. Did `spec.replicas` change from 3 to 4?
2. Did `metadata.generation` change? Has `status.observedGeneration` caught up?
3. Did `readyReplicas` reach 4? If not, what reason is reported in `conditions` and Pod events?

Note: `kubectl scale` immediately modifies desired state in the API. If you subsequently run `kubectl apply -f web.yaml` containing `replicas: 3`, the outcome depends on apply method, field management, and managing actors; to avoid unintended oscillation loops, practice only on a lab cluster.

### Step 5 — If Metrics Do Not Converge

~~~bash
kubectl -n state-lab describe deployment web
kubectl -n state-lab get pods -l app=web -o wide
kubectl -n state-lab get events --sort-by=.lastTimestamp
~~~

After identifying the exact Pod name, inspect:

~~~bash
kubectl -n state-lab describe pod POD_NAME
kubectl -n state-lab logs POD_NAME --all-containers=true --tail=100
~~~

Replace `POD_NAME` with the Pod name from `kubectl get pods`. When using `logs`, a container that has never run may have no logs; read Events and container states first. Do not assume every unready Pod is a scheduler error.

### Step 6 — Cleanup

Stop `--watch` with Ctrl+C and then delete **only the namespace created for this lab**:

~~~bash
kubectl delete namespace state-lab
~~~

Deleting the namespace requests deletion of all resources inside it. Do not run it if the namespace is shared with others' workloads.

## 8. Investigating When `spec` and `status` Differ

When the target is not met, choose your diagnostic path based on signals rather than editing `status`:

| Signal | Possible Explanation | Verification Step |
|---|---|---|
| `metadata.generation > status.observedGeneration` | Controller has not yet reported processing the new declarative generation. | Wait briefly; check controller and API health if persistent. |
| Deployment missing `readyReplicas` | Pods creating, Pending, crashing, or failing readiness. | `get pods`, `describe pod`, Events, logs. |
| Pod Pending with `FailedScheduling` | No suitable node given resources/taints/affinity or other constraints. | `describe pod`, Node conditions/allocatable, scheduling events. |
| Pod `ImagePullBackOff` | Unable to pull image or registry auth failure. | Image name/tag, DNS, registry network, `imagePullSecrets`, events. |
| Pod `CrashLoopBackOff` | Container process failing repeatedly due to command, config, OOM, probe, etc. | Container states, `logs --previous` if available, resource limits. |
| Pod Running but NotReady | Readiness probe/gate failing or app not ready yet. | `describe pod`, readiness probe, application logs. |
| Deployment `ProgressDeadlineExceeded` | Rollout failed to progress within deadline. | Deployment conditions, ReplicaSet, Pod events; choose root-cause fix or controlled rollback. |
| Service has IP but clients cannot reach app | Service IP exists, but endpoints, DNS, selector, `targetPort`, or dataplane have issues. | Service/Pod labels, EndpointSlice, test in-cluster connectivity. |
| PVC Pending | Cannot bind/provision suitable volume. | `describe pvc`, StorageClass, PV, CSI events. |
| Replica count keeps fluctuating | HPA, manual commands, or GitOps concurrently adjusting `spec`. | `get hpa`, change history, field ownership, management policy. |

### Reading Status Along the Dependency Chain

For a Deployment, inspect in order:

~~~text
Deployment.spec
  -> Deployment.status / conditions
  -> ReplicaSet
  -> Pod.status / conditions / containerStatuses
  -> Pod Events and container logs
  -> Node / runtime / network / volume as needed
~~~

Do not read a single field and jump to conclusions about root cause. For example, `readyReplicas: 0` only describes the symptom; Events may reveal the Pod is Pending due to a missing volume, or the container is running while its readiness probe returns 503.

### When Might Status Be Stale?

Status fields are updated asynchronously. Displayed status may lag when:

- kubelet cannot communicate reliably with the API server;
- a controller is failing, overloaded, or behind on its work queue;
- status was just submitted but the client is viewing an earlier snapshot/list or cache;
- updates to `spec`, Pods, or readiness just occurred and the system has not adjusted yet.

Therefore, good observation combines `--watch` or refetching status after a reasonable interval with logs, Events, and metrics. Do not deduce millisecond-accurate timelines from a single `kubectl get`.

## 9. Operating Safely with `spec` and `status`

1. **Fix intent or root cause:** to increase replicas, change the desired field via API/GitOps appropriately; if a Pod is unready, fix image, probes, resources, or dependencies after identifying the error.
2. **Do not set `status.readyReplicas` manually:** for resources with a status subresource, the normal update path for `spec` and the `/status` update path are separate. Status is output reported by controllers or authorized components, not a manual control knob.
3. **Respect permissions and consistency:** RBAC may grant `update` on a resource differently from `update` on its `status` subresource. Never access or write directly to etcd to alter state; use the Kubernetes API.
4. **Be cautious with rollbacks:** `kubectl rollout undo` modifies the Deployment's desired state to a stored revision; understand impacts on the app, database, config, and compatibility. It does not automatically restore application data.
5. **Track which actor manages each field:** when using HPA and GitOps together, define the source of authority for `replicas` to avoid two independent reconciliation loops setting conflicting values.
6. **Declare completion only against explicit criteria:** a successful `apply`, controller catching up to generation, completed rollout, Ready Pods, and passing functional checks are **different verification levels**.

### Distinguishing Levels of Success

| Verification Level | Indicator | What Cannot Yet Be Claimed |
|---|---|---|
| Manifest valid and API request accepted | `kubectl apply` returns success | Whether the scheduler can assign a node. |
| Controller processed new `spec` | `observedGeneration` matches `generation` (if supported) | Whether Pods are Ready. |
| Deployment rollout completed | `kubectl rollout status` exits successfully | Does not prove the application meets business requirements or SLOs. |
| Pods and Service serve connections | Pods Ready, EndpointSlice accurate, connectivity test passes | Does not prove absence of data bugs, latency, or feature defects. |
| Operation meets operational targets | App health checks, metrics, logs, tracing, functional tests | Ongoing monitoring is still required because state can change. |

## 10. Self-Check Questions

1. A file in Git declares `replicas: 3`, but `kubectl get deployment -o yaml` shows `spec.replicas: 5`. Which state layers are diverging? What role could HPA play?
2. After `kubectl apply`, you see `deployment.apps/web configured` yet `readyReplicas: 1` while `spec.replicas: 3`. What has succeeded and what remains unproven?
3. What hypothesis do `metadata.generation: 9` and `status.observedGeneration: 8` suggest? If both equal 9, is that enough to conclude the system is healthy?
4. Why might a Pod in the `Running` phase still be absent from a Service's ready serving backends?
5. How should `status.updatedReplicas: 3` and `status.readyReplicas: 2` during a rolling update be interpreted?
6. Why should `resourceVersion` not be used as a timestamp or incremented manually?
7. When a Pod is `Pending`, which fields/Events should you inspect before changing node configuration?
8. If someone repeatedly runs `kubectl scale` to set a Deployment to four replicas while GitOps repeatedly reapplies three replicas, is the problem in `status` or in how `spec` is managed?

**Key Takeaways:** Kubernetes stores the **target** in API configuration, while orchestration components continuously update **observed results**. The gap between `spec` and `status` is a signal for understanding reconciliation progress, not automatically an error. To operate safely, track generation, conditions, Pods, Events, and application health layer by layer before deciding to make changes.
