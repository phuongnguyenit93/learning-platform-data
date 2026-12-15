# Evidence Sources for Network Forensics

## 1. What Types of Evidence Does Network Forensics Require?

**Network forensics** is the process of collecting, preserving, analyzing, and correlating data about network communication activity to reconstruct events, determine the scope of impact, and validate hypotheses about security incidents or behaviors. In the **SECURITY_NETWORK_SECURITY** module, this activity applies knowledge of network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless traffic, and cloud infrastructure to explain **who communicated with whom, along which path, when, and what actually occurred at each observation point**.

For example, the system detects a workstation periodically connecting to an unfamiliar IP and transferring a large volume of data. Traffic data can help answer:

1. Which workstation or workload initiated the connection, and which user and network segment does it belong to?
2. Which domain names were resolved, and which IPs were in use at that time?
3. Did the connection traverse a firewall/VPN/proxy, and was it allowed or blocked?
4. How many connections, bytes, and packets were observed; which transfer direction predominated?
5. Are there signs of anomalous data transfer, or is this a legitimate update/dependency?
6. Is there evidence from endpoints and applications to identify the associated process, account, or action?

No single source can always answer all of these. **PCAP** can store packets at an observation point, **flow records** summarize connections, **firewall logs** describe policy decisions, **DNS logs** link domain names to queries, and **endpoint logs** tie connections to processes. Sound investigative conclusions come from **correlating multiple independent sources** over the same timeframe, along with their known limitations.

**Distinguish three concepts:**

- **Raw data:** packets, event records, configurations, or snapshots collected from an identified source.
- **Preserved artifact/copy:** a file or record set stored with its provenance, timestamp, collection method, hash, and access history.
- **Analytical conclusion:** an assessment drawn after examining the data; it may change when new evidence emerges.

An IDS alert, an IP record in SIEM, or a traffic spike graph is an **initial indicator**, not sufficient on its own to assert that a host has been compromised or data has been stolen.

## 2. Overview of Evidence Sources

Sources can be categorized by where they are generated and their level of detail:

| Source Group | Examples | Best Answers | Typical Limitations |
| --- | --- | --- | --- |
| **Packet-level** | PCAP/PCAPNG at TAP, SPAN, host, NDR | TCP flags, packet order, headers, and unencrypted content at capture point | Missing packets, encryption, large storage volume |
| **Flow-level** | NetFlow, IPFIX, sFlow, VPC flow logs | Endpoint pairs, protocol, volume, direction, and time intervals | Aggregation/sampling; usually no payload |
| **Control devices** | Firewall, router ACL, NAT, VPN, WAF | Allow/deny decisions, sessions, routes, tunnels, mappings | Describes only the device's scope and logging policy |
| **Security detection** | IDS/IPS, NDR, Zeek logs, SIEM | Events, protocol metadata, suspicious signatures/behaviors | Alerts may be false positives; sensors may miss one direction |
| **Name and network identity infrastructure** | DNS, DHCP, IPAM, RADIUS, 802.1X, NAC | Domain names, assigned IPs, MACs, accounts, and access ports | Mappings change over time; shared IP/NAT |
| **Application intermediaries** | Web proxy, CDN, reverse proxy, API gateway, load balancer | URL/route, request ID, upstream, HTTP status, latency | May obscure original client, modify requests, or omit payload |
| **Endpoint and service** | EDR, audit, web/app logs, process/socket telemetry | Process/account initiating connections, application behavior | Depends on configuration, permissions, and endpoint state |
| **Cloud/container** | Cloud flow/security logs, load balancer logs, Kubernetes/CNI | VPC/subnet/NIC, security policy, pod/service/namespace | Ephemeral assets, delayed/aggregated logs, multiple NAT/overlay layers |
| **Configuration state and changes** | Route/ARP/neighbor, firewall rules, config audit, IaC, change records | Intended path and what has changed | Current snapshot does not always reflect state at incident time |

A single source can belong to multiple groups. For example, Zeek analyzes packets to generate connection/protocol-level logs; Zeek output is not a full copy of raw packets. SIEM centralizes multiple sources, but **does not automatically turn aggregated records into higher-granularity evidence than the original source**.

### 2.1. Evidence Generation Points Diagram

~~~mermaid
flowchart LR
    C[Client / Endpoint] -->|DNS, TCP, UDP| F[Firewall / VPN / NAT]
    F --> P[CDN / WAF / Proxy / LB]
    P --> S[Server / Workload]
    C -.-> E[EDR, DHCP, DNS, NAC]
    F -.-> N[Firewall, Flow, VPN Logs]
    P -.-> L[Access, WAF, LB Logs]
    S -.-> A[Application, Host, Container Logs]
    F -.-> PC[PCAP / NDR Sensors]
    P -.-> PC
    E --> X[Evidence Repository]
    N --> X
    L --> X
    A --> X
    PC --> X
    X --> Y[Timeline, Analysis, Report]
~~~

This diagram is conceptual: a sensor only observes traffic on the specific configured interface/branch. A network with a CDN, split VPN, multiple routes, or a service mesh may have different paths for individual requests.

## 3. PCAP and Packet-Level Evidence

### 3.1. What Does PCAP Provide?

A **PCAP** or **PCAPNG** file stores packets observed by a sensor and typically includes timestamps and packet lengths; PCAPNG can additionally store interface details and collection metadata. This source is especially useful when verifying:

- TCP three-way handshake: SYN, SYN-ACK, ACK; connection teardown FIN/RST.
- Packet order, sequence/ACK numbers, retransmissions, receive window, and signs of packet loss.
- ICMP destination errors, Path MTU Discovery, fragmented packets, or unexpected responses.
- DNS, DHCP, ARP, and ICMPv6 Neighbor Discovery where visible and unencrypted.
- Visible TLS/QUIC handshake metadata, timing, and sizes of encrypted records.
- Plaintext protocols where payload collection is authorized.

A packet-level excerpt may read as:

~~~text
2026-11-28T03:12:10.001Z  10.10.4.22:50214 -> 10.20.8.10:443  TCP SYN
2026-11-28T03:12:10.012Z  10.20.8.10:443 -> 10.10.4.22:50214  TCP SYN,ACK
2026-11-28T03:12:10.013Z  10.10.4.22:50214 -> 10.20.8.10:443  TCP ACK
2026-11-28T03:12:10.042Z  Client -> Server                    TLS ClientHello
~~~

These lines are only an **illustrative sample** and do not show whether the TLS handshake completed or whether the application sent a successful request. Assessing the actual state requires bidirectional capture and inspection of subsequent packets.

### 3.2. Capture Location Determines What Is Visible

| Capture Point | Strengths | What to Check |
| --- | --- | --- |
| Client host | Packets sent/received by the host on the captured interface | Which resolver handled DNS, NIC offload, VPN client, local proxy |
| Server host | Whether packets reached the server and responses left it | Upstream reverse proxy, container namespace, host firewall |
| Both sides of firewall | Compare ingress/egress packets, NAT, ACLs | Correct port, direction, sampling, and clocks |
| TAP/SPAN | Passive observation on physical network segment | Mirror overload, missing direction, VLAN/interface config |
| Inside VPN | May see inner traffic after decryption | Position relative to tunnel, collection authorization |
| Outside VPN | Sees outer tunnel and metadata | Inner payload is usually encrypted |
| Cloud traffic mirror | Observes traffic of supported resources | Supported interface limits, encapsulation, cloud scope |
| Pod/node/service mesh | Separates workload, sidecar, and overlay traffic | Which interface/veth/namespace actually carries the flow |

**Not seeing a packet does not mean the packet never existed on the wire.** The wrong interface may have been chosen, the filter may have been too narrow, the packet may have taken another route, or the capture tool may have dropped it.

### 3.3. Limitations That Must Be Documented

- **Encryption:** TLS, SSH, IPsec, and QUIC conceal application content. A PCAP does not automatically decrypt HTTPS merely because the packet file exists. Portions of TLS metadata may also be obscured by ECH.
- **Snaplen:** Capturing only the first 96 or 160 bytes of each packet reduces storage but can truncate fields needed for analysis or encapsulated packets.
- **Offloading:** GRO/GSO/TSO/LRO and checksum offload can make packets in a host capture look different from packets on the wire; "bad checksum" warnings may be an observation artifact.
- **Sensor loss:** Capture throughput, disk I/O, SPAN oversubscription, or buffer exhaustion can cause missing packets.
- **Asymmetric routing:** A sensor may see only one direction; sequence/ACK data will be incomplete.
- **Time:** Timestamps and timestamp precision vary across sensors; clock synchronization must be verified.

When writing conclusions, distinguish **"no SYN-ACK was observed at the client within 10 seconds"** from **"the server did not send a SYN-ACK"**. The second statement requires additional evidence from the server side or intermediate points.

## 4. Flow Records: NetFlow, IPFIX, sFlow, and Cloud Flow Logs

A **flow** typically describes a communication stream using fields such as protocol, source/destination IP, ports, start/end time, packet/byte counts, interface, and extended attributes depending on the exporter. Flow records are suited for investigations spanning thousands of devices and longer timeframes than PCAP.

Conceptual record example:

~~~json
{
  "start_utc": "2026-11-28T03:10:00Z",
  "end_utc": "2026-11-28T03:11:00Z",
  "src_ip": "10.10.4.22",
  "src_port": 50214,
  "dst_ip": "10.20.8.10",
  "dst_port": 443,
  "protocol": 6,
  "packets": 140,
  "bytes": 124580,
  "exporter": "edge-router-01"
}
~~~

This is an **illustrative** record, not a universal standard schema for all NetFlow/IPFIX exporters.

### 4.1. When Is Flow Evidence Useful?

Flows help construct a **communication graph** to identify unfamiliar endpoints, connection frequency, volume trends, egress paths, the set of hosts contacting a destination, and connections before/after an alert. This data usually consumes far less storage than full PCAP.

| Technology | Key Characteristics to Remember |
| --- | --- |
| **NetFlow** | Versions and exporter configurations differ in fields, timeouts, and sampling |
| **IPFIX** | Extensible model via information elements/templates; inspect the actual exporter schema |
| **sFlow** | Typically uses packet/counter sampling; does not contain all flows by default |
| **Cloud flow logs** | Data provided by cloud services at resource scope; may be aggregated, delayed, or lack payload |

The **bytes** and **packets** fields may be raw recorded counts, sampled values, or normalized values depending on the exporter. Flow records can also be split into multiple entries due to **active timeout**, **inactive timeout**, rollover, or state changes. Before summing data in an investigation, understand how records are generated and prevent double-counting.

**An ACCEPT flow log** typically describes a decision or state at the provider's log collection point; it does not prove the request reached the application or that a response returned to the client. **Absence of a flow** likewise does not prove no connection occurred if logs are sampled, misconfigured with incomplete coverage, or delayed.

### 4.2. Distinguishing Traffic Volume from Content

If a flow log shows host A transferring 5 GB to IP B, you can record **the observed network data volume**. You cannot conclude that 5 GB of confidential documents were exposed, because flows do not describe exact payload content and may include legitimate data or retransmissions. To assess what data was accessed, additional evidence from proxy/app logs, DLP, endpoint file activity, or authorized business sources is required.

## 5. Firewall, ACL, NAT, VPN, and Network Device Logs

### 5.1. Firewall and ACLs

Firewall logs may include timestamp, allow/deny action, rule ID, source/destination zone, interface, original tuple, translated tuple, session duration, and byte counters. They answer **how the device applied policy to a flow**.

Example:

~~~text
time=2026-11-28T03:12:10Z
device=fw-seg-01 action=deny rule=R-214
src=10.10.4.22:50214 dst=10.20.8.10:443 proto=tcp
src_zone=USERS dst_zone=APP ingress=eth1
~~~

This is a simulated record. Verify whether logs are emitted at session creation, session teardown, or per-packet match; different products have different semantics.

An "allow" rule on firewall A does not prove that firewall B, a host firewall, or a Kubernetes network policy also allowed the traffic. A "deny" alert matching an address does not prove that specific packet was blocked if timestamps, NAT mappings, or retries have not been correlated.

### 5.2. NAT and Session/Connection Tracking

NAT causes the same flow to have different tuples on each side of the device:

~~~text
Before NAT:  10.10.4.22:50214 -> 203.0.113.10:443 TCP
After NAT:   198.51.100.7:62001 -> 203.0.113.10:443 TCP
~~~

To correlate activity to a specific asset, you need the **original tuple, translated tuple, start/end timestamps, protocol, and NAT device**. A single public IP may represent thousands of hosts, and ports can be reused. If the mapping has expired, reconstruction may only achieve low probability and its limitations must be explicitly stated.

### 5.3. VPN and Network Devices

**VPN logs** are useful for identifying peers, tunnel addresses, authenticated users or certificates, Security Association state, connections/rekeys, byte counters, negotiation errors, and pushed routes. With split-tunnel VPNs, part of the traffic may bypass the corporate gateway.

**Router/switch logs** and telemetry add details about route adjacencies, BGP/OSPF events, interface flaps, errors/drops, VLAN/VRF, MAC address tables, ARP/Neighbor Discovery, port counters, and configuration changes. A switch log confirming a MAC appeared on a port at a given time does not on its own identify who was operating that machine.

**Configuration audit / change records** serve a distinct role: explaining **when and by whom** a firewall policy, route, ACL, or VPN profile was changed. Current configuration snapshots must be accompanied by change history, because a route that exists today may not have existed at the time of the incident.

## 6. IDS/IPS, NDR, and Protocol Logs

**IDS** detects indicators based on packets, protocols, or behaviors seen by the sensor. **IPS** can both detect and enforce block/drop actions depending on configuration. **NDR** can combine packets, flows, and behavioral analysis to detect anomalous patterns.

Useful fields to preserve with alerts include:

- Rule/signature ID, rule name, and rule version.
- Timestamp, sensor ID, interface, direction, and network zone.
- Source/destination tuple and NAT-related state.
- Severity, confidence, and action: alert, drop, reject, or block.
- Packet reference, flow/session ID, raw event, and applied enrichments.

**Distinguish an "alert" from a "confirmed successful attack".** A port-scan alert may be a legitimate operational tool, an unusual TCP connection may result from client retries, and a signature match may be a false positive. Check packet/flow and endpoint context before escalating the conclusion.

### 6.1. Logs from Protocol Analyzers Like Zeek

Zeek can generate several log types, such as:

| Log / Data Group | Commonly Needed Information | Notes |
| --- | --- | --- |
| **conn** | Connection identifiers, timestamps, addresses/ports, bytes, state | State is inferred from traffic seen by the sensor; may miss one direction |
| **dns** | Query, type, answer, response code | Cannot see encrypted DNS content if sensor is outside decryption point |
| **http** | Host, URI, method, status when parseable | Only decodes plaintext HTTP or streams where appropriate inspection is available |
| **ssl/tls** | TLS sessions and partial handshake metadata | ECH and newer TLS versions may obscure information |
| **files** | Metadata about identified transferred objects | Not all data is extracted; requires retention policies |
| **notice** | Events flagged by the engine/rules | Notices are analytical leads, not conclusions |

Fields, filenames, and visibility depend on **version, analyzer configuration, and script packages**. Zeek data is derived from traffic received by the sensor and can lose context under capture loss or encrypted traffic.

## 7. DNS, DHCP, IPAM, and Asset Identity Mapping

An IP address rarely identifies a person, machine, and process reliably on its own. In digital forensics, **the ability to map the right asset at the right time** determines the value of large sets of flow records.

### 7.1. DNS: Which Domain Names the System Queried

DNS logs can reveal the client, resolver, **QNAME**, record type, response code, response IP, and timestamp. Questions to verify:

- Did the DNS query originate from the client or an intermediate resolver?
- Which A/AAAA/CNAME records were returned, and what was the TTL?
- Is split-horizon DNS, CDN, caching, or a DNS search suffix involved?
- Which IP did the host actually connect to after resolution?

**A DNS lookup does not prove an HTTP connection occurred**, and an HTTP connection does not necessarily require a new DNS query if the client already cached the answer. If DoH/DoT is used, passive network sensors outside the encrypted connection may not see the domain name; authorized resolver/endpoint logs are needed.

### 7.2. DHCP and IPAM: Which Machine Owned the IP?

DHCP lease records are useful for linking **IP ↔ MAC/client identifier ↔ lease timeframe**. Combining IPAM, inventory, and configuration events helps identify subnet, VLAN, and expected owner. Where NAT is present, session mappings are still required to trace back to the actual device.

**Do not use the current DHCP state to attribute an IP in last week's logs.** Leases may have expired, another device may have received the IP, or MAC addresses may have changed/been spoofed. Results should cite historical evidence and confidence levels.

### 7.3. NAC, RADIUS, and Wi-Fi Controllers

In enterprise wireless and access networks, sources such as **802.1X/RADIUS accounting**, controller/AP logs, and NAC logs can correlate username/device identity, session, SSID, VLAN, AP, switch port, roaming, and connection duration.

In particular:

- Roaming between APs causes a client to appear at multiple points within a short period.
- Device MAC randomization can make mappings less stable.
- Shared credentials or accounts issued to multiple devices are insufficient to identify an individual.
- Successful Wi-Fi association does not prove traffic reached the target application.

## 8. Web Proxy, CDN, WAF, Load Balancer, and Applications

### 8.1. HTTP Data and Request Identifiers

Proxy/access logs are often the best source for determining host, URL path or API route, method, status, upstream, request duration, TLS parameters, WAF action, and request/correlation ID **if configured to log them**. Example:

~~~json
{
  "timestamp": "2026-11-28T03:12:10Z",
  "request_id": "f8b6e770b4754c8795f5e59d34c1d462",
  "client_ip_observed": "198.51.100.7",
  "method": "POST",
  "route": "/orders",
  "status": 504,
  "upstream": "10.20.8.10:8443",
  "upstream_time_ms": 30000
}
~~~

A **504 at the gateway** indicates the gateway did not receive an upstream response in time according to its timeout mechanism; it does not prove the server is under attack or that the network dropped packets. Upstream logs, traces, connect timing, and packet/flow data on both sides must be cross-checked.

### 8.2. Why Each Hop Must Be Separated

An L7 reverse proxy typically terminates client-side TCP/TLS and opens a new upstream connection. Consequently:

~~~text
Client --[TCP/TLS #1]--> CDN/WAF/Proxy --[TCP/TLS #2]--> Backend
                           |  request_id
                           +-- access/WAF log, upstream mapping
~~~

The two hops have **different 5-tuples, sequence/ACK numbers, and TLS sessions**. If upstream connections are reused or HTTP/2 multiplexed, one 5-tuple may carry multiple requests. Correlate via request ID/trace ID and proxy logs, not by assuming packets share sequence numbers.

**CDN cache hits** and **WAF blocks** can generate responses without ever sending a request to the origin. Both edge security/access logs and origin logs should be retained; the absence of a backend record may be legitimate behavior or a log pipeline limitation.

### 8.3. TLS and Content Investigation Limits

For HTTPS/TLS, packets outside the decryption point usually reveal only IP/TCP/UDP metadata, sizes, timing, and parts of the handshake. **HTTP/3 uses QUIC over UDP**, typically on port 443, so filters selecting only TCP/443 can miss it.

The actual domain name may not appear in SNI when ECH is used. Certificates, SNI, or ALPN may provide clues depending on session/configuration, but they are not definitive proof of URL/path or content. Prefer managed proxy logs or endpoint logs per policy; traffic decryption should only be performed with proper authorization and key protection controls.

## 9. Cloud, Containers, and Service Mesh

In cloud infrastructure, assets and network paths can change within minutes. A private IP may move to another instance, a pod may be replaced, or a load balancer may select a different target.

### 9.1. Sources to Preserve

| Environment | Useful Data | What to Distinguish |
| --- | --- | --- |
| VPC/VNet | Flow logs, route tables, security groups/NSGs, subnets, NAT gateways | Allowed at one hop does not mean end-to-end success |
| Cloud load balancer | Listeners, targets, health, access logs, request IDs | Client VIP differs from backend IP; TLS termination may occur |
| Kubernetes | Pod UID/IP, node, namespace, Service/EndpointSlice, ingress | Pod names/IPs can be reused or change |
| CNI/network policy | Policy decisions, veth/overlay, eBPF flow events | Node capture may see only the outer tunnel |
| Service mesh | Sidecar proxy access logs, traces, mTLS identity, routes | Application hop and sidecar hop may differ |
| Cloud audit/control plane | Resource creation/deletion, IAM/route/policy changes | Evidence of changes, does not itself prove packet traversal |
| Object storage/data services | Access audits, request logs, object operations | Object read operations do not always equal data downloaded over public networks |

### 9.2. Investigating from Historical Snapshots

When attributing IP **10.20.8.10** at 03:12 UTC, you must determine the **instance/pod UID at 03:12**, node/cluster, security policy, and endpoint mapping at that exact time. Current state shown in a cloud console or Kubernetes CLI may belong to an entirely different asset.

Some managed services do not allow PCAP capture on intermediary devices themselves. In such cases, combine cloud flow logs, LB/security logs, config audits, endpoint PCAPs, and application traces. Clearly document **where direct observation is unavailable**, rather than drawing an inferred path as confirmed.

## 10. Endpoint, Identity, and Application Logs: Mandatory Corroboration Sources

Network evidence usually identifies only addresses and connection activity. To know **which process** generated the traffic, add:

- **EDR/endpoint telemetry:** process ID, executable, parent process, user context, socket connections, event time, file operations, and alert details.
- **Host OS logs:** logins, service startups, host firewall, network configuration, TCP/driver errors, and restarts.
- **Identity/SSO/VPN auth logs:** principal, authentication source, MFA, session, device identity, and outcome.
- **Application/API/database logs:** request/correlation ID, accessed resource, status, action, and transaction outcome.
- **DLP/data access logs:** when needed to identify specific datasets accessed, downloaded, or exported.

**The process bound to a socket right now is not necessarily the process that opened a connection in the past.** Historical logs or telemetry with reliable timestamps and process identity are required. Shared accounts, service accounts, and stolen credentials also mean attributing actions to a specific individual requires further evidence.

If a potentially compromised host could tamper with local logs, prioritize correlating records shipped to centralized systems prior to the incident, independent sensor sources, and audit trails from other systems. Never assume endpoint logs are completely trustworthy.

## 11. Evaluating Source Quality: Coverage, Completeness, and Bias Risks

Simply having data in a log source does not mean it is sufficient for conclusions. Before relying on a source, evaluate:

| Criterion | Practical Question |
| --- | --- |
| **Provenance** | Which device, sensor, service, account, and collector generated the record? |
| **Coverage** | Which interfaces, subnets, tenants, and traffic directions does the sensor see? |
| **Timestamp** | Is time in UTC or local; are there offsets, NTP issues, or pipeline delays? |
| **Granularity** | Packet, flow, request, session, or alert? |
| **Completeness** | Is there sampling, truncation, drops, filtering, or missing retention? |
| **Integrity** | Are raw records preserved with hashes, restricted modification rights, and full audits? |
| **Semantics** | What do ACCEPT, timeout, bytes, and session duration mean for that specific product? |
| **Independence** | Are two logs truly independent, or is one source merely copying the other? |
| **Privacy** | Does it contain IPs, credentials, cookies, personal data, or sensitive payloads? |
| **Reproducibility** | Can someone else use the recorded metadata and methodology to verify the analysis? |

**Two dashboards displaying the same ingested log feed are not two independent pieces of evidence.** Stronger corroboration comes from distinct vantage points, such as firewall session logs combined with server PCAP and endpoint process telemetry.

### 11.1. Preservation Priority by Volatility

| Source | Risk of Data Loss | Collection Decision |
| --- | --- | --- |
| Live NAT/conntrack/session, ARP/neighbor, route, process/socket tables | Very likely to disappear on timeout, restart, or connection change | Snapshot early using authorized methods; record time and context |
| Active packet captures / rolling buffers | Can be overwritten rapidly | Save the incident window upon initial signal; check dropped packets |
| Firewall/IDS/DNS logs with short retention | Rotation or ingestion delay | Preserve raw copies and metadata before retention purge |
| Pod/container logs and ephemeral resources | May vanish on reschedule/scale down | Export exact pod UID, node, namespace, and time window |
| Cloud/provider audit logs | May experience latency, retention/permission limits | Retain exports with exact timeframe, schema, and account/project |
| CMDB, config history, asset inventory | Usually persist longer but can be updated | Save historical snapshots needed for mapping |

This is guidance, not a rigid order for every investigation. When signs of an active threat exist, containment and preservation decisions must be coordinated with the incident commander according to actual policy and authority.

## 12. Linking Evidence into a Verifiable Timeline

### 12.1. Timeline Example

| UTC | Source | Event | Verification Level |
| --- | --- | --- | --- |
| 03:11:58 | DHCP history | 10.10.4.22 belonged to asset WS-042 under an active lease | Historical IP → asset mapping |
| 03:12:00 | DNS resolver log | WS-042 queried update domain; resolver returned destination IP | DNS query/response observed |
| 03:12:10 | Firewall/NAT log | Session from WS-042 to IP:443, public IP/port mapping | Firewall session handling observed |
| 03:12:10 | Egress PCAP | SYN/SYN-ACK and TLS handshake observed | Connection traversed capture point |
| 03:12:11 | Proxy log | Request with request ID, status, and recorded byte counts | Activity at proxy |
| 03:12:12 | EDR | Process on WS-042 initiated network connection | Process linked to host |

This entire table is an **illustrative scenario**. Concluding on an actual incident requires populating raw record IDs, timestamps, queries, hashes, and limitations for each row.

### 12.2. Avoiding Mis-Correlation Traps

1. **Clock skew:** normalize timezones to UTC while keeping raw timestamps; measure or estimate clock offset and precision for each source.
2. **NAT:** join original/translated 5-tuples by timestamp and session mapping; never rely on public IP alone.
3. **Proxy:** correlate via request ID, upstream, and attempt; never join two TCP hops by sequence number.
4. **DNS:** a query does not prove a connection; caching, multiple A/AAAA records, split DNS, and CDNs give one name multiple targets.
5. **Flow aggregation:** one record may span multiple seconds/minutes; do not force it into a single exact point-in-time event.
6. **Log pipeline:** collectors may ingest late, reorder, or deduplicate; distinguish event time from ingestion time.
7. **Retries and multiplexing:** multiple connections may represent one logical request, and one connection may carry multiple requests.
8. **Host identity:** combine asset ID, MAC, DHCP lease, authenticated identity, instance/pod UID, and timeframe.

If the timeline has gaps, record **UNKNOWN** and the additional sources needed. Do not fill gaps with assumed events and present them as observed results.

## 13. Collecting and Preserving Evidence Properly

A digital forensics workflow must protect the **provenance, integrity, access control, and auditability** of evidence. Specific procedures follow legal and organizational policies; general principles include:

### Step 1: Define Scope and Authority

Record the incident/case ID, analytical objectives, authorized systems/tenants/segments, approver if required by policy, timeframe, and data types. Collect only necessary data; plaintext PCAPs may contain cookies, passwords, and personal data.

### Step 2: Preserve Volatile Sources

Preserve raw logs, PCAP ring buffers, NAT sessions, DNS caches/leases, or relevant endpoint state. Prefer **snapshot/copy** when appropriate; operating directly on live systems can alter state. Document exact commands/methods, tools, versions, and timestamps.

### Step 3: Record Provenance and Metadata

At minimum, record: evidence ID, case ID, hostname/device ID, source IP/interface, collector identity, collection UTC time, event time window, clock source, filters or queries, timezone, file format/schema, byte count, sampling/drop/truncation status, and storage location.

Conceptual manifest example:

~~~yaml
case_id: INC-EXAMPLE-2026-042
evidence_id: E-007
source: edge-fw-01
source_type: firewall-session-log
event_time_window_utc:
  start: "2026-11-28T03:10:00Z"
  end: "2026-11-28T03:20:00Z"
collected_at_utc: "2026-11-28T03:30:00Z"
collector: analyst-on-duty
query_scope: "src_ip=10.10.4.22 AND dst_port=443"
format: jsonl
limitations:
  - "Source may emit only one event when the session closes"
  - "Device clock skew not yet verified"
sha256: "<record computed hash of collected file here>"
storage: restricted-evidence-repository
~~~

This manifest is only an example of metadata to record in a case file, not a mandatory standard schema.

### Step 4: Hash, Restrict Modification, and Manage Copies

Use a strong hash algorithm such as **SHA-256** to identify file contents at the time of collection. Example on an authorized copy:

~~~bash
# Compute hash after saving evidence file:
sha256sum incident-edge.pcapng

# Record file size and file timestamps as supplementary metadata:
stat incident-edge.pcapng
~~~

Record the hash along with the timestamp, source, and collector. Store the original in a repository with proper access control, auditing, and retention; perform analysis on a **working copy**; document every transformation/filter/anonymization in the case record. During handoff, record sender, recipient, timestamp, method, and verified hash.

**A matching hash proves two byte sequences are identical at the time of verification**, not that the log was un-tampered prior to collection or that the collection method was sound. Authenticity requires provenance, source system controls, and chain of custody.

### Step 5: Separate Facts from Inferences

A report should document: **observations**, **sources and evidence citations**, **hypotheses**, **verification tests**, **unverified items**, and **confidence levels**. When personal data must be removed prior to sharing, keep the controlled original separate from the sanitized export; never alter the original.

## 14. Illustrative Tools for Reading and Filtering Data

The commands below are intended for **authorized monitoring environments**. IPs, interfaces, and file paths are examples; collection should be scoped narrowly to the investigative questions and stored in a secure repository.

### 14.1. Bounded PCAP Capture

~~~bash
sudo tcpdump -i eth0 -nn -s 160 -c 2000 \
  -w incident-edge.pcap \
  'host 10.10.4.22 and (tcp port 443 or udp port 53)'
~~~

- **-i eth0**: the actual interface to capture on.
- **-nn**: disable name resolution during display.
- **-s 160**: limit bytes captured per packet; may truncate long fields or encapsulation.
- **-c 2000**: stop after the specified maximum packet count, indirectly bounding duration.
- **-w**: write packets to a file.
- The **host ...** expression is a capture filter using libpcap/BPF syntax.

This filter is only an example for TCP/443 and UDP/53. It will not automatically capture DoH/DoT, UDP/443 QUIC, ICMP, or DNS over TCP unless expanded. For forensic captures, explicitly document that filtering packets up front reduces coverage.

### 14.2. Reading Files and Filtering Events

~~~bash
tcpdump -nn -tttt -r incident-edge.pcap

# List relevant fields from PCAP:
tshark -r incident-edge.pcap \
  -T fields -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.flags -e frame.len

# View only TCP SYN without ACK in Wireshark/TShark:
tshark -r incident-edge.pcap \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0'
~~~

A **capture filter** used in tcpdump before saving differs from a Wireshark/TShark **display filter** applied after capture. If packets are missed during initial collection, a display filter cannot recover dropped data. Most log/flow platforms use their own query syntax (SIEM/SQL/CLI); do not take one query example and apply it across all tools.

### 14.3. Checking Evidentiary Sufficiency

After capture, review **packets captured/received/dropped** statistics, verify the file opens cleanly, confirm timestamps align with the phenomenon, verify both traffic directions appear when expected, and check for snaplen truncation. If coverage is insufficient, narrow conclusions or supplement with other sources.

## 15. Investigative Scenario: Anomalous Connections from a Workstation

### 15.1. Initial Signal

The NDR system alerts that a workstation frequently connects to an uncommon domain outside business hours. Before classifying this as malicious, the investigative team forms three hypotheses:

1. A legitimate enterprise application or update task.
2. Unapproved software installed by the user or a misconfiguration.
3. Suspicious behavior requiring further investigation for command-and-control communication or data transfer.

**Do not treat an "uncommon" domain or high traffic volume as standalone proof of compromise.**

### 15.2. Collection Matrix

| Investigative Question | Priority Sources | Verification Expectation |
| --- | --- | --- |
| Which asset owned the IP at event time? | DHCP history, IPAM, EDR inventory | Lease + asset ID at exact timeframe |
| Which domain did the host query? | DNS resolver logs, endpoint DNS telemetry | Query, answer, TTL, and resolver |
| Did the host actually connect to that IP? | Firewall session, NetFlow/IPFIX, PCAP | 5-tuple, start/end, direction, and volume |
| Which NAT public IP was used? | NAT/session log | Original/translated tuple and timestamp |
| Did the connection pass through proxy/WAF? | Proxy access log, LB log | Route, action, request ID, and timing |
| Which process/account initiated the connection? | EDR, OS log, identity log | Process lineage, signer/path, principal |
| Is packet content visible? | Authorized PCAP, protocol metadata | Only fields visible to sensor; encryption is a limit |
| Are there signs of sensitive data access? | File/data access audit, app logs, DLP | Accessed objects and logged operations |
| Do other hosts show the same behavior? | Flow/DNS/NDR across multiple assets | Verified scope of impact |

### 15.3. Hypothetical Timeline Example

~~~text
03:10:10 UTC - DHCP: 10.10.4.22 belonged to laptop WS-042 (active lease).
03:10:12 UTC - DNS: WS-042 queried updates.example.test.
03:10:12 UTC - DNS: Resolver returned 203.0.113.70.
03:10:15 UTC - Firewall: Allowed TCP/443 from 10.10.4.22 to 203.0.113.70.
03:10:15 UTC - NAT: 10.10.4.22:50214 -> 198.51.100.7:62001.
03:10:15 UTC - Egress PCAP: TLS handshake observed.
03:10:16 UTC - EDR: An auto-update process initiated the connection.
03:11:00 UTC - Flow: Recorded bytes sent/received during the session window.
~~~

Domain names, IPs, and events in this example are purely illustrative. From this data, we can confirm the connection occurred and associate it with a process, but **cannot assert what data was transmitted** inside TLS. Classifying the behavior as legitimate requires checking software provenance, update schedules, execution permissions, and corporate policy alignment. If data leakage is suspected, supplement with endpoint file activity and data-access logs rather than guessing from byte counts.

### 15.4. Sample Conclusion Report

> **Confirmed:** WS-042 (per DHCP history) established a TCP/443 session to 203.0.113.70 during the 03:10–03:11 UTC window. NAT and firewall logs match the flow; egress PCAP observed the TLS handshake; EDR recorded the associated process.
>
> **Unconfirmed:** Content of transmitted data, endpoint intent, and presence or absence of compromise. Payload is encrypted; application logs or full process analysis are not yet available.
>
> **Next Investigative Steps:** Cross-check the process against inventory and software vendor, inspect data access logs, expand DNS/flow searches to related hosts in the same timeframe, and review handling policy with the incident lead.

This report format helps recipients distinguish **observed events** from **risk assessments** and remaining gaps requiring further investigation.

## 16. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Equating an IDS alert with successful compromise | False conclusions and overreaction | Verify flow, packet, endpoint, and context |
| Attributing a public IP to one user | Wrong attribution due to NAT/shared egress | Use NAT mapping, DHCP, identity, and timestamps |
| Using current IP/hostname to read old logs | Wrong asset due to DHCP, cloud, or pod changes | Use point-in-time snapshots/history |
| Flow log ACCEPT = request reached app | Misses other hops, responses, and gateways | Correlate access logs and downstream observation points |
| No PCAP = no packets | Misplaced sensor or capture loss | Check interface, filters, drops, and routing |
| Encryption means investigation is impossible | Ignores timing/volume and endpoint/proxy logs | Use metadata, session records, and endpoint sources |
| Flow bytes = confidential data stolen | Confuses volume with content and business meaning | Require data access, DLP, and endpoint/app evidence |
| Record timestamp = ingestion time | Misordered event sequence | Record event time, receive time, and clock offset |
| Host PCAP shows exact wire packets | Inaccurate due to offloading and encapsulation | Check GRO/TSO/checksum settings and capture point |
| Two dashboards equal two independent sources | Inflates confidence | Trace provenance back to original sensor/collector |
| Hashing only after editing/filtering | Loses verification against original | Keep raw copy, hash at collection, track all derivatives |
| Unbounded full-payload capture | Data exposure, storage cost, unclear goal | Define questions, scope, retention, and access control |
| Wiping/rebooting device before preservation | Loss of volatile sessions/routes/logs | Coordinate preservation with containment |
| Omitting limitations/sampling | Others misread coverage level | Include filters, loss, sampling, and timing in manifest |

## 17. Evidence Source Checklist Before Concluding

- [ ] Defined investigative questions and authorized system/tenant collection scope.
- [ ] Identified asset ID, owner, IP/MAC, zone, and mappings at the **exact timeframe**.
- [ ] Obtained **connection** sources: PCAP, flow, firewall/NAT, VPN, or proxy logs as appropriate.
- [ ] Obtained **name and identity** sources: DNS, DHCP, NAC, identity/endpoint where needed.
- [ ] Obtained **application behavior** sources if conclusions involve requests, documents, or transactions.
- [ ] Mapped the path for both request and response directions across firewall, VPN, NAT, proxy, and cloud boundaries.
- [ ] Checked for missing data due to sampling, log rotation, packet drops, encryption, offloading, or unidirectional sensors.
- [ ] Normalized the timeline while keeping raw timestamps and recording clock skew/ingest delay.
- [ ] Preserved raw evidence, metadata, hashes, and access/transfer history per policy.
- [ ] Correlated independent sources, separated observations from hypotheses, and stated confidence levels.
- [ ] Report clearly states which evidence supports each conclusion, what is missing, and the next verification tests.

Network forensics evidence sources span from **packets**, **flows**, and **network control logs** to **services, identities, endpoints, and cloud configurations**. Each source observes only part of the traffic and carries its own assumptions regarding time, coverage, and reliability. Collecting the right sources, preserving raw integrity, mapping assets accurately in time, and performing independent corroboration enable well-founded event reconstruction while avoiding claims unsupported by the evidence.
