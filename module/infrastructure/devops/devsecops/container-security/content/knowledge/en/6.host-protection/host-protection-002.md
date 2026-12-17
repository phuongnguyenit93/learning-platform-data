# Updating the Kernel, Container Runtime, and Dependencies

> **Chapter:** Host Protection  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Linux container hosts, OCI/CRI runtimes, Kubernetes nodes, and dependencies supporting building, distributing, and running workloads.

## Learning Objectives

After this lesson, learners can:

1. Explain **why updating application images alone is insufficient** to remediate vulnerabilities residing in the Linux kernel, container runtime, kubelet, or related libraries.
2. Map the **dependency chain from workload to host** and identify each component's owner, lifecycle, and blast radius.
3. Inventory **installed versions** separately from **running versions**, package sources, backported security patches, and actual node states.
4. Read security advisories/CVEs by **affected conditions, exploit paths, fixed versions or packages, and mitigations**, rather than evaluating solely by version number or CVSS score.
5. Design small-batch updates: identify compatibility constraints, run staging/canary tests, control disruptions, **cordon/drain/replace/reboot** as appropriate, verify post-change, and roll back.
6. Establish checklists, evidence, and DevSecOps ownership for the kernel, containerd/CRI-O, runc, kubelet, CNI, libseccomp, systemd, container images, build/registry tooling, and dependencies.

## 1. Why Protect the Host Too?

Containers package applications and isolate execution environments, yet **Linux containers on the same node typically share a single kernel**. The runtime, network plugin, kubelet, and host services determine how a workload receives resources, networking, filesystems, identity, and security boundaries. A vulnerability in these components can affect **multiple Pods/containers**, even when application images are scanned and free of critical CVEs.

For example, an application that:

- Is built from a recent base image with a valid SBOM and signature.
- Runs non-root, drops capabilities, uses seccomp `RuntimeDefault`, and enforces cgroup limits.
- Has Kubernetes NetworkPolicies and least-privilege RBAC.

These controls still **do not automatically patch the kernel** into which the process issues syscalls. If the kernel or runtime has a vulnerability whose exploitation conditions are met, container boundaries can be threatened. Therefore, container security must be managed across the **entire stack**, not just images.

### 1.1. Layered Protection Model

```mermaid
flowchart TB
  DEV["Source code, dependencies, CI/CD"]
  IMG["Image / SBOM / signatures / registry"]
  APP["Container workload: application + libraries"]
  OCI["OCI runtime: runc / crun"]
  CRI["CRI runtime: containerd / CRI-O"]
  NODE["Kubelet, CNI, CSI, systemd, node agents"]
  KERNEL["Linux kernel: namespaces, cgroups, seccomp, network, filesystem"]
  HW["Host OS / hypervisor / hardware"]
  DEV --> IMG --> APP
  APP --> OCI
  OCI --> CRI
  CRI --> NODE
  NODE --> KERNEL
  KERNEL --> HW
```

This diagram shows **dependency layers**, not that every syscall passes sequentially through every component. Once a container is running, application processes typically issue syscalls directly to the kernel; containerd/runc primarily participate in creating, managing, and monitoring container lifecycles. Kubelet communicates with CRI and orchestrates Pods. CNI/CSI establish networking and mount volumes according to the deployment.

### 1.2. "Updating Containers" Can Mean Several Things

| Action | What Changes? | What Is **Not** Automatically Patched |
|---|---|---|
| Rebuild image from newer base image | Libraries and tools **inside the image**, if the Dockerfile actually pulls newer bits | Host kernel, node's `runc`/`containerd` |
| Pull/push image to registry | Artifact stored and distributed; may include signatures/SBOM | Running workloads still use the old image until replaced |
| Roll out Deployment to new image digest | New Pods run the specified image | Node kernel and runtime remain on older versions |
| Update `containerd` or `CRI-O` | Runtime/CRI service on the node | Kernel remains unpatched; the OCI runtime binary may be a separate package |
| Update `runc`/`crun` | OCI container creation/management binary | Does not automatically replace running containers or patch the kernel |
| Update Linux kernel | Kernel **installed on the system** | Running kernel may not change until reboot or applicable livepatch |
| Update kubelet | Kubernetes node control agent | Does not automatically patch images, kernel, CNI, or all runtime components |
| Replace node with patched OS image | Can update kernel/OS/runtime/agents together per node image | Does not necessarily fix dependencies **inside application images** |

**Principle:** Every change must document **the updated target, proof of the running version, CVE remediation conditions, and owner confirmation**. Never say "the cluster is updated" when only the application image changed.

## 2. Components Requiring Lifecycle Management

### 2.1. Categorization by Execution Layer

| Component | Primary Role | Example Risks and Typical Owner |
|---|---|---|
| **Linux kernel** | Executes syscalls, namespaces, cgroups, networking, filesystems, LSM | Kernel flaws can affect multiple workloads; OS/platform team or node provider |
| **Host OS packages** | `libc`, host OpenSSL, `systemd`, `iptables`/`nftables`, OpenSSH, kernel modules… | Host service/daemon flaws; OS administration team |
| **OCI low-level runtime** | `runc` or `crun` creates containers per OCI spec, coordinating namespaces, mounts, and policies | Risks at container creation/host boundary; platform/runtime team |
| **CRI runtime** | `containerd`, `CRI-O` interface with kubelet, manage images/containers | Workload, image, or sandbox management flaws; cluster/node team |
| **Kubelet** | Agent managing Pods, volumes, runtime, and node status | Agent bugs or version skew issues; Kubernetes team |
| **CNI/plugin and dataplane** | Pod networking, IPs, routes, policies, eBPF or iptables | Policy bypass, network outages, expanded host surface; network/platform team |
| **CSI driver/node plugin** | Volume mount/provisioning, tokens, volume access rights | Host filesystem/storage manipulation risks; storage team |
| **DNS, ingress/gateway, registry, node agents** | Service discovery, traffic, image distribution, logs/telemetry | Can be privileged workloads or critical supply-chain paths |
| **App base image/runtime** | In-image `libc`, JVM, Node.js, Python, Go runtimes, dependencies | Vulnerabilities in image/app; application and build teams |
| **CI runners/build tools** | BuildKit, Docker Build, builder VMs, package managers, scanners | Often process untrusted code and hold registry credentials; DevSecOps team |

An "OpenSSL vulnerability" must be tied to **where that OpenSSL instance is actually used**: host daemon, container image, statically linked application, or CI tool. Updating the OpenSSL package on the host does not change OpenSSL bundled inside an image; rebuilding an image does not patch host daemons.

### 2.2. Dependency Paths and Ownership

```mermaid
flowchart LR
  TEAMAPP["Application Team"]
  TEAMPLAT["Platform / SRE Team"]
  TEAMSEC["Security / SOC"]
  APPIMG["Base images, dependencies, artifacts"]
  NODEIMG["Node OS, kernel, kubelet, runtime"]
  ADDONS["CNI, CSI, agents, ingress, registry"]
  EVIDENCE["Inventory + advisory + test + rollout evidence"]
  TEAMAPP --> APPIMG
  TEAMPLAT --> NODEIMG
  TEAMPLAT --> ADDONS
  TEAMSEC --> EVIDENCE
  APPIMG --> EVIDENCE
  NODEIMG --> EVIDENCE
  ADDONS --> EVIDENCE
```

Security teams typically **assess risk and define criteria**, while component owners are the ones who can execute upgrades safely. "Handing everything to security" without clear owners for the kernel and runtime creates lingering unpatched CVEs.

## 3. Inventorying: Installed Versions Differ from Running Versions

To patch accurately, you must know **which asset, running where, at what version, installed from which source**. Inventory records should include node/pool, OS, kernel, runtime, CPU architecture, and links to affected Pods/workloads.

### 3.1. Read-Only Checks on an Authorized Linux Host

The following commands are for **lab VMs or hosts you are authorized to administer**; they only observe and **do not modify the system**:

```bash
# Currently running kernel and CPU architecture.
uname -r
uname -m
cat /proc/version

# Linux distribution and OS version.
cat /etc/os-release

# Runtimes or tools present depending on the node.
containerd --version
runc --version
crun --version
crio --version

# Runtime service management when host uses systemd.
systemctl status containerd --no-pager
systemctl status crio --no-pager
```

**Not every node installs every runtime**; a "command not found" message is normal if a component is absent or installed in a different path. A host may use `containerd` + `runc` without `CRI-O`/`crun`. In managed environments, node images may disallow interactive login or direct package inspection; in that case, use provider-supported inventory/APIs.

**Technical point:** `uname -r` reports the **running** kernel. The package manager may show a **newer kernel installed** that has not yet been booted. After a kernel update, never rely solely on "package installed successfully" to conclude the running kernel vulnerability is fixed.

### 3.2. Checking Installed Packages and Patch Sources

Examples for two common OS families—use only the command matching your distro:

```bash
# Debian/Ubuntu: list select installed packages (does not modify the system).
dpkg-query -W 'linux-image*' 'containerd*' 'runc' 'libseccomp*' 2>/dev/null

# RPM-based systems: inspect present packages only.
rpm -qa | grep -Ei '^(kernel|containerd|runc|crun|cri-o|libseccomp)'
```

**Do not naively compare** `uname -r` against `rpm -qa` or `dpkg-query` strings to infer patch status. Distros often **backport security fixes** into stable release branches, keeping the upstream version string while incrementing the package release. Check the official distro advisory, build ID, and specific CVE status.

Illustrative examples:

| Observation | Accurate Interpretation |
|---|---|
| Upstream kernel version is higher than node's | Signal for investigation, **does not prove the node has the CVE** |
| Distro states "fixed in package A-B" | Compare **full package release**, repository, and matching OS release |
| New kernel package installed | Verify whether the running kernel or an active livepatch addresses that CVE |
| Containerd service running old version | May require service restart **per vendor procedure** or node replacement |
| Managed node shows new image ID | Confirm the node was actually replaced/booted from that image |

### 3.3. Checking on Kubernetes

Read-only observation commands for users with cluster read permissions:

```bash
# Overview of Kubernetes version and nodes.
kubectl version
kubectl get nodes -o wide

# Inspect node details: OS image, kernel, container runtime version.
kubectl get node NODE_NAME -o yaml
kubectl describe node NODE_NAME

# List Pods running on a specific node.
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
```

A Node's `status.nodeInfo` typically contains fields such as:

```yaml
# Illustrative excerpt only, not a Node manifest to apply.
status:
  nodeInfo:
    architecture: amd64
    operatingSystem: linux
    osImage: "Example Linux Distribution"
    kernelVersion: "example-kernel-release"
    containerRuntimeVersion: "containerd://example-version"
    kubeletVersion: "example-kubelet-version"
    kubeProxyVersion: "example-kube-proxy-version"
```

This is information **reported to the API by the node/kubelet**, useful for inventory but insufficient on its own to prove a CVE is fixed. Node/kubelet status can lag, omit detailed package releases, and omit many host libraries. Certain fields may vary or be unpopulated depending on the Kubernetes version.

### 3.4. Distinguishing Four Types of Version Evidence

| Type | Example | Meaning |
|---|---|---|
| **Requested/desired** | IaC or node pool manifest specifies an image version | **Intended** state, not guaranteed to be running on nodes yet |
| **Installed** | Package manager reports kernel/runtime package installed | **On-disk** state, not synonymous with active process/kernel |
| **Active/running** | `uname -r`, runtime version, running process version, Node status | Components actually executing, requiring trusted sources and exact node mapping |
| **Security fixed** | Official distro/build/package advisory + CVE condition verification | Evidence that the specific version **remediates the specific vulnerability** |

A proper report should include **all four**. Relying solely on a scanner reporting a "fixed version" without checking distro backports can produce false positives or false negatives.

## 4. Assessing a CVE: From Advisory to Update Decision

### 4.1. Assessment Steps

1. **Identification:** Does the specific CVE/GHSA/advisory affect the kernel, OCI runtime, CRI runtime, `libseccomp`, CNI, a library, or an image?
2. **Source:** Check advisories from the vendor/distro and upstream project; identify disclosure date, fixes, and affected environments.
3. **Exploitation conditions:** Does it require local access, an `exec`/attach action, special mounts, kernel features, capabilities, user namespaces, or specific image types?
4. **Affected assets:** Nodes/pools, architectures, kernel/runtime builds, workload types, privilege configurations, and attacker reachability.
5. **Impact:** Potential for container escape, host execution, credential disclosure, lateral movement, denial of service, or integrity loss?
6. **Temporary mitigations:** Are there ways to reduce exploitability without introducing new risks, e.g., restricting exec/attach, reducing Pod privileges, disabling unused features?
7. **Fix:** Distro package, node image, runtime patch, or official guidance; confirm scope and compatibility constraints.
8. **Priority and SLA deadline:** Weigh real exposure, advisory reliability, active exploitation, severity, and safe update feasibility.

**Do not treat CVSS score as the sole decision factor.** Two CVEs with identical CVSS scores can have very different priorities if one requires a disabled feature while the other matches an exploit path exposed by untrusted workloads running in the cluster.

### 4.2. Categorizing Attack Paths

| Vulnerability Group | Condition Questions | Example Impacts to Check |
|---|---|---|
| Kernel local privilege escalation | Can workloads reach the affected syscall/feature? What are user namespace/capability settings? | Can affect the host and other workloads |
| OCI runtime container escape | Is there a path from image/container at create, exec/attach, or special file/mount handling? | Runtime operations may cross container boundaries |
| CRI daemon/API | Who can reach the runtime socket or node API? | A high-privilege socket/daemon can control workloads |
| CNI/dataplane | Are the affected features/plugins/versions in use? | Network isolation, policy enforcement, availability |
| CSI/storage/host mounts | What privileges and mounts does the node plugin hold? | Read/write access to data, host filesystem, secrets |
| Host packages | Which daemons link the vulnerable library and expose endpoints? | Impact varies by consuming daemon |
| Base image/application | Which libraries are packaged/executed in the image? | One or multiple services depending on deployments |

### 4.3. Hypothetical Scenario Assessment Example

A hypothetical advisory describes a flaw in an OCI runtime triggered when **creating or executing a new process inside a container** under a specific set of configuration conditions. A cluster has three node pools:

- **Pool A:** runs internal apps, prohibits arbitrary Pod creation, and tightly restricts `kubectl exec`.
- **Pool B:** runs CI pipelines for code from multiple teams; jobs can create new images/containers and build tools run with broad permissions.
- **Pool C:** runs customer apps; admission allows custom images while blocking high privileges.

Do not assume all pools carry equal risk. Pool B may have **higher exposure** because it processes untrusted code and frequently spawns containers; Pool C also warrants review of tenant image controls. Pool A cannot be ignored either, since the flaw might have additional call paths or credentials/runtime sockets could be exposed.

**Action required:** Read the actual advisory, determine conditions and fixed versions, assess each pool, schedule remediation, and assign owner-backed mitigations. Never present this hypothetical scenario as a confirmed specific CVE.

### 4.4. Backports and "Version Jump" Upgrade Risks

Distro vendors may keep the kernel or OpenSSL on a long-term branch and backport fixes; a **higher upstream version** is not necessarily the distro-recommended remediation. Conversely, having a lower version marked "fixed" does not mean your nodes actually run that fixed package release.

Evaluation rules:

- Prioritize advisories from the **installed package vendor** and its security tracker.
- Compare the full **package version + release + OS distribution + architecture**.
- If using immutable node images, reference the **node image ID/release** and vendor patch manifest.
- If using a custom kernel, maintain separate build/provenance and patch evidence rather than assuming distro advisories apply directly.
- If a package is statically linked into an executable or container image, updating host packages is insufficient; rebuild the artifact.

## 5. Pre-Change Compatibility Matrix

A **security-valid** patch can still cause downtime if it breaks interfaces between kubelet, CRI, OCI runtime, CNI, or kernel drivers.

| Component Pair | Constraints to Check | Verification Method |
|---|---|---|
| Kubernetes control plane ↔ kubelet | Kubernetes **version skew policy** and supported upgrade order | Cluster version docs, join/`NodeReady` tests |
| Kubelet ↔ `containerd`/`CRI-O` | CRI API, socket endpoint, supported versions | Kubelet logs, CRI handshake, test Pod creation |
| CRI runtime ↔ `runc`/`crun` | OCI runtime version, exec/start behavior, systemd/cgroups dependencies | Test container start/stop/exec/restart |
| Kernel ↔ cgroup v1/v2 | Systemd driver, cgroup layout, CPU/memory/PIDs enforcement | Inspect cgroups and actual limits after reboot |
| Kernel ↔ seccomp/`libseccomp` | Kernel syscall support, seccomp rules/actions, newer syscalls | Test `RuntimeDefault`/custom profiles, syscall fallbacks |
| Kernel ↔ CNI/eBPF | BPF features, netfilter, modules, programs, and drivers | Connectivity, ingress/egress policies, logs |
| CNI ↔ Kubernetes/kube-proxy | Service routing, IPAM, policy, dataplane | Pod-to-Pod, Pod-to-Service, DNS, NetworkPolicy |
| Kernel ↔ CSI/storage | Filesystems, overlayfs, mount namespaces, devices, storage drivers | Mount/RW, fs permissions, volume reattach |
| Kernel/OS ↔ GPU/NIC/third-party modules | ABI, module signing, DKMS/driver/vendor support | Module load, accelerator/NIC health |
| Runtime ↔ image | OCI image formats, overlay snapshotter, multi-arch, security profiles | Pull/create/start images by digest |
| Monitoring ↔ node | eBPF agents, audit, log sources, metrics endpoints | Alerts and telemetry remain operational |

Do not rely on "upgrade everything to latest" for production. Choose a **mutually supported set of versions** aligned with vendor documentation, Kubernetes upgrade plans, and workload characteristics.

### 5.1. A Newer Kernel Does Not Automatically Secure Every Layer

After booting a new kernel:

- An older module/driver may be incompatible, causing the node to lose NIC/storage/GPU functionality.
- An eBPF-based CNI may require a version matching the kernel's BTF/feature set.
- The runtime and `systemd` may change how cgroups, seccomp, or rootless mode behave.
- SELinux/AppArmor, audit, and firewalls can behave differently across releases.
- Other CVEs in daemons/runtimes remain unpatched.

Conversely, a runtime upgrade does not fix kernel vulnerabilities on syscall paths that workloads can still invoke.

### 5.2. Test Rarely Used Paths Too

Minimum compatibility checklist:

- Pull digest-pinned images from the registry; check signatures/authorization.
- Start, stop, restart, and exec within **granted permissions** and handle exit codes.
- Create Pods with init containers, sidecars, ConfigMaps/Secrets, and volumes.
- Run non-root, drop capabilities, apply seccomp `RuntimeDefault`, and `Localhost` policies if used.
- Test NetworkPolicy for both **allowed flows** and **blocked flows**, DNS, and Services.
- Test CSI mounts, read-only root filesystems, host storage policies, and file permissions.
- Verify cgroup CPU quota/throttling, memory limits/OOM, and PIDs limits.
- Test liveness/readiness/startup probes and graceful termination.
- Test multi-arch workloads, GPU/hugepages/DPDK if actually used.
- Compare latency, throughput, and error rates before/after rather than only checking Pod `Running` status.

## 6. Principles for Safe and Consistent Updates

### 6.1. Do Not "Hot-Patch" a Loaded Node Without a Plan

For Kubernetes workloads, a node may serve many different Pods. A reboot or runtime restart can affect disparate services. Specifically:

- **Kernel package updates** typically require a **reboot** for the new kernel to become active, unless an applicable livepatch is successfully applied.
- **Restarting the container runtime** can disrupt container creation/monitoring and some running containers depending on runtime/config; do not treat it as "zero disruption" by default.
- **Restarting kubelet** does not immediately kill all running containers, but can temporarily affect Pod management/health/scheduling depending on node configuration.
- **Replacing the node image** forces Pod migration and requires handling local state, volumes, PDBs, and networking.
- **Driver/CNI/CSI upgrades** can impact networking or storage beyond a single Pod.

Assess impact per component, read version-specific instructions, and test in an equivalent environment.

### 6.2. Standard Workflow

```mermaid
flowchart TB
  A["Inventory + advisory + exposure level"]
  B["Select vendor-supported patch"]
  C["Compatibility matrix + backup/rollback"]
  D["Lab/Staging tests and security verification"]
  E["Canary on low-risk node/pool"]
  F{"SLO, security, workloads OK?"}
  G["Halt rollout, diagnose, roll back"]
  H["Limited-batch rolling update"]
  I["Measure active version + function + policy"]
  J["Record evidence, close CVE, monitor"]
  A --> B --> C --> D --> E --> F
  F -->|"No"| G
  F -->|"Yes"| H --> I --> J
```

Do not skip security testing after rollout; a new node becoming `Ready` does not prove NetworkPolicies and seccomp are enforced properly.

### 6.3. Define Blast Radius and Rollback Upfront

| Update Type | Typical Blast Radius | Recovery Plan to Prepare |
|---|---|---|
| Kernel package on VM | One node and workloads on it | Boot into confirmed compatible kernel, snapshot/backup when appropriate; do not assume downgrades are always safe |
| Immutable node image | Replaced node/pool | Recreate node from prior approved image, still accounting for local data and drain |
| `containerd`/`CRI-O`/`runc` | Containers running or starting and node management services | Package/node image rollback per vendor, checking config/snapshotter compatibility |
| Kubelet/Kubernetes node upgrade | Kubelet cluster participation, Pod scheduling | Follow version skew/support; some upgrades have no supported direct downgrade |
| CNI/CSI addon | Cluster-wide or node-subset networking/storage | Saved prior manifests/versions, vendor rollback instructions, dataplane tests |
| Application image | Related ReplicaSet/Deployment/Job | Previous image digest; rolling back an app **does not** revert the kernel |

**Immutable does not mean "delete a node at any moment."** Before replacing, account for PodDisruptionBudgets, local storage, non-recreatable Pods, node affinity, taints/tolerations, resource quotas, and spare node pool capacity.

## 7. Standard Kernel Update Workflow on Linux Hosts

### 7.1. Pre-Change Assessment

For lab VMs or OS-managed nodes, gather at minimum:

- Distro/version/architecture, running kernel (`uname -r`), installed kernel packages, repository sources.
- Advisory and **CVE-fixed package version** for this distro.
- Out-of-tree drivers/modules (storage, NIC, GPU), Secure Boot/module signing settings, filesystem state.
- Critical containers, stateful workloads, volumes, and agents on the host.
- Data preservation plans, snapshots where appropriate, and boot/replace options if the new kernel fails to start.
- Maintenance schedule, disruption window, owner, and rollback thresholds.

**Do not run `apt upgrade`/`dnf upgrade` on production nodes solely because a scanner alerted** without checking policies, compatibility, and workload plans. For Kubernetes-managed OSes, the provider may require node image replacement instead of direct package updates.

### 7.2. Pre-Change Read-Only Observation

```bash
# These commands do not update or reboot.
uname -r
uname -m
cat /etc/os-release

# Use only one matching your distro family:
dpkg-query -W 'linux-image*' 'linux-headers*' 2>/dev/null
rpm -qa | grep '^kernel'

# Check node state when permitted (systemd host).
systemctl is-system-running
```

`systemctl is-system-running` may return `running`, `degraded`, or other states depending on services; correlate with logs and host health criteria. Distros may not expose kernel packages under those exact names, especially on immutable OSes or custom images.

On package-managed systems, admins can **simulate an update plan**:

```bash
# Debian/Ubuntu lab VM: simulate only, DO NOT perform upgrade.
sudo apt-get -s upgrade

# DNF-based lab VM: illustrative read-only update list command.
dnf check-update
```

These two commands are not identical: `apt-get -s upgrade` simulates a plan from cached metadata; `dnf check-update` lists available updates and may return a non-zero exit code when updates exist. Output depends on repository metadata; it **does not** prove patches are installed. Verify connectivity and repository policies before refreshing metadata in restricted networks.

### 7.3. Apply Changes and Reboot per Runbook

For **self-managed lab VMs**:

1. Verify backups/restores and console access in case the VM fails to boot.
2. From the distro advisory, identify specific kernel packages, dependencies, and reboot needs.
3. Use the package manager **per the distro runbook**, not a single generic command across all OSes.
4. Before rebooting, inspect bootloader/default kernel settings and critical modules.
5. Reboot within the approved window, or replace the VM with a patched image.
6. Re-check `uname -r`, drivers, network/storage, and health; confirm advisory "fixed" status.
7. Run smoke tests for containers, cgroups, seccomp, DNS, routing, workloads, and logs/telemetry.
8. If errors occur, execute recovery via prepared vendor/snapshot/node replacement mechanisms.

**Do not turn livepatching into an assumption of "never needing to reboot."** Livepatches typically cover only a vendor-scoped subset of vulnerabilities and do not update the full kernel feature set or drivers; verify active patch status, per-CVE coverage, and eventual reboot requirements.

### 7.4. How Kernel Updates Affect the Runtime

After a kernel update, check for possible changes:

- Do cgroup v2 and the systemd driver continue enforcing quotas/limits accurately?
- Do `seccompProfile` `RuntimeDefault`/`Localhost` still block intended syscalls without breaking functionality?
- Do filesystems like overlayfs and volume mounts operate reliably?
- Do CNI/eBPF/iptables/nftables still establish Pod/network flows and policy enforcement?
- Are BPF agents, audit collectors, and endpoint security agents still compatible?
- Do multi-arch container images load properly on the new node/drivers?

A node returning to `Ready` is a **necessary but insufficient condition**. Test at least one real application representative of the capabilities above.

## 8. Updating Container Runtimes, OCI Runtimes, and System Dependencies

### 8.1. Distinguishing `containerd`, `CRI-O`, and `runc`

**containerd** is a container runtime daemon used across many platforms; in Kubernetes it typically serves CRI via its CRI plugin and uses an OCI runtime (such as `runc`) to create containers. **CRI-O** is a Kubernetes-focused CRI implementation that also invokes an OCI runtime. **`runc`/`crun`** is the lower-level OCI component used when creating/managing containers from config.

Conceptual chain:

```mermaid
flowchart LR
  K["kubelet"]
  CRI["CRI gRPC API"]
  R["containerd or CRI-O"]
  OCI["runc / crun"]
  L["Linux kernel: namespaces, cgroups, seccomp"]
  K --> CRI --> R --> OCI --> L
```

This is the **creation orchestration path**, not an indication that every syscall of a running application flows sequentially through these daemons.

### 8.2. Checking Versions from the Authoritative Source

When authorized on a self-managed Linux host:

```bash
containerd --version
runc --version
crun --version
crio --version

# If crictl is present and endpoint access is configured and authorized:
crictl version
crictl info
```

`crictl` is a CRI diagnostic tool; use **the endpoint actually configured on the node**—do not probe unknown sockets in production. CRI APIs/sockets carry high privileges, so access them only with approved permissions and avoid exposing output containing internal addresses, credentials, or sensitive metadata.

Differences may exist between **installed `runc` packages** and **the `runc` binary the runtime actually invokes**—for example, a node image shipping a custom bundle or runtime config pointing to another binary path. Verify via runtime/service configuration and node image/vendor evidence when needed.

### 8.3. Restarting the Daemon Does Not Always Kill Running Containers

In some `containerd` configurations, running containers can survive a `containerd` daemon restart via shims and runtime processes. However:

- Container create/attach/exec/stop and monitoring operations may be interrupted.
- Incompatibilities with shims/snapshotters/plugins can cause errors.
- Restart steps vary across distros, versions, and service configurations.
- If the node reboots or is replaced, Pods still undergo disruption/eviction.

Therefore, **do not treat a `containerd` restart as zero-downtime by default**. For clusters with critical workloads, prefer batched node replacement or maintenance per vendor documentation. Record evidence that Pod lifecycles and monitoring fully recover.

### 8.4. Does Patching `runc` Require Recreating Containers?

There is no single answer for every CVE. A flaw in **`runc`'s container creation or exec path** may be mitigated for subsequent binary invocations once the package is replaced; however:

- **Running** containers may still be affected by previously created state/configuration.
- Advisories may require restarting the daemon, recreating Pods, or rebooting nodes for full remediation.
- If the runtime has multiple binary paths or different shim versions, updating a package alone may not take effect everywhere immediately.

**Rule:** Follow the exact remediation steps in the specific project/runtime/distro advisory; verify the invoked binary version and required restart/recreate steps. Never assume "patched because the file on disk is newer."

### 8.5. Container Runtime Dependencies

Dependency groups to inventory and upgrade per advisories:

| Component | Role | Points to Verify |
|---|---|---|
| `libseccomp` | Compiles/applies seccomp syscall filters for the runtime | Architecture, new syscalls, errno fallbacks, profile compatibility |
| `systemd` | Manages services, cgroup drivers, and certain host privileges | Service restarts, cgroup layout, delegation, boot |
| `iptables`/`nftables` | Manages dataplane/packet filtering depending on CNI | Service routing and NetworkPolicy enforcement |
| Host `libc`/OpenSSL | Used by host daemons or linked tools | Identify which daemons require restart/relink |
| Overlay/snapshotter | Accesses and snapshots container filesystems | Kernel/filesystem/CRI runtime dependencies |
| Network/storage kernel modules | NICs, GPUs, block devices, filesystems | Module compatibility, signing, boot/initramfs |
| eBPF/observability agents | Monitors runtime, networking, and telemetry | Kernel API/BTF, agent compatibility, log sources |
| Kubelet/device plugins | Connects nodes and devices to Pods | Supported versions, node allocatable resources, health |

A dependency may be a host package, an embedded library inside a binary, or a separate agent image. Update **where it actually executes** rather than letting a single image's SBOM represent the whole node.

## 9. Kubernetes Node Maintenance: Cordon, Drain, Update, Verify

This is a **conceptual workflow with example commands**, not an automated production script. Before acting, obtain change approval, an owner, a data plan, a Pod list, and **spare capacity on other nodes**.

### 9.1. Pre-Maintenance Preparation

1. **Identify node/pool:** labels, taints, zone, architecture, image ID, kernel/runtime/kubelet.
2. **List Pods:** identify Deployments, StatefulSets, DaemonSets, static Pods, Jobs, and standalone Pods.
3. **Check PDBs:** they may limit voluntary disruptions; do not bypass them for speed without evaluating availability.
4. **Assess local state:** `emptyDir`, `hostPath`, local PersistentVolumes, node-stateful apps, volume attachments.
5. **Capacity/headroom:** remaining nodes must absorb CPU/memory/PIDs requests, Pod IPs, volume attachments, and topology constraints.
6. **Network/storage control plane:** verify CNI/CSI agents, DNS, telemetry, and readiness/health after node replacement.
7. **Rollback:** know the previous version/image, node recreation capability, and extent of data preservation.

If a critical service has only one replica on the node, increase fault tolerance **before** draining—do not assume Kubernetes will maintain availability for a single Pod.

### 9.2. Inspecting Nodes and PodDisruptionBudgets

```bash
# Read-only:
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
kubectl get pdb -A
kubectl describe node NODE_NAME
```

`kubectl get pdb -A` lists PDBs, but determining whether a specific eviction is permitted requires checking selectors, allowed disruptions, and matching Pod states. A PDB does not protect against all disruptions: node/host failures happen outside voluntary eviction mechanisms.

### 9.3. Cordon and Drain with Authorized Permissions

In an **authorized lab cluster**, operators may follow:

```bash
# Prevent scheduler from placing new regular Pods on the node.
kubectl cordon NODE_NAME

# Run only after verifying PDBs, local data, and Pod recreation capability.
# DO NOT arbitrarily add --force, --disable-eviction, or --delete-emptydir-data.
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

Notes on each command:

- `cordon` marks the node **unschedulable** for regular scheduling; it **does not** evict running Pods.
- `drain` uses the eviction mechanism for Pods where possible; **PDBs and other constraints can halt/fail the operation**, which is a signal to address rather than automatically a Kubernetes bug.
- `--ignore-daemonsets` allows drain to proceed past DaemonSet Pods, but does not "move" DaemonSets like Deployments. DaemonSet Pods typically remain until the node stops/is replaced.
- Pods using `emptyDir` or local data can block drain; `--delete-emptydir-data` risks **losing data in `emptyDir`** and must not be enabled without evaluation.
- Standalone Pods without a controller require an explicit decision; do not pass `--force` simply to bypass that safeguard.
- Avoid `--disable-eviction` because it can bypass PDBs via direct Pod deletion, increasing outage risk.

**Important:** Drain completion does not prove application data is backed up or the service remains available. Availability tests and rollout states must be verified independently.

### 9.4. Executing Changes per Cluster Management Method

**Option 1 — Managed Kubernetes / immutable node pool:**

- Use the provider's node pool upgrade or image replacement workflow.
- Control surge/unavailable batches, zones, workload disruption, and PDBs.
- Verify new nodes run the exact expected OS image, kernel, runtime, and agents.
- Do not install packages manually on immutable nodes expecting changes to persist across scaling/replacement.

**Option 2 — Self-managed cluster:**

- Follow control-plane/kubelet upgrade order per the Kubernetes **version-skew policy** and deployment tool guides.
- Follow package manager/vendor runbooks for kernel and CRI runtime updates, explicitly noting restart/reboot steps.
- If deployed via `kubeadm`, follow only the supported `kubeadm` procedure for your version; do not run `kubeadm` commands on clusters managed by custom provider tooling.
- If runtime/Kubernetes updates alter the CRI socket or cgroup driver, verify kubelet reconnects properly.

Never present a generic `apt upgrade; systemctl restart; reboot` sequence as valid for all nodes, as it ignores compatibility checks and specific management mechanisms.

### 9.5. Verifying and Returning the Node to Service

After reboot or node replacement:

```bash
# Inspect versions and new node conditions.
kubectl get nodes -o wide
kubectl describe node NODE_NAME

# Inspect Pods and system recovery state.
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

For nodes **maintained in place**, only after versions, health, and tests pass should you consider:

```bash
# Use only in authorized lab/maintenance clusters.
kubectl uncordon NODE_NAME
```

If a node **was replaced** by a new node, do not uncordon the "old node" by habit; verify the new node registered cleanly and the old node is removed via the provider workflow. For specialized workloads, verify scheduling/affinity and zonal distribution.

### 9.6. Post-Node-Change Test Suite

| Layer | Minimum Test | Evidence |
|---|---|---|
| Kernel | `uname -r` or node inventory confirms **active** kernel fixes the CVE | Kernel release + distro advisory / node image |
| Runtime | CRI can create/stop/exec a test Pod with appropriate privileges | Kubelet/CRI health, Pod lifecycle |
| Workload | Readiness, application SLOs, and live requests | Latency, error rate, logs, synthetic checks |
| Network | DNS, Pod-to-Pod, Service, egress, and policy deny | Allowed/blocked connection results |
| Storage | Volume mount, valid read/write, detach/attach on Pod move | App/CSI events |
| Kernel security | Seccomp, capabilities, LSM, and cgroups still enforced | Pod `securityContext`, `/proc`/metrics where available |
| Host protection | Audit/telemetry/EDR/eBPF agents operating | Agent health, alerts |
| Resilience | Replicas adequately distributed, PDB back in compliant state | PDB/Deployment/StatefulSet status |

Do not conduct security tests by attempting real CVE exploits in production. Use vendor version/patch evidence, harmless protection-mechanism checks, and controlled functional verification.

## 10. Rollback Conditions and Safety Limits

### 10.1. When Must a Rollout Stop?

Predefine stop thresholds, such as:

- A new node fails to become `Ready` within the expected window or kubelet loses CRI connectivity.
- Pods fail to create due to seccomp, runtime, storage, or image pull errors.
- A flow that should be **blocked** by NetworkPolicy is **allowed**, or vice versa.
- Volumes fail to reattach/mount, data consistency breaks, or attach times exceed budget.
- Error rate, latency, or restarts exceed baseline beyond defined SLO thresholds.
- Audit/monitoring agents stop sending critical signals.
- Observed kernel/daemon version **does not match the approved patch**.

Thresholds should have concrete service-specific values rather than vague "if something goes wrong" rules. A canary batch is only useful if clear criteria exist to **halt**.

### 10.2. Rollback Differs by Asset Type

- **Application image:** Can often roll back to a previous digest, watching out for backward-incompatible schema/database migrations.
- **Immutable node:** Typically recovered by provisioning nodes from the prior approved image, accounting for bootstrap availability, image retention, and local data.
- **Kernel package:** Rollback may require booting an alternate kernel, configuring the bootloader, or restoring snapshots; downgrades are not guaranteed safe.
- **Runtime daemon:** Reverting versions can hit data/config/snapshotter schema changes. Only roll back along vendor-supported paths.
- **Kubernetes components:** Some downgrades/version skews are **unsupported**. Rolling forward to a compatible fix may be necessary instead of downgrading.
- **CNI/CSI:** Rollbacks can affect network/storage state; follow addon runbooks and test thoroughly.

An untested "reinstall the old version" rollback can create greater risk than the update itself. Therefore, **test rollback in staging**, or document its limits and alternative recovery paths.

### 10.3. How to Handle Rolling Back to a Version with a CVE

If rolling back reintroduces a critical CVE, evaluate the trade-off between **availability** and **exposure**. You must:

1. Confirm whether the rollback is approved, its exception expiration, and the accountable owner.
2. Apply reasonable compensating controls (reduce attack surface, block unnecessary exec permissions, restrict untrusted workloads, etc.).
3. Increase monitoring during the exception window.
4. Plan a compatible fix / roll-forward as soon as possible.

Do not treat "reverted to old version" as closing the incident while that version remains exploitable.

## 11. Automating Patching While Retaining Control

### 11.1. Sample Pipeline for Node Images

```mermaid
flowchart LR
  A["Advisory/CVE + asset inventory"]
  B["Select patched OS image + kernel/runtime"]
  C["Build or pin node image + hash"]
  D["Scan image/packages, match against advisories"]
  E["Lab: kernel/runtime/CNI/CSI tests"]
  F["Canary node pool"]
  G["Batched rolling update + SLO gate"]
  H["Verify active versions + store evidence"]
  A --> B --> C --> D --> E --> F --> G --> H
```

An automated system should be able to:

- **Block release** when packages/runtimes fall outside supported version sets or lack patch evidence.
- **Record config diffs:** kernel args, runtime sockets, cgroup drivers, seccomp, CNI/CSI.
- **Cap rollout batch size** and preserve spare capacity.
- **Auto-halt** when canary checks fail criteria, preventing blast-radius expansion.
- **Bind evidence** to node image digest/release, IaC commit, timestamp, and owner.
- **Re-inventory automatically** when nodes scale out or an autoscaler launches nodes from an old launch template.

A cluster can be "fully patched today" yet **tomorrow the autoscaler launches nodes from an old image** if the source configuration was not updated. Patching must update both **desired state** and running nodes.

### 11.2. Tool Categories and Usage Limits

Depending on the platform, you may use:

| Tool Category | Example Function | What Not to Assume |
|---|---|---|
| IaC/GitOps | Tracks node image, pool, addon, and version changes with review | Merging a PR does not prove nodes switched versions |
| Image builder | Produces OS/VM images with approved packages | Successful image build does not prove it boots cleanly |
| Cluster/node upgrade controller | Performs rolling node replacement with max-unavailable limits | Does not guarantee every stateful workload recovers |
| Scanner/SBOM | Identifies packages/CVEs and artifact components | May misread distro backports or miss the running kernel |
| Runtime policy/admission | Blocks policy-violating `privileged`/host access/`Unconfined` specs | Does not fix kernel CVEs itself |
| Observability/SLO | Measures post-canary regressions | Green metrics do not replace proof that a vulnerability is patched |

Do not automatically reboot all nodes simultaneously to "clear the CVE list." Production requires batching, concurrency controls, PDBs, checkpoints, and proper approvals.

## 12. Incident Examples: Patch Installed, Yet Node Still Flags CVE

### Scenario A — New Kernel Not Booted Yet

**Symptoms:** Package manager shows the fixed kernel installed, but host inventory reports `uname -r` on an older release; scanner continues alerting.

**Investigation:**

1. Compare the installed kernel package with the active kernel.
2. Check the distro advisory to see if the active kernel is within the patched set.
3. Check reboot schedules and livepatch mechanisms if used.
4. Identify whether the node hosts sensitive workloads needing drain/replacement before reboot.

**Remediation:** Maintain or replace the node per workflow. Afterward verify active kernel, modules/drivers, CNI, seccomp, Pod health, and save evidence.

**Lesson:** "Installed" does not mean "effective."

### Scenario B — `containerd` Updated, Kubelet Reports Runtime Error

**Symptoms:** A node just updated `containerd`. The node turns `NotReady`; new Pods fail to start.

**Investigation:**

- Does kubelet's CRI endpoint match the new runtime socket?
- Is the CRI plugin enabled and compatible with the Kubernetes version?
- Is the `containerd` service running, and do logs show config/snapshotter errors?
- Are `runc`/`crun` binaries and related libraries compatible?
- Did the cgroup driver, systemd delegation, or socket permissions change?

**Remediation:** Keep the node unschedulable; avoid rebooting/replacing the entire pool before identifying the fault. Test recovery per vendor runbook in canary and verify Pod creation before proceeding.

**Lesson:** Runtime upgrades must be tested with kubelet and the live environment, not just `containerd --version`.

### Scenario C — Kernel Patched, eBPF CNI Breaks

**Symptoms:** Node is `Ready`, but some Pods lose DNS or NetworkPolicy stops blocking egress.

**Investigation:**

- Is the new kernel compatible with the CNI/BPF agent and node image?
- Do CNI/agent logs report BPF load, verifier, BTF, map, or routing errors?
- Are there differences in iptables/nftables, CNI chaining, or kube-proxy replacement?
- Do tests separating Pod-to-Pod, Service, DNS, NodePort, and NetworkPolicy deny fail?

**Remediation:** Halt the batch, isolate the canary, and revert CNI/kernel to a vendor-supported pair using a verified recovery path. Never declare "security patch succeeded" when network isolation regresses.

### Scenario D — `libseccomp` Update Causes Startup Failures

**Symptoms:** An application or runtime tool begins failing syscalls after a node update; errors show `EPERM` or `ENOSYS`.

**Investigation:**

- Which containers actually have `RuntimeDefault`/`Localhost` profiles applied?
- Did the kernel/`libseccomp`/runtime change handling for newer syscalls?
- Does the error occur across all nodes/architectures?
- Is it reproducible with the old image digest in staging?

**Remediation:** Identify the syscall, ABI, errno, and code path; update the profile/binary per recommendations and test both startup and load. Never immediately switch to `Unconfined` or grant `CAP_SYS_ADMIN`.

### Scenario E — Autoscaler Launches Old Nodes Again

**Symptoms:** The team replaced the node pool; days later a new node appears running the vulnerable kernel/runtime.

**Investigation:** Which launch template/image ID created the node? Is there an un-updated node group, pool config, or IaC drift? Does the node belong to another auto-scaling group?

**Remediation:** Update desired state at the source, restrict allowed images, replace the off-version node, and add post-scale-out drift checks.

### Scenario F — Scanner Misclassifies Package Due to Backport

**Symptoms:** Scanner alerts that a host runs an upstream version lower than the upstream fixed version, while the distro advisory states the fix was backported.

**Investigation:** Obtain exact distro release, package version + release, and advisory mapping. Verify per vendor confirmation whether the affected code exists in the package build.

**Remediation:** Record vendor "fixed" evidence, update scanner feeds, or apply a conditional/expiring suppression if needed; do not blindly silence all alerts for that package/CVE.

**Lesson:** Resolve false positives with concrete evidence, never by guessing "the distro probably patched it."

## 13. Post-Update Monitoring and Evidence

### 13.1. Minimum Metric Set

| Signal | Question to Answer | Evidence |
|---|---|---|
| Node OS/kernel release | Are any nodes still running an affected kernel? | Active kernel, image release, advisory |
| CRI/OCI runtime versions | Do any nodes diverge from target versions or use older binaries? | Node info + runtime/daemon inventory |
| Kubelet/node readiness | Are nodes joining and staying stable in the cluster? | Node conditions, events, logs |
| Container start/restart failures | Are there regressions in container creation, seccomp, or snapshotter? | Pod events, kubelet/runtime logs |
| CNI/CSI health | Do networking/storage retain function and policy enforcement? | Allow/deny tests, DNS, mounts, agent metrics |
| Workload SLOs | Any post-change spikes in errors, latency, or restarts? | Before/after dashboards, canary report |
| Image and addon versions | Are any dependent addons or images unpatched? | SBOM, deployed digests, release manifests |
| Drift | Do newly autoscaled nodes retain the required image/fixes? | IaC desired vs. active inventory |
| Audit/security agents | Is runtime monitoring continuous? | Agent health, log ingestion |

If a node upgrade spans multiple days, inspect metrics by **node pool, zone, and timestamp**. A cluster-wide average can mask a failing canary node or a degraded zone.

### 13.2. Sample Update Record

```text
Change ID:                    HOST-PATCH-EXAMPLE-001
Environment:                  <staging/production>
Node pool / architecture:     <specify>
Old / new node image:         <release and source>
Active kernel before / after: <uname -r / node inventory>
CRI / OCI runtime before/after:<containerd/CRI-O, runc/crun, build>
Kubelet / CNI / CSI:          <compatible version tuple>
Advisory/CVE:                 <ID + vendor source>
Affected conditions:          <short description>
Fix and evidence:             <package release / image / advisory>
Backup / local data:          <status and owner>
Pre-change checks:            <results>
Canary and stop criteria:     <results>
Batch + zone + PDB:           <size and controls>
Security tests:               <seccomp/capabilities/policy/kernel>
Functional/SLO tests:         <results>
Rollback or recovery:         <path and test>
Approval / owner:             <accountable person>
Completion timestamp:         <UTC or explicit timezone>
Drift recheck:                <next date / trigger>
```

This is a template to fill in, not live cluster data. Avoid placing tokens, passwords, secret paths, or sensitive host lists in widely shared documents.

## 14. Practical DevSecOps Kernel and Runtime Update Checklist

### 14.1. Before Deciding to Patch

- [ ] Clearly identified the CVE/advisory and **affected conditions**; did not rely solely on CVSS or upstream version.
- [ ] Categorized whether the flaw lies in the kernel, CRI/OCI runtime, kubelet, CNI/CSI, host libraries, CI runners, or application image.
- [ ] Maintained a list of nodes/pools/architectures, distro builds, package releases, and **active kernels**.
- [ ] Used trusted package/advisory sources, checked distro backports and fixed versions.
- [ ] Assigned owners for node images, runtimes, addons, and workloads, plus target completion dates.
- [ ] Evaluated exposure from untrusted workloads, privileged Pods, host mounts, and runtime sockets.
- [ ] Put temporary mitigations and expiration dates in place if immediate patching is not feasible.

### 14.2. Before Deployment

- [ ] Reviewed **version-skew/compatibility** for the exact Kubernetes, runtime, kernel, CNI/CSI, drivers, and distro in use.
- [ ] Pinned node images/packages by release/ID rather than relying on unpinned "latest".
- [ ] Prepared appropriate backups/restores and identified local PVs, `emptyDir`, and stateful apps.
- [ ] Verified PDBs, replicas, capacity/headroom, and per-zone rollout plan.
- [ ] Tested in staging lab with production-like Pod security contexts, cgroups, seccomp, storage, and network policies.
- [ ] Defined canary batch and explicit SLO/security stop conditions.
- [ ] Prepared rollback/roll-forward plans, noting downgrade limitations.
- [ ] Determined whether reboot, daemon restart, or node replacement is required per **advisory and vendor runbook**, without guessing.

### 14.3. During the Update

- [ ] Executed cordon/drain under control; did not bypass PDBs or delete local state without approval.
- [ ] Updated only the number of nodes permitted within the disruption budget.
- [ ] Monitored scheduler capacity, pending Pods, PDBs, storage attach, and DNS/CNI.
- [ ] Halted rollout if security/availability tests failed rather than pushing through the whole pool.
- [ ] Did not enable `privileged`, `hostPath`, `Unconfined`, or CRI socket access as a "quick fix" for unclear regressions.
- [ ] Recorded investigation findings and config changes in the change record.

### 14.4. After the Update

- [ ] **Running** kernel and **active** runtime match the patched versions; advisory mapping is archived.
- [ ] Nodes are `Ready`, and kubelet/CRI/CNI/CSI and monitoring agents are healthy.
- [ ] Applications pass functional tests and meet SLOs; Pods/volumes recovered.
- [ ] Seccomp, capabilities, cgroups, and NetworkPolicies passed non-regression checks.
- [ ] Desired state in IaC/node pools is updated so autoscalers do not spawn old nodes.
- [ ] CVEs are closed with **remediation evidence**, not merely because a ticket was opened.
- [ ] Re-evaluation schedule/triggers set for new advisories, node images, or dependencies.

## 15. Practical Exercises and Self-Assessment

### Exercise 1 — Distinguishing Layers Needing Patching

A system reports the following state:

- `inventory-api` was rebuilt from a new base image and signed.
- A node still runs an older kernel release not yet confirmed patched.
- `containerd` has a new version installed, yet kubelet still reports the prior runtime version.
- The runtime scanner detects no CVEs in the application image.

**Tasks:**

1. Can you conclude the host is secure? Why or why not?
2. What else must be checked to know which `containerd` version is actually running?
3. Does rebuilding the image change the node's shared kernel?
4. What types of evidence are required to close a kernel CVE?
5. If the patched kernel package is installed yet `uname -r` remains old, what is the next logical action?

**Hint:** Application, runtime, and kernel evidence must be independent. The `containerd` situation requires inspecting packages, services, the CRI endpoint, and node images; the kernel requires checking the active release and specific reboot/livepatch requirements.

### Exercise 2 — Building a Version Inventory Table

On a Kubernetes lab VM, collect via **read-only commands**:

```bash
uname -r
uname -m
cat /etc/os-release
containerd --version
runc --version
kubectl get nodes -o wide
kubectl get node NODE_NAME -o yaml
```

For any command unavailable on the machine, explicitly record "not available" instead of installing tools arbitrarily or guessing. Do not read configuration files outside your authorized scope if testing on an organizational system.

**Result table to complete:**

| Component | Desired | Installed | Active | Source/Advisory | Sufficient Fixed Evidence? |
|---|---|---|---|---|---|
| Kernel | … | … | … | … | … |
| Distro/host OS | … | … | … | … | … |
| Containerd/CRI-O | … | … | … | … | … |
| `runc`/`crun` | … | … | … | … | … |
| Kubelet | … | … | … | … | … |
| CNI/CSI | … | … | … | … | … |

**Criteria:** Distinguish "no data" from "not affected"; explain why `kubectl get node` does not replace distro advisories.

### Exercise 3 — Analyzing a Hypothetical CVE

A hypothetical OCI runtime advisory states a vulnerability can be exploited by an **untrusted-controlled image** when the runtime creates or execs a new process; a patch exists in a vendor-confirmed release.

Three environments:

- Environment A: internal batch jobs, images only from controlled registries.
- Environment B: CI runners handling not-fully-trusted branches/PRs.
- Environment C: multi-tenant Kubernetes where tenants deploy custom images but are restricted by admission.

**Task:** Create a table for each environment: affected conditions to verify, entry path, current Pod/host privileges, priority, temporary mitigations, patching approach, testing method, and owner.

**Hint:** Do not automatically assign "high" risk solely because Environment B runs CI. You must examine whether attackers control images, runner/runtime socket privileges, sandboxing, advisory details, and mitigation status—though it is a priority target for investigation.

### Exercise 4 — Designing a Canary and Rollback Plan

A cluster has **12 worker nodes** evenly split across 3 availability zones, serving two Deployments and one StatefulSet. Each Deployment has multiple replicas, while the StatefulSet uses volumes requiring reattachment. You need to update the node image to remediate a kernel CVE.

Propose:

1. Data to survey before draining: replica counts, PDBs, zone spread, capacity, local volumes, and node affinity.
2. Smallest meaningful canary size and stop thresholds.
3. Canary test sequence: active kernel, runtime, DNS, NetworkPolicy allow/deny, volumes, seccomp, application SLOs.
4. Conditions to expand batched rollout and per-zone impact.
5. Recovery plan if the kernel works with the runtime but CSI fails to attach volumes.
6. How to update the node pool's desired image so the autoscaler does not recreate vulnerable nodes.

**Hint:** Do not hardcode "three nodes per batch" before knowing replicas/PDBs and topology. Size batches from the actual disruption budget and verify between batches.

### Exercise 5 — Identifying False Statements

Evaluate and explain each statement:

1. "If the image scans clean, the node's kernel cannot be exploited."
2. "Installing a new kernel package successfully is enough; no need to check `uname -r`."
3. "A newer `containerd` version means `runc` is definitely updated."
4. "A `Ready` node means NetworkPolicy, CSI, and seccomp still work accurately."
5. "If a scanner reports a CVE on an upstream version, every distro package with that upstream version is unpatched."
6. "`kubectl cordon` automatically stops running Pods."
7. "`kubectl drain` can ignore PDBs to move faster without impacting availability."
8. "Kernel/runtime rollback is always possible simply by reinstalling the old package."
9. "Once all nodes are upgraded, we are done—no need to touch autoscaler configs."
10. "Livepatching always fully replaces reboots and node image updates."

**Guidance:** All ten statements are **false as general assertions**. Learners must explain their scope of validity, data sources, and exceptions for each.

### Exercise 6 — Incident Tabletop

After a Linux kernel update, the canary node is `Ready` yet Pod-to-database traffic sees rising timeouts. An engineer suggests disabling NetworkPolicy and granting `CAP_NET_ADMIN` to application Pods to "test quickly."

Write a playbook covering:

1. Decision to **halt the batch** based on SLOs and tests.
2. Collecting active kernel, runtime/CNI versions, and change logs.
3. Distinguishing DNS failures, route/service failures, NetworkPolicy denies, and TLS/database refusals.
4. Testing one allowed flow and one denied flow from the **actual Pod/network namespace**.
5. Checking CNI/kernel compatibility, conntrack, dataplane, or related modules.
6. Recovering to an approved version pair without expanding application privileges unnecessarily.
7. Recording root cause, evidence, and criteria to resume canary.

**Hint:** Never disable NetworkPolicy as a production workaround. Investigate on the canary node or in staging to avoid widening attacker lateral movement paths.

### Exercise 7 — Two Types of SBOMs Scenario

An organization has an **application image SBOM** but no OS/node package inventory. Security sees a CVE affecting `libseccomp` and another CVE affecting a library inside the Python image.

Design a table:

| Vulnerability | Where Is Component Used? | Owner | Where Does the Patch Live? | Recreate/Reboot Needed? | Evidence |
|---|---|---|---|---|---|
| Node `libseccomp`/runtime | … | … | … | … | … |
| Python library inside image | … | … | … | … | … |

**Hint:** Do not assume every `libseccomp` CVE requires a reboot; follow the specific advisory and runtime configuration. The Python image may need rebuilding/redeploying even if the host does not change.

## 16. Rules to Remember and Completion Criteria

A learner has mastered this lesson when they can:

- Clearly delineate **container image ↔ OCI/CRI runtime ↔ host kernel**.
- Separate **installed** packages from **running** binaries/kernels.
- Specify the evidence needed to conclude a **specific CVE** is fixed on a distro/node image.
- Identify compatibility dependencies among kubelet, CRI, OCI runtime, CNI/CSI, systemd, cgroups, seccomp, and the kernel.
- Explain why updating one layer can trigger a security regression in another.
- Plan canary rollouts with PDBs, topology, volumes, capacity, and SLO gates.
- Execute **read-only observations** correctly without arbitrarily granting host access or editing production configs.
- Propose vendor-aligned rollback/roll-forward paths, knowing downgrades are not always supported.
- Verify both **patched versions** and **that security boundaries remain effective**, especially network policies/LSM/seccomp.
- Manage desired state for node pools and CI runners so flaws do not return after scale-out.

## References

- [Kubernetes — Upgrading a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/): cluster and node upgrade planning.
- [Kubernetes — Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/): compatibility limits among Kubernetes components.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): semantics of cordon, drain, eviction, DaemonSets, and local data.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions and PodDisruptionBudget.
- [Kubernetes — Node Status](https://kubernetes.io/docs/reference/node/node-status/): Node conditions and node-reported info.
- [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI, cgroup drivers, and runtime requirements.
- [containerd — Project documentation](https://containerd.io/docs/): managing the container runtime and related components.
- [CRI-O — Project repository](https://github.com/cri-o/cri-o): Kubernetes CRI runtime.
- [runc — OCI runtime repository](https://github.com/opencontainers/runc): OCI runtime, releases, and security advisories.
- [Linux kernel — Documentation](https://docs.kernel.org/): kernel APIs, security mechanisms, and operational documentation.
- [Linux kernel — CVE handling](https://docs.kernel.org/process/cve.html): CVE handling and lookup from the kernel project; cross-check with your distro's advisories.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices): example advisory source for Ubuntu packages.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/): example CVE mapping for Debian releases.
- [Red Hat Security Advisories](https://access.redhat.com/security/security-updates/): example CVE/backport assessment source in the RHEL ecosystem.
- [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): reference for known exploitation status, combined with real exposure assessment.

**Core Message:** Updating the kernel and container runtime is not merely "bumping versions to clear alerts." A reliable workflow requires **inventorying where the vulnerability actually resides, choosing vendor-confirmed patches, ensuring compatibility, deploying in recoverable batches, verifying actually running versions, and confirming security boundaries remain effective**. Only when host and image lifecycles are governed in parallel does container defense meaningfully reduce risk from build through runtime.