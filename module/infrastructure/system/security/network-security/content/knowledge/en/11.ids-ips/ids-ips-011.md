# Encrypted Traffic Visibility: What Do IDS/IPS See When Traffic Is Encrypted?

When users browse a website over HTTPS, apps call APIs over mTLS, or branches connect over VPNs, data in transit is **encrypted**. Encryption protects confidentiality and integrity while reducing the ability of network-path **Intrusion Detection Systems (IDS)** and **Intrusion Prevention Systems (IPS)** to read packet payloads directly. The **encrypted traffic visibility** challenge is obtaining sufficient signals to detect, investigate, and stop threats **without undermining the protective purpose of encryption**.

In the **SECURITY_NETWORK_SECURITY** module, knowing IDS/IPS observation limits enables consistent design across firewalls, segmentation, VPNs, DNS protection, Wi-Fi, and cloud environments. A sound monitoring architecture knows **which protocol layer each sensor sees, at which vantage point, whether lawful decryption applies, and which supplementary telemetry fills gaps**.

> **Principle:** Never assume decrypting every connection is necessary or appropriate. Prioritize defining detection goals, minimal required data, access controls, endpoint or TLS-termination inspection options, and privacy protections. Perform testing or packet captures strictly on authorized infrastructure.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **network metadata**, **handshake info**, and **application payloads** in encrypted traffic.
2. Explain what sensors can and cannot observe across **TLS 1.2, TLS 1.3, HTTPS, QUIC/HTTP/3, ECH, DoH/DoT, SSH, and IPsec**.
3. Compare visibility from **network IDS/NDR, inline IPS, reverse proxy/WAF, endpoint EDR, DNS resolvers, and cloud telemetry**.
4. Design detection strategies spanning **non-decrypting monitoring**, **decryption at authorized termination points**, and **multi-source correlation**.
5. Identify risks of TLS inspection: privacy, certificate/key governance, app compatibility, performance, and false positives.
6. Build an evidence-backed test matrix measuring **coverage and blind spots** rather than assuming IDS/IPS sees all traffic.

## 2. What Visibility Is—and Is Not

**Visibility** is the ability to observe enough useful information to answer operational or security questions. Seeing a connection to an IP address is vastly different from knowing the HTTP request content, what action a user performed, or whether a payload carries an exploit.

Information divides into three layers:

| Information Layer | Examples | What It Helps Achieve |
|---|---|---|
| **Network/flow metadata** | Source/destination IP, ports, protocol, timestamps, byte/packet counts, direction, session duration | Detects path shifts, volume anomalies, network scans, unwanted egress |
| **Protocol/handshake metadata** | Selected ClientHello fields, protocol version, ALPN, visible SNI, QUIC traits | Classifies connection types, flags odd clients, audits policy shifts |
| **Application content** | URL paths, HTTP queries/bodies, business headers, API payloads, app commands | Checks app-layer signatures, inspects specific payloads, investigates business actions |

**No single sensor sees all three layers automatically.** Visibility depends on capture placement, encryption mechanics, protocols, TLS termination points, log permissions, proxy designs, and payload protections.

For example, a sensor between a laptop and an HTTPS server logs **10.10.10.25 → 10.20.20.10:443/TCP**, byte counts, and partial handshake fields. It **cannot automatically read** the path `/api/payments`, HTTP status codes, or transaction bodies. A reverse proxy terminating TLS server-side sees decrypted HTTP requests, yet does not inherently know every downstream database operation.

### Distinguishing IDS, IPS, and NDR in Encrypted Flows

- **Network IDS (NIDS):** typically receives traffic copies via SPAN/TAP or virtual sensors; analyzes and alerts. Monitoring feeds generally lack packet-blocking authority.
- **Network IPS (NIPS):** sits in-path or at an enforcement point, passing or blocking per product capability. Sitting inline **does not mean** it automatically reads TLS payloads.
- **Network Detection and Response (NDR):** commonly blends flows, metadata, behavioral analytics, and telemetry for network investigations; the term covers varied product architectures.
- **Host IDS/EDR and application monitoring:** observes at endpoints or processes, capturing pre-encryption or post-decryption behavior where configured and authorized.

Never use the label **"Deep Packet Inspection"** to imply an appliance decrypts connections; "deep inspection" remains limited to bytes actually observable.

## 3. Capture Placement Dictates What You See

Conceptual diagram:

~~~text
             Client / Endpoint
             ├── EDR, processes, DNS client
             └── Pre-encryption app data
                        |
                        | Encrypted TLS/QUIC/IPsec
                        v
                 [Switch / Router]
                        |
                  [NIDS / NDR TAP]
                  Metadata & handshakes
                        |
                   [Firewall / IPS]
                  L3/L4, flows, policy
                        |
               [Reverse Proxy / WAF]
                  TLS termination if present
                  HTTP & access logs
                        |
                   [Application]
                Tracing, authorization
                        |
                    [Database]
                   Audit / query logs
~~~

Each layer answers different questions:

| Collection Point | Typically Visible | Typically Hidden |
|---|---|---|
| TAP/SPAN between client and edge | IP/TCP/UDP headers, flows, partial TLS/QUIC handshakes, timing/sizes | TLS-protected URL paths or bodies; authenticated app identity |
| Network Firewall/IPS | Flows, session states, policy hits, pre/post-NAT IPs per config | HTTPS/IPsec payloads lacking valid decryption |
| TLS-terminating Reverse Proxy/CDN/WAF | HTTP method, path, status, headers, WAF hits, request IDs per logging | Contents of an independent downstream encrypted tunnel not terminated there |
| Endpoint/EDR | Processes, sockets, file actions, OS activity | Content from other devices; exact detail varies by OS/agent |
| Managed DNS resolver | Queried names via that resolver, answers, client/identity per config | Queries sent to other resolvers or encrypted channels bypassing it |
| Workload/service mesh | Service identity, mTLS policies, service-to-service links, traces | Full payloads of flows bypassing the sidecar/agent |
| Cloud flow logs | IPs, ports, directions, flow status, platform stats | App payloads, TLS bytes, or complete per-packet data |

An **Internet-edge NIDS** misses **east–west** traffic between hosts on one VLAN, pods in a cluster, or workloads on a virtual network. Conversely, an app-subnet sensor sees internal flows yet lacks original client IPs behind NAT/proxies. Model **actual paths**, not idealized diagrams.

## 4. TLS 1.2 and TLS 1.3: How Handshakes Affect Visibility

### 4.1. What Does TLS Protect?

**Transport Layer Security (TLS)** protects session application data using keys negotiated during the handshake. Standard TLS does not encrypt outer IP and TCP/UDP headers, which intermediaries need for routing.

Example HTTP/2 over TLS/TCP:

~~~text
Ethernet / IP / TCP
        |
        +-- Routing and transport fields
        |
        +-- TLS records
              |
              +-- Handshake: selected fields visible by version
              |
              +-- Application data: HTTP protected by TLS
~~~

Do not claim all TLS handshakes are completely transparent or completely opaque. **Version, connection type, ECH usage, and session resumption** govern which fields stay visible.

### 4.2. Comparing TLS 1.2 and TLS 1.3

| Component | Typical TLS 1.2 | Typical TLS 1.3 |
|---|---|---|
| Outer IP and TCP/UDP headers | Observable at capture point | Observable |
| Initial ClientHello | Usually readable unencrypted | Usually readable unencrypted, except ECH-protected fields |
| SNI in ClientHello | Usually visible if client sends plaintext SNI | Visible if plaintext SNI used; **ECH can hide true hostname** |
| Client ALPN | Visible in ClientHello if sent | Visible in outer ClientHello, though ECH may mask real value |
| Server certificate | Usually visible in full handshakes absent special extensions | **Encrypted** in handshake messages after ServerHello; passive sensors cannot read it |
| HTTP path/body and app data | Encrypted | Encrypted |
| Resumed session info | May differ from full handshake | Limits exposed metadata; check resumption/PSK handling |

**Key takeaway:** With **TLS 1.3**, having packet copies plus the server's certificate private key **is insufficient** to decrypt traffic using modern ephemeral key exchange. Reading payloads requires lawful access to session keys or decrypted streams at a controlled endpoint. Do not assume legacy passive TLS 1.2 decryption tricks still work broadly.

### 4.3. What Is SNI and Why Is It Not an Absolute Identifier?

**Server Name Indication (SNI)** is a TLS extension signaling the client's intended server hostname during setup. When sent in plaintext, NIDS can use SNI as a classification **signal**. However:

- Clients may omit SNI or configure alternative values.
- One IP can host many domains behind a CDN or reverse proxy.
- SNI is client-supplied, not independent cryptographic proof of the final destination.
- **Encrypted ClientHello (ECH)** conceals real server names and inner ClientHello fields; externally visible fields need not match the true target service.
- Handshake capture at sensors may be incomplete due to packet loss, resumption, or mid-session capture start.

Thus, **visible SNI does not expose HTTP content**, and missing SNI does not imply malicious intent.

## 5. How QUIC/HTTP/3 Changes Observable Data

**QUIC** runs over **UDP**, and **HTTP/3** replaces TCP with QUIC. QUIC builds cryptographic protection directly into transport using TLS 1.3 handshakes. Appliances monitoring only TCP/443 **miss or misread** HTTP/3 over UDP/443.

~~~text
HTTPS over TCP:
  IP -> TCP/443 -> TLS -> HTTP/1.1 or HTTP/2

HTTPS over QUIC:
  IP -> UDP/443 -> QUIC (TLS 1.3) -> HTTP/3
~~~

Key points:

1. IP/UDP headers and certain QUIC fields remain visible, though not all QUIC bytes parse identically across traffic.
2. QUIC **Initial packets** use fixed-derived obfuscation that capable analyzers can decode under specific conditions to inspect parts of ClientHello—this **does not mean** full QUIC app data can be decrypted.
3. Post-Initial traffic protects transport and application data with session keys; passive sensors cannot read HTTP/3 requests.
4. **Connection IDs, connection migration, NAT rebinding**, and UDP semantics make strict 5-tuple tracking brittle depending on implementation.
5. **ECH** and privacy extensions further restrict observable target-name metadata.

Never assume all UDP/443 traffic is QUIC or that blocking UDP/443 eliminates risk. Blocking QUIC to force TCP fallback can hurt performance/functionality and should not be a knee-jerk visibility hack. Base protocol policies on operational requirements and app compatibility.

## 6. Encrypted DNS: DoH, DoT, and Blind Spots

Traditional DNS over UDP/TCP 53 exposes queried names wherever packets are visible. **DNS over HTTPS (DoH)** and **DNS over TLS (DoT)** wrap queries in encrypted channels, hiding query names from on-path sensors.

| Mechanism | Typical Transport | Visibility from On-Path NIDS | Where to Gather Suitable Telemetry |
|---|---|---|---|
| Traditional DNS | UDP/TCP 53 | Sees queries/responses if unencrypted and traversing sensor | Resolver logs, network DNS analyzers |
| **DoT** | TLS over TCP 853 (typical) | Sees flow; cannot directly read DNS names | Organization-managed resolvers, endpoints, client configs |
| **DoH** | HTTPS, typically port 443 | Looks like normal HTTPS; cannot read DNS questions | Managed resolvers, client telemetry, browser/OS policies |
| Internal DNS inside VPN/IPsec | Travels inside protected tunnel | Sensors outside tunnel cannot read DNS payloads | Post-tunnel sensors, internal resolvers, app logs |

**Do not classify all HTTPS traffic to a well-known IP as DoH solely from port 443.** Shared CDNs/IPs host diverse services, and IP shifts skew port/IP guesses. Enforce authorized resolver policies, manage endpoints, log at resolvers, and restrict unauthorized egress properly.

DNS visibility is also never a complete ledger of all connections: apps can use literal IPs, DNS caches, prior results, or alternate resolvers. **DNS logs are corroborating evidence, not absolute proof of every hostname a client reached.**

## 7. SSH, VPN, IPsec, and Tunneled Traffic

When traffic rides inside an encrypted tunnel, visibility hinges on whether the sensor sits **outside** or **inside** tunnel termination.

### 7.1. IPsec and VPN

A sensor outside an IPsec ESP tunnel sees **outer IP headers**, tunnel metadata, and flow traits, but cannot read encrypted **inner packets**. With NAT traversal, ESP may wrap inside UDP/4500 per config. A sensor **behind VPN gateway decryption** can inspect inner IP packets if traffic routes past it.

~~~text
Branch A                        Internet                     Data center
 [Client]                                                       [App]
    |                                                            ^
 [VPN GW A] == Outer IP / IPsec ESP (encrypted) == [VPN GW B] ---|
                     |
               [Internet NIDS]
               Typically sees outer flow only

                                             [Internal NIDS]
                                             May see inner IP flows
                                             if path traverses sensor
~~~

**Decrypting IPsec still leaves inner payloads potentially encrypted with TLS/HTTPS.** Stripping one tunnel layer **does not** expose every app payload. Conversely, a branch sensor before IPsec encapsulation sees inner IP flows while remaining blind to inner TLS.

### 7.2. SSH and Other Encrypted Channels

SSH encrypts interactive/transfer sessions once key negotiation finishes; sensors see connection metadata and initial banner/version fields per configuration. Observing TCP/22 neither proves authorized admin activity nor guarantees benign inner commands. Rely additionally on:

- Identity and authorization on target hosts or jump/bastion gateways.
- Session logs, account audits, endpoint/EDR telemetry, and system change logs.
- Source access controls via firewalls/NAC/VPNs.
- Behavioral anomaly monitoring and rapid session revocation capabilities.

Never design detections expecting an on-wire NIDS to read SSH commands directly.

## 8. Non-Decrypting Detection: Metadata, Flows, and Behavior

**Non-decrypting visibility** leverages remaining observable signals to flag anomalies without reading inner TLS payloads. Signal groups:

| Group | Example Signals | Usage and Limitations |
|---|---|---|
| **Flow/NetFlow/IPFIX** | IPs, ports, timestamps, bytes/packets, duration, direction | Spots rare links, new egress, volume spikes; lacks app semantics |
| **TLS/QUIC handshake metadata** | Versions, cipher suites, extensions, available ALPN/SNI | Classifies clients and config shifts; ECH/QUIC mask/alter fields |
| **TLS client fingerprints** | Features like JA3/JA4 or tool-built fingerprints | Aids client grouping; **not a cryptographic ID**, collides and mutates |
| **Traffic patterns** | Connection periodicity, up/down byte ratios, bursts, rapid fan-out | Supports beaconing or exfiltration hypotheses; overlaps valid jobs |
| **Destination context** | ASN, IP category, asset inventory, fresh reputation feeds | Helps prioritize triage; CDN/shared IPs serve unrelated services |
| **Firewall/NAC/VPN logs** | Rule hits, actions, user/device mappings, sessions, zones | Confirms access policy state; does not verify payload safety |
| **EDR/endpoint telemetry** | Socket-creating process, parent process, file actions | Links network flows to host context; requires agent coverage/rights |
| **DNS/resolver logs** | Queried names, client identity, responses | Valuable when monitored resolvers are used; misses bypassed DNS |

### 8.1. Fingerprints Are Not Proof of Guilt

TLS fingerprints such as **JA3/JA4** derive from readable handshake fields. Different browsers, libraries, or valid apps can share identical fingerprints, and updates alter them. ECH and metadata-protection mechanisms further change inputs.

Consequently, **a fingerprint matching past malware traffic never proves a client is infected**. Corroborate with source process, asset role, odd destinations, and endpoint behavior.

### 8.2. Investigation Alert Example

An accounting workstation opens **frequent nightly TLS connections to the Internet** with high upload bytes to an unseen destination. Network sensors cannot read TLS payloads, yet analysts can:

1. Confirm baseline deviation against asset role and work schedules.
2. Check target IP, timestamps, routing, VPN/NAT, and firewall policies.
3. Inspect EDR for originating process, software signature, and task schedule.
4. Review DLP/proxy or app logs if authorized telemetry exists.
5. Distinguish valid backup/sync jobs from suspicious activity before acting.

**Never declare "data exfiltration" solely from upload byte counts.** Volume, timing, and IPs prioritize investigation; content or behavioral evidence is needed to confirm.

## 9. When Is Post-Decryption Observation Necessary?

Certain goals genuinely require **HTTP methods/paths, headers, API bodies, or app-level enforcement**. Collect these at **organization-controlled encryption termination points** or via structured application telemetry.

### 9.1. Inbound TLS Termination at Reverse Proxy/WAF

Suppose an enterprise publishes its site via a self-managed reverse proxy:

~~~text
Internet Client
      |
      | HTTPS (outer TLS)
      v
[Reverse Proxy / WAF]
      | Authorized TLS termination
      | Inspect HTTP requests, rules, access logs
      v
      | New HTTPS/mTLS to backend if configured
      v
 [Application Server]
      |
  App/trace/audit logs
~~~

The proxy inspects HTTP **after terminating its own TLS leg**. If upstream links use fresh TLS, proxy-to-backend traffic is re-encrypted on the wire. An IDS outside both endpoints sees only encrypted legs, whereas WAF/proxy and app logs yield rich signals.

**Required protections:** safeguard private keys/certs, enforce strong TLS versions/ciphers, verify upstream certs, redact sensitive log fields, lock down admin access, and ensure proxy HA.

### 9.2. Outbound TLS Inspection at an Authorized Proxy

Some enterprise networks allow a **forward proxy** to inspect managed-device HTTPS under disclosed, approved policy. Clients trust the proxy infrastructure's issuing CA, and the proxy initiates a separate TLS session to external destinations.

~~~text
Managed Client == TLS A ==> [Authorized TLS Inspection Proxy]
                                   |
                          Security inspection
                                   |
                                   +== TLS B ==> External Service
~~~

This creates **two distinct TLS sessions** with plaintext exposure in the middle. Carefully govern:

- **Legal, privacy, and transparency rules:** who gets inspected, what data, purpose, retention, and access rights.
- **Key/CA security:** proxy CA private keys are crown jewels—restrict privileges, store securely, rotate/revoke carefully.
- **True server cert validation:** proxy must validate upstream certificates rigorously so inspection never weakens server verification.
- **Certificate pinning/mTLS:** incompatible apps or end-to-end client-auth services should not break silently.
- **Performance and availability:** compute overhead, latency, session caps, centralized outage risk.
- **Exceptions:** sensitive categories or incompatible apps need controlled bypasses rather than weakening egress broadly.

**Never deploy covert TLS interception or inspect unauthorized devices/accounts.** Decryption brings visibility at the cost of much heavier key and data-protection responsibility.

### 9.3. Avoiding Decryption via Application-Layer Telemetry

An API can emit **route, HTTP status, request ID, user/service identity, policy verdict, error class, and latency** without logging raw bodies. This is far less invasive than full packet decryption when hunting account abuse, authorization bugs, or behavioral anomalies.

Similarly, service meshes supply **mTLS identities**, service-to-service stats, and sidecar proxy logs. Still distinguish metadata access from payload access; not all meshes export HTTP bodies, nor do they cover traffic skipping sidecars/gateways.

## 10. Limitations and Risks of Decryption-Based Inspection

| Risk | Why It Matters | Control |
|---|---|---|
| **Privacy data exposure** | Proxies/logs expose secrets previously shielded by TLS | Data minimization, redaction, RBAC, audits, retention limits |
| **Key/certificate compromise** | Compromised CA or TLS keys break trust broadly | PKI/secret management, least privilege, rotation/revocation, monitoring |
| **Application breakage** | Certificate pinning, mTLS, QUIC, or custom protocols fail | App inventory, testing, service-scoped exceptions, fallback plans |
| **Performance and latency** | Decrypting, scanning, and re-encrypting is CPU-heavy | Capacity sizing, tracking latency/throughput |
| **Weakened auth path integrity** | Proxy acts as intermediate TLS endpoint | Strict upstream validation, trusted proxy ops, auditing |
| **Remaining blind spots** | Bypassed traffic or inner app-layer encryption persists | Path inventory, egress enforcement, endpoint/app logs |
| **False positives/false blocks** | Content rules can drop legitimate business data | Scoped tuning, regression tests, rollback |
| **Availability risk** | Inspection proxy creates central dependency | HA, monitoring, fault runbooks, assessed fail-open/closed policy |

**TLS inspection cannot decrypt everything:** VPN tunnels inside TLS, end-to-end app encryption, or pinned/mTLS sessions often remain opaque. Verify real platform limits and privacy policies rather than claiming "100% HTTPS visibility."

## 11. Designing IDS/IPS Across Multi-Zone Networks

An enterprise network commonly separates:

- **Internet/DMZ:** public services terminating TLS at WAF/reverse proxy.
- **Employee/VPN:** endpoints running EDR, stateful firewalls, and user/device identities.
- **Application:** internal APIs and gateways emitting structured logs.
- **Database:** reachable solely by authorized workloads; local server audit logs.
- **Management:** jump hosts, NAC/VPN with strict identity controls.
- **Cloud/Kubernetes:** flow logs, security groups, CNI policies, workload identities, configured telemetry.

~~~text
                          Internet
                             |
                      [Edge FW / IPS]
                             |
                   [WAF / TLS termination]
                             |
                       [Application]
                        /         \
                 [Service A]     [Service B]
                    |                |
                [Database]      [Logging]

        [Employee] -- VPN -- [Internal FW] -- [App]
            |
          [EDR]

 Sensors:
   Edge:     flow + handshake metadata
   Proxy:    HTTP/response metadata, WAF decision
   Host:     process + session identity
   Internal: east-west flows where visible
   Cloud:    workload/flow logs per platform
~~~

### Sensor Placement Principles

1. **Map real flows:** Internet → DMZ, VPN → app, app → DB, pod ↔ pod, backup routes, and admin paths.
2. **Mark encryption/decryption boundaries:** TLS, mTLS, IPsec, QUIC, and where proxies terminate sessions.
3. **Define detection needs:** HTTP payloads, process behavior, DNS names, or flow anomalies?
4. **Pick collection points:** NIDS for packets, IPS for enforcement, app/EDR logs for decrypted context.
5. **Audit coverage:** identify paths skipping sensors, especially cloud and container east–west flows.
6. **Govern telemetry access:** keep investigative utility while excluding unnecessary secrets.
7. **Test with authorized flows:** confirm expected data arrives and alerts/actions fire accurately.

**Placing an IPS inline does not mean it sees every path.** If subnets route locally across L3 switches or service meshes bypassing the IPS, an Internet-edge appliance never sees those flows.

## 12. Detection Engineering Without Plaintext

Example goal: detect endpoints making unusual outbound TLS or QUIC connections. Combine multiple sources:

| Signal | Example Condition | Interpretation Caveat |
|---|---|---|
| Flow anomaly | Connections to many new targets during off-hours for that host | Backups, updates, CDNs, or app changes can be valid |
| Rising egress bytes | Outbound volume far above peer-role baseline | Does not prove exfiltration or what content left |
| DNS/resolver | Host resolves unseen domain right before outbound connection | DNS caching, DoH, or shared IPs weaken exact 1:1 matching |
| Endpoint process | Unapproved process initiates external socket | Legitimate updates alter binary names or behaviors |
| TLS/QUIC metadata | Shifted handshake traits, surging session counts, rare fingerprints | Fingerprints aren't identities; QUIC/ECH reduce detail |
| Firewall policy | Outbound connections violating access matrix | Separate misconfigurations, exceptions, and bypass paths |

Strong rules document **scope limits, baseline thresholds, data sources, triage steps, and FP tuning criteria**. Example:

~~~text
Detection hypothesis:
  Workstation in office group makes multiple sessions to new destinations
  + unusual upload byte surge
  + originating process not on managed allowlist.

Evidence:
  Flow log + endpoint event + policy decision + asset owner.

Output:
  Alert for investigation; DO NOT auto-conclude data exfiltration.

Response:
  Analyst verifies business purpose, software updates, app logs,
  then applies containment only with sufficient evidence.
~~~

**Anomaly detection never replaces investigation.** As protocols increasingly shield metadata, pure network fingerprinting grows weaker; prioritize tying telemetry to device, application, and owner identities.

## 13. Practical Exercise in an Authorized Lab

This lab highlights differences between **network-wire TLS packets** and **termination-point logs**, without decrypting anyone else's traffic.

### Step 1. Prepare

Use hosts and services **you own or have authorization to test**, supporting HTTPS or HTTP/3 if relevant. Know exact interfaces, timestamps, and PCAP storage/deletion procedures. Use synthetic test data lacking real tokens or sensitive payloads.

Run only authorized observation commands. Without packet-capture rights, use **authorized sample PCAPs provided by instructors** or compare connection and application logs.

### Step 2. Inspect Sockets and Routes on the Endpoint

**Linux:**

~~~bash
ip -br addr
ip route
ss -nt
~~~

**Windows:**

~~~text
ipconfig /all
route print
netstat -ano
~~~

These inspect local interfaces/sockets without exposing HTTPS payloads. Correlate results with process identities and system ownership.

### Step 3. Inspect PCAP Metadata in Wireshark

On an authorized PCAP, apply **display filters**:

~~~text
tcp.port == 443
udp.port == 443
tls
quic
tls.handshake.type == 1
dns
icmp || icmpv6
~~~

These filters **do not decrypt TLS**; results vary by Wireshark version, protocol dissectors, capture contents, and live protocols. UDP/443 packets are not guaranteed to be QUIC, and mid-session captures miss ClientHello.

Observe and record:

1. Source/destination IPs/ports, TCP vs. UDP, packet and byte counts.
2. Is ClientHello or equivalent handshake visible?
3. Are SNI/ALPN visible, or absent/hidden via protocol or ECH?
4. Are HTTP paths/bodies readable, and why or why not?
5. Do corresponding managed reverse-proxy or application logs exist?

### Step 4. Correlate with Application or Proxy Logs

~~~text
Traffic ID:          LAB-ENC-01
Source / destination:[authorized addresses and ports]
Sensor location:     [edge / inside VPN / proxy / endpoint]
Transport:           [TCP/TLS / UDP/QUIC / VPN tunnel]
Visible metadata:    [IP, port, time, bytes, handshake fields...]
Hidden data:         [HTTP path/body or inner tunnel if encrypted]
Proxy/app request ID:[if available]
App observation:     [HTTP route/status, verified business action]
Correlation:         [time, flow, request ID]
Conclusion:          [what was observed vs. what remains unconfirmed]
~~~

Completing this requires zero passwords, tokens, private keys, or sensitive plaintext. **Visibility exercises never encourage breaking encryption.**

### Step 5. Test Hypotheses

For instance, if PCAP shows **TCP/443 and TLS ClientHello** without an HTTP path while reverse proxy logs show **GET /health** in the same window:

- The wire sensor observed **a TLS session**, not the path inside encrypted bytes.
- The proxy terminated TLS and logged **GET /health** for that request.
- Linking the two records reliably requires **request IDs, flow/connection IDs, or exact correlation keys**—not just IP and approximate timing when concurrent sessions share hosts.

## 14. Case Study: Suspected Outbound Encrypted Connection from App Server

**Hypothetical scenario:** Data-center NDR flags an API server sending heavy TLS traffic to an IP absent from baseline. The firewall allows TCP/443 via a legacy exception. Network sensors cannot read payloads.

~~~text
Time window:      02:10 - 02:25 (lab timeline)
Source:           application-server-07
Destination:      external-service (owner unverified)
Transport:        TCP/443, TLS
Observation:      outbound bytes elevated, unseen baseline destination
NDR status:       ANOMALOUS, attack unconfirmed
Firewall action:  ALLOW
TLS payload:      Unreadable at existing sensor
~~~

### Hypotheses to Test

1. **Approved flow:** server running backups, log sync, or a new partner API job.
2. **Software change:** new release or library calling an endpoint missing from inventory.
3. **Overbroad egress policy:** TCP/443 rule permits traffic outside the access matrix.
4. **Compromised endpoint:** unauthorized process using HTTPS for C2 or data transfer.
5. **Vantage confusion:** NAT/proxy masks true source or destination.

### Safe Analysis Workflow

1. Check **asset owner, backup schedules, deployments, change tickets, and inventory**.
2. Inspect flow logs, firewall rules/zones, pre/post-NAT IPs, timing, and byte deltas.
3. Query EDR or host audits for **originating process, execution user, binary/signature, and cron/task schedules**.
4. Check resolver/DNS logs if authorized, without assuming missing DNS proves malice.
5. Review structured application/proxy logs if traffic traverses controlled points.
6. If sufficient risk evidence emerges, follow incident response: tighten egress permissions, preserve logs, inspect the endpoint, and apply rollback-ready policy changes.
7. Refine detections to catch similar patterns while reducing FPs on valid backup/sync jobs.

**Appropriate conclusion when holding only an NDR alert:** "Anomalous encrypted connection requiring investigation," never "confirmed exfiltration." Never claim knowledge of transferred contents when payloads are unreadable.

## 15. Coverage and Alert Quality Metrics

| Metric | Measurement | Pitfalls to Avoid |
|---|---|---|
| **Flow visibility coverage** | Target flows captured at expected points | Never confuse flow coverage with decrypted payload coverage |
| **TLS/QUIC classification coverage** | Flows with reliable protocol/handshake classification | Never assume all UDP/443 is QUIC |
| **Endpoint/asset correlation rate** | Network events cleanly joined to devices/workload owners | NAT, dynamic IPs, and autoscaling break static mapping |
| **Precision on labeled data** | TP / (TP + FP) | Auto-rule labels are not independent ground truth |
| **False positive rate on labeled data** | FP / (FP + TN) | Hard to know exact TN across all production |
| **Mean time to triage** | Alert to grounded verdict | Account for data gaps and team handoffs |
| **Inspection latency / error rate** | Proxy/IPS-induced delay and errors | High visibility that breaks apps is bad engineering |
| **Sensitive data collection** | Sensitive fields/log sources retained and TTLs | Collecting more does not equal safer |

Target coverage toward the **attack surface**: critical assets, high-risk flows, admin access, egress, and key east–west links. You do not need to store every PCAP or decrypt every request.

### Visibility Verification Matrix

| Flow | Sensor | Expected Observation | Verification Test |
|---|---|---|---|
| Laptop → HTTPS API | NIDS between client and edge | Flow/TLS metadata; no default body visibility | Compare PCAP against WAF logs |
| Internet → Web via reverse proxy | WAF/proxy | HTTP method/path/status when TLS terminates at proxy | Send test request with request ID |
| Branch → data center over IPsec | NIDS outside tunnel | Outer flow only; no inner IP payload | Compare with post-VPN sensor |
| Workload A → B via mTLS | East–west sensor | Flows/TLS; no default body reading | Compare with service mesh/app telemetry |
| Client → DNS via DoH | NIDS outside TLS | HTTPS flow; no direct DNS query text | Check managed resolver logs if present |
| HTTP/3 over QUIC | QUIC-capable sensor | UDP flow and conditional handshake fields | Inspect dissector and match access logs |

## 16. Common Misconceptions

| Misconception | Issue | Accurate View |
|---|---|---|
| "Inline IDS/IPS reads HTTPS." | Inline placement does not decrypt TLS | Requires authorized decryption point or app telemetry |
| "TLS 1.3 exposes full certificates in PCAP." | Server certs in TLS 1.3 handshakes are encrypted | Use other authorized logs; do not extrapolate from TLS 1.2 |
| "Having the cert private key decrypts TLS 1.3." | Fails under modern TLS 1.3 ephemeral key exchange | Never assume passive decryption works |
| "Missing SNI means malware." | ECH, client behavior, partial handshakes, or privacy configs hide SNI | Combine multiple contextual signals |
| "UDP/443 is always QUIC." | Other traffic uses UDP/443; parsers have limits | Confirm protocol/handshake traits where possible |
| "TLS fingerprint uniquely identifies apps." | Many clients collide; updates change fingerprints | Use strictly as a supporting signal |
| "Once VPN terminates, all payloads are readable." | Inner traffic often stays encrypted via TLS/mTLS | Track every encryption layer separately |
| "DoH makes all DNS completely invisible." | Managed resolvers still log handled queries | Use resolver/endpoint telemetry within policy |
| "Encryption means zero anomaly detection." | Flows, endpoints, and app logs remain valuable | Design contextual correlation |
| "Decrypting everything is safest." | Raises privacy/key/availability risk without full coverage | Favor targeted detection and data minimization |
| "Zero packets on NIDS means zero traffic." | Sensor may be off-path or dropping packets | Verify routing, TAP/SPAN, and drop counters |
| "Traffic spike alerts prove exfiltration." | Valid backups/syncs look similar | Investigate processes and business jobs |

## 17. Self-Check Questions

1. Which fields of a typical HTTPS/TLS 1.3 session can an Internet-path NIDS see? Which cannot be read directly?
2. Why aren't server certificates in TLS 1.3 visible like in many TLS 1.2 sessions?
3. How does **ECH** alter reliance on SNI for domain classification?
4. How does QUIC differ from TCP+TLS for carrying HTTP/3, and why is watching only TCP/443 incomplete?
5. What differs between what a sensor outside an IPsec tunnel sees vs. behind a VPN gateway?
6. Why doesn't seeing inner IP packets behind VPN termination guarantee reading HTTP bodies?
7. How can teams investigate DNS when clients use DoH against an organization-managed resolver?
8. Should a TLS fingerprint serve as sole evidence to isolate a host? Why or why not?
9. When are reverse proxy access logs more practical than attempting full PCAP decryption?
10. What privacy, certificate, and availability risks arise with forward-proxy TLS inspection?
11. What extra data distinguishes a valid backup from an intrusion behind a high outbound-bytes alert?
12. How do you prove a network IDS actually observes the east–west traffic security cares about?

## 18. Key Takeaways

**Encrypted traffic visibility** does not mean decrypting all traffic. When HTTPS/TLS, QUIC, mTLS, or VPNs shield payloads, **on-path IDS/IPS generally still see flows, network headers, and partial handshakes**, while lacking direct app-content visibility. **TLS 1.3, ECH, DoH/DoT, and QUIC** shift observable fields; determine visibility strictly by protocol version and sensor placement rather than guessing.

An effective defense architecture combines **flow/handshake metadata, firewall/NAC/VPN logs, DNS resolver telemetry, endpoint/EDR, WAF/reverse proxies, and application logs**. Collect decrypted plaintext only at **authorized termination points with clear objectives, key governance, data minimization, and privacy safeguards**. Verify detection quality using **coverage matrices, lab tests, correlation accuracy, false-positive metrics, and investigative evidence**—always separating **observed facts**, **hypotheses**, and **proven conclusions**.
