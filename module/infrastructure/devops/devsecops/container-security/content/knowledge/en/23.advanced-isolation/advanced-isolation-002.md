# Sandbox Runtimes and the gVisor Isolation Model

## 1. Why Are Sandbox Runtimes Needed Beyond Standard Containers?

Linux containers provide a lightweight application execution environment using **namespaces**, **cgroups**, filesystem mounts, Linux capabilities, seccomp, and access control mechanisms such as AppArmor or SELinux. Containers normally do not boot a separate kernel: applications inside a container still invoke the **host's Linux kernel**. This is beneficial for performance, but it also places a significant portion of the host's syscall surface directly across the boundary from the code running inside the container.

For example, a platform that allows customers to submit image-processing code or execute data analytics jobs may not fully trust the code inside a Pod. Even if the image is signed, scanned for CVEs, accompanied by an SBOM, and the Pod uses a non-root UID, a vulnerability in the kernel or an uncontrolled host mount path can still lead to severe consequences. A **sandbox runtime** adds an extra boundary between the code in the container and the host operating system to reduce the impact when a process is compromised.

**gVisor** is an open-source container sandboxing technology. It implements a substantial portion of the Linux syscall interface in a **user-space application kernel** called **Sentry**, and integrates with OCI/Kubernetes environments via the **runsc** runtime. Rather than allowing most application syscalls to go directly to the host Linux kernel like a standard container, gVisor handles many syscalls inside Sentry and uses only the necessary host interfaces. This **reduces the host kernel surface directly exposed to the workload**, though it does not guarantee absolute immunity to escapes.

The lesson **"Sandbox Runtimes and the gVisor Isolation Model"** belongs to the **Advanced Isolation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, connecting directly to image protection from build/registry, Pod Security, Linux capabilities, secrets, Kubernetes RBAC, RuntimeClass, runtime observability, and incident response.

### Learning Outcomes

Upon completion, learners will be able to:

1. Describe the syscall processing path in a standard container versus a gVisor sandbox.
2. Explain the roles of **runsc**, **Sentry**, **Gofer**, the host Linux kernel, and execution backends such as **systrap** or **KVM**.
3. Distinguish gVisor from **runc**, seccomp/AppArmor/SELinux, user namespaces, and VM-based sandbox models such as Kata Containers.
4. Identify workloads suited for gVisor and workloads with compatibility or performance risks that require verification.
5. Integrate gVisor with Docker/OCI and Kubernetes **RuntimeClass**, distinguishing runtime declaration from actual runtime verification.
6. Perform two safe labs with positive/negative tests, without attempting host exploitation or using production resources.
7. Design admission policies, node placement, observability, rollback, and incident response for sandboxed workloads.
8. Accurately explain why sandboxing does not replace image signing/provenance, RBAC, Secrets, network policies, and host hardening.

**Safety scope:** Instructions for modifying Docker or containerd configurations or installing runtimes are intended only for **platform admins with privileges on test nodes**. Do not change the cluster's default runtime, do not start privileged Pods, and do not test dangerous syscalls on production nodes to "prove" that a sandbox can be broken.

## 2. Security Boundary: From Application to Host Kernel

### 2.1. Standard Linux Container

~~~mermaid
flowchart TD
    APP["Application inside container"] --> SYS["Linux syscall ABI"]
    SYS --> HOST["Host Linux kernel"]
    HOST --> VFS["Filesystem / network / process / devices"]
    OCI["OCI runtime such as runc"] --> NS["Namespaces, cgroups, mounts, capabilities"]
    NS --> HOST
    PSS["Seccomp / AppArmor / SELinux / Pod Security"] --> HOST
~~~

Standard containers share the host kernel but have isolation mechanisms:

- **Namespaces**: create separate views for processes, networking, mounts, PIDs, users, IPC, and other supported resources.
- **Cgroups**: manage and limit CPU, memory, PIDs, or other resources.
- **Linux capabilities**: divide root privileges into smaller groups of permissions.
- **Seccomp**: filters syscalls according to allow/deny/trap policies depending on configuration.
- **LSM**: AppArmor/SELinux can restrict read/write permissions, sockets, and other actions depending on policy.
- **Filesystem mounts**: limit the paths a container can see and write permissions.
- **OCI runtime**: configures the execution environment according to the OCI Runtime Specification.

These layers are important and must continue to be used. However, an allowed syscall can still trigger code in the host kernel. The gVisor sandbox reduces the portion of the syscall API from the application that must be handled directly by the host kernel.

### 2.2. Additional Boundary of gVisor

~~~mermaid
flowchart TD
    APP["Application in sandbox"] --> ABI["Linux syscall ABI seen by application"]
    ABI --> SENTRY["gVisor Sentry — user-space application kernel"]
    SENTRY --> NET["Virtualized network stack and resources"]
    SENTRY --> GOFER["Gofer / filesystem access mediation"]
    SENTRY --> PLATFORM["Platform backend: systrap / KVM / other supported types"]
    GOFER --> HOST["Host Linux kernel"]
    PLATFORM --> HOST
    NET --> HOST
    RUNSC["runsc — OCI runtime and sandbox management"] --> SENTRY
    CRI["Docker / containerd / CRI"] --> RUNSC
    PSS["Pod Security, seccomp, LSM, capabilities, RBAC"] --> CRI
~~~

**Reading the diagram accurately:**

1. The application inside gVisor still sees a **Linux-like** interface and runs as a normal process/container workload at the application level.
2. **Sentry** implements/virtualizes most of the kernel behavior the application needs. It is not a separate Linux kernel running as a conventional guest OS.
3. **Gofer** assists in mediating access to the host filesystem according to the gVisor model and configuration; filesystem implementation paths may vary by version/backend.
4. The **platform backend** is how Sentry isolates and intercepts/forwards workload activity to Sentry, while also coordinating exposure to the host kernel.
5. gVisor still must use a subset of host syscalls and resources to operate. If the host kernel, hypervisor, runtime, or Sentry/Gofer itself contains vulnerabilities, this boundary can still be compromised.
6. Docker/Kubernetes, network/volume, and PodSpec choices determine what the sandbox is allowed to access in the first place.

**Do not interpret** "gVisor emulates Linux syscalls" as "all syscalls are blocked" or "the application has no contact whatsoever with the host kernel." gVisor is **an additional isolation layer**, not an absolute proof of security.

## 3. Key Components of gVisor

### 3.1. runsc — OCI Runtime

**runsc** is the runtime that implements the OCI interface for gVisor. In a suitable environment, Docker/containerd can select runsc instead of the default OCI runtime when creating a container or sandbox.

Typical roles:

- Receives the bundle/container configuration from the container engine and creates the sandbox.
- Prepares the Sentry process and related components.
- Manages start/stop lifecycle, console/logs, and sandbox resources within runtime capabilities.
- Connects with the host system for networking, filesystems, and resource constraints.
- Integrates with the container engine via supported runtime/shim mechanisms.

**runsc does not automatically become a Kubernetes RuntimeClass** after installing the binary. The node's container runtime/CRI must be configured with an appropriate **handler**, and then the cluster must have a RuntimeClass referencing that handler.

### 3.2. Sentry — User-Space Application Kernel

**Sentry** is the core of gVisor:

- Receives and handles many syscalls from applications inside the sandbox.
- Provides kernel concepts such as processes, filesystem interfaces, signals, sockets, and scheduling within gVisor's supported scope.
- Controls the process's view of interfaces such as parts of **/proc** and virtualized resources.
- Reduces the need to pass application syscalls directly to the host kernel.
- Forwards genuinely needed operations to host components through controlled paths.

Sentry cannot be treated as a complete implementation equivalent to every Linux kernel version: syscalls, flags, devices, ioctls, BPF, ptrace, performance counters, and specialized kernel features may be **missing**, **behave differently**, or have performance limitations. You must test against the specific gVisor version and workload.

### 3.3. Gofer — Filesystem Access Mediation

An application may read the image rootfs, write to data volumes, or open other paths. gVisor uses the **Gofer** mechanism and configured filesystem paths to limit how Sentry interacts with the host filesystem.

- Gofer can handle file access requests over an interface used by Sentry.
- Filesystem execution and sharing/mount mechanisms depend on the release/runtime options; not every file path has to traverse a fixed protocol.
- Performance optimization settings such as direct file access paths can alter performance and security characteristics; they must be reviewed for the exact version.
- Protections via mount permissions, read-only mounts, owner/group, SELinux/AppArmor, and volume boundaries remain important.

**Do not grant a hostPath to /var/lib/kubelet, /run/containerd, or /etc/kubernetes and assume Gofer automatically makes it safe.** Even through a sandbox, data granted access remains at risk of leakage or modification according to the granted permissions.

### 3.4. Network Stack

gVisor can provide a **userspace network stack (Netstack)** or networking paths appropriate to the runtime configuration. The application still opens sockets and uses TCP/UDP via supported Linux interfaces, but packet processing, routing, host networking, and CNI integration may differ from a standard container.

Points to check:

- Pod-to-Pod/Service, DNS, localhost, and sidecars if present.
- NetworkPolicy/CNI and DNAT/SNAT proxies on the actual dataplane.
- Throughput, latency, connection counts, UDP/TCP, and connection tracking.
- eBPF network monitoring: tools directly observing syscalls in the host kernel may see **different** behavior than what occurs inside Sentry.
- hostNetwork/node-local services and privileged paths must be restricted independently.

**gVisor is not a network firewall.** It does not automatically turn a Pod permitted full Internet egress into a Pod with an egress allowlist.

### 3.5. Systrap and KVM Are Backends, Not Absolute Guarantees

gVisor supports different execution/isolation methods depending on the release and configuration:

| Backend/platform | Core idea | What needs evaluation |
| --- | --- | --- |
| **systrap** | Traps syscalls from the application to Sentry using a backend-supported Linux mechanism, rather than letting application syscalls go straight to the host kernel as in traditional containers | Host kernel support, syscall overhead, isolation characteristics, and version |
| **KVM** | Uses the host's hardware virtualization/KVM mechanism to provide another way of running the sandbox | Whether host has **/dev/kvm** and proper permission policies, overhead, nested virtualization |
| **Legacy/other backends** | May exist in certain versions or maintenance states | Use only according to the documentation and support matrix of the actual release |

**Terminology note:** gVisor's KVM backend **does not mean** it automatically deploys a full Linux guest VM like the Kata Containers model. Both may use virtualization mechanisms, but their architectures, guest components, and syscall/FS paths differ. A backend chosen for performance does not automatically create stronger policy if the container is still granted broad hostPath/Secrets permissions.

Do not claim systrap is always faster than KVM or vice versa across all workloads. Syscall latency, I/O ratio, caching, host kernel/CPU, and topology determine actual results.

## 4. Path of a Syscall: Where Does It Differ?

Suppose an application inside a Pod needs to open a configuration file and send a TCP request.

### 4.1. With a Standard runc Container

~~~mermaid
sequenceDiagram
    participant A as App process
    participant K as Host Linux kernel
    participant FS as Host/container filesystem
    participant N as Network dataplane
    A->>K: openat/read
    K->>FS: Filesystem operation per namespaces/LSM
    FS-->>K: Result
    K-->>A: File descriptor/data
    A->>K: socket/connect/send
    K->>N: Networking per netns, policy, route
    N-->>K: Result
    K-->>A: Return
~~~

The host kernel must implement the syscalls sent by the application, even though namespaces, seccomp, and LSMs can limit the scope of actions.

### 4.2. With gVisor

~~~mermaid
sequenceDiagram
    participant A as App in sandbox
    participant S as Sentry
    participant G as Gofer / host mediation
    participant K as Host Linux kernel
    participant N as Network / storage
    A->>S: openat/read via sandbox syscall interface
    S->>G: Request data per sandbox permissions
    G->>K: Required host operations
    K->>N: Access actual resource
    N-->>G: Result
    G-->>S: Mediated result
    S-->>A: Linux-compatible result
    A->>S: socket/connect/send
    S->>K: Required host operations per backend
    K-->>S: Result
    S-->>A: Return
~~~

This diagram is **simplified**: gVisor has multiple optimization paths; one should not assume every syscall follows every exact step on every version. The security significance is that the application **does not directly control the entire host kernel syscall surface** as in the standard container model.

### 4.3. Shifting the Trust Surface, Not Eliminating It

With gVisor, an attacker can focus on:

- Vulnerabilities or incorrect logic in Sentry's syscall implementation.
- Protocols/communication paths between Sentry and Gofer.
- Host operations performed by the sandbox, the host kernel, or virtualization mechanisms.
- Bugs in runtime/containerd/CRI when creating sandboxes or mounting volumes.
- Pod configurations that grant inappropriate host namespaces/volumes/devices.
- ServiceAccount tokens, cloud IAM, or data that the application is **permitted** to read.

**Reducing attack surface** is not equivalent to **reducing all risk to zero**. You must update gVisor/runc/containerd/host kernel, restrict administrative privileges, and protect the image distribution pipeline.

## 5. Comparing gVisor with runc, VM Sandboxes, and Hardening Mechanisms

| Criterion | Standard Linux Container (runc) | gVisor (runsc) | VM-Based Sandbox, e.g., Kata Containers |
| --- | --- | --- | --- |
| Core model | Processes isolated by namespaces/cgroups, sharing host kernel | Sentry provides kernel-like syscalls in user space, mediating host operations | Guest kernel/VM separated from host via hypervisor |
| Application syscalls | Many syscalls go directly to host kernel | Many syscalls are handled via Sentry | Syscalls handled by guest kernel; hypervisor enforces boundary with host |
| Host kernel surface | Depends on namespaces/seccomp/LSM and allowed syscalls | Reduces direct exposure through application kernel layer | Depends on hypervisor, guest/host integration, and virtual devices |
| Linux compatibility | Usually closest to host kernel | Has differences for certain syscalls/devices/kernel features | Has a relatively complete guest kernel, though still dependent on VM/device support |
| Startup/footprint | Usually low | Adds sandbox overhead, depending on workload | Adds boot/memory/guest overhead, depending on technology |
| I/O/syscall overhead | Usually low on host syscalls | Can be higher for syscall-heavy/file I/O workloads | Depends on guest/host interface, virtio, filesystem sharing |
| Network observability | Host eBPF/syscall tools usually see extensive kernel activity | Activity inside Sentry may not appear like traditional host syscalls | Host sees guest boundary; requires guest/VM-aware telemetry |
| Default protection | Only as strong as runtime/host configuration | Adds sandbox boundary; still needs policy/permissions | Adds VM boundary; still needs policy/permissions |
| Workload suitability | Trusted, hardened standard applications | Less-trusted code, multi-tenant, compatible runtime jobs | Needs separate kernel/VM boundary and guest-level compatibility |

**Do not rank "gVisor is always safer than Kata" or "VM is always better in every case."** Choose based on threat model, kernel interface support, compliance requirements, performance, operations, workload identity, and actual measurement.

### 5.1. gVisor Does Not Replace seccomp, AppArmor, or SELinux

- **Seccomp:** Limits syscalls a process can use at the kernel/sandbox capability layer; which policy takes effect depends on the runtime. Use appropriate seccomp for the workload and runtime, and test compatibility.
- **AppArmor/SELinux:** Restricts filesystem/process access according to supported security labels/profiles; can protect runtime/gofer/host processes. Must be configured appropriately for how gVisor runs.
- **Linux capabilities:** Reduces process privileges; a sandbox does not automatically make a container with **SYS_ADMIN** or **privileged** low-risk.
- **User namespaces/rootless:** Can remap UIDs or restrict host privileges; different from Sentry handling syscalls.
- **Pod Security Standards:** Restricts PodSpecs that break isolation; gVisor does not replace Pod Security Admission.

An organization can combine multiple layers, but must **measure actual effectiveness**. Do not blindly copy a seccomp profile if the runtime requires different host operations.

### 5.2. When Should gVisor Be Considered?

Reasonable use cases:

1. Platforms running code submitted by multiple customers that still require tight permission boundaries and resource limits.
2. CI/test runners processing untrusted code (still needing isolation from signing/deploy secrets).
3. Batch jobs processing external plugins or scripts with time and network limits.
4. Certain multi-tenant workloads needing to reduce the host syscall attack surface.
5. Web services with risky native dependencies or exposed data planes, after compatibility testing.

Examples requiring **deep evaluation**, not enabling by default:

- Applications requiring eBPF, kernel-level ptrace/debugging, perf tracing, or kernel modules.
- GPU/accelerator/device passthrough, specialized ioctls, or userspace drivers tied to the kernel.
- High-performance packet processing, DPDK, SR-IOV, or specialized networking.
- Filesystem/FUSE, inotify/fanotify, mmap, lock semantics, or volume backends with strict semantics requirements.
- Databases with heavy fsync, latency-sensitive storage, high throughput, or workloads requiring rare syscalls.
- Service meshes or sidecars requiring iptables/NET_ADMIN, hostNetwork/hostPID.
- Security/infrastructure agents intentionally monitoring the host kernel or using privileged mounts.

**Evaluate by workload type and runtime version**, do not conclude solely from whether the application "can start."

## 6. Designing a Threat Model for Sandboxes

### 6.1. Assets to Protect

| Asset | Consequence if exposed | Controls outside gVisor |
| --- | --- | --- |
| Host kernel/node OS | Impact across multiple Pods, node credentials | Patching, host firewall, LSM, node hardening, monitoring |
| Container runtime socket | Ability to manage containers or mount host | Never expose socket to Pods, host permissions |
| Kubelet kubeconfig and node certificates | Impersonate node or access node-authorized resources | No sensitive hostPath, credential rotation |
| Kubernetes ServiceAccount token | API access per Pod RBAC | automount false when unneeded, short-lived tokens, RBAC |
| Cloud metadata/node IAM | Access cloud resources outside workload scope | Workload identity, metadata hardening, least-privilege IAM |
| Pod PVC/Secret mounts | Business data leakage | Volume scope, ACLs, encryption, secret rotation |
| Network access from Pod | Lateral movement/egress exfiltration | Default-deny NetworkPolicy, DNS/egress controls, app auth |
| CI signing keys and registry credentials | Supply-chain compromise | KMS, signed images/provenance, pipeline separation |

### 6.2. Questions the Threat Model Must Answer

1. Can an attacker execute arbitrary code **inside** the container?
2. Can an attacker create/modify PodSpecs, images, volumes, or ServiceAccountName?
3. What data resides on the same host/Pod/volume and requires tenant isolation?
4. What syscall, device, mount, or network escape surfaces does the runtime expose that gVisor does not support or protect?
5. Is the node dedicated to untrusted workloads? If the node also hosts privileged control-plane agents, how does the impact change?
6. Are there cross-tenant protection requirements that exceed the capabilities of a shared-kernel node?
7. If the runtime errors or crashes, what happens to the Pod, PVC, retries, message processing, and availability?
8. Can activity in Sentry/Gofer be observed and correlated with host telemetry during an investigation?
9. Is RuntimeClass enforced by admission, or can a tenant choose a less isolated runtime?
10. When the runtime image or containerd shim is updated, are there canary/rollback plans?

**Output:** A permission matrix, compatibility matrix, trusted node list, admission rules, test cases, logging sources, and runbook. Simply setting `runtimeClassName` without answering these questions does not yet establish complete multi-tenant assurance.

## 7. Integrating gVisor with Docker/OCI: Operations and Configuration Risks

### 7.1. Installation Layers

~~~mermaid
flowchart TD
    CLI["docker run --runtime=runsc"] --> ENG["Docker Engine"]
    ENG --> CONFIG["Runtime registration managed by platform admin"]
    CONFIG --> RUNSC["runsc binary / OCI runtime"]
    RUNSC --> SENTRY["Sentry sandbox"]
    SENTRY --> HOST["Host kernel / filesystems / network"]
~~~

**All three conditions are required:**

1. The host has a suitable, trusted **runsc** binary installed whose source/version has been verified.
2. The Docker daemon has been configured by the platform admin to register the runtime named **runsc** (or another agreed name).
3. The container runner **explicitly specifies the runtime**, or platform policy selects it by default for the workload.

**Having the runsc binary on disk does not by itself prove Docker or Kubernetes is using gVisor.** If Docker reports **unknown or invalid runtime name**, investigate runtime registration; do not grant Pods access to the Docker socket to fix it themselves.

### 7.2. Descriptive Docker Configuration Sample

Logical example (not a procedure for directly editing files in production):

~~~json
{
  "runtimes": {
    "runsc": {
      "path": "/usr/local/bin/runsc"
    }
  }
}
~~~

The path is an **example**. Docker configuration, CLI binaries, platform flags, and runtime registration methods depend on OS/distribution/version; actual daemon configuration may contain many other fields. **Do not overwrite daemon.json** with just this fragment, as it may prevent Docker from starting or wipe existing runtime configurations.

Platform team workflow requirements:

1. Identify the source of truth for daemon configuration.
2. Pin and verify the approved gVisor/runsc release.
3. Deploy on a test host or dedicated node pool, with rollback.
4. Verify the runtime appears in **docker info**.
5. Run a workload without host privileges, verifying runtime selection and operation.
6. Check logs, metrics, resource utilization, and compatibility.
7. Only then consider production rollout.

### 7.3. Why Not Change the Host-Wide Default Runtime Immediately?

A Docker/containerd host may simultaneously run monitoring agents, build jobs, CI, privileged containers, or other systems. Changing the default runtime can cause workloads incompatible with gVisor to fail to start or misbehave. A cautious rollout approach:

- Use **explicit runtime selection** for reviewed workloads.
- Use dedicated node pools/test runners when handling high volumes of untrusted code.
- Maintain a fallback path to the standard runtime for authorized workloads, with a designated owner.
- Do not allow an attacker themselves to choose a weaker runtime if a workload is subject to a mandatory sandbox policy.

**Administrative note:** Access to the Docker socket is typically equivalent to very broad container-management privileges on the host. All Docker lab actions require a test environment and authorized personnel.

## 8. Kubernetes RuntimeClass and CRI Sandboxes: The Real Integration Path

### 8.1. RuntimeClass Does Not Install a Runtime

Kubernetes uses **RuntimeClass** to select the runtime handler for a Pod. RuntimeClass is a **cluster-scoped** object:

~~~yaml
# Structural example prepared by PLATFORM ADMIN; DO NOT apply if cluster does not yet support it.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: runsc
handler: runsc
~~~

The **handler: runsc** field must match the handler name configured in the **node's container runtime/CRI**. **There is no universal guarantee** that every cluster has this handler, or that gVisor is always named **runsc**. Depending on the distro, it may use **gvisor**, a custom name, or another shim/config.

If a Pod sets **runtimeClassName: runsc** and the scheduler places it on a node lacking the corresponding handler, the Pod may fail to create its sandbox/container and report errors in Events. **A successful kubectl apply does not prove execution under Sentry.**

### 8.2. RuntimeClass Selection Flow

~~~mermaid
sequenceDiagram
    participant U as Admin/CI
    participant API as Kubernetes API server
    participant RC as RuntimeClass policy
    participant SCH as Scheduler
    participant N as Node kubelet + CRI
    participant R as runsc/gVisor
    U->>API: Create Pod spec.runtimeClassName=runsc
    API->>RC: Admission/defaulting/checks
    API-->>U: Accepted if API/policy permits
    API->>SCH: Pod awaits scheduling
    SCH->>N: Select matching node
    N->>N: Lookup runtime handler runsc
    N->>R: Create sandbox using configured runtime
    R-->>N: Container/sandbox status
    N-->>API: Pod conditions, container statuses
~~~

Some clusters additionally configure **scheduling.nodeSelector/tolerations** in RuntimeClass to target only sandbox-capable nodes. **overhead** configuration can also reflect Pod sandbox costs for scheduler/quota accounting where appropriate. This is the platform's responsibility; users should not assume every node has gVisor.

### 8.3. Node Scheduling Can Depend on RuntimeClass

Example when the platform has applied a trusted label to the gVisor node pool:

~~~yaml
# Example RuntimeClass maintained by platform admin.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: runsc
handler: runsc
scheduling:
  nodeSelector:
    sandbox-runtime: gvisor
~~~

Nodes must be **properly labeled by the platform admin** and have the gVisor handler installed. If the organization protects labels with NodeRestriction, labels/namespaces reserved for admins must be designed accordingly; **do not trust labels that an untrusted kubelet can set itself**.

Resource scopes affected by Pod scheduling:

- Node pool has the right label/toleration but lacks runsc installed → Pod sandbox creation fails.
- Node has runsc but RuntimeClass nodeSelector does not match → Pending/Unschedulable.
- Node just upgraded the gVisor shim causing a compatibility issue → only Pods selecting that runtime are affected if pools are well separated.
- RuntimeClass is modified or deleted → rollout/recreation behaves differently; requires RBAC/audit.

### 8.4. Who Is Allowed to Select or Bypass a Runtime?

A tenant with **create pods** permission can typically specify **runtimeClassName** in a PodSpec if admission does not restrict it. Standard Kubernetes RBAC **does not provide a universal built-in "use runtimeClass X" permission** across versions to bind that selection by default.

If a workload is **required** to run under gVisor, admission policy must:

1. Identify which namespaces, ServiceAccounts, labels, or workload identities belong to the mandatory-sandbox group.
2. Require the correct **runtimeClassName**; disallow omitting it or switching to a less-isolated runtime.
3. Protect permissions to modify PodSpecs, namespace labels, and admission policies.
4. Restrict privileged mode, hostPath, host namespaces, and dangerous capabilities.
5. Audit when non-compliant requests occur or when a RuntimeClass is modified.

Runtime selection is a **policy trust boundary**, not merely a performance option. The RuntimeClass name in YAML only describes the request sent to the API; evidence that the actual CRI handler is running is required.

### 8.5. PodSpec Does Not Guarantee All Fields Are Compatible

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandboxed-example
  namespace: app-lab
spec:
  runtimeClassName: runsc
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
~~~

**This is an illustrative example and will not run if the RuntimeClass and namespace have not been prepared.** Production must pin scanned/signed image digests, verify supply-chain provenance, authenticate registries, select appropriate StorageClass/NetworkPolicy, and measure sandbox memory/CPU overhead. gVisor itself does not automatically supply resource requests/limits, seccomp, ServiceAccount least privilege, or network isolation.

## 9. Filesystem, Secrets, Process, and Network Boundaries with gVisor

### 9.1. Filesystem and Volumes

A gVisor Pod may be provisioned with a root filesystem from the image, **emptyDir**, PVC, ConfigMap, Secret, or other volumes depending on runtime/kubelet/driver support. These volumes have their own access controls:

- **readOnlyRootFilesystem: true** prevents writes to the rootfs, but does not prevent writes to mounted **emptyDir/PVC** volumes.
- **fsGroup/runAsUser/runAsGroup** still govern file permissions, though mount/Gofer mechanisms may produce behavioral differences requiring testing.
- Sensitive **hostPath** mounts must never be exposed to an application just because the Pod runs on gVisor.
- **CSI volumes**, Unix file locking, inotify, mmap, chmod/chown, symlinks, and performance must be tested if the workload relies heavily on them.
- **Secret projections** into a Pod remain data that the process can read according to permissions. If compromised, an attacker can still retrieve mounted credentials.
- With multiple containers in the same Pod, IPC/network/volume sharing depends on Pod configuration; do not treat gVisor as creating a strong tenant boundary between containers **inside the same Pod**.

### 9.2. Process and Linux Syscall Semantics

gVisor attempts to emulate necessary Linux behavior, but some syscalls may:

- Operate with different semantics from the host kernel.
- Return **ENOSYS**, **EPERM**, or other errors if unsupported or denied by policy.
- Incur significant overhead on workloads with heavy context switching or filesystem operations.
- Behave differently across systrap/KVM, runsc versions, and host kernels.
- Interact differently with debuggers, profilers, or security agents.

**Do not fix every EPERM error with privileged mode or capabilities.** You must distinguish unsupported syscalls, file permissions, seccomp/LSM, Pod Security, missing devices, and application bugs. Options include updating to a tested gVisor version, swapping libraries, adjusting feature usage, or moving a classified workload to a different node/runtime.

### 9.3. Networking, DNS, and Egress Policies

gVisor can provide application-suitable networking, but **Kubernetes NetworkPolicy remains a separate layer**. In production:

- Default-deny ingress/egress for classified Pods, then open only required DNS/Services.
- Verify the CNI enforces policies for gVisor Pods; do not test only with runc Pods.
- Measure DNS, TCP/UDP, gRPC, TLS handshakes, keepalives, HTTP/2, timeouts, and network proxies.
- Restrict node-local DNS, cloud metadata, and host endpoints via host firewall/CNI host policies according to the platform.
- Do not allow sandboxed workers arbitrary Internet egress to download and execute uncontrolled scripts.
- Do not disable TLS verification when service networking hits issues.

### 9.4. Kubernetes Identity Does Not Change with the Runtime

A Pod's ServiceAccount identity and Kubernetes RBAC **do not automatically change** when attaching the `runsc` RuntimeClass. A ServiceAccount token granted **get secrets** or **nodes/proxy** permissions remains highly sensitive even if the app runs in gVisor. If the app does not need the Kubernetes API, use:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

This is only a PodSpec fragment. A Pod can still explicitly declare a projected token volume or receive cloud identity via other mechanisms if the Pod creator has permission; admission and workload identity policies must be controlled independently.

### 9.5. Devices and Host Integration

Devices such as GPUs, FUSE, block devices, or specialized ioctls may require dedicated support or be incompatible with gVisor. **Do not expose /dev/kvm, /dev/fuse, /dev/net/tun, or all of /dev into an application Pod as a default troubleshooting measure.** The node runtime/host's permission to use the KVM backend is distinct from giving a workload inside the sandbox direct access to that device.

## 10. Lab A — Docker Running BusyBox via runsc and Verifying Runtime

### 10.1. Objectives, Limits, and Prerequisites

This lab does not install gVisor. It only runs **if** a test Docker host already has the **runsc** runtime installed and registered by a platform admin. Steps:

1. Check whether the runtime is advertised by Docker.
2. Run a BusyBox container with **--runtime=runsc** and reduced-privilege security options.
3. Read Docker metadata to confirm **runtime selection**.
4. Verify UID/GID, read-only root filesystem, and writable tmpfs.
5. Negative test: the application cannot write to system paths under its granted permissions.
6. Compare the same test against the default runtime and explain the limitations of the result.

**Do not use this lab to test container escapes, kernel exploits, host mounts, network scans, or secret leakage.** Commands apply only on a test host where you have permission to operate Docker and sufficient capacity. Anyone with Docker socket access must be treated as a host-administrative principal with significant privileges.

The resource name **gvisor-lab-002** is reserved solely for this exercise; if that name already exists and belongs to someone else, do not delete or overwrite it.

### 10.2. Read-Only Preflight

~~~bash
# On an authorized test Docker host.
docker version
docker info --format '{{json .Runtimes}}'

# If the runsc binary is in PATH, inspect version only.
runsc --version
~~~

**Expected:** In **docker info**, the runtimes list includes **runsc** or the name announced by the platform. **runsc --version** may not be in PATH even if the daemon registered an absolute path; do not rely solely on that command. If the runtime is not installed/registered or has a different name, **stop the lab and record BLOCKED: RUNTIME_NOT_AVAILABLE**; do not modify production daemon config.

### 10.3. Create a Test Container Under gVisor

~~~bash
docker run -d \
  --name gvisor-lab-002 \
  --runtime=runsc \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    echo "gVisor isolated workload demo"
    id
    sleep 3600
  '
~~~

Intentional attributes:

- **--runtime=runsc** requests Docker to select the registered runtime named runsc.
- **--network none** prevents external traffic so the UID/FS check does not touch other systems.
- **--user 10001:10001** avoids a root process.
- **--cap-drop ALL** and **no-new-privileges** reduce Linux privileges.
- **--read-only** makes the root filesystem non-writable.
- **--tmpfs /tmp** provides a properly scoped temporary write path without mounting hostPath.
- **busybox:1.36** is a demo image only; production requires pinning digests/signed images.

If the command reports **unknown runtime**, **container creation failed**, or the sandbox fails to start, inspect the error and check platform support; do not change the default runtime, enable privileged mode, or mount the socket to work around the issue.

### 10.4. Verify Docker Selected runsc

~~~bash
docker inspect gvisor-lab-002 \
  --format 'Configured runtime={{.HostConfig.Runtime}}'

docker inspect gvisor-lab-002 \
  --format 'Running={{.State.Running}} Status={{.State.Status}}'

docker logs gvisor-lab-002
~~~

**Expected:** **Configured runtime=runsc**, **Running=true**, and logs showing UID/GID 10001. Note: **Docker HostConfig.Runtime** indicates the runtime requested/selected by Docker, not an independent report verifying every Sentry/Gofer component. For deep verification on the node, use platform-managed gVisor and container runtime telemetry/logs/versions.

### 10.5. Positive Test: Writing in the Approved Location

~~~bash
docker exec gvisor-lab-002 sh -ec '
  test "$(id -u)" = "10001"
  test "$(id -g)" = "10001"

  printf "hello sandbox\n" > /tmp/marker
  test "$(cat /tmp/marker)" = "hello sandbox"

  echo "PASS: non-root UID/GID and approved tmpfs"
'
~~~

**Expected:** Test PASSES. This proves the process UID/GID and tmpfs permissions inside the container were appropriately configured; **it does not by itself prove the sandbox cannot be escaped**.

### 10.6. Negative Test: Cannot Write to Root Filesystem

~~~bash
docker exec gvisor-lab-002 sh -ec '
  if touch /etc/should-not-be-writable 2>/dev/null; then
    echo "FAIL: unexpected write to protected rootfs"
    exit 1
  else
    echo "PASS: rootfs write denied as configured"
  fi
'
~~~

**Expected:** PASS because **touch** is denied. This result primarily checks **read-only rootfs and non-root permissions**, not the correctness of syscall mediation. The same check on runc with equivalent settings can also PASS; do not use it to claim gVisor achieves security measured by exploit resistance.

### 10.7. Controlled Comparison with Default Runtime

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    id
    printf "baseline\n" > /tmp/marker
    test "$(cat /tmp/marker)" = "baseline"
    echo "PASS: baseline workload functionality"
  '
~~~

If the host Docker defaults to runc, this serves as a runc control; **verify the actual default runtime**, do not infer it. The purpose is to compare **basic operational compatibility**, not a security benchmark. Two PASS results do not prove the two runtimes have identical attack surfaces.

### 10.8. Properly Clean Up Lab Resources

~~~bash
docker rm -f gvisor-lab-002
~~~

Remove only the container created by the lab. Do not use **docker system prune** or **docker volume prune**, do not modify runtime registration, and do not delete other people's containers. If the test Pod/container fails to run, record the error message (redacting tokens/sensitive paths) as compatibility evidence.

## 11. Lab B — Kubernetes RuntimeClass: Sandboxed Pod and Control Pod

### 11.1. Prerequisites

The Kubernetes lab should only be run if:

- The test/staging cluster already has **runsc** configured on nodes via CRI.
- The platform team has created a RuntimeClass (e.g., named **runsc**) and confirmed which node pool supports it.
- Learners have permission to create namespaces/Pods and run **kubectl exec/logs** in the lab namespace; **not having permission to modify cluster runtime handlers** is normal.
- CNI/DNS and the test image registry are working; **busybox:1.36** is approved or available.
- Pod Security Admission policies, node labels, and runtime selection policies are communicated by the platform team.
- The namespace named **gvisor-isolation-lab-002** does not already exist or belongs exclusively to the learner. If the name conflicts with another resource, choose a new name and update all manifests/commands consistently.

**If any mandatory prerequisite is not met, stop at preflight and report BLOCKED rather than installing runsc on a production node.**

### 11.2. Non-Mutating Preflight

~~~bash
# Viewing RuntimeClass is cluster-scoped; if Forbidden, ask the platform admin.
kubectl get runtimeclass
kubectl get runtimeclass runsc -o yaml

# If the platform has confirmed the node pool, inspect permitted node labels/status only.
kubectl get nodes --show-labels

# Check current permissions in the test namespace (if it already exists).
kubectl auth can-i create pods --namespace=gvisor-isolation-lab-002
~~~

**The handler and RuntimeClass name must match the actual cluster.** If the RuntimeClass has a different name, update **runtimeClassName** in the manifests below. If the RuntimeClass does not exist, do not create it by default because it is only meaningful when node CRI support is present.

When the platform provides appropriate inspection commands, record the node handler, runsc version, backend, and RuntimeClass scheduling. Do not use a single **kubectl get runtimeclass** output to claim every node supports gVisor.

### 11.3. Test Namespace with Pod Security Restricted

Save the manifest to **namespace-gvisor-lab-002.yaml** in a personal lab directory, not inside the lesson repository:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gvisor-isolation-lab-002
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

~~~bash
# Use only when the namespace does not exist and you are allowed to create namespaces.
kubectl apply -f namespace-gvisor-lab-002.yaml

kubectl get namespace gvisor-isolation-lab-002 --show-labels
~~~

**Warning:** Do not apply this manifest to a namespace containing other people's resources to alter Pod Security labels. Some managed clusters already enforce an equivalent or stronger policy; in that case use the platform-approved environment conditions without disabling policies.

### 11.4. gVisor Pod with Security Baseline

Save as **pod-gvisor-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-app
  namespace: gvisor-isolation-lab-002
  labels:
    app: sandbox-demo
spec:
  runtimeClassName: runsc
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Sandbox pod started"
          id
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

**Note on memory limits:** gVisor can incur sandbox overhead compared to native workloads. The numbers in this manifest are for lightweight demonstration only; if the process/Sentry creating the sandbox hits OOM or resource shortages, do not raise limits recklessly. The platform must measure and configure requests/limits and RuntimeClass overhead for actual workloads.

### 11.5. Default-Runtime Control Pod

Save as **pod-default-002.yaml**, **without runtimeClassName**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-app
  namespace: gvisor-isolation-lab-002
  labels:
    app: default-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Default runtime pod started"
          id
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

The control Pod **does not guarantee runc is used**, because the node's default runtime might be another sandbox type or have a custom configuration. When comparing, the platform team must confirm the actual handler from CRI; do not guess based on the absence of `runtimeClassName`.

### 11.6. Validate Manifests Before Creating Pods

~~~bash
kubectl apply --dry-run=client -f pod-gvisor-002.yaml
kubectl apply --dry-run=client -f pod-default-002.yaml

# When the cluster supports server-side dry-run and the namespace already exists:
kubectl apply --dry-run=server -f pod-gvisor-002.yaml
kubectl apply --dry-run=server -f pod-default-002.yaml
~~~

**Interpretation:** Client dry-run checks only client-side parsing/formatting. Server dry-run can check admission/validation at the API server; it **does not create a sandbox**, does not verify node runsc readiness, and does not prove syscalls are handled by Sentry. If server dry-run PASSES yet the Pod subsequently gets stuck in Pending/ContainerCreating, that is a scheduling/kubelet/CRI/runtime issue requiring separate investigation.

### 11.7. Create Pods and Check Status

~~~bash
kubectl apply -f pod-gvisor-002.yaml
kubectl apply -f pod-default-002.yaml

kubectl -n gvisor-isolation-lab-002 get pods -o wide

kubectl -n gvisor-isolation-lab-002 wait \
  --for=condition=Ready pod/sandbox-app --timeout=120s

kubectl -n gvisor-isolation-lab-002 wait \
  --for=condition=Ready pod/default-app --timeout=120s
~~~

**Expected:** Both Pods reach Ready when cluster/handler/limits are compatible. **If sandbox-app does not reach Ready, do not force the workload onto the default runtime** if the security requirement mandates gVisor. Check **describe**, Events, runtime handler availability, and version compatibility. In production, sandbox-required workloads must **fail closed** when the runtime is unavailable.

### 11.8. Positive Test: Basic Functionality and Writable Scratch

~~~bash
kubectl -n gvisor-isolation-lab-002 logs pod/sandbox-app
kubectl -n gvisor-isolation-lab-002 logs pod/default-app

kubectl -n gvisor-isolation-lab-002 exec sandbox-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "safe scratch\n" > /scratch/marker
    test "$(cat /scratch/marker)" = "safe scratch"
    echo "PASS: sandbox app identity and scratch"
  '

kubectl -n gvisor-isolation-lab-002 exec default-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "safe scratch\n" > /scratch/marker
    test "$(cat /scratch/marker)" = "safe scratch"
    echo "PASS: default app identity and scratch"
  '
~~~

These are **functional compatibility tests**, not exploit resistance tests. Both Pods passing indicates that BusyBox applets, process identity, and emptyDir work in both environments.

### 11.9. Negative Test: Cannot Write to Root Filesystem

~~~bash
kubectl -n gvisor-isolation-lab-002 exec sandbox-app -- \
  sh -ec '
    if touch /etc/forbidden-002 2>/dev/null; then
      echo "FAIL: root filesystem unexpectedly writable"
      exit 1
    fi
    echo "PASS: write to root filesystem denied"
  '
~~~

**Expected:** PASS in the sense that writes are blocked by the read-only rootfs and file permissions. Do not test host paths such as **/var/lib/kubelet**, runtime sockets, or device nodes. Do not modify the Pod to be privileged to check what happens.

### 11.10. Negative Admission Test: Privileged Pod Rejected by Restricted

A crucial part of defense-in-depth is that **gVisor does not make a privileged container valid by default**. Test only with **server-side dry-run**; do not create a privileged Pod.

Save as **pod-privileged-deny-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: gvisor-isolation-lab-002
spec:
  runtimeClassName: runsc
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f pod-privileged-deny-002.yaml
~~~

**Expected in a namespace with Pod Security Admission Restricted active:** The server rejects the request due to **privileged: true** (possibly along with other violations depending on the distribution). If the request is accepted, that indicates an **admission/PSS enforcement or scope issue**, not proof that gVisor permits privileged mode safely. Do not actually apply this manifest.

**Limitation:** This negative test proves admission rejects configurations violating Pod Security; it **does not** independently measure the strength of Sentry's syscall mediation layer.

### 11.11. Verifying RuntimeClass in PodSpec and Verifying on the Node Are Two Steps

~~~bash
kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}'

kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n gvisor-isolation-lab-002 describe pod sandbox-app

kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.status.containerStatuses[0].containerID}{"\n"}'
~~~

The result **spec.runtimeClassName=runsc** is **evidence of configuration intent**. To conclude that the sandbox was genuinely created by runsc, the platform team needs to check:

- The container runtime/CRI handler configuration on the **node selected by the scheduler**.
- Runtime/sandbox metadata and logs from CRI/containerd/kubelet linked to the Pod UID.
- Logs/version and health of runsc/gVisor where observable.
- Pod statuses, imageID/digest, and runtime changes if nodes were upgraded.

Exact node commands depend on the CRI/distribution; the platform can use **crictl pods**, **crictl inspectp** with valid sandbox IDs, and runtime logging systems. **Do not treat the contents of a containerID field or RuntimeClass name alone as sufficient proof that the host process is running inside gVisor.** Do not access the CRI socket from an application Pod or print node credentials in reports.

### 11.12. Recording Results and Cleanup

| Check | Expected when environment meets prerequisites | Must save |
| --- | --- | --- |
| RuntimeClass exists, handler matches | PASS | RuntimeClass YAML and verified node CRI config |
| Sandboxed Pod scheduled to right node | PASS | Pod nodeName/Events |
| Sandboxed Pod runs Ready | PASS | Conditions and logs |
| Process UID/GID | 10001/10001 | Output of **id** |
| Scratch volume write | PASS | Sample marker content |
| Root filesystem write | FAIL on write action | Negative test output |
| Privileged server-side dry-run | DENY by PSS Restricted | Admission reason |
| Node CRI confirms handler | PASS | Record from platform audit |
| App still uses right image digest/policy | PASS when evidence present | ImageID/signature/provenance gate |

~~~bash
# Only when the entire namespace was created by you and contains no one else's resources.
kubectl -n gvisor-isolation-lab-002 get pod,configmap,networkpolicy

kubectl delete namespace gvisor-isolation-lab-002
~~~

Cleanup must not delete the RuntimeClass or edit node configurations because they belong to the platform. Do not switch the Pod to the default runtime just to produce a "PASS" demo; if gVisor is unavailable, the result is **BLOCKED: RUNTIME_NOT_AVAILABLE**.

## 12. Controlled Compatibility and Performance Measurement

### 12.1. Testing "Pod Ready" Alone Is Insufficient

An application may start successfully under Sentry yet fail hours later because:

- A rare syscall is only invoked when processing specific data formats.
- Filesystem lock/rename/fsync or large-file operations behave differently.
- Sidecars require missing kernel features, ptrace, /proc, or network hooks.
- The network stack exhibits different latency under high TCP connection counts.
- Processes consume more memory/CPU due to sandbox overhead, exceeding quotas.
- Loggers/tracers cannot see internal syscalls, losing detection signals.
- Persistent volumes or CSI backends were not thoroughly tested with the workload.

You must use **representative workload tests**, not just BusyBox/sleep tests.

### 12.2. Compatibility Test Suite

| Category | Positive test | Negative/failure test |
| --- | --- | --- |
| Startup | Pod Ready and app health endpoint PASS | Missing runtime handler must fail closed |
| Filesystem | Read-only image, writing to allowed PVC/emptyDir, rename/fsync as needed | Writes outside allowed paths denied |
| Network | DNS, TCP/UDP, TLS, Service, required ingress/egress | Connections outside NetworkPolicy denied |
| Process | Threads/fork/signals and graceful shutdown work | Unsupported syscalls detected and classified |
| Sidecar | Mesh/logging/proxy operate properly | Do not grant NET_ADMIN/privileged to mask incompatibility |
| Secrets | Mount only needed secrets, rotate properly | Other Pods/SAs cannot read Secret |
| Resource | CPU/memory/latency stay within SLO | OOM/timeouts, pressure, and retries monitored |
| Observability | Traces/logs/flow metrics sufficient for investigation | Plan in place when host eBPF cannot see Sentry syscalls |
| Security | RuntimeClass/admission/Pod Security enforced | Empty/wrong RuntimeClass must DENY per policy |

**Do not intentionally induce OOM/DoS on shared nodes** for negative tests. Use approved load limits and quotas in staging or controlled simulation tools.

### 12.3. Fair Comparison with the Default Runtime

Hold constant:

1. **Same image digest**, not merely the same tag.
2. Same PodSpec except RuntimeClass and mandatory compatibility adjustments.
3. Same node class, CPU/memory/storage/network conditions as much as possible.
4. Same dataset, concurrency, warm-up, request pattern, and measurement timing.
5. Same resource requests/limits; account for overhead declared by RuntimeClass.
6. Measure at least startup time, p50/p95/p99 latency, throughput, CPU, RSS/memory, storage IOPS, and failure rate.
7. Compare unsupported features using runtime/log evidence; do not attribute every difference to security.

**There is no universal gVisor overhead factor valid for all workloads.** Compute-heavy, syscall-heavy, and filesystem-heavy workloads can yield very different results.

### 12.4. Choose Runtime by Profile, Not Intuition

- **Prefer sandbox:** Multi-tenant jobs, untrusted code, plugin execution, compatible workloads with large attack surfaces.
- **Consider sandbox:** Web APIs not requiring specialized kernel features, moderate-I/O batch jobs, workers handling sensitive data.
- **Requires benchmarking/exceptions:** fsync-heavy databases, HPC, GPUs, eBPF/host agents, low-latency packet processing, specialized FUSE/drivers.
- **Do not apply blindly:** Control-plane/CSI/CNI/system DaemonSets requiring host kernel or device capabilities not yet supported by gVisor.

If a different runtime is needed, it must be an **approved trust/compatibility decision**, not letting an app drop RuntimeClass to bypass policy.

## 13. Observability: Limits of Host eBPF and How to Supplement

### 13.1. Why Host Syscall Traces Differ from Native Containers

Host eBPF/syscall tracers typically observe syscalls occurring in the host kernel. With gVisor, many logical Linux syscalls of the application are handled inside **user-space Sentry**, so a host tracer may see the syscalls executed by Sentry/Gofer rather **than** all individual logical application syscalls as in a runc container.

This does not mean Sentry "hides everything" from observation. Other data sources can still include:

- Kubernetes API audit logs, Pod metadata, admission decisions.
- Application logs, structured traces/OpenTelemetry.
- NetworkPolicy/CNI flow logs and DNS logs along the packet path.
- runsc/Sentry/Gofer logs/metrics/tracing supported by the platform.
- Kubelet/containerd/CRI lifecycle and node audit logs.
- Host monitoring of Sentry/Gofer CPU/memory and actual host syscalls.

**Verify observability capabilities for your exact gVisor version**; do not assume Falco/eBPF tools or syscall detectors written for runc will accurately report every behavior inside Sentry.

### 13.2. Alerts to Design

| Signal | Risk | Action |
| --- | --- | --- |
| Sandbox-required Pod missing runtimeClassName | Policy bypass | Admission DENY, inspect change record |
| RuntimeClass modified/deleted or node handler changed | Runtime selection drift | Review cluster RBAC/config and rollout |
| Abnormal gVisor Sentry/Gofer crash or restart | Availability/possible exploit attempt | Preserve logs, correlate workload/image/node |
| Increase in unsupported syscalls after release | Compatibility regression | Compare image/driver/runsc versions, test in staging |
| Node missing handler leaving Pod Pending/ContainerCreating | Scheduling/runtime mismatch | Check node pool and RuntimeClass scheduling |
| Unexpected egress from sandbox worker | Exfiltration/lateral movement | CNI/DNS logs, isolate Pod, audit secrets |
| New privileged/hostPath/hostNetwork appearance | Loss of defense-in-depth | Admission/audit, revoke exception |
| Container image digest mismatches release | Supply-chain/runtime drift | Image verification, admission, IR |
| Sharp rise in CPU/memory overhead | Resource exhaustion | Scale/limit tuning per benchmark, check leaks |
| Critical host kernel/CRI/gVisor CVE | Sandbox escape exposure | Patch cadence, isolate node pool |

A useful alert requires metadata: **Pod UID, namespace, node, runtimeClassName, image digest, CRI handler, gVisor version, timestamp, and policy version**. Do not log private keys, tokens, or full Secrets.

### 13.3. Cross-Layer Correlation

~~~text
Layer A — Kubernetes API:
  PodSpec, RuntimeClass, ServiceAccount, Pod Security, NetworkPolicy

Layer B — Node/CRI/gVisor:
  Handler, runsc/Sentry health, sandbox ID, host mounts, logs, resource usage

Layer C — Application:
  Functional checks, DNS/TLS, filesystem behavior, app logs, performance

Conclusion:
  PASS only when security requirements + functional compatibility + runtime evidence all pass.
~~~

If Layer A passes yet the node cannot create a sandbox, do not consider the application protected. If Layer B passes yet the Pod has broad cloud IAM and sensitive hostPath mounts, those risks must still be remediated.

## 14. Production Operations and Admission Policy

### 14.1. Node Pool and RuntimeClass Ownership

Reference operational workflow:

1. Platform team selects a supported gVisor/runsc release and verifies artifacts.
2. Installs on a staging node pool via image/config management, not manual per-node edits.
3. Registers the CRI handler, verifies RuntimeClass and scheduling.
4. Applies managed node labels/tolerations to prevent incompatible workloads from scheduling onto the pool.
5. Establishes Pod Security Restricted or equivalent policy for tenant workloads.
6. Enforces admission requiring sandboxes for namespaces/trust classes in scope.
7. Blocks bypass paths via RBAC on PodSpec, namespace labels, and RuntimeClass/admission config.
8. Runs positive/negative tests before actual rollout.
9. Canaries by node pool/workload, monitors errors/latency, and prepares rollback.
10. Periodically updates the runtime, containerd, kernel, and trust roots, monitoring security advisories.

### 14.2. Principle-Based Illustrative Admission Policy

~~~yaml
# PSEUDOCODE, NOT a complete Kubernetes ValidatingAdmissionPolicy.
policy:
  scope:
    namespaces:
      - untrusted-jobs
      - customer-code
  podRequirements:
    runtimeClassName: runsc
    allowPrivileged: false
    allowHostNetwork: false
    allowHostPID: false
    allowHostIPC: false
    denyHostPath: true
    requireRunAsNonRoot: true
    requireSeccomp: RuntimeDefault
    dropCapabilities: [ALL]
    requireServiceAccountLeastPrivilege: true
  images:
    requireDigestPin: true
    requireTrustedSignatureAndProvenance: true
  failure:
    missingRuntimeClass: DENY
    invalidPolicy: DENY
  exception:
    requireOwner: true
    requireTicket: true
    requireExpiry: true
    scopeByWorkload: true
~~~

This is **only a design specification**. Fields such as **requireServiceAccountLeastPrivilege** and **requireTrustedSignatureAndProvenance** are not built-in attributes of a single Kubernetes policy object. Enforce using Pod Security Admission, ValidatingAdmissionPolicy, Kyverno/Gatekeeper/Sigstore policy controllers, or appropriate platform solutions, checking all resource paths and testing enforcement.

### 14.3. Guarding Against Sandbox Opt-Out

If a tenant has Pod creation permission in the **untrusted-jobs** namespace, they might try to:

- Omit **runtimeClassName**.
- Specify a different RuntimeClass while keeping the Pod label **sandboxed=true**.
- Create a Deployment/Job so a controller creates Pods bypassed by the policy.
- Modify namespace labels to escape policy scope.
- Run a privileged container or mount the runtime socket if admission fails to block it.
- Use a ServiceAccount/token with broad API server/Cloud IAM access.

Policies must rely on **protected identity and scope**, covering Pod creation/updates and controller paths, never trusting caller-set annotations. **Runsc does not replace admin/CI security.**

### 14.4. Exception Management

An exception for an incompatible workload requires:

- ID, owner, and evidence-backed justification (syscall/device/performance).
- Specific namespace/workload/image digest.
- Approved alternative runtime and node pool.
- Compensating controls: Pod Security, RBAC, network policy, signed images, host hardening.
- Expiration date and periodic review.
- Metrics/auditing and a rollback/incident plan.

**Do not** revert the entire cluster to the default runtime because a single DaemonSet is incompatible. Protect tenant workloads with dedicated policies and isolate components needing high host privileges.

## 15. Common Errors and Troubleshooting

| Symptom | Possible cause | Safe verification |
| --- | --- | --- |
| Docker reports **unknown runtime runsc** | runsc not registered in Docker daemon | Check **docker info** and platform-managed configuration |
| Docker fails to create container despite runsc | Runtime/host kernel/flags version or image incompatible | Runtime logs, supported platforms, image config |
| Pod Pending with runtimeClassName runsc | No matching node per scheduling/taints | Describe Pod, RuntimeClass scheduling, node pool |
| Pod ContainerCreating fails sandbox | Missing CRI handler or gVisor startup error | Kubelet/CRI logs on authorized admin node |
| Pod created but fails to run | API admission PASS does not guarantee runtime availability | Events and actual handler config |
| App returns ENOSYS/EPERM | Unsupported syscall or blocked by Linux/Pod policy | Distinguish compatibility vs permissions, check release notes |
| PVC/emptyDir gets Permission denied | Different fsGroup/UID/GID/Gofer/CSI/path mode | id, stat, volume backend, driver support |
| App fails to write /tmp | readOnlyRootFilesystem true without writable mount | Declare emptyDir/tmpfs properly; do not enable root |
| Network request timeout | Netstack/CNI/NetworkPolicy/DNS/Service NAT | Test DNS and Pod IP, CNI flows, network policies |
| UDP/TCP or proxy behavior differs | gVisor networking differs from native path | Check backend and compatibility under load |
| eBPF agent misses app syscalls | Syscalls handled inside Sentry | Supplement with runtime/application logs/traces |
| Higher memory usage | Sentry/Gofer sandbox overhead, insufficient baseline | RuntimeClass overhead, requests/limits, benchmarks |
| Pod not using desired runtime | Missing runtimeClassName, wrong policy or handler | Compare PodSpec and CRI runtime metadata |
| Privileged Pod rejected by PSA | Admission protecting properly | Do not disable PSA; fix requirement or obtain reviewed exception |
| Init/sidecar has different syscalls/devices | Multi-container workload insufficiently tested | Test each container, volume/network interactions |
| Docker runsc works, K8s does not | Missing Containerd/CRI RuntimeClass handler | Distinguish Docker daemon from K8s node runtime |

### 15.1. Standard Troubleshooting Procedure

1. **Scope:** Identify Pod/namespace/node, image digest, and requested RuntimeClass.
2. **API:** Read **kubectl describe/get** to distinguish admission rejection, scheduling Pending, and runtime failure.
3. **Node:** Check CRI/runsc handler, platform backend, and logs on the actual selected node.
4. **Application:** Collect exit codes, application logs, and failing syscall/FS/network operations.
5. **Permissions:** Audit UID/GID, fsGroup, mounts, caps, seccomp, PSA, RBAC, and secret projections.
6. **Compatibility:** Check runtime version/backend, release notes, and feature support for devices/syscalls.
7. **Performance:** Compare native and sandbox baselines using identical image digests/datasets.
8. **Remediation:** Update runtime/libraries/configuration in staging; do not enable privileged mode or disable the sandbox reflexively.
9. **Validation:** Re-run functional + negative tests, verify actual handler, observability, and rollback plan.
10. **Follow-up:** Add CI tests and update the workload compatibility matrix.

### 15.2. Commonly Used Inspection Commands

~~~bash
# Only within namespaces and Pods authorized for observation.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o wide
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml

# Only when permitted and container is running:
kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- id

# Cluster-scoped read, requiring appropriate platform permissions:
kubectl get runtimeclass
~~~

Replace **YOUR_NAMESPACE/YOUR_POD** with resources you are authorized to inspect. Do not extract private keys or bearer tokens from **/var/lib/kubelet** as debug logs. If a distroless image lacks `sh`/`id`, use an approved test harness or metadata/telemetry instead of granting container privileges.

## 16. Runbook for Suspected Sandbox Incident or Node Compromise

**Scenario:** A worker running customer-submitted code in gVisor suddenly experiences Sentry errors, spikes in connections to unusual endpoints, or exhibits host activity inconsistent with baseline.

### 16.1. Intake and Triage

1. Record **timestamp, Pod UID, namespace, node, sandbox ID, runtime handler, runsc version/backend, image digest, and ServiceAccount**.
2. Distinguish availability/compatibility errors from security indicators: a Sentry crash does not automatically prove a sandbox escape, but it requires investigation.
3. Collect Kubernetes audit logs, runtime logs, CNI flows/DNS, application, and host telemetry per evidence procedures. Do not collect Secret/private key contents into public reports.
4. Determine whether the affected host runs other tenant workloads or sensitive system components.
5. Correlate recent changes to gVisor/containerd/kernel versions, Pod manifests, admission policies, image signatures, and node configs around the incident timestamp.

### 16.2. Containment and Cutting Attack Paths

- Isolate the suspected workload's network; pause job scheduling/retries if possible.
- If node compromise is suspected, coordinate with platform/IR to cordon/drain or isolate the node per runbook, preserving evidence before reprovisioning.
- Check potentially exposed ServiceAccount tokens, Secret mounts, cloud IAM, hostPath mounts, and runtime sockets.
- Do not delete all Pod/node logs immediately upon alert; balance evidence preservation with stopping ongoing attacks.
- If a runtime escape is detected, evaluate all workloads on the node, node credentials, and downstream systems that may be impacted.

### 16.3. Recovery and Verification

1. Patch root causes (runsc/CRI/kernel versions, image, PodSpec, admission rules).
2. Rebuild/roll out workloads from image digests with verified provenance/signatures.
3. For nodes suspected of root compromise, reprovision nodes from trusted images rather than reusing them as-is.
4. Rotate/revoke credentials and Secrets potentially exposed according to investigation findings.
5. Re-verify RuntimeClass enforcement, node handlers, Pod Security, RBAC, NetworkPolicy, and runtime logs.
6. Canary with positive/negative tests and monitor SLOs.
7. Add incident detection rules, capability/compatibility regression tests, and owners.

**Do not simply change RuntimeClass from runsc to runc and consider the incident resolved.** If an attacker is exploiting code inside the worker, removing the sandbox layer can increase risk; isolate and fix the attack vector.

### 16.4. Runbook When gVisor Is Unavailable

When gVisor nodes fail or lack the handler, workloads in the **mandatory sandbox** category must be handled as follows:

- **Do not fail-open** to the default runtime on production nodes.
- Alert the platform team and halt scheduling to the faulty node pool.
- Check version/config/health, applying node rollbacks/canaries.
- Switch to an alternative runtime only with a qualified exception, isolated node, owner, and expiry.
- Re-verify Node readiness, Pod availability, request handling, and audit runtime selection.

## 17. Pre-Production gVisor Evaluation Checklist

### Architecture and Threat Model

- [ ] Identified adversaries and rationale for sandboxing beyond seccomp/Pod Security alone.
- [ ] Understood runc shares the host kernel; gVisor uses Sentry to mediate syscalls; Kata/VMs provide distinct guest isolation.
- [ ] Identified host/Pod/Secret/network data still accessible even when using gVisor.
- [ ] Made no claim that gVisor prevents 100% of container escapes or makes privileged workloads safe.
- [ ] Evaluated multi-tenant risks, node pools, blast radius, and combination with other defense layers.

### Runtime and Kubernetes

- [ ] runsc installed from an approved source, version-pinned, with a patch cadence.
- [ ] Docker/CRI handler registered and verified via actual node telemetry.
- [ ] RuntimeClass name/handler/scheduling accurately targets the gVisor node pool.
- [ ] Admission enforces RuntimeClass for required workloads; bypass via labels is blocked.
- [ ] Pod Security Restricted or equivalent is enforced, avoiding privileged/hostPath/host namespaces.
- [ ] Unauthorized edits to RuntimeClass, admission/webhooks, and node labels are blocked.
- [ ] Controller/Job/CronJob and init/sidecar/ephemeral paths are all reviewed.
- [ ] Runtime unavailability does not silently downgrade to a less-isolated runtime outside policy.

### Compatibility and Performance

- [ ] Tested syscalls, filesystems, PVC/CSI, DNS/TCP/UDP, TLS, shutdown, and workload paths.
- [ ] Compatibility matrix maintained by app/image digest, gVisor version, backend, and node.
- [ ] Unsupported features (GPU, eBPF, ptrace, host integration) classified with evidence.
- [ ] Requests/limits and RuntimeClass overhead calculated from tests; generic numbers not used.
- [ ] Measured startup latency, memory/CPU overhead, p95/p99, throughput, and failure rates.
- [ ] Node pool canary, SLOs, rollback, and runtime upgrade procedures established.

### Identity and Defense in Depth

- [ ] Images scanned, with SBOM, signatures/provenance, and pinned digests.
- [ ] ServiceAccount/RBAC minimized; tokens not mounted if the app does not need the API.
- [ ] Secret/PVC mounts minimized, read-only where possible, with proper fsGroup/ACLs.
- [ ] Default-deny CNI NetworkPolicy verified; node/cloud metadata protected.
- [ ] Host kernel/containerd/kubelet kept updated and only the platform controls the runtime socket.
- [ ] App authentication/TLS/egress controlled independently, not relying on the sandbox.

### Verification Evidence and Response

- [ ] Docker or Kubernetes tests verify runtime selection and actual node CRI handler.
- [ ] Positive tests for process/FS/network/app functionality PASS.
- [ ] Negative tests for rootfs write denial, privileged Pod rejection by PSA, or other conditions have evidence.
- [ ] No exploits, sensitive host mounts, or privileged mode used in labs to test sandbox "hardness."
- [ ] Observability configured for gVisor Sentry/Gofer, applications, Kubernetes audit, and CNI flows.
- [ ] Host eBPF limitations checked and supplementary telemetry sources configured.
- [ ] Runbooks exist for runtime outage, compatibility failure, node compromise, and credential rotation.
- [ ] If actual handler/negative tests cannot be proved, report **UNKNOWN/BLOCKED** rather than self-marking PASS.

## 18. Scenario Exercise: Customer Code Execution Platform

**Context:** A company provides a service running customer-uploaded Python jobs. Currently each job creates a Pod using the default RuntimeClass, some jobs receive a ServiceAccount with ConfigMap read permissions, and all share the same node pool as a high-privilege monitoring DaemonSet. Following an incident, the team proposes deploying gVisor. However, some jobs use eBPF/ptrace and some require GPUs. CI uses mutable image tags, NetworkPolicy lacks default-deny, and the platform cannot verify which Pods actually run under runsc on nodes.

### Tasks

1. Draw a boundary diagram between customer code, Sentry, Gofer, host kernel, CRI, and the node.
2. Compare gVisor, runc, and a VM-based sandbox against isolation and compatibility requirements.
3. Inventory assets to protect: node credentials, cloud IAM, ServiceAccount tokens, data volumes, and registry.
4. Design a RuntimeClass and trusted node pool; explain why PodSpec **runtimeClassName=runsc** alone is insufficient runtime proof.
5. Propose admission controls mandating RuntimeClass for namespaces running customer code and preventing bypasses.
6. Design handling for jobs needing GPU/eBPF/ptrace via classification and exceptions with owners/expiries.
7. Add Pod Security, runAsNonRoot, capability drops, readOnly rootfs, and Secret mount policies.
8. Design default-deny egress, DNS allowlist, workload identity, and cloud metadata protection.
9. Require CI digest pinning, signature/provenance verification, and separating release signers from untrusted PR jobs.
10. Build a suite of positive functional tests and negative tests for filesystem/PSA/NetworkPolicy permissions.
11. Propose an observability model when host eBPF cannot see all logical application syscalls.
12. Write a runbook for gVisor unavailability and suspected node compromise without failing open to runc.

### Acceptance Rubric

| Criterion | Required evidence |
| --- | --- |
| Architectural accuracy | Distinguishes runsc, Sentry, Gofer, systrap/KVM, and host kernel |
| Runtime comparison | Does not equate gVisor with a full guest VM or seccomp |
| Runtime enforcement | Node handler + RuntimeClass + admission + CRI evidence |
| Compatibility | Syscall/device/FS/network tests and approved exceptions |
| Functional | Real workload runs correctly and meets SLOs |
| Least privilege | Complete Pod Security, RBAC, network, secrets, and image verification |
| Negative tests | Runtime bypass blocked; privileged/host mounts denied |
| Observability | gVisor telemetry present and host eBPF limitations understood |
| Operations | Canary, rollback, runtime outage runbook, and node compromise IR |

### Self-Check Questions

1. Why do standard Linux containers still share the host kernel despite namespaces/cgroups?
2. What role does **runsc** play in the OCI/container runtime stack?
3. Is **Sentry** an application kernel or a Linux kernel module process?
4. What does **Gofer** do for gVisor at the filesystem boundary?
5. Why does gVisor reduce exposure to the host kernel yet not guarantee immunity to escapes?
6. Is gVisor's KVM backend inherently equivalent to a full Linux guest VM like Kata?
7. What types of applications risk incompatibility with gVisor and why?
8. Are **runAsNonRoot**, seccomp, capabilities, and Pod Security still necessary when using gVisor?
9. Can a gVisor Pod with a mounted Secret read data in that Secret under its granted permissions?
10. Does **runtimeClassName** automatically install the runtime handler on a node?
11. If a PodSpec specifies runsc but CRI lacks support for the handler, what is the desired outcome?
12. Why must admission protect RuntimeClass for untrusted code?
13. Does **kubectl apply --dry-run=server** create a gVisor sandbox to verify execution?
14. Why can **kubectl exec id** and a rootfs write check not prove resistance against sandbox escapes?
15. Is NetworkPolicy egress automatically added simply because a Pod uses runsc?
16. Why might host eBPF miss full logical syscalls occurring inside Sentry?
17. When encountering ENOSYS/EPERM, why should you not enable privileged mode before analyzing?
18. During a gVisor outage, why should workloads fail closed or use controlled exceptions rather than falling back to runc?
19. Why do image digest/signature/provenance and gVisor solve different security problems?
20. How do you prove the actual runtime after the Pod has been assigned to a node by the scheduler?

## 19. Reference Materials and Key Takeaways

**Official sources to cross-reference against your exact gVisor, Kubernetes, and distro versions:**

- gVisor — Overview and Architecture: https://gvisor.dev/docs/
- gVisor — Architecture: https://gvisor.dev/docs/architecture_guide/overview/
- gVisor — User Guide: https://gvisor.dev/docs/user_guide/
- gVisor — GitHub and release notes: https://github.com/google/gvisor
- Kubernetes — Runtime Class: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — Configure a Pod or Container Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- OCI Runtime Specification: https://github.com/opencontainers/runtime-spec
- Kata Containers — Project documentation (for comparing VM sandboxes): https://katacontainers.io/

### Key Takeaways

- **gVisor uses runsc to create sandboxes; Sentry provides many Linux syscalls in user space; Gofer mediates the filesystem per gVisor's architecture.**
- **The syscall boundary is the primary difference** compared to standard runc containers; it reduces host kernel attack surface without eliminating all vulnerabilities.
- **systrap/KVM are backend choices, not claims of "absolute isolation."** Support and performance depend on runtime version, host, and workload.
- **RuntimeClass is only a Kubernetes declaration.** Ensuring workloads run under gVisor requires an actual CRI handler, suitable nodes, admission enforcement, and runtime evidence from the node.
- **Sandboxing does not replace Pod Security/RBAC/Secrets/NetworkPolicy and supply-chain security.** Image signatures speak to artifact provenance; gVisor speaks to execution boundaries; both must go together.
- **Safe labs prove configuration and functionality; routine filesystem checks must not be treated as proof of exploit resistance.**
- **Compatibility, observability, and fail-closed operations** are mandatory parts of an advanced isolation program, not optional appendices.
