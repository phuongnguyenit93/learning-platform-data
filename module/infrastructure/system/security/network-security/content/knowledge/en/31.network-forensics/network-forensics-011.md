# Verifiable Findings Reporting in Network Forensics

An incident response team receives a report: *"The application server sent confidential data to an attacker's C2 server at 09:14; isolate the entire cluster immediately."* The attached evidence is only a dashboard screenshot showing "outbound 1.2 GB" to an IP address. The report does not state whether the data was measured pre- or post-NAT, how much traffic belonged to legitimate backups, whether device clocks were accurate, whether the destination IP is shared across other tenants, or which query the analyst ran.

This is an example of an **unverifiable conclusion**. Even if it contains an important signal, recipients lack enough information to reproduce the measurement, rule out alternative hypotheses, or decide urgency responsibly.

By contrast, a report can state:

> From 09:12:03 to 09:16:27 UTC, collector F1 recorded 14 flow records totaling 1,200,000,000 bytes in `bytes_out` per the exporter's definition. The data shows connections from a post-NAT address to destination IP X, yet **does not prove** the type of content transmitted, completion at the receiving end, or the pre-NAT source entity. NAT mappings, application logs, and endpoint traces must be correlated before concluding data leakage occurred.

The difference lies not in using weaker language, but in **traceability to data sources, analytical methodology, inference boundaries, and conditions enabling others to verify or refute the claim**.

A **verifiable forensic findings report** documents the investigative question, data scope, methodology, specific evidence, analytical steps, observed results, considered hypotheses, confidence levels, limitations, and recommended actions in a way that an independent authorized reviewer can audit and—when supplied with the required data/tools—repeat key analytical steps.

This lesson belongs to the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless, cloud, and monitoring with packet, flow, and authentication log analysis to produce network event conclusions **clear enough to support technical, operational, and security decisions**.

After this lesson, you will be able to:

1. Distinguish **observed facts**, **processed results**, **inferences**, **hypotheses**, and **response decisions**.
2. Write scoped investigative questions with verification criteria and permissible assertions.
3. Manage provenance, integrity, chain of custody, and versioning of PCAP/log/flow/config evidence.
4. Build timelines with declared timezones, precision, and clock uncertainty.
5. Document queries, filters, tool versions, parsing/normalization rules, and parameters sufficiently for re-testing.
6. Link IP/ports to workloads/users across NAT, DHCP, VPN, proxies, Kubernetes, and cloud identity without overclaiming.
7. Correlate multiple independent sources while distinguishing positive evidence, missing evidence, and visibility gaps.
8. Present confidence levels, alternative explanations, false positives, impact, and unknowns.
9. Produce finding-to-evidence tables, report templates, peer-review checklists, and sensitive-data protection plans.
10. Execute a lab testing a finding against simulated data with `SUPPORTED / NOT SUPPORTED / INCONCLUSIVE` outcomes.

> **Practical Note:** IPs in documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32`, the domain `example.test`, hashes/IDs, and timestamps in this lesson are illustrative examples, **not a real conducted investigation**. Analyze only data you are authorized to access, never probe suspected malicious infrastructure, and never include raw identifiers/secrets in widely shared reports. Preservation and authorization requirements vary by organization, contract, and law.

## 1. What Does "Verifiable" Mean?

### 1.1. Three Questions a Reviewer Must Be Able to Answer

1. **Which evidence?** Which sensor, where, when, under what access rights, and with what limitations produced the raw file/record?
2. **Which method?** From the raw evidence, which operations, filters, transformations, queries, and analytical steps produced the presented output?
3. **Does the conclusion stay within proof bounds?** What do the results directly show, which alternative hypotheses remain plausible, and what data is needed to resolve uncertainties?

A polished report packed with diagrams and screenshots still fails if it cannot **trace every key claim back to one or more concrete pieces of evidence**.

### 1.2. Verification Differs from Absolute Replay

In forensics, you rarely can make past systems "happen again" with identical packets, routing, and threat actors. Thus distinguish:

- **Reviewability:** someone else can read the data and understand the methodology.
- **Repeatability:** someone else runs the same method on the **same preserved dataset** and gets consistent results within rounding/version tolerances.
- **Reproducibility:** given suitable independent data, models, or measurements, results support the same finding.
- **Independent corroboration:** another source without shared collection failure modes yields consistent traces.

A PCAP with a SHA-256 hash and exact filter queries supports repeatability; it does not prove the sensor missed zero packets or that encrypted content was correctly understood.

### 1.3. Traceability Chain from Conclusion to Data

```mermaid
flowchart TD
    A["Finding F-01: bounded conclusion statement"] --> B["Claim C-01: specific event"]
    B --> C["Observation O-01: packet/flow/log record"]
    C --> D["Transformation T-01: filter, parse, join, timezone"]
    D --> E["Source E-01: raw PCAP/log + checksum"]
    E --> G["Collector, interface, timestamp, custody"]
    A --> H["Alternative explanations + confidence"]
    A --> I["Impact and recommended next action"]
```

To verify a finding, a reviewer must walk backward from **finding → observations → transformations → raw data**. Mark clearly what is measured data versus analyst judgment.

### 1.4. Pragmatic Standard

A report meets minimum standards when:

- Every important conclusion has an ID and evidence references.
- Original evidence is uniquely identified, integrity-protected, and has known observation points.
- Filtering/analytical methods are described accurately enough to repeat.
- Claims unsupported by data are marked **undetermined**.
- Numerical metrics carry units, time windows, and calculation definitions.
- Limitations from clocks, sensors, sampling, and NAT/encryption are explicitly stated.
- Impact assessments and recommendations are separated from raw facts.
- Independent reviewers can identify how to **refute or further test** the conclusion.

## 2. Levels of Assertion: From Packet to Decision

### 2.1. Separating Five Assertion Layers

| Level | Example | Nature |
|---|---|---|
| **Observation** | PCAP at sensor S1 contains a TCP SYN packet to `198.51.100.40:443` | Fact at observation point |
| **Measurement** | 17 SYN packets matched the filter in 60 seconds | Value computed from data and filter |
| **Inference** | Source may be attempting repeated connections | Reasoning requiring assumptions |
| **Hypothesis** | Application is retrying due to firewall drops | One explanation to test |
| **Response decision** | Temporarily restrict flow and check the service | Action weighing risk and authority |

**A TCP SYN does not prove a TCP handshake succeeded.** A flow record does not prove the full HTTP payload was processed by the receiver. A queried IOC domain does not prove the endpoint is infected with malware.

### 2.2. Language to Use

| Overstated Phrasing to Fix | Verifiable Phrasing |
|---|---|
| "Host A attacked the DB." | "Sensor N1 recorded 420 SYNs from the IP assigned to A to DB TCP/5432 during window T; initiating process/actor and whether access succeeded are unconfirmed." |
| "Attacker stole 1 GB of data." | "Exporter logged 1 GB total in `bytes_out` across 5 flows; payload content, uniqueness, and application-layer delivery are unconfirmed." |
| "Firewall blocked all traffic." | "For tested paths from source X, rule R logged DENY; IPv6/alternate VPN paths were not tested." |
| "No C2 communication occurred." | "No matching records appeared in log set with coverage C1 during window T; telemetry from node N2 was absent." |
| "TLS certificate proves this is the attacker's server." | "Handshake at point P presented certificate metadata M; attributing ownership to an actor requires additional evidence." |

Do not shy away from strong conclusions when evidence is strong; **assert exactly what the scope proves**.

### 2.3. Negative Facts Require Conditions

"Not observed" is meaningful only when you know:

- Could the sensor see the right path and both directions?
- Was the collector healthy without dropping records?
- Were time range and timezone accurate?
- Did BPF/query filters exclude variants (IPv6, UDP/QUIC, tunnels)?
- Was retention sufficient?

An unqualified statement like "no traffic found means the host is clean" is not a verifiable finding.

### 2.4. Short Finding Template

```text
Finding ID: F-003
Claim: Multiple outbound TCP connection attempts from app node A
       to destination TCP/443 were observed during T.
Direct observations:
  O-013: PCAP E-01, frame 89, SYN without ACK flag
  O-014: PCAP E-01, frame 92, SYN retransmission candidate
  O-015: Firewall log E-03, matching DENY decision
Inferences:
  The connection attempt may have been blocked at policy P.
Alternatives:
  Asymmetric path or capture loss may explain missing SYN-ACK.
Confidence: Moderate, pending destination-side telemetry.
Required follow-up:
  Correlate firewall session ID and independent source log.
```

This is a formatting example, **not an actual investigative result**.

## 3. Framing Investigative Questions and Scope Boundaries

### 3.1. From Vague Requests to Testable Questions

Request: *"Check if data leaked."*

Break down into:

1. From **which workload** did anomalous outbound connections originate?
2. Which **IP/domain/host** was contacted, and does it belong to a valid app?
3. During which **time window** and at which observation points?
4. How many **outbound bytes** did flows record per exporter semantics?
5. Do application/request/DB audits indicate **which data was read/sent**?
6. Is there evidence the receiver received, wrote, or processed the data?
7. Are other paths (VPN, IPv6, proxy, cloud private endpoints) outside current scope?

Each question has its own **evidence sources and acceptance criteria**. If only questions 1–4 are answered, report "network data transfer observed; content/exfiltration unconfirmed".

### 3.2. Scope Statement

```text
Case ID: NF-2026-011
Incident trigger: anomalous outbound transfer alert
Primary questions:
  Q1: Which source and destination communicated?
  Q2: What bytes/timing can be verified from available telemetry?
  Q3: Did firewall/proxy deny or allow the connection?
Scope:
  Affected VPC/cluster, approved systems, interfaces
  Observation window: 2026-11-28T08:55:00Z..09:25:00Z
  Sources: E-01..E-05
Out of scope:
  Attribution to a named person without identity evidence
  Content-level exfil claim without app/endpoint evidence
Constraints:
  No decrypt of user TLS content
  One flow sensor has packet sampling
Approval:
  IR lead and asset owner
```

The **collection window** and **reported window** may differ; document both if retention or filtering narrowed scope.

### 3.3. Keep a Service Dependency Diagram

```mermaid
flowchart LR
    A["Source application"] --> F["Firewall/NAT"]
    F --> P["Egress proxy"]
    P --> X["External address"]
    A --> D["DNS resolver"]
    A --> B["Database"]
    F --> L["Flow logs"]
    P --> H["Proxy logs"]
    A --> E["EDR/app logs"]
```

Readers must know **where each sensor sits**. If the source calls a proxy, the destination IP seen by the firewall may be only the proxy; linking users/URLs requires proxy logs and identity mappings.

### 3.4. Set Evidentiary Thresholds Upfront

Before collecting, define:

- What suffices to conclude a **connection was attempted**?
- What suffices to conclude **handshake/transport establishment**?
- What suffices to conclude an **application request succeeded**?
- What suffices to conclude **data exfiltration**?
- What suffices to conclude **attribution to a user/process**?

Never move the evidentiary goalpost after seeing results just to fit an initial hypothesis.

## 4. Evidence Inventory: Provenance, Integrity, and Chain of Custody

### 4.1. Evidence Spans Many Types, Not Just PCAP

| Evidence | What It Can Supply | Limits to Document |
|---|---|---|
| PCAP/PCAPNG | Headers, timing, flags, partial payloads at capture point | TLS/QUIC, snaplen, offload, drops, capture point |
| NetFlow/IPFIX/sFlow | IP/port/protocol, bytes, counters, timestamps | Sampling, aggregation, flow timeouts, NAT context |
| Cloud flow logs | Traffic metadata and actions per cloud provider | Misses individual packets; lag/semantics vary by platform |
| Firewall/IPS | Policy decisions, session state, detections | Rule ordering, NAT stage, logging/sampling |
| DNS resolver logs | Queries/responses/policy, clients, timestamps | Caching, encrypted DNS bypass, missing QNAME context |
| Proxy/WAF/CDN | HTTP/CONNECT host, URL if visible, user, action | TLS/QUIC visibility and forwarded identity |
| VPN/IdP/NAC | Session/user/device identity and login state | Session sharing, clock skew, conditional access |
| Kubernetes/CNI | Pod UID, network policy verdict, node binding | Pod IP reuse, hostNetwork, overlay visibility |
| EDR/OS | Process/socket/user session events | Endpoint compromise can cause log gaps/tampering |
| App/DB audit | Request ID, action, object/tenant, logical bytes | Instrumentation coverage, log retention |
| Config/change audit | Route/firewall/SG/DNS/policy edits | Events may lag or omit effective data-plane state |

No source guarantees completeness on its own. Source selection must align with **investigative questions and observability**.

### 4.2. Evidence Register

```text
Evidence ID: E-01
Case ID: NF-2026-011
Type: PCAPNG
Original filename: capture-node-a-20261128.pcapng
Acquired from: approved CNI/host capture interface
Observer location: node-a, interface ens5, ingress+egress
Acquired by: IR analyst (role/identifier)
Acquisition start/end (UTC):
  2026-11-28T09:00:00Z / 2026-11-28T09:15:00Z
Original clock accuracy/time source:
  NTP monitored, uncertainty not yet quantified
Capture settings:
  BPF: host <documented-lab-peer> and tcp port 443
  snaplen: 128
  drop counters: preserved separately
Hash algorithm: SHA-256
Original SHA-256: <computed from actual file; not an invented value>
Evidence storage: restricted evidence vault ID/path
Access/retention: case policy
Known limitations:
  One vantage, capture filter excludes DNS/QUIC
```

Every piece of evidence needs a persistent ID; **dashboard screenshots** should generally be treated as derived exhibits tied to a query/time range and dataset, never replacing raw logs/PCAPs.

### 4.3. What Do Hashes Prove?

SHA-256 verifies that a file's contents **did not change** between hash computation and verification:

```bash
# Read-only: on an authorized evidence file.
sha256sum evidence-01.pcapng
```

In PowerShell:

```powershell
Get-FileHash -LiteralPath 'evidence-01.pcapng' -Algorithm SHA256
```

Matching hashes at receipt and analysis prove **file integrity since hashing**. They **do not prove**:

- The file captured every packet.
- The sensor was correctly placed/configured.
- The file came from the claimed device without spoofing.
- The logs were written by an untampered actor.
- The "attacker" conclusion is right.

Strengthening provenance requires acquisition logs, source authentication, secure storage, timestamps, and access controls.

### 4.4. Separating Originals and Working Copies

```text
Original evidence (read-only / controlled vault)
     |
     +---- verified working copy
                  |
                  +---- filtered extract / subset
                  +---- normalized CSV/JSON
                  +---- analysis notes / figures
```

Never edit originals directly when using Wireshark/PCAP tools to filter, merge, redact, or convert formats. Record **parent–child lineage of derivatives**, hashes, and exact scripts/queries so reviewers can trace back.

### 4.5. Chain of Custody

Minimal entries:

| Event | Actor / Action | Evidence ID | UTC Time | Storage | Notes |
|---|---|---|---|---|---|
| Acquire | Analyst A | E-01 | T1 | Restricted vault | BPF/snaplen and capture drop counters |
| Transfer | Analyst A → Custodian B | E-01 | T2 | Secure channel | Pre/post hashes |
| Copy for analysis | Custodian B | W-01 derived from E-01 | T3 | Isolated workspace | Copy hash verified |
| Produce exhibit | Analyst C | X-01 derived from W-01 | T4 | Case report | Filter/query and redaction noted |

Names and `T1..T4` are placeholders. Chain-of-custody management supports **auditability/integrity**; it does not automatically certify legal admissibility in every jurisdiction.

### 4.6. Metadata That Must Be Recorded Completely

- Source system, collection point, interface/VRF/namespace.
- Tool, version, OS/driver/capture backend.
- BPF, capture duration, snaplen, sampling, and packet drop counters.
- Export query/version/API parameters and field semantics.
- Clock source/timezone/resolution and expected skew.
- NAT/route/policy/software versions at incident time.
- Authentication/authorization for data collection.
- Acquisition, transfers, analysis, redaction, and retention.

This metadata allows others to distinguish **input data flaws** from **analyst reasoning errors**.

## 5. Verifiable Timelines: UTC, Timestamps, and Error Bounds

### 5.1. One Timestamp Field Can Have Multiple Meanings

A flow record may include:

- `flowStartMilliseconds`: when the exporter recorded flow start per its clock.
- `flowEndMilliseconds`: record closure/end timestamp.
- Collector receive timestamp: when the record reached the collector.
- Index/ingestion timestamp: when the record was parsed/indexed.
- Time displayed in UI: converted into the viewer's timezone.

Using ingestion time as event time can cause a flow exported 5 minutes late to appear as traffic occurring **after** a firewall policy change. Declare which timestamp field is used per log source.

### 5.2. Formatting Timestamps Unambiguously

Prefer RFC 3339/ISO 8601 timestamps with explicit timezone:

```text
2026-11-28T09:14:03.250Z
2026-11-28T16:14:03.250+07:00
```

These two strings denote the exact same instant when offsets are properly interpreted. Never write bare `09:14` in evidence shared across sites or regions. For devices logging only local time, record timezone/DST rules and conversion logic.

### 5.3. Skewed Clocks Can Invert Event Order

```text
True event sequence:
  Source SYN transmitted      t=0 ms
  Destination SYN received    t=5 ms

Clock condition:
  Source clock:      +20 ms
  Destination clock: -20 ms

Observed timestamps:
  Source: +20 ms
  Destination: -15 ms
```

Subtracting raw timestamps yields "negative 35 ms latency". The error stems from **clock offset**, not packets traveling backward in time.

When events are very close together, instead of asserting strict order, state:

> The two events fall within overlapping time intervals once clock error is accounted for; current data is insufficient to establish which occurred first.

### 5.4. Uncertainty Intervals Instead of False Precision

If an event timestamp is \(t\) with estimated uncertainty \(\delta\), its plausible window is:

\[
t_{\mathrm{actual}} \in [t-\delta,\ t+\delta].
\]

Suppose event A = `09:00:00.100 ± 50 ms` and event B = `09:00:00.120 ± 50 ms`. Their intervals overlap, so there is **insufficient basis** to state A definitely preceded B. Actual uncertainty can come from clock sync, capture hooks, buffering, or log exports.

Do not present this formula as a guaranteed bound if the device provides no data on \(\delta\); in that case, report **uncertainty unknown**.

### 5.5. Timeline Evidence Table

| UTC Time | Source / Event ID | Observation | Time Reliability | Related Step |
|---|---|---|---|---|
| 09:12:03.102 | E-01 frame 104 | TCP SYN from source A to X | NTP status documented | Connection attempt |
| 09:12:03.109 | E-02 log 33 | Firewall deny matching tuple | Clock uncertainty unmeasured | Possible policy block |
| 09:12:03.500 | E-03 event 17 | App connect timeout | App log second-level resolution | User-visible symptom |
| 09:15:00 | E-04 change 8 | Firewall rule version updated | API event timestamp | Change timeline |

This table is a **simulated dataset**. Claiming "the 09:15 rule update caused the 09:12 SYN deny" would be nonsensical here; check log import lag and effective rule deployment time before claiming causation.

### 5.6. Timeline Normalization Workflow

1. Record source timezone, event-time field, offset, and precision.
2. Inspect NTP/PTP status if available, sync losses, and clock jumps.
3. Convert to UTC while retaining **raw timestamps** for auditability.
4. Separate event time from collector/ingestion time.
5. Flag uncertainty, gaps, duplicate records, and out-of-order events.
6. Correlate by **source identity, flow/session/request ID**, not proximity of timestamps alone.
7. Never claim causal ordering from two unsynchronized clocks without corroborating evidence.

## 6. Packet Captures: Bounded Observational Evidence

### 6.1. PCAP Is Not the Whole Network

Captures may occur at client NICs, servers, firewall ingress/egress, switch SPANs, TAPs, virtual switches, cloud mirrors, Kubernetes Pod/node/CNI, or VPN endpoints. Each has **different data-path visibility**.

```mermaid
flowchart LR
    C["Client NIC: E-01"] --> F["Firewall/NAT"]
    F --> P["Proxy"]
    P --> S["Server NIC: E-02"]
    F -. "DENY/ALLOW log E-03" .-> L["SOC evidence"]
    P -. "Request log E-04" .-> L
```

If E-01 sees a SYN while E-02 does not, that alone does not prove the firewall dropped it: packets may take an alternate route, a proxy may open a separate flow, NAT may change the tuple, or sensor E-02 may have dropped packets. Proving a drop requires policy verdicts, route/NAT mappings, and capture health metrics.

### 6.2. Metadata Attributes to Record

```text
Capture point:
  source host/node/site, interface, namespace, direction
Capture technology:
  libpcap, SPAN, TAP, cloud mirror, CNI/eBPF
Packet fidelity:
  snaplen, DLT, filter, dropped packets, mirror oversubscription
Network conditions:
  NAT, proxy, overlay, tunnel, IPv4/IPv6, offloads
Time:
  start/end UTC, timestamp precision, clock uncertainty
Tool version:
  capture and decoder tools
```

### 6.3. Capture Artifacts That Cause False Inferences

- **Checksum offload:** host captures may log incomplete TCP checksums before NIC offloading finishes.
- **TSO/GSO/GRO:** packet lengths on the host may differ from Ethernet frames on the wire.
- **SPAN duplication:** the same packet mirrored across multiple ports mimics TCP retransmissions.
- **SPAN oversubscription:** mirrored copies drop while production traffic succeeds.
- **BPF filters:** capturing only `tcp port 443` misses DNS, UDP/443 QUIC, and ICMP PMTUD.
- **Overlays/VPNs:** physical node NICs may see outer UDP tunnels or ciphertext instead of inner IP/HTTP.
- **PCAP truncation:** a short `snaplen` does not prove the wire packet was truncated.

Reports should state **which artifacts were checked or remain unexcluded**, rather than citing every Wireshark warning as proof of network failure.

### 6.4. Two-Point Capture Test

Suppose:

```text
E-01 source capture:
  SYN seq=1000
  SYN seq=1000 (later, possible retransmit)

E-02 destination capture:
  SYN seq=1000 received
  SYN-ACK seq=7000 ack=1001 transmitted
```

Solid conclusions:

- SYN appears in E-01 and E-02 consistent with the test flow.
- SYN-ACK was recorded at destination capture E-02.

Not yet proven:

- That the client received the SYN-ACK.
- Which exact hop dropped the response if E-01 missed SYN-ACK.
- Why the source retried if clocks/sensors lack reliability data.

A strong report specifies **next verification steps**, such as return-path capture, firewall state logs, and asymmetric route checks.

### 6.5. DLT, Encapsulation, and Parsing

In PCAPNG, multiple interfaces can have distinct link-layer types and timestamp resolutions. On Linux, capturing on `any` uses *cooked capture*, lacking physical Ethernet headers. For VXLAN/Geneve/IPsec/WireGuard, outer `src`/`dst` differ from inner flows.

To conclude Pod IPs from underlay captures, prove the tool decapsulated the exact outer layer. Never look at a node-to-node UDP tunnel and report "Pods only call UDP ports" when inner packets are TCP/443.

### 6.6. Encrypted Traffic and Content Limits

For TLS 1.3 and QUIC, many application/handshake fields are encrypted. Network PCAPs can still supply:

- Client/server IPs/ports where visible.
- Packet sizes, timing, and partial handshake metadata per protocol.
- TCP flags or UDP flows.
- TLS errors where observable.

They normally **do not prove URL paths, API methods, JWT subjects, or specific payloads**. Concluding "user downloaded data X" requires authenticated application/DB audits, endpoint/process telemetry, or another authorized L7 source.

## 7. Flow Logs: Avoiding Over-Interpretation of Bytes and Connections

### 7.1. Flow Records Are Aggregated Data

Sample record:

```json
{
  "first_seen_utc": "2026-11-28T09:12:03Z",
  "last_seen_utc": "2026-11-28T09:12:09Z",
  "src_ip": "192.0.2.20",
  "src_port": 51732,
  "dst_ip": "198.51.100.40",
  "dst_port": 443,
  "proto": "TCP",
  "bytes": 82000,
  "packets": 74,
  "action": "ACCEPT"
}
```

This is a **simulated schema**. Platforms define `bytes`, `packets`, `action`, timestamps, and direction differently. An `ACCEPT` field in cloud flow logs may indicate only that network policy allowed traffic at a hook—**not that an HTTP request succeeded or the receiver processed all data**.

### 7.2. Separating Direction and Counters

If a record captures one interface direction, do not sum bidirectional traffic as one-way exfiltration. Before summing bytes, clarify:

- Does the exporter sit pre- or post-NAT?
- Does it see one direction or both?
- Are there mirrored/duplicate records?
- Did active timeouts split one TCP connection into multiple records?
- Is there sampling, estimation, or truncated windows?
- Does `bytes` count Layer 2, Layer 3, or a provider-specific definition?

### 7.3. Calculations with Units and Assumptions

Example: 1,200,000,000 bytes over 4 minutes per a verified counter definition:

\[
\text{Average reported rate}
=\frac{1{,}200{,}000{,}000 \times 8}{4\times60}
=40{,}000{,}000\ \mathrm{bit/s}
=40\ \mathrm{Mbit/s}.
\]

This is the **average rate of reported bytes over the 4-minute window under stated assumptions**, not peak network throughput, nor does it prove plaintext or exfiltration. When figures are sampled/aggregated, state the estimation method and uncertainty.

### 7.4. Never Double-Count Flow Records

A network path may be observed at:

```text
Node egress → NAT gateway → cloud firewall → web proxy
```

If each point exports flow records, summing bytes across all points **counts the same traffic multiple times**. Aggregate only observation domains under defined reconciliation rules—e.g., measuring at one reference point or using application-level user-facing byte logs.

### 7.5. Sampling and Record Gaps

With sFlow packet sampling, absence does not prove no traffic. With IPFIX/NetFlow, exporters can drop records under load or apply active/inactive timeouts and aggregation. Cloud flow logs can have **delivery lag, aggregation windows, or skipped/dropped fields** depending on the service.

Any "no flows observed" claim must be bounded:

> No records matched the filter in dataset E-02 on interfaces A/B during T. Sensor availability was verified, though sampled traffic and out-of-scope paths are excluded from this finding.

## 8. Correlation: Proving Which IP Belonged to Which Workload/User When

### 8.1. An IP Is Not an Immutable Identity

Mapping types:

- DHCP leases: IP ↔ MAC/client ID over an interval.
- NAT: private tuple ↔ public tuple + timestamp.
- VPN: tunnel IP ↔ authenticated session/user/device.
- Proxy: client identity ↔ HTTP CONNECT/request ↔ upstream connection.
- Kubernetes: Pod IP ↔ UID/namespace/service account/node at event time.
- Cloud: ENI/NIC/IP ↔ instance/resource/account within window.
- Firewall/load balancer: client flow ↔ VIP/backend flow when session/correlation IDs exist.

**Never map yesterday's IP to whichever asset holds that IP today.**

### 8.2. Pod IP Reuse Example

```text
09:00 Pod orders-api-1 UID=A gets 10.244.1.17
09:20 Pod UID=A terminates
09:21 Pod batch-worker-2 UID=B gets 10.244.1.17

Flow event at 09:12: 10.244.1.17 → DB:5432
```

Attributing the 09:12 flow to UID=B by running `kubectl get pods` at 09:30 is wrong. You need historical Pod UID ↔ IP assignment at event time, with clock uncertainty smaller than the handoff gap.

### 8.3. NAT/Proxy Alters Tuples

```text
Original:
  Pod 10.244.1.17:51234 → 198.51.100.40:443

After SNAT:
  NAT public 203.0.113.8:61111 → 198.51.100.40:443

Proxy upstream (if used):
  Proxy 203.0.113.10:52200 → 198.51.100.40:443
```

An outermost firewall record showing only `src=203.0.113.8` cannot tell which of hundreds of Pods behind shared NAT sent the traffic. Locate NAT session mappings + event time, or upstream proxy logs containing authenticated client identities.

### 8.4. Source Attribution Has Multiple Tiers

| Tier | Permissible Statement | Evidence Needed to Go Further |
|---|---|---|
| Network address | "Traffic from IP X at point P" | Address ownership at event time |
| Host/VM/Pod | "IP X bound to asset A during T" | Lease/NAT/IP allocation/Pod UID |
| Process/service | "Process/service S generated the flow" | Trustworthy EDR/eBPF/socket/app logs |
| User session | "Session U is associated" | IdP/VPN/proxy auth binding and token context |
| Human actor | "An individual intentionally performed the action" | Requires evidence beyond network IP/login; avoid guessing |

Valid accounts stolen by attackers or shared devices separate **user attribution** from **human attribution**. Explicitly state which tier you reached.

### 8.5. Trusted Proxy Chains and Forwarded Headers

`X-Forwarded-For`, `Forwarded`, or similar headers can be spoofed by clients if gateways/origins do not enforce trusted proxy chains. Use them for client IP attribution only when:

- Trust boundaries are explicitly configured.
- Proxies strip/normalize untrusted incoming headers.
- Source logs and matching routes are verified.
- Request IDs or authenticated identities correlate across hops.

### 8.6. IPv4, IPv6, and Alternate Paths

An investigation querying only `ip.addr == 192.0.2.20` or IPv4 firewall logs can miss:

- Global IPv6 connections to the same service.
- IPv6 DNS AAAA paths.
- Alternate VPN tunnels/egress proxies.
- Cloud private endpoints or cross-VPC links.
- QUIC UDP/443 when filtering only TCP/443.

Scope statements must list checked address families/protocols and uncovered blind spots.

## 9. Repeatable Methods: Queries, Tools, and Transformations

### 9.1. A Screenshot Is Not a Methodology

A dashboard screenshot stating *"37 connections"* lacks:

- Which dataset or query backend?
- Exact filter, field schema, and time window?
- Did the UI apply local timezone conversions?
- Was deduplication, sampling, retry handling, or aggregation applied?
- Is it counting **connections, flows, records, or packets**?
- Tool/query version, parser, and export method?

Reports must include **exact queries or reproducible instructions**, not just screenshots of results.

### 9.2. Analysis Step Manifest

```yaml
# Method description schema, not output from an actual tool run.
analysis_id: A-01
purpose: Count TCP SYN attempts to lab destination
input_evidence:
  - E-01
input_hash_verified: true
software:
  name: tshark
  version: "<record-actual-version>"
  platform: "<record-OS-and-build>"
query:
  display_filter: "tcp.flags.syn == 1 && tcp.flags.ack == 0"
  selected_fields:
    - frame.number
    - frame.time_epoch
    - ip.src
    - ip.dst
    - tcp.srcport
    - tcp.dstport
output:
  derived_evidence_id: X-01
  hash: "<computed-after-export>"
known_limitations:
  - "Capture only shows specified interface and time window"
  - "IPv6 fields not included in this particular extraction"
```

This is a **placeholder manifest template**, not a real analysis output. Never fill in tool versions or hashes without running and verifying them.

### 9.3. Inspecting PCAP Metadata

On an authorized file copy inside an analysis environment:

```bash
# Read-only commands; filenames are placeholders.
sha256sum evidence-01.pcapng
tshark --version
capinfos evidence-01.pcapng
```

`capinfos` reports file type, packet count, capture duration, and metadata/timestamps per version capabilities. **File start/end/duration values do not prove every packet in that interval was captured**; capture point, filters, and drops still govern coverage.

### 9.4. Exporting a SYN Table from a PCAP Copy

```bash
# Read-only input; stdout is derived data stored separately under access controls.
tshark -r evidence-01.pcapng \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e ip.src \
  -e ip.dst \
  -e tcp.srcport \
  -e tcp.dstport
```

Notes:

1. `-Y` is a **display filter** applied to already-read packets; it cannot recover packets missing from the PCAP.
2. `ip.src`/`ip.dst` will be empty for IPv6; add `ipv6.src`/`ipv6.dst` if IPv6 is in scope.
3. `frame.time_epoch` outputs seconds since epoch; precision depends on input and output formats.
4. Counting SYN packets **does not equal** counting unique TCP connections; retransmissions may be included.
5. TLS/QUIC, unrecognized packets, and varying link-layer types require matching filters/fields.
6. Exported files must receive an analysis ID, output hash, and access controls before sharing.

### 9.5. Capture Filters vs. Display Filters

```text
Capture BPF (during collection):
  host 192.0.2.20 and tcp port 443

Wireshark/TShark display filter (during analysis):
  ip.addr == 192.0.2.20 && tcp.port == 443
```

Capture BPF **drops packets before writing to disk**. Display filters control only which packets inside already-collected data are shown or exported. Reports must record **both capture filter and analysis/display filter** when applicable.

### 9.6. Log Queries Must Preserve Semantics

SQL pseudocode for normalized flow data:

```sql
-- QUERY PSEUDOCODE: verify actual column/table names and field semantics.
SELECT
    src_ip,
    dst_ip,
    dst_port,
    protocol,
    COUNT(*) AS records,
    SUM(bytes_observed) AS reported_bytes
FROM normalized_flow_records
WHERE event_time_utc >= '2026-11-28T09:00:00Z'
  AND event_time_utc <  '2026-11-28T09:20:00Z'
  AND dst_ip = '198.51.100.40'
GROUP BY src_ip, dst_ip, dst_port, protocol;
```

Never present `COUNT(*)` as unique connections if a flow emits multiple records due to timeouts. Verify:

- Is `bytes_observed` directional or bidirectional?
- Were records duplicated/replayed during collector retries?
- Did one NIC/source report to multiple exporter observation domains?
- Is event time properly normalized to UTC?
- Did filters omit IPv6/UDP, data gaps, or NAT translations?

**Re-running a query and getting the same number does not prove the metric's definition is right**; the data dictionary is part of the methodology.

### 9.7. Recording Transformations

| Step | Operation | Parameters to Record | Risk |
|---|---|---|---|
| Decode | PCAP → packet fields | Tool/version, DLT, protocol decoders | Parser differences |
| Filter | Select time/source/protocol | BPF, display filter, timezone | Excludes out-of-filter packets |
| Normalize | IPv6/IP, timestamps, units | Schema, mappings, conversions | Wrong units/offsets |
| Join | Flow ↔ NAT/VPN/Pod/IdP logs | Keys, matching windows, confidence | Identity misattribution |
| Aggregate | Packets/flows → counts/bytes | Group keys, dedup, sampling | Double-counting |
| Visualize | Tables → charts | Buckets, axes, smoothing | Masks outliers |
| Redact | Mask fields before sharing | Masking rules/version | Breaks verification links |

Every derived artifact must cite **input evidence IDs and transform IDs**. No single tool is mandatory; **precise reproducibility of description** matters more than vendor brand.

### 9.8. Graphical Tools and Manual Steps

For Wireshark/Grafana/SIEM UIs:

1. Record tool version and dataset/source.
2. Record verbatim filters/queries; capture screenshots if helpful for visual context.
3. Record time range with timezone, sampling, and panel transformations.
4. Export authorized raw rows/packet IDs for verification.
5. Save derived files and their hashes.
6. Record manual edits such as sorting, deduplicating, or hiding columns.

If a manual observation can only be described as "the chart looked weird", mark **judgment subjectivity** and add quantitative backing before making numerical claims.

## 10. Corroborating Sources and Handling Conflicting Evidence

### 10.1. Corroboration Is Not Opening Multiple Screens

Three dashboards querying **the same flow log table** are not three independent sources. Independent corroboration is stronger when sources have **distinct collection points and failure modes**, e.g.:

- Client PCAP + firewall decision log.
- Gateway request log + backend application audit.
- DNS resolver query event + endpoint process connection telemetry.
- Cloud VPC flow logs + Kubernetes CNI verdict.
- VPN authenticated session log + DHCP lease + EDR process.

Still, even independent sources can share a clock configuration or logging pipeline; assess **correlated failure modes**.

### 10.2. Hypothesis Corroboration Table

Hypothesis H1: *"The firewall blocked TCP SYN from node A to the DB."*

| Evidence | How It Supports H1 | Caveats |
|---|---|---|
| E-01 source PCAP has SYN | Source attempted connection | Does not prove firewall received it |
| E-02 firewall `DENY` log matching tuple | Matching policy decision exists | Must verify NAT stage/session ID/time |
| E-03 destination PCAP lacks SYN | Consistent with pre-target drop | Sensor could have missed direction/dropped packets |
| E-04 allowed-source → same DB succeeds | Positive control for listener/path | Test not strictly simultaneous |
| E-05 route table | Confirms firewall sits on path | Route snapshot may differ from incident time |

H1 is strongly supported when the **effective rule/flow verdict** matches the packet and the destination sensor is healthy; if E-03 lost logs, do not present negative evidence as absolute independent proof.

### 10.3. Never "Edit" Evidence to Force Agreement

If DNS logs report domain X while proxy logs report host Y:

- X may CNAME to Y, redirect, the proxy may resolve separately, or different requests overlapped.
- Clock skew or client NAT identity mismatch may exist.
- Log parsers may map fields wrongly.
- An alternative malicious path or browser prefetch may be involved.

Record the **contradiction** and test each hypothesis. Never silently drop an inconvenient log line or crown one source "ground truth" merely because it fits expectations.

### 10.4. Classifying Missing Evidence

| Status | Example | Interpretation |
|---|---|---|
| **Expected absence** | Firewall drops before server; server PCAP lacks SYN | Consistent with hypothesis, not standalone proof |
| **Visibility gap** | Collector stopped receiving events from node | Cannot infer traffic absence |
| **Out of scope** | Capture covered IPv4 TCP only | Says nothing about IPv6/UDP |
| **Data expired** | NAT mappings aged past retention | Attribution cannot be confirmed |
| **Not collected** | Destination application logs absent | App content unconfirmed |
| **Contradictory evidence** | Proxy says ALLOW, firewall says DENY | Must distinguish two flows/layers |

Reports may explicitly state `INCONCLUSIVE`. A well-justified inconclusive finding beats an erroneous assertion.

### 10.5. Testing Alternative Hypotheses

Suppose an endpoint repeatedly sends SYNs with no response:

- H1: firewall deny.
- H2: destination listener down.
- H3: asymmetric route prevents responses reaching the source sensor.
- H4: capture sensor dropping packets.
- H5: NAT/proxy created another flow and filters targeted the wrong tuple.

**Elimination plan:**

```text
H1: Check firewall exact rule verdict + session mapping.
H2: Check listener healthy + authorized positive control.
H3: Check destination response capture + return route.
H4: Check sensor kernel/mirror drops and independent logs.
H5: Check NAT/proxy mapping and actual post-transform tuple.
```

Not every hypothesis is easy to verify in production, yet reports must clearly list **which were tested and which remain open**.

## 11. Confidence, Error Bounds, and Claim Scope

### 11.1. Avoid Assigning "High Confidence" to Overly Broad Claims

Example:

```text
Finding:
  A TCP SYN to target IP was observed.

Confidence:
  High that the SYN appears in the specified capture.
  Low/unknown that the target application accepted data.
  Unknown attribution to a human user.
```

Attach confidence to **each specific proposition**, never blanket-apply it across every inference in an incident.

### 11.2. Descriptive Confidence Rubric

| Level | Suggested Definition | Example |
|---|---|---|
| **High** | Direct evidence, verified integrity/coverage, multiple compatible sources, main alternatives addressed | Firewall DENY with session ID matching ingress packet and verified policy version |
| **Moderate** | Credible evidence, though some alternative hypotheses remain unexcluded | Flow + DNS align on asset/time, lacking endpoint process telemetry |
| **Low** | Single limited source or inference reliant on multiple assumptions | Aged IP reputation feed without internal corroboration |
| **Unknown/Not assessable** | Insufficient data or unverified quality | Sensor offline, source attribution lost |

This is an **internal illustrative rubric**, not a standardized statistical score. If your organization maintains its own rubric, apply it consistently and cite its version.

### 11.3. Separate Uncertainty from Impact

A finding with **high impact but moderate confidence** may still warrant rapid containment. Conversely, a high-confidence DNS lookup may have **low impact** if produced by an internal sandbox.

```text
Confidence: How well does evidence support this claim?
Impact: What could happen or has been observed?
Urgency: How quickly should an authorized responder act?
```

Never substitute the severity of a hypothetical consequence for evidentiary confidence.

### 11.4. Avoid Fabricated Precision Probabilities

Never write "92% certain it is malware" simply because 11 of 12 indicators matched without a calibrated, validated model. In standard IR documentation, **grounded qualitative phrasing** with explicit limitations is more honest than pseudo-precise percentages.

### 11.5. Uncertainty from Sampling and Clocks

Sources:

- Unknown flow sampling rate → cannot deduce exact total connection counts.
- Skewed timestamps → cannot assert causal ordering.
- Missing NAT mapping → cannot assign source workload.
- Encrypted TLS → cannot determine payload.
- Sensor packet drops → cannot state absolute absence.
- Shared cloud IP → cannot attribute operator/domain ownership from IP alone.

Link limitations **directly to the affected findings** rather than burying them in a generic footer disclaimer.

### 11.6. Auditable Confidence Table

| Finding | Direct Evidence | Assumptions | Open Alternatives | Confidence |
|---|---|---|---|---|
| F-01: Source sent SYN | E-01 frame IDs | Capture point covers source | Driver/capture artifacts | High for "packet observed" |
| F-02: Firewall blocked SYN | E-02 policy deny log | NAT/session mapping accurate | Log reflects different flow, sensor loss | Moderate |
| F-03: Confidential data exfil | Only flow bytes | Payload held secrets | Legitimate backup, app retries | Low/Unknown |

Adjust confidence ratings as new evidence arrives; keep **report revision history** so changes in conclusions remain traceable.

## 12. Presenting Evidence via Unambiguous Tables, Charts, and Diagrams

### 12.1. What Is an Evidence Exhibit?

An exhibit is a derived excerpt supporting a specific claim, such as:

- A table of 5 packets illustrating a TCP handshake.
- A flow table grouped by source/destination/bytes.
- A timeline around a firewall policy change.
- A sensor-placement diagram.
- A log event screenshot paired with query and evidence ID.
- An egress chart over time showing sources, units, and data gaps.

Each exhibit requires:

1. ID such as `X-01`.
2. Provenance `E-01`, `E-03`, etc.
3. Method `A-01` plus filters/transformations.
4. Timezone/units/legend.
5. Limitation annotations.
6. Redacted copy if shared broadly.

**A chart lacking a time axis or data source is not verifiable evidence for any conclusion.**

### 12.2. Choosing Meaningful Visuals

| Question | Recommended Visual | Avoid |
|---|---|---|
| When did the event start? | UTC timeline with source/event IDs | Local times without timezone |
| How sharp was the traffic spike? | Windowed rate with bytes/s units and sampling notes | Plotting cumulative counters as throughput |
| Did many hosts communicate? | Table of distinct identities/time bins | Counting NAT IPs as unique users |
| Which evidence supports F-01? | Finding-to-evidence matrix | Dashboard screenshot lacking query |
| Where were packets lost? | Path diagram with two-point captures | Speculative arrows omitting sensors |
| When did policy change? | Change timeline + effective config version | Confusing API call time with data-plane effective time |

### 12.3. Never Conceal Missing Data

If a collector lost logs from 09:05–09:10, charts must explicitly display the **gap**. Never draw a continuous interpolated line across missing intervals or fill gaps with 0 without labeling it.

```text
09:00–09:05  collected
09:05–09:10  NO DATA (collector disconnected)
09:10–09:20  collected
```

Never conclude "no unauthorized access occurred from 09:05–09:10" from a gap with zero data.

### 12.4. Rounding and Unit Conventions

Distinguish:

- Byte vs. bit (`B` vs. `b`).
- Decimal GB (`10^9` bytes) vs. binary GiB (`2^30` bytes).
- Wall-clock duration vs. active flow duration.
- Records vs. sessions vs. TCP packets.
- Source-to-destination vs. bidirectional traffic.

For example, 1,200,000,000 bytes ≈ 1.2 GB ≈ 1.118 GiB: same data, different units. State **raw measured values** alongside conversions used in decisions.

### 12.5. Linking Findings to Architecture Diagrams

```mermaid
flowchart LR
    A["Pod A (UID at event time)"] -->|"E-01: source SYN"| N["NAT gateway"]
    N -->|"E-02: translated flow"| F["Firewall"]
    F -->|"E-03: DENY decision"| X["External endpoint"]
    F -. "Follow-up" .-> L["Application/EDR logs"]
```

This diagram is purely a sample. In real reports, **never draw an arrow saying "packet reached external endpoint"** when you only have an upstream firewall DENY; label it "attempted flow" or terminate the arrow at the PEP.

## 13. Structure of a Verifiable Findings Report

### 13.1. Two-Audience Layered Structure

**Decision layer (executive/incident summary):** answers *what is known, impact, confidence, needed actions, and remaining unknowns*. Do not dump raw PCAP frames onto page 1.

**Technical layer (analysis/evidence appendix):** lets another analyst audit claims via raw evidence IDs, tool versions, queries, timelines, transformations, and limitations.

A report with only technical details leaves the incident commander struggling to act; one with only summaries leaves reviewers unable to verify anything.

### 13.2. Mandatory Sections and Corresponding Questions

| Section | Question |
|---|---|
| Metadata/Version | Which case, author, reviewer, status, UTC date, and security classification? |
| Executive summary | What are the key conclusions and confidence levels? |
| Scope & objectives | Which questions, assets, and timeframes were investigated? |
| Environment/path | Where are sensors, NAT, proxies, firewalls, routes, and TLS endpoints? |
| Evidence inventory | Which evidence, collector, hashes, storage, and limitations? |
| Methods | Which tools, queries, filters, versions, normalizations, and join keys? |
| Timeline | Events and clock uncertainty? |
| Findings | Claim–observations–analysis–alternatives–confidence? |
| Impact & residual risk | Which users/data were affected or remain unconfirmed? |
| Response actions | What was done, who approved it, outcomes, and rollback? |
| Recommendations | Next actions, owners, and closure criteria? |
| Appendix | Repeatable tables/excerpts, authorized logs/configs? |

### 13.3. Reusable Report Template

```markdown
# Network Forensics Findings Report — <CASE_ID>

**Status:** Draft / Peer-reviewed / Final
**Classification:** <INTERNAL / RESTRICTED / ...>
**Author / Reviewer:** <ROLE + ID>
**Revision:** <VERSION> — <UTC_TIMESTAMP>
**Incident:** <INCIDENT_ID>

## 1. Executive summary
- Verified facts:
- Most important finding IDs:
- Assessment and confidence:
- Immediate action required:
- Residual questions:

## 2. Scope and questions
- In-scope assets, services, network paths:
- UTC observation/acquisition windows:
- Questions Q-01..:
- Explicit out-of-scope items:

## 3. Environment and observation points
- Diagram of source / NAT / firewall / proxy / destination:
- Sensor location and coverage:
- Relevant network/policy versions:

## 4. Evidence register
| ID | Original source | Time | SHA-256 | Custody | Limitations |
|----|-----------------|------|---------|---------|-------------|
| E-01 | <...> | <...> | <actual hash> | <...> | <...> |

## 5. Methods and transformations
- Tools / versions / platform:
- Filters / queries / parameters / scripts:
- Parsing and normalization rules:
- Join keys and deduplication:
- Data quality and clock uncertainty:

## 6. Timeline
| UTC time | Source/event ID | Observation | Uncertainty |
|----------|-----------------|-------------|-------------|

## 7. Findings
### F-01 — <Precise claim>
- Direct observations:
- Evidence and exhibit IDs:
- Calculations / derivations:
- Supporting evidence:
- Contradictory evidence:
- Alternative hypotheses:
- Confidence and limitations:
- Effect on case questions:

## 8. Impact / response
- Verified impact:
- Potential but unconfirmed impact:
- Containment performed and approval:
- Post-action tests and residual risks:

## 9. Recommendations
| Action | Owner | Priority | Evidence to close |
|--------|-------|----------|-------------------|

## 10. Peer review and revision history
- Reviewer questions and responses:
- Open disputes:
- Revision ID, date, change summary:

## 11. Appendices
- Evidence manifest, sanitized query outputs, diagrams:
- Instructions to access raw restricted evidence:
```

This template is a **structural skeleton**, not a completed report. Fill `<...>` placeholders solely from verified evidence and authorized records.

### 13.4. Consistent Structure for Each "Finding"

Sample finding register table:

| ID | Finding Statement | Primary Basis | Confidence | Status |
|---|---|---|---|---|
| F-01 | TCP SYN attempts from A observed during T | E-01 frames 10–45 | High (observation) | Supported |
| F-02 | Firewall denied matching flow | E-02 rule event + NAT map | Moderate | Supported with caveat |
| F-03 | Sensitive data exfiltration occurred | Only aggregate bytes | Unknown | Not established |

Readers must see immediately that F-03 is **not proven**, even if F-01 and F-02 are completely accurate.

### 13.5. Disclosure Tiers: Internal, SOC, Legal, Management

A report for business owners may use asset names and high-level conclusions. Evidence appendices may contain:

- Internal IP/MACs, topology, user/account identities.
- Packet metadata, URL paths, filenames.
- Security rule/configuration details.
- Endpoint processes/command lines.

Because these are sensitive, apply **classification, access controls, and redacted editions**. Mark removed fields "redacted" with a verifiable link to the controlled original for authorized reviewers—never replace redacted values with fabricated placeholders.

## 14. End-to-End Example: From Exfiltration Alert to Valid Findings

### 14.1. Hypothetical Context

An `orders-api` app in Kubernetes region R triggers an "anomalous outbound volume" alert. Simulated dataset:

```text
E-01  Network flow record:
      09:10:00Z–09:14:00Z
      NAT public IP 203.0.113.8 -> 198.51.100.40 TCP/443
      outbound reported bytes 1,200,000,000

E-02  NAT session mapping:
      09:09:58Z–09:14:30Z
      10.244.1.17:51234 -> 203.0.113.8:61111

E-03  Kubernetes pod allocation history:
      Pod UID orders-a held 10.244.1.17 from 08:55Z to 09:18Z

E-04  DNS resolver:
      09:09:55Z query backups.lab.example.test from source

E-05  Application job log:
      09:10Z approved scheduled backup job started

E-06  Collector health:
      Flow exporter reported no drops in available counters
```

Names and timestamps are a **simulated case study**. No real PCAP/log files exist; never cite them as evidence from a live environment.

### 14.2. Initial Analysis

- E-01 confirms the **exporter reported 1,200,000,000 bytes** on the flow record under assumed semantics.
- E-02 and E-03 support mapping the public NAT flow to Pod UID `orders-a` at event time.
- E-04/E-05 suggest a legitimate backup job ran around the same time.
- There is no application content audit, object transfer receipt, DB query log, or confirmation from the destination.

We cannot conclude "malware exfiltrated 1.2 GB of confidential data" from E-01 alone.

### 14.3. A Verifiable Calculation

In the example, over a 4-minute window:

\[
\text{Rate}_{\mathrm{avg}}
=\frac{1{,}200{,}000{,}000 \times 8}{240}
=40\ \mathrm{Mbit/s}.
\]

And:

\[
1{,}200{,}000{,}000\ \mathrm{bytes}
=1.2\ \mathrm{GB}
\approx 1.118\ \mathrm{GiB}.
\]

In a real report, state whether the `bytes` field covers **one direction** and whether record duplication/active timeouts occurred. If unknown, do not treat the calculation as true application bytes transmitted.

### 14.4. Three Findings Written from the Same Data

**F-01 — Outbound bytes reported**

> Collector logged a flow record from the public NAT IP to destination TCP/443 with 1,200,000,000 bytes during 09:10–09:14 UTC. High confidence for the **recorded metric value**, conditional on integrity and data dictionary; payload content and server-side delivery remain unverified.

**F-02 — Source association**

> NAT session and Pod allocation records in the same window indicate the connection belonged to Pod UID `orders-a`. Moderate-to-high confidence assuming complete clock/tuple mappings; exact process inside the Pod is unverified.

**F-03 — Exfiltration**

> Current data is **insufficient** to confirm unauthorized sensitive-data transfer. E-05 shows a scheduled backup job requiring verification; destination receipts, application/DB audits, and process compromise evidence are absent. Conclusion: **INCONCLUSIVE**, not confirmed exfiltration.

### 14.5. Checks That Increase Confidence

1. Verify the destination IP/hostname belonged to an approved backup service **at event time**.
2. Inspect app/backup logs for job ID, object set, data volume, and completion status.
3. Cross-check destination cloud object storage/server access logs where authorized.
4. Inspect container process/runtime/EDR and service account credentials.
5. Check whether observed traffic traversed proxies/VPN/IPv6/other NAT paths.
6. Check other flow records to rule out duplicate aggregation.
7. Review code/deploy/change audits prior to the alert to confirm the backup job.
8. If unauthorized activity is discovered, assess impact, containment, and data scope per IR runbook.

### 14.6. Updating Reports with Versioning When Results Change

Suppose new destination audit E-07 shows the transaction belonged to the completed backup job; this reduces exfiltration likelihood under the initial hypothesis, though authorization/ownership must still be checked. If E-07 instead reveals an unauthorized user/service account sending sensitive objects, the finding can advance to **supported unauthorized transfer**, while data sensitivity and human actor still require separate evidence.

Record:

```text
Revision 1: F-03 INCONCLUSIVE — destination evidence absent.
Revision 2: E-07 received; F-03 updated with reasons and audit.
Reviewer:
Previous claim retained in revision history.
```

**Never delete prior assessments from history** when new evidence alters conclusions; auditors may need to see which revision informed earlier IR decisions.

## 15. Twelve Common Reporting Pitfalls and Verifiable Alternatives

### Scenario A — DNS Query Treated as Successful C2

**Data:** Resolver logs query `beacon.bad.example.test`; response was NXDOMAIN per policy.

**Wrong:** "Host successfully connected to the C2 server."

**Evidence-aligned:** "Client at source X queried QNAME at T; resolver R returned NXDOMAIN per policy P." Concluding a connection requires flow/endpoint connection evidence; concluding compromise requires process/EDR/context.

### Scenario B — Multiple TCP SYNs Treated as Port-Scan Attack

**Data:** PCAP logs multiple SYNs to TCP/443 following a deployment.

**Wrong:** "Host scanned the network; operator is an attacker."

**Check:** Were repeated attempts to one destination or many ports? Are health probes/retry jobs running? Deployment timing? Were packet retransmissions double-counted? Report SYN counts vs. distinct destinations and label **potential scan/retry** if unresolved.

### Scenario C — Client PCAP Missing SYN-ACK

**Data:** Source shows SYN with no SYN-ACK seen.

**Wrong:** "Destination host did not reply."

**Check:** Server-side capture, firewall verdicts, return routing, asymmetric paths, SPAN/kernel drops. Proper phrasing: "No SYN-ACK observed at capture point C within filter/window."

### Scenario D — Cloud Flow `ACCEPT` Treated as HTTP 200

**Data:** Cloud network flow log action `ACCEPT`.

**Wrong:** "The API processed the request successfully."

**Check:** Gateway/HTTP logs, TLS connection, application traces, server/backend metrics. `ACCEPT` reflects L3/L4 network policy semantics at the observation hook, not L7 success.

### Scenario E — Post-NAT IP Attributed to One User

**Data:** Public egress IP appears in firewall flow logs.

**Wrong:** "Employee U uploaded data."

**Check:** Timestamped NAT translations, VPN session/device identity, proxy auth, process/app audits. State the exact attribution tier reached; an account session does not prove who sat at the keyboard.

### Scenario F — Shared CDN IP Treated as Dedicated Attacker Infrastructure

**Data:** Connection to an IP with bad reputation.

**Wrong:** "Host definitely contacted an attacker's server."

**Check:** Domain/CONNECT authority/DNS answers, SNI where visible and valid, shared cloud/CDN hosting, IP allocation timing. IP reputation reliability depends on context and freshness.

### Scenario G — Flow Bytes Treated as Confidential Payload

**Data:** IPFIX logs 650 MB outbound.

**Wrong:** "650 MB of customer data was stolen."

**Check:** Direction, byte semantics, duplication/sampling, app/DB audits, endpoint processes, destination logs, approved backups. Report only observed byte volumes if content evidence is lacking.

### Scenario H — Empty Logs During Outage Treated as Clean

**Data:** SIEM shows zero DNS/firewall alerts from 10:00–10:20; exporter was disconnected 09:58–10:25.

**Wrong:** "No malicious activity occurred during that period."

**Correct:** "No source data was collected during this window; absence cannot be verified." Flag the evidence gap on affected F-IDs and propose independent sources.

### Scenario I — PCAP Checksum Errors Treated as Packet Corruption

**Data:** Host capture flags many TCP bad checksums.

**Wrong:** "The NIC transmitted corrupted frames."

**Check:** Checksum offload, TSO/GSO/GRO, and wire-level captures/counters if available. Document capture fidelity limits; never alter production offload settings solely to make PCAPs look "pretty".

### Scenario J — Post-Incident Firewall Rule Edit Blamed as Root Cause

**Data:** Dashboard shows policy update at 09:20, app timeout at 09:19, and collector received flow record at 09:21.

**Wrong:** "The 09:20 policy change caused the 09:19 timeout."

**Check:** Event time vs. ingestion time, effective policy deployment time, timezones, clock skew, pre-existing config. Correlation is not causation.

### Scenario K — IPv4 Data Used to Conclude for the Whole Network

**Data:** IPv4 firewall shows zero connections to an IOC IP.

**Wrong:** "No C2 egress occurred."

**Check:** IPv6 AAAA/global routes, proxy/QUIC/DoH, VPN, direct cloud egress, endpoint telemetry. Explicitly scope reports as **IPv4-only** if other paths were unexamined.

### Scenario L — A "High Confidence" Report Ignoring Contradictions

**Data:** SOC has node PCAP and proxy logs that conflict.

**Wrong:** Pick one source, hide the other, and mark `High`.

**Check:** May reflect two separate proxy hops, NAT stages, or clock mismatch. Build a contradiction table, gather more evidence, and mark the finding pending review.

### 15.13. "Wrong Claim → Verification" Matrix

| Mistake | Missing Evidence | Reporting Fix |
|---|---|---|
| DNS query = C2 session | Transport/app evidence | Separate DNS event from connection |
| SYN = scan | Targets/ports/retries/EDR context | Count exact units and state alternatives |
| Missing SYN-ACK = server down | Return path/capture health | Add destination/verdict checks |
| `ACCEPT` = HTTP success | Gateway/app audit | Separate L3/L4 from L7 |
| NAT IP = user | Session/user/time binding | Attribute by tier |
| IP reputation = attacker | Hostname ownership/time | State source, confidence, shared IP |
| Flow bytes = exfil | Payload/app/DB logs | Report only measured volume |
| No logs = no activity | Sensor/collector coverage | Flag data gap |
| Bad checksum = wire corruption | NIC offload/wire evidence | Document fidelity limitations |
| Config change = cause | Effective timestamps/tests | Verify chronology |
| IPv4 absence = no egress | IPv6/alternate paths | Scope explicitly |
| Conflicting evidence ignored | Independent corroboration | Flag conflict/revise finding |

## 16. Lab: Writing and Verifying a Finding from Simulated Data

### 16.1. Objectives and Principles

This lab uses **instructor-created synthetic data in a test network**, requiring no malware creation, real-target attacks, or third-party traffic capture. Learners must:

1. Register evidence IDs, sources, hashes, and observation limitations.
2. Run filtering/calculations on **working copies**.
3. Build a UTC timeline.
4. Compare flow, DNS, NAT, firewall, and app events.
5. Write at least three bounded findings.
6. Provide alternative explanations and confidence levels.
7. Produce a report independently verifiable by a peer.

### 16.2. Simulated Dataset

```text
E-01 sample.pcapng       Read-only PCAP from lab client
E-02 flow.jsonl          Synthesized flow records
E-03 dns.jsonl           Synthesized DNS resolver events
E-04 fw.jsonl            Synthesized firewall policy decisions
E-05 nat.jsonl           Synthesized NAT translations
E-06 pod-history.csv     Synthesized Pod UID / IP time ranges
E-07 app-audit.jsonl     Synthesized application job logs
E-08 collector.jsonl     Synthesized sensor health/drops
E-09 changes.jsonl       Synthesized policy/deploy changes
```

**These filenames represent a desired lab inventory, not files generated by this article.** Instructors must generate or supply real test datasets with SHA-256 hashes and documented field semantics. Never fabricate hashes/timestamps outside real files.

### 16.3. Lab Topology

```mermaid
flowchart LR
    C["Lab client / Pod"] --> D["Resolver"]
    C --> N["NAT / Firewall"]
    N --> P["Proxy"]
    P --> S["Approved mock server"]
    C --> A["Mock application"]
    D --> E["Evidence collector"]
    N --> E
    P --> E
    A --> E
```

Network paths and endpoints belong to an **authorized sandbox**; never send packets to documentation IPs on the Internet or real IOCs.

### 16.4. Step 1 — Check Integrity and Metadata

```bash
# Run on authorized lab files; do not alter contents.
sha256sum sample.pcapng
capinfos sample.pcapng
tshark --version
```

Record:

- File checksum.
- File type, time range, packet count.
- Timestamp precision/clock assumptions.
- Tool version/OS.
- Capture point, filter, snaplen, and drops in acquisition notes.

Absence of `capture drops` metadata must never be recorded as `0 drops`.

### 16.5. Step 2 — Export SYN Events

```bash
# Read-only: select TCP SYN without ACK from the generated file.
tshark -r sample.pcapng \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields -E header=y -E separator=, \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e ip.dst -e ipv6.dst \
  -e tcp.srcport -e tcp.dstport
```

Note that **source SYN retransmissions** can cause multiple rows for one attempt/connection. Reports should distinguish `SYN packet observations` from `distinct 5-tuple attempts`.

### 16.6. Step 3 — Query JSON Logs

If the lab supplies JSONL with fields `event_time_utc`, `source`, `destination`, `action`, inspect using suitable tools (e.g., `jq`), letting the **actual data sample dictate filters**:

```bash
# Example reading lab JSONL with assumed field names.
jq -c 'select(.action == "DENY") |
  {event_time_utc, source, destination, policy_id}' fw.jsonl
```

Never invent nonexistent fields or assume `DENY` is the only possible state. If provider logs use `REJECT`, `DROP`, `BLOCK`, or `ACCEPT`, normalize per a documented data dictionary.

### 16.7. Step 4 — Join by Identity/Time

```text
Source packet tuple (E-01)
    ↓ matched by session/time
Firewall NAT mapping (E-05)
    ↓ source private IP at event time
Pod UID assignment (E-06)
    ↓ optional app process/job ID
Application audit (E-07)
```

Join logic must handle:

- Clock skew.
- Port reuse.
- Multiple concurrent sessions.
- IP/Pod reuse.
- NAT gateway mapping expiry.
- Proxies opening new connections with different tuples.

If a join yields two candidates with no tie-breaker, record attribution as **ambiguous** rather than picking one arbitrarily.

### 16.8. Matrix of 24 Verification Checks

| ID | Verification Check | Completion Criteria |
|---|---|---|
| **VF-01** | Evidence register includes source, ID, time, owner | Provenance and storage/permissions documented |
| **VF-02** | SHA-256 of original and copy | Hashes match, or discrepancy explained |
| **VF-03** | PCAP metadata/packet count | Capture point and tool version stated |
| **VF-04** | Snaplen/BPF/capture drops | Known/unknown status clearly flagged |
| **VF-05** | SYN frames exported with frame numbers | Query is repeatable |
| **VF-06** | SYN distinguished from established session | SYN not called HTTP success |
| **VF-07** | DNS queries and responses | Resolver, QNAME, rcode, timestamp recorded |
| **VF-08** | Firewall ALLOW/DENY mapping | Policy ID and effective stage clear |
| **VF-09** | Pre/post-NAT source mapping | Uses full tuple and exact time window |
| **VF-10** | Simulated Pod IP reuse | Correct UID bound at event time |
| **VF-11** | VPN/proxy session attribution if present | User not attributed from NAT IP alone |
| **VF-12** | UTC timestamp alignment | Raw + normalized times traceable |
| **VF-13** | Simulated clock skew | No erroneous one-way latency calculations |
| **VF-14** | Duplicate flow records | Double-counting checked |
| **VF-15** | Sampled/missing telemetry | Limitations stated accurately |
| **VF-16** | IPv4/IPv6 scope | Covered address families stated |
| **VF-17** | QUIC/TLS encrypted payloads | HTTP content not guessed |
| **VF-18** | Collector outage from E-08 | "No activity" not claimed during gap |
| **VF-19** | Policy change timeline | Event time separated from ingestion time |
| **VF-20** | Alternative hypotheses | At least 2 hypotheses with test plans |
| **VF-21** | Finding-to-evidence IDs | Every key claim traceable |
| **VF-22** | Per-finding confidence | Single global incident label avoided |
| **VF-23** | Restricted annex/redaction | Shared edition exposes no secrets |
| **VF-24** | Independent peer review | Peer re-runs one result and notes disagreements |

If the right data source/hook is unavailable for a case, mark **NOT RUN/INCONCLUSIVE**; never fabricate results just because they appear in lesson examples.

### 16.9. Sample Verification Check Result

```text
Test ID: VF-09
Question: Can external flow be linked to the lab Pod at event time?
Inputs:
  E-02 flow logs
  E-05 NAT mappings
  E-06 Pod history
Integrity:
  Raw hashes: <actual values>
Method:
  Filters, join keys, time window and scripts:
Checks:
  [ ] NAT tuple/time unique enough
  [ ] Pod UID lease interval matches event
  [ ] Clock uncertainty considered
  [ ] Alternate sources not omitted
Result: SUPPORTED / NOT SUPPORTED / INCONCLUSIVE / NOT RUN
Observations:
Limitations:
Reviewer:
```

### 16.10. Competency-Based Grading, Not Line Count

A strong deliverable enables **someone else to take the same inputs, apply the documented method, locate the exact frame/log IDs, and understand why a conclusion is supported or inconclusive**.

Never score work highly just for length or screenshot count. A concise, accurate finding backed by evidence and clear limits beats a verbose, unverifiable claim.

## 17. Peer Review, Challenge, and Version Control

### 17.1. Technical Review Goes Beyond Spellchecking

Reviewers should verify each finding:

1. Does the claim specify **source, destination, event type, scope, and time window**?
2. Do evidence IDs exist with matching hashes/custody and proper access controls?
3. Do re-run queries/filters reproduce the same derived data?
4. Are units, directions, NAT, and event-time mappings accurate?
5. Do independent sources corroborate or contradict?
6. Was **absence due to missing telemetry** evaluated?
7. Were alternative hypotheses listed and tested practically?
8. Is confidence tied to the **exact claim**, rather than masking uncertainty?
9. Are recommendations proportional to impact and evidence?
10. Did shared copies protect privacy/secrets while preserving internal verification links?

### 17.2. What Every Reviewer Must Record

```text
Review ID: RV-01
Reviewer role:
Report revision reviewed:
Evidence manifest/version:
Claims independently repeated:
  F-01: PASS / DIFFERENT RESULT / NOT RUN
  F-02: PASS / DIFFERENT RESULT / NOT RUN
Queries rerun and observed outputs:
Conflicts:
Unsupported claims:
Data limitations:
Requested changes:
Disposition:
  APPROVED / APPROVED WITH CAVEATS / RETURNED
Date UTC:
```

Someone merely marking "read" provides no independent verification. Select **highest-risk findings** for full re-execution while reviewing others against evidence and scope.

### 17.3. Avoiding Confirmation Bias

For example, an analyst told "malware exfiltrated to IP X" might inspect only flows to X and overlook:

- Backup connections to the same CDN.
- Flow records from another Pod sharing NAT.
- DNS caching and proxy re-origination.
- App job logs showing scheduled data transfers.
- Sensor outages hiding traffic from other sources.

Instruct reviewers to **look for data that could falsify the main hypothesis**, not just add confirming evidence.

### 17.4. Workflow When Two Analysts Disagree

1. Record the F-ID, claim, and both interpretations.
2. Compare evidence hashes/versions; are both reading the same data?
3. Compare queries/filters, timezones, and field semantics.
4. Pinpoint which assumption or mapping differs.
5. If unresolved, keep `DISPUTED`/`INCONCLUSIVE` with both rationales.
6. Collect additional data or seek a third review proportional to impact.
7. Update the revision and preserve the audit trail.

Never suppress minority assessments or alter evidence to force a "clean" narrative when an unresolved technical disagreement exists.

### 17.5. Revision History

| Revision | Status | Changes | Reason & New Evidence |
|---|---|---|---|
| v0.1 | Draft | Findings F-01/F-02 | E-01..E-05 |
| v0.2 | Peer review | Fixed byte units, updated clock uncertainty | Review RV-01 |
| v1.0 | Final | Accepted F-01, kept F-03 inconclusive | E-06, gap E-07 |
| v1.1 | Addendum | Added destination audit E-08 | New post-report evidence |

This illustrates **process only**. Reports used for containment decisions must retain their corresponding revision, even when later revisions update conclusions.

### 17.6. AI and Analytical Automation

ML/AI tools can assist with:

- Suggesting clusters of anomalous flows.
- Summarizing timelines and log patterns.
- Brainstorming alternative hypotheses.
- Drafting diagrams and report outlines.

However, automated outputs **are not raw evidence**. Analysts must trace back to data, verify fields/units, catch hallucinations/mis-correlations, and preserve traceability. Never send raw security logs/PCAPs containing sensitive data to unapproved external services.

## 18. Information Security, Identity Protection, and Common Reporting Errors

### 18.1. Data Classification and Verifiable Redaction

Forensic evidence may contain:

- Internal IPs, topology, DNS queries, and tunnel destinations.
- Client IDs, user/session identifiers, process command lines.
- HTTP paths, cookies, tokens, API keys, certificate metadata.
- Email/PII contents if PCAPs carry plaintext or authorized decryption occurred.
- Security policy rules, firewall logs, credential incident details.

In reports:

1. Keep originals in a restricted evidence vault.
2. Create **hash-verified working copies**.
3. Distribute redacted editions strictly on a need-to-know basis.
4. Maintain an internal mapping between pseudonyms and real identifiers if needed.
5. Document redaction level and how it affects verification.
6. Never upload evidence/PCAPs to public analysis sites.

### 18.2. Chain of Custody Does Not Replace Retention Policy

A file with flawless hashes and custody still violates policy if kept too long or outside permitted regions. Conversely, deleting evidence under legal hold can derail an investigation.

Define:

- Data retention purpose/duration.
- View permissions for raw vs. derived data.
- Encryption at rest/in transit.
- Access/export/transfer auditing.
- Legal hold/e-discovery procedures where applicable.
- Deletion, archival, and verification processes upon expiry.

### 18.3. Table of Misconceptions Causing Faulty Reports

| Misconception | Fact to Document |
|---|---|
| "Having SHA-256 proves evidence is truthful." | Hashes verify integrity since hashing, not completeness or source provenance. |
| "One screenshot is sufficient evidence." | Raw source/query/time/sensor metadata are required. |
| "NetFlow bytes mean exfiltration happened." | Payload, authorization, and receiver processing remain unknown. |
| "SYN means a successful connection." | SYN shows only a handshake attempt at the capture point. |
| "Firewall ACCEPT means HTTP 200." | L3/L4 policy decision differs from application success. |
| "Source IP is a human being." | NAT/VPN/Pod/cloud churn complicate attribution. |
| "Same timestamp means two events are linked." | Clock skew, coarse precision, and ingestion delays occur. |
| "Unseen event = did not occur." | Blind spots, sampling, retention, and filter gaps exist. |
| "Counting flow records equals TCP session count." | Export timeouts, duplicates, direction, and multi-sensor views differ. |
| "Summing bytes across sensors gives unique total." | Double-counts the same connection across hops. |
| "Bad packet checksum means wire error." | Host NIC checksum offloading creates artifacts. |
| "SPAN never drops packets." | Mirror ports can drop, duplicate, or reorder. |
| "One PCAP shows the entire network path." | Capture points limit visibility. |
| "Current observed IP belonged to the same Pod during incident." | Pod IPs/leases change; event-time history is needed. |
| "IP reputation hit equals attacker attribution." | Shared infrastructure and stale feeds exist. |
| "TLS/QUIC PCAP always reveals HTTP URLs." | Payloads and much metadata are encrypted. |
| "Filtering IPv4/TCP covers all traffic." | IPv6, UDP/QUIC, VPN, and proxies take other paths. |
| "Three dashboards are three independent sources." | They may query the same underlying exporter/index. |
| "UI timestamp is event time." | May be ingestion time or local-time display conversion. |
| "High confidence means every detail is certain." | Confidence applies strictly to the defined claim. |
| "Better charts make stronger analysis." | Missing units, denominators, and gaps still mislead. |
| "Longer reports are better reports." | Traceability, accuracy, uncertainty, and actionable findings matter. |
| "Inconclusive means failure." | Accurately stating missing proof prevents wrong decisions. |
| "Peer review is checking layout." | Reviewers must re-run key findings and challenge assumptions. |
| "Redacted files replace originals." | Keep originals and derived lineage under proper permissions. |
| "AI summary is forensic evidence." | Claims must be verified against raw data, never cited from AI output. |

### 18.4. Boundary Between Technical Reports and Legal Conclusions

Network forensic analysts can typically:

- Document addresses, sessions, packets, policies, and timestamps.
- Compute flows/bytes and analyze protocols.
- Identify how data paths may relate to an event.
- Recommend containment, telemetry, and identity reviews.

Determining **intent**, **legal liability**, **an individual's guilt**, or **regulatory classification of data** typically requires non-network evidence and Legal/HR/IR authority. Never assert such conclusions solely from source IPs and usernames.

### 18.5. Report Release Gate

Before releasing a final report:

```text
[ ] Sources and evidence integrity verified
[ ] Critical calculations/queries independently checked
[ ] Timezones and clock uncertainty documented
[ ] Attribution scope and limitations stated
[ ] Alternative hypotheses considered
[ ] Contradictory/missing evidence disclosed
[ ] Confidential fields redacted appropriately
[ ] Recommendations distinguish facts from judgment
[ ] Reviewer signs off or unresolved objections noted
[ ] Report revision and distribution list recorded
```

**Releasing a tentative conclusion with accurate uncertainty labels** can be appropriate during urgent incidents; never let uncertainty turn into "certainty" during communication.

## 19. Review Questions and Model Answers

### Question 1. What must a verifiable findings report demonstrate?

**Guidance:** Evidence provenance, methods and transformations, observed results, inference boundaries, confidence levels, and conditions enabling others to verify each finding independently.

### Question 2. How does repeatability differ from independent corroboration?

**Guidance:** Repeatability is running the same method on the same data; corroboration is another source or independent measurement supporting the same claim within bounds.

### Question 3. Why is a SIEM screenshot insufficient as standalone evidence?

**Guidance:** It lacks raw event IDs, exact queries/filters, time ranges/timezones, data sources, parsing rules, transformations, and repeatable outputs.

### Question 4. How do observations differ from inferences?

**Guidance:** An observation is what a sensor directly recorded; an inference is an interpretation built from observations and assumptions. Present them separately.

### Question 5. Does seeing a TCP SYN prove a connection succeeded?

**Guidance:** No. It shows only a SYN at the capture point; handshake responses, endpoint/app logs, and connection state are required for further assessment.

### Question 6. What does a PCAP's SHA-256 prove?

**Guidance:** File integrity since the time of hashing; it does not guarantee complete packet capture, proper sensor placement, or authentic content.

### Question 7. Why keep originals immutable during analysis?

**Guidance:** To allow verification against the source and detect impacts of filtering, merging, redaction, or format conversions; derivatives must retain lineage.

### Question 8. What are the minimum fields in an evidence register?

**Guidance:** Evidence ID, source/collection point, collector, acquisition time, clock info, capture settings, hash, storage, custody, limitations, and retention.

### Question 9. Does chain of custody guarantee a forensic claim is true?

**Guidance:** No. It manages provenance/access/integrity, whereas claims still require sound methodology and corroboration.

### Question 10. Why distinguish event time from ingestion time?

**Guidance:** Exports/collectors can lag; confusing them reverses before/after relationships relative to policy changes or other events.

### Question 11. What can skewed clocks cause when computing one-way delay?

**Guidance:** Even "negative latency"; time sync and uncertainty bounds are required rather than treating raw timestamp differences as ground truth.

### Question 12. Why does an empty PCAP not prove zero network traffic?

**Guidance:** Wrong interface, overly narrow filter, packet drops, mirror failure, alternate routing/IPv6/tunneling, capture gaps, or offline sensors.

### Question 13. What artifact can cause "checksum incorrect" in a host PCAP?

**Guidance:** Checksum offloading generating pre-NIC placeholder values; inspect capture point/offload state and wire counters.

### Question 14. Why are flow bytes insufficient to prove data exfiltration?

**Guidance:** Bytes can reflect overhead/retries, bidirectional/sampled/double-counted traffic, or benign activity; payload content, authorization, and receiver processing remain unknown.

### Question 15. Why not sum bytes from two flow exporters on the same path?

**Guidance:** It can double-count the same flow; select one reference point or apply justified reconciliation/deduplication.

### Question 16. Does `ACCEPT` in cloud flow logs equal HTTP status 200?

**Guidance:** No. A network policy verdict at one hook differs from application-layer response/authorization.

### Question 17. How do you attribute a Pod IP to a workload in a past event?

**Guidance:** Use historical IP/Pod UID/namespace/node allocations at event time while accounting for clock skew—never current snapshots.

### Question 18. Does a NAT source IP identify the user who acted?

**Guidance:** No; you need NAT session mappings, identity logs, process/app audits, and separation of account/session from human individual.

### Question 19. When is `X-Forwarded-For` trustworthy?

**Guidance:** When a verified trusted proxy chain strips/normalizes untrusted client headers and logs correlate request/session identities.

### Question 20. When must IPv6 and QUIC be checked separately?

**Guidance:** Whenever environments support dual-stack or applications can use UDP/443/HTTP3; IPv4/TCP-only reports miss these paths.

### Question 21. Why do TLS 1.3 PCAPs usually hide API methods/paths?

**Guidance:** Application content is encrypted; methods/paths require authorized endpoint/proxy/app audits.

### Question 22. What must be documented for someone to re-run a TShark query?

**Guidance:** Input hash, tool/version/OS, capture point/filters, verbatim display filter, fields, timezone, DLT, and output hash.

### Question 23. Does `COUNT(*)` in flow logs always equal connection count?

**Guidance:** No. One session can emit multiple records; check record semantics, flow timeouts, dedup, and sampling.

### Question 24. What should you do when two log sources contradict each other?

**Guidance:** Document the contradiction, check clocks/identity/NAT, data sources, field mappings, and alternative hypotheses; mark `INCONCLUSIVE` if unresolved.

### Question 25. Why might three dashboards not be three independent sources?

**Guidance:** They may pull from the same exporter/collector/index and share failure modes; evaluate failure domains.

### Question 26. How do confidence and severity differ?

**Guidance:** Confidence measures evidentiary support for a claim; severity/impact/urgency measures risk and action need. High-risk events can still have moderate confidence.

### Question 27. Should you write "95% certain" without a calibrated statistical model?

**Guidance:** No. Use clear high/moderate/low tiers backed by rationale and limitations rather than fabricated precision.

### Question 28. How many main sections must a report have?

**Guidance:** No fixed count; it must cover scope, evidence, methods, timeline, findings, uncertainty, actions, review, and appendices proportional to criticality.

### Question 29. Why separate the executive summary from technical appendices?

**Guidance:** Decision-makers need clear impact/actions; analysts need queries/raw evidence/assumptions for verification. Link both via finding IDs.

### Question 30. How should a finding lacking sufficient evidence be labeled?

**Guidance:** `INCONCLUSIVE`, `NOT ESTABLISHED`, or equivalent, stating which additional data is needed—never invent answers.

### Question 31. What must peer reviewers do beyond checking formatting?

**Guidance:** Verify evidence integrity, re-run critical calculations, challenge assumptions, and verify limitations/alternatives.

### Question 32. What risks arise when using AI to summarize logs?

**Guidance:** Hallucinations, confused sources/units, false links, and data exposure if raw security evidence leaves approved boundaries; always verify against raw data.

### Question 33. Why can privacy redaction hinder verification?

**Guidance:** It may strip join keys/identifiers/fields. Keep controlled originals and mapping lineage accessible to authorized reviewers.

### Question 34. Should old report revisions be preserved when findings change?

**Guidance:** Yes. Earlier IR actions may have relied on prior revisions; addenda/revision history support auditing shifts driven by new evidence.

### Question 35. When is a lab result marked INCONCLUSIVE?

**Guidance:** Missing files/fields, mismatched hashes, unreliable clocks, ambiguous NAT mappings, capture sensor drops, or non-repeatable queries.

### Question 36. What is the ultimate criterion for a verifiable report?

**Guidance:** Reviewers can fetch the exact data, repeat key measurements, see clearly what is proven vs. unproven, and understand decision bases alongside residual uncertainty.

## 20. Checklist for Publishing a Verifiable Network Forensics Report

### 20.1. Scope and Objectives

- [ ] Case/incident ID, owner, and collection authority documented.
- [ ] Questions framed as testable propositions, not merely "check if attacked".
- [ ] In-scope assets, networks, sources, protocols, and UTC windows documented.
- [ ] Explicit out-of-scope items and technical boundaries/assumptions listed.
- [ ] Business impact, security hypotheses, and facts separated.
- [ ] No attribution to an individual solely from IP/session.

### 20.2. Evidence Inventory and Integrity

- [ ] Every evidence item has an ID, type, source, and acquisition point.
- [ ] Hashes computed from real files where raw files are used; no fabricated hashes.
- [ ] Custody/acquisition/transfer logs include actors and UTC timestamps.
- [ ] Original evidence preserved; derivatives built on working copies.
- [ ] Metadata covers tool versions, OS, capture backends, and query methods.
- [ ] Snaplen/BPF/sampling and sensor/mirror drop counters recorded or marked unknown.
- [ ] Retention, access controls, encryption, and storage protections documented.
- [ ] Source data and exhibits include lineage, IDs, and output hashes.

### 20.3. Timing and Correlation

- [ ] Event timestamps separated from collector/ingestion timestamps.
- [ ] Timestamps formatted with explicit timezones, preferring UTC.
- [ ] Clock status/precision/uncertainty documented; no unsupported one-way latency claims.
- [ ] NAT/session/DHCP/VPN/proxy/Pod mappings joined at event time.
- [ ] Pod/VM IP reuse and source identity ambiguity addressed.
- [ ] Join logic, keys, time windows, and tie-breaking rules documented.
- [ ] Data-path diagram includes firewalls/NAT/proxies/overlays/VPN/IPv4/IPv6.
- [ ] Sources evaluated for compatible synchronization and coverage before comparison.

### 20.4. Analytical Methodology

- [ ] Verbatim queries/filters, tool versions, and input hashes preserved.
- [ ] Capture filters distinguished from display filters.
- [ ] Units, denominators, directions, and field semantics defined.
- [ ] Packets, sessions, flows, records, bytes, and requests distinguished.
- [ ] Duplicates, sampling, aggregation/timeouts, and record gaps checked.
- [ ] Bytes from multiple observation points not summed without deduplication.
- [ ] SYN/transport establishment distinguished from application success.
- [ ] HTTP paths/JWTs not guessed from TLS/QUIC ciphertext without L7 evidence.
- [ ] At least the decisive analytical steps are repeatable.

### 20.5. Findings and Confidence

- [ ] Every finding has an ID and a claim bounded by scope/time/source.
- [ ] Every key claim cites supporting observation/event/frame IDs.
- [ ] Direct observations separated from inferences, hypotheses, and response decisions.
- [ ] Confidence assessed **per claim** with declared assumptions.
- [ ] Alternative hypotheses and falsifying data examined.
- [ ] Missing/contradictory evidence disclosed rather than hidden.
- [ ] "No activity" never claimed when sensors/collectors lacked coverage.
- [ ] IP reputation or flow byte counts never used alone to assert attacker/exfil.
- [ ] Verified impact separated from potential impact.

### 20.6. Presentation and Release

- [ ] Executive summary is clear: knowns, unknowns, risks, next actions.
- [ ] Technical appendix includes queries, sources, timing, data quality, and exhibits.
- [ ] Tables/figures include IDs, units, time ranges, sources, and notes.
- [ ] Data gaps displayed explicitly without zero-filling or silent interpolation.
- [ ] Report classification, audience, distribution list, and version stated.
- [ ] Raw sensitive evidence restricted to authorized roles; redacted copies made as needed.
- [ ] Passwords, bearer tokens, private keys, and unnecessary PII excluded from reports.
- [ ] Legal/HR attribution beyond technical proof routed through proper authority.

### 20.7. Review and Response Decisions

- [ ] Reviewer verified key calculations/queries on matching data.
- [ ] Disagreements record review IDs, rationales, and dispositions.
- [ ] `INCONCLUSIVE` findings list specific follow-up evidence/actions.
- [ ] Recommendations have owners, urgency, closure criteria, and residual risks.
- [ ] Policy/containment actions link to incident IDs and approvals, not confused with proof of compromise.
- [ ] Report includes revision history and addenda when new evidence appears.
- [ ] Post-remediation positive/negative verification tests recorded.
- [ ] Marked `FINAL` only after passing release gates, never equating formatting with QA.

### 20.8. Quick Verification Guide by Finding Type

| To Report That... | Minimum Valid Evidence Required | Insufficient Alone |
|---|---|---|
| Source attempted TCP connection | Packet/SYN or socket event with exact source/time | DNS query |
| TCP session established | Handshake or matching endpoint/session logs | Single SYN |
| Firewall blocked flow | Policy verdict matching tuple/zone/time + path evidence | Empty destination capture |
| DNS policy blocked query | Resolver response + policy ID/rule hit | NXDOMAIN on nonexistent name |
| Proxy blocked URL | Proxy L7 visibility, policy decision, request context | CONNECT host if path sits inside TLS |
| Workload originated traffic | NAT/Pod/VM mapping at event time | Public NAT IP alone |
| User/session involved | Authenticated session + identity binding | Untrusted HTTP header |
| Data transfer volume | Verified exporter semantics, direction, dedup, time | Sum across all collectors |
| Sensitive data exfiltrated | App/DB/endpoint/receiver evidence of content & unauthorized action | Bytes over TLS |
| No activity occurred during T | Verified sensor coverage/health/filters in scope + independent source | Zero alerts |
| Policy change caused outage | Effective change time + path/test evidence + alternatives | Two nearby events |
| Incident remediated | Evidence of remediation + outcome/negative tests | Updated IOC blocklist |

**Remember:** A network forensics report derives its value not from bold assertions, but because **every finding traces back to specific sources, methods, and evidence, and every inference declares its assumptions and confidence**. PCAP, DNS, flow logs, NAT, firewalls, proxies, and endpoint audits answer different questions—no single source proves the whole story. Preserving raw data, recording filters/versions, synchronizing timelines, evaluating visibility, corroborating independently, and leaving unknowns open enables **accountable, verifiable response decisions** rather than fragile narratives.
