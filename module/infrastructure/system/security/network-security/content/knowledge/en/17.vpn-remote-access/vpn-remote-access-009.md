# Restricting networks accessible over VPN

> **Chapter:** VPN and remote access  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Focus:** Applying least privilege to VPN connections: allowing users, devices, or partners to reach **only approved subnets, services, and ports**; combining authentication, routing, firewalls, segmentation, DNS, monitoring, and incident response.

## 1. Why must networks accessible over VPN be restricted?

A **Virtual Private Network (VPN)** builds a logical channel between two endpoints over another network, typically using cryptographic protection. In **remote-access VPN**, users at home, on public Wi-Fi, or at branch sites can reach internal resources per organizational policy. However, **a successful VPN connection does not mean the user is authorized to enter the entire corporate network**.

An internal network typically holds zones of varying sensitivity: employee workstations, application servers, databases, DNS/DHCP infrastructure, backups, management systems, network gear, and staging environments. If a VPN grants broad access across all private IP ranges, a compromised account or malware-infected device becomes a **launchpad for lateral movement**.

**Restricting networks accessible over VPN** means defining and enforcing policies so a VPN connection reaches **only the networks, destinations, and services required for the verified role**. This is both a **routing** problem (where the client sends packets) and a **network authorization** problem (which packets are genuinely permitted).

For example: a sales rep needs only the order-management API and SSO portal; an operations engineer needs controlled management services; a partner needs one dedicated API. There is no default reason for all three groups to reach database subnets directly, switch admin interfaces, or backup systems.

**Key takeaway:** Configuring a route to a network only makes it findable. **A route is not access permission**, and an encrypted VPN channel **is not proof that all traffic inside it is safe**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **VPN tunnel, route, traffic selector/AllowedIPs, and access-control policies**.
2. Design network access controls for regular users, administrators, partners, and site-to-site tunnels.
3. Compare **split tunneling** with **full tunneling** and understand why path choices do not replace firewalls.
4. Build an access matrix based on **authenticated source, target subnet, protocol, port, service, and device context**.
5. Handle **IPv4/IPv6, DNS/split DNS, overlapping CIDRs, NAT, asymmetric routing, and cloud route propagation**.
6. Safely inspect policies on Linux/Windows and correlate VPN, firewall, IAM, and application logs.
7. Build deployment, monitoring, revocation, and incident-response workflows when VPN access is overly broad.

## 2. Terminology and trust boundaries

| Term | Meaning | Key point to remember |
|---|---|---|
| **VPN client** | Device/application initiating connection | Clients are not unconditionally trustworthy sources |
| **VPN gateway/concentrator** | Tunnel termination or management point | Can authenticate, assign roles, filter, and log |
| **VPN address pool** | IP range allocated to tunnel clients | Do not treat reassigned IPs as sole identity |
| **Protected subnet** | Organization-protected internal network | Can span differing sensitivity levels |
| **Split tunnel** | Only selected destinations use VPN; other traffic goes direct | Does not automatically restrict access inside the tunnel |
| **Full tunnel** | Most or all scoped traffic traverses VPN | Does not auto-permit every subnet; must include IPv6 |
| **Route/pushed route** | Information determining next hop/interface for a prefix | Governs forwarding path, not authorization |
| **Traffic selector / AllowedIPs** | Defines tunnel-bound traffic per VPN protocol | Semantics differ across IPsec/WireGuard and direction |
| **Network ACL/firewall policy** | Rules actually allowing/denying traffic | Must sit on the data path and cover required directions |
| **Identity-based policy** | Authorization by verified identity/group/device | Never rely solely on IP, MAC, or client-supplied group names |
| **Microsegmentation** | Restricts communication between workloads/micro-zones | Supplements perimeter VPN policies |
| **ZTNA** | Context- and per-app/resource-based access | Can replace or complement subnet-level VPN access |

**Permitted network access** can be scoped at multiple levels: IP prefix, target host, TCP/UDP port, application, and business action. A rule permitting TCP 443 to a server **does not replace user/role verification inside the HTTPS application**.

## 3. Three distinct questions: connectivity, routing, and authorization

Suppose a user logs into VPN successfully and receives tunnel IP **10.255.10.24**.

1. **Is the VPN tunnel working?** Client and gateway authenticated per config, negotiated/built the tunnel, and can protect relevant packets.
2. **Is there a route to the target network?** The client may have **10.20.10.0/24 via VPN**, while other networks may also be reachable via a default or overlapping route.
3. **Is using the target service permitted?** The VPN gateway, firewall, host policy, and app decide whether that client can connect to **10.20.10.15 TCP 443**.

~~~mermaid
flowchart TD
    A[User and device initiate VPN] --> B{AuthN / MFA / posture met?}
    B -- No --> X[Deny VPN]
    B -- Yes --> C[Build tunnel and assign identity / IP pool]
    C --> D[Select routes via split/full tunnel]
    D --> E{Destination and service in allowed policy?}
    E -- No --> F[Firewall/gateway deny + log]
    E -- Yes --> G[Routing/segmentation to target subnet]
    G --> H{Application authN / authZ passes?}
    H -- No --> I[Application denies]
    H -- Yes --> J[Permit business function]
~~~

### 3.1. Why pushing narrow routes to clients is insufficient

A remote-access VPN can **push routes only for application subnets**. This cuts unnecessary tunnel traffic and improves UX, yet **is not a strong enough security boundary**:

- Clients can be misconfigured or have local admins alter routes.
- The gateway might still hold a **default route or routes to sensitive subnets**.
- An allowed app/proxy inside the network might forward traffic onward if uncontrolled.
- IPv6 or DNS/proxy paths can take alternate data paths.

Therefore enforce **deny at the VPN gateway, segmentation/firewall, or workload protection layer**. Client route tables assist operations, **never as proof that access rights are restricted**.

## 4. Least privilege design principles for remote-access VPN

### 4.1. Authorize by task, not convenience

An employee needing a reporting system should not receive **all TCP/UDP ports across all of 10.0.0.0/8**. Answer:

- **Who** is accessing: user, IAM group, role, service account, partner?
- **Which device** is accessing: managed status, disk encryption/EDR, certificates, trust tier?
- **Which service** is truly needed: API, DNS, source control, bastion, CI, database?
- **Which address** represents that service: subnet, IP, load balancer, or app proxy?
- **Which ports/protocols** must open, and are reverse connections needed?
- **When and where** is it allowed: on-call shift, temporary approval, session lifetime?
- **Who owns** the resource and reviews entitlements?

### 4.2. Sample rule principles

**Default deny:** remote-access VPN traffic without an explicit allow rule is rejected. **Explicit allow:** open only to exact owner-approved destinations and services. **Defense in depth:** protect flows across the **VPN gateway, inter-zone firewalls, and application authorization** where needed.

### 4.3. Avoid making "VPN user" one generic role

A single pool serving thousands under one generic policy forces engineers to open broad networks for exceptions. Split roles like **EMPLOYEE, SUPPORT, ENGINEERING, ADMIN, PARTNER** tied to verified identity and posture. If separating source subnets by role, **protect user → pool/role mappings** and IP reassignment handling.

## 5. Enterprise reference architecture

Assume an organization uses illustrative IPv4 ranges:

| Zone | Range / purpose | Sensitivity |
|---|---|---|
| **VPN Employee** | 10.255.10.0/24 — IPs assigned to employees | Authenticated remote-access source |
| **VPN Admin** | 10.255.20.0/24 — authorized admin sessions | Heightened-control admin source |
| **App Frontend** | 10.20.10.0/24 — internal web/APIs | Permitted for selected groups |
| **App Services** | 10.20.20.0/24 — private backends | Not directly reachable by VPN clients by default |
| **Database** | 10.20.30.0/24 — DBs | Backends/bastion only |
| **Engineering** | 10.20.50.0/24 — Git/CI/dev tooling | Engineering group services only |
| **Management** | 10.20.90.0/24 — network gear/servers | Approved admin paths only |
| **DNS/Identity** | 10.20.5.0/24 — resolvers, SSO, directory | Access to needed services only; never open whole subnet |

Addresses are **illustrative**, not mandatory production recommendations.

~~~mermaid
flowchart TB
    E[Employee device] -->|MFA + trusted posture| V[VPN Gateway]
    A[Admin device] -->|MFA + elevated policy| V
    P[Partner device] -->|Partner identity| V
    V --> Z[Identity-aware policy / firewall]
    Z -->|Employee: HTTPS| APP[App Frontend zone]
    Z -->|Engineer: approved services| ENG[Engineering zone]
    Z -->|Admin: bastion only| B[Bastion / Management entry]
    B --> MGMT[Management targets]
    APP -->|Service-to-service authorized| BACK[Backend zone]
    BACK -->|DB service only| DB[(Database zone)]
    Z -. Direct DB/Management denied .-> DB
    Z --> DNS[Approved DNS / identity services]
    V -. Auth/tunnel events .-> SOC[SOC / SIEM]
    Z -. Allow/deny flows .-> SOC
~~~

**Bastions** or **ZTNA/app gateways** prevent granting direct TCP/SSH/RDP to every server across VPN groups. Yet bastions themselves need MFA, authorization, session logging, and downstream target controls.

## 6. Role-based access matrix

| Role | From VPN source | Destination and service | Policy | Reason |
|---|---|---|---|---|
| **Employee** | EMPLOYEE role / matching pool | Internal App 10.20.10.15 TCP 443 | Allow | Business application usage |
| **Employee** | EMPLOYEE role | DNS resolver 10.20.5.53 UDP/TCP 53 | Allow | Required split DNS resolution |
| **Employee** | EMPLOYEE role | Database 10.20.30.0/24 any port | **Deny** | No direct DB connectivity needed |
| **Employee** | EMPLOYEE role | Management 10.20.90.0/24 any port | **Deny** | Shrink administrative attack surface |
| **Engineer** | ENGINEERING role | Approved Git/CI TCP 443 | Allow | Development tooling |
| **Engineer** | ENGINEERING role | Direct Production DB | **Deny** by default | Must use approved path if needed |
| **Admin** | ADMIN role + MFA/posture | Bastion TCP 443 or SSH per design | Conditional Allow | Administer via monitored choke point |
| **Admin** | ADMIN role | Management subnet all ports | **Deny** by default | Bastion does not grant broad lateral movement |
| **Partner** | PARTNER role | Partner API VIP TCP 443 | Allow | Contracted service only |
| **Partner** | PARTNER role | Other DNS/Management/DB | **Deny** except verified dependencies | Isolate third parties |
| **All VPN users** | Any role | Out-of-policy Internet/private targets | Deny at protected network | Tunnel does not widen scope |

**Note:** network-layer matrices control only addresses/ports. For HTTPS, **application authorization** may be required to distinguish API functions. When multiple hostnames share one IP:443, IP/port rules **cannot isolate individual hostnames or APIs**; L7/gateway policies are needed.

### 6.1. Every rule needs complete metadata

A production rule should track: **ID, owner, source identity/role or verified pool, destination, protocol/port, action, flow direction, enforcement point, justification, approval date, test case, review expiry, and log policy**. A rule may exist yet sit off the actual packet path; verify the **live data path**.

## 7. Split tunneling and full tunneling

### 7.1. Split tunneling

With **split tunnel**, only configured prefixes/resources cross the VPN, while Internet traffic exits via the client's local gateway.

~~~mermaid
flowchart TB
    C[Remote laptop] -->|10.20.10.0/24 via VPN route| V[VPN tunnel / gateway]
    C -->|Internet traffic via local default route| I[Local ISP / Internet]
    V --> F[VPN Firewall]
    F --> A[Approved private app]
    F --x D[Other private networks]
~~~

**Benefits:** cuts VPN gateway load, bandwidth, and latency for Internet traffic; suits SaaS when independent endpoint and identity protections are strong.

**Risks:** device connects simultaneously to potentially untrusted local networks and VPN internal networks; harder to inspect all egress centrally; DNS or IPv6 may take unexpected paths; local network exposure increases risk if compromised.

### 7.2. Full tunneling

With **full tunnel**, most or all policy-scoped IP traffic enters the VPN, typically via a default route over the tunnel. Depending on product, exceptions may exist for local LAN or traffic to the VPN server itself.

**Benefits:** enables centralized egress firewalls, DNS filtering, inspection, or network policies on tunneled traffic.

**Risks:** boosts gateway load, latency, and cost, demanding HA/DDoS/capacity; if **IPv4/IPv6** coverage is incomplete, out-of-tunnel egress persists. Full tunnel can break local devices/voice/conferencing without tuning.

### 7.3. Comparison by security objective

| Criterion | Split tunnel | Full tunnel |
|---|---|---|
| Routes to private subnets | Selected pushed/configured prefixes | Typically includes tunnel default route |
| Internet egress | Usually via client ISP | Usually via managed gateway |
| Load on VPN gateway | Lower for public SaaS | Higher; requires capacity planning |
| Internet traffic visibility | Relies on endpoint/SSE and local network | Visible at gateway if traffic truly enters |
| DNS/IPv6 leak risk | Must check | **Also must check** |
| Internal network permissions | **Must enforce firewall/identity policy** | **Also must enforce firewall/identity policy** |
| Local LAN access | Can be preserved by route | May be restricted; depends on exceptions |

**Neither option is always safer in every context.** Choose via threat model, assets, device capability, egress/SSE, and corporate rules. Either way, **VPN sources must never get default access to the entire private network**.

## 8. Pushed routes, traffic selectors, and AllowedIPs do not replace authorization

Different VPN technologies configure routing and IP bindings differently:

| Technology | Related concept | Practical role | Limitation to remember |
|---|---|---|---|
| **IPsec/IKEv2** | Traffic selectors / SPD, IPsec SAs | Identifies traffic protected inside Security Associations | Needs firewall/zone policies and authorization checks; selectors do not replace app AuthZ |
| **SSL/TLS-based VPN** | Pushed routes, user/group policy, gateway ACLs | Steers clients and controls permissions via VPN product | Client routes fail if gateway still forwards freely |
| **WireGuard** | Per-peer AllowedIPs and client routes | Binds prefixes to peers for steering and source checks via cryptokey routing | Not app-level authorization; firewalls must still limit target/port in protected networks |
| **Site-to-site VPN** | Tunnel interfaces, traffic selectors, BGP/static routes | Interconnects subnets/ASes over tunnel | Misconfigured route propagation can expose unintended networks |
| **Per-app/ZTNA access** | App resource/connector/identity policies | Scopes access by application rather than full network | Must verify connector reachability and backend authorization |

### 8.1. WireGuard AllowedIPs must be understood from both ends

In WireGuard, **AllowedIPs** implements **cryptokey routing**: choosing which peer receives outbound packets to a destination and checking that decrypted inbound packets bear a source IP allowed for that peer. On the **client**, AllowedIPs generally defines which destinations enter the tunnel; on the **server**, AllowedIPs for a client is normally **that client's unique assigned VPN source IP**.

**Never set server-side AllowedIPs to the whole private network the client wants to reach if it breaks per-peer source IP mapping.** And **never treat client-side AllowedIPs as permissions the server must allow**: gateways/firewalls must still filter target IPs/ports.

### 8.2. IPsec selectors and permitted networks

In IPsec, traffic selectors define traffic protected within SAs by bilateral policy. Across **policy-based** vs. **route-based IPsec**, selectors and tunnel interfaces interact differently with routes/ACLs. A tunnel accepting traffic between Range A and Range B **does not justify permitting every protocol/port inside those ranges**.

For site-to-site, govern **prefix selectors/route scope** and **firewall policies** together so learned tunnel routes never expose sensitive targets unexpectedly.

## 9. Authentication, MFA, certificates, and post-VPN access

### 9.1. Authentication differs from authorization

**Authentication (AuthN)** verifies who the user or device is. **Authorization (AuthZ)** decides which resources that identity can access. Solid VPN design needs both:

1. **Connectivity:** authenticate client/gateway and protect cryptographic channels.
2. **User:** IAM/IdP, risk-appropriate MFA, account/group status.
3. **Device:** certificates, compliance/EDR, disk encryption, OS updates if mandated by policy.
4. **Session:** attach specific role/entitlement and IP pool or identity context for the data plane.
5. **Policy:** permit only networks/services matching current active entitlements.
6. **Application:** enforce user, tenant, and object authorization downstream.

**Successful MFA does not make an endpoint completely safe.** Sessions can be stolen, endpoints compromised, and broad network rights still enable lateral movement.

### 9.2. IAM groups and policy synchronization

An SSO group like **VPN-ENGINEERING** must never map from client-sent plaintext strings. The VPN gateway must receive decisions from a **trusted IdP/RADIUS/NAC**, validate signatures/channels, and update when membership changes.

When a user loses permissions or a device fails posture, have a **session teardown/re-evaluation** workflow matching platform support. Never assume directory edits instantaneously revoke open VPN sessions.

### 9.3. Special administrative access

**Management** access should use dedicated groups and controls: strong MFA, managed devices, approvals/JIT where suitable, bastions, session auditing, and only approved admin services. Never put admins into a blanket **10.0.0.0/8 any port** rule simply because they run operations.

## 10. Designing rules by source, destination, service, and identity

### 10.1. Four mandatory fields

A typical network rule distinguishes:

- **Source:** verified role/user/device or strictly bound source IP pool.
- **Destination:** gateway-resolved hostname, VIP, IP, or prefix per service; prefer minimal scope when stable.
- **Protocol/port:** required TCP, UDP, ICMP/ICMPv6, or L7 application conditions.
- **Action:** allow/deny, logging, and time/condition constraints.

**Source IP is not a user.** VPN IPs rotate, NAT merges users, and dual-stack assigns two addresses. If separating roles by pool, prevent **pool mixing, in-tunnel source IP spoofing, sloppy lease/session lifecycles, and missing identity logs**.

### 10.2. Where to place rules?

| Enforcement point | What it protects | Limitation |
|---|---|---|
| **VPN gateway** | Immediately drops traffic from unauthorized sessions | Depends on whether engine inspects traffic and supports per-user/group policies |
| **Inter-zone firewall** | Restricts VPN zone to App/DB/Management | Must sit on real routes; avoid switch/peering bypasses |
| **Cloud security group/NACL** | Protects cloud workloads and subnets | VPN user identity may be NATed; policies need mapping |
| **Host firewall** | Blocks unwanted inbound to target hosts | Needs central management; does not replace network segmentation |
| **Application/API gateway** | Granular auth by endpoint/action/user | Does not replace network ACLs shielding DBs, SSH, or other services |
| **ZTNA/identity-aware gateway** | Grants per-app/identity access | Must scope connectors and backend access tightly |

**Avoid single points of failure:** if gateway rules are tight yet a cloud VPC holds a lateral route, workloads remain reachable via side paths. Conversely, if a cloud firewall filters by source IP after the gateway SNATs everyone onto one IP, rules lose employee vs. admin separation.

## 11. Policy design example in pseudocode

This is **pseudocode for review**, not directly applicable config for WireGuard, strongSwan, OpenVPN, firewalls, cloud, or OSes.

~~~yaml
vpn_access_policy:
  id: "VPN-REMOTE-ACCESS-009"
  owner: "Network Security"
  policy_version: "v1"
  mode: "identity-and-device-aware"
  default_action: "deny"
  sources:
    employees:
      identity_group: "VPN-EMPLOYEE"
      verified_pool: "10.255.10.0/24"
      mfa_required: true
      managed_device_required: true
    admins:
      identity_group: "VPN-ADMIN"
      verified_pool: "10.255.20.0/24"
      mfa_required: true
      managed_device_required: true
      privileged_session_required: true
  rules:
    - id: "R-EMP-APP"
      source: "employees"
      destination: "10.20.10.15/32"
      protocol: "tcp"
      destination_port: 443
      action: "allow"
    - id: "R-EMP-DNS-UDP"
      source: "employees"
      destination: "10.20.5.53/32"
      protocol: "udp"
      destination_port: 53
      action: "allow"
    - id: "R-EMP-DNS-TCP"
      source: "employees"
      destination: "10.20.5.53/32"
      protocol: "tcp"
      destination_port: 53
      action: "allow"
    - id: "R-ADMIN-BASTION"
      source: "admins"
      destination: "10.20.90.10/32"
      protocol: "tcp"
      destination_port: 443
      action: "allow"
  controls:
    deny_vpn_client_to_database_directly: true
    deny_vpn_client_to_management_except_approved_bastion: true
    prevent_source_ip_spoofing: true
    validate_ipv4_and_ipv6: true
    separate_authn_and_authz_logs: true
    verify_return_routes: true
    require_change_approval: true
    remove_expired_exceptions: true
  validation:
    - "allowed-app-connectivity"
    - "denied-database-connectivity"
    - "denied-management-connectivity"
    - "unauthorized-group-cannot-use-admin-role"
    - "dns-and-identity-services-work"
    - "ipv6-and-split-tunnel-coverage"
~~~

**Implementation note:** source ranges, roles, and VPN sessions need reliable linkage. Some VPNs/firewalls cannot inspect user groups directly on the flow; adopt alternatives such as **separate gateways, per-role pools, controlled dynamic policies, microsegmentation, or ZTNA**. Never write rules referencing imaginary group tags and assume enforcement exists.

## 12. DNS and split DNS: resolving the right names without over-exposing networks

When users need **orders.internal.example**, the system must resolve the right address per permitted DNS view. With remote-access VPN, **split DNS** sends internal suffixes to corporate resolvers while other names follow policy resolvers. Full tunnels may route DNS via central gateways.

### 12.1. Failure scenarios

| Issue | Consequence | What to check |
|---|---|---|
| Client misses internal DNS server/suffix | Cannot resolve app despite right routes | VPN profile, OS resolver, split DNS |
| Client has DNS yet lacks query permission | DNS timeout/SERVFAIL per error source | VPN firewall for UDP/TCP 53, resolver ACLs |
| DNS returns IP in unpermitted subnet | Name resolves yet connection is denied | App owner, IPAM, firewall policy, DNS view |
| Browser/app uses custom DoH | Queries bypass expected resolver | Endpoint policy, browser policy, routing |
| IPv4 DNS valid yet AAAA goes elsewhere | IPv6 connection bypasses or breaks | IPv4/IPv6 policy, IPv6 gateway/routes |
| Cloud private DNS/conditional forward broken | Some sites/zones fail to resolve | VPC/VNet DNS, conditional forwarders, peering |
| Same hostname in split-horizon views | Two clients receive differing IPs | Zone design and authoritative DNS source |

**DNS tells you an address; it never grants access to it.** Never open entire server ranges simply because a hostname resolves dynamically; if service IPs fluctuate, use **application gateways, proxies, trusted-source service tags, or ZTNA**.

### 12.2. DNS egress and sensitive data

VPN DNS queries reveal internal hostnames and app usage. Scope resolvers by role, govern logs and retention, and block clients from querying untrusted resolvers for sensitive internal zones.

Do not block all TCP/53 merely because most queries use UDP. Valid DNS operations require TCP; DoT/DoH must also be governed by policy rather than a single UDP rule.

## 13. IPv6: parity with IPv4 and avoiding side paths

A VPN architecture can lock down IPv4 cleanly yet leave IPv6 exposed. For instance, a client has native ISP IPv6 while VPN pushes only IPv4 private routes; an internal service with AAAA records or an IPv6 path can communicate outside the tunnel.

### 13.1. Questions to answer

1. Does the VPN carry **IPv6 inside the tunnel**, and with which prefix?
2. Do split or full tunnels genuinely enforce **IPv6 routes**, or only `0.0.0.0/0`?
3. Do firewalls apply **IPv6 allow/deny** parity with IPv4 at the same trust boundary?
4. Are AAAA/split DNS and routes to internal IPv6 subnets aligned?
5. Can local IPv6 link-local/ULA/global paths bypass the tunnel?
6. If the platform lacks IPv6 VPN, are explicit endpoint/egress policies stopping unapproved IPv6 paths?

### 13.2. Never block ICMPv6 unconditionally

ICMPv6 powers Neighbor Discovery, PMTU, and vital functions. Firewalls must filter **by type/code and context**, never blocking all ICMPv6 and breaking valid IPv6 connectivity. Nor should "disable all IPv6" be treated as a default fix for IPv6 VPN gaps without formal assessment and approval.

### 13.3. Dual-stack matrix example

| Flow | IPv4 | IPv6 | Objective |
|---|---|---|---|
| Employee → App API | 10.20.10.15 TCP 443 | App IPv6 address if present | Approved apps only |
| Employee → DB | Deny | Deny | No direct DB |
| Admin → Bastion | Conditional Allow | Conditional Allow if supported | Controlled admin path |
| VPN → Direct Management | Deny | Deny | Keep management subnet closed |
| Internal DNS | Permit needed resolver | Equivalent if IPv6 resolver | Accurate split DNS |

## 14. Overlapping CIDRs, NAT, and return routing

### 14.1. Home and corporate networks colliding

Suppose a home Wi-Fi uses **192.168.1.0/24** while the enterprise also uses **192.168.1.0/24** for a target subnet. The client may route locally instead of via VPN or vice versa. This is **CIDR overlap/routing ambiguity**, not an authentication error.

Mitigations depend on scale and policy:

- Renumber corporate subnets via IPAM where feasible.
- Adopt **per-application access / ZTNA** so clients do not route raw subnets.
- Design explicit NAT or translation services with documented monitoring.
- If using more-specific routes, understand longest-prefix match, home LAN impact, and roaming shifts.

**Never push overly broad routes like 192.168.0.0/16** to "make VPN see everything," as it breaks local networks and widens access surfaces.

### 14.2. Return routes

Allowing VPN-to-app requests fails if the app/gateway lacks a return route to the **VPN client address pool**. Use explicit routes or architectural NAT, checking:

- Does the app have a route back to 10.255.10.0/24 via the right VPN gateway?
- Do stateful firewalls observe both directions of TCP/UDP sessions?
- Do ECMP, dual-homing, or VPN failover cause **asymmetric return paths**?
- If using SNAT at the gateway, can downstream firewalls still distinguish roles/users?
- Do NAT and IP pools collide with VPC/VNet or partner ranges?

### 14.3. Having a route yet being blocked can be intended

A client sees a route to the DB subnet while the firewall **denies** all direct DB traffic per policy: this is not necessarily an error. The goal is **preventing users from reaching the DB**, not stripping every prefix from every route table. Still, minimizing unnecessary advertised routes improves clarity and shrinks error surfaces.

## 15. Cloud VPN, site-to-site, and route propagation

### 15.1. Site-to-site VPN differs from remote access

Site-to-site VPN links **two or more network domains**, exchanging routes via **BGP** or static routes. Broad automatic propagation can inject partner prefixes into unintended VPCs/VNets, subnets, or sites.

In site-to-site, constrain:

- **Exported/imported prefixes** at tunnels/gateways.
- **BGP import/export policies** or static route scope.
- **Route tables and attachments** across transit/hub/spoke/VRF.
- **Firewall rules** guarding subnets and workloads.
- **Application service access**; network reachability never proves caller authorization.

### 15.2. Cloud scenarios

Connecting cloud VPN into a **Transit Gateway, Virtual WAN, hub VNet, or routing appliance** can propagate Site A routes to Site B. Approved propagation may be intentional design, not automatically a flaw. Verify:

1. Which attachments/subnets learn routes?
2. What is the route table association and propagation scope?
3. Which VPN/BGP neighbor originates routes?
4. Are cloud firewalls/security groups/NACLs actually on the forwarding path?
5. Can unauthorized **management, DB, or shared services** be reached?

### 15.3. Never treat encryption as segmentation

IPsec protects packets across the link per policy, yet **an encrypted tunnel can happily deliver unauthorized traffic to sensitive subnets** if routes/ACLs are wrong. Encryption and least privilege are complementary, not interchangeable.

## 16. VPN in Zero Trust architecture and network segmentation

**Zero Trust** rejects implicit trust based merely on being "inside" or on VPN. Requests must authenticate and pass per-resource policy evaluation.

### 16.1. Traditional network-based VPN

Clients receive routes to selected subnets; firewalls constrain ports/targets. Still suitable in many contexts when hardened against lateral movement.

### 16.2. ZTNA/per-application access

Users gain access to **specific applications/resources** via an authenticated broker, avoiding broad subnet routes. This shrinks visible network surfaces, yet **backend connectors/proxies must still be restricted** so they cannot reach arbitrary backends on a user's behalf.

### 16.3. Recommended control layers

| Layer | Controls |
|---|---|
| Identity | SSO, MFA, groups, session lifetimes, revocation |
| Device | Certificates, EDR/MDM posture, OS patching, disk encryption per policy |
| Tunnel | Modern crypto configs, client/server identity checks, key lifecycle |
| Routing | Push only needed routes; avoid advertising broad unintended private space |
| Segmentation | Dedicated VPN zones; default-deny firewalls to App/DB/Management |
| Workload | Host firewalls, API gateways, service authN/authZ |
| Monitoring | VPN/auth logs, route/ACL diffs, firewall flows, SIEM/NDR alerts |
| Response | Revoke sessions/keys, roll back policies, check lateral movement |

**If downstream firewalls see only one shared NAT IP**, enforce per-user/role separation at the gateway or service proxy. Zero Trust architectures must never trust "in the VPN subnet" alone.

## 17. Misconfigurations that grant unintended privileges

| Error | Consequence | Corrective control |
|---|---|---|
| Opening VPN pool to **10.0.0.0/8 any port** | Sensitive subnets become reachable | Default deny; allow exact hosts/services/roles |
| Limiting only pushed routes while gateway forwards all | Clients alter routes or reach via alternate paths | Enforce at gateway/firewall |
| One shared VPN group for everyone | Blurs employee/admin/partner boundaries | Separate IAM roles and policies |
| SNATing everyone to one IP then filtering downstream by IP | Loses user distinction | Per-session policy pre-NAT or identity-aware gateway |
| Tight IPv4 rules with wide IPv6 allows | Dual-stack bypass path | IPv6 policy/route/DNS parity |
| Opening whole DB subnet because one API uses DB | Lateral movement to DB | Open API 443; backend connects to DB under dedicated policy |
| Cloud VPN exporting all transit routes | Partners/remotes see unneeded networks | Scoped BGP/filters/route-table propagation |
| Static return route bypasses firewall | Broken flow state, skipped inspection | Verify bidirectional data paths |
| Internal DNS returns unexpected IPs | App breaks or ops opens broad rules | Split DNS, service policies, IPAM, app gateways |
| Permanent admin privileges | Larger impact if account compromised | JIT, approvals, expirations, audits |
| Rights persist after leaving group | Old sessions retain access | Re-evaluate/revoke sessions per platform capability |
| ACL bound to wrong interface/direction/zone | Rules exist yet never filter traffic | Test allow/deny from authenticated sources |
| Allowing all ICMP/UDP/TCP "so VPN works" | Exposes out-of-scope services | Permit only design-required protocols |
| Failover gateway holds divergent policies | Rights expand during failover | Test gateway HA and policy drift |

## 18. Identity-based controls instead of relying purely on IP

### 18.1. Minimum data needed for decisions

User-aware policies typically require:

- **Authenticated User ID**, groups/roles, and confirmation timestamp.
- **Device ID or certificate identity**, plus compliance status if applicable.
- **VPN session ID**, assigned pool IP, start/end times.
- **Destination**, protocol/port, and policy/rule ID.
- **Risk/session context** (where applicable): reauth demands, unknown devices, temporary grants.

Pass and correlate these over trusted channels. **Never grant network access from client-crafted IP headers or HTTP headers.**

### 18.2. When products support only subnet-based ACLs

You can separate VPN pools by role and bind groups at the gateway. Ensure:

1. EMPLOYEE users **cannot claim** ADMIN pool IPs during active tunnels.
2. ADMIN pool IPs are issued **only after policy checks** and solely to entitled sessions.
3. Failover/backup gateways preserve identical mappings and rules.
4. NAT does not collapse roles ahead of downstream firewalls.
5. On session end, leases clear and log cleanly so IP reuse never confuses forensics.

Absent these guarantees, adopt **identity-aware enforcement, dedicated gateways/VRFs, or ZTNA** rather than assuming prefix membership equals the right group.

## 19. Logging and SIEM: proving policies were enforced

### 19.1. Sources to correlate

| Source | Useful fields | Question |
|---|---|---|
| **IdP/MFA** | user, group, auth result, device, session | Who authenticated and why? |
| **VPN gateway** | tunnel ID, IP pool, connect/disconnect, posture, policy version | Which session entered the protected network? |
| **VPN/firewall flow logs** | source, dest, protocol, port, allow/deny, rule ID | Which packets actually passed or dropped? |
| **DNS resolver** | client mapping, domain, answer, timestamp | Which services did the client try reaching? |
| **Cloud flow/security logs** | workload/subnet, direction, action | Did side routes/policies carry bypass traffic? |
| **Application/SSO logs** | user, request ID, authorization result | Which business actions followed network access? |
| **NDR/IDS/IPS** | anomalous flows, lateral movement indicators | Are access patterns exceeding role need? |
| **Change management** | config version, owner, deploy time | Did incidents coincide with policy edits? |

### 19.2. Illustrative normalized event example

~~~json
{
  "event_time": "2026-11-28T07:15:42Z",
  "source": "vpn-firewall",
  "vpn_session_id": "session-7c91",
  "identity": "user-123",
  "role": "EMPLOYEE",
  "assigned_vpn_ip": "10.255.10.24",
  "destination_ip": "10.20.30.12",
  "protocol": "tcp",
  "destination_port": 5432,
  "decision": "DENY",
  "policy_id": "VPN-REMOTE-ACCESS-009",
  "rule_id": "DEFAULT-DENY-DB",
  "policy_version": "v1"
}
~~~

This is strictly a **learning schema**. Real platforms may omit user/role from firewall logs, requiring correlation via VPN sessions/timestamps or identity engines. Never copy raw access tokens, cookies, passwords, private keys, or customer data into SIEM.

### 19.3. Metrics to monitor

- **Share of VPN sessions meeting MFA/posture** per role.
- **Number of networks/services reachable per role**, verified via policy and testing.
- **Deny events** from VPN to DB, Management, or unapproved services; watch abnormal bursts.
- **Policy drift** across primary/backup gateways, IPv4/IPv6, and cloud.
- **Expired temporary grants still active**, or admin rights lacking owners.
- **Session-IP mapping completeness** to attribute users accurately across NAT or IP reuse.
- **DNS, route, MTU, packet loss, return path issues**, and user-facing service availability.

Never treat rising deny counts as proof of attack. Spikes can stem from DNS bugs, routing glitches, app retries, policy rollouts, or authorized testing.

## 20. Safe diagnostics on Linux

These commands only **read status and test one authorized destination**. Never alter routes, restart VPNs, flush firewalls, or scan production subnets to explore access.

~~~bash
# Inspect current interfaces and tunnel/client addresses
ip -br address

# Inspect IPv4 and IPv6 routes
ip route
ip -6 route

# Check intended route to a permitted app address
ip route get 10.20.10.15

# Check intended route to an unauthorized DB IP
# Note: seeing a route does NOT mean connecting will succeed.
ip route get 10.20.30.12

# Inspect systemd-resolved config if present
resolvectl status

# Test one HTTPS endpoint in an authorized environment
curl -sS -I --max-time 5 https://app.internal.example/
~~~

**Explanation:** `ip route get` reports local routing selection at query time; it **does not verify gateway ACLs** or prove the tunnel works end-to-end. Example addresses may not exist in your lab; substitute authorized test targets.

### 20.1. Testing a prepared TCP endpoint

~~~bash
# Test one organization-owned and authorized IP/port
nc -vz -w 3 10.20.10.15 443

# Test an expected-DENY endpoint only inside an approved test plan
nc -vz -w 3 10.20.30.12 5432
~~~

A **timeout/refused** connection alone does not prove the VPN firewall blocked properly. The app might be stopped, DNS broken, or host firewalls/routes involved. Confirm **rule ID/final action** and ensure the target lab service is listening. Run DENY probes on sensitive assets only within an **approved test window, owner, and scope**.

## 21. Safe diagnostics on Windows

~~~powershell
# Inspect IPs, interfaces, DNS, and gateways
Get-NetIPConfiguration

# IPv4/IPv6 routing table
Get-NetRoute

# IP addresses assigned to the device
Get-NetIPAddress

# Diagnose path to one authorized destination
Test-NetConnection -ComputerName 10.20.10.15 -Port 443 -InformationLevel Detailed

# Inspect per-adapter DNS servers
Get-DnsClientServerAddress

# Classic command-line routing reference
route print
~~~

**Never treat an active VPN adapter or "Connected" status as proof access is scoped.** Test from clients per actual role, verify both allowed and denied targets, and reconcile against enforcement logs.

## 22. VPN network policy test matrix

To avoid disrupting production, use **test accounts/devices and authorized targets**, or staging environments mirroring production ACLs. Never run wide scans or brute-force admin protocols.

| Test | Source/destination or scenario | Expected outcome | Evidence |
|---|---|---|---|
| **T-01** | EMPLOYEE → App HTTPS | Allow | VPN session/flow logs, HTTP success |
| **T-02** | EMPLOYEE → Direct DB | Deny | Final firewall deny at exact policy |
| **T-03** | EMPLOYEE → Management | Deny | Gateway/inter-zone firewall logs |
| **T-04** | ADMIN → Scoped Bastion service | Conditional Allow | MFA/posture, gateway log, bastion audit |
| **T-05** | EMPLOYEE → Admin bastion | Deny | Role mapping and deny rule |
| **T-06** | PARTNER → Approved API | Allow exact host/service | VPN/gateway/app logs |
| **T-07** | PARTNER → Other subnets | Deny | Inter-zone policy/flow logs |
| **T-08** | Non-compliant posture device | VPN or resource access denied | IdP/NAC/VPN policy log |
| **T-09** | User leaves group with open session | Permissions revoked per SLA/policy | Re-evaluation/revocation event |
| **T-10** | Manually adding route on test client | Cannot bypass server-side enforcement | Gateway firewall deny; lab only |
| **T-11** | Split tunnel with local LAN | Local/corporate paths match design; no extra internal access | Route table and egress logs |
| **T-12** | Full tunnel IPv4/IPv6 | Scoped cleanly without omitting IPv6 | Routes, external IP/egress policy, flow logs |
| **T-13** | Internal DNS and split DNS | Internal names resolve cleanly; out-of-scope obeys policy | Resolver config, DNS logs |
| **T-14** | Home LAN overlaps internal CIDR | Overlap detected and handled per design | Client routes, support case |
| **T-15** | App return path to VPN pool | Allowed flows succeed with clean stateful tracking | FIB/routes, flow logs, app telemetry |
| **T-16** | SNAT at VPN gateway | Downstream policies never conflate roles | NAT mappings, identity flows |
| **T-17** | VPN gateway failover | Allow/deny remains unchanged | Policy hashes/versions, failover test |
| **T-18** | Cloud site-to-site route propagation | Only authorized prefixes/scopes learned | BGP/route table audits and firewalls |
| **T-19** | Temporary grant expires | Access ceases past approved timestamp | Entitlement history and flow denies |
| **T-20** | VPN/ACL config edits | Baseline holds without opening lateral access | Diffs, CI policy tests, test report |

### 22.1. Testing must cover both ALLOW and DENY

Testing only DENY can accidentally **break DNS, SSO, or legitimate apps**. Testing only ALLOW can miss **accidentally exposed DB/Management networks**. Matrices require both, re-run **after failover or policy updates**.

### 22.2. Distinguish "missing route" from "policy block"

A client lacking a route to a sensitive subnet **helps reduce exposure**, yet does not test **server-side deny**. In authorized tests, verify gateway/firewall denials via policy inspection and logs rather than assuming a ping or netcat timeout proves security.

## 23. Runbook for deploying VPN network access restrictions

### Step 1 — Inventory and threat model

Catalog **VPN types/gateways, user roles, identity providers, client pools, subnets/VRFs, cloud attachments, apps, DNS, and management hosts**. Identify sensitive assets and potential paths bypassing the VPN firewall.

### Step 2 — Gather genuine business needs

Interview app owners and examine **authorized flow logs** to pinpoint required IPs/ports, including SSO, DNS, NTP, service discovery, and dependencies. Never assume all observed traffic is valid; misconfigured apps or malware also generate flows.

### Step 3 — Design the access matrix

Define rules by **verified role + destination service + protocol/port + environment**, default deny; specify privileged access paths and exception expiries. Tie each rule to an owner/change ticket.

### Step 4 — Verify bidirectional data paths

Check VPN tunnels, client routes, VPN gateways, inter-zone firewalls, cloud routes, host firewalls, and return paths; verify **NAT and IPv6**, ensuring no backup gateway missed updates.

### Step 5 — Pilot and measure impact

Deploy to a test/canary cohort first, run the ALLOW/DENY matrix, and monitor DNS, app SLIs, session drops, latency, and user impact. Keep previous policy versions and approved rollback ready.

### Step 6 — Group-by-group rollout

Roll out by role and asset group rather than flipping everyone simultaneously. Watch unexpected denials, tickets, admin/remote desktop tools, and VPN gateway performance.

### Step 7 — Retire exceptions and maintain

Whenever apps move subnets, providers alter routes, users switch roles, or partner contracts end, prune obsolete entitlements. Run regressions after updates to **IdP, VPN firmware, cloud routing, DNS, firewalls, IPv6, and gateway HA**.

~~~mermaid
flowchart TD
    A[Inventory VPN/roles/assets] --> B[Threat model and access matrix]
    B --> C[Design default deny + per-service allow]
    C --> D[Verify routes/NAT/IPv6/return path]
    D --> E[Pilot with allow + deny tests]
    E --> F{Right permissions & valid apps work?}
    F -- No --> G[Inspect logs, adjust scope, or roll back]
    G --> C
    F -- Yes --> H[Monitored rollout]
    H --> I[Review entitlements, exceptions, and policy drift]
    I --> B
~~~

## 24. Runbook when overly broad VPN network access is found

### Scenario

SOC discovers sessions in the EMPLOYEE role can open direct connections to the Database subnet following a firewall update. This represents **network-layer over-privilege**, even before proving unauthorized data access.

### Phase 1 – Confirm and preserve evidence

1. Record policy version, change ticket, VPN gateway, user role/pool, and reachable subnet scope.
2. Verify **actual data path**: which VPN gateway/firewall carried flows, including NAT/IPv6 or backup routes.
3. Inspect allowing rule for **overly broad sources, destination any, or wrong zone**.
4. Correlate VPN session logs, firewall allow flows, and DB/app audits to distinguish real access from mere reachability.
5. Preserve logs and config snapshots securely without exposing secrets/tokens.

### Phase 2 – Mitigate and restore policy

- Depending on urgency, apply a **precisely scoped deny rule** or roll back the verified faulty policy under operational authority.
- Preserve required business flows to front-end APIs so all staff aren't unnecessarily cut off.
- If account/device compromise is suspected, work with IAM/SOC to **revoke VPN sessions and rotate/revoke credentials/certs** by risk.
- Check gateway HA peers, IPv6, and cloud route tables for the same exposure.
- Never insert temporary **allow any** rules to rush tickets closed.

### Phase 3 – Verify

Test **EMPLOYEE → App ALLOW** and **EMPLOYEE → DB DENY**, alongside ADMIN/Partner flows, DNS/SSO, and responses. Inspect flow logs and apps. Close only once **both network access bounds and business needs pass**.

### Phase 4 – Post-incident review

Identify root cause: catch-all rules, wrong rule order, role mapping, NAT hiding identity, missing IPv6 deny, new routes, or entitlement drift. Add **policy-as-code linting, reviewers, deny-covering tests, expirations**, and automated drift checks.

## 25. Real-world scenarios to distinguish

### Scenario A — Employee has only App route yet still reaches DB

**Observation:** client received only `10.20.10.0/24` pushed route, yet an approved test shows packets reaching DB `10.20.30.12` via another path.

**Possible causes:** default route via VPN, extra routes, NAT/forwarding through an app host, or any-source firewall rule. **Lesson:** pushed routes are not enforcement.

### Scenario B — Admin enables full tunnel and loses Internet

**Observation:** post-VPN connect, public web/DNS breaks while internal apps still work.

**Possibility:** missing gateway **egress NAT/firewall/DNS** for Internet, or inconsistent IPv6 routes. Fix according to full-tunnel egress policy rather than opening internal private ranges to "fix networking."

### Scenario C — Cloud VPN up yet users cannot reach API

**Observation:** route from client to App CIDR is right and tunnel is up, yet connections time out.

**Possibilities:** cloud security group, host firewall, missing return route to VPN pool, or DNS pointing to wrong IP. Distinguish **firewall deny vs. missing return path vs. application down**.

### Scenario D — Engineer has Git rights yet sees Management

**Observation:** after opening wide routes for Git/CI, engineers reach management IPs in the same subnet or via a shared gateway.

**Cause:** subnet-wide allow instead of **service VIP/host TCP 443**, or peering/VRF leak. Fix via zone separation/microsegmentation, exact service rules, and direct management deny tests.

### Scenario E — Partner on site-to-site sees another partner's prefixes

**Observation:** a site-to-site peer advertises or learns more routes than contracted.

**Cause:** broad BGP export/import, cloud hub propagation, or unrestricted static routes. Enforce scoped prefix/route filtering and zone firewalls, verifying with partners. This can be a **route leak/segmentation flaw**, not just a remote-user issue.

### Scenario F — IAM group changed yet user retains access

**Observation:** user leaves ADMIN group in IdP, yet an existing VPN session retains admin rights.

**Possible causes:** login-time authorization snapshot, unexpired token/session, or gateway lacking role revalidation. Apply platform-appropriate **session revocation/re-evaluation** and verify in audit logs.

### Scenario G — IPv4 blocked while IPv6 reaches the service

**Observation:** direct IPv4 DB tests deny cleanly, yet corresponding IPv6 target stays reachable.

**Cause:** missing IPv6 deny policies, split DNS returning AAAA, broad IPv6 cloud routes, or IPv4-only gateway management. Test and enforce dual-stack consistently.

### Scenario H — Traffic denied post-NAT despite VPN allow policy

**Observation:** gateway lets EMPLOYEE reach app, yet a post-NAT firewall rejects the unrecognized source.

**Cause:** downstream policy expects un-NATed client pools, or shared NAT broke role mapping. Never fix by allowing the entire subnet; repair **identity propagation/NAT policies**, or enforce authorization pre-NAT.

## 26. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "VPN connected means access to all subnets." | Tunnel setup differs from authorization; enforce role- and service-based policies. |
| "Pushing only the App route guarantees DB is unreachable." | Client/default/alternate routes can exist; enforce at gateway/firewall. |
| "Full tunnel is always more secure." | Depends on egress controls, endpoint posture, capacity, and IPv6. |
| "Split tunnel strips all security." | Can stay secure with endpoint/SSE/ZTNA controls and scoped private network rules. |
| "WireGuard AllowedIPs is an app ACL." | AllowedIPs governs cryptokey routing/source checks, not target/port firewalls. |
| "IPsec traffic selectors replace firewalls." | Selectors define SA-protected traffic; network/app ACLs remain vital. |
| "MFA justifies opening all 10.0.0.0/8." | MFA never removes the need for least privilege and segmentation. |
| "Role = client-supplied header string." | Policies must rely on verified identity sources. |
| "DNS returning an IP authorizes reaching it." | DNS resolves names; it is not an access-control decision. |
| "IPv4 deny rules automatically block IPv6." | Enforce and test IPv6 ACLs/routes/DNS independently. |
| "Cloud route propagation is safe by default." | Constrain attachments/prefixes and place firewalls on the data path. |
| "Having a firewall deny rule proves traffic is blocked." | Rules work only when bound to the right interface/zone/order on the live path. |
| "Sharing one NAT IP still lets downstream see individual users." | Identity gets lost; maintain mapping or enforce pre-NAT. |
| "Ping timeout proves a resource is unreachable." | Host firewalls/ICMP/routes can drop pings; check policy-engine evidence. |
| "Leaving a group cuts VPN session rights immediately." | Depends on product session refresh/revocation mechanics. |
| "VPN encrypts contents, so apps don't need TLS." | TLS and app AuthN/AuthZ remain essential per service. |

## 27. Checklist before promoting VPN policy to production

- [ ] Inventoried VPN gateways, remote-access/site-to-site modes, user pools, subnets, VRFs, cloud, partners, and owners.
- [ ] Documented access needs by verified role, identity, device, and service.
- [ ] Enforced **default deny** at appropriate enforcement points; allow only exact destinations/services/ports.
- [ ] Prevented EMPLOYEE and PARTNER direct access to DB/Management absent approved exceptions.
- [ ] Routed ADMIN access via controlled paths like bastions or ZTNA, with MFA and auditing.
- [ ] Ensured pushed routes/split tunnels/full tunnels are **not treated as authorization**.
- [ ] For WireGuard, separated client vs. server AllowedIPs and added target-limiting firewalls.
- [ ] For IPsec, verified selectors, route-based/policy-based config, and inter-zone ACLs.
- [ ] Enforced anti-spoofing on VPN peer/client source IPs and accurate identity → pool mappings.
- [ ] Aligned policies across **IPv4/IPv6**, checked A/AAAA DNS, and closed bypasses.
- [ ] Configured DNS/split DNS/DoH/DoT so clients query only permitted resolvers/zones.
- [ ] Checked route overlaps against home LANs, partner networks, VPCs/VNets, and cloud transit.
- [ ] Confirmed return routes, stateful firewalls, and NAT preserve role enforcement.
- [ ] Segmented App/DB/Management zones with workload host/application authorization.
- [ ] Checked primary/backup gateways, HA/failover, and policy drift.
- [ ] Avoided relying on NATed source IPs as identity proof without reliable mappings.
- [ ] Enabled session revocation, entitlement expiration, and temporary-grant reviews.
- [ ] Logged VPN/AuthN/AuthZ/firewall/app events with session ID, role, source, destination, and rule ID.
- [ ] Protected logs and sensitive data; never store tokens/credentials in tickets.
- [ ] Executed test matrix with **ALLOW and DENY** for Employee, Admin, Partner, IPv4/IPv6.
- [ ] Tied changes to owners, tickets, policy versions, canaries, rollbacks, and regression tests.
- [ ] Monitored for lateral movement, policy anomalies, cloud route propagation, and bypasses.
- [ ] Never scanned, altered routes, or edited production ACLs outside approved processes.

## 28. Self-check questions

**1. Why is an encrypted VPN insufficient to protect the whole internal network?**  
Encryption secures the channel per VPN protocol; if tunnel users can reach every subnet afterward, broad network rights enable lateral movement.

**2. How do routes and firewall policies differ?**  
Routes select forwarding paths to an IP/prefix; firewall policies decide whether packets from a source may connect to a target/protocol/port.

**3. Why cannot narrow pushed routes count as standalone authorization?**  
Clients may hold other routes or be reconfigured; gateways/firewalls must enforce blocks on out-of-scope traffic.

**4. How do split tunnel and full tunnel affect private subnet permissions?**  
They mainly determine which traffic uses VPN vs. local paths. **Both still require** default deny and role/service-scoped allows at the protected network.

**5. Is WireGuard AllowedIPs enough to restrict DB access?**  
No. AllowedIPs handles cryptokey routing and source checks; server-side firewalls and authorization are still required to restrict DB destinations/ports.

**6. Why shouldn't employees get an any-port route/ACL to Database?**  
Apps should talk to DBs via authorized backends; direct DB exposure raises data-theft and lateral-movement risk if endpoints are compromised.

**7. Why might IPv4 deny rules fail to block IPv6?**  
IPv6 has independent addressing, routes, and ACLs; clients receiving AAAA records can connect over the IPv6 stack.

**8. If a client has an App route yet connections time out, what should you check?**  
VPN auth/session, final firewall action, return routes, NAT, DNS, app listeners/host firewalls, and cloud policies to isolate the cause.

**9. Why can a shared VPN NAT IP break downstream authorization?**  
Many users share that IP; downstream firewalls cannot tell ADMIN from EMPLOYEE unless identity is propagated or correlated reliably.

**10. How do you verify a user's access was genuinely revoked?**  
Check IdP groups, VPN session lifetime/revocation, enforcement points, and authorized deny tests—never directory status alone.

**11. What risk can site-to-site VPN route propagation introduce?**  
Site/partner prefixes can propagate into unauthorized zones, exposing paths to sensitive data; use import/export filters and firewalls.

**12. Why must both ALLOW and DENY flows be tested after changing VPN policy?**  
To confirm valid resources keep working while sensitive networks are not unintentionally opened; one test type alone cannot prove policy correctness.

## 29. References

- [NIST SP 800-46 Rev. 2 — Guide to Enterprise Telework, Remote Access, and Bring Your Own Device (BYOD) Security](https://csrc.nist.gov/pubs/sp/800/46/r2/final): context on securing remote access and remote devices.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): per-resource access control reducing implicit network-location trust.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): principles for designing and testing firewall rules.
- [RFC 4301 — Security Architecture for the Internet Protocol](https://www.rfc-editor.org/rfc/rfc4301): IPsec policies, Security Associations, and IP protection scope.
- [RFC 7296 — Internet Key Exchange Protocol Version 2 (IKEv2)](https://www.rfc-editor.org/rfc/rfc7296): negotiation of IPsec SAs and traffic selectors.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): modern TLS foundation for services and certain tunnel designs.
- [WireGuard — Cryptokey Routing](https://www.wireguard.com/#cryptokey-routing): semantics of AllowedIPs and peer mapping.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): IPv4 private ranges and address-design notes.
- [RFC 4193 — Unique Local IPv6 Unicast Addresses](https://www.rfc-editor.org/rfc/rfc4193): IPv6 ULA in private network architectures.
- [RFC 4632 — Classless Inter-domain Routing (CIDR)](https://www.rfc-editor.org/rfc/rfc4632): prefix/routing and address-block allocation principles.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): risk governance, protection, detection, response, and recovery.

**Remember:** Restricting networks over VPN is not merely configuring tunnels or route lists, but enforcing **least privilege along the actual path**: verify user/device identity, identify genuinely needed subnets and services, apply **default deny + role/destination/port allows**, and govern IPv4/IPv6, DNS, NAT, return paths, and cloud propagation. Success is proven when **permitted connections stay operational and unauthorized connections are demonstrably blocked**.
