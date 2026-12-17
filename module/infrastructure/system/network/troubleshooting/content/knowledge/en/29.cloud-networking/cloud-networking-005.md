# Isolating Peering, Transit Gateways, and Overlapping Address Spaces

An application in cloud network **VPC-A** (`10.10.0.0/16`) calls an API in **VPC-B** (`10.20.0.0/16`) over a peering connection. DNS returns `10.20.4.25` as expected, yet TCP/443 times out. The operations team sees the peering status is `Active` and concludes "the network is up, so the app must be broken." Inspecting the paths reveals that A's app subnet route table has a route to B, while the subnet running the API in B **lacks a return route to `10.10.0.0/16` via the peering connection**. SYN reaches B, yet SYN-ACK never gets back to the source; neither DNS nor peering status substitutes for bidirectional evidence.

Another incident arises after merging two business units: **VPC-B and VPC-C both use `10.20.0.0/16`**. Even with a transit gateway/hub, a packet addressed to `10.20.4.25` carries no tag saying "intended for VPC-B or VPC-C." Trying to place two identical routes into the same routing domain cannot disambiguate the destination without address-space separation, address translation, or an explicitly designed connectivity mechanism. Some providers reject peering between overlapping CIDRs outright; some transit attachments can exist without propagating the overlapping route. Read the **actual rules of the service in use**—never assume a transit intermediary magically resolves duplicate IPs.

This lesson belongs to the **Cloud Networking** chapter of the `NETWORK_TROUBLESHOOTING` module. Its objective is practicing a diagnostic process from symptoms/blast radius to DNS, IP, routing, TCP, TLS, and HTTP using route tables, flow logs, packet captures, and controlled tests to isolate root causes instead of modifying configurations by guesswork. The lesson focuses on **peering, transit gateways/hubs, and overlapping address spaces**, featuring multi-cloud conceptual examples and provider-specific checks to verify in real environments.

> **Safety & Scope:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are documentation ranges; private CIDRs and resource names in this lesson are illustrative, not real organizational assets. Peering, route tables, TGW associations/propagations, security groups, NSGs, firewalls, and DNS affect many workloads. Only run **scoped read/check commands you are authorized for**, noting that some diagnostic tools incur cost or require elevated access. Never create attachments, enable route propagation, delete blackholes, open wide firewall rules, change CIDRs, edit NAT, or enable packet mirroring in production just "to test" without an owner, change plan, rollback, and security review. Flow logs and captures may expose client IPs and system identities; restrict storage and sharing.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish direct **VPC/VNet peering**, transit hubs/gateways, site-to-site VPNs, private connectivity, and application-level private endpoints.
2. Draw **both directions** of a flow including source/destination IPs, ports, subnets, VPCs/VNets, attachments, and return path.
3. Determine the selected route using **longest prefix match**, priority/static/propagated routes, and vendor-specific rules.
4. Read the route table attached to the **actual subnet/route domain**, not just any table containing a matching route.
5. Explain why peering normally does not create **transitive connectivity** and why a hub can enable transit when configured properly.
6. For transit gateways, verify attachments, associations, propagations, the ingress route table, next hops, and the return route.
7. Separate `available/active` connection state from actual TCP/443 usability.
8. Distinguish network routing, stateful firewalls/security groups, stateless ACLs, appliances/NVAs, DNS, and application layers.
9. Identify **CIDR overlaps**, overlapping sub-ranges, local routes taking precedence, and suppressed/unavailable routes.
10. Evaluate conflict-resolution options such as **renumbering**, NAT with non-overlapping translated prefixes, PrivateLink/private endpoints, or application proxies, along with their risks.
11. Use flow logs, route diagnostics, and boundary captures to pinpoint where SYN or SYN-ACK disappears.
12. Separate DNS, TCP, TLS, HTTP, and proxies from a blanket "peering/TGW is broken" conclusion.
13. Build a comparison matrix across subnets, AZs/zones, accounts/projects/subscriptions, destination prefixes, and timestamps.
14. Write an incident report containing topology, route tables, CIDRs, security policies, evidence, hypotheses, and owners.

## 2. Shared Vocabulary: VPC, VNet, Attachment, Route Domain

Providers do not name every object identically:

| Concept | AWS commonly calls | Azure commonly calls | Google Cloud commonly calls |
|---|---|---|---|
| Logical private network | VPC | VNet | VPC network |
| Subnet | Subnet (per AZ) | Subnet | Subnet (regional) |
| Direct peering | VPC Peering Connection | VNet Peering | VPC Network Peering |
| Transit hub | Transit Gateway (TGW), Cloud WAN per design | Virtual WAN hub, hub VNet/NVA, Virtual Network Gateway | Network Connectivity Center / router/appliance/hub per design |
| Route tables | VPC route tables; TGW route tables | Effective routes/UDRs, system/BGP routes | VPC routes, dynamic routing, policy routes per service |
| Network firewall | Security Group, NACL, Network Firewall, appliance | NSG, Azure Firewall/NVA, policies | VPC firewall rules, hierarchical policies, appliance |
| Private service link | PrivateLink/VPC endpoint | Private Link/private endpoint | Private Service Connect |

This table **translates terminology**; it does not imply feature parity, identical control planes, route propagation, or identical overlap handling. For example, AWS TGW **route table association/propagation** is a specific mechanism; an Azure hub VNet does not automatically share those exact tables or behaviors.

### 2.1. Three Separate Things: Connection, Route, Dataplane

- **Connection object:** peering/attachment/tunnel in `Active` or `Available` state.
- **Route/control plane:** source subnet routes to the attachment, the hub receives and picks the right next hop, and the destination has a return route; routing domains must see the needed prefixes.
- **Dataplane/policy:** firewalls, ACLs, appliances, NAT, MTU, and endpoints permit packets both ways.

A healthy connection object is a **necessary condition in a topology**, not sufficient proof a flow traverses the entire chain.

## 3. Start with One 5-Tuple and Timestamp

An engineer must describe **one reproducible failure**, e.g.:

```text
Source instance/app: 10.10.3.14:52722 (VPC-A, subnet app-a)
Destination:         10.20.4.25:443   (VPC-B, subnet api-b)
Protocol:            TCP
When:                2026-12-08T10:23:10+07:00
Expected path:       A subnet -> peering pcx-ab -> B subnet
Observed:            TCP SYN retransmits; no SYN-ACK at source
DNS:                 api.internal.example -> 10.20.4.25
```

If an HTTP request passes through a proxy/LB/NAT, **multiple 5-tuples** may exist. Confirm whether the real client connects to a **proxy IP** or the backend API IP; current DNS may also differ from DNS at the time of failure.

| Attribute | Why it matters |
|---|---|
| Source subnet/AZ/account | Picks the right route table, ACL, and network boundary |
| Destination IP and CIDR | Determines longest-prefix route and overlap |
| Protocol/port | Firewalls treat TCP/443 differently from UDP/443 and ICMP |
| Timestamp | Aligns route changes, attachment states, flow logs, and connections |
| Original and translated source | NAT/firewalls/backends may see a different IP |
| DNS answer and actual remote IP | Never assume current DNS equals the failing request's target |
| Expected return path | Governs statefulness and asymmetric routing |
| App/SNI/HTTP Host | TCP PASS can still fail TLS/HTTP |

**Minimum requirement:** a **forward and return path diagram** with real IPs/ports, not just VPC names.

## 4. Direct Peering: Model and Non-Transitive Limit

Peering typically connects two logical networks directly under provider constraints:

```text
VPC-A 10.10.0.0/16                   VPC-B 10.20.0.0/16
  app 10.10.3.14                        API 10.20.4.25
       |                                      ^
       v                                      |
  subnet route -> [peering A-B] -> subnet route
       ^                                      |
       |<---------- response/return ----------+
```

In most public cloud implementations, **peering is non-transitive**:

```text
VPC-A <--peering--> VPC-B <--peering--> VPC-C

No default route exists for A -> C through B.
```

If A must talk to C, a supported topology/feature is required (usually direct A–C peering if non-overlapping and within limits, or a proper transit hub). Never add an "A→C via peer B" route expecting B to forward like a generic router; managed peering services usually **do not allow a peered network to act as transit** that way.

### 4.1. Active Peering Does Not Auto-Create All Needed Routes

An accepted peering may still require routes on **each side** in the right route tables/subnets depending on the provider. Firewalls/SGs/NACLs and DNS options may also need separate configuration.

In AWS VPC peering, you typically add routes in the relevant VPC subnet route tables pointing to the peering connection and ensure prohibited CIDR overlaps are absent. In Azure VNet peering, effective system routes to the peered VNet may populate automatically, yet UDRs, forwarded traffic, and gateway settings can affect behavior—**do not apply AWS-style "add peering route" commands to Azure**. In GCP VPC Network Peering, verify exchanged subnet routes, custom-route import/export settings, and route precedence; **do not assume every custom/BGP route propagates across peers**.

### 4.2. Peering and Traffic Forwarding Through an Appliance

When a hub VNet hosts an NVA/firewall, clouds may require enabling **allow forwarded traffic**, UDRs, and appliance routing/return paths so traffic transits the hub. A route to the peering alone fails if network policy or peering semantics disallow forwarding. Confirm the provider's supported path before designing or assigning blame.

## 5. Transit Gateway / Hub: Adding a Routing Decision in the Middle

Conceptual AWS TGW example:

```text
VPC-A 10.10.0.0/16
   |
   | VPC subnet route -> TGW attachment att-A
   v
+-------------------------------------------+
| Transit Gateway                            |
| Ingress att-A associated with RT-APP      |
| RT-APP routes 10.20.0.0/16 -> att-B        |
+-------------------------------------------+
   |
   | att-B -> VPC-B
   v
VPC-B 10.20.0.0/16 -> API 10.20.4.25
```

Unlike direct peering, a transit hub centrally connects multiple spokes, **yet does not grant full-mesh reachability automatically**. Verify subnet routes, attachments, route table associations, route propagation/static routes, firewalls, and the return path.

### 5.1. Two Route Table Types to Distinguish in AWS TGW

1. **VPC subnet route table:** an instance/ENI in subnet A selects the TGW attachment as next hop for prefix B.
2. **Transit Gateway route table:** packets entering TGW via **attachment A** look up the TGW table **associated with `att-A`** to pick attachment B or blackhole.

Then inside VPC-B, local VPC delivery reaches the API. When the API replies to `10.10.3.14`, VPC-B's subnet route table must also route to TGW; packets entering TGW via `att-B` look up the table **associated with `att-B`** to select `att-A`. Those are **two TGW lookups that may use two different tables**.

### 5.2. Association vs. Propagation

- **Association:** binds an attachment so traffic **entering from it uses a specific TGW route table** to look up destinations (per TGW semantics).
- **Propagation:** publishes an attachment's routes/prefixes **into one or more TGW route tables**, depending on attachment type and config.
- **Static route:** operator defines a prefix and attachment target or blackhole per policy.
- **Blackhole route:** intentionally drops/does not forward a prefix in the respective TGW route table.
- **Default route:** a broad prefix (e.g., `0.0.0.0/0`) can steer traffic to a firewall/appliance, risking bypass or loops if misdesigned.

**Never infer:** "B enabled propagation into RT-B, so A can see B." Inspect the **RT associated with `att-A`**, which is where A's ingress packets actually perform lookups.

### 5.3. Transit Gateway Does Not Replace Security Policies

Even if TGW route tables deliver SYN to VPC-B, subnet/ENI SGs, NACLs, cloud firewalls, appliances, or the host OS can still drop it; TGW transit never opens TCP/443 or starts a service listener.

## 6. Forward and Return Paths: Two Graphs Not Symmetric by Default

AWS TGW example:

```text
Forward:
A app subnet route (10.20.0.0/16 -> TGW)
    -> att-A ingress
    -> associated TGW RT-A (10.20.0.0/16 -> att-B)
    -> VPC-B local delivery
    -> API 10.20.4.25:443

Return:
API 10.20.4.25:443
    -> B API subnet route (10.10.0.0/16 -> TGW)
    -> att-B ingress
    -> associated TGW RT-B (10.10.0.0/16 -> att-A)
    -> VPC-A local delivery
    -> app 10.10.3.14:52722
```

Verifying the **forward** route solves only half the problem. Some stateful firewalls require both directions to hit the same state-tracking point; if the return path traverses another appliance, it may be dropped as an invalid connection.

### 6.1. Why Ping Alone Is Insufficient

- ICMP may be blocked by policy even when TCP/443 is permitted.
- Pinging a TGW attachment or cloud gateway is not necessarily supported like pinging a host.
- A host may answer ICMP while no TCP listener exists.
- TCP success to an IP does not prove TLS SNI/cert or HTTP Host is right.

Measure **the protocol and port the application actually uses**, combining routes and flow logs to avoid "ping fails = peering broken."

## 7. Longest-Prefix Match and Where Overlapping Routes Surprise You

A routing table contains:

```text
10.20.0.0/16    -> transit-gateway
10.20.4.0/24    -> firewall-appliance
0.0.0.0/0       -> internet-egress
```

Destination `10.20.4.25` falls inside all three prefixes; under standard longest-prefix match, `10.20.4.0/24` (most specific) wins absent cloud policy-based routing/exceptions. Thus seeing `10.20.0.0/16 -> TGW` does not prove packets go to TGW: a more specific prefix, local route, or policy can steer them elsewhere.

Items to record:

1. Actual destination IP and longest matching prefix.
2. The **effective** table/route domain at the source interface/subnet.
3. Static/propagated/system/local route precedence per provider.
4. Any blackhole/disabled/unavailable route state.
5. Any appliance insertion or policy routes overriding destination-IP routing.
6. Whether the route is actually propagated/accepted or merely *advertised* at the control plane.
7. Return path independently evaluated via longest-prefix/route policies.

**Never assert a universal tiebreaker like "static always beats propagated" across all clouds.** Services, versions, and route types have specific precedence; check effective routes and provider documentation/configuration.

## 8. Overlapping CIDRs: IP Packets Carry No VPC Label

Example:

```text
VPC-A: 10.10.0.0/16
VPC-B: 10.20.0.0/16  -> backend B 10.20.4.25
VPC-C: 10.20.0.0/16  -> backend C 10.20.4.25
```

From A, a packet `dst=10.20.4.25` **cannot state by itself** "go to B" or "go to C." If one route domain receives the same prefix from two attachments, explicit partitioning, translation, or route-selection policies are needed; a standard table cannot provide **simultaneous, unambiguous** reachability to both overlapping targets.

### 8.1. Overlap Types to Distinguish

| Type | Example | Risk |
|---|---|---|
| Exact overlap | B `10.20.0.0/16`, C `10.20.0.0/16` | Cannot distinguish any address |
| One subnet inside another network | B `10.20.0.0/16`, C `10.20.4.0/24` | The `/24` route can hijack traffic from B |
| Partial overlap | B `10.20.0.0/17`, C `10.20.64.0/18` | Traffic to intersection is ambiguous |
| Source and destination overlap | Client A `10.20.4.14`, server B `10.20.4.25` | Local route/ARP/neighbor lookup captures traffic |
| On-prem vs. cloud overlap | Data center `10.0.0.0/8`, cloud `10.20.0.0/16` | Aggregated BGP routes, local prefixes, split DNS |
| IPv6 overlap | Two networks use the same ULA/prefix | Same ambiguity in v6 routing domain |

**Two non-overlapping CIDRs** still do not rule out overlaps in intermediate/on-prem networks or secondary VPC CIDRs. Account for all connected IPv4/IPv6 routes, including peered/transit/VPN prefixes and ranges reserved for NAT, firewalls, and DNS forwarders.

### 8.2. Overlaps Can Be Rejected at Peering Creation

AWS VPC Peering and other managed peering services typically **refuse direct peering between VPCs/VNets with overlapping address ranges** per provider rules. The failure then surfaces in the **control plane** (creation/acceptance failed), before any packet ever crosses peering.

Do not write a runbook saying "create peering then add routes to work around overlap" if the API forbids it. Verify provider constraints, current CIDR blocks, and interconnection plans.

### 8.3. TGW Attachment May Exist While Its Route Is Suppressed

In some AWS Transit Gateway setups, if a VPC's CIDR overlaps an already-attached VPC, the overlapping CIDR's route may **fail to propagate** into the TGW route table as the operator expects. Thus:

```text
Attachment att-C state: available
Propagation checkbox: enabled
TGW route table RT-A: no usable route to C 10.20.0.0/16
```

These are two different states. An available attachment does not prove C's route exists in the table or that traffic distinguishes B/C. During investigation, **read actual TGW route entries** and target attachments rather than trusting the `propagation enabled` flag.

### 8.4. Local CIDR Routes Can Prevent SYN from Leaving the Network

If source and remote share an overlapping address/subnet, the OS or cloud VPC router may treat the destination as **local** and attempt neighbor discovery or local VPC delivery instead of sending to peering/TGW. Adding a broader route to the remote may fail to beat the local route/priority or be rejected by the provider. Diagnose via route lookups and real source/destination subnets before checking remote firewalls.

## 9. Security Is a Separate Layer—Never Blend It with Routing

A packet can take the exact right path and still be denied:

| Layer | Question | Example |
|---|---|---|
| Security group / instance firewall | Are source/destination/protocol/port allowed? | API TCP/443 allows only `10.10.0.0/16` |
| NACL / stateless ACL | Are both request and return ephemeral ports permitted? | Return TCP to port 52722 blocked |
| Cloud firewall/NVA | Do zone/interface/identity rules and state match? | Subnet A denied on transit |
| Host OS firewall | Does the host actually accept SYN? | `nftables` DROP on API host |
| DNS policy | Do A/AAAA point to a reachable endpoint? | Split DNS returns a different private IP |
| Application/TLS | Do Host/SNI/cert/authz match? | TLS cert mismatch after route change |

**Stateful security groups** usually track connections within supported scope, yet never assume every firewall/ACL on every cloud is stateful. **Stateless NACLs** require checking both directions, including ephemeral destination ports on replies. A hub firewall appliance can drop packets due to asymmetric routing even when cloud SGs permit them.

## 10. Private DNS Names Do Not Cross Peering/Transit Automatically

Suppose `api.internal.example` resolves to `10.20.4.25` in VPC-B, yet clients in A fail to resolve it:

- Peering/TGW **does not automatically share all private DNS zones** across networks.
- AWS VPC peering offers DNS resolution options for specific cases, yet does not replace a cross-VPC private hosted zone / Resolver endpoint / rule design when needed.
- AWS TGW forwards IP packets; it does not automatically provide cross-VPC private DNS resolution.
- Azure Private DNS zones require VNet links, DNS Private Resolver/forwarding, and specific settings.
- GCP Cloud DNS private/peering/forwarding zones are distinct from dataplane VPC Network Peering.
- On-prem conditional DNS forwarding can take a different path from TCP traffic to the backend.

**Workflow:** record the exact DNS server the client queries, A/AAAA answers, TTL, and actual socket IP. If the query returns NXDOMAIN, no SYN was sent to the backend to blame peering. If DNS PASSes, proceed to check routing, firewalls, and the service.

### 10.1. Split-Horizon Causes One Hostname to Point to Multiple Domains

`api.internal.example` might return:

```text
From VPC-A DNS view: 10.20.4.25
From on-prem DNS:    172.16.7.50
From public DNS:     NXDOMAIN
```

Such differences can be **intentional design**. Never switch a client resolver to public DNS just because it responds quickly; check routing, identity, and private DNS zones per policy.

## 11. Risks of Appliances/NVAs in Hub-and-Spoke

A hub can force traffic through a firewall/appliance:

```text
Spoke-A -> route to hub firewall -> route to Spoke-B
Spoke-B -> return route via hub firewall -> Spoke-A
```

If requests pass through `appliance-1` while replies return through `appliance-2` without shared state, a stateful firewall may drop replies lacking a matching session.

Check:

- Route tables attached to source subnets, firewall interfaces, and destinations.
- Hub/tunnel/attachment appliance-mode support, AZ affinity, and symmetry per provider.
- Whether source/destination NAT occurs on the firewall.
- BGP-learned routes, UDRs/static routes, and prefix precedence.
- Firewall flow logs/drop reasons and two-sided packet captures.
- Whether return paths are engineered to hit the same stateful device/zone.
- Appliance health, CPU, conntrack, or port exhaustion.

**Do not toggle appliance mode on or off based on a single SYN timeout.** Depending on TGW/NVA/HA architecture, that change can reroute huge traffic volumes and cause wide disruption.

## 12. TCP, TLS, and HTTP Layers After Routing Succeeds

A TCP/443 flow across peering/TGW can reach the backend yet fail TLS/HTTP:

```text
DNS A correct -> route A/TGW/B correct -> TCP 3-way handshake
                                        |
                                        +-- TLS SNI/certificate mismatch
                                        +-- mTLS client cert/trust failure
                                        +-- Proxy/WAF returns HTTP 403
                                        +-- App listener returns HTTP 503
```

Never call HTTP 403 "peering is broken" once the request reached an application gateway that returned a status. Conversely, empty app logs can mean packets dropped earlier or a proxy failed to forward; correlate flow logs and proxy logs.

When probing HTTPS to a specific backend IP using `curl --resolve`, preserve the URL hostname/SNI and TLS verification; through a forward proxy, the proxy may resolve the origin itself. Never use `--insecure` to "prove the network works," and never bypass gateways/allowlists without authorization.

## 13. Exit Criteria for One Isolation Pass

Each diagnostic pass must answer three questions:

1. **Which boundary did packets reach?** Client subnet → peering/TGW attachment → TGW route table → destination subnet → host/firewall → app.
2. **What does the next boundary need to forward?** Effective route/propagation, peering state, non-overlapping prefixes, security policies, and return path.
3. **What data falsifies the current hypothesis?** Packet captures, accepted/rejected flow logs, route analyzers, or two-sided SYN/SYN-ACK timelines.

If you do not yet know which **effective** route table applies to the subnet or which TGW table associates with the attachment, do not propose changing SGs or opening firewalls. If TCP/443 already connected and TLS rejects the certificate, do not add another TGW route for that prefix to fix an identity error.

## 14. Read the "Effective Route," Not Just an Expected Route

In multi-subnet architectures, a VPC can have several route tables. Subnets may have explicit associations or inherit a main/default route table per provider semantics.

Record **at both A and B**:

- Which subnet holds the actual source and destination instance/ENI?
- Which route table applies to that subnet, including implicit/main associations?
- Which prefix **most specifically** matches `10.20.4.25`?
- Is the target/next hop a peering connection, TGW, firewall/NVA, VPN gateway, private endpoint, local, or blackhole?
- Is the route currently active or stale/missing/blackhole?
- Does another subnet in the same VPC use a **different route table**, explaining differing test results?
- Does the **backend's subnet** route back to the original source IP or a NATed source IP?
- Are there IPv4/IPv6 differences or source/protocol policy routes?

### 14.1. Main Route Tables Are Easily Missed

For instance, an operator reads custom table `RT-A-public` showing `10.20.0.0/16 → TGW`, while the actual source instance sits in a subnet bound to **`RT-A-private`** lacking the route. Never write "VPC-A has the route" just because some table in the VPC contains it.

On AWS, inspect VPC route table associations, including the **main route table** used by subnets lacking explicit associations. On Azure, inspect **NIC effective routes** to see combined UDR/system/BGP routes instead of reading a standalone route table resource. On GCP, check route selection in the exact VPC/network and applicability to the instance/subnet rather than projecting AWS route-table mechanics onto GCP.

### 14.2. Source-Side Routes Differ from Destination-Side Routes

A TGW route table can deliver packets to `att-B` while VPC-B's backend subnet lacks a route back to `10.10.3.14`. Evaluate both directions on your diagram—**never** infer return routing from forward routing.

## 15. AWS VPC Peering: How to Inspect the Boundaries

For a VPC-A ↔ VPC-B example, a typical read-only inspection set (IDs are placeholders; replace with owner-supplied IDs):

```bash
# Connection state, both VPCs, CIDRs, and options
aws ec2 describe-vpc-peering-connections \
  --vpc-peering-connection-ids pcx-EXAMPLE

# Route tables in VPC-A; check associations/main
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-A

# Repeat for VPC-B (possibly another account/region if authorized)
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-B

# All address blocks including secondary VPC CIDRs
aws ec2 describe-vpcs --vpc-ids vpc-EXAMPLE-A vpc-EXAMPLE-B
```

These commands illustrate read-only API calls; `vpc-EXAMPLE-A` is an illustrative symbol, not a valid ID to run literally. Select the exact profile/region/account, record scope and timestamp, and omit confidential identifiers from public reports.

Evaluation order:

1. Does the peering connection exist with the right requester/accepter VPC IDs, owner accounts, and regions?
2. Is peering state `active`/`available`, or `pending`/`rejected`/`deleted`?
3. Do CIDRs on both sides overlap, including secondary blocks?
4. Which route table does the source subnet use? Does B's prefix point to the right `pcx-...`?
5. Does B's destination subnet have a return route to A via the right `pcx-...`?
6. Do SGs/NACLs on both sides and the host OS allow TCP/443 plus ephemeral returns?
7. Are private DNS resolution options, Route 53 Resolver rules, or private hosted zones involved?
8. Do flow logs on source/destination ENIs show hits (`REJECT`/`ACCEPT`) at the exact request time?

### 15.1. Active Status Does Not Prove Usable Routes

`Active` describes the connection object. Missing routes, wrong `pcx` targets, subnets attached to different route tables, or SG denies still cause TCP timeouts.

### 15.2. Route to `10.20.0.0/16` Exists, Yet Which CIDR Holds Backend `10.20.4.25`?

A VPC may hold multiple CIDR blocks, and a backend may use a secondary IP or subnet. Identify primary/secondary VPC CIDRs, subnets, and the exact ENI private IP rather than trusting an old aggregate route if the backend moved to an unpeered/unrouted block.

### 15.3. Do Not Bridge Peering Through VPC-B

A↔B and B↔C do not naturally allow A→C by treating B as a managed peering transit router. If A→C is genuinely required, owners must adopt a supported topology like direct A↔C (if non-overlapping and within limits) or a proper transit hub. Avoid adding routes from A to C via peering B when the service does not support such forwarding.

## 16. AWS Transit Gateway: Verifying Attachments and Route Tables

With TGW, saying "B is attached to TGW" is not enough. Inspect **attachment type, state, association, propagation, and selected TGW route**.

Illustrative read-only AWS CLI commands:

```bash
# Overview of transit gateways, if authorized
aws ec2 describe-transit-gateways

# TGW route tables
aws ec2 describe-transit-gateway-route-tables \
  --filters Name=transit-gateway-id,Values=tgw-EXAMPLE

# VPC attachments to TGW
aws ec2 describe-transit-gateway-vpc-attachments \
  --filters Name=transit-gateway-id,Values=tgw-EXAMPLE

# Associations of a TGW route table
aws ec2 get-transit-gateway-route-table-associations \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A

# Propagations into a TGW route table
aws ec2 get-transit-gateway-route-table-propagations \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A
```

Flags vary by AWS CLI version and IAM permissions; target the TGW's exact account/region. Cross-account attachments/ARNs may require querying from the owner account for full visibility. `AccessDenied` indicates a read permission boundary, not that an attachment does not exist.

### 16.1. Perform Lookups by Ingress Attachment, Not by "Target" Table Name

Suppose:

```text
TGW attachments:
  att-A: VPC-A
  att-B: VPC-B
TGW RT associations:
  att-A -> RT-APP
  att-B -> RT-SHARED
Propagations:
  att-B CIDRs propagated into RT-APP
  att-A CIDRs propagated into RT-SHARED
```

Forward A→B: packets arrive from `att-A`, looking up **RT-APP** for destination CIDR B. Return B→A: packets arrive from `att-B`, looking up **RT-SHARED** for prefix A.

An operator checking only `RT-SHARED` to debug forward A→B can completely miss a missing route inside `RT-APP`.

### 16.2. Searching a Prefix in a TGW Route Table

With proper permissions and tooling:

```bash
# Exact-match search in the RT associated with ingress attachment
aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id tgw-rtb-EXAMPLE-A \
  --filters Name=route-search.exact-match,Values=10.20.0.0/16
```

An exact-match search for `10.20.0.0/16` checks only **that exact prefix**. If `10.20.4.0/24` (more specific) or a `0.0.0.0/0` fallback exists, answering "which route is actually chosen for `10.20.4.25`?" requires inspecting all applicable prefixes, statuses/priorities, and effective selection rules. Never treat one exact-match query as a complete route lookup.

### 16.3. Static, Propagated, Blackhole, and Attachment State

Inspect each route entry field:

- `DestinationCidrBlock`: prefix.
- `TransitGatewayAttachments`: target attachments involved.
- `Type`: static or propagated per API.
- `State`: active or blackhole/unusable.
- Whether propagation is actively working, not just toggled on.
- Whether the target attachment is `available` or was deleted/recreated.
- Whether the VPC attachment spans subnets/AZs covering the expected path.

In CIDR-overlap scenarios, AWS TGW may **suppress propagation** of the duplicate CIDR even when the attachment exists. If the route to B points to C by mistake or is blackholed, document the exact evidence rather than trying to "force propagate" blindly.

### 16.4. TGW Attachment Subnets and AZs Matter

An AWS TGW VPC attachment binds to selected subnets across AZs. When a workload sits in an AZ not covered by the attachment design, AZ/subnet routing issues can occur. Never assume an `available` attachment guarantees uniform paths for every subnet/AZ in the VPC. Compare instance AZ, attachment subnets, and inter-AZ paths against current service/config rules.

### 16.5. TGW Peering Does Not Auto-Sync Global Route Tables

In TGW-peering architectures across TGWs, verify static routes and route propagation semantics per attachment type and region. Never assume TGW-B learns every new prefix in TGW-A just because peering shows `available`. Both TGW route tables and both VPC subnet tables **on both sides** still require forward/return verification.

## 17. Finding the Effective Route Table of an AWS Instance

A very common fault: TGW holds the route, yet the VPC subnet table fails to send traffic to TGW.

Workflow:

```text
Source instance ENI 10.10.3.14
  -> VPC subnet subnet-a1
  -> effective VPC route table rt-APP-A
  -> route for 10.20.4.25
  -> TGW attachment att-A
  -> ingress TGW associated RT-APP
  -> att-B
```

Read-only commands for instance/subnets/ENIs (IDs are placeholders):

```bash
aws ec2 describe-instances --instance-ids i-EXAMPLE
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE-A
```

If a subnet has no explicit association, find the VPC's main table in the API output; do not assume a custom table applies simply because its name contains "app." With multiple ENIs/secondary IPs, a socket/app's source IP may use a different interface and route path than expected. Record exact source ENI, attachment, and subnet.

## 18. Azure VNet Peering: Effective Routes and Forwarded Traffic

In Azure, VNet peering normally provides direct connectivity between non-overlapping VNets subject to constraints, with routing reflected in **system routes/effective NIC routes**. Cross-check:

- Peering objects A→B and B→A, connection status, and VNet IDs.
- Address spaces of both VNets; any overlaps?
- VNet peering settings such as `allowVirtualNetworkAccess`, `allowForwardedTraffic`, and gateway transit / remote gateways if designed.
- Effective routes on **both source and destination NICs**, covering system/UDR/BGP routes.
- NSGs at NIC/subnet, Azure Firewall/NVA, or hub route policies.
- DNS Private Resolver / private DNS zones and cross-VNet resolution.
- Return path, especially with hub/spoke/NVA/Virtual WAN.

Illustrative read-only Azure CLI commands:

```bash
# VNet and address spaces
az network vnet show \
  --resource-group rg-example-a \
  --name vnet-a

# Peerings on VNet A
az network vnet peering list \
  --resource-group rg-example-a \
  --vnet-name vnet-a

# Effective route table on the source machine's NIC
az network nic show-effective-route-table \
  --resource-group rg-example-a \
  --name nic-app-a

# Effective NSG rules for the NIC, if API/permissions allow
az network nic list-effective-nsg \
  --resource-group rg-example-a \
  --name nic-app-a
```

Resource names are examples; effective routes/NSG outputs require the exact subscription/tenant/RBAC, and the VM/NIC must be in a state supported by the diagnostic APIs. With Azure Virtual WAN, hub route propagation/association has **its own model** compared to AWS TGW. Never impose `att-A`/`TGW RT-A` terminology as mandatory Azure concepts.

### 18.1. UDRs Can Override Default Peering Paths

A peered VNet receives system routes to remote prefixes, yet a more specific UDR or an NVA route can divert traffic through a firewall. When the cloud analyzer reports next hop `NVA`, do not claim "peering lacks a route"; routing is being overridden by policy.

### 18.2. `allowForwardedTraffic` Does Not Make a Hub Automatically Transitive

Forwarded-traffic and gateway-transit flags in Azure require matching routing and permitted appliances. Flipping a toggle does not create bidirectional routes, open firewalls, or turn peered VNets into a full mesh. Always inspect effective routes/next hops at source and destination before editing flags.

## 19. GCP VPC Network Peering: Subnet and Custom Routes

For Google Cloud VPC Network Peering, inspect:

- Peering state and both VPC networks (including project IDs).
- Whether subnet ranges or secondary ranges in either network overlap.
- Service-exchanged subnet routes and import/export **custom routes** settings.
- Whether dynamic routes from Cloud Router/VPN/Interconnect are imported/exported per config.
- Firewall rules/policies and effective VM route selection.
- VPC Peering **is non-transitive**, even with A↔B and B↔C.
- Cloud DNS private/peering/forwarding zones are separate from dataplane VPC Network Peering.

Illustrative read-only `gcloud` commands:

```bash
# VPC network and peerings
gcloud compute networks describe net-a \
  --project=project-a-example

gcloud compute networks peerings list \
  --network=net-a \
  --project=project-a-example

# Project route inventory; filter to relevant network during analysis
gcloud compute routes list \
  --project=project-a-example

# Firewall inventory to check priority/direction/targets
gcloud compute firewall-rules list \
  --project=project-a-example
```

These commands require the exact project/permissions and can output extensive metadata. For Cloud Router/BGP or Network Connectivity Center, inspect config and route exchange per hub/spoke design—never assume VPC Peering forwards routes from a third peer.

### 19.1. Imported Routes Do Not Automatically Win

Subnet routes, static routes, and custom imported routes compete under Google Cloud's precedence/priority rules. Inspect **effective routes** for the source VM/IP, route priorities, and next hops; never evaluate solely from `importCustomRoutes=true` or one line in the route inventory.

## 20. Cloud Route Analyzers: Useful, Yet Have Blind Spots

Path-analysis tools like **AWS VPC Reachability Analyzer**, **Azure Network Watcher next hop/IP flow verification/Connection troubleshoot**, and **Google Cloud Connectivity Tests** help:

- Model a path from a source ENI/VM to a destination IP/resource.
- Detect missing routes, blackholes, or ACL/SG blocks across supported resource types.
- Spot unexpected next hops or route domains.
- Compare paths A→B and B→A where tool capabilities support both.

However:

- Some checks are **static configuration reasoning**, not substitutes for incident-time packet captures.
- Tools may not fully model host OS firewalls, application listening state, encrypted tunnels, third-party NVAs, service meshes, proprietary CNIs, NAT/proxies, or cross-account boundaries.
- Creating a diagnostic test resource may **write resources or incur charges** even when "just testing"; run only under approval and reuse existing tests when possible.
- A "reachable" result does not guarantee TLS/HTTP success or symmetric stateful return paths.
- An "unreachable" result depends on chosen source/destination inputs; picking the wrong ENI/region/IP invalidates the conclusion for real requests.

**Sound technique:** use analyzers to narrow hypotheses and boundaries, then correlate flow logs/captures/logs at the exact request timestamp before concluding.

## 21. Flow Logs: ACCEPT/REJECT Is Not the Final Answer

Cloud flow logs can report 5-tuples, actions, interfaces/resources, bytes/packets, timestamps, and certain state flags per provider:

```text
TIME         SRC          SPORT   DST          DPORT PROTO ACTION
10:23:10     10.10.3.14   52722   10.20.4.25   443   TCP   ACCEPT
10:23:10     10.20.4.25   443     10.10.3.14   52722 TCP   REJECT
```

This is merely an **illustration of how to read fields**, not a universal cloud format.

Key limitations:

- Flow logs may be **sampled/aggregated**, delayed, or omit individual TCP SYNs.
- `ACCEPT` at one layer only means that layer did not drop per log semantics; **it does not prove the backend received the request**, and downstream firewalls may still block.
- `REJECT` requires identifying **which resource/hook** logged it; logs often lack enough detail to pinpoint a specific ACL/SG rule immediately.
- NAT/proxies rewrite IPs/ports between boundaries; correlate original and translated tuples.
- Timestamps/windows and flow directions must align; `no record` does not automatically equal `no traffic`.
- Not all transit/attachment services support flow logs equally; verify capabilities on the exact resource.

### 21.1. Choosing Where to Read Flow Logs

Know whether the logger attaches to:

1. Source instance ENI/VPC subnet.
2. Destination instance ENI/VPC subnet.
3. TGW/hub attachment or transit resource if logging exists.
4. Cloud firewall/NVA.
5. Load balancer/private endpoint/proxy.
6. Host application TCP/logs.

If the source ENI logs `ACCEPT` while B's ENI shows nothing, packets could be lost in intermediate peering/TGW/routing/firewalls, **or B's logger isn't capturing / sees a translated destination**. You need another vantage point to narrow it down.

## 22. Packet Captures: SYN, SYN-ACK, and Post-NAT IPs

When authorized on Linux VM instances:

```bash
# On source client/VM A; verify actual interface and IP
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'host 10.20.4.25 and tcp port 443'

# On destination server/VM B; source may differ due to NAT
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'tcp port 443 and host 10.10.3.14'
```

These are bounded example captures; if the path uses NAT/proxies or an interface other than `eth0`, **BPF filters must use the IP/port visible at that exact measurement point**, not assume source stays `10.10.3.14`.

Analysis:

| Side A | Side B | Isolation |
|---|---|---|
| A sends no SYN | B sees nothing | App/DNS/local route/proxy before cloud path |
| A sends SYN | B sees no SYN | Route/peering/TGW/firewall or capture filter/point |
| A sends SYN | B sees SYN, no SYN-ACK | Host listener/host firewall/instance policy |
| A sends SYN | B sees SYN and emits SYN-ACK | Return route/SG/NACL/appliance or capture on A |
| A receives SYN-ACK | TCP established | Move to TLS/HTTP/authz; don't claim all network layers OK |
| B emits RST | A receives RST | Port closed/reject/proxy; inspect RST source |
| TCP handshake PASS, large data stalls | Both sides show retransmits/PTB | MTU/MSS/PMTUD/tunnel/inspection |

### 22.1. Missing Packets at B Does Not Prove TGW Dropped Them

Verify:

- B is the actual endpoint selected by the load balancer.
- Capture started before the request on the right interface and namespace.
- Filter rules match the **post-NAT source** and actual destination IP.
- Capture drops or TSO/GRO offloads are not misleading you.
- Routing does not pass through a different appliance or local endpoint in another AZ.
- Cloud packet mirroring/capture support covers the VM/vNIC and service.

Never run broad packet mirroring on subnets carrying sensitive data without security approval.

## 23. Connection Probes Must Preserve Protocol/Hostname

To isolate DNS from TCP:

```bash
# Example only: test TCP on an authorized client
nc -vz -w 5 10.20.4.25 443

# HTTP/TLS with right hostname; bounded timeout
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

To test a specific destination IP while keeping TLS SNI and HTTP Host, `curl` supports:

```bash
curl --resolve 'api.internal.example:443:10.20.4.25' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.internal.example/health'
```

**Limitation:** through an HTTP forward proxy, the proxy may resolve the origin itself, so client-side `--resolve` may not force the final IP. Never use `curl -k`/`--insecure`; never bypass gateways/LBs/WAFs or certificate validation without authorization.

These probes generate traffic; in strictly controlled environments, obtain approval even though no config is modified.

## 24. BGP, VPN, and On-Prem Make Routing More Complex

When on-prem connects to cloud via VPN/Direct Connect/ExpressRoute/Interconnect and BGP:

- Advertised prefixes may be **over-aggregated**, such as `10.0.0.0/8`.
- Two sites may share an RFC1918 CIDR, causing unexpected route selection.
- Routes learned at a gateway into a hub may not propagate to spokes.
- Routes may be filtered/summarized, or inactive due to prefix limits/priorities.
- Forward and return firewall/NVA paths may diverge.
- Cloud routing policies, BGP communities, local preference, and AS paths have service-specific semantics.
- An active VPN tunnel does not prove all needed prefixes are exchanged.

Inspect BGP session/tunnel states **and the list of accepted/advertised prefixes** per provider, then look up a specific destination IP in the **effective route table**. Never add a `10.0.0.0/8` summary to cover missing routes, as it can blackhole other networks.

### 24.1. Active Tunnel Differs from Usable Prefix

```text
VPN tunnel: UP
BGP neighbor: Established
Advertised prefixes: 10.30.0.0/16
Wanted destination:  10.20.4.25
```

The tunnel is healthy yet **lacks a route** to `10.20.0.0/16`, or points to the wrong next hop. Do not see a green tunnel status and skip checking route advertisements and filters.

## 25. Cloud Firewall State and Return-Path Symmetry

Suppose:

```text
Forward A -> TGW -> firewall-1 -> B
Return  B -> TGW -------------> A
```

If `firewall-1` is stateful, return bypass breaks state/inspection matching; sometimes cloud-native firewall policies block forward traffic, or another appliance receives the reply and drops it for lacking a session.

Signs:

- Source sees SYN retransmits; B sees SYN-ACK.
- Firewall logs show non-established/unmatched state or session timeouts.
- Flow logs in the two directions hit different AZs/attachments/appliances.
- A-ingress and B-ingress TGW route tables are asymmetric.
- `firewall-1` performs NAT, so B no longer sees `10.10.3.14` as source.
- Paths hit different inspection subnets due to AZ affinity or proxying.

Investigative actions:

1. Draw both directions across every subnet/hub route table.
2. Identify stateful hops and IP/port translations.
3. Pull logs/counters from the exact firewall interfaces.
4. Check provider appliance attachment modes/symmetric routing settings.
5. Note owners and security implications before modifying routes.

**Never alter routes to "force symmetry" without checking impacts on other traffic**, and never disable stateful inspection as an ad-hoc test.

## 26. Connectivity Paths Beyond Peering/TGW

A requirement that "two apps need to talk" does not automatically mean opening full private IP routing between two VPCs/VNets.

| Option | Conceptually appropriate when | Limitations |
|---|---|---|
| Renumber one network | Long-term full bidirectional IP connectivity needed and IPs can change | Migration, DNS, ACLs, downtime/cost |
| NAT prefix translation | Cannot renumber immediately; need non-overlapping aliases | Mapping, return routing, observability, ports, state |
| PrivateLink / Private Endpoint / PSC | Consumer only needs **one specific service**, not full network access | Provider/service support, endpoint DNS, directional exposure |
| Application proxy / API gateway | HTTP/gRPC use cases needing separate auth/identity/routing | L7 architecture, TLS/SNI, scaling, observability |
| Segmented routing domains / VRF | Overlapping spaces must stay in **isolated domains** | Route leaking/service access requires careful design |
| Tunnel/overlay with translation | Migration/hybrid with NAT and clear route domains | MTU, performance, operational complexity |
| Direct peering | Two non-overlapping networks with simple connectivity | Non-transitive, scale limits, two-sided routes/firewalls |
| Transit hub/TGW | Many spokes, centralized segmentation | Attachments, propagation/associations, policies, overlaps still apply |

**Never present NAT as a harmless one-way "fix."** When both sides share IPs, define **unique presentation addresses** for each destination within each route domain, proper bidirectional translation, DNS/ports, and return paths. Private endpoint products solve **service access** without granting ping/routing to arbitrary hosts in overlapping networks.

## 27. Why Overlays/NAT Do Not Automatically Cure Overlapping IPs

Suppose A needs to reach server B `10.20.4.25:443` and server C also at `10.20.4.25:443`:

```text
Server B real: 10.20.4.25
Server C real: 10.20.4.25

Expose to A via unique translated VIPs:
  172.31.20.25:443 -> B real 10.20.4.25:443
  172.31.30.25:443 -> C real 10.20.4.25:443
```

This is a scoped **DNAT/proxy/private-access** design, not one isolated NAT rule. Design must ensure:

- Source A routes to **both non-overlapping VIPs**.
- The firewall/proxy matches each VIP and reaches target B or C inside its isolated route domain.
- Replies return through the same stateful translator/gateway so A sees the VIP.
- Source IP seen by B/C may be SNATed; adjust ACLs/logging legitimately.
- DNS records for each service return its VIP rather than the colliding real IP.
- Port multiplexing, TLS Host/SNI, cert trust, and health checks stay intact.
- VIP CIDRs do not overlap other networks or conflict with BGP.
- Gateway HA, failover, sizing, performance, and observability meet workload needs.

**One-way DNAT on the destination alone** can cause B to reply directly to the wrong route or a local overlapping route. Some designs need SNAT to anchor the return path; some private connectivity products handle translation internally. Never add a single NAT rule and consider the job done.

### 27.1. Renumbering vs. Translation: Long-Term Trade-Offs

- **Renumbering:** solves address uniqueness at the root; high migration effort, yet removes NAT/debugging complexity.
- **Translation:** faster for a narrow set of services; introduces ongoing operational overhead, port/state capacity limits, and audit complexity.
- **Private endpoint/proxy:** narrows surface area and fits consumer-producer models; does not replace full IP connectivity.

Decisions belong to network, security, and application owners based on service count, protocol needs, velocity, and policy—never solely in response to one TCP timeout.

## 28. A Route Existing Does Not Prove That Route Was Chosen

Starting from the source ENI/subnet and actual destination IP, check the **effective route table**, longest-prefix match, and target/blackhole state. The subnet might use a different main table, traffic might exit a secondary ENI, or `10.20.4.0/24 -> NVA` might beat `10.20.0.0/16 -> TGW`. Behind NAT/proxies, destination firewalls see the **translated source**. Always trace the return route before declaring the path valid.

## 29. Recognizing TGW Route Table Segmentation Designed for Isolation

A TGW may intentionally associate `att-prod` with `RT-PROD` and `att-dev` with `RT-DEV`, propagating only shared-service routes so prod↔dev has no route.
If a dev workload cannot reach prod, that may be **intentional security segmentation**, not a propagation bug. Before proposing route propagation or static routes, confirm an approved network requirement and verify whether the missing route is an intentional control.

### 29.1. Propagation Is Directional, Not "Connect All"

An attachment can propagate its prefix into a TGW table that is only associated with certain other attachments. If B must see A and A must see B, check both the **route table A's ingress looks up** and the **route table B's ingress looks up**, rather than just ticking propagation on the table named after B.

### 29.2. Blackhole Routes Can Be Intentional

A blackhole route to `10.30.0.0/16` may block dev→prod or prevent leaked CIDRs in a zone. Deleting it merely because traceroute times out can breach security policy. Document business intent, owner, and change history before suggesting removal.

## 30. Correlating Control Plane with Dataplane

| State/config | Packet evidence |
|---|---|
| Peering/attachment Active | Did SYN/SYN-ACK cross both ENIs? |
| TGW association/propagation | Do flow logs match ingress RT and next attachment? |
| Source/dest effective route | Did packets traverse the right subnet/NVA? |
| SG/NACL/firewall policy | Do drops/counters match 5-tuple and timestamp? |
| Private DNS name | Which IP did the client socket actually dial? |

Route analyzers are **configuration-model** evidence, not proof of TCP/TLS/HTTP success.

## 31. 15-Step Diagnostic Workflow

1. Pin down one request: source/destination IP:port, time, protocol, and symptom.
2. Identify cloud account/project/region and peering/TGW/hub/VPN/NVA topology.
3. Inventory all IPv4/IPv6 CIDRs, on-prem networks, and translated VIPs; flag overlaps.
4. Compare DNS A/AAAA against actual remote IP/proxy destination.
5. Verify exact peering/attachment states/IDs and deployed regions.
6. Look up destination IP in the source subnet **effective route**, applying longest prefix match.
7. If TGW, identify the ingress attachment's associated RT and actual matching route.
8. Inspect destination ENI/subnet, firewall policies, and server listener.
9. Trace the **return path** from backend to post-NAT source IP without inferring from forward.
10. Check SGs/NSGs, stateless NACL ephemeral ports, and NVA session state.
11. Send an authorized, timeout-bounded TCP/HTTPS probe preserving SNI/Host.
12. Correlate source/transit/dest flow logs by timestamp and translated 5-tuples.
13. If needed, capture SYN/SYN-ACK/RST on both sides; inspect BPF filters and capture drops.
14. Frame hypotheses with predicted observations and falsification tests.
15. Have owners review change/rollback, then post-verify bidirectional routes, TCP/TLS/HTTP, and security segmentation.

Never open firewalls or delete blackholes without evidence and owner approval.

## 32. Pre-Investigation Topology Worksheet Template

```text
Cloud / regions / accounts:
  AWS region-1, account-A and account-B (illustrative)
Application request:
  10.10.3.14:52722 -> api.internal.example -> 10.20.4.25:443/TCP
  Time and request ID:
Source:
  Instance/ENI:
  VPC:
  Subnet:
  Source route table:
  Source route selected for 10.20.4.25:
Transit:
  Connection type: peering | TGW | hub | VPN | NVA | private endpoint
  Connection/attachment IDs:
  Attachment ingress associated RT:
  Matching destination prefix:
  Route type/state/next hop:
  Firewall/NAT original and translated tuple:
Destination:
  Backend ENI/subnet/VPC:
  Actual listener:
  Security group/ACL/NVA:
Return:
  Source as seen by backend:
  Backend subnet route for that source:
  Ingress TGW RT on return attachment:
  Next hop, firewall state:
CIDR inventory:
  VPC-A blocks:
  VPC-B blocks:
  Other connected/on-prem/VIP blocks:
  Overlap results:
Evidence:
  Cloud flow logs at A/transit/B:
  Packet captures at A/B:
  DNS lookup/server/time:
  TCP/TLS/HTTP logs/status:
Current hypothesis:
  With predicted observation and falsification test
Unverified:
  Explicit unknowns
Owner/change/rollback/post-change:
```

**Do not treat this template as an auto-PASS checklist.** If you lack permission to read TGW logs, write `not checked/permission denied`—never fill in `ACCEPT` based on a route analyzer.

## 33. Subnet/AZ Comparison

If `zone-a` PASSes while `zone-b` FAILs for the same destination `IP:port`, compare source subnet effective routes, attachment subnets/AZs, NVA zones, SGs/NACLs, and DNS/proxy/source IPs. Never alter region-wide peering before isolating what differs between the two.

## 34. Route Symmetry with Multi-AZ NVAs

An HA firewall can run nodes across availability zones:

```text
Request: A (zone-a) -> TGW -> firewall-zone-a -> B
Reply:   B (zone-b) -> TGW -> firewall-zone-b -> A
```

A stateful firewall node that never saw the original SYN may drop the SYN-ACK. Network paths require appliance mode, affinity, return routing, and NAT designed per provider. A status showing `TGW route to firewall attachment active` does not ensure firewall state tracks the same path.

**Strong cross-check:** match flow IDs across both firewall nodes, NAT translations, forward/reverse sessions, attachment AZs, and effective routes. Do not rely on pinging the firewall management IP.

## 35. IPv6 and Overlapping IPv6 Prefixes

Many teams assume "IPv6 cannot overlap because the space is huge," yet **IPv6 ULAs**, unmanaged internal prefixes, or lab ranges can still collide. Two VPCs using `fd00:1234:5678::/48` create route ambiguity in a connected domain if transit is enabled.

In addition:

- Peering/TGW attachments support IPv6 under specific rules.
- VPC IPv4 routes do not automatically create IPv6 routes.
- IPv6 source/destination SG/NSG rules are separate from IPv4.
- DNS AAAA records can cause apps to pick IPv6 even when operators only tested IPv4 ping/TCP.
- Some cloud services do not support IPv6 on certain attachment/endpoint types.
- Firewall/NVA ICMPv6 Packet Too Big filtering impacts PMTUD.

In dual-stack incidents, record both A/AAAA, actual remote IP family, effective v4/v6 routes, and return paths. Never disable IPv6 or delete AAAA records globally over one failed test.

## 36. Performance and MTU over Peering, TGW, and VPN

Peering/TGW issues may **not fail completely**, instead timing out only on large payloads or streams:

| Symptom | Possibility | Priority evidence |
|---|---|---|
| TCP handshake PASS, large TLS cert chain times out | PMTU/MSS/fragmentation, middlebox | SYN MSS, ICMP PTB, retransmits |
| gRPC stream resets after a few minutes | Idle timeout, connection state, proxy | TCP RST/FIN source, NAT/firewall session logs |
| UDP/QUIC fails, TCP HTTPS PASSes | UDP policy/path, MTU | UDP flow logs, QUIC traces |
| Only one AZ is slow | Attachment locality/NVA/routing | Per-AZ latency and hop logs |
| Inspected traffic adds RTT | Firewall/NVA path, saturation | Before/after path, CPU/queue/conntrack |
| Traceroute differs from expected | ICMP TTL handling/path hiding | Effective routes, captures, not hop count alone |

Do not conclude "TGW latency is high" from a browser page-load time; separate DNS, TCP handshake, TLS, application processing, and byte-transfer durations. Traceroute hop counts do not accurately mirror every managed cloud internal router.

### 36.1. PMTUD Black Holes Differ from Missing Routes

A path may have full routing, succeed on TCP SYN/SYN-ACK and small packets, yet drop large packets due to tunnel overhead and blocked ICMP PTB. Adding a static TGW route will not fix this. Measure packet sizes/MSS/fragmentation and ICMPv4 Fragmentation Needed / ICMPv6 PTB at authorized boundaries.

## 37. Do Not Confuse NSG/SG Statefulness with the Entire Path

Security groups/NSGs may be stateful per semantics, yet the path also includes:

- Stateless NACLs or subnet-boundary ACLs.
- Separate stateful cloud firewalls/NVAs.
- Host OS firewalls.
- Policy-based routes and service chaining.
- Connection tracking in NAT/inspection devices.
- Workload Kubernetes network policies / eBPF.
- Load balancer listener/target rules and WAF.

Thus "SG allows A→B TCP/443" is only **one condition**. If B's firewall receives a post-SNAT source different from A, CIDR rules may miss it. If replies traverse a different stateful appliance, policy may drop them even though the SG permits them.

## 38. Distinguishing IP Overlap from Simple Missing Routes

| Evidence | Suggests missing route | Suggests CIDR overlap |
|---|---|---|
| No route target exists for destination prefix | Strong | Could result from overlap suppression |
| Cloud API rejects peering with CIDR conflict | Not just a missing route | Very strong; control-plane reject |
| TGW attachment active, fails to propagate C's prefix colliding with B | Missing route present | Overlap is probable cause |
| Source host treats dest as local subnet | Possible local route | Strongly fits source/dest overlap |
| Route to B's `/16` exists, C's more specific `/24` steals flow | Route-selection conflict | CIDR overlap and ambiguity |
| DNS returns identical private IP for two services | DNS may target wrong record | Overlap design or wrong DNS view |
| Translated VIP resolves service access | Route alias defined | Supports address-ambiguity hypothesis |
| Prefixes completely disjoint, B's subnet simply lacks return route | Strong | Overlap doesn't apply here |

**Key takeaway:** a single incident can involve both **CIDR overlap and a missing return route**. Do not stop after finding one factor; verify the full TCP transaction once owners remediate.

## 39. Deciding When to Expand Investigation to the Application

Once you verify:

1. Forward routing is valid and IPs are unambiguous.
2. SYN reaches the backend or terminal proxy.
3. SYN-ACK returns to the client (TCP established).
4. No clear firewall drop occurred in the flow window.

...then prioritize TLS/HTTP:

- Do SNI and certificate SAN/trust chain match the hostname?
- For mTLS, are the client cert and CA accepted?
- Is the app actually listening on the right port and protocol?
- Is HTTP 401/403 from authn/authz/WAF?
- Is HTTP 502/503 from upstream backend/health?
- Does proxy CONNECT/egress gateway alter the target?
- Are read/write timeouts distinct from TCP connect timeouts?
- Do HTTP/2 or QUIC take a different path from TCP/443?

**Lesson:** A network engineer confirming the TCP path works is a valuable conclusion—you do not need to keep editing peering/TGW to fix application bugs.

## 40. Hands-On Case A — Peering Active, Missing Return Route

**Context:** VPC-A `10.10.0.0/16` calls an API in VPC-B `10.20.0.0/16`. Client `10.10.3.14:52722` sends SYN to `10.20.4.25:443` and times out.

```text
Peering pcx-ab: Active
A source subnet route:
  10.20.0.0/16 -> pcx-ab   Active
B destination subnet route:
  10.10.0.0/16 -> [missing]
A tcpdump: SYN retransmits; no SYN-ACK
B tcpdump: SYN observed
```

**Hypothesis:** B lacks a return route to A. Since SYN arrived at B, you cannot blame forward routing alone. Still verify whether B's listener/firewall emits SYN-ACK; if not, the return route is not the only fault.

**Tests:** Inspect B subnet effective routes to `10.10.3.14`, B host sockets/SG/NACL, B outbound `tcpdump`, and source capture. Only after the owner adds the peering return route under a change plan should you re-verify end-to-end TCP/TLS/HTTP.

## 41. Hands-On Case B — Two Peerings Do Not Create A–C Transit

**Context:** In GCP, VPC-A peers with VPC-B, and B peers with VPC-C. App A cannot reach VM C even though both peering objects are active.

**Analysis:** VPC Network Peering is normally **non-transitive**. B does not automatically forward traffic from peer A to peer C. Custom-route exchange settings do not turn B into a transit router for routes learned from a third peering.

**Tests:** Inspect peerings, effective routes in A, imported/exported prefixes, and allowed connectivity architecture. If A–C needs full IP connectivity, owners select direct A–C (if non-overlapping) or a supported hub/transit design. Do not insert static routes via B against service semantics.

## 42. Hands-On Case C — TGW Association Points to a Different Table Than Viewed

**Context:** Operator sees `10.20.0.0/16 -> att-B` in TGW `RT-SHARED`, yet the app in VPC-A still times out.

```text
Ingress attachment att-A -> associated RT-APP
RT-APP:
  10.20.0.0/16 -> [missing]
RT-SHARED:
  10.20.0.0/16 -> att-B
```

**Analysis:** Packets entering TGW via `att-A` look up **`RT-APP`**, not `RT-SHARED` just because the latter holds the route. A missing match in the active RT is a likely control-plane gap.

**Tests:** Check associations, search routes in `RT-APP`, check source subnet routes, and check `att-B`'s return association table. Do not switch associations immediately—it may reflect intentional security segmentation.

## 43. Hands-On Case D — Propagation Enabled Yet Route Unusable

**Context:** Attachment B has propagation enabled into `RT-APP`, yet actual TGW route entries lack B's prefix as expected.

**Competing hypotheses:** Attachment state, CIDR overlap/suppression, wrong table or region/account, route status/permissions. "Propagation enabled" describes **configuration**, not proof that an effective route was installed.

**Tests:** Check attachment type/state, CIDR inventory, A's ingress associated table, propagation status, and actual route entries. Do not toggle propagation on and off repeatedly; if CIDRs overlap, toggling will not resolve duplicate addresses.

## 44. Hands-On Case E — Blackhole Route Is a Valid Security Control

**Context:** Dev VPC is blocked from reaching `10.30.0.0/16` because TGW `RT-DEV` has a blackhole route. The app reports TCP timeouts.

**Analysis:** This may be **deny by design**, not an outage. Never delete a blackhole without an approved requirement and confirmation of segmentation policy from the security owner.

**Tests:** Route state/target, effective lookup, security policy matrix, change history, exception request. If unauthorized, report "policy intentionally restricts the path" rather than remediating by opening routes.

## 45. Hands-On Case F — Azure Peering Blocked by CIDR Overlap

**Context:** Azure VNet-A uses `10.20.0.0/16`, and VNet-B uses `10.20.128.0/17`. Creating VNet peering fails with an overlap error.

**Analysis:** `10.20.128.0/17` lies inside `10.20.0.0/16`. This is a **control-plane validation failure**, not a post-peering packet drop. Adding a UDR on a VM does not bypass the peering non-overlap requirement.

**Tests:** List VNet address spaces/secondary ranges, prefix intersection, and API error. Owners choose renumbering or a supported service-level endpoint/translation design—never try adding routes against local prefixes.

## 46. Hands-On Case G — TGW Attachment Present, Duplicate Route Skipped

**Context:** VPC-B and VPC-C both use `10.20.0.0/16`. Attachment C is `available` yet has no distinct usable route to C in the required TGW table; traffic to `10.20.4.25` keeps going to B.

**Analysis:** Overlapping CIDRs can suppress route propagation for one VPC and prevent distinguishing two targets sharing the same IP in one route domain. Attachment availability **does not** guarantee route reachability.

**Tests:** Inventory primary/secondary CIDRs, route entries/target attachments, propagation status, and flow destinations. Never try creating two equal-prefix static routes to reach both B and C at once. Evaluate renumbering, VIP translation, or PrivateLink for the needed service.

## 47. Hands-On Case H — Source Treats Remote Destination as Local

**Context:** On-prem A and VPC-B both use `10.20.4.0/24`. Client A `10.20.4.14/24` calls remote B `10.20.4.25` while VPN tunnels/BGP show UP.

**Evidence:** Local route lookup treats destination as on-link; host ARPs for `10.20.4.25` on LAN A instead of sending packets into VPN/TGW.

**Analysis:** Packets never leave the client's local subnet, so opening SGs on B cannot fix it. This is an **address-space conflict / source routing issue**, regardless of cloud routes.

**Tests:** Local IP/mask, route/neighbor lookups, destination CIDR, VPN route inventory, and translation design. Network owners need unique VIPs, VRF/route-domain separation, or renumbering—never delete cloud firewall rules by guesswork.

## 48. Hands-On Case I — More-Specific Prefix Steals Traffic from TGW

**Context:** Source route table has `10.20.0.0/16 -> TGW-to-B` plus `10.20.4.0/24 -> firewall-inspection`. The app calls `10.20.4.25:443` and times out.

**Analysis:** Under standard longest-prefix match, `/24` beats `/16`, sending packets to the appliance rather than directly via `TGW-to-B`. Do not delete `/24`, as it may be an intentional security inspection path.

**Tests:** Verify the effective route/next hop for that exact IP, inspect firewall/NVA counters and flow logs, and compare return routes at the exact request timestamp.

## 49. Hands-On Case J — Azure UDR Makes Return Path Asymmetric

**Context:** A sends via `NVA zone-a` to B, while B returns via `zone-b`. Stateful NVA logs `no existing session`.

**Analysis:** Peering stays Active, yet the two directions miss the same stateful firewall. Inspect effective NIC routes, UDRs, NAT maps, and firewall logs for the same 5-tuple/timestamp.

**Conclusion:** Owners must verify symmetry before altering routes; never disable firewalls to test.

## 50. Hands-On Case K — SNAT Changes Source Seen by Backend Allowlist

**Context:** App in A `10.10.3.14` passes through a firewall and is SNATed to `172.31.10.14`. B's SG/policy allows TCP/443 only from `10.10.0.0/16`; B flow logs see `172.31.10.14` and REJECT.

**Analysis:** Routing delivered the packet to B, yet the firewall evaluates the **post-NAT source**. Correlate pre-/post-translation 5-tuples and firewall rules instead of blaming the TGW route. Security owners adjust the exact source under least privilege if approved—never open `0.0.0.0/0`.

## 51. Hands-On Case L — Direct IP Across Peering PASSes, Private DNS Returns NXDOMAIN

**Context:** A connects directly to B's IP:443, yet `api.internal.example` returns NXDOMAIN; internal clients in B resolve it fine.

**Analysis:** Peering/TGW does not automatically share all private DNS zones. Inspect DNS servers/views, A/AAAA, private zone links, and conditional Resolver forwarding rather than adding TGW routes to fix name resolution.

## 52. Hands-On Case M — Only One AZ Suffers TGW Failure

**Context:** Workload A in `zone-a` reaches B (PASS); `zone-b` FAILs.

**Hypotheses:** Differing source subnet associations, TGW attachment subnet/AZ coverage, firewall/NVA affinity, or host policies. Compare source ENIs/AZs, effective routes, attachment config, and bounded SYN captures in both zones. Never alter region-wide policy if only one AZ fails.

## 53. Hands-On Case N — Stateless NACL Blocks Return Ephemeral Port

**Context:** A calls `10.20.4.25:443` from `10.10.3.14:52722`. B sends SYN-ACK back to port `52722`, yet A's subnet NACL blocks the inbound reply.

**Analysis:** Routes and stateful SGs may be valid while a stateless NACL drops replies. Correlate B's capture, A's flow logs, source/destination ports, and ACLs in both directions. Security owners open only the required ephemeral range under approval.

## 54. Hands-On Case O — TCP Through TGW PASSes, TLS Certificate Mismatches

**Context:** Client establishes TCP/443 over TGW, yet `curl --verbose https://api.internal.example` fails with hostname mismatch.

**Analysis:** The path to **a TCP endpoint** works; inspect DNS view/IP, TLS SNI/Host, SAN/CA, proxies, and LB virtual hosts. Routing might reach the wrong backend, or the right endpoint carries the wrong cert. Never skip certificate verification to "confirm the issue is gone."

## 55. Hands-On Case P — Private Endpoint Does Not Grant Full VPC Transit

**Context:** A calls API C via PrivateLink/private endpoint/PSC despite CIDR overlap; pinging another VM in C fails.

**Analysis:** Private endpoints typically grant **service-specific connectivity**. Pinging arbitrary VMs is not a valid test of that service. Verify endpoint DNS, permissions, LB/backend health, and HTTPS request IDs; full transit requires redesigning address spaces/translation/routes.

## 56. Self-Practice Exercises with Answers

### Exercise 1 — Does Active Peering Mean TCP/443 Works?

**Answer:** No. `Active` is just the connection object's state; bidirectional effective subnet routes, security policies, server listener, and live flow verification are still needed.

### Exercise 2 — A Peered with B, B Peered with C: Can A Reach C Automatically?

**Answer:** Not by default. Managed peering is usually non-transitive. You need direct A–C if eligible or a supported hub/transit topology with proper routes.

### Exercise 3 — Is One VPC Route Table Having a Route to B Enough?

**Answer:** Not yet. The source instance may reside in a subnet using another route table or the main table. Check the **effective route** on the source ENI/subnet for the real destination IP.

### Exercise 4 — What Does LPM Pick for Destination `10.20.4.25`?

**Prompt:** Routes are `10.20.0.0/16→TGW`, `10.20.4.0/24→NVA`, and `0.0.0.0/0→Internet`.

**Answer:** Under standard LPM, the more specific `/24` wins if valid; packets go to NVA rather than straight to TGW. Check provider route priorities and next hops.

### Exercise 5 — How Do TGW Association and Propagation Differ?

**Answer:** Association specifies which TGW table is searched when traffic **enters via an attachment**. Propagation installs an attachment's prefixes into TGW tables. Actual route entries prove whether a prefix is usable.

### Exercise 6 — For A→B, Which TGW Table Must You Inspect?

**Answer:** The table **associated with ingress attachment A**, not just a table named after B or one into which B propagated routes.

### Exercise 7 — Can the Return Direction Look Up a Different TGW Table?

**Answer:** Yes. Replies enter TGW through attachment B, so they look up the table associated with B; there must be a usable route back to A even when forward A→B works.

### Exercise 8 — Propagation Enabled, Yet Route to B Missing?

**Answer:** Check attachment state, overlap suppression, target table, blackhole/priority rules, account/region, and permissions. The toggle being enabled does not guarantee a route was installed or chosen.

### Exercise 9 — Is a Blackhole Route Always a Bug?

**Answer:** No. It may enforce intentional prod/dev segmentation. Never delete it without an approved access requirement and security owner confirmation.

### Exercise 10 — Do `10.20.0.0/16` and `10.20.128.0/17` Overlap?

**Answer:** Yes; `/17` lies inside `/16`. Managed peering may reject it in the control plane, and a transit route domain cannot disambiguate two targets with identical IPs on its own.

### Exercise 11 — Can Two Servers Both at `10.20.4.25` Share One Route Domain?

**Answer:** Not simultaneously and unambiguously by that destination IP alone. You need unique translated VIPs, service endpoints/proxies, segmented route domains, or renumbering.

### Exercise 12 — On-Prem Client ARPs for Cloud IP Instead of Sending via VPN: Why?

**Answer:** If the remote IP falls inside a locally connected subnet due to overlap, local route/neighbor lookup captures it. The failure happens before the cloud; inspect local IP/netmask/routes and translation design.

### Exercise 13 — Is One-Way DNAT Enough to Fix Overlap?

**Answer:** Not guaranteed. You need non-overlapping VIPs, route domains, translation state, and return paths—often requiring SNAT so replies return to the right gateway. DNS/ports/TLS must also be designed.

### Exercise 14 — When Pick PrivateLink Instead of Renumbering?

**Answer:** When the consumer needs only one specific service and the provider supports service-specific access. Renumbering fits long-term full IP connectivity better; the two options are not equivalent.

### Exercise 15 — Does Flow Log `ACCEPT` at A Prove B Received It?

**Answer:** No. The verdict reflects only that boundary/logger; transit/NVA/SG/NACL/host can still drop it. Flow logs also involve aggregation and delay.

### Exercise 16 — No Log at B Means TGW Dropped It?

**Answer:** Uncertain. B's logger may be disabled, sampled, filtered for the wrong pre-NAT IP, bypassed via another endpoint, or lagged. Correlate across multiple boundaries for the exact 5-tuple/time.

### Exercise 17 — SYN Reaches B, A Sees No SYN-ACK: What to Investigate?

**Answer:** Whether B's listener/host firewall emits SYN-ACK, B's return subnet route/TGW table, NACL ephemeral ports, stateful NVA symmetry, and two-sided packet captures.

### Exercise 18 — Which Port Must A's NACL Allow on TCP Replies?

**Answer:** Usually the destination is the **client ephemeral source port** (e.g., 52722), not server port 443. Stateless NACLs must cover both inbound responses and outbound requests.

### Exercise 19 — Why Can SNAT Break a Backend Allowlist?

**Answer:** B sees the post-translation source, e.g., `172.31.10.14` instead of `10.10.3.14`. A rule allowing only `10.10.0.0/16` fails to match; correlate NAT tuples before editing policies.

### Exercise 20 — Only `zone-b` Fails: Edit TGW Region-Wide?

**Answer:** No. Compare per-AZ subnet effective routes, attachment subnets/AZs, firewall zones, source SGs/NACLs, DNS/proxies, and apps; test the same target `IP:port` from a control source.

### Exercise 21 — Does Having an Azure UDR Mean the Right Route Was Chosen?

**Answer:** Not yet. Inspect the **effective NIC route table** (system/UDR/BGP/peering routes) for the destination IP; an existing route resource can be overridden by a more specific route or policy.

### Exercise 22 — Does GCP Import/Export Custom Routes Create Transitive Peering?

**Answer:** Not automatically. VPC Peering retains non-transitivity limits; you need a supported topology and effective route selection rather than inferring transitivity from route-exchange toggles.

### Exercise 23 — Does VPN Tunnel UP + BGP Established Guarantee Route to B?

**Answer:** No. Verify advertised/accepted prefixes, filters, effective next hops, and return paths. A healthy tunnel can still lack a route to `10.20.0.0/16`.

### Exercise 24 — TCP Connects, Yet TLS Mismatches: Is TGW Broken?

**Answer:** Not automatically. Check hostname/SNI/certificate SAN/CA, backend selection, and proxies. TGW is involved only if routing sent traffic to the wrong endpoint.

### Exercise 25 — Criteria to Conclude Transit Routing Is Valid?

**Answer:** Verified actual source/dest `IP:port`, subnet effective forward route, TGW ingress association/selected route, destination subnet path, return lookup using post-NAT source, SG/NACL/NVA verdicts, and bidirectional packet/flow evidence. Clearly note which TLS/HTTP/TCP layers have or have not been checked.

## 57. Peering / TGW / CIDR Overlap Investigation Report Template

```text
Incident: API cross-VPC TCP timeout
Window: 2026-12-08T10:20:00+07:00 -> 10:35:00+07:00
Cloud/context/account/region: source A and destination B verified
Application flow:
  10.10.3.14:52722 -> api.internal.example -> 10.20.4.25:443/TCP
  DNS server/view, timestamp and request ID recorded
Topology:
  VPC-A 10.10.0.0/16; VPC-B 10.20.0.0/16
  Source subnet effective route for 10.20.4.25:
    10.20.0.0/16 -> TGW/peering, target/state recorded
  If TGW:
    ingress att-A -> associated RT-APP
    selected route -> att-B, type/state and overlap checked
Destination:
  Backend ENI/subnet/SG/NACL and listener verified separately
Return:
  Source IP seen after NAT, B subnet return route and TGW att-B RT
CIDR inventory:
  primary/secondary/on-prem/VIP ranges, overlap analysis documented
Security:
  SG/NSG/NACL ephemeral return, NVA state, source allowlist after NAT
Dataplane evidence:
  source SYN, transit log, destination SYN/SYN-ACK with timestamps
  logging coverage, sampling and capture drops recorded
Transport/app:
  DNS, TCP, TLS certificate verification, HTTP status/request ID
Hypothesis:
  explicit prediction and falsifying observation
Unknowns and limitations:
  permission gaps, missing log sources, time correlation
Owner/change/rollback/post-change:
  network/security/application review, rollback and impact assessment
Post-change:
  forward+return reachability from affected subnet/AZ
  TCP/TLS/HTTP and regression checks against other security segments
```

**Template for study only.** Never fill in "validated" if you have not checked B's return route or actual packets; write `unknown/not checked`. Never put raw cloud account IDs, secrets, or customer-data PCAPs into public documents.

## 58. End-of-Lesson Checklist

- [ ] Recorded exact source ENI/subnet/IP:port, destination IP:port/protocol, timestamp/request ID.
- [ ] Identified cloud context/account/region and peering, transit, VPN, NVA, or private endpoint topology.
- [ ] Checked primary/secondary IPv4/IPv6 CIDRs, on-prem networks, NAT VIPs, and overlaps.
- [ ] Avoided treating `Active` peering/attachment status as proof of TCP connectivity.
- [ ] Read effective routes from the **exact source subnet/NIC** and checked LPM/priority.
- [ ] For TGW, used the ingress attachment to locate the associated table and matching route.
- [ ] Checked route type, static/propagated, blackhole, target state, and suppressed overlaps.
- [ ] Checked the **return route independently** from B back to the post-NAT source IP.
- [ ] Cross-checked SGs/NSGs, stateless NACL reply ports, cloud firewalls/NVAs, and host firewalls.
- [ ] Identified original/translated NAT tuples and the true source seen by the backend.
- [ ] If one subnet/AZ failed, compared per-AZ routes/attachments/firewalls before changing global policy.
- [ ] Separated private DNS resolution, actual socket IP, TCP, TLS SNI/cert, and HTTP/proxy.
- [ ] Correlated flow logs by exact time/5-tuple while noting ACCEPT/REJECT/sampling limits.
- [ ] When still ambiguous, used bounded two-sided SYN/SYN-ACK/RST captures checking filters/offloads.
- [ ] If only large requests failed, checked MTU/MSS/PMTUD/ICMP PTB and proxy/app limits.
- [ ] Distinguished missing routes from CIDR overlap or intentionally designed local/blackhole routes.
- [ ] When overlapping, separated full-network access needs from service-specific private access.
- [ ] Did not delete blackholes, enable full propagation, widen ACLs, alter NAT/CIDRs, or disable security blindly.
- [ ] Ensured every change has an owner, rollback, bidirectional post-check, and route-leakage negative tests.
- [ ] Stated only evidence-backed findings and explicitly listed unverified items.

**Conclusion:** An active peering connection or transit gateway is only part of cloud network connectivity. To prove an application can connect, you must verify the **actual destination IP/port**, the source subnet's effective route, hub lookup using the **exact ingress attachment**, security policies, and the **return path** with any NATed source IP. Overlapping CIDRs make identical destination IPs indistinguishable across networks, requiring proper IP planning, translation, or tightly scoped private service connectivity. Flow logs, packet captures, DNS checks, and controlled TCP/TLS/HTTP tests isolate the failing boundary before modifying configurations—that is the evidence-based diagnostic workflow of the `NETWORK_TROUBLESHOOTING` module.
