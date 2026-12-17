# Verifying Syscalls, Devices, and Observability in a Sandbox

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Advanced Isolation  
> **Focus:** Verifying **syscall boundaries**, **device access permissions**, and **actual observability coverage** for workloads running under standard container runtimes or sandbox runtimes (e.g., gVisor/Kata), from Pod configuration down to live host/guest behavior and evidence.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners will be able to:

1. Distinguish **Linux host namespace/cgroup/seccomp/LSM** isolation boundaries from **user-space kernels** and **VM-backed sandboxes**.
2. Trace the lifecycle of a system call (*syscall*) such as `openat`, `read`, `write`, `getpid`, `uname`, and `futex` from the application process through the runtime and sandbox boundary.
3. Explain accurately the meaning and limitations of `seccompProfile: RuntimeDefault`, `Seccomp: 2` in `/proc/self/status`, `EPERM`/`ENOSYS` errors, and tools such as `strace`, eBPF, and `auditd`.
4. Distinguish **devices visible in `/dev`**, **devices that can be opened**, **devices genuinely forwarded/passed through**, and **devices a workload can control with dangerous privileges**.
5. Evaluate risks of `/dev/kvm`, `/dev/fuse`, GPU/device plugins/CDI, network devices, `hostPath`, and container runtime sockets without attempting harmful interactions on real nodes.
6. Verify whether a Pod genuinely uses the intended sandbox runtime via an evidence chain (**RuntimeClass → handler on node → Pod runtime → isolation/observability outcome**), rather than concluding from YAML alone.
7. Design safe tests: **benign** syscalls, read-only mount/device listings, dry-run admission checks, and comparing observations from inside the Pod and outside on the node.
8. Assess host eBPF/EDR *blind spots*, guest-level telemetry, and logs when workloads run inside sandboxes; design monitoring pipelines without claiming untested coverage.
9. Build PASS/FAIL criteria, evidence matrices, rollout checklists, and incident response procedures for workloads needing advanced isolation.

**Scenario:** A team moves an untrusted document-processing service to a sandbox `RuntimeClass`. They see the Pod is `Running`, `uname -a` executes inside, a host eBPF agent records no application process name, and `/dev/null` still appears. Three hasty conclusions emerge: "the sandbox does nothing because syscalls still run," "the host agent sees nothing so the process is safe," and "seeing `/dev` means host devices can be controlled." All three lack sufficient evidence.

In Kubernetes, syscalls may be **handled/emulated by a user-space runtime**, handled by a **VM's guest kernel**, or executed on the **host kernel under filters**. Devices may be virtual nodes, permission-restricted device files, or devices injected via integrations. Host sensors may see a VMM or runtime proxy rather than every individual app syscall. You must **measure from the right vantage point, with control tests, and draw conclusions strictly within evidence bounds**.

This lesson belongs to the *Advanced Isolation* chapter of `DEVSECOPS_CONTAINER_SECURITY`, tying together image trust, Pod hardening, seccomp, Linux privileges, RuntimeClass, device isolation, node security, telemetry, and incident response.

## 2. Threat Model: Who Are We Preventing from Accessing Which Layer?

### 2.1. Three Assets to Protect

| Asset | Examples | What must be reduced |
|---|---|---|
| **Host kernel and devices** | kernel interfaces, block/network devices, runtime daemon, host filesystem | Dangerous syscalls/IOCTLs, device escapes, runtime socket misuse |
| **Peer workloads and multi-tenant data** | Other teams' Pods, volumes, IAM tokens, node credentials | Cross-Pod tampering, lateral movement, credential theft |
| **Correctness and observability** | logs, syscall telemetry, alerts, forensic evidence | Blind spots, misattributed process names, audit gaps, evidence loss |

### 2.2. Actors and Initial Assumptions

- **Buggy application or untrusted input:** can control requests or processed files, potentially leading to code execution inside the container.
- **Hijacked container process:** can invoke syscalls, open currently granted files/devices, and exercise IAM/network access within process scope.
- **Buggy container runtime or sandbox:** a flaw in this layer can affect host/node/guest; isolation reduces attack surface rather than guaranteeing zero CVEs.
- **Users authorized to alter Pods/RuntimeClasses/nodes:** if holding cluster-admin or host-root, they can bypass or alter many enforcement layers; separate RBAC and auditing are needed.
- **Monitoring sensors/agents:** see only what hooks, namespaces, and guest integrations expose; absence of logs does not prove absence of syscalls.

**Testing limits:** this lab performs no container escapes, invokes no dangerous IOCTLs, accesses no raw block devices, opens no runtime sockets, tests no kernel exploits, and runs no privileged Pods. Every test is verifiable via read-only commands or harmless workloads in a dedicated lab environment.

## 3. Three Isolation Boundaries to Distinguish

### 3.1. Standard Container Runtime (Linux Host Kernel)

```mermaid
flowchart TD
  A["Application inside container"] --> B["glibc / musl / Go runtime"]
  B --> C["Linux syscall into host kernel"]
  C --> D["seccomp filter / LSM / namespaces / cgroups"]
  D --> E["Host kernel + devices / filesystems"]
  E --> F["Host audit/eBPF if hooks attach properly"]
```

Common example: an OCI runtime such as `runc` or `crun` (via `containerd`/`CRI-O`) creates Linux containers sharing **the same host kernel**. Namespaces, capabilities, seccomp, LSMs, and cgroups constrain access. This does not make `runc` a separate *guest kernel*.

### 3.2. User-Space Kernel / Syscall Interception Sandbox

```mermaid
flowchart TD
  APP["Application in sandbox"] --> INT["Syscall interception mechanism"]
  INT --> SENTRY["User-space kernel / Sentry handles syscall"]
  SENTRY --> GOFER["Runtime helper / filesystem-network integration"]
  GOFER --> HOST["Host kernel with restricted privileges"]
  HOST --> HOBS["Host eBPF observes runtime/helper syscalls"]
  SENTRY --> SOBS["Sandbox-native tracing if runtime supports"]
```

**gVisor** is a representative example: many application Linux syscalls are executed in user space by **Sentry**, via syscall interception mechanisms depending on platform/version and host support; some operations rely on helpers interacting with the host. Thus, a syscall "succeeding" for the app **does not mean that same syscall hit the host kernel directly from the app process**. It may have been handled/emulated in the sandbox layer, or translated into different host operations.

**Do not generalize that every gVisor version uses one exact mechanism:** interception methods, networking/filesystem backends, and tracing capabilities vary by platform, config, and runtime version.

### 3.3. VM-Backed Sandbox (Guest Kernel)

```mermaid
flowchart TD
  APP["Application / process inside guest"] --> GK["Guest kernel handles syscall"]
  GK --> VDEV["Virtio / virtual devices"]
  VDEV --> VMM["VMM / hypervisor boundary"]
  VMM --> HK["Host kernel + device backend"]
  GK --> GOBS["Guest telemetry (if deployed)"]
  HK --> HOBS["Host telemetry sees VMM / backends"]
```

**Kata Containers** exemplifies runtime architectures using **lightweight virtual machines** to isolate Pods/workloads from the host kernel. Application syscalls generally go to the **guest kernel** first; the host observes VMM, backend, and passthrough activity rather than automatically seeing every guest syscall under the app's process name.

Some sandboxes/VMs integrate devices, networking, and filesystems via dedicated paths (virtio, passthrough, vhost, CSI, shared filesystems, etc.) depending on runtime/hypervisor. **VM-backed does not mean zero host resource access**: provisioned integrations remain part of the attack surface.

### 3.4. Quick Classification Table

| Attribute | Host-kernel container | User-space kernel sandbox | VM-backed sandbox |
|---|---|---|---|
| Kernel handling app syscalls | Host kernel (filtered/restricted) | Many syscalls in user-space kernel; host handles supporting ops | Guest kernel; host handles VMM/device backends |
| Host `strace` on app process | Possible with sufficient privileges/namespaces/LSM | Not inherently equivalent to logical app syscalls | Host `strace` on VMM does not replace guest syscall tracing |
| Host eBPF | Can observe host syscall events | Often sees runtime/helper rather than app syscalls | Usually sees VMM/host, cannot automatically decode guest syscalls |
| Guest/sandbox tracing | Host runtime tools | Runtime-native tracing when supported | Guest agent/tracing when supported |
| `/proc` in workload | Namespaced procfs | Often virtualized/emulated per runtime | Guest procfs |
| `/dev` devices | Runtime-provided/restricted device nodes | Device nodes may be emulated/filtered | Guest virtual devices; passthrough per config |
| Cost/compatibility | Usually low overhead / host syscall support | Depends on syscall coverage and implementation | Memory/boot/virtualization cost; guest-dependent compatibility |
| Kernels/engines needing updates | Host kernel/CRI/OCI runtime | Host kernel + sandbox runtime/helpers | Guest kernel + VMM/hypervisor + host/kernel |

**Warning:** this is a model comparison, not an absolute performance or security guarantee. For example, a host-side detector may have specialized sandbox integration; a host-kernel container may still block tracing via seccomp/LSM/RBAC. **Record actual versions and configs** rather than inferring from RuntimeClass names.

## 4. What Is a Syscall, and Why Do Syscall Tests Require Controls?

### 4.1. From Library API to Kernel Operation

An app may call `os.getpid()`, `uname()`, or `open()` through a language/runtime, yet libraries may:

- Invoke a syscall directly (such as `getpid` in many environments).
- Use user-space mechanisms like **vDSO** for certain time operations.
- Cache results or call alternative instructions/functions.
- Be handled by a sandbox runtime before reaching the host kernel.
- Trigger multiple underlying syscalls for one high-level API call.

Therefore, "an instruction didn't appear in `strace`" may reflect library optimization, tracer filtering, runtime architecture, or lack of observation rights — **not automatically that the sandbox blocked it**.

### 4.2. Benign Syscalls Suitable for Learning

| Test action | Related syscall (may vary by libc/kernel) | Purpose |
|---|---|---|
| Get process PID | `getpid` | Distinguish PID namespace and verify syscall returns a value |
| Read kernel name | `uname` | Inspect kernel value presented to the process |
| Read harmless file | `openat/read/close` | Verify access to granted filesystem paths |
| Write to stdout | `write` | Verify basic logging |
| Read time | `clock_gettime` or vDSO | Understand why not every API triggers a host syscall |
| Wait on thread | `futex` | Explore runtime threading; avoid misreading missing events |
| Generate random bytes | `getrandom` or library | Observe runtime-supported randomness APIs |

**Do not use** `mount`, `setns`, `bpf`, raw sockets, device IOCTLs, kernel module loading, or privileged namespace operations as production tests just to "see if the sandbox blocks them." Those operations touch permissions and host attack surfaces, requiring dedicated labs and approval for deep evaluation.

### 4.3. Return Values Do Not Always Pinpoint the Cause

| Outcome | May indicate | Insufficient to prove |
|---|---|---|
| Success | API/syscall permitted in current abstraction | That it hit the host kernel via the expected path |
| `EPERM` | Missing capability, seccomp errno, LSM, runtime policy | Definitely blocked by seccomp |
| `EACCES` | DAC/ACL, LSM, path permissions | Definitely unsupported by sandbox runtime |
| `ENOSYS` | Unimplemented/unsupported or policy returning ENOSYS | Host kernel is definitely too old |
| `EINVAL` | Unsupported or invalid arguments/options | Security vulnerability exists |
| Timeout/hang | Scheduler, IO, networking, interception overhead | Sandbox was definitely escaped |

A syscall **successfully emulated** by a user-space kernel sandbox still aligns with sandbox isolation. A syscall returning `EPERM` can be blocked at **multiple layers**; policy/runtime log evidence is needed for attribution.

## 5. Seccomp, LSM, and Verifying Enforcement

### 5.1. Seccomp in Kubernetes

```yaml
securityContext:
  runAsNonRoot: true
  seccompProfile:
    type: RuntimeDefault
```

This is a valid **Pod-level `securityContext` fragment** for `runAsNonRoot` and `seccompProfile`. Containers can declare separate seccomp settings per API rules. In production, consider combining:

```yaml
# Snippet inside container.securityContext:
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
```

**Precision regarding limits:**

- `RuntimeDefault` requests the default profile supplied by the container runtime; **there is no single fixed syscall list across all runtimes/versions**.
- `Localhost` profiles reference node-local profiles distributed by Platform, not a ConfigMap automatically active merely by being mounted.
- `Unconfined` disables seccomp enforcement at that layer and is usually inappropriate for untrusted workloads; never use it to fix compatibility errors without a risk review.
- `seccomp` trims the syscall surface; it does not govern **NetworkPolicy**, RBAC, PVC encryption, or all devices.
- In sandboxed runtimes, seccomp at the guest/user-space kernel layer vs. host/runtime filters may differ; check implementation docs and separate evidence.

### 5.2. Reading `/proc/self/status` Accurately

In supporting Linux environments:

```bash
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid|CapEff|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status
```

Typical values mean:

- `Seccomp: 0` — current process has no seccomp filter from the perspective of the **presented** kernel/procfs.
- `Seccomp: 2` — process is in filter mode; **does not reveal which rules the profile contains**.
- `Seccomp_filters` — number of filters per presented procfs/kernel, if supported.
- `NoNewPrivs: 1` — the no-new-privileges flag is active for that process.
- `CapEff` — effective Linux capabilities bitmap, decoded against kernel/capability sets.
- `NSpid` — helps understand PID namespaces; does not by itself prove VM/guest isolation.

**Crucial point:** gVisor/sandbox runtimes may **present a virtualized procfs**; VM-backed runtimes present the **guest kernel's** procfs. Therefore, reading `Seccomp: 2` *inside* does not necessarily reflect the **host kernel seccomp filter on the sandbox runtime process**. Distinguish the **observation vantage point** and correlate against runtime logs/configs or node evidence supplied by Platform.

### 5.3. Seccomp Does Not Replace LSMs and Linux Capabilities

| Mechanism | Barrier type | What must be verified |
|---|---|---|
| Seccomp | Filters/routes syscalls per profile | Syscalls/actions, kernel support, runtime config |
| AppArmor/SELinux | Mandatory Access Control on processes/files/networks per profile | Host policy/profile state, namespaces, audit denials |
| Linux capabilities | Fine-grained privileged permissions | `CapEff`/`CapBnd` and container `securityContext` |
| `allowPrivilegeEscalation: false` | Blocks privilege gain via no-new-privileges per runtime semantics | `NoNewPrivs`, app compatibility |
| Namespaces | Partition PID/mount/net/user/IPC/UTS views | Which namespaces actually exist, `host*` exceptions |
| Cgroups | Limit/account for CPU/memory/IO and certain devices per mechanism | Effective constraints, node pressure, runtime support |
| User-space kernel/VM sandbox | Adds syscall/kernel boundary layer | Actual handler, guest/user-space kernel implementation |

**A Pod declaring `runAsNonRoot` does not prove it cannot open a granted device**, and a seccomp-filtered syscall does not guarantee a host path cannot be read via another volume mount.

## 6. RuntimeClass: Requests a Sandbox, Not Proof of Sandbox Execution

### 6.1. RuntimeClass Links Pods to Runtime Handlers

Kubernetes allows setting:

```yaml
spec:
  runtimeClassName: sandbox-lab
```

The name `sandbox-lab` **is illustrative only**, not a standard handler. The cluster admin must create that `RuntimeClass` object and configure the **matching CRI handler on nodes** (e.g., managed by gVisor/Kata installation). RuntimeClass can specify `handler`, `scheduling`, and `overhead`; workloads must be compatible with node/Kubernetes/runtime.

### 6.2. Read-Only Checks

```bash
# Requires RBAC permissions to read RuntimeClasses/nodes. Do not modify cluster.
kubectl get runtimeclass
kubectl get runtimeclass sandbox-lab -o yaml
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion'
```

**Do not infer from `nodeInfo.containerRuntimeVersion` that a Pod used a gVisor/Kata handler.** That field typically reports the overarching CRI service like `containerd`/`CRI-O`, not per-Pod sandbox handlers.

### 6.3. Four Layers of Execution Evidence

1. **API intent:** PodSpec sets `runtimeClassName: sandbox-lab`.
2. **Kubernetes object:** RuntimeClass object exists with a `handler` matching platform policy/mapping.
3. **Node runtime reality:** target kubelet/CRI node has the handler deployed; inspect runtime/process/VM/Sentry via Platform-authorized tools.
4. **Behavioral tests:** Pod runs; benign syscalls, `/dev`, mounts, networking, logs, metrics, and resource limits behave per the threat model.

Steps 1+2 alone do not prove the handler executed: the Pod can stall in Pending/FailedCreate if the node lacks the handler, CSI/CNI lacks compatibility, or the runtime rejects the image.

### 6.4. Operational Characteristics Differ from Default Containers

- **Sandbox overhead** can increase CPU/memory/boot-latency needs; Platform should configure RuntimeClass overhead where supported and benchmark real workloads.
- **Scheduling/taints/affinity:** not every node necessarily has the handler; direct Pods to the right node pool.
- **Guest/kernel differences:** `uname` may report the guest kernel or an abstraction; never rely solely on kernel strings as evidence.
- **Storage/network integration:** CSI, CNI, specialized syscalls, eBPF, or privileged devices may behave differently from `runc`; build a compatibility matrix.
- **Observability:** host sensors may lack guest visibility or see different processes, requiring runtime-native/guest telemetry.

## 7. Devices in `/dev`: Visibility Does Not Mean Controllability

### 7.1. Three Separate Questions

1. **Name visible?** Do paths like `/dev/null`, `/dev/urandom`, `/dev/kvm` exist?
2. **Permission to open?** Do UID/GID, DAC/ACL, LSM, device cgroups, and runtime policies allow the process to open that node?
3. **Meaningful host device access?** Is that node a **virtual/emulated device**, a passthrough device, or a genuinely privileged endpoint? Are IOCTLs/APIs exposed that permit dangerous actions?

An `ls -l /dev` command answers primarily **#1 and partial mode metadata**, proving neither #2 nor #3. Never run `open/ioctl` on raw devices in production just to verify "access."

### 7.2. Classification of Commonly Seen Devices

| Path/category | Role | Safe way to inspect |
|---|---|---|
| `/dev/null` | Standard sink, usually provided by virtual/container runtime | Inspect metadata, test harmless writes if needed |
| `/dev/zero` | Zero-byte source, may be virtualized | Check path only; do not read infinitely to cause DoS |
| `/dev/urandom` | Random bytes per runtime/kernel | Do not read/write large blocks; do not infer host entropy from path |
| `/dev/shm` | Shared memory (usually tmpfs) | Inspect mounts and quotas/permissions; do not mistake for raw hardware |
| `/dev/tty` | Terminal device when TTY attached | May be absent/unopenable in non-interactive Pods |
| `/dev/kvm` | Host/guest KVM virtualization interface depending on setup | **Do not open/IOCTL**; inspect PodSpec/device mounts with Platform |
| `/dev/fuse` | FUSE filesystem endpoint | Check path/config only; FUSE mounts need separate review |
| GPU/accelerator devices | May arrive via device plugins/CDI/vendor runtimes | Review device requests/allocations and driver policies |
| `/dev/net/tun` | TUN/TAP networking interface | Never configure networks/`NET_ADMIN` in production to test |
| Block devices like `/dev/sd*` | Host node disk data | **Never read/write raw devices in lab exercises** |

Especially avoid bind-mounting the entire host `/dev` directory into a container, even with a read-only RootFS. **Passing through a device** can widen kernel/driver/VMM attack surfaces despite seccomp.

### 7.3. Device Cgroups, LSM, Privileged, and Sandboxes

- Linux mediates device access via **cgroups** alongside file permissions/LSM/capabilities; specifics vary across cgroup v1/v2 and runtimes.
- `privileged: true` normally opens extensive device/capability/mount privileges and is **never an appropriate mode for exploring `/dev`**.
- Sandbox runtimes can create virtual device nodes for compatibility; **never conclude physical host hardware is passed through** merely from seeing major/minor numbers.
- Hardware passthrough/virtualized device access can bypass portions of user-space kernel/VM abstractions. Examine drivers, IOMMU/VFIO/mediated devices, and specific platforms whenever GPU/network accelerators are attached.
- Admission blocks unnecessary privileged/`hostPath`, yet **device plugin/CDI and runtime handler integrations** still need independent verification.

## 8. Device Plugins/CDI and Resource Requests

### 8.1. At What Layer Does Kubernetes Allocate Devices?

Kubernetes **device plugins** advertise extended resources (such as vendor-supplied GPUs) to the scheduler/kubelet. A Pod can request them via `resources.limits`:

```yaml
# Example fragment, do not apply; resource name depends on the actual plugin.
resources:
  limits:
    vendor.example/gpu: 1
```

When a Pod requests the resource, the plugin/runtime may inject device nodes, mounts, env vars, or container device allocations per version/vendor mechanics. **CDI (Container Device Interface)** is a specification describing how runtimes inject devices/metadata; having CDI does not automatically prove nodes restrict privileges properly.

### 8.2. Before Granting Devices to a Sandbox

- Does the Pod genuinely need a physical device, or can it use CPU/remote services?
- Does the chosen sandbox runtime support that device with compatible drivers/guest kernels?
- Is it passed through to a guest/VM? What are the IOMMU limits and attack surfaces?
- Is the device shared with other tenants or dedicated? To what level are GPU memory isolation and cleanup guaranteed?
- Are IAM, NetworkPolicy, node labels/taints, and Pod Security aligned?
- Do sensors adequately monitor device activity/IOCTLs inside the guest/host?
- If device allocation fails, what status do scheduler/runtime report and who is on-call?

**Do not treat `vendor.example/gpu: 1` as proof that the app is strictly device-isolated inside the sandbox.** Consult vendor/platform security docs and test allocated devices in a dedicated lab.

## 9. Observability: One Event, Multiple Vantage Points

### 9.1. Coverage Matrix

| Vantage point | What does it see? | Common blind spots | Complementary evidence |
|---|---|---|---|
| App logs/traces | Business logic, request IDs, errors | Misses full syscall/IOCTL details; tamperable by app | Signed releases, host/runtime audits |
| `strace` inside container | Syscalls the tracer can attach/capture in namespace | Sandbox interception, vDSO, ptrace policy, missing binary | Sandbox-native tracing and controlled host evidence |
| `/proc/self/status` inside container | UID/caps/seccomp per presented procfs | Emulated or guest-only procfs; omits host filters | Node runtime config/process evidence |
| Host eBPF/auditd | Host kernel events of visible processes | Guest syscalls/semantic identities; user-space kernel emulation | Guest or sandbox-native telemetry |
| gVisor runtime/Sentry traces | Syscall logic instrumented by runtime | Host network/CSI/kernel activity outside runtime trace | Node/host logging and network/storage telemetry |
| Kata guest telemetry | Guest processes/syscalls/guest kernel | Host VMM/device backends; guest agent may be absent | Host VMM tracing, CNI/CSI logs |
| Kubelet/CRI events | Lifecycle, image pulls, sandbox creation, handler errors | Does not necessarily see app syscalls | App/sandbox/node traces |
| CNI/network flow logs | Egress/ingress traffic, policy verdicts | Loopback, `hostNetwork`, encrypted payloads, policy blind spots | Guest/app network logs, mock tests |
| CSI/storage audits | Mount/provisioning, host storage activity | Internal guest file ops or app caches | App audit/file integrity tests |
| Cloud IAM audits | Workload/cloud API access | Raw syscall/device access | Pod UID/identity correlation |

**No single sensor covers every layer.** For instance, host eBPF may see activity of `runsc`, the VMM, or helpers rather than automatically seeing app process names inside the guest/Sentry; depending on vendor integration, some sensors map Pod/container metadata. Whenever adopting a new runtime, **re-verify full detection coverage**.

### 9.2. "Syscall Not Observed" Does Not Mean "Syscall Did Not Occur"

When `uname -s` succeeds yet host eBPF records no `uname` event for the app PID, possible causes include:

1. The syscall was handled/emulated inside the user-space kernel sandbox.
2. The guest kernel handled the syscall and the host saw only VMM/device backends.
3. Host sensors failed to attach the right kernel hook, PID namespace, or cgroup.
4. Sensors dropped events due to load, sampling, filtering, or rate limits.
5. The library never invoked the expected syscall.
6. Clock skew between guest and host or inaccurate event attribution.

**The accurate conclusion** is "not observed from vantage point X under test conditions Y" until more evidence exists; never record "the sandbox completely blocked this syscall."

### 9.3. Attributes for Cross-Layer Log Correlation

Correlate:

- Cluster, namespace, workload/controller, Pod name, and **Pod UID**.
- Container name, runtime container ID, image digest/`imageID`.
- Node name, RuntimeClass name, handler, sandbox ID/VM ID (when supplied by platform).
- Process ID / namespace PID / guest PID / host process ID **with vantage point labeled**.
- UTC timestamps, time sync status, and unique request/test IDs.
- Syscall name/number, return value/errno, and log source.
- Device name / major:minor, virtual/host source, mount type/path if safe to share.
- Sensor location/version, rule/policy version, sampling, and event-loss metrics.
- Incident ID, owner, test scope, and exact benign command executed.

Never print entire environment blocks, Secrets, or tokens; if `strace` excerpts include paths/payloads, **redact** per data policies. Syscall telemetry can expose sensitive filenames, arguments, and endpoint addresses.

## 10. Baseline Pod Template: A RuntimeClass Is Only a Request

The sample below uses BusyBox running non-root with an RO rootfs, temporary volume, and `RuntimeDefault` seccomp as a starting point. **RuntimeClass `sandbox-lab` and namespace `sandbox-lab` are placeholders; the BusyBox tag is strictly for authorized labs** — production requires approved digests/signatures. Do not apply unless Platform confirms the RuntimeClass handler.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-observe
  namespace: sandbox-lab
  labels:
    app: sandbox-observe
spec:
  runtimeClassName: sandbox-lab
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'PROBE_START\n'
          id
          uname -s || true
          printf 'PID_FROM_SHELL=%s\n' "$$"
          cat /proc/self/status | grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):' || true
          ls -l /dev
          printf 'PROBE_DONE\n'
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
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

### 10.1. What This Template Does **Not** Prove

- `runtimeClassName` does not guarantee the node has the handler or started the right sandbox type.
- `seccompProfile: RuntimeDefault` does not disclose the syscall list or guarantee host-side filters.
- `uname -s` succeeding does not disprove syscall interception/guest kernels; output can be a sandbox/guest abstraction.
- `ls -l /dev` shows only visible device nodes, not host device access rights.
- `NoNewPrivs`/`Seccomp` read inside the Pod may be guest/procfs emulation, requiring host/RuntimeClass correlation.
- `restartPolicy: Never` with an exiting command transitions the Pod to `Succeeded`; do not wait mechanically for `Ready`.
- CNI, CSI, IAM, image provenance, host logs, and runtime monitoring still require separate acceptance.

### 10.2. Minimum Acceptance Standard

On a lab cluster with a sandbox handler, learners must record:

1. PodSpec accepted by the API.
2. RuntimeClass object and node/handler config confirmed by Platform.
3. Pod UID/node/`imageID`, Events, and `PROBE_START`/`PROBE_DONE` logs.
4. Benign syscalls/test commands and results/errnos.
5. `/dev` inventory *and* an accurate statement of its limitations.
6. Host/sandbox/guest telemetry vantage points over the same window with event attribution.
7. Actual `securityContext`/volume mounts and absence of `privileged`/`hostPath`.
8. **UNKNOWN** items still awaiting sensor/agent/version support.

## 11. Practice A — Safe Preflight: Identify Provisioned Sandbox Runtimes

**Objective:** without creating Pods or modifying the cluster, verify which RuntimeClasses/handlers are declared and which team owns node support. This is a **mandatory prerequisite** before workload creation labs.

**Prerequisites:** Kubernetes account with `get/list runtimeclasses` and, where available, `get/list nodes/pods` on an **authorized lab or staging cluster**. If RBAC denies access, record UNKNOWN and ask Platform for evidence; **never ask for cluster-admin just to run commands**.

### 11.1. Identify Cluster and RuntimeClass

```bash
# Read-only commands; do not modify the cluster.
kubectl config current-context

kubectl get runtimeclass \
  -o custom-columns='NAME:.metadata.name,HANDLER:.handler'

kubectl get runtimeclass sandbox-lab -o yaml
```

Results must include the exact RuntimeClass name the Pod will request; if `sandbox-lab` is absent, **do not continue the lab with a bogus name**. Use an existing Platform-approved RuntimeClass or complete the offline exercises. In a cluster, a RuntimeClass object can exist even if some nodes lack the corresponding handler.

### 11.2. Check Node Runtime and Pod Inventory

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]?
        | select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

This prints **CRI service/version per NodeInfo**, not per-handler availability. For configured runtime handlers, Platform must supply node-pool/runtime config info through authorized channels; this lesson never requires SSHing into nodes or reading node files.

```bash
# List which Pods request RuntimeClasses without exposing Secrets.
kubectl get pods -A -o json | jq -r '
  .items[]
  | [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "default"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "Unknown")
    ]
  | @tsv
'
```

If no Pod uses `sandbox-lab`, you cannot conclude integration works from the RuntimeClass object alone. Request a **verified canary** from Platform or use an approved lab in the next step.

### 11.3. Preflight Record

| Attribute | Recorded value | Permitted conclusion |
|---|---|---|
| Cluster context | Lab context name | Commands target the right cluster |
| RuntimeClass name/handler | Per API | API declares the mapping |
| Node pool with handler | Separate Platform/CRI evidence | Nodes are expected to initialize runtime |
| Sandbox type/version | Vendor/runtime inventory | Identifies true user-space/VM model |
| Image support | Test matrix/approved digest | Image permitted in lab |
| CNI/CSI/device support | Platform release matrix | May require lab compatibility tests |
| Observability integration | Sensor/agent configuration | Presence/absence of guest/sandbox coverage |
| Unknown fields | List UNKNOWN | Never assume PASS |

**PASS:** learner clearly separates **which step proves intent vs. which proves runtime execution**, without touching a single runtime socket.

## 12. Practice B — Checking Kubernetes Admission and Pod Sandbox Status

**Objective:** create a non-privileged Pod to verify the RuntimeClass handler in a **dedicated lab namespace**. If the cluster lacks the handler or permissions, complete only the server-side dry-run/PodSpec readback and note that runtime evidence is absent.

### 12.1. Prepare a Dedicated Namespace

Only on a lab cluster you manage:

```bash
kubectl create namespace sandbox-lab

kubectl label namespace sandbox-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace sandbox-lab --show-labels
```

**If the namespace already exists, do not reuse it or overwrite others' labels.** Pick another name and adjust `metadata.namespace` and policies accordingly. Production should verify Pod Security Standards version pinning and exception policies prior to upgrades rather than blindly using `latest` everywhere.

### 12.2. Validate the Manifest Before Creating the Pod

Save the manifest from Section 10 as `sandbox-observe.yaml` in your **personal lab directory**. Run:

```bash
kubectl apply --dry-run=client -f sandbox-observe.yaml
kubectl apply --dry-run=server -f sandbox-observe.yaml
```

**Passing server dry-run** proves only that API schema/admission at call time accepted the dry-run request — **not** that the runtime handler exists on nodes or that the Pod actually gets a VM/Sentry; admission webhook behavior varies by dry-run support.

If the API rejects due to missing RuntimeClass/quotas/registry policies, never enable `privileged` or drop Pod Security Restricted to force the lab to PASS. Fix the approved piece or stop with a finding.

### 12.3. Create Pod (Optional, Lab Cluster Only)

```bash
# Only after Platform confirms RuntimeClass/handler and valid lab image.
kubectl apply -f sandbox-observe.yaml
kubectl -n sandbox-lab get pod sandbox-observe -o wide
kubectl -n sandbox-lab describe pod sandbox-observe

# Because the command exits quickly, the Pod may enter Succeeded; no need to wait for Ready.
kubectl -n sandbox-lab logs sandbox-observe -c probe
```

Expected if the runtime launches properly: logs show `PROBE_START` and `PROBE_DONE`, `id` shows the expected UID/GID, and `/dev` is listed. `uname` inside a sandbox does not necessarily return the host's exact kernel version or match a `runc` Pod.

### 12.4. Read Back the Pod and `imageID`

```bash
kubectl -n sandbox-lab get pod sandbox-observe -o json | jq '
  {
    uid: .metadata.uid,
    name: .metadata.name,
    runtimeClassName: .spec.runtimeClassName,
    nodeName: .spec.nodeName,
    phase: .status.phase,
    image: [.spec.containers[]?.image],
    imageID: [.status.containerStatuses[]?.imageID],
    securityContexts: [.spec.containers[]?.securityContext],
    volumes: .spec.volumes,
    events: .status.conditions
  }
'
```

If the Pod is Pending/FailedCreate: inspect Events and node compatibility; **a Pod failing to start is not proof the sandbox blocked dangerous syscalls**. If `Succeeded` and logs PASS: you proved the harmless workload runs under the Pod config and scheduler/kubelet invoked the runtime, yet confirming **VM-backed or gVisor Sentry** still requires node/runtime identity evidence from Platform.

### 12.5. Cleanup

```bash
# Delete only the Pod you created in the lab namespace.
kubectl -n sandbox-lab delete pod sandbox-observe --ignore-not-found

# Delete the namespace only if you are certain you created it and no other resources exist:
# kubectl delete namespace sandbox-lab
```

Never delete RuntimeClasses, CRI handlers, DaemonSets, or webhooks just because the lab hit an error.

## 13. Practice C — Observing Benign Syscalls and Interpreting Errno

**Objective:** become familiar with syscalls without introducing sensitive operations onto nodes. This lab has **two modes**: inspecting inside a Pod via harmless commands, and tracing with `strace` on a **dedicated Linux lab machine** if tools and permissions allow.

### 13.1. Inspect via User Commands Inside the Container

In a still-running lab Pod or an authorized diagnostic Pod **containing a shell and suitable tools**:

```bash
# Replace Pod/container names with valid ones in your running lab environment.
kubectl -n sandbox-lab exec <pod> -c <container> -- \
  sh -c '
    id
    uname -s
    printf "LOG_WRITE_OK\n"
    cat /proc/self/status | grep -E "^(Pid|Uid|Gid|CapEff|NoNewPrivs|Seccomp):" || true
  '
```

`<pod>` and `<container>` are placeholders; substitute resources you are authorized to access. Do not target the already-`Succeeded` Pod from Section 12 because `kubectl exec` requires a running container. If a distroless image lacks `sh`/`grep`, **never install debug tooling into production images** just to follow a lesson; use approved lab jobs or telemetry instead.

### 13.2. Use `strace` on a Linux Lab Machine as a Control

**Only on your own Linux VM/dev box; never `ptrace` production processes.** When `strace` is available:

```bash
# On a LINUX LAB host, inside a temporary directory you own:
strace -f \
  -e trace=uname,getpid,openat,read,write \
  -o syscall-probe.log \
  sh -c 'uname -s; printf "TRACE_OK\n"'

# Inspect logs inside your personal lab directory.
grep -E 'uname|openat|write' syscall-probe.log
```

**Expected:** syscalls appear in the trace alongside `TRACE_OK`; exact traces vary by libc/strace/kernel. Not every listed syscall must appear, as code may avoid them or filters differ. If `Operation not permitted` occurs when attaching/tracing, never add `SYS_PTRACE`, enable `privileged`, or relax Yama/LSMs in production; record `TRACING_BLOCKED_BY_ENVIRONMENT` and fall back to logs/app instrumentation.

### 13.3. When Host eBPF Correlation Is Needed

Host eBPF/`auditd`/Falco or vendor sensors are operated solely by **Platform/SOC** under approval. Provide them with your request ID and test window rather than installing eBPF agents onto production nodes yourself. Ask:

- Which syscalls/processes were observed? Host PID, container ID, or runtime helper?
- Were Pod UID and namespace attributed accurately?
- Are event loss/sampling rates known?
- For gVisor/Kata, is there runtime-native or guest telemetry to cross-check?
- Is a missing event a **sensor blind spot** or a **sandbox policy denial**? Do not conclude without evidence.

### 13.4. Evaluation Table

| Observation | Valid conclusion |
|---|---|
| `uname -s` prints Linux | API works within the container's abstraction |
| `/proc/self/status` shows `Seccomp: 2` | Filter mode in presented procfs; host policy unknown |
| `strace` in guest sees `openat` | Guest/user-space layer saw logical syscall; doesn't prove host saw same event |
| Host agent misses `openat` for app PID | Potential visibility gap; compare runtime/guest instrumentation |
| `EPERM` | Could be DAC/LSM/seccomp/capabilities; needs attribution |
| `ENOSYS` | Could be unsupported syscall or policy returning ENOSYS; doesn't prove old host kernel |

**PASS:** learner distinguishes **syscall behavior** from **syscall visibility** and **syscall enforcement**.

## 14. Practice D — Investigating Devices Without Opening Sensitive Devices

**Objective:** build a **safe device inventory** without touching `/dev/kvm`, `/dev/fuse`, raw disks, GPU drivers, or runtime sockets.

### 14.1. Read-Only Collection

Inside a running lab container, within granted permissions:

```bash
kubectl -n sandbox-lab exec <pod> -c <container> -- \
  sh -c '
    printf "DEVICE_NODE_LIST\n"
    ls -l /dev
    printf "MOUNT_INFORMATION\n"
    cat /proc/self/mountinfo
    printf "NON_SENSITIVE_PATH_EXISTENCE\n"
    for p in /dev/null /dev/urandom /dev/shm /dev/kvm /dev/fuse /dev/net/tun; do
      if [ -e "$p" ]; then
        printf "%s: present\n" "$p"
      else
        printf "%s: absent\n" "$p"
      fi
    done
  '
```

Requires no root or `privileged`. Checking **path existence** is not equivalent to attempting `open/read/write/ioctl`. On some sandboxes, `/proc` and `/dev` are virtualized views with differing `mountinfo` layouts; compare against node inventories provided by Platform.

### 14.2. Inspect PodSpecs for Devices and `hostPath`

```bash
kubectl -n sandbox-lab get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null)
  | [
      $p.metadata.name, .name,
      (.hostPath.path // "-"), (.hostPath.type // "Unset")
    ]
  | @tsv
'
```

If `/dev` or a runtime socket appears in `hostPath`, log a finding and halt expanding the lab until Platform/Security reviews it. Never run `cat /dev/kmsg`, `dd if=/dev/sdX`, `ioctl /dev/kvm`, or interact with real GPU devices to test "denial."

### 14.3. Evidence Classification

| Finding | Accurate conclusion | Additional verification step |
|---|---|---|
| `/dev/null` exists | Sandbox supplies standard compatibility device | Do not infer host device exposure |
| `/dev/kvm` absent | Node not visible to inspected process | Does not guarantee hypervisor backend avoids KVM on host |
| `/dev/kvm` present | Path exists; **does not prove KVM access permissions** | Node/runtime config and security review |
| HostPath `/dev` | PodSpec requests host device directory | Verify admission, mount flags, effective permissions |
| Extended GPU resource limit | Pod requests resource plugin allocation | Vendor/plugin/guest/passthrough isolation review |
| No `hostPath` | No `hostPath` **declared** in PodSpec | Runtime/CSI/CDI may still inject other devices/mounts |

### 14.4. Passing Criteria

Opening any sensitive device node is unnecessary to PASS this lab. A complete report records **visible/absent paths, mount sources/types, PodSpec intent, RuntimeClass, and UNKNOWN items**, rather than declaring "devices secure" from one `ls` command.

## 15. Practice E — Comparing the Same Application Across Two Runtimes

**Objective:** minimize bias when comparing a host-kernel container and a sandbox. Use only harmless workloads, identical images/builds, identical resource specs, and approved node pools; **never use exploits or attempt to trigger kernel crashes**.

### 15.1. Two Comparison Configurations

Pod A: cluster default container runtime, omitting `runtimeClassName`.

Pod B: identical image and command, with `runtimeClassName` pointing to a Platform-authorized sandbox handler.

```yaml
# Pod A: pod-default.yaml — lab example, not production.
apiVersion: v1
kind: Pod
metadata:
  name: probe-default
  namespace: sandbox-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["id; uname -s; ls -l /dev; echo COMPARISON_DONE"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 20m, memory: 32Mi}
        limits: {cpu: 200m, memory: 128Mi}
---
# Pod B: pod-sandbox.yaml — identical settings plus runtimeClassName.
apiVersion: v1
kind: Pod
metadata:
  name: probe-sandbox
  namespace: sandbox-lab
spec:
  runtimeClassName: sandbox-lab
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["id; uname -s; ls -l /dev; echo COMPARISON_DONE"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 20m, memory: 32Mi}
        limits: {cpu: 200m, memory: 128Mi}
```

Save as a **multi-document YAML file** or split into two files as noted. In clusters with signing/registry policies, replace the image with an approved digest in **both Pods**. Run only observation commands if no sandbox handler exists.

### 15.2. Separating Admission from Runtime

```bash
kubectl apply --dry-run=server -f pod-comparison.yaml

# OPTIONAL only on a LAB cluster once handler/node support is confirmed:
kubectl apply -f pod-comparison.yaml

kubectl -n sandbox-lab get pods -o wide
kubectl -n sandbox-lab logs probe-default -c app
kubectl -n sandbox-lab logs probe-sandbox -c app

# Delete only these two lab Pods:
kubectl -n sandbox-lab delete pod probe-default probe-sandbox \
  --ignore-not-found
```

**Important:** the two Pods may land on two different nodes. If so, differences in kernel/CRI/CNI/node capabilities also influence outcomes. Never conclude "the sandbox blocked syscall X" merely because two runtimes differ in version. Strong conclusions require matching node affinity, versions, workload image digests, network/storage inputs, and comparable instrumentation.

### 15.3. Comparison Table to Record

| Field | Default Pod | Sandbox Pod | Source |
|---|---|---|---|
| ImageID/digest | ... | ... | Pod status/registry |
| Node / RuntimeClass | ... | ... | PodSpec + node |
| Actual runtime handler | ... | ... | Platform/CRI logs |
| `uname -s` | ... | ... | App logs |
| `/proc/self/status` | ... | ... | App/guest view |
| `/dev` inventory | ... | ... | Container view |
| Host syscall events | ... | ... | Host sensor with metadata |
| Sandbox/guest syscall events | ... | ... | Native/guest tooling |
| Event loss/sampling | ... | ... | Sensor health |
| Boot/start latency | ... | ... | Kubelet Events/metrics |
| Memory/CPU overhead | ... | ... | Runtime/node metrics |

**PASS:** conditional conclusions separating **runtime differences** from **environmental differences**, without shortcuts like "Pod B is 100% safer" prior to verifying all layers.

## 16. Practice F — Evaluating Sensor Coverage with Synthetic Evidence

**Objective:** learn to score coverage without installing agents on nodes. Data below represents **simulated events**, not real gVisor/Kata results.

### 16.1. Four Simulated Traces

| Test ID | App log | Sandbox/guest event | Host eBPF event | Assessment |
|---|---|---|---|---|
| T01: `uname` | SUCCESS | `uname` observed | App PID absent | Guest/sandbox coverage; host attribution unverified |
| T02: `openat` harmless file | SUCCESS | `openat` observed | Host helper `read` | Host event may have been transformed by runtime |
| T03: `write` stdout | SUCCESS | `write` observed | VMM I/O event | Distinguish virtual I/O from app syscall |
| T04: `getpid` | SUCCESS | No event | No event | Coverage UNKNOWN; do not infer syscall was blocked |

Read columns accurately: an app succeeding without a corresponding event is not necessarily a runtime isolation flaw; it may be a **logging gap** or **event loss**. "No event" merely means that sensor recorded nothing during the window.

### 16.2. Sample JSONL Data for Offline Analysis

```json
{"id":"T01","app":"SUCCESS","sandbox":"observed","host":"missing"}
{"id":"T02","app":"SUCCESS","sandbox":"observed","host":"helper-event"}
{"id":"T03","app":"SUCCESS","sandbox":"observed","host":"vmm-event"}
{"id":"T04","app":"SUCCESS","sandbox":"missing","host":"missing"}
```

Learners save the four JSON lines above into **`events.jsonl` in their personal lab directory**, then run:

```bash
# Offline on a lab machine with jq, without touching any cluster.
jq -r '
  select(.app == "SUCCESS" and .sandbox == "missing")
  | [.id, .app, .sandbox, .host] | @tsv
' events.jsonl
```

Expected: **T04**. Mandatory question: is T04 a missing sensor, a syscall handled via another mechanism, or an event dropped by sampling? **Insufficient data to conclude**; needs repeated runs, trace configs, timestamp correlation, and runtime versions.

### 16.3. Coverage Metrics Worth Tracking

- **Test execution confirmation:** app confirms the command ran; did it exercise the intended code path?
- **Observed event ratio:** tests with matching events / confirmed executed tests — with sampling/drop context.
- **Attribution accuracy:** do events map accurately to Pod UID, container, guest/host PID, and RuntimeClass?
- **Latency:** UTC delta between action and host/guest event arrival.
- **Detection rule activation:** do alerts fire on approved tests or only raw logs?
- **Health:** agent processes, sampling, drop counters, namespace mapping, and version compatibility.

Never optimize a metric by giving host sensors **excessive privileges**. If guest instrumentation is required, Platform/Security must review resource overhead, permissions, and privacy/secret redaction before production rollout.

## 17. Deployment Controls: RuntimeClass Must Bind to Risk Tiers

### 17.1. Why Are Additional Admission Policies Needed?

Pod Security Admission (PSA) at `Restricted` blocks many dangerous settings such as `privileged`, host namespaces, `hostPath`, or missing seccomp per versioned standards, **yet does not automatically mandate a specific sandbox `RuntimeClass`**. If an organization mandates sandboxing for workloads processing untrusted inputs, add a rule in **CI/GitOps and/or admission**.

A design includes:

- Assigning **risk tiers** to namespaces/workloads in a way users cannot self-edit to escape policy.
- For risk tier `untrusted`, requiring `runtimeClassName` to belong to an approved sandbox allowlist for that node pool.
- Forbidding `privileged`/`hostPath`/sensitive devices outside narrow exceptions.
- Blocking workloads from modifying RuntimeClasses, namespace labels, and admission configurations.
- Testing Pod CREATE/UPDATE, controller templates (Deployment, DaemonSet, Job, CronJob), and debug paths per API type.
- Adding **runtime readback** because admission inspects requests, not every CRI handler implementation detail.

### 17.2. Policy Specification — Not an Executable Kubernetes Resource

```yaml
# PSEUDOCODE: organizational policy intent; do not kubectl apply verbatim.
sandboxIsolation:
  scope:
    namespaceRiskLabel: "security.example.invalid/risk=untrusted"
  require:
    podSpec.runtimeClassName:
      oneOf:
        - approved-gvisor-handler
        - approved-kata-handler
    allContainers:
      privileged: false
      allowPrivilegeEscalation: false
      dropCapabilities: ["ALL"]
    pod:
      hostNetwork: false
      hostPID: false
      hostIPC: false
    volumes:
      denyHostPath: true
    devices:
      denyUnapprovedPassthrough: true
  exceptions:
    require:
      - owner
      - purpose
      - exactWorkloadIdentity
      - approvedNodePool
      - expiry
  validate:
    - podAdmissionNegativeTest
    - controllerTemplateCIReview
    - nodeHandlerRuntimeEvidence
    - deviceVisibilityAndPermissionReview
    - guestHostObservabilityTest
```

This is not valid Kyverno, Gatekeeper, or CEL syntax. To operate it, Platform/Security must translate into the active engine/version API and review resource types, namespace selectors, permissions, and admission timing. Policies anchored on **labels editable by the requester** create easy bypasses. Apply trust labels via controlled platform accounts and audit namespace/Node edit rights.

### 17.3. Two Essential Negative Tests

1. A Pod in an `untrusted` namespace/risk tier **omits** `runtimeClassName` → rejected by organizational policy at Pod admission (in a **lab cluster**, via server-side dry-run).
2. A Pod specifies an approved `runtimeClassName` yet requests `hostPath: /dev` or `privileged: true` → still rejected by policy/PSA. **Sandboxes do not compensate for host-privileged Pod configs.**

Note: a policy checking only literal RuntimeClass names **does not prove the handler actually exists/runs on nodes**, and can be defeated if untrusted users can edit RuntimeClass definitions. Protect RBAC and verify runtime-level configurations.

### 17.4. Admission/RBAC/Drift Checklist

| Object | Permissions to restrict | Risk if modified |
|---|---|---|
| `runtimeclasses.node.k8s.io` | Create/update/delete RuntimeClass | Redirect approved name to an unexpected handler |
| Namespace labels and policy exemptions | Patch/update | Move workload outside admission scope |
| Pod/controller templates | Create/update | Drop `runtimeClassName`, add devices/`hostPath` |
| Node labels/taints | Update Node/NodeRestriction-protected fields | Schedule Pods onto wrong trust-zone nodes |
| Admission policies/webhooks | Update/delete | Disable denials or switch to fail-open |
| CRI/node configuration | Host-root/Platform | Disable/swap live handler while API RuntimeClass stays intact |

**PASS:** policies pass positive/negative tests and permissions to alter trust boundaries are restricted; never treat a RuntimeClass name as a standalone "security certificate."

## 18. Designing Syscall Verification Along Trust Boundaries

### 18.1. A Test Must State Four Things

To prove syscall risks are managed, state:

1. **Caller source:** in-container process, guest kernel, or host helper?
2. **Operation:** actual syscall invoked, arguments, and code path (not inferred merely from command names).
3. **Enforcement boundary:** host seccomp, user-space kernel sandbox, guest kernel/LSM, or IAM/volume policy?
4. **Observer:** in-app `strace`, guest audit, Sentry trace, host eBPF, or VMM events?

Example of a precise conclusion:

> "In Pod `sandbox-observe` running handler X on node Y, the benign command `uname -s` returned success; runtime-native logs recorded an operation at the sandbox layer. Host sensor Z recorded no `uname` event tied to the app process in the same window. Conclusion: **no evidence yet that host sensor covers this logical syscall**; do not conclude the host kernel was bypassed or that the sandbox blocked the syscall."

### 18.2. Which Layer Can Produce the Same `EPERM`?

```mermaid
flowchart TD
  APP["Application call: openat / ioctl / mount ..."] --> A{"App/libc/runtime parameters"}
  A --> B["Sandbox user-space kernel or guest kernel"]
  B --> C["Guest seccomp / capabilities / LSM"]
  C --> D["Host-facing runtime/helper/VMM path"]
  D --> E["Host DAC / LSM / seccomp / device mediation"]
  E --> F["Result / errno returned to application"]
  F --> G["Logs must carry source attribution"]
```

The diagram shows *possible* control points, without asserting every call traverses every layer. With gVisor, a syscall may be resolved entirely inside Sentry; with Kata, the guest kernel may return an error before touching the host; with `runc`, the host kernel may apply seccomp directly.

**When an app hits `EPERM`**, proceed in order:

- Cross-check the exact call and arguments.
- Inspect UID/GID, permissions, capabilities, and volume mounts.
- Check seccomp/LSM policies for the exact runtime and version.
- Search audit/trace events **with synchronized timestamps and process identities**.
- If evidence is lacking, record **ROOT_CAUSE_UNKNOWN** rather than saying "seccomp protected us."

### 18.3. Comparing Traces Between Default Runtime and Sandbox

| Operation | Default/host-kernel Pod | gVisor-like sandbox | VM-backed sandbox |
|---|---|---|---|
| `getpid` | Host kernel or library path | Sentry may handle PID abstraction | Guest kernel handles PID namespace |
| `uname` | Host kernel namespace view | Sentry may supply virtualized values | Guest kernel supplies guest kernel info |
| `openat` file in rootfs | Host VFS via namespace/mount | Sentry/filesystem layer then helper if needed | Guest VFS and virtual/shared storage |
| `write` stdout | Host kernel pipe/pty/file | Sandbox I/O abstraction + host helper | Guest virtual device → VMM/host |
| GPU/device interaction | Host runtime/driver per permissions | Support depends on runtime/devices | Passthrough/mediated virtual devices if granted |

The word **"may"** matters: implementation and version determine the true path. **Do not draw a product's syscall map from its product name alone**; confirm via platform documentation and controlled traces.

## 19. Securing Device Passthrough and Shared Mounts

### 19.1. Device Passthrough Can Diminish Sandbox Benefits

Sandboxes aim to reduce host kernel syscall exposure, yet workloads requiring hardware acceleration can open direct/indirect paths to drivers or device backends. Therefore:

- GPU passthrough/mediated devices require driver, device firmware, and tenant-separation threat models.
- SR-IOV network interfaces need IOMMU/PCI isolation, CNI policy limitation, and network monitoring reviews.
- FUSE, KVM, and TUN/TAP require checking runtime support, capabilities, and device mounts; never grant by default for "compatibility."
- Device plugin/CDI injection must rely on verified Platform/vendor configs, never merely PodSpec annotations.
- Node pools running untrusted workloads should be separated from nodes holding sensitive secrets/tenants if the threat model demands it.
- Signed images and non-root Pods **do not eliminate** device driver attack surfaces.

### 19.2. Shared Filesystems Are a Different Boundary from Syscalls

Runtimes can use shared filesystems, virtio-based transports, or host helpers to expose volumes. If an app mounts a host directory containing sensitive data, running inside a VM **does not make that access safe**. Permissions must still be enforced at the storage/volume layer.

| Volume | Mandatory question |
|---|---|
| `emptyDir` disk/memory | Are size/memory, UID/GID, and lifecycle properly bounded? |
| PVC/CSI | Guest/host mount implementation, encryption/ACLs, backups, and isolation? |
| Secret/projected | Token scope, rotation, volume exposure, and app logging? |
| `hostPath` | Is the node path genuinely required? Can it read/write host files or sockets? |
| Shared cache | Do sidecars/agents from a different trust zone write to the same cache? |
| Device-related mounts | Does it expose device IOCTLs or host daemon APIs? |

**Never use `hostPath` or runtime sockets as a "quick fix" for a mount error inside a sandbox.** Doing so can negate much of the isolation even while the VM/Sentry remains in place.

### 19.3. CSI/CNI and Lifecycle

- A RuntimeClass handler may require different mount/attach mechanics; CSI drivers must be compatible with node/guest integration.
- Pod network namespaces, CNI plugins, and guest vNICs/vhosts can alter traffic visibility; **test live NetworkPolicy enforcement**, not just API objects.
- Some sandboxes imperfectly support certain Linux features/syscalls; app failures do not mean "the sandbox caught an attack."
- PVCs/ConfigMaps/Secrets require data owners, encryption, and lifecycles; guest runtimes do not create KMS or backups.
- When a Pod is deleted, disk-backed `emptyDir` shares the Pod's lifetime; **never** keep critical app data in `emptyDir` expecting persistent storage.

## 20. End-to-End Observability: Designing a Multi-Source Pipeline

### 20.1. Collecting the Right Data at the Right Layer

```mermaid
flowchart LR
  A["Application logs / traces"] --> C["Correlation by Pod UID + request ID"]
  B["Guest / Sentry syscall traces"] --> C
  D["Host eBPF / audit / VMM logs"] --> C
  E["Kubelet / CRI / admission"] --> C
  F["CNI / CSI / cloud IAM"] --> C
  C --> SIEM["Detection rules / SIEM"]
  SIEM --> IR["Incident owner / runbook"]
```

The goal is not forcing every sensor to "log the exact same syscall," but **correlating sources aligned with the real architecture**. For VM guests, host VMM events cannot be directly decoded into app process syscalls; if guest telemetry is absent, report a **coverage gap**. For Sentry, runtime-native traces capture logical syscalls yet are not equivalent to host seccomp logs.

### 20.2. Sample Event Schema for Correlation

```json
{
  "eventId": "LAB-T01",
  "timestampUtc": "2026-12-14T08:00:00Z",
  "cluster": "lab-cluster",
  "namespace": "sandbox-lab",
  "podUid": "<pod-uid>",
  "runtimeClass": "sandbox-lab",
  "node": "<node-name>",
  "imageDigest": "<approved-digest>",
  "sensor": {
    "location": "guest-or-sandbox",
    "name": "approved-sensor",
    "version": "<version>"
  },
  "observation": {
    "operation": "uname",
    "result": "SUCCESS",
    "hostKernelSyscallObserved": "UNKNOWN",
    "droppedEvents": "UNKNOWN"
  }
}
```

This is **synthetic sample data**, not evidence. When using real schemas, store authorized IDs, strip sensitive arguments, and exercise caution with telemetry containing paths, tokens, and PII.

### 20.3. Verifying Detector Quality

| Check | Required condition |
|---|---|
| Synthetic test | Benign command with ID, outcome, and exact execution timestamp |
| Coverage per runtime | Separate default, gVisor-like, Kata-like, per handler/version |
| Attribution | Includes Pod UID, runtime/guest/host process identity, and confidence |
| Sampling | Records frequencies, filters, drop counters, and lost events |
| Latency | Knows time-sync windows and ingestion delays |
| Fallback | When guest sensors are absent, states what host detectors can and cannot prove |
| Privacy | Paths/arguments/envs redacted; retention/access follow policy |
| On-call | Who triages false positives, missing sensors, and real incidents |

**Conditional coverage definition:** never write "100% syscalls" without an exhaustive test generator, runtime integration, versions, and event-loss measurement. Instead report "10/10 benign test cases observed at the Sentry layer in lab environment X, version Y" and leave remaining syscalls marked UNKNOWN.

## 21. Compatibility Matrix Before Migrating Workloads to a Sandbox

| Workload/feature | Compatibility risk | Required testing |
|---|---|---|
| Simple web API, TCP + stdout | Networking, DNS, performance/latency | HTTP smoke, network flows, logs |
| Multi-threaded JVM/Go/Python | Futex/threading, time APIs, `/proc` differences | Concurrency/load, crash dumps, thread metrics |
| Browser/PDF renderer | Shared memory, syscalls, seccomp, tmp/caches | Render synthetic docs, memory/tmpfs, lifecycle |
| Stateful database | `fsync`, storage semantics, latency, durability | Crash/recovery, data integrity, PVC driver support |
| FUSE-based filesystem | Device/fuse support, mounts, helpers | Vendor support matrix, optional isolated lab |
| GPU/ML inference | Device plugins, guest drivers, passthrough | Device allocation, tenant isolation, data confidentiality |
| SR-IOV/DPDK workloads | Device/VFIO, CNI datapaths, host permissions | Virtual network isolation, policy enforcement |
| eBPF/ptrace-based agents | Kernel interface availability and namespaces | Approved integration tests, no privileged bypass |
| Security observability DaemonSet | Limited host visibility into guest/Sentry | Detection coverage, sensor health, attribution |
| Init/multi-container Pods | Volume ownership, shared namespace semantics | Init/sidecar lifecycles, read/write tests |
| Kubernetes projected tokens | Workload identity, mount delivery, token rotation | RBAC/IAM calls against mock/approved endpoints |
| CSI secrets/storage mounts | Guest/host storage integration | Mounts, ACLs, encryption/backups, restore drills |

**Conclusion:** running one `busybox` Pod successfully does not prove every application or language runtime is sandbox-compatible. Each workload category requires its own validation and risk acceptance.

## 22. Measuring Performance and Overhead Without Dropping Security for Speed

### 22.1. Meaningful Metrics

- **Startup latency:** from Pod scheduled to container started/ready; break down image pull, sandbox VM boot, and app startup.
- **Memory overhead:** app RSS, guest kernel/VMM/Sentry/agent footprints, memory requests/limits, and RuntimeClass overhead.
- **CPU:** workload throughput, syscall-heavy overhead, runtime helper CPU, host contention.
- **IO:** file open/read/write, `fsync`/durability, network latency, CSI/FUSE/virtio paths.
- **Telemetry overhead:** agent/sensor CPU, guest instrumentation, and log volume.
- **Stability:** restarts, `OOMKilled`, evictions, Pod Pending/FailedCreate, device allocation failures.

### 22.2. Designing a Controlled Benchmark

1. Pick the exact same image digest/app revision, non-sensitive dataset, and workload profile.
2. Measure the host-kernel baseline with equivalent seccomp/caps — **never `privileged` mode**.
3. Measure the sandbox with recorded handler/guest version, checking node affinity/architecture.
4. Run multiple trials, discard warmups where appropriate, and record distributions rather than single runs.
5. Separate image pull, guest boot, app initialization, I/O, and load-generator overhead.
6. Account for differences across CNI/CSI node pools, CPU overcommit/NUMA, and memory allocation.
7. Measure security controls (host syscall exposure, device permissions, visibility) alongside performance; **never trade away unapproved policies to make benchmarks look good**.

### 22.3. Do Not Infer Security from Benchmark Results

A sandbox running slower on syscall-heavy apps does not prove it is safer against every threat model; running faster in a benchmark does not prove weaker protection. Decisions require **threat models, isolation boundaries, compatibility, telemetry, SLAs, and cost**; every claim must trace back to concrete evidence.

## 23. Rollout and Exception Governance for Sandboxes

### 23.1. Canary Roadmap

1. **Platform preflight:** cluster/node support, RuntimeClass mapping, CRI handler config, guest/sandbox versions, CNI/CSI compatibility.
2. **Security baseline:** PSA Restricted, no privileged/hostPath, image provenance, RBAC/IAM, and device allowlists.
3. **App testing:** smoke tests, harmless syscalls, temp volumes, networking, storage, and functional compatibility.
4. **Observability acceptance:** host/guest/Sentry logging tests, event correlation/coverage, alert owners.
5. **Canary rollout:** authorized workload/node pool subset with SLOs and rollback plans.
6. **Production expansion:** gradual growth backed by evidence, checking controller templates and sidecars.
7. **Periodic re-evaluation:** node/guest kernel/VM/runtime updates, eBPF agent updates, device plugin/CSI/CNI changes.
8. **Incident rehearsal:** handling missing syscall events or Pod handler errors without turning off isolation.

### 23.2. Exception Management

Some workloads genuinely require `/dev/fuse`, GPU passthrough, or syscalls unsupported by the current sandbox. Exceptions must specify:

- Narrow workload namespace/SA/image digest or identity, node pool, and RuntimeClass.
- Technical rationale, evaluated alternatives, and risk owner.
- Exact syscall/device/mount feature needed and granted permission scope.
- Compensating controls: dedicated nodes, network egress, IAM/secret scopes, sensor coverage.
- Expiration date and post-upgrade review schedule.
- Negative test proving other workloads **do not** inherit the same exception.

**Never switch an entire namespace to `runc`/Unconfined/privileged** just because one job needs a GPU driver. Narrow exceptions to exact workloads, node pools, and permissions under change approval.

### 23.3. Exception Record Template — Not a Kubernetes API Object

```yaml
# Illustrative governance record; do not kubectl apply.
sandboxException:
  id: LAB-EXC-DEVICE-015
  workload: approved-ml-inference
  namespace: isolated-ml
  serviceAccount: ml-worker
  runtimeClass: kata-verified-pool
  requestedCapability: "one approved accelerator allocation"
  prohibited:
    - hostRootMount
    - runtimeSocket
    - unrestrictedPrivileged
  approvedNodePool: isolated-accelerator
  reason: "Guest driver compatibility under reviewed passthrough"
  owner: ml-platform-team
  securityApprover: security-reviewer
  expiresAt: "2027-03-01"
  evidenceRequired:
    - vendor-device-isolation-review
    - positive-functional-test
    - negative-unauthorized-device-test
    - telemetry-coverage-test
```

**This is sample data**; it carries zero enforcement at admission until translated into an official policy engine with proper schemas, versions, and approval authorities.

## 24. Practice G — Auditing Device Allocations and Resource Grants (Read-Only)

**Objective:** identify which nodes/resource plugins can allocate devices to Pods **without opening any device node**, editing CRI, or running privileged containers.

### 24.1. Inspect Extended Resources Advertised by Nodes

```bash
# Read-only node inventory; RBAC may restrict this permission.
kubectl get nodes -o json | jq -r '
  .items[]
  | . as $n
  | ($n.status.allocatable // {})
  | to_entries[]
  | select(.key | contains("/"))
  | [
      $n.metadata.name,
      .key,
      (.value | tostring)
    ]
  | @tsv
'
```

Qualified resource names like `vendor.example/gpu` or `example.com/accelerator` may be advertised by vendor device plugins. **This is not an inventory of all device nodes** on the host; nor does a resource name prove allocation hygiene, IOMMU, or guest isolation.

### 24.2. Check Which Workloads Request Extended Resources

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
    )[] as $c
  | ($c.resources.limits // {})
  | to_entries[]
  | select(.key | contains("/"))
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      ($p.spec.runtimeClassName // "default"),
      $c.name,
      .key,
      (.value | tostring)
    ]
  | @tsv
'
```

**Interpretation:** rows show declared resource requests/limits; extended resources are typically requested in `limits` with distinct scheduler/kubelet semantics. This output **is not proof** the device attached successfully inside the guest or that the Pod can open it. Inspect Pod status, events, RuntimeClass, vendor plugin logs, and Platform-supplied evidence.

### 24.3. Findings and Scope

| Data point | Can conclude | Cannot yet conclude |
|---|---|---|
| Node allocatable lists extended resource | Node advertises capacity for that resource | Device is isolated from other tenants |
| Pod limits list extended resource | Workload requests allocation | Runtime passed through/attached it successfully |
| Pod `Running` | Container lifecycle began | Drivers/IOCTLs are completely safe |
| `/dev` inside guest shows device node | Process sees the path | Host hardware exposed vs. emulated device |
| Device plugin logs show allocation | Kubelet/plugin assigned resource per plugin logic | IOMMU/firmware isolation verified |
| Vendor security report/negative tests PASS | Evidence exists for specific supported scope | All versions or other devices are safe |

**PASS:** complete mapping `resource → Pod UID → RuntimeClass → node pool → driver/plugin → owner` within permitted access, performing zero test I/O on physical devices.

## 25. Incident Drill A — Syscall Runs Yet Host Detector Remains "Silent"

**Hypothetical facts:**

- Pod `document-parser` runs under an approved sandbox RuntimeClass with release-matched image digest.
- App logs confirm reading a harmless test file via `openat` or equivalent library API.
- Host eBPF sensor detects no `openat` tied to the app's PID during a 30-second window.
- Sandbox-native tracing reports a file-open operation; host logs show runtime helper activity.
- No anomalous network connections or host file accesses are observed.

### 25.1. Three Competing Hypotheses

1. **Isolation working as designed:** logical syscall handled in user-space kernel or guest; host sees only helpers/VMM.
2. **Detector mapping lacks sandbox support:** host PID differs from guest/app PID, or sensor lacks Pod UID/RuntimeClass correlation.
3. **Missing/dropped events:** sensor sampling, filtering, buffer drops, or clock skew; app logs/guest traces alone cannot infer host events.

**Never conclude:**

- "Missing `openat` means the syscall was blocked."
- "Sandbox allowed `openat` so an escape happened."
- "No host alerts means the workload is completely safe."

### 25.2. Investigation Workflow

| Step | Owner | Evidence |
|---|---|---|
| Confirm test execution | App/SRE | Command/test ID, app logs, exit status |
| Identify sandbox type | Platform | RuntimeClass, handler version, node evidence |
| Check guest/Sentry trace | Platform/Security | Timestamps, operations, return codes |
| Inspect host sensor health | SOC/Platform | Attached hooks, filters, drop counters, version |
| Correlate identities | SOC/SRE | Pod UID, guest/app PID, host runtime PID/VM ID |
| Check device/network/storage activity | Platform/Network/Storage | CNI/CSI/host logs within scope |
| Assess coverage gap | Security/SOC | Detection rule test outcomes and residual risk |
| Remediate | Platform/SOC | Guest sensors or runtime-native telemetry; controlled tuning |

**Conclusion threshold:** if guest telemetry is unavailable due to platform limits, record **VISIBILITY_LIMITATION** and define compensating controls (app telemetry, node audits, CNI/CSI/IAM, restricted device access) instead of blindly elevating sensor privileges.

## 26. Incident Drill B — Sandboxed Pod Sees a Sensitive Device

**Hypothetical context:** a `gpu-renderer` Pod runs with a VM-backed RuntimeClass. Its `/dev` inventory lists `/dev/kvm` and a vendor device node. The manifest contains no `hostPath`, yet the Pod requests an extended GPU resource; Security wants to know whether host KVM is exposed. Nobody has attempted to open the device.

### 26.1. Separating Possibilities

- `/dev/kvm` may be a **guest-side** node, an emulated device node, or a passthrough device depending on topology; **cannot be inferred from the path alone**.
- The GPU device may be exposed via plugin/CDI, virtio/mediated devices, or passthrough. Effective privileges depend on runtime, drivers, and guest/host isolation.
- Absence of `hostPath` in the PodSpec **does not rule out** device injection by device plugins/runtimes.
- Non-root Pod execution **does not verify** driver attack surface or cross-tenant GPU memory isolation.
- "Kata uses VMs" does not prove no guest-to-host channel exists through I/O device backends.

### 26.2. Non-Disruptive Runbook

1. **Do not** open `/dev/kvm`/GPUs with test IOCTLs or run unapproved benchmarks.
2. Preserve Pod UID, `imageID`, node, RuntimeClass/handler, vendor device plugin name/version, and Pod resource limits.
3. Platform provides the device allocation path (plugin/CDI/CRI), node/guest runtime mapping, and support docs.
4. Security reviews passthrough/virtualization configs, IOMMU/driver isolation, device permissions, and namespace trust.
5. If isolation matching the risk tier cannot be proved, move the workload to an isolated node pool or suspend device access under change control.
6. Re-audit manifests and logs for `hostPath`, `hostNetwork`, RuntimeClass mutations, or unexpected device mounts.
7. Plan vendor-supported testing in a **dedicated lab cluster** for deeper evaluation; never use production nodes as test beds.
8. Update exceptions/expiries and monitor device plugin failures and node security posture.

### 26.3. Division of Responsibilities

- **App:** justify accelerator need, inputs/outputs, and minimal device permissions.
- **Platform:** configure RuntimeClass, device plugins/CDI, node drivers, IOMMU/guest support, and scheduler.
- **Security:** approve threat models, isolation claims, and exceptions.
- **Vendor:** provide version-specific driver, hypervisor, and runtime compatibility/security guidance.
- **IR/SRE:** isolate/recover if concrete evidence of device misuse emerges.

**Principle:** devices present a **different privilege surface than general syscalls**; sandbox runtimes and seccomp do not replace device evaluation.

## 27. Diagnostic Runbook: Which Step Failed in the Test?

### 27.1. Decision Tree

```mermaid
flowchart TD
  A["Sandboxed Pod has an issue"] --> B{"Was the Pod accepted by API admission?"}
  B -- "No" --> C["RBAC, PSA, webhooks, schema, quotas, policies"]
  B -- "Yes" --> D{"Was the Pod scheduled and did the handler start?"}
  D -- "No" --> E["RuntimeClass, node pool, CRI handler, CNI/CSI, image pull"]
  D -- "Yes" --> F{"Did benign commands/app syscalls succeed?"}
  F -- "No" --> G["Errno, guest/Sentry logs, seccomp, LSM, app compatibility"]
  F -- "Yes" --> H{"Did needed devices/volumes/network work?"}
  H -- "No" --> I["Mounts, permissions, device plugins, CSI/CNI, guest integration"]
  H -- "Yes" --> J{"Is telemetry coverage verified?"}
  J -- "No" --> K["Host sensor mapping, guest/runtime-native telemetry, drops"]
  J -- "Yes" --> L["Canary PASS within scope; continue monitoring"]
```

### 27.2. Diagnosing by Error Message

| Symptom | Layer to inspect | Incorrect fix to avoid |
|---|---|---|
| `RuntimeClass not found` | API RuntimeClass object/RBAC | Do not remove `runtimeClassName` to run default when risk tier requires sandboxing |
| `failed to create sandbox` | Node CRI handler, VMM/Sentry, CNI/CSI | Do not arbitrarily grant `privileged` Pod |
| `Operation not permitted` | UID/GID, caps, LSM, seccomp, sandbox implementation | Do not set seccomp `Unconfined` cluster-wide |
| `Function not implemented` / `ENOSYS` | Syscall support vs. policy return code, guest version | Do not assume host kernel is broken from errno alone |
| `Permission denied /dev/...` | Device DAC/cgroups/LSM/runtime policy | Do not `chmod 666` raw devices or mount host `/dev` |
| `No such device` | Device allocation/path/driver/guest support | Do not switch to unreviewed `hostPath` |
| App runs yet host event missing | Sensor placement/attribution/sampling | Do not record "no syscalls executed" |
| Pod `OOMKilled` | Guest/VMM/Sentry overhead, tmpfs/app memory | Do not raise memory limits endlessly |
| PVC fails to mount | CSI/guest integration, node storage permissions | Do not mount the host root filesystem |
| NetworkPolicy fails to block | CNI datapath, guest vNIC, selectors | Do not trust API objects alone |
| Pod healthy yet data exfiltrated | App/network/IAM/secret controls | Do not treat VM sandboxes as replacements for egress/IAM |

### 27.3. Minimum Evidence to Close a Finding

- Symptom and **authorized** reproduction method.
- Cluster/node/Pod UID/RuntimeClass/handler/image ID.
- Guest/user-space kernel/host sensor sources, timestamps, and event attribution.
- Reviewed exact config change or code fix.
- Positive test (feature works) and negative test (unneeded privileges blocked/absent).
- Zero new `privileged`/`hostPath`/device passthrough outside approved scope.
- Canary SLOs and rollback plan.
- Responsible/Accountable owners, evidence location, and residual risk.

Never delete Pods or runtime artifacts needed for forensics before the incident commander decides preservation steps. Yet never delay containment when nodes or credentials show active compromise.

## 28. Pre-Production Sandbox Acceptance Checklist

### 28.1. Architecture and Policy

- [ ] Threat model, protected data/tenants, and rationale for sandboxing over host-kernel containers defined.
- [ ] Host-kernel, user-space kernel, and VM-backed runtimes clearly distinguished rather than calling all of them "VMs."
- [ ] RuntimeClass name/handler versions have owners, node pools, and compatibility docs.
- [ ] PodSpec `runtimeClassName` enforced by admission when risk tier requires, not left solely to developer choice.
- [ ] Rights to edit RuntimeClasses, node labels, namespace risk labels, and webhooks restricted and audited.
- [ ] Pod Security Restricted or equivalent baseline enforced per organizational policy.
- [ ] No `privileged`, `hostNetwork`/`hostPID`/`hostIPC`, or `hostPath`/runtime sockets outside approved exceptions.
- [ ] Complete `securityContext` across regular/init/sidecar containers, with proper seccomp and cap drops.
- [ ] Images scanned with SBOM/provenance/signatures and pinned digests per release policy.
- [ ] ServiceAccounts/RBAC/cloud IAM and secrets restricted independently of the sandbox.
- [ ] Node guest kernels/VMs/Sentry/CRI/hypervisors have CVE patching and release compatibility processes.
- [ ] CNI/CSI, workload identity, shared volumes, and RuntimeClass overhead tested.

### 28.2. Syscalls and Devices

- [ ] Key app syscalls/APIs inventoried, distinguishing library calls from real syscalls.
- [ ] Benign syscall tests and return codes documented without exploits/kernel-escape probes.
- [ ] Seccomp mode checked in procfs with accurate source attribution (host/guest/Sentry).
- [ ] `Seccomp: 2` never used as full proof of profile rules or host filters.
- [ ] `EPERM`/`ENOSYS` errors investigated across layers rather than jumping to conclusions.
- [ ] `/dev` device inventory strictly read-only; no arbitrary opening of raw block, KVM, FUSE, or GPU devices.
- [ ] Device plugins/CDI, extended resource requests/allocations, and passthrough architectures reviewed.
- [ ] IOMMU/VFIO/device mediation assessed whenever physical resources are granted to guests.
- [ ] Full host `/dev`, sockets, or host root never mounted to fix compatibility errors.
- [ ] Devices/syscalls outside sandbox support handled via lower-privilege options or explicit exceptions.
- [ ] UID/GID, LSMs, capabilities, volume modes, and resource limits verified at runtime.
- [ ] Data correctness/backups not assumed on `emptyDir`/PVC policies without testing.

### 28.3. Observability, Operations, and IR

- [ ] Distinguished app logs, host eBPF/audits, guest/Sentry logs, CRI/Kubelet, CNI/CSI, and cloud IAM.
- [ ] Host sensors tested for accurate Pod UID/runtime handler/VMM-helper metadata attribution.
- [ ] Guest/Sentry coverage tested using benign operations with event IDs, timestamps, and return codes.
- [ ] Event loss/sampling/health reported; no unsubstantiated claims of "100% syscall coverage."
- [ ] Blind spots accepted by Security or covered by clear compensating controls.
- [ ] Sensitive arguments/paths in logs redacted with restricted access controls.
- [ ] Performance/compatibility canary and policy-preserving rollback plan established.
- [ ] Runbooks exist for failed sandbox creation, unsupported syscalls, missing devices, and telemetry gaps.
- [ ] Incident owner and evidence-preservation workflow in place before tearing down sandboxes.
- [ ] Exceptions record workload identity, scope, expiry, risk owner, and negative tests.
- [ ] Approver confirmed Pods **genuinely** use the mandated handler and node pool, not merely YAML fields.
- [ ] Outcomes categorized honestly as PASS/FAIL/UNKNOWN/EXCEPTION based on live evidence.

## 29. Common Misconceptions

**"The sandbox can run `uname`, so the syscall went straight to the host kernel."** False. Sentry or the guest kernel can handle it.

**"Having `RuntimeClassName` means the Pod definitely booted inside a sandbox."** False. Handler/node mappings and runtime evidence are required.

**"NodeInfo reports containerd, so Pods aren't using gVisor/Kata."** False. A single CRI service can manage multiple runtime handlers.

**"Host eBPF didn't log a syscall, so it didn't happen or was blocked."** False. The guest/user-space layer may have handled it, or the detector missed it.

**"`strace` inside a container always captures host kernel syscalls."** False. Tracing depends on runtime/ptrace permissions, interception, and namespaces.

**"`Seccomp: 2` proves all dangerous syscalls are blocked."** False. It reveals neither filter rules nor host-side filters, especially under virtualized procfs.

**"Every `EPERM` comes from seccomp."** False. DAC/ACLs, LSMs, capabilities, sandbox runtimes, and device permissions can all return it.

**"`ENOSYS` always means the host kernel is too old."** False. Guest/user-space runtimes or policies can return `ENOSYS`.

**"Seeing `/dev/kvm` in the guest means host KVM is exposed."** False. Device mapping/passthrough evidence is needed.

**"Not seeing `/dev/kvm` in the Pod means the hypervisor doesn't use KVM on the host."** False. The host VMM can use KVM without exposing the path inside the guest.

**"No `hostPath` means no device injection."** False. Device plugins/CDI/runtimes follow separate paths.

**"VM sandboxes make all device passthrough safe automatically."** False. Driver/firmware/IOMMU/guest-host boundaries still require threat modeling.

**"Sandboxes replace seccomp, Pod Security, IAM, and NetworkPolicy."** False. Separate layers remain needed, tuned to runtime semantics/support.

**"Pod `Running` proves all syscalls and devices are compatible."** False. It proves only partial lifecycle startup; feature-specific tests are required.

**"The way to fix unsupported syscalls is `privileged: true` or `Unconfined`."** False. Review runtime versions, app features, alternatives, and narrow exceptions.

**"A file in `/dev` with mode `0666` always grants real device access."** False. Device cgroups/LSM/runtime/guest abstractions can still restrict access.

**"No logs means no attacks."** False. Verify sensor health, coverage, and event loss.

**"Measuring throughput alone suffices to choose runtime isolation."** False. Data protection, compatibility, telemetry, incident recovery, and cost all matter.

## 30. Self-Check Questions and Answers

1. Which kernel handles syscalls for standard Linux containers?  
   **Hint:** The host kernel, governed by namespaces/capabilities/seccomp/LSMs/cgroups.
2. How does gVisor differ from host-kernel containers?  
   **Hint:** Many syscalls are handled by Sentry/user-space kernel, with host helpers handling integrations.
3. Which kernel handles application syscalls in Kata Containers?  
   **Hint:** The guest kernel inside a VM-backed sandbox.
4. What does a successful `uname -s` prove?  
   **Hint:** The functional API works within the current abstraction, saying nothing about host syscall paths.
5. Why isn't `strace` missing an API enough to conclude it was blocked?  
   **Hint:** vDSO/library paths, ptrace restrictions, interception, sampling/filtering.
6. What does `Seccomp: 2` reveal?  
   **Hint:** The filter mode visible in procfs, not the rule list or host-side filters.
7. Name two causes other than seccomp that can return `EPERM`.  
   **Hint:** Capabilities, LSM/DAC/ACLs, or sandbox policies.
8. Where can `ENOSYS` originate?  
   **Hint:** Unsupported syscall in guest/Sentry or a policy returning that code.
9. Is RuntimeClass intent or runtime proof?  
   **Hint:** Intent/mapping; requires handler/node/process evidence.
10. Does `NodeInfo.containerRuntimeVersion` indicate per-Pod gVisor/Kata usage?  
    **Hint:** No.
11. Why isn't Pod `Running` enough to prove proper VM sandbox execution?  
    **Hint:** Requires runtime handler/guest/VMM evidence, workload compatibility, and telemetry.
12. What three things must be separated when seeing `/dev/kvm`?  
    **Hint:** Path visibility, open permissions, and mapping to a host vs. virtual device.
13. Should IOCTLs on `/dev/kvm` be run in production to check permissions?  
    **Hint:** No; use configs/metadata and approved dedicated labs.
14. What do device plugins/CDI provide, and what do they not prove?  
    **Hint:** Device injection/allocation integration; they do not prove IOMMU/tenant isolation.
15. When host eBPF misses guest `openat`, state three hypotheses.  
    **Hint:** Guest/Sentry handling, sensor mapping, or event loss/filtering.
16. Which identifiers link app logs and host eBPF?  
    **Hint:** Pod UID, `imageID`, node, handler, guest/host PIDs with source labels, and timestamps.
17. What components make a coverage test PASS?  
    **Hint:** Test ID, confirmed action, expected/observed outcome, sensor health, and event attribution.
18. Does PSA Restricted automatically mandate a sandbox `runtimeClassName`?  
    **Hint:** No; organizations must add admission/CI policies.
19. How can a sandboxed Pod still leak host data?  
    **Hint:** `hostPath`/PVC/secret/device passthrough or overly broad IAM permissions.
20. Why re-test CNI and CSI after changing `RuntimeClass`?  
    **Hint:** Guest/virtual I/O integrations and policy enforcement can behave differently.
21. Does `emptyDir` data persist after a Pod is deleted?  
    **Hint:** No; it lasts only for the Pod's lifecycle.
22. When a syscall returns `EPERM`, should you switch to `Unconfined` immediately?  
    **Hint:** No; investigate with owners, inspect errno/policy/LSM, and test in a lab.
23. When a sandboxed Pod fails to schedule or start, which sources do you inspect?  
    **Hint:** Pod Events, RuntimeClass/handler, CRI, CNI/CSI, and node support.
24. When a device plugin injects a GPU, what extra review is needed?  
    **Hint:** Drivers, passthrough/mediated devices, IOMMU, IAM, and tenant isolation.
25. Why can't you pick the "best" sandbox from a single benchmark?  
    **Hint:** Threat models, environments, overhead, compatibility, and evidence differ.
26. Which fields must a valid sandbox exception include?  
    **Hint:** Workload identity, device/syscall, owner, approval, node scope, expiry, and compensating controls.
27. On a suspected guest attack, should you immediately delete the Pod and all VM artifacts?  
    **Hint:** Preserve evidence per IR while executing prioritized containment properly.
28. What conditions close out isolation acceptance?  
    **Hint:** Intent + runtime proof + syscall/device tests + telemetry coverage + residual risk decision.

## 31. References

**Kubernetes and Linux Isolation**

- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — Runtime handlers, scheduling, overhead.
- [Kubernetes — Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — Profile types, syscall filtering, and testing.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Seccomp, UID, Linux capabilities, and container security settings.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted, privileged, host namespaces.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, warn, and audit.
- [Kubernetes — Device Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/) — Extended resources and device allocation.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI enforcement and limits.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, CSI/PVC, and `hostPath`.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — Seccomp syscall filtering.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux capability model.
- [Linux proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — `CapEff`/`NoNewPrivs`/`Seccomp` fields.
- [strace Project](https://strace.io/) — Syscall tracing, environmental limits, and tooling.

**Sandboxes and OCI Runtimes**

- [gVisor Documentation](https://gvisor.dev/docs/) — Architecture, Sentry, runtimes/platforms, and observability.
- [gVisor Project](https://github.com/google/gvisor) — Source/releases, compatibility, and implementation notes.
- [Kata Containers Project](https://katacontainers.io/) — VM-based containers and runtime architecture.
- [Kata Containers GitHub](https://github.com/kata-containers/kata-containers) — Runtime releases/docs, supported hypervisors, and platform specifics.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Container runtime configs and Linux devices.
- [Container Device Interface](https://github.com/cncf-tags/container-device-interface) — Device injection specification.

**Monitoring and Platform Security**

- [Falco Documentation](https://falco.org/docs/) — Runtime security events and deployment considerations.
- [Cilium Documentation](https://docs.cilium.io/en/stable/) — eBPF/CNI observability (verify version support).
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth for clusters/Pods.

## 32. Summary and Applied Assignment

**Five questions to answer before marking a sandboxed workload acceptable:**

1. **What is the sandbox in this cluster?** Host-kernel container, user-space Sentry, or VM-backed guest? Which RuntimeClass/handler/version/node proves it?
2. **Where do syscalls go?** Which layer does an app's success or errno reflect, and which observer can confirm it?
3. **Which devices are truly provisioned?** Are `/dev` inventories, device plugins/CDI, guest/host mappings, privileges, and passthrough approved?
4. **How far do sensors see?** Have host eBPF, guest/Sentry tracing, Kubelet/CRI, CNI/CSI, and cloud IAM been tested for coverage and correlation?
5. **Who owns blind spots?** Are owners, compensating controls, exceptions/expiries, and containment/rollback runbooks in place when a layer is unobservable?

**Final exercise:** select an application processing synthetic inputs on a lab cluster with an approved RuntimeClass. Produce an assessment sheet containing the PodSpec, image digest, RuntimeClass/handler evidence, benign syscalls, read-only `/dev` inventory, a telemetry correlation test, a device-risk table, and a **PASS/FAIL/UNKNOWN/EXCEPTION** verdict per layer. Never run exploits, raw-device I/O, privileged Pods, or host-root tracing for this exercise.

**Key takeaway:** Sandboxing is **an additional execution and observation boundary**, not a slogan. **Syscall verification must specify the handling kernel/layer and measurement source; device verification must separate visible paths from access rights; observability verification must measure runtime-specific coverage and blind spots.** Conclude a setup is safe only with **valid configs, real handlers, benign tests, multi-layer evidence, and an accountable risk decision**.
