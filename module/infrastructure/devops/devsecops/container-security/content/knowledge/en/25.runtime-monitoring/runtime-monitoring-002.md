# Collecting Execution, File, Network, and Privilege Escalation Events

> **Chapter:** Runtime Monitoring  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Linux container runtime, Docker/containerd/Kubernetes, processes and `exec`, filesystems, socket/network flows, Linux credential/capability changes, audit/eBPF/LSM telemetry, Kubernetes API audit, detection, and incident response.  
> **Lab Safety:** Only observe resources you are authorized to access; prioritize synthetic data and read-only commands. Never install privileged eBPF/audit/DaemonSets on production, never attempt container escapes, and never write credentials or sensitive file contents into logs. Cluster names, images, IP addresses, and data in examples are all synthetic.

A container can start from a CVE-scanned image, run as a non-root user, and pass admission policies yet still experience an incident after launch: the app is exploited and spawns a shell, reads a sensitive file unexpectedly, opens an unfamiliar connection, or acquires extra privileges from runtime configuration. **Runtime monitoring** detects such behavior through events emitted at the host kernel, container runtime, network plane, API server, and related systems.

For the topic **"Collecting Execution, File, Network, and Privilege Escalation Events,"** the goal is not simply turning on a tool and concluding all behavior is visible. The system must know **exactly which events are collected, which source observes them, which Pod/container/identity context is attached, what loss or delay can occur, which data is redacted, and which alerts carry enough evidence for action**.

Imagine a normal web workload that only needs to execute a single server binary, read a few config files, and call a known database. If it suddenly spawns a shell process, writes to a sensitive directory, connects to an out-of-baseline IP, or calls the Kubernetes API with an unexpected token, those are signals worth investigating. However, a single `execve` or `connect` alone **does not prove compromise**: init processes, shell healthchecks, package updates, TLS reconnects, DNS, or approved debugging can produce similar events.

**Guiding Principle:** Collect data at the right layer, minimize sensitive data, correlate by time and identity, establish per-workload baselines, test both detection and non-detection cases, and never treat "no alerts" as proof of "no activity."

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish runtime telemetry from application logs, Kubernetes API audit logs, and network flow logs.
2. Describe the path from Linux syscall/tracepoint/audit events to sensors, enrichment, queues, detection engines, SIEMs, and incident tickets.
3. Classify **process execution**, **file activity**, **network activity**, and **privilege/credential change** signals.
4. Distinguish an *attempted* action (e.g., calling `execve`) from an action that *actually succeeded* (return code/exit outcome).
5. Select appropriate observation sources: Linux Audit, eBPF/tracepoints/LSM hooks, runtime metadata, CNI flow logs, DNS, Kubernetes audit, and application logs.
6. Understand limitations of eBPF, auditd, fanotify/inotify, network flow telemetry, and container runtimes; avoid claiming capture of 100% of syscalls/packets/files.
7. Design event schemas containing timestamp, source, event type, host, Pod UID, container ID, process identity, operation, outcome, and confidence.
8. Correlate PIDs with process start time, cgroup/container ID, and Kubernetes Pod UID to avoid confusion from PID reuse, Pod restarts, and IP reuse.
9. Recognize privilege risks when deploying node sensors: `hostPath`, `hostPID`, `CAP_BPF`, `CAP_PERFMON`, `CAP_SYS_ADMIN`, and host data read access.
10. Design reliable detection rules for anomalous shells, writes to sensitive paths, unfamiliar egress, and privilege changes, with governed exceptions/allowlists.
11. Handle event loss, sampling, buffer overflows, clock skew, telemetry drift, metadata enrichment failures, and sensor outages.
12. Design secret protection, redaction, access control, retention, and tenant isolation for log/event pipelines.
13. Execute **offline or read-only sandbox** labs and produce clear allow/alert/no-alert evidence.
14. Author multi-signal incident response runbooks without running unapproved destructive Pod/node commands.

## 1. Where Does Runtime Monitoring Sit in the Container Security Lifecycle?

### 1.1. Before and After Pod Admission

```mermaid
flowchart TD
  A["Source code / Dockerfile / dependencies"]
  B["CI: SAST, SCA, image scan, SBOM"]
  C["Sign/provenance + protected registry"]
  D["Kubernetes API, RBAC, admission policies"]
  E["Pod scheduled, runtime starts containers"]
  F["Host kernel: process / file / network / credentials"]
  G["Runtime sensors + audit + CNI / DNS / API events"]
  H["Normalize / enrich / privacy / queue"]
  I["Detect / correlate / alert / incident response"]
  J["Contain, recover, tune rules, remediate"]
  A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Image scanning inspects **what is inside an artifact** at scan time. Admission inspects **requested resources** before the API persists them. Runtime monitoring observes **activities occurring after the workload exists**. These layers complement one another; a clean image at build time does not guarantee legitimate runtime behavior.

### 1.2. Four Questions to Separate

| Question | Appropriate source | Example |
|---|---|---|
| Who **requested** creating/modifying the Pod? | Kubernetes API audit, authentication/RBAC/admission logs | ServiceAccount creates a new Pod |
| Which process **executed** on the node? | Linux audit/eBPF runtime sensor/process telemetry | App process spawns `sh` |
| Which file/socket was **accessed**? | Syscall/LSM/audit/fs events, CNI flow logs/DNS | Reads config file, connects to external endpoint |
| What **business action** did the application perform? | Application audit logs, database audit, tracing | Which report a user downloaded |

Do not use a runtime file-open event to conclude file contents were successfully read if the event only records a request to open the file; do not use a network `connect` to conclude data was transferred.

### 1.3. Runtime Detection vs. Runtime Prevention

- **Observe:** Sensor receives events and records metadata.
- **Detect:** Engine evaluates against policies/baselines and raises alerts.
- **Prevent/Enforce:** LSM, policy engine, or capable products perform intentional blocking; not every sensor has blocking capability.
- **Respond:** Operators or approved automation isolate, reduce privileges, rotate tokens, or rebuild workloads.

Just because an agent "can block" does not mean enforcement should be enabled immediately in production. Assess application impact, driver support, failure policies, and privileges granted to the agent.

### 1.4. Observation Scope vs. Protection Scope

A node sensor can see container processes but cannot see the Kubernetes API request that created the Pod unless API audit is collected. CNI flow logs see traffic but do not know which process opened the socket. Application logs know the user ID in an HTTP request but cannot verify the host process UID. To trace "which user caused which Pod to spawn a process connecting to which host," you must join data **across multiple sources** while explicitly recording confidence and gaps.

### 1.5. Priority Initial Source Set

1. Kubernetes Pod/container inventory: Pod UID, owner references, node, container ID/image digest.
2. Runtime process exec metadata: executable path/name, PID/TGID, PPID, UID/GID, outcome.
3. Scoped file activity: sensitive directories/secret mounts/config paths, event type, and result.
4. Network connect/flow/DNS per CNI/sensor capabilities; do not capture full packet payloads by default.
5. Privilege/credential operations: Linux capabilities/UID/GID transitions and host/namespace changes where observable.
6. Sensor health: event drops, probe coverage, node version, pipeline lag, time synchronization.

Collecting more `argv`/`env`/file bytes is not automatically better: logs can become a secret-leakage channel.

## 2. Event Concepts: From Syscall to an Investigatable Record

### 2.1. Syscall Entry and Exit Mean Different Things

Suppose a process calls `openat` to open a file:

```text
Process:
  openat("/app/config.yaml", O_RDONLY)

Entry observation:
  Intent to open file; path argument may be visible.

Exit observation:
  Return code >= 0 typically indicates a file descriptor was obtained.
  Return code < 0 indicates an error via errno, e.g., EACCES/ENOENT.
```

An "attempted open" event is useful for detection; a "successful open" event helps confirm the action took place. **Never omit the outcome** and write "the file was read" when only a request was observed.

### 2.2. Kernel Events vs. Application-Level Behavior

A successful `execve` shows an executable was loaded; it does not by itself reveal which application-layer user triggered it. A successful `connect` shows a socket connection established per semantics; it does not reveal what HTTP payload was sent. A successful `chmod` on a file shows a permission change; it does not prove an entire directory tree was altered. Separate kernel actions, application-layer semantics, and investigative conclusions.

### 2.3. What Parts Make Up a Minimal Event?

```json
{
  "schema_version": "1.0",
  "event_id": "lab-node-a-000001",
  "occurred_at": "2026-12-14T08:12:00.123Z",
  "ingested_at": "2026-12-14T08:12:00.442Z",
  "source": "synthetic-linux-exec-sensor",
  "node": "lab-node-a",
  "cluster": "sandbox-cluster",
  "kind": "process.exec",
  "action": "execve",
  "outcome": "success",
  "process": {
    "pid": 412,
    "ppid": 1,
    "start_time_ns": 4861000000,
    "exe": "/usr/bin/python3",
    "uid": 10001,
    "gid": 10001
  },
  "container": {
    "id": "synthetic-container-id-01",
    "runtime": "containerd"
  },
  "kubernetes": {
    "namespace": "orders",
    "pod_name": "orders-demo-abc123",
    "pod_uid": "lab-pod-uid-01",
    "container_name": "app"
  },
  "detection": {
    "policy_id": null,
    "severity": null
  }
}
```

**All values are fixtures**, not real events. In operations, schemas must distinguish fields directly measured by the sensor from fields inferred during enrichment (for example, Pod name might not resolve yet).

### 2.4. Durable Correlation Keys

| Key | Purpose | Pitfalls |
|---|---|---|
| `event_id` + source/node | Deduplicate events on retry | Not every source issues a globally unique ID |
| `occurred_at` and `ingested_at` | Chronological ordering, lag measurement | NTP/clock skew, buffering |
| `node_uid` or node identity | Identify where the probe ran | Node names can be reused |
| `container.id` | Tie event to runtime container | ID changes on restart; short prefixes collide easily |
| `pod_uid` | Distinguish Pod generations sharing a name | Pod metadata may be deleted before enrichment |
| `process.pid + process.start_time` | Reduce PID reuse confusion on a node | Namespace PID differs from host PID |
| `cgroup_id`/`mntns_id` | Link Linux process to workload | IDs have lifecycle and version-specific semantics |
| `image.digest` | Link artifact/provenance | Image tags are not immutable digests |
| `network 5-tuple` + time | Distinguish flows | NAT/conntrack and ephemeral ports are reused |

### 2.5. Never Use a Bare PID as a Unique Identity

Linux reuses PIDs. Inside a PID namespace, a process may see PID 1 while the host sees a different PID. A rule assuming "PID 123 today is the same as PID 123 yesterday" will misattribute events if it ignores **node, PID namespace, start time, and container lifecycle**. When sensors capture PID/TGID, PPID, and process start time, join on sufficiently strong keys and set TTLs on process caches.

### 2.6. Data Quality Is an Event Field

To avoid over-claiming conclusions, you can include:

```yaml
# Metadata quality fields; documentation-only, not a mandatory vendor schema.
quality:
  collection_mode: syscall-exit
  result_observed: true
  process_enrichment: resolved
  container_enrichment: partial
  kubernetes_enrichment: resolved
  sampling: none-configured
  event_loss_at_source: unknown
  record_truncated: false
  confidence: medium
```

Never invent `confidence: high` simply because fields are populated. A kernel event may confirm an action while user/tenant attribution remains uncertain.

## 3. Observation Sources: Linux Audit, eBPF, Kernel Events, and Control Plane

### 3.1. Linux Audit Framework / `auditd`

Linux Audit collects audit records according to rules and the kernel audit subsystem; `auditd` can receive and write records on systems using it. It can monitor syscalls, credential changes, and file/path access within rule/kernel support limits.

**Strengths:** Long-established OS mechanism, good syscall-level and identity context in many scenarios, explicit rules and audit records.

**Limitations:** Overly broad rules create high overhead/volume, audit events span multiple correlated records requiring assembly, path/mount namespaces have pitfalls, and host permissions must be controlled; do not treat `auditd` as a complete Pod-level sensor without enrichment.

### 3.2. eBPF, Tracepoints, Kprobes, and LSM Hooks

eBPF allows properly verified programs to run at kernel-supported hooks for observation or, in certain mechanisms, policy enforcement. An eBPF sensor can capture process execution, socket connects, file operations, or other events depending on hook/runtime implementation.

**Strengths:** Observes kernel activity without modifying applications, rich context, selective capture, event streaming, and CO-RE/BTF portability improvements.

**Limitations:** Kernel/BTF/hook compatibility, load/attach privileges, event ring/perf buffers, metadata attribution, event loss, sensor security, and behavioral differences between syscall entry/exit, LSM hooks, and kernel versions.

Do not assume "the eBPF agent is running" means **all** syscalls/events are recorded without loss.

### 3.3. Container Runtime and Kubelet Metadata

Docker/containerd/CRI provide container lifecycle and metadata such as container IDs, image refs, starts/exits, and sometimes exec sessions via APIs/logs. However:

- Container lifecycle events do not equal syscall events for every `execve` inside a container.
- An application process calling fork/exec does not show up as a Docker `exec` command.
- Runtime API access does not replace process telemetry; socket access usually carries high privileges.
- CRI enrichment paths must protect node data and handle container restarts.

### 3.4. Kubernetes API Audit and Events

API audit records metadata/stages of API server requests per audit policy—such as actors creating Pods, editing Deployments, calling `pods/exec`, creating RoleBindings, or using `TokenRequest`. Kubernetes Events diagnose scheduling/pulls/crashes but are not a syscall log.

**Correlate** API audit with runtime telemetry:

- Pod `CREATE` API request and the moment processes appear on the node.
- `pods/exec` API request and interactive process exec if captured by the sensor.
- ServiceAccount/RBAC changes and process behavior calling the Kubernetes API.
- Deployment rollouts and new file/network activity emerging after an image change.

Do not store full Kubernetes API `RequestResponse` payloads for Secrets without strict redaction policies and access controls.

### 3.5. Network Observability: CNI, eBPF Flows, Conntrack, DNS

Sources can record:

- Socket connect attempts/outcomes tied to processes.
- Network flow 5-tuples/bytes/direction via the CNI data plane.
- DNS queries/answers via resolver logs/CNI DNS visibility.
- L7 HTTP metadata if proxy/service mesh/ingress logging is present.
- Firewall/NetworkPolicy allow/deny decisions if supported by the platform.

A `connect` event does not reveal the sent payload; a flow record does not always identify the originating PID (especially with NAT/proxies/sidecars); a DNS query does not prove a connection followed or that the host didn't connect via a direct IP literal.

### 3.6. Filesystem Notifications: `inotify`/`fanotify`

`inotify` is useful for watching events on files/directories within watch limits, but it is not full host auditing: it has watch-count limits, queue overflows, races, mount-namespace/overlay path complexities, and not every action maps cleanly to "who read the file." `fanotify` uses a different mechanism that can support permission events depending on kernel/setup, yet still carries limits and privilege requirements.

When syscall-level actor attribution is needed, Linux Audit/eBPF/LSM events may fit better; when change notifications for a specific directory are needed, `inotify`/`fanotify` are helpful. Never equate every file event with file-content access.

### 3.7. Source and Condition Matrix

| Source | Process exec | File operations | Network | Privilege changes | Kubernetes context |
|---|---|---|---|---|---|
| Auditd/Linux Audit | Yes per rules/kernel | Yes per rules/syscalls | Partial if configured | Yes per rules | Needs enrichment |
| eBPF/LSM runtime sensor | Yes depending on hooks | Yes depending on hooks | Yes depending on hooks | Yes depending on hooks | Needs enrichment/agent |
| Container runtime lifecycle | Starts/exits, partial exec API events | Does not cover all file syscalls | Does not cover all sockets | Incomplete | Container metadata |
| CNI flow logs | Not directly | No | Strong on flows/policy | No | Pod/IP identity per plugin |
| Kubernetes API audit | API `pods/exec`, Pod CREATE | Invisible to app file ops | API request metadata | API privilege/RBAC changes | Strong on user/SA/Pod ops |
| Application logs | Per app | Per app | Per app HTTP/RPC | Per app | App/user identity |

"Yes" means **collectible when configured and supported**, not a default guarantee and not a sufficient compliance checkbox.

## 4. Collection Pipeline Architecture: From Node to Investigation

### 4.1. Components and Data Path

```mermaid
flowchart LR
  subgraph Node["Kubernetes node"]
    K["Kernel / audit / eBPF / LSM"]
    S["Runtime sensor"]
    M["Container / cgroup / PID metadata"]
    K --> S
    M --> S
  end
  KAPI["Kubernetes API audit + Pod watch metadata"]
  NET["CNI flows / DNS / proxy"]
  COL["Collector / agent gateway"]
  PRIV["Normalize + redact + tag data quality"]
  QUEUE["Bounded queue / stream"]
  DET["Correlation + rules"]
  STORE["Protected search / retention store"]
  SOC["Alert + incident workflow"]
  S --> COL
  KAPI --> COL
  NET --> COL
  COL --> PRIV --> QUEUE
  QUEUE --> DET --> SOC
  QUEUE --> STORE
```

**Separation of Responsibilities:**

- **Sensor:** Observe the right hooks, capture bounded fields, measure event loss; keep resource footprint minimal.
- **Collector:** Format conversion, mTLS handling, retries, and bounded batching.
- **Enrichment:** Attach Pod UID/container ID/image digest/namespace/owner when resolvable.
- **Privacy filter:** Redact `argv`/paths/queries containing secrets without relying on end viewers.
- **Queue:** Absorb bursts within finite bounds with transparent overflow policies.
- **Detection:** Evaluate rules, baselines, and correlation windows; record why an alert fired.
- **Store/SIEM:** Role-scoped search, retention/partitioning by tenant.
- **Response:** Only approved automation may act on Pods/networks/identities.

### 4.2. A Node Agent Is Not Every App's Sidecar

A node-level eBPF/audit sensor can observe many processes on the node, typically requiring higher kernel/host privileges than apps. A Pod sidecar can collect application logs or traces, yet usually **lacks** privilege/visibility into all node syscalls. Options:

| Model | Scope | Tradeoff |
|---|---|---|
| Node agent/DaemonSet | Multiple Pods on node, kernel-facing hooks | High privileges, kernel compatibility, node blast radius |
| In-process SDK | Application-level context/user identity | Misses general kernel activity, app-dependent |
| Sidecar log collector | Pod/container logs/metrics | May miss syscalls/files/other Pod processes |
| CNI or service mesh telemetry | Traffic/flow/L7 metadata per support | Does not replace host process exec/file capture |
| Kubernetes API audit | Actions through API server | Does not directly monitor kernel syscalls |

Deploying a DaemonSet must be evaluated by platform/security owners for host privileges, resource budgets, failure behavior, and software supply chain.

### 4.3. Event Flow: Synchronous or Asynchronous?

Most observability pipelines are **asynchronous**: the kernel generates activity, the sensor pushes a record into a buffer, and the collector/queue/store processes it later. Alerts can arrive with delay. If a prevention mechanism uses kernel/LSM hooks or runtime-specific enforcement, its latency/decision path differs and must be tested separately.

Never rely on an asynchronous alert to guarantee the very first syscall was blocked. Conversely, if enabling blocking on a kernel path, evaluate false-deny and availability consequences.

### 4.4. Backpressure and Event Loss

Common causes:

1. Hooks emit events faster than buffers are drained.
2. Agent hits CPU throttling or memory pressure.
3. Network link to collector/SIEM fails.
4. Queue fills up; drops or rejects per policy.
5. Sensor restarts/upgrades or node reboots.
6. Oversized fields (`argv`/path) get truncated.
7. Sampling/rate limiting configured without alert rules knowing.
8. Clock skew causes correlation windows to miss events.

Track counts of **emitted, received, dropped/overwritten, filtered, parse-failed, enrichment-failed, and ingestion lag** where supported by tools. Seeing "sensor Pod Running" does not prove pipeline completeness.

### 4.5. Measure Coverage, Do Not Just Count Alerts

```text
Observation coverage questions:
  Which nodes have a healthy sensor?
  Are kernel / runtime / BTF compatibility supported?
  Which hook classes attached successfully?
  Does any event source apply sampling/rate limits?
  Are there event losses / parse errors / queue lag?
  What percentage of cgroup/Pod UID mappings succeed?
  Is data retention still meeting requirements?
  Are event query permissions tenant-isolated?
```

A metric like "99% of Pods monitored" must define its denominator (Linux-node Pods? init containers? ephemeral containers? short-lived Jobs? `hostNetwork`/static Pods?), measurement method, and time window.

### 4.6. Control Plane and Data Plane Have Different Failure Modes

If the Kubernetes API metadata watch disconnects while the node sensor keeps running, raw syscall events can still enter the queue without Pod name/namespace. If the sensor goes down while API audit runs, you know who created a Pod without seeing processes inside it. If the CNI flow exporter goes down, traffic continues with reduced visibility. **Never discard un-enriched events**: keep raw events with quality flags and a backfill TTL where possible, respecting privacy.

## 5. Process Execution Events: `exec`, `fork`, `exit`, and Process Trees

### 5.1. Distinguishing Event Types

| Event / syscall | Conceptual meaning | What cannot be inferred |
|---|---|---|
| `fork`/`clone`/`clone3` | Creates task/process/thread per flags and kernel support | That a new binary was executed |
| `execve`/`execveat` | Replaces process image with another program | That the process has root or an attack succeeded |
| `exit`/`exit_group` | Task/process terminates | Why the app stopped without exit status/context |
| Container start/stop | Runtime manages container lifecycle | That every child process exec was recorded |
| Kubernetes `pods/exec` | Client uses API to exec into container | Whether a shell actually launched or what it did without runtime telemetry |

A process can fork without calling exec; a process can run `execve` multiple times; multiple threads share a TGID; exec can fail. Choose hooks deliberately depending on whether you want "created" or "successfully executed."

### 5.2. Important Fields for Process Execution

```json
{
  "kind": "process.exec",
  "action": "execve",
  "outcome": "success",
  "process": {
    "host_pid": 15243,
    "pid_namespace_pid": 12,
    "tgid": 15243,
    "parent_host_pid": 15001,
    "start_time_ns": 782451000,
    "exe": "/bin/sh",
    "comm": "sh",
    "uid": 10001,
    "euid": 10001,
    "gid": 10001,
    "egid": 10001
  },
  "container": {"id": "synthetic-cid-02"},
  "kubernetes": {"pod_uid": "synthetic-pod-02", "namespace": "web"},
  "quality": {"argv_redacted": true, "result_observed": true}
}
```

**Never include real `argv`/`env` in examples** because arguments can contain access tokens, passwords, connection URLs, or user content. Process `comm` is a short name supplied by the kernel/handler that can be altered or truncated; executable paths and namespace contexts also have corner cases.

### 5.3. Process Ancestry for Root Cause Analysis

```text
Pod app:
  PID 1: /app/web-server
    └── child PID 16: /bin/sh
          └── child PID 18: /usr/bin/id

Investigation:
  Is this shell approved debugging?
  Is it a startup script?
  Or did the app spawn a shell after an unusual HTTP request?
  Is there a matching kubectl exec API audit record?
  Did the process open network connections or access secret paths?
```

A detector flagging "any `sh` process" produces many false positives due to legitimate shell scripts. The signal is much stronger when a shell is an **unexpected child of an app server**, outside deployment/maintenance windows, and paired with out-of-baseline file/network/credential actions.

### 5.4. Entry/Exit Semantics and Shell Detection

In some sensors, an event captured at syscall entry does not guarantee exec succeeded; it could fail with `ENOENT`, `EACCES`, or binary architecture mismatch. Investigative rules should distinguish `attempted` vs. `success` clearly. Seeing only a process name and PID without a return value does not prove the binary ran cleanly.

### 5.5. User/Application Identity Does Not Equal Linux UID

An HTTP service running as UID 10001 handles requests from thousands of users. A Linux event tagged UID 10001 **does not identify** which end user triggered the action. You need application request IDs/tracing, user audit events, timestamps, and authorized data. Never blame an end user solely because an IP or Unix UID matches.

### 5.6. Script Interpreters and Shell Wrappers

A script with a shebang may appear as the interpreter process depending on the probe; container entrypoints may be `sh -c`, an init process, or a wrapper; executable paths/`argv` can vary via symlinks, overlayfs, and mount namespaces. Detection based solely on `proc.name == bash` easily misses or false-alerts. Combine:

- Image command/entrypoint baseline.
- Executable identity/path/digest when supported by the sensor.
- Parent/ancestor process and owner Pod.
- Namespace/container lifecycle.
- User/session/TTY if present and non-exposing.
- Event outcome and sequence.

### 5.7. When Is a Process Event Worth Alerting?

- A shell or admin tool appears inside a production app container that never needs one.
- Process tree deviates from baseline immediately after an anomalous network request.
- A binary executes from a temporary writable directory in a workload expected to have a read-only rootfs.
- A process runs under a UID/GID differing from expected identity without a deployment change.
- Direct exec inside a newly created Pod from an unfamiliar ServiceAccount.
- Exec in a namespace/tenant whose policy prohibits interactive debugging.
- Shell exec accompanied by suspicious network/file/privilege events within a short window.

Never treat a binary name alone as malware; maintain owner-based allowlists, approved maintenance windows, and corroborating evidence.

### 5.8. Distinguishing Kubernetes API Exec from App-Internal Spawn

```mermaid
sequenceDiagram
  participant O as Operator/kubectl
  participant API as Kubernetes API server
  participant K as Kubelet/runtime
  participant P as Container process
  participant S as Node sensor
  O->>API: pods/exec request
  API->>K: Authorized exec stream
  K->>P: Start exec process
  P-->>S: execve/process activity
```

If API audit records `pods/exec` and the sensor records a shell starting in the same Pod/time, correlation raises confidence it was an operator action. If no matching API audit exists, **do not automatically assume an attacker**: the app may spawn a shell internally, the audit policy might omit subresources, or time skew/event loss could have occurred.

## 6. File Events: Open, Create, Modify, Delete, and Permission Changes

### 6.1. Typically Useful Syscalls/Hooks

| Activity group | Example interfaces | Interpretation |
|---|---|---|
| Open file | `open`, `openat`, `openat2` | Attempt/return code; opening does not prove bytes were read |
| Create file | `openat` with create flags, `creat` | File creation attempt/success per outcome |
| Write file | `write`, `pwrite64`, `writev`, mmap-related paths | Syscall write to fd; requires fd→path correlation |
| Rename/move | `rename`, `renameat`, `renameat2` | Path/name change; can replace files atomically |
| Delete | `unlink`, `unlinkat`, `rmdir` | Removes link/path; does not always mean physical data is gone |
| Permissions/ownership | `chmod`, `fchmodat`, `chown`, `fchownat` | File mode/UID/GID changes when successful |
| Link/symlink | `link`, `symlink`, variants | Path aliases and traversal risks |
| Mount/filesystem | `mount`, `umount2`, `open_tree`, `move_mount` per support | Mount namespace changes, usually privileged |

Syscalls are not the only path. Techniques such as `mmap`, `splice`, page cache, overlayfs, and file descriptors passed across process boundaries make "every byte read/written" hard to infer from a simple probe set. Always document **actual coverage**.

### 6.2. Container File Paths Differ from Underlying Storage Paths

Inside a Pod:

- Root filesystem may be an overlay/union mount.
- `emptyDir` follows the Pod's lifecycle.
- PVCs may be local/CSI/NFS/SMB with differing UID/GID/ACL/server enforcement.
- Secret/ConfigMap/projected volumes are managed by kubelet with distinct semantics.
- `subPath` changes the actual mount path.
- User namespaces alter UID/GID mappings between host and container.

A path such as `/var/run/secrets/...` inside a container is not necessarily the same inode or path string on the host. Sensors must attach **mount namespace/container context**; never rely solely on host absolute paths to infer Pod file access.

### 6.3. Which Sensitive Areas Should Be Monitored?

Example policy by data classification:

| Area | What we want to know | Notes |
|---|---|---|
| Secret/projection mounts | Which workload opens tokens/secrets outside baseline | Never log the secret content |
| `/etc/passwd`, `/etc/shadow` in container | Unfamiliar process attempting to read/edit identity metadata | Container files differ from host; allowlist system processes |
| Writable `/tmp`/`/dev/shm` | New binaries or suspicious files created | Many legitimate temporary files exist |
| App config directory | Config changes outside rollouts | Kubernetes projected volumes have update behavior |
| Application binary paths | Renaming/overwriting binaries | RO rootfs can block; verify outcome |
| Shared tenant PVCs | Unauthorized attempts/cross-tenant writes | Backend ACLs, CSI, group mappings |
| Host-mounted paths | Host writes/reads by Pods | Requires `hostPath` admission policy and privileged agent review |

Avoid capturing every application file read cluster-wide when you only need to watch a few sensitive paths; the I/O overhead and privacy impact may be unacceptable.

### 6.4. Example Distinguishing Attempt from Success

```json
{
  "kind": "file.open",
  "occurred_at": "2026-12-14T08:13:11.001Z",
  "container": {"id": "synthetic-cid-02"},
  "process": {"pid": 16, "exe": "/bin/sh", "uid": 10001},
  "file": {
    "path": "/var/run/secrets/kubernetes.io/serviceaccount/token",
    "access": "read",
    "content_collected": false
  },
  "outcome": "denied",
  "errno": "EACCES"
}
```

Accurate interpretation: **the process attempted to open the recorded path and the kernel denied it**; there is no evidence token contents were read. If the sensor cannot observe the outcome, record `unknown` rather than inferring `success`.

### 6.5. FDs, Renames, and Process Association

The kernel operates on file descriptors; a file can be renamed after being opened, FDs are inherited across `fork`, and container paths differ from host paths. To attribute which process actually wrote bytes, sensors may need to track FD lifecycles, open flags, mount namespaces, inodes/devs, renames/unlinks, and thread/process identities. A `write(fd=7)` event without FD mapping cannot reliably identify the file path.

### 6.6. Why `inotify` Is Insufficient as Complete Auditing

An `inotify` watcher receives file change events within a watched subtree, yet:

- It does not automatically capture full UID/process lineage of the actor.
- It can suffer queue overflows or miss mounted volumes outside watched paths.
- It does not reflect all read-access semantics.
- Path/mount renames and lifecycles create gaps.
- It does not replace host-level kernel/syscall policy enforcement.

It fits integrity monitoring on small directories; combine with Linux Audit/eBPF/LSM or application auditing when attribution is required.

### 6.7. File Tampering Detection Must Verify Outcomes

A useful detector:

```text
If workload_class = immutable-web
AND file operation = successful write/rename/unlink
AND target_path is executable/config directory
AND event is not from approved rollout/controller
THEN alert: unexpected code/config modification.
```

This is a **pseudorule**, not direct Falco/Tetragon syntax. Consider read-only rootfs, PVC mounts, file watcher policies, app behavior, and time windows. If the kernel denied the write, emit a different-severity alert for **attempted tampering**.

## 7. Network Events: Sockets, Flows, DNS, and Accurate Conclusions

### 7.1. A Connection Has Multiple Stages

```text
Application process
  -> socket()
  -> connect(remote_ip, port) [attempt]
  -> connect returns / async completion
  -> send()/recv() data
  -> close()

Network telemetry:
  Could observe socket connect, connection state, packets,
  flow bytes, DNS, proxy HTTP metadata, policy allow/deny.
```

`connect()` can return `EINPROGRESS` on non-blocking sockets: do not classify every nonzero code as "failed to connect" without tracking completion state. UDP does not always use `connect`, and packet/flow patterns differ from TCP. DNS-over-HTTPS and IP literals may not appear in ordinary DNS logs.

### 7.2. Network Fields to Collect

| Field | Meaning | Pitfalls |
|---|---|---|
| Source Pod UID/container ID/process identity | Who opened the socket/flow | Proxies/sidecars and NAT distort attribution |
| Source/destination IP, port, protocol | Where the connection went | IP reuse / Service IPs / NAT |
| Direction/namespace/node | Ingress/egress, host vs. Pod namespace | `hostNetwork` has different semantics |
| Connect outcome/state | Attempt vs. established | Async TCP, retransmits, connection pooling |
| Bytes in/out | Scale of activity | Flow bytes do not reveal payload type |
| DNS query/response | Domain lookup intent | Caching, DoH, queries without subsequent connections |
| NetworkPolicy action | Allow/deny per CNI support | Not every CNI emits policy verdicts |
| TLS SNI/HTTP host (if available) | Protocol-level hostname | ECH/HTTPS/proxy/privacy/field availability |

**Do not** record payloads, `Authorization` headers, cookies, or DNS queries containing sensitive customer data unless specifically scoped and legally authorized; metadata and flow counts normally suffice for runtime detection.

### 7.3. CNI Flows Differ from Socket eBPF

- Socket telemetry knows the PID/process/container calling `connect` if the sensor hooks the right layer.
- CNI flow telemetry excels at IP/Pod/namespace/policy verdicts and packet/flow metadata.
- Service mesh proxy logs provide L7 requests/spans, though traffic may originate from the **sidecar process** instead of the app PID.
- Cloud VPC flow logs observe networking at the infrastructure layer but often cannot separate containers sharing a host/NAT.

Correlate multiple sources to reduce ambiguity: 5-tuple, timestamp, Pod IP, namespace, destination, request ID if available, and NAT transformations.

### 7.4. Synthetic Flow Example

```json
{
  "kind": "network.flow",
  "occurred_at": "2026-12-14T08:14:20.105Z",
  "source": "synthetic-cni-flow",
  "kubernetes": {
    "namespace": "orders",
    "pod_uid": "lab-pod-uid-01"
  },
  "flow": {
    "direction": "egress",
    "protocol": "tcp",
    "src_ip": "192.0.2.15",
    "src_port": 45512,
    "dst_ip": "198.51.100.25",
    "dst_port": 443,
    "bytes_out": 1024,
    "policy_verdict": "allowed"
  },
  "quality": {"process_attribution": "unknown", "payload_collected": false}
}
```

IPs belong to **TEST-NET** documentation ranges, not production endpoints. Interpretation: flow metadata indicates 1,024 outbound bytes per the exporter, **without knowing** the payload and without proving exfiltration by itself. Priority rises if correlated with anomalous shell/process/sensitive-file activity.

### 7.5. DNS and Domain Enrichment

Store privacy-reviewed query names, response IPs/TTLs, resolver context, and timestamps when genuinely needed. However:

- DNS caching means connections can occur without a recent query.
- Many domains resolve to the same IP/CDN.
- A DNS response does not prove the client connected to that address.
- DNS tunneling/exfiltration patterns require baselines and expertise rather than judging from one long query.
- Internal service names can themselves be sensitive.

In privacy-restricted environments, store domain categories, normalized suffixes, or hashes/suppressions instead of raw FQDNs per policy.

### 7.6. Detecting Anomalous Egress per Workload

```text
Baseline for workload orders-api:
  Allowed dependencies:
    orders-db:5432
    internal-telemetry:4317
  No direct public internet egress.

Observed:
  Container app process opens new TCP connection to public IP:443
  No approved change window
  Source Pod matches sensitive workload

Action:
  Alert on unexpected destination and verify CNI flow
  Correlate process tree, DNS, prior file accesses,
  IAM/API usage, and network policy enforcement.
```

Never automatically block all HTTPS on a new service before the owner confirms dependency changes; use canary/audit, policy review, and then enforcement.

### 7.7. Crucial Network Blind Spots

- Traffic over `hostNetwork`, node-local proxies, or egress gateways has different attribution.
- Long-lived persistent connections may not emit new `connect` events inside the investigation window.
- UDP/QUIC patterns do not resemble TCP `connect`.
- Encryption hides payloads; metadata observation must not be misread as decrypted content.
- Pod-internal loopback traffic may bypass the CNI policy path used for cross-Pod traffic.
- Runtime sensors may miss captures in the network namespace of a sandbox/VM guest.
- NAT and kube-proxy/eBPF service load balancing rewrite IPs/ports in flow logs.
- Pod IPs are rapidly reused; join via **Pod UID + time**.

## 8. Privilege Escalation Events: UID/GID, Capabilities, Credentials, and Namespaces

### 8.1. "Privilege Escalation" Has Multiple Meanings

In container security, privilege escalation is not merely UID 10001 changing to UID 0. Distinct scenarios include:

- **Linux credential transitions:** Real/effective/saved UID/GID changes, e.g., via `setuid`, `setresuid`, `setgid`, `setgroups`.
- **Capability changes:** Process attempts to add/use Linux capabilities such as `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, or `CAP_DAC_OVERRIDE` depending on context.
- **Setuid/setgid executables:** Executables with setuid mode bits can alter effective identity at exec depending on kernel, mount, `no_new_privs`, userns, and LSM conditions.
- **Namespace/container boundaries:** Processes calling `unshare`, `setns`, or mount operations within allowed privileges; the call itself does not prove container escape.
- **Kubernetes API permissions:** A ServiceAccount receiving a stronger RoleBinding/ClusterRoleBinding, creating privileged Pods, or calling subresources; this is **control-plane privilege**, requiring Kubernetes audit.
- **Cloud IAM elevation:** A token authorized to assume roles or perform high-risk cloud API actions; requires cloud audit, never inferred solely from Linux UID.
- **Runtime privilege changes:** A new Pod created with `privileged`/`hostPath`/capabilities or driver attachment; requires admission/API audit + runtime validation.

**Define the threat category** before writing detectors; a rule watching only `setuid(0)` will miss other escalation paths.

### 8.2. Common Syscalls and Observations

| Signal | Meaning to verify | Interpretation pitfalls |
|---|---|---|
| `setuid`, `setreuid`, `setresuid` | Request to change UID credentials | May fail; root inside userns ≠ host root |
| `setgid`, `setregid`, `setresgid`, `setgroups` | Request to change group credentials | Group changes can be legitimate |
| `capset`, `prctl` | Modify capabilities, `no_new_privs`, or process attributes per flags | Not every `prctl` is escalation |
| `execve` on setuid binary | Exec may change effective credentials | `nosuid`, `no_new_privs`, LSM, and userns affect outcome |
| `unshare`/`setns` | Create/join namespaces per privileges | Many legitimate use cases; not automatically escape |
| `mount`/`pivot_root`/`chroot` | Alter filesystem view per privileges | Privilege/namespace context determines impact |
| `bpf`/`perf_event_open` | Access kernel interfaces under allowed conditions | Depends on kernel/capabilities and use case |
| Kubernetes RoleBinding change | Modifies authorization graph | Not a Linux process credential event |
| `pods/exec`, new privileged Pod | API action/Pod privilege intent | API audit + admission/runtime context |

**There is no fixed syscall list universal across all Linux versions/LSMs/runtimes.** Syscall invocation, parameters, return values, and effective post-states vary; sensors must record exact source and stage.

### 8.3. Process UID vs. Effective UID

Linux has multiple credential IDs: real UID, effective UID, saved-set UID, and filesystem UID (plus GID variants); namespace UID mappings can make values inside a container differ from the host. A detector checking only `uid=0` is insufficient:

- Host UID or container UID?
- Real, effective, or filesystem UID?
- Which user namespace is the process in?
- Did the UID change succeed?
- What were capability sets before/after?
- Are `no_new_privs`, `nosuid`, or LSM policies active?
- Which assets can those credentials reach?

### 8.4. Example of a Failed Credential Change

```json
{
  "kind": "process.credential_change",
  "occurred_at": "2026-12-14T08:16:30.000Z",
  "source": "synthetic-kernel-audit",
  "action": "setresuid",
  "process": {
    "pid": 41,
    "exe": "/app/worker",
    "uid_before": 10001,
    "euid_before": 10001
  },
  "requested": {"euid": 0},
  "outcome": "denied",
  "errno": "EPERM",
  "quality": {"effective_uid_after": "unknown"}
}
```

**Correct Conclusion:** There was an attempt to request effective UID 0 that the kernel denied; it does not prove the process became root. It could be an app capability check, an unusual library call, or an exploit attempt; check baseline/parent process and time correlation.

### 8.5. Never Infer from a Capability Name That an Actor Used It

A container `securityContext` shows configured capabilities; runtime process capability sets (permitted/effective/inheritable/ambient/bounding) may be observed when supported. Having a capability in a set **differs** from successfully executing a specific syscall using that capability. Rules should separate:

1. Pod **configured** with a dangerous capability.
2. Process **holding** the capability in its effective set.
3. Process **attempting** a kernel operation requiring that capability.
4. Operation **succeeding** with observable impact.

### 8.6. Multi-Source Privilege Escalation Alert

```text
Window: 5 minutes (example, tune per workload)
Signals:
  Pod created/updated with privileged=true or hostPath policy violation
  OR process effective UID unexpectedly transitions to 0
  OR process requests sensitive capability/namespace operation outside baseline
  AND workload is standard unprivileged app

Context:
  Compare deployment revision, approved maintenance,
  userns mapping, image startup identity and SA/RBAC changes.

Response:
  Raise contextual alert; confirm actual outcome;
  restrict access only through approved incident runbook.
```

This is **pseudologic**, not a proven detector. Watch `AND`/`OR` precedence when implementing in Falco/CEL/SQL, and write unit tests for grouping conditions.

### 8.7. Legitimate Activities That Trigger False Positives

- Entrypoint running as root to set permissions, then dropping privileges to a lower UID.
- System agent Pods (CSI/CNI/observability) with approved host capabilities.
- Rootless/user-namespace containers where internal UID 0 does not mean host root.
- Approved maintenance Jobs needing `chgrp`/`chown` or permission migrations.
- Apps intentionally invoking a setuid helper by design.
- Authorized/audited `kubectl exec` debug sessions.

Rules need baselines per workload class, image digest, and scheduled changes—not permanent namespace-wide suppressions.

### 8.8. Investigating Kubernetes API Privileges in Parallel

A new RoleBinding granting `cluster-admin` generates no Linux `setuid` event. Inspect:

- Audit of `create/update/patch` on RoleBindings/ClusterRoleBindings.
- Who granted permissions and which principal was bound?
- Resource/namespace scope, admission exemptions, and `escalate`/`bind`/`impersonate` rights.
- Did unusual `secrets` reads, Pod creations, or token requests follow the binding change?
- Runtime events inside Pods created/controlled by that principal.

An alert can connect control-plane privilege escalation with runtime activity, but attribution must rely on **Pod UID/SA/audit event/time**, never assuming a process UID equals a Kubernetes user.

## 9. Correlating Four Event Types into a Grounded Narrative

### 9.1. Synthetic Storyline Example

```text
08:12:00  process.exec      web-server -> /bin/sh        success
08:12:02  file.open         /app/private/config.yaml    success
08:12:03  network.connect   198.51.100.25:443           established
08:12:04  network.flow      bytes_out=1024              observed
08:12:10  process.cred      setresuid(0)                EPERM / denied

All records:
  node=lab-node-a, pod_uid=lab-pod-uid-01, container_id=synthetic-cid-02
  data source and time accuracy verified in fixture.
```

Appropriate phrasing: An unexpected shell ran under the web server, opened a file classified as private, connected to an out-of-baseline address, and failed an attempt to switch effective UID. **This sequence warrants investigation**, yet is insufficient to conclude config contents were sent over the connection, the attacker obtained secrets, or privileges were escalated. You need application tracing, network policy verdicts/flow timing, file-read outcomes, and IAM audits.

### 9.2. Correlation Graph

```mermaid
flowchart TD
  A["Process exec: unexpected shell"]
  B["Process parent: web server"]
  C["File open: sensitive path"]
  D["Network flow: unexpected egress"]
  E["Credential change: attempted UID 0"]
  F["Pod UID + container ID + process lineage + time window"]
  G["Context: deployment revision, SA, maintenance, data classification"]
  H["Alert: investigate, confidence qualified"]
  A --> F
  B --> F
  C --> F
  D --> F
  E --> F
  F --> G --> H
```

Never join solely on `namespace=prod` or a shared destination IP: many Pods in a namespace perform similar legitimate actions. Use identifiers, causality (parent-child/FD/socket), and event outcomes when available.

### 9.3. Event Time vs. Ingestion Time

Queues can delay `ingested_at` by seconds or minutes. If correlation uses ingestion timestamps rather than `occurred_at`, truly related events may fall outside the window. You need:

- Synchronized node/collector clocks.
- Preserved original timestamps with explicit timezone/precision.
- Bounded-lateness/processing-time handling.
- Measured p95/p99 event lag and watermarks (if using a streaming engine).
- Never merging events from skewed node clocks without marking uncertainty.

### 9.4. Process Identity Is Not Kubernetes Identity

A process with UID 10001 does not prove user `alice` launched it. A Pod with `serviceAccountName=web` does not prove Kubernetes API calls under that SA are legitimate. To attribute actors:

1. Kubernetes API audit for Pod create/update/exec requests: caller identity, timestamp, object UID when available.
2. Pod metadata: owner refs, SA, image digest, node assignment.
3. Runtime process tree: container ID, cgroup, PID namespace, start time.
4. Application logs/tracing: user/session/request ID when logged by business logic and allowed by privacy.
5. Cloud IAM/database audits: actual remote actions.

Set `actor_attribution=partial` if any link lacks evidence.

### 9.5. Joining Process → File

A file-open event sharing a PID and start time can link to an earlier exec event. However, if the process exec'd into a different binary, the current command/exe may change; if an FD was forked or passed, "the process that opened the file" and "the process that wrote the file" can differ. Without FD history, do not assert the initial executable itself wrote the data.

### 9.6. Joining Process → Network

A CNI flow has a Pod UID without a PID. If the Pod has a single app container and no sidecars, attribution may be reasonably confident; if proxies/sidecars/`hostNetwork`/NAT exist, exercise caution. Tag `process_attribution: unresolved` instead of copying the PID of the nearest-in-time event.

### 9.7. Joining Kubernetes API → Runtime

```text
API audit:
  user=system:serviceaccount:ci:deployer
  verb=create, resource=pods, namespace=demo

Pod inventory:
  pod_uid=lab-pod-uid-51
  node=lab-node-3, SA=worker

Runtime event:
  pod_uid=lab-pod-uid-51
  process.exec=/bin/sh
```

Conclusion: Principal `deployer` created the Pod, and later a shell process ran inside that Pod. Do not infer `deployer` directly issued the shell command: the shell could be the image entrypoint or triggered by an attacker post-deploy.

### 9.8. Correlating After a Pod Is Deleted

Short-lived Jobs and attacker-created Pods can vanish before enrichment runs. Maintain a metadata cache/index keyed by Pod UID, container ID, owner refs, image digest, and lifecycle timestamps with proper retention. Never join solely on Pod name since names are reused; never require cluster-wide `kubectl get pods -A -o yaml` on every enrichment lookup.

### 9.9. Alert Confidence and Incident Closure Criteria

| Signal | Event certainty | Valid conclusion level |
|---|---|---|
| Shell exec success | High for execution if hook/outcome valid | Shell ran; not necessarily an attacker |
| File open success | High for opening file per semantics | Uncertain whether contents were exfiltrated |
| Network flow `bytes_out` | Outbound byte count per exporter | Unknown payload and end user |
| Attempted UID 0 denied | High for denied attempt | No proof root was obtained |
| RoleBinding change | High for persisted API change if audit stage valid | Does not prove resources were abused |

Incident severity should consider dataset classification, actor trust, multiple corroborating events, actual success outcomes, and business impact; never let a syscall name dictate severity alone.

## 10. Tagging Events with Container and Kubernetes Metadata

### 10.1. Container ID, Cgroups, and Namespaces

Node runtime sensors observe host PID/cgroup/mount namespaces. The enrichment service must map to:

- CRI/container ID and container runtime.
- Pod UID/namespace/name/container name.
- Node and owner controller.
- Image digest, image ID, and safe workload labels/annotations.
- ServiceAccount name, never token values.
- Tenant/data classification from a trusted inventory source.

Depending on runtime/kubelet/cgroup v1-v2, extracting container IDs from cgroup paths varies; never assume a fixed regex works across every cluster.

### 10.2. Pod UID Matters More Than Pod Name

A StatefulSet can recreate a Pod with the same name but a new UID; ReplicaSets create new Pods on rollouts; Pod IPs and host PIDs are reused. Use **Pod UID + time interval** to pinpoint the exact instance and avoid attributing an earlier version's alerts to a new Pod.

### 10.3. Special Cases

| Scenario | Handling required |
|---|---|
| Init container | Short lifecycle; process may exit before enrichment |
| Ephemeral container | Added via subresource; needs API audit/PSA/runtime context |
| Sidecar | Shares Pod/localhost/volumes but has distinct process/container ID |
| `hostNetwork` Pod | Network attribution may lack a distinct Pod IP |
| Static Pod | May start from kubelet host manifest without normal admission CREATE |
| Non-Kubernetes Docker | No Pod UID; needs other host/container runtime metadata |
| Sandboxed runtime/VM-based Pod | Host sensor may see proxy/VMM instead of guest syscalls |
| Restart loop | Multiple container IDs and start times inside one Pod |
| Node reboot | Boot ID/monotonic timestamps reset; PID namespace IDs reused |

### 10.4. Fields That May Be Absent

An event may lack a Pod UID if captured too early, the Pod was deleted, API access failed, or the sensor caught a host process outside any Pod. **Never label it "host compromise" simply because Pod metadata failed to resolve.** Retain `container_context: unknown`, source, node, and timestamp to investigate and measure enrichment failure rates.

### 10.5. Host Processes and Node Agents Are Not Tenant Pods

Node-level processes like kubelet, CRI runtime, CNI/CSI agents, and OS daemons perform high-privilege yet legitimate operations. Separate baselines for:

- Standard workload containers.
- Privileged system DaemonSets.
- Host OS/platform agents.
- CI runners / untrusted-code node pools.
- Host-side processes of VM sandbox runtimes.

Never permanently suppress all of `kube-system` or host PIDs: high-privilege components are prime assets requiring monitoring and protection.

### 10.6. User Namespaces Affect UID Interpretation

In rootless/userns containers, internal UID 0 maps to an unprivileged host UID. Event collectors must know **which namespace** a `uid` field belongs to; if a sensor captures only host UIDs, "UID 100000" may correspond to container root in a Pod. Never flag privilege escalation solely from numeric host UIDs.

### 10.7. Container Lifecycle Races

Processes can spawn before the Kubernetes metadata cache receives a Pod `ADDED` event; sidecars/Envoy proxies may start before app readiness. Design accordingly:

1. Capture raw events from the node with stable keys.
2. Attempt enrichment from local runtime inventory first.
3. Cache metadata by Pod UID/container ID and time.
4. Support bounded late enrichment.
5. Track unresolved event rates and post-deletion TTLs.

Never block sensor event flow solely because the API server is temporarily unreachable.

## 11. Evaluating eBPF and Linux Audit Sensors Before Deployment

### 11.1. Deployment Privileges Are a Distinct Risk

To load/attach kernel-facing programs or read audit/syscall data, tools often need elevated privileges depending on kernel/distro: `CAP_BPF`, `CAP_PERFMON`, `CAP_NET_ADMIN`, `CAP_AUDIT_READ`/`CAP_AUDIT_CONTROL`, or in some environments `CAP_SYS_ADMIN` and host mounts. Kubernetes Pods may need `hostPID`/`hostPath` to BPF fs, tracefs, or container runtime metadata.

**There is no universal capability list across all products/versions.** Proper approach:

- Read vendor prerequisites for your kernel/feature version.
- Grant the minimum required and restrict the agent to governed node pools.
- Sign/scan agent images and secure the supply chain.
- Never mount host root or runtime sockets if scoped alternatives exist.
- Separate kernel telemetry read access from automated Pod-kill/enforcement authority.
- Audit who can modify rules/configs and agent deployments.

### 11.2. CO-RE/BTF Does Not Guarantee Execution on Every Node

eBPF Compile Once – Run Everywhere (CO-RE) and BTF improve portable kernel struct access on supported kernels. Still:

- BTF/hooks may be absent on some node kernels.
- Verifier constraints/hook semantics shift across kernel versions.
- Symbols/kprobes can differ and remain unstable.
- Managed Kubernetes providers impose distinct security policies.
- Sandbox guest kernels differ from host kernels; host-side probes do not always see guest syscalls.

Maintain a node OS/kernel/BTF/runtime matrix and re-test after upgrades.

### 11.3. Which Sensor Runs Inside a VM Sandbox?

With gVisor/Kata/microVMs, a host eBPF sensor may see the VMM/proxy or host kernel operations rather than **all guest processes/syscalls** as seen in `runc` containers. Guest-level visibility may require supported guest agents, runtime-specific tracing hooks, or application logs, though in-guest agents carry trust/overhead/attestation implications.

If an operator claims "100% process exec visibility across every VM-based Pod," demand **concrete evidence** of the instrumented layer and guest/host correlation—do not accept it merely because eBPF runs on the host.

### 11.4. Measuring Overhead and Availability Impact

Evaluate:

- Agent/node CPU/memory and event throughput.
- Kernel hook overhead on syscall-heavy workloads.
- Buffer allocation/queue bytes and event drop ratios.
- Audit backlogs and failure modes.
- Container startup times, Pod scheduling/evictions.
- Disk/network usage of event shipping.
- Collector and detection engine p95/p99 latency.
- Behavior when SIEM/network is unavailable: bounded buffering, drop/retry; never exhaust node disk.

Benchmark only in approved staging/benchmark environments; never turn on full `openat` auditing across a production fleet "to see if it holds up."

### 11.5. Securing the Sensor Control Path

If an attacker gains `cluster-admin`/host-root or permission to edit DaemonSet configs, they can stop/disable sensors, alter rules, or delete logs without control-plane separation. Ensure:

1. Separation between sensor config owners and app deployers.
2. Admission/RBAC protecting DaemonSet and node access.
3. Signed runtime sensor images and protected registries.
4. Independent sensor heartbeats and tamper alerts.
5. Immutable/append-only log shipping per architecture.
6. Auditing of rule/config deployments and changes.
7. Alerts when a node loses sensor coverage or exhibits sustained output lag.

An agent self-reporting "healthy" is insufficient if a compromised agent/host controls that heartbeat; assess monitoring source trust.

## 12. Runtime Observability Tools: Falco, Tetragon, Tracee, and Choosing Sources

### 12.1. Pick Tools by Required Telemetry, Not by the "eBPF" Label

| Approach / project | Typical capability | What must be verified |
|---|---|---|
| **Falco** | Runtime threat detection from syscalls/plugin sources and rules using Falco fields/macros | Driver/kernel, ruleset version, plugin fields, sampling/event drops, and outputs |
| **Cilium Tetragon** | eBPF-based process/FS/network observability and certain enforcement/tracing policies per kernel/runtime support | Event type/selector scope, version/privileges, kernel/BTF, Pod metadata |
| **Aqua Tracee** | eBPF runtime security and tracing per event selection/signature support | Kernel compatibility, event fields, signature version, collection mode |
| **Linux Audit/auditd** | Audit records/syscall/path/credential observations per kernel rules | Audit rules/backlog, parser correlation, container enrichment |
| **Cilium/Hubble, CNI flow logs** | Network flows, policy verdicts, and endpoint identity per plugin | CNI/plugin compatibility, L3/L4/L7 coverage, NAT/sidecars |
| **Kubernetes API audit** | API server requests, `userInfo`, resources, stages, and authorization path | Audit policy, redaction, latency, and retention |
| **OpenTelemetry/collector** | Export, normalization, transport, trace/log/metric correlation | Does not generate kernel syscalls itself; needs sensor sources |

Never claim every project supports identical event fields or prevention features across all releases. Consult official documentation for the **exact deployed version**, kernel, privileges, Kubernetes distribution, and license/config.

### 12.2. Falco: Rules Require Knowing Field/Macro Sources

Training **reference example** for detecting shells in containers:

```yaml
# CONCEPTUAL FALCO-LIKE RULE.
# Do not apply verbatim: depends on Falco version,
# syscall event source, 'spawned_process' macro, and plugin/ruleset.
- rule: Unexpected shell in standard app container
  desc: Shell process in a workload that normally should not start one
  condition: >
    spawned_process and container
    and proc.name in (sh, bash, dash)
  output: >
    Possible unexpected shell in container
    (time=%evt.time container=%container.id proc=%proc.name
    parent=%proc.pname user=%user.name)
  priority: WARNING
  tags: [container, process, runtime]
```

Points to review:

- Is `spawned_process` defined/loaded in the active ruleset?
- Does `container` match the Falco version's macro/field condition?
- Could the shell process be a valid entrypoint, healthcheck, or batch Job?
- Are output fields supported by the driver/plugin and redacted?
- Should workload/class/namespace exceptions be added instead of alerting on every shell?
- Does the event capture exec success and complete process lineage?

**This lesson does not require installing Falco or loading rules onto a cluster.** This rule is for logic review; in production, validate syntax against your exact ruleset/vendor release rather than copy-pasting blindly.

### 12.3. Tetragon and `TracingPolicy`

Tetragon uses kernel/eBPF mechanisms to observe process execution and other activity, with CRDs/tracing policies varying by version. A logical policy template:

```yaml
# PSEUDOPOLICY. NOT A VALIDATED TracingPolicy API OBJECT.
policy_id: observe-standard-app-exec
scope:
  namespace: production-web
  workload_class: standard-app
signals:
  - process_exec
  - file_open_sensitive
  - network_connect_unexpected
action: alert
data:
  include: [timestamp, pod_uid, container_id, pid, exe, uid, outcome]
  exclude: [raw_env, credentials, file_content, packet_payload]
```

Do not apply this YAML as `kind: TracingPolicy`; schemas, selectors, hook types, and actions must match the **exact Tetragon version**. When enforcement features exist, evaluate deny/block latency and compatibility; never enable them on production nodes just to test an alert.

### 12.4. Falco vs. Tetragon vs. Auditd Is Not Strictly Either/Or

An organization might combine:

- Falco for rule-based alerts on unexpected process/file operations.
- Tetragon for process lineage and execution/security events on supported hooks.
- Cilium/Hubble for CNI flow verdicts and Pod network identity.
- Kubernetes API audit for RoleBindings, Pod creation, and `pods/exec`.
- Auditd for certain host-level authentication/filesystem syscall records.

The hardest part is normalizing identifiers, deduplicating, controlling event volume, and ensuring **the same action isn't captured three times and counted as three separate incidents**.

### 12.5. Signature-Based vs. Behavior/Baseline Detection

| Approach | Example | Strengths | Weaknesses |
|---|---|---|---|
| Signature/rule | Shell in app container | Clear rationale, easy to negative-test | Evasion via renaming/allowlists, false positives |
| Workload baseline | App only calls DB, now unfamiliar egress | Tailored to specific behavior | Cold starts, deployment changes, noisy workloads |
| Sequence/correlation | Shell → sensitive file → unexpected flow | Stronger context than single events | Missing events/time skew, causal ambiguity |
| Anomaly/ML | Unusual process tree in namespace | Can surface unscripted patterns | Explainability, drift, privacy, adversarial inputs |
| Integrity monitoring | Binary/config changed outside rollout | Anchored to desired state | Overlayfs/mount updates and approved changes |

Never use an anomaly score alone to delete a Pod automatically; require explainability, owner review, and severity policies.

### 12.6. Plugin Event Sources Need Not Be Syscalls

Some detection engines support multiple event sources; rules using Kubernetes audit/plugin fields are not runtime syscall rules. When reviewing a rule, always document:

- `source` and event semantics.
- Available fields/macros per plugin version.
- Agent/kernel privileges.
- Process/container identity completeness.
- Output privacy requirements.
- Test fixture event schema.

Never assume a rule is broken just because a field is blank: a plugin, version, or collector mapping may be missing.

## 13. Kubernetes API Audit: Correlating Admin Actions with Runtime Activity

### 13.1. Audit Policies Have Multiple Granularity Levels

Kubernetes API auditing can log at `None`, `Metadata`, `Request`, or `RequestResponse` per audit policy. Stages such as `RequestReceived`, `ResponseStarted`, `ResponseComplete`, and `Panic` appear depending on request/stage configuration.

**Data Risk:** Request/response bodies for Secrets or sensitive resources can contain tokens, passwords, or base64 values. For runtime monitoring, metadata-level logging for critical resources/actors is usually safer than full bodies unless security/legal controls permit otherwise.

### 13.2. API Operations That Should Emit Telemetry

| API operation | Runtime impact | Control/investigation |
|---|---|---|
| `CREATE Pod`/update Deployment | New Pods/processes on nodes | Check actor, image digest, admission, revisions |
| `pods/exec` / `pods/attach` | Interactive/runtime process access | Join with process tree and session approvals |
| `pods/ephemeralcontainers` | Debug container added to Pod | Check requester, RBAC, and runtime exec |
| `create/update RoleBinding` | Modifies Kubernetes API permissions | Correlate subsequent API calls/secret access |
| `create TokenRequest` | Issues projected token per permissions | Track audience/SA/TTL without logging token |
| `create/update Secret` | Credentials created/rotated | Metadata/audit policy; never log data |
| `update Namespace` labels | Alters PSA/admission scope | Policy bypass/drift detection |
| `create/update DaemonSet` | Agent host-level privileges may change | Review `hostPath`/caps/admission/owner |
| `create/update RuntimeClass` | Points to a new CRI handler | Cluster-scoped policy control |
| `delete Pod`/eviction | Runtime restart/cleanup | Distinguish response from process crash |

### 13.3. An API Audit Event Does Not Mean an Object Was Persisted

A `CREATE Pod` request can be rejected by RBAC or admission; audit at the applicable stage still records the attempt per policy. Never conclude a Pod was created solely from an audit event with `verb=create`: inspect `responseStatus`, stage, object UID, and live state/lifecycle.

### 13.4. Simplified Audit Record Without Sensitive Data

```json
{
  "apiVersion": "audit.k8s.io/v1",
  "kind": "Event",
  "level": "Metadata",
  "auditID": "synthetic-audit-001",
  "stage": "ResponseComplete",
  "requestURI": "/api/v1/namespaces/demo/pods",
  "verb": "create",
  "user": {
    "username": "system:serviceaccount:ci:deployer"
  },
  "objectRef": {
    "resource": "pods",
    "namespace": "demo",
    "name": "test-demo",
    "apiVersion": "v1"
  },
  "responseStatus": {"code": 201}
}
```

This is a **simplified fixture**; check official API docs and cluster config for real schemas/stages/fields. `code: 201` shows the request was accepted at the HTTP/API layer in this example; it **does not** prove containers actually started.

### 13.5. Cluster Audit Storage Is High-Sensitivity

Audit logs contain principal names, IP addresses, resource paths, error messages, and sometimes payloads. Enforce RBAC/ACLs, retention, mTLS, encryption at rest, tamper resistance, access logging, and tenant partitioning per policy. Never store full cluster audit logs where application developers can edit or delete them.

### 13.6. Runtime Alerts Should Link Back to Change History

When a new process appears inside a Pod:

1. Was there a Deployment rollout?
2. Did the image digest change?
3. Was there an authorized `kubectl exec`/ephemeral debug session?
4. Did a RoleBinding/SA/Namespace policy change just prior?
5. Was there an app traffic burst or another incident?
6. Was the runtime event an attempt or a success?

Never conclude "an attacker spawned the process" when clear evidence shows a healthcheck or newly approved Job.

## 14. Normalizing Event Schemas, Timestamps, and Attribution Quality

### 14.1. Preserve Raw Semantics Before Normalizing

A Linux Audit record and a CNI flow record do not share the same meaning; forcing both into `action=access` destroys investigative value. Schemas should separate:

- `kind`: `process.exec`, `file.open`, `network.flow`, `process.credential_change`, `k8s.audit`.
- `action`: exact syscall/API operation.
- `phase`: attempted/entry, exit, state change, completed.
- `outcome`: success/denied/error/unknown.
- `source`: kernel audit, eBPF sensor, CNI exporter, API audit.
- `entity`: process/container/pod/node/cloud principal.
- `quality`: truncation/sampling/attribution status.

### 14.2. Consistent Schema Naming

Example prefixes:

```text
event.id, event.kind, event.action, event.outcome,
event.occurred_at, event.ingested_at,
host.id, host.boot_id,
process.host_pid, process.pidns_pid, process.start_time_ns,
process.exe, process.uid, process.euid,
container.id, container.runtime,
k8s.cluster, k8s.namespace, k8s.pod.uid,
k8s.pod.name, k8s.container.name, k8s.service_account,
file.path, file.operation,
network.src.ip, network.dst.ip, network.dst.port,
event.quality.truncated, event.quality.attribution.
```

This is a self-defined suggested schema, not claiming strict compliance with OpenTelemetry semantic conventions or any ECS version. If adopting an existing standard schema, maintain **versioned mappings** and tests ensuring outcomes and sources are never lost.

### 14.3. Normalization Must Preserve Units

CPU/duration/bytes/exit codes have explicit units; timestamps have UTC and monotonic fields if supplied by the sensor. A unitless `duration: 50` easily breaks correlation. An integer `pid` lacking its namespace does too.

### 14.4. Never Turn `null` into `false`

| Data | Missing value | Explicit `false` value |
|---|---|---|
| `privileged` in Pod spec | Undeclared / API default | Explicitly `false` |
| `allowPrivilegeEscalation` | Unknown effective/default/PSA context | Explicitly `false` |
| `file.open.outcome` | Source sees entry only | Kernel exit reported denied |
| `network.policy_verdict` | Exporter lacks verdict | Explicitly denied/blocked |
| `process.euid_after` | Post-state not observed | Confirmed unchanged |
| `sensor.dropped_events` | Metric not provided | 0 dropped events with evidence |

An empty field is not proof of safety. When a sensor lacks support, tag `not_collected` instead of defaulting to `success=false` or `drops=0`.

### 14.5. Enrichment Must Record Provenance

A `k8s.pod.uid` field may originate from:

- Kernel cgroup metadata mapped directly by the sensor.
- Container runtime API.
- Kubernetes watch cache.
- Offline join inside the SIEM.

Record `enrichment_source` and update time when needed for investigations. If a stale cache from a Pod restart misassigns an event to the wrong tenant, caching lifecycle/invalidation becomes a security control.

### 14.6. Deduplication and Duplicate Delivery

Collectors may retry sending events when acknowledgments time out, delivering the same event multiple times. Design idempotent ingestion using source event ID/node/boot/session; when sources lack stable IDs, apply composite fingerprints carefully—**never drop two distinct real events just because they share a PID/command within the same second**.

### 14.7. Event Time vs. Host Clock Skew

If node-A runs +90 seconds fast, a network flow on node-B may appear "earlier" on a chart than a process exec on node-A even though the opposite occurred. Monitor NTP sync/clock offsets, retain raw host time, store ingest time, and attach time confidence. Timelines with uncertainty should report ranges rather than inferring causality from display order.

### 14.8. Schema Migration and Detector Versioning

When updating sensors, versions, or field names:

1. Preserve schema version fields.
2. Map old/new schemas in the pipeline.
3. Regression-test parsers/rules against fixture events.
4. Maintain side-by-side compatibility windows.
5. Alert on parse errors and null spikes.
6. Never silently drop unknown event kinds.
7. Document unit and field-semantic changes.

Historical incident investigations require knowing which rule/schema version was active when an event was recorded.

## 15. Detection Rule Design: Baselines, Confidence, and Exceptions

### 15.1. No Single Rule Fits Every Workload

A shell inside an `nginx` app container may be anomalous; a shell inside a CI build container is routine. A `chmod` in an immutable app image is suspicious; in a migration Job it is expected. An out-of-baseline TCP connection may be exfiltration, or a new service endpoint added after release.

**Detection rules must bind to workload class, business context, time windows, and outcomes.**

### 15.2. Building a Baseline Inventory

```yaml
# DOCUMENTATION FIXTURE; not a Kubernetes/Falco/Tetragon policy.
workload: orders-api
namespace: prod-orders
owner: team-orders
image_digest: sha256:APPROVED_DIGEST_PLACEHOLDER
identity:
  uid: 10001
  service_account: orders-app
processes:
  expected_executables:
    - /app/orders-server
  interactive_shell: not-approved
filesystem:
  writable:
    - /tmp
  sensitive_read_paths:
    - /app/config
  immutable:
    - /app/bin
network:
  egress_dependencies:
    - orders-database:5432
    - internal-telemetry:4317
privilege:
  privileged_container: false
  expected_uid_change: none
  expected_host_capabilities: none
response:
  on_unexpected_shell: alert-and-triage
```

A baseline expresses policy intent; reconcile it with actual runtime events and exception inventories. Never store raw credentials/values from configuration files inside baselines.

### 15.3. Prioritization Based on Risk + Corroboration

A qualitative ranking model:

```text
Priority increases when:
  sensitive workload / untrusted actor,
  successful unexpected operation,
  multiple independent signals,
  matching process + Pod UID + time,
  no approved change or maintenance,
  unusual network/secret/API activity.

Priority decreases / confidence becomes uncertain when:
  result is unknown or denied,
  sensor dropped events,
  process/PID attribution ambiguous,
  legitimate startup/maintenance explanation,
  only a shared IP/namespace matches.
```

Never replace human review with an unvalidated opaque score without a documented, tested methodology.

### 15.4. Sample Rules by Event Category

| Rule ID | Primary condition | How to reduce false positives |
|---|---|---|
| PROC-001 | Successful shell in unapproved standard app container | Parent, image, workload class, `pods/exec` audit |
| PROC-002 | Binary exec from writable path outside baseline | Digest/executable identity, approved install steps |
| FILE-001 | Successful write/rename in immutable app path | Deployment revision, updater PID, config projections |
| FILE-002 | Sensitive token path opened by unexpected executable | Outcome, path context, token injection/projection |
| NET-001 | New egress destination outside declared dependencies | Proxy/NAT, DNS, rollout, and approved changes |
| NET-002 | Unexpected outbound network flow bytes after sensitive file access | Causal uncertainty; flow payload unknown |
| PRIV-001 | Unexpected effective UID transition to 0 | User-namespace mapping, startup transitions, outcome |
| PRIV-002 | Unusual host privilege/namespace/mount op for an app | System agent exceptions, kernel support |
| API-001 | RoleBinding grants sensitive rights outside approval | Actor, policy owner, approved change ID |
| CORR-001 | Shell + sensitive-file open + unusual egress in same Pod/time | Join Pod UID/process lineage, account for lag |

### 15.5. Scoped Exceptions, Not "Mute Alerts" Regexes

An exception should look like:

```yaml
# DOCUMENTATION FIXTURE.
exception_id: RUNTIME-EXC-LAB-001
rule_id: PROC-001
namespace: prod-reports
workload: reports-migration-job
image_digest: sha256:APPROVED_MIGRATION_DIGEST
allowed_binary: /bin/sh
reason: "Approved one-time migration script"
owner: reports-platform
approver: security-oncall
expires_at: "2027-01-31T00:00:00Z"
evidence: "approved-change-reference"
scope_review: "before-every-next-deployment"
```

Never allowlist `sh` across all namespaces, or "all events from `kube-system`," just to lower alert counts. Every exception needs an expiry/review; actors must never be able to disable mandatory detection by setting an annotation like `security-skip=true`.

### 15.6. Run Rules in Audit-Only Mode Before Blocking

Workflow:

1. Write the hypothesis and event schema.
2. Unit-test using synthetic events covering positive, negative, and edge cases.
3. Run alert-only in staging (without killing Pods).
4. Measure detection coverage, event loss, false positives, and owner impact.
5. Validate triage playbooks and exception approvals.
6. If the product supports enforcement, test rollback and compatibility first.
7. Expand scope incrementally across canary/namespace tiers.
8. Revalidate after sensor, kernel, or workload upgrades.

Blocking a syscall or killing a Pod should happen only with risk-owner and platform approval; it can break applications or lose data.

### 15.7. Do Not Equate Detector Rules with Forensic Proof

Rule PROC-001 may be named "unexpected shell," yet it does not prove a user exploited a vulnerability. Rule FILE-002 may confirm a process tried opening a token, without proving the token was read. Rule NET-002 sees outbound bytes, without proving exfiltration. Alert text and incident narratives must accurately distinguish **what was observed**, **what is inferred**, and **what remains unknown**.

## 16. Twenty Common Monitoring Use Cases

| Use case | Signal | Secondary evidence | Caution |
|---|---|---|---|
| Out-of-baseline shell | `execve` success, parent | Pod image/entrypoint, `pods/exec` audit | Legitimate debug/entrypoint |
| Admin tool invoked | Process exec of admin binary | Change ticket, SA/actor | Binary name does not prove intent |
| New process from writable mount | Executable path and exec | Mount/readOnly/creator process | Path aliases/overlayfs |
| Suspected file tampering | Successful write/rename/unlink | Image digest, deployment revision | FD/path mapping |
| Token path access | File open/LSM event | SA token mount, eUID, intended process | Attempt vs. actual read |
| Group permission change | `chmod/chown` success | Data owner, migration Job, ACL | May be legitimate repair |
| Privilege transition | UID/GID change outcome | Userns, `no_new_privs`, parent | Host root ≠ container root |
| Capability operation | `capset/prctl`/kernel operation | Effective caps, workload class | Not all calls are elevation |
| Namespace manipulation | `unshare/setns` | Pod privileges, approved agent | Some tools do this legitimately |
| Host mount interaction | Mount/file operations | Pod `hostPath`, runtime/node audit | Namespace/path context |
| Unexpected public egress | Socket/flow | CNI verdict, DNS, rollout | May be a new dependency |
| External DNS anomaly | DNS logs | Proxy/SNI/flow | DNS query ≠ connection |
| Large outbound transfer | Flow bytes | Application logs, DLP policy | Bytes ≠ sensitive content |
| API RoleBinding drift | Kubernetes audit | GitOps/approval record | API actor vs. runtime actor |
| New privileged Pod | Pod CREATE/admission/runtime | Controller owner, exception | Existing Pods may predate rule |
| Interactive exec session | `pods/exec` audit + process | Operator identity/session approval | Missing exec event ≠ no action |
| Unexpected CI runtime process | Exec + image/tag | PR trust, runner identity | Build tools execute many binaries |
| Crypto-mining suspicion | CPU/network/process patterns | Image and app baseline | CPU burst alone insufficient |
| Sensor stop/tamper | Missing heartbeat/events, agent update | Node health, RBAC/audit | Node offline vs. attacker |
| Short-lived suspicious Pod | Pod create/delete + runtime events | UID/cache/lifecycle, image digest | Missing startup events possible |

**Do not treat a use-case name as having active detection**: each row requires its own implementation, event-source coverage, false-positive evaluation, owner, and runbook.

## 17. Protecting Telemetry Data: Logs Can Become a New Secret Store

### 17.1. Why Are Runtime Events Sensitive?

Process arguments, environments, file paths, network DNS names, and Kubernetes metadata can contain:

- Access tokens accidentally passed on the command line.
- Database connection URLs containing passwords.
- API keys in flags, env vars, or file paths.
- Usernames, customer IDs, tenant identifiers.
- Internal service names and infrastructure addresses.
- ServiceAccount names/RoleBindings and audit metadata.
- Secrets when tools are dangerously configured to capture file contents or payloads.

An over-collecting security pipeline accessible to too many people increases blast radius. **Minimizing data at the source** is far better than "logging everything and redacting later via a SIEM query."

### 17.2. Collect Minimum Necessary Data

| Field | Investigative value | Risk | Mitigation |
|---|---|---|---|
| Executable path | Identify out-of-baseline processes | Exposes internal paths/tenant names | Normalize or scope access |
| Full `argv` | Aids some detections | May contain passwords/tokens | Disable or redact sensitive flags; prefer `proc.name`/`exe` |
| Full environment | Rarely needed | Contains secrets | Do not collect by default |
| File path | Detect sensitive path access | User/customer names in paths | Path categories/templates/hashed paths |
| File contents | Conditional forensics | Leaks entire datasets | Do not collect in routine monitoring |
| Network 5-tuple | Egress detection | Infrastructure topology/IP privacy | RBAC, TTL, truncate/hash per policy |
| HTTP URL/query | App request context | Tokens/PII in query strings | Strip query/headers or redact |
| Kubernetes audit body | Forensic details | `Secret.data`, credentials | `Metadata` level, scoped exceptions |
| Pod UID/image digest | Correlation | Internal infrastructure context | Retention/access partitions |

### 17.3. Redaction Before and After Enrichment

Layered data design:

1. **Sensor collection:** Capture only needed fields; omit env and file payloads.
2. **Collector privacy filter:** Normalize token patterns, truncate paths/argv per policy; never dump raw records on parse errors.
3. **Enrichment:** Attach Pod/tenant IDs from trusted sources; restrict access to sensitive labels.
4. **Storage:** Encryption, tenant-aware RBAC, retention, tamper resistance.
5. **Exports/incident tickets:** Contain only metadata and references; never copy raw secrets.

If raw high-fidelity events must be stored for forensics, isolate them in a restricted tier with approvals and short TTLs, closed to ordinary developers.

### 17.4. Redaction Is Not Just a Token Regex

A password might appear:

- Inside `--password=value`.
- In a URL `https://user:pass@host`.
- Inside base64 or custom token formats.
- Split across multiple `argv` elements.
- As an encoded customer name/ID.
- Inside custom application flags.

Hand-written regexes rarely guarantee 100% coverage. The best mitigation strategy is **never placing secrets on command lines**, restricting `argv`/`env` capture, using field allowlists, data classification, and access controls.

### 17.5. Multi-Tenant Observability

One tenant must not view processes, paths, or DNS lookups of another tenant simply because they share a node sensor. Enforce tenant/project/scope RBAC at the backend, constrain console/export tokens, audit access, and restrict cross-tenant search. SOC/platform staff may hold wider views strictly under approved roles.

### 17.6. Retention Aligned with Investigation Needs

Balance retention against:

- Event sensitivity.
- Security, audit, and regulatory requirements.
- Event rate and storage cost.
- Ability to investigate late-discovered incidents.
- Data-subject and tenant obligations.
- Right-to-delete or legal holds where applicable.

Do not set "retain 365 days" as a blanket global default. Define organizational policy with tiered durations across raw, detailed, and aggregated data. For long-term evidence retention, keep sanitized aggregates/metadata rather than raw `argv`.

### 17.7. Log Integrity and Chain of Custody

For incident usability:

- Record source, node, collection time, and schema version.
- Protect timestamps and ingestion provenance.
- Protect access logs and use write-once/immutable stores where feasible.
- Hash/sign bundles when handing off to forensics per procedure.
- Separate SIEM/admin roles from workload owners when required.
- Record gaps/drops and never arbitrarily edit or delete raw evidence.

A checksum protects the integrity of an existing bundle; it does not prove the sensor captured every event originally.

### 17.8. Access to Node Sensors Is High-Value Access

A sensor capable of observing processes and filenames across every tenant on a node effectively holds broad host visibility. Restrict who can:

- Modify DaemonSet image, config, or privileges.
- Change event filters or rules.
- Read raw telemetry.
- Stop the agent or flush buffers.
- Configure export destinations or webhooks.
- Execute commands inside sensor Pods or on hosts.

Audit these administrative actions separately; preventing telemetry exfiltration is part of security design.

## 18. Performance, Event Loss, and Operational Reliability

### 18.1. What Happens When a Node Emits High Event Volume?

An application creating many small files or spawning rapid subprocesses can emit thousands of syscall events/sec. If a sensor captures every `openat`/`write`/`connect` and the collector lags:

- Ring/perf buffers can overflow.
- User-space consumers fail to drain quickly enough.
- Backpressure propagates to queues/collectors/stores.
- Agent CPU/memory spikes, risking throttling or OOM.
- SIEM ingestion lag climbs; alerts arrive late.
- Correlation rules miss half of an event chain.

That is why **source-level filtering by workload/risk, drop measurement, and burst testing** beat unbounded full capture.

### 18.2. SLOs to Define

| SLO/metric | Question | Notes |
|---|---|---|
| Node sensor coverage | What share of expected Linux nodes have a healthy sensor? | Exclusions/VM guests explicit |
| Hook attach success | How many event classes are actively observed? | Kernel/BTF/privileges |
| Event drop/loss | How many lost per source/buffer? | Zero count needs supporting metrics |
| Event ingestion lag | `ingested_at - occurred_at` p50/p95/p99? | Clock skew can distort |
| Parse failures | How many events failed normalization? | Alerts on schema drift |
| Metadata enrichment success | Share of events resolving Pod UID? | Short-lived workloads/loops |
| Alert delivery latency | How long until events reach the SOC? | End-to-end, not just sensor |
| Detection recall on fixtures | Do positive tests alert? | Synthetic coverage only |
| False positive rate | Share of alerts confirmed benign by owners? | Needs sampling/triage policy |
| Agent resource usage | CPU/memory/storage/network overhead | Baseline under load |
| Retention/access | Sufficient evidence retained without leaking data? | Security + compliance |
| Heartbeat/tamper | Which sensors are absent/failing long-term? | Independent view if available |

Never set arbitrary thresholds like "100% event capture on every node" when kernels/sources cannot guarantee it; set measurable targets and document exceptions.

### 18.3. Loss Counters Are Not Always Uniform

Depending on the tool:

- Kernel ring buffer lost events.
- Perf buffer lost samples.
- Userspace queue drops.
- Throttled/sampled events per filter.
- Collector parse or export failures.
- Backend ingestion rejections.

Counters must be **attributed to each layer**; "Falco drops = 0" does not mean the collector or SIEM received everything. Lack of a loss metric on a sensor must never be interpreted as `loss=0`.

### 18.4. Sizing for Peak, Not Just Average

```text
Example sizing worksheet (illustrative):
  Nodes: 50
  Average events/node/sec: 150
  Burst events/node/sec: 1,000
  Average normalized bytes/event: 500

Average raw ingest:
  50 * 150 * 500 = 3,750,000 bytes/sec

Simultaneous burst:
  50 * 1,000 * 500 = 25,000,000 bytes/sec

Before considering metadata/index, compression, replication, retries,
queue overhead, retention, and real workload characteristics.
```

Do not treat worksheet numbers as capacity recommendations for a real cluster. When pipelines struggle with bursts, apply selective collection, traffic shaping, tiered retention, queue sizing, and risk-based rules; never silently drop critical event classes.

### 18.5. Sensor Outages Must Be Treated as Security Signals

```text
Expected:
  Every node has sensor version approved and heartbeat < threshold.

Observed:
  Sensor on node-a stopped reporting for 12 minutes.

Investigation:
  Node down? Network partition? DaemonSet upgrade?
  Agent crash? RBAC/config changed? Host compromise?
  CNI/collector outage? Time skew?

Do not assume compromise; do not assume healthy.
```

Absent telemetry requires its own alert and investigation, distinguishing maintenance/node scale-in from monitoring tampering.

### 18.6. Protecting Nodes from Monitoring Overload

- Set reasonable agent CPU/memory limits and assign approved platform priority classes.
- Never allow unbounded host disk buffering for logs.
- Enforce spool quotas, drop policies, and metrics.
- Optimize rules/filters and avoid excessive wildcard file watches.
- Use batching/compression while preserving event IDs and outcomes.
- Plan backend autoscaling/capacity and circuit breakers.
- Test upgrade/rollback/rollout ordering.
- Never retry infinitely in ways that saturate networks or storage.

If the sensor itself destabilizes nodes, that is a system safety issue to resolve—not merely "a slow dashboard."

### 18.7. eBPF Runtime Sensors and Linux Kernel Upgrades

On every node image/kernel change:

1. Verify BTF/tracepoint/kprobe support.
2. Confirm sensor kernel program load/attach success.
3. Run synthetic process/file/network/privilege fixtures in a sandbox.
4. Compare event schemas/fields/outcomes.
5. Measure drops and agent overhead.
6. Verify Pod UID/cgroup mappings and guest VM coverage.
7. Maintain a canary node pool and rollback plan.

A DaemonSet Pod `Running` while eBPF attachment failed creates a **silent visibility gap**.

## 19. Synthetic Event Dataset for Analysis Practice

### 19.1. Purpose of the Dataset

To practice without running eBPF or touching real Pods, use a set of **synthetic records** containing correlation keys. Each record below is a training fixture, not a cluster log. None contain secrets, file contents, or network payloads.

### 19.2. 8-Record Dataset (JSON Lines)

```jsonl
{"event_id":"e01","time":"2026-12-14T09:00:00Z","kind":"process.exec","pod_uid":"p-web-01","container_id":"c-web-01","pid":20,"exe":"/app/web","outcome":"success"}
{"event_id":"e02","time":"2026-12-14T09:01:00Z","kind":"process.exec","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"parent_exe":"/app/web","exe":"/bin/sh","outcome":"success"}
{"event_id":"e03","time":"2026-12-14T09:01:03Z","kind":"file.open","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"path":"/app/private/config.yaml","outcome":"success"}
{"event_id":"e04","time":"2026-12-14T09:01:05Z","kind":"network.connect","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"dest_ip":"198.51.100.25","dest_port":443,"outcome":"success"}
{"event_id":"e05","time":"2026-12-14T09:01:08Z","kind":"process.credential_change","pod_uid":"p-web-01","container_id":"c-web-01","pid":31,"requested_euid":0,"outcome":"denied"}
{"event_id":"e06","time":"2026-12-14T09:02:00Z","kind":"process.exec","pod_uid":"p-job-02","container_id":"c-job-02","pid":13,"exe":"/bin/sh","outcome":"success"}
{"event_id":"e07","time":"2026-12-14T09:02:01Z","kind":"file.write","pod_uid":"p-job-02","container_id":"c-job-02","pid":13,"path":"/tmp/report.txt","outcome":"success"}
{"event_id":"e08","time":"2026-12-14T09:03:00Z","kind":"network.flow","pod_uid":"p-web-01","container_id":"c-web-01","dest_ip":"198.51.100.25","dest_port":443,"bytes_out":1024,"outcome":"observed"}
```

Every line includes UTC `time`, a unique event ID, Pod UID, and container ID. These records intentionally **omit** host boot ID, PID start time, network policy verdict, and full process lineage. In real systems, such omissions limit join confidence even though the fixture illustrates the logic.

### 19.3. Two Workload Baselines

```yaml
# DOCUMENTATION FIXTURE.
workloads:
  p-web-01:
    class: standard-web
    expected_executables: ["/app/web"]
    allowed_writes: ["/tmp"]
    allowed_egress:
      - "192.0.2.55:5432"
    privilege_transitions: []
  p-job-02:
    class: approved-batch
    expected_executables: ["/bin/sh"]
    allowed_writes: ["/tmp"]
    allowed_egress: []
    privilege_transitions: []
```

`p-web-01` shows an investigatable sequence `e02`/`e03`/`e04`/`e05`; `p-job-02` running a shell and writing `/tmp` fits the Job baseline. **Do not** treat `e08` as proof that `config.yaml` contents were exfiltrated: the flow records only 1,024 outbound bytes per the fixture.

### 19.4. Expected Interpretation Matrix

| Event ID | Observation | Interpretation |
|---|---|---|
| e01 | Expected web server executable | Benign baseline, no alert |
| e02 | Shell success, parent web server | PROC-001 candidate |
| e03 | Config file open success | FILE-002 candidate, check data classification |
| e04 | Connect to unexpected public IP | NET-001 candidate |
| e05 | Requested eUID 0 denied | PRIV-001 attempt, **not elevated** |
| e06 | Shell in approved batch Job | Benign/scoped exemption |
| e07 | Write under `/tmp` by approved Job | Benign if path/actor match |
| e08 | Outbound bytes on flow from web Pod | Raises investigation priority, does not prove contents |

### 19.5. Limitations of the Fixture

This dataset does not prove `e02` was triggered by an HTTP request, `e03` read specific bytes, `e08` transmitted the config, or `e05` escalated UID. It supports **detection logic exercises only**. Real investigations require sensor health, event source semantics, app traces, network policies, API audit logs, and verification.

## 20. Safe Testing Workflow for Runtime Monitoring

### 20.1. Lab Organization Principles

Labs in this lesson are tiered:

- **Offline:** Reading synthetic data, tables, or Python standard-library code with no network access.
- **Local benign:** Operating strictly within a learner-owned temporary directory with unprivileged processes, if executed locally.
- **Kubernetes sandbox read-only:** Using `kubectl auth can-i`, `kubectl get`/JSONPath within granted permissions.
- **Optional canary sensor validation:** Only when the platform owner has deployed a sensor in a sandbox and provides redacted telemetry.

**Never install Falco/Tetragon/auditd, modify Linux audit rules/kernel settings, run privileged DaemonSets, expose Docker sockets, or create network exfiltration labs on production.**

### 20.2. Four-Dimensional Verification Sequence

1. **Positive:** Matching synthetic events produce the expected alert.
2. **Negative:** Legitimate workload behavior is not misflagged.
3. **Edge cases:** Missing outcomes, timestamp skew, drops, PID reuse, absent Pod UID.
4. **Observability health:** Sensor/collector coverage and event drops are recorded rather than inferred from zero alerts.

### 20.3. Lab Evidence Submission Format

```text
Lab ID:
  ...
Fixture version and inputs:
  ...
Expected detections:
  ...
Observed detections (if run):
  ...
False positive tests:
  ...
Missing-field/loss tests:
  ...
Security/privacy assessment:
  ...
Limitations of the evidence:
  ...
Reviewer:
  ...
```

Only record **actual observed results** if you ran the tests in an appropriate environment. Output printed in this document is **expected output**, not proof tests ran on a real cluster.

## 21. Lab A — Manual Analysis of Process, File, Network, and Privilege Events

### 21.1. Objective

Lab A is **100% offline**—no cluster, Docker, Python, or admin rights needed. Use the eight synthetic events in Section 19 to produce an evidence-based report without reading file contents, secrets, or network payloads.

### 21.2. Step A1 — Categorization

Create a table:

| Event ID | Assumed source | Category | Outcome | Pod UID | Needs investigation? |
|---|---|---|---|---|---|
| e01 | Process sensor | Process exec | success | p-web-01 | No, baseline |
| e02 | Process sensor | Process exec | success | p-web-01 | Yes |
| e03 | File sensor | File open | success | p-web-01 | Yes, per classification |
| e04 | Socket sensor | Network connect | success | p-web-01 | Yes |
| e05 | Credential sensor | Credential change attempt | denied | p-web-01 | Yes, though did not become root |
| e06 | Process sensor | Process exec | success | p-job-02 | No, approved Job |
| e07 | File sensor | File write | success | p-job-02 | No, path in allowlist |
| e08 | CNI exporter | Network flow | observed | p-web-01 | Adds context, lacks PID attribution |

Fill in missing assumed `source_version`/`metadata_quality` columns to see why real-world sources need richer metadata.

### 21.3. Step A2 — Group Events by Pod and Process

Draw the sequence:

```text
Container c-web-01 / Pod p-web-01:
  e01: normal web app starts
  e02: web app -> shell
  e03: shell PID 31 opens /app/private/config.yaml
  e04: shell PID 31 connects external IP:443
  e05: same PID requests eUID 0, denied
  e08: Pod-level outbound flow, PID attribution missing
```

**Do not** inject an assumption that "the shell transferred the config externally"; `e08` carries only flow bytes and lacks process identity. Records with PID 31 also lack start times, so they are trustworthy only within this single synthetic fixture/time window.

### 21.4. Step A3 — Separate Three Conclusion Types

- **Observed:** `e02` shell exec success, `e03` file open success, `e04` connect success, `e05` UID change denied.
- **Inferred:** Sequence likely violates the web service's baseline.
- **Unknown:** Who issued the command, what data was transferred, whether RCE occurred, and whether any privilege escalation succeeded (`e05` shows that attempt was denied).

### 21.5. Step A4 — Evaluate the Negative Case

For `e06`/`e07`, do not label them malicious merely for running a shell and writing a file. The Job baseline permits `/bin/sh` and `/tmp/report.txt`. If a policy change causes trusted Jobs to alert, flag it as a false positive rather than deleting evidence or adding a namespace-wide allowlist.

### 21.6. Step A5 — Open Questions

1. If `e03` had `outcome: denied`, how would alert severity change?
2. If `e04` were missing due to sensor drops, could you conclude no egress occurred?
3. If `e02` and `e04` came from different container IDs in the same Pod, could they belong to the same process?
4. If `e08` were logged 2 minutes late, which timestamp should you compare?
5. If a `pods/exec` audit by an authorized SRE appeared at 09:00:59, how would that affect triage?
6. If a newly rolled-out image introduced a legitimate healthcheck shell, how should the exception be scoped?
7. If the web Pod belonged to a sensitive tenant, which priority aspects should increase?
8. Which fields could hold secrets and must be excluded from incident tickets?

### 21.7. Core Answer

A strong correlation alert concludes **a suspicious sequence requiring investigation occurred**, explicitly stating source/outcome/uncertainty without claiming data leakage or privilege escalation absent proof. Negative cases `e06`/`e07` must not alert under the given baseline.

## 22. Lab B — Correlation Detector in Python Standard Library (Offline)

### 22.1. Scope

This program uses **in-memory hardcoded fixtures**, opens no files, calls no APIs, makes no network connections, installs no packages, and executes no monitoring syscalls. The lesson author **only drafts the example and does not run Python**. Learners may save it as `runtime_event_lab.py` in a personal study directory and run it with Python 3 supporting f-strings and the standard library.

Goals simulated:

- Correlation by Pod UID, container ID, and PID.
- Events within a 15-second window.
- Successful out-of-baseline shell execution.
- **Successful** file open on a sensitive path.
- Out-of-baseline connection.
- Denied eUID elevation recorded as an **attempt**, not a success.
- Legitimate batch Job shell does not raise an alert.
- Negative tests do not confuse events across containers or denied outcomes.

### 22.2. Complete Script

```python
#!/usr/bin/env python3
"""Synthetic runtime telemetry lab; no filesystem writes/network/API calls."""

from datetime import datetime


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


events = [
    dict(id="e01", time="2026-12-14T09:00:00Z",
         kind="process.exec", pod="p-web-01", container="c-web-01",
         pid=20, exe="/app/web", outcome="success"),
    dict(id="e02", time="2026-12-14T09:01:00Z",
         kind="process.exec", pod="p-web-01", container="c-web-01",
         pid=31, exe="/bin/sh", parent_exe="/app/web",
         outcome="success"),
    dict(id="e03", time="2026-12-14T09:01:03Z",
         kind="file.open", pod="p-web-01", container="c-web-01",
         pid=31, path="/app/private/config.yaml", outcome="success"),
    dict(id="e04", time="2026-12-14T09:01:05Z",
         kind="network.connect", pod="p-web-01", container="c-web-01",
         pid=31, dest_ip="198.51.100.25", dest_port=443,
         outcome="success"),
    dict(id="e05", time="2026-12-14T09:01:08Z",
         kind="process.credential_change", pod="p-web-01",
         container="c-web-01", pid=31, requested_euid=0,
         outcome="denied"),
    dict(id="e06", time="2026-12-14T09:02:00Z",
         kind="process.exec", pod="p-job-02", container="c-job-02",
         pid=13, exe="/bin/sh", parent_exe="/app/approved-job",
         outcome="success"),
    dict(id="e07", time="2026-12-14T09:02:01Z",
         kind="file.write", pod="p-job-02", container="c-job-02",
         pid=13, path="/tmp/report.txt", outcome="success"),
]

BASELINES = {
    "p-web-01": {
        "kind": "standard-web",
        "shell_parent": "/app/web",
        "sensitive_paths": {"/app/private/config.yaml"},
        "allowed_egress": {("192.0.2.55", 5432)},
    },
    "p-job-02": {
        "kind": "approved-batch",
        "shell_parent": None,
        "sensitive_paths": set(),
        "allowed_egress": set(),
    },
}


def within(event, pivot, seconds=15):
    delta = (ts(event["time"]) - ts(pivot["time"])).total_seconds()
    return 0 <= delta <= seconds


def same_process(event, pivot):
    # Real systems ALSO need host node, pid namespace and process start time.
    return (
        event.get("pod") == pivot.get("pod")
        and event.get("container") == pivot.get("container")
        and event.get("pid") == pivot.get("pid")
    )


def analyze(records):
    findings = []
    for pivot in records:
        if pivot.get("kind") != "process.exec":
            continue
        if pivot.get("outcome") != "success":
            continue
        if pivot.get("exe") not in {"/bin/sh", "/bin/bash", "/bin/dash"}:
            continue

        baseline = BASELINES.get(pivot.get("pod"))
        if not baseline or baseline["kind"] != "standard-web":
            continue
        if pivot.get("parent_exe") != baseline["shell_parent"]:
            continue

        related = [
            e for e in records
            if e is not pivot
            and same_process(e, pivot)
            and within(e, pivot)
        ]

        file_access = [
            e["id"] for e in related
            if e.get("kind") == "file.open"
            and e.get("outcome") == "success"
            and e.get("path") in baseline["sensitive_paths"]
        ]
        network = [
            e["id"] for e in related
            if e.get("kind") == "network.connect"
            and e.get("outcome") == "success"
            and (e.get("dest_ip"), e.get("dest_port"))
            not in baseline["allowed_egress"]
        ]
        denied_privilege = [
            e["id"] for e in related
            if e.get("kind") == "process.credential_change"
            and e.get("requested_euid") == 0
            and e.get("outcome") == "denied"
        ]

        findings.append({
            "pod": pivot["pod"],
            "pivot": pivot["id"],
            "sensitive_file": file_access,
            "unexpected_egress": network,
            "denied_euid0_attempt": denied_privilege,
        })
    return findings


findings = analyze(events)
assert len(findings) == 1
assert findings[0]["pivot"] == "e02"
assert findings[0]["sensitive_file"] == ["e03"]
assert findings[0]["unexpected_egress"] == ["e04"]
assert findings[0]["denied_euid0_attempt"] == ["e05"]
print("web findings:", findings[0])

# Negative: a denied file-open attempt is NOT a successful file open.
denied_file = dict(events[2], outcome="denied")
with_denied_file = [*events[:2], denied_file, *events[3:]]
assert analyze(with_denied_file)[0]["sensitive_file"] == []

# Negative: an identical PID in another container is NOT the same process.
other_container = dict(events[3], container="c-other")
with_other_container = [*events[:3], other_container, *events[4:]]
assert analyze(with_other_container)[0]["unexpected_egress"] == []

# Negative: an approved batch shell is NOT an unexpected web shell.
assert all(row["pod"] != "p-job-02" for row in findings)

# Negative: no observed egress event does not prove no egress occurred.
without_network = [e for e in events if e["id"] != "e04"]
assert analyze(without_network)[0]["unexpected_egress"] == []

print("LAB PASS")
```

### 22.3. Expected Output

```text
web findings: {'pod': 'p-web-01', 'pivot': 'e02', 'sensitive_file': ['e03'], 'unexpected_egress': ['e04'], 'denied_euid0_attempt': ['e05']}
LAB PASS
```

**Note:** Output above is the **expected** result when running the script as written; it is not an execution result from the author on the learner's machine. The script contains only fixtures and cannot prove a real workload was attacked.

### 22.4. Why Does the Script Deliberately Not Conclude Exfiltration?

- `file.open` success does not tell you which bytes were actually read.
- `network.connect` success does not tell you what content was sent.
- Network flow `e08` reports bytes, yet has no PID and could belong to another process in the Pod.
- Same PID within a short window is still uncertain without process start time, host boot ID, and PID namespace.
- An RCE-compromised process can still abuse ordinary allowed app APIs.

In real systems, confidence requires data sources, process lineage/FD flows, timestamps, app request traces, network context, and analyst review.

### 22.5. Extension Tasks

1. Add `process_start_time_ns` and `node_boot_id` fields to fixtures; update `same_process`.
2. Add an egress event with the same PID 30 seconds after pivot; ensure it does not match the 15-second window.
3. Change `network.connect.outcome` to `denied`; ensure it is not logged as established.
4. Add an event from a different Pod sharing the same IP; ensure it does not match.
5. Add `quality.sensor_drops=unknown` and emit status `INSUFFICIENT_EVIDENCE`.
6. Add a `process.exec` shell inside an approved maintenance interval with a scoped exception.
7. Add a network `flow` containing only Pod UID and model weaker correlation confidence.
8. Add an out-of-order timestamp test from clock skew; do not "fix" it by sorting solely on ingestion time while ignoring source time.
9. Add JSON output omitting arguments, env, and file contents.
10. Write a 200–300 word report distinguishing *observed, inferred, and unknown*.

### 22.6. Why Not Use This Simulator as a Production Detector?

The script observes no kernel, has no live event stream, and does not handle real PID reuse, namespace mapping, rate limiting, duplicate delivery, JSON schema migration, event loss, signed telemetry, or SIEM privacy. It is solely a **unit test of correlation logic**. Production requires real sensor capabilities/versions and end-to-end validation.

## 23. Lab C — Safe Local Process/File Activity and Observation Limits

### 23.1. Prerequisites

Lab C is **optional** on the learner's own Linux sandbox machine. It requires no root, `sudo`, privileged containers, kernel tracing, audit rules, or networking. Operate strictly inside a **newly created** temporary directory you own; never touch host paths or company data.

If no Linux shell is available or you are not permitted to execute programs, complete Labs A–B or analyze the commands below on paper.

### 23.2. Generate Benign Activity

```bash
# Run only on your personal Linux sandbox.
# Create a safe temporary directory owned by the current user.
lab_dir="$(mktemp -d)"
printf 'runtime-observability-lab\n' > "$lab_dir/demo.txt"

# Inspect identity and metadata of ONLY the file you just created.
id
stat "$lab_dir/demo.txt"
cat "$lab_dir/demo.txt"

# Change permissions of only the lab file (never touch system files).
chmod 600 "$lab_dir/demo.txt"
stat "$lab_dir/demo.txt"

# Spawn a benign subprocess.
sh -c 'printf "benign-process-exec\n"'

# Clean up ONLY the lab file and directory after verifying the path yourself.
rm -- "$lab_dir/demo.txt"
rmdir -- "$lab_dir"
```

**Limitations:** These commands illustrate activity and are **not commands executed by the author**. The final `rm` targets only the file and directory created by the lab itself, yet you must verify `lab_dir` points to your sandbox; never turn it into `rm -rf` on other paths. If you prefer manual cleanup, omit the last two commands and manage the synthetic data yourself.

### 23.3. Expected Signals If a Suitable Sensor Is Present

| Action | Possible event | What must NOT be promised |
|---|---|---|
| `mktemp` | Process exec and file/dir create | Hooks/filters might not capture it |
| `printf > file` | Shell exec/file open/write | File-write detail varies by sensor/FD |
| `stat` | Process exec and metadata-related syscalls | Not guaranteed every `stat` is logged |
| `cat` | Exec and file open/read | Should not log file contents |
| `chmod 600` | Exec and successful `chmod`/`fchmod` syscall | App/container namespace attribution needs context |
| `sh -c ...` | Shell exec/child process | Process timing and PID reuse need handling |
| `rm`/`rmdir` | Unlink/rmdir operations | May go unlogged if no rule matches |

Because no sensor is installed or assumed in this lab, **do not claim** these events were captured. The goal is connecting Linux actions to observable event categories.

### 23.4. Recording Results

```text
Benign action:
  create demo.txt
Expected OS operation category:
  file create/open/write
Did a configured sensor actually record it?:
  NOT TESTED unless authorized sensor output exists
What does a successful file-open event prove?:
  File descriptor acquired; not that specific bytes were exfiltrated
Privacy:
  File content is synthetic and not sent to telemetry
```

### 23.5. No Real Privilege Escalation Testing Required

This lab does not run `sudo`, alter `setuid` bits, grant Linux capabilities, invoke `chroot`/`unshare`/`setns`, or mount host paths. Privilege escalation concepts are studied through event fixture `e05` and distinguishing `denied` vs. `success`, avoiding "live attack testing" to meet learning goals.

### 23.6. Optional Supplemental Read-Only Local Docker Check

Only if you have your own Docker sandbox and permission to query the daemon:

```bash
# Metadata of authorized containers; requires no docker.sock mount.
docker ps --format 'table {{.Names}}\t{{.ID}}\t{{.Image}}\t{{.Status}}'

# For a container you own:
docker inspect --format '{{.Id}} {{.State.Status}} {{.Config.User}}' LAB_CONTAINER_NAME
```

**Note:** Membership in the `docker` group on a rootful daemon carries very high system privilege; never add yourself to the `docker` group or mount the socket to complete this lab. `docker ps`/`inspect` do not provide full `process.exec`/file/network syscall histories. Never dump full `docker inspect` output, as it may expose environment secrets.

## 24. Lab D — Kubernetes Metadata and Runtime Alerts in a Sandbox (Read-Only)

### 24.1. Mandatory Prerequisites

- Namespace `runtime-monitoring-lab` already exists and the platform owner granted appropriate read access.
- The Kubernetes cluster is a dedicated lab; never use production or someone else's kubeconfig.
- Do not change audit policies, install DaemonSets, grant `cluster-admin`, or modify nodes/`sysctl`.
- If Falco/Tetragon/CNI agents exist, the operator provides **sanitized sample alerts** or a read-only dashboard.
- Never run `kubectl exec` into a real container just to spawn a shell for an event; use offline fixtures or an owner-approved canary.

### 24.2. Step D1 — Verify Principal Permissions

```bash
# Query RBAC only; do not modify Roles/Bindings.
kubectl auth can-i get pods -n runtime-monitoring-lab
kubectl auth can-i get events -n runtime-monitoring-lab
kubectl auth can-i get deployments -n runtime-monitoring-lab
```

If `no` or `Forbidden`, stop querying and use fixtures. Never borrow `cluster-admin` or impersonate another ServiceAccount to fetch telemetry.

### 24.3. Step D2 — Fetch Scoped Pod Metadata

```bash
# Pod name/UID/node/SA: never pull env/tokens or secret data.
kubectl get pod POD_NAME -n runtime-monitoring-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.spec.serviceAccountName}{"\n"}'

# Container names and IDs (may be empty if not yet started).
kubectl get pod POD_NAME -n runtime-monitoring-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.restartCount}{"\n"}{end}'
```

Never paste full `kubectl get pod -o yaml` into public tickets; annotations or Pod specs can hold sensitive info. The output above supplies correlation metadata, **not confirmation that an exec event was observed**.

### 24.4. Step D3 — Fetch Events for Lifecycle Context

```bash
# Kubernetes Events only explain lifecycle, never replace syscall auditing.
kubectl get events -n runtime-monitoring-lab \
  --field-selector involvedObject.name=POD_NAME \
  --sort-by=.lastTimestamp
```

Kubernetes Events have TTLs/aggregation and provider-specific behavior, not full Pod history. Where Events APIs or field selectors vary across environments, consult the platform runbook and never equate "no Events" with "no anomalous activity."

### 24.5. Step D4 — Join with Provided Event Fixture

Suppose the operator provides a redacted alert:

```json
{
  "event_id": "synthetic-alert-021",
  "source": "runtime-sensor-sandbox",
  "kind": "process.exec",
  "occurred_at": "2026-12-14T10:00:03Z",
  "kubernetes": {
    "namespace": "runtime-monitoring-lab",
    "pod_uid": "lab-pod-uid-070"
  },
  "container": {"id": "synthetic-container-070"},
  "process": {"exe": "/bin/sh", "uid": 10001},
  "outcome": "success",
  "quality": {"process_parent": "unknown"}
}
```

Verify whether `pod_uid`, `container_id`, and time match the assigned Pod metadata; if they differ, **never** attribute the alert to a similarly named Pod. Never conclude why the shell started without parent process and `pods/exec` API context.

### 24.6. Step D5 — Sensor Coverage (Platform-Provided Evidence)

Request a table from the operator free of raw customer data:

```text
Node pool:
  sandbox-workers
Sensor version / driver mode:
  platform-confirmed
Kernel compatibility:
  supported / partial / unsupported
Hook classes attached:
  exec: yes, file: partial, network: yes, credential: no
Event drop counters:
  measured values or not-reported
Pod UID enrichment:
  measured percentage and time window
Known VM guest blind spots:
  documented
```

If no credential-change probe is attached, never claim the lab covers privilege escalation. Kubernetes RBAC/API auditing may still exist in the control plane, yet it is **not equivalent** to kernel credential monitoring.

### 24.7. Submission

| Evidence | Verified? | Permissible conclusion |
|---|---|---|
| `auth can-i` | Yes/No | Principal has/lacks metadata read RBAC |
| Pod UID/container ID | Yes/No | Correlation key for Pod instance available |
| Kubernetes Events | Yes/No | Lifecycle context within retention |
| Sanitized runtime alert | Yes/No | One kernel event class reported |
| Sensor hook/health | Yes/No | Coverage scope per platform evidence |
| Loss/lag metrics | Yes/No | Detection pipeline quality/latency |
| Incident verdict | Needs review/benign/suspicious | Based on actual evidence, no guessing |

Never write `PASS_RUNTIME_MONITORING` without real coverage/outcome/loss telemetry.

## 25. Lab E — Tabletop: Event Loss, Log Leakage, and Incident Response

### 25.1. Scenario

An enterprise operates 120 Kubernetes nodes running web and CI workloads. Node sensors capture `execve` and network connects; file collectors watch selected sensitive paths; Kubernetes API audit records metadata. One day, three issues happen together:

```text
09:00  App rollout spawns many legitimate subprocesses.
09:03  Event buffer drop counters rise on 12/120 nodes.
09:05  Collector p99 latency climbs to 4 minutes.
09:07  Runtime alert reports a web-process shell + unknown egress.
09:08  SIEM export logs contain "--auth-token=..." from a build job.
09:10  Sensor Pod on one worker node stops sending heartbeats.
```

This is a **tabletop exercise**—do not interact with a live cluster.

### 25.2. Investigation Questions

1. Why can you not claim "zero events occurred" on the 12 nodes with drops?
2. How does a 4-minute lag affect a 30-second correlation window?
3. Does the shell/egress alert alone prove data exposure?
4. Should you compare event time or ingestion time?
5. An `argv` log containing a token is a data-privacy incident—what response is required?
6. Can you cut telemetry uploads immediately, or would that destroy evidence?
7. Does a missing sensor heartbeat mean node down, agent crash, collector outage, or tampering?
8. Should CI build alerts have different suppressions than web apps?
9. Does `pods/exec`/RoleBinding API audit help triage the actor?
10. Who is authorized to disable sensors or change collector destinations?
11. Should you enable cluster-wide syscall capture to investigate missing events?
12. What criteria must be met before declaring monitoring recovered?

### 25.3. Response Plan by Track

**Track A — Availability/Coverage:**

- Record node IDs, kernel/sensor versions, drop counters, backlogs, buffer sizes, and timestamps.
- Determine whether the burst came from the rollout or a kernel/collector fault.
- Restore ingestion/service/capacity per runbook; do not expand capture unboundedly.
- Backfill from valid queues if still intact; mark unrecoverable intervals.
- Alert downstream consumers of reduced confidence during the outage window.

**Track B — Secret Leak in Telemetry:**

- Immediately restrict view/export access to affected logs per procedure.
- Trace everywhere the token landed: storage, collectors, backups, and who accessed them.
- Revoke/rotate the credential via its owner and audit for unauthorized API usage.
- Fix the app so tokens are not passed via `argv`, and update collection redaction policies.
- Preserve sanitized incident evidence; never paste tokens into tickets/chat.

**Track C — Anomalous Shell and Egress:**

- Correlate Pod UID/container/process/time and detector evidence.
- Check Deployment rollouts, approved debugging, and `pods/exec` audit logs.
- Check file opens, flow verdicts/bytes, and RBAC/cloud IAM usage.
- Do not conclude data exfiltration solely from `bytes_out`.
- Escalate/contain based on sensitive data impact and owner-approved IR procedures.

**Track D — Missing Sensor Heartbeat:**

- Check node health, agent restarts/DaemonSet status, network routes, and event storage.
- Audit config/image/RBAC changes and tamper indicators.
- Restore the approved agent version/connection and run synthetic canary tests.
- Document the monitoring evidence gap and recovery timestamp.

### 25.4. Coverage Calculation Exercise

```text
Expected nodes:            120
Nodes with attached probes: 108
Nodes with drop indication: 12
Collector receives 9,000 events/s.
Source sensors report 10,000 events/s (in same aligned time window).

Questions:
  Basic node attach ratio = 108 / 120 = 90%.
  Observed rate gap = 1,000 events/s = 10% of source rate.

But:
  Is that rate gap loss, filtering, aggregation, buffering, or clock skew?
  Are the 12 dropped nodes part of the 108 attached nodes?
  Are source/collector counters measured at the same pipeline stage?
  Can short-lived Pods on other nodes be trusted without direct tests?
```

**Answer:** 90% is the ratio of nodes with attached probes per the fixture, not "90% of syscalls captured." The rate difference is only an **observed discrepancy**; reconcile filters, retries, and lag before calling it 10% loss.

### 25.5. Recovery Plan and Closure Criteria

1. All expected Linux node pools have sensor coverage or documented exceptions.
2. Hook attachment and kernel support verified per event class.
3. Source/collector/backend counters within SLO.
4. Event lag p95/p99 measured and back within acceptable bounds.
5. Synthetic positive/negative staging tests pass.
6. Token revoked/rotated by owner and logging leak remediated.
7. Alerts carry clear PID/Pod identities without mislabeled CI jobs.
8. Gap window and residual uncertainty documented in the incident report.
9. Rule/schema versions and rollback/upgrade plans updated.
10. Telemetry store access controls and retention verified.

### 25.6. Tabletop Report Template

```yaml
# SYNTHETIC INCIDENT REPORT — do not apply.
incident_id: RUNTIME-OBS-LAB-001
type: telemetry-coverage-and-secret-leak
cluster: synthetic-k8s
start: "2026-12-14T09:03:00Z"
assets:
  - runtime-detection-coverage
  - ci-build-token-confidentiality
observations:
  node_probe_coverage_ratio: "108/120"
  source_rate_events_per_sec: 10000
  received_rate_events_per_sec: 9000
  actual_loss_estimate: unknown
  backend_lag_p99: "4m"
  secret_in_argv_export: true
decisions:
  - investigate-buffer-and-collector
  - restrict-export-access-and-rotate-credential
  - preserve-sanitized-alert-evidence
  - validate-sensor-recovery-and-rules
owner: platform-security
status: NEEDS_REVIEW
```

This is a fixture only. Never use a synthetic report as production incident evidence, and never put real tokens into any field.

## 26. Troubleshooting: Missing, Delayed, or Misattributed Events

### 26.1. Symptom Matrix

| Symptom | Possible hypothesis | Safe check |
|---|---|---|
| Sensor Pod Running yet no exec events | eBPF attach failed / unsupported kernel / overly narrow rules | Agent readiness/hook attach/driver status, sanitized logs |
| Exec visible yet no file events | File hook disabled/filtered, differing volume/guest path | Coverage matrix, rootfs/PVC/guest support |
| Network flows visible yet no PID | CNI exporter knows only Pod/IP, proxy/NAT | Pod UID/time/5-tuple correlation and quality flag |
| Container ID present yet Pod UID empty | Kubernetes watch cache outage/race | CRI/container metadata, cache latency/TTL |
| Alert attributed to wrong tenant/Pod | Pod name/IP/PID reuse or stale cache | Pod UID, process start time, container lifecycle |
| PID appears twice | Host PID reuse or different PID namespace | Node/boot ID/pidns/start time |
| File path differs from container path | Overlayfs, `subPath`, mount namespace, userns | Authorized mount mapping, sensor source semantics |
| `openat` seen yet app didn't read file | Attempt failed or FD unread | Return code/outcome and application behavior |
| `chmod` event seen yet mode unchanged | Syscall denied, race, backend ACL/CSI | Result + stat metadata on fixture |
| No privilege transition seen though Pod is root | No transition occurred; process started as root | Startup credentials/caps, Pod spec vs. events |
| UID 0 triggers false positive on rootless | Userns host/container UID mapping | User namespace metadata, baseline |
| Credential-change event shows only `EPERM` | Attempt denied | Never conclude successful escalation |
| Network shows flow yet no connect | Pre-existing connection, UDP, host/proxy, hook gap | Protocol/flow type/source coverage |
| DNS query has no matching flow | Cache, lookup-only, denied traffic | DNS answer/TTL, flow timestamps, verdict |
| Unexpected external IP from service proxy | Sidecar/egress gateway/NAT | Process/Pod/service mesh routing |
| Event spike during deploy | Init scripts, healthchecks, package updates | Deployment revision/change context |
| Large ingest lag | Backend throttling, queues, network outage | p95/p99 lag, queue depth, retry metrics |
| Duplicate events | Collector retries/multiple sensors | Event IDs/source/boot/time, dedup logic |
| Events vanish after kernel upgrade | BTF/kprobe/verifier/driver compatibility | Kernel/agent versions, attach errors, canary |
| Falco rule fails to load | Macro/field/plugin/event source version mismatch | Rule validation and release docs; do not turn off sensor |
| Rule loads yet no alert | Scope/filter/expected outcome/allowlist | Positive fixture, source event counts |
| Too many false positives | Overly generic baseline, normal shell/CI behavior | Workload classes, parent/maintenance exceptions |
| Missing VM guest process events | Host sensor cannot see guest syscalls | Supported guest telemetry/runtime integration |
| Secrets appear in logs | `argv`/env/body capture or parse-error dump | Restrict access, rotate, suppress field collection |
| Sensor process OOMs | Event flood, unbounded queues/caches | CPU/mem budget, filters, buffering |
| Host disk fills with logs | Unbounded spool/audit backlog | Storage quotas, retention, spool/drop policies |
| `auditd`/events discontinuous | Audit backlog/rule conflicts/node restarts | Platform audit metrics/configs, boot ID |
| Alert says "success" yet process didn't run | Hook on entry instead of exit or bad semantics map | Source/version/outcome stage |
| No `pods/exec` API event | Audit policy/stage omits it, actor acted via app | Audit config and data-source gaps |
| Sensor intentionally stopped | Upgrade/maintenance or tampering | Change ticket, RBAC/audit, independent heartbeat |

### 26.2. Tracing Faults Along the Pipeline

```mermaid
flowchart TD
  A["Expected event/alert missing"]
  B{"Did activity actually occur per fixture/independent source?"}
  C["No activity; verify hypothesis/test setup"]
  D{"Sensor hook supported/attached?"}
  E["Kernel/version/privileges/guest coverage"]
  F{"Raw event present at source?"}
  G["Filter/phase/outcome/capture loss"]
  H{"Did collector receive and parse?"}
  I["Transport/queue/schema/drop/lag"]
  J{"Is Kubernetes enrichment accurate?"}
  K["Pod UID/container ID/cache/time skew"]
  L{"Did rule match properly?"}
  M["Ruleset/version/baseline/exceptions"]
  N["Was alert stored/routed and triaged?"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"No"| G
  F -->|"Yes"| H
  H -->|"No"| I
  H -->|"Yes"| J
  J -->|"No"| K
  J -->|"Yes"| L
  L -->|"No"| M
  L -->|"Yes"| N
```

Avoid jumping from "no alert in SIEM" to "the Pod didn't do it" before checking sensor coverage, buffers, rules, enrichment, and timing.

### 26.3. Verification Plan When Process Events Are Missing

1. Identify node/kubelet/CRI/kernel and Pod/container type.
2. Is the sensor Pod running/ready and at the right version?
3. Did the eBPF/audit process-exec hook attach successfully?
4. Do any filters exclude the namespace/container/image/UID?
5. Is there event loss or rate limiting at the source?
6. Were events rejected/unparsed due to schema changes?
7. Did Pod UID/container ID enrichment fail?
8. Does the rule match the actual source event type and outcome?
9. Is this a VM guest with a different telemetry surface?
10. Use an owner-approved canary lab—never run exploits to "generate events."

### 26.4. Missing File Events on NFS/Overlayfs

Check:

- Does the monitor observe the host filesystem or the container's mount namespace?
- Do directory watches cover newly mounted bind mounts/`subPath`s?
- Do NFS server-side operations pass through local kernel hooks as expected?
- Was the file descriptor opened in another process and passed over IPC?
- Was the event captured at syscall entry or exit?
- Was the path renamed/unlinked, and does the event track inode/dev mappings?
- Did backend ACLs and permissions deny the operation?

Never modify PVC groups/ACLs or remount production just to trigger a test event. Use synthetic files in a sandbox.

### 26.5. Missing Network Events Despite Active Traffic

Consider:

- Persistent connections opened before the observation window.
- UDP/QUIC, proxies/sidecars, service meshes.
- `hostNetwork`/vsock/guest VM networking.
- NAT and endpoint address rewrites.
- DNS cache/DoH/IP literals.
- CNI exporter capture level (L3/L4/L7).
- NetworkPolicy verdicts unsupported by the exporter.
- Sensor hook failures or PID-namespace filtering.

Conclude strictly per the **observed layer** without forcing everything into a `connect` event.

### 26.6. A Zero Does Not Prove the System Is Secure

```text
Dashboard says:
  suspicious_exec_alerts: 0

Review:
  Was there any exec telemetry from the node?
  Were hooks attached on all expected nodes?
  Did rule parse/load?
  Were events filtered/sampled/dropped?
  Did the workload actually run?
  Were Pod metadata mappings correct?
  Is alert delivery healthy?
```

If you cannot answer those, the status should be `INSUFFICIENT_VISIBILITY` instead of `NO_THREATS`.

### 26.7. Checks You Must Never Perform Recklessly

- Never capture all `execve`/`openat`/`connect` in production and dump them unboundedly to stdout.
- Never grant `privileged`/root to app containers to read kernel logs.
- Never mount runtime sockets or broad host `/proc`/`/sys` into learner Pods.
- Never disable seccomp/LSM/NetworkPolicy because a tracing agent errored.
- Never download or execute kernel/privilege-escalation exploit PoCs.
- Never SSH into production nodes to investigate an alert without approval.
- Never paste raw tokens, `argv`, or Secret contents into tickets or chat.

Instead, ask the platform owner for sanitized sensor/driver/health telemetry, verify static configs/fixtures, and run canaries on approved sandbox nodes.

## 27. Incident Response: Correlating Evidence, Preserving Data, and Containing Impact

### 27.1. Distinguishing Incident Types

| Type | Example evidence | Priority |
|---|---|---|
| Suspected application compromise | Unexpected app-child shell, sensitive file open, unusual egress | Investigate process lineage/data impact |
| Suspected container escape | Host activity/namespace/mount anomalies, node integrity alert | Isolate node/trust boundary per IR |
| Token/identity abuse | SA token access + unusual Kubernetes API calls | Revoke/rotate and audit authorized actions |
| Privilege escalation attempt | eUID 0 request denied, cap/namespace operations | Verify success vs. failed attempt |
| Privileged Pod/role drift | API audit RoleBinding/Pod changes | Restore policy/RBAC, inspect workloads created afterward |
| File integrity incident | Successful write/rename on immutable path | Preserve data/backups, trace process/owner |
| Suspected exfiltration | Sensitive read signal + outbound flow/bytes | Do not conclude unproven payload |
| Telemetry tampering/loss | Sensor stopped, counters dropped, unknown hook coverage | Restore visibility + mark gap |
| Telemetry data leak | Tokens/PII in `argv`/audit/file logging | Restrict access, rotate credentials, privacy IR |
| Denial of service | Process storm, cgroup pressure, agent overrun | Restore availability without losing evidence |

### 27.2. 12-Step Runbook

1. **Detect:** Receive alert with policy ID, event IDs, source, timestamp, and quality flags.
2. **Classify:** Identify asset, workload class, sensitive data, and impact type.
3. **Verify source:** Confirm sensor hook/event outcome is real, not simulation or entry-only.
4. **Correlate:** Join Pod UID/container ID/process start/node/boot/time with API/flow/file evidence.
5. **Scope:** Identify Pods/nodes/tenants/image digests sharing the threat boundary and event drop windows.
6. **Protect evidence:** Retain sanitized events, restricted raw evidence, audit logs, image/Pod revisions, and node metadata.
7. **Contain:** Per incident commander, restrict network/API/identity or isolate nodes/Pods appropriately; avoid default destructive actions.
8. **Identity response:** Revoke/rotate credentials and inspect RBAC/cloud IAM and access logs if exposed.
9. **Data response:** Inspect file/volume access, integrity, and backup/snapshot/DB audits; never infer exfil from flows alone.
10. **Remediate:** Patch app/image/kernel/runtime, fix SA/RBAC/NetworkPolicy/PVC ACLs/admission, replace compromised hosts.
11. **Validate:** Synthetic canary detection, negative access tests, sensor health/loss, restored workload behavior.
12. **Learn:** Postmortem with timeline, certainty/gaps, rule tuning, owners/expiries, and updated threat model.

### 27.3. Containment Must Account for Availability Risk

Automatically running `kubectl delete pod` upon seeing `sh` can:

- Corrupt in-flight data writes or transactions.
- Destroy forensic evidence inside ephemeral filesystems.
- Trigger the controller to spawn a new Pod that repeats the behavior.
- Take down critical services due to false positives.
- Fail to revoke tokens already copied elsewhere.

If automation is permitted, use graded responses (ticket/alert, heightened monitoring, egress restriction, token revocation, workload isolation) aligned with classification and approvals; recovery requires validation and rollback.

### 27.4. Suspected Intrusion Without File-Exfiltration Proof

```text
Observed:
  Unexpected shell exec success
  Secret path open success
  Outbound flow 1.2 MB to external destination

Unknown:
  Which bytes were read from the file
  Whether flow contained those bytes
  Which application user triggered shell

Required investigation:
  Process/FD lineage, application request traces,
  network/proxy audit, IAM usage, secrets rotation decision,
  host/sensor event-loss and trust evidence.
```

Report using phrasing such as "suspected data exposure under verification" when lacking proof, rather than marking "confirmed exfiltration" from isolated metadata.

### 27.5. Denied Privilege Escalation Incident

For `setresuid(0) -> EPERM`:

- It is a failed attempt per the source outcome.
- Review process/userns/capabilities/entrypoint baseline.
- Could be privilege probing, a library/app bug, or a malicious attempt.
- Inspect subsequent operations and host integrity evidence.
- Never claim the attacker became root from that event alone.

If evidence shows an effective UID/capability **actually changed** without authorization, adjust escalation severity to match asset/host/Pod privileges and contain accordingly.

### 27.6. When a Sensor Is Disabled or Drops Events

A node missing telemetry for 20 minutes requires:

1. Distinguishing node down, scheduled maintenance, agent crash, transport outage, or tampering.
2. Collecting audit logs on DaemonSet/ConfigMap/RBAC/rule changes within scope.
3. Checking version/driver/attach/drops on the node via the platform owner.
4. Gathering independent evidence from API audit, CNI flows, and cloud logs.
5. Recording the exact **blind interval**.
6. Upon recovery, running a synthetic canary to verify coverage and routing rather than assuming missing earlier events backfilled without a source.

Never inject "synthetic events" into a production incident store as real evidence. Keep fixtures/canaries clearly separated.

### 27.7. If Telemetry Exposed a Credential

Procedure:

- Restrict access/exports on logs holding the token; never send tokens via email/tickets.
- Inventory everywhere the token appeared: agent buffers, queues, SIEM, backups, ChatOps.
- Revoke/rotate via the secret owner and audit for unauthorized usage during exposure.
- Fix the root cause: app passing tokens via `argv`/`env` or collector failing to redact.
- Update collection schemas: allowlists, masking, log permissions, and retention.
- Preserve redacted evidence alongside access audit logs.
- Notify per incident/privacy procedures if required.

A telemetry leak is both a **security incident** and potentially a privacy-compliance issue; coordinate both responses.

### 27.8. Secret-Free Investigation Report Template

```yaml
# DOCUMENTATION FIXTURE, not a Kubernetes API object.
incident_id: RUNTIME-IR-LAB-001
severity: NEEDS_ASSESSMENT
cluster: synthetic-cluster
namespace: prod-orders
pod_uid: synthetic-pod-001
container_id: synthetic-container-001
event_ids: [e02, e03, e04, e05, e08]
observed:
  - unexpected-shell-exec-success
  - classified-file-open-success
  - unexpected-network-connect
  - denied-uid-change-attempt
uncertainties:
  - actor-not-attributed
  - file-content-exfiltration-unproven
  - network-flow-process-attribution-partial
  - event-loss-status-unknown
evidence_storage: "restricted-sanitized-event-references"
next_actions:
  - correlate-k8s-api-audit
  - review-app-requests-and-iam
  - verify-sensor-health
  - evaluate-credential-rotation
owner: security-oncall
status: investigating
```

Never place customer files, Kubernetes `Secret.data`, raw `argv` tokens, or network payloads inside an incident report.

### 27.9. What Must Be Proven After Remediation?

| Goal | Evidence |
|---|---|
| Root cause addressed | Reviewed app/runtime/image patch, policy, or identity change |
| Attack path closed | Appropriate negative tests for Pod exec/file/network/credential access |
| Telemetry restored | Sensor hooks, event drops, queue lag, and Pod UID enrichment measured |
| Incident impact understood | Data/API/host investigations with explicit certainty/gaps |
| Credential response | Rotation/revocation completion and audit |
| Recovery preserved data | Data integrity/restore tests and owner sign-off |
| Recurrence reduced | Rule/policy regression tests, exception reviews, alert tuning |

Never close an incident merely because a new Pod is `Running` and the alert counter returned to 0.

## 28. Fourteen Real-World Scenarios

### Scenario A — Shell in a Web Container

Runtime sensor reports `/app/web-server` spawning `/bin/sh` at 02:00. The Pod uses a signed image, non-root `securityContext`, and `seccompProfile: RuntimeDefault`.

**Analysis:** Hardening does not prevent an app from spawning a shell if the syscall is allowed and the binary exists. Inspect the process tree, Pod UID/container ID, app request logs, `pods/exec` audit, deployment changes, and network/file context.

**Action:** Alert per PROC-001, verify approved debug/entrypoint; if unexplained and handling sensitive data, escalate to IR. Do not declare RCE solely from the shell name.

### Scenario B — Legitimate Shell in a CI Runner

A build Job runs hundreds of `sh`/`bash` commands under an approved pipeline; a default "any shell in container" rule triggers thousands of alerts.

**Analysis:** False positives stem from missing workload classification. CI code may be untrusted, yet *the mere existence of a shell* is a weak anomaly signal there.

**Action:** Baseline CI by trust level and monitor privileged access/`hostPath` mounts/secrets/networking/code signing rather than forbidding all shells. Scope exceptions with expirations rather than suppressing all events from CI namespaces.

### Scenario C — Token File Opened Yet Denied

Sensor logs a process attempting to open `/var/run/secrets/kubernetes.io/serviceaccount/token`, returning `EACCES`, with no subsequent network events.

**Analysis:** An access attempt worth reviewing, without proof the token was read. If the workload needs no token, check auto-mount/projected token settings and app behavior.

**Action:** Investigate process purpose, ServiceAccount/RBAC, hidden flows, and potential event loss. Never mark "token stolen."

### Scenario D — File Write to Read-Only Rootfs

A web app has `readOnlyRootFilesystem: true`; the sensor records a write attempt to `/app/bin/server` returning `EROFS`.

**Analysis:** The write was blocked per syscall result, with no evidence the binary changed. It remains suspicious if outside baseline.

**Action:** Review process/UID/request context, recent rollouts, and file-operation outcomes. Distinguish attempted tampering from successful integrity violation.

### Scenario E — File Renamed Then Written via Old FD

Collector records `open` on `/tmp/report.tmp`, a rename to `/data/report.csv`, and later `write(fd=7)`; the dashboard attributes the write to the old path.

**Analysis:** File descriptor/inode lifecycles and renames require correlation; host vs. container paths can also differ due to mount namespaces. Do not rely on single path strings.

**Action:** Review sensor FD tracking, inode/device/mount-namespace correlation, operation outcomes, and test on synthetic files; avoid altering production PVCs.

### Scenario F — Process UID 0 in a Rootless Container

Dashboard sees `uid=0` and alerts "host-root escalation"; the node uses user-namespace mapping where container UID 0 maps to host UID 100000.

**Analysis:** Numeric UIDs lacking namespace context cause false positives. UID 0 inside a userns does not confer host-root authority.

**Action:** Inspect host/container UID mappings, capabilities, effective credential transitions, and reachable assets. Do not suppress all UID 0 events; fix field semantics instead.

### Scenario G — RoleBinding Changed Without Any `setuid` Event

A ServiceAccount is bound to `list secrets` in a namespace; processes never change Linux UID, yet unusual API reads follow.

**Analysis:** This is **control-plane privilege escalation**, not Linux syscall escalation. Kernel-only `setuid` detection will miss it entirely.

**Action:** Correlate Kubernetes audit/RoleBinding revisions, actor/SA/RBAC graphs, API/Secret read logs, and credential response, alongside runtime network/process telemetry if available.

### Scenario H — Egress Through a Sidecar Proxy

CNI sees outbound traffic from the proxy sidecar process rather than the app PID; a detector blames the destination IP on the most recently exec'd `sh` process.

**Analysis:** Sidecar and app share a Pod yet have separate containers/PIDs; proxy routing obscures process attribution.

**Action:** Keep attribution at Pod level until matching app request/FD evidence exists; correlate sidecar traces, request IDs, and CNI flows rather than blaming the shell automatically.

### Scenario I — UDP/QUIC Without `connect`

An application sends UDP traffic using an unconnected socket. The sensor hooks only TCP `connect`, and the SIEM concludes "no egress occurred."

**Analysis:** Network telemetry coverage is incomplete; UDP `sendto`/flow exporters must be evaluated per workload/protocol.

**Action:** Update coverage matrices, CNI flow visibility, and protocol-aware sandbox tests. Never infer absence of traffic from absence of TCP `connect` events.

### Scenario J — Pod IP Reused

Pod A is deleted, and Pod B receives the same Pod IP. The SIEM attributes A's network flows to B because it joined solely on `src_ip` and namespace, ignoring Pod UID and time.

**Analysis:** IPs and Pod names have lifecycles; joins must use Pod UID/container ID + timestamps and CNI identity/conntrack semantics.

**Action:** Fix enrichment caches and time joins, review prior misattributed alerts, and never hold tenant B responsible without evidence.

### Scenario K — Falco Rule Fails to Load After Upgrade

Node agents remain `Running`, yet Falco rules reference macros/fields incompatible with the new plugin/ruleset version, emitting zero alerts.

**Analysis:** Failure is in the detector layer, not proof that workloads are safe. Raw events may still exist while rule loading/validation failed.

**Action:** Test rule syntax/field availability per release, alert on rule-load failures, run synthetic positive+negative fixtures, and canary before rollout.

### Scenario L — VM Sandbox Guest Hides Processes from Host Sensor

A workload moves to a Kata-based `RuntimeClass`. The host eBPF sensor still runs on the node, yet no longer sees detailed guest process execs.

**Analysis:** The host sees the VMM/proxy and host-side operations, not automatically all guest syscalls.

**Action:** Verify supported guest tracing/runtime integrations, app-level telemetry, and limitations; update coverage dashboards. Never claim "100% process monitoring" merely because the host sensor is healthy.

### Scenario M — Logs Capture a Token from the Command Line

A build job passes an API token as a CLI argument. The sensor captures full `argv` and ships it through the collector to a shared dashboard.

**Analysis:** The observability pipeline itself created a secondary exposed secret that may be replicated/backed up. Tokens should not sit on command lines when safer alternatives exist.

**Action:** Restrict access, revoke/rotate the token, audit log viewers/export targets, fix app/collector capture/redaction and retention. Never copy the token into the incident report.

### Scenario N — 10% Event Rate Gap After Rollout

Source sensors report 10,000 events/s while the SIEM records 9,000 events/s; collector lag rises amid queue filters and retries.

**Analysis:** A 10% rate discrepancy **does not automatically prove 10% loss**. It could reflect time windows, filtering, retry dedup, buffering, or differing counter stages.

**Action:** Align counters at matching stages/times, measure drops/parse errors/lag across kernel/agent/collector/backend, and tag uncertainty on alerts during the degraded window.

### 28.1. Comparing Four Easily Confused Scenarios

| Scenario | What was actually observed | What must NOT be claimed |
|---|---|---|
| File open returns `EACCES` | Attempt denied | Secret was read |
| `setresuid(0)` returns `EPERM` | Privilege attempt denied | Process became host root |
| Network flow shows `bytes_out` | Outbound bytes per exporter | Specific file was exfiltrated |
| Pod has sandboxed `RuntimeClass` | Requested runtime class | Host probe sees all guest processes |

### 28.2. Shared Lesson

A single signal yields a detection hypothesis; multi-source chains with timestamps, outcomes, and accurate identity raise confidence. Conversely, joining on bad keys, losing events, or ignoring privacy can make a monitoring system **introduce risk or produce false conclusions**. Both correctness and operational resilience matter.

## 29. Fifteen Self-Assessment Exercises

### Exercise 1 — Four Event Categories

Classify `execve`, `openat`, `renameat`, `setresuid`, `capset`, `connect`, `sendto`, `pods/exec`, and `create RoleBinding`. Indicate which belong to kernel/runtime telemetry vs. Kubernetes API audit. Why can one syscall appear in multiple scenarios?

### Exercise 2 — Attempt vs. Success

A process calls `openat` on a token path returning `-EACCES`, then calls `setuid(0)` returning `-EPERM`. Write two strictly accurate "observed" statements and three conclusions that **cannot** be drawn. If the kernel event only captured syscall entry, what additional uncertainty remains?

### Exercise 3 — PID, Pod UID, and Time

Pod A has PID 31 at 10:00; after a restart, Pod B on the same node also gets PID 31 at 10:30. Construct an event correlation key incorporating node/boot ID, PID namespace, process start time, container ID, and Pod UID. What happens if the Pod IP is also reused?

### Exercise 4 — Process Tree and Kubernetes `pods/exec`

A web server spawns a shell. Twenty seconds earlier, an API audit shows `pods/exec` by an on-call SRE, while the workload also serves external HTTP traffic. List the evidence needed to distinguish authorized debugging from an app-triggered shell, along with attribution limits.

### Exercise 5 — File Descriptors and Path Semantics

A process opens `/tmp/a.tmp`, renames it to `/data/a.csv`, and then writes via its FD. If a sensor logs only `write(fd=7)`, which path can it determine? Design the metadata/FD/inode/mount-namespace tracking required and test on synthetic files.

### Exercise 6 — Network Flow vs. Connect

A CNI flow reports outbound bytes to `198.51.100.25:443` with no PID, while a socket connect event has a PID pointing to a different IP due to a proxy. Explain why you cannot attribute payload exfiltration to the nearest-in-time process. Which sources are needed?

### Exercise 7 — UID/GID/Capabilities

Compare:

- Container UID 0 in a rootless user namespace.
- Host-root process holding effective kernel capabilities.
- Non-root container failing `setresuid(0)`.
- Kubernetes ServiceAccount granted an elevated RoleBinding.

Who actually holds what permissions? Which events represent config, syscall attempts, vs. API permission changes?

### Exercise 8 — Selecting Observation Sources

Design a matrix for:

1. Process exec inside a Pod.
2. File open on a Secret mount.
3. UDP egress via CNI.
4. RoleBinding permission change.
5. Guest process inside a Kata VM.

For each item, list source, fields, reliability, and blind spots.

### Exercise 9 — eBPF/LSM/Audit Tradeoffs

Explain differences between syscall entry/exit, eBPF tracepoints/kprobes/LSM hooks, Linux Audit, and `inotify`. What risks must be reviewed for a sensor holding `CAP_BPF`? Why do CO-RE/BTF not guarantee support across all node kernels?

### Exercise 10 — Falco/Tetragon Rules

Review conceptual rule PROC-001:

- Which version-specific source/ruleset macros does it depend on?
- Will legitimate shells in CI trigger false alerts?
- If a sidecar runs a shell, which workload identity should attach?
- Can it inspect the final Pod/ServiceAccount/approved maintenance status?
- Which negative tests and scoped exceptions are required?

### Exercise 11 — Data Privacy and Retention

A sensor captures `argv` containing a password and the SIEM exports it to a team channel. Draft a plan to restrict access, revoke/rotate, audit destinations/backups/retention, fix the app not to pass secrets on `argv`, fix the collector, and verify the leak is closed. Include no real credentials in your submission.

### Exercise 12 — SLO and Capacity

50 nodes, averaging 150 events/s/node at 500 bytes/event; peaking at 1,000 events/s/node. Compute ingest bytes/sec at average and peak, then explain why that is not the total disk capacity required after indexing, replication, compression, and retention.

### Exercise 13 — Python Lab

Review/evaluate `runtime_event_lab.py`:

1. Why is `e02` the pivot event?
2. Why does the Job's `e06` not alert?
3. Why does `e05` record only a denied eUID attempt?
4. Why does changing the container ID on `e04` break the correlation match?
5. Add host boot ID and process start time.
6. Describe three cases where the script suffers false negatives due to sensor loss or clock skew.
7. Propose JSON output containing only token-free metadata.

### Exercise 14 — Read-Only Kubernetes

Assuming an authorized sandbox namespace, draft a plan using strictly:

- `kubectl auth can-i`.
- Pod UIDs/container IDs/restart counts.
- Pod lifecycle Events.
- Sanitized sensor dashboards and hook/coverage metrics supplied by the owner.

Explain why `kubectl get pods` does not replace `execve` capture and why `pods/exec` audit does not prove file access inside a container.

### Exercise 15 — Production Security Monitoring Report

A system spans 80 nodes running production apps, public CI, a Kata node pool, and CNI flow telemetry. A payment app requires investigating:

- Successful shell inside the app process.
- Attempt to open a token mount.
- External flow to a new IP.
- RoleBinding change for a ServiceAccount.
- 3% sensor drops over 10 minutes.

Prepare:

1. Threat model/data classifications.
2. Source coverage matrix including host vs. guest blind spots.
3. Event schema/identifiers/time/outcomes.
4. Baselines for payments, CI, and system agents.
5. Correlation logic with confidence and false-positive controls.
6. Privacy/redaction and log RBAC/retention.
7. Alert severities and incident runbook.
8. Positive/negative/missing-data test fixtures.
9. Approved SLOs/hook attach/drop/lag thresholds.
10. Network/file/UID privilege interpretations.
11. Release gates `PASS_CONFIG`, `PASS_TELEMETRY`, `PASS_DETECTION`, `PASS_OPERATIONAL`.
12. Conclusions that cannot be drawn from event loss or isolated metadata.

**Grading Criteria:** Never infer "no events = no attack," never infer "connect = exfil," never treat `EPERM` as successful root escalation, and never require deploying root/privileged sensors under a learner account.

## 30. Pre-Production Runtime Monitoring Checklist

Apply this checklist **per node pool, workload class, event source, and pipeline**. Without evidence, mark `UNKNOWN/NEEDS_REVIEW`, never PASS. For non-applicable items, record rationale, owner, and review deadline.

### 30.1. Assets, Threat Model, and Objectives

- [ ] Workloads classified: trusted application, untrusted CI, multi-tenant, system agent, VM sandbox.
- [ ] Assets inventoried: secrets, customer data, privileged node interfaces, Kubernetes/cloud APIs, service availability.
- [ ] Threat actors/entry points identified: web RCE, supply chain, CI code, misconfigured RBAC, node admin.
- [ ] Concrete security events to detect defined: exec, file, network, privilege, and control plane.
- [ ] Each detector has an owner, priority, triage instructions, and approved response.
- [ ] Unobservable areas, exceptions, and residual risks documented.
- [ ] Runtime monitoring is not treated as a replacement for image scans, Pod hardening, RBAC/admission, or backups.

### 30.2. Process Execution Events

- [ ] Captures process exec success/attempt semantics per sensor capability.
- [ ] Records PID/TGID/PPID and process start time, or documents field limitations.
- [ ] Distinguishes host PIDs from namespace PIDs.
- [ ] Captures executable/parent process identity sufficient for baselines without collecting secrets by default.
- [ ] Container/Pod UID correlation is time- and lifecycle-aware.
- [ ] Shell/exec rules have narrow workload-class/maintenance exceptions.
- [ ] Init containers, short-lived jobs, and sidecars tested for process events.
- [ ] `pods/exec` API audit used as a supplement, not treated as all `execve` activity.
- [ ] Unknown outcomes or failed execs are never auto-labeled as successful executions.

### 30.3. File Events

- [ ] File open/create/write/rename/unlink/chmod/chown coverage documented per exact hook.
- [ ] Outcome/`errno` recorded to distinguish attempts from successes.
- [ ] Sensitive path sets have data owners, path mappings, and reviews.
- [ ] Overlayfs/mount namespace/`subPath`/PVC/CSI semantics verified.
- [ ] When logging `write(fd)`, FD/path correlation has evidence or documented uncertainty.
- [ ] File contents/secrets excluded from routine telemetry.
- [ ] Access to projected token/Secret mounts monitored per risk without reading token data.
- [ ] File watches tested for capacity/overflow/rename behavior if using `inotify`/`fanotify`.
- [ ] Legitimate config updates/migration jobs do not chronically false-alert.

### 30.4. Network Events

- [ ] Socket connect/UDP/QUIC and CNI flow coverage inventoried by protocol.
- [ ] Network source/5-tuple/bytes/direction/verdict have clear schemas/units.
- [ ] IP/port attribution accounts for NAT, proxies, sidecars, `hostNetwork`, and egress gateways.
- [ ] Pod IP reuse handled via Pod UID/time and conntrack context.
- [ ] DNS data stored per privacy policy; DNS queries never equated with connections.
- [ ] Flow bytes never interpreted as file exfiltration without corroborating evidence.
- [ ] Per-workload egress baselines maintain approved dependencies and exceptions.
- [ ] CNI NetworkPolicy enforcement and telemetry support verified on the target cluster.
- [ ] VM guest/vsock/sidecar traffic blind spots documented.

### 30.5. Privilege/Identity Events

- [ ] Capability/credential operations monitored per kernel/runtime support.
- [ ] Real/effective/host/user-namespace UID/GID semantics distinguished.
- [ ] `setuid`/`setresuid`/`capset`/`prctl`/`unshare`/`setns` attempts vs. outcomes never conflated.
- [ ] Rootless/userns UID 0 not blindly flagged as host root.
- [ ] Privileged Pod/capabilities/`hostPath` changes tracked in API audit/admission.
- [ ] RoleBinding/ClusterRoleBinding/TokenRequest privilege changes audited via API.
- [ ] Cloud IAM role/token events use cloud provider audits where relevant.
- [ ] System privileged agents have narrow allowlists and separate audits.
- [ ] `EPERM` never reported as successful escalation.

### 30.6. eBPF, Audit, and Agent Privileges

- [ ] Agent kernel/OS/containerd/CRI versions verified against support matrix.
- [ ] eBPF BTF/CO-RE/tracepoint/LSM support tested directly on nodes.
- [ ] Audit rules/backlogs and driver loads/hook attachments measured.
- [ ] Agent runs with minimal host capabilities/paths needed for its function.
- [ ] Host root mounts or runtime sockets never granted casually.
- [ ] Signed/verified agent image and protected config/upgrade path.
- [ ] Agent node pool/DaemonSet privileges approved by platform owner.
- [ ] Alerts active for sensor health, hook load failures, and event drops.
- [ ] gVisor/Kata/VM guest coverage evaluated rather than inferred from healthy host agents.
- [ ] Staging canary and rollback exist for kernel/runtime/agent upgrades.

### 30.7. Schema, Correlation, and Data Quality

- [ ] Consistent schema versions, event IDs, and source identities.
- [ ] Separates `occurred_at`, `ingested_at`, source clock, and boot ID.
- [ ] Records Pod UID, container ID, host/node, and process start time where supported.
- [ ] Never joins events solely by namespace name, PID, IP, or Pod name.
- [ ] Event source, outcome, phase, and `errno` explicitly recorded.
- [ ] Sets `attribution=partial/unknown` when enrichment fails to resolve.
- [ ] Queue/retry/dedup neither drops real events nor double-counts them.
- [ ] Supports late enrichment and accurate Pod metadata cache TTL/lifecycles.
- [ ] Sensor drops, sampling, truncation, and parse errors carry quality flags.
- [ ] Rule CI fixtures include positive/negative/edge cases aligned with schema version.

### 30.8. Detection, Alerts, and Exceptions

- [ ] Detection rules follow per-workload baselines instead of a single global binary list.
- [ ] Process/file/network/credential detectors query exact matching source fields.
- [ ] Alert output separates "observed vs. inferred vs. unknown."
- [ ] Exceptions scoped by Pod/image/workload/path/time with owner + expiry.
- [ ] Never permanently suppress entire `kube-system` or all CI jobs.
- [ ] False-positive/false-negative tests define expected behavior.
- [ ] Correlation windows handle event delays and clock skew sensibly.
- [ ] Alert severity accounts for asset sensitivity, actual outcomes, and multi-source evidence.
- [ ] Automated containment requires risk approval, reversible actions, and human oversight where needed.
- [ ] Detectors never mark data exfiltration confirmed solely from flow bytes.

### 30.9. Privacy and Telemetry Trust Boundaries

- [ ] Raw `argv`/`env`/file contents/network payloads not collected by default.
- [ ] Token/PII/path/query redaction designed before storage/export.
- [ ] Log/SIEM RBAC isolates tenants and audits viewers/exporters.
- [ ] Transport mTLS/auth and encryption at rest configured appropriately.
- [ ] Clear retention/TTL/backup/legal-hold policies for raw vs. sanitized events.
- [ ] Parser errors do not print raw AdmissionReview/Secret/`argv` payloads.
- [ ] Secret exposure response covers revocation/rotation and auditing.
- [ ] Changes to agent/collector destinations protected by RBAC and change review.
- [ ] Incident tickets use only sanitized metadata and protected evidence references.
- [ ] Host-level sensors able to see peer Pods are governed independently of tenants.

### 30.10. SLOs, Operations, and Recovery

- [ ] Node sensor coverage denominator and exclusions defined.
- [ ] Hook attach success per event class has metrics/alerts.
- [ ] Source/buffer/collector/backend event counters separated.
- [ ] p95/p99 ingestion/detection lag within approved SLOs.
- [ ] Sampling/drop/filter policies transparent; never default `loss=0` when unknown.
- [ ] Buffers/backlogs bounded so they cannot fill node disks.
- [ ] CPU/memory/IO overhead benchmarked in staging with burst headroom.
- [ ] Node reboot/kernel upgrade/CRI restart/agent crash recovery tested.
- [ ] Independent heartbeat/tamper monitoring in place where risk warrants.
- [ ] Alert routing/collector/SIEM restoration runbooks documented and drilled.
- [ ] Gap windows flagged as unable to support complete conclusions.
- [ ] IR playbooks have owners and fall back to independent API/CNI/app sources if sensors go down.

### 30.11. Acceptance Evidence and Release Decisions

| Decision | Minimum criteria |
|---|---|
| **BLOCK** | Unreviewed high-privilege agent, secret leakage in logs, undetected loss of critical pipeline events, or cross-tenant misattribution |
| **NEEDS_REVIEW** | Unknown kernel/hook support, event loss metrics, guest coverage, privacy retention, or ownership |
| **CONDITIONAL_APPROVAL** | Blind spots analyzed; compensating controls, owners, expirations, monitoring, and remediation plans in place |
| **PASS_CONFIG** | Rules, pipelines, schemas, agent manifests, and permissions reviewed |
| **PASS_TELEMETRY** | Sources, hook attachment, events, Pod enrichment, drops, and lag measured in sandbox |
| **PASS_DETECTION** | Positive/negative/loss/false-positive tests passed per workload baseline |
| **PASS_OPERATIONAL** | Retention, privacy, access controls, SLOs, and upgrade/rollback/incident runbooks proven |

**Never equate** `PASS_CONFIG` with real sensors capturing events. A `Running` DaemonSet does not prove hooks attached; a `LAB PASS` on a Python fixture does not prove kernel/VM guest coverage. Production sign-off requires live evidence at each layer.

## 31. Frequently Asked Questions

**1. How does runtime monitoring differ from image scanning?**

Image scanning evaluates artifacts/dependencies at scan time; runtime monitoring observes process/file/network/credential behavior after the workload runs. Neither replaces the other.

**2. Does runtime monitoring replace an admission controller?**

No. Admission blocks non-compliant Pod specs **before persistence**; runtime detection observes behavior **after launch**; both still need RBAC/host controls.

**3. Must we run a sensor inside every container to get data?**

Not necessarily. Node-level agents can observe multiple Pods; app-side SDKs and CNI/API logs add context. Node agents carry distinct privilege and coverage limits.

**4. Does `execve` prove a shell ran successfully?**

Not if only an entry event was recorded. You need the sensor's return/outcome or process state semantics; errors like `ENOENT`/`EACCES` can prevent execution.

**5. Are `fork` and `execve` the same?**

No. `fork`/`clone` creates a task/process per flags; `execve` replaces a process's executable image. A process can fork without exec or exec multiple times.

**6. Should every shell in a container be blocked?**

No. Healthchecks, entrypoints, CI runners, and maintenance jobs may need shells. Rules require workload class, parent/image, approvals, and context.

**7. Is a Linux PID a sufficient correlation key?**

No. PIDs are reused and scoped by PID namespaces; you need node/boot, process start time, namespace/container ID, Pod UID, and timestamp.

**8. Is Pod name as good as Pod UID?**

No. Names reappear after restarts/recreations, especially in StatefulSets. Pod UID identifies the exact instance, alongside time/lifecycle metadata.

**9. Can a container ID change when a Pod restarts?**

Yes. Each container instance gets its own ID; Pod UID can stay constant across container restarts inside the same Pod or change if the Pod is recreated. Model lifecycles carefully.

**10. Does a successful `openat` mean the entire file was read?**

No. It generally proves the file was opened and an FD acquired per outcome; reading bytes requires separate evidence, and exfiltration requires even more.

**11. Does a file-write event always include the filename?**

No. `write(fd)` may know only the FD; resolving the path requires FD→inode/path/mount-namespace tracking, which renames/forks/overlayfs can complicate.

**12. Does `inotify` replace syscall/audit telemetry?**

No. `inotify` watches file/directory notifications within watch limits and queue caps; it does not supply full process identity or read semantics.

**13. Does a `chmod` event mean permissions actually changed?**

Not if only the attempt was observed. You need syscall outcome/post-state; the operation could be denied or subject to backend semantics.

**14. Does `connect` prove data was transmitted?**

No. It describes a socket connection attempt/completion; data transmission requires network flow/send metrics or application evidence, without automatically revealing payloads.

**15. Can CNI flows always pinpoint which process generated traffic?**

Not always. CNI typically excels at Pod/IP/flow/policy visibility; PID attribution may be absent, especially across sidecars/NAT/`hostNetwork`.

**16. Does a DNS query prove the app connected to that domain?**

No. DNS lookups may never lead to connections; caching, shared IP/CDNs, DoH, and IP literals complicate correlation.

**17. How do we observe UDP/QUIC?**

Evaluate socket send/recv hooks, CNI flows, and protocol-specific telemetry rather than relying solely on TCP `connect`. Check tool/kernel support.

**18. Does a large `bytes_out` count prove sensitive data was exfiltrated?**

No. It is only a byte count from an exporter; proving contents requires data-access, process/app context, destination, policy, and forensic evidence.

**19. Is UID 0 always host root?**

No. Rootless/user namespaces can map container UID 0 to an unprivileged host UID; capabilities and security context also govern rights.

**20. Is `setuid(0)` returning `EPERM` a successful privilege escalation?**

No. It is a denied attempt; investigate its intent, but never claim the process gained privileges from that event.

**21. Does monitoring Linux `setuid` detect a Kubernetes RoleBinding escalation?**

No. A RoleBinding changes Kubernetes API authorization, requiring API audit/RBAC graphs and related API actions.

**22. Can eBPF capture every syscall from every container?**

You cannot claim that simply by turning on eBPF. Coverage depends on hooks, kernel/BTF/runtime, privileges, filters, buffer loss, and guest VM boundaries.

**23. Is Falco the only eBPF agent for runtime detection?**

No. Falco supports multiple sources/drivers and plugins per version; Tetragon, Tracee, Linux Audit, CNI telemetry, and other systems each have distinct scopes.

**24. Do Falco rules run identically across every version?**

Never assume so. Macros, fields, plugins, event sources, and ruleset versions must be verified; test in a sandbox and check release docs.

**25. Can we copy a YAML pseudopolicy from this lesson and apply it as a Tetragon `TracingPolicy`?**

No. Pseudopolicies illustrate ideas; exact Tetragon schemas and kernel support depend on your version and cannot be applied verbatim.

**26. Can Linux Audit and eBPF complement each other?**

Yes. `auditd` provides audit records/rules; eBPF offers distinct hooks and enrichment. Avoid duplicate incidents and balance performance/privacy tradeoffs.

**27. Why might a host sensor miss guest execs inside a Kata VM?**

The guest kernel handles process syscalls; the host sensor may see only VMM/proxy/host I/O. Guest/runtime-specific telemetry is required to prove coverage.

**28. Do Kubernetes Events replace runtime process logs?**

No. Events describe controller/scheduler lifecycle/crashes; they do not log every kernel `execve`/`openat`/network call.

**29. Does Kubernetes `pods/exec` audit show every shell opened?**

No. It logs API operations traversing the API server per audit policy; apps can spawn shells without `pods/exec`, and audit coverage has limits.

**30. Can you use Pod IP to find all activity from one Pod?**

Not reliably, because Pod IPs are reused alongside NAT/proxies/`hostNetwork`. Use Pod UID/container ID/timestamps and additional identifiers.

**31. Does seeing zero alerts mean a workload is safe?**

No. Hooks may be unattached, sensors down, events dropped/filtered, rules unloaded, or Pods un-enriched.

**32. Does `dropped_events=0` always prove nothing was lost?**

Not if the counter covers only one layer or misses certain loss paths. Inspect source/buffer/collector/backend metrics over matching time windows.

**33. Why retain both `occurred_at` and `ingested_at`?**

To reconstruct the real timeline and measure pipeline delay; ingestion can lag or arrive out of order while host clocks may skew.

**34. Should we capture full `argv` and environments for maximum visibility?**

Not by default. They can contain tokens/passwords/PII. Prefer minimal fields, redaction, privacy controls, and restricted forensic capture only when genuinely needed.

**35. Do we need to store file contents to detect anomalous file opens?**

Normally no. File path, operation, outcome, and process identity usually suffice for alerts; storing contents raises leakage risk.

**36. What should we do if sensor logs already captured a token?**

Restrict access, trace export destinations, revoke/rotate, audit misuse, fix app/collector capture/redaction and retention; never paste the token into tickets.

**37. Should developers be allowed to toggle rule exceptions via arbitrary labels?**

Never for mandatory controls. Exceptions need owners, approvers, scopes, expirations, and audit trails to prevent bypasses.

**38. Should Pods be automatically deleted whenever a shell is seen?**

Not by default. False positives cause outages and destroy forensic evidence, and deleting a Pod does not revoke copied tokens. Use approved response policies.

**39. After a kernel upgrade, if the sensor Pod stays `Running`, is that enough?**

No. Re-verify hook attachment, synthetic events, loss/lag, parsers/rules, and Pod UID enrichment after the upgrade.

**40. When can a runtime monitoring system be considered ready?**

When threat-aligned event coverage is measured, telemetry sources/outcomes/identities are trustworthy, negative tests and alerts work, drops/lag/SLOs and privacy/retention are controlled, and runbooks plus real sandbox/platform evidence exist—not just a green dashboard.

## 32. References and Further Reading

The sources below help verify behavior on **specific Linux kernel, Kubernetes, container runtime, Falco/Tetragon/Tracee/CNI, and observability backend versions**. In production, consult documentation for your **running versions** and vendor support matrices before loading probes/rules or enabling enforcement. This lesson executes no tools and does not assume any tool is present on your cluster.

### 32.1. Linux Kernel, Audit, Syscalls, and Filesystems

- [Linux man-pages — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): executable replacement and error semantics.
- [Linux man-pages — clone(2)](https://man7.org/linux/man-pages/man2/clone.2.html): process/thread creation and namespace flags.
- [Linux man-pages — open(2)](https://man7.org/linux/man-pages/man2/open.2.html): `open`/`openat`, file descriptors, permissions, flags.
- [Linux man-pages — read(2)](https://man7.org/linux/man-pages/man2/read.2.html): read bytes and return values.
- [Linux man-pages — write(2)](https://man7.org/linux/man-pages/man2/write.2.html): write semantics and return status.
- [Linux man-pages — rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html): rename operations and atomicity constraints.
- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): file mode changes.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved/fs UID/GID.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability sets and semantics.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespace UID/GID mapping.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): Linux namespace identity/scope.
- [Linux man-pages — inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html): file change notifications and limitations.
- [Linux man-pages — fanotify(7)](https://man7.org/linux/man-pages/man7/fanotify.7.html): filesystem event monitoring/permission events.
- [Linux man-pages — connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html): socket connect, `EINPROGRESS`, and status.
- [Linux man-pages — socket(2)](https://man7.org/linux/man-pages/man2/socket.2.html): socket interfaces.
- [Linux man-pages — bpf(2)](https://man7.org/linux/man-pages/man2/bpf.2.html): BPF system call and permissions.
- [Linux kernel documentation — BPF](https://docs.kernel.org/bpf/): BPF infrastructure, verifier, BTF, and kernel-specific capabilities.
- [Linux Audit documentation](https://github.com/linux-audit/audit-documentation): Linux Audit records, rules, and userspace.
- [Linux Audit userspace](https://github.com/linux-audit/audit-userspace): auditd/tools documentation and releases.

### 32.2. Kubernetes API, Pods, RBAC, and Runtime

- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels/stages, sinks, event schema, and privacy.
- [Kubernetes — Audit API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): versioned audit configuration structure.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycle and container contexts.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/): kubelet-to-runtime boundary, container lifecycle.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload API identities/token mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions for Pods, Secrets, subresources, and Roles.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): controlling Pod/API resources before persistence.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Pod privilege policies.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, LSM.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): differing runtimes / VM-based guest visibility concerns.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): API enforcement per CNI implementation.
- [Kubernetes — Events API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): object lifecycle event schema.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): controller rollouts/revisions.

### 32.3. Runtime Threat Detection, eBPF, and Network Flows

- [Falco — Documentation](https://falco.org/docs/): drivers, syscall sources, rules, outputs, dropped events, and plugin ecosystem.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): macros/lists/rule syntax, conditions, and fields per version.
- [Tetragon — Documentation](https://tetragon.io/docs/): eBPF observability, process events, tracing policies, and runtime enforcement boundaries.
- [Tetragon — Source and releases](https://github.com/cilium/tetragon): kernel/runtime support, capabilities, and event schema changes.
- [Aqua Tracee — Project](https://github.com/aquasecurity/tracee): Linux eBPF runtime tracing/security detection concepts and versioned docs.
- [Cilium — Hubble observability](https://docs.cilium.io/en/stable/observability/hubble/): flow metadata, Pod/network identity, policy visibility.
- [Cilium — NetworkPolicy overview](https://docs.cilium.io/en/stable/security/policy/): enforcement semantics in Cilium.
- [gVisor documentation](https://gvisor.dev/docs/): sandboxed syscall interception / guest vs. host visibility considerations.
- [Kata Containers](https://katacontainers.io/): VM-based sandbox runtime and guest kernel boundary.
- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): logs, metrics, traces, collectors, and semantic conventions; **does not generate kernel syscalls itself**.

### 32.4. Threat Modeling, Detection, and Security Operations

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/host/runtime/orchestrator threats.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, NetworkPolicy, container security monitoring.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): runtime privileges, host/kernel attack surface, and configuration.
- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): container attack techniques and detection use-case mapping.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): platform/node hardening review.
- [SLSA](https://slsa.dev/): software supply-chain provenance to reconcile image digests/runtime artifacts.
- [Sigstore](https://docs.sigstore.dev/): artifact signatures and verification ecosystem.
- [NIST Computer Security Incident Handling Guide (SP 800-61)](https://csrc.nist.gov/pubs/sp/800/61/r2/final): incident response foundation; check the current revision when designing policies.

### 32.5. Quick Glossary

| Term | Meaning in this lesson |
|---|---|
| **Runtime event** | Activity observed while a process/Pod is running |
| **Syscall entry** | Point where a process requests a kernel operation, success not yet known |
| **Syscall exit/outcome** | Return/decision distinguishing success/denied/error |
| **Process lineage** | Parent/child/process-exec relationships and identifiers |
| **PID namespace** | Isolated view of PIDs; distinct from host PIDs |
| **Pod UID** | Unique identifier for a specific Pod instance |
| **Container ID** | Runtime-assigned identifier for a container instance |
| **Cgroup ID** | Resource-grouping metadata useful for mapping processes/containers |
| **Linux Audit** | Kernel/userspace audit records per configured rules |
| **eBPF** | Programs executing at supported kernel hooks for observability/enforcement |
| **BTF/CO-RE** | Technologies supporting BPF type info and cross-kernel portability |
| **LSM** | Linux Security Modules providing security hooks and controls |
| **Falco** | Runtime detection engine using rules, drivers, and plugin sources |
| **Tetragon** | eBPF runtime process/security observability and enforcement tooling |
| **Tracee** | eBPF-based tracing and runtime security project |
| **CNI flow** | Network event from plugin/data plane, typically carrying Pod/network identity |
| **Kubernetes API audit** | Log of requests passing through the Kubernetes API server |
| **Event enrichment** | Adding Pod/container/image/tenant metadata from trusted sources |
| **Event loss** | Events lost at source/buffer/collector/backend or via intentional filtering |
| **Ingestion lag** | Time from event occurrence to backend receipt |
| **False positive** | Alert raised on behavior that is legitimate in context |
| **False negative** | Reportable behavior missed by detectors |
| **Correlation** | Linking events using keys, time, and causal evidence |
| **Attribution** | Assigning an event to a process/Pod/container/actor with explicit confidence |
| **Allowlist/exception** | Approved scope of behavior with an owner and expiry |
| **Data minimization** | Collecting only the minimum data needed for the objective |
| **PASS_CONFIG** | Verification that configuration, sources, and rules are valid |
| **PASS_TELEMETRY** | Verification that sensors actually capture events with acceptable quality |
| **PASS_DETECTION** | Verification of positive/negative rule tests |
| **PASS_OPERATIONAL** | Verification of SLOs, privacy, retention, IR, and rollback |

### 32.6. Sample Runtime Detection Acceptance Form

```yaml
# DOCUMENTATION RECORD — not a Kubernetes resource.
review_id: RUNTIME-MONITORING-LESSON-002
workload_class: standard-web
scope:
  cluster: lab-cluster
  namespace: prod-orders
  required_node_pools: [standard-linux]
required_event_classes:
  - process_exec
  - file_access_sensitive
  - network_egress
  - privilege_change_attempt
sources:
  kernel_sensor: "VERIFY_KERNEL_DRIVER_AND_HOOKS"
  api_audit: "VERIFY_AUDIT_POLICY"
  cni_flows: "VERIFY_NETWORK_EXPORTER"
correlation_keys:
  - pod_uid
  - container_id
  - node_and_boot_id
  - pid_namespace_and_process_start
  - event_occurred_at
data_quality_requirements:
  - no_undocumented_sampling
  - source_and_backend_drops_measured
  - enrichment_failure_rate_measured
  - event_ingestion_lag_measured
  - guest_vm_blind_spots_declared
privacy:
  collect_raw_env: false
  collect_file_content: false
  collect_network_payload: false
  argv_capture: "disabled_or_redacted"
  tenant_rbac: required
  retention: "per_org_policy"
tests:
  - unexpected_shell_positive
  - batch_shell_negative
  - denied_file_access_negative
  - unexpected_egress_positive
  - denied_uid0_not_successful_escalation
  - metadata_and_event_loss_edge
  - sensor_outage_alert
status: NEEDS_REAL_SENSOR_VERIFICATION
owner: platform-security
```

This is an **illustrative form**. Never switch status to `PASS_OPERATIONAL` solely because every field is filled in; real evidence across clusters, kernels, CNIs, sensors, pipelines, rule tests, and incident processes is required.

## Summary

**Container runtime monitoring must accurately capture and interpret four event categories: process execution, file operations, network activity, and privilege changes.** `execve`, `openat`, `connect`, `setuid`, and `capset` supply kernel-level signals, yet a syscall attempt does not prove success; a file open does not prove data was stolen; a flow with bytes does not prove a specific payload; a UID elevation request returning `EPERM` is not a successful escalation.

**Reliable interpretation requires multiple sources:** Audit/eBPF/LSM for kernel activity, container/Pod metadata for identity, CNI/DNS for networking, Kubernetes API audit for actor/RBAC/Pod changes, and application tracing for user/business context. Correlate by Pod UID, container ID, process start time, node/boot ID, and event time, always noting uncertainty when proxies/NAT/userns/VM guests, clock skew, or event loss obscure attribution.

**A sensor must not only work—it must be safe to operate.** Evaluate host privileges, kernel compatibility, buffers/drops, latency, schema/PII redaction, tenant RBAC, retention, tamper detection, and upgrades/rollbacks. Falco, Tetragon, Tracee, Linux Audit, CNI, and OpenTelemetry serve distinct roles; choose based on coverage and evidence rather than tool names.

The recommended DevSecOps workflow is **threat model → select event sources → schema/outcome/identity → baselines & rules → synthetic positive/negative tests → deploy least-privilege sensors → measure coverage/loss/lag → correlation and triage → privacy/retention → incident response and continuous improvement**. A dashboard with zero alerts or a `Running` sensor Pod is insufficient proof; mark a system ready only when **observability is verified, detections match workloads, and operations safeguard both data and infrastructure**.
