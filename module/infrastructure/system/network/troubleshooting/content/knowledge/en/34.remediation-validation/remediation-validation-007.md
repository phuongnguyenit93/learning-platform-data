# Cleaning Up Temporary Diagnostic Configurations and Tools

## 1. Why Cleanup Is a Mandatory Step of Network Incident Response

An HTTP timeout incident has been diagnosed and resolved. During the investigation, the operations team enabled verbose reverse-proxy logging, started a `tcpdump` packet capture, opened a `kubectl port-forward`, added a firewall rule for test flows, deployed a privileged debug pod, and enabled TLS handshake logging in a canary JVM. All verification commands pass; the API now returns HTTP 200. Yet the incident is **not safely closed** while temporary artifacts remain active.

Leftover diagnostic changes can cause serious consequences:

- A temporary firewall or NetworkPolicy rule alters reachability and expands the attack surface.
- A route, DNS override, proxy setting, or traffic-control rule meant only for testing keeps affecting production traffic.
- Captures and verbose logs continue recording sensitive data while consuming CPU, memory, I/O, or disk.
- Debug pods, port-forwards, tunnels, JMX/JDWP ports, exporters, or agents leave extra access paths open.
- Manual edits are later overwritten by GitOps/controllers or create hard-to-spot configuration drift.
- Settings temporarily disabled during testing (offloading, TLS verification, firewall filters) are forgotten and become long-term risks.

**Diagnostic cleanup** does not mean "delete everything changed." It is the controlled process of **identifying, stopping, removing, or restoring exact approved temporary interventions**, while **preserving sufficient evidence**, **leaving permanent remediations intact**, and **verifying function, security, and performance post-cleanup**.

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a workflow from symptoms and blast radius through DNS, IP, routing, TCP, TLS, and HTTP; here, the focus is closing the diagnostic loop using observation/log/packet evidence rather than leaving unmonitored overrides or "cleaning up" via state-destroying commands.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **temporary configs, temporary processes/captures, debug workloads, elevated logging/tracing, evidence artifacts**, and **permanent fixes**.
2. Maintain a **diagnostic change ledger** recording owners, targets, timestamps, baseline states, cleanup methods, risks, and post-checks.
3. Distinguish **stop**, **remove**, **revert**, **expire**, **retain**, and **promote to permanent**; choose the right action per item.
4. Inspect state and safely clean up networking tools across Linux, Windows, Kubernetes, and cloud platforms within proper ownership.
5. Separate stopping packet captures from deleting evidence files; protect, redact, and apply retention policies.
6. Validate post-cleanup using matched tests, logs, metrics, traces, captures, and security posture checks.
7. Recognize when a "cleanup" step would actually break production, delete shared rules, or restore stale pre-fix state.
8. Write a handoff report listing evidence links, drift checks, item statuses, rollback plans, and incident closure criteria.

### 1.2. What Must Never Be Done by Default

> **Never run blanket delete/flush/reset commands to clean up.** `iptables -F`, `nft flush ruleset`, `conntrack -F`, `tc qdisc del dev ... root`, wiping all pktmon filters, deleting all debug pods, or restoring whole pre-incident snapshots can break healthy connections, destroy other teams' state, or undo the permanent fix.

Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, service `api.example.com`, and ID `INC-EXAMPLE-007` are documentation placeholders. Mutating commands shown here are **for identification and planning only**—never execute them on production without authorization, ownership verification, validation plans, and change approval.

## 2. Distinguishing Cleanup, Rollback, and Permanent Remediation

### 2.1. Three Concepts You Cannot Conflate

| Concept | Question | Example | Preconditions |
| --- | --- | --- | --- |
| **Temporary diagnostic cleanup** | What was added strictly to observe/test and is no longer needed? | Stop `tcpdump`, remove debug-only firewall rule | Exact owner, exact artifact, evidence saved |
| **Change rollback** | Which change caused negative side effects and needs controlled revert? | Revert listener config after failed canary | Change record, rollback target, measured outcome |
| **Permanent remediation** | Which approved change fixes the root cause long-term? | Fix routing, update CA trust, drain faulty backend per plan | Evidence, review, deploy/monitor/rollback |

A rule created **during investigation** may later be promoted into the permanent fix. Once ownership, approvals, versioning, and monitoring are established, it **leaves the removal list**. Conversely, a temporary debug port opening must never be "left in place for convenience" just because the system looks healthy.

### 2.2. Intervention Lifecycle

~~~text
Observed incident
      |
      v
Register planned diagnostic action
      |
      v
Capture baseline / owner / scope / expiry / rollback
      |
      v
Approve and apply targeted temporary action
      |
      v
Gather evidence / correlate symptoms
      |
      v
Stop new data collection; preserve relevant evidence
      |
      v
Decide per item: remove / revert / expire / retain-approved
      |
      v
Verify desired state + connectivity + security + resource usage
      |
      v
Audit, handoff and close incident
~~~

Not every item ends in `remove`. Some are **read-only probes** leaving no persistent state; some are **audit evidence** kept per retention; others are **permanent fixes** managed under standard configuration control.

### 2.3. Signs Cleanup Is Incomplete

1. Nobody remembers who enabled a diagnostic flag or where a PCAP is writing.
2. A `port-forward` or SSH tunnel keeps listening locally past the incident window.
3. A manual route/ACL lacks a change record or expiration.
4. Debug replicas/pods hold elevated service accounts or privileges untracked.
5. Unowned captures keep running, steadily filling disk.
6. High-cardinality metric labels or verbose Java TLS debug logs remain active.
7. Firewalls/NetworkPolicies remain broader than pre-investigation policies.
8. A permanent fix deployed, yet someone attempts to restore a "pre-incident snapshot" and reintroduces the original root cause.

## 3. Diagnostic Change Ledger: Know Exactly What You Are Cleaning Up

### 3.1. Minimum Ledger Schema

| Field | Meaning |
| --- | --- |
| `incident_id` / `change_id` | Links investigation and approval |
| `owner` / `operator` | Accountable owner and executor |
| `target` | Host, pod, container, interface, process, cloud resource |
| `scope` | Namespace/zone/env, source/dest IP/port, route |
| `action_added` | Exact rule, process, flag, capture, or config override created |
| `before_state_ref` | Saved baseline or manifest/config per access policy |
| `applied_at_utc` | When the intervention took effect |
| `reason` / `evidence_ref` | Question to answer, measurement outcome, and evidence link |
| `expiry_or_end_condition` | Time limit or exit criteria; never indefinite |
| `cleanup_method` | Stop/remove/revert **exact item**, never global reset |
| `risk_and_rollback` | Blast radius, dependencies, backups, recovery checks |
| `cleanup_status` | Pending / in-progress / verified / retained-approved / blocked |
| `verified_at_utc` | Timestamp and post-cleanup check result |

### 3.2. Filled Ledger Example

~~~text
incident: INC-EXAMPLE-007
entry: DIAG-04
owner: SRE/on-call + NetworkOps reviewer
target: staging-node-2 / namespace=diagnostics
scope: approved health GET to api.example.com:443
action: tcpdump -i eth0, snaplen=128, max_time=20s
baseline: no packet capture process for this incident
created_at_utc: 2026-12-08T03:00:00Z
evidence: restricted://incident/007/capture-04.pcap
expiry: stop by 03:00:30Z
cleanup: verify own PID/session stopped, move evidence to controlled storage
risk: CPU/IO, secrets in packet metadata, shared interface
validation: process absent, disk stabilized, app p95/error unchanged
status: VERIFIED

entry: DIAG-05
target: production gateway
action: firewall diagnostic allow rule (exact rule ID, handle)
baseline: captured named rule inventory and policy version
cleanup: PENDING until authorized owner confirms rule not promoted
status: BLOCKED (not safe to remove solely from stale snapshot)
~~~

This is hypothetical data. `restricted://...` illustrates an internal evidence vault, not a live tool URI. Without a rule ID/handle or baseline, **never guess and delete a rule** based solely on port number.

### 3.3. Classification by Purpose and Ownership

| Category | Examples | Typical End Action | Never Do |
| --- | --- | --- | --- |
| Read-only command | `ip route get`, `ss`, `dig` | Exit process, save needed output | "Roll back" config never altered |
| Capture session | `tcpdump`, `pktmon`, Wireshark, `netsh trace` | Stop exact session, flush/export, retain safely | Delete ETL/PCAP before analysis finishes |
| Verbose logging/tracing | JSSE debug, proxy debug, eBPF trace, JFR | Return to approved logging policy, check overhead | Disable required security/audit logging |
| Temporary network state | Route, firewall allow, `tc netem`, DNS override | Revert exact added entry via owner | Flush entire route/firewall/conntrack tables |
| Remote access/test tunnel | `kubectl port-forward`, SSH forwarding, debug listener | Close exact process/session, verify port unlistening | Kill all SSH/Java/port-forward processes |
| Ephemeral workload | Debug pod, container/agent, temporary Service | Delete exact incident-created resource per policy | Delete whole app pod to erase ephemeral metadata |
| Cloud controls | Temporary SG/NACL entry, NAT route, LB rule | Update via IaC/owner, reconcile desired state | Delete shared rules or undo permanent fix |
| Evidence | Packet dumps, logs, trace exports, before/after data | Retain, redact, ACL, enforce expiry | Leave public indefinitely or wipe audit trail |

### 3.4. Marking Timestamps and Status

An entry becomes `VERIFIED` only when **(1) the temporary state is inactive or formally promoted**, **(2) functional and security post-checks pass**, and **(3) evidence/cleanup records are logged**. A remove command returning exit code 0 is insufficient; verify the post-state on the exact target and, where applicable, in the control plane/controller.

## 4. Controlled Cleanup Plan

### 4.1. Priority Sequence

1. **Close investigation scope:** confirm evidence suffices for the current root cause/hypothesis and get incident owner sign-off to halt captures.
2. **Inventory temporary items:** processes, rules, pods, debug agents, env flags, files, cloud resources, and owners.
3. **Snapshot current state:** save read-only configs/IDs/handles/manifests with UTC timestamps safely and compare against current desired state.
4. **Resolve overlapping edits:** verify whether a temporary rule/route became part of the permanent fix or is used by another team.
5. **Prioritize closing high-risk exposure and collection:** debug listeners, tunnels, and sensitive payload/secret captures (with approval).
6. **Clean up each item reversibly:** exact ID/PID/resource, respecting maintenance/change windows.
7. **Verify immediately per item:** state, connectivity, policy, counters, logs; on failure, execute rollback rather than guessing.
8. **Secure evidence properly:** move to controlled storage, redact, set ACLs and expiry; preserve forensic chain.
9. **Reconcile desired state and check drift:** ensure GitOps/IaC/config managers neither recreate debug items nor undo remediation.
10. **Hand off:** summarize verified, retained-approved, deferred, and blocked entries with owners and deadlines.

### 4.2. Distinguishing "Pre-Test Baseline" from "Current Desired State"

~~~text
T0: approved configuration = A
T1: incident; add diagnostic override X -> A + X
T2: deploy permanent remediation R -> A + X + R
T3: proper cleanup -> A + R

WRONG: restore full T0 snapshot -> A
       (accidentally deletes R, reintroducing the old fault)
~~~

A `before` snapshot is historical evidence, **not** automatically the state to restore after approved changes occurred. When controllers/IaC updated desired state during the incident, compare against the latest revision with the owner and remove only diagnostic X.

### 4.3. Stop Conditions and Blockers

**Halt cleanup** whenever: ownership is unclear; a rule's purpose is unverified; no restore path exists; removal scope exceeds your assigned item; state diverges from baseline for unknown reasons; production is mid-failover; capture evidence hasn't been secured; or security validation is uncertain.

Example proper status report: "DIAG-05 BLOCKED: rule was edited by another change and cannot be safely removed by old handle; NetworkOps is verifying owner/desired state to provide an exact update." That is **controlled caution**, not diagnostic failure.

### 4.4. Check All Recovery Goals

Do not stop at "API returns 200." Post-cleanup validation covers: **functionality** (DNS/TCP/TLS/HTTP), **security** (ACLs/ports/identities), **performance** (latency/errors/CPU/disk), **observability** (baseline logs/traces/metrics intact), and **drift/convergence** (config persisted, controllers do not re-inject debug state).

## 5. Cleaning Up Packet Captures and Traces: Stop Safely, Preserve Proof

### 5.1. Linux `tcpdump`: Controlled Termination

If the PID of **the exact incident capture** was logged at start:

1. Verify PID, command line, start time, user, interface/filter, and output file match the ledger.
2. If running in a dedicated terminal, send **Ctrl+C/SIGINT** so it flushes and prints capture stats. Never kill unrelated processes sharing the binary name.
3. Wait for exit, confirm PCAP flush, and log packets captured/received/dropped by kernel per OS semantics.
4. Check file presence, non-zero size, timestamps, and permissions; compute hashes if required by evidence policy.
5. Copy/move evidence to ACL-protected storage with retention/quotas; verify destination before handling the temp file.
6. Confirm no incident capture process remains and filesystem/counters stabilize.

**Read-only** verification steps:

~~~bash
# PID is illustrative; substitute the exact PID from your ledger.
ps -p 12345 -o pid,ppid,user,lstart,args

# Subject to permissions and OS; never assume output is complete.
ss -tunap

# If authorized to read the evidence file:
ls -l -- /var/tmp/incident-007.pcap
sha256sum -- /var/tmp/incident-007.pcap
~~~

`kill -9` or `pkill -f tcpdump` are not default cleanup methods: SIGKILL prevents normal flushing/closing, and `pkill -f` can kill another team's capture. If signaling is unavoidable, verify **the PID is still the original process** (guarding against PID reuse), permissions, state, and owner. Log actual signal/exit status rather than assuming clean shutdown without checking the file.

### 5.2. Captures Wrapped in `timeout` Still Need Verification

A capture wrapped in `timeout 20s tcpdump ...` normally exits on deadline, yet child processes might linger or files might remain incomplete. `timeout` sends SIGTERM and returns a timeout code; container/network namespaces and shell wrappers complicate lifecycles. Always inspect the process and output file rather than trusting exit codes alone.

### 5.3. `dumpcap`, Wireshark, and Ring Buffers

Wireshark GUI uses `dumpcap` underneath. Close only the exact verified GUI/session; multiple users may run independent captures on shared hosts. If ring buffers (rotating files) were used, check **all relevant segments**, ordering, and time windows. When disk fills up, stop the capture first and handle files per retention/forensics rather than blindly deleting unanalyzed segments.

### 5.4. Windows `pktmon`: Captures, ETLs, and Filters Are Separate Objects

On modern Windows, `pktmon` persists filter configs and exports ETLs. Flags vary across Windows builds; check local help on the target host:

~~~powershell
pktmon help
pktmon help stop
pktmon help filter
pktmon filter list
pktmon list
~~~

Distinguish clearly:

- **Active capture session:** may need `pktmon stop` to halt *this incident's session*; verify first whether another session/owner is actively tracing.
- **Filters:** persist independently of capture sessions. `pktmon filter remove` on some builds clears multiple or all filters; never run blindly if other owners have filters.
- **ETL:** evidence files stay on disk after `stop`. Never delete raw ETLs before confirming exports/text/PCAPNG and metadata are archived.
- **Converted PCAPNG:** may drop component/drop-reason metadata preserved in ETL; keep the ETL per retention when investigating Windows stack drops.

If filter/session ownership is unknown, stop at a read-only inventory and ask the owner. Never assume every entry in `pktmon filter list` is leftover clutter and wipe all of them.

### 5.5. Windows `netsh trace`, ETW, and Event Providers

Inspect state, syntax, and scope using the host's own command help:

~~~powershell
netsh trace help
netsh trace show status
Get-Date -Format o
~~~

`netsh trace stop` halts tracing per tool behavior; run only when the session belongs to the incident and stopping is coordinated. ETL/CAB outputs and logs can expose hostnames/IPs/session metadata. ETW providers enabled by other tools/agents belong to their owners; **never disable system-wide providers** just because one investigation ended.

### 5.6. Captures Inside Containers, Pods, or Namespaces

A `tcpdump` started via `kubectl exec` can keep running after terminal disconnect depending on how it launched. Check processes in the exact container/PID namespace and verify output files in container or persistent volumes, recording storage paths. For sidecar/debug-pod captures, cleanup handles **workload/sidecar ownership** instead of merely killing host PIDs. Never delete an application pod just to remove a PCAP file.

### 5.7. Stopping the Capture Does Not Eliminate Data-at-Rest Risk

PCAP/ETL files hold DNS names, TLS SNI, internal cleartext HTTP, cookies, auth headers, IP topology, and payloads. **Stopping capture** ends ongoing collection, **not** data-at-rest exposure. Follow retention policy: what to store, who may access it, required redaction, encryption/ACLs, and legal holds; never delete files prematurely before retention expiry.

## 6. Cleaning Up Processes, Tunnels, Debug Ports, and Session Tools

### 6.1. Separating Read-Only Sessions from Risky Listeners

| Tool | Potential Leftover State | Safe Inspection | Owner-Approved Termination |
| --- | --- | --- | --- |
| `kubectl port-forward` | Local TCP listener → pod/service | Process args/PID, local listen port, incident history | Ctrl+C / stop exact port-forward session |
| `ssh -L` / `ssh -R` / SOCKS tunnel | Local or remote listener, SSH session | Process args/ports; SSH server logs if permitted | Close exact SSH session / control socket |
| `nc -l` / `socat` | Debug listener, relay | `ss -ltnp`, process identity | Stop exact PID/session |
| `grpcurl`, `curl`, `dig` | Usually exit immediately; watch loop scripts | PID/script owner, scheduled jobs | Stop lingering loop or scheduled task |
| Local debug proxy | Port/listener, env proxy override | `ss`/`Get-NetTCPConnection` and config | Stop exact service/process and revert override |
| Java JDWP/JMX debug | JVM debug interface or startup flag | JVM command line/service config/listening socket | Change-approved shutdown/restart/flag removal |

**Note:** binding only `127.0.0.1` still adds risk if other local users can reach loopback or the tunnel bridges into sensitive networks. For `kubectl port-forward`, bind addresses depend on CLI options; never assume localhost without reading the command.

### 6.2. Linux: Identifying Exact PIDs and Sockets

~~~bash
# Read-only; may require privileges to view other users' processes.
ss -ltnp
ss -ltunp
ps -eo pid,ppid,user,lstart,args

# Scoped to a known incident PID:
ps -p 12345 -o pid,ppid,user,lstart,args
~~~

On multi-user hosts, `ps -eo ...` can expose tokens or private URLs in args; inspect strictly as needed and **never paste raw output into tickets**. Verify PID, parent, and start time against PID reuse; if supervised by systemd or a scheduler, manually killing a PID may trigger an immediate restart.

### 6.3. Windows: Listeners and Process Identity

~~~powershell
# Read-only; match ports/PIDs from the ledger, never kill by process name.
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

Get-Process -Id 1234 |
  Select-Object Id, ProcessName, Path, StartTime
~~~

`Get-NetTCPConnection` omits some kernel endpoints and UDP pseudo-flows; check `Get-NetUDPEndpoint` for UDP listeners. When closing debug processes, verify the **temporary process** no longer binds the local/remote port while leaving production listeners sharing that binary name untouched.

### 6.4. `kubectl port-forward`: Stopping Is Not Deleting a Kubernetes Resource

Port-forward typically runs as a **process on the operator's machine** proxying through the cluster API—not a cluster Service needing deletion. After stopping the exact session, confirm the local port closed and no SSH/control forwarding persists. If launched via CI, tmux/screen, or scheduled jobs, stop/remove **the launcher** so it won't respawn. `kubectl get pods` alone never proves a port-forward stopped.

### 6.5. JVM Debug Channels

Startup flags like `-agentlib:jdwp=transport=dt_socket,...` expose debuggers; remote JMX carries auth/TLS policies. When enabled temporarily via deployment/service configs, removing the flag typically requires a **deploy or restart**, risking outages and requiring connection draining. Never kill a production JVM just to "clean up debug." Check runtime args, open listeners, bind addresses, security, and owners; schedule a change-approved rolling update with capacity.

### 6.6. Debug Tunnels Can Open Listeners Remotely

SSH remote forwarding (`-R`) or reverse tunnels open listeners on the remote host, invisible in local client `ss`. Inspect tunnel configs and remote endpoint state/owners. Never kill all SSH sessions on a bastion to "clear tunnels"; rely on session IDs and audit logs.

## 7. Cleaning Up Debug Workloads in Kubernetes

### 7.1. Commonly Left-Over Objects

- Debug pods running `curl`, `netshoot`, `tcpdump`, or privileged containers.
- `kubectl debug` ephemeral containers attached to existing pods.
- Pod copies created by debugging (e.g., `--copy-to`).
- Temporary Services, port-forward launchers, ConfigMaps, Secrets, or ServiceAccounts.
- Temporary RBAC bindings, Pod Security exemptions, or debug NetworkPolicies.
- Instrumentation/debug sidecars added to manifests or mutating webhooks.

Never assume objects named `debug` are temporary; they may belong to another team's standard operations or monitoring. Verify owners, labels, annotations, and change records.

### 7.2. Checking Namespaces and Ownership Properly

~~~bash
# Read-only; substitute real namespaces/labels from your ledger.
kubectl get pods -n diagnostics -o wide
kubectl get pods -n diagnostics -l incident-id=INC-EXAMPLE-007 -o wide
kubectl describe pod -n diagnostics diag-pod-1
kubectl get networkpolicy -n diagnostics
kubectl get rolebinding -n diagnostics
~~~

Never bulk-delete pods matching broad labels like `app=debug`. Before deleting approved temporary resources, confirm **namespace + name + UID/ownerReferences/creation timestamp** plus impacts on volumes, service endpoints, and dependencies. Names get reused across recreations, making name-only deletion dangerous.

### 7.3. Ephemeral Containers Differ from Standalone Debug Pods

Kubernetes ephemeral containers are injected into **an existing pod's spec** and normally **cannot be removed individually from that pod**. Once the debug process exits, the entry stays in the pod object; do not delete/restart healthy production pods just to "tidy the spec" after an incident. Record the entry as **residual metadata, no active debug process**, check security compliance, and let it clear naturally during pod lifecycle or an approved rollout.

Conversely, a debug **copy** pod (serving no production traffic) has an independent lifecycle; its owner can delete that exact resource once evidence is safely exported. Keep the two cases distinct.

### 7.4. Temporary NetworkPolicies, ServiceAccounts, and Privileges

Adding a permissive allow-all NetworkPolicy or broad RBAC rolebinding during triage creates **high security risk**. Cleanup requires security/platform owner approval against the latest manifest/change record and desired state. Check **effective policies** on target namespaces/pods rather than merely confirming a YAML file left a repo. Because policies combine additively, deleting one allow policy may or may not change effective access depending on remaining policies.

### 7.5. Controllers and GitOps Recreate Manual Deletes

If a debug sidecar or rule sits in Helm values, Kustomize overlays, GitOps repos, or operator CRDs, deleting the live pod/rule manually is **futile**: controllers reconcile it back. Remove the override in the approved source of truth. Never disable controllers/GitOps to preserve manual edits; observe at least one reconciliation cycle post-cleanup to confirm no drift returns.

### 7.6. Cleanup Does Not Mean Deleting Container Logs

Container logs/traces from the incident are retention-governed evidence. Deleting a debug pod wipes logs or PCAPs stored in its ephemeral filesystem; export/copy them **first** within permissions. Never upload raw dumps holding tokens to shared buckets, and never leave a pod running indefinitely "just to keep the file."

## 8. Cleaning Up Logging, Tracing, Profilers, and Extended Instrumentation

### 8.1. Temporary Verbosity Alters Performance

Bumping HTTP access logs, proxy upstream debug, DNS query logs, TLS handshake debug, JVM GC/JSSE logging, OpenTelemetry sampling, or per-packet event logging adds I/O/CPU load, cardinality, disk pressure, and data-exposure risk. Post-incident, compare **current logging levels** against the **approved baseline** instead of blindly setting everything to `ERROR` or silencing audit/access logs.

### 8.2. Configuration Variables to Track

| Layer | Temporary Diagnostic State | End-of-Incident Action |
| --- | --- | --- |
| Java/JSSE | `-Djavax.net.debug=ssl,handshake` | Remove flag in approved config; controlled rollout |
| Java JFR | Recording session, disk dump, continuous profile | Stop exact recording ID via owner; retain JFR artifact per policy |
| OpenTelemetry | High sampling, extra span processors/exporters | Restore approved sampling/exporter config; watch queues/drops |
| NGINX/Envoy/HAProxy | Access/error debug, extra per-request headers | Lower only debug verbosity; keep production security/audit logs |
| Linux network | eBPF/bpftrace/kprobe, per-packet tracing | Detach exact program/link; clean incident-owned pinned objects |
| Windows | ETW/netsh/pktmon diagnostics | Stop exact session, clean owned filters, keep needed ETL |
| Database/backend | Slow query trace, request payload debug | Restore policy, protect sensitive log contents |

### 8.3. Avoid Printing Secrets When Inspecting JVMs

~~~bash
# Only with authorization, tool availability, and exact PID; output may be sensitive.
jcmd 1234 VM.version
jcmd 1234 VM.flags
jcmd 1234 JFR.check
~~~

`jcmd 1234 VM.command_line` and `VM.system_properties` can leak tokens, passwords, or keystore paths; never paste verbatim. `JFR.check` lists active recordings on compatible JVMs; stop only the exact ID/name per `jcmd help JFR.stop` on the target JDK with approval. Never issue ambiguous `JFR.stop` calls that halt another monitoring team's recording, and never assume every JVM/JDK exposes JFR or `jcmd`.

### 8.4. eBPF / `bpftrace` and Kernel Hooks

An eBPF diagnostic can persist as a running trace session, BPF link attachment, pinned map/program under bpffs, TC/XDP hook, or agent-managed instrumentation. Exiting `bpftrace` usually detaches its probes, whereas pinned objects and service-managed programs follow separate lifecycles.

~~~bash
# Read-only; requires appropriate capabilities on many kernels.
bpftool prog show
bpftool link show
bpftool net show
tc filter show dev eth0 ingress
~~~

Never delete all BPF programs/maps: Kubernetes dataplanes (Cilium, Calico eBPF), observability agents, and security filters rely on them. Clean up strictly by **diagnostic link/program ID + pin path + owner + attach point**; detaching dataplane components breaks live traffic.

### 8.5. High-Cardinality Metric Labels and Elevated Sampling

If diagnostics added `request_id`, `trace_id`, or raw URLs as Prometheus labels, cardinality can explode. Restore approved instrumentation schemas and inspect TTL/retention and ingestion backlogs; **never run admin time-series deletion commands** as a first reflex, which risks wiping valid historical data or evidence. Lowering sampling alone won't clear backlogs immediately or stop controllers from re-enabling overrides.

### 8.6. Confirm Logging and Tracing Returned to Baseline

Check log lines/s, bytes/s, collector queue depths, dropped spans/logs, CPU, memory, disk growth, active JFR/ETW sessions, and enabled providers on the exact instance/zone. If error rates or latencies shift as debug turns off, distinguish **observer overhead** from prior network faults. Keep baseline monitoring active to verify ongoing remediation.

## 9. Linux: Cleaning Up Temporary Routes, DNS, Firewalls, `tc`, and Kernel Tuning

### 9.1. Classifying Host-Level State

| Component | Common Temporary State | Read-Only Comparison | Risk of Broad Deletion |
| --- | --- | --- | --- |
| Routes | Static host route, multipath override, policy route | `ip route show table all`, `ip rule show` | Drops return paths / default routes |
| DNS | `/etc/hosts`, resolver config, DNS stub override | `getent`, `resolvectl status` (if present), config files | Breaks service discovery / DNS policy |
| Firewall | `iptables`/`nftables` accept/drop/mark/redirect | `iptables -S`, `nft -a list ruleset` | Strips security controls and NAT |
| Network impairment | `tc netem` delay/loss, qdiscs/filters | `tc qdisc show`, `tc filter show` | Deletes production QoS/shaping |
| Sysctl | `tcp_*`, `ip_forward`, conntrack tuning | `sysctl -n <key>`, config file owners | Alters host-wide kernel behavior |
| NIC offload | GRO/GSO/TSO/checksum settings | `ethtool -k` (if supported) | Hurts throughput/CPU across flows |
| Virtual/tunnel | veth, netns, VXLAN/WireGuard debug | `ip link show`, `ip netns list` | Breaks other containers/dataplanes |
| Local proxy vars | `HTTP_PROXY`, `NO_PROXY`, app env | Source-of-truth config/process env | Shifts egress/TLS paths |

Minimal images may omit some tools. Read-only inspection requires the **exact namespace and permissions**. Host-level views often differ from a Pod/container's network namespace.

### 9.2. Routes: Never Delete Default Routes by Guesswork

~~~bash
# Current state; do not modify routes.
ip -br address
ip route show table all
ip -6 route show table all
ip rule show
ip route get 198.51.100.20
~~~

If diagnostics added a host route to an example IP, note the exact prefix, `via`, `dev`, `metric`, `table`, and owner. Confirm whether apps rely on it for permanent remediation, whether policy rules reference it, and whether controllers/VPN clients manage it. Never run `ip route flush table main` or replace default gateways to "reset." On ECMP, removing one next hop rehashes active flows; coordinate with the network owner and check remaining capacity.

### 9.3. DNS: Temporary Files vs. System-Managed Resolvers

~~~bash
# Read-only commands; file is often managed by systemd-resolved or K8s.
cat /etc/resolv.conf
getent ahosts api.example.com
ip route get 198.51.100.20

# If using systemd-resolved:
resolvectl status
~~~

`/etc/resolv.conf` is often a symlink managed by NetworkManager, `systemd-resolved`, DHCP, or Kubernetes. Never overwrite the entire file from an old snapshot—you risk wiping active nameservers or search domains. If a line was added to `/etc/hosts`, verify the **exact line, duplicates, and file ownership**, restore via approved config management/review, and verify DNS from the **exact process/namespace** accounting for caches. Never assume host `dig` proves Java `InetAddress` caches refreshed.

### 9.4. Firewalls: Never Clean Up `iptables` or `nftables` with Flush

~~~bash
# Read-only; exact namespace and permissions
iptables -S
iptables -t nat -S
ip6tables -S
nft -a list ruleset
~~~

Rules may sit inside chains managed by kube-proxy, container runtimes, firewall managers, service meshes, or security agents. Removing a diagnostic rule requires its **exact family, table, chain, handle, match criteria, owner, and timestamp**, executed through its managing layer. In `nftables`, handles shift after reloads—re-read rulesets rather than using yesterday's handle. In `iptables`, deleting by line number races if rule order shifts. Check current desired state and change records before acting.

**Avoid:** `iptables -F`, `iptables -t nat -F`, `nft flush ruleset`, or deleting default chains. Those sever SSH/VPN, expose ports, break NAT/Kubernetes networking, or blind security monitoring. When firewall front ends (`firewalld`, UFW, cloud agents) manage rules, editing backend tables directly causes overwrites or state corruption.

### 9.5. `tc netem` and Qdiscs: Never Assume the Root Qdisc Is Temporary

~~~bash
# Read-only inspection:
tc qdisc show dev eth0
tc class show dev eth0
tc filter show dev eth0 ingress
tc filter show dev eth0 egress
~~~

`tc netem delay/loss` simulates packet loss, yet the existing root qdisc may run production QoS, `fq_codel`, `cake`, shaping, or dataplane enforcement. `tc qdisc del dev eth0 root` wipes the entire root tree and hits production traffic. Cleanup requires the exact **parent, handle, qdisc type, filter/action IDs, and desired state**, often restored via config/IaC rather than raw deletes. In emulation labs, save the full qdisc tree pre-test for clean restoration.

### 9.6. Sysctl and Ethtool: Old Values May No Longer Be Desired

~~~bash
# Inspect examples only; do not modify:
sysctl net.ipv4.ip_forward
sysctl net.ipv4.tcp_timestamps
ethtool -k eth0
~~~

Temporary tweaks to `rp_filter`, TCP backlogs, keepalives, conntrack timeouts, or NIC offloads affect the whole host. Record before/after per interface/namespace, config management ownership, and runtime vs. persistent state. Entries in `/etc/sysctl.d/*.conf` survive reboots; resetting only runtime values leaves persistent overrides active next boot. Conversely, deleting files owned by monitoring or security agents breaks baseline tooling.

### 9.7. Network Namespaces, Virtual Interfaces, and Container Runtimes

A debug netns may own veth pairs/routes/rules, or belong to a live pod/VM. `ip netns list` omits anonymous process/container namespaces; deleting an active one breaks live traffic. Never run `ip netns delete` or `ip link delete` on eye-catching `diag-*` names without owner/process/namespace ID proof.

### 9.8. Proxy Environment Variables and Shell Profiles

Exporting `HTTPS_PROXY` or `NO_PROXY` in an interactive debug shell usually disappears on logout. Editing systemd units, deployment envs, Windows machine envs, profile scripts, or app configs persists and requires controlled reversion. **Never dump full environments** into tickets where bearer tokens, client secrets, or passwords may sit; inspect only redacted variable names/values against the source of truth.

## 10. Windows: Firewalls, Routes, DNS, Proxies, and Event Tracing

### 10.1. Read-Only PowerShell Baseline Comparison

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress
Get-DnsClientCache
Get-NetFirewallProfile
Get-NetFirewallRule |
  Select-Object Name, DisplayName, Enabled, Direction, Action
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
netsh winhttp show proxy
~~~

A rule named `Temporary-Allow-443` alone does not prove incident ownership; verify `Name` (more stable than `DisplayName`), policy store, GPO ownership, program/port/source subnets, and creation/change records. `Get-NetFirewallRule` omits address/port filters by default; pair with `Get-NetFirewallPortFilter`, `Get-NetFirewallAddressFilter`, and effective policy views per permissions.

### 10.2. Effective State Differs from Local Config Sources

Windows Firewall rules come from local policies, Group Policy, MDM, EDR/security agents, or cloud policies. GPO/EDR can override local rules, so deleting a local rule may leave effective access unchanged; conversely, quiet firewall logs do not rule out WFP callout drops. Clean up through the exact owner/source and verify both effective policy and traffic.

### 10.3. Routes and DNS

Windows routes live across ActiveStore, PersistentStore, VPN clients, and DHCP. Never run `route -f`, stack resets, or `netsh winsock reset` to "tidy up"—they disrupt all connections and often require reboots. For DNS overrides, separate hosts files, interface DNS servers, NRPT policies, VPN DNS, and caches. `Clear-DnsClientCache` mutates cache state; it is not a default cleanup step for hosts-file tests and can erase incident evidence. Verify resolver behavior via `Resolve-DnsName` and app checks under the exact user/process.

### 10.4. WinHTTP Proxy Differs from Browser/Java Proxies

`netsh winhttp show proxy` shows only WinHTTP settings, not all apps. Browser/PAC, Java `ProxySelector`, .NET `HttpClient`, env vars, and app configs differ. If an operator enabled a temporary WinHTTP proxy, verify **that exact change** and owner before reverting—never set all proxies to direct by default. Confirm the target app continues using its authorized egress path afterward.

### 10.5. Event Logs and Session Auditing

Windows System/Security/Application logs follow retention and audit policies. Never wipe event logs to reclaim disk post-debug, which violates forensic/security retention. If diagnostics enabled an ETW provider or Schannel debug logging, restore the exact provider level/session via the owner and verify event rates return to baseline without disabling core System/Security logging.

### 10.6. Windows Process Cleanup Must Never Match Broad Names

`Stop-Process -Name java`, `taskkill /IM java.exe /F`, or killing all `powershell.exe` disrupts production. Terminate only processes verified by PID, start time, command line, owner, and service/scheduler using graceful shutdown. Service managers may restart stopped processes unless unit/task definitions update too. Removing JVM debug listeners requires planned deployment/draining, never hot-killing the JVM.

## 11. Cloud and Load Balancers: Clean Up via Managed Desired State

### 11.1. Objects Commonly Left Behind Post-Incident

- Temporary Security Group/firewall rules for source subnets, jump hosts, or diagnostic services.
- Network ACLs, route table entries, policy-based routes, or NAT egress overrides.
- Temporary LB listeners, target groups, health checks, canary header rules, or sticky policies.
- Cloud traffic mirroring sessions, verbose flow logs, or packet broker/tap subscriptions.
- DNS overrides, CDN rules, proxy bypasses, or health check exceptions.
- Debug VMs, bastion tunnels, credential/role bindings, or temporary service identities.

No "universal cloud cleanup command" exists. APIs and semantics vary by provider, account/project, region, owner, and IaC version; inventory via authorized provider consoles/APIs, deployment histories, and desired-state repos.

### 11.2. Checking Authority and Blast Radius

| Item | Pre-Revert Check | Post-Cleanup Verification |
| --- | --- | --- |
| SG/NACL rule | Rule ID, ports, CIDR, owner, attached resources, baseline | Effective allowed/denied paths and deny logs |
| Route/NAT gateway | Route table association, subnet/AZ, NAT public IP, session state | Egress success, source IP/port mapping, return path |
| LB listener/target group | Healthy endpoints, weights, rule priorities, sessions, canary | Per-backend 5xx, latency, request IDs, capacity |
| DNS/CDN override | TTL, provider record version, client caches, auth/zone | Selected A/AAAA IPs, TLS/HTTP responses across zones |
| Traffic mirror | Source interfaces, mirror session ID, capture destination | Mirror session absent, pipeline stopped, artifacts secured |
| IAM/access grant | Temporary principal/role, expiry, affected automation | Authorization checks, audit trail, zero lingering privileges |

### 11.3. Never Delete an Edit That Became Permanent Remediation

Suppose backend B failed and NetworkOps formally drained B via an approved LB change. If someone also tagged B "debug" early on, cleanup must **not** blindly restore pre-incident target-group membership, which would re-inject broken B into rotation. Separate **debug traffic-steering rules** (removable) from **remediation drain/health policies** (keep).

### 11.4. IaC/GitOps Reconciliation and Temporary Overrides

~~~text
Approved IaC version N      : desired state A
Temporary manual override X : observed state A+X
Approved fix commit N+1     : desired state A+R
Cleanup should converge to  : A+R (not A, not A+X+R)
~~~

When controllers receive new state, reconciliation takes minutes; checking once right after deletion misses re-creation. Log commit/change IDs, effective resource versions, reconciliation status, and alerts if temporary objects reappear. If a diagnostic overlay lives in Git, remove it via code review rather than clicking delete in the console.

### 11.5. Concurrent Changes

During long incidents, multiple teams may edit the same SG, NAT, or LB. Before reverting a field, inspect resource versions, ETags, and change histories so you do not overwrite another team's work. "Re-importing the whole pre-T0 snapshot" causes **lost updates**. Without stable IDs or an authoritative desired state, pause and coordinate with the owner instead of guessing.

## 12. Diagnostic Data Cleanup: Keep Evidence, Eliminate Exposure

### 12.1. Four Distinct Artifact Groups

| Artifact | Potential Contents | End-of-Incident Action |
| --- | --- | --- |
| Raw PCAP/ETL/JFR | Hostnames, IPs, metadata, payloads, cert details | Restricted evidence store, enforce retention/ACLs |
| Parsed logs/trace exports | Request IDs, routes, user/session metadata, errors | Redact, index appropriately, apply retention |
| Working copies/temp outputs | Duplicate captures, console dumps, downloads | Confirm needed originals stored, dispose per policy |
| Derived incident report | Summaries, metrics, causal graphs, references | Keep with change/incident record, zero embedded secrets |

Never delete raw evidence merely because you wrote a PCAP summary: later review may need drop reasons, original timestamps, snaplen, TLS metadata, or hash checks. Conversely, never leave working copies lying around indefinitely—they expand leak risk.

### 12.2. Proper Evidence Transfer Sequence

1. Stop **the exact capture session** and let files flush.
2. Record file path, host/container, timestamp, owner, capture command/filter, clock offset, and tool version.
3. Enforce restricted storage ACLs from the start; never stage raw payloads in public/shared folders.
4. Verify file presence, size, and metadata; compute cryptographic hashes if audit requires.
5. Copy/move to the ACL-protected incident evidence repo with retention, and verify destination integrity.
6. Only after verifying stored copies and checking for legal holds, dispose of working copies per policy.
7. Update ledger: `capture_stopped`, `artifact_verified`, `destination` (no secret URLs), and `retention_owner`.

### 12.3. Hashing Evidence Files

Linux:

~~~bash
# Read-only; only on files you are authorized to access.
sha256sum -- /var/tmp/incident-007.pcap
stat -- /var/tmp/incident-007.pcap
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "C:\Diagnostics\incident-007.etl"
Get-Item -LiteralPath "C:\Diagnostics\incident-007.etl" |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Hashes verify **identical file bytes** across copies; they do not prove the capture used the right interface or missed zero packets. Converting ETL→PCAPNG or redacting changes hashes—maintain separate hashes and provenance for raw and derived artifacts.

### 12.4. Chain of Custody for Sensitive Incident Data

Log who created the file, where/when, its hash, who accessed/copied it, transformations applied, parser versions, storage location, and retention expiry. Before sharing externally with vendors, verify authorization, NDAs/contracts, and strip credentials/PII. Never paste raw payloads or headers into emails, chat, or unrestricted tickets.

### 12.5. Deleting Temp Files Does Not Guarantee Media Erasure

`rm` or `Remove-Item` unlinks directory entries without guaranteeing secure erasure across SSD wear-leveling, copy-on-write filesystems, snapshots, or cloud object versioning. For highly sensitive data, follow storage/security deletion policies, key destruction, and legal holds; never claim data is "securely destroyed" merely because delete exited 0.

### 12.6. Do Not Leave Credentials in Diagnostic Scripts

Debug scripts can leave tokens in command lines, shell histories, env vars, packet payloads, proxy logs, or temp files. Inspect authorized locations, redact, and rotate credentials via the security owner upon real exposure. Never dump full `env` or `Get-ChildItem Env:` into reports to "prove cleanup."

### 12.7. State Snapshots and Artifact Versioning

Save `before`, `during`, and `after` config snapshots when authorized, classifying them carefully since raw outputs expose IPs, firewall policies, and security group IDs. Never leave `rules.before` in home directories or public repos. The `after` snapshot must reflect the **new desired state** (including remediation R), not necessarily byte-for-byte `before`.

## 13. Post-Cleanup Validation: Right Layer, Right Path, Right Risks

### 13.1. Five Mandatory Check Categories

| Category | Post-Cleanup Question | Evidence Source |
| --- | --- | --- |
| **Functionality** | Do DNS, routing, TCP, TLS, HTTP/gRPC still pass on production paths? | Client/app probes, request/trace IDs, logs |
| **Security** | Are debug ports, temporary allows, temp credentials/roles, and tunnels closed? | Firewall policies, listening ports, IAM audits |
| **Performance** | Are latency, error rates, CPU, memory, disk, and queues within acceptable bounds? | Metric time series, controlled comparisons |
| **Observability** | Are standard monitoring/audits intact while debug verbosity dropped? | Log rates, trace sampling, alerts, collector metrics |
| **Desired state** | Do controllers/IaC avoid recreating temp items and keep remediation active? | GitOps status, config versions, effective state |

One HTTP 200 checks one endpoint at one instant. After removing a temporary allow rule, verify the exact affected production path (from the real client/zone) plus authorized security-negative tests. After disabling verbose logging, confirm log volume fell while standard audit/alert events continue flowing.

### 13.2. Verifying DNS/IP/Routing at the Right Vantage

~~~bash
# Read-only; run inside the exact authorized namespace/host.
date -u +%FT%TZ
getent ahosts api.example.com
ip route get 198.51.100.20
ss -tnp 'dport = :443'
~~~

`getent`/`ip route get` can differ from an application's resolver cache or socket routing; if production clients use proxies or HTTP/2 connection reuse, verify live app logs/metrics from the real process. If DNS returns multiple A/AAAA records, log the actual selected IP and IP family rather than only a post-incident `dig`.

### 13.3. TCP/TLS/HTTP: Low-Layer Checks Never Certify High-Layer Health

~~~bash
# Example owner-approved read-only health GET.
curl --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

# When checking TLS cert/SNI against an authorized endpoint:
openssl s_client -connect 198.51.100.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com
~~~

`curl` does not fail its exit code on HTTP 503 by default; inspect HTTP code, exit status, and timings together. `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from transfer start**, not additive stage durations. `openssl s_client` uses its own TLS policy/trust options and does not replace Java JSSE truststores or backend mTLS. Never use `curl -k`, skip hostname checks, or override production proxy routes to force green tests.

### 13.4. When Remediation Touches gRPC / HTTP/2 / QUIC

An HTTP/1.1 `GET /health` 200 does not verify gRPC over HTTP/2 or HTTP/3/QUIC. For gRPC, test an authorized health service/method preserving authority/SNI, auth, deadlines, and transport stack, reading client/server gRPC statuses and traces. For QUIC, confirm negotiated protocol and UDP path/connection state rather than using TCP probes.

### 13.5. Controlled Before/After Cleanup Comparison

~~~text
T0 before cleanup:
  source=pod-A / zone-1 / same client library
  target=api.example.com:443 / selected IP / protocol=HTTP2
  method=GET /health (approved)
  status=200; p95=120ms; error-rate=0.2% [5m]
  debug tracing=ON; debug listener=127.0.0.1:5005

T1 after cleanup:
  source=pod-A / zone-1 / same client library
  target=api.example.com:443 / selected IP / protocol=HTTP2
  method=GET /health (approved)
  status=200; p95=117ms; error-rate=0.2% [5m]
  debug tracing=OFF; debug listener=absent

Quality:
  compare same traffic volume, scrape coverage, clock/time windows
  verify security rule absent and permanent fix remains
~~~

Illustrative only, not real metrics. If deployment, traffic load, or zones shifted between T0 and T1, never claim "cleanup improved p95" from two isolated numbers. Compute histogram p95s across the combined population rather than averaging per-pod p95s.

### 13.6. Security Validation Includes Authorized Negative Tests

After removing a temporary allow rule or debug port, confirm two things: **positive tests** show required flows still pass, and **negative tests** show temporary paths are denied again. Run negative tests strictly from security-authorized clients/namespaces/identities targeting exact endpoints/ports with strict rate limits—never network-wide port scans. Seeing a connection refused or time out alone does not prove firewall denial; listeners, routes, or filters could explain it.

### 13.7. Comparing Against SLOs and Soak Windows

Immediate post-cleanup passes can miss faults appearing after 15-minute connection idle, NAT state timeouts, route controller reconciles, or cert rotations. Size the **observation/soak window** to the failure mechanism and system cadence (e.g., spanning one reconciliation cycle, adequate scrape samples, or an idle period where risk permits). Never generate artificial traffic just to hit sample counts; rely on passive logs/metrics whenever feasible.

### 13.8. What If Post-Cleanup Validation Fails?

Never stack more temporary overrides to hide symptoms. Halt further cleanup; record **which entry changed**, timestamp, exact diff, DNS/TCP/TLS/HTTP errors, relevant logs, and impact. Coordinate rolling back **that specific cleanup step** with its owner instead of restoring every old debug tool/capture. Post-recovery, run root-cause analysis on the cleanup failure and update the ledger.

## 14. When Can an Entry Be Marked VERIFIED?

### 14.1. State Transition Flow

~~~text
REGISTERED
    |
    v
ACTIVE_DIAGNOSTIC
    |
    +-----------> RETAINED_APPROVED (converted to permanent fix)
    |
    +-----------> BLOCKED (owner/state/conflict not resolved)
    |
    v
CLEANUP_APPROVED
    |
    v
ACTION_APPLIED
    |
    v
POST_CHECKS
    |
    +-----------> FAILED_VALIDATION -> owner-led recovery
    |
    v
VERIFIED
~~~

`VERIFIED` demands evidence: **no active temporary state remains**, **post-checks pass**, and **evidence/retention handed off**. `RETAINED_APPROVED` requires an owner, change ID, expiry, or permanent source-of-truth reference—never a forgotten loose end. `BLOCKED` carries an owner, reason, and decision deadline; never declare an incident "completely cleaned up" while major security blockers persist.

### 14.2. Priority Matrix

| Remaining Risk | Example | Appropriate Action |
| --- | --- | --- |
| **Critical security exposure** | Debug listener on public interface, unrestricted temp ingress | Escalate immediately to security/incident owner; close via emergency process |
| **High service instability** | `tc netem` injecting loss, route override causing timeouts | Coordinate fast change with rollback and monitoring |
| **Moderate resource/privacy** | Capture/verbose logs still writing payloads to disk | Stop session, secure artifact, inspect disk/retention |
| **Low residual metadata** | Stopped ephemeral container entry inside live pod | Document, let normal pod lifecycle clear; never restart just to look clean |
| **Evidence retention** | Checksummed PCAP in secure vault | Retain per retention/legal hold, verify access controls |

### 14.3. Balancing Speed and Evidence Preservation

When a debug listener sits publicly exposed, never delay containment just to finish archiving every PCAP. Conversely, when a capture is ending with zero immediate danger, verify raw evidence flushes before touching working copies. Prioritize using owner risk assessments and organizational policy rather than mechanical step ordering.

### 14.4. Artifacts Requiring No "Delete" Action

A finished `dig`/`ss` leaves no config state to revert; mark `NO_PERSISTENT_CHANGE` if tracked. A Kubernetes ephemeral container entry cannot be deleted individually; log its inactive process status and leave metadata to pod lifecycle. A permanent fix merged into IaC stays active—never mark it "cleanup failed" simply because it persists.

## 15. Twelve Practical Post-Investigation Cleanup Scenarios

These scenarios are **simulated**. Each covers four parts: **what was added**, **risks and conflicts**, **authorized handling**, and **post-cleanup verification**. None authorizes deletions on real systems.

### Scenario A — `tcpdump` Capture Still Running on Host Post-Fix

**Added:** On-call ran `tcpdump -i eth0` for 3 hours hunting TCP retransmissions; the PCAP grew rapidly. The app was fixed via backend config, yet disk space is tight.

**Risk:** Full disk breaks logs/apps; capture holds internal plaintext, IPs, and DNS metadata. `pkill tcpdump` could kill NetworkOps's separate active incident capture.

**Handling:** Locate ledger entry, exact PID, start time, file path, command/filter, and owner. Gracefully stop **only** the assigned session; wait for file flush and capture stats. Hash, move artifact to restricted retention storage, verify destination, and handle working copy per policy.

**Verification:** Incident process absent, file size static, disk I/O/CPU back to baseline, app responsive, evidence hash/copy verified. **Never mark VERIFIED** if the file keeps growing or process ownership is unknown.

### Scenario B — `pktmon` Filters Remaining on Shared Windows Server

**Added:** An engineer ran Packet Monitor to watch Windows WFP drops. After `pktmon stop`, `pktmon filter list` still shows IP/port filters.

**Risk:** Filters may belong to another diagnostic session or monitoring tool; `pktmon filter remove` may wipe all filters depending on build. ETL was not exported/retained yet.

**Handling:** Run `pktmon help filter` on that host, record filter list, session owner, and incident scope; confirm **which exact filter** was added with no other user dependency. Only after approval remove the temporary entry using build/owner-specific syntax. Keep raw ETL if component/drop metadata is needed.

**Verification:** Only the incident filter is gone; shared filters remain intact, capture stopped, ETL evidence and incident record complete. If ownership is ambiguous, mark `BLOCKED` instead of force-wiping.

### Scenario C — Temporary Firewall Allow Rule Modified by NetworkOps

**Added:** A diagnostic source allow rule to port 8443 was created on a gateway. Mid-investigation, NetworkOps adjusted that rule to support a permanent fix for another service.

**Risk:** Old snapshots no longer match desired state; removing by old line number or handle could delete the newly approved rule or break security.

**Handling:** Compare current rule ID/conditions against change history and owners to isolate remaining temporary scope. If fully promoted, mark `RETAINED_APPROVED` with change ID. If partial debug exposure remains, ask NetworkOps to remove **only that condition/entry** via config ownership, never flushing the chain.

**Verification:** Allowed production flows still work; diagnostic sources no longer hold excess access; firewall logs/effective policy match desired state; GitOps/automation does not revert the updated version.

### Scenario D — Kubernetes Ephemeral Container Still Listed in PodSpec

**Added:** `kubectl debug` injected an ephemeral container into a production pod to run `tcpdump`. The debug process exited, yet `kubectl describe pod` still shows the container entry.

**Risk:** The team thinks they must delete the pod or restart the Deployment immediately to clear the metadata, causing unnecessary disruption.

**Handling:** Confirm the debug process exited with no active listeners/captures; secure collected logs/PCAPs; document the ephemeral container as residual metadata and follow normal pod lifecycle via platform owner. Kubernetes normally does not support removing an ephemeral container entry from a running pod.

**Verification:** Production app containers remain healthy, zero active debug processes/privileged sessions exist, metadata is recorded to vanish on natural pod turnover or planned rollout. Never delete pods solely to tidy the spec.

### Scenario E — Debug Pod Holds Unexported Capture

**Added:** Pod `net-debug-inc-007` ran `tcpdump` saving `/tmp/flows.pcap` inside its ephemeral filesystem.

**Risk:** Deleting the pod before exporting evidence destroys data and timestamps; leaving the pod alive indefinitely keeps extra privileges/network access open.

**Handling:** Record UID/owner/namespace, stop capture, export file via approved transfer, verify hashes/copies, redact, and apply retention. Confirm the pod plays no further role before the owner deletes that exact resource—never bulk-delete by vague labels.

**Verification:** Evidence repository holds the verified artifact, exact pod UID deleted per change, no lingering temporary Services/RBAC/resources remain, and production monitoring stays unaffected.

### Scenario F — `kubectl port-forward` Left Local Port Listening

**Added:** An operator opened `kubectl port-forward svc/api 8443:443` in a terminal multiplexer, closed the tab, and left the session running.

**Risk:** The local listener can let local host users reach the API or leak access if bound beyond loopback, bypassing production gateway auditing.

**Handling:** Verify exact command, PID/start time, local bind address/port, Kubernetes context, and owner. Stop that exact process/session or launcher so it won't respawn. Never kill all `kubectl` processes or delete the Kubernetes Service.

**Verification:** Temporary listener gone, no tunnel session active, Kubernetes API/audit logs show no further forwarding from that session, and production traffic via ingress/LB remains healthy.

### Scenario G — Java TLS Debug Flag Left in Deployment

**Added:** Diagnosing PKIX, the team added `-Djavax.net.debug=ssl,handshake` to a canary's JVM args. The TLS fault was later fixed via an official truststore update.

**Risk:** Verbose TLS logs consume heavy I/O and expose cert/hostname metadata; editing JVM args requires a rollout. Reverting to the **entire** pre-incident Deployment spec would erase the truststore fix.

**Handling:** Diff against the current desired manifest/commit and remove **only the debug flag** in an approved rollout while keeping the truststore remediation. Verify replica count/capacity, rollout health, listener readiness, and log visibility.

**Verification:** New JVMs lack the debug flag, production TLS handshakes pass, JSSE error rates stay flat, log throughput/disk return to baseline, and the truststore fix remains active.

### Scenario H — `tc netem` Simulated 5% Loss While Root Qdisc Runs Production QoS

**Added:** An engineer used `tc` on a lab NIC to simulate loss; later the host carried production traffic while `netem` stayed in the qdisc tree.

**Risk:** `tc qdisc del dev eth0 root` wipes prior QoS/shaping, altering throughput and queue priorities.

**Handling:** Network owner compares current full qdisc/class/filter trees against baselines and authorized changes, locating the diagnostic `netem` handle/parent. Remove only that diagnostic component without stripping production qdiscs; if baseline is missing, pause and reconstruct state with the owner.

**Verification:** `tc qdisc/class/filter show` matches desired tree, injected packet loss disappears, p95 latency/throughput and interface counters stabilize, and security/QoS policies remain enforced.

### Scenario I — Leftover DNS Hosts Override Causes "False Stability"

**Added:** During triage, an operator added `api.example.com 198.51.100.20` to a debug container's hosts file to bypass DNS.

**Risk:** Post-incident checks stay pinned to the old IP even after official DNS updates, returning false 200s from old nodes or timing out once old backends retire.

**Handling:** Identify the exact override and mechanism (hosts file, init container, ConfigMap, env), owner, and time; restore resolution to desired config rather than overwriting `/etc/hosts` or `/etc/resolv.conf` if system/Kubernetes-managed.

**Verification:** Resolver inside the exact pod/process returns policy A/AAAA records and apps connect to the right IP/route; production DNS/TCP/TLS/HTTP checks pass. If JVMs hold cached lookups or pooled sockets, note `getent` alone does not prove JVM refreshed.

### Scenario J — Temporary Cloud Security Group Rule Committed to IaC

**Added:** A temporary SG ingress rule for a bastion IP was created manually, then added to an IaC branch and merged during testing.

**Risk:** Deleting via console gets overwritten by IaC reconciliation; keeping it leaves unnecessary access. Reverting the entire old policy risks deleting another legitimate security fix.

**Handling:** Security/IaC owner verifies rule ID, branch/commit, and source of truth, opening a reviewed change removing **only that debug rule** from desired state. Wait through reconciliation/convergence and verify effective permissions per policy.

**Verification:** Rule absent from both IaC and live resource post-reconcile, does not reappear, allowed production paths work, and authorized negative security tests run cleanly without uncoordinated port scans.

### Scenario K — Permanent NAT/Route Fix Mistaken for Temporary Config

**Added:** During triage, a temporary static route tested return routing; NetworkOps then approved an equivalent permanent route as remediation in router config.

**Risk:** On-call reads an outdated ledger and deletes the route, breaking return SYN-ACKs even though the new source of truth requires it.

**Handling:** Separate **testing overrides** (with owner/TTL) from **approved permanent routes** by destination/prefix/table/metric/next hop. Once promoted, never remove it. If a duplicate temporary entry remains in another table, NetworkOps evaluates removing only the duplicate.

**Verification:** Routing convergence, return-path captures, TCP handshake/HTTP error rates, and approved configs align without unintended ECMP rehashing or asymmetric state loss.

### Scenario L — Packet Capture Stopped, Yet Raw PCAP Remains Publicly Shared

**Added:** A trace on a TLS termination host captured sensitive HTTP headers; the operator dropped the raw file in a shared folder for quick collaboration.

**Risk:** Capture stopped, yet data-at-rest exposure continues. Simply deleting from the share neither guarantees copies/snapshots don't exist nor preserves forensic integrity if unarchived.

**Handling:** Coordinate with security/privacy owners: lock permissions immediately, assess access exposure, archive the verified copy in restricted evidence storage with hash/chain of custody, redact per policy, clean copies/retention, and evaluate credential rotation if secrets leaked.

**Verification:** Evidence secured in approved vault, permissions tightened, copy disposal audited, and no new sensitive logs/captures generating. Reports never claim "securely deleted" unless approved erasure procedures actually ran.

### 15.1. Common Lesson Across All 12 Scenarios

"Cleanup" is not a mechanical inverse of every command run. With concurrent edits, stateful resources, controllers, peer policies, and evidence retention, determine **who owns current state** and **what became permanent**. An entry that cannot be safely removed needs a blocker status, owner, and deadline—never blanket wipe commands.

## 16. Thirty Common Mistakes During Diagnostic Cleanup

1. **Treating HTTP 200 as cleanup complete.** Debug listeners, captures, or temp rules may still linger.
2. **Deleting everything "newer than the incident."** Approved remediation edits happened in the same window.
3. **Rolling back the full pre-T0 snapshot.** Restores the old root cause and erases fix R.
4. **Skipping a diagnostic change ledger.** Leaves PIDs, rule handles, namespaces, and owners unknown.
5. **Killing by process name** like `java`, `ssh`, or `tcpdump`. Terminates other teams' sessions or services.
6. **Using SIGKILL before capture flushes.** Corrupts or truncates needed packet/file metadata.
7. **Assuming `timeout` guarantees complete stop.** Child processes or launchers may linger.
8. **Deleting PCAP/ETL before verifying stored copies.** Destroys forensic evidence.
9. **Converting ETL to PCAPNG and deleting the raw `pktmon` ETL.** Drops component/drop-reason metadata.
10. **Wiping all `pktmon` filters just because `filter list` isn't empty.** Breaks other owners' active sessions.
11. **Stopping ETW/`netsh trace` without checking shared session owners.** Blinds concurrent monitoring.
12. **Ignoring capture drops, clock offsets, or time windows.** Leaves evidence incomplete or misleading.
13. **Leaving raw PCAPs in shared folders or issue trackers.** Leaks credentials and topology.
14. **Believing `rm` guarantees secure erasure.** SSDs, snapshots, and cloud object versions keep bytes.
15. **Closing local `port-forward` while a launcher auto-restarts it.** Check schedulers and multiplexers.
16. **Deleting a Kubernetes Service when only `port-forward` ran.** Port-forward does not imply a temp Service.
17. **Deleting production pods just to clear ephemeral container metadata.** Causes needless outages.
18. **Deleting debug pods before exporting PCAPs from ephemeral storage.** Loses the only evidence copy.
19. **Deleting resources by broad labels** like `app=debug`. Wipes other teams' assets.
20. **Resetting policies by flushing `iptables`/`nft`.** Breaks security, NAT, and Kubernetes dataplanes.
21. **Deleting root qdiscs when only `netem` was added.** Wipes production QoS shaping.
22. **Flushing all `conntrack` to "clear NAT state."** Drops live customer sessions.
23. **Editing `/etc/resolv.conf` directly inside managed containers.** Breaks service discovery.
24. **Setting all logs to ERROR or disabling audit logs.** Blinds baseline observability and security.
25. **Ignoring JFR/BPF/kernel program lifecycles.** Hooks keep running or belong to the dataplane.
26. **Ignoring IaC/GitOps sources of truth.** Controllers silently recreate deleted debug configs.
27. **Checking only rule names without checking source/dest/filters.** Deletes the wrong rule.
28. **Using localhost `curl` to validate production paths.** Bypasses proxies, NAT, TLS, and real routing.
29. **Skipping negative security tests or post-cleanup soaks.** Leaves exposures or delayed failover faults hidden.
30. **Marking VERIFIED solely on remove exit code 0.** Misses effective state, desired state, and security/functional validation.

## 17. Eight Practice Labs: Closing Incidents Without Breaking the Fix

These labs use **labs, simulated configs, or authorized snapshots**. Firewall/route/resource mutation labs require an instructor sandbox; in production, learners run read-only commands and draft change requests only—never executing deletes themselves.

### Lab 1 — Building a Complete Post-Incident Ledger

**Hypothetical input:**

~~~text
INC-007 solved 03:05 UTC:
  - tcpdump on host-A: PID 4812, output /tmp/inc007.pcap
  - port-forward process on laptop-B: PID 7412, local 127.0.0.1:8443
  - debug pod diag-inc007 in namespace diagnostics
  - temporary firewall allow rule on gateway, ID fw-008
  - approved permanent backend TLS truststore fix, change CHG-501
  - JVM debug flag on canary-2
  - central logs and trace exports in restricted store
~~~

**Requirements:**

1. Classify each item: stop / remove / revert / retain-approved / retain-evidence.
2. Write ledger entries: owner, current state, `before_state_ref`, cleanup method, risk, validation.
3. Flag items that **must stay untouched**: truststore fix `CHG-501` and retention-governed evidence.
4. Define at least two valid blockers when `fw-008` ownership is unclear or the PCAP copy is unverified.

**Suggested answer:** Stop capture and store PCAP securely; stop exact port-forward PID; delete debug pod only post-evidence; resolve `fw-008` owner before touching; schedule rollout to remove JVM flag on canary-2; retain and monitor truststore fix.

**Passing criteria:** No "delete all" or full deployment spec revert; every entry ends with an evidence path.

### Lab 2 — `tcpdump` Cleanup and Hash Verification (Dedicated Linux Lab)

Instructor provides a simulated PCAP, lab-only capture PID, and ACL-restricted evidence directory.

1. Verify PID, start time, command/filter, file path, and owner.
2. Gracefully stop the exact capture process per lab procedure.
3. Check capture counters and file size/mtime; compute `sha256sum`.
4. Copy to the lab evidence store, hash destination, and compare against source.
5. Dispose of working copy only after verifying retention and confirming no active hold.
6. Confirm lab capture gone, disk growth stopped, and health GET endpoint passes.

**Question:** If the output file is unreadable after SIGKILL, can capture be marked complete? If a converted PCAP has a different hash than the raw file, is it corrupted?

**Answer:** Never mark complete without verifying readability; converted files naturally differ in SHA-256 due to format transformation—preserve provenance for both.

### Lab 3 — `pktmon` Filter Ownership on Windows

Instructor provides:

~~~text
Windows host:
  filter A: incident INC-007, dst 198.51.100.20 port 443
  filter B: incident INC-008, DNS port 53
  pktmon ETL: INC-007 packet/drop evidence
  active capture: INC-008 (unknown to first operator)
~~~

**Requirement:** Do not run `pktmon stop`/`filter remove` in this exercise. Write the procedure to confirm ownership, inspect filter/session state and build-specific help, preserve raw ETL, and coordinate with INC-008's owner. State conditions allowing `INC-007` cleanup to mark `VERIFIED`.

**Guided answer:** Never stop INC-008's session or delete filter B; remove filter A only after verifying build syntax and owner; archive ETL under ACLs.

### Lab 4 — Overlapping Firewall and Routing Changes

**Input:**

~~~text
T0 approved:
  network policy A
T1 diagnostic:
  add temporary allow rule X
T2 remediation:
  add permanent route R and change rule Y
T3 current:
  A + X + R + Y
~~~

**Requirements:**

1. Determine desired post-cleanup state: **A + R + Y**.
2. Explain why restoring the T0 snapshot causes an outage / reverts remediation.
3. Verify rule IDs/handles, owners, and resource versions pre-action.
4. Write a rollback plan for removing X if approved production traffic breaks unexpectedly.
5. Design positive and negative policy tests without running port scans.

**Passing criteria:** R and Y remain untouched; no `iptables -F` or `nft flush ruleset`; proper change approval and post-checks included.

### Lab 5 — Kubernetes Ephemeral Container vs. Debug Pod

Instructor provides metadata:

~~~text
Production pod orders-54:
  app container running
  ephemeral container diag-shell terminated

Debug pod diag-orders-54:
  running in namespace diagnostics
  PCAP saved only in its ephemeral filesystem

Temporary RBAC binding:
  diag-read-binding, owner still unknown
~~~

**Requirements:**

1. Separate ephemeral container lifecycle from standalone debug pod lifecycle.
2. Explain why you **must not delete the production pod** just to erase ephemeral container metadata.
3. Sequence PCAP export/copy, verification, RBAC review, and deleting the exact debug pod.
4. Trace RBAC binding owner; if unresolved, keep `BLOCKED` instead of deleting by name.
5. Design checks for app pods/service endpoints, debug privileges, and auditing.

**Answer:** Ephemeral entries cannot be individually removed; delete the debug pod by UID post-PCAP handoff; hold unknown RBAC until owner verified; keep production app healthy.

### Lab 6 — JVM Debug Flag Alongside Official Truststore Fix

A canary pod carries both `-Djavax.net.debug=ssl,handshake` (diagnostic) and `javax.net.ssl.trustStore` pointing to the new truststore (approved remediation).

**Requirements:**

1. Draft a manifest diff removing only the debug flag while retaining truststore and TLS verification.
2. Check owner, replica capacity, rollout strategy, and draining behavior.
3. Explain why killing the JVM or reverting the whole pre-incident image is wrong.
4. Design post-checks: handshake success, PKIX errors, log throughput, CPU/disk, and JVM args in new pods.
5. Explain why passing HTTPS `curl` wouldn't clear Java if Java still failed—check the Java runtime/trust manager itself.

**Passing criteria:** TLS remediation stays intact, logging returns to baseline, zero-downtime rollout.

### Lab 7 — Cloud SG/GitOps Drift and Post-Reconcile Cleanup

**Input:** Temporary SG rule `sg-rule-diag-01` was added in console and also placed in an IaC overlay. Console deletion causes the rule to reappear.

**Requirements:**

1. Explain why the controller recreates it.
2. Identify resource owner/source of truth, commit/version, and change history.
3. Propose a reviewed code change removing only that temporary overlay/rule without reverting the whole SG.
4. Check effective access post-reconciliation and verify API functionality.
5. Design a `before/after/desired` audit table with owner sign-off.

**Answer:** Console deletion isn't durable; remove from IaC source and verify convergence while keeping other rules intact.

### Lab 8 — Post-Cleanup Validation and Handoff Report

**Simulated input:**

~~~text
Before cleanup:
  health requests: 1,000 in 5m, 4 errors
  p95 latency: 125 ms
  capture process: active
  debug port: listening
  approved TLS fix: enabled

After cleanup:
  health requests: 1,050 in 5m, 3 errors
  p95 latency: 123 ms
  capture process: absent
  debug port: absent
  approved TLS fix: enabled
  GitOps reconciliation: pending
~~~

**Requirements:**

1. Compute error rates: before = `4/1000 = 0.4%`, after = `3/1050 ≈ 0.286%`; avoid claiming causal improvement from two small samples.
2. Mark capture and debug-port entries `VERIFIED` **only if** evidence/ACLs/post-checks are complete.
3. Do not mark overall cleanup complete while GitOps reconciliation remains pending.
4. List missing negative security tests and post-reconcile verification tasks.
5. Complete the Section 19 report with owners, blockers, and next actions.

**Passing criteria:** Learners distinguish **functional validation**, **cleanup state validation**, and **security/desired-state validation**, never stopping at HTTP status.

### 17.1. General Evaluation Rubric

| Criterion | Unsatisfactory | Satisfactory |
| --- | --- | --- |
| Ownership | Deletes by name/port | Exact ID/PID/UID/handle + owner + change ref |
| Evidence | Deletes files immediately | Stop, flush, hash, restricted retention |
| Scope | Blanket flush | Removes exact temporary intervention, leaves remediation intact |
| Validation | Trusts exit code 0 | Checks effective state, function, security, and metrics |
| Risk | No rollback | Explicit blast radius, stop conditions, rollback, and sign-off |
| Handoff | Vague "all cleaned" | Itemized ledger clearly separating retained/blocked/verified |

## 18. Twenty-Five Self-Check Questions and Answers

**Q1.** How does diagnostic cleanup differ from rolling back a remediation?

**Answer:** Cleanup removes/reverts temporary observation or testing changes, whereas remediation is the approved root-cause fix that must remain. Rollback is a separate approved decision; never undo remediation while cleaning up debug tools.

**Q2.** Why isn't a 200 API response enough to close cleanup?

**Answer:** Tunnels, debug ports, captures, temp firewall allows, verbose logs, or config drift can persist, posing security and resource risks despite successful requests.

**Q3.** What must a diagnostic change ledger capture?

**Answer:** Incident/change ID, target/scope, owner, action, baseline, timestamps, artifacts, expiry, cleanup method, risk/rollback, status, and post-validation evidence.

**Q4.** When must you avoid reverting a full pre-incident snapshot?

**Answer:** Whenever permanent remediation or other approved changes landed after that snapshot; full restore wipes those changes and can re-trigger the incident.

**Q5.** May you use `pkill -f tcpdump` to stop all captures?

**Answer:** Not by default. It can kill another owner's session; verify the exact PID/start time/command/session first and stop gracefully.

**Q6.** After stopping `tcpdump`, can you delete the PCAP right away?

**Answer:** No. Confirm file flush, metadata/capture counters, hashing/copying into the evidence store, retention/legal holds, and working-copy disposal policies.

**Q7.** Does `pktmon stop` delete filters too?

**Answer:** No. Capture sessions and filter configs are separate states; inspect help, filter lists, and ownership, and preserve ETL evidence.

**Q8.** Why shouldn't raw ETL be deleted right after converting to PCAPNG?

**Answer:** ETL holds Windows component, drop-reason, and event metadata that PCAPNG may lose; retention policies often require raw originals.

**Q9.** Does `kubectl port-forward` create a Kubernetes Service requiring deletion?

**Answer:** Normally no; it runs as a client-side process tunneling via the Kubernetes API. Stop the exact local session/listener rather than deleting production Services.

**Q10.** Can you individually remove an ephemeral container added to a Kubernetes PodSpec?

**Answer:** Typically no; the entry stays for the pod's life. Never restart/delete production pods just to tidy metadata—confirm the debug process exited and document the residual entry.

**Q11.** If a debug pod holds the sole PCAP copy, what is the cleanup order?

**Answer:** Stop capture → export/copy evidence securely → verify hashes/ACLs → owner confirms pod unneeded → delete exact pod UID/resource per change.

**Q12.** When can a diagnostic firewall rule be marked `RETAINED_APPROVED`?

**Answer:** Only once reviewed and formalized with an owner, change ID, source-of-truth entry, monitoring, and valid scope. "Leave it because it works" is invalid.

**Q13.** Why are `iptables -F` and `nft flush ruleset` unsafe cleanup tools?

**Answer:** They wipe unrelated security, NAT, and Kubernetes dataplane chains, causing security holes or outages. Remove only the exact owned entry aligned to desired state.

**Q14.** What can `tc qdisc del dev eth0 root` erase besides temporary `netem`?

**Answer:** The entire root qdisc, production QoS/shaping, and filters. Reconstruct the qdisc tree/handles and remove only the exact diagnostic node.

**Q15.** Why shouldn't all BPF programs be deleted after stopping `bpftrace`?

**Answer:** Other programs belong to dataplanes, monitoring, or security (XDP/TC/CNI) with pinned links/maps and different owners. Verify exact diagnostic IDs/links/pins/attach points.

**Q16.** Why does removing `javax.net.debug` from JVM args require a rollout plan?

**Answer:** Startup flags require restarts/redeploys impacting capacity and connection draining; keep the TLS/truststore fix intact and check client behavior post-rollout.

**Q17.** Does `netsh winhttp show proxy` prove which proxy Java or browsers use?

**Answer:** No. WinHTTP differs from Java `ProxySelector`, browser/PAC, and app-specific proxy configs. Verify the actual client stack.

**Q18.** If a console-deleted SG rule reappears, what must happen next?

**Answer:** Inspect IaC/GitOps/controller sources of truth, remove the temp rule via an approved source change, and re-verify post-reconciliation.

**Q19.** Why run negative security tests after removing a temporary allow rule?

**Answer:** To prove the temporary path is closed per policy while legitimate production paths continue working, using strictly authorized narrow probes.

**Q20.** Does a PCAP hash prove zero packets were lost during capture?

**Answer:** No. Hashes prove file bytes didn't change during copy; capture quality depends on counters, interface, snaplen, and timing.

**Q21.** Does a file delete exiting 0 prove secure erasure on an SSD?

**Answer:** No. Snapshots, copy-on-write, cloud versioning, and SSD wear-leveling retain bytes; follow formal storage/privacy sanitization policies.

**Q22.** When must cleanup pause and report `BLOCKED`?

**Answer:** When owner/ID/desired state is unknown, another team altered the target, rollback is missing, evidence isn't archived, or removal risks deleting remediation/production resources.

**Q23.** Why doesn't post-cleanup HTTP/1.1 `GET /health` validate production gRPC/QUIC?

**Answer:** gRPC uses HTTP/2/deadlines/streams/backend semantics and QUIC uses UDP; test and monitor the exact production protocol, path, and identity.

**Q24.** If a remove command succeeded yet log volume stays elevated, can it be marked `VERIFIED`?

**Answer:** No, if diagnostic verbosity remains active or collector queues/backlogs haven't returned to baseline. Trace owners/configs/controllers and verify post-cleanup metrics.

**Q25.** What three minimum conditions finalize a cleanup entry?

**Answer:** Temporary intervention stopped/removed within exact scope (or formally approved), functional/security/performance post-checks pass, and evidence/retention/owner/status are recorded and verified.

## 19. Post-Incident Cleanup and Validation Report Template

Use this template after remediating a network incident to document cleanup in change management. Never embed raw passwords, tokens, cookies, private keys, full system properties, or raw PCAP payloads in handoff text.

~~~text
INCIDENT / CHANGE:
  Incident ID:
  Approved remediation change ID / owner:
  Cleanup ticket ID / operator / reviewer:
  Incident window UTC and last verification time:
  Environment / affected services / user impact:

CURRENT DESIRED STATE:
  Source-of-truth (IaC/manifest/config version):
  Permanent fix that MUST remain active:
  Production firewall/route/DNS/TLS/LB baseline:
  Pending concurrent changes and their owners:

DIAGNOSTIC LEDGER ENTRY [repeat per artifact]:
  Entry ID / type / target / namespace / resource UID:
  Exact process PID/start time or config rule handle:
  Original diagnostic purpose and event timestamps:
  Approved owner / permission / expiry:
  Before-state reference and current-state reference:
  Is it temporary, permanent fix, or evidence?
  Impact / security exposure / resource cost:
  Cleanup decision:
    STOP / REMOVE / REVERT / EXPIRE / RETAIN_APPROVED / BLOCKED
  Exact scope of intended cleanup:
  Rollback / stop condition / coordination:
  Action result and UTC timestamp:
  Independent post-state verification:
  Status:
    VERIFIED / RETAINED_APPROVED / BLOCKED / FAILED_VALIDATION

ARTIFACT CONTROL:
  Raw PCAP/ETL/JFR/log/trace filenames and host origin:
  Capture tool/version, interface, filter, snaplen, time window:
  Hash (SHA-256 if required), destination copy verified:
  Sensitive data classification, access policy:
  Retention/legal hold, deletion/rotation owner:
  Working copies remaining? Location, justification, expiry:

FUNCTIONAL VERIFICATION:
  Source client/pod/zone/process and actual network path:
  DNS answer/selected A-AAAA, route/proxy/NAT mapping:
  TCP handshake / TLS SNI/trust / HTTP or gRPC/QUIC result:
  Request IDs and timestamps, endpoint/method:
  Pre/post error rate, latency, capacity and sample sizes:
  Normal baseline logs/metrics/traces still present:

SECURITY / DRIFT VERIFICATION:
  Debug listeners/tunnels gone on intended endpoints:
  Temporary allow rules/network policy/RBAC absent or retained-approved:
  Production allowed path continues to work:
  Authorized negative test for temporary access path:
  GitOps/IaC controller reconciliation confirmed:
  Permanent remediation remains active:

RISKS AND OPEN ITEMS:
  Owner unknown / policy conflict / external dependency:
  Blocker severity, impact, owner and due date:
  Monitoring/soak window and alert threshold:
  Rollback capability, escalation route:
  Evidence references and sign-off:

FINAL STATUS:
  All critical temporary exposures resolved? YES/NO
  All entries accounted for? YES/NO
  Remaining retained-approved entries listed? YES/NO
  Blockers handed off with owner and due date? YES/NO
  Closure approved by incident/change/security owner:
~~~

### 19.1. Compact Entry-Status Table

| Entry | Decision | Status | Evidence | Owner / Next Step |
| --- | --- | --- | --- | --- |
| DIAG-01: tcpdump | Stop + retain evidence | VERIFIED | PID absent, SHA256 verified, disk stable | SRE / archive until expiry |
| DIAG-02: debug tunnel | Stop session | VERIFIED | Listener absent, process stopped | Operator / no further action |
| DIAG-03: firewall allow | Remove pending | BLOCKED | Rule changed concurrently, ownership unresolved | NetworkOps / review change |
| DIAG-04: TLS trust fix | Retain | RETAINED_APPROVED | CHG-501, handshake verified | App owner / standard monitoring |
| DIAG-05: ephemeral container | No pod deletion | VERIFIED with residual metadata | Process exited, evidence copied | Platform / normal pod lifecycle |

These statuses are **hypothetical examples**. Never mark DIAG-03 `VERIFIED` before resolving ownership and policy. Tickets with major blockers may stay open or escalate rather than being masked as "cleanup completed."

### 19.2. Writing Truth-Preserving Conclusions

**Good example:**

> Stopped INC-007 capture and confirmed PID/session absence; ETL/PCAP archived in restricted vault with hashes and policy retention. Temporary local port-forward closed; listener `127.0.0.1:8443` gone. Truststore remediation CHG-501 stays active; HTTP/TLS calls from the exact pod and post-cleanup metrics pass. Diagnostic firewall rule DIAG-03 remains unremoved due to concurrent state edits; NetworkOps took ownership to verify effective policy and schedule cleanup. Therefore cleanup is **not yet fully complete**.

**Poor example:**

> Network looks fine. Deleted logs, flushed all rules, and restarted server to clean up.

## 20. Quick Decision Workflow: What to Clean Up First?

### 20.1. Decision Tree

~~~text
Find diagnostic artifact / config
              |
              v
Was it explicitly created for this incident?
       |                         |
       NO / UNKNOWN             YES
       |                         |
       v                         v
Owner review / BLOCKED      Is it still actively collecting,
                            exposing a port or changing traffic?
                                       |
                             +---------+----------+
                             |                    |
                            YES                  NO
                             |                    |
                             v                    v
                 Risk-based owner approval     Is it evidence or
                 + stop targeted session      approved remediation?
                             |                    |
                             v           +--------+---------+
                  Secure evidence first  |        |         |
                  if capture present     v        v         v
                                      Evidence  Permanent  Residual
                                        |       approved   metadata
                                        v          |         |
                                    Retention     Keep     Record only
                                        |          |         |
                                        +----------+---------+
                                                   |
                                                   v
                                     Verify current desired state
                                                   |
                                                   v
                              Validate function/security/performance/drift
                                                   |
                                    +--------------+-------------+
                                    |                            |
                                  PASS                          FAIL
                                    |                            |
                                    v                            v
                                VERIFIED              STOP cleanup / owner-led
                                                      rollback and investigation
~~~

This tree does not supersede incident response policy. During an **active security exposure**, prioritize approved escalation/containment even before evidence copies finish, documenting the decision.

### 20.2. Pre-Execution Operational Checklist

- [ ] I am acting on **one exact entry**, not "wiping the whole host."
- [ ] I know the exact PID + start time, resource UID, rule ID/handle, or tracing session ID.
- [ ] I verified the owner and confirmed no other team depends on that resource.
- [ ] I have the current desired state/approved baseline **post-remediation**.
- [ ] I distinguish temporary diagnostic interventions from approved permanent fixes.
- [ ] Evidence is secured (or containment urgency is policy-justified and documented).
- [ ] My action is narrowly scoped, authorized, and avoids global flushes/resets.
- [ ] Rollback and stop conditions are ready if connectivity or security diverges.
- [ ] Direct validation exists for the exact target, network namespace, path, and protocol.
- [ ] Results, UTC timestamps, and sign-offs have a recorded home.

### 20.3. Post-Action Checklist per Item

- [ ] Temporary process/session/config is **actually** inactive or formally marked `RETAINED_APPROVED`.
- [ ] No other owner's capture or debug session was accidentally halted.
- [ ] Production firewall/route/NAT/DNS/TLS/LB paths continue operating properly.
- [ ] No unhandled temp ports, tunnels, credentials, or elevated roles remain.
- [ ] Baseline audit logs, metrics, traces, and alerts remain active.
- [ ] CPU, disk, network throughput, and error rates did not degrade from cleanup.
- [ ] Evidence/raw artifacts stay accessible in the proper vault with hash/retention logged.
- [ ] IaC/GitOps/controllers did not recreate temporary configs.
- [ ] Entry status updated with evidence; blockers carry owners and deadlines.

### 20.4. Four Questions Before Closing the Incident

**First:** If a similar outage strikes next week, can we reconstruct the timeline and decisions from stored evidence? **Second:** Do any temporary access paths, config overrides, profilers, or verbose logs still alter security or performance? **Third:** If a controller reconciles or a host reboots, does config match the new desired state with remediation intact? **Fourth:** Can an independent reviewer verify `VERIFIED` entries via evidence paths, timestamps, and concrete checks?

If any answer lacks reliable proof, mark it pending/blocked and hand off to the owner rather than using "done" to cover missing data.

## 21. Conclusion: Completing Investigation Means Restoring Controlled Operations

Cleanup goes beyond closing terminals or deleting files. After isolating faults with DNS/IP/routing/TCP/TLS/HTTP tools, **retire exact temporary overrides, preserve evidence, and prove both function and security policies hold**. Doing so demands a ledger, owners, scope, baseline/desired state, timestamps, evidence, and validation criteria.

Six rules worth remembering:

1. **Identify before stopping:** exact PID/session/UID/rule/route and exact owner.
2. **Secure evidence before deleting working copies:** flushed captures, verified hashes/copies/ACLs/retention.
3. **Remove interventions, preserve fixes:** current desired state differs from old snapshots because remediation R was approved.
4. **Clean narrowly with rollback ready:** never flush firewalls/NAT or restart production pods/JVMs just to look "tidy."
5. **Verify real state rather than trusting exit codes:** production traffic, TLS, app responses, negative security tests, logging, and controller convergence all count.
6. **Hand off uncertainties cleanly:** `BLOCKED` with an owner and deadline beats guessing and deleting the wrong item.

**Final takeaway:** A network investigation truly closes only when **temporary configurations are cleanly retired or formally approved, evidence is preserved safely, and the system is verified back in its desired operational state without losing permanent remediation**.
