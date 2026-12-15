# Identifying affected assets and paths in a network incident

## 1. Why must impact scoping precede root-cause conclusions?

When an organization receives an alert such as "API unreachable," "branch lost VPN," or "IDS detected anomalous connections," two questions must be answered early:

1. **Which assets and services were affected, and during what time window?**
2. **Which components do the relevant network flows traverse, and along which segment does the error or anomalous behavior appear?**

Within the **SECURITY_NETWORK_SECURITY** module, this connects knowledge of network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, and cloud architecture with the **network incident response** process. An operations team that knows the exact impact boundary can prioritize critical services, narrow the investigation, select appropriate containment measures, and avoid disrupting unrelated systems.

For example: a Java application reports **504 Gateway Timeout** when calling the payment service. The cause could lie in DNS, the WAF, load balancer, firewall, VPN route, backend failure, or a backend dependency. You cannot conclude "the payment server is broken" from HTTP 504 alone. You must determine **which clients are failing**, **which logical destination is involved**, **the request and response paths**, and **the observable evidence at each point**.

Lesson objectives:

- Identify directly affected assets, dependent assets, at-risk assets, and assets verified as unaffected.
- Link business identifiers to technical assets such as hosts, VMs, containers, services, IPs, subnets, firewall rules, and cloud resources.
- Trace the actual path of a flow across DNS, NAT, load balancers, proxies, firewalls, VPNs, overlay networks, and applications.
- Narrow down the suspected segment using logs, metrics, flow telemetry, traceroute, and controlled packet captures.
- Assess the confidence level of each conclusion, document evidence gaps, and update the impact scope throughout the incident.

**Key principle:** *an asset appearing in the path* does not mean *the asset is faulty*, and an *affected asset* is not necessarily where the root cause originated.

## 2. Concepts that must be distinguished

| Concept | Meaning during incident response | Examples |
| --- | --- | --- |
| **Asset** | Object to monitor, protect, or restore | Laptop, switch, router, firewall, pod, VM, cluster, DNS resolver, certificate, application |
| **Service** | Function an asset delivers to users/systems | Payment API, remote-access VPN, internal authentication |
| **Dependency** | Relationship where one component relies on another to operate | Payment API depends on DNS, gateway, database |
| **Traffic path** | Sequence of hops and processing mechanisms for request/response flows | Client → VPN → firewall → load balancer → server |
| **Impact scope** | Users, transactions, services, and assets actually degraded or disrupted | Only Branch A cannot call the API |
| **Potential exposure** | Objects that may be impacted but are not yet confirmed | Workloads sharing the same firewall rule |
| **Suspected fault domain** | Network segment or component requiring further verification | Path from VPN gateway to internal firewall |
| **Root cause** | Evidence-backed event/mechanism explaining the failure | Modified firewall rule blocking a new subnet |
| **Blast radius** | Extent of impact spreading to other services, users, or network zones | Three branches and the ordering system |

The following status labels can be used:

- **CONFIRMED_AFFECTED:** evidence shows the service/asset is impacted.
- **SUSPECTED_AFFECTED:** consistent signs exist, but data is insufficient.
- **AT_RISK:** shares resources or dependencies carrying propagation risk, with no errors observed yet.
- **CONFIRMED_UNAFFECTED:** checked against explicit criteria in the same time window with no impact observed.
- **UNKNOWN:** insufficient observability to draw a conclusion.

Statuses can change as new evidence is collected. **Never mark "unaffected" solely because no alerts fired**, as a silent sensor may simply lack visibility into that traffic.

## 3. Start from user impact, then trace back to assets

### 3.1. Normalize symptoms and time windows

At a minimum, an incident ticket should record:

| Field | Example |
| --- | --- |
| Observation start time | 2026-11-28 06:10 UTC |
| Detection source | Alert on API error rate at gateway |
| Verifiable symptom | 48% of requests from Branch A network receive timeouts |
| Affected users/groups | Branch A staff using the point-of-sale system |
| Business service | Ordering, payments |
| Logical entry point | https://api.example.test/orders |
| Environment | Production, zone DC-1 |
| Initial signals | Gateway logs, VPN tunnel metrics, firewall deny logs |
| Unknowns | Is Branch B affected? Did the server receive SYNs? |

The example above uses an illustrative domain and timestamp. In live operations, always store **timestamps in UTC or with offsets**, the clock source, and when the data was retrieved. Test calls made at a different time do not by themselves prove the state during the incident window.

Narrow down by **who / where / since when / doing what / failing how**. For security incidents, add detection events, behavior type, indicator confidence, and involved accounts/hosts. Error rates may rise in one region without affecting the entire system.

### 3.2. Move from business entities to technical identifiers

One service does not equal one server; one server can also run multiple services. Asset tracing requires multiple identifier layers:

| Layer | Information to gather | Notes |
| --- | --- | --- |
| Business | Service, owner, criticality, RTO/RPO if defined | Used to prioritize recovery |
| System identity | Service name, workload, cluster, tenant, environment | Often more stable than IPs |
| Compute/device | Hostname, instance ID, asset ID, serial, device ID | Distinguishes real machines from aliases |
| Network | IP, subnet/CIDR, VLAN/VRF, VPC/VNet, interface, route table | Can change over time |
| Application | DNS name, URL, port, protocol, certificate, API route | One domain can resolve to multiple IPs |
| Operations | Owner, on-call team, location, monitoring status | For handoff and verification |
| Security | Trust zone, firewall policy, ACL, security group, identity | Identifies boundaries and risks |

**Asset identification must be time-anchored.** IPs can be reassigned by DHCP, Kubernetes pods recreated, autoscaling instances churned, DNS records governed by TTLs, and NAT IPs shared across hosts. When inspecting historical logs, look up mappings **at the exact time of the incident** rather than using current state.

### 3.3. Asset verification sources

Prefer combining a CMDB or asset inventory with live infrastructure telemetry:

- **CMDB / service catalog:** owner, service, priority, and dependency relationships maintained by operations.
- **DHCP/DNS/IPAM:** which device held an IP, what a domain resolved to, and TTL.
- **Cloud inventory:** instance/VM, private/public IPs, NICs, VPC/VNet, subnets, security groups, route tables, load balancer targets.
- **Kubernetes/service discovery:** pods, services, endpoints, nodes, namespaces, network policies, ingress/egress.
- **Firewall/VPN/NAT:** session tables, routes, tunnels, rules, address translations, and tunnel states.
- **Identity/endpoint telemetry:** device owner, logins near incident time, EDR/NDR alerts if relevant.
- **Monitoring and applications:** dependency maps, service health, access logs, traces, and multi-vantage probes.

No single source is always the "absolute truth." CMDBs lag updates; current routes differ from routes at failure time; flow logs may be aggregated or sampled; cloud network policies change post-deploy. Always document the source and retrieval timestamp.

## 4. Build a dependency and security boundary map

Before pinpointing network hops, sketch a dependency graph starting from the user-facing service:

~~~mermaid
flowchart LR
    U[Branch user] --> E[Branch device & network]
    E --> V[VPN gateway]
    V --> F[Segmentation firewall]
    F --> L[Load balancer / API gateway]
    L --> A[Order API]
    A --> P[Payment API]
    A --> D[(Order database)]
    P --> PD[(Payment database)]
    R[DNS resolver] -. Name resolution .-> U
    R -. Backend resolution .-> A
    O[Identity provider] -. Authentication .-> L
~~~

This graph shows **logical dependencies**, not an exact packet diagram. Every dependency above deserves consideration, yet not all assets suffer impact when a request fails. For example, an access failure from one branch may reside solely in that branch's VPN or ACL; the database may be completely healthy.

In large systems, distinguish:

1. **Data plane:** the path actual request, response, or packet data traverses.
2. **Control plane:** DNS, route updates, SDN controllers, load balancer control/configuration, service discovery, PKI/certificate policies governing paths or connectivity.
3. **Management plane:** tools and privileges for administration, logging, orchestration, or device configuration.

A control-plane incident can break many data-plane flows even while individual routers or servers stay up. When assessing spread risk, include **shared dependencies** such as DNS resolvers, identity providers, VPN concentrators, and central gateways on the map.

## 5. Reconstruct the actual path: request and response

### 5.1. Start from a specific flow

Instead of saying "traffic goes to the payment system," specify:

- **Source:** asset ID, source IP (private or post-NAT), zone, subnet.
- **Logical destination:** FQDN/API route and port/protocol used by the client.
- **Resolved destination:** IP address, DNS record, TTL, and resolver at test time.
- **Per-hop 5-tuple:** source IP, source port, destination IP, destination port, protocol.
- **Boundaries:** Wi-Fi/LAN, VLAN/VRF, firewall/ACL, VPN, NAT, CDN/WAF, load balancer, reverse proxy, service mesh.
- **Return path:** reverse path for responses, which may differ from the forward path due to policy routing, NAT, or ECMP.
- **Timing and correlation:** timestamp, correlation ID/trace ID, firewall session ID, VPN tunnel ID, and NAT translation.

Suppose a request travels from a branch workstation to an API:

~~~text
Branch laptop (10.12.6.25)
    |
Switch / Wi-Fi / User VLAN
    |
VPN tunnel -> Central VPN gateway
    |
Internal firewall: zone BRANCH -> APP
    |
Load balancer VIP: 10.40.1.20:443
    |
Reverse proxy / API gateway
    |
Backend application: 10.40.2.17:8443
    |
Database / downstream services
~~~

This is a hypothetical topology. **Do not assume from a domain name that requests follow the whole chain**: DNS may return another endpoint, the client may have an OS proxy, VPN split tunneling may route traffic directly to the Internet, and the load balancer may pick a different backend.

### 5.2. Which hops forward packets, and which open new connections?

| Component | Typical behavior | Implications when comparing logs/PCAPs |
| --- | --- | --- |
| L2 Switch | Forwards frames by MAC/VLAN | Does not originate new HTTP requests |
| L3 Router / firewall | Forwards or drops based on routes, policy, state | IPs stay intact unless NATed; TTL/hop-limit decrements |
| NAT gateway | Rewrites IP/port per mapping | Different 5-tuples before and after NAT |
| VPN gateway | Encapsulates/encrypts or decapsulates packets | Outer IP/protocol differs from inner flow |
| L4 Load balancer | May forward, NAT, or terminate TCP depending on mode/product | Do not assume sequence numbers remain identical |
| L7 Reverse proxy / WAF | May terminate TLS/TCP and open new upstream connections | Client–proxy and proxy–server have distinct 5-tuples and TCP states |
| Service mesh sidecar | Intercepts/redirects requests inside namespace | Host-NIC PCAP may miss internal legs |
| CDN / cache | Serves requests at the edge | Origin/backend sees no matching request |

**TCP note:** when an L7 reverse proxy creates a new upstream connection, sequence/ack numbers do not match the client-facing connection. To join the two legs, use timestamps, upstream addresses/ports, access logs, correlation IDs, and distributed traces. When a single TCP connection is reused across multiple requests, a 5-tuple alone **does not uniquely identify a request**.

### 5.3. Do not forget the return path

A client sending SYN without receiving SYN-ACK can fail on **either the forward or return path**. Inspecting packets at the client alone cannot tell whether the SYN reached the server. Check server-side vantage points and boundaries:

~~~mermaid
flowchart LR
    C[Client] -->|Request / SYN| F[Firewall, NAT, VPN]
    F -->|Request / SYN| S[Server]
    S -->|Response / SYN-ACK| F
    F -->|Response / SYN-ACK| C
~~~

With policy routing, bidirectional connections can traverse **different firewall appliances**. A stateful firewall lacking an established session entry may drop return packets. Check routes on both sides and session states at boundaries rather than assuming responses return along the exact request path.

## 6. Evidence-based hop-by-hop isolation method

A practical approach places **observation points A, B, C** on both sides of the suspected segment:

~~~text
Client --[A]--> VPN gateway --[B]--> Firewall --[C]--> LB --[D]--> Server
~~~

At each point, ask only what the sensor actually proves:

| Evidence | What can be asserted | What should not be asserted |
| --- | --- | --- |
| Client PCAP shows outbound SYN | Client sent the packet on that interface | Server received the SYN |
| Firewall ingress has SYN, egress does not | SYN entered ingress but was not seen at egress in that window | Firewall definitely dropped it, unless filter, capture drops, and alternate routes are checked |
| Firewall deny log matches exact session | Policy is denying the logged flow | All similar flows are denied, or this is definitely the sole cause |
| Server PCAP has SYN | Packet reached server interface | Application accepted the request |
| TCP ACK from server | TCP stack acknowledged bytes per sequence | Business logic ran successfully |
| Gateway log shows HTTP 504 | Gateway timed out/failed to get upstream response | Backend is definitely broken |
| Cloud flow log shows ACCEPT | Flow was logged as permitted at capture point per provider semantics | Packet definitely reached app or was not blocked at another hop |
| IDS alert linked to host | Sensor detected rule/heuristic match | Host was definitely compromised |

At each point, record **seen / not seen / insufficient data**, time, filters, and confidence. "Packet not seen" carries strong weight only after confirming the right interface, bidirectional capture, aligned clocks, and zero sensor packet drops.

### 6.1. Distinguishing lost path, blocked traffic, and application error

| Symptom | Next verification point |
| --- | --- |
| No DNS response | Client resolver, DNS server, DNS/DoH/DoT network path, cache |
| Client sends SYN, server sees none | Firewall/VPN/NAT/routes between both ends, boundary packet captures |
| Server sees SYN, sends RST | Port listener, host firewall, TLS/protocol, and application |
| SYN/SYN-ACK succeed, TLS fails | TLS version/certificate/SNI, WAF/proxy logs, mTLS policy |
| TCP and TLS succeed, HTTP 403 | Auth/WAF/authorization/gateway policy, application |
| Gateway 502/504 | Upstream connect/response timing, LB targets, backend logs and PCAP |
| Server sends response, client receives nothing | Return path, proxy buffering, NAT/session, return-direction drop |
| Only one subnet/tenant fails | Routing/ACL/segmentation/DNS view or subnet/tenant-specific policy |

A layer succeeding in one test **does not rule out** intermittent failures over time. Compare both passing and failing samples under equivalent conditions.

## 7. Tools and telemetry sources to combine

**Prioritize least-intrusive data first:** topology, change logs, metrics, firewall/NAT/VPN sessions, LB logs, flow telemetry, DNS logs, and application traces. Use packet capture only when exact packet ordering or fields unavailable elsewhere are required.

### 7.1. Read-only state inspection commands on Linux

The commands below are examples when authorized on the relevant device; run them in the **right namespace/host** and substitute actual environment addresses:

~~~bash
# Check IPs, interfaces, and link state at the point under investigation.
ip -br addr
ip -br link

# Check current routing decision for a destination IP.
ip route get 10.40.1.20

# View routing tables and policy routing (IPv4).
ip route show
ip rule show

# Check relevant TCP connections on this host.
ss -tn

# If authorized, view neighbor table on the local subnet.
ip neigh show
~~~

`ip route get` reflects the **current routing decision inside the active network namespace**, not history at incident time, and does not fully reflect firewall, proxy, or overlay behavior. `ip neigh show` primarily supplies ARP/neighbor state on adjacent segments, not end-to-end hop verification.

### 7.2. DNS checks and controlled probes

~~~bash
# Observe records and TTL returned by the specified resolver.
dig @10.12.6.53 api.example.test A
dig @10.12.6.53 api.example.test AAAA

# Test HTTPS to a specific IP with matching hostname/SNI.
# Use only authorized test endpoints; avoid state-mutating operations.
curl -sS -v --connect-timeout 3 --max-time 8 \
  --resolve api.example.test:443:10.40.1.20 \
  -o /dev/null https://api.example.test/health
~~~

`--resolve` forces `curl` to use the given IP for that host/port while keeping the URL hostname for Host/SNI as supported by the TLS library. This isolates DNS from connectivity to a specific IP, yet **one successful curl does not prove all clients/routes are healthy**. Record the caller source, IP, timestamp, and endpoint.

Traceroute/MTR helps spot path changes, though ICMP/TTL-exceeded may be rate-limited or blocked; an unresponsive hop **does not prove** that hop drops application traffic. In VPNs, overlays, clouds, and policy routing, intermediate hops may be intentionally hidden.

### 7.3. Packet capture bounded to the exact question

~~~bash
# Example capturing only TCP/443 related to VIP up to 500 packets.
# Adjust interface eth0, snaplen, and target to match reality.
sudo tcpdump -i eth0 -nn -s 160 -c 500 \
  -w incident-vip.pcap \
  'host 10.40.1.20 and tcp port 443'
~~~

This capture filter **excludes** DNS, ICMP, VPN outer traffic, UDP/443 (HTTP/3/QUIC), and backend legs after proxy IP/port translation. Expand filters per hypothesis and enforce storage limits, collection authority, and sensitive-content protections. Afterward, inspect dropped-packet stats; correlate two PCAPs across NAT/proxies using mappings and logs rather than expecting identical TCP sequence numbers.

### 7.4. Specialized security-network data sources

| Source | Priority fields | Questions |
| --- | --- | --- |
| Firewall/ACL | Src/dst IP, port, action, rule ID, zone, interface, session, timestamp | Which rule allowed/blocked this path? |
| VPN gateway | Tunnel ID, peer, route, SA/state, packet/byte counters, rekey, errors | Did the flow traverse the right tunnel? |
| NAT/conntrack | Original tuple, translated tuple, state, timeout | Which two legs belong to the same flow? |
| Load balancer | VIP, backend/target, health, connect time, target response, retry | Which backend received the request? |
| Reverse proxy/WAF | Request ID, route, status, upstream, WAF rule/action, timing | Was the request blocked, cached, or forwarded? |
| DNS | QNAME, type, resolver, answer, RCODE, TTL, client | Which destination IP did the client get; is split DNS involved? |
| NetFlow/IPFIX | Flow tuple, byte/packet counts, start/end, interface | Which endpoint pairs communicated? |
| IDS/IPS/NDR | Alert signature, flow, sensor, direction, timestamp | Which flow triggered the alert; did the sensor see both directions? |
| Endpoint/EDR | Host identity, process/connection, timestamp, state | Which process initiated the connection? |
| Cloud/Kubernetes | Flow logs, security groups, route tables, ENIs, pod/service endpoints, network policies | What were the dynamic paths and policies at incident time? |

**Do not conclude that ACCEPT in one log means end-to-end success.** Each log describes behavior only within the scope of the device/service producing it. Also verify sampling, retention, and potentially missing fields.

## 8. Joining records when IPs and paths change

### 8.1. Identifying the same flow across NAT

Suppose a NAT gateway rewrites the source address:

~~~text
Pre-NAT:
10.12.6.25:51844   -> 10.40.1.20:443  TCP

Post-NAT:
10.99.0.8:62011    -> 10.40.1.20:443  TCP
~~~

You cannot match both sides by source IP/port alone because they changed. Correlate **NAT session mappings**, timestamps, protocols, original/translated tuples, and session state. When NAT ports are reused over time, tuples lacking timestamps can mis-join unrelated connections.

### 8.2. Tracing one request across a reverse proxy

~~~text
Client -> Gateway:
10.12.6.25:51844 -> 10.40.1.20:443   TCP/TLS

Gateway -> Backend:
10.40.1.10:39420 -> 10.40.2.17:8443  TCP/TLS
~~~

Here there are **two distinct connections**. Use gateway access logs (request ID, upstream address, upstream connect/response time), application logs, and trace IDs to link the same logical request. If the gateway retries another backend, a single client request can generate multiple **attempts** server-side.

### 8.3. DNS, dual-stack, and multiple targets

A hostname can return **A and AAAA**, multiple regional/health-based addresses, or differing results across resolvers. A client may try IPv6 then fall back to IPv4; two clients in different locations may select different VIPs. When mapping impact, record **FQDN → resolver → answer → chosen IP at test time**, instead of just writing `"api.example.test"`.

### 8.4. Containers, service meshes, and cloud

Pod IP, node IP, service IP, overlay outer IP, and egress gateway can all represent different identities of the same workload across vantage points. Correlate namespace, service endpoint, deployment revision, network policy, node mapping, and labels **at incident time**. For cloud managed services, many hops deny direct PCAP access; use flow logs, provider logs, route/security policies, and authorized endpoint observations. Never draw a "physical" hop when only a logical object is known to exist.

## 9. Determining blast radius by scope and severity

### 9.1. Four rings to review

1. **Ring 1 — confirmed impact:** assets or users with proven failed transactions, lost connectivity, downed tunnels, or alerts.
2. **Ring 2 — direct dependencies:** services calling or called by Ring 1 components, plus networks/zones carrying related traffic.
3. **Ring 3 — shared dependencies:** shared DNS, identity, VPN gateways, LBs, firewall policies, routes, clusters, and cloud regions.
4. **Ring 4 — at-risk targets:** assets in the same subnet/segment, rule, image/config, identity, or egress path with no errors confirmed yet.

Classify based on **evidence and dependency direction**. If API A calls DB B, a DB failure impacts A; however, B sitting in the same subnet as A does not prove B is affected. For suspected intrusion incidents, lateral-movement maps must separate "reachable path exists" from "traffic observed" and "compromise confirmed."

### 9.2. Impact scope matrix

| Subject | Impact level | Status | Evidence | Confidence | Owner |
| --- | --- | --- | --- | --- | --- |
| Branch A users | Unable to create orders | CONFIRMED_AFFECTED | Failed transactions and branch probes | High | Helpdesk |
| Branch B users | No errors reported yet | UNKNOWN | Not tested in same time window | Low | Helpdesk |
| API gateway | Receives requests, timeouts | CONFIRMED_AFFECTED | 504 access logs, upstream timing | High | Platform |
| Backend order-service | Inconclusive | SUSPECTED_AFFECTED | Gateway timeouts, missing server traces | Medium | Backend |
| Firewall zone BRANCH→APP | Signs of blocking | SUSPECTED_AFFECTED | Deny counters and matching-window logs | Medium | Network |
| DNS resolver | Returns valid records from test client | CONFIRMED_UNAFFECTED for tested query | Timestamped query/response | Medium | Infrastructure |

**Confidence is not an arbitrary percentage.** It can be defined as:

- **High:** multiple independent sources align, timestamps and vantage points are clear, and tests are reproducible.
- **Medium:** one or a few sources align, but hops are missing, logs are sampled, or reproduction failed.
- **Low:** based on indirect symptoms, topology guesswork, or stale data.

For business services, also record affected user counts, failed transactions, outage duration, and recovery priority. Never mechanically sum error counts or IP counts into "affected users": one user may retry repeatedly, and one NAT IP may represent an entire branch.

## 10. Phased investigation workflow

### Phase A — Triage and trace preservation

Upon receiving an alert:

1. Confirm whether the incident is ongoing, ended, or an unverified alert.
2. Record **UTC start time** and observation window, concrete symptoms, alert source, and service/business owner.
3. Tag initial scope and list unknowns explicitly.
4. Preserve logs, flow records, VPN/NAT sessions, configs/routes, and change history at risk of rotation or overwrite.
5. Align timestamp formats and asset naming across teams.

If intrusion is suspected, consider preserving evidence before altering routes, firewalls, or powering off hosts; yet during ongoing risk, incident command must balance containment against evidence retention per organizational procedure.

### Phase B — Inventory assets along the flow

Identify **entry points**, **target services**, **common paths**, **shared dependencies**, and owners. For each asset, record asset ID, time-anchored hostname/IP, role, zone, and confirmed/suspected/unknown status. Prioritize assets driving major business impact.

### Phase C — Isolate the failing segment

Run controlled checks from both a **failing point** and a **healthy point** within the same timeframe. For instance, if Branch A fails and Branch B succeeds, compare DNS answers, VPN routes, firewall policies, NAT mappings, LB targets, and application logs to spot the divergence.

Do not infer from a single `ping`: a host may block ICMP while HTTPS works fine. Use tests close to the failing protocol (e.g., TCP/TLS to the exact FQDN/IP/port, or an authorized health endpoint).

### Phase D — Check both forward and return directions

For each segment, verify:

- Did the packet reach the ingress interface?
- Was it forwarded out egress or handled at a proxy?
- If NAT or a proxy relayed the connection, what is the new tuple/ID?
- Did the target device receive the request/packet?
- Which boundaries did the response traverse, and where did it stop?

When packets "vanish," verify capture filters, interfaces, tunnels/namespaces, sampling, clock skew, and packet drops before blaming a device.

### Phase E — Update impact and coordinate

After each new finding, update the asset matrix, path diagram, statuses, confidence levels, and owners. Expand the blast radius only on solid grounds such as shared policy, shared dependency, observed matching errors, or lateral movement evidence. Communicate clearly what is **confirmed**, **suspected**, and **next to verify** to incident coordination.

## 11. Hands-on scenario: branch loses API connectivity over VPN

### 11.1. Description

Branch A uses subnet **10.12.6.0/24** and Branch B uses **10.12.7.0/24**. Both connect centrally over VPN to call an API at **10.40.1.20:443**, forwarded by a load balancer to backend **10.40.2.17:8443**.

After a segmentation policy update, Branch A users report timeouts while Branch B continues operating normally. You must identify **which assets are actually impacted** and **where packets stop** before deciding whether to roll back rules or investigate the backend.

~~~mermaid
flowchart LR
    A[Branch A<br/>10.12.6.0/24] --> VA[VPN A]
    B[Branch B<br/>10.12.7.0/24] --> VB[VPN B]
    VA --> F[Firewall BRANCH → APP]
    VB --> F
    F --> VIP[LB 10.40.1.20:443]
    VIP --> GW[API Gateway]
    GW --> APP[Backend 10.40.2.17:8443]
~~~

### 11.2. Hypothetical evidence set

| UTC observation | Source | Data | Meaning |
| --- | --- | --- | --- |
| 06:10 | API monitoring | Timeout rate from Branch A rises; B normal | Impact is segmented |
| 06:12 | VPN gateway | Both tunnels A/B up, counters rising | Tunnels active; does not prove API path healthy |
| 06:14 | Client A PCAP | SYN to 10.40.1.20:443, no SYN-ACK | Client fails to establish TCP |
| 06:15 | Firewall ingress | SYN from 10.12.6.25 observed | Branch A traffic reaches firewall ingress |
| 06:15 | Firewall egress | No matching SYN observed | Suspect firewall processing stage |
| 06:15 | Firewall deny log | Deny rule R-214 matches 10.12.6.0/24 → 10.40.1.20:443 | Evidence of policy blocking flow A |
| 06:16 | LB access/connection logs | No matching A attempts; B flows succeed | Consistent with A blocked before LB |
| 06:17 | Config inspection | New rule R-214 permits only 10.12.7.0/24 | Policy drift likely root cause |

Here, comparing Branch A vs B and inspecting **both sides of the firewall** is decisive. "VPN up" does not rule out a firewall block behind the tunnel. Logs and captures must be checked for time, interface, filters, and packet drops to avoid mis-correlating flows.

### 11.3. Asset classification outcome

| Asset/group | Status | Basis |
| --- | --- | --- |
| Subnet 10.12.6.0/24 users calling API | CONFIRMED_AFFECTED | Reproducible timeouts and telemetry |
| Subnet 10.12.7.0/24 users in test | CONFIRMED_UNAFFECTED for tested flow | Requests succeed in same window |
| Firewall policy R-214 | Strongly evidenced suspect domain | Deny log + config + two-sided PCAP |
| VPN gateway | Operational; no tunnel fault seen | Tunnels up and traffic reaches firewall |
| Load balancer/backend API | No intrinsic fault seen in this test | B works; A never reaches LB |
| Other services sharing rule R-214 | AT_RISK | Share same policy; need scope review |

**Conditional conclusion:** within 06:10–06:17 UTC, TCP/443 traffic from subnet A to the API VIP was blocked by firewall rule R-214. To fully confirm root cause, cross-check the change record and rule evaluation; after adjusting per change control, retest the same flow from A and audit sibling subnets sharing the policy.

**Do not conclude that the entire VPN failed, the backend was compromised, or the database was impacted**, as available evidence supports none of those claims.

### 11.4. Post-remediation verification

Following approved change management, the network team updates the policy for authorized sources without rushing to open an insecure "any-to-any" rule that destroys segmentation. After the change:

1. Test from subnet A to the exact FQDN/VIP/port, recording results and timestamps.
2. Confirm firewall logs shift from deny to allow for the valid flow; verify NAT/sessions.
3. Confirm LB and API gateway receive requests and backend responds properly.
4. Compare error metrics, latency, and transaction success before/after.
5. Audit shared subnets, rules, and routes to catch side effects.
6. Archive timeline, before/after configs, change decision, and incident closure evidence.

Branch A resuming operation is essential, but verify at the application protocol level—not just ping or VPN status.

## 12. When attack indicators appear: controlled scope expansion

For security incidents, "which assets are affected" also covers which hosts, accounts, or connections an adversary may have used:

- **Alerting asset:** first host or sensor recording the indicator.
- **Communicating assets:** endpoints with actual flows to/from that host in the relevant window.
- **Assets sharing identity/privileges:** workloads or systems sharing credentials, tokens, service accounts, or VPN keys.
- **Assets with reachable paths:** targets permitted by segmentation, firewall, or IAM policies.
- **Assets with confirmed behavior:** endpoint logs, auth records, or network traces showing matching events.

Never equate **reachable** with **compromised**. A successful TCP flow, an IDS alert, or a DNS lookup is only a signal to check; confirming compromise requires an appropriate chain of evidence. Use network segmentation maps and service identities to locate **possible propagation paths**, paired with EDR, authentication logs, proxy logs, and threat intelligence to classify them.

When suspecting command-and-control, data exfiltration, or lateral movement, document egress paths, DNS resolvers, proxies, NAT mappings, sources/destinations, timestamps, bytes, processes, and principals. Increasing monitoring or isolation must follow incident authority and coordination procedures to avoid destroying traces or causing out-of-scope outages.

## 13. Common mistakes that skew impact scope assessment

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| Using current IPs to interpret old logs | IPs get reassigned; pods/VMs churn | Query timestamped DHCP, cloud instance, NAT mappings |
| Reading only global system dashboards | One failing subnet/tenant gets averaged out | Break metrics down by region, subnet, route, tenant |
| Assuming subnet is healthy because one host is | Different DNS views, identities, routes, policies | Multi-point tests, representative sampling |
| Concluding no block due to empty firewall deny logs | Logging may be off, sampled, or blocked elsewhere | Check rules/counters and both sides of boundary |
| Assuming VPN tunnel up means all apps work | Tunnel is only part of the path | Verify routes, policies, NAT, return traffic, and apps |
| Treating silent traceroute hops as fault points | ICMP may be blocked or rate-limited | Correlate same-protocol flows/probes and device logs |
| Ignoring the return path | Asymmetric routes or stateful firewalls drop responses | Map both forward and return paths |
| Matching client and server PCAPs by TCP sequence | L7 proxies open new TCP connections | Join via logs, IDs, timestamps, and per-leg mappings |
| Concluding drop because packet isn't in capture | Wrong interface, single direction, offloading, capture loss | Verify placement, filters, counters, packet drops |
| Assuming a domain has only one IP | Split-horizon DNS, GeoDNS, dual stack, failover | Record answer/TTL/resolver by source and time |
| Confusing shared dependency with confirmed impact | Inflates blast radius, skews priorities | Label AT_RISK and verify before marking CONFIRMED |
| Immediately wiping/resetting configs on suspicion | Destroys sessions, evidence, introduces new faults | Preserve state/evidence and follow coordination flow |
| Treating flow log ACCEPT as end-to-end success | Flow logs reflect one point and may be sampled | Correlate sessions, application logs, responses |
| Ignoring clock skew | Broken timelines, mismatched flows/retries | Enforce UTC, NTP/PTP, explicit timestamp sources |

Additionally, automation from autoscaling, service discovery, CDNs, and cloud load balancing keeps topology in constant flux. Incident report maps should state **snapshot timestamp**, verification source, and confidence level rather than portraying a dynamic topology as static.

## 14. Asset and path tracking template

Use this template in incident tickets or response logs:

~~~text
INCIDENT ID: INC-EXAMPLE-003
Time (UTC): 2026-11-28 06:10 - investigating
Symptom: TCP/443 timeouts from Branch A to API VIP
Business impact: Branch A users unable to place orders

Source:
  Asset ID / Host: branch-a-client-25
  Observed IP: 10.12.6.25
  Zone / subnet: BRANCH_A / 10.12.6.0/24

Destination:
  Service: Order API
  FQDN: api.example.test
  DNS answer at test time: 10.40.1.20
  Port / protocol: 443 / TCP-TLS

Path:
  Client -> LAN -> VPN -> Firewall R-214 -> LB VIP -> API Gateway -> App
Return path: Not yet fully verified

Confirmed affected assets:
  - Client group in subnet A using Order API

At-risk / unknown assets:
  - Subnets sharing policy R-214
  - Services sharing this VIP

Evidence:
  E1: client PCAP, 06:14 UTC, shows SYN and retries
  E2: firewall ingress PCAP, 06:15 UTC, shows SYN
  E3: firewall deny log rule R-214, 06:15 UTC
  E4: successful flow from subnet B, 06:16 UTC

Current conclusion:
  - Strong basis that firewall rule R-214 blocks subnet A
  - No evidence of backend failure or whole-VPN outage

Missing data:
  - Check other subnets sharing the same rule
  - Verify return path and perform post-change test

Owner: Network on-call
Next steps: Audit rule scope, run controlled tests, update impact matrix
~~~

Update this record as new evidence arrives, including containment/recovery decisions and confidence levels. Never enter **"unaffected"** for untested assets.

## 15. Exit criteria for the scoping step

Before moving from scoping to root-cause remediation or recovery, check:

- [ ] Symptoms, UTC window, detection source, business impact, and owner are documented.
- [ ] Asset list uses sufficiently stable identifiers with incident-time IP/hostname/instance mappings.
- [ ] A table of **CONFIRMED_AFFECTED / SUSPECTED_AFFECTED / AT_RISK / CONFIRMED_UNAFFECTED / UNKNOWN** includes justification for every row.
- [ ] Entry points, logical targets, resolved IPs, ports/protocols, and involved network zones are identified.
- [ ] **Request and response** paths are mapped, noting where NAT, VPN encapsulation, TLS termination, firewall policy, load balancing, and proxies alter data.
- [ ] Required telemetry sources are correlated: flow/firewall/VPN, DNS, proxy/LB, and application logs, with controlled PCAP where needed.
- [ ] Competing hypotheses have been tested, including bad DNS, lost routes, policy denies, return-path faults, and slow backends.
- [ ] Observed evidence, blind spots, sampling/capture loss, clock skew, and confidence levels are clearly stated.
- [ ] Shared dependencies and blast radius are evaluated; critical services are prioritized without equating reachability with compromise.
- [ ] Next owner, recovery verification criteria, and impact-matrix update plan are in place.

Accurately identifying **affected assets and paths** narrows scope with data: start from user symptoms, trace asset identities, reconstruct bidirectional flows across every boundary, and correlate telemetry sources. When every claim is anchored to time, vantage point, and confidence, the response team can select precise fixes, preserve evidence, and curb unintended disruption.
