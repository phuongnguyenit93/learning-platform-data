# Overlay network and underlay network

In modern networked systems, the path an application **sees** does not necessarily match the path physical hardware **actually uses to forward packets**. A virtual machine in rack A and a virtual machine in rack B can be placed on the same logical network even if the two racks connect through multiple routers. Likewise, a branch office can reach headquarters applications over a VPN tunnel running across the Internet.

Two concepts explain these architectures: **underlay network** (the underlying transport network) and **overlay network** (the logical network built on top of the transport). Within **SECURITY_NETWORK_SECURITY**, what matters is not only whether packets travel from source to destination, but also **who can establish tunnel paths, at which layer data is protected, where segmentation policies are enforced, and which layer must be observed during an incident**.

## Learning objectives

After completing this lesson, you will be able to:

1. Distinguish underlay from overlay by function, addressing, routing scope, and observability.
2. Describe how packets are encapsulated, routed across the underlay, and decapsulated at tunnel endpoints.
3. Explain the roles of tunnel endpoints, VTEPs, VNIs, the control plane, and the data plane in VXLAN/EVPN networks.
4. Recognize the difference between **logical connectivity**, **security segmentation**, and **transport encryption**.
5. Analyze encapsulation overhead, MTU, ECMP, latency, asymmetric paths, and failure points across both layers.
6. Build verification, monitoring, and threat-modeling approaches for overlay-based systems.

## 1. Definitions: two perspectives on the same network flow

An **underlay network** is the underlying forwarding infrastructure providing physical/IP reachability among endpoints capable of originating or terminating tunnels. The underlay can include switches, routers, fiber links, Wi-Fi, carrier circuits, data-center fabrics, and routing/ACL policies along those hops. In many modern networks, the underlay is a Layer 3 routed IP fabric, though an underlay is not restricted to a single design.

An **overlay network** is a logical network built atop that transport connectivity. The overlay defines which logical endpoints, subnets, tenants, or components belong to the same network; it may use encapsulation/tunneling to carry traffic across the underlay. An overlay can carry Layer 2 over a Layer 3 network (e.g., VXLAN) or establish protected logical Layer 3 links (e.g., an IPsec or WireGuard VPN).

| Criterion | Underlay | Overlay |
| --- | --- | --- |
| Primary role | Ensure tunnel endpoints/devices can exchange packets over infrastructure. | Create logical topologies, segments, or routing paths for apps/tenants. |
| Common addresses | Router, interface, loopback, and tunnel endpoint IPs. | Workload IPs/MACs, tenant subnets, addresses inside a VPN. |
| Forwarding mechanisms | Switching/routing, ARP/ND, IGP/BGP, ECMP, fabric ACLs. | Endpoint mapping, tunnels, encapsulation, VRF/VNI, logical routes/policies. |
| Common failure points | Unreachable tunnel endpoint IP, routing/link/MTU issues, packet loss. | Bad VNI/mapping, wrong tenant route, internal policy, tunnel or control-plane fault. |
| Application view | Usually hidden underneath. | Usually the network the application believes it is using. |
| Security controls | Block unauthorized sources to tunnel endpoints; protect devices, infra, and routing. | Isolate tenants/workloads, govern permissions and internal flows, encrypt if chosen. |

**There is no fixed 1-to-1 mapping:** many overlays can share one underlay; one overlay can span multiple underlay paths; and one overlay can itself become the transport underlay for another overlay. Always specify *which layer is being called the underlay* in the diagram under analysis.

### Simple example

- Host A has application IP `10.10.1.10` in rack A; host B has application IP `10.10.1.20` in rack B.
- The host or network device in rack A has VXLAN tunnel endpoint (VTEP) `192.0.2.11`; rack B's VTEP is `192.0.2.12`.
- Both hosts are attached to the same logical segment with **VNI 10010**.
- The underlay only needs IP reachability from `192.0.2.11` to `192.0.2.12`. It does not need to know about `10.10.1.10` or `10.10.1.20`.

The `192.0.2.0/24` addresses in this example belong to a documentation range. When studying architectures, always separate **outer tunnel addresses (outer IP)** from **inner workload addresses (inner IP)**.

## 2. How packets traverse the underlay and overlay

A flow from host A to host B in VXLAN Ethernet-over-IP can be described as follows:

```mermaid
flowchart LR
    subgraph LA["Rack A"]
      A["VM A<br/>10.10.1.10"]
      VA["VTEP A<br/>192.0.2.11"]
    end
    subgraph FAB["IP underlay"]
      R1["L3 router / switch"]
      R2["L3 router / switch"]
    end
    subgraph LB["Rack B"]
      VB["VTEP B<br/>192.0.2.12"]
      B["VM B<br/>10.10.1.20"]
    end
    A -->|"Inner Ethernet frame"| VA
    VA -->|"Outer IP + UDP + VXLAN"| R1
    R1 -->|"Routed by outer IP"| R2
    R2 -->|"Outer IP + UDP + VXLAN"| VB
    VB -->|"Restored Ethernet frame"| B
```

Typical forwarding steps:

1. **Host A transmits a frame:** the application sends data over its logical network. The frame carries workload source/destination IPs.
2. **VTEP A finds the target:** the VTEP determines whether the tenant's destination MAC/IP sits on a local port or behind a remote VTEP. This information comes from MAC learning or a control plane such as BGP EVPN, depending on design.
3. **VTEP A encapsulates:** adds a VXLAN header containing the VNI and outer UDP/IP headers; the outer destination IP is `192.0.2.12`.
4. **Underlay forwards:** fabric routers/switches pick next hops using the outer destination IP. The underlay may use multiple ECMP paths and does not need to understand workload addresses inside the frame.
5. **VTEP B decapsulates:** checks the header, VNI, and mapping, then delivers the frame to host B in the matching logical segment.
6. **Security policies may apply at multiple points:** at the workload, at the VTEP, at inter-segment firewalls, and on the fabric. Verify the exact evaluation order for the deployed platform.

From host A's viewpoint, it talks to a machine on the same logical network. From the fabric's viewpoint, it forwards UDP packets between two VTEPs. **Both views are accurate**, and both are needed when investigating outages or attacks.

### 2.1. VXLAN packet structure

Simplified illustration for an IPv4 underlay, standard VXLAN, and inner Ethernet:

```text
| Outer Ethernet | Outer IPv4 | Outer UDP | VXLAN | Inner Ethernet | Inner IP | TCP/UDP + data |
|<------------------- packet transported across underlay ------------------------------>|
                                            VNI      MAC VM A/VM B     10.10.1.x
                          192.0.2.11 -> 192.0.2.12
```

In standard VXLAN, the destination UDP port is **4789** and the VNI field is **24 bits** wide. The VNI identifies an overlay logical segment; **it is not an encryption key or authentication mechanism**. If a device is misconfigured with the wrong VNI/tenant mapping, isolation can break even while the underlay functions normally.

### 2.2. Distinguishing three planes

- **Underlay forwarding plane:** forwards IP packets between VTEPs, governed by routes, links, next hops, MTU, and fabric policies.
- **Overlay data plane:** encapsulates/decapsulates tunnels and transports frames/packets by VNI, tunnel ID, or logical routes.
- **Overlay control plane:** distributes or resolves endpoint info, MAC/IP bindings, VNIs, and tenant routes; EVPN-VXLAN commonly uses BGP EVPN.

Many systems also have a **management plane**: APIs, controllers, cloud consoles, operator accounts, and IaC tools. Anyone controlling the management plane can change both logical segmentation and underlay policies without directly accessing application servers. It is therefore mandatory in any network security threat model.

## 3. Common technologies and their purposes

| Technology / model | Transport over underlay | Security takeaways |
| --- | --- | --- |
| **VXLAN** | Ethernet frames inside UDP/IP; common in data centers and virtualized networking. | Separates segments by VNI; **does not encrypt or authenticate** data by itself. Protect VTEPs, underlay, and config rights. |
| **BGP EVPN + VXLAN** | BGP EVPN distributes endpoint/route info; VXLAN carries traffic. | Security of BGP peering, route import/export, RTs/VRFs, and VNI mappings directly determines tenant isolation. |
| **Geneve** | Flexible encapsulation over UDP/IP with optional metadata fields. | Metadata can support policy enforcement; do not assume all Geneve deployments encrypt. Standard default UDP port is **6081**. |
| **GRE** | Encapsulates other protocols inside IP, often for L3 tunnels. | Plain GRE provides no encryption or origin authentication; pair with IPsec when confidentiality/auth is needed. |
| **IPsec VPN** | Protects IP traffic between peers/hosts across an underlay, often as an L3 tunnel. | Can provide confidentiality, integrity, and peer auth when configured and keyed properly. Access authorization is still separate. |
| **WireGuard** | L3 tunnel over UDP using key-based encryption and authentication. | Manage keys, AllowedIPs, and host/firewall policies; an encrypted link does not mean all inner access is authorized. |
| **MPLS L3VPN / EVPN** | Uses provider/fabric labels and routing to logically separate services. | Forwarding/VRF separation **does not automatically encrypt** data over untrusted domains. |
| **SD-WAN** | Builds logical site-to-site links across Internet/MPLS/LTE depending on product. | Verify encryption mechanisms, site identity, application-aware policy, and controller hardening. |
| **Container/Kubernetes overlay CNI** | Some CNIs use VXLAN/Geneve/IP-in-IP; others route L3 directly. | **Do not assume Kubernetes always uses an overlay**; NetworkPolicies work only if the CNI enforces them. |

One technology can support multiple modes. For example, **EVPN is a control-plane distribution method**, not a synonym for VXLAN; EVPN can pair with other data planes. Likewise, distinguish VPNs built for link security from overlays built for topology and multi-tenancy: they can work together, but solve different problems.

## 4. Why use an overlay instead of only an underlay?

### 4.1. Decouple application topology from hardware topology

Applications can scale across racks without requiring every underlay switch to carry L2/VLAN configs for every tenant. VTEPs create and tear down tunnels/mappings dynamically with workload lifecycles. In multi-tenant environments, logical networks can reuse overlapping IP ranges when isolated via VRFs/VNIs and matching policies.

### 4.2. Workload mobility and segment expansion

A VM migrating to another host can keep its logical address if the overlay architecture supports it. This helps in virtualization and data-center fabrics. Still, stretching Layer 2 is not always ideal: large broadcast domains, MAC mobility churn, and ARP/ND issues complicate operations. Where feasible, Layer 3 designs with explicit segmentation scale and observe more cleanly.

### 4.3. Optimize physical paths independently

The underlay can use ECMP to spread tunnel flows across multiple links between VTEPs. The overlay governs logical relationships; the underlay governs physical transport. Underlay redundancy keeps tunnels alive when a physical link fails, **provided** routing converges and backup paths stay valid.

### 4.4. Rapid software-driven provisioning

Cloud and virtualized platforms create subnets, workload networks, gateways, and policies via APIs without rewiring cables. The downside is that logical configs can change faster than traditional asset inventories and security reviews. Monitor controller changes, API identities, and IaC pipelines.

## 5. What must a good underlay provide?

Overlays depend on the underlying network. Key requirements:

- **Reachability:** VTEPs/tunnel peers can reach each other by routing and policy on exact source/destination addresses.
- **Routing stability:** fast convergence on link or node faults; avoid blackholes, loops, and asymmetric routes that break stateful firewalls.
- **Consistent path MTU:** accommodates outer encapsulation headers to prevent blackholed large packets or unwanted fragmentation.
- **ECMP and hashing:** balances tunnel flows across links; watch for imbalance, packet reordering, and NAT/tunnel-port effects.
- **Latency and jitter:** tunnels do not remove physical limits. Extra hops or encryption add processing work that can affect apps.
- **Traffic control:** allow only necessary tunnel ports and peers; isolate control and management planes; prevent unauthorized route changes.
- **Observability:** logs, flow telemetry, authorized packet captures, and correlation between outer flows and inner tenant workloads.

An unstable underlay can disrupt every tenant on the fabric even when every overlay config is accurate. That is why performance or security incidents must not be diagnosed solely from symptoms inside a VM.

## 6. MTU and encapsulation overhead

Encapsulation adds headers. Ignoring this extra size causes **small packets to succeed while large packets drop**. Failures typically surface during file uploads, large TLS records, or nested tunnels.

For **standard VXLAN, IPv4 outer, and untagged inner Ethernet**, the size increase over the inner IP packet on the underlay is typically calculated as:

| Added header | Bytes |
| --- | ---: |
| Outer IPv4 header (no options) | 20 |
| Outer UDP header | 8 |
| VXLAN header | 8 |
| Inner Ethernet header | 14 |
| **Total overhead over inner IP packet** | **50** |

For instance, if an underlay link has an IP MTU of **1500 bytes**, keeping the entire VXLAN packet within that limit yields a maximum inner IP MTU around **1450 bytes** under these assumptions: `1500 − 50 = 1450`. Using basic outer IPv6 instead of IPv4 adds 20 more bytes to the outer header, lowering the inner limit to about **1430 bytes**. Outer VLAN tags, Ethernet/FCS, and other tunnel formats have their own overhead calculations; Geneve can carry variable-length option headers. Never copy a single MTU number blindly across architectures.

If workloads must keep a 1500-byte MTU, the underlay must support at least 1550-byte IP MTU end-to-end in this VXLAN/IPv4 example, or a larger fabric MTU per device policy. Data-center networks often configure jumbo frames, yet **every hop along the path must support them**; raising MTU on a single interface does not fix the tunnel path.

Operational practices:

1. Check MTU on workload interfaces, VTEPs, and every underlay segment; verify any extra encapsulation layers.
2. Ensure **Path MTU Discovery** works; avoid blocking essential ICMP messages needed by PMTUD (such as IPv4 fragmentation-needed and ICMPv6 Packet Too Big).
3. If using TCP MSS clamping, treat it as a deliberate design aid rather than a universal MTU fix; UDP traffic also needs attention.
4. Monitor dropped packets, fragmentation, ICMP error messages, retransmissions, and tunnel counters; never conclude health solely because small pings pass.

## 7. Three easily confused concepts: overlay, segmentation, and encryption

**Overlay** answers: *how is a logical network built and transported?*

**Segmentation** answers: *which workload or account groups are permitted to communicate?*

**Encryption** answers: *can an on-path observer read or alter data undetected?*

These three goals relate closely but are not identical.

For example, VXLAN with VNI 10010 and VNI 20020 splits two tenants' traffic into two logical segments. Yet if policies on VTEPs, gateways, VRFs, or route leaks allow unwanted traffic, two VNIs do not prove security. Conversely, an encrypted WireGuard tunnel can still grant a user access to the whole management subnet if firewall rules or `AllowedIPs` are too broad.

| Security question | Related mechanism | What else to verify |
| --- | --- | --- |
| Two tenants use `10.0.0.0/8` without seeing each other? | VNI/VRF and route isolation. | Route import/export, gateways, ACLs, cross-tenant reachability tests. |
| VTEP A exchanges packets with VTEP B over untrusted network? | Tunnel/underlay protected via IPsec or other encryption. | Peer identity, key management, ciphers, and whether traffic really enters the protected tunnel. |
| Employees can use an app but cannot SSH to the DB? | Firewall, zero-trust policy, identity-aware gateway. | Per-role permissions and actual reachability from multiple sources. |
| Monitoring tools see application traffic? | Sensors placed before/after encapsulation or at endpoint/VTEP. | Encrypted traffic, mirror coverage, telemetry access controls. |
| Rogue VTEP injects forged VXLAN packets into fabric? | ACLs blocking untrusted sources to UDP 4789, infra auth, control-plane hardening. | Valid peer allowlists and anti-spoofing checks on the underlay. |

Never use a **VNI as a user-identity signal** or **a tunnel's existence as proof of encryption**. Zero Trust policies verify identity, device posture, resource authorization, and session context even when traffic rides inside a private overlay.

## 8. Threat modeling an overlay/underlay architecture

An architectural diagram should highlight every boundary: endpoint/workload → VTEP, VTEP → underlay, underlay → destination VTEP, across VNIs/VRFs, controller → network gear, and admin UI → administrators.

```mermaid
flowchart TB
    subgraph T1["Tenant A - VNI 10010"]
      APP["App A"]
      DB["Database A"]
    end
    subgraph T2["Tenant B - VNI 20020"]
      BAPP["App B"]
    end
    subgraph O["Overlay gateways and policy"]
      GW["Tenant gateway / firewall"]
      VA["VTEP / workload networking"]
      VB["VTEP / workload networking"]
    end
    subgraph U["Underlay / IP fabric"]
      FAB["Routers + ECMP + ACL"]
    end
    subgraph C["Control & management"]
      CP["EVPN controller / BGP peers"]
      ADM["IAM + management API"]
    end
    APP --> VA
    DB --> VA
    BAPP --> VB
    VA <--> FAB
    FAB <--> VB
    VA <--> GW
    VB <--> GW
    CP -. "Distribute endpoints/routes" .-> VA
    CP -. "Distribute endpoints/routes" .-> VB
    ADM -. "Authorized config" .-> CP
```

Paths between Tenant A and Tenant B are valid only when governed by an **explicit allow policy** at the corresponding gateway/firewall. The diagram shows inspection points and does not imply controllers, gateways, and VTEPs must be separate physical boxes in every product.

| Threat | Condition or potential impact | Controls / verification |
| --- | --- | --- |
| **VTEP spoofing or unauthorized tunnel packets** | Unauthorized source reaches tunnel endpoint and tries injecting frames/packets into a VNI. | Permit tunnels only between managed VTEPs, anti-spoofing, peer validation, drop monitoring. |
| **Data exposure on the underlay** | Plain encapsulation (VXLAN/GRE) sends unencrypted payloads over untrusted links. | Use cryptographically protected tunnels when threat model requires, plus app-level TLS/mTLS where suitable. |
| **Cross-tenant route leak** | Misconfigured route target import/export, VRF, policy, or VNI map breaks isolation. | Standard templates, cross-tenant negative tests, reviews, route-change alerts. |
| **Management/control plane compromise** | Stolen admin tokens, BGP peering, or controller abused to rewrite mappings/routes/policies. | Least-privilege IAM, admin MFA, protected control channels/peering, audit logs, change control. |
| **Lateral movement inside one VNI** | Compromised workload reaches peers in the same segment lacking east–west rules. | Microsegmentation, host firewalls, identity-based authorization, detection. |
| **DoS or VTEP overload** | Unknown-unicast flooding, MAC table bloat, encapsulation or CPU exhaustion. | Designed rate limits, BUM suppression, capacity planning, control/data plane monitoring. |
| **IDS/IPS blind spots** | Underlay sensor sees only outer headers without decrypting/decapsulating inner traffic. | Place sensors at endpoints/VTEPs or use tunnel-aware inspection; correlate app logs. |
| **MTU blackhole** | Encapsulated packets exceed MTU and PMTUD ICMP is blocked. | End-to-end MTU checks, permit required ICMP, monitor packet drops. |

### 8.1. Applying STRIDE at each boundary

- **Spoofing:** who can spoof a tunnel peer, workload MAC/IP, or admin identity?
- **Tampering:** where can routes/VNIs/policies or in-tunnel data be altered?
- **Repudiation:** do logs record who created overlays, altered route targets, opened tunnel ports, or granted permissions?
- **Information disclosure:** are payloads exposed on the fabric/carrier? Can route leaks expose another tenant?
- **Denial of service:** can BUM storms, fabric faults, or controller outages impact multiple tenants simultaneously?
- **Elevation of privilege:** can a host inside a VNI bypass a gateway or take over infrastructure configuration?

Threat modeling should start from realistic actor capabilities: an external Internet attacker, a partner with a VPN account, a compromised workload, or an admin with scoped permissions. Do not assume every actor already controls the underlay or control plane.

### 8.2. Defense in depth

A realistic architecture may combine: underlay ACLs limiting peers, encrypted tunnel transports where needed, VRF/VNI forwarding separation, firewalls/NetworkPolicies controlling east–west flows, TLS/mTLS for sensitive services, MFA/IAM on the management plane, and IDS/IPS/flow logs for anomaly detection. **Every layer must have clear scope and verification evidence** rather than mistaking paper configs for effective defense in depth.

## 9. Where should segmentation and monitoring be placed?

Enforcing policy at a single place can leave bypass paths. For instance, workloads in the same VNI may forward directly between VTEPs without passing through a central firewall, meaning inter-VLAN/inter-VRF firewall policies at a gateway do not automatically block intra-segment traffic.

Thinking by flow path:

| Enforcement / observation point | Traffic visible | What to inspect |
| --- | --- | --- |
| Workload/host firewall | Application IPs and ports before encapsulation or after decapsulation. | Per-service permissions, east–west traffic, workload-level rules. |
| VTEP / distributed firewall | Tenant/VNI mappings and inner traffic details depending on platform. | Tenant isolation, anti-spoofing, pre/post-encapsulation policy. |
| Underlay switch/router | Outer IPs, outer UDP ports, ECMP next hops, MTU, flow stats. | Valid VTEP peers, reachability, drops, congestion. |
| Inter-VRF/tenant gateway | Traffic routed across tenant boundaries. | Cross-tenant access policies and logging; verify no bypass paths exist. |
| Controller/BGP EVPN | Endpoint distribution, MAC/IP bindings, routes, RTs/VRFs. | Anomalous mapping changes, wrong import/export, peering security. |
| Cloud/API/IaC | Configuration intent and permissions to create/edit overlays and policies. | Audits of public endpoints, VNI/route/security rule changes, privileged accounts. |

Basic example: to prevent Tenant B from accessing Tenant A's database, enforce policy along **the actual path taken**. If inter-tenant traffic passes through a gateway, a gateway firewall is valuable. If another route, interface, or direct tunnel connects both networks, find and eliminate that bypass.

## 10. Common deployment scenarios

### 10.1. Data center: EVPN-VXLAN over an IP fabric

Spine-leaf topologies provide an IP underlay with ECMP. Leaf switches or hypervisors act as VTEPs. VXLAN carries tenant segments across the fabric; BGP EVPN distributes MAC/IP reachability and prefixes. Racks can host workloads from the same tenant without stretching every VLAN across every physical switch port.

Security focuses on permitting only valid VTEPs, governing inter-VRF routing, securing BGP peering, enforcing east–west policies, and protecting automation. When a tenant loses connectivity, separate underlay reachability to the VTEP from EVPN/VNI mapping faults.

### 10.2. Kubernetes and container networking

Pods receive cluster-managed IPs via the CNI; depending on the CNI, cross-node pod traffic may be tunneled with VXLAN/Geneve, routed directly at L3, or forwarded via another mechanism. **Pod networking does not automatically imply an overlay.**

Security analysis verifies:

1. Pod CIDRs, node IPs, gateways, and actual paths between nodes.
2. Whether the CNI builds tunnels, which protocol it uses, and where pod-to-pod traffic is processed.
3. Whether NetworkPolicies are enforced by the CNI; whether default ingress/egress and namespace rules meet requirements.
4. Whether traffic can bypass policies via `hostNetwork`, NodePort, Services, gateways, or admin paths; base conclusions on the actual deployment.
5. Where pod-to-pod flows are observable when the underlay sees only node IPs or tunnel packets.

### 10.3. Connecting branches via VPN or SD-WAN

Sites can use the Internet, leased lines, and LTE as an underlay while establishing encrypted tunnels for business traffic. Path selection may consider latency, packet loss, and application type; underlay route changes need not change logical addresses inside the VPN.

Authenticate every device/site, limit subnets permitted across tunnels, isolate guest/IoT/workstation networks, and monitor both tunnel status and individual ISP circuits. An active VPN does not guarantee end applications have right access controls.

### 10.4. Cloud and hybrid cloud

VPCs/VNets, virtual routers, endpoints/private links, cloud load balancers, and site-to-site interconnects form API-driven logical networks whose internal underlay/overlay implementation belongs to the provider. Never assume every VPC runs VXLAN or that every private network lacks an Internet path.

Beyond subnet diagrams, verify route tables, security groups, network ACLs, peering/transit gateways, private/public endpoints, and IAM. Hybrid links require checking site-to-site routing, bidirectional DNS, and permitted traffic in each direction.

## 11. Layer-by-layer traffic analysis and troubleshooting guide

Follow this sequence to avoid confusing an overlay symptom with an underlay root cause.

### Step 1 — Describe the business flow

Document `workload A -> workload B`, inner IPs and ports, VNI/VRF, tenant, service name, timestamp, and application error. Distinguish total failure, high latency, large-payload-only failure, or policy denial.

### Step 2 — Identify the tunnel and underlay path

Check whether the two workloads sit on the same node, same VNI, different VNIs, or different sites. Identify both endpoint VTEP IPs and the tunnel protocol; verify reachability and bidirectional routes between peers. **Do not look up inner workload IPs on an underlay router** if it does not route tenant prefixes.

Illustrative Linux commands, run only on systems you are authorized to manage:

```bash
# Inspect interfaces, routes, and MTU on the host/VTEP
ip -br address
ip route
ip -d link show

# If the target VTEP in the exercise is 192.0.2.12
ip route get 192.0.2.12

# Inspect VXLAN interfaces managed by the Linux network stack
ip -d link show type vxlan

# L2 forwarding database on a bridge; some platforms do not use Linux bridges
bridge fdb show
```

These commands may not show state managed by hardware switches, eBPF datapaths, or custom CNIs. Use the observability tools or telemetry supported by that platform.

### Step 3 — Inspect the tunnel data plane

With standard VXLAN, outer UDP 4789 can be observed on the underlay interface; example packet filter in an authorized lab environment:

```bash
# Capture only on interfaces and systems you are authorized to inspect
sudo tcpdump -ni eth0 'udp port 4789'

# If using IPsec/WireGuard/Geneve, adjust the filter
# to the actual protocol and port instead of assuming 4789.
```

Underlay captures can contain sensitive data and might not reveal inner payloads due to hardware offload, encapsulation, or encryption; capture only with authorization and protect capture files. Seeing outer UDP packets **does not prove** frames reached the right tenant or were accepted by the application.

### Step 4 — Inspect the control plane and tenant mappings

If the architecture uses BGP EVPN, check sessions/neighbors, relevant route types, MAC/IP advertisements, next hops, VNIs/VRFs, and route targets with device read commands. If another controller manages the overlay, inspect endpoint and policy state in that controller. A healthy underlay cannot fix missing overlay routes or wrong VNI mappings.

### Step 5 — Check firewalls and identities

Locate every policy enforced along the path: host firewalls, network policies, distributed firewalls, security groups, inter-tenant gateways, VTEP ACLs. Correlate deny logs by source, destination, port, and workload identity. For VPNs, verify authenticated peers and routes/`AllowedIPs`; for APIs, continue checking application auth and authorization.

### Step 6 — Rule out MTU and link-quality issues

Compare small and large payload transfers within authorized test limits; check drop counters, ECMP links, PMTUD, congestion, and paths failing only when a specific link changes. Verify results **per direction** because asymmetric routing complicates stateful inspection and troubleshooting.

### Symptom matrix

| Symptom | Where to check first | Reason |
| --- | --- | --- |
| All tenants across two racks lose connectivity | Underlay routes, links, VTEP reachability, tunnel UDP ACLs. | Widespread issues usually sit on the transport path or tunnel endpoints. |
| Only one VNI loses connectivity | VNI mappings, EVPN routes, VRF/RTs, tenant ACLs. | Underlay still works for other VNIs. |
| Small packets pass, large payloads fail | End-to-end MTU, encapsulation overhead, PMTUD. | Outer headers expand packet size across the fabric. |
| Two tenants unexpectedly reach each other | Inter-VRF routes, route leaks, gateways/firewalls, bypass paths. | Separate VNIs alone do not prove access isolation. |
| VPN shows "up" yet API is unreachable | Inner routes, AllowedIPs, DNS, firewalls, API auth. | A completed tunnel handshake verifies only part of the path. |
| Underlay IDS raises no alerts despite workload incident | Sensor placement, tunnel awareness, endpoint and app logs. | Sensors may see only outer headers or encrypted payloads. |

## 12. Secure design checklist for overlay and underlay

| Item | Verification question | Expected evidence |
| --- | --- | --- |
| **Network diagrams** | What is the underlay, what is the overlay, and where do tunnels terminate? | Diagrams showing VTEPs/peers, tenants, protocols, and trust boundaries. |
| **Tunnel peer identity** | Who is allowed to establish tunnels to VTEPs/endpoints? | Peer allowlists, ACLs, auth/encryption config where needed. |
| **Tenant boundaries** | Which VNIs/VRFs may exchange traffic and under what policy? | Route/RT mappings, firewall rules, cross-tenant negative tests. |
| **Control plane** | Who can add endpoints, modify routes, or edit policies? | IAM/MFA, BGP/controller hardening, audit logs. |
| **Data protection** | Does traffic cross untrusted domains? Are confidentiality/integrity required? | TLS/mTLS, IPsec/WireGuard, or protections matching the threat model. |
| **MTU and routing** | Is encapsulation overhead accounted for? Are multipath and PMTUD supported? | MTU diagrams, route/ECMP checks, counters, large-payload tests. |
| **Two-layer observability** | Can outer flows be correlated to inner workloads/VNIs? | Tunnel logs, flow logs, endpoint logs, telemetry, synced clocks. |
| **Shared faults & redundancy** | If a VTEP, controller, or underlay link fails, which tenants are impacted? | Failure-domain map, alerts, failover drill results. |
| **Change management** | Do new VNIs/peers/subnets pass review and automated policy checks? | IaC, change records, pre/post checks, rollback plans. |

A sound architecture proves **correct connectivity**, **proper isolation**, and **layer-accurate detection/remediation**. Passing traffic alone does not prove data is encrypted or access is restricted.

## 13. Case study: two tenants on a shared IP fabric

An enterprise deploys two service groups across four hosts in two racks:

- **Tenant A** processes payments on logical network `10.10.1.0/24`, VNI `10010`.
- **Tenant B** runs marketing on logical network `10.20.1.0/24`, VNI `20020`.
- Both racks share an IP underlay with two VTEPs `192.0.2.11` and `192.0.2.12`; UDP 4789 is permitted between them.
- The payment application must call one Tenant B API on TCP 443, but must never reach Tenant B's SSH or databases (and Tenant B must not reach Tenant A's SSH).
- Operations discovers traffic between the two racks works only for small payloads, and meanwhile a Tenant B host can open TCP 22 to a Tenant A host.

**Tasks:** (1) Identify overlay segments and underlay infrastructure; (2) isolate the two potentially independent issues; (3) propose policy placement; (4) specify evidence to collect; (5) prioritize remediation.

### Suggested solution

**Issue 1 — large payloads fail:** inspect MTU on VTEPs and all underlay links, PMTUD behavior, and tunnel drops. With un-optioned VXLAN over IPv4, if outer IP MTU is 1500 while inner IP MTU is 1500, encapsulated packets exceed the limit due to ~50 bytes of overhead. Lower inner MTU appropriately or raise underlay MTU end-to-end per design, then re-verify. Do not treat this symptom as evidence of an attack.

**Issue 2 — Tenant B reaches Tenant A SSH:** this indicates a **segmentation/authorization failure**, even though VXLAN forwards packets properly. Inspect inter-VRF routing, gateway ACLs, distributed/host firewalls, and bypass paths for cross-tenant flows. Document source IP, destination IP, actual path, and the permitting rule; block SSH and permit only the approved Tenant A ↔ Tenant B TCP 443 API flow. Prioritize immediate investigation because this creates a lateral-movement path into a sensitive tenant.

**Evidence to collect:** VNI/VRF configs, VTEP peers, and route import/export rules; TCP 22/443 connection logs; rule/firewall hit counters; MTU and interface drops; authorized outer tunnel captures; bidirectional traffic tests after remediation. Conclusions about isolation must rest on **live connectivity testing combined with configuration inspection**.

### Self-check questions

1. Why can underlay routers forward traffic for two workloads without having routes to their private IPs?
2. How do VTEP, VNI, outer IP, and inner IP play different roles?
3. Are EVPN and VXLAN the same protocol?
4. Does VXLAN natively provide encryption and authentication between two VTEPs?
5. Why can a system still lose tenant isolation even when VNIs are separated?
6. When only large packets fail, why suspect MTU and PMTUD?
7. For an IDS placed on the underlay, what data can be hidden by encapsulation or encryption?
8. Why protect controllers/IaC and BGP EVPN alongside workload firewalls?

**Key takeaway:** Underlay answers **which physical/IP infrastructure outer packets traverse**; overlay answers **which logical network and endpoints communicate**; security policy answers **who is actually permitted to communicate**; and encryption answers **whether data is protected across the corresponding transit segment**. Separating these four questions makes segmentation, traffic analysis, intrusion monitoring, and secure network design manageable even across multiple data centers, clouds, and branch sites.
