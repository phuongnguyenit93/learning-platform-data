# Flow from Accepting a Declaration to Scheduling and Running Workloads

When an operator submits a Kubernetes manifest, the workload does not immediately appear on an arbitrary machine. The declaration must pass through the cluster API, be validated and persisted; controllers translate high-level declarations into required objects; the scheduler selects an appropriate node; and the kubelet on that node coordinates with the container runtime as well as networking and storage plugins to create the Pod execution environment. Afterward, actual state is reported back to the control plane so the system continues reconciling against the desired state.

This flow is foundational to Kubernetes architecture. It explains how a declarative request is transformed into a running workload, the role of each component across the control plane and nodes, and how to pinpoint why a Pod has not yet been created, scheduled, or marked ready to serve.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how a cluster orchestrates containers through desired state, scheduling, discovery, storage, and workload lifecycles. This lesson focuses on the path of a declaration from the API to an execution node; capabilities such as rollouts, self-healing, autoscaling, authorization, and troubleshooting all build on this exact processing flow.

## Learning Objectives

After this lesson, learners will be able to:

- Describe the path of a workload declaration from the client to the API server and the cluster state store.
- Explain why the Deployment controller and ReplicaSet controller create Pods before the scheduler assigns Pods to nodes.
- Distinguish the responsibilities of the API server, etcd, controller manager, scheduler, kubelet, and container runtime.
- Explain how the kubelet prepares networking, storage, images, and containers to launch a Pod.
- Read status and events to identify which stage a workload is stalled in.

## 1. High-Level Processing Flow

Kubernetes operates on a declarative model. Users describe the **desired state**—for example, needing three replicas of a web service, which image to run, how much CPU and memory are required, or which volumes must be mounted. The control plane receives the declaration and controllers continuously work to bring actual state closer to desired state.

A typical flow when creating a workload using a `Deployment` consists of the following stages:

1. The client sends a manifest to the API server.
2. The API server authenticates identity, checks authorization, applies admission control, and validates the object.
3. The API server persists the accepted object in etcd and returns the response to the client.
4. The Deployment controller creates or updates a ReplicaSet; the ReplicaSet controller creates Pods according to the requested count.
5. The scheduler picks up unassigned Pods, evaluates nodes, and binds each Pod to a suitable node.
6. The kubelet on the node receives the assigned Pod, prepares the environment, and asks the container runtime to start containers.
7. The kubelet reports Pod and node status back to the API server; controllers continue watching and adjusting as needed.

```mermaid
flowchart TD
    A[Manifest from client] --> B[API server: authentication, authorization, admission, validation]
    B --> C[Persist object in etcd]
    C --> D[Deployment controller]
    D --> E[ReplicaSet controller]
    E --> F[Unassigned Pod]
    F --> G[Scheduler: filter and score nodes]
    G --> H[Bind Pod to node]
    H --> I[Kubelet on node]
    I --> J[Prepare volumes, networking, and image]
    J --> K[Container runtime creates and runs containers]
    K --> L[Kubelet updates status]
    L --> M[API server and etcd]
    M --> N[Controllers continue reconciling state]
    N --> D
```

The stages have dependencies, yet the system is not a sequential script that runs once from start to finish. Control components typically use list/watch or informer mechanisms to observe objects and repeat actions whenever changes occur. Some resource preparation steps may run in parallel or be handled by specialized controllers and plugins.

## 2. Client Sends the Declaration to the API Server

Operators typically interact with the cluster via `kubectl`, CI/CD pipelines, or a client calling the Kubernetes API directly. For example, the following command sends a manifest to the API server:

```bash
kubectl apply -f web.yaml
```

`kubectl` reads the YAML contents, identifies the API resource, and sends an HTTPS request to the API server endpoint. The `apply` command can create or update an object depending on current state and the apply method used. The API server is the central communication gateway of the cluster: clients and control components interact with cluster state through this API.

### How Does the API Server Process a Request?

Before persisting an object, the API server performs security and validation steps. At a high level, these include:

1. **Authentication:** identifies who the client is using configured mechanisms such as client certificates, bearer tokens, or provider integrations.
2. **Authorization:** checks whether that identity is allowed to perform the action on the resource in the target scope. RBAC is a common authorization mechanism.
3. **Admission control:** runs configured admission plugins and webhooks to reject or mutate requests per policy. For example, a policy might require images to come from an approved registry or inject default values.
4. **Validation and API object processing:** checks object structure, data types, required fields, and resource constraints; certain fields may receive defaults before saving.
5. **Persistence:** if accepted, the API server writes the object state into etcd.

Internal ordering within the API server may include conversion, defaulting, and API-version-specific checks; the list above outlines the main responsibility groups so learners understand the flow. A request rejected during authentication, authorization, admission, or validation will not produce corresponding workload state in etcd.

### etcd Stores Cluster State

**etcd** is the distributed key-value store used by Kubernetes to persist control plane data. When a Deployment is accepted, the API server writes the object representation into etcd. Other components do not modify etcd data directly on their own; they read and mutate state through the API server.

This creates an important boundary: the API server provides the interface and enforces access rules; etcd stores accepted state. `kubectl apply` returning success means the API request was accepted and stored, not that containers have started or that the application is ready to serve traffic.

## 3. Controllers Turn Declarations into Concrete Workloads

A Deployment is a high-level object describing how to manage a group of Pods, such as image, replica count, and update strategy. It does not directly launch processes on nodes. Controllers handle maintaining the objects needed to achieve that state.

### Deployment Controller Creates a ReplicaSet

The Deployment controller watches Deployments via the API server. When it detects a new Deployment or a change to process, the controller creates or updates the corresponding **ReplicaSet**. A ReplicaSet represents a specific Pod template revision and is responsible for maintaining the Pod count matching the requested replicas.

When updating an image or Pod template, the Deployment controller may create a new ReplicaSet and adjust Pod counts between old and new ReplicaSets according to a rollout strategy such as `RollingUpdate`. This mechanism allows staged updates and progress tracking.

### ReplicaSet Controller Creates Pods

The ReplicaSet controller compares the number of managed Pods against the desired replica count. If Pods are missing, the controller sends requests via the API server to create new Pods. If there are too many Pods, it adjusts the count to match the declaration. Newly created Pods are stored in the API and initially lack `spec.nodeName`; that means the Pods exist in the cluster but have not yet been assigned to a node by the scheduler.

If a Pod is created directly without a Deployment, the scheduler can still assign that Pod. However, a standalone Pod does not have a Deployment controller or ReplicaSet controller maintaining its replica count. If the Pod is deleted, a higher-level controller or an operator must recreate it.

### Why Don't Controllers Run Containers Directly?

Controllers manage objects and state via the Kubernetes API. They do not need to know OS-level commands for spawning processes on individual machines. Running containers is the responsibility of nodes, where the kubelet coordinates with the container runtime. This separation lets the control plane manage cluster-wide state while each node executes its assigned workloads.

## 4. Scheduler Picks Nodes for Pods

Newly created Pods initially have no assigned node. **kube-scheduler** watches pending Pods and chooses suitable nodes. The scheduler does not start containers; it decides where Pods will run and records the assignment via the API server.

### Scheduling Queue

The scheduler detects unscheduled Pods through watch mechanisms. Pods are placed into a queue for processing. A Pod may be re-queued when cluster resources or state change—for example, when a new node joins or another Pod frees up capacity.

### Filter: Eliminating Unsuitable Nodes

During the filter phase, the scheduler evaluates candidate nodes and eliminates any that do not meet requirements. Common criteria include:

- Available CPU and memory based on requested resources (`requests`) and each node's allocatable capacity.
- `nodeSelector`, node affinity, and placement constraints.
- Taints on nodes and tolerations on the Pod.
- Topology spread constraints, occupied host ports, or volume constraints.
- Additional scheduling plugins and policies configured in the cluster.

If no node satisfies all conditions, the Pod remains in the `Pending` state without an assigned node. The scheduler cannot manufacture extra CPU or memory on a node. Operators must inspect events to see which condition prevented scheduling.

### Score: Ranking Remaining Nodes

After filtering, the scheduler scores eligible nodes using one or more scoring plugins. Scores reflect objectives such as workload distribution, resource balancing, or topology compliance. The node with the highest suitable score is selected according to the scheduling algorithm and configuration.

Scoring does not mean the scheduler always picks the least-loaded node by a single metric. The decision is the combined outcome of configured plugins and weights.

### Bind: Recording the Selected Node on the Pod

Once a node is chosen, the scheduler sends a bind operation through the API server. The Pod is updated with target node information, typically reflected in `spec.nodeName`. From that moment on, the kubelet on the chosen node recognizes the Pod as part of its execution responsibilities.

```mermaid
flowchart TD
    A[Pod without a node] --> B[Scheduling queue]
    B --> C[Filter: exclude ineligible nodes]
    C --> D{Suitable nodes remain?}
    D -->|No| E[Wait and retry when conditions change]
    E --> B
    D -->|Yes| F[Score: rank nodes]
    F --> G[Select node]
    G --> H[Bind via API server]
    H --> I[Pod has nodeName]
    I --> J[Kubelet on node accepts Pod]
```

The scheduler can use additional extension points such as reserve, permit, pre-bind, and post-bind to coordinate with plugins. In some cases it may also trigger preemption if policy allows. Beginners should firmly grasp the core loop: queue, filter nodes, score, select node, and bind.

## 5. Kubelet and Container Runtime Launch the Pod

After a Pod is bound to a node, the **kubelet** on that node watches the Pod via the API server. The kubelet is the agent responsible for ensuring Pods assigned to its node run according to their Pod specification. The kubelet is not the scheduler: it executes assignments already made.

To run a Pod, the kubelet must coordinate multiple components and check relevant prerequisites.

### Preparing Volumes and Configuration

If a Pod uses persistent volumes, attachment and mounting may involve storage controllers and CSI drivers. Control-plane logic may attach the volume to the node; the CSI node plugin handles staging or publishing the volume to the path used by the Pod. For ephemeral or projected volumes, the kubelet prepares the data using the corresponding mechanism.

ConfigMaps and Secrets are delivered as environment variables or mounted files as declared. The kubelet must be able to fetch the required data and satisfy access permission requirements. If a volume is not ready or fails to mount, the Pod cannot yet start its containers.

### Creating the Pod Sandbox and Configuring Networking

Containers in the same Pod share a network namespace and can communicate over `localhost`. The container runtime creates a sandbox environment for the Pod. In typical Kubernetes setups, the runtime coordinates with a **Container Network Interface (CNI)** plugin to set up network interfaces, IP addresses, and routes required by the Pod.

Kubernetes does not mandate a single network implementation. The installed CNI plugin determines how IPs are allocated, traffic is routed, and network policies are enforced. Therefore, a Pod may already be bound to a node by the scheduler yet fail to become ready if sandbox or network setup fails.

### Pulling Images and Creating Containers

The kubelet communicates with the container runtime via the **Container Runtime Interface (CRI)**. The runtime may be containerd, CRI-O, or another CRI-compatible runtime. Depending on image availability on the node and `imagePullPolicy`, the runtime pulls the image from a registry or reuses a cached image.

Once the Pod environment and required dependencies are ready, the runtime creates and starts containers according to the Pod specification: command, arguments, environment, volume mounts, ports, security context, and related settings.

The kubelet monitors container lifecycles and enforces restart policies. If a container process exits and policy permits restarting, the kubelet instructs the runtime to do so. If a Pod is deleted or changes through workload lifecycle actions, the kubelet coordinates stopping containers and releasing associated resources.

### Readiness and Liveness

A running container does not mean the Pod is ready to receive traffic. `readinessProbe` checks whether a container can serve requests; its outcome governs the Pod's Ready condition and inclusion in Service serving endpoints. `livenessProbe` detects hung processes or unhealthy conditions so the kubelet can restart the container. `startupProbe` can give slow-starting applications time to initialize before other probes take effect.

Probes must accurately reflect application capabilities. If readiness is overly strict, the Pod may receive no traffic even though the app works; if liveness checks a temporarily failing external dependency, the container may restart unnecessarily in a loop.

## 6. Status Is Reported Back and Reconciliation Continues

The kubelet sends Pod and node status updates back to the API server. Status may include Pod phase, Ready condition, individual container states, restart counts, and reasons for waiting or failure. Nodes also send heartbeats and health status so the control plane knows whether the node remains active.

Other controllers continue watching this data. For example:

- The ReplicaSet controller checks existing Pod counts to maintain replicas.
- The Deployment controller tracks rollout progress and ReplicaSet status.
- The EndpointSlice controller updates endpoint lists based on matching Pods and readiness conditions.
- The Node controller monitors node conditions and reacts when a node loses heartbeats according to cluster policies.

Thus, reported status does more than populate `kubectl get` output. It serves as input for ongoing control decisions. If a Pod is deleted, the ReplicaSet controller can create a replacement Pod. The new Pod goes through the scheduler and kubelet just like the original flow.

Key states to distinguish:

| State / Symptom | Meaning | Next Step to Check |
|---|---|---|
| Deployment object created | API server accepted and stored the declaration | ReplicaSet and Deployment events |
| Pod `Pending` | Pod created but waiting; may be unscheduled or bound to a node while preparing the environment | `spec.nodeName`, Events, resources, volumes, images, and networking |
| Pod has a node but containers not running | Scheduler bound the Pod; node is preparing or failing execution | Kubelet events, volumes, CNI, image pull, and runtime |
| Pod `Running` but not `Ready` | Container is running or starting but has not met readiness conditions | Readiness probe, logs, and application dependencies |
| Container shows `CrashLoopBackOff` | Container repeatedly exits and restarts with backoff; this is a container waiting state, not a Pod phase | Exit code, previous run logs, configuration, and liveness probe |
| Pod `Ready` | Pod passes current readiness checks | Service, EndpointSlice, and traffic path |

`Running` is a Pod phase, whereas `Ready` is a condition. The two concepts are not synonymous. A Pod can be in the `Running` phase while still unready and therefore excluded from Service endpoints in standard configurations.

## 7. Practical Example: Tracing a Deployment from Declaration to Node

Suppose we need to run two replicas of the `catalog` service. The following manifest describes a Deployment with image, port, resources, and a readiness probe:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: 1
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
```

Apply the declaration:

```bash
kubectl apply -f catalog.yaml
```

Inspect created objects and rollout progress:

```bash
kubectl get deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
kubectl rollout status deployment/catalog
```

The `-o wide` flag displays the node assigned to each Pod. If a Pod is not running, check details and events:

```bash
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
```

Once the Pod is running, inspect container logs:

```bash
kubectl logs <pod-name> -c catalog
```

If a container restarted and you need logs from the previous run:

```bash
kubectl logs <pod-name> -c catalog --previous
```

These commands help identify where the Pod sits in the flow:

- No Deployment: check namespace, resource name, permissions, and `kubectl apply` output.
- Deployment exists but no ReplicaSet or Pods: inspect Deployment status and Events; check controller manager and relevant admission/policies.
- Pods exist without an assigned node: inspect Events to see whether the scheduler cannot find a matching node or resource constraints apply.
- Pod has a node but containers fail to start: inspect kubelet events, volumes, CNI, registry, and container runtime.
- Container is running but Pod is not Ready: inspect readiness probe, logs, and dependencies the app needs to serve.

## 8. Distinguishing Components by Responsibility

| Component | Location | Primary Responsibility in the Flow |
|---|---|---|
| `kubectl` or CI/CD client | Outside cluster | Submits declarations and queries status via the API |
| kube-apiserver | Control plane | Exposes API, handles authn/authz, admission, validation, and state access |
| etcd | Control plane | Stores persistent cluster data |
| kube-controller-manager | Control plane | Runs controllers such as Deployment, ReplicaSet, and Node controllers |
| kube-scheduler | Control plane | Selects nodes and binds unassigned Pods |
| kubelet | Every node | Watches assigned Pods, coordinates container creation/execution, and reports status |
| Container runtime | Every node | Creates sandboxes, pulls images, and manages containers via CRI |
| CNI plugin | Node/cluster network | Sets up Pod network connectivity per cluster implementation |
| CSI driver | Storage layer | Supports attaching, mounting, and provisioning volumes for Pods |

`kube-proxy` or an alternative dataplane typically implements traffic forwarding paths for Services. It is neither a scheduler nor a container creator. Similarly, CNI and CSI handle specialized steps during Pod environment setup and do not replace the API server or controllers.

## 9. Common Failure Points Along the Flow

An effective troubleshooting method is to identify the last completed stage and the next stage that is blocked. The symptoms below help narrow the investigation scope:

| Symptom | Stage Likely Having Issues | Signals to Look For |
|---|---|---|
| `kubectl apply` returns Forbidden | Authorization | Client identity and RBAC roles/bindings |
| Admission webhook rejects request | Admission control | Error message, policy, and webhook health |
| Deployment exists but no Pods | Controller/reconciliation | Events, ReplicaSet, controller manager, and quotas |
| Pod Pending, no node assigned | Scheduling | Insufficient CPU/memory, taints, affinity, PVCs, or topology constraints |
| Pod has a node but reports `ImagePullBackOff` | Kubelet/runtime and registry | Image name/tag, pull secrets, permissions, and registry connectivity |
| Pod reports volume mount error | Storage/CSI | PVC/PV, attach, mount, permissions, and CSI driver logs |
| Pod sandbox or network setup fails | Runtime/CNI | Runtime logs, CNI config, IPAM, and node connectivity |
| Container exits repeatedly | Application/runtime | Exit code, command, environment, logs, and probes |
| Pod Running but not Ready | Readiness and application | Probe path/port, startup duration, dependencies, and logs |

Symptoms are starting clues, not final conclusions. A lower-layer failure can surface as a higher-layer symptom. For example, CNI failing to allocate an IP can prevent Pod sandbox completion; the kubelet cannot start the container; and the user ultimately sees an unready Pod.

## 10. Operational Principles to Remember

- **The API server is the central communication point.** Clients and controllers use the API to read or mutate state; never modify etcd directly in normal operations.
- **Accepting a declaration does not mean the workload is running.** A successful API response confirms the object was accepted and persisted; scheduling and execution still follow afterward.
- **Controllers create objects, the scheduler assigns nodes, the kubelet executes.** These three responsibilities are separate and coordinate via the API server.
- **The scheduler selects nodes by constraints and policies.** Requests, affinity, taints/tolerations, topology, and volumes can affect placement; CPU/memory limits do not replace requests in scheduling resource calculations.
- **Nodes turn Pod specifications into actual processes.** The kubelet coordinates runtime, networking, and storage; an already-bound Pod can still fail during preparation.
- **Actual state flows back to the control plane.** Controllers use updated information to continue reconciliation, self-healing, and progress tracking.
- **Observe stage by stage.** Use status, Events, logs, and node details to locate the blocked stage instead of looking only at Pod phase.

Understanding the flow from API to node allows operators to explain why a valid manifest has not yet produced a ready application, locate the exact component to inspect, and understand how Kubernetes maintains workloads toward desired state.
