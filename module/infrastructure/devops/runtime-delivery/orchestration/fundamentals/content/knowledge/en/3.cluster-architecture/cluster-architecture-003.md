# Roles of the Node Agent, Container Runtime, and Networking Components

## The Big Picture

Kubernetes divides container orchestration into multiple layers. The control plane stores and coordinates cluster state; the scheduler picks nodes for Pods; and on each node, specialized components turn assigned Pods into running containers and connect them to the network. Three component groups to understand at the execution layer are:

- **Node agent (kubelet):** the node's representative in the cluster, watching Pods assigned to the node and coordinating to maintain running state on that node.
- **Container runtime:** pulls images, creates the Pod execution environment, and manages the container lifecycle via the CRI interface.
- **Networking components:** connect Pods to the cluster network, provide traffic paths for Services, and support service name resolution.

These groups collaborate while keeping distinct responsibilities. The kubelet receives assignments and coordinates execution on the node; the runtime creates and manages sandboxes/containers; network plugins set up Pod connectivity; and Service mechanisms forward traffic to appropriate endpoints. Understanding these boundaries helps pinpoint the right component to inspect when Pods fail to start or applications cannot communicate.

## 1. Kubelet: The Agent Managing Pods on a Node

**Kubelet** is the agent running on each Kubernetes node. The kubelet communicates with the API server to learn which Pods are assigned to its node, then continuously reconciles the Pod specification against actual state on the machine. The kubelet is often viewed as the component executing the orchestration loop at the single-node scope.

When the scheduler assigns a Pod to a node, binding information is recorded via the Kubernetes API. The kubelet on that node observes the assigned Pod and begins synchronization. The kubelet does not choose nodes for Pods; scheduling decisions belong to kube-scheduler. Nor does the kubelet replace the Deployment controller or ReplicaSet controller; those controllers manage replica counts and workload lifecycles at the cluster level.

### Key Responsibilities of the Kubelet

**Watching and synchronizing Pods.** The kubelet receives Pod specifications, monitors containers inside Pods, and compares the requested configuration against running state. If a container needs to be created or restarted according to policy, the kubelet instructs the container runtime via CRI.

**Reporting node and Pod status.** The kubelet registers or updates node metadata, sends health and resource status, and updates Pod status such as container states, IP addresses, and readiness conditions. Kubernetes also uses Lease objects in the `kube-node-lease` namespace to track node heartbeats. If heartbeats stop updating for long enough, the control plane may mark the node unavailable.

**Executing health probes.** The kubelet runs probes declared in the Pod:

- `startupProbe` determines whether the application has finished starting. While the startup probe has not succeeded, liveness and readiness probes may be delayed.
- `livenessProbe` detects whether a container needs to be restarted. Consecutive failures exceeding the configured threshold can cause the kubelet to restart the container.
- `readinessProbe` determines whether a container is ready to receive traffic. An unready container may be removed from serving endpoints of a Service.

The three probes answer three different questions. A slow-starting application is not necessarily hung; a live container is not necessarily ready to accept requests.

**Preparing resources for Pods.** The kubelet coordinates volume attachment/mounting, injects data from Secrets or ConfigMaps into Pods, sets up required directories, and passes resource settings to the runtime. The kubelet also monitors resource pressure on the node. When a node runs low on memory, ephemeral storage, or faces other resource pressure, the kubelet may perform eviction according to configured policies and thresholds.

**Managing static Pods.** In addition to Pods created via the API, the kubelet can manage static Pods from manifests stored on the node. This mechanism is commonly used to run certain control plane components in self-managed clusters. Static Pods are managed directly by the kubelet; mirror Pods appearing in the API for visibility do not turn static Pods into Deployment-managed workloads.

### How Does the Kubelet Coordinate with the Runtime?

The kubelet does not directly spawn container processes by calling `runc` or manipulating Linux namespaces itself. The kubelet sends requests to the container runtime via the **Container Runtime Interface (CRI)**. CRI is a standardized gRPC interface between the kubelet and the runtime, allowing Kubernetes to work with multiple runtime implementations.

At a high level, the kubelet asks the runtime to prepare a Pod sandbox, pull images when needed, create containers, start containers, and report status so the kubelet can update the API server. When a Pod is stopped or deleted, the kubelet also asks the runtime to stop and clean up associated components.

## 2. Container Runtime: Creating and Managing the Container Environment

The **container runtime** is responsible for executing containers on a node. The runtime manages images, creates isolated environments for Pods, starts and stops containers, collects status, and coordinates with network plugins. In Kubernetes, the kubelet communicates with the runtime through CRI rather than depending on a specific runtime.

### CRI and Runtime Layers

CRI provides two primary service groups:

- **Runtime service:** manages Pod sandboxes and containers, such as creating sandboxes, creating containers, starting, stopping, removing, and querying status.
- **Image service:** pulls images, lists images, inspects images, and removes images on request.

Common runtimes implementing CRI include `containerd` and `CRI-O`. Beneath the runtime, OCI-compliant tools such as `runc` or `crun` may be used to create and run containers. It is important to distinguish a CRI-integrated runtime from a low-level OCI runtime performing system operations: they operate at different layers of the architecture.

```mermaid
flowchart TB
    K[Kubelet]
    K -->|CRI over gRPC| R[CRI runtime<br/>containerd or CRI-O]
    R --> I[Image service<br/>pull and manage images]
    R --> S[Pod sandbox service]
    R --> C[Container lifecycle]
    S --> O[OCI runtime<br/>runc or crun]
    C --> O
    O --> P[Container processes]
```

Kubernetes previously included integration with Docker Engine via `dockershim`. This integration was removed from the kubelet starting in Kubernetes 1.24. That does not mean images built with Docker cannot be used in Kubernetes: OCI-compatible images can still be pulled and run by runtimes like containerd or CRI-O. What matters is that the node's runtime exposes a compatible CRI.

### Pod Sandbox and Containers

Kubernetes schedules **Pods**, not individual standalone containers. Therefore, the runtime must create a base environment for the Pod before running application containers. This environment is commonly called the **Pod sandbox**.

The sandbox holds shared Pod-level resources, especially the network namespace so containers in the same Pod can share an IP address and network ports. Some implementations use an infrastructure container commonly called a pause container to keep the sandbox alive throughout the Pod lifecycle. This is a common implementation detail, not a requirement that every runtime use the same internal mechanism.

Once the sandbox is ready, the runtime creates containers according to the Pod specification. Containers in a Pod share the network namespace; volumes are mounted according to Pod configuration. The PID namespace is shared only when the Pod enables `shareProcessNamespace`, so you should not assume that every container in a Pod always sees the same process list.

### Lifecycle of Creating a Pod

A typical Pod creation flow involves the following steps:

1. The kubelet receives a Pod assigned to the node and checks prerequisites.
2. The kubelet calls CRI to ask the runtime to create a Pod sandbox.
3. The runtime prepares the sandbox and invokes its network integration to configure Pod networking per the node's CNI configuration.
4. The runtime pulls images if they are not already on the node or if the pull policy requires pulling again.
5. The runtime creates and starts containers inside the sandbox in the appropriate order and configuration.
6. The kubelet monitors status, executes probes, and updates Pod status on the API server.
7. Once readiness conditions are met, the Pod can become a ready endpoint for Services selecting that Pod.

These steps are a general model. Some operations may run in parallel or be retried on error; a Pod may remain in `Pending` or `ContainerCreating` while the runtime, volumes, and networking are being prepared.

### Images, Processes, and Resources

An image is an immutable template for creating containers. The runtime must pull images from a registry and store image layers on the node; signature verification and image trust policies depend on security tools and additional configuration. If an image does not exist, has a wrong tag, the registry is unreachable, or credentials are invalid, containers may fail to start and Pod events often record errors such as `ImagePullBackOff` or `ErrImagePull`.

When creating containers, the runtime works with Linux OS mechanisms such as namespaces and cgroups to isolate processes and limit or monitor resources. Namespaces provide isolated views of resources like PID, mount, network, and IPC; cgroups support accounting and enforcing CPU, memory, and certain other resource limits. Detailed implementation depends on the OS and runtime.

`resources.requests` and `resources.limits` are declared in the Pod specification. The scheduler uses requests to evaluate whether a node has sufficient allocatable capacity. The runtime and kernel enforce corresponding limits, such as CPU throttling or handling memory limit breaches. Thus, a Pod may be scheduled successfully yet still experience CPU throttling or be OOMKilled at runtime.

## 3. CNI: Connecting Pods to the Cluster Network

**Container Network Interface (CNI)** is an interface specification and plugin ecosystem used to configure networking for containers. In Kubernetes, the runtime invokes CNI plugins when setting up or tearing down networking for a Pod sandbox. The kubelet requests Pod creation via CRI; invoking the CNI plugin is the responsibility of the runtime's network integration.

CNI plugins typically handle several tasks:

- Assigning an IP address to the Pod, usually via an IP Address Management (IPAM) component.
- Creating or configuring a network interface inside the Pod's network namespace.
- Connecting the Pod interface to the node network, such as through a veth pair, bridge, route, or overlay tunnel.
- Setting up routing paths so Pods can communicate with other Pods, even across different nodes.
- Reclaiming IP addresses and network resources when the Pod sandbox is deleted.

Kubernetes defines a Pod networking model where Pods can communicate with one another using IP addresses according to cluster network policies. CNI plugins implement that model in their own ways. Some solutions use overlay networks and encapsulate inter-node traffic; others route directly over the underlying network. As a result, how routes, interfaces, and encapsulation appear can vary across clusters.

### Example: Connecting Pods on the Same Node and Across Nodes

When the runtime creates a Pod sandbox, the network plugin may create a virtual Ethernet (veth) pair: one end is placed inside the Pod's network namespace, and the other connects to the dataplane on the node. The dataplane routes traffic to other Pods on the same node or forwards it across the inter-node network.

```mermaid
flowchart LR
    subgraph N1[Node A]
        subgraph P1[Pod A Network Namespace]
            A[eth0 - Pod IP A]
        end
        V1[veth / bridge or dataplane]
        A --- V1
    end
    subgraph N2[Node B]
        V2[Node B Dataplane]
        subgraph P2[Pod B Network Namespace]
            B[eth0 - Pod IP B]
        end
        V2 --- B
    end
    V1 <-->|Route or overlay tunnel| V2
```

This is a conceptual diagram. A specific CNI plugin might not use a bridge or veth exactly as drawn; some dataplanes rely on eBPF or other mechanisms. The key concept is that each Pod has its own network namespace and IP address, while the network plugin establishes paths so Pods communicate according to the cluster network model.

### NetworkPolicy and CNI Responsibility

A `NetworkPolicy` object describes rules allowing or blocking ingress/egress Pod traffic by selector, namespace, port, and source/destination. However, creating a NetworkPolicy object in the API does not automatically guarantee enforcement. The active CNI plugin or networking solution must support NetworkPolicy and be configured accordingly. If the plugin does not support it, policies may exist in the API without producing the expected traffic filtering.

NetworkPolicy also does not replace perimeter firewalls, API access controls, or application-layer authentication. It is one layer of Pod traffic control within the scope supported by the network plugin.

## 4. kube-proxy and the Service Dataplane

Pod IPs can change when Pods are recreated. Clients therefore usually access applications through a **Service** rather than storing Pod IP addresses directly. A Service provides a stable logical IP and name; the target Pod set is represented via EndpointSlices updated by the control plane based on selectors and endpoint health.

In a typical Kubernetes architecture, **kube-proxy** runs on each node, watches Services and EndpointSlices via the API server, and programs dataplane rules on the node to forward traffic to suitable endpoints. kube-proxy generally does not sit inline as a user-space application proxy for every packet; it primarily configures kernel forwarding mechanisms.

Common modes depending on Kubernetes version and configuration include:

- **iptables mode:** creates iptables rules to select endpoints and forward traffic.
- **IPVS mode:** uses Linux IP Virtual Server for network-layer load balancing.
- **nftables mode:** uses nftables as the dataplane backend on supported Kubernetes versions.

Some CNIs or networking solutions replace kube-proxy's dataplane with their own mechanism, such as eBPF. Thus, not every cluster runs kube-proxy Pods. When diagnosing issues, check whether the cluster uses kube-proxy or an alternative Service dataplane implementation.

Services come in several types:

| Service Type | Purpose |
|---|---|
| `ClusterIP` | Assigns a virtual IP for accessing the service inside the cluster; this is the default type |
| `NodePort` | Opens a port on nodes to forward traffic to the Service |
| `LoadBalancer` | Integrates with external load-balancing infrastructure if supported by a controller or provider |
| `ExternalName` | Maps the Service name to an external hostname via DNS without proxying to Pods |

kube-proxy or an alternative dataplane handles the forwarding path to endpoints. It does not create Pods, pull images, or resolve DNS names for applications.

## 5. DNS and Service Discovery

To allow clients to call a Service by name, clusters typically deploy **CoreDNS**. CoreDNS receives DNS queries from Pods, resolves Service names and internal records based on cluster data, and returns the appropriate address. Pod DNS settings typically point to the cluster DNS service.

For example, a Pod can call a Service named `orders` in the same namespace simply as `orders`; to call a Service in another namespace, it can use `orders.backend` or the fully qualified name `orders.backend.svc.cluster.local` depending on the cluster DNS domain. DNS only helps find the Service address. After the client receives the ClusterIP, the Service dataplane forwards traffic to an endpoint Pod.

Because DNS and the Service dataplane are two distinct layers, distinguish these failure modes:

- Unable to resolve name: check Pod DNS configuration, CoreDNS, NetworkPolicy, and DNS reachability.
- ClusterIP resolves but connection fails: check Service selector, EndpointSlice, kube-proxy or alternative dataplane, CNI, and network policies.
- Direct connection to Pod IP works but fails via Service: focus on the Service definition and dataplane forwarding path.

## 6. Flow from Workload Declaration to a Network Request

Suppose a Deployment creates Pods running a web service and another Pod calls that service via DNS:

1. The Deployment controller and ReplicaSet controller create Pods according to the desired replica count.
2. The scheduler assigns each Pod to a suitable node.
3. The kubelet on the node receives the assigned Pod and asks the runtime via CRI to create a Pod sandbox.
4. The runtime invokes the CNI plugin to assign an IP and configure networking for the sandbox.
5. The runtime pulls the image if needed, creates the container, and starts the application process.
6. The kubelet monitors startup/liveness/readiness probes and updates Pod status.
7. The EndpointSlice controller updates endpoints for the Service when matching Pods satisfy readiness conditions.
8. The client Pod queries DNS; CoreDNS returns the Service's ClusterIP.
9. Traffic from the client to the ClusterIP is forwarded by the Service dataplane on the node to a Pod endpoint. If the endpoint resides on another node, the CNI dataplane forwards packets across the inter-node network.

```mermaid
sequenceDiagram
    participant API as API server
    participant K as Kubelet
    participant R as CRI runtime
    participant CNI as CNI plugin
    participant APP as Application Pod
    participant DNS as CoreDNS
    participant DP as Service dataplane
    API-->>K: Pod assigned to node
    K->>R: Create Pod sandbox via CRI
    R->>CNI: Configure sandbox networking
    CNI-->>R: Pod IP and network connectivity
    R->>R: Pull image, create and run container
    R-->>K: Sandbox/container status
    K-->>API: Update Pod status and readiness
    Note over API,DP: EndpointSlice reflects ready endpoints
    APP->>DNS: Query Service name
    DNS-->>APP: ClusterIP
    APP->>DP: Send traffic to ClusterIP
    DP-->>APP: Forward to Pod endpoint
```

The diagram combines two phases: preparing the Pod on the node and forwarding traffic to the Service. In actual operation, EndpointSlice updates, dataplane programming, and packet forwarding happen asynchronously; the diagram only illustrates responsibility relationships.

## 7. Reading Failure Symptoms by Component

When a Pod fails to run or an application is unreachable, use statuses and events to pick the right layer to investigate.

| Symptom | Component to Check | Troubleshooting Direction |
|---|---|---|
| Node `NotReady` or stale heartbeat | Kubelet and node | Is kubelet running, has the node lost network access to the API server, run out of disk, or experienced resource pressure? |
| Pod `Pending` even though created | Scheduler and node conditions | Has the Pod been bound to a node; are requests, taint/toleration, affinity, or volumes blocking scheduling? |
| Pod stuck in `ContainerCreating` | Kubelet, runtime, CNI, volumes | Do events report errors with sandbox, IP allocation, volume mounting, or runtime initialization? |
| `ErrImagePull` or `ImagePullBackOff` | Runtime and registry | Are the image reference, registry connectivity, credentials, and pull policy valid? |
| `CrashLoopBackOff` | Container and application | With what exit code did the process exit, do logs show config errors or missing dependencies; is the liveness probe too aggressive? |
| Pod has an IP but other Pods cannot connect | CNI and NetworkPolicy | Do inter-node routes, dataplane, MTU, and policies permit traffic? |
| Cannot resolve Service name | CoreDNS and Pod DNS config | Is the Pod using the right DNS server, is CoreDNS Ready and receiving queries? |
| Service has a ClusterIP but traffic does not reach the app | Service, EndpointSlice, and dataplane | Does the selector match, are endpoints Ready, are port/targetPort and kube-proxy or alternative dataplane healthy? |

### Inspection Commands via the Kubernetes API

```bash
# View node and Pod status, including assigned nodes
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Read conditions and events for a node or Pod
kubectl describe node <node-name>
kubectl describe pod <pod-name> -n <namespace>

# Check Services and EndpointSlices
kubectl get services -n <namespace>
kubectl get endpointslices -n <namespace>
kubectl describe service <service-name> -n <namespace>

# View system components commonly related to networking
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system

# Read CoreDNS or kube-proxy logs if the cluster deploys these components
kubectl logs -n kube-system deployment/coredns
kubectl logs -n kube-system daemonset/kube-proxy
```

Deployment/DaemonSet names and namespaces may differ by Kubernetes distribution. If the cluster uses an alternative dataplane instead of kube-proxy, consult that solution's operational documentation.

### Direct Inspection on the Node

When node access is available, the following tools can be used. Syntax and paths depend on the operating system, runtime, and cluster installation.

```bash
# Check the kubelet service on Linux with systemd
systemctl status kubelet
journalctl -u kubelet --since "15 minutes ago"

# Inspect Pod sandboxes, containers, and images via CRI
crictl info
crictl pods
crictl ps -a
crictl images

# View node interfaces and routing table
ip addr
ip route
```

`crictl` is a command-line tool for inspecting CRI-compatible runtimes. It is useful when a Pod appears in the API but execution state on the node does not match expectations. Avoid deleting containers or sandboxes directly with this tool as a first remediation step; actions outside the kubelet can leave actual state out of sync with what Kubernetes manages.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Kubelet chooses the node for a Pod | The scheduler chooses the node; kubelet manages Pods already assigned to its node |
| Container runtime is the scheduler | The runtime only executes containers on a node; it does not decide which node a Pod runs on |
| Kubelet directly calls CNI | Kubelet calls the runtime via CRI; the runtime's network integration invokes the CNI plugin when preparing the sandbox |
| CNI and kube-proxy do the same job | CNI connects Pods to the network; kube-proxy or an alternative dataplane implements forwarding paths for Services |
| A Service means a separate proxy process | A Service is an API abstraction; the node dataplane performs forwarding according to the cluster implementation |
| CoreDNS forwards packets to Pods | CoreDNS resolves names; the Service dataplane and Pod network handle traffic forwarding |
| Having a NetworkPolicy object means it is enforced | A network plugin supporting and enforcing NetworkPolicy is required |
| Containers in the same Pod share a PID namespace | They share a network namespace; the PID namespace is shared only when `shareProcessNamespace` is configured |
| Docker images cannot run because Kubernetes removed dockershim | OCI-compatible images still run on CRI runtimes such as containerd or CRI-O |

## 9. Self-Check Questions

1. The scheduler has assigned a Pod to Node B. Which component watches and starts the Pod on Node B? **Node B's kubelet.**
2. Through which interface does the kubelet communicate with containerd? **CRI, typically implemented over gRPC.**
3. Which component assigns an IP and configures the network interface for a Pod sandbox? **The CNI plugin invoked by the runtime during sandbox creation.**
4. A client successfully queries `catalog` via DNS and receives a ClusterIP, but connecting to the Service fails. What should you check next? **EndpointSlice, Service selector/ports, and kube-proxy or the alternative Service dataplane; also check CNI and NetworkPolicy if the network path to endpoints has issues.**
5. A Pod is in the Running state but not yet Ready. Is that enough to conclude the Service will send traffic to the Pod? **No.** Check the readiness condition and Service endpoints.
6. A NetworkPolicy has been created, yet traffic still passes through. What could be the cause? **The network plugin does not support or has not enabled NetworkPolicy enforcement, or the policy does not match the Pod/namespace/port/traffic direction.**

The kubelet, container runtime, and networking components form the node-level execution chain. The kubelet accepts Pods and coordinates local state; the runtime turns Pod specifications into sandboxes and container processes; CNI connects Pods to the network; and the Service dataplane and DNS allow workloads to find and reach one another. Understanding each boundary allows operators to trace issues from Pod status, through the runtime and node network, to Services and endpoints rather than treating every failure as a generic container problem.
