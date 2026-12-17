# Reconciling Provider Path Analyzers with Live Traffic

A network engineer runs a cloud provider's connectivity analyzer, sees **reachable**, yet the application still reports `Connection timed out`. Another finds a flow-log `ACCEPT` record and concludes "the network is completely fine," while the application team sees HTTP `503` from the load balancer. These three results **do not necessarily contradict one another**: they describe different observation layers, potentially at different timestamps, addresses, or connection legs.

A **configuration-based path analyzer** answers questions like: "Given the modeled source, destination, protocol, and configuration state, does a valid route/policy path exist?" Flow logs describe **observed and recorded traffic at one point**; packet captures reveal which packets actually appeared on the captured interface or network namespace; and the application reveals whether **TCP/TLS/HTTP/gRPC and business logic** completed. Every evidence source has its own scope, latency, sampling, and limitations.

This lesson belongs to the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module, focusing on the workflow from symptoms and blast radius to DNS, IP/routing, TCP, TLS, and HTTP—using measurements, packet captures, and logs to isolate causes, **never** modifying routes, firewalls, or gateways by guesswork.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish findings from **configuration/reachability analyzers**, route/policy inventories, **flow logs**, packet captures, and application logs.
2. Interpret results and limits of **AWS VPC Reachability Analyzer**, **Azure Network Watcher**, and **Google Cloud Network Intelligence Center Connectivity Tests**.
3. Explain why `reachable`, `allowed`, or `ACCEPT` **does not prove** TCP/TLS/HTTP connectivity succeeded.
4. Specify a complete flow by source/destination IP, port, protocol, NIC, route domain, IPv4/IPv6, timestamp, and direction.
5. Correlate pre-NAT/post-NAT addresses, load balancer/proxy client legs and backend legs, and paths through Internet Gateways, NAT, private endpoints, peering, transit, and VPNs.
6. Select the exact observation points to determine whether SYN left the client, reached the server, and whether SYN-ACK returned or triggered RST/timeout.
7. Understand differences among **AWS VPC Flow Logs**, **Azure virtual network flow logs**, and **Google Cloud VPC Flow Logs**, alongside firewall, NAT, load balancer, and application logs.
8. Separate **configuration-based** analysis from **active connectivity tests / live data-plane analysis** where actually supported—avoiding lumping every tool into "static simulation."
9. Build a controlled diagnostic workflow documenting timelines, observation scope, hypotheses, and data gaps.
10. Propose narrow, evidence-backed changes with canaries, rollback, and negative controls instead of testing by opening wide firewall rules.

Ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` and hostname `api.example.com` are documentation examples, not live hosts to probe. Private range `10.42.0.0/16` and resource IDs in this lesson are hypothetical; replace with **authorized** data during real incident investigations. CLI syntax, output fields, and analysis capabilities vary by version/region/service—always consult current tool help and live configuration when running commands.

## 2. Two Pictures: Configured Path vs. Live Traffic Path

### 2.1. Expected Path per Control Plane

~~~mermaid
flowchart LR
  SRC["Source VM / virtual NIC"] --> ROUTE["Effective route / subnet"]
  ROUTE --> NEXT["Next hop: local, NAT, firewall, peering"]
  NEXT --> ACL["SG / NSG / NACL / firewall policy"]
  ACL --> DEST["Target VM / endpoint"]
  CP["Reachability / path analyzer"] -. "Models supported topology + routes + policies" .-> ROUTE
~~~

An analyzer can flag a missing route, deny rule, wrong next hop, or configuration condition blocking the path **in its model**. Yet it usually **does not execute real application requests**, cannot know which port a process binds, whether a server is overloaded, or whether a TLS cert mismatches. It also models **only resource types and conditions supported by the tool**, so you cannot assume every proxy, hybrid appliance, dynamic policy, or traffic-inspection rule is covered.

### 2.2. Actual Path When Traffic Flows

~~~mermaid
flowchart LR
  APP["Application socket"] --> VM["Guest route / source IP"]
  VM --> NIC["Virtual NIC"]
  NIC --> FW["Cloud dataplane / policy"]
  FW --> NAT["NAT / LB / NVA if present"]
  NAT --> WAN["Underlay / Internet / private link"]
  WAN --> PEER["Destination socket / proxy"]
  PEER -. "Reply path may differ" .-> NIC
  FLOW["Flow logs"] -. "Metadata at capture point" .-> FW
  PCAP["PCAP"] -. "Packets seen on captured interface" .-> NIC
  LOG["App/TLS/HTTP logs"] -. "Protocol and business outcome" .-> PEER
~~~

Real packets may diverge from the assumed path because DNS picked a different IP, a different source NIC was used, the app uses a proxy, Service load balancing chose another endpoint, flows underwent SNAT, routing changed after the snapshot, or the dataplane is saturated. A VM packet capture also **cannot see every virtual hop** inside the cloud fabric.

### 2.3. Proper Relationship Across Evidence Sources

| Source | Can support concluding | Does not prove on its own |
| --- | --- | --- |
| Effective routes + analyzer | Modeled path routes/next hops/policies and predictable blockers | Real packets were sent; app listening; HTTP 200 |
| Cloud flow logs | Metadata of logged flows/packets at supported points; action/direction/timing per schema | Individual SYN/SYN-ACK packets, payload, TLS cert |
| Guest packet capture | SYN, SYN-ACK, RST, retransmissions, and payloads visible on interface | What all virtual hops did; packet absence on other interfaces |
| NAT/firewall/LB metrics & logs | Translations, policy verdicts, capacity, target selection, upstream errors | Whole network healthy beyond logged flows |
| Active probe from client | DNS/TCP/TLS/HTTP result for exact vantage, target, deadline | All users/nodes/regions and peak hours pass |
| Application tracing | Actual destination, request ID, backend outcome, retries/timeouts | Exactly which gateway/route dropped without packet evidence |

There is no single status called "network OK" for every request. Always qualify **subject, destination, protocol, timestamp, and proof level**.

## 3. Ask the Right Questions Before Running Any Analyzer

### 3.1. Define the Flow by 5-Tuple and Context

A specific TCP connection can be identified by:

~~~text
Timestamp UTC:       2026-12-08T09:00:00Z (example)
Source VM/NIC:       vm-app-a / nic-app-a
Source private IP:   10.42.10.25
Source TCP port:     51834
Destination IP:      203.0.113.80
Destination port:    443
Protocol:            TCP
Address family:      IPv4
Application URL:     https://api.example.com/health
Source subnet:       10.42.10.0/24
Expected next hop:   egress NAT / firewall per topology
Actual selected DNS: 203.0.113.80
Proxy present?:      must verify
~~~

A path-analyzer configuration may ask only for **source resource, destination resource/IP, protocol, and destination port**, whereas flow logs/PCAPs also record the source port. **Do not invent a source port for an analyzer** if the product doesn't take that field; yet when correlating with live traffic, the source port is essential to the tuple and NAT mapping.

### 3.2. Target by Hostname Is Not the True Destination IP

`api.example.com` can return A/AAAA, CNAME to CDN/edge, split-horizon private IPs, or multiple backends. If the analyzer targets `203.0.113.80:443` while the app actually calls `203.0.113.81:443`, the two results **are not the same flow**. DNS resolvers, HTTP CONNECT proxies, or service meshes can also cause a **different process** to perform DNS and open TCP.

First capture the **actual remote IP** from app logs, sockets/PCAPs, or probes from the exact source. Across multiple IPs, compare each IP individually while keeping hostname/SNI for HTTPS.

### 3.3. The Source Resource Is Not Always the Source IP

A VM may have multiple vNICs, secondary IPs, or policy routing. A Kubernetes Pod on an EC2/GCE VM has a PodIP, while cloud flow logs at the node may see a NodeIP or outer tunnel address. A NAT gateway or L7 proxy can rewrite source IP/port. Thus an analyzer from a **VM NIC** and a probe from a **Pod in another namespace** may not share path or identity.

### 3.4. Same Time, Same Route and Policy Revision

An analyzer run at 10:00 tests the **current configuration**; a PCAP from an 09:10 outage reflects traffic at that earlier moment. If the team edited a route at 09:30, you cannot say "reachable analyzer at 10:00 disproves the 09:10 TCP timeout." Track config change history/route-association revisions, UTC clocks, log ingestion lag, and packet timestamps.

## 4. Four Interpretation Layers

### 4.1. Layer 0 — Are Addresses and Configuration Valid?

Do DNS and route lookups yield valid destination addresses, source NIC, subnet/VPC/VNet route domain, next hop, and policies? Analyzers excel at spotting **configuration blockers** at this layer.

### 4.2. Layer 1 — Did the Dataplane Actually Forward Packets?

Flow logs/PCAPs/counters answer: did SYN leave the client, reach the gateway, pass firewalls, hit the server, and did return SYN-ACK reach the client? A route listed as reachable can still fail packet delivery if the gateway/switching dataplane, NAT state, interface, or backend is overloaded.

### 4.3. Layer 2 — Did TCP/UDP/TLS Succeed?

TCP port connectivity requires SYN/SYN-ACK/ACK or equivalent; never substitute ICMP ping. UDP has no TCP handshake; test with protocol-native clients/probes (UDP DNS, QUIC, custom apps). TLS also checks certificates, hostname/SNI, ALPN, and mTLS/trust.

### 4.4. Layer 3 — Did the Application Return the Expected Outcome?

HTTP 200/2xx with a valid body, gRPC `grpc-status=0`, and business outcomes differ from passing TCP connect. HTTP 401/403/404/429/502/503/504 are **responses from an L7 responder**; root cause may lie in auth, WAF, proxies, backend health, databases, the app, or **a different downstream network leg**.

~~~text
Route analyzer: reachable
   + Flow log: ACCEPT
   + TCP connect: True
   + TLS verified: True
   + HTTP 503: FAIL business

=> No contradiction: client -> edge works,
   edge -> healthy backend or app is failing.
~~~

## 5. AWS VPC Reachability Analyzer: What Does It Check?

### 5.1. Nature of the Analysis

**AWS VPC Reachability Analyzer** evaluates paths across supported AWS network configurations to see whether a path appears reachable or identifies blockers for the chosen source, destination, protocol, and port. It helps inspect security groups, NACLs, route tables, gateways, peering/transit, and supported resources/path types; exact coverage depends on resource, region, features, and release. **It does not actively send TCP SYN packets and does not replace packet captures or application `curl` tests.**

A `reachable` result should be stated as:

> "Within the analyzed AWS configuration model for the selected source/destination and protocol/port, no path-blocking condition was detected across supported components."

Never interpret it as "the EC2 service is definitely listening on that port" or "live traffic traversed every hop."

### 5.2. Inspecting Source, Destination, and Intermediate Components

During analysis, confirm:

- Does the source **EC2 instance, ENI, or supported resource** match the exact NIC the application uses?
- What is the destination (IP/resource/VPC endpoint/LB), IPv4 vs. IPv6, and port/protocol?
- Does network scope cover the exact account, VPC, peering/transit attachments, and effective rules?
- Which route targets/SGs/NACLs appear in the reported path; are any components unsupported or skipped?
- Is the analysis status **`reachable`, `unreachable`, `unknown/unsupported`, or execution error**—never collapse missing data into true/false.

Path/analyzer APIs can return component-by-component details, explanatory blockers, and modeled forward/return relevance; **never assume every listed entry corresponds to a physical packet hop**.

### 5.3. Read-Only AWS CLI Examples

~~~bash
# Read-only; replace region/account and authorized path ID.
aws ec2 describe-network-insights-paths \
  --network-insights-path-ids nip-EXAMPLE \
  --region REGION

aws ec2 describe-network-insights-analyses \
  --filters "Name=network-insights-path-id,Values=nip-EXAMPLE" \
  --region REGION

# Cross-check subnet/route/NIC config at the same timestamp.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE \
  --region REGION
~~~

`nip-EXAMPLE`, `vpc-EXAMPLE`, `eni-EXAMPLE`, and `REGION` are placeholders, **not valid IDs**. Call only APIs permitted to your principal; do not create or start new analyzer jobs in production without approval, as they may incur charges or change-process requirements. Fields/filters can vary by CLI version; consult `--help` on your installation if flags differ.

### 5.4. Common Analyzer Findings

| Analyzer result | Live verification needed |
| --- | --- |
| Route missing/blackhole | Effective subnet routes, target/attachment state, actual source subnet |
| Modeled SG/NACL deny | Matched rule, exact source/dest port and return port, flow-log action |
| Reachable | Client packet capture; TCP server listener; NAT/LB health and TLS/HTTP |
| Unable to analyze part of path | Alternate tools or telemetry on unsupported/hybrid appliances |
| Path changed after run | Pull config timeline, re-run on exact scope, align UTC |

If the model says `unreachable` while live app traffic works, check whether the app calls a **different destination**, uses a **different proxy/NAT/Internet path**, the output is from another timestamp, or the analyzer lacks full modeling for a newer networking feature. Never declare the tool broken from a single test without confirming identical flows.

## 6. AWS VPC Flow Logs: Observing Traffic Within Log Scope

### 6.1. A Flow Record Is Not a PCAP

VPC Flow Logs record **traffic metadata** on supported resources (VPC, subnet, ENI) including src/dst IPs, ports, protocol, action, timestamps, and optional fields per format. A record summarizes traffic over an **aggregation interval**, not one TCP packet or a complete connection. Data incurs delivery lag and can have gaps due to `log-status` or collection constraints.

**Absence of records** does not prove absence of packets: logging may be disabled, attached to the wrong ENI, un-published for that interval, sampled/limited, an excluded traffic type, or routed away from the watched scope.

### 6.2. Fields to Correlate

| Field / group | How to use |
| --- | --- |
| Interface/VPC/subnet identifier | Confirm exact resource/vantage of source VM, NAT/LB, or backend |
| Source/destination IP and ports | Match tuple, accounting for pre-/post-NAT or proxy |
| Protocol number | TCP/UDP/ICMP differ; never use TCP/443 to prove UDP/443 |
| Start/end UTC and aggregation | Align with app error window and config updates |
| Action/acceptance | Policy verdict at logging point, **not application success** |
| Flow direction, packet src/dst (if enabled/supported) | Helps spot flows with translated addresses |
| Bytes/packets | Shows countable traffic; hides TLS/HTTP payload |
| Log status | Detects missing/skipped/nodata conditions where supported |

### 6.3. How Should `ACCEPT` and `REJECT` Be Interpreted?

An `ACCEPT` record indicates traffic was logged as **permitted at the corresponding policy/observation point**, without proving packets completed the return path, NAT holds state, the target listens, or HTTP returned 200. A matching `REJECT` helps pinpoint a blocker, yet verify the exact interface/direction/rule: never match a `REJECT` from another source port to the failing request.

### 6.4. Flow Path Example Across NAT and LB

~~~text
Guest VM capture:
  src=10.42.10.25:51834 -> dst=203.0.113.80:443

Managed NAT telemetry or logs:
  pre-NAT source 10.42.10.25:51834
  translated source NAT_PUBLIC_IP:42019 (if mapping log exists)

Remote load balancer frontend:
  src=NAT_PUBLIC_IP:42019 -> dst=203.0.113.80:443

LB -> backend is a different flow if proxy terminates/re-originates TCP:
  src=LB_PRIVATE_IP:ephemeral -> dst=10.99.20.40:8080
~~~

**Do not assume VPC Flow Logs capture full translation mappings**, especially with managed NAT or L7 proxies. Use NAT connection logs/metrics or LB/backend traces suited to the architecture. When NAT alters source ports, **never** string-search one unchanging tuple across every hop.

### 6.5. Why Logs Look Clean While the App Still Fails

- SG/NACL permits TCP SYN, yet destination service isn't listening → RST.
- Firewall allows outbound, yet return path/NAT mapping fails.
- NAT port allocation/idle timeout/connection pressure hits only at specific times/loads.
- Packets reach LB frontend, yet no backend passes health checks → HTTP 503.
- TCP/TLS pass, yet application authorization returns HTTP 403.

VPC Flow Logs narrow down **stage and policy**; they do not replace `ss`, app logs, PCAPs, or synthetic HTTP probes.

## 7. AWS: Traffic Mirroring, Firewall Logs, and Supplemental Telemetry

### 7.1. ENI Traffic Mirroring for Live Packet Observation

To confirm SYN/SYN-ACK/RST, DNS queries, retransmissions, or TLS records, **VPC Traffic Mirroring** can copy traffic from supported ENIs/targets/filters to a collector—**different** from VPC Reachability Analyzer (sends no packets) and Flow Logs (metadata only).

Conditions:

- Source, instance/ENI type, mirror target, filters, and region must be supported.
- Mirror sessions can filter, truncate, or sample and face bandwidth/resource limits; verify settings before claiming every packet was captured.
- Collectors may see **inner or outer traffic** depending on capture point and encapsulation; do not expect decoded backend flows if tapping another NIC.
- Creating mirror sessions incurs cost, network load, and data-exposure risk; require permissions, time limits, retention, security policy, and approval.
- An ENI lacking mirror support still allows guest `tcpdump`, firewall/LB logs, host metrics, or synthetic tests.

**Mistake:** Seeing no return SYN-ACK in a source ENI PCAP and blaming gateway X for dropping it. That shows only that the return packet **did not appear on that ENI within that window and filter**, unless intermediate hops corroborate.

### 7.2. Firewalls, NAT Gateways, and Load Balancers Are Separate Vantages

| AWS telemetry | What it can verify | Limitations |
| --- | --- | --- |
| VPC Flow Logs | Flow metadata across supported VPCs/subnets/ENIs | No HTTP body, not a PCAP |
| AWS Network Firewall logs/metrics | Matched rules/actions, policies, inspection errors within firewall scope | Misses flows bypassing firewall or app behavior |
| NAT Gateway CloudWatch metrics & available telemetry | Connections, port allocation/drops/capacity per available metrics | Does not necessarily give full NAT 5-tuple mappings |
| ALB/NLB access/connection/target health logs & metrics | Frontend/backend status, targets, health, timing per LB type | Fields/features differ between ALB and NLB; not per-packet |
| EC2 guest packet capture | Packets on vNIC/namespace and OS TCP state | Cannot see inside the AWS fabric |
| CloudTrail / config history | Who modified network resources and when | Does not prove traffic actually flowed |

Match the **exact request** via timestamps, destination target, and trace/request IDs when present. If Network Firewall logs `DENY` while the app gets HTTP 200, they may reflect two different paths, protocols, routes bypassing the firewall, or different requests.

### 7.3. Analyzing Paths to a Firewall Appliance

Reachability Analyzer can flag blockers in **supported AWS config**, yet a self-managed EC2 firewall appliance has its own rules, conntrack, guest routes, and inspection logic. "Reachable to NVA ENI" **does not guarantee** the NVA has IP forwarding enabled, permits policy, or forwards to the destination. Check appliance captures/OS routes/firewall verdicts, return paths, and NAT state.

### 7.4. AWS Reachability Analyzer Does Not Replace Runtime Checks

Failures triggered only by NAT port exhaustion, conntrack pressure, ENI packet drops, node CPU saturation, or non-listening target processes cannot be ruled out by static analysis. Pair **real-time counters/app errors** with route/policy analysis. If the analyzer reports unreachable at rule X while the app currently works, compare 5-tuples, IPv4/IPv6, source NICs, and timestamps—never toggle rule X blindly just because resource names look similar.

## 8. Azure Network Watcher: What Does IP Flow Verify Check?

### 8.1. IP Flow Verify Primarily Evaluates NSG Rules

In Azure, **Network Watcher IP flow verify** evaluates inbound/outbound traffic on a VM NIC by local/remote IP, port, and protocol to report which **NSG rule** allows or denies within supported scope. It returns the matching rule/verdict, which is valuable when multiple NSGs attach to subnets and NICs.

**What it does not prove:** that a route to the destination exists; that an NVA forwards properly; that a service is listening; that Azure Firewall permits it; that the return path works; or that TLS/HTTP succeeds. `Access=Allow` reflects **NSG evaluation for the described flow**, not a live TCP SYN.

### 8.2. CLI Test Example (Not Live App Traffic)

~~~bash
# Sample command; use authorized real VM/RG, source/dest, and subscription.
az account show

az network watcher test-ip-flow \
  --resource-group RG \
  --vm VMNAME \
  --direction Outbound \
  --protocol TCP \
  --local 10.42.10.25:51834 \
  --remote 203.0.113.80:443
~~~

Command names, flags, and VM/RBAC requirements depend on Azure CLI/Network Watcher versions; inspect `az network watcher test-ip-flow -h` and live effective NSGs. This evaluates rules—**never call it a TLS test or live HTTP request**.

### 8.3. Why Can NSG Show Allow While TCP Times Out?

~~~text
IP flow verify:    Allow (NSG)
VM guest SYN:      10.42.10.25 -> 203.0.113.80:443
Effective route:   0.0.0.0/0 -> NVA 10.42.1.10
NVA firewall log:  DENY per custom policy
Application:       TCP connect timeout
~~~

No contradiction. NSGs permitted the flow at evaluated NSG points; an **independent appliance/next hop** blocked it downstream. Without the NVA verdict, it remains a hypothesis; verify with guest PCAPs, effective routes, and NVA traffic logs.

### 8.4. Inbound Return Ports Are Easy to Mis-Specify

A client calling TCP/443 uses an ephemeral source port, e.g., 51834. Configuring IP flow verify with swapped local/remote ports or wrong direction checks a **different flow** from the real response. NSGs are normally stateful, while downstream NACLs/appliances/firewalls may behave differently. Record **post-NAT** source/destination and actual direction before comparing verdicts.

## 9. Azure Network Watcher: Next Hop and Effective Routes

### 9.1. Next Hop Is a Configuration-Based Route Prediction

**Next hop** predicts the routing step from a VM/source IP toward a destination IP in Azure's model. It identifies next-hop types such as `VirtualNetwork`, `VirtualAppliance`, `Internet`, gateways, or custom routes where supported, without proving packets clear an NVA/firewall or app.

Azure CLI example:

~~~bash
az network watcher show-next-hop \
  --resource-group RG \
  --vm VMNAME \
  --source-ip 10.42.10.25 \
  --dest-ip 203.0.113.80
~~~

When a guest has multiple NICs/IPs, pick the **exact source IP matching the app socket**. Next hop analyzes one specific destination IP; if the app uses a proxy or AAAA, results for `203.0.113.80` do not reflect the live app path.

### 9.2. Reading the NIC's Effective Route Table

~~~bash
# Read-only NIC and effective routes/NSGs per RBAC.
az network nic show \
  --resource-group RG --name NICNAME

az network nic show-effective-route-table \
  --resource-group RG --name NICNAME

az network nic list-effective-nsg \
  --resource-group RG --name NICNAME

az network vnet subnet show \
  --resource-group RG --vnet-name VNET --name SUBNET
~~~

Azure combines **system routes, user-defined routes (UDRs)**, and potentially BGP routes. A UDR route table created in the portal yet **not attached to the source subnet** does not affect the VM. Effective routes may point to a Virtual Appliance/NVA whose guest OS rules and IP forwarding sit outside Next Hop's visibility.

### 9.3. Example: Analyzer Predicts Rightly Yet Flows Never Arrive

~~~text
NIC effective route:
  10.99.0.0/16 -> VirtualAppliance 10.42.1.10

Next hop:
  VirtualAppliance 10.42.1.10

Guest VM capture:
  TCP SYN leaves source NIC

NVA capture:
  SYN arrives, no egress SYN due to IP forwarding/rule deny

Destination VM:
  Receives no SYN
~~~

Next hop can be 100% accurate while packets stop inside the NVA. Edit subnet routes only when evidence proves routing is wrong; if the NVA lacks forwarding or intentionally denies, the issue lies downstream.

### 9.4. Azure NAT Gateway Differs from AWS-Style Route Targets

Azure NAT Gateway typically **associates with a subnet** to provide outbound SNAT per policy rather than appearing as an AWS-style UDR `0.0.0.0/0 -> NAT Gateway ID`. Inspect both Internet next hops and NAT associations per Azure semantics. Next Hop returning `Internet` **does not rule out** Azure NAT Gateway SNAT, nor prove NAT public IPs/ports have sufficient capacity.

## 10. Azure Connection Troubleshoot and Connection Monitor

### 10.1. Not All Network Watcher Features Are Static-Only

**Connection troubleshoot** can execute **actual connectivity probes** between a supported source resource and destination IP/FQDN/port per configuration, returning path diagnostics. **Connection Monitor** can run periodic probes across configured endpoints and store historical results.

Key point: when actively sending probes, the tool yields **live probe traffic evidence**, not pure static route reasoning. Even so, it **is not equivalent** to requests from the real application process if source identity, TCP options, DNS resolver, TLS config, proxy, subnet, region, or timing differ.

### 10.2. Match the Exact Source Resource

~~~text
Production app source:
  VM app-a, NIC 10.42.10.25, proxy enabled
  Requests https://api.example.com/v1/order via HTTP CONNECT

Connection troubleshoot configured:
  VM jumpbox-b, NIC 10.42.50.20, direct TCP/443
  Destination 203.0.113.80

Result of probe:
  TCP success from jumpbox-b
~~~

This result proves only that probes **from `jumpbox-b` to the target** work; it does not prove `app-a` via proxy has permissions, DNS picks the same IP, or the order API returns 200.

### 10.3. Questions When Reading Probe Results

- Where did the probe originate? Which VM/agent/subscription and NIC?
- Which hostname, IP, port, and protocol did it target? Where did DNS resolve?
- Are firewalls, NATs, proxies, or Service Mesh intercepting differently from the app?
- Did the probe test TCP handshake, ICMP, HTTP, or something else? Did it verify TLS certificates?
- Do timestamp and frequency match the outage? A passing morning check does not rule out peak-hour failures.
- Does the system sample loss/latency? Do probe timeouts match app deadlines?

### 10.4. Using It Effectively

Correlate Connection Monitor with app traces: if synthetic probes from the app subnet show loss at the exact hour app 5xx spikes, suspect a shared network path. If probes stay green while the app fails, compare **request type, source/identity, endpoint, cache, proxy, backend, and load** before blaming the tool.

## 11. Azure Virtual Network Flow Logs and Packet Captures

### 11.1. VNet Flow Logs Provide Scoped Metadata

Azure supports flow telemetry including **virtual network flow logs** and some **legacy NSG flow logs** setups depending on environment/lifecycle. Never assume schemas, creation support, or retention match between the two, or rely on outdated guides. Verify the exact logging resource, collector, storage, Traffic Analytics, and live schema fields.

Flow records report source/destination, protocol/port, direction, policy decision/state, and volume per schema—**they are not PCAPs**. If records are missing, check ingestion lag, collector coverage, aggregation, NSG/VNet scope, and the actual flow path.

### 11.2. Azure Firewall / NVA Logs as a Supplemental Vantage

If a UDR routes packets through Azure Firewall or an NVA, traffic may be blocked by firewall policies **after NSG allow**. Firewall logs covering network/application rules, DNS proxy, DNAT/SNAT, and session state bridge the gap. An NSG Allow cannot refute a matched firewall Deny for the same flow/timestamp.

### 11.3. Network Watcher Packet Capture

Network Watcher supports packet captures on eligible VMs per permissions and config. Captures create artifacts, consume storage/compute/bandwidth, and expose sensitive data—**never start broad production captures blindly**. Scope exact source, duration, filters (IP/port/protocol), and minimal storage access.

Seeing SYN leave a VM capture **does not prove** packets reached the next-hop NVA or destination. Pinpoint drops using captures/flow logs on **both sides of the suspect hop** aligned by timestamp and post-NAT 5-tuple.

### 11.4. Evidence to Place Side by Side

| Azure source | What it tells you | What is missing |
| --- | --- | --- |
| IP flow verify | Modeled NSG verdict for flow | Unknown routes/NVAs/listeners |
| Next hop + effective routes | Route direction per Azure config | Does not confirm packet delivery |
| Connection troubleshoot | Result of active connectivity probe on supported source/target | Not a full app transaction |
| Connection Monitor | Probe trends where configured | Does not represent all clients |
| Virtual network flow logs | Scoped flow metadata collected | No per-packet timeline |
| Azure Firewall/NVA logs | Verdict when flow hits firewall | Misses bypasses/alternate paths |
| Guest/Network Watcher PCAP | Packets at captured VM/interface | Cannot see whole fabric |
| App/LB logs | Service/HTTP/TLS outcome and selected upstream | Doesn't show which route dropped |

## 12. Google Cloud Connectivity Tests: Configuration and Live Data Plane

### 12.1. Do Not Lump All Connectivity Tests into Static-Only

**Google Cloud Network Intelligence Center Connectivity Tests** analyze paths between endpoints across supported Google Cloud topologies and configs. For certain supported source/destination combinations and features, they can also perform **live data-plane analysis** via active probing. Distinguish clearly in the output:

- **Configuration analysis:** infers the path from modeled VPC routes, firewall rules/policies, forwarding/peering/VPN, and service-specific behaviors.
- **Live data-plane analysis (when present):** reflects live probes sent by the tool across supported paths at test time.
- **No live probe / unsupported:** result reflects static config modeling within tool coverage only—never assume probes ran.
- **Live probe pass** covers only the probed endpoint/port/protocol, not HTTP/gRPC business calls from every app instance.

Capabilities, endpoints, and output fields evolve across network types; read the trace/coverage details of the **executed test** rather than generalizing from the product name.

### 12.2. Reading Sources, Destinations, and Routes Under the GCP Model

Google Cloud VPC routes do not follow AWS's "one route table attached per subnet" model. Route applicability depends on network, region, priority, instance tags/service accounts, policy-based routes, dynamic routing, route type, and next hop. **Configuration analysis must target the source VM's exact network interface/VPC**, not a nearby CIDR subnet.

A connectivity test to a VM checks GCP-managed components; firewalls/NVAs or on-prem networks outside coverage require external logs/captures. A `Drop` state citing a firewall rule is a **configuration prediction** unless corroborated by live evidence.

### 12.3. Read-Only CLI to Inspect Existing Tests

~~~bash
# Read-only within an authorized project. Test IDs are illustrative.
gcloud config get-value project

gcloud network-management connectivity-tests list \
  --project PROJECT

gcloud network-management connectivity-tests describe TEST_NAME \
  --project PROJECT

gcloud compute instances describe VMNAME \
  --zone ZONE --project PROJECT \
  --format='json(networkInterfaces)'

gcloud compute routes list --project PROJECT
~~~

Verify flags, `gcloud` version, and IAM permissions in your environment; `PROJECT`, `TEST_NAME`, `ZONE`, and `VMNAME` are placeholders. Creating/running new tests uses APIs, quotas/costs, and resource permissions; do so only under authorization, noting read commands do not run probes automatically.

### 12.4. Example: Configuration Reachable Yet App Requests Fail

~~~text
Connectivity Test configuration analysis:
  Source = app-vm-a, destination = backend-vm-b, TCP/443
  Result = Reachable in modeled GCP path

Live data-plane analysis:
  Not performed / unsupported for this selected path (example)

Guest packet capture:
  SYN emitted, SYN-ACK returns, TCP established

App:
  TLS certificate for backend-vm-b does not match api.example.com
  HTTPS fails before HTTP
~~~

Route/firewall paths and TCP both succeed, yet TLS identity fails. Analyzer results never disprove errors **above TCP**. Even if a live probe passes on a different port or source, avoid merging it with the failing request.

### 12.5. Configuration Unreachable While the App Works?

The operator may have picked the **wrong VM NIC**, wrong destination IP, an internal FQDN the app resolves differently, a test stale after a route update, or the app connects through an **HTTP proxy** rather than dialing the origin directly. A network feature may also fall outside the tool's modeling coverage. Verify each hypothesis via sockets, PCAPs, selected IPs, and traces—never call config analysis broken solely because "the app currently loads."

## 13. Google Cloud VPC Flow Logs and Firewall Rules Logging

### 13.1. VPC Flow Logs Are Sampled/Aggregated Telemetry

Google Cloud **VPC Flow Logs** report flow metadata within enabled scopes with configurable sampling, aggregation, and metadata enrichment. A record is not an individual packet; sampling rates, aggregation intervals, supported resources, and log filters can omit flows.

When comparing against PCAPs, record:

- Exact VPC/subnet/interface/resource where logs are enabled under current capabilities.
- Sampling/aggregation/reporting settings and delivery lag.
- Protocol, source/destination IP/port, and flow direction.
- VM name, VPC, subnet, region/zone, instance ID, and metadata enrichment (if enabled).
- **At which layer** Cloud NAT, load balancer, VM, or GKE Pod traffic is logged; PodIPs may be SNATed ahead of logging.
- Whether the UTC query window covers the outage and accounts for ingestion lag.

**"Flow Logs show no traffic ⇒ client sent no packets" is invalid** without verified logging coverage, sampling, and vantage.

### 13.2. Firewall Rules Logging Adds Policy Verdicts

Google Cloud VPC firewall rules/policies can log allow/deny matches depending on policy type, rule, and logging config. A **matched deny log** for exact source/destination/port/time helps pinpoint policy; however, if packets route to an NVA or external service outside that rule's enforcement, a GCP firewall allow does not guarantee backend delivery.

When reading logs, look beyond the rule name: confirm priority, action, direction, network, target tags/`serviceAccounts`, source ranges, protocol/port, address family, and any **effective hierarchical policies**.

### 13.3. Cloud NAT Logs and Metrics

For VMs without external IPs, **Cloud NAT** handles eligible outbound flows alongside default internet gateway routing under GCP semantics. Cloud NAT is not an AWS-style `0.0.0.0/0 -> nat-id` route target. When config analysis shows a valid Internet route yet the app times out, check:

- Does NAT config cover the right VPC/subnet/source IP ranges and region?
- External address/port allocation and connection/dropped-packet metrics.
- Is NAT logging enabled for the right events; does it include pre-/post-NAT tuples or metadata to correlate?
- Does the egress firewall allow the flow?
- Does the destination server allowlist the NAT's public egress IP?
- Do failures vary by destination IP/port, connection churn, or peak hours?

A small passing active probe does not rule out NAT port exhaustion **appearing only under load**. Gather metrics, error rates, time windows, and controlled reproductions—never add NAT public IPs indiscriminately.

### 13.4. Rule Logs Are Not Route Proof

Even if VPC firewall logging logs `ALLOW`, packets may miss the backend due to routes, next hops, LBs, NAT, return paths, or missing listeners. If Firewall Logging shows `DENY` from a Pod's post-SNAT NodeIP, correlate Pod→Node/NAT mapping before writing PodIP policies. Cloud audit/config logs and data-plane logs serve different purposes—never interchange them.

## 14. Google Cloud Packet Mirroring and Other Vantages

### 14.1. Packet Mirroring for Live Traffic at Supported Sources

Google Cloud **Packet Mirroring** copies traffic from supported VM/NIC sources to collectors per mirror policies, filters, and target infrastructure. It is a live observation tool, not a routing tool. Do not assume every traffic class, interface type, or managed service can be mirrored; verify coverage, limits, region, and permissions.

**Security:** mirrored packets can expose IPs/hostnames, TLS metadata, plaintext HTTP, or unencrypted credentials. Never create VPC-wide unrestricted collectors without approval; bound filters, duration, retention, IAM, and watch bandwidth/CPU overhead.

### 14.2. Packet Captures Inside VMs Remain Very Useful

~~~bash
# Authorized lab Linux VM; replace documentation IP with real target.
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'

ss -tn
ip -4 route get 203.0.113.80
~~~

`tcpdump` observes only packets crossing that interface/namespace. With GKE CNI/eBPF/tunnels, the node NIC may show **outer NodeIP traffic** rather than the request's PodIP; correlate source namespace/PodIP→NodeIP SNAT and service proxy paths.

### 14.3. Load Balancing and Proxy Logs

GCP Cloud Load Balancing spans multiple L4/L7, proxy-based, and passthrough modes with varying log formats and fields. A frontend `ACCEPT` does not mean backend health. Record:

- Frontend VIP/port/protocol and post-NAT client source IP if applicable.
- Selected backend/service, instance group/NEG, and health state.
- HTTP status, error reason, request/trace ID, and upstream latency where supported.
- Whether the proxy/dataplane→backend leg opens a fresh TCP connection.
- Whether L7 security policies/WAF/IAP/auth denied the request after TCP handshake.

If only 502/503 returns from the LB, the fault likely lies in the **backend path** or app readiness. Do not alter the client's VPC routes before inspecting selected backends and proxy→backend connectivity.

## 15. Three-Platform Matrix: Which Tool Answers Which Question?

| Diagnostic goal | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Configured path | VPC Reachability Analyzer | Network Watcher Next hop, effective routes, IP flow verify (within scope) | Connectivity Tests configuration analysis |
| Active connectivity probe | Guest/application probes; self-deployed tools | Connection troubleshoot, Connection Monitor on supported sources | Connectivity Tests live data-plane analysis where supported; guest probes |
| Traffic metadata | VPC Flow Logs | Virtual network flow logs, legacy logging if present | Sampled/aggregated VPC Flow Logs |
| Policy verdict | SG/NACL config, Network Firewall logs, VPC Flow Logs action | IP flow verify NSG, Azure Firewall logs, effective security rules | Firewall rule logging / effective policies |
| Per-packet evidence | EC2 PCAP, VPC Traffic Mirroring within scope | Guest/Network Watcher packet capture | Guest PCAP, Packet Mirroring |
| NAT/egress | Supported NAT Gateway metrics/config/logs | Azure NAT Gateway, Azure Firewall/NVA telemetry | Cloud NAT logs/metrics/config |
| LB → backend | ALB/NLB logs/health and target telemetry | Application Gateway/Load Balancer/Front Door logs per type | Cloud Load Balancing logs/health and backend telemetry |
| Business outcome | App/HTTP/TLS/gRPC logs | App/HTTP/TLS/gRPC logs | App/HTTP/TLS/gRPC logs |

Never build a rigid "click Reachable = network passes" workflow for all clouds. Even tools with **similar names** differ in resource coverage, static vs. active probing, log schemas, RBAC, supported protocols, regions, and feature versions. As new products ship or evolve, retain **evidence discipline** and verify live capabilities before relying on them.

## 16. Pinpointing Apparent Contradictions

### 16.1. Six Common Reasons Two Tools Disagree

1. **Different endpoint:** Analyzer targets IP A while app DNS picks IP B; public vs. private endpoint or Service/LB picks another backend.
2. **Different source:** Analyzer runs from NIC A, probe from jumpbox B, app from a Pod with distinct egress NAT/sidecar.
3. **Different timestamp:** Routes/security changed between outage, test, and log ingestion; older connections retain state across config edits.
4. **Different protocol/port:** ICMP ping, TCP/443, UDP/443 QUIC, and gRPC/8443 are distinct flows.
5. **Different layer:** Route reachable and flow allowed, yet TCP established while TLS cert fails or backend returns HTTP 503.
6. **Different observation scope/coverage:** Static models miss custom appliance internals; flow logs sample; PCAPs miss interfaces/offloads/tunnels; proxied/LB apps use multiple TCP legs.

Never resolve a contradiction by picking whichever tool you trust more; **align the variables** and define what each output proves.

### 16.2. Measurement Equivalence Checklist

| Attribute | Analyzer | Flow log / PCAP | Application | Match? |
| --- | --- | --- | --- | --- |
| UTC window | Snapshot/analysis time | Record/capture timestamp | Request timestamp | Must record |
| Source | Resource/NIC/source IP | Pre-/post-NAT source IP | Process/socket identity | Must cross-check |
| Destination | Input resource/IP | Observed IP/port | DNS-selected/proxy target | Must cross-check |
| Port/protocol | Input conditions | Actual 5-tuple | Actual protocol (h1/h2/gRPC/UDP) | Must cross-check |
| Network path | Route domain, modeled hops | Actual capture/log vantage | Client→proxy→backend | May differ |
| Policy | SG/NSG/firewall model | Matched verdict if present | Authorization outcome | Different layers |
| IP family | Selected IPv4/IPv6 input | A/AAAA and packet family | Resolver selection | Must cross-check |

Only when all attributes align does a discrepancy point to a **coverage gap or runtime behavior** worth deeper investigation.

## 17. Probing the Application from the Exact Source

### 17.1. Splitting DNS, TCP, TLS, and HTTP into Milestones

On a Linux VM/container with `curl` and read-only endpoint permission:

~~~bash
getent ahosts api.example.com

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'remote=%{remote_ip} port=%{remote_port} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health

# With multiple A records, pin each IP while preserving Host/SNI/certificate.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  -v https://api.example.com/health
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, and `time_total` are **cumulative timestamps** in cURL—never add them directly. `code=000` means no HTTP status was retrieved; read exit codes and stderr to separate DNS/TCP/TLS/timeouts. When `HTTPS_PROXY` is set, cURL may connect to the proxy first, making `remote_ip` the proxy rather than origin; inspect verbose/proxy settings.

### 17.2. Reading Guest Source IP and Routes

~~~bash
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Guest route lookup; not automatically the cloud effective route.
ip -4 route get 203.0.113.80
ip -4 route get 203.0.113.80 from 10.42.10.25

ss -lnt
ss -tn
~~~

`ip route get` reflects OS/namespace routing only, excluding cloud fabric, NAT proxies, and firewall policies. In containers/Pods, the workload's source namespace can differ from the host.

### 17.3. Windows VM

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Test-NetConnection -ComputerName 'api.example.com' -Port 443 -InformationLevel Detailed
curl.exe --verbose --max-time 15 https://api.example.com/health
~~~

In Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; invoke `curl.exe` for cURL. `Test-NetConnection -Port` tests TCP connect, not TLS/HTTP. Record `RemoteAddress`, `SourceAddress`, and `InterfaceAlias` and match them to the cloud NIC.

### 17.4. A Jumpbox Probe Does Not Substitute for the Application

An admin jumpbox may have different SGs/NSGs, subnet, public NAT IP, DNS resolver, Service identity, and proxy than the app. A passing probe confirms **the jumpbox flow** only, not that the app VM/Pod is healthy. When production workloads cannot be probed directly, state the limitation and rely on process telemetry plus equivalent canary probes.

## 18. TCP SYN, SYN-ACK, and RST: Packet-Level Evidence

### 18.1. Three Basic Observation Patterns

~~~text
A. TCP connect:
   Client -> Server: SYN
   Server -> Client: SYN-ACK
   Client -> Server: ACK

B. Active refusal:
   Client -> Server: SYN
   Server or middlebox -> Client: RST/ACK

C. Incomplete:
   Client -> Server: SYN
   Client -> Server: SYN retransmissions
   No SYN-ACK/RST received before deadline
~~~

- Case A: TCP handshake progressed, not yet proving TLS/HTTP.
- Case B: active refusal/reset—not a silent packet drop; identify RST origin.
- Case C: source sees no reply; SYN may have dropped **or** SYN-ACK was lost on return—two-sided captures needed.

### 18.2. Capturing the Exact Flow

On an authorized Linux guest:

~~~bash
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'
~~~

Guest captures usually see the **pre-NAT private tuple** when managed NAT runs in the cloud fabric rather than the public SNAT address. PCAPs can expose sensitive data; bound interface/filter/duration and store per policy. Never capture an entire production VPC without approval.

### 18.3. Capture Filters vs. Wireshark Display Filters Use Different Syntax

~~~text
BPF capture filter:
host 203.0.113.80 and tcp port 443

Wireshark display filter:
ip.addr == 203.0.113.80 && tcp.port == 443

Useful display:
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

`tcp.stream == N` is a Wireshark display/stream attribute, not a valid BPF capture filter. TLS is encrypted; never inspect HTTP payloads without authorized decryption keys and approval.

### 18.4. Measurement Vantage Matrix

| Vantage | What it can verify |
| --- | --- |
| Client application/socket | Remote IP, protocol, deadline, and selected source IP |
| Client guest NIC | Whether SYN left source and with what source/dest tuple |
| Cloud Flow Logs | Policy/metadata within logged scope |
| NAT/NVA/firewall | Whether packets traversed, plus translation/verdict/state |
| Destination guest NIC | Whether SYN arrived and peer emitted SYN-ACK/RST |
| Return NAT/NVA path | Whether SYN-ACK returned on the right tuple/route |
| Client guest NIC inbound | Whether SYN-ACK reached source |
| TLS/HTTP/application logs | Protocol and business outcomes |

A client-side PCAP cannot prove the server received SYN. An absent packet proves nothing unless **interface, filter, timestamps, capture drops, and encapsulation** are verified. Flow logs may also appear later than event time.

## 19. ICMP, UDP, DNS, and QUIC: Avoid Comparing the Wrong Protocols

### 19.1. Ping Does Not Verify a TCP Port

ICMP Echo can be filtered independently by SG/NSG/NACL/firewalls. Ping `False` alongside passing TCP/443 and HTTPS is completely valid under policy. Never cross-check a TCP/443 analyzer solely with `ping`.

### 19.2. UDP Has No TCP SYN/SYN-ACK

DNS can use UDP/53 or TCP/53, DoT, or DoH; HTTP/3 uses QUIC UDP/443. A TCP connect test to port 53 or 443 **does not test** the UDP path. Use protocol-matched clients, UDP packet/flow logs, and proper responses/timings. Never set Azure IP flow verify to TCP when the app uses UDP.

### 19.3. Traceroute Does Not Show the Entire Virtual Fabric

Virtual next hops may not answer TTL/Hop Limit probes. `*` entries can reflect ICMP rate-limiting/filtering, not proof TCP/443 dropped there. ICMP/UDP traceroute paths can also diverge from TCP datapaths due to ECMP, proxies, or policies. Pair effective routes, matched flow logs, and app probes.

### 19.4. Measure Latency and Packet Loss Endpoint-to-Endpoint

An intermediate hop returning few ICMP replies in traceroute while the target receives all packets does not prove link loss. Confirm end-to-end loss using source/destination packet counters or app TCP retransmissions and timings rather than extrapolating from intermediate ICMP rate limits.

## 20. NAT, Proxies, and Translated 5-Tuples

### 20.1. SNAT Changes the Peer's View of Source Identity

~~~text
Guest before NAT:
  10.42.10.25:51834 -> 203.0.113.80:443

After SNAT:
  198.51.100.50:42019 -> 203.0.113.80:443

Remote server sees:
  peer = 198.51.100.50:42019
~~~

Searching remote logs for `10.42.10.25` and finding nothing **does not** prove traffic never arrived. NAT can preserve or change ports, use multiple public IPs, and impose provider capacity limits. Correlate pre-/post-NAT mappings where telemetry supports it; never invent mappings without evidence.

### 20.2. Proxies Create a Second Connection

~~~mermaid
flowchart LR
  C["Client 10.42.10.25"] -->|"TCP leg 1"| P["L7 proxy / Load Balancer"]
  P -->|"TCP leg 2"| B["Backend 10.99.20.40"]
  P -. "HTTP 502/503 if upstream fails" .-> C
~~~

~~~text
Leg 1: client:ephemeral -> proxyVIP:443 (TLS/HTTP)
Leg 2: proxyPrivateIP:ephemeral -> backendPrivateIP:8080 (TCP/HTTP)
~~~

An analyzer from client to backend may report `unreachable` **by security design** because clients are supposed to dial only the proxy. Analyzer client→VIP reachable does not prove proxy→backend is healthy. Link the two legs using request IDs, selected upstreams, and target health instead of trying to match one TCP 5-tuple across a terminating/re-originating proxy.

### 20.3. Pods/Meshes and Cloud Flow Logs

In Kubernetes/Docker, an app Pod has a PodIP, while traffic traversing node NAT, egress gateways, or sidecars carries a NodeIP/tunnel source on the cloud NIC. A node-host probe does not share the app's namespace or mesh identity. Record PodIP→NodeIP translations, source security identities, and dataplane modes when comparing VM-level analyzers against live flows.

### 20.4. ECMP and Flow-Hash Path Selection

Two TCP connections to the same destination `IP:port` with different source ports can hash onto different ECMP/transport-aware paths. An analyzer listing possible paths does not tell you which **real-time branch** a given 5-tuple took. When suspecting one broken branch, use flow-path telemetry and bounded controlled samples rather than declaring the whole gateway down from one flow.

## 21. Forward Path and Return Path Must Be Tested Separately

### 21.1. Forward Analyzer Reachable, Yet TCP Times Out

~~~mermaid
sequenceDiagram
  participant C as Client VM
  participant F as Stateful firewall/NVA
  participant S as Destination server
  C->>F: TCP SYN
  F->>S: Forward SYN
  S-->>F: SYN-ACK, or returns via another route
  Note over F: State/return path mismatch
  C->>C: SYN retry and connection timeout
~~~

A valid A→B route/allow does not guarantee B→A returns **through the required firewall/NAT state**. The target VM might send SYN-ACK back toward the source prefix over a wrong default route, or a stateful appliance seeing one direction rejects it. Inspect effective routes on **both source and destination**, transit attachment route tables, firewall session logs, and two-sided captures.

### 21.2. Stateless ACLs Need Ephemeral Return Ports

Client source port 51834 calls destination TCP/443; replies carry **source port 443, destination port 51834**. Stateless NACLs or firewall return rules missing that range drop SYN-ACK even when outbound TCP/443 is allowed. Statefulness varies across AWS SGs, NACLs, Azure NSGs, cloud firewalls, and NVAs. Never open all ephemeral ports across every zone without verifying required flows and security policies.

### 21.3. When NAT Participates in the Return Path

In outbound SNAT, the destination replies to the public NAT IP and translated port; NAT must retain the mapping, route, and capacity. A long-lived gRPC stream may reset on idle timeout while a fresh TCP connect probe succeeds. Check session age/keepalives, NAT metrics, and app error timelines rather than changing routes just because two probes of different durations behaved differently.

### 21.4. Conclusions with Calibrated Confidence

Never write "analyzer reachable ⇒ packets definitely pass both ways." Write: "Forward configuration path is valid; client capture sees SYN; destination capture sees SYN and emits SYN-ACK; client sees no SYN-ACK. Evidence points to return route/NAT/firewall or capture gap—need matched logs on the return leg." Only once a matched deny log aligns on 5-tuple and timestamp should you name the exact blocker.

## 22. Configuration Timeline vs. Live Traffic Timeline

### 22.1. Route Changed Between Outage and Analyzer Run

~~~text
09:10:00 UTC  App subnet route -> NAT-OLD, invalid next hop
09:11:00 UTC  App TCP timeout; PCAP shows SYN retransmissions
09:25:00 UTC  Network team updates next hop -> NAT-NEW
09:32:00 UTC  Analyzer runs: Reachable
09:33:00 UTC  Flow log for 09:11 event finishes ingesting
09:35:00 UTC  cURL from exact VM to API: TCP/TLS/HTTP pass
~~~

A `09:32` reachable analyzer **does not refute** the `09:11` outage. Cloud flow logs have event/aggregation times distinct from ingestion time; track both. Sorting solely by ingestion time can invert cause and effect into "traffic failed after the fix."

### 22.2. Clocks, Durations, and Sampling

Record UTC offsets or ISO timestamps across source, destination, analyzer, flow logs, and rule changes. Without NTP/PTP sync across two VMs, never compute one-way delay by subtracting PCAP timestamps. A Cloud Flow Log record aggregating multiple packets/flows over an interval does not represent a single SYN event; packet/byte counts are metadata, not handshake ordering.

### 22.3. Old Connections Outlive Configuration Edits

A connection pool holds established sockets pinned to old routing/NAT state, whereas new TCP connects take the updated path after a route edit. Consequently, the app might recover after a fix while an older probe still fails, or vice versa. Track connection age, selected IPs, LB affinity, and NAT session states—never flush cluster-wide conntrack to "sync" without approval.

### 22.4. DNS and Control-Plane Convergence

DNS TTLs, negative caching, BGP/route propagation, endpoint health, peering activation, and policy map sync all take convergence time. An analyzer sees the new topology while the app still dials a cached IP. Use live sockets/PCAPs/traces alongside config-change timelines to separate cached paths from broken routes. Run small, bounded repeat checks during the incident window rather than blasting thousands of probes.

## 23. Private Endpoints, Split-Horizon DNS, and IPv4/IPv6

### 23.1. Same FQDN, Different IP Paths

~~~text
App inside private VNet:
  db.example.com -> 10.42.20.50
  Route: local/private endpoint

Laptop outside VPN:
  db.example.com -> 203.0.113.90
  Route: public internet path

Analyzer created from laptop / public target:
  Source/target do not match app inside VNet
~~~

These two views do not contradict; pick the **actual DNS answer from the app source** and its corresponding resource/endpoint. For managed services, private endpoint approval, NIC/SG/NSG, and service auth can block even when the private IP resolves. Analyzers may model only part of a managed resource path; pair endpoint configs with app TLS/error logs.

### 23.2. IPv4 Path Passes, IPv6 Path Fails

With A and AAAA records, the app may pick IPv6 `2001:db8:100::80` while the analyzer tested IPv4 `203.0.113.80`. An IPv4 `0.0.0.0/0` route does not generate an IPv6 `::/0` route or IPv6 security rules. Check resolver selection, vNIC IPv6 assignments, IPv6 effective routes/ACLs, and PMTUD; use `curl -4`/`curl -6` (where supported) from the exact source. Never disable IPv6 system-wide just to simplify one test.

### 23.3. Hybrid / VPN / Transit / Peering Boundaries

Analyzers can model supported peering, transit, or VPN attachments, yet cannot see internal routes/firewalls inside an on-prem edge or third-party appliance outside coverage. Tunnel `UP` or gateway-reachable never proves BGP prefixes arrived, partner return routes are right, or backend TCP listeners are up. Coordinate across both network teams with exact 5-tuples, UTC times, and boundary flow logs.

### 23.4. DNS Performed by Proxies

An HTTP CONNECT proxy receives a hostname from the client and resolves the origin itself. An analyzer using the public IP resolved by a laptop differs from a proxy using private DNS or another VPC. Before blaming Cloud VPC routing, verify **which process opens TCP** to the destination and which resolver/identity it uses.

## 24. Load Balancers and NVAs: Never Collapse Multiple Connections into One

### 24.1. Frontend Success, Backend Failure

~~~text
Client -> public VIP TCP/443: established
Client TLS verify: successful
GET /api/items: HTTP 503

Proxy/LB:
  Frontend request accepted
  Target pool: no healthy backends (or connect timeout)

Backend:
  App not listening, missing route/policy, or dependency failed
~~~

A reachable client→VIP analyzer and `ACCEPT` VPC Flow Log can be **100% accurate**. The failure sits on the LB→backend leg or inside the backend app. Gather selected target, target health, backend `IP:port`, LB access logs, backend service logs, and leg-2 routes/policies.

### 24.2. Client→Private Backend Analyzer Unreachable by Security Design

Public clients are normally blocked from reaching private backends directly; legitimate requests must pass through an LB/proxy. Seeing the analyzer report blocked from a public client straight to a private backend **does not** mean the public website is down. Model the two actual legs, link them via request IDs or tracing, and separate the public client IP from the proxy private IP.

### 24.3. NVAs/Firewalls Enforce Dynamic Rules Outside Route Analyzers

A route may steer through a firewall appliance; the analyzer sees the next hop reachable yet knows nothing about app-level hostname policies, TLS inspection, dynamic threat feeds, or guest IP forwarding/NAT state inside the NVA. Inspect matched firewall verdicts, NVA guest routes, and packet captures. Never open all outbound or disable inspection just to pass a one-off probe.

### 24.4. Interpreting HTTP/gRPC Results at the Right Layer

| Status | Minimum meaning | Does not guarantee |
| --- | --- | --- |
| TCP connect pass | A TCP peer completed handshake | TLS/HTTP/business |
| TLS verified | Cert hostname/trust passed for tested endpoint | Request route/backend/app healthy |
| HTTP 401/403 | HTTP responder answered with auth/policy verdict | User permission or right backend |
| HTTP 404 | L7 server/proxy handled request | Correct Host/path/resource |
| HTTP 429 | Rate limit triggered | Overall route/capacity healthy |
| HTTP 502/503/504 | L7/backend/proxy error or upstream unavailable | Wrong client route; trace leg 2 |
| Non-zero gRPC status | App/protocol RPC error per status | Business success even if HTTP/2 is 200 |

A 200 on `/health` does not prove other business APIs work. Pick a safe read-only request matching the failing path without causing side effects.

## 25. Matrix for Interpreting Tool "Disagreements"

| Configuration analyzer | Flow log / capture | App result | Diagnostic explanation |
| --- | --- | --- | --- |
| Reachable | ACCEPT + TCP handshake | HTTP 200 | Specific flow healthy; still bounded by scope/time |
| Reachable | ACCEPT + SYN/RST | Connection refused | Route/policy allows; missing listener or active REJECT |
| Reachable | ACCEPT + SYN, no reply | Timeout | Return path, NAT, capacity, peer/coverage; two-sided capture needed |
| Reachable | TCP/TLS pass | HTTP 503 | Backend/proxy/app leg issue |
| Unreachable | App currently works | HTTP 200 | Different source/target/time, proxy path, unsupported feature, or config changed |
| NSG Allow | Firewall DENY | TCP timeout | NSG and next-hop firewall are separate enforcement points |
| Valid route next hop | No SYN at destination | Timeout | Hop past next hop, return route, capture coverage, or app didn't send |
| v4 analyzer reachable | App picks IPv6 | IPv6 no route | IP family mismatch between tests |
| Pre-incident analysis pass | Flow logs reject during incident | Failure | Route/policy change or time drift |
| Modeled config block | Active probe bypasses path | Success | Probe took alternate route/endpoint or coverage differed |
| Flow log missing record | PCAP sees SYN | Timeout | Logging disabled/sampled/delayed/wrong interface or different cloud path |

**Rule:** When outputs conflict, check **equivalence of source, destination, 5-tuple, timestamp, address family, and path** before declaring any tool wrong.

## 26. 12-Step Integrated Diagnostic Workflow

1. **Lock down the real error:** verbatim message, URL/port/protocol, user impact, UTC time, account/region/zone scope, recent changes.
2. **Lock down source:** process, VM/Pod, virtual NIC, private IP, subnet/VPC/VNet, security identity, proxy/mesh, and OS routes.
3. **Lock down destination:** actual DNS A/AAAA answers, selected remote IP, public/private endpoint, LB/VIP/target, port/protocol.
4. **Run the right configuration analyzer:** AWS Reachability Analyzer, Azure IP flow verify/Next hop/effective routes, or GCP Connectivity Tests; record source/dest/version/time/coverage.
5. **Check effective routes and policies:** exact NIC/subnet/route domain, next hop, state, SG/NSG/NACL/firewalls—covering forward **and return paths**.
6. **Check NAT/proxy mappings:** pre-/post-NAT 5-tuples, selected backends, client leg and backend leg; never assume one source IP at every vantage.
7. **Read flow/policy logs:** exact logging resource, aggregation/sampling, UTC event time, matched allows/denies for the exact tuple/direction.
8. **Capture packets when needed:** source → middle hop → destination and return; verify SYN/SYN-ACK/RST, loss/retransmissions, and capture gaps.
9. **Probe live from the exact vantage:** TCP, TLS verify, read-only HTTP/gRPC; avoid substituting ping for apps or testing from a jumpbox with a different identity.
10. **Align timelines:** route/firewall edits, ingestion lag, DNS caches, long-lived sockets, NAT sessions, and app retries.
11. **Frame falsifiable hypotheses:** specify one next measurement proving or eliminating each cause; never pick high-blast-radius edits by guess.
12. **Apply narrow fix and verify:** owner/security approval, canary, rollback, exact request check, latency/error rates, negative controls, and network segmentation.

### 26.1. Practical Decision Flowchart

~~~mermaid
flowchart TD
  A["App selected right destination IP?"] -->|No / unclear| DNS["Check DNS, proxy, IPv4/v6"]
  A -->|IP known| C["Analyzer route/policy valid for source?"]
  C -->|Blocked| R["Verify rule/route/attachment and controlled change"]
  C -->|Reachable / inconclusive| F["Traffic logs + source/dest PCAPs"]
  F -->|SYN doesn't arrive| P["Underlay/next hop/firewall/return/NAT, coverage"]
  F -->|RST/refused| L["Listener/active reject"]
  F -->|TCP established| T["TLS identity/SNI/ALPN"]
  T -->|TLS pass| H["HTTP/gRPC/backend/business"]
~~~

Never treat a `Reachable` arrow as dataplane confirmation. Even a modeled block must be compared against current config and **live flows** before changing anything.

## 27. Scenario A — AWS Analyzer Reachable Yet TCP Refused

**Hypothetical context:** EC2 app VM `10.42.10.25` connects to backend EC2 `10.42.20.40:8443` via VPC local routing. AWS Reachability Analyzer from source ENI to destination on TCP/8443 returns **reachable**. App gets `Connection refused`.

**Cross-check data:**

~~~text
AWS Reachability Analyzer:
  source eni-app-a -> destination eni-backend-b, TCP/8443
  modeled route/policy: reachable

VPC Flow Logs on backend ENI:
  matching flow metadata: ACCEPT

Client packet capture:
  10.42.10.25:51834 -> 10.42.20.40:8443 SYN
  10.42.20.40:8443 -> 10.42.10.25:51834 RST/ACK

Server inspection:
  Backend process listens only on 127.0.0.1:8443, not bound to private NIC IP
~~~

**Analysis:** The analyzer accurately reports the **configuration path**, Flow Logs show traffic permitted at that observation point, and RST shows an endpoint **actively refused** the connection. No contradiction; the fault lies in listener bind or host firewall `REJECT`, not VPC routing.

**Checks:** `ss -lnt` / server process logs, exact bind IP/port, RST emitter, host firewall, and Pod/container port mappings if containerized. If RST came from a middlebox instead of the server, adjust attribution accordingly.

**Narrow fix:** Adjust listener binding/address or service config per architecture (and host firewall if a matched deny exists)—do not widen SGs or VPC routes needlessly. **Acceptance:** client TCP/8443 connect, valid TLS cert/SNI, exact app endpoint, and unauthorized negative controls remain denied.

## 28. Scenario B — Azure IP Flow Verify Allows Yet NVA Denies

**Hypothetical context:** A source VM in the app subnet calls private service `10.99.20.30:443`. Azure Network Watcher IP flow verify evaluates outbound TCP against NSGs and returns `Allow`. App still times out.

~~~text
VM source: 10.42.10.25:53000 -> 10.99.20.30:443
IP flow verify:
  NSG result Allow, matched effective rule
Next hop:
  VirtualAppliance 10.42.1.10
NIC effective route:
  10.99.0.0/16 -> 10.42.1.10
Guest capture:
  SYN leaves VM
NVA firewall logs:
  matched DENY for 10.42.10.25 -> 10.99.20.30:443
Destination:
  no matching SYN seen
~~~

**Analysis:** Azure NSGs permit at the checked NSG layer; the NVA enforces an independent firewall after route steering. `Allow` excludes internal appliance policies and thus does not contradict the matched Deny.

**Before fixing:** confirm source/destination, protocol/port, UTC time, subnet/route association, NVA capture, and policy owner. If the app uses an mTLS proxy or SNAT, the NVA may see a different tuple; correlate pre-/post-translation tuples.

**Narrow fix:** Only if business-authorized, the owner updates the exact NVA firewall rule/zone/protocol and ensures return routes/state. **Acceptance:** TCP/TLS/HTTP from the exact VM passes; IP flow verify stays Allow, NVA logs Allow for the approved flow, and unapproved flows remain denied.

## 29. Scenario C — GCP Configuration Reachable, Cloud NAT Fails Under Load

**Hypothetical context:** A GCP VM without an external IP calls a public API. GCP Connectivity Tests configuration analysis reports a valid route/firewall path. A single early-morning `curl` passes, yet peak-hour bursts of short-lived connections time out.

~~~text
GCP Connectivity Tests:
  Config path from app VM to public destination: reachable
  Live analysis: not run in this test (hypothetical)

VPC network:
  Default route / egress firewall valid
  VM eligible for Cloud NAT config

App 09:00 UTC:
  Small volume: 99.9% connects pass

App 16:00 UTC:
  High connection churn: new TCP attempts time out
  Existing connections mostly unaffected

Cloud NAT metrics/logs:
  Port allocation / connection errors spike in same 16:00 window
~~~

**Analysis:** Routing and policies can be completely sound while NAT **resource/state pressure** prevents allocating mappings for new flows at peak load. Configuration reachability never checks peak capacity. Still, port exhaustion cannot be proved from one aggregate metric without matching source, destination, and timestamp.

**Verification:** VM external IP status, NAT coverage, port utilization/error metrics, source IP ranges, destination IP/port distribution, guest ephemeral ports, app retry behavior, and backend rate limiting. Even a passing peak-hour live probe could differ in source/port or concurrency.

**Remediation:** Optimize connection reuse/backoff, NAT port allocation/capacity, or egress design under approval. **Never** open NAT to all subnets or blindly add public IPs. **Post-check:** new-connect failure rate drops during matching load/hours, app p95 improves without retry storms, and outbound IP policies stay within scope.

## 30. Scenario D — Direct Private Backend Analyzer Unreachable While LB Website Works

**Hypothetical context:** A public website fronts private backend VM `10.42.20.40:8080` behind public LB `203.0.113.80:443`. A technician runs AWS Reachability Analyzer from a public client resource/IP directly to the private backend and gets **unreachable** due to security policy, even though users access the site cleanly via the public VIP.

~~~text
Analyzer path:
  public client -> 10.42.20.40:8080
  Result: blocked / no direct authorized path

Actual application:
  public client -> 203.0.113.80:443 (LB frontend)
  LB/proxy -> 10.42.20.40:8080 (backend leg)

Observed:
  HTTPS GET /health on VIP -> 200
  LB selected backend -> healthy
  Private backend rejects unsolicited direct Internet traffic
~~~

**Analysis:** Blocking direct client→private backend is **intended security design**. The analyzer and live website test different topologies. Opening direct routes/SGs just to make that analyzer pass risks exposing the private backend publicly.

**How to test:** split client→VIP and VIP→backend into **two flows**, run route/analyzer checks from the LB/backend connector where supported, and inspect frontend/backend logs and selected targets. **Acceptance:** client→VIP TLS/HTTP passes, LB→backend stays healthy, and direct public→private stays denied.

## 31. Scenario E — Azure Connection Monitor Passes While App VM Fails

**Hypothetical context:** A team runs Connection Monitor from a management-subnet jumpbox to API `203.0.113.80:443`, and probes pass continuously. Meanwhile, the app on VM `10.42.10.25` in the app subnet times out right after switching to a secondary NIC.

~~~text
Connection Monitor source:
  jumpbox 10.42.50.20, management subnet
  Probe TCP/443 to 203.0.113.80: pass

Application source:
  app-vm 10.42.10.25 (primary), 10.42.30.25 (secondary)
  Process binds source=10.42.30.25
  OS policy route -> secondary NIC / different UDR

Effective routes:
  management subnet -> healthy egress
  secondary NIC subnet -> unreachable NVA attachment

App result:
  TCP/443 connect timeout
~~~

**Analysis:** Connection Monitor generates **real active traffic**, yet from a **different source resource**. Passing probes cannot disprove the app VM outage: NICs, subnets, source IPs, routes, and firewalls differ.

**Comparison checks:** pull actual source address from `ss`/PCAP/app logs and `ip route get DEST from SOURCE`, Azure NIC effective routes on the **secondary NIC**, and NSG/UDR/NVA logs; if authorized, probe from the app VM itself using the same source NIC, remote IP, and time.

**Narrow fix:** Adjust app binding, route policies, NIC/subnet UDRs, or NVA connectivity for the intended source without disabling secondary NICs fleet-wide. **Acceptance:** business requests from the right VM/identity pass, probes on both subnets reflect true scope, and the management network retains segmentation.

## 32. Scenario F — Analyzer Shows Reachable After the Broken Route Was Fixed

**Hypothetical context:** At `09:10 UTC`, an AWS private-subnet app logs `Network is unreachable`/TCP timeout after a route edit. At `09:25`, the operator rolls back; at `09:30`, Reachability Analyzer reports `reachable`; meanwhile, delayed VPC Flow Logs ingest showing `REJECT` or missing data for `09:10`. The team claims logs are "unreliable."

~~~text
09:05 UTC: Route change -> old/invalid attachment
09:10 UTC: App requests fail, packet captures/metrics alert
09:25 UTC: Route rollback -> valid attachment
09:30 UTC: Reachability Analyzer -> reachable
09:33 UTC: Flow log record event_time=09:10 reaches storage
09:35 UTC: App test TCP/TLS/HTTP -> success
~~~

**Analysis:** The `09:30` analyzer models the **new config**, while flow logs describe traffic under the **old config**; ingestion time is not event time. A post-rollback config pass cannot prove the pre-rollback path was healthy.

**Verification:** Cloud audit/config history, exact route-table associations, old/new target IDs, analyzer run timestamps, flow `start`/`end`/aggregation and `log-status`, app request IDs/UTC, and guest captures. If the VM reports `Network is unreachable` before SYN leaves, check **guest-side routes** too rather than blaming cloud routes blindly.

**Process fix:** Tighten change windows, restore routes/attachments properly, validate propagation/canaries before full rollout, and alert on stale/invalid next hops. **Post-check:** analyzer and app probes run at aligned times, TCP/TLS/HTTP passes, traffic logs match the path, and negative controls show no regression.

## 33. Scenario G — Public VIP Reachable, LB→Backend Blocked

**Hypothetical context:** A Google Cloud external HTTP(S) LB serves an API. Connectivity Tests from Internet source to public VIP rate the frontend path reachable by configuration; client TCP/TLS also succeed. Yet `GET /api/items` returns HTTP 503. The backend group sits in a private subnet where health checks are blocked by a firewall.

~~~text
Client -> VIP:
  DNS A -> public VIP
  TCP/443 connected
  TLS SNI/cert valid
  HTTP 503

LB/proxy/access log:
  request-id=example-651
  upstream/backend service unhealthy / connect failed

Backend source/target telemetry:
  selected target private address 10.42.20.40:8080
  health check flow denied by applicable firewall policy
  backend app listener exists, yet health probe never reaches it

Configuration analyzer for client->VIP:
  reachable
~~~

**Analysis:** Client→LB and LB→backend/health-probe are **separate flows**, sometimes with dedicated health-check source ranges/protocols/ports. Frontend reachability does not cover backend policy. Note that HTTP 503 could also come from app failure or wrong health endpoint causing no healthy targets—confirm with matched evidence.

**Verification:** LB backend health reason, logs/request ID, effective firewall rules for actual health-checker/proxy sources, backend VM capture/listener, backend service path, and timestamp. Never open inbound to the whole VPC; check official deployment docs for exact LB/health-checker source ranges or service tags.

**Change:** Fix the exact rule, health-check URL/port, backend binding, or route per evidence with canary rollout. **Post-check:** backend Healthy, `GET` business route returns HTTP 200 with valid body, and unauthorized sources stay denied.

## 34. Scenario H — Analyzer Checks Public IPv4, App Uses IPv6 or Private Endpoint

**Hypothetical context:** App calls `api.example.com`; the cloud analyzer targets public IPv4 `203.0.113.80:443` and reports `reachable`. Meanwhile, the dual-stack VNet app VM gets AAAA `2001:db8:100::80` or private DNS A `10.42.20.50`, failing on a subset of requests.

~~~text
Analyzer input:
  src=app-vm primary NIC
  dst=203.0.113.80:443, TCP/IPv4
  result=reachable

App log and socket:
  selected dst=2001:db8:100::80:443 (IPv6)
  or dst=10.42.20.50:443 (private endpoint)
  error=connect timeout or TLS alert

Guest routes:
  IPv4 default path healthy
  IPv6 ::/0 absent (scenario 1)
  or private endpoint approval/security policy deny (scenario 2)
~~~

**Analysis:** The analyzer tests a **different destination IP family/path** from the failing connections. Reachability over public IPv4 cannot refute a missing IPv6 route or private endpoint authorization error. Conversely, valid private endpoint routing with TLS mismatch may indicate wrong app hostname/SNI.

**Comparison checks:** Record A/AAAA/CNAME, actual VM/proxy resolvers, selected remote IP, IPv4/IPv6 route lookups, and private DNS zone links; run separate analyses/probes per IP family/endpoint where supported. Keep hostname/SNI via `curl --resolve` for HTTPS—never use `-k` to hide cert mismatches.

**Narrow fix:** Fix the exact IPv6 route/security or private endpoint DNS/approval/network rule—never delete all AAAA/public DNS or open the Internet into a managed DB by guesswork. **Post-check:** every intended family and private/public path passes TCP/TLS/HTTP while security restrictions stay intact.

## 35. Self-Check Exercises and Answers

### Exercise 1 — What Does "Reachable" Prove?

AWS VPC Reachability Analyzer returns `Reachable` to backend TCP/443. A technician writes "the backend returned HTTP 200." Is that accurate?

**Answer:** No. The analyzer evaluates supported AWS configurations and sends no real HTTP requests. TCP probes/PCAPs/TLS verification/HTTP responses from the exact source are required to confirm business behavior.

### Exercise 2 — With `ACCEPT`, Why Does the App Still Time Out?

VPC Flow Logs record `ACCEPT` for TCP/443, yet the app reports timeout. List three possibilities.

**Answer:** Return path/SYN-ACK blocked; NAT/conntrack state/capacity failure; or remote server unresponsive/overloaded (or incomplete logging/captures). `ACCEPT` at a logging point never proves end-to-end TCP/TLS/HTTP.

### Exercise 3 — Is a Flow Log a PCAP?

A cloud flow-log record contains source, destination, protocol, ports, and bytes. Does it prove the client received SYN-ACK in a specific packet?

**Answer:** No. Flow logs are aggregated/sampled metadata per provider, omitting per-packet TCP flags/sequences and payloads. Packet captures or TCP-level telemetry on exact source/destination are required.

### Exercise 4 — What Does Azure IP Flow Verify `Allow` Mean?

Azure Network Watcher IP flow verify returns `Allow` for VM egress TCP/443. Does that rule out Azure Firewall/NVA denies or broken app listeners?

**Answer:** No. It primarily evaluates effective NSG rules for the input; NVAs/host firewalls, routes, return paths, and the application are separate layers.

### Exercise 5 — Is Azure Next Hop an HTTP Test?

Next hop returns `VirtualAppliance 10.42.1.10` for the destination. Does that mean the appliance forwarded a live TCP SYN?

**Answer:** No. That is route analysis; inspect NVA forwarding, firewall/session logs, and captures to confirm live packets passed through.

### Exercise 6 — Can Connection Troubleshoot Send Packets?

Do all Azure Network Watcher tools run only static configuration analysis?

**Answer:** No. Connection troubleshoot and Connection Monitor can execute/monitor active connectivity probes on supported endpoints and features. Even then, a passing probe proves only the probed flow/vantage/protocol/time, not real app requests.

### Exercise 7 — Do GCP Connectivity Tests Support Live Analysis?

Can you say Google Cloud Connectivity Tests never use data-plane probes?

**Answer:** No. The tool offers configuration analysis plus **live data-plane analysis** in certain supported cases. Inspect the actual output to see whether live analysis ran, and for which source/target/protocol, before treating it as traffic evidence.

### Exercise 8 — GCP NAT and Route Targets

In Google Cloud, a VM has a default route to the default internet gateway and Cloud NAT. Must you find an AWS-style `0.0.0.0/0 -> Cloud NAT resource ID` route to prove NAT works?

**Answer:** No. GCP Cloud NAT is not an AWS-style NAT-gateway route target; verify NAT coverage/config, external IP eligibility, flow/error metrics, egress firewalls, and actual routes.

### Exercise 9 — AWS RA Unreachable Yet App Passes

An analyzer configured for direct public client→private backend reports blocked, while the website works via a public LB. Contradiction?

**Answer:** No. Direct client→private backend is denied by design; live traffic uses client→LB→backend. Analyze both TCP legs rather than exposing the backend publicly.

### Exercise 10 — SNAT Rewrites the Source

Private VM `10.42.10.25:51834` calls a public API. Remote logs show `198.51.100.50:42019`. Why?

**Answer:** Outbound SNAT translates source IP/port; the remote sees the NAT egress tuple. Correlate NAT translations/logs rather than expecting private IPs in remote logs.

### Exercise 11 — How Many Connections Does a Proxy Open?

An HTTP reverse proxy terminates client TLS and opens TCP/8080 to the backend. Can you treat client→backend as one continuous TCP 5-tuple across the proxy?

**Answer:** No. There are at least two separate connections—client→proxy and proxy→backend—with potentially different ports/IPs/protocols. Link them via request IDs, traces, and selected upstreams.

### Exercise 12 — Picking the Wrong Source NIC

Analyzer from primary VM NIC `10.42.10.25` passes, while the app binding secondary `10.42.30.25` fails. What to inspect?

**Answer:** Actual app source IP, OS policy routing, secondary NIC/subnet effective routes, and secondary SG/NSG/firewall rules. Never treat the two tests as identical sources/vantages.

### Exercise 13 — IPv4 Analyzer vs. IPv6 App

Analyzer to the IPv4 A record is reachable; the app chooses AAAA and gets `Network is unreachable`. Can you declare IPv4 CNI/NAT broken?

**Answer:** Not yet. Those are two distinct address families and routes; check v6 source, `::/0`, IPv6 security, DNS selection, and IPv6 listeners. IPv4 path success does not validate IPv6.

### Exercise 14 — Private Endpoint Alters DNS Destination

For the same `db.example.com`, a VNet VM gets a private IP while an off-VPN laptop gets a public IP. Does an analyzer targeting the public IP test the VNet app's path?

**Answer:** No, unless the app actually uses the public IP. Resolve from the app source, check private zone associations, endpoint approval, and private routes/firewalls.

### Exercise 15 — Return Traffic Takes the Wrong Path

Client SYN reaches the server and the server emits SYN-ACK, yet the client misses it. Forward route analyzer passes. What do you investigate first?

**Answer:** Return routes, NAT/firewall state, asymmetric routing, NACL return ports, and two-sided packet captures/flow logs. Passing forward analysis never verifies the return leg.

### Exercise 16 — Stateless NACLs and Ephemeral Ports

Client TCP source port 51834 connects to server TCP/443. What destination TCP port does the response carry?

**Answer:** 51834. Stateless NACLs/ACLs on the return path must permit that flow; checking only inbound destination 443 on the server misses the return leg.

### Exercise 17 — SYN Followed by RST/ACK

Source PCAP shows SYN then RST/ACK from the peer. Is it right to call this a silent drop at the route table?

**Answer:** No. An active refusal/reset came from the server or a middlebox. Inspect listener bind/port, RST emitter, and firewall `REJECT`; routing forwarded packets well enough to elicit a reply.

### Exercise 18 — SYN Retransmissions

Source capture shows SYN retransmits and no SYN-ACK. Can you be sure packets never reached the server?

**Answer:** No. SYN may reach the server while SYN-ACK drops on the return path. Destination PCAPs and reverse flow evidence are needed.

### Exercise 19 — No Flow Logs Recorded

App PCAP shows SYN, yet flow logs have no entry at that timestamp. Does that prove packets stayed inside the VM?

**Answer:** No. Check logging coverage, ENI/subnet/VPC scope, sampling/aggregation, publish lag, `log-status`, post-NAT tuples, and query times.

### Exercise 20 — Pre- vs. Post-Incident Snapshots

Routes were fixed at `09:25`, analyzer showed reachable at `09:30`, and the app failed at `09:10`. Can the analyzer disprove a routing fault at `09:10`?

**Answer:** No. Config snapshots and event timestamps differ. Inspect audit/config history, event-timestamped flow logs, pre-/post-fix guest captures, and route targets.

### Exercise 21 — GCP Firewall Logging `DENY` vs. Config Test

GCP Connectivity Tests config shows `Reachable`, while firewall logs show `DENY`. Can you declare the test broken?

**Answer:** Not yet. Match exact 5-tuple, source identity, route/time, hierarchical policies, allowed/blocked flows, and tool coverage. Logs may belong to another flow or reflect a config edit, or runtime rules may fall outside modeled coverage.

### Exercise 22 — HTTP 503 After Reachable Frontend

Client TCP/TLS to the public VIP succeeds, yet HTTP returns 503 due to no healthy backends. Next step?

**Answer:** Separate the LB/proxy→backend flow; inspect selected targets/health checks, backend listeners, subnet routes/SGs/NSGs/firewalls, and app logs. Never edit the public Internet Gateway over a 503.

### Exercise 23 — TLS Hostname Mismatch

Route analyzer is reachable and TCP handshake passes, yet TLS reports certificate hostname mismatch. Why shouldn't you open firewalls?

**Answer:** The error lies in TLS identity/SNI/certs or wrong endpoint selection, with zero evidence a firewall blocked TCP. Inspect Host/SNI, SAN/trust, DNS-selected IPs, and TLS listeners—never use `--insecure` to turn tests green.

### Exercise 24 — ICMP Ping Fails, HTTPS Passes

Pinging the host fails, yet `curl` HTTPS GET returns 200 with TLS verification. TCP/443 analyzer shows Reachable. Contradiction?

**Answer:** No. ICMP policy is independent of TCP/443; ping failure can be intended. Application TCP/TLS/HTTP passed for that request—do not open ICMP just for HTTPS.

### Exercise 25 — UDP/443 vs. TCP/443

Analyzer configured for TCP/443 reports reachable, yet browsers fail HTTP/3/QUIC over UDP/443. Conclusion?

**Answer:** The wrong protocol was tested. Check UDP policies, QUIC-capable probes, UDP packet/flow logs, and fallback behavior—never use passing TCP connect to prove QUIC.

### Exercise 26 — Azure NSG `Allow`, NVA Matched `Deny`

Which tool is wrong here?

**Answer:** Potentially **neither**: the NSG allows at its checkpoint while the downstream NVA denies under its own rules. Check matched flow/time and adjust the exact rule if traffic should be permitted.

### Exercise 27 — Connection Monitor from Jumpbox

Monitor from a jumpbox passes while the private-subnet app times out. Can you claim the whole region has no network issue?

**Answer:** No. Those two sources can differ in routes, SGs, NAT, and proxies. Test from the real app vantage or explain the non-equivalence explicitly.

### Exercise 28 — ECMP and Source Port

Two connections to the same `destIP:443` use different source ports; one passes and one fails. What non-app causes exist?

**Answer:** ECMP/hash/LB state picking different paths, NAT port mappings, per-flow firewalls/conntrack, rate limiting, or intermittent backends. Use flow-path telemetry and controlled sampling; a single analyzer snapshot does not reveal every live path.

### Exercise 29 — PCAP on the Wrong Interface

An app runs inside a Pod egressing over a node overlay; you capture guest VM `eth0` and see no PodIP TCP/8080. Can you claim zero packets?

**Answer:** No. Outer tunnels/NodeIPs, eBPF redirection, SNAT, offloads, or separate namespaces may apply. Confirm CNI mode and exact vantage.

### Exercise 30 — When Is an Incident Proven Resolved?

A route table is fixed, the analyzer shows `Reachable`, and Flow Logs show `ACCEPT`. Enough to close an HTTP API incident?

**Answer:** Not yet. Re-test **from the actual source workload**, with the DNS-selected IP/port/protocol, business TCP/TLS/HTTP/gRPC requests, p95/error rates, and return paths. Check all affected clients/regions, negative security controls, and monitor through the load/time window that originally triggered failure.

## 36. Template for Reconciling Analyzers with Live Traffic

Use this template whenever **network configuration results** and **application symptoms** appear to disagree. Keep one record per flow/leg; if traffic traverses NAT, NVAs, proxies, or LBs, correlate legs with appropriate evidence instead of forcing one 5-tuple across every hop.

~~~text
INCIDENT:
Ticket, owner, severity, UTC start, and reproduction window:
Verbatim symptom: DNS / TCP refused / timeout / TLS / HTTP / gRPC:
Application request/host/path/method and business impact:
Error rate, p50/p95/p99 latency, and client cohorts:
Recent changes: DNS, route, firewall, NAT, LB, proxy, app deploy:
Cloud account/project/subscription, region/zone, VPC/VNet:
Workload running on VM, container, Pod, or external browser?

FLOW IDENTITY — ORIGINAL:
App source process/VM/Pod ID and namespace:
Virtual NIC, private IP, secondary IP/IPv6, subnet ID:
Application source IP/port, direction, protocol:
App URL/hostname, resolver, and A/AAAA/CNAME:
Selected destination IP, destination TCP/UDP port:
Any proxy/sidecar/mesh in path? Who performs DNS?
Start/end UTC and request/trace ID:
Expected outcome / observed exit code/error:

CONFIGURATION ANALYSIS:
Provider and tool/module:
AWS Reachability Analyzer / Azure IP flow verify/Next hop/
Connection troubleshoot / GCP Connectivity Tests or other:
Analysis ID/version/time/source/dest/protocol/port:
Static configuration analysis or live data-plane probe?
If live: actual probe source, duration, protocol, timestamp:
Reachable/blocked/unknown/unsupported and exact reason:
Modeled intermediate components and coverage gaps:
Effective route table, longest prefix, next hop, state:
SG/NSG/NACL/firewall rules and source/dest identities:
Have config snapshots been aligned with outage timing?
Is return path fully modeled by the analyzer?

ACTUAL DATA PLANE:
Client guest tcpdump/PCAP interface/filter/time:
SYN sent? SYN-ACK/RST received? Retransmissions?
Destination guest PCAP for matching tuple/time:
Next hop/NVA/firewall traffic logs, matched verdict:
Cloud Flow Logs resource/aggregation/sampling/log status:
Forward tuple and translated NAT tuple:
Return tuple/NAT session/conntrack validity:
TCP tuple for each leg across LB/HTTP proxy/mesh:
TCP/UDP/QUIC protocol and address family:
Cloud log ingestion time vs. event time:
Packet capture gaps, offload/NIC/interface limits:

APPLICATION EVIDENCE:
DNS lookup/actual selected remote IP:
TCP connect result/time:
TLS SNI, certificate/trust, ALPN:
HTTP status/path/body or gRPC status/trailers:
LB selected backend and health-check path:
Application log/error trace and request ID:
Read-only business probe from same source as user:
L7 policy/auth/WAF/rate limiting if applicable:

CONTRADICTION RESOLUTION:
What Tool A says within what scope:
What Tool B says at what interface/flow/time:
Which exact flow the application executed:
Do source, destination, protocol, and address family match?
Do both data sources share event time and config version?
Did NAT/Proxy/Load Balancer alter tuples and routes?
Are there supported-path gaps, missing captures, or sampled logs?
Hypothesis 1, supporting/contradicting evidence:
Hypothesis 2, supporting/contradicting evidence:
First failing point observed:
Additional data needed and remaining limits:

CHANGE & APPROVAL:
Root cause proven or only suspected:
Proposed narrow change: route/SG/NSG/NACL/NVA/NAT/LB/TLS/app:
Rule or route source/destination/port/protocol/zone:
Owner, approval, security review, cost/impact:
Canary, traffic cap, and stop criteria:
Rollback, config backup, recovery target:
Never open network access out of scope:

POST-CHANGE VERIFICATION:
Analyzer config path on current source/target:
Live probe or app request for exact flow/vantage/time:
Matching cloud flow/firewall/NAT/LB logs:
TCP SYN/SYN-ACK/ACK and TLS/HTTP/gRPC business pass:
Positive controls in previously failing source/subnet/region:
Negative controls and isolation intact:
Error rate/latency and monitoring window:
IPv4/IPv6, backend replicas, and load tests if relevant:
UTC resolved, verifier, open follow-ups:
~~~

### 36.1. Wrong Conclusion Example from Conflating Layers

"Analyzer reports Reachable and Flow Logs show `ACCEPT`, so the network infrastructure is definitely fine. HTTP 503 must be the client's fault."

**Why this fails:** `Reachable` describes configuration within tool coverage, `ACCEPT` describes policy at the logging vantage, and HTTP 503 can be emitted by the LB when the **LB→backend** leg fails due to routes, firewalls, ports, or health checks. Zero evidence exists yet for the backend leg.

### 36.2. Grounded and Scoped Conclusion Example

"Between 09:00–09:12 UTC, an app VM in subnet `10.42.10.0/24` called `api.example.com`, resolving via DNS to `203.0.113.80:443`. AWS Reachability Analyzer at 09:05 rated the path from the exact source ENI to the public endpoint reachable under AWS config. Guest PCAP confirms TCP SYN/SYN-ACK/ACK and TLS certificate verification succeeded. LB access logs with the matching request ID record HTTP 503 due to zero healthy upstreams; backend logs indicate TCP/8080 health checks were rejected on the private network. Analyzer and frontend flow-log outputs do not contradict: **client→LB works**, and the fault sits on **LB→backend**. Matched backend firewall/health-check evidence is still needed to pinpoint the exact rule; modify only approved backend policies or health paths. Post-check must verify real URL/Host, backend health, business HTTP 200, and negative controls."

This is a **hypothetical illustration**. In real incidents, never say "confirmed rule X" without pulling the matched rule verdict; state "suspected" and list the follow-up check.

### 36.3. When Observations Are Missing

Lacking packet-capture permissions, disabled VPC Flow Logs, or an analyzer lacking coverage for a hybrid next hop never turns speculation into fact. Explicitly state the **evidence gap**: "Control-plane routes verified; no packet-level telemetry exists at the NVA or backend; drop point remains isolated only so far." Then choose a **safe, narrow, approved** diagnostic step instead of making broad rule edits.

## 37. Verification Checklist

- [ ] Topic matched: **reconciling provider path analyzers with live traffic**.
- [ ] Separated control-plane config, data-plane flows/captures, and TLS/HTTP/business outcomes.
- [ ] Understood AWS VPC Reachability Analyzer checks configuration and **sends no application traffic**.
- [ ] Understood Azure IP flow verify checks NSG rules without guaranteeing routes, NVAs, or TCP listeners.
- [ ] Understood Azure Next hop/effective routes are route analysis, not HTTP requests.
- [ ] Distinguished Azure Connection troubleshoot/Connection Monitor as capable of **active probes** from supported sources.
- [ ] Knew GCP Connectivity Tests offer configuration analysis and **live data-plane analysis where supported**; inspected actual outputs.
- [ ] Knew VPC/VNet Flow Logs are aggregated/sampled flow metadata, not PCAPs.
- [ ] Knew Packet Mirroring/guest PCAPs capture traffic **at one vantage**, not across the entire cloud fabric.
- [ ] Verified exact cloud account/project/subscription, resource IDs, region/zone, and VPC/VNet.
- [ ] Recorded actual source VM/Pod/process, virtual NIC, private IP, source port, and proxy/mesh identity.
- [ ] Captured actual destination IP dialed by the app, not just hostname or admin-laptop DNS.
- [ ] Separated A/AAAA, IPv4/IPv6 routes, public/private endpoints, and split-horizon DNS.
- [ ] Recorded exact protocol/port: TCP, UDP/DNS, QUIC, gRPC—never substituting ping for TCP.
- [ ] Aligned analyzer and app across source, destination, port, protocol, timestamp, and IP family, or noted differences.
- [ ] Verified subnet/effective routes/next hops/route states on the exact resource rather than one route table by name.
- [ ] Checked SG/NSG/NACL, cloud firewalls/NVAs, and host firewalls **separately**.
- [ ] Avoided equating reachable routes / SG Allow / Flow Log `ACCEPT` with HTTP 200.
- [ ] Separated TCP SYN retransmissions, active RST refusals, and established connections.
- [ ] On TCP timeouts, evaluated both outbound SYN and return SYN-ACK instead of blaming client capture alone.
- [ ] Checked return routes, NAT state, stateless ACL ephemeral ports, and firewall symmetry.
- [ ] With SNAT, correlated pre-NAT/post-NAT source/destination/ports and logging vantages.
- [ ] With reverse proxies/LBs, separated client→VIP and proxy→backend into distinct legs.
- [ ] Checked selected LB/backend/health checks and app request IDs on HTTP 502/503/504.
- [ ] Avoided using direct client→private backend tests to refute a healthy website served through an LB.
- [ ] Checked flow-log enablement scope, schema, sampling, aggregation, ingestion lag, and `log-status`.
- [ ] Refused to interpret absent log records as proof of zero packets.
- [ ] Aligned analyzer snapshots with event timestamps, route/policy edits, and connection/DNS caches.
- [ ] For GCP Cloud NAT, Azure NAT, and AWS NAT, applied provider-specific semantics instead of cross-cloud assumptions.
- [ ] Identified NVA/third-party/on-prem segments outside analyzer coverage and gathered supplemental evidence.
- [ ] Scoped packet captures to the exact interface/namespace, accounting for tunnels/offloads/filters/capture gaps.
- [ ] Safeguarded PCAPs, flow logs, NAT mappings, hostnames, tokens/credentials, and internal IPs per policy.
- [ ] Refrained from enabling VPC-wide Traffic Mirroring or unbounded logging/captures without approval.
- [ ] Refrained from restarting gateways/NAT/NVAs, flushing conntrack, disabling firewalls, or opening any/any by guesswork.
- [ ] Kept probes read-only, timeout/rate-capped, targeted at authorized endpoints, with zero production side effects.
- [ ] Ensured all changes carry an owner, security approval, canary, stop criteria, rollback, and blast-radius assessment.
- [ ] Re-verified from the real source with matching URL/IP/port/protocol/time and real TLS/HTTP/gRPC business outcomes.
- [ ] Checked latency, error rates, and NAT/conntrack capacity under the hours/load that caused failure.
- [ ] Confirmed positive controls pass and unauthorized negative controls remain denied.
- [ ] Distinguished **observed evidence**, **conditional conclusions**, and **unverified gaps** in reports.

**Core principle:** **Never treat a configuration-analysis result as packets actually moving, and never treat a flow-log `ACCEPT` as application success.** To reconcile them properly, align **source NIC/identity → destination IP/port/protocol → timestamp → route/policy state**; then use flow logs, PCAPs, and NAT/LB telemetry to verify packets both ways, followed by TCP, TLS, HTTP/gRPC, and live business behavior. Whenever two tools appear to disagree, look for **differences in endpoint, vantage, timestamp, IP family, NAT/proxy translation, or tool coverage** before modifying routes, firewalls, or gateways by guesswork.
