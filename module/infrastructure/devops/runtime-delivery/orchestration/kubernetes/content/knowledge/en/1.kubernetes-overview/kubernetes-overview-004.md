# Role of the Control Plane and Workload Execution Components

> **Context:** Kubernetes is a container orchestration platform driven by **desired state**. To deploy, update, monitor, and troubleshoot workloads safely, you must clearly separate the **control plane** (accepting requests, making decisions, continuously reconciling state) from **node-level components** (executing workloads and maintaining actual operation). This lesson belongs to the **Kubernetes Overview** chapter and provides the foundation for Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling.

## Learning Objectives

After this lesson, you will be able to:

- Explain which components make up the control plane, what each component is responsible for, and how they communicate.
- Distinguish the roles of `kubelet`, the container runtime, `kube-proxy`, and CNI from API resources like Pod, Deployment, and Service.
- Trace the flow of a deployment request: from `kubectl apply`, persisting state, creating Pods, choosing a node, starting containers, to receiving traffic.
- Read workload status and pick the right component group to inspect when a Pod fails to schedule, fails to start, or a Service is unreachable.
- Recognize the limits of self-healing and principles for safe cluster operations.

## 1. The Big Picture: Who Decides, Who Executes?

A Kubernetes cluster typically has two node role groups:

- **Control plane:** runs the API and control loops; stores cluster state, decides which node a Pod should run on, and detects drift between actual and desired state.
- **Worker node:** provides CPU, RAM, networking, devices, and an execution environment for Pods. `kubelet` on each node receives assigned Pod specifications and coordinates with the container runtime to run containers.

This separation is a **separation of roles**, not a mandate that each role sit on a separate physical machine. Lab clusters may run the control plane and workloads on a single node; production clusters typically separate them or use a provider-managed control plane.

```mermaid
flowchart TB
    U["Operator / CI-CD / kubectl"] --> A
    subgraph CP["Control plane"]
        A["kube-apiserver"]
        E[("etcd: stores state")]
        S["kube-scheduler"]
        C["kube-controller-manager"]
        CC["cloud-controller-manager (if present)"]
        A <--> E
        S <--> A
        C <--> A
        CC <--> A
    end
    subgraph W["Worker node"]
        K["kubelet"]
        R["Container runtime (CRI)"]
        P["Pods / containers"]
        N["CNI: Pod networking"]
        X["kube-proxy or alternative dataplane"]
        K --> R
        R --> P
        N --> P
        X --> P
    end
    A <--> K
    A <--> X
```

The diagram highlights two principles:

1. **`kube-apiserver` is the central communication hub.** Controllers, the scheduler, kubelet, and admin tools interact with Kubernetes resources through the API; they do not arbitrarily write directly to `etcd`.
2. **State converges gradually.** Writing `replicas: 3` does not instantly yield three serving Pods. Kubernetes must create objects, select nodes, pull images, start containers, and check readiness. If the cluster lacks resources or has misconfigurations, actual state may never reach desired state.

Distinguish three easily confused concepts:

| Concept | Nature | Examples |
| --- | --- | --- |
| **System component** | Process carrying out a cluster responsibility | `kube-apiserver`, `kube-scheduler`, `kubelet` |
| **API object** | Data describing configuration/state managed by Kubernetes | Pod, Deployment, Service, Node, PersistentVolumeClaim |
| **Controller** | Control loop watching API objects and acting to bring actual state closer to desired state | Deployment controller, ReplicaSet controller, Job controller |

A Deployment **is not** a process running containers; it is an object managed by a controller. A Pod is the smallest unit scheduled by Kubernetes onto a node; a Pod can contain one or more containers sharing networking and certain resources.

## 2. Control Plane Components

### 2.1. `kube-apiserver`: entry point and state exchange hub

The API server exposes the Kubernetes API (typically over HTTPS) to `kubectl`, CI/CD pipelines, dashboards, the scheduler, controllers, and kubelet. Upon receiving a request, the API server processes steps related to:

1. **Authentication:** verifies the identity of the caller, such as a user or ServiceAccount.
2. **Authorization:** checks whether the caller has permission to perform that action, usually via RBAC.
3. **Admission:** applies configured validation, defaulting, or rejection policies to resources.
4. **Validation and persistence:** validates the object schema, persists or reads state in the storage layer, and provides a `watch` mechanism so components learn about changes.

For example, when running `kubectl apply -f web-demo.yaml`, the API server accepts and stores the Deployment declaration if valid. **The API server does not directly choose nodes, pull images, or create containers.** Those tasks belong to other components.

Because the API is the central coordination hub, errors in authentication, RBAC, certificates, an unresponsive API, or admission rejections can cause a deployment action to fail **before** any new Pod is ever created.

### 2.2. `etcd`: the cluster's state data store

`etcd` is a consistent key-value store persisting the objects and state Kubernetes needs to keep orchestrating the cluster: Nodes, Deployments, Pods, Services, ConfigMaps, Secrets, and other objects.

Key points to remember:

- Standard Kubernetes components **read/write objects via the API server**, never accessing `etcd` directly.
- `etcd` requires high availability, low storage latency, and **verified backup/restore procedures**. In multi-member setups, write availability depends on maintaining *quorum*.
- Secrets store data commonly represented in Base64 in manifests; **Base64 is not encryption**. Protecting Secrets requires proper RBAC and configuring encryption at rest when needed.
- Losing `etcd` data can wipe out cluster orchestration state, even if some containers on nodes are still running at the time of failure.

`etcd` does not handle application network traffic and does not hold application business data in place of volumes or databases.

### 2.3. `kube-scheduler`: picking a suitable node for Pods

The scheduler watches newly created Pods that **have not been assigned a node** and finds a suitable place to run them. Decisions consider criteria such as:

- Requested CPU and memory via `resources.requests` versus remaining allocatable node capacity.
- `nodeSelector`, node affinity/anti-affinity, taints, and tolerations.
- Pod affinity/anti-affinity, topology spread constraints, volume requirements, and other constraints.
- Priority scoring among eligible nodes (*filter* then *score*).

After selecting a node, the scheduler records the **binding** between the Pod and node via the API. The scheduler **does not create containers** and is not responsible for keeping CPU/RAM below thresholds while the application runs; kubelet and the container runtime handle execution, while the OS enforces resource limits.

Example: a Deployment wants three Pods, yet remaining nodes lack enough memory to satisfy `requests`. The controller can still create three Pod objects; unplaced Pods will wait in `Pending` with events like `FailedScheduling`. Kubernetes cannot invent CPU/RAM out of thin air. If Cluster Autoscaler or another node provisioning system is installed, it **may** add nodes; that is not an intrinsic function of the scheduler itself.

### 2.4. `kube-controller-manager`: control loops maintaining desired state

The controller manager runs many core controllers. Each controller typically repeats the cycle:

1. Observe resources and events through the API.
2. Compare observed state against desired `spec`.
3. Create, update, or delete related resources.
4. Track results and continue reconciling.

Examples:

| Controller / control group | Responsibility |
| --- | --- |
| **Deployment controller** | Creates/manages ReplicaSets, orchestrates rollouts and rollbacks per Deployment declaration |
| **ReplicaSet controller** | Ensures the number of Pods matches the requested `replicas` |
| **Node controller** | Monitors Node health and coordinates handling of disconnected Nodes |
| **Job / CronJob controller** | Orchestrates run-to-completion or scheduled tasks |
| **EndpointSlice controller** | Maintains endpoint records for Services with selectors |
| **Other controllers** | Maintain system resource relationships and state |

For example, if you manually delete a Pod managed by a ReplicaSet, the ReplicaSet controller can create a **new Pod with a different name/UID** to restore the count. Kubernetes does not “resurrect” the exact deleted Pod.

> **Note on self-healing:** Controllers strive to restore desired state. Whether that state is actually achieved still depends on valid images, node resources, networking, volumes, permissions, and application health. `replicas: 3` does not guarantee three `Ready` Pods.

### 2.5. `cloud-controller-manager`: bridge to cloud infrastructure

In clusters integrated with a cloud provider, `cloud-controller-manager` may manage provider-specific node metadata, provision load balancers for `LoadBalancer` Services, and handle other cloud infrastructure tasks depending on the provider.

This component is **not required in every cluster**. Self-managed bare-metal clusters may use alternative integrations. CSI plugins, CNI plugins, and provider-specific controllers can also run independently; do not lump every cloud feature into `cloud-controller-manager`.

### 2.6. How does the control plane achieve high availability?

In HA configurations, multiple API server replicas can serve requests concurrently; the scheduler and controller manager commonly use **leader election** so only one active replica makes corresponding control decisions; `etcd` maintains consistency through quorum.

If the control plane becomes temporarily unable to serve the API, **containers already running on worker nodes can continue handling requests**, provided networking and dependencies remain healthy. However, creating new Pods, orchestrating replacements, updating configuration, and running `kubectl` commands will be impacted. Control plane HA must pair with worker, workload, and data HA; API server HA alone does not make an application highly available.

## 3. Node-Level Workload Execution Components

### 3.1. `kubelet`: the Pod management agent on each node

`kubelet` runs as an agent on every node. It watches Pods assigned to its node via the Kubernetes API (and, in certain setups, static Pods from local manifests), ensuring the Pod's containers are set up and monitored as declared.

Key responsibilities:

- Receives assigned PodSpecs and instructs the container runtime to create and manage containers.
- Coordinates volume attachment/mounting and prepares prerequisites for the Pod to run.
- Executes configured probes including **startup**, **liveness**, and **readiness**.
- Records/reports Pod and Node status back to the API; restarts containers when restart policies and probe results dictate.

Kubelet **does not decide** which node a new Pod runs on during normal scheduling. Only after the scheduler binds a node does that node's kubelet take over execution.

### 3.2. Container runtime: running containers via CRI

A **Container Runtime Interface (CRI)**-compatible runtime—commonly `containerd` or CRI-O—is the software interacting directly with the operating system to:

- Pull images from registries (at kubelet's request).
- Create Pod sandboxes and start/stop containers.
- Manage container lifecycles and report container status to kubelet.

Kubernetes does not require Docker Engine as the runtime. On modern nodes, kubelet communicates with the runtime via CRI; the runtime carries out the low-level container operations.

**Diagnostic example:** A Pod stuck in `ImagePullBackOff` usually involves image path, tag/digest, registry connectivity, `imagePullSecrets` credentials, or network policy; check Pod events and image pull capability from the node. This is normally **not a scheduler node-selection failure**.

### 3.3. CNI: Pod networking

**Container Network Interface (CNI)** is the interface used by network plugins to configure container/Pod networking. CNI plugins handle assigning network configuration, connecting Pods to the cluster network, and enforcing network policies depending on the implementation.

In the standard Kubernetes networking model, every Pod gets its own IP address; containers in the **same Pod share a network namespace**, meaning the same IP and port space. Pods on different nodes require properly configured Pod networking to communicate.

Not every CNI plugin enforces `NetworkPolicy`; if you intend to block or allow traffic between Pods, verify both your CNI plugin and active policies.

### 3.4. `kube-proxy` or alternative data plane: routing Service traffic

A Service provides a stable logical address for a changing set of Pods. `kube-proxy` watches Services and endpoints via the API, then programs packet-forwarding mechanisms on the node (for example, using OS networking rules) so traffic targeting the Service reaches an eligible backend.

Some networking solutions use **eBPF or alternative data planes** and do not run `kube-proxy`. Therefore, when troubleshooting Service issues, verify which mechanism your cluster actually uses instead of assuming every node runs `kube-proxy`.

`kube-proxy` does not create Pods, does not decide replica counts, and is not an HTTP Ingress controller.

### 3.5. Common supporting components not to confuse with core node software

| Component / Add-on | Role | Distinction to keep in mind |
| --- | --- | --- |
| **CoreDNS** | Resolves Service/Pod names per cluster DNS configuration | DNS resolves addresses; it does not replace underlying network routing |
| **CSI driver and controller** | Integrates storage systems, supporting volume provisioning and attachment | `PersistentVolumeClaim` is a storage request; CSI integrates with the storage backend |
| **Ingress controller / Gateway API controller** | Implements inbound cluster traffic routing rules, typically at HTTP/TLS layers | Creating Ingress/HTTPRoute objects does nothing without a matching controller |
| **Metrics Server / monitoring stack** | Exposes or collects operational metrics for observability and certain autoscalers | Not a mandatory core component for kubelet to run Pods |
| **Cluster Autoscaler** | Can adjust node count when conditions and cloud/infra integration allow | Different from the scheduler; not present by default in every cluster |

These add-ons may themselves run as workloads inside the cluster. A component that supports **running** workloads is not necessarily a core control plane component.

## 4. Workload Resources and Responsible Components

Knowing who owns an object's state prevents intervening in the wrong place.

| API Resource | When used | Related management components |
| --- | --- | --- |
| **Pod** | Group of containers needing to run on the same node, sharing network and optionally volumes | Scheduler selects node; kubelet and runtime execute; higher-level controllers may create Pods |
| **Deployment** | Stateless apps needing replicas, rolling updates, and rollbacks | Deployment controller → ReplicaSet controller → Pod |
| **ReplicaSet** | Maintains Pod count per template/selector | ReplicaSet controller |
| **StatefulSet** | Workloads needing stable Pod identities and per-replica storage | StatefulSet controller, scheduler, kubelet, CSI if using volumes |
| **DaemonSet** | Runs a Pod across eligible nodes, e.g., log collection agents | DaemonSet controller, scheduler/kubelet per corresponding flow |
| **Job / CronJob** | Run-to-completion or scheduled batch tasks | Job/CronJob controller |
| **Service** | Logical access point to a group of backends | EndpointSlice controller and Service forwarding mechanism |
| **PersistentVolumeClaim** | Declares a workload's storage demand | PV controller, scheduler, CSI, and kubelet depending on phase |

The typical relationship chain for a web application is:

```text
Deployment (replicas = 3)
  └── ReplicaSet (managed by Deployment)
       ├── Pod A ──> Node 1 ──> kubelet ──> container runtime
       ├── Pod B ──> Node 2 ──> kubelet ──> container runtime
       └── Pod C ──> Node 2 ──> kubelet ──> container runtime

Service (selector: app=web)
  └── EndpointSlice containing matching backend Pods
       └── Data plane forwards connections to eligible backends
```

A Service **does not own the lifecycle** of Pods. Deployment/ReplicaSet decides how many Pods should exist; Service identifies backends via label selectors and endpoint state. When a Pod is replaced and receives a new IP, the Service can maintain a stable DNS name and access address.

## 5. How a Deployment Flows Through the Components

Suppose we declare a Deployment `web-demo` with two replicas and a Service with a matching selector.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as kubectl / CI-CD
    participant API as API server
    participant DB as etcd
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant SCH as Scheduler
    participant K as Kubelet
    participant RT as Runtime
    Dev->>API: apply Deployment + Service
    API->>DB: Store valid objects
    DC->>API: Observe Deployment, create ReplicaSet
    RC->>API: Observe ReplicaSet, create Pods
    SCH->>API: Select node and bind Pod
    K->>API: Watch Pods assigned to node
    K->>RT: Pull image, create and run container
    K->>API: Update status and probe results
```

Detailed progression:

1. **Submit declaration:** `kubectl` calls the API server. Authentication, authorization, admission, and validation run; valid configuration is persisted in `etcd`.
2. **Detect drift:** Deployment controller observes the Deployment and creates or updates the appropriate ReplicaSet. ReplicaSet controller creates the missing Pods. Newly created Pods initially have no assigned node.
3. **Schedule:** Scheduler inspects unassigned Pods, filters out nodes failing constraints, and selects an eligible node; the binding decision is written via the API.
4. **Execute:** Kubelet on the selected node coordinates with the runtime to set up the sandbox, pull images, create containers, and configure volumes and networking through integrated components.
5. **Health checks:** Kubelet monitors containers, runs probes, and updates Pod `status`. A running container does not mean the Pod is `Ready`.
6. **Update Service routing:** For Services with selectors, the EndpointSlice controller maintains endpoints; the data plane retrieves necessary info to forward traffic to eligible backends.
7. **Continuous reconciliation:** If a Pod fails, a node disconnects, or you change replicas/images, controllers and kubelet react within their respective scopes.

**No single synchronous command invokes every step in lockstep.** Components watch objects via the API and coordinate asynchronously. That is why you inspect `spec`, `status`, `conditions`, and `events` to see where a request has stalled.

### Three states to read separately

- **Desired state (`spec`):** what the operator requested, e.g., `Deployment.spec.replicas = 2`.
- **Observed state (`status`):** what controllers/kubelet observed, e.g., `readyReplicas = 1`, Pod `Pending`, or node `NotReady`.
- **Events and conditions:** diagnostic trails explaining why convergence has not occurred, such as `FailedScheduling`, `FailedMount`, `ImagePullBackOff`, or failing readiness probes.

A Pod in phase `Running` can still be **not `Ready`**. Conversely, `CrashLoopBackOff` is a container waiting reason/state, not a distinct value of `Pod.phase`.

## 6. Hands-On: Observing the Control Plane Orchestrate Two Pods

The following example uses NGINX to illustrate Deployment creating ReplicaSet/Pods, the scheduler assigning nodes, and a Service selecting backends. Run this on a **test cluster** where you have permission to create namespaces, workloads, and Services. Save as `web-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-k8s
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo-k8s
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  strategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: nginx
          image: nginx:1.29-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: demo-k8s
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Notable details:

- `replicas: 2` instructs the controller to maintain two Pods; it **does not** designate specific nodes.
- Deployment `selector.matchLabels` must match the labels in the Pod template. The Service uses the same label selector to discover backends.
- The scheduler uses `resources.requests` when evaluating Pod placement. `limits` enforce runtime boundaries; CPU may be throttled and exceeding memory limits can result in OOM.
- Readiness probes determine whether a Pod is ready to receive traffic through the Service; liveness probes detect conditions requiring container restarts. Each probe serves a distinct purpose.
- The image is referenced by tag for easy experimentation. In production, enforce image version control and **pin by digest** in your release pipeline to prevent unexpected image content changes.

### 6.1. Create the workload and inspect object relationships

```bash
kubectl config current-context
kubectl apply -f web-demo.yaml

kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get deployment,replicaset,pod,service -o wide
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo
```

You should observe:

1. One Deployment targeting two replicas.
2. One ReplicaSet owned by the Deployment, generating two dynamically named Pods.
3. The `NODE` column showing scheduler placement; both Pods may sit on the same node if the cluster and constraints permit.
4. `READY` transitioning to `1/1` once the container in each Pod is ready; EndpointSlice reflects the backends associated with the Service.

`kubectl get pods -o wide` only shows current state; it **does not prove** load balancing across nodes or multi-zone availability. Intentional spread requires declaring matching scheduling constraints.

### 6.2. Test the Service path

A `ClusterIP` Service can be called from inside the cluster using `web-demo` when the client is in the same namespace; its default fully qualified DNS name is usually `web-demo.demo-k8s.svc.cluster.local`.

```bash
kubectl -n demo-k8s run curl-check \
  --rm -it --restart=Never \
  --image=curlimages/curl -- \
  curl -fsS http://web-demo
```

If an interactive `run` Pod is unsuitable for your environment, you can use an existing debug Pod or run `kubectl -n demo-k8s port-forward service/web-demo 8080:80` and test `http://localhost:8080` from the machine running port-forward.

Conceptual path:

```text
Client Pod
  → DNS resolves Service name
  → Service logical IP
  → node forwarding mechanism / dataplane
  → a ready Pod endpoint
  → NGINX container
```

`ClusterIP` provides internal cluster reachability under standard configurations; never assume simply creating a Service exposes an application publicly to the Internet.

### 6.3. Modify desired state to observe the control loop

```bash
kubectl -n demo-k8s scale deployment/web-demo --replicas=3
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get pods -o wide

kubectl -n demo-k8s rollout restart deployment/web-demo
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s describe deployment/web-demo
```

- When scaling from two to three, the ReplicaSet controller creates an extra Pod; the scheduler selects a node; kubelet starts the container.
- `rollout restart` modifies the Deployment's Pod template to trigger a new rollout; the Deployment controller coordinates ReplicaSets to gradually replace old Pods. Availability during rollout depends on strategy, probes, quotas, node capacity, and application behavior.
- Do not edit Deployment-managed Pods directly to roll out new versions. Update the **Deployment** and let controllers carry out the workflow.

Once finished, if this namespace was only for this example and you verified the active context, clean up resources with `kubectl delete namespace demo-k8s`. Deleting a namespace also deletes all resources inside it, so verify before running.

## 7. How Does the Control Plane Interact with Networking, Storage, and Autoscaling?

### 7.1. Networking: declaration and data path are two separate parts

Suppose a Service has `selector: app=web-demo`.

- **Control plane:** the API persists the Service; controllers maintain EndpointSlice objects based on matching Pods and endpoint readiness.
- **Data plane:** kube-proxy or an equivalent programs forwarding rules; CNI provides Pod connectivity; DNS resolves Service names for clients.
- **Workload:** NGINX listens on port 80 and responds to requests once ready.

Consequently, a Service having a `ClusterIP` yet failing to be reachable could be caused by a selector/label mismatch, no ready endpoints, broken DNS, the app listening on the wrong port, a blocking NetworkPolicy, or a data plane error. Do not jump to blaming the API server.

### 7.2. Storage: scheduler and kubelet coordinate with CSI

For applications needing data to outlive Pod replacements:

1. The workload declares a volume referencing a `PersistentVolumeClaim` (PVC).
2. The storage controller/CSI provisioner can provision a matching PersistentVolume (PV), depending on StorageClass and configuration.
3. The scheduler also evaluates storage constraints—such as volume zone/attachment feasibility—when picking a node.
4. Kubelet coordinates with node volume/CSI components to mount the volume before the application uses it.

A Pod can stall in `Pending` or `ContainerCreating` if its PVC is unbound, the volume cannot attach/mount, or storage constraints cannot be met. **Scaling up replicas does not automatically fix volume errors**, especially for volumes permitting only specific access modes.

### 7.3. Autoscaling: who changes replicas, who provisions nodes?

- **Horizontal Pod Autoscaler (HPA):** a controller using eligible metrics to adjust target replicas on supported workloads. Requires a valid metrics source and configuration; HPA does not directly run containers.
- **Deployment/ReplicaSet controller:** receives the new target replica count and creates or deletes Pods to converge.
- **Scheduler:** attempts to place new Pods on eligible nodes.
- **Cluster Autoscaler or another node autoscaler (if installed):** can add or remove nodes according to its rules and cloud/infra integration.

This dependency chain explains why HPA can increase replicas while new Pods remain `Pending`: **deciding more Pods are needed** differs from **having sufficient nodes to host them**. Likewise, HPA does not replace configuring sensible `requests`, `limits`, probes, and scaling thresholds.

### 7.4. RBAC and other protection layers

The API server enforces authentication and authorization on API operations. For users and ServiceAccounts, RBAC pairs `Role`/`ClusterRole` with `RoleBinding`/`ClusterRoleBinding` to restrict permissions.

Keep in mind:

- Permissions to read Secrets or create Pods carry cluster security implications; apply **least privilege**.
- Admission controllers can enforce manifest policies, though exact behavior depends on cluster configuration.
- NetworkPolicy governs certain network flows between Pods/namespaces depending on the CNI; **RBAC is not a Pod network traffic filter**.
- `securityContext`, image policies, Secret configuration, and workload privilege limits are complementary controls and cannot be replaced by RBAC alone.

## 8. Troubleshooting Scenarios: Mapping Symptoms to the Right Layer

When troubleshooting, start with **object status and Events**, then locate the component owning the failing step. Do not mass-restart Pods or control plane components before finding the root cause.

| Symptom | Primary component / step to inspect | Inspection method and reasoning |
| --- | --- | --- |
| `kubectl apply` returns `Forbidden`, admission rejection, or connection failure | API server, authentication, RBAC, admission, connection/certs | Read the verbatim API error; check context, permissions, and policies |
| Pod `Pending` with `FailedScheduling` | Scheduler, resource requests, node constraints | `kubectl describe pod`; inspect requests, taints/tolerations, affinity, topology, and node capacity |
| Pod stuck in `ContainerCreating`, `FailedMount` | Kubelet, runtime, CNI, CSI/volume | Check Events, PVC/PV, node health, and relevant plugins |
| Container `ImagePullBackOff` / `ErrImagePull` | Kubelet ↔ runtime ↔ registry | Verify image/tag, pull credentials, registry health, and node DNS/networking |
| Container `CrashLoopBackOff` | Application, config, probes, kubelet/runtime | `kubectl logs --previous`, exit code, Events, startup/liveness probes |
| Pod `Running` but `READY 0/1` | Readiness probe, app config, and endpoints | `kubectl describe pod`, logs, probe path/port; check EndpointSlice |
| Service has an IP but no eligible backends | Label selector, EndpointSlice controller, readiness | Compare Service selector with Pod labels; inspect EndpointSlice |
| Service has endpoints but requests time out | CNI, Service data plane, NetworkPolicy, app port | Test direct Pod IP connectivity where appropriate; inspect DNS/routing/policies |
| Node `NotReady` or slow Pod replacement | Kubelet, node, networking, node controller, workload constraints | `kubectl describe node`; check node conditions, taints, events, and replacement feasibility |

Common inspection commands:

```bash
# Cluster overview (requires appropriate permissions)
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Inside the example namespace
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo

# Replace <pod-name> with an actual Pod name
kubectl -n demo-k8s describe pod <pod-name>
kubectl -n demo-k8s logs <pod-name> -c nginx --tail=100
kubectl -n demo-k8s logs <pod-name> -c nginx --previous --tail=100
```

`--previous` only returns output when a prior container instance existed to pull logs from. Events can expire or omit full details; when more evidence is required, cross-check application, kubelet, runtime, and network/storage logs per your operational access.

### Example dependency-chain analysis

**Scenario A: Deployment requests four replicas, yet only two Pods are `Ready`.**

1. `kubectl get deploy,rs,pod` to verify whether all four Pods were created.
2. If the third/fourth Pod is `Pending` with `FailedScheduling`, inspect `requests` and node capacity: the issue lies in **scheduling/capacity**.
3. If Pods are assigned to nodes but show `ImagePullBackOff`, check image/registry settings: the issue lies in **kubelet/runtime/image pull**.
4. If all four Pods are `Running` yet two are `NotReady`, check readiness/app: workload **serving readiness** is failing.

**Scenario B: Pods are `Ready`, yet calls to the Service fail.**

1. Check whether `Service.spec.selector` matches Pod labels.
2. Check whether EndpointSlice lists valid addresses and ready endpoint conditions.
3. If endpoints exist, check `port`/`targetPort`, whether the app listens on the right port, client DNS, NetworkPolicy, and the active data plane.

Both scenarios show that Pod `Ready` status, Deployment replica counts, and Service reachability represent **separate observation layers**.

## 9. Safe Operational Principles by Component Responsibility

1. **Modify the object that owns desired state.** For Deployment-managed Pods, edit the Deployment; for StatefulSet-managed Pods, edit the StatefulSet. Editing or deleting individual Pods rarely resolves root causes.
2. **Set `resources.requests` based on evidence.** The scheduler relies on requests when placing Pods; overly high requests stall scheduling, while overly low requests overload nodes. Monitor metrics to tune them.
3. **Use probes for their intended purpose.** Startup probes handle slow initialization; liveness probes restart wedged containers; readiness probes control traffic routing. Overly strict probes can trigger restart loops themselves.
4. **Design availability across multiple layers.** Multiple replicas, node/zone distribution, update strategies, PodDisruptionBudgets for voluntary disruptions, and node capacity must work together. PDBs do not prevent unexpected node failures and do not replace backups.
5. **Observe before intervening.** Start with `get`, `describe`, `logs`, Events, and metrics; compare `spec` with `status`. Deleting/restarting blindly can destroy evidence or deepen outages.
6. **Enforce least privilege and protect data.** Apply least-privilege RBAC, protect Secrets, evaluate NetworkPolicy and Pod security policies, and back up/test restores for application data and `etcd` with proper workflows.
7. **Understand your environment's specifics.** Managed, self-managed, single-node, multi-zone, or eBPF/CSI clusters differ in how their control plane and data plane are observed and maintained.

Common false conclusions to avoid:

- “The Pod is `Running`, so users can definitely reach it.” → Check **readiness, Service, endpoints, and networking**.
- “The scheduler sees a failing Pod and restarts the container.” → **Kubelet/runtime** handles containers on nodes; the scheduler primarily picks Pod placement.
- “The Service automatically spawns Pods to handle traffic.” → **Workload controllers** maintain Pods; Services provide the access path.
- “Scaling up eliminates `Pending`.” → If nodes lack resources, scaling up creates **more pending Pods**.
- “If the control plane loses connectivity, all containers stop immediately.” → Existing containers **can keep running**, though orchestration and state transitions will be disrupted.

## 10. Knowledge Check

**Question 1.** `kubectl apply` succeeded in creating a Deployment, yet no new Pods appear. What should you inspect first?

**Hint:** Inspect the Deployment, ReplicaSet, `status`, and Events. Deployment/ReplicaSet controllers are responsible for creating Pod objects; this is not necessarily a kubelet error.

**Question 2.** A Pod exists but is `Pending` due to `Insufficient memory`. Which component made that decision, and what needs to change?

**Hint:** The scheduler could not find a node satisfying `resources.requests`. Review requests, node allocatable capacity, constraints, node scaling capability, and actual workload demand.

**Question 3.** A Pod was assigned to a node, yet `ImagePullBackOff` appears. Should you start by editing the Service?

**Hint:** No. Kubelet/container runtime must pull the image before the container can run. Inspect image details, registry, credentials, and Events.

**Question 4.** Why does deleting a Pod owned by a Deployment typically cause a new Pod to appear?

**Hint:** The ReplicaSet controller detects that actual Pod count dropped below desired replicas and creates a replacement Pod object. The scheduler then picks a node to run the new Pod.

**Question 5.** Why might HPA increase `replicas` without increasing application serving capacity?

**Hint:** New Pods still must be scheduled onto nodes with free capacity, started by kubelet, and pass readiness probes. HPA does not provision nodes directly.

## 11. Summary of the Responsibility Model

| Operational question | Component / object to consider first |
| --- | --- |
| Who receives and validates change requests? | `kube-apiserver` with authentication, RBAC, and admission |
| Who persists cluster state? | `etcd` via the API server |
| Who detects missing replicas and creates Pods? | Deployment/ReplicaSet controller |
| Who decides which node a Pod runs on? | `kube-scheduler` |
| Who actually launches and monitors containers? | `kubelet` with the container runtime |
| Who configures Pod networking? | CNI plugin and related network infrastructure |
| Who enables Services to route traffic to Pods? | EndpointSlice controller and `kube-proxy` or alternative data plane |
| Who attaches/provisions storage? | PV/PVC controller, scheduler, kubelet, CSI |
| Who adjusts replicas based on metrics? | HPA controller, if configured |

**Core takeaway:** Kubernetes operates through multiple control loops coordinating via the API. **The control plane interprets and continuously pursues desired state; nodes turn those decisions into actual containers, networking, and volumes.** Once you understand a Pod's path from declaration to `Ready`, you will know which component to inspect, which object to modify, and how to avoid intervening at the wrong layer.

### Further Reading

- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Main components of a cluster.
- [Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — Control loops and state reconciliation.
- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — The schedulable unit on nodes.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Managing replicas and rollouts.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Stable access endpoints for backends.
