# The Role of eBPF in Observing Container Behavior

## Learning Objectives and Context

In the **`DEVSECOPS_CONTAINER_SECURITY`** module, container security does not stop at building minimal images, scanning for vulnerabilities, generating SBOMs, signing images, or configuring Pod Security. A workload with a valid image and compliant deployment configuration can still exhibit anomalous behavior **after it starts running**: an unexpected child process spawns, the application attempts to read a sensitive file, a new network connection opens, or a compromised service executes a sequence of operations that deviates from normal behavior. **Runtime monitoring** supplements configuration checks with evidence from actual execution behavior.

**eBPF (extended Berkeley Packet Filter)** is a Linux mechanism that allows programs verified by a *verifier* to be loaded and attached to kernel-supported extension points/hooks. In runtime observability, eBPF helps capture or aggregate signals such as **process execution, syscall context, file access, network activity, credentials/capabilities, and certain kernel events**. A user-space component then correlates events with **container ID, cgroup, Kubernetes Pod, namespace, workload, and node**, transforming them into logs, metrics, or alerts for DevSecOps and incident response.

**After completing this lesson, learners will be able to:**

1. Explain the role, architecture, and relative safety mechanisms of eBPF; distinguish it from user-space agents, auditd, application logs, and network packet capture.
2. Choose appropriate hooks: tracepoints, raw tracepoints, kprobes/kretprobes, fentry/fexit, uprobes/USDT, BPF LSM, and network/cgroup hooks.
3. Understand BPF programs, the verifier, BTF/CO-RE, BPF maps, ring buffers/perf buffers, loaders, the kernel/user-space boundary, and version dependencies.
4. Attribute node-level events to containers/Kubernetes Pods **accurately in time**; avoid confusing PID namespaces, cgroup IDs, Pod names, Pod UIDs, and container IDs.
5. Design behavior-based detections without treating a single syscall as proof of attack; evaluate false positives, false negatives, event drops, overhead, and telemetry integrity.
6. Build a safe pipeline for runtime monitoring without granting kernel access to ordinary applications; inspect agent capabilities and constraints in Kubernetes.
7. Practice on **synthetic data or authorized read-only metadata** with clear positive/negative cases and evidence; do not run exploits or modify eBPF in production.

> **Scope:** This lesson focuses on **observation** and **investigation**, not bypassing kernel protections or building offensive tools. eBPF can also support *enforcement* when using appropriate hooks and policies, but **collecting events does not mean automatically blocking behavior**. All data examples here are synthetic unless explicitly stated as read-only inspection commands.

## 1. Why Do We Need eBPF When We Already Have Container Logs, Scanners, and Kubernetes Events?

### 1.1. Security Layers Answer Different Questions

| Layer | Typical question | Typical evidence | What it cannot answer |
| --- | --- | --- | --- |
| Dockerfile/image scanning | What packages/CVEs/secrets are in the image before deploy? | Trivy/Grype findings, SBOM | Whether a process does anything anomalous after deploy |
| Signature/provenance | Which signer/build produced the image? | OCI digest, attestation, verified identity | Whether released code behaves properly at runtime |
| Kubernetes RBAC/PSA/NetworkPolicy | What permissions is the actor/Pod *configured* with? | RoleBinding, PodSpec, policy/admission logs | Whether privileges are abused or policy drift occurs on a node |
| App logs/traces | What requests/operations did the application record? | Request IDs, spans, application errors | Child processes, syscalls, or file operations outside app logging |
| Kubelet/CRI/container events | When was the Pod/container created, restarted, or terminated? | Pod statuses, events, container lifecycle | The sequence of exec/file/connect operations during execution |
| **eBPF-based runtime telemetry** | Which operations did the kernel observe, and from which process/cgroup? | Exec/file/network/credential events | Business intent, full payloads, or definitive proof of compromise |

eBPF **complements**, rather than replaces, the other layers. An alert that a process executed `/bin/sh` inside a container does not by itself prove RCE: it could be a legitimate initialization script. A vulnerability scan reporting a CVE does not prove that CVE is being exploited. Strong outcomes come from **cross-referencing policy/intended behavior + kernel reality + workload context + corroborating evidence**.

### 1.2. Why Not Rely Solely on Application Logging?

An app may not record every process exec, syscall, or network attempt; a compromised process can halt or forge application logs; third-party libraries inside the app can also generate activity invisible at the request layer. Node-level telemetry can capture some of this activity **without requiring instrumentation changes to every application**. However, kernel visibility still has blind spots, and an agent on the same node can be affected if the host itself is compromised.

### 1.3. Do Not Use eBPF to Replace Preventive Controls

PSS Restricted, least privilege, seccomp, AppArmor/SELinux, read-only filesystems, NetworkPolicy, admission image verification, and secrets management remain essential. eBPF supports behavior verification, detection, and forensics; enforcement can be applied via BPF LSM, cgroup hooks, or specialized products **if supported by the kernel and deployment**. Do not assume an observation-only kprobe program will deny a syscall.

### 1.4. DevSecOps Lifecycle Illustration

```mermaid
flowchart LR
    S[Source & threat model] --> B[Secure image build]
    B --> I[SBOM / CVE / signature]
    I --> A[Admission + workload policy]
    A --> R[Container running on node]
    R --> E[eBPF sensor at selected kernel hooks]
    E --> C[Event enrichment + filtering]
    C --> D[Detection + triage + audit]
    D --> F[Fix config/code/identity and regression tests]
    F --> S
```

## 2. How eBPF Works

### 2.1. eBPF Is Not "Running Arbitrary Root Commands in the Kernel"

An eBPF application typically has two parts: a **program in kernel context** checked by the verifier at load time, and a **loader/agent in user space** that sets up hooks, maps, policies, and exporters. The program can only use helpers/kfuncs, map operations, and capabilities permitted for its program type, kernel version, and privileges. The verifier checks memory access paths and many other constraints to block dangerous or invalid programs. Even so, the verifier is not a guarantee against kernel bugs; loading an eBPF program is a **privileged operation** that must be governed like an infrastructure security change.

### 2.2. Program Lifecycle

1. **Write/compile:** typically written in C/Clang or an appropriate framework to produce BPF bytecode/objects; Rust/Go can also be used via supported ecosystems.
2. **Load:** the user-space loader creates BPF maps and loads programs via the `bpf` syscall; the kernel verifier validates and may reject them.
3. **Attach:** attaches the program to the corresponding tracepoint/kprobe/fentry/LSM/cgroup/tc/XDP/... hook; *successful load* does not mean the program is attached.
4. **Execute:** when an event occurs at the hook, the kernel executes the BPF program within that hook's context and constraints.
5. **Communicate:** the program updates counters/maps or pushes records to a perf event buffer/ring buffer for user space to read.
6. **Enrich/export:** the user-space agent maps cgroup/process → Pod/container, normalizes fields, filters, redacts, and exports telemetry.
7. **Detach/cleanup:** releases links/maps per lifecycle and pinning; pinned BPF objects can outlive the loader process if managed that way.

```mermaid
flowchart TB
    subgraph Node["Linux worker node"]
      subgraph K["Kernel"]
        H[Tracepoint / kprobe / LSM / cgroup hook]
        P[Verified eBPF program]
        M[BPF maps / ringbuf / perf buffer]
        H --> P --> M
      end
      subgraph U["Trusted user-space agent"]
        L[Loader + BPF links]
        E[Reader / drop & health metrics]
        J[Process + cgroup + CRI + Pod metadata join]
        X[Normalize, redact, aggregate, export]
        L --> P
        M --> E --> J --> X
      end
    end
    X --> Q[Message queue / telemetry backend]
    Q --> T[Rules, risk context, alerts, IR]
```

### 2.3. What Are eBPF Maps Used For?

Maps are kernel-managed data structures that allow BPF programs to store state and exchange data with user space or other programs. Examples:

| Map or output | Purpose | Notes |
| --- | --- | --- |
| `BPF_MAP_TYPE_HASH` | Count by cgroup/pid/process key | Key lifecycle, cleanup, and memory caps |
| `BPF_MAP_TYPE_LRU_HASH` | Cache processes/flows with eviction | Eviction can drop context under heavy load |
| `BPF_MAP_TYPE_PERCPU_ARRAY` | Per-CPU counters to reduce contention | Reader must aggregate per-CPU values and handle resets |
| `BPF_MAP_TYPE_RINGBUF` | Pass event records kernel → user space | Reservation can fail; zero data loss is not guaranteed |
| `BPF_MAP_TYPE_PERF_EVENT_ARRAY` | Pass event samples via perf buffer path | Per-CPU behavior and cross-CPU event ordering require attention |
| Pinned map/link under bpffs | Persist objects independently of loader lifecycle | Pinning requires privileges, cleanup ownership, and avoiding stale objects |

A ring buffer **is not a durable event database**. The kernel can fail to write a record when the buffer is full, the agent may read slowly or go down, and queues/backends can drop records. You therefore need **loss counters/health metrics, backpressure handling, and policies for missing telemetry**.

### 2.4. BPF Ring Buffer vs. Perf Buffer

A BPF ring buffer typically uses a single shared buffer capable of receiving events from multiple CPUs, preserving record ordering **according to reservation order** on that ring; a perf buffer typically uses a per-CPU layout. However, the global ordering of **business actions** cannot be inferred simply from event arrival time: observation hooks, scheduling, reservation/commit, exporter buffering, network delivery, and timestamps all differ. Ring buffers can drop events when full; never equate `ringbuf == exactly-once`. When designing correlation, use **event timestamps/sources/sequences + process identity** and handle out-of-order delivery and loss.

### 2.5. BTF and CO-RE Reduce Build Dependencies but Do Not Eliminate Compatibility Checks

**BTF (BPF Type Format)** provides metadata about types/symbols useful to loaders, map/program inspection, and CO-RE. **CO-RE (Compile Once – Run Everywhere)** together with libbpf can automatically adjust kernel structure accesses based on the target kernel's BTF, reducing the need to compile separately for every kernel. However, this **does not mean every hook/helper/kfunc, program type, policy, or BPF LSM feature is available on every kernel/distribution**. Availability can depend on kernel version, compile config, BTF availability, container runtime, privileges, node architecture, LSM stack, and vendor backports. Verify via **feature probing** on authorized nodes.

### 2.6. Event Producers and Consumers Have Different Trust Levels

An eBPF program runs in kernel context with granted privileges; the user-space exporter may require Kubernetes API, CRI metadata, or filesystem node access. Telemetry data may contain **argv, binary paths, PIDs, CWD, network destinations, and sometimes sensitive content**. Therefore, producers, loaders, and sinks all need appropriate ACLs, release signatures, encryption, retention, auditing, and redaction. A telemetry pipeline must not become a central collection path for secrets from all containers.

## 3. Hook Types and Observable Signals

### 3.1. Tracepoints and Raw Tracepoints

Kernel tracepoints are defined at specific instrumentation sites, such as `sched:sched_process_exec` or `sched:sched_process_exit` on many Linux kernels. They are a favorable choice for process lifecycle because they offer a more structured trace event interface than relying on version-dependent function offsets. Raw tracepoints provide another way to attach with a different context. **Names, fields, and availability still must be verified on the running kernel**; never assume every distro enables the exact same tracepoints.

### 3.2. Kprobes/Kretprobes

Kprobes can attach to the entry of kernel functions, and kretprobes to return paths. They are useful when no suitable tracepoint exists, but **internal kernel function names and signatures can change across versions/optimizations**, and overhead/reliability must be tested. Never attach arbitrary kprobe instrumentation to a production hot path without benchmarking.

### 3.3. Fentry/Fexit

Fentry/fexit use tracing/BTF mechanisms on compatible kernels to instrument kernel function entry/exit, often with lower overhead than kprobes in many cases. They require matching kernel features/configs. Do not infer from a missing fentry event that the application never called the function: attachment may have failed, the function may not exist, or the program may have been rate-limited.

### 3.4. Uprobes and USDT

Uprobes observe functions in **userspace binaries/libraries**, while USDT are intentional probe points provided by applications/libraries. They can monitor runtime behavior (such as database client calls) without modifying app logs, but require understanding binary symbols, container mount namespaces, build IDs, ASLR, instrumentation overhead, and sensitive data exposure. Uprobes are not a default choice for every Pod; attaching to the exact binary/library version must be proven via a canary.

### 3.5. BPF LSM

`BPF_PROG_TYPE_LSM` hooks on kernels supporting BPF LSM can observe Linux Security Module decision points and, **when properly designed**, return deny decisions. This is an **enforcement capability**, distinct from an observation-only kprobe/tracepoint. Do not block file access or exec in production before understanding enforcement ordering, LSM stacking, failure modes, and rollback. Capturing a syscall entry event does not mean security checks have been bypassed.

### 3.6. Cgroup, Socket, and Networking Hooks

Cgroup hooks can attach policies or observe network behaviors of processes within cgroups when the program type is available; socket/sockops/sk_msg hooks observe or handle socket operations via their own mechanisms. TC (traffic control) and XDP process packets in the Linux networking datapath, commonly used for network observability/policy. **XDP/tc do not inherently know Kubernetes Pod names**; attributing them to workloads requires joining with cgroups/endpoints/Pod metadata. Do not equate packet visibility with application request visibility or TLS payload inspection.

### 3.7. Choosing a Hook Based on the Practical Question

| Runtime question | Usable hook/signal | Possible conclusion | What NOT to infer |
| --- | --- | --- | --- |
| Which process was executed? | `sched_process_exec`, exec-related tracing, process lifecycle sensors | Binary/UID/parent/time (depending on sensor) | "This is an attack" solely from process name |
| Did a process terminate? | `sched_process_exit`, exit events | Lifecycle/status per sensor | That it successfully sent data before exiting |
| Which file was attempted to be opened? | VFS/kprobe/fentry/LSM/file tracing | Attempt/path/inode/context | Successful read if only entry was seen |
| Which connection was attempted? | connect-related hook/cgroup/socket signals | Address/port/UID/CGID/attempt | That the TLS request to the server succeeded |
| What network traffic was sent/received? | tc/XDP/socket telemetry, flow maps | Direction/bytes/flows per hook | That HTTP/gRPC inside TLS was decrypted |
| What capabilities does a process have? | Credentials/capabilities hooks or enrichment | Changes/observed sets if captured | That every kernel operation is permitted |
| Did a security policy deny an action? | LSM/audit/seccomp status/return results if properly captured | Outcome of that specific control | That the entire system is perfectly protected |
| Which Pod owns the event? | Cgroup ID + CRI/K8s inventory + process identity | Pod/container mapping with confidence | Same numeric PID = same process |

### 3.8. Warning About "Monitoring Every Syscall"

Tracing every syscall across every Pod can generate massive event volumes, CPU overhead, buffer pressure, exposed arguments/file paths, and high false positives. Prioritize **high-value event classes** such as exec/exit, scoped file/credential access, TCP connect/flows, privilege/namespace transitions, and policy denials; apply intentional sampling/aggregation/filters. Sampling helps scale but creates blind spots; coverage must be explicitly declared.

## 4. From Kernel Events to Pods/Containers: The Attribution Problem

### 4.1. The Kernel Sees Processes/Cgroups, Not "Team Payments"

The kernel knows about `task_struct`, PID/TGID, namespaces, cgroups, file descriptors, sockets, and credentials. **Kubernetes Pods, (API) namespaces, Deployments, and ServiceAccounts are external metadata** managed by kubelet/CRI/Kubernetes API. Therefore, a good sensor requires an independent *enrichment* step that joins kernel events with container/workload context at the exact right time.

```mermaid
flowchart LR
    E[eBPF event: PID/TGID, cgroup, time, hook] --> J[Identity resolver]
    C[CRI/container metadata: container ID, sandbox ID] --> J
    K[Kubernetes API cache: Pod UID, namespace, ownerRefs] --> J
    J --> R[Enriched event: node, Pod UID, container ID, process identity]
    R --> D[Detector / incident correlation]
```

### 4.2. Cgroup ID Is an Important Signal, Not a Pod UID

Every process belongs to cgroups in the host hierarchy. Many sensors use cgroup ID or cgroup path to classify workloads and join them with CRI/Pod metadata. With **cgroups v2**, `bpf_get_current_cgroup_id()` can provide a suitable cgroup identifier in supported hooks/contexts; with v1, runtime/path/layout and helper support may differ. **Do not treat cgroup ID as Pod UID**. One Pod can contain multiple containers/processes/cgroups; cgroup structures are created by systemd/cgroupfs/CRI and can change after restarts/upgrades.

### 4.3. Why Is PID an Insufficient Key?

PIDs are allocated within PID namespaces. PID `1` inside a container is not necessarily host PID `1`. Host PIDs can be reused after a process exits. If you only store `pid=1234`, an exec event today can be misjoined with a different process tomorrow. Combine **node identity, process start time/exec ID, PID namespace, cgroup ID, and container identity**. Some sensors emit an `exec_id` to link process lifecycles; do not assume every vendor uses the same schema.

### 4.4. Pod Names Can Be Reused; Pod UID Is the Stable Instance Identity

A Deployment can create a new `invoice-api-...` Pod after a rollout; identical labels or old names do not prove the same Pod instance. Once a Pod is deleted, its name can be reused. For forensics, store **cluster ID + node + Kubernetes namespace + Pod UID + container ID + observed timestamp**, along with `ownerReferences`/workload revision. Container restarts also generate new container IDs, sometimes within the same Pod UID.

### 4.5. Runtime Joins Can Fail Under Normal Conditions

- Events arrive before Pod metadata has synced into the agent cache.
- A very short-lived Pod exits and is deleted before the informer observes or enriches it.
- CRI endpoint/runtime changes, container ID mappings are missing, or metadata read permissions are restricted.
- Agent restarts, map/cache evictions occur, or clocks between node and backend drift.
- A host process does not belong to any container; `hostNetwork`/privileged agents use cgroups differently from app Pods.
- The Kubernetes API is unreachable or labels/`ownerRefs` changed after the event.
- Pods are migrated/nodes drained, or the event exporter experiences intermittent connectivity.

Consequently, the pipeline should support **deferred enrichment** with TTL/historical mappings and explicit `unresolved`, `host_process`, and `ambiguous` states rather than blindly assigning events to the `default` namespace. Unmapped events can be especially critical during incidents; never drop them wholesale simply because Pod metadata is missing.

### 4.6. Distinguishing User-Space vs. Kernel-Space Attribution

Filtering events by cgroup inside a BPF program reduces volume and latency, but requires keeping cgroup ID maps accurately updated during Pod churn. Enrichment in user space is more flexible for Pod UID/labels, but can receive events late, hit races, or use stale mappings. Typically, systems combine **kernel prefiltering on trusted IDs + user-space historical metadata joins + explicit unknown states**, and verify event coverage under rapid Pod churn.

### 4.7. Kubernetes API Permissions for the Agent

A DaemonSet agent may need `get`/`list`/`watch` on Pods/Nodes or CRI metadata access to enrich events. Grant **read-only scoped RBAC** matching the product and partitioning (some agents require cluster-wide watches). Never grant `get secrets`, `pods/exec`, or `cluster-admin` if only Pod names and owner labels are needed. Review `hostPath`/CRI socket access when used by the agent and treat it as a **high-trust infrastructure exception**, never granted to app workloads.

### 4.8. Normalized Event Sample: SYNTHETIC Data

The example below is a **self-defined educational schema, not raw output from Tetragon, Falco, Tracee, or Cilium**. We intentionally omit arguments and sensitive payloads.

```json
{
  "schema": "org.example.runtime.event/v1",
  "event_id": "evt-001",
  "observed_at": "2026-12-14T05:00:01.200Z",
  "source": {
    "sensor": "ebpf-node-agent",
    "node": "sandbox-worker-01",
    "hook": "process_exec",
    "kernel_ts_ns": 90421200000
  },
  "process": {
    "host_pid": 4268,
    "start_time_ns": 90421100000,
    "uid": 10001,
    "binary": "/usr/bin/worker",
    "parent_exec_id": "proc-init-001"
  },
  "container": {
    "id": "demo-container-id-001",
    "cgroup_id": "cg-001",
    "pod_uid": "demo-pod-uid-001",
    "namespace": "payments-lab",
    "pod": "invoice-worker"
  },
  "outcome": "OBSERVED",
  "attribution": {
    "status": "RESOLVED",
    "method": "cgroup_and_runtime_join"
  }
}
```

All IDs and timestamps above are **synthetic**. Never populate `pod_uid` with a self-generated hash in real systems; use the real UID obtained from an authorized Kubernetes API source and record evidence provenance. Here, `kernel_ts_ns` illustrates a sensor monotonic clock, not a shared wall clock; converters must handle clock sources properly.

## 5. Correctly Interpreting Runtime Event Contents

### 5.1. Syscall Entry vs. Syscall Completion

A hook at the entry of `openat()` observes an **attempt to open a file**, without knowing yet whether the syscall succeeded or returned `EACCES`/`ENOENT`. A return hook or LSM/audit outcome can help distinguish these, depending on implementation. If a detector only has `open_attempt`, the alert must state "process attempted to access," not "process read secret." Proving data exfiltration requires additional outcome, byte-count, flow, and backend evidence.

### 5.2. Path Resolution Has Many Pitfalls

A file path can be relative to CWD/`dirfd`, a symlink, hardlink, mount namespace, overlayfs, or renamed directories. An `openat(dirfd, "token.txt")` event does not yield a full host canonical path without resolution context. eBPF sensors can instrument VFS/dentry hooks, yet path output still involves tradeoffs around races, renames, access modes, truncation, and permissions. Do not build sensitive-file detections simply by matching string-contains `"secret"` and claiming all access is detected.

### 5.3. Process Exec Does Not Equal Command Success

An exec event indicates a process image was loaded according to hook semantics. It **does not prove** the command completed, requests were sent, or files were modified. Combine exec, file, connect, exit, app logs, and controls like seccomp/LSM denials. Binary names can be changed, `PATH` can vary, or executables can reside on overlay mounts; hashes/digests/inodes improve confidence if supported by the sensor.

### 5.4. Network Connect Attempt vs. Data Actually Transferred

`connect()` can return `EINPROGRESS` (non-blocking sockets) or fail; some applications use multiple connection attempts, DNS, proxies, sidecars, and connection pooling. `connect_exit=0` still does not prove TLS handshake or HTTP authorization succeeded. To determine whether data left the cluster, combine **flow counters, network policy logs, egress proxies, and DNS/TLS metadata** with privacy controls. eBPF does not decrypt TLS payloads by default.

### 5.5. Kernel Timestamps and Wall-Clock Time

Events may record a kernel monotonic timestamp (often uptime/boottime-based) before the exporter adds a wall-clock observed time. When merging across nodes, know the clock source/sync status, event order, exporter latency, and queue offsets. A backend receive timestamp must never be treated as the exact time a syscall occurred. In IR, store **event_time + ingest_time + node/boot ID + monotonic source** if provided by the sensor.

### 5.6. Sensitive Data in `argv`, `env`, Paths, and Network Metadata

Arguments can contain tokens/passwords; environment variables frequently hold secrets; paths can contain usernames or tenant IDs; network destinations can carry business context. Never enable cluster-wide `env` capture by default just for "richer data." Use **field allowlists, intentional hashing/truncation/redaction, per-tenant access controls, appropriately short retention, and auditing**. Keep enough context for security use cases without turning telemetry into a second copy of your secrets.

### 5.7. Concluding "Anomalous Behavior" Requires Baseline and Context

`/bin/sh` is normal in an init script, a DNS query to a registry is normal in certain agents, and a root process may be an approved node agent. Detectors should rely on **workload identity, lifecycle phase, expected process tree, image provenance, policies, namespace, service owner, change windows, and event history**. Never hardcode "every shell == compromise."

## 6. Container Security Observability Use Cases

### 6.1. Detecting Unexpected Process Execution

The `invoice-api` workload is designed to run a single server process and never spawn CLI tools after startup. eBPF exec events may report a child process `/bin/sh` or an off-allowlist binary. This is a **finding for triage**: it could be legitimate debugging, a healthcheck, a migration, or a sign of RCE. Combine parent process, Pod UID, image digest, approved deployment revision, admission changes, and redacted `argv`; never automatically kill a Pod solely over one shell event.

### 6.2. Process Ancestry and Privilege Changes

An unusual parent→child process chain, UID/capability change, or unexpected namespace membership can help detect privilege misuse. However, actual kernel capabilities and eBPF sensor fields differ; verify **which hook emitted which fields**. An alert on `uid=0` does not prove a process escaped its container. Compare process UIDs across container/user namespaces vs. host identity, sandbox trust level, and `PodSpec.securityContext`.

### 6.3. Sensitive File Access

Observing attempts against organization-defined sensitive paths (such as mounted credential directories) can help spot apps trying to reach secrets outside their intended duties. **Never mount or read real secrets just to trigger an alert**. Labs use a synthetic `/tmp/security-lab-public.txt`; in production, rules need kernel path semantics, outcome/return codes, and per-tenant privacy. An app authorized to read a mounted secret may also read it legitimately; alerts must consider ownership and expected access.

### 6.4. Network Egress Outside Allowlist

A process in an invoicing Pod suddenly attempting to connect to a destination outside its authorized egress list may indicate misconfiguration or an exfiltration attempt. eBPF network hooks add process/cgroup context to flows; CNI/Hubble/NetworkPolicy logs provide policy verdicts; DNS/proxies attach domain/HTTP metadata when appropriate. If NetworkPolicy blocked the connection, conclude "**attempt blocked**" rather than "**exfiltrated**."

### 6.5. Investigating Container Runtime/Host Access

If a Pod has a `hostPath` socket or privileged namespace access, eBPF signals can help inspect process/file/network operations around an anomalous timestamp. Still, **container root does not automatically equal host root**, and an open-socket event is insufficient to prove an admin API call succeeded. You need the PodSpec, runtime permissions, host audit logs, container ID/UID, node credentials, and IR evidence; never run host exploits to test this.

### 6.6. Combining Seccomp/LSM Denials with eBPF Telemetry

Some agents/hooks can observe LSM decision points or syscall outcomes; seccomp has log/audit actions depending on profile/kernel. Use these sources to locate rules breaking apps or unexpected attempts. **An observation-only BPF tracepoint cannot confirm that it itself enforced a deny**; distinguish detector actions, admission denials, network policy denials, and Linux LSM/seccomp enforcement events.

### 6.7. File Integrity and Persistence Signals

File modifications in a container's writable layer, mount configuration, or executable paths can be anomalous, though not every write is malicious. Runtime observability can complement an **integrity baseline** built from image digests and expected writable directories. eBPF events reveal only part of filesystem operations; use FIM/IMA/logs/audit/backend evidence if you need to prove content modification or integrity compromise.

### 6.8. Questions eBPF Alone Cannot Answer

| Question | Why eBPF events are insufficient | Supplemental sources |
| --- | --- | --- |
| Was a specific CVE exploited? | Exec/connect patterns do not confirm the exploit chain | App evidence, threat intel, kernel logs, forensics |
| Was a Secret actually stolen? | File-open attempt differs from data read/exfil | Access outcome, bytes/flows, vault audit, destination logs |
| Was the HTTP request authorized? | Kernel sockets do not understand business authz | App gateway/API logs, identity policy |
| Did a process escape the container? | Host PID/capabilities need namespace/LSM context | Node runtime/CRI/IR artifacts |
| Does an absent event mean the behavior never happened? | Hook coverage, drops, agent gaps | Health/loss metrics, alternate telemetry |
| Does a clean runtime Pod mean a CVE-free image? | Runtime observation does not replace inventory | SBOM, Trivy/Grype, CI verification |
| Can logs serve as legal forensic evidence? | Provenance/tamper/clock/retention not yet established | Signed evidence chain, audit retention, IR process |

## 7. Building a Reliable eBPF Observability Pipeline

### 7.1. Dividing Responsibilities Properly Between Kernel and User Space

In the kernel, eBPF programs should do **short, bounded, safe, inexpensive** work: collect required fields, filter by cgroup or reviewed rules, update counters/maps, and emit bounded event records. Do not try to put full Kubernetes label correlation or complex SIEM logic inside a BPF program. The user-space agent handles **reading buffers, enriching Pod/CRI metadata, schema normalization, redaction, backpressure, sampling, batching, retries, and export**.

### 7.2. Pipeline Stages and Failure Modes

| Stage | Input | Output | Typical failure mode |
| --- | --- | --- | --- |
| Hook attachment | Kernel feature/config + approved program | Program active on node | Attach error, unsupported hook, agent restart |
| Kernel producer | Process/file/network action | BPF map/buffer record | Verifier rejection, filter mismatch, buffer reservation failure |
| Buffer transport | Records in kernel | User-space samples | Ring full, perf lost, consumer lag |
| Identity resolution | PID/cgroup/container/CRI/K8s | Pod UID/namespace/owner | Pod deleted, stale cache, host process, API outage |
| Normalization | Vendor fields/timestamps | Stable event schema | Parser incompatibility, missing/renamed fields |
| Privacy controls | Raw event | Redacted/minimized event | Leaked argv/env/path, accidental raw logging |
| Export | Batch/stream | Queue/storage | Network outage, disk full, backpressure, retries |
| Detection | Enriched events + policies | Alert/finding | False positive, missing context, late events |
| Incident response | Alerts + related evidence | Scoped decision | Wrong attribution, stale evidence, lost timeline |

Critically: **"sensor healthy" must be proven across multiple layers**, not just by DaemonSet Pods being `Running`. A kernel program can fail to attach while the Pod stays Running; the exporter can connect while parsers drop records; the detector can run without receiving required fields.

### 7.3. Sample Envelope for Events and Health

```json
{
  "schema": "org.example.runtime.envelope/v1",
  "cluster_id": "sandbox-cluster",
  "node": "sandbox-worker-01",
  "sensor_id": "sensor-01",
  "sensor_version": "example-1.0",
  "policy_revision": "rule-set-demo-01",
  "event_id": "evt-002",
  "event_type": "file_open_attempt",
  "event_time": "2026-12-14T05:00:02.100Z",
  "ingest_time": "2026-12-14T05:00:02.180Z",
  "process_exec_id": "proc-002",
  "pod_uid": "demo-pod-uid-001",
  "container_id": "demo-container-id-001",
  "attribution_status": "RESOLVED",
  "outcome": "ATTEMPT_ONLY",
  "redaction": "ARGV_OMITTED"
}
```

This is a **self-defined envelope**, not a mandatory field set for every agent. In practice, use schema versioning, unique event IDs, time sources, node boot identities, and data classification so downstream consumers do not confuse retried events. `outcome=ATTEMPT_ONLY` is an interpretation derived from the hook type, not a label automatically supplied by the kernel.

### 7.4. Idempotency, Ordering, and Duplicate Events

An exporter with `at-least-once` retries can produce duplicates; a partially failed batch can be resent. If deduplicating by `event_id`, IDs must be sufficiently stable and unique per **node/sensor boot/sequence** or product-provided mechanism. Never infer process execution order from backend arrival order. Correlation windows should tolerate out-of-order delivery and late enrichment; testing "process exit arrives before exec" is valid when data traverses multiple queues.

### 7.5. Ring Buffers and Lost-Event Accounting

When a ring buffer runs out of space, `reserve` can fail; kernel producers must never block/hang the node waiting for consumers. Perf buffers typically have separate counters/callbacks for lost events. Agent configuration should measure `events_emitted`, `ring_reserve_failures`, `perf_lost_events`, `userspace_queue_drops`, `export_retries`, `export_drops`, `correlation_unresolved`, and latency. Never roll everything into `lost=0` if any layer lacks a metric.

### 7.6. Metrics Should Have Controlled Per-Node/Per-Policy Dimensions

Sample metric catalog:

| Metric (suggested name) | Meaning | Action if abnormal |
| --- | --- | --- |
| `runtime_sensor_programs_expected` | Expected number of attached programs | Verify applied policy/kernel profile |
| `runtime_sensor_programs_attached` | Actually attached programs | Investigate errors if lower than expected |
| `runtime_events_observed_total` | Events counted by producer/exporter per scope | Check liveness with a known benign workload |
| `runtime_ringbuf_reservation_failed_total` | Buffer reservation failures | Increase capacity/reduce cardinality/hook load appropriately |
| `runtime_export_dropped_total` | Events that could not be exported | Check queue/storage/network/backpressure |
| `runtime_k8s_attribution_unknown_total` | Events not mapped to Pod/container | Check CRI/API sync/cache/mapping lag |
| `runtime_export_lag_seconds` | Delay from event to sink | SLO alert triage latency |
| `runtime_agent_restart_total` | Agent restarts | Check OOM, privileges, kernel compatibility |
| `runtime_policy_revision_info` | Active policy per node/sensor | Detect drift and canary mismatches |

These metric names are **suggestions**, not official names from Tetragon/Falco/Cilium. Label cardinality must be managed: do not attach full Pod UIDs, PIDs, filenames, or socket destinations to every Prometheus time series; use event logs for high-cardinality fields.

### 7.7. Sample SLO for Runtime Security Telemetry

SLOs must separate **sensor availability** from **event completeness**. For instance, an organization might define `95% event delivery < 10s` on a lab test workload and `100% of nodes have sensors attached to eligible hooks`. These thresholds must be grounded in performance benchmarks for the specific cluster/features, not assumed as built-in guarantees of eBPF. In production, real thresholds depend on threat model, audit regulations, data volumes, CNI/runtime, and response staffing.

### 7.8. When the Pipeline Fails, Avoid Silent Fail-Open in Reporting

If hooks fail to attach, buffer drops exceed threshold, the Pod metadata cache goes offline, or the export queue backs up, report `DEGRADED`/`INCONCLUSIVE` for that scope. A dashboard showing "0 malicious events" while the sensor is dead is not a clean bill of health. For high-risk use cases, release gates may temporarily hold new workloads or add compensating controls per runbook; never automatically delete workloads solely because monitoring errored without an approved operational procedure.

## 8. Securing the eBPF Runtime Sensor and Kubernetes DaemonSet Itself

### 8.1. Node-Level Agents Have a Large Blast Radius

An eBPF DaemonSet may need privileges to load/attach BPF programs, read kernel trace information, access cgroup/bpffs, container runtime metadata, or API Pod metadata. In some deployments, the agent runs as a `privileged` container with `hostPath`; in others, it can run with a narrower capability set supported by the kernel and toolchain. **There is no single capability set valid for every vendor, kernel, and version**. Rely on vendor documentation and test in a hardened sandbox.

### 8.2. Capabilities and eBPF Loading Privileges

On some modern Linux kernels, capabilities such as `CAP_BPF`, `CAP_PERFMON`, and `CAP_NET_ADMIN` govern different groups of operations; older kernels/daemon setups may require `CAP_SYS_ADMIN`. Requirements also depend on `perf_event_paranoid`, unprivileged BPF policy, LSM/lockdown, kernel config, and program/attach type. **Never recommend "just adding CAP_BPF is enough"**: some hooks require additional rights, some kfuncs are gated by `CAP_PERFMON`/`CAP_SYS_ADMIN`, and Pod Security Restricted does not permit adding these capabilities arbitrarily. Any exceptions required by the agent must live in a **dedicated infrastructure namespace/process**.

### 8.3. Node-Level Mounts Requiring Review

| Mount/source | Why an agent might request it | Risk |
| --- | --- | --- |
| bpffs `/sys/fs/bpf` | BPF map/link pinning, introspection | Stale objects/permissions and unintended sharing |
| tracefs/debugfs paths | Tracepoint discovery or debugging | Kernel-level metadata/instrumentation surface |
| cgroup filesystem | Cgroup→container identification | Node process layout/topology exposure |
| host `/proc` | Process metadata or cgroup mapping | Can expose host processes/argv/environment |
| CRI/container runtime socket | Container ID/image metadata/namespace mapping | Admin-level runtime API exposure if socket rights are broad |
| Kubernetes API token | Pod/Node namespace metadata join | Cluster-wide metadata privacy and RBAC scope |

**Never mount the Docker/containerd/CRI socket into an application Pod just to run a collector**. A protected node agent may require it per product design; when it does, inspect the exact socket source, mode, permissions, and identity. `readOnly: true` on a socket mount **does not restrict API methods** and must not be treated as a sufficient safeguard.

### 8.4. Kubernetes Security Policies and Exceptions

PSS Restricted/Baseline blocks many host access configurations and capabilities; some eBPF node agents do not satisfy those levels. Design by these principles:

1. **Application namespaces:** keep `enforce=restricted` (or approved baseline), forbid `privileged`/`hostPID`/`hostPath`.
2. **Platform agent namespace:** dedicated namespace with specific controls/exceptions, never shared with app teams.
3. **RBAC:** only platform CI/GitOps identities can modify DaemonSets, BPF policies, namespace labels, or exemptions.
4. **Image trust:** immutable OCI digest, approved signer/provenance/SBOM/scans.
5. **Node scope:** owned selectors/affinity/tolerations so the agent does not spread onto out-of-scope nodes.
6. **Monitoring:** health metrics, changes in loaded programs/maps, policy revisions, export activity, and anomaly alerts.
7. **Lifecycle:** exception ID, expiry, post-upgrade re-review, rollback/uninstall plan, and cleanup of pinned objects.

### 8.5. Sample Exception Review Contract (Not an Applicable DaemonSet)

```yaml
# SECURITY REVIEW CONTRACT - not a Kubernetes manifest.
exception_id: RUNTIME-EBPF-AGENT-001
namespace: platform-runtime-observability
controller: daemonset/approved-ebpf-agent
owner: platform-security
approved_image_digest: REPLACE_WITH_SIGNED_DIGEST
kernel_versions_tested: NOT_VERIFIED
cgroup_mode_tested: NOT_VERIFIED
required_bpf_hooks:
  - process_exec
  - process_exit
required_capabilities: TO_BE_VALIDATED_WITH_VENDOR
host_mounts: TO_BE_REVIEWED
cri_socket_access: NOT_APPROVED
kubernetes_rbac: READ_ONLY_MINIMUM
node_pool: APPROVED_LINUX_NODES
exporter_destination: APPROVED_TLS_ENDPOINT
privacy_redaction_policy: REQUIRED
loss_and_health_metrics: REQUIRED
psa_exception_owner: platform-security
approver: NOT_ASSIGNED
expires_at: REPLACE_WITH_APPROVED_DATE
validation_status: NOT_RUN
```

Do not replace `NOT_VERIFIED` with `PASS` solely because the agent Pod is `Running`. In multi-tenant clusters, the agent can observe metadata across different Pods; query permissions and tenant-specific sinks must be strictly controlled.

### 8.6. The Kernel Verifier Does Not Replace Security Operations

The verifier rejects invalid programs according to the kernel's rules, but **does not verify the source code signer or business policy**. A memory-safe eBPF program can still collect sensitive data unintentionally or cause high overhead. Never load arbitrary BPF objects from untrusted pull requests; if CI needs to test a loader, run it inside an **isolated kernel VM/sandbox with proper authorization**, not on workstations or production clusters.

### 8.7. Privileges Stem from Observability Needs and Must Not Spill into App Pods

Avoid the anti-pattern "give every application Pod `CAP_BPF`/`privileged` to attach its own kprobes." That multiplies kernel exposure across every workload. Prefer **a few centrally managed, node-level trusted collectors**, leaving apps to emit logs/metadata with minimal privilege. Some products offer unprivileged/sidecar modes depending on features, but their capabilities and limitations must be verified rather than assumed.

## 9. Reliability, Performance, and Observability Limits

### 9.1. Overhead Comes from Hook Frequency, Logic, and Export

A kprobe on a hot function called millions of times per second has a vastly different cost than a rarer process-exec tracepoint. Contributing factors include BPF program complexity, map lookups, ring buffer contention, captured payload size, symbol/path resolution, user-space enrichment, K8s API watches, serialization, queue I/O, and remote export. There is no universal "< 1% CPU" guarantee for eBPF across all sensors, hooks, and workloads.

### 9.2. Controlled Before/After Benchmarking Plan

When approved by the platform team on a **sandbox node pool**, compare the same workload/traffic profile:

- Baseline without sensor vs. canary with sensor enabled, on identical node/kernel/CRI/config.
- Application latency p50/p95/p99, CPU/memory, scheduler latency, system CPU, and disk I/O.
- Event rate, drops/losses, exporter lag, cache misses, and ring occupancy.
- Pod startup/restarts, kubelet/CRI health, CNI/CSI behavior, and node pressure.
- Policy/hook versions; enable one hook group at a time to isolate overhead.

Record **expected vs. observed**, test duration/sample size, and confounding variables. A 10-request test cannot prove stable overhead under peak traffic.

### 9.3. Sampling and In-Kernel Filtering Reduce Cost but Create Blind Spots

Filtering events by namespace/cgroup/process or frequency sampling helps control volume. However, if filter updates lag, Pods are short-lived, or attacks use other processes, detectors can miss activity. Separate **high-completeness security-critical detections** from statistical metrics that tolerate sampling. Explicitly report `sample_rate`, policy revision, excluded workloads, unknown attribution, and loss counters.

### 9.4. Metadata Caches and High-Cardinality Risks

Clusters with high ephemeral Job/Pod churn stress caches. Caching by Pod name rather than UID misattributes events; truncating container IDs too aggressively causes collisions. Exporting per-PID or per-path labels to Prometheus explodes cardinality. Solution: **stable IDs, TTL/historical joins, metric-instrumented LRUs, scoped event storage, and aggregated metrics**.

### 9.5. Kernel / Distro / OS Coverage Limits

This discussion of eBPF primarily covers **Linux container workloads**. Windows containers do not share the Linux eBPF tracepoint/cgroup model; Linux nodes also vary by kernel version/backports, BTF, `CONFIG_BPF`, BPF LSM, lockdown, CNI/CRI, and sandboxed runtimes. A program working on Ubuntu kernel A is not guaranteed to work on Amazon Linux/RHEL kernel B even with similar version numbers; use **feature probes + compatibility matrices** rather than guessing from version strings.

### 9.6. Sandboxed Runtimes and Virtualization

With gVisor/Kata/VM-based isolation, the host kernel may see far fewer details of guest processes/syscalls, or only hypervisor/runtime interfaces. A host eBPF sensor may miss guest processes; a guest-side sensor carries separate trust and cost tradeoffs. Never report coverage PASS for sandboxed workloads unless the sensor was verified in that runtime mode. Inspect telemetry on both **host and guest sides** when required by your threat model.

### 9.7. Compromised Agents and Tamper Resistance

If an attacker gains high node/kernel privileges, they can tamper with the exporter, disable the agent, alter maps/links if permitted, or cut the network sink. eBPF **is not automatically immutable evidence**. Reinforce with immutable/signed releases, restricted RBAC, remote append-only evidence retention, heartbeats, node attestation where available, alerts on missing sensors, and alternate telemetry such as API audit/kubelet/cloud logs.

### 9.8. You Cannot "Observe Everything"

Common blind spots: missing hooks, lost events, unattached kernel/user-space probes, rate limits, high churn, namespace mapping races, TLS traffic, out-of-band device access, kernel-bypass datapaths, new runtimes, host compromise, or coverage disabled during rollouts. Always publish **scope/limitations**. "No malicious events" only means **within the verified hooks, period, and quality bounds, no rule matches were observed**.

## 10. Designing Behavior-Based Detection Rules

### 10.1. Define Per-Workload Baselines Before Enabling Alerts

Synthetic example: container `invoice-api` runs only `/usr/local/bin/invoice-api`, writes temporary files to `/tmp`, and connects to an approved database and audit gateway. Unlike a CI runner Pod that uses shells, `invoice-api` spawning a shell during **steady-state** is suspicious. Yet baselines also depend on healthchecks, migrations, scheduled backups, debug approvals, and release versions. Never apply a single shared allowlist to every container in the cluster.

### 10.2. A Rule Detects an Anomaly, Not Confirmed Intrusion

```yaml
# PSEUDO POLICY - self-defined; NOT a Falco/Tetragon/Cilium CRD.
rule_id: RUNTIME-EXEC-INVOICE-001
scope:
  cluster: sandbox-cluster
  kubernetes_namespace: payments-lab
  workload: invoice-api
  phase: steady_state
signal:
  event_type: process_exec
  binary_not_in_allowlist:
    - /usr/local/bin/invoice-api
conditions:
  require_attribution: RESOLVED
  require_known_running_container: true
  suppress_during_approved_debug_window: true
response:
  severity: REVIEW
  action: ALERT_ONLY
  include_evidence:
    - event_id
    - event_time
    - node
    - pod_uid
    - container_id
    - process_exec_id
    - binary
    - policy_revision
owner: team-payments
```

Do not deploy this pseudo rule to configure production policies. In real detectors, fields and types must match the product schema and have regression tests. Events with `attribution=UNKNOWN` need a separate review path; never silently drop them just because they do not match a tenant. `ALERT_ONLY` does not kill processes or quarantine Pods.

### 10.3. Distinguishing Signals from Enforcement

| Observed signal | What you can say | What NOT to say |
| --- | --- | --- |
| Unexpected exec | Anomalous process observed in Pod X | Confirmed RCE |
| File open attempt | Process attempted to open path Y | Secret Y was read or exfiltrated |
| Connect attempt to unfamiliar IP | Attempt to open a connection outside allowlist | Data left the cluster |
| NetworkPolicy deny record | CNI blocked that flow per record | No other egress paths exist |
| BPF LSM denial with return result | Operation denied at the monitored hook | The entire system is completely protected |
| Exec + exit | Process started/exited with captured status | Process had no impact before exiting |

### 10.4. Multi-Signal Correlation Rules

Severity can increase when the same process/cgroup/Pod UID shows **unexpected exec + sensitive file access attempt + unapproved network connect** within a time window. Do not merge events from two containers just because they share an `app` label. Join using **node + Pod UID + container ID + process exec identity + timestamps**, and record missing-data status. A detector lacking network hook visibility cannot conclude a process made no network calls.

### 10.5. Risk Scoring and Owner Context

Severity rises if the Pod has `privileged`/`hostPath`, broad cloud IAM, regulated data, failing image provenance, or resides on a shared multi-tenant node. Severity can drop if the activity occurs inside an approved maintenance/debug window with a TTL, signed image, and owner confirmation. **Exceptions are not permanent filters**; they require an approver, expiry, and audit trail.

### 10.6. Detection Engineering Lifecycle

1. Write a specific threat hypothesis and expected workload behavior.
2. Select event types/hooks **capable of testing** that hypothesis.
3. Verify kernel/agent support, attribution, privacy, event volume, and loss budgets.
4. Write positive/negative fixtures with expected decisions.
5. Run a canary in a sandbox; benchmark overhead and false positives.
6. Enable alert-only first and tune the baseline with app/security owners.
7. Connect IR runbooks, expiring suppressions, and health/loss monitoring.
8. Re-test whenever images, Pod templates, runtimes, agents, or policies change.

### 10.7. Never Auto-Block Based on an Ambiguous Event

Wrongly killing a process or quarantining a Pod can cause an outage. If prevention is chosen, separate **observation rules** from **enforcement rules** with distinct versioning, approvals, rollback, and SRE on-call alignment. The labs in this lesson **only produce findings on synthetic data**; they do not load BPF programs or alter the kernel.

## 11. Pseudocode: From Exec Tracepoint to Ring Buffer

### 11.1. Purpose and Safety

Below is **C-like pseudocode**, not a complete libbpf program, and it **cannot be copied to compile/load**. Real code requires headers, BTF, exact tracepoint structs and kernel-compatible helpers, map layouts, verifier/loader setup, privileges, and sandbox testing. Do not load BPF programs from this lesson onto a cluster.

```c
// PSEUDOCODE ONLY: not compilable code.
struct exec_event {
    u64 timestamp_ns;
    u64 cgroup_id;
    u32 host_tgid;
    char comm[16];
};

map events = BPF_RINGBUF(power_of_two_bytes);

on_tracepoint("sched:sched_process_exec") {
    event = ringbuf_reserve(events, sizeof(exec_event));
    if (event == NULL) {
        counters.ringbuf_reservation_failures += 1;
        return;
    }
    event.timestamp_ns = monotonic_kernel_clock();
    event.cgroup_id = current_cgroup_id_if_supported();
    event.host_tgid = current_thread_group_id();
    event.comm = bounded_current_comm();
    ringbuf_submit(event);
}
```

Functions like `monotonic_kernel_clock`, `ringbuf_reserve`, and struct names above are pedagogical notation, **not exact BPF helper APIs**. The example intentionally omits `argv` and `environment` to reduce sensitive data exposure.

### 11.2. What Does the User-Space Consumer Do?

```text
for each received event:
  validate record length, event type, schema and source clock
  find historical cgroup/container mapping valid at event_time
  resolve Pod UID, namespace, node, workload and image identity
  if unresolved: keep UNKNOWN attribution; never assume "default" namespace
  normalize event with stable process identity and policy revision
  redact/suppress sensitive argv, paths, identifiers as approved
  deduplicate/mark retries; measure event lag, gaps, buffer drops
  export via authenticated TLS sink with bounded queue and retry policy
  alert only after detector rule/context checks, never blindly block
```

### 11.3. Reservation Failure Counter

`bpf_ringbuf_reserve()` can fail when space runs out; the kernel producer must not block/hang the node waiting for the exporter. A counter map can track failures if designed properly and read by the user-space agent. However, counters also lose utility if the agent dies or hooks fail to attach: **independent heartbeat/health checks** are essential.

### 11.4. Why Not Fetch the Kubernetes Namespace Directly Inside the Hook?

Kubernetes API namespaces are **control-plane/user-space** metadata, not kernel fields available at every hook. eBPF captures only permitted identifiers/context; the user-space agent joins them using CRI/K8s informer caches. An eBPF program is not an HTTP API client that can arbitrarily query the Kubernetes API.

### 11.5. Observation Results Must Include Attach Coverage

If a tracepoint is unattached or unsupported by the kernel, `0 exec events` does not prove no processes ran. Reports should include `hooks_requested`, `hooks_attached`, `kernel_version`, `sensor_version`, `event_count`, `buffer_drop_count`, `pod_mapping_coverage`, and timestamps.

## 12. Lab A — Analyzing Synthetic eBPF Events Completely Offline

### 12.1. Objective and Prerequisites

Practice **without needing Kubernetes, root, `CAP_BPF`, or an eBPF agent**. Learners receive synthetic JSON Lines events from a hypothetical sensor and perform:

- Finding process execs outside `invoice-api`'s allowlist.
- Filtering out false positives from an approved debug job.
- Identifying `UNKNOWN` attribution without misassigning a tenant.
- Distinguishing a blocked network connect from data exfiltration.
- Aggregating counts and assessing limitations of the event sample.

All Pod UIDs, IDs, filenames, IPs, and timestamps below are **synthetic data, not extracted from any real cluster**. IPs `198.51.100.42` and `192.0.2.10` belong to documentation TEST-NET ranges. Use `jq` installed on your learning machine if executing locally.

### 12.2. Synthetic JSONL Dataset

Save these exact six lines to `events-lab.jsonl` **on an authorized personal/sandbox machine**. The fields represent a **self-defined normalized schema**, not raw Tetragon/Falco/Tracee events. The author of this lesson does not execute commands or create lab files outside the assigned Markdown.

```jsonl
{"event_id":"evt-101","type":"process_exec","time":"2026-12-14T05:00:00Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-101","binary":"/usr/local/bin/invoice-api","attribution_status":"RESOLVED","approved_debug":false}
{"event_id":"evt-102","type":"process_exec","time":"2026-12-14T05:01:00Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-102","binary":"/bin/sh","attribution_status":"RESOLVED","approved_debug":false}
{"event_id":"evt-103","type":"process_exec","time":"2026-12-14T05:01:10Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-2","container_id":"ctr-demo-2","workload":"approved-debug-job","process_exec_id":"p-103","binary":"/bin/sh","attribution_status":"RESOLVED","approved_debug":true}
{"event_id":"evt-104","type":"process_exec","time":"2026-12-14T05:01:20Z","node":"sandbox-node-1","namespace":null,"pod_uid":null,"container_id":null,"workload":null,"process_exec_id":"p-104","binary":"/bin/sh","attribution_status":"UNKNOWN","approved_debug":false}
{"event_id":"evt-105","type":"network_connect","time":"2026-12-14T05:01:21Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-102","dest_ip":"198.51.100.42","dest_port":443,"outcome":"BLOCKED","attribution_status":"RESOLVED"}
{"event_id":"evt-106","type":"network_connect","time":"2026-12-14T05:01:22Z","node":"sandbox-node-1","namespace":"payments-lab","pod_uid":"pod-demo-1","container_id":"ctr-demo-1","workload":"invoice-api","process_exec_id":"p-101","dest_ip":"192.0.2.10","dest_port":5432,"outcome":"OBSERVED_ATTEMPT","attribution_status":"RESOLVED"}
```

`BLOCKED` is an outcome **supplied by the fixture**, not automatically inferable from every `connect` tracepoint. On real systems, you must know the outcome source—such as a CNI deny record, LSM return, or sensor-verified syscall return. Destination IPs are not real backends.

### 12.3. Exercise 1 — Find Anomalous Process Execs in the Target Workload

```bash
# LOCAL, read-only against the synthetic JSONL file provided in the lesson.
jq -cr '
  select(.type == "process_exec")
  | select(.namespace == "payments-lab" and .workload == "invoice-api")
  | select(.attribution_status == "RESOLVED")
  | select(.binary != "/usr/local/bin/invoice-api")
  | {event_id, pod_uid, container_id, binary, time}
' ./events-lab.jsonl
```

**Expected:** One finding for `evt-102`, binary `/bin/sh`, Pod `pod-demo-1`. It does not match `evt-103` because that is an approved debug job, and does not discard `evt-104` due to missing Pod mapping. This rule flags an anomaly; **it does not prove RCE**.

### 12.4. Exercise 2 — Summarize Dataset Counts

```bash
jq -s '{
  total_events: length,
  process_exec_events: ([.[] | select(.type == "process_exec")] | length),
  network_connect_events: ([.[] | select(.type == "network_connect")] | length),
  unresolved_attribution: ([.[] | select(.attribution_status != "RESOLVED")] | length),
  blocked_connects: ([.[] | select(.type == "network_connect" and .outcome == "BLOCKED")] | length)
}' ./events-lab.jsonl
```

**Expected:** `total_events=6`, `process_exec_events=4`, `network_connect_events=2`, `unresolved_attribution=1`, `blocked_connects=1`. This simply **counts records in a file**; it does not measure sensor completeness or real kernel event loss. The fixture has no dropped-event metric, so `sensor_loss=NOT_VERIFIED`.

### 12.5. Exercise 3 — Distinguish Blocked vs. Attempted

```bash
jq -cr '
  select(.type == "network_connect")
  | {
      event_id,
      workload,
      process_exec_id,
      destination: (.dest_ip + ":" + (.dest_port | tostring)),
      outcome,
      interpretation: (
        if .outcome == "BLOCKED"
        then "blocked attempt per synthetic data"
        else "connect attempt only; completion unknown"
        end
      )
    }
' ./events-lab.jsonl
```

**Expected:** `evt-105` is a **blocked attempt**, while `evt-106` is an **observed connect attempt** with unknown completion. Do not conclude data was transmitted or the database was successfully accessed from those fields alone.

### 12.6. Exercise 4 — Handle Unknown Attribution

Extract `evt-104` separately:

```bash
jq -cr '
  select(.attribution_status != "RESOLVED")
  | {event_id, node, process_exec_id, binary, attribution_status}
' ./events-lab.jsonl
```

**Expected:** `evt-104` goes to the `UNKNOWN_ATTRIBUTION_REVIEW` queue. Do not assign it to `default` or `payments-lab` simply because nearby events share timestamps; use CRI/cgroup/historical mappings if available. It could also be a host process, though **no evidence confirms that yet**.

### 12.7. Exercise 5 — Suppose an Event Is Lost; What Should You Conclude?

If event `evt-102` disappeared while health metrics reported `ringbuf_reservation_failures > 0`, the right conclusion is not "invoice-api never spawned a shell." It is **`INCONCLUSIVE_FOR_EXEC_COVERAGE`**, requiring examination of buffer drops, collector lag, and alternate telemetry. Even a healthy detector only knows **the events the sensor actually observed** within its scope.

### 12.8. Lab A Test Matrix

| ID | Input | Expected | Pitfall to avoid |
| --- | --- | --- | --- |
| LAB-A-01 | Invoice baseline exec | Do not alert on `evt-101` | "Image has no CVEs" |
| LAB-A-02 | Invoice shell exec | Alert-only `evt-102` | "Guaranteed RCE" |
| LAB-A-03 | Approved debug job | Do not match invoice-app rule | "All debugging is safe" |
| LAB-A-04 | Unknown mapping | Flag `evt-104` unresolved | Arbitrarily blaming team Payments |
| LAB-A-05 | Blocked connect | Report blocked attempt `evt-105` | "Exfiltration succeeded" |
| LAB-A-06 | Connect attempt | Report attempt `evt-106` | "DB connection succeeded" |
| LAB-A-07 | Six synthetic records | 4 exec / 2 network / 1 unresolved / 1 blocked | "Sensor loss=0" |

### 12.9. Lab A Worksheet

```yaml
exercise_id: EBPF-RUNTIME-LAB-A
data_origin: SYNTHETIC_JSONL
expected_records: 6
observed_records: NOT_RUN
unexpected_invoice_exec: NOT_RUN
approved_debug_filtered: NOT_RUN
unresolved_attribution_separated: NOT_RUN
network_outcome_classified: NOT_RUN
sensor_drop_metrics: NOT_AVAILABLE
runtime_evidence_completeness: INCONCLUSIVE
result: NOT_RUN
```

Only change `NOT_RUN` to `PASS` after the learner runs the commands against **synthetic data** and records the corresponding output. Never submit production event logs, as they may contain identifiers/PII/secrets.

## 13. Lab B — Inspecting eBPF Sensor Scope via the Kubernetes API in Read-Only Mode

### 13.1. Objective and Prerequisites

This lab helps learners **inspect agent deployment metadata** without loading BPF programs, creating privileged Pods, or accessing runtime sockets. Execute only on a cluster/sandbox confirmed by the platform owner, using authorized agent and application namespaces. Do not assume the agent resides in `kube-system`; environments may run Tetragon/Tracee/Falco/eBPF exporters or have no sensor at all.

Information to collect: cluster context, sensor DaemonSet, image digest/pull policy, PodSpec privileges/host mounts, node selector, ServiceAccount/RBAC scope, and agent health evidence. **Pod/DaemonSet Running is insufficient**; hook attachment and event delivery require separate evidence.

### 13.2. Permissions and Scope Preflight

```bash
# READ-ONLY. Replace <approved-agent-namespace> with the namespace
# provided by the security/platform owner; do not probe cluster-wide.
kubectl config current-context
kubectl -n <approved-agent-namespace> auth can-i get daemonsets
kubectl -n <approved-agent-namespace> auth can-i get pods
kubectl -n <approved-app-namespace> auth can-i get pods
```

If `can-i` returns `no`, do not run under someone else's `cluster-admin` or request `Secrets` read permissions. Record `NOT_AUTHORIZED` and ask an authorized auditor. `get pods/log` is distinct from `get pods`; do not assume you can read raw telemetry logs.

### 13.3. Inspect eBPF Agent PodSpec Fields

```bash
# Only within the approved agent namespace.
kubectl -n <approved-agent-namespace> get daemonsets -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      namespace: .metadata.namespace,
      desired: .status.desiredNumberScheduled,
      ready: .status.numberReady,
      serviceAccount: .spec.template.spec.serviceAccountName,
      hostPID: .spec.template.spec.hostPID,
      hostIPC: .spec.template.spec.hostIPC,
      hostNetwork: .spec.template.spec.hostNetwork,
      nodeSelector: .spec.template.spec.nodeSelector,
      containers: [.spec.template.spec.containers[] |
        {name,image,securityContext}],
      hostPathVolumes: [(.spec.template.spec.volumes // [])[] |
        select(has("hostPath")) |
        {name, type: .hostPath.type}]
    }]'
```

This query extracts metadata without exposing detailed source paths; still, image names, namespaces, and ServiceAccounts can be sensitive—store results in a restricted audit store. **Do not treat `numberReady=desired` as proof that programs are attached**; product-specific sensor/loader health metrics and hook inventories are required.

### 13.4. Match Node Coverage via Pod Metadata

```bash
# Only if the auditor is authorized to read app Pods in the demo namespace.
kubectl -n <approved-app-namespace> get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      phase: .status.phase,
      imageIDs: [.status.containerStatuses[]? |
        {name, imageID, containerID, ready}]
    }]'
```

If authorized on agent Pods, the auditor can compare agent `spec.nodeName` against workload nodes within scope. If an app Pod runs on a node without an agent, report a **coverage gap**; if the agent is present but hooks failed to attach, that is still a gap. Never assume a DaemonSet running on node A observes Pods on node B. Sandboxed/Windows nodes have different coverage needing separate profiles.

### 13.5. Verifying Without Viewing Raw Secrets/Logs

Ask the platform team for a **sanitized health snapshot** per node: agent version, expected/attached hook counts, export latency, buffer drops, mapping cache status, enabled event types, policy revision, and last heartbeat. Do not read raw `ProcessArgs`/`env` or unrestricted event logs on a multi-tenant cluster merely to prove a sensor is installed.

### 13.6. Expected Results and Limitations

| Test ID | Input condition | Expected | What NOT to conclude |
| --- | --- | --- | --- |
| LAB-B-01 | Correct namespace + authorized auditor | DaemonSet metadata retrieved | Agent has attached all hooks |
| LAB-B-02 | DaemonSet `desired == ready` | Controller Pod availability OK | All runtime events were captured |
| LAB-B-03 | App Pods and agent checked on same node | Node coverage can be verified | Process attribution is 100% accurate |
| LAB-B-04 | Health snapshot provided | Record attached hooks, drops/lag | "No events" means no behavior occurred |
| LAB-B-05 | Agent not deployed | `NOT_INSTALLED`/`NOT_APPLICABLE` per policy | Container security is complete |
| LAB-B-06 | Insufficient audit RBAC | `INCONCLUSIVE` | DaemonSet does not exist |

### 13.7. Lab B Worksheet

```yaml
exercise_id: EBPF-RUNTIME-LAB-B
cluster_context: NOT_VERIFIED
approved_agent_namespace: NOT_PROVIDED
approved_app_namespace: NOT_PROVIDED
agent_product_and_version: NOT_VERIFIED
agent_daemonset_metadata: NOT_READ
node_coverage: NOT_VERIFIED
expected_hooks: NOT_COLLECTED
attached_hooks: NOT_COLLECTED
event_stream_health: NOT_VERIFIED
buffer_drops: NOT_COLLECTED
export_lag: NOT_COLLECTED
pod_attribution_coverage: NOT_COLLECTED
privacy_review: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_AUDIT_REPORT
```

Do not mark PASS solely from `kubectl get ds` output. If a field has not been measured, record `NOT_COLLECTED` and its impact on confidence.

## 14. Lab C — Validating Event Schemas and Detections with an Existing Operational Sensor

### 14.1. Proceed Only If the Platform Has an Approved Collector

Lab C is **optional**, intended for platform/security teams already running an eBPF sensor with a dedicated **sanitized event export** stream for training. Do not install sensors, run `bpftrace`/`bpftool prog load`, enable capabilities, or modify tracing policies in production. Agent logs/raw gRPC streams may contain `argv`, paths, Pod labels, and multi-tenant data; take only **owner-sanitized, scope-filtered samples**.

### 14.2. A Product Is Just One Implementation, Not Standard eBPF

For example, Tetragon emits events such as `process_exec`/`process_exit` with process binary, UID, parent, Pod metadata, and node name fields, and tracing policies can add kprobe/tracepoint/LSM hooks depending on version. **This is Tetragon's schema/capabilities**, not the default output of every eBPF agent. Falco has a different event/rule model, Tracee another, and Cilium/Hubble focuses on network flows; do not join data assuming products share identical JSON schemas.

### 14.3. Read the Schema Before Writing a Parser

The platform owner selects **one versioned, redacted sample**. The parser must check:

- Is the event type supported? Is the field `process_exec.process.binary` or something else in this version?
- What timestamp type is used? Is node/cluster identity included?
- Are Pod UID/container identity available or only names/labels? Unresolved mappings must have a dedicated state.
- Are `argv`/`env` present? Have they been redacted per policy?
- Are separate lost-event counters/health metrics included?
- Is the `exec` event start, `exit` end, or policy-triggered? Is an action/outcome attached?

Do not run `jq '.process_exec.process.binary'` and ignore `null` records; filter by event type first, and count missing required fields, unknown event types, and validation errors.

### 14.4. Parser Example for the **Normalized Sample** in Lab A

```bash
# LOCAL on synthetic event JSONL, do not use production logs.
jq -cr '
  select(.type == "process_exec")
  | {event_id, namespace, pod_uid, container_id, binary, attribution_status}
' ./events-lab.jsonl
```

This is not a Tetragon parser. For real product data, you need an adapter converting raw schemas into the organization's envelope, unit tests, privacy controls, and version pinning before running detections.

### 14.5. Minimum Evidence from an Existing Sensor

| Evidence | Requirement |
| --- | --- |
| Sensor identity | Product/version, image digest, node/cluster owner |
| Hook coverage | List of expected and attached hooks per kernel/node |
| Record schema | Product/schema version, event types, and required fields |
| Data integrity | Event ID/source timestamp, collector/exporter identity |
| Attribution | Pod UID/container ID, mapping method, unknown rate |
| Loss and latency | Ring/perf loss, exporter lag/drops, backpressure |
| Privacy | Redacted fields, tenant scope, retention/access audit |
| Detection test | Benign positive event, noise negative case, expected result |
| Decision | PASS/FAIL/INCONCLUSIVE against controls, not just raw counts |

### 14.6. Do Not Try to Create "Malicious Events" to Test

Some online tutorials demonstrate running privileged Pods, mounting host paths, or sending suspicious commands to trigger alerts. **Do not do that in this module**. To test parsing/rules, use synthetic events; to test end-to-end in a sandbox, use a **benign process** approved by the lab owner (such as `/bin/true` inside an unprivileged lab Pod), and only when `pods/exec` is authorized and instrumentation will not disrupt the system. If no suitable environment exists, stop at offline tests and record `NOT_RUN`.

### 14.7. Evaluating Results

A sensor returning an event for a benign command only proves **one observation path** worked at that moment; it does not prove all file/network/syscall hooks have coverage. If no event appears, check attached hooks, process identity, filters, permissions, ring drops, and exporter backlog first. Record `INCONCLUSIVE` if the source errored or is missing rather than claiming the event did not occur.

### 14.8. Lab C Worksheet

```yaml
exercise_id: EBPF-RUNTIME-LAB-C
mode: OPTIONAL_APPROVED_EXISTING_SENSOR
source_data: SANITIZED_EXPORT_ONLY
product_name: NOT_VERIFIED
product_version: NOT_VERIFIED
source_event_schema_version: NOT_VERIFIED
sensor_hook_coverage: NOT_VERIFIED
benign_positive_event: NOT_RUN
negative_event: NOT_RUN
fields_redacted: NOT_VERIFIED
lost_event_metrics: NOT_COLLECTED
pod_attribution_accuracy: NOT_MEASURED
result: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_TRAINING_EXPORT
```

## 15. Case Study — An Anomalous Process in the Invoicing Service

### 15.1. Synthetic Scenario

A sandbox cluster has Pod `invoice-api` in namespace `payments-lab`, running a signed release image accepted by admission. The service is expected only to handle HTTP, write temp files, and call approved database/audit APIs. Within a single minute, the system receives **synthetic** events: the app spawns an out-of-baseline shell process, that process attempts to open an unauthorized file, and then tries to connect to an address outside the allowlist. Network policy indicates the connection was **blocked**. Meanwhile, the collector also reports non-zero ring buffer drops.

**We must evaluate**, not automatically conclude RCE or data exfiltration occurred. Check release changes, debug/maintenance tickets, process ancestry, file-open result, network policy outcome, telemetry coverage, and host risk.

### 15.2. Synthetic Timeline

| UTC time | Event | ID and context | What can be stated |
| --- | --- | --- | --- |
| 05:00:00 | Application baseline process exec | `evt-101`, `pod-demo-1`, `p-101` | Workload process observed |
| 05:01:00 | Unexpected shell exec | `evt-102`, `pod-demo-1`, `p-102` | Requires triage as out-of-baseline |
| 05:01:04 | File open attempt | `evt-file-001`, `p-102`, synthetic lab path | Unknown whether syscall succeeded |
| 05:01:21 | External connect blocked | `evt-105`, `p-102` | Attempt blocked per synthetic data |
| 05:02:00 | Sensor reports drop > 0 | `health-demo-001` | Observation gap window; cannot guarantee completeness |

`evt-file-001` and `health-demo-001` are additional illustrative events **not present in the six JSONL lines of Lab A**, so do not alter Lab A expected counts. To reproduce the timeline in a lab, learners can describe it in a table; there is no need to create real files or perform file reads outside the sandbox.

### 15.3. From "Shell Present" to an Accurate Conclusion

**Hypothesis A:** the app ran a valid maintenance/debug operation. Look for approved debug tickets, parent process trace, `pods/exec` API user, image/build revision, and timing.  
**Hypothesis B:** an exploited library or component spawned an unexpected process. Look for request/trace correlation, file/network attempts, runtime logs, source code issues, and patch status.  
**Hypothesis C:** metadata was joined to the wrong Pod due to a race/cache issue. Check node, Pod UID, container ID, cgroup ID, process start time, and CRI history.

Do not promote Hypothesis B to a confirmed incident merely because it sounds most plausible. You may raise severity and **preserve evidence** during investigation, but conclusions must rest on facts.

### 15.4. Additional Evidence Needed

| Question | Appropriate evidence | What to avoid |
| --- | --- | --- |
| Which exact Pod? | Pod UID, container ID/imageID, node, cgroup mapping | Joining by Pod name/PID alone |
| Was the binary actually executed? | Trusted `process_exec` record and source hook | Inferring from a string in app logs |
| Was the command approved? | Deploy/CI history, break-glass ticket, app owner | Assuming every shell is an attack |
| Was the file opened successfully? | File/LSM outcome, permissions, relevant audit | Reading raw secrets to verify |
| Was the network request blocked? | CNI policy deny/connection outcome, time correlation | Calling a connect attempt exfiltration |
| Were any events lost? | Ring/perf loss metrics, exporter lag, hook status | Ignoring non-zero drop counters |
| Were nodes/credentials affected? | IR host/CRI/identity evidence if in scope | Running privileged host inspection inside the app Pod |

### 15.5. Recommended Phrasing When Data Is Incomplete

A cautious report:

> At 05:01 UTC, the sensor recorded an out-of-baseline process exec inside Pod UID `pod-demo-1`; an associated network connection attempt was reported blocked by policy. There is no evidence in the provided data of successful exfiltration. Due to a missing file-open return outcome and telemetry drops, the extent of data access and coverage remain inconclusive. The finding has been escalated for security triage and requires app owner/IR verification.

This is a **phrasing template**, not a real incident report. Urgent triage based on business risk is appropriate without asserting unverified compromise.

### 15.6. Connecting Back to Pre-Runtime Controls

If the root cause is an app code bug, fix code/packages and use SAST/SCA/Trivy; if the Pod is over-privileged, tighten `securityContext`/PSA/ServiceAccount; if egress is loose, tighten NetworkPolicy; if image signing is lacking, strengthen provenance controls. eBPF events help **detect and scope**, but remediation still goes back to the source: code, image, identity, policy, or node architecture.

### 15.7. Gherkin Tests for the Case Study

```gherkin
Feature: Runtime behavior detection with explicit evidence limits

Scenario: Unexpected execution has a precise owner
  Given an approved invoice-api process baseline
  And a process_exec event has a resolved Pod UID and container ID
  When an unapproved shell binary is observed in steady state
  Then create an alert with process and workload context
  And do not declare confirmed RCE without corroborating evidence

Scenario: Blocked network attempt is not data exfiltration
  Given a network_connect event and a validated DENY outcome
  When the destination is outside the workload allowlist
  Then report an unauthorized blocked attempt
  And do not report successful data transfer from that event alone

Scenario: Missing telemetry limits the negative conclusion
  Given a ring buffer reservation drop during the test interval
  When no matching exec event appears in the exported stream
  Then mark runtime coverage INCONCLUSIVE
  And investigate sensor health and alternate evidence

Scenario: Pod attribution is not fabricated
  Given an event whose cgroup cannot be mapped to a known Pod
  When the resolver cannot establish the historical workload identity
  Then retain an UNKNOWN attribution record
  And do not assume that it belongs to the default namespace
```

## 16. Incident Response Based on Runtime Telemetry

### 16.1. From Alert to Security Finding

An alert should include: rule ID/revision, event and ingest timestamps, node, cluster, Pod UID/`containerID`, parent-child process identity, binary, event type/hook/outcome, enrichment confidence, sensor version/health, buffer drops, and links to logs/requests/CI changes. Never attach raw env/args/secret paths publicly. Events with clock skew or ambiguous joins must record uncertainty rather than being manually edited to "match."

### 16.2. Safe Playbook

1. **Verify sensor and scope:** are hooks attached? Is the event schema valid? Are there drops/throttling/lag? Is Pod metadata mapping still valid?
2. **Verify owner and release:** Pod UID, container ID/image digest, workload owner, Namespace, CI provenance, changed PodSpec, and admission policies.
3. **Evaluate behavior:** is the event an attempt, success, or deny? Is there process ancestry, file access, network flow, app log, or audit corroboration?
4. **Classify risk level:** misconfiguration vs. suspicious behavior vs. confirmed compromise; business data/tenant classification, node privileges/host mounts, credential exposure.
5. **Preserve evidence:** append-only/restricted logs, Pod/CRI metadata, API audit, relevant policies, cloud IAM/storage events; record clock sources, sensor versions, and hashes/retention.
6. **Approved containment:** block unsafe releases, limit egress/identity, or isolate impacted workloads/nodes with SRE/IR; never randomly delete stateful resources.
7. **Remediate root cause:** patch code/dependencies/images, RBAC/SA secrets, Pod runtime configs, kernel/CRI patches, network policies.
8. **Reverify:** synthetic detection regression, canary traffic, CNI/Pod security controls, sensor hook/loss/attribution coverage, and image/identity.
9. **Post-incident:** update runbooks, owners, alert quality, time-bound exceptions, and lessons learned; avoid destructive automated responses.

### 16.3. Assessing Host/Node Compromise

If an attacker gains host/kubelet/runtime socket access or compromises a privileged agent, eBPF telemetry on that same node may **no longer be fully trustworthy**. Corroborate with trusted evidence from control-plane/cloud/network logs; you may need to cordon/drain/rebuild the node, rotate credentials, inspect peer-tenant Pods on the node, and check data/volumes per IR policy. **Do not spin up a privileged Pod to "investigate deeply"**; node forensics must be performed by authorized responders in an isolated environment.

### 16.4. Evidence Provenance and Chain of Custody

A good event log captures not just content, but **who collected it, with which sensor version, from which node/boot identity, when, via which clock source, whether anything was lost or reformatted, where it is stored, and who accessed it**. Restrict write permissions, use append-only or immutable retention where appropriate, hash/sign bundles per IR procedures, and link API audit/CRI/cloud log sources. Never claim eBPF logs are inherently immutable because the program runs in kernel space; exporters and sinks can still be modified.

### 16.5. Incident Worksheet

```yaml
# Report template, NOT a real incident.
incident_id: EBPF-RUNTIME-SYNTHETIC-001
source: SYNTHETIC_LAB_EVENTS
cluster_id: NOT_VERIFIED
node: sandbox-node-1
pod_uid: pod-demo-1
container_id: ctr-demo-1
sensor_product_version: NOT_VERIFIED
active_hook_coverage: NOT_VERIFIED
event_ids:
  - evt-102
  - evt-105
process_identity: p-102
unexpected_exec_observed: true
network_outcome: BLOCKED_IN_SYNTHETIC_RECORD
file_open_outcome: UNKNOWN
ring_buffer_loss: NOT_MEASURED
pod_mapping_confidence: SYNTHETIC_RESOLVED
data_exfiltration: NOT_ESTABLISHED
credential_exposure: NOT_ASSESSED
host_compromise: NOT_ESTABLISHED
containment_approval: NOT_REQUESTED
next_action: SECURITY_TRIAGE_WITH_OWNER
final_classification: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

`NOT_ESTABLISHED` does not mean `IMPOSSIBLE`. Never use the synthetic template above as a report on a real production cluster.

## 17. Integrating Runtime Monitoring into CI/CD and Kubernetes Operations

### 17.1. Two Complementary Check Loops

**Pre-deploy:** check Dockerfile, SBOM/CVE, immutable digest/signature, Kubernetes RBAC/PSA/seccomp/NetworkPolicy, agent compatibility, and sensor DaemonSet trust.  
**Post-deploy:** verify Pod UID/`imageID`/runtime config, node sensor attached hooks, event source health, benign positive controls, detection alerts, and loss/latency SLOs. A pipeline passing only pre-deploy checks does not guarantee runtime observability post-deploy.

### 17.2. Safe Agent Rollout Sequence

1. Inventory kernel/OS/CRI/CNI/cgroup modes, BTF/LSM features, and sandboxed runtimes across node pools.
2. Select vendor/tool and pinned versions; review image signer, BPF loader/source, capabilities, mounts, RBAC, and privacy/data residency.
3. Test on a **dedicated lab node** with canary policies/hooks alongside benign workloads.
4. Collect CPU/memory/latency/event loss/agent restarts and compare against baseline.
5. Only after approval, roll out to a subset of node pools while keeping a tested rollback/disable procedure.
6. Verify hook attachment and export per node; app releases must not be considered monitored if nodes lack sensor coverage.
7. Periodically revalidate after kernel upgrades, image changes, new container runtimes, or policy updates.

### 17.3. An Agent Manifest Is a High-Privilege Configuration

A BPF agent DaemonSet may include `hostPID`, `hostPath`, `privileged`, or extra capabilities. In GitOps, review **image digest, ServiceAccount/ClusterRole, host mounts, node placement, mutating webhooks, any TracingPolicy CRD changes**, and target environments. Do not allow tenant CI to swap DaemonSet images or import arbitrary tracing policies; organizations may require signed policy artifacts/approvals. TracingPolicies that alter hooks/captures can also increase cost and leak data.

### 17.4. When Can a Detection Policy Cause an Outage?

Alert-only rules should not directly impact workloads, yet **sensor overload, exporter log floods, resource exhaustion, or enforcement-enabled policies** can still cause disruption. Distinguish export filtering from in-kernel filtering, configure timeouts/backpressure, and verify default behavior when the agent is unreachable. Never accept default enforcement settings without rollback when the requirement is observation only.

### 17.5. Triggers Requiring Coverage Re-Evaluation

| Change | Why previous evidence becomes invalid |
| --- | --- |
| Kernel/OS/BTF/LSM upgrade | Hook/helper/attach compatibility and semantics may change |
| CRI/containerd/runc/Pod cgroup mode | Cgroup-to-container mapping may change |
| CNI/NetworkPolicy rollout | Network path/outcome/flow visibility changes |
| Agent/BPF program/image/policy update | Event schema, hook set, drops, and privacy change |
| PSA/RBAC/Namespace label change | Agent privilege/Pod deployment coverage may change |
| New RuntimeClass/sandboxed container | Host sensor may not see guest processes |
| Pod churn/deployment migration to node pool | Node coverage and historical IDs change |
| Collector queue/sink/retention change | Export loss/lag, dedupe, and forensics change |
| New sensitive field or tenant | Telemetry privacy/data classification must be re-evaluated |

### 17.6. Illustrative CI/Runtime Evidence Report

```yaml
# Report contract, not product output.
service: DEVSECOPS_CONTAINER_SECURITY
workload: payments-lab/invoice-api
environment: SANDBOX
source_commit: NOT_VERIFIED
image_digest: NOT_VERIFIED
pod_uid: NOT_VERIFIED
node: NOT_VERIFIED
kernel_and_runtime: NOT_VERIFIED
sensor_image_digest: NOT_VERIFIED
sensor_policy_revision: NOT_VERIFIED
expected_hooks: [process_exec, process_exit]
attached_hooks: NOT_VERIFIED
event_schema_version: NOT_VERIFIED
positive_control: NOT_RUN
negative_control: NOT_RUN
ring_buffer_loss: NOT_MEASURED
exporter_drops: NOT_MEASURED
mapping_unknown_rate: NOT_MEASURED
export_lag_slo: NOT_MEASURED
privacy_redaction: NOT_VERIFIED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_APPROVED_REPORT
```

Do not pass a release gate with `0 alerts` when `attached_hooks=NOT_VERIFIED` and loss metrics are missing. For low-risk applications, policy may permit deployment with a documented gap; for high-risk tiers, it may hold. That decision belongs to the risk owner, not eBPF magic.

## 18. Common Misconceptions When Using eBPF for Container Monitoring

| False or incomplete claim | What to understand | How to verify |
| --- | --- | --- |
| "eBPF is a single agent." | eBPF is a kernel framework; products have different loaders/programs/event schemas | Specify product, version, program types, and hooks |
| "Having eBPF means we have runtime detection." | eBPF can serve networking, metrics, tracing, policy; detectors need rules/context | Check active policies and expected event streams |
| "An eBPF program is an arbitrary script running in the kernel." | Verifier, program types, helpers/kfuncs, and privileges constrain execution | Kernel/version feature probing and code review |
| "The verifier guarantees a program has no risk." | Kernel bugs, logic flaws, privacy leaks, or overhead can still occur | Signed source, sandbox tests, canary, monitoring |
| "CO-RE runs on every kernel without testing." | CO-RE handles type relocations; it does not create missing hooks/helpers | Kernel/BTF/LSM/CRI compatibility matrix |
| "Kernel tracepoints exist identically on every Linux distro." | Tracepoints/fields/configs differ across distros and vendor backports | Inspect feature support in authorized environments |
| "Kprobes on kernel functions are stable APIs." | Internal symbols/signatures can change | Prefer suitable tracepoints/CO-RE and version tests |
| "fentry always works and is always fastest." | Requires feature/BTF/config; performance varies by hook/workload | Canary benchmarks, attach status |
| "BPF LSM and tracepoints both block syscalls automatically." | Tracepoints typically observe; LSM/cgroup hooks can enforce when configured properly | Distinguish action/outcome and hook/program type |
| "A syscall entry hook tells you the syscall succeeded." | Entry only sees the attempt; return/outcome is needed | Capture return/LSM/audit evidence within scope |
| "Seeing open means the Secret was read." | Open can fail, and data read/exfil require separate evidence | Review results, bytes, backend/access logs |
| "connect() means the TLS connection succeeded." | Nonblocking sockets/failures/handshakes/proxies alter outcomes | Flow/CNI/TLS/application outcomes |
| "eBPF automatically decrypts all HTTPS." | Kernel network hooks do not automatically see plaintext TLS | App/L7 proxy metadata, privacy controls |
| "Process `pid=1` is host PID 1." | PID namespaces are separate; host PID differs | Node + namespace + process start/exec ID |
| "PIDs are never reused." | PID reuse causes misjoins | Process start time/exec ID + cgroup + container ID |
| "Cgroup ID is Pod UID." | Cgroup belongs to the kernel; Pod UID belongs to K8s API | CRI/Kubernetes historical metadata join |
| "If the Pod name didn't change, it's the same instance." | Pods can be recreated with a new UID | Record cluster/ns/Pod UID/container ID |
| "Missing Kubernetes mapping means the event belongs to `default`." | Could be a host process, cache race, or unknown | Keep `UNKNOWN` attribution and investigate |
| "Ring buffers never lose events." | Reservation/consumer/export can drop or lag | Loss counters/health/export metrics |
| "Ringbuf guarantees global ordering across the cluster." | Ring record order has specific semantics; multi-node export is out-of-order | Source timestamps/IDs/queue metadata |
| "Perf buffers and ringbufs are identical." | Per-CPU vs. shared ring have different tradeoffs | Check product/kernel implementation |
| "0 detections equals 0 attacks." | May indicate missing coverage, dropped events, or blind spots | Attached hooks, positive controls, loss & SLOs |
| "DaemonSet Ready means full sensor coverage." | Pods can run while hooks fail to attach/export | Per-node attached-hooks/flow metrics |
| "A shell event is definitely RCE." | Debugging/scripts/maintenance can be legitimate | Baseline, parent, owner/ticket, app logs |
| "Capture every syscall for the best detection." | Massive noise, overhead, privacy risk, and queue pressure | Threat model, high-value hooks, selective sampling |
| "Capturing full argv/env improves security." | Can expose credentials/PII | Field allowlists, redaction, privacy/retention |
| "Increasing sampling doesn't hurt completeness." | Sampling creates blind spots, especially for rare events | Separate critical events from statistical metrics |
| "High privileges aren't needed for any eBPF program." | Load/attach privileges depend on kernel, hook, and capabilities | Vendor-approved node profile; never on app Pods |
| "`CAP_BPF` is always enough." | Some helpers/hooks require `CAP_PERFMON`/`NET_ADMIN`/`SYS_ADMIN` or other policies | Per-hook capability testing in sandbox |
| "A privileged DaemonSet is harmless because it's observability." | It carries significant node/cluster blast radius | Signed digest, exact mounts, RBAC, owner/expiry |
| "Mounting the runtime socket read-only only allows reading." | Read-only filesystem mounts do not restrict socket API methods | Never grant to apps; restrict agent access/permissions |
| "BPF telemetry only contains public metadata." | Binary paths, argv, Pod labels/destinations can be sensitive | Restricted sinks, redaction, and access auditing |
| "Host sensors see all syscalls inside a sandboxed VM." | gVisor/Kata/guest kernels have different visibility | Runtime-specific host/guest coverage tests |
| "An active export queue means zero drops." | Kernel, user-space queue, network, and backend can each lose data | End-to-end counters and synthetic controls |
| "BPF events are immutable evidence." | A privileged host attacker/exporter can interfere | Remote evidence, custody, heartbeats, alternate logs |
| "No need to test parsers on product upgrades." | Event schemas/field names can change | Versioned adapters, negative parser tests |
| "Having a rule justifies auto-killing Pods." | False positives can cause outages | Alert-only canary, approved enforcement policy |
| "eBPF replaces image scanning, PSA, and RBAC." | Runtime observation complements, never replaces, preventive controls | Defense-in-depth and separate security gates |

## 19. eBPF Runtime Monitoring Deployment and Verification Checklist

### 19.1. Observation Goals and Threat Model

- [ ] Target workloads/namespaces/node pools, owners, and data classifications are identified.
- [ ] Behaviors to detect have specific hypotheses: exec, file access, network, credentials, LSM denials.
- [ ] Each hypothesis maps to a **hook capable of actual observation**, not just rule syntax.
- [ ] Defined what counts as an attempt vs. what requires success/outcome evidence.
- [ ] eBPF is not used to replace CI SBOM/CVE/signatures or Pod/Kubernetes policies.
- [ ] Threat model covers untrusted user code, privileged agents, and shared-kernel/node risks.
- [ ] **Unobservable areas** are documented: sandboxed runtimes, TLS payloads, unsupported kernels, excluded nodes.

### 19.2. Kernel/Agent Compatibility and Privileges

- [ ] Inventoried Linux kernel/OS/node architecture/cgroup v1/v2/CRI/CNI/LSM/BTF.
- [ ] Verified expected hooks load/attach on **each node group**.
- [ ] Sensor image pins digest, signer/issuer verified, provenance/SBOM/vulnerability policies met.
- [ ] `CAP_BPF`/`CAP_SYS_ADMIN`/`privileged` are never granted to app Pods to self-attach sensors.
- [ ] BPF agent runs in an infrastructure namespace; only platform identities can modify DaemonSets/TracingPolicies.
- [ ] Capabilities/host paths/CRI sockets/bpffs/cgroup mounts narrowly reviewed, with owner and expiry.
- [ ] PSA exceptions/Namespace labels/Node selectors/tolerations protected; tenants cannot spoof them.
- [ ] Rollback/detach/pinned-map cleanup plan and runbook exist if agent overhead spikes.

### 19.3. Event Schema and Container Attribution

- [ ] Every event records event ID, type/hook, source node, event time, and ingest time.
- [ ] Where available, records node boot identity/sensor version/sequence/policy revision.
- [ ] Process key uses host PID + start/exec identity and cgroup/container context; never numeric PID alone.
- [ ] Pod attribution prioritizes cluster/namespace/Pod UID/container ID at the exact point in time.
- [ ] Resolver/historical cache handles short-lived Pods, restarts, deleted Pods, and unknown events.
- [ ] Unknown/ambiguous/host-process events retain explicit status, never blindly assigned to `default` namespace.
- [ ] Parser supports schema versioning, missing-field/unknown-type tests, and measurement of parse drops.
- [ ] Kernel/perf/ring/user-space/export events are normalized without conflating vendor fields.

### 19.4. Reliability, Performance, and Coverage

- [ ] `requested_hooks`/`attached_hooks` are measured per node, not inferred from DaemonSet readiness.
- [ ] Ring/perf losses, exporter drops, queue lengths, retries/backpressure, and ingest lag have proper metrics.
- [ ] Benign positive controls and negative cases run in sandbox; if unrun, mark `NOT_RUN`.
- [ ] Benchmarked CPU/memory/app latency p95/p99 under representative load and measured policy impact.
- [ ] Sampling/filtering rationale documented, including false-negative risk during workload churn/agent restarts.
- [ ] Metric cardinality/retention are reasonable; do not put arbitrary PIDs/paths/full Pod UIDs in metric labels.
- [ ] Agent health/degraded state reflects actual hook attach + exporter + mapping, not just Pod Running.
- [ ] When telemetry drops out, dashboards never report "0 attacks"; show `INCONCLUSIVE`/`DEGRADED` per risk tier.
- [ ] Revalidate after kernel/CRI/CNI/runtime/agent/image/policy changes.

### 19.5. Privacy, Access Control, and Incident Response

- [ ] Do not capture environment variables, raw argv/credentials, or file contents by default.
- [ ] Redaction/field allowlists and tenant-specific access restrictions are tested.
- [ ] TLS sink, secret handling, restricted retention, access auditing, and data residency approved.
- [ ] Correlates with image digest, CI release, PodSpec, CNI/NetworkPolicy, and application request logs.
- [ ] Alerts distinguish finding vs. confirmed compromise, attempt vs. success, owner, and evidence gaps.
- [ ] IR workflow preserves evidence, safely isolates/revokes, and evaluates host/node blast radius.
- [ ] Never create privileged/`hostPath` Pods, run exploits, or load arbitrary BPF programs to test detectors in production.
- [ ] Incident evidence includes source, event times, collector identity, integrity/retention, and chain of custody.
- [ ] Rule exceptions/debug suppressions have approvers/expirations and periodic reviews.
- [ ] After remediation, run regression tests + full runtime revalidation, not just a Git merge.

### 19.6. Acceptance Checklist for the Three Labs

| Lab | Minimum evidence | Conclusions that must NOT be recorded falsely |
| --- | --- | --- |
| A: synthetic JSONL | 6 records parsed, 4 exec, 2 network, 1 unknown, 1 blocked; unexpected invoice exec `evt-102` | Do not infer runtime completeness from a synthetic dataset |
| B: read-only Kubernetes | Exact context/namespace, agent DaemonSet template/ready/node metadata, health snapshot if granted | Do not treat DaemonSet Running as hook coverage PASS |
| C: approved sensor export | Sanitized product schema/version, approved scope, positive/negative, loss/latency, mapping confidence | Do not pull raw all-tenant logs or load custom programs |

## 20. Self-Assessment Questions and Detailed Answers

### Question 1: How does eBPF differ from application logging?

**Answer:** eBPF captures selected events at kernel/attach hooks, observing process/file/network activity outside app instrumentation. Application logs describe business operations; both have blind spots and should be correlated. Never assume eBPF sees plaintext HTTPS or business intent.

### Question 2: Why might eBPF see an exec without knowing which Pod owns it?

**Answer:** The kernel sees processes/cgroups; Kubernetes Pod UID/namespace are control-plane/CRI metadata. The agent must join via node/cgroup/process identity/time. Races, Pod churn, or API/CRI outages can leave mappings missing; retain `UNKNOWN` rather than filling them in arbitrarily.

### Question 3: What happens if the ring buffer becomes full?

**Answer:** Reservations can fail and events are not delivered; the producer will not block the kernel indefinitely. Measure loss, alert on degraded state, and never treat "no events seen" as complete negative proof.

### Question 4: How do BPF LSM and kprobes differ for security?

**Answer:** Kprobes are typically used to trace kernel function events and do not deny by default. BPF LSM on compatible kernels/LSMs can support hooking security decisions/enforcement per program semantics/policy. Test return/outcome, LSM stacking, and failure behavior; never enable enforcement solely because telemetry exists.

### Question 5: Ringbuf delivers events in order; why does the SIEM still receive them out of order?

**Answer:** Ordering within a single ring relates to record reservation/visibility, whereas multiple CPUs, nodes, producers, buffers, exporters, retries, and network paths follow independent schedules. Correlate via event/source IDs, timestamps, and process identity rather than relying solely on arrival order.

### Question 6: Is `CAP_BPF` sufficient to run every sensor?

**Answer:** No. It depends on hook/program types/helpers, kernel version, `CAP_PERFMON`/`NET_ADMIN`/`SYS_ADMIN`, LSM/lockdown, BTF/config, and vendor setup. Never grant arbitrary capabilities to application Pods; test the signed agent profile on a sandbox node.

### Question 7: Does a `connect` event to an IP outside the allowlist prove data was stolen?

**Answer:** No. The connect attempt may be denied or fail, and even a successful connection does not prove a payload was sent or an API was authorized. You need CNI/flow/TLS/app/backend evidence with privacy controls.

### Question 8: When can you conclude sensor coverage is PASS?

**Answer:** Only within the scope/nodes/kernels/hooks verified as attached, with valid positive controls, functioning exporter and attribution, drops/latency within acceptable bounds, and fresh evidence matching the current version. PASS does not mean every syscall or attack is observable.

### Question 9: Why must we distinguish Pod name, Pod UID, and container ID?

**Answer:** Pod names/labels can be reused after rollouts; Pod UID identifies a specific Pod instance; container restarts can generate new container IDs. PIDs are also reused. Forensics must accurately join identities by node and time.

### Question 10: When an eBPF agent DaemonSet stops emitting events, what should you do first?

**Answer:** Verify sensor Pod/node coverage, loader/hook attach status, kernel feature compatibility, filter scope, perf/ring drops, exporter queue/transport, metadata cache, and sink access permissions. Never assume "the cluster is clean," and never run exploits to force an alert.

## 21. References and Version-Verification Guide

### 21.1. Linux Kernel and eBPF Internals

1. [Linux Kernel — BPF Documentation](https://docs.kernel.org/bpf/index.html): concepts, program types, map support, and kernel-level notes. Always verify against your actual kernel.
2. [Linux Kernel — BPF verifier](https://docs.kernel.org/bpf/verifier.html): verifier purpose/constraints and how programs are validated.
3. [Linux Kernel — BPF ring buffer](https://www.kernel.org/doc/html/latest/bpf/ringbuf.html): ringbuf design, record ordering, reservation/commit, dropped reservations, and differences from perf buffers.
4. [Linux Kernel — libbpf overview](https://www.kernel.org/doc/html/latest/bpf/libbpf/libbpf_overview.html): open/load/attach/teardown lifecycle, BPF objects, maps, and CO-RE.
5. [eBPF Docs — Maps](https://docs.ebpf.io/linux/concepts/maps/): map types, kernel-user exchange, and semantic usage.
6. [eBPF Docs — BTF](https://docs.ebpf.io/concepts/btf/): BPF Type Format and metadata supporting type relocations/inspection.
7. [Linux man-pages — bpf(2)](https://man7.org/linux/man-pages/man2/bpf.2.html): BPF system call and command operations per kernel.
8. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capabilities, including `BPF`/`PERFMON`/`NET_ADMIN`/`SYS_ADMIN` depending on operation and kernel.

### 21.2. Kubernetes and Runtime Infrastructure

9. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, host mount/capability restrictions. Protecting application Pods remains the default.
10. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit, namespace labels, and exemptions.
11. [Kubernetes — DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): node-scoped workload lifecycle; requires governing node placement and agent privileges.
12. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime differences, especially where sandboxed runtimes/VMs have different visibility.
13. [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions to list/watch Pod metadata and control collector ServiceAccounts/ClusterRoles.
14. [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): log pipelines and the role of centralized logging in investigations.

### 21.3. Real-World Products — Schema Reference Only, Do Not Implicitly Apply Across All Agents

15. [Tetragon — Events](https://tetragon.io/docs/concepts/events/): process event JSON, metadata, and export filtering; note gRPC streams may not follow the same JSON file filters.
16. [Tetragon — Process lifecycle](https://tetragon.io/docs/use-cases/process-lifecycle/): `process_exec`/`process_exit` and process/Pod context.
17. [Tetragon — TracingPolicy](https://tetragon.io/docs/concepts/tracing-policy/): defining hooks/selectors and optional actions in Tetragon; high-privilege policies require review.
18. [Tetragon — TracingPolicy API](https://tetragon.io/docs/reference/tracing-policy/): CRD fields and capabilities per active version.
19. [Tetragon — gRPC API](https://tetragon.io/docs/reference/grpc-api/): event type/field definitions and telemetry health/throttle/drop records.
20. [Tetragon — Daemon configuration](https://tetragon.io/docs/reference/daemon-configuration/): options such as Kubernetes enrichment, CRI, process environment collection, and event rate control. Modify only in platform-approved staging.

**Documentation Usage Rule:** Helper names, BPF program types, minimum kernels, API schemas, and product capabilities can change across **kernel/distro/agent versions**. Online "latest" docs are not automatically a contract for your running cluster. For every rollout, record **kernel/CRI/cgroup/BTF/LSM/agent/CRD versions** and assess real support. Never apply privileged or `hostPath` demos from Internet guides into production just to trigger an alert.

### 21.4. Quick Glossary

| Term | Meaning in this lesson |
| --- | --- |
| **eBPF program** | Program verified by the kernel and executed at a compatible BPF hook/context |
| **Verifier** | Checker validating program safety/capability constraints before load |
| **BPF hook** | Kernel/userspace attachment point supporting a given program type |
| **Tracepoint** | Kernel-defined tracing event location |
| **Kprobe/fentry** | Ways to instrument kernel functions, with differing compatibility/overhead |
| **Uprobe/USDT** | Observing userspace functions / static instrumentation sites |
| **BPF LSM** | Linux Security Module hook capable of observation/enforcement per policy/kernel |
| **BPF map** | State/communication structure between BPF programs and user space |
| **Ring buffer** | Kernel-user event queue that can drop records when full |
| **BTF** | Kernel/program type metadata supporting CO-RE/inspection |
| **CO-RE** | Compilation/relocation technique reducing dependence on exact kernel layouts |
| **cgroup** | Kernel process grouping; key signal for mapping workloads |
| **CRI** | Container Runtime Interface, holding container lifecycle metadata |
| **Pod UID** | Kubernetes identity of a Pod instance, distinct from Pod name |
| **Attribution** | Linking a kernel/process event to a container/Pod/workload |
| **Observed attempt** | Action attempted at a hook, success unknown |
| **Denial** | Outcome from a specific policy/hook, requiring proper source evidence |
| **Lost events** | Events not recorded/delivered due to hook/buffer/queue/exporter |
| **False positive** | Detection alerted on behavior that is legitimate in context |
| **False negative** | Reportable behavior missed due to rule or coverage gaps |
| **Enrichment** | Adding Pod/CRI/node/identity metadata to an event |
| **Coverage** | The scope of nodes/kernels/hooks/workloads/time actually observed |

## Conclusion

**eBPF is a powerful tool for observing Linux behavior at runtime**, providing visibility into process execution, certain file/network/credential operations, and kernel signals that image scanning, Kubernetes manifests, or application logs often fail to capture completely. In Kubernetes, security value emerges when collectors correlate **kernel-level events with processes/cgroups, container IDs, Pod UIDs, Namespaces, image identities, and accurate timestamps** to detect out-of-baseline behavior and aid investigations.

However, **observation does not mean blocking**, and a single event does not prove a final outcome: a file open can be denied, a network connect can fail, and a shell exec can be authorized administrative work. Likewise, **missing events do not prove missing activity** if programs failed to attach, ringbuf/perf queues dropped records, agents/exporters stopped, cgroup mappings resolved as unknown, or sensors cannot see inside guest kernels. A trustworthy monitoring system requires **attached-hook coverage, event schemas, identity correlation, dropped-event metrics, privacy controls, positive/negative tests, and evidence provenance**.

In `DEVSECOPS_CONTAINER_SECURITY`, the right approach is to maintain **image/registry/supply-chain controls and Pod Security/RBAC/seccomp/LSM/NetworkPolicy** as preventive guardrails, deploy **signed eBPF agents governed as privileged infrastructure** on supported nodes, collect high-value events with controlled cost and privacy, correlate across app/CRI/CNI/audit logs, and turn findings into triage, remediation, and verification. **Never create privileged Pods, load unapproved BPF programs, or mount runtime sockets on shared clusters just to test detectors**; use synthetic data, read-only metadata, and approved sandboxes as shown in this lesson's labs.
