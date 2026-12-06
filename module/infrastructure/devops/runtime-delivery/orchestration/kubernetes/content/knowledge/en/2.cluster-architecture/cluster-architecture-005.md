# kubelet and Maintaining Containers on Each Node

## Lesson Objectives

In a Kubernetes cluster, the control plane accepts deployment requests and the scheduler chooses where to place Pods, but the **kubelet on each Node** is the component that watches assigned Pods and coordinates with the container runtime to run workloads. Understanding kubelet explains why containers restart, why a Pod stays `Running` even when the app is not ready, why a Node turns `NotReady`, or why a Pod fails to start due to image, volume, or resource issues.

After this lesson, you can:

- Describe kubelet's position in cluster architecture and distinguish kubelet from the scheduler, controllers, container runtime, and kube-proxy.
- Explain how kubelet receives a PodSpec, runs the Pod sync loop, requests Pod sandbox/container creation via CRI, monitors execution, and reports status back to the Kubernetes API.
- Distinguish **container restarts within the same Pod** from **creating a new Pod via a controller**, as well as understand self-healing boundaries when a Node loses connectivity.
- Read `restartPolicy`, `containerStatuses`, `restartCount`, probes, and Pod phases and conditions related to Pod health.
- Explain the impact of CPU/memory requests and limits, image errors, volumes, CNI/CSI, resource pressure, and container termination.
- Practice observing kubelet maintaining containers and using `kubectl` to diagnose from Pod to Node under desired-state principles.

**Scope:** This lesson belongs to the *Cluster Architecture* chapter of the Kubernetes module, connecting with Pod, Deployment, Service operations, networking, storage, scheduling, RBAC, and autoscaling. It focuses on kubelet and Node-level interactions; other controllers are introduced to clarify responsibility boundaries. The hands-on section uses an authorized lab cluster and does not require modifying real kubelet configuration.

## 1. What is kubelet and where does it run?

**Kubelet** is a Kubernetes agent running on each managed Node, responsible for ensuring that containers belonging to **Pods assigned to that Node** are set up and operating according to the PodSpec, within the machine's capabilities. Kubelet communicates with the Kubernetes API, container runtime, and networking/storage components; it also reports Pod and Node status to the control plane.

A Node typically contains the following components:

```mermaid
flowchart TB
    API["kube-apiserver<br/>Stores PodSpec, receives status"] <-->|"Watch Pods, update Pod/Node status"| K["kubelet on Worker Node"]
    K -->|"CRI"| R["Container runtime<br/>containerd / CRI-O"]
    R --> P["Pod sandbox and containers"]
    R -.-> N["CNI plugin<br/>Configure Pod networking"]
    K --> V["Volume manager / CSI<br/>Attach and mount volumes"]
    K --> Probe["Probe manager<br/>Readiness, liveness, startup"]
    K --> NM["Node monitoring<br/>Resources, conditions, pressure"]
    Probe -.-> P
    V -.-> P
    NM -.-> K
```

The diagram shows **conceptual relationships**. Specific runtimes, CNIs, or CSIs may organize processes differently depending on the Kubernetes distribution; for instance, CNI invocation often goes through the container runtime or corresponding network component. Kubelet does not directly execute every kernel-level operation.

| Component | What does it decide/execute? | What not to confuse it with |
|---|---|---|
| **kube-apiserver** | API gateway storing/reading objects and receiving status updates | Not the agent launching containers on a Node |
| **kube-scheduler** | Picks a Node for unassigned Pods based on resources and constraints | Does not run containers itself or fix image errors |
| **Deployment/ReplicaSet controller** | Maintains replica counts, Pod templates, and rollouts at the workload level | Does not directly restart processes inside containers |
| **kubelet** | Executes and monitors Pods assigned to its Node; runs the local sync loop | Does not decide Deployment replica counts or which Node gets a Pod |
| **Container runtime** | Pulls images and creates/stops containers and Pod sandboxes via the CRI interface | Does not directly manage Deployment desired state |
| **CNI / CSI** | Provides Pod networking and storage per cluster capabilities | Does not replace scheduling mechanisms or controllers |
| **kube-proxy / Service dataplane implementation** | Participates in Service traffic forwarding, depending on network solution | Does not check liveness to restart containers |

A rule of thumb to remember: **the scheduler chooses where a Pod runs; kubelet operates the Pod on the chosen Node; controllers decide how many Pods are needed; the runtime creates and manages containers on request.**

## 2. From Deployment to container: where does kubelet take over?

Suppose you apply a Deployment:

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
          image: example.invalid/orders-api:2.0
```

This snippet illustrates structure; **the image does not exist to run for real**. In a healthy cluster, the general flow is:

1. `kubectl` submits the Deployment to the Kubernetes API.
2. The Deployment controller creates/adjusts a ReplicaSet; the ReplicaSet controller creates Pod objects from the template.
3. The scheduler examines unassigned Pods and picks an eligible Node based on `requests` and other constraints. The assignment is persisted via the API, shown in `Pod.spec.nodeName`.
4. **Kubelet on the chosen Node** detects that the Pod belongs to it by watching the API and queues the Pod into its sync workflow.
5. Kubelet coordinates volume preparation and instructs the container runtime to set up the execution environment, including the Pod sandbox, images, containers, and networking per configuration.
6. Kubelet monitors processes, executes declared probes, manages restarts when needed, and updates Pod status back to the API.
7. Controllers and related components read the updated status; Services can use ready endpoints to distribute traffic.

```mermaid
sequenceDiagram
    participant U as kubectl / CD system
    participant A as kube-apiserver
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler
    participant K as kubelet on Node
    participant R as Container runtime
    U->>A: Write Deployment spec
    A-->>C: Deployment / Pod events
    C->>A: Create ReplicaSet and Pods
    A-->>S: Unassigned Pod
    S->>A: Bind Pod to Node
    A-->>K: Assigned PodSpec
    K->>R: Create Pod sandbox, containers via CRI
    R-->>K: Container running / status
    K->>A: Pod status, readiness, events
    A-->>C: New observed state
```

This flow is **asynchronous**; actions can be delayed, retried, or fail. A successful `kubectl apply` proves the API accepted the change, not that kubelet has created and started the containers.

### `spec.nodeName` is not kubelet's decision

When a Pod has `spec.nodeName: worker-2`, `worker-2`'s kubelet is responsible for handling that Pod. Kubelet does not move a Pod to another machine on its own if the Node becomes overloaded, loses network connectivity, or suffers disk failure. Getting a replacement Pod onto another Node generally requires cluster-level control loops and a new Pod being scheduled.

Therefore, when a Pod is `Pending`, distinguish:

- **No `spec.nodeName` yet:** usually investigate scheduling, resources, or Pod constraints.
- **`spec.nodeName` already set, but not running:** inspect kubelet/Node, image pulling, runtime, CNI, CSI, volumes, secrets, or Pod configuration.

This is a very useful diagnostic split: **stuck before kubelet receives the Pod** vs. **stuck while kubelet executes the Pod**.

## 3. kubelet's Pod sync loop

Kubelet does not run just once when a Pod appears. It continuously watches assigned Pods, runtime state, and relevant changes, then reconciles and performs needed actions. Local synchronization (*Pod sync/reconciliation*) can be illustrated as:

```mermaid
flowchart TD
    W["PodSpec / API changes<br/>and runtime state info"] --> L["kubelet processes Pod needing sync"]
    L --> V{"Volumes, images,<br/>sandbox, and prerequisites ready?"}
    V -->|No| Setup["Prepare volumes / images / sandbox<br/>in appropriate order"]
    Setup --> B["Sync containers<br/>via CRI"]
    V -->|Yes| B
    B --> C{"Need to create, restart,<br/>or terminate container?"}
    C -->|Yes| Act["Instruct runtime to act<br/>per PodSpec / restartPolicy"]
    C -->|No| Check["Check probes, status"]
    Act --> Check
    Check --> Report["Report Pod status and events<br/>to API as needed"]
    Report --> Retry["Continue watching, handling events,<br/>or resyncing"]
    Retry --> L
```

This is a learning model, **not the exact source code or internal order of every kubelet version**. Kubelet uses multiple internal managers and event-notification mechanisms to sync Pods; there is no single monolithic loop forced to execute every step strictly sequentially as shown.

### 3.1. What does "maintaining containers" include?

For an assigned Pod, kubelet attempts to carry out the relevant requirements:

1. Verify the Pod still belongs to the Node and whether it needs to be created, run, or stopped per PodSpec.
2. Prepare required directories, resources, and volumes.
3. Coordinate with the runtime to set up the Pod sandbox and corresponding networking.
4. Pull images if absent or per `imagePullPolicy`, then create containers with the specified command, environment variables, mounts, ports, and security context.
5. Start init containers before application containers according to their rules; manage sidecar/support containers if configured.
6. Monitor container state and perform restarts per `restartPolicy` when applicable.
7. Execute startup/readiness/liveness probes and update related status.
8. When the Pod needs to terminate, orchestrate stopping containers, unmounting resources, and reporting status as Node state permits.

Kubelet manages containers of **Pods it is responsible for**, and does not automatically adopt arbitrary containers launched directly by an operator using the container runtime on the host.

### 3.2. "Matching the PodSpec" differs from "healthy application behavior"

Kubelet can verify that a container is running and its liveness probe passes, yet cannot tell on its own whether order transactions are being saved properly in a database. If a probe simply returns HTTP 200 while order processing fails, the Pod may still be reported Ready.

For a system to react well, the application must have:

- Probes that genuinely reflect startup, liveness, and readiness to serve.
- Meaningful logs, metrics, and tracing to investigate business-logic failures.
- Safe signal handling, connection draining, and data recovery on shutdown.

Kubelet provides execution mechanisms and signals at the Node/Pod layer; business correctness remains the responsibility of the application and system architecture.

## 4. kubelet communicates with the container runtime via CRI

Kubernetes uses the **Container Runtime Interface (CRI)** so kubelet works with compatible runtimes such as containerd or CRI-O. CRI lets kubelet invoke operations such as creating/stopping Pod sandboxes, pulling images, creating/starting/stopping containers, and querying status and container lists.

### 4.1. What is a Pod sandbox?

Before creating application containers, the runtime typically prepares a **Pod sandbox**: an environment used to bind Pod-level shared resources, especially the network namespace. Some runtimes use a lightweight infrastructure container often called the *pause container* to hold the Pod's network namespace. Application containers in the same Pod can share the Pod IP address and communicate over `localhost`; they have separate filesystems except where volumes are mounted into multiple containers.

A Pod with two containers, web and sidecar:

```mermaid
flowchart TB
    P["Pod: IP 10.244.x.y<br/>Shared network namespace"] --> C1["Container web<br/>port 8080"]
    P --> C2["Container sidecar<br/>port 9090"]
    P --> Vol["Shared declared volume"]
    C1 -. "localhost:9090" .-> C2
    C1 --> Vol
    C2 --> Vol
```

This also explains why **two containers in the same Pod cannot bind the same TCP port on the same IP address**, unless configured with distinct addresses/settings to avoid conflict.

### 4.2. Networking and storage involving kubelet

Kubelet does not handle the entire network stack itself. Setting up Pod networking typically involves the runtime and a CNI-compliant plugin or equivalent network integration. When CNI fails, a Pod can fail to create its sandbox even if the image and spec are completely valid.

For storage, kubelet coordinates Node-level volume managers. Depending on the volume type and CSI driver, steps may include attach at the control layer and stage/publish/mount at the Node layer. An unbound PVC or unmountable volume can block containers from starting. **Kubelet cannot repair lost storage backends or provision volumes beyond the storage class/driver's capabilities.**

### 4.3. When does kubelet pull an image?

Kubelet asks the runtime to ensure required images are present. Behavior depends on `imagePullPolicy` and local image availability on the Node. For example:

| Policy | Meaning |
|---|---|
| `Always` | Kubelet asks the runtime to check/pull the image via appropriate registry/cache mechanisms before running; existing layers may be reused |
| `IfNotPresent` | Use the local image if already present; otherwise pull |
| `Never` | Use only images already present on the Node; do not pull from a registry |

Using the `:latest` image tag typically defaults `imagePullPolicy` to `Always` at object creation; defaulted fields can be resolved when the object is created and do not necessarily update automatically if an image tag is changed later. For reproducible deployments, use explicit version tags and consider digest pinning.

If an image does not exist, registry credentials are wrong, or network connectivity to the registry fails, the Pod can report `ErrImagePull` or `ImagePullBackOff`. Kubelet may retry, but it cannot "fix" an invalid image name.

## 5. Pod phase, container states, and waiting reasons

Reading status accurately is an essential skill when diagnosing kubelet issues.

### 5.1. Pod phase is not application health

The main phases in `Pod.status.phase`:

| Pod phase | Practical interpretation |
|---|---|
| `Pending` | The Pod has been accepted by Kubernetes, but one or more containers are not yet ready to run; may be scheduling, preparing volumes, or pulling images |
| `Running` | The Pod has been bound to a Node, all containers have been created, and at least one container is running or in the process of starting/restarting |
| `Succeeded` | All containers in the Pod have terminated successfully and will not be restarted |
| `Failed` | All containers have terminated and at least one terminated in failure, or the Pod failed per applicable conditions |
| `Unknown` | Pod state cannot be determined, usually due to communication failure with the Node |

**`CrashLoopBackOff` is not a Pod phase.** It is a value often shown by `kubectl get pods` in the `STATUS` column, reflecting why a container is waiting to restart under backoff. Because the `STATUS` column displays a user-friendly summary, it does not necessarily match the exact value of `Pod.status.phase`.

### 5.2. Individual container states

A container is typically represented by one of three states:

- `Waiting`: not yet running, often accompanied by a reason like `ContainerCreating`, `ImagePullBackOff`, or `CrashLoopBackOff`.
- `Running`: the container process is currently executing.
- `Terminated`: the container has exited, typically including `exitCode`, `reason`, and start/finish timestamps.

When inspecting `kubectl get pod <pod> -o yaml`, fields inside `status.containerStatuses[]` help clarify:

```yaml
status:
  containerStatuses:
    - name: worker
      ready: false
      restartCount: 4
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 1
          reason: Error
```

This is an illustrative excerpt. `restartCount` counts recorded container restarts; `lastState` holds previous state details when available. Pay attention to `state.waiting.reason` and `lastState.terminated.exitCode` to distinguish image waiting, container waiting, and process exit errors.

### 5.3. A `Running` Pod can still be `READY 0/1`

`Running` indicates processes have been created, whereas **Ready** indicates the Pod has met the conditions to be considered ready. Kubelet and probes update `ContainersReady` and `Ready`. A Pod with a running container whose readiness probe fails will typically show `READY 0/1` and will be excluded from normal Service **ready** endpoints.

Do not judge actual health solely by the `STATUS` column. Inspect `READY`, restart counts, conditions, events, and the timing of state transitions.

## 6. Restarting containers: the role of restartPolicy

Every Pod has `spec.restartPolicy`. Three values exist:

| `restartPolicy` | Main behavior when an application container exits |
|---|---|
| `Always` | Kubelet attempts to restart when a container terminates, regardless of exit code 0 or non-zero |
| `OnFailure` | Kubelet attempts to restart when a container terminates unsuccessfully |
| `Never` | Does not automatically restart terminated containers |

If omitted, a Pod typically defaults to `Always`. Pods managed by a **Deployment** must use `restartPolicy: Always` for application containers under the Deployment model. Jobs commonly use `Never` or `OnFailure`, depending on the task-handling strategy.

Details for init containers and newer native sidecar containers differ in restart behavior; when using them, check their specific rules rather than generalizing from a simple table for application containers.

### 6.1. Restarts happen inside the same Pod

For example, a container starts, runs for 10 seconds, and exits with exit code 1 in a Pod with `restartPolicy: Always`:

```text
Pod UID = abcd...  (unchanged)
  container instance #1 -> exit 1
  kubelet sees termination -> waits per restart backoff
  container instance #2 -> exit 1
  kubelet sees termination -> waits longer
  container instance #3 -> ...

The Pod object remains the same Pod; the container instance/container ID changes.
```

Kubelet uses backoff to avoid tight restart loops; wait intervals increase across consecutive failures and reset according to kubelet conditions/implementation. Do not expect `restartCount` to increment instantaneously the moment a container crashes.

### 6.2. When is a new Pod created?

| Scenario | Primary actor | Typical outcome |
|---|---|---|
| Container process inside a Pod dies | kubelet + container runtime | Container restarted per `restartPolicy` **inside the same Pod** |
| Liveness probe fails past threshold | kubelet | Terminates and restarts the relevant container per probe/restart policy |
| Operator deletes a Deployment's Pod | ReplicaSet controller + scheduler + kubelet | New Pod created to maintain replica count, with a **new UID** |
| Deployment Pod template changes | Deployment controller + ReplicaSet + kubelet | New Pods rolled out according to strategy |
| Node stays disconnected for an extended period | Node lifecycle controllers, workload controllers, scheduler | Node may be marked unready and replacement Pods created per specific timing and conditions |
| Standalone Pod is deleted | No replica controller managing it | No replacement Pod automatically appears just because one existed before |

Kubelet **cannot live-migrate a container across Nodes**. In standard Kubernetes, multi-Node workload recovery comes from controllers creating replacement Pods, the scheduler picking a new Node, and kubelet on that Node starting the new Pod.

## 7. Health probes: when to mark Ready, when to restart?

Kubelet executes probes declared in the PodSpec and uses their results for container health tracking.

| Probe | Purpose | When failures exceed threshold |
|---|---|---|
| **Startup probe** | Gives slow-starting apps time before other probes are evaluated | Kubelet may restart the container per policy |
| **Liveness probe** | Detects a deadlocked container that needs a restart | Kubelet restarts the relevant container |
| **Readiness probe** | Determines whether the container should receive new traffic | Marks the container unready; **does not restart solely for readiness failure** |

If a startup probe is configured, kubelet delays readiness and liveness evaluation until the startup probe succeeds. Probes can use HTTP GET, TCP socket, exec commands, or gRPC, depending on version and support.

Example for an HTTP app listening on port 8080:

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /started
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

**This is an illustrative snippet:** the paths only work if the application actually exposes those endpoints. With `periodSeconds: 5` and `failureThreshold: 24`, the startup probe allows many startup attempts before failing; actual elapsed time also depends on timeouts and when probing starts.

### 7.1. Designing sensible probes

- **Liveness** should measure unrecoverable application deadlock. If a database dependency temporarily drops while the process remains healthy, liveness does not necessarily need to fail; mass restarts can worsen the outage.
- **Readiness** should reflect ability to handle new requests. It can return false while warming caches, connecting critical dependencies, or draining during shutdown.
- **Startup** prevents liveness from killing a container during valid slow startup.
- Choose `timeoutSeconds`, `periodSeconds`, and `failureThreshold` based on real behavior; overly aggressive probes cause unnecessary restarts/endpoint removal, while overly loose probes delay detection.
- Probes run from the Node (e.g., kubelet sending HTTP requests to the container), so **passing probes do not replace end-to-end checks through Service, Ingress, Gateway, or external networks**.

### 7.2. How does readiness affect a Service?

When a Pod is marked NotReady, Kubernetes typically updates EndpointSlice so that the endpoint is no longer considered ready for new traffic, and the Service dataplane applies that change. These steps happen asynchronously; existing connections and proxy/application behavior still require consideration.

Thus, well-configured readiness probes assist rolling updates and graceful shutdown, without guaranteeing **zero downtime** by themselves.

## 8. kubelet reports Node status and tracks resources

Beyond Pods, kubelet registers/updates Node information (depending on cluster configuration), reporting capacity, allocatable resources, conditions, and operational metadata. Kubelet also renews a **Node Lease** in the system namespace as a lightweight heartbeat; the Node controller in the control plane uses these signals to evaluate whether the Node remains responsive.

### 8.1. Information to read on a Node

```bash
kubectl get nodes -o wide
kubectl describe node <ten-node>
kubectl get node <ten-node> -o yaml
```

| Node status field | Question it helps answer |
|---|---|
| `Ready` condition | Is kubelet/Node reporting eligible to serve Pods per Kubernetes checks? |
| `MemoryPressure` | Is the Node experiencing memory pressure? |
| `DiskPressure` | Is the Node running low on disk space/inodes against thresholds? |
| `PIDPressure` | Is the Node approaching process count limits? |
| `NetworkUnavailable` (if applicable) | Is Node networking reported as unconfigured/not ready? |
| `Capacity` and `Allocatable` | Total Node resources vs. the portion Kubernetes can allocate to Pods |
| `Allocated resources` in `describe node` | Sum of requests/limits accounted for Pods on the Node |
| Events, taints | Are there warnings, errors, or conditions blocking Pod placement? |

**Capacity differs from Allocatable.** The scheduler considers allocatable resources and Pod requests, not raw physical RAM/CPU. Kubelet and OS daemons reserve resources for infrastructure processes; depending on configuration, Node allocatable can be lower than capacity.

### 8.2. How does kubelet enforce resource limits?

Kubernetes supports declaring:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
```

- `requests` help the **scheduler** determine whether a Pod fits on a Node. Kubelet/runtime configures corresponding resource settings per system capabilities.
- CPU limits can cause **CPU throttling** when exceeded, slowing the app down without killing the container.
- Memory limits can result in a container being **OOMKilled** if processes exceed allowed memory; depending on state and `restartPolicy`, kubelet may restart it.
- **Node-level** memory or disk shortages can trigger eviction according to kubelet thresholds and policies. Pod eviction differs from an individual container's OOM kill.

`100m` means 0.1 CPU; `64Mi` means 64 mebibytes. Never guess requests/limits arbitrarily: they affect scheduling, stability, and resilience under changing load.

### 8.3. Eviction under resource pressure

Kubelet can perform **node-pressure eviction** to protect a Node when resources cross shortage thresholds, ordering victims based on factors such as requests, actual usage, and Pod Priority. Selection is more nuanced than simply "the Pod using the most RAM is deleted first."

When a Deployment-managed Pod is evicted and replica count drops below desired, the controller can create a replacement Pod. However, if the cluster remains starved of resources, the new Pod may stay `Pending` or face eviction again. To diagnose:

```bash
kubectl describe node <ten-node>
kubectl get pods -A -o wide
kubectl describe pod <ten-pod> -n <namespace>
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Use `<...>` placeholders only in explanations; replace them with real Node, Pod, and namespace names when running commands. Do not delete Pods in production to "reclaim resources" before identifying the cause of pressure.

## 9. Failed Nodes and self-healing boundaries

Kubelet on a Node **only works while the Node and kubelet remain operational**. If a machine loses power or network connectivity completely, kubelet cannot send updated Pod status or recreate containers on another machine.

Typical progression:

1. The Node stops sending heartbeats/Leases or Node conditions update to unready.
2. Node lifecycle controllers in the control plane detect this and update status, potentially applying taints such as `node.kubernetes.io/not-ready` or `node.kubernetes.io/unreachable`.
3. Affected Pods may undergo toleration/eviction handling; timing depends on policies and Pod configuration, including default Kubernetes tolerations.
4. If a Pod is marked for replacement and managed by a controller, the controller creates a new Pod; the scheduler places it on an eligible Node; kubelet on that Node runs the container.
5. If capacity is lacking or volumes cannot move to the new Node, recovery can still remain blocked.

**There is no default live migration of Pods.** A replacement Pod usually gets a new UID, may receive a different IP, and data on the old container's ephemeral filesystem does not automatically carry over.

### 9.1. Does PodDisruptionBudget help here?

A PodDisruptionBudget (PDB) limits certain **voluntary disruptions** going through the Eviction API, such as draining a Node with PDB-aware tooling. PDB cannot prevent sudden involuntary failures like Node power loss or kernel panics. Nor can kubelet indefinitely delay restarting a dead process just to keep the application uninterrupted.

### 9.2. What else do stateful workloads need?

Databases and persistent services require considering PVCs, storage backends, cross-Node attach/mount capabilities, replication, backups, and consistency. A Pod may be recreated while data remains unavailable because the volume has not detached or the storage class does not support moving across nodes/zones. Kubernetes does not automatically turn a single-instance database into a fault-tolerant system.

## 10. Static Pods: when kubelet reads manifests on the Node

Besides Pods received via the Kubernetes API, kubelet can be configured to watch **static Pod manifests** directly on the Node (typically via a configuration setting like `staticPodPath`). Kubelet directly maintains these Pods from local files.

Static Pods are commonly used for certain control plane components in self-managed clusters. Kubelet can create a **mirror Pod** in the API for visibility, but editing or deleting the mirror Pod via the API does not replace managing the local manifest file.

| Regular Pod | Static Pod |
|---|---|
| PodSpec source normally lives in the Kubernetes API | PodSpec source is read by kubelet from configured local manifests |
| Scheduler can assign an unassigned Pod to a Node | Pod is tied to the Node whose kubelet reads the manifest |
| Can be managed by Deployment, DaemonSet, Job, StatefulSet… | Managed locally by kubelet; not directly managed by ReplicaSet/Deployment |
| Managed primarily via Kubernetes API | Requires proper management of local configuration/static manifests on the Node |

Static Pods are a useful exception illustrating how kubelet can run even when some API components are unavailable, but **they are not the default choice for deploying ordinary applications**. Never modify control plane manifests on a Node without an approved operational procedure.

## 11. Hands-on: observing kubelet maintain containers inside the same Pod

### 11.1. Environment and requirements

Use a **lab** cluster with permissions to create Namespaces/Pods/Deployments, Nodes with sufficient resources, and registry access for `busybox:1.36` and `nginx:1.28-alpine`. No SSH access to Nodes or changes to the kubelet service are required.

The experiment has two parts:

1. Create a **standalone Pod** whose container intentionally exits with an error to observe kubelet restarting it **within the same Pod**.
2. Create a **Deployment**, then delete one Pod to distinguish **controller creating a new Pod** from kubelet restarting a container.

All resources live in Namespace `kubelet-lab`. Check context before running:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

If the context points to production or a shared cluster not meant for experiments, switch to an authorized lab cluster.

### 11.2. Save file `kubelet-lab.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kubelet-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: restart-demo
  namespace: kubelet-lab
  labels:
    app: restart-demo
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          echo "worker started"
          sleep 8
          echo "simulate application failure"
          exit 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubelet-lab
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
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              memory: 128Mi
```

**Core idea:** `restart-demo` is a standalone Pod with `restartPolicy: Always`; its process executes `exit 1` after 8 seconds. Deployment `web` has two Pods managed by a ReplicaSet. The goal is not to build a real app, but to observe two different remediation mechanisms.

Apply:

```bash
# Client-side check before the Namespace exists
kubectl apply --dry-run=client -f kubelet-lab.yaml

# Create lab objects
kubectl apply -f kubelet-lab.yaml

# See which Node the scheduler placed Pods on
kubectl -n kubelet-lab get pods -o wide

# Wait for Deployment readiness; Pod restart-demo is intentionally unstable
kubectl -n kubelet-lab rollout status deployment/web --timeout=180s
```

Because the Namespace does not exist before the first apply, `--dry-run=server` for the whole manifest set may fail validation for objects inside the new Namespace. Once the Namespace exists, server-side dry-run can validate admission for subsequent changes. The lab requires reachable registries; if image pulls fail, resolve registry/credential issues before drawing conclusions about kubelet.

### 11.3. Observe kubelet restarting a container

In the first terminal:

```bash
kubectl -n kubelet-lab get pod restart-demo -w
```

In the second terminal:

```bash
# Find Node, container status, and restart count
kubectl -n kubelet-lab get pod restart-demo -o wide
kubectl -n kubelet-lab describe pod restart-demo

# View logs of the current container instance
kubectl -n kubelet-lab logs restart-demo -c worker --tail=50

# View logs of the previously terminated container instance (if already restarted)
kubectl -n kubelet-lab logs restart-demo -c worker --previous --tail=50
```

Read Pod status directly:

```bash
kubectl -n kubelet-lab get pod restart-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.phase}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
```

Repeat the jsonpath command after the container has failed a few times. **The Pod UID and assigned Node normally stay unchanged; `restartCount` increases.** In `describe pod`, you can see `Last State: Terminated`, `Exit Code: 1`, and `BackOff` events. `CrashLoopBackOff` may appear in the STATUS column, while the Pod phase is not necessarily `Failed`.

Conclusion to take away: kubelet and the runtime restart the container per `restartPolicy` **without needing a Deployment to recreate the Pod**. Retries use backoff, so restarts do not occur strictly every 8 seconds.

If `logs --previous` returns "previous terminated container not found", the first restart may not have occurred yet. Check `restartCount` and read again later; do not delete the Pod to fake a restart.

### 11.4. Distinguish from a controller creating another Pod

List names and UIDs of Pods managed by the Deployment:

```bash
kubectl -n kubelet-lab get pods -l app=web-demo \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,RESTARTS:.status.containerStatuses[0].restartCount
```

Pick **an actual Pod name** belonging to `web` from the output and delete it:

```bash
kubectl -n kubelet-lab delete pod <ten-pod-web-trong-lab>
kubectl -n kubelet-lab get pods -l app=web-demo -w
```

In the commands above, `<ten-pod-web-trong-lab>` is a placeholder; replace it with the real name without copying `<` and `>`.

Observe: the controller still desires two Pods, so a **new** Pod is created as a replacement; the new Pod has a different name and UID. There may be a brief wait while the new Pod is scheduled and kubelet on the chosen Node starts the NGINX container.

Comparison:

| Action taken | What object changes | Primary reacting component | Evidence |
|---|---|---|---|
| Container `restart-demo` executes `exit 1` | Container exits inside existing Pod | kubelet restarts per policy | Pod UID stays identical, `restartCount` increases |
| Delete one Pod belonging to Deployment `web` | Pod object is deleted | ReplicaSet controller creates a new Pod; scheduler/kubelet run it | New Pod name/UID, desired Pod count stays 2 |

### 11.5. Inspect the corresponding Node details

Get the Node name from the `NODE` column of `kubectl -n kubelet-lab get pods -o wide`, then:

```bash
kubectl get node <ten-node>
kubectl describe node <ten-node>
```

In the output, locate `Ready`, `Capacity`, `Allocatable`, `Allocated resources`, and Events. With small lab resource requests, the Node normally remains Ready. If the Node shows `MemoryPressure` or `DiskPressure`, that is a signal to investigate before adding more Pods.

If the cluster runs Metrics Server and you have permissions, you can check:

```bash
kubectl top nodes
kubectl -n kubelet-lab top pods
```

**`kubectl top` requires Metrics Server or a compatible metrics API**, so a "Metrics API not available" error does not prove kubelet stopped running. This tool shows recent measured usage, whereas the scheduler evaluates requests and allocatable capacity.

### 11.6. Safe cleanup

Stop `-w` commands with `Ctrl+C`. Only delete the Namespace if you are sure `kubelet-lab` was created strictly for your lab and holds no one else's resources:

```bash
kubectl config current-context
kubectl -n kubelet-lab get pods,deployments
kubectl delete namespace kubelet-lab
```

Deleting a Namespace initiates deletion of **all** resources inside it. If this is a shared environment, only delete the specific objects you are authorized to manage per team process.

## 12. Diagnosing kubelet errors from evidence

When a Pod is not running, follow **PodSpec → Node assignment → image/volume/sandbox → container → probe → status**.

### 12.1. Inspection workflow with `kubectl`

```bash
# 1. Check which Node the Pod is on
kubectl -n <namespace> get pod <ten-pod> -o wide

# 2. View detailed conditions, containers, image pull errors, and Events
kubectl -n <namespace> describe pod <ten-pod>

# 3. Inspect the relevant Node
kubectl get node <ten-node>
kubectl describe node <ten-node>

# 4. View recent Events in the namespace
kubectl -n <namespace> get events \
  --sort-by=.metadata.creationTimestamp

# 5. If the container has started, read logs
kubectl -n <namespace> logs <ten-pod> -c <ten-container> --tail=100

# 6. If the container restarted, try reading logs from the prior run
kubectl -n <namespace> logs <ten-pod> -c <ten-container> --previous --tail=100
```

Placeholders in the examples must be replaced with real names; these are diagnostic templates, not literal copy-paste commands. `kubectl logs` can fail if the container never started, the runtime/Node is unreachable, or permissions are insufficient. In those cases, `describe pod` and Events are the right starting points.

### 12.2. Symptom and remediation table

| Symptom | Layer to inspect | Signals you may find | Root-cause-based remediation |
|---|---|---|---|
| Pod `Pending`, no Node assigned | Scheduler | `FailedScheduling`, requests, taints, affinity, PVC | Right-size requests, resolve constraints, or add eligible capacity |
| Pod assigned a Node, stuck `ContainerCreating` | kubelet, runtime, CNI, CSI | `describe pod`, `FailedCreatePodSandBox`, `FailedMount` | Check network plugin, volumes, secrets, Node |
| `ErrImagePull` / `ImagePullBackOff` | kubelet/runtime, registry | Image tag, registry auth, DNS/connectivity, Events | Fix image, credentials, or registry accessibility |
| `CrashLoopBackOff` | Container and kubelet restarts | `lastState`, `exitCode`, `restartCount`, previous logs | Fix app/config error; check OOM and probes |
| `OOMKilled` | Runtime/kernel and memory limit | `lastState.terminated.reason`, memory usage/limit | Investigate memory leaks, tune resources and sensible limits |
| Pod `Running` yet `READY 0/1` | Readiness probe | Probe failures, wrong endpoint/port | Fix probe or app startup/readiness conditions |
| Pod evicted | Kubelet/Node pressure | `Evicted`, `MemoryPressure`, `DiskPressure` | Identify scarce resource, priorities, requests/limits, and capacity |
| Node `NotReady` / `Unknown` | Kubelet/Node network/control plane | Conditions, Lease/heartbeat, Node Events | Investigate connectivity, runtime, kubelet, and infrastructure health |
| Deployment short on replicas with new Pods `Pending` | Controller + scheduler | Desired/ready counts, `FailedScheduling` | Address capacity/constraints rather than merely bumping `replicas` |

### 12.3. When you have Node administrative access

In a self-managed Linux cluster using systemd, a Node administrator can inspect the kubelet service and logs:

```bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since "15 minutes ago" --no-pager
```

These two commands run **on the Node**, not from an arbitrary workstation with `kubectl`. They apply only when the Node uses systemd and the service name matches. With managed Kubernetes, Node access may be restricted; use the provider's observability/logging tools and the Kubernetes API according to granted permissions.

Never restart kubelet on a cluster serving users just because a Pod is failing: the issue may be in the image, probe, registry, or application. Restart kubelet only after identifying the cause and following an approved runbook.

### 12.4. Identifying the right error category

**Scenario A:** `kubectl apply` returns success, yet the Pod remains `Pending`. Check whether the Pod has `nodeName`. If not, it may be a scheduling problem, not kubelet refusing to run the container.

**Scenario B:** Pod already has `nodeName`, and Events report `FailedMount`. Kubelet picked up the Pod, but the required volume is unavailable; fix CSI/storage/credentials based on evidence rather than repeatedly deleting the Pod to "fix" mount errors.

**Scenario C:** Pod stays `Running`, `restartCount` rises, and previous logs show `exit 1`. Kubelet is most likely restarting **the container inside the same Pod**. Check process errors, configuration, and liveness/OOM.

**Scenario D:** A Node loses network connectivity. You cannot wait for that machine's kubelet to move Pods elsewhere. Monitor Node conditions, eviction/tolerations, newly scheduled Pods, and storage on replacement Nodes.

## 13. Security and safe kubelet operations

Kubelet wields substantial authority on a Node because it instructs the runtime to spawn processes, mount volumes, and manage containers. Therefore:

1. **Protect kubelet management interfaces.** The kubelet API must enforce authentication/authorization and connection security per cluster configuration; never expose management ports to untrusted networks. For example, the HTTPS kubelet API commonly uses port 10250, though exact ports and reachability depend on configuration.
2. **Apply Node authorizer and NodeRestriction where appropriate.** These mechanisms restrict which Kubernetes resources a Node/kubelet can read or modify, though effectiveness depends on API server and admission configuration.
3. **Avoid privileged containers unless strictly required.** Privileged Pods, `hostPath`, and host namespaces expand blast radius if a workload is compromised; enforce appropriate Pod Security controls.
4. **Control permissions for logs/exec/debug.** APIs allowing reading logs, exec, or attaching debug sessions require strict RBAC; logs may contain sensitive data.
5. **Monitor system resources.** Reserve sufficient resources for the OS and Node components, watch `DiskPressure`/`MemoryPressure`, and manage image/log/volume lifecycle by policy; avoid manually editing/deleting runtime files without understanding consequences.
6. **Prepare graceful termination.** Applications should handle SIGTERM, use suitable `terminationGracePeriodSeconds`, readiness probes, and `preStop` hooks where needed; once the grace period expires, kubelet/runtime may force-kill containers. Because readiness propagation to endpoints has latency, design shutdown to avoid dropping in-flight requests.
7. **Distinguish local restarts from multi-Node availability.** A single Node restarting a container does not eliminate single-Node failure risk. Configure multiple replicas, spread scheduling rules, and appropriate storage/backup strategies.
8. **Monitor at the right layer.** Kubelet/Node health, container restarts, readiness, rollouts, Service endpoints, and business metrics complement one another; do not alert only when a Node turns `NotReady`.

### kubelet is not a universal self-healing engine

A restart loop can keep a process running through brief glitches, yet mask severe bugs while restart counts climb. Conversely, an application that stays alive while returning wrong responses may not trigger a kubelet restart. Good practice is using kubelet mechanisms for their intended purpose, measuring user-facing outcomes, and fixing root causes.

## 14. Capstone scenario: API failing during a new release

Suppose you have a Deployment `payments-api` with 4 replicas across two Nodes. After updating the image:

- One new Pod starts, then its process exits due to a missing environment variable.
- Another Pod is `Running`, yet readiness fails due to a missing database connection.
- Two old-version Pods remain Ready.

Responsibility breakdown:

1. **Deployment controller** created a ReplicaSet for the new template and is driving the rollout per strategy. Because new Pods are not Ready, the rollout may lack progress.
2. **Scheduler** assigned the new Pods to eligible Nodes.
3. **Kubelet** on the Nodes picked up the Pods and created containers via the runtime. For the crashing process, kubelet restarts the container per `restartPolicy` and updates restart counts/status.
4. For the Pod that is `Running` with failing readiness, **kubelet marks it unready**. Readiness failure alone is not a signal to automatically restart the container.
5. **Service/EndpointSlice** generally includes only ready Pods as backends eligible for new traffic.
6. **Operators** check logs/Events/probes, image configuration, and database dependencies; then fix the release or roll back if appropriate. Kubernetes does not invent missing environment variables or restore database data on its own.

This scenario illustrates that a successful release requires multiple layers aligning: desired state applied, scheduler finds a Node, kubelet runs containers, probes pass, Service has endpoints, and the application handles business logic properly.

## 15. Self-check and reasoning exercises

### Core questions

1. If a Deployment requests 5 replicas while the cluster only has 3 Pods, which component decides **more Pods must be created**? Which selects the Node, and which runs the containers?
2. A Pod `restart-demo` has an unchanged `UID`, while `restartCount` increases from 1 to 5. From those facts, can you conclude the ReplicaSet created 4 new Pods? Why or why not?
3. How does `CrashLoopBackOff` differ from `Pod.status.phase=Failed`? Which field would you inspect for the previous run's exit code?
4. Why can a container with `state.running` still cause the Pod to show `Ready=False`?
5. Why should a failing readiness probe not restart a container by default, whereas a failing liveness probe can trigger a restart?
6. If a Pod has no `spec.nodeName`, should you inspect the scheduler or kubelet first? What if it already has `nodeName` and reports `FailedCreatePodSandBox`?
7. Distinguish a memory limit causing `OOMKilled` from a Node experiencing `MemoryPressure` leading to eviction.
8. Can kubelet independently move a Pod running on a dead Node to another Node? Which components coordinate to create a replacement Pod?
9. Why does scaling HPA from 3 to 10 replicas not help when existing Nodes are out of resources and the cluster cannot scale out Nodes?
10. How does a static Pod differ from a Deployment-managed Pod in PodSpec source and management?

### Exercise: choose the first inspection step

| Initial observation | Logical first step |
|---|---|
| Pod `Pending`, `NODE=<none>` | `kubectl describe pod` and Events to examine scheduling, requests, taints/affinity/PVC |
| Pod has a Node, `ImagePullBackOff` | Events, image/tag, registry auth, and registry reachability |
| Pod still `Running`, `READY 0/1` | Readiness probe, application port, Pod conditions, and EndpointSlice |
| Pod `CrashLoopBackOff`, many restarts | `logs --previous`, lastState, exitCode, OOM, liveness, and env vars |
| Node `NotReady`, multiple Pods impacted | Node conditions, Events, heartbeats, runtime/kubelet, and Node infrastructure |
| Deployment created a new Pod on another Node after Pod deletion | Compare old/new Pod UIDs, ownerReferences, ReplicaSet, and Node |

Practice explaining aloud the two scenarios "restarting a container inside the same Pod" and "creating a replacement Pod" before moving on to Pod lifecycle or scheduling topics. If you still treat the two concepts as identical, troubleshooting `CrashLoopBackOff` and `FailedScheduling` will easily go astray.

## 16. Summary

**Kubelet is the Node-level executor of desired state.** It watches assigned Pods, coordinates with the container runtime via CRI to prepare sandboxes and run containers, participates in volume/network setup, executes probes, applies restart policies, and reports Pod/Node status back to the Kubernetes API.

Remember three boundaries of responsibility:

- **Where should a Pod be placed?** The scheduler is responsible for picking a Node; kubelet does not migrate Pods to other machines on its own.
- **Inside an assigned Pod, are containers kept running?** Kubelet and the runtime manage them per PodSpec, `restartPolicy`, and probes; containers can restart **inside the same Pod**.
- **If an entire Pod is deleted or a Node fails, who maintains replica counts?** Workload controllers create replacement Pods per desired state; the scheduler and kubelet on a new Node carry out execution if conditions permit.

Understanding kubelet lets you analyze incidents at the right layer instead of treating every Pod failure as a scheduler bug or every restart as a brand-new Pod. This is foundational for safely deploying, updating, monitoring, applying RBAC, managing resources, and troubleshooting Kubernetes workloads.
