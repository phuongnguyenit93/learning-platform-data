# Assessing Lateral Spread Scope to Nodes and Other Workloads

> **Chapter:** Incident Response  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Investigating a suspected compromised container/Pod and assessing potential spread to kernel/node, co-located Pods on the same node or other nodes, namespaces/clusters, shared data, Kubernetes API, cloud identities, and supply chain; deciding containment, recovery, and conclusive evidence.  
> **Safety rules:** This lesson is for analysis and defense. Never attempt container escapes, API brute-forcing, token/Secret dumping, runtime socket mounting, privileged Pod creation, SSHing into production nodes, or isolating/draining/deleting live workloads without authorization and runbooks. Labs use synthetic data or **read-only** commands in an authorized sandbox.

An exploited container does not automatically compromise the node or cluster. However, an incident starting inside a container does **not necessarily stop inside the container**: a process may read mounted credentials, call external APIs, interact with shared PVCs, send requests to other workloads, or abuse granted host privileges. If evidence points to runtime/kernel exploitation or tampering with privileged node components, the trust assumptions of the entire host must also be re-evaluated.

That is why **two separate questions** must be answered:

1. **What could the attacker reach?** Across compute, network, identity, storage, registry, and control-plane boundaries.
2. **What did the attacker actually do, when, and with what evidence?** Never infer compromise solely from the existence of a reachable connection.

For example: an unexpected shell is detected in an order-processing Pod alongside connections to an out-of-baseline endpoint. That may indicate application compromise. To determine whether the node or co-located Pods on that node were affected, inspect process privileges, host mounts, kernel/runtime indicators, Kubernetes API audit, network flows, PVC access, temporal node co-residence, and telemetry reliability. **A single current IP/Pod name or high-severity alert is insufficient to conclude lateral movement.**

Conversely, an exposed ServiceAccount authorized to patch Deployments in another namespace can cause a cross-workload incident **without any container escape**. Here the host kernel may remain intact, yet control-plane blast radius has already escaped the initial Pod. Sound analysis follows **actual attack paths and effective permissions**, not merely cluster proximity.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish *initial foothold*, attack path, exposure, confirmed compromise, potential blast radius, and residual uncertainty.
2. Describe boundaries across process → container → Pod → node → namespace/cluster → cloud/registry and cases that bypass intermediate layers via credentials/network/storage.
3. Assess temporal co-residence of workloads on the same node using **Pod UID, node assignment, and start/finish timestamps** rather than current Pod status alone.
4. Identify impact paths through Linux kernel/CRI/kubelet, `hostPath`/runtime sockets, intra-Pod containers, CNI networking, ServiceAccount/RBAC, and cloud IAM.
5. Analyze PVC/RWX/caches/snapshots, secrets, and image/CI/registries as vectors of spread or impact beyond the initial Pod.
6. Distinguish **attempt**, **success**, **actual access**, and **exfiltration** events, stating each evidence source's limitations.
7. Build evidence tables recording source, timestamp, identity, outcome, preservation status, and confidence.
8. Construct attack-path graphs and status matrices using **CONFIRMED / SUSPECTED / EXPOSED / INSUFFICIENT_EVIDENCE / NOT_OBSERVED_IN_SCOPE**.
9. Estimate impact on co-resident Pods, Pods on other nodes, Kubernetes resources, and cloud assets with explicit assumptions.
10. Propose proportionate containment while avoiding evidence destruction or unnecessary outages.
11. Design recovery when node trust may be lost: immutable rebuilds, patching, credential rotation, verifying Pod scheduling, and security policies.
12. Recognize blind spots caused by sensor outages, PID/IP reuse, short-lived Pods, VM sandboxes, NAT, and log retention.
13. Practice on synthetic datasets and **read-only, authorized** Kubernetes queries without exploiting vulnerabilities.
14. Write blast-radius reports and scope expansion/narrowing decisions with owners, certainty, evidence, and next actions.

## 1. Exact Definitions: What Does "Spread" Mean?

### 1.1. Four Concepts That Must Not Be Conflated

| Concept | Definition in investigation | Example |
|---|---|---|
| **Initial foothold** | First location with evidence of attacker control | RCE in web process of Pod A |
| **Reachability / exposure** | Access path *potentially* usable currently or at incident time | Pod A has egress to Pod B; SA has `get pods` permission |
| **Lateral movement** | Actor extends control/action capability across to another target | Token used to patch Deployment B; confirmed by API audit |
| **Blast radius / impact** | Set of assets affected or at risk from the incident, grouped by evidence | Pod A confirmed; shared PVC exposed; node integrity unknown |

Ability to access does not prove an action occurred; a network connection does not prove an account was stolen; `create pods` permission does not prove the attacker created new Pods. However, severe exposure can justify broader precautionary measures while evidence is incomplete.

### 1.2. "Observed" and "Not Observed" Carry Different Quality

```text
Observed:        process A exec /bin/sh successfully.
Observed:        SA token volume was mounted in Pod A.
Observed:        network flow A -> service B, bytes_out=2048.
Not established: token was stolen or used.
Not established: service B was compromised.
Not established: host kernel was escaped.
Not established: 2048 bytes were customer data.
```

If a runtime sensor has a 20-minute gap or API audit does not log `get secrets`, **not observing** an event is not equivalent to **did not happen**. Reporting language must reflect observability.

### 1.3. Proposed Scope Classification Set

| Status | Criteria | Usage |
|---|---|---|
| **CONFIRMED_AFFECTED** | Independent trustworthy evidence that asset was read/modified/controlled without authorization or integrity breached | Confirmed impact |
| **SUSPECTED_AFFECTED** | Multiple aligned indicators, lacking final verification | Prioritize investigation/containment per risk |
| **EXPOSED_POTENTIAL** | Effective access path exists with no usage event observed yet | Assess precautions, rotate/restrict as needed |
| **INSUFFICIENT_EVIDENCE** | Logs, identity, time, or sensor coverage inadequate | Never use as "unaffected" |
| **NOT_OBSERVED_IN_SCOPE** | Searched within specified sources/timeframe with no related events found | Strictly a scoped query result |
| **NOT_APPLICABLE** | No boundary/access path exists per verified topology | Document verification rationale |

Never invent a `SAFE` status merely because no alerts fired. One asset can simultaneously be `EXPOSED_POTENTIAL` by permissions and `NOT_OBSERVED_IN_SCOPE` across available logs.

### 1.4. Scope Assessment Is an Iterative Process

1. Establish initial foothold and timeframe.
2. Map all permission/network/storage/host paths reachable from the foothold.
3. Gather evidence per path and verify identity/outcome.
4. Expand scope when evidence emerges or high unverified risk exists.
5. Contain/recover according to confidence and impact.
6. Revisit decisions as new logs, snapshots, rotations, and verification arrive.

Never freeze scope once and ignore incoming updates from SIEM, cloud audit, or affected workload owners.

## 2. Trust Boundary Map: A Pod Is Rarely the Only Endpoint

### 2.1. Spread Path Diagram

```mermaid
flowchart LR
  ATT["Attacker-controlled input"]
  PROC["Process inside Pod A"]
  POD["Containers/sidecars in same Pod"]
  HOST["Shared host kernel, kubelet, CRI and node resources"]
  PEER["Other Pods on same node"]
  NET["Service/CNI network to Pods on other nodes"]
  API["Kubernetes API, ServiceAccount/RBAC"]
  DATA["Secrets, PVC/RWX, object storage"]
  CI["Registry, CI/CD, signed artifact trust"]
  CLOUD["Cloud IAM, KMS, metadata and services"]
  ATT --> PROC
  PROC --> POD
  PROC --> HOST --> PEER
  PROC --> NET
  PROC --> API
  PROC --> DATA
  PROC --> CI
  PROC --> CLOUD
  API --> PEER
  API --> NET
  DATA --> PEER
  CI --> PEER
```

Arrows **represent paths to inspect**, not assertions that every path exists or was exploited. On any concrete system, rule out infeasible paths using verified configuration and tests/evidence, while explicitly documenting unknowns.

### 2.2. Four Planes to Separate

| Plane | Assets/boundaries | Example spread |
|---|---|---|
| **Compute/node** | Kernel, container runtime, kubelet, node agents, memory/devices | One host compromise affects all co-resident workloads |
| **Network/data** | Service endpoints, CNI, ingress/egress, PVC/RWX, caches, databases | App A calls API B or reads shared storage |
| **Control/identity** | Kubernetes API, RBAC, SAs, cloud IAM/KMS | Token A patches Deployment B or reads Secrets |
| **Supply chain/management** | Registry, CI, GitOps, signing keys, node images | Compromised release artifact deployed widely |

Key insight: an attacker can pivot from process A to the Kubernetes API and into Pod B **without kernel escape**. Conversely, a compromised host kernel degrades trust in telemetry/processes across the entire node even if zero API credentials leaked.

### 2.3. Within the Same Pod: Shared Network and Volumes

Containers in a Pod typically share a network namespace and may share volumes. Log-forwarding sidecars, proxies, or helpers may reach localhost endpoints, writable mounts, or the same ServiceAccount identity depending on configuration. When Pod A is suspected compromised:

- List **all** containers, init containers, sidecars, and ephemeral containers.
- Distinguish container ID/digest/start time per instance.
- Inspect shared volumes, localhost services, and socket/filesystem permissions.
- Check whether sidecar API tokens/secrets are mounted separately or on a shared volume.
- Do not assume a sidecar is compromised solely by sharing a Pod, yet include it in the triage trust scope.

### 2.4. Same Node: Shared Kernel and High-Privilege Systems

Distinct Pods on the same Linux node share the host kernel and may share CNI, CSI, kubelet, node agents, device drivers, and hypervisor components. Standard shared-kernel containers lack separate guest kernels. However, **shared kernel does not mean all Pods can read each other under default permissions**. Inspect:

- Kernel/runtime vulnerability evidence and effective privileges.
- `privileged`, `hostPID`/`hostNetwork`/`hostIPC`, `hostPath`, host devices, runtime socket exposure.
- User namespaces/rootless, seccomp, AppArmor/SELinux, capabilities.
- Cgroups/resource contention/DoS and device/driver sharing.
- Guest VM/sandboxed runtimes, which alter boundaries per actual handler.
- Node filesystems/host namespaces and privileged agents.

### 2.5. Different Node Within the Same Cluster

Pods on different nodes do not share **the same host kernel instance**, yet typically share the Kubernetes API, service network/overlay, registries, secret stores, and parts of the node management plane. Common cross-node paths are **network service access, stolen API/cloud credentials, shared storage, and compromised management planes**. None require a kernel escape.

### 2.6. Different Clusters Can Still Spread

Two clusters may share:

- Cloud IAM organization/service principals.
- GitOps controllers/CI runners.
- Image registry push credentials and mutable tags.
- KMS/Secret managers, object storage/backups.
- VPNs/peering/service mesh federation.
- Centralized observability and management platforms.

Expand scope beyond a single cluster whenever evidence shows a credential/artifact is trusted across multiple environments, not merely because "the incident happened on Kubernetes."

### 2.7. Special Cases: VM-Based Sandboxes and Confidential Workloads

Kata/microVMs can introduce guest kernel/hypervisor boundaries; gVisor's userspace kernel has distinct semantics. Node co-residence investigations must verify **`RuntimeClass` → actual CRI handler/VM mapping**, never inferring from the class name alone. Host eBPF sensors may miss guest syscalls; guest identities/networks/volumes still require inspection. Confidential computing provides TEE/attestation within its own threat model and does not stop Pod A from calling API B with an authorized token.

## 3. Threat Model and Assumptions Before Expanding Scope

### 3.1. Confirm Initial Foothold with Evidence

A "shell in container" alert is a detection hypothesis; to classify it:

1. Which source fired the alert: kernel exec, Docker `exec` event, Kubernetes `pods/exec` audit, or application log?
2. Was it an exec attempt or success; what executable/parent/UID?
3. Which Pod UID/container ID/node/boot/timestamp owns the process?
4. Is there a legitimate maintenance/debug/CI/script explanation?
5. Is there related artifact/image digest or network/file/identity activity?
6. Were sensor logs dropped or process context misattributed?
7. Have an incident ticket and risk owner validated the initial hypothesis?

Never run exploits to verify; use only authorized evidence and safe checks.

### 3.2. Set the Incident Clock

```text
T-24h    Baseline release, Pod deployment, normal flow identity
T-60m    First unusual app request / API activity?
T0       Earliest *credible* suspicious event, not simply first alert
T+10m    Observed file/network/credential activity
T+20m    Detection alert received
T+40m    Containment executed under approval
T+2h     Data/credential/node impact reviewed
T+1d     Recovery and post-incident validation
```

`T0` is the **earliest event currently backed by credible evidence** and may shift earlier as investigation progresses. Clock skew, ingestion lag, audit retention, and node reboots can misalign sources; reports must state ± uncertainty where needed.

### 3.3. Common Actors/Entry Points

| Initial actor | Can control | Scope checks |
|---|---|---|
| External client exploiting app | HTTP input/app process | App context, secrets, service calls, workload network |
| User running arbitrary CI/job | Scripts/processes in runner | Host mounts, tokens/caches, node co-tenancy, registry/CI identity |
| Tenant permitted to create Pods | Image/spec per RBAC/admission | Pod privileges, runtime class, RBAC, storage/network |
| Compromised ServiceAccount | Kubernetes API per grants | Permitted resources/namespaces/clusters |
| Compromised node agent | Host access per agent privileges | Node trust, CRI/kubelet, all co-resident workloads |
| Compromised registry/CI | Image artifacts and deployments | Every deployment that pulled/activated the artifact |
| Insider with cluster/cloud admin | Management-plane operations | Multiple namespaces/clusters/cloud assets |

An attacker may hold only a subset of the privileges above. Never assign capabilities without evidence.

### 3.4. Key Scoping Questions

- **Which assets?** PII, funds, secrets, registries, kubelet, control plane, image signers?
- **What is actually compromised?** Process/container, SA token, node kernel, API resource, or artifact?
- **Which boundary crossings are proven?** API call success, storage read/write, host-integrity alert, peer process execution?
- **Which peers were co-resident on the same node from T0 to containment?**
- **Which Pods on other nodes were reachable** via service DNS/network policies or shared credentials/PVCs?
- **Which Kubernetes/cloud IAM permissions could be used** from Pod A?
- **Was data actually accessed or merely theoretically reachable?**
- **Which logs are missing, deleted, or potentially attacker-controlled?**
- **Which containment reduces risk without destroying evidence?**

### 3.5. Signals Raising Node Investigation Priority

No single indicator proves host compromise, yet prioritize node investigation when observing:

- Evidence of unauthorized host-level process/kernel/CRI/kubelet modifications.
- High-privilege host agent or runtime socket accessed by an untrusted actor.
- Node OS/runtime file integrity changes outside approved maintenance.
- Kubelet/node identity credentials suspected of unauthorized use.
- Matching prerequisites for a node kernel/runtime CVE alongside exploitation indicators.
- Privileged Pod/`hostPath`/host namespaces created outside policy.
- Multiple independent workloads on the same node showing consecutive anomalous behavior.
- Host security sensors disabled concurrently with other anomalies (after ruling out outages/maintenance).

If an actor holds host-root or hypervisor-management rights, telemetry **solely from that host** may no longer be an independent trustworthy source. Gather evidence from control plane, CNI/cloud/network, remote logs, and trusted infrastructure.

## 4. Path Analysis Framework: From Foothold to Assets

### 4.1. Evaluating Each Edge in the Attack Graph

An edge `Pod A → Pod B` must specify:

| Field | Question |
|---|---|
| Edge type | Compute/node, network, API/identity, storage, or supply chain? |
| Prerequisite | Which permission/route/volume/token must exist? |
| Time validity | Did that permission/route/mount exist during the incident window? |
| Evidence | Current config, audit history, syscall/flow, IAM logs, forensic proof? |
| Outcome | Attempt, successful access, confirmed control, or unknown? |
| Confidence | How complete are coverage/source trust/clocks/context? |
| Impact | What can be read/modified/controlled? |
| Owner | Who verifies the rule/route and owns the risk decision? |

A network diagram showing two Pods can communicate proves only a **possible transmission path**, not that app B processed requests or that the attacker controls B.

### 4.2. Example Graph of Two Distinct Attack Paths

```mermaid
flowchart TB
  A["Pod A: suspicious app process"]
  T["SA token A mounted and possibly exposed"]
  API["Kubernetes API / RBAC"]
  DEP["Deployment B changed"]
  B["Pod B new revision"]
  NODE["Node X host kernel/CRI"]
  PEER["Pod C on Node X"]
  A -->|"Possible token access"| T
  T -->|"API call only if token valid/granted"| API
  API -->|"Audit-success if confirmed"| DEP
  DEP --> B
  A -.->|"Requires host boundary failure"| NODE
  NODE -.->|"Could affect host peers"| PEER
```

**Solid path:** Token → API → Deployment when request/authorization/success evidence exists. **Dashed path:** Container → kernel/node remains a hypothesis until node/root/runtime evidence appears. Never use API abuse as proof of kernel escape.

### 4.3. Exposure Windows Change Over Time

A RoleBinding revoked at T+15m may have been active at T0. A Pod rescheduled to node Y at T+30m does not mean it wasn't co-resident on node X earlier. A network policy deployed post-incident does not prove prior connections were blocked. Therefore capture **configuration history and effective windows**, not just current snapshots.

### 4.4. Importance of "Previously Existed"

Learners often run `kubectl get pods -o wide` post-incident and list current Pods as "co-resident at T0." That misses short-lived Jobs, terminated Pods, container restarts, and rescheduled workloads. Instead use:

- Historical Pod UID → node assignment if retained by the platform.
- Deployment/ReplicaSet/Job/CronJob history, Events, and API audit.
- Container runtime/node telemetry retention.
- Owner/cloud/node lifecycle logs and timestamps.
- Source confidence and time range.

If history is gone, record `INSUFFICIENT_EVIDENCE`; never invent Pod names to fill gaps.

### 4.5. A Granted Permission Can Be Abused from Elsewhere

If SA A's token is copied, API calls may originate from another IP/node or via a proxy. Do not attribute every API request by `user=system:serviceaccount:team:sa-a` to process A; inspect token/session audits, caller IPs, timestamps, resource scopes, audit stages, and provider identity claims where present. Network IPs may undergo NAT/egress gateway translation, introducing attribution uncertainty.

### 4.6. Prioritize by Consequence, Not Log Line Count

A single successful `get secret` request can carry higher impact than thousands of benign connections. One credible kernel integrity alert or compromised image signing key can widen scope dramatically despite low event volume. Use asset sensitivity, effective permissions, actual outcomes, and source trust to set scope.

## 5. Scope Inside the Pod: Processes, Containers, Volumes, and Localhost

### 5.1. When Process A Is Suspected Compromised

Start with the process tree rather than immediately declaring the whole Pod compromised:

```text
Pod UID: lab-pod-orders-01
Container app:
  /app/orders-api, UID 10001
    └── /bin/sh, PID 42, unexpected, exec success

Container sidecar:
  /usr/local/bin/telemetry-proxy, UID 1337

Pod-local shared resources:
  localhost network
  /tmp shared emptyDir between app and proxy?
  projected ServiceAccount volume?
```

Checklist to verify:

- Which file/secret paths did the app process open, and with a **success outcome**?
- Does the sidecar listen on a localhost control/admin endpoint?
- Is `shareProcessNamespace: true` enabled, or what is the actual PID namespace?
- Do containers share writable volumes or Unix sockets?
- Do app and sidecar hold separate tokens/identities or share the Pod ServiceAccount?
- Do sidecar logs show requests from the app?
- Was an ephemeral container added via the Kubernetes API?

Absent process/service/network/volume interaction evidence, the sidecar is **`EXPOSED_POTENTIAL` via Pod sharing**, not automatically `CONFIRMED_AFFECTED`.

### 5.2. Kubernetes Pod ServiceAccount Is Not a Linux UID

A Linux process running as UID 10001 can read a mounted ServiceAccount API token if filesystem permissions and mounts allow it. That SA's RBAC may permit reading/modifying resources outside the Pod. Conversely, a Pod with `automountServiceAccountToken: false` lowers exposure, yet still requires checking manually projected tokens, cloud workload identities, and app secret injections.

When assessing impact, separate:

1. **Linux credentials:** UID/GID/capabilities/user namespace.
2. **Kubernetes credentials:** ServiceAccount token, projected audience, RBAC grants.
3. **Cloud credentials:** workload identity federation, metadata endpoints, KMS grants.
4. **Application credentials:** database tokens, API keys, service mesh identities.

Breaching one boundary can pivot across a second token without escalating Linux privileges.

### 5.3. Never Measure Privilege Solely by `privileged`

A `privileged: false` container mounting a rootful Docker socket, sensitive `hostPath`, or dangerous capabilities still poses node risk. A `privileged: true` container creates broader blast radius per runtime/host setup, yet presence alone does not prove the attacker used it.

Inspect the **admitted** Pod spec and runtime context, not just Helm values; mutating webhooks, defaults, init/ephemeral containers, or deployment revisions may differ from source.

### 5.4. Pod Process/File/Network Evidence

| Evidence | Can state | Cannot state |
|---|---|---|
| Process `sh` exec success | Shell executed per source semantics | Host was taken over |
| Sensitive file open success | Process opened file successfully | Entire file was read/exfiltrated |
| Connect to unusual IP success | Socket/network route established per telemetry | Peer service was compromised |
| Credential change `EPERM` | Escalation attempt denied | Process became root |
| API `pods/exec` allowed | Client permitted to open exec session | Shell executed specific commands |
| Sidecar shared writable volume | File access path exists per permissions | Sidecar was modified |

### 5.5. Pod-Level Conclusion

A standard report block:

```text
Pod scope:
  CONFIRMED: unexpected app-child shell exec at T0.
  SUSPECTED: sensitive config accessed, purpose unresolved.
  EXPOSED: sidecar via Pod-local network/shared volume.
  UNKNOWN: token theft; file contents; sidecar integrity.
  NEXT: verify file outcome, network/request traces, SA mounts,
        sidecar checks and runtime sensor completeness.
```

Do not label all containers in a Pod compromised simply because they share networking; however, with confidential data, containment must account for cross-container risk.

## 6. Node Scope: When Must Host Trust Be Considered Threatened?

### 6.1. Container Escape Is a Hypothesis Requiring Evidence

An attacker may exploit a kernel/container runtime/CRI bug when prerequisites align; however, **a "shell spawned" alert is not a container escape**. Node compromise is evaluated from:

- Unauthorized host OS/CRI/kubelet process or configuration changes.
- Runtime socket/host mount access with outcome and permission proof.
- Evidence of host-level credentials used outside normal purpose.
- Kernel/LSM integrity signals, unexpected module/BPF activity per trusted instrumentation.
- Node security agent tampering correlated with other indicators.
- Other Pods on the same node showing unauthorized process/file modifications with a common cause.
- Cloud/node audit evidence of altered management-plane controls.

Node events can also reflect maintenance, debugging, or CNI/CSI/system agent activity; check approvals, timestamps, and provenance.

### 6.2. Where Do Host Privileges Commonly Appear?

| Asset/interface | Risk when accessed by unauthorized actor | What to verify |
|---|---|---|
| Docker/container runtime socket | Can control runtime/containers at daemon privilege | Mounted/accessible, actor, and API audit? |
| Host root filesystem path | Read/modify OS data/credentials per permissions | `hostPath` path/type, RO/RW, file activity |
| `hostPID`/`hostNetwork`/`hostIPC` | Alters process/network isolation assumptions | Actual Pod spec, approved system use case |
| `privileged`/broad caps | Opens kernel/host operation surface | Effective capabilities/LSM/observed ops |
| Kubelet credentials/config | Kubernetes node/control interactions | Node identity tokens/certs; protected audit |
| CNI/CSI DaemonSets | Host networking/storage access | Image digest, privileges, change history |
| GPU/device drivers | Shared kernel/device surface | Device mounts, isolation support/vendor advisories |
| VM hypervisor/VMM | Guest-host boundary and management | Runtime handler, host telemetry, VMM patch status |

**Never attempt** to access these interfaces in labs. Review configuration and evidence provided by platform security.

### 6.3. Distinguishing Host Exposure from Host Takeover

For instance, a Pod with a read-only `hostPath` `/var/log`: config shows a host file-access path was granted, not rights to modify kubelet/runtime. A Pod with a connectable Docker socket mount is a high-level exposure; a runtime API event creating a new unauthorized container is evidence of action. A node file integrity violation offers far stronger proof of host impact than a CVE scanner flagging a vulnerable kernel.

### 6.4. Shared Kernel vs. Isolated VM Sandboxes

In default Linux containers, same node means shared kernel. With Kata/microVMs, the guest kernel separates from the host kernel per implementation; with gVisor, userspace-kernel mediation differs from VM boundaries. Never rely solely on `runtimeClassName` to conclude host exposure; verify CRI handler mapping, guest/host versions, and co-residency. If instrumentation lives only on the host, guest syscall events may be incomplete—mark the blind spot.

### 6.5. When Host Control Is Suspected: Update Trust Assumptions

If credible evidence shows an attacker gained host-root/kernel authority:

1. List all workloads/containers that ran on the node during the impact window.
2. Check kubelet/CRI/node IAM/registry/CSI credentials that could have been reached.
3. Inspect host filesystems, volumes/mounts, and node-local network reachability.
4. Separate workloads actually tampered with from those **potentially exposed by an untrusted host**.
5. Collect independent logs from the API server, registry, cloud audit, CNI/remote collectors.
6. Decide node/identity containment with Incident Commander and service owners.
7. Plan node rebuild/reimage from trusted supply chain—never just "restart Pod."

Telemetry stored solely on that node may have been altered/deleted. Never rely on that node alone to conclude host integrity.

### 6.6. Is a Node Reboot/Agent Restart an Indicator or Maintenance?

A node reboot or dropped sensor heartbeat can stem from autoscalers/upgrades/kernel panics, network drops, or tampering. Cross-check:

- Maintenance/cloud provider events and instance lifecycle.
- Kubernetes Node conditions/Events.
- Agent deployment revisions/health.
- Audit of rights to modify DaemonSets/ConfigMaps/Nodes.
- Independent network flow/cloud logs.
- Host OS integrity evidence post-reboot.

Never infer "node compromised" from a 10-minute sensor Pod absence alone; equally, never infer "nothing happened" when the gap coincides with anomalous chains.

### 6.7. Classifying Node Trust

| Classification | Basis and response |
|---|---|
| **NODE_CONFIRMED_COMPROMISED** | Independent evidence host authority/integrity breached; treat node as untrusted |
| **NODE_SUSPECTED** | Severe indicators, lacking full forensic proof; restrict workloads/credentials and investigate |
| **NODE_EXPOSED** | High-risk host interface/privilege granted without evidence of misuse yet |
| **NODE_NO_INDICATOR_WITH_COVERAGE** | No host indicators seen within specific covered logs; does not "certify clean" |
| **NODE_VISIBILITY_GAP** | Logs/agents/retention/time insufficient; conservative risk-based response |

A node can escalate from `EXPOSED` to `CONFIRMED` upon new API/node integrity evidence. Update status and downstream peer impacts continuously.

## 7. Listing Co-Resident Workloads by **Time**, Not Just Current State

### 7.1. Common Mistakes When Inspecting a Node

`kubectl get pods -A -o wide` (if authorized) lists current Pods; it **does not reconstruct history** when:

- Short-lived Jobs Completed and were TTL-cleaned.
- Pods were deleted and recreated with the same name and new UID.
- StatefulSet Pods were rescheduled onto another node.
- Deployment rollouts replaced ReplicaSet/Pod instances.
- Nodes were reimaged or recycled.
- Container restarts created new container IDs inside the same Pod.

### 7.2. Historical Co-Residence Table

| Pod UID | Workload/tenant | Node | Started UTC | Ended UTC | Overlaps incident T0–T1? |
|---|---|---|---|---|---|
| `p-orders-01` | orders API | node-a | 08:00 | 10:30 | Yes |
| `p-cache-02` | cache worker | node-a | 07:30 | 09:20 | Yes |
| `p-batch-03` | report Job | node-a | 08:48 | 08:54 | Yes |
| `p-pay-04` | payments API | node-b | 06:00 | 11:00 | Different node |
| `p-orders-05` | orders replacement | node-b | 10:31 | 12:00 | Different node post-reschedule |

Suppose the **incident window is 08:45–09:15 UTC** on `node-a`. Report Job `p-batch-03` finished before the analyst ran queries at 10:00, yet still co-resided on `node-a` during the suspect window. Looking only at current Pods misses the exact workloads needing evaluation.

### 7.3. Overlap Formula

Using half-open intervals `[start, end)`:

```text
pod_start < incident_end
AND (pod_end is null OR pod_end > incident_start)
AND pod_node == suspect_node
```

This condition establishes **co-residence within the time window**, not compromise or shared host data. If time bounds are uncertain, use a conservative widened interval and document uncertainty.

### 7.4. Distinguish Node Name from Node Identity

Node names can be reused after node recreation/scaling events. For cloud instance lifecycles, include node UID/provider ID/instance ID (redacted if sensitive), host boot ID, and creation/deletion intervals. Never group a Pod from a newly provisioned `node-a` with an older `node-a` solely by name match.

### 7.5. Proper Peer Classification

- **Co-resident during incident:** Assess host exposure when node is compromised/suspected.
- **Same node outside interval:** Do not assume co-resident if evidence confirms strictly outside the window.
- **Different node yet shared data/API:** Still exposed via non-host paths.
- **System agent on node:** High privileges; represents an independent vector/asset.
- **Pods created post-containment:** Check node trust/recovery; never assume safe if host wasn't reimaged.
- **Missing historical Pods:** Record visibility gap; rely on API/cloud audits and retained runtime inventories.

### 7.6. Prioritization Among Peers

When host compromise is a strong hypothesis, prioritize:

1. Pods holding sensitive credentials/regulated data.
2. Privileged CNI/CSI/observability and node-local agents.
3. Public-facing workloads and services with external egress.
4. CI builders and runners holding artifact/signing privileges.
5. Shared PVC users, database clients, or backup agents.
6. Pods that recently restarted/rolled back or show correlated anomalies.

Final response order depends on business availability and the Incident Commander; lower-priority Pods are not certified unaffected.

## 8. Network Lateral Scope: Services, CNI, and Actual Traffic

### 8.1. "Can Connect" Differs from "Took Control"

In Kubernetes, default networking depends on CNI/NetworkPolicy/enforcement; many clusters permit broad Pod-to-Pod traffic absent policies. Yet network reachability must still be confirmed via topology/ACLs/identities and incident timestamps.

A flow `Pod A → Service B:443` proves traffic observed by the exporter, not:

- That B successfully processed the request.
- That B had a vulnerability or was exploited.
- That the payload carried commands, credentials, or customer data.
- Which specific backend Pod B received the flow if Service load balancing/NAT wasn't mapped.

### 8.2. Network Paths to Audit

| Path | Reachable assets | Evidence needed |
|---|---|---|
| Pod A → same-Pod localhost | Sidecar/app admin endpoints | Pod shared network, app/proxy logs |
| Pod A → sibling Pod same node | Service/Pod IP | CNI flows, network policies, destination app logs |
| Pod A → Pod on other node | Cluster Service/overlay network | Network identity, NAT/backend attribution |
| Pod A → Kubernetes API | RBAC-sensitive API actions | API audit + SA identity, not just TCP |
| Pod A → cloud metadata | Cloud credentials/instance identity | Reachability/flows and provider audit |
| Pod A → database/object storage | Customer data/integrity | DB/object access audits and identities |
| Pod A → egress proxy/internet | External endpoints | Proxy/flow logs, volume, timing, DNS |
| `hostNetwork`/system Pod → node services | Kubelet/metrics/admin services | Host network policies, approved access |

### 8.3. NetworkPolicy Does Not Automatically Cover Everything

NetworkPolicy is a Kubernetes API requiring CNI enforcement. `hostNetwork`, node-local traffic, service mesh sidecars, cloud metadata, or CNI-specific egress policies behave differently. To assess:

1. Identify the CNI/plugin and NetworkPolicy implementation.
2. Retrieve policy revisions **active at incident time**.
3. Read selectors and namespace labels **at that time**; could tenants edit labels?
4. Check ingress/egress, DNS, host services, and exceptions.
5. Compare actual flows/proxy/database audits rather than reading YAML alone.

### 8.4. NAT/Service IPs Require Historical Mapping

One Service IP can load balance across multiple backend Pods; one external NAT IP can represent many Pods; Pod IPs get reused. To attribute traffic to a specific *peer workload*, obtain historical Service → Endpoints/EndpointSlices, proxy/ingress logs, and Pod UID/time. If missing, report **service-level exposure** rather than guessing a backend Pod.

### 8.5. Network Access Evidence Levels

| Evidence | Appropriate conclusion |
|---|---|
| NetworkPolicy lacks default deny | Potentially broad route, subject to CNI |
| Egress socket connect attempt | Connection intent, success uncertain |
| CNI flow bytes > 0 | Traffic counted by exporter |
| HTTP 200 from destination | Request handled at HTTP tier, not proof of compromise |
| Destination app audit unauthorized action | Can confirm business/application impact |
| Process B exec following out-of-baseline request | Suspected RCE requiring forensic correlation |

### 8.6. Different Node Does Not Mean Out of Scope

If a stolen token calls the Kubernetes API, a compromised app can alter any Pod permitted by its RoleBinding; network routes also reach services on other nodes. This does not imply node B's kernel is compromised. Reports must clearly separate **cross-workload impact** from **node integrity**.

### 8.7. Never Run Network Scans from a Suspected Compromised Pod

Never run scanners, ping sweeps, port scans, or `curl` against sensitive endpoints from production Pods to "test reachability": doing so generates new traffic, pollutes forensic timelines, and violates access boundaries. Use policy/CNI flow logs, network topology, app audits, and owner-approved synthetic negative tests in sandboxes.

## 9. Kubernetes API, ServiceAccounts, and RBAC: Control-Plane Spread Paths

### 9.1. Why Is This Path Critical?

A valid ServiceAccount token with API grants lets a container process call the Kubernetes API. A Pod suffering RCE needs **no host-root** to read Secrets, patch ConfigMaps, alter Deployments, or create Pods within its RBAC/admission boundaries. Actual impact depends on verbs/resources/subresources, namespaces, admission policies, and token validity.

### 9.2. Analyzing a ServiceAccount's Privilege Graph

```mermaid
flowchart TD
  A["Process Pod A"]
  T["Mounted/projected SA token?"]
  U["ServiceAccount identity"]
  R["Role/ClusterRole + Binding"]
  API["Authorized Kubernetes API operations"]
  DATA["Secrets/ConfigMaps/PVC objects"]
  WL["Deployments/Pods/Jobs"]
  CR["Cluster-scoped resources / nodes"]
  A -->|"File access only if permissions permit"| T
  T -->|"Token validity, audience, TTL"| U
  U --> R --> API
  API --> DATA
  API --> WL
  API --> CR
```

**Verify four stages independently:** token accessible, token valid/used, authorization granted, API request succeeded. Seeing `serviceAccountName` in Pod YAML alone proves neither token theft nor usage.

### 9.3. Roles/Bindings Have Scope and Time Bounds

Analyze at minimum:

- Namespace `Role` and `RoleBinding`, cluster `ClusterRole` and `ClusterRoleBinding`.
- API verbs: `get`/`list`/`watch`, `create`, `update`, `patch`, `delete`, `bind`, `escalate`, `impersonate` per resource.
- Subresources: `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, `serviceaccounts/token` per RBAC.
- Whether Pod creation/modification permissions would be rejected by admission/PSA.
- Rights to modify namespace labels, admission policy objects, RuntimeClasses, or controllers that weaken guardrails.
- RoleBindings added/removed during the incident window; current state omits past grants.

Never "dump all cluster RBAC" using an under-privileged account; request sanitized exports from the platform owner.

### 9.4. Control-Plane Evidence

| Source | Signal | Limitations |
|---|---|---|
| Kubernetes audit `userInfo` | API principal authenticated by server | Could be used via a stolen token |
| `objectRef` + verb + stage | Requested resource/operation | `CREATE` may be denied; check response |
| `responseStatus.code` | HTTP/API result | `2xx` does not prove the Pod actually ran |
| Admission logs | Policy accepted/denied | Does not replace RBAC or runtime evidence |
| RBAC change audit | Grants modified over time | Grants do not prove usage |
| Controller revision events | Deployment/Job resource changed | Does not verify source actor intent |
| `TokenRequest`/cloud audit | Identity issued and remote usage | Never log raw tokens or `Secret.data` |

### 9.5. Sample Unauthorized API Timeline (Synthetic Data)

```text
T0  Pod A process executes unexpected shell
T1  SA identity team-a:worker requests get Secret in team-b -> 403
T2  Same SA requests patch Deployment team-a:billing -> 200
T3  Deployment template digest changes (audit records)
T4  Controller creates new Pod billing revision (audit + metadata)
T5  Pod process starts; node assignment confirmed

Scope:
  T1: attempted cross-namespace API access, denied.
  T2-T4: confirmed deployment resource change/rollout.
  T5: new workload execution; image trust/behavior requires review.
  Host kernel compromise: NOT established by this sequence.
```

HTTP codes are fixtures; a successful patch response requires checking `resourceVersion`/spec diffs and controller history. Never infer a Pod started from a Deployment patch if the ReplicaSet failed due to admission/scheduling errors.

### 9.6. Distinguishing SA Principal from Process A

Kubernetes audit sees principal `system:serviceaccount:team-a:worker`, not necessarily process A: the token may have been used elsewhere. To strengthen attribution:

- Timestamps/Pod UID/token mount access where available.
- Source address/egress proxy/node and NAT mapping.
- Workload identity token audience/TTL.
- API audit event sequence and Pod/node lifecycle.
- Whether credentials are shared across other Pods using the same SA.

Never assert "Pod A called the API" merely because an entire namespace shares one ServiceAccount.

### 9.7. Identity Containment Tiers

Defensive measures requiring approval:

1. Block issuing new tokens to suspected compromised workloads.
2. Narrow overly broad RoleBindings/Cloud IAM grants.
3. Revoke/rotate app credentials and address ServiceAccount tokens per platform semantics.
4. Pause automated deployments using the compromised principal.
5. Audit API writes/Secrets access across the entire time window and related namespaces.
6. Verify health of legitimate controllers before revoking access.

Never assume deleting a Pod revokes copied tokens. Kubernetes projected tokens follow TTL/validation semantics; revocation strategies vary by token type and cluster setup.

## 10. Cloud IAM, Metadata Endpoints, and Assets Outside Kubernetes

### 10.1. From Pod to Cloud Without Escaping the Node

Workloads can use cloud workload identity federation, instance roles, projected identity tokens, or application secrets to call KMS, object storage, databases, registries, and cloud APIs. If a process is compromised and the credential is usable, the attack path is:

```mermaid
flowchart LR
  P["Pod A process"]
  W["Workload identity / service token"]
  IAM["Cloud IAM principal / trust policy"]
  S["Storage / KMS / managed DB / compute APIs"]
  P --> W --> IAM --> S
```

No container escape is needed for this path; microVMs/`RuntimeClass` do not block authorized API abuse by the app.

### 10.2. Information to Audit

- Which cloud principal/role is bound to the Pod/SA?
- Trust conditions/audience/subject, TTL, and allowed service APIs?
- Is instance metadata access protected/restricted as designed?
- Is the principal shared across multiple Pods/nodes/clusters?
- Are KMS permissions encrypt/decrypt/sign or key administration?
- Which tenants reside in accessible object-store prefixes/buckets and database grants?
- What API actions, sources/times/outcomes, and resources appear in cloud audit?
- Is there credential misuse continuing after the Pod terminated?

### 10.3. Never Measure Cloud Scope from Kubernetes RBAC

An SA with `RBAC: no permissions` can still bind to a broad cloud IAM role. Conversely, an SA authorized to read Kubernetes Pods holds zero automatic cloud permissions. Inventory both permission sets independently and link them via federation configs.

### 10.4. Network Metadata and IAM

Cloud metadata endpoints can serve credentials or instance attributes depending on provider/platform. Reachability to metadata does not prove a token was stolen; requests/cloud audit credential usage raises confidence. NetworkPolicy/CNI/`hostNetwork` and managed metadata protections must be verified per provider. Never access real metadata endpoints in labs to "test" credentials.

### 10.5. When to Expand Scope Across Multiple Clusters

If a compromised cloud principal can deploy node pools, modify IAM, or read object stores shared across clusters, incident impact must cover those resources—even if kubelet nodes in other clusters remain intact. Similarly, compromised CI signing/registry tokens can affect future deployments across multiple clusters.

### 10.6. Sample Cloud Report

```yaml
# SYNTHETIC EVIDENCE — not an actual cloud provider audit record.
principal: workload-role-orders
source_workload: pod-orders-01
credential_access: EXPOSED_POTENTIAL
cloud_api_evidence:
  service: object-storage
  operation: ListObjects
  status: allowed
  time: "2026-12-14T09:02:30Z"
affected_prefix: "orders-reports/"
data_read_proven: false
shared_across_clusters: true
next_scope:
  - cloud_role_activity_across_regions
  - affected_object_metadata_and_access_audit
  - other_clusters_using_this_principal
```

A successful `ListObjects` proves listing per API semantics, **not downloading full object contents**. Determining data reads requires corresponding data-plane audits, which may have limited retention.

## 11. PVCs, Volumes, Caches, and Shared Data as Non-Network Spread Paths

### 11.1. When Process A Can Access a Volume

A Pod with an authorized mount can:

- Read/modify files on the PVC within filesystem permissions.
- Alter data read/written by workload B.
- Insert/modify artifacts processed by another job.
- Drop unexpected data into shared cache/artifact paths.
- Impact backups/snapshots or logs if backend/roles allow.

No privilege escalation is needed if volume permissions are already broad.

### 11.2. Access Modes Do Not Equal Authorization

Kubernetes PVC access modes like `ReadWriteOnce`, `ReadWriteMany`, or `ReadOnlyMany` govern mount semantics per storage drivers. They **do not express tenant-level read/write authorization**: RWX may share an NFS/SMB backend, while RWO does not automatically block two containers/Pods on the same node or specific filesystems from accessing mounted data. Rely on ACLs, UID/GIDs, storage credentials, mount flags, encryption, and CSI/backend enforcement.

### 11.3. Is File Propagation Impact or Compromise?

Suppose Pod A modifies a library/script on a shared artifact volume, and Job B later executes it. This can be **supply/input data tampering leading to workload impact** with zero node escape. Separate the evidence:

1. Did A have a writable mount per spec/permissions?
2. Did A have an actual successful write/rename on the artifact file?
3. Did file digest/mtime/inode change without valid provenance?
4. Did B read/exec that artifact afterward?
5. Was there an approved release/backup/maintenance touching the file concurrently?
6. Does B exhibit evidence of malicious execution?

Sharing a PVC alone does not prove B is compromised; confirmed malicious artifact execution can elevate B to `CONFIRMED_AFFECTED`.

### 11.4. Sensitive Mount Paths

| Resource | Impact path | Checks |
|---|---|---|
| Shared RWX PVC | Cross-Pod writes/reads | Access modes, backend ACLs, mount history |
| Pod-shared `emptyDir` | Cross-container files/sockets | Pod `volumes`/`volumeMounts` and permissions |
| `hostPath` | Host filesystem exposure | Effective path/RO/RW, Pod privileges |
| Secret/ConfigMap projection | Credential/config exposure | Mount scoping, file access metadata (no contents) |
| CSI driver node plugin | Host-level storage agent | Driver privileges, compromised-node trust |
| Build cache/artifact share | Supply-chain tampering across jobs | Per-tenant isolation, artifact digests/signatures |
| Backups/snapshots | Affected data persists beyond Pod lifetime | Snapshot access/retention, restore plan |
| Object storage | Cross-namespace/cluster data | Cloud IAM, bucket/prefix ACLs, and data audit |

### 11.5. Data Classification Can Rapidly Expand Scope

A benignly named `shared-cache` volume might hold multi-tenant artifacts or temporary credentials. The storage owner must confirm actual backend contents (without dumping secrets into chat) and readers/writers per timeframe. If unknown, mark `EXPOSED_POTENTIAL` at the highest justified classification and record uncertainty.

### 11.6. Mount Timing Also Matters

Job B may have mounted a PVC at 09:00 and unmounted at 09:10 while Pod A altered a file at 09:06. B no longer exists yet may have read the artifact. Inspect CSI mount history, Pod lifecycles, storage audit/backup metadata, and file operation events—not merely where the PVC is mounted right now.

### 11.7. Cautious Storage Containment

Never unmount production storage or mass-alter ACLs mid-write without an owner/backup/consistency plan. Measures to consider:

- Snapshotting/forensic preservation before edits where appropriate.
- Temporarily blocking new writers or isolating the compromised workload.
- Narrowing storage credentials/permissions per scope.
- Verifying downstream readers and data integrity before recovery.
- Blocking artifact cache propagation into CI/release pipelines.
- Cleaning/rebuilding caches from trusted sources; never reuse compromised artifacts.

## 12. Supply Chain, Registries, and CI/CD: Spreading via Artifacts Instead of Pods

### 12.1. Why Can Other Nodes Be Affected?

If an attacker obtains a registry push token, CI signing key, GitOps credentials, or write access to an artifact store, an image/config can be altered and rolled out across multiple workloads/nodes/clusters. Spread travels through the **control/supply chain**, not direct Pod-to-Pod networking.

### 12.2. Distinguishing Image Tags and Digests

| Attribute | Valid inference scope |
|---|---|
| Mutable tag `org/app:latest` | Can point to different artifacts over time |
| OCI digest `sha256:...` | Identifies manifest/artifact bytes per registry semantics |
| Image signature | Signer/integrity evidence when properly verified |
| SBOM | Component list per tool/scope/time; not guaranteed complete |
| Provenance | Build/source identity per attestation policy |
| Deployed digest on node | Evidence of artifact Pod pulled/ran (requires runtime/container status) |

Seeing the same tag on 100 Pods does not mean all 100 run identical digests. Obtain `imageID`/digests, deployment revisions, and rollout timestamps.

### 12.3. Supply-Chain Scoping Questions

1. Which tags or artifacts could the actor push/overwrite/delete?
2. When does registry audit record pushes/pulls/deletions/manifest updates?
3. Which image digests were approved pre-incident vs. used afterward?
4. Which artifacts did CI/GitOps deploy or roll back?
5. Do container runtime image IDs/digests differ across nodes?
6. Is signature verification enforced at API/promotion gates?
7. Which workloads/clusters share the same image/base layer/digest?
8. Could signing/provenance keys have leaked via a CI Pod?
9. Are build caches/artifacts shared between trusted releases and untrusted PR jobs?
10. Do registry replicas/caches retain suspect artifacts post-rollback?

### 12.4. Example Scenario

```text
T0: PR CI runner suspicious; it had an overprivileged registry push token.
T1: Registry audit shows a push to org/shared-base tag.
T2: Image digest for tag differs from signed approved digest.
T3: Deployment X on node-a pulls suspect digest.
T4: Deployment Y on node-b pulls same suspect digest.
T5: Workload Z still uses old approved digest.

Scope:
  X/Y: exposed/possibly affected by suspect artifact; inspect runtime.
  Z: not automatically affected solely because tag name matches.
  Nodes A/B host kernels: not proven compromised by digest deployment.
  Registry/signing account: investigate separately.
```

### 12.5. Never Treat Image CVEs as Proof of Exploitation

A CVE scanner flagging an image or host kernel raises risk assessment yet **does not prove** attacker exploitation. Inventory affected versions, prerequisites, runtime indicators, and advisories. During suspected compromises, urgent patching/mitigation may still be warranted before proving the exploit chain, while keeping reporting language accurate.

### 12.6. Supply-Chain Containment

Approved measures include locking/quarantining suspect digests, revoking registry push/signing credentials, pausing promotion/releases, reconciling signed artifacts, pinning digests, and rebuilding from trusted sources. **Never immediately delete artifacts/logs** needed for forensics. Recovery requires verifying signatures/provenance/CI role separation across all connected environments.

## 13. Evidence Sources for Scope Assessment

### 13.1. Evidence Matrix

| Question to answer | Priority source | Blind spots/risks |
|---|---|---|
| What did the initial Pod process do? | Node runtime/eBPF/audit events, app logs | Event drops, host compromise, VM guest blindness |
| What was Pod/container identity at T0? | CRI metadata, Pod UID/node/time cache | Deleted Pods, ID reuse, stale cache |
| Which other Pods shared the node at T0? | Historical scheduling/API audit/Pod lifecycle | Current `get pods` incomplete |
| Is host/kernel compromised? | Node integrity, remote EDR/cloud logs, trusted forensics | Local logs may be tampered |
| Was another Pod contacted? | CNI flows, ingress/proxy, destination app logs | NAT/Service/backend ambiguity |
| Was the K8s API token abused? | API audit, RBAC history, SA token metadata | Bearer token reuse, incomplete logging |
| Were cloud services touched? | Cloud IAM/data-plane audit, identity mapping | Provider audit scope/retention |
| Was a shared PVC affected? | Pod volume mounts, CSI/FS audit, file integrity | Missing historical mounts/backend ACLs |
| Was image supply chain affected? | Registry audit, signing/provenance, digest inventory | Mutable tags, caching/replication |
| Were credentials exported? | Restricted secret access logs, proxy/IAM audit | Absence of logs is not proof of no theft |
| Is agent coverage trustworthy? | Sensor heartbeats/drops, collector queue stats | Attacker controls host, clock skew |

### 13.2. Evidence Grading (By Source Quality, Not Mechanical Points)

- **Direct, independent, clear outcome:** Successful cloud audit by principal; API audit patch response + resource diff; signed remote host integrity evidence.
- **Direct yet incomplete attribution:** Pod-level CNI flow without process; file open without read bytes; host sensor post suspected root compromise.
- **Config/intended permission:** RBAC RoleBinding, PVC spec, NetworkPolicy, RuntimeClass; shows possible paths, not actions.
- **Alert/inference:** Detection rule, anomaly score, correlated suspicious chain; requires verifying event semantics.
- **No evidence:** Missing logs, expired retention, failed probes; must mark unknown.

Never "sum sources" to force `CONFIRMED` if all trace back to one broken collector or one flawed field.

### 13.3. Building an Evidence Registry

```yaml
# DOCUMENTATION-ONLY evidence registry: contains no raw secrets.
incident_id: IR-SCOPE-LAB-007
evidence:
  - id: EV-001
    type: process_exec
    source: runtime-sensor-node-a
    event_time: "2026-12-14T08:47:00Z"
    ingested_time: "2026-12-14T08:47:02Z"
    pod_uid: p-orders-01
    outcome: success
    provenance: restricted-event-ref-001
    quality: partial-process-ancestry
  - id: EV-002
    type: kubernetes_api_audit
    source: control-plane-audit
    event_time: "2026-12-14T08:49:30Z"
    principal: "system:serviceaccount:orders:orders-sa"
    resource: deployments
    verb: patch
    outcome: forbidden
    provenance: restricted-event-ref-002
    quality: verified-api-response
preservation:
  owner: security-ir
  access: restricted
  contents_redacted: true
  retention: per-approved-incident-policy
```

Never place raw ServiceAccount tokens, `Secret.data`, kubeconfigs, cloud keys, customer PII, or packet payloads in the registry. `provenance` should reference an access-controlled evidence store.

### 13.4. Evidence Timestamps and Hashes/Chain of Custody

Save event occurred time, ingest time, node boot ID/clock offset (when available), source ID, exporter version, and bundle checksums/hashes per forensic process. Checksums safeguard *collected file integrity*, not whether the sensor captured every event. Copying artifacts must be done by authorized forensic staff, minimizing exposure of sensitive contents and logging every handler and timestamp.

### 13.5. Source Independence Matters When Node Takeover Is Suspected

If an attacker may control the node OS, local node log files can be altered or absent. Cross-check against off-node Kubernetes API audits, infrastructure CNI/network telemetry, cloud IAM events, immutable registry history, and trusted external collectors. A host-local log showing "no attacker" cannot rule out node compromise.

### 13.6. Avoid Corrupting Timelines During Collection

Running `kubectl exec` into a suspect Pod, reading Secrets directly, spawning debug containers, or SSHing onto nodes alters process/filesystem logs and can trigger rotations/restarts. Real forensics require approved procedures/recorded actions; labs analyze metadata/fixtures only.

## 14. Reconstructing Timelines: Accurate Identity Joins and Chronology

### 14.1. Two Types of Time

**Event time** records when activity occurred at the source; **ingest time** is when the collector/SIEM received it. With a 4-minute queue lag, a network flow arriving at SIEM after Pod deletion does not mean traffic occurred after the Pod died. Build timelines by event time with clock skew/quality notes, retaining ingest time to detect lags/gaps.

### 14.2. Standalone IDs That Are Insufficient Alone

| Key | Strength | Why still error-prone |
|---|---|---|
| Pod name | Easy to communicate | Reused across recreates |
| Pod IP | Useful for flow inspection | Reused; NAT/Services mask IPs |
| Container ID | Identifies container instance | Changes on restart; prefixes can collide |
| Host PID | Joins process events | PID reuse, distinct PID namespaces |
| Pod UID | Identifies one Pod instance | Needs history once Pod deleted |
| Node name | Useful for co-residence | Recreated nodes can reuse names |
| ServiceAccount name | RBAC principal label | Multiple Pods share SA; tokens stolen/reused |
| Image tag | Distribution label | Mutable; does not identify actual bytes |
| Image digest | Artifact identity | Does not prove digest ran successfully |

### 14.3. Recommended Join Keys

```text
Process event:
  cluster + node UID/boot ID + host PID + PID namespace +
  process start time + container ID + event time

Pod identity:
  cluster + Pod UID + container ID + node assignment interval

Network flow:
  event time + 5-tuple + CNI endpoint/Pod UID +
  NAT/service/backend mapping where available

Kubernetes API:
  auditID + event time + userInfo + objectRef +
  operation + responseStatus + resource UID when available

Storage:
  PVC/PV/backend volume ID + mount interval +
  process/file/inode evidence + storage principal
```

Never invent missing IDs or join solely on `namespace=prod`; if unmapped, keep `attribution: partial`.

### 14.4. Docker/containerd Restarts and Pod Lifecycles

A Pod with `restartCount` 3 may span multiple container IDs, rootfs mounts, and process histories. Inspecting an event at T0 requires matching the **exact container instance**, not grabbing current `.status.containerStatuses[0].containerID` for all past events. Runtime lifecycle history, CRI logs, or collector caches are required.

### 14.5. Node Boot IDs and Forensic Clock Offsets

Host kernel PIDs wrap/reuse after reboots; monotonic timestamps reset per boot. Converting relative timestamps to UTC wall time requires keeping offsets/versions to avoid misordering. Kubernetes API servers may run on different clocks than nodes and CNI exporters. Even a few seconds of skew can invert shell/file/connect order and fabricate non-existent causality.

### 14.6. Kubernetes Edge Cases

- **Init containers:** Run prior to app; artifacts/volumes can persist after init exits.
- **Ephemeral containers:** Added via `pods/ephemeralcontainers`; require audit review.
- **Static Pods:** Managed by kubelet from host manifests; bypass standard API CREATE admission paths.
- **HostNetwork Pods:** Distinct Pod IP and network identity; may use node IP.
- **VM-based sandboxes:** Host sensors may observe only the VMM, missing guest execs.
- **Controller Pods:** Deployment/StatefulSet/Job desired state and actual Pod state are separate events.
- **Kubernetes Events TTL:** Not a complete, reliable historical archive.

### 14.7. Concluding When Metadata Is Missing

Example: `flow: 198.51.100.20:443` while `node-a` hosted five Pods yet CNI endpoint identity is missing: classify as a **node/flow-level observation** rather than pinning Pod A to fit a preferred narrative. Expand checks across egress-capable Pods or app/proxy logs while preserving uncertainty.

## 15. Evidence-Driven Scope Expansion and Narrowing

### 15.1. Breadth-First Traversal Along Attack Paths

Do not scope "everything" in minute one. Start from initial foothold and evaluate edges:

1. **Pod-local:** process → sibling container via localhost/volumes.
2. **Node:** privileges/host mounts/runtime sockets/kernel compromise indicators.
3. **Co-residents:** Pod UID intervals on the suspect node.
4. **Network:** actual destinations and policy reachability to peer workloads.
5. **API/identity:** SA/RBAC, successful API operations, cloud IAM.
6. **Data:** PVC/cache/DB/object storage access and downstream consumers.
7. **Supply chain:** registry/CI artifacts, image digests, other deployments.
8. **Broader plane:** node/cluster/region/account scope if control-plane/shared credential evidence emerges.

Each edge tracks status `not_checked`, `exposed`, `observed_success`, `denied`, `unknown` and its next evidence owner.

### 15.2. Determining Affected Assets

| Condition | Typical scope classification |
|---|---|
| Successful unauthorized change to Deployment B via audit/resource diff | Workload B **`CONFIRMED_AFFECTED`** in desired state |
| Flow A→B with bytes yet no server-side unauthorized action | B is **contacted/exposed**, not automatically compromised |
| Confirmed host-root on `node-a` | All co-resident Pods/host credentials **at risk**; per-Pod compromise may remain unknown |
| Shared RWX volume writable by A, zero write records | Readers/writers **`EXPOSED_POTENTIAL`** |
| Confirmed malicious file write consumed/executed by B | B **`CONFIRMED_AFFECTED`** per artifact execution evidence |
| ClusterRoleBinding grants broad perms, zero API usage evidence | Control-plane **`EXPOSED_POTENTIAL`**, check token accessibility |
| Confirmed registry artifact tampering and digest deployed to X/Y | X/Y **artifact-exposed**, runtime impact needs evidence |
| Zero host indicators during sensor outage | **`INSUFFICIENT_EVIDENCE`** to rule out host compromise |

### 15.3. Reporting Two Scope Sets

Best practice maintains both:

- **Observed impact set:** Assets with evidence of unauthorized actions or breached integrity/access.
- **Precautionary exposure set:** Assets with reachable paths/credentials/co-residence and high consequence, even before confirmed impact.

The second set drives precautionary rotation/containment under uncertainty; the first drives factual reporting and customer impact declarations.

### 15.4. Risk Tiers for Containment Decisions

```text
Tier 0: Verified current app-only anomaly; low-impact data,
        no lateral indicators with adequate monitoring.
Tier 1: Cross-Pod reachability/identity/storage exposure,
        no confirmed misuse.
Tier 2: Successful unauthorized API/data action outside initial Pod.
Tier 3: Credible host integrity compromise or privileged control.
Tier 4: Confirmed multi-node/cluster/cloud/registry control-plane impact.
```

This is an **illustrative scale**, not a replacement for organizational severity taxonomies. A Tier 1 credential reaching ultra-sensitive assets may still demand urgent response; never automatically rank Tier 2 below an incident involving high data classification.

### 15.5. Rules Against Premature Scope Narrowing

Never drop a node/tenant from scope merely because:

- No alerts fired while the sensor was offline.
- The Pod was deleted and disappeared from `kubectl get pods`.
- Current NetworkPolicy denies traffic, if unapplied pre-incident.
- ServiceAccount RoleBinding was revoked after T0.
- Image tag currently points back to a safe digest.
- The node was reimaged and local logs vanished.
- A Pod of the same name is currently Running and healthy.
- One API endpoint returned `403` without checking all other granted routes.

### 15.6. Responsible Scope Reduction Criteria

Narrow scope when sufficient evidence proves an access path **did not exist during the incident window**, or independent logs/forensics with reliable coverage confirm zero related actions. Retain residual unknowns and reopen if new evidence surfaces.

### 15.7. Output Evidence Matrix

```yaml
# SYNTHETIC scope decision, not a policy engine.
incident_id: IR-SCOPE-LAB-007
source_pod_uid: p-orders-01
window_utc: ["2026-12-14T08:45:00Z", "2026-12-14T09:15:00Z"]
scope:
  p-orders-01:
    status: CONFIRMED_AFFECTED
    evidence: [EV-001]
  node-a-host:
    status: INSUFFICIENT_EVIDENCE
    evidence: ["kernel-sensor-gap-5m"]
  p-cache-02:
    status: EXPOSED_POTENTIAL
    evidence: ["same-node-overlap"]
  team-b-deployment:
    status: NOT_OBSERVED_IN_SCOPE
    evidence: ["api-patch-attempt-denied"]
    warning: "only audited API operations assessed"
  shared-reports-pvc:
    status: EXPOSED_POTENTIAL
    evidence: ["shared-rw-access"]
next_evidence:
  - "node-integrity-from-independent-source"
  - "storage-write-history"
  - "cloud-and-kubernetes-api-usage"
```

A `NOT_OBSERVED_IN_SCOPE` status on one resource must never erase unchecked risk paths elsewhere. Separate direct evidence from assumptions clearly.

## 16. Containment: Curb Spread Without Destroying Evidence or Service

### 16.1. One Action Can Trigger Broad Consequences

Commonly cited operations—deleting Pods, cordoning/draining nodes, blocking network egress, revoking ServiceAccounts, stopping CI runners, or quarantining images—all carry **operational side effects**. They can wipe ephemeral evidence, trigger controllers to spin up replacement Pods, corrupt in-flight transactions, or leave storage/CSI detaches incomplete.

This lesson presents a **decision playbook**, not instructions for learners to run containment on production.

### 16.2. Options by Spread Path

| Risk path | Containment to consider (requires approval) | Pitfalls |
|---|---|---|
| Suspected Pod app RCE | Restrict ingress/egress, isolate workload, preserve evidence | Deleting Pod destroys evidence; restart loops repeat flaw |
| SA token/API abuse | Narrow RBAC/revoke credentials, monitor API | Breaks legitimate controllers; copied tokens may stay valid |
| Host/node compromise | Cordon/fence/isolate node; rebuild post-forensics | Draining can relocate compromised workloads |
| Cross-tenant PVC writes | Restrict writer/storage ACLs, snapshot data | Risks data corruption/availability issues |
| Unexpected peer networking | Enforce policy/firewall at exact source/destination | Policy may miss `hostNetwork`/NAT |
| Registry push compromise | Revoke push keys, freeze promotion, pin digests | Early artifact deletion destroys forensic trace |
| Shared CI runner | Pause untrusted job queues, disable shared secrets | Build/release pipeline outage |
| Cloud IAM misuse | Revoke/rotate scoped roles/keys, explicit deny | Impacts multi-cluster apps/services |
| Sensor tampering | Restore independent visibility, lock down agent configs | Never trust logs under potential attacker control |

### 16.3. Cordon, Drain, and Delete Differ

- **Cordon** marks a node unschedulable for new Pods per scheduler semantics; **does not stop running Pods**.
- **Drain** attempts Pod eviction honoring PDBs, controllers, DaemonSets, and local storage; can reschedule workloads onto other nodes—dangerous before blocking compromised artifacts/identities.
- **Delete Pod** removes the Pod object/triggers controller replacement per owner; revokes no copied tokens and guarantees no host trust.
- **Network isolate/fence** cuts access yet can also sever control-plane/forensics/monitoring.
- **Reimage/reprovision** restores host trust far better than restarting apps, yet requires preserving evidence per IR.

Never run `kubectl drain NODE --force --ignore-daemonsets` as a lab command; it alters clusters and can affect other tenants.

### 16.4. Illustrative Containment Sequence

For a Pod suspected of RCE + API token exposure:

1. Incident Commander classifies sensitive data and availability constraints.
2. Capture/snapshot minimal authorized evidence; establish Pod UID/time/node.
3. Block further suspicious ingress/egress with the network owner.
4. Restrict/revoke exposed IAM/RBAC tokens while assessing legitimate workloads.
5. Review node trust; if node is suspected, scope historical Pods and migrate only onto clean images/credentials.
6. Audit PVCs/shared caches and cloud API activity.
7. Deploy patched images/configs on trusted infrastructure.
8. Verify containment and update the scope report.

Actual sequence can invert when ongoing exfiltration forces immediate containment; document the decision and rationale rather than waiting for complete forensics.

### 16.5. Emergency Exceptions Policy

If an essential workload temporarily requires broader credentials/RBAC/networking, the exception must:

- Have an accountable owner and approver.
- Be scoped by identity, namespace, workload, and duration.
- Document compensating controls, telemetry, and data sensitivity.
- Carry an expiry/review trigger.
- Never grant `cluster-admin` merely to fix a `Forbidden` error.
- Never rely on tenant-mutable labels/annotations to bypass policy.

### 16.6. Maintaining Traceability During Containment

Every action should log:

```text
Action ID:
  ...
Actor/approver:
  ...
Time UTC:
  ...
Target Pod UID / node UID / SA / cloud principal:
  ...
Why:
  ...
Evidence before action:
  ...
Expected side effects:
  ...
Rollback/restore conditions:
  ...
Verification after action:
  ...
```

Never print credential material in action logs; record references to the evidence store.

## 17. Restoring Trust Across Nodes and Workloads

### 17.1. Why Restarting Containers Is Insufficient When a Node Is Compromised

If an attacker controlled the host kernel/runtime/kubelet or host filesystem, restarting a container still runs on the same compromised node/agent/image cache/trust root. You must:

- Investigate and preserve evidence per IR.
- Rebuild/reprovision the node from trusted base images and tooling.
- Patch host kernel/CRI/CNI/CSI/VMM and rotate node identities as needed.
- Recreate workloads from signed/pinned images and GitOps source-of-truth.
- Revalidate admission/RBAC/NetworkPolicy/runtime classes.
- Audit all credentials accessible to the node before returning it to service.

A "healthy new node" does not prove leaked cloud secrets/tokens were revoked; identity and data-plane recovery must proceed in parallel.

### 17.2. Trust Anchors and Rotation

| Trust asset | When to consider rotating/replacing |
|---|---|
| App API tokens/DB passwords | If process could have read them or misuse evidence exists |
| Kubernetes SA tokens/grants | If mounted/used without authorization or scope was overly broad |
| Cloud workload roles/federation | If principal accessed beyond expected workload |
| Registry push tokens | If issued to a suspect CI job/Pod |
| Image signing keys | If signing pipeline/key material could have been accessed |
| Node kubelet credentials | If host compromise could have reached them |
| CSI/storage credentials | If node/Pod held broad mount/driver rights |
| KMS key policies | If unauthorized key usage/role control detected |

Never blindly "rotate every secret cluster-wide" without impact analysis: doing so can cause outages without eliminating the leak vector. Use exposure inventories + prioritization + coordinated rotation.

### 17.3. Workload Restarts on Clean Nodes Still Require Checks

1. Image digest and signature/provenance.
2. ServiceAccount/IRSA/workload identity scope.
3. Pods scheduled onto approved node pools/`RuntimeClass`.
4. Volumes/PVCs sourced from verified clean data.
5. NetworkPolicy/CNI enforcement and egress.
6. Sidecars/init containers and admission mutations.
7. Runtime monitoring hooks/alerts on the new node.
8. App smoke tests/data integrity and affected customers.

### 17.4. When Shared Caches/Artifacts Are Suspected Modified

Quarantine suspect artifacts by digest, verify producer/signatures, preserve forensic copies, rebuild caches from trusted inputs, and scan downstream consumers. Never reuse artifacts merely because the Pod moved to a clean node; supply-chain inputs could still be malicious.

### 17.5. Registry/Image Restoration Is Two-Way

Pointing a tag back to an older digest **does not automatically revert** Pods running the suspect digest. Conversely, rolling back a Deployment might pull an older digest from cache or registry—verify that older digest is trusted. Inventory runtime image IDs alongside GitOps desired state.

### 17.6. Confirming Restoration

Recovery conclusions span multiple layers:

| Layer | Evidence |
|---|---|
| **TRUST_ROOT_RECOVERED** | Node/cluster/CI components reprovisioned/verified per SOP |
| **IDENTITIES_ROTATED** | Affected credentials revoked/rotated and grants corrected |
| **DATA_INTEGRITY_VERIFIED** | PVC/DB/artifacts inspected/restored with owner sign-off |
| **WORKLOADS_REDEPLOYED** | Pinned approved digests, right admission/runtime/network |
| **OBSERVABILITY_RESTORED** | Sensors/audit/CNI/cloud logs healthy, drops/latency measured |
| **INCIDENT_SCOPE_UPDATED** | Affected/exposed sets and residual uncertainty published internally |

Never equate `kubectl get pods` showing `Running` with all layers restored.

## 18. Communicating Incident Scope and Privacy

### 18.1. Reporting to Three Audiences

- **Incident Commander/SOC:** Evidence IDs, confidence, affected/exposed assets, gaps, containment decisions, immediate owner actions.
- **Platform/application owners:** Pod UID/node/time, rollouts, SA/PVC/network dependencies, SLOs, and approved recovery actions.
- **Business/privacy/legal:** Data classes, confirmed vs. suspected impact, customer-facing availability, notification decision ownership, uncertainty.

Never send full node forensics/Secret dumps to broad mailing lists.

### 18.2. Avoiding Overstated Conclusions

| Overstatement | Better phrasing |
|---|---|
| "Attacker owns the whole node because web Pod has a shell" | "Unexpected shell confirmed in Pod; no host compromise evidence yet, checking host indicators" |
| "Entire namespace hacked because RBAC is broad" | "RBAC creates exposure to several resources; audit has not confirmed all were used" |
| "No logs seen so zero lateral movement" | "Within covered sources from T0–T1, none observed; an 8-minute sensor gap exists" |
| "Same node = all Pods compromised" | "Co-resident Pods have potential host exposure; per-Pod impact requires further evidence" |
| "2 GB flow = 2 GB customer data exfiltrated" | "Exporter logged 2 GB outbound; payload content/owner undetermined" |
| "Image tag rolled back so every Pod is clean" | "Tag restored; runtime digests still need inventorying and suspect Pods replaced" |

### 18.3. Non-Speculative Executive Summary Template

```text
Incident: IR-SCOPE-LAB-007 (synthetic)
Initial foothold: orders Pod p-orders-01, node-a, T0 08:47 UTC.
Confirmed: unexpected process exec in app container.
Suspected: sensitive file access and unusual egress, content unknown.
Potential scope:
  - Co-resident Pods p-cache-02/p-batch-03 during T0-T1.
  - Shared reporting PVC and reachable service B.
  - Orders ServiceAccount and its granted resources.
Not established:
  - Host kernel compromise.
  - Any other Pod's process compromise.
  - Secret theft, customer data exfiltration.
Visibility gap: node sensor missing events during an interval.
Decisions: restricted containment and independent evidence requests.
Next update: after Kubernetes/cloud audit and storage review.
```

This is a training template and does not confirm any real incident.

### 18.4. Privacy and Notifications

Determine requirements by data classification, contracts, real laws/regulations, and organizational policy; never deduce legally required breach notifications purely from technical potential exposure. Privacy/legal/compliance owners decide notifications based on facts, obligations, and legal deadlines. Technical reports must supply clear confirmed/suspected/unknown distinctions without distorting facts for PR convenience.

### 18.5. Periodic Updates Based on Evidence

Whenever scope changes, record reason, evidence source, affected customers/workloads, containment/restore status, next decisions, and approver. Never overwrite prior timeline entries without preserving audit history; postmortems need to know why each decision made sense at that moment.

## 19. Synthetic Evidence Set for All Labs

### 19.1. Context

A company operates namespaces `orders`, `reports`, and `payments` in a fictional cluster `sandbox-k8s`. Runtime detection alerts on an unexpected shell in Pod `p-orders-01` on `node-a` at **08:47 UTC, December 14, 2026**. The initial investigation window is **08:45–09:15 UTC**; containment may extend longer yet must be defined separately.

IDs/timestamps/IPs below are **training data only**; IPs belong to TEST-NET (RFC 5737). They represent no real infrastructure and contain zero credentials.

### 19.2. Historical Pod Placement

| Pod UID | Namespace/workload | Node | Start UTC | End UTC | Notes |
|---|---|---|---|---|---|
| `p-orders-01` | orders / orders-api | node-a | 08:00 | 10:30 | Initial foothold |
| `p-cache-02` | reports / cache-writer | node-a | 07:30 | 09:20 | Shares RWX PVC |
| `p-batch-03` | reports / short-job | node-a | 08:48 | 08:54 | Deleted before analyst queried |
| `p-pay-04` | payments / pay-api | node-b | 06:00 | 11:00 | Different node, receives service traffic |
| `p-orders-05` | orders / replacement | node-b | 10:31 | 12:00 | Different Pod instance post-incident |
| `p-agent-06` | kube-system / CSI agent | node-a | 06:00 | 12:00 | System agent with host integrations |
| `p-search-07` | search / read-only service | node-c | 06:00 | 10:00 | Reachable via cluster Service |
| `p-pay-08` | payments / batch signer | node-d | 09:30 | 10:15 | Outside initial interval |

Start/end times represent Pod lifetime bounds, **not proof of Pod impact**. Node IDs assume the same instance within this fixture; real life requires node UIDs/provider IDs to guard against reuse.

### 19.3. Credentials and Storage (Metadata Only)

```yaml
# OFFLINE FIXTURE: credential values deliberately absent.
identities:
  orders-sa:
    mounted_in: [p-orders-01]
    k8s_permissions:
      - "get pods in orders"
      - "patch deployments in orders"
    cloud_role: orders-storage-reader
  reports-sa:
    mounted_in: [p-cache-02, p-batch-03]
    k8s_permissions:
      - "get configmaps in reports"
    cloud_role: none
  payments-sa:
    mounted_in: [p-pay-04]
    k8s_permissions: []
    cloud_role: payments-api-only

storage:
  reports-rwx-pvc:
    mounted_by:
      p-orders-01: read-only
      p-cache-02: read-write
      p-batch-03: read-write
    classification: internal-reports
  payments-private-pvc:
    mounted_by:
      p-pay-04: read-write
    classification: regulated

network:
  orders-api-to-pay-api:
    policy: allowed
    destination: "198.51.100.20:443"
  orders-api-to-search:
    policy: denied
  orders-api-to-kubernetes-api:
    policy: allowed
```

**Note:** `reports-rwx-pvc` exposes reports jobs per permissions/data, yet in this fixture the orders Pod holds only a **read-only mount**; do not infer orders modified the volume without another write path. `orders-sa` can patch Deployments in **orders**, not automatically in `payments`.

### 19.4. Chronological Event Set

```jsonl
{"id":"E01","time":"2026-12-14T08:47:00Z","source":"runtime","kind":"process.exec","pod_uid":"p-orders-01","container_id":"c-orders-01","action":"execve:/bin/sh","outcome":"success"}
{"id":"E02","time":"2026-12-14T08:47:05Z","source":"runtime","kind":"file.open","pod_uid":"p-orders-01","path":"/app/config/private.yaml","outcome":"success","bytes_read":"unknown"}
{"id":"E03","time":"2026-12-14T08:48:00Z","source":"cni","kind":"network.flow","pod_uid":"p-orders-01","dst":"198.51.100.20:443","bytes_out":2048,"backend_pod_uid":"unknown"}
{"id":"E04","time":"2026-12-14T08:49:30Z","source":"k8s-audit","kind":"api.request","principal":"system:serviceaccount:orders:orders-sa","resource":"deployments","namespace":"orders","name":"orders-worker","verb":"patch","http_status":200}
{"id":"E05","time":"2026-12-14T08:50:00Z","source":"k8s-resource-history","kind":"deployment.diff","namespace":"orders","name":"orders-worker","change":"image_digest_changed","authorized_change":"none-recorded"}
{"id":"E06","time":"2026-12-14T08:51:15Z","source":"k8s-audit","kind":"api.request","principal":"system:serviceaccount:orders:orders-sa","resource":"secrets","namespace":"payments","verb":"get","http_status":403}
{"id":"E07","time":"2026-12-14T08:52:10Z","source":"runtime","kind":"process.credential_change","pod_uid":"p-orders-01","request":"setresuid(euid=0)","outcome":"EPERM"}
{"id":"E08","time":"2026-12-14T08:53:05Z","source":"storage-audit","kind":"file.write","principal":"reports-sa","volume":"reports-rwx-pvc","path":"/reports/daily.csv","outcome":"success","exact_pod_uid":"unknown"}
{"id":"E09","time":"2026-12-14T08:54:00Z","source":"node-sensor-health","kind":"coverage.gap","node":"node-a","duration_sec":180,"start":"2026-12-14T08:54:00Z"}
{"id":"E10","time":"2026-12-14T08:57:30Z","source":"registry-audit","kind":"image.pull","pod_uid":"p-worker-09","digest":"sha256:APPROVED_DIGEST_FIXTURE","outcome":"success"}
{"id":"E11","time":"2026-12-14T09:03:00Z","source":"cloud-audit","kind":"objectstorage.ListObjects","principal":"orders-storage-reader","outcome":"success","bucket":"demo-orders"}
{"id":"E12","time":"2026-12-14T09:10:00Z","source":"cni","kind":"network.policy","pod_uid":"p-orders-01","destination":"search-service","outcome":"denied"}
```

**Intentional interpretation traps:** E03 records bytes without backend Pod UID; E04/E05 confirm Deployment desired-state change without proving the new Pod ran; E06 was denied; E07 returned `EPERM`; E08 attributes only to shared `reports-sa`, not exact Pod; E09 introduces a blind interval; E10 involves an unlisted Pod UID and an illustrative digest, not assignable to the suspect rollout; E11 is solely `ListObjects`; E12 was denied. Never fill missing facts with imagination.

### 19.5. Conclusions Permitted by the Fixture

| Asset | Provisional conclusion | Basis |
|---|---|---|
| Pod `p-orders-01` | `CONFIRMED_AFFECTED` in unexpected process/API-change scenario | E01, E04/E05 assuming no approved change |
| Deployment `orders/orders-worker` | `CONFIRMED_AFFECTED` desired state | E04 API response + E05 diff |
| Node `node-a` host integrity | `INSUFFICIENT_EVIDENCE` | No host takeover proof, E09 gap |
| Pods `p-cache-02`, `p-batch-03` | `EXPOSED_POTENTIAL` via co-residence | Historical overlap, no compromise evidence |
| CSI agent `p-agent-06` | `EXPOSED_POTENTIAL` node-level/privileged workload | Historical node co-residence, high-privilege sensitivity |
| Pod `p-pay-04` | Contacted/exposed at network level, compromise unproven | E03 destination/service attribution incomplete |
| Payment Secrets | `NOT_OBSERVED`/denied in stated API attempt | E06 403, yet does not rule out all attempts |
| `reports-rwx-pvc` | Access by `reports-sa` confirmed, attacker link `UNKNOWN` | E08 attribution lacks exact Pod |
| Cloud orders bucket | List operation confirmed, data reads unknown | E11 |
| Node-c search | Denied by network policy in fixture | E12, silent on other routes |

### 19.6. Questions Preserving Uncertainty

1. Could E04 have been triggered by another actor sharing the `orders-sa` token?
2. What digest did E05 switch to? Is it a signed/approved image?
3. Did the controller actually spawn new Pods from the changed Deployment?
4. Which backend received flow E03, and do HTTP request logs exist?
5. What data classification applies to file E02; were bytes read?
6. Was E08 normal activity by the reports writer, and which Pod UID originated it?
7. Did sensor gap E09 conceal node host activity?
8. Was the orders cloud role used from elsewhere or by the running workload?
9. Is E10 even related given the distinct Pod UID and synthetic digest?
10. Do independent network/API/source telemetry streams exist to backfill gaps?

## 20. Safe Practice Rules and Evidence Grading

### 20.1. Three Lab Tiers

- **Offline:** Reason strictly from fixtures, tables, pseudocode, or Python standard library using in-memory constants.
- **Kubernetes read-only sandbox:** `kubectl auth can-i` and `kubectl get` within authorized namespaces/Pods; never read Secrets/env/exec/host.
- **Tabletop incident:** Rehearse decisions without executing containment or attacks on clusters.

No lab requires root, `cluster-admin`, exploiting CVEs, network scans, registry pushes, cloud tokens, Docker socket mounts, or altering Pod Security policies.

### 20.2. Evidence and Limitations

Submit for each lab:

```text
Scenario / scope:
  ...
Inputs (fixture version):
  ...
Known incident window UTC:
  ...
Confirmed assets/evidence IDs:
  ...
Potentially exposed assets/attack paths:
  ...
Not-observed-in-scope and coverage:
  ...
Unknowns and next evidence owners:
  ...
Containment proposal (NOT EXECUTED):
  ...
Impact/availability concerns:
  ...
Reviewer and risk acceptance:
  ...
```

Never log `executed=true` or `PASS_K8S` merely because expected code/output appears in the lesson text.

### 20.3. Positive and Negative Tests

Evaluate scoping methodology using:

1. **Positive:** Pod A truly overlapping `node-a` during the interval, successful API patch, and diff must be accurately attributed.
2. **Negative:** A Pod on another node receiving only a flow is not labeled "node kernel compromised."
3. **Negative:** `403`/`EPERM` are never labeled unauthorized successes.
4. **Negative:** Post-incident Pod lifecycles are never counted as co-resident at T0.
5. **Unknown:** Sensor gaps or missing Pod UIDs must output uncertainty, not false clean status.
6. **Data privacy:** Never print tokens, `Secret.data`, kubeconfigs, or customer file contents.

### 20.4. Specific Test Evidence Reporting

Useful statement: "With fixture v1, E04+E05 confirm Deployment `orders-worker` was patched, yet E03 is solely a Pod-level flow so compromise of payments Pods is unproven; E09 leaves node integrity scope with insufficient evidence."

Insufficient statement: "Script PASS, system is safe."

## 21. Lab A — Manual Attack-Graph Drawing and Scope Tabulation

### 21.1. Objective and Limitations

Lab A is **100% offline**, needing no containers/clusters. Using sections 19.2–19.4, classify every asset and attack path based on evidence.

### 21.2. Step A1 — Pick T0, T1, and Node Diagram

```text
Incident window = [08:45, 09:15) UTC.

node-a:
  p-orders-01 [08:00, 10:30) -> overlap YES
  p-cache-02  [07:30, 09:20) -> overlap YES
  p-batch-03  [08:48, 08:54) -> overlap YES
  p-agent-06  [06:00, 12:00) -> overlap YES

node-b:
  p-pay-04     [06:00, 11:00) -> not same node
  p-orders-05  [10:31, 12:00) -> not same node at T0

node-c:
  p-search-07 [06:00, 10:00) -> not same node

node-d:
  p-pay-08    [09:30, 10:15) -> outside initial interval
```

For `p-batch-03`, the right conclusion is **co-resident at 08:48–08:54** even though it exited before 09:15 and no longer appears in current Pod listings.

### 21.3. Step A2 — Edge Classification

| Edge | Classification | Evidence | Conclusion |
|---|---|---|---|
| orders Pod → `node-a` | Shared kernel/host | Placement, no host exploit proof | Exposure, not host compromise |
| orders Pod → cache Pod | Co-resident + shared PVC | Placement/mounts | Potential, no confirmed lateral movement |
| orders Pod → short Job | Historical co-residence | Overlap interval | Potential, historical workload |
| orders Pod → payments service | Network | E03 | Contacted service, Pod backend unknown |
| orders SA → orders Deployment | Kubernetes API | E04/E05 | Confirmed unauthorized desired-state change in fixture |
| orders SA → payments Secret | Kubernetes API | E06 403 | Attempt denied |
| orders Pod → host root | Privilege transition | E07 `EPERM` | No successful escalation shown |
| reports SA → RWX file | Storage | E08 | Write success; exact Pod and attacker link unknown |
| orders cloud role → bucket | Cloud API | E11 | List success; content download unproven |
| orders Pod → search service | Network | E12 denied | Attempt denied via recorded path |

### 21.4. Step A3 — Separating Affected and Exposed Sets

```yaml
# EXPECTED EXERCISE OUTPUT — not an actual incident.
confirmed:
  - p-orders-01-unexpected-process
  - orders-orders-worker-deployment-change
exposed_potential:
  - node-a-co-resident-workloads
  - reports-shared-pvc
  - payments-service-network-path
  - cloud-orders-storage-role
uncertain:
  - host-root-integrity
  - payments-backend-pod-attribution
  - reports-sa-writer-exact-pod
  - customer-data-exfiltration
  - actions-during-sensor-gap
denied_observations:
  - payments-secret-get-403
  - process-euid0-EPERM
  - search-network-policy-deny
```

### 21.5. Step A4 — Propose Next Evidence Requests

1. Kubernetes audit/resource history for the modified Deployment and Pod creations.
2. API audit of other `orders-sa` calls and token validity/exposure.
3. CNI/proxy/destination logs to map flow E03 to a specific backend.
4. Remote host integrity/cloud instance logs for `node-a`, especially the E09 gap.
5. CSI/storage audit to identify the exact writer of E08.
6. Cloud data-plane audit to check for `GetObject` calls following E11.
7. Registry/image digest verification and CI approvals for the worker deployment.
8. Secrets management owner review of data access and rotation needs.

### 21.6. Lab A Passing Criteria

Accurate intervals, never conflating node impact with API impact, never labeling all co-resident Pods compromised, never inferring exfil from byte counts, preserving all `UNKNOWN`s, and specifying next evidence owners and proportionate containment proposals.

## 22. Lab B — Offline Python Script to Compute Co-Residence and Scope

### 22.1. Objective

The script uses only the **standard library** with hardcoded in-memory fixtures; it **never** reads/writes files, calls Kubernetes/cloud APIs, runs Docker, opens networks, or touches the host. The worker **does not execute** code; learners can save it locally as `incident_scope_lab.py` in a private learning environment and run it if permitted.

### 22.2. Complete Script

```python
#!/usr/bin/env python3
"""Offline blast-radius scope simulation. No filesystem or network activity."""

from datetime import datetime


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


PODS = [
    {"uid": "p-orders-01", "node": "node-a", "start": "2026-12-14T08:00:00Z",
     "end": "2026-12-14T10:30:00Z"},
    {"uid": "p-cache-02", "node": "node-a", "start": "2026-12-14T07:30:00Z",
     "end": "2026-12-14T09:20:00Z"},
    {"uid": "p-batch-03", "node": "node-a", "start": "2026-12-14T08:48:00Z",
     "end": "2026-12-14T08:54:00Z"},
    {"uid": "p-pay-04", "node": "node-b", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T11:00:00Z"},
    {"uid": "p-orders-05", "node": "node-b", "start": "2026-12-14T10:31:00Z",
     "end": "2026-12-14T12:00:00Z"},
    {"uid": "p-agent-06", "node": "node-a", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T12:00:00Z"},
    {"uid": "p-search-07", "node": "node-c", "start": "2026-12-14T06:00:00Z",
     "end": "2026-12-14T10:00:00Z"},
    {"uid": "p-pay-08", "node": "node-d", "start": "2026-12-14T09:30:00Z",
     "end": "2026-12-14T10:15:00Z"},
]

INCIDENT_START = utc("2026-12-14T08:45:00Z")
INCIDENT_END = utc("2026-12-14T09:15:00Z")
SUSPECT_NODE = "node-a"
INITIAL_POD = "p-orders-01"


def overlaps(pod, start, end):
    """Use [start, end) intervals; an absent end means still running."""
    pod_start = utc(pod["start"])
    pod_end = utc(pod["end"]) if pod["end"] is not None else None
    return pod_start < end and (pod_end is None or pod_end > start)


def co_residents(pods, node, start, end, initial_uid):
    return sorted(
        p["uid"] for p in pods
        if p["node"] == node
        and p["uid"] != initial_uid
        and overlaps(p, start, end)
    )


PEERS = co_residents(PODS, SUSPECT_NODE,
                     INCIDENT_START, INCIDENT_END, INITIAL_POD)
assert PEERS == ["p-agent-06", "p-batch-03", "p-cache-02"]
assert "p-pay-04" not in PEERS      # Other node, even if network reachable.
assert "p-orders-05" not in PEERS   # Later replacement on other node.


EVIDENCE = [
    {"id": "E04", "kind": "api.patch", "asset": "orders-worker",
     "status": 200},
    {"id": "E06", "kind": "api.get_secret", "asset": "payments-secret",
     "status": 403},
    {"id": "E07", "kind": "process.seteuid0", "asset": "host-root",
     "status": "EPERM"},
    {"id": "E03", "kind": "network.flow", "asset": "payments-service",
     "status": "bytes-observed"},
]


def classify(record):
    if record["status"] in (403, "EPERM"):
        return "DENIED_ATTEMPT"
    if record["kind"] == "api.patch" and record["status"] == 200:
        return "API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF"
    if record["kind"] == "network.flow":
        return "CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN"
    return "INSUFFICIENT_EVIDENCE"


DECISIONS = {r["id"]: classify(r) for r in EVIDENCE}
assert DECISIONS["E04"] == "API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF"
assert DECISIONS["E06"] == "DENIED_ATTEMPT"
assert DECISIONS["E07"] == "DENIED_ATTEMPT"
assert DECISIONS["E03"] == "CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN"

print("Historical co-residents:", PEERS)
for event_id in sorted(DECISIONS):
    print(event_id, "=>", DECISIONS[event_id])
print("LAB PASS")
```

### 22.3. Expected Output

```text
Historical co-residents: ['p-agent-06', 'p-batch-03', 'p-cache-02']
E03 => CONTACT_OBSERVED_PEER_COMPROMISE_UNPROVEN
E04 => API_WRITE_SUCCESS_CHECK_RESOURCE_DIFF
E06 => DENIED_ATTEMPT
E07 => DENIED_ATTEMPT
LAB PASS
```

The output above is **expected output**, not a claim of execution on a filesystem/cluster.

### 22.4. Why This Script Is Insufficient for Production

- Node names can be reused; lacks node UID/provider ID/boot identity.
- Pod start/end times may be unreliable if event history is incomplete.
- An API `200` is only a status; requires object diff/`resourceVersion` and actor identity.
- Flow evidence lacks backend Pod UID and NAT/Service attribution.
- Ignores source clock skew, ingestion lag, and event drops.
- Omits full RBAC, cloud IAM/PVC permissions, and data classification.
- Does not itself determine whether the initial shell was malicious.
- Lacks forensic chain of custody or sensitive-data controls.

### 22.5. Extended Negative Tests

1. Change `p-batch-03` start to `09:16` → no longer overlaps incident.
2. Change `p-cache-02` end to `08:44` → no longer overlaps.
3. Add a Pod on the same node starting at `09:15` → excluded by half-open intervals.
4. Add a Pod on the same node with identical name yet new UID → still a distinct instance.
5. Set `end: None` for a running Pod → overlaps based on start.
6. Flip `E06.status` from `403` to `200` → do not auto-assign `CONFIRMED` compromise; check resource/data audit.
7. Flip `E07.status` to success → open credential-transition investigation; do not auto-assume host-root if userns applies.
8. Add a Pod on `node-b` sharing the PVC → missed by co-resident check, requires a separate storage graph.
9. Inject a 180-second sensor gap → never treat "no host activity" as clean proof.
10. Generate JSON report containing synthetic data only, zero tokens or Secret data.

### 22.6. Passing Criteria

Learners must recognize the script returns **historical overlap**, not compromise proof. Denied events still get logged without being treated as successful actions; flows do not prove service takeover. Every inference beyond inputs must be marked `UNKNOWN`.

## 23. Lab C — Read-Only Kubernetes: Current Inventory and Its Limits

### 23.1. Mandatory Prerequisites

Lab C is **optional**, run only when an operator provides a Kubernetes **sandbox** and namespace `ir-scope-lab` with read RBAC. Never request RBAC edits, cluster-wide access, live network scanning, `kubectl exec`, `kubectl debug`, token access, or force deletion. If unauthorized, stick to Labs A/B.

### 23.2. Step C1 — Check Permissions Instead of Trying to Bypass

```bash
# Query only current principal permissions. Never create new rights.
kubectl auth can-i get pods -n ir-scope-lab
kubectl auth can-i get events -n ir-scope-lab
kubectl auth can-i get deployments -n ir-scope-lab
```

If `no` or `Forbidden`, stop the corresponding query and ask the platform owner for **sanitized metadata**. Never use `--as=system:admin` or another kubeconfig to "get everything."

### 23.3. Step C2 — Pod UID, Node, and Container Lifecycle

```bash
# Single Pod metadata in lab namespace; do not dump env/Secrets.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

# Container IDs/restart counts for correlation.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.restartCount}{"\n"}{end}'

# ServiceAccount name; do not read token.
kubectl get pod POD_NAME -n ir-scope-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'
```

**Limits:** empty `automountServiceAccountToken` may mean unset rather than false; verify defaults and projected volumes per policy without assuming no token exists. Current Pod status omits old historical container IDs once old instances are garbage-collected.

### 23.4. Step C3 — Pod Events

```bash
# Only when permitted to view lab namespace Events.
kubectl get events -n ir-scope-lab \
  --field-selector involvedObject.name=POD_NAME \
  --sort-by=.lastTimestamp
```

Events show `FailedScheduling`, `Started`, `BackOff`, `Killing`, and lifecycle hints, yet Kubernetes Events suffer TTLs/aggregation and vary across versions; they are not forensic archives. `Pod Running` proves neither node integrity nor absence of lateral movement.

### 23.5. Step C4 — Workload Controller Metadata

```bash
# Read a Deployment designated by the operator.
kubectl get deployment DEPLOYMENT_NAME -n ir-scope-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.generation}{"\t"}{.status.observedGeneration}{"\n"}'

# Template container image ref, not necessarily the digest pulled across all nodes.
kubectl get deployment DEPLOYMENT_NAME -n ir-scope-lab \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'
```

Deployment `.spec.template` is desired state; Pods can be admission-denied, fail image pulls, remain unscheduled, or run another runtime image ID. Never infer actual binaries/digests from template image tags.

### 23.6. Step C5 — Build Evidence Inventory

| Available field | Use for | Do not use for |
|---|---|---|
| `metadata.uid` | Join Pod instance events | Confirming container process compromise |
| `spec.nodeName` | Current node assignment | Reconstructing deleted Pod history |
| `containerID` | Identifying running/recent instance | Inferring pre-restart container IDs |
| `restartCount` | Lifecycle hint | Proving compromise or forensic cause |
| `serviceAccountName` | Linking principal/RoleBinding graph | Asserting the token was used |
| `template.spec.containers[*].image` | Deployment intent | Confirming signed digests actually ran |
| Kubernetes Events | Lifecycle hints | Full kernel/syscall/network audits |

### 23.7. Step C6 — What to Request from Operators

To reconstruct real co-residence:

- Historical Pod UID/node assignments with start/end times.
- Node instance UIDs/provider IDs and creation times.
- Container runtime lifecycle/Pod deletion retention.
- Kubernetes API audit for Pod creations/deletions/rollouts.
- CNI flow maps/network policies during the incident window.
- Sensor coverage/drops and source clocks.

Without these, mark `HISTORICAL_SCOPE_NOT_VERIFIED`. **Never run `cluster-admin` scripts to sweep nodes.**

### 23.8. Deliverable

Produce a table listing which fields were observed live in the sandbox vs. which historical requirements remain missing. Learners can pass Lab C by accurately documenting gaps without using over-privileged accounts to "grab every Pod."

## 24. Lab D — Static RBAC/Storage/Network Matrix Without Using Credentials

### 24.1. Objective

Lab D uses only Section 19 metadata fixtures, without reading Kubernetes `Secret.data` or calling live cloud APIs. The goal is recognizing **one asset can face multiple exposure paths** and separating paths with success evidence from unverified paths.

### 24.2. Permission and Reachability Matrix

| Starting point | Target asset | Potential path | Evidence | Conclusion |
|---|---|---|---|---|
| orders app process | orders Deployment | SA patch rights in orders | E04/E05 | Desired state change confirmed |
| orders app process | payments Secret | SA lacks matching grant | E06 403 | Denied attempt |
| orders app process | reports RWX data | Read-only mount per fixture | Mount metadata, no direct write by orders | Read exposure, write unproven |
| orders app process | payments service | NetworkPolicy allows | E03 flow | Contact observed, compromise unproven |
| orders app process | search service | Policy denies | E12 | Recorded attempt denied |
| orders cloud role | orders bucket | Cloud IAM grants | E11 `ListObjects` success | List access, file read unknown |
| reports SA | reports RWX file | Storage backend write allowed | E08 | File written by `reports-sa`, exact Pod unknown |
| compromised host `node-a` | `p-agent-06` | Co-residency | Only placement/gap | Node compromise unproven |

### 24.3. Permission Discrimination Exercises

1. `orders-sa` holds `patch deployments in orders`: does that grant `patch deployments in payments`?
2. `payments Secret` query returned `403`: does that rule out all paths to `payments`?
3. `orders` mounts the RWX backend read-only: is there evidence an `orders` writer modified the reports file?
4. E08 source `reports-sa` is shared by two Pods: how do you attribute the exact writer?
5. E03 network bytes hit `payments-service`: which evidence is needed to pinpoint the backend Pod?
6. Does cloud `ListObjects` prove `GetObject`?
7. When Pod A mounts no K8s token yet injects cloud credentials, where must scope expand?
8. Is it wrong to use current NetworkPolicy to infer T0 rules?

### 24.4. Analyzing a Counterfactual Change

Suppose `orders-sa` RBAC adds `get secrets in payments` **on paper only** (never apply):

```yaml
# COUNTERFACTUAL MODEL ONLY — do not apply to Kubernetes.
change:
  identity: orders-sa
  added_permission: "get secrets in payments"
  effective_from: "2026-12-14T08:40:00Z"
assessment:
  payments_secret: EXPOSED_POTENTIAL
  observed_use: "revisit E06 and other API audit, not auto-confirmed"
  scope: "payments namespace and any downstream key consumers"
```

If the grant existed at T0, exposure increases; yet E06 `403` remains a denied event in the fixture. You must explain why the assumed grant and observed API denial conflict—checking timestamps/token validity/admission/API errors/authz chain—**never rewrite E06 to `200` to tidy the narrative**.

### 24.5. Storage Counterfactual Analysis

If the `orders` Pod gained a writable mount to `reports-pvc` at 08:46, data tampering risk increases. Still, proving the reports file was altered by the `orders` process requires file operation outcomes/storage audit/backend UIDs or artifact digests. A shared volume **does not** substitute for attribution evidence.

### 24.6. Verification Requirements

Submit affected/exposed/unknown sets before and after the hypothetical change, citing permission sources, authorized verification steps, and privacy limits. Never use real tokens, file contents, or live permission edits.

## 25. Lab E — Tabletop: Suspected Node, Choosing Responsible Containment

### 25.1. Extended Scenario

Building on Section 19's fixture, the Incident Commander receives:

```text
09:16  Independent host integrity monitor logs modified node runtime config file.
09:18  Platform owner confirms no maintenance/change approval exists.
09:19  Cloud audit shows node service principal calling an unusual API.
09:20  CSI agent on node-a still serves reports PVC.
09:21  Business owner notes orders API is Tier-1, prohibiting unannounced downtime.
09:22  Proposed action: drain node-a immediately and delete all Pods.
```

This is a **tabletop**, not real evidence, and requires no execution of `drain`.

### 25.2. Guiding Questions

1. Does host integrity change + no approval suffice for `CONFIRMED` node compromise, or are additional forensic sources needed?
2. Which historical co-resident Pods must be scoped; what about vanished `p-batch-03`?
3. Which PVCs/credentials could the node's CSI agent have accessed?
4. What happens if you drain before preserving evidence?
5. Could draining relocate suspect Pods onto clean nodes and spread artifacts/tokens?
6. How could network isolating/fencing the node cut DB/CSI/control-plane access?
7. Who coordinates HA/traffic shifts/PDB/SLIs for Tier-1 `orders`?
8. If node-root is suspected, are local sensor logs still independently trustworthy?
9. Which kubelet/node/cloud credentials need revocation per exposure?
10. Do tenant/payment/CI workloads on other nodes require rotation?
11. What does reimaging the node post-preservation solve vs. leave unresolved?
12. When may a node pool resume accepting new workloads?

### 25.3. Structured Response Framework

**P0 — Contain ongoing impact:** Incident Commander and platform/owners choose minimally destructive controls sufficient to curb intrusion—potentially restricting ingress/egress/identities ahead of an unplanned node drain.

**P1 — Preserve independent evidence:** Remote integrity monitors, API/cloud audits, network flows, node/node-SA config history; host forensics handled by authorized personnel with chain of custody.

**P2 — Historical peer scope:** `p-cache-02`, `p-batch-03`, `p-agent-06`, `p-orders-01` on `node-a` within window; add any others per real inventory. Do not mark `node-b`'s `pay` Pod host-compromised solely due to service traffic.

**P3 — Identity/data review:** Node principal, kubelet/CSI credentials, PV mounts, registry tokens, cloud IAM, and shared PVC readers/writers.

**P4 — Controlled isolation/recovery:** Coordinate business availability, PDBs, and replica capacity; never drain blindly if it pushes suspect images/identities onto other nodes. Rebuild nodes from trusted images per forensic/IR approval.

**P5 — Validate and communicate:** Evidence-backed status per asset, security controls, signatures/digests, registries, node images, runtime sensors, and data integrity; record unknowns/limitations.

### 25.4. Decision Table

| Proposed action | Value | Conditions/drawbacks |
|---|---|---|
| Cordon suspect node | Stops scheduler placing new Pods | Existing Pods keep running |
| Preserve forensic artifacts | Retains root cause/evidence | Can extend exposure; requires IR judgment |
| Scoped network isolation | Cuts egress/lateral paths | Risks severing monitoring/cluster connectivity |
| Revoke cloud/node principal | Blocks API misuse | Can break CSI/CNI/managed services |
| Drain/evict Pods | Moves workloads/empties node | Risks spreading suspect code/credentials to new nodes |
| Reimage node | Restores host OS trust | Off-node data/identities/registry artifacts still need handling |
| Restore from verified images | Reduces supply-chain risk | Does not fix ongoing source/CI/signing compromise |
| Verify all peers individually | Assesses concrete impact | Missing logs may require keeping precautionary scope |

### 25.5. Sample Tabletop Decision

```yaml
# TABLETOP FIXTURE; no actions were executed.
incident_id: IR-SCOPE-NODE-LAB-007
new_evidence:
  - independent-host-integrity-alert
  - unapproved-node-runtime-config-change
  - abnormal-node-cloud-principal-use
node_scope: SUSPECTED_AFFECTED_HIGH_PRIORITY
co_resident_pods:
  - p-orders-01
  - p-cache-02
  - p-batch-03
  - p-agent-06
containment_plan:
  owner: incident-commander-and-platform
  change_required: true
  preserve_evidence_first_when_safe: true
  assess_service_availability: true
  prevent_silent-redeploy-of-suspect-artifact: true
recovery:
  - verify-node-root-of-trust
  - rotate-exposed-identities
  - audit-pvc-and-service-access
  - controlled-rebuild-and-smoke-tests
status: NEEDS_APPROVAL_AND_MORE_EVIDENCE
```

### 25.6. Passing Criteria

Never run production commands, never select "delete all Pods immediately" without approval, never overlook historical short-lived Pods, never treat `node-a` compromise as proof `cluster-admin` was compromised, and include plans for evidence preservation and identity/volume recovery.

## 26. Troubleshooting Inconsistent Scope or Missing Data

### 26.1. Symptom Matrix

| Symptom | Hypothesis/pitfall | Low-risk check |
|---|---|---|
| `kubectl get pods` misses short Job | Pod terminated/TTL cleaned | Historical API audit/CRI/collector cache |
| Two Pods share name yet differ in events | Pod recreated/new UID | Compare Pod UIDs/creation timestamps |
| Node name reappears post-reimage | Node identity reused | Node UID/provider ID/instance history |
| One node shows zero events | Sensor offline/filter/kernel hook broken | Heartbeat, attach status, remote logs, drops |
| Events out of chronological order | Clock skew/ingest lag | Source clocks/`occurred_at`/`ingested_at` |
| File open event lacks bytes | Syscall event tracks FD open only | Read/FD tracking and application audits |
| Flow hits Service B, Pod B lacks logs | NAT/backend ambiguity, missing logs | Service → Endpoint history/proxy audit |
| `403` in API audit yet current RBAC allows | RBAC changed post-incident, invalid token, other admission/authz layer | Permission history, `userInfo`, response/stage |
| Cloud role API used after Pod deleted | Copied token, another Pod sharing principal, provider lag | Identity issuance/use audit and source mapping |
| Node runtime socket mounted with zero actions | Exposure exists, no misuse observed | Actual mount perms, runtime audit, incident window |
| `RuntimeClass` is sandboxed yet kernel events missing | Guest isolation/host probe blind spot | Handler/VM and guest observability evidence |
| Multiple alerts from single event | Duplicate shipping/multiple detectors | Event IDs/source independence, dedupe |
| Sensor reports success yet API denied | Different actions/layers, wrong correlation | Actor/resource/time and outcome per source |
| Large egress flow bytes mismatch app logs | Proxy/NAT/sidecar, clock skew | CNI/proxy/service logs, payload not assumed |
| RWX PVC write unattributable to specific Pod | Shared SA/UID/lacking backend audit | CSI mount history/FS audit/process evidence |
| Matching image tag, differing digests | Mutable tag/pull timing | Runtime image IDs, registry manifest audit |
| Pod Running yet Deployment spec suspect | Incomplete rollout/multiple ReplicaSets | Pod ownership/digests/revisions |
| API audit shows `create Pod` yet Pod absent | Admission deny, controller cleanup, TTL | Response status, audit stage, lifecycle |
| Payment Pod on other node contacted | Network path exists, host kernels differ | Distinguish service impact from node takeover |
| Analyst lacks RBAC for other namespace | Proper access boundary | Request sanitized evidence from platform owner |
| CSI system agent shares node | High host privileges/mandatory co-residence | Driver/agent owner and node isolation |
| Storage snapshots retain suspect data | Backups outlive Pods | Backup owner/retention/restore inventory |
| Responders disagree on "compromised" | Conflating exposure with confirmed actions | Shared status taxonomy/evidence IDs |
| Node sensor logs potentially altered | Suspected host compromise | Independent API/cloud/network/remote logs |

### 26.2. Diagnostic Decision Tree

```mermaid
flowchart TD
  A["New suspect peer/workload"]
  B{"Same host instance during incident?"}
  C["Check historical Pod UID/node interval"]
  D{"Independent network/API/storage/supply path?"}
  E["Check flow/permissions/mounts/digest history"]
  F{"Actual unauthorized action observed?"}
  G["Gather outcome, resource diff, data/host evidence"]
  H["CONFIRMED_AFFECTED if evidence sufficiently strong"]
  I["EXPOSED_POTENTIAL or SUSPECTED_AFFECTED"]
  J{"Telemetry reliable/complete?"}
  K["INSUFFICIENT_EVIDENCE; prioritize independent sources"]
  L["NOT_OBSERVED_IN_SCOPE; record exact query bounds"]
  A --> B
  B -->|"Unknown"| C --> D
  B -->|"Yes/No"| D
  D -->|"Unknown"| E --> F
  D -->|"Yes/No"| F
  F -->|"Yes"| G --> H
  F -->|"No/uncertain"| I --> J
  J -->|"No"| K
  J -->|"Yes"| L
```

**Simplified diagram:** Direct compromise evidence can still exist even when node placement is unknown, and a single asset can carry multiple paths/labels concurrently. Never use this chart as an automated policy engine to delete workloads.

### 26.3. When the Pod Is Already Deleted

Never recreate a Pod using the suspect image just to "grab logs." Use:

- Kubernetes API audit (Pod creation/deletion, owner references).
- Saved centralized container logs/process telemetry.
- CRI/container lifecycle records if available.
- GitOps/Deployment/ReplicaSet/Job history.
- Node/instance schedule lifecycle.
- Network/cloud/storage events retained within TTL.

If Pod UID/node interval cannot be recovered, record the gap rather than inferring from current Pod names.

### 26.4. When Log Deletion/Tampering Is Suspected

An attacker holding host-root can alter local files or block collectors. Inspect:

1. Central collector heartbeats and last event timestamps.
2. Node sensor kernel hook attach/drop metrics.
3. Off-host Kubernetes API/cloud audits.
4. Network flow/proxy logs on independent infrastructure.
5. Signed/versioned image/node config hashes.
6. Tamper events and RBAC changes targeting monitoring components.

Never fix missing logs by deploying ad-hoc privileged debug Pods onto a suspected compromised node.

### 26.5. When RBAC Returns `Forbidden` Yet User Thought They Had Access

`kubectl auth can-i` shows authorization for caller/resource/namespace at query time; it does not reconstruct historical grants. If an analyst lacks permission to read Pods in `payments`, respect that security boundary. Ask an authorized team for sanitized Pod UID/owner/time/volume metadata rather than borrowing tokens or impersonating privileged accounts.

### 26.6. When Multiple Data Planes Exist

Service B traffic may traverse ingress, egress proxy, mesh, load balancer, `kube-proxy`, or eBPF service routing. Source/destination IPs/ports transform; process B might never see Pod A's IP directly. Use time-aware mappings and application request IDs. Absent backend identity, keep conclusions at the **service level**.

### 26.7. When Only a CVE Finding Exists

A kernel/CRI/image vulnerability report is **exposure/prerequisite** evidence, not proof of successful exploitation. Review versions, configurations, vendor advisories, exploitability conditions, and incident runtime indicators; patch/mitigate per severity and business risk. Never run public PoC exploits against production to confirm.

### 26.8. When "Zero Flow" Appears Alongside API Calls

Network exporters might exclude `hostNetwork`, in-cluster API routes, proxies/guest VMs, or suffer sensor drops. Independent API audits can record requests; never dismiss API audit merely because flows are absent. Check source/schema/time and confirm identity/response.

### 26.9. When Co-Resident Pods Have Already Moved

Post-drain/restart, Pod B may now run on `node-b`; still retain its historical `node-a` placement prior to containment. If `node-a` was suspected host-root compromised, past residence in that window creates potential exposure even if B looks healthy on the new node. Audit B's historical accesses, credentials/data, and image integrity before marking it recovered.

### 26.10. When One Event Has Two Plausible Interpretations

For instance, E08 write from shared `reports-sa`: could be normal `p-cache-02`, `p-batch-03`, or token misuse. Never pick whichever fits a preferred narrative. Present both hypotheses, discriminating evidence (file inodes/processes/Pod UIDs, CSI logs, API/cloud sources), and an action owner.

## 27. Integrated Runbook for Incident Commander and Platform Team

### 27.1. Phase 0 — Activation and Safety Assurance

- Confirm incident owner/commander, contacts, secret/privacy owners, and change authority.
- Assess ongoing harm: active exfiltration, API abuse, ransomware-like writes, node compromise.
- Restrict raw logs/keys exclusively to approved channels.
- Record incident ID, provisional T0, systems/tenants, and data classifications.
- If emergency containment must precede forensic preservation, log reason and approval.

### 27.2. Phase 1 — Establish Initial Foothold

- Pod UID/container ID/node instance/boot/time, image digest, ServiceAccount, volumes, `runtimeClassName`.
- Runtime process/file/network events, API audit, application traces.
- Distinguish attempted vs. successful operations.
- Confirm owner expected behavior/maintenance windows.
- Mark sensor coverage/time gaps.

### 27.3. Phase 2 — Compute/Node Scope

- Identify host interfaces/privileged capabilities; node-root evidence?
- Historical co-residents in the affected time window.
- CSI/CNI/agent privileges and node identity exposure.
- Independent host integrity/log sources; potential forensic constraints.
- Node containment/rebuild strategy with scheduler/PDB/HA review.

### 27.4. Phase 3 — Network/Service Scope

- Flows and destination services, CNI verdicts/NAT/mesh backends.
- Application/server-side audits and database request logs.
- Distinguish contacted vs. unauthorized action vs. RCE evidence.
- Verify actual network policy at T0 and exceptions.
- Include cross-node service risk without implying kernel compromise.

### 27.5. Phase 4 — Identity/Control-Plane Scope

- ServiceAccount token mounts/validity/RBAC history.
- Kubernetes API audit verbs/resources/stages/outcomes and Deployment/Pod diffs.
- Cloud IAM federation/metadata paths, cloud API/data-plane audits.
- Registry/CI/GitOps/signing credentials and shared identities.
- Revoke/rotate based on effective exposure and service dependencies.

### 27.6. Phase 5 — Storage/Supply-Chain Scope

- PVC/PV, RWX/ACLs, CSI mount and file audit history.
- Data sensitivity/readers/writers/snapshots/backups.
- Image digests/signatures and registry pull/push history.
- Downstream consumers/Jobs and artifact integrity.
- Decide if data restore/cache invalidation or rollout freeze is needed.

### 27.7. Phase 6 — Containment Decisions

- Tie every action to a documented attack path and expected effect.
- Coordinate service owners, PDBs/replica capacity, and business SLAs.
- Avoid automatic deletes/drains/fallbacks that spread suspect images.
- Preserve evidence prior to irreversible operations when safe.
- Restrict raw evidence access and prevent accidental credential logging.
- Log action/time/approver/rollback/verification.

### 27.8. Phase 7 — Recovery and Verification

- Rebuild nodes/control components from trusted supply chain if trust was lost.
- Patch kernel/runtime/CSI/CNI/app and verify configuration.
- Rotate exposed credentials and review RBAC/IAM.
- Recover/validate data and artifacts before reconnecting workloads.
- Recreate Pods from pinned signed images on approved nodes/runtimes.
- Run NetworkPolicy/storage identity/access negative tests.
- Confirm monitoring/API/cloud log coverage and incident closure criteria.

### 27.9. Phase 8 — Postmortem and Scope Publication

- Update affected/exposed/unknown assets and confidence levels.
- Explain root causes, detection delays, and event gaps.
- Separate confirmed customer impact from potential exposure.
- Record decisions that evolved with evidence over time.
- Create action owners with deadlines, retrospective controls, and retest triggers.
- Notification/legal/privacy decisions executed by dedicated owners.

### 27.10. Per-Asset Status Worksheet Template

```yaml
# DOCUMENTATION FIXTURE, not production incident data.
asset_id: p-cache-02
asset_type: kubernetes-pod
incident: IR-SCOPE-LAB-007
time_window: "2026-12-14T08:45Z/2026-12-14T09:15Z"
relationships:
  - same_node_instance_as_initial_pod
  - shared_volume_reports_rwx
classification: EXPOSED_POTENTIAL
confirmed_compromise: false
evidence:
  - historical-node-overlap
  - volume-mount-inventory
evidence_gaps:
  - node-integrity-during-sensor-outage
  - exact-storage-file-write-attribution
containment_decision: "platform-owner-review"
recovery_decision: "not-yet-final"
owner: platform-security
updated_at: "2026-12-14T12:00:00Z"
```

Never read `confirmed_compromise: false` as proven safe: `EXPOSED` classification and evidence gaps still stand.

### 27.11. Scope Closure Readiness Check

| Topic | Passing signs |
|---|---|
| Initial foothold | Process/resource evidence and root cause established or uncertainty approved |
| Node trust | Host integrity/rebuild/patches from trusted source and peers evaluated |
| Cross-workload | Historical co-residents + API/network/storage/supply-chain paths reviewed |
| Credentials | Exposure inventory, revocation/rotation, access audits, and owner sign-off |
| Data integrity | Sensitive files/PVCs/DBs/object stores assessed, restores verified if needed |
| CI/registry | Provenance/signatures/digests/promotion and downstream rollouts checked |
| Telemetry | Known coverage/gaps, independent sources, and alerts restored |
| Service operations | Recovery/rollback/app readiness/data correctness confirmed |
| Communications | Confirmed vs. potential impact separated; legal/privacy decisions recorded |

Never close an incident merely because "alerts stopped" or "Pods Running"; attackers may hold copied tokens off-cluster or suspect artifacts may remain in registries.

## 28. Fourteen Practical Scenarios

### Scenario A — Suspected Shell RCE in Web Pod

**Facts:** Web process spawns `/bin/sh` outside baseline. Pod is non-root, capabilities dropped ALL, seccomp RuntimeDefault, zero host-level events seen. One manager concludes: "The whole node is owned."

**Analysis:** Shell execution inside the Pod requires investigation; host boundary failure lacks evidence. Hardening mitigates certain risks without proving escape impossible. Node status should be `NO_HOST_INDICATOR_WITH_KNOWN_COVERAGE` or `INSUFFICIENT_EVIDENCE` if coverage is lacking, not `CONFIRMED`.

**Action:** Trace process lineage, file/network events, SA volumes, independent node host integrity, and historical peer mapping. Contain app risk with the owner; never reimage nodes blindly from a shell event alone.

### Scenario B — Runtime Socket Mounted into Pod

**Facts:** A build Pod runs non-root yet mounts the rootful Docker socket RW; an attacker-controlled CI script is suspected executed.

**Risk:** Socket access grants runtime/host control far exceeding regular process UIDs; the node and all co-residents become high-priority **`EXPOSED_POTENTIAL`** per effective socket permissions.

**Evidence needed:** Socket mount permissions, CI job identity, runtime API logs/container creations, node integrity, historical co-residents, signing/release secrets. Never use socket presence alone as proof the host was taken over.

**Recommendation:** Stop mounting sockets into untrusted jobs by design, use isolated builders/VMs, rotate exposed credentials per risk; contain/rebuild per approved IR.

### Scenario C — Same-Node Resource DoS

**Facts:** An untrusted batch Pod spawns excessive processes, causing CPU/memory pressure that OOMKills/restarts a payments Pod on the same node; zero kernel exploit evidence exists.

**Analysis:** This is a **cross-workload availability impact**, even without attackers reading sibling files/processes. Node resource sharing/cgroups/limits/priorities/eviction are boundaries requiring control.

**Action:** Verify CPU/PID/memory metrics, OOM/eviction events, Pod requests/limits, incident timeline; isolate noisy neighbors, enforce quotas, segregate node pools, and monitor. Report availability scope—**never call payments credentials compromised** without evidence.

### Scenario D — Job Deleted Before Investigation

**Facts:** Sensor alerts at 08:47 on `node-a`. Job `p-batch-03` ran 08:48–08:54 yet was TTL-deleted prior to 10:00.

**Analysis:** Current `kubectl get pods` misses the Job; historical Pod UID/node assignment shows co-residence in the incident window.

**Action:** Pull API audit/CRI/job history/central logs, classify exposure, and inspect Job outputs/artifacts. Never drop a Job from scope merely because its Pod object is gone.

### Scenario E — Cross-Namespace Secret Request Denied

**Facts:** Orders SA sends `get Secret` to the `payments` namespace; API returns `403`.

**Analysis:** This is an unauthorized or anomalous **attempt** per context; zero evidence shows any secret payload was returned by that request. However, the attacker might still have cloud IAM/network/shared data paths.

**Action:** Audit SA token/RBAC/other API calls/timestamps/source IPs, classify as denied attempt, and never issue a "payment Secret stolen" breach notice from a `403` alone.

### Scenario F — Deployment Patched to Unknown Image Digest

**Facts:** API audit shows `orders-worker` patch `200`, resource diff records image digest altered outside change window, and the controller launched a new Pod on `node-b`.

**Analysis:** **Desired-state modification confirmed**; the new Pod is artifact-exposed, requiring image signature/provenance, runtime `imageID`, process behavior, and impact checks. `node-b`'s kernel is **not automatically compromised** merely for running the suspect image.

**Action:** Suspend unauthorized rollouts/promotions, quarantine the digest per IR, verify image and downstream workloads, and audit who used the SA and patch scope.

### Scenario G — Cloud IAM Role Used Elsewhere

**Facts:** App Pod A's workload identity role lists an object store after Pod termination.

**Analysis:** Could be a copied token, another Pod sharing the role, a long-lived session, or cloud audit delay. Kubernetes RBAC does not describe cloud IAM grants.

**Action:** Audit cloud identity/sources/sessions, token TTL/federation mappings, object data-plane ops, and cross-cluster usage; cloud owner executes scoped credential revocation/rotation. Never infer host-root escape.

### Scenario H — File Modified on Shared RWX PVC

**Facts:** A reports cache file digest changed at 08:53; storage audit logs only shared `reports-sa` writing (shared across cache and batch jobs).

**Analysis:** Integrity change is confirmed, yet the **writer Pod lacks attribution** while two Pods share one principal. Check approved report updates, file ownership, CSI/FS/process telemetry, and downstream consumption by B.

**Action:** Preserve version/snapshot, isolate write access per owner, verify artifact provenance, and never wipe the volume or arbitrarily blame one Pod.

### Scenario I — Sensor Gap Right at Suspected Compromise Time

**Facts:** `node-a`'s runtime sensor had a 3-minute gap starting 08:54 while CNI and cloud audits kept running.

**Analysis:** Absent exec/file events during the gap cannot prove zero activity. Use independent telemetry and mark **`NODE_VISIBILITY_GAP`**.

**Action:** Inspect heartbeats/kernel support/collector metrics, platform maintenance, tamper signals, API/flow/cloud logs, and forensic processes. Restoring the sensor will not backfill lost events if the source didn't buffer them.

### Scenario J — Image Tag Flipped and Reverted

**Facts:** Registry `org/app:release` pointed to a suspect digest for 20 minutes before reverting to the approved digest; Pods on `node-a`/`node-c` pulled at different times.

**Analysis:** Current tag does not prove Pods run the approved artifact. Inventory per-Pod runtime `imageID`/digests and pull/deployment timelines.

**Action:** Quarantine suspect digest, inspect registry audit, review signer/CI keys, scan/rebuild/redeploy affected consumers; never delete registry audits prior to forensic preservation.

### Scenario K — Network Flow Hit Service IP

**Facts:** CNI logs Pod A sending 2 MB to Service B; Service B has four backend Pods across `node-b`/`node-c`, with no preserved EndpointSlice history.

**Analysis:** A Service-level contacted path exists, yet no specific backend UID/tenant can be attributed without proxy/server logs. Byte count does not prove sensitive data.

**Action:** Check load balancer/proxy logs, app server audits, flow identifiers, time-aware endpoints, and actual network policy state. Keep `backend_attribution=unknown`.

### Scenario L — Kata Pod Guest Syscalls Invisible to Host Sensor

**Facts:** Node runs a healthy eBPF sensor; guest processes inside a Kata-based Pod are absent from host exec telemetry.

**Analysis:** Host probes may observe only VMM/proxies, missing full guest kernel syscalls. Absence of host events cannot rule out guest compromise.

**Action:** Check runtime handlers/guest attestation/guest sensors/application logs, cloud/network/control audits, and coverage matrices. Never "fix" this via unauthorized privileged host debug Pods.

### Scenario M — Node Compromised Yet Peer Pod Already Moved

**Facts:** Host integrity violation confirmed on `node-a`. Pod B resided on `node-a` at T0, then got rescheduled onto `node-b`, where it is currently Running/Ready.

**Analysis:** B still retains potential past exposure to a host-root attacker; the new Pod might still hold accessed credentials/data/artifacts. `Running` does not mean integrity recovery is complete.

**Action:** Review B's historical accesses, rotate relevant tokens, verify PVCs/data and digests, validate the new node and runtime controls. Expand scope to `node-b` only if concrete suspect artifacts/identities/behaviors dictate; never assume `node-b`'s kernel is compromised automatically.

### Scenario N — Containment Accidentally Spreads Malware

**Facts:** Operations plans to immediately drain suspect `node-a`. The controller will recreate Pods from a Deployment already patched to the suspect digest onto `node-b`/`node-c`.

**Risk:** Draining can **distribute the suspect artifact** onto clean nodes while wiping local evidence.

**Action:** Incident Commander coordinates image quarantine, suspending altered rollout/replica controllers or enforcing admission controls, preserving forensics, assessing capacity/PDBs, rotating identities, and staging clean trusted-digest redeploys. Never run ad-hoc drains.

### 28.1. Summary of the Three Most Common Mistakes

| Fact | Correct conclusion | Incorrect conclusion |
|---|---|---|
| Same-node co-residence | Potential host exposure when node trust is impacted | All Pods confirmed compromised |
| SA API patch Deployment success | Cross-workload desired-state impact via control plane | Host kernel escape occurred |
| Flow to Service on another node | Network contact/exposure | Destination kernel or backend Pod taken over |

### 28.2. Lesson

Looking across **node topology** is necessary yet insufficient. Combine historical placement, trust boundaries, RBAC/cloud IAM, PVC/network, image digests, and actual outcomes. The right answer is not "how many Pods were reached?" as one number, but **the confirmed set, exposed set, unknown set, and evidence/decision per set**.

## 29. Fifteen Self-Assessment Exercises

### Exercise 1 — From Process to Node

A web Pod logs `execve(/bin/sh) success` and abnormal file opens. Write four conclusion tiers for process, Pod, node, and cluster. For each tier, identify which evidence permits upgrading from `SUSPECTED` to `CONFIRMED`, and why a shell is not automatically a kernel escape.

### Exercise 2 — Historical Pod Co-Residence

Using table `19.2` and incident window `[08:45, 09:15)`, list all Pods co-resident on `node-a`, including short Jobs and system agents. Explain why `p-orders-05` and `p-pay-04` fall outside this same-node exposure set. State the role of node UID/instance ID.

### Exercise 3 — Distinguishing API and Kernel Boundaries

SA `orders` holds rights to patch Deployments in `orders`. Audit confirms a patch success outside the change window. A new workload spawns on `node-b`. Draw Pod A → SA → API → Deployment → Pod B, then explain why neither `node-a` nor `node-b`'s host kernel can be declared compromised.

### Exercise 4 — RBAC `403` and Privilege

Explain at least three reasons a `get Secret payments` request can return `403` and what it proves. If the same SA holds another RoleBinding in namespace `orders`, does that right apply to `payments`? Write how to review audit/RoleBinding history without reading real tokens.

### Exercise 5 — Cloud Workload Identity

A Pod runs with `automountServiceAccountToken: false` yet its cloud federation role accesses object storage. Explain why running a Kotlin/Go app as non-root does not block this path. Design an inventory of principals, trust policies, bucket prefixes, API data events, and rotation.

### Exercise 6 — Network Services and NAT

A flow to a ClusterIP logs 2 MB `bytes_out` across four backend Pods with no EndpointSlice history. Write an accurate conclusion on service-level contact and list evidence needed to bind the request to a backend UID. Why can't you say "2 MB of customer data was exfiltrated"?

### Exercise 7 — Shared PVC Data Impact

Two jobs share an RWX PVC; a file digest changes. Storage audit records only the shared ServiceAccount. Propose ways to distinguish the writer, mount times, ACLs, file lineage, backups, and downstream consumers. If A only mounted read-only, which write mode does that rule out and which paths remain open?

### Exercise 8 — Docker Socket and Privileged Agent

A non-root CI container mounts a rootful Docker socket alongside a hostPath CNI DaemonSet agent on the same node. List effective host interfaces and control/forensic evidence to inspect without opening the socket or running exploits. Why is a non-root process UID insufficient?

### Exercise 9 — Node Sensor Gap

The runtime agent on `node-a` loses 3 minutes of events mid-incident. Kubernetes audit and cloud audit still have records. Assign an appropriate node trust status and describe how to use independent sources; explain why zero exec events in that gap is not negative proof.

### Exercise 10 — Mutable Tags and Registries

A production tag pointed to a suspect digest for 20 minutes; three Pods across different nodes share the image tag yet carry differing `imageID`s/digests. Design how to find affected consumers, pull registry/CI audits, verify signatures, and handle the suspect artifact without destroying forensic evidence.

### Exercise 11 — Containment and PodDisruptionBudget

On a suspect node running a Tier-1 service, operators want to drain. List the trade-offs: evidence, PDBs, replica capacity, CSI mounts, identity, suspect image propagation, and scheduling. Write a decision record without execution commands, specifying approver/rollback.

### Exercise 12 — Python Scope Fixture

Inspect `incident_scope_lab.py`:

1. Why does the result include `p-batch-03` even though the Job finished?
2. Why is `p-pay-04` excluded from peers?
3. If a Pod starts at exactly `09:15`, does it overlap under half-open intervals?
4. Can `E06 403` be recorded as a successful Secret read?
5. What additional resource diff does `E04 200` require?
6. Add node UID and process/container lifecycle to the model.
7. Add a test ensuring `p-orders-05` is never mapped to the `node-a` incident.

### Exercise 13 — Classifying 14 Scenarios

Select four scenarios from Section 28 (covering different spread paths) and write `edge, prerequisite, evidence, observed, inferred, unknown, status, containment owner`. Explain a case where a co-resident workload suffers availability impact without unauthorized data access.

### Exercise 14 — Privacy and Forensic Preservation

A team's incident report accidentally includes raw JWT/`Secret.data` from `kubectl get -o yaml`. Outline a plan to restrict access, revoke/rotate tokens, audit storage/exports/backups, preserve sanitized evidence, and fix the playbook. Why doesn't a checksum of a raw dump prove the node wasn't compromised?

### Exercise 15 — End-to-End Investigation Proposal

A 200-node SaaS runs billing, payments, reporting, and public CI teams sharing a registry/KMS, with some workloads on Kata. Pod A suffers RCE, its cloud role can read several buckets, and a CI registry-push token may be exposed; the node sensor dropped 8 minutes. Produce:

1. Initial foothold, T0, and confidence.
2. Compute/network/control/data/supply-chain trust graph.
3. Historical Pod/node overlaps and node trust decision.
4. Service destinations and CNI/mesh attribution.
5. Kubernetes RBAC/SA/API audit and cloud IAM evidence plan.
6. PVC/RWX, object storage, backups, and snapshots assessment.
7. Registry tag/digest/provenance/CI signing path comparison.
8. Impact classification across `CONFIRMED`/`SUSPECTED`/`EXPOSED`/`UNKNOWN`.
9. Guest-Kata visibility gaps and source independence notes.
10. Containment avoiding uncontrolled drains/redeploys.
11. Node/credential/data recovery, smoke tests, and SLOs.
12. Privacy, evidence chain of custody, and business/legal sign-offs.
13. Three-sentence executive summary avoiding unfounded exfil/root-compromise claims.
14. Closure criteria and remaining missing evidence.
15. Three assumptions which, if false, alter scope.

**Criteria:** Use zero exploits, read zero real tokens, make zero live RBAC/Node/PVC changes. Match controls to attack paths, avoid blaming compromise solely on co-residence, and avoid dropping from scope due to missing logs.

## 30. Checklist for Assessing Blast Radius to Nodes and Other Workloads

Use this checklist for **every incident, node pool/cluster, and data classification**. Items lacking evidence must be marked `UNKNOWN/NEEDS_REVIEW`, never PASS. "Not applicable" requires an owner and rationale.

### 30.1. Activation, Classification, and Time

- [ ] Incident ID, commander, platform/IR/data owners, and communication channels established.
- [ ] Initial foothold/asset type/tenant/source alert verified.
- [ ] T0 is the earliest credible suspicious event, not merely alert ingest time.
- [ ] T1/end window, containment time, and time precision recorded.
- [ ] `occurred_at`/`ingested_at`, clock skew/boot ID documented where needed.
- [ ] Data sensitivity and customer/privacy/business impact determined.
- [ ] Confirmed, suspected, exposed, not observed in scope, and insufficient evidence distinguished.
- [ ] Threat model and asset graph versioned as evidence evolves.
- [ ] Every scope expansion/reduction decision and risk owner audited.

### 30.2. Process/Pod Initial Foothold

- [ ] Process exec/file/network/credential events record source, outcome, and identifiers.
- [ ] Process UID, eUID, capabilities, seccomp/LSM, and userns semantics clear.
- [ ] Parent/child process tree and image digest/entrypoint baseline reviewed.
- [ ] Pod UID, container ID, node, restart/start times, and owner refs recorded.
- [ ] Sibling sidecars/init/ephemeral containers in the same Pod reviewed for interaction.
- [ ] Shared Pod volumes/localhost endpoints/Unix sockets inventoried.
- [ ] Auto-mounted/manually projected SA tokens, app secrets, and cloud identities checked.
- [ ] `RuntimeClass`/CRI handler and VM guest visibility verified where present.
- [ ] Successful secret read/exfiltration never inferred from file-open or single flow alone.
- [ ] `EPERM`/`403` never treated as successful privilege or API access.

### 30.3. Node/Host Trust

- [ ] Host interfaces/privilege exposures (`privileged`, caps, `hostPath`, namespaces, sockets) inventoried.
- [ ] Kernel/CRI/kubelet/CNI/CSI and node agent patch/integrity evidence assigned an owner.
- [ ] Host-root/kernel compromise indicators distinguished from Pod RCE.
- [ ] Node instance identity/UID/provider ID and boot/reimage lifecycle reviewed.
- [ ] Sensor health/attach/drops/gaps and log trust evaluated.
- [ ] When host compromise is suspected, independent API/cloud/network/remote logs used.
- [ ] Privileged system DaemonSets and node credentials included in potential scope.
- [ ] Shared kernel vs. VM-based sandbox actual handler distinguished.
- [ ] Nodes checked for cloud metadata/instance role exposure.
- [ ] Node reimage/rebuild trust decision approved, not just restarting Pods.

### 30.4. Historical Co-Residence

- [ ] Incident window and half-open Pod start/end intervals used.
- [ ] Pod UID/node instance used, not solely Pod name/current Pod IP.
- [ ] Terminated Jobs, deleted Pods, and init/sidecar instances included where data exists.
- [ ] Owners/tenants/workload classes/data sensitivity of peers separated.
- [ ] Privileged CNI/CSI/observability agents on the node listed.
- [ ] Shared PVC/devices/GPU/CPU contention checked, not only kernel attack paths.
- [ ] Workloads scheduled post-containment/restart tracked on a separate timeline.
- [ ] Gaps in historical scheduling explicitly reported rather than guessed.
- [ ] Co-residents never bulk-classified as `CONFIRMED_AFFECTED`.

### 30.5. Kubernetes Control-Plane/RBAC

- [ ] Related ServiceAccounts/token mounts/`TokenRequest`s inventoried (without reading tokens).
- [ ] Roles/ClusterRoles/Bindings and permission history reviewed across the incident window.
- [ ] Dangerous verbs/subresources, namespace labels, and admission policies checked.
- [ ] API audit `userInfo`/`objectRef`/`verb`/`stage`/`responseStatus` correlated with resource diffs.
- [ ] Controller/Deployment/ReplicaSet/Job creations and actual Pods checked separately.
- [ ] Direct API writes/`pods/exec`/ephemeral containers audited where relevant.
- [ ] Principal calling the API distinguished from which process/Pod held the token.
- [ ] `403`/authorization denials never misclassified as Secret disclosure.
- [ ] Plan exists to revoke/rotate grants/tokens realistically while accounting for availability.
- [ ] `cluster-admin`/management-plane trust evaluated separately from host compromise.

### 30.6. Cross-Node Network/Service

- [ ] Actual CNI/provider network policy enforcement and policy history verified.
- [ ] Source Pod UID/container/time and network 5-tuple/bytes/verdict metadata captured.
- [ ] NAT/ClusterIP/EndpointSlice/mesh/proxy backend mappings examined.
- [ ] Flows missing backend identity kept at service-level scope.
- [ ] Pod IP reuse/`hostNetwork`/node-local endpoints accounted for.
- [ ] Reachability never equated with peer command execution/privilege escalation.
- [ ] Destination application/database audits checked to confirm unauthorized actions.
- [ ] Cloud metadata, Kubernetes API, egress gateways, and public internet treated as separate paths.
- [ ] No network scans/lateral probes executed from suspect production Pods.

### 30.7. Storage/Data/Shared Artifacts

- [ ] PVC/PV/CSI volume/backend IDs and mount read/write intervals inventoried.
- [ ] RWX/RWO/ROX semantics never confused with tenant ACLs.
- [ ] Shared volumes/caches/`hostPath`/ConfigMap/Secret projections reviewed.
- [ ] File open/read/write/rename outcomes attributed to owners/processes where supported.
- [ ] File digests/snapshot/backup histories and downstream consumers checked.
- [ ] Writer Pod never assumed solely from a shared ServiceAccount without sufficient evidence.
- [ ] Object storage/DB/KMS data-plane logs protected and reviewed.
- [ ] Freezes/snapshots/quarantines coordinated with data owners to avoid breaking consistency.
- [ ] Sensitive contents kept out of incident tickets/chat/SIEM exports.

### 30.8. Cloud IAM, Registry/CI, and Supply Chain

- [ ] Cloud workload identity federation/instance roles/metadata paths inventoried.
- [ ] Cloud API outcomes, resource scopes, sources/sessions, and regions/clusters audited.
- [ ] Principals shared across namespaces/clusters tracked as separate potential scope.
- [ ] Registry pushes/pulls/mutable tags and digest history reviewed.
- [ ] App image digests/signatures/SBOMs/provenance and node guest images checked where relevant.
- [ ] CI/GitOps/release/signing credentials and shared caches evaluated.
- [ ] Downstream deployments/pull timestamps/runtime `imageID`s inventoried.
- [ ] Pods sharing a tag never assumed to run identical digests.
- [ ] Suspect artifacts preserved/quarantined prior to rollback/cleanup.
- [ ] Credential revocation/rotation and signed rebuilds assigned owners.

### 30.9. Evidence Quality and Forensic Trust

- [ ] Every assertion cites event ID/source/provenance/time/outcome.
- [ ] Coverage/drops/retention/backpressure/clock offsets documented.
- [ ] Compromised host's sensor never used as sole independent source.
- [ ] API audit/flows/cloud logs/registry history used for corroboration.
- [ ] Deduplication prevents multiplying one event into fake independent evidence.
- [ ] Process PID/PID namespace/start time and Pod UID correlations verified.
- [ ] Missing source metadata recorded as `unknown`, never flipped to false.
- [ ] Evidence bundle hashes/custody/versions follow approved SOP.
- [ ] Access control, encryption, retention, and sanitized exports verified.
- [ ] Never run exploits/network scans/privileged host debugging to plug evidence gaps.

### 30.10. Containment and Recovery

- [ ] Containment targets exact spread paths with proper approval.
- [ ] Cordon/drain/delete/network isolation side effects evaluated independently.
- [ ] PDBs, replica capacity, CSI mounts, and critical workloads accounted for.
- [ ] Suspect images/credentials prevented from spreading to clean nodes during drains.
- [ ] Forensic evidence preserved prior to destruction when feasible and safe.
- [ ] Compromised or exposed credentials restricted/revoked/rotated per risk.
- [ ] Lost host trust → reprovision/rebuild/patch plan from approved images.
- [ ] Data/registry artifacts verified prior to reuse.
- [ ] Negative access tests, policies, monitoring, and app readiness verified post-recovery.
- [ ] Recovery decisions track node trust, identity trust, and data integrity separately.

### 30.11. Communications and Postmortem

- [ ] Affected vs. exposed vs. unknown assets separated in executive summaries.
- [ ] Never write "breached" when seeing only reachability or missing logs.
- [ ] Customer/privacy/legal/compliance notification decisions assigned owners.
- [ ] Service/tenant impact and uncertainty recorded with timestamps.
- [ ] Updates cite evidence IDs, next actions, accountable owners, and review times.
- [ ] Root cause and false positive/visibility gaps analyzed.
- [ ] Regression actions integrated into hardening, RBAC, network/storage, and supply chain.
- [ ] Never treat "zero alerts" or "Pods Running" as closing proof.

### 30.12. Release/Incident Closure Decision Matrix

| Status | Conditions |
|---|---|
| **BLOCK** | Host compromise uncontained, unauthorized writes ongoing, suspect image/identity still deploying, sensitive data lacks owner response |
| **NEEDS_REVIEW** | Co-residence history missing, cloud/RBAC/data impact unreviewed, event loss/retention unclear, node trust unknown |
| **CONDITIONAL_RESTORE** | Residual risks owner-accepted, compensating controls/monitoring time-bound with review deadline |
| **PASS_SCOPE_ASSESSMENT** | Confirmed/exposed/unknown sets documented with evidence, source confidence, time windows, and owners |
| **PASS_CONTAINMENT** | High-risk attack paths blocked/constrained, identity/asset responses verified |
| **PASS_RECOVERY** | Node/data/identity/supply chain restored with tests and sign-offs |
| **PASS_POSTMORTEM** | Root cause/impact/notifications/gaps/controls/owners documented and tracked |

Never use `PASS_SCOPE_ASSESSMENT` as a claim that "no compromise remains"; it certifies only that scoping followed proper evidence standards. An incident may operate conditionally while some unknowns persist if risks are transparently accepted and documented.

## 31. Frequently Asked Questions

**1. Does RCE in a Pod mean the node is compromised?**

No. Process RCE does not itself prove the kernel/container runtime boundary was breached. Host-level indicators/forensics and privilege/host-integration checks are required.

**2. If they share a host kernel, are all Pods on the same node hacked?**

No. A shared kernel poses a risk path if the host is compromised, yet co-residence alone is only potential exposure absent actual impact evidence.

**3. Do we need to check already-deleted Pods?**

Yes. Short-lived Jobs, terminated Pods, or recreated Pods may have co-resided on the node at T0 even if absent from `kubectl get pods`.

**4. Is `kubectl get pods -A -o wide` enough to find peers?**

No. It shows mostly current state and cannot reconstruct full historical node assignments/container IDs/Pod deletions.

**5. How does Pod UID differ from Pod name?**

Pod UID identifies a single instance; names can be reused after recreation, notably in StatefulSets. Join using UIDs and lifecycle timestamps.

**6. Is node name sufficient as host identity?**

Not always. Autoscaling/recreation can reuse names; include node UID/provider instance ID/boot time when relevant.

**7. Are Pods on other nodes out of scope?**

Not necessarily. Network services, Kubernetes/cloud credentials, and shared PVC/registry/CI paths cross nodes without kernel escapes.

**8. Are lateral movement and blast radius the same thing?**

No. Lateral movement is an actor extending control/actions across boundaries; blast radius covers both impacted and at-risk assets per classification/evidence.

**9. Does reachability prove the attacker reached Pod B?**

No. Having a route or flow does not prove unauthorized actions/successful exploitation. Destination app/API/data-plane evidence is needed.

**10. Are high network flow `bytes_out` proof of exfiltration?**

No. Exporters count flow bytes; they do not confirm content is customer data or even attribute the sending process when attribution is missing.

**11. Does a Service IP always map to one fixed backend Pod?**

Not always. Kubernetes Services load balance; check EndpointSlice/proxy/backend log history and time-aware mappings.

**12. Does NetworkPolicy YAML guarantee ingress/egress was blocked during the incident?**

Not automatically. The CNI must enforce it, and exact policies/namespace labels **at incident time**, plus exceptions/`hostNetwork`/service mesh paths, must be checked.

**13. How does `kubectl auth can-i` help in IR?**

It queries current authorization for a principal at call time; it neither reconstructs historical RBAC grants nor proves an attacker used a token.

**14. Does a mounted ServiceAccount token mean it was stolen?**

No. Mounting shows exposure/capability; file access/API usage/token issuance and attribution are required to conclude theft.

**15. Does deleting a Pod revoke copied tokens?**

Never assume so. Token validity/bound-object/TTL/revocation behavior depends on token type/platform; review and execute proper identity responses.

**16. Does RBAC role `patch deployments in orders` automatically apply to `payments`?**

No if scoped via a RoleBinding in `orders`; ClusterRoles/ClusterRoleBindings and other bindings must be checked independently.

**17. Does an API `403` prove the attacker read the Secret?**

No. It shows a denied request per API response, though still a suspicious attempt.

**18. Does an API `200` on patching a Deployment prove the new Pod is Running?**

No. Desired state changed, whereas controller/scheduler/admission/kubelet/image pulls are separate subsequent steps.

**19. Does Kubernetes API abuse prove container escape?**

No. A process inside a container holding a mounted token/RBAC grants can call the API without escaping the host kernel.

**20. Do Cloud IAM and Kubernetes RBAC share the same scope?**

No. Cloud principals hold permissions via provider IAM/trust policies; Kubernetes RBAC governs cluster APIs. A workload can hold either or both.

**21. Does cloud `ListObjects` prove object contents were read?**

No. It proves a successful list operation per service semantics; `GetObject`/data-plane audits are needed to confirm content reads, if logged.

**22. Does storage `ReadWriteMany` isolate tenants automatically?**

No. RWX is a mount/access mode; backend ACLs/UID/GIDs/storage credentials and volume mappings enforce access.

**23. Does a shared PVC mean Pod A altered Pod B's data?**

No. It may be exposure only. Confirm via file write success, exact process/Pod/owner mapping, digests/snapshots, and downstream consumption.

**24. If file tampering is confirmed, is the node kernel compromised?**

Not necessarily. An app with legitimate write access to shared data can cause integrity impact with zero host/root privilege.

**25. Does an identical image tag prove Pods ran identical bytes?**

No. Tags are mutable; verify OCI digests/runtime `imageID`s, registry history, and pull times.

**26. Does a signed image guarantee the Pod won't be compromised?**

No. Signatures/provenance improve supply-chain trust when verified; apps can still suffer RCE, excessive IAM, or runtime flaws.

**27. Does a scanner-reported kernel CVE prove kernel escape?**

No. A CVE is a finding/risk prerequisite; exploit confirmation demands independent evidence—never run public PoCs in production.

**28. Do Kata/microVMs completely eliminate same-node kernel risk?**

No. They alter the guest-host boundary per implementation, yet hypervisor/VMM, host agents, device I/O, and identity/network/storage risks remain.

**29. Does a host eBPF sensor see every process inside a Kata guest VM?**

Not by default. The host may see VMM/proxies rather than all guest syscalls; use supported guest instrumentation or runtime-specific evidence.

**30. If a sensor records zero events for 3 minutes, can we conclude nothing happened?**

No. That is a visibility gap; check independent API/cloud/network/remote logs and record uncertainty.

**31. Why distinguish event time from ingestion time?**

Queue/network lag or host clock skew makes arrival order differ from occurrence order. Timelines must retain both.

**32. Is `kubectl delete pod` sufficient containment?**

No. Controllers can recreate the Pod, credentials can stay valid, host/registry/data may remain compromised, and evidence can vanish.

**33. Does `kubectl cordon NODE` stop current Pods?**

No. Cordon blocks new scheduler placements per semantics; it does not isolate networks or halt running workloads.

**34. Why can `drain` spread scope wider?**

Eviction prompts controllers to spawn Pods elsewhere, carrying the same suspect images/credentials onto clean nodes if artifacts/identities aren't blocked first.

**35. When host-root compromise is suspected, is restarting Docker/containerd enough?**

Insufficient to restore root of trust if the host was compromised. Forensic assessment, rebuild/reimaging, and credential/data/supply-chain recovery are needed per evidence.

**36. How do you evaluate host integrity when local logs may be tampered?**

Use independent Kubernetes API audits, cloud control/network logs, remote sensor telemetry, and authorized forensic evidence; document source limits.

**37. Should you run a vulnerability exploit yourself to confirm lateral movement?**

Never in production. Rely on vendor advisories, runtime/config inventories, evidence-based analysis, and security tests in approved isolated sandboxes.

**38. When do you report `CONFIRMED_AFFECTED` for workload B?**

When credible evidence shows unauthorized modification/access/control or direct impact on B per scenario—not co-residence/reachability alone.

**39. When do you narrow scope?**

When evidence confirms an attack path did not exist during the incident window, or sources with adequate coverage/quality show zero related actions within scope; retain unknowns/residual risks.

**40. When is blast-radius assessment considered complete?**

When confirmed/exposed/unknown assets, node/cluster/cloud/data/supply paths, source limits, containment/recovery, communications, and sign-offs are documented and verified as far as feasible—without fabricating certainty for lost logs.

## 32. References, Glossary, and Decision Template

Use the links below to verify exact terminology and mechanics. Concrete behavior still depends on **Kubernetes minor version, Linux kernel, runtime/CRI, CNI/CSI, cloud IAM, audit policy, storage backend, and vendor implementation**. For real systems, check release notes and cluster configurations; never assume one command or illustrative manifest secures every environment.

### 32.1. Kubernetes Workloads, Node Identity, and Scheduling

- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): Pod lifecycles, shared resources, and UIDs.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, conditions, container states, and restarts.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): node objects, lifecycles, and conditions.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, node affinity, and scheduler placement.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): placement semantics, not a hypervisor boundary.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollouts, revisions, and Pod template vs. actual state.
- [Kubernetes — ReplicaSets](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/): controllers creating Pods and desired state.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): short-lived workloads and cleanup implications.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): recurring Jobs, historical executions.
- [Kubernetes — Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet-managed node workloads.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): CRI runtime handlers and sandboxed Pod execution.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): eviction, PodDisruptionBudgets, and availability.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): admin-only impactful operation, **not a lab command**.

### 32.2. Kubernetes Identities, Network, Storage, and Audit

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload API identities, projected/bound tokens, and mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles/ClusterRoles/Bindings, verbs, `impersonate`/`escalate`/`bind`, and namespace scope.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): identity and API authentication flows.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authz decisions and `Forbidden` errors.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission vs. authorization; resource policy gates.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy levels/stages, sensitive request bodies, and logs.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline/restricted/privileged policies.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): Namespace enforce/warn/audit.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Linux UID/GID, capabilities, seccomp, privilege escalation.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): API semantics and CNI enforcement.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): Service addresses and backends.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint identity and topology.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, access modes, reclaim, and storage lifecycles.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): secret exposure, access controls, and protecting sensitive data.
- [Kubernetes — Cluster Logging](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container logging architecture and limitations.

### 32.3. Linux, Runtime, Network Observability, and Supply Chain

- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): shared-kernel namespaces.
- [Linux user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): host/container UID mapping.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): root capabilities and Linux privilege model.
- [Linux cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): resource limits and availability impact.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering.
- [Linux kernel documentation](https://docs.kernel.org/): audit, Linux security/LSM, and kernel interfaces.
- [Docker Engine security](https://docs.docker.com/engine/security/): rootless/runtime/user namespace/socket privileges.
- [containerd](https://containerd.io/): container runtime architecture.
- [gVisor documentation](https://gvisor.dev/docs/): userspace-kernel sandbox model and host visibility.
- [Kata Containers](https://katacontainers.io/): VM-based sandbox/guest kernel boundary.
- [Falco](https://falco.org/docs/): syscall/runtime detection rules, telemetry, and limitations.
- [Tetragon](https://tetragon.io/docs/): eBPF runtime events, process tracing, and Kubernetes context.
- [Cilium Hubble](https://docs.cilium.io/en/stable/observability/hubble/): network flow metadata and policy visibility.
- [OpenTelemetry](https://opentelemetry.io/docs/): logs, traces, metrics, collectors, and correlation; does not replace kernel forensic sources.
- [Sigstore](https://docs.sigstore.dev/): artifact signing/verification.
- [SLSA](https://slsa.dev/): build provenance/supply-chain integrity.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): OCI manifests/digests and image identity.

### 32.4. Incident Response, Threat Modeling, and Container Security

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image/runtime/host/orchestrator threat model.
- [NIST Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/): incident response lifecycle and related revisions/guidance.
- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): container attack techniques and detection mapping.
- [MITRE ATT&CK — Cloud Matrix](https://attack.mitre.org/matrices/enterprise/cloud/): cloud identity/control-plane lateral activity.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, NetworkPolicy, and supply chain.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): container privileges/host exposures.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): cluster/node baseline controls.
- [CISA Incident Response Playbooks](https://www.cisa.gov/resources-tools/resources/federal-government-cybersecurity-incident-and-vulnerability-response-playbooks): structured IR reference workflows; adapt to organization.

**Note:** These documents inform methodology and architecture; they do not confirm whether a specific incident had a compromised node, successful exfiltration, or affected customer data. Evidence must come from authorized systems with intact provenance.

### 32.5. Glossary

| Term | Definition used in this lesson |
|---|---|
| **Foothold** | Location with evidence the actor gained initial control or began unauthorized activity |
| **Lateral movement** | Extending impact/control across to another asset via an attack path |
| **Blast radius** | Scope of assets impacted or at risk across control boundaries |
| **Reachability** | Able to reach an endpoint/resource via routes/grants; does not prove successful access |
| **Exposure** | Existing access path or effective permission capable of causing impact |
| **Confirmed affected** | Credible evidence of unauthorized access/modification/control/impact |
| **Suspected affected** | Aligned indicators lacking definitive proof |
| **Insufficient evidence** | Inadequate coverage/identity/outcome to reach a conclusion |
| **Not observed in scope** | No activity seen in specified sources/timeframes; does not guarantee non-occurrence |
| **Residual risk** | Remaining risk after controls/recovery, assigned an owner |
| **Shared-kernel container** | Linux container sharing the host kernel with peer workloads |
| **Node trust** | Confidence level in kernel/OS/runtime/kubelet/node agents and identifiers |
| **Co-residence** | Workloads running concurrently on the same node instance |
| **Pod UID** | Identifier of a single Pod instance, distinct from display name |
| **Container ID** | Identifier of a runtime container instance; changes on restart |
| **Node UID / instance identity** | Distinguishes separate creations/recreations of a node |
| **CRI** | Container Runtime Interface used by kubelet to talk to the runtime |
| **HostPath** | Mounts a host filesystem path into a Pod, potentially exposing host data paths |
| **Runtime socket** | Container runtime administrative interface; can carry elevated privileges |
| **ServiceAccount** | Workload identity for the Kubernetes API, distinct from Linux UID |
| **RoleBinding** | Binds Kubernetes roles to principals within a scope |
| **Kubernetes API audit** | Log of API requests, actors, resources, and outcomes per policy |
| **CNI** | Container Network Interface and its enforcement/telemetry implementation |
| **NetworkPolicy** | Policy API for Pod network traffic, requiring CNI support |
| **EndpointSlice** | Kubernetes endpoints/resource grouping for Service backends |
| **PVC/RWX** | PersistentVolumeClaim/mount mode supporting multiple readers/writers when backed properly |
| **Cloud IAM** | Provider identities, trust policies, and grants outside Kubernetes RBAC |
| **Image digest** | Identity of OCI artifact manifest/content, distinct from mutable tags |
| **Provenance** | Evidence of artifact creation process under a supply-chain trust model |
| **Incident window** | Explicitly stated investigation timeframe with uncertainty |
| **Event time** | Timestamp when activity occurred per the source |
| **Ingest time** | Timestamp when backend received the event |
| **Event loss / coverage gap** | Telemetry missing or unobservable |
| **Independent evidence** | Observation source isolated from systems suspected controlled by the actor |
| **Containment** | Controlled limitation of attack paths/ongoing impact |
| **Cordon** | Marks a node unschedulable without stopping running Pods |
| **Drain** | Evicts/drains workloads from a node per Kubernetes constraints |
| **Forensic preservation** | Retaining evidence and chain of custody per procedure |
| **PASS_SCOPE_ASSESSMENT** | Scope assessment documented with evidence/unknowns/owners |
| **PASS_CONTAINMENT** | High-risk attack paths controlled and verified |
| **PASS_RECOVERY** | Node/data/identity/supply-chain services restored with evidence |

### 32.6. Final Decision Template

```yaml
# DOCUMENTATION FIXTURE; do not apply to real clusters.
incident_id: IR-SCOPE-LAB-007
time_window_utc:
  start: "2026-12-14T08:45:00Z"
  end: "2026-12-14T09:15:00Z"
initial_asset:
  pod_uid: p-orders-01
  node_instance: node-a-fixture
  evidence: [E01]
classification:
  confirmed_affected:
    - asset: p-orders-01
      reason: unexpected-process-exec-success
    - asset: orders-orders-worker-deployment
      reason: successful-unapproved-patch-and-diff
  suspected_affected:
    - asset: node-a-host
      reason: not-confirmed-requires-independent-integrity-review
  exposed_potential:
    - asset: p-cache-02
      reason: historical-same-node-and-shared-storage
    - asset: p-batch-03
      reason: short-job-historical-overlap
    - asset: p-agent-06
      reason: privileged-system-agent-co-resident
    - asset: payments-service
      reason: network-contact-backend-unresolved
  unknown:
    - file-content-exfiltration
    - host-kernel-compromise
    - exact-rwx-writer-pod
    - node-events-during-sensor-gap
controls_to_verify:
  - credential-scope-and-rotation
  - node-integrity-and-pod-scheduling-history
  - api-audit-and-deployment-revision
  - network-service-backend-mapping
  - shared-pvc-data-integrity
  - registry-image-digest-provenance
  - remote-sensor-coverage
restore_decision: NEEDS_REVIEW
incident_owner: security-commander
platform_owner: platform-security
notes: "Synthetic exercise; no containment actions executed."
```

**A complete record does not substitute for real forensic results.** `confirmed` values in the fixture derive from synthetic assumptions/evidence and describe no real system or incident.

## Summary

**Assessing lateral spread scope from a container to nodes and other workloads is a problem of trust boundaries, time, and evidence—not merely counting Pods currently running on the same node.** An unexpected shell inside a Pod does not prove kernel escape; a Pod co-resident on a suspect node represents exposure rather than confirmed compromise; and credential/API/PVC/registry paths can carry an incident onto workloads on other nodes without ever breaching the host kernel.

To reach responsible conclusions, **establish foothold → build incident time window → reconstruct historical Pod UID/node co-residence → inspect network/API/cloud IAM/storage/supply-chain edges → join independent sources and outcomes → classify confirmed/suspected/exposed/unknown → contain proportionately → recover nodes, identities, data, and artifacts → update reports**. Network flows do not prove exfiltration, `403` is not a successful API read, `EPERM` is not privilege escalation, image tags do not identify running bytes, and sensor silence does not mean activity absence.

A sound DevSecOps incident-closure decision specifies **the confirmed affected asset set, precautionary exposed asset set, evidence gaps, verified containment/recovery controls, protected sensitive data, and owners accepting residual risk**. Only then can scope be bounded accurately without missing real exposure or making overstated claims.
