# Selecting Kubernetes Versions and Checking Runtime, CNI, and CSI Compatibility

In the **Cluster Setup** chapter, the critical decision before creating or upgrading a cluster is selecting a **combination of versions that can operate together**, rather than simply picking the latest Kubernetes version. Kubernetes orchestrates Pods, Deployments, and Services based on desired state; however, creating Pods, networking them, and attaching volumes also depend on the node OS, container runtime, CNI, CSI, and cluster add-ons. An incompatible component can leave a Deployment existing in the API while Pods stay `Pending`, `ContainerCreating`, or unable to persist data.

Lesson objectives:

- Determine how to choose a suitable Kubernetes release based on support lifecycle, version skew policy, and application requirements.
- Distinguish the responsibilities of **CRI/runtime**, **CNI/networking**, and **CSI/storage**; recognize the dependency layers where they interact with kubelet.
- Build and verify a **compatibility matrix** before fresh installation, upgrades, or adding nodes.
- Perform pre-deployment checks, post-deployment checks, and practical troubleshooting using `kubectl`, `kubeadm`, `crictl`, and Kubernetes resources.
- Make an evidence-based `GO` / `NO-GO` decision with a safe recovery plan.

> **Principle:** Version compatibility is a relationship among **multiple components and specific configurations**. A component may work when installed standalone yet still be incompatible with the kernel, APIs, features, or security mechanisms of the target cluster.

## 1. Dependency Map: Kubernetes, CRI, CNI, and CSI

Kubernetes does not directly perform all low-level tasks. Kubelet needs a runtime to create containers, Pod networking needs a networking implementation, and workloads using storage need a system to attach/mount volumes.

~~~mermaid
flowchart TB
    USER["Operator / CI-CD"] --> API["kube-apiserver"]
    API --> SCH["kube-scheduler"]
    API --> CTRL["Controllers"]
    API --> KUBELET["kubelet on node"]
    KUBELET -->|"CRI (gRPC)"| RUNTIME["containerd / CRI-O"]
    RUNTIME -->|"Creates sandbox and containers"| CONTAINER["Pod sandbox + containers"]
    RUNTIME -->|"CNI plugin per runtime config"| CNI["CNI / Pod network dataplane"]
    KUBELET -->|"CSI node API"| CSI_NODE["CSI node plugin"]
    CTRL --> CSI_CTRL["CSI controller / external sidecars"]
    CSI_CTRL --> BACKEND["Storage system / cloud API"]
    CSI_NODE --> BACKEND
    CONTAINER -->|"Uses network interface and volumes"| APP["Running workload"]
    CNI --> APP
    CSI_NODE --> APP
~~~

The diagram shows a **conceptual** flow. In many CRI runtimes, the runtime or an integrated networking component invokes CNI to configure networking for the Pod sandbox. CSI has separate controller and node components; sidecars communicate with the Kubernetes API and the driver. Detailed architecture varies by distribution and plugin.

| Component | Key Integration Contract | Items to Verify |
| --- | --- | --- |
| **Kubernetes control plane** | API and compatibility policy among `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` | Minor/patch, removed APIs, admission behavior, etcd, add-ons |
| **kubelet** | Communication with API server, CRI, and CSI node plugin | Version skew with API, cgroups, node OS/kernel, volume support |
| **CRI runtime** | Kubernetes Container Runtime Interface; uses an OCI runtime underneath | CRI v1, socket, containerd/CRI-O release, cgroup driver, registry/images |
| **CNI** | Networking plugin interface for Pod sandboxes | Supported Kubernetes versions, runtime/CNI spec, kernel, Pod CIDR, Service routing, NetworkPolicy |
| **CSI** | Container Storage Interface between CO, driver, and sidecars | Driver version, sidecar versions, Kubernetes API, backend, StorageClass, topology |
| **Other add-ons** | Kubernetes API, CRDs, webhooks, and RBAC permissions | CoreDNS, metrics-server, ingress controller, GitOps, observability, operators |

**CRI, CNI, and CSI do not replace one another.** CRI creates/controls containers; CNI provides network connectivity for Pods; CSI attaches and manages storage lifecycle. A failure at one layer can block Pod creation even if the other layers are healthy.

## 2. Choosing a Kubernetes Version: Start from Requirements, Not the Latest Number

### 2.1. Distinguishing Major, Minor, and Patch

Kubernetes versions generally take the form `v1.MINOR.PATCH`:

- **Major:** major API generation; modern Kubernetes belongs to the `v1` line, though future rules should not be assumed.
- **Minor:** feature release; can change features, deprecate/remove older APIs, or change add-on compatibility requirements.
- **Patch:** focuses on bug fixes and security patches within a minor; you still need to read release notes to see whether changes affect a specific deployment.

**Choose a specific released patch version** and record it in deployment docs, images, automation, node pools, and upgrade plans. Do not use vague terms like "latest stable" in production IaC, because the same manifest could produce different clusters at two points in time.

### 2.2. Version Selection Criteria

1. **Support lifecycle:** check whether the minor still receives upstream Kubernetes security patches; if using managed Kubernetes, separately check provider end-of-support dates and allowed versions.
2. **Actual availability:** confirm the cluster creation tool, control-plane images, node images/AMIs, or OS packages contain the target patch version.
3. **Application/API:** list API versions, CRDs, admission webhooks, controllers/operators, and feature gates currently used by applications. Avoid picking a release that removes an API not yet migrated.
4. **Node OS and CPU architecture:** kernel, cgroups, container runtime, SELinux/AppArmor, `amd64`/`arm64` architectures, and Windows nodes if applicable.
5. **Networking:** whether the CNI/agent/operator release supports the target Kubernetes version, kube-proxy mode, dual-stack, NetworkPolicy, encryption, and kernel/eBPF requirements.
6. **Storage:** CSI driver, sidecars, storage backend, availability zone topology, mount options, snapshot/resize, and upgrade support.
7. **Upgrade path:** distance from the current version, sequential upgrade path, rollback or backup-recovery feasibility, and maintenance windows.

When using a managed service, **the provider's compatibility documentation can be stricter than upstream**. For example, a particular CNI version may support upstream Kubernetes yet not be certified for the managed service's cluster version or node image type.

### 2.3. Version Skew Policy Between Kubernetes Components

Version skew is the officially supported version difference between Kubernetes binaries. You cannot treat all Kubernetes components as a bundle to be updated arbitrarily.

| Component Pair | Practical Rule | What to Look Up Before Deploying |
| --- | --- | --- |
| API server ↔ API server (HA) | Keep skew small and follow the exact upgrade order | Allowed minor difference during control-plane rolling upgrades |
| `kube-apiserver` ↔ `kube-controller-manager` / `kube-scheduler` | Prefer the same minor/patch recommended by the distribution | Official skew range for the target version |
| `kube-apiserver` ↔ `kubelet` | Do not arbitrarily upgrade kubelet ahead of the API server; older kubelet support is bounded by version | **Current skew table** and node upgrade order |
| `kubectl` ↔ `kube-apiserver` | CLI typically supports up to **one minor** difference from the API server | Versions of both client and server |
| `kubeadm` ↔ cluster components | Kubeadm has its own skew policy and upgrade workflow | Kubeadm version and supported `kubeadm upgrade` steps |
| Control plane ↔ etcd | Etcd must be a version supported by the installer/provider | Etcd matrix, snapshot/restore compatibility, TLS |

**Do not memorize one universal skew number for all minors.** The supported skew between API server and kubelet has changed over time; HA setups with multiple API servers at different minors further constrain the effective kubelet range. Use the official table at [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) **for the exact version being upgraded**, rather than guessing from an old guide.

In most standard upgrade procedures, **the control plane is upgraded first, followed by nodes/kubelet**. Upgrade one minor at a time using the workflow supported by your tool/distribution; do not treat skipping multiple minors as safe just because binaries happen to start.

### 2.4. Locking Versions as a Source of Truth

A decision record should include:

~~~yaml
# Example record structure; illustrative values, NOT recommended versions
cluster:
  name: sample-production
  kubernetesVersion: "<verified-v1.MINOR.PATCH>"
  distribution: "<kubeadm-or-provider>"
nodes:
  operatingSystem: "<distro-and-version>"
  kernel: "<verified-kernel>"
  architectures: ["amd64"]
  runtime:
    name: containerd
    version: "<supported-version>"
    criSocket: "unix:///run/containerd/containerd.sock"
network:
  cni: "<plugin-name-and-version>"
  podCIDR: "<valid-CIDR>"
  serviceCIDR: "<valid-CIDR>"
storage:
  csi: "<driver-name-and-version>"
  storageClass: "<storage-class>"
validation:
  owner: "<owner>"
  verifiedOn: "<check-date>"
  reference: "<matrix-and-release-notes-URL>"
~~~

This file only illustrates **the decisions that must be documented**; do not use it directly as a `kubeadm` config because fields and schemas differ.

## 3. Checking the Container Runtime and CRI Interface

### 3.1. CRI Sits Between kubelet and the Container Runtime

Kubelet communicates with the container runtime via the **Container Runtime Interface (CRI)**. The runtime manages containers and Pod sandboxes; underneath, it may use `runc` or another OCI runtime. Two common Kubernetes runtimes are **containerd** and **CRI-O**.

Easily confused concepts:

- **CRI** is Kubernetes' communication API with the container runtime.
- **OCI** defines image and container runtime standards at a lower layer; "OCI support" alone does not guarantee the runtime speaks CRI.
- **Docker Engine** is no longer integrated directly via `dockershim` in kubelet as of Kubernetes `v1.24`. To use Docker Engine as a backend, a suitable CRI adapter like `cri-dockerd` at a supported version is required; having Docker CLI on a node does not prove kubelet is using Docker.
- Starting with Kubernetes `v1.26`, kubelet requires runtimes to support **CRI v1**. A runtime version supporting only legacy CRI APIs can prevent a node from registering or stop kubelet from starting.

### 3.2. Runtime Compatibility Checklist

| Item | Question to Answer | How to Verify |
| --- | --- | --- |
| Runtime and version | Does the containerd/CRI-O release support the target Kubernetes version? | Runtime release notes and distro compatibility matrix |
| CRI API | Does the runtime expose CRI v1 and is the CRI plugin enabled? | `crictl version` and `crictl info` on the right socket |
| Socket | Is kubelet configured to connect to an existing socket? | Check kubelet flags/config and socket |
| Cgroup driver | Do the runtime and kubelet use the **same** cgroup driver? | Cross-check runtime config and `KubeletConfiguration` |
| Cgroup v2 | Are kernel, systemd, runtime, kubelet, and workloads compatible? | Inspect host and cgroup info during operation |
| Kernel/runtime modules | Are overlay filesystem, networking prerequisites, and sandbox options available? | Check runtime/CNI docs for the target OS |
| Image/registry | Can nodes pull images from registries with proper CA, proxy, and credentials? | Test pulling an image via CRI and view kubelet events |
| Node security | Are SELinux, seccomp, AppArmor, or rootless/user namespaces supported by the combination? | Support scope of runtime, kubelet, and OS |

On Linux with systemd, the **`systemd` cgroup driver is typically the right choice**, especially with cgroup v2. However, what matters is that kubelet and the runtime **match**. Do not copy the `SystemdCgroup` config key path from old containerd docs into a different containerd version: config file structures change across release lines.

Common CRI socket paths on Linux:

~~~text
containerd: unix:///run/containerd/containerd.sock
CRI-O:      unix:///var/run/crio/crio.sock
~~~

These are **common values**, not a guarantee that sockets are identical across all OSes, distros, or installations. For clusters with multiple runtimes, specify `--cri-socket` explicitly in installation/upgrade tools.

### 3.3. Commands to Inspect the Runtime on a Node

The following commands run **on a Linux node** and may require administrative privileges. Use the appropriate shell and substitute the actual endpoint:

~~~bash
kubelet --version
crictl --runtime-endpoint unix:///run/containerd/containerd.sock version
crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
crictl --runtime-endpoint unix:///run/containerd/containerd.sock pods
~~~

If `crictl version` fails with a socket/CRI API error, check the runtime service, configured socket, CRI version, and access permissions. `ctr` is containerd's native tool; `ctr` working **does not mean** containerd's CRI plugin is working properly.

In the cluster, verify which runtime kubelet actually reports:

~~~bash
kubectl get nodes -o wide
kubectl get nodes -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion,ARCH:.status.nodeInfo.architecture'
~~~

`containerRuntimeVersion` identifies the runtime reported by the node; it does not prove CNI/CSI are fully functional. A `Ready` node is a positive signal, not a replacement for testing workload networking and storage.

## 4. Checking CNI: Pod Networking, Services, and Related Features

### 4.1. CNI Compatibility Spans Multiple Layers

**CNI (Container Network Interface)** is the plugin system used by runtimes to set up networking for sandboxes/containers. In a Kubernetes cluster, a networking solution also includes a controller/operator, node agents, IP allocation, routing/tunneling, policies, and sometimes the Service dataplane.

Having a CNI "install successfully" is not enough. You must answer:

1. **Does the CNI release state support for the target Kubernetes minor?** Pay attention to the operator/Helm chart and accompanying CRDs, not just the node agent image.
2. **Does the OS/kernel support the dataplane?** eBPF-based CNIs have specific kernel, mount, and capability constraints; iptables/nftables-based CNIs also have explicit requirements.
3. **Do Pod CIDR, Service CIDR, node network, VPN/on-prem, and VPC overlap?** Overlapping addresses can render traffic unroutable.
4. **Are IPAM, MTU, routing, and encapsulation/direct routing** aligned with the infrastructure and firewalls?
5. **Are dual-stack IPv4/IPv6, NetworkPolicy, encryption, or egress policies** actually supported by the current plugin version and configuration?
6. **Does Service routing** rely on kube-proxy or a replacement? If enabling kube-proxy replacement, verify plugin support and transition workflows.
7. **Pod Security/RBAC:** CNI agents typically need node-level permissions and capabilities; overly strict admission policies can block the CNI DaemonSet from running.

Examples like **Calico**, **Cilium**, and **Flannel** differ in design and feature scope. Do not assume every CNI supports NetworkPolicy, the same dataplane type, or the same kernel requirements. Merely declaring a NetworkPolicy in the API **does not guarantee policy enforcement** if the CNI does not implement that feature.

### 4.2. Dependencies When Building a Cluster with kubeadm

With `kubeadm`, after initializing the control plane you must deploy an appropriate CNI. Infrastructure Pods that depend on the Pod network may remain not Ready until the CNI is ready. Ensure the **Pod CIDR chosen by the cluster matches the CNI's IPAM/routing requirements**, and does not overlap with the Service CIDR or existing networks.

~~~mermaid
flowchart TD
    K["kubelet requests Pod sandbox creation"] --> R["CRI runtime"]
    R --> CN["CNI sets up IP / route / interface"]
    CN --> OK{"Network setup succeeded?"}
    OK -->|Yes| P["Pod has networking, continues starting containers"]
    OK -->|No| E["Pod waits / FailedCreatePodSandBox"]
    P --> S["DNS, Service routing, and NetworkPolicy verified separately"]
~~~

The runtime and plugin must coordinate cleanly at sandbox creation time. Common paths on Linux are `/etc/cni/net.d` (configuration) and `/opt/cni/bin` (plugin binaries); **do not assume** these are fixed across all managed platforms or distros.

### 4.3. Inspecting CNI Status via the Kubernetes API

~~~bash
kubectl get nodes -o wide
kubectl -n kube-system get daemonsets,deployments,pods -o wide
kubectl -n kube-system get pods
kubectl get events -A --sort-by=.lastTimestamp
~~~

Identify the **exact DaemonSet, Deployment, and namespace names** from the documentation of the CNI you installed; do not guess names like `cilium` or `calico-node` if the system uses a different plugin. Verify that CNI Pods/DaemonSets are Ready and running on eligible nodes, not merely existing in the API.

When a Pod fails to get networking:

~~~bash
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl describe node <NODE_NAME>
~~~

If events show `FailedCreatePodSandBox`, IPAM errors, CNI invocation failures, missing network config, or plugin execution errors, inspect runtime/kubelet logs and the CNI agent on the corresponding node. If the Pod has an IP yet cannot reach a Service, proceed to separate **DNS**, **routing**, **policy**, **unready endpoints**, and **Service dataplane** issues.

## 5. Checking CSI: Creating, Attaching, Mounting, and Persisting Volumes

### 5.1. A CSI Driver Is Not a Single Plugin

**CSI (Container Storage Interface)** defines the interface between a container orchestrator and a storage system. A CSI deployment typically includes:

- **CSI controller component:** handles volume management requests such as create/delete, attach/detach, or snapshots depending on driver capabilities.
- **CSI node plugin:** runs on nodes to stage/publish/unpublish volumes per the CSI protocol and assist kubelet in mounting volumes.
- **External sidecars:** such as `external-provisioner`, `external-attacher`, `external-resizer`, `external-snapshotter`; each sidecar has its own release schedule and Kubernetes/CSI compatibility range.
- **Storage backend:** block/file/object-backed storage has its own API, access permissions, zones/topology, and semantics. Object storage does not naturally behave like a POSIX filesystem.

~~~mermaid
flowchart TD
    PVC["PersistentVolumeClaim"] --> SC["StorageClass / provisioner"]
    SC --> PROV["CSI external-provisioner + controller plugin"]
    PROV --> B["Storage backend creates volume"]
    B --> PV["PV binds to PVC"]
    PV --> POD["Pod uses PVC"]
    POD --> SCH["Scheduler evaluates topology / binding"]
    SCH --> NODE["kubelet + CSI node plugin"]
    NODE --> MOUNT["Mount volume into Pod"]
~~~

This flow illustrates **dynamic provisioning**. With pre-provisioned PVs (static provisioning), volume creation steps differ. An attach step may or may not exist depending on driver/volume type.

### 5.2. Storage Compatibility Matrix

| Item | What to Verify | Risk If Skipped |
| --- | --- | --- |
| CSI driver version | Supported Kubernetes versions, node OS, and backend | Driver fails to register or volume operations fail |
| Sidecar versions | Compatibility with CSI driver, Kubernetes API, and CRDs | Provisioning, resize, attach, or snapshots fail |
| `StorageClass` | `provisioner`, parameters, `volumeBindingMode`, `reclaimPolicy`, appropriate defaults | PVC stays Pending or volumes are unintentionally deleted on cleanup |
| Access mode | `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod` supported by driver and backend | Cannot mount in multi-node/multi-Pod patterns |
| Topology | Zone/rack/node constraints, `allowedTopologies`, `WaitForFirstConsumer` | Volume provisioned in a different zone from the scheduled node |
| Expansion | `allowVolumeExpansion` and driver support for resize / filesystem resize | PVC resize fails or expansion does not take effect |
| Snapshot/restore | CSI snapshot capability, VolumeSnapshot CRDs/controller, compatible sidecars | Backup/restore does not work as expected |
| Permissions/security | `fsGroup`, mount options, SELinux, cloud IAM/credentials | Pod gets file access errors or driver API calls are denied |
| Migration/upgrade | Legacy driver CSI migration, driver replacement procedure, data preservation | PVCs/PVs remain but cannot attach or data is at risk |

**A `StorageClass` is only a configuration requesting storage provisioning.** It does not create disks without a matching driver and backend access permissions. Likewise, a `PersistentVolumeClaim` in `Bound` status does not prove a Pod can successfully mount the volume.

### 5.3. Commands to Inspect CSI

~~~bash
kubectl get csidrivers
kubectl get csinodes
kubectl get storageclasses
kubectl get pvc -A
kubectl get pv
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

Different versions/plugins may register different types of information; **having no CSIDriver** is a sign to investigate, though cause and impact depend on the storage architecture used. For snapshots, only inspect `VolumeSnapshotClass` after confirming the cluster has the snapshot API CRDs and controller installed.

If a PVC is `Pending`, inspect StorageClass, default class, provisioning events, backend permissions, and binding mode. With `WaitForFirstConsumer`, a PVC may **intentionally wait for a Pod consuming the volume** so the scheduler can choose an appropriate topology; do not conclude storage is broken just because a PVC is not Bound before a consumer Pod exists.

If a Pod shows `FailedMount` or `FailedAttachVolume`, identify the target node, CSI node plugin, controller/attacher, backend, mount permissions, and access mode. Avoid deleting PVCs/PVs or force-detaching volumes before checking the data retention policy.

## 6. Building a Compatibility Matrix Before Installing or Upgrading

Do not mark "compatible" just by matching version numbers. Every row in the matrix needs **evidence** (release notes, support matrix, verification commands, or tests) and an accountable owner.

| Component | Version/Config to Lock | Verification Source to Use | Acceptance Gate |
| --- | --- | --- | --- |
| Kubernetes | Target patch version, flavor/distro | Kubernetes releases, provider support matrix | Still supported, valid upgrade path |
| Control plane / kubelet / kubeadm | Version of each binary | Version Skew Policy + upgrade docs | Within supported skew range |
| OS/kernel/architecture | OS image, kernel, CPU arch, cgroups | Distro/runtime/CNI/CSI support matrices | Required capabilities and packages present |
| Runtime | containerd/CRI-O, CRI socket, cgroup driver | Runtime release notes and `crictl` | CRI v1 and usable by kubelet |
| CNI | Plugin/operator/chart, Pod/Service CIDRs, dataplane | CNI version compatibility + cluster network test | Pod-to-Pod, DNS/Service, required policies work |
| CSI | Driver, sidecars, backend, StorageClass | CSI driver matrix + PVC/Pod test | Provision/attach/mount/restore meet needs |
| Add-ons/APIs | CoreDNS, ingress, metrics, operators, CRDs | Each add-on's compatibility + API deprecation docs | No required APIs removed |
| Operations | Backups, HA, monitoring, SLOs, rollback | Runbook + drill results | Observable and recoverable |

Template **verification record** for each row:

~~~text
Component: <name>
Target version / config: <value>
Kubernetes target: <v1.MINOR.PATCH>
Supported by vendor/upstream: YES / NO / UNKNOWN
Reference URL and document revision/date: <link + date>
Observed test and result: <command/result>
Owner: <owner>
Decision: PASS / FAIL / BLOCKED
Follow-up: <action items>
~~~

**NO-GO** if any mandatory condition is `UNKNOWN` or `FAIL`, such as runtime lacking CRI v1 support, CNI not supporting the target minor, CSI lacking a compatible driver, or no viable backup/restore path for stateful workloads. You may experiment in a lab to collect evidence, but do not treat the version as production-ready yet.

### Example of Cross-Layer Conflict

A team wants to upgrade Kubernetes to a new minor. The runtime already supports CRI v1, so the kubelet–runtime check passes. However, the existing CNI version does not cover the new minor, and the CSI snapshot sidecar depends on an API not yet tested. **The decision must be BLOCKED**, even if nodes are `Ready` and stateless Pods run. Add-ons must be upgraded or replaced following official instructions, followed by re-verifying networking and volume recovery paths.

## 7. Pre-Cluster-Setup Verification Workflow

### Step 1 — Lock Deployment Scope

Record: fresh install or upgrade; kubeadm or managed; control-plane/node counts; Linux/Windows; single-stack or dual-stack; NetworkPolicy needs; stateful workloads; AZ/topology; RPO/RTO; and APIs used by applications.

For a **fresh install**, choose a version set from one consistent compatibility matrix. For an **upgrade**, beyond the new matrix you must verify the **migration path from the running state**: current minor, add-on versions upgradable sequentially, APIs about to be removed, storage migration, and data backups.

### Step 2 — Inspect Current Kubernetes and Nodes

On an admin machine with a valid kubeconfig:

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,CRI:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion'
kubectl api-resources
kubectl get --raw /version
~~~

`kubectl version` returns client and server info (depending on version and output format). `kubectl api-resources` lists API resource types served by the server; it **does not guarantee** application manifests are free of deprecated APIs. For upgrades, inventory manifests, CRDs, and charts and check deprecations in release notes.

With kubeadm on the install host, you can inspect:

~~~bash
kubeadm version -o short
kubeadm config images list
~~~

This lists images using the default config/version of the running kubeadm binary. To check for a target version, review the flags and config for your kubeadm version and pass the target explicitly; do not extrapolate from the default command output.

### Step 3 — Inspect Host and Runtime Layers

On each intended **node image type**:

~~~bash
uname -r
uname -m
cat /etc/os-release
stat -fc %T /sys/fs/cgroup
systemctl status containerd
crictl --runtime-endpoint unix:///run/containerd/containerd.sock version
~~~

Sample commands assume Linux with systemd and containerd; adapt to your actual environment. Output `cgroup2fs` from `stat` generally indicates the host uses cgroup v2. Verify the exact cgroup driver of kubelet/runtime and kernel requirements of the CNI before proceeding.

### Step 4 — Inspect CNI and CIDRs

Cross-check CNI documentation against: target Kubernetes version, kernel/architecture, plugin binaries/runtime integration, Pod CIDR, Service CIDR, MTU, routes, and firewalls. If using eBPF or kube-proxy replacement, create a dedicated acceptance plan for DNS, Services, ingress/egress, and NetworkPolicy.

**Watch external networks:** Pod/Service ranges must not be chosen just because they "look unused"; confirm no overlap with VPCs/VNets, internal networks, VPNs, and on-prem networks requiring routed connectivity.

### Step 5 — Inspect CSI and Data

Lock driver/sidecar versions; check driver capabilities for access modes, filesystem/block, snapshots, resizing, topology, and volume cloning if required by applications. Decide StorageClass, `reclaimPolicy`, encryption, backup/restore, and volume handling on node failure.

### Step 6 — Run a Trial Deployment and Record Results

Deploy a lab cluster configured close to production; at minimum test scheduling, CRI, Pod-to-Pod, DNS, Services, NetworkPolicy (if required), PVCs, and data operations. For multi-node/multi-zone clusters, verify that exact scenario; a single-node test does not prove CNI/CSI works across nodes/zones.

## 8. Integration Practice: Verifying Runtime, Networking, and Volumes

**Scope:** a lab cluster with valid CNI and CSI installed, permissions to create namespaces, Deployments, Services, PVCs, and Pods; and a **StorageClass** supporting volume provisioning. This exercise is a smoke test, not a full capacity or performance certification.

### 8.1. Preparing Namespace and StorageClass

~~~bash
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace compatibility-lab
~~~

Select a specific verified StorageClass. In the manifest below, replace **`<STORAGE_CLASS_NAME>`** with the real name; if the system has no StorageClass, the CSI test portion must be marked **BLOCKED** and the driver/provisioner checked first.

Save the following manifest as `compatibility-lab.yaml` on your admin machine:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: compatibility-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: compatibility-web
  template:
    metadata:
      labels:
        app: compatibility-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: compatibility-lab
spec:
  selector:
    app: compatibility-web
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: compatibility-lab
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: <STORAGE_CLASS_NAME>
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-check
  namespace: compatibility-lab
spec:
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data
~~~

Verification goals:

- Runtime and kubelet must create/start Pods; scheduler assigns nodes.
- CNI must set up Pod networking; DNS/Service must reach nginx.
- CSI must provision and mount a writable volume for `storage-check`.

Image tags here are for lab illustration. For critical systems, pin images by digest and verify pull capability from internal registries beforehand.

### 8.2. Verifying Pods and Service Network Path

~~~bash
kubectl apply -f compatibility-lab.yaml
kubectl -n compatibility-lab rollout status deployment/web
kubectl -n compatibility-lab get pods -o wide
kubectl -n compatibility-lab get service web
kubectl -n compatibility-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Create a network check Pod in the **same namespace**:

~~~bash
kubectl -n compatibility-lab run net-check --image=busybox:1.36 --restart=Never --command -- sh -c 'nslookup web && wget -qO- http://web | head -c 120'
kubectl -n compatibility-lab logs net-check
kubectl -n compatibility-lab get pod net-check
~~~

Expected: `nslookup` resolves Service `web`, and `wget` receives HTTP content from nginx. Pod `net-check` may be in phase `Succeeded` after completing the command; that is **success of a one-shot Pod**, not a readiness failure. If networking fails, isolate DNS, unready endpoints, NetworkPolicy, and CNI dataplane step by step.

**Limitation:** both nginx Pods may land on the same node, and `net-check` may land on the same node too. This result does not prove cross-node connectivity or failover; verifying those properties requires placing Pods across distinct nodes/zones and adding suitable tests.

### 8.3. Verifying Provisioning, Mounting, and Data Persistence

~~~bash
kubectl -n compatibility-lab get pvc data
kubectl -n compatibility-lab describe pvc data
kubectl -n compatibility-lab get pod storage-check -o wide
kubectl -n compatibility-lab exec storage-check -- sh -c 'echo csi-ok > /data/probe.txt'
kubectl -n compatibility-lab exec storage-check -- cat /data/probe.txt
~~~

Expected: the PVC becomes `Bound` once a matching consumer exists, the Pod runs, and `csi-ok` can be written/read from the volume. To test persistence **across a Pod lifecycle**, keep the PVC and delete the Pod once it stops using the volume:

~~~bash
kubectl -n compatibility-lab delete pod storage-check --wait=true
kubectl apply -f compatibility-lab.yaml
kubectl -n compatibility-lab wait --for=condition=Ready pod/storage-check --timeout=180s
kubectl -n compatibility-lab exec storage-check -- cat /data/probe.txt
~~~

If `csi-ok` can still be read after recreating the Pod with the same PVC, the test proves data survives one Pod replacement. With `ReadWriteOnce`, do not assume the volume can be mounted read-write concurrently on multiple nodes. Evaluating multi-zone failover/restore requires dedicated backend-specific tests.

If the Pod waits in `ContainerCreating` or the PVC stays `Pending`, check events before retrying. Especially with `WaitForFirstConsumer`, binding depends on Pod scheduling; do not arbitrarily change the StorageClass just to force the PVC to Bound.

### 8.4. Collecting Evidence and Cleaning Up the Lab

~~~bash
kubectl -n compatibility-lab get pods,deployments,services,pvc -o wide
kubectl -n compatibility-lab get events --sort-by=.lastTimestamp
kubectl get pv
~~~

Before cleaning up, **check the `reclaimPolicy` of the created PV**. Deleting a PVC can delete the backend volume if the PV has policy `Delete`. Delete the lab namespace only after confirming test data does not need to be kept:

~~~bash
kubectl delete namespace compatibility-lab
~~~

Do not run this cleanup command in a namespace holding real data. In production rehearsals, test backup, restore, and PV handling according to enterprise policy.

## 9. Upgrade Scenario: Staged Compatibility Checks

A safe workflow requires clear evaluation gates, especially when the cluster serves active workloads.

~~~mermaid
flowchart TD
    A["Inventory: cluster, APIs, workloads, runtime, CNI, CSI"] --> B["Select target + check version skew and release notes"]
    B --> C{"Compatibility matrix all PASS?"}
    C -->|No| X["BLOCKED: upgrade add-ons / fix config / test in lab"]
    X --> B
    C -->|Yes| D["Backup + restore drill + check capacity / HA"]
    D --> E["Trial upgrade on staging"]
    E --> F{"Smoke tests for CRI, CNI, CSI, and apps pass?"}
    F -->|No| Y["Stop, investigate; apply recovery plan"]
    F -->|Yes| G["Run production upgrade per runbook"]
    G --> H["Monitor rollouts, networking, storage, SLOs"]
~~~

### Before Upgrading

- Lock exact versions of Kubernetes, node images, runtime, CNI operator/agent, and CSI driver/sidecars; read release notes for every component.
- Identify deprecated/removed APIs: `Ingress`, `CronJob`, webhooks, CRDs, or other APIs **for the actual target version**; migrate manifests and operators to supported APIs.
- Check node pools/HA, PodDisruptionBudgets, surge capacity, resource requests, topology, and `etcd` backup/restore or provider recovery mechanisms.
- Test with workloads exhibiting production-like networking/storage features. Verify snapshot/PV reclaim policies and data locks.
- Define stop criteria: loss of control-plane quorum, API errors, Pod sandbox creation failures, broken cross-node networking, CSI attach/mount failures, or request error rates exceeding thresholds.

### During the Upgrade

With **kubeadm**, follow the guide for the exact minor, generally upgrading the control plane in the documented sequence and then worker nodes one by one; respect cordon/drain, PodDisruptionBudgets, and re-enabling scheduling. With **managed Kubernetes**, follow the workflow and matrix published by the provider. Do not invent a fixed upgrade order for CNI, CSI, and add-ons when vendors specify distinct dependencies.

**Rolling back a Kubernetes upgrade is not as simple as reinstalling old binaries.** API/storage schema changes, etcd data, PV metadata, CNI state, or CSI sidecars may not be reversible that way. Runbooks need a supported recovery method, verified backups, and pause criteria before mutating critical data.

### After Upgrading

Verify versions cluster-wide; check node Ready status, Pod conditions, endpoints, CoreDNS, network policies, PVCs/PVs, and CSI logs. Test sample workloads across rollouts, TCP/HTTP, DNS, volume attach/mount, and data reads. Monitor events, latency, error rates, restart counts, and actual SLOs long enough per operational plans.

## 10. Diagnosing Failures by Compatibility Layer

| Symptom | Primary Suspects | Verification Path |
| --- | --- | --- |
| Kubelet does not register node; CRI errors | Wrong socket, runtime stopped, CRI plugin disabled, missing CRI v1, or wrong cgroups | `crictl version/info`, kubelet/runtime logs, versions |
| Node `NotReady` with `NetworkPluginNotReady` | CNI not installed, config/agent not running, network setup failure | Kubelet events, CNI DaemonSet, and runtime logs |
| Pod `Pending` with `FailedScheduling` | Scheduler/quotas/taints/requests or PVC topology; not necessarily CNI | `kubectl describe pod`, nodes, PVC, and events |
| Pod stuck in `ContainerCreating`; `FailedCreatePodSandBox` | Runtime or CNI fails to create sandbox/networking | Events, CRI logs, IPAM, Pod CIDR, kernel |
| Pod has IP yet DNS/Services unreachable | CoreDNS, EndpointSlice, policies, Service dataplane, routes | `nslookup`, endpoint readiness, CNI logs, kube-proxy/alternative |
| NetworkPolicy declared yet traffic still passes | Plugin does not support/enforce or wrong selectors | CNI capabilities, policy selectors, test both ingress/egress |
| PVC `Pending` | Provisioner/StorageClass/quota/topology; or waiting for valid consumer | `describe pvc`, binding mode, CSI controller logs |
| Pod has `FailedAttachVolume` / `FailedMount` | CSI node/controller/sidecars, backend permissions, zone, access mode | Pod events, CSINode, driver logs, backend |
| Snapshot resources missing or failing | Missing snapshot CRDs/controller, sidecars, or driver capability | Check CRDs and driver snapshot compatibility matrix |
| API server upgrade succeeds but add-on CrashLoops | Image/add-on does not support new minor, webhook/CRD/API changed | Add-on logs, release notes, `kubectl api-resources` |

The general workflow should move from **spec → status → events → execution layer → logs**. For instance, an unready Pod could be due to an image pull error even when CRI/CNI/CSI are completely compatible; rely on evidence rather than blaming the Kubernetes upgrade.

## 11. Self-Check Questions and Decisions You Should Be Able to Explain

**Scenario A:** kubelet was upgraded to a new minor while the API server is still on the older minor. What must you do?  
**Approach:** check the official version skew for that combination. If outside the supported range, stop the rollout and restore to a supported upgrade path; normally upgrade the control plane first and nodes afterward.

**Scenario B:** Stateless Pods run, but Pods with a PVC stay in `ContainerCreating`. Is that enough evidence to say CNI is compatible and the whole cluster is healthy?  
**Approach:** not yet. Stateless tests verify part of scheduling/runtime/networking, not CSI attach/mount; inspect Pod events, PV/PVC, CSI node/controller, and backend.

**Scenario C:** After installing CNI, nodes are Ready and Services work, but NetworkPolicies do not block traffic. Can the CNI version be marked passing?  
**Approach:** if NetworkPolicy is a business requirement, **no**. Verify the plugin supports and has enabled policy enforcement, check selectors, and test real traffic.

**Scenario D:** A new PVC is `Pending`, the StorageClass uses `WaitForFirstConsumer`, and no Pod uses the PVC yet. Is CSI broken?  
**Approach:** cannot conclude yet. This may be by design; create an appropriate consumer and monitor provisioning and scheduling events.

**Scenario E:** The provider announces a Kubernetes minor is nearing end of support, yet the enterprise CSI driver release has not announced support for the next minor. What path should be chosen?  
**Approach:** treat it as a **BLOCKED** risk to resolve early: locate a supported driver/sidecar, verify migration paths, and test in staging. Do not wait until right before EOL only to discover no viable upgrade path exists.

## 12. Reference Documentation for Real-World Decisions

The following documents provide **authoritative rules and up-to-date references**; always view the pages corresponding to your target version and cluster distribution:

- [Kubernetes Releases](https://kubernetes.io/releases/) — releases, support schedules, and minor statuses.
- [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — supported version skew across API server, kubelet, kubectl, and other binaries.
- [Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — host, cgroup, and CRI requirements.
- [Upgrading kubeadm Clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/) — upgrade workflow for kubeadm-managed clusters.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — Pod networking mechanisms; cross-check with your chosen CNI's docs.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioning, binding, and reclaim policies.
- [Kubernetes CSI Documentation](https://kubernetes-csi.github.io/docs/) — CSI model and sidecars; combine with **official driver and backend release/support matrices**.

**Learning takeaway:** choosing a Kubernetes version means locking a **set of versions + configurations + test evidence**. CRI validates container creation, CNI validates Pod/Service networking and required network policies, and CSI validates volume lifecycle and data preservation. Only when these layers are mutually compatible, satisfy version skew, and pass appropriate smoke tests does a cluster have the foundation for deploying, updating, monitoring, and troubleshooting workloads using desired-state principles.
