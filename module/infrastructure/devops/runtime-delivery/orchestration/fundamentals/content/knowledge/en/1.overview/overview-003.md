# Concept Map: Cluster, Node, Workload, Replica, Scheduler, and Controller

## Why Is a Concept Map Needed?

A single container can run fine on a personal computer, but a real-world system often needs multiple containers, multiple replicas, multiple machines, and the ability to continue serving when a component fails. In that situation, an orchestration layer is needed to decide which workloads must run, where they run, how many replicas exist, and what to do when the actual state drifts from the desired state.

Kubernetes is a popular container orchestration platform. Kubernetes provides declarative objects to describe the desired state, and components in the cluster coordinate to bring the system to that state. To understand features like rollouts, self-healing, autoscaling, or troubleshooting, it is first necessary to distinguish six foundational concepts:

- **Cluster:** the entire Kubernetes environment, consisting of the control plane and nodes.
- **Node:** a machine participating in the cluster and providing resources to run Pods.
- **Workload:** an object describing how to create and manage Pods serving a task.
- **Replica:** one Pod belonging to the same workload as other Pods, performing the same role.
- **Scheduler:** the component that selects a suitable node for an unassigned Pod.
- **Controller:** the component that continuously compares the desired state with the observed state and makes changes to bring the two states closer together.

These concepts are closely related but do not replace one another. Workloads describe what needs to be maintained; controllers realize that requirement; the scheduler chooses where Pods run; and kubelet on the node coordinates with the container runtime to start containers.

## 1. Cluster: The Overall Orchestration Environment

A **Kubernetes cluster** is a collection of control components and nodes running applications. The cluster provides a shared management plane: operators send requests to the Kubernetes API, while internal components coordinate to fulfill those requests on suitable machines.

A cluster is typically viewed through two groups of components:

| Group | Role | Typical components |
|---|---|---|
| Control plane | Stores cluster state, receives requests, and coordinates operations | `kube-apiserver`, `etcd`, `kube-scheduler`, `kube-controller-manager` |
| Worker nodes | Provides CPU, memory, networking, and environment to run Pods | `kubelet`, container runtime, node networking components |

Key control plane components:

- **kube-apiserver** exposes the Kubernetes API. `kubectl` commands, controllers, and other components read or modify cluster objects through the API server.
- **etcd** stores cluster state data as key-value pairs. The API server is the access interface used by Kubernetes components; normal applications should not access etcd directly.
- **kube-scheduler** watches for Pods not yet assigned to a node and decides the target node for each Pod.
- **kube-controller-manager** runs multiple built-in controllers, each responsible for a type of state or resource.

On a worker node, **kubelet** receives information about Pods assigned to that node and coordinates with the container runtime to ensure the corresponding containers are running. The runtime is responsible for pulling images when needed and creating, running, and stopping containers. Pod and Service networking also depend on network plugins and cluster dataplane components.

The diagram below shows the general flow, not an absolute synchronous order of every operation:

```mermaid
flowchart TB
    U[Operator or CI/CD] -->|Declares desired state| API[kube-apiserver]
    API <--> DB[(etcd)]
    API --> C[Controllers]
    API --> S[kube-scheduler]
    C -->|Creates or updates Pods| API
    S -->|Binds Pod to node| API
    API -->|Assigned Pod details| K[kubelet on node]
    K --> R[Container runtime]
    R --> P[Containers in Pod]
```

The key point to remember is that the cluster manages state system-wide, while running containers happens on individual nodes. A cluster may have one or more control plane nodes and multiple worker nodes; the exact deployment depends on availability requirements, scale, and the Kubernetes offering used.

## 2. Node: Where Pods Are Executed

A **Node** is a physical or virtual machine registered with the cluster. Each node has finite resource capacity, such as CPU count, memory, and ability to provide storage or networking resources. The scheduler uses resource information and Pod constraints to evaluate which nodes can accept a Pod.

Kubernetes represents a node using the `Node` object. Common pieces of information include:

- **Capacity:** total resource capacity advertised by the node.
- **Allocatable:** portion of node resources available for Pods after reserving room for the system and required processes.
- **Conditions:** health status, for example whether the node is ready or experiencing memory pressure.
- **Labels:** tags used to select nodes by attributes such as zone, hardware type, or operational group.
- **Taints:** markers restricting Pod placement onto the node; a Pod needs a matching toleration to be considered for running there.

A Pod is assigned to a node during scheduling. Once assigned, the kubelet on that node is responsible for monitoring and executing the Pod. If a node loses connectivity or transitions to an unready state, the control plane can mark the node as unhealthy; workload controllers and related mechanisms handle maintaining or recreating Pods according to the workload policy.

A node should not be confused with an application instance. A node provides resources; a single node can run multiple Pods belonging to multiple different workloads, provided resource limits and relevant constraints are met.

## 3. Pod and Workload: Execution Unit and Management Object

In Kubernetes, a **Pod** is the smallest schedulable unit. A Pod contains one or more tightly coupled containers sharing certain resources such as IP address and network namespace, and may also share volumes. The common pattern is one primary application container per Pod; helper containers such as sidecars can be placed in the same Pod when they need to share lifecycle or resources.

A Pod has its own lifecycle. When a Pod is deleted and recreated, the new Pod may receive a different UID and IP address. Therefore, a Pod is generally not treated as a server with a fixed identity for other components to connect to directly over the long term.

A **Workload** is a higher-level object describing how Kubernetes creates and manages Pods. Operators typically declare workloads rather than creating individual Pods directly. Common workload types include:

| Workload type | How it manages Pods | Typical use cases |
|---|---|---|
| `Deployment` | Maintains a set of stateless Pods via a ReplicaSet; supports version updates and rollbacks | Web APIs, frontends, stateless services |
| `StatefulSet` | Manages Pods with stable identities and ordering; often paired with dedicated volumes per Pod | Databases or systems requiring stable identity |
| `DaemonSet` | Ensures Pods run on matching nodes as configured | Monitoring agents, log collectors, or node plugins |
| `Job` | Creates Pods to complete a finite task | One-off data processing jobs |
| `CronJob` | Creates Jobs on a schedule | Periodic backups, hourly data aggregation |

Different workloads have different policies for Pod identity, ordering, count, and lifecycle. Choosing the right workload type helps Kubernetes apply management mechanisms suited to the application's characteristics.

## 4. Replica: Number of Pod Copies to Maintain

For an application requiring continuous service, running a single Pod creates a single point of failure. Deployment workloads typically declare the desired number of Pods via `spec.replicas`. Each Pod is created from the same Pod template and generally serves the same role.

For example, if a Deployment declares three replicas, the goal is to maintain three Pods matching the Deployment's selector and template. Actual state may temporarily differ from three during rollouts, node failures, or while controllers are processing changes. Controllers continue reconciling and bringing the Pod count toward the target when conditions allow.

Distinguish three commonly observed numbers:

- **Desired replicas:** number of copies requested in configuration.
- **Current replicas:** number of existing Pods currently managed by the workload.
- **Ready replicas:** number of Pods ready to receive traffic according to readiness probes and related state.

These three numbers are not necessarily equal at all times. For instance, `desired=3`, `current=3`, `ready=2` means three Pods exist, but only two Pods are ready to serve. If a Pod fails and is replaced, the current or ready count may fluctuate during the transition.

In a Deployment, a **ReplicaSet** is the object directly maintaining the Pod count matching the selector and template. Deployment manages ReplicaSets to perform rollouts, keep revision history, and support rollbacks. Thus, when saying "the Deployment has three replicas," we usually mean three Pods managed by the Deployment's ReplicaSet.

A replica here refers to a copy of a **Pod**, not synonymous with container count. One Pod can hold multiple containers; if a Deployment has three replicas and each Pod contains two containers, the workload has three Pods, totaling six application/helper containers under that configuration.

Kubernetes does not by default guarantee all replicas sit on different nodes. To increase fault tolerance, operators can use pod anti-affinity or topology spread constraints to distribute replicas across appropriate nodes, zones, or failure domains.

## 5. Scheduler: Selecting a Node for a Pod

**kube-scheduler** is responsible for choosing a node for Pods without a target node. The scheduler watches Pods awaiting scheduling, evaluates available nodes, and records the binding decision assigning a Pod to a node via the Kubernetes API.

The scheduling process can be understood in two phases:

1. **Filtering:** eliminates nodes that do not satisfy mandatory conditions. For example, nodes lacking sufficient CPU or memory per `requests`, not matching `nodeSelector` or node affinity, not meeting taint/toleration requirements, or incompatible with volume constraints.
2. **Scoring:** scores remaining nodes according to configured scheduling policies and plugins, then selects the highest-scoring suitable node.

Factors commonly influencing the decision include:

- `resources.requests.cpu` and `resources.requests.memory` of containers in the Pod;
- node labels, `nodeSelector`, and node affinity;
- taints on nodes and tolerations on Pods;
- pod affinity, pod anti-affinity, and topology spread constraints;
- volume attachment requirements or other scheduling policies.

`requests` directly impact assessing whether a node can accept the Pod. `limits` specify the maximum resources a container is allowed to use via runtime and operating system enforcement; `limits` should not be treated as capacity reserved for the Pod when the scheduler picks a node.

The scheduler **does not start containers itself**. The scheduler only decides which node a Pod is assigned to. After the decision is recorded, kubelet on that node takes responsibility for executing the Pod via the container runtime. If no suitable node exists, the Pod may remain in `Pending` state; Pod events usually explain why, such as insufficient resources or unsatisfied constraints.

## 6. Controller: Maintaining the Desired State

A **Controller** is a control loop. It reads the desired state from objects in the API, observes the current state, compares the two states, and sends change requests if needed. The loop keeps running to handle new changes or emerging failures.

For example, with a Deployment having `replicas: 3`:

- If only two matching Pods exist, the relevant controller creates an additional Pod to reach three.
- If four matching Pods exist, the controller adjusts to bring the count back to the target.
- If a Pod is deleted or no longer exists, the controller detects the discrepancy and requests a replacement Pod.
- When the Pod template changes, the Deployment controller creates or updates a ReplicaSet to perform a rollout according to the configured strategy.

Some common controllers:

| Controller | Primary responsibility |
|---|---|
| Deployment controller | Coordinates ReplicaSets and rollout progress of a Deployment |
| ReplicaSet controller | Maintains the number of Pods matching the selector and desired replica count |
| StatefulSet controller | Maintains Pods according to StatefulSet identity and ordering |
| DaemonSet controller | Maintains Pods on nodes within the DaemonSet's scope |
| Job controller | Monitors Pods and completion status of a Job |
| Node controller | Monitors node health and updates related statuses |

Controllers generally operate on a **reconciliation** model (reconciling and converging), rather than executing a one-off command sequence and exiting. Therefore, cluster state may take some time to converge after an operator updates configuration. Controllers can also retry when operations fail. Operators should describe the final desired state and observe convergence progress, rather than assuming an update command makes every component change simultaneously.

## 7. Putting the Concepts Together into a Workflow

Suppose a web service needs to run with three Pods:

1. The operator declares a Deployment with `replicas: 3` and a Pod template describing the image, ports, resources, and container configuration.
2. The API server validates and accepts the object; cluster state is stored in etcd.
3. The Deployment controller recognizes the new Deployment and creates a corresponding ReplicaSet.
4. The ReplicaSet controller creates Pods to reach the desired count.
5. The scheduler picks a suitable node for each unassigned Pod and records the result.
6. Kubelet on each selected node receives the Pod and instructs the container runtime to create and run the containers.
7. Pod status is updated. Once a Pod passes readiness conditions, it can be included in the serving endpoints of a matching Service.
8. If a Pod is lost, the controller observes the actual replica count is below the target and requests a replacement Pod. The new Pod is assigned a node by the scheduler and executed by kubelet following the same process.

Relationship diagram of objects and components:

```mermaid
flowchart TD
    D[Deployment<br/>replicas = 3] -->|manages| RS[ReplicaSet]
    RS -->|maintains count| P1[Pod replica 1]
    RS --> P2[Pod replica 2]
    RS --> P3[Pod replica 3]
    S[kube-scheduler] -->|selects node for unassigned Pod| N1[Node A]
    S --> N2[Node B]
    S --> N3[Node C]
    P1 --> N1
    P2 --> N2
    P3 --> N3
    N1 --> K1[kubelet + runtime]
    N2 --> K2[kubelet + runtime]
    N3 --> K3[kubelet + runtime]
```

The diagram illustrates one possible distribution. In practice, the scheduler can place multiple Pods on the same node if resources and constraints allow. To distribute replicas across failure domains, corresponding policies must be declared.

A minimal Deployment illustrating a three-replica configuration:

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
          image: nginx:stable
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
```

In the example, the Deployment describes three desired Pods. The selector identifies Pods belonging to the ReplicaSet; the template is the blueprint for creating Pods; `requests` provides resource information to the scheduler. The YAML file does not specify a particular node because node selection is the scheduler's responsibility. In real deployments, images should be clearly versioned and can be pinned by digest to improve reproducibility.

For other applications to access Pods reliably, a **Service** is usually created with a selector matching the Pod labels. The Service provides a stable logical address and an endpoint set updated according to Pod status. In-cluster DNS helps workloads locate the Service by name. Consequently, clients do not need to store individual Pod IP addresses, which can change when Pods are recreated.

## 8. Clarifying Easily Confused Responsibilities

| Component or concept | Question it answers | Responsibilities that do not belong to it |
|---|---|---|
| Cluster | What comprises the entire orchestration environment? | Not a single machine running one container |
| Node | Which machine executes the Pod? | Does not decide the desired replica count of a workload |
| Workload | Under what policy should Pods be managed? | Does not directly run containers on a machine |
| Replica | How many Pods perform the same role? | Does not mean each replica contains only one container |
| Scheduler | Which node will an unassigned Pod run on? | Does not create containers or maintain replica counts |
| Controller | How must actual state change to match desired state? | Does not directly execute containers on a node |
| Kubelet and runtime | How is a Pod executed on a node? | Does not decide Deployment-level replica policies |

A useful mnemonic is: **workload describes the goal, controller maintains the goal, scheduler picks where to run, kubelet and runtime execute on the node**. The cluster is the scope encompassing the entire process.

## 9. Using the Map to Read Status and Diagnose Issues

When a workload does not behave as expected, identify which layer has the issue before modifying configuration:

| Symptom | Layer to inspect first | Diagnostic questions |
|---|---|---|
| Pod in `Pending` | Scheduler, nodes, resources, and volumes | Is there a node satisfying `requests`, selectors, taints/tolerations, and volume requirements? |
| Pod assigned to node but container not running | Kubelet, runtime, image, and Pod config | Can the node pull the image and start the container? What errors do Pod events report? |
| Pod running but not `Ready` | Application and readiness probe | Is the application ready to receive requests? Are probe path and port correct? |
| Pod count lower than `spec.replicas` | Workload controller and ReplicaSet | Is the controller creating Pods? Are there quotas, admission errors, or resource shortages? |
| Pods repeatedly recreated | Pod lifecycle and application | Are Pods being deleted, nodes failing, or containers exiting/crashing? What are the causes in events and logs? |
| Pod `Ready` but clients cannot reach it | Service, selector, endpoints, and networking | Does the Service select the right Pod labels and have ready endpoints? |

Some useful status-inspection commands:

```bash
# View workloads and replica counts
kubectl get deployments
kubectl get replicasets

# View Pods, running nodes, and status
kubectl get pods -o wide
kubectl get nodes

# Read events and details of a Pod
kubectl describe pod <pod-name>

# View logs of a container in a Pod
kubectl logs <pod-name>

# Check Service and endpoints
kubectl get services
kubectl get endpointslices
```

Start from the highest-level object showing abnormal signs, then trace ownership relationships and events down through ReplicaSet, Pod, node, and container. For example, if a Deployment requests three replicas but only two Pods are Ready, inspect the ReplicaSet and Pods first; if a Pod is Pending, read events to see why the scheduler cannot find a node. Tracing relationships this way avoids randomly changing multiple configuration layers at once.

## 10. Check Your Understanding

1. A cluster has three nodes and a Deployment requests five replicas. Can multiple Pods reside on the same node? **Yes.** The scheduler can place multiple Pods on one node if resources and constraints allow.
2. Once the scheduler has assigned a Pod to a node, which component starts the container? **Kubelet on the node coordinating with the container runtime.**
3. If a Pod is deleted while the Deployment still requires three replicas, which component detects this and requests a replacement Pod? **The relevant workload controllers, specifically the ReplicaSet controller under the Deployment.**
4. What does `desired=3`, `current=3`, `ready=2` mean? **Three Pods exist, but only two Pods are ready to serve.**
5. Can you rely solely on replica count to conclude the application is always available? **No.** You must inspect Ready status, application health, Service endpoints, resources, and the fault tolerance of Pod placement.

Once you grasp the relationships among cluster, node, workload, replica, scheduler, and controller, you can read Kubernetes objects as a coordinated system: configuration declares the goal, controllers maintain counts and lifecycles, the scheduler picks nodes, and kubelet executes Pods. This forms the foundation for learning deeper topics such as rollouts, self-healing, discovery, storage, autoscaling, access control, and cluster troubleshooting.
