# Linux vs. Windows Nodes and CPU Architecture Differences When Placing Workloads

In a Kubernetes cluster, worker nodes can differ in **operating system (OS)**, **CPU architecture**, resources, and supporting components. A workload running smoothly on Linux x86-64 will not necessarily run on Linux ARM64, and certainly cannot implicitly reuse the exact same container image to run on Windows. Yet Kubernetes still provides a consistent API to declare, schedule, and observe these workloads.

This lesson belongs to the **Cluster Architecture** chapter of the Kubernetes orchestration path: from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Its focus is selecting appropriate nodes for workloads, understanding the boundary between **desired state** and **actual state**, and deploying/troubleshooting safely.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish the roles, compatibility, and limits of **Linux nodes** and **Windows nodes**.
- Explain **amd64**, **arm64**, and selecting the matching container image variant.
- Use **kubernetes.io/os** and **kubernetes.io/arch** labels with **nodeSelector**, **nodeAffinity**, taints, and tolerations.
- Know when to use a single multi-architecture Deployment and when to split workloads into separate node pools or Deployments.
- Inspect manifests, observe Pod node placement, and analyze image, scheduling, Windows host, and native dependency errors.

## 2. Two independent compatibility dimensions: OS and CPU architecture

A container image has a **platform** defined by operating system and CPU architecture:

~~~text
platform = OS / architecture

Examples: linux/amd64
          linux/arm64
          windows/amd64
~~~

**OS** determines the kernel and system APIs a process uses. **Architecture** determines the machine instruction set the compiled binary executes. Even though both **amd64** and **arm64** are 64-bit architectures, they do not share the same instruction set.

| Node platform | Suitable workload example | What to verify |
| --- | --- | --- |
| **linux/amd64** | Linux containers for x86-64 servers | Linux x86-64 images, runtime, libraries, and drivers |
| **linux/arm64** | Linux containers for AArch64 | Image publishes an ARM64 variant; compatible native libraries, JIT, and SIMD |
| **windows/amd64** | Windows containers on supported Windows workers | Windows base image, matching host OS version, and compatible runtime |
| **windows/arm64** | Do not assume broad support | Use only after verifying the exact Kubernetes distribution, Windows host, runtime, and image |

A Linux container cannot run directly on a Windows worker, and a Windows container cannot run directly on a Linux worker in the standard Kubernetes node model. Likewise, a binary compiled for ARM64 cannot run natively on AMD64 simply by changing a label or Kubernetes manifest.

### CPU architecture vs. CPU capacity

The label **kubernetes.io/arch: arm64** specifies the instruction set. Meanwhile, **resources.requests.cpu: 500m**, **resources.limits.cpu**, and **node.status.allocatable.cpu** describe compute capacity. A node with the right architecture but insufficient CPU still cannot host the Pod; conversely, a node with abundant CPU but the wrong architecture will not let the binary execute.

## 3. How do Linux nodes and Windows nodes differ?

kube-apiserver accepts Kubernetes API declarations; the scheduler chooses nodes; kubelet on each node works with the container runtime to execute Pods. These components share the desired-state model, yet container execution depends on the OS.

| Aspect | Linux worker | Windows worker |
| --- | --- | --- |
| Kernel | Linux kernel | Windows kernel |
| Typical isolation primitives | Linux namespaces, cgroups, kernel security modules | Windows container isolation via Windows container components |
| Container images | **linux/...** platform images | **windows/...** platform images |
| Commands, paths | ELF binaries, Linux shells, **/** | Windows executables/DLLs, **C:\**, cmd/PowerShell depending on image |
| Users and process privileges | UID/GID, Linux capabilities, seccomp, AppArmor/SELinux per config | Windows accounts, Windows security options, optionally gMSA |
| Host networking | Linux-capable CNI and dataplane | CNI and dataplane features must support Windows |
| Storage | Linux CSI drivers, filesystems, and mounts | CSI drivers and mount types must support Windows |
| System agents/DaemonSets | Can use agents relying on **/proc**, cgroups, eBPF, iptables | Need Windows-built agent variants; avoid Linux-only assumptions |
| Kubernetes features | Most features ship and mature first on Linux | Certain fields/features have version and runtime limitations |

In clusters with Windows workers, **the control plane typically runs on Linux**; Windows serves as worker nodes executing Windows Pods where supported by the Kubernetes distribution. Windows kubelet still exchanges Pod/Node status with the Kubernetes API just like Linux kubelet.

~~~mermaid
flowchart LR
    API["Kubernetes API and control plane"] --> S["kube-scheduler"]
    S --> L1["Linux pool: amd64"]
    S --> L2["Linux pool: arm64"]
    S --> W["Windows pool: amd64"]
    L1 --> P1["Linux amd64 Pod"]
    L2 --> P2["Linux arm64 Pod"]
    W --> P3["Windows amd64 Pod"]
~~~

The diagram highlights platform-based placement. In reality, the scheduler also evaluates requests, taints, affinity, and other constraints—not solely OS/architecture labels.

### 3.1. Specific requirements of Windows nodes

- **Windows base image and host compatibility:** Windows containers commonly run under process isolation and require version compatibility between the Windows host OS and container base image. Tags like **ltsc2022** must be checked against your specific Windows Server host build.
- **Security context:** Linux settings like UID/GID, capabilities, and seccomp do not have identical semantics on Windows. Windows uses Windows identity models and corresponding **windowsOptions** fields.
- **System agents:** DaemonSets relying on Linux binaries or Linux kernel features cannot work on Windows merely by altering **nodeSelector**. Dedicated Windows-native images/agents are needed.
- **Networking and storage:** support for NetworkPolicy, CNI, CSI, and volume types depends on plugins, distribution, and version. Verify independently rather than assuming Linux parity on Windows.
- **HostProcess containers:** specialized containers for Windows host-level tasks carrying elevated privileges. They are not a one-to-one equivalent of Linux privileged containers.

Windows limitations evolve across Kubernetes releases and cluster providers. For production designs, verify the exact compatibility matrix across **Kubernetes version + Windows Server version + container runtime + CNI/CSI + image**.

## 4. How do amd64 and arm64 affect applications?

**amd64** is the Kubernetes/OCI name for x86-64, while **arm64** denotes AArch64. Some OS tools report **x86_64** or **aarch64**; when writing nodeSelector rules, use the exact Kubernetes labels **amd64** or **arm64**.

| Application type | Cross-architecture portability | Risks to verify |
| --- | --- | --- |
| Go, Rust, C/C++ | Compiled per target architecture | Native libraries, CGO, SIMD, build flags, toolchains |
| Java | Bytecode is portable | JDK/JRE base image, JNI, native agents, native libraries |
| Node.js, Python | Source code is often reusable | Native packages, runtimes, and architecture-specific wheels/binaries |
| Modern .NET | Can support multi-platform targets | Runtime images and dependencies; Windows APIs if used |
| Legacy .NET Framework | Typically tied to Windows | Windows images and Windows workers |
| ML, cryptography, media processing | Pipeline and environment dependent | SIMD instructions, GPU/accelerators, drivers, real-world throughput |

Never pick ARM64 purely expecting cost savings without benchmarking and testing builds. Applications using native dependencies, drivers, custom SIMD instructions, or prebuilt binaries must be tested for each target.

## 5. Container images must match OS and CPU

An OCI registry can publish a single image tag covering multiple platform variants via an **image index / manifest list**:

~~~text
registry.example.com/team/api:1.4.0
  ├── linux/amd64   -> manifest and layers for x86-64
  ├── linux/arm64   -> manifest and layers for ARM64
  └── windows/amd64 -> Windows manifest/layers if built and included
~~~

When kubelet instructs the runtime to pull an image, the container runtime selects the variant matching the node's platform if published in the registry. **A multi-architecture image tag does not imply both Linux and Windows are supported**: many images only ship Linux amd64/arm64. If a matching variant is absent, pulling or creating the container can fail.

Inspect published platforms with Docker Buildx when you have registry access:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.0
~~~

Example building a multi-architecture **Linux** image with a compatible builder logged into a registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.4.0 \
  --push .
~~~

This example uses Bash line continuations. The Dockerfile, base image, and dependencies must build cleanly for both targets; builders may need native multi-arch workers or cross-compilation/emulation. Building Windows images generally requires a suitable Windows build environment; you cannot simply append **windows/amd64** to the command above and expect a valid Windows image.

In production, use immutable versions or **digests**. When pinning a multi-arch digest, distinguish whether you are pinning the **index digest** (retaining platform selection across the index) or a single-architecture **manifest digest**.

## 6. How does Kubernetes place Pods onto the right node?

Every node normally carries standard labels:

~~~yaml
kubernetes.io/os: linux
kubernetes.io/arch: amd64
~~~

Inspect node labels and conditions with:

~~~bash
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl describe node <ten-node>
~~~

### 6.1. nodeSelector

Example Pod constrained strictly to **Linux amd64 nodes**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-amd64-demo
  namespace: os-arch-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: web
      image: nginx:1.27.5
      ports:
        - containerPort: 80
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
~~~

**nodeSelector** enforces an **AND** across both labels: the node must be Linux and amd64. If you only require Linux, you can omit the architecture label, provided the image and all dependencies support **every Linux architecture** the scheduler might select.

If no eligible node exists, kube-apiserver can still accept the Pod creation request, while the Pod stays **Pending** because the scheduler cannot place it. API write success does not mean the container ran.

### 6.2. nodeAffinity for multiple architectures

With a Linux image supporting both amd64 and arm64, you can use affinity:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
            - key: kubernetes.io/arch
              operator: In
              values: ["amd64", "arm64"]
~~~

This snippet sits under **Pod `spec.affinity`**. Multiple **matchExpressions** inside one **nodeSelectorTerm** combine with AND; multiple terms combine with OR. **requiredDuringSchedulingIgnoredDuringExecution** is a hard constraint at scheduling time. **preferredDuringSchedulingIgnoredDuringExecution** is a soft preference.

### 6.3. spec.os.name does not replace scheduling constraints

A Pod can declare its target OS:

~~~yaml
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
~~~

**spec.os.name** identifies the intended OS for API validation and platform-appropriate handling. To make the scheduler pick the right OS, still specify **nodeSelector** or **nodeAffinity** on **kubernetes.io/os**. Never rely solely on **spec.os.name** for node selection.

### 6.4. Taints and tolerations

Suppose an administrator places a custom taint on a Windows node pool:

~~~text
os=windows:NoSchedule
~~~

A Pod intended for that pool may need:

~~~yaml
nodeSelector:
  kubernetes.io/os: windows
  kubernetes.io/arch: amd64
tolerations:
  - key: os
    operator: Equal
    value: windows
    effect: NoSchedule
~~~

**A toleration lets a Pod bypass a taint; it does not by itself select Windows nodes.** The taint **os=windows** is only an illustrative cluster convention, not a mandatory default taint in every cluster.

## 7. Two illustrative Deployment manifests

These manifests use namespace **os-arch-lab**; run only on a prepared test cluster. In production, adjust images/versions, resource requests, security policies, and environment constraints.

### 7.1. Linux Deployment supporting amd64/arm64

File **linux-web.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: linux-web
  namespace: os-arch-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: linux-web
  template:
    metadata:
      labels:
        app: linux-web
    spec:
      os:
        name: linux
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: nginx
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
~~~

This Deployment does not lock the CPU architecture. The scheduler may choose either Linux amd64 or arm64 nodes if other constraints pass. **Before running multi-arch**, verify the exact image tag and all dependencies have matching variants. If you want strictly ARM64, update **nodeSelector** in the Pod template to:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: arm64
~~~

When changing the Pod template, Deployment rolls out new Pods per update strategy; running Pods are never "migrated" live from amd64 to ARM64 CPUs.

### 7.2. Windows Deployment, applied only when suitable Windows workers exist

File **windows-diagnostics.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: windows-diagnostics
  namespace: os-arch-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: windows-diagnostics
  template:
    metadata:
      labels:
        app: windows-diagnostics
    spec:
      os:
        name: windows
      nodeSelector:
        kubernetes.io/os: windows
        kubernetes.io/arch: amd64
      containers:
        - name: diagnostics
          image: mcr.microsoft.com/windows/servercore:ltsc2022
          command: ["cmd.exe", "/S", "/C"]
          args: ["ping -t 127.0.0.1"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
~~~

The **Windows Server Core ltsc2022** image is chosen solely to illustrate running `cmd.exe` inside a Windows container. Before deploying, check **Windows Server host build, base image compatibility, kubelet/containerd, and cluster policies**. If the host is incompatible with tag **ltsc2022**, choose a base image/host pair matching the support matrix. The ping loop merely keeps a test process alive and is not a production workload. If the Windows pool uses taints, add matching tolerations.

**Never mix Linux containers and Windows containers inside the same Pod.** All containers in a Pod run on **the same node** and share that node's kernel environment. If a system combines a Windows service and a Linux sidecar/agent, split them into separate Pods/Deployments and communicate over a Kubernetes Service or suitable network mechanism.

## 8. Networking, storage, security, and autoscaling also shape placement

Picking the right node labels is only **necessary, not sufficient**. Workloads also rely on ecosystem support around the node.

| Area | Verification question | Impact |
| --- | --- | --- |
| CNI/NetworkPolicy | Does the plugin support that OS and required networking features? | Pods may run while traffic/policies behave unexpectedly |
| CSI/volumes | Are the CSI driver, filesystem, access mode, and mount paths supported? | Pods can stall at volume mounting |
| Security context | Are Linux/Windows security options valid for the runtime? | Pods get rejected or containers fail to start |
| DaemonSets/agents | Do logging, metrics, tracing, and security agents have matching OS/arch images? | Nodes may lack monitoring or security coverage |
| CPU/memory | Do requests/limits fit available node capacity? | Pods stay Pending or suffer resource shortages |
| Node provisioning | Do new node pools carry expected labels, taints, and OS versions? | Autoscalers may fail to add eligible nodes |
| Availability/rollouts | Are there enough nodes of the same platform for replicas, disruption, and surge? | Deployment fails to reach desired Ready replicas |

### Separating node pools by platform

A typical cluster layout:

~~~text
Cluster
├── linux-amd64-pool
├── linux-arm64-pool
└── windows-amd64-pool  (if supported by distribution)
~~~

Use the standard **kubernetes.io/os** and **kubernetes.io/arch** labels for platform constraints and organization-managed labels for pool roles. Custom taints can isolate specialized pools, paired cleanly with selectors and tolerations.

### HPA and Cluster Autoscaler do different jobs

**HPA** can raise **spec.replicas** based on metrics, yet cannot ensure new Pods have places to run. When a Pod requires **windows/amd64** and the cluster has zero spare Windows capacity, new Pods remain Pending even as HPA raises replicas. Node provisioning (such as Cluster Autoscaler or equivalent) needs accurate **node pool templates, labels, taints, limits, and instance types** to determine whether eligible nodes can be added.

When a pool scales to zero, accurate labels/taints on the template node are crucial so a Pending Pod triggers provisioning the right node type. Autoscaling also will not build multi-arch images or resolve Windows host/base-image mismatches.

### Safe rollouts in multi-platform clusters

Before bumping an image, verify the new image publishes all required platforms. For apps running on both amd64 and arm64, canary per architecture first, watching Ready replicas and native dependency errors. When resource requests, rollout pace, or SLOs differ by architecture, split into **two Deployments**. Between Windows and Linux, differences in Pod templates and images usually make separate Deployments the clearest design.

## 9. Hands-on lab: inspecting nodes and observing scheduling results

**Prerequisites:** A test cluster, kubectl, permissions to inspect nodes, and permissions to create Deployments in the lab namespace. Perform Windows steps only if compatible Windows workers and images exist. Never add or remove taints on production nodes just for lab exercises.

### Step 1 — Inspect context and node platforms

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
~~~

Note which nodes belong to **linux/amd64**, **linux/arm64**, and **windows/amd64**. If your cluster has only Linux amd64 nodes, you can still study the ARM64/Windows YAML without expecting those Pods to run.

### Step 2 — Create a test namespace

~~~bash
kubectl auth can-i create namespaces
kubectl create namespace os-arch-lab
kubectl auth can-i create deployments -n os-arch-lab
~~~

If you lack permission to create namespaces, use an assigned namespace and update **metadata.namespace** in the manifests. If the namespace already exists, verify it is strictly your lab space.

### Step 3 — Validate and deploy the Linux manifest

~~~bash
kubectl apply --dry-run=server -f linux-web.yaml
kubectl apply -f linux-web.yaml
kubectl -n os-arch-lab get deployments,pods -o wide
kubectl -n os-arch-lab rollout status deployment/linux-web --timeout=120s
~~~

**--dry-run=server** lets the API server validate the request without persisting it; it does not verify node capacity. If the rollout stalls, inspect events rather than re-applying repeatedly.

### Step 4 — Verify placed nodes and scheduling errors

~~~bash
kubectl -n os-arch-lab get pods -o wide
kubectl -n os-arch-lab describe deployment linux-web
kubectl -n os-arch-lab get events --sort-by=.metadata.creationTimestamp
~~~

Cross-check each Pod's **NODE** column against the OS/arch labels from Step 1. When a Pod stays Pending, run **kubectl -n os-arch-lab describe pod <ten-pod>** to read scheduler events; when a Pod is bound yet fails to start, inspect image and kubelet/runtime events.

### Step 5 — Test ARM64 or Windows if supported nodes exist

Change the Linux nodeSelector to **linux/arm64** as in section 7.1 and reapply:

~~~bash
kubectl apply -f linux-web.yaml
kubectl -n os-arch-lab rollout status deployment/linux-web --timeout=120s
~~~

If you want to test Windows and have verified host/image compatibility:

~~~bash
kubectl apply --dry-run=server -f windows-diagnostics.yaml
kubectl apply -f windows-diagnostics.yaml
kubectl -n os-arch-lab get pods -o wide
~~~

Never force a Windows image onto a Linux node when no Windows worker is available. Adjust environment prerequisites or skip that step.

### Step 6 — Clean up lab workloads

~~~bash
kubectl -n os-arch-lab delete deployment linux-web --ignore-not-found
kubectl -n os-arch-lab delete deployment windows-diagnostics --ignore-not-found
~~~

Only delete the entire namespace if you created it exclusively for this lab and it contains no resources belonging to others.

## 10. Troubleshooting by layer

Check sequentially: **Did the API accept the object? → Did the scheduler assign a node? → Did the runtime pull and start the container? → Is the app Ready?**

| Symptom | Likely cause | Inspection path |
| --- | --- | --- |
| Pod Pending, reporting node selector/affinity mismatch | No node with compatible OS/arch | Compare Pod spec against node labels |
| Pending, untolerated taint | Pool carries a taint the Pod lacks toleration for | Check node taints and Pod tolerations |
| Pending, insufficient cpu/memory | Matching nodes lack capacity | Check requests, allocatable, and node autoscaling |
| ImagePullBackOff/ErrImagePull | Image tag, registry, auth, or missing platform manifest | Pod events; inspect image index and pull credentials |
| **exec format error** | Binary/entrypoint built for wrong CPU architecture or OS | Check build target, image platform, and native dependencies |
| Windows container creation fails | Windows host and base image incompatible, runtime/config error | Check Windows build, image tag, kubelet/containerd events |
| CrashLoopBackOff | App exiting, command/path/native dependency bug | Logs, exit code, config, and runtime |
| Running yet not Ready | Readiness, networking, or dependency failure | Pod conditions, logs, events, Service endpoints |

Useful inspection commands:

~~~bash
kubectl -n os-arch-lab get pods -o wide
kubectl -n os-arch-lab describe pod <ten-pod>
kubectl -n os-arch-lab logs <ten-pod> --all-containers=true --previous
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
~~~

**--previous** only yields data if the container ran previously; when images fail to pull, inspect **Events** instead of logs.

### Scenario 1: ARM64 Pod Pending

The Pod requires **kubernetes.io/arch=arm64**, yet ARM64 nodes do not exist, lack resources, or carry taints. Read scheduler events before suspecting the binary. If using a node provisioner, check pool templates, taints, and scaling limits.

### Scenario 2: Pod scheduled on ARM64 fails with exec format error

The scheduler assigned a node, yet the entrypoint or a native library was compiled for amd64. Inspect the OCI image index, Dockerfile/build pipeline targets, and all native binaries; fix the build and publish a matching image.

### Scenario 3: Windows Pod assigned to a node fails container creation

Verify the Windows **ltsc...** base image against the host OS build, container runtime, Windows-specific security context, command, mount paths, and kubelet events. You cannot solve it by relabeling Windows as Linux.

## 11. Platform selection decision flow

~~~mermaid
flowchart TD
    A["Does workload depend on Windows APIs/runtime?"] -->|Yes| W["Pick matching Windows workers and Windows image"]
    A -->|No| B["Do app and dependencies run on Linux?"]
    B -->|Unsure| T["Test runtime/native dependencies"]
    B -->|Yes| C{"Which architectures does the image support?"}
    C -->|amd64| X["Linux amd64 pool"]
    C -->|amd64 + arm64| M["Benchmark and select suitable Linux pools"]
    W --> D["Verify CNI, CSI, security, capacity, rollout"]
    X --> D
    M --> D
    T --> D
~~~

Examples:

- **Java API with pure Java dependencies:** choose Linux if runtime/agents support it; build Linux amd64/arm64 images, verify JNI and benchmark before allowing both pools.
- **.NET Framework app tied to Windows DLLs:** build a version-matched Windows image, place on Windows workers, and verify network/storage plugins before routing traffic.
- **Media-processing Job using custom SIMD:** measure throughput and verify native binaries/accelerators before migrating from amd64 to arm64; architecture affects both correctness and speed.

Once compatibility is proven, optimize cost, resources, and HA. Having two CPU architectures in a cluster provides no benefit if CI/CD does not publish matching images or workloads remain pinned by dependencies.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "amd64 and arm64 are both 64-bit, so one binary runs on both" | Build binaries/images for the exact instruction set or use a verified compatibility mechanism |
| "A multi-arch image definitely includes Windows" | Check the OCI image index; it may only contain linux/amd64 and linux/arm64 |
| "spec.os.name alone makes the scheduler pick the right node" | Use nodeSelector/nodeAffinity to enforce OS placement explicitly |
| "Having a toleration is enough to select the Windows pool" | Tolerations allow passing taints; selectors/affinity constrain the platform |
| "kubectl apply succeeding means Pods are running" | kube-apiserver persists desired state; scheduler/kubelet/runtime still have to execute it |
| "HPA increasing replicas automatically provisions ARM64/Windows nodes" | Compatible node pools and node provisioning must exist |
| "Windows container and Linux sidecar can share one Pod" | Containers in the same Pod share one node and kernel; separate into distinct Pods |
| "An image running fine on Linux x86-64 only needs a label swap for ARM64" | An ARM64 manifest and verification of runtime/native dependencies are required |

## 13. Self-check questions

1. A Pod requires a **linux/amd64** image, yet the scheduler places it on **linux/arm64** because the manifest omitted nodeSelector. Which layers can report errors, and how do you prevent this?
2. What is the difference between **kubernetes.io/arch: arm64** and **resources.requests.cpu: 500m**?
3. Why is **spec.os.name: windows** insufficient on its own to place a Pod onto Windows workers?
4. When a Windows Pod fails container creation despite landing on the right node, which compatibility dimensions must be verified?
5. Why does HPA not solve a shortage of ARM64 or Windows nodes on its own?
6. When migrating a Java application from Linux amd64 to ARM64, what components beyond source code need checking?
7. Why should Linux and Windows services run as separate Deployments/Pods?

**Remember:** Kubernetes unifies the API and desired-state model, yet workload execution depends on **OS, CPU architecture, images, runtimes, CNI/CSI, resources, and Pod placement policies**. Always verify node platforms, image manifests, and real Pod events to pick platforms and troubleshoot safely.
