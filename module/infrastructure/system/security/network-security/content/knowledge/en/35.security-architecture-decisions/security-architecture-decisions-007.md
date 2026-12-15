# Protecting Inter-Zone Traffic Paths

## 1. Architectural Problem and Desired Outcomes

In the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, protecting inter-zone traffic paths means designing and verifying the routes traffic may traverse between domains of differing trust levels. This decision ties directly to VLAN/VRF segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, cloud infrastructure, traffic analysis, threat modeling, and intrusion monitoring.

For example, employee laptops need to reach internal apps over HTTPS without opening direct connections to databases. A partner over site-to-site VPN needs to reach a published API without scanning management services. A cloud workload may read a specific data-center service, yet both forward and return paths must be verified so control points retain visibility.

**Inter-zone traffic** is traffic moving between two security zones with distinct policies. Zones may be defined by subnets, VLANs, VRFs, VPCs/VNets, cloud accounts, Kubernetes namespaces, identity sets, or combinations thereof. A security boundary sits **where policy actually takes effect**, not necessarily matching subnet lines or lines drawn on a diagram.

An architecture demonstrates path protection when it answers five questions:

1. Who—or which workload—may **initiate a connection** to which service?
2. Which **hops and security controls** do packets actually traverse in both directions?
3. What alternate paths emerge during routing changes, failover, overlays, VPNs, or IPv6?
4. What evidence proves rules permit legitimate functions and block unauthorized access?
5. When a policy or device fails, how does the network behave and who decides recovery?

After this lesson, learners can construct flow maps and access matrices, compare centralized firewall designs with distributed enforcement, analyze asymmetric paths, detect bypasses and route leaks, verify with test traffic/flow logs/PCAPs, and document decisions using an Architecture Decision Record (ADR).

### 1.1. Three Concepts to Distinguish

| Concept | Meaning | Common misconception |
|---|---|---|
| **Reachability** | Having a network route and ability to send packets to a target | Having a route means access is permitted |
| **Policy enforcement** | Point executing allow/deny, auth, and session controls | Having an ACL in config means every packet hits that ACL |
| **Observability** | Sensors, logs, and metrics adequate to know what occurred | Seeing no alerts means no traffic exists |

All three must be verified independently. A flow may have a route yet be blocked by a firewall; be blocked by a host firewall before reaching the tested boundary; or slip through an alternate route unseen by central sensors.

## 2. Zoning, Assets, and Trust Relationships

### 2.1. Security Zones Are Not Just VLANs

A security zone groups assets sharing access rules and relatively uniform trust levels. Examples:

- **USER:** managed user devices.
- **GUEST / IOT:** guests or lightly managed devices.
- **APP:** business services and APIs.
- **DATA:** databases and sensitive systems.
- **MGMT:** SSH, management HTTPS, SNMP, and automation interfaces.
- **PARTNER:** connections from partner systems via VPN.
- **CLOUD-WORKLOAD:** applications in VPCs/VNets.
- **SHARED-SERVICES:** DNS, NTP, IAM, syslog, and shared utilities.

A VLAN provides a Layer-2 broadcast boundary. A VRF provides an isolated Layer-3 routing table. Neither **automatically creates least-privilege access policy**: if a route leak occurs or an L3 device routes between zones without traversing a control point, traffic still gets through.

In containers or shared subnets, two workloads can talk directly without crossing an inter-VLAN firewall. To restrict intra-zone flows, add host firewalls, workload identities, Kubernetes NetworkPolicies, or suitable distributed enforcement.

### 2.2. Classify Assets Before Drawing Routes

| Attribute | Question to answer | Impact on decision |
|---|---|---|
| Data sensitivity | What data does the workload store/read? | Strength of controls and encryption |
| Criticality | What RTO/availability does the service demand? | HA architecture, failover options |
| Owner | Who approves access requests? | Change workflows and exception reviews |
| Identity | User, service account, certificate, or device? | App- and workload-layer authentication |
| Location | On-prem, cloud, Wi-Fi, VPN, branch? | Enforcement placement and connectivity paths |
| Dependencies | DNS, IAM, NTP, backups, monitoring, updates? | Avoid accidentally blocking infra traffic |
| Observability | Where do flow logs, DNS logs, EDR, PCAP exist? | Confidence level of verification |

**Principle:** evaluate against real business flows rather than existing subnet layouts. For example, a firewall's admin UI sharing physical cabling with USER still requires strict privilege boundaries and separate management policies.

## 3. Threat Analysis for Inter-Zone Paths

An attacker compromising a USER machine may aim to reach DATA services, management interfaces, or disallowed zones. Key failure patterns:

| Scenario | How it appears | Consequence | Evidence/control |
|---|---|---|---|
| **Direct routing bypass** | Route exists from USER to DATA outside intended firewall | Traffic skips inter-zone inspection | Route tables, next hops, captures, deny tests |
| **Route leak** | VRF/VPC/transit shares broad prefixes unintentionally | Opens reachability between differing trust zones | VRF import/export, transit route tables |
| **Asymmetric return path** | Request hits firewall A, response returns via B or alternate path | State loss, disruption, or lost visibility | Session tables, bidirectional routing, PCAPs |
| **Shadow rule** | Broad ALLOW rule masks narrow DENY rule | Intended restriction never executes | Rule hit IDs, policy analysis, tests |
| **NAT hiding identity** | Multiple clients share SNAT or proxy | Hard to trace back to real asset | NAT/session mappings, proxy identity |
| **IPv6 bypass** | ACLs applied only to IPv4 while IPv6 routes freely | Uncontrolled alternate path exists | IPv6 routes, ACLs, and negative tests |
| **Overlay / tunnel bypass** | Traffic encapsulated in VPN, SD-WAN, VXLAN, or service mesh | Control points cannot see inner flows | Tunnel endpoints, overlay policies, host logs |
| **Uncontrolled L2 adjacency** | Two workloads on the same subnet/VLAN talk directly | Central L3 firewall never sees packets | Switch topology, host policies, workload rules |
| **Failover policy mismatch** | Backup path lacks equivalent rules/logs | Control loss during network faults | HA/failover matrix, path-switch tests |
| **DNS or FQDN policy risk** | Split-horizon DNS, CDN, caching yield different IPs | Name-based rules miss actual paths | DNS responses, FQDN objects, real flow destinations |

Model via the chain: **compromised source → routing reachability → policy points → service privileges → sensitive assets**. Sound designs layer controls so a single routing error does not automatically expose data.

### 3.1. Assumptions That Must Be Stated Explicitly

In every design, document what is assumed:

- The firewall actually sits on the path of every inter-zone connection needing control.
- No bridges, uplinks, overlays, or alternate routes bypass control points.
- Participating devices enforce equivalent IPv4/IPv6 policies if dual-stack.
- NAT/proxy functions and source identities can be correlated at event time.
- All backup paths apply equivalent policies and logging.
- Application owners confirmed exact service dependencies and ports.

These assumptions must become **test cases**, never accepted as fact simply because a document states them.

## 4. Principles for Designing Trusted Paths

### 4.1. Seven Decision Principles

1. **Default deny at boundaries:** permit only flows with approved business need.
2. **Least privilege by source, destination, and service:** avoid subnet-to-subnet or any-any rules when one host or API suffices.
3. **Mandatory mediation:** all in-scope paths must traverse corresponding control points; no policy-bypassing side paths.
4. **Identity-aware access:** layer user/workload auth, RBAC, mTLS, or app policies where needed; IPs alone do not prove identity.
5. **Control return paths and state:** stateful firewalls require proper session/HA state or designed symmetry.
6. **Defense in depth:** combine segmentation, firewalls, host/workload policies, DNS, IDS/IPS, EDR, and logging.
7. **Verifiable and recoverable:** every decision includes positive tests, negative tests, logging, owner, and rollback.

**Key takeaway:** placing a firewall between two devices does not prove it is a **mandatory choke point**. To prove it, inspect all primary paths, backup paths, and overlay or cloud paths.

### 4.2. Distinguish Initiation Rights from Response Rights

Stateful firewalls typically allow return traffic for an authorized connection initiated from USER to APP without needing a rule letting APP initiate new sessions back to USER. For apps using callbacks, message brokers, or server-to-client connections, define those actual flows separately.

If devices or cloud NACLs are stateless, bidirectional rules and ephemeral ports may be needed. Never blindly copy stateful firewall logic onto stateless ACLs without testing.

## 5. Inter-Zone Reference Architecture

### 5.1. Simulated Lab Network

All addresses below are private ranges for illustration. No real infrastructure or public Internet access is implied.

| Zone | Address | Function |
|---|---|---|
| USER | 10.40.10.0/24 | Employee laptops |
| GUEST/IOT | 10.40.20.0/24 | Guests and low-trust devices |
| APP | 10.40.30.0/24 | App01: 10.40.30.10 |
| DATA | 10.40.40.0/24 | DB01: 10.40.40.10 |
| MGMT | 10.40.50.0/24 | Switch/router/firewall management |
| SHARED | 10.40.60.0/24 | DNS01: 10.40.60.53; logs/AAA |
| PARTNER | 10.41.10.0/24 | Partner zone via authorized VPN |
| CLOUD-APP | 10.60.30.0/24 | Cloud workloads via controlled transit |

~~~mermaid
flowchart TB
    U["USER<br/>10.40.10.0/24"] --> FW["Segmentation Firewall<br/>zones + NAT + IDS/IPS + logs"]
    G["GUEST / IOT<br/>10.40.20.0/24"] --> FW
    V["PARTNER VPN<br/>10.41.10.0/24"] --> FW
    C["CLOUD-APP<br/>10.60.30.0/24"] --> T["Cloud / Hybrid Transit<br/>controlled routing"]
    T --> FW
    FW --> APP["APP<br/>App01:443"]
    FW --> DB["DATA<br/>DB01:5432"]
    FW --> MG["MGMT<br/>Admin SSH/HTTPS"]
    FW --> S["SHARED<br/>DNS / AAA / logs"]
    FW -. "policy logs / flow events" .-> SOC["SIEM / NDR"]
~~~

This diagram is a **logical model**: all inter-zone traffic is designed to cross the segmentation firewall or equivalent policy-consistent enforcement point. In real deployments, reconcile interfaces, switch paths, VLAN trunks, route tables, VRFs, cloud transits, and HA paths to confirm diagram accuracy.

If APP and DATA share a hypervisor, virtual switch, or overlay that fails to steer traffic through the firewall, the logical diagram misrepresents the real path. Enforce routing insertion or workload-level controls accordingly.

### 5.2. Business Flow Matrix

| Source | Destination | Illustrative service/port | Policy | Conditions and rationale |
|---|---|---|---|---|
| USER | App01 10.40.30.10 | HTTPS TCP/443 | ALLOW | Approved app, authenticated at app layer |
| USER | DB01 10.40.40.10 | PostgreSQL TCP/5432 | DENY | Users must not access DB directly |
| APP/App01 | DB01 | PostgreSQL TCP/5432 | ALLOW | Only service identity/host requiring DB |
| GUEST/IOT | APP/DATA/MGMT | Any service | DENY | No internal access need |
| USER | DNS01 10.40.60.53 | DNS UDP/TCP 53 | ALLOW | Use managed resolver |
| USER | MGMT | SSH TCP/22, HTTPS TCP/443 | DENY | Admin must go via bastion/AAA |
| Authenticated admin bastion | Specific MGMT IPs | Per-device SSH/HTTPS | Conditional ALLOW | Admin uses MFA, RBAC, and logging |
| PARTNER | Dedicated App01 API | HTTPS TCP/443 | Restricted ALLOW | Contract-scoped endpoints/identities only |
| PARTNER | DATA/MGMT | Any service | DENY | Prevent lateral movement from partner network |
| CLOUD-APP | Internal App01 endpoint | HTTPS TCP/443 | Conditional ALLOW | Routed via transit, mTLS if required |
| APP/DATA | Log collector | Syslog TLS TCP/6514 if supported | ALLOW | Ship logs to managed system |
| Other zones | DATA/MGMT | Any unlisted service | Default DENY | Minimize access surface |

Ports illustrate business needs, not default open lists. Exceptions need **owners, business justification, expiration dates, and review plans**. For apps with many microservices or dynamic ports, prefer service-identity security groups or managed objects over wide-subnet ALLOWs.

### 5.3. What Makes a Protected Path?

A USER → App01 TCP/443 flow is sound when:

- USER sits in the proper zone with verified IP/MAC/identity mapping.
- Traffic crosses mandatory firewall policies with no unmonitored side paths.
- The firewall permits the exact target service, rule, and initiation direction while logging appropriately.
- The target enforces TLS and app auth as designed; host firewalls still apply appropriate policy.
- Return traffic follows planned routes without dropping or bypassing via asymmetry.
- A corresponding test directly from USER to DB01:5432 is blocked and proven at the boundary.

## 6. Architectural Patterns for Policy Enforcement

### 6.1. Centralized Firewall (Centralized Inspection)

All inter-zone traffic routes through a central firewall pair or inspection cluster.

**Pros:** centralizes rules, logs, IPS, and audits; clear control point. **Trade-offs:** adds latency, causes hairpin/trombone traffic, creates transit, scaling, and HA dependencies; any path skipping the firewall escapes central policy.

Fits best when zone counts are finite, topologies are stable, and firewall capacity handles actual load. Check **throughput with TLS/IPS/logging enabled**, not just datasheet maximums.

### 6.2. Distributed Firewalls or Microsegmentation

Policies enforce at hosts, hypervisors, workloads, CNIs, or virtual firewalls near assets, controlling **east–west traffic** even within the same subnet/overlay.

**Pros:** avoids hauling every packet centrally; curbs lateral spread at workload granularity; policies can use app labels or identities. **Trade-offs:** multiplies enforcement points; depends on inventory/label accuracy, policy lifecycles, agent health, and log aggregation.

Distributed designs still require **north–south egress** and partner perimeter controls and do not inherently replace perimeter firewalls.

### 6.3. Separate VRFs with Transit Firewalls

Each zone gets a dedicated VRF/routing table; only routes advertised via transit/firewalls grant inter-VRF reachability. Use controlled route leaking or a firewall as the exchange point.

**Pros:** clear routing isolation separating zones with differing addresses or demands. **Risks:** broad route leaks create direct firewall-bypass paths if L3 devices route directly; differing VRF default routes cause asymmetric routing. Inspect route-target imports/exports, PBR, NAT, propagation, and return paths.

### 6.4. Hub-and-Spoke or Service Insertion in the Cloud

Application VPCs/VNets attach to a transit/hub; route tables steer traffic to centralized inspection clusters or zone enforcement points. Platforms may support service insertion or gateway load balancing for virtual security appliances.

**Pros:** standardizes policies across many accounts/VPCs/VNets. **Risks:** inconsistent route tables, direct peering links, NAT, misapplied subnets, broken return-path symmetry, virtual appliance scaling limits, and cross-AZ/region data transfer fees.

### 6.5. Decision Comparison Table

| Criterion | Centralized | Distributed | VRF + transit firewall | Cloud hub + inspection |
|---|---|---|---|---|
| Strongest protection scope | Inter-VLAN/zone routed via firewall | Workloads/hosts, including intra-zone east–west | Isolated routing domains | VPCs/VNets traversing transit/hub |
| Centralized visibility | Generally favorable | Must aggregate many sensors/agents | Favorable at transit firewall | Depends on flow logs and service insertion |
| Management complexity | Rulebase/firewall/HA | Identity, labels, agent lifecycle | VRF/route leaks/policies | Route tables, attachments, NAT, multi-account |
| Bypass risks | Alternate routes, same-subnet L2 | Missing agents or untagged workloads | Leaks outside transit paths | Peering, misroutes, direct egress |
| Operational cost | Scaling and upgrading firewalls | Managing distributed policies | Routing/VRF and netops | Transit/inspection/data-transfer costs |
| Best fit | Traditional systems, moderate zones | Microservices and dense east–west | Clear LAN/WAN routing partitions | Hybrid/multi-account, many VPCs/VNets |

No single architecture fits every system. Ground ADRs in measurable requirements: risk, availability, throughput, cost, visibility coverage, and team operational capacity.

## 7. Verifying Forward and Return Paths

### 7.1. A Packet's Journey

For every flow in the matrix, map the **actual path**:

1. Source host resolves target IP (via DNS, proxy, or service discovery).
2. OS picks interface, source IP, default gateway, and route.
3. Switch or virtual network forwards to L3 next hop.
4. Router/VRF/PBR/SD-WAN selects path; NAT may rewrite addresses/ports.
5. Firewall evaluates zone, state, policy, IPS, or security profiles.
6. Traffic hits target interface, host firewall, proxy/LB, or service mesh.
7. Target service processes; reply packets follow applicable routes.

**Never assume routing and NAT occur in the same order across vendors.** Use flow traces, session lookups, and platform docs to verify pre-NAT/post-NAT tuples on the exact product.

~~~mermaid
sequenceDiagram
    participant U as USER client
    participant R as Router / VRF
    participant F as Firewall
    participant A as App01
    U->>R: TCP SYN to App01:443
    R->>F: Forward via controlled route
    F->>F: Evaluate zone, session, NAT, and policy
    F->>A: Permit SYN per specific rule
    A-->>F: SYN-ACK via designed path
    F-->>R: Reply matching valid state
    R-->>U: Complete TCP handshake
    U->>A: HTTPS request over permitted session
~~~

In this ideal diagram, the firewall sees both directions of the connection. If the return path misses that stateful component or lacks valid state sharing, sessions can fail. Some platforms allow asymmetric routing under defined conditions; document it explicitly rather than assuming uniform firewall handling.

### 7.2. Symmetric Routing Does Not Mean Identical Per-Hop Interfaces

Both directions may traverse different interfaces of one firewall or a firewall pair with vendor-supported **session synchronization**. What matters is that the enforcement point holds sufficient state to apply policy and traffic takes no uncontrolled detours.

Check:

- Route tables and VRFs on source, gateways, firewalls, transit, and destination.
- PBR, ECMP, load balancing, and failover paths.
- NAT/SNAT/DNAT; post-translation tuples used for session matching.
- Ingress and egress interfaces/zones per flow.
- Security policies and local-in policies targeting appliance IPs.
- Return paths, state tables, and HA session sync mechanics.
- Alternate paths like peering, overlays, direct attachments, VPNs, or IPv6 routes.

### 7.3. Testing Asymmetry

A TCP test timing out when SYN hits the firewall yet SYN-ACK takes another path does not prove a valid DENY rule. Verify packet arrivals at each point, sources of RST/ICMP, and session states. In approved environments, narrow packet captures on both sides of the firewall and server distinguish routing faults from policy blocks.

## 8. Controlling Route Leaks and Reachability

### 8.1. A VRF Is Not Automatically a Firewall

Suppose USER belongs to VRF-USER and DATA belongs to VRF-DATA. By default their routing tables are independent. If VRF-DATA routes are imported directly into VRF-USER, traffic can cross the L3 router **without** hitting the intended firewall.

Prevention:

- Separate ownership of route advertisements from security policies.
- List exact permitted exchange prefixes and which next hop/VRF enforces inspection.
- Avoid importing/exporting entire route tables just for one service.
- Constrain prefix lists and route policies; monitor route changes.
- Verify both forward and return paths across IPv4 and IPv6.
- Run negative reachability tests between isolated zones after every BGP/static route change.

### 8.2. FIB Differs from RIB

The **Routing Information Base (RIB)** holds control-plane selected routes; the **Forwarding Information Base (FIB)** is the forwarding table used by the data plane. A route appearing in the control plane does not guarantee actual packets follow it when PBR, NAT, ACLs, tunnels, ECMP, or hardware forwarding intervene.

When troubleshooting misroutes:

1. Check the effective route for the exact destination (longest-prefix match and policy routes).
2. Verify the next hop resolves and the interface is up.
3. Inspect ingress/egress security zones, especially on virtual interfaces.
4. Correlate NAT and session logs.
5. Test with packets matching exact source/destination/protocol rather than inferring from pings to another address.

### 8.3. Controlling Overlay Networks

VXLAN, GRE, SD-WAN tunnels, site-to-site VPNs, and service meshes wrap original packets **inside** another encapsulation or security session. Central firewalls may see only tunnel endpoints rather than original clients/services.

Decide explicitly whether enforcement sits **pre-encapsulation, post-decapsulation**, or at endpoints/workloads. Never treat a tunnel endpoint as representing every application identity inside. Verify all backup branches under the same criteria.

## 9. Inter-Zone Firewalls and Least-Privilege Policies

### 9.1. Writing Rules Around Business Flows

Logical policy example:

~~~text
ALLOW USER          -> App01      TCP/443
DENY  USER          -> DB01       TCP/5432
ALLOW App01         -> DB01       TCP/5432
DENY  GUEST/IOT     -> APP/DATA   any
ALLOW USER          -> DNS01      UDP/53,TCP/53
DENY  USER          -> MGMT       SSH/HTTPS/SNMP
ALLOW ADMIN-BASTION -> MGMT-IP    only approved management services
DENY  PARTNER       -> DATA/MGMT  any
ALLOW PARTNER       -> APP-API    TCP/443 with app authorization
DENY  other inter-zone flows unless explicitly approved
~~~

This expresses **policy intent**, not CLI commands for any specific firewall vendor. During implementation, confirm rule ordering, identity sources, NAT, zones, rule UUIDs, FQDN objects, L7 services, and log actions.

Easily missed issues:

- An upper **allow-all** shadowing a lower DENY rule.
- Broad subnet rules when only one destination host is needed.
- Source appearing as proxy or SNAT IP, obscuring endpoint identity.
- Service objects allowing TCP when the app also uses UDP.
- Rules bound to wrong zones because actual paths use different interfaces.
- Filters protecting forwarded traffic while **failing** to protect the firewall's own management plane.
- Time-based rules or dynamic identities shifting after testing finishes.

### 9.2. Port Does Not Guarantee Application

TCP/443 does not prove traffic is HTTPS to the intended service; clients can tunnel other apps over port 443. In high-risk zones, layer:

- L3/L4 firewalls controlling addresses, services, zones, and connections.
- TLS authenticating servers, mTLS if mutual identity is needed.
- Authorization at APIs/apps or service meshes.
- IDS/IPS/NDR flagging anomalies within visible scope.
- EDR/host firewalls stopping rogue processes or intra-zone probes.
- Correlated logging proving identity, destination, and action.

TLS decryption or DPI should only deploy within approved scopes, accounting for privacy, performance, mTLS, and certificate pinning constraints. Never assume all encrypted traffic is fully inspectable.

## 10. DNS, Connection Authentication, and Monitoring Data

### 10.1. DNS Creates Indirect Paths

A client reaching an internal `app.example` may get different IPs depending on VPN split-horizon, DNS caches, CDNs, or cloud private endpoints. FQDN-based firewall rules may refresh IP lists on a different cycle than clients.

Tests should record:

- Resolver and exact DNS answer at test time.
- Actual IP the client connected to, not just the typed hostname.
- Firewall FQDN object state and refresh timing.
- Real port/transport, plus Host header/TLS SNI if present.
- Permitted path to resolvers and DNS egress policy.
- Cases where DoH/DoT hides QNAMEs from network sensors unless managed endpoint/resolver logs exist.

Blocking direct UDP/53 while leaving alternate DNS paths open must be documented; never assume every HTTPS request to an external resolver can be decrypted as DNS queries.

### 10.2. Authentication and Authorization at Service Endpoints

IPs/zones signal location, not identity. For PARTNER → APP, beyond an authenticated VPN tunnel, enforce app-layer authorization (mTLS, OAuth/OIDC, or equivalent). For ADMIN → MGMT, route through bastions, MFA, AAA, and RBAC; USER has zero direct reach to admin interfaces.

In the cloud, IAM policies govern who invokes control-plane APIs independently of network reachability between two workloads. Specify clearly which layer handles **authentication**, **authorization**, and **network enforcement**.

## 11. Protecting Inter-Zone Paths in Cloud and Hybrid Environments

### 11.1. Control Layers to Know

| Component | Possible function | Verification question |
|---|---|---|
| VPC/VNet subnet routes | Select next hop for traffic | Are there direct routes bypassing the inspection hub? |
| Transit Gateway / Virtual WAN / routing hub | Connect networks and route tables | Which attachments/propagations/associations are enabled? |
| Security group / NSG | Inbound/outbound control per interface/workload | Scoped to exact sources/destinations/ports and identities? |
| Network ACL / subnet ACL | Allow/block at subnet boundary per platform | Stateful or stateless; return/ephemeral ports correct? |
| Cloud firewall / virtual appliance | Centralized inspection and enforcement | Do flows traverse the appliance in both directions? |
| NAT gateway | Translate egress addresses, sometimes aggregate flows | Are origins masked; do NAT mapping logs exist? |
| Load balancer / API gateway | Distribute, authenticate, or filter at app layer | Where is the real endpoint; which route do health checks take? |
| Private endpoint / service endpoint | Private path to managed services | Does an unapproved public path still exist? |
| VPN / private circuit | Hybrid connectivity | Prefixes, routes, failover, encryption, and policies on both ends |

No single evaluation order applies across all cloud providers. Some security groups are stateful while some ACLs are stateless; base models on real platform docs and concrete test traffic.

### 11.2. Hub-and-Spoke Design

Example: CLOUD-APP in a spoke needs to reach on-prem DATA. Target topology:

~~~mermaid
flowchart LR
    CA["Cloud application spoke"] --> CT["Cloud transit route table"]
    CT --> CF["Cloud firewall / inspection"]
    CF --> VPN["VPN / private circuit"]
    VPN --> DF["Datacenter firewall"]
    DF --> DB["DATA service"]
    CT -. "misdesigned direct route" .-> DR["Bypass path to eliminate"]
~~~

Two firewalls participating does not automatically ensure consistency. Check DNS resolution, spoke/transit routes, NAT, VPN BGP prefixes, egress filters, on-prem firewalls, return paths, and private/public endpoints. If cloud transit routes send traffic straight to VPN skipping the cloud firewall, virtual firewall logs stay empty even while traffic flows.

### 11.3. East–West in Kubernetes and Cloud-Native

When two pods or services in one cluster talk over an overlay, inter-VPC firewalls may never see the traffic. Choose enforcement by namespace/pod/service identity, CNI policy, service mesh, or host firewall, accounting for DNS, `kube-system`, ingress controllers, egress gateways, and default network policies.

With Kubernetes NetworkPolicy, enforcement depends on supporting CNI/network plugins and pod selection rules. Having one NetworkPolicy does not imply L7 protocol control. Workload identity and mTLS supply identity verification and encryption.

## 12. IPv6, Wi-Fi, VPN, and Mobile Devices

### 12.1. IPv6

In dual-stack networks, IPv6 introduces an independent set of addresses, routes, and policies. An app may connect over IPv6 via AAAA records even though operators only tested IPv4.

Check:

- IPv6 prefixes for USER/APP/DATA/MGMT, ULA/GUA, and active routes.
- IPv6 firewall rules, local-in policies, stateful handling, and security groups.
- Router Advertisement, Neighbor Discovery, and required ICMPv6 types.
- Tunnel paths or NAT64/DNS64 if deployed.
- Matching DENY and ALLOW tests parallel to IPv4, from valid sources.

Never disable ICMPv6 indiscriminately: specific ICMPv6 types are mandatory for normal IPv6 operation, including Neighbor Discovery and Path MTU Discovery.

### 12.2. Wi-Fi, IoT, and NAC

Guest/employee/IoT SSIDs can map dynamically to VLANs or policies via NAC. Verify roaming clients stay in intended zones, which gateway routes packets, and whether controller tunnels bypass segmentation firewalls. IoT devices often talk laterally within one VLAN; if risky, apply client isolation, private VLANs, or appropriate microsegmentation.

### 12.3. VPN and Partner Connectivity

Remote-access VPNs and site-to-site VPNs typically use distinct IP pools, routes, split tunnels, and policies. A remote host may simultaneously access home Internet and corporate networks; never assume every flow crosses corporate firewalls.

For partners, strictly scope prefixes and endpoints, enforce app privileges, identity, and auditing; never advertise entire DATA/MGMT networks over VPN just to reach one API.

## 13. Availability, HA, and Failure Modes

Path-protection designs must address link or appliance outages.

### 13.1. Failure States to Simulate

| Event | Security/operational risk | Test condition |
|---|---|---|
| Primary firewall fails | Path lost or shifts to non-equivalent rules | Failover preserves sessions/policies; permitted apps continue |
| One uplink drops | Alternate route creates bypass path | Negative tests remain blocked post-convergence |
| Routing adjacency drops | Prefixes withdraw, asymmetric return paths | Route/FIB, session logs, and recovery time |
| Log collector fails | Traffic keeps flowing without visibility | Alerts on telemetry loss, queueing/buffering |
| DNS/AAA/NTP fails | Authentication or auditing breaks | Approved backup paths |
| Cloud attachment or transit fails | Traffic falls back to peering/public endpoints or stalls | Route constraints and health checks |
| Host policy agent stops | Microsegmentation may lapse depending on config | Pre-decided fail-open/fail-closed behavior |

**Fail-open vs. fail-closed** is an architectural choice with business impact: fail-open preserves traffic yet may weaken controls; fail-closed protects boundaries yet disrupts services. Never pick one mode across all zones without evaluating risk, RTO, and recovery paths.

### 13.2. Performance Decisions

Routing traffic through centralized firewalls can create bottlenecks. Estimate:

- Peak/p95 throughput and packet rates, including VXLAN/VPN/TLS overhead.
- Concurrent sessions and new connections per second.
- Added latency from hairpinning, inspection, logging, and geography.
- Throughput with IPS/SSL inspection enabled, not idealized firewall ratings.
- Bandwidth during failover with only one node or one uplink surviving.
- Data transfer costs across availability zones/regions/cloud transits.
- Growth headroom and upgrade windows.

**Availability and security must be tested together.** A failover drill proving apps still return HTTP 200 without testing DENY flows misses unauthorized paths opening during failover.

## 14. Verification Plan Using Test Traffic

All tests below must run solely from source hosts, devices, and services **within authorized environments**. Prefer labs and keep traffic small, bounded by clear stop times/conditions.

### 14.1. Architecture Test Matrix

| Test ID | Source → destination | Traffic | Expected | Required evidence |
|---|---|---|---|---|
| IZ-01 | USER → App01 | TCP/443 | ALLOW, valid HTTPS | Client, policy ALLOW, app logs |
| IZ-02 | USER → DB01 | TCP/5432 | DENY | Firewall DENY/hits, ingress path |
| IZ-03 | APP → DB01 | TCP/5432 | ALLOW from app source | Session/policy, DB listener |
| IZ-04 | GUEST/IOT → App01 | TCP/443 | DENY | Zone, policy logs |
| IZ-05 | USER → MGMT | TCP/22 | DENY | Local-in/ACL if targeting device IP, boundary log |
| IZ-06 | USER → DNS01 | UDP/53 | ALLOW, DNS response | DNS log and firewall |
| IZ-07 | USER → DNS01 | TCP/53 | ALLOW when required | DNS TCP log and firewall |
| IZ-08 | PARTNER → App01 API | TCP/443 | ALLOW with identity bounds | VPN/policy + API auth |
| IZ-09 | PARTNER → DB01 | TCP/5432 | DENY | VPN route + firewall log |
| IZ-10 | CLOUD-APP → App01 | TCP/443 | ALLOW via transit/inspection | Cloud flows, VPN, on-prem policy |
| IZ-11 | USER IPv6 → MGMT IPv6 | TCP/22 | DENY | IPv6 route/firewall log |
| IZ-12 | USER → DB01 post-failover | TCP/5432 | Still DENY | Rules/logs on new active node |
| IZ-13 | USER → App01 post-failover | TCP/443 | Still ALLOW | Health checks and logs |
| IZ-14 | Same-subnet workload → sensitive workload | Unapproved port | DENY per host/workload policy | Host/CNI logs, target checks |

IZ-14 applies only when the architecture requires **intra-zone isolation**; otherwise document the residual risk. For each test case, record Test ID, active addresses at that time, zone, protocol, port, UTC timestamp, expected, actual, policy ID, observing device, and status PASS/FAIL/INCONCLUSIVE/NOT RUN.

### 14.2. Diagnostic Commands from a Lab Linux Host

Verify source IP, route, and interface:

~~~bash
ip -br address
ip route get 10.40.30.10
ip route get 10.40.40.10
~~~

Example TCP connectivity check on ports in the test plan:

~~~bash
nc -vz -w 3 10.40.30.10 443
nc -vz -w 3 10.40.40.10 5432
~~~

Test HTTPS using a name configured in lab DNS:

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --resolve app.lab.example:443:10.40.30.10 \
  https://app.lab.example/health
~~~

Test UDP and TCP DNS (only when DNS01 holds lab records):

~~~bash
dig @10.40.60.53 app.lab.example A +tries=1 +time=2
dig +tcp @10.40.60.53 app.lab.example A +tries=1 +time=2
~~~

If using an internal CA, configure the trust store or `--cacert` properly. Never disable TLS verification just to get a PASS. A successful TCP connect does not prove application/DB authorization; correlate app logs and authentication layers.

### 14.3. Checking the Actual Path

On Linux, traceroute provides clues about some hops yet **does not prove** every packet takes the drawn path—especially with ECMP, NAT, ICMP-filtering firewalls, or overlays.

~~~bash
traceroute -n 10.40.30.10
~~~

Stronger evidence includes:

- Route/FIB lookups on source, gateway, router/VRF, firewall, cloud transit, and destination.
- Session/policy logs showing rule ID, ingress/egress interfaces, and NAT translations.
- Narrowly filtered packet captures at multiple points if needed.
- Target application confirming request receipt with matching timestamp.
- Negative tests along exact block paths, not merely failing pings.

### 14.4. Scoped Captures in Authorized Environments

Example on a lab sensor:

~~~bash
sudo tcpdump -i <IFACE> -nn -s 128 -c 200 \
  -w /var/tmp/iz-01.pcap \
  'host 10.40.10.25 and host 10.40.30.10 and tcp port 443'
~~~

Replace `<IFACE>` with the actual interface. With NAT, adjust filters for pre/post-translation IPs at the capture point. `-s 128` truncates captured bytes (may omit payloads); `-c 200` stops after 200 packets, requiring a separate time limit if traffic stops.

Offline analysis:

~~~bash
capinfos /var/tmp/iz-01.pcap
tshark -r /var/tmp/iz-01.pcap -q -z conv,tcp
sha256sum /var/tmp/iz-01.pcap
~~~

Never capture system-wide traffic when one flow suffices, and never upload PCAPs holding sensitive data to unauthorized services. Hashing proves the file's bytes stayed unchanged since hashing—not that the capture itself is complete.

## 15. How to Confirm a Negative Test Truly Passed

**A client timeout is not automatically a PASS.** At least five causes can make connections fail: firewall block, server not listening, wrong route, host firewall block, or packets never reaching the firewall.

For IZ-02 (USER → DB01 TCP/5432), verification workflow:

1. Confirm test host sits in the exact USER VLAN, IP, VRF, and route toward DB01.
2. Confirm DB01 or lab target exists and can accept connections from valid sources.
3. Observe test packets arriving at the intended boundary ingress.
4. Confirm the firewall logs DENY with **exact 5-tuple/zone, rule ID, and timestamp**.
5. Confirm no in-scope alternate paths traverse direct routes, overlays, or IPv6.
6. Record evidence ID, outcome, and remaining gaps.

If the client times out and the firewall saw no packets, record **INCONCLUSIVE** for “firewall blocked it.” If the DB listener is down while the firewall rule actually ALLOWs it, the security test may **FAIL** because network policy did not block it; an inactive application never substitutes for boundary enforcement.

### 15.1. Classifying Outcomes Accurately

| Status | How to apply |
|---|---|
| PASS | Expected behavior confirmed with evidence at the proper control point |
| FAIL | Unexpected behavior or verified bypass path |
| INCONCLUSIVE | Missing telemetry, unverified packet path, or target unavailable |
| NOT RUN | Not executed, out of scope, or unauthorized |

Results apply strictly to the **path, source, timestamp, and configuration** tested. Never claim “the entire network is isolated” from one test between two hosts.

## 16. Log Analysis and Long-Term Monitoring Operations

### 16.1. Data Sources to Correlate

| Source | Useful data | Limitations |
|---|---|---|
| Firewall traffic/session | 5-tuple, action, rule ID, source/dest zones, NAT, sessions | May lack payloads, log sampling |
| Router/VRF/BGP | Route changes, prefixes, next hops, route leaks | Route existence does not prove flows traversed it |
| NetFlow/IPFIX | Bytes, packets, timestamps, destinations, trends | Shows neither payloads nor intent |
| DNS resolver | QNAME, client, answer, timestamp | Misses external or encrypted DNS without proper logs |
| Proxy/SWG/API gateway | Identity, requests/responses, destinations, policies | HTTPS passthrough limits L7 visibility |
| IDS/IPS/NDR | Signatures, behavioral alerts, confidence scores | Alerts do not prove successful intrusion |
| EDR/host firewall | Processes, users, connections, host actions | Agents may be missing or offline |
| Cloud flow/security logs | VPCs/VNets, attachments, security groups/NSGs, direction | Often metadata-only, subject to delivery lag |
| NAC/VPN/WLAN | Device identity, IP pools, VLAN/SSID, session times | Dynamic addresses require timestamped mapping |

### 16.2. Useful Alerts

- New route allows USER to reach DATA via a next hop bypassing inspection.
- Inter-zone firewall stops logging while flow collectors still observe traffic.
- Same endpoint gets DENIED at firewall, then connects successfully over IPv6 or an alternate proxy.
- An ALLOW rule with `source any` added toward DATA/MGMT zones.
- Cloud transit gains a new attachment/route table connecting previously isolated security zones.
- DNS or proxies show unapproved new destinations after a policy change.
- Failover happens without equivalent security rules and session logging across nodes.
- Direct USER → DATA flow counts spike abnormally against baseline.

Correlate alerts with change records and asset owners. A new route may be valid if approved; rising DENY counts can signal healthy blocking or scanning requiring investigation.

### 16.3. Periodic Evaluation Metrics

| KPI | Meaningful measurement |
|---|---|
| Percentage of matrix flows tested | PASS tests / total mandatory tests, separating FAIL/INCONCLUSIVE |
| Verified bypass paths | Discovered via path reviews, flows, and negative tests |
| Policy drift | Rules/routes lacking owners, deviating from ADRs, or expired exceptions |
| Telemetry completeness | Percentage of mandatory log sources delivering timely data |
| Time to detect wrong routes/policies | Event time → alert/analyst acknowledgement |
| p95 inspection latency | Measured separately for critical apps and HA states |
| Failover policy equivalence | Positive and negative tests still pass after path switch |
| Overdue exceptions | Exceptions lacking renewal or valid justification |

Never gauge security solely by firewall packet-block counts: high DENYs can reflect attacks, misconfigured apps, or tests, while low DENYs may stem from zero traffic or broken logging.

## 17. Process for Rolling Out a Network Segmentation Change

### 17.1. Seven Deployment Steps

**Step 1 — Survey current state:** map zones, assets, routes/VRFs, NAT, VPNs, cloud attachments, DNS, app dependencies, and logging points. Capture realistic flow baselines over an appropriate window.

**Step 2 — Confirm requirements:** system owners approve minimal flows; identify bidirectional links, background jobs, health checks, backups, NTP, DNS, monitoring, and identity services.

**Step 3 — Choose architecture:** weigh centralized firewalls, distributed controls, VRF transit, and cloud hubs across security, performance, availability, and operations. Record rationale in an ADR.

**Step 4 — Detailed design:** addresses/zones, route tables/next hops, firewall/NAT rules, return paths, HA, logs, threat detection, IaC policies if used, and ownership.

**Step 5 — Prepare change:** config backups, snapshots, OOB management paths, maintenance window, test hosts, owners, stop conditions, rollback plan.

**Step 6 — Lab/pilot testing:** run applicable IZ-01–IZ-14 matrix; verify allows, denies, route leaks, IPv6, failover, and app impact. Adjust before expanding.

**Step 7 — Phased rollout:** roll out in small scopes, watch logs/latency/health, run regression tests, update asset/route/ADR docs, and hand over to operations.

### 17.2. Phase-Transition Decision Gates

| Gate | Mandatory criteria | Approver |
|---|---|---|
| Design | Flows, zones, forward/return routes, enforcement points clearly mapped | Network/Security architect |
| Risk acceptance | Remaining bypass paths and exceptions have assigned owners | Risk/Service owner |
| Change readiness | Backups, console/OOB, rollback, contacts, and change window ready | NOC/Change manager |
| Pilot verification | Positive/negative tests backed by evidence; no severe business errors | Security tester + App owner |
| Closure | Logs/monitoring healthy; policy drift resolved | SOC/NOC/Service owner |

In production, never block an entire VLAN or push sweeping route changes when controlling a single API suffices. Phased zone rollouts cut the risk of breaking critical services.

## 18. Rollback Planning and Incident Scenarios

### 18.1. Example Fault: Route Leak

**Scenario:** after adding routes for APP to reach DATA via the firewall, another route import accidentally advertises DATA prefixes into VRF-USER. Test USER → DB01:5432 achieves TCP connect while the inter-zone firewall shows zero logs.

**Evidence-based diagnosis:**

1. Confirm test source truly resides in USER and target is truly DB01.
2. Inspect routes/FIB and next hops on USER, gateway, VRF transit, and DATA.
3. Compare designed vs. actual paths; inspect route imports/exports.
4. Check captures/flows on involved L3 devices to confirm bypass.
5. Log evidence: timestamps, route changes, policies, test outputs, and impact.

**Remediation:** under change control, withdraw the leaked route or tighten route policies so USER reaches DATA only through mandatory enforcement points. Re-test both USER → DB01 DENY and APP → DB01 ALLOW; verify unrelated business flows.

### 18.2. Example Fault: Asymmetric Routing

**Scenario:** APP → DATA is permitted by the firewall, yet TCP handshakes time out whenever the backup BGP path activates. The firewall sees SYN on ingress and egress, but no SYN-ACK.

**Diagnosis:** check return routes on the DB01 gateway, ECMP, firewall HA state, NAT, and backup gear; verify where responses actually travel. Never change rules to ALLOW any-any when evidence points to a broken return path.

### 18.3. Rollback Triggers

- Critical permitted paths break or apps fail health checks beyond approved thresholds.
- Bypasses to DATA/MGMT appear or critical negative tests FAIL.
- Firewall/route changes induce unsupported asymmetric traffic.
- Visibility disappears with no trusted fallback source.
- Management paths, DNS, AAA, or dependent VPNs suffer beyond acceptable bounds.
- Production state diverges from the reviewed design.

After rollback, **re-run positive and negative smoke tests** and verify monitoring/route tables match prior expectations. Never trust a mere “config restored” prompt.

## 19. Architecture Decision Record (ADR) Template

A solid ADR records decisions so operators and testers can verify them later—rather than just saying “deploy firewall to improve security.”

### 19.1. Fillable Template

~~~markdown
# ADR: Protecting Inter-Zone Traffic <project code>

Status: Proposed / Accepted / Superseded
Decision Date: <YYYY-MM-DD>
Owner: <Architecture owner>
Approvers: <Security / Network / Service owner>

## Context
- Zones/assets, data classifications, business flows, and risks.
- Topology, performance/HA/cost constraints.
- Existing telemetry blind spots and bypass paths.

## Decision
- Architecture pattern: central firewall / distributed / VRF transit / cloud hub.
- Permitted sources, destinations, identities, and services.
- Enforcement points for each flow and backup path.
- Forward/return routing, NAT, IPv4/IPv6, DNS, TLS, AAA.
- Logs, alerts, admin privileges, and rollback.

## Alternatives Considered
- Option A: pros/cons, cost, and reason rejected.
- Option B: pros/cons, cost, and reason rejected.

## Consequences
- Security, latency, dependencies, operational capacity.
- Residual risks and accountable owners.

## Verification
- Test matrix for allow/deny, failover, IPv6, and route leaks.
- Mandatory evidence: rule IDs, route/FIB, flow/PCAP, app logs.
- PASS/FAIL/INCONCLUSIVE rules and re-test schedule.

## Change Plan
- Change ID, rollout plan, contacts, stop conditions.
- Backups, rollback, and post-change monitoring.
~~~

### 19.2. Sample ADR for the Lab Model

**Illustrative decision:** adopt zone VRFs for USER/APP/DATA and a transit firewall cluster to inspect inter-zone traffic; supplement with host firewalls on DATA workloads needing intra-subnet isolation.

**Rationale:** maintains clean per-zone routing with centralized logs/policies between zones, while host enforcement stops lateral movement invisible to the central firewall.

**Trade-offs:** higher VRF/route-import management complexity, added firewall latency, demands HA and rulebase ops maturity. Route leaks, failover, and IPv6 risks are elevated into mandatory test cases.

**Acceptance criteria:** USER → App01:443 succeeds, USER → DB01:5432 is DENIED at the intended point, APP → DB01:5432 is allowed from authorized sources; GUEST/PARTNER cannot hit DATA/MGMT; post-failover negative tests keep passing and logging continues receiving data. Benchmarks must be measured in the target deployment environment rather than copying lab figures into production.

## 20. Comprehensive Practical Exercise

### 20.1. Prompt: USER–APP–DATA–CLOUD Boundaries

An organization has five zones: USER 10.40.10.0/24, APP 10.40.30.0/24, DATA 10.40.40.0/24, MGMT 10.40.50.0/24, and CLOUD-APP 10.60.30.0/24. The network currently uses a core L3 switch with inter-VLAN routing; an Internet edge firewall exists, yet inter-VLAN traffic is not forced through a segmentation firewall.

**Requirements:**

1. USER may reach only App01 TCP/443, never DB01 directly.
2. APP may reach DB01 TCP/5432, scoped to exact workloads.
3. CLOUD-APP reaches App01 via controlled hybrid transit; cannot reach MGMT.
4. Administrators reach MGMT via bastion/VPN and AAA, never directly from USER.
5. Include matching IPv6 policies if dual-stack is enabled.
6. When one link/firewall fails, no out-of-policy USER → DATA path may open.

**Deliverables:** current and target topology diagrams, threat model, flow matrix, enforcement plan, ADR, route tables, test plan, illustrative logs/captures, and rollback plan.

### 20.2. Scenario A — Route Leak During Failover

Post-failover, USER loses App01 connectivity yet gains reachability to DB01. Identify which route/VRF/policy shifted; inspect forward paths, return paths, and logs. Strong answers deliver a narrow fix, preserve evidence, and re-run both positive and negative tests.

### 20.3. Scenario B — IPv6 Policy Bypass

IPv4 USER → MGMT is properly DENIED by rules, yet IPv6 SSH still connects. Identify IPv6 enforcement boundaries, listening interfaces, local-in policies, routes, and testing steps; never claim the management network is isolated while this gap remains.

### 20.4. Scenario C — Direct Cloud Transit Route

CLOUD-APP reaches App01, yet the cloud inspection firewall logs nothing while the on-prem firewall sees the NAT gateway source. Inspect spoke/transit route tables, NAT mappings, attachments, and cloud flow logs to check for inspection bypass. Successful traffic never proves it followed the intended policy path.

### 20.5. Scenario D — Negative Test Timeout

A tester from USER connects to DB01:5432, times out, and reports PASS. The firewall saw zero packets, and DB01 had no listener running. Explain why this is **INCONCLUSIVE**, what data is missing, and which test must be re-run.

### 20.6. 100-Point Rubric

| Competency | Max points | Evidence |
|---|---:|---|
| Zone/asset/flow modeling | 15 | Assets, owners, classification, and matrix |
| Threat model and bypass paths | 15 | Route leaks, L2/overlays, NAT, IPv6, failover |
| Architecture choice with trade-offs | 20 | ADR comparing options and clear selection |
| Routing/policy/identity | 20 | Forward/return routes, enforcement points, ACL/AAA/mTLS |
| Allow/deny and availability testing | 15 | Logs/captures, rule IDs, failover tests |
| Monitoring and incident response | 10 | Telemetry, alerts, triage, remediation owners |
| Rollback and handover docs | 5 | Change plan, recovery, residual risks |
| **Total** | **100** | Graded on verifiable evidence, not drawings alone |

## 21. Common Mistakes in Architectural Decisions

| Mistake | Consequence | Mitigation |
|---|---|---|
| Assuming VLAN separation secures traffic | Core L3 still routes between VLANs | Enforce mandatory policy traversal, negative tests |
| Firewall present yet routes bypass it | Firewall misses portions of traffic | Check FIB/VRF and all alternate paths |
| Blocking only one direction | Session state or apps break | Analyze return paths, callbacks, and ACL types |
| Using subnet-wide allow-all | Lateral movement across multiple assets | Narrow by app/service identity |
| Ignoring management local-in | Firewall/router interfaces stay exposed | Local-in ACLs, bastions, AAA |
| Ignoring NAT/proxies | Cannot trace source endpoints | Timestamped NAT/session/proxy mappings |
| Testing only IPv4 | IPv6 reachability stays open | Dedicated IPv6 testing and security policies |
| Treating traceroute as sufficient | ICMP may follow different paths | Policy logs, FIB, and real packet captures |
| Ignoring same-subnet traffic | Intra-zone lateral movement skips L3 firewalls | Microsegmentation, host policies |
| Picking central firewalls without capacity checks | Latency spikes and bottlenecks | Measure throughput with inspection on, HA |
| Skipping DENY tests on failover | Backup routes open unauthorized paths | Test both allow and deny after path switches |
| Ignoring DNS/mTLS | Right IP yet wrong service or identity | Verify resolvers and L7 authentication |
| Ignoring log health | No alerts while traffic keeps flowing | Monitor ingest and sensor availability |
| Missing ADRs and owners | Policy drift, stale exceptions linger | Document decisions, reviews, and regression tests |

## 22. Architecture Acceptance Checklist

- [ ] Classified zones and assets; identified owners and business requirements.
- [ ] Flow matrix specifies source, destination, protocol, port, identity, direction, and expected state.
- [ ] Threat model covers lateral movement, route leaks, NAT, overlays, IPv6, and backup paths.
- [ ] Every protected inter-zone flow crosses enforcement points **on the actual data path**.
- [ ] Forward and return paths mapped across routes/VRFs, PBR, NAT, VPN, and cloud transit.
- [ ] No overly broad rules/subnet routes bypass or shadow security policies.
- [ ] Protected management plane, DNS egress, VPN/partner links, Wi-Fi/IoT, and cloud touchpoints.
- [ ] Evaluated host/CNI microsegmentation needs for intra-subnet/workload traffic.
- [ ] Positive tests verify valid app functionality, not merely TCP connect.
- [ ] Negative tests prove policies actually block at the intended boundaries.
- [ ] Verified IPv4/IPv6, NAT, L7 policies, and new/existing session states where relevant.
- [ ] Captures/logs include UTC timestamps, rule IDs, sessions, routes, and evidence IDs.
- [ ] Failover tests preserve policies, logging, availability, and performance targets.
- [ ] Rollout plan, backups, rollback, approvers, and stop conditions are defined.
- [ ] ADR states options, trade-offs, residual risks, owners, and review schedule.
- [ ] FAIL, INCONCLUSIVE, or NOT RUN cases are transparently logged with follow-up steps.

**Conclusion:** protecting inter-zone traffic paths is a decision spanning **topology, routing, identity, policy, and operations**, verified across both permitted traffic and traffic that must be blocked. A firewall rule only holds value when in-scope traffic actually traverses it; a network path is trustworthy only when backup routes, observability data, and recovery mechanisms are equally designed, tested, and documented.
