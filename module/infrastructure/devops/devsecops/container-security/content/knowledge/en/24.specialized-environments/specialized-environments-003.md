# Windows Containers and Differences from Linux Containers

> **Chapter:** Specialized Environments  
> **Lesson:** Windows Containers and Differences from Linux Containers  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security from build, image scanning/SBOM/provenance, and registries to privilege restriction, Secrets, Kubernetes policies, runtime monitoring, and incident response. Focus: **what changes when containers run Windows instead of Linux?**

## 1. Real-World Problem: Linux `securityContext` Cannot Be Copied to Windows

A .NET Framework application migrating from Windows Server VMs to Kubernetes needs a Windows Server Core base image. The deployer takes a Linux template:

```yaml
securityContext:
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

If the Pod declares `spec.os.name: windows`, Kubernetes may **reject** several of those fields because they are Linux-only. The wrong fix is deleting the entire `securityContext` and running the Windows image with its default user, which may be `ContainerAdministrator`. Another misconception: a DevOps team sees Docker Windows supports `--isolation=hyperv` and assumes Kubernetes Windows Pods also have VM isolation. Per current Kubernetes documentation, Windows Pods only support **process isolation**, not Hyper-V isolation.

Windows Secrets also differ: data from a Secret volume may exist in plaintext on local node storage, and cannot by default be assumed to sit on Linux `tmpfs`. Protecting Windows workloads therefore requires Windows-native identity/ACLs, node encryption, and HostProcess policies.

### Objectives

Learners will:

1. Distinguish Linux containers, Windows process isolation, and Windows Hyper-V isolation.
2. Understand Windows host/kernel and container image OS build compatibility.
3. Configure Windows Pods with `spec.os.name`, `nodeSelector`/Windows build, and `windowsOptions.runAsUserName`.
4. Explain `ContainerUser`/`ContainerAdministrator`, SIDs/NTFS ACLs in place of UID/GID/capabilities/seccomp.
5. Recognize HostProcess, gMSA, Secret projection, and Windows CNI/HNS/HCS risks.
6. Practice Docker/Kubernetes **in approved labs**, using positive/negative dry-runs without creating real HostProcess Pods.
7. Design image signing/SBOM/CVE, CI policies, patching, and incident response tailored to Windows.

**Prerequisites:** familiarity with Pods/Deployments, Docker, Linux `securityContext`, ServiceAccounts, and NetworkPolicy. When no Windows node is available, perform the read-only and dry-run portions; do not install nodes/Hyper-V/runtimes yourself.

## 2. Comparing Three Container Types

| Attribute | Linux process container | Windows process-isolated container | Windows Hyper-V-isolated container |
| --- | --- | --- | --- |
| Process kernel | Linux host kernel | Windows host kernel | Dedicated Windows kernel inside a utility VM |
| Primary isolation | Namespaces/cgroups/capabilities/seccomp/LSM | Windows namespaces/job objects/HCS/HNS/ACLs | VM boundary and Windows container mechanisms |
| Identity | UID/GID, Linux capabilities | User/SID, access token, ACL | Windows identity inside VM |
| Compatible image | Linux image | Windows image matching host OS build | Windows image per Hyper-V compatibility matrix |
| Docker Windows engine | Linux mode requires matching VM/WSL2 | `--isolation=process` | `--isolation=hyperv` |
| Kubernetes Windows Pods | Cannot run Linux images on Windows nodes | Supported | Not currently supported by Kubernetes |
| Needs Secret/RBAC/egress policies? | Yes | Yes | Yes |

**Caution:** Docker isolation mode names differ from Kubernetes `RuntimeClass` and also differ from VM-backed sandboxes on Linux. Do not cite a class named `hyperv` as proof that Windows Kubernetes has Hyper-V enabled.

## 3. Architecture of Windows Containers on Kubernetes

```mermaid
flowchart TD
  G["Pod manifest/Deployment"] --> A["API server: RBAC, admission, PSS"]
  A --> S["Scheduler: Windows OS/build node selector"]
  S --> K["Windows kubelet"]
  K --> C["containerd Windows CRI"]
  C --> H["Host Compute Service (HCS)"]
  C --> N["CNI + Host Networking Service (HNS)"]
  H --> P["Windows process-isolated container"]
  P --> W["Windows host kernel"]
  N --> V["Windows vNIC/vSwitch/VFP network policies"]
```

Layers:

- Kubelet calls CRI to create containers.
- Containerd/CRI uses Windows host APIs/HCS.
- HNS manages virtual networks, endpoints, and CNI-related policies.
- Windows job objects and namespace filtering restrict resources/processes.
- Kubernetes RBAC/admission determines who can create Pods; it does not automatically set Windows ACLs across host files.
- HostProcess is a high-node-privilege case, not a choice for ordinary applications.

## 4. Windows Process Isolation: Shared Kernel

In Windows process isolation, containers **share the host Windows kernel**, conceptually similar to Linux containers sharing the host Linux kernel though internal mechanisms differ.

- `ContainerAdministrator` inside a container is not by default the host Administrator; however, many resources/mounts can still be affected if misconfigured.
- Kernel/HCS/containerd vulnerabilities and node administrator compromise remain shared risks.
- There are no Linux POSIX capability sets, `no_new_privs`, or Linux-like seccomp/SELinux runtime semantics.
- To reduce attack surface: `ContainerUser`, Windows ACLs, Secret/RBAC, CNI egress policies, image trust, and node isolation when needed.
- Do not treat Windows process isolation as a VM per tenant; untrusted workloads need an explicit threat model and separate nodes/clusters when required.

## 5. Docker Windows Has Hyper-V Isolation; Kubernetes Windows Does Not

On **Docker Windows engine** with confirmed host/image compatibility and authorized privileges:

```powershell
# Windows host lab, process isolation:
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C ver

# Only when host has Hyper-V installed and this mode is supported:
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C ver
```

Hyper-V isolation provides a utility VM with its own Windows kernel, increasing separation from the host in exchange for startup/resource cost. That does **not** mean Kubernetes Windows Pods support Hyper-V isolation. Windows process-isolated containers in Kubernetes have different constraints than standalone Docker.

Linux containers on Windows developer desktops normally run via a Linux VM/WSL2; they are not Linux binaries executed directly by the Windows kernel.

## 6. Windows Base Images and Windows Host Builds

| Image family | Suitable for | Notes |
| --- | --- | --- |
| `mcr.microsoft.com/windows/nanoserver:ltsc2022` | Windows API subset apps, modern runtimes | Leaner, lacks full PowerShell/.NET Framework |
| `mcr.microsoft.com/windows/servercore:ltsc2022` | .NET Framework, broader Windows APIs, PowerShell | Large image, patching/resource costs |
| `mcr.microsoft.com/windows/server:ltsc2022` | Workloads needing exceptionally broad Windows APIs | Huge footprint, requires justification |
| `ltsc2025` images | Supported Windows Server 2025 hosts | Check image/build compatibility and availability |
| Linux `alpine`/`ubuntu` | Linux nodes | Does not run under Windows process isolation |

Kubernetes Windows nodes currently support Windows Server 2022/2025 per the respective version/distribution. Windows process isolation has host/image version compatibility requirements; do not assume every older image runs on every newer node.

Example Windows Server 2022 node label:

```yaml
nodeSelector:
  kubernetes.io/os: windows
  node.kubernetes.io/windows-build: "10.0.20348"
```

Windows Server 2025 has a different build (for example, `10.0.26100`). **Read the actual node labels** and check the Microsoft Windows container compatibility matrix before deploying.

**Two independent patch lifecycles:** update the Windows host kernel/HCS/HNS/kubelet/CRI; simultaneously rebuild/rebase Windows base image layers, scan CVEs, and sign/pin image digests. A patched host does not automatically update running images, and vice versa.

## 7. Windows and Linux in the Same Cluster, Never the Same Pod

```mermaid
flowchart LR
  C["Kubernetes control plane"] --> L["Linux worker"]
  C --> W["Windows worker"]
  L --> P1["Linux Pod: app + Linux sidecar"]
  W --> P2["Windows Pod: app + Windows sidecar"]
  P1 <-. "Service, HTTP, mTLS" .-> P2
```

Never place a Windows container and a Linux sidecar inside the same Pod. Separate into Pods matching node OS/architecture; connect via Service/DNS/mTLS.

Review image platforms, service-mesh sidecars, logging/security DaemonSets, CNI, CSI/PVCs, and deployment templates separately. A Linux-only agent/image is not automatically compatible with Windows nodes.

## 8. `spec.os.name` Is Not a Scheduler Selector

```yaml
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    node.kubernetes.io/windows-build: "10.0.20348"
```

- `spec.os.name: windows` defines OS semantics/API field validation.
- `nodeSelector: kubernetes.io/os: windows` is the scheduler constraint to select a Windows node.
- `node.kubernetes.io/windows-build` helps select the right Windows host version for the image.
- Kubernetes **does not use `spec.os.name` directly for scheduling**.
- Tainted Windows nodes may require tolerations, yet tolerations do not force node placement.
- Do not grant permissions to modify node labels/taints or deployment `nodeSelector` to untrusted tenants.

An API-valid manifest can still remain `Pending` if no compatible node exists.

## 9. Linux `securityContext` Fields Invalid on Windows Pods

| Linux field | On Windows `spec.os.name=windows` | Appropriate alternative |
| --- | --- | --- |
| `runAsUser`, `runAsGroup` | Not supported | `windowsOptions.runAsUserName`, Windows user/SID |
| `fsGroup`/`supplementalGroups` | Not supported | NTFS ACLs, Windows storage drivers |
| `capabilities.add/drop` | Not supported | `ContainerUser`, Windows permissions/host hardening |
| `allowPrivilegeEscalation` | Linux NNP semantics not supported | Forbid HostProcess and restrict Windows process tokens |
| `seccompProfile`, SELinux, AppArmor | Linux-only | Windows-native OS/EDR controls |
| `readOnlyRootFilesystem` | Not supported | Read-only data volumes, ACLs; Windows registry requires writable filesystem |
| `privileged` | Linux-style privileged not supported | HostProcess strictly for admin/system agents |
| `procMount`/`shareProcessNamespace` | No Linux `/proc`/process ns model | Windows process/job object mechanisms |
| Linux `sysctl` | Not supported | Windows host/HNS configuration per OS support |
| `runAsNonRoot` | **Supported** | Pair with `ContainerUser` for standard apps |

Proper direction for a Windows `securityContext` snippet:

```yaml
spec:
  os:
    name: windows
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
  containers:
    - name: app
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      securityContext:
        windowsOptions:
          runAsUserName: ContainerUser
```

This is a **fragment**, without selectors/commands. Linux-only fields may be rejected by API validation before PSS policy evaluation; classify errors accurately.

## 10. ContainerUser, ContainerAdministrator, and ACLs

Windows containers provide built-in `ContainerUser` (restricted) and `ContainerAdministrator` (administrative privileges within the container). Per documentation, Nano Server images typically default to `ContainerUser` while Server Core images typically default to `ContainerAdministrator`. **Do not rely on defaults** in production.

Illustrative Windows Dockerfile:

```dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:\app
# Setup/build requiring elevated privileges only in a reviewed stage.
USER ContainerUser
CMD ["cmd.exe", "/S", "/C", "whoami"]
```

In Windows, access tokens carry SIDs and privileges; NTFS ACLs control file/object access instead of Linux UID/GID/`chmod` and capabilities. **Read-only** verification in a lab container:

```powershell
whoami
whoami /user
whoami /groups
icacls C:\app
```

Do not alter ACLs on `C:\` or `C:\Windows`, and never grant `Everyone:(F)` to fix errors. If an app needs write access, grant narrow permissions strictly to the data directory rather than running `ContainerAdministrator` or HostProcess by default.


## 11. HostProcess: High-Privilege Node Path on Windows

Windows does not support Linux-style `privileged: true`. Kubernetes provides **HostProcess containers** to run certain system/node agents (networking, logging, storage, security). HostProcess is not an ordinary application container; it can access host resources powerfully and must be protected like node-administration code.

Characteristics:

- `securityContext.windowsOptions.hostProcess: true` is a Windows-specific flag.
- A HostProcess Pod must set `hostNetwork: true` and configure an appropriate Windows `runAsUserName`.
- Host-level Windows accounts, HostProcess mount/pipe access, and privileges can extend the blast radius to the node.
- Pod Security Standards **Baseline** and **Restricted** block HostProcess. Only approved system workloads may use profiles/namespaces permitting it.
- Avoid switching production apps to HostProcess upon hitting `Access is denied`; first inspect ACLs/user/volumes.

### 11.1. HostProcess Manifest for Recognition Only — Do Not Create for Real

```yaml
# DO NOT create this Pod for real; use --dry-run=server only in a Restricted lab namespace.
apiVersion: v1
kind: Pod
metadata:
  name: win-bad-hostprocess
  namespace: windows-security-lab
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
  hostNetwork: true
  securityContext:
    windowsOptions:
      hostProcess: true
      runAsUserName: 'NT AUTHORITY\SYSTEM'
  containers:
    - name: agent
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["cmd.exe", "/S", "/C"]
      args: ["echo DRY_RUN_ONLY"]
      securityContext:
        windowsOptions:
          hostProcess: true
          runAsUserName: 'NT AUTHORITY\SYSTEM'
```

**Never run `kubectl apply -f win-bad-hostprocess.yaml`.** If a namespace permits HostProcess, this manifest would create a high-privilege workload; negative cases must only be sent as server dry-runs and the denial reason must be verified.

### 11.2. Protecting HostProcess

- Restrict creating/editing Pods, DaemonSets, and HostProcess using RBAC + admission.
- Isolate node-agent namespaces and allow only signed/digest-pinned images.
- Do not grant AD/gMSA/domain admin identities unless genuinely needed.
- Protect Windows node services, host named pipes, ETW/Event Logs, and storage volumes.
- Track who creates HostProcess, on which node, with which image digest; require approval and expiration.
- If a HostProcess container is compromised, investigate **the entire node and co-located Pods**, not just one container.

## 12. Pod Security Standards by OS Type

Pod Security Admission offers `Privileged`, `Baseline`, and `Restricted` levels. For Windows Pods declaring `spec.os.name: windows` on supported Kubernetes versions:

- Rules for Linux `capabilities`, `seccomp`, and `allowPrivilegeEscalation` are not enforced the Linux way.
- `runAsNonRoot` remains meaningful and Restricted requires non-root/non-admin processes.
- HostProcess is forbidden by Baseline and Restricted.
- Checks covering host access, `securityContext`, and volume types must be evaluated under Windows semantics.
- PSS does **not** automatically configure NTFS ACLs, encrypt node disks, bind gMSAs, or verify host/image build matching.

### 12.1. Enterprise Policies Must Branch for Windows and Linux

```text
If Pod OS == windows:
  require nodeSelector kubernetes.io/os=windows
  verify compatible Windows build/image family
  require runAsNonRoot and ContainerUser for regular apps
  deny HostProcess/host named pipes in app namespaces
  enforce image digest, signature, provenance, and SBOM
  control gMSA, ServiceAccount, Secrets, network egress

If Pod OS == linux:
  require runAsNonRoot, allowPrivilegeEscalation=false
  require capabilities.drop=ALL, appropriate seccomp/LSM
  deny privileged, hostPath, and runtime sockets per policy
```

This is pseudocode, **not** an API object. Implement via `ValidatingAdmissionPolicy`/CEL, Kyverno/Gatekeeper, or webhooks appropriate to version/platform, with positive/negative fixtures for both OSes. If users can modify `nodeSelector` or Pod labels to bypass checks, protect the source of truth for selectors and ownership.

## 13. Windows Secret Volumes Require Node Disk Protection

Kubernetes Secrets are provided to Pods via environment variables or volumes on both OSes. However, **Windows Secret volume data can be written in plaintext to local node storage**; on Linux, Kubernetes typically uses `tmpfs` for Secret volumes.

Controls required:

1. **Windows file ACLs** protecting where the node stores Secret projection data.
2. **BitLocker/volume encryption** for node disks and encryption key management.
3. Kubernetes Secret encryption at rest in etcd — separate from protecting node storage.
4. RBAC on `get/list/watch secrets`, `create pods`, `pods/exec`, and host permissions.
5. Restricted container mounts; disable `automountServiceAccountToken` when the app does not need the API.
6. Use external secret providers/CSI/workload identity only if **Windows support is verified**.
7. Narrow credential scope, short TTLs, and rotate/revoke at the issuer if suspected leaked.
8. Log redaction and control over backups/snapshots/exports since Secrets may be copied.

**Do not use real Secrets in labs and do not print env/passwords for testing.** Deleting a Pod or Kubernetes Secret object does not revoke credentials that have left the cluster.

## 14. Windows Identity, Kubernetes ServiceAccounts, and gMSA

| Identity type | Issuer | Purpose |
| --- | --- | --- |
| Kubernetes ServiceAccount | Kubernetes API | Call Kubernetes API per RBAC |
| `ContainerUser`/local Windows user | Windows container | Access token/ACL for processes and files |
| Group Managed Service Account (gMSA) | Active Directory | Domain/Kerberos access to SQL/SMB/Windows services |
| Cloud workload identity | Cloud IAM/STS | Cloud APIs via federation, scope, and TTL |

**gMSA is not a ServiceAccount token.** Kubernetes supports gMSA via the `GMSACredentialSpec` CRD, mutating/validating admission webhooks, and the RBAC `use` verb restricting which ServiceAccount may reference a credential spec.

```mermaid
flowchart LR
  P["Windows Pod gmsaCredentialSpecName"] --> W["gMSA webhooks"]
  S["Kubernetes ServiceAccount"] --> R["RBAC: use exact gMSA spec"]
  R --> W
  W --> C["Windows container runtime"]
  C --> A["AD identity / Kerberos to service"]
```

A CredentialSpec describes a gMSA for the runtime, not a plaintext password. Setting up Active Directory, SPNs, gMSA rights, CRDs/webhooks, and node domain membership is the identity/platform operator's responsibility, **not part of self-provisioned labs**.

### 14.1. gMSA Snippet — For Review Only

```yaml
spec:
  os:
    name: windows
  serviceAccountName: app-gmsa
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
      gmsaCredentialSpecName: example-app-gmsa
  nodeSelector:
    kubernetes.io/os: windows
```

Do not create gMSAs yourself, do not grant `use *` across all credspecs, and never bake AD passwords into images/Pods/CI logs. Test positive/negative `use` permissions only in a lab cluster where operators have prepared gMSA.

## 15. Windows Networking: HNS/CNI Is Not Linux iptables

Windows networking uses HNS/HCS, virtual NICs, virtual switches, and policies (VFP) through the CNI plugin. Linux CNI may rely on iptables/nftables/eBPF; identical feature matrices cannot be assumed.

A `NetworkPolicy` object **does not prove** the Windows dataplane enforces every rule. Check plugin support and run connectivity tests.

| Case | Check | What to avoid |
| --- | --- | --- |
| DNS/Service | Windows Pod resolves and connects to Service | Do not treat failed `ping` as proof all TCP/UDP fails |
| Linux↔Windows | HTTP/mTLS communication across two Pods | Never place a Linux sidecar in a Windows Pod |
| Egress deny | TCP connection to unpermitted endpoint fails due to policy | Do not rely on reading NetworkPolicy YAML alone |
| Local ServiceIP/NodePort | Verify actual Windows HNS/CNI behavior | Do not assume identical behavior to Linux |
| IPv6/overlay | CNI version/feature matrix | Do not infer universal support |
| Service mesh | Sidecar Windows image/proxy support | Never copy a Linux iptables agent |

Some Windows CNI implementations have limits on ICMP/NAT, local NodePort, or IPv6 overlays. Test **TCP/HTTPS application requests** and correlate with plugin telemetry rather than relying solely on `ping`.

## 16. Windows Storage: Root Filesystem and NTFS ACLs Differ from Linux

Windows containers use Windows registry state, NTFS/layered filesystems, and permissions via ACLs/SIDs:

- `readOnlyRootFilesystem: true` is not supported like Linux because system/registry processes require writes.
- Read-only **data volumes** can be useful when supported by the storage driver.
- Windows paths use formats like `C:\app`, `C:\data`; do not copy `/var/run` from Linux.
- Volume user/group/mode bits/`fsGroup` do not share the same semantics.
- Docker vs. containerd/CSI may differ in how directories/single files are mounted.
- CSI/PVC/SMB/NTFS/backups require testing for Windows node support.
- Host named pipes or admin shares must be blocked for regular apps.
- BitLocker, ACLs, and Secret rotation remain essential because Windows nodes may store Secret data locally.

Do not fix permission errors by elevating the entire Pod to `ContainerAdministrator` or HostProcess. Identify the exact user, ACL, path, and storage driver.

## 17. Windows Resource Management Differs from cgroups

| Aspect | Linux | Windows |
| --- | --- | --- |
| Process/resource boundary | cgroups, namespaces | Job objects, Windows container namespace filtering |
| CPU/memory | Kubernetes requests/limits + cgroup enforcement | Requests/limits with different Windows implementation |
| HugePages | Supported per node/kernel | Not supported in the Linux way |
| PIDPressure/eviction | Linux kubelet/cgroup metrics | Windows kubelet support/behavior differs |
| Process debug | `/proc`, `CapEff`, `NoNewPrivs` | Windows tools/performance counters/Event Logs |
| Termination/lifecycle | Linux signals/process model | Windows services/job objects semantics |

Do not use `cat /proc/1/status` as evidence on Windows; use Windows process/node metrics, containerd/HCS events, and performance tests. Windows memory overcommit/scheduling can differ, so set appropriate requests/limits and test eviction/failure modes.

## 18. Logging and Windows-Native Runtime Monitoring

`kubectl exec` and `kubectl logs` still function at the Kubernetes API level, yet the command environment differs:

- `cmd.exe` is present in suitable Windows images; PowerShell is usually present on Server Core but **not by default** on Nano Server.
- Windows Event Logs, ETW, HCS/HNS/containerd telemetry, and Windows-native EDR are essential.
- Host assumptions based on Linux auditd/eBPF/seccomp/Falco do not automatically hold on Windows nodes.
- Windows security/logging DaemonSets or HostProcess require Windows-compatible images and node-privilege review.
- Logs may contain HTTP headers, cookies, API keys, Kerberos/AD metadata; use structured logging allowlists/redaction.
- Protect exporters, archives, session recordings, and `pods/log`/`pods/exec` permissions.
- Monitor HCS/HNS errors, container crashes, image pull latency, node patch/reboot events, and HostProcess creation.

**Never put real credentials on command lines or in incident tickets** to prove an application works.

## 19. Lab A — Docker Windows: Safe Observation of Process/Hyper-V Isolation

**Execute only** on a lab Windows host/VM with a Docker Windows container engine, daemon access, and confirmed image/host compatibility. Never enable Hyper-V, install runtimes, edit `daemon.json`, or run Docker on a production host solely for learning.

### Step 1 — Inspect Windows Host and Daemon

```powershell
docker version
docker info --format '{{.OSType}}'
Get-ComputerInfo | Select-Object OsName,OsVersion,OsBuildNumber
```

If Engine OS is `linux`, **SKIP** the Windows process container lab; Docker Desktop may be using the Linux VM/WSL2. Do not treat a Linux container running on a Windows desktop as Windows process isolation.

### Step 2 — Inspect Image Platform When Available

```powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} {{.Architecture}}'
```

If the image is not present, pull only if permitted and disk/network capacity allows; Windows images are sizable. If unavailable, record `SKIPPED: image absent`.

### Step 3 — Process Isolation Non-Admin Identity

```powershell
docker run --rm --isolation=process --user ContainerUser mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C "whoami && ver"
```

**Expected:** process runs as `ContainerUser` and matches the image version. If host/image version mismatch occurs, **do not** disable compatibility checks or elevate privileges. Consult Microsoft's compatibility matrix.

### Step 4 — Optional Hyper-V Isolation (Docker, Not Kubernetes)

Only when the operator confirms host/Hyper-V/nested virtualization support:

```powershell
docker run --rm --isolation=hyperv --user ContainerUser mcr.microsoft.com/windows/servercore:ltsc2022 cmd.exe /S /C "whoami && ver"
```

`whoami` output may look almost identical to process mode, which **does not prove identical isolation**. To inspect the mode via `docker inspect`, run a longer-lived lab container and inspect it before deletion. The `--rm` container above disappears once the command finishes.

**Key takeaway:** Docker isolation options do not equate to Kubernetes Windows `RuntimeClass` support.

## 20. Lab B — Inventory Windows Nodes and Build Labels (Read-Only)

**Goal:** determine whether the lab cluster has Windows nodes, and distinguish OS, image build, and CRI version. Do not create or modify resources.

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get nodes -L kubernetes.io/os,node.kubernetes.io/windows-build

kubectl get nodes -l kubernetes.io/os=windows --show-labels
```

Expected:

- If Windows nodes exist, `kubernetes.io/os=windows` will appear.
- The `node.kubernetes.io/windows-build` label indicates the Windows OS build, which must be matched against image tags.
- If only Linux nodes exist, **SKIP** the subsequent Windows runtime lab; never create new nodes or label a Linux node as Windows.
- `containerRuntimeVersion` from Node status shows the CRI version, not proof that an image is compatible or a Windows process will run successfully.

Create a lab evidence matrix:

| Node | OS | Windows build | CRI | Image planned | Ready/compatible? |
| --- | --- | --- | --- | --- | --- |
| WIN-LAB-01 | windows | Example 10.0.20348 | containerd version | servercore:ltsc2022 | Verify |
| WIN-LAB-02 | windows | Example 10.0.26100 | containerd version | servercore:ltsc2025 | Verify |

Both build labels and images in the table are **examples**, not a list of actual nodes in your cluster.

## 21. Lab C — Positive/Negative Server-Side Dry-Run with Windows Pod

**Goal:** author a safe Windows manifest, test Windows API field semantics and HostProcess denial without creating privileged Pods.

**Prerequisites:** Kubernetes lab cluster with Pod Security Admission and permissions to create namespaces/Pods. If no Windows node exists, you can still test the API dry-run, yet **must not infer runtime execution works**.

### Step 1 — Dedicated Namespace

```bash
kubectl create namespace windows-security-lab

kubectl label namespace windows-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace windows-security-lab --show-labels
kubectl auth can-i create pods -n windows-security-lab
```

If the namespace already exists and belongs to someone else, **do not** modify labels; pick a new lab namespace and update all files consistently. In production, pin a tested PSS version; `latest` is used only for the lab example.

### Step 2 — Positive Fixture: `win-good.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: win-good
  namespace: windows-security-lab
  labels:
    app: win-good
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    node.kubernetes.io/windows-build: "10.0.20348"
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    windowsOptions:
      runAsUserName: ContainerUser
  containers:
    - name: test
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command"]
      args:
        - "Write-Output 'WINDOWS_LAB_OK'; Start-Sleep -Seconds 600"
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 1024Mi
      securityContext:
        windowsOptions:
          runAsUserName: ContainerUser
```

**Use only with matching Windows Server 2022 node/image.** Omit Linux-only seccomp/APE/capabilities/RO rootfs. Server Core images include PowerShell; Nano Server does not by default. The app runs as `ContainerUser` and does not auto-mount the API token.

Check admission:

```bash
kubectl apply --dry-run=server -f win-good.yaml
```

**Expected:** accepted by the API if RBAC, PSS, and other policies allow. This does not prove scheduling, image pull, or runtime execution.

### Step 3 — Negative: Linux-Only Capability Field

Copy `win-good.yaml` to `win-bad-linux-fields.yaml`, rename the Pod to `win-bad-linux-fields`, and **only** add under the container `securityContext`:

```yaml
securityContext:
  windowsOptions:
    runAsUserName: ContainerUser
  capabilities:
    drop: ["ALL"]  # Linux-only, invalid for spec.os.name=windows
```

Run:

```bash
kubectl apply --dry-run=server -f win-bad-linux-fields.yaml
```

**Expected:** API validation rejects the Linux-specific field on a Windows Pod. This is a **field compatibility test**, not proof that Windows PSS blocked a capability.

### Step 4 — Negative: HostProcess Under Restricted

Save the full template from Section 11.1 as `win-bad-hostprocess.yaml` and run **strictly dry-run**:

```bash
kubectl apply --dry-run=server -f win-bad-hostprocess.yaml
```

**Expected:** HostProcess is rejected by PSS Restricted/Baseline. If the error is `cannot create pods`, YAML schema, or webhook failure, record **INCONCLUSIVE**, not a policy PASS.

**Never create a real HostProcess Pod.** Do not run `kubectl apply -f win-bad-hostprocess.yaml`.

### Step 5 — Record Evidence Distinguishing Three Outcomes

| Test | Expected | PASS when |
| --- | --- | --- |
| P-WIN-01 | ALLOW | `win-good` server dry-run succeeds |
| N-WIN-01 | DENY | API rejects `capabilities` inside Windows Pod |
| N-WIN-02 | DENY | PSA rejects HostProcess with exact expected reason |
| F-WIN-01 | INCONCLUSIVE | RBAC/network/schema error unrelated to rule or webhook timeout |
| F-WIN-02 | SKIP RUNTIME | No compatible Windows node, no live Pod created |

Do not count every HTTP 403 or nonzero exit code as a negative PASS. Evaluate the **policy/field error reason** and cluster context.

### Step 6 — Leave No Dangerous Objects Behind

Server-side dry-runs do not create the negative Pods. You may keep the namespace for the next lab or delete it **only if you created it and nobody else uses it**:

```bash
# Do not delete the namespace without checking ownership.
# kubectl delete namespace windows-security-lab
```


## 22. Lab D — Running a Non-Admin Windows Pod When a Windows Node Is Available (Optional)

**Execute only** if the lab cluster has a Ready Windows Server 2022 worker with the `10.0.20348` build label, `servercore:ltsc2022` pull is permitted, and the learner has permission to create Pods. Otherwise, record **SKIPPED: compatible Windows worker unavailable**; do not provision Windows nodes yourself or convert a Windows 2025 host to 2022.

### Step 1 — Verify Preconditions

```bash
kubectl get nodes -l kubernetes.io/os=windows -o wide
kubectl get nodes -l node.kubernetes.io/windows-build=10.0.20348 -o wide
kubectl auth can-i create pods -n windows-security-lab
```

If only Windows 2025 nodes exist, create a separate fixture with an operator-confirmed image/Windows build; do not assume `ltsc2022` works automatically under process isolation.

### Step 2 — Create Valid Pod After Positive Dry-Run PASSES

```bash
kubectl apply -f win-good.yaml

kubectl -n windows-security-lab get pod win-good -o wide

kubectl -n windows-security-lab wait \
  --for=condition=Ready pod/win-good --timeout=180s
```

**Expected:** Pod reaches Running/Ready after the image pulls and the PowerShell sleep process starts. Windows Server Core images are large, so startup may be slow and require memory/network capacity; the timeout is only a lab setting, not an SLO.

If not Ready, **do not** switch to HostProcess or `ContainerAdministrator` to force it to run. Inspect events, Pod status, and node image compatibility to find the real error.

### Step 3 — Verify Windows User and Logs

```bash
kubectl -n windows-security-lab logs win-good -c test --tail=10

kubectl -n windows-security-lab exec win-good -c test -- cmd.exe /S /C whoami

kubectl -n windows-security-lab get pod win-good \
  -o jsonpath='{.spec.os.name}{"\n"}{.spec.nodeName}{"\n"}{.spec.securityContext.windowsOptions.runAsUserName}{"\n"}'
```

**Expected:** logs contain `WINDOWS_LAB_OK`; `whoami` shows `ContainerUser`; Pod spec is Windows and the node belongs to the Windows 2022 pool.

If the test user lacks `pods/exec` permissions, mark `NOT_RUN: missing exec permission` rather than requesting `cluster-admin`. Do not run `env`, print secrets, or read host paths.

### Step 4 — Read-Only Node/Operator Evidence When Needed

Node/platform operators can correlate Windows HCS/containerd logs, Event Logs/ETW, patch/build metadata, and node network/secret storage controls via approved operational channels. Do not launch arbitrary HostProcess debug Pods.

### Step 5 — Cleanup

```bash
kubectl -n windows-security-lab delete pod win-good --ignore-not-found

# Only delete the namespace if you created it, confirmed no
# resources belong to others, and are authorized:
# kubectl delete namespace windows-security-lab
```

Do not delete non-lab resources or run `kubectl delete pods --all`. The two negative tests created no real Pods because they used dry-run.

## 23. Lab E — Mapping Linux Security Goals to Windows-Native Controls

A sound policy preserves **security objectives** even when mechanisms differ:

| Goal | Linux workload | Windows workload |
| --- | --- | --- |
| No root/admin | `runAsUser: 10001` + `runAsNonRoot` | `ContainerUser` + `runAsNonRoot` |
| Reduce process privileges | Drop `ALL`, `APE=false`, seccomp/LSM | NTFS ACLs, Windows token rights, no HostProcess for apps |
| Block host access | No `privileged`/`hostPath`/runtime socket | No HostProcess/host named pipes/administrative mounts |
| File/data protection | POSIX mode bits/ACLs, `ro` rootfs | Windows ACLs, `ro` data volumes, registry/rootfs behavior |
| Minimal API token | `automount` false, RBAC | `automount` false, RBAC |
| Secret storage | `tmpfs` volume on Linux node; etcd encryption | Windows node ACL/BitLocker + etcd encryption |
| Network | CNI/NetworkPolicy on Linux dataplane | CNI/HNS/VFP + Windows positive/negative connectivity |
| External identity | ServiceAccount/SPIFFE/OIDC/cloud IAM | gMSA/AD when needed, plus Kubernetes/cloud identities |
| Image provenance | Signed digest, SBOM/CVE | Same as Linux, plus Windows OS build/version compatibility |
| Runtime logs | Linux syscalls/audit/eBPF per stack | ETW/Event Logs/HCS/HNS/Windows EDR |

**Review exercise:** Given a Windows Pod with `runAsUser: 10001`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`, and `nodeSelector: kubernetes.io/os=linux`. Fix it to apply Windows `runAsNonRoot`/`ContainerUser`, Windows `nodeSelector` + exact build label, and verify the Windows image digest; never convert it to HostProcess.

## 24. When and Why to Use gMSA?

IIS/.NET Framework applications may require Kerberos with SQL Server/SMB, making gMSA useful. Yet not every Windows Pod needs gMSA:

- Apps calling only HTTPS/cloud services via workload identity do not necessarily need a domain identity.
- gMSA adds dependencies on AD/DNS/SPNs, node domain integration, CredentialSpec CRDs, and webhooks.
- Test the `use` permission on the exact Kubernetes ServiceAccount and exact `resourceName`.
- Credentials/keys must never be printed to stdout or written into Dockerfiles.
- Using `gmsaCredentialSpecName` does not grant Kubernetes API permissions; the API and AD are two separate trust domains.
- If gMSA auth fails, verify SPNs, DNS, account rights, and admission webhooks via the operator rather than requesting domain-admin as a workaround.

### 24.1. Positive/Negative gMSA Matrix (Operator-Only)

| Case | Input | Expected |
| --- | --- | --- |
| GMSA-P-01 | SA granted `use` on exact credential spec | ALLOW by gMSA authorization |
| GMSA-N-01 | Different SA lacking `use` | DENY cleanly by validating webhook |
| GMSA-N-02 | Referenced credspec does not exist | DENY/ERROR with proper reason |
| GMSA-B-01 | Webhook timeout | Per `failurePolicy`; must not count as security PASS |
| GMSA-B-02 | AD node/domain unprepared | Pod may fail auth at runtime, not an API RBAC proof |

Do not execute live if the cluster has not deployed valid gMSA; this is a test design for the platform team to run.

## 25. CI/CD: Verifying Both Positive and Negative Cases by OS

A security gate can be structured as:

```text
Source code
  ↓
Build Windows/Linux images by OS and architecture
  ↓
CVE scan + SBOM + provenance + signature/digest verification
  ↓
Render Kubernetes templates by spec.os.name
  ↓
Separate schema/policy unit tests for Windows and Linux
  ↓
Server dry-run: valid Windows allowed, Linux-only fields blocked,
                HostProcess blocked by PSS
  ↓
NodeSelector / Windows image-build compatibility test
  ↓
Windows lab runtime: ContainerUser, logs, network, storage
  ↓
Production promotion + Windows node/runtime monitoring
```

### 25.1. Minimum Regression Matrix

| ID | Fixture | Expected |
| --- | --- | --- |
| OS-P-WIN-01 | Windows Pod + `ContainerUser`, right selector/build | ALLOW at API |
| OS-N-WIN-01 | Windows Pod + Linux `capabilities` | DENY field compatibility |
| OS-N-WIN-02 | Windows Pod + Linux `allowPrivilegeEscalation` | DENY field compatibility |
| PSS-N-WIN-01 | HostProcess in Restricted namespace | DENY by PSA |
| POLICY-N-WIN-01 | `ContainerAdministrator` in app namespace | DENY **if** enterprise policy adds this rule |
| SCHED-N-WIN-01 | Windows OS yet `nodeSelector` forces Linux | Unschedulable; API may accept manifest |
| BUILD-N-WIN-01 | Incompatible host-build image | Runtime/scheduling test FAIL |
| CNI-P-WIN-01 | DNS/Service and allowed TCP egress | PASS connectivity |
| CNI-N-WIN-01 | Denied egress per Windows policy | DENY at dataplane |
| PSS-P-LINUX-01 | Linux non-root, `APE=false`, drop `ALL`, seccomp | ALLOW |
| PSS-N-LINUX-01 | Linux privileged in Restricted | DENY by PSA |

**Test oracle:** a nonzero exit code does not prove the right policy blocked it. RBAC, policy engine, YAML schema, quota, scheduling, image pull, or Windows build mismatch errors must be classified separately.

### 25.2. Never Let a Gate Turn Green When All Windows Tests Are SKIPPED

If production runs Windows workloads, the pipeline cannot run only Linux fixtures and conclude the entire DevSecOps baseline PASSED. Define clear rules:

- Static/unit Windows tests always run whenever Windows manifests exist.
- Server dry-runs execute in a test cluster with equivalent admission.
- Windows runtime tests run on matching nodes/builds per cadence/risk.
- If no Windows nodes exist: record `SKIPPED` with reason; never treat runtime testing as passed.
- Policy changes must be canaried against Windows nodes before production rollout.

## 26. Image Supply Chain for Windows Workloads

### 26.1. Trusted Workflow

1. Select an official/trusted Windows base image matching runtime API requirements.
2. Build on a Windows-compatible builder; record source commit, builder identity, and inputs.
3. Scan Windows OS packages/binaries/CVEs using compatible feeds.
4. Generate SBOMs, sign artifacts, and check provenance/digest at admission.
5. Pin base image/workload digests; do not rely solely on mutable `ltsc2022` tags.
6. Verify the Windows Server host OS build support matrix for the Kubernetes/CRI version.
7. Check Dockerfile `USER ContainerUser` and application `runAsUserName`/ACLs.
8. Never bake secrets/AD credentials into image layers/`ENV`.
9. Verify image pull and startup on real Windows nodes in canary.
10. Rebuild/redeploy after Windows image patches; patch node OS independently.

### 26.2. Common Mistakes

- Assuming a Windows image valid in Docker Hyper-V mode will certainly run under process isolation in Kubernetes.
- Assuming a valid image signature means zero CVEs.
- Assuming an available SBOM means the host kernel is patched.
- Checking only the primary container while ignoring init/sidecar images.
- Copying Linux Dockerfile shell commands into Server Core/Nano Server.
- Using `ContainerAdministrator` as default for "easy deployment."
- Ignoring image size, network bandwidth, disk pressure, and node upgrades in SLOs.

## 27. Windows Node Operations, Monitoring, and Incident Indicators

### 27.1. Node Baseline

- Windows Server 2022/2025 per cluster support matrix.
- Windows Update for host, HCS/HNS/containerd/kubelet/CNI/CSI, and patch compliance.
- Windows Firewall, restricted RDP/WinRM/admin access, node authentication.
- BitLocker/disk encryption, Windows ACLs, and backup access controls.
- `nodeSelector`/`windows-build` labels, taints, and image/version gates.
- RBAC/admission prohibiting HostProcess in application namespaces.
- Windows-specific DaemonSets/security agents with reviewed supply chains.
- Proper node logs/ETW/EDR access and retention, logging no credentials.
- Quotas/capacity for Windows image layers, CPU/memory, and job object behavior.
- Canary node rollout/rollback and image digest pinning.

### 27.2. Indicators Warranting Alerts

- New HostProcess Pod/DaemonSet outside allowlist.
- `ContainerAdministrator` appearing in unapproved app workloads.
- Windows namespace `enforce=restricted` lowered or policy modified.
- Image OS build mismatches, repeated HCS/CRI sandbox errors.
- Secret projection paths with improper ACL/BitLocker state.
- Unusual gMSA/AD logons and Kerberos failures/abuse.
- Windows CNI egress exceeding policy or unenforced NetworkPolicy.
- Registry/image digest drift, patch gaps, or untrusted signed artifact identities.
- Windows node RDP/WinRM attempts, EDR alerts, and disabled security logging.
- Log exporter bulk-accessing Pod/host logs or exporting tokens/PII.

Do not deploy an uncontrolled privileged HostProcess sensor solely "to have monitoring"; the sensor itself can enlarge the node attack surface.

## 28. Troubleshooting by Layer

| Symptom | Likely cause | Check |
| --- | --- | --- |
| Windows Pod rejected by API | Linux-only fields, RBAC/PSA, or YAML syntax | Server response field/policy ID |
| HostProcess Forbidden | PSS Baseline/Restricted blocking as intended | Classify deny before requesting exception |
| Pod Pending | No Windows node, selector/taints/capacity | Node OS/build labels and Pod events |
| Container create/start fails | HCS/containerd or Windows host/image build mismatch | Events, operator-only node logs |
| Server Core runs on Docker but not K8s | Docker Hyper-V differs from Kubernetes process isolation | Compare host/build/isolation mode |
| Nano Server lacks PowerShell | Tool not included by default | Use `cmd.exe` or appropriate Server Core image |
| `/bin/sh` fails to run | Windows image lacks Linux shell | Windows command/entrypoint |
| Access denied in app | `ContainerUser`/ACL/volume SID mismatch | `whoami`, `icacls` on exact path |
| `readOnlyRootFilesystem` rejected | Field unsupported on Windows | Use data volume permissions/encryption |
| ServiceIP/NodePort behaves unexpectedly | Windows HNS/CNI limitations | Test TCP, plugin version/docs |
| NetworkPolicy fails to block egress | Windows dataplane does not enforce required rule | Negative connectivity + CNI observability |
| Windows Secret plaintext on node | Windows volume implementation | ACL/BitLocker, audit/backup policies |
| gMSA Kerberos failure | AD rights/SPN/DNS/credspec webhook | Identity/platform operator evidence |
| Runtime metrics differ from Linux | Different job object/kubelet implementation | Windows-native metrics |
| Linux DaemonSet fails to run on Windows | Image/platform mismatch | Windows-native image/host agent |
| App logs leak tokens | Debug logging/collector | Redaction, revoke credentials, and clean up copies |

## 29. Workflow for Migrating Workloads from Linux or Windows VMs

### 29.1. Decide Whether Windows Containers Are Truly Needed

- Apps relying on .NET Framework/COM/specific Windows APIs may require Windows images.
- Modern cross-platform .NET apps can run on Linux; compare operational cost/security.
- Do not "Windows-ize" Linux workloads simply because the team uses Windows laptops.
- For multi-tenant untrusted code, evaluate kernel isolation/cluster segregation before choosing Windows process containers.

### 29.2. Migration Checklist

1. Inventory app dependencies, OS APIs, registry/services, identity, file paths, network/storage.
2. Select compatible Windows Server Core/Nano Server base and host build.
3. Build the Windows image with a non-admin runtime identity; test ACLs.
4. Scan, generate SBOM/provenance/signatures, and pin digests.
5. Render Pod `spec.os.name=windows`, Windows/build `nodeSelector`, `runAsNonRoot`, `ContainerUser`.
6. Remove all Linux-only `securityContext` fields from Windows Pods.
7. Audit HostProcess needs; avoid exceptions if a non-host-privileged solution exists.
8. Verify Secret projection/BitLocker/ACLs/gMSA if applicable.
9. Canary CNI/DNS/NetworkPolicy/CSI/PVC/backups.
10. Verify logs/metrics/EDR, graceful termination, and SLOs.
11. Roll out per node pool/build with capacity and rollback ready.
12. Define response when image rebuilds/host patches are needed or host compromise is suspected.

## 30. Incident Response: Compromised Windows Pod or Node

1. **Contain** Pod/namespace/node build/OS, image digest, ServiceAccount, gMSA, and HostProcess status.
2. **Collect evidence:** API/audit metadata, final PodSpec, Windows Event Logs/ETW, HCS/containerd events, network flows, image hashes.
3. **Classify boundary:** app process in `ContainerUser`, `ContainerAdministrator` abuse, HostProcess compromise, HCS/kernel exploit, or data exfiltration.
4. **Limit spread** via network egress controls/cordon/node isolation per runbook, preserving evidence before deletion.
5. **Inspect Secret projection/storage:** Windows node ACLs/BitLocker, disk snapshots, backups/central logs, and credential access.
6. **Revoke credentials** at the Kubernetes issuer, AD/Kerberos/gMSA/cloud provider/DB; deleting the Pod is insufficient.
7. **Assess node blast radius** if HostProcess/host admin/runtime was affected; node reprovisioning may be required.
8. **Patch/rebuild** Windows host/HCS/kubelet/CRI and Windows base image; sign/pin new digest.
9. **Re-verify** PSS/HostProcess deny, Windows Pod `ContainerUser`, node build match, CNI/Secret controls, and runtime telemetry.
10. **Postmortem:** timeline, root cause, ownership, regression tests, and updated runbooks.

Do not disable Windows EDR/Event Logs or arbitrarily delete host directories during forensic preservation.

## 31. Production Checklist for Windows Containers

### OS, Image, Deployment

- [ ] Concrete justification for Windows exists; Windows API/.NET Framework dependencies identified.
- [ ] Windows Docker Hyper-V isolation distinguished from Kubernetes Windows process-isolation support.
- [ ] Compatible Windows Server host/image family/build selected per support matrix.
- [ ] Image digests pinned, signed, and SBOM/CVE scan and provenance evaluated.
- [ ] `spec.os.name: windows` and `nodeSelector` `kubernetes.io/os=windows`.
- [ ] Windows build label constrained when the cluster runs multiple Windows versions.
- [ ] No mixing of Linux/Windows containers in the same Pod.
- [ ] CI has positive/negative fixtures for both Windows and Linux.

### Runtime Identity and Host Protection

- [ ] App runs as `ContainerUser` and `runAsNonRoot: true`; does not rely on Server Core default user.
- [ ] No Linux-only capabilities/APE/seccomp/`fsGroup`/RO rootfs in Windows Pods.
- [ ] NTFS ACLs restrict strictly data directories; never grant `Everyone` Full Control.
- [ ] HostProcess denied in app namespaces; operator exceptions have owners, scope, and approval.
- [ ] No mounting host named pipes/admin shares/runtime controls into apps.
- [ ] Windows hosts patched with security telemetry and restricted RDP/WinRM/admin access.

### Network, Secrets, AD, Storage

- [ ] Windows Secret projections protected by file ACLs/BitLocker and appropriate etcd encryption.
- [ ] ServiceAccount token automount disabled unless needed.
- [ ] gMSA credspec permissions/webhooks opened only to exact ServiceAccounts.
- [ ] Windows CNI/HNS NetworkPolicy verified with allowed/denied traffic.
- [ ] Volumes/CSI/PVC/NTFS/SMB permissions, durability, and backup/restore tested.
- [ ] Logs/ETW/Event Logs free of credentials; retention and log exports have access controls.
- [ ] Never treat Pod Ready as proof all policies are enforced.

### Release/Incident Readiness

- [ ] Positive `win-good` dry-run PASSES; negative Linux-field and HostProcess tests deny for the right reason.
- [ ] When Windows nodes exist, live Pod `whoami`, node build, and image runtime verified.
- [ ] PASS/FAIL/INCONCLUSIVE/SKIPPED results documented with cluster/version evidence.
- [ ] Patch cadence exists for Windows host + image, plus rollback/canary.
- [ ] Runbook exists for rotating/revoking gMSA, API/cloud credentials, handling node compromise, and Secret copies.

## 32. Self-Check Questions

1. Does a Windows process-isolated container have its own kernel or use the host kernel?
2. Do Kubernetes Windows Pods support Hyper-V isolation like Docker Windows?
3. Why does Docker Desktop running a Linux image on Windows not mean Linux processes run directly on the Windows kernel?
4. Does `spec.os.name: windows` drive Kubernetes scheduling?
5. Why are both the Windows `nodeSelector` and the Windows build label needed?
6. Can a Linux sidecar and a Windows app be mixed in the same Pod?
7. How do `ContainerUser` and `ContainerAdministrator` differ?
8. Is Linux `capabilities.drop: ["ALL"]` valid in a Windows Pod with `os.name: windows`?
9. Does Windows have Linux-like `no_new_privs`/seccomp/SELinux as in Linux containers?
10. Can `readOnlyRootFilesystem: true` be set for a Windows Pod?
11. Is `runAsNonRoot: true` supported on Windows, and what does it do?
12. What is HostProcess used for, and how do PSS Baseline/Restricted treat it?
13. Why do Windows Secret volumes require ACLs/BitLocker alongside etcd encryption?
14. How do Kubernetes ServiceAccounts and gMSA serve different identity types?
15. Does an API `NetworkPolicy` object guarantee Windows CNI is blocking egress?
16. Why does a failed Windows `ping` not necessarily mean TCP/HTTPS fails?
17. Are host patching and image patching two independent lifecycles?
18. Why should `servercore:ltsc2022` not be run blindly on a Windows 2025-only pool?
19. When a Windows Pod is Pending, which layers should be checked?
20. Does deleting a Pod automatically revoke leaked AD/gMSA/DB credentials?

**Answer hints:** (1) host kernel; (2) no, per current Kubernetes; (3) Linux VM/WSL2; (4) no; (5) proper OS/build compatibility; (6) no; (7) restricted user vs. admin privileges inside the container; (8) no; (9) no; (10) no; (11) yes, helps block `ContainerAdministrator`; (12) special node/system agents, forbidden by Baseline/Restricted; (13) data may sit plaintext on Windows node disk; (14) Kubernetes API identity vs. AD/domain identity; (15) no, must test dataplane; (16) ICMP/NAT can differ; (17) yes; (18) process-isolation version requirements; (19) selector, taint, build, capacity, image/HCS/CRI; (20) no, must revoke at the issuer/provider.

## 33. Official References

Verify against your actual **Kubernetes version, Windows host build, CRI/CNI implementation, and image tag/digest** before release:

- [Kubernetes — Windows containers in Kubernetes](https://kubernetes.io/docs/concepts/windows/intro/) — process isolation support, API field compatibility, and OS limitations.
- [Kubernetes — Guide for Windows containers](https://kubernetes.io/docs/concepts/windows/user-guide/) — `spec.os.name`, `nodeSelector`, Windows build labels.
- [Kubernetes — Security for Windows nodes](https://kubernetes.io/docs/concepts/security/windows-security/) — Secret volume data, BitLocker/ACLs, `ContainerUser`, and HostProcess.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — OS-specific Linux-only rules, Restricted/Baseline, HostProcess.
- [Kubernetes — Create a Windows HostProcess Pod](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/) — Windows host-privileged agent requirements.
- [Kubernetes — Configure GMSA for Windows Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-gmsa/) — credspec, webhooks, RBAC `use`, and AD.
- [Kubernetes — Windows Storage](https://kubernetes.io/docs/concepts/storage/windows-storage/) — NTFS, mounts, and rootfs limitations.
- [Kubernetes — Networking on Windows](https://kubernetes.io/docs/concepts/services-networking/windows-networking/) — HNS/CNI/Service/NetworkPolicy differences.
- [Kubernetes — Resource Management for Windows nodes](https://kubernetes.io/docs/concepts/configuration/windows-resource-management/) — job objects and Kubernetes resources.
- [Microsoft — Windows container isolation modes](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container) — Docker process vs. Hyper-V.
- [Microsoft — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) — host/image OS matrix.
- [Microsoft — Secure Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-security) — `ContainerUser`/`Administrator` best practices.
- [Microsoft — Windows container host requirements](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/system-requirements) — Windows Server/desktop host and Hyper-V prerequisites.

The Windows Server 2022 example with build label `10.0.20348` is an **illustrative lab**, not a universal value for every cluster. The labs are provided as guided exercises; no operations are automatically executed on the learner's nodes/daemons.

## 34. Key Takeaways

**A Windows container is not a Linux container with just a swapped image.** Windows process isolation shares the Windows host kernel and uses Windows users/SIDs, access tokens/ACLs, HCS/HNS, and job objects. Docker Windows offers Hyper-V isolation, yet **Kubernetes Windows Pods do not currently support Hyper-V isolation**. Declare `spec.os.name: windows` **and** select the matching Windows node/build; replace Linux UID/GID/capabilities/seccomp/RO rootfs with `ContainerUser`, ACLs/BitLocker, admission denial of HostProcess, gMSA/Secrets controls, and Windows-native monitoring. Protect the entire host + image + runtime + identity + network/storage chain, and use positive/negative tests instead of declaring a Pod safe merely because the API accepted the manifest.
