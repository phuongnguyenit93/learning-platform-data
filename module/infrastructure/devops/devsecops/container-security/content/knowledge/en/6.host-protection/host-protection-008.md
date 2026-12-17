# Logging, Time Synchronization, and Integrity Monitoring Configuration

## 1. Why Must These Three Capabilities Work Together?

A Linux node running containers may have a patched kernel, reduced Linux capabilities, seccomp enabled, and Pod Security Standards enforced, yet still lack adequate protection if operations **cannot tell what happened**, **cannot order events accurately**, or **cannot detect unauthorized system file changes**. These three capabilities reinforce one another:

1. **Logging/auditing:** records system events, administrative operations, runtime state, and anomalous indicators.
2. **Time synchronization:** maintains trustworthy timestamps to correlate events across hosts, containers, the Kubernetes API, registries, and CI systems.
3. **Integrity monitoring (file/configuration integrity monitoring):** detects changes outside approved configurations, packages, or images.

In the **Host Protection** chapter of module **DEVSECOPS_CONTAINER_SECURITY**, the goal is not merely installing a log collector or generating checksums. Learners must construct an end-to-end evidence chain across build, distribution, and workload execution: **commit → image digest → manifest → node/runtime → observed behavior → approved or unapproved changes**.

These three pillars depend on each other. If a node's clock drifts by 8 minutes, container logs can appear before the API call that created the Pod. If logs live solely on a compromised node, an attacker can delete or alter them. If an FIM baseline is captured after host compromise, checksum comparisons may falsely confirm a malicious state as "normal."

### Learning Objectives

After this lesson, you can:

- Map log sources across Linux hosts, container runtimes, and Kubernetes components.
- Design pipelines to collect, transmit, store, and query logs with security, integrity, and resource bounds.
- Distinguish `systemd-journald`, `syslog`, Linux Audit, and Kubernetes auditing; know when each source helps.
- Configure and verify time synchronization, distinguishing UTC, wall clock, monotonic clock, and clock offset.
- Identify critical files/configurations for integrity monitoring and build trustworthy baselines.
- Practice reading logs, checking clocks, and verifying hashes in a lab without modifying production host policies.
- Create alerts and response workflows for lost logs, time drift, or unauthorized changes.

## 2. Threat Model and Trust Boundaries

Consider a Linux node in a Kubernetes cluster running service applications. Kubelet receives Pod specs from the control plane, and `containerd`/`CRI-O` pulls images and starts containers. A log collector gathers events from the node and ships them to centralized observability.

~~~mermaid
flowchart TB
    CI["CI / registry / image digest"] --> K["Kubelet + container runtime"]
    AP["Kubernetes API / admission"] --> K
    K --> P["Pod / container workloads"]
    H["Linux kernel + host filesystem"] --> L["journald / auditd / node logs"]
    K --> L
    P --> C["CRI stdout/stderr log files"]
    L --> AG["Node log collector"]
    C --> AG
    AG -->|"TLS + identity + queue"| S["Remote log store / SIEM"]
    T["Trusted time sources"] --> CH["Host clock / time synchronization"]
    CH -.-> L
    CH -.-> C
    CH -.-> AP
    F["FIM baseline from trusted source"] --> M["Integrity scanner / measurements"]
    H --> M
    M --> AG
    S --> I["Alerting / incident response"]
~~~

This is a logical model: in practice, the control plane and CI maintain separate clocks, log pipelines, and trust domains. Never assume a single node can protect local records **against compromised root or kernel privileges**; stronger integrity requires off-node services, access policies, and protected evidence storage.

### 2.1. Assets to Protect

| Asset | Security Question | Consequence of Protection Loss |
|---|---|---|
| Host kernel and node services | Who ran privileged actions, started services, or changed configs? | Cannot trace attack chains or system modifications |
| Kubelet/runtime/systemd config files | Did anyone alter flags, unit files, or runtime policies? | Node runs misconfigured, losing security boundaries |
| Host and container logs | Are events complete, authentic, and shipped promptly? | Inability to detect or investigate incidents |
| Host/control-plane clocks | Can timestamps across events be correlated? | Scrambled event order, inaccurate intrusion timelines |
| FIM baselines and scan results | Was the baseline captured from a verified state? | False reporting if baseline was altered or built post-compromise |
| Collector/SIEM identities and query rights | Who can ingest, alter, delete, or read logs? | Logs forged, purged, or leaking secrets |
| Registry, image digests, and CI evidence | Do running artifacts match approved releases? | Hard to separate legitimate updates from malware |

### 2.2. Threat Scenarios

**Scenario A — Erasing tracks:** an attacker lands in a container, gains write rights to host log directories or logging admin access, and attempts to drop or disrupt logs during activity.

**Scenario B — Skewing timelines:** a time source fails, nodes lose sync, or time services are misconfigured. The same action appears with conflicting timestamps across gateways, Pods, and the API server.

**Scenario C — Altering config for persistence:** an attacker modifies systemd units, runtime configs, binaries, or sensitive mounts; services stay up, so standard health metrics hide the tampering.

**Scenario D — Abusing the log pipeline:** a workload intentionally floods logs to fill disks, saturate bandwidth, or choke collectors. Without resource caps, monitoring itself causes a service outage.

**Scenario E — Untrusted baseline:** an admin blindly updates the FIM baseline whenever alerts fire on changed files without checking release provenance, inadvertently "approving" malicious changes.

Scenarios can occur together. A strong defensive plan defines **detection signals, blast-radius limits, and trusted evidence storage** for each case.

## 3. Mapping Log Sources from Host to Container

No single log captures every event. Distinguish **operational logs**, **audit logs**, **orchestration events**, and **telemetry metrics**.

| Source | Typical Content | Where to View / Collect | Limitations |
|---|---|---|---|
| Kernel/`journald` | Kernel messages, unit start/stop, service errors | `journalctl -k`, `journalctl -u <unit>` | Some components bypass systemd; rate limits or retention can drop events |
| Linux Audit (`auditd`/`kauditd`) | Rule-matched events: syscalls, file/path access, privileges, logins | `auditctl`, `ausearch`, audit collector | Sees only configured rules; incurs overhead and log-flood risk |
| Kubelet | Pod lifecycle, image pulls, probes, start/stop, node errors | `journald` or configured kubelet log target | Does not replace app logs or API audits |
| Container runtime (`containerd`/`CRI-O`) | Image, sandbox, runtime/plugin errors, container lifecycle | `journald`/service logs, runtime telemetry | Does not log internal app activity |
| Container stdout/stderr | Application/process output | `kubectl logs`, CRI-formatted files, collectors | Does not prove who changed host kernel/configs |
| Kubernetes Events | Scheduling, image pull, readiness, evictions, controller messages | `kubectl describe`, `kubectl get events` | Finite retention; not a long-term audit trail |
| Kubernetes API audit | API server requests: actor, verb, resource, outcome | Control-plane-managed audit backend | Separate from Linux kernel audit; may be restricted on managed clusters |
| Node metrics/runtime security | CPU/RAM, process exec, unusual syscalls, network activity | Monitoring agents, eBPF/audit per permissions | Aggregated metrics do not replace granular event logs |
| Registry/CI | Who built, pushed, signed, or replaced images; build IDs and digests | CI audits, registry logs | Off-node; requires correlation with runtime logs |

**Key distinction:** `auditd` tracks Linux kernel events on the host; **Kubernetes audit** records requests to the Kubernetes API server. Enabling one **does not automatically enable** the other.

### 3.1. Designing Events with Sufficient Context

A normalized event should include:

- Timestamp with timezone or standard UTC representation, plus precision/time-source metadata when needed.
- Cluster name, environment, node, namespace, Pod UID, container ID, image digest.
- Actor or service account, command/operation, affected resource.
- Source type, severity, outcome, request/trace ID, and correlation ID where valid.
- Detection policy/rule ID, detector version ID, and raw event reference path.

Illustrative JSON structure (not a mandatory Kubernetes schema):

~~~json
{
  "timestamp": "2026-12-14T09:15:31.245Z",
  "source": "node-security-agent",
  "cluster": "training-cluster",
  "node": "node-02",
  "namespace": "payments",
  "pod_uid": "EXAMPLE-POD-UID",
  "container_id": "EXAMPLE-CONTAINER-ID",
  "image_digest": "sha256:EXAMPLE",
  "event_type": "sensitive_file_change",
  "path": "/etc/systemd/system/example.service",
  "severity": "high",
  "policy": "host-integrity-v1",
  "change_ticket": null
}
~~~

This is **illustrative of field structure**. Collectors must not assume every field exists; missing fields should be explicitly flagged and enriched from trusted Kubernetes metadata or inventories.

## 4. Configuring `journald`: Storage, Limits, and Querying

Many Linux distributions use **`systemd-journald`** to capture logs from systemd units and related streams. Mechanics vary across distros, particularly on minimal or immutable OSes. Before changing settings, verify whether the node uses systemd.

### 4.1. Volatile vs. Persistent

Two common locations:

- `/run/log/journal`: volatile runtime logs, lost upon reboot.
- `/var/log/journal`: persistent filesystem logs, surviving reboots when configured and space permits.

Example administrative snippet in `journald.conf` (apply only in authorized labs/hosts):

~~~ini
[Journal]
Storage=persistent
Compress=yes
SystemMaxUse=1G
SystemKeepFree=2G
MaxRetentionSec=14day
RateLimitIntervalSec=30s
RateLimitBurst=10000
~~~

These are **example values**, not universal defaults. Size log quotas around disk capacity, traffic, SLOs, and retention mandates. `Storage=persistent` preserves logs across reboots on the node, yet **cannot prevent compromised root/node privileges from deleting or altering logs**; ship logs centrally for stronger evidence. `journald` retention/rotation behavior also depends on configuration, filesystem state, and disk pressure.

**Check rate limiting:** rate limits protect nodes against log storms, yet can drop repeated events. Never rely on rate-limited `journald` alone to retain every security-critical event; maintain dedicated audit and alerting paths for critical signals.

### 4.2. Reading Logs Without Modifying Configuration

~~~bash
# Logs from current boot, showing UTC timestamps:
journalctl -b --utc --no-pager -n 100

# Kernel messages from current boot:
journalctl -k -b --no-pager

# Kubelet or runtime units if present on node:
journalctl -u kubelet --since "1 hour ago" --no-pager
journalctl -u containerd --since "1 hour ago" --no-pager

# List retained boots:
journalctl --list-boots
~~~

Services may use different names (such as `crio`), or logging may bypass `journald`. Never conclude "zero errors" merely because `journalctl -u containerd` returns empty output.

Some host logs require admin rights or journal-reader group membership. Grant **least-privilege** read access; logs may contain tokens, sensitive resource names, or user data accidentally logged by software.

### 4.3. Continuity Across Reboots and Rotation

Check:

1. Are prior-boot logs still readable after a reboot?
2. How fast does log volume grow during continuous error loops?
3. Do rate limits or rotation drop events needed for investigations?
4. Does the collector ship logs before local retention expires?
5. Does the host stay healthy if the collector or SIEM network is temporarily unreachable?

On small-disk nodes, design **bounded buffers**, backpressure handling, and near-quota alerts instead of letting local logs grow unbounded.

## 5. Linux Audit: Recording Sensitive Operations

**Linux Audit** records events submitted by the kernel and userspace components according to active policies/rules. `auditd` typically receives and stores/forwards audit records on Linux; capabilities depend on kernel config, distribution, and policy.

### 5.1. Check Status Before Intervening

On a lab host with Audit tools:

~~~bash
# Audit subsystem status:
sudo auditctl -s

# List currently loaded rules:
sudo auditctl -l

# Search events by rule-defined key:
sudo ausearch -k identity_changes -ts recent
~~~

These read-only commands may require `sudo`; if tools are missing or kernel/audit configs differ, consult the platform team. Do not install or enable auditing on production nodes solely to run lab exercises.

### 5.2. Example Watch Rule in a Lab

A rule watching identity file modifications:

~~~bash
# Run only on lab machines where you hold admin rights:
sudo auditctl -w /etc/passwd -p wa -k identity_changes
~~~

This illustrative rule records operations interpreted by kernel audit as `w` (write) and `a` (attribute change) on the watched path. `-k identity_changes` attaches a search key. Verify kernel, filesystem, and audit compatibility; a watch rule **does not guarantee** detecting all tampering if an attacker compromises the kernel or audit subsystem.

Rules added live via `auditctl` are normally **not persistent across reboots**. In production, manage rules through distro mechanisms and reviewed IaC, measure overhead, and verify auditing persists after reboot. Never disable auditing solely over overhead concerns without a formal operational decision.

### 5.3. What Should Be Monitored?

| Group | Example Targets | Rationale |
|---|---|---|
| Identity & host privileges | `/etc/passwd`, `/etc/group`, `/etc/shadow`, `sudo` policy | Account, admin privilege, or credential edits |
| Logins / SSH | SSH daemon config, auth logs, SSH authorized keys within valid scope | Unplanned administrative access |
| Systemd & startup | Unit files/overrides, cron/systemd timers | Persistence mechanisms or altered service commands |
| Kubelet & runtime | Kubelet config, runtime config, systemd unit flags | Altering how nodes create/run containers |
| Runtime/Kubernetes credentials | Node-related certs/config files (metadata and access events only) | Unauthorized access to node identity |
| Security controls | Audit rule configs, seccomp/LSM policy files, monitoring agent configs | Weakening protections or disabling monitoring |

These paths are **conditional examples**; not every Linux distro uses identical layouts. When designing audit rules, carefully scope target events, rename/replace coverage, log volume limits, and read permissions—never log raw secret contents.

### 5.4. Linux Audit Is Not Kubernetes Audit

When a service account creates an unauthorized Pod, **Kubernetes API audit** helps answer which identity used verb `create`, which resource, namespace, timestamp, and response. Linux Audit sees node-level file/process actions, yet **does not natively represent RBAC semantics of API server requests**.

Tracing from a CI command to a newly running container requires combining at least: CI logs, API audits, kubelet events/runtime logs, image digests, and node status.

## 6. Container Log Collection and Pod Lifecycle Effects

Containerized apps should emit structured logs to **stdout/stderr** rather than writing files inside container writable layers. Kubelet/runtime stores CRI-formatted logs on the node, commonly under `/var/log/pods` with symlinks in `/var/log/containers`. Exact paths depend on distro/runtime and node configuration.

~~~bash
kubectl -n <namespace> logs <pod> -c <container> --timestamps
kubectl -n <namespace> logs <pod> -c <container> --previous --timestamps
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get events --sort-by=.lastTimestamp
~~~

`--previous` helps only if a prior container terminated and its logs remain. When Pods or nodes are replaced, local logs vanish; therefore **ship logs off-node centrally** before rotation, eviction, or deletion.

Never write secrets to stdout/stderr. A logged value spreads across collectors, queues, SIEMs, backups, and reader accounts. Collector redaction helps, yet **preventing sensitive output at the application source is primary**.

### 6.1. Metadata to Attach Before Central Storage

Every container log record should carry:

- Cluster/environment/node.
- Namespace, Pod UID, container name/ID.
- Workload owner (Deployment/Job) and image digest or trusted reference.
- Source stream (`stdout`/`stderr`) and source timestamp.
- Trace/request ID if present (never use such IDs as credentials).

Enrichment can query the Kubernetes API, yet keep the collector's ServiceAccount least-privilege: read only required resource metadata. Never grant `secrets` read permission to log collectors without a valid requirement.

### 6.2. Log Rotation, Retention, and Backpressure

Kubelet provides container log rotation settings such as `containerLogMaxSize` and `containerLogMaxFiles`, though exact config/behavior depends on kubelet version and managed Kubernetes platform. Never treat `kubectl logs` as durable storage.

When the collector temporarily loses connectivity:

1. Is there a durable buffer or queue sized for short outages?
2. Does the buffer enforce a size cap and disk-pressure alerts?
3. Under overload, do logs drop or block workloads? Is that behavior documented in runbooks?
4. Are high-priority security events routed separately?
5. Upon reconnection, are backlogs, duplicates, and ingestion lag monitored?

Set resource limits on collectors so a log-flooding Pod cannot choke the entire node. Conversely, avoid setting limits so tight that collectors OOM-kill right during incidents requiring logs.

## 7. Centralized Storage and Protecting Log Integrity

An adversary with node root privileges can alter or wipe many local log sources. Thus, a sound defense **ships data promptly outside the node's trust domain**.

### 7.1. Required Protection Layers

| Layer | Objective | Example Controls |
|---|---|---|
| Transport | Prevent eavesdropping and spoofing in transit | TLS/mTLS, CA and collector identity verification |
| Authentication | Know which node/agent submits logs | Workload identity, short-lived credentials, rotation |
| Authorization | Agent writes only to assigned streams/indices | Write-only ingest permissions, separated from read/delete rights |
| Retention | Retain logs per security/ops mandates | Source- and sensitivity-based retention policies |
| Tamper resistance | Prevent or detect post-ingest edits/deletes | Object lock/WORM or append-only storage, access audits, signatures/hash chains where fitting |
| Confidentiality | Prevent exposing secrets or user data | Data minimization, redaction, encryption at rest, read RBAC |
| Availability | Keep collecting when downstream systems degrade | Bounded buffers, retries, queue/lag/drop monitoring |
| Traceability | Prove ordering, origin, and completeness | Source IDs, sequence/offsets, ingestion timestamps, schema versions |

**TLS does not stop logs from being modified after storage.** Signatures/hash chains also cannot prevent **dropped events** if an attacker kills the logger before records are written. Combine ingestion-rate monitoring, agent heartbeats, storage access audits, and gap checks.

### 7.2. Access Governance and Data Hygiene

Logs can carry IPs, user identifiers, stack traces, and occasionally sensitive data. Design:

- Collect only fields needed for operations and investigations; avoid full HTTP payloads/secrets.
- Enforce role-, tenant-, and purpose-based read permissions.
- Audit search queries, exports, retention changes, index edits, and deletions.
- Encrypt data in transit and at rest with keys in approved KMS.
- Align retention periods with legal/contractual/organizational policy rather than guessing one fixed day count everywhere.

### 7.3. Events Warranting Immediate Alerts

Monitor closely for:

- Collector stops shipping while the node remains active.
- Sudden log volume drops, spikes, or ingestion lag exceeding thresholds.
- Log deletion permissions, retention policies, or pipeline configs modified.
- Audit subsystem errors, abnormal backlogs, or lost events.
- Source log timestamps diverging sharply from ingestion timestamps.

Recording `received_at` on the collector/store helps diagnose shipping delays, yet **never replaces the event's source timestamp**.

## 8. Time Synchronization: Foundation of Investigation Timelines

An incident typically spans multiple systems:

~~~text
09:15:30 UTC  — API audit: service account creates Pod
09:15:31 UTC  — kubelet: requests image pull
09:15:33 UTC  — runtime: container starts running
09:15:41 UTC  — runtime monitor: anomalous process
09:15:42 UTC  — SIEM: alert received
~~~

If the node clock **lags by 3 minutes**, kubelet logs might carry 09:12 while API audit shows the true time—misleading investigators into thinking the container ran **before** Pod creation. Even small skews distort sequence analysis, certificate validity checks, and token expiration checks.

### 8.1. UTC, Timezones, and Clocks

| Concept | Meaning | Notes |
|---|---|---|
| **UTC** | Consistent time representation standard | Prefer timestamps with `Z` or explicit offset |
| **Local timezone** | Regional display formatting | Do not confuse timezone display with clock adjustment; store logs in UTC |
| **Realtime/wall clock** | OS civil clock | Can be stepped/slewed by time sync or admins |
| **Monotonic clock** | Monotonically increasing clock for measuring durations within one boot per kernel semantics | Do not compare directly across separate hosts |
| **Boot ID** | Identifier for a Linux boot session | Pair with monotonic timestamps to order events on one node |
| **Clock offset** | Difference against reference time source | Measure and alert when exceeding service needs |
| **Ingestion time** | When the SIEM received the record | Useful for queue delay/gap detection, not equivalent to event time |

To measure how long an operation took, use **monotonic time** inside the process where supported rather than subtracting two wall-clock timestamps vulnerable to clock jumps. For cross-host correlation, use synchronized UTC and document estimated clock offsets.

### 8.2. NTP, NTS, and PTP

- **NTP:** protocol synchronizing clocks against time servers. Linux hosts may use `chrony`, `systemd-timesyncd`, or equivalents with differing precision and policies.
- **NTS (Network Time Security):** adds authenticated protection to NTP exchanges where supported by client/server; check trust anchors, DNS, TLS, and reachability.
- **PTP:** used where higher precision is needed with specialized hardware/network support; not required by default for every container node.

Use **one clearly governed time synchronization client** per host; avoid multiple daemons competing to adjust the clock. Cloud VMs and managed nodes may already provide platform time services.

### 8.3. Threat Model for Time Sources

- Untrusted or spoofed NTP sources can skew clocks.
- Lost connectivity to time servers causes gradual drift.
- Altered time-server hostnames/DNS redirect nodes to bad sources.
- Administrators adjust clocks manually without change records.
- VM suspend/resume, host migrations, or unstable clocks trigger steps.

Required controls: organizationally approved time sources, restricted config edit access, offset and reachability monitoring, NTS authentication where supported, alerts on abrupt clock steps, and audits of time-management actions.

## 9. Configuring and Verifying Time on Linux

### 9.1. Inspect Before Changing Anything

Relatively safe observation commands:

~~~bash
date --utc --iso-8601=seconds
timedatectl status
timedatectl show -p NTPSynchronized -p Timezone

# If node uses chrony:
chronyc tracking
chronyc sources -v
~~~

`timedatectl` requires systemd; `chronyc` works only when `chronyd` is running and accessible. `NTPSynchronized: yes` is a signal, **not a guarantee that every event timestamp is exact**. Also inspect offset, chosen sources, reachability, and historical alerts.

### 9.2. Example `chrony` Source Policy

Illustrative snippet for `chrony.conf` in an **authorized lab or host**:

~~~text
# Hostnames below are examples; replace with approved internal time sources.
server ntp1.internal.example iburst
server ntp2.internal.example iburst
server ntp3.internal.example iburst

minsources 2
rtcsync
~~~

`minsources 2` requires at least two suitable sources before `chrony` updates the clock; this reduces single-source reliance, yet **can leave the host unsynchronized** if network outages drop two sources. Real designs must weigh availability, reliability, and cloud infrastructure.

Do not copy this snippet onto production nodes without verifying the active time daemon, provider policies, firewall/DNS rules, and precision requirements. After deploying via configuration management, re-verify `chronyc tracking` and `chronyc sources -v`.

### 9.3. NTS in Supported Environments

With `chrony` versions and time servers supporting NTS, configs may add the `nts` option on `server` lines per version docs. Verify NTS-KE/TLS handshakes, certificates, and firewalls; NTS does not ensure accuracy if poor sources are selected or networks fail.

**Never manually run `chronyc makestep` or `date -s` on production nodes** solely to make logs "line up." Large wall-clock jumps disrupt token/certificate validity, scheduled workloads, and forensic analysis. If severe skew needs remediation, coordinate with the platform team, record offsets before/after, and file a change record.

### 9.4. Designing Alert Thresholds

No single offset threshold fits every workload. Outside microsecond-critical environments, operations might set:

- **Warning** alert when offset exceeds SLO thresholds over a sustained period.
- **Critical** alert on prolonged loss of sync or offset threatening token verification / event ordering.
- Separate audit records for clock steps, NTP source changes, or time-daemon restarts.
- Dashboards comparing source timestamps against ingestion timestamps to spot drift/queue lag.

Base thresholds on business needs, log resolution, virtualization, and empirical measurements. If timestamps have only 1-second resolution, never claim millisecond event ordering.

## 10. Integrity Monitoring: Verifying What Changed

**File Integrity Monitoring (FIM)** compares live file/directory states against a verified baseline—hashes, owner/group, mode, size, timestamps, and attributes.

**Not every change is an attack.** Kernel patches, runtime upgrades, certificate rotations, and kubelet config updates are legitimate changes. An FIM process must answer: "How did the file change?" and "Does it match an approved change/release?"

### 10.1. What Belongs in FIM Scope

| Group | Examples on Linux / Kubernetes Nodes | What to Verify |
|---|---|---|
| SSH / `sudo` config | `/etc/ssh/sshd_config`, `sudoers`, and include files | Administrative privileges and remote access |
| Host identity | `/etc/passwd`, `/etc/group`, and related files | New or altered accounts/groups |
| Systemd & persistence | Unit files, overrides in `/etc/systemd/system`, timers | Unexpected processes started at boot or on schedules |
| Kubelet / runtime | Kubelet and `containerd`/`CRI-O` configs, units, flags | Image policies, runtime endpoints, node security |
| Kernel modules / boot | Kernel images, modules, bootloader configs | Low-level execution path modifications |
| Logging & time | `journald`, `auditd`, collector, `chrony`/time configs | Disabled visibility or timeline tampering |
| LSM / seccomp | AppArmor/SELinux profiles, security agent configs, node seccomp profiles | Policy downgrades |
| Critical binaries | `kubelet`, container runtime, `sshd`, `sudo`, admin tools | Binaries replaced outside packages/releases |
| Static Pod manifests | Static Pod manifest directory if used by node | Added or edited control-plane/host workloads |
| Images & deployments | Image digests, signatures, provenance, PodSpecs | Artifacts/specs altered outside release pipelines |

Paths **depend on distro and cluster type**, especially on managed Kubernetes or immutable OSes. Never scan one hardcoded path list and declare safety if the system uses different paths.

### 10.2. Where FIM Generates Noise

Rapidly changing directories (caches, runtime sockets, logs, kubelet state, container writable layers) flood alerts if every file is hashed. Instead:

- Curate security-critical configs and binaries.
- Separate **immutable resources to hold constant** from **dynamic paths monitored via events/behavior**.
- Write narrow exclusions by exact path or change type rather than ignoring entire critical trees.
- Tune scan schedules and prioritize sensitive files during suspicious events.
- Account for symlinks, mounts, overlay filesystems, and extended attributes when building baselines; simple content hashes miss several metadata changes.

### 10.3. "Hash Changed" Does Not Always Mean "Hacked"

A hash checks **whether byte contents match**. It cannot answer by itself:

- Who modified the file?
- Was the change approved?
- Was the file shadowed via an unexpected symlink or mount?
- Did a process read a secret without modifying the file?
- Are the kernel or FIM agent themselves compromised?

Combine FIM with audit events, change management, CI/package provenance, trusted source hashes/signatures, and runtime telemetry for triage.

## 11. Building and Protecting the FIM Baseline

A meaningful baseline must come from a **known-good** state. Never simply re-run init after a critical alert and treat the new state as normal.

### 11.1. Proper Baseline Workflow

1. **Provision trusted host:** build node from a golden image or verified provisioning pipeline.
2. **Apply approved config:** kernel/runtime packages, kubelet config, logging, time, security agents.
3. **Record version bindings:** OS image/package versions, node ID, cluster, CI/release record, and timestamp.
4. **Capture baseline:** compute hashes and metadata per FIM policy, recording rule set/version.
5. **Protect baseline:** store off-node with restricted write/delete permissions, auditing, and verifiable integrity.
6. **Compare periodically:** on-node or via trusted measurement agent; ship results centrally.
7. **Triage changes:** correlate with change tickets, deploy windows, and package sources.
8. **Update baseline under review:** only after confirming legitimate changes; retain prior baselines for investigations.

### 11.2. AIDE — Baseline-Based FIM Tool

**AIDE** (Advanced Intrusion Detection Environment) builds a database of file attributes/hashes per configured rules and checks live state against it.

**Conceptual syntax** example once AIDE is installed and configured on a lab machine:

~~~bash
sudo aide --init
sudo aide --check
~~~

Exact paths and how the initialized database (e.g., `aide.db.new`) is promoted depend on distro and AIDE config. **Never automatically overwrite the real baseline with a newly generated database after detecting diffs.** Before production rollout, check exclusions, I/O overhead, database access permissions, and how the baseline is protected against root attackers.

### 11.3. Package Manager File Verification

Package managers offer built-in file checks:

~~~bash
# On RPM-based systems (if available):
rpm -Va

# On some Debian/Ubuntu systems (if supported by dpkg and applicable):
dpkg -V
~~~

These commands are **not** malware scanners and do not cover files outside package management. They can flag expected edits in config files, permissions, or checksums. Understand their output flags and package metadata, correlating with change records.

### 11.4. Independent Reference Sources

To reduce reliance on potentially tampered on-node data:

- Compare binaries/configs against **signed packages or golden images** from approved pipelines.
- Cross-check running container image digests against registry/CI records.
- Store baselines in independent, versioned storage that nodes/agents can only read.
- For higher assurance, evaluate measurement/attestation, boot integrity, or hardware-backed roots of trust per platform support.

Even when a scanner reports "unchanged," the valid conclusion is **no difference detected within the checked scope, algorithms, and timestamp**, not proof the host cannot have been compromised.

## 12. Linux IMA/EVM, `fs-verity`, and `dm-verity`: How Do They Differ from Traditional FIM?

Beyond scheduled FIM, Linux offers lower-level integrity mechanisms. They are not interchangeable:

| Mechanism | Primary Goal | Characteristics & Limitations |
|---|---|---|
| **AIDE / FIM** | Compare files and metadata against baseline | Usually scheduled or triggered; detects changes post-modification |
| **IMA measurement** | Record file measurements into a measurement list per policy | Supports attestation; policy and platform dictate what is measured |
| **IMA appraisal** | Verify files match signature/hash policies before certain operations | Enforces policy when backed by proper keys/trust and kernel config |
| **EVM** | Protect integrity of security metadata on files | Complements IMA/LSM; requires managing xattrs/keys/policies |
| **`fs-verity`** | Verify contents of verity-enabled files via Merkle tree on read | Useful for read-only protected files; does not inherently authenticate digest trust |
| **`dm-verity`** | Verify integrity of block devices / immutable filesystem images | Ideal for immutable OS images/partitions; requires trusted root hash/chain |

Choose based on host strategy: immutable nodes may favor signed OS images + `dm-verity`; traditional nodes need FIM/auditing; high-assurance environments may adopt IMA attestation. **Never flip on IMA/EVM enforcement suddenly in production** without thorough testing, as bad policies/keys can block valid binaries or prevent nodes from booting/operating.

For containers: **image-layer** scans/SBOMs/signatures verify build and distribution artifacts; **host** FIM/IMA watches binaries/configs/node state; runtime monitoring watches post-start behavior. All three layers complement rather than replace each other.

## 13. Safe Lab A — Reading Logs and Inspecting Clocks

This exercise **only reads state** on an authorized lab Linux host. Do not alter time, restart daemons, or edit host configs.

### 13.1. Gather Baseline Info

~~~bash
date -u --iso-8601=seconds
timedatectl status

# Only if chrony is in use:
chronyc tracking
chronyc sources -v
~~~

Record into a table:

| Item to Record | Example Explanation |
|---|---|
| Current UTC | ISO 8601 timestamp with `+00:00` or `Z` |
| Time synchronization | Enabled or not; which daemon actually manages it |
| Reference source | Selected time source and reachability |
| Offset / measurement time | Client-reported offset and observation window |
| NTP/NTS status | Whether NTS authentication is used, with evidence vs. assumption |

Never paste tokens, internal identifiers, or sensitive node addresses into public submissions.

### 13.2. Read Host Logs

~~~bash
journalctl -b --utc --no-pager -n 30
journalctl -k -b --no-pager -n 30
journalctl --list-boots
~~~

If systemd is absent, document the host's actual log source and why `journalctl` cannot run. Check timestamps, timezones, unit/process sources, and whether prior boots are retained.

### 13.3. Inspect Audit State When Authorized

~~~bash
sudo auditctl -s
sudo auditctl -l
~~~

Do not add audit rules to this host during this read-only lab. Record whether auditing is enabled and why if tools are missing. **Never infer** that all node activity is recorded merely because audit status is enabled.

### 13.4. Analysis Questions

1. A journal event has a UTC timestamp while an app renders local time: is this a clock bug or a display difference?
2. When a container restarts, do `--previous` logs and the host journal retain sufficient events?
3. If `journalctl -u kubelet` is empty, what other sources must be checked before concluding kubelet logs nothing?
4. If the collector stops for 10 minutes, where do logs buffer, and could rotation or `DiskPressure` occur?

## 14. Safe Lab B — Detecting Changes with SHA-256

This lab creates a **private temporary directory you own**, writes a mock config file, computes checksums, modifies data, and detects the diff. Never edit `/etc`, kubelet, logs, or system binaries.

### 14.1. Create Baseline in Temporary Directory

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
cd "$LAB_DIR"

printf 'allowed_registry=registry.example.test\n' > settings.conf
sha256sum settings.conf > baseline.sha256
sha256sum --check baseline.sha256
~~~

The first check typically returns `settings.conf: OK`. This is a baseline for the **lab-created file**, proving nothing about production hosts.

### 14.2. Simulate a Change Requiring Verification

~~~bash
printf 'privileged_mode=true\n' >> settings.conf
sha256sum --check baseline.sha256
~~~

The subsequent check should return **FAILED** or a non-zero exit code because contents changed. In DevSecOps, reconcile this against release/change tickets. Never update `baseline.sha256` just to make checks green without system owner approval.

### 14.3. Clean Up Lab Directory

Only after verifying `LAB_DIR` points to the exact temporary folder you created:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
cd /
# Run only after confirming this is the lab folder containing no other data:
rm -f -- "$LAB_DIR/settings.conf" "$LAB_DIR/baseline.sha256"
rmdir -- "$LAB_DIR"
~~~

In a different shell session or if `LAB_DIR` is unset, never run speculative delete commands. Storing the hash in the same directory writable by the same user is an **intentional lab limitation**; production baselines must be stored independently and tied to approved configs/images.

### 14.4. Meaning and Limitations

- SHA-256 tells whether **contents match or changed** per computed hash.
- A hash cannot tell **who edited it**, **why**, or **whether the new version is approved**.
- Attackers can alter both file and baseline if they control where both are stored.
- Integrity scanners need read access; what they read may not expose shadowed mounts or certain metadata changes.
- Trusted baselines, access controls, and audit events remain indispensable.

## 15. Connecting All Three Capabilities in an Investigation

Suppose an alert reports a container runtime config file changed on a node outside any change window. Verifiable analysis steps:

| Step | Question | Evidence |
|---|---|---|
| 1. Confirm | Which file, hash/owner/permissions changed? | FIM alert, baseline version, live metadata |
| 2. Check time | Is the node synced, and what is its offset? | `chrony`/`timesyncd` status, time-source logs |
| 3. Build timeline | Which process edited the file and when? | Linux Audit, `journald`, runtime agent |
| 4. Check governance | Is there a valid CI/change ticket or admin action? | IaC/deploy pipeline, change records, auth logs |
| 5. Assess impact | Did the runtime restart? Do new Pods have altered configs? | Kubelet/`containerd` logs, Pod events, node state |
| 6. Correlate artifacts | Which image digests and provenance are running? | Kubernetes Pod status, registry/CI records |
| 7. Respond | Is node isolation needed or just config drift remediation? | Incident severity, asset criticality, on-call decision |

Suppose FIM logs an alert at 09:14 UTC, journal shows an edit at 09:11 UTC, and API audit shows a Pod created at 09:12 UTC. If the node lags by 5 minutes, sequence interpretation reverses. **Always preserve original timestamps and measured offsets**, along with ingestion time; when reconstructing timelines, document error bounds and known causal links without silently altering raw logs.

### 15.1. Classifying Outcomes

**Legitimate:** an approved pipeline node update with signed packages inside a change window, followed by reviewed baseline update. Not necessarily an incident.

**Suspicious:** out-of-window change mismatching approved images/configs, audit showing unusual accounts, or sudden log gaps. Open investigation and preserve evidence.

**High risk:** runtime binaries or audit/time configs altered alongside collector heartbeat loss or unauthorized processes/mounts. Consider isolating the node and escalating incident response.

Never judge solely by FIM alert severity. A minor edit under `/etc/systemd/system` can outweigh dozens of cache changes depending on context and actor privileges.

## 16. Designing Actionable, Low-Noise Alerts

| Alert | Source | Guiding Condition | Response |
|---|---|---|---|
| Node lost log heartbeat | Collector/SIEM | Node stays Ready yet ingestion stops past threshold | Check pipeline, disk, collector perms, network; escalate if critical logs drop |
| Sudden log-rate spike | `journald`/CRI/collector metrics | Exceeds baseline and nears buffer/rotation limits | Identify source workload; protect node disk and log retention |
| Time drift | `chrony`/NTP metrics | Offset or loss of sync exceeds SLO threshold | Verify time sources/network; document timeline offset |
| Abnormal clock step | System logs/time daemon | Significant wall-clock jump outside change window | Check admin actions, time sources, certificate impact |
| Critical file changed out-of-schedule | FIM + change inventory | Hash/owner/mode changed with no matching release | Preserve evidence, check CI/config, evaluate isolation |
| Audit rules/config changed | Linux Audit, FIM | Action outside approved identities/workflows | Escalate immediately to security/on-call |
| Binary/runtime modified | FIM, package verification | Digest mismatches trusted packages/images | Do not promote baseline prematurely; inspect host integrity |

Base thresholds on live data: batch workers have different log rates than APIs; virtualized `chrony` offsets differ from PTP systems; config churn rises during rollouts. Context-free alerts cause fatigue, while overly broad ones miss real threats.

### 16.1. SLOs for Logging and Integrity Monitoring

Set concrete targets:

- **Coverage:** % of nodes shipping `journald`/audit/container logs and FIM results to intended stores.
- **Freshness:** p95/p99 latency from event time to SIEM ingest, including queue distribution.
- **Completeness:** dropped-event rates, log gap counts, nodes missing heartbeats.
- **Clock health:** % of nodes synced, out-of-threshold offsets, unreachable time sources.
- **Integrity response:** time from sensitive file change to detection, triage, and decision.
- **Recoverability:** ability to query logs after node restart or replacement.

Never reduce everything to "logging enabled = yes." Investigative readiness depends on whether events are captured, shipped, retained, queried, and correlated.

## 17. Response Workflow When Host Tampering Is Suspected

### 17.1. Detection and Triage

Immediately gather: node ID, cluster, boot ID, detection timestamp, clock/offset status, collector lag, old/new file paths and digests, actor if known, running Pods/containers, runtime version, and active change windows.

Determine whether evidence points to host compromise vs. benign drift:

- Did only one file change right after a valid patch?
- Do multiple independent log sources corroborate the change?
- Is there anomalous activity around credentials, ServiceAccounts, image pulls, or process execs?
- Was auditing disabled or were events dropped?
- Did sibling nodes receive the same update?

### 17.2. Containment

If node compromise is suspected, operations may halt new Pod scheduling (e.g., `cordon`), enforce network isolation at the appropriate layer, migrate workloads, and revoke related credentials. **`cordon` does not isolate networking or stop running processes.** Draining/deleting Pods can destroy in-container forensic evidence, so balance containment against evidence capture.

Never run commands to adjust clocks, purge logs, or "accept baseline" to clear alerts before verification—those destroy timelines and evidence.

### 17.3. Evidence Preservation

- Collect logs already shipped to SIEM, Kubernetes API audits, and registry/CI records.
- When authorized with proper tools, capture `journald`/audit state, FIM metadata, package inventories, and node/runtime configs.
- Record UTC timestamps and measured offsets at collection; document sources and chain of custody.
- Tier trust levels: local logs on a suspected compromised host may be tampered with; remote logs are more reliable yet still need continuity checks.
- Restrict viewing of secret-bearing captures; follow approved forensic procedures.

### 17.4. Recovery

1. Identify root cause: patch drift, leaked credentials, user access, container escape flaw, package supply chain, misconfiguration, or attack.
2. Close entry paths and revoke/rotate potentially exposed tokens and keys.
3. If host integrity is untrusted, prefer **rebuilding/reimaging the node from a trusted golden image** over patching a few files in place.
4. Redeploy workloads from scanned/verified image digests; review RBAC, security contexts, and secrets.
5. Verify time synchronization, logging pipelines, and a fresh FIM baseline from the approved clean state.
6. Monitor alerts, log heartbeats, drift, and runtime events post-recovery.
7. Conduct post-incident review; update policies, coverage, and runbooks.

Never treat "FIM check passed again" as proof the node is clean without addressing whether attackers control the baseline, scanner, or kernel.

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Enabling `journald` gives immutable logs." | `journald` is primarily local storage; root/host compromise can alter logs. Remote storage and independent integrity/access controls are required. |
| "Kubernetes Events suffice for API audits." | Events are operational state with short TTLs; Kubernetes API audit is needed for actor/verb/request history. |
| "`kubectl logs` keeps all logs of deleted Pods forever." | Local CRI logs and rotation have finite lifespans; dedicated log shipping is required. |
| "ISO 8601 timestamps are always accurate." | Formatting does not prove clock sync; offset and time sources must be checked. |
| "Setting timezone to UTC syncs time." | Timezone controls display; clock accuracy requires NTP/PTP and verification. |
| "`chrony` synchronized = exact time across all hosts." | Offsets, untrusted sources, network jitter, and clock steps still occur. |
| "Unchanged hashes mean no compromise." | FIM watches scoped files; memory-only attacks, data reads, or compromised baselines leave hashes unchanged. |
| "Having FIM eliminates needing audit." | FIM shows what changed; audits show actor/action/timeline within rule scope. |
| "Whenever AIDE flags a change, update the baseline." | Verify change approval first to avoid blessing malicious states. |
| "Signed images prove host files cannot be modified." | Image supply chain and host file integrity are distinct trust boundaries. |
| "More logging is always better." | Excessive logging leaks secrets, fills disks, and drops critical events. |
| "Cordoning a node isolates the host." | Cordon only stops new scheduling; it neither blocks networking nor stops running processes. |

## 19. Self-Check Scenarios

### Scenario 1 — API vs. Node Desynchronization

API audit logs Pod creation at 10:01:00 UTC; kubelet logs image pull at 09:58:05 UTC. The node is discovered to have a clock lagging roughly three minutes.

**Question:** Can you conclude the Pod ran before creation? Which timestamps must be preserved?

**Hint:** Not yet. Keep original timestamps, ingestion timestamps, measured offset and measurement time, plus `chrony` history/boot ID if available; reconstruct timelines with explicit uncertainty bounds.

### Scenario 2 — Kubelet Config File Modified

FIM detects a config change, while the platform team just rolled out a kubelet upgrade. No abnormal CPU events appear.

**Question:** Should you resolve this by updating the baseline immediately?

**Hint:** No. Correlate with change tickets, checksums from trusted releases/OS packages, active config effectiveness, and file modification audits; update the baseline only after confirming legitimacy.

### Scenario 3 — Collector Disconnected During Incident

For 20 minutes, heavy traffic drives massive container stderr output. The collector cannot reach SIEM, and the node nears disk exhaustion.

**Question:** Which controls must work together?

**Hint:** Check buffer/quotas, log rotation and ingestion lag, throttle noisy non-essential logs, prioritize security events, restore pipeline connectivity, and monitor `DiskPressure`. Do not let logging trigger node DoS.

### Scenario 4 — Empty Pod Logs After Restart

A Pod is replaced during rollout, and `kubectl logs --previous` returns nothing. SRE claims no issue occurred.

**Hint:** Old logs may have rotated/cleared or the old Pod was garbage-collected. Check central log storage, node `journald`/kubelet/runtime logs, Events, and rollout history.

### Scenario 5 — Verifying Files with SHA-256

A config file is altered, and the attacker also updates the baseline checksum file in the same directory.

**Question:** Why can the check still pass, and what must change?

**Hint:** A co-located baseline lacks independence and can be forged. Store baselines in separate permissioned storage with versioning/immutability or signatures, cross-checking CI/OS images and audits.

### Scenario 6 — Choosing the Right Log Source

A ServiceAccount unexpectedly holds `create pods` rights. A new container appears on a node running an unplanned process.

**Question:** Use Linux Audit or Kubernetes audit to find who requested Pod creation? What else traces into the container?

**Hint:** Kubernetes API audit reveals actor/verb/resource; combine with Pod UID, kubelet/runtime events, container ID, image digest, registry/CI records, and Linux/runtime telemetry.

### Scenario 7 — Distinguishing Logs from Metrics

The system has only per-minute CPU graphs showing a spike simultaneous with an FIM alert. Is that enough to conclude an unknown binary executed?

**Hint:** Not yet. Metrics show resource consumption; you need process exec/audit/runtime alerts, file integrity evidence, and correlated logs.

## 20. DevSecOps Host Protection Checklist

### Log Sources and Pipelines

- [ ] Identified host/kernel, `journald`, Linux Audit, kubelet, runtime, container stdout/stderr, Kubernetes API audit, and CI/registry sources.
- [ ] Mapped storage paths, forwarding methods, retention, owners, and read/write permissions per source.
- [ ] Log collectors use least-privilege identities and TLS; write-only ingest permissions enforced where supported.
- [ ] Configured rotation, queues, disk budgets, and log-drop/backpressure alerts.
- [ ] Records carry standardized timestamps and cluster/node/Pod/container/image metadata for correlation.
- [ ] Secrets/tokens excluded from logs; redaction and data-hygiene rules enforced.
- [ ] Off-node storage and verifiable tamper resistance in place; heartbeats and gaps monitored.

### Time

- [ ] Verified whether hosts use `chrony`, `systemd-timesyncd`, or platform time services.
- [ ] Only approved time sources used; sync state and offsets monitored.
- [ ] Stored in UTC or explicit timezones; event time distinguished from ingestion time.
- [ ] Alerts configured for clock steps, lost time sources, and SLO-breaching offsets.
- [ ] Never arbitrarily adjust production clocks without impact assessment and evidence capture.

### Integrity

- [ ] Scoped critical files: identity/`sudo`/SSH, systemd, kubelet/runtime, audit/time/security configs, binaries, and static Pod manifests as applicable.
- [ ] Baselines built from approved hosts/OS images and configurations.
- [ ] Baselines protected off-host with versioning and change history.
- [ ] Legitimate post-patch FIM changes distinguished from out-of-band modifications.
- [ ] FIM combined with audits, package verification, image signatures/provenance, and runtime telemetry.
- [ ] Evaluated IMA/EVM/`fs-verity`/`dm-verity` where aligned with architecture and assurance goals.
- [ ] Tested detection of unauthorized file edits, dropped logs, and clock drift in lab.

### Response

- [ ] Runbooks exist for triaging dropped logs, clock skew, and FIM violations.
- [ ] Remote logs, original timestamps, clock offsets, image digests, and chain of custody preserved.
- [ ] Criteria defined to isolate/rebuild nodes and rotate credentials when host integrity is untrusted.
- [ ] Post-recovery checks verify log shipping, time sync, and fresh baselines from clean state.

## 21. References

Useful official documentation when implementing on specific Linux/Kubernetes versions:

1. [systemd — journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html): storage modes, quotas, retention, and rate limiting.
2. [systemd — journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): querying logs by unit, boot, and time range.
3. [Linux Audit documentation](https://github.com/linux-audit/audit-documentation): audit rules, event model, and audit subsystem operations.
4. [chrony documentation](https://chrony-project.org/documentation.html): configuration, time sources, and `chronyc tracking`/`sources`.
5. [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container logs, logging agents, and collection patterns.
6. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): Kubernetes API audit policies and backends.
7. [AIDE documentation](https://aide.github.io/): baseline databases and file integrity checking.
8. [Linux kernel — IMA documentation](https://docs.kernel.org/security/IMA-templates.html): IMA measurement templates and concepts.
9. [Linux kernel — fs-verity](https://docs.kernel.org/filesystems/fsverity.html): verifying file contents with Merkle trees.
10. [Linux kernel — dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html): verifying block-device integrity.

## 22. Key Takeaways

**Logs show what the system did; time synchronization establishes when and in what order events happened; FIM reveals whether host state diverged from an approved baseline.** Yet all three have limits: local logs can be deleted, clocks drift, and hashes/baselines can be forged if controlled by an attacker.

Resilient host protection requires **multi-source collection → UTC timestamps with measured offsets → secure shipping to an independent trust domain → baseline verification against trusted artifacts/policies → correlating logs with changes and image digests → alerting, investigating, isolating, and rebuilding when needed**.

This foundation enables DevSecOps teams not only to deploy securely configured containers, but also to prove **which configurations the host actually enforced, what changed post-deployment, and which evidence remains trustworthy during an incident**.