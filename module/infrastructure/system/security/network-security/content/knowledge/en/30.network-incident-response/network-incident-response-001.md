# Network incident response lifecycle

An e-commerce system suddenly experiences a surge in HTTP 5xx error rates. The NOC observes a spike in inbound bandwidth; the SOC receives alerts about an increasing number of connections to an unfamiliar address; the application team reports that the API cannot connect to the database. Looking solely at traffic volume, the team might jump to conclusions that a DDoS attack is underway and block an entire customer subnet. Yet the root cause could also be a routing change, a firewall misconfiguration, an expired TLS certificate, a DNS failure, or a compromised workload scanning the internal network. **The same symptom can lead to very different response actions.**

The **network incident response lifecycle** is the structured organization of **preparation, detection, analysis, decision-making, containment/impact reduction, root-cause remediation, recovery, and continuous improvement** during incidents affecting the connectivity, availability, integrity, or confidentiality of network systems. The lifecycle is not a one-way checklist: when new evidence emerges, teams may need to return to investigation, expand the containment scope, adjust communications, or halt recovery.

This lesson belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module. Its content integrates knowledge of network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, cloud networking, packet capture, traffic analysis, threat modeling, and intrusion monitoring to build a safe, evidence-based, and auditable incident handling process.

**Principle:** **Stabilize the situation and protect people/systems first; verify with evidence rather than speculation; apply changes with a defined scope, accountable owner, and rollback path; retain sufficient valid evidence; and only declare recovery when measurable criteria are met.**

## 1. Learning objectives

After this lesson, you should be able to:

1. Describe the phases of the **network incident response lifecycle** and explain why they can occur concurrently or iteratively.
2. Distinguish between a **network event, alert, anomaly, security incident, outage**, and the concepts of **severity, scope, and confidence**.
3. Design preparation capabilities: asset inventory, network diagrams, logging, role assignments, playbooks, emergency access, and exercises.
4. Analyze incidents across **network flows, DNS, firewalls, IDS/IPS, WAF, VPN, TLS, cloud flow logs, Kubernetes/CNI, and applications**.
5. Construct a timeline, hypotheses, and an evidence log with **reliability, clock synchronization, and chain of custody**.
6. Select appropriate containment: isolating a host/VLAN/Pod, restricting ACLs, revoking sessions, mitigating DDoS, protecting origins, and limiting lateral movement.
7. Separate **containment** from **eradication**, **recovery**, and **post-incident improvement**.
8. Balance the risks of **evidence loss, attack propagation, outages, business continuity, and operational safety**.
9. Coordinate SOC/NOC/SRE/IT/IAM/cloud/application/Legal teams under a clear command structure.
10. Design your own incident runbook, positive/negative test matrix, response metrics, and handoff checklist.

## 2. Scope: network incidents are not just "network down"

Network incidents can involve one or more **Confidentiality, Integrity, Availability (CIA)** properties:

| Category | Examples | Observable signals | What cannot yet be inferred |
|---|---|---|---|
| **Availability** | DDoS, link saturation, BGP/route error, DNS outage | Packet loss, timeout, jitter, 5xx, interface drops | Not every spike is an attack |
| **Confidentiality** | DNS tunneling, exfiltration over HTTPS, unauthorized VPN access | Unusual egress, high volume, strange DNS queries | High traffic volume does not prove exfiltration |
| **Integrity** | DNS poisoning, route hijack, unauthorized ACL config modification | Wrong DNS answers, route/path changes, config audit logs | An unusual record may be a legitimate change |
| **Lateral movement** | Compromised device attempting SMB/RDP/SSH access to other systems | New east–west flows, auth failures | An internal scan may be approved asset discovery |
| **Control-plane compromise** | Unauthorized modification of IAM/API/firewall policies | Audit logs, allow-all rule, connector changes | A change without a ticket does not by itself prove malicious intent |
| **Policy failure** | CNI NetworkPolicy not enforced, misconfigured VPN split tunnel | Permitted flows outside baseline | May be caused by architecture or unintentional misconfiguration |
| **Hybrid/cloud incident** | Public endpoint accidentally exposed, misconfigured peering route | VPC flow logs, cloud config drift | A public IP does not automatically mean data exposure if not reachable |

### 2.1. Events, alerts, and incidents are different

- **Event:** an observable occurrence, such as a firewall denying TCP/445.
- **Alert:** a monitoring detection condition, such as 1,000 denied connections within 5 minutes.
- **Anomaly:** a deviation from a baseline, such as DNS requests increasing severalfold.
- **Security incident:** a substantiated development requiring action due to security risk/impact, according to the organization's declaration criteria.
- **Operational outage:** service degradation caused by technical failure; may require incident management but is not necessarily a security incident.
- **Confirmed compromise:** a more severe conclusion requiring evidence of actual intrusion or abuse, not merely an alert.

An alert can be a **false positive**; a single incident can generate **multiple alerts**; and operational and security incidents can **occur simultaneously**. Processes need mechanisms to escalate or downgrade severity as new evidence arrives.

### 2.2. Scope of responsibility

Network IR handles **transport paths and network controls**, but does not by itself replace:

- **Host/endpoint incident response**: malware, persistence, memory/disk forensics.
- **Identity incident response**: IdP compromise, credential/session theft, IAM/PAM.
- **Application IR**: API vulnerabilities, BOLA, input validation, and tenant permissions.
- **Data breach response**: identifying accessed/exfiltrated data, notification obligations, and privacy.
- **Business continuity/DR**: mission-critical services, RTO/RPO, failover, and operational restoration.

These teams must coordinate because an anomalous network path is often a **symptom**, not the entire cause.

## 3. Lifecycle overview

A common response framework consists of **Preparation → Detection & Analysis → Containment → Eradication → Recovery → Lessons Learned**. This is a **practical learning model**, not a claim that every standard has exactly six boxes or forces organizations to run sequentially. Modern methodologies typically embed **risk governance, coordination, learning, and improvement** throughout.

~~~mermaid
flowchart LR
    PRE["0. Prepare / Readiness"] --> DET["1. Detect & Analyze"]
    DET --> TRI["2. Triage, declare, scope"]
    TRI --> CON["3. Contain / Reduce harm"]
    CON --> ERA["4. Eradicate / Fix root cause"]
    ERA --> REC["5. Recover / Validate"]
    REC --> LEARN["6. Learn & improve"]
    LEARN -.-> PRE
    CON -.->|"New evidence"| DET
    REC -.->|"Recurrence / test fail"| TRI
~~~

**Do not equate a "quick fix" with "investigation complete."** A temporary rule blocking traffic may reduce impact without removing a compromised account or fixing a misconfigured route; successfully restoring a service does not prove the adversary has lost every foothold.

### 3.1. Outputs by phase

| Phase | Key question | Minimum outputs |
|---|---|---|
| **Prepare** | Who does what, and what tools/permissions/telemetry exist? | Inventory, runbooks, access, escalation, tabletop evidence |
| **Detect & Analyze** | What is abnormal, where did it start, and what are the probabilities? | Signals, timeline, hypotheses, confidence, impacted assets |
| **Triage & Declare** | Should an incident be declared, at what severity, and who commands? | Incident ID, commander, scope, priority, communication plan |
| **Contain** | What reduces harm immediately without expanding the outage? | Approved temporary controls, owner, rollback, and evidence |
| **Eradicate** | Which root causes/vulnerabilities/credentials must be remediated? | Fix, credential rotation, clean-state validation |
| **Recover** | Have services and security returned to an acceptable state? | SLO checks, threat/flow checks, monitoring plan, formal sign-off |
| **Learn** | Why was detection late or blocking imprecise; how to prevent recurrence? | RCA, action items, owners, deadlines, tests, updated playbooks |

### 3.2. Feedback loops

If restoring a firewall rule reopens outbound traffic and C2 connections reappear, **return to containment and analysis**. If additional impacted subnets/tenants are discovered, you must **expand the scope, notifications, and evidence collection**, rather than keeping the initial severity just to make reports look good.

## 4. Phase 0 — Preparation: getting ready before an incident occurs

Response does not begin when red lights flash on a dashboard. Investigation quality depends on the groundwork laid while systems are operating normally.

### 4.1. Assets and data flows

At a minimum, you must know:

| Input | Examples | Rationale |
|---|---|---|
| **Asset inventory / ownership** | Routers, firewalls, VPCs, clusters, WAFs, VPNs, DNS resolvers, servers/apps | Identify decision-makers and isolate the right assets |
| **Network topology** | VLANs, subnets, routing, peering, NAT, VPNs, LBs, ingress/egress | Avoid blocking production paths by mistake |
| **Critical flows** | Web→API, API→DB, backup, identity, DNS, telemetry | Know which flows must not be disrupted arbitrarily |
| **Trust boundaries** | Tenant zones, prod/dev, management, internet, OT DMZ | Determine blast radius and lateral paths |
| **Identity/policy mapping** | Service accounts, VPN groups, bastions, firewall ACL owners | Revocation and least privilege |
| **Dependencies** | IdP, CA, DNS, time sources, cloud APIs, SIEM, ticketing | Know which failures can blind visibility/command |
| **Data classification** | PII, secrets, payment logs, backups, regulated assets | Dictates evidence handling and legal engagement |
| **Recovery dependencies** | Out-of-band access, clean backups, config snapshots | Avoid losing recovery capability after containment |

**Network diagrams can go stale.** Processes must exist to update them when routes, NAT, cloud regions, Kubernetes services, or service mesh egress paths change; otherwise, "block subnet X" may impact unintended resources.

### 4.2. Telemetry and retention capabilities

Commonly useful data sources include:

- **Firewalls/ACLs/security groups:** allow/deny, rule ID, and pre/post-NAT addresses when available.
- **NetFlow/IPFIX/sFlow/VPC flow logs:** 5-tuples, bytes/packets/direction, timestamps, and action, subject to each source's characteristics.
- **DNS resolver logs:** query/response types, resolver/client identity if logged, TTL, and errors.
- **Proxy/WAF/Ingress/Gateway:** hostname/path/route, status, auth result, trusted source identity, and upstream latency.
- **IDS/IPS/EDR/NDR:** detections, confidence, signatures, flow context, and process attribution when supported.
- **VPN/ZTNA/IdP:** logins, device/user identity, sessions, MFA, PDP/PEP decisions, and revocations.
- **Switch/router/NIC:** interface errors, saturation, drops, routing changes, BGP/BFD/session state.
- **Kubernetes/CNI/service mesh:** Pod/namespace identity, policy verdict, ingress/egress, audit, and control-plane changes.
- **Hosts/applications:** process/service health, auth events, TLS errors, business request IDs.
- **Packet capture:** only when packet-level evidence is needed; raw PCAPs carry high sensitive-data risk.

**Not every log contains every field.** Cloud flow logs may be sampled, aggregated, or rejected-only depending on service tier; firewall logs may record post-NAT IPs; DNS caches may prevent a request from generating a new query. **Absence of logs does not by itself prove absence of activity.**

### 4.3. Time synchronization

A trustworthy timeline must record:

- Display timezone and timezone-aware timestamps, preferring ISO 8601/UTC for cross-system correlation.
- Clock sources of appliances, VMs, containers, cloud services, and sensors.
- Known clock skew of unsynchronized sources and log ingestion latency.
- The difference between **event time**, **collector receive time**, **alert time**, and **analyst observation time**.

~~~text
2026-11-28T03:15:18Z  Firewall: deny TCP/445 from asset A
2026-11-28T03:15:27Z  IDS: suspected lateral-movement pattern
2026-11-28T03:15:42Z  SOC: analyst acknowledges alert

Illustrative data only.
If the firewall clock is skewed by -25 seconds, the true sequence requires adjustment.
~~~

Do not alter timestamps in raw evidence to make a timeline look tidy. Store **raw timestamps and normalized timestamps** in a separate analysis artifact, documenting the normalization method.

### 4.4. Role assignment: who is authorized to make decisions?

| Role | Responsibilities | Boundaries |
|---|---|---|
| **Incident Commander (IC)** | Prioritization, coordination, escalation decisions, and status synthesis | Does not personally operate every system |
| **SOC / Security IR** | Indicator analysis, compromise hypotheses, evidence, and scoping | Does not block production networks without proper authorization workflow |
| **NOC / Network engineer** | Routing, firewalls, DNS, traffic paths, ACLs, and capacity | Must understand business dependencies/rollbacks |
| **SRE / Infrastructure** | Service health, rollbacks, backups, failover, availability | Does not delete evidence for the sake of fast recovery |
| **IAM / Endpoint** | Credential revocation, device isolation, EDR, and session controls | Must avoid locking out break-glass accounts themselves |
| **Cloud / Kubernetes platform** | VPC/SG/NSG, CNI/Pods, managed services | Cloud provider boundaries and shared responsibility |
| **Application owner** | User impact, backend AuthZ, business validation, and data evidence | Does not assume every 403 is a firewall deny |
| **Legal / Privacy / Compliance** | Data breach assessment, retention, obligations, and approvals | Does not provide legal advice in this lesson |
| **Communications owner** | Internal/customer/partner notifications as approved | Does not speculate on impact scale before verification |

For a minor incident, one person may wear multiple hats; for P1/SEV1, clearly separate the **IC, technical leads, evidence custodian, and stakeholder communications owner**.

### 4.5. Runbooks, emergency permissions, and out-of-band access

- Prepare **read-only access** to critical telemetry.
- Maintain limited, audited **break-glass access** usable when the primary IdP/VPN/PEP fails.
- Protect **firewall/router/cloud IaC config backups** and track deployed versions.
- Maintain on-call rosters, vendor/provider escalation contacts, and backup communication channels.
- Create lab test data/PCAPs to test parsers and train staff without accessing production payloads.
- Rehearse common containment changes in staging/lab before needing them in an emergency.

**A break-glass route must never become a permanent unrestricted bypass.** It requires approval, TTL, auditing, scope, and an exception-closure process.

## 5. Phase 1 — Detection: recognizing anomalous signals

Detection channels can include alerts, user error reports, SRE SLO breaches, threat intelligence, DNS anomalies, EDR, cloud posture, or network device syslogs.

### 5.1. Useful network signals

| Signal | Potentially related to | Needs correlation with |
|---|---|---|
| SYN rate spike, many source IPs | DDoS/SYN flood or flash crowd | Capacity, traffic legitimacy, SYN-ACK ratio, edge telemetry |
| Egress to never-before-seen destination | C2, new telemetry, SaaS update | Asset owner, app deploy, process identity |
| Increase in DNS TXT/long labels | Tunneling, misconfig, service discovery | DNS resolver, expected domain/protocol, authorized workloads |
| Many new east–west connections | Scan/lateral movement or health discovery | Change tickets, endpoint processes, auth logs |
| VPN logins from unusual location/time | Credential misuse or employee travel | MFA/IdP, device binding, actual access sessions |
| TLS handshake failures spike | CA/certificate issues, client misconfig, probe abuse | Expiry, trust chain, SNI, app release |
| BGP route flaps/next-hop changes | Route leak, upstream failure, config change | RIB/FIB, change logs, provider notice |
| Interface packet loss/choke | DDoS, capacity, NIC/optic/hardware failure | Interface counters, traffic composition, physical health |
| Newly broadened firewall rule | Misconfiguration or malicious change | Cloud audit, actor, approval, policy diff |
| Sudden absence of telemetry | Sensor outage/tampering or network failure | Heartbeat, pipeline health, separate signal |

### 5.2. Detection rules differ from root causes

For example, a `high DNS NXDOMAIN rate` may result from:

- A malware domain generation algorithm (DGA).
- A misconfigured service retrying bad queries.
- Missing split-horizon DNS records after a change.
- New telemetry/agents generating test names.
- An upstream resolver incident.

**An alert only suggests an investigative lead**, not a conclusion. Separate **observation**, **hypothesis**, **supporting evidence**, and **contradicting evidence**.

## 6. Phase 2 — Triage and declaration

Triage determines **whether an incident should be declared**, response priority, ownership, what is known, and what remains unknown.

### 6.1. Initial incident record

~~~yaml
# Example ticket record data; not a SIEM vendor schema.
incidentId: "NET-IR-EXAMPLE-001"
title: "Elevated API latency and unusual new outbound connections"
firstObservedUtc: "2026-11-28T03:15:00Z"
declaredUtc: "2026-11-28T03:25:00Z"
classification: "suspected-security-incident"
severity: "SEV2-provisional"
confidence: "medium"
affectedAssets:
  - "orders-api (lab inventory ID)"
  - "egress gateway (lab inventory ID)"
customerImpact: "Under verification"
incidentCommander: "assigned-by-oncall-roster"
technicalLead: "assigned-by-incident-commander"
evidenceCustodian: "assigned-by-security-team"
communicationsOwner: "assigned-by-incident-commander"
currentDecision: "investigate-and-protect-availability"
nextReviewUtc: "2026-11-28T03:40:00Z"
~~~

This is an **illustrative template**, not a real incident. The SEV2 rating is an example only; **the severity scale must be defined by the organization**.

### 6.2. Severity, impact, and confidence are three distinct axes

| Axis | Question | Example |
|---|---|---|
| **Severity / priority** | How fast and at what level to respond/escalate? | Payment system unavailable → high priority |
| **Impact / scope** | How many users, hosts, subnets, regions, tenants, and what data? | 1 namespace differs from an entire cloud account |
| **Confidence** | How strongly does evidence support the hypothesis? | A single IDS alert differs from correlated EDR + flow + audit |

SEV1 may be necessary **even when initial confidence is low** if a critical service is severely disrupted. Conversely, a high-confidence alert about approved scanning in a lab may not be a serious incident.

### 6.3. Questions for the first 15 minutes (guidance, not a mandatory deadline)

1. Which services are **currently failing SLOs** or affecting safety?
2. Are there signs of **active exfiltration or lateral spread**?
3. Which source reported first, at what time, and are clocks synchronized?
4. Were there any recent **changes/deployments/network maintenance**?
5. Which subnets/identities/hosts are **confirmed**, **suspected**, or **not yet assessed**?
6. Can a small, reversible action **reduce harm immediately**?
7. Who decides on containment and who holds execution privileges?
8. Will evidence collection expose PII/credentials or worsen the incident?
9. Do data/privacy/legal teams need immediate notification, or just logging of the possibility?
10. When is the next scheduled update?

### 6.4. Documenting uncertainty

A useful summary might state:

> **Observed:** new outbound TCP connections from API Pod A to an IP not listed in the dependency inventory. **Unverified:** whether this activity is C2 or telemetry from a new release. **Impact:** p95 latency elevated; no evidence of exfiltration yet. **Action:** block the specific destination egress path after review, collect flow/EDR/app logs; check business dependencies and rollback options.

Do not write "attacker stole data" when you only know there were connections to an unfamiliar IP. Equally, do not delay all containment due to uncertainty when propagation risk is high; document the **rationale and uncertainty**.

## 7. Phase 2 expanded — Scoping and hypothesis analysis

An incident typically involves **competing hypotheses**. For example, Orders API losing database connectivity:

| Hypothesis | Supporting evidence | Contradicting / required evidence |
|---|---|---|
| Recent firewall policy change blocked TCP/5432 | Rule diff, denies at the same timestamp | DB firewall shows no denies, SYN/ACK reaches target |
| DNS returns wrong IP | NXDOMAIN, altered DNS answer | Resolver/app still resolves the correct Pod/DB endpoint |
| Route/NAT error | Asymmetric paths, NAT exhaustion, route flaps | Bidirectional packets flow stably |
| TLS certificate/trust error | Handshake alerts, certificate expiry | TCP and TLS handshakes succeed |
| DB overloaded | Connection pool exhaustion, queueing | DB healthy, connections from a control source succeed |
| Compromised workload | Unusual process, identity misuse, unknown egress | Change ticket confirms legitimate new client |
| DDoS or external load spike | Ingress rate increase, edge drops | Traffic remains normal at app edge |

### 7.1. Evidence graph

~~~mermaid
flowchart TD
    ALERT["Alert: API timeouts"] --> H1["H1: network policy change"]
    ALERT --> H2["H2: DNS / routing error"]
    ALERT --> H3["H3: malicious outbound traffic"]
    LOG["Firewall & cloud audit logs"] --> H1
    DNS["Resolver logs & answer timeline"] --> H2
    EDR["Endpoint/process + CNI flow verdict"] --> H3
    H1 --> TEST["Test controlled hypothesis"]
    H2 --> TEST
    H3 --> TEST
    TEST --> DEC["Scoped containment / fix decision"]
~~~

**A single log cannot represent the entire network.** You must know what each sensor sees and cannot see. For example, DNS resolver logs miss DoH sent directly to a public endpoint; PCAP on a node NIC may only see VXLAN outer UDP; a firewall behind SNAT may not know the original source Pod.

### 7.2. Building a minimal timeline

Record:

~~~text
T-20m: change approved for cloud route table
T-10m: DNS error rate rises in one region
T0:    customer-facing request errors breach SLO
T+3m:  SOC receives network anomaly alert
T+7m:  NOC confirms a route deviates from expected topology
T+10m: IC opens incident and assigns owners
T+14m: reversible mitigation, health verification

Hypothetical illustration, not standard timings.
Each event requires evidence source, timestamp, and uncertainty.
~~~

Do not calculate "Time to Detect" from when the attacker **actually started** if that timestamp has not been established; report **first known activity**, **first alert**, and **detection/acknowledgement time** separately.

## 8. Coordination and communication during analysis

During an active incident, inconsistent information causes operational errors just like a network misconfiguration.

### 8.1. Communication channels and update cadence

- Maintain a single **incident channel/ticket** with an incident ID and clear ownership.
- Separate **technical working notes** from **stakeholder status updates**.
- Record who is modifying firewalls/routers/DNS/IAM, when, the change ID, and rollback conditions.
- Set the **next update time** based on severity; do not turn illustrative intervals into universal SLAs.
- Designate an approver for customer/partner notifications and privacy/legal content where applicable.
- Keep a running summary of **facts, impact, current mitigation, next decision, and uncertainties**.

### 8.2. Short status update template

~~~text
Incident: NET-IR-EXAMPLE-001
Status: Investigating / Mitigating
User impact: High API request timeouts in region A
Confirmed: TLS gateway healthy; egress flows from API to DB changed
Not yet confirmed: route change vs malicious activity
Mitigation: network route rollback under peer review
Risk: rollback may affect backup traffic
Next update: on cadence confirmed by IC
Evidence owner: SOC analyst; change owner: NOC lead
~~~

Do not post raw tokens, passwords, private keys, sensitive management addresses, or full PCAPs into channels accessible to people who do not need to see them.

## 9. Evidence collection: sufficient evidence, proper authorization, and right timing

Network incident investigations combine **metadata, logs, config state, identity state, and—when needed—packet captures**. Prioritize the least intrusive collection methods that still answer the question.

### 9.1. Evidence priority by investigative question

| Question | Primary sources | When to supplement |
|---|---|---|
| Who changed a firewall/route? | Cloud/network audit, versioned IaC diff, change ticket | Config snapshot, approval & actor review |
| Were packets blocked at a network boundary? | Firewall/SG/CNI flow verdict, interface counters | Bounded PCAP before/after boundary |
| Which target did DNS return during the error? | Resolver query/answer logs, authoritative config | Scoped DNS PCAP if logs are missing |
| Which user logged into VPN/ZTNA? | IdP, VPN/ZTNA session logs, MFA/PEP decision | Host/device logs if session hijack suspected |
| Did data leave the system? | Proxy/egress logs, app/DB audit, DLP events | Approved PCAP with evidence privacy controls |
| At which hop did TLS fail? | Proxy/app TLS logs, certificate metadata | Short bounded handshake capture if needed |
| Is there lateral movement? | EDR process/network context, east–west flows, identity logs | Host forensics and selected network capture |
| Where is DDoS coming from, and what is the impact? | Edge/WAF/LB traffic counters, provider logs, app SLO | Approved flow sampling/PCAP headers at edge |

**Do not treat packet capture as the "absolute source of truth."** A PCAP at one vantage point may miss the return path, pre/post-NAT addresses, overlay inner packets, or packets dropped at the sensor; TLS payloads may be encrypted.

### 9.2. Evidence matrix

~~~yaml
# Internal tracking template for an evidence item, not a legal schema.
evidenceId: "NET-IR-EXAMPLE-001-E07"
incidentId: "NET-IR-EXAMPLE-001"
source: "cloud-firewall-audit"
sourceOwner: "network-platform"
observedTimeUtc: "2026-11-28T03:17:12Z"
collectedTimeUtc: "2026-11-28T03:31:02Z"
collector: "authorized-analyst-id"
collectionMethod: "approved-read-only-export"
originalFormat: "JSON"
storageLocation: "restricted-evidence-vault"
integrityDigest: "SHA-256 recorded in evidence register"
timeOffsetKnown: "documented-separately"
sensitivity: "internal-confidential"
scopeCaveat: "logs only this firewall resource; not all network paths"
custodian: "security-ir-lead"
~~~

Illustrative data only. A real digest must contain the **hash computed from the original raw bytes**; the string `"SHA-256 recorded..."` is not a verifiable hash.

### 9.3. Chain of custody and data protection

- Record **who collected it, from where, when, how**, and which tool/version was used.
- Keep **original files immutable per policy**, performing analysis on controlled working copies.
- Generate a **cryptographic digest** for each hashable artifact and verify it on handoff.
- Use an evidence repository with RBAC, encryption, retention, and access auditing.
- For logs subject to rolling retention, prioritize **approved exports** before overwrite.
- Separate **observed facts** from **interpretation** in reports.
- When a legal hold is in place, do not delete logs/PCAPs or alter retention periods.

**Do not arbitrarily copy someone else's disk, memory, network payloads, or account credentials** merely because an alert fired; sensitive collection requires specific scope and authority, and may require legal/privacy team involvement.

### 9.4. Packet capture in IR: know the limits and blind spots

A short PCAP can help identify SYN/SYN-ACK, RST, TCP retransmissions, ICMP Packet Too Big, DNS resolution, or TLS handshake metadata.

However:

- A `tcp port 443` filter misses DNS/ICMP/UDP QUIC.
- A `src host client and tcp dst port 443` filter can drop the **entire return direction**.
- A small snaplen **does not guarantee removal of personal data**, while too short a snaplen truncates headers.
- NAT, VLANs, IPv6, VXLAN/Geneve, IPsec, NIC offload, and SPAN drops can alter how packets appear on the wire.
- Full payloads can contain bearer tokens, user content, and unencrypted protocol secrets.
- An "empty PCAP" does not prove absence of traffic.

Every live capture must have **authorization, interface/vantage point, filter, time/count/file-size caps, disk quota, storage ACLs, and a deletion plan**. In many scenarios, flow/EDR/app logs are safer and sufficient as evidence.

### 9.5. Read-only commands to record current state

The following commands should only be run **on authorized systems/labs** using granted privileges. They **do not modify firewall/route/Kubernetes policies**. Output containing IPs, processes, or users/namespaces may still be sensitive; do not post it verbatim in public channels.

~~~bash
# Linux: read addresses, routes, and network interfaces.
ip -br address
ip -4 route show
ip -6 route show
ip -s link show

# Read sockets, TCP states, and processes if sufficiently privileged.
ss -tan

# View DNS information provided by systemd-resolved, if present.
resolvectl status

# Observe NTP/time sync state if the host has timedatectl.
timedatectl status
~~~

In Windows PowerShell:

~~~powershell
# Read-only inspection of network configuration and active connections.
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-NetTCPConnection | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-Date -Format o
~~~

In Kubernetes:

~~~bash
# Ensure you are inspecting the right cluster and namespace.
kubectl config current-context
kubectl get pods -n orders -o wide
kubectl get services -n orders
kubectl get endpointslices -n orders
kubectl get networkpolicy -n orders

# Read-only inspection of labels/placement and recent state changes.
kubectl get pods -n orders --show-labels
kubectl get events -n orders --sort-by=.lastTimestamp
~~~

**Read commands do not prove a system is secure**; `kube-apiserver` showing a NetworkPolicy does not guarantee the CNI enforces it on the datapath. Likewise, do not invoke `kubectl debug`, `pods/exec`, privileged containers, or modify routes just to gather logs without approval.

### 9.6. Why not print secrets to debug?

During network access investigations, certificate status, issuer, expiry, or auth deny reasons may be all that is needed. Avoid:

- Exporting plaintext VPN credentials, IdP tokens, Kubernetes Secrets, or TLS private keys into tickets.
- Dumping HTTP Authorization headers/cookies across all traffic.
- Capturing production application memory without clear incident authority.
- Using `curl -k`, `--insecure`, or disabling certificate verification to "prove connectivity."

If forensic secret inspection is required, follow a dedicated process with scoped access, custody, and restricted audience; exclude raw values from general explanatory reports.

## 10. Containment decisions: reducing harm without causing a bigger incident

**Containment** means actions that **limit an attack's ability to spread or reduce ongoing impact** even before the root cause is fully resolved.

Examples:

- Isolating a suspected compromised endpoint from the production network while preserving an approved forensic/management channel.
- Blocking a **suspicious egress flow** by specific destination IP/port/protocol and source.
- Limiting lateral movement via segmentation, CNI NetworkPolicy, or narrow firewall rules.
- Revoking a VPN/ZTNA session or service account credential suspected of abuse.
- Enabling DDoS mitigation/rate limiting or routing traffic through a contracted scrubbing service.
- Pausing a misconfigured route/peering and reverting to a known-good config version.
- Disabling a compromised admin account in coordination with IAM when backed by appropriate evidence/process.

**Containment does not mean "pulling every cable."** Out-of-scope actions can sever DNS, identity, payments, backups, essential egress, or the IR team's own recovery path.

### 10.1. Action selection matrix

| Subject / condition | Candidate actions | Side-effect risk | Rollback criteria |
|---|---|---|---|
| One laptop suspected of malware | EDR network isolation; keep only required management | Cuts telemetry/forensics if misconfigured | Clean host, rotated identity, owner confirmation |
| One source IP generating bad traffic | Block/rate-limit at edge if evidenced | NAT/shared IP may block legitimate users | Traffic analysis and impact check |
| One suspected C2 destination | Egress deny from specific workload | Shared CDN/IP may host legitimate services | Dependency verification and remediation |
| DDoS against public endpoint | WAF rules, CDN/rate limit, scrubbing | False positives, breaks API clients | Edge traffic/SLO returns to normal |
| Lateral movement within a subnet | Host/tag/port microsegmentation | Disrupts discovery/backup/admin | Positive business flows pass and negative tests still deny |
| Overly broad firewall rule | Rollback rule/ACL to approved version | May affect recent deployment | Peer review, health probes, audit |
| VPN/ZTNA session compromise | Revoke session and credential; step-up if needed | Legitimate user interrupted | Clean credential, access policy tested |
| Newly exposed cloud public endpoint | Restrict ingress/SG and origin, remediate IAM change | Cuts monitoring or partner integration | Service owner confirms and exposure test passes |
| Compromised Kubernetes Pod | Quarantine network flows/scale control per runbook | Pod reschedule, loss of volatile evidence | Clean image/secrets and new-flow tests |
| Suspected route hijack/leak | Provider/network escalation, route policy rollback | Traffic blackhole or route flap | Measured routing convergence and sign-off |

**These are options**, not immediate commands. Every containment action must align with authority, the specific system, and business/safety risks.

### 10.2. Containment impact escalation

~~~mermaid
flowchart TD
    ALERT["Threat/impact ongoing"] --> URG{"High risk of data loss or spread?"}
    URG -->|"Yes"| FAST["Emergency isolation under delegated authority"]
    URG -->|"Uncertain"| SELECT["Collect limited evidence + approve scoped control"]
    FAST --> CHECK["Verify blast radius and monitoring"]
    SELECT --> CHECK
    CHECK --> GOOD{"Risk reduced while critical flows work?"}
    GOOD -->|"No"| ROLL["Controlled rollback/adjust and escalate"]
    GOOD -->|"Yes"| STABLE["Maintain containment with TTL/owner"]
    STABLE --> ROOT["Investigate and remediate root cause"]
    ROLL --> SELECT
~~~

In situations threatening human safety or control of critical infrastructure, follow the **safety runbook and delegated incident authority**; immediate containment may be necessary before full evidence collection. Conversely, shutting down a host destroys volatile state; if time and safety permit, the forensic owner should decide between **collect-before-isolate** and **isolate-first**.

### 10.3. Choosing deny scope: do not look only at IPs

- A public IP may be a **shared egress NAT** for many customers or a CDN host.
- A source IP observed **post-SNAT** may represent multiple Pods or tenants.
- IPv6/alternate DNS records can create paths distinct from IPv4.
- Blocking an FQDN via DNS alone may not stop direct IP/DoH/custom resolvers.
- A new deny may be overridden by **another allow policy** depending on firewall/CNI semantics.
- In standard Kubernetes NetworkPolicy, policies are **additive allow**; there is no standard explicit deny comparable to priority-ordered ACLs.
- When a service mesh is involved, evaluate proxy/waypoint/egress gateways and workload identity to avoid blocking the wrong channel.

Better practice is to specify: **source identity/workload, destination, protocol/port, enforcement point, lifetime, owner, expected denies, and business flows to preserve**.

### 10.4. Emergency change record

~~~yaml
# Template for change approval/tracking, NOT a cloud firewall schema.
changeId: "NET-IR-EXAMPLE-001-C03"
incidentId: "NET-IR-EXAMPLE-001"
reason: "Suspected unauthorized egress from one API workload"
control: "temporarily-deny-specified-egress-flow"
scope:
  source: "orders-api-workload-identity"
  destination: "approved-investigation-indicator"
  protocol: "TCP"
  port: 443
owner: "network-incident-lead"
approver: "delegated-incident-commander"
rollbackArtifact: "versioned-policy-before-change"
expectedProtectedFlows:
  - "orders-api to database TCP/5432"
  - "orders-api to approved DNS resolver"
expiry: "reviewed-incident-temporary-window"
validation:
  positiveControl: "business critical flow stays healthy"
  negativeControl: "specific suspect egress flow is denied"
~~~

The values above are illustrative. **Do not copy this YAML into production**; before execution, translate it into the syntax of the actual firewall/CNI/provider and populate approved values.

### 10.5. A control can curb an attack yet blind visibility

For example, isolating a host from all networks may stop exfiltration, but it also cuts EDR telemetry, forensic transfers, time sync, and remote investigation access. The IR team needs a pre-designed **quarantine zone** or out-of-band channel; never arbitrarily reopen Internet access for a host simply because collecting logs is inconvenient.

## 11. Phase 3 — Eradication: removing root causes and footholds

After reducing impact, the response team must identify and address the **root cause or enabling conditions**:

| Root cause / contributor | Eradication to consider | Verification evidence |
|---|---|---|
| Exposed credential/session | Revoke tokens, rotate keys, lock compromised account, review permissions | Identity/session logs, controlled reauth tests |
| Server or container infected with malware | Forensic review, rebuild from trusted image, patch vulnerability, rotate secrets | EDR, image integrity, clean deployment evidence |
| Misconfigured firewall/ACL | Fix IaC/rule with peer review, close public exposure or broad allow | Effective rule, negative/positive network tests |
| Unauthorized DNS modification | Restore authoritative records/config, fix update permissions, check resolver caches | DNS answers from multiple vantage points, audit diff |
| Incorrect BGP/route policy | Rollback route/filter, coordinate with upstream/provider | RIB/FIB convergence, BGP monitoring, service reachability |
| Overly broad VPN/remote access | Restrict groups/routes, check MFA/device posture | VPN session/can-i-access tests and ACL evidence |
| Missing App/API authorization | Fix code, enforce object/tenant AuthZ, check affected data | App tests, audit trail, and data access report |
| Cloud/Kubernetes policy drift | Restore desired state, fix IaC/control-plane permissions, audit actor | Versioned policy, control-plane audit, flow verdict |
| Unpatched edge appliance | Vendor-guided patch/replacement and compromise review | Firmware/integrity evidence, post-patch tests |
| Ongoing DDoS | Mitigation scaling/scrubbing, origin protection, and tuning | Edge telemetry, protected service SLO |

**Temporary containment is not eradication.** Blocking a suspected C2 IP does not eliminate a malicious process still running on the host; removing a malware binary may not address credentials the attacker already stole; rolling back a firewall rule may not fix the underlying permission escalation.

### 11.1. Root cause and contributing factors

A thorough analysis separates:

- **Direct technical cause:** e.g., a new route table sent backend traffic down the wrong path.
- **Trigger:** the deploy/maintenance/compromise event that led to manifestation.
- **Contributing factors:** missing policy review, telemetry blind to IPv6, overly long credential TTLs.
- **Detection gap:** earlier warnings existed but were not routed to the right on-call team.
- **Recovery gap:** stale backup configs, missing canary, runbook lacking rollback steps.

Do not force every incident into a single cause; complex incidents are usually a **chain of factors**, and process/systemic factors matter just as much.

### 11.2. Deciding between rebuild and "clean in place"

For a host with high-confidence compromise, do not assume **deleting one process makes it safe for immediate reuse**. You may need to:

1. Assess trustworthiness of the OS/runtime, credential stores, and filesystem.
2. Preserve required evidence per procedure before rebuilding.
3. Reprovision from trusted sources, ensuring image/version/config integrity.
4. Rotate potentially exposed credentials and close the initial attack vector.
5. Test new network reachability/AuthZ before returning to production.

Rebuilding does not by itself prove there was no data loss or credential replay elsewhere. Scope all systems that the compromised account or host could access.

## 12. Phase 4 — Recovery: restoring services and verifying security

**Recovery** returns services to an approved operational state **without reopening the vulnerability**.

### 12.1. Two sets of criteria must be met simultaneously

| Category | Illustrative criteria |
|---|---|
| **Business/SRE** | HTTP success, p95/p99 latency, error budget, throughput, data correctness, queue backlog |
| **Network** | Valid reachability, accurate routing/DNS, effective firewall/CNI policies, normal drops |
| **Identity** | Compromised sessions revoked; legitimate accounts access properly; MFA/PKI working |
| **Security** | Indicators no longer active, unauthorized sources still denied, forensic evidence preserved |
| **Data** | DB consistency/restore checks, data access impact assessed, no unverified claims of zero exfiltration |
| **Operations** | Rollback path, enhanced monitoring, clear on-call owner, and incident command |

A load balancer reporting healthy backends is insufficient if all traffic is blocked at DNS or auth; a `curl 200` from an admin workstation does not prove other tenants or regions work.

### 12.2. Phased recovery

~~~mermaid
flowchart TD
    FIX["Root cause / foothold remediated"] --> PRECHECK["Verify clean config, identity, evidence retained"]
    PRECHECK --> CANARY["Canary: one workload / region / client cohort"]
    CANARY --> TEST{"Business positive + security negative tests PASS?"}
    TEST -->|"No"| BACK["Stop rollout, reassess / rollback / contain"]
    TEST -->|"Yes"| RAMP["Expand by region / tier"]
    RAMP --> MON["Enhanced monitoring + session/flow audits"]
    MON --> EXIT{"Exit criteria and owner sign-off?"}
    EXIT -->|"Not yet"| TEST
    EXIT -->|"Met"| POST["Transition to post-incident follow-up"]
~~~

### 12.3. Positive and negative tests are equally important

For example, after containing lateral movement:

- **Positive:** Orders API still connects to DB TCP/5432 via the authorized path/identity.
- **Negative:** Pods outside the trusted group **cannot** connect to DB/5432.
- **Positive:** DNS resolution via the approved resolver works.
- **Negative:** Direct public origin access or egress to indicators is blocked.
- **Positive:** Valid accounts log into VPN/ZTNA to reach authorized apps.
- **Negative:** Revoked accounts cannot establish or retain policy-violating sessions.

A failing test needs a **control check**: if the DB is down, a timeout from an unauthorized Pod does not prove the firewall blocked it. Look for **verdicts and evidence at the enforcement point**, rather than inferring solely from the response.

### 12.4. How to wind down temporary mitigations

Do not leave emergency rules in place indefinitely:

1. Identify the **owner, expiry, and rationale** for each exception/quarantine.
2. Decide whether it should transition into a **permanent baseline policy** or be rolled back.
3. Test **normal traffic and traffic that must be denied** before and after removal.
4. Record the effective policy/config version and post-change monitoring window.
5. Review any changed routes/DNS/SG/ACLs left behind by the incident.

Declare "resolved" only when incident command signs off on **service health, risk level, and monitoring**; this document does not impose a fixed timeframe on behalf of the organization.

## 13. Phase 5 — Lessons learned and continuous improvement

A post-incident review is not just a story of "who did what"; it is a method to pinpoint **where systems/controls failed or lacked observability**.

### 13.1. Contents of a post-incident review

- **Executive summary:** impact, duration, severity, and whether data/security compromise occurred.
- **Timeline:** event time, detect time, declare time, contain time, recovery time, and uncertainty.
- **Evidence:** data sources, confidence, gaps, and artifacts retained per retention policy.
- **What worked:** signals and containment that limited harm.
- **What didn't:** alert noise, missing owners, change control gaps, inaccurate runbooks, uninventoried network paths.
- **Root cause/contributing factors:** technical and process analysis without blaming individuals.
- **Security/privacy assessment:** affected data/tenants, reporting per legal/privacy policy.
- **Corrective actions:** owner, deadline, test, acceptance criteria, and verification method.
- **Follow-up metrics:** detection quality, time-to-contain, recurrence, and rule effectiveness.

### 13.2. Action items must be verifiable

| Overly vague action item | Verifiable action item |
|---|---|
| "Increase monitoring" | Add an alert when a cloud SG opens public ingress to prod DB; run negative test and route to on-call |
| "Fix firewall" | Version-control the API→DB allow rule, remove broad CIDR, test from trusted and untrusted sources |
| "Improve response" | Rehearse containment + rollback in staging and update owner/approval |
| "Reduce detection time" | Measure first known suspicious activity → detection → acknowledgement, then tune signal |
| "Protect evidence" | Enable restricted encrypted evidence vault, download auditing, and automated retention |

**Closing an incident** does not mean **closing all corrective actions**. Long-term items need assigned owners tracking them until validation passes.

### 13.3. Do not turn postmortems into individual blame

A config change may be the trigger, but how did it reach production? Was peer review, safe rollout, a topology diagram, canary testing, policy testing, dependency inventory, or monitoring missing? Focus on **preventive and response mechanisms**; address specific accountability through organizational procedures rather than speculating without evidence.

## 14. Note on "lifecycle": branching by urgency

You do not always follow a rigid sequence of "collect every piece of evidence before blocking." A sound decision flow branches:

~~~mermaid
flowchart TD
    OBS["Anomalous event"] --> TRI{"Impact / active threat / safety?"}
    TRI -->|"Urgent risk"| CON["Contain within delegated authority"]
    TRI -->|"Needs verification"| ANA["Low-impact evidence collection + triage"]
    ANA --> DEC{"Sufficient signs to declare incident?"}
    DEC -->|"No"| CLOSE["Log event / monitor / tune detector"]
    DEC -->|"Yes"| CON
    CON --> ANA2["Expand investigation and preserve evidence"]
    ANA2 --> ROOT["Fix root cause/credentials/config"]
    ROOT --> REC["Canary recovery + security tests"]
    REC --> REV{"Recurrence / new paths?"}
    REV -->|"Yes"| CON
    REV -->|"No"| LES["Lessons learned, actions, exercises"]
    LES --> PRE["Improve readiness"]
~~~

If human safety or OT operational safety is the deciding factor, coordinate with **safety engineering and incident authority** before taking network actions; containment that removes control capabilities can cause worse consequences than the suspected flow.

## 15. Playbook A — DDoS or traffic surge at the public edge

### 15.1. Scenario

API SLO drops, load balancer CPU and ingress request rates climb, and legitimate calls begin timing out. Many source IPs are present and certain HTTP paths are hit at high frequency.

### 15.2. What must be verified

1. **Availability:** actual user impact, which regions/tenants, backend SLO, and bandwidth limits.
2. **Traffic composition:** L3/L4 packets, SYN/UDP, L7 HTTP requests, source networks, ASNs/regions, cache misses, and API paths.
3. **Legitimacy:** is there a marketing campaign/flash crowd, mobile client release, or retry storm?
4. **Edge & origin:** are CDN/WAF/load balancers absorbing traffic, and **is the origin being bypassed**?
5. **Current controls:** are rate limiting/WAF/scrubbing/challenges/blocklists functioning properly?
6. **Telemetry:** counters, packet loss, request latencies, WAF decisions, and backend response rates.

### 15.3. Scoped containment

- Activate pre-designed **DDoS mitigation/scrubbing services** or follow provider procedures.
- Tune WAF/rate limits for specific endpoints/request groups when justified; avoid blocking entire ASNs/regions without analysis.
- Protect origins so they accept traffic only from authorized edges, especially if attackers can hit origin IPs directly.
- Curb retry amplification between gateway and backend; check client retries and idempotency.
- If scaling is needed, verify backend/DB limits rather than scaling only the edge and overwhelming downstream systems.

**Do not conclude DDoS solely from high request counts.** A legitimate surge may require capacity scaling rather than blocking customers.

### 15.4. Recovery and evidence

- Compare request success/latency and response errors before and after mitigation.
- Negative test: traffic matching the simulated signature is blocked in lab/approved test paths.
- Positive test: real users from key regions continue to succeed.
- Track mitigation expiry and avoid letting an emergency rule cause long-term false positives.

## 16. Playbook B — Suspected lateral movement between segments

### 16.1. Scenario

EDR reports a workstation making unusual connections to multiple internal servers over SMB/RDP/SSH. IDS flags scan-like behavior; NOC observes rising east–west flows.

### 16.2. Scoping

Gather evidence:

| Source | Questions |
|---|---|
| EDR host/network | Which process/user initiated connections; are there other signs of compromise? |
| Firewall/CNI flow | Source/destination identities, protocol/port, allow/deny, and timestamps |
| IdP/VPN/AD/auth logs | Are there failed/successful logins, privilege changes, or token reuse? |
| Asset inventory | Which targets are critical management/backup/identity servers? |
| Change/scheduled scans | Is there approved vulnerability scanning or asset discovery? |

Do not assume every TCP/445 or SSH connection is lateral movement; backups, domain administration, and software distribution generate similar traffic. Analyze **process, identity, authorization, and timing**.

### 16.3. Containment

- Isolate the **suspected source host** via EDR/quarantine network under granted authority, keeping an investigation channel.
- Revoke/restrict suspected compromised accounts and sessions per the IAM runbook.
- Narrow east–west ACLs by **source/destination/identity/protocol**.
- Protect sensitive systems such as domain controllers, backup controllers, key stores, and the management plane.
- Do not impose a VLAN-wide deny-all without evaluating DNS, monitoring, backups, OT/safety, and break-glass dependencies.

### 16.4. Eradication and recovery

- Verify host compromise, rebuild/patch as needed, and rotate credentials.
- Review group memberships, RDP/SMB/SSH administration policies, and stale allow rules.
- Return the host to the network via canary and verify **trusted flows work / untrusted flows are blocked**.
- Monitor for re-emergence of new east–west flows over an appropriate post-incident observation window.

## 17. Playbook C — DNS anomalies, resolver outage, or DNS abuse

### 17.1. Scenario

An application fails to resolve internal domains, or DNS request rates spike with many queries containing long, unusual labels.

**There are at least three competing cause categories**:

1. DNS infrastructure failure: authoritative servers, forwarders, caches, split DNS, incorrect records/TTLs/changes.
2. Application or service discovery misconfiguration: retry loops, broken search domains, bad deployments.
3. Malicious activity: DNS tunneling, domain generation, resolver abuse, or poisoning.

### 17.2. Useful evidence

- Resolver response codes: NOERROR, NXDOMAIN, SERVFAIL, timeout.
- Client source identity, query volume, names/types, resolver path, and TTL.
- DNSSEC validation status where deployed and properly logged.
- Queries from DNS-over-HTTPS/TLS clients may **not appear on UDP/53 resolvers**.
- Application DNS caches/OS stub resolvers, NodeLocal DNSCache, split-horizon, and IPv6 AAAA.
- Recent changes: DNS zones, delegations, resolver configs, cloud DNS forwarding, NetworkPolicy egress.

### 17.3. Mitigation by cause

| Cause | Candidate solutions | Pitfalls to watch for |
|---|---|---|
| Incorrect DNS zone/record | Rollback authoritative record/TTL upon approval | Stale cached TTLs, application resolver cache |
| Overloaded resolver | Architectural failover/scaling | Failing over to an untrusted resolver |
| Pod missing DNS egress | Fix allow rules for exact CoreDNS/NodeLocal path | Do not open `egress: - {}` namespace-wide |
| Suspicious resolver abuse | Rate controls, isolate source, policy-driven sinkhole | Blocking legitimate domains or destroying evidence |
| App-driven NXDOMAIN storm | Fix client config/retry behavior | Do not treat as C2 without evidence |

**DNS sinkholing** can aid containment/telemetry in approved environments, but risks altering semantics, alerting malware/legitimate apps to switch paths, or disrupting shared names. Never apply it arbitrarily to public DNS or third-party domains.

## 18. Playbook D — Firewall, route, VPN, or certificate change causing outage

### 18.1. Scenario

Immediately after modifying a security group or route table, an API fails intermittently; a group of VPN users cannot reach an admin application. This could be an availability issue from a policy change, or an unauthorized action intended to open or block connectivity.

### 18.2. Minimum steps

1. Verify the change request, actor, approved scope, and **before/after versions**.
2. Inspect **effective policy** across all layers: edge firewall, cloud SG, host firewall, CNI, VPN, and app proxy.
3. Compare paths from both directions: pre/post-NAT source/destination, IPv4/IPv6, TLS identity, DNS resolution.
4. Use a positive control from an allowed source and a negative control from a disallowed source.
5. For route issues, inspect RIB/FIB state, next hops, asymmetric paths, and provider/upstream maintenance.
6. For certificate issues, examine issuer/chain/SAN/SNI/expiry, clock skew, and trust bundle rotation.
7. Rollback only the **confirmed related change** after peer review or emergency authority.

### 18.3. Guardrails during rollback

If a new firewall rule accidentally blocks the API, rollback can restore service quickly, but do not roll back to an old rule that allowed **any Internet source into the database** if that configuration was insecure. Instead, consider a tested narrow rule or a restoration plan approved with the security owner.

**Availability and security can conflict during critical minutes.** Document the decision/rationale and verify both sides; do not treat "HTTP 200 returned" as the sole condition to close the incident.

## 19. Playbook E — Cloud/Kubernetes network incident

### 19.1. Scenario

Pods in the `orders` namespace can connect from one node but fail from another node after a CNI upgrade. Meanwhile, cloud VPC flow logs show unexpected direct connections to a Pod/NodePort.

### 19.2. Layers to distinguish

| Layer | Questions |
|---|---|
| Cloud route / SG / NACL | Are paths between subnets/zones and public/private endpoints correct? |
| Node/host | Are the kernel, hostNetwork, kubelet/CRI, iptables/nftables or eBPF datapath healthy? |
| CNI | Are NetworkPolicy ingress/egress enforced and free of drift? |
| Kubernetes Service | Are ClusterIP/EndpointSlice selectors and kube-proxy/eBPF service routing correct? |
| DNS | Are CoreDNS, NodeLocal DNSCache, and service name resolution working properly? |
| Workload | What do Pod readiness, ports, mTLS/sidecars/waypoints, and app logs show? |
| IAM/control plane | Who modified deployments, labels, NetworkPolicies, or SG/routing per audit logs? |

### 19.3. Common traps

- A `default-deny` NetworkPolicy does not automatically protect all **hostNetwork/node traffic**.
- Kubernetes policies **additively accumulate allows**; adding a default-deny does not erase broad allows from another policy.
- `namespaceSelector` and `podSelector` placed in **two separate peer list items** act as an OR, potentially widening scope.
- Traffic to a Service VIP may undergo DNAT/SNAT different from Pod IPs.
- Ambient/sidecar meshes add proxy/tunnel ports and alter capture paths.
- IPv6 or secondary interfaces may require separate enforcement.
- A CNI engine that does not support NetworkPolicy may still let the Kubernetes API **accept the manifest**.

### 19.4. Appropriate containment

- Restrict by **workload identity/labels and namespace** when properly supported by the CNI.
- Isolate the source Pod/host using designed controls; avoid deleting the Pod immediately if volatile evidence must be preserved and no plan exists.
- Check **immutable deployments/Images/SBOM/CI actors** rather than treating a Pod restart as clean remediation.
- If the failure began with a network policy/config rollout, roll back by version with tests and health checks.
- Separate **cloud SGs/firewalls** from **NetworkPolicies** and **application AuthZ**; do not rely on one layer to cover another.

## 20. Playbook F — Suspected data exfiltration over network egress

### 20.1. Scenario

A service account or Pod begins sending large byte volumes to a public endpoint not listed in the dependency inventory. Alerts may come from proxy logs, VPC flow logs, DLP, DNS/EDR, or application export logs.

**Do not infer exfiltration solely from egress volume.** Backups, software updates, telemetry, object storage replication, and CDN transfers can also generate large traffic volumes.

### 20.2. Investigation questions

1. Which **source identity and process** originated the traffic, and is there a valid change ticket?
2. Is the destination IP/FQDN a shared CDN, cloud object store, or registered service?
3. Is there evidence of **data objects being read/exported** in application/DB/storage logs?
4. Is the channel HTTPS/TLS, VPN, DNS, SFTP, or custom? Which logs actually inspect content?
5. When did traffic start, what are total bytes per source/dest, and has it stopped?
6. What permissions does the user/service account hold, and are credentials/sessions compromised?
7. What data classifications and privacy/legal response obligations apply?

### 20.3. Containment and evidence management

- Narrow outbound access by source identity/destination/protocol after reviewing business dependencies.
- Revoke/rotate credentials showing signs of abuse, coordinating with application/DB/IdP owners as needed.
- Use **flow/proxy/application/DB/DLP logs** as primary sources before requesting raw encrypted/cleartext packet payloads.
- Monitor alternate endpoints/egress paths after blocking, without expanding surveillance beyond scope.
- Classify certainty accurately: **suspected egress**, **confirmed unauthorized access**, **confirmed data transfer**, and **confirmed exposure** are distinct states.

Do not declare "all data was stolen" simply from total outbound bytes; packet overhead, encryption, multiplexing, and application semantics make byte-to-data conversion error-prone.

## 21. Situations requiring provider or specialist engagement

| Situation | Teams involved | Information to prepare |
|---|---|---|
| DDoS exceeding edge capacity | ISP/CDN/scrubbing provider, NOC, SRE | Time window, destination, volume, ASNs, business impact |
| Suspected BGP route leak/hijack | Routing/ISP/cloud connectivity team | Prefix/AS-path, RIB snapshot, affected peers, timestamps |
| VPN/ZTNA compromise | IAM/identity platform, endpoint, SOC | User/device/session IDs, auth evidence, revocation scope |
| Cloud control-plane access misuse | Cloud security/IAM, provider support | Resource IDs, audit event IDs, actors/roles, changes |
| OT/ICS network incident | OT safety team, plant operations, specialized IR | Safety boundaries, approved change windows, critical protocols |
| Possible data breach | Legal/privacy/compliance, app/data owner | Known data sets, evidence confidence, affected individuals/tenants |
| Critical supply-chain / edge appliance | Vendor response, vulnerability management | Device versions, vendor advisories, indicators, rollback |

**Do not hand raw PCAPs, account credentials, or sensitive configurations to a third party** just because they are assisting in the investigation. Use approved channels and sharing permissions per contracts and procedures.

## 22. Threat model: 25 common Network IR pitfalls

| ID | Risk | Consequence | Prevention / evidence |
|---|---|---|---|
| IR01 | **No asset owner** | Nobody to approve containment | Inventory, on-call contacts, RACI |
| IR02 | **Stale network/topology maps** | Blocking a dependency or missing a bypass | Updated routes, diagrams, service maps |
| IR03 | **Treating one alert as compromise** | Wrong conclusions, self-inflicted outages | Corroboration, hypotheses/confidence |
| IR04 | **Delayed incident declaration** | Missing IC, missed escalation | Declaration criteria and on-call |
| IR05 | **Undefined scope** | Missed subnets/tenants/cloud regions | Evidence coverage matrix |
| IR06 | **Clock drift/ingest lag** | Skewed timeline, faulty RCA | Raw timestamps, normalized time, clock health |
| IR07 | **Single-point PCAP reliance** | Misinterpreting packet direction | Vantage-point coverage, flow controls |
| IR08 | **PCAP containing credentials/PII** | Secondary data breach | Approval, minimization, encrypted vault |
| IR09 | **Rotation overwriting evidence** | Loss of proof | Capture bounds, custody, and retention |
| IR10 | **Host powered off before volatile triage** | Loss of process/network state | Evidence-vs-safety decision log |
| IR11 | **Overly broad containment** | DNS/identity/payment/backup outage | Scope, positive controls, rollback |
| IR12 | **Blocking shared NAT/CDN IP** | Blocking legitimate customers | Identity-aware investigation, allowlist review |
| IR13 | **IPv4-only policy** | Attacker/flow uses IPv6 | Dual-stack controls/tests |
| IR14 | **Origin bypassing PEP/WAF** | Edge defenses bypassed | Direct-path negative tests |
| IR15 | **Misunderstanding NetworkPolicy union** | Another allow rule reopens traffic | Enumerate selecting policies |
| IR16 | **Blocking C2 IP without host remediation** | Foothold remains intact | Host rebuild/EDR, token rotation |
| IR17 | **JWT/credentials remain valid** | Attack continues after "disabling user" | Active session and token revoke tests |
| IR18 | **DDoS false positive** | Legitimate flash crowd blocked | Baseline and canary mitigation |
| IR19 | **Availability-only checks** | App up while policy/data remain dirty | Business + security recovery gates |
| IR20 | **Forgotten emergency bypass** | Persistent new attack surface | Expiring exceptions, owner review |
| IR21 | **Ambiguous roles** | Two teams make conflicting rule edits | IC, change owner, single timeline |
| IR22 | **Inaccurate data-impact assessment** | Premature or delayed notification | Legal/privacy process, verified data scope |
| IR23 | **Undetected log pipeline outage** | Ongoing attack with silent telemetry | Collector heartbeat/coverage alerts |
| IR24 | **Blaming individuals in RCA** | Control gaps remain unfixed | Contributing factors, measurable actions |
| IR25 | **Premature "resolved" declaration** | Recurrence / open attack path | Recovery gates + enhanced monitoring |

### 22.1. Prioritization by impact

There is no absolute ordering for every incident. When setting priorities, weigh **active harm**, critical service impact, blast radius, reversibility of containment, evidence reliability, and business/safety obligations. For example:

- A **DDoS knocking out emergency/OT access** may require prioritizing availability and safety.
- A **compromised cloud admin account** may require immediate revocation even if no service outage exists.
- A **minor DNS config error** may be low priority if production is unaffected, though change root cause still warrants review.

## 23. Lifecycle and runbook test matrix

These are **tabletop/lab or approved-environment scenarios**, not instructions to launch real attacks. Each test records the **expected decision, owner, evidence**, and expected impact.

| ID | Test scenario | Expected outcome | Evidence |
|---|---|---|---|
| P01 | Alert exceeds threshold, on-call receives | Incident/ticket created when criteria met | Alert, ticket, timestamps |
| N01 | Alert is approved maintenance | Not automatically treated as compromise | Change ticket and evidence |
| P02 | IC assigned upon declaration | Clear owner and update cadence | Incident log |
| N02 | Primary on-call unavailable | Escalates to backup contact | Escalation simulation |
| P03 | Flow from correct asset appears | Source/dest/port/time/owner present | Flow collector + asset inventory |
| N03 | Route undergoes NAT changing IP | Analyst identifies mapping | NAT tables/logs vs flow |
| N04 | IPv6 connection absent from IPv4 sensor | Coverage gap detected | IPv6 path test and log |
| P04 | Two time-synced log sources | Timeline aligns within acceptable skew | Time sync, event IDs |
| N05 | Sensor clock skewed | Analysis records raw and normalized time | Offset documentation |
| N06 | PCAP exhibits packet drops | Does not conclude "no packets" | Sensor counters and positive control |
| P05 | Evidence export protected | Hash, custodian, restricted vault | Evidence register |
| N07 | Unauthorized user attempts PCAP download | Denied | RBAC/access audit |
| P06 | Isolate suspected compromised source | Suspicious flow stops per control | Enforcement verdict and source state |
| N08 | Containment accidentally blocks DNS | Canary detects and performs narrow rollback | DNS test/SLO/config diff |
| N09 | Emergency rule opens entire VPC | Review catches and rejects/narrows | Change approval/policy diff |
| P07 | DDoS mitigation with legitimate surge | Preserves user success/SLO | Edge/WAF/app metrics |
| N10 | WAF rule blocks good users | False positive detected and tuned | Request cohorts/decision logs |
| P08 | New network policy blocks lateral flow | Trusted business flow keeps working | Positive & negative flow tests |
| N11 | Another K8s NetworkPolicy allows broadly | Union/overlap caught before sign-off | Effective policy inventory |
| P09 | Compromised session revoked | Can no longer establish/keep off-policy access | IdP/PEP/app timeline |
| N12 | JWT remains valid despite disabled user | Revocation gap detected | API token lifecycle test |
| P10 | Safe firewall config restoration | Correct route, app health PASS | Config version and SLO |
| N13 | Rollback reopens public DB | Security negative test fails, rollout halted | Public-source test/ACL |
| P11 | Correct DNS zone fix | Resolver answers and app work | DNS logs + app tests |
| N14 | DNS cache/DoH discrepancy | Does not conclude from UDP/53 alone | Client resolver evidence |
| P12 | Correct CA/certificate remediation | TLS verification succeeds from app clients | Cert chain/SAN/expiry evidence |
| N15 | Tester uses `verify=false` | Result rejected as TLS integrity proof | Test review |
| N16 | SIEM ingest drops logs | Heartbeat alert triggered | Pipeline status + separate sensor |
| P13 | Post-incident review yields actions | Owners/deadlines/acceptance checks | Action tracker |
| N17 | Containment exception expires | Auto-removed or reviewed per policy | Policy audit and expiry |
| P14 | Canary service recovery | Latency, errors, security denials accurate | Canary SLO/security checks |
| N18 | App restored but suspicious egress persists | Incident remains open | Egress flow evidence |
| N19 | Data transfer only suspected | Report preserves uncertainty | Confidence/evidence matrix |
| P15 | Multi-region incident | IC identifies all impacted regions | Cross-region telemetry |
| N20 | Break-glass used in incident | Scoped, audited, and revoked | Approval/session logs |

### 23.1. Failed tests must show negative evidence at the right layer

For instance, **a source failing to reach the DB** can be caused by:

- Firewall/network deny (expected).
- Database service down (availability failure).
- Incorrect DNS (naming failure).
- Invalid TLS certificate (auth/transport failure).
- Missing user/DB role privileges (application/data AuthZ).

Call a **security deny test a PASS** only when you know the **intended enforcement point denied it** or have strong evidence plus a control check from an authorized source. A timeout alone does not prove segmentation works.

## 24. Network incident response effectiveness metrics

### 24.1. Avoid relying on a single KPI

| KPI | Meaning | Caveats to avoid mismeasurement |
|---|---|---|
| **Time to detect (TTD)** | From first known suspicious event to detection | "First known" may shift as new evidence emerges |
| **Time to acknowledge** | From alert routed to on-call responder pickup | Does not mean accurate analysis has occurred |
| **Time to declare** | From first indicator to incident declaration | Depends on declaration policy |
| **Time to contain** | From defined anchor to verified impact-reducing control | Does not automatically mean eradicated |
| **Time to recover / restore** | From incident to meeting service recovery criteria | Must measure business and security gates separately |
| **Impact duration** | Window during which users/services are degraded | May differ from ticket open duration |
| **False positive / negative rate** | Detector accuracy across reviewed samples | False negatives are hard to measure without ground truth |
| **Coverage** | % of critical flows/assets with telemetry and runbooks | "Having a dashboard" does not prove all flows are visible |
| **Evidence quality** | Timeline, coverage, integrity, and privacy compliance | Do not maximize raw data volume |
| **Recovery regression** | Incidents recurring due to remediation/rollback | Distinguish same cause from a new incident |
| **Action closure** | % of corrective actions passing tests on time | Marking "done" is not actual validation |
| **Customer/SLO impact** | Error rate, p95/p99, availability, business transactions | Just as important as SOC ticket closure time |

### 24.2. Illustrative milestone formulas

Given:

~~~text
T0 = earliest known malicious/suspicious activity (may be estimated)
T1 = first detector alert
T2 = analyst acknowledgement
T3 = incident declaration
T4 = containment effect verified
T5 = service recovery criteria met
T6 = incident closure / transition to follow-up

TTD     = T1 - T0  (only when T0 is sufficiently reliable)
TTACK   = T2 - T1
TTCONT  = T4 - T0 or T4 - T3, but the definition must be stated explicitly
TTREC   = T5 - T0 or T5 - T3, also explicitly defined
~~~

Do not compare TTD/MTTR across teams if they use **different start and end anchors**. Beyond medians, examine **p95/p99, incident severity, failure domain, pre-customer-report detection rate**, and accuracy.

### 24.3. Dashboards must support decisions

A useful joint SOC/NOC dashboard can display:

- Active incidents by severity, affected assets/regions/tenants, and current owner.
- Alerts by signal type, confidence, false positives, and sensor health.
- Critical flow health, packet loss, latency, and traffic drops.
- Network config drifts, recent firewall/router/SG changes, and policy verdicts.
- Active quarantine rules and **expiry/approver**.
- Pending credential/session revocations awaiting enforcement.
- Evidence completeness, telemetry gaps, and time sync alerts.
- Recovery gate status and follow-up action owners.

Dashboards do not replace **incident logs and command decisions**; metrics should link to source evidence and be clearly updated when hypotheses change.

## 25. End-to-end scenario: suspected security incident caused by a network change

### 25.1. Hypothetical context

An order-processing service consists of:

- Public HTTPS gateway receiving customer requests.
- `orders-api` running in Kubernetes, needing TCP/5432 access to `orders-db`.
- Internal DNS resolver and service mesh mTLS for certain communications.
- Cloud VPC using a NAT gateway and tiered security groups.
- SOC collects EDR/IDS, DNS, and VPC flow logs; NOC monitors routing/firewalls; SRE tracks SLOs.

After a deployment, Orders API experiences numerous connection timeouts. VPC flow logs show increased connections to an unfamiliar IP. IDS flags several flows as "possible C2." SRE observes rising queue depth. NOC discovers a route table change around the same time.

### 25.2. Sample investigation sequence

| Relative time | Observation / decision | Confidence |
|---|---|---|
| T0 | p95 latency breaches SLO, on-call alerted | High: dashboard/app metrics |
| T+3m | IDS alerts on unusual outbound | Medium: needs false-positive check |
| T+6m | SOC sees flow to unfamiliar IP from NAT gateway | Medium: post-NAT source does not identify Pod |
| T+9m | NOC spots route change from maintenance | High: cloud audit confirms config change |
| T+12m | IC declares mixed availability/suspected-security incident | Matches impact; hypothesis still uncertain |
| T+15m | NAT/Pod flow lookup + EDR confirm unfamiliar IP is telemetry from the new release | Increases confidence in benign hypothesis |
| T+18m | TCP/5432 misrouted over alternate network path and denied by firewall | High: correlated route, flow verdict, change diff |
| T+22m | Scoped route rollback after peer review; DNS/DB flows checked | Mitigation verified |
| T+28m | API and DB meet SLO; negative network tests PASS | Recovery gate |
| Afterward | Review why canary/route mapping was missing and tune false-positive alert | Concrete follow-up actions |

This is a **fictional case study**; timings are for learning timeline construction only, not SLAs every organization must meet.

### 25.3. Common wrong choices

- **Blocking all egress TCP/443** upon seeing an unfamiliar IP, breaking telemetry, certificate validation, and legitimate cloud APIs.
- **Ignoring the IDS alert** solely because a change window existed, even though concurrent compromise could occur.
- **Rolling back the entire network policy** to a previously permissive broad-allow state just to get things running fast.
- **Blaming the database** simply because the app timed out, without TCP/route-level evidence.
- **Declaring a security incident completely ruled out** from a single benign source while other indicators remain unreviewed.
- **Deleting PCAPs/logs** once the app recovers, destroying incident evidence.

### 25.4. Evidence-grounded conclusion

**Minimum conclusion:** a route/firewall error caused TCP/5432 timeouts and was resolved via controlled change. Certain IDS-flagged traffic was telemetry from the new release per inspected evidence. One must not infer **no other malicious activity occurred** if sensor scope was limited; the incident commander defines remaining monitoring and data/security assessments.

### 25.5. Improvement actions

1. Add canary **API→DB TCP/5432 connectivity** checks from each relevant zone/node.
2. Add **route policy reviews** and automated diffs for critical database paths.
3. Correlate VPC NAT logs with Pod/workload identity to reduce misattribution.
4. Tune IDS detection for the owned legitimate new telemetry without disabling the entire alert class.
5. Update critical dependency inventory, source/dest IP transformation maps, and recovery runbooks.
6. Drill "route rollback during concurrent IDS C2 alert" to test SOC/NOC/SRE coordination.

## 26. If a real compromise is found: what changes?

Keep the same context, but suppose instead of legitimate telemetry, EDR confirms an anomalous process on `orders-api`, IAM audit logs show a service account token used from an unexpected environment, and outbound flows persist after an app rollback.

Then:

1. **Update declaration:** shift from suspected to confirmed compromise based on evidence, raising severity if spread/data risk is high.
2. **Contain source:** authorized network quarantine/workload isolation while keeping an evidence channel; block related egress.
3. **Revoke identity:** revoke/rotate service account credentials and potentially exposed secrets.
4. **Scope lateral movement:** inspect API access, management/control-plane audit, DB activities, other Pods/nodes, and tenant boundaries.
5. **Preserve evidence:** retain EDR/process/network logs, authorized forensic artifacts, digests, and chain of custody.
6. **Eradicate:** rebuild workload from a verified image, patch the root vulnerability, and tighten IAM/CNI/egress permissions.
7. **Recover:** canary new service, business positive tests, and security negative tests; avoid reusing old credentials/tokens.
8. **Assess data impact:** do application/DB audits show unauthorized access or data transfer? Is legal/privacy escalation needed?
9. **Monitor:** confirm flow indicators/credential use do not recur within the defined observation window.

**A simple route rollback is insufficient** if the attacker still holds valid credentials or another foothold. The incident lifecycle shifts to handling **host, identity, network, and data in parallel**, rather than availability remediation alone.

## 27. Practical exercises for SOC/NOC/SRE teams

No real attacks are needed. Use tabletop exercises, sample logs, and approved lab PCAPs.

### 27.1. Scenario questions

1. Which three signals help distinguish DDoS, flash crowd, and retry storm?
2. Is a flow alert to an unfamiliar IP enough to declare exfiltration? What evidence is needed from app/DB/EDR?
3. Why might a PCAP **behind SNAT** fail to identify the source Pod?
4. When EDR reports a malicious process opening connections on a host, what factors govern isolating first vs capturing memory first?
5. If a firewall deny rule isolating a subnet breaks DNS and backups, who approves rollback and on what criteria?
6. Why is a timeout to the database from an unauthorized source **insufficient** to conclude NetworkPolicy is working?
7. If a gateway certificate expired, does replacing the certificate eradicate the root cause? What about lifecycle/rotation checks?
8. When a VPN user is disabled but an open RDP session remains active, what step was missed?
9. What is the difference between **containment complete**, **eradication complete**, and **recovery complete**?
10. Name two timestamp types to store to distinguish when an event happened vs when SIEM received it.
11. If an outage is over but data access scope remains unknown, may the security incident be closed?
12. For a cloud SG exposing port 5432 publicly, state positive/negative tests and triggers requiring Legal/Privacy escalation.
13. When a Kubernetes `default-deny` NetworkPolicy is created yet an attacker Pod still reaches the DB, what should be checked?
14. Why should **time-to-contain** metrics not replace **SLO/customer impact**?
15. Propose five concrete action items with owners and validation evidence following a misrouted-traffic incident.

### 27.2. Key answer guidance

- **Distinguishing DDoS/flash crowd/retry storm:** evaluate request legitimacy, user behavior, HTTP paths, retries, source distribution, WAF decisions, backend load, and marketing/change events. Do not conclude from request rate alone.
- **Exfiltration:** outbound volume is a signal, not proof of data contents or unauthorized access; requires app/DB/proxy/DLP/EDR evidence, clear source, and scope.
- **Isolate vs collect first:** weigh active harm/safety, propagation potential, volatility of evidence, ability to collect from quarantine, and delegated authority.
- **Default-deny NetworkPolicy:** verify CNI enforcement, selectors, policyTypes, additive union, hostNetwork, node traffic, Service/NAT paths, IPv6, and positive/negative connectivity tests.
- **Declaring recovery:** requires app SLO met, accurate allow/deny policies, clean credentials, and data impact assessed sufficiently for IC sign-off or tracked follow-up per policy.

### 27.3. Tabletop exercise template

~~~text
Scenario: suspicious lateral movement from workload A
Inject 1: CNI flow log shows new A -> DB TCP/5432
Inject 2: Application owner reports a scheduled migration
Inject 3: IAM audit shows unknown role assignment
Inject 4: Emergency deny rule interrupts reporting jobs

Participants:
  SOC analyst, NOC lead, SRE owner, IAM, IC

Expected outcomes:
  - Distinguish verified from suspected events.
  - Document owner/approval for containment.
  - Retain evidence without exporting tokens/payloads.
  - Restore critical legitimate flows while denying untrusted source.
  - Record revision history, recovery gates, action items.

Evaluation:
  Evidence completeness, time to coordinated decision,
  customer SLO impact, correctness of isolation,
  recovery test results, quality of follow-up actions.
~~~

## 28. Pre-, mid-, and post-network-incident checklists

### 28.1. Before an incident — Preparation

- [ ] Asset inventory, owners, topology, and critical data flows exist per environment.
- [ ] RACI/IC, SOC/NOC/SRE/IAM/App/Legal escalations, and backup contacts are defined.
- [ ] On-call coverage and out-of-band/break-glass access have approvals, TTLs, and auditing.
- [ ] Firewall, routing, VPN, ZTNA, WAF, DNS, cloud, and Kubernetes configs are versioned.
- [ ] NAT/SNAT/DNAT, overlay/VLAN, dual-stack, service mesh, and other bypass paths are known.
- [ ] Telemetry is collected from network devices, flow logs, DNS, proxy, identity, EDR, applications, and CNI.
- [ ] Collector heartbeat/health alerts and time sync monitoring are enabled.
- [ ] Restricted evidence storage, encryption, retention, and chain-of-custody processes exist.
- [ ] Exercises have covered DDoS, lateral movement, DNS, route/security group misconfigs, and credential revocation.
- [ ] Emergency change, canary, testing, rollback, and business owner processes are in place.

### 28.2. Upon detection — Detection & Analysis

- [ ] Event, alert, anomaly, outage, and security incident are distinguished per criteria.
- [ ] Incident ID, severity, confidence, affected scope, IC, and next review are recorded.
- [ ] **Observations**, **hypotheses**, **unknowns**, and **contradicting evidence** are separated.
- [ ] Recent deploys/maintenance are checked without treating a change ticket as proof against an attacker.
- [ ] Timeline is built with UTC/raw timestamps, known clock offsets, and log ingestion delays.
- [ ] Pre/post-NAT source/destination, IPv4/IPv6, and capture vantage points are identified.
- [ ] Sensor coverage, packet drops, and log gaps are checked before inferring "no activity."
- [ ] Logs/evidence are collected minimally with proper authority, protecting raw PCAPs/credentials.
- [ ] IAM/EDR/App/DB/Privacy are engaged if the incident involves identity/data factors.
- [ ] A single decision record and a single communications owner update stakeholders.

### 28.3. Isolation and remediation — Containment & Eradication

- [ ] Every action has a **reason, scope, owner, approver, rollback, expiration, and validation**.
- [ ] For active harm/safety risks, emergency actions follow delegated authority and are documented.
- [ ] Avoid blocking all traffic when a smaller, sufficiently effective control can reduce risk.
- [ ] Do not block shared CDN/NAT IPs or entire VLANs without assessing user/business impact.
- [ ] Check DNS, identity, backups, monitoring, OT, and management dependencies.
- [ ] Keep approved forensic channels open; do not inadvertently destroy valuable evidence.
- [ ] Verify policies at the right enforcement points: firewall, CNI, mesh, gateway, VPN.
- [ ] Do not assume Kubernetes default-deny overrides all other allow policies.
- [ ] Do not merely block indicators while leaving root causes, malware footholds, or compromised credentials intact.
- [ ] Rebuild/rotate/revoke/patch/root-cause remediation receives role-appropriate sign-off.
- [ ] Never open direct origin bypasses or disable TLS verification for fast recovery.

### 28.4. Restoration and learning — Recovery & Improve

- [ ] Positive tests prove legitimate business flows operate again.
- [ ] Negative tests prove suspicious/untrusted flows are denied at the right layer.
- [ ] App SLOs, DNS, routes, TLS, data integrity, and identity access are verified.
- [ ] Revoked active sessions/credentials are tested, not just new logins.
- [ ] Canary rollout and monitoring window have owners and safe rollback capability.
- [ ] Emergency rules are removed or transitioned to reviewed baseline policies, never left indefinitely.
- [ ] Data/privacy/security impact is assessed by evidence and proper process.
- [ ] IC confirms exit criteria and tracks remaining unknowns/accepted risks.
- [ ] Post-incident review includes timeline, root cause/contributing factors, and evidence caveats.
- [ ] Corrective actions have owners, deadlines, expected outcomes, and acceptance tests.
- [ ] Threat models, monitoring, network diagrams, inventory, and runbooks are updated.
- [ ] TTD, acknowledge, contain, recover, and user/SLO impact are measured under clear definitions.
- [ ] Raw evidence is retained or purged per policy, legal hold, and copy controls.

**Key takeaway:** **The network incident response lifecycle is an evidence-driven harm-reduction loop**, spanning preparation and detection through analysis, incident declaration, controlled containment, root-cause eradication, recovery, and continuous improvement. **Containment is not eradication; a service coming back up does not mean the threat is gone; absence of logs is not absence of attack.** A strong response program requires **clear ownership, multi-layer telemetry, evidence custody, scoped decisions with rollbacks, positive/negative recovery tests, accurate communications, and verified corrective actions**, while safeguarding operational safety, data, and privacy.
