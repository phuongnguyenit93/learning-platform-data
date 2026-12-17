# Reading Flow Logs to Determine Whether a Flow Was Recorded as Allowed or Denied

An application VM in the cloud calls a database service over TCP/5432 and repeatedly times out. The route table looks right, and the database security group allows TCP/5432 from the application subnet, yet monitoring shows only **flow log `action=ACCEPT`**. Does that mean the network is definitely clear and the database app is at fault? Not necessarily: an `ACCEPT` record describes a **decision/observation at one specific layer and collection point**, without proving the reply returned, the TCP handshake completed, or the application accepted the connection.

Conversely, if a record shows **REJECT/DENY**, we still cannot name the exact security group, network ACL, firewall, or policy that blocked it without knowing the **log type, action-field semantics, observation point, direction, timestamp, pre-/post-NAT addresses, and matching rules**. A successful HTTP call from another source does not disprove a `REJECT` log on the failing flow.

This lesson belongs to the **Cloud Networking** chapter of the `NETWORK_TROUBLESHOOTING` module. Its purpose is practicing a diagnostic process from symptoms and blast radius through DNS, IP/routing, TCP/UDP, TLS, and HTTP. Learners use **flow logs, read-only network configurations, counters, packet captures, and application logs** to pinpoint anomalies—**never changing routes, security groups, ACLs, firewalls, or NAT by guesswork**.

> **Simulation and Access:** IPs `10.20.1.10`, `10.30.2.25`, `192.0.2.10`, `198.51.100.20`, `203.0.113.50` and name `db.lab.test` are illustrative data, not endpoints to probe. Sample logs and queries in this lesson are educational examples, not captures from live infrastructure. Inspect logs/configs only for accounts, subscriptions, projects, VPCs/VNets, network interfaces, and timeframes you are authorized to access; flow logs can expose topology, internal IPs, and sensitive metadata. Avoid publishing raw logs, modifying policies, or generating test traffic outside authorized scope.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain how **flow logs** differ from **packet captures (PCAPs)**, **firewall rule logs**, **load balancer access logs**, and **application access logs**.
2. Read a record by **timestamp, source/destination, ports, protocol, network interface/attachment, direction, action, and log status** without flipping flow direction.
3. Distinguish **ACCEPT/ALLOW**, **REJECT/DENY**, **NODATA/SKIPDATA**, or **no record** from end-to-end connectivity results.
4. Use the **5-tuple**, timestamp, network, IP family, and direction to match the exact flow without mistaking ephemeral source ports for service ports.
5. Understand the effects of **stateful security groups**, **stateless network ACLs**, firewalls, routes, NAT gateways, load balancers, transit gateways, VPC peering/private endpoints, and return paths.
6. Read common **AWS VPC Flow Logs** fields and recognize differences from **Azure network flow logs** and **Google Cloud VPC Flow Logs / Firewall Rules Logging** without forcing them into one schema.
7. Build a **multi-point evidence table**: client ENI/NIC, NAT/firewall/LB, server ENI/NIC, TCP probes, DNS, TLS/HTTP, and app logs.
8. Write safe, narrowly scoped log queries to isolate the incident flow and avoid drawing conclusions from a single aggregated record.
9. Write reports distinguishing **recorded allowed/denied**, **undetermined**, and **proven blocked at a specific policy**.
10. Propose approved remediation/post-check steps while safeguarding log access and data privacy.

## 2. Which Questions Do Flow Logs Answer?

### 2.1. Nature of a Flow Record

A flow log usually describes network metadata **recorded at a collection point** over a time interval, grouping packets/connections that share attributes. A record may include source/destination IPs, source/destination ports, protocol, timestamps, packet/byte counts, ingress/egress direction, and a decision field like `ACCEPT`/`REJECT` depending on provider.

```text
Client 10.20.1.10:49152                     Server 10.30.2.25:5432
         |                                                 |
         | TCP SYN  -------------------------------------> |
         |                                Cloud policy / dataplane
         | <--------------------------------- SYN-ACK ?    |
         |                                                 |
         +---------- Flow logs at selected interfaces -----+

Flow record != packet timeline != proof of TCP handshake
```

Not every product called "flow log" records **every packet** or stores ALLOW/DENY decisions. Services may **sample**, **aggregate**, **record only certain traffic types**, or log only flows that passed a specific stage. Confirm **log source and schema version** before interpreting fields.

### 2.2. How Flow Logs Differ from Other Evidence Sources

| Source | Best tells you | Does not directly prove |
|---|---|---|
| **Cloud VPC/VNet flow log** | 5-tuple or metadata, direction, volume, action if schema supports | Exact individual SYN/ACK, TLS/HTTP payload, all packets |
| **Firewall / rule decision log** | Matched rule/policy, allow/deny at firewall | That the app replied or another policy didn't drop later |
| **Packet capture** | Packets/flags/timing seen at one point, TCP handshake and retransmissions | Which policy rule blocked if no rule trace exists |
| **Load balancer access/connection log** | Client→frontend, backend target, status/latency per product | Earlier client→LB network path or cloud-wide network state |
| **Proxy/gateway log** | TLS termination, HTTP route/status, upstream failure | Underlying IP hops unless observed |
| **DNS query log** | Queried/returned names, resolver/source per config | That good DNS means TCP is allowed |
| **Application log** | Accepted connection, request ID, auth/DB failures | Packets dropped before reaching server process |
| **Route/policy config** | *Configured* routes/rules | That the rule executed on that exact packet at failure time |

An effective workflow uses flow logs to **narrow down location and direction**, then cross-checks rule/firewall logs, packet captures, or TCP/application logs to prove the cause.

### 2.3. Limitations of "Seeing No Logs"

Seeing no record for TCP/5432 during the target window **does not automatically mean packets never existed**. Logging might not be enabled on that subnet/NIC/VPC, logs may be delayed, events may be sampled, filtered, skipped due to collection capacity, formatted under another schema, shifted in time, routed via another interface, or dropped before the observation point. Therefore, before concluding from absence, verify **logging scope → ingestion status → query filter → sampling/aggregation → capture point**.

## 3. Three Levels of Conclusions When Reading `ACTION`

### 3.1. `ACCEPT`/`ALLOW`: Decision at the Logging Point

An `ACCEPT`/`ALLOW` record, under that exact log type's semantics, usually means the system **permitted the traffic to pass the specific checkpoint being logged**. It **does not guarantee**:

- A valid route to the final destination or a valid return path.
- Completion of the TCP three-way handshake; the server may not be listening or may send RST.
- That the backend received the packet after NAT, LB, transit firewalls, or downstream policies.
- Valid TLS certificate/SNI/cipher or mTLS identity.
- HTTP status 200; HTTP 401/403/404/500 can still happen even when IP flows are allowed.
- That the backend app is free of saturation, timeouts, crashes, or connection limits.

**Well-framed statement:** "Logs at the client ENI recorded flow `10.20.1.10:49152 → 10.30.2.25:5432/TCP` as ACCEPT in window T." Never write "database connection succeeded" without SYN-ACK or application evidence.

### 3.2. `REJECT`/`DENY`: Blocked at Which Layer?

A `REJECT`/`DENY` record on a product supporting actions usually means traffic **was not accepted by that network layer/policy**. However, that field alone **is insufficient** to name a specific security group or NACL, especially when an interface has multiple filters or the provider omits rule IDs in the record.

- If a firewall rule log **records rule ID/priority and action DENY**, you can isolate the specific rule when 5-tuple/time/interface actually match.
- If AWS VPC Flow Logs show `REJECT`, inspect **security groups and network ACLs** (plus related mechanisms per deployment docs) on the interface and timestamp; basic records **do not directly say "rule SG-123 blocked it."**
- If Google Cloud VPC Flow Logs record a flow while a firewall **`DENY`** appears elsewhere, keep **the two log products distinct** rather than treating `action` as one shared schema.
- If flow logs report DENY on the reply direction or a middlebox, the cause may be return-path policy/state rather than the server's inbound rule.

**Well-framed statement:** "Firewall logs at boundary B recorded DENY for this exact flow matching rule R." With only VPC REJECT, write "the flow was recorded as rejected at the observation point; the specific rule is not yet confirmed."

### 3.3. `NODATA`, `SKIPDATA`, and Data Gaps

Some formats, notably AWS VPC Flow Logs, include `log-status` values such as:

| Typical AWS value | General meaning | Reasonable handling |
|---|---|---|
| `OK` | Records generated normally for captured data | Parse 5-tuple/action per schema |
| `NODATA` | No network traffic captured during that window | Do not treat as DENY |
| `SKIPDATA` | Some records were skipped due to system limits/conditions | Treat as **missing observation**, not ACCEPT |
| No lines/logs | Either no traffic or logging/sampling/scope/ingestion issue | Check pipeline and cross-checks |

These status names/fields/meanings are **specific to AWS VPC Flow Logs**; do not project them onto all Azure/GCP logs. When data is missing or heavily sampled, report low confidence and gather another evidence source before changing policies.

## 4. Using the 5-Tuple: Finding the Exact Flow Instead of Matching One IP

### 4.1. A Flow Is Typically Identified By

```text
5-tuple = (source IP, destination IP, source port,
           destination port, IP protocol)

Request example:
  10.20.1.10 : 49152  -> 10.30.2.25 : 5432  TCP

Reverse response example:
  10.30.2.25 : 5432   -> 10.20.1.10 : 49152 TCP
```

A client opening multiple TCP connections uses multiple **ephemeral source ports**; retries can change source ports, source NICs, or destination backends. Searching only `dstaddr=10.30.2.25` can mix traffic from dozens of apps, environments, or protocols.

### 4.2. Ephemeral Source Port Differs from Service Destination Port

In most TCP client→server flows:

- **Source port**: ephemeral port picked by the client OS, e.g., 49152.
- **Destination port**: service listener port, e.g., 5432 for PostgreSQL, 443 for HTTPS.
- Responses reverse the ports: source=5432, destination=49152.
- **NAT** may rewrite source IP and/or source port; **LBs** may open a new backend connection with a different 5-tuple.

Do not filter `srcport=5432` assuming it is a client connection request; mostly that captures **server responses** or special traffic depending on log vantage.

### 4.3. Protocol Is a Number, Not a Service Name

| IP protocol number | Protocol | Filtering note |
|---:|---|---|
| 6 | TCP | Read src/dst ports; TCP flags may exist |
| 17 | UDP | Has ports; no SYN/ACK |
| 1 | ICMPv4 | No true TCP/UDP ports |
| 58 | ICMPv6 | No true TCP/UDP ports |

Log schemas may use other labels/numbers and omit meaningful ports for ICMP. `-`/null ports in AWS samples are not errors by themselves. Do not apply "TCP handshake failed" to UDP/QUIC or ICMP. For IPv6 traffic, filter by the IPv6 family's source/destination addresses; filtering IPv4 addresses misses IPv6 flows.

## 5. Timestamp and Direction: Two Fields That Decide Accuracy

### 5.1. Flow Logs Aggregate Over a Window

Standard AWS VPC Flow Logs report `start` and `end` in **Unix epoch seconds** marking capture window boundaries; they are not exact timestamps of **a single SYN**, and delivery/aggregation incurs lag. Azure and GCP have their own windows, aggregation, and sampling.

```text
App incident: 2026-12-08 10:01:23 +07
UTC:          2026-12-08 03:01:23 Z
Query range:  03:00:00Z .. 03:05:00Z (example with buffer)
Flow record start/end: may span before/after incident moment
Ingestion timestamp: may lag behind event time
```

When correlating logs, record **event time, query timezone, ingestion time, aggregation interval, and clock skew**. A record with `end` later than the request timeout does not prove the connection succeeded throughout that entire window.

### 5.2. Ingress/Egress Must Match the Exact Logging Point

`ingress` on a server NIC means packets **entering the server NIC**; `egress` on a client NIC means packets **leaving the client NIC**. On NAT gateways or firewalls, direction there may not match the application's notion of "Internet upload/download." Traffic directions also flip across LB frontend/backend legs and SNAT/DNAT.

| Vantage | Client→server request | Server→client reply |
|---|---|---|
| Client NIC | Egress | Ingress |
| Server NIC | Ingress | Egress |
| NAT gateway/translated hop | Per product interface/attachment definition | Per definition at exact attachment |
| LB frontend | Client→LB | LB→client |
| LB backend | LB→target (tuple may differ) | Target→LB |

Never glance at `flow-direction=egress` and call it a response; pair **interface ID, source/destination IP, and which app sits on which side**.

## 6. AWS VPC Flow Logs: Reading a Standard Record Column by Column

### 6.1. Version 2 Default Format Record

A typical plaintext record (all values simulated):

```text
2 111122223333 eni-0abc1234 10.20.1.10 10.30.2.25 49152 5432 6 5 320 1765162800 1765162860 ACCEPT OK
```

Fields in the **default VPC Flow Logs format** appear in this order:

```text
version account-id interface-id srcaddr dstaddr srcport dstport
protocol packets bytes start end action log-status
```

| AWS field | Example value | Accurate interpretation |
|---|---|---|
| `version` | `2` | Record format version; custom formats may include different fields |
| `account-id` | `111122223333` | Relevant account; not the application tenant ID |
| `interface-id` | `eni-0abc1234` | Logged ENI; confirm whether it belongs to client, server, or NAT |
| `srcaddr` | `10.20.1.10` | Observed source address per field semantics |
| `dstaddr` | `10.30.2.25` | Observed destination address per field semantics |
| `srcport` | `49152` | Ephemeral TCP source port in this example |
| `dstport` | `5432` | Destination service port |
| `protocol` | `6` | TCP |
| `packets` | `5` | Aggregated packet count in record |
| `bytes` | `320` | Record-level byte count, not HTTP payload size |
| `start`/`end` | Unix epoch seconds | Capture window, not exact TCP SYN timestamp |
| `action` | `ACCEPT` | Traffic recorded as accepted at the AWS capture point |
| `log-status` | `OK` | Record data valid per logging pipeline |

**Never** copy example IPs, ports, or account IDs into queries against live accounts. Note especially that `bytes=320` does not indicate the database ran a query or the TCP handshake succeeded; check DB connection/application logs for query acceptance.

### 6.2. Two Directions Are Two Logical Observations

A DB request and response can produce records on separate ENIs:

```text
Client ENI (egress):
  src=10.20.1.10:49152 -> dst=10.30.2.25:5432, TCP, ACCEPT

Server ENI (ingress):
  src=10.20.1.10:49152 -> dst=10.30.2.25:5432, TCP, ACCEPT

Server ENI (egress, response):
  src=10.30.2.25:5432 -> dst=10.20.1.10:49152, TCP, ACCEPT

Client ENI (ingress, response):
  src=10.30.2.25:5432 -> dst=10.20.1.10:49152, TCP, ACCEPT
```

This is an **expected diagram when logging covers all hops**, not a guarantee AWS emits an exact 1:1 set of four records: flow aggregation, logging scope, capture intervals, NAT/paths, and schemas vary. A single ACCEPT on client egress does not prove server ingress saw SYN or SYN-ACK returned.

### 6.3. Extended Fields Worth Considering in Custom Formats

AWS VPC Flow Logs support additional fields:

| Field | Useful for | Limitations |
|---|---|---|
| `vpc-id`, `subnet-id`, `instance-id` | Identifying ENI resource/owner | An ENI may belong to NAT/LB/appliance rather than an app VM |
| `region`, `az-id` | Identifying region/zone | Identical private IPs can repeat across environments |
| `flow-direction` | Ingress/egress relative to ENI log source | Not an absolute indicator of client request direction |
| `tcp-flags` | Bitmask of TCP flags seen in window | Does not prove ordering or handshake success |
| `pkt-srcaddr`, `pkt-dstaddr` | Packet-level addresses pre-/post-processing on some paths | Do not assume universal "original IP" without checking NAT semantics |
| `traffic-path` | Hints corresponding AWS egress path | Codes follow provider/version semantics |
| `sublocation-type`/`sublocation-id` | Special infrastructure context if applicable | Often empty on standard records |
| `pkt-src-aws-service`/`pkt-dst-aws-service` | Identifies AWS service IP ranges per classification | Does not replace real DNS/SNI/endpoint checks |

**Important:** `-` in a custom field usually means not applicable/no data, not "unknown action" or packet loss. With custom log formats, **verify the exact schema of the log group/table being queried** rather than applying a 14-column default parser.

### 6.4. The `action` Field Lacks the Blocking Rule ID

Default AWS VPC Flow Logs `REJECT` may reflect traffic disallowed by a security group or network ACL (or other non-accepted cases per service semantics). The record does not directly name the **SG rule ID or NACL entry number**. Check **resource mappings, SGs attached to ENI, NACLs bound to subnet, both directions, ports, and rule order** at that time. Never conclude "NACL #120" from `action=REJECT` alone.

## 7. AWS `tcp-flags`: What It Shows and What It Hides

### 7.1. Aggregated TCP Flags Bitmask

Common bit values for TCP flags in AWS fields:

| Flag | Bit value | Suggests when set |
|---|---:|---|
| FIN | 1 | At least one packet with FIN appeared |
| SYN | 2 | At least one packet with SYN |
| RST | 4 | At least one packet with RST |
| PSH | 8 | At least one packet with PSH |
| ACK | 16 | At least one packet with ACK |
| URG | 32 | At least one packet with URG |

For example, `tcp-flags=18` can represent `SYN (2)` combined with `ACK (16)` in the aggregation window. **It does not prove a single ordered `SYN-ACK` or confirm a three-way handshake**: a record can aggregate flags across multiple packets without recording counts per flag. Depending on AWS schema, specific control flags have nuances—consult product docs before writing custom parsers for every bit.

### 7.2. Flags Do Not Replace Two-Sided Verification

```text
Simulated example:
  Flow action = ACCEPT
  TCP flags = 2
  packets = 3
  src = client:49152, dst = server:5432

Consistent with:
  client sent/retransmitted SYN, accepted at ENI log source

NOT YET PROVEN:
  server received SYN
  server sent SYN-ACK
  client received SYN-ACK
  database process accepted socket
```

To diagnose TCP timeouts, check the **reverse reply flow tuple** and/or two-sided `tcpdump`. TCP RST can arise when an app isn't listening, a firewall actively rejects, NAT state is stale, or from LB targets/service policies; logging RST alone does not name the culprit.

### 7.3. UDP Has No SYN—Look for Other Evidence

For UDP DNS/53 or QUIC/443, there is no TCP SYN/ACK handshake. One-way ACCEPT without a reply could mean the server never answered, return-direction policy blocked it, NAT timed out, app behavior, or sampling. Cross-check DNS query/response logs, QUIC/UDP app metrics, firewall/NAT state, and packet captures.

## 8. Stateful Security Groups vs. Stateless Network ACLs

### 8.1. Stateful Security Groups

In standard AWS VPCs, **security groups (SGs)** are stateful: once a connection is allowed by matching inbound/outbound rules, **corresponding response traffic** is normally allowed by connection tracking without needing a separate ingress rule for every ephemeral reply port like a stateless NACL. Still, connection tracking has limits, untracked flows under specific conditions, and dataplane subtleties—never treat "SG is stateful" as a guarantee every reply arrives.

For example, client SG allows outbound TCP/5432 to DB SG, and DB SG allows inbound TCP/5432 from client SG. Return traffic through the SGs is tracked, yet **NACLs, routes, appliance firewalls, or the host OS** can still block it.

### 8.2. Stateless Network ACLs

AWS network ACLs (NACLs) enforce at the subnet boundary with directional, numbered rules; they **do not track TCP state** like SGs. An inbound rule for TCP/5432 into the DB subnet can accept requests while **outbound from the DB subnet to the client's ephemeral destination port** is denied, producing ACCEPT on the request and REJECT on the response.

```text
Client 10.20.1.10:49152 -> DB 10.30.2.25:5432
  request: accepted into DB subnet

DB 10.30.2.25:5432 -> Client 10.20.1.10:49152
  response: denied by subnet egress ACL (per example policy)

Client sees:
  TCP SYN retransmissions / connection timeout
```

**Never open the entire ephemeral range out of habit** without verifying sources, destinations, return ports, existing rules, and policy requirements. A stateless NACL is a strong hypothesis when one direction logs ACCEPT and the reply logs REJECT, yet **explicit rule evidence** is required to name a specific NACL.

### 8.3. Per-Hop Rule Check Table

| Hop | Sample traffic | Security group | NACL |
|---|---|---|---|
| Client outbound | client:49152 → DB:5432 | Client egress policy | Client subnet outbound ACL |
| DB inbound | client:49152 → DB:5432 | DB SG ingress | DB subnet inbound ACL |
| DB outbound reply | DB:5432 → client:49152 | Stateful return path may allow | DB subnet outbound ACL |
| Client inbound reply | DB:5432 → client:49152 | Stateful return path may allow | Client subnet inbound ACL |

If routing traverses a firewall appliance or Transit Gateway, an **intermediate** policy/state table also applies. Inspect ingress/egress on the exact resource and timestamp, since SGs/NACLs may have been modified after the incident.

## 9. NAT Gateways: Original and Translated Tuples Differ

### 9.1. Outbound Internet via SNAT

```text
Private client:
  10.20.1.10:49152 -> 198.51.100.20:443

After NAT gateway public egress:
  203.0.113.50:62001 -> 198.51.100.20:443

Reverse response:
  198.51.100.20:443 -> 203.0.113.50:62001
  NAT maps back to 10.20.1.10:49152
```

This diagram shows a **simulated single SNAT**; addresses/ports vary by NAT config, IP count, provider, and connection state. Searching `srcaddr=10.20.1.10` in logs **after** NAT may yield nothing because IP/port changed. Track **pre- and post-NAT ENIs/attachments**, corresponding fields, or NAT connection translation telemetry.

### 9.2. Four Questions Often Conflated into One

- "Client ENI egress ACCEPT to destination 443" → does not prove the NAT gateway has translation capacity or that the Internet return path works.
- "NAT gateway bytes increased" → does not prove one specific flow succeeded; many clients share NAT.
- "Internet server log shows the NAT's public IP" → does not identify a unique private client without mappings, timestamps, and ports.
- "Destination 443 ACCEPT" → does not prove the TLS handshake or certificate succeeded.

Under high connection counts, check **port allocation/SNAT exhaustion, NAT idle timeouts, connection tables, asymmetric routes, and return packets** rather than blaming every peak-load failure on SG denies.

### 9.3. Private Endpoints, Peering, and Transit

A cloud service FQDN may resolve to a **private endpoint IP** inside the VPC/VNet instead of a public IP. Traffic crossing peering, transit gateways, hybrid VPN/Direct Connect/ExpressRoute, or private links can produce **multiple log points** with distinct policies. An ACCEPT at the source NIC does not guarantee transit appliances or destination VNet policies permit it.

When the same hostname works intermittently, check DNS A/AAAA from the **exact resolver/source** to see whether flows take private or public paths, and lock down route tables, next hops, and interface logs. Never open `0.0.0.0/0` on a security group to "test" a private endpoint that already has a private route.

## 10. Load Balancers and Proxies: Do Not Match the Wrong 5-Tuple

### 10.1. Frontend Differs from Backend Connection

```text
Client 198.51.100.20:53000
   |
   | TCP to LB VIP 203.0.113.50:443
   v
L7 Load Balancer / reverse proxy
   |
   | New TCP (possibly TLS) from LB node/proxy IP:61023
   v
Backend 10.30.2.25:8080
```

Flow logs on the backend ENI may show the **load balancer's IP** as source rather than the original client IP. L4 LBs, transparent appliances, DSR, PROXY protocol, or TLS passthrough handle source IPs differently; verify **LB type, target mode, SNAT/DSR, and TLS termination** before framing hypotheses. Never search backend flow logs for the client's public IP and declare "no request arrived" when the LB rewrote the source.

### 10.2. Correlate Using Request IDs and Timestamps

If the frontend flow is ACCEPT yet the backend returns 502:

1. Check LB listener/frontend source and WAF/firewall decisions.
2. Check LB target registration/health and **backend IP:port** at the failure time.
3. Search backend flow logs by **LB/proxy source IP** and destination backend port.
4. Inspect backend TCP/TLS connection outcome and LB access logs/response flags.
5. Match **request ID/trace ID** or 5-tuple translation mappings/timestamps.

HTTP 502 can stem from backend connection refused/timeout, upstream TLS cert mismatch, wrong port/protocol, or malformed app responses. **Frontend ACCEPT** rules out none of the LB→backend steps.

## 11. Distinguishing Route/Blackhole Issues from Security-Policy Denies

| Situation | Appropriate evidence | What flow logs can show |
|---|---|---|
| Source lacks route to destination CIDR | Route table/invalid next hop | Destination logs may be empty; don't infer deny from missing records |
| ENI egress policy reject | Flow record REJECT on matching ENI | Tie to SG/NACL/host policy rules |
| Transit firewall deny | Firewall logs with action/rule ID | Source VPC logs may still show ACCEPT |
| Asymmetric return path | Request arrives at dest; reply returns elsewhere / dropped by stateful firewall | Needs bidirectional and multi-point logs |
| Destination host not listening | TCP SYN arrives; host returns RST | Flows may show ACCEPT; prove via TCP capture/socket |
| Pod/container app on different port | LB/NIC forwards to wrong targetPort | Flows may show ACCEPT then RST/HTTP 502 |
| TLS verification error | TCP established, TLS alert/verify failed | Flows may show ACCEPT in both directions |
| WAF or HTTP ACL deny | HTTP 403 with rule log | VPC flow still shows ACCEPT |
| DDoS guard/rate limit | Device/policy-specific telemetry | Not every deny surfaces in VPC log actions |

**"Source shows ACCEPT while destination has no log"** is a clue, not final proof of a route drop: destination logging may be disabled, differently sampled, or still ingesting. Verify logging configuration on both sides, matching timestamps, and packet captures/telemetry where available.

## 12. Azure: Reading Virtual Network Flow Logs, NSGs, and Firewall Logs Properly

### 12.1. Do Not Force Every Azure Service into One Schema

In Azure, distinguish **Virtual Network flow logs**, **legacy Network Security Group (NSG) flow logs**, and **Azure Firewall network/application/DNAT logs**. Each has its own capture scope, schema, and rule-identification granularity:

| Azure source | Helpful information | Caution |
|---|---|---|
| Virtual Network flow logs | Flow metadata, resource/VNet, tuples, direction/decision, and volume per version | Read current schema, Storage/Traffic Analytics pipeline, and scope |
| Legacy NSG flow logs | Rule/flow tuple/allow-deny in older format | Subject to deprecation/migration; don't assume new subscriptions support creation |
| Azure Firewall logs | Matched rule, allow/deny action, policy/collection, DNAT/network/application rules | Proves only Azure Firewall's verdict at that hop |
| Connection Monitor / effective routes | Path diagnostics and synthetic probe results | Not a complete packet-level flow log |
| Load balancer/Private Endpoint logs/metrics | Frontend/backend health and targets | Do not replace NIC or application logs |

### 12.2. Attributes to Extract from the Exact Record

| Field group | Record |
|---|---|
| Resource | Subscription, VNet/subnet, NIC/flow-log target, and region |
| Tuple | Source/dest IPs, ports, protocol, pre-/post-NAT if present |
| Direction | Inbound/outbound **relative to logging point** |
| Decision | Allow/deny or equivalent code **if schema supports** |
| Rule/ACL | Rule ID/priority only when directly logged; never guess |
| Time | Event timestamp/window, aggregation/ingestion delay |
| Flow state | Begin/continue/end in some formats; not TCP SYN/ACK |
| Volume | Bytes/packets; account for sampling/aggregation |

In **legacy NSG flow logs version 2**, flow tuples use codes like `I/O` for direction, `A/D` for allow/deny, and `B/C/E` for flow state. Those codes **do not apply across every Virtual Network flow log version**. Always inspect the **exact log source**, version, and tuple decoding spec before writing queries.

### 12.3. Correctly Scoped Interpretation Example

```text
Cloud: Azure; log source: VNet flow log on app VM segment
Observed time: 2026-12-08T03:02:15Z
Src: 10.20.1.10:49152
Dst: 10.30.2.25:5432
Protocol: TCP
Direction: outbound
Decision: allow (per parsed record schema)
Matched rule: unknown / not provided
```

Conclusion: "At the application-side network log point, this TCP flow was recorded as **allow**." **Never** stretch that into "the DB accepted TCP" or "Azure Firewall allowed it," because those are separate checkpoints. If Azure Firewall logs DENY at the next hop, both logs can be **completely accurate**.

### 12.4. Effective NSG Rules, Azure Firewall, and Routing

NSGs have rule priorities and attach to subnets/NICs; Azure Firewall uses separate network/application/DNAT policies and rules. An NSG allow does not substitute for an Azure Firewall allow, nor does an Azure Firewall deny automatically indicate a wrong NSG. Isolate the root cause using **NIC effective security rules/effective routes** and matched firewall rules aligned by 5-tuple/time. Across different subnets, check return paths and private endpoint routing.

Do not open entire subnets or edit both NSGs and firewalls simultaneously before isolating the blocker—doing so adds risk and destroys your comparison baseline.

## 13. Google Cloud: VPC Flow Logs Are Not Firewall Rules Logging

### 13.1. VPC Flow Logs Are Sampled/Aggregated Metadata

Google Cloud VPC Flow Logs capture connection and metadata across project/VPC/source/destination, typically **sampled and aggregated** per configuration. Typical fields per version/pipeline include:

```text
jsonPayload.connection.src_ip
jsonPayload.connection.dest_ip
jsonPayload.connection.src_port
jsonPayload.connection.dest_port
jsonPayload.connection.protocol
jsonPayload.reporter
jsonPayload.bytes_sent / packets_sent
```

**Never assume** Google VPC Flow Logs contain an AWS-style `action=REJECT` field. A sampled flow record shows traffic was observed, whereas **no record does not prove denial**. Verify stream, version, and sampling before parsing.

### 13.2. To Check Firewall `ALLOWED`/`DENIED`, Inspect Firewall Policy Logs

**Google Cloud Firewall Rules Logging**, when enabled on the matching rule, records `jsonPayload.disposition` (`ALLOWED` or `DENIED`) along with rule details and connection metadata. Never inspect a VPC flow record and infer a firewall disposition when the schema lacks that field.

**Simplified pseudo-JSON example, not exact Google Logging schema**:

```json
{
  "source_product": "VPC Flow Logs",
  "connection": {"src_ip": "10.20.1.10", "dest_ip": "10.30.2.25",
                 "src_port": 49152, "dest_port": 5432, "protocol": 6},
  "reporter": "SRC", "bytes_sent": 320
}
```

```json
{
  "source_product": "Firewall Rules Logging",
  "connection": {"src_ip": "10.20.1.10", "dest_ip": "10.30.2.25",
                 "src_port": 49152, "dest_port": 5432, "protocol": 6},
  "disposition": "DENIED",
  "rule_details": {"rule": "deny-db-cross-zone"}
}
```

Only when **flow, timestamp, resource, policy scope, and matched rule** align can you state the rule denied traffic. VPC logs and firewall logs can capture **different phases/points** along the path; seeing one does not guarantee seeing the other.

### 13.3. Sampling and Hierarchical Firewall Policies

A firewall deny log can exist even when VPC Flow Logs captured no sample. Conversely, a source VPC flow can appear while destination firewall logging stays empty because logging wasn't enabled on that rule, another policy matched, or packets took a different path. Google Cloud uses hierarchical policies, VPC rules, Cloud NAT, LBs, hybrid VPN/peering, and distinct routing; inspect **effective rules on the exact project/network/interface**, not just one VM tag.

**Never normalize** "AWS ACCEPT = Google VPC Flow Log record = Azure NSG A" into one generic `allowed` boolean. Always preserve **source product** and decision semantics before normalizing.

## 14. Multi-Cloud Normalization While Preserving Raw Data

Any normalized schema combining multiple clouds **must retain source product and raw action**, rather than flattening everything into "success/fail":

| Common field | Example value | Note |
|---|---|---|
| `provider` / `source_product` | AWS VPC / Azure VNet / GCP Firewall Logging | Never assume identical action meanings |
| `schema_version` | v2, v4, version-defined | Parse per exact source and version |
| `resource_scope` | Account/subscription/project + VPC/VNet + NIC | Private IPs can repeat across environments |
| `observation_point` | Client ENI / server NIC / firewall / LB | Decision belongs to which hop? |
| `event_window_utc` | Event time, start/end, ingestion time | Avoid merging misaligned windows |
| `direction_raw` | ingress/egress, I/O, reporter | Relative to interface/attachment |
| `src_ip:port` / `dst_ip:port` | `10.20.1.10:49152 → 10.30.2.25:5432` | Note pre-/post-NAT |
| `protocol` | TCP=6 / UDP=17 | Note IP family |
| `action_raw` | ACCEPT / REJECT / ALLOWED / DENIED / null | Keep verbatim; never invent missing fields |
| `action_meaning` | Allowed/denied/unknown **at that point** | Not end-to-end status |
| `matched_rule` | Rule ID/priority if logged by product | Empty does not mean no rule applied |
| `quality` | OK/skipped/sampled/delayed | State confidence level |
| `evidence_ref` | Authorized query/record link | Trace back to raw record |

In reports, write "`action_raw=ACCEPT` in AWS VPC Flow Logs on `eni-...`" rather than "network success." Data lakes/SIEMs should preserve raw record references and transformation versions so parsers can be re-evaluated later.

## 15. Missing Logs: Check Coverage, Sampling, and Retention First

### 15.1. Ten Questions About the Data Source

1. Is logging enabled on the exact **VPC/VNet/subnet/NIC, interface, or firewall rule** for that timeframe?
2. Does the collector capture `ACCEPT`, `REJECT`, or `ALL`; are any traffic types filtered out?
3. Did the pipeline to CloudWatch/S3, Azure Storage/Log Analytics, or Cloud Logging suffer permission/quota/delivery failures?
4. What are the aggregation window/sampling rate, and are `SKIPDATA` or telemetry quality warnings present?
5. Does the query filter by event time or ingestion time; UTC or local; what is ingestion lag?
6. Is the parser built for AWS 14-field default or custom/JSON; did the schema version change?
7. Are account/project/subscription, region, VPC, interface, and IP family all exact?
8. Did retention or date/hour partitioning drop logs or shift UTC?
9. Do IAM/RBAC restrictions hide logs from the viewer?
10. Does a **known-good flow** in the same scope/time appear to prove the pipeline is active?

**Absence of `REJECT` records never means all flows are permitted**, especially if logs capture only accepted flows, sample, aggregate, or miss retention. Before interpreting a gap, verify the system **could have observed that exact traffic class**.

### 15.2. Be Careful with Byte Counts and Record Counts

A single flow traversing client ENI, NAT, firewall, and server NIC can be logged at all four points. Sampled/aggregated records also follow specific aggregation rules. Never sum four records of the same flow and claim the app sent 4x the data; never turn "1,000 REJECT records" into "1,000 blocked users" when one client retried rapidly. Report **distinct tuples, unique sources, time windows, provider sampling, and confidence**.

## 16. Investigation Workflow from Timeout to Conclusion

### 16.1. Lock Down the Exact Connection/Request

```text
Symptom:        App cannot connect to DB
Timestamp:      2026-12-08 10:01:23 +07 = 03:01:23Z
Source:         VM/Pod app1, 10.20.1.10
DNS:            db.lab.test -> 10.30.2.25 from client at failure time
5-tuple:        10.20.1.10:49152 -> 10.30.2.25:5432 TCP
Topology:       VPC A -> transit firewall -> VPC B
Control case:   App2 DB TCP works normally at the same time
```

If `srcport=49152` is absent from logs/captures, **do not invent it**; search flows matching source/destination/port/protocol in a narrow window to identify ephemeral ports and attempts. DNS can change between incident and a later `nslookup`; obtain the resolved IP during the incident window.

### 16.2. Map Observation Points and NAT

```text
Client ENI egress
    |
Source subnet ACL / security group
    |
Transit / NAT / cloud firewall
    |
Destination subnet ACL / security group
    |
DB ENI ingress -> DB TCP listener
    |
DB ENI egress -> reverse path -> Client ENI ingress
```

At each hop, record **log product, resource ID, filters, direction, pre-/post-NAT tuples, aggregation, and ingestion delay**. One `ACCEPT` at the client covers only one step, not "zero network issues."

### 16.3. Check Both Request and Reply

```text
Request: 10.20.1.10:49152 -> 10.30.2.25:5432, proto 6
Reply:   10.30.2.25:5432 -> 10.20.1.10:49152, proto 6
```

With NAT, determine the corresponding A′/B′ tuples at each side. Compare **source egress, destination ingress, destination egress reply, and source ingress reply** where log coverage allows:

- Request `REJECT` at a logged boundary: investigate effective rules there.
- Request `ACCEPT` at source, `REJECT` at transit firewall: both are consistent; transit boundary recorded the deny.
- Request `ACCEPT` reaching server, reply `REJECT` at stateless ACL: inspect return ports/direction and matched rule.
- Both request and reply `ACCEPT`, yet TCP times out: check SYN/SYN-ACK/RST via captures, NAT state, OS firewall, listener, and TCP backlog.
- No destination record seen: verify destination logging is enabled and covers the flow before claiming packets were lost mid-path.

### 16.4. Once IP Flows Pass, Pivot Layers

**TCP handshake proven complete:** if TLS fails, inspect SNI/SAN/trust/certs and mTLS peer identity; if HTTP returns 403/502, inspect proxy/WAF/targets/backends and app logs. Flow-log metadata cannot prove HTTP response bodies or DB authentication succeeded.

**TCP incomplete:** capture at exact points and check stateful firewall/NAT logs pre-/post-NAT by 5-tuple. A TCP RST can come from no listener or an active firewall reject; identify its emitter.

### 16.5. Strong Conclusion Phrasing

- **Observed:** "AWS flow record on `eni-X` at `T` shows `action_raw=ACCEPT` for 5-tuple A."
- **Inferred:** "No deny recorded at point X itself; must check transit and server."
- **Limitation:** "Destination logging disabled; missing records do not prove packet loss."
- **Verified:** "Firewall rule R logged DENIED for matching tuple/time; ingress capture shows SYN with no egress SYN; matched policy blocked."
- **Action:** "Owner evaluates least privilege, change/rollback, and post-checks both allowed and denied sources."

## 17. Querying Flow Logs by Exact Fields and Time Window

### 17.1. AWS CloudWatch Logs Insights with Default Plaintext 14-Field Format

This is an **example query** valid only when the log group uses AWS VPC Flow Logs' exact default format. Custom/JSON/Parquet formats require matching schemas and queries:

```text
parse @message "* * * * * * * * * * * * * *" as
  version, account_id, interface_id, srcaddr, dstaddr,
  srcport, dstport, protocol, packets, bytes,
  start_ts, end_ts, action, log_status
| filter srcaddr = "10.20.1.10"
    and dstaddr = "10.30.2.25"
    and dstport = "5432"
    and protocol = "6"
| fields @timestamp, interface_id, srcport, dstport,
         action, log_status, packets, bytes, start_ts, end_ts
| sort @timestamp desc
| limit 100
```

In Logs Insights, set the UI time range around the incident and pick the **right log group/account/region**. `@timestamp` is the pipeline event timestamp; compare against `start_ts`/`end_ts` and ingestion lag when aligning with app logs. Adjust `parse` syntax to your deployed service format and verify a few rows parse cleanly first.

### 17.2. Querying the Reply Direction and Exact ENI

```text
parse @message "* * * * * * * * * * * * * *" as
  version, account_id, interface_id, srcaddr, dstaddr,
  srcport, dstport, protocol, packets, bytes,
  start_ts, end_ts, action, log_status
| filter srcaddr = "10.30.2.25"
    and dstaddr = "10.20.1.10"
    and srcport = "5432"
    and dstport = "49152"
    and protocol = "6"
| fields @timestamp, interface_id, srcport, dstport,
         action, log_status, packets, bytes
| sort @timestamp desc
| limit 100
```

Pin `dstport=49152` only if you already know that exact connection's ephemeral port; otherwise drop that filter, group ports, and correlate timelines/flags. Behind NAT, substitute translated tuples **at the corresponding capture point** rather than searching the wrong IP.

### 17.3. Matching Azure and Google Cloud Queries to Actual Schemas

- **Azure:** filter against the exact Virtual Network flow logs or Traffic Analytics table ingested by that subscription; Storage JSON and Log Analytics column names **need not match**. First extract `time, resource, tuple, direction, action, rule` from one real sample record, then filter with KQL `where` on those exact fields. Never apply a legacy NSG KQL query directly onto VNet flow logs.
- **Google Cloud:** in Cloud Logging, separate `vpc_flows` from `firewall` streams. For firewall rule logs, filter `jsonPayload.disposition` when present; for VPC flow records, filter `jsonPayload.connection.src_ip`/`dest_ip`/`dest_port` per schema—**never filter on a nonexistent `action=REJECT`**.
- **Multi-cloud SIEM:** query normalized tables only when raw schema/action mappings are verified. Record query time range, query text/version, and supporting raw records.

### 17.4. Bound Queries to Reduce Cost and Misattribution

Prefer querying **one region/resource, a short window, a specific interface, protocol/port, and 5-tuple**, with `limit`; avoid scanning months of production logs needlessly. Broad queries cost more and risk mixing flows from workloads sharing identical private IPs in separate VPCs.

## 18. Supplemental Checks: TCP, DNS, and Bounded Packet Captures

### 18.1. Linux: Bounded Commands from the Exact Source

```bash
# Run only on an authorized source
getent ahostsv4 db.lab.test
getent ahostsv6 db.lab.test
ip route get 10.30.2.25

# Bounded TCP probe; opens one new connection to an authorized endpoint
nc -vz -w 3 10.30.2.25 5432

# HTTP/TLS if target is actually HTTPS and authorized
curl -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

# Inspect existing sockets (read-only)
ss -nto
```

`nc`/`curl` **generate new traffic**, not passive observation; never probe production DB ports without permission. A successful TCP connect does not prove DB login or SQL queries succeed. `curl` returning HTTP 403 proves an HTTP responder answered, not a VPC `REJECT`.

### 18.2. Packet Captures at Source and Destination

```bash
# Authorized hosts/interfaces only; replace eth0 with exact NIC
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.30.2.25 and port 5432'

# On server, compare requests and replies
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.20.1.10 and port 5432'
```

With NAT/LBs, the server sees the **post-translation** source IP, so original-IP filters miss it; tailor filters to each vantage. Over cloud overlays/eBPF/hypervisors, traffic may traverse a different interface. PCAPs can contain sensitive data; bound duration/packets and store per policy. NIC offloads/`tcpdump -i any` can duplicate frames or alter checksums/segments—do not call every duplicate a TCP retransmission.

### 18.3. Combining TCP Flags with Flow Logs

| PCAP at exact vantage | Flow log may show | Meaning |
|---|---|---|
| Client sends SYN, no response | Client egress ACCEPT | Unknown where packet dropped |
| Server sees SYN, sends SYN-ACK | Server ingress/egress ACCEPT | Check whether SYN-ACK reached client |
| Server sees SYN, sends RST | ACCEPT may still appear | No listener or active REJECT downstream |
| TCP 3-way handshake finishes | Multiple ACCEPT records | TLS and HTTP can still fail |
| TLS alert after TCP | IP flow ACCEPT | Pivot to cert/SNI/trust/protocol |
| HTTP 403 | IP flow ACCEPT | WAF/auth/app policy, not necessarily network deny |

### 18.4. Windows: Separating TCP and ICMP

```powershell
Resolve-DnsName db.lab.test
Get-NetRoute
Test-NetConnection -ComputerName 10.30.2.25 -Port 5432 -InformationLevel Detailed
Get-NetTCPConnection -RemoteAddress 10.30.2.25 -ErrorAction SilentlyContinue
```

`Test-NetConnection` tests TCP once, not SQL or TLS. `ping` failing can reflect ICMP policy while TCP/5432 succeeds. Record **where the test ran**: laptops, bastions, and app VMs have different routes and security groups.

## 19. Eight Questions to Read Any Record

1. **Source product:** AWS VPC Flow Logs, Azure VNet/legacy NSG/Firewall, GCP VPC flow, or firewall decision log?
2. **Observation point:** ENI/NIC, subnet, NAT, LB, firewall, region/account?
3. **Timing:** UTC event time, start/end, ingestion lag, and aggregation?
4. **Tuple:** exact src/dst IP/ports/protocol, IP family, pre-/post-NAT?
5. **Direction:** request or reply relative to this interface?
6. **Decision:** does `action_raw` exist in this schema, which layer evaluated it, and is any rule ID real?
7. **Quality:** sampling, filters, `SKIPDATA`/`NODATA`, read permissions, and retention?
8. **End-to-end:** TCP handshake, TLS, HTTP/DB outcome, and application logs?

| Action at one point | Client outcome | Do not jump to |
|---|---|---|
| ACCEPT | TCP timeout | "Entire end-to-end network is healthy" |
| ACCEPT | TCP RST | "Firewall guarantees port listener exists" |
| ACCEPT | TLS verify fail | "Certificate is valid" |
| ACCEPT | HTTP 403 | "L3 policy is the deny point" |
| REJECT/DENY | Client timeout | Naming exact SG/NACL rule without checking rules |
| REJECT/DENY | Another client gets HTTP 200 | Assuming two distinct flows contradict |
| NODATA/SKIPDATA | Unclear | "All traffic was denied" |
| No log | App fails | "Packets never reached the ENI" |
| No log | App succeeds | "Log pipeline captures everything" |

## 20. Case Study A — Source ACCEPT, Transit Firewall DENY

**Simulated context:** App at `10.20.1.10` connects to DB `10.30.2.25:5432` through a transit firewall; client hits TCP timeout while source ENI logs show `ACCEPT`.

```text
Time: 03:01Z, TCP 10.20.1.10:49152 -> 10.30.2.25:5432
Source ENI egress: ACCEPT, packets > 0
Transit firewall: DENIED, matched rule deny-db-cross-zone
Destination ENI: no flow seen, coverage verified
DB host capture: no SYN for original or translated tuple
```

**Assessment:** Source `ACCEPT` is accurate at the source ENI; mid-path firewall `DENY` is accurate at the downstream boundary. The records **do not contradict**. Only when the firewall matched rule/log and packet traces align by tuple/time is the transit block proven; **absence of destination logs alone is insufficient**, especially before verifying ingestion/sampling.

**Remediation direction:** Network security owner decides whether cross-zone DB access is permitted. If yes, evaluate a narrow change/rollback, verify real SQL requests succeed, and test an unauthorized client to ensure policy holds. Never open global SG `0.0.0.0/0`.

## 21. Case Study B — Request ACCEPT, Response Denied by Stateless NACL

**Simulated context:** Client sends SYN to DB/5432; server sees the request permitted, yet the client misses SYN-ACK and times out.

| Simulated observation | Result |
|---|---|
| Client ENI egress `10.20.1.10:49152→10.30.2.25:5432` | ACCEPT |
| DB ENI ingress request | ACCEPT |
| DB host capture | Receives SYN, sends SYN-ACK |
| DB subnet NACL outbound reply `10.30.2.25:5432→10.20.1.10:49152` | REJECT, deny rule verified by port/range |
| Client ENI ingress reply | No SYN-ACK seen |
| TCP client | SYN retransmissions/timeout |

**Mechanism:** SGs are normally stateful, whereas stateless subnet NACLs **do not auto-permit replies**. An outbound rule missing the return ephemeral destination port blocks SYN-ACK. A directional `REJECT` in the DB subnet matched to an outbound NACL rule is far stronger evidence than "DB inbound SG is open."

**Post-check:** Owner adjusts the exact rule/range/source under least privilege (if access is authorized), confirms SYN-ACK returns to client and SQL succeeds, without opening broad ephemeral ranges for unrelated sources. Verify rule order/priority and exact subnet attachment before changing.

## 22. Case Study C — Flow ACCEPT, Server Not Listening on TCP

**Context:** Client VM `10.20.1.10` calls backend `10.30.2.25:8443` and receives `Connection refused`. Both source and server ENI AWS flow logs show `ACCEPT`.

```text
Client -> backend TCP/8443:
  source ENI egress: ACCEPT
  destination ENI ingress: ACCEPT

Backend packet capture:
  receives SYN
  sends TCP RST immediately

Backend socket table:
  ss -lntp: service actually listening on 0.0.0.0:8080
  no TCP/8443 listener
```

**Conclusion:** ENI network policies allowed packets through; **RST came from the host/backend** because no socket listened on that port (unless an OS firewall issued active REJECT, which must be checked). This is an **app listener/target-port** issue, not broken SGs/NACLs. If an LB forwarded to backend TCP/8443 instead of 8080, check target group/backend configuration.

**Post-check:** Owner fixes the port, app listener, or target group per design, verifying TCP, TLS, and business HTTP; do not alter security groups when TCP already reaches the VM.

## 23. Case Study D — Cloud NAT Hides the Original Source IP

**Context:** Private VM `10.20.1.10` calls external service `198.51.100.20:443`. Upstream app logs record public source `203.0.113.50`; SIEM searches for `10.20.1.10` in Internet-facing logs find nothing, leading someone to conclude the app sent no traffic.

### 23.1. Simulated Pre-/Post-NAT Tuple Pair

```text
Private:
  10.20.1.10:49152 -> 198.51.100.20:443 TCP

Public egress after SNAT:
  203.0.113.50:62001 -> 198.51.100.20:443 TCP

External reply:
  198.51.100.20:443 -> 203.0.113.50:62001

After reverse translation:
  198.51.100.20:443 -> 10.20.1.10:49152
```

You need **NAT mapping/timing/ports** from the right appliance/log source to link both sides. AWS `pkt-srcaddr`/`pkt-dstaddr` fields help in certain scenarios, yet always verify field semantics and log vantage rather than assuming they hold pre-NAT IPs on every path.

### 23.2. Real Fault Could Be SNAT Port Exhaustion

If multiple clients share the NAT IP and errors spike during connection bursts, inspect NAT gateway **port allocation/errors, connection state, idle timeouts, and retransmissions**. Source ENI `ACCEPT` does not prove NAT still has port mappings. Do not tune NAT idle timeouts/rate limits or add NAT IPs from a single record; match counters at the exact time under owner approval.

**Post-check:** Confirm from the private client to the right hostname:443 with TLS/HTTP success, confirm sibling NAT flows stay healthy, and avoid double-counting traffic.

## 24. Case Study E — LB Frontend ACCEPT, Backend Returns 502

**Context:** Internet client `198.51.100.20` calls HTTPS `203.0.113.50:443` through an LB and gets HTTP 502. LB-facing flow logs show `ACCEPT`; the app team suspects a broken server certificate.

```text
Client -> LB frontend:
  TCP established, HTTPS TLS to LB OK
  HTTP response 502 generated by L7 LB

LB -> backend:
  new connection from LB private IP:61023 -> 10.30.2.25:8080
  backend ENI ACCEPT
  backend responds TCP RST because app listens on :8000, not :8080
```

There are two separate TCP connections with **two distinct source IPs/ports**; never search the backend ENI for the client public IP and conclude "no request arrived." If the LB is L4 transparent/DSR or uses PROXY protocol, source preservation differs—check the exact implementation.

**Evidence-based conclusion:** LB→backend TCP port mismatch/refusal caused 502, not a frontend SG deny or public TLS cert. If backend ports actually match while L7 502 persists, inspect upstream TLS SAN/SNI, app responses, timeouts, and target health. Post-verify LB/target request IDs, business HTTP/TLS, and ensure firewall-blocked sources remain denied.

## 25. Case Study F — Cloud Security Group REJECT Because Source Is Outside Allowlist

**Context:** A new client `10.20.8.10` in a new subnet times out connecting to DB TCP/5432. Existing client `10.20.1.10` still works. DB NIC logs record `REJECT` for the new client.

### 25.1. Do Not Conclude from `REJECT` Alone

Inspect attached DB SGs, inbound source SG/CIDR rules, client SG outbound, DB subnet inbound NACL, and routes. If inbound SG allows only **client app SG A** while the new client belongs to SG B, that explains `REJECT`—yet you still need **rule/effective policy and matched source** to rule out NACLs or other filters.

| Source | DB ENI action | Example effective policy |
|---|---|---|
| Existing app `10.20.1.10` (SG A) | ACCEPT | Inbound allows source SG A TCP/5432 |
| New app `10.20.8.10` (SG B) | REJECT | SG B absent from inbound allow; NACL allows |
| Internet client `198.51.100.20` | REJECT / no route | No default route into private DB |

**Conditional conclusion:** If DB ENI captures/configs confirm inbound policy permits only SG A and excludes SG B, SG source mismatch is a valid cause. **Never** change DB allowlist to `0.0.0.0/0`; the owner must verify app B is authorized and use least-privilege SG references or narrow CIDRs per design.

### 25.2. Rule State Must Match the Incident Time

If the SG was modified after the incident, current `describe-security-groups` does not prove historical cause. Check audit/change events/config snapshots and log timestamps. Private source IPs may also be recycled to other VMs later; anchor on resource/ENI IDs within the incident window.

## 26. Case Study G — Google VPC Flow Logs Empty, Firewall Log Shows `DENIED`

**Context:** A VM in project A calls a VM in project B and hits TCP timeout. Ops checks sampled/aggregated Google VPC Flow Logs and finds no matching tuple, yet Google Firewall Rules Logging shows `disposition=DENIED` matching protocol/port/source/destination/time and rule policy.

### 26.1. Evidence and Limitations

- VPC flow records **can be absent due to sampling, aggregation, or scope**, so missing records do not prove packets weren't sent.
- Firewall Rules Logging records the matched rule and `DENIED` verdict at the firewall boundary, offering strong evidence that policy rejected that tuple.
- Confirm logs belong to the right project/network/VPC, resource, policy precedence (hierarchical vs. VPC), direction, and event time—do not match purely on private IPs that can repeat across networks.

**Conclusion:** A firewall rule deny aligns with the timeout, and absent sampled VPC flows do not contradict it. If policy intentionally restricts east-west traffic, the deny is expected; only the owner narrows/allows if business-justified. Post-verify firewall disposition and TCP connectivity from authorized sources while restricted sources stay blocked.

## 27. Case Study H — Azure NSG Permits, Azure Firewall Denies

**Simulated context:** An app VM in an Azure VNet calls a private endpoint across hub-and-spoke; spoke flow logs record `allow`, yet the app times out. Hub Azure Firewall logs show a network-rule `DENY`.

```text
Source VM 10.20.1.10:49152 -> target 10.30.2.25:443 TCP
Spoke VNet/NSG flow decision: ALLOW at observation point
Hub Azure Firewall log: DENY by rule collection/policy
Target NIC: no matching SYN in authorized capture
```

**Assessment:** The flow cleared spoke NSGs and was blocked at the hub firewall. Azure NSG rules, subnet associations, and Azure Firewall policies are distinct; the two verdicts **do not contradict**. Correlate post-NAT/DNAT tuples if the firewall translates addresses, source subnet effective routes/next hops, and the actual rule collection.

**Format note:** If inspecting legacy NSG flow logs with `A/D` codes, never apply that parser to modern Virtual Network flow logs. With Azure Firewall L7 application rules and FQDN filtering, log verdicts can depend on hostname/SNI beyond pure IP tuples—document the exact policy and layer.

**Post-check:** Owner confirms valid private endpoint source scope and permits only approved flows; test TLS/HTTPS through the hub alongside unauthorized-source negative controls. Never bypass Azure Firewall in routes just to make a network test pass.

## 28. Case Study I — IPv4 `ACCEPT` While Real Client Uses IPv6

**Context:** `api.lab.test` has A and AAAA records. An engineer queries VPC flow logs for `10.30.2.25:443/TCP`, sees `ACCEPT`, and declares "the API has no network fault"; meanwhile, the real client prefers AAAA and times out over IPv6.

### 28.1. Per-Family Matrix

| Check | Simulated result |
|---|---|
| DNS A | `10.30.2.25` |
| DNS AAAA | IPv6 address in dual-stack VPC |
| `curl -4` with hostname | TCP/TLS/HTTP 200 |
| `curl -6` with same hostname | Timeout |
| IPv4 endpoint flow logs | ACCEPT |
| IPv6 path/NIC policy | Missing egress allow or return route |

These are **two separate flows**; never use IPv4 `ACCEPT` to prove IPv6 works. IPv6 firewalls, egress-only gateways, dual-stack LBs, TLS/SNI, or backend IPv6 listeners can differ.

**Investigation approach:** inspect resolver view, preferred address family, v6 routes, and v6 flow/log coverage separately, using v6 packet captures where needed. Keep the **same hostname/SNI** and avoid `--insecure` when comparing. If IPv6 is unintended for the service, adjust DNS/publication through the owner rather than opening `0.0.0.0/0` or `::/0` by instinct.

## 29. Case Study J — Timezone and Aggregation Window Mistakes Invert Conclusions

**Context:** Client reports a timeout at 10:01:23 `Asia/Ho_Chi_Minh`. The investigator queries logs for `10:01Z` (7 hours off), finds an `ACCEPT` from an unrelated connection, and declares the network permitted it.

```text
Incident local: 2026-12-08 10:01:23 +07
Incident UTC:   2026-12-08 03:01:23 Z

Wrong query: 10:01Z -> reads flows from a different time
Right query: 03:01Z ± aggregation / ingestion delay

Log record:
  start/end = epoch seconds (observation window)
  ingest time can lag behind event time
```

**Conclusion:** There is zero basis for causal claims from wrong-time or wrong-tuple records. Only after normalizing to UTC and matching source/port/destination/ENI do request/reply comparisons hold meaning. A record `start=03:00, end=03:05` can aggregate multiple packets without proving a request fired at **exactly `03:01:23`** or held an open TCP socket for 5 straight minutes.

**Post-check:** Document both local and UTC times in tickets, exact query filters, aggregation windows, and host/collector clock skew; use synchronized PCAPs or endpoint app logs for packet-level timing.

## 30. Case Study K — Flow `ACCEPT`, Yet TLS Certificate Fails

**Context:** A client calls HTTPS over a private endpoint. Client and server/NAT flow logs all show `ACCEPT`; packet capture confirms the TCP three-way handshake. `curl` then fails certificate verification.

```text
DNS: api.lab.test -> private endpoint 10.30.2.25
TCP client:49152 -> 10.30.2.25:443: SYN, SYN-ACK, ACK
Flow logs: ACCEPT at observed policy boundaries
TLS: server certificate SAN does not match api.lab.test
HTTP request: never sent because client rejected TLS
```

**Conclusion:** L3/L4 networking at inspected points permits traffic and TCP completes; the fault lies in **TLS hostname/certificate binding**, not an SG/NACL `DENY`. Have the owner fix the certificate/SNI or route to the right TLS terminator—never use `curl -k` to claim the issue is resolved.

**Limitation:** Direct client TLS errors can behave differently from L7 proxied traffic; document any proxies and TLS hops. Post-verify cert SAN/chain/trust store, business HTTP, and previously working paths.

## 31. Case Study L — `REJECT` Record from an Old Retry While the New Request Succeeded

**Context:** An app uses retry/backoff. One attempt at `03:01Z` is rejected under the old rule; the owner updates the security rule via change control at `03:02Z`; the next retry uses a new ephemeral port and gets HTTP 200 at `03:03Z`. The dashboard shows both `ACCEPT` and `REJECT` to the same `IP:443`, prompting a report of "cloud policy flapping."

```text
Attempt 1, 03:01Z:
  10.20.1.10:49152 -> 10.30.2.25:443, TCP, REJECT

Approved change 03:02Z:
  rule scope updated

Attempt 2, 03:03Z:
  10.20.1.10:50241 -> 10.30.2.25:443, TCP, ACCEPT
  TCP and HTTPS business request succeeded
```

**No contradiction:** the two records differ in **source port, timestamp, and policy version**. Group by attempt/time, 5-tuple, flow `start`/`end`, change audit, and request ID. An older record can arrive late in the pipeline and appear in the UI after a newer record; **ingestion order is not event order**.

**Post-check:** Confirm new requests succeed, restricted sources stay blocked, and monitor after rollout. Never diagnose intermittent flaps from an aggregate table grouped only by `dstIP`/`dstPort`.

## 32. Decision Tree: Once You Have Flow Logs, What Do You Check Next?

### 32.1. From Raw Action to Faulty Layer

```mermaid
flowchart TD
    A["Client reports timeout/refused/HTTP error"] --> B["Lock source IP, dst IP/port, protocol, UTC, and cloud resource"]
    B --> C["Verify logging product, schema, ENI/NIC, direction, sampling"]
    C --> D{"Record matching 5-tuple/time exists?"}
    D -->|"No"| E["Check log scope/filter/ingest/sampling; authorized probe/capture"]
    D -->|"Yes"| F{"Does record include an action decision?"}
    F -->|"No"| G["Metadata only: find firewall rule logs/packet trace"]
    F -->|"REJECT/DENIED"| H["Identify policy boundary and matched rule; check SG/NACL/firewall"]
    F -->|"ACCEPT/ALLOWED"| I["Find records at next hop and reply direction"]
    H --> J{"Matched rule and path verified?"}
    J -->|"No"| K["Limit conclusion: only know deny at observation point"]
    J -->|"Yes"| L["Owner reviews rule and least-privilege change"]
    I --> M{"TCP handshake proven?"}
    M -->|"No"| N["Check SYN/SYN-ACK/RST, return path/NAT/host listener"]
    M -->|"Yes"| O{"TLS/HTTP/app outcome?"}
    O -->|"TLS error"| P["Trust/SNI/SAN/mTLS peer; do not edit SG"]
    O -->|"HTTP 4xx/5xx"| Q["WAF/proxy/backend/auth/request ID"]
    O -->|"Business success"| R["Record ACCEPT at point and app outcome"]
    E --> S["Report insufficient evidence"]
    G --> S
    K --> S
    N --> S
    L --> T["Post-check allowed + denied sources and real connection"]
    P --> T
    Q --> T
    R --> T
    S --> U["Choose next measurement; do not guess config changes"]
```

This flowchart **does not identify root cause from `action` alone**: one flow may log `ACCEPT` at the ENI, `REJECT` at a firewall, and then succeed on a retry with a new port after a change. Keep **each connection attempt, observation point, timestamp, and product semantics** distinct.

### 32.2. Minimum Evidence Matrix per Incident

| Evidence | Must record | Certainty level |
|---|---|---|
| Client error | Exact time, source host, resolved destination IP, error text | Symptom |
| Client-side flow log | Raw action, observation point, direction, 5-tuple, quality | Decision/observation at first leg |
| Destination-side flow log | Pre-/post-NAT direction/tuple, action, capture status | Destination leg if logging adequate |
| Firewall rule log | Matched policy/rule ID/priority, action, and time | Basis to pinpoint specific rule |
| Route/NAT/LB config | Route next hop, translation, target/health | Explains path direction |
| Packet trace | SYN/SYN-ACK/RST or UDP exchange at two points | Confirms where packets are |
| TLS/HTTP/app | Handshake, cert, status, request ID, DB logs | Business outcome |

**A properly interpreted `ACCEPT` flow is valuable evidence**, not a failed investigation. Its value is **ruling out a block at that specific checkpoint** and pivoting to replies or downstream hops; it never guarantees everything downstream is healthy.

### 32.3. Situations Where You Should Not Actively Generate Traffic

When an incident touches sensitive infrastructure, production databases, saturated backup links, or networks you do not own, **never run port scans, SYN floods, full-rate `iperf`, or unbounded request loops** just to produce more flow logs. Use existing valid requests, passive telemetry, or a single approved synthetic transaction with strict rate/time caps. Enabling flow logging or altering capture filters is itself a **change carrying cost and security impact**—never treat it as zero-impact.

## 33. Twenty-Five Practice Exercises with Answers

**Ex 1.** AWS default VPC Flow Log record shows `action=ACCEPT` for client→server TCP/443. What is the strongest claim you can make?

*Answer:* Matching traffic was recorded as `ACCEPT` **under VPC Flow Logs semantics at that observation point and time**. You cannot automatically infer TCP handshake completion, valid TLS cert, or HTTP 200.

**Ex 2.** A record shows `REJECT` without a matched rule ID. Can you say "SG `sg-123` blocked it"?

*Answer:* Not yet. Identify the exact ENI/subnet and inspect SGs/NACLs/effective policies/rule audits for that timestamp; default AWS VPC Flow Logs omit the denying rule ID.

**Ex 3.** TCP request is `10.20.1.10:49152 → 10.30.2.25:5432`. Write the reverse tuple.

*Answer:* `10.30.2.25:5432 → 10.20.1.10:49152`, protocol TCP (6), assuming no NAT/proxy rewrites the tuple.

**Ex 4.** Does `srcport=5432` in a DB flow log necessarily mean a client request to the DB?

*Answer:* No. It is usually a **DB response** if the destination port is the client's ephemeral port. Check src/dst IPs, ENI, direction, and match the request tuple.

**Ex 5.** What are AWS protocol numbers `6`, `17`, and `58`?

*Answer:* TCP, UDP, and ICMPv6. Never use TCP SYN/ACK to validate UDP/QUIC or ICMPv6.

**Ex 6.** Does AWS record `tcp-flags=18` identify a single `SYN-ACK` packet?

*Answer:* No. It can be the bitwise OR of SYN (2) and ACK (16) across an **aggregation window**, providing no packet ordering or full TCP handshake timeline.

**Ex 7.** Does AWS `log-status=SKIPDATA` during the incident window mean all packets were rejected?

*Answer:* No. Some records were skipped/not fully captured; this is a **loss of observability**, requiring coverage checks and alternate telemetry.

**Ex 8.** AWS shows `NODATA` and source TCP capture sees nothing; can you declare the firewall denied it?

*Answer:* Not yet. There may have been no traffic captured, the app never initiated a connection, or scope/filters differed. Check app logs/sockets, query filters, and source verification first.

**Ex 9.** Client SG allows egress TCP/5432 and DB SG allows ingress from client SG, yet the DB subnet outbound NACL denies ephemeral replies. Can TCP time out?

*Answer:* Yes. Stateful SGs do not override stateless NACLs. Replies `DB:5432 → client:ephemeral` can be denied at the subnet boundary; confirm with matched rules and packet evidence.

**Ex 10.** Source ENI `ACCEPT`, transit firewall `DENIED`, server sees no SYN. Do the two logs contradict?

*Answer:* No. They describe **two different points**: source permitted while transit blocked. Confirmed rules and captures pinpoint the failing hop.

**Ex 11.** A private connection is SNATed from `10.20.1.10:49152` to `203.0.113.50:62001`. Will searching external server logs for the original client IP definitely find it?

*Answer:* No. The server sees the public NAT IP/port; NAT translation mappings/times and metadata are needed to trace back to the original client, as many clients may share one NAT IP.

**Ex 12.** Public LB on 443 returns HTTP 502, and backend flow logs show the LB's IP calling port 8080. Client public IP is absent from backend logs. Is logging definitely broken?

*Answer:* No. L7 LBs normally open a **separate backend connection**. Check LB source/IP, target group/port, health, proxy logs, and request IDs.

**Ex 13.** Google VPC Flow Logs show no matching record, yet Google Firewall Rules Logging shows `disposition=DENIED` for that flow. Appropriate conclusion?

*Answer:* The firewall logged `DENIED` at the logged policy boundary if rule/resource/time align; missing sampled VPC flows can reflect sampling/scope and do not contradict the firewall log.

**Ex 14.** Should you filter `action=REJECT` directly across all Google VPC Flow Logs?

*Answer:* No. VPC Flow Logs and Firewall Rules Logging are **two distinct products/schemas**. Check actual records; firewall `disposition` differs from AWS VPC `action`.

**Ex 15.** Legacy Azure NSG v2 tuples use code `A`, while a new Virtual Network flow log uses a different schema. Can you copy the legacy parser to infer allow?

*Answer:* No. Identify the exact product, schema version, and official decoding docs. Never treat `A/D` as universal across every Azure network log.

**Ex 16.** Azure source NSG `ALLOW`, hub Azure Firewall `DENY`. What else is needed to prove the blocking rule?

*Answer:* Firewall matched rule ID/collection, exact post-NAT 5-tuple, time/direction, source effective routes, and policy active at incident time. Source NSG allow never overrides a firewall deny.

**Ex 17.** Incident occurred at 10:01:23 Vietnam time (UTC+7). What is the UTC equivalent?

*Answer:* `03:01:23Z` the same day (`Asia/Ho_Chi_Minh` has no DST); allow aggregation/ingestion margin when querying.

**Ex 18.** A record `start=03:00Z, end=03:05Z` has action `ACCEPT`. Does it prove the request completed its TCP handshake at exactly `03:01:23Z`?

*Answer:* No. An aggregated window can span multiple packets/flows per product. You need exact 5-tuples, finer-grained logs/captures, and connection attempt IDs.

**Ex 19.** Client DNS returns A and AAAA; `curl -4` works, `curl -6` times out. Can IPv4 `ACCEPT` prove IPv6 works?

*Answer:* No. The two address families can use different routes, firewalls, ENIs, LB listeners, and backends. Query IPv6 flows separately while keeping hostname/SNI.

**Ex 20.** App error is TLS `certificate verify failed`, yet both ENIs show `ACCEPT` and captures show `SYN/SYN-ACK/ACK`. Should you keep editing SGs?

*Answer:* Not on this evidence. Pivot to TLS trust chain, hostname/SNI/SAN, mTLS identity, cert validity, and terminator path—never disable verification.

**Ex 21.** App gets HTTP 403 while VPC Flow Logs show `ACCEPT`. Is that a contradiction?

*Answer:* No. L3/L4 allowed the flow; HTTP 403 comes from WAF/auth/authorization/app at L7. Identify the 403 emitter and request ID.

**Ex 22.** A SIEM query for destination IP/443 returns 5,000 `REJECT` records; does that mean 5,000 distinct users were blocked?

*Answer:* No. One client may retry rapidly, source IP may be NATed, and records aggregate. Count distinct tuples, unique source IDs, time windows, provider sampling, and log quality.

**Ex 23.** Destination ENI has no records. What minimum checks are needed before claiming packets hit a route blackhole?

*Answer:* Destination logging enabled and action filter, exact account/region/interface, UTC time, ingestion/retention/sampling, post-NAT tuple, and routes/captures. Otherwise report "no observation," not "dropped."

**Ex 24.** Cloud network policy changed from deny to allow at `03:02Z`; a retry using a new source port at `03:03Z` returned HTTP 200. The dashboard displays both `ACCEPT` and `REJECT` to `dstIP:443`. Is policy flapping?

*Answer:* Not yet. Two connection attempts had different timestamps, source ports, and policy versions; old records can also ingest after newer ones. Group by 5-tuple/time and check change audits.

**Ex 25.** You have read-only log access without permission to edit rules or generate production traffic. What can you still do to reach a sound conclusion?

*Answer:* Pull incident samples, record 5-tuple/time and source product, compare request/reply across enabled capture points, pull effective route/policy snapshots, compare known-good flows, and inspect app/LB/firewall logs. Document evidence gaps and propose follow-up tests/patches through the owner with approval.

### 33.1. Synthesis Exercise: Three Records with Identical IPs Yet Different Meaning

```text
R1: 03:01Z, Client ENI, egress:
    10.20.1.10:49152 -> 10.30.2.25:5432, TCP, ACCEPT

R2: 03:01Z, Transit firewall, ingress:
    10.20.1.10:49152 -> 10.30.2.25:5432, TCP, DENIED, rule R

R3: 03:04Z, Client ENI, egress:
    10.20.1.10:50500 -> 10.30.2.25:5432, TCP, ACCEPT
```

**Question:** Does R3 refute R2? What must you check next?

*Answer:* No. R1 and R2 represent **two observation points** for one tuple/time; R3 is a **retry with a different source port and timestamp**. To evaluate R3, look for firewall rule events/decisions at `03:04Z`, backend flows, and matching TCP/DB logs; never treat R3's `ACCEPT` as proof it connected.

### 33.2. Quick Calculation: Why Not Sum Packets Across Four Interfaces?

Suppose one flow logs `packets=10` at the client ENI, `10` at the NAT gateway, `10` at the firewall, and `10` at the server ENI across four records. Can you report the application sent 40 packets end to end?

*Answer:* No. Those can be the **same 10 packets observed at four points**. An accurate unique count requires a packet-level trace or a single non-overlapping measurement point accounting for aggregation, sampling, NAT, and return traffic. Summing multi-hop records is double counting.

## 34. Flow-Log-Based Incident Report Template

The table below is a **simulated scenario**, not live data from a cloud account. A good report enables others to **re-run authorized queries** and separates per-hop telemetry from application outcomes.

| Field | Investigation example |
|---|---|
| Incident / owner | `INC-CLOUD-FLOW-007`, Network + Cloud Security + DB team |
| Local time | 2026-12-08 10:01:23 Asia/Ho_Chi_Minh |
| UTC time | 2026-12-08T03:01:23Z |
| Business symptom | Checkout app cannot connect to PostgreSQL, 3s timeout |
| Source | VM app1, VPC A, ENI `eni-0abc1234`, `10.20.1.10` |
| Destination | `db.lab.test`, resolved `10.30.2.25` from exact client |
| Request tuple | `10.20.1.10:49152 → 10.30.2.25:5432/TCP` |
| Expected reply tuple | `10.30.2.25:5432 → 10.20.1.10:49152/TCP` |
| Cloud/resources | Verified account/region/VPC/subnet/ENI IDs per permissions |
| Route | VPC A → inspection firewall attachment → VPC B |
| Flow log source 1 | AWS VPC Flow Logs default v2 on app ENI |
| Record 1 / action | `egress; ACCEPT; log-status=OK`, event window spanning failure |
| Log source 2 | Firewall decision log at transit inspection |
| Record 2 / action | `DENIED`, matched rule `deny-db-cross-zone`, exact tuple/time |
| Client capture | SYN emitted by app1 |
| Firewall capture | SYN enters boundary, not forwarded out per rule/counters |
| DB capture | No SYN in incident window; coverage/interface verified |
| TCP/application | Client TCP timeout; DB app logs show no matching connection |
| DNS | Resolved exact private endpoint IP; no backend change in window |
| SG/NACL | Effective rules checked; no independent deny before firewall |
| Log quality | Source 1 OK; firewall logging enabled; no SKIPDATA in window |
| Eliminated hypotheses | "App didn't send SYN"; "DB certificate expired" (never reached TLS) |
| Scoped conclusion | Deny at transit firewall rule R blocked the measured flow |
| Limitations | Did not check all clients/IPv6; applies to incident tuple/time |
| Proposed change | Owner evaluates narrow allow for approved app→DB TCP/5432 |
| Change ID/rollback | Record approval, timestamp, rollback criteria, and audit |
| Post-check | Real DB connect/SQL OK for permitted source; restricted source still denied |

### 34.1. Standard Conclusion When Evidence Is Strong

> "Between 03:01–03:03Z on 2026-12-08, `app1` `10.20.1.10:49152` sent SYN to DB `10.30.2.25:5432/TCP`. AWS VPC Flow Logs on the app ENI recorded `ACCEPT` with `log-status=OK`, confirming traffic was allowed at that collection point. The downstream transit firewall logged the exact 5-tuple and timestamp with action `DENIED`, matched rule R; captures and firewall counters show SYN was not forwarded to the DB. **Conclusion:** this connection attempt was denied by transit firewall policy R, not the source ENI. Recommend owner verify access requirements and evaluate a narrow rule under change control; do not widen SGs or troubleshoot certificates before TCP reaches the server."

This conclusion is **scoped to the measured flow** rather than asserting rule R blocks all DB connections. If ECMP or multiple peering paths exist, check flows per source/attachment.

### 34.2. Conclusion When Only One `ACCEPT` Flow Exists

> "Client `app1` reports TCP timeout to DB:5432. AWS VPC Flow Logs on the source ENI show one matching `ACCEPT` record for the tuple/time; transit and destination ENI logs/captures are absent, and destination logging status is unverified. **Insufficient data** to determine which hop dropped traffic or whether the backend is listening. Check routes/next hops and flow logs at transit/DB, matched firewall rules, and two-sided TCP SYN/SYN-ACK. Do not modify security groups/NACLs by guesswork."

This phrasing is **not weaker professionally**; it accurately states evidence boundaries. An `ACCEPT` status with unknown data quality demands conditional interpretation.

### 34.3. Handoff Payload for the Policy Owner

```text
Incident ID:        <id>
Source resource:    <account/project, region, subnet, ENI/NIC>
Source IP/port:     <ip:port>
Destination:        <dns-at-incident, resolved-ip:port>
IP family/protocol: <IPv4/IPv6, 6/17/1/58>
Time UTC:          <start/end + log ingest delay>
Flow log type:      <provider/product/schema-version>
Observation point:  <interface/firewall/LB>
Direction:          <raw + semantics>
Action:             <raw, allow/deny/unknown at this point>
Log quality:        <OK/sampled/skipped/unknown>
Matched rule:       <id if real, otherwise "not established">
NAT translation:    <original tuple -> observed tuple, if any>
Transport evidence: <SYN/SYN-ACK/RST or application timing>
Other-hop evidence: <record links/counters/log IDs>
Hypothesis:         <claim and evidence, with uncertainty>
Requested action:   <owner, approval, least privilege, rollback>
Regression test:    <allowed source, denied source, app response, IPv6>
```

Never paste account IDs, private IP maps, credential headers, or raw logs into public channels. Redact as needed and retain **authorized raw-record references** so owners can retrieve them directly. Network audit data may carry specific retention, data-residency, and access restrictions.

### 34.4. Verification After a Policy Change

| Check | Requirement |
|---|---|
| Original connection | Exact source→destination/port/protocol is no longer blocked by policy |
| Firewall rule log | Logs expected rule/decision without widening allows beyond scope |
| Destination NIC/PCAP | TCP requests actually reach the right server/target |
| Return path | SYN-ACK/replies return to source; NAT/conntrack state stays stable |
| Application | Business TLS/DB login/HTTP meets SLO, not merely TCP connect |
| Unauthorized sources | Remain denied by design without opening the whole VPC |
| Existing healthy flows | No degradation in availability/latency across required IPv4/IPv6 |
| Monitoring | Alerts/queries track tuple/resource/action and pipeline health |
| Rollback | Change owner, timestamp, and revert triggers documented |

**A post-change allow in flow logs is only one criterion**, insufficient to close an incident. Confirm user journeys, server logs, and security controls.

## 35. End-of-Lesson Checklist and Conclusion

- [ ] Identified **business symptom**, source/destination, IP family, port/protocol, local time, and UTC.
- [ ] Confirmed **exact log source**: AWS VPC, Azure VNet/legacy NSG/Firewall, Google VPC flow, or Firewall Rules Logging.
- [ ] Verified **version/schema/raw fields** before parsing; never projected AWS actions onto GCP VPC logs.
- [ ] Recorded exact **resource scope/ENI/NIC/subnet/VPC, account/project/region**, and observation point.
- [ ] Parsed `srcaddr`, `dstaddr`, `srcport`, `dstport`, and `protocol` into an accurate 5-tuple.
- [ ] Distinguished **ephemeral source port** from **service destination port**, and request vs. reply tuples.
- [ ] Recorded **direction** relative to ENI/attachment without assuming egress equals reply.
- [ ] Checked **NAT/SNAT/DNAT/LBs** and translated tuples before querying the right vantage.
- [ ] Identified **which layer emitted `ACCEPT`/`REJECT`/`ALLOW`/`DENY`**, avoiding calling it app success/failure.
- [ ] On `REJECT`, tracked down matched rules or effective SG/NACL/firewall policies without inventing rule IDs.
- [ ] On `ACCEPT`, checked downstream hops and reply paths instead of declaring TCP/TLS/HTTP succeeded.
- [ ] Distinguished stateful SGs from stateless NACLs and inspected **ephemeral return ports** if replies failed.
- [ ] Recognized AWS `tcp-flags` as an aggregated bitmask rather than a packet-by-packet TCP timeline.
- [ ] Avoided treating `NODATA`/`SKIPDATA`/missing records as packet `DENY`.
- [ ] Verified log coverage, `ACCEPT`/`REJECT` filters, sampling, aggregation, ingestion lag, retention, and IAM/RBAC.
- [ ] Read raw event timestamps converted to **UTC** rather than trusting UI ingestion order.
- [ ] Correlated DNS from the exact source, routes/next hops, private/public endpoints, and address family.
- [ ] Used **authorized** TCP probes/PCAPs to verify SYN/SYN-ACK/RST/return paths when flow logs were insufficient.
- [ ] When TCP succeeded yet TLS/HTTP failed, pivoted to certs/SNI/trust/WAF/backends instead of editing SGs.
- [ ] Separated LB frontend and backend connections, avoiding searching backend proxies for client public IPs.
- [ ] Distinguished sampled Google VPC Flow Logs from firewall `disposition`, and legacy Azure NSGs from VNet flow logs.
- [ ] Preserved raw log source/schema/query references alongside normalized fields and documented unknowns.
- [ ] Avoided port scans, widening allowlists, disabling firewalls, flushing NAT state, or enabling broad logging unapproved.
- [ ] Structured conclusions clearly: **observations → inferences → supplemental evidence → conditional/proven cause → limitations**.
- [ ] Ensured changes have an owner, least privilege, rollback plan, and verification of both **permitted and denied** sources.
- [ ] Post-verified the **real application**, TCP/TLS/HTTP/SQL, return path, monitoring, and previously healthy paths.

### Key Takeaways

Flow logs are **evidence of traffic at one observation point**, not a "request success certificate." **`ACCEPT`/`ALLOW`** should be interpreted strictly within the layer/mechanism that log describes; **`REJECT`/`DENY`** must be matched to the exact rule and flow before blaming a policy. Absent records can reflect gaps in **sampling, filtering, ingress coverage, or ingestion** rather than dropped packets.

To isolate faults with evidence, **lock down the 5-tuple and UTC → identify log product/interface and action semantics → inspect both request and reply alongside NAT addresses → chain decisions hop by hop → verify TCP SYN/SYN-ACK, TLS, and HTTP/app → make approved changes → verify both availability and security**. Never alter routes, security groups, NACLs, firewalls, NAT, or load balancers from a single `ACCEPT`/`REJECT` line; always distinguish **what is proven from what remains unknown**.
