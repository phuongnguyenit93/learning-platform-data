# Intrusion Detection System (IDS): Detecting Intrusions in Network Systems

An **Intrusion Detection System (IDS)** is a system that monitors activities on a network or host to **detect signs of attack, policy-violating behavior, or anomalous activity**, and then generates notifications and evidence for investigation. An IDS helps security teams identify certain activities that firewalls, VPNs, or authentication mechanisms only control according to other criteria.

In the **IDS and IPS** chapter of the **SECURITY_NETWORK_SECURITY** module, an IDS should be understood as a **detection layer** that complements segmentation, firewalls, VPNs, access control, DNS protection, Wi-Fi, and the cloud. It does not make a network secure on its own: the value of an IDS depends on **observation points, the types of data collected, detection rule quality, alert analysis capabilities, and response procedures**.

This lesson helps learners distinguish IDS from IPS and NIDS from HIDS, explain how sensors process events, plan network coverage, read and verify alerts, reduce false positives, recognize false negatives, and integrate IDS into a defense-in-depth architecture.

## 1. What Problem Does an IDS Solve?

Suppose a firewall allows application hosts to connect to an internal API over TCP/443. This policy is valid for business operations. However, a compromised application host can still send anomalous requests to the API over the **already-permitted path**. An L3/L4 firewall typically does not know whether such a request exhibits vulnerability exploitation, brute forcing, or unusual data transfer.

An IDS can monitor relevant signals at points with sufficient visibility, for example:

- A new source repeatedly attempting to connect to many ports or many hosts within a short time.
- A network flow containing a payload pattern matching a known attack signature, if the sensor can inspect the relevant content.
- A host suddenly contacting a management machine that is not in its normal dependency map.
- A service experiencing a sharp spike in consecutive authentication failures, if the IDS integrates relevant logs.
- A workstation sending DNS queries at a frequency or structure very different from its baseline.
- A server initiating unusual outbound connections immediately after a suspicious host event.

**An IDS raises signals that require investigation, not an absolute attack confirmation machine.** A sensor's data may be incomplete or distorted by encryption, NAT, packet loss, mirror configuration, and sensor placement.

### 1.1. Detection Differs from Prevention

| Capability | IDS | IPS |
|---|---|---|
| Primary goal | Detect and alert on suspicious activity | Detect and potentially block activity according to policy |
| Typical placement | Out-of-band, receiving mirrored/TAP traffic; or an agent on a host | Inline in the traffic path or at an enforcement point |
| Typical output | Alerts, events, metadata, packet evidence | Alerts along with drop, reject, reset, block, or other actions |
| Impact on traffic | A passive IDS typically does not drop packets | Blocking decisions can alter live traffic |
| Operational risks | Missed detections, alert noise, sensor overload | All detection risks plus the risk of mistakenly blocking legitimate services |
| Conditions for effectiveness | Sensor sees sufficient data, good detection and triage | In addition to detection, requires inline enforcement, performance, and appropriate blocking policies |

A tool may support both IDS and IPS depending on its **deployment mode**. Do not conclude that a sensor has blocked traffic just because the product name contains "IPS" or a rule has a high alert severity. You must check the **executed action** and the placement of the device.

## 2. How an IDS Works

A typical IDS has four stages: **collection → analysis → event/alert generation → result handling**.

~~~mermaid
flowchart LR
    T[Traffic / host events] --> S[Sensor collection]
    S --> D[Decode / stream analysis]
    D --> E[Detection engine]
    R[Rules / baseline / intelligence] --> E
    E --> L[Event / alert]
    L --> C[Collector / SIEM]
    C --> SOC[Analysis and response]
~~~

**Collection:** NIDS captures packets or flows at a network point; HIDS collects host events and state. **Decoding/normalization:** the system identifies protocols, sessions, IPs, ports, and certain application details. **Detection:** compares against signatures, expected behavior, analytical rules, or threat intelligence data. **Recording:** creates events with timestamp, source, destination, alert type, and evidence. **Response:** operators or automated systems assess severity and decide on safe actions.

An alert can be missed at any stage: the sensor fails to receive packets, the parser fails to recognize the protocol, the payload is encrypted, the rule is unsuitable, the event is not forwarded to the SIEM, or the alert is filtered out incorrectly.

### 2.1. An IDS Does Not Have "Network-Wide Visibility" by Default

An IDS is a **specific observation point**. A sensor on the Internet link may see connections to a public website, but it will not see VM A talking directly to VM B on the same vSwitch; a sensor on the guest VLAN will not automatically receive management VLAN traffic.

Therefore, IDS design starts with the question: **"Which path must the adversary to be detected traverse, and does the sensor actually see that path?"**

## 3. Types of IDS: NIDS, HIDS, and How They Combine

### 3.1. Network-based IDS (NIDS)

A **NIDS** analyzes network traffic, typically at a TAP, SPAN/mirror port, virtual tap, cloud traffic mirroring point, or appropriate flow export point.

Data may include:

- IP addresses, TCP/UDP ports, protocols, and connection direction.
- TCP flags, session metadata, sizes, and timing.
- DNS, unencrypted HTTP, or other protocols when payloads are observable.
- Certain TLS metadata and certificate/handshake details under suitable conditions.
- Payload indicators or suspicious protocol patterns if supported by parsers and rules.

**Advantages:** observes a large volume of traffic without installing agents on every machine; well-suited at boundaries between zones. **Limitations:** struggles to observe traffic not passing the mirror point, encrypted payloads, host activity that does not generate packets, or flows experiencing packet drops before the sensor.

### 3.2. Host-based IDS (HIDS)

A **HIDS** runs on a machine or ingests host logs to detect suspicious changes:

- Changes to configuration files, binaries, services, or the registry.
- Failed login events, administrative privileges, and new process executions.
- Changes in file permissions, accounts, or scheduled tasks.
- Resource access activity recorded by the host and evaluated by policy.
- Operating system, application, and security agent logs.

**Advantages:** can see endpoint behavior and data after the application has decrypted it; correlates events with processes, users, or files when provided by the source. **Limitations:** depends on agent privileges, trustworthiness of the monitored host, log completeness, and local overhead.

### 3.3. Network Detection and Response (NDR), EDR, SIEM

| Concept | Focus | Relationship to IDS |
|---|---|---|
| **NIDS** | Analyzes network traffic for detection | A type of IDS |
| **HIDS** | Observes behavior/events on a host | A type of IDS |
| **IPS** | Detects and blocks at an enforcement point | Often shares a detection engine with IDS |
| **NDR** | Analyzes network telemetry and may assist investigation/response | Can include NIDS capabilities, correlation, and behavioral analysis |
| **EDR** | Detection/investigation/response on endpoints | Supplements NIDS with process, file, and user details |
| **SIEM** | Collects, searches, and correlates multiple event sources | Receives and combines IDS alerts with firewall/VPN/DNS/IAM |
| **SOAR** | Orchestrates handling workflows and automates responses | Can use IDS alerts as input; permissions/actions must be controlled |

**Do not equate IDS with SIEM:** a SIEM system can perform log-based detection, whereas a NIDS typically performs protocol/packet analysis before emitting alerts. In practice, they can be combined to obtain multiple layers of evidence.

## 4. Intrusion Detection Methods

A modern IDS may combine multiple methods. Each approach has strengths and limitations.

| Method | Principle | Strengths | Limitations |
|---|---|---|---|
| **Signature-based** | Matches known patterns, protocol rules, byte sequences, or defined behaviors | Can explain specific signals; effective for known patterns | Easily misses new variants; requires updates; can produce false positives |
| **Anomaly-based** | Compares activity against a baseline or expected distribution | Can surface unprecedented variations | Bad baselines, legitimate changes, or missing data cause noise |
| **Stateful protocol analysis** | Tracks state and checks protocol behavior | Detects sequence violations or malformed formats | Requires accurate parsers; new/encrypted protocols reduce visibility |
| **Behavioral correlation** | Links multiple events by host, time, or attack path | Reveals sequences of activity rather than a single packet | Depends on enrichment, clock sync, and data quality |
| **Threat intelligence matching** | Matches addresses, domains, hashes, or indicators | Useful while indicators remain valid | IPs/domains change; shared infrastructure; legitimate coincidences |

### 4.1. Signature-Based Detection

Suppose a rule is designed to alert when seeing a **known HTTP request pattern** in a lab environment. The rule engine must be able to decode HTTP and receive the relevant traffic at the sensor location. If the payload is inside TLS and the sensor does not decrypt it, a signature based on HTTP content cannot match on ciphertext alone.

A rule specification should document: **protocol, direction, inspected field, condition, severity, rationale for alerting, applicability scope, and required observable data**. A good signature should include context to avoid alerting on legitimate payloads that resemble dangerous patterns.

### 4.2. Anomaly Detection

For example, a workstation normally accesses only the DNS resolver and a few corporate APIs. One day it repeatedly connects to many internal hosts it has never interacted with before. An anomaly system can flag the behavior even without a specific exploit signature.

However, **anomalous does not mean malicious**: it could be a new inventory tool, agent rollout, backup, schedule change, or software update. Always check the asset owner, change window, and baseline before escalating severity.

### 4.3. Stateful Protocol Analysis

When an IDS reconstructs TCP, HTTP, DNS, or other protocol sessions, the engine can understand characteristics beyond individual packets. For instance, an IDS can flag malformed protocol fields, inconsistent requests, or unusual connection sequences.

**Reassembly**, fragment handling, retransmissions, out-of-order packets, and client/server differentiation strongly affect detection. Packet loss at SPAN/TAP or asymmetric routing can prevent the parser from building the proper context.

## 5. How Does a NIDS Differ from a Firewall?

A **stateful L3/L4 firewall** decides whether traffic may traverse a policy point based on 5-tuple, zone, state, and rules; a **NIDS** looks for evidence of anomalous behavior within observed flows.

For example, traffic from App to DB on TCP/5432 is permitted by the firewall because the business requires it. If App is compromised, a NIDS may detect unusual connection patterns or traffic volume changes when visibility is sufficient. However, data access permissions inside the DB are still governed by **DB authentication/authorization**. An IDS cannot replace DB auditing, least privilege, or TLS.

### 5.1. One Request, Multiple Decision Layers

~~~mermaid
flowchart LR
    C[Client] --> FW[Firewall: Allow TCP/443?]
    FW --> APP[Service: TLS + Auth + Authorization]
    FW -.Traffic copy.-> IDS[NIDS: Analyze / Alert]
    IDS --> SIEM[SIEM / SOC]
    APP --> LOG[Application logs]
    LOG --> SIEM
~~~

When a firewall blocks a source at the perimeter, a sensor **placed behind the firewall** will not see those blocked attempts; you must collect firewall deny logs or place a sensor at an appropriate point. When the firewall allows traffic but the application rejects login, application logs must be correlated with network alerts to avoid misinterpretation.

## 6. Where Are NIDS Sensors Placed?

**Placement** determines the scope of observation. Common locations include:

| Placement | What It Sees | What It May Miss |
|---|---|---|
| In front of the Internet firewall | Portion of inbound/outbound Internet traffic, including many blocked attempts | Internal flows not crossing the edge; identity behind VPN |
| Behind the Internet firewall | Traffic passing through the firewall at the observation point | Previously blocked traffic; some traffic behind NAT/proxy |
| Between App and Data | East-west traffic crossing this boundary | Host ↔ host on the same VLAN not traversing the gateway |
| Behind the VPN gateway | Post-decryption tunnel traffic if the sensor is properly placed | Pre-VPN traffic or other VPNs |
| DNS/Resolver zone | Queries/responses observed by the sensor | Cached DNS, out-of-scope DoH/DoT, other resolvers |
| Cloud traffic mirroring | Traffic at supported NICs/mirror points | Unsupported sources, unmirrored traffic, cloud limits |
| Host agent / endpoint | Processes, local connections, host logs | Traffic on other hosts lacking telemetry |
| Kubernetes CNI/eBPF telemetry | Pod/workload flows along supported datapaths | Traffic bypassing the datapath, hostNetwork, or uncollected scopes |

### 6.1. SPAN/Mirror, TAP, and Inline

- **SPAN / port mirroring:** a switch or virtual switch sends a copy of traffic from source ports/VLANs to a monitor port. Convenient, but can **drop mirrored traffic under overload** or fail to preserve certain frame information.
- **Network TAP:** a dedicated device that duplicates the transmission stream for observation; capabilities, directionality, and bandwidth requirements depend on hardware.
- **Inline IPS:** a device sitting in the traffic path with authority to drop/reset per policy; this is not the typical passive deployment of an IDS.

**Do not treat the number of packets received by an IDS as the true packet count on the link** without checking packet loss, mirror capacity, offloading, MTU, encapsulation, and timing. A 1 Gb/s mirror port cannot by default absorb full copies of multiple flows whose combined rate exceeds its capacity.

### 6.2. East-West and Same-VLAN Traffic

Suppose two VMs in the same subnet communicate directly over a vSwitch. A firewall placed between the subnet and the Internet does not see this flow; neither does a NIDS at the edge firewall. To achieve coverage, consider distributed sensors, host telemetry, CNI/eBPF flow logging, or properly scoped mirroring.

Adding a NIDS **does not create segmentation by itself**. Firewalls/ACLs/microsegmentation must block unnecessary paths; IDS helps detect remaining anomalous behaviors.

### 6.3. Cloud and Container Environments

In the cloud, network logs can be gathered from managed firewalls, VPC/VNet flow logs, traffic mirroring, or workload agents. Flow logs generally provide metadata and do not automatically contain payloads for signature matching. In Kubernetes, NetworkPolicy is enforced by a supporting CNI, while alerting and flow visibility depend on the deployed sensors/datapaths.

You must know the cloud/account/region, VPC/VNet, cluster, interfaces, and list of authorized collection endpoints. **A single sensor in the cloud does not guarantee visibility into all traffic between workloads.**

## 7. Impact of Encryption on IDS

Modern traffic commonly uses **TLS, mTLS, IPsec VPN, WireGuard, or MACsec**. This protects data in transit but limits what a NIDS at a non-decrypting point can inspect.

| Scenario | What a Network Sensor May See | What It May Not See |
|---|---|---|
| Unencrypted HTTP | HTTP requests/responses and content within capture scope | Requests on paths bypassing the sensor |
| Undecrypted HTTPS | IP/port, timing, size, direction, partial handshake metadata depending on version | Encrypted HTTP URL/path/body and content |
| IPsec/WireGuard tunnel | Outer tunnel metadata | Inner IP/port and payload if the sensor sits before decryption |
| Behind TLS termination | Backend traffic depending on downstream connection design | Content if the backend uses another TLS layer or the sensor is off-path |
| HIDS/EDR on endpoint | Some post-decryption events, processes, and files per agent capabilities | Full packets on other hosts |

**TLS does not render an IDS useless**, because many valuable signals remain in flow metadata, direction, frequency, DNS, new connections, and endpoint behavior. However, rules requiring **specific payloads** cannot operate on ciphertext alone. Claims such as "NIDS reads all HTTPS" are false without appropriate decryption conditions.

### 7.1. IDS at TLS Termination Points

An architecture with a reverse proxy can place detection mechanisms after the proxy terminates TLS, if processes and technology permit observing decrypted HTTP requests. You must determine whether the proxy → backend leg re-encrypts traffic, who has access to content, and the impact on data protection.

Do not enable bulk decryption solely to increase coverage without reviewing security, privacy, performance, and operational impact. In many cases, **application logs, WAF, and EDR** are better suited to fill NIDS visibility gaps.

## 8. Common Tools and Deployment Models

Several components support intrusion monitoring:

- **Suricata:** a traffic inspection engine that supports rules and generates protocol/alert events per configuration. Can be deployed in IDS mode or certain IPS modes.
- **Snort:** a rule-based detection engine for network traffic; actual behavior depends on version and deployment mode.
- **Zeek:** a network analysis platform generating rich contextual logs by protocol/connection; commonly used for **network security monitoring**—do not equate every Zeek log with an IDS signature alert.
- **OSSEC/Wazuh and host agents:** address log analysis, file integrity, and system events according to deployment capabilities.
- **Managed or cloud-native IDS/NDR:** may use flow telemetry, service logs, metadata, or platform-specific sources to detect anomalies.

A tool's name does not prove its actual capability: you must check **sensor input, version, ruleset, scope, log types, permissions, decoder status, drop rate, and the pipeline from sensor to SIEM**.

### 8.1. IDS Engine and Outputs

A packet-based NIDS can generate:

- **Alerts:** rule matches or detection logic triggers.
- **Flows/sessions:** 5-tuple, packets, bytes, duration, state.
- **Protocol logs:** DNS queries, HTTP host/URI when visible, TLS metadata, SSH handshakes, and supported fields.
- **Stats/health:** uptime, capture loss, memory, decoder errors.
- **File metadata:** details on files transferred over protocols if observed by the engine, depending on configuration.

For triage, **health/stats** are just as important as alerts: when a sensor drops 60% of traffic due to overload, fewer alerts do not prove the network is safer.

## 9. Reading an IDS Alert

A useful alert must include **timestamp, sensor source, activity, network entities, signal type, and supporting evidence**.

Example of an **illustrative** JSON record—not real data and not a mandatory schema for any specific tool:

~~~json
{
  "timestamp": "2026-11-28T05:00:00Z",
  "sensor_id": "nids-app-data-01",
  "event_type": "alert",
  "src_ip": "10.20.20.15",
  "src_port": 52340,
  "dest_ip": "10.20.30.25",
  "dest_port": 5432,
  "proto": "TCP",
  "flow_id": "flow-9382",
  "alert": {
    "signature_id": "LAB-1001",
    "signature": "DB connection from source not in dependency map",
    "category": "Policy anomaly",
    "severity": 2,
    "action": "alert"
  },
  "evidence": {
    "source": "flow-metadata",
    "encrypted_payload": false
  }
}
~~~

Fields must be read according to the tool's exact definitions. **Severity 2** in the example is an internal number and does not default to the same scale across vendors. **Action alert** only indicates an alert was generated; it does not prove traffic was blocked.

### 9.1. Questions to Ask When Receiving an Alert

1. **Which sensor** detected it? Is it before/after any NAT, VPN, firewall, or TLS termination?
2. **What flow?** 5-tuple, connection direction, timestamp, session/flow ID, rule ID.
3. **What is the detection based on?** Payload, metadata, anomaly baseline, or threat intelligence?
4. **Did the rule see sufficient data?** Any packet loss, parser errors, encrypted traffic, or asymmetry?
5. **Who is the source?** Map the IP to an asset/user/workload via DHCP, VPN, NAC, EDR, or cloud inventory at that exact time.
6. **What is the destination?** Asset sensitivity, server role, actual service port.
7. **Are there corroborating signals?** Firewall allow/deny, endpoint processes, application logs, DB auth, DNS, cloud IAM changes.
8. **Has impact occurred?** Was it only an attempt, a successful connection, a successful login, or an operation on data?

### 9.2. Principles for Cautious Interpretation

An alert for **"suspicious database connection"** does not prove the database was accessed without authorization. It could be a permitted, legitimate flow missing from an outdated dependency map; or it could be a compromised host. You must check the rule, owner, deployment schedule, endpoint, and DB outcomes.

## 10. False Positives, False Negatives, and Detection Quality

No IDS can classify 100% of activities accurately. Two error categories must be understood:

- **False positive (FP):** flagging an alert even though the actual event is legitimate or does not meet the defined attack criteria.
- **False negative (FN):** missing an event that truly needed to be detected.

Confusion matrix:

| Ground Truth / IDS | IDS Alerts | IDS Does Not Alert |
|---|---|---|
| Activity requiring detection present | **True positive (TP)** | **False negative (FN)** |
| No activity requiring detection | **False positive (FP)** | **True negative (TN)** |

Common metrics:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall (Detection Rate)} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

**Precision** reflects, out of all generated alerts, the proportion that truly matches what needs to be detected. **Recall** indicates the proportion of true events actually detected. Metrics are only meaningful with a **reliably labeled sample set** and a clear definition of "positive."

### 10.1. Precision Calculation Example

Suppose a SOC team reviews 100 alerts during an exercise with verified outcomes: **25 true positives and 75 false positives**. Then:

\[
\text{Precision} = \frac{25}{25+75} = 25\%
\]

This does not mean 75% of network traffic is harmless, nor does it show how many attacks the IDS missed. Without the **FN** count from a verified dataset, recall cannot be calculated.

### 10.2. More Alerts Do Not Equal Better Detection

An overly broad rule may alert on every DNS connection or every failed login, flooding analysts. An overly narrow rule may reduce false positives but miss new variants. Evaluate using real data and valid test scenarios, paying attention to:

- **Detection coverage:** does it detect key behaviors in the threat model?
- **Actionability:** does the alert have enough IP/identity/context to make decisions?
- **Latency:** how long from event to triage?
- **Noise:** do repeated alerts and false positives cause operators to miss important signals?
- **Sensor health:** are there packet drops, log ingestion failures, or configuration changes?

Do not count a "deployed" rule as adequate coverage until the sensor is verified to receive the right flows and use appropriate parsers.

## 11. Designing a Detection Use Case

A good **detection use case** states a clear hypothesis, data sources, logic, legitimate exceptions, and verification method.

Example: **detecting a machine in the Staff VLAN attempting to access multiple management servers outside its privileges**.

| Field | Use Case Description |
|---|---|
| Goal | Detect behavior potentially related to lateral movement or reconnaissance |
| Protected assets | Management servers, jump hosts, controllers |
| Adversary position | Workstation in Staff VLAN or compromised host |
| Telemetry | NIDS/flow + firewall deny + NAC/EDR inventory |
| Logic | One source contacting an unusual number of management destinations within a defined window |
| Filtering conditions | Exclude authorized inventory tools within approved scope and schedule |
| Alert | Source/asset owner, destinations, ports, frequency, rule, and evidence |
| Response | Verify change ticket, EDR, auth logs; isolate host if sufficient evidence and authority exist |
| Verification | Generate approved simulated/lab data; confirm alert fires with all required fields |

Terms like **"multiple"** and **"unusual"** require baselines and business context. Do not assign a universal threshold across all VLANs and organizations.

### 11.1. Conceptual Detection Rule

~~~text
INPUT: flow events from Staff to Management within 5 minutes

GROUP BY: verified_source_asset
MEASURE: distinct destination IP and destination port counts
FILTER: exclude approved inventory jobs within schedule/scope

IF:
  destination/port count exceeds machine role baseline
  AND one or more flows violate access policy
THEN:
  generate alert containing flow IDs, timestamp, and related assets
~~~

This is **pseudocode**, not a rule that can be pasted directly into Suricata, Snort, or any SIEM. The engine and schema dictate actual syntax. Keep **logic and evidence sources** separate from product configuration language.

### 11.2. Scenarios to Cover Based on Threat Model

| Scenario | Usable Network Signals | Additional Data |
|---|---|---|
| Internal port scanning | Multiple SYN/connection attempts to different ports/hosts | Firewall denies, asset scanner allowlist |
| Repeated authentication attempts | Multiple sessions/failed auths if captured by source | SSH/IdP/VPN/app auth logs |
| Unusual DB access | Unfamiliar workload hitting DB port or flow baseline change | DB authentication/audit, deployment ticket |
| Unusual DNS | Frequency, size, name structure, or non-standard resolver | Resolver logs, endpoint processes, change baseline |
| DDoS/traffic spike | Spike in flows/bytes/pps and error rates | Firewall counters, upstream, application latency |
| Unusual data paths | Large egress to new destinations | Cloud logs, app/backup schedules, DLP if available |
| Security policy changes | New flows after firewall/SG edits | Config audit, IAM, tickets |
| Unusual host behavior | New connections tied to unfamiliar processes | EDR/HIDS, process tree, file events |

If only metadata is available, detections must be phrased as **metadata-based suspicion**. For instance, unusually long DNS names do not by themselves prove data exfiltration; many legitimate protocols and applications generate long strings.

## 12. IDS and Defense in Depth

NIDS detection of anomalous traffic is most meaningful when paired with layers that reduce the attack surface.

| Defense Layer | Function | What Does IDS Add? |
|---|---|---|
| VLAN/subnet segmentation, microsegmentation | Limits east-west communication paths | Alerts on unusual flows within a zone or attempts to cross observed boundaries |
| Firewall/ACL | Allows/blocks by policy | Detects suspicious behavior on flows that remain permitted |
| VPN/ZTNA | Authenticates, encrypts, and provides remote access paths | Detects off-baseline connections behind the tunnel, when visible to the sensor |
| 802.1X/NAC | Controls devices allowed to join the network | Adds visibility into activity from admitted endpoints |
| TLS/mTLS | Protects data and authenticates connections/services | Analyzes metadata and behavior; requires HIDS/app logs when payloads are encrypted |
| DNS protection | Restricts resolvers and improves resolution trust | Monitors DNS patterns where logs/captures apply |
| Cloud security group/NetworkPolicy | Restricts paths to workloads | Detects new or anomalous flows in collected cloud scopes |
| EDR/HIDS | Observes processes, files, and host behavior | Links network alerts to entities/processes on the endpoint |
| SIEM/SOAR | Correlates, investigates, orchestrates handling | Turns IDS alerts into contextual signals and workflows |

For example, after a VPN account is compromised, an IDS **behind the VPN gateway** may observe that source probing numerous internal ports the user normally never touches. However, concluding "account compromised" requires combining IdP, MFA, VPN login, device posture, and relevant endpoint logs.

## 13. Deploying IDS in an Enterprise Network

A hypothetical architecture:

~~~mermaid
flowchart TD
    INTERNET[Internet] --> EDGE[Edge firewall]
    EDGE --> WEB[Public Web]
    EDGE --> VPN[VPN Gateway]
    VPN --> STAFF[Staff subnet]
    STAFF --> IFW[Internal firewall]
    WEB --> IFW
    IFW --> APP[App subnet]
    IFW --> DB[Data subnet]
    EDGE -.Mirror.-> IDS1[Edge NIDS]
    IFW -.Mirror.-> IDS2[East-west NIDS]
    APP --> HIDS[Host/EDR telemetry]
    IDS1 --> COL[Collector]
    IDS2 --> COL
    HIDS --> COL
    COL --> SIEM[SIEM / SOC]
~~~

**Explanation:** the edge sensor helps detect external activity within its coverage, the east-west sensor sees inter-zone flows traversing the internal firewall, and HIDS/EDR adds endpoint behavior. Firewalls generate their own deny/allow logs. The SIEM links events by time, source/destination, asset, and identity.

### 13.1. Design Decisions to Document

1. **Critical assets:** DNS, VPN, applications, DBs, management, cloud control plane, backups.
2. **Threat model:** what paths can an adversary take from the Internet, Staff, Guest, VPN, or a compromised App workload?
3. **Placement:** sensors before/after firewalls, behind VPN termination, at East-West boundaries, and on cloud workloads.
4. **Capture method:** TAP, SPAN, port mirror, cloud mirror, endpoint agent, or flow logs.
5. **Observation level:** packet/payload, flow metadata, protocol events, or HIDS logs.
6. **Processing capacity:** peak Mbps/Gbps, packets per second, buffers, CPU, disk, retention period.
7. **Rules and updates:** who approves rules, signature change monitoring, rollback for false positives.
8. **Data:** which events are stored, sensitive data protection, and retention limits.
9. **Response:** which alerts go to SOC, priority levels, playbooks, assigned handlers.
10. **Verification:** which tests prove sensors see the network paths and fire alerts accurately?

### 13.2. Packet Loss and Sensor Load

A sensor can drop packets when the mirror rate exceeds the receiving port, decode CPU saturates, the OS fails to allocate enough buffers, storage fills up, or drivers drop frames. Therefore monitor:

- **Packets captured / dropped** at the interface and engine.
- Actual throughput/pps, especially during peak hours.
- Decoder/parser errors, reassembly failures.
- Alerts/flows per second, queue depth, and processing latency.
- Log source outages or collector ingestion lag.
- Timestamps of rule deployments, SPAN/TAP changes, or mirror filters.

**Fewer alerts after a change do not prove the system is safer** if the new sensor only sees a fraction of traffic.

## 14. How to Triage an IDS Alert

Triage is rapid classification and verification to decide whether deep investigation or response is needed.

### Step 1 — Assess Source Reliability

Check sensor ID, timestamp, device status, rule version, packet loss, health, and log collector connectivity. If the sensor drops significant traffic, explicitly note the limitations of the analysis.

### Step 2 — Understand the Alert Trigger

Read the rule/signature, protocol, inspected field, severity, and action. Distinguish **content signature detection** from **flow anomalies** or **IOC matches**. Check whether the rule has any exceptions.

### Step 3 — Identify Assets and Path

Cross-reference the 5-tuple, NAT, VLAN, VPN, cloud workload identity, DNS, and asset inventory at that timestamp. Identify which firewall/ACL governs the path.

### Step 4 — Seek Independent Evidence

Correlate EDR/host logs, firewall logs, SSH/VPN/application/DB logs, DNS telemetry, and cloud audits. Check for established connections, authentication events, or actual business actions.

### Step 5 — Evaluate Impact and Priority

A medium alert targeting a secrets server may require higher priority than the same signature hitting a lab host, depending on context. Assess exposure, realistic exploitability, asset criticality, repetition, and number of independent signals.

### Step 6 — Act Within Authority

Actions may include increasing log collection, host monitoring, endpoint isolation, ACL adjustments, token revocation, or workload recovery; choices must match evidence strength and response procedures. **A passive IDS does not block traffic simply by raising an alert.** If integrated with SOAR/EDR/firewalls for automated response, guardrails are needed to prevent false positives from causing outages.

### Step 7 — Close the Feedback Loop

Label the event (true positive/false positive/needs more evidence), update rules, scoped exceptions, inventory, playbooks, and verification scenarios. Avoid merely closing alerts without improving detection quality.

## 15. Detection Rule Creation and Tuning Workflow

A useful rule must ensure **clear targeting, observability, verifiability, and clear ownership**.

### 15.1. Workflow from Idea to Production

1. **Define adversary and behavior:** e.g., a Guest device attempting to reach multiple Management hosts.
2. **Identify data sources:** NIDS at Guest/Management boundary, firewall deny logs, NAC inventory.
3. **Describe logic:** IP/zone sets, time window, destination/port counts, additional conditions.
4. **Establish baseline:** distinguish authorized admin/scanner tasks from employee traffic.
5. **Test with lab data or approved recordings:** confirm the alert fires when conditions hold and stays silent otherwise.
6. **Deploy in monitor/tuning mode:** evaluate false positive rate, CPU usage, and alert volume.
7. **Enable rule officially:** assign owner, version, condition docs, and runbook.
8. **Monitor post-change:** watch for drift, packet loss, app deployments, and new behaviors.
9. **Review periodically:** retire obsolete rules, adjust ranges/sources per policy.

### 15.2. Tuning Should Not Mask Dangerous Zones

If a legitimate scanner runs nightly, create an exception **strictly for the authenticated scanner, within its approved destination scope and schedule**. Do not exclude the entire Staff VLAN or suppress all SSH-related alerts just to cut noise.

Similarly, a rule inspecting TLS metadata must not be treated as inspecting **encrypted payloads**. Clearly document sensor placement and limitations in the rule record.

## 16. Safe Practice: Observing and Generating Sample Flows on Localhost

The goal of this exercise is to understand IDS input streams in a **self-managed learner environment**—do not scan or attempt to exploit systems outside authorized scope.

Assume a Linux machine or lab VM has Python 3, curl, and tcpdump. These tools may not be pre-installed; the commands below are illustrative examples for self-practice, **not commands executed while authoring this text**.

### 16.1. Spin Up a Test Service

Open a first terminal in a test directory **containing no confidential data**:

~~~bash
python3 -m http.server 8080 --bind 127.0.0.1
~~~

This simple HTTP server listens on **127.0.0.1:8080**, the IPv4 loopback address. It serves files in the current directory, so never launch it in a directory holding private data. Stop the server with **Ctrl+C** when finished.

### 16.2. Generate a Legitimate Request

In a second terminal:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

Observe the server logs and request/response details. This is a legitimate HTTP request, **not an attack**. If an IDS has an HTTP-aware rule or parser, it may emit a protocol event; it will not automatically generate an intrusion alert.

### 16.3. Correlate with Packet Capture

On Linux, if permitted and the loopback interface is named **lo**:

~~~bash
sudo tcpdump -i lo -nn -c 20 'tcp port 8080'
~~~

Some operating systems/drivers use a different interface name for loopback or do not support capture as shown. For a NIDS to see this flow, it must **capture on the loopback interface**, apply suitable rules/parsers, and not filter it out. Running a sensor solely on an Ethernet interface will not necessarily observe localhost HTTP traffic.

**Key observations:**

- TCP exhibits SYN, SYN-ACK, and data transfer packets.
- Requests to 127.0.0.1 do not traverse the edge firewall or LAN switches.
- A protocol parser can record HTTP metadata without raising a threat alert.
- If HTTPS is used instead of HTTP, a NIDS outside the decryption point generally cannot read the request content.

### 16.4. Lessons on Coverage

Testing on localhost helps illustrate packets and requests; verifying a NIDS monitoring a real network segment requires a multi-VM/vSwitch lab or approved packet captures, explicitly defining traffic paths, sensor inputs, rules, logging, and expected outcomes.

Do not run large port scans or generate high-load traffic to "test the IDS" on production networks without planning and authorization. Detection can be evaluated using **approved sample PCAPs, isolated lab replay, or controlled simulated events**, while observing operational impact.

## 17. Analysis Scenarios and Exercises

### Scenario A — IDS Reports Port Scan from Management Machine

NIDS reports a source probing multiple ports across servers. Firewall deny logs also spike. Inventory shows the source is an approved periodic asset scanner.

**Question:** is this a confirmed intrusion? What needs adjustment?

**Hint:** not yet. Verify scanner identity, schedule, target list, owner, and scope changes. If it matches authorized work, classify as a false positive or benign activity per use-case definition; create a **conditionally scoped** exception. If the scanner probed out-of-scope assets, investigate further.

### Scenario B — Firewall Allows but NIDS Alerts

App hosts are permitted by the firewall to connect to DB on TCP/5432. NIDS alerts on an unfamiliar source using the DB port, which turns out to be a newly deployed instance.

**Question:** should it be blocked immediately?

**Hint:** first verify the deployment ticket, workload identity, App → DB path, policy, and DB auth. If the instance is legitimate but inventory is stale, update the dependency map/detection. If unauthorized, assess priority and isolate per procedure. A NIDS alert alone is not proof of DB exploitation.

### Scenario C — IDS Cannot See HTTPS Payload

A public app uses HTTPS; a NIDS sensor outside the reverse proxy receives only flow and TLS metadata and fails to trigger a rule inspecting HTTP body patterns.

**Question:** why didn't the rule fire?

**Hint:** HTTP content is encrypted by TLS before reaching the observation point, leaving plaintext-based rules with no data to match. Consider WAF, reverse proxy access logs, application security monitoring, or a lawful post-TLS-termination point. Do not infer "no alerts means no attacks."

### Scenario D — IDS Drops Packets During Peak Hours

After mirroring two additional VLANs to a single monitor port, alert counts drop sharply while sensor stats show rising drop rates.

**Question:** can we conclude the network is safer?

**Hint:** no. Packet loss can prevent the parser from reassembling sessions and cause missed signatures. Evaluate throughput/pps, monitor port speed, appropriate filters, buffers, CPU, engine stats, and sensor splitting before interpreting alert volume changes.

### Scenario E — Lateral Movement Within the Same Subnet

A compromised host communicates with an administrative server located in the **same subnet**. The inter-VLAN firewall logs no traffic, and the gateway NIDS emits no alerts.

**Question:** what observation points is the system missing?

**Hint:** traffic may travel directly across a vSwitch/switch. Host firewall logs, EDR, distributed sensors, CNI flow telemetry, or appropriate mirroring are needed. Pair with workload-level segmentation because an IDS does not block traffic on its own.

### Scenario F — NIDS Raises "Unusual DNS" Alert

A workstation sends many DNS queries with long subdomains. This can also result from update software, testing tools, or CDN systems.

**Question:** what evidence is required?

**Hint:** examine resolver logs, domain ownership, frequency vs. baseline, host processes, subsequent outbound traffic, identity, and update schedules. Anomalous DNS queries are a signal to investigate, not proof of a data exfiltration channel.

### Scenario G — New Behavior from a VPN Account

After a successful VPN login, the VPN source accesses numerous administrative ports the user rarely uses. An IDS behind the VPN tunnel raises an alert.

**Question:** which logs should be correlated?

**Hint:** VPN session/assigned IP, IdP/MFA, NAC/device posture, firewall allow/deny, client machine EDR, target SSH/RDP logs, and privilege changes. A successful VPN login does not inherently grant administrative privileges.

## 18. Common IDS Deployment Mistakes

1. **Placing sensors only at the Internet gateway:** misses east-west traffic between internal workloads.
2. **Ignoring encryption:** payload-based rules cannot read HTTP bodies inside TLS if the sensor lacks decryption.
3. **Unmonitored packet loss:** fewer alerts are a symptom of missing data.
4. **Counting alerts alone:** fails to evaluate TP/FP/FN, coverage, rule quality, and SOC effort.
5. **Treating an alert as a successful attack:** a signal is only a hypothesis requiring verification.
6. **Confusing IDS and IPS:** passive IDS does not normally block traffic.
7. **Overly broad tuning:** excluding entire VLANs or sensitive ports just to cut noise.
8. **Failing to map NAT/VPN/DHCP:** misattributing IPs to users or workloads.
9. **Poor timezone control:** misaligned timelines across IDS, firewall, VPN, and EDR.
10. **Missing asset inventory:** unable to tell whether a target is a lab box or a critical database.
11. **Unversioned rulesets:** cannot determine which logic triggered an alert at incident time.
12. **Not monitoring the sensor itself:** capture pipelines can fail without the SOC noticing.
13. **Insecure log storage:** telemetry contains internal IPs, domain names, identities, and potentially sensitive metadata.
14. **Not validating against legitimate traffic:** rulesets produce excessive false positives or miss real behavior.
15. **Ignoring the cloud control plane:** firewall/NetworkPolicy/IAM changes can open new paths outside old sensor scopes.

## 19. Pre-Operation IDS Checklist

- [ ] Identified protected assets, adversaries, attack vectors, and behaviors to detect.
- [ ] Documented whether each IDS is network- or host-based and its actual capabilities.
- [ ] Determined which north-south/east-west paths sensors see and whether bypass paths exist.
- [ ] Verified TAP/SPAN/cloud mirror/CNI captures and packet loss statistics.
- [ ] Understood payload scope, metadata, TLS/VPN encryption, and termination points.
- [ ] Established detection logic for key scenarios with owners and versioning.
- [ ] Distinguished IDS alerts from IPS/firewall enforcement actions.
- [ ] Established baselines, legitimate exclusions, and false-positive/false-negative evaluations.
- [ ] Enforced UTC/offset timestamps and time sync, storing both event time and ingest time.
- [ ] Included 5-tuple/flow ID/sensor ID/rule ID and adequate context for triage.
- [ ] Integrated firewall, VPN/NAC, DNS, EDR/HIDS, cloud IAM, and application logs where needed.
- [ ] Confirmed SIEM/collector ingestion, monitoring log pipelines, parse errors, and alert latency.
- [ ] Applied access control, encryption, retention, auditing, and log data protection.
- [ ] Prepared appropriate triage, investigation, response, and recovery runbooks.
- [ ] Tested rules with approved data/labs, including positive and negative tests.
- [ ] Scheduled re-verification after network, application, CNI, firewall, and ruleset changes.

## 20. Summary

An **Intrusion Detection System** is a **conditional detection layer**, issuing alerts when sensors observe activity matching rules, anomalous behavior, or threat intelligence. IDS effectiveness depends not only on signatures but also on **sensor placement, telemetry completeness, packet/flow processing capacity, encryption, rule quality, and human triage capability**.

In a secure network architecture, **firewalls and segmentation** restrict access paths, **VPN/NAC and authentication** control identity and connectivity, **TLS/mTLS** protects data, and **IDS together with SIEM/EDR/DNS/cloud audits** detects and explains suspicious signals. When placed correctly, verified regularly, and acted upon using evidence, IDS reduces detection time, supports investigations, and strengthens network defense through every change.
