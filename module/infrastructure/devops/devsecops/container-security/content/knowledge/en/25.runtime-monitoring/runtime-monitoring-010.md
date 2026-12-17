# Verifying Detection Coverage and Operational Cost

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, distribution, vulnerability scanning, SBOM, registry, Linux privileges, secrets, Kubernetes/Pod Security, runtime monitoring, and incident response.  
> **Chapter:** Runtime Monitoring.  
> **Problem Statement:** Establish a methodology to **measure and verify detection coverage**, alert effectiveness, and **operational cost** of a container/Kubernetes monitoring system, rather than relying solely on the assumption that "having an agent installed means we are safe."  
> **Scope:** Linux Kubernetes and related event sources; Windows, serverless, sandbox runtimes, managed clusters, and vendor-specific configurations are referenced where needed. Labs are executed only in a dedicated, authorized `detection-lab` namespace using unprivileged Pods and synthetic data. Do not run exploits, read real secrets, perform unauthorized scans, disrupt nodes, or congest telemetry.

## 1. Opening Scenario: 100% of Nodes Have Agents, Yet Incidents Go Unseen

A platform has 80 worker nodes. The dashboard displays "runtime sensor healthy: 80/80," Falco or another eBPF-based detector is running, and the SIEM ingests millions of events per day. When the response team runs a drill executing `kubectl exec` into an application Pod and launching a shell, no alert reaches the on-call engineer.

Deeper investigation reveals:

- The node agent captured some process events, but Pod UID/container ID enrichment lagged when Pods were very short-lived.
- The default rule set had disabled the shell rule because it previously generated too many false positives from legitimate automation.
- Some events were dropped during workload CPU bursts; the dashboard only counted whether the node agent was "Running."
- The forwarder pipeline shipped data to the analytics store, but triage rules relied on namespace labels rather than actual workload identity.
- API server audit logs were not ingested, so the security team could not distinguish `kubectl exec` from a shell spawned by the application itself.
- Alerts existed in the console but were not routed to on-call responders; actual useful detection time was effectively zero.
- Rising data ingestion costs led the operations team to shorten retention without measuring the impact on forensic traceability.

**Lesson:** *Sensor deployment* coverage differs from *event visibility*, *behavioral detection capability*, *alert reliability*, and *actionability*. A runtime monitoring system must be **verified end-to-end** and balanced against cost, latency, noise, access privileges, and data risk.

### 1.1. Questions to Answer

1. How many nodes have the sensor installed, and how many critical workloads do those nodes represent?
2. Which signal sources cover each risky behavior? Are API requests, process events, and network actions visible?
3. How long does it take from when a behavior occurs until an alert reaches on-call?
4. How many events are dropped, sampled, or missing metadata?
5. How many alerts are true positives, how many are noise, and how many scenarios are missed?
6. When cutting 30% of logging cost, what types of evidence are lost?
7. What privileges does the agent hold on the node? Could it become a new attack vector?
8. When a sensor is disabled, crashes, or disconnects, who receives the notification?
9. How can testing be performed safely and reproducibly across different Kubernetes/runtime versions?
10. What GO/HOLD criteria are required before declaring production monitoring satisfactory?

## 2. Learning Outcomes

After this lesson, learners can:

- Distinguish **sensor deployment coverage**, **event coverage**, **detection coverage**, **alert-delivery coverage**, and **response coverage**.
- Build a matrix mapping threat scenario → data source → detection logic → test → owner → evidence.
- Select appropriate sources across Kubernetes audit, kubelet/CRI, Linux syscall/eBPF, container runtime, CNI/network, and cloud identity.
- Explain blind spots caused by event sampling, short-lived Pods, container ID mapping, host networking, privileged workloads, GPU/driver agents, and sandbox environments.
- Design synthetic canary tests without using exploits or real sensitive data.
- Measure true positives, false positives, false negatives, precision, recall, and control ground-truth quality.
- Track event loss, ingest latency, alert routing latency, and sensor availability against SLOs.
- Analyze CPU/memory/IO costs of node agents, network egress, ingest, indexing, retention, and alert triage.
- Design data minimization, cardinality/aggregation controls, retention tiers, and sensitive information protection.
- Tune detection rules using scoped allowlists, time-bound suppressions, and regression tests.
- Define required privileges for eBPF/sensor DaemonSets without granting broad permissions to application Pods.
- Build an audit-ready evidence pack, dashboards, checklists, runbooks, and GO/HOLD/ROLLBACK decisions.
- Understand why telemetry cannot replace prevention from image trust, PSS, RBAC, secrets, admission, and network controls.

## 3. Defining Coverage: Five Layers That Must Be Measured Separately

| Layer | Measurement Question | Example Evidence |
|---|---|---|
| **Sensor presence** | Is the agent running on all in-scope nodes/OS/runtimes? | DaemonSet desired/ready, inventory node coverage |
| **Event visibility** | Does the actual behavior generate an event reaching the collector? | Unique test ID appearing at the source and event sink |
| **Detection** | Does the logic recognize the event as a finding with proper context? | Rule ID, match evidence, ground-truth label |
| **Alert delivery** | Does the finding reach the queue/SIEM/on-call within the deadline? | Event timestamps, destination ack |
| **Response** | Does a person/system triage, investigate, and contain per the runbook? | Case ID, acknowledgement, action result |

A `Ready` node agent only indicates the **first layer**. Do not display "100% detection coverage" when only `DaemonSet ready == desired` is checked.

### 3.1. Mathematical Definition for Test-Sample Ratios

For a well-defined test suite:

\[
\text{Detection recall} = \frac{TP}{TP + FN}
\]

Where TP is the number of positive scenarios accurately detected, and FN is the number of positive scenarios not detected. Condition: scenario definitions, number of trials, wait time, and match criteria must be fixed.

### 3.2. Asset-Based Coverage

For example, `protected_nodes / in_scope_nodes` does not reflect Pods running on nodes exempt from the DaemonSet or workloads that exist for only a few seconds. Supplement this with `in_scope_workloads_with_verified_signal / in_scope_workloads_tested` and serverless/Windows specifics where applicable.

### 3.3. Behavior-Based Coverage, Not Rule Count

Having 500 rules does not mean detecting 500 attack paths. Multiple rules may inspect the same syscall, while a critical behavior may lack a data source altogether. Measure against **prioritized risk scenarios**, not rule count.

### 3.4. Do Not Mask Unknowns

A combination such as "Windows nodes + Linux eBPF-only sensor" is **NOT COVERED** or **NOT APPLICABLE** for that specific signal; it must never be counted as PASS. Unexecuted test cases are **NOT TESTED**, not true negatives.

## 4. Threat Model and Observation Scope

Before deploying a detector, select targets and scenarios aligned with container security:

| Asset | Priority Risk Behavior | Signal Sources to Verify |
|---|---|---|
| Application container | Anomalous process tree, spawned shell | Process exec, container metadata |
| Kubernetes API | `pods/exec`, `pods/attach`, ephemeral debug, Pod mutation | Kubernetes audit, RBAC/admission events |
| Runtime boundary | HostPath/privileged runtime access, CRI socket use | PodSpec/admission + process/file access |
| Secrets | Unauthorized reads of projected tokens, cloud credentials | Metadata/authorized audit, file/open signals with privacy controls |
| Container filesystem | Writing binaries to executable paths, modifying critical configs | File mutation signals/approved baseline |
| Network egress | Unusual connections to endpoints/ports | CNI/flow/DNS/connection telemetry |
| Image provenance | Running unapproved images | Admission, registry, Pod imageID/digest |
| Privileged system agents | Unexpected changes to drivers/DaemonSets | Kubernetes audit, GitOps drift, node/process |
| Node integrity | Agent disabled, kernel module altered, anomalous host process | Node security/health + out-of-band audit |
| Incident response | Evidence lost after Pod deletion | Durable event pipeline, timestamps/retention |

### 4.1. Defense-in-Depth Flow

Runtime detection must **complement** preventive controls: image signing/SBOM/scanning, non-root/seccomp/capabilities, Pod Security Admission, RBAC, NetworkPolicy, secrets/workload identity, node hardening, and registry authorization. Never justify granting privileged access to an application because "runtime monitoring is already in place."

### 4.2. Which Scenarios Require Early Detection?

Prioritize by likelihood, impacted data/privileges, detection difficulty, and actionability. `kubectl exec` into a Pod holding production secrets may warrant high-priority review; the same action in a playground namespace might be expected. Context determines severity, not just the syscall name.

### 4.3. Do Not Use Destructive Scenarios for Labs

Do not test kernel escapes, cryptomining, lateral movement, reverse shells to the Internet, reading real secrets, attacking services, filling disks, or inducing pressure on production nodes. Use **synthetic, harmless events** matching the characteristics the rule is designed to observe.

## 5. Data Architecture: From Behavior to Response

```mermaid
flowchart LR
    Workload["Pod/Host activity"]
    API["Kubernetes API audit"]
    Sensor["Node eBPF/syscall sensor"]
    Network["CNI/flow/DNS"]
    Enrich["Identity enrichment: Pod UID, image digest, node"]
    Bus["Buffer/forwarder"]
    Detect["Rules/correlation"]
    Sink["SIEM/alert queue"]
    OnCall["On-call triage/runbook"]
    Workload --> Sensor --> Enrich
    Workload --> Network --> Enrich
    API --> Enrich
    Enrich --> Bus --> Detect --> Sink --> OnCall
    Enrich --> Storage["Evidence storage + retention"]
```

### 5.1. Sources, Forwarders, and Processing Are All Potential Loss Points

An event can be dropped in the kernel ring buffer, agent queue, exporter, network, message broker, SIEM ingest, parser, or rule evaluation. A "healthy" event sink does not prove zero event loss across the entire path.

### 5.2. Enrichment Can Arrive Late

A container may terminate before the metadata cache receives its Pod UID/namespace/image digest; the event then carries only a process/container ID, complicating correlation. Design graceful handling for unknown identities rather than automatically dropping every event missing a namespace.

### 5.3. Event Time Differs from Ingest Time

- **Event time:** when the behavior occurred on the node.
- **Receive/ingest time:** when the collector or SIEM received it.
- **Alert time:** when the rule generated a finding.
- **Acknowledgement time:** when on-call received/acknowledged it.

Synchronize clocks, account for clock skew, and measure end-to-end latency using reliable timestamps. An event arriving 15 minutes late still has forensic value, but it fails a near-real-time SLO.

### 5.4. Do Not Store Raw Data Indefinitely

Events may contain sensitive command arguments, environment variables, process paths, Pod labels, DNS names, or file names. Apply **minimal collection, redaction, encryption, RBAC, tiered retention, and policy-driven deletion**.

## 6. Which Signal Source Sees What?

| Source | Strengths | Blind Spots / Caveats |
|---|---|---|
| Kubernetes API audit | Who called which API/subresource, response, user/SA | Does not see internal container syscalls that bypass the API |
| Linux syscall/eBPF sensor | Process exec, file/network/system calls within supported scope | Depends on kernel, privileges, hook/program coverage, event loss |
| Container runtime/CRI events | Lifecycle, image/container IDs, and status | Does not replace process-level telemetry |
| Kubelet logs/events | Pod lifecycle, sandbox, health/registration | Not a complete source for all user-space actions |
| CNI/network flow | Connections, IP/port/identity depending on plugin capabilities | Encryption, DNS over HTTPS, NAT, hostNetwork, sampling reduce context |
| DNS telemetry | Domain resolutions | Does not prove a process transferred data; cache/DoH can bypass |
| Application logs/traces | Business context, auth failures | App compromise can alter/hide logs; lacks host events |
| Admission/GitOps/registry | Image trust, privileged PodSpecs, source changes | Does not see spontaneous runtime shells |
| Cloud IAM/Object audit | Who accessed models, buckets/secrets/cloud APIs | Does not prove process/Pod origin if identity is shared |
| GPU/node device telemetry | Health/utilization/driver errors | Does not prove data exfiltration/VRAM isolation |

### 6.1. `kubectl exec` Example

- API audit can see the request to `pods/exec`, the actor, and namespace/Pod depending on the audit policy.
- The node process sensor can observe the shell process spawned inside the container, if the command actually spawns a shell and the sensor is supported.
- App logs may not record that a shell was started.
- Do not infer from **a single** source that you fully know who did what and what data was read.

### 6.2. A Process Event Is Not Always an Attack

A shell can come from startup scripts, liveness probes (exec probes), sidecars, automation, or legitimate incident response. Rules need context: container image, namespace, user identity, executable path, parent process, verified Pod annotations/labels, and ticket/change windows.

## 7. Defining Ground Truth to Avoid "Measuring Yourself by Your Own Alerts"

A detection test needs a specification independent of the detector.

### 7.1. Minimal Test Record

```yaml
# TEST FIXTURE DATA — not a Kubernetes resource.
test_id: rt-exec-001
environment: detection-lab
scenario: harmless_shell_exec_in_test_container
target:
  namespace: detection-lab
  pod_label: "security-test=runtime-canary"
action:
  type: kubectl_exec_shell
  expected_exit: 0
expected_telemetry:
  - api_audit_pods_exec
  - runtime_process_exec
expected_detection:
  rule_family: unexpected_container_shell
  severity: low_in_lab
deadline_seconds: 90
negative_controls:
  - read_only_pod_get
  - pod_log_read_without_exec
owner: security-detection-team
```

### 7.2. Do Not Force All Sensors to Have the Same Expected Signals

If cluster audit is disabled or policy intentionally omits request bodies, expected fields must reflect reality. If the process sensor only runs on Linux, Windows tests must be categorized separately. **Expected coverage** is an architectural commitment, not a wish list.

### 7.3. Reliable Correlation IDs

Use `test_id` in lab records, labels/annotations, and coordinated timestamps. Do not place correlation IDs in sensitive command arguments for production or force detectors to read raw secrets. If a runtime event lacks `test_id`, correlate using Pod UID, timestamp, executable, and audit source, while clearly documenting confidence limits.

### 7.4. Negative Controls Are Required

Run `kubectl get pod` or an expected/baseline process to prove the rule does not alert indiscriminately on all activity. Testing only positives allows achieving high recall simply by alerting on every syscall—operationally useless.

## 8. Coverage Matrix by Scenario and Evidence Layer

| Safe-to-Test Scenario | API Audit | Process/File/Network | Rule | Final Action |
|---|---|---|---|---|
| Authorized `kubectl exec` shell in lab | `pods/exec` if audit collected | Process spawn if sensor supported | Unexpected shell context | Finding reaches sink |
| Read Pod metadata `kubectl get` | Read request depending on audit policy | No process necessarily inside Pod | Negative control | No shell alert emitted |
| Synthetic write `/tmp/rt-canary.txt` | No if internal process only | File write/exec depending on sensor | Test-only file rule | Event records accurate Pod UID |
| Create `privileged: true` Pod YAML via server dry-run | Admission/audit per config | No runtime process | Admission violation | Denial evidence; do not force runtime alert |
| Test Pod initiates egress to approved internal endpoint | Not an API action | Connection/DNS per CNI | Lab-scoped egress rule | Alert/flow if configured |
| Image digest not on allowlist in admission test | Admission decision | Container does not run | Supply-chain gate | Deny; do not count as runtime detection |
| Simulated DevicePlugin/DaemonSet manifest change | CI/static diff | No real host runtime event | Protected-change policy | Preventive review finding |
| Simulated node sensor stopped in canary lab | Telemetry heartbeat | Missing activity | Health rule | Sensor-gap alert |

### 8.1. The Table Must Distinguish `PRESENT`, `EXPECTED`, and `VERIFIED`

A row must not be marked "Covered" if only a rule specification exists without running an end-to-end canary. Record test version, node/OS/runtime, policy ID, timestamps, route, and reviewer.

### 8.2. Do Not Use "Expected" for Audit Reporting

`Expected: yes` is design; `Verified: yes` requires evidence from a test run with timestamps, source metadata, and rule outcomes. Previous results can become invalid after an agent, kernel, or runtime update.

## 9. MITRE ATT&CK and Coverage Mapping: A Map, Not a Certification

MITRE ATT&CK for Containers/Enterprise techniques can be used to name behaviors: execution, persistence, privilege escalation, defense evasion, credential access, discovery, lateral movement, and exfiltration. However, tagging a rule with a technique does not mean that technique is detected across the cluster.

### 9.1. Specify Exactly What Was Tested

- Technique/sub-technique ID where available.
- Specific behavior variant and preconditions.
- Required sensor/data source.
- Reproducible rule logic/test ID.
- Verified platform/version.
- Positives, negatives, attribution limits, and response.
- Residual risks (e.g., missing network flow events, encrypted application-layer traffic).

### 9.2. Do Not Equate One Technique with One Test

For example, the `Execution` tactic has multiple paths: `kubectl exec`, init scripts, cron, runtime shells, and code injection. A passing `kubectl exec` test does not prove all execution techniques are observed.

### 9.3. Prioritization

Prioritize behaviors near critical assets (sensitive secrets, production control plane, privileged DaemonSets, unauthorized egress); do not run full ATT&CK emulations in production. Only use safe, approved tests mapped to existing runbooks.

## 10. Runtime Sensors: Understanding Linux eBPF, Syscall, and Kernel Scope

Falco, Tetragon, Tracee, and other tools may rely on eBPF, kernel modules, audit, or runtime integrations depending on version. A product name does not guarantee event coverage; inspect the **actual enabled observation mechanism**.

### 10.1. Typical Event Classes

- Process start/exec/exit, PID/PPID/container identity.
- File open/write/rename/unlink per supported filters/hooks.
- Socket/connect/bind/DNS/flow per sensor/network integration.
- Linux privilege changes, capabilities, and selected sensitive syscalls.
- Container lifecycle/kubelet identities and namespace mapping.
- Kernel-level health/lost events and sensor errors.

### 10.2. Not Every Behavior Can Be Captured

eBPF hook coverage depends on kernel version, permissions, BTF/features, event filters, load behavior, and verifier/security restrictions. A syscall event may arrive without business context; encrypted traffic can hide payloads. User-space applications can take varied execution paths, causing path/name-based rules to miss activity.

### 10.3. Different Runtimes, Different Visibility

- Standard Linux worker nodes: can use host-level eBPF sensors if granted permissions.
- Windows containers: cannot apply Linux eBPF drivers; require Windows-specific telemetry.
- Sandbox runtimes such as gVisor/Kata: host-side process/kernel visibility may differ due to VM/user-space kernel boundaries.
- Managed serverless Kubernetes/virtual nodes: may not allow host-privileged DaemonSets; must rely on audit, platform-native logs, or workload-level sensors.
- Privileged `hostNetwork` workloads: metadata and network identity may differ from ordinary Pods.

### 10.4. Sensor Health Is More Than `Running`

Check agent version, uptime, attach errors, driver load state, event loss, queue utilization, live event samples, rule set version, config checksum, and liveness/forwarder status. If a sensor crashes/restarts due to OOM, Pod status recovers, but a window of data may already be lost.

### 10.5. Sensors Also Expand the Attack Surface

Host-level eBPF agents may require capabilities, host mounts, or namespace visibility. Enforce a platform-owned namespace, signed images, least privilege per implementation, RBAC, appropriate seccomp/AppArmor/SELinux profiles, and canary rollouts. Never grant agent privileges to tenant applications just to enable telemetry.

## 11. Kubernetes Audit: Confirming API Activity Instead of Guessing from Syscalls

Kubernetes API audit logs request/response metadata according to the configured audit policy, backend, and stage. It is a critical source for determining **who requested** `pods/exec`, `pods/attach`, `pods/portforward`, Pod template modifications, adding ephemeral containers, altering RoleBindings, or patching namespace policies.

### 11.1. What Audit Events Help Correlate

- API verb and resource/subresource, such as `create` on `pods/exec` per API semantics/version.
- User, groups, and impersonation information if recorded and permitted.
- Namespace, Pod/object name, request URI, and response status.
- Source IP/user agent and timestamp (subject to proxy/NAT/forwarding limits).
- Audit ID/stage to deduplicate multiple records for a single request.

### 11.2. Audit Level Impacts Both Content and Cost

- `None`: does not log matching requests.
- `Metadata`: metadata without full request/response bodies.
- `Request` or `RequestResponse`: may log request/response bodies per API stage/semantics, increasing cost and sensitive data risk.

Do not enable full request/response logging across all resources simply to boost coverage: Kubernetes Secrets, token-bearing resources, or user data may be over-collected. Start with a minimal, separately governed audit policy.

### 11.3. API Audit Differs from Terminal Session Recording

Audit shows the action invoking exec/attach; it **does not automatically record every command typed in a terminal session**. Session recording requires a separate mechanism with privacy/authorization review. A runtime process sensor may capture some exec/process creation, but still cannot reconstruct all interactive shell contents.

### 11.4. Verification

In an approved lab, create a low-privilege Pod and run a harmless `kubectl exec`. Verify that the audit backend receives the matching request and accurately identifies the actor. If API audit is unavailable (e.g., managed control plane), document the coverage gap and use platform-supported sources rather than claiming API attribution.

### 11.5. Do Not Use Kubernetes Events as an Audit Log

Kubernetes Events are for operational status and can be aggregated, rate-limited, or expired; they are not a complete immutable store of all API requests. Forensics requires an audit backend with appropriate retention and integrity.

## 12. Verifying `exec`, `attach`, Debug, and Administrative Access

These actions may serve legitimate operations but represent high-risk access paths when Pods hold credentials or sensitive data.

### 12.1. Verification Matrix

| Action | Signal Source | Limitations |
|---|---|---|
| `kubectl exec -- sh -c ...` | API audit + process exec sensor | Interactive shell built-ins do not spawn a new process per command |
| `kubectl attach` | API audit attach; process sensor does not necessarily see a new process | Do not mistake the absence of a shell event for an audit failure |
| `kubectl debug` adding an ephemeral container | API audit `pods/ephemeralcontainers` + container lifecycle/process | Metadata/permissions vary by Kubernetes version |
| `kubectl port-forward` | API audit `pods/portforward` + connection telemetry | Session payload contents are not fully recorded by API audit |
| `kubectl cp` | May rely on exec/tar depending on implementation | Do not assume a distinct "copy" event always exists |
| Kubelet/CRI socket access via host | Host process/file/socket telemetry | Can bypass API audit if not routed through the API server |

### 12.2. RBAC Permissions Are the Preventive Layer

`pods/exec`, `pods/attach`, `pods/portforward`, and `pods/ephemeralcontainers` have distinct subresource permissions by API verb. Protect them with RBAC, JIT/break-glass workflows, and auditing; runtime detection does not replace access controls.

### 12.3. Canaries Should Not Be Reverse Shells

A harmless `sh -c 'printf test'` suffices to verify that shell processes are observed, if the sensor/rule targets that behavior. There is no need to install netcat, connect to an attacker server, print env/Secrets, or open a listening socket on the host.

### 12.4. Context Reduces Noise

Kubernetes probes, release automation, approved debug sessions, and SRE runbooks may execute `exec` frequently. Add context fields such as namespace, Pod UID, actor, CI identity, time window, and approval. Never allowlist `/bin/sh` cluster-wide just because one legitimate Helm hook uses a shell.

## 13. File Activity, Linux Privilege, and Runtime Socket Signals

### 13.1. Potentially Useful Events

- Creating an anomalous executable in a writable volume, followed by spawning a process.
- Accessing sensitive resources inside a container such as mounted ServiceAccount tokens, if the sensor has permission and privacy policy allows.
- Accessing Docker/containerd/CRI sockets from an unapproved process.
- Running commands that alter capabilities, namespaces, kernel modules, or the host filesystem per supported sources.
- A process inside an app Pod executing administrative tools absent from the approved manifest.

### 13.2. Do Not Automatically Capture All File Reads

Full file-open telemetry on dense nodes can be massive and log paths containing customer names, model artifacts, or secrets. Enforce prefix scoping, verified event-class sampling, and pre-ingest redaction. For token/Secret access, prioritize metadata and policy-violation events rather than storing file contents.

### 13.3. Safe File-Write Testing

Use an `emptyDir` inside a lab Pod, create `/tmp/rt-canary.txt` with a non-sensitive marker, and delete it within the same Pod. Know **whether a file-write rule is enabled**; do not expect every runtime sensor to alert on a legitimate `/tmp` file.

### 13.4. Avoid Simulating Privilege Escalation

To test policies for privileged host mounts or capabilities, use **server-side dry-run and policy-as-code negative tests** with violating manifests, rather than creating actual containers with node privileges. Detectability of real behaviors and preventive admission coverage are two separate outcomes that must remain distinct.

## 14. Network, DNS, and Egress Detection: What Is Observable?

### 14.1. Telemetry Layers

- Connection/socket events from process/node sensors.
- CNI/eBPF flow logs linking source/destination/service identity.
- DNS queries/answers at the resolver or plugin; may miss DoH/DoT.
- L7/application logs if instrumented and authorized.
- Cloud flow logs/VPC egress at the network boundary.

### 14.2. Do Not Treat DNS Queries as Exfiltration

DNS resolution can be legitimate behavior. A successful connection may still transfer no sensitive data. Conversely, encrypted traffic can hide payloads from network monitors. Correlate with workload identity, destination allowlists, data access, and traffic volume/behavior.

### 14.3. Safe Canary

Only initiate network requests to an **organization-operated and authorized lab endpoint**, never to arbitrary Internet addresses or attacker endpoints. If the lab lacks such an endpoint, use offline-generated fixture logs/flow samples instead of live connections.

### 14.4. NetworkPolicy and Runtime Alerts

NetworkPolicy/egress allowlists are preventive; telemetry detects attempts and gaps. A denied connection may not appear as an established connection, yet it may still generate a deny event in the CNI if plugin/logging is enabled. Clearly specify whether a rule targets **attempts** or **successful flows**.

### 14.5. HostNetwork and NAT Cause Attribution Errors

HostNetwork Pods or node agents may share the node IP; NAT/proxies, sidecars, and service meshes alter source/destination addresses. Never infer PID/container identity from IP alone. Use Pod UID, cgroup/network namespace metadata, flow identity, or mTLS identity per platform capabilities.

## 15. Short-Lived Pods and Ephemeral Workloads: Timing Blind Spots

A Job can start and finish within seconds; slow node agent startup, enrichment cache delay, or forwarder backlogs can cause events to arrive after Pod metadata has been deleted.

### 15.1. A Common Failure Mode

1. A CronJob creates a Pod with a new image.
2. A process inside the Pod execs twice and exits.
3. The Pod is deleted by the TTL controller.
4. Events are flushed from the node sensor 20 seconds later.
5. The collector looks up the Pod name, but the object no longer exists.
6. A rule filters out `"namespace=unknown"`, causing the test to be missed.

### 15.2. Mitigations

- Enrich as early at the source as possible: container ID, cgroup, Pod UID, namespace, node identity.
- Size metadata cache/TTL for workload churn without unbounded growth.
- Maintain durable buffers/queues and backlog metrics.
- Test short-lived canary Jobs with dedicated test IDs in a sandbox.
- Never drop events solely because enrichment failed; route them with a quality label.
- Deduplicate by event ID/Pod UID, not just Pod name (which can be reused).

### 15.3. Do Not Confuse Pod Labels with Immutable Identity

Pod names and labels can change or be reused. During investigations, use Pod UID and container ID, workload `ownerRef`/replica revision, and image digest to distinguish instances.

## 16. Measuring Lost Events: Define the Denominator Before Calculating Ratios

**Event loss** occurs across multiple layers: kernel capture drops; deliberate filtering/sampling; agent queue overflows; forwarder/network delivery failures; broker backlogs; parser/schema errors; rule evaluation timeouts; and alert delivery loss. Distinguish **filtered** (intentionally excluded) from **dropped** (unintentionally lost).

### 16.1. Pipeline Counter Model

```text
sensor_captured_total     = events accepted by capture pipeline
sensor_dropped_total      = events lost due to capture/queue limits
sensor_filtered_total     = intentionally excluded by rule/config
forwarder_sent_total      = events transmitted to downstream
sink_ingested_total       = events accepted into sink
parser_rejected_total     = invalid/unparseable events
```

**The names above are illustrative only**, not default Falco/Tetragon metrics. Use actual agent metric names and counter semantics after checking documentation/configuration. For a single stage with reliable counters, calculate:

\[
\text{Capture drop ratio} = \frac{\text{Dropped}}{\text{Captured} + \text{Dropped}}
\]

In a lab window where capture accepted 9,800 events and dropped 200, the loss ratio is `200/10000 = 2%`. Never directly sum drop ratios across stages because retries, duplicates, sampling, and counter resets alter the denominator.

### 16.2. Absence of a Dropped Counter ≠ Zero Event Loss

If no metric exists, the status must be **UNKNOWN**; use synthetic canaries with controlled counts/IDs to compare emitted events, sensor receipts, sink storage, and delivered alerts. Some drops occur prior to instrumentation and may go unmeasured.

### 16.3. Protect Systems During Load Testing

Never generate process storms, network floods, or disk exhaustion in production to test a sensor. Use staging with rate-limited events, node resource caps, stop conditions, and formal approval. Document target load relative to real peak workloads.

## 17. Latency: From Behavior to Actionable Alert

```text
t0 event occurs at node
t1 sensor captures/enriches
t2 collector/queue ingests
t3 rule engine produces finding
t4 SIEM/on-call destination receives
t5 analyst acknowledges
t6 response action is verified
```

### 17.1. Latency Components

- `t1−t0` capture/enrichment.
- `t2−t1` buffering/transport.
- `t3−t2` detection/correlation.
- `t4−t3` alert routing.
- `t5−t4` on-call acknowledgement.
- `t6−t0` end-to-end incident response, where applicable.

Record timestamps in UTC and verify NTP/clock skew; durations measured across two machines can turn negative if clocks drift. Evaluate p50/p95/p99 during peak traffic, not just averages.

### 17.2. Illustrative SLO Example

Depending on the threat model, a team might set `p95 t4−t0 ≤ 60 seconds` for synthetic critical alerts with a separate acknowledgement target. This is an internal target, not a universal standard valid for every organization; it requires an owner, test cadence, violation alerts, and an error budget.

### 17.3. Do Not Equate Detection with Triage

An alert reaching the SIEM in 5 seconds without an on-call responder or working route still fails response objectives. Track delivery success, page acknowledgement, case creation, and containment proof separately.

## 18. Precision, Recall, False Positives, and False Negatives

With independently designed ground truth:

| | Target Behavior Present | Target Behavior Absent |
|---|---|---|
| Detector alerts | **TP**: true positive | **FP**: false positive |
| Detector silent | **FN**: false negative | **TN**: true negative |

\[
\text{Precision} = \frac{TP}{TP+FP}, \quad \text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False-positive rate} = \frac{FP}{FP+TN}
\]

### 18.1. Labeled Example

Across 200 pre-labeled lab runs: 20 runs should alert, 180 runs should not. The detector produces 16 TP, 4 FN, 12 FP, and 168 TN.

- Precision = `16/(16+12) = 57.1%`.
- Recall = `16/(16+4) = 80%`.
- False positive rate = `12/(12+168) = 6.7%`.

These metrics apply **to the specific test set** and cannot be extrapolated automatically to all of production or every technique.

### 18.2. Ground Truth Must Be Independent

Define test actions, expected labels, and deadlines prior to execution. Labeling only alerts already emitted by rules hides false negatives. Combine controlled canaries, negative samples, and privacy-compliant independent data.

### 18.3. Production Recall Is Hard to Measure Directly

Undetected behaviors normally lack labels. Use canaries, approved purple-team exercises, incident postmortems, and independent forensic sources to estimate recall; document sampling bias and unknowns.

### 18.4. Severity-Based Trade-Offs

Critical rules require high recall while keeping noise bounded. Low-precision rules should never trigger destructive automated containment in production. Use tiered severity, additional correlation, and human review.

## 19. Quality Testing: Positive, Negative, Load, and Recovery

### 19.1. Positive

Trigger a harmless shell inside a lab Pod and verify events/alerts from expected sources. Record Pod UID, node, image digest, rule version, timestamp, and test outcome.

### 19.2. Negative

Run `kubectl get pod` or a baseline behavior that does not spawn a shell, verifying the shell rule does not false-alert. For file rules, use markers in `emptyDir` rather than system files.

### 19.3. Cross-Platform

Test across kernels/distros, containerd/CRI-O, CNI, Pod lifetimes, Linux/Windows, sandbox runtimes, GPU nodes, x86_64/arm64, and managed/serverless environments. Never claim 100% coverage if a node type does not support the sensor.

### 19.4. Controlled Load

Use a rate-limited synthetic generator in staging; measure drops/queues/CPU/memory and enforce stop conditions. Do not congest the production SIEM for testing.

### 19.5. Recovery

Simulate forwarder disconnection or a slow sink **only in an isolated lab**, measuring backlog/retries/loss and health alerts. Never shut down all production node agents.

## 20. Tuning Detection Rules: Reducing Noise Without Creating Blind Spots

### 20.1. Filter by Context, Not Global Disabling

When a shell-in-container rule generates false positives from build tools, init scripts, and authorized debugging:

- Exclude **exact image digests** and reviewed identities, not just mutable tags.
- Restrict by namespace + ServiceAccount + verified controller UID/owner.
- Inspect parent process, path, Pod `securityContext`, and expected baseline.
- Use time-bound JIT/change windows for legitimate debugging.
- Keep high severity for shells inside Pods holding production secrets.
- Re-run positive and negative tests after every change.

### 20.2. Wildcard Allowlists Cause Coverage Loss

`namespace=*` or `image.repository=trusted-repo` can miss malicious images pushed to that repository. Use verified identities/digests, owner reviews, and expirations.

### 20.3. Suppression Differs from Detection

Suppressing a page while retaining the event/finding reduces noise while preserving forensics. Dropping the event at the sensor eliminates traceability. Every suppression requires an owner, rationale, expiration date, and negative regression tests.

### 20.4. Do Not Hide Defects by Downgrading Severity

Lowering critical → info reduces on-call volume without reducing risk. Assess coverage, context, and response impact before making changes.

### 20.5. Rule-as-Code

Store rule ID, version, change ticket, test fixtures, owner, and rollback plan in a protected repository. Validate positives/negatives with synthetic fixtures and deploy via canary before fleet-wide rollout.

## 21. What Makes Up the Total Cost of Ownership of Runtime Monitoring?

Runtime monitoring consumes more than software or SIEM licensing fees. Account for **node overhead**, **pipeline throughput**, **storage/query**, **on-call workload**, and **residual risk cost**.

| Cost Category | Suggested Unit | Evidence Source |
|---|---|---|
| Agent/kernel program CPU | CPU-seconds, mCPU/node | Cgroup/container metrics, node pressure |
| Agent RAM + caches | MiB/node, working set | Container memory/OOMs/restarts |
| Disk/IO | IOPS, bytes written, local buffer | Node/volume metrics |
| Network egress | GB/day, cross-zone GB | Telemetry forwarder/network billing |
| Event processing | Events/s, parsing/enrich CPU | Pipeline and broker telemetry |
| SIEM ingest | GB indexed/day, licensed events | Provider bill/ingest metrics |
| Retention | GiB × days, hot/warm/cold | Storage policies and invoice |
| Query/analytics | Query CPU/scan GB | SIEM/warehouse billing |
| Rule engineering | Engineer hours/month | Change records and work logs |
| Analyst triage | Alerts × handling time | Ticket system/case metrics |
| Incident response | Evidence retrieval and containment | Exercise/incident review |
| Data protection | Redaction, encryption, audit review | Compliance/operations |

### 21.1. Budgeting Formula

A monthly estimation model:

\[
C_{\text{total}} = C_{\text{agent}} + C_{\text{transport}} + C_{\text{ingest}} + C_{\text{storage}} + C_{\text{query}} + C_{\text{triage}} + C_{\text{engineering}} + C_{\text{governance}}
\]

This is a cost checklist, not a price list; all unit prices must come from actual cloud/provider rates, capacity, and contracts. Avoid double-counting node agent CPU in node compute bills if already included in the cluster budget.

### 21.2. Do Not Optimize Only One Component

Cutting raw logs from 4GB/day to 1GB may lower the bill but force analysts to spend longer investigating or lose critical evidence. Conversely, ingesting all syscalls unfiltered can blow budgets and create noise. Decisions require evaluating **marginal detection value per marginal cost**.

### 21.3. Sensor Security Also Has a Cost

Agents requiring privileged host access, upgrades, and audits increase operational risk and maintenance. Never accept lower costs by deploying unsigned agents or using a shared `cluster-admin` account.

## 22. Example CPU, RAM, and Ingest Capacity Budgeting

> **All numbers below are illustrative assumptions for calculation**, not measurements or guarantees for Falco/Tetragon/Tracee, any cloud, or any specific cluster.

### 22.1. Node-Level Overhead

80 nodes, each node agent averaging 75mCPU and 150MiB resident memory.

- Total CPU `80 × 0.075 = 6 vCPU` equivalents under steady utilization.
- Total memory `80 × 150MiB = 12,000MiB ≈ 11.7GiB`.
- If peak-hour agent p95 CPU is 230mCPU/node, capacity planning must account for peak `80 × 0.230 = 18.4 vCPU`, not just the average.

CPU/RAM usage does not automatically equate to "paying extra for exactly this many vCPUs" when headroom exists; however, opportunity cost and scheduler/node allocatable impact remain real.

### 22.2. Raw Telemetry

Assume 2 million events/day, averaging 1.1KiB each after JSON serialization:

\[
2{,}000{,}000 \times 1.1\,\text{KiB} \approx 2.10\,\text{GiB/day}
\]

If indexing/replication/compression configuration yields an effective storage multiplier of 2.3x (purely an assumption), daily capacity is roughly `4.82GiB/day`. Retaining 30 days in that tier requires roughly `145GiB` before snapshots, metadata, headroom, and policy overhead.

### 22.3. A 10x Change in Event Rate

A burst from 2 million to 20 million events/day increases bandwidth, parser CPU, queue depth, and volume-based ingest charges. Index size may grow nonlinearly if many new dimensions/fields appear.

### 22.4. Measuring Unit Costs

Track `bytes_per_event`, `events_per_pod_hour`, `agent_mCPU_per_1000_events_s`, `storage_GiB_per_retained_day`, and `analyst_minutes_per_actionable_alert`. Define sample windows and normalized denominators so a 5-node cluster is not compared out of context against a 500-node cluster.

## 23. Cardinality and Schema: Hidden Impacts Missed by Counting GB Alone

Prometheus-style metrics systems rely on time series keyed by label sets. Adding `pod_uid`, `container_id`, `pid`, `command_line`, and `destination_ip` to every metric causes cardinality to explode rapidly.

### 23.1. Labels That Cause Cardinality Explosions

- Process ID/PPID, container ID, Pod UID (short-lived, constantly churning).
- Command arguments, file paths with random suffixes.
- Destination IP:port, URL paths, HTTP request IDs.
- Git commits/image digests exported as metric labels on every event.
- Node/Pod labels with user-controlled values.
- Dynamic error messages turned into labels.

### 23.2. Distinguishing Metrics from Event Logs

**Metrics:** use low-cardinality dimensions such as `cluster`, `sensor_version`, `event_class`, `severity`, `region`, and `stage`.  
**Structured events:** retain Pod UID, container ID, image digest, and process path in protected event-store fields for investigations. Never turn every event field into a Prometheus label.

### 23.3. Why One New Label Is Expensive

Suppose 40 node agents emit `runtime_rule_matches_total` across 10 rule families and 3 severities: at most a few thousand series over fixed dimensions. Adding 1,000 rotating Pod UIDs multiplies series counts by orders of magnitude and drives up memory and query costs. Exact numbers depend on actual label combinations.

### 23.4. Controls

- Never attach raw commands or Pod UIDs as labels on general counters.
- Use the event store for high-cardinality forensic fields.
- Aggregate by cluster, namespace tier, event category, and rule ID.
- Limit unmanaged user-defined labels.
- Enforce cardinality budgets and pre-release schema reviews.
- Alert on active series, scrape payload size, and query duration.
- Track schema versions and ensure backward compatibility in parsers.

## 24. Retention: How Long and What Data to Keep?

### 24.1. Purpose-Driven Retention Tiers

| Tier | Data Type | Objective | Policy Example |
|---|---|---|---|
| Hot | Alerts, high-severity findings, recent correlated events | Rapid triage | Days to weeks |
| Warm | Selected structured runtime/audit events | Recent investigations | Weeks to months |
| Cold/archive | Aggregated forensics, protected incident evidence | Long-term legal/policy investigations | Per approved retention policy |
| Aggregate metrics | Health/coverage/cost trends | Capacity and compliance trends | Longer than raw events if low-sensitivity |

Timeframes are illustrative only, not mandatory durations. Base actual retention on legal/data classification, incident response needs, regional data residency, and storage cost.

### 24.2. Data Minimization Before Retention

If raw events contain arguments with API tokens, keeping them for even a few days poses risk. Filter/redact at the source where appropriate and avoid collecting unnecessary secrets or data payloads. Encryption at rest/in transit and SIEM RBAC must be verified independently.

### 24.3. Incident Holds Do Not Make Data Permanent

During an incident, preserve scoped evidence with chain-of-custody, access logs, and a hold expiration. Do not dump entire cluster logs into public tickets or retain memory dumps indefinitely.

### 24.4. Budgeting When Changing Retention

If reducing retention from 90 to 30 days, answer: what investigations normally require days 31–90? Replace raw storage with aggregated/selected high-risk events or archived audit evidence rather than deleting all events regardless of severity.

### 24.5. Deletion Requests

Telemetry data may contain personnel/user identifiers; implement deletion/retention workflows per regulations and organizational policy, distinguishing valid security evidence holds from over-retention.

## 25. Bandwidth, Backpressure, and Retry Mechanisms

### 25.1. Pipelines Have Multiple Bottlenecks

- Capture ring buffer.
- User-space agent queue.
- Fluent Bit/Fluentd/Vector/OTel Collector or forwarder (if used).
- Broker partition/topic throughput.
- Network and cross-zone egress.
- SIEM/warehouse ingestion quotas.
- Rule engine throughput, index/query concurrency.

### 25.2. What Does Backpressure Cause?

When consumers lag behind producers, queues grow. Once full, systems may drop, sample, block, or spill to disk depending on implementation. Blocking in a host-level sensor can impact applications; dropping loses visibility. Understand vendor semantics rather than assuming every agent fails closed or fails open identically.

### 25.3. Duplicates and At-Least-Once Delivery

Retries can produce duplicate events. Use stable event IDs if supported by the sensor, deduplicate by node/source/sequence/time, and preserve an audit trail. Never claim "100% ingested" simply because retries made received counts exceed source counts.

### 25.4. Monitor Queues

- Queue depth and oldest-event age.
- Enqueue/dequeue rate.
- Drops/retries/timeouts.
- Disk spool utilization.
- Pipeline backpressure signals.
- Out-of-order events and parser rejects.
- Ingest quota/throttle responses.
- Alert delivery acknowledgements.

### 25.5. How to Test Safely

In an **isolated lab**, simulate a slow sink using low/rate-limited synthetic events to check queues, retries, and drops. Never intentionally disrupt a production SIEM or saturate cluster networks just to observe metrics.

## 26. Sensor Resource Overhead Can Impact Applications

An eBPF sensor typically aims to minimize user-space tracing overhead, yet still consumes kernel programs/maps, event-processing CPU, memory/cache, network, and storage. Overhead depends on process/file/network event rates, kernel implementation, and rule filters.

### 26.1. Metrics to Collect Before and After Rollout

- Pod/node CPU p50/p95/p99 and agent CPU seconds.
- Agent RSS/working set, OOM kills, restarts.
- Node allocatable/headroom and `MemoryPressure`/`DiskPressure`.
- Application request latency, throughput, and error rate.
- Image pull, Pod startup, job duration, and batch performance.
- Sensor event loss, queue lag, and buffer size.
- I/O rates, disk spool writes, network bytes.
- GPU/accelerator node metrics if the sensor interacts with host drivers.

### 26.2. Controlled A/B Measurement

Select canary node pools running similar workloads on identical kernel/instance types and traffic; compare before-and-after baselines across matching time windows. Avoid inferring sensor overhead from two dissimilar node types or uneven loads. Document confounders such as patches, workload releases, and autoscalers.

### 26.3. Example Guardrails

A team might enforce a rollout HOLD if p95 app latency rises more than 5% in canary, agent steady CPU exceeds a 150mCPU/node budget, or unexpected drop ratios climb significantly above baseline. These are **team-chosen illustrative thresholds**, not universal limits for all sensors.

### 26.4. Do Not Strip Security When Overhead Exceeds Budget

Before disabling critical event classes: optimize field enrichment, rule scoping, high-volume benign signals, queue capacity, exporter aggregation, indexing, and sampling **with verified recall**. If limits are still exceeded, document residual risk and plan capacity upgrades or architectural changes rather than silently turning off monitoring.

## 27. Analyst Workload and the Cost of Alert Noise

### 27.1. Rough Formula for Triage Effort

\[
\text{Analyst hours} = \frac{\text{Alerts to review} \times \text{Average handling minutes}}{60}
\]

For example, 450 alerts/day × 6 minutes/alert ≈ 45 analyst-hours/day, excluding escalations, coordination, and full incidents. If only 2% are actionable, this indicates a rule-quality or routing problem even if ingest costs are low.

### 27.2. Triage Metrics

- Alerts per 1,000 Pod-hours.
- Distinct findings vs. duplicated events.
- Actionable percentage by rule and environment.
- Median/p95 triage time.
- Case reopen/regression rate.
- On-call interruptions/hour and after-hours pages.
- % of alerts missing Pod UID/owner/runbook.
- % of high-severity alerts acknowledged/handled within SLO.

### 27.3. Do Not Optimize Solely for "Fewer Alerts"

Disabling an important detection reduces alert volume while increasing missed-attack risk. Use controlled canary recall as a guardrail alongside analyst burden.

### 27.4. Route Alerts to the Right Audience

Route high-confidence critical findings to SOC/SRE and incident workflows; known-benign lab canaries to validation channels; noisy low-severity items to an owned digest/review queue. Never send all alerts to PagerDuty-style on-call paging if they are not actionable.

### 27.5. People Must Be Tested Too

Fire synthetic alerts and verify routing, escalation, ticket enrichment, runbook links, and acknowledgement—not just rule engine matches. Use tabletop exercises rather than waking teams with real pages at night.

## 28. Comparing Collection Choices Along the Cost–Coverage Curve

No single "capture every syscall" configuration fits every environment.

| Configuration | Visibility | Cost / Risk | When Appropriate |
|---|---|---|---|
| Node heartbeat + high-severity signals | Low–medium | Lightweight | Minimum baseline and health |
| Selective process exec + sensitive file/network | Medium–high per scope | Requires tuning | Critical applications/namespaces |
| Broad syscall capture | Potentially broad, very noisy | High ingest, sensitive data | Time-bound lab/forensics, not fleet default |
| Kubernetes audit metadata | Good for API actors/actions | API audit backend and storage | Kubernetes governance |
| Full API `RequestResponse` | Request details per resource/stage | High privacy risk and cost | Only with approved legal/security scope |
| Aggregated network flow | Flow-level network behavior | Payloads hidden, NAT attribution | Egress/traffic anomalies |
| Application traces | Business context | App dependency, high cardinality | Authorized request correlation |
| Short-lived targeted capture | High detail during incident window | Operational approval and data handling | Scoped forensics |

### 28.1. Defining a Value Function

Evaluate each data source/rule by: number of verified high-priority scenarios, measured recall, latency, precision, node overhead, bytes/day, analyst time, and privacy impact.

### 28.2. One Event Source Serves Multiple Purposes

Kubernetes audit `pods/exec` supports detection, compliance review, and incident reconstruction. When allocating costs, avoid counting it as three separate pipelines if one event stream serves all three goals.

### 28.3. Do Not Evaluate Based on Marketing Features

A product claiming "runtime threat detection" is insufficient. Verify versions, rule policies, backends, supported kernels, actual test evidence, and measured cost in your own environment.

## 29. Optimization Guardrails: Cutting Cost Without Breaking Detection

### 29.1. Prioritized Optimization Sequence

1. Remove redundant forwarding or duplicate ingest paths.
2. Block logging of raw secrets and trim high-risk sensitive payloads.
3. Select fields needed for detection and forensics; move rarely used fields to archive.
4. Separate high-cardinality metrics from the structured event store.
5. Filter high-volume benign events backed by **negative/positive regression tests**.
6. Use aggregation and downsampling for metrics while preserving critical events.
7. Tier retention by severity and incident value.
8. Optimize rule correlation/routing and analyst queues.
9. Review sampling effects on rare-but-high-impact behaviors.
10. Only after measurement, decide whether to reduce coverage, documenting exceptions and risk owners.

### 29.2. Rare-Event Sampling Can Be Dangerous

A rare behavior like accessing a runtime socket once can be missed under 1/100 sampling. In security monitoring, never use uniform sampling to cut high-severity event classes without compensating controls. Sample high-volume, lower-value events guided by the threat model.

### 29.3. Replay Tests After Every Pipeline Change

A parser change, field rename, enrichment tweak, or suppression can break rule matching even while the sensor stays healthy. Run end-to-end synthetic canaries, compare baseline vs. canary, and roll back if coverage drops beyond thresholds.

### 29.4. Maintain a "Risk Budget," Not Just Dollars

If cutting ingest by 40% sacrifices file modification events in production secrets-bearing Pods, the security owner—not FinOps alone—must approve it. Record residual risk and compensating controls such as admission checks and immutable images.

## 30. Behavioral Baselines: Anomaly Detection Must Resist Poisoned Training Data

Some detectors use behavioral baselines/profiles instead of static rules—for instance, learning normal process trees, network destinations, or filesystem writes by workload identity.

### 30.1. Baseline Risks

- Training windows contain compromise activity treated as normal.
- Rolling releases change images, shifting normal behavior.
- Canary/test traffic pollutes the baseline.
- High-cardinality unique Pods prevent gathering sufficient samples.
- "Low and slow" malicious actors blend activity into normal patterns.
- Overly broad team allowlists blind rules to future anomalies.

### 30.2. Maintain Versioned Baselines

Scope baselines by image digest, workload/controller, environment, security tier, node OS/runtime, and approved operational flows. Assign owners, expirations, and confidence scores. Never trust a workload solely because it runs in a namespace named `production`.

### 30.3. Keep Explicit Policies Alongside Anomaly Models

High-risk behaviors such as policy-violating privileged app containers, mounting CRI sockets, or unauthorized `pods/exec` need hard guardrails and explicit detection. Anomaly detection supplements coverage for unknown behaviors; it does not replace foundational security rules.

### 30.4. Regression-Test Models and Rules

Normal deployments must pass as negative cases; harmless unexpected shell canaries must trigger as positive cases. After retraining a model, check precision/recall across cohorts and alert on coverage degradation.

## 31. Cohort-Based Verification: Avoid Cluster-Wide Averages That Hide Blind Spots

A 98% fleet-wide coverage rate can conceal that **100% of GPU nodes are unmonitored** or that only 40% of production workloads have complete event enrichment.

### 31.1. Cohorts to Separate

- Cluster/region/availability zone.
- Production, staging, and development.
- Sensitive vs. general namespaces; payment/data workloads.
- Linux vs. Windows; x86_64 vs. arm64.
- Kernel/runtime version, containerd vs. CRI-O.
- GPU/accelerator, privileged DaemonSet/node pools.
- Sandbox runtimes/virtual nodes/serverless.
- Short-lived Jobs/CronJobs vs. long-running Deployments.
- Image digest/release cohorts; high-churn namespaces.

### 31.2. Weighted Coverage and Risk

Report PASS/test counts per cohort alongside risk-weighted coverage defined by the security owner. **Never use a single aggregate percentage** to hide an untested or unsupported critical cohort.

### 31.3. Do Not Count Missing Data as Zero Attacks

If the collector receives no events from a node, it cannot confirm the absence of risky behavior. Dashboards should distinguish `ZERO_OBSERVED`, `NOT_TESTED`, `SENSOR_DOWN`, `PIPELINE_DOWN`, and `UNSUPPORTED`.

### 31.4. Report Unmeasurable Paths

Missing visibility for managed control planes, Windows, encrypted flows, host processes, or GPU device monitoring requires explicit owners and compensating controls—never hide them inside an "other" slice of an aggregate chart.

## 32. Sensor Security, Availability, and Privilege Scope

### 32.1. Agents Can Be More Powerful Than Application Pods

Host sensors may require eBPF access, `hostPID`/host filesystem mounts, capabilities, or privileged contexts depending on implementation. Such configurations warrant review because a compromised sensor can observe or affect multiple workloads.

### 32.2. Additional Controls

- Use a dedicated platform/security namespace, protected RBAC, and narrow admission exceptions.
- Pin signed image digests/provenance, scan binaries, and inspect SBOMs.
- Mount only necessary host paths; read-only where appropriate; avoid unnecessary secrets and kubelet credentials.
- Scope the ServiceAccount to metadata/resources needed for enrichment; never grant `get/list secrets`.
- Enforce network egress allowlists to collectors and TLS/mTLS where supported.
- Require review for config/rule updates; prevent app deployers from patching the sensor DaemonSet.
- Set resource requests/limits and priority classes per SRE assessment; avoid node OOMs.
- Monitor unexpected BPF program unloads, agent restarts, attach failures, and stale rules.
- Maintain fast rollback when an agent causes latency regressions or data loss.

### 32.3. Privileged Exceptions Must Not Bleed into Apps

If a sensor must run privileged/`hostPath` by vendor design, isolate it in a separately approved system namespace. Never switch application namespaces to PSS `Privileged` so agents and apps coexist; keep trust boundaries separate.

### 32.4. A Compromised Sensor Can Falsify Evidence

Preserve independent API audit/control-plane logs or cloud security logs alongside evidence integrity checks. An attacker with host root can disable or spoof node-local telemetry; **never trust a single node-local source** when investigating host compromise.

## 33. Privacy, Sensitive Data, and Forensics

Runtime telemetry may record:

- Process arguments containing secrets or personal identifiers.
- File paths with customer/account/model names.
- Network endpoints, internal IPs/domains, user identities.
- Pod labels/annotations holding business metadata.
- Runtime crash dumps, stack traces, model paths, or environment contents.
- API audit fields tied to request parameters.

### 33.1. Minimization Principles

Collect only the metadata required for detection and investigation; separate event categories and severities. Never automatically capture raw `/proc/*/environ`, Kubernetes Secret data, full file contents, TLS payloads, or memory dumps.

### 33.2. Restrict SIEM Access

Control access to dashboards and raw events by use case; require approval for sensitive searches, audit query access, retention, and regional residency. Security teams do not automatically get access to all customer data simply because a detector exists.

### 33.3. Redaction Before Indexing

If ingestion must process arguments, design masking/tokenization for keys/URLs/tokens per policy. Test redaction using synthetic fixtures. Never treat a single regex as 100% sufficient since token formats vary; evaluate logging sources and data handling holistically.

### 33.4. Forensic Holds

During real investigations, preserve events with checksums, access logs, time sources, and case IDs; document chain-of-custody. Never paste unredacted memory dumps/traces into ordinary tickets or retain them indefinitely without a retention mandate.

## 34. Detection-as-Code and Ownership

### 34.1. Every Rule Should Carry Metadata

```yaml
# ILLUSTRATIVE METADATA EXAMPLE; NOT a Falco/Tetragon schema.
rule_id: runtime.container_shell.review
rule_version: 4
owner: sec-detection
scope:
  env: production
  platforms: [linux]
  categories: [process_exec]
data_sources:
  - runtime_process_exec
  - kubernetes_api_audit
expected_signal:
  process_name: sh_or_bash
positive_test: rt-exec-001
negative_test: rt-get-001
target_latency_p95_seconds: 60
suppression_review_days: 30
last_verified_at: "2026-12-01T00:00:00Z"
change_ticket: SEC-TEST-001
```

### 34.2. CI Checks

- Syntax/schema validation against the actual engine version.
- Positive/negative fixture tests.
- Field name/semantics checks across exporter/parser upgrades.
- Guardrails against wildcard suppressions.
- Cardinality/retention impact estimates.
- Privacy review: could fields expose tokens/PII?
- Canary run on matching Linux/kernel/runtime cohorts.
- Rollback on accuracy, latency, or resource overhead regressions.

### 34.3. Rule Lifecycle Path

Draft → review → CI test → staging canary → partial production canary → verify coverage/cost → broad rollout → scheduled regression. Record exact rule checksum/version and correlate to alert cases.

### 34.4. Do Not Treat a Rule Signature as Logic Truth

A signed rule can still contain flawed logic or overly broad matches. Provenance protects rule origin; controlled ground-truth tests prove the rule actually detects the intended behavior.

## 35. Kubernetes/Kernel/Runtime Upgrades and Observability Drift

### 35.1. Changes That Can Cause Regressions

- Newer Linux kernels changing availability/behavior of eBPF features.
- Kubelet/containerd/CRI-O changing metadata/event mapping.
- CNI/network policy or service mesh changing network flow attribution.
- Kubernetes audit policy/version changing API fields or subresource semantics.
- Pod Security Admission hardening blocking creation of canary Pods.
- Sidecars/native sidecars/ephemeral containers altering process ancestry.
- GPU Operator/kernel drivers changing node privileges or host-device activity.
- SIEM parser/schema or connector upgrades altering field mappings.
- Cloud managed control planes changing log export permissions/costs.

### 35.2. Canary Matrix

| Component | Tests to Re-Run |
|---|---|
| Node kernel/runtime | Agent attach/health, process events, drops, CPU/latency |
| Kubernetes API | API audit `pods/exec`/subresources and actor mapping |
| New container image | Pod UID/image digest enrichment, startup exec negative controls |
| CNI/service mesh | Network flow correlation/egress tests |
| SIEM connector | Parse schema, rule match, and delivery SLO |
| Storage/retention config | Forensic queries and chain-of-custody |
| Node pool expansion | Sensor coverage auto-provisioning and node-only blind spots |

### 35.3. Do Not Test Only DaemonSet Readiness

When a kernel changes, an eBPF program may fail to attach while the agent Pod remains `Running` depending on implementation. Run a harmless canary on the **new node** and verify the event, rule match, and alert delivery end-to-end.

### 35.4. Conditional Rollback

If a sensor update causes node pressure or outages, roll back to a protected release; preserve minimum independent API/host telemetry and document the coverage gap during recovery. Never delete evidence or silently disable sensors.

## 36. SLOs, Error Budgets, and GO/HOLD Criteria

### 36.1. Recommended SLOs by Dimension

| Dimension | Illustrative Internal Target | Measurement Method |
|---|---|---|
| Sensor fleet | 99% of in-scope nodes report healthy | Node inventory + heartbeat + canary |
| Critical test recall | 100% of defined critical safe canaries | Ground-truth test runs |
| Event ingest latency | p95 under 60s for critical test events | End-to-end timestamps |
| Capture drops | Below team-defined threshold under load | Actual sensor counters + canaries |
| Alert delivery | 99.9% of synthetic critical alerts reach queue | Route acknowledgements |
| Identity enrichment | 99% of test events have accurate Pod UID | Join validation |
| Resource overhead | Within CPU/RAM/app SLO guardrails | Canary A/B metrics |
| Privacy | Zero real tokens in pipeline test data | Redaction fixtures/audit |
| Response | Critical synthetic case ack within target | On-call drill |

**All thresholds are design examples**, not universal targets or proof that a product achieves them. SLOs must be split by cohort, explicitly track unknowns, and have assigned owners.

### 36.2. Distinguish Error Budgets from "Relaxing Rules"

If an event delivery SLO is breached, examine queues/backpressure and data retention. Never lower security rule sensitivity just to make delivery dashboards look green. Visibility/risk changes require security owner sign-off.

### 36.3. GO

Positive/negative tests for critical scenarios PASS, cohort coverage is complete, event drops/latency stay within budget, application SLOs are unharmed, parser/alert routing and privacy controls work, and runbooks have owners.

### 36.4. HOLD

Critical scenario lacks a sensor; unknown event loss; Windows/serverless cohorts falsely marked covered; false positives/triage exceed capacity; SIEM routing fails; or privileged agent lacks security review.

### 36.5. ROLLBACK / INCIDENT

If a sensor causes outages/Pod scheduling regressions or a privileged agent is compromised, trigger the emergency process. Preserve evidence and restore an approved version; never label monitoring "complete" while the pipeline is down.

## 37. Case Study 1 — Healthy Agent, `kubectl exec` Produces No Alert

**Context:** 120/120 node agents report Ready. During a shell drill in a lab application Pod, API audit records the `pods/exec` request and the runtime sensor captures the `sh` process, yet the SIEM emits no finding.

### 37.1. Step-by-Step Investigation

1. Confirm Pod, node, test timestamp, and API actor.
2. Verify the process sensor recorded `execve`/process-start linked to the Pod UID.
3. Check whether the raw event reached the collector or was rejected by the parser.
4. Check whether the rule ID was disabled, suppressed, or allowlisted by earlier debug automation.
5. Check for schema drift causing the rule to query an old `container.name` field instead of the new field.
6. Check event-class drop ratios, queue age, and ingest delays.
7. Check alert routing/channels to see if a finding existed without reaching on-call.
8. Re-run one positive canary and one negative `kubectl get` control.

### 37.2. Conclusion

Sensor presence PASSED, but end-to-end detection FAILED. Fix schema/rule/suppression and routing; add an automated canary to catch similar regressions after upgrades.

### 37.3. Risk Note

Do not escalate Pod privileges or run exploits to verify. If `kubectl exec` was permitted by RBAC without an owner, review authorization separately, because monitoring does not block authorized requests.

## 38. Case Study 2 — Cutting Ingest Costs Drops Rare Events

**Context:** Event volume rises from 1.5 to 6 million/day due to Pod churn. FinOps requests a 60% reduction in SIEM cost. Operations adds 1/100 uniform sampling on process/file events and cuts retention from 60 to 7 days.

### 38.1. Why Is This Risky?

A runtime socket access occurring exactly once can be sampled out. The system still detects high-frequency repeated actions while missing rare, high-impact events. Short retention destroys evidence for late-discovered incidents.

### 38.2. Better Approach

- Deduplicate redundant events across forwarders.
- Move high-cardinality fields out of metric labels.
- Trim debug/noise from verified high-volume benign processes.
- Keep security-critical event classes unsampled.
- Retain full raw events briefly while moving selected evidence/higher severities to longer tiers.
- Reduce indexed fields and optimize compression/query policies.
- Test canary recall, drops, and forensic reconstruction after changes.
- Document cost delta **and** measured coverage delta before GO.

### 38.3. Lesson

"60% lower GB ingest" is not an achievement if security-critical events are lost. Decisions must weigh optimization cost against per-scenario coverage and residual risk.

## 39. Case Study 3 — New Node Pool Has No Sensor

**Context:** Cluster Autoscaler adds arm64/GPU nodes from a new NodePool. The sensor DaemonSet uses a `nodeSelector` matching only the old pool; ML Pods holding proprietary models are scheduled onto the new nodes.

### 39.1. Symptoms

The central dashboard shows "sensor healthy 100%" because it measures `ready / desired` for the DaemonSet alone. Desired Pods exclude the new nodes due to the selector, hiding the gap.

### 39.2. Investigation

- Pull an **independent node inventory** from Kubernetes/cloud provider.
- Compare each node against supported OS/kernel/architecture/runtime and sensor presence.
- Inspect taints/tolerations, affinity, RuntimeClass, and DaemonSet placement.
- Verify Linux vs. Windows support and GPU driver interactions.
- Run a harmless runtime canary on the new node type in staging.
- Verify Pod UID→Node identity and event delivery/alerting.
- Update platform node provisioning/DaemonSet placement policies if the sensor is supported.
- If no sensor is supported, enforce compensating controls or prevent sensitive workloads from scheduling onto that cohort.

### 39.3. Lesson

The denominator must be **in-scope nodes from an independent inventory**, not just DaemonSet desired counts. "100% ready" on a subset does not mean 100% fleet monitored.

## 40. Case Study 4 — 2,000 Alerts/Day, Nobody Has Time to Investigate

**Context:** A rule alerts on every `sh` process inside a container. CI Jobs and probes constantly use shells; on-call receives 2,000 alerts/day. After 3 weeks, responders mute the entire rule.

### 40.1. Root Causes

- Missing baselines by workload type and container image.
- No correlation with API audit actor, parent process, or sensitivity.
- No deduplication by Pod UID/rule/time window.
- Improper severity and routing.
- No expiration on suppressions.
- No negative tests covering legitimate automation.

### 40.2. Remediation

1. Build a ground-truth set containing automated CI shells and unexpected shell canaries.
2. Enrich context with image digest, namespace, security tier, parent, user, and API audit.
3. Allow suppression **only for exact** approved CI identity + image + time scope.
4. Keep critical alerts when shells appear in sensitive production Pods outside change windows.
5. Group repeated alerts for the same Pod/incident while retaining raw evidence per retention policy.
6. Route lab canaries to validation channels and high-confidence production alerts to SOC.
7. Measure precision, recall, triage minutes, and routing latency after tuning.
8. Do not roll out broadly if positive canaries are missed.

### 40.3. Lesson

Low alert volume is an operational goal, **not** the sole measure of security. Coverage and precision must improve alongside response capacity.

## 41. Lab A — Evaluating DaemonSet Coverage via Independent Inventory

> **Type:** read-only. Requires permission to view Nodes, Pods, and the managed sensor namespace. Do not read Secrets or patch Nodes/DaemonSets.

### 41.1. Objective

Avoid confusing `DaemonSet ready/desired` with the percentage of nodes needing protection. Reconcile an independent Node inventory against support requirements and actual agent placement.

### 41.2. Illustrative Commands

```bash
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L kubernetes.io/arch

# Replace security-system with the platform-authorized sensor namespace.
kubectl -n security-system get daemonsets
kubectl -n security-system get pods -o wide
kubectl -n security-system get events \
  --sort-by=.metadata.creationTimestamp
```

Do not assume the `security-system` namespace or DaemonSet already exists. Without RBAC permissions to view nodes/agents, use a sanitized inventory provided by the platform owner.

### 41.3. Test Matrix

| Node Cohort | In-Scope Nodes | Agent Present | Sensor Event Test | Status |
|---|---:|---:|---|---|
| Linux general | 30 | 30 | 30/30 pass | Verified |
| Linux GPU | 6 | 4 | 2/4 pass | Gap |
| Windows | 4 | 0 | Not supported by Linux sensor | Not covered |
| Serverless | 10 virtual nodes | Not applicable | Platform audit only | Partial/unknown |

These figures are **hypothetical**. Reporting `desired=ready=34` on a dashboard as "100% in-scope node coverage" would be wrong.

### 41.4. Tasks

1. Classify in-scope/out-of-scope nodes using the approved threat model.
2. Compare Node inventory against DaemonSet selectors/tolerations.
3. Categorize Linux/Windows/kernel/CRI/GPU/sandbox nodes.
4. Record counts of nodes with agent presence, heartbeats, live canaries, and alert delivery.
5. File issues for unsupported cohorts or agent placement gaps.

### 41.5. Answer Key

In the example, Linux general+GPU agent presence is 34/36—not 34/34—if both cohorts are in scope. **Verified detection** is even lower due to GPU canaries. Windows requires a separate telemetry source and must not be marked PASS.

## 42. Lab B — Harmless `kubectl exec` and End-to-End Verification from API to Alert

> **Type:** positive end-to-end test inside an approved lab namespace with **`pods/exec` permissions**. Do not run against production Pods, print environment/secrets, or open reverse shells.

### 42.1. Restricted Pod Manifest Fixture

Save as `rt-fixture.yaml` in a dedicated lab workspace; use a platform-approved BusyBox image, preferably pinning an approved digest in real deployments.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rt-fixture
  namespace: detection-lab
  labels:
    app: rt-fixture
    security-test: runtime-canary
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
```

### 42.2. Permission Preflight and Sandbox Execution

```bash
kubectl config current-context
kubectl auth can-i create pods -n detection-lab
kubectl auth can-i create pods/exec -n detection-lab

# Only if you own detection-lab and are permitted to create Pods.
kubectl apply --dry-run=server -f rt-fixture.yaml
kubectl apply -f rt-fixture.yaml
kubectl -n detection-lab get pod rt-fixture -o wide

# Only while Pod is Running; harmless command accessing no sensitive data.
kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'printf "runtime-canary-exec-ok\n"'
```

If the registry lacks the image, PSS/admission denies creation, the container fails non-root, or exec permission is absent, **do not weaken security policies**. Select an approved lab fixture image/runtime and re-run.

### 42.3. Expected Records

- Test manifest/Pod UID and action timestamp.
- Kubernetes audit event for API exec **if cluster audit is enabled and collected**.
- Process event for the shell in the target container **if the node sensor supports and is configured for it**.
- Finding/alert with rule ID, severity, and accurate namespace/Pod UID.
- Alert routed to the validation channel without paging production.
- Delivery latency and error class if fields/enrichment are missing.

### 42.4. PASS Criteria

The test PASSES end-to-end only when the **exact** behavior and finding reach the predefined destination with the correct Pod UID within the deadline. Merely seeing `runtime-canary-exec-ok` in the terminal does not prove the detector works.

### 42.5. Cleanup

Delete only the lab-created `rt-fixture` upon completion per approval; do not delete the namespace or shared workloads belonging to others. Retain approved test evidence without storing sensitive data.

## 43. Lab C — Negative Control: Read-Only Operations Must Not Trigger Shell Alerts

> **Type:** rule-quality test in the lab namespace with zero workload impact.

### 43.1. Preparation

Run only while the fixture Pod from Lab B exists or using an equivalent lab Pod. Record the start time and validation channel route beforehand.

### 43.2. Safe Actions

```bash
kubectl -n detection-lab get pod rt-fixture \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n detection-lab get events \
  --sort-by=.metadata.creationTimestamp

# Do not exec into the Pod or spawn any container process.
kubectl -n detection-lab describe pod rt-fixture
```

### 43.3. Expectations

- Kubernetes audit may record API read calls depending on audit policy.
- The node process sensor **must not conclude** a container shell ran based solely on these local commands.
- Rule `unexpected_container_shell` must not emit an alert misattributed to Pod `rt-fixture`.
- If an alert appears, investigate correlation errors, prior positive tests, event delays, and Pod UID before declaring a false positive.

### 43.4. Answer Key

A negative control PASSES if no erroneous shell alert occurs during the observation window and audit/system health remain normal. Absence of API read events is not automatically a failure if the audit policy intentionally excludes reads.

### 43.5. Testing Pitfall

Running Labs B and C simultaneously can cause late alerts from Lab B to be miscounted against C. Use distinct test run IDs, wait windows matching ingestion p99, and event IDs to prevent misattribution.

## 44. Lab D — File-Write Canary on a Scratch Volume

> **Type:** positive file-activity test; uses only the lab Pod's `emptyDir`. Do not touch `/etc`, kubelet files, ServiceAccount tokens, or `hostPath`.

### 44.1. Actions

```bash
# Only after verifying rt-fixture belongs to the lab namespace and is Running.
kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'printf "canary-only\n" > /tmp/rt-canary.txt'

kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'test -f /tmp/rt-canary.txt && printf "found\n"'

kubectl -n detection-lab exec rt-fixture -c test -- \
  sh -c 'rm /tmp/rt-canary.txt'
```

### 44.2. Designing Expected Events

- `pods/exec` API audit requests if collected.
- Process exec events for `sh`/`test`/`rm` if supported by the sensor.
- File create/write/unlink events for `/tmp/rt-canary.txt` if file telemetry/rule scope is enabled.
- Accurate Node/container/Pod identity; must not trigger a "secret access" finding.
- Alert in the validation channel **only if** lab policy includes a file-canary rule.

### 44.3. Pitfall

If rules fire only on writes to executable directories or sensitive files, receiving no alert for `/tmp` writes is **by design**. Either configure a rule targeting the canary path or inspect raw file events before scoring detection.

### 44.4. PASS/FAIL Outcomes

- `EVENT_PASS`: raw file event matches path/Pod.
- `DETECTION_PASS`: configured rule for the scenario generates a finding.
- `DELIVERY_PASS`: finding reaches the channel within the deadline.
- `NOT_APPLICABLE`: policy does not intend to detect writes in scratch directories.
- `FAIL`: expected signal missing at a committed layer with supporting evidence.

## 45. Lab E — Matching API Audit and Process Events by Pod UID

> **Type:** offline/synthetic data analysis; requires no `cluster-admin` access or reading production audit logs.

### 45.1. Synthetic Data

```json
{"source":"kubernetes_audit","ts":"2026-12-14T08:00:00Z","verb":"create","resource":"pods/exec","namespace":"detection-lab","pod":"rt-fixture","actor":"lab-user","auditID":"a-100"}
{"source":"runtime","ts":"2026-12-14T08:00:01Z","event":"process_exec","pod_uid":"uid-test-001","container_id":"ctr-a1","comm":"sh","node":"lab-node-1"}
{"source":"pod_inventory","ts":"2026-12-14T08:00:01Z","namespace":"detection-lab","pod":"rt-fixture","pod_uid":"uid-test-001","node":"lab-node-1","image_digest":"sha256:fixture"}
{"source":"alert","ts":"2026-12-14T08:00:04Z","rule_id":"runtime.container_shell.review","pod_uid":"uid-test-001","destination":"validation-queue"}
```

These synthetic records allow matching by name/namespace/UID/timestamp; the audit example lacks a direct Pod UID, so mapping relies on inventory with timestamps and confidence levels. `sha256:fixture` is a placeholder, not a real digest.

### 45.2. Tasks

1. Link the audit request to Pod inventory, then to the runtime event via Pod UID.
2. Confirm `t0=08:00:00`, `t4=08:00:04` → 4 seconds end-to-end delivery.
3. Identify limitations: API requests and process execs are not always 1:1; `attach` spawns no new process.
4. If Pod names are reused, what collisions can occur?
5. If a runtime event lacks a Pod UID, how should it be stored as UNKNOWN and triaged?
6. If the alert carries a different Pod UID, conclude enrichment/correlation FAIL rather than treating "any alert" as PASS.

### 45.3. Answer Key

Use event identity + time window + Pod UID when available, never Pod name alone. The test PASSES if mapping is exact, no ambiguous duplicates exist, and the alert reaches the right destination without misattributing a tenant. Flag confidence whenever joining on mutable metadata.

## 46. Lab F — Calculating Precision, Recall, and Confidence of a Test Suite

> **Type:** offline exercise, no attack activity.

### 46.1. Dataset

A canary suite runs 240 independent trials comprising 30 positive scenarios and 210 negative controls. After labeling against action records: TP=24, FN=6, FP=14, TN=196.

### 46.2. Calculate

1. Total detector alerts.
2. Precision of alerts.
3. Recall on scenarios that should alert.
4. False positive rate.
5. What happens if a new rule yields TP=27, FN=3, FP=45, TN=165?
6. Why are these results insufficient to prove the runtime detector catches all real attacks?

### 46.3. Answer Key

- Alerts = TP+FP = `24+14=38`.
- Precision = `24/38 ≈ 63.2%`.
- Recall = `24/30 = 80%`.
- FPR = `14/210 ≈ 6.7%`.
- New rule: recall `27/30=90%`, but precision `27/(27+45)=37.5%`; higher recall traded for substantially more noise.
- Only validates the simulated set/selected behaviors and specific platform version. Cannot extrapolate to untested attack paths or tenants.

### 46.4. Advanced Extension

Group results by production/staging, short-lived Jobs, Linux kernel cohorts, namespaces, and rule versions. Strong aggregates can hide critical scenarios with FNs. Require teams to base GO/HOLD decisions on **critical FNs**, not global averages alone.

## 47. Lab G — Estimating Cost When Scaling Event Ingest Up or Down

> **Type:** offline calculation; requires no billing or cluster access.

### 47.1. Simulated Figures

```text
Nodes                         = 60
Sensor CPU average            = 80mCPU / node
Sensor RSS                    = 160MiB / node
Raw events per day            = 3,000,000
Average event size            = 0.9 KiB
Effective index storage ratio = 2.5 x raw
Hot retention                 = 14 days
Alerts per day                = 300
Median analyst handling time  = 4 minutes
```

### 47.2. Tasks

1. Total agent CPU equivalents and resident memory.
2. Raw telemetry GiB/day.
3. Indexed equivalent GiB/day.
4. Hot retention GiB before headroom/snapshots/other replicas.
5. Analyst-hours/day if every alert requires review.
6. Impact of increasing cardinality with a Pod UID label.
7. Design a plan to cut total cost by 25% **without reducing high-severity canary coverage**.

### 47.3. Answer Key

- CPU = `60×0.08 = 4.8 vCPU` steady usage.
- RAM = `60×160 = 9,600MiB ≈ 9.38GiB`.
- Raw = `3,000,000 × 0.9KiB ≈ 2.57GiB/day`.
- Indexed equivalent = `2.57×2.5 ≈ 6.44GiB/day`.
- 14 days ≈ `90.1GiB`.
- Analyst time = `300×4/60 = 20 hours/day`.

### 47.4. Verifiable Solutions

Deduplicate redundant event forwarding, remove high-cardinality metric labels, tier retention for low-risk/raw data, tune rules with contextual IDs, and reduce non-actionable pages. Compare **event drops, critical test recall, p95 latency, triage hours, and ingest bill** before and after. Without unit pricing, report resource quantities only—never fabricate total currency figures.

## 48. Lab H — Testing Sampling and the Risk of Missing Rare Events

> **Type:** offline statistical simulation, without disabling live monitoring.

### 48.1. Scenario

A platform considers 10% random sampling at the sensor to reduce ingest. In the test set, behavior A occurs once/day, while behavior B occurs 100 times/day.

### 48.2. Questions

- If each event is sampled independently with 10% probability, what is the probability of **seeing at least one A event**?
- For 100 occurrences of B, what is the probability of seeing at least one?
- Why does this approach appear to "still catch B" while remaining unsafe for A?
- Should sampling apply to all event classes, including runtime socket access?
- Which metrics prove sampling does not introduce blind spots?

### 48.3. Answer Key

- A: `10%`.
- B: `1 − (0.9)^100 ≈ 99.9973%` (assuming independence).
- A rare event has roughly a 90% chance of being dropped at 10% sampling; thus random sampling can hide high-impact one-off actions.
- Keep critical event classes unsampled; sample high-volume benign signals only after threat review and regression testing.
- Measure per-scenario/cohort test recall, raw vs. accepted counters, sampling config, event drops, and alert delivery.

### 48.4. Alternatives to Blind Sampling

Scope by workload sensitivity, correlate-deduplicate, categorize features/events, aggregate low-risk counters, and rate-limit benign repetitive events per rule while retaining events required to reconstruct incidents.

## 49. Lab I — Tabletop: Slow Sink and Agent Metadata Loss

> **Type:** tabletop simulation to test availability and runbooks, without disrupting production SIEM.

### 49.1. Scenario

A forwarder change grows queues from 5,000 to 1,000,000 events, raising p99 delivery latency from 20 seconds to 15 minutes. Node sensor Pods stay Ready, but short-lived Jobs lose Pod metadata due to a 30-second enrichment cache TTL. The SOC does not receive critical alerts on time.

### 49.2. Team Tasks

1. Inspect each layer: capture, agent queue, forwarder, sink/parser, rule engine, routing.
2. Compare event-time vs. ingest-time to measure backlog age.
3. Check dropped, filtered, retried, duplicate, and parser-rejected counts.
4. Distinguish healthy agent readiness from pipeline SLO failure.
5. Decide containment/rollback based on change tickets and event-loss evidence.
6. Determine how to keep critical alerts unblocked by noisy low-severity queues.
7. What cost/privacy issues arise from enlarging metadata caches or replay mappings?
8. Document known unknowns and the scope of incidents losing visibility.
9. Verify post-rollback using a short-lived canary Job on a target node.
10. Propose independent health alerts for queue age, event drops, missing Pod UIDs, and alert routing.

### 49.3. Answer Key

There is no reason to disable rules just to shrink queues if the root cause is parser/backpressure issues. Prioritize restoring the pipeline cleanly, buffering safely, preserving evidence, trimming noisy inputs under control, and reporting gaps. Re-test end-to-end: raw event, metadata join, finding, and within-SLO delivery.

### 49.4. Cost Considerations

Larger buffers consume disk/RAM and extend retention of sensitive events; enforce maximum spool limits, encryption, permissions, overflow policies, and stop/rollback conditions.

## 50. Lab J — Making a GO/HOLD Decision for a New Runtime Sensor Release

> **Type:** simulated data evaluation, not deployed to production.

### 50.1. Canary Report

```text
Target environment             = Kubernetes Linux production
In-scope nodes                 = 80
Sensor deployed nodes          = 80
Live canary tests executed     = 70 / 80 nodes
Critical test recall           = 89% (historical 98%)
High-severity false positives  = +35% vs baseline
Capture drop ratio p95         = 0.8% (budget 0.3%)
Ingest latency p95             = 54s (budget 60s)
Agent CPU p95/node             = 180m (budget 150m)
App latency p95                = +3% (budget +5%)
Alert routing                  = PASS in tested cohorts
Windows / sandbox coverage     = NOT TESTED
Privacy redaction              = PASS on fixtures
```

### 50.2. Tasks

- Choose GO, HOLD, or ROLLBACK if already deployed.
- Explain why one passing latency metric does not offset other failing metrics.
- Distinguish 80/80 sensor presence from 70/80 nodes having live test evidence.
- Identify metrics needed on the 10 untested nodes.
- Form hypotheses for increased CPU/drops after the rule-set update.
- Propose a post-tuning canary plan and rollback conditions.
- Identify owners/security approvers and evidence IDs.

### 50.3. Answer Key

**HOLD**, because critical recall regressed, capture drop ratio exceeds budget, agent CPU breaches its guardrail, false positives rose, and 10/80 nodes remain untested. If the new release is already causing notable production impact, consider **ROLLBACK** via the approved runbook.

### 50.4. Remediation Plan

Inspect sensor attach/drop metrics, rule diffs, cohort event volumes, parser/queue stats, and node kernel versions. Optimize without dropping critical signals; test across all cohorts, ensuring recall, CPU, drops, latency, and privacy checks all pass before promotion.

## 51. Troubleshooting: When Tests Do Not Trigger Expected Alerts

Never troubleshoot by enabling full logging, raising agent privileges, or running exploits. Identify the first layer where evidence is missing.

| Symptom | Hypothesis | Verification Step |
|---|---|---|
| Agent Pod Ready but zero process events | BPF attach/driver error, blocked by event filter | Agent health/attach metrics, safe canary |
| Missing events only on one node pool | DaemonSet selector/taint/OS mismatch | Independent node inventory vs. actual Pods |
| Canary `kubectl exec` lacks API actor | Audit policy/backend not ingesting | Audit collection, subresource request metadata |
| API audit sees exec, process sensor does not | Hook/filter/short-lived exec/CRI mapping | Runtime canary, node/kernel/agent logs |
| Process event exists, Pod UID `unknown` | Metadata enrichment/caching delay | Container ID, cache TTL, Job lifetime |
| Raw events reach collector, no rule match | Schema drift, disabled rule, wrong filter | Rule version/field mapping, fixture replay |
| Finding exists, SIEM does not receive it | Forwarder/queue/broker/parser issue | Queue lag, retries, sink reject counters |
| SIEM has alert, on-call receives nothing | Routing/dedup/suppression/channel config | Synthetic alert to test channel |
| Alert arrives 15 minutes late | Backpressure/batching/clock skew | Event vs. ingest vs. route timestamps |
| Only `/tmp` file-write test lacks finding | Rule does not monitor scratch writes | Check rule scope, raw file event |
| High FPs on shell processes | Legitimate CI/probes/init scripts using shells | Review parent, image digest, SA, windows |
| Events spike 20× after agent update | New hooks, duplicate ingest, filter change | Version diff, event-class breakdown |
| Agent CPU/memory spikes sharply | High event rate/cardinality/cache | CPU profiles, maps/queues, cgroup metrics |
| Dropped counter always zero | Metric missing/disabled or truly zero | Counter semantics and independent canary |
| Windows node lacks eBPF events | Linux eBPF unsupported on Windows | Native Windows/platform telemetry |
| gVisor/Kata lacks host process context | Sandbox boundary alters host visibility | Runtime-specific sensor support |
| HostNetwork traffic unattributed to Pod | Missing NAT/process identity mapping | Network namespace/cgroup/CNI metadata |
| Alert duplicates multiple times | At-least-once retries, missing event ID | Dedup key, timestamp/source, broker retries |
| Parser fails on new field | Schema version mismatch | Parser errors, sample event schema |
| Retention insufficient for 45-day incident | Policy retains only 14 days | Archive tiers, legal hold/risk review |
| GPU node loses telemetry after driver upgrade | Node kernel/vendor changes | Agent attach/host compatibility, canary |
| Rule fires only in staging, not production | Config divergence, overly broad allowlist | Rule checksum, API audit, deployment policy |
| Health alert fails when sink is down | Heartbeat shares the broken pipeline | Independent synthetic probes and out-of-band route |

### 51.1. 10-Step Runbook

1. Confirm test ID, ground truth, scope, and target deadline.
2. Confirm the actual action executed—not just a dry-run or malformed command.
3. Verify Node/Pod/ServiceAccount identity and container/image digest.
4. Check platform support, sensor presence, and attach/health status.
5. Check raw events at the source: event category, timestamp, container ID.
6. Check enrichment: Pod UID/namespace/node actor and confidence.
7. Check forwarder/queue/retry/drop/parser/sink ingestion.
8. Check rule enabled/version, suppressions, severity, and expected match fields.
9. Check alert routing/ack + response workflow.
10. Fix the **correct layer**, repeat positive/negative tests, and record coverage/cost deltas.

### 51.2. Do Not Guess from a Single Missing Record

A canary can fail because the test Pod image failed to pull, RBAC denied exec, the lab namespace lacked policy, the cluster audit level lacked support, or a rule intentionally excluded `/tmp`. Record **DETECTION FAIL** only when the target behavior executed and all preconditions were valid. Record other cases as `TEST_SETUP_FAIL` or `NOT_APPLICABLE`.

### 51.3. Evidence to Protect

Logs and SIEM records may expose internal service names, identities, and command paths; use sanitized references, access-controlled evidence stores, and formal retention—never paste tokens or raw Secrets into tickets.

## 52. Runtime Monitoring Coverage and Cost Acceptance Checklist

### 52.1. Scope and Threat Model

- [ ] Scenario list mapped by asset and risk level.
- [ ] Each scenario has expected data sources, rule ID, test ID, and owner.
- [ ] Sensor presence, visibility, detection, delivery, and response are distinguished.
- [ ] Linux/Windows, GPU/sandbox/serverless/short-lived cohorts are separated.
- [ ] Independent Node/Pod inventory serves as the coverage denominator.
- [ ] Unsupported/unknown/not-tested cases are not counted as PASS.
- [ ] Corresponding preventive controls (PSS, RBAC, image trust, secrets, NetworkPolicy) are defined.

### 52.2. Sensor and Telemetry Pipeline

- [ ] Sensor DaemonSet runs with appropriate privileges inside a system namespace.
- [ ] Node/kernel/runtime/sensor compatibility verified against actual versions.
- [ ] Agent image/signature/provenance and config/rule checksums recorded.
- [ ] Event capture verified active after kernel/runtime upgrades.
- [ ] Direct API audit and process events tested when required by scenarios.
- [ ] Pod UID/container ID/image digest enrichment sufficient for investigations.
- [ ] Short-lived Jobs tested, not only long-running Deployments.
- [ ] Counters/rates tracked for captured, dropped, filtered, and sampled events (if supported).
- [ ] Queue depth/oldest age/retry/parser rejects and delivery acks monitored.
- [ ] Alerts configured for agent down, attach failure, coverage gaps, or unhealthy sink.
- [ ] Pipeline recovery and queue overflow policies approved.
- [ ] Average-only metrics avoided when p95/p99 are operationally significant.

### 52.3. Detection Quality

- [ ] Ground-truth records defined before testing.
- [ ] Positive canaries perform only harmless synthetic actions.
- [ ] Negative controls included to measure FPs.
- [ ] TP/FP/FN/TN/precision/recall computed on labeled test sets.
- [ ] Production recall not inferred from alerts alone.
- [ ] Rule changes pass CI, canary, regression, and rollback checks.
- [ ] No blanket allowlists/suppressions without expirations.
- [ ] Important alerts include Pod UID/actor/rule ID/evidence links.
- [ ] Critical alerts route to responsible responders within SLO.
- [ ] Analyst triage and emergency response tabletop-tested.
- [ ] Destructive automated responses disallowed on low-confidence signals alone.

### 52.4. Cost and Performance

- [ ] Agent CPU/memory/node pressure measured on representative workloads.
- [ ] Canary A/B checks p95 app latency and startup/job duration.
- [ ] Event rate, average event size, and bytes/day measured directly.
- [ ] SIEM ingest, index expansion, query, and retention bills reconciled.
- [ ] Metric labels avoid command lines, Pod UIDs, and unnecessary cardinality.
- [ ] Triage minutes and engineering maintenance factored in.
- [ ] Cost per verified high-priority scenario or rule family calculated.
- [ ] Rare critical events not randomly sampled without risk review.
- [ ] Every cost optimization backed by before/after accuracy/drop/latency evidence.
- [ ] Retention tiers have defined purposes, legal review, and timely deletion.
- [ ] Budgets/guardrails and owners documented explicitly.

### 52.5. Privacy, Trust, and Governance

- [ ] Raw Kubernetes Secrets, live tokens, and unnecessary customer payloads excluded from capture.
- [ ] Redaction fixtures tested prior to storage/indexing.
- [ ] In-transit/at-rest encryption, SIEM RBAC, and access auditing operational.
- [ ] Vendor/agent privileges, host mounts, and ServiceAccount RBAC reviewed.
- [ ] Application teams prevented from patching the privileged monitoring DaemonSet.
- [ ] Cluster audit or independent sources available to detect sensor tampering.
- [ ] Incident evidence maintains chain-of-custody and policy-compliant expiry/holds.
- [ ] Detection coverage gaps assigned owners, deadlines, and compensating controls.
- [ ] Change approvals required when reducing logging, retention, or alert severity.
- [ ] No credentials created, exfiltrated, or printed in labs.

### 52.6. Release, Recovery, and Maintenance

- [ ] Canaries passed across critical node/kernel/runtime cohorts.
- [ ] CI policy/rule tests PASS and approved rule artifact versions pinned.
- [ ] Live end-to-end critical canaries reach validation queue within deadline.
- [ ] Agent/sink failure simulations performed **in the lab**, without causing production outages.
- [ ] New node pools verified end-to-end: inventory → sensor → event → alert.
- [ ] Rollback/safe degradation plan and stop conditions documented.
- [ ] Regression testing scheduled for Kubernetes/kernel/CRI/CNI/SIEM upgrades.
- [ ] Dashboard separates `ZERO_OBSERVED` vs. `NO_SENSOR` vs. `UNKNOWN`.
- [ ] GO/HOLD/ROLLBACK report signed by approvers with evidence IDs.
- [ ] "100% detection coverage" never claimed solely from agent Pods being Ready.

## 53. Template for Detection Coverage and Operational Cost Verification Record

```text
RUNTIME-MONITORING-REVIEW-ID:
Service / environment / team owner:
Threat model / prioritized scenario catalog:
Cluster / region / platform:
Node inventory (source, timestamp):
Linux / Windows / sandbox / GPU cohorts:
Supported vs unsupported sensor coverage:
Sensor name / deployment version / artifact digest:
Kernel / runtime / CNI versions:
Sensor RBAC / host capabilities / security review:
Rule set digest / parser schema / config version:
Kubernetes audit level and backend:
Network/flow logging sources:
Raw event privacy classification / redaction config:
Pod UID / container ID enrichment confidence:
Event capture/filtered/sample/drop definitions:
Backpressure queue depth / oldest event age:
Event ingest latency p50/p95/p99:
Alert route latency / delivery success:
On-call acknowledgement / response SLO:
Positive test IDs / exact scope / run times:
Negative test IDs / exact scope / run times:
Ground truth source and reviewer:
TP / FP / FN / TN / precision / recall:
Coverage gaps / NOT TESTED / UNKNOWN cohorts:
Last successful end-to-end canary:
Agent CPU average/p95 and RAM:
Application SLO impact (A/B canary):
Events/day / average bytes/event:
SIEM ingest GiB/day / indexed storage factor:
Hot/warm/cold retention and deletion controls:
Forwarder/broker network and retry cost:
Analyst alerts/day / minutes per triage:
Monthly engineering/maintenance effort:
Unit prices and cost assumptions:
Data privacy and evidence access controls:
Required exceptions (owner / scope / expiry):
GO / HOLD / ROLLBACK decision:
Security, platform and SRE approvers:
Rollback and incident handling runbook:
Evidence links / checksums / next review date:
```

### 53.1. Completion Guidelines

Enter `UNKNOWN` rather than guessing; never equate "zero alerts" with 100% coverage. Mark `VERIFIED` only with a test ID, timestamp, sensor/rule/platform versions, and saved evidence. Cost entries must specify unit prices and billing periods—never present fabricated assumptions as actual spend.

### 53.2. Reproducible Evidence

An independent reviewer must be able to see what harmless action ran, its context, image/Pod UID, rule version, destination, outcome, and pass/fail criteria. Never store tokens, full process environments, or unredacted forensic data in the record.

### 53.3. Decisions

- **GO:** critical scenarios verified across cohorts, event loss/latency and app overhead within budget, routing/triage operational, privacy controls satisfied.
- **HOLD:** unsupported/unverified sensitive cohort, critical FN, missing pipeline metrics, or cost/outage exceeding thresholds.
- **ROLLBACK:** update degrades coverage, breaks alert delivery, violates privacy, or causes host/app outages; execute via approved change/incident runbook.

## 54. Self-Assessment Questions and Answers

**Q1.** Why does `DaemonSet ready/desired=100%` not prove 100% detection coverage?  
**A:** It only confirms desired Pods are Ready; nodes excluded by selectors, attach failures, event loss, rule logic, and alert routing remain unverified.

**Q2.** Name the five layers of coverage.  
**A:** Sensor presence, event visibility, detection, alert delivery, and response.

**Q3.** Why is a Node inventory independent of the DaemonSet desired count necessary?  
**A:** Nodes excluded by selectors or taints still fall within protection scope even though the DaemonSet does not count them.

**Q4.** How does API audit differ from a runtime process sensor during `kubectl exec`?  
**A:** Audit identifies the API caller and request; the runtime sensor may observe the process exec inside the container, but cannot automatically explain API intent.

**Q5.** Does audit record every command typed inside an interactive shell session?  
**A:** No; it is not session recording. Shell built-ins may not even spawn new processes.

**Q6.** Is `kubectl get pod` a positive test for a shell rule?  
**A:** No; it serves as a negative control for the shell rule, though it may generate an API read audit event.

**Q7.** Why might a `/tmp` file-write without an alert not indicate a broken detector?  
**A:** The rule may target only sensitive files; expected alerts must align with policy scope.

**Q8.** Given TP=16, FP=12, FN=4, what are precision and recall?  
**A:** Precision 16/28 ≈ 57.1%; recall 16/20 = 80%.

**Q9.** Can production recall be calculated solely from received alerts?  
**A:** No; missed alerts/FNs require independent ground truth or canaries.

**Q10.** How do filtered events differ from dropped events?  
**A:** Filtering is intentional exclusion; dropping is unintentional loss. Both affect visibility, though their metric semantics differ.

**Q11.** Does `dropped=0` prove zero event loss?  
**A:** Not if counters omit stages or instrumentation is missing; end-to-end verification is required.

**Q12.** Why does latency require p95/p99 measurements?  
**A:** Queue bursts can cause long tail latencies even when averages look low.

**Q13.** What should you do when event-time and ingest-time diverge significantly?  
**A:** Inspect queues, retries, parsers, and clock skew/time synchronization.

**Q14.** Why avoid using `pod_uid`, `pid`, and raw arguments as labels on all metrics?  
**A:** High cardinality and cost, plus potential data exposure. Keep them in protected structured events when genuinely needed.

**Q15.** An agent averaging 100mCPU across 50 nodes equals how much CPU?  
**A:** 5 vCPU steady equivalents, excluding burst capacity and scheduler opportunity cost.

**Q16.** Why does a lower ingest bill not guarantee lower TCO?  
**A:** Losing evidence can raise analyst triage time, query effort, and incident costs.

**Q17.** Should rare high-risk events be uniformly sampled at 1/100?  
**A:** Not by default; it risks missing one-off attacks and requires class- and risk-based policies.

**Q18.** Why are wildcard shell allowlists dangerous?  
**A:** They can hide unexpected shells in sensitive Pods; use identities, image digests, and scoped exceptions.

**Q19.** Does a signed rule guarantee accurate logic?  
**A:** No; tests, schemas, and live pipeline execution must still be verified.

**Q20.** Why do host-level sensors require security review?  
**A:** They may require eBPF/host permissions and view multiple Pods; a compromised sensor has a large blast radius.

**Q21.** If a node pool lacks a sensor, is reporting "zero incidents" valid?  
**A:** No; record `NOT COVERED`/`UNKNOWN` and apply compensating controls.

**Q22.** What problem occurs when a Pod is deleted before enrichment completes?  
**A:** Events lack Pod UID/owner mapping; source metadata/caches and confidence flags are required.

**Q23.** How does suppression differ from filtering at the sensor?  
**A:** Suppression can preserve forensic findings without paging; capture filtering can erase original evidence.

**Q24.** Does a server dry-run of a privileged Pod test runtime process events?  
**A:** No; it creates no process, testing only API/admission controls, and must be tracked separately.

**Q25.** What are the minimum GO criteria?  
**A:** Critical canaries and negative controls pass by cohort, drops/latency/overhead stay within budget, alert routing/triage and privacy/RBAC work, and rollback is ready.

## 55. Key Terminology

- **Runtime monitoring:** observing behavior after a workload is running.
- **Sensor/agent:** collects events from nodes, runtimes, APIs, or networks.
- **eBPF:** a Linux mechanism running verified programs on kernel hooks; support depends on version/kernel.
- **Syscall telemetry:** system call events that do not carry business meaning on their own.
- **Kubernetes audit:** API request records governed by audit policy and backend.
- **Process exec event:** record of a process execution; not equivalent to a shell transcript.
- **Pod UID:** unique identifier of a Pod object.
- **Container ID/cgroup:** metadata linking processes, containers, and nodes.
- **Enrichment:** attaching Pod UID, namespace, owner, and image digest to events.
- **Ground truth:** correct expected outcome defined independently of the detector.
- **Canary:** a safe test with a tracked ID and expected outcome.
- **Positive/negative tests:** behaviors that should or should not generate a finding.
- **TP/FP/FN/TN:** confusion matrix cells.
- **Precision:** TP/(TP+FP).
- **Recall:** TP/(TP+FN).
- **False positive rate:** FP/(FP+TN).
- **Coverage:** the portion of scope with evidence satisfying defined layers.
- **Event loss:** unintended loss of events during capture, transport, or ingestion.
- **Sampling:** retaining only a fraction of events per policy.
- **Backpressure:** condition where producers generate events faster than downstream can process them.
- **Event time / ingest time:** when behavior occurred vs. when the backend received it.
- **Alert delivery:** routing a finding to its intended destination.
- **p95/p99:** percentile latency or resource usage.
- **Cardinality:** number of distinct time series produced by label combinations.
- **Structured event:** a record with typed fields for correlation and forensics.
- **SIEM:** system for managing and analyzing security events.
- **Deduplication:** removing or avoiding double-counting repeated events.
- **Suppression:** muting/withholding alerts by scope/time while potentially retaining the underlying event.
- **Rule-as-code:** source-controlling, reviewing, and testing detection rules.
- **TCO:** total cost across agents, network, storage, analytics, and staffing.
- **Retention tiers:** hot/warm/cold storage layers aligned with purpose.
- **SLO/error budget:** measurable objectives and allowable deviation.
- **On-call triage:** workflow for receiving and classifying alerts.
- **PSS/PSA/RBAC:** preventive layers distinct from detection.
- **JIT/break-glass:** time-bound, audited privileged access.
- **Blind spot:** asset or behavior group lacking reliable signals.
- **Defense in depth:** combining prevention, detection, and response.

## 56. Official References

Consult documentation matching **actual Kubernetes, kernel, CRI, sensor, and SIEM versions**, rather than assuming default metric names:

- Kubernetes — Auditing: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Debug Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Falco documentation: https://falco.org/docs/
- Tetragon documentation: https://tetragon.io/docs/
- Tracee documentation: https://aquasecurity.github.io/tracee/
- OpenTelemetry Collector: https://opentelemetry.io/docs/collector/
- OpenTelemetry Logs Data Model: https://opentelemetry.io/docs/specs/otel/logs/data-model/
- Prometheus Metric Types: https://prometheus.io/docs/concepts/metric_types/
- Prometheus Naming/Labels: https://prometheus.io/docs/practices/naming/
- MITRE ATT&CK Containers Matrix: https://attack.mitre.org/matrices/enterprise/containers/
- NIST SP 800-137 — Information Security Continuous Monitoring: https://csrc.nist.gov/pubs/sp/800/137/final

Metric names like `sensor_dropped_total`, rule IDs, fixture paths, cost factors, and SLO thresholds in this article **are illustrative assumptions only**. Always verify actual product schemas and testing evidence before production use.

## 57. Summary: Coverage Must Be Tested, Cost Must Be Measured

Reliable runtime monitoring is not a dashboard full of green checkmarks. It requires proving the chain **behavior → sensor → metadata → forwarder → rule → alert → responder** with test IDs, timestamps, and consistent measurement.

Ten principles to remember:

1. **Define coverage accurately:** sensor presence, event visibility, rule detection, alert delivery, and response are distinct layers.
2. **Select priority scenarios:** measure by risky behaviors and critical workload/node cohorts, not total rule counts.
3. **Maintain ground truth:** positive canaries, negative controls, deadlines, Pod UIDs, and test IDs.
4. **Use independent sources:** API audit for actors/requests; runtime sensors for processes/files; network and app context as needed.
5. **Never hide gaps:** unsupported, unknown, and sensor-down states differ from "no attacks."
6. **Measure quality and latency:** TP/FP/FN/TN, recall/precision, drops, and p95/p99 delivery.
7. **Calculate TCO:** agent CPU/RAM, network, SIEM ingest/index/retention, queries, analysts, and engineering.
8. **Optimize with guardrails:** dedupe/noise/cardinality/retention before sampling rare critical events.
9. **Protect sensors and data:** privileged trust boundaries, image signing, RBAC, redaction, auditing, and evidence lifecycle.
10. **Verify periodically:** run canaries after kernel/Kubernetes/CRI/CNI/SIEM upgrades and whenever new node pools appear.

**Core message:** "Sensor installed" is merely a deployment statement. "Detection verified" requires **reproducible tests, ground truth, cross-pipeline evidence, and auditable quality/latency/cost metrics**. Good operational cost is not the lowest spend at any price, but the level of spend that sustains critical detection capabilities without disrupting services or over-collecting sensitive data.
