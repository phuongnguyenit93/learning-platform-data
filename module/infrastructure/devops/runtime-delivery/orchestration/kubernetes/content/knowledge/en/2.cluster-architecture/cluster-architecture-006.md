# Container Runtime, CRI, and the Relationship with containerd or CRI-O

A Pod has already been assigned to a Node by the scheduler, yet it still displays `ContainerCreating`. Who pulls the image, creates the container, and launches the actual process? If a cluster uses **containerd** instead of **CRI-O**, does kubelet have to learn two completely different command sets? And why can a server have Docker installed while Kubernetes still reports that it cannot connect to a container runtime?

To answer these questions, you need an important architectural boundary: **Kubernetes decides how workloads should run; the container runtime executes container lifecycles on each Node; the Container Runtime Interface (CRI) is the communication contract between kubelet and that runtime.** CRI lets kubelet use a single unified API, while runtimes implement internal details differently.

This lesson belongs to the **Cluster Architecture** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It focuses on the container execution layer on the Node, framed within Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, autoscaling, and desired-state troubleshooting.

## Learning Objectives

After completing this lesson, you can:

1. Accurately describe the responsibilities of kubelet, CRI, the container runtime, and the OCI runtime.
2. Explain the API groups in CRI, especially `RuntimeService` and `ImageService`.
3. Distinguish containerd and CRI-O by purpose, execution flow, and Kubernetes integration.
4. State the relationships among CRI, OCI, CNI, and CSI without confusing their functions.
5. Trace the path from a PodSpec to an actual running container on a Node.
6. Use `kubectl` and, when Node access is permitted, `crictl` to observe the runtime and diagnose errors.
7. Select and operate runtimes prudently, especially regarding sockets, cgroups, networking, images, and upgrades.

## 1. Where do containers sit in Kubernetes architecture?

Kubernetes has many components, but only certain ones directly participate in container execution:

| Component | Question it answers | Scope |
| --- | --- | --- |
| API server | "Where is desired/current Pod state stored and accessed?" | Control plane |
| Scheduler | "Which machine should an unassigned Pod run on?" | Control plane |
| Controllers, e.g., Deployment/ReplicaSet | "How many Pods should be created or maintained per declaration?" | Control plane |
| **Kubelet** | "Are the Pods assigned to this Node operating per PodSpec?" | Per Node |
| **CRI** | "How does kubelet ask the runtime to create Pod sandboxes and manage containers and images?" | Interface between kubelet and runtime on the Node |
| **containerd or CRI-O** | "How are CRI requests fulfilled and container lifecycles managed on the Node?" | Per Node |
| **OCI runtime**, e.g., `runc` or `crun` | "How is an isolated process created/run according to the OCI runtime spec?" | Container execution layer on the Node |
| CNI plugin | "How is the Pod connected to the network?" | Node/cluster networking layer |
| CSI driver | "How are volumes provisioned, attached, and mounted per storage interface?" | Cluster/Node storage layer |

Overview diagram:

~~~mermaid
flowchart TB
    API["Kubernetes API server<br/>PodSpec, status"] -->|"Watch/sync"| K["kubelet on Node"]
    K -->|"CRI over gRPC/socket"| CRI["CRI RuntimeService + ImageService"]
    CRI --> R["CRI-implementing runtime<br/>containerd or CRI-O"]
    R -->|"invokes / coordinates"| OCI["OCI runtime<br/>runc, crun, ..."]
    OCI --> OS["Linux kernel<br/>namespaces, cgroups, ..."]
    R -. "configure Pod networking" .-> CNI["CNI plugin"]
    K -. "coordinate volume mounts" .-> V["Volume manager / CSI"]
    R -. "pull and store images" .-> IMG["Registry / image store"]
~~~

The diagram simplifies several intermediate layers. For example, containerd commonly uses a **shim** to monitor container process lifecycles, while CRI-O commonly uses **conmon**; CNI, storage, and logging interactions can vary by version, configuration, and Kubernetes distribution. The core principle remains: **kubelet does not directly turn an image into an application process by invoking `runc` in normal management flows**.

### What runs on a Node?

On a typical Linux Node, processes and services may include:

~~~text
Node worker-1
├── kubelet
├── containerd  OR  crio
│   ├── image/container management components
│   ├── shim/conmon depending on runtime
│   └── invokes OCI runtime (runc/crun...)
├── CNI network plugins and dataplane components
├── CSI node plugin (if workloads use matching storage)
└── Application processes inside Pod containers
~~~

The runtime runs **on each Node**. A cluster can display each Node's runtime via `kubectl get nodes -o wide` or `.status.nodeInfo.containerRuntimeVersion`; this information does not mean the entire cluster runs only one single containerd/CRI-O process.

## 2. What is CRI and why does Kubernetes need it?

The **Container Runtime Interface (CRI)** is an interface defined by Kubernetes for communication between **kubelet** and a container runtime implementation. This interface uses **gRPC** with protobuf API calls, typically over a local **Unix domain socket** on Linux. On other platforms, the specific endpoint mechanism may differ.

If kubelet depended directly on each runtime's proprietary calls, switching or upgrading a runtime would require changing control logic inside kubelet. CRI establishes a standard contract: kubelet states **what needs to be done**, and the runtime chooses **how to implement it** with its technology.

### 2.1. The two CRI service groups

| CRI service | Typical responsibilities | Common RPCs |
| --- | --- | --- |
| **RuntimeService** | Check runtime, create/stop/remove Pod sandboxes; create/start/stop/remove containers; read status, stats, and support interactive operations | `Version`, `Status`, `RunPodSandbox`, `StopPodSandbox`, `RemovePodSandbox`, `CreateContainer`, `StartContainer`, `StopContainer`, `RemoveContainer`, `ContainerStatus`, `ListContainers` |
| **ImageService** | Inspect, pull, and manage images required by containers | `ListImages`, `ImageStatus`, `PullImage`, `RemoveImage`, `ImageFsInfo` |

This list illustrates core calls, not the entire API. CRI also supports operations such as retrieving logs, exec, attach, port-forward, and container/Pod sandbox stats through appropriate RPCs and streaming mechanisms. User-side `kubectl exec` or `kubectl logs` traverse the Kubernetes API/kubelet and corresponding runtime integration paths; they are **not** direct calls from the user's workstation into the CRI socket.

CRI also supports **runtime handler** metadata needed to select container execution modes defined via `RuntimeClass`. A handler is only useful if the runtime on the Node has actually configured the corresponding implementation.

### 2.2. Pod sandbox vs. application containers

In CRI, a **Pod sandbox** is the shared execution environment for a Pod, particularly the network isolation resources that containers in the Pod need to share. On Linux, many implementations use a tiny infrastructure container (often called the **pause container**) to hold the Pod's network namespace.

Example of a Pod with a web container and a sidecar:

~~~text
Pod "frontend"
├── Pod sandbox
│   └── Network namespace / Pod IP / shared resources
├── Container web
└── Container sidecar

web and sidecar share the Pod's network:
  - can reach each other via localhost
  - share the Pod's network IP address
  - separate PID/filesystems depending on namespace and volume configuration
~~~

**Do not equate the Pod sandbox with the entire Pod or the application.** `RunPodSandbox` prepares the environment for the Pod; `CreateContainer`/`StartContainer` create and launch each application or init container inside that environment. Sandbox implementation details vary across runtimes and operating systems.

Containers in the same Pod typically share a network namespace, yet **do not automatically share every namespace, file, and process**. They share volumes only when explicitly declared and mounted; process namespace sharing can be enabled with dedicated configuration.

### 2.3. CRI is an API, not the name of a runtime

**CRI** is an interface. **CRI-O** is the name of software implementing the CRI interface. Because "CRI" appears in both names, confusion is common:

- "Kubelet uses CRI" describes the **protocol and contract**.
- "The Node runs CRI-O" describes a **specific runtime implementation**.
- "The Node runs containerd" can still use **that exact same CRI**, through containerd's CRI plugin/component.

Kubelet does not need one Pod management API set for containerd and a separate Pod management API set for CRI-O, as long as both provide a CRI version compatible with kubelet and valid runtime configuration.

## 3. CRI, OCI, CNI, and CSI do not replace one another

These are four technical boundaries related to containers that solve four different problems.

| Standard/interface | Primary users | Function | Not directly responsible for |
| --- | --- | --- | --- |
| **CRI** (Container Runtime Interface) | kubelet ↔ runtime | Pod sandbox/container and image lifecycle on the Node | Deciding which Node is chosen, managing Deployments |
| **OCI** (Open Container Initiative) | image tooling, lower-level runtimes | Specifications for image format, runtime bundle/config, and artifact distribution | Scheduling Pods, Service discovery |
| **CNI** (Container Network Interface) | Runtime/network integration ↔ network plugin | Setting up and tearing down network connectivity for sandboxes/containers, returning network info | Running applications itself, scaling replicas |
| **CSI** (Container Storage Interface) | Kubernetes storage components ↔ storage driver | Integrating provisioning, attaching, mounting, and volume lifecycle per driver | Handling container crashes, load-balancing traffic |

### 3.1. What are the roles of OCI images and OCI runtimes?

An **OCI image** describes filesystem layers, manifest/config, and metadata required to distribute an application environment. An **OCI runtime** such as `runc` or `crun` receives runtime configuration and interacts with OS capabilities to create processes inside isolated environments such as Linux namespaces and cgroups.

Simplified chain of responsibility:

~~~text
Image in registry
    |
    v
CRI ImageService.PullImage
    |
    v
containerd / CRI-O: download, verify, store image, prepare filesystem
    |
    v
OCI runtime: create / run process per container configuration
    |
    v
Linux kernel: namespaces, cgroups, permissions, networking...
~~~

**`runc` is not "containerd" or "CRI-O."** `runc` is a low-level OCI runtime; containerd and CRI-O are higher-level container management runtimes that can invoke `runc`, `crun`, or another suitable implementation.

### 3.2. CNI belongs to the Pod sandbox creation flow

For applications in a Pod to have networking, the runtime must coordinate with appropriate network/CNI integration. When processing `RunPodSandbox`, the runtime typically sets up a network namespace and then invokes the required networking components to configure addresses and routes for the Pod.

Examples of CNI-layer errors:

- CNI plugin is not installed or configuration does not match.
- Unable to allocate an IP address for the Pod.
- Unable to create network interfaces or configure routes.
- Network policies or dataplane block traffic even though the container is running.

`FailedCreatePodSandBox` errors often occur at the sandbox/networking stage. That differs from `ErrImagePull`, OCI runtime container-start errors, or application crashes after startup.

### 3.3. CSI sits in the volume flow

Kubelet is responsible for ensuring required volumes are prepared/mounted per PodSpec, coordinating with relevant components and CSI drivers when workloads use CSI-backed storage. The runtime receives mount/container configuration to run the application. Consequently, volume attachment/mounting failures can prevent containers from starting even when the CRI socket and image service are healthy.

Do not blame every `ContainerCreating` Pod on containerd/CRI-O. Always inspect **Events** to identify which step is waiting: networking, image, sandbox, mounts, volumes, secrets, or another step.

## 4. containerd: a general-purpose runtime with CRI integration

**containerd** is a container runtime managing container and image lifecycles. It provides services for image/content storage, filesystem snapshots, task/process management, and plugins. containerd can serve multiple kinds of clients and was not designed exclusively for Kubernetes.

Kubernetes communicates with containerd through **containerd's CRI implementation**. Depending on the version, packaging and plugin configuration may differ, but the contract with kubelet remains CRI.

### 4.1. Typical processing flow

~~~mermaid
flowchart TD
    K["kubelet"] -->|"gRPC CRI"| C["containerd: CRI integration"]
    C --> I["Image/content store<br/>snapshotter"]
    C --> P["Pod sandbox, containers, and tasks"]
    P --> SH["containerd-shim"]
    SH --> O["OCI runtime, e.g., runc"]
    O --> PR["Container process on Linux"]
    C -. "Configure Pod networking" .-> N["CNI integration"]
~~~

Common layers:

1. **CRI integration:** receives requests from kubelet and interprets Pod sandbox and container configurations.
2. **Image/content store:** downloads manifests/layers and stores content and image metadata.
3. **Snapshotter:** prepares the root filesystem for containers, e.g., using OverlayFS where supported.
4. **Containerd shim:** acts as an intermediary supervising tasks/IO and process lifecycles so the containerd daemon does not directly hold every process parent relationship.
5. **OCI runtime:** instantiates the container per the OCI runtime specification.

Shim and snapshotter details depend on configuration, OS, containerd version, and chosen runtime. Not every containerd Node uses the exact same shim, snapshotter, or OCI runtime.

### 4.2. containerd namespaces differ from Kubernetes Namespaces

containerd has an **internal namespace** concept to isolate metadata/objects among clients. In standard containerd setups for Kubernetes, CRI-managed objects reside in the `k8s.io` containerd namespace.

This is **different** from Kubernetes Namespaces like `default`, `production`, or `kube-system`:

| Term | Meaning |
| --- | --- |
| Kubernetes Namespace | Logical grouping of Kubernetes API resources and scope for many policies/permissions |
| containerd namespace | Partitioning of metadata/objects inside a single containerd daemon |
| Linux network namespace | Isolation boundary for a process/container's network stack |

Do not assume `kubectl -n production` corresponds to `ctr -n production`. The two tools operate on **two completely different system layers**.

### 4.3. Why is `ctr` not the standard tool for diagnosing CRI?

containerd includes the low-level CLI `ctr`. It is useful for certain containerd diagnostics, yet it is not a standardized Kubernetes interaction API. Using `ctr` out of context can mislead you because its metadata/namespace defaults and execution paths differ from what kubelet manages via CRI.

**`crictl` is better suited for viewing the CRI perspective**; it also works with CRI-O. If you need to inspect internal containerd objects for deep debugging, `ctr` or `nerdctl` with the right namespace can be considered, while recognizing they operate at a different layer and avoiding direct modifications to Kubernetes-managed workloads.

## 5. CRI-O: a runtime focused on Kubernetes

**CRI-O** is a container runtime designed specifically to implement the **Kubernetes Container Runtime Interface** and run OCI-compliant containers. CRI-O focuses on serving as a Kubernetes runtime rather than becoming a multi-client container daemon like containerd.

### 5.1. Typical processing flow

~~~mermaid
flowchart TD
    K["kubelet"] -->|"gRPC CRI"| O["CRI-O / crio"]
    O --> I["Image storage / image libraries"]
    O --> S["Pod sandbox and network configuration"]
    O --> CM["conmon"]
    CM --> R["OCI runtime<br/>runc or crun..."]
    R --> P["Container process on Linux"]
    O -. "Network integration" .-> C["CNI plugin"]
~~~

Common components:

- **`crio` daemon:** implements CRI, handling sandbox, container, and image requests from kubelet.
- **Image and storage libraries:** pull, verify, and store images/layers as configured.
- **`conmon`:** monitors container processes and manages aspects such as lifecycle, exit status, and logging.
- **OCI runtime:** commonly `runc` or `crun`, configured to create and run processes.
- **Networking integration:** coordinates with CNI when creating or tearing down Pod network environments.

Component names describe common architecture; exact implementation details may vary across CRI-O versions and operating systems. Not **every** CRI-O node uses the exact same OCI runtime.

### 5.2. CRI-O is not an "upgraded version of CRI"

CRI-O and CRI sit at **two different layers**:

~~~text
Kubernetes defines CRI (API contract)
             |
       kubelet calls API
             |
    +--------+--------+
    |                 |
containerd         CRI-O
CRI integration     CRI native
    |                 |
 OCI runtime       OCI runtime
    |                 |
  Linux             Linux
~~~

The name CRI-O reflects the bridge between **CRI** and **OCI**, not that CRI-O replaces CRI or that containerd must route through CRI-O. **containerd and CRI-O are two runtime options at the same architectural tier when kubelet uses CRI**.

## 6. Comparing containerd and CRI-O to choose properly

| Aspect | containerd | CRI-O |
| --- | --- | --- |
| Focus | General-purpose runtime providing image/container services for multiple client types | Runtime focused on implementing CRI for Kubernetes |
| kubelet connection | Via containerd's CRI component | Via the CRI implemented by CRI-O |
| Process execution | Typically via containerd shim and OCI runtime | Typically via conmon and OCI runtime |
| OCI runtime | Can use `runc` or other runtimes per configuration | Can use `runc`, `crun`, or other runtimes per configuration |
| Image/storage | containerd's content/image service and snapshotters | Image/storage mechanisms integrated by CRI-O |
| CRI-layer inspection tool | `crictl` | `crictl` |
| Specific tools | `ctr`, containerd client tools; `nerdctl` where appropriate | `crio` and distribution administrative tools; `crictl` for CRI |
| Dependency on Kubernetes | Can serve workloads/clients outside Kubernetes | Primarily designed for Kubernetes |
| Performance/security evaluation | Depends on version, kernel, snapshotter, OCI runtime, CNI, and configuration | Depends on version, kernel, OCI runtime, CNI, and configuration |

**You cannot simply conclude "containerd is faster than CRI-O" or vice versa** from the runtime name alone. Choosing for a real environment requires assessing compatibility with the Kubernetes distribution, security policies, OS, cgroups, OCI runtime versions, observability, upgrade support, and your team's operational experience.

### Criteria to verify when choosing

1. **Which runtimes does the Kubernetes distribution support?** Managed Kubernetes often determines or restricts this choice.
2. **Is the runtime compatible with the CRI version kubelet requires?** Are endpoint configurations accurate?
3. **What do the OS and kernel support?** Linux cgroup v2, storage drivers, networking stacks, and security primitives affect operations.
4. **Which runtime handlers are configured?** If stronger sandboxing is needed for some workloads, evaluate `RuntimeClass` and appropriate runtimes.
5. **How are image lifecycle and logging handled?** Consider registry integration, authentication, image controls, log rotation, and monitoring.
6. **What is the Node upgrade policy?** Ensure kubelet, runtime, CNI/CSI, and Node software remain compatible with proper drain/rollout procedures.

Changing the runtime on a Node actively serving workloads should never be treated as "swap one config string and restart." Two runtimes can differ in image stores, metadata, sandbox creation, and network setup. Plan Node replacement or drain/maintenance according to cluster capabilities.

## 7. How is Kubernetes still related to Docker?

Docker's history easily causes confusion when learning CRI:

- **Docker Engine** is a product/daemon with the `docker` CLI to build, run, and manage containers. Many versions of Docker Engine use **containerd** underneath, yet the Docker API is **not** CRI.
- Previously, Kubernetes had a built-in **dockershim** to connect kubelet with Docker Engine.
- **The built-in dockershim was removed from Kubernetes in version 1.24.** Modern kubelet no longer relies on an internal dockershim to run containers through Docker Engine.
- If Docker Engine must truly be used as a runtime for kubelet, an external CRI adapter such as **`cri-dockerd`** may be used where deployed and compatibly supported. This is not the default path of containerd or CRI-O.

Comparison diagram:

~~~text
A common Kubernetes integration path:
kubelet → CRI → containerd or CRI-O → OCI runtime

Docker Engine (e.g., on a developer workstation):
docker CLI → Docker Engine API → Docker Engine
                                 └→ containerd/OCI runtime per implementation

Path through Docker Engine when explicitly using an adapter:
kubelet → CRI → cri-dockerd → Docker Engine → runtime layer
~~~

**What remains unchanged:** engineering teams can still use Docker or compatible tools to **build images** and push them to a registry, and then Kubernetes runs those images using containerd/CRI-O. Building images and choosing a Node runtime are two separate concerns.

**What to avoid:** running `docker ps` on a Node and seeing zero containers does not mean Kubernetes is running no Pods; they may be managed by containerd/CRI-O rather than Docker Engine. Inspect the right Node with CRI-aware tools.

## 8. From PodSpec to actual process: tracing a lifecycle

Suppose a development team submits a Deployment with two replicas of a web app, and controllers create Pods. The journey of **one Pod** typically unfolds as:

~~~mermaid
sequenceDiagram
    participant U as kubectl/API client
    participant A as API server
    participant C as Controller
    participant S as Scheduler
    participant K as kubelet
    participant R as CRI runtime
    participant N as CNI
    participant O as OCI runtime

    U->>A: apply Deployment
    C->>A: create ReplicaSet / Pod
    S->>A: bind Pod to Node
    K->>A: watch assigned PodSpec
    K->>R: RuntimeService.RunPodSandbox
    R->>N: configure sandbox networking
    R-->>K: PodSandbox ID
    K->>R: ImageService.PullImage (when needed)
    K->>R: RuntimeService.CreateContainer
    R->>O: prepare/create container
    K->>R: RuntimeService.StartContainer
    O-->>R: process running
    K->>A: update Pod/container status
~~~

The diagram illustrates conceptual sequence; kubelet may check images, prepare volumes, secrets, and prerequisites at varying points in practice. The runtime may create a container in a non-running state before receiving `StartContainer`. CNI may be integrated in different ways; invoking CNI does not always map to a single process.

### 8.1. Scheduling stage

The scheduler selects a Node based on requested resources, Node selectors, affinity/anti-affinity, taints/tolerations, topology constraints, and eligible conditions. **CRI does not select Nodes.** Once the Pod is bound, kubelet on that Node becomes responsible for driving the Pod toward running.

### 8.2. Sandbox and networking preparation stage

Kubelet asks the runtime to run a Pod sandbox. The runtime sets up the sandbox environment, networking, and Pod-level resources; CNI typically allocates the Pod IP and connects the dataplane. If this fails, the Pod can get stuck in `ContainerCreating` with Events stating `FailedCreatePodSandBox`.

### 8.3. Image stage

The runtime checks locally for the image and pulls from a registry if required by the image pull policy. DNS failures, registry auth errors, certificate problems, permission denials, nonexistent tags, or rate limits can produce `ErrImagePull` followed by `ImagePullBackOff`. This error does not prove the OCI runtime failed to create a process: the application usually never reached the start step.

### 8.4. Container stage

Kubelet requests container creation with the declared image, environment variables, mounts, security context, and resources. The runtime prepares the rootfs via storage/snapshot mechanisms and invokes the OCI runtime to create and run the process. CPU/RAM limits, UID/GID, capabilities, seccomp, and AppArmor/SELinux can depend on OS and runtime support.

### 8.5. Running, probes, and reconciliation stage

Kubelet continues monitoring containers and updating status to the API server. Readiness probes govern whether the Pod qualifies to serve traffic via a Service; liveness/startup probes can lead to container restarts. When a Pod is deleted or ends its lifecycle, kubelet asks the runtime to stop/remove containers/sandbox and clean up appropriate resources.

If a Deployment-managed Pod is lost, the **ReplicaSet** controller ensures the desired Pod count; the runtime **does not create replacement Pods on other Nodes itself**. When load increases and HPA changes replicas, the runtime merely launches the new Pods assigned to each Node by kubelet; CRI **does not calculate replica counts to autoscale**.

## 9. Hands-on: inspecting the runtime Kubernetes is using

The hands-on steps primarily use **read-only inspection commands without altering runtime configuration**. Examples assume Linux Nodes running containerd or CRI-O; shells and paths may differ across operating systems and distributions.

### 9.1. Step 1 — Observe from the Kubernetes API

First verify the target cluster/context:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
~~~

In the output of `kubectl get nodes -o wide`, there is usually a `CONTAINER-RUNTIME` column, illustrated below:

~~~text
NAME       STATUS   ROLES    VERSION   CONTAINER-RUNTIME
worker-1   Ready    <none>   v1.xx.x   containerd://1.x.x
worker-2   Ready    <none>   v1.xx.x   cri-o://1.x.x
~~~

**This is sample data, not output from a live cluster.** In practice, many clusters use one consistent runtime across all worker Nodes; displayed details depend on Kubernetes and the distribution.

You can read a Node's runtime field directly:

~~~bash
kubectl get node NODE_NAME -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl describe node NODE_NAME
~~~

Replace `NODE_NAME` with an actual Node name. These commands **do not** reveal socket paths, cgroup drivers, or OCI runtime settings on the Node. Reading those details may require host-level access.

### 9.2. Step 2 — Read Pod status before dropping down to the runtime

If the cluster has test workloads, inspect:

~~~bash
kubectl get pods -A -o wide
kubectl -n NAMESPACE describe pod POD_NAME
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp
~~~

In the commands, replace `NAMESPACE` and `POD_NAME` with real values for a workload you are permitted to inspect. Distinguish:

- `Pending` due to **not yet being assigned a Node by the scheduler**: inspect scheduling/resources first rather than blaming the runtime.
- Pod has a Node yet remains `ContainerCreating`: check sandbox, CNI, image, mounts, and runtime events.
- `ImagePullBackOff`: focus on registry and image.
- `CrashLoopBackOff`: the container ran and exited repeatedly; inspect logs, exit code, probes, and OOM.
- Pod `Running` with `Ready=False`: does not mean the runtime failed to run the container; check readiness and app dependencies.

### 9.3. Step 3 — On a Linux Node, verify sockets and services

Perform only on Nodes **you are authorized to administer**. In managed Kubernetes, OS access may be restricted; if so, use only `kubectl` and provider-supported observability tools.

Common endpoints:

| Runtime | Typical Linux CRI endpoint |
| --- | --- |
| containerd | `unix:///run/containerd/containerd.sock` |
| CRI-O | `unix:///var/run/crio/crio.sock` or equivalent path via `/run` |

These are example paths, not mandatory values across every distribution. The runtime endpoint configured for kubelet must point to **the service actually speaking CRI**, not just any Unix socket named after a container runtime.

If the Node uses systemd and you have appropriate permissions:

~~~bash
systemctl status kubelet
systemctl status containerd
systemctl status crio
~~~

Only one of `containerd`/`crio` may exist on a Node; a missing-service message for the other **is not an error**. On non-systemd Nodes, inspect via the appropriate process manager.

### 9.4. Step 4 — Use crictl to inspect the CRI view

**`crictl`** is a CLI interacting directly with CRI for Node diagnostics. It does not replace `kubectl`, does not go through the Kubernetes API, and does not enforce Kubernetes RBAC on local sockets. Accessing the runtime socket usually requires elevated OS privileges.

Example with **containerd**:

~~~bash
sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  info

sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  pods

sudo crictl \
  --runtime-endpoint unix:///run/containerd/containerd.sock \
  --image-endpoint unix:///run/containerd/containerd.sock \
  ps -a
~~~

With **CRI-O**, change both endpoints to `unix:///var/run/crio/crio.sock` if that is the Node's actual socket. Default endpoints can be configured in `/etc/crictl.yaml` to avoid repeating flags, though editing configuration files must follow Node administration procedures; this lesson uses read-only commands only.

Other inspection commands:

~~~bash
# Example when crictl already has the proper CRI endpoints configured.
sudo crictl images
sudo crictl pods
sudo crictl ps -a
sudo crictl inspectp POD_SANDBOX_ID
sudo crictl inspect CONTAINER_ID
sudo crictl logs CONTAINER_ID
~~~

`POD_SANDBOX_ID` and `CONTAINER_ID` are IDs returned by `crictl pods`/`crictl ps -a`, **different** from the Kubernetes Pod name. `inspectp` reads a Pod sandbox; `inspect` reads a container. `crictl logs` can read container instance logs on the Node, though log retention depends on runtime/log rotation and container lifecycle.

In production environments, **never** directly run `crictl rm`, `crictl rmp`, `crictl stop`, `ctr tasks kill`, or image deletions to "clean up" kubelet-managed workloads unless executing an explicitly approved Node recovery runbook. Low-level edits can cause actual state to drift from what Kubernetes is trying to maintain.

### 9.5. Step 5 — Correlate Kubernetes and CRI

If you need to identify a specific Pod's container, read the container ID from the API server:

~~~bash
kubectl -n NAMESPACE get pod POD_NAME \
  -o jsonpath='{.status.containerStatuses[*].containerID}{"\n"}'
~~~

Output usually looks like:

~~~text
containerd://<id>
~~~

or:

~~~text
cri-o://<id>
~~~

`<id>` is the container ID; the prefix is the scheme reported by the runtime. On **the exact Node where the Pod is assigned**, use `crictl ps -a` and `crictl inspect` to cross-check the ID, Pod sandbox, image, creation time, and exit reason. If the Pod was rescheduled onto another Node, you must access the **new Node** to inspect the new container.

When inspecting IDs, keep in mind:

- **Kubernetes Pod UID** identifies the Pod object in the API.
- **PodSandbox ID** identifies the sandbox managed by the CRI runtime.
- **Container ID** identifies a specific container instance.

Restarting a container usually changes the container ID while keeping the Pod UID. Replacing a Pod produces a new UID and a new sandbox. Because IDs belong to different layers, do not compare ID strings as if they refer to the same object type.

## 10. Analyzing incidents by which layer is failing

When a Pod fails to start, **read Events from Kubernetes first**, then drill down to the proper Node layer. A practical path:

~~~mermaid
flowchart TD
    A["Pod not serving"] --> B{"Pod assigned a Node?"}
    B -- "No" --> S["Check scheduler, quota,<br/>requests, taints/affinity"]
    B -- "Yes" --> C{"Image error?"}
    C -- "Yes" --> I["Check registry, DNS,<br/>imagePullSecrets, tag, cert"]
    C -- "No" --> D{"FailedCreatePodSandBox?"}
    D -- "Yes" --> N["Check CRI runtime,<br/>CNI, and Pod network"]
    D -- "No" --> E{"Container started?"}
    E -- "No" --> O["Read create/start error,<br/>OCI, mounts, security, storage"]
    E -- "Yes" --> P["Check logs, OOM, probes,<br/>ready/Service endpoints"]
~~~

### Symptom and investigation table

| Symptom | Priority layer to inspect | Useful signals/commands |
| --- | --- | --- |
| Node `NotReady` reporting inactive runtime | Kubelet ↔ CRI endpoint/runtime service | `kubectl describe node`; on Node check service and kubelet/runtime logs |
| Kubelet reports unable to connect to CRI socket | Endpoint/socket/permissions or dead runtime | Verify actual socket path, daemon status, CRI version |
| Pod `Pending` with `FailedScheduling` | Scheduler/Node capacity | `kubectl describe pod`; requests, taints, affinity, topology, quota |
| `FailedCreatePodSandBox`, network setup errors | CRI sandbox/CNI | Pod events, kubelet/runtime logs, CNI config/plugin, and IP allocation |
| `ErrImagePull` / `ImagePullBackOff` | ImageService, registry, auth | Image name/tag, imagePullSecrets, network, registry certs |
| `CreateContainerError` or `RunContainerError` | Container/OCI runtime config | Pod events, runtime logs, mounts, security context, cgroups |
| `CrashLoopBackOff` | Application, probes, resources | `kubectl logs --previous`, exit code, `OOMKilled`, liveness |
| Pod `Running` yet `0/1 Ready` | Readiness/application | `kubectl describe pod`, readiness endpoint, dependencies |
| Pod Ready yet unreachable via Service | Service/EndpointSlice/CNI/network policy | Selector, EndpointSlice, DNS, dataplane, NetworkPolicy |
| Running Pod or starting Pod has volume mount errors | Kubelet volume manager/CSI/storage | `FailedMount`, CSI driver, PV/PVC, mount permissions |

A socket error example:

~~~text
kubelet needs CRI RuntimeService
  → configured runtime endpoint does not exist
  → gRPC connection fails
  → kubelet cannot manage containers as expected
  → Node may report container runtime not ready
~~~

The fix is not deleting Pods repeatedly. First verify the runtime daemon is running, the socket path is valid, permissions are correct, API version/compatibility matches, and logs are clear.

An image error example:

~~~text
RunPodSandbox may succeed
  → PullImage fails because registry returns unauthorized
  → container is not created/started
  → Pod displays ErrImagePull or ImagePullBackOff
~~~

The fix is correcting registry credentials/`imagePullSecrets`, image/tag, or access permissions. Restarting the containerd/CRI-O daemon repeatedly in this case usually will not resolve the root cause.

### 10.1. What do Node logs add?

On a Linux Node using systemd, if permitted:

~~~bash
sudo journalctl -u kubelet -n 100 --no-pager
sudo journalctl -u containerd -n 100 --no-pager
sudo journalctl -u crio -n 100 --no-pager
~~~

Inspect only the services that actually exist and apply to the Node under investigation. Kubelet logs typically show failed CRI calls or why a sandbox/container could not be created. Runtime logs help clarify image, OCI runtime, storage, plugin, socket connection, or CNI errors. Meanwhile, `kubectl logs` primarily shows **stdout/stderr of the application process**; both log sources serve different layers.

Not every cluster allows SSH access to Nodes or journal inspection. When access is unavailable, rely on Pod events, Node conditions, and provider-managed logging/observability.

## 11. Safe operations and compatibility

### 11.1. The CRI socket is a high-privilege surface

The CRI socket allows issuing container/image management requests on a Node. Anyone with access to the local socket can gain significant capability to affect workloads and the Node environment. **Kubernetes RBAC governs Kubernetes API access; it does not automatically protect direct access to the host's CRI socket.**

Principles to apply:

- Restrict Node and runtime socket access following least privilege.
- Do not mount the runtime socket into application Pods unless there is a special, security-reviewed requirement.
- Do not expose the runtime socket over an external network merely for monitoring convenience.
- Prefer observing via the API, managed Node tooling, and metrics/log collection systems.
- Control user namespaces, capabilities, seccomp, AppArmor/SELinux, read-only rootfs, and security contexts aligned with your threat model.

**Container sandboxes are not by default a security boundary equivalent to virtual machines.** Linux containers typically share the Node kernel. If workloads demand stronger isolation, evaluate `RuntimeClass` and runtime handlers supporting stronger sandboxing; the capability must actually be configured on Nodes.

### 11.2. RuntimeClass selects a handler, not an arbitrary Node

`RuntimeClass` is an API object used to associate a runtime handler name with a Pod. Illustrative example:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: kata
---
apiVersion: v1
kind: Pod
metadata:
  name: example
spec:
  runtimeClassName: sandboxed
  containers:
    - name: app
      image: nginx:1.27-alpine
~~~

**Do not apply this manifest verbatim** if the cluster does not yet have a `kata` handler and corresponding runtime configured on Nodes eligible for scheduling; the handler name is just an example. RuntimeClass can be paired with appropriate scheduling/overhead settings, while specific runtimes and Nodes must support it. A cluster can use different handlers for different workload classes while kubelet still calls CRI.

### 11.3. Cgroups and resource limits

Kubernetes relies on kubelet and the runtime configuring and observing appropriate cgroups to enforce requests/limits and manage container resources. On systemd-based systems, pay close attention to matching **cgroup drivers** between kubelet and the runtime. On newer Kubernetes/runtime generations, driver detection or propagation mechanisms may vary; follow guidance for your specific version and distribution.

Changing a runtime without checking cgroup driver, cgroup v1/v2, kernel, and security/storage settings can cause container creation failures or erratic resource accounting.

### 11.4. Upgrading and operating Nodes

Before upgrading kubelet/containerd/CRI-O:

1. Check the support matrix across the Kubernetes distribution, runtime, OS, and CNI/CSI.
2. Verify the CRI API version required by kubelet is provided by the runtime; validate exact runtime endpoint configuration.
3. Assess upgrade impact on the image store, snapshotter/storage driver, sandbox image, networking, and logs.
4. Prepare an appropriate Node replacement or maintenance/drain plan, ensuring workloads have replicas across other failure domains.
5. Monitor Node conditions, Pod readiness, Events, and metrics after each rollout wave.

In multi-Node clusters, rolling updates sequentially while observing workloads reduces blast radius. Remember, however, that **PodDisruptionBudgets handle only certain voluntary disruptions**, not every runtime crash or Node power outage.

### 11.5. When to act directly at the runtime layer?

In normal operations, use the Kubernetes API to create/delete/scale/roll out Pods and Deployments; kubelet forwards requests via CRI. The runtime layer should be reserved for **deep observation and investigation**, or Node rescue actions following an approved runbook.

If you directly delete a container with a runtime tool, kubelet/controllers may try to recreate it because the desired state remains. While investigating an incident, making low-level changes before collecting logs/events can destroy evidence and make cluster state harder to explain.

## 12. Practice questions and scenarios

### Self-check questions

1. Why is CRI an **interface** while containerd and CRI-O are **implementations**? How does swapping runtimes affect kubelet?
2. Distinguish `RunPodSandbox`, `CreateContainer`, and `StartContainer`. Why are Pod sandbox ID and container ID not the same object?
3. When a Pod shows `ErrImagePull`, do you prioritize checking ImageService, CNI, or the application? Explain.
4. Does containerd namespace `k8s.io` mean the same thing as Kubernetes Namespace `kube-system`? Why not?
5. What are the differences among `runc`, containerd, and CRI-O?
6. A Node displays `containerd://...`, yet `docker ps` is empty. Can you conclude no Pods are running?
7. If a Pod has a Node assigned and reports a CNI-related `FailedCreatePodSandBox` event, which component should be investigated?
8. Why does HPA increasing replica counts not mean the active runtime will automatically add worker Nodes?
9. Can `crictl` be used from any workstation that has `kubectl`? What conditions on location, endpoint, and privileges are required?
10. Why does changing the runtime on a production Node require a maintenance plan rather than merely editing a socket name?

### Practice scenario A — Separating runtime errors from application errors

You observe:

~~~text
Node worker-3: NotReady
Pod web-1: ContainerCreating
Events: FailedCreatePodSandBox
Kubelet log: unable to connect to runtime endpoint
~~~

Establish an inspection order: kubelet status, runtime daemon, CRI socket path and permissions, then API version and CNI networking. Why is increasing the Deployment's replica count not a fix for the root cause?

**Hint:** kubelet cannot reach RuntimeService; you cannot assume Pods are getting valid sandboxes/containers on that Node. Additional Pods only help maintain service if they become ready on healthy Nodes; the Node layer still needs fixing.

### Practice scenario B — Do not confuse CRI with OCI

A Pod reports:

~~~text
CreateContainerError: OCI runtime create failed
~~~

This error shows the request traversed part of the CRI path, yet the OCI container-creation step failed to complete. Inspect detailed Pod Events and runtime logs, mounts, user/capabilities, seccomp, cgroups, and container configuration. Why should you not jump straight to "CRI version mismatch"?

**Hint:** CRI worked well enough to pass the request to the runtime; the error arose deeper during process preparation/creation. Rely on the full error message to pinpoint the source.

### Practice scenario C — Selecting a runtime

An operations team is preparing a Kubernetes cluster and evaluating containerd vs. CRI-O. Build an evaluation table covering: distribution support, CRI compatibility, security features, logging, cgroups, OCI runtime, CNI/CSI, image registries, upgrade procedures, and team support capabilities.

**Hint:** do not decide merely on "runtime X feels lighter." Define operational requirements and run benchmarks/tests on the actual configuration if performance is a deciding factor.

## Key Takeaways

- **Kubelet** on each Node watches assigned Pods and sends sandbox/container/image lifecycle requests via **CRI**.
- **CRI** is an API contract comprising services like `RuntimeService` and `ImageService`; it is **not** a standalone runtime.
- **containerd** and **CRI-O** are two runtime choices that implement CRI for Kubernetes. containerd is a general-purpose runtime with CRI integration; CRI-O focuses specifically on serving as a Kubernetes runtime.
- Runtimes coordinate with an **OCI runtime** to launch processes, with **CNI** to configure Pod networking, and alongside Kubernetes components/**CSI** to fulfill storage requirements.
- Errors in the **scheduler**, **CRI socket**, **CNI**, **image pull**, **OCI runtime**, or **application** must be distinguished using Pod Events, Node conditions, `kubectl`, `crictl`, and logs from the right layer.
- Safe operations require securing runtime sockets, ensuring cgroup/API compatibility, controlling versions, and performing Node maintenance by runbook.

The core lesson of cluster architecture is **separating orchestration and desired state from local container execution**. Thanks to CRI, kubelet maintains a standard way to interact with runtimes such as containerd or CRI-O, while operations teams can isolate incidents to the exact failing layer instead of blaming all Pod errors on "Kubernetes" or "Docker."
