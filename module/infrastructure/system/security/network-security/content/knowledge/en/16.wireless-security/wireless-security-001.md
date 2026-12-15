# Wi-Fi security boundary: defining and protecting the wireless network trust boundary

An office has three Wi-Fi networks: `Company-Staff` for employees, `Company-Guest` for guests, and `Company-IoT` for control devices. All three SSIDs can be broadcast from the same access point (AP) and share the same uplink cable. So can a guest device access internal servers? That cannot be answered solely from the SSID name, Wi-Fi password, or VLAN number: we must examine **how the device is authenticated, which security zone it is mapped into, which devices the traffic passes through, and which rules actually block unauthorized paths**.

A **Wi-Fi security boundary** is the set of trust boundaries and policy enforcement points spanning from the radio frequency medium, the 802.11 network-joining process, user/device authentication, address assignment, and routing, to internal services and the control plane. This topic belongs to the **Wireless security** chapter of the **SECURITY_NETWORK_SECURITY** module and connects directly to network segmentation, firewalls, VPN/ZTNA, NAC, IDS/IPS, DHCP/DNS, cloud security, and threat modeling.

**Key takeaway:** radio coverage does not coincide with the trust perimeter; **an SSID is not a complete security boundary**, and Wi-Fi encryption only protects part of the transmission path. Multiple independent layers are needed, from the access layer up to applications and data.

## 1. Learning objectives

After this lesson, you should be able to:

1. Distinguish **radio coverage, SSID, BSSID, association, authentication, authorization, VLAN/VRF, IP routing**, and application access permissions.
2. Draw a trust boundary diagram from a Wi-Fi device through the AP/controller, RADIUS/NAC, DHCP/DNS, and firewall to the server.
3. Choose an appropriate protection model for **employee, guest, BYOD, IoT, and management**; never treat a shared PSK as a device identity.
4. Correctly interpret the roles of **WPA2, WPA3, 802.1X/EAP-TLS, PMF, OWE, and captive portals** along with their respective limitations.
5. Design and test rules that **allow only what is needed and deny cross-zone access by default**, including IPv6.
6. Recognize risks from **rogue APs, evil twins, certificate misconfiguration, address spoofing, wireless disruption attacks, and VLAN mapping errors**.
7. Read telemetry to distinguish RF, authentication, DHCP, DNS, routing, firewall, and application failures; deploy changes with rollback.

## 2. Where does the Wi-Fi “boundary” actually lie?

Wi-Fi signals travel through space and can be received outside the physical boundaries of a building. Walls, doors, and coverage areas are **not sufficient as an access-granting policy**. Multiple layers must be distinguished:

| Boundary | Question to answer | Typical controls | Do not infer |
|---|---|---|---|
| **Radio frequency (RF) space** | Who can transmit/receive signals in the coverage area? | Power planning, channel planning, site surveys, unknown AP detection | Someone outside the building cannot hear beacons |
| **802.11 association** | Which BSSID/AP is the station (STA) associating with? | SSID/BSSID policy, association management, PMF when appropriate | Being connected means identity has been strongly authenticated |
| **Link security** | By what mechanism is data on the wireless link encrypted/authenticated? | WPA2/WPA3, CCMP/GCMP per mode, session keys | Data is encrypted end-to-end to the application |
| **Network access / NAC** | Which user/device is allowed onto the network and with what role? | 802.1X/EAP, RADIUS, certificates, posture policy where available | Same SSID always means same permissions |
| **L2/L3 segmentation** | Which VLAN/VRF/subnet does the device enter; through which gateway? | VLAN, VRF, ACL, DHCP snooping, firewall | Separate VLANs alone block all cross-paths |
| **Egress / DNS / service access** | Which resolver, Internet, and applications can the client access? | Gateway firewall, DNS policy, proxy, quota, WAF | DNS returning internal names means internal access is granted |
| **Application and data** | Is the subject allowed to read/modify a specific resource? | MFA, mTLS, AuthN/AuthZ, tenant/object checks | Being authenticated to Wi-Fi means application permissions are granted |
| **Control/management plane** | Who is allowed to configure APs, controllers, RADIUS, and switches? | RBAC, MFA, admin network, audit, backup | The management plane is protected just because the SSID has a password |

A network can protect the RF and association layers very well and still get a **guest → server firewall rule** wrong. Conversely, a guest network with limited link-layer encryption can still be tightly isolated at L3/L4 and the application layer, though user risk must be evaluated before choosing the technology.

### 2.1. Key terminology

- **STA (station):** a device participating in a wireless network; typically a laptop, phone, or sensor.
- **AP (access point):** a device providing 802.11 connectivity, which may forward traffic to a switch or controller.
- **SSID:** the logical network name users normally see when selecting Wi-Fi; it may be advertised by multiple APs.
- **BSSID:** the identifier of a BSS at the 802.11 layer, typically represented by a MAC address associated with an AP/radio; not absolute trusted source evidence.
- **ESS:** a set of BSSs/APs operating the same logical network to support coverage and roaming.
- **Supplicant:** the client component participating in 802.1X/EAP.
- **Authenticator:** the network-port access control component, typically the AP or WLAN system.
- **AAA/RADIUS:** the infrastructure for authentication, authorization, and accounting per architecture; can return policy role/VLAN if supported.
- **Data plane:** the path carrying client traffic; **control plane:** the path for managing, configuring, logging into, and coordinating APs/controllers.

An SSID can share the same name on a spoofed AP; a MAC/BSSID address can also be spoofed. Therefore, **seeing a network name or BSSID does not prove you are talking to enterprise infrastructure**.

## 3. Mapping Wi-Fi paths across trust boundaries

Suppose an enterprise has centrally managed APs, access switches, and a segmentation firewall:

~~~mermaid
flowchart TB
    subgraph RF["TB1: RF area - untrusted medium"]
      EMP["Employee laptop"]
      GUEST["Guest phone"]
      IOT["IoT sensor"]
    end
    subgraph ACCESS["TB2: Access layer"]
      AP["AP / SSID and WLAN policy"]
      SW["Switch / VLAN trunk and gateway"]
    end
    subgraph CTRL["TB3: Authentication & control"]
      AAA["RADIUS / NAC / Identity"]
      WLC["Controller / AP management"]
    end
    subgraph ROUTE["TB4: Segmentation and network paths"]
      FW["Firewall / VRF / policy"]
      DNS["DHCP, DNS, and core infrastructure"]
    end
    subgraph SERVICES["TB5: Services and data"]
      API["Business API / AuthZ"]
      DB[("Database / sensitive resources")]
      WEB["Internet / Public WAF"]
    end
    EMP --> AP
    GUEST --> AP
    IOT --> AP
    AP --> SW
    AP -.->|"EAP/RADIUS when used"| AAA
    AP -.->|"Management / provisioning"| WLC
    SW --> FW
    FW --> DNS
    FW --> API
    FW --> WEB
    API --> DB
~~~

This is a **conceptual** diagram, not a claim that every product forwards client traffic through a switch along this exact path. With **centralized tunneling**, traffic can travel inside a tunnel from the AP to a controller/gateway; with **local switching**, the AP places traffic onto a VLAN at the switch/site. Where to block guest → server must be positioned along the **actual data plane path**, not solely along the AP management path.

### 3.1. Boundaries that must not be conflated

1. **STA → AP:** determines wireless network joining and the link protection mechanism.
2. **AP/authenticator → AAA:** determines identity or network policy based on authentication data and granted permissions.
3. **SSID/role → VLAN/VRF:** maps traffic into a network domain; must remain consistent during roaming or AP failure.
4. **Zone → zone:** firewall/ACL decides permitted connections by source, destination, service, and context.
5. **Client → application:** the application authenticates and checks resource permissions even when the connection comes from employee Wi-Fi.
6. **Operator → AP/controller:** administrative privilege is completely separate from normal Wi-Fi usage rights.

## 4. Wi-Fi protection mechanisms to understand accurately

### 4.1. WPA2/WPA3, Personal and Enterprise

| Mechanism | Typical identity/key | Strengths | Limitations and notes |
|---|---|---|---|
| **Open Wi-Fi** | No link-layer encryption protection in standard open mode | Broad connectivity | No Wi-Fi link confidentiality; requires TLS and additional controls |
| **Enhanced Open (OWE)** | Negotiates link encryption without relying on a shared password | Helps mitigate passive link eavesdropping in certain open scenarios | **Does not authenticate infrastructure like an enterprise network**; does not replace TLS/identity |
| **WPA2-Personal (PSK)** | Shared password for an SSID/group | Simple to deploy with compatible devices | Shared secret is hard to revoke per device; depends on password quality and policy |
| **WPA3-Personal (SAE)** | SAE mechanism using a password to authenticate and establish keys | Improves protection against several weaknesses of traditional PSK | Still requires password protection, AP/controller protection, and client compatibility verification |
| **WPA2-Enterprise** | 802.1X/EAP with an AAA backend, typically via RADIUS | Can authenticate per user/device, control permissions, and revoke access | Requires server certificate validation, proper EAP method, and correct authorization |
| **WPA3-Enterprise** | Enterprise mechanism with security requirements matching the deployment mode | Supports environments with strong identity and policy management | Requirements for certificates/clients/PMF and Enterprise modes depend on standards and products |

“WPA3” should not be treated as a guarantee against rogue APs, application vulnerabilities, or traffic abused from valid accounts. **Version, compatibility mode, client configuration, firmware, and where policy is enforced** matter just as much as the mechanism name.

For enterprise networks with endpoint management infrastructure, **802.1X with EAP-TLS and proper certificate validation** is usually a strong choice for employees/managed devices. In IoT networks where devices do not support 802.1X, per-device credentials can be used where the platform supports them, while keeping IoT in a least-privilege zone.

### 4.2. PMF (Protected Management Frames)

**PMF**, associated with 802.11w in deployment documentation, protects certain **robust management frames** after association and appropriate security setup. It helps reduce the risk of spoofing certain management messages such as deauthentication/disassociation within the protected scope.

PMF **does not**:

- Encrypt every beacon or every pre-association frame.
- Prevent devices from transmitting RF interference/jamming.
- Replace RADIUS server authentication or application authorization.
- Guarantee users cannot mistakenly connect to a spoofed AP in all modes.

WPA3 profiles typically require PMF; with mixed/transition support and legacy devices, actual per-SSID and per-client requirements must be verified. **Do not say “WPA3 is enabled so connections cannot be dropped.”**

### 4.3. WEP, TKIP, WPS, and hidden SSIDs

- **WEP/TKIP** are legacy mechanisms unsuitable as default protection for new networks; avoid them except for controlled legacy isolation with a clear replacement plan.
- **WPS** can introduce additional device enrollment methods; if unnecessary, disable or restrict it according to device capability and policy.
- **Hiding the SSID** does not provide a strong security boundary. Clients still need discovery/exchange mechanisms to associate; do not use a hidden SSID in place of authentication or segmentation.
- **MAC allowlists** are useful for inventory in some contexts but are not strong authentication. MACs can be randomized/spoofed; clients may change addresses under privacy policies.

### 4.4. Which layer is a captive portal?

A captive portal typically blocks/redirects part of application access to require accepting terms, logging in, or entering a voucher. It can be used with guest Wi-Fi, however:

1. A portal **does not itself encrypt** frames on an open Wi-Fi network.
2. A polished login page **does not prove the AP is legitimate**.
3. A portal may enforce policy after the device has already received an IP; the pre-login stage still requires permission limits.
4. Some clients, apps, VPNs, and HTTPS/HSTS mechanisms behave specially when encountering redirects; compatibility testing is required.
5. A portal is an application/workflow access control, not a replacement for firewalls, isolation, and identity protection.

## 5. 802.1X/EAP: from authentication to wireless edge permissions

In an Enterprise network, the AP or WLAN infrastructure typically acts as the **authenticator**, relaying EAP exchanges between the client (supplicant) and the AAA backend; the AAA server performs policy checks.

~~~mermaid
sequenceDiagram
    participant STA as Supplicant (laptop)
    participant AP as AP / Authenticator
    participant R as RADIUS / EAP server
    participant GW as L3 gateway / firewall
    STA->>AP: Associate with Enterprise SSID
    AP->>STA: Request start of EAP/802.1X
    STA->>AP: EAP exchange per configured method
    AP->>R: Encapsulate EAP in RADIUS per AAA flow
    R-->>AP: EAP server response containing certificate when applicable
    AP-->>STA: Forward EAP server response to supplicant
    Note over STA: Client verifies CA, server identity, certificate policy
    STA->>AP: Prove credential/certificate per EAP method
    AP->>R: Forward appropriate authentication data
    R-->>AP: Auth result + assigned attributes on success
    AP-->>STA: Complete link protection / assign role permissions
    STA->>GW: DHCP/IP traffic in assigned domain
~~~

This diagram is simplified to show **trust boundaries**; the actual number and sequence of EAP messages depend on the method and platform, and it should not replace an official packet trace. Session keys and the 4-way handshake are explained only at a logical level here, not as a guide to implementing cryptographic protocols yourself.

### 5.1. EAP-TLS and mutual authentication

With **EAP-TLS**, client and server can use digital certificates for authentication per PKI design. For this model to truly deliver value:

- The client must **verify the authentication server's certificate**, trusted CA chain, and expected server identity/hostname; never click “Accept any certificate.”
- Client certificates require per-device/user provisioning, rotation, revocation, and lost-device management.
- The authentication server must validate the certificate and map it accurately to an approved identity/role.
- The system must properly handle date/time, expiration, trust-chain errors, and authentication failure conditions.
- Access still requires **authorization**: a valid contractor certificate does not automatically turn that person into an administrator.

**Different EAP methods have different security properties.** If using a password-based method, inspect the outer tunnel/server validation configuration and credential policy; do not treat every “802.1X Enterprise” mode as equivalent to EAP-TLS.

### 5.2. What happens after RADIUS Access-Accept?

A successful AAA response can contain attributes for a role, VLAN, ACL, or other policy **if the AP/controller/switch supports and is properly configured for them**. Afterward, the device enters the assigned data plane and receives an IP from the corresponding DHCP scope.

~~~text
Managed employee laptop
  -> WLAN: Company-Staff
  -> EAP-TLS validation PASS
  -> RADIUS assigns role "employee-managed"
  -> AP/controller maps to employee VLAN/zone
  -> DHCP: 10.60.10.0/24
  -> Firewall: allow approved business apps, deny admin zone
  -> Application: session + object-level authorization
~~~

The example above is a **logical pattern**, not RADIUS policy syntax. If the mapping is wrong and the laptop is placed onto the management VLAN, the fault lies in **authorization/policy enforcement**, not because “Wi-Fi was decrypted.”

### 5.3. Unauthenticated states and fail modes

You must explicitly design for when AAA/RADIUS or the network path to AAA is unavailable:

- Are new devices allowed onto the network?
- How are existing authenticated sessions handled?
- Is an isolation/restricted VLAN role used; are DHCP/DNS sufficient to display remediation instructions?
- If caching or fallback mode is allowed, what is the trust scope and lifetime?
- When AAA returns, are clients and policies updated properly?

Choosing **fail-open** indiscriminately for a privileged SSID can allow unauthenticated devices into sensitive zones. Yet full **fail-closed** can also disrupt critical services. The decision must follow the threat model, operational requirements, and failure-scenario testing.

## 6. SSID-to-zone design: a sample enterprise model

Suppose an organization manages the internal IPv4 block `10.60.0.0/16` and wants to separate:

| SSID/client type | Suggested authentication | Sample zone/VLAN | Sample prefix | Least privilege |
|---|---|---|---|---|
| `Company-Staff` | WPA2/WPA3-Enterprise, EAP-TLS where supported | Employee / VLAN 110 | `10.60.10.0/24` | Business apps, DNS, egress per policy |
| `Company-Guest` | OWE or guest onboarding/captive portal as required | Guest / VLAN 120 | `10.60.20.0/23` | Allowed Internet, no servers/management |
| `Company-IoT` | 802.1X if available; per-device credential or PPSK where supported | IoT / VLAN 130 | `10.60.30.0/24` | Only required collectors/endpoints |
| AP/controller admin | Admin identity/MFA, dedicated admin path | Management / VLAN 150 | `10.60.50.0/26` | Approved control plane only |
| Non-compliant posture or auth failed | Restricted policy where supported | Quarantine / VLAN 160 | `10.60.60.0/26` | Only remediation, required DNS/IdP |

This is an **illustrative design table**, not a mandatory configuration. It can be adjusted when a single SSID uses dynamic VLAN/role assignment from RADIUS or when multiple sites use multiple subnets for one zone. Address sources are protected by DHCP relay/scope/IPAM; the firewall must enforce policy independently of the IP a client obtains.

### 6.1. An SSID is not a complete security boundary

If two SSIDs are bridged into the same VLAN, clients can share the same L2 domain even though two network names appear. Conversely, **a single SSID** can place clients into multiple roles/VLANs via AAA/RADIUS and WLAN policy.

Ask questions about the **post-association data plane**:

1. Which VLAN/VRF and on which interface is the client mapped?
2. Which DHCP scope assigns the IP and which gateway handles L3?
3. Does east–west traffic within the same VLAN pass through a firewall?
4. Does the AP have **client isolation**? Does it apply within the same AP, same SSID, same VLAN, or across the whole fabric?
5. With central tunneling, is traffic inspected at the controller/gateway or at the access switch?
6. Does IPv6 share the same zone and enforcement policy as IPv4?

### 6.2. Client isolation works, but has limits

**Wireless client isolation / peer-to-peer blocking** can prevent or reduce direct communication between STAs through the AP within the scope supported by the product. This is useful for guests, but **does not by default prevent**:

- A Wi-Fi client connecting to a wired device on the same VLAN.
- Traffic routed through a gateway to another client's IP.
- Communication between clients attached to different APs if the policy is applied only locally.
- Attacks against the gateway, DNS, or permitted applications.
- All types of broadcast/multicast/IPv6 ND across all products.

Therefore, test **peer isolation, L2 ACLs, and inter-VLAN firewalls** across the entire system—do not just check a box on the controller and declare full isolation.

## 7. Network policy after the client is authorized

A minimal matrix:

| Source → destination | Service/purpose | Logical rule |
|---|---|---|
| Employee → internal DNS/IdP | Internal names and authentication | Narrow ALLOW to managed resolvers/endpoints |
| Employee → business API | Approved work | ALLOW per destination/service; application continues AuthZ |
| Employee → management plane | Network device administration | DENY by default; admin role only via bastion/ZTNA |
| Guest → Internet | Web/DNS per policy | Controlled egress ALLOW, appropriate logging |
| Guest → Employee/IoT/Server/Management | No business need | DENY, including IPv4/IPv6 and alternate routing paths |
| IoT → telemetry collector | Valid status/control | ALLOW per source/dest/port and identity where available |
| IoT → workstation/management | No business need | DENY by default |
| Quarantine → remediation/IdP | Updates or device enrollment | ALLOW minimal flows, clear expiry/owner |
| Admin/ZTNA → AP/controller | Controlled administration | ALLOW specific jump host, MFA, audit; DENY from guest |

**Having an IP does not mean being authorized.** An unauthorized person manually assigning an IP in the employee subnet can cause conflicts or spoofed traffic; switchports/VLANs, anti-spoofing, NAC, DHCP snooping, ACLs, and firewalls must be designed so source IP alone is never trusted.

### 7.1. Where do DHCP, DNS, and the default gateway sit in the boundary?

A Guest client might receive `10.60.20.55/23`, gateway `10.60.20.1`, and enterprise-specified DNS. That must not be used to open access to internal DNS management or data zones.

- **DHCP:** protect relay paths, switch trusted ports, scope mapping, and against rogue DHCP; wrong DHCP gateway/DNS options can steer clients onto unintended paths.
- **DNS:** control allowed resolvers, split-horizon DNS, and private record access; a DNS answer does not itself grant network permission.
- **IPv6:** RA/SLAAC can assign addresses without going through DHCPv4, requiring an IPv6 firewall, RA Guard where appropriate, and blocking route bypasses.
- **mDNS/SSDP/multicast:** discovery on Wi-Fi (printers, Chromecast, IoT) may require an approved service gateway. Opening broad multicast between zones for convenience can increase service exposure surface.

### 7.2. Guest Wi-Fi must be isolated in both directions

Do not just test that “guest cannot ping server.” Verify:

- Guests cannot establish TCP/UDP to internal applications outside the allowlist, over both IPv4 and IPv6.
- Servers/Employees cannot arbitrarily initiate sessions to guests unless policy permits.
- Guest Internet traffic does not unexpectedly traverse enterprise VPN tunnels or unisolated internal proxies.
- DNS, captive portal, authentication, and required exceptions do not create broad access paths to the management plane.
- Guest clients cannot reach **AP/controller management IPs** or alter DHCP/DNS configuration.

ICMP echo may be blocked separately, so **a failed ping does not prove all TCP/UDP is denied**. Test actual approved services and ports, backed by firewall logs and connection outcomes.

## 8. Client types and the limits of a single shared policy

### 8.1. Employees and managed devices

Employee networks should tie user or device identity to the access session. With EAP-TLS, PKI/MDM can support certificate issuance, Wi-Fi profiles, and server certificate validation on managed endpoints.

Recommendations:

- Do not allow clients to choose **not validating the RADIUS certificate** just for easy connectivity.
- Separate ordinary employee permissions from admin permissions; do not treat a “staff” SSID as system-wide admin privilege.
- Use verified device compliance/posture where policy requires, without treating a single check as permanent permission.
- Restrict internal connectivity by application and identity; retain appropriate audit logs.

### 8.2. BYOD and contractors

Personal/contractor devices may not qualify for enterprise device certificates or MDM. You can provide **separate onboarding**, time-bound credentials, an authentication portal, or VPN/ZTNA to specific applications. Do not lump them with managed employees by default just because they know a shared Wi-Fi password.

Define **which services, for how long, and on which device** the user may use, and revoke access when the contract expires. Avoid over-collecting personal information from BYOD devices.

### 8.3. IoT/legacy devices

Some IoT devices do not support EAP-TLS/WPA3, requiring WPA2-Personal or another credential mechanism. Risk mitigation:

1. Place IoT only into a **dedicated zone with default-deny east–west**.
2. Prefer per-device or small-group credentials if the AP/controller supports **PPSK/DPSK/MPSK**; features and mapping depend on the vendor.
3. Restrict devices solely to authorized collectors, brokers, DNS/NTP, and update endpoints.
4. Inventory firmware, owner, replacement timeline, MAC randomization/device policy, and revocation capability.
5. Do not let lack of WPA3 support become a reason to lower protections for the entire employee network.
6. Maintain a plan to replace devices that no longer receive security updates.

**Private/individual PSKs** make revocation and classification easier than a shared PSK, though the secret itself can still leak or be shared; they do not replace device identity at the application or firewall.

### 8.4. Guests and captive portals

Guests typically do not need access to the corporate LAN. Configuration should prioritize permitted Internet egress, verified client isolation, limiting internal service discovery, protecting the portal, and safeguarding personal data. Captive portals can use vouchers/terms, but **WPA/OWE and HTTPS** still require independent evaluation.

In high-density guest environments (conferences, schools, airports), watch for heavy NAT, per-IP rate limits that can block legitimate users, and ensure DHCP pools/IPv6 have sufficient capacity.

## 9. How does the wireless security boundary relate to radio/roaming?

### 9.1. Physical boundaries are always imperfect

Wi-Fi signals can leak beyond doors, walls, or campuses. Limiting transmit power/antenna direction, AP planning, and coverage measurements can reduce unnecessary exposure, but **do not guarantee RF limits match physical fences**.

Do not turn power down excessively just to feel “secure”: clients may increase retries/roaming, degrade service quality, or latch onto stronger rogue APs. RF optimization must balance coverage, capacity, interference, and security simultaneously.

### 9.2. Roaming across multiple APs

Clients move from one BSSID to another within the same ESS. Roaming-related features (such as 802.11k/v/r mechanisms where supported) can help locate suitable APs or reduce reauthentication overhead.

However, roaming introduces boundary checks:

- Does the new AP enforce the **same identity/role/VLAN policy** as the old AP?
- Is session/authentication state transferred or properly reauthenticated?
- Are there cases of roaming **across sites/VLANs** causing IP, DHCP, or route changes?
- When AAA is lost, does a roaming client fail-open into a privileged role or fail-closed as designed?
- Does switching APs change the path through controllers, firewalls, and IDS/IPS?

Do not apply a single fast-roaming configuration to all IoT devices if they do not support it. Especially for legacy clients, a separate SSID with narrow permissions may be needed rather than lowering general security settings.

### 9.3. Capacity, interference, and RF-layer DoS

Wi-Fi issues can stem from too many clients, co-channel interference, electronic equipment, misconfigured APs, or jamming behavior. Not every drop in connectivity is an attack.

Defensive tools can monitor **channel utilization, retries, noise floor, association failures, and deauth events**. PMF helps defend against certain spoofed frames but **does not prevent RF jamming**. When seeing many disassociations, correlate RF metrics and connection reasons rather than concluding from a single counter.

## 10. Threat modeling: paths across boundaries

| ID | Risk scenario | Challenged boundary | Signals/verification sources | Defensive controls |
|---|---|---|---|---|
| W01 | **Rogue AP** plugged into enterprise LAN port | Wired access → wireless edge | AP inventory, switchport/802.1X, WIDS, and physical check | NAC/port policy, inventory, authorized handling of unknown devices |
| W02 | **Evil twin** advertising a lookalike SSID | RF → client trust | Client profile/cert validation, new AP alerts | EAP server certificate validation, user guidance |
| W03 | Client accepts invalid RADIUS certificate | STA → AAA identity | EAP failure/unknown server, supplicant config | PKI, pinned expected server identity, MDM policy |
| W04 | Shared PSK distributed outside scope | Link access → zone membership | Multiple unknown devices, credential lifecycle | EAP-TLS/per-device credentials, rotation, NAC, segmentation |
| W05 | Guest SSID mapped to wrong employee VLAN | AP/controller → L2/L3 | Lease subnet, role/VLAN logs, firewall path | Config review, dynamic VLAN tests, cross-zone deny |
| W06 | Client isolation enforced only within one AP | Peer-to-peer/L2 | Test clients on two APs, wired peer in same zone | L2 ACL/fabric enforcement, firewall when routed L3 |
| W07 | Management plane reachable from guest | Client → AP/controller | TCP/HTTPS connections to admin interfaces | Admin VRF, management ACL, MFA, audit |
| W08 | Compromised IoT accesses data zone | IoT → trusted services | Flow logs, DNS anomalies, EDR/IDS | IoT zone, destination allowlist, service auth |
| W09 | Unexpected IPv6 RA/route creates bypass | Wi-Fi → L3 security | A/AAAA, RA, routes, IPv6 counters | RA Guard where appropriate, IPv6 ACL/firewall |
| W10 | Captive portal treated as WPA replacement | Guest RF → session | TLS/captive portal behavior, WLAN config | OWE/WPA where appropriate, HTTPS, guest restrictions |
| W11 | Forged deauth/disassoc or RF interference | Management frames / availability | Deauth reason, RF utilization, retries | PMF where supported, RF monitoring, site investigation |
| W12 | Roaming to AP configured with different role | AP1 → AP2 trust | RADIUS accounting, controller role change | Policy sync, positive/negative roaming tests |
| W13 | Rogue DHCP/DNS assigns wrong gateway/resolver | L2 access → core services | DHCP offer, DNS resolver, rogue server logs | DHCP snooping, trusted ports, DNS policy |
| W14 | AP firmware/controller credentials compromised | Control plane → multiple SSIDs | Admin audit, firmware alerts, config changes | MFA/RBAC, patching, management isolation, backup |
| W15 | Shared proxy/NAT masks client identity | WLAN → logging/SIEM | Multiple clients sharing IP, missing session ID | Correlate AAA/lease/controller with privacy controls |
| W16 | Direct access to apps despite hidden DNS/SSID | Network → application/data | Firewall/WAF logs, direct IP route | Segmentation, AuthN/AuthZ, independent source checks |

**Do not turn every indicator into an “under attack” label.** For example, a new AP appearing could be a neighbor's device; frequent deauths could be weak signal or client firmware; IoT DNS traffic could be a buggy device retrying. Analyze context, ownership, and evidence before reacting.

### 10.1. Rogue AP vs. evil twin

- **Rogue AP** usually refers to an AP unauthorized by the organization that connects to or impacts protected infrastructure; risk is high if it opens an uncontrolled path into the wired network.
- **Evil twin** is an AP spoofing or mimicking a network that clients trust as legitimate; it may aim to trick users into associating or entering credentials.
- An AP **not in inventory** is not automatically a wired rogue: it may belong to a neighboring business. Evidence of **connectivity, location, ownership, and behavior** is required.
- Do not transmit deauths or automatically attack neighboring APs to “counter rogues” without authorization; active WIPS mechanisms can cause disruption and require legal/radio-regulatory assessment.

### 10.2. Incident handling by trust boundary

~~~mermaid
flowchart TD
    A["Alert or user error report"] --> B{"RF or authentication?"}
    B -->|"RF / association"| R["Check AP health, channel, RSSI, retries, PMF events"]
    B -->|"Auth / AAA"| E["Check EAP/RADIUS, server cert, role mapping"]
    R --> C["Correlate AP/BSSID, client, time, and site"]
    E --> C
    C --> D{"Assigned IP in correct zone?"}
    D -->|"No"| H["Check VLAN, relay, DHCP scope, RA"]
    D -->|"Yes"| F["Check DNS, firewall, routing, app authorization"]
    H --> G["Isolate root cause and make approved change"]
    F --> G
    G --> T["Regression testing + monitoring + rollback if needed"]
~~~

## 11. Management plane: an easily overlooked boundary

Anyone with admin rights on a controller/AP can change SSIDs, lower encryption levels, switch VLANs, create admin accounts, swap RADIUS servers, or export sensitive data. Therefore, securing the control plane is no less important than WPA.

### 11.1. Protection principles

1. **Place AP/controller management in a dedicated zone**, open only to approved management/automation systems.
2. Use MFA and RBAC/least privilege for admin accounts; separate read-only/operations/security admin roles.
3. Do not expose AP management interfaces directly to guest Wi-Fi or the Internet without a protected access solution.
4. Manage certificates, credentials, and AP/controller join keys; rotate them and revoke them when devices are lost.
5. Update firmware/OS in a controlled manner; test WPA/EAP/PMF compatibility with clients before broad rollout.
6. Back up WLAN configuration, AAA mappings, VLANs, and policies, and retain diffs/audits for every change.
7. Verify APs/controllers still enforce policy when cloud management connectivity is lost.
8. Protect AP–controller control/data channels per vendor design; **do not assume every tunnel encrypts and authenticates all traffic by default**.

### 11.2. Control-plane topology changes where blocking occurs

| Deployment | Possible client data path | What must be verified |
|---|---|---|
| **Local bridging** | AP → switch VLAN/site gateway | Trunk allowed VLANs, L2/L3 ACLs, DHCP relay, local firewall |
| **Central tunneling** | AP → WLAN controller/tunnel gateway → core | Tunnel endpoint, encryption/auth where applicable, role and firewall at breakout |
| **Cloud-managed AP** | Management via cloud; client data may break out locally or via tunnel | Separation of control plane from client traffic, dependency on cloud loss |
| **Distributed/fabric WLAN** | Traffic is role-tagged and enforced at multiple nodes | Policy synchronization, roaming/role consistency, traffic bypass |

Do not infer from the name “cloud-managed” that all guest packets are sent to the cloud. Different platforms route data differently; verify the **actual packet path** when drawing DFDs and placing firewalls.

## 12. Observing and monitoring the Wi-Fi boundary

### 12.1. Useful data sources

| Source | Fields/metrics | Used to detect |
|---|---|---|
| **AP/RF telemetry** | SSID, BSSID, radio, channel, RSSI/SNR, retries, association/deauth counts | Coverage issues, interference, certain RF anomalies |
| **802.1X/RADIUS** | Result, EAP method, server identity, policy ID, assigned role/VLAN, reason code | Bad auth, certificate errors, wrong role mapping |
| **WLAN controller** | Client session, AP change/roam, role, tunnel state, policy version | Cross-privilege roaming, inconsistent AP configs |
| **DHCP/DNS** | IP lease interval, VLAN/VRF, resolver, DNS query errors | Wrong subnet assignment or DNS failure |
| **Firewall/NGFW** | Zone, source/dest, action, rule hits, session state | Cross-zone blocks/allows and direct access |
| **IDS/IPS/WIDS/WIPS** | Signature, sensor/PoP, severity, source evidence | Investigating anomalous network/WLAN behavior, not just alert counts |
| **Application/IdP** | Login success/failure, MFA, 403/429, business permissions | Abuse after Wi-Fi has allowed connectivity |
| **Change/audit logs** | Operator, timestamp, WLAN/VLAN/AAA diffs | Finding misconfigurations causing outages or over-permissive access |

### 12.2. Privacy and client identification

Wireless telemetry can contain MACs (including randomized MACs), usernames, certificates, IP leases, AP locations, movement durations, or signal levels. This can be sensitive user information. Collect only what is needed for security/operations, restrict access and retention, synchronize clocks, and audit lookups.

**A MAC is not a fixed user ID**, especially when clients enable private/randomized MACs. To investigate, responsibly correlate evidence across RADIUS sessions, lease times, AP associations, and firewall logs; do not claim exact identity solely from a single MAC in one log.

### 12.3. Success metrics for Wi-Fi policy

Do not evaluate purely by “number of APs detected” or “number of blocks.” Metrics should include:

- Authentication success rate for legitimate devices by SSID and EAP method.
- Correct role/VLAN assignment rate, post-authentication DHCP/DNS errors.
- Count of guest → management/server connections denied as designed and legitimate accesses succeeding.
- Verified rogue/evil twin events, not merely matching SSID names.
- Roaming success, latency, packet loss, client retries, impact of WPA/PMF changes.
- Alerts for admin config drift, outdated firmware, RADIUS/tunnel unavailability.
- False positives from WIDS/WIPS or NAC disconnecting legitimate users/IoT.

## 13. Safe observation practice and boundary verification

Perform these only on devices/networks you manage or are authorized to test. Exercises focus on **reading configuration and testing permissions**, without using tools to create rogue APs, send deauthentications, or capture others' traffic.

### 13.1. Read-only commands on Windows

~~~powershell
# View current WLAN connection: SSID, BSSID, radio, signal...
netsh wlan show interfaces

# View configured network interfaces, IP, gateway, and DNS.
Get-NetIPConfiguration
Get-DnsClientServerAddress

# View current IPv4/IPv6 routes without modifying the system.
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias
~~~

Commands can show which SSID/BSSID you are attached to, but **do not prove the AP is legitimate or that the RADIUS certificate was verified**. Some fields also depend on the driver and Windows version. Do not paste raw logs containing internal addresses/identities into public channels.

### 13.2. Read-only commands on Linux

~~~bash
# List wireless interfaces only, if the system has the iw utility.
iw dev

# Check the actual IP addresses and routes in use.
ip -br address
ip -4 route show
ip -6 route show

# Check resolvers if the machine uses systemd-resolved.
resolvectl status
~~~

Not every Linux system has `iw` or `resolvectl` installed. These commands do not capture others' packets and do not alter WLAN policy. For enterprise laptops, **controller/RADIUS logs** are still needed to confirm the assigned role and VLAN.

### 13.3. Sample policy specification template (not product configuration)

~~~yaml
# Pseudo-policy for architecture review; has no effect configuring APs/firewalls.
wirelessNetwork:
  ssid: Company-Guest
  expectedProtection: OWE-or-approved-guest-onboarding
  clientIdentity: guest-session-when-available
  dataPlane:
    zone: guest
    vlan: 120
    ipv4Prefix: 10.60.20.0/23
    ipv6Policy: explicit-guest-only
  access:
    allow:
      - approved-dns
      - approved-internet-egress
    deny:
      - employee-zone
      - iot-zone
      - server-zone
      - management-zone
  peerIsolation:
    required: true
    validation: cross-ap-and-wired-peer-tests
  management:
    adminFromGuest: false
    auditRequired: true
  verification:
    - guest-successfully-reaches-approved-public-service
    - guest-cannot-reach-internal-services
    - ipv6-does-not-bypass-segmentation
    - captive-portal-not-treated-as-link-encryption
~~~

**This is a specification for discussion**; do not copy it into a WLAN controller or firewall as an executable config file. Verify how your product maps SSIDs/VLANs/roles, supports OWE and client isolation, and handles the actual data path before writing active policies.

### 13.4. Positive and negative test matrix

| ID | Test case | Expected result | Evidence to collect |
|---|---|---|---|
| P01 | Managed laptop connects to `Company-Staff` | EAP/cert PASS, correct employee role and DHCP scope | Supplicant + RADIUS + controller + lease logs |
| N01 | Laptop presented untrusted RADIUS server cert | Auth fails per policy; does not silently accept | Endpoint policy and RADIUS failure reason |
| P02 | Guest connects to `Company-Guest` | Receives guest IP/DNS and Internet per policy | WLAN session, DHCP, firewall egress |
| N02 | Guest attempts server/management via IPv4 | Denied per rule | Firewall log/connection result |
| N03 | Guest attempts same target via IPv6 | No bypass path created | RA/IPv6 routes, firewall logs |
| N04 | Two guests on different APs attempt peer traffic | Denied per selected isolation scope | AP policy, connection result |
| N05 | Guest accesses AP/controller admin endpoint | Denied access | Management ACL + audit |
| P03 | Approved IoT sends telemetry | Reaches only valid collector/broker | Role, lease, allow rule, application result |
| N06 | IoT attempts workstation or data zone | Denied | Inter-zone firewall/ACL logs |
| P04 | Employee roams to another AP | Retains right role/segmentation, apps keep working | WLAN roam, RADIUS accounting, data-plane path |
| N07 | Auth server unavailable in lab | Fail mode behaves as designed, does not open admin role | Test plan, policy, and logs |
| P05 | Admin via approved management channel | MFA/role works, audited | IdP, controller audit |
| N08 | Normal Wi-Fi user attempts WLAN administration | No permission to alter SSID/AAA/VLAN | RBAC/admin audit |
| P06 | WPA/PMF change on canary AP | Compatible clients keep working, errors logged | Authentication, retry/roaming metrics |

In “deny” tests, verify **the target actually works on a permitted path**; if the target server is down, a connection timeout does not prove the firewall blocked it properly. Include a positive control from an authorized role and observe rule hits/actions at the enforcement point.

## 14. WLAN deployment and hardening process

### Step 1 — Map trust boundaries along real flows

Collect SSIDs, APs, BSSIDs, coverage, uplink cables, VLANs/trunks, gateways, controllers, AAA/RADIUS, DHCP/DNS, firewalls, applications, Internet egress, and cloud management. Document the **data path** separately from the **management path**.

### Step 2 — Classify users and devices

Separate managed employees, BYOD, contractors, guests, IoT, admins, and non-compliant posture devices. Each group needs an owner, onboarding method, credential lifecycle, and list of permitted services.

### Step 3 — Choose link protection and identity mechanisms

Evaluate WPA3/WPA2 Enterprise with EAP-TLS for managed devices, OWE/guest policy where appropriate, and separate approaches for IoT/legacy. Check server certificate validation, PMF, WPA3 transition mode, and WPS; never weaken global settings just to let one legacy client connect.

### Step 4 — Map zones and enforce permissions

Create SSID/role mappings to VLAN/VRF/subnets, appropriate DHCP/DNS, and **default-deny** firewalls between zones. Define local switching/central tunneling, client isolation scope, and IPv6 paths. Lock down the management plane.

### Step 5 — Observe and test before expanding

On a canary AP/site, run positive/negative tests, roaming, AAA loss, controller loss, VPN/DNS changes, certificate expiration, and firmware/client differences. Do not use association success as a proxy for authorization success.

### Step 6 — Roll out with measurement and rollback

Limit change blast radius, back up policies/configs, have owner approval and rollback criteria (rising auth failures, role drift, guest reaching internal, IoT disconnects, roaming degradation). Monitor for at least a full relevant business cycle, not just a few minutes after changing settings.

### Step 7 — Continuous review

Audit rogue/unknown APs, firmware, certificates, credentials, stale SSIDs, management permissions, RADIUS policies, DHCP pools, IPv6, and access logs. When opening offices, onboarding contractors, or adding IoT devices, review boundaries before broadcasting SSIDs or changing VLANs.

## 15. Case study: one wrong SSID impacts many systems

**Context:** A two-story building has 14 APs, one controller, and two SSIDs: `Office-Staff` and `Office-Guest`. Employees use EAP-TLS; guests use guest onboarding. A configuration change enabled the Guest SSID on floor 2 APs, but accidentally mapped it to VLAN `110` (Employee) instead of `120`. The firewall currently allows Employee access to several business APIs. Additionally, a group of IoT devices still uses a shared Wi-Fi password, and monitoring receives many deauth events around noon.

**Synthetic observations:**

| Observation | Question to ask |
|---|---|
| Floor 2 guest receives IP `10.60.10.77/24` instead of `10.60.20.0/23` | Is the fault in the portal, DHCP, AP/controller mapping, or relay? |
| Floor 1 guests still get the correct guest subnet | Is policy applied locally per AP/site or is there configuration drift? |
| Some TCP connections to business APIs succeed | Is the firewall classifying by the misassigned zone, or does the API still enforce AuthZ? |
| Wi-Fi sees many deauth events | Due to roaming, RF, firmware, or forged frames? How far does PMF help? |
| An IoT device does not support WPA3 | Should all employees be downgraded or should IoT be isolated? |
| Employees receive wrong RADIUS certificate warnings | How should this be handled without encouraging users to skip validation? |

**Practice questions:**

1. Draw at least **five trust boundaries** from a guest phone to the business API and mark where the mapping went wrong.
2. Why does a successful portal login or an SSID named `Office-Guest` not prove the device is in the guest zone?
3. Which data should be investigated to determine whether the fault lies at the AP/controller, RADIUS, VLAN, relay, or DHCP?
4. Design three **positive** tests and three **negative** tests for the rollback process.
5. If IoT devices do not support EAP-TLS/WPA3, propose a solution that reduces blast radius without weakening employee security.
6. How should the deauth events be explained and investigated before concluding there is an attacker?

**Reference guidance:**

- Trust boundaries: phone ↔ radio/association, AP ↔ WLAN role, role ↔ VLAN/SSID data path, VLAN ↔ DHCP/gateway/firewall, gateway ↔ business API AuthN/AuthZ. A VLAN mistake on floor 2 APs can cause guests to be treated like employees at the network layer if policy checks source based on that mapping.
- Verify **actual role and VLAN per client session** on the controller, AP profile/group, trunk allowed VLANs, DHCP lease/relay, and traffic firewall zone. A guest portal does not perform employee EAP-TLS authentication and does not itself enforce all ACLs.
- Seeing IP `10.60.10.77` in the employee /24 is evidence worth investigating, but does not itself prove every API suffered unauthorized access. Check application authorization on each endpoint and access logs.
- Positive: Employees still receive employee role and can work; Floor 1/2 guests receive the guest subnet; approved IoT sends telemetry properly. Negative: Guests cannot reach Employee/Server/Management via IPv4, guests cannot bypass via IPv6, regular Wi-Fi users cannot administer controller/APs.
- Keep IoT on a dedicated SSID/zone, use per-device credentials if supported, allow only collectors/minimal endpoints, and plan firmware upgrades/device replacement. Do not weaken `Office-Staff` global settings.
- Analyze timestamps, BSSID, RSSI, roaming, channel, disassociation reason codes, PMF status, and controller firmware. **Many deauths do not automatically mean spoofing**; PMF does not protect against all RF disruptions.

## 16. Wi-Fi security boundary review checklist

- [ ] Identified RF scope, AP/controller types, SSIDs/BSSIDs, data plane, and management plane.
- [ ] Distinguished association, authentication, authorization, DHCP/IP, and application permissions.
- [ ] Do not rely on hidden SSIDs, MAC allowlists, captive portals, or assigned IPs as proof of strong authentication.
- [ ] Managed employees use 802.1X/EAP-TLS and **verify server certificates** where aligned with policy/infrastructure.
- [ ] WPA2/WPA3/OWE, PMF, WPS, and client compatibility are chosen per device group.
- [ ] Legacy IoT has its own zone and permissions; global employee protections are not lowered to support it.
- [ ] SSID/role-to-VLAN/VRF mappings, DHCP scopes, DNS, and IPv4/IPv6 are tested end-to-end.
- [ ] Rules for guest → employee/server/management and IoT → data zone deny as needed, not just separate subnets.
- [ ] Client isolation is tested on the same AP, across APs, against wired peers, and across inter-VLAN routing.
- [ ] Protected the AP/controller control plane, RADIUS/IdP, admin UI, firmware, and WLAN policy modification permissions.
- [ ] Clear plan exists for AAA/controller failures, roaming, and session/role handling during failover.
- [ ] DHCP snooping, RA Guard, DNS policy, and IP anti-spoofing are evaluated for the access layer.
- [ ] Correlated telemetry exists across RADIUS, WLAN, DHCP, firewall, DNS, WIDS/IPS, and applications.
- [ ] Do not treat every unknown AP as a wired rogue, every deauth as an attack, or PMF as an anti-jamming solution.
- [ ] Do not actively jam/deauth or investigate third-party APs outside authorized scope.
- [ ] Positive/negative test matrix, canary rollout, change review, rollback, and drift checks are in place.
- [ ] Logs involving MACs, identities, AP locations, and sessions are protected under privacy policy.

**Remember:** **Wi-Fi is a network entry point over a wireless medium; an SSID name or password alone never creates a sufficiently strong trust boundary.** A secure design must properly connect **link protection → authentication and permissions → zone/VLAN/VRF → DHCP/DNS → firewall → application**, while protecting the management plane, observing changes, and testing unauthorized access paths.
