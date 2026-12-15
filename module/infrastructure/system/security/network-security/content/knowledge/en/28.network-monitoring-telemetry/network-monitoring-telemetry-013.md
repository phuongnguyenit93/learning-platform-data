# Integrating Network Events into a SIEM: Collection, Normalization, Correlation, and Response Architecture

## 1. Why Bring Network Events into a SIEM?

An enterprise system can deploy firewalls, VPNs, IDS/IPS, DNS security, WAFs, and multiple layers of network segmentation, yet still struggle when an incident occurs: **data about the same behavior is scattered across multiple devices and uses incompatible formats**.

Hypothetical example:

```text
10:05:01  VPN gateway: user A connects and receives address 10.200.12.8
10:05:12  Firewall: 10.200.12.8 -> 10.50.7.9:445, ALLOW
10:05:13  IDS: detects signs of anomalous SMB access
10:05:17  Windows/EDR: a new process opens a network connection
10:05:20  IAM: file share access permission is used
```

If an analyst only reads firewall logs, they may not be sure **which user is behind the VPN IP**. If they only inspect the IDS, a signature may indicate **suspicion**, not confirm successful exploitation. To build a reliable picture, network events, identity/session mapping, endpoint telemetry, and application audit logs must be combined.

**SIEM (Security Information and Event Management)** helps collect, store, search, normalize, correlate, and detect security indicators across multiple sources. Within the **SECURITY_NETWORK_SECURITY** module, integrating network telemetry into a SIEM bridges **traffic observability**, **defense-in-depth network protection**, **incident tracing**, and **controlled response**.

> **Core Principle:** A network event is **evidence at a single observation point**, not automatically the absolute truth about the user, the transmitted data, or the success of an attack. A SIEM must preserve the source and semantics of evidence during correlation.

### 1.1. Learning Objectives

After completing this lesson, learners will be able to:

1. Describe the pipeline **network sensor -> collector -> transport/buffer -> parser -> normalized schema -> enrichment -> SIEM detection -> case/response**.
2. Distinguish the meaning and limitations of **firewall, IDS/IPS, NetFlow/IPFIX, DNS, proxy, VPN, TLS, cloud flow logs, and Kubernetes/CNI**.
3. Design an **event contract** with time, source, destination, direction, protocol, policy verdict, identity, sampling, and provenance.
4. Correlate **NAT, DHCP, VPN address pools, Pod IPs, load balancers, proxies, DNS, and application requests** accurately over time.
5. Design detection rules, correlation windows, baselines, suppression, severity, and false-positive testing.
6. Secure the ingestion pipeline, control retention/privacy, measure data quality, and operate a SIEM reliably.
7. Write investigation runbooks, query templates, and an acceptance matrix applicable in authorized environments.

## 2. How Do Network Monitoring, Telemetry, SIEM, NDR, IDS/IPS, and SOAR Differ?

| Component | Primary Question | Typical Output | Limitation |
|---|---|---|---|
| **Network monitoring** | Is the network functioning, congested, or dropping packets? | throughput, loss, latency, interface counters | does not automatically conclude malicious behavior |
| **Network telemetry** | What events do network devices and flows observe? | flows, DNS records, logs, counters, packet metadata | may lack identity/business context |
| **IDS** | Is there traffic matching suspicious signatures/behaviors? | alert + metadata | an alert alone does not prove successful exploitation |
| **IPS** | Which traffic is blocked/dropped by policy? | block/drop verdict and threat alert | a single block does not prove all other paths are blocked |
| **NDR** | Which network behaviors are anomalous across hosts/flows? | anomaly/detection, entity behavior | baselines, models, and coverage have limits |
| **SIEM** | What do multiple event sources collectively say about security and principals? | search, correlation, detection, cases | does not directly observe flows outside integrated sources |
| **SOAR** | Which handling/approval/response steps can be orchestrated? | playbook, ticket, action audit | misconfigured automation can cause an outage |
| **XDR/EDR** | What conclusions do endpoint/process/identity and multi-signal data support? | host detection, process lineage | does not replace all network or source-of-truth systems |
| **Observability stack** | How is the service performing? | metrics, traces, logs, SLO | an HTTP 500 is not automatically a security incident |

These products can have **overlapping capabilities**; product names are no substitute for verifying **specific capabilities, schemas, logs, and enforcement points**. A SIEM creates value when it builds **context and an evidence chain**, not merely by dumping every log into one dashboard.

### 2.1. Event, Alert, and Incident Are Not Synonymous

- **Event:** something observed or recorded by a logger.
- **Detection/alert:** a condition that selects events requiring review.
- **Incident:** a substantiated case with impact determined according to organizational procedures.

Thousands of firewall denies might stem from a retry bug; a single successful cloud API export to the wrong tenant might generate very few network events yet still carry high impact.

## 3. Reference Architecture from Source to Case

```mermaid
flowchart TD
    FW["Firewall / VPN / NAC"]
    IDS["IDS/IPS / NDR / Zeek"]
    FLOW["NetFlow/IPFIX / cloud flow"]
    DNS["DNS / proxy / WAF"]
    K8S["Kubernetes CNI / host"]
    AUTH["IAM / endpoint / app audit"]
    COL["Collectors / secure agents"]
    BUS["Durable buffer / transport"]
    RAW["Raw event storage"]
    PARSE["Parse + validate + normalize"]
    ENR["Time-aware enrichment"]
    SIEM["SIEM index/search + correlation"]
    CASE["SOC case management"]
    RESP["Approved response / SOAR"]
    FW --> COL
    IDS --> COL
    FLOW --> COL
    DNS --> COL
    K8S --> COL
    AUTH --> COL
    COL --> BUS
    BUS --> RAW
    BUS --> PARSE
    PARSE --> ENR --> SIEM --> CASE --> RESP
    RAW -. "Preserve source evidence" .-> CASE
```

This is a **functional model**. A single SIEM may bundle collector, parser, data lake, and case management within one product; another organization may use an independent pipeline/broker. It is not mandatory to purchase every component shown in the diagram separately.

### 3.1. Data Plane and Control Plane

**Data plane:** log events sent through agents/collectors to storage and the detection pipeline.

**Control plane:** manages **which sources are enabled, parsing rules, schema mappings, routing, credentials, policy versions, retention, and detection deployments**.

If an attacker gains permission to modify a **SIEM collection filter** or disable source logging, they can hide activity even while the firewall still receives packets. Both the **data plane and the control plane** must be audited and protected.

### 3.2. Role of Raw Events

A canonical schema enables unified search, but parsers can contain bugs. Preserve the **raw source payload, source type/version, ingest metadata, and integrity controls** so investigators can verify where a "normalized" field originated.

## 4. Observation Point Map and Actual Scope

A request may traverse **multiple layers**:

```mermaid
flowchart LR
    APP["Service Pod"]
    SIDE["Sidecar / node dataplane"]
    NAT["NAT / egress gateway"]
    PROXY["Proxy / firewall"]
    API["Cloud or SaaS API"]
    APP --> SIDE --> NAT --> PROXY --> API
    DNS["DNS resolver"] -. "Name resolution context" .-> APP
    IAM["IAM / resource logs"] -. "Principal + operation" .-> API
```

Depending on the architecture, **some hops may not exist**, or private-endpoint / same-node traffic may bypass the central firewall. Therefore, every log source must record:

1. **Vantage point**: ENI/NIC, interface, container, node, proxy listener, firewall policy, resolver, or cloud API.
2. **Coverage**: IPv4/IPv6, TCP/UDP/ICMP, internal/Internet, unicast/multicast where applicable.
3. **Direction semantics**: NIC egress? Pod outbound? client -> proxy?
4. **NAT stage**: addresses before or after DNAT/SNAT?
5. **Sampling/aggregation**: packet, flow, request, query, or rollup.
6. **Visibility**: are payload, certificate, hostname, or request path present, or only the 5-tuple?
7. **Logging gaps**: dropped/skipped events, retention, unsupported protocols, and source downtime.

### 4.1. One Flow Appearing Multiple Times Is Not Multiple Attacks

The same connection can generate events at the host, CNI, VPC, firewall, and proxy. When summing bytes, adding all of them together causes **double-counting**. The SIEM should retain **observation_point** and source-specific flow ID/tuple/time to avoid overestimating exfiltrated bytes.

### 4.2. Unseen Traffic Does Not Mean Traffic Did Not Happen

Absence of flows in the SIEM can be caused by **disabled sources, CNI bypass, hostNetwork, log sampling, overloaded collectors, IPv6 paths, NodeLocal DNS caching, or incorrect index/time filters**. Any conclusion claiming "no access occurred" must state the coverage scope explicitly.

## 5. Choosing Network Event Sources Based on Use Cases

| Source | Valuable Data | Detection/Use Case |
|---|---|---|
| Firewall/security group/NSG | src/dst, protocol, policy verdict, rule ID | denied paths, drift, lateral movement |
| IDS/IPS | signature, rule ID, flow, severity, protocol metadata | exploit attempts, suspicious payload/behavior |
| NDR | entity behavior, baseline deviation, flow context | scans, beaconing, unusual service dependencies |
| NetFlow/IPFIX/sFlow | flow/packet sampling, volume, timing, tuple | traffic spikes, new destinations, large flows |
| DNS/CoreDNS | qname, qtype, rcode, answers, latency | new domains, DNS tunneling hypotheses, resolver health |
| HTTP proxy/SWG | host/URL metadata, auth, CONNECT, policy | unapproved SaaS, proxy bypass, risky downloads |
| WAF/API gateway | HTTP route, action, rule, client identity | exploit attempts, abnormal API use |
| VPN/remote access | authenticated principal, device, assigned tunnel IP/time | source attribution and remote access |
| NAC/802.1X | MAC/device session, network admission, VLAN | endpoint presence/context |
| Cloud VPC/VNet flow | ENI/VNIC/5-tuple, bytes, schema-defined action | egress, cross-subnet/network anomalies |
| Kubernetes CNI/eBPF | Pod UID, namespace, network policy verdict | Pod east-west/egress control |
| Host/EDR | process exec/connect, file activity, endpoint identity | tying network flows to processes |
| IAM/SaaS/data-plane audit | principal, API action, resource, result | verifying exfiltration/permission misuse |

### 5.1. Prioritizing via Security Hypotheses

If the goal is "detecting malware download after SSRF", flow logs need to be combined with **host process/app requests and proxy logs**. If the goal is "user over VPN accessing administrative servers", **VPN IP assignment + firewall + admin authentication** are required. To verify "data sent to external-tenant cloud storage", **cloud API/DLP resource audits** matter more than a single DNS record.

### 5.2. Minimum Viable Strategy

When budget or ingestion capacity is constrained, start with **critical assets + high-investigative-value sources**, for example:

- Perimeter/segmentation firewalls and VPN authentication.
- DNS/security resolver telemetry.
- Critical IDS/IPS alerts and high-confidence NDR findings.
- Sensitive cloud API/data-plane operations and IAM changes.
- Critical east-west workloads and admin endpoints.
- CNI/host events in namespaces/services holding sensitive data.

"Sufficient coverage" cannot be guaranteed from a generic checklist alone: the environment's **asset inventory and threat model** must drive prioritization.

## 6. Firewall Events: Interpreting Policy Verdicts Accurately

Firewalls typically log **allow/deny/drop/reject**, along with source/destination, protocol/port, interface/zone, policy rule, connection/session ID, and per-device timestamps.

### 6.1. Do Not Collapse Different Verdicts into One Ambiguous Label

| Event | Common Meaning | What Must Be Checked |
|---|---|---|
| **ALLOW/ACCEPT** | traffic permitted at this enforcement point | did the connection/API succeed; are there other firewalls? |
| **DROP** | packet/flow discarded by policy/mechanism | logging point, reason, retries |
| **REJECT** | refused and may send an error response | do not treat as an authentication denial |
| **RESET/TERMINATE** | device may tear down the connection | server/client outcome, session semantics |
| **THREAT/IPS BLOCK** | security rule triggered an action | signature confidence, actual exploit impact |
| **NO_LOG** | no event recorded | not synonymous with traffic not occurring |

Each vendor defines actions according to its schema. Parsers must retain the **raw vendor action** while mapping to a canonical outcome with explicit certainty.

### 6.2. Source Zone, Destination Zone, and Rule ID

Preserve rule ID/version, interface, VRF/VLAN, and source/destination zone when available. When investigating an allow after a policy change, it is necessary to trace **which rule permitted it**, not merely store `ALLOW`.

### 6.3. Stateful Sessions

Some firewalls log at **session start**, some at **session end**, and some at both. Byte counts often appear in end records or periodic updates. Never assume `bytes=0` on a start record means no data was transferred.

## 7. IDS/IPS: An Alert Is a Signal, Not a Verdict

Engines such as **Suricata, Snort**, or NDR/IPS appliances can emit events when traffic matches signatures, behaviors, or protocol anomalies.

### 7.1. Attributes Worth Preserving

- Engine/vendor/version, signature/rule ID, signature revision.
- Timestamp, src/dst, protocol, flow ID, direction.
- Engine-specific severity/priority/category, without forcing them into an unfounded unified risk score.
- Alert action, drop/blocked state if the engine actually operates as an inline IPS.
- Event protocol context (HTTP, DNS, TLS, file) at the visibility level the sensor sees.
- Sensor/interface/tenant/network segment and packet sample reference if available.

### 7.2. Abbreviated Suricata EVE JSON Alert Example

```json
{
  "timestamp": "2026-11-28T09:02:11.123456+00:00",
  "event_type": "alert",
  "src_ip": "10.30.4.7",
  "src_port": 51922,
  "dest_ip": "198.51.100.40",
  "dest_port": 443,
  "proto": "TCP",
  "flow_id": 123456789,
  "alert": {
    "signature_id": 9000001,
    "rev": 1,
    "signature": "LAB Synthetic Egress Test Alert",
    "category": "Policy Test",
    "severity": 2
  }
}
```

This is a **synthetic event** example following the common EVE shape, not a verified real Suricata signature. Do not import the illustrative `signature_id` to infer which ruleset it belongs to.

### 7.3. Alerts Can Come from Legitimate Traffic

Payloads matching a pattern can arise during **authorized security testing, legacy applications, false positives, or traffic already blocked upstream of the target**. Confirming compromise requires **application outcomes, target logs, host events, and alert context**.

### 7.4. An IPS Block Does Not Prove the Entire Network Is Safe

An IDS in passive mode may only **alert**, not block. An inline IPS can block traffic along **one path**, yet an attacker may still use an alternate route or another protocol. Always record **detection mode/engine action/enforcement point**.

## 8. Zeek and Protocol Analytics: A Context-Rich Metadata Source

**Zeek** can analyze network protocols and produce **structured logs** such as connection, DNS, HTTP, TLS/SSL, or specialized logs depending on scripts/packages, version, and traffic visibility.

### 8.1. Distinguishing Zeek Logs

| Log Class (Common Name) | Data | Use Case |
|---|---|---|
| `conn` | orig/resp addresses, ports, proto, duration, bytes, state | new peers, high-volume flows |
| `dns` | query, QTYPE, response info, rcode | new domains, DNS anomalies |
| `http` | request method/host/URI/status when visible | URL-based analytics in cleartext/terminated paths |
| `ssl`/TLS-related | TLS version, SNI/cert metadata where possible | TLS configuration/anomalies |
| `files` | metadata about files observed in protocols | file transfer analysis; does not include all payloads by default |
| `notice` | behavioral/event notices from policies/scripts | alert enrichment |

### 8.2. Zeek `uid` vs. IP Tuple

Zeek `uid` is a useful identifier to link records belonging to the **same logical connection within a sensor/log context**, not a replacement for an end-to-end request ID or user identity. Across multiple sensors, **sensor ID/time/tuple** are also required. Pre-/post-NAT IP addresses and encrypted protocols can complicate matching.

### 8.3. Do Not Treat Zeek as Full Packet Capture

Zeek can run on mirrored traffic and parse protocols, but logs do not equal **full PCAP**. If packet evidence is required, an **authorized capture with appropriate retention/privacy/capacity** must be in place—or recognize that encrypted payloads cannot be reconstructed from metadata alone.

## 9. NetFlow, IPFIX, and sFlow: Flow Observation with Specific Limits

Forms of **flow telemetry** allow traffic analysis without storing every packet. They must be distinguished:

| Technology | Concept | Key Considerations |
|---|---|---|
| NetFlow (various versions) | flow records generated by a device exporter | field set depends on version/device |
| **IPFIX** | standardized export of flow information using templates/Information Elements | must decode templates and enterprise-specific fields accurately |
| **sFlow** | packet sampling and counter-reporting architecture | does not equal full flow accounting |

### 9.1. Templates and Versions Matter

An IPFIX collector receives **template records** and **data records**; if a template is lost or the collector misparses enterprise fields, the SIEM can misread ports or bytes. Monitor **template state, exporter ID, sequence/loss, schema version, and invalid messages**.

### 9.2. Sampling Changes What Volume Means

1:N sampling helps estimate traffic volume, but **does not prove every small flow was seen**. When scaling/estimating, logs must record the **sampling policy/rate** and note that figures are **estimates**. Never use incomplete samples to conclude there was no low-and-slow exfiltration.

### 9.3. Flow Records Provide Neither Payload nor User Identity

A flow record reveals **communication paths and intensity**, not file contents or cloud tenant. Combine it with DNS, proxy, host, IAM, and application data-plane logs to assess impact.

## 10. DNS Logs: A Hostname Source, Not Proof of Destination Access

DNS logs can include **QNAME, QTYPE, RCODE, answer, resolver/server, query time, and cache/forward stats** depending on implementation.

### 10.1. Why DNS Belongs in a SIEM

- Investigate **new domains, suspected DNS exfiltration, suspicious TXT records/long subdomains**.
- Identify hostnames a process/Pod queried near the time of an outbound flow.
- Explain application connectivity failures caused by DNS timeouts/NXDOMAIN/SERVFAIL.
- Detect bypass to **unapproved resolvers** or DoH/DoT endpoints where visible.
- Baseline approved service discovery.

### 10.2. Do Not Permanently Map an IP to One Domain

DNS answers change due to **TTL, load balancing, CDNs, split-horizon DNS, resolvers, and timing**. A current DNS record does not prove a flow's destination IP from last week resolved from the same domain.

### 10.3. Paths DNS Logs May Miss

- Local OS/application caches.
- **NodeLocal DNSCache** or other caching layers.
- Direct IP destinations.
- Custom DNS, DoH/DoT, or embedded DNS libraries.
- Queries forwarded from a shared resolver, losing the originating principal.

When joining DNS -> network flows, retain **source resolver/client context, timestamp window, and attribution confidence**; do not force every IP to have a single hostname.

## 11. Proxy, WAF, and VPN Events: Where Users and Sessions Appear

### 11.1. HTTP(S) Proxy/SWG

A proxy can log **client identity, proxy auth, request method, destination host, HTTP status, CONNECT authority, policy ID, and response size**. However, **CONNECT 200** only states the proxy established a tunnel; it reveals nothing about application data inside the TLS tunnel without termination and authorized inspection.

### 11.2. WAF/API Gateway

A WAF can log rule matches, URIs, HTTP methods, bot/threat signals, and actions. A WAF block does not prove the backend was exploited. Conversely, an API call allowed by the WAF must still pass **application authentication and object-level authorization**.

### 11.3. VPN/Zero Trust Network Access

To tie a firewall source IP to a user, **VPN session/assigned IP/timestamps**, IdP authentication, MFA, and device posture (when available) are needed:

```text
principal + device + VPN session ID
   ↕ time-bounded address mapping
assigned VPN IPv4/IPv6 address
   ↕ network flow / firewall log
requested resource and action
```

Do not attribute a **VPN pool IP** to whichever user holds it currently when investigating old flows; IPs get reassigned. Record **session start/end and clock skew**.

### 11.4. NAC/802.1X and Wi-Fi

NAC events indicate which **SSID/VLAN/dACL** a device/user entered and when. They provide context on **network admission**, not automatic authorization for applications/data. A source on corporate Wi-Fi must still authenticate/authorize when calling APIs.

## 12. TLS and QUIC: Visibility Limits a SIEM Must Understand

TLS traffic typically exposes only **network metadata** to passive sensors; certain TLS handshake fields may be observable depending on protocol/version and configuration.

| Information | Where Observable | Caveats |
|---|---|---|
| IP/port/protocol, bytes, duration | L3/L4 flow sensor | NAT and sampling |
| SNI in some TLS ClientHello messages | TLS-aware sensor when unencrypted | **ECH** can conceal the true server name |
| Server certificate identity | TLS endpoint or compatible sensor/version | TLS 1.3/QUIC encrypt many handshake fields |
| HTTP method/path/body | terminating proxy, server logs, or authorized decryption point | unavailable to passive encrypted flow sensors |
| HTTP/3/QUIC metadata | QUIC-aware sensor/endpoint | UDP/443, encryption, connection migration |
| JA3/JA4-like TLS fingerprints | supporting sensors, per definition/version | heuristic, not an identity or definitive malware signature |

### 12.1. Do Not Treat SNI as User Identity

SNI (when visible) shows the hostname requested by the client during the handshake; it **does not prove account/tenant or API action**. One SaaS host can serve many organizations. Cloud API/DLP/backend logs are the authoritative source for resource verification.

### 12.2. TLS Inspection Has Costs and Consequences

If an organization decrypts traffic at a proxy by policy, it must evaluate **privacy, CA/key security, certificate pinning/mTLS compatibility, latency, credential exposure, ECH/QUIC, and jurisdiction**. Logging full HTTPS payloads into a SIEM merely to add detection data is discouraged.

### 12.3. Encryption Does Not Prove Benign Intent

A valid TLS connection to an approved service can still transfer data in violation of policy to the **wrong tenant**. Investigation requires **identity, resource, action, and data classification**.

## 13. Network Events in AWS, Google Cloud, and Azure

### 13.1. AWS

Commonly valuable sources:

- **VPC Flow Logs:** flow metadata for configured VPCs/subnets/network interfaces; neither PCAP nor HTTP request logs.
- **AWS Network Firewall logs:** network/threat/flow insights depending on logging configuration and rulesets.
- **Route 53 Resolver query logs:** DNS queries at supported resolvers/scopes when enabled.
- **CloudTrail management/data events:** the principal performing network/IAM changes or data API operations; certain data events require explicit enablement and scoping.
- **Elastic Load Balancing access logs** when supported by the load balancer product and configured.
- **WAF logs**, VPC endpoints/resource audits per service.
- **VPN/Direct Connect/Transit Gateway** related logs/metrics per specific feature.

VPC Flow Logs have **record formats, versions, aggregation intervals, and data-loss indicators** per configuration. Fields may differ between workload ENIs and NAT/endpoint interfaces; preserve raw semantics for correlation.

### 13.2. Google Cloud

Common sources to evaluate:

- **VPC Flow Logs** per resource type and supported scope, with sampling/aggregation explicitly recorded.
- **Firewall Rules Logging / Cloud NGFW** per policy and log configuration.
- **Cloud NAT logs** for translation/connection events within enabled scopes.
- **Cloud DNS logging** and resolver telemetry per feature.
- **Cloud Audit Logs** for API/resource actions, including Data Access where supported/enabled.
- **Cloud Load Balancing/Cloud Armor logs**, and corresponding proxy/endpoint services.
- **GKE audit/CNI dataplane telemetry** when deployed.

Do not assume **one flow log** equals all packets or requests. Evaluate **sampling rates, aggregation windows, resource metadata, time lag, and links to IAM principals**.

### 13.3. Azure

Sources to review according to deployment and product lifecycle:

- **Virtual Network Flow Logs** and currently supported network diagnostic logs.
- **Azure Firewall** network/application/threat intelligence logs depending on SKU/policy.
- **Legacy NSG/network telemetry** if older environments still use it, noting deprecation/availability schedules in platform documentation.
- **Azure Activity Logs** for control-plane changes and resource-specific diagnostic logs.
- **Entra sign-in/identity logs**, VPN Gateway/ExpressRoute/Private Link observations where supported.
- **Application Gateway/WAF, Azure DNS, AKS/CNI, and data-plane resource audits**.

Resource names, log categories, query schemas, and logging services change across products/versions. A lesson cannot treat queries across the three clouds as **copy-paste equivalents**.

### 13.4. Cloud API Permitted at Network Layer but Targeting the Wrong Resource

Suppose a backup job calls the right cloud storage API over a private endpoint. VPC flow logs may report `ACCEPT`, yet only **API data events/resource logs** can confirm the **bucket/account/object/action** and service outcome. A SIEM must distinguish **network authorization** from **data-plane authorization**.

## 14. Kubernetes, CNI, Containers, and Service Mesh

In Kubernetes, a source IP is not a durable identity:

- Pods can **restart, move across nodes, and reuse IPs**.
- One node runs multiple Pods; NAT can merge traffic.
- Pod containers typically share a **network namespace**, while process namespaces may differ.
- **Service ClusterIP, DNAT, EndpointSlice, hostNetwork, NodeLocal DNSCache, and sidecars/service meshes** alter traffic paths.
- NetworkPolicy semantics depend on the **CNI implementation**, and allow rules are additive.

### 14.1. Fields Worth Retaining

| Metadata | Role in SIEM |
|---|---|
| `cluster_id` | distinguish clusters using identical CIDRs/names |
| `namespace` | naming/organizational boundary, not sufficient as sole identity |
| `pod_uid` | tie a Pod across its lifecycle; avoid relying only on name/IP |
| `pod_ip` + validity interval | map flows accurately in time |
| `node_id` | correlate host/CNI/NAT |
| `container_id` + image digest | process attribution and build context |
| `service_account` / workload identity | AuthN/API resource context |
| `deployment/owner_reference` | policy-defined workload origin |
| `network_policy_id` + verdict | policy that actually allowed/denied traffic |
| `service/endpoint metadata` | ClusterIP -> backend association |
| `sidecar/mesh identity` | distinguish proxy vs. application flows |

### 14.2. Diagram of Log Observation Points

```mermaid
flowchart TD
    APP["Application container"]
    SID["Service mesh sidecar"]
    CNI["CNI/eBPF dataplane"]
    NODE["Node/host firewall"]
    EGR["Cloud egress/NAT"]
    DST["External partner"]
    APP --> SID --> CNI --> NODE --> EGR --> DST
    KAPI["Kubernetes API + audit"]
    KAPI -. "Pod UID, labels, NetworkPolicy, SA" .-> CNI
```

Not every cluster runs a service mesh, and not all Pod traffic traverses every point; this is a **reference observation diagram**.

### 14.3. Pod IP Lookups Must Be Time-Aware

Do not do:

```text
find current Pod where pod.ip == old_flow.src_ip
-> conclude that current Pod generated the old flow
```

Do:

```text
find Pod UID with matching
  cluster + network namespace/node
  + source IP
  + event timestamp within Pod's lifetime
  + CNI/host flow context when available
```

If the IP has already been reused or events are missing, **mark attribution as insufficient**.

### 14.4. NetworkPolicy Logs Alone Are Not the Final Ingress/Egress Verdict

A rule accepted by the Kubernetes API but not enforced by the CNI, a flow bypassing via node/hostNetwork, or another allow policy can make actual traffic differ from expectations. Combine **policy intent from the API** with **policy verdicts from the dataplane** and controlled test traffic.

## 15. Paths to Ingest Network Events into a SIEM

| Transport Method | When Used | Engineering Requirements |
|---|---|---|
| **Syslog UDP** | legacy devices or loss-tolerant environments | packet loss/no ack; avoid using as sole evidence channel |
| **Syslog TCP** | devices supporting transport-level backpressure | framing, reconnect, queueing, TLS over TCP if confidentiality is needed |
| **Syslog over TLS** | network appliance to collector over authenticated channel | CA/truststore, mutual auth where supported, certificate rotation |
| **Structured JSON logs** | Suricata EVE, Zeek JSON, cloud exports | schema version, escaping/encoding, record boundaries |
| **HTTPS ingestion API** | cloud/SaaS/agent pull or push | authentication, pagination, cursor, rate limits, retries, idempotency |
| **Event streaming/broker** | many sources, burst traffic, durable buffer | partitioning/ordering, replay, duplicates, retention |
| **Agent/sidecar/daemonset** | host/Kubernetes logs and metadata enrichment | privileges, CPU/memory, updates, failure isolation |
| **Cloud-native event export** | managed logging -> SIEM/cloud data lake | subscriptions, permissions, cost, delivery semantics |
| **File tail/rotation collection** | appliance/legacy host local logs | rotation, checkpoints, partial records, disk pressure |
| **OpenTelemetry logs/OTLP** | apps/agents supporting standard telemetry | resource attributes, semantic conventions, security controls |

**No transport inherently guarantees end-to-end exactly-once delivery** across all failure modes. Design around delivery guarantees, retry/replay behavior, and deduplication strategies.

### 15.1. Syslog over UDP and Reliability

UDP can be convenient for appliances, yet plain UDP syslog provides **no application-level acknowledgments, retransmissions, or backpressure**. Packet drops during traffic spikes deprive the SIEM of evidence right when it is needed most. If forced to use UDP, place a local buffer/relay nearby, monitor source health, and document the risk.

### 15.2. Syslog TCP and TLS

TCP reduces certain transit losses, but applications must still handle **sender crashes, collector downtime, queue overflows, record framing, and retries**. TLS protects the channel when certificates are validated properly; it does not prove logs inside are authentic if the sending device is compromised.

### 15.3. Pull APIs and Cursors

When a SIEM pulls logs actively from SaaS/cloud APIs:

- Use **least-privilege API credentials**.
- Support **pagination, checkpoint/cursor tracking, and backfill**.
- Account for **late-arriving events** and API eventual consistency.
- Handle 429/rate limiting with proper retry/backoff.
- Avoid dropping data silently due to clock/time-filter errors.
- Guard cursor state if the source resets or the API returns duplicate results.

## 16. Syslog RFCs and Common Log Formats

**Syslog** does not share one identical format across all products. Environments commonly encounter:

- **RFC 3164-style legacy syslog** with inconsistent formatting and semantics.
- **RFC 5424 syslog** with standardized headers and structured fields.
- **RFC 5425 syslog over TLS** defining a secure transport mapping.
- **CEF/LEEF** or vendor-specific key-value/JSON wrapped inside syslog messages.
- Product-native event APIs with custom schemas.

### 16.1. RFC 5424-Like Example

```text
<134>1 2026-11-28T09:12:03Z fw01.example.com edge-fw 1024 fw-accept [example@32473 rule="allow-partner" policy="v12"] src=10.20.3.4 dst=198.51.100.10 spt=50841 dpt=443 proto=tcp action=allow
```

This is a **structural illustration**, not a live record or a guarantee of compatibility across all parsers/products. Separate PRI, VERSION, TIMESTAMP, HOSTNAME, APP-NAME, PROCID, MSGID, STRUCTURED-DATA, and MSG per the standard. Never parse simply with `split(" ")`, because structured data and quoted values can contain spaces and escaped characters.

### 16.2. CEF-Like Example

```text
CEF:0|ExampleVendor|ExampleFirewall|1.0|D-1001|Egress connection allowed|3|src=10.20.3.4 dst=198.51.100.10 spt=50841 dpt=443 proto=tcp act=allow
```

CEF defines its own header/extension syntax and escaping rules; this sample is illustrative only. **Do not treat the header priority** as a uniform severity across products unless explicitly mapped.

### 16.3. What Must a Parser Handle?

1. UTF-8/encoding and invalid characters.
2. Multiline/record framing, length prefixes, or line delimiters per transport.
3. Quoted values, escaped delimiters, structured data, and vendor extensions.
4. IPv4/IPv6, ports, booleans, timestamps, byte counts, and action enumerations.
5. Schema version changes and optional/missing fields.
6. Raw event preservation when parsing fails.

**Never silently drop unparseable events without alerting.** Store them in a controlled dead-letter stream and classify by source/version for remediation.

## 17. Collectors, Relays, Buffers, and Delivery Mechanisms

Practical ingestion architecture:

```mermaid
flowchart LR
    SRC["Devices / cloud API"]
    EDGE["Regional authenticated collectors"]
    Q["Durable queue"]
    RAW["Raw store"]
    NORM["Parser + enrichment"]
    S["SIEM"]
    DLQ["Dead-letter queue"]
    SRC --> EDGE --> Q
    Q --> RAW
    Q --> NORM --> S
    NORM -. "Invalid/unknown format" .-> DLQ
```

### 17.1. Why Are Buffers Necessary?

Network events can spike sharply during **scans, DDoS attacks, firewall policy changes, DNS retry storms, or deployments**. When parsers or SIEM indexers lag, buffers decouple event production rate from consumption rate.

However, buffers are finite; measure **queue depth, oldest event age, free disk, retry counts, consumer lag, drop counts, and throughput**.

### 17.2. Delivery Semantics

- **At-most-once:** events may be lost, but duplicates are rare.
- **At-least-once:** retries can create duplicates, requiring event IDs/deduplication.
- **Effectively-once:** built at the application layer via idempotent writes/keys and replay logic; never claim "exactly once" unless verified across every hop.

A firewall log event does not necessarily carry a **globally unique ID**. When generating a synthetic ingest ID/hash, retain **source ID, raw payload, timestamp/sequence/offset**, and account for collision risk when identical source events occur.

### 17.3. Replay and Backfill

A SIEM may re-index historical events after fixing a parser or receiving delayed logs. Detections must avoid **firing thousands of old alerts** as new incidents unless a backfill policy explicitly permits it. Track **event time vs. ingest time**, rule versions, and replay markers.

### 17.4. Do Not Break Firewall Operations

A security appliance should not lose availability simply because a SIEM endpoint goes offline. Design **local queues, failover collectors, and logging delivery behavior** according to product capabilities; never let synchronous logging unintentionally stall the data path.

## 18. Securing the Ingest Pipeline: A SIEM Is a Sensitive Target

**Network logs contain topology, IPs, DNS names, user sessions, security rules, and incident indicators**. If a collector or transport channel is compromised, an attacker can **read, spoof, tamper with, delete, or flood events**.

Controls:

- Authenticate senders using **mTLS, signed API requests, agent credentials, or cloud IAM** as supported.
- Enforce TLS transport and **certificate validation**—never disable verification just to "get logs flowing."
- Least-privilege tokens/service accounts, secrets rotation, and per-source scoping.
- **Network segmentation** between appliances, collectors, brokers, and the SIEM.
- Source allowlists / device registries to mitigate **log spoofing**.
- Appropriate rate limiting/quotas to prevent one noisy source from starving logs from other systems.
- Collector hardening, patching, image provenance, and privilege minimization.
- Audit changes to **log forwarding configs, pipeline transforms, parsing rules, index permissions, and retention**.
- Encryption at rest, role-based read access, and protection of raw evidence.

### 18.1. Do Not Trust a Self-Declared `device_id` Header from Any Client

If a collector accepts HTTP JSON from the Internet containing `device_id: core-fw-01`, that field **does not prove** the sender is the real firewall. Authenticate the client principal/certificate/API credential first and map it to a server-managed **registered source identity**.

### 18.2. mTLS Also Has a Lifecycle

Monitor collector trust anchors, agent certificates, expiry/revocation, CA/key rotation, and time synchronization. An expired certificate can halt log ingestion even while the network appears healthy.

### 18.3. Prevent the SIEM from Becoming an Outbound Data Leak Path

An application log agent may capture secrets if an application logs improperly. Do not forward raw logs wholesale to third parties without data-processing approval. Apply **filtering/redaction at the source or ingest boundary**, data access controls, and proper retention.

## 19. Parsing: Preserving Semantics Instead of Merely Renaming Fields

An event:

```text
src=10.20.3.4 dst=198.51.100.10 action=accept bytes=22000
```

does not specify:

- Whether `bytes` is outbound, inbound, or bidirectional total.
- Whether `action=accept` is a firewall allow or an application accept.
- Whether the IPs are pre-NAT or post-NAT.
- Whether the protocol is TCP.
- Whether the timestamp represents session start, end, or an aggregation window.
- Whether the flow completed or was merely a connection attempt.

A sound parser **does not fabricate**:

```text
bytes_out=22000
http_status=200
data_exfiltrated=true
authenticated_user="alice"
```

merely because a flow reported `bytes=22000` and was allowed. Unobserved fields must remain **null/unknown**.

### 19.1. Separate Three Information Tiers

- **Observed:** fields recorded directly by the sensor plus raw provenance.
- **Derived:** deterministic computations from observed fields with explicit rules, such as duration or protocol-number-to-name mapping.
- **Enriched/inferred:** asset role, identity association, threat intel, domain ownership, and tenant mapping tagged with source, timestamp, and confidence.

Separating these tiers helps analysts determine whether a conclusion comes from **network evidence or inferred inventory context**.

### 19.2. Action Normalization

Do not force all actions into `allow/deny` if a product emits `monitor-only`, `alert-only`, `reset`, `drop-packet`, `block-flow`, `challenge`, or `bypass`. Retain **vendor_action** alongside detailed product/version-aware mapping.

### 19.3. Parser Regression Testing

Each source version needs **test fixtures** covering IPv4/IPv6, missing fields, multiline entries, escaped content, action variants, and size/time edge cases. A firmware update that renames a field can cause a SIEM to **silently lose a detection** even while logs continue arriving at the collector.

## 20. Common Schemas: ECS, OCSF, CIM, and Custom Models

To correlate across products, organizations can adopt:

- **Elastic Common Schema (ECS):** field/event category conventions where supported by the pipeline platform.
- **Open Cybersecurity Schema Framework (OCSF):** event/security class model with versioned schema mappings.
- **Splunk Common Information Model (CIM):** standardized fields/tags/data models in corresponding environments.
- **OpenTelemetry semantic conventions:** attributes/resource context for logs/metrics/traces in supported use cases.
- **Internal canonical event contract:** minimal required fields backed by vendor-specific adapters.

**You cannot slap an "OCSF" or "ECS" label on arbitrary field names and claim compatibility.** You must enforce **schema version, class/category, enum semantics, expected types, and mapping tests**. Schema changes can impact every downstream detection and dashboard.

### 20.1. Schema Selection Principles

1. Support **raw log references and source/schema versions**.
2. Define **time, event type, source, destination, network direction, and action**.
3. Include fields for **users/workloads/assets** without inventing values when unknown.
4. Track **bytes/packets with direction and sampling semantics**.
5. Support **IPv6, protocol numbers, and null ports for non-TCP/UDP traffic**.
6. Record **rule/producer identity, observation point, and confidence/provenance**.
7. Ensure **indexing/search performance** aligned with use cases and data governance.
8. Validate schema upgrades and backward compatibility.

### 20.2. Avoid Over-Normalization

Source-specific fields from IDS (signature ID), Zeek (uid), NetFlow (template ID), VPN (session ID), or cloud platforms (ENI/tenant) can be **critical for investigations**. Provide common fields while preserving **vendor/source-specific extension fields**.

## 21. Proposed Event Contract for SIEM Network Traffic Integration

An intermediate schema can include:

| Group | Fields | Rules |
|---|---|---|
| Provenance | `source_system`, `device_id`, `sensor_id`, `raw_event_ref` | do not trust unverified client-supplied identity |
| Format | `schema_version`, `vendor_format`, `event_type` | parse according to exact version |
| Timing | `event_time_utc`, `ingest_time_utc`, `flow_start/end` | do not substitute ingest time for event time |
| Network | `src_ip/port`, `dst_ip/port`, `protocol`, `ip_family` | pre/post NAT where available |
| Direction | `direction`, `network_zone`, `observation_point` | explicit boundaries |
| Decision | `vendor_action`, `normalized_action`, `rule_id` | do not collapse everything into allow |
| Volume | `bytes_out`, `bytes_in`, `bytes_total`, `packets` | null when unobserved; include sampling metadata |
| Identity | `user_id`, `device_id`, `workload_id`, `pod_uid`, `process_execution_id` | verify via IdP/runtime |
| DNS/TLS/HTTP | `dns_qname`, `tls_sni`, `http_host`, `request_id` | explicit source and visibility scope |
| Destination | `dst_resource_id`, `dst_tenant_id`, `service_owner` | provenance-tracked enrichment |
| Security | `signature_id`, `detection_rule_id`, `severity` | per-source severity scale |
| Data quality | `sampling_rate`, `aggregation_window`, `parse_status`, `drop_indicator` | tracks coverage |
| Analysis | `attribution_confidence`, `enrichment_version` | separates observed vs. inferred |

### 21.1. Illustrative JSON Event

```json
{
  "schema_version": "security.network.v1",
  "event_type": "network_flow",
  "source_system": "lab-edge-firewall",
  "sensor_id": "edge-01",
  "raw_event_ref": "restricted-raw-event/example-001",
  "event_time_utc": "2026-11-28T09:12:03Z",
  "ingest_time_utc": "2026-11-28T09:12:19Z",
  "observation_point": "pre-nat-firewall-interface",
  "direction": "egress",
  "src_ip": "10.20.3.4",
  "src_port": 50841,
  "dst_ip": "198.51.100.10",
  "dst_port": 443,
  "protocol": "tcp",
  "ip_family": "ipv4",
  "vendor_action": "ACCEPT",
  "normalized_action": "allow_at_observation_point",
  "rule_id": "allow-approved-partner-v12",
  "bytes_total": 22000,
  "bytes_out": null,
  "bytes_in": null,
  "sampling_rate": null,
  "workload_id": null,
  "user_id": null,
  "dst_tenant_id": null,
  "attribution_confidence": "unresolved"
}
```

This is an **academic schema**, not tied to any SIEM vendor; do not import it as an official OCSF/ECS record. `198.51.100.0/24` is a documentation IP range. `null` indicates the field is unknown from this source, **not 0 or false**.

### 21.2. Preserve Raw Events and Mapping Versions

Store `parser_id/version`, `source product/version`, mapping tables, test fixtures, raw references, and event hashes where appropriate. If a parser bug is discovered later, records can be **replayed/re-normalized** without fabricating original data.

## 22. Timestamps, Event Time, Ingest Time, and Log Correlation

An event may occur well before the SIEM sees it:

```text
09:12:03 Event occurred on firewall
09:12:05 Device queued syslog locally
09:12:11 Collector received
09:12:19 SIEM indexed record
```

Flow logs can also span **aggregation windows**, and devices can exhibit **clock skew**. When joining events by time in a SIEM:

- Normalize to **UTC with explicit timezone/offset**, preserving the raw timestamp.
- Store `event_time` and `ingest_time` separately.
- Record flow **window start/end**.
- Monitor NTP/time sync, event lateness, and out-of-order delivery.
- Size **detection lookback windows** to accommodate API/cloud delivery delays.
- Mark **replay/backfill** records so they do not automatically appear as new active attacks.
- Use **request/session/flow IDs** alongside timestamps.

### 22.1. Clock Skew Leads to False Conclusions

If VPN logs lag by 5 minutes while firewall clocks are accurate, a SIEM may attribute an IP to the wrong **VPN session**. With reused DHCP or Pod IPs, false attribution can be worse than missing an alert.

### 22.2. Do Not Force Millisecond Precision onto Rollup Sources

A 1-minute aggregated flow record cannot prove a specific packet preceded an identity event by 0.3 seconds. Record confidence and overlap conditions rather than ordering timelines as if all events share identical precision.

## 23. Handling Duplicates, Schema Drift, and Missing Events

In practice, retries, replays, or multiple collectors can produce duplicate events. Conversely, logs can be lost when queues fill or parsers fail.

### 23.1. When to Deduplicate?

Deduplicate only when a **stable event ID** or verified composite key (source, log sequence, raw hash, time/tuple) exists and source behavior is understood. Two identical firewall denies might represent **two real packets or retries**—never discard them blindly.

### 23.2. Detecting Schema Drift

A firmware update changes:

```text
old: source_ip, destination_ip, action
new: srcIp, dstIp, disposition
```

If the parser is not updated, the SIEM may keep receiving logs while **`normalized_action` turns null**, causing rules to stop matching silently. Monitor:

- Required-field null rate per source/version.
- Parse/validation error rate.
- New/unmapped enum values.
- Timestamp parsing failures.
- Sudden shifts in volume and event-type distribution.

### 23.3. Sensor Heartbeats and Data Pipeline SLIs

Measure:

| SLI | Meaning |
|---|---|
| Source heartbeat age | time since the device/collector last sent a signal |
| Events per source per interval | abnormal drops or spikes in volume |
| Ingest latency percentiles | actual delay prior to detection |
| Parse success rate | percentage of records parsed cleanly |
| Required-field completeness | whether src/dst/action/time suffice for rules |
| Dropped/skipped events | data lost at source, collector, or queue |
| Queue backlog/oldest age | risk of delayed detection |
| Index freshness | whether data is searchable yet |
| Detection execution health | whether rules run on their expected cadence |
| Raw retention verification | whether original evidence remains readable |

**Losing pipeline visibility without alerting** is itself a security operations incident. SIEM monitoring must track these health signals, not just threat alert dashboards.

## 24. Time-Aware Enrichment: From IP Addresses to Assets and Principals

A flow record states:

```text
src=10.42.17.8:53124 dst=10.50.7.9:445
```

To determine who and where, join against:

- **DHCP leases/IPAM**: which device held the address **during which time interval**.
- **VPN logs**: which user/device/session was assigned that pool IP at that time.
- **NAT translations**: pre/post source tuples, gateway, and timestamps.
- **Kubernetes API/CNI**: Pod UID, node, and container at that point in time.
- **Cloud inventory/CMDB**: instance ID, NIC, autoscaling group, owner, and environment.
- **IdP/IAM**: principal, session, role, and validity window.
- **Proxy/trace IDs**: which request and application.
- **Data classification**: sensitivity tier of the resource/zone.

### 24.1. Why Not Join Against Current IP Ownership?

`10.42.17.8` today could have belonged to a different Pod yesterday; VPN pool IPs get reassigned, DHCP leases expire, and cloud autoscaling replaces ENIs. If a SIEM runs **current asset lookups** against historical flows, it can misattribute alerts to the wrong user or application.

### 24.2. NAT Correlation

```text
Before SNAT:
  10.42.17.8:53124 -> 198.51.100.10:443

After SNAT:
  203.0.113.20:60142 -> 198.51.100.10:443
```

Correlation requires **gateway ID + protocol + pre/post tuples + time overlap + optional session/translation ID**, not merely the public NAT IP. With proxies, the upstream connection may be a **brand-new connection** with no 1:1 tuple mapping.

### 24.3. Entity Resolution and Confidence

| Link Type | Typical Confidence | Notes |
|---|---|---|
| Authenticated API principal/request ID | high if source is trusted | verify token/session semantics |
| NAT translation entry with time/tuple | high when logs are complete | watch for port reuse and clock skew |
| Pod UID + lifecycle interval | high when orchestrator/CNI mapping is accurate | verify node/cluster |
| Historical DNS answer + time | medium, depends on cache/resolver | hostnames are not always 1:1 |
| Current Reverse DNS/WHOIS | hint only | does not prove past ownership |
| Threat intel IP reputation | risk indicator | does not prove identity or impact |

Store **source, timestamp, confidence, and alternatives** whenever enrichment changes, rather than overwriting observed fields.

## 25. Designing Correlation Rules: From Individual Events to Testable Hypotheses

SIEM correlation is more than counting events. A sound rule requires a **threat hypothesis, input data, logic, scope, time window, exceptions, outputs, and verification method**.

Example hypothesis:

> "A non-administrator VPN user initiates multiple connections to management ports across multiple Production servers within a short period."

Required conditions:

1. Verified VPN session/assigned IP with **user/device/time interval**.
2. Network flow/firewall events containing src/dst ports, action, and timestamps.
3. CMDB/asset inventory tagging the **destination as a Production admin server**.
4. Identity/group policy indicating the principal **lacks an appropriate grant**.
5. Rule excludes authorized vulnerability scans and approved change windows, without permanent blanket exemptions.
6. Alert includes evidence refs and distinguishes **attempted / allowed / confirmed successful login**.

### 25.1. Event Correlation Is Not Causal Proof

Two events occurring close together do not prove event A caused event B. A firewall allow and an IDS alert sharing an IP and timestamp may belong to **two separate flows** behind NAT. Session/flow IDs or target authentication logs increase certainty.

### 25.2. Rule Contract

```yaml
# Academic rule model, NOT runnable vendor syntax.
rule_id: NET-CORRELATION-ADMIN-LATERAL-001
owner: soc-network-detection
hypothesis: non_admin_remote_session_scans_admin_services
source_event_types:
  - vpn_session_assignment
  - firewall_flow
  - asset_inventory
window_minutes: 10
entity_key: verified_vpn_session_and_source_asset
filters:
  destination_asset_class: prod_admin
  destination_ports: [22, 3389, 445]
  distinct_destination_threshold: 5
  excluded_approved_scanners: by_expiring_inventory_record
outputs:
  - evidence_refs
  - session_id
  - source_identity_confidence
  - impacted_destinations
  - rule_version
response: analyst_triage_required
```

The fields here serve design purposes; do not paste them into a SIEM and treat the rule as deployed. Translate them into the target platform's syntax and capabilities.

### 25.3. Source Coverage Is a Prerequisite for Detection

If VPN logs are missing, a rule might only report "an IP in the VPN pool generated flows" without **knowing the user**. Rather than guessing from current inventory, record **`identity_unresolved`** and lower confidence.

## 26. High-Priority Network Security Correlation Use Cases

| Use Case | Primary Signal | Supporting Evidence | Common False Positives |
|---|---|---|---|
| **East-west port scanning** | one source -> many ports/hosts quickly | process/host, scanner allowlist | vulnerability scans, service discovery |
| **Unauthorized management access** | SSH/RDP/SMB from non-authorized role | VPN/IdP, target auth logs | legitimate jump hosts, admin maintenance |
| **IDS exploit alert** | signature + matching flow | WAF/backend/EDR/server errors | signature false positives |
| **Malware C2 hypothesis** | new destination, periodic callbacks, unusual process | DNS, EDR, threat intel, proxy | agent/health heartbeats |
| **Potential exfiltration** | egress spike / new destination | data-plane API/DLP, read/export actions | backups, approved migrations |
| **DNS anomaly** | high QNAME novelty / NXDOMAIN rate | CoreDNS/NodeLocal, app retries | search-domain amplification |
| **Proxy bypass** | direct external flow skipping required PEP | routes, proxy access log, CNI | approved private access exceptions |
| **Cloud account misuse** | approved API, wrong tenant/resource | IAM, data operations, org allowlist | approved partner transfers |
| **Policy drift** | firewall/network policy changed outside IaC | control-plane audit, GitOps diff | emergency changes with tickets |
| **VPN credential misuse** | anomalous session + resource access | device posture, MFA, EDR | NAT/proxy geolocation noise |
| **TLS downgrade/legacy protocol** | TLS metadata deviating from baseline | endpoint configs, approved exceptions | legacy integrations |
| **DDoS/traffic exhaustion** | sudden flow/packet/connection spikes | interface metrics, LB/WAF, errors | flash crowds, load tests |
| **Sensitive DNS exfil hypothesis** | long unique QNAMEs + abnormal process | approved resolver, data access | domain verification/telemetry |
| **Unauthorized cloud admin endpoint** | metadata/service control API call | workload identity, host process | managed agent/SDK behavior |

### 26.1. Prioritize Detections by Consequence

A single query to a new domain from a **critical payroll database** may warrant investigation ahead of thousands of DNS queries from a test environment. Severity should weigh **asset sensitivity, policy violation, confidence, potential impact, and actual outcome**, not raw event count alone.

### 26.2. Do Not Turn ATT&CK into an Evidence-Free Checklist

**MITRE ATT&CK** helps categorize behaviors across tactics/techniques such as Discovery, Lateral Movement, Command and Control, or Exfiltration. An ATT&CK mapping on a rule is only a **detection hypothesis**, not proof the technique occurred. Use only verified IDs/versions from authoritative documentation in production deployments.

## 27. Sample Queries Against the Normalized Schema: Selecting the Right Data to Investigate

The SQL examples below query a **hypothetical table** `network_events` following the event contract in section 21. They are **academic read queries**, not universal syntax for every SIEM. Field types and time functions may require adaptation for Splunk SPL, Kusto/KQL, Elastic ES|QL, SQL data lakes, ClickHouse, or other platforms.

### 27.1. Count Blocked Connections to Management Ports

```sql
-- Run SELECT only on authorized SIEM/lab datasets.
SELECT
    source_system,
    src_ip,
    dst_port,
    COUNT(*) AS denied_records,
    COUNT(DISTINCT dst_ip) AS distinct_targets
FROM network_events
WHERE event_type = 'network_flow'
  AND normalized_action = 'deny_at_observation_point'
  AND dst_port IN (22, 3389, 445)
  AND event_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
GROUP BY source_system, src_ip, dst_port
ORDER BY distinct_targets DESC, denied_records DESC;
```

**Note:** a source IP might belong to NAT/proxy, a deny could be a packet retry, and destinations might reside in non-sensitive zones. **Identity mapping, destination role, and policy context** are needed to produce actionable alerts.

### 27.2. First-Seen Destinations per Service

```sql
-- Compare current window against historical window by source role.
SELECT DISTINCT
    cur.workload_id,
    cur.dst_ip,
    cur.dst_port,
    cur.protocol
FROM network_events AS cur
WHERE cur.event_type = 'network_flow'
  AND cur.event_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND cur.event_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
  AND cur.workload_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM network_events AS hist
    WHERE hist.event_type = 'network_flow'
      AND hist.workload_id = cur.workload_id
      AND hist.dst_ip = cur.dst_ip
      AND hist.dst_port = cur.dst_port
      AND hist.protocol = cur.protocol
      AND hist.event_time_utc >= TIMESTAMP '2026-10-28 00:00:00'
      AND hist.event_time_utc <  TIMESTAMP '2026-11-28 00:00:00'
  );
```

**Limitations:** CDN/VPC endpoint IPs rotate, newly deployed workloads lack history, and historical logs may be sampled. Cross-check **DNS hostnames, provider ownership, application releases, and approved destination contracts**.

### 27.3. Top Bytes by Observation Point

```sql
-- bytes_total may combine both directions; do not label it exfiltrated bytes.
SELECT
    source_system,
    observation_point,
    workload_id,
    dst_ip,
    SUM(COALESCE(bytes_total, 0)) AS observed_bytes,
    COUNT(*) AS flow_records
FROM network_events
WHERE event_type = 'network_flow'
  AND event_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND event_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
GROUP BY source_system, observation_point, workload_id, dst_ip
ORDER BY observed_bytes DESC;
```

Do not sum rows across **different observation points** to estimate a single physical byte total. Nor should `bytes_total` be treated as uploaded file bytes.

### 27.4. Check Parser Completeness

```sql
SELECT
    source_system,
    schema_version,
    COUNT(*) AS total_events,
    SUM(CASE WHEN event_time_utc IS NULL THEN 1 ELSE 0 END)
      AS missing_event_time,
    SUM(CASE WHEN src_ip IS NULL THEN 1 ELSE 0 END)
      AS missing_source_ip,
    SUM(CASE WHEN normalized_action IS NULL THEN 1 ELSE 0 END)
      AS missing_normalized_action
FROM network_events
WHERE ingest_time_utc >= TIMESTAMP '2026-11-28 00:00:00'
  AND ingest_time_utc <  TIMESTAMP '2026-11-29 00:00:00'
GROUP BY source_system, schema_version;
```

Not **every event type** requires `src_ip` or `action`; measure completeness against the **source event contract and event type**. This general query helps surface drift early, rather than treating every null as an error.

### 27.5. Preserve Query Provenance

Record **query version, parser version, time window, source/filters, sampling, and output reference** in the case, because replays or late-arriving events can change query results over time.

## 28. Example Rule Logic: Detecting Horizontal Scans Without Treating Every Scan as an Attack

One source connecting to many hosts on the same management port within a short interval may indicate a **horizontal scan**.

```yaml
# Academic detection contract, NOT directly runnable Sigma/KQL/SPL.
rule_id: NET-HORIZONTAL-PORT-ACCESS-001
entity: source_workload_or_verified_user_session
input: normalized_firewall_flow_events
window: 5m
condition:
  destination_ports: [22, 3389, 445]
  distinct_destination_host_count_gte: 12
  only_unapproved_source_roles: true
  consider_allow_and_deny_separately: true
expected_enrichment:
  - source_identity_confidence
  - destination_asset_sensitivity
  - approved_scanner_inventory
  - active_change_window
alert_fields:
  - observed_destinations
  - raw_event_refs
  - rule_version
  - evidence_gaps
```

This is an **illustrative learning rule**, not a universal threshold; 12 hosts/5 minutes might be too low for a legitimate scanner or too high for a small fleet of hosts. Thresholds must be calibrated against **asset baselines and test cases**.

### 28.1. Distinct Target IP Differs from Distinct Service/Asset

A load balancer or Service VIP can represent many backends; one hostname can map to multiple IPs. Counting each backend IP as an independent target can generate noise. **Asset identity/role** enrichment produces cleaner signals.

### 28.2. Allow and Deny Mean Different Things

- **Many denies:** may reflect failed access attempts, a scanner, or config retries.
- **Many allows:** the source has network reachability, but **target auth/endpoint outcomes** are needed to know whether service access succeeded.

### 28.3. Do Not Disable All Scanner Alerts Permanently

Scanner allowlists should carry **owner, IP/asset identity, approved schedule, scope, and expiry**, rather than muting all events from a CIDR forever. A compromised scanner host can still originate malicious traffic outside its authorized scope.

## 29. Multi-Event Correlation: VPN -> Firewall -> Target Login

A complete case can be assembled from:

```mermaid
sequenceDiagram
    participant V as VPN / IdP
    participant F as Firewall
    participant T as Target server
    participant S as SIEM
    V->>S: Session ID, user, assigned IP, start/end
    F->>S: Flow src VPN IP -> management port
    T->>S: Authentication success/failure, account, host
    S->>S: Time-aware session + flow + host correlation
    S-->>S: Alert with provenance and uncertainty
```

### 29.1. Attributing the True Source

A VPN pool IP can be **reassigned**. The SIEM must match a session whose **interval covers the flow `event_time`**, accounting for clock skew and actual tunnel IP/NAT translations.

### 29.2. Verifying the Outcome

A firewall `ALLOW` only grants network reachability; **target authentication logs** show whether login succeeded or failed within observable log scope. Even a successful login does not prove the user **read unauthorized data**; determining impact still requires application/OS audit logs.

### 29.3. Preventing User-Supplied Source Spoofing

If a proxy or application forwards `X-Forwarded-For` or `X-User`, trust that field only when a **trusted proxy chain authenticates upstream, client-supplied headers are stripped/overwritten, and integrity is protected**. Never replace verified VPN/IdP sessions with self-asserted HTTP headers.

## 30. Correlating Security Events with Application and Data-Plane Logs

A SIEM seeing only network flows can spot **anomalous paths**, yet often cannot see **business actions**. Investigations need:

```text
Identity:
  user or workload authenticated?

Network:
  which path and policy was used?

Application:
  which API route/action was invoked?

Data:
  which object/tenant/resource was read or written?

Outcome:
  allowed, denied, partially completed or timed out?
```

### 30.1. Request IDs and Distributed Traces

If the API gateway/application generates trusted **`request_id`/`trace_id`** values and propagates them downstream, network/security signals can be linked to **business outcomes**. However, **client-supplied IDs** must never be treated as proof of identity; an attacker can set arbitrary values.

### 30.2. Differences Between Failure Types

| Observed Signal | Possible Cause | What to Inspect |
|---|---|---|
| TCP `ECONNREFUSED` | no listener or active rejection | target app/runtime/firewall |
| TCP timeout | packet loss/filtering/routing/service issue | CNI/firewall/flow/SYN retransmits |
| TLS handshake failure | identity/protocol/certificate mismatch | client/server TLS logs |
| HTTP 401 | authentication missing/invalid | identity/session logs |
| HTTP 403 | authorization or application policy denial | app policy/business owner |
| HTTP 500 | server error | traces/app logs |
| Firewall `DROP` | blocked at one policy point | policy rule, alternate paths |
| IDS alert | pattern/hypothesis triggered | endpoint/target evidence |

Do not label every failure a "network attack" or every `ACCEPT` "successful access."

## 31. Investigating Anomalous Egress, Data Exfiltration, and C2 from a SIEM

**Outbound anomalies** may include:

- Unusual surges in data volume or outbound connection counts.
- A service contacting a **new domain/account/tenant** outside its dependency contract.
- Periodic small connections outside the baseline.
- Long DNS QNAMEs / high unique-string ratios or DNS requests to unfamiliar resolvers.
- Pods/VMs/CI runners calling SaaS/storage APIs outside intended purposes.
- Sensitive workloads sending traffic to **unapproved proxies or direct IPs**.

### 31.1. Do Not Conclude Exfiltration from Bytes Alone

A flow record may aggregate **bidirectional bytes**, retries, protocol overhead, downloads, or rollups. Confirming actual data movement and authorization requires **application/API logs, object storage writes, SaaS export audits, DLP evidence, or destination-side observations**.

### 31.2. C2 Signals That Often Cause False Positives

Periodic callbacks can originate from **metrics, certificate checks, health probes, polling, telemetry agents, or message queues**. Correlate process origin, binary/image version, approved vendors, threat intelligence freshness, and destination ownership.

### 31.3. Same Cloud API Domain, Wrong Tenant

A resource in a private VPC can reach an **approved cloud storage API** via a private endpoint while writing to an account outside the organization if IAM/resource controls permit it. Flow and hostname data alone cannot detect this; resource-specific data-plane audits are required.

### 31.4. Detection Prioritization

Assign severity according to **asset criticality, confirmed policy violation, corroborating signals, data classification, observed impact, and confidence**, rather than IP-reputation hit counts alone.

## 32. Case Study 1: SMB IDS Alert from a VPN User

### 32.1. Context

Within a brief window:

```text
VPN login: contractor-test, pool IP 10.200.12.8
Firewall: 10.200.12.8 -> 10.50.7.9:445, ALLOW
IDS: alert about SMB pattern
Target Windows: authentication failure for a user principal
```

All values are illustrative for a lab environment.

### 32.2. Evidence-Based Triage

1. Match **VPN session start/end**, user, device, and assigned IP.
2. Check NAT/routing to see if the source IP changed before reaching the firewall/IDS.
3. Join IDS **`flow ID + time + src/dst`** with the firewall event; do not join on IP alone.
4. Inspect `signature_id/revision` and whether the engine action was **alert or block**.
5. Read target authentication/SMB audit logs to determine whether access succeeded or failed.
6. Verify the contractor's authorized server access under policy.
7. Review endpoint/EDR telemetry or approved vulnerability scan schedules if the source remains suspicious.

### 32.3. Evidence-Bounded Conclusion

If target logs only show login failures, you can confirm **attempted unauthorized access** under policy; **do not claim files were stolen** without file access/data audit evidence. If a subsequent successful login is found, expand both the timeline and investigation scope.

### 32.4. Detection Improvement

Add correlation across **verified VPN session -> management-port flow -> target login outcome**, store the rule version, and maintain authorized scanner exemptions with expiration dates.

## 33. Case Study 2: Spike in DNS NXDOMAIN Responses After Deployment

### 33.1. Context

A Java application in Kubernetes emits a surge of DNS queries, many returning `NXDOMAIN`. NDR raises a suspected DNS tunneling alert while application latency climbs.

### 33.2. Hypotheses

**H1:** the workload is compromised and using DNS queries to exfiltrate unauthorized data.

**H2:** `ndots`, search domains, or client retries amplify queries when resolving external hosts; an upstream timeout or regression in a new SDK triggers a retry storm.

### 33.3. Verification

- Compare deployment/image changes, process tree, and DNS client libraries.
- Inspect **Pod resolver configuration, CoreDNS/NodeLocal forwarding, query names, RCODEs, and intervals**.
- Verify whether the query source is a **Pod UID** or an aggregated IP from a node-local cache.
- Check for direct DoH/DoT/custom resolver flows if policy mandates monitoring.
- Check whether correlated **data-source reads and transfer outcomes** exist.
- Avoid logging full raw sensitive QNAMEs broadly without clear authorization and purpose.

### 33.4. Illustrative Outcome

A recent SDK change triggered a retry storm across search suffixes; no real evidence of exfiltration existed. Remediate **resolver settings, retry/backoff logic, logging noise, and detection baselines**, while retaining detectors for unknown processes and unapproved domains.

## 34. Case Study 3: HTTPS Traffic to a Legitimate SaaS Provider but Wrong Tenant

### 34.1. Context

A backup job on a Production VM uses a private endpoint to call a storage API. The firewall permits TCP/443; the SIEM observes a high-volume new flow targeting the same cloud provider.

### 34.2. Additional Telemetry the SIEM Needs

- API/data-plane audit: **principal, operation, account/bucket/object, result**.
- Workload identity/service role and secrets access logs.
- Approved destination inventory and data classification.
- Change history for job configuration and CI/deployments.
- Proxy/DLP audit logs where visible and authorized.

### 34.3. Two Possibilities

**Allowed business transfer:** the job writes to an approved corporate backup account under a valid ticket/schedule with expected object actions.

**Policy violation:** the job writes to an unapproved account due to config drift, credential misuse, or compromise. **Do not automatically equate a policy violation with malware**; determine the actor and root cause.

### 34.4. Post-Investigation Defenses

Restrict egress to exact endpoints, bind IAM/endpoint/resource policies to approved accounts, govern job configuration, audit upload actions, and run regression tests for wrong-tenant scenarios.

## 35. Case Study 4: Surge in Firewall Denies — DDoS or Network Fault?

### 35.1. Context

One night, the SIEM records a sharp spike in firewall denies on TCP/443 alongside IDS alerts for high connection rates. Simultaneously, the service experiences elevated HTTP 5xx errors.

### 35.2. Hypotheses

- **External volumetric/connection exhaustion:** many external sources targeting the same edge/virtual IP.
- **Application retry storm:** legitimate clients retrying aggressively due to a backend or DNS outage.
- **Bad deployment:** misconfigured health-check URL/port, load balancer change, or certificate update.
- **NetworkPolicy/firewall policy change:** a newly deployed rule blocking legitimate traffic.
- **Authorized load/performance test:** scheduled synthetic traffic missing from an allowlist.

### 35.3. Evidence to Correlate

1. **Interface/host/LB metrics:** packets per second, connection counts, resource saturation.
2. **Firewall action/rule changes:** did the denies start with a new policy version?
3. **Source distribution:** distinct IPs/ASNs/regions—without assuming geography proves an attack.
4. **Application SLOs:** error rate, response latency, dependency health.
5. **IDS/NDR:** alert types, engine version, sampling, and actual blocked flows.
6. **Change calendar:** deployments, DR drills, load tests, certificate rotations.
7. **Data-plane outcomes:** assess real user impact.

### 35.4. Illustrative Outcome

If evidence shows an unsynchronized load balancer health-check path change, the firewall denies may represent a **configuration incident**, not a DDoS. If traffic arrives from broad anomalous sources causing exhaustion, engage **DDoS protection, edge mitigation, and application owners**.

**Key takeaway:** traffic volume and alert counts alone do not prove intent; a SIEM shines when linking security telemetry with **configuration changes and application SLOs**.

## 36. Investigation Runbook: From SIEM Alert to Evidence-Backed Case

### Step 1 — Receive the Alert and Verify Source Reliability

- Record **alert ID, rule version, timestamp, query window, source system, and observation point**.
- Check pipeline health: source heartbeat, parser errors, sampling, queue age, and late events.
- Confirm whether this is a **real network event** or a parser/field-mapping artifact.

### Step 2 — Verify Event Semantics

- `ALLOW` at which firewall? Is `DROP` per-packet or per-connection?
- Was the IDS passive-alerting or inline-blocking?
- Are flow bytes bidirectional totals or `bytes_out`?
- Is the timestamp event time, flow start/end, or SIEM ingest time?
- Are there duplicates across multiple sensors or replays?

### Step 3 — Attribute Source and Destination

- Source: VPN/IdP user/device/session, Pod UID, VM NIC, host/process, workload identity.
- Destination: asset role, historical DNS, SaaS/cloud account, policy classification.
- NAT: pre/post tuples, ports, gateway, session ID, and overlapping intervals.
- Label explicitly as **observed, inferred, or unresolved**.

### Step 4 — Reconstruct the Timeline

```text
identity sign-in / workload startup
    ↓
DNS or service discovery
    ↓
network connect / firewall decision
    ↓
IDS/NDR alert or proxy request
    ↓
TLS/app authentication
    ↓
application/resource action
    ↓
data-plane result / DLP verdict
```

This diagram shows **potentially relevant steps**; not every request follows a simple linear order due to caches, multiplexing, and asynchronous jobs.

### Step 5 — Classify

| Classification | Criteria |
|---|---|
| **Expected behavior** | valid owner, policy, dependency, and outcome |
| **Anomalous but approved** | deviates from baseline with authorization/change evidence |
| **Misconfiguration/outage** | documented policy/DNS/proxy/deployment/telemetry error |
| **Policy violation** | outside permitted paths/actions supported by evidence |
| **Suspected compromise** | multiple consistent signals without final confirmation |
| **Confirmed incident** | sufficient evidence of compromise/unauthorized action and impact per playbook |
| **Insufficient evidence** | missing logs or ambiguous attribution; never reclassify automatically as false positive |

### Step 6 — Choose Containment Proportional to Certainty

- For a **confirmed source process/Pod**, restrict connections or isolate the workload under incident authority.
- For **credential misuse**, revoke tokens/sessions and tighten resource policies.
- For **firewall policy drift**, perform controlled rollback and validate both permitted and denied paths.
- For **DLP/cloud transfers**, halt the specific job/sharing operation and preserve data/evidence.
- For **low-certainty threat alerts**, prioritize time-bounded telemetry expansion and analyst review before applying network-wide blocks.

### Step 7 — Recovery and Case Closure

Verify **business impact, token/revocation propagation, policy enforcement along alternate paths, regression tests, and pipeline coverage**. Closed cases must record **supporting/contradicting evidence, limitations, approver, changes made, and follow-ups**.

## 37. SIEM and SOAR: Automate Only When Evidence and Scope Are Clear

SOAR can assist with:

- Enriching IPs, domains, assets, and identities from inventory.
- Querying VPN sessions, CloudTrail/Entra/IAM, and related logs.
- Creating cases, attaching evidence links, and notifying owners.
- Initiating approval workflows.
- Isolating endpoints, revoking sessions, or blocking a destination **under tested policies**.
- Checking telemetry health automatically or opening tickets when a collector stops reporting.

### 37.1. Control Flow Pattern

```mermaid
flowchart TD
    ALERT["SIEM correlation alert"]
    ENR["Enrich verified entities + evidence"]
    SCORE{"Confidence and impact sufficient?"}
    TICKET["Case + analyst review"]
    APPROVE{"Response approval needed?"}
    ACTION["Scoped action: revoke/quarantine/block"]
    VERIFY["Verify effect + business impact"]
    ROLLBACK["Rollback if policy error"]
    ALERT --> ENR --> SCORE
    SCORE -->|"No/uncertain"| TICKET
    SCORE -->|"High and policy-qualified"| APPROVE
    APPROVE -->|"Approved or preauthorized"| ACTION
    APPROVE -->|"Not approved"| TICKET
    ACTION --> VERIFY
    VERIFY -->|"Unexpected outage"| ROLLBACK
```

### 37.2. High-Risk Automated Actions

- Blocking a **shared SaaS/CDN IP**, disrupting multiple applications.
- Disabling a VPN account based solely on **public NAT IP** attribution.
- Isolating critical DNS, IdP, or monitoring servers.
- Deleting logs, containers, or VMs before preserving forensic evidence.
- Automatically revoking a shared IAM role across an entire workload fleet.

Such actions require commensurate **scope, authorization, rollback, and evidence confidence**. Never wire a `first-seen destination` rule directly to `block 0.0.0.0/0` or automatic user revocation.

### 37.3. Auditing SOAR

Log **playbook version, trigger IDs, verified identity, approver, action API, target resource, result, rollback actions, and timestamps**. A SOAR action is itself a **control-plane event** that must be monitored.

## 38. STRIDE Threat Modeling for the Network Event -> SIEM Pipeline

A SIEM becomes a high-value target because it centralizes network data, identities, detections, and response capabilities.

| STRIDE | Scenario | Impact | Control |
|---|---|---|---|
| **Spoofing** | actor spoofs firewall sender over UDP syslog | fake alerts or misdirection | authenticated collectors, source registry |
| **Spoofing** | untrusted `X-Forwarded-For` used as user identity | false attribution | trusted proxy chain, IdP/VPN sessions |
| **Tampering** | modifying raw events or parser mappings | altered evidence | immutable raw storage, versioned parsers, audits |
| **Tampering** | disabling logging on a firewall/zone | creates blind spots | config drift detection, heartbeats |
| **Repudiation** | no audit trail of who edited SIEM rules | unexplainable disappearance of alerts | least-privilege access, admin audit |
| **Repudiation** | missing time-aware NAT/Pod mappings | inability to prove who accessed a target | time-aware DHCP/NAT/orchestrator events |
| **Information disclosure** | SIEM stores full URLs, cookies, secrets | data leakage via logs | redact/minimize, RBAC, encryption |
| **Information disclosure** | analyst reads DNS/SaaS logs out of scope | privacy violation | purpose-bound access, audit |
| **Denial of Service** | attack traffic floods collector/queue | dropped logs / delayed alerts | buffering, quotas, capacity, health SLIs |
| **Denial of Service** | parser crashes on malformed events | ingestion outage | resilient parsers, isolation, DLQ |
| **Elevation of privilege** | SIEM/SOAR service account holds global firewall admin rights | attacker alters policy via SIEM | scoped credentials, approvals/JIT |
| **Elevation of privilege** | compromised enrichment service overwrites identity | false positive/negative responses | signed evidence, provenance, separation |

### 38.1. Security Metrics for the SIEM Itself

- % of sources using authenticated transport.
- % of raw events with immutable provenance.
- Count of privileged SIEM/SOAR identities and expiry/rotation compliance.
- Policy/detection changes executed through approval gates.
- Log access audit coverage.
- Control-plane drift incidents.
- Authorized penetration tests and supply-chain reviews.

### 38.2. Procedure When SIEM Compromise Is Suspected

Do not treat data from a suspected compromised pipeline as the **sole source of truth**. Cross-verify independently from appliances, cloud APIs, and endpoints, secure raw evidence, and audit permissions for editing parsers, alerts, connector credentials, and retention policies under authorized incident command.

## 39. Privacy, Retention, and Limiting Data Sent into a SIEM

Network logs can carry **IP addresses, domain names, user IDs, URL paths/queries, upload metadata, cloud resource names, business data, and occasionally secrets**. Centralizing them increases investigative power while concentrating exposure risk.

### 39.1. Data Minimization

- Collect only **fields genuinely needed for use cases**.
- Do not store **Authorization headers, cookies, passwords, private keys, or full packet payloads** by default.
- Redact token-like query parameters and sensitive fields before indexing broadly.
- Capture PCAP or full DNS query logs only within an **approved scope and timeframe**.
- Restrict analyst access by role and purpose, auditing reads.
- Respect source data classifications and legal/regional residency constraints.

### 39.2. Retention Has No Single Universal Number

Retention policies should reflect **detection lookback, investigation needs, contractual/legal mandates, data sensitivity, cost, and privacy**. A tiered model can use:

| Tier | Purpose | Considerations |
|---|---|---|
| Hot searchable | near-real-time alerting/triage | high query cost; tightly controlled access |
| Warm/cold | retrospective incident review | slower retrieval; evidence integrity |
| Aggregated metrics | long-term trends/KPIs | loses event-level detail |
| Case evidence vault | subset preserved for active cases | chain of custody / legal hold where applicable |

**Never set infinite retention by default** simply because "a SIEM is a security system." Define deletion/retention controls alongside dedicated protections for valid legal holds.

### 39.3. Hashing Alone Does Not Solve Privacy

Hashed IPs or user IDs can still be **re-identified** via context or dictionary attacks. When pseudonymization is needed, govern salts/keys, purpose, access, and expiration; do not treat hashed identifiers as risk-free data.

### 39.4. Role-Based Investigation Access

A network operations engineer may only need flow aggregates; a SOC analyst needs user/session links during active investigations; a privacy/data protection officer carries distinct oversight duties. Not every SIEM dashboard user needs access to raw DNS queries or full URL paths.

## 40. Sizing, Operations, Cost, and Pipeline Availability

### 40.1. Practical Ingestion Estimation

A capacity plan should account for:

```text
events per second (EPS)
  x average raw event size
  x retention and index expansion assumptions
  x burst factor
  x replication and query needs
```

Academic example:

```text
average 5,000 EPS
average raw event size 700 bytes
-> ~3.5 MB/s raw payload before index overhead
```

This is strictly an **illustrative calculation**, omitting framing, compression, replicas, index expansion, indexing CPU, burst spikes, and vendor licensing terms. Do not use it as a procurement budget without empirical measurement.

### 40.2. Avoiding Low-Value Ingestion

Not every firewall `ALLOW` on every interface belongs in the **hot searchable tier** indefinitely. Based on risk and use cases, you can:

- Keep alerts and high-value events in the hot tier.
- Store raw flow logs in cold storage or a data lake with appropriate search access.
- Collect **aggregate metrics** for routine high-volume traffic.
- Apply deliberate sampling with complete metadata.
- Prioritize critical assets, data exports, and admin services.

However, **sampling reduces visibility into rare or low-and-slow activity**, so policies must acknowledge the trade-off and never use sampled data to prove traffic did not occur.

### 40.3. High Availability and Disaster Recovery

- Regional/zone-redundant collectors where needed.
- Queue/buffer durability and defined recovery points.
- Source-side local spooling and automatic reconnect.
- Broker/SIEM indexer capacity scaling.
- Restore/replay drills from raw event archives.
- Credential/certificate rotation and backups.
- Failover that never disables authentication or verification.

### 40.4. Failure Modes Must Be Explicit

If the SIEM slows down or disconnects, should the network dataplane continue, block, or degrade service by design? Most systems should prevent a **logging outage from causing an unintended network outage**, while simultaneously alerting on logging failure and applying compensating controls for critical assets. The choice depends on product behavior and asset sensitivity; never assume one policy fits the entire network.

## 41. Phased Rollout: Do Not Turn On Every Source at Once

### Phase 1 — Use Cases and Inventory

1. Identify **top risks/critical assets**: VPN/admin access, cloud API exports, egress, segmentation, DNS abuse.
2. Build a source inventory detailing owners, coverage, and accessible fields.
3. Estimate volumes/bursts, retention/costs, and privacy obligations.
4. Define detection hypotheses and **required verification evidence**, rather than measuring success by raw log volume.

### Phase 2 — Connect Collectors and Raw Storage

- Select authenticated transports and least-privilege credentials.
- Implement buffering, retries, and invalid-record handling.
- Enable **source heartbeats, parser error tracking, queue delay metrics, and raw retention**.
- Test link loss, duplicate delivery, and recovery/replay.

### Phase 3 — Normalization and Enrichment

- Adopt versioned ECS/OCSF/CIM or an internal contract.
- Build fixtures per firewall, vendor, and source version.
- Separate observed, derived, and enriched fields; never fill unknowns with fabricated defaults.
- Join CMDB/asset roles and time-aware VPN/NAT/DHCP/Pod lifecycle records.
- Review data privacy and SIEM index permissions.

### Phase 4 — Detection and Triage

- Prioritize rules checking **clear policy violations**, followed by behavioral anomalies/baselines.
- Create runbooks and alert schemas with evidence references.
- Review false positives jointly with application, network, and security owners.
- Never promote auto-blocking to Production without **accuracy, impact, and rollback testing**.

### Phase 5 — Expansion and Operations

- Add cloud, region, Kubernetes, and legacy sources based on coverage gaps.
- Retest whenever firmware, parsers, CNI plugins, service meshes, or cloud logging change.
- Measure detection precision, attribution confidence, SIEM availability, and data quality.
- Retire noisy sources/detections after formal review without disabling compliance-mandated feeds.

## 42. SIEM Network Event Integration Acceptance Matrix

| Test Case | Expected Outcome | Evidence |
|---|---|---|
| Firewall allow TCP/443 | canonical action with provenance | raw + parsed + rule ID |
| Firewall deny TCP/22 | accurate deny semantics | rule/version + flow |
| IDS passive alert | not mislabeled as `blocked` | engine mode and action |
| IPS inline block | explicit enforcement point | IPS/log + negative test |
| Suricata EVE JSON | parses alert ID/revision/flow | fixture + field validation |
| Zeek connection UID | links protocol logs on correct sensor | raw uid/time/sensor |
| NetFlow/IPFIX template changes | collector avoids misreading fields | template/version tests |
| sFlow sampling | records sampling semantics | exporter config |
| Syslog RFC5424 | parses structured data/escaping | raw/normalized diff |
| Syslog UDP loss in lab | detects missing source events | sequence/heartbeat test |
| Syslog TLS certificate expired | alerts ingestion outage; no insecure bypass | TLS/collector health |
| HTTPS API credentials rotated | ingestion continues per policy | authentication audit |
| API pagination/rate limit | backfills without data loss or loops | cursor/429 test |
| Broker queue overflow | triggers drop/backpressure alert | buffer metrics |
| Parser malformed event | routed to DLQ + alert; raw preserved | invalid fixture |
| Parser firmware field rename | required-field drop detected | schema regression |
| Duplicate delivery | avoids double-counting incidents/bytes | event ID/offset |
| Historical replay | flagged as replay; no false alert storm | rule/replay metadata |
| Timestamp timezone | valid UTC conversion plus raw timestamp | parser fixture |
| Flow aggregation windows | does not fabricate packet timestamps | source window info |
| Late-arriving cloud logs | detected via event-time lookback window | backfill and query |
| VPN session IP reuse | maps correct historical principal | session interval |
| DHCP lease rollover | avoids attributing old flow to new device | IPAM temporal mapping |
| NAT source-port translation | correlates pre/post tuples | translation record |
| Shared NAT IP | does not infer user from public IP alone | confidence field |
| Pod IP reuse | maps accurate Pod UID/node/time | orchestrator history |
| Service VIP to endpoint | preserves DNAT mapping when present | CNI dataplane |
| NodeLocal DNS cache | accounts for queries bypassing central CoreDNS | per-node path logs |
| DNS query without connection | does not invent synthetic connect event | DNS + flow comparison |
| Proxy CONNECT 200 | does not assume HTTP body visibility | proxy schema |
| Direct proxy bypass | detected via host/CNI/firewall paths | route/flow evidence |
| IPv6 egress | does not drop the second IP family | IPv6 flow fixture |
| QUIC UDP/443 | observed or documented as coverage gap | flow/sensor config |
| Same flow across multiple sensors | avoids double-counting bytes | vantage-point aggregation |
| Approved SaaS, wrong tenant | rule checks account/resource ID | cloud/SaaS data audit |
| Cloud data-plane logging off | surfaces missing coverage | logging inventory |
| IDS + target login correlation | distinguishes attempts from successful auth | target auth audit |
| Authorized vulnerability scan | suppressed with owner and expiry | scanner inventory |
| DNS long labels | triaged without jumping to exfil claim | resolver + process context |
| Policy change outside IaC | detects drift | control-plane audit |
| Source stops sending logs | fires heartbeat alert | pipeline health |
| Required field null spike | fires parse failure alert | completeness metrics |
| SIEM service account over-privileged | flagged by policy review | IAM audit |
| Raw log export evidence | valid hash and provenance | evidence manifest |
| Sensitive token redaction | raw secrets excluded from broad indexes | privacy-safe test |
| Approved response automation | action audited; rollback verified | SOAR record |
| Valid app traffic during failover | security verdict stays accurate | positive/negative tests |

### 42.1. Synthetic Test Events, Never Test Out-of-Scope Assets

```yaml
# Academic test record, not a SIEM vendor configuration.
test_id: SIEM-NETWORK-013-NAT-ATTRIBUTION
environment: authorized-staging
source:
  source_system: lab-firewall
  workload: example-api
  workload_id: example-uid
destination:
  kind: approved-synthetic-collector
expected:
  raw_event_retained: true
  normalized_fields_valid: true
  nat_mapping_time_correct: true
  source_identity_not_inferred_from_public_ip_only: true
  data_classification_respected: true
  no_real_secrets_transmitted: true
evidence:
  - raw_event_ref
  - parser_version
  - nat_translation_ref
  - correlation_query_version
  - resulting_siem_case_ref
result: PENDING
```

### 42.2. Three Evaluation Dimensions

**Positive test:** valid network events are ingested and parsed accurately. **Negative test:** unauthenticated senders, malformed events, or forbidden paths are handled per policy and raise appropriate alerts. **Resilience test:** collector/queue/source outages are detected promptly, and retries/replays do not corrupt data quality.

## 43. KPIs: Measuring Investigative Capability, Not Just Log Volume

| KPI | What to Measure | Common Trap |
|---|---|---|
| **Source coverage** | share of critical paths with appropriate log sources | tools enabled while traffic takes alternate paths |
| **Ingestion freshness** | event -> index latency percentiles | looking solely at EPS |
| **Pipeline drop rate** | lost/skipped/invalid records per source | mistaking dropped logs for reduced threat activity |
| **Parser correctness** | canonical fields match raw fixtures | parser reports "success" with wrong action |
| **Schema drift detection** | time to detect vendor format changes | detections stop matching silently |
| **Identity attribution** | flows matched to verified principals/Pods/VMs | attributing a public NAT IP to a single user |
| **Destination ownership** | account/tenant/resource identified where needed | classifying solely by IP ASN |
| **Detection precision** | verified alerts backed by analyst feedback | counting every triage case as a true positive |
| **Detection recall estimate** | ability to catch labeled test incidents | extrapolating to all real-world incidents |
| **Time to triage** | alert -> initial assessment | closing fast but inaccurately |
| **Time to contain** | confirmation -> scoped enforcement | applying blocks with no real effect |
| **False containment rate** | responses disrupting legitimate traffic | praising auto-blocking uncritically |
| **Evidence completeness** | raw/provenance/identity/impact included in cases | saving only an alert screenshot |
| **Retention compliance** | sufficient for investigations without exceeding policy | assuming infinite retention is best |
| **Collector/source security** | authenticated transports and key rotation | assuming a SIEM protects itself automatically |
| **SIEM change audit coverage** | parser/rule/pipeline edits logged | attacker modifying/disabling rules undetected |

### 43.1. KPIs Can Conflict

Increasing sampling cuts cost yet narrows coverage. Extending retention aids historical hunting yet expands privacy exposure. Fast auto-blocking lowers containment time yet risks false containment outages. SIEM programs should balance **security effectiveness, availability, investigative confidence, privacy, and cost**.

## 44. Common Misconceptions

1. **"Sending logs to a SIEM means the whole network is monitored."** Coverage still depends on sources and sensor placement.
2. **"One IDS alert proves an attacker exploited the target."** Target outcomes and host evidence are needed.
3. **"One IPS drop proves the attacker has no other path."** Alternate paths may exist.
4. **"A firewall ALLOW proves an API call succeeded."** It is a single-point verdict, not an application outcome.
5. **"Flow bytes equal stolen data volume."** Direction, payload share, and sampling may be unclear.
6. **"More logs always make a better SIEM."** Noise, duplicates, and cost can surge.
7. **"NetFlow/IPFIX contains every packet and user."** Flow metadata is neither PCAP nor IAM.
8. **"sFlow sampling guarantees seeing every small flow."** Sampling can miss short flows.
9. **"Zeek `conn.log` is equivalent to raw packet capture."** Logs operate at a different semantic scope.
10. **"Syslog UDP is a guaranteed delivery channel."** Packets can drop silently.
11. **"TCP/TLS syslog is always exactly-once."** Senders, queues, and retries still create gaps or duplicates.
12. **"Using an HTTPS API removes the need for credential rotation."** API secrets and IAM roles still require lifecycle management.
13. **"All logs share simple syntax, so basic regex parsers suffice."** Structured data, escaping, and versions vary.
14. **"Renaming fields achieves OCSF/ECS compliance."** Class, types, enums, and versions must match.
15. **"Parser SUCCESS proves every field is correct."** Required-field drift requires regression tests.
16. **"Unparseable events can be discarded."** Raw events must be preserved/quarantined under control.
17. **"A public NAT IP is a user identity."** Time-bounded session/translation mapping is required.
18. **"A Pod's current IP owns yesterday's event."** Pod IPs are reused.
19. **"Same 5-tuple means same HTTP request."** Keepalive, multiplexing, and QUIC alter semantics.
20. **"Summing bytes across sensors gives total exfiltration."** This easily double-counts the same flow.
21. **"A DNS query proves the client connected to the returned IP."** Caches, prefetches, and alternate resolvers intervene.
22. **"Current reverse DNS proves an old flow's hostname."** Historical context is required.
23. **"SNI is always readable and always identifies the SaaS tenant."** ECH and multi-tenant cloud services break that assumption.
24. **"HTTP CONNECT 200 proves upload contents."** The tunnel can remain end-to-end encrypted.
25. **"UDP/443 traffic is always malware."** HTTP/3/QUIC is widespread legitimate traffic.
26. **"High DNS NXDOMAIN counts always mean exfiltration."** Search lists, `ndots`, and retries often explain it.
27. **"Periodic callbacks are always C2."** Monitoring tools and agents also poll and heartbeat.
28. **"A bad-reputation IP proves a service is compromised."** Threat intel contains stale or shared IPs.
29. **"An allowed SaaS domain means the right tenant."** API/resource logs are needed.
30. **"Having a Kubernetes NetworkPolicy guarantees traffic is blocked."** Enforcement depends on CNI behavior and effective policy.
31. **"A central firewall sees all east-west traffic."** Same-node and private paths can bypass it.
32. **"SIEM ingest timestamp is when the event happened."** Queues and aggregation windows introduce delay.
33. **"Absence of events proves traffic never occurred."** Sampling and logging gaps exist.
34. **"High deny counts mean the system is under attack."** Retries or misconfigurations often trigger floods.
35. **"The SOC can auto-block solely from an anomaly score."** Risks outages and false attribution.
36. **"Logging full tokens helps forensics."** It turns the SIEM into a dangerous secret store.
37. **"Every SOC analyst needs access to raw DNS/URL logs."** Purpose limitation, RBAC, and privacy apply.
38. **"Keeping raw logs forever is always safest."** Violates privacy, cost, and legal principles.
39. **"Attackers cannot tamper with SIEM detection rules."** The control plane must be protected and audited.
40. **"Closing a case due to missing logs means false positive."** The accurate finding is insufficient evidence.
41. **"Alert volume KPIs measure program effectiveness."** Precision, coverage, and impact matter instead.
42. **"One detection rule can be copied unchanged across all networks."** Asset roles and baselines differ.

## 45. Self-Check Questions and Hands-On Exercises

**Question 1.** How do network monitoring, IDS/IPS, NDR, SIEM, SOAR, and observability differ in the questions they answer and their data sources?

**Question 2.** Sketch the pipeline from firewall syslog and Suricata EVE JSON to raw storage, parser, enrichment, detection, and case management.

**Question 3.** Why does a firewall `ACCEPT` fail to confirm an API call or successful data exfiltration?

**Question 4.** Compare Syslog UDP, Syslog TCP/TLS, HTTPS APIs, event brokers, and cloud-native exports across reliability and security.

**Question 5.** If a collector loses connectivity for 10 minutes, how can logs be recovered? What differs between a UDP source and a cursor-based cloud API?

**Question 6.** Distinguish NetFlow, IPFIX, and sFlow. Why is `bytes_total` insufficient to calculate exfiltrated payload size?

**Question 7.** Which fields should be retained when ingesting a Suricata alert, and how do you distinguish alert-only mode from an actual IPS block?

**Question 8.** Do a Zeek `uid`, a firewall session ID, and an application request ID serve the same purpose? What limits arise when joining them?

**Question 9.** Why can using a current `Pod IP` to trace an old flow cause misattribution?

**Question 10.** List the sources required to map a public NAT flow back to the right workload or principal over time.

**Question 11.** Which tests do ECS, OCSF, CIM, and internal canonical schemas require to preserve field semantics?

**Question 12.** If a parser stops extracting `action` after a firmware update, which SIEM health alerts should fire?

**Question 13.** Why do DNS queries, SNI, and reverse DNS fail on their own to confirm the correct SaaS tenant?

**Question 14.** A Java service speaks HTTP/3. What does a sensor inspecting only TCP/443 miss, and which additional sources are needed?

**Question 15.** A VPN user has a flow to SMB, an IDS alert, and a target login failure. What conclusion is justified, and what remains unproven?

**Question 16.** A flow originates from a shared public IP with no NAT logs available. Which conclusions would overreach?

**Question 17.** Why can a cloud storage API write to an unapproved account escape detection if you only watch firewall flow logs?

**Question 18.** Distinguish event time, ingest time, flow aggregation windows, replay time, and clock skew.

**Question 19.** Which evidence/provenance metadata must be preserved when re-running historical queries after a parser fix?

**Question 20.** Why can auto-blocking a shared CDN IP on a "first-seen destination" rule cause an outage?

**Exercise A — Source inventory:** list 12 network/security log sources across firewalls, VPN, IDS, DNS, proxy, cloud, and Kubernetes; document coverage, owner, fields, and blind spots.

**Exercise B — Event normalization:** create 20 synthetic events (allow, deny, Suricata alert, Zeek conn/DNS, VPN login, cloud API operations). Design mappings into the section 21 schema, keeping `null` for unknown fields.

**Exercise C — Syslog fixtures:** using synthetic syslog records, test RFC5424 headers/structured-data, malformed inputs, IPv6, escaped delimiters, and version changes. Verify raw events stay intact.

**Exercise D — Collector reliability:** simulate disconnects, full queues, and replays in a lab; measure dropped events, ingest latency, and duplicate handling without impacting the network dataplane.

**Exercise E — NAT attribution:** model three VPN users/Pods sharing a public NAT IP with translated source ports and reassigned IPs; test temporal joins and insufficient-evidence scenarios.

**Exercise F — Correlation:** write a pseudo-rule for "non-admin VPN principal attempting access to multiple admin servers" requiring target login audit logs before concluding success.

**Exercise G — SQL:** run the `SELECT` queries from section 27 on simulated data; explain at least three sources of false positives.

**Exercise H — Cloud tenant:** a backup job uses an approved storage hostname but writes to the wrong bucket. Build a detection combining network logs, IAM/data-plane audits, and an approved resource inventory.

**Exercise I — DNS telemetry:** design tests comparing CoreDNS vs. NodeLocal cache, cached vs. uncached lookups, NXDOMAIN retries, and DoH paths without exposing raw internal hostnames out of scope.

**Exercise J — SOAR:** build a playbook for a high-confidence policy violation incorporating step-up approval, scoped blocking, evidence capture, and rollback validation.

**Exercise K — Privacy:** design field redaction, analyst roles, retention tiers, and legal-hold workflows for DNS, proxy, and VPN logs.

**Exercise L — SIEM security:** apply STRIDE across collector -> broker -> raw store -> SIEM -> SOAR; focus on sender spoofing, parser tampering, and credential over-privilege.

**Exercise M — Coverage validation:** choose 20 rows from the section 42 matrix and record expected vs. actual outcomes, source IDs, query evidence, parser versions, alert outputs, and false-positive reasoning.

## 46. Summary

**Integrating network events into a SIEM** is far more than shipping logs from firewalls, IDS/IPS, DNS, or cloud services onto a dashboard. Real value comes from **understanding each sensor's boundaries, delivering events reliably, preserving raw sources, normalizing semantics accurately, resolving identities and resources in time, and correlating sufficient evidence before drawing conclusions**.

An effective architecture spans these layers:

- **Collection** from firewalls, IDS/IPS/NDR, NetFlow/IPFIX, Zeek/Suricata, DNS, proxies, VPN/NAC, WAFs, cloud networking, Kubernetes/CNI, and identity/data-plane audits.
- **Transport and storage** via authenticated syslog/HTTPS/APIs/agents/queues with buffering, replay, dead-letter handling, raw evidence retention, and retention controls.
- **Normalization** using versioned schemas, separating observed/derived/enriched tiers, recording actions/bytes/timestamps per source semantics, and preserving uncertainty when fields are missing.
- **Correlation** across NAT/VPN/DHCP/Pod UID/process, DNS/proxy/TLS, and IAM/SaaS resource IDs using time windows and provenance.
- **Detection and response** built on policy-based rules, anomaly baselines, case evidence, test matrices, and scoped/approved/reversible SOAR actions.
- **Sustainable operations** through health SLIs, detection QA, verified log coverage, privacy enforcement, access controls, capacity planning, and security of the SIEM itself.

A mature SIEM program answers: **where did the network event truly happen, by which principal, accessing which resource, what does existing evidence prove, where does uncertainty remain, and which response reduces risk without disrupting legitimate services?** That explainability and verifiability turn network telemetry into **operational network defense capability**.

**References for Further Reading:** NIST SP 800-92 (*Guide to Computer Security Log Management*); NIST SP 800-61 (*Incident Response guidance*); NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-41 (*Guidelines on Firewalls and Firewall Policy*); MITRE ATT&CK (*Discovery*, *Lateral Movement*, *Command and Control*, *Exfiltration*); RFC 5424 (*The Syslog Protocol*), RFC 5425 (*Transport Layer Security Transport Mapping for Syslog*), RFC 3164 (legacy syslog), RFC 7011 and related RFCs (*IPFIX*), RFC 8446 (*TLS 1.3*); Suricata EVE JSON documentation, Zeek logging documentation, NetFlow/IPFIX/sFlow specifications; OpenTelemetry logs semantic conventions; versioned OCSF/ECS/Splunk CIM documentation; AWS *VPC Flow Logs*, *CloudTrail*, *Network Firewall*, *Route 53 Resolver query logs*; Google Cloud *VPC Flow Logs*, *Cloud NAT*, *Cloud Audit Logs*; Microsoft Azure *Virtual Network Flow Logs*, *Azure Firewall*, and *Azure Activity Logs*; Kubernetes *NetworkPolicy*, *Audit*, *Service/EndpointSlice*, CoreDNS/NodeLocal DNSCache, and CNI logging documentation; OWASP *Logging Cheat Sheet*, privacy/data protection guidance, and platform-specific SIEM/SOAR documentation.
