# Designing VPN for hybrid cloud models: secure connectivity, accurate routing, and resilient operations

An enterprise keeps its data systems in a private data center while deploying APIs, analytics, and customer apps on public cloud. Staff work remotely; cloud services need to call APIs or access selected on-premises resources. Merely "spinning up a VPN tunnel" and allowing all addresses on both sides to talk may pass initial smoke tests, yet will break when routes shift, an Internet link drops, address ranges collide, certificates expire, or cloud workloads expand to new regions.

**Designing VPN for hybrid cloud** is the process of establishing protected connectivity linking **on-premises infrastructure**, one or more cloud networks, and **remote users/devices**, while satisfying **authentication, encryption, routing, segmentation, availability, observability, and lifecycle governance**. A VPN provides a certain tier of trusted transport; it **does not automatically authenticate applications, enforce least privilege, or eliminate endpoint threats**.

In the **SECURITY_NETWORK_SECURITY** module, VPN architecture connects directly to stateful firewalls, NAT, DNS, IDS/IPS, NAC, Wi-Fi, threat modeling, and cloud network security. This lesson presents how to select and verify **an operable design**, rather than just clicking through one provider's VPN creation wizard.

> **Scope and principles:** All example addresses and configurations are lab data. Never connect to third-party assets, alter production routing/firewalls/VPNs, or induce outages without authorization. Exact terminology and features of VPN gateways, transit hubs, BGP, and HA mechanisms must be verified on your real platform.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **site-to-site VPN**, **remote-access VPN**, **private connectivity**, and **ZTNA/application access** in a hybrid network.
2. Sketch an **on-premises ↔ cloud hub ↔ spoke workloads** architecture, identifying trust zones, VPN termination, and firewall enforcement points.
3. Explain fundamentals of **IPsec/IKEv2**, ESP, NAT traversal, certificates/PSKs, and encrypted tunnel properties.
4. Plan **IPv4/IPv6 CIDR** allocations, prevent or resolve overlapping prefixes, and design forward/return routing.
5. Choose **BGP or static routes** and govern route advertisements, failover, VRFs, route leaks, and bypass paths.
6. Design **hybrid DNS**, internal resolution, split-horizon, and remote-client resolver policies.
7. Apply **MFA, device identity, certificates, NAC, segmentation, and least privilege** instead of treating VPN connectivity as sufficient trust.
8. Build **monitoring, SLIs/SLOs, acceptance testing, incident procedures, maintenance, and rollback**.

## 2. What must hybrid cloud connect?

A hybrid environment carries traffic classes with distinct requirements:

| Flow | Example | Core requirements |
|---|---|---|
| **On-prem → cloud** | Internal API calls cloud order-processing service | Accurate routes, app TLS, DNS, policy scoped to required endpoints |
| **Cloud → on-prem** | Cloud workload queries data service at data center | Workload identity control, port/target bounds, logs, HA |
| **Cloud ↔ cloud** | App in VPC/VNet A calls service in Network B | Cross-environment segmentation; avoid overly broad automatic transit |
| **Remote user → internal app** | Home employee accesses portal, admin APIs | MFA, device posture, app/role-scoped authorization |
| **Remote admin → infrastructure** | Admin accesses bastion/jump host or control plane | PAM, strong MFA, session auditing, dedicated admin subnet |
| **Internet user → public service** | Customer reaches cloud-hosted website | Public CDN/WAF/LB protection; normally bypasses corporate VPN |
| **Backup/DR** | Backups or replication between DC and cloud | Bandwidth, encryption, scheduling, consistency, recovery tests |

**Never funnel every traffic type down one VPN tunnel merely because the environment is hybrid.** Public Internet users, admins, batch backups, and microservices differ in **paths, risk surfaces, and performance needs**.

### Common misconceptions

- **Hybrid cloud** does not imply one DC talking to one cloud; it often spans regions, accounts, subscriptions, or providers.
- **VPN connectivity** does not equal **authorization**. Having an IP route to a database does not prove a user or service may read it.
- **Private IPs** do not ensure safety by themselves. Segmentation and authentication remain vital even off the public Internet.
- **A tunnel showing UP** does not prove apps work: routes, DNS, ACLs, MTU, TLS, and backend services must still be verified.

## 3. Reference architecture: separating connectivity from access rights

A conceptual layout:

~~~text
                  Internet Users
                         |
                    [CDN / WAF]
                         |
                [Public App / LB]
                         |
                   [Cloud Spoke A]
                         |
                     [Cloud Hub]
                  /       |       \
       [VPN Gateway]   [Firewall]  [Cloud Spoke B]
          ||      ||
       IPsec A  IPsec B
          ||      ||
       [On-prem Edge / VPN GW]
                |
       [On-prem Internal FW]
          /       |        \
      [Apps]     [DB]    [Management]

       [Remote user / managed device]
                    |
             [Remote-access VPN
              or ZTNA broker]
                    |
            [Policy enforcement]
                    |
          Permitted apps only
~~~

This is a **conceptual model**; cloud providers vary in how hubs, route tables, gateways, and firewalls assemble. Some designs terminate site-to-site VPN at a managed cloud gateway routed into a transit hub; others run network virtual appliances inside the hub. Never assume arbitrary gateways pair with arbitrary topologies out of the box.

### Three planes to separate

1. **Control plane:** VPN settings, keys, policies, BGP, cloud APIs, identity, and route propagation.
2. **Data plane:** live app packets crossing interfaces, tunnels, firewalls, NAT, and load balancers.
3. **Management/observability plane:** logs, metrics, traces, SIEM, change tickets, PKI, and incident controls.

Sound designs define **who administers each plane, what is observable, who edits policies, and how changes are verified on the data plane**.

## 4. Choosing the right connectivity option

| Option | Suits | Advantages | Limits/risks |
|---|---|---|---|
| **Site-to-site IPsec VPN** | Routed links between on-prem and cloud networks | Encrypted IP tunnel; flexible deployment | Depends on Internet/underlay; complex routing/HA |
| **Remote-access VPN** | Managed laptops/devices reaching internal zones | Checks identity/device and builds access path | Over-broad VPN grants enable lateral movement |
| **ZTNA / per-application access** | Scoped per-app access via identity and posture | Avoids exposing whole subnets when designed right | Relies on brokers/connectors/policy; compatibility limits |
| **Private cloud connectivity** | Services needing dedicated link or SLA throughput/latency | Provider-dedicated transport | Not all private links encrypt end-to-end automatically |
| **Private connection + IPsec overlay** | Needs both private circuit and explicit encryption control | Decouples underlay from data protection | Adds cost, MTU overhead, and operational effort |
| **SD-WAN with protected tunnels** | Many branches, multi-ISP, quality-based steering | Central management and path steering | Policy, controller, and failover complexity |

**Private connectivity does not automatically equal encrypted VPN.** Leased/private circuits isolate transport to an extent, yet TLS/IPsec requirements still depend on threat models and SLAs.

**Site-to-site VPN and remote-access VPN are two distinct problems.** Site-to-site usually trusts gateways/sites and network policy. Remote access demands user authentication, device checks, session control, and per-app authorization.

### When not to expose the entire network over VPN?

If users only need a portal or SSH to a jump host, consider **ZTNA/app gateways, bastions, or session-scoped access**. Full-network VPN reveals more routes and services than needed, sharpening NAC, endpoint, and host-firewall demands.

## 5. IPsec and IKEv2: components you must understand

**IPsec** is a suite of mechanisms protecting IP traffic. In many site-to-site VPNs, **IKEv2** authenticates peers, negotiates parameters, and establishes Security Associations (SAs); **ESP** protects data inside those SAs.

~~~text
On-prem VPN Gateway                         Cloud VPN Gateway
        |                                           |
        |------ IKE negotiation / authentication -->|
        |<------ Peer authentication / SA state ----|
        |                                           |
        |<==== ESP-protected IP packets ===========>|
        |                                           |
        +------ Rekey / liveness / recovery -------+
~~~

This is an **abstract flow**, not a complete message-by-message IKEv2 transcript.

### IKE SA and Child SA

| Component | Role |
|---|---|
| **IKE SA** | Protects IKE control session and peer auth per negotiated algorithms |
| **Child SA** | Protects data traffic with matching parameters, direction, and traffic selectors |
| **ESP** | Secures IP packets, typically authenticated encryption and anti-replay when configured |
| **Traffic selectors** | Defines allowed source/dest traffic inside the SA; semantics can differ from routes/ACLs |
| **Rekey / SA lifetime** | Rotates keys/state per policy; must align across peers |
| **NAT traversal (NAT-T)** | Lets IPsec traverse NAT when supported, typically via UDP encapsulation |

In common configs, **IKE uses UDP/500**, NAT-T commonly uses **UDP/4500**, and native ESP uses **IP protocol 50**. These values **are not universal** across all VPNs: TLS-based VPNs, WireGuard, and proprietary appliances use other mechanisms/ports; IPsec under NAT-T carries ESP inside UDP rather than native ESP on the outer path.

### Cryptographic selection principles

- Favor algorithm suites **supported by the provider and permitted by current policy**, such as suitable modern AEAD modes.
- Enforce **strong peer authentication** and forward-secrecy key exchanges per config; never downgrade to obsolete ciphers just to connect.
- Align **rekey/lifetimes, anti-replay, and liveness checks**; monitor key-rotation errors.
- Keep passwords, PSKs, and private keys out of tickets, example configs, and public logs.
- Never trust a protocol name alone: config, version, peer identity, and key hygiene determine real security.

**IPsec protects transit only between the two tunnel endpoints.** Decrypted data exits the gateway across internal networks; inner hops still need **TLS/mTLS, firewalls, and authorization**.

## 6. Route-based vs. policy-based VPN

Two common IPsec deployment models:

| Criterion | Route-based VPN | Policy-based VPN |
|---|---|---|
| Model | Traffic steered via tunnel interface/routes bound to SAs | Traffic selected via explicit policy/traffic selectors |
| Routing | Suits BGP/dynamic routing when supported | Depends on selector configs and vendor support |
| Scaling many subnets | Managed via routes and firewalls when properly built | Often needs managing numerous selectors/policies |
| Failover | Pairs cleanly with multi-tunnel/routes/BGP | Failover mechanics vary by product |
| Cautions | Routing traffic into the tunnel **does not replace** firewall/selector bounds | Selectors alone do not guarantee return routes or service health |

Neither is inherently safer. Pick based on **subnet count, HA, dynamic routing, automation, cloud gateway features, and compliance**, then verify compatibility on both ends.

### Alignment checks between both peers

1. Supported IKE version and algorithms.
2. Gateway identities, PSK/certificates, and peer verification rules.
3. Public/endpoint IPs, NAT-T, and IKE/ESP reachability.
4. Traffic selectors or tunnel interfaces per design.
5. Routing/route advertisements to every CIDR.
6. Non-overlapping IPs, NAT if required, and return-path controls.
7. DPD/liveness, rekey, lifetimes, HA, and logging.
8. Firewall policies **both before and after IPsec termination**.

Even one mismatch can keep tunnels down or leave them up with **only partial flows working**.

## 7. CIDR planning for hybrid cloud

Addressing requires a **source of truth/IPAM** before raising tunnels. Example:

| Zone | Lab IPv4 CIDR | Owner | Role |
|---|---|---|---|
| On-prem applications | **10.20.0.0/16** | Network/DC | Internal services |
| On-prem management | **10.20.40.0/24** | Network/Security | Jump hosts and management gear |
| Cloud hub/transit | **10.50.0.0/16** | Cloud networking | Gateways, firewalls, shared services |
| Cloud production spoke | **10.60.0.0/16** | App platform | APIs and application workloads |
| Cloud analytics spoke | **10.70.0.0/16** | Data platform | Analytics, reporting, batch jobs |
| Remote-access pool | **10.90.8.0/22** | Identity/Network | VPN client addresses if IP pools used |

These private CIDRs **are illustrative only**; check for collisions with live networks. **On-prem management sits inside 10.20.0.0/16**, not an independent block to allocate elsewhere; govern policies accurately at subnet and zone granularity.

### The CIDR overlap problem

Suppose both on-prem and cloud use **10.10.0.0/16**. Routers cannot tell from destination IP alone whether `10.10.5.10` lives on-prem or in cloud if both advertise the prefix into the same routing context.

**Preferred options:**

1. **Renumber** one side to a clean prefix where feasible, especially long-term.
2. When immediate renumbering is impossible, apply **controlled NAT/translation**, proxy tiers, or app isolation with distinct virtual addresses as supported.
3. Use **VRF/segmentation and route policies** to isolate overlapping spaces where compatible with architecture and apps.

**NAT for overlaps is not free:** it can disrupt DNS, audit attribution, ACLs, logging, protocols embedding IPs inside payloads, and return paths. Document **original IP, translated IP, direction, NAT location, and time-bounded mapping logs**.

### IPv6 planning

In dual-stack setups, plan **GUA/ULA, `::/0` routes, IPv6 firewalls, AAAA DNS, client IPv6, and cloud gateway IPv6 support**. Many deployments handle IPv6 differently than IPv4 over VPN; never assume enabling dual-stack on a VPC/VNet makes existing tunnels carry IPv6 automatically.

Hosts can reach services over off-VPN IPv6 even when IPv4 rules force traffic through the tunnel. Test **IPv6 route leaks, DNS, split tunneling, firewalls, and identity posture** against real setups.

## 8. Routing design: forward paths, return paths, and advertisement limits

**Tunnel UP does not mean routes are right.** For an on-prem-to-cloud request to work, at minimum:

1. Source knows the route to target CIDR via an approved gateway/tunnel.
2. Both gateways forward cleanly through IPsec and route tables.
3. Firewalls/security groups permit the flow.
4. **Target has a valid return route** unblocked by policy.
5. Target service is listening, authenticates, and serves requests.

~~~text
On-prem app 10.20.10.25
        |
        | To 10.60.20.10
        v
On-prem route -> VPN GW -> Tunnel -> Cloud hub route
                                      |
                                      v
                                Cloud firewall
                                      |
                                      v
                              Cloud API 10.60.20.10
                                      |
                                      | Return to 10.20.10.25
                                      v
                           Cloud return route -> VPN
                                      |
                                      v
                                  On-prem app
~~~

### Static routes or BGP?

| Option | Strengths | Limitations |
|---|---|---|
| **Static routing** | Simple and predictable for few prefixes/paths | Scales poorly across multi-tunnels and failovers; prone to stale routes |
| **Dynamic BGP routing** | Exchanges prefixes, selects paths, withdraws routes on peer/link loss | Requires peer policy, filtering, ASNs, next-hop control, route propagation, monitoring |

**BGP distributes reachability, not tunnel security.** IPsec secures the transport; BGP communicates routes per config. `BGP Established` does not guarantee prefixes entered the FIB or passed ACLs.

### Guardrails for BGP in hybrid networks

- **Advertise only approved CIDRs**; never leak whole routing tables unnecessarily.
- Apply **prefix filtering** on both import and export, plus device-supported max-prefix limits.
- Distinguish routes **received, accepted, selected, and advertised**—they often differ.
- Set path preference, failover, and **no route leaks between Guest/Production/Management**.
- Do not inject **default routes `0.0.0.0/0` or `::/0`** across VPN absent explicit egress routing design.
- When summarizing, verify every covered subnet is genuinely routable and policies do not over-expose.
- Baseline and monitor BGP sessions, prefix counts, withdrawals, next hops, ECMP, and route churn.

**A learned route enables packet forwarding, not permission to access.** Security policies must enforce access separately.

### Asymmetric routing

When forward packets cross Firewall A while replies return via Firewall B, non-state-sharing stateful firewalls drop replies. Symptoms typically appear as **intermittent app timeouts**, especially post-failover or after ECMP shifts.

Inspect **routing at both ends, firewall session state, NAT, VRFs, and return-path policies**. Never "fix" missing replies by opening Allow Any–Any.

## 9. Choosing topology: point-to-point, hub-and-spoke, or multi-hub?

### 9.1. Point-to-point

Connecting one DC to one cloud network is straightforward. Still plan **tunnel redundancy, DNS, and non-overlapping CIDRs** upfront to avoid painful expansion later.

### 9.2. Hub-and-spoke

~~~text
                 [On-prem DC]
                      |
               Redundant VPNs
                      |
                  [Cloud Hub]
                   /      \
              [Spoke A]  [Spoke B]
               Prod App   Analytics
~~~

A hub centralizes routing, firewalls, DNS forwarding, egress, and logging. Pros: consistent governance. Cons: **hairpinning, hub transit costs, throughput caps, and shared fault domain**. Never let Spoke A reach Spoke B automatically just because both attach to the hub—require explicit approved routes and security policies.

### 9.3. Multi-hub/multi-region

Across multiple regions or providers, **independent regional hubs** reduce single-point outages. Guard carefully against **routing loops, uncontrolled cross-advertisements, and cross-region hairpins**. Active-active vs. active-standby depends on gateways, BGP, firewall state, path symmetry, and budget.

### 9.4. When does mesh fit?

Full mesh cuts hop counts between sites, yet connection links and policies multiply rapidly as sites grow. An org with a few critical sites may add dedicated direct links for latency-sensitive flows while keeping general workloads hub-and-spoke.

**Select topologies around business flows and fault domains**, not node count in a diagram.

## 10. High availability and failover design

Tunnels can drop due to Internet uplinks, VPN gear, cloud gateways, BGP peers, certificates, rekeys, or cloud zone outages. Thus **"having two tunnels" is not HA** if both share one router, ISP, or single gateway.

### Redundancy layers

| Layer | Redundancy capability | What to verify |
|---|---|---|
| **On-prem edge** | Dual HA VPN gateways/firewalls | State, routing ownership, heartbeats, firmware/config sync |
| **Internet uplink** | Dual independent ISPs/circuits where feasible | Truly separate failure domains; accurate BGP/route preference |
| **IPsec tunnels** | Two or more independent tunnels per cloud design | Rekey, DPD, failover, path symmetry |
| **Cloud VPN gateway** | Provider-redundant gateway/zones | SLAs, termination endpoints, route/BGP limits, mutability |
| **Cloud transit/hub** | Forwarding capacity and path redundancy | Avoid single NVA/firewall bottlenecks |
| **DNS and identity** | Redundant resolvers/RADIUS/IdP/PKI | Even with VPN up, logins or name lookups can fail |
| **Applications** | Multi-AZ/region, LBs, DB HA | Healthy VPN does not make applications highly available |

### Active-active vs. active-standby

- **Active-active:** multiple paths carry traffic concurrently, aiding load distribution and redundancy, yet requires attention to **ECMP hashing, asymmetric returns, and stateful firewalls**.
- **Active-standby:** backup path sits idle until fault; simplifies symmetry yet risks undetected drift on the standby path unless tested regularly.

### Failover is rarely instantaneous

Recovery time spans multiple stages:

~~~text
Fault occurs
    |
    v
Detect link/peer loss (DPD/BFD/health)
    |
    v
Withdraw or re-prioritize tunnel/route
    |
    v
RIB/FIB convergence + firewall state handling
    |
    v
DNS/app retries or client reconnect
    |
    v
User transactions recover
~~~

**RTO and RPO differ:** Recovery Time Objective (RTO) measures service recovery duration; Recovery Point Objective (RPO) measures tolerable data loss during recovery. VPN failover contributes to RTO yet never replaces data backups/consistency for RPO.

## 11. Remote access: never open the whole network just because a user logged in

Remote-access VPN introduces endpoints **outside physical corporate boundaries**. Laptops connect from homes, airports, or public hotspots, requiring:

1. **MFA/phishing-resistant auth**, especially for privileged roles.
2. **Device posture:** MDM/EDR state, patches, disk encryption, certificates, screen lock per policy.
3. **Least privilege:** routes and ACLs strictly to permitted resources, ports, and apps.
4. **Session controls:** timeouts, risk-based reauthentication, revocation when user/device loses eligibility.
5. **Role segmentation:** employees, contractors, vendors, and admins receive distinct scopes.
6. **Logging:** user/device/session IDs, IP pools, role edits, MFA failures, enforcement activity.
7. **Endpoint hardening:** local firewalls, EDR, cert validation, data-separation controls.

### Combine or separate remote access and site-to-site?

Some firms terminate both on shared gear; others isolate gateways or tenants. Decide by **policy isolation, capacity, HA, identity management, auditability, and blast radius**. Never give remote users direct routes to databases simply because the same gateway carries a site-to-site link to the database network.

### Illustrative authorization model

| Role | Permitted resources | What must not be granted by default |
|---|---|---|
| Employee | Portals and internal apps via gateway | Direct DB access or all cloud subnets |
| Cloud developer | Dev/test APIs per role and session | Production networks, unapproved management UIs |
| Operations admin | Bastions and strongly authenticated control planes | Direct SSH/RDP to all servers from unmanaged clients |
| Vendor | One designated app or environment, time-bounded | Routes to entire VPC/VNet or data center |
| Incident responder | Workflow-governed emergency rights with audit | Permanent unreviewed access |

**VPN-gate MFA does not replace application authorization.** Authenticated links can still be abused if accounts or endpoints are compromised.

## 12. Split tunneling and full tunneling

**Full tunnel** usually routes most or all policy-scoped traffic over VPN before Internet egress. **Split tunnel** routes only designated targets over VPN while other traffic exits locally.

| Criterion | Full tunnel | Split tunnel |
|---|---|---|
| Standard Internet path | Via corporate gateway if configured so | Direct from client |
| Egress control | Centralized if traffic genuinely enters gateway | Requires endpoint/SWG/DNS controls |
| Bandwidth/latency | Adds backhaul and VPN load | Cuts load and SaaS/Internet latency |
| Remote usability | Depends on VPN gateway and uplink capacity | Suits SaaS well; increases client protection needs |
| Notable risks | Gateway bottleneck; overly wide policies | Route/DNS leaks, bypassed inspection, IPv6 vs. IPv4 skew |

**Never assume full tunnel is always safer or split tunnel always worse.** Base decisions on data sensitivity, device management, access policy, and monitoring design. Even full tunnels can contain **local-subnet exceptions, IPv6 paths, or app bypasses**; test real traffic.

### DNS leaks and IPv6 leaks

A host may get internal DNS via VPN yet keep external DoH in the browser, or hold a direct IPv6 default route outside an IPv4 tunnel. That can violate centralized resolver/egress policies.

Test across **OS/browser/client/VPN modes**, not one default-route line. Controls like kill switches, local LAN access, always-on VPN, and DoH rules need **careful design and narrow exceptions** to avoid stranding users during VPN outages.

## 13. Hybrid DNS: resolving names across environments

A working VPN where apps still fail frequently traces back to **DNS resolution**, not encryption. Organizations often operate:

- On-prem internal DNS for data-center resources.
- Cloud private DNS for VPC/VNet workloads.
- Public DNS for external websites.
- Split-horizon DNS varying answers by query origin and policy.
- Conditional forwarding between recursive resolvers for approved namespaces.

~~~text
Employee / Remote VPN
          |
     [Corp Resolver]
       /         \
Internal zone   Conditional forward
  on-prem          to Cloud Resolver
                      |
                Cloud private zone
                      |
                  Cloud API
~~~

### Domain resolution examples

| Example name | Authoritative DNS source | Conditions |
|---|---|---|
| **db01.corp.example.test** | On-prem internal DNS | Responds only per allowed network/zone |
| **api.prod.cloud.example.test** | Cloud private DNS zone | Internal resolver forwards over managed link if needed |
| **www.example.test** | Public authoritative DNS | Do not force over VPN unless required by split/full policy |

`.test` names are documentation examples. On real clouds, resolver endpoints, inbound/outbound forwarders, and security policies vary by provider.

### DNS checklist for VPN builds

1. Define **which namespace lives where** and each zone's owner.
2. Ensure resolvers are **reachable over VPN** with valid return paths.
3. Prevent forwarding loops between on-prem and cloud.
4. Verify split-horizon views and cache TTLs during workload IP changes.
5. Enforce client DNS egress/DoH policies.
6. Distinguish **DNS NXDOMAIN/SERVFAIL/timeout** from TCP/TLS or firewall failures.
7. Test DNS across **IPv4 and IPv6**, including AAAA records and secondary interfaces.

**DNS resolution does not prove access permission.** A client resolving a private IP yet hitting a firewall/auth deny may be seeing intended security enforcement.

## 14. Segmentation, firewalls, and Zero Trust in hybrid VPN

A frequent design mistake is configuring blanket routes and adding an **allow all traffic between on-prem and cloud** rule for convenience. That creates a wide highway for lateral movement from any compromised host.

### Tiered trust zones

~~~text
        [On-prem Employee]    [Remote VPN Client]
                 \                 /
                [Identity/Network Policy]
                          |
                      [Cloud Hub]
                          |
                    [Hub Firewall]
                     /        \
               [App Spoke]   [Data Spoke]
                    |             |
                  API           Database
                    \             /
                  Application Identity
~~~

Policies should constrain:

- **Source:** site, VLAN/VRF, device posture, identity group, or service identity.
- **Destination:** needed apps, subnets, and ports; avoid whole CIDRs when unnecessary.
- **Direction:** who may **initiate sessions** where; stateful replies differ from allowing fresh inbound connections.
- **Environment:** separate boundaries for dev/test/prod and management assets.
- **Logging/inspection:** which traffic crosses IDS/IPS/WAF/NDR/DLP, and whether sensors can read encrypted layers.
- **Applications:** mTLS/TLS, authorization, secret management, and business audit logs downstream.

### Two-layer encryption where warranted

~~~text
Application Client
     |
     | HTTPS/mTLS (end-to-end app)
     v
 On-prem VPN Gateway == IPsec == Cloud VPN Gateway
                                        |
                                        v
                                  Cloud Firewall
                                        |
                                        v
                                 Application Server
~~~

IPsec protects gateway-to-gateway transit; **TLS/mTLS** continues end-to-end application protection by design. Internet IDS sensors see only **outer IPsec metadata**; sensors behind IPsec decryption see inner IP flows yet **still cannot inspect HTTPS payloads**. Document exact visibility per layer instead of claiming full payload inspection purely from having a tunnel.

## 15. Lifecycle management for identities, certificates, and keys

VPNs depend on peer and user credentials. Maintain processes to **generate, distribute, store, use, rotate, and revoke** secrets.

### Certificates vs. pre-shared keys

| Aspect | PSK | Certificate/PKI |
|---|---|---|
| Provisioning | Share config-aligned secret | Issue certs from trusted PKI |
| Multi-peer scale | Clumsy when shared widely or rotated en masse | Supports unique identities and per-cert revocation |
| Risk | Weak/leaked or over-shared PSK | Misconfigured PKI, trust chains, key storage, expiry, revocation |
| Rotation | Must coordinate both sides | Requires CA, cert, and private-key lifecycle governance |
| Selection factors | Cloud gateway support, org policies | Platform capabilities, PKI maturity, automation |

**Never assume certificates work identically across every cloud VPN gateway**, or that all products validate peer identities identically. Verify exact features, key storage, and identity checks per product.

### Secret management checklist

1. Every VPN peer/gateway has an explicit identity and owner.
2. Never put PSKs/private keys into source control, CI logs, or tickets.
3. Restrict secret read/edit rights; audit every operation.
4. Schedule **certificate expiration**, rekey, and rollback drills.
5. Validate peer identity/trust chains, not merely "certificate exists."
6. Execute offboarding, lost-device revocations, contractor expiries, and token/session kills.
7. Maintain emergency response plans if keys/CAs/PSKs leak.

### Separate VPN config privileges from application privileges

Anyone able to **edit hub routes or firewalls** holds far broader blast radius than an application user. Apply **least privilege + separation of duties** across VPN admins, cloud networking, IAM, security rules, and logs.

## 16. Performance: throughput, latency, MTU, and cost

Hybrid VPNs must balance security with production capacity. Common constraints include:

- Crypto throughput of gateway CPUs or hardware accelerators.
- Underlay bandwidth, Internet RTT, and packet loss.
- Tunnel/SA/BGP peer quotas per product.
- MTU and overhead from IPsec/NAT-T, overlays, or nested tunnels.
- Cloud transit, virtual firewall, NAT, proxy, and on-prem circuit limits.
- Cloud egress/inter-region data fees, appliances, subscriptions, and log ingestion.

### MTU and Path MTU Discovery

IPsec adds encapsulation overhead, shrinking **inner packet** capacity below physical link MTU. When DF flags prevent fragmentation and paths drop oversized packets, **MTU black-holes** occur: small pings pass while HTTPS/uploads hang.

~~~text
Inner packet (IP + TCP/UDP + data)
          |
          v
IPsec Encapsulation (ESP / NAT-T if used)
          |
          v
Outer packet larger than inner packet
          |
     Underlay path MTU
          |
          +-- Fits: forward
          |
          +-- Too big: fragment or ICMP
                Packet Too Big / Fragmentation Needed
                per IP version and path rules
~~~

**Never block all ICMP/ICMPv6**: Path MTU Discovery relies on specific error messages. **TCP MSS clamping** can help on supporting devices, yet never blindly apply one number across all VPNs, protocols, or UDP flows. Measure real overhead, protocols, path MTU, IPv4/IPv6 behavior, and apps.

### Latency and hairpinning

If a regional cloud service calls back on-prem for auth/data before calling another region, every request incurs extra RTTs. Measure **business-flow p95/p99 latency**, not just gateway-to-gateway pings. Optimizing topology, DNS, and service placement often outperforms simply buying bigger VPN pipes.

## 17. Monitoring and logging: knowing the tunnel is healthy is not enough

A hybrid VPN dashboard needs **three layers**:

| Layer | Metrics/logs | What it answers |
|---|---|---|
| **Tunnel/control plane** | IKE SA/Child SA, DPD/liveness, rekey errors, peer state, BGP neighbors, route updates | Are tunnels/peers negotiating and staying healthy? |
| **Network/data plane** | Per-tunnel bytes/packets, latency/loss, drops, firewall denies, NAT, routes/FIB, flow logs | Are packets actually crossing the intended path? |
| **Identity/application** | Login/MFA, device posture, DNS lookups, API success, HTTP status, traces, transactions | Are users/services completing real work properly? |

### Events to alert on

1. Tunnel drop or liveness failure, especially if **all redundant paths** fail together.
2. BGP neighbor down, critical prefix withdrawn, or out-of-policy route learned.
3. Certificates nearing expiry, failed rotations, rising IKE negotiation/rekey errors.
4. Traffic shifting next hops/endpoints alongside rising firewall session errors.
5. Broken conditional DNS forwarding or resolver timeouts.
6. Failed remote VPN logins/MFA spikes, non-compliant posture, anomalous sessions.
7. Tunnel byte counters rising while **API success rates drop**, pointing to app/DNS/MTU/ACL faults.
8. Traffic surging off-baseline, especially toward subnets absent from the access matrix.
9. Healthy tunnel metrics while **latency, packet loss, or DB errors** breach SLOs.

**Tunnel UP is not the final SLI.** Run authorized synthetic probes or controlled transactions from target zones across intended paths to verify real applications.

### Log privacy

Remote VPN logs capture user IDs, device IDs, home IPs, work hours, and app activity. Ensure:

- Collect only security/operational fields with defined purpose and retention.
- Redact tokens, passwords, PSKs, private keys, and sensitive payloads from logs/tickets.
- Audit log viewing and permission grants.
- Separate **VPN IP pools** from user identities; join NAT or reused IPs with timestamps and session IDs.

## 18. Infrastructure as Code, drift, and change management

Across multiple VPCs/VNets, regions, and tunnels, manual clicks breed inconsistency. Use **Infrastructure as Code (IaC)** and approved sources of truth to manage:

- CIDRs, VPN peers, tunnel endpoints, and route propagation policies.
- Prefix lists, route tables, firewall/security group rules, and DNS forwarders.
- Admin identities, logging, metrics/alerts, and owners.
- HA settings, redundancy, change tickets, and rollbacks.

### Distinguish desired vs. observed state

~~~text
           IaC / Approved Network Design
                  (desired state)
                         |
                         v
                  Cloud API / Gateways
                         |
                         v
              Actual routes / SA / ACL
                  (observed state)
                         |
             Diff + peer/flow validation
                         |
                Drift alert / review
~~~

**Never auto-remediate all drift blindly** before checking whether it reflects an emergency fix, intentional failover, or real misconfig. Unchecked reconciliation loops can undo life-saving incident mitigations. Require change owners, approvals, monitoring, and reversibility.

### High-risk changes

- Pushing default routes over VPN.
- Advertising overly broad summary prefixes.
- Opening firewalls between cloud production and on-prem management.
- Changing VPN gateway authentication/certificates.
- Modifying BGP ASNs/peer IPs/route preferences on both sides.
- Enabling remote access for unmanaged devices without posture checks.
- Editing DNS forwarding or split-horizon for internal domains.
- Switching hub-spoke topologies to direct links bypassing inspection.

Require **controlled testing, rollback plans, and bidirectional verification** for all high-risk edits.

## 19. Sample design: connecting data center to cloud production

**Fictional context:** Data center hosts an authentication service and database; cloud runs production APIs. Remote employees need only the app portal and role-scoped bastion. The company wants to keep the DB off the Internet and maintain redundant VPN links.

### 19.1. Segmentation and topology

~~~text
             [Remote Managed Laptop]
                     |
          MFA + Device posture check
                     |
             [VPN/ZTNA Access]
                     |
           [Application/Bastion policy]
                     |
                      v
                [Cloud Hub 10.50/16]
                   /          \
                  /            \
       IPsec Tunnel A      IPsec Tunnel B
            |                   |
     [ISP/Edge A]          [ISP/Edge B]
            \                   /
               [On-prem GW/FW]
                       |
       On-prem 10.20.0.0/16 (Apps/Auth/DB)

                 [Cloud Hub FW]
                       |
             Cloud Prod 10.60.0.0/16
                       |
                   [API Service]
~~~

**Diagram shows two independent logical links**, not guaranteed physical diversity. Before rollout, verify both ISPs/edges/gateways genuinely separate failure domains, confirm platform route policies, and determine whether remote VPN clients traverse the hub or an app gateway.

### 19.2. Intended routing table

| Device/zone | Destination | Intended next hop/path | What to verify |
|---|---|---|---|
| On-prem edge | **10.60.0.0/16** | VPN A, VPN B per failover/BGP policy | Never advertise Guest by mistake |
| Cloud hub | **10.20.0.0/16** | Managed site-to-site VPN | Routes to exact on-prem gateway |
| Cloud prod spoke | **10.20.0.0/16** | Transit/hub security path | Never bypass hub firewall |
| On-prem apps | **10.60.0.0/16** | Internal firewall/edge | Return route and ACL present |
| Remote-access client | Permitted app/bastion prefixes only | Role-based VPN/ZTNA policy | Keep full DB subnet off client routes if unneeded |
| Guest / untrusted zone | Internal management/db ranges | No authorized access path | Deny at firewall, not merely absent routes |

If cloud adds **10.70.0.0/16** for analytics, adding routes must not grant default DC access. Update **IPAM + route policy + firewall + DNS + monitoring** strictly for approved flows.

### 19.3. Firewall and application matrix

| Source | Destination | Service | Illustrative decision |
|---|---|---|---|
| On-prem service **10.20.10.0/24** | Cloud API **10.60.20.0/24** | TCP 443 | **ALLOW** with TLS and app auth |
| Cloud API service identity | On-prem auth service **10.20.30.0/24** | TCP 443 | **ALLOW** by identity/policy if platform supports |
| Cloud API | On-prem DB **10.20.50.0/24** | Designated DB port | **ALLOW** only approved workloads; prefer service proxy/gateway where suitable |
| Guest/Unmanaged client | On-prem DB or Management | Any | **DENY** |
| Remote employee | Internal portal | HTTPS via access gateway | **ALLOW** post MFA/posture/authorization |
| Remote operations admin | Bastion/Jump host | Approved admin protocol | **ALLOW** per session and audit |
| Cloud analytics | Production DB | Any unlisted | **DENY** by default |

**This is a conceptual policy**, not production firewall syntax. Live rules must define initiation direction, NAT, workload identity or exact source IPs/subnets, logging, grant TTLs, and stateful reply handling.

### 19.4. DNS and identity

- On-prem resolvers own internal namespaces; cloud private resolvers handle cloud app names.
- Forward only approved zones; avoid DNS loops.
- Remote clients enforce DNS aligned with split/full tunnel and device policies.
- Backends require TLS/mTLS, service identity, and authorization rather than trusting tunnel IPs.
- Admins use strong MFA via bastions without exposing management ports directly on the Internet.

### 19.5. Design acceptance criteria

1. VPN A/B authenticated, rekeying cleanly, and monitored.
2. BGP/static routes hold exact prefixes with symmetric return paths across intended boundaries.
3. Cloud prod reaches only needed apps/auth/DB.
4. Remote employees have no lateral access beyond role.
5. Private DNS resolves cleanly without out-of-policy leaks/bypasses.
6. Controlled failure of one link triggers backup recovery within SLO.
7. Apps/DB work with traceable end-to-end network and app logs.
8. Keys/certs, IaC, owners, alerts, and rollbacks documented.

## 20. Acceptance testing: covering both policy allows and denies

Every test must record **authorized source and target**, timestamp, request/connection ID, gateway/firewall outcome, and application outcome. Run production tests only under approval, bounded scope, and clear stop conditions.

| Test ID | Scenario | Expected |
|---|---|---|
| **HYB-01** | Valid On-prem → Cloud API HTTPS | Tunnel, route, TLS/app authZ, and response succeed |
| **HYB-02** | Approved Cloud API → On-prem service | Proper forward/return routes, firewall state, logs |
| **HYB-03** | Guest/unmanaged → DB/management via any path | Blocked at exact security boundary |
| **HYB-04** | Remote employee logs in with MFA & compliant device | Receives only permitted apps/routes |
| **HYB-05** | Non-compliant or revoked remote user | Denied access even if network path exists |
| **HYB-06** | On-prem private DNS lookup for cloud API | Resolves cleanly without loop/timeout |
| **HYB-07** | Split-tunnel DNS from remote client | Uses policy resolver; no unintended DNS leaks |
| **HYB-08** | Dual-stack IPv4/IPv6 check if supported | No bypass paths; matching routes and firewalls |
| **HYB-09** | Single tunnel/peer drop in lab or approved maintenance | Fails over per design within service SLO |
| **HYB-10** | Scheduled rekey/certificate rotation drill | Connections stay up or recover cleanly with clear logs |
| **HYB-11** | Varying app payload sizes across link | No MTU black-holes or unexpected timeouts |
| **HYB-12** | Unauthorized prefix received from peer (lab policy sim) | Blocked from import/advertisement outside source of truth |
| **HYB-13** | Tunnel UP while cloud route/SG broken in test | Monitoring flags app outage rather than falsely marking tunnel UP as PASS |
| **HYB-14** | Separate cloud spoke tries reaching Production DB unauthorized | Denied at approved boundary |
| **HYB-15** | Post-failover configuration restoration | Routes, DNS, logs, app health, and IaC desired state align |

**Testing small pings alone is insufficient.** ICMP may be blocked; HTTPS/DB can still fail from MTU, TLS trust, auth, or broken return paths. Test **real applications and prohibited flows**.

### Acceptance test record template

~~~text
Test ID:                HYB-01
Environment:            [lab / staging / production approved]
Time + timezone:        [timestamp]
Source asset/identity:  [host / role / device posture]
Destination service:    [host / application / CIDR]
Expected path:          [site, tunnel, VRF, cloud route]
Observed path:          [RIB/FIB/flow evidence]
IKE/Child SA status:    [evidence or N/A]
BGP/static routes:      [evidence]
Firewall action:        [allow/deny and rule ID]
DNS resolution:         [resolver, answer]
Application outcome:    [success/fail, latency]
Security expectation:   [least privilege / blocked path]
Result:                 [PASS / FAIL / INCONCLUSIVE]
Evidence/Reviewer:      [ticket, logs, owner]
Rollback if needed:     [approved procedure]
~~~

**INCONCLUSIVE** applies when you cannot prove traffic traversed the tested path, logs cover only one side, or firewall/app evidence is missing. Never mark PASS purely because the tunnel reads UP.

## 21. Hybrid VPN incident investigation runbook

### Phase 1 — Isolate the failing layer

~~~text
User/API reports error
          |
          +-- DNS fails to resolve? -> resolver, split DNS, forwarding
          |
          +-- VPN SA down? -> peer, IKE, auth, NAT-T, underlay
          |
          +-- SA UP, BGP DOWN? -> peering, selectors, route control plane
          |
          +-- BGP UP, missing route? -> filtering, propagation, RIB/FIB
          |
          +-- Route right yet timeout? -> firewall, NAT, return path, MTU
          |
          +-- TCP/TLS OK yet app fails? -> cert, IAM, backend, DB
~~~

This suggests **investigation order**; multiple faults can still happen concurrently.

### Phase 2 — Collect evidence

1. Timestamps, source/dest, zones, request or connection IDs.
2. VPN peer state, IKE SA/Child SA, negotiation/rekey errors near incident time.
3. Underlay Internet/ISP health, NAT-T, path to gateway.
4. BGP neighbors, advertised/accepted prefixes, bidirectional routes/FIB, return paths.
5. Firewall denies, NAT translations, IPS, cloud security policies, VPC/VNet route tables.
6. DNS resolvers/answers, VPN client configs, and endpoint posture where relevant.
7. App/DB health, traces, TLS certificates, and authorization errors.

### Phase 3 — Verify and recover safely

- Classify **tunnel failure, routing failure, policy failure, DNS failure, or app failure** strictly from evidence.
- Identify recent changes from IaC/cloud APIs, gateway configs, routes, and certificates.
- Pick the fix with the **smallest blast radius**, full logs, change owner, and rollback.
- If failing over, confirm the backup path is tested and does not skip firewalls/IDS.
- Never open **0.0.0.0/0 any-any**, disable peer auth, or enable weak crypto to "recover faster."
- Confirm **real service recovery** from the target source rather than trusting a green gateway icon.

### Phase 4 — Post-incident review

Document the incident, time to detect/recover, route diffs, affected paths, IAM/DNS/app logs, approvers, rolled-back edits, whether secrets must rotate, and prevention steps. If an approved config caused the flaw, update test suites and sources of truth.

## 22. Case study: VPN UP yet cloud API unreachable

**Fictional context:** An enterprise moves an API to Cloud Production at **10.60.20.10**. Engineers observe both IPsec tunnels UP and BGP Established. Yet on-prem app **10.20.10.25** calling the API over HTTPS times out after a cloud route-table edit.

### Initial evidence

~~~text
VPN gateways:       IPsec tunnel A = UP; tunnel B = UP
BGP sessions:       ESTABLISHED
On-prem RIB:        10.60.0.0/16 via VPN
Cloud hub RIB:      10.20.0.0/16 received
Cloud spoke route:  changed during deployment
Firewall logs:      no conclusive application flow yet
DNS:                api.prod.cloud.example.test -> 10.60.20.10
Client:             HTTPS timeout
Verdict:            routing/policy/MTU/application not yet isolated
~~~

This data **does not prove the tunnel is broken**. `BGP Established` shows peer control-plane health, not whether spoke routes, firewalls, or return paths are intact.

### Competing hypotheses

1. **Cloud spoke lacks return route** to `10.20.0.0/16`, or points to the wrong next hop.
2. **Cloud firewall/NSG/SG** blocks TCP/443 or responses.
3. **Asymmetric routing** splits flows across dual tunnels/firewalls without synchronized state.
4. **MTU/PMTUD** drops large packets while small probes pass.
5. Stale DNS cache points to an old workload IP or changed endpoint.
6. Service/API crashed, TLS trust/authorization failed, or backend is unready.

### Verification workflow

1. Verify DNS IP and target **exact host, port, and app**.
2. Inspect effective routes at cloud spoke, hub, and on-prem for **forward and return directions**.
3. Check firewall flow logs/rule hits/NAT to confirm whether packets reach the cloud API.
4. Check server TLS/app logs; if requests reach the app, troubleshoot inside the app layer.
5. Compare small vs. large payloads if MTU is suspected rather than relying on ping.
6. Compare route diffs against change tickets to isolate exact impact.
7. Restore via approved change and re-test both **ALLOW** and **DENY** paths.
8. Verify tunnel failover and security inspection path post-fix without neglecting HA.

### Sample conclusion

If the cloud spoke lacked a return route through the hub, conclude **root cause verified at the routing layer** once the route is restored under change control, the app recovers, and bidirectional logs align. If only "VPN UP and client timeout" are observed, report **"cause not yet isolated"** rather than blaming the app blindly.

## 23. Common mistakes

| Misconception | Why it is dangerous or wrong | Sound practice |
|---|---|---|
| "Tunnel UP means the hybrid network works" | Routes/DNS/ACLs/MTU/apps can fail | Verify RIB/FIB, flows, and real transactions |
| "Having VPN makes all hosts on both sides trusted" | VPN does not replace authorization/NAC/app security | Least privilege by zone, identity, and workload |
| "Private connections are automatically encrypted" | Private connectivity may be unencrypted dedicated transport | Define IPsec/TLS needs per threat model |
| "BGP Established means routes are right" | Prefixes can be filtered, unselected, or absent from FIB | Inspect received/accepted/selected and return paths |
| "Two tunnels always equal HA" | Both may share one ISP/router/region | Analyze failure domains; test failover |
| "Allow all between two CIDRs makes ops easy" | Opens lateral movement and breaks segmentation | Per-app/role rules, default deny |
| "Overlapping cloud and on-prem CIDRs don't matter" | Routing cannot disambiguate targets | Renumber or use controlled translation/VRFs |
| "Only forward routes matter" | Stateful return paths and NAT cause timeouts | Verify both directions and firewall state |
| "Blocking all ICMP boosts security" | Breaks PMTUD and connectivity | Filter exact types and scopes needed |
| "Full tunnel is always better than split tunnel" | Hairpinning, bottlenecks, and exceptions create trade-offs | Decide by data, policy, devices, and SLOs |
| "Remote VPN MFA allows direct DB access" | VPN MFA does not authorize apps | Separate authorization and bastions/app gateways |
| "IPv4 rules protect IPv6 too" | Dual-stack can route out-of-band | Test IPv6 routes/firewalls/DNS |
| "Installed PSK/cert needs no lifecycle upkeep" | Expiry, leaks, or rekey errors cause outages | PKI lifecycle, alerts, rotation |
| "One traceroute proves the entire path" | ECMP, ICMP rules, tunnels/overlays mask hops | Use flows, routing telemetry, multi-source tests |
| "Cloud hub is the only place needing a firewall" | Spokes/workloads may have alternate paths and rules | Inventory routing + SGs/NACLs + endpoints |
| "Approved change ticket means route edit is safe" | Approved edits can still deploy wrong | Compare desired vs. observed + test |
| "Good ping means good API" | DNS, TLS, DB, MTU, and app logic affect APIs | Synthetic transactions and app tracing |

## 24. Self-check questions

1. Why do site-to-site VPN and remote-access VPN require different identity policies?
2. What roles do IPsec/IKEv2, IKE SA, Child SA, ESP, and NAT-T each play?
3. Why do **two UP tunnels** still fail to prove HA?
4. Why does cloud routing require both forward and return routes?
5. How do route-based and policy-based VPNs differ? Why can you not pick solely by name?
6. What happens when on-prem and cloud share **10.10.0.0/16**? Which solution ranks first?
7. Does `BGP Established` prove all prefixes entered the FIB? Which route sets must be inspected?
8. Why advertise only approved CIDRs and avoid pushing default routes across VPN unnecessarily?
9. In a hub-spoke topology, where can traffic bypass the hub firewall?
10. Is MFA for remote staff enough to grant access to every cloud subnet?
11. How do full tunnel and split tunnel affect DNS/IPv6 leaks, egress visibility, and performance?
12. What must be verified in on-prem/cloud conditional DNS forwarding to prevent loops and timeouts?
13. Why can HTTPS apps fail on large payloads while small pings succeed?
14. When SAs read UP yet an API times out, which layers must you inspect before changing VPN configs?
15. Does a private cloud link guarantee end-to-end data confidentiality? What must be added per threat model?
16. Which signals warn of expiring VPN certs or failing rekeys?
17. Why does an approved cloud route-table update still need regression tests for both ALLOW and DENY?
18. Propose a test matrix covering HA, DNS, IPv6, route leaks, policies, and app success for your hybrid environment.

## 25. Key takeaways

**Designing hybrid cloud VPN means engineering a secure, operable, properly routed, and access-controlled communications architecture — not merely standing up an IPsec tunnel.** Site-to-site VPN, remote-access VPN, ZTNA, private connectivity, and hub/spoke each play distinct roles; choose by **business flows, fault domains, security needs, and SLOs**. Secure tunnels require peer authentication, appropriate cryptography, key governance, accurate routing, sound DNS, and explicit firewall/identity enforcement points.

Resilient hybrid networks demand **non-overlapping IPAM/CIDRs, filtered BGP/static routes, symmetric return paths, truly independent HA, IPv4/IPv6 parity, hybrid DNS, segmentation, and least privilege**. Remote users need **MFA, device posture, and per-app authorization**, never default network-wide entry. Operations must monitor **IKE/SAs, BGP, FIB/flows, DNS, firewalls, latency, and application transactions**, backed by IaC/change control, failover drills, rotation, MTU validation, and rollbacks. Consider the job done only when **legitimate traffic traverses the right path and succeeds**, while **unauthorized traffic is demonstrably blocked** across both network and application logs.
