# Boundaries Between Containers, Pods, Namespaces, and Clusters

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Kubernetes Boundaries  
> **Lesson:** Boundaries Between Containers, Pods, Namespaces, and Clusters  
> **Focus:** Understand isolation scope, access rights, and propagation risks from a compromised container to the Pod, Kubernetes Namespace, node, and cluster.

## 1. Opening Scenario, Objectives, and Study Approach

Suppose an image-processing application in namespace `team-a` suffers a remote code execution flaw. The app runs in one container of a Pod that also has a telemetry sidecar. The Pod uses a ServiceAccount, mounts a ConfigMap, and connects to a database in namespace `data`. The cluster also hosts `team-b` workloads on the same worker node.

There are four distinct questions:

1. Once an attacker controls a **process inside the container**, what can they do with available network sockets, files, capabilities, and credentials?
2. Can they call the sidecar over `localhost`, use shared volumes, or affect the **Pod** state?
3. Can they read Secrets, call Services, create workloads, or modify resources in **another Kubernetes Namespace**?
4. Can they abuse node permissions, the Kubernetes API, cloud identities, or cluster-wide settings to impact the whole **cluster**?

Key decision point: **container → Pod → Kubernetes Namespace → cluster are not four sealed, automatically nested walls.** These are **different kinds** of isolation and management scopes: kernel namespaces/cgroups, Pod network/IPC/shared volumes, API object scoping/RBAC, and trust boundaries spanning the cluster control plane, worker nodes, storage, networking, and identity.

After studying this lesson, learners will be able to:

- Distinguish a **Linux namespace** from a **Kubernetes Namespace** object, avoiding confusion over the word “namespace.”
- Identify which processes share networking, IPC, PIDs, filesystems, volumes, and credentials across **container**, **Pod**, and **node**.
- Analyze Pod `localhost`, sidecars, init containers, shared volumes, and ServiceAccounts.
- Identify **namespaced** resources (Pod, Deployment, Secret, RoleBinding, NetworkPolicy, PVC) vs. **cluster-scoped** resources (Node, Namespace, PV, StorageClass, CRD, ClusterRole).
- Distinguish RBAC `Role`/`RoleBinding` from `ClusterRole`/`ClusterRoleBinding`, and spot cross-namespace or cluster-wide grants.
- Understand why a Namespace does not automatically create network segmentation, absolute Secret isolation, encryption, or strong multi-tenancy.
- Apply Pod Security Admission (PSA), `Restricted`, `securityContext`, default-deny NetworkPolicies, quotas, and least-privilege ServiceAccounts.
- Recognize escalation paths from Pod creation rights to Secrets in the same namespace, from `privileged`/`hostPath` to the node, and from nodes/operators to the cluster.
- Recognize the limits of sandbox runtimes, dedicated node pools, and separate clusters for untrusted tenants.
- Design 8 read-only/tabletop labs or labs strictly scoped to an authorized lab namespace with negative test matrices.
- Record evidence from Pod specs, effective runtime state, API authorization, network policies, and audit logs **without reading real Secret values**.

**Scope:** Linux containers in Kubernetes are the primary examples; Windows Pods, container runtimes, CNI/CSI, and Kubernetes versions have differences that must be checked against your environment. Some manifests are **policy design examples** and must not be applied verbatim to production.

**Lab safety:** only run `kubectl` commands in authorized contexts and namespaces. Never create `privileged`/`hostPID`/`hostNetwork` Pods on your own, never mount host paths, never read out-of-scope Secrets, never attempt container escapes, and never run unauthorized port scans or alter cluster-level RBAC/PSA in production.

## 2. Map of the Four Boundaries

```mermaid
flowchart TD
    CLUSTER["Cluster: API server, etcd, controllers, nodes, CNI/CSI, identities"]
    CLUSTER --> NODE["Worker Node A: shared Linux kernel / kubelet / runtime"]
    CLUSTER --> NODE2["Worker Node B: shared Linux kernel"]
    NODE --> PODA["Pod A in Kubernetes namespace team-a"]
    NODE --> PODB["Pod B in Kubernetes namespace team-b"]
    PODA --> C1["App container: process/fs isolation"]
    PODA --> C2["Sidecar: process/fs isolation"]
    PODA --> PNET["Shared Pod IP, ports, localhost, IPC, selected volumes"]
    C1 --> PNET
    C2 --> PNET
    NODE2 --> PODC["Pod C in namespace data"]
    API["Kubernetes Namespace: API object scope / policies"] -.-> PODA
    API -.-> PODB
    API -.-> PODC
```

This diagram **does not mean Pods in two Kubernetes Namespaces are kernel-separated on a node**. Here, namespaces organize resources **inside one API server**, while Pods can still land on the same node, share CNI, storage drivers, and cloud IAM boundaries.

### 2.1. Quick Reference Table

| Level | Unit | Notable Default Sharing | What It Does Not Automatically Protect Against |
|---|---|---|---|
| **Container** | A Linux process group in an OCI container | Host Linux kernel; certain Pod namespaces/volumes | Kernel bugs, excessive capabilities, processes holding credentials |
| **Pod** | Scheduling unit, one or more containers | Network namespace/IP, ports, `localhost`, IPC, selected volumes; optional shared PID | Sidecar compromise, shared-volume abuse, SA token misuse |
| **Kubernetes Namespace** | Name/API resource scope within one cluster | Shared cluster API, scheduler, nodes, CNI, services/DNS | Cross-namespace networking, overly broad RBAC, node compromise |
| **Cluster** | Control plane + workers + integrations | Cluster-wide policies, CRDs, admin/IAM, nodes, storage/network plugins | Cloud-account compromise, shared infrastructure, misconfigured federation |

### 2.2. Which Boundary Blocks What?

- **Kernel isolation:** Linux namespaces, cgroups, capabilities, seccomp, and LSMs reduce container process privileges.
- **Pod co-location:** containers in the same Pod are designed to collaborate; certain resources are **intentionally shared**.
- **API authorization:** RBAC and admission control which Kubernetes objects a user or ServiceAccount can create, read, or modify.
- **Network dataplane:** CNI and NetworkPolicy govern Pod-to-Pod traffic; a Kubernetes Namespace does not block packets on its own.
- **Storage boundary:** PVCs, PVs, CSI, `fsGroup`/DAC, SELinux/AppArmor, Secret mounts, and encryption.
- **Node/cluster trust:** kubelet, runtime sockets, cloud IAM, controllers, webhooks, API server, etcd, and auditing.

## 3. Two Different Meanings of “Namespace”

### 3.1. Linux Namespaces

The Linux kernel provides namespaces to isolate resource views:

| Linux Namespace | Typical Isolation | Container Relevance |
|---|---|---|
| `pid` | PIDs/process visibility | Processes in a container see only PIDs in their namespace |
| `net` | Network interfaces, routes, ports, `localhost` | Containers in the same Kubernetes Pod typically share `net` |
| `mnt` | Mount points and filesystem view | Container rootfs/mounts can differ |
| `ipc` | System V/POSIX IPC resources | Containers in a Pod can collaborate via IPC |
| `uts` | Hostname/domainname | Pod hostname/identity depends on configuration |
| `user` | UID/GID maps, namespace-scoped capabilities | Rootless/UserNamespaces carry distinct semantics |
| `cgroup` | Cgroup namespace view | Does not replace cgroups accounting/enforcement |
| `time` | Time namespace offsets when supported | Not a cluster-wide system clock control by default |

Each type has distinct kernel semantics; having a PID namespace does not block calling the Kubernetes API, and having a mount namespace does not hide a Secret token in a mounted volume from an app allowed to read it.

### 3.2. Kubernetes Namespace

`apiVersion: v1, kind: Namespace` is a **Kubernetes API object** used for logical name grouping/scoping, namespaced RBAC bindings, policies, and quotas. It **does not create a Linux kernel namespace** encompassing all processes in that Namespace.

Comparison:

```text
Kubernetes Namespace team-a:
  Deployment/api
  Pod/api-abc
  Secret/app-config
  Service/api

Kubernetes Namespace team-b:
  Deployment/api
  Pod/api-xyz
  Secret/app-config
  Service/api
```

Two `Deployment/api` and two `Secret/app-config` objects can share names because they belong to different scopes, yet `team-a` and `team-b` Pods can still be scheduled **on the same Linux node** and talk over the network if CNI policies allow.

### 3.3. One Sentence to Remember

> Linux namespaces isolate **kernel resource views** for processes. Kubernetes Namespaces isolate **name scopes and administrative policies for API resources**. They are not interchangeable.

## 4. Container Boundary: How Are Processes Isolated?

### 4.1. A Container Is Not a Full Virtual Machine

A Linux container runs processes on the **worker node's kernel**. The container runtime (containerd/CRI-O via an OCI runtime like `runc`/`crun`, or another sandbox runtime) configures namespaces, filesystem mounts, capabilities, seccomp, cgroups, and supported controls.

An RCE in a process can:

- Read files, volumes, and credentials the process has permission to access.
- Open network connections allowed by policy.
- Spawn child processes within limits.
- Invoke syscalls permitted by the kernel/seccomp.
- Call the Kubernetes API if it holds a token and has a network route and RBAC permissions.

It does not automatically gain host root. However, if granted privileged rights, host paths, or the runtime socket, risk rises sharply.

### 4.2. Least-Privilege Configuration

```yaml
# Pod/container securityContext snippet — for review only.
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
      securityContext:
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This snippet is insufficient for production deployment on its own: the process must support the non-root UID and read-only rootfs, and you must also inspect all init/sidecar containers, probes, resource limits, volume permissions, LSMs, admission, and image signatures/SBOM/CVEs.

### 4.3. Which Control Blocks Which Attack Path?

- `runAsNonRoot`/UID/GID: limits DAC rights and reduces reliance on root.
- `allowPrivilegeEscalation: false`: sets no-new-privileges per runtime semantics; does not revoke privileges already held.
- `capabilities.drop: ["ALL"]`: drops Linux capabilities, though it does not disable all kernel APIs.
- `seccompProfile`: restricts syscalls; not a filesystem path firewall.
- AppArmor/SELinux: MAC policy over processes and files/objects, node-dependent.
- Read-only rootfs: blocks writes to the root filesystem mount, not to writable volumes.
- Limits/cgroups: mitigates resource exhaustion, does not authenticate app users.
- Image digest/signatures: verifies artifact/issuer per policy, does not determine runtime permissions.

### 4.4. Container Escape Can Bypass This Layer

A kernel/runtime vulnerability or excessive privileges can let an attacker break out of the container namespace and reach the node. At that point, the blast radius is no longer a single container; the node can host Pods from multiple Kubernetes Namespaces. That is why node isolation/sandboxing and kernel patching are necessary, not RBAC alone.

## 5. Pod Boundary: What Is Shared Between Containers?

### 5.1. The Pod Is the Unit of Placement and Lifecycle

A Pod can hold one or more **app containers**, init containers, and native sidecars; kubelet runs them on the **same node**. The Pod is the unit the Kubernetes scheduler places on a node. Containers in a Pod share certain resources to support closely coupled processes.

### 5.2. Detailed Breakdown

| Resource | Shared by Two Containers in the Same Pod? | Security Note |
|---|---|---|
| Network namespace/IP/interfaces/ports | **Yes**, in the default model | Sidecar can call app on `127.0.0.1:port`; port collisions |
| Linux IPC namespace | **Typically yes** per Pod sandbox model | Shared memory/IPC; IPC policy depends on runtime |
| PID namespace/process tree | **Not shared by default**; shared when `shareProcessNamespace: true` | Increases process visibility; `ptrace` also depends on UID/caps/LSM |
| Container image rootfs | **No**, each container has its own rootfs | Siblings cannot automatically see each other's image files |
| Volumes | **Only when the same volume is mounted** | Shared mutable files, sockets, credentials |
| ServiceAccount identity | **Pod-level** `serviceAccountName` | Shared Pod workload identity; automounted token typically appears in containers |
| Secret/ConfigMap volumes | Only where explicitly mounted/env-injected | Can be accidentally shared via volumes/env; not all secrets auto-mount everywhere |
| CPU/memory limits | Per-container and Pod/node-level accounting | Noisy neighbor effects can still occur |
| SecurityContext | Pod defaults and per-container overrides | One overly privileged sidecar can become the weak link |
| Node kernel and kubelet | **Yes**, same node | Cross-Pod risk if node is compromised |

### 5.3. `localhost` Belongs to the Pod, Not Each Container

```text
Pod image-pipeline:
  app container:    127.0.0.1:8080 (HTTP API)
  metrics sidecar:  127.0.0.1:9090 (metrics)
  log sidecar:      127.0.0.1:8125 (UDP)

All share PodIP and network namespace.
```

If the metrics sidecar is compromised and the API binds `127.0.0.1:8080`, the sidecar can **connect locally** to the API in the same Pod even without exposing a Service or Ingress. “Listening only on localhost” limits access **from outside the Pod**, not from sibling containers inside the Pod.

### 5.4. Port Collisions

Two containers in the same Pod cannot both bind `0.0.0.0:8080/tcp` on the same address family without special socket-sharing mechanisms. Unlike Docker containers in separate network namespaces, Pod containers share the port namespace, so listeners must avoid conflicts.

### 5.5. Sidecars Are Part of the Threat Model

A sidecar can:

- Intercept application traffic when configured as a proxy or over loopback.
- Read/modify shared files in `emptyDir` or PVCs.
- Hold the Pod ServiceAccount token depending on automount settings.
- Hold different capabilities/volumes than the app if configured separately.
- Introduce additional image dependencies, CVEs, or runtime plugins into the Pod.
- Disrupt uptime, readiness, or the data plane.

Never collapse “signed app image” into “the whole Pod is safe”; inventory **every** init container, native sidecar, injected sidecar, ephemeral container, and image digest.

## 6. PID Visibility, `shareProcessNamespace`, and `ptrace` Permissions

### 6.1. Default PID Isolation Between Containers

Kubernetes Pods normally keep PID namespaces isolated between containers by default; each container gets its own PID view. However, **networking, IPC, and specified volumes** remain shared per the Pod model.

### 6.2. When `shareProcessNamespace` Is Enabled

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pid-sharing-review
  namespace: security-lab
spec:
  shareProcessNamespace: true
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    - name: observer
      image: registry.example.invalid/lab/observer@sha256:<APPROVED_DIGEST2>
```

Manifest for analysis only. With `shareProcessNamespace: true`, containers can see each other's processes via the shared PID namespace; whether they can **`ptrace`, read `/proc/<pid>`, or send signals** still depends on UIDs, capabilities, `ptrace_scope`, seccomp/LSM, and kernel permissions. Do not claim enabling PID sharing automatically lets any sidecar read app memory.

### 6.3. `hostPID: true` Differs from `shareProcessNamespace`

`shareProcessNamespace` shares PIDs within the **Pod**; `hostPID: true` places the Pod in the host PID namespace under Kubernetes semantics, increasing exposure to host processes. Under Pod Security Standards Baseline/Restricted, the host PID namespace is disallowed. Never run `hostPID` for debugging in production unless it is an explicitly approved trusted workload.

### 6.4. `/proc` Can Leak Metadata

Process arguments, environment variables, and file descriptors can be sensitive. Never run `kubectl exec -- cat /proc/OTHER_PID/environ` on live Pods as a lab; test with dummy processes in an authorized lab namespace if needed, collecting only authorized status/UID/capability metadata.

### 6.5. A Linux PID Namespace Does Not Block the Kubernetes API

Even if a sidecar cannot see the app's PIDs, it can still call the app over loopback, use a mounted token, or send HTTP requests to the Kubernetes API. Process isolation and API authorization are two independent boundaries.

## 7. Shared Volumes and Secret Exposure Within a Pod

### 7.1. Container Filesystems Differ from Shared Volumes

The app image rootfs and sidecar image rootfs are normally separate; **`emptyDir`, PVCs, and multi-container mounted volumes are the file-sharing channels**. A Pod spec declares each `volumeMount` per container. Write permission in a shared volume can let a sidecar alter files the app reads or executes.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-data-review
  namespace: security-lab
spec:
  volumes:
    - name: shared
      emptyDir: {}
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: shared
          mountPath: /work
          readOnly: true
    - name: writer
      image: registry.example.invalid/lab/writer@sha256:<APPROVED_DIGEST2>
      volumeMounts:
        - name: shared
          mountPath: /work
```

The app sees `/work` as read-only through its own mount; `writer` can still alter the **underlying content**, changing what the app reads. A read-only mount in container A does not mean no other actor can modify the data on the backend.

### 7.2. Secrets Do Not Automatically Mount into Every Container

Kubernetes Secrets are referenced via volumes, env vars, `imagePullSecrets`, or other mechanisms. Identify **which exact containers** mount the Secret or receive the env var. If a secret volume is mounted only in the app container, a sidecar normally cannot read that mount path directly merely by sharing a Pod; however, the sidecar may reach the Secret **indirectly** via app APIs, shared volumes, elevated privileges, or Pod credential misuse.

### 7.3. ServiceAccount Tokens Are a Special Case

Per Kubernetes ServiceAccount docs, a Pod is assigned a ServiceAccount and by default receives projected token credentials in containers unless `automountServiceAccountToken` is disabled. Because this is the Pod's shared workload identity, a sidecar may be able to use that same Kubernetes API identity if the token is mounted into it.

```yaml
spec:
  serviceAccountName: image-reader
  automountServiceAccountToken: false
```

If an app does not call the Kubernetes API, disable automount on the Pod/ServiceAccount per policy. If an API token is needed, constrain RBAC/token audience/expiry and check exposure per container; never print tokens to logs.

### 7.4. A Shared PVC Is Not Automatically Cross-Namespace Access

PVCs are namespaced objects; PVs are cluster-scoped resources. A storage backend might be reused, provisioned with overly broad permissions, or mounted with options lacking tenant separation. Isolation depends on the StorageClass/CSI driver, PVC ownership, PV lifecycle/reclaim policy, node mounts, file permissions, SELinux/MCS, encryption, and cloud IAM. Never assume data is private solely because the PVC sits in a namespace.

## 8. Pod-to-Pod Networking and “Do Different Namespaces Block Traffic?”

### 8.1. Default Networking Model

The Kubernetes networking model allows Pod-to-Pod communication across the cluster by design **unless network segmentation is enforced**. A Kubernetes Namespace does not create a firewall. Internal traffic is also not encrypted automatically.

```text
team-a Namespace: Pod A 10.42.1.5:8080
team-b Namespace: Pod B 10.42.2.8:8080

No effective NetworkPolicy or other CNI restrictions:
  A may connect to B via PodIP:8080
  even though the Namespaces differ.
```

These example IPs are illustrative only; real CNI/VPC/service mesh layers may impose their own policies.

### 8.2. ClusterIP Services Can Also Be Called Cross-Namespace

`api.team-a.svc.cluster.local` is a typical DNS name; Pods in other namespaces can resolve and call it whenever DNS and network policies permit. The Service DNS namespace qualifier is **name scoping**, not authorization.

### 8.3. Policies Require CNI Implementation

`NetworkPolicy` objects take effect only if the **network plugin supports and enforces them**. If the CNI does not implement them, creating policy YAML does nothing to block traffic. NetworkPolicies typically apply to Pod traffic and do not guarantee blocking all node-local, `hostNetwork`, or `port-forward` paths.

### 8.4. Network Identity Policies Cannot Filter Traffic Between Two Containers in One Pod

Two containers in a Pod share a Pod IP and network namespace. Kubernetes NetworkPolicy selects **Pod endpoints**, not independent boundaries between an app and its sidecar. If two separate network trust zones are required, split them into **two Pods** with distinct NetworkPolicies, Services, and identities rather than co-locating them in one Pod and expecting internal network filtering.

### 8.5. Test from the Right Vantage Point

Running `curl localhost` inside a Pod only tests Pod-internal connectivity. To prove cross-namespace isolation, test from an approved test Pod in namespace B as the source; test separately from namespace A, B, node, and ingress, recording source→destination, port/protocol, DNS/route, and actual result.

## 9. Lifecycle Boundaries: Init Containers, Sidecars, and Ephemeral Containers

### 9.1. Init Containers Are Not “Harmless” Just Because They Run First

Init containers execute setup before app containers per lifecycle rules. They can mount Secrets/volumes, call APIs, download binaries, or prepare files used by the app. If an init container is compromised and writes a malicious script or config into a shared `emptyDir`, the app running afterward can be compromised even if the app image passed signing and scanning.

### 9.2. Sidecars and Native Sidecars Live in the Same Trust Boundary

Native sidecars in Kubernetes can be defined as init containers with `restartPolicy: Always` on supported versions; sidecars typically share the Pod lifetime and network namespace. An “observability” sidecar can reach Pod loopback ports, shared mounts, or Pod tokens. Use sidecars only when the benefits outweigh shared trust, and review their image signers, SBOMs, and permissions.

### 9.3. Ephemeral Containers for Debugging

`kubectl debug` or updating `ephemeralContainers` via the API adds a temporary container for troubleshooting. Permission to create/debug ephemeral containers must be tightly restricted; debug containers are not exempt from Pod network/shared boundaries, and a debug image packed with powerful tools increases risk. Review RBAC on subresource `pods/ephemeralcontainers` as well as PSA/admission behavior per version.

### 9.4. Pod Ready Status Does Not Prove Every Container Is Safe

Pod `Ready` indicates readiness conditions are met—not that processes lack vulnerabilities or that a sidecar cannot read metadata. Auditing requires inventorying *every container spec and current image*, plus verifying runtime permissions, volumes, and token exposure.

### 9.5. Pod-Level Hardening Model

- Use a Pod only for processes sharing the **same trust level and lifecycle**.
- If an agent is less trusted or needs broad privileges, separate it into its own Pod or node agent.
- Distribute volumes strictly per container need, using `readOnly` mounts where appropriate.
- Restrict ports and `localhost` debug interfaces reachable by siblings.
- Restrict ServiceAccount identity and credentials; disable token automounting when unneeded.
- Validate all containers against Pod Security Standards, not just the main container.

## 10. Kubernetes Namespaces: Administrative Scope for Resources

### 10.1. A Namespace Is an API Object

Kubernetes Namespaces group and scope namespaced resources. Example:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-dev
  labels:
    owner: payments
    environment: dev
```

Creating a Namespace **does not automatically generate network isolation, RBAC policies, Pod Security labels, ResourceQuotas, LimitRanges, or encryption** (unless extra cluster admission/operators do so). Nor does it create an isolated Linux cgroup/namespace enclosing all its workloads.

### 10.2. Names Are Not Security Controls

`payments-api` in `payments-dev` and `payments-prod` may share a name while having independent Kubernetes object identities. An HTTP client can still call `payments-api.payments-prod.svc` if routing and policies allow. Build real boundaries with RBAC, NetworkPolicy, admission, Secret lifecycles, and storage controls.

### 10.3. Namespaces Do Not Nest in the Core Kubernetes API

Namespace objects have no built-in parent/child hierarchy; various tools/operators implement hierarchical namespaces and label/policy inheritance as extensions, not native Kubernetes Namespace behavior. Never assume `team-a-prod` inherits policies from `team-a`.

### 10.4. Resource Scope Does Not Equal Blast Radius

A `ResourceQuota` limits Pod counts in a namespace, yet a single privileged Pod or broad RoleBinding can affect the node or cluster. API object scoping and technical blast radius are **different**.

### 10.5. When Should You Create a Separate Namespace?

- Two teams need distinct RBAC ownership.
- Workloads need separate ingress/egress/secrets/resource policies.
- Separating dev/staging/prod to constrain privileges.
- SaaS tenants with sensitive data needing logical separation.
- Different quotas and policies based on workload trust/criticality.

For data belonging to **mutually untrusted customers**, separate Namespaces are only one component, not hard isolation.

## 11. Namespaced vs. Cluster-Scoped Objects

### 11.1. Classification Table

| Object Type | Typical Scope | Security Impact |
|---|---|---|
| `Pod`, `Deployment`, `Job`, `Service` | Namespace | Runs code/receives traffic in the Namespace; nodes remain shared |
| `Secret`, `ConfigMap` | Namespace | Credentials/config requiring access and mount restrictions |
| `Role`, `RoleBinding` | Namespace | Grants access to namespaced objects within the binding scope |
| `NetworkPolicy` | Namespace | Selects Pods in the Namespace; peers can match other Namespaces |
| `ResourceQuota`, `LimitRange` | Namespace | Caps capacity/object counts; does not isolate kernel/network |
| `PersistentVolumeClaim` | Namespace | Requests/binds storage backends; requires storage isolation |
| `ServiceAccount` | Namespace | Workload identity; can be granted cross-namespace permissions |
| `Node` | Cluster | Worker host trust, schedulability, metadata |
| `Namespace` | Cluster | Governs API scopes themselves |
| `PersistentVolume` | Cluster | Storage resource/lifecycle bound via PVCs |
| `StorageClass` | Cluster | Provisioner and storage policies shared across namespaces |
| `ClusterRole`, `ClusterRoleBinding` | Cluster | Can grant cluster-wide rights depending on binding |
| `CustomResourceDefinition` | Cluster | Extends the cluster-wide API schema |
| `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration` | Cluster | Can affect admission across many namespaces |
| `PriorityClass`, `RuntimeClass` | Cluster | Controls scheduling priority and runtime selection |
| `IngressClass`, `GatewayClass` | Cluster | Coordinates ingress/gateway behavior across tenants |

A CRD can specify `Namespaced` or `Cluster` scope for its custom resource instances, while the CRD object itself is cluster-scoped. Check the CRD's `spec.scope` rather than guessing from its plural name.

### 11.2. Reading Scope Without Admin Rights

```bash
# READ-ONLY when allowed to query the lab cluster's API discovery.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Never run `kubectl get secrets -A -o yaml` just to “see” the difference; that can expose credentials. API discovery may depend on RBAC/networking; record cluster version/context and source.

### 11.3. Use `-n` Only with Namespaced Resources

`kubectl -n team-a get pods` scopes Pods to `team-a`, whereas `kubectl get nodes` is cluster-scoped. Passing `-A` or `--all-namespaces` for namespaced resources requests cross-namespace visibility and requires matching RBAC; it does not make cluster-scoped resources namespaced.

### 11.4. Objects in Different Namespaces Still Share Cluster Controllers

The scheduler, API server, kubelet, CSI/CNI controllers, and admission controllers typically hold broad scopes to operate. They are **trust amplification points**: a compromised plugin or controller can affect resources outside the Namespace that triggered it, up to its actual permissions.

## 12. RBAC: Who Can Do What, Where, and Under Which Identity?

### 12.1. Do Not Confuse RBAC with a Network Firewall

RBAC governs **Kubernetes API verbs** such as `get`, `list`, `create`, and `patch` on resources/subresources, optionally constrained by namespace and resource names. It **does not directly block HTTP/TCP** between Pods over the data plane.

### 12.2. Role vs. ClusterRole, RoleBinding vs. ClusterRoleBinding

| Component | Defines Permissions | Where Permissions Apply |
|---|---|---|
| `Role` | Rules for eligible resources in one namespace | Typically via a RoleBinding in that namespace |
| `ClusterRole` | Rules that can cover cluster-scoped and namespaced resources | Depends on binding type |
| `RoleBinding` | Subjects → Role or ClusterRole | **Strictly inside the RoleBinding's namespace** |
| `ClusterRoleBinding` | Subjects → ClusterRole | **Across the cluster**, including matching namespaced resources |

**Trap:** a `RoleBinding` referencing a `ClusterRole` does not grant cluster-wide rights; the binding still scopes namespaced permissions strictly to **the RoleBinding's namespace**. Conversely, a `ClusterRoleBinding` targeting a ServiceAccount in namespace A can grant permissions across many namespaces or cluster resources per its rules.

### 12.3. Least-Privilege Role Pattern

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configmap-reader-binding
  namespace: security-lab
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: security-lab
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

This is design YAML—**do not apply verbatim** without creating the ServiceAccount, verifying permissions, and obtaining change approval. The rule permits only `get` on one specific ConfigMap; no `list/watch`, no `secrets`, and no access for other ServiceAccounts.

### 12.4. One Identity Accumulates Multiple Permissions

Bindings and rules are additive; a narrow RoleBinding **does not revoke** broader permissions granted by another ClusterRoleBinding. When auditing, inspect **every binding** referencing the subject, including transitive group memberships and impersonation/reconciliation behavior.

### 12.5. Cross-Namespace RoleBindings Are Valid

A ServiceAccount in `team-a` can be granted a RoleBinding **inside `team-b`** allowing `get` on a `team-b` ConfigMap. In that case, Namespace does not block API access; an **explicit RBAC grant** created an intentional cross-namespace bridge.

```yaml
# RoleBinding in team-b targeting a ServiceAccount in team-a.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-team-a-reader
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Pattern example only: Role `report-config-reader` must exist **in `team-b`**, and granted permissions must stay least-privilege.

### 12.6. Self-Modifying RBAC Permissions Are High Risk

Permissions to edit RoleBindings/ClusterRoleBindings, impersonate identities, bind/escalate roles, or alter admission webhooks/CRDs exceed normal app user needs. Kubernetes RBAC includes anti-escalation safeguards on roles/bindings, yet you should never rely on them to hand out RBAC management loosely; enforce least privilege and periodic reviews on RBAC administration.

## 13. ServiceAccounts: Namespaced Identity Whose Rights Can Cross Namespaces

### 13.1. A ServiceAccount Is an Identity, Not a Container Sandbox

A Kubernetes ServiceAccount object belongs to a Namespace; a Pod selects it via `spec.serviceAccountName`. A ServiceAccount identity typically looks like:

```text
system:serviceaccount:team-a:image-worker
```

The name includes the namespace, yet its **permissions are not automatically confined there** if a RoleBinding in another namespace or a ClusterRoleBinding exists.

### 13.2. Default ServiceAccount and Token Mounting

Kubernetes automatically creates a `default` ServiceAccount per Namespace; Pods omitting `serviceAccountName` use it. Initially, the default SA typically holds minimal RBAC beyond basic API discovery, yet administrators can accidentally grant it more.

Modern Kubernetes projects **short-lived rotating ServiceAccount tokens** via the TokenRequest flow as bearer credentials for the Kubernetes API. For apps not calling the API, disable automounting to reduce exposure:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token-review
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
```

This manifest is **for review only**: it lacks a real digest and complete Pod Security Restricted fields. `automountServiceAccountToken: false` does not revoke RBAC rights from the identity; it only prevents automatic token mounting via that mechanism, while an app could still receive credentials through other paths.

### 13.3. Never Bind `cluster-admin` to a Pod's SA

Granting `cluster-admin` to an app, sidecar, or routine automation turns an RCE into a cluster-wide threat. Use a dedicated SA per workload and grant only needed API verbs, resources, and `resourceNames`. If the app makes zero API calls, grant zero permissions and disable token mounting.

### 13.4. Bound Tokens and External Identity

Workload identity may integrate with OIDC, cloud IAM role federation, or external identity providers. Token audience, expiry, and binding matter; never treat a Kubernetes API token as an external API credential without properly configured external trust. Cloud IAM is also a path across cluster boundaries: a Pod's token may access external object storage or datasets even when its Kubernetes RBAC is tiny.

### 13.5. Safely Checking Permissions

```bash
# READ-ONLY: checks permissions of the currently authenticated identity.
kubectl -n security-lab auth can-i get configmaps
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl auth can-i get nodes
```

Using `kubectl auth can-i --as=system:serviceaccount:...` requires **`impersonate`** permission to simulate another identity, which is not a default privilege. If lacking impersonation rights, never try extracting another SA's token to test; ask an admin using approved cluster RBAC audit tooling.

## 14. Secrets and Indirect Reading via Pod Creation

### 14.1. `get secrets` Is Not the Only Path to Secret Data

A user denied `get` on Secrets can still read a Secret if permitted to **create a Pod referencing that Secret in the same namespace**, because the Pod can mount the Secret as files or env vars and surface it via the workload process. Kubernetes Secrets security docs warn explicitly about this. Therefore `create pods`, `create deployments`, `patch pods`, `exec`, and workload-mutation rights belong in your **Secret access threat model**, not solely `get/list secrets`.

### 14.2. Non-Exposing Analysis Example

```text
RoleBinding team-a:
  user developer can create Pods in team-a
  user developer cannot get Secrets directly

Existing Secret in team-a:
  payment-api-key

Risk:
  developer may create a Pod that mounts payment-api-key
  then may retrieve/emit its contents through approved Pod interactions.

Conclusion:
  "cannot get secret" via API does NOT alone prove secret confidentiality.
```

This lesson **does not instruct creating a Pod to read real Secrets**; labs use dummy Secret names and analyze permissions. In production: separate workloads/Secrets by namespace and RBAC, and use admission controls over mounts, secret-store policies, and workload identities.

### 14.3. Namespaces Scope Secret Objects, Not Encryption

Kubernetes Secrets are normally base64-encoded in API representations, not encrypted simply because `data` uses base64. Encryption at rest in etcd must be configured explicitly; RBAC, API auditing, storage backups, etcd, kubelet, and node permissions all matter.

### 14.4. Node Trust and Privileged Containers

Kubernetes documentation warns that a privileged container on a node can access Secrets used by other Pods on that node via host access. A privileged `team-a` Pod sharing a node with `team-b` creates cross-namespace data exposure risk. **Never rely on Secret resource scoping alone to protect against node compromise.**

### 14.5. Preventive Policies

- Use separate namespaces for workloads/tenants with distinct Secret trust boundaries.
- Block `privileged` and `hostPath` Pods via Pod Security Admission and advanced admission rules.
- Restrict `create/patch pods` and workload controllers.
- Use SAs with zero API rights when unneeded and set `automountServiceAccountToken: false`.
- Keep Secrets short-lived/rotatable and audit anomalous access.
- Enforce encryption at rest, KMS, and well-designed secret managers.
- Never print Secret values, kubeconfigs, or tokens in CI, logs, or case studies.

## 15. NetworkPolicy: Essential Network Boundary Between Namespaces

### 15.1. Missing Default-Deny Is Frequently Misunderstood

Per Kubernetes NetworkPolicy docs, when no policy selects a Pod for ingress or egress, the Pod is **non-isolated** in that direction. Cross-namespace network reachability normally exists whenever CNI and cluster routing allow. A `Namespace` or `Service` **does not close connections by itself**.

### 15.2. Creating a Default-Deny Ingress/Egress Policy in a Lab Namespace

```yaml
# DO NOT apply to a production namespace without a plan:
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: security-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all Pods in `security-lab` and defines no `ingress`/`egress` allow rules, requesting denial in both directions (when supported by the CNI). It can block **DNS, metrics, probes, webhook callbacks, and service traffic**, so allow rules must be designed before real deployment.

### 15.3. Pattern Allowing Frontend Namespace → API Pod:8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-approved-frontend
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-zone: frontend-approved
          podSelector:
            matchLabels:
              role: gateway
      ports:
        - protocol: TCP
          port: 8080
```

Crucial detail: `namespaceSelector` and `podSelector` **within the same `from` list item** require **both** to match: a Pod with label `role=gateway` inside a Namespace labeled `access-zone=frontend-approved`. Accidentally splitting them into two separate items creates a logical OR and can allow far broader traffic than intended.

### 15.4. Do Not Assume Every Label Is Securely Governed

If a tenant can edit `Namespace.metadata.labels.access-zone` to `frontend-approved`, they can trick another namespace's policy into trusting their source zone. Labels used as authorization selectors must be platform-protected.

### 15.5. CNI Is the Actual Enforcement Point

An existing NetworkPolicy object proves nothing about packet blocking if the CNI does not support it. Verify the CNI vendor/version, effective policies, and positive/negative tests from authorized Pods. Connections established before a policy change behave per implementation; re-test and plan migrations.

### 15.6. Paths Not Guaranteed Blocked by NetworkPolicy

Standard Kubernetes NetworkPolicy provides no L7 auth/TLS, no ordered deny rules, no consistent `hostNetwork` filtering across all CNIs, and no `localhost` isolation between containers in the same Pod. Nor does it stop an API user permitted to run `kubectl exec`/`port-forward` from opening another access path. Keep API RBAC, node firewalls, admission, and app auth separate.

## 16. DNS, Service Names, and Cross-Namespace Discovery

### 16.1. DNS Resolves Names; It Does Not Authenticate Callers

`database.data.svc.cluster.local` is the Service DNS identifier in namespace `data`, not a policy restricting use to `data` Pods. DNS resolution is typically available cluster-wide; limiting topology discovery or traffic requires DNS policies, NetworkPolicy/CNI, and app auth.

### 16.2. The Same Short Name Resolves Differently per Namespace

`database` inside `team-a` uses different DNS search paths than `database` inside `data`. FQDNs prevent targeting mistakes, yet **do not turn DNS names into authorization**. An attacker can probe known FQDNs without needing `kubectl get services` if a network path to DNS exists.

### 16.3. Intentional Cross-Namespace Service Calls by Policy

Suppose `team-a` must read from `data`:

- The API client in `team-a` receives an application-level identity.
- `data`'s NetworkPolicy permits TCP to exact target Pods from protected source labels.
- The endpoint enforces TLS/mTLS when required by the threat model.
- ServiceAccounts/API RBAC do not need widening simply because an app calls an HTTP Service over the network.
- Never grant a ClusterRoleBinding to “allow DNS” or “allow TCP connections.”

### 16.4. When NetworkPolicy Denies Egress, DNS Can Fail Too

A default-deny egress policy can block calls to `kube-dns`/CoreDNS; apps report “host not found” even when the target Service is up. Design DNS allow rules to trusted resolvers matching node/CNI/cluster policy. Avoid opening `0.0.0.0/0` egress just to fix DNS unless genuinely required.

### 16.5. DNS Discovery Does Not Equal Data Read

Resolving `secrets-service.team-b.svc` does not let a Pod read Secret API objects in Namespace B. However, if the Service lacks application auth, network reachability alone may expose data. **Control-plane authorization and data-plane application authorization are separate mechanisms.**

## 17. ResourceQuota, LimitRange, and Resource Boundaries

### 17.1. Quotas Are Not a Sandbox

`ResourceQuota` is a namespaced object capping aggregate resource requests/limits and API object counts across supported keys. `LimitRange` sets default/min/max requests/limits on containers/PVCs, preventing unbounded workloads. They mitigate **noisy neighbors** and quota-exhaustion DoS, yet neither block cross-namespace packets, isolate the kernel, nor prevent every form of resource exhaustion.

### 17.2. Lab Quota Example for Review

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-a-budget
  namespace: security-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "12"
    services: "6"
    configmaps: "30"
```

This is a **sample**, not for verbatim production use. When a namespace enforces CPU/memory quotas, creating Pods without matching requests/limits can be rejected at admission; pair with LimitRange or explicit resource specs. Quotas are per-namespace, not a global budget across multiple namespaces owned by one tenant.

### 17.3. LimitRange Example

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: security-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      max:
        cpu: "2"
        memory: 2Gi
```

Resource limits must fit the workload; setting them too low causes `OOMKilled`/throttling and impacts availability. They do not replace node isolation for untrusted tenants.

### 17.4. Sources of Contention Outside Quotas

- Network bandwidth, conntrack, and state-table exhaustion.
- Shared storage throughput, IOPS, and backend quotas.
- API server request storms (mitigated with API Priority and Fairness, RBAC, and rate limits).
- Node kernel limits, filesystem inodes, and PID pressure.
- DaemonSet or privileged workloads that tenants should never create themselves.
- Failing admission controllers/webhooks slowing cluster APIs.
- Shared registries, DNS, and CSI/CNI systems.

### 17.5. Measuring Effectiveness

Monitor `ResourceQuota.status.used/hard`, actual Pod resource consumption, throttling, OOMs, evictions, node pressure, and API request rates. A quota that is routinely bypassed via cluster-level controller/admin privileges should be treated as a governance gap.

## 18. Pod Security Standards and Pod Security Admission

### 18.1. Three Profiles

Kubernetes Pod Security Standards (PSS) define:

- **Privileged:** permissive, for tightly governed system/infrastructure workloads needing privileges.
- **Baseline:** prevents known privilege escalations while staying flexible for common apps.
- **Restricted:** enforces stricter best practices for lower-trust Pods: non-root, dropped capabilities, seccomp, and forbidding host namespaces/privileged patterns.

Built-in Pod Security Admission (PSA) enforces PSS via **Namespace labels** at admission time (stable since Kubernetes v1.25). **Never assume all namespaces share the same enforcement:** cluster administrators configure policy defaults, exemptions, and Namespace labels.

### 18.2. Enforce, Audit, and Warn Are Different

| Mode | Effect |
|---|---|
| `enforce` | Rejects violating Pods at corresponding admission checks |
| `audit` | Adds annotations to audit events without blocking |
| `warn` | Returns warnings to the caller without blocking |

### 18.3. Labeling a Namespace for Restricted Enforcement

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

This is an **analysis manifest**—never apply or run `kubectl label --overwrite` on production namespaces without inventory and approval, as it can block Pods/rollouts that are not yet compliant. For clusters needing policy stability across upgrades, consider pinning `*-version` to a reviewed Kubernetes minor version; `latest` shifts on upgrade. Verify actual cluster-wide exemptions and system namespace handling.

### 18.4. Key Restricted Controls

- `privileged: true` is prohibited.
- `hostNetwork`, `hostPID`, and `hostIPC` are prohibited.
- `hostPath` volumes and several volume types are prohibited.
- `allowPrivilegeEscalation: false` required for Linux containers.
- Non-root required; UID 0 disallowed per constraints.
- Drop `ALL` Linux capabilities; only allowlisted additions such as `NET_BIND_SERVICE`.
- Seccomp `RuntimeDefault` or `Localhost`; no `Unconfined`.
- Additional AppArmor/SELinux, `procMount`, `sysctls`, and settings depending on version.

**Always check PSS docs for your exact Kubernetes version.** Setting `runAsNonRoot: true` while omitting other fields is insufficient to pass Restricted.

### 18.5. PSA Checks Admission Config, Not Runtime IDS

PSA does not detect exploited RCE code, verify image signers, create network isolation, or scan runtime CVEs. Nor does it immediately terminate pre-existing Pods when Namespace labels change (depending on operation/update/admission semantics); audit running workloads and runtime policy drift separately.

### 18.6. Namespace Labels Are Privileged Policy Controls

If developers can update labels on their own Namespace, they could try switching `enforce=restricted` to `privileged`, depending on RBAC/admission. Namespace management permissions belong to the **policy control plane**; restrict editors and enforce mutating/validating guardrails where appropriate.

## 19. Admission Webhooks, Policy Engines, and Security Boundaries

### 19.1. An API Request Crosses Multiple Checks

A Pod creation request typically traverses authentication, authorization, admission (mutating/validating controllers/webhooks), persistence, scheduling, and kubelet execution. Each component has its own scope and failure behavior.

```mermaid
flowchart LR
    USER["Human/CI/ServiceAccount"] --> AUTHN["API authentication"]
    AUTHN --> AUTHZ["RBAC/authorization"]
    AUTHZ --> ADM["Mutating + validating admission, PSA"]
    ADM --> STORE["API resource persisted"]
    STORE --> SCHED["Scheduler"]
    SCHED --> NODE["Kubelet + runtime on node"]
    NODE --> PROC["Running containers"]
    PROC --> OBS["Telemetry, policies, runtime checks"]
```

This diagram simplifies the real flow (webhook ordering, API aggregators, controllers, status updates). Key point: **RBAC/PSS before Pod creation does not replace kernel and CNI controls after the Pod starts**.

### 19.2. When Is a Policy Engine Needed Beyond PSA?

PSA enforces the general PSS baseline, whereas organizations often also need to:

- Allow only images signed by a trusted Cosign identity and pinned by digest.
- Restrict `hostPath` by specific approved use cases rather than volume type alone.
- Require `automountServiceAccountToken: false` for apps not needing the Kubernetes API.
- Bind `serviceAccountName` to workload labels or team namespaces.
- Require NetworkPolicy/ResourceQuota/LimitRange before tenants deploy.
- Block insecure Ingress/Gateway routes or admin ports.
- Require a specific RuntimeClass/node pool for untrusted code.
- Forbid binding `cluster-admin` to application service accounts.
- Prevent tenants from tampering with namespace policy labels.

Tools such as Kyverno, OPA Gatekeeper, ValidatingAdmissionPolicy, or custom webhooks can help depending on cluster version. Never assume logical policy YAML is valid across every engine verbatim.

### 19.3. Webhooks Are Cluster-Scoped Risk

`ValidatingWebhookConfiguration` and `MutatingWebhookConfiguration` are cluster-scoped. A compromised webhook, editable rules/CA bundles, or overly broad match rules can cause outages or alter Pod specs across many namespaces. Namespace owners must never hold cluster-wide webhook edit rights.

### 19.4. `failurePolicy` and Availability

Webhook timeouts and `failurePolicy` can allow Pods to be created unchecked (fail-open) or halt rollouts cluster-wide (fail-closed) depending on configuration. Security-critical policies should generally fail closed per the threat model, paired with HA, monitoring, tuned timeouts, and break-glass governance to minimize outages. Never flip `failurePolicy: Ignore` just to “make the pipeline green” without risk review.

### 19.5. Policies Can Be Bypassed via Controllers or Subresources

Audit `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, and workload controllers (`deployments`, `jobs`, `daemonsets`) with `create`/`update`/`patch`. Blocking direct `create pods` while allowing `create deployments`/`jobs` still lets controllers spawn Pods on the user's behalf; Pod admission remains crucial, and Role audits must cover controllers too.

## 20. Node Boundary: Shared Kernel, Kubelet, and Blast Radius

### 20.1. The Node Is a Technical Boundary Among Co-Resident Pods

The Kubernetes scheduler can place Pods from different Namespaces on the **same node**. Containers share the kernel, node filesystem, page cache, cgroup hierarchy, kubelet, and node daemon agents. Linux namespaces narrow visibility, yet do not give each tenant an isolated kernel.

### 20.2. When a Host Is Compromised

An attacker achieving privileged node access can, depending on actual rights:

- Read/modify container files and volumes on the node.
- Interfere with the network dataplane and kubelet/runtime processes.
- Access Secret data delivered by kubelet to workloads on that node.
- Replace image/runtime binaries, inject processes, or read accessible memory.
- Abuse node credentials/cloud IAM if present.
- Impact Pods from other namespaces on the same node.

Node compromise does not automatically equal `cluster-admin`, yet **kubelet credentials and controllers** hold significant operational power; from a node, an attacker can look for lateral movement paths to the API/cluster via misconfigurations or vulnerabilities.

### 20.3. `hostPath` Connects Directly to the Host Filesystem

A `hostPath` mount brings a host path into a Pod; unsafe configurations can expose runtime sockets, kubelet directories, certificates, node credentials, container rootfs, or other Pods' data. No kernel exploit is required to abuse an overly broad `hostPath`. PSS Restricted prohibits `hostPath`.

### 20.4. Privileged and Host Namespace Modes

- `privileged: true`: grants broad host/device capabilities, weakening many isolation controls.
- `hostPID: true`: gives process visibility into the host PID namespace.
- `hostIPC: true`: shares host IPC resources.
- `hostNetwork: true`: places the Pod in the host network namespace, bypassing many Pod IP/NetworkPolicy assumptions.
- Host socket mounts: can grant control over the container runtime or host services.

Never run these configurations in a lab “to inspect the host” without explicit authorization; use **YAML reviews and policy negative tests**.

### 20.5. Node Isolation Requires More Than `nodeSelector`

Placing tenant workloads on dedicated node pools reduces co-location, yet you must also protect labels/taints/tolerations, scheduler policies, cloud autoscalers/node groups, and service agents. A tenant permitted to specify `nodeName`, tolerations, or node affinity can try scheduling onto another pool without admission guardrails.

### 20.6. Boundaries Still Shared After Separating Nodes

Control plane/API server, etcd, CNI/CSI controllers, registries, cloud IAM, and operators may still be shared; node isolation shrinks node-local blast radius yet **does not create a separate cluster**. If tenants run completely untrusted code, consider sandboxed runtimes and/or dedicated clusters.

## 21. Propagation Risk from Pod to Node and Cluster: Threat Chain

```mermaid
flowchart TD
    INPUT["Malicious input reaches container app"] --> RCE["Compromised process in container"]
    RCE --> POD["Shared Pod localhost/volume/SA credential"]
    RCE --> NODE{"Excess privilege/host mount/kernel exploit?"}
    POD --> API{"SA RBAC or app API grants cross-boundary access?"}
    API -->|"Yes"| NS["Other resources/namespaces or cluster APIs"]
    API -->|"No"| LIMIT["Limited to permissions and reachable services"]
    NODE -->|"Yes"| HOST["Worker node compromised"]
    NODE -->|"No"| LIMIT
    HOST --> OTHER["Other Pods/volumes on same node"]
    HOST --> KUBE{"Kubelet/cloud token/operator privilege available?"}
    KUBE -->|"Yes"| CLUSTER["Potential cluster/larger blast radius"]
    KUBE -->|"No"| HOSTLIMIT["Node-scoped blast radius; investigate"]
```

This diagram depicts **necessary conditions**, not exploitation instructions, and does not imply every RCE leads to `cluster-admin`.

### 21.1. Distinct Propagation Paths

- **Data-plane lateral movement:** unauthenticated HTTP/API/database services over an open network.
- **Control-plane authorization abuse:** ServiceAccount/token holding object create/edit permissions.
- **Host privilege escalation:** `privileged`/`hostPath`/host namespaces or kernel/runtime CVEs.
- **Supply-chain control:** operators/CI/controllers allowed to update images or webhooks across namespaces.
- **Cloud IAM abuse:** K8s workload identity linked to external cloud access.

### 21.2. Defense-in-Depth at Every Hop

| Hop | Limiting Controls |
|---|---|
| External input → process | Patch CVEs, authn/authz, input validation, WAF/rate limits |
| Process → container runtime | Non-root, drop caps, seccomp, LSM, read-only rootfs |
| Container → sibling sidecar | Split Pods when trust differs, constrain shared volumes/localhost endpoints |
| Pod → Kubernetes API | Least-privilege SA, short-lived tokens, automount false when unneeded |
| Pod → another namespace | NetworkPolicy, L7 auth, scoped RBAC, and trusted labels |
| Pod → node | Restricted PSA, block `hostPath`/privileged/host namespaces, sandboxes |
| Node → cluster | Kubelet auth/cert hardening, scoped node IAM, API RBAC/auditing |
| Cluster → external cloud/data plane | Cloud IAM federation policies, egress/identity guardrails |

### 21.3. Do Not Equate Pod Creation Rights with `cluster-admin`

An attacker holding only `create pods` in namespace `lab` does not necessarily have API access to `prod` Pods. Yet if they can create a privileged Pod, mount the host filesystem, or mount Secrets in that namespace, **indirect impact** can reach far beyond `get` API permissions. Always pair RBAC audits with PodSpec admission and Secret-mount analysis.

## 22. Cluster Control Plane: Cluster-Scoped Objects and Privileges

### 22.1. A Cluster Spans Multiple Trust Planes

- **API server:** authenticates/authorizes requests, runs admission, exposes objects.
- **etcd:** persists cluster state and Secret data (needs encryption at rest and backup controls).
- **Scheduler:** decides node placement.
- **Controller manager/operators:** reconcile resources via their granted permissions.
- **Kubelets/runtime:** execute workloads on nodes.
- **CNI/CSI/Ingress/Gateway controllers:** coordinate networking, storage, and edge traffic.
- **Cloud control plane:** managed clusters, nodes, load balancers, and IAM outside Kubernetes Namespaces.

No `metadata.namespace` field can isolate all of these planes by itself.

### 22.2. Cluster-Level Permissions Requiring Strict Auditing

- `cluster-admin`, ClusterRoleBindings to broad groups.
- `get/list/watch secrets -A`, `nodes/proxy`, certificate/CSR approvals.
- `create/patch daemonsets` with broad permissions and weak admission.
- `update namespaces`, especially PSA policy labels and tenancy labels.
- `update ValidatingWebhookConfiguration`/`MutatingWebhookConfiguration`.
- `update CRDs` or controllers holding cluster-wide privileges.
- `patch nodes`/`pods/eviction`/critical scheduling resources.
- `impersonate` users/groups/ServiceAccounts.
- Administering cloud IAM, networking, or etcd backups.

Not all of these immediately confer full admin on every platform, as impact depends on policy and implementation, yet all must be treated as security-sensitive operations.

### 22.3. Shared Admission and CRDs Are Cross-Namespace Risks

A CRD instance may be namespaced while its managing controller holds a cluster-wide ClusterRoleBinding. If the controller suffers SSRF, template injection, or flawed reconciliation, the custom resource's Namespace scope **does not stop** the controller from acting elsewhere. Restrict controller watch namespaces, ServiceAccount RBAC, and admission validation.

### 22.4. Node Pools Do Not Block Cluster-Wide Controllers

An operator in `platform-system` permitted to modify Deployments in any namespace can alter `team-a` and `team-b` workloads even if their Pods sit on separate node pools. Review high-privilege service accounts, controller images, and admission/webhook availability.

### 22.5. Auditing and Incident Scope

Kubernetes API audit logs record who ran `create/patch/delete` on which resource, including `requestURI`, user, resource, namespace, and response. Never log raw tokens/Secret values in reports; configure audit levels to avoid recording credential-bearing request bodies. Node, runtime, and cloud audit logs complement API audits because API logs miss process activity inside containers.

## 23. CSI/PVs and Data Crossing Namespace Boundaries

### 23.1. PVCs Are Namespaced, PVs Are Cluster-Scoped

A `team-a` Pod mounts PVC `team-a/data`; the underlying PV object is cluster-scoped and bound by the storage controller. Dynamic provisioning and StorageClasses partition logical storage, yet backend disks/shares follow their own lifecycle. A deleted/released PVC can leave data behind depending on reclaim policy and cleanup.

### 23.2. Storage Risks to Evaluate

- PV reclaim policies (`Retain`/`Delete`) and data sanitization.
- Storage backend multi-tenancy and volume access modes.
- CSI node/controller privileges and credentials.
- Cross-node attach/reattach behavior.
- Snapshot permissions, backups, and encryption keys.
- Shared filesystems (NFS/Ceph), Unix permissions, and SELinux labels.
- `hostPath`/Local PVs connecting directly to node filesystems.
- `volumeMount.readOnly` vs. underlying source still writable by peers.

### 23.3. Do Not Interpret `ReadWriteOnce` as “Strictly One Pod”

`ReadWriteOnce` typically allows read-write mounting by **a single node**, meaning multiple Pods on that same node can share the volume depending on the driver; `ReadWriteOncePod` specifically targets single-Pod access where supported. Check CSI and Kubernetes version semantics rather than treating access modes as tenant security policies.

### 23.4. Secret and ConfigMap Volumes Differ from PVs

Secret/ConfigMap/projected volumes use kubelet delivery semantics distinct from PVC/PVs. API namespacing and Secret RBAC do not replace OS-level mount permissions and node trust. Whenever a user can create Pods mounting Secrets in a namespace, treat that as a potential data-reading path.

### 23.5. Data Residency and Backups

Deleting a Namespace does not guarantee all backups, Snapshots, object storage, external databases, or persistent volumes were securely purged. Data deletion responsibilities must tie into storage lifecycle, retention policies, encryption keys, and auditing.

## 24. Multi-Tenancy: Soft, Stronger, and Trust-Based Isolation

### 24.1. There Is No Single Switch for `hard-tenant-isolation=true`

Kubernetes multi-tenancy combines control-plane isolation with data-plane/network/storage/node isolation. Namespace-per-tenant suits **trusted internal teams** sharing a platform under scoped permissions. Untrusted customer code requires strong sandboxes, VMs, dedicated nodes, and potentially dedicated clusters.

### 24.2. Core Models

| Model | Advantages | Security Limitations |
|---|---|---|
| Namespace per team/workload | Low cost, easy quotas/RBAC/PSA/NetworkPolicy | Shared API/nodes/CNI/CSI; not a hard kernel boundary |
| Namespace + dedicated node pool | Reduces co-resident container escape/noisy neighbor | Control plane/controllers/cloud IAM remain shared |
| Sandboxed runtime (gVisor/Kata-like) | Shrinks shared-kernel trust via user-space kernel/VM | Compatibility, performance, and storage/network integration need testing |
| Virtual control plane per tenant | Tenants manage broader API scopes without cluster-scoped conflicts | Worker nodes/data plane may still be shared |
| Dedicated cluster per tenant | Separates control plane/etcd/nodes and admin scope | Cloud accounts/IAM/network/registries may remain shared; higher ops cost |
| Dedicated cloud account/hardware | Stronger infrastructure trust separation | High cost and complexity; supply-chain/dependency/human risks remain |

Runtimes/products in this table are **architectural patterns**, neither enabled by default nor proof of a given protection level in every deployment.

### 24.3. Choose Based on the Threat Model

- **Soft multi-tenancy:** teams inside the same organization largely trusting one another, mainly preventing accidents or overreach.
- **Stronger isolation:** departments or customer workloads holding distinct secrets requiring tighter RBAC/network/storage/node boundaries.
- **Untrusted code execution:** customers uploading arbitrary code needing sandboxes or dedicated nodes/clusters, plus strict API/metadata limits.
- **Regulated/high-impact workloads:** requiring strong auditing, encryption, identity isolation, cluster/cloud boundaries, and data sovereignty.

### 24.4. Keep Cluster Contexts Clear in Operations

A `prod` namespace in a dev cluster differs completely from `prod` in a production cluster. `kubectl config current-context` matters more than namespace names. Never share the same credentials or automation roles across dev and prod; use separate identities and approval paths.

### 24.5. “Dedicated Clusters” Still Share Upstream Dependencies

Two clusters might still share container registry credentials, cloud IAM, DNS zones, GitOps controllers, Terraform state, and shared VPC/storage. Compromising a shared dependency can impact multiple clusters. Audit root trust boundaries beyond the Kubernetes API.

## 25. Designing Across Two Axes: Control Plane and Data Plane

```mermaid
flowchart LR
    TENANT["Tenant/workload trust model"] --> CP["Control-plane isolation\nAPI scope, RBAC, admissions"]
    TENANT --> DP["Data-plane isolation\nnetwork, node, storage, sandbox"]
    CP --> NAMESPACE["Namespaced resources + policies"]
    CP --> VCP["Virtual/dedicated control planes"]
    DP --> NETPOL["CNI NetworkPolicy + app auth"]
    DP --> NODEPOOL["Dedicated nodes + secure kubelet"]
    DP --> SANDBOX["Sandbox RuntimeClass + kernel isolation"]
    DP --> STORAGE["CSI/PV isolation + encryption"]
    NAMESPACE --> REVIEW["Verify effective boundaries via tests"]
    VCP --> REVIEW
    NETPOL --> REVIEW
    NODEPOOL --> REVIEW
    SANDBOX --> REVIEW
    STORAGE --> REVIEW
```

### 25.1. Checking API RBAC Without Data Plane Is Incomplete

A subject denied `get pods` in another namespace can still open a TCP socket to that namespace's service. If the app lacks authentication, data leakage still occurs. NetworkPolicy and app auth must be verified against real traffic sources.

### 25.2. Checking NetworkPolicy Without API Controls Is Incomplete

A user blocked from calling Pod B from Pod A by NetworkPolicy yet granted `patch deployment` in namespace B can swap the image and leak data through the new process. RBAC/admission governs an API path separate from the network path.

### 25.3. Separating Nodes Without Checking Cluster-Level RBAC Is Incomplete

A ServiceAccount in tenant A holding a ClusterRoleBinding to edit Deployments across all namespaces can still alter tenant B even when both tenants run on separate nodes.

### 25.4. Using a Sandboxed Runtime Without Checking Cloud IAM Is Incomplete

A sandbox mitigates kernel escapes, yet the workload may still carry an identity reaching unrestricted cloud buckets or queues. The threat model must cover external APIs and credentials.

## 26. Blueprint Model: Three Workloads, Three Trust Zones

### 26.1. Architectural Scenario

An enterprise operates:

- `frontend`: public API in namespace `web-prod`.
- `payments`: transaction service in namespace `payments-prod`.
- `analytics`: batch jobs processing less trusted data in namespace `analytics-lab`.

Requirements:

- Frontend calls only the main payments HTTPS API and never touches the database directly.
- Payments never exposes Secret values via the API; its SA holds only necessary API rights.
- Analytics must not call payments or cluster metadata, running in a separate sandbox node pool if risk is high.
- All Pods are non-privileged, images signed/pinned, workload RBAC minimal, and network policy default-deny.
- Platform operators holding cluster-wide rights are audited and constrained.

### 26.2. API Boundaries

```text
Human frontend team:
  can manage deployments/services in web-prod
  cannot get payment Secrets or update namespaces/cluster RBAC

Payments SA:
  can get one ConfigMap in payments-prod if needed
  no default cluster-wide permission
  token automount disabled if no K8s API use

Analytics SA:
  no K8s API use, automount false

Platform admin:
  limited, audited cluster-wide changes with approvals
```

### 26.3. Network Boundaries

```text
External LB:443 -> frontend Service
frontend Pods -> payments Service:8443 (allow)
payments Pods -> payment DB endpoint:5432 (allow)
analytics Pods -> analytics-specific endpoints (allow)
analytics Pods -> payments Service:8443 (deny)
frontend Pods -> DB:5432 (deny)
All other undesired ingress/egress: deny where CNI supports
```

“Deny” must be proven with NetworkPolicy/CNI/app ACLs and connectivity tests—never by naming conventions.

### 26.4. Node and Storage Boundaries

- Payments runs on a node pool with baseline Seccomp/AppArmor/SELinux, encryption, and reviewed privileged agents.
- Analytics uses a sandboxed runtime or dedicated node pool if required by the threat model.
- PVCs/StorageClasses segregate data and restrict snapshot/backup access.
- Tenants are barred from setting `hostPath`, `hostNetwork`, `privileged`, or `nodeName`/tolerations to bypass placement.
- Cluster operators and CSI/CNI controllers live in trusted platform scope with RBAC and image provenance reviews.

### 26.5. Proof Criteria

- API `kubectl auth can-i` tests for exact identities and namespaces.
- Positive/negative network tests with clear sources and destinations.
- PSA enforcement/rejection evidence from the lab namespace.
- Effective Pod `securityContext` and node pool placement.
- PVC/PV isolation and Secret access controls without reading raw Secret data.
- Audit logs for cluster-wide changes, `port-forward`, and `exec`.
- Runtime telemetry and drift alerts.

## 27. Verification Matrix: Never Call a Namespace Sealed Without Testing

### 27.1. State Explicitly What Must Be Proven

Every isolation claim requires **principal**, **asset**, **action**, **access path**, and **enforcement point**. Saying “team-a cannot read team-b Secrets” is meaningful only after verifying RBAC, Pod creation/mounts, operator/node access, and Secret distribution; a single `kubectl auth can-i` check does not prove all indirect paths are closed.

### 27.2. Evidence Checklist Table

| Assumption | Evidence | Negative Test |
|---|---|---|
| App runs non-root | PodSpec and effective process UID | Root/privileged Pod denied by PSA |
| Sidecar cannot read app files | VolumeMounts/per-container mounts | Unshared dummy file unreachable |
| Cross-namespace network blocked | CNI, NetworkPolicy, listener | Unauthorized Pod cannot connect |
| ServiceAccount A has no rights in B | Roles/RoleBindings and ClusterRoleBindings | `can-i get secrets -n team-b` = `no` |
| Namespace Restricted | PSA labels, audit, and exemptions | Privileged/`hostPath` Pod denied |
| Tenant cannot tamper with guardrails | Permissions to update namespaces/policies | `can-i patch namespaces` = `no` |
| Tenant cannot hijack host node | Node placement, admission, runtime limits | Host namespace fields denied |
| Different tenants' PVCs do not share data | PVC/PV/CSI, reclaim policy, labels | Unauthorized mount/snapshot denied |
| Operator cannot alter foreign namespace | ServiceAccount RBAC and watch scope | Cross-namespace modification unauthorized |
| Cluster admin rights minimized | ClusterRoleBindings, impersonation/audit | Unauthorized cluster-scoped API denied |

### 27.3. Include a Positive Control

A failed TCP request could result from no listening process, bad DNS, or a crashed app—not NetworkPolicy enforcement. A positive control proves an authorized caller reaches the live service; a negative control proves an unauthorized caller is denied. The same holds for RBAC: verify one allowed permission and one denied permission without reading real Secrets.

### 27.4. Evidence Must Exclude Secrets

Reports record cluster context, source SA/Pod UID, target resource, namespace, policy names, node, image digest, timestamp, and result; never print kubeconfigs, raw tokens, Secret YAML, or env vars containing passwords.

## 28. Protecting Controls from Namespace Users Themselves

### 28.1. Who Can Edit Policies?

A namespace with `default-deny` NetworkPolicy, `pod-security.kubernetes.io/enforce=restricted`, and tight RBAC loses its guarantees if tenants can delete policies, alter Namespace labels, or grant themselves `cluster-admin`.

### 28.2. Permission Design Matrix

| Actor | May Be Permitted | Should Not Be Granted by Default |
|---|---|---|
| App developer | Roll out approved images in assigned namespace | Patch cluster RBAC or PSA labels |
| CI release identity | Update manifests and verified image digests | Impersonate admins or edit webhooks |
| Security namespace manager | Review/publish NetworkPolicies and RoleBindings | Disable global guardrails |
| Platform operator | Update CNI/CSI/ingress via change control | Read tenant data unaudited |
| App ServiceAccount | Minimal Kubernetes API verbs or none | `list/watch secrets -A` |
| Incident responder | Scoped containment with approval/TTL | Unlogged changes with no rollback |
| GitOps controller | Sync strictly required namespaces | Full cluster-wide access for every repo |

### 28.3. Labels Are Policy Assets

PSA labels and Namespace labels used in NetworkPolicy `namespaceSelector` govern the reach of many Pods. Never allow tenants to edit `access-zone=trusted` when the trust model relies on that selector. Use RBAC, admission policies, policy-as-code, and auditing on `update/patch namespaces`.

### 28.4. Operators and GitOps Can Cross Boundaries

A GitOps controller or External Secrets controller in `platform-system` can still hold a ClusterRoleBinding or cloud IAM spanning many namespaces, cluster objects, or cloud resources. Constrain watch scope, identity, source repositories, signer provenance, and permissions, assessing remaining blast radius if the operator is compromised.

### 28.5. Audit Permissions on Pod Controllers

A user lacking `create pods` who holds `create deployments`/`jobs` can still ask controllers to spawn workloads. Pod admission must still enforce PSS/custom rules; restricting direct Pod creation alone leaves workload paths exposed.

## 29. Diagnosing Boundary Crossings

### 29.1. Classifying by Source

| Observation | Potential Failure Source | Evidence |
|---|---|---|
| User in `team-a` edits `team-b` Pod | RoleBinding/ClusterRoleBinding, impersonation | API audit + `kubectl auth can-i` |
| Cross-namespace database connection | Missing/flawed NetworkPolicy, app auth | CNI selectors, source/target logs |
| Sidecar calls admin `localhost` | Shared Pod network | Pod spec and process listeners |
| App reads file modified by sidecar | Shared volume | VolumeMounts and file permissions |
| Restricted Namespace allows privileged Pod | PSA mode/exemption or pre-existing Pod | PSA labels/audit/admission |
| Privileged Pod sees host data | `hostPath`/host namespaces, runtime | Node/Pod security context |
| Secret exposed despite `get` denied | Pod creation/mount rights or node access | Roles and Pod/Secret references |
| Tenant affects entire cluster | Operator/cluster-wide role/webhook | Controller SA, cluster audit |
| PVC contains old data | PV reclaim/CSI storage sanitization | PV/StorageClass/storage audit |

### 29.2. Triage Workflow Without Expanding Privileges

1. Record cluster context, Namespace, Pod UID, ServiceAccount, and UTC timestamp.
2. Distinguish API action, network packet, filesystem access, or node activity.
3. Check RBAC and PSA for API/Pod creation issues.
4. Check app listeners, CNI/NetworkPolicy, and app auth for TCP traffic issues.
5. Check volumes, Secret refs, and PVC/PV/CSI for data issues.
6. Check `privileged`, `hostPath`, host network, and kubelet/IAM if node risk is suspected.
7. Reproduce using dummy resources in an authorized lab.
8. Fix the minimal control, re-run positive/negative tests, and retain logs/audits.
9. Never presume full cluster compromise from one Pod RCE—nor rule out node compromise merely because Namespaces differ.

### 29.3. Never Use Bypasses to “Fix” Errors

Never assign `cluster-admin` to an app, enable `privileged`, delete NetworkPolicies, or downgrade PSA to `privileged` just to make tests pass. Production emergencies require approvals, TTLs, auditing, and rollback; labs rely on read-only checks and tabletop drills.

## 30. Incident Tabletop: Blast Radius from Compromised Pod to Node and Cluster

### 30.1. Hypothetical Timeline

```text
09:00 Signed image D1 deployed in team-a namespace.
09:10 Pod also runs metrics sidecar.
09:20 RCE compromises app process.
09:25 App calls sibling localhost admin endpoint.
09:30 Pod ServiceAccount token is mounted.
09:35 SA has a cross-namespace RoleBinding.
09:40 Node co-hosts team-b Pod and privileged platform agent.
09:45 SOC detects unusual Kubernetes API actions.
```

This is a tabletop exercise—never run exploit code or access unauthorized data.

### 30.2. Investigation Diagram

```mermaid
flowchart TD
    ALERT["Unexpected Pod behavior"] --> ID["Pod UID, image digest, SA, node"]
    ID --> POD["Sidecar localhost and volumes"]
    ID --> API["SA RBAC and cluster bindings"]
    ID --> NODE["Host mounts/privileges/kubelet identity"]
    POD --> SCOPE["Determine actually affected resources"]
    API --> SCOPE
    NODE --> SCOPE
    SCOPE --> Q{"Evidence of node or cluster compromise?"}
    Q -->|"No"| CONTAIN["Contain workload and credentials"]
    Q -->|"Yes/suspected"| ESC["Escalate cluster/cloud IR"]
    CONTAIN --> FIX["Restore trusted workload and controls"]
    ESC --> FIX
    FIX --> TEST["RBAC, PSA, CNI, runtime tests"]
    TEST --> MON["Monitor and document findings"]
```

### 30.3. Evidence to Preserve

- UTC timeline, cluster context, Namespace, Pod UID, node pool, and image digests.
- App/sidecar/init images, volumes, `securityContext`s, and SA identity.
- Role/RoleBinding/ClusterRole/ClusterRoleBinding subjects and rules.
- PSA labels/exemptions and audit metadata.
- NetworkPolicy/CNI paths, traffic source/destination, and DNS logs.
- PVC/PV/CSI references and Secret mounts **without capturing raw Secret data**.
- Kubelet/runtime and cloud IAM audits where authorized.
- Actual containment/approvals/rollbacks and unverified assumptions.

### 30.4. Distinguishing Impact Levels

- **Container:** attacker controls the process with its current privileges.
- **Pod:** sibling `localhost`, shared files, and SA credentials can be abused.
- **Namespace:** Pod creation, Secret mounts, and API object permissions.
- **Cross-namespace:** network/application auth and RBAC grants.
- **Node:** only when evidence shows host privileges or kernel exploits.
- **Cluster/cloud:** only when evidence shows controller, kubelet, or cluster-wide IAM paths.

A Pod RCE **does not automatically** mean a node escape; nor is a node compromise confined to one Kubernetes Namespace.

### 30.5. Never Delete an Entire Namespace to “Remediate”

`kubectl delete namespace` can break services, wipe resources, and destroy evidence. The incident lead must select minimal-scope containment, preserve required logs/snapshots, and coordinate credential revocation under IR policy.

**Completion criteria:** table of confirmed/plausible/unknown paths, failed controls, negative tests, owners, and rollback/monitoring plans.

## 31. Lab 1 — Distinguishing Linux Namespaces from Kubernetes Namespaces

### 31.1. Objective

Use read-only API discovery and diagram analysis to prove a Kubernetes Namespace is not a shared Linux network/PID/mount namespace across all Pods. Create no new resources.

### 31.2. Tabletop Data

```text
Cluster dev:
  Namespace team-a:
    Pod a1 on Node-1
    Pod a2 on Node-2
  Namespace team-b:
    Pod b1 on Node-1
  Namespace data:
    Pod database on Node-2

a1 and b1 share Node-1 kernel but not their Pod net namespaces.
a1 and a2 share API namespace team-a, but are on different nodes.
```

### 31.3. Optional Read-Only Commands

```bash
# Only on an authorized lab cluster/context.
kubectl config current-context
kubectl get namespaces
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl -n team-a get pods -o wide
```

If RBAC denies `get namespaces` or `get pods`, record permission denied and use the tabletop data; never request `cluster-admin` just to run the lab.

### 31.4. Student Worksheet Table

| Two Objects | What Do They Share? | What Must Not Be Assumed? |
|---|---|---|
| App container and sidecar in `a1` | Pod network/`localhost`, selected volumes | Rootfs or PID namespace always shared |
| `a1` and `a2` | Kubernetes Namespace `team-a` | Same node/kernel networking or file mounts |
| `a1` and `b1` | `Node-1` kernel/kubelet | Same Kubernetes Namespace |
| `a2` and `database` | `Node-2` kernel | Same RBAC/Secret access |
| `team-a` and `team-b` | Cluster API/control plane | Automatic network deny or hard isolation |

### 31.5. Comprehension Check

1. Can `get pods -n team-a` list `team-b` Pods? No, not via this command/filter.
2. Can a `team-a` Pod open a TCP connection to a `team-b` Pod? Possibly, if routing and policies allow.
3. Does `kubectl -n team-a get nodes` mean Nodes belong to `team-a`? No, Nodes are cluster-scoped.
4. Can a single node failure take down Pods in two Namespaces? Yes, if co-located on that node.
5. Are two `Deployment/api` objects with the same name in two namespaces the same object? No.

**Passing criteria:** clearly distinguish Linux namespaces, Pod boundaries, API Namespaces, and node placement without reading any Secret contents.

## 32. Lab 2 — Two Containers in One Pod: `localhost`, PID, and Volumes

### 32.1. Sample Pod to Read

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: siblings-review
  namespace: security-lab
spec:
  shareProcessNamespace: false
  automountServiceAccountToken: false
  volumes:
    - name: data
      emptyDir: {}
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      ports:
        - containerPort: 8080
      volumeMounts:
        - name: data
          mountPath: /work
          readOnly: true
    - name: telemetry
      image: registry.example.invalid/lab/telemetry@sha256:<DIGEST2>
      ports:
        - containerPort: 9090
      volumeMounts:
        - name: data
          mountPath: /work
```

This is tabletop data, not for deployment since digests are placeholders and security contexts are omitted.

### 32.2. Tasks

1. Do `app` and `telemetry` share `localhost`? **Yes**, via the shared Pod network namespace.
2. Does `containerPort` automatically start a listener? **No**, a process must bind/listen.
3. Can `telemetry` connect to `127.0.0.1:8080` if `app` listens there? **Yes, it can.**
4. Do the two containers share the same rootfs? **No**, only explicitly mounted shared volumes.
5. Does `app` mounting `/work` `readOnly` make the volume immutable? **No**; `telemetry` can write via its mount if DAC/LSM allow.
6. Does `shareProcessNamespace: false` share the PID tree? **No by default.**
7. Does `automountServiceAccountToken: false` revoke RBAC rights? **No**, it only prevents automatic token mounting.
8. Does a privileged sidecar alter the Pod's threat model? **Yes**, it can open paths to the host.

### 32.3. Positive/Negative Table

| Test with Dummy Resource | Expected |
|---|---|
| `telemetry` calls `localhost:8080` | Possible PASS if `app` listens |
| Another Pod calls `app` bound only to loopback | Expected fail over Pod IP |
| `app` reads shared `/work/data.txt` | PASS if file exists and permissions allow |
| `app` writes to `/work` read-only mount | DENY |
| `telemetry` writes to shared `/work` | Possible PASS if permissions allow |
| `telemetry` reads `app`'s image rootfs | No automatic mount path |
| `telemetry` sees `app`'s PID | Not by default with separate PID namespaces |

**Passing criteria:** clearly identify shared network/volumes/identities vs. non-shared components. Never run privileged Pods or read real process files/Secrets.

## 33. Lab 3 — Namespaced vs. Cluster-Scoped RBAC and Checking ServiceAccounts

### 33.1. Objective and Scope

Use only dummy RBAC declarations and `kubectl auth can-i` for your **current identity** on an authorized lab cluster. Never create or impersonate unfamiliar ServiceAccounts or read real Secrets.

### 33.2. Read-Only Permission Sample

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: docs-reader
  namespace: security-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: settings-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["safe-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: docs-reader-binding
  namespace: security-lab
subjects:
  - kind: ServiceAccount
    name: docs-reader
    namespace: security-lab
roleRef:
  kind: Role
  name: settings-reader
  apiGroup: rbac.authorization.k8s.io
```

This manifest is for review only; no SA/ConfigMap was created on a cluster. This RoleBinding does not grant `get secrets`, `list configmaps`, or cluster-wide rights.

### 33.3. Expected Table if Identity Has Only the Binding Above

| Resource/Action | Namespace | Expected |
|---|---|---|
| `get configmap safe-settings` | `security-lab` | ALLOW |
| `get configmap other-settings` | `security-lab` | DENY |
| `list configmaps` | `security-lab` | DENY |
| `get secrets` | `security-lab` | DENY |
| `get configmap safe-settings` | `team-b` | DENY |
| `patch nodes` | cluster | DENY |
| `create clusterrolebindings` | cluster | DENY |

**Note:** actual privileges are the union of **all** roles/bindings plus default discovery rights, so if the SA has other bindings, results may differ. Never assume full rights from one role without reviewing effective RBAC.

### 33.4. Read-Only Commands for the Learner's Account

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get configmaps
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl auth can-i patch nodes
```

These commands check the **currently logged-in principal**, not SA `docs-reader`. `--as=system:serviceaccount:...` requires impersonation permission; never spoof an SA or extract another SA's token.

### 33.5. Advanced Task

A RoleBinding in `team-b` references ClusterRole `view` and subject `system:serviceaccount:security-lab:docs-reader`. Question: can permissions in `team-b` change? **Yes**, if that RoleBinding actually exists and rules permit; the RoleBinding remains scoped to `team-b`, without becoming a cluster-wide grant.

**Passing criteria:** trace subject→role→binding→scope, distinguish RoleBinding-to-ClusterRole from ClusterRoleBinding, and test allow/deny under the exact identity.

## 34. Lab 4 — Secret Boundaries and Pod Creation Rights: Tabletop Without Reading Real Data

### 34.1. Scenario

```text
Namespace: team-a
  Secret: sandbox-token (dummy name only)
  Developer role:
    can create pods
    cannot get/list secrets

Namespace: team-b
  Secret: production-token
  Developer role:
    no create pods, no get/list secrets

Other facts:
  developer cannot update Namespace labels
  PSA Restricted enabled both namespaces
```

### 34.2. Questions

1. The user lacks `get secrets` yet has `create pods` in `team-a`. Must mounting `sandbox-token` into a Pod be evaluated? **Yes.** Kubernetes Secret security docs warn of this indirect path.
2. Does that automatically allow mounting `production-token` in `team-b`? **No**; Pod/Secret references are namespace-scoped and governed by RBAC/admission.
3. Must `create deployments` be reviewed similarly to `create pods`? **Yes**, controllers can create Pods.
4. Does setting `automountServiceAccountToken: false` on a Pod remove other Secret volumes? **No**; it only affects auto-mounting ServiceAccount credentials.
5. If a tenant runs a privileged Pod with `hostPath`, what risk do other Pods' node-local Secrets face? **Host-level exposure risk**—must be rejected.
6. Is base64 `Secret.data` encryption? **No.**
7. If a user has `list secrets`, can they read Secret data via the API? **Yes**, `list` must be strictly limited.
8. Does an admin deleting a Namespace guarantee deleting PV/backup data? **No**, that depends on storage lifecycle.

### 34.3. Paper Negative Tests

| Action | Expected by Policy |
|---|---|
| Developer `get secrets` `team-a` | DENY |
| Developer `create pods` `team-a` | ALLOW, **but** requires admission mount/security review |
| Developer `create pods` `team-b` | DENY |
| Developer `patch namespaces` | DENY |
| `team-a` Pod referencing `team-b` Secret directly | Disallowed cross-namespace Secret volume reference in Pod API |
| Privileged/`hostPath` Pod in `team-a` | DENY under Restricted/admission |
| Unneeded in-pod Kubernetes API token | `automountServiceAccountToken: false` |
| External secret manager identity | Separate IAM policy; never assume RBAC controls it |

### 34.4. Recommended Remediation

Segment workloads by Secret sensitivity, restrict `create/patch` on Pods/Deployments, enforce PSA Restricted, gate volume refs/SAs, use short-lived/rotatable credentials, enable Kubernetes encryption at rest, and govern external secret store policies. Audit API metadata **without printing Secret values in reports**.

**Passing criteria:** distinguish direct API rights from indirect Secret access via workload creation, with clear namespace/node/cluster boundaries.

## 35. Lab 5 — Cross-Namespace NetworkPolicy and AND/OR Selector Pitfalls

### 35.1. Objective

Design a policy for API Pods in `payments-prod` allowing TCP/8443 only from Pods labeled `role=gateway` **and** residing in a Namespace given platform label `access-zone=frontend`. Do not apply to production; use a tabletop or a lab namespace with verified CNI support.

### 35.2. Policy for Review

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-only-gateway
  namespace: payments-prod
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-zone: frontend
          podSelector:
            matchLabels:
              role: gateway
      ports:
        - protocol: TCP
          port: 8443
```

`namespaceSelector` and `podSelector` reside **in the same `from` item**, so they combine with AND. Placing them as two separate list items:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        access-zone: frontend
  - podSelector:
      matchLabels:
        role: gateway
```

allows **all Pods from the frontend namespace** OR **gateway Pods inside the policy's own namespace**, instead of the intersection. This is an easily missed widening bug when reviewing YAML.

### 35.3. Matrix

| Client | Namespace Label | Pod Label | Expected |
|---|---|---|---|
| Gateway F1 | `access-zone=frontend` | `role=gateway` | ALLOW TCP/8443 |
| Worker F2 | `access-zone=frontend` | `role=worker` | DENY |
| Gateway X1 | `access-zone=other` | `role=gateway` | DENY |
| Arbitrary tenant Pod | `access-zone=other` | `role=other` | DENY |
| Same-Pod app container | N/A | N/A | Loopback path not blocked by Pod NetworkPolicy |
| Node `hostNetwork` agent | Implementation-dependent | N/A | Do not infer outcome from this policy |

### 35.4. Cumulative Policy Note

Multiple NetworkPolicies selecting the same Pod have **additive allow rules**. Another `allow-all-ingress` policy would invalidate the DENY rows above. Inspect all active policies and the CNI dataplane, not one file alone.

### 35.5. Lab Cluster Verification Checklist

1. Verify cluster context, namespace labels, and CNI capability.
2. Confirm the API listens on the expected Pod IP/8443 via an approved positive test.
3. Launch dummy client Pods *only when authorized*, never touching real payments.
4. Test from F1 and F2 (expected allow/deny).
5. Test from X1 and record source namespace/pod labels.
6. If default-deny egress is active on clients, add the required egress allow rule for the **positive** path.
7. Verify actual results/observability rather than attributing every timeout to policy.
8. Prevent tenants from patching `access-zone` labels.

**Passing criteria:** distinguish YAML AND vs. OR selectors, additive policy unions, and CNI enforcement limits; never call NetworkPolicy API RBAC or L7 authentication.

## 36. Lab 6 — Restricted Pod Security Admission and Policy Bypass Cases

### 36.1. Objective

Analyze a namespace carrying these labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Never apply this manifest to an existing namespace without review—it can block Pod creation. When version-pinning is needed, set `*-version` to the cluster's reviewed Kubernetes minor version per docs.

### 36.2. Candidate Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-review
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
```

This is an analysis fixture, not a complete production spec because the image/digest is fake and workload needs are unverified; check PSS fields per Kubernetes version.

### 36.3. Negative Tests

| Change on Sample Pod | Expected Under Restricted |
|---|---|
| `privileged: true` | DENY |
| `hostPID: true` | DENY |
| `hostNetwork: true` | DENY |
| Add `hostPath: /var/run` volume | DENY |
| `allowPrivilegeEscalation: true` | DENY |
| `runAsUser: 0` | DENY |
| Container adds `CAP_SYS_ADMIN` | DENY |
| Remove `capabilities.drop: ALL` | DENY |
| `seccompProfile: Unconfined` | DENY |
| Add `privileged: true` sidecar | DENY entire Pod |
| Add ephemeral container violating PSS | DENY when admission/validation inspects it |
| Pod passes fields yet app needs cache write | May fail at runtime; PSA does not check business readiness |

### 36.4. Enforce / Audit / Warn

`enforce` blocks at admission; `audit` annotates audit events; `warn` warns the caller. Using `warn`/`audit` helps prepare migrations, yet **never** call them preventive controls.

### 36.5. Non-Destructive Live Checks

With lab permissions, read labels and cluster version:

```bash
kubectl version --client
kubectl get namespace security-lab --show-labels
kubectl -n security-lab get pods
```

Server-side dry-run (when approved) traverses admission/webhooks **without persisting** resources; webhooks must properly declare dry-run/`sideEffects`, so do not treat it as unconditionally zero-risk in production. If lacking rights, use the table above instead of requesting admin.

**Passing criteria:** inspect all container types, distinguish admission requests from runtime enforcement, and recognize how PSA exemptions/versioning alter results.

## 37. Lab 7 — Dedicated Nodes, PV/PVC, and Choosing a Tenant Isolation Model

### 37.1. Problem Statement

```text
Cluster shared:
  Namespace alpha: app workloads; secrets alpha
  Namespace beta:  customer-supplied jobs; secrets beta

Nodes:
  node-a: general pool, alpha Pods and platform agents
  node-b: general pool, beta Pods
  node-c: sandbox pool, specialized runtime

Storage:
  PVC alpha/data -> PV pv-100
  PVC beta/data  -> PV pv-200
  CSI controller manages both
```

Team `beta` wants to run untrusted customer-uploaded code. Team `alpha` stores financial data. Propose boundaries stronger than merely creating two Kubernetes Namespaces.

### 37.2. Boundaries to Analyze

1. If a `beta` Pod escapes its container on a node shared with `alpha`, how is `alpha` impacted?
2. Moving `beta` to `node-c`—does that eliminate cross-namespace API RBAC paths?
3. If the CSI controller holds cluster-wide permissions, does node isolation prevent a compromised controller from accessing both `alpha` and `beta`?
4. What does namespaced `PVC` vs. cluster-scoped `PV` imply for the data lifecycle?
5. If a `Retain` PV is reassigned to another tenant without sanitization, what is the risk?
6. Does a tenant-editable `nodeSelector` guarantee the tenant cannot change pools?
7. When are a sandbox runtime, dedicated cluster, or dedicated cloud account needed?
8. If two clusters share external Secret Store IAM, does a dedicated cluster protect by itself?

### 37.3. Recommendation Matrix

| Level | Minimum Conditions | Remaining Risk |
|---|---|---|
| Namespace separation | RBAC, PSA Restricted, NetworkPolicy, quotas, Secret/storage controls | Shared node/kernel/API/CNI/CSI |
| Dedicated node pools | Admission-locked placement + taints, restricted node credentials | Shared control plane/controllers/cloud IAM |
| Sandboxed runtime | Per-Pod sandbox and supported RuntimeClass | Config/runtime versions and external API risks |
| Dedicated cluster | Independent API/etcd/node identities | Shared cloud credentials/registries/networks possible |
| Dedicated cloud account/infra | IAM/data-plane/operations separation | Supply-chain/vendor/human privileges remain |

### 37.4. Paper Storage Negative Tests

| Test | Expected |
|---|---|
| `beta` Pod directly claims PVC `alpha/data` | Cannot reference another Namespace via normal Pod PVC API |
| `beta` SA `get PVC alpha` without RBAC | DENY |
| `beta` Pod uses privileged `hostPath` to node PV data | DENY by admission; never run as live test |
| `ReadWriteOnce` PV mounted by multiple Pods on same node | Possible depending on driver; never treat access mode as per-tenant ACL |
| CSI snapshot user holds excess cloud permissions | Cross-tenant backup exposure risk |
| `Retain` PV reused without wipe | Data residue; remediation required |
| Tenant sets `nodeName` into `alpha` pool | Should DENY via admission/placement governance |
| Cluster admin reads PV metadata | Possible per RBAC; does not grant backend bytes if IAM is separate |

### 37.5. Deliverable

A **trust-boundary diagram** spanning tenant → Namespace/RBAC → Pod/CNI/PSA → node/runtime → CSI/PV → cluster controllers/cloud IAM, listing owners, exceptions, and tests for each boundary.

**Passing criteria:** demonstrate that Namespace/PVC/node pool each solve only one dimension, and identify when sandboxes or dedicated clusters are required for untrusted code.

## 38. Lab 8 — Tabletop Incident: Blast Radius from Container to Cluster

### 38.1. Timeline

```text
09:00 payments-api Pod D1 deployed in payments-prod, non-root.
09:05 Pod also has a metrics sidecar, shared network + emptyDir.
09:10 Application suffers RCE from an HTTP request.
09:15 Attacker-controlled process sends requests to sidecar localhost.
09:20 ServiceAccount token is auto-mounted and API calls appear.
09:25 SA has an unintended RoleBinding in finance namespace.
09:30 SOC finds a privileged DaemonSet agent on same worker node.
09:35 Operator reports unexplained RBAC events from another identity.
```

Everything is hypothetical. **Never execute exploits or access Secret contents or host sockets.**

### 38.2. Investigation Branches

```mermaid
flowchart TD
    RCE["Compromised app container"] --> POD["Shared Pod localhost/volume/SA identity"]
    POD --> NET["Possible data-plane calls"]
    POD --> RBAC["Kubernetes API permissions"]
    RCE --> HOST{"Evidence host privileges/kernel exploit?"}
    NET --> DATA["Assess actual backend data access"]
    RBAC --> API["Assess cross-namespace RoleBinding"]
    HOST -->|"No"| ONLY["Do not presume node compromise"]
    HOST -->|"Yes/suspected"| NODE["Node containment and forensic review"]
    NODE --> CLOUD["Check kubelet/controller/cloud IAM"]
    API --> SCOPE["Confirmed vs suspected vs unknown impact"]
    DATA --> SCOPE
    ONLY --> SCOPE
    CLOUD --> SCOPE
    SCOPE --> RECOVERY["Restrict, rebuild, verify, monitor"]
```

### 38.3. What Learners Must Verify

- PodSpec images, init/sidecars, shared volumes, and process namespace settings.
- ServiceAccount identity/token mount and effective RBAC grants.
- Namespace PSA labels and Pod Security compliance.
- NetworkPolicy source/target traffic and default-deny enforcement evidence.
- Node name/pool, co-resident Pods on the same node, and privileged platform agents (metadata only).
- API audit `user`/`verb`/`resource`/`namespace`; cloud IAM calls if any.
- CSI/PVC mounts and Secret references (without reading data).
- Image digest/SBOM/signature and runtime `securityContext`.
- Credential rotation/redeployment and evidence preservation plan.

### 38.4. Incident Decision Table

| Finding | Confirmed? | Scope / Action |
|---|---|---|
| App RCE exploited | Yes in scenario | Isolate app and patch/rebuild |
| Sidecar `localhost` reachable | Yes if logs confirm calls | Review sidecar API/auth, split Pods |
| SA RoleBinding in `finance` | Binding exists; API activity needs evidence | Restrict RBAC, investigate cross-namespace actions |
| Node co-hosts privileged agent | Co-location only | Not proof the agent or node is compromised |
| Kubelet credentials stolen | Unknown | Preserve/analyze node evidence if indicators appear |
| `cluster-admin` permissions abused | Unknown | Verify audit; never claim without evidence |
| Cloud bucket exfiltration | Unknown | Check workload/cloud IAM logs |
| Secret contents exposed | Unknown | Investigate Secret references/rotations per risk |

### 38.5. Recovery Plan

1. Record UTC timeline, scope, and authorized IR owner.
2. Preserve API, CNI, node, and workload logs before destructive steps when practical.
3. Restrict affected Pod/SA/network paths and remove unneeded cross-namespace grants via approved change.
4. Review sidecar/API `localhost` trust and shared volumes.
5. Assess co-resident Pods only if indicators imply node risk; escalate node isolation if needed.
6. Rebuild from a reviewed image and signed digest; patch the app and dependencies.
7. Enforce PSA Restricted, minimal SA, NetworkPolicy, and approved node pools.
8. Re-run positive functionality and negative cross-boundary tests.
9. Rotate credentials/keys with evidence-based scope.
10. Document residual risks, unknowns, notifications, and follow-up owners in the postmortem.

### 38.6. Sample Report

```text
Case ID and UTC timeline:
Source/target Pods and namespaces:
Container images/digests:
Pod UID, node and pool:
ServiceAccount/RBAC grants:
Shared localhost/volumes:
Actual application/API/network evidence:
Confirmed affected resources:
Possible but unverified escalations:
Containment / change approvals:
Token/key rotation decision:
Rebuild/PSA/NetworkPolicy/runtime tests:
Remaining gaps, owners and deadlines:
```

**Passing criteria:** tier container → Pod → Namespace → node → cluster → cloud without confusing API permissions with network connectivity or assuming node/cluster compromise without evidence.

## 39. Pre-Production Kubernetes Boundary Checklist

### 39.1. Container and Pod

- [ ] App image digests, SBOMs, CVEs, provenance, and signers verified for the release.
- [ ] Containers run non-root, non-`privileged`, with `capabilities.drop: ["ALL"]`.
- [ ] `allowPrivilegeEscalation: false` and `RuntimeDefault`/`Localhost` seccomp applied where appropriate.
- [ ] Effective AppArmor/SELinux state verified on supported nodes.
- [ ] Read-only rootfs, writable volumes, and process UID/GID reviewed.
- [ ] Zero unapproved runtime sockets, host credentials, or `hostPath` mounts.
- [ ] CPU/memory/PID controls match workload behavior.
- [ ] Inventoried all app, init, native sidecar, and ephemeral container images.
- [ ] Verified understanding that containers in one Pod share `localhost`/IP/ports and IPC.
- [ ] Never assumed rootfs/PID namespaces are shared across containers by default.
- [ ] Shared volumes reviewed from each container's perspective (`readOnly` vs. writable).
- [ ] Sidecars cannot access Secret mounts or SA tokens unnecessarily.
- [ ] `automountServiceAccountToken: false` set when the workload needs no Kubernetes API.
- [ ] `localhost` admin/metrics/debug endpoints protected from sibling abuse.
- [ ] All containers satisfy PSS/PSA requirements, not solely the main container.

### 39.2. Kubernetes Namespace and API RBAC

- [ ] Namespaces carry governed owner/tenant/environment metadata and clear lifecycles.
- [ ] Namespaced vs. cluster-scoped objects verified via API discovery.
- [ ] Roles/RoleBindings and ClusterRoles/ClusterRoleBindings reviewed separately.
- [ ] Zero unintended wildcard verbs/resources or cross-namespace grants.
- [ ] Dedicated ServiceAccounts hold minimal verbs/resources/`resourceNames`.
- [ ] `impersonate`/`bind`/`escalate` restricted.
- [ ] Create/edit rights on Pods/Deployments/Jobs treated as indirect Secret-mount paths.
- [ ] `get secrets: no` never treated as absolute proof of Secret confidentiality.
- [ ] `default` SA has zero cluster-wide grants.
- [ ] SA token audience, expiry, and external IAM mappings reviewed.
- [ ] Tenants barred from modifying PSA labels or NetworkPolicy trust labels.
- [ ] `audit`/`warn` never mistaken for `enforce`.
- [ ] RBAC API rights never mistaken for network traffic controls.

### 39.3. Network and Services

- [ ] CNI genuinely enforces NetworkPolicy, not merely storing YAML objects.
- [ ] Default-deny ingress/egress enforced in required trust zones.
- [ ] DNS/metrics/health traffic narrowly allowlisted per need.
- [ ] `namespaceSelector` and `podSelector` AND/OR structure matches intent.
- [ ] Union of all NetworkPolicy allow rules selecting a target Pod reviewed.
- [ ] Positive and negative tests executed from exact client Pods/namespaces.
- [ ] App auth and TLS/mTLS still enforced behind internal ClusterIP Services.
- [ ] `hostNetwork`, `NodePort`, Ingress, Gateway, and `port-forward` audited independently.
- [ ] Never assume “different namespace” blocks packets by default.
- [ ] Full DNS names never treated as authorization.

### 39.4. Node, Storage, and Cluster

- [ ] Node pool/RuntimeClass placement and taints/affinity protected against bypass at admission.
- [ ] Kernel, kubelet, runtime, CNI, and CSI patched and monitored for CVEs.
- [ ] No `hostPath`, `privileged`, or `hostNetwork`/`hostPID` outside approved system workloads.
- [ ] Sandboxes, dedicated node pools, or separate clusters used for untrusted code per threat model.
- [ ] PVCs, PVs, StorageClasses, CSI backend access, and reclaim/sanitization reviewed.
- [ ] `ReadWriteOnce` never misread as “strictly one Pod.”
- [ ] Snapshots, backups, storage keys, and encryption have tenant ownership.
- [ ] Secret encryption at rest/rotation and node-local exposure assessed.
- [ ] Cluster-scoped webhooks, CRDs, roles, and controllers have owners, bounded RBAC, and audits.
- [ ] External cloud IAM, registries, GitOps, and Secret Stores do not break isolation.

### 39.5. Verification and Incident Readiness

- [ ] Every boundary has positive **ALLOW** and negative **DENY** tests.
- [ ] Network DENY proven alongside a positive control, not solely by timeout.
- [ ] `kubectl auth can-i` verifies exact identities without borrowing unauthorized tokens.
- [ ] PSA enforcement/exemptions and live CNI enforcement verified.
- [ ] Zero privileged Pods, real Secret reads, or out-of-scope network scans run during testing.
- [ ] API audits record identity, verb, namespace, Pod UID, and UTC time without leaking tokens.
- [ ] Drift monitored across RBAC, PSA labels, policies, nodes, and operator identities.
- [ ] Incident runbooks distinguish container/Pod/namespace/node/cluster/cloud scopes.
- [ ] Exceptions and break-glass access have approvals, owners, TTLs, auditing, and rollbacks.
- [ ] Conclusions rely solely on evidence from where enforcement actually happens.

## 40. Boundary Misconceptions to Eliminate

| False Claim | Reality |
|---|---|
| “Linux namespace = Kubernetes Namespace.” | Linux namespaces isolate kernel resources; Kubernetes Namespaces scope API objects. |
| “A Namespace creates an isolated kernel.” | Pods still share the worker node's kernel. |
| “Different namespaces block networking automatically.” | NetworkPolicy/CNI/app auth control the data plane. |
| “One Namespace lives on one node.” | Pods from many namespaces can share a node. |
| “A Pod has only one container.” | App/init/sidecar/ephemeral containers can share one Pod. |
| “Containers in a Pod have separate `localhost`.” | They share the Pod network namespace. |
| “A sidecar cannot call the app's admin `localhost`.” | It can if a listener accepts connections. |
| “Containers in a Pod always share the PID namespace.” | Not by default; `shareProcessNamespace` enables sharing. |
| “Containers in a Pod share rootfs.” | Rootfs is separate, except for shared mounted volumes. |
| “App `readOnly` mount makes the volume immutable.” | A sibling writer can modify the underlying data. |
| “ServiceAccounts are always per-container.” | ServiceAccount identity is Pod-level; check token exposure. |
| “Disabling automount removes RBAC rights.” | It only stops automatic token mounting. |
| “An SA in namespace A cannot hold permissions in B.” | A RoleBinding in B can bind an SA from A. |
| “A RoleBinding to a ClusterRole is cluster-wide.” | The binding scopes namespaced rules strictly to its own namespace. |
| “A ClusterRoleBinding stays inside the SA's namespace.” | It can grant cluster-wide rights per its rules. |
| “RBAC blocks Pod-to-Pod HTTP.” | RBAC governs API requests, not a CNI firewall. |
| “`get secrets=no` proves Secrets are completely sealed.” | Pod creation/Secret mounts can provide indirect reading. |
| “Base64 in a Secret is encryption.” | Base64 is encoding; encryption at rest is still needed. |
| “A privileged Pod cannot see another node-mate's Secret.” | Node-local privileged compromise threatens co-resident Secrets. |
| “ClusterIP is app authentication.” | A virtual network endpoint does not replace auth. |
| “Omitting `containerPort` stops the app from listening.” | Processes bind ports directly; `containerPort` is metadata. |
| “No NetworkPolicy means default deny.” | Workloads are typically non-isolated in uncovered directions. |
| “Creating a NetworkPolicy automatically enforces it.” | The CNI plugin must implement it. |
| “NetworkPolicy has ordered deny rules.” | Standard rules accumulate allowed connections. |
| “`podSelector` and `namespaceSelector` as two list items mean AND.” | Two items mean OR; inside one item means AND. |
| “Denying ingress also denies egress.” | Each direction is evaluated independently. |
| “NetworkPolicy blocks `localhost` inside a Pod.” | Containers in one Pod share the network endpoint. |
| “NetworkPolicy blocks all `hostNetwork` traffic.” | Implementation-dependent; node traffic is special. |
| “`ReadWriteOnce` means one Pod only.” | Typically one node, not guaranteed per-Pod. |
| “Both PVCs and PVs are namespaced.” | PVCs are namespaced; PVs are cluster-scoped. |
| “Deleting a Namespace deletes PV backups.” | Reclaim/snapshot/backup lifecycles are separate. |
| “Separate node pools mean separate control planes.” | API/controllers/CNI/CSI can still be shared. |
| “Taints are an unbypassable boundary.” | Admission must lock down placement, labels, and tolerations. |
| “A sandbox runtime enforces API RBAC.” | Sandboxes shrink the kernel surface, not API identities. |
| “PSA Restricted means all data and networking are isolated.” | PSS checks PodSpec; NetworkPolicy/app auth/secrets are separate. |
| “PSA `warn` or `audit` denies Pods.” | Only `enforce` rejects at admission. |
| “PSA fixes running Pods when labels change.” | Admission inspects requests; audit running workloads separately. |
| “YAML with `securityContext` proves kernel enforcement.” | Node/runtime effective evidence is required. |
| “`kubectl -n team-a get nodes` lists only `team-a` nodes.” | Nodes are cluster-scoped. |
| “An operator in its own namespace only affects that namespace.” | Controller SAs/ClusterRoleBindings can span the cluster. |
| “A dedicated cluster suffices despite shared cloud IAM.” | Cloud accounts, GitOps, registries, and IAM can link trust. |
| “One failed `curl` proves NetworkPolicy deny.” | Positive controls and app/DNS/route checks are required. |
| “One `can-i` DENY proves no other path exists.” | Check Pod creation, tokens, cross-bindings, and other APIs. |
| “One Pod RCE automatically means `cluster-admin` compromise.” | Look for concrete node/API escalation evidence. |
| “RCE affects only one namespace because names differ.” | Node, shared services, and API rights can cross namespaces. |
| “Image signatures prove runtime isolation is sufficient.” | Signing and runtime/tenancy isolation are distinct. |
| “`ResourceQuota` eliminates all noisy neighbors.” | Quotas do not block all network/storage/node/API exhaustion. |
| “`hostPath` is simple like `emptyDir`.” | `hostPath` ties directly to host resources with high risk. |
| “You can debug with a privileged Pod without approval.” | Authorization and IR/change controls are mandatory. |

## 41. Review Questions and Guided Answers

1. **What is a Linux namespace?** A kernel mechanism isolating a specific resource view for processes.
2. **What is a Kubernetes Namespace?** A naming/API resource scope and policy grouping inside a cluster.
3. **Are those two concepts the same?** No.
4. **Can Pods in different Namespaces share a node?** Yes.
5. **Do containers in a Pod share a network namespace?** Typically yes in the Linux Pod model.
6. **Can a sidecar call an app on `localhost`?** Yes, if the app listens and permissions permit.
7. **Do two containers in a Pod share the same rootfs?** No, except for shared mounted volumes.
8. **Is the PID namespace shared between containers by default?** No, unless `shareProcessNamespace` or `hostPID` configures it.
9. **Does `shareProcessNamespace` guarantee `ptrace` on every process?** No; UIDs, caps, LSM, and kernel permissions still govern it.
10. **How does `hostPID` differ from `shareProcessNamespace`?** Host PIDs vs. Pod-shared PIDs.
11. **How can a sidecar alter files the app reads?** Via a shared writable volume and matching permissions.
12. **Does a read-only volume mount stop another writer container?** No.
13. **What scope does a ServiceAccount have?** Namespaced object; identity used by Pods.
14. **Can an SA in namespace A hold permissions in B?** Yes, via an appropriate binding.
15. **Does the `default` SA have `cluster-admin` by default?** No, usually very limited.
16. **What are the properties of projected tokens?** Typically short-lived/rotating bearer credentials requiring protection.
17. **What does `automountServiceAccountToken: false` do?** Stops auto-mounting the token without deleting RBAC permissions.
18. **How do RoleBinding and ClusterRoleBinding differ?** Namespace-scoped grant vs. cluster-wide grant scope.
19. **Does a RoleBinding referencing a ClusterRole become cluster-wide?** No.
20. **Is a Node a namespaced object?** No, cluster-scoped.
21. **How do PVC and PV scopes differ?** PVC is namespaced; PV is cluster-scoped.
22. **Do CRDs and custom resources always share the same scope?** CRDs are cluster-scoped; CR instances follow `spec.scope`.
23. **What does RBAC control?** API verbs/resources/subresources per identity and scope.
24. **Does RBAC block Pod-to-Pod TCP/HTTP?** Not directly.
25. **Does a Namespace deny cross-namespace networking automatically?** No.
26. **Without NetworkPolicies, are Pods isolated?** Usually not in that direction.
27. **What does NetworkPolicy need to take effect?** CNI/dataplane enforcement and accurate selectors.
28. **How do two policies selecting the same Pod combine?** Union of allowed connections.
29. **What do `namespaceSelector` and `podSelector` in one `from` item mean?** AND.
30. **What do two separate `from` items mean?** OR between allowed peers.
31. **Does NetworkPolicy provide TLS/mTLS by default?** No; app/mesh/L7 controls are needed.
32. **Does NetworkPolicy block containers in the same Pod via `localhost`?** No.
33. **Do `hostNetwork` Pods receive identical policy enforcement to Pod IPs?** Implementation-dependent.
34. **Does resolving another namespace's Service DNS require RBAC?** DNS queries/data-plane traffic are distinct from RBAC API authorization.
35. **Does ClusterIP ensure authn/authz?** No.
36. **With default-deny egress, can DNS fail?** Yes, unless the resolver is allowlisted.
37. **Does `get secrets=no` guarantee nobody can read Secrets?** No, if a user can create Pods mounting Secrets in that namespace or holds host privileges.
38. **Can `list secrets` expose values?** Yes, restrict tightly.
39. **Is a base64-encoded Secret encrypted?** No.
40. **When is encryption at rest needed?** To protect etcd/Secret storage per policy.
41. **Which host namespaces does Restricted PSA forbid?** `hostPID`, `hostIPC`, `hostNetwork`.
42. **Does Restricted PSA block `privileged` Pods?** Yes under standard policy.
43. **Does PSA isolate networking automatically?** No.
44. **How does `enforce` differ from `audit`/`warn`?** `enforce` rejects violations; the other two do not block.
45. **Can Namespace labels be abused by tenants?** Yes, if tenants can modify security-sensitive labels.
46. **Do quotas prevent all noisy neighbors?** No.
47. **Does a dedicated node pool create a dedicated API server?** No.
48. **Can a container escape affect Pods from other namespaces on the same node?** Yes, per host permissions/exploit.
49. **Does kubelet/node compromise automatically equal `cluster-admin`?** Not by default; depends on node credentials/permissions.
50. **What risk does `hostPath` pose?** Exposing the node host filesystem into a Pod.
51. **Does `ReadWriteOnce` mean one Pod?** No; typically one node—check CSI behavior.
52. **What is `ReadWriteOncePod` for?** Restricting a mount to a single Pod in supported setups.
53. **What does PV reclaim policy affect?** Cleanup/data retention and reuse risk.
54. **What scope do webhook configurations have?** Cluster-scoped, impacting admission broadly.
55. **Is an operator in its own namespace automatically restricted to that namespace?** No; check its SA RBAC and IAM.
56. **What does untrusted customer code need beyond a Namespace?** Sandboxes/node isolation or dedicated clusters per risk.
57. **What can separate clusters still share?** Cloud IAM/registries/GitOps/VPC/Secret stores.
58. **Does `kubectl auth can-i --as` for another identity require permission?** Yes, impersonation permission.
59. **Does one failing negative TCP test prove policy works?** No, a positive control and real CNI evidence are needed.
60. **Core principle?** Container, Pod, Namespace, and cluster have **different** trust boundaries; prove each boundary with its own controls and effective evidence.

## 42. References and Wrap-Up

Use the following resources to verify against your **actual Kubernetes version and OS**. PSS, NetworkPolicy, CSI, RuntimeClass, and Pod lifecycle behavior vary across versions and plugins; never copy lab YAML to production without checking admission, RBAC, and threat models.

### 42.1. Kubernetes Namespaces, Pods, and Multi-Tenancy

- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — namespaced vs. cluster-scoped resources and limits of logical scoping.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pods as scheduling units, shared network/volumes, and container collaboration.
- [Kubernetes — Pod Overview and networking](https://kubernetes.io/docs/concepts/services-networking/) — per-Pod network namespaces/IPs and cross-node connectivity.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — control/data-plane isolation, namespace-per-tenant, node isolation, sandboxes, and virtual control planes.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — selecting runtime classes for appropriate workload isolation.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — selectors/affinity/taints and self-placement risks without admission.

### 42.2. API Security, Identity, and Admission

- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, RoleBindings, and ClusterRoleBindings.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege and high-risk permission patterns.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload SA identities, token projections, and cross-namespace RoleBindings.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted and supported fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — namespace labels `enforce`, `warn`, `audit`, and exemptions.
- [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — Pod/node/API/secret protection checklist.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission lifecycle.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook scope and failure policy.

### 42.3. Network, Secrets, and Resources

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress, selectors, CNI behavior, and `hostNetwork` limits.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP/NodePort/LoadBalancer cross-namespace data-plane assumptions.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS scoping/discovery.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret distribution/mounting and node considerations.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — indirect Pod-creation access and encryption at rest.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace quotas.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — requests/limits/defaults.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC scopes, access modes, and reclaim policies.
- [Kubernetes — StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioner/reclaim policies.

### 42.4. Additional Container Security

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, caps, seccomp, AppArmor/SELinux.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Linux namespaces/capabilities/seccomp/LSM fields at container runtime.
- [Linux namespaces overview](https://man7.org/linux/man-pages/man7/namespaces.7.html) — kernel namespaces, distinct from Kubernetes Namespaces.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — application container security, host and orchestrator risks.
- [Sigstore Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/) — image artifact integrity/signer, does not define Kubernetes runtime boundaries.

### 42.5. Synthesis Diagram: From Small Incident to Large Blast Radius

```mermaid
flowchart TD
    RCE["Compromised process in container"] --> POD["Pod: shared localhost, IPC, volumes, SA identity"]
    POD --> NS["Namespace: RBAC, PSA, Secret and quota scope"]
    POD --> NET["Data-plane: CNI NetworkPolicy + application auth"]
    RCE --> NODE{"Host privileges or kernel escape?"}
    NODE -->|"Possible with evidence"| HOST["Node: kubelet, kernel, co-resident Pods"]
    NODE -->|"No confirmed path"| CONFINED["Keep observed scope limited"]
    NS --> API["API server and cluster-scoped controllers"]
    HOST --> API
    NET --> DATA["Other Pods/Services/tenants if allowed"]
    API --> CLUSTER["Cluster: control plane, CNI/CSI, shared identities"]
    CLUSTER --> CLOUD["Cloud IAM, storage, registries, other clusters"]
    CONFINED --> VERIFY["Verify actual enforced controls"]
    DATA --> VERIFY
    CLOUD --> VERIFY
    VERIFY --> REM["Least privilege + audit + incident response"]
```

Arrows indicate **possible paths**, not an assertion that one container RCE automatically compromises the node or cluster. Every arrow must be verified against permissions, network paths, and concrete evidence.

### 42.6. Six Closing Principles

**One — Match the right boundary type.** Linux namespaces/cgroups/LSMs/seccomp govern host-kernel isolation; Kubernetes Namespaces govern names, API resources, and scoped policies. Never use the word “namespace” as standalone proof of safety.

**Two — A Pod is a collaboration zone, not a wall between every container.** Sibling containers share `localhost`/Pod IP, IPC, and co-mounted volumes; an untrusted sidecar increases blast radius. Each container keeps its own rootfs and PID view per config, so never assume everything is always shared either.

**Three — API permissions and network access are independent.** RBAC governs `get/create/patch` on Kubernetes resources. NetworkPolicy/CNI governs Pod networking, and application authentication validates request content. Differently named Namespaces do not deny HTTP requests automatically.

**Four — A Namespace is not hard multi-tenancy.** One node can run Pods from many namespaces. `privileged`/`hostPath`/kernel flaws, shared CNI/CSI/operators, node IAM, and cloud identities can open paths to other tenants. For untrusted code, use sandboxes/node isolation or dedicated clusters per risk.

**Five — Guardrails are trustworthy only when protected subjects cannot alter them.** Restricted PSA, NetworkPolicies, quotas, Namespace labels, and admission policies must have owners and change control. A tenant able to edit ClusterRoleBindings or downgrade `enforce` can bypass much of defense in depth.

**Six — Measure enforcement, not just YAML.** Verify source/target, RBAC identity, live CNI behavior, node/runtime, PV/CSI, and API audits. Run positive and negative tests and document unverified assumptions. When incidents happen, separate container/Pod/namespace/node/cluster/cloud scopes using evidence.

### 42.7. Final Conclusion

**The boundaries across container, Pod, Namespace, and cluster are not four stacked walls, but four distinct scopes of management, sharing, and trust.** A container may be tightly constrained on syscalls yet carry an SA with overly broad RBAC; a Pod may bind only `localhost` yet be reachable by a sidecar; two Namespaces may have distinct names/Secrets yet share a node/kernel and network; a cluster may split tenants onto separate nodes yet share webhooks and cloud IAM.

The right way to build security in **DEVSECOPS_CONTAINER_SECURITY** is: **threat model → identify principals/assets and boundaries → select matching controls (kernel, Pod, RBAC, PSA, CNI, storage, node, cloud) → protect control modification rights → verify empirically with ALLOW/DENY tests → monitor drift → respond according to proven blast radius**.

**One lasting takeaway:** *A Kubernetes Namespace is an administrative scope, not an absolute security boundary; only a combination of controls enforced and verified at the right places creates a meaningful trust boundary.*
