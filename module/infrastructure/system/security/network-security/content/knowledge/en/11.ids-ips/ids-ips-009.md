# Blocked Traffic and Evidence in IDS/IPS

In the **IDS and IPS** chapter of the **SECURITY_NETWORK_SECURITY** module, the topic **Blocked Traffic and Evidence** centers on two practical questions: **what traffic was actually blocked**, and **what evidence is needed to confirm, explain, and investigate that action?** This is an essential skill for traffic analysis, intrusion monitoring, connectivity troubleshooting, and assessing defense effectiveness across enterprise networks, wireless networks, VPNs, and cloud infrastructure.

A "blocked" message in a dashboard is usually just **one device's claim at one point in time**. Confirming the end-to-end outcome requires examining device placement, IDS/IPS mode, matched rules, associated packets or sessions, bidirectional paths, destination-side traces, and other components like firewalls, NAT, TLS, load balancers, or the application itself.

After this lesson, you will be able to:

- Distinguish an **IDS alert**, an **IPS prevention action**, **dropped/rejected/reset traffic**, and actual connection outcomes.
- Read and link fields across alerts, flow logs, session logs, and packet captures to reconstruct an event.
- Identify evidence strong enough to conclude **a packet was dropped**, **a flow was blocked**, or **an attack behavior was neutralized**.
- Design workflows to collect, preserve, verify, and share evidence safely.
- Classify true positives/false positives, handle mistakenly blocked business flows, and track IPS effectiveness.

## 1. Understanding "Blocked Traffic" Properly

### 1.1. IDS and IPS Play Different Roles

| Concept | Role | Valid Conclusion from an Event |
| --- | --- | --- |
| **IDS (Intrusion Detection System)** | Analyzes signals to **detect** suspicious activity; typically watches traffic via TAP/SPAN or host sensors | "A detection condition matched"; a passive IDS by itself normally **does not block** packets |
| **IPS (Intrusion Prevention System)** | Inspects and can **intervene** in traffic along the processing path, usually inline or at an integrated enforcement point | "The IPS issued a prevention decision" if policy and operating mode genuinely allow blocking |
| **Firewall** | Enforces policy on source/destination, port, protocol, state, and sometimes identity/application | "Flow allowed or denied by access policy," not necessarily due to attack detection |
| **WAF** | Controls web/HTTP app traffic; can block, challenge, or rate-limit | "An HTTP request was handled by an app rule"; distinguish from L3/L4 packet drops |

Products often bundle multiple roles onto a single appliance or cloud service. When reading logs, **never infer actions solely from product names**: inspect deployment mode, action, rule, policy, and runtime enforcement state at event time.

An **IDS alert** may be accurate yet fail to stop traffic. Conversely, an **IPS drop** may discard packets per rule even for misclassified legitimate traffic. Seeing a "blocked" event **neither proves an attack succeeded nor guarantees the asset is completely protected**.

### 1.2. Common Action Types

| Action / Status | Common Interpretation | Points to Verify |
| --- | --- | --- |
| **Alert / detect / monitor** | Detects and logs event | Was a block instruction actually sent to an enforcement point? |
| **Drop / block** | Discards packet or denies traffic per policy | Dropped in dataplane or merely requested? Scope one packet or full session? |
| **Reject** | Denies and may send an error reply | Which device sent the reply—via TCP RST or ICMP? |
| **Reset / terminate session** | Attempts to end an active connection | Did RST/close reach both sides? Did other packets keep flowing? |
| **Quarantine / isolate** | Isolates host, endpoint, or network segment | Was isolation pushed down to switch, NAC, EDR, or firewall? |
| **Rate limit / throttle** | Slows rate or request count | How much was throttled? Do some requests still pass? |
| **Pass / bypass / exception** | Permits or skips specific inspection or rules | Skipped only one signature or bypassed the entire policy? |

**Action names and evaluation order vary by product.** For example, an event showing action "blocked" might reflect the signature's configured action, whereas actual enforcement needs confirmation via policy/runtime logs or dataplane traces.

### 1.3. Three Distinct Levels of Conclusion

1. **Detection:** the sensor observed data/metadata matching a condition. Example: rule ID 4102 matched a defined traffic pattern.
2. **Enforcement:** the IPS or linked system executed an action. Example: the packet was marked drop and dataplane drop counters incremented.
3. **End-to-end outcome:** did the blocked behavior actually fail to reach its target? Example: the request never hit the app, login failed, or data transfer ceased at the defined boundary.

Concluding "the IPS dropped a packet" **differs** from concluding "the entire attack was stopped." An adversary may open parallel flows, try alternate paths, or finish part of an action prior to detection.

## 2. Sensor Placement and Path Determine Evidence Meaning

~~~mermaid
flowchart LR
    I["Internet / VPN / partner"] --> F["Firewall + NAT"]
    F --> P["Inline IPS"]
    P --> L["Load balancer / Reverse proxy"]
    L --> A["Application"]
    A --> D[("Database")]
    P -. "Events + counters" .-> S["SIEM / SOC"]
    L -. "Access logs" .-> S
    A -. "Application logs" .-> S
    F -. "Flow / NAT logs" .-> S
    T["TAP / SPAN"] -. "Packet copies" .-> N["Passive IDS"]
    N -. "Alerts" .-> S
~~~

This is an illustrative diagram, not a mandatory device order. In production, an IPS may sit pre-NAT, post-NAT, embedded in a firewall, between internal zones (*east–west*), or protecting cloud workloads. A **SPAN/TAP** sensor receives packet copies; it can fire alerts while live traffic continues uninterrupted.

| Deployment Model | Observation/Control | Typical Limitations |
| --- | --- | --- |
| **IDS via SPAN/mirror** | Sees copies of traffic passing the mirror point | Cannot block by default; mirrors drop packets under overload or misconfig |
| **IDS via network TAP** | Observes link-copied traffic | Depends on TAP placement, direction, capture config; lacks enforcement by default |
| **Inline IPS** | Sits in-path and can drop/reset traffic | Impacts latency/availability; consider hardware faults, bypass, HA, fail-open/fail-closed |
| **Host IDS/IPS / EDR** | Sees host connections and processes; can act locally | Scoped to host; depends on agent, privileges, endpoint health |
| **Cloud-native threat detection / firewall service** | Emits findings and/or enforces per enabled service | Findings and block actions may live in separate systems; reconcile IDs and audit trails |

**A packet capture at one point proves only what passed that point.** Seeing a request before the IPS does not prove it reached the application. Not seeing it behind the IPS has multiple causes: IPS drop, alternate route, capture drop, wrong filter, or misplaced probe.

### When Flows Traverse Multiple Layers

Example HTTPS flow from Internet to API:

~~~text
Client -> ISP -> DDoS edge -> Firewall -> IPS -> CDN/proxy -> API
          (1)       (2)        (3)      (4)          (5)
~~~

If the IPS at (4) reports a block, the SOC should correlate events at (4) with packets/flows at (3), proxy logs at (5), and API logs. With an external CDN, real paths differ; confirm TLS termination points and traffic routing before attributing responsibility.

In a VPN, the source IP seen by the IPS may be a **tunnel-assigned IP** rather than the user's Internet IP. In the cloud, flow logs record interface/flow metadata and often omit per-packet or per-IPS-drop granularity.

## 3. From Alert to Block Decision: The Processing Chain

Conceptual pipeline:

~~~mermaid
flowchart TD
    A["Packet / stream enters observation zone"] --> B["Parse, normalize, identify session"]
    B --> C["Apply policy & checks: signature, anomaly, reputation..."]
    C --> D{"Notable match?"}
    D -- "No" --> E["Process under normal policy"]
    D -- "Yes" --> F["Log alert: rule ID, severity, confidence, context"]
    F --> G{"Mode + policy enforce block?"}
    G -- "Detect-only" --> H["Record; traffic continues"]
    G -- "Prevent" --> I["Drop / reset / quarantine / other action"]
    I --> J["Counters + dataplane/session logs"]
    J --> K["Check response, downstream logs, business outcome"]
    H --> K
~~~

This pipeline highlights analytical decision points. Real engines use **reassembly, stream state, flowbits, protocol decoders, thresholds/suppressions, policy groups, and exceptions**. Some rules trigger on reassembled packet sequences and do not map 1:1 to a single network frame.

### 3.1. A Rule Match Does Not Mean "Confirmed Malicious"

IDS/IPS can detect:

- **Signatures:** byte sequences, protocol fields, or behavior chains matching defined conditions.
- **Protocol anomalies:** violations of expected protocol structure or state.
- **Behavioral / statistical anomalies:** sharp deviations from baseline, such as connection rate bursts.
- **Reputation / threat intelligence:** addresses or attributes matching risk feeds.
- **Policy violations:** traffic entering restricted zones/ports or using forbidden protocols.

Each signal type has distinct accuracy and blind spots. **Severity** usually reflects the danger assigned by rule/vendor to that condition, not the exact probability of an attack. Interpret **confidence** according to product semantics, update age, and feed provenance.

### 3.2. Drop, Reset, and Client-Side Effects

For TCP, an IPS can:

- **Drop packet:** client may retransmit or time out awaiting missing replies.
- **Drop session:** discard subsequent packets in a session per policy and state.
- **Inject TCP RST / reset:** attempt to tear down the session; success depends on placement, sequence numbers, and device handling.

For UDP, there is no TCP handshake or equivalent RST; senders may receive silence or ICMP errors in some setups. **Absence of UDP replies** alone does not prove an IPS dropped the packets.

With HTTPS/QUIC, application-layer failures can occur **after** transport setup. If an IPS blocks a request behind TLS termination, the TCP handshake completes normally while the app never receives that specific request.

## 4. Structuring Investigation-Ready Evidence Records

A useful event helps answer: **when, where, who connected where, which rule, why it matched, what action occurred, and what corroborating systems saw.**

| Field Group | Examples | Investigative Value |
| --- | --- | --- |
| **Time** | ISO 8601 timestamp with timezone, offset/NTP status | Align logs across distinct systems |
| **Sensor and placement** | Device ID, interface/zone, deployment mode, policy ID | Clarify vantage point and enforcement authority |
| **Flow identity** | Protocol, source/destination IP + port, flow/session ID | Link packets, sessions, and logs |
| **NAT / tunnel mapping** | Original/translated src-dst, VPN user/session ID | Avoid misattributing source or destination |
| **Detection** | Signature/rule ID, revision, category, message, severity | Reveal exact trigger condition |
| **Action and outcome** | Alert, drop, reject, reset, enforcement verdict, drop counter | Separate block intent from applied proof |
| **Evidence pointers** | PCAP ID, packet ID, log event ID, SIEM link, hash | Allow re-verification without relying on summaries |
| **Scope/context** | Asset, criticality, service owner, change window | Gauge business impact and priority |

### 4.1. Normalized Event Example

Suppose a perimeter IPS observes client traffic to an HTTPS VIP. Below is **illustrative normalized data**, not an official vendor schema:

~~~json
{
  "timestamp": "2026-11-28T04:20:11.350Z",
  "sensor_id": "IPS-EDGE-01",
  "deployment_mode": "inline-prevention",
  "policy_id": "EDGE-PROTECT",
  "event_id": "evt-000184",
  "session_id": "sess-4b29",
  "transport": "tcp",
  "src_ip": "198.51.100.35",
  "src_port": 53120,
  "dst_ip_original": "203.0.113.20",
  "dst_ip_translated": "10.20.10.10",
  "dst_port": 443,
  "inspection_stage": "documented-by-device",
  "rule_id": "SIG-4102",
  "rule_revision": 7,
  "detection_label": "Policy match requiring investigation",
  "configured_action": "drop",
  "observed_enforcement": "drop_counter_incremented",
  "packet_evidence_id": "pcap-case-184",
  "analyst_disposition": "pending"
}
~~~

Ranges **198.51.100.0/24** and **203.0.113.0/24** are documentation prefixes; private IPs are also illustrative. The "observed_enforcement" field represents device-reported telemetry; proving the request never reached origin requires **corroborating** packet traces and destination logs.

An `"action=drop"` field **cannot confirm all packets in a session were blocked**. Depending on vendor semantics, it may refer to a single packet, one HTTP request, one signature hit, or session state.

### 4.2. Evidence Equals Raw Data Plus Context

For auditable conclusions, retain simultaneously:

1. **Raw events** from devices or SIEM—avoid relying solely on summarized tables that strip fields.
2. **Policy/rule revisions** active at event time; current rules may have changed since.
3. **Network/tunnel/NAT maps** needed to explain addresses, interfaces, and sensor positions.
4. **Targeted packet/flow captures** or telemetry pointers with appropriate granularity.
5. **Downstream/upstream logs** (reverse proxy, application, firewall, endpoint, DNS) matching the investigative questions.
6. **Analytical notes** clearly separating verified facts, hypotheses, and uncollected gaps.

## 5. Evidence Ladder: What Proves What?

To prevent overclaiming, apply an **evidence ladder**:

| Level | Evidence | Supported Conclusion | What Is Still Missing |
| --- | --- | --- | --- |
| **E1 – Alert** | Signature/heuristic match on IDS/IPS | A detection condition fired | Unknown whether traffic was blocked or genuinely malicious |
| **E2 – Enforcement log** | Drop/reset action, rule/session ID; device in prevention mode | Device reports issuing a preventive action | Needs dataplane confirmation and action scope |
| **E3 – Counter / trace** | Drop counter rose, policy trace, packet verdict | Strengthens proof that packet/flow was handled at checkpoint | Full destination-side outcome unconfirmed |
| **E4 – Multi-point comparison** | Pre/post-checkpoint captures of same flow; firewall/NAT + app logs | Strongly locates where packet vanished or flow stopped | Capture/filter/asymmetric routing gaps possible |
| **E5 – Outcome + scope** | App lacks request, account/data unchanged, service logs + related flows audited | Grounds to conclude target attempt failed **within inspected scope** | Does not prove attacker lacked alternate paths |

Not every investigation needs full PCAP. For example, proving a rule blocks guest DNS queries may require only active policy, reliable counters, a controlled test, and resolver logs. Conversely, severe incidents touching customer data require multi-source corroboration.

### 5.1. "No Log Found" Is Weak Evidence Without Coverage Proof

An application missing a request **might** result from an IPS drop—or from:

- Client never sent the request, or DNS/routing went elsewhere.
- Capture dropped packets, SPAN saturated, or filters watched the wrong interface.
- NAT, proxy, or load balancer routed the request to a different backend.
- App logging sampled, disabled, buffered, or clock-skewed.
- Request denied upstream at WAF/API gateway, never reaching the app.

To use **absence** as evidence, prove the observation point covered the path reliably during that window.

## 6. Linking Alerts, Sessions, and Packets in Practice

### 6.1. Normalizing Flow Keys and Timestamps

A 5-tuple consists of:

~~~text
(source IP, source port, destination IP, destination port, protocol)

(198.51.100.35, 53120, 203.0.113.20, 443, TCP)
~~~

Store **pre-NAT/post-NAT** fields, direction, and session IDs whenever possible. Stateful firewalls invert IP/port on return traffic; use session tables to tie both directions together.

In IPv6, track full addresses and scope/interface IDs accurately. In QUIC/HTTP/3 over UDP, streams use **connection IDs** and may migrate across 5-tuples; do not rely solely on IP/port.

Standardize timestamps to **UTC or explicit offsets**, enforce NTP sync, and note known skew. Logs generated seconds after packets due to buffering/pipelines do not imply later occurrence. Query with **appropriate time tolerance windows**, not exact timestamp equality.

### 6.2. Two-Sided Packet Capture

For network incidents, capturing **before** and **after** an enforcement point (where authorized and feasible) isolates drops:

~~~text
Client  --->  [CAPTURE A] ---> [IPS inline] ---> [CAPTURE B] ---> Server
               packet X                         packet X ?
~~~

If Capture A shows packet X, IPS logs/counters show a matching drop, Capture B lacks X, and captures are verified lossless, the hypothesis "IPS blocked X" is strongly backed. Still verify:

- Do Capture A/B observe the **same path** and aligned timeframe?
- How did NAT/encapsulation **transform** packet X's headers between A and B?
- Which identifiers link packets across header rewrites (timestamps, TCP seq, lengths, session IDs)?
- Was X lost in capture/mirroring or dropped by another firewall/device?
- Could asymmetric routing, ECMP, failover, tunnels, or proxies carry packets elsewhere?

### 6.3. Illustrative Observation Commands on Linux

Run only on authorized hosts/interfaces with a capture data-handling plan:

~~~bash
# Observe up to 30 packets involving a service IP and TCP/443.
sudo tcpdump -ni any -c 30 'host 10.20.10.10 and tcp port 443'

# Write only 100 packets for offline analysis at an authorized capture point.
sudo tcpdump -ni eth0 -c 100 -w ips-evidence.pcap 'host 10.20.10.10 and tcp port 443'

# Check file size, timestamp, and cryptographic hash of evidence file on Linux.
ls -l -- ips-evidence.pcap
sha256sum ips-evidence.pcap
~~~

These filters select IP/port traffic only; they **do not guarantee** capturing IPS-dropped packets. Captures can contain sensitive info—restrict access, cap duration, and keep only needed data. Never upload raw PCAPs to public tools without authorization.

In Wireshark, display filters isolate sessions or transport events:

~~~text
ip.addr == 10.20.10.10 && tcp.port == 443
tcp.stream == 4
tcp.flags.reset == 1
tcp.analysis.retransmission
udp.port == 443
~~~

These filters are illustrative; Wireshark's stream index is local to that capture, not a **global session ID**. TCP retransmissions/RSTs reveal transport disruption but **do not prove IPS caused them**.

### 6.4. Encrypted Data and Packet Evidence Limits

- Sensors seeing **un-decrypted TLS/HTTPS** capture headers, exposed handshakes/metadata, and behavioral patterns; encrypted application payloads remain hidden.
- If a reverse proxy **terminates TLS** and sends plaintext HTTP to a backend inside a trusted zone, a sensor there sees app payloads; protect that internal link if the threat model demands it.
- With **QUIC/HTTP/3**, never assume IPS reads content like plaintext HTTP; inspection/decryption depends on termination and product capability.
- Verify any signature claiming an "HTTP attack" actually **saw HTTP content** at the stated stage rather than guessing from metadata.

"Bad" checksums in host-based captures often reflect NIC **checksum offload**; do not claim wire corruption before checking capture point.

## 7. Evidence Must Be Preserved Under Control

The goal is not merely "keeping logs," but **allowing another analyst to re-verify facts** after rules, devices, or staff change.

### 7.1. Minimum Necessary Collection

| Artifact | Required Contents | Safeguards |
| --- | --- | --- |
| IDS/IPS raw event | Event ID, signature/rule ID + revision, action, policy, packet/flow info | Export from trusted source, read-only permissions where feasible |
| Session/firewall/NAT logs | Flow ID, pre-/post-NAT, zone, interface, verdict | Synced timestamps, access control |
| PCAP or packet metadata | Relevant packets plus capture location/time | Narrow scope, encrypted storage, restricted sharing |
| Policy snapshot | Rules, mode, exceptions, deployment version at event time | Change control, link to change ticket |
| Endpoint/application logs | Request/session/correlation ID and target outcome | Mask tokens, cookies, sensitive identifiers |
| Analyst notes | Hypotheses, evidence sources, correlation method, certainty, verification steps | Separate proven facts from interpretations |

### 7.2. Evidence Custody Workflow

A practical workflow records:

1. **Case ID and objective:** which event, timeframe, assets, and investigative questions.
2. **Collection source:** sensor ID, host, interface, timezone, export method, collector operator.
3. **Integrity protection:** compute hashes such as SHA-256 on originals upon collection; lock down originals and analyze copies when possible.
4. **Transfer history:** who accessed/copied/moved evidence, when, why, and storage location.
5. **Sensitive data:** classify, encrypt, mask/redact shared copies; retain originals per policy.
6. **Retention and disposal:** follow organizational, legal, or contractual mandates; avoid indefinite hoarding by habit.

Hashing detects **byte modifications after hashing**; a hash alone cannot prove the original capture was complete, the device was uncompromised, or the collector acted honestly. Legal investigations require formal forensic chain-of-custody procedures.

### 7.3. What Should Not Go Straight into Reports?

Alerts, payloads, and logs may contain **credentials, access tokens, cookies, emails, personal IPs, query strings, and business content**. Technical reports should favor metadata, hashes, justified excerpts, and evidence IDs. If payload samples are required, enforce access controls and data minimization rather than broadcasting raw secrets to every report recipient.

## 8. Triage Workflow for a Blocked-Traffic Event

### Step 1 — Clarify the Question to Answer

Distinguish operational needs from security investigations:

- **Service outage:** Are valid users mis-blocked? How many are impacted? How urgent is recovery?
- **Security event:** Was activity malicious? How effectively was it stopped? Did alternate paths succeed?
- **Control audit:** Is the rule properly deployed and blocking its target threat?

One event can serve all three, yet required evidence and decisions differ.

### Step 2 — Verify Event and Enforcement

Record timestamp, rule ID/revision, action, policy, sensor mode, and counters. Check recent changes near event time: signature updates, switches from detect-only to prevent, priority edits, TLS config edits, or routing shifts.

### Step 3 — Reconstruct Flow and Correlate Layers

Determine 5-tuple, zone, NAT, VPN/session, and vantage point. Combine:

~~~text
IPS alert / drop event
        +
Firewall / NAT / flow logs
        +
PCAP at appropriate points (if available)
        +
Proxy / API gateway / application / endpoint logs
        +
Change records and service health
        =
Verifiable timeline and impact scope
~~~

### Step 4 — Evaluate Detection Accuracy

Never treat a **rule label** as final proof. Check:

- Did the signature match on **payload**, protocol anomaly, or threat intelligence?
- Do source and destination belong to an approved business flow?
- Was the pattern triggered by valid jobs like backups, QA tests, app syncs, or authorized scans?
- Do server/endpoint logs show exploitation attempts, unauthorized access, or real impact?
- Does the rule have a history of FPs or recent revision edits?

If evidence is insufficient, classify as **inconclusive / needs investigation** rather than forcing benign or malicious.

### Step 5 — Decide Risk-Based Action

| Assessment Outcome | Appropriate Action |
| --- | --- |
| **True positive, effective prevention** | Maintain policy; investigate wider scope, related sources, and confirm no bypass |
| **True positive, incomplete prevention** | Isolate assets, patch vulnerabilities, tighten policy, add controls along attack path |
| **False positive impacting business** | Narrow rule/flow, run controlled tests; craft scoped exception/tuning with monitoring and rollback |
| **Technically accurate alert, low risk** | Adjust severity, context, suppression, or review schedule to cut noise without blinding monitoring |
| **Undetermined** | Gather more evidence; maintain proportional protection; alter policy only through risk/ops workflows |

### Step 6 — Conclude and Update Controls

The final report must cover:

1. **What happened:** event, timeline, source/destination, rule/action.
2. **What was proved:** which evidence IDs support each claim.
3. **What remains uncertain:** missing captures/logs and unverified impacts.
4. **Business impact:** affected users/services, latency, error rates, or data exposure.
5. **Actions and follow-up:** owner, ticket, rule edits, tests, monitoring, and review date.

## 9. Separating True Positives, False Positives, and Prevention Outcomes

Evaluate **"was detection accurate?"** separately from **"was prevention effective?"**:

| Detection | Enforcement | Example | Conclusion |
| --- | --- | --- | --- |
| Accurate (true positive) | Effective block | Valid signature, IPS drops, evidence confirms packet missed server | Prevention succeeded **on the inspected flow** |
| Accurate | No block | Passive IDS alerts while traffic reaches server | Detected; verify response actions and impact |
| Accurate | Incomplete block | IPS drops one request while attacker uses an alternate flow | Control covered only part of the attack path |
| Wrong (false positive) | Block | Valid API traffic matches signature and gets rejected | Detection/policy quality fault causing business impact |
| Wrong | Alert only | IDS flags valid backup job | Analytical noise; needs tuning without direct traffic drops |
| Unknown | Unknown | Only a "blocked" dashboard screenshot without rule/action/flow | Cannot claim prevention succeeded |

**False negative** occurs when harmful activity goes undetected by expected rules/controls; zero alerts on a sensor never guarantees safety.

### Tuning False Positives Without Losing Coverage

Instead of disabling entire signature packs or whitelisting whole networks:

- Pinpoint **signature ID + revision** and the exact false-trigger condition.
- Constrain exceptions by **source, destination, service, protocol, direction, path, or identity** where supported.
- Allow exceptions only for verified flows with an **owner, expiration, and rationale**.
- Verify valid flows work and representative malicious flows still trigger/block in authorized testing.
- Monitor hits, anomalies, and post-change impact; keep rollback ready.

An overly broad exception disables real protection at critical boundaries. If an emergency forces temporarily reverting a rule to detect-only, document residual risk and schedule re-enabling prevention.

## 10. Case Study: Valid API Calls Blocked by IPS After Signature Update

### 10.1. Hypothetical Context

An internal service terminates TLS at a reverse proxy and forwards HTTP to an API across a controlled segment. An inline IPS between proxy and API inspects requests **within traffic decrypted by the proxy**. After a signature update, users report order-creation failures while other endpoints work fine.

~~~text
Users -> HTTPS -> Reverse proxy -> Controlled internal HTTP -> IPS -> API
                                    (CAPTURE A)              (CAPTURE B)
~~~

In production, proxy–API links should be protected (e.g., TLS/mTLS if the threat model requires); internal plaintext HTTP here merely illustrates where the IPS observes content and does not advocate dropping encryption.

### 10.2. Illustrative Trace

| Time (UTC) | Source | Observation |
| --- | --- | --- |
| 04:00 | Config management | IPS signature set updated from revision 6 to 7 |
| 04:20:11 | Reverse proxy | Request ID req-184 initiated to order-creation endpoint |
| 04:20:11 | IPS | Rule SIG-4102 rev.7 matched, inline-prevention policy, action drop |
| 04:20:11 | IPS dataplane | Rule drop counter incremented accordingly |
| 04:20:11 | Capture A/B | A contains matching packets; B lacks matching packets in verified capture |
| 04:20:12 | API | No request ID req-184 in access logs; other requests logged normally |

**Preliminary finding:** strong evidence shows the IPS stopped the request from reaching the API at the monitored boundary. **We cannot yet conclude the signature is a false positive** solely from user error reports; inspect protocol content, match conditions, and authorized business semantics first.

### 10.3. Analysis and Resolution

1. **Confirm target:** match request ID, flow/session ID, exact IPS node, and rule revision 7.
2. **Inspect change:** check if the signature diff overlaps valid request patterns; save before/after configs and timestamps.
3. **Verify payload:** with proper authorization, inspect a sanitized sample request in staging and confirm reproducibility.
4. **Separate two tests:** valid requests must succeed, while threat patterns covered by SIG-4102 must remain handled per policy.
5. **Narrow tuning:** if confirmed false block, refine the signature or add a tight flow exception—never disable all HTTP inspection.
6. **Controlled rollout:** log change ticket, owner, rollback, then monitor alert/drop rates and order success rates.
7. **Close case:** record evidence IDs, FP/TP verdict, impact, and review date.

### 10.4. Sample Case Report Template

~~~yaml
case_id: INC-IDS-009
title: "Valid requests dropped by IPS after rule update"
scope:
  service: "Orders API"
  trust_boundary: "Reverse proxy -> API"
  observed_window_utc: "2026-11-28T04:00:00Z/2026-11-28T04:35:00Z"
detection:
  sensor: "IPS-APP-01"
  rule_id: "SIG-4102"
  rule_revision: 7
  configured_action: "drop"
evidence:
  - id: "E-01"
    type: "Raw IPS event and drop counter"
  - id: "E-02"
    type: "Controlled pre/post-IPS packet capture"
  - id: "E-03"
    type: "Proxy and API request correlation"
finding: "Request path interrupted at IPS; detection classification pending sample verification"
business_impact: "An order creation operation failed"
open_questions:
  - "Is the signature-matched input legitimate behavior?"
  - "Are similar requests or alternate paths affected?"
next_steps:
  - "Reproduce under control and review signature"
  - "Decide tuning/exception once evidence is gathered"
owner: "Security Operations / API Platform"
~~~

This is synthetic learning data, not live evidence or an active incident finding.

## 11. Blocked-Traffic Evidence in Special Environments

### 11.1. VPN and Remote Access

A VPN client can simultaneously hold a public Internet IP, an inner tunnel IP, and a post-NAT address. When an IPS logs a blocked tunnel IP, attribution requires linking **VPN session ID, authenticated user, timestamp, and IP mapping**. Address pools recycle once sessions close; never infer identity from an IP at a different time.

### 11.2. Cloud and Microsegmentation

In the cloud, a detector finding may only indicate **risk**; isolation via security groups, firewalls, workload policies, or automation must be verified in **control-plane logs** and actual network results. Flow logs can aggregate over time windows, sample flows, or omit packet-level IPS verdicts.

East–west workload rules often bind to tags, namespaces, service identities, or dynamic selectors. When traffic stops after a deployment, examine **policy revision, label/identity snapshots, workload addresses, and routing paths**, not just target IPs.

### 11.3. DNS and Wireless Networks

For DNS, UDP/53, TCP/53, DoT, and DoH take different paths and permit different inspection depths. Anomalous DNS alerts often require correlating resolver logs, egress policies, and endpoint activity to pinpoint where queries were blocked.

In Wi-Fi, client failure to reach the network can originate at **802.1X/RADIUS, WLAN policy, NAC, segmentation**, or downstream IPS. Never blame every "connection blocked" on the IPS; map evidence to the exact layer and trust boundary.

### 11.4. TLS, CDN, and Proxies

If a WAF/CDN handles HTTP ahead of the IPS, clients can get HTTP 403/429 from the WAF while the IPS never sees the request. Conversely, an IPS behind TLS termination can match content signatures even though clients connect over HTTPS. Evidence records must state **where TLS terminates**, where payloads are visible, and where only metadata exists.

## 12. Metrics for Prevention Effectiveness and Evidence Quality

Do not measure IPS performance merely by **alert counts** or **blocked packet counts**. Measure protection efficacy, business impact, and observation reliability together:

| Group | Suggested Metric | Interpretation |
| --- | --- | --- |
| **Detection coverage** | Threat scenarios with fitting rules & telemetry / total scoped threat scenarios | Coverage relative to threat model, not raw signature count |
| **Prevention outcome** | Cases with verified enforcement and destination outcome | Reflects confidence in block claims |
| **False positives** | False alerts or valid requests blocked in investigated set | State denominator, sampling method, and scope |
| **Response time** | Elapsed time from event to triage, containment, and recovery | Evaluates SOC/IR capability rather than hardware specs alone |
| **Business impact** | API errors, dropped sessions, P95/P99 latency, impacted users | Surfaces unintended prevention side effects |
| **Sensor health** | Sensor packet drops, mirror loss, resource saturation, failover/bypass events | Reveals degrading coverage |
| **Evidence quality** | Share of cases with event ID, rule revision, synced time, flow ID, corroboration | Improves verifiability and auditability |
| **Policy drift** | Added/modified rules, expired exceptions, detect vs. prevent mismatches | Tracks drift between intent and active config |

A simple screening formula over a **fully classified** case set:

~~~text
Precision (within evaluated set)
  = confirmed true-positive alerts
    / (true positives + false positives)
~~~

If only high-severity alerts are investigated while the rest are ignored, measured precision **does not reliably represent** the whole system. Moreover, detection precision and "effective block rate" are **two distinct metrics**. System-wide metrics require explicit definitions for duplicate events, multi-sensor hits, alert thresholds, and verification standards.

## 13. SOC Operations and Reporting Checklist

| Question | Required Evidence or Action |
| --- | --- |
| Which device and mode produced the event? | Sensor ID, deployment topology, detect/prevent mode at that time |
| Which rule matched and what action ran? | Rule ID/revision, policy ID, raw event, counters/traces |
| What were the real source/destination and flow? | 5-tuple, NAT, VPN ID, zone/interface, session ID |
| Where was the packet/session actually stopped? | Dataplane evidence, captures at matching points, routing info |
| Did the app/host see the request or impact? | Proxy/access logs, endpoint logs, backend state, user-facing errors |
| Is detection benign, malicious, or inconclusive? | Signal sources, business context, pattern analysis, confidence |
| Was there false-positive business impact? | Service owner, impacted requests/sessions, outage duration |
| Are there bypasses or alternate paths? | Firewall/IPS/WAF coverage, IPv4/IPv6, cloud/VPN, routes, other sensors |
| Is evidence reproducible? | Raw records, hashes, timestamps, sources, access controls, chain of custody |
| What control or playbook updates are needed? | Ticket/owner, scope, risk verdict, positive/negative tests, rollback |

### Concise, Evidence-Bounded Statement Example

> During the inspected window, inline IPS **IPS-APP-01** logged rule **SIG-4102 rev.7** matching an application flow and reported action **drop**. The corresponding counter incremented; pre-IPS capture showed the packet while post-IPS capture lacked it within the verified scope. Application logs show no record of the request ID. **Conclusion:** evidence supports that the IPS stopped this request at the inspected boundary. **Undetermined:** whether the request itself was malicious or benign until safe pattern and payload verification completes.

This phrasing separates **observed facts**, **conditional conclusions**, and **open verification items**, preventing overclaiming from a single alert.

## 14. Applied Exercises

### Exercise 1 — IDS Alerts While Connection Succeeds

A SPAN-fed IDS fires a "suspicious TCP traffic" alert toward a server, yet the app processes the request and returns HTTP 200. Can you conclude the IPS blocked the request?

*Hint:* no. A SPAN sensor provides **detection evidence** only; check if any enforcement point exists. HTTP 200 from the app for that exact request confirms traffic arrived; reconcile request IDs/timestamps to ensure you aren't mixing separate requests.

### Exercise 2 — IPS Reports Drop, Client Times Out

An inline IPS logs action drop and increments its drop counter. The client observes a timeout, with no server PCAP or logs available. What is a sound conclusion?

*Hint:* evidence confirms the IPS reported executing a drop and client symptoms match blocking. We cannot definitively prove zero packets/sessions reached the server or that no bypass exists; check routing and target logs if impact is critical.

### Exercise 3 — Two Logs Show Different IPs

The firewall sees client **198.51.100.35**, while an IPS behind DNAT sees destination **10.20.10.10** instead of VIP **203.0.113.20**. Are the two events definitely unrelated?

*Hint:* cannot rule out correlation. Check NAT translations, timestamps, source/destination ports, protocols, interfaces, and session IDs; reconcile pre/post-NAT addresses along the pipeline.

### Exercise 4 — Signature Update Breaks Business Operations

After a rule update, API errors spike alongside drop events. Ops asks to whitelist the entire application subnet. How do you restore service while managing risk?

*Hint:* pinpoint the exact offending rule and failing flow, gauge impact; for urgent relief, apply the narrowest supervised change with owner and rollback. Reproduce safely in staging, testing both valid flows and representative threat patterns before finalizing tuning.

### Exercise 5 — Designing an Evidence Package

For an IPS protecting a cloud database, draft a **case record** covering: sensor/mode, UTC timestamp, flow ID, pre-/post-NAT, signature ID/revision, action and counters, packet/flow evidence source, DB logs, accountable owner, and inference limits. Explain why **absence of DB logs** alone does not prove the IPS dropped the packet.

## 15. Takeaways

**Blocked traffic and evidence** go far beyond reading the word "block" on a dashboard. In IDS/IPS operations, strictly separate **detection**, **preventive action**, and **observed outcome**; then join flows, timing, policy state, NAT, network paths, and multi-layer telemetry to draw defensible conclusions.

A secure network combines **IPS/IDS**, firewalls, segmentation, connection authentication, VPNs, DNS/Wi-Fi protection, WAFs, and cloud controls to reduce risk across trust boundaries. Scoped, integrity-protected, owner-backed evidence lets the SOC respond swiftly, explain false positives, and continuously strengthen defense without unintentionally disrupting valid traffic.
