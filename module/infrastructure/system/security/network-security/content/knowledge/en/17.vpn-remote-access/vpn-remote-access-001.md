# Site-to-site and remote access VPN in network security architecture

**Virtual Private Network (VPN)** creates a protected communication channel between endpoints over an untrusted or partially trusted network infrastructure, typically the Internet. VPN technologies can provide **encryption, integrity protection, peer authentication, and/or access control**, depending on the protocol and implementation. Two common models are **site-to-site VPN** — connecting two networks or multiple sites — and **remote access VPN** — allowing remote users/devices to access authorized resources.

Distinguishing these two models is critical: a site-to-site tunnel authenticates **gateway to gateway**, whereas remote access typically requires authenticating **specific users and devices**. In both cases, establishing a tunnel successfully **does not mean** every internal resource is permitted to be accessed, the endpoint is safe, or data continues to be encrypted after leaving the tunnel.

This is part of the **SECURITY_NETWORK_SECURITY** module, where VPN is studied alongside firewalls/NGFWs, network segmentation, IDS/IPS, connection authentication, DNS protection, intrusion monitoring, and hybrid/cloud network architecture. The lesson progresses from fundamentals to deployment, operations, monitoring, testing, and incident response, prioritizing configurations that can be explained and verified.

## 1. Learning objectives

After this lesson, learners can:

1. Compare **site-to-site VPN** and **remote access VPN** by tunnel endpoints, identity, routing, scale, and trust boundaries.
2. Explain **data plane/control plane**, IPsec ESP, IKEv2, and the difference between **policy-based** and **route-based VPN**.
3. Distinguish **IPsec/IKEv2**, **TLS-based** VPNs, and **WireGuard** without conflating security features and deployment models.
4. Design **authentication, MFA, authorization, device posture**, segmentation, and logging for remote users.
5. Understand **full tunnel, split tunnel, DNS resolution, IPv4/IPv6**, overlapping CIDR, MTU/MSS, and common routing errors.
6. Implement the principles of **least privilege, defense in depth, and Zero Trust** on VPN infrastructure.
7. Read logs, distinguish **handshake, authentication, route, DNS, firewall, MTU, and application** errors, and maintain recovery runbooks.
8. Write an acceptance matrix covering both **allowed flows** and **flows that must be denied**.

## 2. What problem does a VPN solve?

When two systems transmit data over the Internet, external parties can observe network metadata, influence the path, or attempt to interfere with traffic if the application/protocol does not protect itself properly. A VPN creates a **logical tunnel** between endpoints to protect the selected portion of traffic according to protocol and policy.

A properly configured VPN can help:

- Protect the **confidentiality and integrity** of data within the encrypted tunnel scope.
- Authenticate both tunnel ends or peers according to the supported mechanism.
- Allow branch networks to access central services without exposing every service to the Internet.
- Enable remote employees to connect to authorized networks or applications.
- Centralize policy enforcement, monitoring, and connection management.

However, a VPN **does not automatically solve**:

- A remote computer infected with malware or an unpatched device.
- A user with valid credentials who is **not authorized** to access specific data.
- Lack of segmentation between VLANs/tenants or partner networks.
- Internal services with SQLi, XSS, broken access control, or exposed secrets.
- Data flows outside the tunnel, traffic after exiting the tunnel, and incorrect routing.
- Session theft, phishing, or data leakage by over-privileged accounts.

**A VPN protects a transmission path and creates an access control point; applications must still authenticate, authorize, and handle data securely.**

## 3. Site-to-site VPN vs. remote access VPN: direct comparison

| Criterion | **Site-to-site VPN** | **Remote access VPN** |
| --- | --- | --- |
| Goal | Connect branch offices, data centers, cloud, partners | Grant access to remote users/devices |
| Tunnel endpoints | Gateway/router/firewall at each site | VPN client or browser/agent and VPN gateway |
| Core identity | Peer/gateway, sometimes tied to organization/tunnel | User, device, session, and gateway |
| Inner addressing | Subnets/VRFs/prefixes on both sides | Client-assigned IP, DNS, and pushed internal routes |
| Authentication method | Certificate or PSK by design, depending on protocol | MFA, SSO/IdP, device certificate, posture as supported |
| Route control | Static route, BGP/OSPF, or tunnel selectors | Full tunnel or split tunnel, client routing/policy |
| Access scope | By advertised networks and firewall policy | By user/group/device/app and network policy |
| Common issues | CIDR overlap, route asymmetry, tunnel failover | MFA, DNS leak, unknown device, split/full route, client OS |
| Trust scope | Between domains/sites connected by the tunnel | From less-trusted endpoints to enterprise resources |
| Telemetry | Tunnel health, SA, BGP, traffic, reachability | Login success, posture, route, DNS, app access, user impact |

### 3.1. Two sample architectures

```mermaid
flowchart TD
    Internet["Internet / untrusted network"]
    G1["Gateway Site A\nFirewall / IPsec"]
    G2["Gateway Site B\nFirewall / IPsec"]
    A["LAN A\n10.10.0.0/16"]
    B["LAN B\n10.20.0.0/16"]
    Laptop["Employee laptop\nVPN client"]
    RA["Remote access gateway\nIdP / MFA / posture"]
    App["Internal application\nsegmented access"]
    A --- G1
    G1 <-->|"Site-to-site encrypted tunnel"| Internet
    Internet <-->|"Site-to-site encrypted tunnel"| G2
    G2 --- B
    Laptop -->|"Remote access tunnel"| Internet
    Internet --> RA --> App
```

The diagram consolidates multiple flows into a single Internet icon for illustration. In practice, one must distinguish **tunnel endpoints, routing connections, ACLs/firewalls, NAT, IdP protection, HA, and return paths**.

### 3.2. One gateway can serve both models

An NGFW or VPN appliance can simultaneously connect:

- Site-to-site tunnels to data centers and cloud.
- Employee remote access.
- Partner/service provider tunnels.

This is convenient but creates **shared-resource risk**: crypto CPU, session tables, public IPs, route tables, and management ports may experience contention. **Policies, network zones, identities, quotas/monitoring** must be separated; avoid assuming that similar-looking VPN connections are equally trustworthy.

## 4. Foundational concepts: tunnel, encapsulation, and encryption

**Tunneling/encapsulation** wraps a data unit inside another protocol for transport across an intermediate network. **Encryption** protects content using cryptographic algorithms and keys; these are two distinct concepts.

Example of an internal IP packet traversing IPsec tunnel mode:

```text
[Outer IP: VPN Gateway A -> VPN Gateway B]
[ESP header | Encrypted/authenticated inner IP packet | ESP trailer/tag]
                          |
                          v
[Inner IP: Host A -> Host B]
[Original transport payload, e.g. TCP/TLS/application data]
```

Exact ESP structure depends on the mode, algorithms, and options; the diagram does not fully depict SPI/sequence number/padding/IV, NAT traversal, or UDP-encapsulated ESP.

A site-to-site network can transport multiple internal IPs over the same logical tunnel. Remote access VPN may assign a virtual interface/IP to the device or provide application connectivity via port/proxy, depending on the product type.

### 4.1. Control plane and data plane

| Component | Responsibility | Examples |
| --- | --- | --- |
| **Control plane** | Peer establishment, authentication, parameter/key negotiation, policy, routes | IKEv2, BGP over tunnel, client provisioning |
| **Data plane** | Processing permitted packets, encryption/decryption, anti-replay, forwarding | IPsec ESP, WireGuard transport, TLS VPN tunnel |
| **Management plane** | Policy definition, certificate/key lifecycle, auditing | VPN controller, firewall manager, IdP integration |
| **Observation plane** | Monitoring status, traffic, errors, and security | VPN gateway logs, SIEM, flow logs, endpoint telemetry |

A tunnel may have its **control plane still "up" while the data plane is broken** due to routes, selectors, MTU, firewall, or return path. Therefore, "IKE established" is not sufficient proof that an application works.

## 5. IPsec: common technology for site-to-site and remote access

**IPsec** is a suite of mechanisms protecting data at the IP layer. Two components must be distinguished:

- **IKEv2 (Internet Key Exchange version 2):** negotiates Security Associations (SAs), authenticates peers, and establishes/rotates keys according to standards.
- **ESP (Encapsulating Security Payload):** protects data traffic, typically providing encryption and authentication/integrity protection when configured with appropriate algorithms.

**AH (Authentication Header)** also belongs to the IPsec suite but does not encrypt data, is less common in modern VPN deployments, and faces NAT compatibility limitations. When saying "IPsec VPN" in operations, check specifically how **ESP and IKE** are used rather than assuming every IPsec configuration has identical properties.

### 5.1. IKE SA and CHILD SA

A practical way to understand them:

- **IKE SA** protects IKE control exchanges between two peers.
- **CHILD SA** holds parameters protecting traffic with ESP, including algorithms, keys, traffic selection parameters, and related attributes.
- **Rekey/reauthentication** occur according to lifetimes, policy, and compatibility; they do not necessarily share the same schedule.
- Multiple CHILD SAs may exist depending on the number of networks/traffic selectors and implementation approach.

```mermaid
sequenceDiagram
    participant A as VPN Gateway A
    participant B as VPN Gateway B
    A->>B: IKE_SA_INIT (proposals, DH, nonce)
    B-->>A: IKE_SA_INIT response
    A->>B: IKE_AUTH (identity / authentication, CHILD SA request)
    B-->>A: IKE_AUTH response
    Note over A,B: IKE SA + CHILD SA(s) established
    A->>B: ESP-protected data
    B-->>A: ESP-protected data
    Note over A,B: CREATE_CHILD_SA / INFORMATIONAL used as needed per protocol
```

This is a logical-level diagram, not a complete transcript. Packet traversal through NAT, address changes, or use of IKEv2 extensions depends on reality.

### 5.2. Ports and protocols to know

| Component | Common value | Notes |
| --- | --- | --- |
| IKE | UDP **500** | IKE establishment and management |
| NAT Traversal (NAT-T) | UDP **4500** | ESP may be encapsulated in UDP when NAT-T is used |
| ESP | IP protocol **50** | **Not TCP/UDP port 50** |
| AH | IP protocol **51** | Not UDP/TCP port 51 |
| DNS/IdP/PKI | Design-dependent | Needed for certificate issuance, authentication, name resolution, or trust status |

**Do not open all traffic into the internal network just because UDP 500/4500 is open to the gateway.** Distinguish **VPN control connections to the gateway** from **decrypted inner tunnel traffic** and apply firewall policies to internal flows.

### 5.3. NAT traversal and asymmetry

When a peer sits behind NAT, IPsec must handle outer address/port translation by NAT. **NAT-T** supports encapsulating ESP inside UDP when appropriate, but NAT devices, firewalls, UDP timeouts, ISPs, CGNAT, and routing can still cause failures.

For example, if two peers authenticate successfully but application traffic dies after an idle period, check **NAT mapping lifetime, DPD, rekey, routes, and firewall sessions** instead of immediately concluding encryption is broken.

## 6. Security Associations, selectors, and route-based/policy-based IPsec

Many IPsec products offer two configuration models:

### 6.1. Policy-based VPN

Traffic is selected by **traffic selectors / encryption domains** attached to policies: for example **10.10.0.0/16 ↔ 10.20.0.0/16**. Both peers need compatible selections and policies; handling of subnet pairs, CHILD SAs, and broad/narrow selectors can vary by product.

**Advantages:** suitable for relatively fixed subnet pairs and legacy systems.

**Limitations:** adding/removing subnets or connecting many parties can make selector lists complex; prone to "Phase 1 up, Phase 2/CHILD SA mismatch" issues if the two ends fall out of sync.

### 6.2. Route-based VPN

The device uses a **virtual tunnel interface (VTI)** or equivalent tunnel interface. Routes are directed into the tunnel via the routing table/static routes/dynamic routing, and traffic is protected by IPsec according to platform configuration.

**Advantages:** well-suited for many subnets, hybrid/cloud connectivity, BGP over tunnel, and policy adjustments via routing.

**Limitations:** having a tunnel interface does not automatically guarantee any subnet is permitted. **Routing, IPsec SA/selectors, NAT, and firewall** must still be consistent.

| Topic | Policy-based | Route-based |
| --- | --- | --- |
| How traffic is identified | Selectors and security policy | Route to tunnel interface + IPsec policy |
| Changing subnet count | May require editing selector pairs | Often easier to adjust routes |
| Dynamic routing | Platform-dependent, can be complex | Usually suitable if product supports it |
| Troubleshooting focus | Selector/SA matching and policy | Tunnel interface, route, SA, firewall |
| Security boundary | Selectors and policy | Routes **do not replace ACLs/firewalls** |

### 6.3. Questions both sides must agree on

1. What is the outer IP/peer identity of each gateway?
2. Is PSK, certificate, or another authentication method used?
3. Which IKEv2 and crypto proposals are supported by both sides?
4. Which inner subnets/traffic selectors are allowed?
5. Which path does routing take to each inner prefix?
6. Is NAT exemption or translation used?
7. Which applications does the firewall allow after decryption?
8. How are Child SA lifetime, rekey, DPD/keepalive, and failover configured?
9. Are there any overlapping IPv4/IPv6 addresses or CIDRs?
10. Who is authorized to modify configuration and what are the rollback criteria?

## 7. TLS-based VPN and WireGuard: do not equate them with IPsec

Beyond IPsec/IKEv2, remote access models also use **TLS-based** VPNs or other protocols.

### 7.1. TLS-based VPN

Some solutions use **TLS** as the protection channel and support:

- **Client tunnel:** an agent creates a virtual network interface or proxy to forward broad traffic.
- **Clientless portal:** users access specific web apps/targets via a portal or reverse proxy; does not necessarily provide IP access to all subnets.
- **Application-specific access:** opens sessions to controlled applications rather than placing the device onto the entire network.

The label **"SSL VPN"** is often a commercial/historical name; many modern products actually use TLS instead of legacy SSL. Check the product's **TLS version, authentication method, client mode, TCP/UDP transport, and authorization capabilities**.

### 7.2. WireGuard

**WireGuard** is a distinct VPN protocol, not an IPsec profile or a TLS VPN variant. It uses a **public-key peers** model, establishes connections in its own way, and maps **AllowedIPs** per peer.

Key points:

- Public keys identify peers at the protocol layer, but **do not natively provide MFA, SSO, or user lifecycle management**.
- **AllowedIPs** relates to address/route selection and peer source binding; behavior must be understood per implementation.
- Provisioning, peer revocation, resource authorization, posture, and auditing require additional tooling/processes at scale.
- Cryptographic protocol parameters must not be arbitrarily "swapped for weaker ciphers"; keep implementations updated and manage keys properly.

### 7.3. Protocol/model selection table

| Model/technology | Typically suited for | Design considerations |
| --- | --- | --- |
| **IPsec IKEv2 site-to-site** | Branch ↔ data center, cloud ↔ on-prem | Selectors/VTI, peer trust, routing, NAT-T, HA |
| **IKEv2 remote access** | Managed clients, OS-integrated VPN | User/device auth, certificate/MFA, route push, client support |
| **TLS VPN tunnel** | Remote users, diverse OSes, gateway policies | SSO/MFA, client posture, split tunnel, proxy/DNS |
| **Clientless TLS portal** | Access to a group of supported web/apps | App compatibility, per-app AuthZ, cookie/session isolation |
| **WireGuard** | Point-to-point/site/remote links with proper management tooling | Public-key lifecycle, AllowedIPs, identity integration |
| **ZTNA / per-app access** | Access to services by identity/context without opening the whole network | IdP, device posture, application connector, policy, and observability |

**Selection does not depend solely on encryption algorithms.** IdP/MFA integration, key operations, endpoint support, routing, segmentation, and monitoring often determine real-world security.

## 8. Site-to-site VPN: designing from trust boundaries

Suppose an enterprise has:

- **Site A:** application subnet **10.10.10.0/24**, management **10.10.90.0/24**.
- **Site B:** user work subnet **10.20.20.0/24**, IoT devices **10.20.80.0/24**.
- **VPN:** connects Site A ↔ Site B over the Internet.
- **Goal:** Site B users access application systems at Site A, while IoT/guest cannot access management.

```mermaid
flowchart LR
    A["Site A\nApplication zone\n10.10.10.0/24"]
    Admin["Site A\nManagement\n10.10.90.0/24"]
    GA["Gateway A\nIPsec / Firewall"]
    Cloud["Internet"]
    GB["Gateway B\nIPsec / Firewall"]
    B["Site B\nUser zone\n10.20.20.0/24"]
    IoT["Site B\nIoT zone\n10.20.80.0/24"]
    A --- GA
    Admin --- GA
    GA <-->|"IPsec tunnel"| Cloud
    Cloud <-->|"IPsec tunnel"| GB
    GB --- B
    GB --- IoT
```

**Just because subnets sit behind a VPN gateway does not mean they should automatically traverse the tunnel.** The design must separate routing from traffic authorization.

### 8.1. Flow matrix

| Source | Destination | Example service | Decision |
| --- | --- | --- | --- |
| Site B User **10.20.20.0/24** | Site A App **10.10.10.0/24** | HTTPS to approved app | Controlled Allow |
| Site B IoT **10.20.80.0/24** | Site A Management **10.10.90.0/24** | SSH/RDP/management | Deny |
| Site B User | Site A Management | Arbitrary administration | Deny, except authorized users via dedicated admin path |
| Site A App | Site B User | Return traffic permitted by stateful firewall | Only for valid sessions/services |
| Site B Guest | Site A all subnets | Internal | Deny |

The matrix must be enforced in **firewall/ACL/segmentation**; IPsec routes or selectors are only part of it. When using stateful firewalls, consider **symmetric return paths and session tracking**.

### 8.2. Protecting partners and third parties

A B2B tunnel usually verifies only the **partner organization's gateway**, not whether every user/device inside the partner network is trustworthy. Therefore:

- Only advertise/permit **specific prefixes and services**.
- Place partners in a separate zone/VRF to avoid route leaks.
- Require independent **application authentication and authorization**.
- Document contracts, flow owners, expiration dates, and revocation conditions.
- Monitor accessed services, not just tunnel status.
- Review configuration whenever the partner changes networks, NAT, or suffers a security incident.

## 9. Remote access VPN: user and device identity

Remote access typically brings an **endpoint outside the corporate network** within reach of internal resources. It may be a home laptop, mobile device, or contractor-managed machine.

An access session should evaluate at least:

- **User identity:** who is the user, how did they authenticate, and which groups/roles do they belong to?
- **Device identity:** does the machine have a certificate/is it managed?
- **Device posture:** is the OS patched, disk encrypted, EDR running, and security configured per policy?
- **Session context:** login location/risk, time, anomaly detection, and session lifecycle.
- **Resource authorization:** which apps/subnets and protocols may this user access?
- **Continuous monitoring:** when a user is disabled or a device loses compliance, how long does access persist?

### 9.1. MFA and SSO/IdP

**MFA (Multi-Factor Authentication)** reduces risk when only a password is exposed, but must still use appropriate authentication methods and proper session management. For solutions integrating **SAML/OIDC or an IdP**, determine:

- Which **IdP, audience/client ID** the VPN gateway trusts and how it validates assertions/tokens.
- Whether MFA applies properly to groups/exceptions; is there any "legacy fallback" bypassing MFA?
- Whether token assertions check expiration, replay protection, issuer/audience/signature, and clock synchronization.
- When a user loses permissions, changes groups, or is locked, how are **existing VPN sessions** handled?
- Whether break-glass and admin access procedures are protected and monitored.

**SSO does not automatically equal MFA**, and **MFA does not replace resource-level authorization** at the application. Pay special attention to clients/protocols that do not support modern IdPs or legacy endpoints.

### 9.2. Device certificates and PSK

For IPsec gateways and certain remote access clients, **certificate-based** authentication binds identity to a public key and manages lifecycle through PKI.

Operational comparison:

| Mechanism | Benefits | Limitations |
| --- | --- | --- |
| **Pre-shared key (PSK)** | Simple with a small number of peers | Hard to rotate when shared broadly; compromise affects multiple connections |
| **Certificate-based authentication** | Specific peer identity, manageable issuance/revocation lifecycle | Requires CA/PKI, trust chain, renewal, revocation, and private key protection |
| **User password + MFA** | Controls user identity with an additional factor | Requires an IdP and secure session policy |
| **Device certificate + user MFA** | Combines device and user verification | Requires policy integration, device management, and lost-device recovery |

**Never put private keys, PSKs, or tokens into logs, tickets, shared files, or training config templates.** Prefer storing keys in keystore/TPM/HSM where appropriate.

### 9.3. Authorization after VPN connection

Employees in **Sales** may only need access to CRM, whereas **SREs** need certain monitoring systems. If both share a VPN pool and the firewall simply allows "VPN subnet → Internal ANY", authorization granularity is poor.

Map **identity/group/device posture → network zone/policy → application resource**, combined with application-level authentication. An IP assigned to a client does not prove who currently owns it, especially over time/HA/NAT.

## 10. Full tunnel and split tunnel

**Full tunnel** and **split tunnel** describe **which traffic from a remote access client is sent into the tunnel**.

### 10.1. Full tunnel

With a full tunnel, most or all client network traffic is routed through the VPN gateway by design, including Internet egress if policy requires it. The enterprise can apply centralized DNS/filtering/logging.

Benefits: centralized egress control, easier enforcement of certain Internet policies, and reduced uncontrolled direct paths.

Limitations:

- Increases bandwidth/CPU/proxy load at the central site.
- Introduces trombone paths, latency, and bottleneck risk.
- Hotel/captive portal logins and local device communication may require carefully scoped exceptions.
- **Does not guarantee all traffic goes through the tunnel**: must verify both IPv4/IPv6, interfaces, applications, proxies, and failover.

### 10.2. Split tunnel

With a split tunnel, only designated prefixes, domains/applications, or flows traverse the VPN; other flows go to the local Internet.

Benefits: reduces VPN load, optimizes paths to SaaS/video meetings/CDNs when the enterprise does not need central hairpinning.

Limitations:

- The endpoint connects simultaneously to external networks and internal resources, raising endpoint protection requirements.
- DNS and routing can become inconsistent, causing internal name leaks or misrouted connections.
- Traffic may bypass policy if routes, IPv6, resolvers, or app-specific proxies are misconfigured.
- Central monitoring will not see all Internet traffic from the device.

### 10.3. Comparison table

| Criterion | Full tunnel | Split tunnel |
| --- | --- | --- |
| Internet path | Typically via VPN egress | Can go locally |
| Gateway load | Higher if all traffic traverses tunnel | Lower in many scenarios |
| Central visibility | Higher within tunnel scope | Sees only traffic routed via VPN |
| SaaS/video performance | May suffer hairpinning | Usually reduces hairpinning when configured properly |
| DNS | Must ensure resolver/search domains and IPv6 are right | Must resolve **split DNS/NRPT** appropriately |
| Endpoint security | Still mandatory | Especially critical due to multi-network operation |
| Internal access scope | Determined by ACL/AuthZ, **not automatically by full/split** | Also requires ACL/AuthZ |

There is no "always safest" choice for every enterprise. Base the decision on **risk level, data policy, visibility, bandwidth, device management, and target applications**.

### 10.4. Split DNS and domain-based routing

An internal application may have a hostname **crm.corp.example.net** that resolves only via corporate DNS. If a remote client sends queries to a public resolver, it may receive NXDOMAIN, an unexpected IP, or leak internal names in external query logs.

The design must specify:

- Which resolver handles internal domains, public domains, and private cloud zones.
- Whether the VPN client pushes DNS, search suffixes, or Windows Name Resolution Policy Table (NRPT) if used by the solution.
- Whether client/app-enabled DoH/DoT complies with enterprise policy.
- Whether both **A and AAAA** are resolved and routed properly.
- When VPN drops, whether the device continues using stale resolvers/routes incorrectly.
- Whether DNS queries over the tunnel have appropriate access limits and logging.

**Working DNS does not mean traffic to the resolved IP traverses the right tunnel.** Verify both the DNS answer and the route/next hop.

## 11. IPv4, IPv6, and out-of-tunnel leaks

A VPN design tested on IPv4 can overlook **IPv6**, leaving the client accessing the Internet over IPv6 outside the tunnel even though IPv4 is routed through the VPN.

Items to verify:

1. Does the VPN client support **IPv6 tunneling/IPv6 routes**?
2. If full tunnel, do **::/0** and IPv6 route/policy mechanisms follow the design?
3. If split tunnel, are IPv6 prefixes of internal resources routed properly?
4. Does AAAA DNS return addresses reachable by the client?
5. Do firewalls/ACLs/NGFWs have equivalent **IPv6** rules where needed?
6. Does the device have multiple interfaces with differing route metrics?
7. Can applications using **Happy Eyeballs** choose IPv6 over a different path than intended?

**Do not disable IPv6 system-wide by default as a security fix.** That is an architectural change that can break applications and requires an approved plan. The goal is **complete policy coverage for both protocols**.

### 11.1. Kill switch and connectivity on VPN drop

Some remote access clients offer a **kill switch/always-on** feature: restricting traffic outside the tunnel when the VPN has no connection, per policy. Enforcement varies by OS, client privileges, interfaces, captive portals, and administration.

Testing must prove:

- When VPN drops unexpectedly, are sensitive flows blocked as designed?
- Are exceptions needed to reach the IdP, DHCP/DNS to re-establish the VPN?
- When the device sleeps/wakes or switches Wi-Fi, are routes and DNS restored?
- Is IPv6 controlled equivalently to IPv4?
- Do apps insecurely reuse sessions after path changes?

Do not treat an "always-on" UI label as sufficient technical proof; **test paths and logs**.

## 12. Routing in site-to-site: static routes and dynamic routes

Connecting two networks over VPN requires **both forward and return paths**. Routing determines which tunnel interface/next hop a packet is sent to, while IPsec determines which packets are protected under SAs/policies.

### 12.1. Static routes

Reasonable when there are few subnets and a stable topology. Example at Site A:

```text
Destination 10.20.20.0/24 -> VPN-Tunnel-B
Destination 10.20.80.0/24 -> no route / blocked by policy (if not approved)
```

This is a routing intent sketch, not commands to paste into a router. Routing at Site B and firewalls must be compatibly configured; without a return path, packets may reach Site B while responses go the wrong way.

### 12.2. Dynamic routing over tunnel

Some site-to-site systems run **BGP** (common with cloud/hybrid), OSPF, or another protocol over VTI/overlay.

Design requirements:

- Neighbors/ASNs and trust boundaries.
- **Inbound/outbound prefix filters**, never blindly learning every route from a partner.
- **Local preference, MED, metrics** aligned with the failover model.
- Max-prefix, route withdrawal, and BFD/DPD where appropriate.
- Verifying next-hop reachability and FIB on both sides.
- Protecting routing neighbors/sessions as supported.
- Not advertising management/default/guest prefixes outside scope.

**BGP Established only indicates the BGP peering is active**; it does not confirm CHILD SA, firewall policy, MTU, application authentication, or return paths are all correct.

## 13. CIDR overlap, NAT, and domain names in multi-network connections

### 13.1. Overlapping subnets

For example, both Site A and Site B use **10.10.0.0/16**. A host at Site A trying to reach **10.10.20.15** at Site B may treat it as local or collide with internal assets.

Consequences:

- Ambiguous routes and wrong next hops.
- IPsec selectors/child SAs failing to match expectations.
- DNS returning IPs unreachable from the other side.
- Firewall logs hard to attribute to the right site.
- Monitoring systems confusing assets.

Strategies to consider:

1. **Renumbering/IPAM** long-term, with a migration plan.
2. **Translated subnet/NAT across the tunnel** for short-term integration, with clear mapping tables.
3. **VRF/segmentation** to separate routing domains and choose appropriate interconnection points.
4. **Application via proxy/API** instead of direct IP connectivity if services support it.
5. **DNS views** aligned with translated addresses and query sources.

Do not assume changing destination NAT on one side alone suffices: consider **return path, source NAT, logs, selectors, ACLs, and domain names** together.

### 13.2. NAT exemption

In many site-to-site designs, internal networks communicating over a tunnel **should not undergo SNAT like regular Internet egress traffic**. Devices may use policy NAT bypass/exemption or dedicated conditions.

If NAT is applied incorrectly:

- Source/destination may fail to match traffic selectors.
- The remote firewall fails to recognize the expected source network.
- Return routes send packets to an invalid translated address.
- Logs record IPs that do not match inventory.

In **overlapping CIDR** cases, NAT may be intentional; what matters is a **consistent mapping design**, not "disable NAT on every VPN".

## 14. MTU, MSS, fragmentation, and performance

VPN encapsulation adds overhead to packets: outer IP, ESP, UDP encapsulation for NAT-T, TLS/WireGuard headers, or other fields. If an original packet is near the path MTU, the encapsulated packet may exceed **Path MTU**.

### 14.1. Typical symptoms

- VPN handshakes and small pings succeed, yet websites load slowly or large requests time out.
- File transfers or TCP applications stall as payload size increases.
- One direction transfers fine while the other experiences packet loss.
- Fails only over cellular, LTE, PPPoE, or nested tunnels.
- ICMP **Fragmentation Needed** (IPv4) or **Packet Too Big** (IPv6) is improperly filtered, breaking PMTUD.

### 14.2. Prevention and proper remediation

- Measure the **end-to-end path** appropriately; do not deduce MTU solely from VPN type.
- Adjust **tunnel interface MTU** or **TCP MSS clamping** with testing where supported by the product.
- Permit necessary ICMP/ICMPv6 for safe PMTUD operation; do not block all ICMP.
- Distinguish IPv4 fragmentation from IPv6, since IPv6 routers do not fragment packets like IPv4.
- Inspect gateway CPU, crypto throughput, connections/s, packet drops, and offload.
- Ensure MTU changes do not negatively affect voice/video, UDP, or other applications.

**No single generic MSS setting is guaranteed right across all infrastructures** because overhead depends on mode, NAT-T, IPv4/IPv6 addressing, protocol, and underlay path.

## 15. Cryptographic design and key lifecycle

VPN security is not just "has AES" or "has TLS"; one must evaluate the entire **protocol version, key exchange, peer authentication, integrity, replay protection, AEAD algorithms, certificate validation, and key lifecycle**.

### 15.1. Modern crypto principles

- Prefer maintained protocol versions and **organization-approved crypto suites**.
- With IPsec/IKEv2, use strong key exchange and authentication mechanisms, considering **PFS** when required.
- Modern AEAD algorithms such as **AES-GCM** or **ChaCha20-Poly1305** are used in appropriate supported contexts/protocols.
- Avoid **DES, 3DES, RC4, MD5 as weak choices**, deprecated legacy variants, and unnecessary weak fallback configurations.
- Verify **peer identity** (certificate subject/SAN, expected identity, CA chain/trust), not just that the tunnel completes a handshake.
- Protect private keys, PSKs, and secrets; restrict configuration access.
- Maintain processes for **rekey/renew/rotation, revocation, and certificate expiration handling**.

Do not draw conclusions from an algorithm name alone. A strong cipher cannot save an environment with **leaked shared PSKs, misconfigured trust stores, or a gateway accepting the wrong peer**.

### 15.2. Rekey and dead peer detection

Operational issues include:

- CHILD SA expiration and failed rekey causing traffic blackouts even while IKE SA persists.
- Peer link loss with slow tunnel health updates if keepalive/DPD has not detected it.
- NAT state timeout dropping idle traffic.
- Clock skew or certificate expiration affecting authentication.
- HA failover changing peer endpoints and altering SA/route state.

Design **lifetime, DPD, keepalive, reauthentication, and failover** according to actual product capabilities. Do not arbitrarily set aggressive low timeouts just for "fast detection" when they can trigger constant reconnects on unstable cellular networks.

## 16. Least privilege, segmentation, and Zero Trust

Traditional VPNs are often described as "once on the VPN, you are inside the corporate network." This model facilitates **lateral movement** if a remote device is compromised or an account is over-privileged.

### 16.1. Segmentation for remote access

A policy might include:

| Identity / device | Access source | Permitted resources | Conditions |
| --- | --- | --- | --- |
| Sales employee, managed | Sales VPN pool | CRM HTTPS | MFA, device posture, session TTL |
| SRE, managed | Admin/SRE VPN pool | Approved monitoring and administration | Strong MFA, PAM/JIT if applicable |
| Contractor | Partner VPN pool | One specific application | Contract validity, role, time window |
| Unmanaged BYOD | Remote access | Low-sensitivity web portal if policy permits | No full-network IP access |
| Unknown device | Untrusted connection | No internal resource access | Deny, guide device enrollment |

These are **policy examples**, not guarantees that every product supports all condition types. **Role, device posture, subnet, and application** can be enforced at multiple points: IdP, VPN gateway, firewall, NAC, ZTNA broker, and the application itself.

### 16.2. How VPN differs from Zero Trust Network Access (ZTNA)

**ZTNA** aims to grant access based on **identity, device/context, and individual application/resource**, instead of granting reachability to an entire network upon entering a tunnel.

| Question | Typical traditional VPN | ZTNA/per-app model |
| --- | --- | --- |
| Network or app grant? | Usually grants network reachability by route/ACL | Can grant per-application access |
| Which identity decides? | User/cert/VPN address, integration-dependent | User/device/context and policy at broker/connector |
| Lateral movement / scanning | Requires segmentation/firewall controls | Reduces direct exposure when properly enforced |
| Arbitrary protocol compatibility | Site-to-site/network VPN has an advantage | Depends on app and connector approach |
| Endpoint trust dependency | Yes | Still yes; not immune to malware |
| Replaces firewall/AuthZ? | No | Also no |

**ZTNA is not an encryption algorithm** and does not automatically replace site-to-site VPNs for every workload type. Both models can coexist; many modern VPN products also support granular identity-aware policies.

## 17. HA, capacity, and DDoS design for VPN gateways

A VPN gateway can be a traffic aggregation point for thousands of clients or many sites. Design must evaluate:

- Number of **concurrent tunnels/users/peers**.
- IKE/TLS handshakes or new sessions/s.
- Crypto throughput with related firewall/IPS/WAF inspection enabled.
- CPU during mass rekeying or post-outage storms.
- Internet bandwidth, pps, packet loss, and latency.
- Platform license/user limits and quotas.
- Session/SA synchronization in HA and failover behavior.
- Certificate/IdP/DNS/OCSP/CRL dependencies where applicable.
- Public path to the VPN gateway, upstream DDoS controls, and a dedicated management zone.

**VPN availability is not measured merely by "gateway powered on."** If the IdP fails, DNS stops returning internal names, or BGP routes vanish, remote users may still be unable to work.

### 17.1. Site-to-site primary/backup

Common model:

- Primary: private link or IPsec tunnel over ISP A.
- Backup: IPsec tunnel over ISP B.
- Routing: health-tracked static routes or BGP with appropriate policy.
- Firewall: stateful sessions, NAT, and return routes must adapt.

When primary fails, verify **route withdrawal/selection, CHILD SA, return paths, firewall NAT state, and applications**. Do not treat BGP Established or a "green" tunnel as end-to-end health proof.

### 17.2. Remote access HA

Gateways in a cluster may share:

- Public entrypoint/DNS.
- User/session capacity.
- Certificates/policies and configuration versions.
- Connectivity to IdP, device posture service, DNS, and applications.
- Session persistence/reconnection mechanisms during failover.

Some products **do not** seamlessly migrate all active encrypted sessions to another node; clients may need to reconnect. Practical criteria are recovery time, secure reauthentication, and task completion after failover, rather than assuming zero packet loss.

## 18. VPN in cloud and hybrid networks

Cloud VPNs connect on-prem to cloud VPCs/VNets, or cloud environments to each other. Components often include **VPN gateways, virtual route tables, security groups/NACLs, transit/hub-and-spoke, BGP, firewall services, and IAM systems**.

### 18.1. Boundaries requiring control

| Boundary | Risk | Defense |
| --- | --- | --- |
| Public VPN gateway | DDoS, service probing, weak authentication | Protocol/crypto hardening, MFA or certificate, upstream controls |
| Tunnel ↔ cloud subnet | Routes broader than required | Prefix allowlists, route table segmentation |
| Cloud ↔ on-prem return path | Asymmetry/NAT | Test FIB on both sides, flow logs |
| Workload ↔ workload | Lateral movement despite working site-to-site | SG/NACL/firewall and service identity |
| Cloud IAM managing VPN | Unauthorized config/route changes | Least privilege, MFA, audit, IaC review |
| Shared services/Transit Hub | Unintended transit | Attachment association/propagation policy |
| SaaS/Internet egress | Hairpinning, cost, leaks | Clear split/full tunnel and egress design |

**An encrypted tunnel between two clouds does not turn both networks behind it into one trust domain.** Separating tenants, subnets, workload identities, and application policies remains foundational.

### 18.2. Transit is not enabled by default across multiple tunnels

For example, Site A ↔ Cloud, Site B ↔ Cloud. This **does not automatically ensure** Site A can talk to Site B through the cloud. Inspect cloud route tables, hub transit support, security policies, and return paths. If the two sites are not meant to communicate, configuration should prevent **unintended transitive routing**.

## 19. Observing VPN: evidence to retain

### 19.1. Gateway and endpoint logs

| Field | Investigative value | What to avoid |
| --- | --- | --- |
| Timestamp + timezone | Synchronize client/gateway/IdP/firewall timelines | Clock drift leads to wrong conclusions |
| Tunnel/session ID | Correlate logs across stages | Session ID may change on reconnect |
| Peer/gateway identity | Who authenticated to whom | Never log private keys/PSKs |
| User/device identity | Authorization and scope | Do not store excessive tokens/PII |
| Protocol/crypto proposals | Know negotiated IKEv2/TLS/cipher | Do not expose key material |
| IKE SA / CHILD SA state | Distinguish control/data planes | Do not substitute "up" for data testing |
| Traffic selectors / assigned IP | Verify permitted networks | IP is not a strong identity |
| Route/DNS policy version | Identify changes | Do not overlook split/IPv6 |
| AuthN/MFA/posture decision | Why a session was granted/denied | Do not store passwords, OTPs |
| Firewall policy action | Was the flow permitted after decryption? | Do not confuse routes with ACLs |
| Bytes/packets/drop/latency | Assess whether the tunnel carries data | Counters may be one-way only |
| Logout/revocation events | Was the session actually revoked? | Do not infer from user disabled status |

**Do not store raw payloads, credentials, session cookies, or certificate private keys in logs.** For fields like usernames, internal IPs, and device IDs, apply appropriate access control and retention periods.

### 19.2. Fictional JSON event example

```json
{
  "event_time": "2026-11-28T02:25:00Z",
  "event_id": "vpn-demo-001",
  "vpn_type": "remote-access",
  "protocol": "ikev2-ipsec",
  "gateway": "vpn.example.net",
  "user": "user-redacted",
  "device_id": "managed-device-023",
  "authn": "success",
  "mfa": "verified",
  "posture": "compliant",
  "assigned_ip": "10.250.10.23",
  "route_policy": "sales-apps-only",
  "dns_policy": "corporate-split-dns",
  "child_sa": "established",
  "resource_policy": "crm-https",
  "action": "allow-tunnel",
  "note": "Example data; not a specific product log schema"
}
```

Even when the event records **action=allow-tunnel**, application/firewall logs are still needed to prove a request to CRM was authorized for the **specific resource and user**.

## 20. Troubleshooting: VPN connects but application is unreachable

A sound process isolates layers rather than changing all settings at once.

```mermaid
flowchart TD
    A["User reports unable to reach application"]
    B{"Tunnel and session\nauthenticated?"}
    C["Check IdP/MFA,\ncert/PSK, IKE/TLS, SA"]
    D{"Target name\nDNS-resolved properly?"}
    E["Check split DNS,\nDoH, A/AAAA, resolver"]
    F{"Route/selector/FIB\nsends via tunnel?"}
    G["Check split/full, CIDR,\nVTI, NAT, return route"]
    H{"Firewall/AuthZ\nallows exact flow?"}
    I["Check rule action,\nuser/device, app policy"]
    J{"MTU/\napp/DB/latency issue?"}
    K["Check PMTUD/MSS,\nserver logs, health"]
    L["Re-verify connectivity\nand record evidence"]
    A --> B
    B -- No --> C --> L
    B -- Yes --> D
    D -- No --> E --> L
    D -- Yes --> F
    F -- No --> G --> L
    F -- Yes --> H
    H -- No --> I --> L
    H -- Yes --> J
    J -- Yes --> K --> L
    J -- No --> L
```

### 20.1. Common failures by stage

| Symptom | Possibilities | What to verify |
| --- | --- | --- |
| VPN fails to handshake | Peer unreachable, blocked UDP/500/4500 or TLS port, NAT/firewall | Upstream route, gateway logs, NAT-T |
| IKE negotiation fails | Crypto proposal/identity/certificate mismatch | IKE logs, proposal, peer identity, clock |
| IKE up but no data | Wrong CHILD SA/selector, ESP/UDP4500, NAT, or route | SA counters and policies on both ends |
| User login succeeds but no resources | Group mapping, posture, firewall/AuthZ deny | IdP, session, resource policy |
| IP works for web but name fails | Split DNS or wrong A/AAAA records | Client resolver, query path, route to DNS |
| Ping works but upload fails | PMTUD/MSS, packet size, or app behavior | MTU/ICMP, packet loss, app logs |
| Fails only over VPN | Route overlap, proxy, firewall rule, or latency | Route metrics, NAT, app session |
| Works in one direction only | Return route or stateful firewall asymmetry | FIB on both ends, flow logs |
| Drops after idle | NAT timeout, DPD, rekey, or client sleep | Gateway/client event timeline |
| Fails after VPN gateway switch | Inconsistent HA policy/cert/DNS/route | Config diff, session/SA, rollback |

Do not conclude "VPN is down" just because **ping** is blocked: many networks block ICMP while permitting HTTPS. Test **approved protocols and applications**.

## 21. Read-only inspection commands and usage limits

Execute only on **devices/accounts and networks you are authorized to administer**. These are observation examples for investigation, not for arbitrarily changing IPsec proposals or firewalls.

### 21.1. Linux client

```bash
# View IPv4/IPv6 routes and policy routing
ip -4 route show
ip -6 route show
ip rule show

# Inspect interfaces/tunnels and packet/drop counters
ip -br address
ip -s link show

# DNS resolver if using systemd-resolved
resolvectl status

# Route decision for an illustrative internal address
ip route get 10.10.10.20

# If using NetworkManager, list active connections
nmcli connection show --active
```

These commands **do not verify tunnel encryption**; they show routing/interfaces and partial network state. For WireGuard, strongSwan, OpenVPN, or other products, check status through approved tooling and logs without exposing private keys, usernames, or sensitive endpoints.

### 21.2. Windows PowerShell

```powershell
# Current user's VPN profiles (if using Windows built-in VPN)
Get-VpnConnection

# IP, routes, and DNS
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-DnsClientServerAddress

# Query an authorized domain name
Resolve-DnsName -Name "crm.corp.example.net"

# Test TCP connectivity to an authorized application
Test-NetConnection -ComputerName "crm.corp.example.net" -Port 443
```

**Get-VpnConnection** applies only to profiles managed via the Windows VPN API; it may not show third-party client tunnels completely. A successful **Test-NetConnection** to a TCP port does not prove the user has application authorization.

### 21.3. Gateway/NGFW

Items to inspect from product dashboards/CLIs:

- IKE SA, CHILD SA, peer identity, and negotiation failure reasons.
- Peer addresses inside/outside NAT, NAT-T, UDP 500/4500, ESP drops.
- Encrypted/decrypted bytes/packets per direction.
- Traffic selectors, tunnel interface, routes, and firewall hits.
- Remote user AuthN/MFA/group/posture and assigned IP.
- DPD/rekey events, certificate expiry, HA state, and license capacity.

**Command syntax varies by vendor**, so do not apply example snippets directly to production. When collecting evidence, extract only metadata needed for investigation and redact secrets.

## 22. Operational design and access lifecycle management

### 22.1. Provisioning

1. Receive request specifying owner, purpose, resources, and expiration.
2. Verify managed device, user/group, and appropriate authentication tier.
3. Provision profile/certificate/peer config over a secure channel.
4. Apply route/DNS/firewall and resource policies at minimum scope.
5. Test authentication, authorized access, and denied access.
6. Record audit ID, policy version, approver, and timestamp.

### 22.2. Changes

When an employee changes departments, a partner changes IPs, or cloud adds subnets, evaluate:

- New user/group/posture and access rights.
- Prefixes/selectors/BGP routes and NAT policies.
- DNS A/AAAA/search domains and split DNS.
- Concurrent users and capacity.
- Peer certificates/PSKs/lifecycle.
- Routes drifting toward unauthorized zones.
- Test evidence and rollback plan.

### 22.3. Offboarding

When a user leaves or a project ends:

- Disable/revoke user/group access in IdP, VPN, and related applications.
- Revoke/rotate certificates/keys and remove peers or profiles as needed.
- Terminate active sessions per platform capabilities; **disabling an account does not always make all active sessions vanish immediately**.
- Remove unneeded routes/ACLs/third-party access.
- Verify device return, IP pool assignments, log history, and completed tickets.
- Test that a revoked user/peer **cannot reconnect**.

## 23. Four operational scenarios

### 23.1. Case A — Site-to-site reports "up" but one subnet does not work

**Context:** Site B can reach applications at **10.10.10.0/24** but cannot reach the management network **10.10.90.0/24**.

**Do not rush to "fix" it:** This may be the **intended security outcome** because policy forbids Site B from accessing management.

**Investigation:** verify approved business need, selectors/routes, firewall deny rules, and app authorization. If the management subnet is out of connection scope, do not "fix" it by opening a path.

**Conclusion:** the tunnel works and segmentation policy may be enforcing properly. If new business needs require access, design a dedicated authenticated and monitored management path.

### 23.2. Case B — Remote access user logs in, but DNS fails

**Context:** an employee laptop connects via VPN with MFA successfully; service IP addresses inside the tunnel work, yet **crm.corp.example.net** returns NXDOMAIN.

**Hypotheses:** split DNS was not pushed properly, browser/OS uses a public resolver, or the VPN client failed to install DNS policy.

**Evidence:** assigned IP logs, route table, per-interface resolvers, A/AAAA queries, DoH/NRPT policy, DNS server logs, and endpoint logs.

**Remediation:** fix DNS policy and route to the resolver, retest with an authorized user; do not alter credentials or disable TLS verification.

### 23.3. Case C — Tunnel between two sites has IP subnet overlap

**Context:** both sites use **10.10.0.0/16**. IKE/CHILD SAs establish, yet connections to a partner app hit the wrong server.

**Possible causes:** client/router prefers the overlapping local address, route selectors fail to disambiguate zones, or NAT mapping is incomplete.

**Remediation:** redesign IPAM/renumbering or apply controlled NAT mapping, appropriate routes/VRFs, and DNS views. Verify 5-tuple and return paths before/after. Never "fix" by opening the entire firewall.

### 23.4. Case D — After certificate renewal, many remote access connections fail

**Context:** users report IKEv2/TLS handshake failures following a VPN gateway certificate renewal.

**Evidence to inspect:** certificate chain, SAN/hostname, EKU if applicable, validity window, client trust store, CRL/OCSP status, gateway identity, client version, and logs.

**Remediation:** restore the proper certificate/chain or update trust via the PKI process, then verify MFA, sessions, and routes. **Never disable certificate verification or tell users to ignore warnings** to make connections work.

## 24. Site-to-site and remote access test matrix

| Test ID | Scope | Authorized test | Expected outcome |
| --- | --- | --- | --- |
| **T01** | Site-to-site | Both gateways initiate IKEv2/ESP tunnel | Peer identity, IKE/CHILD SA match policy |
| **T02** | Site-to-site | Site B client accesses approved Site A app | Permitted for exact service, valid return traffic |
| **T03** | Site-to-site | IoT/guest attempts management over tunnel in lab | Denied by segmentation, policy action logged |
| **T04** | Site-to-site | Prefix outside selectors or BGP allowlist | Not automatically accepted/advertised/reachable |
| **T05** | Site-to-site | Simulate primary link failure in lab | Backup route/tunnel activates, recovery SLO met |
| **T06** | Site-to-site | Valid idle/rekey test | SA renewal and data plane remain stable |
| **T07** | Remote access | Managed user logs in with MFA | Receives role-appropriate session/routes |
| **T08** | Remote access | User outside permitted group | Denied sensitive resources |
| **T09** | Remote access | Non-compliant device in lab | Blocked/quarantined per policy |
| **T10** | Remote access | User changes group or account is revoked | Session and reconnect handled per lifecycle |
| **T11** | Split tunnel | Access internal app and external Internet services | Each takes expected route, no internal name leak outside policy |
| **T12** | Full tunnel | IPv4/IPv6 traffic and DNS per design | No out-of-policy bypass paths |
| **T13** | Both | Internal name with A/AAAA and split DNS | Resolves and routes properly, TLS validates hostname |
| **T14** | Both | Large packets over VPN in lab | PMTUD/MSS prevents MTU black-hole |
| **T15** | Both | Approved CIDR overlap scenario | NAT/VRF/route/selector and return path consistent |
| **T16** | Both | Policy rollback after test change | Config and connectivity return to baseline |
| **T17** | Both | Controlled gateway HA failover | Reconnect/session, logging, and services recover |
| **T18** | Both | Internal service returns HTTP 403 while tunnel is up | Correctly diagnosed as AuthZ/app deny, do not widen VPN unjustifiably |

**Negative tests must be executed only against authorized systems and identities**; do not use others' accounts, generate destructive load, or affect production without operational approval.

## 25. Secure VPN build checklist

- [ ] Know exact requirements: site-to-site, remote access tunnel, portal, or per-app access.
- [ ] Have source/destination diagrams, owners, data classifications, and trust boundaries.
- [ ] Specify permitted protocols and versions: IPsec/IKEv2, TLS VPN, WireGuard, or another model.
- [ ] Peer identity, trust chain, key/certificate lifecycle, and secret storage are managed.
- [ ] No weak crypto or unapproved fallback configurations are used.
- [ ] Site-to-site has properly scoped selectors/prefix lists and import/export routing policies.
- [ ] Route-based/policy-based VPN is compatibly configured, with CHILD SA and FIB tested.
- [ ] Both forward and return routing exist, with NAT exemption/translation if needed.
- [ ] CIDR overlaps are identified prior to rollout, with tested solutions.
- [ ] Firewalls segment decrypted traffic; the VPN zone is not granted internal-any access.
- [ ] Remote users authenticate via IdP/MFA, with device auth/posture per risk level.
- [ ] Access rights follow user/group/role/resource, not assigned IP alone.
- [ ] Full/split tunnel and DNS are documented and tested for IPv4/IPv6 and DoH/DoT where applicable.
- [ ] VPN drop/always-on/kill switch behavior is verified if required.
- [ ] Tunnel MTU/MSS/PMTUD are evaluated for the actual underlay and applications.
- [ ] VPN gateways have HA, capacity, DDoS protection, logging, and recovery plans.
- [ ] IdP, PKI, DNS, cloud IAM, and dependencies have dedicated owners/alerts.
- [ ] Public VPN gateway and management interfaces are separated and protected via least privilege.
- [ ] Monitor SAs/handshakes, login failures, resource access, routing/NAT, and latency.
- [ ] Never log passwords, OTPs, PSKs, private keys, tokens, or raw PII.
- [ ] Have playbooks for auth fail, IKE fail, tunnel up/no traffic, DNS, MTU, and HA.
- [ ] Change process includes peer/prefix inventory, approval, allow/deny tests, and rollback.
- [ ] Offboarding revokes users, keys/certs, active sessions, and obsolete rules.
- [ ] End-to-end application testing exists, not merely a dashboard showing tunnel "up".
- [ ] Every test or change applies solely to authorized assets and scopes.

## 26. Summary

**Site-to-site VPN** protects connections **between networks/gateways**; **remote access VPN** enables **remote users and devices** to reach authorized resources. Both models may use IPsec/IKEv2 or other technologies, but they differ in identity, routing, endpoint trust, operations, and access scoping.

Successful design requires understanding **tunnels and encryption, IKE SA/CHILD SA, traffic selectors, route-based/policy-based VPN, NAT, full/split tunneling, DNS, IPv6, MTU/MSS, MFA/IdP, device posture, and firewall segmentation**. A "connected" tunnel status is only one technical signal; **the verification goal is that the right subjects receive the right permissions, valid flows are encrypted/forwarded, and unauthorized flows are blocked**.

In enterprise and hybrid cloud networks, VPN must always work alongside **firewalls/NGFWs, NAC/identity, DNS security, routing policy, IDS/IPS, multi-source monitoring, and application security**. Defense in depth, key/session lifecycle management, positive/negative testing, and runbooks with rollback maintain **security, availability, and incident explainability**, rather than merely creating a working tunnel.
