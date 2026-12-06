# Desired State, Control Loops, and Reconciliation

## Lesson Objectives

In Kubernetes, a Deployment may declare three replicas while at a given moment the cluster runs only two. If a Pod disappears, the system can create another Pod without an operator re-running a `run` command. These behaviors stem from **desired state**, **control loops**, and **reconciliation**.

After this lesson, you will be able to:

- Distinguish desired state, observed state, and actual workload state.
- Interpret `spec`, `status`, `metadata.generation`, `status.observedGeneration`, and `conditions` where supported by the object.
- Explain why controllers repeat observing, comparing, acting, and re-checking rather than executing once upon receiving a request.
- Follow the reconciliation chain from Deployment to ReplicaSet, Pod, scheduler, kubelet, and Service.
- Predict how Kubernetes reacts when a Pod is deleted, replica count changes, an image cannot be pulled, or a Node lacks resources.
- Use `kubectl` to distinguish “converging,” “not yet converged,” and “unable to converge without fixing the root cause.”
- Apply desired-state orchestration thinking to safely deploy, update, monitor, and troubleshoot workloads.

**Context:** This is foundational material for the Kubernetes orchestration module, before diving deeper into Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. Examples assume familiarity with containers, YAML, and basic cluster structure.

## 1. From Container Run Commands to State Declarations

Suppose the `orders-api` service needs **3 replicas** to process orders. A manual approach picks hosts one by one, starts 3 containers, monitors them, and writes scripts to restart on failure. When a host disconnects, the script must decide whether containers need to be recreated elsewhere, where CPU and RAM remain available, and how other services discover the new addresses.

Kubernetes changes the starting point. The administrator declares:

> I want three replicas of `orders-api` using the specified image version, with the configured resource requirements and health checks.

This is a **target to maintain**, not a one-off container launch command. Kubernetes stores the declaration as an API object, observes reality, and uses multiple control components to steer the system toward the target.

| Approach | Example | What happens after the initial action finishes |
|---|---|---|
| Imperative | “Start one more container on host A” | The task runs once; ongoing maintenance of count and placement requires separate tooling |
| Declarative | “Deployment `orders-api` requires 3 replicas” | Kubernetes continuously tries to maintain the declared result, even through subsequent disruptions |

Kubernetes still provides imperative-style commands like `kubectl scale` or `kubectl set image`. Crucially, these commands **usually modify the object's desired state via the API**; controllers then act on the underlying resources.

### Easy analogy: a thermostat

A thermostat has a target setpoint of 25°C and its sensor reads 29°C. The controller compares the two values, turns on cooling, measures again, and continues until near 25°C. If a room door is left open, the system may struggle to reach the target even while the controller keeps working.

In Kubernetes:

- The target temperature corresponds to **desired state**.
- The sensor reading corresponds to **observed state**.
- Turning cooling on/off corresponds to a **reconciliation action**.
- Sensors, controller, and actuators correspond to components supplying status, making decisions, and executing changes.

This analogy illustrates continuous feedback, though Kubernetes is more complex: many independent controllers operate simultaneously, status updates asynchronously, resources can be exhausted, and rules are richer than matching a single number.

## 2. Three Concepts Not to Equate

### 2.1. Desired state

Desired state is the configuration the system is asked to achieve. For a Deployment, desired values include `replicas`, image, Pod template, update strategy, and how managed Pods are selected.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example.com/orders-api:2.3.0
```

This is a **structural illustration** manifest; `example.com/orders-api:2.3.0` is a placeholder address, not for real deployment. The number 3 means “strive to maintain 3 Pod replicas matching the template,” not “immediately upon applying, 3 Pods are running and ready.”

### 2.2. Observed state

This is what Kubernetes and execution components **have recorded** about the object. For instance, a Deployment may report:

```yaml
status:
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 2
  availableReplicas: 2
  observedGeneration: 7
```

This snippet illustrates the `status` block, not a full manifest. It indicates three replicas exist on the updated template, yet only two are ready/available under current criteria. These fields have **distinct definitions** and must not be used interchangeably:

| Common Deployment field | Practical meaning |
|---|---|
| `spec.replicas` | Desired Pod replica count in current configuration |
| `status.replicas` | Total replicas reported by the Deployment from observed state |
| `status.updatedReplicas` | Replicas running the latest Pod template |
| `status.readyReplicas` | Replicas whose Pods are in the Ready condition |
| `status.availableReplicas` | Replicas meeting Available criteria for the Deployment, including `minReadySeconds` if set |
| `metadata.generation` | Generation counter of desired config; typically increments when `spec` changes |
| `status.observedGeneration` | Generation the controller reports having processed/observed, when supported by the resource |

**Note:** `status` is a point-in-time report in an asynchronous system; it can lag behind reality. Not every resource type exposes the same `status` fields or `observedGeneration`. When analyzing, know which object type you are reading and which controller updates it.

### 2.3. Actual state

This is what is truly happening on the Node and inside the application: is the container actually running, is the process returning HTTP success, can data be persisted, can clients connect, and so on. Kubernetes observes part of actual state through kubelet, the container runtime, probes, CNI, CSI, and controllers; many business signals still require monitoring tools or application instrumentation.

For instance, a running container in a `Ready` Pod can still return incorrect business results. **Controllers can only auto-correct discrepancies within the signals and actions they were built to handle.**

## 3. How Does a Control Loop Work?

A Kubernetes control loop typically follows this logic:

1. **Observe:** read desired configuration and the state of related resources from the Kubernetes API/caches.
2. **Compare:** identify differences between what is wanted and what is observed.
3. **Act:** create, modify, delete, or adjust needed objects/resources; do nothing if they already match.
4. **Reobserve:** wait for feedback, process events, or trigger the next reconciliation pass and evaluate again.

```mermaid
flowchart LR
    D["Desired state<br/>spec.replicas = 3"] --> C["Controller<br/>observes and compares"]
    O["Observed state<br/>only 2 replicas"] --> C
    C --> Q{"Target reached?"}
    Q -->|No| A["Write change via API<br/>request additional replica"]
    A --> N["Execution components<br/>create / run Pod"]
    N --> S["Status, events,<br/>new observations"]
    S --> O
    Q -->|Reached within managed scope| W["No action needed;<br/>continue watching"]
    W -.-> C
```

This is a conceptual model; there is no single “central loop” doing everything. Kubernetes runs **many specialized controllers**, each watching its own set of objects. Controllers react to events/watches, process work queues, and re-reconcile when needed. Do not picture control loops as a single fixed-interval scan over the entire cluster.

### 3.1. Reconciliation is a continuous process

A state change rarely finishes within a single API call. When you apply a Deployment, the API server accepts and stores the object before the controller creates the ReplicaSet, the ReplicaSet creates Pods, the scheduler assigns Nodes, kubelet launches containers, and probes mark them Ready.

Illustrative timeline example:

| Time | Desired state | Observed state | Action / progression |
|---|---|---|---|
| T0 | 3 Pods | No Deployment yet | Operator submits manifest |
| T1 | 3 Pods | Deployment saved, 0 Pods | Deployment controller creates/adjusts ReplicaSet |
| T2 | 3 Pods | ReplicaSet targets 3, 1 Pod exists | ReplicaSet controller creates more Pods |
| T3 | 3 Pods | 3 Pods created, 1 Pod unassigned | Scheduler picks an eligible Node |
| T4 | 3 Pods | 3 Pods `Running`, 2 Pods `Ready` | kubelet/probes continue updating status |
| T5 | 3 Pods | 3 Pods `Ready` | Deployment meets configured availability criteria |
| T6 | 3 Pods | One Pod deleted | ReplicaSet controller creates replacement Pod; cycle continues |

In reality, steps may overlap, interleave, repeat, or fail; the table merely illustrates convergence direction.

### 3.2. Reconciliation is not “execute once”

Distributed systems can redeliver events, suffer transient disconnects, hit optimistic concurrency conflicts, or read caches slightly behind the API server. Therefore, controller logic aims for **idempotence**: processing the same state again yields a stable outcome without creating unwanted duplicate resources.

For example, if a ReplicaSet targets 3 and observes 3 matching Pods, it does not create a fourth. If it sees 2 Pods, it attempts to create 1 more. If the creation request fails because the API is temporarily unavailable, the controller can retry. Submitting an API request does not guarantee the request succeeded or that the Pod is already ready.

Simple conceptual pseudocode:

```text
reconcile(resourceKey):
    desired = readDesiredFromAPI(resourceKey)
    observed = readManagedObjects(resourceKey)

    if resource no longer exists:
        handleDeletionIfNeeded()
        return

    difference = compare(desired, observed)
    if difference requires changes:
        requestChangesThroughAPI(difference)

    reportObservedStatusIfSupported()
    retryOrRequeueWhenNeeded()
```

This is **pseudocode** illustrating the concept, not the source code of a specific Kubernetes controller. Some controllers adjust external resources via separate APIs, some rely on informers/work queues, and each has distinct logic, retry conditions, and error strategies.

## 4. Components Participating in Reconciliation

```mermaid
flowchart TB
    User["Operator / CI-CD / GitOps"] -->|Submit declaration| API["kube-apiserver"]
    API <-->|Persist and read data| ETCD[("etcd")]
    API -. "Events/status" .-> DC["Deployment controller"]
    DC -->|Manage ReplicaSet via API| API
    API -. "Watch ReplicaSet/Pod" .-> RC["ReplicaSet controller"]
    RC -->|Create/delete Pods via API| API
    API -. "Unassigned Pods" .-> SCH["kube-scheduler"]
    SCH -->|Write selected Node via API| API
    API -. "Assigned Pods" .-> KL["kubelet on Node"]
    KL --> CR["Container runtime"]
    CR --> P["Running container"]
    KL -. "Pod status" .-> API
```

| Component | Role in convergence | Not directly responsible for |
|---|---|---|
| `kube-apiserver` | Gateway to Kubernetes objects; authentication, authorization/admission, and accepting updates | Executing containers on Nodes itself |
| `etcd` | Persists critical cluster object state | Deciding how many Pods to create |
| Deployment controller | Manages ReplicaSets per Deployment strategy and Pod template | Pulling images or running processes itself |
| ReplicaSet controller | Maintains Pod count matching the ReplicaSet | Load-balancing HTTP traffic to Pods |
| `kube-scheduler` | Binds unassigned Pods to eligible Nodes | Starting containers inside Pods |
| `kubelet` | Watches Pods assigned to its Node, tells runtime to run them, and reports status | Deciding a Deployment's total replica count |
| CNI, CSI, network/storage components | Provide networking and volumes per cluster setup | Fixing application logic |
| EndpointSlice controller / Service components | Reflect Service backends into EndpointSlices and assist traffic routing | Creating more Pods just because a Service lacks backends |

**Key relationship:** Deployment controller manages **ReplicaSets**, ReplicaSet controller manages **Pods**; the scheduler and kubelet handle placing and running Pods. It is a chain of multiple control loops coordinating through the API—not a direct container-launch script triggered straight from `kubectl apply`.

In practice, many controllers run inside `kube-controller-manager`; extension controllers can also run separately as operators. Each component should only update fields/resources within its ownership scope. Many independent control loops rely on shared state published through the API.

## 5. `spec`, `status`, `generation`, and Convergence Criteria

### 5.1. `spec` expresses intent, `status` records observations

For resources supporting both sections:

- `spec` describes the configuration requested by users or higher-level controllers for the system to achieve.
- `status` is the report updated by the responsible component reflecting what has been observed. Many resources expose a **status subresource** so status writes stay separate from `spec` updates.
- `metadata` holds identity and management fields such as `name`, `namespace`, `uid`, `resourceVersion`, `generation`, `labels`, and `ownerReferences`.

When authoring manifests, you normally declare `spec` and necessary metadata; **do not assume manually setting `status.readyReplicas: 3` makes three Pods ready**. Readiness must come from actual system observations.

### 5.2. `metadata.generation` and `status.observedGeneration`

Suppose you change `spec.replicas` from 3 to 5. On many resources like Deployment, `metadata.generation` increments because desired configuration changed. The controller may not have processed the new generation yet; until it does, `status.observedGeneration` reflects an older number.

| Case | What you can infer |
|---|---|
| `observedGeneration < generation` | The controller has not yet confirmed observing the latest desired generation in its current status report |
| `observedGeneration = generation` | The controller has recorded the new generation; **does not prove** the workload is ready |
| `readyReplicas < spec.replicas` | Not enough Ready replicas according to the latest reported state |
| `observedGeneration` absent | Cannot use this comparison; rely on status fields/mechanisms specific to that resource type |

**Critical point:** matching generations does not mean the rollout is complete. The controller may have observed the new `spec` while Pods are still pulling images, awaiting scheduling, or failing readiness.

`metadata.resourceVersion` tracks storage concurrency and optimistic locking on API updates. It is **different** from `generation`; do not use it as a `spec`-change counter or compare values across different resources to infer global cluster ordering.

### 5.3. `conditions` describe meaningful status

Many resources record a list of conditions under `status.conditions`. For a Deployment, for example:

```yaml
status:
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
    - type: Progressing
      status: "True"
      reason: NewReplicaSetAvailable
```

This is an **illustrative snippet**, not a guaranteed state for every Deployment. `type`, `status`, `reason`, `message`, and transition timestamps help explain controller status. A Deployment can report `Progressing=True` during an update while still lacking the desired count of Ready Pods at that instant. After exceeding `progressDeadlineSeconds` without making required progress, `Progressing` may transition to `False` with reason `ProgressDeadlineExceeded`.

Do not assume every resource type shares the same conditions, measurement rules, or meaning of `Available`. For instance, Pods have conditions like `Ready`; Deployments have `Progressing` and `Available`.

### 5.4. When can a workload be considered converged?

For a simple Deployment example, inspect a combination of signals:

1. The controller has observed the latest configuration (if the object supports `observedGeneration`).
2. The rollout succeeds according to `kubectl rollout status`.
3. `updatedReplicas`, `readyReplicas`, and `availableReplicas` align with desired replicas and strategy.
4. Pods show no unresolved error events; the Service has ready endpoints if the workload serves network traffic.
5. The application passes functional checks and meets required operational metrics.

Criteria 1–4 indicate Kubernetes convergence; criterion 5 confirms actual service quality. **No single field in `status` proves everything works properly.**

## 6. End-to-End Example: A Deployment Needing Three Pods

Suppose Deployment `web` declares `replicas: 3`, with Pod label `app: web` and a readiness probe on port 80.

### 6.1. When no Pods exist yet

Deployment controller creates/adjusts a ReplicaSet with target 3. ReplicaSet controller creates Pods; scheduler picks Nodes; kubelet tells the runtime to start containers. Pods can transition from `Pending` to `Running` and then `Ready`. Health and startup conditions determine when a Pod becomes a servable endpoint, not mere container existence.

### 6.2. When a Pod is deleted

Suppose three Pods exist at T1. An operator deletes one Deployment Pod:

```text
Before:   Desired = 3   Observed = 3   Ready = 3
Deleted:  Desired = 3   Observed = 2   Ready = 2
Reconcile: ReplicaSet controller requests creating 1 new Pod
Waiting:  Desired = 3   Observed = 3   Ready = 2
Started:  Desired = 3   Observed = 3   Ready = 3
```

The numbers illustrate logical progression; actual reported timings vary because components update asynchronously. The replacement Pod may have a different name, IP, and Node. **That is why applications should connect through a Service rather than relying on static Pod IPs.**

If you delete a **standalone Pod** not managed by a Pod-maintaining controller, Kubernetes has no directive to recreate a replica. Recovery behavior depends on the controller type and declared intent.

### 6.3. When scaling from three to five replicas

If an administrator runs:

```bash
kubectl scale deployment/web --replicas=5
```

the command updates **`spec.replicas` on the Deployment** via the API. Desired state is now 5. The ReplicaSet controller will attempt to create two more Pods (via the Deployment-managed ReplicaSet) without waiting for the admin to choose hosts for each container.

If no Nodes have sufficient resources for the two new Pods, both may remain `Pending`. Kubernetes accepted the goal, yet **cannot fulfill it** because scheduling has no valid solution.

### 6.4. When updating the image

With a Deployment, updating the Pod template (such as the image) typically causes the Deployment controller to create a ReplicaSet for the new revision and roll out according to the declared strategy.

```mermaid
flowchart TD
    D["Deployment web: version B, replicas 3"] --> Old["Old ReplicaSet: version A"]
    D --> New["New ReplicaSet: version B"]
    Old --> OP["Version A Pods still serving"]
    New --> NP["Version B Pods creating/starting"]
    NP --> R{"Readiness passed?"}
    R -->|Yes| AV["Version B Pods can receive traffic"]
    R -->|No| WAIT["Not Ready; controller keeps watching"]
    AV --> Down["Scale down old replicas per rollout strategy"]
```

If the image cannot be pulled, new Pods cannot become Ready. The controller can keep watching and record a progress failure condition while old replicas remain running depending on `maxUnavailable`, `maxSurge`, and cluster state. **Kubernetes cannot conjure a valid image, fix application bugs, or roll back by default simply because a rollout stalls.** Fixing the image or triggering a rollback requires an operator or explicitly configured automation.

### 6.5. When HPA gets involved

Horizontal Pod Autoscaler (HPA) is another controller that adjusts the replica count of a target object based on metrics. When HPA is active, `spec.replicas` may be updated by HPA via the `scale` subresource.

If you manually `kubectl scale` a Deployment while HPA governs the same workload, HPA may overwrite the replica count on its next evaluation cycle. This is not the ReplicaSet “ignoring commands”: **two sources are writing desired state at different layers**.

HPA **does not create additional Nodes**. If metrics indicate 10 Pods are needed but the cluster can only fit 6, the new Pods may stay `Pending`. Node autoscaling, if integrated, is a separate mechanism with its own rules and limits.

## 7. Multi-Layer Reconciliation and Sources of Truth

Kubernetes orchestration is the collaboration of multiple control loops:

```mermaid
flowchart TB
    Git["Git / release pipeline: expected manifests"] -->|CD/GitOps tool if deployed| APISpec["API: Deployment spec"]
    APISpec --> DC["Deployment controller"]
    DC --> RS["ReplicaSet spec/status"]
    RS --> RC["ReplicaSet controller"]
    RC --> Pods["Pod objects"]
    Pods --> SCH["Scheduler / kubelet / runtime"]
    SCH --> Actual["Actual containers and readiness"]
    Actual -. "Report status" .-> Pods
    Pods -. "Observe Pods" .-> RC
    RS -. "Observe ReplicaSet" .-> DC
```

**An object can be the desired state for one loop while being the observed output of another.** For example, a ReplicaSet is created by the Deployment controller; to the ReplicaSet controller, `ReplicaSet.spec.replicas` is the target to enforce via Pods.

### 7.1. Current API state vs. external declarative configs

In plain Kubernetes, controllers act on the object configuration **currently accepted by the API server**. A YAML file sitting in your local folder does not change the cluster until an actor applies it.

Suppose Git stores `replicas: 3`, yet an operator runs `kubectl scale ... --replicas=5`:

- The API holds `spec.replicas=5`; Deployment/ReplicaSet work to reach 5.
- The mismatch between Git (3) and the API (5) is **configuration drift between the external declarative source and live cluster state**.
- Only when a GitOps tool or an apply workflow managing that field runs can the API be converged back to 3. Reapplying manifests and the final outcome depend on field management, permissions, and update conflicts.

Never assume Kubernetes automatically reads Git files or favors an old YAML file over a more recent API write.

### 7.2. When two controllers fight over one field

If two systems repeatedly write conflicting values to the same field, they can trigger a back-and-forth update loop (*controller fight*). For example, automation A asks for 3 replicas while automation B enforces 5 replicas. This is an ownership and control-design flaw, not a random scheduler bug.

Reduce conflicts by:

1. Defining which source owns each group of fields/configurations.
2. Letting HPA manage replicas per policy when HPA is active; avoid other automations overwriting replica counts.
3. Inspecting `managedFields`, events, and change history when configurations appear to “change by themselves.”
4. Granting least-privilege RBAC to limit out-of-band updates.

### 7.3. Operators are controllers too

An **Operator** commonly extends Kubernetes with CustomResourceDefinitions (CRDs) and a custom controller—for example, to manage a database system. Users declare a custom resource like `DatabaseCluster`, and the operator watches it, creating StatefulSets, Services, PVCs, or calling other APIs to fulfill intent.

However, an operator can only do what it was designed to do, granted permissions for, and supported by the underlying infrastructure. Never infer that “having an operator” guarantees data consistency or recovery from every failure.

## 8. Why Desired State Is Not Always Reached Immediately

Kubernetes is an **asynchronous** system and typically achieves **eventual consistency** when conditions permit. Factors causing delays or blockers include:

- **Observation lag:** events/watches, caches, API calls, and status reports take time.
- **Resource limits:** no Node has enough CPU/RAM requests, quotas exhausted, Pod IPs exhausted, volumes unattached, or no Node satisfies topology constraints.
- **Infrastructure failures:** Node `NotReady`, unreachable registry, CNI/CSI plugin errors, API server unavailability.
- **Application errors:** bad image, crashing processes, invalid config, failing probes.
- **Policies and permissions:** RBAC denies actions, admission policies reject Pods, image policies block images.
- **Conflicting controllers:** multiple sources writing incompatible desired states.
- **External dependencies:** databases, DNS, network services, or storage backends failing to respond.

### “Convergence” depends on conditions, not a time promise

Some Pods stay `Pending` for hours if resources are lacking; a Deployment can report `ProgressDeadlineExceeded` if configured progress is not achieved. Kubernetes keeps trying to reconcile within its capabilities, but **never guarantees** every target will succeed. Operators must recognize when human intervention is needed.

### Retry behavior and `CrashLoopBackOff`

Failing containers can be restarted by kubelet per the Pod's `restartPolicy` and an exponential backoff algorithm. `CrashLoopBackOff` reflects an observed restart delay/reason; it does not mean the Deployment controller creates a brand-new Pod on every process crash. The same Pod can undergo many container restarts.

Distinguish:

- **Pod deleted / no longer exists:** the Pod-managing controller can create another Pod.
- **Container inside Pod crashes:** kubelet can restart the container according to policy.
- **Node stops responding:** node health detection, taints/eviction, and controllers may coordinate replacement Pods depending on state and configured timeouts.

## 9. Hands-On: Observing a Real Reconciliation Loop

The following lab runs on a test cluster. All resources reside in Namespace `reconcile-lab`; execute only in an environment where you are permitted to create and delete resources.

### 9.1. Prerequisites and context check

You need `kubectl` configured, a cluster with Nodes holding enough resources, permissions to create Namespaces/Deployments/Services, and ability to pull NGINX images from a registry.

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

Verify the context is not a production cluster or a restricted shared cluster before proceeding.

### 9.2. Create `reconcile-demo.yaml`

Save the exact contents below:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: reconcile-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: reconcile-lab
  labels:
    app: web
spec:
  replicas: 3
  progressDeadlineSeconds: 120
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: reconcile-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Purpose breakdown:

| Configuration | Role in reconciliation |
|---|---|
| `Deployment.spec.replicas: 3` | Sets the target number of Pods to maintain |
| `selector.matchLabels` | Identifies the Pod set managed by Deployment/ReplicaSet, paired with template labels |
| `template.spec.containers` | Sets target container configuration for new Pods |
| `readinessProbe` | Signals when a Pod is ready to receive Service traffic |
| `requests` | Gives the scheduler information to pick an appropriate Node |
| `strategy.rollingUpdate` | Governs reconciliation behavior when a new Pod template version arrives |
| `Service.spec.selector` | Identifies which Pods are backend candidates for the Service |

This app serves the default NGINX page without persisting business state. The image/tag is for lab use only; production requires maintained images, source verification, and considering digest pinning. `maxUnavailable: 0` supports a controlled update strategy without guaranteeing zero service errors.

### 9.3. Submit desired state and observe progress

```bash
# Validate client-side syntax and object rendering before persisting
kubectl apply --dry-run=client -f reconcile-demo.yaml

# Create objects
kubectl apply -f reconcile-demo.yaml

# Observe Deployment, ReplicaSet, Pod, and Service
kubectl -n reconcile-lab get deployments,replicasets,pods,services -o wide

# Watch rollout with a timeout
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s

# Inspect Deployment status reported by Kubernetes
kubectl -n reconcile-lab get deployment web -o yaml
```

Namespace `reconcile-lab` does not exist prior to the initial apply. Hence the example uses `--dry-run=client` to validate beforehand; `--dry-run=server` on the combined manifest could be rejected for resources scoped to an uncreated Namespace. Once the Namespace exists, you can use server-side dry-run to test additional API/admission constraints before subsequent updates.

In the `get deployment web -o yaml` output, look for:

- `spec.replicas`: what you requested.
- `metadata.generation`: current configuration generation.
- `status.observedGeneration`: generation acknowledged by the controller.
- `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas`: different progress counters.
- `status.conditions`: what the controller reports about availability and progression.

**Expected outcome when successful:** three `Ready` Pods, Deployment rollout completes, and Service has matching backends. If stuck in `Pending` or `ImagePullBackOff`, note the exact reason before modifying the manifest.

You can also view concise status:

```bash
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web -o wide
kubectl -n reconcile-lab get endpointslices \
  -l kubernetes.io/service-name=web
```

### 9.4. Observe the reaction when a Pod disappears

Fetch a real Pod name from the output:

```bash
kubectl -n reconcile-lab get pods -l app=web
```

In a first terminal, watch:

```bash
kubectl -n reconcile-lab get pods -l app=web -w
```

In a second terminal, delete **one lab Pod**:

```bash
kubectl -n reconcile-lab delete pod <ten-pod-trong-lab>
```

Replace `<ten-pod-trong-lab>` with the name retrieved earlier; do not copy angle brackets literally. You will see the old Pod disappear/`Terminating` and a new Pod created. Wait for the new Pod to become Ready to observe replica count returning to target.

Explaining the result:

1. You altered **observed state** by deleting a Pod, while **`spec.replicas` remained 3**.
2. ReplicaSet controller detected a missing Pod under its management.
3. It requested the API to create a replacement Pod.
4. Scheduler/kubelet handled Node binding, container creation, and readiness reporting.
5. Deployment status gradually reflected the observed replica count.

This is a concrete demonstration of reconciliation. Deleting a Pod in the lab is for observing the mechanism; do not repeatedly delete Pods to mask underlying application errors.

### 9.5. Change desired state and watch controller reaction

```bash
# Change target from 3 to 5
kubectl -n reconcile-lab scale deployment/web --replicas=5
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s

# Return target to 3
kubectl -n reconcile-lab scale deployment/web --replicas=3
kubectl -n reconcile-lab get deployment web
kubectl -n reconcile-lab get pods -l app=web
```

Compare `metadata.generation`, `status.observedGeneration`, and replica counts before and after. Unlike deleting a Pod, `scale` **changes the desired value**; therefore the controller proactively adds or removes replicas instead of preserving the prior count.

If Nodes lack CPU/RAM, requesting 5 replicas can still be accepted by the API, yet never reach 5 `Ready` Pods. That is the cue to move to troubleshooting rather than continuing to bump replicas.

### 9.6. Try a non-converging rollout (optional)

Run only in the lab after completing the steps above. Intentionally specify a non-existent image tag:

```bash
kubectl -n reconcile-lab set image deployment/web nginx=nginx:tag-khong-ton-tai
kubectl -n reconcile-lab get pods -l app=web
kubectl -n reconcile-lab describe deployment web
kubectl -n reconcile-lab rollout status deployment/web --timeout=60s
```

You will see the new Pod fail to pull the image and rollout status fail after the timeout. The controller may keep retrying, yet it cannot turn a bad tag into a valid image. Depending on strategy, old Pods may continue running to serve traffic.

Restore the previous revision:

```bash
kubectl -n reconcile-lab rollout undo deployment/web
kubectl -n reconcile-lab rollout status deployment/web --timeout=180s
kubectl -n reconcile-lab get pods -l app=web
```

**Rollback reverts the deployed Pod template**, not application data, schema changes, or external side effects. Real systems require compatibility verification and dedicated rollback plans.

### 9.7. Cleanup

Delete only when you are certain Namespace `reconcile-lab` was created solely for this lesson and holds no resources belonging to others:

```bash
kubectl config current-context
kubectl -n reconcile-lab get all
kubectl delete namespace reconcile-lab
```

Deleting a Namespace removes all resources within it per the Kubernetes deletion lifecycle. Never run this on a shared Namespace.

## 10. Diagnosing When a Reconciliation Loop Fails to Reach Target

To find the root cause, ask sequentially: **what is desired state → which controller owns it → has the controller observed the new version → has it created intermediate objects → which execution step failed?**

### 10.1. Layer-by-layer inspection workflow

```bash
# Deployment target and progress
kubectl -n reconcile-lab get deployment web -o yaml
kubectl -n reconcile-lab describe deployment web
kubectl -n reconcile-lab rollout status deployment/web --timeout=60s

# Which ReplicaSet was created, what is actual Pod status?
kubectl -n reconcile-lab get replicasets,pods -o wide

# Inspect events for scheduling, image, probe, and volume issues
kubectl -n reconcile-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n reconcile-lab describe pod <ten-pod-trong-lab>

# Read logs when container has started at least once
kubectl -n reconcile-lab logs <ten-pod-trong-lab> -c nginx --tail=100
kubectl -n reconcile-lab logs <ten-pod-trong-lab> -c nginx --previous --tail=100

# Inspect endpoints seen by the Service
kubectl -n reconcile-lab get service web
kubectl -n reconcile-lab get endpointslices \
  -l kubernetes.io/service-name=web
```

`--previous` only reads logs if a previous container run existed. If the container never started, rely on image pull/scheduling events; an error like “previous terminated container not found” does not mean the API is broken.

### 10.2. Mapping symptoms to the relevant control loop

| Symptom | Component/layer to inspect first | Potential root causes and actions |
|---|---|---|
| `spec.replicas=5` but only 3 Pods exist | Deployment/ReplicaSet, Events | Pods not yet created, quota/admission rejection, controller error, or pending update |
| 5 Pods exist but 2 Pods `Pending` | Scheduler, Node, PVC, Events | Insufficient resources, taints/tolerations, unmet affinity, unprovisioned volume |
| Pod `ImagePullBackOff` | kubelet/runtime, registry | Bad tag, pull credentials, registry network access; fix image/credentials |
| Pod `CrashLoopBackOff` | kubelet, container/app | Process exited, bad config, OOM, overly strict liveness; inspect logs and restart count |
| Pod `Running` yet `Ready=False` | Readiness, app connectivity | HTTP probe failing or app unready; check port and endpoint |
| Deployment not finishing rollout | Deployment conditions, new ReplicaSet, Events | New template Pods not Ready, insufficient resources, or policy block |
| Service has no ready endpoints | Service selector, Pod labels, readiness, EndpointSlice | Label mismatch, unready Pods, or missing workload |
| Replicas fluctuate unexpectedly | HPA, GitOps, field ownership, automation | Multiple actors modifying `spec.replicas` |
| Controller observed new generation but Pods aren't Ready | Pod, Node, runtime, application | Request accepted, execution failing; do not confuse “observed” with “succeeded” |

### 10.3. Common false inferences to avoid

**False:** “`kubectl apply` succeeded, so the Deployment has enough running Pods.”  
**True:** The API accepted the change; inspect rollout, Pod status, and readiness to confirm the outcome.

**False:** “`status.observedGeneration = metadata.generation` means the app is stable.”  
**True:** The controller observed the new generation; the application may still be unready or failing.

**False:** “A Pod's container restarted, so the ReplicaSet must create a new Pod.”  
**True:** kubelet can restart containers inside the same Pod; ReplicaSet primarily maintains the number of owned Pods.

**False:** “Having HPA in the cluster automatically solves resource shortages.”  
**True:** HPA increases desired replicas; the scheduler and Node capacity determine whether Pods can run.

**False:** “Kubernetes automatically rolls back if an image update fails.”  
**True:** rollouts can pause/stall progress and set conditions; rollback occurs only when an operator or configured automation triggers it.

**False:** “A `Running` Pod guarantees the Service can forward requests to it.”  
**True:** you must verify readiness, selectors, endpoints, network policies, application ports, and Service routing.

## 11. Connecting to Safe Cluster Operations

Understanding reconciliation distinguishes **what to declare** from **what to verify**. For real workloads:

1. **Declare clear targets:** store versioned manifests, set sensible CPU/memory requests, use startup/readiness/liveness probes matching app behavior, and define rollout strategies.
2. **Establish ownership:** avoid letting GitOps, HPA, and manual scripts overwrite the same field without clear conventions.
3. **Monitor both spec and status:** watch `generation`, desired/Ready/Available replicas, conditions, events, logs, and business metrics.
4. **Limit blast radius:** operate inside appropriate Namespaces, verify context, configure least-privilege RBAC, and apply quotas/policies where needed.
5. **Treat storage and networking as convergence prerequisites:** Pods needing PVCs, CNI, DNS, endpoints, or external backends can fail readiness even when Deployment/ReplicaSet work fine.
6. **Define rollout success criteria:** an Available Deployment does not replace business API verification, latency, error rates, schema compatibility, and read/write integrity.
7. **Plan for non-self-healing failures:** exhausted Nodes, registry outages, inconsistent databases, or data loss require alerts, runbooks, backups, and dedicated recovery plans.
8. **Design real availability:** multiple replicas, topology spread, PodDisruptionBudgets, graceful shutdown, and proper monitoring help, though they never eliminate disruptions entirely.

Controllers enforce the target you specify. If your target is wrong (such as setting `replicas: 0` on a live API), controllers will diligently execute “converge to 0”—which is why configuration review and change control matter.

## 12. Reasoning and Self-Check Exercises

### Exercise 1 — Distinguish what is desired from what exists

A Deployment reports:

```text
spec.replicas              = 4
status.replicas            = 4
status.updatedReplicas     = 4
status.readyReplicas       = 2
metadata.generation        = 9
status.observedGeneration  = 9
```

Answer:

- Has the controller observed the latest generation?
- Are four replicas Ready yet?
- Can you conclude from these fields alone that the Service handles full traffic?
- Which three commands would you run next to investigate?

**Suggested solution:** Generation matches, yet readiness is only 2/4. Inspect Pods, readiness probes, events/logs, endpoints, and app metrics; the status fields alone are insufficient to confirm Service capacity.

### Exercise 2 — What will Kubernetes “fix”?

Given a Deployment managing 3 Pods, evaluate whether Kubernetes can automatically bring replicas back to 3 or requires human intervention:

| Event | Evidence-based prediction |
|---|---|
| You delete a running Pod | ReplicaSet controller can create a replacement Pod if cluster conditions allow |
| You edit Deployment `spec.replicas` to 2 | The new target is 2; the controller will scale down to 2 |
| All Pods use a nonexistent image tag | The controller keeps trying to execute but cannot fix an invalid tag |
| Scheduler finds no Node with enough resources | Pods may stay `Pending` until resource conditions change |
| App returns HTTP 500 while readiness probe only checks `/healthz` returning 200 | Kubernetes marks Pods Ready; proper business checks/signals are required |
| HPA is configured to scale replicas based on a metric | HPA can update desired replicas; running new Pods still depends on scheduler/Node |

### Exercise 3 — Diagnose a “stalled” control loop

Sketch the chain:

```text
Deployment.spec
    -> ReplicaSet.spec
    -> Pod created
    -> Pod assigned a Node by scheduler
    -> Container running
    -> Pod Ready
    -> Service has ready endpoints
```

At each arrow, note **one piece of evidence** you can gather with `kubectl get`, `describe`, `logs`, or `get events`. The goal is to find the first broken link rather than deleting and recreating everything blindly.

### Review questions

1. Why does Kubernetes need continuous control loops rather than a single synchronous deploy command?
2. Which object provides the ReplicaSet controller's desired state when a Deployment manages it?
3. What is the difference between `metadata.generation` and `status.observedGeneration`?
4. Why does a Deployment with `replicas = 3` lacking enough Ready Pods not necessarily indicate a broken controller?
5. When a Pod is deleted versus when a container inside a Pod crashes, which component typically handles recovery?
6. How do HPA, the scheduler, and a Node autoscaler (if installed) solve three distinct problems?
7. Why does Git storing `replicas: 3` while the API holds `replicas: 5` not automatically revert to 3 in plain Kubernetes?
8. When must you troubleshoot application/data failures even when every Kubernetes controller is working as designed?

## 13. Core Takeaways

**Desired state** is the target persisted in Kubernetes objects, typically under `spec`. **Observed state** is partially reflected through `status`, Pods, events, probes, and other signals. A **control loop** detects drift, takes appropriate action, and re-evaluates. **Reconciliation** is that repeated process across multiple controllers and execution components to converge the cluster toward declared state.

Remember three operational rules:

- **API acceptance does not mean the workload is running properly.** Check rollout, readiness, endpoints, and application functionality.
- **Controllers cannot resolve impossible conditions on their own.** Resource exhaustion, bad images, blocking policies, network/storage failures, or business bugs still require investigating and fixing root causes.
- **Accurate declarations and continuous verification are an inseparable pair.** When you understand which controller owns each layer, you can deploy, update, monitor, autoscale, and troubleshoot Kubernetes systematically and safely.
