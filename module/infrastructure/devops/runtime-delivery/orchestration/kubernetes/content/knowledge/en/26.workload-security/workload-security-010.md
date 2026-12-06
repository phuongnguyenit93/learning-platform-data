# Evaluating Container, Node, and Cluster Isolation Boundaries for Untrusted Code

A Kubernetes platform offers a service that **executes user-uploaded code**, runs automated tests, analyzes notebooks, builds pull requests from the Internet, or runs partner plugins. Each execution runs inside its own Pod with CPU/memory limits and a non-root UID. Engineering asks: **"If that code tries deliberately to break isolation, are other Pods' data, the node, and the whole cluster safe?"**

The answer cannot be boiled down to "containers are already isolated" or "setting `runAsNonRoot: true` is enough." Standard Linux containers **share the host kernel**, a Pod can share network namespaces and volumes across multiple containers, nodes host kubelet/runtimes/CNI/CSI alongside infrastructure credentials, and the Kubernetes API has separate authn/authz rules. CPU/RAM limits govern **resource consumption**, yet **do not create a strong security boundary between mutually untrusted parties**.

This topic belongs to the **Workload Security** chapter of `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The module focuses on understanding Kubernetes orchestration across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting based on **desired state** and **safe operations**. This lesson focuses on **how to evaluate isolation boundaries when running untrusted code**—not exploiting containers or executing dangerous payloads.

**After this lesson, you will be able to:**

1. Distinguish **container, Pod, node, cluster, and cloud account** as distinct technical scopes and trust boundaries.
2. Explain roles and limits of Linux namespaces, cgroups, seccomp, capabilities, AppArmor/SELinux, UID/GID, and user namespaces.
3. Recognize risks of `privileged`, `allowPrivilegeEscalation`, `hostPID`, `hostNetwork`, `hostIPC`, `hostPath`, device mounts, host sockets, and `mountPropagation`.
4. Understand why **a Pod is a shared unit** and a sidecar inside the same Pod is not a strong tenant isolation boundary.
5. Assess blast radius when untrusted code reaches kubelet, the container runtime, CNI/CSI agents, node metadata/credentials, or Kubernetes API resources.
6. Combine Pod Security Admission, `SecurityContext`, `ServiceAccount`/RBAC, `NetworkPolicy`, quotas, and admission/supply-chain policies for **defense in depth**.
7. Distinguish standard runtimes from sandboxed runtimes such as gVisor, Kata Containers, or platform VM isolation; understand trade-offs and support requirements.
8. Choose **dedicated nodes, dedicated clusters, or separate cloud accounts/projects** when untrusted risk exceeds standard container guarantees.
9. Write test workload configs with `runAsNonRoot`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, `seccompProfile: RuntimeDefault`, and a read-only root filesystem.
10. Run a lab **without adversarial code**, inspecting only `SecurityContext` and Pod Security Admission inside an isolated namespace.
11. Design review checklists, monitoring, incident response, and post-task sandbox worker teardown workflows.

> **Core principle:** standard containers package and isolate processes/resources; **they do not equal virtual machines or absolute boundaries against an attacker controlling code**. For deliberately malicious code, security begins with threat modeling, credential and network bounds, and runtime/node/cluster isolation—then YAML hardening.

## 1. What Can "Untrusted Code" Control?

Not every workload carries identical risk. An internal code-reviewed app differs from arbitrary customer-submitted code, and an unverified public hub image differs from an internal signed, scanned, digest-pinned image.

| Input Level | Who/What Controls It | Example | Isolation Direction |
| --- | --- | --- | --- |
| **Trusted, reviewed** | Internal team, protected release pipeline | API built from reviewed source | Standard hardening, least privilege, monitoring |
| **Third-party dependency** | Vendor / open-source supply chain | Helper image / agent / plugin | Verify provenance, scan, pin digest, minimal rights |
| **Partially trusted** | Contributor PR, contracted tenant code | External PR CI tests | Isolated runner, zero prod credentials, egress/quotas |
| **Hostile/unknown** | Any user can submit arbitrary code | Code runner service, online judge, public notebook | Strong sandbox, narrow node/cluster blast radius, possibly VMs/dedicated cluster |
| **Compromised workload** | Attacker exploited the app | RCE inside an API Pod | Assume process compromise; contain creds and lateral movement |

### 1.1. Never Ask Only "Does the Container Run as Root?"

A complete threat model answers:

- **Attacker controls:** source code? image? command/args? env vars? file writes? pipeline YAML? `Pod` manifest?
- **Attacker does not control:** Kubernetes admission? scheduling? node image? CSI/CNI setup? IAM permissions? Are those assumptions actually enforced?
- **Protected assets:** Secrets, DB credentials, customer code/data, node host filesystem, kubelet creds, Kubernetes API, cloud IAM account, network segments.
- **Trust boundaries:** container→other Pod, Pod→node, node→API server, cluster→cloud, tenant A→tenant B.
- **Unacceptable impacts:** CPU abuse, crypto-mining, data exfiltration, DoS, privilege escalation, supply-chain compromise, persistent foothold.
- **Lifetime/observability:** seconds or hours? How soon do tokens expire? Where do logs/metrics/audits go? Can execution be killed immediately?

Risk shifts with **privileges and reachability**. A container lacking Kubernetes tokens yet able to reach internal databases still poses high harm. Conversely, a network-denied container mounted with a host runtime socket faces extreme host-takeover risk.

### 1.2. Multi-Layer Boundary Model

~~~mermaid
flowchart TB
    U["Untrusted code inside container"] --> CP["Container process / Linux isolation"]
    CP --> POD["Pod: network namespace, volumes, identity"]
    POD --> NODE["Node: kernel, kubelet, CRI, CNI/CSI, filesystem"]
    NODE --> CLUSTER["Cluster: API server, RBAC, control plane, workloads"]
    CLUSTER --> CLOUD["Cloud/account: IAM, disks, metadata, external services"]
    NET["Egress / DNS / network paths"] -.-> POD
    CREDS["SA tokens / secrets / workload IAM"] -.-> POD
    POLICY["Admission / PSA / image policy / RuntimeClass"] -.-> POD
~~~

Each arrow represents **a risk-assessment question**, not proof an attacker automatically crosses every boundary. Guardrails reduce likelihood and blast radius at each boundary, though no single YAML field guarantees absolute isolation.

## 2. Linux Containers: What Do Namespaces and Cgroups Protect?

Kubernetes typically runs containers via a CRI-compatible runtime (such as containerd or CRI-O) using Linux kernel primitives. Those primitives are essential yet carry **hard security limits**.

### 2.1. Linux Namespaces

| Namespace | Isolation Purpose | Note for Untrusted Code |
| --- | --- | --- |
| **PID** | Process visibility/IDs | `hostPID` or shared process namespace expands visibility |
| **Mount** | Mount tree and filesystem view | `hostPath`, host mounts, or mount propagation can pierce boundary |
| **Network** | Interfaces, routes, ports, stack | Containers in one Pod normally **share** a network namespace |
| **IPC** | Shared memory, queues, semaphores | `hostIPC` or shared IPC increases attack surface |
| **UTS** | Hostname/domain name | Not a data or credential isolation boundary |
| **User** | UID/GID remapping inside user namespace | Can cut host-root blast radius if configured/supported properly |
| **Cgroup namespace** | View of cgroup hierarchy | Does not enforce CPU/memory quotas or prevent escapes itself |

Namespaces restrict visibility/control over certain kernel resources without **creating a separate kernel**. Containerized code still issues syscalls directly against the **node's host kernel** (unless running inside a sandboxed runtime adding syscall interception or a guest kernel).

### 2.2. Cgroups and ResourceQuota Govern Availability, Not Authorization

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

**Requests** guide scheduling/capacity planning; **limits** throttle CPU and trigger OOM kills when memory is exceeded. They curb unchecked resource consumption, yet:

- They do not stop network connections if network paths exist.
- They do not restrict reading mounted Secrets or `hostPath`.
- They do not automatically cap **every kernel/host resource**, such as certain disk I/O bursts, ephemeral storage without limits, network bandwidth, or inode/PID exhaustion without extra controls.
- They do not stop multi-Pod DoS, connection floods, or shared-dependency saturation.
- They do not create VM-grade kernel boundaries.

Untrusted workloads also need **namespace `ResourceQuota`**, `LimitRange`, Pod caps, `ephemeral-storage` quotas, max run durations, concurrency caps, cancellation, and platform quotas.

### 2.3. Container "Root" Is Not Host Root by Default, Yet Remains Dangerous

UID `0` inside default container namespaces/capabilities does not grant full host privileges; however, **in-container root** increases impact during secret mounts, kernel bugs, host namespaces, extra capabilities, or misconfigs. `runAsNonRoot` removes one layer of risk without **making container escapes impossible**.

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

If an image/app requires root to bind port `80` or write to the root filesystem, fix the image/app (bind an unprivileged port, fix directory ownership) instead of reaching for `privileged: true`. UID `10001` is **an example**—align with your image's file ownership and entrypoint.

### 2.4. Linux Capabilities: "Non-Root" Can Still Hold Kernel Privileges

Linux capabilities split traditional root powers into finer slices such as networking or system administration. Container runtimes grant a default set unless dropped; non-root processes can also acquire capabilities via config/file caps if allowed.

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

`drop: ["ALL"]` strips default capabilities; real apps occasionally need **one tightly reviewed capability**, never broad `SYS_ADMIN` or `NET_ADMIN`. `allowPrivilegeEscalation: false` blocks gaining extra privileges via `exec`/setuid/file caps under Linux semantics, yet never replaces a sandbox runtime.

Settings like `privileged: true` alter how `allowPrivilegeEscalation` behaves. Always evaluate the **final post-mutation/post-admission `PodSpec`**, not an isolated YAML snippet.

### 2.5. Seccomp, AppArmor, and SELinux

Three distinct defense layers:

- **seccomp** filters allowed syscalls per profile. `RuntimeDefault` selects the runtime's default profile—useful, yet not a block against every kernel flaw.
- **AppArmor** enforces profile-based Mandatory Access Control (MAC) over files/network/capabilities depending on kernel/node support.
- **SELinux** enforces label-based MAC policies over process/file/resource interactions when enabled.

Seccomp example:

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

Using a `Localhost` seccomp/AppArmor profile requires safely pre-installing that profile on nodes. Strict profiles can break legitimate apps; unsupported or un-enforced profiles give zero protection. Never treat an annotation or YAML field alone as proof the runtime enforced it.

### 2.6. Read-Only Root Filesystems Do Not Make All Volumes Read-Only

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

This blocks writes to the container's **root filesystem**. It **does not automatically** make mounted PVCs, Secrets, or `emptyDir`s read-only, nor prevent writing to external storage or network endpoints. When apps need temp scratch space, mount a size-bounded `emptyDir` strictly where needed:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 16Mi
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: scratch
        mountPath: /tmp
~~~

`emptyDir` still consumes node disk/memory depending on `medium` and affects node capacity; `sizeLimit` enforcement depends on backend, quotas, and ephemeral storage accounting. Never store durable customer data or long-lived secrets in scratch mounts.

## 3. Pods: Same Pod Does Not Mean Two Independent Tenants

**A Pod is a shared deployment boundary.** Co-located containers in a Pod are built to cooperate—not to host mutually adversarial code expecting VM-style isolation.

### 3.1. Shared Network Namespace

Containers in the same Pod typically share **Pod IP, interfaces, and port space**. One container can hit another container's listening port over `localhost` if permitted by the stack.

~~~text
Pod IP: 10.x.y.z
  Container A: HTTP app :8080
  Container B: sidecar :15001

Container B → http://127.0.0.1:8080
~~~

Standard Kubernetes `NetworkPolicy` operates on **Pod endpoints**, not intra-Pod `localhost` traffic. Running untrusted code in a sidecar alongside a container holding sensitive secrets breaks the trust boundary.

### 3.2. Shared Volumes by Design

A Pod can mount the same `emptyDir`/PVC into multiple containers. If untrusted code gets read-write access to a volume holding sidecar credentials/artifacts, filesystem permissions determine what it reads or tampers with.

~~~yaml
volumes:
  - name: shared-data
    emptyDir: {}
containers:
  - name: app
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: shared-data
        mountPath: /work
  - name: helper
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumeMounts:
      - name: shared-data
        mountPath: /work
~~~

This snippet illustrates sharing only—**never run untrusted code this way**. When a trust boundary separates app and helper, use separate Pods communicating over authenticated, authorized APIs rather than two container names in one Pod.

### 3.3. Process Namespace Sharing and Debug Containers

By default containers isolate PIDs per runtime config; `shareProcessNamespace: true` merges the Pod PID namespace. Useful for debugging, yet it can expose `/proc`, environment/command-line args, and cross-process signals depending on permissions.

~~~yaml
spec:
  shareProcessNamespace: true  # Only for explicit debug needs; never default for untrusted workloads.
~~~

Ephemeral debug containers also interact with live processes and potentially access sensitive state depending on security contexts. Hence **`pods/ephemeralcontainers` and `pods/exec` are sensitive RBAC rights**—never grant them to users submitting untrusted code.

### 3.4. Init Containers and Sidecars Share the Risk Surface

An init container often prepares volumes/data consumed by the main container; a compromised untrusted init script/image acts **before the main app even starts**. Service-mesh or telemetry sidecars add network reachability or tokens that expand the surface.

Review **all** `containers[]`, `initContainers[]`, and injected sidecars post-admission. Hardening only the main app container while overlooking a privileged/rooted sidecar leaves the Pod exposed.

## 4. From Pod to Node: Settings That Shrink or Erase Boundaries

A node runs **kubelet, container runtime, network/storage plugins, the kernel, and Pods from multiple workloads**. When untrusted code shares that node kernel, inspect both **in-container rights** and **host component reachability**.

### 4.1. Privileged Containers

~~~yaml
# ANTI-PATTERN for identification — NEVER APPLY for untrusted code.
securityContext:
  privileged: true
~~~

Privileged containers gain broad kernel/device access beyond default container bounds; depending on runtime/OS, this can disable or severely weaken confinement. It is an **extreme risk threshold** when executing user-controlled code.

Never set `privileged: true` because an app cannot bind a port, lacks file permissions, cannot mount a filesystem, or fails with `"operation not permitted"`. Diagnose the exact operation and switch images, add a narrow valid mount/capability, or use a platform-managed service.

Infrastructure DaemonSets (CNI/CSI/monitoring/node agents) occasionally need host privileges. **"System agent" trust must come from supply-chain controls and platform ownership**, never self-assigned `system` labels on arbitrary workloads.

### 4.2. Host Namespaces

~~~yaml
# HIGH-RISK FLAGS — keep off in untrusted labs and production.
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

| Field | Boundary Crossed | Consequences to Assess |
| --- | --- | --- |
| `hostNetwork: true` | Pod joins node network namespace | Sees/interacts with host networking per capabilities; `NetworkPolicy` differs |
| `hostPID: true` | Pod joins host PID namespace | Observes host processes and interacts per Linux permissions |
| `hostIPC: true` | Pod joins host IPC namespace | Reads/interacts with host IPC objects per permissions |
| `hostUsers: false` (if supported) | Pod remaps UID/GID via user namespace | Reduces container UID 0 mapping to host root, yet never replaces sandbox/kernel isolation |

Host namespace flags are generally blocked by Pod Security Standards. **Using a non-root UID does not neutralize risks of `hostNetwork`/`hostPID`/`hostIPC`** when interacting with local host services.

### 4.3. `hostPath` and Host Volumes

`hostPath` mounts paths from the **node filesystem** into a Pod. If the path holds kubelet configs, runtime sockets, credentials, logs, or other tenants' data, the Pod reaches outside application bounds.

~~~yaml
# IDENTIFICATION ANTI-PATTERN — never apply this manifest.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Mounting host `/` into an untrusted container is a critical exposure—even more so with write permissions or capabilities. Even `readOnly: true` **is insufficient** if host directories hold secrets or sensitive mounts.

Pay special attention to **runtime control sockets** such as Docker sockets (where Docker is used), containerd/CRI-O sockets, or kubelet endpoints. Access to a runtime socket can equal full host/container control depending on socket permissions. **Never mount runtime sockets into untrusted code Pods**, not even "just for image builds."

When CI builds OCI images, use **remote builders, verified rootless builders, ephemeral sandboxes, or isolated dedicated runners**—never production node runtime sockets.

### 4.4. Device Mounts and `mountPropagation`

Passing host devices, GPUs, FUSE devices, or broad mount propagation opens unexpected sharing paths. Devices depend on node drivers/plugins; GPUs carry separate sharing/isolation properties where setting a GPU resource limit doesn't isolate the driver/kernel.

`mountPropagation: Bidirectional` propagates mounts between host and container and requires elevated rights—**never enable it for untrusted code**. Privileged CSI plugins/DaemonSets must be run solely by platform owners per driver architecture, never injected as user Pod sidecars.

### 4.5. The Kernel Is a Shared Failure Domain

Normally, **every container on the same Linux node shares the same kernel**. `RuntimeDefault` seccomp and dropped capabilities shrink attack surface, yet a kernel or runtime exploit can break container bounds onto the node. No YAML setting guarantees "zero kernel escape."

Therefore **node OS/kernel/runtime patching**, image provenance, planned reboots/rollouts, runtime telemetry, and **node blast-radius limits** matter just as much as Pod `securityContext`.

### 4.6. What Does a Node Compromise Expose?

When an attacker gains high privilege on a node, they may gain opportunities to reach:

- Processes, memory, files, and volumes of co-located Pods on that node (depending on isolation/storage/attack vector).
- Kubelet credentials or node API access; `Node` authorizer and `NodeRestriction` limit node API identities yet cannot enforce host-level process boundaries.
- Active `ServiceAccount` tokens and Secrets used by Pods scheduled onto that node, depending on runtime storage protections.
- Container runtimes, plugin sockets, local logs, and host network traffic.
- Cloud instance identities, instance metadata service (IMDS), or node-attached cloud IAM creds if reachable.

**A node breach doesn't automatically equal full cluster breach in every architecture**, nor does `NodeRestriction` contain a host-root attacker by itself. Assess RBAC, workload credential scopes, privileged daemons, control-plane paths, and cloud IAM blast radius.

## 5. Node ↔ Cluster Boundary: Kubernetes API, RBAC, and Identity

### 5.1. ServiceAccount Tokens Inside Containers

A Pod with an auto-mounted `ServiceAccount` token can call the Kubernetes API using that `ServiceAccount`'s permissions. Untrusted code running in a container **must be assumed capable of reading any file or token accessible to its process**.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-example
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

`automountServiceAccountToken: false` prevents **automatic** API credential injection when unused. It is **not a hard sandbox**: users permitted to create Pods can still request explicit token projection unless blocked by admission. When Pods genuinely need the API, issue short-lived audience-scoped projected tokens under **least-privilege RBAC**.

### 5.2. Never Attach Privileged ServiceAccounts to User-Code Pods

**Dangerous anti-pattern:** a platform controller spawns user-code Pods using `serviceAccountName: platform-operator` with rights to manage workloads, read Secrets, or edit cluster RBAC. Once tenant code reads that token, blast radius escapes the Pod immediately.

Proper design:

1. **Platform controllers** keep their own narrow identity solely for managing sandbox lifecycles.
2. **Sandbox Pods** use a dedicated `ServiceAccount` with **zero unnecessary RBAC grants** and token automount disabled whenever possible.
3. Admission blocks untrusted Pods from picking arbitrary `ServiceAccount`s—especially controller `ServiceAccount`s.
4. Tenants cannot edit `ClusterRoleBinding`s, admission policies, or platform `RuntimeClass`es.
5. Controller tokens never enter user-code containers via mounts, environment variables, or shared volumes.

Core Kubernetes RBAC **does not natively check "permission to use ServiceAccount X" upon Pod creation**. A tenant allowed to spawn Pods and select a powerful `ServiceAccount` inside the same namespace has an indirect escalation path. Enforce namespace isolation and admission checks alongside RBAC.

### 5.3. Secrets and CSI Storage

A Pod reads Secret data via mounted volumes/env vars without needing direct `get secrets` RBAC. **Never treat Secret mounts as hidden from code running inside the same Pod.** Keep production credentials and signing keys out of untrusted-code Pods.

Misconfigured PVC/CSI lifecycles, claim bindings, or multi-writer setups can leak prior tenants' data across volumes; `securityContext` cannot fix volume sharing flaws. Isolate PVCs, file ownership, retention, encryption, access modes, and cleanup/wiping by design.

### 5.4. RBAC Governs Kubernetes APIs, Not All Cloud IAM

A Pod with zero Kubernetes RBAC can still call cloud APIs via workload identity federation, instance IAM roles, or metadata endpoints. Conversely, a `RoleBinding` for `get pods` grants no cloud object storage access.

~~~text
Pod → Kubernetes API          : Kubernetes authentication + RBAC
Pod → Object store / Cloud IAM: Cloud workload identity / IAM policy
Pod → Internal HTTP API       : App identity, NetworkPolicy, mTLS/authz
Pod → Mounted Secret in Pod   : File permissions, mount/volume controls
Pod → Node runtime socket     : Host/runtime access controls
~~~

Assess every path independently. **Never declare "zero RBAC" proves a Pod holds no credentials or exfiltration avenues.**

### 5.5. Kubelet, CNI/CSI, and Node Agents

Kubelet and privileged DaemonSets perform node-level orchestration, sometimes holding cluster-scoped controller rights. When untrusted code runs nearby:

- Never expose agent sockets or host files to untrusted Pods.
- Never share Pods or volumes with trusted controllers.
- Block host namespaces, `hostPath`, privileged mode, and workload patching via admission.
- Patch nodes, CNI/CSI drivers, and audit DaemonSet permissions regularly.
- Ensure node labels/taints are platform-controlled so tenants cannot forge security labels to influence placement.

## 6. Network Boundary: Restricting Egress and Lateral Movement

Containers never need a kernel exploit if networking lets them reach internal databases, internal APIs, cloud metadata endpoints, DNS, or sibling tenants.

### 6.1. What NetworkPolicy Does and Does Not Do

Standard `NetworkPolicy` provides **L3/L4 Pod traffic filtering** via Pod/namespace selectors, IP blocks, and ports—assuming the **deployed CNI actually enforces `NetworkPolicy`**.

`NetworkPolicy` **does not**:

- Encrypt traffic or enable mTLS.
- Authenticate HTTP users, JWTs, or app callers.
- Protect the node filesystem or runtime sockets.
- Isolate `localhost` traffic between containers in the same Pod for multi-tenant isolation.
- Provide native L7 FQDN/HTTP path filtering in the standard API.
- Apply identically across `hostNetwork`/node traffic, DNAT/SNAT, and NodeLocal DNS across every CNI.
- Stop data exfiltration over an allowed proxy or attacker-controlled egress endpoint.

### 6.2. Default Deny Must Cover Both Ingress and Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-pod-ingress-egress
  namespace: sandbox-net-lab
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
~~~

Illustrative policy example only; **never apply to live or shared namespaces** without planning, as it cuts DNS, API access, metrics, HTTP calls, and dependencies. Only effective when the CNI enforces policies. Furthermore, **allow `NetworkPolicy` rules are additive**, so adding a deny-all policy never overrides an existing allow policy.

`NetworkPolicy` isolates **network endpoints**, not kernel syscalls, `hostPath`, or mounted `ServiceAccount` tokens.

### 6.3. DNS, NAT, and Metadata Endpoints

Egress isolation must evaluate:

- Cluster DNS resolvers (`kube-dns`/CoreDNS or NodeLocal DNSCache), including UDP/TCP port `53` paths as configured.
- API server Service VIP vs. backend endpoints; NAT changes where CNIs enforce policies.
- Cloud metadata IPs, node-local agents, private routes, IPv4/IPv6 dual-stack, and internet egress gateways.
- Shared proxies, NAT gateways, DNS-over-HTTPS bypasses, and egress allowlists.
- `hostNetwork` Pods/host services or CNI-specific rules.

Never assume "default-deny egress" blocks cloud metadata on every cloud/CNI setup. **Verify using safe probes, flow telemetry, and provider docs** in test envs—never fetch live instance metadata credentials to prove access.

### 6.4. NetworkPolicy Alone Is Insufficient for Adversarial Multi-Tenancy

When attackers control code opening arbitrary sockets, pair **enforced** egress policies with private network segmentation, scoped identities, governed DNS/HTTP proxies, and exfiltration monitoring. Depending on risk, **dedicated nodes or separate clusters/network accounts** are required for real tenant isolation.

## 7. Pod Security Standards and Pod Security Admission

Kubernetes defines **Pod Security Standards (PSS)** with three profiles:

| Profile | Goal | Where Used | Limitation |
| --- | --- | --- | --- |
| **Privileged** | Nearly unrestricted Pod security fields | Infrastructure namespaces needing controlled host rights | Unsafe as default for untrusted workloads |
| **Baseline** | Blocks common/known privilege escalations | Mainstream workloads transitioning gradually | Misses stricter `Restricted` hardening |
| **Restricted** | Enforces strong Pod hardening best practices | App workloads and compatible untrusted sandboxes | Never replaces VM bounds, NetworkPolicy, RBAC, supply chain, or patching |

### 7.1. PSA Is Admission Control, Not a Sandbox Runtime

**Pod Security Admission (PSA)** checks Pod security fields upon Pod/template API submission against configured policies. PSA does not patch kernels, scan code/images, encrypt storage, build NetworkPolicies, configure IAM, or inspect all `ServiceAccount`/Secret relationships.

Example PSA namespace labels:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

**NEVER apply these labels to an existing workload namespace** without compatibility testing. `enforce` rejects non-compliant new Pods, `warn` returns API warnings, and `audit` annotates audit events. None of them **auto-remediate running Pods** or evict previously created Pods.

In production, consider **pinning version labels** (`pod-security.kubernetes.io/enforce-version`, `audit-version`, `warn-version`) to a tested Kubernetes version to prevent surprise shifts during upgrades, then review intentionally when bumping versions. Never invent fake version labels without checking the live cluster version.

### 7.2. What Does Restricted Require?

Common checks evaluated on Linux workloads by version include:

- No privileged containers.
- No `hostPID`/`hostIPC`/`hostNetwork` per Restricted/Baseline rules.
- No `hostPath` volumes or disallowed volume types.
- `allowPrivilegeEscalation: false` required for Linux containers where applicable.
- Non-root execution via `runAsNonRoot: true` or compliant settings; `runAsUser: 0` disallowed.
- `capabilities.drop: ["ALL"]` (only narrow add-backs permitted when supported by policy).
- Valid `seccompProfile`, forbidding `Unconfined` on Linux.
- Restricted AppArmor/SELinux options, `procMount`, and similar fields per profile/version.

**Specifics vary by Kubernetes/PSS version and `spec.os`.** Linux-only fields evaluate differently for Windows containers, so check version compatibility. Never copy-paste a Linux `securityContext` assuming it protects Windows nodes identically.

### 7.3. PSA Does Not Enforce Restricted Cluster-Wide by Default

Enabling the PSA plugin in the control plane does not automatically mean every namespace enforces `Restricted`. Clusters may apply looser defaults, different namespace labels, or **exemptions** for usernames, namespaces, or `RuntimeClass`es.

~~~bash
kubectl get namespace workload-security-lab --show-labels
kubectl get namespace workload-security-lab -o yaml
~~~

Inspecting one Pod with `runAsNonRoot` does not prove admission enforces it. Check namespace labels, API behavior, cluster admission config, and test a violating manifest via **server-side dry-run** (in an isolated lab namespace, without creating unsafe Pods).

### 7.4. Prevent Namespace Label Manipulation to Bypass Policy

Any actor permitted to update namespace labels could potentially weaken the applied PSA profile depending on configuration. Restrict **namespace edit rights** and policy labels to platform/security owners. Kubernetes adds safeguards around PSA label edits depending on authorizer/version, yet never rely on one control alone.

### 7.5. Restricted Does Not Inherently Mandate Read-Only Root Filesystems

`readOnlyRootFilesystem: true` is valuable hardening, yet **never claim it is always required by PSS `Restricted`**. Enable it wherever compatible alongside mandatory `Restricted` controls.

## 8. Sandboxed Runtimes and RuntimeClass: When a Shared Kernel Isn't Enough

For arbitrary attacker-controlled code, standard Linux container hardening addresses only part of the threat model. Platforms frequently add **sandboxed container runtimes** between untrusted code and the host kernel, or **VM/microVM isolation**.

### 8.1. Comparing Isolation Models

| Model | Primary Boundary | Strengths | Limits / Costs |
| --- | --- | --- | --- |
| Standard OCI container on shared node | Linux namespaces/cgroups/LSM/seccomp, **shared host kernel** | Fast, high density, broad ecosystem | Shared kernel/runtime attack surface |
| Hardened container + PSA Restricted | Same as above + admission and `SecurityContext` | Stops many escalation configs | Still shares host kernel; weak multi-tenant isolation |
| **gVisor** or user-space kernel sandbox | Intercepts/emulates many syscalls, cutting direct host kernel exposure | Shrinks host-kernel attack surface | Syscall/perf/compatibility trade-offs; not absolute immunity |
| **Kata Containers** or VM-backed sandbox | Hypervisor-managed guest kernel / VM isolation | Stronger kernel separation across threat models | RAM/boot overhead, device/storage/network plumbing, hypervisor bugs |
| Dedicated nodes (per tenant/trust tier) | Host/kernel unshared across tenants | Stops same-node cross-tenant breaches | API/control plane/cloud account may stay shared |
| Dedicated cluster + cloud/account boundary | Separate API server, node pools, creds, governance | Contains cluster-wide blast radius and governance | Cost, ops overhead, network/org trust still need design |

Runtime names alone don't guarantee "safe isolation." Audit runtime patches, sandbox implementation, syscall compatibility, passed-through devices, startup paths, guest-kernel updates, monitoring, and **adversarial threat level**. Even a VM sharing broad network proxies or IAM roles can exfiltrate data.

### 8.2. RuntimeClass Selects a Handler; It Does Not Install One

Kubernetes offers `RuntimeClass` so Pods can request a platform-configured handler:

~~~yaml
# CONCEPTUAL EXAMPLE for clusters with a sandbox handler already installed.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: REPLACE_WITH_INSTALLED_RUNTIME_HANDLER
~~~

A Pod specifies:

~~~yaml
spec:
  runtimeClassName: sandboxed
~~~

**Do not apply verbatim:** `REPLACE_WITH_INSTALLED_RUNTIME_HANDLER` is a placeholder; `RuntimeClass` works only after platform owners install and configure the CRI handler, nodes, and scheduling. Simply setting `runtimeClassName` **never turns `runc`/containerd into Kata or gVisor**, nor do all managed clusters support custom handlers.

`RuntimeClass` can also declare **scheduling constraints** and **pod overhead** for accurate node placement and resource accounting. Mismatched `RuntimeClass` settings stall Pods in `Pending` or fail container startup.

### 8.3. `runtimeClassName` Is Not a Policy if Tenants Can Omit It

Suppose an operator creates `RuntimeClass` `sandboxed` while tenants creating Pods can omit `runtimeClassName`. Without mandatory admission enforcement, untrusted code falls back silently onto the default runtime.

To enforce "every Pod in untrusted namespaces uses the sandbox runtime," require:

1. Validating admission blocking Pods missing the exact `runtimeClassName` (or trusted mutation paired with validation).
2. Tight locks preventing tenants from editing `RuntimeClass`, namespace labels, or node placement.
3. Live verification of CRI handlers on nodes, disallowing silent fallbacks to weaker runtimes.
4. Correlated evidence from admission, `PodSpec`, scheduler, and runtime telemetry.
5. **Fail closed** if the handler is absent—never fall back to default `runc` "just to keep serving."

PSA can admit a `Restricted` Pod running under the default runtime; it **never enforces sandbox runtime selection**.

### 8.4. gVisor/Kata Still Require Least Privilege and Network Isolation

Sandboxed runtimes reduce host-kernel/syscall exposure; they **do not** automatically stop abuse of:

- Tokens or Secrets injected into the Pod.
- Network egress to internal APIs, cloud metadata, or the Internet.
- Malicious code exporting authorized inputs it is permitted to read.
- Overly broad cloud IAM roles.
- Side-channel, timing/noisy-neighbor contention, or device pass-through risks.
- Overly permissive Kubernetes API RBAC.

Combine sandboxes with **PSA/Pod hardening, scoped identity, RBAC, egress locks, quotas, and dedicated placement** as risk dictates.

## 9. Node Placement, Tenant Isolation, and Dedicated Clusters

### 9.1. Taints/Tolerations and Node Affinity Are Scheduling Tools

Node pools use labels and taints to segregate workloads:

~~~yaml
# PODSPEC SNIPPET illustrating placement; do not apply without matching node pools.
spec:
  nodeSelector:
    workload-isolation: sandbox
  tolerations:
    - key: workload-isolation
      operator: Equal
      value: sandbox
      effect: NoSchedule
~~~

This guides the scheduler toward matching nodes, yet **is not a security boundary on its own**:

- `NoSchedule` repels Pods **lacking tolerations**, while untrusted tenants allowed to craft PodSpecs might add tolerations elsewhere unless blocked by admission.
- `nodeSelector` requires matching labels; users editing `PodSpec` can drop or change selectors without admission checks.
- Node labels relied upon for isolation placement must stay **platform-owned**. Never allow untrusted tenants or compromised kubelets to relabel nodes into trusted tiers.
- `RuntimeClass.scheduling` helps steer Pods cleanly when paired with ownership/admission locks.

Verify **admission enforcement and scheduling locks**, not merely whether node pools carry taints.

### 9.2. Dedicated Nodes Reduce Cross-Tenant Kernel Sharing

Running arbitrary user-submitted code on a dedicated node pool keeps it off host kernels serving production data or control-plane workloads. Still inspect:

- Kubelet/node credentials and API server reachability.
- Privileged DaemonSets scheduled automatically onto sandbox nodes.
- Node instance metadata / cloud IAM roles accessible from those hosts.
- Network routing between sandbox node subnets and production networks.
- Storage volumes and CSI daemon host mounts.
- Node egress gateways and logs potentially holding sensitive data.
- Node OS/runtime patching, wipe/reprovision intervals, and node lifetimes.

**Dedicated nodes do not isolate the Kubernetes API, namespaces, controllers, or cloud accounts.** They primarily shrink host-kernel blast radius across workload tiers.

### 9.3. When Is a Dedicated Cluster Necessary?

Consider dedicated clusters or separate cloud accounts/projects when facing:

- Public services executing arbitrary unverified code across many mutually untrusted tenants.
- High-sensitivity production data unable to tolerate shared control-plane or cluster-admin blast radius.
- Untrusted PR CI builds targeting pipeline secrets, container runtime sockets, or registry creds.
- Compliance mandates requiring hard tenant control-plane separation.
- Environments unable to enforce/verify sandbox runtimes, patching, PSA, and egress cleanly on shared clusters.

Even with dedicated clusters, **separate cloud IAM, Secrets, VPCs/peering, build caches, container registry permissions, KMS keys, and billing quotas**. Sharing cloud admin identities across sandbox and prod lets compromises bypass Kubernetes boundaries from outside.

### 9.4. Match Isolation Tier to Risk Appetite

| Code / Asset Tier | Objective | Recommended Controls |
| --- | --- | --- |
| Reviewed internal app, no user code exec | Baseline hardening & guardrails | PSA `Restricted`, minimal SA, seccomp, `NetworkPolicy`, patching |
| Third-party plugin/vendor code | Contain plugin privilege and blast radius | Container hardening + sandbox/dedicated pool as needed |
| External fork PR CI executing untrusted scripts | Prevent CI/prod secret theft | Ephemeral runners, zero prod tokens, sandbox/VM, locked egress/caches |
| Public online judge or notebook runner | Contain adversarial cross-tenant attacks | Strong VM/runtime isolation + dedicated nodes/clusters per threat model |
| Regulated data / high-value secrets in prod | Zero shared failure domain with untrusted code | Separate clusters, accounts, and networks—never co-locate |

**Never trust a metadata label like `trusted=true`** if Pod creators can set labels themselves. Decisions must rest on verified origins, admission rules, and governed identities.

## 10. SecurityContext: Practical Hardening Across the Entire Pod

### 10.1. Illustrative Pod With Common Defense Layers

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-demo
  namespace: workload-security-lab
  labels:
    app: hardened-demo
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  restartPolicy: Never
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Harmless simulated workload."
          echo "Executes no user-submitted code."
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 32Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
~~~

This is a **harmless lab sample**, not a production sandbox for executing arbitrary code. Run solely on approved test clusters with approved images. Real apps need tailored UIDs/GIDs, filesystem ownership, writable mounts, networking, and probes. `restartPolicy: Never` doesn't fit Deployments (which require `Always`); a short-lived Pod is intentional for this exercise.

### 10.2. Inspecting Each securityContext Field

| Field | Intended Protection | What It Does Not Guarantee |
| --- | --- | --- |
| `runAsNonRoot: true` | Blocks UID `0` via runtime check | No kernel boundary or host mount protection |
| `runAsUser: 10001` | Picks explicit non-root UID | Does not auto-fix image file permissions |
| `runAsGroup: 10001` | Sets primary GID | Does not block extra groups or permissive mounts |
| `allowPrivilegeEscalation: false` | Blocks exec privilege escalation per Linux rules | Does not mitigate `hostPath`, `privileged`, or permitted API calls |
| `capabilities.drop: ALL` | Drops default Linux capabilities | Does not filter all syscalls or networking |
| `seccompProfile: RuntimeDefault` | Applies runtime's syscall filter | Does not guarantee stopping every kernel exploit |
| `readOnlyRootFilesystem: true` | Prevents tampering with rootfs | Does not lock down mounted volumes or networks |
| `automountServiceAccountToken: false` | Suppresses automatic API token mount | Does not stop explicit token projection if permitted |
| CPU/memory/ephemeral limits | Bounds specific resource usage | Does not prevent all DoS, egress, or leaks |
| `hostNetwork/hostPID/hostIPC: false` | Avoids host namespace sharing | Does not isolate the shared host kernel |

### 10.3. Check File Permissions Inside Images

Apps running as UID `10001` succeed only if entrypoints, libraries, workdirs, and mounts carry matching permissions. If writes fail, **never fix it with `privileged: true` or `chmod 777` on `hostPath`**. Build images with proper ownership and add bounded writable `emptyDir` mounts strictly where needed without touching the host.

### 10.4. User Namespaces (`hostUsers: false`)

On Kubernetes versions, OS kernels, and CRI runtimes supporting Pod user namespaces, `spec.hostUsers: false` maps in-Pod UIDs/GIDs onto unprivileged host UID/GID ranges, reducing blast radius if a container uses UID `0`. However:

- Feature maturity and support vary by Kubernetes, OS, and runtime version.
- CSI volumes, file ownership, host mounts, SELinux, and app compatibility impose constraints.
- It **does not** replace hypervisor or user-space kernel sandboxes against adversarial code.
- Never assume the field is accepted or enforced on every managed cluster.

Test version compatibility and storage behavior in a lab cluster—**never toggle feature gates directly on production control planes**.

### 10.5. Never Overlook Mutation/Injection

Mutating admission webhooks can inject proxies, init containers, or extra mounts, changing the final live spec relative to Git. Inspect:

~~~bash
kubectl -n workload-security-lab get pod hardened-demo -o yaml
kubectl -n workload-security-lab describe pod hardened-demo
~~~

The persisted `PodSpec` exposes injected containers/volumes, while runtime/node telemetry confirms actual enforcement. Whenever webhooks auto-inject sidecars by namespace label, evaluate the sidecar's privileges and whether it trusts co-located user code.

## 11. Admission + RBAC + Supply Chain: Layered Guardrails

Enabling PSS `Restricted` while letting tenants pick arbitrary images, powerful `ServiceAccount`s, arbitrary nodes, or open Internet egress leaves untrusted execution unsafe. Design a **layered policy stack**.

| Risk to Block | Control Mechanism | Limits to Recognize |
| --- | --- | --- |
| Privileged, host namespaces, `hostPath`, capabilities | PSS `Restricted` via PSA or custom admission | Doesn't replace sandbox runtimes or RBAC |
| Pod omits required `RuntimeClass` | Validating admission / webhook / trusted controller | `RuntimeClass` needs real node CRI handler support |
| Tenant chooses high-privilege `ServiceAccount` | Admission validation + namespace separation | Base RBAC doesn't restrict "permission to use SA X" |
| Untrusted image sources | Image admission + provenance/signature checks | Registry allowlist doesn't guarantee benign contents |
| Runtime sockets / host mounts | PSA / `PodSpec` validation, node/runtime locks | Must cover DaemonSets and injected sidecars |
| Kubernetes API permissions | `ServiceAccount` token rules + RBAC | RBAC doesn't control `NetworkPolicy` or cloud IAM |
| Egress / lateral movement | CNI-enforced `NetworkPolicy`, egress proxies, firewalls | DNS, metadata, `hostNetwork`, NAT vary by CNI |
| CPU/memory/ephemeral consumption | Limits, `ResourceQuota`, `LimitRange`, scheduler | Doesn't stop all kernel, network, or downstream DoS |
| Job volume/cost/runtime | Platform rate limits, quotas, `activeDeadlineSeconds`, TTL | TTL isn't an instant hardware kill switch across infra |
| Node/runtime/image CVEs | Patching/rollouts, scanning, signed artifacts | Scanning doesn't block zero-days; isolation still required |
| Tenant data exposure | Isolated volumes/identities, encryption, retention/wipe | Readable mounted Secrets are readable by container code |

### 11.1. Enforcing Constraints Beyond PSA at Admission

When platforms mandate *"untrusted namespaces may only use `RuntimeClass: sandboxed` and `ServiceAccount: sandbox-runner`"*, PSA `Restricted` **does not enforce those custom fields**. Use **`ValidatingAdmissionPolicy` (CEL)** or a validating webhook/engine:

~~~text
Admission objective (pseudocode — NOT YAML to apply):
IF namespace belongs to trust-tier=untrusted:
  REQUIRE spec.runtimeClassName == "sandboxed"
  REQUIRE spec.serviceAccountName == "sandbox-runner"
  REQUIRE spec.automountServiceAccountToken == false
  REQUIRE spec.hostNetwork/hostPID/hostIPC == false
  DENY hostPath and dangerous volume/device mounts
  REQUIRE all containers/initContainers/ephemeralContainers compliant
  DENY unapproved image sources, privileged mode, and capabilities
  REQUIRE resource requests/limits and Job deadline
~~~

Real rules must cover Pod-generating templates (`Deployment`, `Job`, `CronJob`), mutation ordering, updates, and controller privileges. **Never turn pseudocode straight into prod configs**; test exact CEL/webhook schemas, match conditions, failure policies, and version quirks.

### 11.2. Fail-Closed or Fail-Open?

If a validating webhook guards untrusted Pods against `privileged: true` yet times out, `failurePolicy: Ignore` lets requests proceed **unchecked**. Security-critical gates typically require `Fail` (fail-closed) backed by HA deployment, circuit breakers, runbooks, and testing.

Trade-off:

- Fail-closed blocks bypasses during backend failures at the risk of halting Pod creation.
- Fail-open preserves availability while dropping guardrails during outages.
- Built-in PSA and other mechanisms have distinct failure modes—evaluate each tier independently.

Never place a single-replica policy webhook in front of all production Pod creation without HA or monitoring; admission uptime is part of control-plane reliability.

### 11.3. Keep Tenant RBAC Minimal

Tenants must **never** be allowed to:

- Update Namespaces or PSA/trust-tier labels.
- Create/patch arbitrary `ClusterRole`s or `ClusterRoleBinding`s.
- `bind`, `escalate`, `impersonate`, or mint `serviceaccounts/token` for privileged accounts.
- Patch platform DaemonSets or privileged operators.
- Edit `RuntimeClass`es, `ValidatingAdmissionPolicy` rules, or mutating webhooks.
- Modify nodes, kubelets, or security-sensitive node labels.

When tenants can create raw Pods directly, admission must lock down sensitive fields or force platform-owned templates; **RBAC has no built-in field-level filter** letting a user set `image` without touching `serviceAccountName` or `hostPath`.

### 11.4. Image Provenance and Build Pipelines

For images and workloads:

1. Pin **immutable digests** rather than trusting mutable tags like `:latest`.
2. Verify image registry, signatures, and attestations per supply-chain policy.
3. Scan CVEs and audit dependencies/scripts on a controlled patch cadence.
4. Build untrusted source code on runners holding **zero production tokens**.
5. Keep cloud creds, registry write keys, kubeconfigs, and signing keys out of untrusted build workers.
6. Isolate shared caches/artifact stores across trust tiers to stop cache poisoning and leaks.
7. Grant least-privilege registry rights and allow only policy-verified artifacts at runtime.

**When executing arbitrary user code, signed/scanned images are never enough**: a clean, signed Python or Node runtime image will still execute hostile scripts submitted at runtime. Constrain **live execution capabilities**, not only build artifacts.

### 11.5. Never Mistake `imagePullPolicy: Always` for a Signature

`Always` instructs kubelet/runtime to re-resolve image tags against the registry on container starts per cache semantics—it checks no signatures/provenance and gladly pulls updated mutable tags. Integrity requires digest pinning and admission verification.

## 12. Denial-of-Service Vectors Beyond CPU/RAM Limits

Adversaries often exhaust **compute volume** or **shared dependencies** rather than attempting kernel escalation. Pod limits are a start, needing layered quotas.

### 12.1. Resource Pressure Surfaces

| Surface | Risk Example | Controls |
| --- | --- | --- |
| CPU | Tight loops, fan-out spawns | CPU limits, namespace quotas, concurrency/rate limits |
| RAM | Heap bombs, memory leaks | Memory limits, OOM alerting, max input sizes |
| Ephemeral storage | Massive logs/temp writes filling node disk | `ephemeral-storage` requests/limits/quotas, log rotation |
| PIDs/processes | Fork bombs | Node/runtime PID limits, Job runtime caps |
| Network | Connection floods, egress saturation | Egress shaping/gateway quotas (`NetworkPolicy` doesn't rate-limit) |
| DNS | CoreDNS QPS floods | DNS rate limits, monitoring, resolver caching |
| Filesystem inodes | Millions of tiny files | Storage sizing/limits and short task lifetimes |
| API server | Rapid object polling/creation | RBAC, admission, API Priority and Fairness, tenant rate limits |
| Storage | Shared backend IOPS/latency contention | Storage QoS/pools, topology, quotas, noisy-neighbor isolation |
| Cloud | Runaway Pods/nodes/disks | Namespace quotas, node pool max bounds, cloud budget alerts |

Kubernetes Pod specs offer no universal `limits.networkBandwidth` field; bandwidth shaping relies on CNI plugins, egress gateways, or cloud infra.

### 12.2. Namespace `ResourceQuota` and `LimitRange`

Example **for use only if `workload-security-lab` is your dedicated lab namespace**:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sandbox-budget
  namespace: workload-security-lab
spec:
  hard:
    pods: "5"
    requests.cpu: "500m"
    requests.memory: 256Mi
    limits.cpu: "1"
    limits.memory: 512Mi
    requests.ephemeral-storage: 200Mi
---
apiVersion: v1
kind: LimitRange
metadata:
  name: sandbox-container-bounds
  namespace: workload-security-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 10m
        memory: 16Mi
      default:
        cpu: 100m
        memory: 64Mi
      max:
        cpu: 500m
        memory: 256Mi
~~~

Quotas/`LimitRange` alone do not guarantee "safe DoS bounds"; account for **max concurrent tasks, session length, CPU throttling, and eviction churn**. Multi-tenant production needs tenant/platform rate limits and cloud budgets outside namespaces too.

### 12.3. Bounded Execution With Jobs

For time-boxed batch execution, combine `Job.spec.activeDeadlineSeconds`, `backoffLimit`, and `ttlSecondsAfterFinished`:

~~~yaml
# HARMLESS TASK SAMPLE; executes no user-submitted code.
apiVersion: batch/v1
kind: Job
metadata:
  name: harmless-bounded-task
  namespace: workload-security-lab
spec:
  activeDeadlineSeconds: 120
  backoffLimit: 0
  ttlSecondsAfterFinished: 300
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: docker.io/library/busybox:1.36
          command: ["sh", "-c", "echo harmless-run; sleep 5"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

These bounds **do not replace platform-level execution monitoring and hard cancellation**. Job deadlines terminate per controller semantics and can lag if nodes go unreachable. TTL cleanup deletes finished Jobs/Pods and can drop local logs—ship important logs/audits externally before deletion.

### 12.4. Keep Quotas from Harming Other Tenants

Co-located Pods share node health. For untrusted tasks, configure **PriorityClasses, preemption locks, dedicated node pools**, tight quotas, and block tenants from creating or selecting high-priority `PriorityClass`es so untrusted Pods can never preempt critical services.

## 13. Protecting Data, Artifacts, Logs, and Sandbox Lifecycle

### 13.1. Keep Secrets Out of Untrusted Environments

Untrusted code running inside a Pod can read:

- Its own process environment variables and command-line flags.
- Any mounted files inside the container, including Secret volumes readable under filesystem permissions.
- Task inputs, source files, and artifacts passed to execution.
- Reachable network endpoints and any credentials obtainable from them.

**Never inject Secret volumes or env vars holding production credentials into user-code Pods.** If a task truly needs access to test fixtures, issue ultra-short-lived credentials scoped strictly to lab data with rate limits and audits—or route through a trusted broker keeping raw keys outside the sandbox.

### 13.2. Artifact Pipelines Are Deliberate Data Egress Channels

Code execution platforms collect `stdout`/`stderr`, output files, and metrics—forming an **intentional egress channel**. Even with Internet egress blocked, hostile code can exfiltrate any secrets it can read into logs or output artifacts.

Design guidelines:

1. Sanitize task inputs and keep secrets out of sandboxes from the start.
2. Cap `stdout`/`stderr` byte volumes and durations to prevent logging DoS.
3. Validate/scan output artifacts before serving to users or downstream pipelines.
4. Separate sandbox **artifact write rights** from per-tenant **artifact read rights**.
5. Scope object-store paths/identities per task with upload caps and short TTLs.
6. Never mount signing keys or prod registry push tokens enabling sandboxes to publish artifacts freely.

### 13.3. Filesystem Cleanup and Volume Reuse

Disposable execution flow:

~~~text
Task finishes / times out
  → terminate processes, revoke task lease
  → ship logs/artifacts under retention policy
  → delete Pod/Job by owner
  → inspect PVC/PV/emptyDir and data retention
  → revoke associated workload identities / egress grants
  → wipe/reprovision node or VM if threat model demands
~~~

`emptyDir` vanishes with the Pod, whereas PVCs/PVs can outlive Pod deletion. A `Retain` reclaim policy can leave prior tenant data on disk; `Delete` purges backend volumes once claims delete. **Never reassign a volume across tenants without a verified wipe workflow.**

With sandbox runtimes/VMs, verify whether memory snapshots or disk caches reuse across tasks. "Ephemeral" execution must be verified through lifecycle tests, not merely naming a Job `ephemeral`.

### 13.4. Log Pipelines and Credential Leaks

Secrets should stay out of logs, yet untrusted code can **deliberately** print anything it reads to `stdout`. Thus log readers, shipping agents, SIEMs, and retention buckets sit inside the trust boundary. Never record raw bearer tokens in events/audits/bodies, and enforce secret redaction before distribution.

### 13.5. Separate Control Plane From Executors

Never co-locate platform schedulers/controllers, credential brokers, and user code inside **one Pod or container** "for easier file sharing." Keep control components with Pod/Job management permissions inside a trusted domain, passing only **validated task specs/inputs** to sandbox workers:

~~~mermaid
flowchart LR
    USER["User / external PR"] --> GATE["API: auth, quota, validation"]
    GATE --> QUEUE["Task queue"]
    CTRL["Trusted controller: narrow cluster permissions"] --> QUEUE
    QUEUE --> EXEC["Sandbox executor: isolated Pod/VM, zero prod creds"]
    EXEC --> RESULT["Artifact broker: bounded upload / retention"]
    RESULT --> USER
    CTRL -.->|"Create/delete bounded Jobs; cleanup"| EXEC
~~~

**Controllers holding Kubernetes API rights must never pass their tokens down to executors.** Give sandboxes minimal task identities only when necessary. Enforce tenant ownership at the artifact broker—a shared public bucket or writable shared volume breaks compute isolation effortlessly.

## 14. Safe Lab: Testing PSA Restricted and SecurityContext

**Goal:** observe Pod Security Admission and Pod hardening inside a dedicated namespace **`workload-security-lab`**—running zero adversarial code, no privileged containers, no `hostPath`/sockets, and harvesting no tokens.

The lab creates one harmless BusyBox `sleep` Pod with resource limits, an unprivileged `ServiceAccount` carrying no lab-added RoleBindings, and `automountServiceAccountToken: false`. A second manifest **intentionally fails Restricted** and runs solely with `--dry-run=server` to observe admission denial without creating any unsafe Pod.

### 14.1. Safety Scope and Required Permissions

Before starting:

1. Use an authorized **sandbox/test cluster**, never nodes running prod secrets or customer workloads.
2. Ensure permissions to create your own namespace, `ServiceAccount`, and Pod using your own identity.
3. Confirm PSA (or matching policy) is enabled; if not, note observations and skip the negative denial branch rather than altering the control plane.
4. Use an approved/mirrored BusyBox image if public registries are disallowed.
5. Verify no existing `workload-security-lab` belongs to someone else; if taken, choose another name and update **all** references consistently.
6. Verify no shared data needs preservation inside the lab namespace.

Preflight:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl get namespace workload-security-lab
kubectl get nodes -o wide
~~~

`get namespace` returning `NotFound` is expected before creation. On RBAC `Forbidden`, ask the cluster owner rather than requesting escalated roles. Stop immediately if `current-context` does not point to an approved test cluster.

### 14.2. Create the Namespace and Enforce Restricted

~~~bash
# ONLY if namespace doesn't exist and you hold create rights on a test cluster:
kubectl create namespace workload-security-lab

# Label ONLY your own lab namespace, NEVER a shared namespace:
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted

kubectl get namespace workload-security-lab --show-labels
~~~

`enforce` rejects non-compliant Pods where unexempted; `warn` emits warnings; `audit` annotates audit pipelines. Setting labels does not prove every request hits PSA if cluster exemptions or alternative engines intervene.

**Never enforce `Restricted` onto another team's live namespace just for a demo.** Across multi-OS or upgrading clusters, verify and pin policy versions aligned to your server version before production use.

### 14.3. Create an Unprivileged Lab ServiceAccount With No RoleBindings

~~~bash
kubectl -n workload-security-lab create serviceaccount sandbox-runner
kubectl -n workload-security-lab get serviceaccount sandbox-runner -o yaml
~~~

This lab creates **no Role, ClusterRole, RoleBinding, or ClusterRoleBinding** for `sandbox-runner`. In real clusters, default groups or cluster-wide bindings might still grant permissions, so never claim a `ServiceAccount` has "zero privileges" merely because you created no new bindings.

Section 10.1's Pod uses:

~~~yaml
spec:
  serviceAccountName: sandbox-runner
  automountServiceAccountToken: false
~~~

Note the two distinct choices: **named dedicated identity (`ServiceAccount`)**, combined with **disabling automatic Kubernetes API bearer token mounting** when the workload needs no API calls.

### 14.4. Save and Dry-Run the Hardened Pod Manifest

Save **section 10.1's complete Pod YAML** as `hardened-demo.yaml`. Before applying, run:

~~~bash
kubectl apply --dry-run=server -f hardened-demo.yaml
~~~

Server-side dry-run runs API validation and admission without saving the Pod. Some webhooks follow custom dry-run/side-effect semantics; if denied, read the exact violation and adjust per cluster policy instead of turning off PSA.

Once dry-run passes on an authorized test cluster:

~~~bash
kubectl apply -f hardened-demo.yaml
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/hardened-demo --timeout=180s
kubectl -n workload-security-lab get pod hardened-demo -o wide
kubectl -n workload-security-lab describe pod hardened-demo
~~~

The Pod sleeps for 3600 seconds for inspection, opening no network services, API tokens, or host mounts. If `Pending` or unready due to registry access, node capacity, or policy rules, inspect Events and cluster limits.

### 14.5. Verify `securityContext` Without Node Shell Access

~~~bash
kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'

kubectl -n workload-security-lab get pod hardened-demo \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
~~~

Verify `sandbox-runner`, `false`, `runAsNonRoot`, `seccompProfile.type=RuntimeDefault`, `allowPrivilegeEscalation=false`, `readOnlyRootFilesystem=true`, `capabilities.drop=ALL`, and resource requests/limits.

**Note:** reading `PodSpec` confirms **final Kubernetes API configuration**, not absolute proof of kernel/LSM/runtime execution. Strict enforcement verification relies on node/runtime telemetry and platform sandbox testing.

### 14.6. Negative Test: Non-Restricted Manifest via Dry-Run Only

Save `psa-rejection-only.yaml`:

~~~yaml
# USE SOLELY WITH kubectl apply --dry-run=server.
# NEVER create a real Pod with this manifest.
apiVersion: v1
kind: Pod
metadata:
  name: psa-rejection-only
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 5"]
      securityContext:
        runAsNonRoot: false
        allowPrivilegeEscalation: true
~~~

This intentionally omits `Restricted` safeguards and enables root/privilege escalation—**unfit for real execution**. Run only:

~~~bash
kubectl apply --dry-run=server -f psa-rejection-only.yaml
~~~

On clusters/namespaces enforcing `Restricted` without exemptions, admission is expected to **deny** with details naming violating fields. **Never run `kubectl apply -f psa-rejection-only.yaml` without `--dry-run=server`.** If dry-run unexpectedly succeeds, PSA may be un-enforced, exempted, on a different API/version, or bypassed by another setting—investigate with the platform owner without deploying the Pod.

Nor does server dry-run prove container escape feasibility; it checks API admission rules only.

### 14.7. Inspect Logs and Clean Up

~~~bash
kubectl -n workload-security-lab logs pod/hardened-demo
kubectl -n workload-security-lab get pods,serviceaccounts
~~~

Logs should print only the two harmless description lines. No PVCs or registry pull creds were created. After confirming namespace ownership, clean up:

~~~bash
kubectl delete namespace workload-security-lab
~~~

**Never delete shared namespaces**, cluster-scoped security policies, `RuntimeClass`es, or DaemonSets. Deleting a namespace also never revokes credentials already exfiltrated outside the cluster—always rotate compromised credentials.

### 14.8. If the Lab Fails to Run, Never "Relax Security to Make It Work"

| Symptom | Common Cause | Safe Fix |
| --- | --- | --- |
| Cannot create namespace | RBAC forbids it | Request a platform-provisioned lab namespace |
| Cannot apply PSA labels | Restricted namespace/admission rights | Don't bypass; run within granted scope |
| `PSA restricted` denies hardened Pod | Injected sidecar, missing field, OS/version rule | Read warnings, live `PodSpec`, and policy; fix missing fields |
| `ImagePullBackOff` | Registry access, image policy, tag/digest | Switch to platform-approved image/mirror |
| `runAsNonRoot` crashes startup | Entrypoint/image file ownership requires root | Fix image/file permissions instead of running root |
| `Read-only file system` | App writes to rootfs | Add bounded writable `emptyDir` with quotas |
| `Operation not permitted` | Syscall blocked by capabilities/seccomp/LSM | Inspect syscall need and fix cleanly—never add `privileged` |
| `RuntimeClass` missing | CRI handler not installed on nodes | Never invent fake `RuntimeClass`es just to schedule |
| Negative test passes unexpectedly | PSA un-enforced, exempted, or misconfigured | Stop at dry-run; review config with platform owner |
| Running Pod blocked by `NetworkPolicy` | Egress disallowed by policy | Open only required endpoints; never drop default deny arbitrarily |

## 15. Troubleshooting Isolation Boundaries Upon Denial or Incident

With security controls, a **blocked Pod** often proves policies are working properly. Never treat every `Forbidden` or `Operation not permitted` as a bug to fix with a privileged container.

### 15.1. Read-Only Inspection Sequence

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get pods -o wide
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl get namespace <NAMESPACE> --show-labels
kubectl auth can-i create pods -n <NAMESPACE>
~~~

If admission blocked creation, no Pod object exists for `describe pod`; read apply/controller messages, authorized audit logs, or platform policy logs. Never print `ServiceAccount` tokens or host creds to start triage.

### 15.2. Symptom-to-Boundary Diagnostic Table

| Symptom | Related Boundary | Check and Remediation |
| --- | --- | --- |
| `violates PodSecurity restricted` | Admission/PSS | Namespace labels, `PodSpec`, init/sidecar/ephemeral fields |
| `privileged containers are not allowed` | Pod security | Drop `privileged`; use platform-managed service/feature |
| `hostPath volumes are forbidden` | Host filesystem | Switch to valid volume; never mount runtime sockets |
| `runAsNonRoot` startup crash | UID/image/process | Image `USER`, UID/GID, permissions—don't revert to root |
| `read-only file system` | Writable filesystem scope | Add narrow `emptyDir` at exact path with size limits/quota |
| `Permission denied` on PVC/Secret | File permissions/CSI/SELinux | Check UID/GID, `fsGroup`, mount flags, driver rules |
| `Operation not permitted` syscall | Seccomp/capabilities/LSM | Audit profile, syscall requirement, OS/runtime logs per access |
| `FailedCreatePodSandBox` | Runtime/CNI/`RuntimeClass` | CRI handler, node readiness, CNI health |
| Sandboxed `RuntimeClass` Pod `Pending` | Scheduling/node handler | `RuntimeClass`, handler presence, `nodeSelector`/taints/overhead |
| Pod receives unwanted SA token | Identity projection | Automount policy, explicit projected volumes, mutating webhooks |
| `401 Unauthorized` calling K8s API | Authn/token | Audience, expiry, issuer, token refresh, SA binding |
| `403 Forbidden` calling K8s API | Authz/RBAC | Permissions on actual identity, `RoleBinding`s, verb/resource/ns |
| Pod reads Secrets unexpectedly | RBAC/indirect grants | Extra bindings, SA identity, Pod creation privileges |
| `hostNetwork` ignores expected egress rules | Node networking/CNI | CNI host-traffic semantics, node/metadata paths |
| `OOMKilled` / `Evicted` | Resource isolation/availability | Limits, node pressure, ephemeral storage, quotas |
| Node disk/CPU full despite Pod limits | Shared resources/DoS | Logs, inodes, I/O, PIDs, ephemeral capacity, per-tenant rate limits |
| Cross-namespace traffic succeeds despite `NetworkPolicy` | CNI/additive policies | Selectors, direction, overlapping allow rules, `hostNetwork`/NAT/DNS |
| Pod uses sandbox `RuntimeClass` yet lacks isolation | Runtime setup | Verify real CRI handler and monitoring, not just `PodSpec` |
| Secrets appear in artifacts/logs | Data egress pipeline | Rotate leaked creds, lock inputs, audit collectors/retention |
| Tenant manipulates node placement | Scheduling/admission | Enforce required runtime/pool; lock namespace/node labels |

### 15.3. Never Run "Escape Tests" on Production

Verify policies using **conformance/admission tests, harmless syscalls, spec inspection, and isolated labs**. Never execute kernel exploits, container-escape PoCs, DoS/fork bombs, or node-credential probes on production or shared clusters. Authorized penetration tests require explicit written scope, change windows, snapshots/rollbacks, full logging, and supervision.

### 15.4. Responding to Suspected Container Compromise

Never delete the Pod and logs before capturing forensic evidence. High-level flow:

1. Record namespace, Pod UID, node, tenant, timestamps, image digest, and `RuntimeClass`.
2. Triage token/Secret exposure, network egress, and host mounts.
3. Isolate networking, scheduling, or the node per incident runbooks without destroying forensic artifacts prematurely.
4. Collect Kubernetes audits, node/runtime telemetry, network flow logs, and artifacts within authorization.
5. Rotate/revoke potentially exposed credentials and inspect both cloud IAM and Kubernetes RBAC.
6. Audit sibling workloads on the same node/cluster by blast radius and trust tier.
7. Update runtime/kernel/image/admission/egress rules to prevent recurrence.
8. Restore service solely from verified trusted images/VMs/nodes—never assume restarting a container cleans a compromised host.

With signs of host compromise, treat the **node as a breached trust boundary** per security/platform playbooks; `kubectl delete pod` alone never verifies the host is clean.

## 16. Case Study 1 — CI Running Pull Requests From External Forks

**Context:** a Kubernetes CI platform lets external users open pull requests. Pipelines run unit tests controlled by PR authors, while the same CI cluster holds registry push tokens, cloud creds, and production deploy kubeconfigs.

### 16.1. Design Flaw

~~~text
Trusted CI runner:
  - holds production kubeconfig
  - mounts the node's container runtime socket
  - mounts shared build caches with private repos
  - runs scripts from unreviewed external PRs
~~~

A PR script never needs a container escape if secrets sit in its environment variables or mounted filesystem. Even a non-root container under CPU limits can **legitimately consume** every credential readable to its process.

### 16.2. Boundary-Driven Design

- **Credentials:** strip deploy keys, registry write tokens, and prod cloud creds from PR runners.
- **Runners:** place each trust tier/job inside ephemeral sandboxes/VMs/dedicated node pools; never mount runtime sockets.
- **Network:** block internal egress; route allowed packages through governed dependency proxies/allowlists.
- **Caches/artifacts:** separate writable caches from main-branch release builds; verify integrity.
- **Identity:** assign zero-RBAC sandbox SAs with token automount disabled.
- **Lifetime:** enforce Job deadlines, rate limits, quotas, cleanup, and log size caps.
- **Promotion:** only post-review trusted pipelines can sign/push/deploy using verified provenance.

**Lesson:** never place untrusted code inside environments holding secrets expecting `securityContext` to keep processes from reading files or env vars already granted to them.

## 17. Case Study 2 — Third-Party Sidecar Co-Located With Secret-Bearing App

**Context:** a payments API mounts a Secret carrying backend credentials. The team injects a vendor debugging sidecar and mounts a shared `emptyDir` holding transaction logs into both containers.

**Risk:** the co-located sidecar can reach the app on `localhost` and access the shared volume. If the vendor sidecar is compromised, in-Pod container separation is not a tenant boundary. Even if the app accidentally logs secrets into the shared volume, the sidecar reads them without needing Kubernetes `get secrets` RBAC.

### Remediation

1. Verify sidecar image provenance and permissions prior to injection.
2. Never share Secret volumes or writable artifact directories unnecessarily with vendor code.
3. Export telemetry over authenticated, authorized APIs with field redaction.
4. Across differing trust tiers, separate workloads into distinct Pods/services with `NetworkPolicy` and narrow workload identities.
5. Never co-locate adversarial/untrusted code inside the same Pod as secret-bearing apps **even under different UIDs**.

**Lesson:** sidecars fit **mutually trusted cooperating components**, not parties requiring hard security separation.

## 18. Case Study 3 — Tainted Node Pool Fails to Contain Tenant Pods

**Context:** operators build a sandbox pool tainted `workload-isolation=sandbox:NoSchedule` with label `workload-isolation=sandbox`, assuming all user code stays there. Tenants can still submit custom `Pod` specs, and admission fails to lock `nodeSelector` or `runtimeClassName`.

**Risk:** tenants can submit Pods omitting `nodeSelector` or adding extra tolerations to land elsewhere depending on pool configs. Taints are **scheduling hints/repellants**, not authorization forcing tenants onto sandbox nodes.

### Remediation

- Have trusted platform controllers construct `PodSpec`s from locked templates rather than trusting tenant-authored specs.
- Enforce `runtimeClassName`, node placement, and required `SecurityContext` settings at admission.
- Restrict security-related node labels/taints strictly to cluster admins/platform owners.
- Keep trusted sensitive apps off sandbox-capable nodes.
- Audit actual Pod node placement, not solely Git templates.
- Verify negative cases (tenants stripping/editing selectors or tolerations) via **server-side dry-run** or admission unit tests on test clusters without running privileged workloads.

**Lesson:** runtime and placement boundaries must be **enforced at admission**, not merely suggested in sample YAML.

## 19. Case Study 4 — "Default Deny Egress" Still Leaks Data

**Context:** a sandbox namespace applies `NetworkPolicy` `egress: []`, and admins assume untrusted code cannot exfiltrate anything.

Items to verify:

- Are additive **allow `NetworkPolicy` rules** opening paths anyway?
- Does the active CNI actually enforce `NetworkPolicy`?
- Could Pods use `hostNetwork` or bypass network namespaces?
- Do node-local DNS/metadata daemons or SNAT/DNAT behave differently under that CNI?
- Which inputs/credentials entered the sandbox, and does the platform upload **`stdout`/artifacts** back to users?
- Are API server, Ingress, or proxy paths reachable as covert channels?

**Lesson:** `NetworkPolicy` is one defense layer, never an absolute guarantee of zero exfiltration. Even with zero socket egress, if output pipelines publish `stdout` publicly, readable secrets leave via the platform's own output channel.

## 20. Case Study 5 — PSA Restricted Enabled, Yet Nodes Lack Kernel Separation

**Context:** a code-execution service deploys all untrusted Pods into a namespace labeled `pod-security.kubernetes.io/enforce=restricted`, running non-root UIDs, `RuntimeDefault` seccomp, and dropped capabilities—yet co-locates them on the same Linux nodes as production APIs.

### Assessment

PSA **blocks dangerous Pod specs**; it does not create guest kernels, mitigate kernel zero-days, or remove production Secrets from the shared node failure domain. Under threat models covering kernel exploits, co-locating untrusted code with sensitive prod workloads carries high risk.

### Stronger Architecture

- Isolate untrusted workloads onto dedicated sandbox nodes or dedicated clusters.
- Mandate stronger `RuntimeClass` sandboxes where compatible and platform-verified.
- Patch host kernels/runtimes, block device passthrough, and lock down privileged CSI/CNI agents.
- Separate cloud IAM/node roles, networks/metadata, Secrets, volumes, and control-plane identities.
- Accept latency/cost/compatibility trade-offs consciously per threat model.

**Lesson:** passing `Restricted` is **one hardening layer**, never proof containers stay contained against adversarial code sharing a host kernel.

## 21. Boundary Assessment Matrix Before Running Untrusted Code

Security reviews must capture **assumptions, verification evidence, and residual risks**, never just "enabled `securityContext`."

| Boundary | Review Question | Evidence to Collect | Remediation if Unmet |
| --- | --- | --- | --- |
| **Input / identity** | Who submits code/images/`PodSpec`s? | Authn, tenant mapping, task API checks | Gate uploads/creation or broker tightly |
| **Container process** | Non-root, dropped caps, no escalation? | Final `PodSpec`, admission logs, runtime config | Fix image/template; never use `privileged` |
| **Kernel** | Does untrusted code share host kernel with trusted apps? | `RuntimeClass`/CRI handler/node inventory | Sandbox runtime/VM or dedicated nodes |
| **Pod** | Shared volumes/`localhost`/PIDs with trusted containers? | Final `PodSpec`, volume mounts, sidecars | Split Pods/identities and authenticated APIs |
| **Host** | Any `hostPath`/runtime sockets/devices/host namespaces? | Admission rules, Pod specs, node audits | Deny via policy; isolate privileged agents |
| **Scheduling** | Are Pods forced onto the right trust-tier nodes? | Node pools, labels/taints, admission tests, node assignments | Enforce placement; lock label edits |
| **Network** | Egress paths to APIs, DBs, metadata, Internet? | CNI rules, flow logs, network architecture | Tested default deny + allowlists, proxies/IAM |
| **Kubernetes API** | Any mounted tokens or granted RBAC? | Pod volumes, SA/RBAC audits, `can-i` checks | Disable automount, dedicated SA, strict RBAC |
| **Cloud IAM** | Cloud creds reachable by node or task? | IAM policies, federation/metadata configs | Account/role bounds, short-lived task creds |
| **Storage** | Shared PVCs, host mounts, or cross-tenant caches? | PV/PVC ownership, lifecycle, cache ACLs | Volume separation, wipe/reclaim workflows |
| **Resource availability** | Caps on CPU/RAM/PIDs/disk/logs/concurrency? | Quotas/`LimitRange`/node bounds, deadlines | Rate limits, pool isolation, cancellation/cleanup |
| **Supply chain** | Images/runtimes/kernels/plugins scanned and patched? | Digests/attestations/scans/patch cadence | Block non-compliant releases; patch/roll out |
| **Audit / incident** | Can breaches be detected and contained quickly? | Audit logs, runtime/net telemetry, runbooks | Wire alerts and containment playbooks |
| **Lifecycle** | Where does data live after task exit? | PVC/PV reclaim, artifact TTLs, teardown | Wipe, revoke, isolate, clean up |

### 21.1. Evaluate by Trust Tier Rather Than One Blanket Policy

Putting a reviewed backend API and a public arbitrary-code runner under the exact same isolation model is a classic error. Both use Pods via Kubernetes APIs, yet their **risk appetites and threat models** differ dramatically.

A rigorous threat summary reads like:

~~~text
Threat actor: external user submitting arbitrary Python code.
Assets: sibling tenant data/Secrets, node kernel, Kubernetes API, cloud IAM.
Allowed: read own task inputs, bounded stdout, timeout after N seconds.
Disallowed: runtime sockets, hostPath, serviceaccount tokens, cloud metadata,
            internal egress, privileged flags, prod co-location.
Required isolation: sandbox runtime/VM, dedicated node pool/cluster per risk.
Evidence: admission tests, RuntimeClass handler, node/namespace audits,
          network flow rules, quota/TTL/budget guards.
Residual risks: sandbox/runtime bugs, metadata/network side channels,
                misconfigurations, third-party dependencies.
Owner: platform security + service owner, reviewed periodically and on upgrades.
~~~

This is a **threat model template**, not a mandatory schema. Higher asset sensitivity or adversary skill demands stronger boundaries—never claim "residual risk = 0."

## 22. Runbook for Deploying Systems That Execute Untrusted Code

### Step 1 — Define Exactly Who Submits Code and What They Control

Map users, IdPs/groups, trust tiers, and input surfaces: source snippets, uploads, arbitrary images, commands/env, `PodSpec`, namespaces, or plugins. **Never let untrusted users submit raw `PodSpec`s** expecting template defaults to protect fields they can overwrite.

### Step 2 — Inventory Assets, Unacceptable Impacts, and Boundaries

Catalog customer code/data, prod secrets, cloud creds, host nodes/kernels, Kubernetes API, registry keys, artifact stores, logs, analytics, and caches. Define attacker assumptions and blocked outcomes: exfiltration, cross-tenant reads, kernel escapes, DoS, persistence, or crypto-mining.

### Step 3 — Choose Matching Runtimes, Nodes, and Clusters

Reviewed apps often fit hardened containers under PSA `Restricted`. Public arbitrary code execution should evaluate sandbox runtimes/VMs alongside **dedicated sandbox node pools** or **separate clusters/accounts** per risk. Never co-locate hostile code with sensitive production data on shared nodes unless explicitly risk-accepted.

### Step 4 — Separate Control Planes From Executors

Keep APIs, task queues, and Job controllers inside a trusted domain. Executors get tightly scoped task inputs only—never controller kubeconfigs, operator tokens, signing keys, or shared admin creds. Rate-limit and audit controllers so worker crashes/kills leave control planes unharmed.

### Step 5 — Enforce PodSpec and Namespace Policies

Apply PSA `Restricted` (version-pinned) or equivalent policies. Require sandbox `RuntimeClass`, exact allowed `ServiceAccount`, no privileged/host namespaces/`hostPath`/sockets, and strict resource caps. Inspect webhook-injected sidecars, `initContainers`, and controller Pod templates. For security-critical webhooks, engineer HA and fail-closed settings deliberately.

### Step 6 — Issue Minimal Identities

Dedicate an isolated `ServiceAccount` with zero `ClusterRoleBinding`s or default Secret reads. Set `automountServiceAccountToken: false` unless API access is strictly required. For cloud APIs, issue short-lived, per-task scoped IAM creds while blocking unintended node metadata access.

### Step 7 — Lock Down Network and Data Flows

Deploy CNI-enforced ingress/egress `NetworkPolicy`; verify DNS, API server, metadata endpoints, node-local agents, and NAT paths empirically. Use authenticated proxies/allowlists for required package downloads. Bound `stdout`/`stderr`/artifact uploads and lock tenant ownership. **Never assume L3/L4 rules alone stop all data exfiltration.**

### Step 8 — Bound CPU, RAM, Disk, PIDs, and Run Times

Set requests/limits, namespace `ResourceQuota`, `LimitRange`, max concurrency, max task duration, log/file caps, admission rate limits, and autoscaler budgets. On Jobs, enforce `activeDeadlineSeconds`, `backoffLimit`, and cleanup. Track node pressure, queue backlogs, storage IOPS, and cloud spend.

### Step 9 — Govern Supply Chains and Patch Nodes/Runtimes

Track OS/kernel patches, CRI/runtime releases, sandbox guest kernels/monitors, CNI/CSI versions, container images, and proxies. Pin digests, validate provenance/signatures, scan CVEs, and test rollouts/rollbacks. Remember build-time image scans never replace runtime sandboxing for arbitrary code.

### Step 10 — Run Positive and Negative Policy Tests

Confirm a hardened **harmless** Pod schedules cleanly while a non-Restricted manifest fails **server-side dry-run**. Verify fail-closed rejection on bad `RuntimeClass`, mismatched namespace `PodSpec`, wrong `ServiceAccount`, quota exhaustion, and egress probes. Never run live exploit/escape PoCs on shared clusters.

### Step 11 — Wire Telemetry, Monitoring, and Incident Drills

Alert on Pod admission rejections, unexpected privileged/`hostPath` specs, `RuntimeClass` mismatches, node pressure, unexpected egress flows, abnormal SA token use, and leaked secrets. Drill node quarantine, credential rotation, pool isolation, node reprovisioning, and artifact cleanup with clear owners.

### Step 12 — Sign Off and Re-Review on Every Infrastructure Shift

Document security sign-offs covering **threat models, runtime/cluster topology, enforcement proof, permission matrices, test results, runbooks, and residual risks**. Re-evaluate on Kubernetes upgrades, CNI/CSI shifts, runtime handler updates, OS/kernel bumps, new node pools, feature gates, IdP/IAM changes, or GPU/device passthrough additions. Never carry stale approvals forward across architectural shifts.

### 22.1. Signals to Monitor

| Category | Signal / Metric | Operational Question |
| --- | --- | --- |
| Admission | PSA violations/denials, webhook uptime | Are non-compliant Pods truly blocked? |
| Runtime | `RuntimeClass` breakdown, sandbox boot errors | Do untrusted Pods land on the right handler and nodes? |
| Pod security | `privileged`, `hostPath`/`hostNetwork`/`hostPID`, extra caps | Any drift or unexpected exceptions? |
| Identity | SA token automounts, RBAC grants, token usage | Any lingering creds or broadened roles? |
| Network | Egress flows, DNS/metadata probes, denies | Where are sandboxes trying to connect? |
| Host | Kernel/runtime patch age, CNI/CSI health, node anomalies | Has shared-host trust eroded? |
| Resources | `OOMKilled`, `Evicted`, disk pressure, Pod counts, API QPS | Any noisy-neighbor or DoS risk? |
| Data | Artifact byte volume, `stdout`/`stderr` size, secret-scan hits | Is sensitive data leaking through outputs? |
| Lifecycle | Job deadlines, orphaned Pods/PVCs/VMs, node reuse | Any leftover state after task completion? |
| Tenant | Cross-tenant access checks, isolation violations | Any cross-tenant boundary breaches? |
| Cloud | Node IAM role activity, anomalous account API calls | Is impact escaping the Kubernetes cluster? |
| Cost | Node/VM hours, storage, egress billing | Any runaway loops or missing quotas? |

## 23. Self-Check Questions

**1. Do standard Linux containers carry their own dedicated kernel like VMs?**  
No. Containers on the same Linux node share the host kernel, separated via namespaces, cgroups, LSMs, seccomp, and runtime configs.

**2. Do CPU/memory limits prevent a Pod from reading a mounted Secret?**  
No. Limits manage resource availability; file and identity permissions require separate controls.

**3. Does `runAsNonRoot: true` prove container escapes are impossible?**  
No. It lowers process privilege without replacing kernel/runtime isolation, seccomp, admission, or node patching.

**4. What do `allowPrivilegeEscalation: false` and `capabilities.drop: ["ALL"]` do?**  
They block Linux exec-based privilege escalation and drop default capabilities—without locking down networking or mounted tokens.

**5. Is `seccompProfile: RuntimeDefault` identical on every container runtime?**  
No. Profile contents and enforcement vary by runtime and node; verify the live CRI implementation and OS support.

**6. Do AppArmor/SELinux and seccomp perform the same job?**  
Not entirely. Seccomp filters system calls; AppArmor/SELinux enforce label/profile-based Mandatory Access Control.

**7. Do containers inside the same Pod share a network namespace?**  
Typically yes. They share one Pod IP and can reach each other over `localhost` per stack/app setup.

**8. Should untrusted user code run as a sidecar beside a Secret-holding app?**  
No when strict tenant isolation is required. Pods share too many primitives to rival two VMs.

**9. Why is `privileged: true` so dangerous for untrusted code?**  
It exposes broad kernel/host/device capabilities and weakens default container confinement, dramatically expanding blast radius.

**10. Is `hostPath: /` appropriate for sandbox temporary storage?**  
No. It mounts the node root filesystem and risks host control/data theft; use bounded ephemeral storage instead.

**11. What risk arises from mounting a container runtime socket into build Pods?**  
Attackers gain access to the runtime control API across host/sibling containers; use isolated builders/runners instead.

**12. Does `hostNetwork: true` affect `NetworkPolicy`?**  
Yes. Host-networked traffic behaves differently under CNIs and lacks standard Pod network isolation guarantees.

**13. If a Pod has a RoleBinding yet sets `automountServiceAccountToken: false`, does its RBAC vanish?**  
No. The RBAC binding stays active; only auto-mounting the default token stops. Explicit projected tokens still inherit those grants.

**14. Does zero Kubernetes RBAC mean a Pod holds zero cloud credentials?**  
No. Workload identity federation, node IMDS, IAM roles, and app credentials provide separate paths.

**15. Can a user allowed to create Pods choose a high-privilege `ServiceAccount`?**  
Yes unless admission/trust boundaries stop them; standard RBAC lacks a standalone "may use this SA" Pod check.

**16. Are mounted Secrets safe from untrusted code running inside the same container?**  
No. Any process permitted by file modes can read mounted Secrets directly without API `get secrets` RBAC.

**17. Does PSA `enforce=restricted` encrypt Pod network traffic?**  
No. PSA evaluates Pod fields; encryption, authn, and traffic isolation rely on other mechanisms.

**18. Does PSA `Restricted` automatically run containers inside gVisor or Kata?**  
No. `RuntimeClass` and CRI handlers must be installed on nodes and enforced separately.

**19. Does creating a `RuntimeClass` resource auto-install the runtime handler on nodes?**  
No. Platform engineers must install and manage handlers on worker nodes first.

**20. Are taints/tolerations alone enough to stop tenants from landing on production nodes?**  
No if tenants can edit tolerations/`PodSpec`; enforce placement via admission and lock node/namespace labels.

**21. Do dedicated nodes isolate the Kubernetes API and control plane?**  
No. Workloads can still share the API server, RBAC plane, cloud account, and VPC; separate clusters/accounts when threat models require it.

**22. Does a default-deny `NetworkPolicy` guarantee zero data exfiltration?**  
No. Check CNI enforcement, `hostNetwork`, NAT/metadata paths, additive allow rules, and `stdout`/artifact upload channels.

**23. Does `readOnlyRootFilesystem: true` force mounted PVCs and Secrets to become read-only?**  
No. It locks only the container rootfs; mounted volumes follow their own mount flags and permissions.

**24. Does `emptyDir` survive Pod deletion?**  
Not like persistent PVCs; `emptyDir` follows Pod lifetime, though exported logs and uploaded artifacts outlive it.

**25. Does `Job.spec.activeDeadlineSeconds` wipe or reprovision the underlying node?**  
No. It bounds Job/Pod execution lifetime in Kubernetes without sanitizing host state or VM disks.

**26. What does `kubectl apply --dry-run=server` check on a non-PSA-compliant manifest?**  
Tests API validation and admission without persisting the Pod; it neither boots containers nor tests runtime escapes.

**27. Why isn't `kubectl get pod -o yaml` complete proof of seccomp/sandbox enforcement?**  
It reflects the stored API `PodSpec`; actual enforcement depends on kubelet, CRI runtime, kernel, and LSMs—verify via runtime telemetry.

**28. If an image is signed and CVE-clean, is arbitrary user code run inside its interpreter safe?**  
No. Clean build provenance never sanitizes untrusted runtime scripts; sandbox execution itself.

**29. Is `kubectl delete pod` enough to resolve a suspected node compromise?**  
No. Contain the node, audit/rotate credentials, reprovision cleanly from trusted images, and inspect sibling workloads.

**30. Why isolate untrusted PR CI runners away from release signers?**  
To keep unreviewed PR scripts away from signing keys, registry push creds, prod kubeconfigs, and trusted caches.

**31. Can RBAC `resourceNames` or `NetworkPolicy` filter Linux syscalls?**  
No. Syscall filtering belongs to seccomp, runtimes, and OS security modules.

**32. Can PDBs or Deployment replicas protect tenant data from hostile code?**  
No. Those control availability and scheduling, not container isolation or data authorization.

**33. Why audit `initContainers` and injected sidecars?**  
They run inside the same shared Pod boundary with their own images, capabilities, mounts, and network access.

**34. When should teams adopt dedicated clusters or separate cloud accounts?**  
When adversarial risk, compliance mandates, or shared control-plane/cloud blast radius cannot be safely mitigated on shared clusters.

**35. Must a completed security review explicitly state residual risks?**  
Yes. No runtime or policy drives risk to zero; document owners, assumptions, evidence, and review cadences.

## 24. Chapter-End Checklist and References

| Area to Verify | Checkpoints / Evidence |
| --- | --- |
| Threat definition | Who controls code/image/`PodSpec`, and which assets require protection? |
| Container boundary | Linux namespaces/cgroups, non-root, no escalation, dropped capabilities |
| Syscalls / MAC | `seccompProfile: RuntimeDefault`, AppArmor/SELinux per node/profile |
| RootFS | `readOnlyRootFilesystem: true` and tight bounded writable mounts if needed |
| Host access | Zero `privileged`, `hostPath`, `hostPID`/`IPC`/`Network`, runtime sockets, broad devices |
| Pod sharing | Inspect all app/init/sidecar containers, `localhost`, shared volumes/PIDs |
| Identity | Dedicated `ServiceAccount`, `automountServiceAccountToken: false` when unneeded |
| API access | Least-privilege RBAC, zero broad `ClusterRoleBinding`s |
| Cloud | Block unintended metadata, instance role, or production credential exposure |
| Network | CNI-enforced `NetworkPolicy`, clear egress/DNS/metadata/proxy rules |
| Pod Security | PSA `enforce`/`warn`/`audit`, pinned versions, and audited exemptions |
| Custom admission | Enforce `runtimeClassName`, `ServiceAccount`, approved images, node placement |
| Runtime sandbox | Real CRI `RuntimeClass` handler active, monitored, and fail-closed |
| Node placement | Sandbox pool, platform-owned labels/taints, zero co-location with sensitive apps |
| Cluster isolation | Dedicated cluster/account evaluated for high-risk multi-tenancy |
| Resource bounds | CPU/memory/ephemeral limits, quotas, PIDs, network rate/egress caps |
| Execution lifetime | `activeDeadlineSeconds`, concurrency bounds, clean cancellation/teardown |
| Supply chain | Provenance, digest pinning, signatures/scans, patched kernels/runtimes/plugins |
| Data flows | Validated inputs; capped logs/artifacts with retention and tenant ACLs |
| Storage | No cross-tenant PVC sharing; verified reclaim/wipe workflows |
| Testing | Server dry-run allow/deny tests; zero exploit PoCs on production |
| Monitoring | Admission denials, runtime alerts, node health, flow logs, API audits |
| Incident response | Credential rotation, node containment/re-imaging, forensic preservation |
| Governance | Named owners, documented assumptions, residual risk, review cadence |

Official references (verify against your **live Kubernetes version, OS, CNI, CRI/runtime, and platform setup**):

- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline, Restricted, host namespaces/capabilities/seccomp.
- [Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — namespace `enforce`/`warn`/`audit` setup and checks.
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — admission modes and policy versioning.
- [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, filesystem, seccomp, and user namespaces.
- [Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — `RuntimeClass` API, handlers, overhead, and scheduling.
- [Seccomp in Kubernetes](https://kubernetes.io/docs/tutorials/security/seccomp/) — syscall filtering and profile behavior.
- [AppArmor in Kubernetes](https://kubernetes.io/docs/tutorials/security/apparmor/) — AppArmor concepts and rollout notes.
- [Multi-Tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — shared clusters, namespaces, node isolation, and threat boundaries.
- [Application Security Checklist](https://kubernetes.io/docs/concepts/security/application-security-checklist/) — workload hardening guidance.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod network isolation and CNI requirements.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — `ServiceAccount` API permissions and resource/subresource scopes.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod workload identity and token lifecycle.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace-level resource bounds.
- [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) — deadlines, retries, and lifecycle controls.
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — field-level CEL rules beyond PSA.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — recording API identities/operations for investigations.
- [gVisor Documentation](https://gvisor.dev/docs/) — syscall interception and runtime compatibility.
- [Kata Containers](https://katacontainers.io/) — VM-backed sandboxed containers and platform setup.

**Conclusion:** When running untrusted code, the right question is never *"Did we add `securityContext` to the Pod?"*—it is ***"Which resources can attacker-controlled code touch, across which trust boundaries, and how do we verify every guardrail is enforced live?"*** Standard containers share the node kernel; co-located containers inside one Pod share core resources; nodes host runtimes, kubelets, plugins, and credentials; clusters and cloud accounts hold distinct identity, network, and data domains. **PSA `Restricted`, non-root, seccomp, dropped capabilities, RBAC, `NetworkPolicy`, and quotas** form vital defenses, yet never turn standard containers into VMs. Adversarial execution demands evaluating **sandbox runtimes/VMs, dedicated nodes, or separate clusters/accounts**, tightly governing data/artifact pipelines and execution lifetimes. Production sign-off requires **verifiable evidence across admission, runtime, node placement, API grants, egress, storage, and incident runbooks**, alongside explicit acceptance of residual risks.
