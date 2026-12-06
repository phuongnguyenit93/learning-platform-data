# Distinguishing the Control Plane from Worker Nodes

## How Is a Cluster Organized?

In container orchestration, a cluster is a collection of machines that together provide a workload execution environment and a unified management mechanism. A Kubernetes cluster typically has two main component groups: the **control plane** and **worker nodes**. The control plane maintains and coordinates the cluster state; worker nodes provide CPU, memory, networking, and storage to run Pods.

This division enables the system to manage multiple machines as a single platform. Operators send requests to the cluster API, control plane components decide and coordinate how to fulfill those requests, and agents on worker nodes run the assigned workloads. Both groups collaborate continuously so the actual state converges toward the desired state.

A worker node can be a physical machine or a virtual machine. A Pod is the basic workload unit scheduled by Kubernetes onto a node; a Pod can contain one or more containers sharing certain resources such as a network namespace and volumes. Nodes do not map one-to-one with containers: a single node can run many Pods, depending on available resources and scheduling constraints.

## The Control Plane

The control plane exposes the API, stores state, and runs controllers to manage resource lifecycles. In a small cluster, multiple control plane components may run together on a single machine. In production environments, they are usually deployed across multiple machines to increase availability and reduce the impact when a machine fails.

### kube-apiserver: The Cluster Gateway

`kube-apiserver` exposes the Kubernetes API. Clients such as `kubectl`, deployment pipelines, controllers, and node agents communicate with the cluster through the API server. When receiving a request, the API server performs steps such as authentication, authorization, admission control, and object validation before persisting changes.

The API server is the central communication point of the control plane. Controllers do not need direct access to the database; they read and update resources via the API. The kubelet also reports node and Pod status through the API server. This communication pattern establishes a unified interface for components across the cluster.

### etcd: The Cluster State Store

`etcd` is a distributed key-value store that holds Kubernetes configuration and persistent state, including objects such as Pods, Deployments, Secrets, ConfigMaps, and cluster information. The API server uses etcd as its storage backend. Once a change is accepted and persisted, other components can observe that change through the API.

In high-availability deployments, etcd typically runs as a cluster with an odd number of members to support quorum. An etcd cluster can continue accepting writes only when enough members remain to reach quorum. Therefore, losing connectivity to or losing too many etcd members can disrupt the ability to mutate cluster state, even while some workloads already running on worker nodes continue serving traffic.

etcd data is critical for control plane recovery. Access must be restricted, sensitive data encrypted appropriately, backups taken regularly, and recovery procedures tested. Backing up nodes or container images is no substitute for backing up etcd state.

### kube-scheduler: Selecting Nodes for Pods

`kube-scheduler` watches for Pods that have not yet been assigned to a node. For each eligible Pod, the scheduler evaluates nodes and picks one capable of meeting its requirements. The selection process generally consists of two parts: filtering out nodes that do not satisfy the conditions, then scoring the remaining nodes to select the most suitable placement.

Factors that can influence scheduling decisions include:

- CPU and memory requested by the Pod via `requests`.
- `nodeSelector`, node affinity, and labels on nodes.
- Taints on nodes and tolerations declared by the Pod.
- Pod distribution constraints across zones, racks, or topology domains.
- Volume-related constraints and whether volumes can attach on the node.
- Priority policies, available resources, and configured scheduler plugins.

The scheduler **selects and binds a Pod to a node** via the API. It does not directly create containers on the chosen machine. Once the Pod is bound to a node, the kubelet on that node recognizes the Pod as its responsibility and begins the startup steps.

### kube-controller-manager: Maintaining the Desired State

`kube-controller-manager` runs multiple built-in controllers. Each controller watches a set of resources and runs a reconciliation loop between the current state and the desired state.

For example, the Deployment controller watches Deployments and ReplicaSets. When an operator declares that a Deployment needs three replicas, the controller coordinates creating or updating a ReplicaSet to maintain the requested Pod count. If a Pod is deleted, the ReplicaSet controller observes that the replica count is below the target and creates a replacement Pod. Other controllers watch nodes, endpoints, namespaces, service accounts, and many other resource types.

Controllers are not a single monolithic process doing everything. They are independent loops that typically react to change events and continue reconciling periodically or when triggered. Because of this, cluster state can take time to converge after an operator submits configuration.

### cloud-controller-manager: Cloud Infrastructure Integration

`cloud-controller-manager` is an optional component in environments that need to integrate Kubernetes with a cloud provider. It can manage node metadata from the underlying infrastructure, network routing, or external load balancers, depending on the cloud provider and deployment model. On-premises clusters or environments without cloud integration may not run this component.

## Worker Nodes: Where Workloads Actually Run

Worker nodes provide execution resources for Pods. Each node joining the cluster has an agent along with components supporting the container lifecycle, networking, and storage. The control plane decides where Pods should run; worker nodes execute the assigned Pods and report results.

### kubelet: The Agent Managing Pods on a Node

`kubelet` is the agent running on every node. The kubelet watches Pods assigned to its node, receives Pod specifications from the API server, and ensures containers inside the Pods are created, running, and monitored as configured. The kubelet also executes health probes, coordinates volume mounts, reports Pod status, and updates node conditions.

The kubelet does not decide on its own which Pods run on which node. That selection belongs to the scheduler; the kubelet only handles Pods already assigned to its node. If the kubelet loses connectivity to the control plane, existing containers may continue running for a period of time, but new state cannot easily be coordinated or accurately reported until connectivity is restored.

### Container Runtime: Launching Containers

The container runtime is responsible for pulling images and creating and managing containers. Kubernetes communicates with the runtime through the Container Runtime Interface (CRI). Common runtimes in Kubernetes clusters include `containerd` and `CRI-O`.

When the kubelet needs to run a Pod, it calls the runtime via CRI to create the sandbox and containers according to the Pod configuration. The runtime works with operating system mechanisms such as namespaces and cgroups to isolate processes and limit or track resources. The runtime manages containers at the node level; the kubelet remains responsible for ensuring the Pod matches the Kubernetes specification.

### Node Networking and Pod Networking

Every Pod needs a network address and the ability to communicate according to the cluster network model. A network plugin compliant with the Container Network Interface (CNI) typically handles configuring interfaces, addresses, and network routes for Pods. Specific implementation details depend on the plugin, such as Calico, Cilium, or another networking solution.

`kube-proxy` usually maintains forwarding rules so Services can route traffic to appropriate endpoints. Some networking solutions replace kube-proxy's forwarding function with their own dataplane, such as one based on eBPF. Therefore, whether kube-proxy is present depends on the chosen network architecture.

Cluster networking encompasses multiple layers: node-to-node connectivity, Pod-to-Pod communication, Service access, and ingress/egress traffic. CNI and Service mechanisms must work properly for workloads to discover and communicate with one another.

### Storage and Volumes

Pods may require data that outlives the container lifecycle. The kubelet coordinates with volume plugins to prepare and mount volumes into Pods. In Kubernetes, the Container Storage Interface (CSI) provides a standard interface for integrating storage systems such as block storage, file storage, or other storage solutions.

A PersistentVolumeClaim (PVC) describes a workload's storage requirement. Depending on the StorageClass and CSI driver, a volume can be dynamically provisioned and attached to the node where the Pod runs. Volume attachment capability can affect scheduling: a Pod requiring a volume restricted to a specific zone or node must be placed in a location compatible with that volume.

## Flow from Deployment Request to Running Container

Suppose an operator submits a Deployment manifest requesting three replicas of an application. The components collaborate in the following high-level sequence:

1. `kubectl` sends a request to create or update the Deployment to `kube-apiserver`.
2. The API server authenticates, authorizes, applies admission control, and validates the object; the state is persisted in etcd.
3. The Deployment controller observes the Deployment and ensures the corresponding ReplicaSet has the desired replica count.
4. The ReplicaSet controller creates the Pod objects. Initially, the Pods have no assigned node.
5. The scheduler observes the unscheduled Pods, evaluates suitable nodes, and binds the Pods to the selected nodes.
6. The kubelet on each node receives its assigned Pod and instructs the container runtime to pull images and create containers; CNI configures networking, and CSI prepares volumes if needed.
7. The kubelet monitors containers and probes, then reports Pod status back to the API server.
8. Controllers continue reconciling until the Deployment reaches the desired state or encounters a blocking condition.

```mermaid
flowchart TD
    U[Operator / kubectl] --> API[kube-apiserver]
    API <--> ETCD[(etcd)]
    API --> CTRL[Deployment / ReplicaSet controllers]
    CTRL --> POD[Unassigned Pod]
    POD --> SCH[kube-scheduler]
    SCH -->|Bind Pod to node| K[kubelet on worker node]
    K --> CRI[Container runtime via CRI]
    K --> NET[CNI: configure networking]
    K --> CSI[CSI: attach volume if needed]
    CRI --> RUN[Container running in Pod]
    NET --> RUN
    CSI --> RUN
    K -->|Report status| API
```

This flow illustrates the boundary of responsibilities: the control plane accepts requests, stores state, creates Pods, and selects nodes; worker nodes provide the execution environment and run containers. The API server serves as the state exchange point between both sides. Controllers and agents continuously update state so the cluster can detect drift and react.

## Comparing the Control Plane and Worker Nodes

| Aspect | Control Plane | Worker Node |
|---|---|---|
| Primary role | Manage and coordinate cluster state | Run Pods and provide execution resources |
| Typical components | kube-apiserver, etcd, kube-scheduler, kube-controller-manager; cloud-controller-manager when needed | kubelet, container runtime, networking components, and storage integration |
| Responsibilities | Expose API, persist state, create required resources, select nodes, and reconcile | Launch containers, manage Pods, configure networking/volumes, and report status |
| Key concerns | API availability, CPU/memory for control components, etcd data durability | CPU, memory, disk capacity, network bandwidth, and storage attachment capability |
| On failure | May disrupt administrative operations and new scheduling; running workloads may continue | Pods on that node are affected; controllers may create replacement Pods on other nodes if cluster capacity allows |
| How to observe | API server, etcd status, controllers, scheduler, and control-plane logs | Node conditions, kubelet, runtime, Pods, events, networking, and volumes |

This boundary is a functional one. In some small clusters or test environments, control plane nodes may still run workloads if configured to allow it. Many production clusters place taints on control plane nodes so the scheduler does not place regular workloads there. This is a deployment decision, not an immutable rule of Kubernetes.

## High Availability and Fault Tolerance

A control plane on a single machine can become a single point of failure. When that machine fails, the API may become unreachable and orchestration operations are disrupted. To increase availability, production clusters typically deploy multiple control-plane nodes, load-balance API server access, and configure etcd as a quorum-based cluster. Control plane components should be monitored and upgraded in ways that maintain enough active members.

Worker nodes also need to be replaceable. When a node transitions to `NotReady`, the control plane records the node's condition and controllers may apply appropriate taints to the node. Pods may be affected according to eviction policies and tolerations. For workloads managed by a Deployment or StatefulSet, controllers can create replacement Pods; the scheduler will find other nodes if constraints and resources permit.

The ability to create replacement Pods does not mean every workload recovers completely automatically. Pods using local data, zone-restricted volumes, stateful applications, or workloads with node affinity constraints may require special handling. Remaining nodes must also have sufficient capacity to absorb the workloads. Fault-tolerant design must account for the control plane, workers, networking, storage, and how the application handles disruptions.

An important operational point is that the control plane does not need to continuously direct every instruction inside running containers. If the API server is temporarily unavailable, some containers may continue serving traffic on worker nodes. However, during that time the cluster cannot easily accept changes, schedule new Pods, or update state; self-healing and administration are degraded. Once the control plane recovers, components resume reconciling state.

## Observing and Diagnosing Along Component Boundaries

When a workload does not behave as expected, determine whether the issue lies in the API/control plane, scheduling, or node execution. The following commands help start an inspection:

```bash
# View nodes and overall status
kubectl get nodes -o wide

# View conditions, taints, labels, and resources of a node
kubectl describe node worker-a

# View which node Pods are running on and their current status
kubectl get pods -A -o wide

# Inspect events for a Pod
kubectl describe pod web-7c9d8f6d5b-abcde

# View control plane components deployed as Pods
kubectl get pods -n kube-system -o wide
```

Common symptoms include:

- **API unreachable:** check the API server endpoint, load balancer, certificates, management network, and control plane/etcd health.
- **Pod in `Pending` state:** inspect scheduling events. Causes may include insufficient CPU or memory for requests, unmatched node selectors, missing tolerations for taints, topology constraints, or unready volumes.
- **Pod assigned to a node but container not running:** check the kubelet, container runtime, image pull, Pod configuration, registry credentials, and node resources.
- **Container running but not Ready:** check the readiness probe, application, configuration, dependencies, and container logs.
- **Pod unable to communicate:** check CNI, network policies, DNS, Services, endpoints, and the cluster dataplane.
- **Pod unable to mount volume:** check PVC, PV, StorageClass, CSI driver, topology, and storage backend status.
- **Node transitions to `NotReady`:** check the kubelet, runtime, resource pressure, disk space, connectivity to the API server, and operating system conditions.

Do not judge overall cluster health or failure based on Pod status alone. A Pod can be `Running` while the application is not ready; a node can be `Ready` while a specific volume or network path is still failing. Combine resource status, events, and logs from the relevant components.

## Intentional Workload Placement

Normally, the scheduler automatically chooses nodes based on Pod resources and constraints. When specific placement is required, operators can declare labels and node selectors. For example, labeling a group of nodes with fast disks:

```bash
kubectl label node worker-a storage-tier=fast
```

Then, a workload can request to run on nodes carrying that label:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cache
  template:
    metadata:
      labels:
        app: cache
    spec:
      nodeSelector:
        storage-tier: fast
      containers:
        - name: cache
          image: redis:7
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
```

`nodeSelector` requires the Pod to be scheduled only onto nodes with matching labels. If no node has that label or nodes lack sufficient resources, the Pod may remain `Pending`. In more complex environments, node affinity expresses more flexible constraints; taints and tolerations help control which workloads are permitted to run on a group of nodes.

Node labels should not be used as the sole security mechanism. Scheduling constraints help place workloads in the right locations, while data access permissions, network communication, and container privileges must be protected through RBAC, NetworkPolicy, admission policies, Pod security settings, and infrastructure controls.

## Connecting Architecture to Orchestration Goals

The control plane and worker nodes form a coordination loop: operators declare desired state; the API server receives and stores state; controllers create required objects; the scheduler assigns Pods; the kubelet and runtime execute Pods; networking and storage provide underlying services; and observed state returns to the API for controllers to continue reconciling.

Understanding this boundary helps pinpoint where to inspect when a rollout is stuck, Pods fail to schedule, a node disconnects, or an application cannot reach a service. It also explains how a cluster scales: adding worker nodes increases capacity to run workloads, while ensuring the control plane and state store can manage the larger scale. In the container orchestration model, reliable operations depend on both control plane decisions and stable execution on worker nodes.
