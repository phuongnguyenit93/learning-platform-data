# Rogue access point

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Wireless security  
> **Topic:** Identifying, assessing, and handling **rogue access points (rogue APs)** in wireless networks, distinguishing unauthorized broadcasting devices from spoofed access points (*evil twins*), and combining WIDS/WIPS, NAC, 802.1X, segmentation, firewalls, and security monitoring.

## Learning objectives

After this lesson, learners can:

1. Explain **rogue AP**, **evil twin**, **neighbor AP**, personal hotspot, and **unauthorized bridge**, avoiding treating every unknown SSID as an attack.
2. Distinguish **SSID, BSSID, ESS, radio/channel, association**, and security configuration attributes observable by monitoring systems.
3. Map risk paths: uncontrolled AP plugged into the LAN, SSID spoofing to attract clients, bridging between Wi-Fi and internal VLANs, and untrusted captive portals.
4. Understand detection based on **wireless telemetry, inventory, controllers, switches/NAC, DHCP, LLDP, firewalls, and endpoints**; separate signals from evidence.
5. Apply defenses such as **WPA3/WPA2-Enterprise, 802.1X/EAP-TLS, server certificate validation, PMF where appropriate, device management, and zero-trust access**.
6. Build a workflow for **severity classification, false positives, authorized containment, evidence preservation, and recovery**, without causing RF interference to other networks.
7. Write monitoring and lab-test rules within authorized scope using **simulated logs, lab-assigned APs, and passive observation**, without deploying rogue networks against real users.

## 1. What is a rogue access point?

An **access point (AP)** is hardware or software providing Wi-Fi connectivity to stations/clients, typically linking a WLAN to a wired network or other infrastructure. A **rogue access point** in security governance is an AP **unapproved by the organization** operating within range of or connected to organizational resources in violation of policy.

A rogue AP may be:

- A personal Wi-Fi router plugged into an enterprise LAN port by an employee for convenient Wi-Fi.
- A hotspot/soft AP enabled on a laptop or mobile device, creating an access path unassessed by governance policy.
- A misconfigured AP outside the controller/inventory system even if plugged into internal infrastructure.
- A device spoofing the enterprise network name to entice clients to connect.
- An AP deployed nearby by an external party, **if** evidence shows it actively spoofs or interferes with the organization's network.

**Rogue does not mean malicious.** An employee may plug in an AP out of convenience with no hostile intent, yet the device still opens an unmonitored access path. Conversely, an AP broadcasting near the office belonging to another business—even with a matching or similar SSID—is **not automatically** an internal rogue AP.

### Desired protection outcomes

A Wi-Fi device or AP is considered **organization-managed** only when it has an approved record, operational owner, security configuration, connectivity, and appropriate identity. The goal is not to eliminate all nearby radio signals, but to:

- Prevent unapproved APs from connecting directly to the **trusted LAN**.
- Stop user devices from automatically trusting a spoofed AP merely due to a familiar SSID.
- Detect **bridge, NAT, VPN, or routing** paths that break segmentation.
- Reduce credential/session exposure when users encounter spoofed networks.
- Gather sufficient evidence to act without misclassifying a neighbor's AP or a legitimate AP missing an inventory update.

## 2. Distinguishing rogue AP, evil twin, and similar situations

| Term | Characteristics | Is it an attack? | Verification question |
|---|---|---|---|
| **Authorized AP** | Managed in inventory/controller, right role and uplink | No; may still be misconfigured | Do serial, device identity, controller, and switchport match? |
| **Rogue AP on wired LAN** | Unapproved AP with a path into the corporate network | Policy/control violation; may be accidental or intentional | Which port/VLAN is the uplink on? |
| **Evil twin** | AP intentionally **impersonating a legitimate network** (e.g., SSID and surface traits) to attract clients | Usually a spoofing attack scenario | Is there impersonation behavior and evidence of impacted clients? |
| **Neighbor AP** | Another organization's or person's AP within RF range | Not inherently rogue | Does it touch internal infrastructure or spoof? |
| **Personal hotspot** | Phone/laptop creating its own Wi-Fi | Depends on policy and whether it bridges | Is it bridging to managed networks or forwarding traffic between two networks? |
| **Soft AP / ad-hoc** | Network-sharing or peer-to-peer feature on an endpoint | May be valid or policy violation | Is the endpoint managed and authorized? |
| **Misconfigured AP** | Valid AP with wrong VLAN, auth, firmware, or controller policy | Security/ops issue, not necessarily rogue | Who owns the AP and which setting drifted? |
| **Rogue DHCP / gateway** | Machine sending unauthorized DHCP or routing on the LAN | Related, yet **not necessarily a Wi-Fi AP** | Is this an L2/L3 issue or actually a Wi-Fi radio? |
| **Spoofed captive portal** | Login prompt appearing on an untrusted network point | Could be phishing; legitimate portals also exist | Server, TLS, domain, auth method, and policy? |

**Identical SSIDs are not enough to classify an evil twin.** Many legitimate APs in the same system share an SSID for roaming. Two different organizations can also accidentally choose the same SSID. Confirming impersonation requires **context and corroborating evidence**, not a single text field.

## 3. Foundational Wi-Fi concepts for detection

Key 802.11 concepts frequently seen in WIDS/WIPS reports:

| Concept | Meaning | Limitation in detection |
|---|---|---|
| **SSID** | Logical Wi-Fi network name advertised or configured on clients | Not a cryptographic AP identity; can collide or change |
| **BSSID** | Identifier of a basic service set, usually linked to a radio/virtual AP MAC | Can be spoofed; multi-radio/multi-SSID APs have many BSSIDs |
| **ESS** | Collection of BSSs serving the same logical network, usually for roaming | Many BSSIDs sharing one SSID can be completely legitimate |
| **Beacon/probe response** | Frames advertising network info and capabilities | Pre-authentication attributes do not prove legitimacy |
| **RSN/security capabilities** | Encryption/auth suites advertised by the AP | Must compare against policy and real handshake/auth outcomes |
| **Channel/band** | Frequency/channel the AP transmits on, such as 2.4/5/6 GHz per hardware/regulations | APs can legitimately change channels; interference and scan limits cause gaps |
| **RSSI** | Signal strength indicator received at a sensor | Not an exact distance metric and insufficient to pinpoint a person |
| **Association** | State where a client links to an AP | Association does not prove the user authenticated to the network or has LAN access |
| **802.1X/EAP** | Access authentication mechanism in Enterprise Wi-Fi | Must validate server identity/certificates and supplicant policy |
| **PMF/802.11w** | Protects certain management frames after security setup | Does not turn SSID/BSSID into spoof-proof identities |

### BSSID is not an absolute root of trust

In enterprises, many distinct BSSIDs can be generated by multi-radio APs, multiple BSSs, or virtual BSSID schemes. BSSID is vital for **inventory correlation**, yet insufficient to prove authenticity because the identifier can change or be mimicked.

**Strong identity** must come from device/controller registration, certificates, 802.1X/EAP-TLS, server authentication, and device policy—never merely SSID or MAC.

## 4. Risk paths in enterprise network architecture

### 4.1 Rogue AP plugged directly into the LAN

An unapproved AP can connect from Wi-Fi into a switchport meant for employee workstations. If that port reaches user/production VLANs or can reach management/data, the AP becomes a **new entry point** outside administrative control.

Risks may include:

- External devices connecting to the AP to get LAN IPs or reach internal resources.
- Bypassing enterprise authentication, posture, certificates, and logging.
- Introducing DHCP/NAT/bridging that alters paths or causes service conflicts.
- Traffic **bypassing** guest isolation or firewalls built for corporate Wi-Fi.
- Unpatched hardware using weak shared passwords or default admin settings.

Impact depends on switch policy, 802.1X/MAB, VLANs, ACLs, firewalls, app permissions, and how the AP operates. An AP plugged into a dead port or an isolated guest VLAN carries different risk than one wired into a server VLAN.

### 4.2 Evil twin impersonating an SSID

A rogue network can adopt the same name as a corporate WLAN or popular hotspot to trick devices/users into connecting to the wrong network. Actual risk depends on connection mode, server validation, captive portals, auto-join settings, TLS, and user awareness.

**Simply connecting to a fake Wi-Fi does not automatically allow reading all HTTPS content.** HTTPS and application authentication still protect data when properly verified; conversely, bypassed certificate warnings, fake portals, or unencrypted connections open opportunities for phishing and redirection.

### 4.3 Endpoint acting as an unapproved bridge

A laptop simultaneously connected to LAN/VPN and a Wi-Fi hotspot, or a device using NAT/Internet Connection Sharing, can bridge two networks that should stay separate. That breaks trust-zone boundaries even without a standalone physical AP.

### Boundary protection diagram

```mermaid
flowchart LR
    CLIENT["Managed employee device"]
    EXTERNAL["Unmanaged / external device"]
    AP["Authorized AP + controller"]
    ROGUE["Unauthorized AP / hotspot"]
    SW["Access switch: NAC / VLAN / ACL"]
    LAN["Corporate user zone"]
    GUEST["Guest zone"]
    APP["Application zone"]
    DATA["Data / management zone"]
    SOC["WIDS/WIPS + SIEM"]

    CLIENT -->|"802.1X / validated server"| AP
    AP --> SW
    SW --> LAN
    LAN -->|"Allow per policy"| APP
    APP -->|"Narrow allow"| DATA
    EXTERNAL -. "Unapproved connection" .-> ROGUE
    ROGUE -. "Unauthorized uplink if unblocked" .-> SW
    AP -. "Radio events" .-> SOC
    SW -. "Wired port / auth / MAC evidence" .-> SOC
    ROGUE -. "RF observation" .-> SOC
    GUEST -. "Isolated from LAN" .-> LAN
```

This diagram is conceptual. In real deployments, controllers may manage APs over tunnels, bridge at the access layer, or use central switching; communication paths must be verified against actual topology.

## 5. Threat modeling: assets, actors, and trust boundaries

### Assets to protect

- **Wi-Fi identity:** SSID profiles, EAP settings, server CAs, and authorized users/devices.
- **Wired network:** VLANs, switchports, routing, NAC roles, and segmentation policies.
- **Data:** WLAN-carried data, session tokens, corporate files, and customer data.
- **Control plane:** WLAN controllers, cloud-managed consoles, RADIUS, certificate authorities, MDM.
- **Availability:** stable connectivity for users, IoT/OT, guests, and emergency services.
- **Telemetry:** AP inventory, RF events, switch logs, DHCP, EDR, and SIEM.

### Trust boundary transitions

| Boundary | Security question | Key controls |
|---|---|---|
| Client → AP | Does the client verify the right network/server? | WPA-Enterprise config, server cert validation, EAP-TLS |
| AP → switch/uplink | Is the device plugged into the port authorized? | Policy-backed 802.1X/MAB, port ACLs, managed inventory |
| Wireless guest → corporate | Can guests reach apps/data/admin? | Guest VLAN, firewall, client isolation, NAC |
| VPN/remote → internal | Are there unapproved bridges or split tunnels? | Endpoint policy, device posture, VPN/ZTNA, segmentation |
| Controller/RADIUS → AP | Do APs and management servers have verified identity/config? | Device identity, RBAC, TLS, certificate lifecycle |
| Detection → response | Does a rogue alert have enough evidence to act? | RF+wired correlation, owner review, SOP, audit |

**Do not equate network reachability with application permissions.** A rogue AP can increase reachability, yet users still need authentication and authorization to access APIs/DBs. Avoid jumping from “unknown SSID detected” to “data was stolen.”

## 6. Classification by location and degree of involvement

A Wi-Fi monitoring system can see many networks outside its administrative span. Apply distinct labels:

1. **Authorized/managed:** Present in inventory and controller state, matching uplink/auth, role, and config.
2. **Authorized-but-misconfigured:** Legitimately owned, yet violates policy (e.g., running WPA2-Personal when Enterprise is required).
3. **Unauthorized-on-corporate-wired:** Unapproved AP with evidence of an uplink onto organization wired infrastructure.
4. **Suspected impersonation:** SSID/RSN/BSSID or anomalous behavior mimicking corporate WLAN; confirmation evidence still needed.
5. **External neighbor:** Out-of-scope network with no evidence of interference.
6. **Unknown/insufficient evidence:** Not enough data to conclude; needs further inspection.

**Two-dimensional classification:** an AP may be both “unknown inventory” and “showing signs of impersonation” without yet showing a wired uplink. Keep separate fields for `authorization_state`, `radio_classification`, `wired_correlation`, and `incident_severity` instead of lumping them into a vague “rogue” tag.

### Do not infer ownership from RSSI

RSSI at a sensor is influenced by antennas, obstacles, multipath, transmit power, channel, and device movement. Strong signal **does not prove an AP is inside the office**. When physical verification is needed, coordinate with authorized staff and asset records rather than pinning an individual's location from a single radio reading.

## 7. AP inventory and source of truth

**Inventory** is the prerequisite for distinguishing approved APs from unknown APs.

### Fields to manage

| Field | Purpose |
|---|---|
| AP asset ID / serial | Physical identity, device lifecycle |
| Manufacturer/model/firmware | Track security capabilities and updates |
| Controller/cloud tenant | Authority managing the AP |
| Management certificate / device identity | Verify device against controller where supported |
| BSSID list per radio/SSID | Compare broadcast BSSs |
| SSID, security profile, auth method | Verify configuration, WPA-Enterprise/PMF |
| Radio band/channel/config | Detect unintended policy drift |
| Switch ID, port, VLAN, uplink topology | Verify which AP plugs into the wired network |
| Location/owner (appropriate granularity) | Operations and incident handling |
| Approved maintenance/change window | Reduce false positives during AP/channel/firmware swaps |
| Status/retire date | Prevent stale records from causing misclassifications |

**Static BSSID lists go stale** when hardware is replaced, virtual SSIDs are added, radios swap, or configs change. Synchronize inventory with the controller carefully, and avoid deleting an AP immediately just because its radio briefly disappears; track lifecycle states.

### Especially for cloud-managed Wi-Fi

Cloud controllers typically hold AP catalogs, alarms, and policies. Restrict **RBAC/MFA, API tokens, and SSID editing rights**, because compromising an admin account can falsely mark rogue configs as “authorized” inside the platform itself.

## 8. How does Wireless IDS/WIPS detect rogue APs?

**WIDS (Wireless Intrusion Detection System)** collects and analyzes 802.11 events to generate alerts. **WIPS (Wireless Intrusion Prevention System)** adds active blocking mechanisms per product and policy; enabling active containment requires legal, RF-regulatory, collateral-impact, and authority review.

### Collection points

- Managed APs can dedicate time to scanning or use a dedicated radio to observe neighboring BSSIDs.
- Dedicated RF sensors can monitor channels/bands across authorized areas.
- WLAN controllers aggregate neighbor lists and client association events.
- Switch/NAC/DHCP/LLDP provide wired uplink evidence.
- Endpoint/EDR provides connected SSID/BSSID and profile status where agent-supported.

**A single sensor cannot see the whole spectrum or every floor.** If an AP and sensor operate on different bands/channels, or dwell times are too brief, data can be missed. When evaluating, document 2.4/5/6 GHz coverage, AP density, client roaming, and topology.

### RF detection vs. wired correlation

| Evidence type | What it can support | Limitations |
|---|---|---|
| RF sees uninventoried BSSID/SSID | An unidentified BSS is present within hearing range | Does not show whether it connects to the corporate LAN |
| Controller does not manage BSSID | Not a BSSID currently owned by the controller | Could be a neighbor or newly deployed AP awaiting sync |
| Switch CAM/MAC table + port | A MAC is active on a specific uplink | MACs can be spoofed; AP MAC may not match BSSID |
| LLDP/CDP/device telemetry | Hints at device type and switchport | Can be absent; not cryptographic attestation |
| DHCP/DNS/ARP/flows | Device generates traffic on the corporate network | Requires identity/path and timestamp correlation |
| Endpoint association event | Which BSSID/SSID a client connected to | Does not prove credentials were stolen |
| NAC auth/port policy | Which rule approved the port or device | Policy could be wrong or fallback/MAB overly broad |
| Physical asset verification | Physical device and clear owner confirmed | Requires proper procedure; never tamper with third-party networks |

**Higher confidence typically requires at least two independent evidence types**: e.g., unknown RF + wired port mapping + asset-owner confirmation of non-approval. Depending on risk, a credible switch/NAC signal can justify prioritized investigation, yet never claim a physical device is confirmed solely from a BSSID.

## 9. Detection pipeline and false-positive evaluation

```mermaid
flowchart TD
    RF["RF scan: BSSID, SSID, RSN, channel"]
    CTRL["Controller/AP inventory"]
    WIRED["Switch/NAC/DHCP/LLDP correlation"]
    END["Managed endpoint association"]
    N["Normalize + deduplicate + map identity/time"]
    DEC{"Is it an authorized AP?"}
    CLASS{"Evidence of LAN uplink or impersonation?"}
    LOW["Neighbor / unknown: monitor & verify"]
    CASE["Rogue/suspect case + evidence"]
    SOC["SOC / Network owner triage"]
    RF --> N
    CTRL --> N
    WIRED --> N
    END --> N
    N --> DEC
    DEC -- "Yes, matches policy" --> OK["Authorized / configuration check"]
    DEC -- "Unclear" --> CLASS
    CLASS -- "Not yet" --> LOW
    CLASS -- "Yes" --> CASE
    CASE --> SOC
    SOC --> REM["Approved containment / remediation / review"]
```

### Sources of false positives

- Neighboring company's AP broadcasting an identical or near-identical SSID.
- Official AP recently replaced, not yet synced to inventory or using a new BSSID post-update.
- Virtual/mesh/repeater APs in valid architectures showing unexpected BSSIDs and uplinks.
- Remote-work devices broadcasting Wi-Fi/hotspots **not bridged to the corporate LAN**.
- Duplicate scan events or packet loss distorting observed counts.
- Controller migrations or firmware updates altering identifier fields.
- Sensor receives a strong BSSID whose actual device sits outside managed premises.
- Private MAC/randomized MAC features on **clients** skewing MAC mapping.

**False negatives** also happen: APs in sensor blind spots, devices powered on briefly, operating on unscanned bands, using alternate uplinks, or traffic flowing through an endpoint soft AP unmonitored by inventory.

## 10. Indicators worth investigating

A rogue AP detection rule should not rely solely on “new SSID.” Combine:

| Indicator | Why it matters | What to verify |
|---|---|---|
| Unapproved BSSID broadcasting internal SSID | Could be a new AP, stale inventory, or spoofing | Controller, serial/owner, security profile |
| Enterprise SSID with weaker security mode than baseline | Can confuse and downgrade client profiles | RSN/AKM, auth method, client auto-join |
| Managed client connects to unlisted BSSID | Possible association with unmanaged AP | Endpoint profile, BSSID history, user context |
| Unknown MAC/port learned on switch with AP-like traffic | Potential unapproved uplink | CAM table, NAC auth, DHCP, port owner |
| Corporate WLAN appears on out-of-policy channel/band | Misconfigured AP or spoofing | Change window, RF inventory, model |
| Unexpected DHCP/gateway after client joins Wi-Fi | Unplanned network path/bridge | DHCP/route logs, VLAN, AP/controller |
| Client receives unfamiliar captive portal | Potential phishing or new gateway | URL, TLS certificate, owner, policy |
| Surge of clients moving to unknown BSSID | Real impact on corporate devices | Wireless association logs and EDR |
| AP security profile changed without ticket | Operational mistake or unauthorized change | Controller audit, IAM, configuration diff |
| Repeated anomalies at a specific site/sensor | Needs time- and scope-based triage | Coverage, neighboring networks, RF environment |

An uninventoried BSSID could be newly provisioned corporate gear awaiting sync; a familiar SSID is **not guaranteed** to come from an official AP. Both **allowlists** and **threat indicators** must be backed by source verification.

## 11. Authentication: what roles do WPA2/WPA3 and 802.1X play?

Wi-Fi protects access through modes offering different assurance levels. Never assume “seeing a padlock icon” means sufficient protection.

| Mode | Primary protection | Risks/limitations to remember |
|---|---|---|
| **Open Wi-Fi** | No link-layer authentication or data encryption in traditional open mode | Does not authenticate AP; app traffic must use TLS |
| **Enhanced Open / OWE** | Link encryption for open WLAN per deployment capability | Does not provide Enterprise-grade AP and user authentication |
| **WPA2-Personal (PSK)** | Uses a shared WLAN password | Broad password sharing, hard lifecycle/revocation, no Enterprise server auth |
| **WPA3-Personal (SAE)** | SAE authentication and stronger session protection than legacy PSK | Does not prove AP belongs to organization; still requires password/profile management |
| **WPA2-Enterprise / 802.1X** | EAP/RADIUS and user/device identity policy | Weak EAP choice or skipping server verification on clients can create flaws |
| **WPA3-Enterprise** | Enterprise mode with stronger security requirements per profile | Specific support and requirements depend on devices/certification; clients still need right trust |

### Do not equate encryption with identity

An unauthorized AP can advertise the same SSID and establish a separate encrypted link with a client. **Link encryption does not prove it is a managed AP.** With Enterprise, the client must validate the **authentication server**, EAP policy, and server certificate/identity; this reduces credential theft from misconfiguration.

### 802.1X and RADIUS

In Enterprise WLANs, three conceptual roles exist:

- **Supplicant:** device/client requesting access.
- **Authenticator:** AP or WLAN controller gating the access path.
- **Authentication server:** RADIUS/EAP backend evaluating credentials and policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as Managed client / Supplicant
    participant A as Authorized AP / Authenticator
    participant R as RADIUS/EAP authentication server
    participant N as NAC / network policy
    C->>A: Request association to Enterprise WLAN
    A->>R: Relay EAP messages over auth infrastructure
    R-->>C: Server identity in appropriate EAP flow
    C->>C: Verify trust chain, server name, and EAP policy
    C->>R: Authenticate client per configured method
    R-->>A: Auth result / policy
    A->>N: Apply role, VLAN/ACL per capability
    N-->>C: Grant permitted connectivity only
```

This diagram omits many intermediate messages and key exchanges; it is not a literal EAP trace. Crucially, the **client rejects invalid server identities** before sending material exploitable under that EAP profile.

## 12. EAP-TLS and server certificate verification

**EAP-TLS** uses certificates in a mutual TLS authentication workflow when configured properly. It is commonly recommended for managed-device environments because credentials can be issued/revoked per device or user without sharing a single WLAN secret.

Deployment requirements:

1. **Well-governed PKI:** issue valid certificates, identify principals, and revoke/rotate certificates.
2. **Managed client profiles:** verify trusted CAs, **server names**, and permitted EAP types.
3. **No bypassing certificate warnings:** users must never manually trust an unfamiliar RADIUS server just to get online quickly.
4. **Identity mapping:** certificates and NAC roles accurately map devices, users, groups, and policies.
5. **Private key protection:** keystore/TPM or secure element where supported, appropriate backup/revocation.
6. **Lifecycle management:** expiration, CA rotation, server migrations, and handling incompatible devices.
7. **Post-auth segmentation:** VLAN/ACL, user roles, VPN/ZTNA/IAM, and application authorization continue protecting resources.

**Not all EAP methods are equivalent.** PEAP or EAP-TTLS have different server-cert checks and credential properties than EAP-TLS. Enabling “802.1X” while letting clients accept any certificate can undermine rogue-AP defenses.

### Example supplicant policy (illustrative, not real device config)

```yaml
wifiProfile:
  ssid: "Corp-Managed"
  expectedAuthentication: "WPA-Enterprise"
  eapMethod: "EAP-TLS"
  trustedServerCA: "Enterprise-RADIUS-CA"
  expectedRadiusServerNames:
    - "radius1.internal.example"
    - "radius2.internal.example"
  allowUserToOverrideCertificateErrors: false
  autoJoin: true
  requireManagedDeviceIdentity: true
  postAuthAccess:
    nacRole: "managed-employee"
    segmentationPolicy: "least-privilege"
```

This example is a **guiding policy**, not a standard MDM/supplicant schema, and domain names are illustrative. Real software has specific syntax for CA/server name/EAP method; test profiles across each OS and supplicant group.

### What do bursts of certificate warnings mean?

If multiple endpoints suddenly log **server certificate mismatch** when connecting to the corporate SSID, investigate promptly—it could indicate a spoofed AP or a misconfigured RADIUS server. Do not jump straight to “evil twin”; check **cert rotation schedules, MDM configs, server names, and RF events** together.

## 13. PMF, management-frame protection, and limits

**Protected Management Frames (PMF)**, tied to IEEE 802.11w and modern 802.11 protection mechanisms, protects certain **robust management frames** once parties establish an appropriate security context. This helps reduce spoofing or tampering of certain management frames.

PMF **does not**:

- Prove a broadcasting SSID belongs to the enterprise.
- Encrypt all beacons/probe responses before client authentication.
- Fully prevent RF jamming or every form of network disruption.
- Replace RADIUS certificate validation, device identity, or network segmentation.

In WPA3 profiles, PMF is required per corresponding certifications/modes. When designing mixed WPA2/WPA3 networks, verify **transition mode**, legacy devices, and client downgrade behavior rather than just toggling a checkbox.

**Never perform active containment via disconnect frames against neighboring networks** merely because a lookalike corporate SSID is seen. Radio-interference mechanisms can disrupt legitimate networks, face legal restrictions, or cause outages. This lesson focuses on detection, policy, and approved remediation.

## 14. NAC, switchports, and defending against LAN-plugged APs

An RF rogue AP only becomes a direct internal entry path if it has a **wired uplink and network permissions**. Protecting the wired access layer is therefore vital.

### Common controls

| Mechanism | Role | Limitations |
|---|---|---|
| **Wired 802.1X/NAC** | Authenticates device or user before granting port/network role | Requires fallback policy and exceptions for unsupported gear |
| **MAB (MAC Authentication Bypass)** | Grants MAC-based access for legacy devices per policy | MACs are easily spoofed; not strong authentication |
| **Port ACL/dynamic ACL** | Restricts flows from specific access ports | Requires managing policies, VLANs, and return paths |
| **Port security** | Limits count/types of MAC addresses and permitted behavior | Insufficient to verify full identity; a NAT AP can hide clients |
| **DHCP snooping** | Identifies trusted DHCP ports, restricts rogue DHCP servers | Does not replace 802.1X or bridge controls |
| **Dynamic ARP Inspection** | Mitigates certain ARP spoofing forms when paired with trusted bindings | Depends on topology/DHCP bindings and IPv4 |
| **IPv6 RA Guard / ND inspection** | Restricts unauthorized router advertisements or ND | Product/capability dependent; does not replace IPv6 ACLs |
| **VLAN/VRF segmentation** | Isolates guest/IoT/user/management by role | Broad routing can still create bypass paths |
| **Firewall/egress policy** | Limits reachable apps and destinations even when LAN is connected | Does not itself detect AP radios or physical location |

**Port security does not block all rogue APs.** A NATted device may expose only its uplink MAC while hiding clients behind it; switch MAC learning counts alone may miss an AP. Combine **wired NAC, inventory, port analytics, and RF detection**.

### Guest Wi-Fi and IoT devices

- Separate guests from corporate/management and permit only needed services; never put guests on user VLANs just for sharing a building.
- For IoT/OT, use restricted device roles and dedicated ports; devices lacking 802.1X may need **narrow** managed exceptions with owners and review dates.
- Keep **AP/controller management** in the management zone, restricted to bastion/admin with MFA, RBAC, and audits.

## 15. Device management and auto-join policies

Many evil-twin incidents start with the **client Wi-Fi profile**, not a router.

### Controls on managed devices

- Push WLAN profiles via MDM/endpoint management specifying SSID, EAP method, CA, server names, and certificate policy.
- Enable **auto-join** only for profiles with proper identity assurances; avoid auto-connecting to common open SSIDs with familiar names unless policy permits.
- Remove or restrict unapproved network profiles per policy, mindful of user work needs.
- Monitor **joined BSSID/SSID/security mode** where the OS provides it and collection is authorized.
- Enforce OS, driver, supplicant, and firmware updates to patch disclosed Wi-Fi flaws.
- Use endpoint firewalls, VPN/ZTNA, and application authentication to limit impact even on untrusted networks.

### Captive portals and entering credentials

A captive portal is normally only an Internet terms/access gate for guests. **Users should never enter corporate passwords into an unfamiliar portal** to “verify Wi-Fi” when official onboarding uses Enterprise EAP-TLS/SSO at trusted points. Legitimate portals must have clearly published URLs, domains, TLS, and owners.

**Distinguish Wi-Fi portals from HTTPS sites:** valid HTTPS for a domain does not prove the AP is owned by the enterprise, though it protects the connection to the real service if the client refuses warnings. Wi-Fi policy should complement rather than replace application authentication layers.

## 16. Impact of roaming, mesh, and multiple bands

An enterprise network may broadcast the same SSID across hundreds of BSSIDs and multiple bands. This is normal when:

- Clients roam between APs for coverage.
- APs use multiple radios or multiple virtual interfaces.
- Controllers configure roaming features like 802.11k/v/r where supported.
- 6 GHz networks use different security and discovery mechanisms than older bands per profile.
- Managed mesh APs or extenders use backhaul different from typical Ethernet AP uplinks.

**Do not equate a new BSSID with an evil twin.** To distinguish them, check serial/controller, enterprise security capabilities, client auth results, inventory updates, and wired uplinks.

Test WPA3/PMF and real roaming across supported device groups. Fast-roaming helpers **do not replace AP/RADIUS identity verification**. When swapping controllers or adding SSIDs, assess detection impact to prevent floods of false positives.

## 17. Designing severity and confidence

An “unknown AP” alert rarely justifies a Critical incident alone. Separate:

- **Detection confidence:** certainty that the AP is genuinely unapproved or impersonating.
- **Incident severity:** risk/impact based on uplink privileges, client count, assets, credentials, and service disruption.
- **Response priority:** work sequencing per SOC procedures.

### Illustrative matrix

| Scenario | Preliminary confidence | Suggested triage severity | Rationale |
|---|---|---|---|
| Neighbor AP uses common-looking SSID | Low for spoofing | Informational/Low | No wired correlation or impacted clients |
| New BSSID on recently replaced AP with ticket | High for authorized | Informational | Inventory drift; needs sync |
| Unknown AP confirmed on switchport in guest VLAN | High for unauthorized | Medium | Policy violation, yet isolated from sensitive LAN |
| Unknown AP connected to user VLAN, no owner | High for wired rogue | High | Entry path requiring investigation and isolation |
| Internal SSID mimicked, endpoints log server cert mismatch | Medium for spoofing; needs correlation | High depending on clients/impact | Risk of tricking clients; credential exposure unknown |
| Audit shows account leaked via fake portal at same time + unauthorized access | High with solid linked proof | High/Critical by impact | Verified impact/identity compromise |
| RF sensor sees unknown AP with no uplink/association evidence | Low | Low/Investigate | Insufficient evidence to conclude |

**Examples are not universal SLAs/rules.** If the management VLAN holds sensitive access and an unauthorized AP reaches it, raise severity by impact. If clients are protected by EAP-TLS and refuse the unknown AP, still review the signal without assuming credentials leaked.

## 18. Log schema and correlation for WIDS/WIPS

### Fields to retain

| Field | Purpose |
|---|---|
| `event_time`, timezone, sensor ID | Pinpoint timing and RF coverage |
| `bssid`, `ssid`, band, channel | Identify observed BSS |
| `security_mode`, AKM/RSN, PMF mode | Compare expected security profile |
| `controller_inventory_match` | Is the AP in managed inventory? |
| `wired_evidence`, switch ID/port/VLAN | Does the AP connect to internal infrastructure? |
| `client_association_count` | Are devices connecting to this BSSID, if telemetry supports it |
| `nac_identity`, device/asset ID | Link exact devices to auth events |
| `detection_type`, rule ID, confidence | Know why the alert fired |
| `severity`, disposition, case ID | Track triage and decisions |
| `response_action`, approver, change ID | Audit interventions and rollbacks |
| Evidence references | Cross-reference RF, controller, switch, and endpoint without dumping unneeded data |

### Synthetic JSON event

```json
{
  "eventTime": "2026-11-28T11:10:00Z",
  "sensorId": "wids-floor-demo-01",
  "ssid": "Corp-Managed",
  "bssid": "02:00:00:00:05:13",
  "band": "5GHz",
  "channel": 36,
  "securityMode": "WPA2-Personal",
  "expectedSecurityMode": "WPA-Enterprise",
  "controllerInventoryMatch": false,
  "wiredCorrelation": "unresolved",
  "observedClientAssociations": 0,
  "detectionType": "corporate-ssid-security-profile-mismatch",
  "confidence": "medium",
  "status": "needs-triage",
  "policyAction": "monitor-only"
}
```

Data is **synthetic**; the MAC address here uses the locally administered bit for illustration and is not a real IOC. Do not declare a wired rogue when `wiredCorrelation=unresolved`. Events must be compared with relevant SSID profiles, controllers, endpoints, and switches.

### Avoid over-collection

SSIDs and BSSIDs can reveal locations, movement habits, and surrounding devices. Define clear purpose, access controls, retention periods, and audits; avoid storing **user payloads, credentials, or inferred personal locations** unnecessary for security.

## 19. An illustrative detection rule

Design rules by **combining** SSID profiles, inventory data, and wired evidence. Vendor-neutral example:

```yaml
ruleId: WIFI-ROGUE-AP-005
owner: wireless-security-team
scope:
  managedSsids:
    - "Corp-Managed"
  sensorSites:
    - "site-demo"
inputs:
  - rfObservation
  - controllerInventory
  - nacSwitchTelemetry
  - endpointAssociation
conditions:
  suspicious:
    - "ssid_matches_managed_profile"
    - "bssid_not_in_authorized_inventory"
    - "security_profile_mismatch_or_unexplained_change"
  elevateWhen:
    - "wired_uplink_to_corporate_network_confirmed"
    - "managed_endpoint_association_confirmed"
    - "radius_server_cert_mismatch_correlated"
actions:
  initial: "create-investigation-signal"
  automaticRfContainment: false
  requireHumanApprovalForNetworkPortIsolation: true
  preserveEvidence: true
review:
  inventorySyncRequired: true
  changeWindowExceptionExpiry: "required"
```

**Not a policy to load directly into WIPS, Cisco/Aruba/Juniper, or cloud controllers.** Syntax, 802.11 inspection capabilities, RF classification algorithms, and actions vary by product.

### Correlation pseudocode

```text
onRfObservation(ap):
    normalize SSID/BSSID/security profile and sensor time
    find inventory candidates from controller and approved asset records
    if strong managed-device identity and configuration match:
        classify as authorized, or misconfigured if policy differs
        return

    evidence = correlate_with_switch_port_nac_dhcp_and_endpoint(ap, time_window)

    if confirmed_unapproved_corporate_wired_uplink(evidence):
        create rogue-wired case with bounded severity and owner
    else if managed_ssid_imitation_and_client_impact_evidence(ap, evidence):
        create impersonation-suspected case
    else:
        classify external-neighbor-or-unknown; request more evidence

    preserve raw observations, inventory version and reason
    never perform active RF containment solely from a text SSID match
```

**Algorithm note:** A BSSID **does not always match the AP's uplink MAC**. Correlation must use controller/device records, vendor behavior, port paths, and credible evidence—never one-to-one MAC matching as an absolute rule.

## 20. Rogue access point investigation playbook

### Step 1 — Verify data and scope

- Receive the WIDS/WIPS alert; note sensor, timestamp, SSID/BSSID, RSN/security profile, client count, and rule ID.
- Identify which band/channel the sensor monitors; check duplicates, stale inventory, or controller migrations.
- Distinguish an unregistered AP from a legitimate AP whose config just changed.

### Step 2 — Determine wired-network involvement

- Check switchport/NAC, controller, DHCP, LLDP, and flows at the exact timestamp.
- Confirm whether an organization **physical/wired uplink** exists, and which VLAN/VRF/ACL it traverses.
- Check who/what the port is assigned to, and whether any change ticket or exception is active.
- Do not rely solely on matching OUI/similar MACs; MACs can be altered and BSSIDs differ from wired MACs.

### Step 3 — Investigate affected clients

- Check which BSSIDs managed devices **associated** with.
- For Enterprise Wi-Fi, inspect EAP/RADIUS successes/failures, **certificate validation errors**, and client profiles.
- Verify portal/domain if signs show users encountered an unfamiliar login page.
- Expand into compromised credential/session and post-event behavior investigations only with supporting evidence.

### Step 4 — Assess severity, confidence, and impact

- Did the AP bridge into user/data/management or only guest?
- Did clients move onto an unfamiliar SSID/BSSID?
- Were there anomalous authentication behaviors or altered HTTPS connections?
- Did interference, DHCP conflicts, wrong VLANs, or prior automated reactions disrupt service?
- Does a legitimate operational event explain the data?

### Step 5 — Authorized containment

**Prefer least-disruptive, verifiable actions:**

- For a rogue AP **confirmed wired to an organizational switch**, isolate **switchport/VLAN/role** per SOP and approval; prepare rollback for potentially affected devices.
- For a valid yet misconfigured AP, fix SSID/security profile/controller/firmware and record the change.
- For a prohibited endpoint soft AP, handle via **MDM/endpoint policy** or owner per procedure.
- For a suspected external evil twin, reinforce **device profiles/certificate validation**, notify users appropriately, monitor, and coordinate with authorized parties if needed.
- **Never conduct deauthentication/jamming/active RF containment** against neighboring networks. Radio interference measures can violate regulations and disrupt legitimate connectivity.

### Step 6 — Recovery and post-incident review

- Verify valid WLANs and user devices connect to the right EAP server and SSID/profile.
- Confirm DHCP/DNS/firewall/segmentation returned to expected states.
- Verify port isolation/ACLs did not cut critical services.
- Archive evidence, owner, rule version, incident timeline, and preventive recommendations.
- Sync inventory, fix long-lived exceptions, and review sensor blind-spot areas.

## 21. Case study: personal AP in a conference room

**Synthetic context:** An employee brings a personal Wi-Fi router to a conference room and plugs it into an Ethernet port to share connectivity across devices. WIDS detects a new SSID `Meeting-Guest` nearby; the switch sees traffic on a port normally reserved for workstations. IT never provisioned this AP.

### Initial assessment

- New SSID + uninventoried RF **is not enough** to prove network entry.
- Switch/NAC and DHCP can confirm whether the port sits on a user VLAN or guest VLAN.
- If the AP uses NAT, the switch may see only one MAC and one IP; do not assume no clients sit behind it.
- The employee may have no malicious intent, yet the setup still violates device approval procedures.

### Branch A — Port is isolated

The port leads only to a **guest/quarantine VLAN**, NAC grants no path to applications, data, or management, and no corporate SSID impersonation occurred.

**Handling:** Identify the owner, reclaim/isolate the device per policy, and update guest Wi-Fi provisioning workflows. Severity is lower than an AP with internal access, yet the policy breach still needs handling to prevent recurrence.

### Branch B — Port opens onto the LAN

The port is configured on a broad user VLAN; the AP admits external clients without 802.1X or identity logging.

**Handling:** Prioritize investigation, verify flows from the AP toward sensitive subnets, isolate the uplink with proper authority, and review port/NAC/segmentation policies. Do not claim data was stolen if only reachability evidence exists.

### Architecture takeaway

The root issue is not merely “seeing an unknown AP.” Root causes can be **ports lacking NAC, broad VLAN rights, missing inventory, and failing to distinguish user clients from network transmitters**. Long-term defense should resolve those structural issues rather than relying wholly on an RF signature.

## 22. Case study: lookalike corporate SSID with no uplink

**Synthetic context:** WIDS sees an unknown BSSID advertising `Corp-Managed` using an auth mechanism inconsistent with baseline. No matching switchport or controller asset exists. Several managed devices log invalid RADIUS server certificate warnings when attempting to join that SSID.

### Technical assessment

- Signals justify **investigating suspected SSID spoofing**.
- Unknown whether the AP sits inside or outside the premises; RF RSSI alone cannot pinpoint it.
- Unknown whether anyone completed auth, entered credentials, or was redirected.
- If endpoints enforce CA/server validation and **reject the certificate mismatch**, that control is working as designed.

### Appropriate actions

1. Check RADIUS/certificate change windows, controller migrations, and SSID configurations.
2. Check client EAP logs and security profiles to verify whether server certificate mismatches match the BSSID/timeframe.
3. Review RF evidence, endpoint associations, and unusual portal indicators within authorized scope.
4. Never ask users to ignore certificate warnings to “fix Wi-Fi.”
5. Ensure MDM profiles enforce CA/server name checks; rotate credentials if exposure **evidence** emerges.
6. Coordinate with appropriate teams if the AP appears outside company premises, avoiding unauthorized radio interference.

**Bounded conclusion:** Flag as *suspected evil twin* with appropriate confidence; escalate to credential-compromise incident only with evidence of associated authentication and unauthorized access.

## 23. Testing defenses in an authorized lab

This exercise **requires neither setting up malicious spoofed APs nor attracting real devices**. Use **synthetic logs**, dedicated lab-assigned SSIDs, and consenting test devices.

### Sample input

```csv
time,sensor,ssid,bssid,security,inventory,wired,client_associations
2026-11-28T11:00:00Z,sensor-demo,Corp-Managed,02:00:00:00:00:01,WPA-Enterprise,authorized,approved-uplink,12
2026-11-28T11:01:00Z,sensor-demo,Corp-Managed,02:00:00:00:00:02,WPA2-Personal,unknown,unresolved,0
2026-11-28T11:02:00Z,sensor-demo,Neighbor-WiFi,02:00:00:00:00:03,WPA3-Personal,external,none,0
2026-11-28T11:03:00Z,sensor-demo,Lab-Test-AP,02:00:00:00:00:04,WPA-Enterprise,approved-test,isolated-lab,1
```

**Expected classification:**

- Row 1: authorized if inventory/controller/config are consistent.
- Row 2: **suspected impersonation/unknown**, needs correlation; do not assume internal uplink or credential theft.
- Row 3: external neighbor; monitor per policy without isolating.
- Row 4: ticketed test AP, lab-only; do not confuse with a real rogue.

### Gherkin: testing detection and response logic

```gherkin
Feature: Detect unauthorized wireless access points safely

  Scenario: Authorized AP is not misclassified
    Given an AP has a trusted inventory record and controller identity
    And its SSID, security profile and uplink match approved policy
    When wireless detections are correlated
    Then it is classified authorized
    And no rogue-AP incident is opened solely for its BSSID

  Scenario: Unknown BSSID without wired evidence stays unconfirmed
    Given a sensor observes an unknown BSSID near a site
    And no trusted wired or endpoint correlation exists
    When the detection engine evaluates it
    Then it remains unknown or external-neighbor candidate
    And its presence alone does not trigger active RF containment

  Scenario: Unauthorized AP on corporate wired access is prioritized
    Given an unapproved AP is confirmed on a corporate switchport
    And the port reaches a protected user zone
    When the case is enriched
    Then it is classified unauthorized-on-corporate-wired
    And the SOC receives the evidence and a response recommendation
    And port isolation requires the documented approval

  Scenario: Enterprise client refuses an untrusted RADIUS server
    Given a managed client expects the approved EAP server identity
    When a lab server presents an untrusted server identity
    Then the client refuses authentication
    And the certificate validation error is recorded
    And users are not instructed to ignore the error

  Scenario: Personal hotspot in an isolated guest lab is evaluated fairly
    Given a permitted test hotspot uses an isolated guest segment
    And a documented test window exists
    When its RF observations are ingested
    Then it is classified with the approved lab context
    And it is not escalated as a corporate wired compromise

  Scenario: Inventory drift generates a reconciliation action
    Given an approved AP receives a replacement radio with a new BSSID
    And the controller proves its managed identity and change ticket
    When the system notices a BSSID not in the old list
    Then the authorized inventory is reconciled
    And the event remains auditable
```

### Non-intrusive inspection

On endpoints you are **authorized** to administer with the right tools, inspect saved Wi-Fi profiles and current connections via OS/MDM tools. **Passive observation or config readback** avoids sending disruptive frames to other APs.

Example Linux commands for an authorized test machine with NetworkManager:

```bash
# View saved connection profiles without modifying config.
nmcli connection show

# View device status and current connection.
nmcli device status

# View radio/AP info known to NetworkManager.
# List may depend on permissions, driver, and current scan data.
nmcli -f IN-USE,SSID,BSSID,SECURITY,CHAN,SIGNAL device wifi list
```

These commands solely illustrate observability on authorized devices; do not actively scan by injecting disruptive frames, harvest credentials, or attempt to join unauthorized external networks.

## 24. Troubleshooting and ambiguous indicators

| Symptom | Possible causes | Priority checks |
|---|---|---|
| Enterprise SSID appears with new BSSID | Replaced AP, multi-radio, or spoofing AP | Inventory/controller, tickets, RSN, and uplink |
| WIDS flags rogue yet switch finds no port | External neighbor, alternate uplink, or missing correlation | Sensor coverage, controller, topology, endpoint events |
| WIDS alerts on multiple sensors with differing RSSI | One AP heard from multiple positions | Deduplicate by BSSID/time; do not assume multiple APs |
| Client reports Wi-Fi certificate error | RADIUS CA/name changed or suspected evil twin | EAP profile, RADIUS changes, server cert validation |
| Guest reaches internal subnet | Wrong guest isolation, VLAN, ACL, routing, or hotspot bridge | Routes, firewall, NAC, port config |
| Switch sees one MAC despite multiple personal Wi-Fi devices | AP NAT or proxy/MAC behavior | NAC/port/flows and asset verification |
| Authorized BSSID changes security profile | Config altered or controller update | Config audit, change ticket, policy |
| Only 6 GHz band misdetects or misses APs | Sensor/driver lacks 6 GHz scan, scan cadence | Radio capability, regulatory setting, coverage |
| Many RF alerts yet zero impacted clients | Neighbor/false positive or unsuccessful attempts | Endpoint associations, auth logs, impact |
| AP isolated yet users lose unrelated access | Isolated wrong uplink, switchport shared with other services | Rollback, topology, change window, owner |
| WIPS says “contained” yet clients stay connected | Action scoped only to one vantage, alternate path, or unmanaged gear | Mode, scope, telemetry, legal policy |
| MDM profile fails after certificate swap | Trust chain/server name/EAP method mismatch | PKI rollover, profile, client OS support |

**Causal triage chain:** `RF observation → inventory/controller → wired port/NAC → client association/EAP → IP/DHCP/route → firewall/flow → app auth/audit`. Never omit application authorization when assessing impact.

## 25. STRIDE for rogue APs and evil twins

| STRIDE category | Scenario | Controls |
|---|---|---|
| **Spoofing** | AP spoofs SSID or client skips server verification | Managed EAP-TLS profiles, CA/server validation, identity assurance |
| **Tampering** | Controller/AP policy or switch VLAN modified without authorization | RBAC/MFA, signed changes, config audit |
| **Repudiation** | Cannot tell who plugged in AP, changed config, or isolated port | Switch/NAC logs, owner, tickets, response audit |
| **Information Disclosure** | Client sends credentials to spoofed portal or joins unintended AP | TLS, EAP identity checks, phishing-resistant auth, data policy |
| **Denial of Service** | Automated containment or RF interference disrupts Wi-Fi | Availability safeguards, avoid indiscriminate active RF containment |
| **Elevation of Privilege** | AP connects to broad VLAN creating admin reachability; downstream authz flaw exploited | NAC, segmentation, IAM, least privilege, host firewall |

### Sample threat statement

> A switchport in a meeting area allows unauthenticated devices onto the user VLAN. If a personal AP is plugged into that port and broadcasts an unmanaged WLAN, external clients can gain a network path bypassing enterprise WLAN/NAC; this increases reachability to internal assets. Mitigate with wired 802.1X, port ACLs/guest isolation, WIDS+wired correlation, and per-service authorization checks.

**Do not treat reachability as proof of successful privilege escalation.** Authorization flaws and data impact must be verified separately.

## 26. Common misconceptions

**“Same SSID as the company means it is definitely an evil twin.”** No. Many legitimate BSSIDs share an SSID; external organizations can also coincidentally pick the same name.

**“BSSID/MAC is in the allowlist so the AP is definitely genuine.”** No. MACs can be spoofed, and multi-radio APs carry many BSSIDs. Authenticate devices/controllers and inventory.

**“A rogue AP must have been planted by a hacker.”** No. Hardware plugged in by staff without approval is still rogue under policy if it creates an unapproved access path.

**“WIDS detects a rogue, meaning it is plugged into the corporate LAN.”** No. WIDS may merely hear RF from a neighbor's network. Wired correlation or other verification is required.

**“Enabling WPA3-Personal automatically verifies corporate AP identity.”** No. SAE strengthens Personal security, yet lacks the EAP server-identity assurance of an Enterprise profile.

**“802.1X is enough even if clients ignore certificate warnings.”** False. Verifying the authentication server identity and CA is vital to secure Enterprise Wi-Fi.

**“PMF stops all evil twins and all interference.”** No. PMF protects certain management frames under established security states; it does not cryptographically authenticate all beacons/SSIDs or stop RF jamming.

**“A client joined a rogue Wi-Fi so HTTPS credentials were stolen.”** No. Evidence of fake portals/phishing, broken TLS validation, traffic, and subsequent actions is needed.

**“Port security limiting to one MAC blocks rogue APs.”** Not reliably. A NAT AP can hide many clients behind one uplink MAC.

**“Auto-disconnecting every unregistered AP is safe.”** No. It risks interfering with third-party networks, causing outages, and violating regulations. Prefer verification and containment on infrastructure you own.

**“Guest and user zones share Wi-Fi so no firewall is needed.”** No. SSID/role mappings must pair with VLAN/VRF/ACLs and application permissions; one open route breaks isolation.

## 27. Rogue access point defense checklist

- [ ] Maintain inventory of APs, controllers, BSSIDs/radios, SSIDs, security profiles, uplinks, owners, firmware, and change history.
- [ ] WIDS/WIPS observes required bands/channels; sensor coverage and blind spots are documented.
- [ ] Distinguish authorized, misconfigured, unauthorized wired AP, suspected impersonation, neighbor, and unknown.
- [ ] Never treat SSID/BSSID/RSSI alone as proof an AP is owned by or wired into the corporate LAN.
- [ ] Correlate WIDS with controllers, switch CAM/LLDP, NAC/802.1X, DHCP, VPN, and endpoint associations.
- [ ] Wired access ports protected by NAC/802.1X/ACLs or equivalent; MAB exceptions have owners/expirations.
- [ ] Guest, IoT, user, data, and management zones separated; routing and firewalls prevent unintended cross-paths.
- [ ] APs and WLAN controllers live in the management plane with RBAC/MFA, audits, and API/credential protection.
- [ ] Enterprise WLAN uses proper auth profiles, prioritizing EAP-TLS for managed devices where feasible.
- [ ] Clients validate **CA, RADIUS server names, and EAP method**; no arbitrary bypassing of certificate errors.
- [ ] WPA2/WPA3/PMF and transition/roaming tested across real device groups.
- [ ] Endpoint auto-join/profiles and soft AP/hotspot features governed by clear policy.
- [ ] Official captive portals publish domain/URL info; internal credentials never requested on unfamiliar portals.
- [ ] Severity and confidence anchored to wired reachability, client impact, asset criticality, and independent evidence.
- [ ] RF logs collected only as necessary, protecting personal data, access control, and retention.
- [ ] Containment via switchport/controller/endpoint executed strictly within organizational ownership and authority.
- [ ] No active RF disruption/deauth/jamming against neighboring networks without authorization and legal assessment.
- [ ] Investigation playbook, ticketing, owner, rollback, and post-incident reviews established.
- [ ] Test suite covers negative/positive cases, inventory drift, EAP validation, unknown neighbors, and guest isolation.
- [ ] Periodically review rogue AP incidents, false positives/negatives, sensor health, and stale exceptions.

## Conclusion

**Rogue access point** defense is fundamentally a **network admission governance problem**, not simply finding an unfamiliar SSID and blocking it. An unapproved AP can bridge Wi-Fi onto a wired network outside segmentation; a spoofed AP can trick clients if they fail to verify network and authentication server identities. Effective protection combines **WIDS/WIPS, inventory and wired correlation, NAC/802.1X, EAP-TLS with certificate validation, WPA3/PMF where supported, client management, VLAN/VRF/firewalls, and investigative logging**.

Crucially, distinguish **observed indicators** from **confirmed impact**, avoid blocking legitimate networks, and never interfere with external radio spectrum outside your authority. Sound design shrinks unauthorized entry paths while preserving reliable connectivity for enterprise users and guests.

**Further reading:** NIST SP 800-153 (*Guidelines for Securing Wireless Local Area Networks*); IEEE 802.11 on WLANs and frame protection/management mechanisms; IEEE 802.1X on network access authentication; RFC 5216 on EAP-TLS (and updates); Wi-Fi Alliance WPA2/WPA3 security documentation; CIS Controls on Network Infrastructure Management, Access Control Management, and Network Monitoring and Defense. In real deployments, verify behavior of your WIDS/WIPS, drivers, controllers, MDM, certificates, and local spectrum regulations.
