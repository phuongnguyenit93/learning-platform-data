# Distinguishing Scheduling, Execution, and Workload Lifecycle Control

In a Kubernetes cluster, running a workload is the result of collaboration among multiple components. One component decides which node a Pod will run on, another prepares and launches containers on that node, and others continuously reconcile actual state against desired state. These three areas of work are closely linked yet carry distinct responsibilities: **scheduling**, **execution**, and **lifecycle control**.

Distinguishing these three responsibilities helps operators understand why a Pod can be assigned to a node without running yet, why a container can be running while the application is not ready for traffic, or why a deleted Pod gets recreated. This forms the foundation for rollouts, self-healing, autoscaling, and troubleshooting in container orchestration.

## Workloads, Pods, and Nodes

In Kubernetes, users typically declare a workload object instead of creating and managing individual containers directly. Common workload objects include:

| Object | Purpose |
| --- | --- |
| `Deployment` | Manages stateless applications, replica counts, and version updates |
| `StatefulSet` | Manages Pods requiring stable identities or bound to stable storage |
| `DaemonSet` | Ensures a Pod runs on eligible nodes |
| `Job` | Runs a finite task to completion |
| `CronJob` | Creates Jobs on a schedule |

Workload controllers create and manage Pods according to their declarations. **A Pod is the smallest unit scheduled by Kubernetes.** A Pod may contain one or more tightly coupled containers; containers in the same Pod share a network namespace and can share volumes. Consequently, containers within a Pod are always placed on the same node.

**A Node** is a physical or virtual machine participating in the cluster. Each node runs kubelet and a container runtime to accept, prepare, and run assigned Pods. A cluster typically has control plane components coordinating overall state and nodes providing execution resources.

## Three Responsibilities in an Orchestration Workflow

| Responsibility | Primary Question | Representative Components | Direct Outcome |
| --- | --- | --- | --- |
| Scheduling | Which node should the Pod run on? | `kube-scheduler` | The Pod is bound to a node |
| Execution | How is the Pod run on the chosen node? | `kubelet`, container runtime, network and storage plugins | Containers are created, started, and monitored |
| Lifecycle control | How should the cluster create, maintain, replace, or terminate the workload? | Controllers such as Deployment, ReplicaSet, StatefulSet, Job | Actual state is driven toward desired state |

Scheduling does not start application processes. Execution does not re-decide Pod placement across the cluster. Controllers manage desired state and react to changes, but do not directly run application code inside containers.

## Workflow from Declaration to Running Workload

Suppose an operator creates a Deployment with three replicas. The general workflow proceeds as follows:

1. The user submits a manifest via `kubectl` to the Kubernetes API server. The API server validates the request and stores the desired object in the cluster state store.
2. The Deployment controller observes the new Deployment and creates or updates a ReplicaSet. The ReplicaSet creates Pods to match the declared replica count.
3. New unscheduled Pods enter the scheduling queue. The scheduler selects a suitable node for each Pod and records the node binding via the API server.
4. Kubelet on the chosen node detects the Pod assigned to its node. Kubelet coordinates volume preparation, pulls images if needed, and instructs the container runtime to create and start the containers.
5. Kubelet monitors containers, runs probes, and reports Pod status back to the API server. Controllers continue observing state to adjust the workload if discrepancies arise.

```mermaid
sequenceDiagram
    participant U as Operator
    participant A as API server
    participant C as Workload controller
    participant S as Scheduler
    participant K as Kubelet on node
    participant R as Container runtime
    U->>A: Create Deployment
    A->>C: Notify of new state
    C->>A: Create ReplicaSet and Pods
    A->>S: Unscheduled Pods
    S->>A: Bind Pod to suitable node
    A->>K: Pod assigned to node
    K->>R: Create and start container
    R-->>K: Container status
    K->>A: Update Pod status
    A-->>C: Actual state changed
    C->>A: Reconcile toward desired state
```

The diagram illustrates the main flow of responsibilities. In a real cluster, components operate asynchronously and continuously watch the API; they do not necessarily execute in a single synchronous sequence like a sequential program.

## 1. Scheduling: Choosing a Node for a Pod

`kube-scheduler` watches unscheduled Pods. For each Pod, the scheduler finds nodes that satisfy requirements and selects the best fit according to scheduling policies.

The process is commonly described in two phases:

- **Filter:** eliminates nodes that do not meet mandatory requirements. For example, a node lacks sufficient CPU or memory for resource requests, fails to match `nodeSelector` or node affinity, has a taint without a matching toleration on the Pod, or fails volume constraints.
- **Score:** ranks the remaining nodes using criteria such as resource balance, affinity, and topology. The scheduler selects the highest-scoring node among the candidates.

After selecting a node, the scheduler performs a bind operation to record the target node for the Pod. This completes the **placement decision**; kubelet is the component that actually runs the Pod on that node.

### Data That Influences Scheduling Decisions

| Declaration or Constraint | Impact on Scheduling |
| --- | --- |
| `resources.requests.cpu` and `resources.requests.memory` | Tells the scheduler how much resource capacity to reserve on a node |
| `nodeSelector`, node affinity | Restricts or prefers sets of nodes based on labels |
| Taints and tolerations | Prevents Pods from landing on tainted nodes unless the Pod has a matching toleration |
| Pod affinity and anti-affinity | Co-locates or separates Pods based on labels and topology |
| Topology spread constraints | Distributes Pods across zones or nodes according to balance rules |
| PersistentVolume constraints | Can restrict which nodes or zones a Pod can use a volume from |

The scheduler primarily uses **requests** to evaluate resource capacity. `limits` set runtime usage caps for containers; they do not substitute for requests in Pod placement calculations. If no node satisfies all constraints, the Pod remains unscheduled and typically emits a `FailedScheduling` event explaining why.

Once a Pod is bound to a node, the scheduler does not automatically move that Pod to another node simply because another node later becomes more suitable. If a Pod needs to run on a different node, the old Pod must generally terminate or be replaced; the controller creates a new Pod and the scheduler schedules that new Pod. A Pod is not a live process that migrates intact from one node to another.

## 2. Execution: Running a Pod on a Node

Once a Pod is assigned to a node, kubelet on that node is responsible for turning the Pod specification into running containers. Kubelet watches the API server for Pods assigned to its node and coordinates with node-level components.

Typical tasks include:

1. Preparing the Pod environment and required resources, including referenced configs, Secrets, and volumes.
2. Instructing the container runtime to pull images if not already cached, then creating and starting containers via the Container Runtime Interface (CRI). Common runtimes include containerd and CRI-O.
3. Coordinating with a CNI network plugin to configure Pod networking and with the appropriate storage component to attach and mount volumes.
4. Monitoring container status, executing declared health probes, and reporting Pod status to the API server.

Kubelet orchestrates node-level operations; the container runtime directly manages container lifecycles and processes inside containers. CNI plugins and storage components handle specialized networking and volume tasks.

### Pod Phase and Container State

Pod phase and container state describe two different levels. The main Pod phases are:

| Pod Phase | Meaning |
| --- | --- |
| `Pending` | The Pod has been accepted by the API server but has not completed setup to run; it may still be awaiting scheduling, image pulls, or resource preparation |
| `Running` | The Pod has been bound to a node, containers have been created, and at least one container is running, starting, or restarting |
| `Succeeded` | All containers have terminated successfully and will not be restarted |
| `Failed` | All containers have terminated and at least one terminated with an error |
| `Unknown` | The control plane cannot determine the Pod's state, typically because communication with the node was lost |

Meanwhile, each container can be in `Waiting`, `Running`, or `Terminated` state. For example, a Pod can remain in `Pending` phase while a container is in `Waiting` state because its image cannot be pulled. `CrashLoopBackOff` is a waiting state with an exponentially increasing backoff before the next restart after repeated failures; it is not a Pod phase.

Probes influence how kubelet handles containers and how the system assesses serving readiness:

- **Startup probe** gives slow-starting applications extra startup time; liveness and readiness probes do not run until the startup probe succeeds.
- **Liveness probe** detects when a container is no longer functioning properly; when consecutive failures exceed the threshold, kubelet restarts the container per configuration.
- **Readiness probe** indicates whether a container is ready to receive traffic. An unready Pod is excluded from corresponding serving endpoints even though its container may still be running.

Hence, `Running` does not mean the application is ready to serve. Diagnostics should inspect Pod phase, individual container states, the `Ready` condition, and probe results together.

## 3. Lifecycle Control: Maintaining Desired State

Kubernetes uses controllers to continuously reconcile actual state with the desired state declared in the API. A controller watches resources, calculates needed changes, and submits update requests through the API server. This process is called a **reconciliation loop**.

For example, a Deployment declares `replicas: 3`. The Deployment controller manages the corresponding ReplicaSet; the ReplicaSet controller observes the current Pod count and creates or deletes Pods to keep the count at three. If a Pod is deleted, the ReplicaSet can create a replacement Pod. The new Pod still goes through the scheduler for node placement and kubelet for execution as usual.

Controllers have different lifecycle scopes:

| Controller or Workload | How Lifecycle Is Controlled |
| --- | --- |
| Deployment and ReplicaSet | Maintains desired Pod count, manages rollouts, and replaces Pods |
| StatefulSet | Manages Pods with stable identity and ordering, often paired with persistent storage |
| DaemonSet | Maintains Pods across eligible nodes as the cluster changes |
| Job | Tracks Pods executing finite work until completion criteria are met |
| CronJob | Creates Jobs on a declared schedule |
| Horizontal Pod Autoscaler (HPA) | Adjusts target replica count based on metrics and autoscaling policies |

Controllers manage **desired state**, not direct container startup. The scheduler chooses nodes for new Pods; kubelet runs Pods on the chosen nodes. This separation allows a controller to manage workloads without needing to know the details of how the runtime spawns processes.

### Self-Healing, Rollouts, and Autoscaling

- **Self-healing:** if a Pod managed by a ReplicaSet is deleted, the controller notices the Pod count is below target and creates a replacement Pod. If a node fails, marking the node unready, handling affected Pods, and creating replacement Pods depend on cluster detection mechanisms, timeouts, and policies; do not assume a new Pod appears instantaneously.
- **Rollouts:** when a Deployment's Pod template changes, the Deployment controller creates a new ReplicaSet and adjusts Pod counts between old and new versions according to the update strategy. The scheduler schedules new Pods; kubelet executes them. Rollout commands initiate or monitor the update, while controllers drive progress toward the target state.
- **Autoscaling:** HPA changes a workload's desired replica count based on metrics. Newly added Pods still pass through the scheduler and kubelet. Cluster Autoscaler, if installed and configured, can adjust node counts when Pods cannot be scheduled due to insufficient resources. HPA and Cluster Autoscaler operate at two different levels.

### Pod Termination

When a Pod is deleted, the API server records the deletion request and the termination start time. Kubelet on the node runs the container shutdown sequence: executing any configured `preStop` hook, sending `SIGTERM`, waiting for the grace period, and sending `SIGKILL` if the process has not exited. Resources bound to the Pod are then reclaimed accordingly. Endpoint and status updates proceed through cluster control components and can occur concurrently with container termination.

During termination, the CLI typically displays `Terminating`. This indicates the Pod is being deleted; it is not an official Pod phase. If the Pod belongs to a workload controller, the controller may create a replacement Pod depending on desired state and workload policy.

## Example: Reading a Deployment Through Three Responsibilities

The following manifest declares three replicas of a web application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
```

You can read the manifest by responsibility:

1. **Lifecycle control:** `replicas: 3` tells the Deployment to maintain three Pods. The selector and labels identify Pods belonging to the Deployment.
2. **Scheduling:** each Pod needs a node with sufficient resources for its requests and satisfying cluster constraints. The scheduler decides the node for each Pod.
3. **Execution:** kubelet on each node pulls the image, creates the container, and runs the readiness probe. The container may be running yet not considered ready if the probe has not passed.

If you need to scale the application to five replicas, you change `replicas` to `5`. The controller creates additional Pods; the scheduler picks nodes; kubelet executes them. No single component performs all three responsibilities.

## Troubleshooting by Responsibility Layer

When a workload does not behave as expected, identify which step in the pipeline has not completed before changing configuration.

| Symptom | Layer to Check First | Useful Signals and Commands |
| --- | --- | --- |
| Pod is `Pending` with no node assigned | Scheduling | `kubectl describe pod <pod>`; look for `FailedScheduling` events such as insufficient CPU/memory, taints, or volume constraints |
| Pod has a node assigned, but image cannot be pulled | Execution | Check `ImagePullBackOff`, image name, registry, `imagePullSecret`, and events in `kubectl describe pod` |
| Container cannot be created or volume mount fails | Execution | Inspect Pod events, PVC/PV, volume permissions, and kubelet/runtime logs on the node if accessible |
| Container keeps restarting | Execution and app configuration | Use `kubectl logs <pod> --previous`, `kubectl describe pod <pod>`; inspect application errors, probes, and resource limits |
| Container is running, but Pod is not `Ready` | Execution and readiness | Check readiness probes, endpoints, and application status; do not assume the application is serving solely from phase `Running` |
| Deployment has fewer Pods than desired replicas | Lifecycle control | Inspect `kubectl get deployment,replicaset,pods`, events, and rollout status |
| Pod is replaced after a node fails | Lifecycle control and node status | Check `kubectl get nodes`, node conditions, and newly created Pods; verify new Pods are scheduled and ready |

A common set of commands to inspect overall state:

```bash
kubectl get deployments,replicasets,pods -o wide
kubectl get nodes
kubectl get events --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name>
kubectl logs <pod-name> --all-containers=true
kubectl rollout status deployment/<deployment-name>
```

Read events and statuses first, then select the layer to investigate deeper. For example, editing a readiness probe will not fix a `FailedScheduling` error; increasing replicas will not make a mistyped image name pull successfully.

## Common Misconceptions

- **A scheduled Pod means the container is running:** false. The scheduler only binds a node; kubelet still has to prepare resources and start the container.
- **A Pod in `Running` phase means the application is ready:** false. Check the `Ready` condition and readiness probes.
- **The scheduler automatically replaces Pods when a node fails:** false. The scheduler schedules unscheduled Pods; controllers manage counts and create replacement Pods when needed.
- **Kubelet manages a Deployment's replica count:** false. Controllers manage Pod counts; kubelet manages execution of Pods assigned to its node.
- **A Pod can migrate between nodes like a running process:** false. A scheduled Pod is typically recreated on another node through the workload's lifecycle.
- **HPA adds nodes automatically:** false. HPA adjusts Pod counts; scaling nodes is the responsibility of Cluster Autoscaler or corresponding infrastructure.

## Self-Check

**Scenario 1:** A new Pod is `Pending` and events show `0/4 nodes are available: Insufficient cpu`. Which responsibility does this issue belong to?

**Scenario 2:** A Pod already has a `NODE`, but its container is in `ImagePullBackOff`. Which component is responsible for executing the Pod, and what should you check?

**Scenario 3:** A Deployment declares three replicas. One Pod is deleted, and a new Pod appears with a different name and UID. Why must the new Pod be scheduled again?

Suggested answers:

1. This is a scheduling issue: no node meets the Pod's resource requests at the time the scheduler evaluates placement.
2. This is a node-level execution issue. Kubelet coordinates with the container runtime; check the image, registry, credentials, and image pull events.
3. The ReplicaSet controller detects that the Pod count is below the desired state and creates a replacement Pod. Because the new Pod has no node assigned, the scheduler must choose a node for it; kubelet then executes the Pod.

When analyzing a workload, identify in order **who decides placement**, **who runs the Pod on the node**, and **who maintains the desired state**. This separation yields a clear mental model for understanding scheduling, execution, and lifecycle control in Kubernetes.
