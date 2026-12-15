# Physical network and logical network

An enterprise may use the same fiber cabling, switches, and Wi-Fi access points to serve employees, guests, internal applications, and database servers. Devices share **physical** infrastructure yet are organized into multiple **logical** networks with different paths, addressing, and access policies. Understanding both views is essential for designing proper network segmentation, analyzing real traffic, and deciding where to place defensive layers.

Within the **Network Models** chapter of **SECURITY_NETWORK_SECURITY**, this lesson explains how physical topology relates to logical topology, and how firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, and network defenses apply across physical, virtualized, and cloud infrastructure. The goal is not merely naming the two models, but being able to answer: *where does a packet actually travel, where is it allowed to go, and what enforces that boundary?*

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **physical network/topology** from **logical network/topology** by components, purpose, and observation methods.
2. Draw both diagrams for the same system, identifying shared hardware and logically separated connectivity domains.
3. Explain the relationships among switch ports, VLANs, subnets, routing, firewall zones, VRFs, VPNs, VXLAN, and cloud virtual networks.
4. Trace a user-to-service access flow along both its physical transport path and its logical path.
5. Design a minimal connectivity matrix and verify network segmentation, including lateral (*east–west*) paths.
6. Troubleshoot by layer, avoiding mistaking cable/port faults for routing, DNS, firewall, authentication, or authorization failures.

## 2. Two views of the same system

### 2.1. What is a physical network?

A **physical network** describes real hardware and transmission media: copper cables, fiber optics, radio waves, patch panels, switches, routers, firewall appliances, access points, NICs, servers, virtualization hosts, racks, power feeds, and carrier circuits. **Physical topology** answers questions such as:

- Which port on which access switch is a computer plugged into? Which uplinks connect the switch to distribution/core?
- Is the link wired or wireless? Does it run over fiber, media converters, intermediate gear, or a specific WAN circuit?
- Which components share the same appliance, cable, power source, or physical location?
- If one fiber cut, switch failure, or rack power loss occurs, which services go down?

Physical networking includes wireless media: Wi-Fi relies on radio frequencies, channels, AP placement, transmit power, and coverage zones. It does not always look like a purely cabled graph.

### 2.2. What is a logical network?

A **logical network** describes how devices and workloads are grouped, addressed, routed, and permitted to communicate. **Logical topology** shows broadcast or routing domains, virtual links, and policy boundaries regardless of which physical hardware hosts the resources.

For example: two laptops connected to the same access point may belong to two SSIDs mapped to two different VLANs; two VMs on the same hypervisor may sit in two separate virtual networks; a microservice across two physical hosts may belong to the same overlay network. Those cases share **physical links** while having **distinct logical organization**.

Common logical elements include: MAC addresses and link-layer Ethernet domains, VLANs, IP addresses/subnets, routing tables, VRFs, virtual switches, VXLAN/overlays, VPN tunnels, VPCs/VNets, route tables, security groups, ACLs, Kubernetes pod/service networks, and segmentation policies.

### 2.3. Logical topology differs from a security boundary

Placing two systems in **two subnets** or **two VLANs** defines connectivity domains and potential enforcement points; it **does not guarantee** they cannot reach each other. If a router routes between two subnets without filtering, they can still communicate. Conversely, two applications in the same subnet can be isolated using host firewalls or workload policies.

Therefore, distinguish:

- **Logical partitioning:** which address spaces and transport domains is the system divided into?
- **Trust boundary:** between which domains do assumptions about identity, privilege, or data sensitivity change?
- **Enforcement point:** which firewall, switch ACL, cloud security group, host firewall, service mesh policy, or application actually blocks unauthorized access?

A secure network design must explicitly define all three.

## 3. Quick comparison

| Criterion | Physical network | Logical network |
|---|---|---|
| Objects represented | Devices, ports, cables, radio links, locations | VLANs, subnets, routes, zones, tunnels, virtual networks, policies |
| Core question | "Where is it plugged in / linked?" | "Who can talk to whom and via what path?" |
| Typical units | Switch, router, AP, NIC, fiber, rack, uplink | L2 broadcast domain, L3 network, VRF, VPC, overlay, security policy |
| Typical changes | Moving cables, replacing switches, adding uplinks | Changing VLANs, routes, IPs, ACLs, virtual networks, or tunnels |
| Characteristic faults | Link down, bad transceiver, Wi-Fi interference, power loss | Wrong VLAN, missing route, DNS error, firewall drop, overly broad policy |
| Characteristic security | Locked racks, port security, rogue-device blocking, redundancy | Least privilege, segmentation, IAM, ACLs, TLS/mTLS, logging |
| Observability | Rack/cable diagrams, LLDP, interface status, optical levels, RF surveys | MAC/ARP/ND tables, VLAN tables, FIB/routes, flow logs, firewall logs, service policies |
| Risk when misread | Missing shared failure points, real cables, or wireless paths | Assuming "same switch = same privilege" or "different subnet = already secure" |

The two models are **not mutually exclusive**; every design needs both for operations and security verification.

## 4. Example: two diagrams of the same office

Suppose an enterprise has an Internet link, a firewall, one distribution switch, one access switch, two access points, and two servers running applications and a database. Employees and guests connect via Wi-Fi, while guests must not reach internal server networks.

### 4.1. Physical diagram

```mermaid
flowchart TB
    I["ISP circuit"]
    F["Firewall / router"]
    D["Distribution switch"]
    A["Access switch"]
    AP1["Access point 1"]
    AP2["Access point 2"]
    PC["Employee desktop (Ethernet)"]
    H1["Host / hypervisor A"]
    H2["Host / hypervisor B"]
    M["Employee laptop (Wi-Fi)"]
    G["Guest phone (Wi-Fi)"]

    I --- F
    F ---|"Uplink"| D
    D --- A
    D --- H1
    D --- H2
    A --- PC
    A --- AP1
    A --- AP2
    AP1 -. "Radio" .- M
    AP1 -. "Radio" .- G
```

The diagram shows that one AP serves both user groups and both servers attach to the same distribution switch. It highlights **shared failure points** and links needing redundancy, but does not tell us who may access the database.

### 4.2. Logical diagram

Suppose the network is divided into the following zones (addresses are private illustrative examples; replace with real addressing plans):

| Logical zone | VLAN | Illustrative subnet | Purpose |
|---|---:|---|---|
| Employee | 10 | `10.20.10.0/24` | Authenticated employee devices |
| Guest | 20 | `10.20.20.0/24` | Guest Internet access, blocked from internal resources |
| Application | 30 | `10.20.30.0/24` | APIs and application services |
| Database | 40 | `10.20.40.0/24` | Databases; accept only necessary connections |
| Management | 99 | `10.20.99.0/24` | Controlled infrastructure management |

```mermaid
flowchart LR
    NET["Internet"]
    FW["Firewall / routing + policy"]
    E["VLAN 10: Employee"]
    G["VLAN 20: Guest"]
    APP["VLAN 30: Application"]
    DB["VLAN 40: Database"]
    MGMT["VLAN 99: Management"]

    G -->|"DNS/HTTPS to Internet"| FW
    E -->|"App HTTPS"| FW
    FW -->|"Permitted HTTPS"| APP
    APP -->|"Permitted TCP 5432"| FW
    FW --> DB
    MGMT -->|"Permitted admin path"| FW
    FW --> NET
```

Arrows show **intended flows**, not a guarantee that every packet passes through the same firewall: actual paths depend on default gateways, SVIs, routes, and policies in the infrastructure. If inter-VLAN routing occurs directly on an L3 switch, ACLs or equivalent policies must be enforced on that switch, or sensitive flows steered through a firewall for inspection.

A single physical switch can forward traffic for all five VLANs concurrently. Logically, these are five groups requiring distinct policies. Creating VLANs does not automatically mean "a firewall exists" between them.

### 4.3. Physical ↔ logical mapping

| Physical resource | Logical configuration | Security notes |
|---|---|---|
| Port connecting employee desktop | Access port VLAN 10 | Lock down port config; consider 802.1X/NAC |
| Port connecting AP | Trunk/mapping VLANs 10 and 20 if supported | Employee and Guest SSIDs must map to separate domains |
| Access ↔ distribution switch uplink | Trunk carrying permitted VLANs | Prune VLAN list; check native VLAN and both ends |
| Hypervisor physical NIC | Virtual switch/uplink serving VM networks | Govern port groups, VLAN tags, uplinks, and change rights |
| App server NIC | VLAN 30; IP in application subnet | Open only required ports from matching sources |
| Data server NIC | VLAN 40; IP in data subnet | No public ingress; DB uses least-privilege accounts |
| Switch/firewall/hypervisor mgmt port | Management VLAN 99 or dedicated mgmt network | Restrict devices, users, protocols, and auditing |

When implementing, document the **policy owner** for each flow: central firewall, switch ACL, cloud security group, or host firewall. Never assume a flow is blocked just by looking at VLAN names.

## 5. VLAN, subnet, and routing: three easily confused concepts

### 5.1. VLAN: grouping at the data link layer

A **VLAN (Virtual LAN)** normally creates separate logical Ethernet domains across one or more switches. In 802.1Q Ethernet, frames carry a VLAN tag over trunk links. An **access** port normally binds untagged frames from one device to a fixed VLAN; a **trunk** port carries multiple configured VLANs.

In standard operation, Layer 2 broadcast frames in one VLAN are not forwarded into another VLAN. However, routing devices or special bridging can connect domains, and misconfigured trunks/ports break intended isolation.

Check: which VLANs are allowed on trunks, port/SSID/VM-to-VLAN mappings, native/untagged VLAN settings, loop prevention such as STP where appropriate, and switch admin permissions. **A VLAN tag is not a user's security identity.**

### 5.2. Subnet: partitioning IP addresses

An **IP subnet** defines a set of addresses and network prefix, such as `10.20.30.0/24`. Devices use addresses, prefixes, and routing tables to decide whether a destination is on-link or requires a gateway. In typical Ethernet deployments, one VLAN maps to one IP subnet for manageability, **but the two concepts are not identical**.

- One VLAN can hold multiple IP subnets (though rarely a recommended design).
- One IP network can span multiple physical links via suitable L2/overlay mechanisms.
- Identical IP prefixes in two different VRFs can operate independently because each VRF holds its own routing table.
- Matching `/24` masks on paper does not prove two devices share an L2 domain; verify the actual path and configuration.

A subnet does not by itself prevent a host in another subnet from reaching a target. That decision belongs to routing and security policy.

### 5.3. Routing: connecting logical IP domains

A **router** or **Layer 3 switch** forwards packets between IP networks according to routing tables and applicable rules. **Inter-VLAN routing** lets a host in VLAN 10 reach a service in VLAN 30 if both a route and an allowing policy exist. Thus:

1. **VLAN** answers "which L2 domain does this frame belong to?"
2. **Subnet/route** answers "where does an IP packet go to reach the destination network?"
3. **Firewall/ACL/IAM** answers "is that source permitted to access that destination and function?"

**NAT** changes address/port mappings in a flow; NAT is not a complete authorization mechanism and is not synonymous with a firewall. Never infer from "no public IP" that a system cannot be reached via peering, VPN, proxy, NAT/forwarding, or a compromised workload.

### 5.4. VRF: separating routing domains

**VRF (Virtual Routing and Forwarding)** creates multiple logical routing tables on the same router/switch. Two tenants can use identical private address spaces in separate VRFs depending on design. Communication between two VRFs requires route leaking or an intermediate device. Uncontrolled route leaking defeats separation.

VRF separates **networks and routing paths**; requirements for authentication, encryption, and application authorization still stand.

## 6. Underlay and overlay: virtual networks atop physical infrastructure

In data centers and clouds, an **underlay network** typically provides IP reachability between physical devices or tunnel endpoints. An **overlay network** creates logical connectivity atop the underlay via encapsulation. For instance, VXLAN carries Ethernet frames of a logical network over IP infrastructure and uses VNIs to identify overlay segments.

```mermaid
flowchart TB
    subgraph OVERLAY["Overlay: logical application network"]
        V1["VM A / segment X"]
        V2["VM B / segment X"]
    end
    subgraph UNDERLAY["Underlay: physical IP infrastructure"]
        T1["VTEP on Host A"]
        R1["Underlay switch / router"]
        R2["Underlay switch / router"]
        T2["VTEP on Host B"]
    end
    V1 --> T1
    T1 -->|"VXLAN tunnel over IP"| R1
    R1 --> R2
    R2 --> T2
    T2 --> V2
```

In modern deployments, EVPN can serve as a control plane distributing endpoint reachability for VXLAN. That is an operational mechanism distinct from security policy: **having a separate VNI does not replace firewalls, ACLs, or identity checks**.

**Common operational issues:**

- Insufficient MTU for encapsulation headers, causing large flows to fail while small pings pass.
- Underlay routes exist while overlay fails due to VTEPs, control plane, VNI mapping, or policy.
- Overlay misconfiguration leaks traffic or reachability across tenants unexpectedly.
- A single physical switch/uplink fault disrupts multiple logical networks riding on it.
- Underlay and overlay telemetry must be correlated; inspecting only one layer misses context.

**VPNs** also build logical paths over other infrastructure: IPsec/WireGuard tunnels or similar solutions link remote sites. Goals, cryptographic guarantees, and routing policies vary by VPN. An active tunnel does not mean every user or device inside is authorized to reach the entire target network.

## 7. Logical networks in Wi-Fi, cloud, and Kubernetes

### 7.1. Wi-Fi: one AP, multiple logical domains

One AP can broadcast two SSIDs, such as `Corp` and `Guest`, using the same radio hardware, band, and uplink. Each SSID can map to a different VLAN, policy, or tunnel. Employees may use WPA2/WPA3-Enterprise with 802.1X/EAP and RADIUS; guests may join an isolated network with client isolation and Internet-only policy.

However, **an SSID is not a strong security boundary by itself**. Inspect how the AP/controller bridges or tunnels traffic, which VLANs sit on the uplink, inter-network ACLs/firewalls, and whether guests can reach internal assets or peer guests. Physically, both groups still share RF spectrum and AP capacity, so interference or overload can affect both.

### 7.2. Cloud: VPC/VNet atop provider-managed physical infrastructure

In the cloud, users rarely see underlying switches or cables; they design VPCs/VNets, subnets, route tables, internet/NAT gateways, peering, transit gateways, firewalls, security groups, and network ACLs using provider services. A VPC or VNet is a **logical network domain** atop shared physical infrastructure isolated by the provider.

Example of a common application architecture:

| Resource group | Network placement | Expected access path |
|---|---|---|
| Public load balancer | Public subnet/entry point per design | Receives HTTPS from Internet |
| Application service | Private subnet | Accepts traffic only from load balancer and permitted services |
| Database | Dedicated private subnet | Accepts DB connections only from application service |
| Management | Identity- and privilege-controlled admin path | No arbitrary SSH/RDP from Internet |

Calling a subnet "private" mostly describes routing/public exposure in design; it **does not replace** security groups, IAM, DB policies, and application verification. Peering, site-to-site VPNs, other gateways, or outbound paths can introduce extra paths to review. Features and rules differ across AWS, Azure, GCP, and individual services: verify against the active platform.

### 7.3. Kubernetes: pod networks and service abstraction

Pods receive IP addresses via the CNI and can be scheduled across many physical nodes, while a **Service** provides a stable logical address/name forwarding to healthy endpoints. A Kubernetes namespace is an object organization and scoping unit; **it is not a network barrier**. `NetworkPolicy` defines permitted flows among pods/namespaces/IPs, though enforcement depends on the CNI and other active policies.

For example, two pods on the same node can belong to different privilege tiers; two pods on different nodes can communicate over an overlay on top of the underlay. Conversely, `hostNetwork`, host-level access, egress, and non-CNI paths may require extra controls. Verify service-to-service security (mTLS, identity, authorization) alongside network reachability.

## 8. Tracing one flow through both models

Consider an employee on Wi-Fi accessing `https://orders.example.test` to check an order. The system includes a DNS resolver, HTTPS gateway, Order API, and PostgreSQL.

**Phase 1 – Physical link:** the laptop communicates over Wi-Fi radio to an AP. Frames travel over Ethernet uplinks and switches to the routing/firewall device. RF interference, a powered-off AP, or a severed trunk breaks connectivity even if every logical route and policy is right.

**Phase 2 – Joining the logical network:** successful 802.1X authentication assigns the client to the Employee VLAN per policy. The client obtains IP/gateway/DNS via DHCP or another config method. If assigned to the Guest VLAN instead, internal app access should be legitimately blocked.

**Phase 3 – Name resolution:** the client queries DNS for `orders.example.test`. Answers and DNS paths depend on design (internal DNS, split-horizon, secure resolver, DNS over HTTPS, etc.). Successful resolution proves only that the name mapped to an address via the active resolver; **it does not prove** the endpoint is a trusted service.

**Phase 4 – Routing and connectivity:** the client checks routes and sends packets via its gateway if the target is off-link; the gateway/firewall checks source, destination, port, and connection state. Depending on topology, HTTPS traverses the Internet or a private path to the reverse proxy/load balancer. Verify the real path rather than guessing from zone names.

**Phase 5 – TLS and identity:** TLS protects data in transit and lets the client verify the server via its certificate per configuration. The gateway/API authenticates the user or token. An encrypted connection from an employee IP can still carry malicious requests, so input validation and authorization remain mandatory.

**Phase 6 – East–west to backend:** the gateway forwards requests to the Order API per application-zone policy. The API uses a scoped DB connection to read the order. Each hop may run on different VM hosts, containers, overlays, or the same physical server; protect east–west traffic at every hop.

**Phase 7 – Data access decision:** the API checks whether the user is authorized to read that specific order. This is an **application-layer logical boundary**; VLANs and subnets cannot enforce record-ownership logic.

**Phase 8 – Observability:** correlate Wi-Fi/AP telemetry, switch interface counters, routing tables, firewall logs, DNS logs, flow logs, and application traces by timestamp and request ID. A user-reported "page won't load" error can originate at any of these layers.

### Illustrative matrix for valid flows

| Source | Destination | Illustrative port/protocol | Desired policy | Where to verify |
|---|---|---|---|---|
| Employee VLAN | Approved DNS resolver | UDP/TCP 53 or secure DNS per design | Only to chosen resolver | ACL/firewall, DNS logs |
| Employee VLAN | HTTPS gateway | TCP 443 | Allow; require TLS and user auth | Firewall, gateway, app |
| Guest VLAN | Internal HTTPS gateway | TCP 443 | Deny if employee-only app | Firewall/ACL and app auth |
| Guest VLAN | Internet | HTTPS/DNS per policy | Controlled allow | Edge firewall/NAT/DNS |
| Gateway | Order API | TCP 8443 | Gateway source only; TLS/mTLS where suitable | SG/ACL and service auth |
| Order API | PostgreSQL | TCP 5432 | API only; dedicated DB auth/role | Network policy + DB |
| Employee VLAN | PostgreSQL | TCP 5432 | Deny direct access | Firewall/ACL |
| Management zone | Managed devices | SSH/HTTPS as needed | MFA, RBAC, audit, approved sources | IAM/ZTNA/bastion, host ACL |

Ports are illustrative only; substitute real ports and protocols. Each row needs a policy owner, unambiguous source/destination, and tests for both permitted and blocked flows.

## 9. Connecting to network security: threats at each layer

A network model helps security only when you know what an attacker can control and what happens when a boundary is not enforced.

| Scenario | Physical perspective | Logical / behavioral perspective | Controls and evidence needed |
|---|---|---|---|
| Plugging a rogue device into a wall jack | Jack, access switch, live port | Which network is it assigned to and what can it reach? | 802.1X/NAC, port management, logging |
| Guest accesses a file server | Shares the same AP/uplink | VLAN/ACL/gateway misconfigured wide or missing policy | SSID→VLAN mapping, routes/ACLs, negative tests |
| Compromised VM scans other VMs | VMs may share or sit on different hosts | Overly broad east–west reachability | Microsegmentation, host firewalls, IDS/flow logs |
| Office-wide Internet outage | ISP link, firewall, or power lost | Do route failover, DNS, and policies work after failover? | Redundancy, interface/BGP/health monitoring |
| Cross-tenant data access | Tenants may share physical hardware | Wrong routing/segmentation or missing API authorization | Proper VRF/VNI/SG; tenant-scoped authz |
| Connections drop as payload size grows | Physical link stays up | Overlay/tunnel encapsulation exceeds MTU / broken PMTUD | End-to-end MTU checks, counters, captures |
| Workload requests cloud metadata | No physical cable changed | Egress route/policy permits crossing unintended boundary | Block sensitive targets, anti-SSRF, egress logs |
| Attack against DNS resolver | Source stays on Wi-Fi/Ethernet | Forged/altered answers or weak resolver policy | DNS policy, source checks, DNSSEC where suitable, logging |

**STRIDE** prompts systematic questions along every path: *Spoofing*, *Tampering*, *Repudiation*, *Information disclosure*, *Denial of service*, and *Elevation of privilege*. For instance, a guest device on the same AP cannot directly impersonate an employee; the concrete risk arises if SSID/VLAN mapping, device auth, routing, and policies fail to enforce isolation.

### Defense in depth aligned to topology

- **Physical layer:** room/rack access controls, cable and port protection, backup power, redundant gear/links, AP/switch health monitoring.
- **Link layer:** 802.1X/NAC authentication, VLAN assignment, trunk pruning, loop protection, and L2 attack mitigations supported by switches.
- **Network layer:** subnets/routing/VRFs, firewalls, ACLs, internal segmentation, VPN and egress controls, IPsec where needed.
- **Transport/application layer:** TLS/mTLS, principal authentication, resource authorization, input validation, API policies, and audit logs.
- **Detection and response layer:** IDS/IPS, flow logs, anomaly detection, asset inventory, and regular path testing.

No layer compensates for every misconfiguration at another layer. For example, TLS encryption protects traffic contents but does not stop a service from calling the wrong target; VLANs constrain L2 broadcast scope but do not verify whether a user may view a record.

## 10. Observing and debugging in order

When users report "the network can't reach the API," inspect across both diagrams and record verifiable findings.

### 10.1. Recommended sequence

1. **Asset and timestamp:** identify client, SSID/port, target hostname/IP, protocol/port, time, and recent changes.
2. **Physical/link:** check power, NIC/interface state, Wi-Fi RSSI/link quality, CRC errors, uplinks, and intermediate gear health.
3. **L2/logical membership:** which VLAN was the client placed in? Are access/trunk configs right? How does the AP map SSID to VLAN? Is the MAC learned on the expected port?
4. **L3/routing:** IP address, subnet mask/prefix, gateway, routes, VRF, route tables, return paths? Any NAT changes?
5. **Name resolution:** what IP did the name resolve to, which resolver answered, is split DNS or a proxy involved?
6. **L4/network policy:** test TCP to the exact port; check firewall/ACL/SG/NetworkPolicy/host firewall and session state. Remember asymmetric routing can trigger stateful firewall drops.
7. **TLS/auth/application:** check certificates, hostname, TLS handshake, HTTP status codes, auth/authz logs, service and DB health.
8. **Correlate telemetry:** use timestamps and correlation IDs to isolate the exact failing hop; never loosen network-wide ACLs just "to test quickly."

### 10.2. Observation commands (Linux, run on authorized systems)

```bash
# View interfaces, addresses, and routing tables on the current host
ip -br link
ip -br addr
ip route
ip -6 route

# Check DNS resolution and application connectivity
getent ahosts orders.example.test
curl -v --connect-timeout 5 https://orders.example.test/health

# Check TCP port with an available host tool
nc -vz -w 3 orders.example.test 443

# If a Linux bridge uses VLAN filtering, inspect VLAN port mappings
bridge vlan show
```

A `curl` result showing a TLS/HTTP response proves traffic passed through the corresponding layers, yet does not prove other paths are secure. A failed `ping` does not prove a host is down: ICMP may be blocked while HTTPS works. A route visible on the source host does not prove policies at every intermediate hop permit packets to reach the target.

On managed switches, inspect interface status, MAC address tables, VLAN membership, LLDP neighbors, and counters per vendor syntax. In the cloud, inspect VPC flow logs, route tables, security groups, and network ACLs. For overlays, also check tunnel/VTEP state, VNIs, MTU, and workload policies; for Wi-Fi, inspect 802.1X/RADIUS outcomes and VLAN assignment. Packet captures should run only at authorized vantage points while minimizing collection of sensitive data.

### 10.3. Quickly distinguishing symptoms

| Symptom | Hypothesis to check first | Do not jump to |
|---|---|---|
| Interface `DOWN`, no AP signal | Cable, power, transceiver, RF/SSID | "The firewall is blocking it" |
| Connected to Wi-Fi but wrong IP range | VLAN assignment, DHCP, 802.1X policy | "AP is fine so the network is right" |
| DNS returns wrong IP | Resolver, records, split-horizon/cache | "TCP 443 on the server is broken" |
| DNS right, TCP times out | Route, ACL, SG, service listener, return path | "The API denied permission" |
| TCP succeeds, TLS fails | Certificate/hostname, TLS policy, proxy | "Subnets aren't routing" |
| HTTP 401/403 | Authentication, token, authorization, gateway policy | "Uplink is down" |
| Only large packets fail | MTU/PMTUD, tunnel, fragmentation/encapsulation | "The app is completely unreachable" |

## 11. Designing segmentation: from diagrams to policy

This workflow applies to LANs, data centers, or the cloud:

**Step 1 – Inventory and label assets.** List clients, network gear, workloads, data stores, environments, owners, and sensitivity levels. Include IPs/hostnames, VLANs/VPCs, physical locations, DNS/NTP dependencies, and admin paths.

**Step 2 – Draw the physical topology.** Mark ISPs, cables/uplinks, switches/routers/firewalls, APs, hosts, power feeds, and redundant paths. Identify shared components across multiple zones.

**Step 3 – Draw the logical topology.** Mark VLANs/subnets, VRFs, route tables, security zones, overlays/tunnels, network identities, gateways, DNS, and service-to-service paths. Include outbound and east–west flows.

**Step 4 – Build a connectivity matrix.** Each row specifies source, destination, protocol/port, business purpose, identity, enforcing policy, and test case. Default-deny connections lacking clear justification.

**Step 5 – Place policies at the right points.** If inter-VLAN routing runs on an L3 switch, enforce controls there or force traffic through a suitable firewall. If microservices communicate directly in a cluster, add network policies and workload identity. In cloud, audit all peering, gateways, and routes omitted from simplified diagrams.

**Step 6 – Test in reality.** Run both positive tests (valid flows succeed) and negative tests (unauthorized flows fail). Test from multiple sources, across IPv4/IPv6 if deployed, and across failover paths.

**Step 7 – Monitor drift.** After changes to VLANs, SSIDs, routers, firewall rules, virtual infra, or cloud topology, reconcile live config with diagrams and test outcomes; retain change evidence and logs.

### Two illustrative tests

**Positive test:** an employee laptop authenticates via 802.1X into the Employee VLAN, gets the right IP/DNS/gateway, reaches the HTTPS gateway, the gateway calls the Order API, the Order API queries the DB with scoped privileges, and data returns to an authorized account.

**Negative test:** a guest device in the Guest VLAN or an unauthorized pod tries opening a TCP connection to the DB; the connection is blocked by network policy. If the guest can still open TCP to the DB and only gets rejected by a DB login failure, then **DB authentication worked, but network segmentation policy failed**.

This is why every layer must be verified independently rather than relying on "login failed."

## 12. Common misconceptions

**"Same switch means same network."** A switch can carry many VLANs or VRFs/virtual networks at different layers. To know if two hosts share an L2 domain, inspect port membership and forwarding config.

**"Different VLANs cannot communicate."** Routers/L3 switches can route between VLANs. Check routes and ACLs/firewalls to know whether communication is permitted.

**"Same subnet means no security boundary exists."** Host firewalls, network policies, IAM, and application authorization can still isolate access within the same subnet. Conversely, being in the same subnet does not guarantee reachability.

**"Cloud networks have no physical topology."** Cloud still runs on physical hardware, links, and fault domains; providers abstract away details. Designs must account for availability zones, regions, private circuits, and shared infrastructure limits.

**"VPN created a private network, so everything inside is trusted."** A VPN supplies logical connectivity with channel protection per solution. User identity, device posture, per-service authorization, and auditing must still be enforced.

**"Having VLANs/NetworkPolicies handles all security."** Segmentation narrows connectivity and lateral movement, but does not prevent data bugs, missing API authorization, leaked tokens, DNS abuse, or excessive admin privileges.

## 13. Scenario exercise

**Prompt:** a company has 60 employees, guest Wi-Fi, two hosts running six app VMs, one DB server, and a VPN for remote staff. Everything currently shares one subnet; VMs on both hosts share a switch. Some employee machines can connect directly to the DB. The company needs a new staging environment without allowing staging to reach the production DB.

Complete:

1. Draw **a physical diagram** showing the access point, switches, uplinks, firewall, two hosts, DB, and VPN path.
2. Draw **a logical diagram** with at least Employee, Guest, Application Production, Database Production, Staging, and Management. Choose suitable VLANs/subnets or virtual networks and note where inter-zone routing happens.
3. Build an **allowlist matrix** across zones covering at least HTTPS to the application, DB access from the production API, required DNS, and authenticated admin access.
4. Identify three paths that must be blocked: Guest → Production DB, Employee → Production DB direct, Staging → Production DB.
5. Describe two tests — one positive and one negative — and explain why testing "the DB rejects the password" does not prove network isolation.

**Suggested solution:** physical switch/uplink infrastructure can remain shared while separating VLANs/port groups and subnets per group. Default gateways/inter-VLAN routing must enforce policy, not merely route. Guest reaches only Internet per need; production API connects to production DB on the required DB port; staging has no route/policy to production DB; management traverses identity-aware access/VPN plus MFA and roles. Verify TCP connections are blocked at the network layer from unauthorized sources, then verify app/DB auth and authorization from authorized sources.

### Self-check questions

1. Must two VMs on the same hypervisor in different VLANs be able to communicate? **No.** Communication depends on virtual switches, routing, and policy.
2. Can one VLAN span multiple physical switches? **Yes**, when L2/overlay infrastructure and trunks are configured accordingly.
3. Can two different VLANs reach each other? **Yes**, if inter-VLAN routing and allowing policies exist.
4. How does a VLAN differ from a subnet? A **VLAN** is an L2 logical domain; a **subnet** is an L3 IP address partition; they commonly map 1-to-1 yet are distinct concepts.
5. Does moving a service to a private subnet guarantee data security? **No.** Inspect all routes, security policies, service identities, authorization, egress, and monitoring.
6. Why maintain both physical topology and logical topology? **Because** one reveals connectivity/shared failure points while the other reveals reachability and policy boundaries; both are needed to explain and verify a real flow.

## 14. Knowledge summary

**Physical networks** describe the real gear and media carrying traffic. **Logical networks** describe how traffic is grouped, addressed, routed, and governed across that infrastructure. One physical topology can serve many logical topologies; one logical network can span many switches, hosts, or geographic regions.

To build secure network architectures, always connect three questions: **where is the device physically connected → which logical domain and route does the packet follow → which policy actually blocks or permits it?** Only when those answers are captured in diagrams, flow matrices, inspectable configs, and test results does network segmentation become a reliable, maintainable defense.

**Key terms to remember:** physical topology, logical topology, VLAN, subnet, routing, inter-VLAN routing, VRF, underlay, overlay, VXLAN, VTEP, VPC/VNet, security zone, firewall/ACL, microsegmentation, ingress/egress, east–west traffic, and trust boundary.
