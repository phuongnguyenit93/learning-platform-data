# Site-to-Site VPN with a Data Center

## 1. Connecting a Data Center to Alibaba Cloud

Enterprises often deploy new applications in the cloud while keeping part of their systems in an on-premises data center (IDC): ERP, accounting systems, identity services, legacy databases, or servers restricted to internal networks. Backends on Alibaba Cloud need to reach these services over private IP addresses, while IDC administrators may also need to connect to resources inside a **Virtual Private Cloud (VPC)**.

A **site-to-site VPN** establishes an encrypted tunnel between a network device at the IDC and a VPN endpoint in Alibaba Cloud so both networks can exchange traffic along permitted routes. For this common use case, Alibaba Cloud supports **IPsec-VPN**, running over the Internet or a transport link meeting service requirements. VPN connectivity is protected by IPsec/IKE mechanisms, yet it still depends on underlying link quality, route configuration, firewalls, and resource access policies.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore building and operating applications on Alibaba Cloud—from accounts, permissions, VPCs, ECS, OSS, and databases to containers, serverless, and event integration—while practicing security, scalability, monitoring, and cost control. This lesson in the **Hybrid and Inter-Region Connectivity** chapter focuses on **site-to-site VPN with a data center**, i.e., connecting an IDC network to a VPC, extending to multi-VPC models when truly necessary.

After this lesson, learners will be able to:

- Explain **VPN Gateway, Customer Gateway, IPsec-VPN connection, tunnel, Transit Router, and route tables** and each component's role.
- Choose between **IPsec-VPN attached to a VPN Gateway** and **IPsec-VPN attached to an Enterprise Transit Router** based on VPC count, routing, and availability needs.
- Design non-overlapping addressing, forward and return routing, firewalls, IKE/IPsec parameters, and access segmentation.
- Logically deploy dual-tunnel connections, monitor status, test failover, and execute rollback.
- Diagnose failures when IKE/Phase 2 fails or when tunnels are up yet application services still cannot connect.

## 2. Understanding Site-to-Site VPN in Hybrid Cloud Architecture

### 2.1. VPN Is Not an Automatically Open Network

A site-to-site VPN bridges **two independently administered network domains**. The IDC side is typically a router/firewall or **customer premises equipment (CPE)** supporting IPsec; the cloud side is an Alibaba Cloud service; both sides must agree on security parameters and know routes to each other's networks.

Example:

| Scope | Illustrative Address | Purpose |
|---|---|---|
| Application network in Alibaba Cloud VPC | `10.42.0.0/16` | Cloud ECS/APIs |
| Application vSwitch Zone A | `10.42.1.0/24` | ECS A |
| Application vSwitch Zone B | `10.42.2.0/24` | ECS B |
| IDC server network | `172.20.0.0/16` | ERP, internal DNS, accounting |
| IDC public IP | `198.51.100.10` | CPE IPsec peer address |
| Cloud public IPs | Assigned by Alibaba Cloud on connection creation | Two tunnel endpoints per service config |

**Note:** `198.51.100.0/24` is a documentation IP range; it cannot be used as a real Internet IP. These are design examples, not directly deployable values.

In this example, ECS `10.42.1.10` needs to call ERP `172.20.10.20:443`. Connectivity succeeds only when all of the following hold simultaneously:

1. The IPsec tunnel has negotiated successfully.
2. The VPC and gateway know **the path to `172.20.0.0/16`**.
3. The IDC knows **the return path to `10.42.0.0/16`**.
4. Security groups, IDC firewalls, NACLs, and host firewalls permit TCP/443 for the exact source and destination.
5. The ERP service is listening on the real IP/port, with valid TLS/certificates/application auth.

A tunnel showing "Up" proves only part of the chain; it does not prove business traffic already flows.

### 2.2. How Site-to-Site VPN Differs from Other Connectivity Options

| Technology | Typical Connectivity | Strengths | Limitations / Trade-offs |
|---|---|---|---|
| **IPsec site-to-site VPN** | IDC ↔ VPC/Transit Router | Deploys over available network links, encrypts traffic, suitable for hybrid connectivity and backup | Latency/bandwidth depend on Internet/ISP; IKE/routing require management |
| **Express Connect** | IDC ↔ cloud over dedicated circuits | Fits high bandwidth, stability, and dedicated link architectures | Cost, provisioning lead time, and carrier infrastructure |
| **IPsec-VPN backing up Express Connect** | Primary dedicated circuit, secondary IPsec path | Improves continuity when failover is designed properly | Requires coordinating route priority, BGP, asymmetry, and testing |
| **SSL-VPN / remote user access** | Laptop/employee ↔ VPC | Access from individual endpoints | Not a default substitute for IDC ↔ VPC network connectivity |
| **VPC Peering / CEN** | VPC ↔ VPC or networks attached to a transit router | Internal connectivity across VPCs/regions per supported models | Does not establish IPsec tunnels to IDC devices without proper attachments |

IPsec encryption protects traffic in transit, yet it **does not turn the Internet into a leased line** and does not replace TLS, application auth, auditing, or data governance.

## 3. Components of Alibaba Cloud IPsec-VPN

| Component | Role | Design Notes |
|---|---|---|
| **VPC** | Logical network hosting ECS, services, and vSwitches | Defines CIDRs, zones, route tables, and security groups |
| **VPN Gateway** | IPsec-VPN service endpoint when using VPN Gateway binding mode | Typically suited for connecting **one VPC** to an IDC |
| **Customer Gateway** | Logical object representing the IDC router/firewall | Stores remote peer IP and BGP ASN; not a cloud VM run by Alibaba Cloud |
| **IPsec-VPN connection** | Configured association between cloud endpoint and CPE | Manages tunnels, IKE/IPsec, PSK, CIDR selectors, and routing |
| **Tunnel** | Protected traffic tunnel with Phase 1/Phase 2 state | **Both** tunnels must be configured fully for redundancy |
| **Enterprise Transit Router (TR)** | Central routing node in Cloud Enterprise Network (CEN) | Suited for connecting an IDC to **multiple VPCs**, multiple regions, or hub designs |
| **RAM / ActionTrail / CloudMonitor** | Admin access control, change audit trail, connection monitoring | Does not replace data-plane firewalls or routes |
| **IDC device (CPE)** | IPsec peer executing local routing and firewalling | Must support IKE/IPsec and BGP/ECMP if required by the design |

**Naming note:** "Customer Gateway" in the console is a **declaration object for the IDC endpoint**; creating it on Alibaba Cloud does not automatically configure the physical router/firewall at the IDC. Operators must configure both sides.

## 4. Choosing the Mode: VPN Gateway or Transit Router?

Alibaba Cloud offers two main ways to attach an IPsec connection:

### 4.1. IPsec-VPN Attached to a VPN Gateway

Conceptual path:

```mermaid
flowchart LR
    LAN["IDC Network<br/>172.20.0.0/16"]
    CPE["IDC Router / Firewall"]
    T1["Primary tunnel"]
    T2["Backup tunnel"]
    VGW["Alibaba Cloud VPN Gateway"]
    VPC["VPC 10.42.0.0/16"]
    APP["ECS / API / RDS"]
    LAN --> CPE
    CPE --> T1 --> VGW
    CPE --> T2 --> VGW
    VGW --> VPC --> APP
```

In VPN Gateway **dual-tunnel** mode, Alibaba Cloud uses **primary and backup** tunnels: the primary carries traffic while the backup takes over if the primary fails. In multi-zone regions, the two tunnels can reside in two different zones; a single-zone region still provides tunnel redundancy without zone-level redundancy. Both IPsec endpoints must be configured on the CPE to leverage this.

When creating a dual-tunnel VPN Gateway, configure two vSwitches per zone and product requirements. The service deploys associated ENIs in those vSwitches; chosen vSwitch placements may not be changeable after creation. Check CIDR IP capacity and regional prerequisites before deploying.

### 4.2. IPsec-VPN Attached to an Enterprise Transit Router

```mermaid
flowchart LR
    IDC["IDC: 172.20.0.0/16"]
    CPE["IDC CPE"]
    T1["Tunnel A"]
    T2["Tunnel B"]
    TR["Enterprise Transit Router"]
    VA["App VPC"]
    VB["Data VPC"]
    VC["Shared VPC"]
    IDC --> CPE
    CPE --> T1 --> TR
    CPE --> T2 --> TR
    TR --> VA
    TR --> VB
    TR --> VC
```

In this mode, the **IPsec-VPN connection attaches directly to the Transit Router**; no separate VPN Gateway instance is required for that connection. Dual tunnels generally operate in **active-active ECMP** mode, meaning both tunnels can carry traffic simultaneously. Real-world ECMP behavior still depends on CPE routing configuration, traffic hashing, compatibility, and service edition.

| Criterion | Attached to VPN Gateway | Attached to Transit Router |
|---|---|---|
| Common scope | IDC ↔ one VPC | IDC ↔ multiple VPCs and hub connectivity |
| VPN Gateway needed | Yes | No, create IPsec-VPN connection attached to TR |
| Dual-tunnel mode | Primary/backup | Active-active ECMP |
| Route management | VPC route table, VPN Gateway route table, CPE | TR route table/attachment, routes on IPsec connection, CPE |
| Complexity | Lower if only one VPC | Higher due to attachments, route association, and propagation |
| Best suited for | Relatively standalone hybrid application | Multiple teams/workloads, multiple VPCs/regions, centralized network governance |

Characteristics such as max bandwidth, supported zones, route propagation, pricing, and quotas depend on **region, tier, and deployment timing**. Do not assume "Transit Router is always better" when only a single VPC is needed.

## 5. Address Planning Before Creating Tunnels

**Avoiding overlapping CIDRs** is one of the most critical steps. If both the IDC and VPC use `10.0.0.0/16`, routers may treat destinations as local networks and never forward packets into the tunnel, or routing becomes ambiguous. Using NAT inside a VPN to handle overlap is possible in certain architectures, but it adds complexity and must be designed and verified separately.

Non-overlapping address example:

```text
IDC
  LAN servers:      172.20.0.0/16
  ERP service:      172.20.10.20:443
  Device public IP: 198.51.100.10        (illustrative only)

Alibaba Cloud Region X
  VPC:              10.42.0.0/16
  app vSwitch A:    10.42.1.0/24
  app vSwitch B:    10.42.2.0/24
  ECS API A:        10.42.1.10
  ECS API B:        10.42.2.10
```

Before deployment, build an inventory covering:

- CIDRs of all VPCs, IDC subnets, branch sites, and future connectable networks.
- CPE public IP and support for **public/private IPsec** per attachment mode.
- BGP ASN, BGP tunnel IPs, internal DNS addresses, and NAT behaviors if any.
- Business flows to permit: source, destination, TCP/UDP port, direction, and sensitivity.
- Operational contacts on both sides, change windows, router/firewall edit rights, and rollback plans.

**Special address constraints:** Alibaba Cloud reserves or forbids certain ranges as routes in specific modes—such as restrictions on `100.64.0.0/10` in IPsec/VPN Gateway documentation. Check limits for each routing mode; do not insert a `0.0.0.0/0` route on a TR-attached IPsec-VPN connection when the product does not support that configuration.

## 6. IPsec Establishment Flow: IKE Phase 1 and Phase 2

IPsec uses IKE to negotiate a secure channel and **Security Associations (SAs)**. Think of two phases:

1. **IKE Phase 1:** both peers identify and authenticate each other (e.g., via pre-shared key/PSK) and agree on IKE version, encryption/integrity algorithms, Diffie-Hellman key exchange group, and session parameters.
2. **IPsec Phase 2:** negotiates parameters protecting tunnel data, traffic selectors, encryption/integrity algorithms, PFS, and lifetime. Once Phase 2 succeeds, matching IP packets are encrypted/decrypted and forwarded.

```mermaid
sequenceDiagram
    autonumber
    participant CPE as IDC Router / Firewall
    participant VPN as Alibaba Cloud VPN endpoint
    participant SRC as IDC Server
    participant DEST as Cloud ECS
    CPE->>VPN: IKE Phase 1: identity, authentication, algorithm proposals
    VPN-->>CPE: IKE SA established
    CPE->>VPN: IPsec Phase 2: traffic selectors, ESP, PFS, lifetime
    VPN-->>CPE: IPsec SA succeeded
    SRC->>CPE: Packet to 10.42.1.10
    CPE->>VPN: Packet encrypted and sent through tunnel
    VPN->>DEST: Decrypted, routed, and access policies applied
    DEST-->>SRC: Reply via valid return path
```

### 6.1. Parameters Both Sides Must Match

| Group | Field | Purpose |
|---|---|---|
| IKE | IKEv1/IKEv2 | Negotiation version; prefer IKEv2 when both sides support it and requirements allow |
| IKE | Encryption, integrity/authentication, DH group | Protection and key exchange mechanisms |
| IKE | PSK or supported auth method | Protects peer identity; never commit PSKs to repositories or public tickets |
| IKE | Local ID, Remote ID | Peer identifiers; mismatches can fail even when IPs are right |
| IKE | SA lifetime, rekey, DPD | Key lifecycle management and dead-peer detection |
| IPsec | ESP encryption/integrity, PFS group | Packet confidentiality and integrity protection |
| IPsec | Traffic selectors / local and remote CIDRs | Defines traffic belonging to the tunnel per chosen routing mode |
| IPsec | SA lifetime | Interval before data keys must renegotiate |
| Network | Public peer IP, NAT-T, UDP 500/4500 | Enables negotiation across firewalls/NAT |
| Routing | Static routes or BGP | Decides which packets enter/leave each tunnel |

When NAT sits along the peer path, **NAT Traversal (NAT-T)** can use UDP/4500; IKE normally uses UDP/500. If a tunnel runs raw ESP without UDP encapsulation, firewalls must permit IP protocol 50 along the corresponding path. Firewall port rules must restrict to the **exact peer IPs** and ISP policies rather than opening the entire Internet.

For cryptography, choose modern algorithms supported by both sides, following organizational security standards and product documentation. Avoid weak examples like MD5/DES as recommended configs. **Compatibility must be verified via live Phase 1/Phase 2 negotiation**, because identical cipher names can still fail on mismatched DH group, mode, lifetime, or peer ID.

### 6.2. Parameter Alignment Sheet Between Teams

```yaml
# Example design parameter sheet for two teams to align.
# This is NOT direct config syntax for Cisco, FortiGate, or strongSwan.
connection_name: idc-commerce-to-alibaba
cloud_binding: vpn-gateway
cloud_region: <selected-region>
vpc_cidr: 10.42.0.0/16
idc_cidr: 172.20.0.0/16
customer_gateway_ip: <IDC_PUBLIC_IP>
tunnel_count: 2
routing_mode: destination-based-static
ike_version: ikev2
ike_encryption: <SUPPORTED_STRONG_CIPHER>
ike_integrity: <SUPPORTED_INTEGRITY>
ike_dh_group: <MATCHED_DH_GROUP>
ipsec_encryption: <SUPPORTED_STRONG_CIPHER>
ipsec_integrity: <SUPPORTED_INTEGRITY>
ipsec_pfs_group: <MATCHED_PFS_GROUP>
psk_reference: <REFERENCE_TO_SECRET_MANAGER>
dpd: enabled
nat_traversal: enabled_if_required
```

You must configure **each tunnel individually** using the cloud-side peer addresses and options generated by the console/API. Never treat this sheet as an importable network device config file.

## 7. Bidirectional Routing: The Most Often Missed Piece

Building a tunnel only opens an encrypted pipe. For ECS `10.42.1.10` to reach ERP `172.20.10.20`, routers must have both forward and return paths.

### 7.1. IPsec-VPN Attached to VPN Gateway: Static Destination-Based Example

| Device / Route Table | Destination Prefix | Next Hop or Action | Flow Direction |
|---|---|---|---|
| VPC route table bound to ECS vSwitch | `172.20.0.0/16` | VPN Gateway | Cloud → IDC |
| VPN Gateway destination-based route table | `172.20.0.0/16` | IPsec-VPN connection | Cloud → IDC |
| IDC CPE device | `10.42.0.0/16` | Appropriate cloud tunnel (primary/backup) | IDC → Cloud |
| IDC internal router | `10.42.0.0/16` | CPE as next hop | IDC LAN → Cloud |
| VPC local route | `10.42.0.0/16` | Local VPC-managed route | Cloud return to ECS |

Some configurations allow **publishing/propagating** routes from the VPN Gateway into the VPC route table; if unpublished, manual VPC routes may be needed. Also check **which route table is bound to the target vSwitch**, especially when using custom route tables.

**Return-path rule:** if ERP replies from `172.20.10.20` to `10.42.1.10` yet ERP's default route exits to the Internet via another router, TCP will never complete. IDC internal routers, stateful firewalls, and the CPE must share the same valid path.

### 7.2. Static Destination-Based vs. Policy-Based

- **Destination-based routing:** selects tunnels based on destination prefix; suitable for most networks with clean routing structures.
- **Policy-based routing:** evaluates both source CIDR and destination CIDR; fits special path selection needs or certain device constraints.
- **BGP dynamic routing:** both peers exchange prefixes automatically; helpful with many subnets or frequent route changes.

Per Alibaba Cloud documentation, VPN Gateway maintains **policy-based**, **destination-based**, and **BGP** tables, with route evaluation priority depending on table type. Legacy gateways may require an upgrade before supporting newer route-based capabilities. Choose **one clear strategy** and document route priority rules rather than mixing styles arbitrarily.

### 7.3. IPsec-VPN Attached to Transit Router

In a TR architecture, the path has more hops:

```text
IDC server
  -> IDC router/CPE
  -> IPsec tunnel
  -> IPsec-VPN connection attachment
  -> Transit Router route table
  -> VPC attachment
  -> VPC route table / vSwitch
  -> ECS inside VPC
```

In the reverse direction, the VPC needs a route to the IDC network via the TR, and the TR must know the IDC prefix via the IPsec-VPN attachment. Verify route association, route learning/propagation, and segmentation policies on the TR. **BGP is generally recommended** for TR-attached IPsec connections when both sides support it, especially with multiple networks and ECMP; if using static routes, verify **ECMP capability on the IDC device** and configure routes for both tunnels.

Never assume all routes propagate automatically between attachments. A misconfigured route propagation can suddenly give an isolated VPC a path to the IDC or another VPC.

## 8. BGP Over IPsec: When Should You Use It?

**Border Gateway Protocol (BGP)** exchanges network prefixes between two peers after the secure tunnel is up. BGP does not replace IPsec: IPsec secures packet transport, while BGP informs each side which prefixes to send through that channel.

For instance, an enterprise has many IDC subnets and three different VPCs; every time a subnet is added, static routes across multiple locations are easily forgotten. BGP reduces manual updates, detects dead paths, and shifts traffic as designed.

Fields to align:

| BGP Field | Purpose | Illustrative Example |
|---|---|---|
| Local/peer ASN | Autonomous System Numbers for both sides | Alibaba ASN and IDC private ASN per selected config |
| Tunnel CIDR | Logical point-to-point IP block for BGP peers | `169.254.x.x/30` prefix per product constraints |
| BGP peer IP | Both BGP endpoint addresses inside the tunnel | Two IPs within the tunnel's `/30` prefix |
| Advertised prefixes | Network ranges permitted for advertisement | IDC `172.20.0.0/16`, cloud `10.42.0.0/16` |
| Route preference/filter | Controls flow direction and prevents route leaks | Accept/advertise only approved CIDRs |

Certain `169.254.0.0/16` blocks are reserved for link-local/BGP tunnel IPs; Alibaba Cloud restricts which `/30` subnets can be used. **Never assign `169.254.0.0/30` arbitrarily** or reuse one tunnel prefix across multiple connections without checking official limits.

With BGP enabled:

1. Monitor both **IKE/IPsec SA** and **BGP session**; if IPsec is Up yet BGP is Down, routes may still be missing.
2. Filter inbound and outbound prefixes to avoid advertising default routes or sensitive internal networks out of scope.
3. Verify route direction and ECMP/active-standby behavior through explicit tests.
4. Do not mix static and dynamic routes on the same TR-attached IPsec connection when product docs recommend using a single method.

## 9. Securing Hybrid Connectivity

A VPN creates a private path between two network domains; that path must still obey **least privilege**. A design should never allow the entire IDC network to reach every ECS, RDS instance, or management port in a VPC.

### 9.1. Controls at Each Layer

| Layer | Control | Example |
|---|---|---|
| IDC CPE device | Open IKE/NAT-T/ESP only to valid peers, firewall policy | Only the CPE may talk to cloud peer IPs |
| IPsec | IKEv2, protected PSK, strong cipher/PFS, DPD, rekey | Matching parameters on both tunnels, separate keys per policy |
| Routing | Put only needed prefixes into the tunnel | Do not advertise entire office networks or default routes carelessly |
| VPC security group | Restrict IDC source CIDR, protocol, port | Only `172.20.10.0/24` to API ECS TCP/8443 |
| Network ACL / host firewall | Defense-in-depth controls when deployed | Allow only required business protocols |
| Application | TLS, mTLS if appropriate, user/service authentication | ERP does not trust requests merely because they arrive over VPN |
| Management | RAM, MFA, VPN/route change auditing | Separate permissions to create connections from editing production routing |
| Observability | CloudMonitor, IPsec logs, flow logs, app logs | Detect tunnel flapping or access from unexpected prefixes |

Remember **routing and firewalling are two separate tasks**: having a route to ERP means forwarding exists, not that the ECS is permitted to connect. Conversely, opening port 443 in an SG does nothing if the return route is missing.

### 9.2. Managing PSKs and Sensitive Data

Pre-shared keys must be strong and managed via a secrets vault or controlled distribution channel. Never store real PSKs in Markdown files, tickets, console screenshots, Terraform repositories, or CI/CD output. If IaC creates tunnels, check whether **state/plan files** expose secrets and secure backend state, read permissions, and pipeline logs. Prepare key-rotation procedures during maintenance windows; changing IPsec parameters can force renegotiation and cause brief disruption.

In multi-team operations, maintain a registry of CPE owners, cloud peer owners, key expiration dates, handoff procedures, and emergency contacts; avoid reusing one shared PSK across all sites when separation is feasible.

## 10. Redundancy and High Availability Design

### 10.1. Dual Tunnels Still Need Testing

For **VPN Gateway dual tunnel**, configure **both primary and backup** on the IDC device; the primary carries traffic first while the backup stands ready if the primary fails. For **Transit Router dual tunnel**, both tunnels can carry traffic simultaneously under **ECMP**. Do not configure a TR active-active setup assuming an active/standby mental model or vice versa.

```mermaid
flowchart TB
    CPE["IDC CPE"]
    T1["Tunnel 1"]
    T2["Tunnel 2"]
    GW["Cloud endpoint"]
    VPC["Workload VPC"]
    CPE --> T1 --> GW
    CPE --> T2 --> GW
    GW --> VPC
    NOTE["VPN Gateway: primary/backup<br/>TR: active/active ECMP"]
    GW -.-> NOTE
```

Single points of failure can still remain:

- Only **one CPE** or one central firewall at the IDC, even though the cloud provides two tunnels.
- Both tunnels share the same Internet/ISP link or physical failure domain at the IDC.
- Only one cloud zone or a single backend/database/ERP instance.
- Routes and ACLs work in only one direction during failover.
- DPD timers, BGP convergence, and connection caches stretch recovery past expectations.

Business targets like **RTO ≤ 15 minutes** or **RPO ≤ 5 minutes** are **illustrative assumptions**, not guarantees automatically derived from having two tunnels. VPN restores network paths; **RPO relates to data and replication** and must be engineered separately.

### 10.2. Failover Test Plan

1. Verify both tunnels negotiate **Phase 2 successfully** and application paths are working.
2. Record baselines: ping/TCP connect, p95 latency, packet loss, throughput, BGP sessions, and tunnel metrics.
3. In a lab or approved change window, simulate primary tunnel/link failure safely with a recovery plan ready.
4. Observe routes shifting to the remaining tunnel, recovery duration, new connections, and existing open sessions.
5. Restore the primary path, monitor failback, packet loss, application connections, and alerts.
6. Document findings against SLOs/recovery criteria; if failover misses targets, inspect CPE config and route priority.

Never assume disabling one tunnel in the console fully simulates an ISP outage or IDC hardware failure; test single-endpoint failure scenarios as well when business criticality demands it.

## 11. Dependency-Ordered Site-to-Site VPN Deployment Procedure

### Step 1 — Gather Requirements and Constraints

Identify region, VPC, CIDRs, throughput needs, traffic types, latency, sensitivity, recovery time, and budget. Check regional/feature availability, IPsec quotas, bandwidth, ASN/BGP support, CPE compatibility, and cross-region/cross-border rules before choosing locations.

### Step 2 — Choose VPN Gateway or TR

If connecting only one VPC to an IDC without needing ECMP, a dual-tunnel VPN Gateway can be simpler. If multiple VPCs or multiple regions must connect via CEN, design TR attachments, route tables, and BGP per requirements. Document the rationale, projected cost, and single points of failure.

### Step 3 — Prepare Network Resources and Customer Gateway

Prepare the VPC/vSwitches/security groups, then create a **Customer Gateway** representing the IDC peer IP in the right region. For BGP, configure the IDC ASN as needed. Save details to align with the CPE team; creating a Customer Gateway does not create a tunnel yet.

### Step 4 — Create the Cloud Endpoint and IPsec Connection

- **VPN Gateway mode:** create a VPN Gateway bound to the VPC and two vSwitches per dual-tunnel zone rules; create the IPsec connection attached to the gateway.
- **Transit Router mode:** create an IPsec connection attached to the appropriate TR, and configure CEN attachments and route tables.
- Configure both tunnels, CPE peer, PSK, IKE/IPsec proposals, lifetimes, DPD, NAT-T, and BGP/traffic selectors.
- Export/record cloud config parameters for the IDC router team while keeping PSKs and keys secret.

### Step 5 — Configure Both Tunnels on the CPE

On the IDC device, configure the exact **two cloud peer IPs**, IKE/IPsec parameters, source/destination CIDRs, tunnel monitoring, and routes. If the CPE lacks dual-tunnel support in the chosen mode, pick a compatible model or schedule an upgrade. Manage CPE firewall changes under IDC governance.

### Step 6 — Configure Forward and Return Routes

Add/publish routes from the VPN Gateway to the VPC or configure TR route association/propagation. Configure IDC → VPC routes and IDC server routes pointing to the CPE. Check for route overlaps, route preferences, policy routes, static/BGP conflicts, and secondary route tables.

### Step 7 — Open Least-Privilege Firewall Rules

Permit only traffic that genuinely needs the tunnel. For instance, allow API ECS `10.42.1.0/24` to call ERP `172.20.10.20` on TCP/443; restrict the IDC firewall to valid request and reply flows per stateful semantics. Never open all ports/all CIDRs in production just to "see if it comes up."

### Step 8 — End-to-End Testing, Failover, and Handoff

Verify Phase 1/Phase 2, routing, applications, latency, MTU, logs, and alerts. Simulate losing one tunnel; capture evidence and rollback readiness. Declare completion only when real business traffic traverses the path meeting targets.

## 12. Testing Tools on Linux ECS and at the IDC

The commands below are **diagnostic checks** and do not modify routers or cloud config. Replace IPs/hostnames with real lab resources.

```bash
# Check Linux ECS route to IDC network
ip route get 172.20.10.20
ip route show

# Test TCP to ERP over the tunnel
nc -vz -w 5 172.20.10.20 443
curl -v --connect-timeout 5 https://erp.internal.example/health

# Test ICMP if ICMP is permitted
ping -c 4 172.20.10.20

# Trace path (may not show all hops due to firewalls)
traceroute -n 172.20.10.20

# Test internal DNS if the service uses hostnames instead of IPs
getent hosts erp.internal.example
```

**Interpretation:** `ip route get` on an ECS reflects only the OS routing table; with cloud-managed VPC route tables, the downstream next hop is not fully visible as a specific Linux gateway. Always inspect the VPC route table, VPN Gateway/TR, and CPE in console/API. A successful `ping` does not prove TCP/443 works, and a failed `ping` does not prove the tunnel is down because ICMP may be filtered.

On the CPE, use vendor-equivalent commands to inspect:

- IKE SA and IPsec SA for **each tunnel**, rekey timers, and encap/decap packet counters.
- Routes to `10.42.0.0/16`, peer IPs, and BGP neighbors/advertised routes if used.
- Firewall drops and NAT exemptions; ensure NAT policies do not accidentally translate source IPs and break traffic selectors.
- CPE CPU/encryption load, interface drops, and ISP link health.

## 13. Why Can a Tunnel Be "Up" While the Application Still Fails?

| Symptom | Likely Cause | Verification Order |
|---|---|---|
| **Phase 1 fails** | Wrong peer IP, UDP/500/4500 blocked, mismatched PSK/IKE proposal/ID | Public peer reachability → firewall/NAT → IKE version/PSK/identity |
| **Phase 1 OK, Phase 2 fails** | Mismatched ESP/PFS/SA lifetime or traffic selectors | Compare Phase 2 and local/remote subnets on both ends |
| **Both tunnels up, ping fails to IDC** | Missing VPC/VPN Gateway/CPE route, ACL, or host firewall | Trace routes both ways, SGs, ACLs, CPE |
| **ECS reaches IDC, IDC cannot reach ECS** | Firewall allows only outbound or wrong IDC route | Verify direction, inbound policies, and return routes |
| **Ping OK, HTTPS times out** | TCP/443 blocked, service not listening, bad DNS | `nc`, `curl` by IP/hostname, application logs |
| **Small payloads OK, large payloads hang** | MTU/MSS/fragmentation, CPE CPU, VPN bandwidth | Check PMTU, required ICMP, controlled MSS clamping, throughput |
| **Tunnel flaps periodically** | DPD, SA rekey, clock skew, unstable Internet link | Compare UTC logs on both sides, lifetimes, and packet loss |
| **BGP Down while IPsec Up** | Wrong ASN/peer IP/tunnel CIDR, ACL blocking BGP on tunnel | BGP neighbor, `/30` tunnel IPs, and route propagation |
| **Failover does not shift traffic** | Second tunnel unconfigured, CPE doesn't switch routes, asymmetric routing | Check backup/ECMP status, route priority, firewall sessions |
| **Unintended paths across multiple VPCs** | Overly broad TR route association/propagation | Review TR route tables, attachments, prefix filters, and policies |

### 13.1. MTU and MSS with IPsec

IPsec adds headers/encapsulation, reducing usable payload size compared to standard links. If packets fragment or Path MTU Discovery fails, TCP connections can hang on large transfers even after the handshake succeeds. Never assume MTU is always 1500 over a VPN. Test on CPEs and endpoints, permit ICMP needed for PMTUD, and apply MSS clamping/lower MTU only based on measurements. Optimal values vary by IPsec mode, NAT-T, and ISP.

### 13.2. Observing Service Logs and Diagnostics

Alibaba Cloud provides IPsec negotiation logs, tunnel error codes, VPN Gateway diagnostics via Network Intelligence Service (NIS), and CloudMonitor metrics. Per documentation, IPsec negotiation logs can be queried for **roughly 180 days** within specific query windows; do not assume every negotiation log type streams automatically into SLS. For traffic, use VPC/ENI or Transit Router flow logs where supported and configured.

## 14. Operational Monitoring and Alerting

A hybrid connectivity dashboard should monitor both **network** and **business** signals:

| Signal | What to Observe | Alerting Approach |
|---|---|---|
| IKE Phase 1/Phase 2 | Can tunnels negotiate and sustain SAs? | One tunnel down, or both down |
| BGP neighbor state | Are dynamic routes still exchanged? | BGP Down while IPsec Up |
| Rx/Tx bps and packet rate | Is traffic flowing, are bottlenecks occurring? | Near cap, sudden spike, or abnormal zero |
| Packet loss/RTT/jitter | IDC ↔ cloud link quality | Exceeds baseline and SLO |
| TCP/HTTPS synthetic check | Is the ERP API usable from ECS? | Connection failures, p95 rise, TLS/HTTP errors |
| Route/policy changes | Changes to VPC, gateway, TR, firewalls? | Route/tunnel/SG change outside change window |
| Failover events | How fast does recovery happen on primary/ISP loss? | Recovery time exceeds target |
| Cost/quota | Gateway, bandwidth, inter-region, log costs | Over budget or near quota |

Common tools: **CloudMonitor** for IPsec metrics and events; **VPN Gateway console logs** for IKE/DPD/NAT-T; **ActionTrail** for configuration audit; **VPC/Transit Router flow logs** for supported traffic flows; **SLS/ARMS** when applications export logs and telemetry. Do not assume all log sources aggregate centrally by default.

A smart alert is "**backup tunnel failed negotiation**" even while production traffic runs fine on primary. Alerting only when both tunnels fail leaves teams unaware they are running without redundancy.

## 15. Cost, Performance, and Transport Selection

Site-to-site VPN can incur charges for gateways, IPsec connections, specs/bandwidth, Internet traffic, and ancillary components depending on binding mode. With Transit Router, attachment, data processing, or inter-region charges apply per the tariff. The IDC side continues paying for ISP links, hardware, and operations staff.

| Item | Question to Answer | Architectural Impact |
|---|---|---|
| VPN Gateway / IPsec connection | Billed by instance spec, hours, capacity, or bandwidth? | Spec selection and budgeting |
| Public Internet | ISP bandwidth and quality on both ends? | Real throughput may be lower than nominal |
| Transit Router / CEN | How many VPCs/regions/attachments? | Governance scope and cost scaling |
| Redundancy | Do both tunnels share the same ISP/CPE? | Extra cost to eliminate shared failure points |
| Monitoring / flow logs | How long are logs retained, where stored? | Ingestion and retention cost |
| Encryption overhead | Does CPE CPU handle target IPsec throughput? | Requires throughput and MTU testing |

Never lock in a fixed price estimate before confirming **region, binding mode, billing method, and current rate sheet**. When heavy loads, stable latency, or high availability are needed, evaluate Express Connect as primary with IPsec VPN as backup per enterprise capabilities.

## 16. Hands-On Exercise: Connecting an IDC ERP to a Spring Boot API on ECS

### 16.1. Context

An e-commerce system runs Spring Boot on two ECS instances inside an Alibaba Cloud VPC (CIDR `10.42.0.0/16`). An on-premises ERP at `172.20.10.20` serves HTTPS on port 443. The team wants the cloud API to call the ERP during order confirmation without exposing the ERP to the Internet, and to stay operational if one tunnel fails.

Assume the IDC has a firewall supporting IKEv2/IPsec and two cloud peer IPs. This example chooses **VPN Gateway dual tunnel** because only one VPC needs connectivity. If more VPCs or regions are added later, redesign around TR/CEN rather than chaining VPCs ad hoc.

### 16.2. Architecture Diagram

```mermaid
flowchart LR
    ERP["IDC ERP<br/>172.20.10.20:443"]
    IDC["IDC LAN Router"]
    CPE["Firewall CPE<br/>2 IPsec peers"]
    TN1["IPsec tunnel primary"]
    TN2["IPsec tunnel backup"]
    VGW["Alibaba Cloud VPN Gateway"]
    subgraph VPC["VPC 10.42.0.0/16"]
       APIA["ECS API A 10.42.1.10"]
       APIB["ECS API B 10.42.2.10"]
    end
    ERP --- IDC --- CPE
    CPE --> TN1 --> VGW
    CPE --> TN2 --> VGW
    VGW --> APIA
    VGW --> APIB
```

### 16.3. Design and Deployment Checklist

- [ ] Confirm region/VPC/VPN Gateway support dual tunnel; IDC/VPC addresses do not overlap.
- [ ] Assign owners on both IDC and cloud sides; verify CPE encryption capacity and dual-tunnel support.
- [ ] Create Customer Gateway with proper public IP/ASN; select VPN Gateway binding mode.
- [ ] Create VPN Gateway, two vSwitches per zone rules, IPsec connection, and two tunnels.
- [ ] Both teams align peer IPs, PSK, IKE/IPsec proposals, lifetimes, DPD, and NAT-T.
- [ ] Bring up Phase 1/2 on both tunnels; use strong PSKs managed via a secrets channel.
- [ ] VPN Gateway and VPC have routes to `172.20.0.0/16`; CPE and IDC have return routes to `10.42.0.0/16`.
- [ ] Permit API ECS to call `172.20.10.20:443`; ERP enforces TLS and application authentication.
- [ ] Run TCP/HTTPS probes from each ECS, recording baseline p95 latency and errors.
- [ ] Simulate primary tunnel failure, measure failover, restore, and verify both tunnels are healthy.
- [ ] Enable alerts for tunnel state, bandwidth metrics, route/PSK changes, and synthetic ERP probes.
- [ ] Record projected costs and lab resource teardown/rollback procedures.

### 16.4. Test Results to Record

| Test | Expected Result | Evidence |
|---|---|---|
| Phase 1/Phase 2 on both tunnels | Both negotiate successfully | Per-tunnel status/logs |
| Cloud ECS → ERP HTTPS | Business HTTP succeeds with proper auth | `curl`, application, ERP logs |
| IDC → ECS within allowed scope | Connects to exact host/port | CPE logs + ECS logs |
| IDC → ECS on disallowed port | Denied | Firewall/SG logs |
| Primary tunnel loss | Backup takes over path as designed | Routes, metrics, recovery time |
| Primary recovery | System returns to redundant state | Events, post-failback metrics |
| Tunnel Up with VPC route removed (lab) | App fails and probe alerts | VPN status differs from synthetic result |

In the exercise report, record **timestamps, region, test configuration, and measured results**. Never publish PSKs, sensitive real IPs, unauthorized internal infrastructure addresses, or logs containing customer data.

## 17. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Creating a Customer Gateway creates a tunnel." | Customer Gateway only declares the IDC peer; you still must create an IPsec connection and configure the CPE. |
| "If the tunnel is Up, all subnets are connected." | Forward/return routes, SGs/NACLs/firewalls, DNS, and live services are still required. |
| "Two tunnels are always active/active." | VPN Gateway dual tunnel is typically primary/backup; TR binding is active/active ECMP. |
| "VPN replaces all TLS and IAM." | IPsec protects the network pipe; applications still require auth, authorization, and secrets management. |
| "If the VPC has a route to the IDC, the IDC knows the way back." | The CPE and IDC routers must have accurate return routes. |
| "BGP can work even when IPsec Phase 2 fails." | BGP over a tunnel requires an operational IPsec tunnel per supported mechanisms. |
| "Overlapping CIDRs are fine because of VPN." | Overlapping CIDRs cause ambiguity and usually require NAT or special designs. |
| "Opening all ports makes operations easier." | It widens the attack surface, breaks segmentation, and never fixes routing errors. |
| "Two tunnels guarantee zero downtime." | CPE/ISP single points of failure, detection/convergence delays, and session resets still exist. |
| "VPN latency matches internal cloud links." | IDC ↔ cloud paths also depend on ISPs, geographic distance, and encryption overhead. |
| "Using BGP automatically makes routing safe." | Prefix filtering and propagation checks are required to avoid route leaks and asymmetry. |

## 18. Review Questions

1. Why does an enterprise with an IDC ERP need an IPsec site-to-site VPN instead of just launching ECS in a VPC?
2. How do Customer Gateway and VPN Gateway differ in role and where they operate?
3. When should an IPsec connection attach to a VPN Gateway versus a Transit Router?
4. Why must routes from VPC to IDC and return routes from IDC to VPC be verified separately?
5. Which parameters are checked in IKE Phase 1 and IPsec Phase 2? Why might a tunnel fail in Phase 2?
6. How does primary/backup dual tunnel differ from active/active ECMP when configuring the CPE?
7. What benefits does BGP bring over static routes, and why must advertised prefixes be filtered?
8. A tunnel shows Up, yet HTTPS to ERP hangs on large payloads. How would you investigate MTU/MSS?
9. What single points of failure remain if there is only one CPE and one ISP despite two cloud tunnels?
10. Design a set of metrics and alerts to distinguish tunnel faults, routing errors, firewall blocks, and application errors.

## 19. Official References

Always verify support pages against your **region, account, VPN Gateway/TR type, CPE firmware, and deployment date**:

- [Alibaba Cloud — What is a VPN Gateway?](https://www.alibabacloud.com/help/en/vpn/product-overview/what-is-vpn-gateway)
- [Alibaba Cloud — Choose a binding mode: VPN Gateway or Transit Router](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/product-overview/functions-and-features)
- [Alibaba Cloud — Customer Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/customer-gateway)
- [Alibaba Cloud — Manage VPN Gateway instances](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/vpn-gateway-instance/)
- [Alibaba Cloud — IPsec connection attached to a VPN Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/create-and-manage-an-ipsec-vpn-connection-in-dual-tunnel-mode)
- [Alibaba Cloud — IPsec connection attached to a Transit Router](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/create-and-manage-ipsec-vpn-connections-dual-tunnel)
- [Alibaba Cloud — Configure routes for VPN Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/manage-destination-based-routes)
- [Alibaba Cloud — Configure routes for IPsec connection attached to TR](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/configure-a-route-for-an-ipsec-vpn-connection)
- [Alibaba Cloud — Monitor IPsec-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/monitor-an-ipsec-vpn-connection)
- [Alibaba Cloud — Troubleshoot IPsec-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/support/troubleshoot-ipsec-vpn-connection-issues)
- [Alibaba Cloud — Verify IPsec connectivity and failover](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/verify-connection)

Site-to-site VPN between a data center and Alibaba Cloud is a **dependency chain of encryption, addressing, routing, permissions, firewalls, services, and operations**. Good design starts with CIDRs and required business flows, selects the right VPN Gateway or TR mode, configures both tunnels, tests forward and return paths, and monitors real application behavior across every failover scenario.
