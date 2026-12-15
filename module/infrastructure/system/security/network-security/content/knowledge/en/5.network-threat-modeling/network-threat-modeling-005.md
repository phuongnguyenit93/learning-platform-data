# Spoofing on the Network: Identifying Impersonation and Threat Modeling

**Spoofing** is the act of making identifying information in a packet, message, or access point appear to belong to another entity. In computer networks, an attacker may spoof IP addresses, MAC addresses, ARP mappings, DNS responses, DHCP information, IPv6 Neighbor Discovery messages, or Wi-Fi network identities. Objectives may include traffic redirection, bypassing weak trust policies, hiding the origin, causing disruption, or enabling a **man-in-the-middle (MITM)** position.

In the **SECURITY_NETWORK_SECURITY** module, understanding spoofing helps design layered defenses: network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS and Wi-Fi protection, and cloud infrastructure safeguards. This lesson places spoofing forms into the **threat modeling** workflow to answer three questions: *what can be spoofed, where can spoofing occur, and how should the system verify identity?*

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **packet-asserted addresses/labels** from **authenticated identities**.
2. Explain preconditions and consequences of IP spoofing, MAC spoofing, ARP spoofing, DNS spoofing, DHCP spoofing, IPv6 Neighbor Discovery/Router Advertisement spoofing, and Wi-Fi evil twins.
3. Model spoofing using **STRIDE** and identify **trust boundaries**.
4. Interpret indicators from ARP tables, DNS, packets, and network logs to form investigative hypotheses.
5. Select network-layer defenses, recognize their limitations, and evaluate residual risk.

## 2. Core Concept: Asserting Identity vs. Authenticating Identity

A machine can transmit an IPv4 packet with any **Source Address** field if the host or network allows crafting such packets. However, **the source address written in a header does not prove who sent the packet**. Similarly, a MAC address or Wi-Fi SSID name is a value that can be copied or altered; matching these values alone is usually insufficient to authenticate an entity.

Consider three information tiers:

| Tier | Examples | Trust considerations |
|---|---|---|
| **Self-asserted info** | Source IP, source MAC, SSID name, DNS response | Can be altered, forged, or sent by an incorrect source system. |
| **Infrastructure-bound info** | Switch port, VLAN, IP–MAC bindings from DHCP snooping, cloud network interface | More trustworthy when infrastructure is configured and controlled properly; still account for legitimate changes and misconfiguration. |
| **Cryptographically authenticated identity** | Verified TLS certificate, EAP-TLS authentication, verified IPsec/mTLS peer | Can assure the entity possesses a key matching an identity accepted by trust policy; still depends on config, keys, and trust chains. |

**Spoofing does not automatically equal MITM.** Spoofing describes forging identity information/objects. MITM is an intermediary position able to observe or interfere with traffic. Spoofing can be used to establish MITM, yet many cases only cause denial of service (DoS), wrong name resolution, or noisy logs. Conversely, a legitimately configured intermediary device is not necessarily an attack.

**Scope of control determines spoofing feasibility.** An actor in the same broadcast domain generally has more opportunity to affect ARP/DHCP than someone only able to send traffic from the Internet. Source IP spoofing on the Internet may still be constrained by ISP or border router anti-spoofing checks. These conditions must be stated clearly during modeling.

## 3. Common Forms of Spoofing

### 3.1. IP Source Spoofing — Forging the Source IP Address

**Location:** Network layer (OSI Layer 3), in the IPv4 or IPv6 header.

A packet may claim a source IP different from the IP of the device that actually generated it. This can misattribute sources in logs, hinder investigations, or assist certain resource-exhaustion and reflection/amplification attacks when protocols permit.

Conceptual example: a firewall receives a UDP packet claiming **192.0.2.10** as its source, even though the packet originated from an unauthorized network. If policy relies solely on the source address field without checking the ingress point, the firewall can make the wrong decision.

**Important limitation:** Forging the source address alone is usually insufficient to complete a normal TCP connection, because handshake replies go to the spoofed address. Having visibility into the return path, controlling routes, or attacking from on-path changes the threat model; one cannot conclude all TCP connections are easily impersonated simply because IP headers can be modified.

**Defenses:** ingress/egress filtering per **BCP 38** principles; validating legal source addresses on interfaces; **uRPF** where compatible with routing architecture; never using source IP as sole authentication evidence. Monitoring systems should distinguish packet-declared addresses from port/path-derived sources.

### 3.2. MAC Spoofing — Forging Physical Addresses

**Location:** Data Link layer (Layer 2), such as the source MAC address in an Ethernet frame.

A device can use another device's MAC or an arbitrary MAC it sets itself. This can bypass controls **relying solely on MAC allowlists**, cause MAC learning table conflicts, or obscure the real source within a local network.

Unlike source IP which crosses multiple hops, **a MAC in an Ethernet frame primarily has significance on the current link**: routers build new frames with corresponding MACs at each next hop. Thus, a MAC seen by a monitoring device is not necessarily the MAC of a remote endpoint.

**Defenses:** **IEEE 802.1X** network access authentication (preferring certificate-based setups like EAP-TLS where appropriate), switch port limits, device management, and monitoring MAC churn. A **MAC allowlist** should only serve as an auxiliary control, not strong authentication evidence.

### 3.3. ARP Spoofing / ARP Poisoning — Forging IPv4–MAC Mappings

**Location:** ARP within the IPv4 local link domain.

ARP resolves the MAC corresponding to an IPv4 address on the local link. When a machine accepts forged ARP information, it may update its neighbor table to map **the gateway's IP** to **another device's MAC**. Traffic may then be misrouted, disrupted, or routed through an unintended intermediary.

~~~text
Normal state:
Host A ── ARP: Gateway 192.0.2.1 → MAC-GW ──> Gateway

Poisoned state:
Host A ── ARP: Gateway 192.0.2.1 → MAC-X  ──> Device X
                                               │
                                               └── May intercept, forward,
                                                   or disrupt traffic
~~~

Examples use the **192.0.2.0/24** documentation range. The description does not imply every network accepts arbitrary ARP updates: OS settings, switches, ARP controls, and VLAN architecture directly shape outcomes.

**Typical precondition:** an actor capable of sending messages on **the relevant shared link domain**, or holding privileges on network gear at that point. A remote attacker across a standard router generally cannot send arbitrary ARP traffic into a LAN.

**Defenses:** enable **DHCP snooping** to build a trusted IP–MAC–port binding base where supported; enforce **Dynamic ARP Inspection (DAI)**; selectively apply static ARP entries where appropriate; isolate VLANs/guest Wi-Fi and monitor unusual ARP changes. DAI requires accurate trusted/untrusted port settings and handling of static-IP hosts by design, or it can break legitimate connectivity.

### 3.4. DNS Spoofing — Forging Name Resolution Information

**Location:** Domain Name System (DNS), where domain names map to records such as A/AAAA/CNAME.

Traffic can be steered to the wrong address if a device receives a forged DNS reply, if cached records are poisoned, or if the host is switched to a resolver controlled by an untrusted actor. Consequences include visiting fake websites, API redirection, or system outages.

**DNS spoofing, DNS cache poisoning, and domain impersonation are not identical.** DNS spoofing refers to falsified DNS information; cache poisoning is a method of corrupting a resolver's cache; domain impersonation may simply involve registering a lookalike domain even when that domain's DNS works normally.

**Function-aligned defenses:**

- **DNSSEC:** when a zone is signed, the trust chain is established, and the resolver **actually validates signatures**, it helps detect tampered DNS data within its scope. DNSSEC does not encrypt queries, does not sign every domain, and does not protect users who intentionally visit a malicious domain with valid records.
- **DoT/DoH:** encrypts and protects client–resolver connections when properly authenticated; they do not guarantee resolver answers are honest if the resolver itself is untrusted.
- **TLS/HTTPS with certificate checks:** helps authenticate the application server even when name resolution is wrong. Certificate warnings are investigation signals; never instruct users to click past warnings.
- **Resolver governance:** restrict unauthorized DNS changes, monitor critical records, and control DHCP/VPN settings delivering DNS servers to clients.

### 3.5. Rogue DHCP — Impersonating a Network Configuration Server

**Location:** DHCP on a local network.

An unapproved DHCP server can hand clients **an unintended IP, default gateway, or DNS resolver**. Endpoints may adopt the wrong default gateway or send DNS queries to an untrusted server, enabling redirection or traffic disruption.

**Defenses:** DHCP snooping on switches with authorized DHCP server ports; 802.1X and port security; lease log monitoring and detection of unexpected multiple DHCP servers. Distinguish authorized primary/redundant servers from unknown servers before declaring an incident.

### 3.6. IPv6 Neighbor Discovery and Router Advertisement Spoofing

**Location:** IPv6 uses **ICMPv6 Neighbor Discovery (ND)** instead of ARP; Router Advertisements (RA) inform hosts of routers and network parameters.

In environments lacking appropriate safeguards, forged **Neighbor Advertisement** messages can corrupt IPv6–MAC mappings. Forged **Router Advertisements** can cause hosts to adopt unintended routers or prefixes, altering paths or network configurations.

**Defenses:** **RA Guard** on supported and properly configured switches; ND inspection per platform capability; L2 segmentation and matching IPv6 policies. RA Guard has implementation limitations, notably around IPv6 extension headers and packet variants: verify against hardware/firmware versions. ICMPv6 packets supporting ND and Path MTU Discovery are essential to IPv6; indiscriminately blocking all ICMPv6 breaks networking.

### 3.7. Wi-Fi Evil Twin — Impersonating a Wireless Network

**Location:** Identifying and connecting to wireless access points.

An unauthorized access point can broadcast **an SSID matching a legitimate network**, causing users to misidentify it. Merely seeing the same SSID **does not** prove an AP belongs to the organization. In weak configurations, attackers can lure users into connecting and then observe/redirect traffic or present a fake captive portal.

**Defenses:** enterprise Wi-Fi authentication via **802.1X/EAP-TLS**, properly configuring and **validating authentication server certificates**; managing network profiles; tracking APs/BSSIDs from wireless management systems; WIDS/WIPS where appropriate. **Protected Management Frames (PMF)** protect certain management frames within a Wi-Fi session, yet do not by themselves authenticate that an SSID/AP is the legitimate enterprise access point.

## 4. Connecting Spoofing to STRIDE and Trust Boundaries

**STRIDE** classifies threats into **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege**. Spoofing is one category in STRIDE, though an attack starting from spoofing can lead to other categories:

| Behavior | Related STRIDE categories | Illustrative consequence |
|---|---|---|
| Device impersonates gateway via ARP | **S** (Spoofing), potentially leading to **T/I/D** | Traffic redirected, modified, exposed, or disrupted. |
| Forged DNS response | **S**, potentially leading to **T/I** | Client connects to unexpected address; risk depends on app-layer auth. |
| Rogue DHCP assigns wrong default gateway | **S**, potentially leading to **D/I** | Host receives wrong config, loses connectivity, or routes via another point. |
| Spoofed source IP in logs | **S**, hindering accountability **R** | Cannot identify real actor if relying solely on asserted IP. |
| Evil twin prompts fake authentication | **S**, potentially leading to **I/E** | Credentials leaked, potentially causing unauthorized access if abused. |

Other STRIDE letters are only **potential consequences**, not guaranteed in every spoofing case. For instance, forged ARP without packet-forwarding capability typically causes disruption rather than full MITM.

### Example Architecture to Protect

Consider an enterprise system where employees use Wi-Fi to access internal apps and cloud-hosted services:

~~~text
                  [Employee device]
                          │
       Boundary 1: Wi-Fi auth / device authorization
                          │
                    [Access Point]
                          │
               [Switch / Internal VLAN]
                    │            │
     [Internal DHCP & DNS]    [Gateway / Firewall]
                                    │
                  Boundary 2: internal network ↔ Internet
                                    │
                         [Internet / VPN tunnel]
                                    │
                  Boundary 3: VPN & cloud auth
                                    │
                      [VPC/VNet + API workload]
~~~

In this diagram, spoofing must be examined across multiple boundaries:

- **Boundary 1:** who is allowed to join the Wi-Fi/VLAN; can a device spoof a MAC or SSID?
- **Inside the VLAN:** which devices can send ARP, DHCP, Neighbor Discovery, or RA; do hosts trust messages from uncontrolled sources?
- **Boundary 2:** do routers/firewalls drop invalid source addresses inbound/outbound; do firewalls rely too heavily on IP addresses?
- **Boundary 3:** do VPN connections, device accounts, and cloud APIs cryptographically authenticate identities; are cloud private IPs mistakenly treated as sufficient for authorization?

In the cloud, anti-spoofing enforcement by virtual NICs, gateways, hypervisors, and network policies varies by provider, service type, and configuration. Do not assume physical switch VLAN/DAI controls apply identically to every VPC/VNet.

## 5. Threat Modeling Workflow for Spoofing

A repeatable process:

1. **Identify assets:** login accounts/sessions, customer info, management traffic, internal DNS, gateways, cloud workloads, service availability.
2. **Map data flows:** from client through AP/switch/router/VPN/DNS to backend; specify L2/L3/L7 protocols and who has config write privileges.
3. **Mark trust boundaries:** broadcast domains, guest/internal networks, Internet perimeter, VPN tunnels, cloud zones, service accounts.
4. **State actors and capabilities:** unauthenticated Wi-Fi guest, compromised internal host, partner with limited VPN, Internet source, misconfigured admin. Do not merge all actors into an "omnipotent" attacker.
5. **List spoofing vectors and preconditions:** which messages can be forged; do receivers rely on self-asserted fields or authenticated evidence; does spoofing actually cross this boundary?
6. **Estimate likelihood/impact, pick controls, and verify:** prioritize by blast radius and protected data; measure detection, prevention, and recovery.

A brief record template per threat:

~~~text
ID: SP-01
Asset: Connectivity to internal API and session data
Actor: Rogue device connected to the same VLAN as employee machines
Entry point: ARP messages inside the VLAN
Assumptions/conditions: Host trusts received ARP mappings; switch lacks DAI
Scenario: Host accepts gateway-IP → MAC mapping not belonging to gateway
Consequence: Redirection/disruption; data exposure risk depending on TLS and path
Controls: 802.1X, VLAN, DHCP snooping + DAI, server-authenticating TLS
Detection: Unusual gateway IP–MAC changes, switch logs, verification capture
Residual risk: DAI misconfiguration, compromised legitimate host, lack of centralized logs
~~~

### Example Prioritization Table

Ratings in the table are **qualitative examples** for a hypothetical office network, not measurements of a real system:

| ID | Scenario and assumptions | Likelihood | Impact | Initial priority |
|---|---|---|---|---|
| SP-01 | ARP poisoning in employee VLAN without DAI | Medium | High: internal connection redirection | **High** |
| SP-02 | Wi-Fi evil twin when clients enforce EAP-TLS and validate server certificates | Lower | High if user auth fails | **Medium** |
| SP-03 | Forged source IP from Internet targeting reflectable UDP service, perimeter lacks source filtering | Medium | High: impacts availability and third parties | **High** |
| SP-04 | Forged DNS response to client enforcing valid TLS and resolver with DNSSEC validation on signed zone | Lower | Medium, depending on service type | **Low–medium** |

Priorities shift if the organization uses different VLANs, faces insider threats, handles more sensitive data, has slower detection, or has compensating controls. Document scoring criteria and risk owners.

## 6. Observation and Detection: Seek Evidence, Avoid Speculation

### Signals by Network Layer

| Layer / log source | Signals to correlate | Signal limitations |
|---|---|---|
| **Switch CAM/MAC table** | MAC appearing unusually across multiple ports, frequent port moves | Device mobility, link aggregation, and virtual machines can also cause valid changes. |
| **ARP table / ARP capture** | Gateway IP mapped to a new MAC not belonging to managed gear; unusual ARP replies | Gateway HA/failover, NIC swaps, and router replacement validly change MACs. |
| **DHCP snooping/lease logs** | Unapproved DHCP server or gateway/DNS options | Redundant DHCP servers or migrations are normal cases requiring config cross-checks. |
| **IPv6 ND/RA** | Router Advertisements from unauthorized ports or unplanned router/prefix changes | Router/switch state transitions and maintenance can occur legitimately. |
| **DNS logs** | A/AAAA records differing from standard resolver; client resolver changed | CDNs, load balancing, split-horizon DNS, and TTLs cause valid differences. |
| **IDS/IPS and flow logs** | Source IP inconsistent with expected subnet/ingress port, asymmetric path traffic | NAT, VPN, proxies, and asymmetric routing must be factored into the model. |
| **Wi-Fi controller/WIDS** | Duplicate SSID from unknown BSSID, invalid server certificate | New APs, legitimate repeaters, or nearby unrelated networks sharing names must be checked. |

**Investigative principle:** a single signal rarely proves spoofing. Correlate timestamps, VLAN/interface, DHCP leases, MAC-to-port, IP addresses, resolvers, authentication logs, accounts, and infrastructure change state.

### Safe Observation Commands on Authorized Systems

These commands are read-only for **inspecting configuration, neighbors, or DNS**; output depends on OS, privileges, and cache state.

On **Linux**:

~~~bash
ip -br addr                   # Active addresses and interfaces
ip route                      # IPv4 routes, including default gateway
ip neigh show                 # Current ARP/ND neighbor table
resolvectl status             # Per-link resolvers, if using systemd-resolved
~~~

On **Windows (Command Prompt or PowerShell)**:

~~~text
ipconfig /all                 # Addresses, gateway, DHCP, and DNS servers
arp -a                        # Cached IPv4–MAC mapping table
route print                   # Routing table
nslookup example.com          # DNS answer from selected resolver
~~~

On systems with **dig**, compare default resolver output with an organization-approved resolver:

~~~bash
dig example.com A
dig example.com AAAA
~~~

IP differences **do not prove** DNS spoofing; consider CDNs, TTLs, internal DNS, and query location. The DNSSEC **AD** flag is only meaningful when you understand how the resolver validates data and how the client–resolver link is protected; never assume an AD flag means every component on the path is trustworthy.

### Useful Wireshark Filters

~~~text
arp                              # ARP messages
arp.opcode == 2                  # ARP replies
bootp                            # DHCPv4 in many Wireshark versions
icmpv6.type == 134               # IPv6 Router Advertisements
icmpv6.type == 136               # IPv6 Neighbor Advertisements
dns.flags.response == 1          # DNS response messages
ip.src == 192.0.2.10             # Example IPv4 packet claiming a source address
~~~

Most filters merely **select packets to inspect** without directly proving spoofing. An investigation still needs valid MAC addresses, network diagrams, VLANs, IP–MAC–switch-port mappings, and change logs. Without capture authorization, use approved sample PCAPs.

## 7. Designing Defense in Depth

No single mechanism blocks every spoofing type. A sound defense architecture combines **entry controls**, **network info verification**, and **application-level entity authentication**.

| Defense layer | Safeguards | What it prevents or limits | Deployment checks |
|---|---|---|---|
| LAN/Wi-Fi access | 802.1X with EAP-TLS, client profile management, VLAN/SSID segmentation | Harder for rogue devices to join trusted zones just by changing MAC or SSID | Verify certs, device lifecycle, VLANs, and guest isolation. |
| Local Ethernet/IPv4 | DHCP snooping, DAI, IP Source Guard (if supported) | Rogue DHCP, ARP poisoning, port IP/MAC binding mismatches | Set trusted ports properly, static IPs, failover, switch scope. |
| Local IPv6 | RA Guard, compatible ND inspection | Forged RA/ND on the same link network | Extension header handling, valid hosts, essential ICMPv6. |
| Router/Internet edge | Ingress/egress filtering, appropriate uRPF | Inbound/outbound packets with invalid source addresses at perimeter | Asymmetric routing, multi-homing, tunnels, backup routes. |
| DNS | Managed resolvers, DNSSEC validation, DNS monitoring, appropriate DoT/DoH | DNS drift, unauthorized resolvers, forged data in signed zones | DNSSEC trust chain and client config; DNS encryption does not replace answer validation. |
| Transport/application | TLS/mTLS, IPsec or VPN with peer auth, identity-based authorization | Endpoint impersonation or reading/tampering even if traffic is redirected | Cert/name checks, keys, revocation, authorization, internal DNS. |
| Detection and response | IDS/IPS, SIEM, flow logs, Wi-Fi controller, switch logs | Detect anomalies, contain impact, preserve evidence | Time sync, log coverage, false positives, recovery drills. |

**Network segmentation shrinks blast radius** but does not authenticate devices within the same VLAN. **IP/port firewalls** need pairing with identity-based policies when protecting critical resources. **VPNs encrypt tunnels** when properly configured, yet do not prove every host/account inside the tunnel is safe; target access controls remain required.

In cloud or hybrid environments, inspect firewalls/security groups, route tables, private networks, private DNS configs, workload permissions, and platform anti-IP/MAC-spoofing features together. If an app authorizes requests solely because they originate from a private IP, an overly permissive workload still poses risk without any low-layer packet spoofing.

## 8. Hands-On Scenario: Detecting an Unusual Gateway Mapping

**Hypothetical context:** An employee machine has IP **192.0.2.20/24**, default gateway **192.0.2.1**. Network management confirms the legitimate gateway MAC is **02:11:22:33:44:55**; after a point in time, the employee machine observes:

~~~text
Gateway IP:    192.0.2.1
Previous MAC:  02:11:22:33:44:55
Current MAC:   02:AA:BB:CC:DD:EE
Symptoms:      Some connections slow or intermittent
~~~

This is an **investigation signal**, insufficient to conclude an attack. Follow this process:

1. **Verify reality:** check if the gateway underwent hardware replacement, HA failover, virtual MAC change, or maintenance around that time.
2. **Corroborate independently:** pull IP–MAC mappings from switches/routers or trusted management tools; identify the port/VLAN hosting the new MAC.
3. **Inspect evidence:** if authorized, check ARP and switch logs, time of MAC change, other affected hosts, presence of unknown DHCP servers, and DNS changes.
4. **Assess impact:** determine if traffic is dropping or merely rerouting, and whether there is evidence of redirection, TLS certificate changes, auth errors, or data loss.
5. **Contain within authorized scope:** isolate the suspect port/device per incident procedure; check DHCP snooping/DAI config; avoid blocking a valid gateway before confirming source.
6. **Recover and prevent recurrence:** verify accurate mapping, normal app connectivity, and add anomalous IP–MAC alerts plus switch logs.

If network admins confirm the new MAC belongs to a properly functioning standby gateway, the event is a **false positive**. If the new MAC belongs to an unauthorized device in the VLAN with matching anomalous ARP traffic and redirected flows, evidence supports an ARP spoofing hypothesis.

### Applied Questions

1. Why does ARP poisoning generally require an actor in the same link domain, whereas IP source spoofing can appear at the Internet perimeter?
2. Why is configuring a MAC allowlist alone insufficient to protect enterprise Wi-Fi?
3. What **different trust steps** do DNSSEC, DoT/DoH, and TLS each solve?
4. Why should a system using TLS properly still deploy DAI/RA Guard and monitor gateway redirection?
5. In the gateway MAC-change example, what information distinguishes **legitimate failover** from **ARP spoofing**?

## 9. Checklist for Applying to Real Architectures

When reviewing a network diagram, use these questions:

- **Access boundary:** How do devices and users authenticate? Is access granted solely for sharing an SSID/VLAN/MAC?
- **Data link layer:** Do switches enforce DHCP snooping/DAI or equivalent? Are IPv6 protocols protected equivalently?
- **IP layer:** Are source addresses filtered at network boundaries? Does multi-path routing invalidate uRPF assumptions?
- **DNS:** Where do clients receive resolvers? Are config changes controlled, DNSSEC validated where appropriate, and anomalous queries/records monitored?
- **Application layer:** Do TLS/mTLS/IPsec verify peer identity and manage keys properly? Does authorization depend solely on IP?
- **Monitoring:** Can switch, AP, DNS, firewall, VPN, and cloud logs be correlated by timestamp? Is there a process to distinguish true incidents from valid failover?
- **Response:** Who is authorized to isolate ports/SSIDs/workloads, collect evidence, restore gateways, and confirm service health?

This checklist turns a threat model from a list of attack names into **verifiable control requirements**, tying each risk to a concrete place in the architecture.

## 10. Key Takeaways

**Spoofing falsifies information a system uses to identify a source, destination, or network entity.** IP, MAC, ARP, DNS, DHCP, IPv6 ND/RA, and SSIDs each carry distinct trust points; spoofing feasibility depends on actor position and infrastructure controls.

When modeling with STRIDE, specify **assets**, **data paths**, **trust boundaries**, **preconditions**, **consequences**, and **identity verification methods**. Effective defense requires layers: device authentication, DHCP snooping/DAI and ND/RA protection, perimeter source IP filtering, DNSSEC/secure DNS, TLS/VPN with proper peer validation, network segmentation, and centralized monitoring. An apparently valid address or message is merely **data to be verified**, never proof of identity by itself.
