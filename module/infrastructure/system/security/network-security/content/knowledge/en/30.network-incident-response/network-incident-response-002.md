# Triaging anomalous traffic alerts

**Triaging anomalous traffic alerts** is the process of receiving, verifying, enriching with context, and prioritizing network signals that deviate from normal baselines or violate policy. The initial goal is **not to declare an attack with certainty**, but to quickly answer: *What evidence supports the alert? Did the flow actually occur? Who are the source and destination? What systems or data face risk? What is the safe next step?*

For example, monitoring detects an application server transferring **1.2 GB over HTTPS** in one hour, several times above baseline. This could be unauthorized data exfiltration, or it could be an approved backup, artifact release, report sync, or a proxy/NAT change altering counters. A SOC analyst must check **transfer direction, originating process, post-NAT address, destination account, job schedules, and principal privileges** before classifying.

In the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects telemetry, packet capture, IDS/IPS, firewalls, network segmentation, VPN/ZTNA, DNS, TLS, cloud/Kubernetes, and egress controls. It is the **structured decision-making step** between a detector and incident response operations, not an indiscriminate hunt for every suspicious sign at any cost.

> **Principle:** An **alert** is a hypothesis requiring verification; an **observable** is a fact recorded by a sensor; an **incident** is an event or set of events determined to pose impact/threat requiring response under organizational criteria. Do not use these three terms interchangeably.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the goals, inputs, outputs, and decisions of **network security alert triage**.
2. Distinguish **anomaly, detection, false positive, true positive, benign true positive, incident**, and evidentiary limits.
3. Read core fields from **firewalls, NetFlow/IPFIX, IDS/IPS, DNS, proxies, TLS, VPN/ZTNA, EDR, cloud, and Kubernetes**.
4. Determine **5-tuple, directionality, NAT, DHCP, identity, workload, timing, and sensor placement** to avoid misattributing sources.
5. Use **baselines tailored by application, role, time window, and operational cycle** rather than static global thresholds.
6. Evaluate **confidence** and **severity/priority** independently.
7. Triage common categories: **scans, recurring/beacon-like connections, DNS anomalies, HTTPS uploads, lateral movement, traffic spikes, and DDoS**.
8. Collect minimal evidence, preserve originals, and manage **chain of custody** when required.
9. Make decisions to **close alerts, monitor, investigate deeply, escalate, or contain** within clear authority boundaries.
10. Use playbooks, sample logs, analytical queries, and synthetic test suites to evaluate triage quality.

## 2. Where does alert triage sit in the incident response lifecycle?

A practical lifecycle typically includes **preparation → detection/intake → triage/verification → deep analysis → containment → eradication/recovery → lessons learned**. Phases can overlap, and emergency containment may be triggered prior to full analysis when risk is clear and authorized.

~~~mermaid
flowchart TD
    A["Detector / user report / vendor alert"] --> B["Intake: validate source & timestamp"]
    B --> C["Normalize evidence + deduplicate"]
    C --> D["Enrich: asset, identity, topology, baseline"]
    D --> E{"Enough reliable evidence?"}
    E -->|"No"| F["Collect bounded evidence / mark unknown"]
    F --> D
    E -->|"Yes"| G{"What is the risk and impact?"}
    G -->|"Benign/known authorized"| H["Close with rationale + tuning"]
    G -->|"Unclear but meaningful"| I["Monitor or escalate investigation"]
    G -->|"Credible active threat"| J["Escalate / authorized containment"]
    H --> K["Case record + feedback"]
    I --> K
    J --> K
~~~

### 2.1. Triage differs from hunting and forensic investigation

| Activity | Question | Expected output |
| --- | --- | --- |
| **Detection** | Does a signal match a rule/statistical condition? | Alert containing observables and rule |
| **Triage** | Is the alert credible/urgent to handle? | Classification, confidence, priority, owner, next action |
| **Threat hunting** | Is there behavior missed by existing detectors? | Hypotheses, queries, findings, or new detections |
| **Incident investigation** | What happened, and what is the scope/impact? | Timeline, affected assets, attack path, evidence |
| **Containment/remediation** | How to reduce impact and fix the root cause? | Approved changes, verification, rollback |
| **Content tuning** | How should alert rules be improved? | Rule version, tests, coverage metrics |

**Triage is not forensic attribution of human actors or intent.** A connection to an address with poor reputation is insufficient to determine intentional user involvement.

### 2.2. Acceptable triage outcomes

- **Confirmed benign/authorized:** true signal representing a legitimate workflow backed by evidence.
- **False positive/detection error:** flawed rule, data, or normalization.
- **Suspicious, needs investigation:** insufficient to conclude yet, but carries meaningful risk.
- **Likely/confirmed incident:** sufficient evidence under organizational criteria to trigger response.
- **Insufficient visibility:** critical fields unobservable; create a task to close the telemetry gap.
- **Duplicate/related to existing case:** merge to avoid redundant response.

**Lack of evidence is not evidence of safety.** Closing a case for "no data" is only appropriate when policy permits and observation limits/risks are documented.

## 3. Types of anomalous traffic and competing hypotheses

| Signal | Suspicious hypothesis | Legitimate hypothesis to rule out |
| --- | --- | --- |
| Many connections to multiple ports/hosts | Reconnaissance/lateral movement | Ticketed vulnerability scanner, monitoring |
| High outbound traffic | Data exfiltration | Backup, replication, artifact publish |
| High inbound requests/TCP SYN | DoS/DDoS | Campaign, approved load test, client retries |
| Periodic connections to unfamiliar domain | Beaconing | Health check, telemetry agent, license check |
| Sudden spike in DNS queries | DNS abuse/tunneling | Resolver loop, search-domain/ndots, retries |
| Frequent TCP resets or retransmissions | Attack-induced blocking/disruption | Packet loss, MTU, backend overload |
| Increased internal SSH/RDP/SMB | Lateral movement | Admin patching, inventory/backup |
| VPN/ZTNA session from new context | Account misuse | Business travel, ISP change, roaming |
| HTTPS to new cloud host | C2/exfil or new app | CDN shift, SaaS rollout, OS update |
| New IPv6 traffic bypassing proxy | Unmonitored egress | Dual-stack enablement with change ticket |

Good triage **pairs at least one benign hypothesis alongside the threat hypothesis** and seeks data capable of distinguishing them. This is not to lower vigilance, but to prevent wrong actions driven by a single-signal detector.

### 3.1. Classification by axis

- **Direction:** inbound, outbound, east–west, host-to-pod, SaaS-to-SaaS.
- **Layer:** L3/L4 flow, DNS, TLS, HTTP/API, application/data.
- **Scope:** one device, one user, one workload, an entire subnet/region, or a cluster.
- **Persistence:** sudden burst, periodic, sustained, recurring across days.
- **Impact:** availability, confidentiality, integrity, identity compromise, or policy gap.

An internal traffic spike to a database may matter far more than large normal Internet CDN traffic, depending on the data and assets involved.

## 4. Intake: normalizing an alert immediately upon receipt

An alert should never say merely "Possible attack: high traffic." At a minimum it must carry **event identifier, detector/rule, time window, source/destination, observation type, threshold, confidence level, and links to raw evidence**.

### 4.1. Synthetic alert sample

~~~json
{
  "event_type": "network_anomaly_alert",
  "synthetic": true,
  "alert_id": "LAB-NET-00042",
  "detected_at": "2026-11-28T02:18:10Z",
  "window_start": "2026-11-28T02:00:00Z",
  "window_end": "2026-11-28T02:15:00Z",
  "rule_id": "large-outbound-deviation-v3",
  "sensor": "lab-egress-flow-collector-01",
  "source_ip_before_nat": "10.20.4.17",
  "source_port_before_nat": 51243,
  "destination_ip": "203.0.113.42",
  "destination_port": 443,
  "transport": "TCP",
  "observed_client_to_server_bytes": 1288490188,
  "flow_direction_verified": true,
  "baseline_p95_bytes": 134217728,
  "device_id": null,
  "user_id": null,
  "http_payload_observed": false,
  "data_classification": "unknown",
  "initial_priority": "medium",
  "notes": "Example-only address and synthetic measurements"
}
~~~

The address **203.0.113.42** belongs to a documentation TEST-NET range; it is **not a real Internet target to investigate**. Byte counts are illustrative and do not indicate whether data transferred successfully, who initiated it, which application sent it, or payload contents.

### 4.2. Initial checks

1. Was the alert generated by a **trusted sensor/detector**? Are there parser issues or a recent deployment?
2. Are timestamps in **UTC or local time**, and does the collector have time drift?
3. Is the source IP **pre- or post-NAT**, a pod IP, or a node/public IP?
4. Does the alert report **observed bytes or estimated/sample-weighted bytes**?
5. Are "client" source/destination defined by **session originator** or interface traffic direction?
6. Does the event overlap with another case, an approved scan, or a maintenance window?
7. Do you have **asset criticality, business owner, and data sensitivity**?
8. Are there signs of ongoing service disruption or active data access?

### 4.3. Do not treat vendor severity as the final decision

A **High** severity rule triggered by connection counts could be a backup; a **Low** severity rule touching a secrets database may warrant high priority. **Retain vendor severity as an input**, but compute **triage priority** from evidence and context.

## 5. Telemetry sources: what does each source see?

| Source | What it can show | What must not be inferred |
| --- | --- | --- |
| **NetFlow/IPFIX/sFlow** | Endpoint IPs/ports, flow metrics, protocol, sampling | Definite HTTP URL/payload/user |
| **Firewall/NAT** | Allow/deny, translation, sessions, zones | File transfer or application auth completion |
| **IDS/IPS/NDR** | Signature/anomaly, packet fields, alerts | That every signature match is an incident |
| **PCAP** | Packet headers and plaintext if authorized/captured properly | Always reading TLS 1.3 encrypted payloads |
| **DNS resolver** | Query, RCODE, DNS response, resolver/source | That a DNS query means a connection occurred |
| **Proxy/SWG** | CONNECT, host/URL/HTTP method when observed, user, policy | That CONNECT-only logs see HTTPS bodies |
| **TLS metadata** | Handshake/version/SNI when unobscured, timing | Always seeing server certificates or true SNI |
| **VPN/ZTNA** | Identity/session/device, tunnel/app assignment | That all traffic traversed the intended enforcement path |
| **Endpoint EDR** | Process, parent, network socket, device state | That any flow from NAT belongs to a specific user |
| **IAM/IdP** | Login/MFA/risk/group/identity changes | That successful login means an app was accessed |
| **Cloud flow/audit** | Cloud role/ENI/route, object/API actions | Full Pod/application payloads |
| **Kubernetes/CNI** | Pod/namespace/node, policy verdict, service routing | That every CNI enforces NetworkPolicy identically |
| **Application/DB** | Request/operation/tenant/object, HTTP status | Packets blocked prior to reaching the app |

### 5.1. Sensor placement determines value

~~~mermaid
flowchart LR
    EP["Endpoint / EDR"] --> POD["Private service / Pod"]
    POD --> NODE["CNI/node routing"]
    NODE --> NAT["NAT / Firewall"]
    NAT --> PROXY["SWG / Egress gateway if traversed"]
    PROXY --> INTERNET["External destination"]
    DNS["DNS resolver"] -. "Queries" .-> NODE
    DB[("Database audit")] -. "Data reads" .-> POD
    EP -. "Process info" .-> SOC["SIEM"]
    NODE -. "CNI flow/policy" .-> SOC
    NAT -. "Flow/NAT" .-> SOC
    PROXY -. "HTTP/CONNECT if visible" .-> SOC
    DB -. "Business object context" .-> SOC
~~~

The diagram illustrates selected points; not every environment routes **NAT → proxy** in this exact order. A proxy often sits **before NAT**, or clients use an explicit proxy from the outset; cloud private endpoints can bypass Internet gateways entirely. Always **verify the actual packet path** rather than assuming the diagram reflects your environment.

### 5.2. Sensor blind spots are critical data

Missing firewall logs may stem from **sampling, disabled logging, IPv6 paths, private endpoints, policy bypass, or no traffic**. During triage, clearly distinguish **observed**, **inferred**, and **unknown** fields.

### 5.3. Correlation rules

A firewall event and an EDR event may be linked to the same session only if **source identity/device mapping, timing, address/port, and NAT context** align within documented tolerances. **Sharing a public IP is insufficient** to tie events to the same user.

## 6. Baselines: anomalous compared to what?

An anomaly does not exist in a vacuum; it is a deviation from an **expected baseline or policy**. A database running 50 GB nightly backups cannot share an outbound threshold with a contractor laptop reading an internal portal.

### 6.1. Baseline dimensions

| Dimension | Examples | Purpose |
| --- | --- | --- |
| Asset/role | API server, laptop, DNS resolver, CI runner | Each asset type has distinct traffic profiles |
| Time | Business hours, month-end, Patch Tuesday | Captures seasonality |
| Destination | Enterprise SaaS, partner API, unknown host | Distinguishes approved channels |
| Protocol | DNS, HTTPS, SSH, SMB, QUIC | Bytes/flows mean different things |
| Direction | Client→server vs server→client | Separates upload from download |
| Identity/process | Backup service, browser, shell | Identifies traffic-generating workflow |
| Deployment/change | Upgrade, release, DR failover | Explains owner-backed spikes |
| Network zone | Prod VPC, DMZ, VPN, office | Trust boundaries and sensitivity differ |

### 6.2. Illustrative metrics table

| Workload | P95 outbound in 15 min (synthetic) | One observation | Needs triage |
| --- | ---: | ---: | --- |
| Sales laptop | 150 MB | 1.2 GB | Right user/process/destination/data? |
| CI artifact publisher | 6 GB | 8 GB | Approved release and artifact repo? |
| Backup service | 120 GB | 128 GB | Right backup schedule, bucket/role? |
| DNS resolver | 2 million queries | 6 million queries | Retry loop, new client, or abuse? |
| Production API | 20,000 req/s | 32,000 req/s | Marketing launch, retry storm, or overload? |

Numbers are illustrative only; **they are not default thresholds**. Detectors need baselines with adequate sample sizes, verified timestamp/sampling quality, versioning, and workflow owners.

### 6.3. Distinguishing volume, frequency, and behavior

- **Volume anomaly:** bytes/packets increase.
- **Frequency anomaly:** unusually high connections/queries/requests.
- **Distribution anomaly:** many new destinations/ports/regions.
- **Sequence anomaly:** data export, archive creation, followed by outbound upload.
- **Authorization anomaly:** unauthorized source regardless of tiny byte count.

A small leaked secret can matter far more than gigabytes of legitimately published public video. Do not inspect alerts only when byte thresholds are exceeded.

### 6.4. Baseline poisoning and data drift

If unauthorized behavior persists for weeks, statistical baselines can "learn" it as normal. Combine **approved resource inventories, data classifications, approved config changes, and policy rules**, rather than relying solely on anomaly statistics.

## 7. Confidence, severity, priority, and urgency

An alert can show **very high confidence of unusual traffic** yet low impact; conversely, sparse evidence on a mission-critical system may still demand urgent inspection.

### 7.1. Separating three axes

| Axis | Question | Illustrative values |
| --- | --- | --- |
| **Confidence** | Is the evidence reliable; does it clearly reflect suspicious behavior? | Low / Medium / High |
| **Impact / Severity** | If the hypothesis holds, which systems and data are affected? | Informational / Low / Medium / High / Critical |
| **Priority / Urgency** | How soon must we act per playbooks and ongoing risk? | P1–P4 per internal convention |

**No single mapping table fits every SOC.** Assigning P1/P2 or calling SEV1/SEV2 must align with organizational definitions, on-call hours, SLAs, and response authority.

### 7.2. Criteria that increase priority

- Signs of **active exploitation, lateral movement**, or ongoing traffic.
- Source/destination involves an **identity provider, domain controller, sensitive database, control plane, backup system, or firewall**.
- Evidence of **Restricted data access, abnormal credential use, or unauthorized role changes**.
- Activity across **multiple endpoints or network zones** concurrently.
- **Service degradation, DDoS, or customer access loss**.
- **Internet-facing** or highly privileged asset; high exploitability if corresponding vulnerabilities exist.
- Independent corroborating evidence outside any approved workflow.

### 7.3. Valid criteria for lowering priority

- An **approved change/load test/backup** matches time, user/service account, destination, protocol, and volume.
- Alert is a **duplicate of an already handled case** with no new information.
- Confirmed **parser/sensor bug** causing duplication/field swaps.
- Traffic confined to an isolated lab environment with no production access and an identified test owner.

**Never lower priority solely because the destination IP belongs to a major cloud/provider** or traffic uses valid HTTPS.

### 7.4. Example priority matrix

| Confidence | Impact if true | Candidate initial action |
| --- | --- | --- |
| Low | Low | Enrich/monitor, no aggressive containment yet |
| High | Low | Verify workflow, tune rule if needed |
| Low | Critical | High-priority triage to gather evidence and protect asset |
| High | Critical | Escalate immediately, contain per playbook/authority |
| Medium | High | Bounded investigation, set response deadline and owner |

A **Low confidence / Critical impact** case must not be auto-closed; it calls for **prompt verification**, not blind infrastructure-wide blocking.

## 8. First 15 minutes triage flow: an illustrative timeframe

**15 minutes** here is a **practice framework** to sequence actions, not a mandatory SLA or a promise that incidents resolve in that window. Severe incidents follow actual escalation SLAs.

### Phase A – Intake and communication check

1. Record alert ID, source detector, event window, and initial asset/identity.
2. Check whether the alert is a **duplicate, suppressed item, or already owned case**.
3. Review service runbook/criticality; if there is **major disruption or active attack signs**, notify on-call per policy.
4. Set **case owner**, timestamp, and investigation boundaries.

### Phase B – Telemetry verification

1. Inspect the raw record for parser issues, timezone, byte direction, and field types.
2. Check **pre/post-NAT** source, IP family, network zone, and sensor vantage.
3. Verify service port/protocol and whether packets were **accepted or denied**.
4. Check role-based baselines and the change calendar.

### Phase C – Minimal enrichment

1. Map source IP to **asset, owner, device ID, Pod UID, or cloud instance** at **the time of the event**, rather than relying unconditionally on current snapshots.
2. Map user/service identity via VPN/IdP/EDR where valid evidence exists.
3. Classify destination as internal, approved SaaS tenant, public IP, partner, or unrecognized.
4. Inspect DNS, proxy/TLS metadata, and concurrent EDR/IDS findings.

### Phase D – Initial triage decision

Record one of:

- **Benign with evidence**: owner/ticket exists and flow matches.
- **Needs more evidence**: request additional logs or authorized owner input.
- **Suspicious escalate**: meaningful risk indicators present.
- **Immediate incident response**: meets severe criteria per playbook and authority.

Every decision needs **rationale, observed facts, unknowns, scope, case owner, and next review time**. Do not force a final verdict immediately at intake.

## 9. 5-tuple, directionality, and connection state

### 9.1. What is a 5-tuple?

A TCP/UDP flow is generally identified by:

~~~text
(source_ip, source_port, destination_ip, destination_port, transport_protocol)

Example (fictional):
10.20.4.17:51243 -> 203.0.113.42:443 TCP
~~~

Depending on the collector, records may also include **interface, VLAN/VPC, VRF, zone, direction, flow start/end, TCP flags, packet/byte counters**, and NAT fields. On IPv6, addresses may rotate via assignment/temporary address mechanisms.

### 9.2. Distinguish connection originator from byte direction

Different flow exporters define **source/destination by first packet seen, flow direction, or interface observation**. A counter labeled **bytes_out** may measure bytes **leaving an interface**, not bytes **uploaded by a user**.

To avoid misattribution:

- Read the actual schema and sensor placement.
- For upload analysis, look for verified **client-to-server bytes**.
- If only totals exist, record **direction unknown** rather than guessing split ratios.
- Check packet/flow sampling and aggregation.
- Account for retransmissions, proxy reuse, and HTTP/2 multiplexing when assessing volume.

### 9.3. TCP flags and incomplete connections

| Observation | Possible explanation | Must not conclude |
| --- | --- | --- |
| High SYN, low SYN-ACK | Scan, firewall drop, unreachable backend, SYN flood | Successful login or exploitation |
| TCP handshake completed | L4 path to listener works | HTTP request was accepted |
| Frequent RSTs | App closing connections, firewall, policy, client retries | Every RST is an attack |
| Rising retransmissions | Loss, congestion, path MTU, middlebox | Definite malware presence |
| Normal FIN/ACK close | Connection finished at L4 | File upload saved successfully |
| Short consecutive connections | Health checks, retries, telemetry, scan | Definitely C2 beaconing |

**A successful TCP handshake does not prove TLS handshake, authentication, or application action success.**

### 9.4. UDP and QUIC

UDP lacks a TCP handshake. Sensors **approximate sessions via timeouts**; a UDP flow without server response has many explanations. HTTP/3 commonly uses QUIC/UDP, but do not equate all UDP 443 with HTTP/3 or malicious traffic.

### 9.5. Return path / asymmetry

A sensor may observe only **one direction** due to asymmetric routing, load balancing, or mirror configuration. If responses are absent, verify **capture vantage and return route** before concluding the destination did not respond.

## 10. NAT, DHCP, VPN, and accurate source attribution

### 10.1. One public IP can represent thousands of sessions

In offices or VPCs, many endpoints traverse **source NAT**. An external firewall sees only one egress IP; tracing the source requires **pre-NAT source, translated port, timestamp, zone**, and DHCP/asset mappings.

~~~mermaid
flowchart LR
    A["Laptop A 10.20.4.17"] --> NAT["NAT gateway 198.51.100.10"]
    B["Laptop B 10.20.4.18"] --> NAT
    NAT -->|"198.51.100.10:62011"| X["External 203.0.113.42:443"]
    NAT -. "Translation logs" .-> SOC["SOC correlation"]
    A -. "EDR/device ID" .-> SOC
    B -. "EDR/device ID" .-> SOC
~~~

Public addresses in the diagram belong to documentation TEST-NET ranges. **Never assume a NAT IP equals one user** or that pre-NAT addresses are always retained in cloud flow logs.

### 10.2. DHCP and dynamic addressing

IP **10.20.4.17** today may have belonged to a different machine yesterday. When querying DHCP/asset inventory, always use the **alert's time window**, pairing with reliable MAC/host/device IDs while accounting for MAC randomization.

### 10.3. VPN/ZTNA identity

A VPN gateway can map a user to an assigned pool IP; a ZTNA broker can log user-resource-session records. However:

- A VPN login does not prove all endpoint flows traverse the VPN.
- ZTNA allow/deny does not automatically control **other VPN paths or public backends**.
- Service accounts or shared privileged sessions should not be attributed to an individual without supporting audit trails.

### 10.4. Containers and cloud workloads

Pod IPs are reassigned when Pods are replaced. Cloud autoscaling also churns instances/IPs. Workload triage should use **Pod UID, namespace, service account, cloud role, ENI/NIC, deployment revision, and node**, as available, rather than recording only an IP.

### 10.5. Attribution requires confidence levels

| Evidence | Typical achievable confidence |
| --- | --- |
| Public NAT IP without mapping | Insufficient to identify user |
| Pre-NAT IP + matching DHCP lease | Suggests device at event time, needs corroboration |
| Device ID + EDR process/socket event | Stronger evidence for process and endpoint |
| IdP session + VPN assignment + timestamp | Links user login and tunnel, not automatically every packet |
| Pod UID + CNI flow + workload identity | Stronger evidence for workload source |
| Proxy-authenticated user + request ID | Stronger evidence for proxied requests if auth chain is trusted |

Do not force attribution without evidence; record **source_identity=unknown** instead of filling in a person's name from a shared IP.

## 11. Triaging DNS anomalies

DNS provides early signals of unusual changes, yet **a DNS query does not equate to an established connection or data exfiltration**.

### 11.1. Common symptoms

- Rapidly rising query counts or spikes in **NXDOMAIN/SERVFAIL**.
- Many new hostnames, long subdomains, or high-entropy labels.
- Resolver queries toward low-reputation alerted domains.
- Clients querying public resolvers instead of approved resolvers.
- Altered DNS responses indicating misrouting/cache poisoning in context.
- Elevated queries to a service following Kubernetes/ndots/search-domain rollouts.

### 11.2. What to correlate?

| Data | Purpose |
| --- | --- |
| Query name/type, RCODE, response timing | View error patterns and actual queried domains |
| Source client/device/Pod | Identify app/process and session |
| Resolver config/change logs | Were forwarders/search suffixes/upstreams changed? |
| DNS answers and TTL | Link hostname/IP without assuming permanence |
| Post-DNS flow/proxy logs | Did the client actually connect to the IP/host? |
| Kubernetes CoreDNS/NodeLocal metrics | Separate search-domain retries from infrastructure faults |
| Approved service catalog | Does the new domain belong to an authorized app? |

### 11.3. Do not treat subdomain length as sole proof

Long hostnames can originate from telemetry, CDNs, service discovery, proprietary tracking, or suspicious behavior. **Require baseline, process, query frequency, domain ownership, and network flow corroboration.** Never automatically label it DNS tunneling.

### 11.4. DNS over HTTPS/DoT

When clients use **DoH/DoT**, corporate DNS logs may miss queries. This is a **visibility gap** or policy exception, not standalone malicious proof. Check approved resolver policies, endpoint agent/proxy observability, IPv4/IPv6, and whether direct public resolver paths exist.

### 11.5. Questions when a DNS spike occurs

1. What are the RCODE errors, and is there an upstream outage?
2. How many clients are involved?
3. Were there DNS configuration or application changes?
4. Are queries targeting known, approved domains?
5. Do actual connections/HTTP requests follow?
6. Is it isolated to Pods on one node or cluster-wide?
7. Are there concurrent EDR/IDS signals?

## 12. Triaging HTTPS/TLS anomalies

Cryptographically valid HTTPS does not mean valid **user/resource authorization**. Equally, passive network monitoring **cannot automatically inspect HTTPS payloads**.

### 12.1. Observable signals

- Destination IP/port, flow duration, directional bytes when available.
- TLS version/handshake features and SNI **if unobscured**.
- Domains logged by managed DNS/proxy, correlated by time.
- HTTP Host/path/method **only when authorized proxy/app observability exists**.
- Endpoint EDR process and user context.
- SaaS tenant/account audit and source data events when integrated.

### 12.2. TLS 1.3 and ECH limitations

In TLS 1.3, **the server certificate is encrypted during the handshake**; passive observers lacking TLS endpoint context must not claim they read the certificate. **Encrypted ClientHello (ECH)** can conceal the true target hostname; the outer SNI is not necessarily the real destination application.

### 12.3. HTTPS upload anomaly

A **1.2 GB outbound** flow to a cloud provider warrants attention. To triage:

1. Verify **client-to-server bytes** and collector sampling.
2. Bind user/device/process; rule out NAT misattribution.
3. Check approved **backup/release/ETL schedules**.
4. Identify the destination **tenant/account**, not just IP/domain.
5. Correlate source **file/DB/object read/export events**.
6. Check SaaS audit logs: did upload succeed? Shared externally? Under which permissions?
7. Evaluate application authorization, data classification, recipient, and tickets.

With only TLS flow metadata, the accurate conclusion is an **unusual encrypted outbound flow**, not "sensitive documents were transferred."

### 12.4. Repeated short TLS connections

Frequent short or periodic TLS sessions may stem from **browsers, retries, health checks, telemetry, license checks, misconfigured clients, or beacon-like behavior**. Examine **periodicity, jitter, process lineage, destination stability, response sizes, app owner, and related alerts**, rather than inferring solely from "every 60 seconds."

### 12.5. Protocol/port mismatch

Not every TCP 443 flow is HTTPS, and HTTP/3 typically runs over QUIC/UDP 443. A detector inferring HTTP POST purely from port 443 is flawed without **HTTP-aware evidence**. Likewise, missing HTTP paths in CONNECT-only proxy logs is expected when the proxy only tunnels.

## 13. Triaging scans, port sweeps, and reconnaissance-like alerts

Scan alerts usually trigger on **connections across many ports/hosts**, high failed-handshake ratios, SYN spikes, or IDS signatures. However, an **authorized vulnerability scanner, inventory agent, load balancer health check, or misconfigured app** can produce a similar footprint.

### 13.1. Metrics to inspect

| Metric | Useful for | Limitations |
| --- | --- | --- |
| Distinct destination IPs | Seeing host spread | Legitimate service discovery tools also probe many hosts |
| Distinct destination ports | Seeing service breadth | Applications using legitimate port ranges |
| SYN/SYN-ACK/reset ratios | Assessing connection completion | Affected by packet loss/firewalls |
| Sessions per minute | Spotting spikes | Scheduled jobs run periodically |
| Source process/host identity | Linking tool or user | NAT can obscure source |
| Target asset criticality | Prioritizing checks | Does not prove exploitation |
| Approved scan ticket/window | Explaining legitimate activity | Ticket must match source, scope, and timing |

### 13.2. Distinguishing authorized vulnerability scanning

Legitimate vulnerability management tools should have documented **source scanners, target scopes, owners, run windows, and change tickets**. If a Pod/endpoint outside the scanner inventory exhibits the same pattern, it still requires triage.

Never blindly allowlist all traffic from a scanner IP: if the scanner is compromised or mis-targeted, **approved identity + scope + time** provides the proper check.

### 13.3. Recommended handling

1. Check **source zone, identity, process, and owner**.
2. Compare against the scanner change calendar and approved targets.
3. Determine if **successful sessions** reached sensitive hosts.
4. Correlate EDR/auth logs on those target hosts.
5. If unplanned lateral activity occurred, **escalate**.
6. Never scan back or attempt exploitation to "verify" without authorization.

### 13.4. Distinguishing probes from compromise

A SYN to TCP 22 shows only an L4 connection attempt. Even observing an SSH banner does not prove authentication or compromise. Check **SSH authentication logs, EDR events, and account/session evidence**.

## 14. Triaging beacon-like traffic and suspected Command-and-Control

**Beacon-like traffic** consists of recurring connections to one or more destinations at relatively steady intervals, though many benign tasks also perform **heartbeats, health checks, monitoring, software updates, and license polling**.

### 14.1. Characteristics for hypothesis building

- Periodic repetition, with or without jitter.
- Relatively small or consistent request/response sizes.
- Destination domain/IP new relative to baseline.
- Originating process inconsistent with business role.
- Activity appearing after **suspicious execution/EDR alerts**.
- Followed closely by authentication failures, remote commands, or data access.

**There is no "universal standard period" proving a beacon.** Periodicity algorithms depend on observation length, missing samples, and application behavior.

### 14.2. Triage questions

1. Does **a single process entity ID** own the connections?
2. Does the domain/IP belong to a legitimate app/telemetry vendor?
3. Is there a scheduled **license/update/health check**?
4. Are there corresponding new files, registry keys, scheduled tasks, or service configs?
5. Do EDR, DNS, and proxy logs align on the same host and timestamp?
6. Are there application-layer payloads/commands within an authorized sensor's visibility?
7. Is traffic ongoing, and how many endpoints are in scope?

### 14.3. Do not label C2 from reputation alone

An IP may be shared cloud/CDN hosting; a newly registered domain may belong to an organization's SaaS rollout. Reputation and TLS fingerprints help **prioritize queries**, not establish attribution or confirm malware.

### 14.4. When to escalate

If there is an **unauthorized process, persistent execution artifact, recurring outbound connection to verified threat-intel infrastructure, and unauthorized internal activity**, notify the IR team per threshold. Preserve evidence before making changes if safety permits; emergency containment still takes precedence during active harm.

## 15. Triaging east–west, lateral movement, and privileged access

Internally, **RDP/SSH/SMB/WinRM/database ports** carry both legitimate administrative workflows and post-compromise lateral movement. Do not equate **connections to an admin port** with login success.

### 15.1. Combined indicators

| Observation | Supplementary evidence |
| --- | --- |
| Endpoint A begins connecting to many servers | Inventory role and change/patch ticket |
| Multiple SSH/RDP login failures | Host auth logs, source identity |
| A successful login after a string of failures | Identity owner, MFA/PAM, session context |
| Access to domain controller from a host with no business need | Firewall/EDR, AD audit, management zone policy |
| SMB traffic from user device to database subnet | Real file-sharing workflow or policy violation? |
| Privileged token/service account seen from new host | IAM/auth evidence and device posture |
| Multiple Pods calling node management services | CNI flow/Pod UID, workload service account, host policies |

### 15.2. Using microsegmentation as a verification layer

If network policy states **sales laptops must never call production database TCP 5432**, even a single **allowed** connection to that target is a **policy gap** worth investigating—do not wait for a byte threshold.

### 15.3. Distinguishing approved admin activity

A patching cycle can generate numerous SSH/WinRM sessions. Check:

- Was access from an approved **bastion/PAM source** or an arbitrary laptop?
- Do tickets/runbooks list targets and time windows?
- Did the session use step-up MFA/JIT per policy?
- Which hosts saw successful auth, and what commands/actions appear in available audits?

### 15.4. Kubernetes-specific risks

A Kubernetes **service account** is not automatically a per-user identity across all traffic, and Pod IPs change across deployments. East–west triage needs **namespace, Pod UID, workload identity, NetworkPolicy/mesh policy verdicts, node, and hostNetwork exceptions**.

### 15.5. Caution during containment

Indiscriminately blocking SMB/DCs, SSH bastions, or storage replication can halt enterprise operations. For suspected lateral movement, prioritize **isolating the specific endpoint/workload, revoking the specific credential, or adding narrow rules** under IR ownership with a rollback plan.

## 16. Triaging traffic spikes, DoS, and DDoS

A spike in inbound requests/SYNs/packets could be **legitimate traffic growth, bot traffic, a retry storm, misconfiguration, or DDoS**. Triage must first verify **whether the service is unavailable or nearing capacity exhaustion**.

### 16.1. Network signals

- Packets/second, bits/second, requests/second per listener.
- Concurrent connections, SYN backlog, accept queue, TLS handshake rate.
- Load balancer 4xx/5xx, upstream resets, p95/p99 latency.
- Source ASN/geography/IP distribution if authorized for use.
- Cache hit ratio, WAF/rate-limit decisions.
- Node CPU/network saturation and backend dependency health.

### 16.2. Key questions

1. Does the spike target **one hostname/path/API**?
2. Is there an approved change, campaign, flash sale, or load test?
3. Did the app observe real traffic growth, or did only a firewall counter change?
4. Are there many sources or one faulty client retrying continuously?
5. Is there an amplification/reflection pattern or spoofed-source risk?
6. Are upstream DDoS/WAF/rate limits enabled at the right vantage point?
7. Do public IPv4/IPv6 paths behave differently?
8. Is there a risk of **setting rate limits too low**, causing a self-inflicted denial-of-service for real users?

### 16.3. Response

If availability is impacted, escalate to **SRE/on-call and network/security owners**. Apply mitigations via upstream DDoS providers, WAF, rate limits, or LBs per playbook; measure **user impact and false positives**, and keep a rollback ready. Never launch flood tests to see how much production can withstand.

### 16.4. Missing or skewed data is not an attack

A dashboard showing doubled bandwidth may stem from **changing sampling intervals, counter resets, metric duplication, or moving an observation point**. Verify units and collectors before declaring real traffic growth.

## 17. Triaging outbound spikes and suspected data exfiltration

**Outbound spikes** merit investigation when data goes to an unauthorized region or account. Yet **volume alone is insufficient** to prove exfiltration, particularly over HTTPS.

### 17.1. Source-based correlation workflow

~~~mermaid
flowchart TD
    FLOW["Large outbound flow"] --> DIR{"Upload direction verified?"}
    DIR -->|"No"| META["Normalize counters, sampling and NAT"]
    DIR -->|"Yes"| WHO["Resolve device/user/workload/process"]
    META --> WHO
    WHO --> DEST["Verify SaaS service AND account/tenant"]
    DEST --> DATA["Check data source read/export + classification"]
    DATA --> APP{"Approved business transfer?"}
    APP -->|"Yes with full evidence"| ALLOW["Document authorized workflow"]
    APP -->|"Unclear"| REVIEW["Investigate, preserve evidence"]
    APP -->|"Unauthorized and active"| IR["Authorized block/contain + impact assessment"]
~~~

### 17.2. What does HTTPS expose?

Passive network sensors see **IP/port/timing/bytes** without automatically seeing **HTTP POSTs, URLs, files, or TLS content**. Verification requires:

- Proxy/SWG L7 logs if the proxy is an authorized TLS termination point.
- Endpoint file/process events.
- Cloud/SaaS tenant/account audits.
- Database/export logs or app data access records.
- DLP classifiers and data labels from trusted sources.

**A reputable cloud provider does not mean the destination account belongs to the enterprise.** Enterprise and personal tenants can share the same domain.

### 17.3. When is urgent investigation required?

If there is **sensitive data access**, an unapproved destination account, evidence of completed upload, and a suspicious source identity/process, escalate early. Actual impact also depends on **which data actually moved, recipient permissions, sharing settings, and policy/contract terms**.

### 17.4. Do not overlook non-Internet transfers

A cloud workload can copy objects to a **cross-account private endpoint** or SaaS-to-SaaS integration. Employee proxies will miss those events; inspect **cloud IAM/storage audits and SaaS API logs**.

### 17.5. Do not access destination accounts without authorization

If data is suspected of moving to a personal account, the SOC must never independently access or delete data in that account without authority. Coordinate with **legal/privacy, data owners, vendor response**, and incident processes.

## 18. Correlating with IDS/IPS, EDR, identity, and threat intelligence

### 18.1. What is a signature match?

IDS/IPS alerts when packets/flows match a signature. **A signature alert does not by itself prove successful exploitation**: it may be a probe, benign lab payload, false positive, overly broad rule, or traffic already dropped by a firewall.

### 18.2. Four questions for IDS events

1. What are the signature ID/version/metadata, and what does the **rule logic** actually match?
2. Did the sensor see traffic **before or after the firewall**, unidirectionally or bidirectionally?
3. Where was **alert/drop/reject** enforced; did traffic reach the destination?
4. Do host/app logs show evidence of **successful authentication, process execution, file access, or unexpected service responses**?

### 18.3. EDR adds process lineage

EDR can link sockets to **processes, parent processes, command context, signers, users/devices, and persistence findings** depending on capability. A network alert paired with an EDR process anomaly generally warrants higher scrutiny than an isolated network flow.

**Never assume a validly signed process cannot be abused**, nor that an unsigned process is automatically malicious.

### 18.4. Identity and privileged events

Check:

- IdP sign-in and MFA outcomes, without storing tokens/credentials in the case.
- VPN/ZTNA session assignments.
- Privileged access approvals/JIT events.
- Role/group changes and cloud IAM API actions.
- Authentication successes/failures on involved hosts/apps.

**A valid IdP login does not prove the target app authorized data access.** Separate app authorization evidence is needed.

### 18.5. Threat intelligence

Reputation feeds, known malicious infrastructure, or indicator lists aid enrichment. Before treating them as strong evidence:

- Check **feed timestamps, confidence, TTL, and false-positive history**.
- Check if the IP belongs to **shared CDN/cloud** infrastructure.
- Confirm the indicator matches the **network layer and observation window**.
- Avoid attributing to a threat group from a single IP or fingerprint.

### 18.6. Independent corroboration, not duplicate counting

One network flow copied into three alerts by three sensors is **not three independent pieces of evidence**. Conversely, **an EDR process event + database export audit + proxy upload** offer genuinely independent perspectives.

## 19. Cloud, Kubernetes, service mesh, and distributed telemetry

### 19.1. Cloud egress/ingress does not traverse a single gateway

A VPC/VNet may contain **Internet NAT gateways, private endpoints, peering, load balancers, transit gateways, or service-to-service APIs**. Security groups and subnet ACLs also enforce at points distinct from CNI policies.

When an alert originates in the cloud:

1. Identify **account, region, VPC/VNet, subnet, NIC/ENI, instance/Pod, and cloud role**.
2. Check when route tables/security groups/network ACLs last changed.
3. Correlate cloud flow logs with **cloud API audits and service logs**.
4. Note whether logs show **accepted/rejected traffic** or sampled flows only.
5. Check **IPv6 and private endpoints** if Internet egress monitors see nothing.

### 19.2. Kubernetes attribution

A packet from **10.244.2.17** may have belonged to Pod A at alert time, but that Pod may already be replaced; a current lookup could return a different Pod. Collect:

- **Pod UID, namespace, name, node, and workload controller** at event time.
- CNI/eBPF/OVS policy verdicts or flow logs when available.
- **ServiceAccount/workload identity** and PodSecurity/admission context.
- Service VIP/EndpointSlice and NAT translations, including kube-proxy replacements.
- `hostNetwork`/secondary interfaces and direct-node paths.

### 19.3. Service mesh

In a mesh, proxies or dataplanes report **mTLS peer identity, source/destination service, routing outcome, and authorization verdict**. However:

- Mesh mTLS success does not prove **API user authorization**.
- An HTTP 403 could originate from **mesh policy or the backend**; trace by request ID.
- Not every Pod/port is enrolled in the mesh or governed by the same policy.
- Sidecar/ambient/waypoint modes have differing policy hooks and coverage.

### 19.4. Container/image updates as common false positives

CI/CD rollouts, image pulls, service discovery updates, backup snapshots, autoscaling, and health probes all increase flow counts. Attach **deployment revision, change ticket, and owner** to timelines to distinguish legitimate changes from abuse.

### 19.5. Node-level saturation and background services

A host may exhibit **TCP retries or DNS timeouts** due to node overload, full conntrack tables, or CNI agent faults. Before calling it an attack, check **node metrics, kernel/network errors, and service health** under granted privileges.

## 20. Packet capture collection and evidence preservation

**Packet capture (PCAP)** helps verify flags, packet timing, retransmissions, protocol fields, and network paths. Yet it only captures packets traversing the **exact capture point**, and encrypted TLS data does not magically become plaintext.

### 20.1. Deciding whether PCAP is needed

Not every alert warrants packet capture. Use existing logs when sufficient; consider PCAP if you need to:

- Distinguish **handshake/transport failures** from application errors.
- Verify **direction, retransmissions, NAT, or route asymmetry**.
- Clarify an IDS alert containing packet evidence where parser output is ambiguous.
- Support an authorized forensic workflow.

**PCAPs can contain credentials, cookies, plaintext payloads from non-HTTPS protocols, and personal data.** Capture only within authorized scope, bounded by host/port/time, under controlled retention.

### 20.2. Example inspection of an existing lab PCAP

Commands **only read an existing lab capture file**; they do not start live packet sniffing:

~~~bash
# File assumed to be legitimately generated by the lab: lab-traffic.pcapng.
# Inspect statistics/metadata before diving deeper.
capinfos lab-traffic.pcapng

# Read TCP SYN/ACK/RST to verify connection state.
tshark -r lab-traffic.pcapng \
  -Y 'tcp.flags.syn == 1 || tcp.flags.reset == 1' \
  -T fields -e frame.time -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.flags

# Inspect DNS queries if plaintext DNS packets are actually present in the file.
tshark -r lab-traffic.pcapng \
  -Y 'dns.flags.response == 0' \
  -T fields -e frame.time -e ip.src -e dns.qry.name
~~~

Examples use **Wireshark/TShark and capinfos if installed**. Not every pcapng contains IPv4, TCP, or plaintext DNS; for IPv6, use **ipv6.src/ipv6.dst** and understand capture flags. **Never print full payloads or secrets** onto screens or tickets just to inspect headers.

### 20.3. Minimal capture scope when authorized

If the forensic lead requests a new capture, define upfront:

1. **Exact purpose** and incident ID.
2. Source/destination/port/protocol and time window.
3. Capture point, interface, mirror direction, and topology.
4. Bandwidth and packet-drop/disk-exhaustion risks.
5. File storage permissions, encryption, and retention.
6. How **start/end time, operator, hash**, and transfer chain will be recorded.

Do not capture network-wide traffic, seize host access without authority, or upload captures containing sensitive data to external services.

### 20.4. Chain of custody

When forensic rigor is required, the case record should track:

| Field | Meaning |
| --- | --- |
| Evidence ID | Unique identifier and linked incident |
| Source | System/sensor/interface/capture scope |
| Collector | Person/system collecting and granted privileges |
| Acquisition time | UTC timestamp and time synchronization context |
| Integrity hash | e.g., SHA-256 of the evidence file |
| Storage location | Access-controlled, encrypted vault and retention |
| Transfers | Who received it, when, and for what purpose |
| Transformations | Parser/filter/tool version, preserving the original |

**A hash proves file integrity from the moment the hash was computed; it does not prove the sensor captured every packet or that timestamps were accurate.** Filtered or sliced copies must be kept distinct from original evidence.

### 20.5. Beware of packet reassembly artifacts

Fragmentation, TCP retransmissions, capture drops, out-of-order packets, and TLS/HTTP multiplexing affect stream reconstruction. Never conclude a file transferred completely from a few packets without **application/receiver evidence**.

## 21. SIEM correlation and illustrative queries

Triage can use small, time-bounded aggregations to avoid expensive queries or overloading log systems. The patterns below are **pseudo-SQL over a normalized schema**, not queries guaranteed to run on every SIEM.

### 21.1. Logical schema

~~~text
normalized_network_events(
    timestamp_utc,
    event_id,
    src_ip_original,
    src_port_original,
    dst_ip,
    dst_port,
    transport,
    flow_direction,
    bytes_client_to_server,
    packets,
    connection_result,
    asset_id,
    identity_id,
    sensor_id,
    environment
)
~~~

If **bytes_client_to_server, identity_id, or src_ip_original** are unavailable, leave them NULL/unknown. **Never relabel total bytes as upload bytes** just to populate a dashboard metric.

### 21.2. Detecting sources connecting to many targets

~~~sql
-- PSEUDO SQL, executed on synthetic/authorized analytics datasets.
SELECT
    src_ip_original,
    COUNT(DISTINCT dst_ip) AS distinct_hosts,
    COUNT(DISTINCT dst_port) AS distinct_ports,
    COUNT(*) AS observed_connections
FROM normalized_network_events
WHERE timestamp_utc >= :window_start_utc
  AND timestamp_utc < :window_end_utc
  AND src_ip_original IS NOT NULL
  AND transport = 'TCP'
GROUP BY src_ip_original;
~~~

**Do not automatically label high distinct_hosts as a scan.** Cross-check scanner inventories, backup/monitoring jobs, and TCP outcomes. Missing pre-NAT data causes misattribution.

### 21.3. Aggregating verified upload bytes

~~~sql
-- PSEUDO SQL, using only collector-verified direction fields.
SELECT
    asset_id,
    identity_id,
    dst_ip,
    dst_port,
    SUM(bytes_client_to_server) AS bytes_up_observed
FROM normalized_network_events
WHERE timestamp_utc >= :window_start_utc
  AND timestamp_utc < :window_end_utc
  AND bytes_client_to_server IS NOT NULL
  AND transport IN ('TCP', 'UDP')
GROUP BY asset_id, identity_id, dst_ip, dst_port;
~~~

Before running SUM, **deduplicate identical sessions reported by overlapping sensors** and account for sampling/multiplexing. Never call this sum the **confirmed data exfiltration amount**.

### 21.4. Time-window correlation queries

A triage sequence can use windows like:

~~~text
T-15m..T:
  Network alert triggered

T-30m..T+15m:
  Source asset identity mapping (NAT/DHCP/Pod UID)
  EDR network socket/process events
  IdP/VPN/ZTNA session state
  DNS/Proxy/TLS metadata
  Destination application/cloud audit
  Change calendar and asset owner approvals
~~~

These windows are **starting points**; adjust for log latency, event delays, and threat scenarios. An account token abused over multiple days may require a longer lookback after escalation approval.

### 21.5. Time normalization

- Convert timestamps to UTC while preserving **original timezones** if available.
- Track **ingestion time** separately from **event time**.
- Check node/collector clock drift and NTP status.
- Account for delayed SaaS API audits, batching, and flow expiration.
- Never link events merely because two printed timestamps match when clocks are unsynchronized.

### 21.6. Avoid unbounded searches

Scope **queries** by case and data source. If an organization-wide sweep is needed, state the hypothesis and obtain authorization per the IR process rather than pulling all traffic or user records indiscriminately.

## 22. Triage records: checklists and reporting standards

A case handed off to another responder must clearly separate **observed fact**, **inference**, **unknown**, **decision**, and **next action**.

### 22.1. Sample case record

~~~yaml
networkIncidentTriageCase:
  caseId: LAB-NET-00042
  sourceAlertId: LAB-NET-00042
  status: investigating
  priority: P2-example-only
  assignedTeam: soc-network-triage
  firstSeenUtc: "2026-11-28T02:00:00Z"
  lastSeenUtc: "2026-11-28T02:15:00Z"
  detection:
    rule: large-outbound-deviation-v3
    detectorSeverity: medium
    signal: outbound-volume-above-role-baseline
  scope:
    environment: synthetic-training-lab
    sourceAsset: unresolved
    sourceIdentity: unknown
    destinationIp: 203.0.113.42
    destinationAccount: unknown
    affectedBusinessService: under-review
  observedFacts:
    - flow-collector-recorded-verified-client-to-server-bytes
    - destination-tcp-443
  hypotheses:
    - authorized-backup-or-build
    - unauthorized-data-transfer
    - telemetry-or-nat-misattribution
  unknowns:
    - user-or-workload-at-event-time
    - destination-tenant-account
    - source-data-classification
    - actual-upload-completion
  evidence:
    - id: flow-event-001
      source: lab-flow-collector-01
      integrity: exported-and-hashed-per-lab-procedure
  decision:
    confidence: low
    impactIfTrue: high
    action: enrich-and-escalate-if-confirmed
  nextSteps:
    - resolve-nat-dhcp-or-workload-identity
    - check-approved-business-transfer
    - correlate-endpoint-and-proxy-logs
  privacy:
    no-credentials-in-case: true
    retention: follow-approved-policy
~~~

This YAML is a **vendor-neutral synthetic record**, not a SIEM or incident-management API config. Missing fields remain **unknown**, avoiding guesses from IPs/domains.

### 22.2. Pre-decision checklist

| Question | Status to record |
| --- | --- |
| Did the alert actually occur? | Confirmed observation / parser issue |
| Does the sensor see the right traffic path? | Vantage and visibility limits |
| Is source identity verified? | Verified / suspected / unknown |
| Is destination/resource verified? | Service, account/tenant if available |
| Are baselines and business changes relevant? | Matched / not matched / unknown |
| Is there independent corroborating evidence? | EDR, IdP, DNS, proxy, app, cloud |
| Did the traffic succeed? | L4 / TLS / app outcomes distinguished |
| Is impact/activity ongoing? | Scope and urgency |
| Is there authority for immediate containment? | Playbook/approval/owner |
| Is evidence preserved? | Source, timestamp, hash if needed |

### 22.3. Writing accurate conclusions

Example of what **not** to write:

> User-42's machine sent 1.2 GB of customer data to a hacker over HTTPS.

If evidence comes only from a flow collector, write instead:

> The collector recorded a TCP/443 flow of approximately 1.2 GB client→server during the stated window, exceeding baseline. Source user, data classification, and destination account remain unverified. Requested NAT/EDR/proxy correlation and data owner review.

### 22.4. Keep secrets out of tickets

Avoid pasting **access tokens, cookies, SSH keys, private keys, passwords, raw PII, or file payloads** into incident tickets or unprotected chat. If sensitive evidence must be retained, store it in a dedicated vault with ACLs, encryption, retention, and access auditing.

## 23. Escalation and containment: matching actions to certainty

Triage determines **which team holds response authority and what should be done**; it does not empower analysts to arbitrarily alter production firewalls, isolate hosts, or disable users without policy/approval.

### 23.1. Operational role separation

| Role | Responsibility |
| --- | --- |
| **SOC L1/Triage** | Intake, verify, enrich, case record, initial priority |
| **SOC L2/Incident analyst** | Deeper correlation, hypotheses, forensic coordination |
| **Network/SRE** | Firewall/route/LB/DNS diagnostics and approved infrastructure changes |
| **Endpoint/Identity team** | Authorized EDR containment, account/token revocation |
| **Cloud/Kubernetes team** | Controlled CNI/cloud IAM/network policy, Pod/node changes |
| **Application/Data owner** | Workflow verification, data class, business authorization/impact |
| **Incident commander** | Prioritization, coordination decisions, stakeholder/communications |
| **Legal/Privacy** | Notification obligations, evidence confidentiality, privacy compliance |

### 23.2. Risk-calibrated mitigation options

- **Block specific destination/port** when backed by evidence and appropriate firewall policy.
- **Quarantine a single endpoint/workload** rather than locking an entire subnet on suspected compromise.
- **Revoke a specific token/session or role** rather than disabling an entire organization.
- **Upstream rate-limit/WAF/DDoS mitigation** for availability events.
- **Disable a specific external share or cloud IAM grant** under granted privileges.
- **Isolate backup, identity, or management servers** only after assessing operational consequences.

### 23.3. Blast-radius and rollback checks

Before making changes, document:

1. Which user groups/services will be impacted?
2. Which **source/destination/protocol/port/zone/IP family** does the rule target?
3. Are there backends sharing the same IP/CDN or NAT?
4. What legitimate traffic might be blocked?
5. How will deny effectiveness and customer error impact be observed?
6. Who approves and when is rollback triggered?

Do not block a shared cloud-hosting IP over one event if it serves multiple legitimate apps without assessing the impact.

### 23.4. When a threat is causing immediate harm

Follow existing emergency procedures: **escalate priority to the incident commander/IR** and deploy containment within delegated authority; do not wait for every single log before notifying. Simultaneously preserve minimal evidence where feasible.

### 23.5. Post-containment verification

A control is effective when:

- The suspected flow is **clearly blocked or reduced at the intended point**.
- Legitimate systems suffer no unapproved disruption.
- No **alternate bypass paths** remain: VPN, IPv6, cloud private routes, NodePort, alternate proxies.
- Abused accounts/credentials no longer hold privileges.
- Logs and the case timeline record the change, owner, evidence, and rollback.

## 24. Decision workflows and bounded automation

Automation helps **standardize enrichment, deduplication, asset lookups, and baseline retrieval**, shortening triage time. However, high-risk actions must be gated by authority, confidence, and impact.

### 24.1. Defensive triage pseudocode

~~~text
function triageNetworkAlert(alert):
    validateSourceSchemaAndClock(alert)
    if isConfirmedParserError(alert):
        return CLOSE_FALSE_POSITIVE_WITH_EVIDENCE

    related = findExistingCasesUsingTrustedKeys(alert)
    if isExactDuplicate(alert, related):
        return LINK_TO_EXISTING_CASE

    facts = normalizeObservedFlowFields(alert)
    scope = resolveAssetAndIdentityAtEventTime(facts)
    baseline = getRoleAndServiceBaseline(scope, alert.window)
    enrichment = correlateAuthorizedTelemetry(
        facts, scope, dns, firewall, edr, identity, proxy, cloud, app
    )

    findings = explainDifferencesFromBaseline(
        observedFacts=facts,
        businessContext=baseline,
        corroboration=enrichment
    )
    unknowns = recordMissingAndUnreliableFields()

    impact = assessAssetCriticalityAndPossibleImpact(scope, findings)
    confidence = assessEvidenceQualityAndIndependence(findings)
    urgency = assignPriorityWithOrganizationPolicy(
        impact, confidence, observedActivityStillActive()
    )

    case = createEvidenceLinkedCase(
        observed=facts,
        inferred=findings,
        unknown=unknowns,
        priority=urgency
    )

    if confirmedAuthorizedWorkflow(case):
        return CLOSE_BENIGN_WITH_OWNER_AND_TUNING
    if immediateHarmLikelyAndAuthorizedEmergencyCriteriaMet(case):
        escalateToIncidentCommander(case)
        return REQUEST_APPROVED_CONTAINMENT
    if credibleConcern(case):
        return ESCALATE_FOR_INVESTIGATION
    return MONITOR_AND_COLLECT_BOUNDED_EVIDENCE
~~~

### 24.2. What automation must not assume

- Do not mark **data exfil confirmed** solely from high byte counts.
- Do not attribute a user from a **shared NAT public IP**.
- Do not assume **TLS SNI is always visible** with ECH or missing TLS 1.3 metadata.
- Do not treat an IDS signature **block** as proof of successful exploitation.
- Do not equate a **DNS query** with an HTTP connection.
- Do not auto-lock users solely on an anomaly score lacking evidence.

### 24.3. Rule governance

Every automation/rule needs an **owner, version, test cases, approval, exception process, timeout, data retention, metrics, and rollback**. Actions like endpoint isolation, IAM revocation, or cloud firewall updates require an **explicitly authorized playbook** and auditing.

### 24.4. When automated response must stop

Require human approval or the incident commander when:

- Broad subnets, shared proxies/CDNs, or core infrastructure would be blocked.
- Identity providers, database backups, or critical workloads would be affected.
- Event identity/data sources are unreliable.
- Policy actions could trigger data loss or outages.
- Incidents involve legal obligations or personnel investigations.

## 25. Runbook: high outbound HTTPS alert from a production application

**Simulated scenario:** SIEM reports application server **10.20.4.17** sent roughly **1.2 GB client→server over TCP 443** to a public address within 15 minutes. The alert is medium priority, and systems remain healthy. The on-call analyst does not yet know whether this is a valid backup or unauthorized data transfer.

### 25.1. Step 1 – Verify the event

1. Check **flow start/end, direction, units, sampling, and duplicates**.
2. Cross-check **firewall accept/deny and actual NAT translations**.
3. Confirm the server was indeed the **application server at event time** via asset/cloud inventory.
4. Inspect **sensor vantage** and which proxies/NATs traffic could traverse.
5. Note unobserved data: **HTTP method, file names, tenant account, data class**.

If the collector actually logged bidirectional total bytes or the source IP is a shared NAT, **lower attribution confidence** and stop asserting "server uploaded 1.2 GB" as fact.

### 25.2. Step 2 – Identify the workflow

Ask the application owner/SRE:

- Was a backup, scheduled export, build artifact, patch/update, or data sync running then?
- Which service account, deployment revision, and job schedule generated the traffic?
- Were there recent DNS/CDN/provider account changes?
- Is the approved destination the **right SaaS tenant/cloud account** rather than just the provider domain?
- Is there a business transfer ticket/contract/data owner approval?

You do not need to send full packet captures to a business owner when verifying a ticket or application log suffices.

### 25.3. Step 3 – Correlate telemetry

| Signal | Source | Interpretation |
| --- | --- | --- |
| Process opening TCP 443 socket | EDR/node/app | Ties traffic to process or workload |
| Data export/read preceding connection | DB/object/file audit | Possible related data source |
| Target storage account | Proxy/SaaS API | Distinguishes enterprise vs personal accounts |
| Upload completion | Application/SaaS object audit | Stronger proof of completed transfer than L4 |
| Prior cloud IAM change | Cloud audit | Possible new permission grant |
| Other EDR alerts | Endpoint telemetry | Elevates process/session risk |
| Alternate proxy/VPN/IPv6 paths | Network inventory | Rules out out-of-sensor paths |

### 25.4. Step 4 – Decision

**Branch A: Authorized transfer.** Approved backup job, right identity, right destination account, matching data class and time window. Record benign true positive; tune baseline by **job/owner/destination** without allowlisting all HTTPS.

**Branch B: Suspicious, insufficient evidence.** Only high flow volume to a generic cloud target. Keep case in investigating status, collect app/identity/audit context, and do not declare exfiltration.

**Branch C: Credible unauthorized transfer.** Sensitive data read/export + unauthorized account + upload success + no approval, potentially ongoing. Escalate to IR, propose **blocking the account/destination or revoking the specific identity** per authority; determine data scope and legal/privacy obligations.

### 25.5. Step 5 – Post-containment

- Verify unauthorized transfers ceased via **network/proxy/SaaS logs**.
- Check for **cloud private endpoint, IPv6, or VPN bypasses** applicable to the case.
- Avoid disrupting legitimate out-of-scope backups.
- Preserve evidence and record owner/rule/version/timestamps.
- Open follow-ups to fix **excess permissions, tenant restrictions, and logging gaps**.

## 26. Case study: DDoS or legitimate traffic spike?

An e-commerce API jumps from **3,000 req/s to 20,000 req/s** within minutes, while p99 latency spikes and HTTP 503s appear. The WAF reports elevated rule matches. The network team receives a **Possible DDoS** alert.

### 26.1. Initial data

~~~json
{
  "synthetic": true,
  "case_id": "LAB-AVAIL-001",
  "time": "2026-11-28T02:30:00Z",
  "public_service": "api.shop.example.test",
  "requests_per_second_baseline": 3000,
  "requests_per_second_observed": 20000,
  "http_503_rate": 0.18,
  "affected_component": "public-api-gateway",
  "waf_rule_matches": "elevated",
  "source_distribution": "multiple-geographic-regions",
  "known_business_change": "campaign-launch-under-review",
  "interpretation": "availability-risk-not-attributed"
}
~~~

### 26.2. Competing hypotheses

1. **Legitimate campaign traffic** from a marketing launch outstripping capacity.
2. **Client retry storm** from a buggy SDK or backend 503s triggering aggressive retries.
3. **Bot/abusive application traffic** creating abnormal load.
4. **Network-layer DDoS** hitting the listener.
5. **Monitoring error** from a collector change or duplicate metrics.

### 26.3. Ordered investigation

1. Verify whether request counts/bytes match consistently across **CDN/LB, gateway, and backend**.
2. Ask marketing/release owners about **launch tickets and load forecasts**.
3. Inspect top paths, response codes, request methods, and user session patterns (within log scope).
4. Check backend CPU, connection pools, database saturation, and error budgets.
5. Inspect WAF **rule verdicts**, false-positive rates, and geographic distribution.
6. Check retry metrics, client versions, and whether the application is self-looping.
7. Examine **single-source vs distributed** traffic volume, without using geography as sole evidence.
8. Evaluate rate-limit scope: does per-user/token/IP fit the NAT/proxy context?

### 26.4. Decision and response

If the backend is severely overloaded, prioritize restoring **availability** per playbook. Measures may include **upstream mitigation, valid autoscaling, caching, controlled rate limits, disabling a faulty release, or retry backoff**. Do not wait to prove every request is malicious before mitigating service degradation.

**For legitimate traffic falsely blocked by WAF**, tune the specific rule with evidence rather than disabling the entire WAF. For a confirmed volumetric attack, coordinate with the DDoS provider and incident commander.

### 26.5. Illustrative case conclusion

Following correlation, investigation finds **legitimate campaign traffic** compounded by a **client retry bug** amplifying load. The case is classified as a **benign traffic spike with an availability incident**: no evidence of DDoS, yet an operational incident requiring remediation. This demonstrates that **not every network-anomaly incident is a security attack**, and still requires corrective action.

### 26.6. Lessons learned

- Sync marketing/release calendars with SOC/SRE.
- Monitor retries/backoff, rate limits, and backend saturation.
- Keep separate evidence for **request load, WAF decisions, and service health**.
- Base severity criteria on **user impact**, not alert frequency alone.
- Run positive and negative tests on WAF/rate limits after tuning.

## 27. Case study: increased RDP/SMB access after a VPN session

A VPN gateway logs a user signing in from a newly registered device. Minutes later, the firewall observes the same assigned VPN IP opening multiple connections to systems in the admin subnet over TCP 3389 and 445. An NDR rule raises a **Possible lateral movement** alert.

### 27.1. Initial facts

~~~text
Alert ID:           LAB-LATERAL-014
VPN assigned IP:    10.77.0.42
Source identity:    unverified until session correlation
Target zone:        restricted-admin-lab
Ports observed:     TCP 3389 / TCP 445
Host auth outcome:  unknown
Change ticket:      not yet checked
EDR signal:         pending
Environment:        authorized synthetic lab
~~~

The ports indicate **common services**, not confirmation of successful Windows host access.

### 27.2. Separating three layers

| Layer | Observations needed | Do not infer |
| --- | --- | --- |
| VPN | IdP/MFA, assigned IP, device, session ID | Every flow is definitely interactive user activity |
| Network | Source→targets/ports, SYN/ACK/reset, firewall verdict | Successful RDP/SMB login |
| Host/app | Windows/SSH auth events, PAM tickets, EDR processes | Every login is unauthorized activity |

### 27.3. Two hypotheses

**Benign hypothesis:** An administrator is performing scheduled **inventory/patching** from a managed device via an approved PAM/bastion.

**Risk hypothesis:** A compromised user account/session or endpoint is attempting unauthorized administrative access, potentially leading to lateral movement.

### 27.4. Method to differentiate

1. Map the assigned VPN IP by **session timestamp**, not current state.
2. Identify device ID, posture, and MFA/session authentication.
3. Check tickets/PAM approvals and authorized target lists.
4. Record network outcomes (SYN-only, established, denied).
5. Inspect host auth logs to separate **login success from failure**.
6. Inspect EDR on the source for **process lineage and user context**.
7. Check for similar activity across additional destinations/users.
8. Check for newly granted privileged roles/groups or policy changes.

### 27.5. Hypothetical response

If tickets and host logs confirm authorized patching, close as **benign with evidence** and update scan/maintenance correlation. If **unauthorized successful privileged login** or process compromise is found, escalate to IR and propose **revoking the session/credential, isolating the specific endpoint, and protecting targets** per authority.

### 27.6. Lesson learned

An "RDP/SMB spike" alert lives at the **network layer**. Confirming **lateral movement** requires combining identity, authentication, host activity, and business context. Blocking port 445 across production based on one alert can break AD/file-sharing workloads.

## 28. Authorized lab triage test matrix

The scenarios below use only **synthetic logs, test endpoints, authorized lab PCAPs, and non-sensitive data**. Never scan third-party servers, launch DDoS, exfiltrate real data, hijack sessions, or run real exploits. Cases involving scans, malware-like activity, exfiltration, or DDoS should be **simulated using bounded test records/traffic** rather than real attacks.

### 28.1. Test cases

| Code | Scenario | Expected triage outcome |
| --- | --- | --- |
| T-01 | Alert has complete source/destination/timestamp | Intake and case ID created accurately |
| T-02 | Collector renames bytes field before parser update | Parser issue detected; do not infer data exfil |
| T-03 | Same flow seen by 2 sensors | Deduplicated, traffic volume not doubled |
| T-04 | Event UTC time differs from ingestion time | Timeline separates both timestamps accurately |
| T-05 | Source IP is shared public NAT only | Identity=unknown until NAT mapping is obtained |
| T-06 | Pre-NAT + source port + timestamp match NAT event | Linked to right endpoint with justified confidence |
| T-07 | DHCP lease changed owner after alert time | Look up source at event time, not current owner |
| T-08 | VPN pool IP assigned to another user later | Distinguish VPN session IDs and timestamps |
| T-09 | IPv6 temporary address on same lab endpoint | Correlate IPv6/device properly; do not infer from IPv4 |
| T-10 | Pod IP reused after redeployment | Use Pod UID/namespace/node at event time |
| T-11 | Large server backup with change ticket | Benign true positive with approved workflow |
| T-12 | Developer publishes artifact on schedule | Role/process baseline reduces false positive |
| T-13 | Unscheduled large laptop upload, unknown tenant | Suspicious/needs enrichment; do not declare exfil yet |
| T-14 | Restricted lab file uploaded to unapproved test account with audit success | Raise confidence and escalate per policy |
| T-15 | Small Secret lab file sent to unapproved test account | Do not ignore due to low volume |
| T-16 | 1 GB flow with unknown client-to-server direction | Do not label 1 GB as confirmed upload |
| T-17 | DNS query to new domain with no network flow | Do not assert a connection occurred |
| T-18 | CoreDNS queries rise due to search-domain/ndots | Separate retry/search behavior from abuse |
| T-19 | DNS SERVFAIL spike from upstream resolver outage | Network/availability incident, do not infer DNS attack |
| T-20 | Approved DoH resolver used by approved app | Document visibility limit, do not auto-flag malicious |
| T-21 | TLS 1.3 passive record lacks server certificate | Do not fabricate cert evidence from ciphertext |
| T-22 | ECH-enabled lab traffic hides true SNI | Detection does not rely on passive true hostname |
| T-23 | CONNECT-only proxy log for HTTPS | Do not infer HTTP POST/file content |
| T-24 | Multiple HTTP/2 requests over one TLS flow | Do not equate one flow with one upload |
| T-25 | UDP 443 test traffic | Log transport/protocol by evidence, do not assume 100% HTTPS |
| T-26 | Multiple TCP SYNs to hosts in lab scanner scope | Match against scanner ticket and source identity |
| T-27 | Scan-like pattern from host outside scanner inventory | Escalate/enrich, do not conclude exploit success |
| T-28 | Many SYNs without SYN-ACK due to asymmetric route | Check vantage/return path before concluding |
| T-29 | TCP handshake succeeds but application returns 403 | Separate network reachability from app authorization |
| T-30 | Failed SSH logins from unauthorized host | Correlate host logs/identity with network flow |
| T-31 | RDP connections from bastion on patch schedule | Benign with PAM/ticket evidence |
| T-32 | RDP connections from new endpoint, out-of-scope privileged login success | Escalate incident and consider containment |
| T-33 | Beacon-like interval from approved monitoring agent | Baseline/process owner explains it |
| T-34 | Recurring outbound connections + unrelated EDR alert | Investigate with appropriate priority |
| T-35 | Flow to cloud CDN IP with shifting reputation | Do not label malware from IP reputation alone |
| T-36 | Public API request spike coinciding with marketing campaign | Distinguish legitimate traffic from abuse |
| T-37 | Retry storm from client SDK bug | Availability case, fix retry/backoff |
| T-38 | CDN/WAF blocks requests; backend records nothing | Confirm edge deny, do not infer exploit |
| T-39 | WAF rule false positive breaks customers | Review rule, canary, and scope-accurate rollback |
| T-40 | DDoS-like synthetic metrics degrade availability | Escalate SRE/network/IR per severity |
| T-41 | Cloud private endpoint copies sample object cross-account | Rely on IAM/object audit, not just Internet gateway |
| T-42 | SaaS-to-SaaS transfer test absent from office firewall | Recognize coverage gap and check SaaS API logs |
| T-43 | Anomalous Kubernetes Pod egress behind shared node NAT | Correlate CNI flow with Pod UID/workload identity |
| T-44 | Kubernetes `hostNetwork` traffic bypasses Pod policy | Document host-specific coverage limit |
| T-45 | Firewall flow count jumps due to sampling config | Verify schema and multiplier |
| T-46 | Lab PCAP has packet drops or missing reverse direction | Do not draw conclusions from incomplete stream |
| T-47 | Two alerts share source IP via NAT across unrelated apps | Do not merge cases solely on NAT IP |
| T-48 | High-impact asset with weak evidence | Prioritize early enrichment without auto-blocking |
| T-49 | Confirmed malicious-like lab event with simulated containment | Proper escalation, owner, evidence, and rollback |
| T-50 | Playbook attempts blocking shared CDN IP | Enforce blast-radius/human approval gate |
| T-51 | User/device disabled mid-session in test | Measure actual session termination and logs |
| T-52 | Source logs accidentally contain test credentials | Redact and handle properly; keep out of tickets |
| T-53 | Evidence export hashed, copied, and filtered | Track original/derivative separately, chain of custody |
| T-54 | Triage workflow has duplicate alarms and parser issue | MTTT improves without missing true cases |
| T-55 | Rule tuning cuts false positives but fails negative test | Block deployment when security acceptance fails |

### 28.2. Acceptance requirements

For each test, report at a minimum:

1. **Authorized environment/scope**, test owner, and case ID.
2. Detector/rule version, sensor vantage, and original event link.
3. Source/destination fields and **semantics of IP/NAT/bytes/timestamps**.
4. Asset/user/workload identity at event time, with confidence.
5. One benign hypothesis and one suspicious hypothesis where applicable.
6. Corroborating sources or reason for absence.
7. **Observed facts / inferred findings / unknowns** separated clearly.
8. Severity/priority and rationale.
9. Decision: close/monitor/investigate/escalate/approved containment.
10. Evidence integrity/privacy handling and next review point.

### 28.3. What must negative tests prove?

A detector is weak if it only catches **benign volume increases** while missing **policy-violating low-byte access**, or if it blocks every backup job. Test that:

- **True suspicious activity** is prioritized appropriately.
- **Benign spikes** are verified rather than indiscriminately contained.
- **Missing telemetry** is flagged unknown and generates a collection task.
- **NAT/Pod-IP misattribution** is caught before conclusions are drawn.
- **Security controls** are not inadvertently bypassed after tuning.

### 28.4. Measuring process effectiveness

| Metric | Meaning |
| --- | --- |
| **MTTA** – Mean Time to Acknowledge | Time to pick up an alert |
| **Time to initial triage decision** | Time to initial classification |
| **MTTD** – Mean Time to Detect | Lag from activity to detection |
| **MTTC** – Mean Time to Contain | Lag until effective containment |
| **False-positive rate/precision** | Rule accuracy across reviewed cases |
| **Escalation accuracy** | Escalated cases with solid evidence and right targets |
| **Attribution coverage** | % of events mapped to accurate asset/user/workload |
| **Telemetry visibility gaps** | Unseen DNS/TLS/IPv6/cloud/private endpoint paths |
| **Duplicate alert ratio** | Noise from overlapping rules and sensors |
| **Case documentation completeness** | Handoff and audit readiness |
| **Business impact from false containment** | Decision and rollback quality |

**Metrics can be distorted if definitions or data sources are inconsistent.** For example, reducing alert counts by disabling logging is not an improvement in detection.

## 29. Common pitfalls and self-check questions

### 29.1. Pitfalls to avoid

| Pitfall | Why it is dangerous | Alternative |
| --- | --- | --- |
| "High Alert = High Incident" | Detector severity ignores asset/context | Separate confidence, impact, and priority |
| "Traffic spike equals attack" | Backups, campaigns, retries, deploys create spikes | Baselines + change/owner review |
| "No logs means no traffic" | Blind spots, sampling, alternate paths | Document visibility limits and check paths |
| "NAT IP is user identity" | Many endpoints share a public IP | Time-aligned NAT/DHCP/IdP/EDR correlation |
| "Current Pod IP was Pod at alert time" | IPs are reused | Pod UID and time-based workload inventory |
| "Bytes_out always means upload bytes" | Interface/sensor semantics differ | Verified client-to-server direction |
| "TCP 443 flow means HTTP POST" | TLS payload encrypted; port does not prove app | Proxy/app L7 evidence |
| "Successful TCP handshake means login succeeded" | L4 does not verify auth | Host/application authentication logs |
| "DNS query means server request happened" | Resolution may not be followed by a connection | Flow/proxy/app corroboration |
| "TLS 1.3 always exposes server certificate" | Handshake certificate is encrypted | Respect protocol version and vantage |
| "ECH still reveals true hostname" | Outer SNI can differ from real target | Alternate endpoint/proxy telemetry |
| "Bad reputation proves malware" | Shared hosting and stale feeds | Corroborate process/behavior/source |
| "Periodic heartbeat must be C2" | Monitoring/license checks are also periodic | Process, owner, baseline, and EDR |
| "RDP/SMB connections = lateral success" | Port reachability differs from authentication | PAM/host auth and EDR evidence |
| "IDS signature = successful exploit" | May only observe a probe or dropped packet | Host/application aftermath |
| "Proxy CONNECT shows URL/body" | Tunnel-only mode does not decrypt | Record visibility accurately |
| "Block entire CDN IP to stop one flow" | Many apps share that IP | Narrow rule and blast-radius review |
| "NAT traffic always hits Internet SWG" | Cloud/private/IPv6/VPN routes differ | Inventory network paths |
| "High DDoS dashboard means block all sources" | Legitimate spikes and false positives | SRE + WAF/DDoS provider policy |
| "Low asset criticality means ignore signals" | Could be staging foothold/lateral path | Assess exposure/relationships/context |
| "A model score replaces investigation" | Bias, stale baselines, missing data | Explainable evidence/human review |
| "No need to keep original evidence" | Hard to audit parsers/filters or chain of custody | Original + derivative + hash |
| "Capture full PCAP company-wide" | Extreme privacy/credential/capacity risk | Bounded capture and approval |
| "Containment is always good, no rollback needed" | Can break backups/identity/core services | Owner, impact, narrow change, rollback |
| "Tuning down alert volume equals success" | May drop true-positive detections | Positive/negative acceptance tests |
| "App 403 means firewall blocked it" | Could be mesh/app authz | Layer-specific policy verdict |

### 29.2. Review questions

**Q1.** Why is a single alert not yet an incident?  
*Hint:* An alert is only a signal; it requires context, impact evaluation, and organizational response criteria.

**Q2.** How do confidence and severity differ?  
*Hint:* One expresses certainty of evidence; the other expresses potential impact if the hypothesis is true.

**Q3.** Does a large TCP flow over port 443 prove a file upload?  
*Hint:* No. You need direction, proxy/app events, transfer completion, and data evidence.

**Q4.** Why must time-aligned NAT mappings be used rather than just public IPs?  
*Hint:* Shared NAT aggregates multiple endpoints, and port translations rotate over time.

**Q5.** If you see only one packet direction due to asymmetric routing, can you conclude there was no response?  
*Hint:* No. Verify capture vantage and the return path.

**Q6.** What does a DNS query to an unfamiliar hostname confirm?  
*Hint:* Only that the sensor observed the query—not necessarily a connection or transfer.

**Q7.** Why can SNI not always be relied upon as the true hostname?  
*Hint:* TLS visibility, ECH, and proxy-side connection behavior.

**Q8.** Does an IDS signature match prove exploit success?  
*Hint:* No. Check firewall disposition, host/app logs, and actual outcome.

**Q9.** When many SSH/RDP attempts are observed, which sources confirm login success?  
*Hint:* Authentication/PAM/host logs and EDR process records.

**Q10.** Why does a reputable cloud provider domain not guarantee a transfer is legitimate?  
*Hint:* Unapproved tenants/accounts and unauthorized data movement.

**Q11.** What role do business SLOs play during a DDoS alert?  
*Hint:* Availability/latency and customer impact drive urgency.

**Q12.** Can a current Pod IP identify which Pod triggered an alert last week?  
*Hint:* IPs are reused; check Pod UID/node/time.

**Q13.** Why preserve the original PCAP?  
*Hint:* Parsers/filters change; needed for chain of custody and integrity.

**Q14.** When should you escalate immediately even if confidence is low?  
*Hint:* Critical assets, active harm/availability impact, or IR emergency criteria.

**Q15.** Why avoid auto-blocking a CDN IP from a single alert?  
*Hint:* Shared hosting, business blast radius, and false positives.

**Q16.** If an alert lacks user identity, may you fill in a name from the public IP?  
*Hint:* No; mark unknown and enrich with NAT/IdP/EDR mappings.

**Q17.** How does a benign true positive differ from a false positive?  
*Hint:* A real signal matching a rule from a legitimate workflow vs a faulty detector/parser.

**Q18.** Why do fewer alerts not necessarily mean better detection?  
*Hint:* Could stem from disabled logging or rules missing real threats.

**Q19.** Are Zero Trust/VPN logs enough to know which data was exported?  
*Hint:* You need application/database/SaaS audits and authorization context.

**Q20.** What information groups belong in a complete triage case?  
*Hint:* Observed, inferred, unknown, confidence, priority, decision, evidence, and owner/next action.

### 29.3. Architecture and workflow exercise

An organization runs **two data centers, a production Kubernetes cluster, a cloud VPC, VPN/ZTNA users, a public API, and an ERP/database system**. The SOC receives simultaneously:

- Alert A: an application Pod's outbound HTTPS spikes 8x.
- Alert B: a VPN client tries multiple RDP/SMB connections to the admin subnet.
- Alert C: public API request rate rises alongside latency and HTTP 503s.
- Alert D: CoreDNS queries spike with many NXDOMAINs.

Perform the following:

1. Identify **asset owners, network paths, and trust boundaries** for each alert.
2. Separate **source identity, destination, protocol, timestamps, byte direction, and NAT**.
3. List at least **three benign explanations** and **three risk explanations** per alert.
4. Diagram sensor coverage: **EDR, IDS/IPS, flow, DNS, proxy, IAM, cloud audit, CNI, application**.
5. Specify which fields are **unobservable** due to TLS/collector/identity limits.
6. Design enrichment within an appropriate time window with clock drift handling.
7. Assign confidence and priority separately per case and justify why.
8. Define required evidence before calling a flow **data exfiltration, lateral success, or DDoS**.
9. Write pseudo-SQL aggregating flows or verifying identity mappings from authoritative sources.
10. Determine when PCAP is needed and its approved capture scope.
11. Propose at least **two narrow containment options** for each high-risk scenario.
12. Describe the impact/rollback of a firewall rule, session revocation, and rate limit.
13. Build a case record template containing **facts, inference, unknowns, owner, priority, evidence**.
14. Write at least **10 positive/negative tests** using synthetic records.
15. Propose telemetry/alert-tuning improvements with before-and-after KPIs.

**Passing criteria:** triage decisions rely on trustworthy source data, clear rationale, and sufficient evidence for handoff; never declare incidents/exfiltration from one signal alone; actions impacting production obey authorization and risk review.

## 30. Key takeaways

- **Triage is the structured decision step between detection and incident response.** An alert is not automatically an incident.
- **Separate observed facts, inferred findings, and unknowns**; never fill in users, HTTP methods, or data classes from unobserved fields.
- **Confidence differs from impact/severity/priority.** An uncertain signal on a critical asset may still require rapid inspection.
- **Sensor placement and schema comprehension** matter more than pretty dashboards: flow direction, NAT, sampling, packet loss, and timezones can flip conclusions.
- **Baselines must match role, app, time, data, destination, and change context**, never a single enterprise-wide bandwidth limit.
- **NetFlow/firewall, DNS, TLS, proxy, IDS/IPS, EDR, IdP, cloud/Kubernetes, and application logs** provide different puzzle pieces; no single source answers everything.
- **A TCP handshake, DNS query, IDS signature, or TLS connection does not prove data access or successful exploitation.**
- **TLS 1.3/ECH/HTTP/3 affect visibility**, so never assume passive sensors always see certificates, true SNI, or HTTPS request bodies.
- **Source attribution must use event-time NAT/DHCP/VPN/EDR/Pod UID mappings**; shared or reused public/Pod IPs are not user identities.
- **Scans, beacon-like traffic, lateral movement, DoS, and HTTPS exfil all have benign explanations to check**, alongside operational risk assessment.
- **PCAP is bounded evidence**, requiring approved capture scope, protection of sensitive data, preservation of originals, and chain of custody when needed.
- **Containment must be proportional to certainty and impact**, with an incident owner, authorization, rollback plan, and bypass checks.
- **Fewer alerts do not equal better security**; tuning must maintain positive/negative tests and track visibility gaps, false positives, and business impact.
- **Good triage reports state what is known, unknown, why prioritized, and next steps**, letting SOC/IR/SRE coordinate without duplicating investigation.
- **Test only in labs with synthetic data or authorized systems**; never scan, exploit, flood, or collect sensitive data out of scope.
