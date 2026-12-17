# Distinguishing Flow-Log Data from Packet Captures and Their Observation Limits

## Learning Objectives

In the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module, engineers frequently receive tickets such as: "The app's database connection times out; cloud flow logs show `ACCEPT`, so why isn't TCP working?" or "There is no flow-log line for the source machine's IP—does that mean packets never left?" Meanwhile, a client-side packet capture may show TCP SYN leaving with no SYN-ACK returning. Treating different evidence types as interchangeable leads investigators to misblame firewalls, routing, DNS, TCP, TLS, or HTTP.

This lesson explains how to **distinguish flow-log data from packet captures (PCAPs) and understand each source's observation limits**, then correlate them with cloud route tables, firewall rules, load balancers, NAT, endpoint health, and application logs to isolate faults. The goal is controlled measurement—**never changing cloud configuration by guesswork**.

After this lesson, you will be able to:

1. Explain how a **flow log records/groups flow observations at a provider-defined collection point**, unlike a PCAP's per-packet capture.
2. Correctly read 5-tuples, interfaces/vNICs, protocols, packet/byte counts, actions/verdicts, aggregation intervals, timestamps, and delivery/log status.
3. Distinguish **`ACCEPT`/`ALLOW` at one checkpoint** from **a completed TCP handshake, delivery to the server, or HTTP success**.
4. Explain why absent flow-log lines **do not prove zero packets**, given logging scope, sampling, aggregation, filters, drops, and export latency.
5. Interpret a packet capture via TCP SYN/SYN-ACK/ACK, RST, FIN, retransmissions, ICMP, TLS ClientHello, and visible HTTP metadata.
6. Recognize PCAP limitations: **wrong interface/namespace/tap point, collector packet loss, offloads, capture filters, snaplen, NAT, tunneling, and encryption**.
7. Trace a datapath across source VM/vNIC, cloud routers, SG/NSG/firewalls, subnet ACLs, NAT, L4/L7 load balancers, proxies, and backends, marking **pre-/post-translation observation points**.
8. Identify service-level differences across AWS VPC Flow Logs, Azure virtual-network/NSG flow-log generations, and Google Cloud VPC Flow Logs without conflating schemas, sampling, or verdicts.
9. Design an investigation anchored on **UTC timestamps + actual `IP:port` + interface + direction + NAT mapping**, using bounded log queries and authorized short captures.
10. Write reports distinguishing **observed / configured / hypothesis**, explicitly stating what flow logs and PCAPs prove and what remains unknown.

> **Principle:** Flow logs and PCAPs are **complementary evidence types**, not two ways of storing the exact same truth at the same resolution. An `ACCEPT` line is not a TCP ACK; "not seen in PCAP" does not automatically mean packets were dropped on the wire.

## 1. Multiple Observation Points Along One Network Path

Suppose an app on **client-vm** calls `https://api.example.test:443`, passing through NAT or a load balancer to reach **backend-vm**. This path is **illustrative**, not a mandatory topology for every cloud:

~~~text
                       CLOUD CONTROL PLANE
       Route tables / SG-NSG / subnet ACL / firewall policy
        LB target state / NAT mapping / logging configuration
                              |
                              v
                         DATA PLANE
+---------------+    +----------------------+    +-------------------+
| Client VM     |    | Cloud network        |    | Backend VM        |
| app -> TCP    |    | route / ACL / SG     |    | NIC -> TCP -> app |
| 10.0.1.10     |    | NAT / LB / firewall  |    | 10.0.2.20:443     |
+-------+-------+    +----------+-----------+    +---------+---------+
        |                       |                          ^
        | A: host packet tap    | B: flow logs (vNIC/flow)  |
        +---------------------->| C: virtual tap / mirror  |
                                +--------------------------+
                                           D: backend host capture
~~~

There are at least four distinct questions here:

- **A — Client host capture:** Which packets did the source OS emit on the measured interface?
- **B — Cloud flow logs:** Which addresses, ports, protocol, and action did the logging service aggregate/record within its **enabled scope**?
- **C — Network mirror/tap:** Which packets were copied at a supported mirror source over a separate delivery path?
- **D — Backend capture:** Which packets actually appeared on the observed backend interface/namespace?

If A shows SYN while D shows no SYN, the fault could lie in routes, ACLs, firewalls, NAT, LB targets, or the intervening network—**provided you first rule out capturing at the wrong point or collector packet drops**.

### 1.1. Control-Plane Rules Are Not Packet Evidence

Route tables and security policies reflect **configuration**, not proof of which rule matched a specific packet. Flow logs are **dataplane/logging telemetry** governed by provider semantics, while PCAPs record **sampled packets** at an authorized point. Application logs prove a request reached the app layer, yet may omit full L3/L4 details.

### 1.2. Same Destination IP, Different Datapaths

- Clients may connect to a **load balancer IP**, not directly to a backend IP.
- HTTPS through an **L7 proxy** can create **two independent TCP connections**—client→proxy and proxy→backend.
- NAT can rewrite **source IP/source port or destination IP/destination port**.
- Traffic between instances can traverse **same-subnet, cross-subnet, peering, transit gateways, private endpoints, or NAT**.
- A dual-stack app may select IPv6 instead of IPv4, causing IPv4-only queries to miss the real flow.

Never assume a single 5-tuple holds across the entire diagram when NAT, proxies, or load balancers are present.

## 2. What Do Flow Logs Actually Record?

Cloud **flow logs** are typically telemetry derived from IP traffic observed on a resource/scope (such as a VPC/VNet, subnet, NIC/vNIC, or specific service). Instead of storing every packet, providers often **aggregate packets sharing a key over a time window** into records containing byte/packet counters, source/destination, protocol, direction, action, and metadata.

### 2.1. Key Fields

| Logical field | Meaning | Interpretation caution |
| --- | --- | --- |
| Source/destination IP | IPs visible at the **logging point** | May be pre-/post-NAT or LB |
| Source/destination port | L4 ports of the flow | Ephemeral source ports vary per connection |
| Protocol | TCP=6, UDP=17, ICMP... when provider uses IP numbers | Does not identify HTTP/2 or TLS |
| Network interface ID | vNIC/ENI/NIC attached to the record | Does not represent the whole path |
| Direction | Ingress/egress if provided by schema | Defined relative to interface/resource |
| Packet/byte count | Volume recorded in window | May be sampled, aggregated, or one-sided |
| Start/end time | Window/first-last per logging system | **Not exact send times of individual packets** |
| Action/verdict | ACCEPT, REJECT, ALLOW, DENY per provider | Policy scope and enforcement point differ |
| Logging status | OK, NODATA, SKIPDATA, or equivalent if present | Watch for skipped records |
| Connection state/flags | May exist in some providers/schemas | Does not replace a TCP state-machine trace |
| Metadata | VPC/subnet/VM/region, labels | Can slow ingestion; not packet payload |

One cloud calls it "VPC Flow Logs," another "virtual network flow logs," "NSG flow logs," or uses another schema. **Never project an AWS field meaning onto Azure/GCP** without verifying the logging version and config.

### 2.2. One Record Represents Multiple Packets

~~~text
Illustrative flow record:
  interface = nic-client
  source    = 10.0.1.10:51520
  dest      = 10.0.2.20:443
  protocol  = TCP
  packets   = 8
  bytes     = 630
  start/end = a 60-second window
  verdict   = ACCEPT
~~~

This record **does not specify** whether packet 1 was SYN or a retransmission, whether packet 8 was FIN or RST, packet ordering, or whether TLS succeeded. Nor does it mean **all 8 packets reached the backend**—check interface, direction, and provider semantics.

### 2.3. Flow Logs Are Not Application Session Logs

A single TCP connection can carry hundreds of HTTP requests, HTTP/2 streams, or gRPC calls. A flow-log record typically **lacks URLs, HTTP statuses, TLS SNI, gRPC methods, or request IDs**. Multiple records can span one connection across aggregation windows; conversely, one record can combine packets across a window. Never treat log row count as HTTP request count.

## 3. What Does a Packet Capture (PCAP) Record?

A **packet capture (PCAP)** records frames/packets copied from an interface, virtual tap, host stack, or mirror source at a **specific measurement point**. When complete and lossless, analysts can inspect:

- Per-packet timestamps and captured/original lengths.
- Layer 2 Ethernet/VLAN (where L2 is captured), IP addresses, and TTL/hop limits.
- TCP source/dest ports, SYN/ACK/FIN/RST flags, sequence/ack numbers, and window/options.
- TCP retransmissions, duplicate ACKs, and out-of-order packets **as seen at the capture point**—not always real network loss.
- UDP datagrams, ICMP/ICMPv6 errors, fragmentation, or IPv6 extension headers when present.
- TLS ClientHello/SNI/ALPN where visible; subsequent TLS records are encrypted.
- Plaintext HTTP/1.1 or HTTP/2 cleartext when authorized and unencrypted; for HTTPS, **HTTP payloads are unreadable** without authorized decryption keys.

### 3.1. Ideal TCP Handshake Example

~~~text
T0 client 10.0.1.10:51520 -> api 10.0.2.20:443  SYN
T1 api    10.0.2.20:443   -> client :51520      SYN,ACK
T2 client 10.0.1.10:51520 -> api :443           ACK
T3 client TLS ClientHello --> api
T4 api TLS handshake continues --> client
T5 encrypted application records...
~~~

If a client capture sees repeated SYNs with no SYN-ACK, the accurate conclusion is: **"At the client capture point, during the capture window, no returning SYN-ACK was observed."** That does not say **where** packets were lost. Correlate backend/route/firewall evidence and check capture health.

### 3.2. PCAP May Not Reflect "Packets on the Wire"

Captures on a Linux host may sit before or after offloads, NAT, bridges, `veth` pairs, or tunnel decapsulation. **TSO/GSO/GRO/LRO/checksum offload** can make segment sizes or checksums differ from the physical wire. A "TCP checksum incorrect" warning in a host capture often means the NIC hasn't computed checksums yet at that tap point—**not a corrupted packet**.

### 3.3. Snaplen, Filters, and Collector Drops

- **BPF filters** can miss target packets if NAT rewrites the 5-tuple.
- Small **snaplen** captures only packet headers, truncating H2/TLS details.
- **Capture buffers** can overflow, dropping packets from the PCAP.
- **Mirror delivery paths** can lose copies while production traffic still passes cleanly.
- **Timestamps** rely on host/collector clocks and may skew relative to cloud logs.

Hence **a PCAP is a point-in-time local sample**, not absolute truth for all interfaces and timestamps.

## 4. Comparing Flow Logs and PCAPs: Ask the Right Question

| Criterion | Cloud flow log | PCAP / packet capture |
| --- | --- | --- |
| Unit | Flow record/aggregation | Individual captured packet |
| Timing | Window start/end and delivery lag | Packet timestamp at capture point |
| 5-tuple | Usually present; may change across NAT | In headers if captured |
| TCP SYN/RST/ACK sequence | Usually omitted; some schemas have aggregate `tcp-flags` | Exact flags/sequences per captured packet |
| TCP handshake proof | Not proven by ACCEPT/counts alone | Can observe SYN/SYN-ACK/ACK at capture point |
| L3/L4 verdict | May include policy action | Sees packets/responses; doesn't name cloud rules |
| Payload/TLS | Usually none | Raw bytes, though TLS/QUIC remain encrypted |
| Sampling/aggregation | May sample/aggregate per provider | May drop/truncate/filter/offload |
| Monitoring breadth | Suits broad multi-NIC/multi-flow visibility | Deep inspection at one or few points |
| Resource impact | Ingest/storage/query costs | CPU/memory/disk/mirror bandwidth |
| Retention | Per log system and policy | Per PCAP storage/privacy policy |
| False negatives | Disabled scope, sampling, lag, excluded traffic | Wrong interface/namespace/filter, collector drops |
| Strong question | "Which flows were logged, with what action, on which NIC?" | "Which packets appeared, in what order/timing/flags?" |
| Weak question | "Did SYN-ACK reach the client socket?" | "Which cloud firewall rule matched in control plane?" |

**Combined usage:** Flow logs help **narrow scope, interface, direction, timestamp, and candidate tuples**. PCAPs verify **packet ordering and state** at the measurement point. Route/ACL/LB/application logs explain the cause.

## 5. Reading an AWS Flow Log Example Without Over-Interpreting

A common **AWS VPC Flow Logs** format includes `version account-id interface-id srcaddr dstaddr srcport dstport protocol packets bytes start end action log-status`. **Hypothetical** example:

~~~text
2 123456789012 eni-0abc0123456789abc 10.0.1.10 10.0.2.20 51520 443 6 8 630 1796619000 1796619060 ACCEPT OK
~~~

Column breakdown:

| Column | Example value | Accurate interpretation |
|---|---|---|
| version | `2` | Record format |
| account-id | `123456789012` | Hypothetical account |
| interface-id | `eni-0abc...` | ENI attached to record |
| srcaddr/dstaddr | `10.0.1.10` → `10.0.2.20` | Addresses observed per schema |
| srcport/dstport | `51520` → `443` | Port tuple |
| protocol | `6` | TCP |
| packets/bytes | `8` / `630` | Counts in record, not 8 requests |
| start/end | Epoch seconds | Log interval/timestamps, not per-packet times |
| action | `ACCEPT` | Classified accepted per AWS VPC Flow Logs semantics |
| log-status | `OK` | Record status |

**What you can say:** the logging service recorded an entry for that tuple on that interface with `action=ACCEPT` during that window.

**What you cannot say yet:** backend received every packet; TCP handshake completed; HTTP returned 200; which process owns port 443; TLS certificate is valid; zero packet loss occurred; or every hop's firewall allows it.

### 5.1. `ACCEPT` Is Not TCP `ACK`

`ACCEPT` in a flow log is a **traffic evaluation/logging state within the log's scope**, distinct from a packet's TCP `ACK` flag. A SYN logged as `ACCEPT` can still receive no SYN-ACK if the server isn't listening, return routing fails, a downstream firewall drops it, LB health fails, or the endpoint is down.

### 5.2. `REJECT` Does Not Always Name the Exact Rule

A `REJECT` record indicates a policy/ACL decision at the provider's observation point. It **does not automatically print the exact rule name or prove which Security Group denied it** unless the log service/schema includes that metadata. Cross-check SGs/NSGs, subnet ACLs, firewall policies, rule order/counters/flow telemetry, and exact direction.

### 5.3. `NODATA`, `SKIPDATA`, and Missing Fields

In AWS-style logs with `log-status`, `NODATA` and `SKIPDATA` have meanings distinct from "traffic denied." `NODATA` means no matching traffic occurred to log under those conditions; `SKIPDATA` means records were omitted due to logging capacity/throttling/internal constraints. Never treat either as `REJECT`. Missing fields may appear as `-`—**never fill them in by guessing**.

### 5.4. Aggregated TCP Flags Do Not Replace a Trace

Some custom flow-log formats include `tcp-flags` or extra attributes. As an **aggregated bitmask** across the window, it cannot show packet-by-packet order of SYN, SYN-ACK, FIN, and RST or reveal RTT. Analyzing TCP retransmissions or handshake timing still requires PCAPs or TCP stack telemetry.

### 5.5. Records May Not Appear Immediately

Cloud flow logging entails **aggregation intervals and delivery/ingestion latency**. Seeing no record a few seconds after a probe does not prove zero traffic. Note log `start`/`end`, delivery delay, destination log group/bucket/project, retention, and query window.

## 6. Sampling and Aggregation: Statistics, Not Packet Traces

Providers and configurations differ in how they log flows. **Sampling**, **aggregation**, and **metadata enrichment** are three distinct concepts:

- **Sampling:** only a subset of flows/packets are logged per service policy; real flows can be absent.
- **Aggregation:** multiple packets of a flow are summarized over a window, discarding per-packet ordering and fine timing.
- **Enrichment:** adds VM/VPC/project/zone/label or endpoint metadata, which may reflect current metadata rather than exact packet-time state if metadata changed.

### 6.1. Do Not Calculate Packet Loss Directly from Two Flow-Log Counters

Suppose source vNIC flow logs report 100 packets while destination vNIC flow logs report 82 packets. **Do not claim 18% network packet loss** because:

1. The two records' time windows may not align cleanly.
2. Ingress/egress scope and post-NAT tuples differ.
3. The provider may sample or aggregate differently across scopes.
4. Retransmissions, ACKs, or extra packets appear on one side.
5. Exporters can skip records; packets may not be counted under identical criteria.
6. TCP segmentation changes across tunneling, fragmentation, offloads, or proxies.
7. A connection through an L7 proxy is actually **two flows**, whose packet counts cannot be compared 1:1.

Measuring packet loss requires matching **units, direction, time range, and post-transformation 5-tuple** from a reliable source; TCP sequence analysis and counters at equivalent points work much better.

### 6.2. One Flow Can Generate Multiple Log Records

A 20-minute TCP connection can produce one record per interval or multiple records per aggregation key/metadata change. Never equate **row count** with connection count; inspect keys, timestamps, direction, connection lifecycle, and provider schema.

### 6.3. An Absent Flow Does Not Mean "No SYN"

Competing explanations include: logging disabled on that scope; traffic on a different NIC; NAT altered the tuple; IPv6 instead of IPv4; wrong direction/filter; capture point downstream of the drop; sampling; delivery lag; `SKIPDATA`; excluded traffic type; or exporter/destination failure. **Only after verifying logging coverage should negative conclusions be considered.**

## 7. Time: Aligning Flow Logs, PCAPs, and Application Logs

Suppose an app errors at `10:00:05.250Z`, the flow-log record spans `start=10:00:00Z`, `end=10:01:00Z`, and PCAP shows SYN at `10:00:05.240Z`.

~~~text
UTC
10:00:00 +---------------- FLOW LOG AGGREGATION WINDOW ---------------+
10:00:05 | PCAP SYN @ client                                        |
10:00:06 | PCAP SYN retransmission                                  |
10:00:10 | App connect timeout                                      |
10:01:00 +----------------------------------------------------------+
10:01:xx ... exporter/delivery/ingestion completes later ...
~~~

The flow-log window covers both the failure and surrounding activity. **Ingestion time** into CloudWatch/Log Analytics/Cloud Logging is not when packets were sent.

### 7.1. Record Four Separate Timestamps

| Timestamp | Source | Purpose |
| --- | --- | --- |
| Request start/end | Application | User symptom, deadline |
| Packet timestamp | PCAP | SYN/SYN-ACK/RST/FIN order at capture point |
| Flow start/end | Flow log record | Window of summarized traffic |
| Log ingestion/delivery | Logging system | Export lag and data availability |

Cloud logs follow provider clocks, host PCAPs can suffer clock drift, and app nodes can drift from NTP. Align on **UTC plus an uncertainty window**, noting estimated skew, and avoid millisecond one-way math between unsynchronized hosts.

### 7.2. An Incident Outside the Query Window Becomes Invisible

Querying only `10:00:05–10:00:10` by **record `start`** misses an aggregated record starting at `10:00:00`. Widen query bounds to cover **aggregation window + delivery lag** per service documentation, and state the queried window limits.

## 8. Vantage Point: Which Segment Does a Cloud Flow Log See?

When reading any record, document the **emitting resource, network interface, direction, and NAT/LB side**:

~~~text
A. Client VM vNIC          10.0.1.10:51520 -> 198.51.100.10:443
         |
B. Cloud NAT/proxy/LB      source/destination may be translated
         |
C. Backend VM vNIC         10.0.3.15:ephemeral -> 10.0.2.20:8443
         |
D. Backend process         server receives socket at :8443
~~~

A flow log at **A** shows destination VIP `198.51.100.10:443`. A flow log at **C** shows a **different tuple** (backend source/destination/port). Both still belong to the same application request.

### 8.1. Same-Subnet vs. Cross-Subnet and WAN

- Local VPC/VNet routing may keep private source/destination IPs.
- Peering/transit/Hub-Spoke can change **route paths**, policies, and logging scopes.
- NAT Gateway/SNAT rewrites source IP/port; DNAT/LB rewrites destination.
- L7 reverse proxies open new backend connections, so **TCP sequence numbers and 4-tuples are discontinuous** across the proxy.
- Private endpoints/PrivateLink/private service access follow provider-specific semantics rather than Internet gateway semantics.

### 8.2. "`ACCEPT` at Source" Describes Only the Source View

Source-side egress policy may allow SYN while **backend ingress policy denies** or no backend listener exists. Source-side `ACCEPT` never guarantees a response. Check at least the **next hop/backend** and client socket logs/captures to distinguish.

### 8.3. Packet Captures Observe Only the Selected Address/Namespace

A guest VM PCAP cannot see packets dropped by the cloud hypervisor **before guest delivery**. Conversely, cloud traffic mirroring at a vNIC copies at a different point than guest `tcpdump`, with differing offload and encapsulation behavior. Always state the **capture point** in your report.

## 9. NAT, Load Balancers, and Proxies: Matching the Right Tuples

Example Internet traffic reaching an app via an L7 LB:

~~~text
Client 203.0.113.14:50220
       |
       | TCP/TLS A to public VIP 198.51.100.10:443
       v
Public L7 load balancer
       |
       | NEW TCP connection B:
       | LB/private source 10.0.3.15:39010 -> Backend 10.0.2.20:8443
       v
Backend application
~~~

**Never link A and B solely by source port, TCP flags, or sequence numbers**: the LB opens a fresh connection with distinct tuples, TCP handshake, and TLS session. Link requests using LB access logs, request/trace IDs, backend logs, and timestamps.

### 9.1. L4 LBs Have No Single Fixed NAT Pattern

An L4 LB may preserve client source IPs on some paths, SNAT on others, or use forwarding/tunneling depending on product, topology, and config. Never assume the backend always sees the client public IP or always sees the LB IP. **Verify source IPs in backend logs/PCAPs and product dataplane docs.**

### 9.2. SNAT Ports Are Valuable Correlation Data

When many clients SNAT behind one public IP across ephemeral ports, the public IP alone cannot isolate a flow. Record **pre-NAT source IP:port**, **post-NAT IP:port**, destination, protocol, UTC time, and **NAT translation logs** if available; never assume a port wasn't reused earlier.

### 9.3. Return Connections and Asymmetric Routing

An outbound flow can log `ACCEPT` and deliver SYN to the server, yet SYN-ACK drops on the **return path** due to route tables, stateful firewalls, stateless subnet ACLs, asymmetric routing, or NAT state. Always map **both directions**.

### 9.4. L3/L4 Pass Differs from L7 Application Success

- L3/L4 allow/accept can occur before the backend TCP handshake finishes.
- L4 TCP handshake can pass while TLS SAN/SNI/certificate fails.
- TLS handshake can pass while HTTP returns 503/504 or gRPC hits deadline from upstream app issues.
- QUIC/HTTP/3 over UDP maintains its own connection/security state, never appearing as TCP SYN/ACK.

**Each evidence source supports conclusions only for the layer it actually observes.**

## 10. AWS, Azure, and Google Cloud: Similar Names, Different Semantics

All three platforms offer flow telemetry and packet-level capture mechanisms, yet **scope, fields, sampling, policy evaluation, and capture placement are not standardized**. Always identify the exact **logging product, schema generation, region, source resource, filters, and enablement timestamp** first.

| Platform | Typical flow telemetry | Packet capture mechanism when supported | Limitations to record |
| --- | --- | --- | --- |
| AWS | **VPC Flow Logs** at VPC, subnet, ENI, or supported scopes | EC2 Traffic Mirroring on supported ENIs/instance types, or guest capture | Interface-scoped, aggregation, lag, certain excluded traffic/metadata fields |
| Azure | **Virtual network flow logs** and legacy **NSG flow logs** formats | Network Watcher packet capture / VM agent and SKU-dependent options | Schemas, directions, and rule semantics vary by log generation; don't run legacy queries on new tables |
| Google Cloud | **VPC Flow Logs** at configured scopes | Packet Mirroring / guest capture where supported | Sampling/aggregation/filters and metadata enrichment affect coverage |

**Table names are conceptual models**, not guarantees every feature exists across all regions, SKUs, machine types, or versions. Cloud logging products evolve, migrate, and retire; verify current provider documentation for your exact deployment.

### 10.1. AWS: Separate ENI-Level Records from End-to-End Paths

In AWS, VPC Flow Logs attach to VPCs/subnets/network interfaces. When a connection crosses multiple ENIs, **records on each ENI are separate observations**, not a unified end-to-end request log. `ACCEPT` and `REJECT` follow AWS flow-logging semantics—never infer backend HTTP responses from them.

Custom formats can include `pkt-srcaddr`, `pkt-dstaddr`, direction, TCP flags, or resource metadata. **Use them only if your deployed log format defines them**, noting that packet-origin fields help when NAT/middleboxes make `srcaddr`/`dstaddr` diverge from app logs.

### 10.2. Azure: Do Not Mix NSG Rule Hits with Packet Captures

Flow logs bound to a virtual network or NSG report direction, allow/deny, and rule/traffic metadata in their own formats. Not every record carries full 5-tuples/bytes/packets grouped like AWS.

When working with older **NSG flow logs**, verify the version and whether rule/field semantics were transformed during ingestion. For **virtual network flow logs**, query the current schema and supported analytics tools; a Kusto query written for the legacy table can **return zero rows because it queried the wrong table**, not because zero traffic occurred.

### 10.3. Google Cloud: Sampling Easily Creates False Negatives

Google Cloud VPC Flow Logs use **sampling and aggregation** per config. An absent flow may simply not have been sampled/ingested or may lie outside logging scope. VM/VPC/region metadata may also be enriched asynchronously. **Never use missing sampled records to prove a TCP SYN never left a VM.**

### 10.4. Packet Mirroring Has Its Own Delivery Path

Mirrored traffic is copied to a collector/target over a separate network path, sometimes wrapped in an overlay. If the mirror collector drops packets, **gaps in the copy do not prove production drops**. Mirroring occurs at the vNIC/hypervisor rather than inside the guest like `tcpdump`, so segment sizes, timestamps, and visible headers can differ.

### 10.5. Keep Evidence Reporting Provider-Neutral

Regardless of provider, minimally record: product/schema version, resources with flow logs enabled, scope/filters, aggregation/sampling, log destination/latency, interface/direction, 5-tuple, NAT translation state, capture point, and health. That prevents mis-translating `ACCEPT`/`REJECT` across vendors.

## 11. `ACCEPT`, `REJECT`, and Policy State: Never Say "It Reached the Target"

A flow-log action is the **logging service's observation of an action at one point/scope**.

~~~text
Client VM vNIC       SG/NSG          Subnet ACL       NAT/LB       Backend SG
    SYN ---- ACCEPT ---> ? ----------> ? ------------> ? ----------> ?
            source log
~~~

With only `ACCEPT` in the source log, the remaining question marks stay **unobserved**. Policies can still enforce independently at vNICs, subnet boundaries, virtual firewalls, LBs, or the guest OS; never assume one record covers everything.

### 11.1. Stateful and Stateless Rules Affect the Reply Direction

In common cloud models:

- **Security Groups / stateful equivalents:** track connections and permit return traffic by state per provider semantics.
- **Subnet network ACLs / stateless equivalents:** can require explicit rules for **both forward and reply directions**, including ephemeral ports.
- **Guest firewalls:** iptables/nftables/Windows Defender Firewall can block packets after cloud policies permit them.
- **Application listeners:** even if every policy allows, port 443 without a listening process returns RST or times out.

Never mechanically project AWS SG/NACL rules onto Azure/GCP; products and evaluation orders differ.

### 11.2. Example of a Blocked Return Direction

~~~text
Client 10.0.1.10:51520 -> Backend 10.0.2.20:443  SYN  (allowed)
Backend 10.0.2.20:443 -> Client 10.0.1.10:51520 SYN,ACK
                                             ^
                  subnet ACL egress/ingress reply lacks ephemeral rule
~~~

Here **request egress may log `ACCEPT`**, yet the client keeps retransmitting SYN because SYN-ACK never arrives. Verify by inspecting flow logs in the backend **reply direction** and capturing on both ends instead of reading only client outbound logs.

### 11.3. `REJECT` Does Not Mean "The Server Actively Refused the Connection"

`REJECT` in a flow log reflects a network policy/logging action. TCP `RST` from a server is a connection-control packet. Both can surface as `Connection refused` or timeout depending on implementation, yet **they are not identical**. Packet traces, rule-level telemetry, and actual listener logs separate them.

### 11.4. `ACCEPT` Does Not Guarantee Symmetric Flows

Forward traffic may exit via Internet/NAT gateway A while replies return via route B due to asymmetric routing. A stateful firewall/NAT on the return path may lack state. Forward `ACCEPT` is not enough; verify reverse routes and conntrack/NAT mappings.

## 12. Low-Impact, Bounded Flow-Log Query Workflow

Before querying, **lock down four parameters**: cloud account/project/subscription, region, logging scope, and **UTC window**. Never scan an entire VPC/VNet across months—it wastes money and buries the target flow.

### 12.1. Provider-Independent Logical Query Pattern

~~~text
INPUT:
  time_window = [2026-12-08T02:10:00Z, 2026-12-08T02:13:00Z]
  source_ip   = 10.0.1.10
  dest_ip     = 10.0.2.20
  dest_port   = 443
  protocol    = TCP(6)
  interface   = verified real NIC-ID, if known

SELECT:
  event_start/event_end, interface, direction,
  srcaddr, dstaddr, srcport, dstport, protocol,
  packets, bytes, action, log_status, metadata

GROUP:
  by interface/direction/time window/tuple,
  preserving srcport and NAT clues needed to match flows
~~~

This is **investigative pseudocode**, not runnable SQL. Pad the time window for provider aggregation/delivery semantics, and check **NAT/public IPs, backend IPs, IPv6, and reply direction** if the initial tuple returns empty.

### 12.2. AWS: Inspecting Flow Log Resources and Interfaces (Read-Only)

~~~bash
# IDs are placeholders; run only in authorized accounts/regions.
aws ec2 describe-flow-logs \
  --flow-log-ids fl-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-network-interfaces \
  --network-interface-ids eni-0123456789abcdef0 \
  --region ap-southeast-1
~~~

These read metadata only—they do not prove packets are flowing. **Never publish credentials, account IDs, or full ENI inventories** in public reports. If you don't know the `flow-log-id`, check cloud inventory or approved scoped queries rather than running broad scans.

### 12.3. AWS CloudWatch Logs Insights: Bounded Query

When Flow Logs go to CloudWatch Logs and are parsed into matching fields, a sample query:

~~~sql
fields @timestamp, interfaceId, srcAddr, dstAddr, srcPort, dstPort,
       protocol, packets, bytes, action, logStatus
| filter srcAddr = "10.20.1.10" and dstAddr = "10.30.2.25"
| filter dstPort = 443 and protocol = 6
| sort @timestamp desc
| limit 100
~~~

**Warning:** Auto-discovered field names and casing depend on log format and integration. If logs sit in raw `@message`, parse them per actual schema before filtering. The CloudWatch query time range is set **in the caller UI/API**, outside this query text. Add the reply direction via a separate query or symmetric `OR` clause, especially when NAT alters the 5-tuple.

### 12.4. Azure: KQL Queries Must Match Actual Tables and Schemas

A **KQL pseudocode** template—replace `FlowLogTable` and column names with your deployed table's actual fields:

~~~kusto
FlowLogTable
| where TimeGenerated between (datetime(2026-12-08T02:09:00Z) .. datetime(2026-12-08T02:14:00Z))
| where SourceIp == "10.0.1.10" and DestinationIp == "10.0.2.20"
| where DestinationPort == 443
| project TimeGenerated, SourceIp, DestinationIp, DestinationPort,
          Direction, Action, Packets, Bytes, InterfaceId
| take 100
~~~

Do not run this verbatim before verifying the table and columns. Azure logs in Storage or Log Analytics have differing schemas, particularly between legacy NSG and modern virtual network flow logs. **Zero rows due to wrong table/fields is not evidence of zero traffic.**

### 12.5. Google Cloud: Remember Sampling and Filters

In Cloud Logging or export sinks, filter by the **exact VPC, subnet, instance/interface identity, direction, timestamp, and source/dest IPs** supported by the active schema. Verify **sampling rate, aggregation interval, metadata fields, exclusion filters, and sink delivery** before interpreting missing records. Never assume a project logs every flow.

### 12.6. Cost, Permissions, and Sensitive Data

Flow-log queries can incur charges by data scanned, ingested, or stored. Bound time ranges, projections, and row limits. Logs expose private IPs, principal/resource metadata, and topology; access only via least-privilege IAM/RBAC, and never paste raw records or credentials into public chats or tickets.

## 13. Capturing Packets on VMs/Instances: Right Command, Right Interface

A packet capture on a Linux VM helps when flow logs show only aggregated activity.

~~~bash
# On the exact authorized VM/NIC. Observe 12 seconds or at most 120 packets.
# Avoid long payloads; avoid -i any by default.
sudo timeout -s INT 12 tcpdump -ni eth0 -nn \
  -c 120 -s 128 \
  'tcp and host 10.0.2.20 and port 443'
~~~

This is active observation requiring privileges and adding CPU overhead; target only authorized lab/incident endpoints. **Never run unbounded full-payload captures** in production. Example IPs/interfaces are illustrative; if a host has multiple interfaces and routes out another NIC, filtering `eth0` returns empty even when packets traversed the other NIC.

### 13.1. TCP Flags Separate Connection Attempts from Established Traffic

~~~bash
# Observe SYN/SYN-ACK/RST/FIN packets with a narrow filter.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn \
  -c 100 -s 96 \
  'tcp and host 10.0.2.20 and port 443 and
   (tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0)'
~~~

This filter **omits pure ACKs and data packets**, so do not use it to judge full TCP handshake completion or throughput. Analyzing sequences, ACKs, or retransmissions requires capturing full TCP headers (still bounded by snaplen/time) at the right vantage.

### 13.2. Check Paths Before Picking an Interface

~~~bash
# Read-only addresses and routes on a Linux VM.
ip -br addr
ip route
ip route get 10.0.2.20

# Active TCP sockets (if any).
ss -tn state established
ss -lnt
~~~

`ip route get` shows the host namespace's routing decision and can differ from apps binding a specific source IP, container netns, policy routing, proxies, or NAT. `ss` shows sockets only in the current namespace; for containers/Kubernetes Pods, host-level `ss`/capture does not automatically see every namespace.

### 13.3. Writing PCAP Files: Only Under Approval

When saving PCAPs for two-sided comparison, `tcpdump -w` typically targets a secured path with strict limits on duration, packet count, size, and retention. PCAPs can expose credentials, PII, and plaintext API payloads; **never attach raw PCAPs to public tickets**. Even encrypted HTTPS leaks IPs, ports, SNI (where unencrypted), timing, and sizes.

### 13.4. Do Not Disable Offloads Just to "Make PCAPs Look Pretty"

Seeing `bad TCP checksum` in an egress capture often reflects checksum offload. Disabling TSO/GRO/LRO/checksum offload is a **performance-impacting configuration change**; never do it in production just to clean up capture warnings when capture placement explains it.

## 14. Mirrored Traffic: Copies Can Drop While Production Packets Pass

Cloud traffic mirroring differs from guest capture:

~~~text
Production packet on source VM vNIC
          |
          +-------> normal production datapath to destination
          |
          +-- copy --> mirror encapsulation/delivery --> collector
                                        |
                                        v
                                  capture PCAP
~~~

If the collector sees SYN without SYN-ACK, competing explanations include:

- SYN-ACK did not traverse the **configured mirror source/interface**.
- Mirror filters/direction excluded return traffic.
- Collector or mirror network dropped, oversubscribed, sampled, or truncated packets.
- Return traffic took a different/asymmetric path due to NAT/LB.
- SYN-ACK truly never reached the mirror point.
- Instance types, configs, or regions lack capture support for that traffic.

Only after verifying **mirror health, traffic direction, filters, collector drops, and packet timestamps** can missing mirrored packets serve as stronger evidence.

### 14.1. Tunneling Changes Packet Format at the Collector

Mirroring may encapsulate packets inside UDP/GRE/other headers. Collector PCAPs contain **outer mirror headers** and **inner original packets**. Filtering only on outer NodeIP vs. inner app IP returns different matches depending on decoding. Document both mirror source and packet decode mode.

### 14.2. Mirror Streams Can Contain Duplicate Packets

A collector receiving copies from multiple sources or mirror sessions can record duplicates that never occurred in production. Never count collector duplicates as client TCP retransmissions without checking sequences, timestamps, and mirror session IDs.

### 14.3. A Mirrored Packet Does Not Prove Backend Delivery

A packet copied from the source ENI to the collector proves **it existed at the mirror source**, not that it passed every firewall/LB/route to the backend. Correlate downstream captures/flow logs and application logs.

## 15. TCP: Combining Aggregated Flow Logs with PCAP Handshakes

Scenario: app reports TCP connect timeout while client flow logs show `ACCEPT`:

~~~text
Flow record:
  src 10.0.1.10:51520 -> dst 10.0.2.20:443
  protocol TCP, packets=4, ACCEPT, time 02:10:00..02:11:00

Client PCAP:
  02:10:05.100 SYN
  02:10:06.120 SYN retransmission
  02:10:08.180 SYN retransmission
  02:10:12.200 SYN retransmission
  no SYN-ACK observed at client capture point
~~~

How to interpret:

1. Flow log confirms **a record was logged at the source interface/scope** for that flow.
2. Client PCAP proves **TCP SYN attempts** and no SYN-ACK seen locally.
3. Together, these two facts still cannot pinpoint whether a **backend firewall** or **CNI/virtual switch** dropped it.
4. Measure **backend ingress** or the firewall/LB path, inspect listeners and return routes, and verify source capture health.
5. If backend capture sees SYN without emitting SYN-ACK, suspect listener/guest firewall/kernel/backlog.
6. If backend capture sees SYN and emits SYN-ACK yet client misses it, suspect **return path/state/firewall/NAT** and check intermediate captures.

### 15.1. A Flow-Log Record May Represent Only ACKs or Data

If a flow-log record shows packet counts without TCP flags, it does not prove a new connection was established during that window. It could be an **already-established connection** or a partial slice of traffic. Never call it a "new successful TCP connect" without client socket/PCAP evidence.

### 15.2. RST After SYN

~~~text
Client -> Backend  SYN
Backend -> Client  RST,ACK
~~~

This signals **active refusal/reset** at transport—either the backend isn't listening on that `IP:port` or a rejecting firewall/middlebox emitted RST. Source flow logs may still show `ACCEPT`. Inspect **RST origin, listener, policy, and captures on both ends**.

### 15.3. Connection Established, Yet TLS Fails

~~~text
SYN, SYN-ACK, ACK  (TCP established)
TLS ClientHello
TLS fatal alert or connection close
~~~

Flow-log `ACCEPT` and PCAP TCP handshake success do not prove HTTPS works. Check TLS SNI, ALPN, ciphers, cert trust, peer identity, and backend logs; never raise TCP timeouts to fix a certificate mismatch.

### 15.4. PCAP Retransmissions Do Not Automatically Prove WAN Loss

Wireshark/`tcpdump` flags retransmissions when an ACK isn't observed at the capture point. Causes include **lost ACKs, sender RTO, duplication, capture collector drops, reordering, or app/kernel behavior**. Avoid blaming a specific link for packet loss from one-sided captures alone.

## 16. UDP/QUIC, ICMP, and PMTU: Where Flow Logs Commonly Mislead

### 16.1. UDP Has No SYN/SYN-ACK

Flow logs for UDP protocol 17 report packets/bytes, yet **there is no TCP handshake**. QUIC/HTTP/3 runs over UDP with user-space/protocol handshakes and retransmissions; QUIC payloads are encrypted, so external PCAPs usually cannot inspect HTTP headers/methods.

If UDP/443 logs `ACCEPT` while HTTP/3 fails, check UDP return traffic, QUIC handshake/versions/connection IDs, congestion/path validation, and application logs—never look for SYN/ACK on UDP.

### 16.2. ICMP Unreachable / Fragmentation Needed Has High Diagnostic Value

An MTU/PMTU black hole lets **small TCP handshakes succeed**, while large TLS handshakes or HTTP payloads hang. Flow logs rarely reveal ICMP details or per-packet sizes/timing; a well-placed PCAP can show:

- ICMP IPv4 Fragmentation Needed or IPv6 Packet Too Big.
- TCP retransmissions once payloads exceed effective PMTU.
- IPv4 DF flags, IP fragmentation, or IPv6 PMTUD/extension header behavior.
- Failures affecting only one direction or payload size.

Never lower MTU subnet-wide or disable ICMP blindly; verify with PCAPs and policies. For IPv6, ICMPv6 Packet Too Big is essential for PMTUD.

### 16.3. TLS ClientHello Can Span Multiple TCP Segments

A TLS connection with large cert chains or ClientHellos can span multiple segments/packets. Flow-log aggregate packet/byte counts will not reveal which segment dropped or which TLS alert fired. When diagnosing MTU-related handshake stalls, capture TCP sequences/packet lengths and ICMP on both sides if feasible.

## 17. When Flow Logs and PCAPs Disagree: Hypothesis Framework

| Flow log | PCAP / app | Reasonable hypotheses | Next discriminating check |
| --- | --- | --- | --- |
| `ACCEPT` at source | Client SYN, no SYN-ACK | Downstream drop, return path, backend not listening, collector drop | Backend ingress capture, listener, reply logs |
| `REJECT` at interface | Client SYN retries | Pre-guest policy deny; or different direction/tuple | Rule/ACL/firewall counters at exact scope |
| No record | Client PCAP sees SYN | Logging disabled, sampled, filtered, lagged, NAT tuple | Coverage/status check, slightly broader time/scope query |
| Bidirectional `ACCEPT` | HTTPS certificate error | TCP path likely OK; TLS trust/SNI wrong | TLS/proxy/app logs and cert |
| `ACCEPT` | Backend app HTTP 503 | Backend or proxy returned app status | HTTP request ID, LB/backend logs |
| `ACCEPT` | Backend sees no HTTP request | Local connect/TLS/proxy error or missing app logs | TCP/TLS traces, LB/proxy logs |
| `NODATA`/`SKIPDATA` | PCAP shows packets | Coverage/status semantics differ | Product status/ingestion/filters |
| Many packets | PCAP shows one packet | Sampling, mirror drop, wrong interface/filter/window, aggregation | Collector health and capture point |
| `ACCEPT` | Immediate RST after SYN | Port closed/reject/middlebox | RST origin, backend listener, guest firewall |
| No IPv4 flow logged | App logs AAAA connection | Client actually used IPv6 | IPv6 routes/sources/logs |
| Allow at NAT/LB scope | Backend sees no traffic | Backend target/routing, LB health, firewall | Backend ENI logs, target metrics |

**Key lesson:** two sources do not truly contradict if **they observe different hops, timestamps, tuples, or abstraction levels**. Align context before calling any sensor broken.

## 18. Eight-Step Diagnostic Workflow from Symptom to Evidence

### Step 1 — Lock Down the Symptom and Actual Flow

Record hostname/URL, protocol (TCP/UDP, HTTP/1.1/H2/H3), source app/VM/container, source `IP:port`, destination `IP:port`, verbatim error, and UTC timestamp. Find the **socket's actual remote IP** from app/proxy/logs: DNS may return multiple A/AAAA records, or clients may traverse proxies/LBs.

**Good question:** "Did TCP SYN from `client-vm` NIC `10.0.1.10:51520` to backend `10.0.2.20:443` arrive at the backend NIC at 02:10 UTC?" Contrast with "Is the cloud network broken?"

### Step 2 — Map Routes and Tuple Transformations

Trace source vNIC → subnet route table → SG/NSG/ACL → NAT/firewall/transit → LB/proxy → destination vNIC → guest firewall/app. Mark direction and every **SNAT/DNAT/L7 termination** point. If exact translation points are unknown, mark "unverified."

### Step 3 — Verify Logging Scope and Quality

Before trusting `ACCEPT`/`REJECT` rows, verify **which resources have flow logs enabled**, log schema/version, accepted/rejected/all filters, sampling/aggregation, status/delivery/retention, log destination, and read permissions. Never interpret missing records if telemetry doesn't cover the flow.

### Step 4 — Query Logs with Adequate Time and Filters

Filter by 5-tuple when known, yet expand properly for **aggregation windows, NAT tuples, IPv6, interfaces/directions, and replies**. Never rely on one direction or raw row counts. Save exact queries and time ranges for reproducibility.

### Step 5 — Check Application and Socket Evidence

On client VMs/containers check `ss`/`Get-NetTCPConnection` where applicable plus TCP/TLS/HTTP logs. On backends check listener address/port, process health, reverse routes, and app access logs. If TCP established yet HTTP returns 503, pivot to proxies/backends rather than chasing ICMP loss.

### Step 6 — Pick Discriminating Capture Points

If source emits SYN and source logs `ACCEPT` yet the backend stays silent, capture at both client and destination in the same window under authorization. Pick the right vNIC/namespace, filter including **post-NAT tuples**, capture both directions, bound duration/packets/snaplen, and record capture drop stats.

### Step 7 — Build a Timeline Across Independent Sources

Align UTC app requests, flow-log intervals, PCAP packet timestamps, LB/proxy logs, and firewall counters. If timestamps diverge, check clock skew and ingestion lag. If packet counts differ, check aggregation, sampling, and NAT before claiming loss.

### Step 8 — Conclude and Propose Controlled Changes

Separate **Observed (O)**: actual records/packets/logs; **Configured (C)**: route/policy/LB state; **Hypothesis (H)**: unverified hop/drop/root cause. Proposed changes require an owner, approval, baseline, canary, and rollback—**never open firewalls, reset NAT, edit routes, or disable encryption just to test**.

## 19. Sixteen Investigation Scenarios with Solutions

### Scenario A — `ACCEPT` at Source, TCP Still Times Out

**Facts:** Source ENI flow log records TCP `10.0.1.10:51520→10.0.2.20:443 ACCEPT`. Client PCAP shows SYN retransmissions and no SYN-ACK.

**Solution:** `ACCEPT` means logging/policy at the source permitted the flow within its scope; **it does not prove the backend received SYN or replied**. Check backend ingress, guest listener/firewall, return routes, ACL/NAT state, and source capture drops. Insufficient evidence to declare "cloud SGs are clear across all hops."

### Scenario B — Backend PCAP Sees SYN, App Logs Show Nothing

**Facts:** Backend NIC capture shows TCP SYN to `10.0.2.20:443`; no HTTP request appears in app logs; source flow log shows `ACCEPT`.

**Solution:** Packets reached the capture point, yet **TCP handshake, TLS, or HTTP parsing may not have completed**. Inspect backend listener, SYN-ACK/RST, guest firewall, and TLS handshake; never assume missing HTTP logs mean packets missed the NIC.

### Scenario C — TCP Handshake Completes, TLS Certificate Error

**Facts:** PCAP shows SYN/SYN-ACK/ACK, TLS ClientHello, and close; bidirectional cloud flow logs show `ACCEPT`; cURL reports hostname mismatch.

**Solution:** TCP established at the measured hop. Suspect **SNI/certificate SAN/chain/trust or backend virtual host**, not faulty flow logs. Never disable TLS verification or add SG rules.

### Scenario D — No Flow Logs, Host Capture Shows SYN

**Facts:** `tcpdump` on `client-vm` captures live SYN; cloud dashboard shows no flow record for that tuple even minutes later.

**Solution:** Check whether log scope covers that NIC, logging filters, sampling, aggregation, export lag, `SKIPDATA`/delivery, NAT, IPv6, and query time window. "No record observed" differs from "no traffic."

### Scenario E — Flow Log Shows `REJECT`, App Team Says Server Is Down

**Facts:** Destination subnet/ENI logs show `REJECT` for the same direction/tuple; backend app sees no requests.

**Solution:** Prioritize policy/logging semantics and SG/NSG/ACL/firewall rules at the **point logging `REJECT`**. Do not alter backend code when matching policy-deny evidence exists; still confirm the exact rule/cause and obtain approval before editing.

### Scenario F — NAT Changes Source IP from Client's IP

**Facts:** Client socket is `10.0.1.10:51520`; backend flow logs show source `10.0.3.15:39010` from NAT/proxy. Investigators searched backend logs for `10.0.1.10` and found nothing.

**Solution:** Correlate **pre-/post-NAT tuples**, NAT translation logs, and UTC times. Behind an L7 proxy, it is a separate connection altogether. Never claim packet loss from searching the wrong source IP.

### Scenario G — LB Routes to a Different Backend Port

**Facts:** Clients call public VIP TCP/443; backend logs show `10.0.2.20:8443`, while backend capture filtering port 443 sees zero packets.

**Solution:** Backend target port differs from the public listener port. Check **LB target group/backend port mapping** and filter captures on `8443`. Never declare zero backend traffic from a wrong-port filter.

### Scenario H — `REJECT`/`ACCEPT` Differ Between Two NICs

**Facts:** Client-side egress logs `ACCEPT`; backend-side ingress logs `REJECT` in the same time range for the matching post-NAT tuple.

**Solution:** The two logs observe **two different policy stages**, with no contradiction. Inspect destination-side SG/ACL/firewall log scope and rules. Confirm direction/NAT to ensure both records belong to the same flow.

### Scenario I — Sampled GCP Flow Logs Miss a Connection

**Facts:** App logs confirm a TCP connection, yet GCP flow queries for that tuple return nothing; logging uses sampling and filters.

**Solution:** Missing sampled records are an **expected possible false negative**, not proof packets didn't traverse. Check sampling rate/scope/aggregation alongside app and PCAP evidence; avoid computing packet-loss rates from sampled records.

### Scenario J — Azure Flow-Log Query Targets the Wrong Table

**Facts:** An operator runs a Kusto query written for legacy NSG flow-log tables against a new Virtual Network flow-log deployment; query returns zero rows.

**Solution:** Verify **actual flow-log type, schema, ingestion table, and column names**. Zero rows may reflect a wrong query, not zero traffic. Never reconfigure NSGs or open inbound just because a legacy query returned nothing.

### Scenario K — PCAP Misses Packets Due to Collector Overload

**Facts:** Mirror collector reports dropped packets and captured only one SYN, while backend app logs show HTTP 200 for the same request ID.

**Solution:** Mirror copies can drop on the delivery/collector path while production flows succeed. Inspect mirror health, BPF filter, snaplen, CPU/memory/bandwidth; never mistake PCAP gaps for WAN packet loss.

### Scenario L — Bad Checksum in Host Capture

**Facts:** `tcpdump` on a client vNIC flags several outbound packets as "incorrect checksum," yet the backend received them and returned HTTP 200.

**Solution:** Suspect NIC/virtual-interface checksum offload—not corrupted packets on the wire. Never disable offloads in production merely to make captures look clean.

### Scenario M — One Request Creates Two TCP Flows Across a Proxy

**Facts:** Client→L7 LB:443 succeeds; LB→backend:8443 times out. Backend flow logs show LB private IP as source, not client public IP.

**Solution:** Those are **two independent TCP connections**. Correlate using LB request/trace IDs, target health, and backend route/ACL/listener—never search backend connections using the client's source port.

### Scenario N — No IPv4 Logs While IPv6 Times Out

**Facts:** Hostname has A and AAAA. Flow queries filter only IPv4 `10.0.2.20`; the app picked the IPv6 address and timed out.

**Solution:** Identify **actual remote IP/address family** from app/TCP sockets, query IPv6 logs, and inspect IPv6 routes/ACLs. Never conclude "no traffic" after checking only one address family.

### Scenario O — HTTP/3/QUIC Uses UDP, Not SYN

**Facts:** Browsers use HTTP/3 QUIC over UDP/443, and protocol 17 logs `ACCEPT`; operator filters PCAP for TCP SYN and finds none.

**Solution:** QUIC does not use TCP SYN/SYN-ACK. Inspect UDP requests/replies, QUIC transport logs/versions/path validation, and TLS-over-QUIC instead of raising TCP timeouts.

### Scenario P — MTU Black Hole After TLS ClientHello

**Facts:** TCP connect succeeds; large TLS packets retransmit and the client times out. Flow logs show `ACCEPT`/bytes both ways without HTTP responses.

**Solution:** Suspect PMTU/fragmentation/blocked ICMP Packet Too Big along the path, though unproven until measured. Capture packet sizes, IPv4 DF/IPv6 PMTUD, ICMP, and tunnel MTU on both sides; never cut VPC-wide MTU or disable PMTUD blindly.

## 20. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — Does `ACCEPT` Mean TCP Connected?

Flow log shows `ACCEPT` for TCP/443, yet client connect times out. Did the handshake complete?

**Answer:** Indeterminate. `ACCEPT` is a logging/policy verdict at one scope, not a TCP ACK; verify SYN/SYN-ACK/ACK via PCAP or socket telemetry.

### Exercise 2 — Packet Counts vs. HTTP Requests

A flow record shows `packets=20`. Does that mean 20 HTTP requests?

**Answer:** No. Counts reflect recorded/aggregated packets; one HTTP request can span multiple packets, and one TCP connection can carry many requests.

### Exercise 3 — `start`/`end` in a Record

A flow record starts at `02:10:00` and ends at `02:11:00`. Did the first packet leave at exactly `02:10:00`?

**Answer:** No. Those are window timestamps per provider semantics, not per-packet timestamps. Use PCAP for packet-level timing.

### Exercise 4 — Is `REJECT` the Same as TCP `RST`?

Flow log records `REJECT`; client PCAP sees `RST`. Are they the same protocol signal?

**Answer:** No. `REJECT` is a cloud logging disposition; TCP `RST` is a packet flag. Verify point, tuple, NAT, direction, and RST origin.

### Exercise 5 — Missing Flow Record

Client PCAP sees SYN, yet cloud queries return no flow record. Is that proof SYN never left the host?

**Answer:** No. Logging may have wrong scope, sampling, filters, delay, `SKIPDATA`, or the query used the wrong tuple/IP family/time.

### Exercise 6 — No SYN-ACK Seen at Client

Client capture shows SYN retransmissions with no SYN-ACK. Does that prove a cloud router dropped it?

**Answer:** Not yet. You need backend ingress/reply evidence, routes/ACLs/NAT mappings, and capture quality verification rather than one-sided data.

### Exercise 7 — Packet Mirror Drops

Mirror collector logs dropped packets while backend app logs show HTTP 200. Can you call mirror loss WAN loss?

**Answer:** No. Mirror delivery/copy capture can drop packets while production traffic passes cleanly; check collector health.

### Exercise 8 — Mismatched Packet Counts

Source record logs 100 packets; destination logs 85. Is packet loss 15%?

**Answer:** Indeterminate. Aggregation windows, sampling, directions, NAT, ACKs/retransmissions, and log coverage are unaligned.

### Exercise 9 — `tcp-flags` Bitmask

A flow record has an aggregated SYN/FIN bitmask. Can you tell which packet came first and whether ACK arrived?

**Answer:** No. Aggregated bitmasks omit packet ordering, RTT, and handshake completion; a packet-level trace is needed.

### Exercise 10 — NAT Changes Source

Client uses `10.0.1.10:51520`; backend sees `10.0.3.15:39010`. How do you correlate the flow?

**Answer:** Use pre-/post-NAT tuples, translation mappings, protocol, timestamps, and proxy/LB/backend logs.

### Exercise 11 — How Many TCP Connections Does an L7 Proxy Create?

Client→LB:443 succeeds; LB→backend:8443 fails. Can you match TCP sequence numbers across the LB?

**Answer:** Usually no. L7 LBs/proxies open two independent connections; correlate using request/trace IDs and timelines.

### Exercise 12 — Packets Blocked Before Guest NIC

Cloud ingress policy drops packets before the VM guest receives them. Must `tcpdump` inside the guest see them?

**Answer:** No. Captures see only traffic reaching the measurement point; use upstream flow policies/telemetry.

### Exercise 13 — Bad Checksum

Host capture flags outbound bad checksums, yet the server returns 200. Does that prove packets were corrupt on the wire?

**Answer:** Not yet. NIC checksum offload creates this artifact; compare at the receiver/another vantage instead of disabling offload casually.

### Exercise 14 — QUIC UDP/443

Browsers use HTTP/3, yet the operator filters TCP SYN and sees nothing. Proof the network is dead?

**Answer:** No. QUIC uses UDP; filter UDP/443, check QUIC/app logs, and inspect return traffic.

### Exercise 15 — HTTPS Certificate Mismatch

PCAP shows a clean TCP handshake, while cURL reports certificate mismatch. Which layer to investigate?

**Answer:** TLS SNI/certificate SAN/chain/trust and endpoint virtual hosts—never alter routing/firewalls.

### Exercise 16 — MTU Black Hole

SYN/SYN-ACK succeed, yet large TLS payloads stall. What to measure?

**Answer:** TCP retransmissions/packet lengths, IPv4 DF, ICMP Fragmentation Needed or IPv6 Packet Too Big, tunnel MTU, and two-sided captures.

### Exercise 17 — Querying Wrong Azure Generation

An old NSG-flow-log query run against a new Virtual Network flow-log schema returns zero rows. Does it prove zero traffic?

**Answer:** No. Confirm exact log type, table, columns, and ingestion pipeline for the deployment.

### Exercise 18 — GCP Sampled Logs

Backend app sees requests, yet sampled VPC Flow Logs miss that flow. Contradiction?

**Answer:** No. Sampling, filters, aggregation, and delivery coverage can omit individual flows.

### Exercise 19 — Source `ACCEPT`, Backend `REJECT`

Source egress logs `ACCEPT`, while backend ingress logs `REJECT` after matching NAT. Logically inconsistent?

**Answer:** No. Two policies at two boundaries can allow at source while denying at destination.

### Exercise 20 — Lowest-Impact Next Step

A colleague wants to open all SG ingress to test because flow logs show `ACCEPT` while the app times out. What should you do first?

**Answer:** Verify the actual 5-tuple, flow scope, backend listener/policies/return path, and run an authorized short capture. Only edit SGs with evidence, approval, canary, and rollback.

## 21. Synthesis Practice: Correlating Three Evidence Layers

Suppose a cloud incident reports:

~~~text
App: client-vm -> api.example.test:443
Source: 10.0.1.10
Configured target backend: 10.0.2.20:443
Client symptom: connect timeout after 7 seconds
Source flow log: ACCEPT for 10.0.1.10:51520 -> 10.0.2.20:443
Client PCAP: SYN 02:10:01Z, retransmissions 02:10:02Z and 02:10:04Z
Backend capture: not yet taken
Backend flow logging: unverified
Route/ACL: policy configured; actual rule match unknown
~~~

### 21.1. Observation and Inference Table

| ID | Type | Fact | What it proves | Not yet proven |
| --- | --- | --- | --- | --- |
| O1 | Application | Timeout after ~7s | Client did not finish connect within budget | Which hop dropped |
| O2 | Flow record | `ACCEPT` on source interface | Logging service logged accepted flow in scope | Backend received SYN |
| O3 | PCAP | SYN and retransmissions at source | TCP connect was attempted at capture point | SYN-ACK absent on all paths |
| C1 | Config | Route to backend subnet exists | Route is configured | Packets forwarded cleanly |
| H1 | Hypothesis | Backend guest firewall blocks | Needs testing | No backend evidence yet |
| H2 | Hypothesis | Wrong return ACL/NAT state | Needs testing | No reply capture yet |

### 21.2. Next Critical Discriminating Check

A **short ingress capture on the exact backend** in the same window alongside a safe TCP probe narrows the cause:

- **No SYN with healthy capture:** investigate routes/NAT/LB/firewalls before the backend, confirming the selected endpoint/backend IP first.
- **SYN present, no SYN-ACK:** check listener, guest firewall, kernel TCP behavior, or egress capture.
- **SYN followed by RST:** inspect RST emitter, port/process, and active rejections.
- **SYN and SYN-ACK leaving backend:** check reply routes, stateful firewalls/NAT, subnet ACLs, and client capture.
- **Full handshake yet app still fails:** verify exact attempt/4-tuple; if that exact flow established, pivot to TLS/HTTP or later-stage timeouts.

**Note:** an empty capture at one point or with a wrong NAT filter cannot prove "the backend never received SYN."

### 21.3. Acceptable Report Example

> "Between 02:10:00–02:10:10 UTC, `client-vm` failed to complete TCP connect to `10.0.2.20:443`. Source-interface flow logs show `ACCEPT` for that 5-tuple; client PCAP shows SYN and retransmissions with no SYN-ACK observed. Evidence confirms the client attempted connection and source logging scope permitted it; **we have not yet proven whether packets reached the backend or which hop dropped them**. Next check is confirming the real backend, taking ingress/reply packet evidence, and reading return policies/routes. No SG/NACL or NAT edits made."

## 22. Flow-Log and Packet-Capture Investigation Report Template

~~~text
Incident ID / owner / observer:
UTC timestamp, failure window, and request ID:
Application, URL/hostname, TCP/UDP, port, verbatim error:
DNS A/AAAA, actual remote IP from socket/app:
Source instance/VM/Pod, PodIP/NIC/source ephemeral port:
Destination VIP/NAT/LB/proxy/backend IP:port:
Forward and reply diagram, routes, and policy boundaries:
Cloud provider, account/project/subscription, and region:
Flow log product/version/schema and logging scope:
Log destination/table, retention, query filter/time window:
Aggregation interval, sampling, status/delivery latency:
Interface ID, direction, action/verdict, packets, bytes:
Flow start/end time and ingestion timestamp:
Pre-/post-NAT 5-tuple, translation logs if any:
Reply-direction flow and resources lacking telemetry:
Capture at guest/vNIC/mirror/collector, exact interface/namespace:
Capture duration, snaplen, BPF filter, tcpdump version:
Capture drop counters, mirror delivery/encapsulation:
TCP SYN/SYN-ACK/ACK/RST/FIN, sequences/timestamps:
TLS/QUIC/HTTP/gRPC outcome, app/LB/backend logs:
Guest firewall, listener, cloud policy/rule evidence:
Clock skew across app, cloud logs, and pcap:
Observed O1/O2/O3, Configured C1/C2, Hypothesis H1/H2:
Next smallest check to falsify H1/H2:
Scope and security/cost impact of logging/capture:
If changing: owner, approval, baseline, canary, rollback:
Conditional conclusion and unverified items:
~~~

### 22.1. Evidence of Absence Requires Reliable Coverage

Saying "no records exist" carries weight only after verifying logging scope, direction, address family, aggregation, sampling, filters, exporter health, delivery, and retention. Saying "no packets exist" carries weight only when capture interface/namespace, filters, duration, and collector health are confirmed. **Never equate sensor absence with network-wide absence.**

## 23. Pre-Measurement and Conclusion Safety Checklist

- [ ] Recorded verbatim symptom, UTC time, application, hostname, and actual 5-tuple.
- [ ] Distinguished DNS A/AAAA from actual socket destination.
- [ ] Identified IPv4/IPv6 and TCP/UDP/QUIC.
- [ ] Mapped source, vNIC, routes, SG/NSG/ACL, NAT, LB, proxy, and backend.
- [ ] Mapped both **forward and reply directions** and translation points.
- [ ] Confirmed product/schema/region and flow-log enablement scope.
- [ ] Checked sampling, aggregation, action filters, exporter status, and latency.
- [ ] Avoided equating `ACCEPT`/`ALLOW` with TCP ACK, TCP established, or HTTP 200.
- [ ] Avoided equating `REJECT` with TCP RST or an exact rule name.
- [ ] Correlated pre-/post-NAT tuples and public/private LB ports.
- [ ] Avoided comparing sequence numbers across two independent L7 proxy connections.
- [ ] Queried both reply direction and wide enough windows for aggregation/delivery.
- [ ] Avoided treating zero rows from wrong tables/filters as zero traffic.
- [ ] Avoided calculating packet loss directly from two unaligned flow-log counters.
- [ ] Picked the exact PCAP interface/namespace/tap point and protocol.
- [ ] Bounded duration, packets, snaplen, and BPF filters; avoided unbounded captures.
- [ ] Checked packet-capture/mirror drops and tunnel encapsulation.
- [ ] Accounted for NIC checksum/segmentation offload when reading captures.
- [ ] Distinguished TCP SYN/SYN-ACK/RST/FIN from TLS/HTTP errors.
- [ ] Checked ICMP/PMTU when small handshakes pass while large payloads fail.
- [ ] Avoided using TCP SYN filters to debug QUIC UDP/443.
- [ ] Avoided blaming network packet drops when the collector/mirror dropped copies.
- [ ] Checked backend listeners, LB target health, and guest firewalls where needed.
- [ ] Protected IP topology, flow logs, PCAP payloads, and credentials.
- [ ] Accounted for logging cost, retention, and capture overhead.
- [ ] Never blindly opened firewall ports, reset NAT/conntrack, or edited routes.
- [ ] Separated **observed/configured/hypothesis** and sensor limits in reports.
- [ ] Ensured any change has an owner, approval, baseline, canary, and rollback.

## 24. Recognizing False Negatives, False Positives, and Conclusion

Sound analysis never expects every source to "say the same sentence": flow logs, PCAPs, cloud policy configs, and application logs operate at **different units, timestamps, and observation points**. Two final examples serve as reminders before drawing firm conclusions.

### 24.1. False Negatives at Each Source

- Flow-log false negative: **logging disabled on backend ENI or filtered to `REJECT` only**.
- PCAP false negative: **capturing `eth0` in the VM while app traffic exits `eth1`**.

Either can lead an investigator to write "zero packets" wrongly. Accurate phrasing is: "no **records/packets observed within the defined scope and window**, given current limits."

### 24.2. False Positive About "TCP Is Healthy"

- Flow log `ACCEPT` + packet counts.
- Client PCAP SYN/SYN-ACK/ACK.
- Proxy log HTTP 503.

**Lesson conclusion:** Flow logs record provider-observed flows by logging scope, aggregation, sampling, time, 5-tuple, and action; they do not prove every packet reached the backend or HTTP succeeded. PCAPs confirm TCP SYN/SYN-ACK/ACK, RST, retransmissions, and timing at the exact capture point, yet missing packets can stem from filters, interfaces, mirroring, or collector drops. Even when a TCP handshake finishes at the measurement point, HTTP 503 can still arise from a proxy or application. Correlate pre-/post-NAT tuples, two-sided flow logs and PCAPs, UTC times, routes/ACLs/LBs, and application logs to isolate faults with proof—never change cloud networking by guesswork.
