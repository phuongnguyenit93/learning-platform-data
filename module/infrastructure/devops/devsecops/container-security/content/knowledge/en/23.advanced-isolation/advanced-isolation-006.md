# Trade-offs Between Isolation, Performance, and Compatibility

> **Chapter:** Advanced Isolation  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security does not stop at image design, SBOMs, vulnerability scanning, signatures, or registries. When running workloads on Docker/Kubernetes, architects must also decide **which runtime isolation level suffices for the threat model** while meeting latency, resource density, I/O, syscall demands, operational tooling, and application compatibility. This lesson focuses on making evidence-based decisions rather than assuming "the strongest sandbox is always best."

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **isolation boundaries**, threat models, trust domains, and assurance levels across standard containers, user namespaces/rootless, syscall sandboxes, microVMs, and dedicated VMs/clusters.
2. Analyze trade-offs between **isolation**, **performance** (startup, CPU, memory, syscalls, I/O, network, density), and **compatibility** (kernel features, devices, CSI, eBPF, ptrace, GPUs, architectures, runtime tools).
3. Explain the roles of Linux namespaces/cgroups, capabilities, seccomp, AppArmor/SELinux, `userns-remap`, and runtimes such as **gVisor** and **Kata Containers** without describing them as absolute guarantees.
4. Use Kubernetes `RuntimeClass` properly: mapping to CRI runtime handlers already installed on nodes, scheduling, and Pod overhead; knowing that creating a RuntimeClass object **does not install a sandbox**.
5. Build a runtime selection matrix for frontends, CI running untrusted code, sensitive data processing, GPU inference, node agents, and multi-tenant workloads.
6. Measure and compare **positive/negative security tests, functional compatibility, p50/p95/p99, cold start, steady-state CPU/memory/I/O, cost, and operability** using a repeatable controlled methodology.
7. Practice with Docker/Kubernetes sandboxes, demonstrating the limits of configuration checks and missing handlers while avoiding access to real host resources/credentials.
8. Build checklists and rollout plans with canarying, rollback, monitoring, and response when a sandbox misses SLOs or isolation is suspected broken.

**Safety limits:** All cluster creation/deletion operations apply strictly to `kind` clusters created by the learner. Checks on existing clusters are **read-only** unless approved by the platform team. Do not enable `privileged`, mount Docker/containerd sockets, mount hostPaths holding real data, install runtimes/kernel modules, or edit production nodes to test. This lesson does not teach exploiting container escapes; security validation uses configuration checks and harmless negative tests.

## 1. Advanced Isolation Is an Adversary-Driven Design Decision

Linux containers normally share the node's kernel. Namespaces isolate visible spaces such as mount, PID, network, IPC, and UTS; cgroups limit/account for resources; capabilities, seccomp, and Linux Security Modules (LSM) restrict privileges and actions. They provide important isolation, yet **do not turn a container into a VM with its own kernel**.

When a Pod is compromised via RCE, an attacker can look for paths to:

- The API server via an exposed ServiceAccount token, or cloud APIs via node metadata/credentials.
- Data within the same Pod or mounted volumes, even when the runtime is sandboxed.
- The node kernel, runtime, kubelet, or CNI/CSI/host APIs if flaws or excessive privileges exist.
- Co-resident Pods or peers in the same trust domain via networking or backend storage.

Advanced solutions can increase separation between workload processes and the host kernel—for example, **intercepting/emulating system calls** or **placing guest workloads inside a separate kernel/VM**. Nevertheless, nodes, control planes, schedulers, cloud IAM, storage, and operations still form shared surfaces.

### 1.1. Threat Model Questions to Answer Before Comparing Products

| Question | Examples | Decision impacted |
| --- | --- | --- |
| **Who is the adversary?** | External attacker post-RCE; tenant actively running arbitrary code; insider; cluster-admin | Must kernel, node, or control plane be separated? |
| **What assets need protection?** | Secrets, signing keys, PII, host kernel, co-located workloads | How must IAM, storage mounts, and kernel attack surface be limited? |
| **What is the entry point?** | Web upload, untrusted CI/PR, notebook, plugin, dependency | Runtime boundary matched to attacker agency |
| **What privileges already exist?** | Non-root app, Pod capabilities, hostPath, Kubernetes `create pods` | Can the runtime be bypassed via overly broad host/cloud rights? |
| **What risk is acceptable?** | Cross-tenant escape, data loss, downtime, latency spikes | Appropriate isolation level and investment |
| **What are the operational needs?** | Scale-to-zero, GPUs, high I/O, tracing/eBPF, debugging | Which runtimes are compatible, supported, and observable? |

**Example:** An internal backend processing data solely from authenticated APIs has a different threat model from a CI runner executing code from unreviewed pull requests. The goal is not "put both on Kata by default," but to design **defense-in-depth matched to risk**.

### 1.2. Boundaries That Must Not Be Conflated

~~~mermaid
flowchart TB
    TENANT["User / tenant / untrusted code"] --> APP["Application process"]
    APP --> C["Container<br/>namespaces + cgroups + seccomp/LSM"]
    C -->|standard runtime| HK["Host Linux kernel"]
    C -->|gVisor per config| S["Syscall interception sandbox<br/>user-space kernel components"]
    C -->|Kata per config| V["Guest VM + guest kernel<br/>VMM / hypervisor boundary"]
    S --> HK
    V --> HK
    HK --> NODE["Node kubelet / CNI / CSI / cloud IAM"]
    NODE --> K8S["Kubernetes cluster / control plane"]
~~~

**Conceptual** diagram, not a depiction of exact syscall paths across every gVisor/Kata version. Networking, filesystem, VMM, and sandbox setups vary. At the cluster level, Node IAM, storage, and the control plane still require separate governance.

## 2. Runtime Options and Kernel-Sharing Levels

### 2.1. OCI Containers Using Standard Linux Runtimes

With standard Docker/containerd/CRI-O setups, containers run as processes on the **host kernel**—for example via `runc`, a common OCI runtime. Pod/container creation usually follows a direct startup path and integrates cleanly with many filesystems, networks, profilers, and drivers.

**Strengths:** broad compatibility with Linux apps; relatively low additional runtime overhead; familiar tooling; typically strong Pod density.

**Limitations:** guest processes sit closer to the host kernel than an independent guest VM; kernel vulnerabilities, privileged host settings, runtime sockets, or hostPath mounts increase risk. Do not rely solely on namespaces/cgroups to separate adversarial tenants.

### 2.2. User Namespaces and Rootless Containers

**User namespaces** map UIDs/GIDs inside the namespace to different UIDs/GIDs on the host; UID 0 inside the namespace does not have to be host UID 0. **Rootless runtimes** run the daemon/runtime as a user lacking host root privileges in supported configurations. The two concepts are related yet **not identical**:

- Rootless may use user namespaces plus supporting network/storage helpers.
- `userns-remap` on the Docker daemon may still run the daemon as host root while remapping container UIDs.
- Kubernetes Pod user namespaces (where version/runtime/cluster support exists) have their own configuration, prerequisites, and limits.
- Verify `uid_map`, mount ownership, subordinate UID/GID ranges, kernel, volume drivers, and toolchains.

**Benefits:** reduces the impact of many container UID 0 scenarios against the host, supporting least privilege.

**Insufficient when:** an adversary exploits kernel bugs, the runtime holds host privileges, mounts exceed scope, or a boundary is needed against actively malicious tenants. User namespaces **do not create a separate kernel**.

### 2.3. gVisor: Syscall Interception Layer

`gVisor` provides a sandbox runtime (such as `runsc`) with a user-space layer handling syscalls/kernel interfaces to reduce direct exposure of the host kernel to the application. It generally integrates with Docker/containerd/Kubernetes once installed on nodes with a properly configured CRI runtime handler.

**Strengths:** increases isolation across many syscall/kernel interactions compared to default Linux containers; well suited for executing low-trust code in tested environments.

**Trade-offs:** certain syscalls, filesystem semantics, networking features, tracing/debugging, or I/O patterns behave differently; overhead depends on workload, runtime implementation, platform, and version. **Do not** conclude gVisor is slower on every measurement or compatible with every Linux app.

### 2.4. Kata Containers / MicroVMs: Separate Guest Kernel

`Kata Containers` pairs container/Kubernetes interfaces with a guest sandbox typically running behind a VM/hypervisor boundary and guest kernel; the host does not directly service every application syscall as in standard container runtimes. Deployments may use different hypervisors and VM designs by version/platform.

**Strengths:** a kernel/VM boundary can fit low-trust multi-tenancy or higher isolation mandates on shared nodes. Pods may be wrapped in a sandbox/VM per runtime config, so verify exact isolation granularity in your deployment.

**Trade-offs:** boot/guest memory baselines, virtualization requirements, VMM lifecycles, networking/storage/virtio/CSI integration, monitoring, device passthrough, and debugging can be more complex. **Never** assume microVMs are escape-proof or exempt from guest kernel/VMM patching.

### 2.5. Full VMs, Dedicated Nodes, Dedicated Clusters/Accounts

A standalone VM provides a guest kernel and hypervisor boundary, plus flexibility over OS/kernel per machine. When admin/control-plane/cloud-identity separation is needed, **dedicated clusters/accounts/projects** reduce blast radius better than merely changing `RuntimeClass` within one cluster.

**Do not equate:** a dedicated node pool can still share the Kubernetes control plane, CSI, CNI, registry, IAM, and platform admins; separate VMs can still share cloud accounts/keys; both still need identity, network, storage, audit, and patching controls.

### 2.6. Confidential Computing and TEEs

Confidential Containers/TEEs aim to protect **data in use** from certain infrastructure layers per threat model and attestation, yet do not guarantee an app has no bugs, cannot leak secrets over APIs, or is immune to workload misconfigurations. Hardware support, attestation, key release, trust chains, and threat models vary widely across providers.

Adopt this technology only when data must be protected from defined infrastructure actors with evaluated **attestation + key management + lifecycle** workflows. It is not a general replacement for Pod Security Admission or runtime sandboxes.

## 3. Qualitative Comparison Table: No Runtime "Wins Everything"

| Model | Kernel surface shared with workload | Startup/memory cost | Compatibility & tooling | When appropriate |
| --- | --- | --- | --- | --- |
| Hardened Linux container | Process uses host kernel; seccomp/LSM constrain behavior | Usually minimal extra overhead | Usually very broad | Hardened workloads in the same trust domain |
| Userns/rootless | Still host kernel; host identity rights remapped/reduced | Usually moderate, depends on storage/network | May hit privileged ports, file owners, overlay/volumes | Reducing container build/runtime privileges |
| gVisor-like sandbox | Many syscalls pass through sandbox layer before host | Depends on syscalls/I/O and version | Needs smoke/compat tests; debugger/metrics differ | Untrusted code with verified compatibility |
| Kata/microVM-like | Guest kernel + hypervisor boundary when configured | Guest startup/memory and I/O can increase | Depends on KVM/virtualization, guest/virtio, CSI, devices | Multi-tenant untrusted jobs needing kernel separation |
| Dedicated VM | Separate guest kernel per VM | Depends on image/VM startup, density, autoscaling | Flexible kernel/OS, heavier management | Distinct isolation/OS or high trust separation |
| Dedicated cluster/account | Runtime unchanged, yet cuts shared control plane/IAM | Higher operational overhead | Familiar orchestration, multiplied across clusters | Trust domain/admin/compliance separation needed |

This is a **directional comparison, not a numerical benchmark**. Claims like "Kata is always X times slower," "gVisor is always faster than microVMs," or "microVMs are always safer than any other setup" are invalid without conditions. Results vary sharply by CPU architecture, kernel, storage, networking, runtime release, workload profile, and security policy.

### 3.1. Separate Three Evaluation Dimensions

- **Isolation/security:** At which boundary are adversaries stopped; what host syscall/kernel exposure, identity/credential access, and host mounts exist?
- **Performance:** Does it meet p95/p99 SLOs, startup SLOs, throughput, CPU/memory/IO, and density under realistic load?
- **Compatibility/operations:** Does the workload run accurately, remain observable/debuggable, upgrade cleanly, and retain CSI/CNI/GPU/arch support and incident handling?

Designs optimizing only one axis typically fail on the other two.

## 4. Performance Trade-Offs: Benchmark Real Workloads Rather Than Runtime Names

### 4.1. Cold Start vs. Warm Start

Startup can encompass image pulling, unpacking, sandbox creation, guest boot, network provisioning, filesystem setup, app init, and readiness. Separate them:

~~~text
Pod creation request
    → scheduler placement
    → image pull / image cache
    → runtime sandbox creation
    → container process start
    → app ready
    → first successful request
~~~

Comparing a default Pod with a warm image cache against a sandboxed Pod pulling a fresh image **cannot attribute the entire delta to the runtime**. For autoscaling/scale-to-zero, **p95/p99 cold start** can matter more than steady-state execution.

### 4.2. CPU, Memory, and Syscall-Heavy Workloads

- **CPU-bound compute:** measure requests/jobs per second and CPU time; overhead varies with the ratio of syscalls vs. user-space compute.
- **Syscall-heavy:** measure metadata operations, process spawning, small-file I/O, and socket ops; syscall interception/emulation can add markedly different overhead than compute-bound work.
- **Memory:** measure app RSS/working set, guest kernel/VMM overhead, shared page caches, memory pressure, and OOMs; watch Pod overhead/scheduler accounting.
- **Density:** how many Pods/tenants can run while meeting p95 latency, memory, CPU, and resource limits — not just "Pod Running."
- **Network:** measure TCP throughput, request latency, DNS/service discovery, connection churn, CNI path, overlay/encryption, and egress controls.
- **Storage:** test read/write bandwidth, fsync, small random I/O, CSI/PVC volumes, inode metadata, tmpfs, overlay filesystems, and SELinux labels.

### 4.3. Conclusions Require Measurement Conditions

A valid finding:

> "On node class X, kernel Y, containerd/runtime version Z, 8 replicas, warm image cache, over a 30-minute test, sandbox A showed higher p95 response latency than baseline on an open/stat-heavy workload, while still meeting the 200 ms SLO."

An unsupported claim:

> "Sandbox A is 20% slower than Linux containers in all cases."

Never apply percentage benchmarks from another blog or lab to production workloads without reproducing the conditions and methodology.

## 5. Compatibility Matrix: More Than Whether the App "Starts"

A container starting successfully does not prove it behaves correctly inside a sandbox. Test **the entire lifecycle**, including scaling, restarts, debugging, persistent mounts, and kernel/runtime upgrades.

| Capability | Test question | Why it matters |
| --- | --- | --- |
| Linux syscall/ABI | Which syscalls, flags, and kernel interfaces does the app actually use? | User-space kernel sandboxes may support different semantics |
| Fork/exec/processes | Does it spawn many processes, signals, shared memory, IPC, `ptrace`? | CI/compilers/debuggers have distinctive profiles |
| Filesystem | Does it rely on `overlayfs`, mmap, symlinks, locks, `inotify`, xattrs, sparse files? | Build systems and DBs depend on exact semantics |
| Volume/CSI | Are RWX/RWO PVCs, `fsGroup`, readOnly mounts, NFS/FUSE supported? | I/O and data access permissions must hold |
| Networking | TCP/UDP, DNS, IPv6, service mesh, NetworkPolicy, `hostNetwork`, MTU? | Sandboxes can alter network paths/stacks per runtime |
| Kernel tools | Are eBPF, perf, `ptrace`, `strace`, procfs/sysfs usable? | Tracing/monitoring may be constrained |
| Devices | Can GPU/NVIDIA, VFIO, RDMA, USB, accelerators be passed through? | AI/HPC workloads may be incompatible |
| Image/OS | OCI image layers, amd64/arm64 arch, glibc/musl, rootfs? | Guest kernels/sandboxes can impose constraints |
| SecurityContext | Seccomp, AppArmor, SELinux, `privileged`, capabilities, userns? | Settings vary in meaning and enforcement across sandboxes |
| Identity | ServiceAccount tokens, cloud metadata, workload federation, attestation? | Runtime isolation does not replace IAM |
| Observability | CPU/memory attribution, logs, audits, eBPF/EDR visibility? | Guest/VMM metrics differ from app container metrics |
| Lifecycle | Startup/shutdown, graceful termination, probes, upgrades, drains? | Lifecycle bugs break rollouts/HA |
| Operations | Core dumps, live debugging, profilers, `exec`, snapshots, incident forensics? | SREs must still investigate incidents |

### 5.1. Workloads Requiring Special Smoke Tests

**Build/CI:** in-sandbox container builds, namespaces/mounts, `fuse-overlayfs`, file xattrs, large caches, tar/unpack, compiler subprocesses, and artifact permissions. Never mount the host Docker socket to work around missing features.

**Databases and stateful services:** fsync/durability, page caching, file locking, CSI/NFS latency, recovery after OOM/node loss, PVC attach/detach, permissions, and backups. High throughput means nothing if durable write semantics break.

**GPU/ML:** device passthrough, NVIDIA runtime/driver stack, `/dev` nodes, CUDA dependencies, host driver versions, memory accounting, and device isolation; microVMs may need specialized passthrough/virtio or lack support on the current platform.

**Observability/security agents:** agents requiring eBPF, perf, `hostPID`, `hostPath`, kernel probes, or sockets; never grant these in app pools. Typically run dedicated node agents with audited admission exemptions rather than sandboxing them and stripping protections to make them work.

**Service mesh:** sidecar injection, iptables/eBPF/CNI hooks, mTLS, DNS, liveness/readiness, and network loopback. Measure end-to-end latency because every request traverses both proxies and the runtime network path.

### 5.2. Mismatches Between Kernel ABI and "Linux Compatibility"

An application built for Linux is not guaranteed to behave identically across every runtime. The kernel ABI includes subtle syscall, procfs, socket-option, and file-behavior semantics; sandboxes strive for compatibility yet do not necessarily emulate every feature or extension. Document:

1. Which APIs/syscalls are needed and whether lower-privilege workarounds exist.
2. Which functions must run on a specific host kernel or VM.
3. Whether those adjustments remain safe across upgrades.
4. If enabling `privileged`/`hostPath` is needed to fix incompatibility, whether the **sandbox** decision still satisfies the threat model.

### 5.3. "Incompatible" Can Be the Right Answer

Never weaken seccomp, disable AppArmor, add `CAP_SYS_ADMIN`, or mount a runtime socket merely to make a benchmark PASS. If a workaround breaks expected defenses, the valid options are **changing tools, splitting workloads, picking another runtime, or using dedicated nodes/clusters**, then updating the security decision.

## 6. Kubernetes RuntimeClass: Choosing Runtimes Properly

`RuntimeClass` is a **cluster-scoped** Kubernetes resource. A Pod sets `spec.runtimeClassName` to select the CRI handler configured on supporting nodes.

~~~mermaid
flowchart LR
    P["Pod: runtimeClassName"] --> RC["RuntimeClass object"]
    RC --> H["handler: CRI runtime handler"]
    H --> N{"Does node have handler installed?"}
    N -->|Yes and compatible| S["Create sandbox / start Pod"]
    N -->|No| E["Sandbox creation fails<br/>Pod not Ready"]
    RC --> SCH["scheduling nodeSelector<br/>+ tolerations"]
    SCH --> N
~~~

**Key points to remember:**

- `RuntimeClass` merely **references** a handler; creating a RuntimeClass **does not** install gVisor, Kata, KVM, or configure containerd/CRI-O.
- `metadata.name` is what the Pod specifies; `handler` must match the runtime handler name configured in CRI on the node.
- `scheduling.nodeSelector` and `scheduling.tolerations` select properly prepared nodes; they do not independently attest node security.
- `overhead.podFixed` declares estimated runtime overhead for the sandbox class so the scheduler/resource accounting can factor it in where supported. **Values must be measured for your actual runtime/node class**; never use example numbers as real benchmarks.
- A Pod omitting `runtimeClassName` uses the cluster's default handler; never assume "missing `runtimeClassName`" means strong sandboxing.

### 6.1. Illustrative Production Configuration Template

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed-isolation
handler: kata-qemu
overhead:
  podFixed:
    cpu: "100m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    isolation.example.com/runtime-handler: kata-qemu
  tolerations:
    - key: isolation
      operator: Equal
      value: kata
      effect: NoSchedule
~~~

**Do not apply this template to a live cluster.** `kata-qemu` is an **illustrative handler name** that works only if CRI actually configures that exact handler. Labels and taints `isolation.example.com/...` are org-specific and not automatically protected. `100m/128Mi` are **quantitative placeholders for learning syntax** and must be replaced with measured figures; never apply by default.

Pod using the RuntimeClass:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-sandboxed-worker
  namespace: approved-sandbox
spec:
  runtimeClassName: sandboxed-isolation
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
~~~

**Not a complete deployment recipe:** namespace must exist; handler/nodes must be installed/ready; image tags must pin digests per production policy; Pod overhead, requests, quotas, and admission may vary by setup. `RuntimeClass` does not determine each tenant's trust tier; **admission governance** is required.

### 6.2. Why RuntimeClass Is Not an Authorization Policy

If any actor authorized to create Pods can freely choose `runtimeClassName`, a user can evade sandboxing when the default class is `runc`, or request an unapproved runtime. Kubernetes does not infer business trust tiers from Pod/namespace names; admission must allow/deny choices by namespace, workload identity, image provenance, and taint/node-pool policy.

Conceptual policy logic — **not directly applicable CEL**:

~~~text
IF workload.classification == "untrusted":
  REQUIRE spec.runtimeClassName in approvedSandboxRuntimeClasses
  REQUIRE node pool meets sandbox provenance and patch requirements
  DENY privileged, hostPID, hostIPC, hostNetwork, hostPath, device/socket mounts
  DENY unapproved changes to runtimeClassName or scheduler selection
ELSE:
  APPLY namespace/container hardening baseline

REQUIRE runtime class and handler availability before rollout
REQUIRE negative test for forbidden runtimeClassName omission
AUDIT runtimeClass/node/CRI changes
~~~

### 6.3. Node Scheduling and Pool Trust Are Two Separate Layers

RuntimeClass scheduling directs Pods to nodes with matching labels/taints, yet:

- Ordinary node labels can be modified by sufficiently privileged actors; trusted labels require Node authorizer/NodeRestriction checks and protected label issuers.
- `nodeSelector`, hard `nodeAffinity`, and tolerations play **distinct roles**: selectors mandate placement; tolerations merely permit overcoming taints.
- Picking the right node does not prove guest/VMM binaries are verified, kernels are patched, or attestation succeeded.
- If a RuntimeClass targets a sandbox installed on only a few nodes, the autoscaler must provision nodes **with the same handler and assurance level**.
- If no properly configured node exists, sensitive workloads should stay **Pending/fail closed** rather than silently dropping to a weaker default handler.

## 7. Isolation Does Not Replace Kubernetes and Cloud Controls

Sandbox runtimes still receive data and credentials via platform-provisioned APIs/volumes:

| Layer still requiring control | Why sandboxing alone is insufficient |
| --- | --- |
| ServiceAccount/RBAC | A Pod suffering RCE can still use valid tokens to call RBAC-permitted APIs |
| Cloud workload identity | The app can still assume roles and call KMS/storage within its policy |
| Node cloud IAM/metadata | Metadata endpoints or node creds can enable escalation unless isolated |
| Secret/CSI volumes | Validly mounted data can still be read and exfiltrated |
| NetworkPolicy | Sandboxes do not replace egress/ingress controls, DNS, and mTLS/app auth |
| Image signing/SBOM | Sandboxes do not prove an image is untampered, vulnerability-free, or from a trusted build |
| Pod Security Admission | Privileged/host access must remain blocked even inside a sandbox runtime |
| Node/kernel/VMM patching | Host, guest kernel, VMM, CRI, and CNI/CSI all have CVE lifecycles |
| Audit/incident response | Runtime isolation does not automatically capture full API/cloud/host forensics |

### 7.1. Do Not Confuse Image Isolation with Runtime Isolation

A container image is a distributed filesystem/configuration bundle; VM images/guest kernels and sandbox runtimes are **separate** components requiring provenance and patch policies. Verifying an OCI image signature does not verify VMM binaries, guest kernels, or the node OS. A workload inside a microVM can still execute malicious code *inside* that microVM.

### 7.2. Do Not Confuse Tenant Isolation with Data Authorization

Even when two tenants run in separate microVMs, they can still access the same bucket, PVC, database, or IAM role due to misconfiguration. Compute boundaries do not replace data ownership and authorization. Conversely, segregated data permissions alone do not secure a shared kernel against kernel attacks.

### 7.3. Sidecars and Co-Located Containers Must Be Evaluated by Granularity

In some sandbox setups, multiple containers in the **same Pod** share the **same sandbox/VM** to support Pod-level networking/storage. Therefore, never assume every container in a Pod gets its own guest kernel. For mutually adversarial tenants, avoid sharing Pods, credentials, or unnecessary volumes.

## 8. Rules for Selecting Isolation Tiers by Workload Class

| Workload type | Primary risks | Starting option | When to raise the isolation tier |
| --- | --- | --- | --- |
| Standard frontend/API | Internet RCE, API tokens | Hardened Linux container, PSA Restricted, egress controls | Runs tenant code, public code plugins, or special secrets |
| Internal batch data job | Data access, CSI/storage credentials | Hardened container + dedicated identity | Multi-tenant data, unknown code, or unacceptable blast radius |
| CI running unreviewed pull requests | Arbitrary code, build cache/registry, metadata access | Dedicated untrusted pool; tested sandbox runtime | Needs microVMs/dedicated cluster if tenants are actively adversarial |
| User-uploaded code/notebooks | Adversarial execution, resource abuse | Sandbox/microVM + quotas, minimal IAM, network deny | Mutually untrusted tenants requiring strong host-kernel separation |
| Signing/release service | Signing malicious artifacts, key theft | Segregate identity/KMS/nodes/clusters per threat model | Shared admin/control-plane trust domain is unacceptable |
| GPU inference/training | Device access, driver/host interaction, model data | GPU-verified runtime/node class, dedicated pool if needed | Sandbox supports device/latency and threat model demands it |
| Observability/CNI/CSI agent | Host/kernel/daemon privileges | Dedicated node agent with narrow exemptions | Never force into app sandbox and strip protections as a workaround |
| Multi-tenant SaaS workloads | Lateral movement, shared kernel | Separate nodes/pools, sandboxes, and identities per tenant | Separate clusters/accounts for strong adversaries or compliance |

**Practical decision order:**

1. Secure the baseline first: signed/pinned images, non-root, drop capabilities, no `hostPath`, seccomp, PSA, NetworkPolicy, IAM.
2. Classify adversaries and data; choose which boundary to strengthen: process→kernel, tenant→node, node→cluster, admin→account.
3. Eliminate runtimes failing mandatory features (GPU, kernel ABI, CSI, observability) or hard SLO constraints.
4. Measure overhead using representative workloads and negative security/compatibility tests.
5. Roll out only runtimes with assigned owners, upgrade/rollback paths, admission restrictions, and monitoring.

## 9. Benchmarking Methodology: Fair and Reproducible Comparisons

### 9.1. Hold Conditions Constant and Isolate Independent Variables

When comparing the default container runtime against a sandbox:

| Condition group | Keep identical or document explicitly |
| --- | --- |
| Host | Node instance type, CPU architecture, NUMA, kernel version, CPU governor, cgroup v2, patch state |
| Container image | **Identical image digest**, dependencies, app config, startup command |
| Resource policy | Identical CPU/memory requests/limits, QoS class, replica counts, quotas |
| Node contention | Tenant count, Pod density, background jobs, CPU throttling, memory pressure |
| Network | Identical CNI, encryption, MTU, DNS, Service, load balancer, ingress path |
| Storage | Identical CSI/StorageClass, volume mode, cache state, I/O pattern, and dataset |
| Traffic | Identical request mix, payload sizes, concurrency, warmup, and test duration |
| Runtime | Handler, gVisor/Kata/VMM versions, guest kernel, seccomp/LSM, userns features |
| Monitoring | App and host/VMM metric sources, sampling, timestamp sync |

Changing instance type, image, CNI, and runtime simultaneously makes it impossible to attribute p95 deltas to the runtime. Across differing hardware pools, use **matched hardware pools** or clearly label the test a "full platform option" comparison rather than isolated runtime overhead.

### 9.2. Separate Metrics to Avoid Optimizing the Wrong Thing

| Metric | How to measure | Decision impacted |
| --- | --- | --- |
| Time-to-Ready, first successful request | Pod create to readiness and real request | Autoscaling, scale-to-zero |
| Cold sandbox startup with warm image cache | Repeated runtime create/start with pre-pulled image | Runtime overhead excluding image pull |
| Image cold pull | Pull duration and checksum/cache state | Registry, image size; **not** runtime alone |
| p50/p95/p99 request latency | Load generator with fixed concurrency, warmup, duration | User-visible SLOs and tail latency |
| Throughput under latency SLO | Requests/sec while p95 stays within target | Capacity planning |
| CPU throttling, memory/guest overhead | App + guest/VMM/host metrics, throttled periods, OOMs | Resource requests, cost/density |
| Block I/O + fsync | Real dataset, metadata, sequential/random, sync | Data-intensive workloads |
| Network loss/jitter | CNI overlay, DNS, egress/mTLS, request failures | Reliability |
| Compatibility pass rate | Passing smoke/integration tests / meaningful tests | Deploy/rollback viability |
| Security negative tests | Privilege/mount/network violations blocked for right reason | Trust boundaries and least privilege |

**Do not measure averages alone.** A sandbox with good average startup yet poor p99 can breach latency SLOs; conversely, higher memory overhead may be acceptable for untrusted batch jobs in exchange for reduced cross-tenant risk.

### 9.3. Evidence-Driven Execution

1. Lock threat models and SLO/compatibility gates **before** running benchmarks.
2. Fix image digests, node classes, runtime versions, and security settings.
3. Run warmups followed by repeated trials; inspect outliers, CPU pressure, caching, and noisy-neighbor windows.
4. Measure cold starts separately across warm-image and cold-image scenarios; label each clearly.
5. Use real workloads or synthetic tests mirroring measured system syscall/I/O/network mixes.
6. Run both **positive functional tests** and **negative security tests**; never compare runtimes on CPU benchmarks alone.
7. Compute median/p95/p99 and variance; never take numbers to production without accounting for guest/VMM memory on nodes.
8. Test failovers, upgrades, debugging, and rollbacks; present limitations and go/no-go decisions.

## 10. Lab A — Docker Sandbox: Measuring a Secure Baseline and Identifying Benchmark Limits

**Objective:** Run a hardened Linux container, inspect process identity, seccomp/capabilities/`no-new-privileges`, and measure **container creation time with a cached image** on a lab machine. If the Docker daemon already has a pre-configured, authorized sandbox runtime, the same script can compare it. **Do not install runtimes or mount host paths** in this exercise.

**Prerequisites:** Bash/GNU coreutils on Linux or WSL, Docker CLI connected to an **approved local/lab daemon**, permission to pull `busybox:1.36`, and permission to run non-privileged containers. Check `docker context show` so you do not accidentally target a remote production daemon.

### Step 1. Read-Only Preflight

~~~bash
docker context show
docker version

# Display runtimes provided by the daemon; do not install additional ones.
docker info --format 'Runtimes={{json .Runtimes}}'
docker info --format 'SecurityOptions={{json .SecurityOptions}}'

# Use only a daemon you own or are authorized to use.
docker pull busybox:1.36
~~~

**Do not** infer from seeing `runsc` or `kata` in the runtime list that the sandbox is securely deployed. Verify versions, node provisioning, runtime binaries, CRI/containerd (if using Kubernetes), guest/VMM layers, and policy attestation against the real system.

### Step 2. Run a Low-Privilege Container with Positive/Negative Tests

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1770,uid=10001,gid=10001,size=16m \
  busybox:1.36 sh -ec '
    echo "UID/GID:"
    id
    test "$(id -u)" = "10001"
    echo "Kernel process flags:"
    grep -E "^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):" /proc/self/status
    echo "Allowed scratch write:"
    printf "ok\n" > /tmp/allowed.txt
    test -s /tmp/allowed.txt
    echo "Denied root filesystem write:"
    if touch /etc/forbidden-write 2>/dev/null; then
      echo "FAIL: unexpected rootfs write" >&2
      exit 1
    fi
    echo "PASS: non-root, scratch RW, rootfs RO"
  '
~~~

**Expected:** UID is 10001, `CapEff` grants no extra capabilities, `NoNewPrivs` is enabled, `Seccomp` reflects the active runtime policy; writing to `/tmp` succeeds while writing to `/etc` is denied. **Never** interpret `Seccomp: 2` alone as proof against escapes; it reports the process's seccomp mode, not that the entire policy/kernel is bug-free.

If `docker run` fails due to daemon, cgroup, image pull, tmpfs permissions, or runtime incompatibility, distinguish that error from a permission-denying negative test. Never enable `privileged` to force the lab to pass.

### Step 3. Measure Startup with Warm Image Cache (Excluding Image Pull)

~~~bash
set -euo pipefail

ITERATIONS=20
OUT_DIR="$(mktemp -d /tmp/isolation-bench.XXXXXX)"
CSV="$OUT_DIR/startup-ms.csv"
printf 'runtime,iteration,milliseconds\n' > "$CSV"

for i in $(seq 1 "$ITERATIONS"); do
  start_ns="$(date +%s%N)"
  docker run --rm \
    --network none \
    --read-only \
    --user 10001:10001 \
    --cap-drop ALL \
    --security-opt no-new-privileges=true \
    busybox:1.36 true >/dev/null
  end_ns="$(date +%s%N)"
  elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
  printf 'default,%s,%s\n' "$i" "$elapsed_ms" >> "$CSV"
done

printf 'Results saved under %s\n' "$OUT_DIR"
cat "$CSV"
~~~

**Accurate interpretation:** This measures **Docker CLI roundtrip + container create/start/exit/cleanup** with a pre-pulled image on the same daemon. It **is not** Kubernetes Pod Time-to-Ready, does not isolate CLI/daemon overhead, does not reflect steady-state CPU/IO, and exhibits variance under host load.

Run the script multiple times, separate warmups, and inspect outliers. Do not assume `date +%s%N` works on macOS BSD userland; use Bash on Linux/WSL or an equivalent monotonic timer if needed.

### Step 4. Optional: Compare Against a Pre-Configured Sandbox Runtime

Only when the Docker daemon **already** has an administrator-verified, authorized sandbox runtime, set `APPROVED_RUNTIME` to that exact runtime name (from `docker info`); **do not guess** that every host has `runsc`.

~~~bash
# Leaving empty SKIPS instead of installing a runtime.
APPROVED_RUNTIME=""

if [ -n "$APPROVED_RUNTIME" ]; then
  for i in $(seq 1 "$ITERATIONS"); do
    start_ns="$(date +%s%N)"
    docker run --rm \
      --runtime "$APPROVED_RUNTIME" \
      --network none \
      --read-only \
      --user 10001:10001 \
      --cap-drop ALL \
      --security-opt no-new-privileges=true \
      busybox:1.36 true >/dev/null
    end_ns="$(date +%s%N)"
    elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
    printf 'candidate,%s,%s\n' "$i" "$elapsed_ms" >> "$CSV"
  done
else
  echo "SKIP: no approved sandbox runtime on this daemon"
fi
~~~

**Important:** This measures only **startup**. If the runtime adds VMM/guest memory, Docker CLI timing and `docker stats` may **fail** to capture full host/guest resources. Measuring true cost requires host metrics, VMM metrics, and platform-approved representative load.

### Step 5. Summarize Percentiles from Observed Data

~~~bash
# Run in the same shell where CSV and OUT_DIR were created.
for label in default candidate; do
  awk -F, -v label="$label" 'NR>1 && $1==label {print $3}' "$CSV" |
    sort -n |
    awk -v label="$label" '
      {a[NR]=$1}
      END {
        n=NR
        if (n==0) {
          print label ": SKIPPED (no samples)"
          exit
        }
        p50=int((n*0.50)+0.999999)
        p95=int((n*0.95)+0.999999)
        p99=int((n*0.99)+0.999999)
        printf "%s samples=%d p50=%sms p95=%sms p99=%sms\n",
          label,n,a[p50],a[p95],a[p99]
      }'
done
~~~

These are nearest-rank percentiles over a small 20-sample run; `p99` at 20 samples essentially equals the maximum and is **insufficient** for production tail-latency SLO claims. Record sample size, host load, warm image state, engine/runtime versions, and outliers.

### Step 6. Clean Up Scoped Lab Data

No persistent containers remain thanks to `--rm`. Results sit in the temporary `OUT_DIR`; after saving any needed non-sensitive figures, delete **only the directory created by `mktemp`**. Never run `docker system prune`, never delete other images/volumes, and never edit Docker daemon configs.

## 11. Lab B — kind: Proving RuntimeClass Does Not Install a Sandbox Handler

**Objective:** Create a local `kind` cluster, test a default Linux Pod (positive case) and a Pod whose `RuntimeClass` points to an **intentionally non-existent handler** (negative case). Observe the gap between **API object acceptance** and **kubelet/CRI actually creating the sandbox**.

**Important:** This lab **does not install gVisor/Kata** and does not measure sandbox performance. It proves only that **runtime handlers must actually be provisioned** on nodes. Never edit CRI handlers or install KVM/guest kernels on the physical host during this exercise.

**Prerequisites:** Docker/container engine supporting `kind`, `kubectl`, `kind`, Bash/WSL/Linux/macOS, and permissions to pull Kubernetes node and BusyBox images. Host needs enough RAM/CPU for one control-plane node. All Kubernetes commands specify `--context` explicitly.

### Step 1. Preflight and Create a Unique Cluster

~~~bash
set -euo pipefail
LAB_NAME="runtime-isolation-lab"
CTX="kind-$LAB_NAME"

if kind get clusters | grep -Fxq "$LAB_NAME"; then
  echo "STOP: cluster name already exists; choose another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_NAME"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" get runtimeclass
~~~

**Expected:** One Ready Node in `kind-runtime-isolation-lab`. Inspect the RuntimeClass list to understand cluster state, yet never assume a RuntimeClass named `gvisor`/`kata` proves that handler is properly installed on every node.

If `kubectl get nodes` fails against the new context, **stop** instead of omitting `--context` or running against another cluster. `kind create cluster` may switch `current-context`; explicitly pass `--context` in every subsequent command.

### Step 2. Create Lab Namespace and Restricted Policy

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: runtime-lab
  labels:
    owner: runtime-isolation-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace runtime-lab --show-labels
~~~

PSA Restricted reduces risk when creating Pods in the lab, which RuntimeClass alone does not do. Never change `enforce` to `privileged` to resolve startup errors.

### Step 3. Declare a RuntimeClass Pointing to an **Uninstalled** Handler

~~~bash
cat > missing-handler-runtimeclass.yaml <<'YAML'
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: lab-handler-not-installed
handler: lab-handler-not-installed
YAML

kubectl --context "$CTX" apply --dry-run=server \
  -f missing-handler-runtimeclass.yaml
kubectl --context "$CTX" apply -f missing-handler-runtimeclass.yaml
kubectl --context "$CTX" get runtimeclass lab-handler-not-installed -o yaml
~~~

**Observation:** The API server accepts a schema-valid `RuntimeClass` object. It **does not** download sandbox binaries, edit containerd configs, or supply guest kernels. Kubelet/CRI determines whether the handler exists when creating the Pod sandbox.

### Step 4. Create Two Pods with Identical Security Settings

~~~bash
cat > pods.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: baseline
  namespace: runtime-lab
  labels:
    experiment: runtime-handler
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: missing-handler
  namespace: runtime-lab
  labels:
    experiment: runtime-handler
spec:
  runtimeClassName: lab-handler-not-installed
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f pods.yaml
kubectl --context "$CTX" apply -f pods.yaml
kubectl --context "$CTX" -n runtime-lab wait \
  --for=condition=Ready pod/baseline --timeout=180s
~~~

**Expected:** Pod `baseline` starts on the default handler and reaches Ready if image/network/node are healthy. Pod `missing-handler` is accepted by the API server yet **never reaches Ready** because CRI lacks the matching runtime handler. Pod phase may show Pending/ContainerCreating depending on timing; conclusions must come from Events.

### Step 5. Negative Check: Exact Handler Error, Not Image Error

~~~bash
CTX="kind-runtime-isolation-lab"

kubectl --context "$CTX" -n runtime-lab get pods -o wide

# This command is INTENTIONALLY expected to time out; never treat a bare exit code
# as security PASS proof.
if kubectl --context "$CTX" -n runtime-lab wait \
  --for=condition=Ready pod/missing-handler --timeout=20s; then
  echo "UNEXPECTED: missing-handler Pod became Ready" >&2
  echo "Inspect CRI handler configuration; do not assume isolation." >&2
else
  echo "Pod not Ready; inspect Events for the actual reason"
fi

kubectl --context "$CTX" -n runtime-lab describe pod missing-handler
kubectl --context "$CTX" -n runtime-lab get events \
  --sort-by=.lastTimestamp
~~~

**Valid conclusion criteria:** Pod `baseline` is Ready and Events for `missing-handler` contain an error like **failed to create pod sandbox / unknown runtime handler / no configured runtime for handler** or equivalent containerd/CRI message. If the error is `ImagePullBackOff`, missing resources, PodSecurity, or networking, **the lab has not proved missing-handler failure**.

**Security significance:** Admission accepting `RuntimeClass` does not guarantee sandbox execution. For untrusted workloads, a missing handler must **fail closed** rather than dropping `runtimeClassName` to "run temporarily" on the default handler.

### Step 6. Distinguish Scheduler Failures from Runtime Failures

Run the following optional check on `kind` only: a Pod requesting a non-existent node label fails **scheduler** assignment, unlike `missing-handler` which was assigned a node yet failed sandbox creation.

~~~bash
cat > unschedulable.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: no-matching-node
  namespace: runtime-lab
spec:
  nodeSelector:
    isolation.example.com/node-class: unavailable-in-this-lab
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f unschedulable.yaml
kubectl --context "$CTX" apply -f unschedulable.yaml
kubectl --context "$CTX" -n runtime-lab get pods -o wide
kubectl --context "$CTX" -n runtime-lab describe pod no-matching-node
~~~

**Expected:** `no-matching-node` has an empty `spec.nodeName` and `FailedScheduling` Events (no matching node), unlike `missing-handler` which typically binds to a node and fails at CRI. Never strip selectors from sensitive Pods just to make them `Running`.

### Step 7. Clean Up Only the Lab Cluster

~~~bash
# Delete only the kind cluster created in Step 1.
kind delete cluster --name runtime-isolation-lab
~~~

Never run `kubectl delete runtimeclasses --all` or `kubectl delete nodes` to clean up, as those are dangerous cluster-scoped actions beyond lesson scope. Deleting the local `kind` cluster deletes all lab resources inside it.

### 11.1. Post-Lab Conclusions

| Observation | What does it verify? | What does it **not** prove? |
| --- | --- | --- |
| `baseline` Pod Ready | Default CRI handler and basic PodSpec work on `kind` | Presence or security of special sandboxes |
| RuntimeClass created | Object complies with API schema | Actual handler binaries/VMM/kernel/CRI config installed |
| Missing-handler Pod errors | Kubelet/CRI cannot create sandbox for requested handler | Capabilities or performance of gVisor/Kata |
| Non-matching selector Pod Pending | Scheduler hard node selector is enforced | CRI verified runtime handler/guest isolation |

## 12. Lab C — Auditing RuntimeClasses and Placement via Read-Only Commands

**Objective:** Discover which workloads request sandboxes, which runtime handlers are declared, and whether Pods landed on the right nodes — **without** creating runtimes, touching node OSes, or reading tokens.

**Prerequisites:** `kubectl` with read-only permissions on RuntimeClasses and Pods in authorized namespaces/clusters, plus `jq` for JSON tables if desired. In production, run these only after verifying context and scope. Never ask for cluster-admin merely to take inventory.

### Step 1. Confirm Context and Permissions

~~~bash
kubectl config current-context
kubectl auth can-i list runtimeclasses.node.k8s.io
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list nodes
~~~

If `list pods --all-namespaces` returns `no`, narrow scope to an approved namespace:

~~~bash
NS="APPROVED_NAMESPACE"
kubectl auth can-i list pods -n "$NS"
kubectl get pods -n "$NS" -o wide
~~~

Explicitly note in your report that coverage spans only one namespace; never extrapolate to the entire cluster.

### Step 2. List Registered RuntimeClasses

~~~bash
kubectl get runtimeclasses

# If cluster-scoped read-only permission exists:
kubectl get runtimeclasses -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      .handler,
      ((.overhead.podFixed // {}) | tostring),
      ((.scheduling.nodeSelector // {}) | tostring),
      ([.scheduling.tolerations[]? |
        (.key // "-") + ":" + (.effect // "-")] | join(","))
    ] | @tsv
  '
~~~

**Interpretation:** `RuntimeClass` objects show **declared** names, handlers, overhead, and scheduling constraints. They **do not** confirm runtime binaries exist on nodes, which kernel/guest/VMM version is running, or whether the runtime is security-checked. This is inventory, not attestation.

### Step 3. Map Pod → RuntimeClass → Node

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "<default>"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "-"),
      (.spec.serviceAccountName // "default")
    ] | @tsv
  '
~~~

If holding namespace-level rights only:

~~~bash
NS="APPROVED_NAMESPACE"
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "<default>"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "-")
    ] | @tsv
  '
~~~

**Checks:** Do untrusted-classified Pods have the mandatory `runtimeClassName`? Has the platform verified the handler name? Are Pods Pending due to missing nodes/handlers or other issues? `<default>` merely means the Pod omitted `runtimeClassName`; finding out which runtime actually ran requires checking **CRI node config** via platform-managed procedures.

### Step 4. Inspect Scheduling and Events for a Selected Pod

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.metadata.name}{" runtime="}{.spec.runtimeClassName}{" node="}{.spec.nodeName}{" phase="}{.status.phase}{"\n"}'
kubectl describe pod -n "$NS" "$POD"

# Check node labels only after confirming the Node name and holding permission:
NODE="APPROVED_NODE_NAME"
kubectl get node "$NODE" --show-labels
~~~

**Evidence to distinguish:**

- `FailedScheduling` from `nodeSelector`/taints/CPU/memory occurs before node assignment.
- `FailedCreatePodSandBox` from runtime handler/VM boot/CNI occurs once kubelet receives the Pod.
- `ImagePullBackOff` involves registry/networking/image and does not indicate sandbox incompatibility.
- A `Running` Pod does not prove guest kernel/VMM integrity or that latency SLOs are met.

### Step 5. Audit Findings Recording Table

| Field | Source | Can conclude | Cannot yet conclude |
| --- | --- | --- | --- |
| `runtimeClassName` | PodSpec | Intent to pick handler | Actual handler running safely |
| `RuntimeClass.handler` | RuntimeClass object | Requested CRI handler name | Binary, guest kernel, VMM verified |
| `scheduling.nodeSelector` | RuntimeClass + Pod | Scheduler constraints | Labels issued by trusted source |
| `spec.nodeName` | PodSpec | Assigned node | Node is uncompromised |
| Pod Events | Scheduler/kubelet | Failure layer likely identifiable | Full root cause |
| Pod phase | Pod status | Observed lifecycle state | Security boundary, correctness, and SLOs |

**Lab C PASS criteria:** Report RBAC boundaries clearly, list Pod→RuntimeClass→Node within granted scope, and distinguish at least **manifest assertions** from **runtime-verified evidence**.

## 13. Lab D — Building a Go/No-Go Matrix Before Migrating a Workload

This lab **requires no cluster**. Its goal is practicing evidence-based decisioning by writing blocking gates upfront rather than selecting runtimes by product name.

### 13.1. Hypothetical Scenario

A SaaS team wants to run customer-uploaded Python plugins. Each job is short-lived and needs:

- Zero access to production secrets, node metadata, or the host container runtime.
- Read access to a temporary per-tenant dataset, egress only to approved APIs.
- Blast radius capped at one job on node crash; no writable cache shared between tenants.
- Job completion p95 under product SLOs; cold start affects user experience.
- Standard Python packages, subprocesses, filesystem, and DNS; likely no GPU required.

Candidates: **A** Hardened Linux container on a dedicated pool, **B** gVisor-like sandbox, **C** Kata/microVM-like sandbox or dedicated cluster/VM.

### 13.2. Record Hard Gates First

| Gate | How to verify | Action on FAIL |
| --- | --- | --- |
| Boundary sufficient for untrusted user code | Threat model review, vendor/runtime architecture, security tests | Reject option or require stronger boundary |
| No cloud/node credentials exposed | IAM/metadata isolation negative tests | Reject until fixed |
| No hostPath/privileged/sockets | PSS/admission deny tests | Reject until fixed |
| Package/subprocess/DNS/FS semantics | Integration tests on real runtime | Pick compatible runtime or adapt app |
| p95/p99 SLOs and cold start | Representative workload benchmarks | Tune capacity/runtime or reject |
| Guest/VMM patching/rollback | Owner, release process, monitoring | Hold from production |
| Per-tenant data isolation | PVC/bucket/prefix IAM and egress tests | Reject until fixed |

**If a core security or functional hard gate FAILS, never use performance points to compensate.** "Fast yet able to read node cloud secrets" cannot win simply because average startup is low.

### 13.3. Score Only Candidates Passing Hard Gates

Sample table — **contains no real benchmark numbers**:

| Criterion | Example weight | A: hardened | B: syscall sandbox | C: microVM |
| --- | ---: | --- | --- | --- |
| p95 job completion meets SLO | 25% | Unmeasured | Unmeasured | Unmeasured |
| Cold start and scale-to-zero | 20% | Unmeasured | Unmeasured | Unmeasured |
| Memory/density/cost | 20% | Unmeasured | Unmeasured | Unmeasured |
| Python/subprocess/filesystem compat | 20% | Untested | Untested | Untested |
| Logging/debugging/upgrade/rollback | 15% | Untested | Untested | Untested |

Weights are examples to learn decision structure; organizations must define weights matching their own SLOs, threat models, and costs. An unmeasured candidate **cannot** be declared winner or loser.

### 13.4. Self-Completion Exercises

1. Write two **negative** tests proving an in-plugin process cannot reach node metadata and cannot mount the host socket.
2. Write three compatibility tests: `subprocess`, file creation/deletion, and DNS/API requests; include file locking or `fsync` if applicable.
3. Design a benchmark holding inputs/replicas/concurrency constant with warmups; define how p95/p99 and startup are measured.
4. Assign owners for the sandbox runtime, guest kernel, node OS, CRI, CNI/CSI, and cloud IAM policies.
5. Define a rollback when the sandbox spikes job failures **without lowering isolation**: throttle traffic, disable untrusted jobs, or switch to another approved sandbox/cluster.
6. Draft a conditional decision: `GO`, `GO WITH EXCEPTION`, or `NO-GO` backed by evidence.

**Evaluation hint:** Untrusted plugins represent a strong adversary; a hardened container on a node shared with sensitive workloads may **fail the hard security gate**. gVisor/microVMs or isolated nodes/clusters are strong candidates to validate. Final conclusions still depend on adversary agency, compatibility, and live data; never mark PASS solely from the word "sandbox."

## 14. Common Pitfalls When Trading Isolation for Performance

### 14.1. Dropping Protections to Boost Throughput

A benchmarking team sees lower syscall throughput in a sandbox and proposes:

- Enabling `privileged: true` to bypass device errors;
- Mounting `/run/containerd/containerd.sock` into Pods to build images;
- Allowing `hostNetwork`/`hostPID` or `SYS_ADMIN`;
- Disabling seccomp/AppArmor/SELinux on nodes;
- Switching `RuntimeClass` from sandboxed back to default when Pods go Pending.

This is not merely performance tuning: it can **void the safety assumptions** that led the organization to adopt sandboxing in the first place. Revisit the threat model, runtime/architecture choices, or workload requirements.

### 14.2. Measuring Only the Container Process While Ignoring Guest/VMM and Host Overhead

With microVMs, app process RSS omits RAM used by the guest kernel, init, VMM, and shared caches; in-Pod metrics can differ from host metrics. With syscall sandboxes, process accounting and profilers can likewise capture different components.

**Measure across layers:**

~~~text
App metrics:
  latency, throughput, error rate, resident memory, task duration

Pod / Kubernetes:
  requests, limits, PodOverhead, restart count, OOM, throttling

Node / runtime:
  runtime process, guest/VMM memory and CPU, CPU steal,
  filesystem I/O, network traffic, host pressure

Cloud / business:
  node-hour cost, density at SLO, autoscaling lag, on-call burden
~~~

Without complete measurements, record **"overhead attribution incomplete"** rather than claiming a runtime uses little RAM merely because Pod metrics look small.

### 14.3. Treating Isolation as an Absolute Linear Ranking

"Container → gVisor → Kata → VM → dedicated cluster" **is not** a universal safety ordering. A dedicated cluster with overly broad shared credentials still permits lateral compromise; a microVM with an unpatched guest kernel/VMM carries serious risk. Always assess **adversaries, configurations, and identity/network/storage**.

### 14.4. Treating Synthetic Results as Production Reality

`busybox true` primarily measures container lifecycle overhead. It does not reflect database `fsync`, syscall-heavy builds, HTTP proxy chains, or GPUs. Synthetic tests uncover basic overhead, yet must be corroborated by production traces, controlled load, and workload integration tests.

### 14.5. Running Profilers/Debuggers and Thinking the Sandbox Is Broken

Some host eBPF/ptrace tools cannot inspect guest processes like standard Linux containers; trace IDs, syscall logs, or metrics may differ. This neither proves the sandbox is disabled nor guarantees it enforces properly. Use runtime-supported telemetry and run dedicated observability compatibility tests.

## 15. Capacity Planning: Overhead, Quotas, Autoscaling, and Availability

### 15.1. Understanding Pod Overhead

A sandbox runtime may consume extra fixed resources for a guest kernel, monitor, or VMM. Kubernetes `RuntimeClass.overhead.podFixed` declares overhead for resource planning where supported; it **does not directly measure** live consumption and is not a hard memory cap on every guest/VMM process.

Example purely to illustrate arithmetic:

~~~text
Requested app CPU:       200 millicores
Illustrative podFixed:   100 millicores
Planning request:        300 millicores (when overhead is accounted via API)

Requested app memory:    256 MiB
Illustrative podFixed:   128 MiB
Planning request:        384 MiB (when overhead is accounted via API)
~~~

**These figures are not measured Kata/gVisor values.** In practice, measure across Pod/job sizes, guest configs, and node types; check how Kubernetes calculates `PodOverhead`, and verify ResourceQuotas, cluster autoscalers, and OOMs under load.

### 15.2. Density, Noisy Neighbors, and Resource Requests

On identical node hardware, microVMs/sandboxes change runnable Pod counts and CPU/memory profiles. Density is not merely **how many Pods are `Running`**: p95 latency, error rates, CPU throttling, memory pressure, and tenant isolation must hold. A cluster packing many sandboxes that suffer frequent OOMs/evictions provides no usable capacity.

Capacity planning should include:

- Node pools with ample CPU/memory/KVM/virtualization support, guest images, and runtime handlers.
- Measured resource requests/limits and Pod overhead, especially for small/short-lived jobs.
- PodDisruptionBudgets, topology spread, failure-domain distribution, and service-specific restart/termination handling.
- Headroom for upgrades/drains; minimum node counts per trust tier.
- Cluster Autoscaler/Karpenter or managed node pools must provision **nodes with standardized handlers**; fresh nodes lacking handlers must never receive sandbox Pods.
- Zero fallback to the default runtime upon capacity exhaustion: that is a security downgrade requiring an approved exception, or else staying Pending / shedding load.

### 15.3. Guest Cold-Start Impact on HPA/KEDA and Scale-to-Zero

HPA/KEDA and batch scaling can surge Pod creation rates. If sandbox startup is slower for a workload, Pending/init backlogs grow. Options:

- Pre-warm nodes/guest sandboxes if supported by the runtime and accepted by the threat model;
- Maintain minimum replicas when latency demands it;
- Shorten image pull/unpack via smaller images, registry locality, and caching;
- Scale up approved pool capacity ahead of peak demand;
- Design queues/timeouts/backpressure and distinguish cold starts from app initialization.

**Never** weaken SecurityContext, swap RuntimeClass against policy, or open cloud IAM to "optimize" startup.

### 15.4. Stateful Workloads and Recovery

When runtimes change guest filesystem/network stacks, test PVC attach/detach, `fsync` durability, WAL/recovery, backup consistency, Pod restarts/evictions, signals, snapshots/restores, storage IAM, and data keys. Writing a few bytes via `kubectl exec` does not prove a stateful service is compatible.

## 16. Policy and Deployment-Pipeline Security for RuntimeClass

### 16.1. Admission Controls Which Workloads May Use Which Runtime

RuntimeClass handles metadata/scheduling. Security policy must specify:

| Workload classification | Permitted runtime | Additional requirements |
| --- | --- | --- |
| Standard app | Hardened default handler or approved runtime | PSA Restricted, no hostPath, image verification, least-privilege IAM |
| Untrusted user code | Verified sandbox on dedicated node pool | Mandatory RuntimeClass, restricted egress, quotas, no privileged, no credentials |
| Sensitive signer | Runtime/node/cluster with approved assurance level | HSM/KMS access, dedicated release identity, provenance, and auditing |
| Host-level CNI/CSI agent | Platform-managed infrastructure handler/node | Narrow exception, protected service account, signed image |

If policy mandates `sandboxed-isolation` for untrusted jobs, block **omitted fields**, unapproved RuntimeClass targets, and controller Pod-template edits attempting to evade policy. Also verify node provisioning and workloads running prior to policy activation.

### 16.2. Differences Between CI, Admission, and Runtime

**CI:** renders Helm/Kustomize into YAML, scans image digests/signatures, SBOMs, and PodSpecs, checks `runtimeClassName` + SecurityContext + mounts/identity. CI cannot fully stop actors creating Pods directly outside the pipeline.

**API admission:** denies Pods/templates violating policy, blocking actors lacking valid exceptions. RuntimeClass selection can be enforced via ValidatingAdmissionPolicy/CEL or appropriate policy engines, anchored on trusted attributes. Admission **does not** prove the handler is installed on nodes; operational validation is required.

**Runtime:** observes live Pods for guest boot, metrics, mount restrictions, actual identity, seccomp/LSM, and node lifecycle. Incident response must identify guest/host/cluster trust boundaries.

### 16.3. Protecting Node Labels and Runtime Provisioning

If `RuntimeClass.scheduling.nodeSelector` trusts a `sandbox=true` label editable by any privileged kubelet/actor, the scheduler can pick unhardened nodes. For critical trust placement:

- Use node labels issued by a trusted platform source; verify Node authorizer + NodeRestriction protected labels where applicable.
- Restrict rights to edit Node labels/taints, RuntimeClass objects, admission policies, and node-pool templates.
- Label nodes **only after** verifying images, CRI handlers, VMM/guest kernels, host kernels, IAM, and monitoring.
- Audit node joins, label changes, runtime binary/CRI config edits, and handler initialization failures.
- Separate tenants allowed to create Pods from platform admins managing runtime nodes.

### 16.4. Image Provenance and Guest/VMM Provenance

An OCI image signature does not verify:

- Node OS/kernel, host kernel modules, or VMM binaries are secure;
- Guest kernel/init images haven't been tampered with;
- Runtime `handler:` mappings are accurate;
- Cloud IAM or Secret mounts follow least privilege;
- TEE attestation satisfies key-release policies, if used.

Maintain inventories and supply-chain evidence across **container images, runtime binaries, guest/VM images, and node images**; keep separate patching/rollback paths for each layer.

## 17. Phased Rollout: From Proof of Concept to Production

### 17.1. Four Verifiable Acceptance Gates

A new RuntimeClass should be treated as **unready** for sensitive workloads until four evidence pillars exist:

1. **Security boundary:** threat model, vendor/runtime architecture, node/guest kernel patches, non-root/no privileged/no hostPath, IAM/network isolation, and policy negative tests.
2. **Compatibility:** all core app integration tests, filesystem/CSI, networking/service mesh, graceful shutdown, observability/debugging, and upgrades tested on the real runtime/node class.
3. **Performance/capacity:** cold/warm starts, p95/p99, throughput at SLO, CPU/memory/VMM overhead, Pod density, autoscaler capacity, and budgets.
4. **Operations:** deployment automation, alerts, runbooks, incident ownership, rollback/fail-closed behavior, vulnerability response, and guest/VMM release provenance.

A quick benchmark **cannot replace** Gate 1. A strong sandbox that fails to recover volumes after node failures **cannot skip** Gates 2/4.

### 17.2. Suggested Rollout Roadmap

| Phase | Actions | Exit criterion |
| --- | --- | --- |
| Inventory | Catalog workloads, trust tiers, syscalls/features, images, CSI/CNI/GPUs | Assigned owners, requirements, hard gates |
| Sandbox PoC | Dedicated node, verified installed handler, no secrets | Real Pod/VM created, functional + denial tests pass |
| Compatibility suite | Run app-specific integration and observability tests | Mandatory features PASS |
| Controlled benchmark | Matched hardware, image digest, traffic, repeated runs | Measured p95/p99/density meet SLOs |
| Security canary | Approved subset of workloads, strict admission/egress | No trust regressions; full audit trail |
| Progressive rollout | By namespace/node pool/trust tier, readiness, error budgets | Stable SLOs and capacity |
| Continuous control | Patch/attest/monitor, periodic retests, rollback drills | Active owners, alerts, and playbooks |

### 17.3. Rollbacks Must Preserve Approved Isolation Levels

If a new sandbox runtime fails in production:

- Switch workloads to a **previously tested sandbox runtime version that still meets the threat model**.
- Drain/reprovision nodes from an older signed, approved image/handler.
- Pause intake of untrusted jobs, enable queuing, return controlled errors, or fail over to a dedicated cluster in the same trust tier.
- Never delete `runtimeClassName` to run Pods on a weaker default runtime.
- Never grant `privileged`/`hostPath`/`SYS_ADMIN` merely to fix compatibility.

If genuinely forced to lower protections to keep a service up, obtain an **approved security exception assessing assets/adversaries, timebox, compensating controls, and recovery plan**. Never treat changing Helm values to `runtimeClassName: ""` as a routine bug fix.

### 17.4. Migrations, Canaries, and Data Safety

Changing `RuntimeClass` on a StatefulSet/Deployment normally requires recreating Pods; editing a running Pod in place does not swap its runtime into a different sandbox. Test rollout strategies, Pod disruptions, PVC attach/detach, and graceful termination; preserve image digests and valid data snapshots/backups. Never cut over critical workloads without restore drills and compatibility tests.

## 18. Observability, Diagnostics, and Isolation Incident Response

### 18.1. Isolate the Failing Layer Instead of Blaming "Slow Sandboxes"

| Symptom | Likely failing layer | How to check |
| --- | --- | --- |
| Pod Pending, empty `nodeName` | Scheduler/`nodeSelector`/taints/capacity | Pod Events, nodes, `RuntimeClass.scheduling` |
| Pod has `nodeName` yet fails sandbox init | Kubelet/CRI handler, guest boot, VMM, CNI | `describe pod`, node runtime logs |
| `ImagePullBackOff` | Registry auth, networking, digest/pull policy | Events, registry policies/metrics |
| Container starts then crashes | App, syscall incompatibility, rootfs/UID | Container logs, guest/runtime diagnostics |
| Permission denied mounting PVC | `fsGroup`/SELinux/CSI/backend permissions | PodSpec, node CSI logs, file metadata |
| Pod Running yet latency rises | CPU throttling, guest/VMM, network, storage, cache | App p95/p99, host+guest metrics, workload traces |
| Resource metrics diverge across runtimes | Guest/VMM vs. cgroup accounting/sampling | Metric source inventory, host processes |
| Profiler/`strace` misses processes | Sandbox kernel/guest boundary or tool support | Runtime observability docs and sandbox tests |
| Pod uses wrong RuntimeClass | Admission/GitOps/template mutation/config drift | Live PodSpec, controller templates, audits |

**Triage order:** check context/namespace → Pod phase/Events → scheduler/node assignment → runtime handler/guest boot → image pull → app init/probes → network/CSI/storage → SLO metrics. Failing at the scheduler layer **does not prove** the sandbox runtime is incompatible.

### 18.2. Useful Read-Only Inspection Commands

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"
kubectl get runtimeclasses
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# If RBAC permits:
kubectl get nodes -o wide
~~~

**Never** extract full Secret values, ServiceAccount JWTs, cloud metadata credentials, guest debug dumps, or `kubectl config view --raw` into tickets. Sensitive runtime/host data must be supplied by the platform team under least-privilege incident procedures.

### 18.3. Investigating Suspected Container Escapes or Sandbox Compromises

Upon indicators of a breached host/guest boundary:

1. **Triage:** Identify Pod, RuntimeClass, handler, Node, tenant, image digest, workload identity, guest/VMM versions, timestamps, and anomalous requests/traffic.
2. **Preserve evidence:** API audits, runtime/kubelet/guest/host logs, VMM telemetry, image/guest provenance, and mount/IAM/network inventories. Avoid wiping forensics by deleting everything immediately.
3. **Contain blast radius:** Isolate the workload/node or node pool per playbook and authorized leads; assess co-resident Pods, host credentials, CSI volumes, and KMS keys potentially exposed.
4. **Revoke access paths:** Rotate/revoke ServiceAccount/cloud credentials, KMS grants, and registry secrets; restrict egress and network flows per impact.
5. **Verify boundary:** Use forensics to determine whether compromise stopped at the sandboxed process, guest kernel, VMM, host kernel, or reached the control plane; never assume "it's a microVM so the node is safe."
6. **Recover:** Rebuild nodes/guests/runtimes from trusted artifacts and OS images, patch vulnerabilities, verify guest/VMM/CRI, redeploy signed image digests, and re-run policy/compatibility tests.
7. **Postmortem:** Update threat models, admission/Node/IAM policies, runtime alerts, negative tests, SBOM/attestation, and incident drills.

**Never remove a `sandbox=true` label and assume running Pods are isolated:** scheduling constraints usually do not evict running Pods when Node labels change. Quarantine/cordon/drain/replacement require dedicated procedures.

### 18.4. Signals Worth Alerting On

- Rising `FailedCreatePodSandBox` counts by runtime handler or node pool.
- RuntimeClass edited/deleted, admission allowlist relaxed, or untrusted Pod running on default handler.
- New node missing runtime handler yet receiving untrusted Pods.
- VMM/guest process crashes, OOMs, unexpected restarts, or guest kernel errors.
- Large divergence between guest/VMM CPU/memory and Pod metrics or quotas.
- Security agent blind to sandbox yet reporting "healthy."
- Anomalous behavior from kubelet/node/CRI, CNI/CSI credentials, or cloud IAM.
- Untrusted tenant workload requesting `hostPath`, `privileged`, `hostNetwork`, or unallowlisted egress.

## 19. Advanced Isolation Runtime Selection and Acceptance Checklist

| Item | Verification question | PASS evidence |
| --- | --- | --- |
| Threat model | Who is the adversary; do they control Pods, nodes, or admins? | Documented assumptions and Security review |
| Trust tier | Does the workload execute actively untrusted code? | Data classification and workload ownership |
| Boundary | Where does the runtime isolate syscalls, guest kernels, nodes, or control planes? | Verified architecture/attestation |
| Kernel sharing | Does the app use the host kernel or a guest kernel? | Runtime/CRI + node/guest inventory |
| OCI image | Do image digests, SBOMs, signatures, and provenance pass? | Release gate evidence |
| Runtime provenance | Are handlers, VMMs, guest kernels, and OS images verified? | Versions, patches, trusted artifact records |
| Rootless/userns | Are UID/GIDs remapped accurately and volume ownership compatible? | `uid_map/gid_map`, node/runtime tests |
| Linux hardening | Non-root, drop ALL caps, no privilege escalation, seccomp? | Effective PodSpec and runtime checks |
| Host access | No privileged/hostPath/sockets/hostNetwork outside approved exceptions? | PSA/admission negative tests |
| RuntimeClass | Proper `runtimeClassName`, live CRI handler on nodes? | Sandbox creation/guest metrics, Events |
| Scheduling | Hard placement/taints, trusted node-label issuers? | Node inventory, protected label policy |
| PodOverhead | Measured values factored into scheduler/quotas? | Perf results, capacity simulations |
| Memory/CPU | Host cost of guest/VMM accounted for? | Host/VMM + Pod metrics |
| Cold start | Measured warm-cache and cold-pull separately? | Repeated-run percentiles |
| Tail latency | Do p95/p99 and throughput meet real SLOs? | Load tests, error budgets, plots |
| Syscall ABI | Do critical syscalls/process behaviors work properly? | Integration/compatibility reports |
| Storage/CSI | Do PVCs, fsync, backups/restores, and volume permissions pass? | Stateful tests and CSI owner approval |
| Network/CNI | Do service mesh, DNS, egress, and NetworkPolicy pass? | Network functional/denial tests |
| GPU/devices | Are drivers, device isolation, and passthrough supported? | Device compatibility and vendor evidence |
| Workload identity | ServiceAccount/cloud roles scoped, metadata endpoint protected? | RBAC/IAM/negative access tests |
| Tenant separation | No shared Pods/volumes/caches/secrets between adversaries? | Placement and data access reviews |
| Ops/forensics | Logs, guest/VMM metrics, debugging, and audits usable? | Dashboards/runbooks/drills |
| Upgrade/rollback | Guest/VMM/CRI/node patch flow and fail-closed rollback? | Canary + rollback evidence |
| Failure modes | Missing handler, unmatched node, OOM, guest crash detected? | Negative tests and alert validations |
| Exceptions | Approval, scope, TTL, and data impact documented? | Change/security review record |

**Never mark "PASS" solely because a Pod is `Running`.** Complete acceptance links evidence from **image → PodSpec → RuntimeClass → CRI/node/guest → IAM/network/storage → SLOs/operational telemetry**.

### 19.1. Distinguishing User Namespaces from VMs via Config Example

On Kubernetes/node/runtime versions **supporting Pod user namespaces** and enabled per official guidance, a Pod can set `hostUsers: false` to run in a user namespace isolated from the host:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: userns-illustration
  namespace: approved-sandbox
spec:
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

This is an **illustration**, not a lab to apply right away: the feature imposes Kubernetes/CRI/kernel/userns/volume constraints and may be unavailable on your cluster. Pod user namespaces **do not create a separate guest VM/kernel** and do not replace PVC/CSI IAM or node hardening requirements. If your cluster lacks `hostUsers: false` support, never enable `privileged` or edit production kubelet configs to force it.

### 19.2. Selection Record Template

~~~text
Workload / owner:
Adversary / data classification:
Security hard gates:
Candidates:
Supported architectures and runtime/CRI versions:
Node/guest/VMM/image provenance:
Functional test pass rate and known exceptions:
Cold/warm startup test methodology:
p50 / p95 / p99 with sample size:
Throughput under latency SLO:
CPU / memory / PodOverhead / VMM resource accounting:
Storage/network/device compatibility:
Workload/node/cloud IAM and credentials:
Admission / RuntimeClass selection enforcement:
Runtime monitoring and incident contacts:
Upgrade and rollback path (no isolation downgrade):
Decision: GO / NO-GO / CONDITIONAL GO
Evidence links and approval dates:
~~~

Leaving items blank or marking "not evaluated" is honest when untested. Never replace measured data with brochures or unverified scores.

## 20. Self-Assessment Questions

**Q1.** Do default Linux containers share the host kernel? Are Linux namespaces/cgroups enough to prove an independent kernel?

**Q2.** Are rootless runtimes and user namespaces completely identical?

**Q3.** Why is UID 0 inside a user namespace not host UID 0, and why are seccomp/LSMs still needed?

**Q4.** How does gVisor primarily alter syscall/kernel interactions compared to standard `runc`?

**Q5.** What extra boundary do Kata/microVMs add? Does that make them escape-proof?

**Q6.** Why is a valid `RuntimeClass` object insufficient proof that nodes installed the handler?

**Q7.** When a RuntimeClass Pod has `spec.nodeName` set yet hits `FailedCreatePodSandBox`, should you investigate the scheduler or kubelet/CRI first?

**Q8.** When a Pod lacks `spec.nodeName` and shows `FailedScheduling` due to labels, can you conclude the sandbox runtime is incompatible?

**Q9.** Is `RuntimeClass.overhead.podFixed` automatically measured from the guest/VMM, or declared by the platform?

**Q10.** Why does benchmarking only `docker run busybox true` fail to reflect database or GPU workload performance?

**Q11.** If a candidate is 30% faster yet lets tenants access node metadata credentials, can performance points compensate for the hard security gate?

**Q12.** Does a sandbox supporting signed images automatically make it compatible with `ptrace`, eBPF, CSI, GPUs, or `fsync`?

**Q13.** Why does `readOnlyRootFilesystem` not prove tenant data on a PVC cannot be altered by other workloads?

**Q14.** If a Pod has a sandbox RuntimeClass yet keeps a cloud role able to read all KMS keys, what risk remains?

**Q15.** Why measure p95/p99, cold starts, guest/VMM host memory, and throughput at SLO rather than average CPU?

**Q16.** If gVisor lacks a syscall an app genuinely needs, what response is safer than enabling `privileged` and `hostPath`?

**Q17.** Does RuntimeClass scheduling with `nodeSelector`/tolerations guarantee node labels come from a trusted issuer?

**Q18.** When the autoscaler runs short on sandbox nodes, should `runtimeClassName` be removed so untrusted workloads run on the default runtime?

**Q19.** Why doesn't a `Running` Pod prove the guest/kernel/VMM is patched, isolated, and meeting SLOs?

**Q20.** Upon a suspected sandbox escape, which components beyond the container image require investigation/rotation?

**Q21.** Why don't two containers inside the same Pod necessarily correspond to two guest kernels or two independent sandboxes?

**Q22.** Do confidential computing/TEEs replace admission, secrets IAM, and network authorization?

### Suggested Answers

1. **Yes**, they normally share the host kernel; namespaces/cgroups isolate views/resources without creating a guest kernel.
2. **No.** User namespaces remap UIDs/GIDs; rootless runtimes define daemon/process privilege models with distinct storage/network dependencies.
3. UID mapping reduces certain host privileges yet still calls the host kernel; seccomp/LSM/capability limits and host patching remain required.
4. Adds a sandbox layer handling/intercepting many syscall/kernel interfaces, reducing direct host-kernel interaction depending on implementation.
5. Guest kernel + VM/hypervisor/VMM boundary when properly configured; **does not** guarantee immunity to escapes.
6. RuntimeClass only declares `handler`; CRI binaries/configs, guest images/VMMs, and node support must be provisioned/tested separately.
7. Kubelet/CRI runtime handler/guest boot/CNI paths first, because the scheduler already assigned a node.
8. **No.** That is a node-eligibility/scheduler issue; the guest/runtime hasn't even been tried on a node yet.
9. Platform-declared and must be measured; Kubernetes uses it for API overhead accounting without auto-benchmarking guests.
10. It mainly measures container lifecycle overhead, failing to model real syscall/I/O/device/network mixes.
11. **No.** Candidates failing hard security gates must be disqualified or fixed before scoring performance.
12. **No.** Functional/integration tests must run for each feature on the configured runtime/node.
13. RO rootfs does not restrict every mounted volume; backends may have other writers and separate IAM/CSI paths.
14. Apps suffering RCE can still abuse valid cloud permissions; sandboxes do not replace cloud IAM/data authorization.
15. To expose tail latency, startup, resource density/overhead, and real cost; averages mask spikes and VMM memory.
16. Adapt the app/swap tools, or choose another runtime/node/cluster with an appropriate security boundary rather than relaxing privileges.
17. **No.** Protected labels, Node authorizer/NodeRestriction, trusted node provisioning, and runtime attestation where needed are required.
18. **No.** Fail closed; scale pools in the same tier, fail over to approved equivalent sandboxes/clusters, or pause jobs.
19. `Running` proves only that processes/sandboxes initialized to that stage; patch/provenance, negative tests, and metrics are still required.
20. Node kernel, kubelet/CRI, VMM/guest kernel, cloud/node/workload IAM, volumes/CSI, registry, CNI, peer Pods, and control-plane access within scope.
21. Some sandboxes scope to the Pod level, so containers can share the sandbox/guest kernel/Pod network and volumes; verify the exact implementation.
22. **No.** TEEs target specific infrastructure/data threat models and still require attestation/key policies, app security, IAM, admission, and network controls.

## 21. References and Further Study

### Kubernetes and Container Isolation

- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): RuntimeClass, CRI handlers, scheduling, and overhead.
- [Kubernetes — Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/): accounting for additional runtime resources.
- [Kubernetes — User Namespaces for Pods](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, UID/GID mapping, and support prerequisites.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, affinity, and node selection.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): scheduler constraints and toleration limits.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and privileged/host access limits.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit and namespace labels.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): multi-tenant trust boundaries and cluster isolation.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction, and protected node labels.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): egress/ingress segmentation, not a replacement for workload identity.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Linux UID/GID, capabilities, seccomp, `readOnlyRootFilesystem`.

### Runtimes, Virtual Machines, and Related Standards

- [gVisor — Documentation](https://gvisor.dev/docs/): sandbox runtime architecture, syscall compatibility, deployment, and limits.
- [Kata Containers — Project](https://katacontainers.io/): sandbox/guest VM project and version-specific deployment guides.
- [Kata Containers — Source and documentation](https://github.com/kata-containers/kata-containers): VMMs, guest kernels, device/storage/network integrations, and security updates.
- [Firecracker — MicroVM](https://firecracker-microvm.github.io/): microVM/VMM model and design boundaries.
- [Confidential Containers — Project](https://confidentialcontainers.org/): confidential container architecture and attestation on supported environments.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec): container runtime standard and spec scope limits.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): least-privilege daemon/runtime and prerequisites.
- [Docker — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID mapping against host and storage effects.
- [Docker — Running containers](https://docs.docker.com/engine/containers/run/): `--runtime`, `--user`, capabilities, read-only, and security flags.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): sandbox Kubernetes clusters and cleanup commands.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): threat models, runtime security, and controls for container environments.

**How to use documentation:** Verify exact **Kubernetes, runtime, CRI, node OS, and cloud provider versions** in your environment before applying YAML. gVisor/Kata releases can change syscall compatibility, guest/VMM support, security defaults, and resource metrics; general architectural descriptions do not replace release notes or installed-runtime verification.

---

**Core takeaway:** Choosing an isolation level must start from **adversaries, assets, and boundaries needing protection**, then pass through **hard security gates**, compatibility tests, and reproducible benchmarks. Linux containers, userns/rootless, gVisor, Kata/microVMs, VMs, and dedicated clusters address distinct risk layers rather than forming an absolute ranking. `RuntimeClass` merely selects an already-configured handler; **it does not install a sandbox** and does not replace IAM, secrets, network/storage authorization, signed images, or node hardening. When a sandbox lacks capacity/handlers or fails mandatory features, **fail closed and select an alternative in the same trust tier** rather than silently lowering isolation just to keep Pods running.
