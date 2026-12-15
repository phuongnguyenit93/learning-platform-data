# Guest network: Designing and securing guest Wi-Fi networks

## 1. What is a guest network?

A **guest network** is a network zone for users or devices **outside the governance and trust scope of internal assets**, such as office visitors, short-term partners, or event attendees. Within **Wireless security**, guest networks are typically delivered via one or more **guest Wi-Fi SSIDs** prioritized for controlled Internet access rather than direct entry onto the corporate network.

The goal is more than creating an SSID named “Guest.” An effective design clearly defines the **guest access zone**, **infrastructure services required for connectivity**, **internal networks that must be protected**, and **how policy is enforced along the traffic path**.

In the **SECURITY_NETWORK_SECURITY** module, guest networking ties together multiple layers: VLAN/VRF segmentation, firewalls and access control, DNS protection, connection authentication, IDS/IPS intrusion detection, wireless security, and layered on-premises or cloud architecture. A well-designed guest network limits blast radius if a visitor's device carries malware or is compromised, though it does not replace application security, endpoint security, and monitoring.

**After this lesson, you will be able to:**

1. Explain the differences between **SSID**, **VLAN/subnet**, **security zone**, and **client isolation**.
2. Build a guest-network traffic matrix following **Internet-only** principles or permitting only explicitly approved services.
3. Choose **Open, OWE/Enhanced Open, WPA2/WPA3-Personal, WPA-Enterprise, and captive portal** options aligned with trust level and client capability.
4. Recognize the limitations of captive portals, shared passwords, randomized MAC addresses, and methods for blocking guest-to-guest lateral access.
5. Test IPv4, IPv6, DNS, DHCP, roaming, and peer-to-peer controls without disrupting production systems.
6. Plan operations, monitoring, incident response, and guest-credential lifecycle management.

## 2. Trust boundaries in guest Wi-Fi networks

### 2.1. An SSID does not automatically create network segmentation

An **SSID (Service Set Identifier)** is the Wi-Fi network name devices see and choose to join. An SSID can map to a VLAN, a tunneled network back to a controller, or access policies enforced by the WLAN system through other means. Yet **simply creating another SSID does not guarantee L2/L3 separation**: if guests are still bridged onto the internal network and can send packets to corporate hosts, no real security boundary exists.

| Concept | Primary function | Do not confuse with |
| --- | --- | --- |
| **SSID** | Identifier to find and join a Wi-Fi network | Does not itself decide which IP destinations are reachable |
| **VLAN** | Separates L2 broadcast domains when configured properly | Does not replace L3 boundary firewalls/ACLs |
| **Subnet** | IP address space of a network | Two subnets can still route to each other unless blocked |
| **VRF** | Separates routing tables and forwarding contexts | Requires designing Internet egress and any inter-VRF links |
| **Security zone** | Resource group sharing an access policy | Must attach to an enforcement point that actually sees the traffic |
| **Firewall/ACL** | Permits or denies by source/destination/service | Effective only along the applied path or interface |
| **Client isolation** | Restricts direct Wi-Fi client-to-client exchanges | Does not inherently block paths via routers, wired LAN, or other APs |
| **Captive portal** | Page/workflow for terms acceptance or access auth | Does not encrypt the Wi-Fi link or replace app authentication |

### 2.2. Groups that must be separated from the guest network

A typical guest network **has no business needing** direct paths to:

- Corporate workstations, application servers, and databases.
- Management addresses of access points, WLAN controllers, switches, routers, hypervisors, and security appliances.
- Storage networks, backup infrastructure, cameras, IoT/OT hardware, or unapproved internal printing.
- Admin VPN networks, branch interconnect subnets, production/development zones, or private cloud management paths.
- Other guest clients when **guest-to-guest isolation** policy forbids peer communication.

Exceptions like public printers, meeting-room displays, or event check-in kiosks must be **architected as isolated shared services**, never by opening the entire corporate network just to make one feature work.

### 2.3. A guest network is not an invulnerable sandbox

Visitor devices can still hit malicious Internet sites, fall for phishing logins, or generate excessive traffic. Guest networks can also be spoofed by **evil twins/rogue access points**. Design aims to **bound trust scope, safeguard infrastructure, and maintain availability**, never promising “unhackable.”

## 3. Threat modeling for guest networks

Before configuring anything, identify:

1. **Assets to protect:** internal data, management planes, bandwidth, DNS, Wi-Fi controllers, user experience, and personal data in portals/logs.
2. **Access actors:** invited guests, outsiders within RF coverage, staff joining the wrong SSID, personal devices, or malware-infected endpoints.
3. **Entry surfaces:** RF signals, shared passwords, portals, WLAN admin APIs, DNS/DHCP, gateways, VPNs, and exception services.
4. **Lateral/traversal paths:** guest WLAN to peer clients, gateway/management, internal subnets, Internet, or inbound over established flows.
5. **Consequences:** unauthorized access, eavesdropping/phishing, credential/data theft, DHCP exhaustion, airtime saturation, and inflated Internet bills.

| Threat | Scenario | Recommended defense layers |
| --- | --- | --- |
| Lateral entry to corporate network | Guest laptop attempts to connect to internal servers | VLAN/VRF, deny rules, and route verification |
| Guest-to-guest | Two guest devices probe or connect to each other | Client isolation, L2/L3 ACLs, multi-AP testing |
| Rogue AP/evil twin | Fake AP advertises a matching guest SSID | AP inventory, RF monitoring, clear official AP guidance, user awareness |
| Shared guest password leaked | Password spreads outside intended audience | Credential lifecycle, vouchers/PPSK if supported, periodic rotation by risk |
| Compromised guest endpoint | Client malware scans or attacks other networks | Segmentation, firewall, IDS/IPS, or flow monitoring at suitable points |
| Spoofed DHCP/DNS | Client receives invalid gateway/DNS | DHCP snooping, RA/DHCPv6 guards, trusted-port limits |
| Wi-Fi or WAN saturation | Heavy streaming or abusive traffic floods | QoS, rate/concurrency limits, airtime/bandwidth monitoring, upstream protection |
| Captive portal phishing | Fake portal harvests credentials | HTTPS, managed domain, avoid requesting sensitive unneeded credentials |
| IPv6 overlooked | Internal IPv4 blocked yet IPv6 reaches corporate | IPv6 firewall/ACLs, RA/DHCPv6 policies, dual-stack testing |
| Access log exposure | Portal and DHCP logs hold excessive visitor data | Least privilege, retention, audit, and data minimization |

**Principle:** not every risk is solved by one firewall rule. L3 blocking protects servers yet does not stop an evil twin over the air; Wi-Fi encryption protects the radio link yet does not stop database access if routing/firewalls are wide open.

## 4. Internet-only reference architecture

A common pattern is **guest SSID → dedicated guest zone → firewall/gateway → Internet**, with rules allowing only necessary core services and denying internal paths.

~~~mermaid
flowchart LR
    G[Guest device] -->|Guest SSID| AP[Access point]
    AP -->|Guest VLAN or tunnel| W[WLAN controller / switch]
    W --> F[GUEST zone firewall / gateway]
    F -->|Egress policy| I[Internet]
    F -->|Approved flows only| H[DNS / DHCP / Portal]
    F -. Block .-> C[Corporate network]
    F -. Block .-> M[Management network]
    G -. Client isolation .-> G2[Other guests]
~~~

This diagram shows **logical boundaries** without requiring every deployment to own dedicated controllers or standalone firewalls. If APs perform local breakout, the gateway may sit at the branch. If guest traffic tunnels to a controller/cloud, filtering may sit at tunnel termination. Verify the **actual forward and return paths**.

### 4.1. Sample zones for discussion

| Zone | Illustrative prefix | Function |
| --- | --- | --- |
| GUEST | 192.0.2.0/24 | Guest Wi-Fi clients |
| CORP | 198.51.100.0/24 | Enterprise resources |
| MGMT | 203.0.113.0/24 | AP, switch, controller, firewall management |
| WAN | ISP-assigned uplink | Internet connectivity |

These IPv4 prefixes are **documentation-only per RFC 5737**; substitute valid allocated ranges in labs or real deployments. For IPv6, example prefixes use **2001:db8::/32** per RFC 3849, which are non-routable publicly.

**Important note:** “guests only go to the Internet” does not mean blindly blocking all private addresses before checking core services. Org-managed DHCP, DNS resolvers, captive portals, or NTP might sit on private IPs. Define specific exceptions **first** before applying denies to protected internal networks and unwanted transit paths.

### 4.2. Purpose-based recommended traffic matrix

| Source | Destination | Service | Desired decision |
| --- | --- | --- | --- |
| Guest client | Guest-zone DHCP/relay | DHCPv4 UDP 67/68 along path | **Allow** per IP allocation model |
| Guest client | Approved DNS resolver | UDP/TCP 53 as used | **Bounded Allow** |
| Guest client | Portal/authentication gate | HTTPS and needed bootstrap targets | **Scoped Allow** |
| Guest client | Public Internet | Services per acceptable-use policy | **Allow** via gateway/firewall |
| Guest client | CORP network | Any non-excepted service | **Deny** |
| Guest client | MGMT zone | Admin SSH/HTTPS/SNMP/APIs and other ports | **Deny** |
| Guest client | Internal backup/IoT/OT networks | Any unapproved service | **Deny** |
| Guest client | Other guests | Unapproved L2/L3 peer traffic | **Deny** via suitable control |
| Any Internet | Guest client | Unsolicited inbound connections | **Deny** at ingress per policy |
| Firewall/gateway | Guest client | Replies for permitted sessions | **Allow** per matching stateful policy |

This is an **intent matrix**, not a copy-paste ruleset for every vendor. Rule ordering, semantics, NAT, stateful inspection, multicast, IPv6, DHCP broadcasts, and traffic targeting the gateway itself vary by platform/architecture.

### 4.3. Management and data-plane boundary

AP/controller management interfaces should reside in a **dedicated management VLAN/zone** or restricted control system. Even though an AP serves guest Wi-Fi, guest clients must never gain permission to hit HTTPS/SSH on the AP's management IP.

**Control/management plane** traffic—such as controller–AP, RADIUS, syslog, monitoring, or firmware updates—must be separated from the **data plane** carrying visitor traffic. Blindly blocking all traffic “to the AP” can break WLAN management; explicitly define allowed sources and destinations at each layer.

## 5. Multi-layer segmentation and client isolation

### 5.1. Separating SSIDs with VLAN/VRF or equivalent policy

Some systems bind the guest SSID to a dedicated VLAN; others use central tunneling or policy-based segmentation. In both cases:

- Verify **SSID-to-VLAN/zone mapping** across every AP and site.
- Ensure gateways, DHCP scopes, and DNS return values match the guest zone.
- Ensure routes to CORP/MGMT are blocked or not imported across VRFs.
- Block internal access at an **enforcement point that actually sees the traffic**.
- Verify policy for both IPv4 and IPv6, and for clients on both the same and different APs.

**A separate VLAN does not replace a firewall.** If an L3 gateway routes from GUEST to CORP without blocking rules, guests still get through. Conversely, if two guest devices on the same VLAN talk at Layer 2, an L3 gateway firewall **never sees** that connection.

### 5.2. Wireless client isolation

**Client isolation** (also called AP isolation, peer isolation, or similar vendor terms) prevents or limits direct exchanges between guest Wi-Fi stations.

Questions to verify:

1. Are clients on the same AP blocked from direct unicast traffic?
2. Are clients on **two different APs** sharing the same SSID/VLAN also blocked?
3. Can a Wi-Fi client reach a **wired device** plugged into the same VLAN?
4. Do routes across guest subnets/sites or VPNs bypass isolation?
5. How are multicast/broadcast, mDNS, SSDP, and discovery handled?
6. Do IPv6 Neighbor Discovery and essential services continue working?

Never assume “Enable client isolation” does the exact same thing across every controller. Some features restrict only stations on the same AP, whereas cross-AP or wired peers require **private VLANs, ACLs, or distributed policies**.

### 5.3. Blocking lateral traffic while preserving core services

Even inside a guest VLAN, clients still need **DHCP**, **ARP** for IPv4, **Neighbor Discovery/Router Advertisements** for IPv6, and related protocol messages to function. Indiscriminately dropping all broadcasts/multicasts or ICMPv6 will break connectivity.

Design **destination-aware isolation**: block guest peer-to-peer traffic and protect the management plane, while permitting required foundational protocols between clients and the gateway/relay/resolver. DHCP snooping, ARP inspection, RA Guard, or other access-layer controls can help where supported and tested.

### 5.4. Exceptions for printing or screen casting

Occasionally guests need a public printer or a conference-room display. Never turn off guest isolation globally just to make that work.

A controlled architecture can use:

- Printers/displays placed in a dedicated **SHARED-GUEST-SERVICE** zone.
- Guest access restricted to the exact IP/service/port with appropriate authentication.
- Managed mDNS/Bonjour gateway if discovery is required, rather than bridging all multicast between guest and CORP.
- Strict limits blocking the shared device from accessing the internal corporate network.
- Logging, an assigned owner, and an exception expiration.

Never infer “printer access needed” means guests get access to the whole printer subnet or the device's admin interface.

## 6. Wi-Fi encryption and authentication for guests

Encrypting the **wireless link** is separate from gating network access via a **captive portal** or application-layer auth. Pick an approach matching visitor types and device compatibility.

| Option | Wireless link protection | Auth/access | Pros | Risks/limits |
| --- | --- | --- | --- | --- |
| **Open Wi-Fi** | No link-layer Wi-Fi encryption | Optional portal | Simple, broad client compatibility | Traffic unprotected by Wi-Fi encryption; apps must use TLS |
| **OWE / Wi-Fi Enhanced Open** | Per-link encryption with unique session keys, no shared password | Does not authenticate user or AP | Improves radio privacy over Open | **Does not authenticate AP identity**; still needs evil-twin mitigation |
| **WPA2-Personal (AES/CCMP)** | Wi-Fi encryption and integrity when properly configured | Shared password | Wide device support | Shared password leaks easily; PSK holders have advantages in some threat models |
| **WPA3-Personal (SAE)** | Improved auth and key setup vs. WPA2-Personal | Password/SAE | Fits password-protected guest Wi-Fi with modern clients | Shared password remains a managed secret; test legacy compatibility |
| **WPA-Enterprise (802.1X/EAP)** | Identity-system auth and per-session keys | RADIUS/EAP, account/cert per design | Grants identity-tied permissions | Harder guest onboarding; requires proper PKI/trust |

### 6.1. WPA3-Personal does not eliminate guest password management

WPA3-Personal uses **Simultaneous Authentication of Equals (SAE)** to improve key exchange over WPA2-PSK. Yet if many visitors share **one password**, external sharing can still let unintended users onto the guest network. When running shared-password guest Wi-Fi, maintain a **distribution/revocation lifecycle**: rotate passwords regularly, issue per-event, or use **PPSK/DPSK/MPSK** if your vendor supports per-group/device keys.

Avoid WEP, legacy WPA, or TKIP for old-device compatibility. Extremely outdated clients should follow a formal exception policy instead of weakening security across the whole network.

### 6.2. OWE and network-authentication limits

**Opportunistic Wireless Encryption (OWE)** encrypts over-the-air data without asking users for a shared password, improving privacy on unauthenticated networks. Yet OWE **does not prove the visible SSID belongs to a legitimate enterprise AP**; attackers can still spin up lookalike networks to phish users.

Thus, with OWE/Open, users still need HTTPS with valid certificates; enterprises should publish official SSID guidance and monitor for rogues/evil twins where appropriate. Do not equate “OWE encrypted” with “verified hotspot owner.”

### 6.3. Protected Management Frames (PMF)

**Protected Management Frames (PMF, 802.11w)** protects specific Wi-Fi management frames once appropriate security state is established. WPA3 enforces matching PMF rules; support levels and mixed/transition policies depend on hardware and deployment profiles.

PMF reduces certain management-frame spoofing, yet does not immunize Wi-Fi against jamming, RF congestion, or all radio attacks. Never flip “optional/required” blindly without testing client compatibility and checking applicable standards.

## 7. Captive portals: access admission, not Wi-Fi encryption

A **captive portal** directs users to an onboarding or login page before granting network permissions per policy. It may require accepting terms of service, entering a voucher, signing in with an authorized identity, or completing visitor registration.

Portals can be hosted on a WLAN controller, gateway, cloud WLAN service, or dedicated NAC/access platform. **A portal does not encrypt Wi-Fi frames**, does not replace WPA2/WPA3/OWE, and does not prove a guest device is safe.

### 7.1. Illustrative access flow

~~~mermaid
flowchart TD
    Join[Guest joins SSID] --> IP[Receives guest IP / DNS]
    IP --> State{Already authorized?}
    State -->|No| Portal[Captive portal / registration workflow]
    Portal --> Verify{Access criteria valid?}
    Verify -->|No| Restricted[Portal and bootstrap services only]
    Verify -->|Yes| Allowed[Apply guest Internet-only policy]
    State -->|Active valid session| Allowed
    Allowed --> FW[Firewall: block CORP / MGMT, allow egress per policy]
~~~

This flow is a **business workflow**, not a mandate for a single HTTP redirection method. Some OSs run a **Captive Network Assistant**, while newer networks use structured portal discovery via DHCP/IPv6 RA and APIs. Users may also open the portal manually via published instructions.

### 7.2. HTTPS and redirection challenges

A portal cannot arbitrarily intercept **HTTPS sessions to arbitrary websites** while preserving valid TLS verification. If a gateway substitutes a portal page for an HTTPS site with a mismatched certificate, browsers throw security warnings; **never instruct guests to ignore certificate warnings**.

Design goals:

1. Serve the portal over **HTTPS with a valid domain and trusted certificate**.
2. Use client/platform-supported captive portal discovery mechanisms where available.
3. Permit exact bootstrap services such as DNS, the portal, and approved connectivity-check endpoints.
4. Never intercept/spoof TLS on user-requested sites to force portal display.
5. Avoid asking for personal email or corporate passwords in guest portals unnecessarily.

Specifications like **RFC 8908 (Captive Portal API)** and **RFC 8910 (DHCP/RA Captive Portal Identification)** define structured signaling. Support varies by client, gateway, and vendor; do not assume every device implements them.

### 7.3. Walled garden and pre-authentication exceptions

A **walled garden** is the set of destinations reachable **before portal completion**. A network may need:

- DHCP and DNS so clients get IPs and resolve the portal.
- HTTPS to the portal's hostname.
- Approved authentication endpoints.
- Minimal connectivity-check endpoints required for captive detection.

An overly broad walled garden creates portal bypasses. One that is too tight prevents the portal from loading because DNS fails, assets break, or cert validation (CRL/OCSP) hangs. Test across real OSs and paths, keeping exceptions scoped strictly by destination/function.

### 7.4. Portal sessions, vouchers, and access rights

| Method | Best fit when | What to manage |
| --- | --- | --- |
| Click-through terms | Public guest access with minimal identity needs | Policy communication, session limits, rate limits |
| Event vouchers | Conference/event guests with bounded stay | Expiry, device limits, voucher issuance and revocation |
| Sponsored guest accounts | Partners needing employee sign-off | Sponsor, expiration, audit logs, revocation workflow |
| Rotating SSID password | Small offices where complex onboarding isn't feasible | Sharing scope, rotation schedule, client support |
| Per-guest identity/key | Need to revoke individual visitors | System support, lifecycle, secret protection, and privacy |

**A MAC address is not a strong identity.** Clients randomize MACs per SSID, and MACs can be spoofed. Recording MACs in a portal is merely an operational signal, insufficient to prove user identity or trustworthiness.

### 7.5. Protecting the portal system

A portal is a web application and requires standard app hardening:

- Valid TLS; never log passwords, tokens, or credentials in URLs or logs.
- Session-hijacking protections and strict session timeouts.
- Strong authentication/authorization for sponsor, admin, and voucher-issuing APIs.
- Rate limiting, anti-abuse form protections, and error monitoring.
- Never expose controller admin interfaces through the guest portal.
- Secure SSO/identity integrations where used.
- Collect only strictly needed visitor data, disclosing purpose and retention.

**Accepting terms of use is not identity authentication**, and a valid voucher does not prove the client device passed security checks.

## 8. DHCP, DNS, and IPv6 on the guest network

### 8.1. DHCPv4 and pool sizing

Guest devices need valid IPs, subnet masks, gateways, and DNS for the GUEST zone. If using DHCP relay to a central server, verify **relay, scopes, VLAN segmentation, DHCP snooping policy**, and required UDP path permissions.

Sample lab scope description:

~~~text
Guest subnet:     192.0.2.0/24
Gateway:          192.0.2.1
Dynamic pool:     192.0.2.100 - 192.0.2.199
DHCP server:      Approved gateway or relay
DNS service:      Guest-dedicated resolver
Policy:           Internet-only plus infra exceptions
~~~

This pool holds **100 addresses** (.100 to .199). Choose lease duration based on concurrent clients, turnover rate, and tolerable DHCP outage window. Overly long leases exhaust pools during busy events; overly short leases cause frequent renewals and amplify relay/server outages.

Never infer “client got DHCPACK” means Internet works: captive portal, DNS, routes, firewalls, or upstream links may still block traffic.

### 8.2. DNS for guests

Define the guest DNS resolver explicitly:

1. Which resolvers are clients permitted to query?
2. Could the resolver accidentally expose internal DNS zones or sensitive hostnames?
3. Is DNS filtering/monitoring (if used) enforced at the resolver or gateway?
4. When using a captive portal, can clients resolve the portal prior to login?
5. If clients use **DNS over HTTPS (DoH)** or **DNS over TLS (DoT)**, does the architecture actually govern/observe them as assumed?

**Blocking UDP/TCP 53 to unapproved resolvers does not stop all encrypted DNS**: DoH runs over HTTPS and may evade port-based blocks. Avoid promising absolute DNS filtering unless the architecture has suitable inspection/enforcement capabilities and authority.

In enterprises, deploy a dedicated guest resolver or view to avoid leaking internal split-horizon zones. Never assume a guest-facing resolver is harmless if it still resolves sensitive internal records.

### 8.3. Access-layer DHCP and ARP protection

A **rogue DHCP server** can hand out invalid gateways/DNS, knocking visitors offline or hijacking routes. **DHCP starvation** can exhaust pools if a device floods requests using varying client identifiers.

Controls like **DHCP snooping**, access-port DHCP rate limits, **Dynamic ARP Inspection (DAI)**, and **IP Source Guard** can help when properly deployed. Ensure AP/controller/relay ports are configured as trusted; misconfigured snooping can block legitimate DHCP completely.

Do not assume every AP supports full enterprise-switch security features, or that switch-level DHCP snooping inspects Wi-Fi frames when traffic tunnels back to a controller.

### 8.4. IPv6: do not leave an unguarded access path

With **dual-stack**, guests can hold both IPv4 and one or more IPv6 addresses assigned via **Router Advertisements (RA), SLAAC**, and/or DHCPv6. Blocking CORP only on IPv4 is **insufficient** if an IPv6 route still reaches internal networks.

Check:

- Do guests receive the right IPv6 prefix, default router, and DNS?
- Does the IPv6 firewall block guest → CORP/MGMT and forbidden peers?
- Are there **rogue RAs/DHCPv6** on the WLAN, and does infrastructure enforce guards?
- Are **ICMPv6 Neighbor Discovery and Path MTU Discovery** allowed appropriately?
- Do globally routable guest IPv6 addresses enforce inbound/outbound policy as designed?
- Were all allow/deny tests executed over both IPv4 and IPv6?

**Do not rely on NAT66 as an IPv6 firewall substitute.** IPv6 commonly gives clients global addresses, so default-deny ingress, internal access limits, and egress rules remain essential. If the organization **does not support IPv6**, manage RAs, routes, and client configurations consistently—never assume “no IPv6 in DHCPv4” means IPv6 is inactive.

### 8.5. Gateways and NAT

For IPv4, the guest subnet commonly passes through **source NAT (SNAT/PAT)** at the gateway to reach the Internet. External services then see the gateway's public IP rather than individual private client IPs—affecting forensics and source-based rate limits.

NAT **is not full segmentation**: firewall rules must block internal targets and unsolicited WAN inbound connections per design. Where gateways use multi-WAN, VPNs, or inter-site routes, verify no alternate route lets guests bypass into internal networks.

## 9. Access policy: least-privilege bounds

### 9.1. Intent-based policy example

~~~text
ZONE GUEST:
  allow DHCP to approved DHCP service / relay
  allow DNS to approved guest resolvers
  allow HTTPS to approved captive portal/bootstrap endpoints
  deny  GUEST -> CORP subnets
  deny  GUEST -> MGMT subnets and network-device management
  deny  GUEST -> protected IOT/OT/STORAGE/VPN subnets
  deny  direct guest-peer communication if isolation policy requires
  allow GUEST -> Internet according to approved egress rules
  deny  other unsolicited inbound / inter-zone connections

Notes:
  * IPv4 and IPv6 must both be evaluated.
  * DHCP/ARP/RA/ND have distinct L2/L3 handling.
  * Stateful reply traffic follows the firewall platform's semantics.
  * This is vendor-neutral policy intent, not executable configuration.
~~~

**Do not blindly copy that line order into an arbitrary firewall.** Some platforms evaluate first-match rules, others use zone-based policies or ACLs with unique semantics; packets destined for the gateway itself behave differently from transit packets. Build real rules matching your forwarding path and verify behavior.

### 9.2. Never open internal networks just to get guests “online”

A risky anti-pattern:

~~~text
ALLOW GUEST -> ANY ANY
DENY  GUEST -> CORP (placed after the allow-all rule)
~~~

On a **first-match** firewall, the broad ALLOW shadows the DENY underneath so it never fires. Account for **network management interfaces**, branch private/routed ranges, special service IPs, IPv6, and VPN/hybrid paths—not just a single CORP subnet.

Manage exceptions by **source, destination, protocol, owner, reason, and expiry**. If a visitor genuinely needs an internal system, grant access via an intermediary portal/service or a dedicated partner profile instead of opening the entire guest zone.

### 9.3. Client isolation and firewalls are complementary controls

A gateway firewall blocks GUEST → CORP, yet **never sees** guest A → guest B when they sit in the same subnet and speak directly at L2. Conversely, client isolation stops A ↔ B, yet **does not block** guest → CORP across a misconfigured gateway.

Test **both paths**. Even when same-AP stations are isolated, check bypasses via controllers, other APs, alternate subnets, or wired hosts in the same VLAN.

### 9.4. Policy for guests using personal/corporate VPNs

Visitors may need their own employer's VPN to work. Restrictive guest ports/protocols may block or force fallback on some VPNs. Allowing or denying visitor VPNs should be a deliberate **acceptable-use and business policy choice**, not a blanket assumption that all VPN traffic is malicious.

Permitting visitor VPNs does not mean the organization controls encrypted payloads inside their tunnels. Keep controls focused on **source segmentation, resource limits, blocking internal reachability, and metadata telemetry**.

## 10. Maintaining performance, availability, and fairness

A guest network must be both secure and **reliably usable** for legitimate visitors. Overly harsh rules break work; overly lax policies let guests degrade corporate systems via shared bandwidth, gateway CPU, or AP airtime.

### 10.1. Airtime and RF are distinct from WAN bandwidth

Wi-Fi uses **shared radio resources**. Crowds of devices in coverage compete for airtime even when guest and CORP sit on separate VLANs.

| Resource | Risk | Protection approach |
| --- | --- | --- |
| **Airtime** | Weak or excessive clients consume channel time | Plan AP density, channels, power, band steering/airtime fairness per capability |
| **WAN bandwidth** | Guest streaming/uploads choke corporate uplinks | Bandwidth caps/traffic shaping and priority for critical apps |
| **DHCP pool** | High device churn leaves leases unreleased | Pool sizing, lease duration, and utilization alerts |
| **DNS resolver** | Query floods or resolver failures | Capable resolvers, abuse limits, latency monitoring |
| **Controller/gateway** | Session, NAT, portal, or TLS overload | Capacity planning, redundancy, connection limits, observability |
| **Captive portal** | Portal downtime locks out visitors | Health checks, downtime fallback plan, user support |

No single **Mbps/client** cap suits every organization. Tune based on client counts, conferencing needs, uplink size, corporate priority, and AP/controller hardware. **Throttling Internet bandwidth does not fix RF airtime congestion**, and vice versa.

### 10.2. Rate limits and quotas

Apply limits by SSID, client group, voucher/account, or overall guest zone:

- **Maximum bandwidth or shaping:** stops one client monopolizing the uplink.
- **Session/concurrent connection limits:** protects state tables and gateways where needed.
- **DNS/HTTP rate limits:** curbs abuse or retry storms.
- **Per-session/guest quotas:** time or volume limits if required by policy.
- **Traffic prioritization:** safeguards voice/video conferencing or corporate traffic per design.

Never enforce per-user rate limits on a **NAT gateway's public IP**: that lumps all visitors into one shared bucket. Likewise, MAC-only tracking fails when clients randomize or change addresses.

### 10.3. Adding SSIDs is not the only way to improve security

Multiple SSIDs on the same radio increase management overhead and config complexity. Many platforms assign policies/VLANs by user group or profile rather than spinning up separate SSIDs per partner. Choose designs balancing **compatibility, operability, true segmentation, and RF airtime**.

The 2.4 GHz, 5 GHz, and 6 GHz bands vary in range and device support; band names **do not define** client trust levels. Verify specific security mandates for Wi-Fi 6E/7 or WPA3 modes against device capabilities and standards.

### 10.4. Roaming and AP transitions

When guests move between APs:

1. Are SSID/security profiles consistent?
2. Do clients retain IPs/leases and captive-portal sessions as designed?
3. Does switching APs or controllers drop client isolation or misassign VLANs?
4. When moving to a new site/segment, does the portal re-prompt properly per policy?
5. Are there transient exposure windows during auth/policy handoffs?

**Successful connection roaming does not prove segmentation remained intact.** Re-test rules after AP transitions and wake-from-sleep reconnects.

## 11. Phased guest network deployment

### Step 1 — Define acceptable-use policy

Establish who may use guest Wi-Fi, approved purposes (Internet, partner VPNs, public printing/casting), session lifetimes, and legal/internal policies for notices, logging, and privacy.

Never grant CORP privileges automatically just because a visitor is a frequent partner. When internal access is needed, design a **partner profile** or authenticated, tightly scoped application-access mechanism.

### Step 2 — Inventory and threat model

Document APs, switches, controllers, routers/firewalls, DHCP/DNS, captive portal, RADIUS if used, WAN links, and IPv4/IPv6 subnets. Map trust boundaries, bypass paths, same-AP/cross-AP peers, and protected management assets.

### Step 3 — Build an isolated guest zone

Configure the SSID and map to the guest VLAN/VRF or tunnel zone per architecture. Ensure DHCP scope, default gateway, and DNS reach guest-only services; verify inter-zone routing and client isolation.

For multi-branch APs, decide between **local breakout** and **central tunnel**:

- **Local breakout:** guest traffic exits straight to the Internet at the site; requires consistent firewall/DNS/monitoring at every site.
- **Central tunnel:** traffic tunnels back to a central controller/gateway; simplifies central policy yet impacts latency, tunnel capacity, and WAN dependency.

Neither model is universally better: weigh topology, hardware resources, availability, and real traffic patterns.

### Step 4 — Choose Wi-Fi security and onboarding

Select Open/OWE/WPA2/WPA3/Enterprise per policy and supported clients; configure appropriate PMF, disable insecure or unnecessary legacy features, and secure password/voucher distribution plus portal HTTPS where used.

Test major OSs within authorized scope. If using a **transition mode** for older clients, document its security impact and hardware-retirement plan instead of leaving weak modes open indefinitely.

### Step 5 — Enforce L2, L3, and application policies

Apply:

- Guest → CORP/MGMT/IoT/OT/STORAGE: default deny except explicit exceptions.
- Guest → Internet: allow per egress policy, block unsolicited ingress.
- Guest ↔ Guest: isolate as required; test cross-AP and wired peers.
- DHCP/DNS/RA/ND/portal: allow exact required flows.
- IPv6: enforce on par with IPv4; never skip firewalls/guards.
- WLAN administration: permitted only from approved admin zones/identities.

### Step 6 — Lab testing before expansion

Run **allow and deny** checks across two guest test devices, multiple APs, various OSs, and both IPv4/IPv6. Verify routing, DHCP, DNS, portal flows, and firewall logs. Never treat a single ping as proof of the full policy.

### Step 7 — Operational monitoring and rollback

Enable tracking for IP allocation, DNS reachability, portal completion rate, client counts, auth failures, bandwidth/airtime, false blocks, and controller/AP health. Prepare rollback procedures for SSIDs, VLAN mappings, firewall/portal rules, and software upgrades.

### Step 8 — Periodic review

Revoke expired vouchers, audit printer/portal exceptions, confirm new sites match standard policy, update valid AP lists, and prune ownerless rules. Re-run the test matrix whenever WAN, DNS, controllers, or security appliances change.

## 12. Authorized lab testing of a guest network

**Recommended setup:** two test clients A/B; one or two lab APs; guest zone plus isolated endpoints representing CORP/MGMT (holding no production data); a logging gateway/firewall. All sources, targets, and tests must remain strictly within systems you are authorized to manage.

### 12.1. Verification matrix

| Case | Source → destination | Expected outcome |
| --- | --- | --- |
| Obtain IPv4 | Guest A → guest DHCP | Receives IP from right pool, gateway, DNS |
| Internet resolution | Guest A → guest DNS | Resolves valid public names |
| Internet connectivity | Guest A → approved public endpoint | Connects per policy with valid TLS |
| Pre-login portal | Unauthenticated Guest A → portal | Only bootstrap destinations reachable |
| Post-login portal | Authenticated Guest A → Internet | Access granted within allotted time/session |
| Internal isolation | Guest A → CORP lab | **Denied** |
| Admin blocked | Guest A → MGMT lab | **Denied** |
| Same AP | Guest A → Guest B on same AP | Blocked if guest isolation enabled |
| Cross AP | Guest A → Guest B on another AP | Blocked if policy requires full guest isolation |
| Wired peer | Guest A → wired endpoint in same guest VLAN | Blocked if policy mandates peer isolation |
| Roaming | Guest A switches AP | Retains policy and right zone |
| IPv6 | Guest A → CORP/MGMT over IPv6 | **Denied** |
| Rogue DHCP/RA | Controlled test generator | Detected/blocked by deployed guards |
| Quota/timeout | Lab voucher/limit | Expires and renews per documented behavior |

**Never run deauthentication floods, brute force, broad scans, or evil twins against third-party networks** to verify a guest policy. Deep RF/offensive testing requires an isolated lab, formal approval, and a dedicated test plan.

### 12.2. Inspecting client IP and route configuration

On Windows (read-only):

~~~powershell
# View SSID/adapter info, DHCP, DNS, gateway.
netsh wlan show interfaces
ipconfig /all

# View IPv4/IPv6 routing tables.
route print

# Query DNS via configured resolver.
nslookup example.com
~~~

On Linux (read-only; some commands depend on NetworkManager/systemd-resolved):

~~~bash
# View currently connected Wi-Fi network name (if using NetworkManager).
nmcli -t -f ACTIVE,SSID dev wifi

# View IPv4, IPv6, and routes.
ip -4 addr show
ip -4 route
ip -6 addr show
ip -6 route

# Check resolver config if systemd-resolved is active.
resolvectl status
~~~

These commands show only the **local configuration seen by the client**; they do not prove the firewall enforced rules properly. Verifying denies requires **designated lab endpoints** and observing enforcement logs at the gateway, AP/controller, or target host.

### 12.3. Checking application flows

~~~bash
# Verify HTTPS to an approved public test page.
curl -I --max-time 10 https://example.com/

# Test lab portal hostname with configured DNS.
# URL is illustrative; must point to a real lab portal.
curl -I --max-time 10 https://portal.lab.test/
~~~

If TLS errors occur, **never pass options that bypass certificate validation** just to make the test “pass.” Fix the portal hostname, certificate, and trust chain per design.

A connection timeout **does not conclusively prove a firewall blocked it**: the target might be offline or missing a route. Confirm the lab target is listening, reachable from an allowed source, and generates a **deny log** or policy match at the enforcement point. Conversely, a working HTTP response from the Internet does not prove guests cannot reach CORP.

### 12.4. Pre/post captive-portal testing

Use only **test accounts/vouchers**:

1. Connect to the SSID with a client not yet authorized by the portal.
2. Record IP, DNS, default route, Wi-Fi encryption type, and IPv6 state.
3. Confirm DNS/portal bootstrap works; verify an Internet target outside the walled garden is still blocked.
4. Complete authentication/terms acceptance per policy.
5. Verify Internet works while CORP/MGMT remain denied.
6. Test logout/voucher expiration, roaming, and reconnect to verify proper privilege revocation.

**Portal state enabling Internet access must never weaken segmentation.** If “logging in” drops the client onto an unintended internal VLAN, that is a critical misconfiguration even though Internet works smoothly.

## 13. Guest network monitoring and privacy

### 13.1. Technical metrics to watch

| Data | Purpose | Caution point |
| --- | --- | --- |
| Connected clients per AP/SSID/site | Spot overloads and demand trends | MACs randomize; do not equate directly to unique humans |
| Auth/association failures | Diagnose Wi-Fi join issues | Do not attribute every error to attacks |
| DHCP pool and lease failures | Spot IP exhaustion or relay bugs | Active leases do not strictly equal currently online devices |
| DNS success/latency | Check post-connect experience | Encrypted DNS can reduce visibility |
| Portal completions/expiries/errors | Spot false blocking, voucher/SSO bugs | Collect only strictly needed identifying data |
| Guest → CORP/MGMT denies | Verify segmentation and spot anomalies | Denies can stem from app discovery/old configs, not always attacks |
| AP airtime, channel utilization, retries | Analyze RF health | Healthy WAN does not guarantee healthy RF |
| Gateway CPU/sessions/throughput | Detect firewall/NAT bottlenecks | Compare against baselines and deployment events |
| Rogue AP observations | Flag unusual AP names/signals | Matching SSIDs do not prove malice |
| Policy/credential changes | Audit lifecycle and drift | Protect logs; restrict modification rights |

### 13.2. Responsible log usage

Never log **Wi-Fi passwords, portal tokens, Authorization headers, or sensitive payloads**. Fields like MAC addresses, IPs, connection timestamps, vouchers, or sponsor accounts can relate to individuals; restrict access, define purpose, bound retention, and enforce data-protection policies.

Synthetic log sample:

~~~text
timestamp=2026-11-28T11:00:00Z
site=lab-site-01 ssid=Guest-Lab
client_id=anon-guest-003
src_zone=GUEST dst_zone=MGMT
src_ip=192.0.2.110 dst_ip=203.0.113.10
protocol=tcp dst_port=443
action=DENY policy=guest-to-management-deny
~~~

This log proves **one enforcement block** at a control point. It **does not prove** the client is attacking: it could be a device-discovery app, stale bookmark, or authorized test. Correlate time, asset, rule, repetition, and operational context.

### 13.3. Monitoring unauthorized Wi-Fi devices

When WIDS/WIPS or the WLAN controller flags a rogue AP/SSID:

- Distinguish **neighboring APs** from APs plugged improperly into your corporate LAN.
- Check BSSIDs, signal, location, inventory, and switch uplinks if available.
- Never jump from matching SSID names to malicious intent.
- Any response must be approved; active RF countermeasures face technical and legal limits.
- Never run jamming or mass deauthentication outside an isolated lab and authorized scope.

## 14. Guest network troubleshooting

~~~mermaid
flowchart TD
    A[Guest has no Internet] --> B{Connected with valid Wi-Fi security?}
    B -->|No| C[Check SSID, password, OWE/WPA, PMF, RF]
    B -->|Yes| D{Client got right IP, DNS, gateway?}
    D -->|No| E[Check VLAN mapping, DHCP, relay, snooping, RA]
    D -->|Yes| F{Portal/admission completed?}
    F -->|No| G[Check portal HTTPS, walled garden, voucher, DNS]
    F -->|Yes| H{Routes, firewall, NAT, WAN, and DNS right?}
    H -->|No| I[Check IPv4/IPv6, deny logs, routing paths]
    H -->|Yes| J[Check TLS, applications, bandwidth, and upstream]
~~~

### 14.1. SSID visible yet unable to connect

**Causes:** wrong WPA2/WPA3 password, SAE/OWE/PMF incompatibility, client-count limits, overloaded AP, or poor RF. Never switch the whole network to Open just to dodge compatibility issues; identify the client and security profile first.

### 14.2. Wi-Fi connected yet no IPv4

**Causes:** guest SSID mapped to wrong VLAN on AP/switch, exhausted DHCP scope, broken relay, or DHCP snooping dropping valid replies. Check lease status/expiry, real DHCP server, and controller/gateway logs; avoid running commands that drop your own IP on a remotely managed host without recovery access.

### 14.3. Has IP yet portal fails to load

**Causes:** portal DNS fails to resolve; walled garden blocks needed assets/certificate validation; client lacks portal discovery support; portal is down; or user visited HTTPS and the gateway attempted invalid redirection.

**Resolution:** verify portal hostname/certificate, portal session state, DNS/gateway, and client-supported discovery. Never tell users to disable TLS checks to log in.

### 14.4. Portal completed yet Internet stays down

**Causes:** post-auth policy failed to apply, wrong NAT or WAN route, blocked DNS, misordered firewall rules, or quota exceeded. Compare IPv4 vs. IPv6 and trace whether origin requests traverse the expected firewall/WAF.

### 14.5. Guests still reach internal devices

This is a **high-priority segmentation incident**. Inspect guest-to-VLAN mappings, route/VRF leaks, NAT, overly broad allows, legacy exceptions, IPv6, split-tunnel/VPNs, and guest → internal paths through dual-homed intermediaries. Remediate at authorized enforcement points under change control—never just rename the SSID.

### 14.6. Guests see or reach other guests

Inspect same-AP client isolation, **cross-AP isolation**, L2 switch bridging, multicast/discovery traffic, and paths looping through routers or wired ports. Distinguish “seeing device names” via discovery from “connecting to services”: evaluate both against policy.

### 14.7. Very slow during crowded events

Compare **airtime/channel utilization, retries, clients/AP, RSSI/SNR**, WAN throughput, gateway CPU/sessions, DNS latency, and portal errors. Upgrade Internet bandwidth only if WAN is the bottleneck; if RF is saturated, tune APs, channels, power, and client distribution.

## 15. Design case study

**Context:** a two-story office has one WLAN controller, four APs, and a gateway firewall. Staff use zone CORP; AP/controller admin sits in MGMT. Office visitors need Internet, video calls, and occasional casting to a managed lobby/meeting-room display. The organization wants guest-to-guest isolation, a captive portal, and dual-stack IPv4/IPv6.

A technician's initial draft:

~~~text
SSID: Office-Guest
VLAN: 30, but shares gateway/router with CORP
Firewall: ALLOW GUEST -> ANY
Isolation: enabled on two floor-1 APs, disabled on floor 2
Portal: open HTTP, asks for personal email password
DNS: uses employees' internal resolver
IPv6: no rules; only blocks CORP IPv4
Device sharing: opens full CORP so guests can see meeting displays
~~~

### 15.1. Issue assessment

| Flaw | Risk | Design fix |
| --- | --- | --- |
| GUEST → ANY rule | Guests can enter CORP/MGMT and other zones | Explicit allow/deny matrix blocking internal prior to Internet egress |
| Inconsistent per-AP isolation | Same SSID gives different peer access by floor | Site-wide isolation policy; test cross-AP and wired peers |
| HTTP portal asking for email password | Exposes sensitive data, easy to spoof | HTTPS portal, proper voucher/auth, data minimization |
| Shared DNS with CORP | Risks leaking internal domains and wrong policy | Dedicated/segmented guest resolver, controlled response zones |
| Missing IPv6 policy | Clients can enter internal IPv6 networks | Matching IPv6 firewall/RA/DHCPv6/ND policy |
| Opening CORP for casting | Massively over-privileged access | Shared guest service/gateway allowing only approved target and protocol |
| Shared gateway | Not inherently wrong, yet prone to overly wide routing/policies | Clear zones/interfaces/VRFs, anti-bypass checks, path audits |

### 15.2. Revised policy matrix

| Flow | Policy |
| --- | --- |
| Guest → Internet | Allow per egress policy, IPv4 NAT if used |
| Guest → guest DHCP/DNS/portal | Allow exact services |
| Guest → CORP/MGMT | Deny all connections lacking approved exceptions |
| Guest → other guest clients | Deny per L2/L3 isolation policy |
| Guest → public meeting-room display | Allow exact approved service via shared zone or appropriate proxy |
| Guest → display/AP management | Deny |
| Guest → CORP/MGMT over IPv6 | Deny matching IPv4 |
| Internet → Guest without active permitted session | Deny inbound per firewall policy |

### 15.3. Self-check questions

1. Why does naming an SSID “Guest” not prove users are isolated from CORP?
2. Does a separate VLAN block all guest-to-guest traffic inside that VLAN?
3. Even with AP isolation enabled on one AP, why must you test two devices on two different APs?
4. How does OWE differ from Open Wi-Fi, and why does OWE not authenticate hotspot ownership?
5. Does a captive portal paired with Open Wi-Fi encrypt wireless radio traffic?
6. Why must portal HTTPS/certificates follow standard TLS validation rather than instructing users to skip browser warnings?
7. If IPv4 blocks CORP yet IPv6 addresses are handed out, what must be checked?
8. Why might guests need DNS/DHCP before authenticating on the portal?
9. When a guest runs their own corporate VPN, why must the guest firewall still block internal paths?
10. If a guest cannot open websites, how do you distinguish DHCP, DNS, portal, WAN, and firewall issues?
11. Why are portal logs holding MAC and timestamp insufficient to prove a person's identity?
12. Why can a packed conference room feel sluggish over Wi-Fi even when WAN bandwidth remains free?

**Hints:** (1) Requires mapping to zones and active rules. (2) No; needs L2/client isolation and wired-peer protection. (3) Cross-AP may traverse bridges/controllers differently. (4) OWE encrypts the link without authenticating the AP owner. (5) No. (6) TLS needs valid domains and certificates, never portal MITM. (7) IPv6 paths/RA/DHCPv6 and dual-stack firewalling. (8) They are bootstrap services. (9) Personal tunnels do not authorize local CORP entry. (10) Inspect layer by layer and check logs, not just ping. (11) MACs can randomize or be spoofed. (12) RF airtime and contention can saturate before the WAN.

## 16. Guest network acceptance checklist

| Item | Acceptance question | Proper evidence |
| --- | --- | --- |
| Segmentation | Do guests lack paths to CORP/MGMT? | Deny tests and logs from exact source |
| Mapping | Do all APs/sites assign the SSID to the right zone? | Controller config, DHCP scopes, and routes |
| Client isolation | Are same-AP, cross-AP, and wired peers handled properly? | L2/L3 test matrix |
| Wi-Fi security | Do OWE/WPA2/WPA3/PMF match clients and policy? | Profile configs, client testing |
| Portal | Do HTTPS, vouchers/sessions, and walled garden work? | Pre/post-auth and expiry tests |
| DHCP/DNS | Do guests get valid IP/gateway/DNS without leaking internal DNS? | Client config, queries, DHCP/DNS logs |
| IPv6 | Are IPv6 bypasses absent? | IPv6 route/deny tests, RA/ND checks |
| Performance | Do airtime, WAN, DNS, and gateway have headroom? | Baselines and peak monitoring |
| Monitoring | Are rule, DHCP, portal, and rogue AP logs active? | Dashboards and alerts with owners |
| Privacy | Are logs/vouchers minimized with clear retention and access control? | Policy and actual audits |
| Resilience | How are AP/controller/portal/DNS outages handled? | Runbooks and recovery drills |
| Change management | Are rollback and exception reviews defined? | Tickets, test results, and audit schedule |

**Acceptance must rely on observed behavior**, not merely screenshots showing “Enabled.” Always test **permitted paths** (Internet, DNS, portal) alongside **prohibited paths** (CORP, MGMT, guest peers).

## 17. Summary

A **guest network** serves devices carrying lower trust than enterprise hardware. Staying secure requires consistent design across **Wi-Fi security**, **SSID-to-zone mapping**, **client isolation**, **firewalls/ACLs**, **DHCP/DNS/IPv6**, **captive portals**, and **monitoring plus revocation**.

Key points to remember:

- **SSID names are not segmentation policies**; force traffic through true control points.
- **Client isolation** and **L3/L4 firewalls** complement rather than replace each other.
- **Captive portals** do not encrypt the radio link; Open/OWE/WPA2/WPA3 offer distinct protection models.
- **IPv6, DNS, DHCP, the management plane, and shared services** belong in the threat model to avoid bypasses or accidental outages.
- **Bandwidth, airtime, session, and lease limits** protect guest usability without starving critical resources.
- Design reliability must be proven via **allow/deny tests, logs, roaming checks, and periodic change reviews**.

Within **SECURITY_NETWORK_SECURITY**, guest networking embodies defense in depth: separating zones, granting least privilege, protecting connections, monitoring anomalies, and operating resiliently. Whenever internal access is truly required, build an authenticated, purpose-bounded architecture rather than widening permissions for the entire guest zone.

### References

- **NIST SP 800-153 — Guidelines for Securing Wireless Local Area Networks (WLANs):** WLAN architecture and security governance.
- **Wi-Fi Alliance — WPA3 and Wi-Fi CERTIFIED Enhanced Open:** WPA3 and OWE security characteristics.
- **IEEE 802.11 / 802.11w:** Wi-Fi access mechanisms and management-frame protection in applicable profiles.
- **RFC 8908 — Captive Portal API:** structured captive portal status API.
- **RFC 8910 — Captive-Portal Identification in DHCP and Router Advertisements:** advertising portal details to clients.
- **RFC 2131 — Dynamic Host Configuration Protocol:** DHCPv4 allocation and lease lifecycles.
- **RFC 4861 / RFC 4862 — IPv6 Neighbor Discovery / Stateless Address Autoconfiguration:** RA, ND, and SLAAC.
- **RFC 5737 / RFC 3849 — Documentation Address Prefixes:** IPv4/IPv6 ranges reserved for docs and labs.
