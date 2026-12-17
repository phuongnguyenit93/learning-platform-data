# Isolating Workloads and Network Traffic by Incident Severity

## 1. Context: Respond Quickly, Yet Isolate the Right Target

A payment system running in Kubernetes has a Pod `payments-api-7f8d...` sending abnormal traffic to an unapproved destination. A runtime tool alerts that an unknown process is reading sensitive files and opening outbound connections. The on-call engineer may want to run `kubectl delete pod` immediately. However, a deleted Pod can be recreated by its ReplicaSet with the same misconfigured image, memory/process evidence is lost, and malicious traffic continues on the new Pod. Conversely, applying a "deny all" NetworkPolicy without checking existing policies may **fail to block traffic**, because standard Kubernetes NetworkPolicy uses the **union of allow rules**, with no overriding deny precedence.

The real problem is: **which incident severity requires which isolation measure, on which workload/identity/node and network flows, for how long, and with what risks to evidence and availability?**

This lesson belongs to the **Incident Response** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, where learners progress from securing images/builds/registries, SBOMs, and CVE scanning to Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident handling. This lesson focuses on **isolating workloads and network traffic by incident severity** in Docker and Kubernetes. The techniques demonstrated serve defensive purposes, with proper authorization, pre/post checks, and recovery paths; never assume every command is permitted on production.

> **Core thesis:** Effective isolation occurs only when responders identify the **asset, traffic paths, scope, and enforcement mechanism**, verify via reliable observation, preserve evidence, and account for controller lifecycles. "Policy applied" is not the same as "traffic actually blocked."

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Classify an incident by urgency, confidence, and blast radius, avoiding conflating severity with a single isolated signal.
2. Select the right isolation layer: process/container, Pod, Service/Ingress, namespace, node, registry/identity, or network segment.
3. Distinguish **containment**, **eradication**, **recovery**, and **evidence preservation**.
4. Explain Kubernetes NetworkPolicy semantics: default allow when non-isolated, additive union of allow policies, independent ingress/egress control, and CNI support requirements.
5. Design conditional quarantine policy templates, understanding limitations when existing allow policies, hostNetwork/node traffic, DNS, and established connections exist.
6. Compare `cordon`, `drain`, `scale`, `delete`, `pause`, Docker network disconnect, and when those operations are **not** equivalent to isolation.
7. Analyze ServiceAccounts/RBAC/credentials and the risk that an attacker continues calling the Kubernetes API or backends even after the Pod is network-restricted.
8. Maintain chain of custody, timestamps/logs, Pod UID/image digest, and dependency maps before altering state.
9. Perform safe exercises using in-memory fixtures, review-only manifests, read-only commands, or server dry-runs in an authorized lab.
10. Verify negative/positive checks after isolation, decide escalation, and execute approved rollback/recovery.

## 2. Concepts That Must Not Be Conflated

### 2.1. Containment, Eradication, and Recovery

| Phase | Question | Example |
|---|---|---|
| **Identification / triage** | Is the event real? Scope? Which assets? | Correlate alerts, Pod UID, node, flow logs |
| **Containment** | Which harm path to cut immediately, and how to preserve evidence? | Block C2 outbound, sever Service exposure, quarantine node |
| **Eradication** | Remove root cause after investigation | Rebuild image, patch CVE, remove unauthorized persistence, revoke tokens |
| **Recovery** | Restore service in a trusted state | Redeploy known-good digest, reopen traffic incrementally |
| **Lessons learned** | Prevent recurrence and update processes | Admission, RBAC, network baselines, tabletops |

Containment does not automatically fix compromised images, leaked credentials, or backdoors in source code. Recovery cannot merely be "removing the quarantine label" before knowing the root cause.

### 2.2. Workload Isolation vs. Traffic Isolation

- **Workload isolation:** constraining a process/container/Pod or workload group, limiting its ability to continue running, be recreated, use volumes, and use identities.
- **Network isolation:** modifying inbound/outbound flows between Pods, Services, external destinations, metadata endpoints, and namespaces/tenants.
- **Identity isolation:** invalidating or narrowing tokens, ServiceAccount permissions, cloud IAM credentials, registry tokens, and application sessions.
- **Host/node isolation:** reducing interaction between a suspected compromised node and the cluster or other systems while coordinating investigation.

Most serious incidents require **coordinated multi-layer actions**: blocking egress still leaves stolen tokens usable from external devices; revoking tokens still leaves a process able to pivot laterally to other workloads.

### 2.3. "Network Disconnected" Does Not Guarantee "Quarantined"

If a Pod has multiple NICs/network attachments, if the CNI does not enforce NetworkPolicy, or if a broad allow policy exists, a single network change may fail to block all flows. Define an **allowed/denied flow matrix**, then measure actual traffic.

## 3. Threat Model Before Running Commands

### 3.1. Assets

- Customer data, secrets, credentials, tokens, kubeconfigs, registry keys.
- Pod/container processes, writable layers, volumes, PVCs, and node filesystems.
- Kubernetes API, scheduler/kubelet/CRI, admission, and control-plane logs.
- Ingress/API gateways, Services/Endpoints, egress gateways, DNS, internal databases, and external destinations.
- Artifact/image digests, SBOM/provenance, runtime process trees, and forensic evidence.
- Availability: payments, checkout, health services, quorum, message queues, and recovery controls.

### 3.2. Adversaries/Failures

| Type | Example | Isolation implications to consider |
|---|---|---|
| Trojanized image | Backdoor calling out for commands | Do not only block the current Pod; prevent creating Pods from that image |
| Application RCE | Unknown process reading token/PVC | Separate network, rotate credentials, preserve evidence |
| Credential theft | ServiceAccount token used from elsewhere | Pod NetworkPolicy does not block an attacker using a token from an external machine |
| Compromised node | Abnormal CRI/containerd/kubelet/host root | Pod-only isolation may be insufficient |
| Lateral movement | Pod scanning internal networks | East-west filtering by identity/namespace/network |
| Exfiltration | Egress to unknown domain/IP | Egress containment, DNS/flow evidence, destination validation |
| Misconfiguration | Broad allow policy or service mesh bypass | Check actual enforcement, not just YAML |
| Availability attack | Policy edit breaks DB/DNS/quorum | Phased isolation, SLO monitoring, emergency rollback |

### 3.3. Accurate Target Identification

Do not rely solely on Pod name because Pods can be recreated with different names/UIDs. Record:

~~~text
Cluster/context:
Namespace:
Pod name and UID:
Owner references (ReplicaSet/Deployment/Job/DaemonSet):
Node name:
ServiceAccount:
Image reference + imageID/digest:
Pod labels and selected NetworkPolicies:
Pod IP(s), Service/Endpoints, exposed ports:
Attached volumes and network interfaces:
Suspected outbound destinations:
Event timestamp source and timezone:
Incident ticket / approval / on-call:
~~~

UIDs/immutable references avoid isolating the wrong new Pod; labels/selectors can still be altered and must be governed by controllers/RBAC.

## 4. Severity Differs from Confidence: Two Decision Axes

### 4.1. Sample **Reference** Tiering

| Level | Signal | Recommended default action | Approval/escalation |
|---|---|---|---|
| **SEV-4 — monitor** | Isolated alert, no compromise evidence, low risk | Increase observation, check logs/flows; avoid hasty production changes | SRE/SOC per runbook |
| **SEV-3 — substantiated suspicion** | Traffic outside baseline, unclear actor/extent | Selectively isolate destination or one canary/test workload, increase evidence collection | Incident lead + service owner |
| **SEV-2 — high-probability compromise** | Unknown process + token access + abnormal egress | Isolate affected Pod/namespace flows, block C2, lock down appropriate identities | Security/Platform/SRE joint approval per authority |
| **SEV-1 — active harm/widespread impact** | Clear exfil, lateral movement, node/root compromise, multi-tenant | Controlled wide containment; node/network/credential quarantine and incident command | Incident commander/authorized emergency path |

This is an **example model**, not a universal severity definition for all organizations. Customer scale, data, regulatory environment, recovery time, and threat actor alter priority levels. Urgent action may be needed before 100% confidence when severe impact threatens; document the decision basis.

### 4.2. Confidence and Blast Radius

A high-severity alert with frequent false positives calls for **reversible, low-evidence-destruction** measures until confirmed. Conversely, signs that credentials are actively being used against the control plane may require revoking permissions outside the Pod before knowing the exact RCE vector.

### 4.3. Activation Authority

There is no automatic "IR permission" in Kubernetes. Responders must hold permissions through RBAC, IAM, network controllers, or break-glass policies. Permissions are granted upon approval and logged; never create cluster-admin, alter audit logs, or bypass admission to "isolate."

## 5. Containment Matrix by Severity, Scope, and Risk

| Condition | Priority isolation layer | Possible measures | Primary risk |
|---|---|---|---|
| Single Pod suspected of C2 egress | Pod egress and destination | CNI-specific deny, egress gateway/firewall, governed scope label | Standard NetworkPolicy deny sample can be overridden by another allow |
| Single app replica suspected compromised | Pod + identity + ingress | Quarantine traffic, remove from Service, preserve process evidence | Controller immediately replaces Pod, SLO impact |
| Entire Deployment runs malicious image | Release/owner controller + image | Block rollout/image digest, isolate ingress/egress, replace via known-good | Scaling/deleting before forensics destroys evidence |
| Tenant namespace laterally infected | Namespace/tenant network & RBAC | Boundary isolation, cross-namespace policy, credential revocation | DNS/K8s API/DB dependencies broken |
| Container shows host access indicators | Node/CRI/runtime | Node isolation per procedure, credential containment, assess co-located Pods | `cordon` alone does not block network |
| Credentials used externally | Identity/backend | Revoke/rotate tokens, IAM sessions, restrict Kubernetes API | Pod isolation does not revoke copied tokens |
| Internet DDoS against Service | Edge/Ingress/LB/API gateway | Rate limit, WAF/LB/route isolation, queue capacity | Pod-only NetworkPolicy does not stop external flood at edge |
| False alarm | Monitoring/triage | Gather additional evidence, revert unnecessary changes | Aggressive action causes needless downtime |

### 5.1. Mechanisms Differ by Enforcement Point

Ingress paths typically span multiple hops: external load balancer → ingress controller → Service → Pod; egress paths span: Pod → CNI/sidecar/service mesh → node/egress gateway → external network. Which layer you block determines **which traffic** stops; a rule blocking the frontend Service does not guarantee blocking direct Pod IP traffic or alternate outbound paths.

### 5.2. Isolation Is Not Deletion

Deleting a Pod or container is **eradication/takedown**, not automatically evidence-preserving containment. A reversible network control may be suitable prior to forensic snapshotting; however, if active exfiltration is underway, rapid containment may take precedence over complete evidence. The Incident Commander logs the trade-off.

## 6. First 60 Seconds Decision Flow (Conceptual)

~~~mermaid
flowchart TD
  A["Runtime/network alert"] --> B["Confirm context, Pod UID/node/owner"]
  B --> C{"Active harm / widespread compromise?"}
  C -->|"Yes"| D["Authorized emergency incident command"]
  C -->|"Unclear/No"| E["Triage + preserve minimum evidence"]
  D --> F{"Host or identities compromised?"}
  F -->|"Yes"| G["Node / identity / network containment"]
  F -->|"No"| H["Pod / Service / selected flow containment"]
  E --> I{"Evidence supports containment?"}
  I -->|"Yes"| H
  I -->|"Not yet"| J["Monitor + acquire targeted evidence"]
  G --> K["Verify denied and allowed flow matrix"]
  H --> K
  K --> L{"Remaining lateral/egress paths?"}
  L -->|"Yes"| M["Escalate enforcement layer and scope"]
  M --> K
  L -->|"No"| N["Eradication, recovery, evidence and postmortem"]
~~~

This is a conceptual decision flow, **not** a script executed in 60 seconds. On-call staff must know the list of playbooks/approvals and balance scene preservation against business impact.

### 6.1. Immediate Actions That Do Not Destroy Evidence

1. Identify incident ID, commander, and reliable timestamps.
2. Lock down Pod UID, namespace, node, controller, image digest, and network flows.
3. Enable or preserve logging/audit/flow collection per policy without recording raw credentials.
4. Record the **pre-change state** of NetworkPolicies, selectors, Service/EndpointSlices, and egress rules.
5. Choose the smallest blast-radius measure that **actually severs the harm path**; expand based on evidence if insufficient.
6. Measure post-check: new and existing connection attempts, allowed endpoints, Pod/controller availability, and customer SLOs.

## 7. Preserving Evidence Before Containment When Feasible

### 7.1. Volatile and Persistent Evidence

| Evidence | Volatility | What to save |
|---|---|---|
| Process tree, open sockets, command line | Can be lost on kill/restart | Minimized redacted metadata, process IDs, container ID |
| Memory/process state | Very volatile on termination, requires IR specialist | Collect via approved workflow, restricted access and storage |
| Container writable layer | Can be lost after delete/recreate | Forensic snapshot preserving provenance, never put straight into production |
| Kubernetes Pod status/events | Events expire, Pod deleted | Pod UID, owner, state, and timestamps |
| Runtime/CRI/node logs | Can rotate | Log range, node, timestamps, digest/chain of custody |
| Network flows/DNS/proxy | Sampled/limited retention | Source/dest/ports, bytes/time, decision; do not capture payloads beyond authority |
| PVC/data stores | Can be modified by process | Approved snapshot, access scoped per customer data sensitivity |
| Kubernetes API audit | Separate retention/backend | Username/verb/object/responseStatus, correlation ID |
| Container image | Tags can drift | Immutable image digest and provenance |

### 7.2. Authorized and Bounded Evidence Collection

Do not default to using `kubectl exec`, `docker exec`, `nsenter`, privileged DaemonSets, or dumping process memory without approval. These actions can alter the scene, leak secrets, or expand privileges. `kubectl logs` can reveal tokens/customer data; enforce redaction and access controls.

### 7.3. Hashes and Custody

Once a log/snapshot file is collected, record its content digest, timestamp, source Pod UID/node, collector identity, incident ID, and restricted storage location. A hash **does not** prove the log was not tampered with by the attacker **before** collection; cross-check multiple sources such as API audit, eBPF/CNI flows, service logs, and cloud telemetry.

### 7.4. Do Not "Save Evidence" at the Cost of New Harm

If exfiltration is ongoing, do not leave the network open indefinitely waiting for a memory dump. Balance containment speed against forensics and damage; intrusive acquisition belongs to authorized teams.

## 8. Traffic Mapping: Understand Who Talks to Whom Before Blocking

### 8.1. Identify Flows

~~~text
External ingress -> LoadBalancer / API gateway / Ingress -> Service -> Pod
Pod -> Pod in same namespace
Pod -> Pod in different namespace / different cluster
Pod -> CoreDNS / DNS resolver
Pod -> Kubernetes API / admission-related services
Pod -> database / message queue / secrets service
Pod -> egress gateway / NAT -> external network
Node hostNetwork / kubelet / runtime services -> control plane / Pod
~~~

A Pod may have multiple ports and containers/sidecars; Service selectors vary by labels; traffic may go directly to a Pod IP or through a mesh proxy. Inventorying Services/EndpointSlices/Ingress, NetworkPolicies, service mesh mTLS/AuthorizationPolicies, and CNI-specific policies helps choose the right enforcement point.

### 8.2. Allow and Deny Matrix

| Source | Destination | Protocol | Status under quarantine | Rationale |
|---|---|---|---|---|
| Suspected compromised Pod | Unapproved Internet | Any TCP/UDP | **DENY** | Sever exfil/C2 |
| Suspected compromised Pod | Other tenant Pods | Any TCP/UDP | **DENY** | Reduce lateral movement |
| All clients | Frontend Service of suspect Pod | App port | **DENY or route to clean replicas** | Prevent further exploitation/theft |
| Authorized forensic collector | Telemetry output | Per security design | **Scoped ALLOW** if genuinely required | Preserve evidence |
| Unaffected Pods | Shared database | App port | **ALLOW per existing policy** | Maintain availability |
| Affected workloads | DNS/Kubernetes API | DNS/API | **Depends on threat model**, never default allow | DNS/API can serve as C2/privilege channels |

Do not blindly allow DNS, time sync, or general HTTPS simply because "infrastructure needs it": DNS tunneling and proxied traffic are exfiltration channels. When telemetry exceptions are needed, use independent node/host collectors rather than letting the compromised workload directly push logs to arbitrary destinations.

### 8.3. Cannot Isolate by FQDN in Standard NetworkPolicy

Standard Kubernetes NetworkPolicy expresses selectors/IPBlocks/ports; it has no standard field to deny or allow DNS domain names by FQDN. CNI-specific FQDN policies/egress gateways may offer additional capabilities, yet domain-to-IP mapping, CDNs, DNS TTLs, IPv6, and DNS tunneling still require separate verification.

## 9. Kubernetes NetworkPolicy: Core Semantics

### 9.1. Directional Isolation

A Pod selected by a NetworkPolicy with `policyTypes: [Ingress]` becomes ingress-isolated and **only** receives inbound traffic permitted by at least one policy, subject to actual CNI/network exceptions and features. Similarly, `Egress` selecting a Pod requires egress traffic to be explicitly allowed. Without a matching policy, a Pod is typically non-isolated by standard Kubernetes NetworkPolicy in that direction.

### 9.2. Additive Allow Rule Semantics

If a Pod is selected by multiple NetworkPolicies, **the allowed flow set equals the union of allow rules**. Example:

~~~text
Policy A allows egress TCP/443 to 10.0.0.0/8
Policy B selects the same Pod but has egress: []
Standard Kubernetes NetworkPolicy result: TCP/443 allowed by Policy A can still pass.
~~~

`egress: []` is not a "deny override" over Policy A. Explicit deny/tiered priorities may exist in vendor-specific CNI policies; do not confuse them with standard NetworkPolicy.

### 9.3. Both Sides of a Connection

For Pod A sending to Pod B, traffic must be **permitted by egress policies applied to A and ingress policies applied to B** if the respective directions are isolated. For Internet egress, evaluate the sending Pod's policy, NAT/firewall/egress gateway path, and any bypass connections.

### 9.4. CNI Dependency

A NetworkPolicy object can be validly stored by the API server yet have **zero network enforcement** if the CNI plugin does not implement NetworkPolicy or supporting features are misconfigured. Test on the active CNI for both new and open connections. Never treat `kubectl apply -f policy.yaml` success as proof of isolation.

### 9.5. Node/Host Traffic Limitations

Traffic to/from nodes, hostNetwork Pods, kubelet, and host-to-Pod paths has plugin-dependent exceptions/behaviors; standard NetworkPolicy is not a host firewall. Kubernetes documentation notes Pod–node traffic allowances under specific conditions and does not guarantee all existing connections terminate immediately upon policy change. When node compromise is suspected, assess infrastructure network segmentation and node containment separately.

## 10. Minimal Quarantine NetworkPolicy Template — Not Sufficient Alone to Guarantee Blocking

### 10.1. Review-Only Template

~~~yaml
# TEMPLATE ONLY. DO NOT apply to production namespaces without checking other policies.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: incident-quarantine-no-allow
  namespace: ir-lab
  labels:
    security.example.invalid/owner: incident-response
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This policy selects Pods labeled `security.example.invalid/quarantine=true` **in namespace `ir-lab`** and declares no allow rules. It can isolate ingress/egress if no other allow rules match. **However, if another NetworkPolicy selects the same Pod and allows traffic, that traffic can still flow**.

### 10.2. Label Modification Permissions Are Critical

If an application/attacker holds `patch pods` or `patch deployments` permissions and alters Pod labels, the Pod may stop matching the quarantine selector. Use trusted automation/incident controllers, restrict RBAC, and enforce admission guardrails; avoid basing security solely on mutable labels editable by the workload owner.

### 10.3. Label and Namespace Scope Lifecycle

A policy in `ir-lab` does not automatically select Pods in other namespaces. `namespaceSelector` inside peers specifies communicating namespaces rather than applying a cross-namespace `podSelector` to external Pods. When isolating a namespace, ensure policies/models select all Pods in the target namespace and check corresponding allow policies.

### 10.4. Do Not Unthinkingly Target `default`

In labs use a dedicated authorized test namespace; in production use the real namespace specified in the change ticket. Never copy-paste policies into `default` or `kube-system`, as CNI enforcement could disrupt DNS/control plane/system agents.

## 11. Stronger Blocking Options When Multiple Policies Select a Pod

### 11.1. Why "Just Add Deny-All" Fails

Standard NetworkPolicy's additive allow model means an empty quarantine rule cannot "revoke" existing allow rules. To genuinely isolate, you must:

1. **Inventory all NetworkPolicies** selecting the current Pod and peer selectors in each direction.
2. Modify/narrow allow rules under change approval **where permitted**.
3. Use CNI policy tiers/explicit deny or gateway/firewall network enforcement where supported.
4. Consider moving the workload to a quarantine trust domain **after** preserving evidence and verifying semantics/cost.
5. Confirm flow-level denial using traffic tests/logs rather than merely reading YAML.

### 11.2. Tiered Deny Is Vendor-Specific

Cilium, Calico, or other CNIs may offer global/network policies, precedence, or explicit deny semantics that **vary by version/config**. Never treat a non-standard CNI resource as portable Kubernetes NetworkPolicy. These features require version-matched vendor documentation, change control, and live traffic testing.

### 11.3. Drawbacks of Network Firewalls Alone

Blocking egress at a gateway/node/cloud firewall can rapidly sever C2/Internet, yet still fail to block east-west traffic if workloads communicate directly inside the cluster. Conversely, blocking Pod-to-Pod via CNI does not stop a stolen token from accessing APIs externally. Apply coordinated layers.

## 12. Is the Policy Applied Properly? Check Ingress/Egress for Both IPv4/IPv6

### 12.1. IPv4 and IPv6

`ipBlock` expresses CIDRs for its corresponding protocol family. In dual-stack clusters, blocking or allowing only IPv4 without reviewing IPv6 can leave an open traffic path. Standard NetworkPolicy is not a priority "explicit deny all IPs"; evaluate rule unions across both address families per actual CNI.

### 12.2. NAT and Which IP Is Seen

Source/destination addresses visible to NetworkPolicy before/after NAT depend on the network plugin, Service routing, and node implementation. Never rely solely on one IP in a flow log to assert the original client; combine network flows, ingress/proxy metadata, and workload identities.

### 12.3. IP-Based Blocking Is Not Identity Blocking

Pods change IPs upon recreation; label-based selectors can pick up new Pods, whereas static IP lists miss them. Identity-aware authorization (service mesh/mTLS) enforces service identities, yet operates on a **different policy plane**; stolen tokens and bypass paths still require handling.

## 13. DNS Paths and Name Resolution Under Quarantine

### 13.1. DNS Is Both a Service Dependency and an Exfiltration Channel

Applications need DNS for service discovery, yet attackers can abuse DNS queries or UDP/TCP 53 for C2 signaling/exfiltration. Do not blindly allow all DNS queries for isolated Pods. If allowing CoreDNS only, require justification/monitoring/rate limits and verify no alternate DNS resolvers exist.

### 13.2. Conditional DNS Allow Example — Not Absolute Quarantine

~~~yaml
# OPTIONAL ALLOW EXAMPLE for a controlled lab; needs CNI and namespace label verification.
# DO NOT include in strict quarantine if the threat model prohibits DNS egress.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ir-lab-allow-cluster-dns-only
  namespace: ir-lab
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

This is an **additive allow rule**, permitting traffic to matching Pods on UDP/TCP 53. Label `k8s-app: kube-dns` is not guaranteed across all clusters; DNS might use NodeLocal DNSCache/node IPs or another plugin. This sample is not mandatory guidance to open DNS during an incident; verify exact DNS datapaths, node/local exceptions, and the threat model.

### 13.3. Watch Out for Established DNS Connections

Policy updates may not immediately terminate all established flows, especially TCP sessions/conntrack in CNIs or proxies. Measure both **fresh connections** and pre-policy flows; evaluate whether sockets must be actively closed or the network path quarantined at a stronger layer.

## 14. Ingress: Blocking Users from Reaching a Suspected Workload

### 14.1. Blocking Inbound Differs from Blocking Outbound

Once an API suffers RCE, reducing public ingress can stop new exploits, yet the compromised process can keep calling outbound networks. Conversely, denying egress does not block clients from sending requests to the app and receiving responses via connection-tracking reply paths. Design **both directions independently**.

### 14.2. Ingress Blocking Points

| Blocking point | What it blocks | What it cannot reliably block |
|---|---|---|
| External load balancer/WAF | Internet requests at entrypoint | East-west direct Pod IP traffic |
| Ingress/Gateway API route | Route/service-level ingress | Other service/port paths |
| Kubernetes Service selector | Pod selected as endpoint via Service | Direct Pod IP, existing connections, other Services |
| CNI ingress policy | Pod ingress per plugin/policy | Host-network/host-level exceptions depending on CNI |
| Service mesh auth policy | Application identity/path permissions | Traffic bypassing sidecar/mTLS if misconfigured |
| Node firewall/security group | Node/segment traffic | Internal flows not traversing the choke point |

### 14.3. "Removing Pod from Service" Is Not Enough

If a Pod's labels are altered so it no longer matches a Service selector, EndpointSlices update upon reconciliation, yet clients may still hold old connections or connect directly to the Pod IP. Multiple Services pointing to one Pod must also be inventoried. Furthermore, altering labels can break NetworkPolicy selectors, weakening containment. Assess **selector side effects** before patching Pods/Deployments.

### 14.4. Readiness Probe Is Not a Network Firewall

Setting a Pod NotReady usually stops a Service from routing new traffic to it, but does not mean all connections to the Pod IP are blocked. Never rely on readiness as the sole protection against spread.

## 15. Egress: Controlled Blocking of C2 and Data Exfiltration

### 15.1. From Evidence to Policy

If abnormal flows go to specific destination IPs/ports, consider blocking at the egress gateway/firewall or via a CNI policy with clear deny semantics. Blocking one IP does not stop the attacker from rotating domains/IPs/protocols; for high SEV, evaluate default-deny egress per trust domain and eliminate alternate paths.

### 15.2. Before/After Telemetry

~~~text
BEFORE:
  source Pod UID / IP / process / namespace
  destination IP/port, protocol, bytes sent
  firstSeen/lastSeen, DNS resolution and gateway path
  policy verdict and log source

AFTER:
  new connection to prohibited destination: DENIED?
  existing session observed bytes: 0/inactive or still active?
  DNS alternative / IPv6 / proxy path tested?
  allowed incident telemetry still delivered?
  non-incident workloads unaffected?
~~~

The definition of "blocked" must cite **packets/connections** and timestamps, not just "kubectl apply succeeded."

### 15.3. Do Not Blindly Open System Flows

Allowing traffic to DNS, object storage, SIEM, or Kubernetes API during an incident requires justification. If forensic collectors operate at the node or via a separate control plane, the compromised Pod may not need direct egress to the collector. Cutting flows must balance evidence capture against exfiltration via those exact exception channels.

## 16. East–West: Stopping Lateral Movement Inside the Cluster

### 16.1. Restrict by Trust Domain

East-west traffic can travel from an affected Pod to databases, Redis, message queues, service mesh control planes, secret services, operators, or other tenant Pods. These paths can be dangerous **even with zero Internet access**. Segment namespaces, Pod selectors, service identities, and network zones by trust domain.

### 16.2. Limitations of Namespaces

A namespace is a logical resource/RBAC boundary, **not an automatic firewall**. Pods in namespace A can communicate with namespace B if network topology/policies allow it. Multi-tenant security requires both application/data authorization and network restrictions.

### 16.3. Do Not Block One Direction and Conclude Both Are Blocked

Traffic A→B flows if both A's egress and B's ingress allow it. To stop A from initiating new connections to B, you can block on A's egress or B's ingress **using an effective mechanism**, yet node/host exceptions, sidecar bypasses, or other allow policies must still be tested. Never claim "lateral movement eliminated" from a single new policy object.

### 16.4. Shared Data on the Same PVC or ServiceAccount

Even when A and B cannot speak over the network, they may share PVCs, object stores, credentials, or backend API tokens. Network isolation does not fix authorization. For tenant-to-tenant incidents, inspect storage/data/identity sharing separately.

## 17. Container Runtime and Docker: Frequently Misunderstood Operations

### 17.1. Comparison Table

| Operation | Effect | Does **not** prove |
|---|---|---|
| `docker network disconnect` | Detaches container from one specified Docker network if successful | Container has no other networks/interfaces or host paths |
| `docker pause` | Freezes processes via runtime/cgroup mechanism | Network policy blocked traffic, sockets closed, no forensic risk left |
| `docker stop` | Requests process stop, may force terminate after timeout | Image/persistence eradicated |
| `docker kill` | Sends signal/terminates process; destroys volatile state | Evidence was preserved |
| `docker rm` | Deletes container metadata/writable layer per config | External volumes, images, or secrets deleted |
| `docker network inspect` | Reads membership/config | All traffic or cloud firewall is safe |
| `docker inspect` | Reads metadata/Config/NetworkSettings | Secret env is hidden if printed raw |

### 17.2. **Read-Only** Docker Commands for Investigation in Authorized Environments

~~~bash
# Execute only on an authorized Docker host/lab.
docker ps --no-trunc
docker network ls
docker network inspect ISOLATED_LAB_NETWORK

# Inspect selected fields, avoiding printing full Environment containing secrets:
docker inspect --format '{{.Id}} {{.Name}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER
~~~

`docker network inspect` can return IPs, internal names, mappings, and topology. Do not post raw output to public tickets. Access to the Docker daemon is highly sensitive, often equivalent to elevated host privileges; never mount `docker.sock` into a container for IR learners.

### 17.3. Disconnecting One Network Does Not Block Other Networks

Conceptual example:

~~~text
container-a:
  net-a: disconnected by authorized operator
  net-b: still attached
  loopback: still present
  volumes: still present
  host identity/credentials: may still exist
~~~

With Docker Compose, the orchestrator may recreate containers/networks per desired state. Understand controllers/restart policies, identities, and remaining active networks. In Kubernetes, **never use `docker network disconnect` on Pod containers** as a standard playbook; kubelet/CRI and CNI are a separate control plane.

### 17.4. State-Changing Commands Used Only After Approval

~~~bash
# DANGEROUS/STATE-CHANGING REFERENCE, DO NOT RUN in the lab exercise.
# docker network disconnect LAB_NET LAB_CONTAINER
# docker pause LAB_CONTAINER
# docker stop LAB_CONTAINER
~~~

This text names operations solely to teach impact assessment. Real incident playbooks require approvals, exact target IDs, evidence policies, and verification plans; never write a shell script to "isolate all Docker containers."

## 18. Kubernetes Controllers: Isolated Pods Can Be Recreated

### 18.1. Controller Lifecycle

Deployment→ReplicaSet→Pods; StatefulSet, DaemonSet, and Job/CronJob each have distinct reconciliation behavior. Deleting an offending Pod while the Deployment still specifies desired replicas causes the ReplicaSet to spin up a replacement Pod. If the compromise lies in the controller's image/spec/secret, the new Pod inherits the exact same flaw.

### 18.2. Options

| Measure | Effect | Risk |
|---|---|---|
| Network-level Pod quarantine by selector | Preserves process/evidence, blocks flows per enforcement | Other allow rules, mutable labels, existing sessions |
| Pause source rollout/admission | Prevents dangerous image from further deployment | Existing workloads keep running |
| `kubectl rollout pause deployment` | Pauses Deployment rollout progression per controller semantics | Does not stop Pods/traffic or reconcile all changes |
| Scale replicas to 0 | Controller terminates Pods | Destroys runtime evidence; causes downtime, may be inappropriate |
| Delete Pod | Pod object/volatile state can be lost | Controller immediately recreates, data loss |
| Suspend CronJob | Stops scheduling new Jobs per semantics | Existing Jobs/running Pods do not automatically stop |
| Isolate node pool/quarantine | Protects other workloads when host is suspected | Requires node/network/identity controls, SLO impact |

State-changing controller commands must not be run unconditionally as lab exercises. For example, `rollout pause` is not "network quarantine"; scaling down can wipe evidence.

### 18.3. Preventing Pod Reappearance

To stop an infected image digest from recurring, use registry quarantine/admission denylists, revoke image approvals, inspect controllers referencing that digest, and deploy a known-good artifact. Merely deleting a Pod using the digest allows desired state to recreate it from the same source.

## 19. Cordon, Drain, and Node Isolation: Three Different Actions

### 19.1. Cordon

`kubectl cordon NODE` marks the node unschedulable for **new Pods placed by the standard scheduler**, but does not stop running processes/traffic or isolate the node from the network/control plane. It is insufficient on its own if host root compromise is suspected.

### 19.2. Drain

`kubectl drain NODE` requests Pod eviction/deletion per flags, PodDisruptionBudgets, and controller ownership; this can cause workloads to **restart on other nodes** or destroy forensic evidence on the node. If the attacker compromised the image/controller, draining may simply relocate the problem. DaemonSets/static Pods and other Pod types follow separate rules; do not treat drain as "cleaning."

### 19.3. Genuine Node Quarantine

When host/CRI/kubelet compromise is suspected, incident response must consider network-fabric firewalls/segmentation, cloud security groups, node access revocation, egress blocking, and platform-level threat containment. Maintain approved forensic and recovery channels rather than severing control-plane connectivity blindly and losing management control.

### 19.4. Scope of Node Compromise

A node can host multiple other Pods, kubelet credentials, volumes, and node-level workloads. Assess **all principals/tokens/data** the node could reach, not merely the Pod that fired the alert. Scheduling new Pods onto a suspect node increases risk.

### 19.5. Do Not Use `cordon`/`drain` as a Lab

These commands can impact traffic, replicas, availability, and data. This lesson uses scenarios/tabletops rather than running them on real nodes. Node isolation decisions belong to authorized Platform/SRE/IR teams.

## 20. Secret and Identity Containment

### 20.1. Why Network Containment Alone Is Insufficient

Once a ServiceAccount token or cloud credential has been copied externally, the attacker can use it from another endpoint. Blocking the original Pod's egress **does not revoke** the token, prior connections, or backend access. Identity response must coordinate: narrowing RBAC, rotating/revoking credentials, invalidating sessions, protecting KMS, and auditing downstream requests.

### 20.2. Revocation Does Not Mean Deleting the Secret File

Deleting a `Secret` object or volume mount does not necessarily invalidate copied credentials. Depending on credential type: Kubernetes projected ServiceAccount tokens follow expiry/audience/bound-object semantics; JWTs and legacy long-lived tokens differ; cloud IAM/session tokens follow provider mechanics. Perform **revocation at the actual issuer/service**, not just Pod deletion.

### 20.3. Evidence Must Not Contain Plaintext Secrets

Never print `kubectl get secret -o yaml`, full `docker inspect` env, service-account JWTs, or raw cloud access keys in incident tickets. Record resource name, irreversible token fingerprint, issuer/audience/expiry where permitted, and access event IDs; rotate credentials and secure the forensic package.

### 20.4. Registry and Build Credentials

A Pod compromise can expose image pull credentials, CI tokens, or registry credentials if permissions are overly broad. Check scope and usage logs; block unintended image uploads/pushes and rebuild compromised artifacts through a trusted release pipeline.

## 21. Kubernetes RBAC, Admission, and Quarantine Policy Modification Rights

### 21.1. Who Can Modify NetworkPolicies?

`create/update/patch/delete networkpolicies` permissions are governed by Kubernetes RBAC; Pod/Deployment labeling may be held by a different principal. If an attacker or compromised deployment account holds permissions to:

- Delete or modify NetworkPolicies;
- Patch Pod/controller labels to evade selectors;
- Create a new **allow-all** NetworkPolicy selecting the same Pod;
- Alter namespace labels/Service selectors/Deployments;

then policy-based containment is easily bypassed. Protect policy/label modification rights via separated roles and admission governance. Certain controller permissions can indirectly spawn Pods with arbitrary labels, so owning objects must also be assessed.

### 21.2. Typical Roles

| Role | Needed permissions | Should not be granted by default |
|---|---|---|
| SOC analyst | View authorized flow/audit/Pod metadata | Patch all namespaces |
| Incident commander | Approve severity/scope and break-glass | Unchecked registry admin/cluster-admin |
| Platform IR automation | Apply approved emergency policies with audit | Arbitrarily edit kube-system/control-plane |
| Application owner | Fix known-good Deployment and readiness | Remove quarantine labels, weaken policies |
| Network/SRE | CNI/firewall/gateway enforcement and verification | Turn off network logging to silence alerts |
| Forensic investigator | Access snapshots via special workflow | Blanket exec rights across all tenants |

### 21.3. Limitations of Standard RBAC

Kubernetes RBAC typically grants permissions by resource/verb (and sometimes resourceNames), **not by specific label key values during a patch**. To prevent developers from stripping `security.example.invalid/quarantine=true`, admission policies/managed controllers combined with proper authorization may be needed rather than claiming "Role can only patch safe labels."

### 21.4. API Audit and Investigating Policy Changes

Record who changed NetworkPolicies/labels, when, which object/UID, before/after state, and request audit ID per API audit configuration. An actor authorized to alter policies might attempt to delete other logs; store audits in a collector/retention sink separated from workload admins.

## 22. Availability and Data Safety During Isolation

### 22.1. Trade-Off Scale

| Measure | Attack reduction capability | Availability/evidence cost |
|---|---|---|
| Block single C2 destination at gateway | Reduces traffic to known destination | Attacker can switch destinations; may affect services sharing IP |
| Quarantine entire Pod ingress+egress | Reduces many attack paths if truly enforced | Breaks health checks, DNS/DB; runtime evidence still needs handling |
| Remove Pod from Service | Avoids new user-facing requests via routing | Does not block direct Pod IP/egress |
| Revoke ServiceAccount/secret | Reduces API/backend misuse | Can impact other Pods sharing the identity |
| Scale down to 0 | Stops processes via controller | Loses volatile evidence; halts service |
| Node network isolation | Reduces host-level spread | Affects multiple workloads, cluster/node heartbeats, forensics |
| Rebuild known-good image | Eliminates malicious code once root cause fixed | Deploy/rollback risk, requires provenance verification |

### 22.2. Stateful Workloads

Database StatefulSets, Kafka brokers, or clustered quorum services can suffer severe damage if gossip/replication is blocked or replicas are reduced carelessly. Before applying broad namespace denies, inventory failure domains, PV/PVCs, quorum, leadership, backups, and recovery traffic. A policy that breaks quorum can escalate a security incident into a data availability incident.

### 22.3. Health Probes and Quarantine

Kubelet probes may traverse host/node paths or specific networking implementations; CNI NetworkPolicies may have exceptions. Blocking Pod-to-Pod traffic does not guarantee kubelet readiness/liveness probes are blocked. Conversely, if an app needs a backend for liveness, isolation can induce restart loops and destroy evidence. Account for probe design/containment against runtime semantics.

### 22.4. SLOs to Measure

Track Ready replicas, request success rate, p95 latency, queue backlog, database connection pool, error budget, dropped flows, and attacker egress attempts. The goal is to contain the compromise **and** know the exact collateral cost; downtime is not automatically wrong when halting major leakage, provided decision authority is clear.

## 23. Real Observation: CNI, eBPF, Firewall, and Application

### 23.1. Two Sources Are Not Enough in Isolation

`kubectl get networkpolicy` confirms API objects, not packet enforcement. A flow log showing denied traffic may reflect only one destination, not proof that no other paths remain. Combine:

- Kubernetes audit of policy/Pod/controller changes;
- NetworkPolicy/CNI policy verdicts and flow logs;
- Egress gateway/firewall/edge WAF logs;
- DNS/internal resolver/proxy logs;
- Service mesh mTLS identities and authorization logs;
- Authorized runtime process/network observations;
- Application/server-side logs and backend security audits.

### 23.2. eBPF Does Not Automatically See Everything

eBPF-based telemetry can observe network/syscall events, yet visibility, event drops, kernel capabilities, encrypted traffic, and CNI integration vary by solution/version. Never assume absent events = blocked traffic; inspect data-plane counters, sampling/drop rates, and logs at additional choke points.

### 23.3. Time Synchronization

A Pod log in UTC, firewall log in local time, and Kubernetes audit with skew easily scramble event ordering. Normalize timestamps, clock sources, timezone/monotonic identifiers, Pod UIDs, and request IDs. Never alter collected evidence timestamps without preserving originals.

### 23.4. Do Not Use Aggregate Metrics Instead of Flow Lists

A 90% drop in total egress volume does not prove C2 stopped; the remaining 10% suffices for exfiltration. Define **blocked destination classes** and **attempted flows** per incident hypothesis, measuring drop rates per scope; note log sampling.

## 24. Verifying Containment: Positive, Negative, and Rollback Tests

### 24.1. Negative Tests

Examples to verify:

- Can the suspect Pod open **new** connections to forbidden C2/destinations?
- Are pre-quarantine connections still transferring bytes?
- Have IPv6/UDP/TCP, alternate DNS, proxies, and node paths been checked?
- Can lateral traffic still move across namespaces/tenant Pods?
- Are compromised accounts still calling the Kubernetes API/backends from **outside** the Pod?

Never actively generate traffic to real C2 domains; in labs use authorized test servers/IPs or infer from flow logs. Testing live C2 paths creates risk and exceeds IR scope.

### 24.2. Positive Tests

Verify:

- Unaffected workloads still reach critical dependencies;
- Forensic telemetry retains an approved collection path;
- Registry/cluster API/critical services remain operational;
- Ability to roll out known-good/restore after containment;
- No Services/EndpointSlices were altered unintentionally.

### 24.3. PASS Evidence

~~~text
Control intended:
Enforcement plane (CNI/gateway/firewall/identity):
Policy object or rule ID + version:
Selected workload UID(s) / namespace / node:
Observed forbidden flows and new-connection verdict:
Existing established flow treatment:
IPv4 + IPv6 and alternate interface checks:
Positive health/service checks:
Telemetry/data retention and sampling gaps:
Result: VERIFIED / PARTIAL / NOT_VERIFIED:
Approver/time/rollback condition:
~~~

### 24.4. Do Not Conclude from Dry-Run Alone

`--dry-run=server` validates a request through API admission/validation (where supported); **it does not program dataplane rules into the CNI and blocks no traffic**. Use dry-run to catch manifest errors, followed by an **approved integration test in a lab namespace** to confirm packet behavior.

## 25. Runbook: Pod Exhibiting Suspicious Outbound Traffic

### 25.1. Trigger

SOC receives a runtime alert from a Pod and flow logs show abnormal outbound traffic. At-risk assets may include data, ServiceAccount credentials, and backend/internal networks.

### 25.2. Ordered Actions

1. Record incident ID, confidence/severity, owner, Pod UID/node/namespace, and associated flows.
2. Cross-check Deployment/Job owner, image digest, processes/logs, and alert timestamp.
3. Preserve minimal volatile evidence within an acceptable window; do not leave exfil flows open indefinitely.
4. Decide blocking at egress gateway/CNI-specific deny or prepare domain quarantine per valid policy.
5. Read all NetworkPolicies and CNI tier policies currently selecting the Pod; do not merely add an additive "deny all."
6. Restrict or block alternate network paths when required by the threat model (east-west, DNS, proxy, IPv6).
7. Check ServiceAccount/token/backend credential scopes and rotate/revoke where exposure indicators exist.
8. Verify **new** and **established** outbound flows stop at the choke point via logs/authorized lab tests.
9. Keep controller/image digest under appropriate quarantine/admission; do not delete the Pod immediately if forensics are needed.
10. After analysis, redeploy a known-good artifact with network/identity policies, monitor SLOs, and conduct a postmortem.

### 25.3. **Read-Only** Kubernetes Inspection Guide

~~~bash
# Read-only, only after verifying authorized cluster context.
kubectl config current-context
kubectl -n ir-lab get pod SUSPECT_POD -o wide
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.spec.serviceAccountName}{"\n"}'
kubectl -n ir-lab get networkpolicies
kubectl -n ir-lab get services,endpointslices
kubectl -n ir-lab get events --sort-by=.lastTimestamp
~~~

Do not use example namespace and Pod names against production. `endpointslices` may lack list permission; record missing evidence rather than requesting cluster-admin.

## 26. Runbook: Lateral Movement Across Multiple Pods/Namespaces

### 26.1. Indicators

Unknown processes calling multiple services, network scans, or cross-tenant data access from one or more Pods; workloads may share a ServiceAccount or Secret read permissions.

### 26.2. Decisions

- Map source→destination graph by Pod UID/identity and flows, not IP alone.
- Identify namespace/owner controllers and multi-tenant dependencies.
- Block paths via CNI/network gateway/identity using effective policies, checking both directions and existing sessions.
- Preserve evidence from affected Pods/nodes; avoid mass drains that destroy the scene.
- Rotate shared credentials and audit data/ServiceAccount access logs.
- Assess whether images/sidecars/shared PVCs could cause repeated compromise.
- Escalate to tenant/node-level containment when evidence exceeds a single Pod.

### 26.3. Escalation

If tokens are found used from another namespace or node compromise appears, escalate scope immediately. A quarantine policy targeting one Pod does not block processes/tokens in another Pod. Continuously update the affected workload set as Pods recreate and traces emerge.

## 27. Runbook: Suspected Node/Host Container Escape

### 27.1. Conditions

Signals from host runtime/CRI, kernel audit, unauthorized host filesystem access, privileged container/device exposure, kubelet credential misuse, or anomalies across multiple Pods on the same node.

### 27.2. Coordination Flow

1. Incident commander frames this as a **node trust breach hypothesis**, not equating a single runtime alert with confirmed escape.
2. Preserve host/CRI/system process logs and related Pod UIDs per forensic policy.
3. Restrict the node from network/control-plane as designed by Platform, retaining a separate IR management path.
4. Prevent new scheduling per plan, remembering `cordon` is not network isolation.
5. Evaluate revoking node kubelet/registry/cloud credentials and accessed tokens.
6. Avoid `drain`/reboot/force delete before weighing volatile evidence and risk of lateral spread to other nodes.
7. Analyze images/privileged Pods, hostPath, kernel/CRI CVEs, and eBPF/LSM/host syscalls.
8. If host compromise is confirmed, do not reintroduce the node before trusted rebuild/rejoin and credential rotation per policy.
9. Restore workloads via known-good images, clean node pools, and smoke tests.

### 27.3. Do Not "Cut Off Network" by Blindly Severing the Control Plane

The node needs a dedicated path for IR evidence collection, managing evacuation/replacement, and protecting data. Blocking all kubelet/API/CSI routes can break cluster control, quorum, or evidence retrieval. Quarantine must coordinate with network teams and platform owners.

## 28. Runbook: Isolating Service While Maintaining Continuity

### 28.1. Multi-Replica Applications

When only one replica shows evidence of compromise, routing to the suspect replica can be severed and traffic shifted to clean replicas **if** real evidence shows other replicas are uninfected and the image/source is not compromised globally. If the shared image digest is trojanized, the whole Deployment may be affected even if only one Pod alerted.

### 28.2. Service/Ingress Blocking Points

Blocking via API gateway/LB or Pod selector policies can be less disruptive than scaling down the entire Deployment. However, Services may have multiple selectors/ports and clients may call Pod IPs directly, so check for bypass paths. Restore traffic in tiers once backends have known-good images, identities, and dependencies.

### 28.3. Recovery Criteria

~~~text
Clean image digest and provenance:
Affected ingress routes and direct Pod endpoints:
Quarantine control remains effective for compromised workload:
Authorized clean workload ready replicas:
No unapproved egress/lateral flows on clean instance:
Credential rotation/revocation complete:
Customer-facing SLO restored:
Evidence retention and incident audit complete:
Who approves unquarantine:
~~~

### 28.4. Rolling Back NetworkPolicy Can Reopen Risk

When incident teams remove NetworkPolicies/labels, prior allow policies can allow C2 flows again. Rollback conditions must tie to **root cause fixed**, not just app Ready. Long-term egress restrictions may be warranted as defense-in-depth.

## 29. Handoff: Who Decides to Lift Isolation and When?

### 29.1. Exit Criteria

Restore traffic only when:

1. Root cause is established or explicit risk acceptance is approved.
2. Images/source and runtime configs are patched, with verified provenance and digests.
3. Leaked or potentially exposed tokens/secrets/accounts are revoked/rotated at their issuers.
4. Prohibited network flows cease, and ingress/egress allowlists are tested on the right plugin.
5. Pod/Service/controller/network policies match intended steady state with no unauthorized drift.
6. Operational tests and SLOs/availability meet thresholds across rollout waves.
7. Forensic logs and incident evidence are preserved; open findings have owners/deadlines.

### 29.2. Do Not Restore Merely Because Alerts Stopped

Absence of alerts can occur because the attacker paused traffic, the sensor died, logs dropped, or Pods were deleted. Require positive evidence of image, identity, policy/flow paths, and service health. Never configure automation to auto-unquarantine after 30 minutes of silence.

### 29.3. Controlled Control Rollback

If containment causes a severe outage, the incident commander may adjust scope/policies to preserve essential operations. Every rollback needs a reason, blast radius, approver, duration, and compensating controls; avoid dropping all network controls when one service needs a single endpoint.

## 30. Lab Rules: Only Simulate or Read Authorized Metadata

### 30.1. Scope

Labs A–H use the **Python standard library and in-memory synthetic data**, requiring no cluster, Docker daemon, or Internet access. Lab I reads Kubernetes metadata **read-only** in an authorized test namespace. Lab J inspects Docker metadata **read-only** on an owned Docker lab host. Lab K uses conditional server-side dry-run; Lab L is a tabletop.

Every result requires `PASS`, `FAIL`, or `NOT_EXECUTED` with scope and limitations. Simulated fixtures do not prove CNI or firewall enforcement in production.

### 30.2. Prohibited Actions in This Lesson

- Do not apply quarantine NetworkPolicies to production namespaces or `kube-system`.
- Do not run `kubectl delete pods --all`, `kubectl drain`, `cordon`, or `scale deployment --replicas=0` for practice.
- Do not enable `--privileged`, run `nsenter`, or mount Docker/CRI sockets to gain host privileges.
- Do not disconnect Docker networks of other people's containers or run `docker stop/kill/pause` on production.
- Do not test exfil/C2 against real domains, scan unauthorized IPs, or generate traffic floods.
- Do not print Kubernetes Secrets, raw ServiceAccount JWTs, private keys, or customer data into logs/reports.
- Do not alter NetworkPolicy/CNI configs to manufacture an attack path just to "test."
- Do not disable audit/CNI telemetry or admission to isolate quickly.

### 30.3. Classification of Checks

| Lab type | Can verify | Cannot verify |
|---|---|---|
| Python fixture | Simulation logic matches assertions | Actual CNI packet enforcement |
| NetworkPolicy YAML review | Fields/selectors match template | Policy actually blocked flows |
| `kubectl get` | Live metadata within permission scope | Existing connections terminated |
| `docker inspect` read-only | Network memberships/process status metadata | All interfaces/flows/attacker stopped |
| `--dry-run=server` | Admission/validation accepts API object | Dataplane rules installed and working |
| Approved network flow integration test | Test connections allowed/denied at that moment | No untested bypass paths remain |

## 31. Lab A — Building a Severity, Confidence, and Action Matrix

### 31.1. Objective

Distinguish impact severity from signal confidence, choosing the minimum scope of containment sufficient to reduce harm. This model **does not replace** incident commander judgment.

### 31.2. Python Fixture

~~~python
# Python 3 standard library; training model only.
incidents = [
    {"id": "A", "signal": "unconfirmed-scan",
     "impact": "low", "confidence": "low", "active": False},
    {"id": "B", "signal": "suspicious-egress",
     "impact": "medium", "confidence": "high", "active": True},
    {"id": "C", "signal": "tenant-cross-access",
     "impact": "high", "confidence": "high", "active": True},
    {"id": "D", "signal": "host-root-compromise",
     "impact": "critical", "confidence": "high", "active": True},
]

def recommend(case):
    if case["impact"] == "critical" and case["active"]:
        return "EMERGENCY_NODE_IDENTITY_NETWORK_CONTAINMENT"
    if case["impact"] == "high" and case["active"]:
        return "INCIDENT_COMMANDER_TENANT_NETWORK_CONTAINMENT"
    if case["confidence"] == "high" and case["active"]:
        return "TARGETED_POD_EGRESS_CONTAINMENT"
    return "COLLECT_MORE_EVIDENCE_AND_MONITOR"

expected = {
    "A": "COLLECT_MORE_EVIDENCE_AND_MONITOR",
    "B": "TARGETED_POD_EGRESS_CONTAINMENT",
    "C": "INCIDENT_COMMANDER_TENANT_NETWORK_CONTAINMENT",
    "D": "EMERGENCY_NODE_IDENTITY_NETWORK_CONTAINMENT",
}
observed = {case["id"]: recommend(case) for case in incidents}
assert observed == expected
print("LAB_A_PASS_SEVERITY_MODEL", observed)
~~~

### 31.3. Points to Include in the Report

- High impact does not automatically authorize bypassing RBAC or deleting evidence.
- Low confidence does not always mean waiting if urgent exfil risk exists.
- Python outputs are **academic assumptions**, lacking organizational SLA/severity policies.
- Real decisions require affected services/tenants, legal/compliance, data exposure, and approvers.

### 31.4. Questions

Why is "Pod sends 10,000 DNS requests" not necessarily SEV-1? Why might "a token used from outside the Pod" require identity containment even after Pod C2 traffic stops?

## 32. Lab B — Simulating Additive NetworkPolicy Semantics

### 32.1. Objective

Verify that a policy declaring no allow rules **does not override** another policy's allow rule. This is a set model for learning semantics, not a real NetworkPolicy parser.

### 32.2. Python Fixture

~~~python
# Assume all policies below select Pod "suspect".
egress_rules = [
    {"name": "existing-allow-https", "allowed": {"dest-corp:443"}},
    {"name": "incident-quarantine-no-allow", "allowed": set()},
]

def union_allowed(policies):
    allowed = set()
    for policy in policies:
        allowed.update(policy["allowed"])
    return allowed

observed = union_allowed(egress_rules)
assert observed == {"dest-corp:443"}
assert "dest-corp:443" in observed

# A deny-only policy does not shrink the union result.
egress_rules.append({"name": "another-empty-rule", "allowed": set()})
assert union_allowed(egress_rules) == {"dest-corp:443"}

# Only after removing/narrowing ALLOW across all policies:
restricted_rules = [{"name": "quarantine", "allowed": set()}]
assert union_allowed(restricted_rules) == set()
print("LAB_B_PASS_ADDITIVE_ALLOW_SEMANTICS")
~~~

### 32.3. Limitations

The model omits `policyTypes`, namespace/pod selectors, protocols, CIDRs, NAT, named ports, existing sessions, or CNI-specific deny tiers. In real Kubernetes, policy union applies only to policies matching the Pod/direction, and the CNI must support it. The lab has no network interfaces.

### 32.4. Question

When a Pod is selected by policy A allowing database egress and policy B with `egress: []`, is database traffic guaranteed denied? **No**, if A still allows it and the dataplane enforces standard semantics.

## 33. Lab C — Checking Pod Selectors and Identifying Label-Change Bypasses

### 33.1. Objective

Recognize that NetworkPolicy `podSelector` binds to **Pod labels within the policy's namespace**, and changing labels can exclude a Pod from quarantine. Creates no real resources.

### 33.2. Python Fixture

~~~python
pods = [
    {"name": "api-1", "namespace": "ir-lab",
     "labels": {"security.example.invalid/quarantine": "true", "app": "api"}},
    {"name": "api-2", "namespace": "ir-lab",
     "labels": {"app": "api"}},
    {"name": "api-3", "namespace": "unrelated",
     "labels": {"security.example.invalid/quarantine": "true"}},
]
policy = {
    "namespace": "ir-lab",
    "selector": {"security.example.invalid/quarantine": "true"},
}

def selected(p, rule):
    if p["namespace"] != rule["namespace"]:
        return False
    return all(p["labels"].get(k) == v
               for k, v in rule["selector"].items())

assert [p["name"] for p in pods if selected(p, policy)] == ["api-1"]

# Simulate attacker/owner changing label if granted Pod patch rights:
changed = {**pods[0], "labels": {"app": "api"}}
assert selected(changed, policy) is False

# Same label in another namespace is not selected by the policy.
assert selected(pods[2], policy) is False
print("LAB_C_PASS_LABEL_SELECTOR_SCOPE")
~~~

### 33.3. Limitations

Kubernetes selectors support `matchExpressions`, namespaces have other rules, and admission/controllers may inject labels; the script only models simple `matchLabels`. The lab illustrates governance: if app owners hold rights to patch labels, label-based quarantine policies need extra protection.

## 34. Lab D — Graphing Traffic Flows and Finding Remaining Open Lateral Paths

### 34.1. Objective

An attacker can pivot from an affected Pod to a database through another proxy/sidecar even when the direct path is blocked. The lab simulates network reachability via a directed graph, creating no real connections or scans.

### 34.2. Python Fixture

~~~python
from collections import deque

# Hypothetical flows in lab only; does not represent real CNI.
allowed_flows = {
    "suspect": {"proxy-a", "db-internal"},
    "proxy-a": {"db-internal", "metrics"},
    "db-internal": set(),
    "metrics": set(),
    "clean-api": {"db-internal"},
}

def reachable(graph, start):
    visited = {start}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for peer in graph.get(node, set()):
            if peer not in visited:
                visited.add(peer)
                queue.append(peer)
    return visited - {start}

assert "db-internal" in reachable(allowed_flows, "suspect")

# Block direct path, yet proxy path remains:
indirect = {key: set(value) for key, value in allowed_flows.items()}
indirect["suspect"].discard("db-internal")
assert "db-internal" in reachable(indirect, "suspect")

# Isolate suspect's outbound in the model:
quarantined = {key: set(value) for key, value in allowed_flows.items()}
quarantined["suspect"] = set()
assert reachable(quarantined, "suspect") == set()
assert "db-internal" in reachable(quarantined, "clean-api")
print("LAB_D_PASS_DIRECTED_FLOW_MODEL")
~~~

### 34.3. Observations

A reachability graph does not model TCP state, reverse flows, mTLS, NAT, proxy auth, RBAC, shared tokens, or NetworkPolicy semantics. It simply forces learners to ask **what intermediary paths remain?** Never use an incomplete graph to prove "lateral movement is impossible."

### 34.4. Exercise

Suppose `suspect` loses outbound networking yet retains write access to a shared queue/job store; can the attacker impact other workloads? Yes, via data/identity paths outside the current network model; add authorization/queue controls.

## 35. Lab E — Comparing Before/After Traffic and Detecting False PASS

### 35.1. Objective

Many procedures only check "no new connections" and forget established sessions still sending data. The lab classifies synthetic **new** and **pre-existing** flows without opening real sockets.

### 35.2. Python Fixture

~~~python
before = [
    {"id": "tcp-1", "dest": "unapproved-outbound",
     "establishedBeforePolicy": True, "bytesAfterPolicy": 2048},
    {"id": "tcp-2", "dest": "internal-db",
     "establishedBeforePolicy": True, "bytesAfterPolicy": 0},
]
after = [
    {"id": "tcp-3", "dest": "unapproved-outbound",
     "newAfterPolicy": True, "verdict": "DENIED"},
    {"id": "tcp-4", "dest": "clean-telemetry",
     "newAfterPolicy": True, "verdict": "ALLOWED"},
]

def containment_findings(existing, new):
    problems = []
    for flow in existing:
        if flow["dest"] == "unapproved-outbound":
            if flow["bytesAfterPolicy"] > 0:
                problems.append("EXISTING_SESSION_STILL_TRANSFERRING")
    for flow in new:
        if flow["dest"] == "unapproved-outbound":
            if flow["verdict"] != "DENIED":
                problems.append("NEW_UNAPPROVED_FLOW_ALLOWED")
    return problems

problems = containment_findings(before, after)
assert problems == ["EXISTING_SESSION_STILL_TRANSFERRING"]

fixed = [dict(flow, bytesAfterPolicy=0) if flow["id"] == "tcp-1"
         else flow for flow in before]
assert containment_findings(fixed, after) == []
print("LAB_E_PASS_CONNECTION_STATE_AWARENESS")
~~~

### 35.3. Limitations

`bytesAfterPolicy=0` does not by itself prove a connection was reset; it could simply be idle. Flow logs have sampling/retention gaps, and packet drops can occur at other layers. Production requires verifying CNI/conntrack/network paths and approved policy-driven tests.

### 35.4. Question

Why is seeing new TCP SYNs denied insufficient? Established TCP sessions, UDP flows, IPv6 paths, or HTTP/2 tunnels may still be transmitting. Incident verification must inspect time windows and all relevant paths.

## 36. Lab F — Simulating ReplicaSet Recreation of a Deleted Pod

### 36.1. Objective

Read the "desired state" logic used by Kubernetes controllers and understand why a single Pod deletion does not prevent a backdoor from reappearing. This lab does not connect to Kubernetes.

### 36.2. Python Fixture

~~~python
deployment = {
    "name": "payments-api",
    "desiredReplicas": 3,
    "imageDigest": "sha256:UNVERIFIED_TRAINING_DIGEST",
    "runningPodCount": 3,
}

def reconcile_simulated(state):
    missing = max(0, state["desiredReplicas"] - state["runningPodCount"])
    return {
        "wouldCreatePods": missing,
        "imageDigest": state["imageDigest"],
    }

assert reconcile_simulated(deployment)["wouldCreatePods"] == 0
deleted_one = dict(deployment, runningPodCount=2)
replacement = reconcile_simulated(deleted_one)
assert replacement["wouldCreatePods"] == 1
assert replacement["imageDigest"] == "sha256:UNVERIFIED_TRAINING_DIGEST"

fixed_release = dict(
    deleted_one,
    imageDigest="sha256:APPROVED_KNOWN_GOOD_FIXTURE",
)
assert reconcile_simulated(fixed_release)["wouldCreatePods"] == 1
print("LAB_F_PASS_CONTROLLER_RECREATION_MODEL")
~~~

### 36.3. Limitations

Real Kubernetes involves readiness, surge/unavailable limits, other controllers, admission, quotas, scheduling, PodDisruptionBudgets, and diverse failure modes. Python only models **one Pod deleted while desired replicas remain unchanged**. It does not prove the new Pod can run or that the digest was approved.

### 36.4. Exercise

If the image digest in the Deployment template is malicious, what does deleting one Pod solve? Verify/revoke the release source, investigate the controller, preserve evidence, block traffic paths, and redeploy a known-good digest with approval.

## 37. Lab G — Multi-Network Docker Container: Disconnecting One Network Is Not Enough

### 37.1. Objective

Understand that Docker `network disconnect` only alters membership on one network and the container can still communicate over another. This lab uses a Python dict, **not accessing any Docker daemon**.

### 37.2. Python Fixture

~~~python
containers = {
    "suspect": {"networks": {"frontend", "backend"},
                "mountedSecrets": {"database-token"}},
    "clean": {"networks": {"frontend"}},
}

def simulated_disconnect(state, container, network):
    updated = {
        name: {
            "networks": set(details["networks"]),
            "mountedSecrets": set(details["mountedSecrets"]),
        }
        for name, details in state.items()
    }
    updated[container]["networks"].discard(network)
    return updated

after = simulated_disconnect(containers, "suspect", "frontend")
assert after["suspect"]["networks"] == {"backend"}
assert after["clean"]["networks"] == {"frontend"}
assert "database-token" in after["suspect"]["mountedSecrets"]
print("LAB_G_PASS_MULTI_NETWORK_FIXTURE")
~~~

### 37.3. Implications

Disconnecting one Docker network may leave loopback, other network attachments, volume/data access, or exposed credentials intact. A container recreated by Docker Compose/orchestrators may reattach to networks per desired state. The model excludes actual kernel networking/iptables/bridge modes.

### 37.4. Question

Why is `docker pause` not equivalent to network quarantine? Because it freezes processes via pause mechanics rather than establishing auditable traffic policies across all paths, nor does it revoke secrets. Depending on the network stack, established sockets behave differently; there is no promise they close automatically.

## 38. Lab H — Recording Evidence and Verifying Hashes in a Mock Chain of Custody

### 38.1. Objective

Practice generating a digest for a **synthetic** evidence blob and detecting altered bytes between two storage steps. Do not read real logs, memory dumps, or customer data.

### 38.2. Python Fixture

~~~python
from hashlib import sha256

original_evidence = (
    b"incident=TRAINING-42\n"
    b"pod_uid=fake-uid\n"
    b"outbound=example.invalid:443\n"
)
expected = sha256(original_evidence).hexdigest()

custody_record = {
    "case": "TRAINING-42",
    "source": "synthetic-flow-log",
    "collector": "training-analyst",
    "sha256": expected,
    "storage": "access-controlled-training-fixture",
}

def verify_evidence(data, record):
    return sha256(data).hexdigest() == record["sha256"]

assert verify_evidence(original_evidence, custody_record)
tampered = original_evidence.replace(b"fake-uid", b"otheruid")
assert not verify_evidence(tampered, custody_record)
print("LAB_H_PASS_HASH_INTEGRITY_FIXTURE")
~~~

### 38.3. Limitations

A matching hash only confirms bytes after collection match a trusted digest; it does not prove original logs are accurate or the collector was uncompromised. Signed custody/immutable storage/independent sources are needed; never put raw tokens or customer-data-bearing traffic payloads in learner reports.

### 38.4. Exercise

Adding timestamps from an unsynchronized clock can corrupt event ordering how? Does tampering with timestamps while recomputing a matching hash prove data is trustworthy? **No**, if an editor holds permissions to alter both the record and the digest.

## 39. Lab I — Reading Kubernetes State Without Modifying the Cluster

### 39.1. Prerequisites

Execute only with an **authorized test cluster** kubeconfig and confirmed `ir-lab` namespace. If no cluster is available, mark `NOT_EXECUTED`. Commands only read metadata, **do not require cluster-admin**, and do not open Secret object contents.

### 39.2. Context and Pod Identity

~~~bash
kubectl config current-context
kubectl version --client

# Replace SUSPECT_POD with an owned LAB Pod name; read-only:
kubectl -n ir-lab get pod SUSPECT_POD -o wide
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.uid}{" image="}{.spec.containers[0].image}{" node="}{.spec.nodeName}{"\n"}'
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
~~~

`Pod UID` and image reference from Spec are API object evidence; `imageID`/digest from the runtime has CRI-dependent formatting and does not prove image signer/cert verification. If RBAC denies reading Pods, stop and record `NOT_EXECUTED`.

### 39.3. NetworkPolicy and Service/EndpointSlice Metadata

~~~bash
kubectl -n ir-lab get networkpolicies
kubectl -n ir-lab get services
kubectl -n ir-lab get endpointslices
kubectl -n ir-lab get deployments,replicasets,jobs,cronjobs
~~~

The NetworkPolicy list is the **set of declared policies**, not proof of which Pods each selects, rule unions, or CNI dataplane state. Read each authorized policy to verify labels/peers per semantics, plus any CNI extension policies if used by the platform.

### 39.4. Audit/Events

~~~bash
kubectl -n ir-lab get events --sort-by=.lastTimestamp
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
~~~

Kubernetes `Event` objects are not equivalent to API audit events or CNI flow logs. Do not infer "no Event means no compromise." Never attach output containing internal identities/hostnames to public documents.

### 39.5. Conclusion Template

~~~text
Context/namespace: AUTHORIZED_TEST
Pod UID and owner references: OBSERVED / NOT_EXECUTED
Declared image and runtime imageID: OBSERVED / NOT_EXECUTED
NetworkPolicy list: OBSERVED / NOT_EXECUTED
CNI/explicit deny tier inventory: UNKNOWN / PLATFORM_PROVIDED
Actual flow containment: NOT_VERIFIED (read-only API inspection)
Impact to critical Services: NOT_TESTED
~~~

Read-only commands **do not verify traffic is blocked**. Dataplane verification requires an approved sandbox integration test and telemetry.

## 40. Lab J — Read-Only Docker Metadata and Container Isolation Scope

### 40.1. Prerequisites

Run only on an **authorized Docker host/lab**. Docker daemon access can equal host root, so never ask unauthorized parties to add you to the docker group. If unavailable, record `NOT_EXECUTED`.

### 40.2. Controlled Inspection

~~~bash
# DO NOT modify containers/networks; use only an approved Docker LAB daemon.
docker version --format '{{.Client.Version}}'
docker ps --format '{{.ID}} {{.Names}} {{.Status}}'
docker network ls --format '{{.ID}} {{.Name}} {{.Driver}}'

# Replace LAB_CONTAINER with a permitted container reference.
docker inspect --format '{{.Id}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER

# Replace LAB_NET with a permitted network name.
docker network inspect LAB_NET --format '{{.Name}} {{.Driver}}'
~~~

Output can expose IP addresses, hostnames, resource IDs, and sensitive topology. Extract only needed fields; never print full `Config.Env`, container mounts holding secret paths, or tokens.

### 40.3. Analysis

- How many network attachments does the container have? If 2, what remains after disconnecting 1?
- How do Docker bridge/overlay/host network modes create different paths?
- Does any restart policy/orchestrator automatically recreate containers/networks?
- Does the app hold valid credentials to backends over another network?
- Are host/cloud firewall traffic paths and remote clients mapped?

Do not use Docker metadata to conclude Kubernetes CNI policies are enforced. When Pods run via containerd/CRI-O, the Docker daemon may not manage those sandboxes at all.

### 40.4. When State Change Is Needed

Docker `network disconnect`/`pause`/`stop` are state-changing actions; do not run them in this lab. The Incident Commander/host owner must decide target container ID, impact on evidence and network memberships, SLOs, and restore capability.

## 41. Lab K — Server-Side Dry-Run NetworkPolicy in a Test Namespace

### 41.1. Objective and Limitations

Read and test API server validation of a NetworkPolicy **without creating the object**. Run only on an approved test cluster/`ir-lab` namespace under an appropriately privileged principal; never run on production or clusters with unreviewed admission webhook side effects.

### 41.2. Dry-Run Policy

~~~bash
# Only on an authorized Kubernetes test cluster:
kubectl config current-context

kubectl -n ir-lab create --dry-run=server -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ir-lab-quarantine-dryrun
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
YAML
~~~

If the API response reports dry-run success, it **only proves** the request passed server admission/validation in that environment. No object is persisted (when dry-run is properly supported), the CNI programs no policy, and **no Pod is actually isolated**.

### 41.3. Distinguishing Three Check Types

| Type | Can conclude | Cannot conclude |
|---|---|---|
| Local YAML review | Schema/selector design is reasonable | API server accepted it |
| `kubectl --dry-run=server` | Request passed server validation/admission | Rules exist in the dataplane |
| Integration test with CNI/network telemetry | A set of flows was allowed/denied during test | No remaining bypass paths/attacker credentials |

### 41.4. Validating/Mutating Webhooks

Server-side dry-run can invoke admission webhooks per configuration; webhooks need dry-run-compatible `sideEffects`. Never assume a production cluster with unreviewed webhooks is completely side-effect-free under dry-run. `kubectl --dry-run=client` only builds/checks content locally and does not substitute for server admission.

### 41.5. Post-Check

The lab creates no new object, so `kubectl delete networkpolicy` is unnecessary. If the API returns `Forbidden` due to RBAC, record `NOT_EXECUTED` or `FAIL` accurately per scope; do not request cluster-admin or disable admission to run the lab.

## 42. Lab L — Tabletop: Ongoing Exfil, One "Deny All" Failed to Block

### 42.1. Synthetic Scenario

~~~text
INCIDENT-IR-TRAINING-042
08:00 SOC receives abnormal egress alert from payments-api Pod UID U-1.
08:03 Flow logs show TCP/443 to an unapproved destination.
08:05 SRE labels Pod quarantine=true and creates NetworkPolicy ingress:[],egress:[].
08:07 kubectl apply returns success; team reports containment complete.
08:09 Flow log still records bytes sent to destination.
08:10 Investigation finds existing NetworkPolicy allow-all-egress selecting app=payments.
08:12 A TCP connection established before policy also was not severed.
08:13 Application owner proposes kubectl delete pod to crush the incident.
08:15 SOC sees that image digest is used by Deployment/ReplicaSet across 4 Pods.
08:17 Incident commander must decide next steps.
~~~

This is a synthetic scenario; **do not** create a compromised Pod or open connections to real destinations.

### 42.2. Roles

| Role | Responsibilities |
|---|---|
| Incident commander | Define severity, scope, authority, and risk trade-offs |
| SOC/forensics | Evidence/time correlation/flows, process indicators |
| Network/CNI owner | Effective policy selectors, CNI dataplane, gateway/deny tier |
| Kubernetes Platform | Pod UID/owner, RBAC, controllers, node/CRI state |
| Application owner | Image source/known-good digest, critical dependencies/SLO |
| Security governance | Approvals, credential revocation, policy drift, rollback conditions |

### 42.3. Correct Analysis

1. **`kubectl apply succeeded` is not containment evidence.** It only states the API accepted the object; the CNI must still enforce it.
2. Policy `egress: []` does not override `allow-all-egress` selecting the same Pod; check union semantics.
3. Existing connections may not be reset depending on CNI/conntrack; use a real enforcement point and inspect both old and new flows.
4. A deleted Pod may be recreated by the ReplicaSet with the malicious digest; volatile evidence is lost.
5. Blocking egress on one Pod does not ensure the remaining 3 Pods or leaked tokens are controlled.
6. Given immediate exfil risk, the incident commander may prioritize gateway/CNI-specific deny or node segmentation per authorization, preserving as much feasible evidence as possible.
7. Afterward, revoke credentials, quarantine image release/source, investigate the controller, redeploy known-good, and verify recovery.

### 42.4. Submission

~~~text
Incident/severity and confidence:
Affected workload UIDs/controllers/nodes:
Active exfil destination(s) / data classification:
NetworkPolicy rules and union explanation:
Existing TCP sessions handling:
Chosen enforcement layer and owner:
Kubernetes/RBAC changes authorized:
Evidence preserved and gaps:
Identity/secret revocation action:
Forbidden + allowed flow verification:
Critical service SLO impact:
Rollback/unquarantine conditions and approver:
Next containment expansion trigger:
~~~

### 42.5. Questions

What better proves success: an existing NetworkPolicy object, or flow verdicts from the CNI/gateway for new/existing connections after the change timestamp? Why is a service-level route change insufficient to block egress? Why can deleting a Pod before investigating the controller cause the incident to recur?

## 43. Checklist for Isolating Workloads and Traffic by Incident Severity

### A. Triage and Decision Ownership

- [ ] Incident ID, severity, confidence, affected services/data, and commander designated.
- [ ] Active exfil/lateral movement distinguished from false positives or benign anomalies.
- [ ] Cluster context, namespace, Pod UID/container ID, image digest, controller owner, and node identified.
- [ ] Log source timestamps, timezones, and reliable correlation keys established.
- [ ] Isolation targets classified: Pod, namespace, node, identity, or egress destination.
- [ ] Risk approvals obtained for SLO/traffic changes outside normal runbooks.
- [ ] RBAC/IAM/Network controller containment permissions scoped and audited.
- [ ] No cluster-admin/privileged daemons used for labs or ad-hoc convenience.

### B. Evidence Preservation

- [ ] Pod UID, owner, spec/image digest, network policies, and service selectors saved before changes.
- [ ] Logs captured from API audit, CNI/flows, runtime, app/backend with matching timestamps.
- [ ] Volatile evidence lost upon scale/delete/reboot/drain assessed.
- [ ] Memory/host state captured only by authorized personnel per forensic procedure.
- [ ] Collected evidence has digests, collector identity, time, storage permissions, and chain of custody.
- [ ] No raw JWTs, secrets, customer data, or credentials placed in tickets.
- [ ] If immediate blocking was required, rationale for incomplete volatile capture recorded.

### C. Kubernetes NetworkPolicy

- [ ] CNI/network plugin genuinely supports and enforces Kubernetes NetworkPolicy.
- [ ] **All** policies selecting affected Pods/directions reviewed, including CNI-specific tiers.
- [ ] Understood that `ingress: []` / `egress: []` do not override existing allow rules.
- [ ] Checked `policyTypes` properly for independent Ingress/Egress.
- [ ] Checked `podSelector` matches Pod labels in the **policy's namespace**.
- [ ] Labels/NetworkPolicies protected against arbitrary modification by application principals.
- [ ] Checked peer `namespaceSelector`, `podSelector`, `ipBlock`, and ports/protocols.
- [ ] Avoided confusing two independent list items with AND selectors inside a single peer object.
- [ ] Checked dual-stack IPv4/IPv6, DNS, alternate resolvers, proxies, and NAT paths.
- [ ] Checked hostNetwork/node/CRI/kubelet exceptions and other network attachments.
- [ ] Tested new connections **and existing sessions** using reliable telemetry.
- [ ] Ran positive tests confirming critical services outside scope were not severed.

### D. Other Network/Identity Enforcement

- [ ] Ingress LB/WAF/Gateway/Service selectors impact the right entrypoints.
- [ ] Pod-to-Pod/cross-namespace lateral traffic checked independently of public ingress.
- [ ] Gateway/firewall/CNI-specific denies use exact schema/vendor version.
- [ ] Egress not inadvertently left open via DNS/proxy/metadata endpoints.
- [ ] Service mesh/mTLS identity controls have no unapproved bypasses.
- [ ] ServiceAccount/cloud/registry/backend tokens handled via separate revocation/rotation.
- [ ] Network isolation never used to claim copied tokens are invalidated.
- [ ] CI/registry/image admission guards against Pod recreation from known-malicious digests.

### E. Controllers, Docker, and Nodes

- [ ] Known which Deployment/ReplicaSet/Job/StatefulSet/DaemonSet can recreate workloads.
- [ ] Pods not deleted and scale=0 not run before evaluating evidence and availability.
- [ ] `kubectl rollout pause` not mistaken for blocking all Pods/traffic.
- [ ] `kubectl cordon` not mistaken for network quarantine.
- [ ] `kubectl drain` not run recklessly where it could spread compromise/destroy forensics.
- [ ] Docker networks/mounts/credentials/restart policies inventoried; disconnecting one network is incomplete.
- [ ] Docker pause/stop/kill/delete distinguished with their distinct forensic risks.
- [ ] When node compromise is suspected, all co-located Pods, node credentials, and network fabric assessed.
- [ ] Docker daemon/socket not used to directly manage Kubernetes Pods absent an approved platform procedure.

### F. Availability and Data

- [ ] Services/EndpointSlices/Ingress and clients calling Pod IPs directly inventoried.
- [ ] Database/quorum/replication/PVC/message queues checked prior to broad isolation.
- [ ] Ready/desired replicas and dependency SLOs recorded before/after.
- [ ] Plan in place to preserve safe traffic on clean replicas/other tenants.
- [ ] Readiness/liveness probes not used as sole proof ingress is blocked.
- [ ] Change windows/emergency thresholds and clear stop criteria defined.
- [ ] Recovery uses known-good digests/secrets and does not reopen C2 paths.

### G. Verification and Handoff

- [ ] Exact intended deny/allow flow matrix documented by Pod UID, destination, protocol, port, and direction.
- [ ] Evidence gathered from dataplane, not solely object YAML/dry-run/API responses.
- [ ] Existing traffic, alternate egress, and log loss/sampling gaps checked.
- [ ] Never conflate "no events" with "incident over."
- [ ] Unchecked paths and residual risks documented.
- [ ] Ticket/owner, timestamps, policy versions, exceptions, and approvals recorded.
- [ ] Unquarantine criteria require root-cause remediation and identity rotation.
- [ ] Stepwise rollback, SLO monitoring, and post-change security policy checks ready.
- [ ] Postmortem/hardening tasks created to prevent recurrence.

## 44. Thirty Scenarios and Analytical Answers

### Scenario 1 — Low SEV, Unverified Single Alert

A Pod shows a CPU burst and DNS queries without unauthorized data access. **Handling:** compare against baseline, process/network logs, owner changes, and confidence; consider enhanced monitoring rather than immediate Pod deletion.

### Scenario 2 — Clear Ongoing C2 Egress

Flow logs and process evidence confirm bytes sent to an unallowlisted destination. **Handling:** authorized immediate egress containment at an effective enforcement point, capture minimum feasible evidence, verify new/existing sessions and identity scopes.

### Scenario 3 — Added NetworkPolicy with `egress: []`, Yet Traffic Continues

The Pod is also selected by another policy allowing HTTPS egress. **Handling:** rule union; an empty policy is not a deny override. Review and adjust allow rules with approval or use a CNI/network layer with proper deny semantics.

### Scenario 4 — API Reports NetworkPolicy Created

The IR team reports "traffic isolated" without checking flow logs. **Handling:** the result only proves API object acceptance; verify CNI support/dataplane, selectors, and negative/positive tests.

### Scenario 5 — Only `policyTypes: [Ingress]` Enabled

The Pod stops receiving new external requests yet continues calling C2. **Handling:** ingress and egress are independent; implement separate egress containment per threat model.

### Scenario 6 — DNS Broadly Allowed Under Quarantine

A compromised Pod can encode data into DNS query labels/domains. **Handling:** do not unconditionally allow DNS; restrict resolvers/rates/monitoring or use separate forensic/control channels, checking alternate resolvers.

### Scenario 7 — Quarantine Pod Label Altered

A compromised account holds permissions to patch Pod labels and removes `quarantine=true`. **Handling:** lock down via RBAC/admission or trusted controllers, and enforce at layers less dependent on mutable labels.

### Scenario 8 — Wrong Namespace

The `podSelector` NetworkPolicy is created in `staging` while the Pod runs in `production`. **Handling:** policies do not select Pods in other namespaces; double-check context/namespace/Pod UID and peer review before every change.

### Scenario 9 — Overly Broad Peer namespaceSelector

The team intended to select only `app=db` Pods in namespaces labeled `team=finance`, yet wrote two separate OR list items. **Handling:** Kubernetes peers inside one object combine with AND, whereas two separate list items act as OR alternatives. Review YAML/schema and test semantics.

### Scenario 10 — IPv4 Blocked, IPv6 Still Flows

In a dual-stack cluster, a rule covers only IPv4. **Handling:** inventory traffic families and actual CNI enforcement; never assume IPv4 egress blocks cover IPv6.

### Scenario 11 — Existing TCP Session Still Transmits Bytes

Connections opened before the policy change may persist per CNI/conntrack behavior. **Handling:** inspect old/new flows, and if needed block at a stateful gateway or terminate flows per authorized procedure; never declare PASS merely because fresh SYNs are denied.

### Scenario 12 — Only Removed Pod from Service

Public traffic drops, yet the attacker continues calling backends outbound. **Handling:** Service routing differs from network isolation; inspect direct Pod IP ingress and egress paths separately.

### Scenario 13 — Marked NotReady to Isolate

Failing health probes stop EndpointSlices from routing new traffic, yet the Pod retains open sockets. **Handling:** readiness is not a firewall; inspect direct Pod IP traffic, existing sessions, and CNI.

### Scenario 14 — Docker Container on Two Networks

Operator disconnects frontend, yet the container still reaches backend. **Handling:** inspect all network attachments, host networking, volumes/identities, and controller restart policies; disconnecting one Docker network does not fully isolate.

### Scenario 15 — `docker pause` Used to Preserve Evidence

Processes freeze, yet network semantics/credential risks remain depending on setup. **Handling:** pause is not a policy denial and does not guarantee a forensic snapshot; the IR owner must assess socket state and preserve evidence.

### Scenario 16 — Deleted Compromised Pod, ReplicaSet Immediately Recreates

The Deployment template still specifies the malicious image digest. **Handling:** preserve appropriate evidence, quarantine image/identity/release, and fix the controller; never use standalone Pod deletion as eradication.

### Scenario 17 — Scaled Deployment to 0

Availability drops to 0 and runtime process/memory evidence vanishes. **Handling:** this is a drastic measure sometimes necessary in emergencies, yet requires incident authority, forensic assessment, and a recovery path.

### Scenario 18 — `kubectl cordon` on Suspected Compromised Node

The node continues running Pods and retains network access. **Handling:** cordon only restricts scheduling, not host network isolation; apply platform/network/identity containment per threat model.

### Scenario 19 — `kubectl drain` on Compromised Node

Pods reschedule onto clean nodes while carrying compromised images/credentials. **Handling:** can spread the issue, destroy evidence, and affect PVs/quorum; check releases, credentials, and controllers first.

### Scenario 20 — HostNetwork Pod

Standard NetworkPolicy does not guarantee the same control as for regular Pods, depending on the plugin. **Handling:** use node/network fabric policies and host process security, verifying traffic rather than assuming Pod policies blocked it.

### Scenario 21 — Token Used from a Machine Outside the Cluster

Network isolation of the initial Pod passed. **Handling:** the copied token must be revoked/rotated via the issuer/backend, with downstream audits and IAM sessions checked; Pod-only quarantine does not invalidate credentials.

### Scenario 22 — Kubernetes Secret Deleted After Compromise

The app still uses an old API key recorded by the attacker. **Handling:** deleting the Secret object does not revoke the copied key; rotate/revoke at the key-issuing system and audit usage.

### Scenario 23 — Blocked Entire Database Namespace

Security severed replication/gossip/quorum and caused an availability outage. **Handling:** build a dependency matrix, contain by affected identity/flow, and approve minimal exceptions with rollback.

### Scenario 24 — NetworkPolicy Exists, Yet CNI Lacks Support

The API accepts the resource, while packets go unfiltered. **Handling:** verify the CNI support matrix/enablement and run integration tests; do not blame PodSpec if the dataplane does not enforce.

### Scenario 25 — Non-Portable CNI-Specific Deny

A policy from vendor A is copied to a cluster running vendor B. **Handling:** APIs/tier precedence/vendor semantics differ; do not treat vendor CRDs as standard Kubernetes NetworkPolicy, and apply only with platform support and testing.

### Scenario 26 — Network Flow Logs Disappear After Quarantine

Engineer concludes the attacker stopped. **Handling:** the sensor may have failed, retention expired, sampling/drops occurred, or egress shifted paths; check telemetry health and independent logs.

### Scenario 27 — Pod Quarantine Cuts SIEM Log Delivery

The Pod shipped app logs directly to SIEM via egress, which the new rule blocked. **Handling:** design approved node/host telemetry collectors; weigh narrow destination exceptions against exfiltration risk.

### Scenario 28 — Ingress Disabled, Yet Clients Call Direct Pod IP

An internal service connects straight to the open Pod IP. **Handling:** enforce CNI Pod ingress/host firewalls or service-level auth accordingly rather than solely modifying Ingress routes.

### Scenario 29 — Alerts Stop, So Quarantine Auto-Lifts

Automation strips the label after 30 minutes of silence. **Handling:** zero alerts is not root-cause remediation; require verified recovery criteria, owner, and approval.

### Scenario 30 — Recovery Swapped Image Without Rotating Tokens

Clean Pods deploy and health checks PASS, yet the attacker still holds old tokens. **Handling:** recovery lacked identity containment and backend audits; fixing the image alone does not block external access.

### Quick-Check Questions

1. Does NetworkPolicy `egress: []` take deny precedence over allow policies? **No.**
2. Does an ingress NetworkPolicy automatically block egress? **No.**
3. Does a namespace automatically act as a firewall between Pods? **No.**
4. Is a Pod labeled for quarantine automatically isolated when the CNI lacks support? **No.**
5. Does successfully creating a policy object prove packets are dropped? **No.**
6. Does standard NetworkPolicy include FQDN domain-name deny rules? **No.**
7. Does blocking IPv4 always block IPv6? **No.**
8. Can conntrack/established sessions complicate post-checks? **Yes.**
9. Does `kubectl cordon` block node networking? **No.**
10. Can `kubectl drain` destroy evidence and relocate workloads? **Yes.**
11. Can a deleted Pod in a Deployment be recreated by its controller? **Yes.**
12. Does `docker pause` revoke ServiceAccount/cloud tokens? **No.**
13. Does `docker network disconnect` on one network sever all networks? **No.**
14. Does removing a Pod from a Service guarantee stopping direct Pod IP traffic? **No guarantee.**
15. Is a NotReady readiness probe equivalent to network quarantine? **No.**
16. Can NetworkPolicy be bypassed if a principal modifies Pod labels? **Yes, if the policy relies on labels and lacks governance.**
17. Can a copied token be used outside the Pod? **Yes, depending on issuer/validity and network reachability.**
18. Is Pod-only blocking enough when node root compromise is suspected? **Usually not.**
19. Does dry-run program the dataplane? **No.**
20. Is absence of alerts enough to lift quarantine? **No; verified remediation/recovery is required.**

## 45. Skill Assessment Rubric and Incident Lab Report Template

### 45.1. Academic Criteria

| Criterion | Meets expectations when | Below expectations when |
|---|---|---|
| Severity and confidence | Distinguishes impact, certainty, and active harm | Turns every anomaly into SEV-1 |
| Containment vs eradication | Knows temporary isolation does not patch root cause | Deletes Pod and declares compromise over |
| Workload mapping | Records Pod UID, owner, image digest, node, and ServiceAccount | Relies solely on Pod name |
| Flow model | Covers ingress/egress/lateral/DNS/API/backend dependencies | Blocks public ingress only |
| NetworkPolicy directions | Understands independent Ingress/Egress isolation | Assumes ingress blocks C2 egress |
| Additive allow | Knows allow union and that deny-all does not override allow | Claims `egress: []` has deny precedence |
| Selector scope | Verifies namespace and Pod labels, matchLabels/matchExpressions | Applies policy to wrong namespace |
| Label governance | Prevents app owners from stripping quarantine labels | Trusts labels as security primitives alone |
| CNI support | Verifies plugin enforces policies | Checks only YAML objects |
| Host traffic | Knows hostNetwork/node/kubelet exceptions | Promises Pod policy blocks all host traffic |
| IPv4/IPv6/NAT | Recognizes paths/addresses depend on dataplane | Tests only one IP/protocol |
| Established sessions | Checks both old and new connections | Checks only SYNs post-change |
| Ingress paths | Checks LB/Gateway/Service/Pod IP | Treats NotReady as a firewall |
| Controller behavior | Anticipates Pod recreation and evidence loss | Deletes Pod to permanently crush backdoor |
| Docker behavior | Distinguishes disconnect/pause/stop/kill/multi-network | Assumes disconnecting one network is total isolation |
| Node containment | Knows cordon/drain are not network quarantine | Cordons and claims host is isolated |
| Identity containment | Revokes/rotates tokens and backend sessions | Merely deletes Secret objects |
| Evidence | Chain of custody, sources, timestamps, privacy | Pastes JWTs or customer payloads into tickets |
| Availability | Monitors quorum/DB/Service/SLO and clean replicas | Broad deny causes unmonitored outage |
| Negative tests | Presents evidence of denied flows/new+old sessions | Calls API acceptance = packet drop |
| Positive tests | Protects clean workloads and forensic/critical paths | Blocks everything blindly without checking service impact |
| Lab A/B | Accurate severity fixture and allow-union logic | Claims Python simulation is real Kubernetes |
| Lab C/D | Accurate selector and indirect path reasoning | Overlooks labels/intermediate flows |
| Lab E/F | Accurate established-flow and ReplicaSet recreation | Forgets pre-policy connections |
| Lab G/H | Understands multi-Docker networks and evidence hash limits | Claims hash proves raw log truthfulness |
| Lab I/J | Read-only K8s/Docker, no secret leakage | Runs privileged host debug |
| Lab K | Understands server dry-run does not block dataplane | Reports dry-run = production containment PASS |
| Lab L | Tabletop identifies policy union & owners | Auto-lifts quarantine once alerts stop |
| Recovery | Has approver, verified fix, IAM rotation, staged reopen | Drops rules just because SLO is green |

### 45.2. Practical Report Template

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: incident-response-003
Topic: Isolating workloads and network traffic by incident severity
Lab mode: synthetic fixtures / authorized read-only observations
Changes made to production Docker/Kubernetes: NO

Triage:
  Incident ID and commander:
  Severity / confidence / active harm:
  Affected asset and data classification:
  Cluster / namespace / Pod UID / container ID:
  Deployment/ReplicaSet/Job owner:
  Node and image digest:
  ServiceAccount/identity:
  Time source/timezone and evidence IDs:

Before containment:
  Ingress/Service/EndpointSlice paths:
  Current NetworkPolicies/CNI-specific policies:
  Selected Pods and selector labels:
  Allowed egress and ingress union:
  DNS, proxy, IPv4/IPv6, hostNetwork, direct IP paths:
  Existing connections and flow telemetry:
  Forensic data retention and concerns:

Containment design (simulation only unless approved):
  Target scope: Pod / Deployment / namespace / node / identity
  Enforcement layer:
  Blocked flow matrix:
  Critical allowed flow matrix:
  RBAC/change owner and approval:
  Potential controller recreation:
  Risk to Service/DB/PVC/quorum:
  Rollback conditions:

Lab results:
  A severity-confidence fixture: PASS / FAIL / NOT_EXECUTED
  B additive allow fixture: PASS / FAIL / NOT_EXECUTED
  C selector/label fixture: PASS / FAIL / NOT_EXECUTED
  D lateral graph fixture: PASS / FAIL / NOT_EXECUTED
  E established session fixture: PASS / FAIL / NOT_EXECUTED
  F controller recreation fixture: PASS / FAIL / NOT_EXECUTED
  G Docker multi-network fixture: PASS / FAIL / NOT_EXECUTED
  H evidence hash fixture: PASS / FAIL / NOT_EXECUTED
  I K8s read-only inspection: PASS / FAIL / NOT_EXECUTED
  J Docker read-only inspection: PASS / FAIL / NOT_EXECUTED
  K NetworkPolicy server-side dry-run: PASS / FAIL / NOT_EXECUTED
  L tabletop: PASS / FAIL / NOT_EXECUTED

Verification:
  New connections to forbidden destination: DENIED / NOT_VERIFIED
  Existing connections: BLOCKED / STILL_ACTIVE / NOT_VERIFIED
  IPv4/IPv6/alternate paths:
  Critical legitimate flows: OK / IMPACTED / NOT_TESTED
  Identity revocation state:
  Security monitoring status:
  Remaining gaps / unverified claims:

Recovery and handoff:
  Root cause status:
  Known-good image and runtime state:
  Credential/session rotation:
  Unquarantine approver:
  SLO check:
  Evidence custody/retention location:
  Open findings, owners and deadlines:
~~~

### 45.3. Evidence Honesty Scoring

A strong submission can mark Kubernetes/Docker commands `NOT_EXECUTED` when lacking an authorized environment, while completing all Python fixtures and accurately explaining boundaries. Fabricating logs or claiming "production isolated" from viewing YAML is wrong. For real risks, Security/Platform verify via telemetry and integration tests.

### 45.4. Do Not Include Personal Data in Reports

Evidence can contain user/IP/identity/customer data, tokens, headers, or raw payloads. Use only synthetic data for coursework, redact when handling access logs, and store forensic records under policy-defined permissions/retention. Never transfer private files to personal devices.

### 45.5. Cleanup

Labs A–H use only Python memory and create no resources. Labs I/J read metadata; Lab K server-side dry-run persists no policy when executed properly; Lab L is a tabletop. **Never** clean up using `docker system prune`, `kubectl delete --all`, real network disconnects, or restarting production nodes.

## 46. References and Implementation Notes

Kubernetes, Docker, and CNI documentation may change by version or provider configuration. When performing containment in real clusters, consult **documentation matching your exact Kubernetes/CNI/CRI/Docker versions** and organizational change control; this lesson template **does not** replace approved production runbooks.

### 46.1. Kubernetes Networking and Workloads

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress isolation semantics, allow union, selectors, plugin prerequisites, and limitations.
2. [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Services, ingress/egress, and network model.
3. [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — selectors, Endpoints, Service routing.
4. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint discovery and lifecycle.
5. [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — HTTP/S entrypoint routing.
6. [Kubernetes — Gateway API](https://gateway-api.sigs.k8s.io/) — network routing semantics per controller support.
7. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSets, rollouts, desired state.
8. [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Pod recreation/reconciliation.
9. [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stateful workloads and rollouts.
10. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) and [CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — batch Pod lifecycle.
11. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary/involuntary disruption, PDBs, and eviction.
12. [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/) — drain semantics and operational limits.
13. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — status/restarts/termination.
14. [Kubernetes — Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) — triaging Pod failures and events.

### 46.2. Kubernetes Security, Identity, and Logs

15. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — authorizing resources/verbs.
16. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — admission/PSS enforce, audit, warn.
17. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — baseline/restricted controls.
18. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — projected workload identity.
19. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit backends, policies, and event stages.
20. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — defense-in-depth.
21. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — cluster object validation/governance.
22. [Kubernetes — Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutation/validation and dry-run side effects.
23. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — kubelet/container runtime interaction.
24. [Kubernetes — NetworkPolicy API](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — policy schema.

### 46.3. Docker and Container Runtimes

25. [Docker — Networking overview](https://docs.docker.com/engine/network/) — Docker network drivers and container connectivity.
26. [Docker — docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/) — disconnecting a container from one network.
27. [Docker — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — inspecting network metadata.
28. [Docker — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/) — inspecting container, image, and object metadata.
29. [Docker — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/) — freeze/unfreeze lifecycle.
30. [Docker — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/) — stop and signal handling.
31. [Docker — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — log access and retention.

### 46.4. Incident Response and Network Controls

32. [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response recommendations aligned with CSF 2.0 and risk management.
33. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Detect/Respond/Recover and governance.
34. [CISA — Incident Response](https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-response) — IR methodologies and resources.
35. [CNCF — Cilium](https://docs.cilium.io/) — reference **only when** the system runs Cilium, matching policy version and deny-tier semantics.
36. [Project Calico documentation](https://docs.tigera.io/calico/latest/network-policy/) — reference **only when** the system runs Calico with the matching policy version.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — network security, RBAC, and workload hardening.
38. [NIST SP 800-53 Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — guidance on selecting controls and auditing under risk governance.

### 46.5. How to Read Documentation Without Misapplying It

~~~text
Kubernetes version and network plugin:
CNI policy enforcement enabled?:
Additional CNI policy CRDs/tier precedence version:
IPv4/IPv6 support and node/host traffic behavior:
Service mesh, egress gateway, cloud firewall architecture:
Docker/containerd/CRI version and owner:
NetworkPolicy and RBAC policy source of truth:
Incident authority and approved emergency changes:
Observed live flows (not YAML-only):
Evidence collection, SLO, identity and restore controls:
~~~

When official docs change or versions alter semantics, never copy production commands straight from a blog post. Verify version support with Platform/Network owners, test in an authorized sandbox, and only then update runbooks.

## 47. Summary: Containment Must Be Proportionate, Targeted, and Evidence-Backed

Isolating workloads in Docker/Kubernetes is a **multi-layered incident response decision**: it may involve ingress/egress traffic, Pods/controllers, registries/images, credentials, namespaces, nodes, gateways, and data. The aim is not merely to "silence the alert," but to **reduce ongoing harm while preserving investigation, recovery, and clean workload continuity**.

Ten key takeaways:

1. **Severity drives speed and scope; confidence drives verification.** No single severity mold fits all, yet active exfil/lateral movement demands timely action with proper authority.
2. **Isolation is not deletion.** Deleting Pods/containers destroys volatile evidence and controllers can recreate them from flawed images/secrets; containment, eradication, and recovery are distinct stages.
3. **Standard NetworkPolicy sums allow rules.** A policy with `ingress: []`, `egress: []` does not override another allow-all policy selecting the Pod. The CNI plugin must genuinely enforce it.
4. **Separate ingress, egress, and east-west.** Dropping Service endpoints does not block Pod egress; blocking Pod egress does not block externally used tokens; protect the right paths.
5. **Selectors and policy-edit rights are security boundaries.** Namespaces, labels, Pod UIDs, owning controllers, and RBAC/admission governance must prevent attackers from bypassing quarantine.
6. **Paths exist outside NetworkPolicy.** Check hostNetwork/node/kubelet exceptions, DNS/IPv6/proxy/NAT, established flows, CNI-specific rules, and alternate platform interfaces.
7. **Node isolation differs from cordon/drain.** Cordon only halts new scheduling and drain can relocate workloads/lose evidence; suspected node compromise requires coordinated network+identity+forensics response.
8. **Identity containment is mandatory when credentials leak.** Network isolation does not revoke copied JWTs, cloud IAM tokens, registry keys, or backend sessions.
9. **Report PASS only with real evidence.** API responses/dry-run/YAML show intent or validation; use dataplane flow verdicts, new/old connection tests, positive health checks, and independent telemetry.
10. **Rollback has prerequisites.** Lift quarantine only after verified remediation/known-good images, credential rotation, service SLOs, and incident approval; never reopen networks simply because alerts stopped.

Within **DEVSECOPS_CONTAINER_SECURITY**, the question to answer after any quarantine action is: **"Which targets and flows are actually blocked, evidenced at which dataplane; which ingress, egress, lateral, and identity paths remain unchecked; what evidence is preserved; and who confirms traffic can resume without reopening the attack path?"**
