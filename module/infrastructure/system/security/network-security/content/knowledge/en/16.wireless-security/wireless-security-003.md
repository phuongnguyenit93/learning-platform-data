# WPA2 and WPA3: protecting Wi-Fi connections through authentication, encryption, and network segmentation

## 1. Why understand WPA2 and WPA3?

**Wi-Fi Protected Access 2 (WPA2)** and **Wi-Fi Protected Access 3 (WPA3)** are generations of security mechanisms for Wi-Fi networks that define authentication methods, key establishment, and protection of wireless data exchanges. They help reduce the risk of nearby eavesdropping, unauthorized network access, or spoofing of certain control messages. However, the level of protection depends on **Personal/Enterprise mode, AP and client configuration, authentication method, governance policies, and defense layers behind Wi-Fi**.

Imagine an office with:

- An SSID `Corp` for employee laptops accessing internal systems.
- An SSID `Guest` for visitors, Internet-only.
- An SSID `IoT` for printers, conference-room TVs, and sensors.

If all devices use a single shared Wi-Fi password and land in the same VLAN, one device leaking the password can gain network paths to many other assets. Upgrading from WPA2 to WPA3 can improve **authentication and wireless link protection**, yet **does not automatically create Guest/IoT/Production segmentation**, nor does it replace firewalls, NAC, VPN/ZTNA, IDS/IPS, or application authorization.

> **Overarching principle:** WPA2/WPA3 primarily protect the **wireless link between a device and an access point**. Once a device is on the network, **NAC, identity, VLAN/role, firewall, TLS/mTLS, and application authorization** determine which resources it may access.

### Learning objectives

After this lesson, learners can:

1. Distinguish WPA2-Personal, WPA2-Enterprise, WPA3-Personal, WPA3-Enterprise, and open networks using **Enhanced Open (OWE)**.
2. Explain at an architectural level **PSK, SAE, 802.1X/EAP, the 4-way handshake, session keys, and PMF**.
3. Identify the strengths, weaknesses, and limitations of WPA3 relative to WPA2 without assuming WPA3 eliminates all risks.
4. Design enterprise Wi-Fi with appropriate authentication, segmentation, monitoring, and device compatibility.
5. Plan safe transitions and testing before disabling WPA2 or changing SSIDs.

## 2. Components in a Wi-Fi connection

| Component | Function | Security notes |
|---|---|---|
| **Station (STA)** | Laptop, phone, or IoT client using Wi-Fi | Must validate AP/policy; keep drivers and OS updated |
| **Access Point (AP)** | Provides BSS and connects clients to the distribution system | May be managed by controller/cloud; must protect config permissions |
| **SSID** | Broadcast/configured network name | Names can collide with other networks; **not proof of AP identity** |
| **BSSID** | Radio identifier tied to a BSS, typically expressed as a MAC | Can be spoofed; should not be relied on alone to trust an AP |
| **Authentication server / RADIUS** | Receives Enterprise 802.1X/EAP authentication requests | Must protect channel and authenticate server identity |
| **Authenticator** | AP or network system controlling access | Enforces EAP/802.1X decisions, roles/VLANs/ACLs when supported |
| **Controller / cloud management** | Manages APs, policies, certificates, roaming, and telemetry | Critical control plane; protect with MFA/RBAC and audit |
| **DHCP/DNS/IPAM** | Assigns addresses, resolves names, and manages IPs | Assigned IP does **not** replace user/device identity |
| **Firewall / segmentation** | Restricts flows between zones and to internal services | Required after the user successfully connects to Wi-Fi |

In the 802.11 standard, **AP discovery, link-layer authentication, and association** differ from **Enterprise user or certificate identity verification**. In particular, “open system authentication” at the 802.11 step does not mean backend applications have authenticated the user.

### 2.1. Milestones of a connection session

```mermaid
flowchart LR
  D[Discovery: find SSID / BSSID] --> N[Select AP and security parameters]
  N --> A[802.11 authentication / association]
  A --> K[Establish key material: PSK, SAE, or 802.1X]
  K --> H[4-way handshake and install keys]
  H --> E[Protected data exchange]
  E --> P[Network and application permissions]
```

In practice, **SAE authentication** has steps integrated into the 802.11 authentication process and occurs before association completes; EAP/802.1X follows the Enterprise flow after the appropriate Layer-2 connection step. The diagram depicts **logical stages**, not an identical detailed message sequence for every mode.

## 3. WPA2-Personal: shared password and PSK

**WPA2-Personal** commonly uses **Pre-Shared Key (PSK)**. Administrators configure a Wi-Fi passphrase; provisioned devices use it and the SSID to derive key material. With the common passphrase method, WPA2-PSK uses a PBKDF2-HMAC-SHA1 key derivation function per specification to produce a 256-bit PSK.

Key points:

- **SSID and passphrase both feed into PSK derivation** per standardized procedure. Changing the SSID changes the derived key, but does not substitute for a strong password.
- Many devices can know the **shared Wi-Fi password**; revoking one device's access may require changing the password on all others if no separation mechanism exists.
- Each client still uses **unique session keys** after proper key establishment. Sharing a passphrase does not mean all unicast frames for all clients are encrypted under the same session key.
- Anyone knowing the shared password can join the network unless other controls block them; WPA2-PSK does not automatically bind permissions to a specific employee identity.

### 3.1. Major weakness of weak passphrases

In WPA2-Personal, legitimately observed handshake authentication data can enable **offline password guessing** if the passphrase is weak. This differs from having to try each candidate by re-authenticating against the AP.

Therefore, a **long, random, non-reused password** is essential. Never use a company name, phone number, address, or guessable pattern as a Wi-Fi password; rotate passwords when exposure is suspected, when unintended devices gained access, or per lifecycle policy.

Do not conclude that using WPA2-Personal means a network is compromised: with good configuration and a strong password, WPA2-CCMP remains a widely used protection mechanism for many environments. Upgrade decisions must consider **risk level, client WPA3 support, and transition plans**.

### 3.2. PSK and identity

With a shared SSID, merely knowing the passphrase **does not prove**:

- The device belongs to the organization.
- The person using the device is a legitimate employee.
- The device meets MDM/EDR/patch requirements.
- The user has permission to access databases, intranets, or system administration.

That is why sensitive enterprise networks typically use **WPA2/WPA3-Enterprise with 802.1X**, segmentation, and device/user identity—or add identity-aware controls at the access layer if Enterprise cannot be deployed uniformly.

## 4. WPA2-Enterprise: 802.1X, EAP, and individual identity

**WPA2-Enterprise** uses the **IEEE 802.1X** framework combined with **EAP** methods and typically **RADIUS** to authenticate devices/users per organizational policy. Instead of a single SSID-wide shared Wi-Fi password, devices can use certificates or individual credentials depending on the chosen EAP method.

Roles:

1. **Supplicant:** 802.1X software on the laptop or device.
2. **Authenticator:** AP/controller or network device controlling connectivity.
3. **Authentication server:** RADIUS/EAP system verifying credentials and returning a decision.

```mermaid
sequenceDiagram
  participant STA as Laptop / Supplicant
  participant AP as AP / Authenticator
  participant AAA as RADIUS / EAP Server
  STA->>AP: Connect to Enterprise SSID
  AP->>AAA: Relay EAP exchange via AAA mechanism
  AAA-->>STA: Server info to verify via appropriate EAP
  STA-->>AAA: Client auth proof per EAP
  AAA-->>AP: Access-Accept / Reject and key/policy info
  AP->>STA: Complete 4-way handshake if accepted
  STA->>AP: Encrypted Wi-Fi traffic
```

The diagram shows logical relationships: EAP is encapsulated across the AP/RADIUS, not that the client has direct IP reachability to RADIUS at all stages. Exact steps depend on **EAP method, OS, 802.1X configuration, and AAA deployment**.

### 4.1. EAP-TLS and certificate verification

**EAP-TLS** uses TLS and certificates as configured; in the common mutual-authentication model, both server and client are verified via digital certificates. This reduces reliance on shared Wi-Fi passwords, though security effectiveness requires:

- Installing approved **CAs/trust anchors** and pinning the **expected EAP/RADIUS server identity**.
- Not letting users click “accept any certificate” or disable server certificate checks.
- Issuing, storing, rotating, and revoking certificates and private keys across the device lifecycle.
- Using MDM/PKI or controlled enrollment to prevent copying credentials onto unauthorized devices.
- Designing permission groups by user/device and posture, not merely “certificate not expired.”

Password-based methods inside an EAP tunnel, such as some PEAP configurations, have different characteristics/risks than EAP-TLS and require separate review. **Not every configuration labeled “Enterprise” automatically provides equal authentication, phishing resistance, and key management.**

### 4.2. RADIUS does not replace application authorization

RADIUS can return the authentication result and certain role/VLAN/ACL attributes where supported. After the client lands on the employee VLAN, applications must still authenticate/authorize specific operations.

An employee authenticated via EAP-TLS does not automatically have permission to access Production databases. Designs should combine **dynamic VLAN/role, firewall, VPN/ZTNA, application IdP, and audit**.

### 4.3. Protecting the AAA channel and private infrastructure

802.1X/EAP does not mean all messages between AP and RADIUS are encrypted end-to-end by traditional RADIUS. Consider **network segmentation between authenticators and AAA**, RADIUS secrets/policies, using **RADIUS over TLS (RadSec)** where supported, HA, time sources, and failure-event monitoring.

If AAA is unavailable, the organization must choose **fail-open/fail-closed or a restricted VLAN** per business requirements; unauthenticated clients should never unconditionally receive sensitive internal network privileges.

## 5. WPA3-Personal: SAE replaces the traditional PSK handshake

**WPA3-Personal** replaces WPA2-Personal's PSK-based authentication mechanism with **Simultaneous Authentication of Equals (SAE)**, a password-authenticated key exchange mechanism in the **Password-Authenticated Key Exchange (PAKE)** family.

Two devices knowing the same password use SAE to prove possession of the secret and establish session key material without directly transmitting the password over the air. SAE's design reduces the feasibility of **offline password guessing from a single captured handshake** compared to WPA2-PSK, and supports **forward secrecy** of session key material under proper assumptions and implementations.

### 5.1. Core comparison of PSK and SAE

| Criterion | WPA2-Personal / PSK | WPA3-Personal / SAE |
|---|---|---|
| How password is used | PSK derived from passphrase/SSID or configured directly per spec | Password used in an authenticated SAE exchange |
| Risk of offline password guessing from handshake | Concern when passphrase is weak | Significantly reduced in properly implemented SAE |
| Forward secrecy | Lacks the same property as SAE if long-term PSK is exposed | SAE is designed to provide session forward secrecy |
| Single shared password | Possible | **Still possible**; SAE does not itself issue per-person identities |
| Legacy devices | Widely supported | Requires WPA3-SAE capable client/AP |
| PMF | Can be supported or required per specific config/certification | **Mandatory in WPA3-Personal mode** |
| Password quality | Very important | Still very important, especially given password sharing/leakage |

**Do not conclude “SAE makes weak passwords acceptable.”** While SAE resolves some PSK limitations, guessable or shared passwords still harm access security. Anyone **knowing the password** can be a valid Wi-Fi-layer member unless access policy adds another authentication layer.

### 5.2. SAE is not certificate-based device authentication

WPA3-Personal remains **password-based** by default. It does not itself:

- Issue an unforgeable individual identity.
- Prove a device is managed and compliant.
- Grant/revoke per-user access when everyone shares the same password.
- Replace 802.1X/EAP-TLS in environments requiring individual identity.

Deployments may add **per-device/per-user passwords** (*PPSK/DPSK*, vendor-dependent), DPP/SAE-PK, or other policies, but you must evaluate **actual features and authentication evidence**, not infer from the WPA3 label.

## 6. How does SAE work conceptually?

You do not need to master detailed elliptic-curve arithmetic to design Wi-Fi architecture; you need to understand that **session key material is not simply a fixed copy of the password**.

Conceptually:

```mermaid
sequenceDiagram
    participant C as SAE-capable client
    participant A as SAE-capable AP
    C->>A: SAE commit (exchange elements)
    A-->>C: SAE commit per mechanism
    C->>A: SAE confirm
    A-->>C: SAE confirm
    Note over C,A: SAE authentication and key material established
    C->>A: Association / 4-way handshake per 802.11 session
    A-->>C: Protected data after key installation
```

Exact frame ordering can vary with state machines, anti-clogging tokens, H2E/SAE-PK features, and real implementations; **do not use this diagram to build a custom cryptographic implementation**.

### 6.1. Why does SAE help resist offline dictionary attacks?

With WPA2-PSK, an observed handshake transcript can provide data to test candidate passwords **without further interaction with the AP**. SAE is designed so that a recorded single-session transcript **does not provide the same independent per-candidate test**. This improves protection, all else being equal.

However, other risks remain:

- Users leaking the password or choosing a weak password.
- Malware on devices exposing credentials before/after connection.
- Transition configurations letting clients fall back to WPA2-PSK.
- Implementations with algorithmic/side-channel bugs requiring firmware/driver patches.
- Vulnerabilities in services and applications behind Wi-Fi.

### 6.2. SAE H2E and device updates

**Hash-to-Element (H2E)** is a standardized method for deriving password-related elements in SAE to improve implementation properties, including secret-handling safety considerations over older methods. Support/mandates vary across certification programs, frequency bands, AP/client versions, and configurations.

When selecting hardware, prioritize **maintained firmware**, updateability, WPA3-SAE compatibility, and modern SAE improvements supported by the product; test real compatibility before enforcing a specific mode network-wide.

## 7. 4-way handshake, PMK, PTK, and GTK: which key protects what?

After authentication and initial key material establishment, a key-establishment mechanism such as the **4-way handshake** lets the AP and client prove they possess the corresponding **Pairwise Master Key (PMK)** and derive/install keys for data traffic.

### 7.1. Basic terms

| Term | Conceptual role | Key takeaway |
|---|---|---|
| **PMK** | High-level key material used as input to the handshake | PMK source differs across PSK, SAE, and 802.1X/EAP |
| **PTK** | Pairwise key set for a corresponding link/session | Protects appropriate unicast traffic |
| **GTK** | Group key used for broadcast/multicast per supported mechanism | Managed/updated by AP; distinct from a single client's PTK |
| **Nonce** | One-time value during key setup | Uniqueness and proper handling prevent improper reuse |
| **EAPOL-Key frames** | Key-establishment control exchanges | Must verify integrity and proper state |
| **Replay counter / packet number** | Helps detect replays or out-of-order frames within protected scope | Must be handled accurately by the implementation |

Note: exact PTK/GTK structures, message sequences, and algorithms vary by cipher suite, standard revision, and roaming features.

### 7.2. Conceptual diagram

```mermaid
flowchart LR
  A[Authentication: PSK / SAE / EAP] --> M[PMK or equivalent key material]
  M --> H[4-way handshake]
  H --> P[Pairwise key PTK / unicast protection]
  H --> G[GTK / group traffic protection]
  P --> D[Client ↔ AP traffic]
  G --> B[Broadcast / multicast per mechanism]
```

Both WPA2 and WPA3 include a **data-key establishment stage**; major differences lie in **PMK authentication/establishment mechanisms** across profiles, mandatory suites, frame management, and other security capabilities.

### 7.3. Why client/AP patches matter

Historical incidents such as **KRACK (key reinstallation)** demonstrated that **state-machine/key implementation bugs** can weaken protection even when the underlying cryptographic algorithm remains strong. Therefore:

- Update AP firmware, controllers, Wi-Fi drivers, and OSs.
- Track security advisories by model/chipset/version.
- Test roaming, reconnect, sleep/wake, and band switching after updates.
- Never claim “WPA2 AES” or “WPA3 SAE” configuration guarantees all clients are free of implementation bugs.

## 8. Data encryption: CCMP, GCMP, and legacy options

WPA2/WPA3 are **security profile families**, not a single algorithm. On the Wi-Fi data path:

- **CCMP** uses AES in an appropriate mode to protect frame confidentiality/integrity; **WPA2-AES/CCMP** is the familiar baseline choice for WPA2.
- **GCMP** is another cipher suite based on AES-GCM, used depending on profile/device capability.
- **TKIP** belongs to legacy modes and is unsuitable for modern security goals; remove it rather than keeping it for “compatibility” unless under very special controlled rationale.
- **WEP** is obsolete and should not operate on trusted networks.

### 8.1. Do not confuse “AES” with complete Wi-Fi security

An AP may display vendor-specific names such as “WPA2-PSK AES,” “WPA2/WPA3-Personal,” “WPA3-SAE,” or “WPA3-Enterprise 192-bit.” UI labels **do not fully tell you**:

1. Is fallback to WPA2/PSK allowed?
2. Is PMF required/optional/disabled for each client group?
3. Which EAP method does Enterprise mode use, and do clients verify the server certificate?
4. Are 6 GHz, H2E, 802.11r, and proper ciphers supported?
5. Which **AKM/cipher** do devices actually negotiate when connecting?

Policy assessment requires reading **negotiated security** data from the AP/controller and client logs, not just the SSID name.

## 9. PMF (802.11w): how far does it protect session management?

**Protected Management Frames (PMF)**, tied to **IEEE 802.11w**, protects **a set of robust management frames** once an appropriate key basis exists, reducing spoofing/disconnection via protected frames.

In operations, vendors typically present PMF states as:

- **Disabled:** PMF mechanism not required on that configuration.
- **Capable / Optional:** AP supports it, though some clients may connect without PMF.
- **Required:** clients must support PMF to join that profile/SSID.

**WPA3 requires PMF** in corresponding WPA3 security profiles. With WPA2, PMF can be supported and required depending on policy/device capability, though many older deployments do not mandate it.

### 9.1. PMF does not protect every radio frame

PMF **does not encrypt all beacons, probes, discovery messages, or pre-association management**. Nor does it absolutely block:

- RF jamming or channel saturation.
- Rogue APs while the client is still scanning for networks.
- Firmware/driver bugs and attacks on the management system.
- Users manually joining a fake network and entering credentials on a phishing page.

Security policies must not advertise PMF as a “stops all deauthentication/DoS” solution. Use **WIDS/WIPS, RF monitoring, and AP verification workflows** to supplement detection.

### 9.2. The compatibility challenge

When enabling **PMF required** on a legacy SSID, unsupported devices may **fail to connect**. Enterprises need to inventory models/drivers, update firmware, pre-test, and consider isolating Legacy/IoT onto a low-privilege SSID instead of lowering requirements for the main corporate network.

## 10. WPA3-Enterprise and 192-bit mode

**WPA3-Enterprise** continues to build on **802.1X/EAP** and key-establishment mechanisms—it is not “SAE for all Enterprise.” It targets identity-based authentication and centralized policy management, suited for environments needing user/device access control.

**WPA3-Enterprise 192-bit security mode** is a stronger security profile specifying cryptographic algorithms, key sizes, and EAP/cipher suite usage per the corresponding certification program. It **does not mean every WPA3-Enterprise network automatically runs at 192-bit security**.

| Profile | Primary identification method | Suitable use case |
|---|---|---|
| WPA2-Enterprise | 802.1X/EAP per organization's chosen method | Enterprise networks with legacy clients managed securely |
| Standard WPA3-Enterprise | 802.1X/EAP with associated WPA3 requirements | Enterprises with full AP and client support |
| WPA3-Enterprise 192-bit | 802.1X/EAP and cipher suites/methods meeting the 192-bit profile | High cryptographic/policy environments with uniform hardware |

### 10.1. Practical deployment conditions

Before selecting 192-bit mode, verify:

- Do APs/controllers and **all client types** support the corresponding profile/ciphers?
- Do PKI, certificates, CAs, EAP/TLS, RADIUS, and supplicant software satisfy the mandatory cryptographic suite?
- Roaming performance, troubleshooting, certificate lifecycle, and AAA availability.
- Do regulatory mandates or internal standards genuinely require this profile?
- Replacement plan for legacy gear to avoid creating weakly controlled “emergency” networks.

**The WPA3-Enterprise name alone does not prove a deployment achieves 192-bit mode**; verify negotiated settings and product technical/certification documentation.

## 11. Overall comparison of WPA2 and WPA3

| Aspect | WPA2-Personal | WPA3-Personal | WPA2-Enterprise | WPA3-Enterprise |
|---|---|---|---|---|
| Common authentication | PSK | SAE | 802.1X/EAP | 802.1X/EAP |
| Shared password | Usually present | Can be present | Not required, depends on EAP | Not required, depends on EAP |
| Offline dictionary resistance from Personal handshake | Limited when passphrase is weak | Stronger thanks to SAE | Not evaluated like Personal PSK | Not evaluated like Personal PSK |
| PMF | Supported per profile/config | Required with WPA3 | Per requirement/config | Required by WPA3 profile |
| Individual user/device identity | Not intrinsic | Not intrinsic | Available via EAP | Available via EAP |
| Cipher suite and protection level | CCMP is baseline; avoid TKIP | Per supported WPA3 suite | Depends on config/certification | Can use dedicated 192-bit profile |
| Legacy devices | Broadly supported | Requires WPA3 clients | Requires suitable 802.1X clients | Requires WPA3 Enterprise clients |
| Revoking one person | Usually change shared secret or split PPSK | Same if shared password | Revoke account/cert per policy | Revoke account/cert per policy |
| Backend resource segmentation | Requires added VLAN/firewall/NAC | Requires added VLAN/firewall/NAC | Assign role/VLAN and firewall per policy | Same; can leverage posture/identity |

**Deployment choice:** with centrally managed devices and proper infrastructure, prioritize **WPA3-Enterprise with properly configured EAP-TLS** for sensitive environments; for home/small networks, **WPA3-Personal/SAE** is usually the right upgrade path. When legacy devices remain, **WPA2-AES/CCMP + solid config and isolated restricted networks** can serve during controlled migration.

No Wi-Fi profile itself protects applications from SQL injection, token leakage, authorization flaws, or client-side malware.

## 12. WPA2/WPA3 Transition Mode: benefits and trade-offs

To support older devices, some APs permit **WPA2/WPA3-Personal transition mode**, where the same SSID accepts both **PSK** and **SAE** options negotiable by clients/APs.

### 12.1. Why is it useful?

- Lets newer devices connect via SAE while older devices still use PSK.
- Avoids sudden disruption when replacing an entire device fleet.
- Enables phased migration without immediately renaming the SSID.

### 12.2. Security limitations

A transition SSID does not guarantee **all clients** use WPA3. Older devices can still choose WPA2; newer clients may fall back to another mode depending on configuration, network-selection behavior, and device downgrade protections.

Furthermore, when the **same password** serves both mechanisms, WPA2-PSK's presence can preserve the **offline password-guessing surface associated with WPA2 sessions**, eroding part of SAE's benefit on mixed networks.

**Never claim transition mode equals WPA3-only.** Monitor actual client connections by AKM/cipher, verify each client's PMF status, and set a transition end date.

### 12.3. Better approach for legacy IoT

If IoT devices do not support WPA3/PMF and cannot yet be replaced:

1. Use a separate Legacy/IoT SSID with **WPA2-CCMP** and a strong passphrase or per-device secret mechanism if supported.
2. Place devices in a restricted VLAN/role; permit connections only to genuinely required services.
3. Block unnecessary lateral movement and minimize Internet egress.
4. Record owner, risk acceptance, and device replacement timeline.
5. Keep the primary corporate SSID at WPA3-only/Enterprise if feasible.

Never let one legacy device's limitations drag the **entire employee network** down to weaker protections.

## 13. Wi-Fi 6 GHz, Wi-Fi 6E/7, and Enhanced Open

For **Wi-Fi 6E and Wi-Fi deployments using the 6 GHz band** under relevant certification programs, security requirements are generally stricter than older bands: using **WPA3 or Enhanced Open (OWE)** and PMF per profile; **WPA2/WPA3 transition mode is not used for 6 GHz operation** per applicable requirements.

This is a **band-level security profile difference**, not just Wi-Fi speed. Check device/AP capability, national/regulatory domain rules, certification programs, firmware versions, and actually supported modes.

### 13.1. What is Enhanced Open — OWE?

**Opportunistic Wireless Encryption (OWE)**, tied to **Enhanced Open**, provides **Wi-Fi link data encryption without requiring a shared password** in supported open networks. OWE reduces the ability of passive radio eavesdroppers to read another user's session traffic.

However, OWE **does not authenticate the AP's identity like Enterprise/EAP-TLS**, and does not prove which hotel or company owns a public network. It **does not itself prevent evil twins** or phishing via captive portals; clients still need proper HTTPS/TLS, vigilance on untrusted networks, and VPN/ZTNA policies where appropriate.

| Mode | Wi-Fi link encryption | Network/user identity authentication | Notes |
|---|---|---|---|
| Traditional Open | No corresponding link protection | None via WPA | Requires HTTPS/TLS; unencrypted link data can be exposed |
| OWE / Enhanced Open | Link encryption per OWE | Not Enterprise authentication and no shared password | Protects against some passive eavesdropping; still verify network |
| WPA3-Personal / SAE | Yes | Based on SAE password | Does not identify individual users if password is shared |
| WPA3-Enterprise | Yes | Based on EAP/802.1X | Suitable for centrally managed networks |

### 13.2. Captive portals do not replace WPA

A captive portal primarily serves **terms acceptance, guest access, or an application-layer login step**. An “open + login page” Wi-Fi network does not automatically encrypt 802.11 link traffic before portal completion unless a mechanism like OWE or another protection layer exists.

Portals can also be spoofed; users should never enter corporate credentials into an unverified portal page.

## 14. Risks that still remain with WPA2 and WPA3

| Risk group | Potential impact | Required defense points |
|---|---|---|
| **Evil twin / rogue AP** | Clients connect to an unmanaged AP, tricked into exposing data | Enterprise server identity validation, WIDS/WIPS, secure SSID profiles |
| **Captive portal phishing** | Users enter credentials on a spoofed page | Education, MFA, TLS, distrust unverified portals |
| **Shared password leakage** | Unintended parties join a Personal SSID | Strong passwords, secret lifecycle, separate users/devices where possible |
| **WPA2-PSK offline guessing** | Weak passphrase exposed if transcript is observed | Upgrade to SAE where possible, good passwords, retire transition post-migration |
| **SAE implementation flaws** | Side-channel/logic/misconfiguration can reduce protection | Update firmware/drivers and use supported modern SAE config |
| **Management-frame spoofing** | Disruption of some sessions or access interference | PMF, connection testing, RF/WIDS; cannot stop all jamming |
| **Rogue DHCP/ARP spoofing on LAN** | Wrong routing or addressing within the connected zone | DHCP Snooping, DAI, NAC, segmentation; WPA does not replace them |
| **Lateral movement** | Connected device reaches other devices | Firewall, proper client isolation, role/VLAN/microsegmentation |
| **Compromised user/device** | Valid privileges abused | EDR/MDM, application MFA, least privilege, and SIEM |
| **RF jamming/interference** | Reduced availability despite strong encryption | RF planning, channel monitoring, redundancy, and field response |
| **Unauthorized AP configuration change** | Unexpected switch to WPA2/TKIP or open SSID | Control-plane RBAC/MFA, audit, configuration drift monitoring |

### 14.1. Evil twins and verifying AP identity

A spoofed AP can broadcast a **matching SSID**. SSIDs and BSSIDs visible over the air are not cryptographic proof that an AP belongs to the organization. In Enterprise, a key defense is the **supplicant validating the authentication server identity and certificate chain** per policy. If users are allowed to bypass certificate warnings, the authentication model can be undermined.

In Personal mode, clients trust a shared password; SAE helps protect that authentication exchange by design, yet **does not itself establish organizational AP identity via domain name or certificate**. Network profile management, user training, and rogue AP monitoring are required.

### 14.2. Do not confuse deauthentication with every kind of DoS

PMF protects robust management frames under negotiated conditions, yet **cannot prevent physical radio-frequency jamming, channel interference, AP power loss, or Internet uplink congestion**. Availability defense also requires RF analysis, AP/controller capacity, ISP diversity, QoS, monitoring, and incident response plans.

## 15. Enterprise Wi-Fi design: from SSID to segmentation and identity

A network with strong cryptography can still **over-expose internal permissions**. Design should start from **trust boundaries** and assets:

```mermaid
flowchart LR
  subgraph AIR["Radio space"]
    EMP[Employees]
    GST[Guests]
    IOT[IoT devices]
  end
  AP[Managed APs / Controller]
  AAA[802.1X / RADIUS / NAC]
  FW[Firewall / Segmentation]
  EMP -->|"WPA3-Enterprise"| AP
  GST -->|"OWE or suitable Guest policy"| AP
  IOT -->|"IoT SSID / suitable profile"| AP
  AP <-->|"EAP / role mapping"| AAA
  AP --> FW
  FW -->|Corporate role| CORP[Employee apps]
  FW -->|Guest only| NET[Internet]
  FW -->|IoT limited| S[IoT backend / print service]
  CORP --> DATA[(Private data)]
```

**Important:** the diagram shows **logical design**, not that an AP automatically creates three separate physical paths. Actual configuration may use VLANs, dynamic ACLs, controller tunneling, SDN, or gateway firewalls. Verify where traffic **actually traverses and where policy is enforced**.

### 15.1. Employee network

Consider **WPA3-Enterprise**, EAP-TLS, PMF per profile, MDM, NAC roles, and per-user/device policy if devices support them. Sensitive applications still require **IdP/MFA and AuthZ**. The AP/controller/RADIUS management network should be administered over a separate least-privilege path.

### 15.2. Guest network

Place guests in a zone with minimal permissions to reach the Internet and approved guest services. **Client isolation** on the AP can reduce some direct client↔client connections, but does not automatically block paths to internal subnets if routing/firewalls are wrong. Inspect IPv4/IPv6, DNS, captive portal, service discovery, and local breakout.

OWE/Enhanced Open or an appropriate WPA profile can improve link protection; **never use a guest password as proof someone is an employee**.

### 15.3. IoT network

IoT/OT devices vary widely in WPA3 and 802.1X capability; a dedicated SSID may be needed. For legacy groups:

- Use **WPA2-CCMP** where still permitted and devices do not yet support SAE.
- Consider per-device PSK/MAB as a supplementary control while recognizing MAC-identity weaknesses.
- Allow egress only to controllers, brokers, DNS/NTP, or cloud endpoints with clear owners and purposes.
- Block lateral movement, manage firmware, and track replacement lifecycles.
- Never share IoT credentials with employee networks or administrative access.

### 15.4. Joining the network is not permission to enter Production

Even when a client authenticates via EAP-TLS, a device certificate **does not automatically grant** database read access. Authenticated network access is an **entry condition**; sensitive resources still enforce **firewalls, ZTNA, mTLS, application RBAC/ABAC, and auditing**.

## 16. WPA2/WPA3 and other network security layers

| Protection layer | Scope | Why still needed after WPA3? |
|---|---|---|
| **WPA2/WPA3** | Authentication/link encryption and protection of certain 802.11 frames | Does not grant business permissions or protect the entire Internet path |
| **802.1X/NAC** | Device/user identity and network access policy | Separates roles/users, posture, and credential lifecycle |
| **DHCP/IPAM** | IP/lease allocation, subnet management, and history | IPs can change, be reassigned, or be shared; not a sole identity |
| **Firewall/segmentation** | Permits/blocks flows across zones/VLANs/hosts | Stops Guest/IoT from reaching unneeded resources even after joining an SSID |
| **DNS security** | Controls name resolution, DNS logging, blocks malicious domains | Encrypted Wi-Fi clients can still query dangerous domains |
| **VPN/ZTNA** | Authenticates/authorizes app access or remote paths | Adds context and protection beyond the AP↔client link |
| **TLS/mTLS** | Secures app/service connections across multiple hops | WPA protects **one wireless hop**, not the whole application path |
| **WAF** | Inspects HTTP at appropriate points | Apps over Wi-Fi can still face SQLi, XSS, and API abuse |
| **IDS/IPS/WIDS/WIPS** | Network and RF detection/enforcement | Detects rogue APs, anomalous connections, and post-Wi-Fi intrusion |
| **EDR/MDM** | Endpoint state, process/malware detection | WPA3 does not stop malware running on a laptop with valid credentials |

**Wi-Fi security is defense in depth.** Never rename an SSID to “Corp-WPA3” and assume the network has achieved Zero Trust.

## 17. Onboarding and Wi-Fi credential governance

### 17.1. For Personal

Recommendations:

1. Create **long, hard-to-guess** passphrases and avoid reusing them with application accounts.
2. Distribute credentials over appropriate internal channels; do not post high-privilege passwords on public boards.
3. Separate guest/IoT/employees instead of using one password for everyone.
4. When a password leaks, assess scope, rotate credentials cleanly, and verify un-updated clients.
5. Where products support it, evaluate **per-device/per-user PSKs** for narrower revocation; verify actual separation mechanisms and automation capabilities.

### 17.2. For Enterprise

Recommendations:

- Use a controlled certificate provisioning system (MDM/PKI) and managed EAP profiles.
- Require clients to **verify the EAP server name and valid CA**.
- Do not let users click past certificate errors; maintain a support process when certificates rotate.
- Tie certificates and identities to owners, expiry, and revocation/offboarding.
- Audit RADIUS events, role/VLAN assignments, and policy changes.
- Verify handling when a user leaves or a device loses privilege, not merely IP changes.

### 17.3. Wi-Fi Easy Connect / DPP and WPS

**Device Provisioning Protocol (DPP)**, commonly presented within the Wi-Fi Easy Connect ecosystem, supports standardized device onboarding workflows. Implementation varies by OS, chipset, and AP.

**WPS PIN** and some older onboarding methods carry distinct risk surfaces; **disable WPS PIN when unneeded** and pick secure provisioning options supported by the product. Never assume all devices labeled WPA3 support an identical DPP flow.

## 18. Roaming, 802.11r, and balancing security with experience

Users walking between office APs may need **fast roaming** so calls and apps do not drop. Mechanisms like **802.11r Fast BSS Transition (FT)** can optimize AP transitions depending on configuration and client capability.

However, using FT requires checking:

- Do APs and clients support the **exact combination of FT with WPA2/WPA3/Enterprise/PMF**?
- Are the mobility domain and key-management system properly scoped?
- Do RADIUS/NAC configs preserve roles and auditing during roaming?
- Do clients suffer reconnect failures, DHCP reacquisition, VoIP jitter, or access drops after switching APs?
- Do firmware and controllers have patches for relevant roaming/key-management issues?

**Do not assume 802.11r always weakens security or must always be enabled on every SSID.** It is a user-experience benefit when properly configured, but must be tested per device group. Roaming tests must cover **WPA3-SAE/Enterprise, PMF, 2.4/5/6 GHz, and controller failover** in real conditions.

### 18.1. One user, multiple sessions, and IP addresses

A device may keep its IP when roaming within the same network or change IP when crossing VLANs/SSIDs/subnets. DHCP leases, MAC randomization, VPNs, and IPv6 temporary addresses can alter what the SOC sees. Logs should therefore correlate **user/device credentials, sessions, APs, BSSIDs, VLANs/roles, timestamps, and addresses** rather than treating IP or MAC as a sole identity.

## 19. WIDS/WIPS, logs, and RF monitoring

A **Wireless Intrusion Detection/Prevention System (WIDS/WIPS)** observes events in radio space and within WLAN systems, complementing wired firewalls and IDS/IPS.

### 19.1. Telemetry sources to correlate

| Source | Information it can provide | Limitations |
|---|---|---|
| AP/controller | SSID/BSSID, negotiated AKM/cipher, PMF, client connect/disconnect, RSSI/channel | Varies by vendor and retention policy |
| RADIUS/NAC | Authenticated principal, EAP method, failure reason, role/VLAN, accounting session | Does not log every application action |
| WIDS/WIPS | Rogue/neighbor AP signals, RF anomalies, certain management frame anomalies | Hard to distinguish legitimate neighbor APs; requires location/owner triage |
| Switch/firewall/flow logs | IP flows, accept/deny, bps/pps, subnet | Does not natively identify users; typically blind to 802.11 data |
| DNS/proxy/WAF | Hostnames, requests, traffic policy, HTTP events | Depends on TLS termination, logging, and privacy |
| Endpoint/MDM | Device identity, posture, OS/driver, connection events | Not all guest/IoT devices have agents |
| SIEM/identity | Correlation across sessions, users, devices, application events | Depends on time sync and source data quality |

### 19.2. Practical alerts to watch

- Corporate SSID suddenly broadcast by an AP absent from inventory.
- Clients switching from WPA3/SAE to WPA2-PSK during unapproved policy changes.
- Spike in EAP/certificate authentication errors on the same SSID, AP, or device group.
- Device that normally uses EAP-TLS connecting only to personal/guest networks in sensitive areas.
- AP/controller changing PMF, cipher, WPS/SSID, or VLAN outside a deployment window.
- Unusual waves of disconnect/roaming failures; distinguish attack, RF interference, and device bugs.
- DHCP/NAC assigning unusual roles to IoT or non-compliant clients.
- A guest-network client attempting to reach management or database networks.

These signals **do not by themselves prove an attack**. A neighbor's AP may share an SSID name; roaming failures can also result from RF interference, drivers, or new configs. Correlate **location, RF, inventory, certificates, policy drift, and change tickets**.

### 19.3. NIDS limitations with WPA2/WPA3

A wired NIDS **behind the AP/controller** can inspect Ethernet/IP traffic forwarded by the AP, yet cannot fully observe **over-the-air management frames**. Conversely, an RF sensor can see beacons and 802.11 parameters without **reading encrypted client payloads**.

Therefore, place sensors by **objective**: WIDS/WIPS for AP/radio frames, NIDS/flows for lateral movement on the LAN, WAF for HTTP, and endpoint logs for local machine processes.

## 20. Threat modeling WPA2/WPA3 Wi-Fi networks

When designing a new network, list **assets, trust boundaries, entry paths, identities, and possible actions**. WPA3 is only one of the prerequisites.

### 20.1. STRIDE in wireless networks

| STRIDE | Risk hypothesis | Relevant controls |
|---|---|---|
| **Spoofing** | Rogue AP, users/devices attempting impersonation | EAP server certificate validation, EAP-TLS, WIDS, MDM |
| **Tampering** | AP/controller config or RADIUS policy altered | Admin RBAC/MFA, change approval, config audit |
| **Repudiation** | Unable to trace device/user from Wi-Fi events | RADIUS accounting, session IDs, time sync, application audit |
| **Information Disclosure** | Eavesdropping on open networks or steering to a spoofed AP | WPA3/OWE, TLS/mTLS, training, and client configuration |
| **Denial of Service** | RF interference, AP saturation, mass disconnects, or AAA failure | RF capacity, PMF within supported scope, HA, rate control |
| **Elevation of Privilege** | Guest/IoT device reaching the management network | VLAN/ACL/firewall, NAC roles, and application AuthZ |

### 20.2. Example access-path analysis

```text
Guest user
   |
   | connect to Guest SSID (OWE or appropriate profile)
   v
Guest VLAN / guest role
   |
   | network firewall: Internet allowed
   | internal admin segment denied
   v
Internet services

Employee with managed device + EAP-TLS
   |
   v
Employee VLAN / role
   |
   | allow only necessary internal apps
   v
Identity-aware application gateway
   |
   | application authorization
   v
Business application
```

An authenticated Wi-Fi connection only confirms permission to **join the network at the active policy level**; it must never be escalated into higher permissions at the application or database.

### 20.3. Blast radius of shared infrastructure

AP controllers, RADIUS/IdP, DHCP, DNS, and configuration management systems can serve **multiple SSIDs and VLANs**. If a control plane is compromised, all three networks—Guest, Corp, and IoT—can be impacted even if data flows are segmented. Protect the **management plane** with MFA, network restrictions, least privilege, backups, HA, and independent logs.

## 21. Controlled migration from WPA2 to WPA3

### Step 1 — Inventory actual state

Build a table per SSID, AP, band, firmware, client model/OS/driver, credential method, EAP method, PMF, cipher, and dependent services:

```yaml
# Documentation template, not a vendor AP configuration
ssid: Corp
current_security: WPA2-Enterprise
target_security: WPA3-Enterprise
authentication:
  method: EAP-TLS
  identity_provider: managed-radius-cluster
pmf_target: required
client_fleet:
  total: 800
  wpa3_supported_confirmed: 710
  needs_validation_or_upgrade: 90
business_owner: workplace-it
security_owner: network-security
migration_mode: staged
acceptance_tests:
  - authenticated-client-connects
  - unauthorized-client-denied
  - certificate-validation-enforced
  - roaming-and-voice
  - expected-vlan-and-firewall-policy
  - ipv4-and-ipv6-connectivity
rollback_plan: approved-change-procedure
```

These numbers are **hypothetical**. For devices that do not support WPA3, provide a suitable restricted alternative path so devices are not disconnected unexpectedly.

### Step 2 — Group devices and define targets

- **Corp managed:** prioritize Enterprise/EAP-TLS and identity-driven policy.
- **Home/small office:** prioritize WPA3-Personal/SAE where compatible.
- **Guest:** OWE or suitable profile with captive portal and segmentation, ensuring users do not mistake an open network for an AP-authenticated one.
- **Legacy/IoT:** segment separately, keep time-bound WPA2-CCMP where needed, add network controls.
- **6 GHz:** adhere to device and band requirements for WPA3/Enhanced Open/PMF profiles.

### Step 3 — Build a test environment

Test representative clients: Windows, macOS, Linux, iOS/Android, VoIP handsets, printers, cameras, IoT, industrial gear. Use **APs/controllers, firmware, and AAA** matching Production.

Cases to test include:

1. Initial connection, reconnect after sleep, and password/cert rotation.
2. PMF required, WPA3 AKM negotiation, and actual ciphers.
3. Roaming across APs/bands and 802.11r connections if used.
4. DNS/DHCP, IPv4/IPv6, VPN, and critical applications.
5. RADIUS/IdP failover, certificate expiry/revocation, and controller outage.
6. Guest/IoT segmentation, policy denials, throughput, and call quality.

### Step 4 — Phased rollout and observation

Start with an SSID/lab/small pilot group, tracking **connection success rate, authentication failures, roaming latency, helpdesk tickets, negotiated WPA2/WPA3 profiles, and incident count**. If using transition mode, record an **expiration date** and the percentage of clients still using WPA2.

### Step 5 — Enforce target and retire exceptions

Once clients are ready, switch eligible SSIDs to **WPA3-only/PMF required**, keeping a separate legacy VLAN only if strictly required. Revoke old shared secrets, audit certificate/AAA rights, notify users of changes, and monitor issues. Rollbacks must have an **owner and trigger conditions**, avoiding indefinite extension of weaker modes.

## 22. Non-intrusive security and operations testing

Testing aims to **verify defensive behavior** on organization-managed APs/clients—not spoof APs, jam RF, or steal credentials from other networks.

### 22.1. Acceptance matrix

| Valid/invalid scenario | Expected outcome | Evidence |
|---|---|---|
| Managed WPA3-capable device joins Corp | Authenticates and uses AKM/cipher/PMF per policy | AP/controller log + client security details |
| Device lacking valid Enterprise identity | Denied entry to Corp network | EAP/RADIUS reject/deny log |
| Client tries skipping server certificate validation | Managed profile blocks untrusted connection | MDM policy + lab EAP failure |
| WPA2-only client joins WPA3-only SSID | Connection fails | Negotiated capability/error logs |
| Legacy IoT client joins IoT VLAN | Reaches only allowed services | DHCP/NAC/firewall logs + application |
| Guest on Guest SSID tests authorized admin target | Denied by network/application policy | Firewall deny and test output |
| RADIUS node disabled/lost in test | HA/fallback behaves per design | AAA/session/controller telemetry |
| Roaming across supporting APs | Maintains connectivity and rights per SLO | Roam event, packet loss, application metrics |
| PMF required enabled on test group | Incompatible clients flagged before broad rollout | Client inventory + association logs |
| Firmware or cipher policy updated | No unintended downgrade | Config diff + association security inventory |

### 22.2. Metrics to track

- **WPA3-capable client coverage:** count/percentage of devices supporting and connecting via WPA3.
- **WPA2 legacy backlog:** devices still requiring WPA2, with owners and replacement plans.
- **PMF enforcement:** percentage of sessions meeting PMF requirements per SSID.
- **Enterprise auth success/failure:** EAP results by reason, OS/model, AP.
- **Certificate lifecycle:** certs nearing expiry, trust-chain errors, missing server verification.
- **Roaming quality:** handoff time, latency, session drop rate, VoIP impact.
- **Rogue/unknown AP findings:** genuine signals needing investigation and false-positive rate.
- **Segmentation test pass rate:** Guest/IoT blocked from unauthorized internal resources.
- **Security policy drift:** SSID/cipher/PMF/AAA/VLAN differing from source of truth.
- **End-user SLO:** successful auth, DNS/DHCP, latency, and app experience.

**A metric of “clients using WPA3 = 100%” does not prove a network is secure if** RADIUS clients skip certificate checks, the Guest VLAN routes to Production, or AP admin accounts lack MFA.

### 22.3. Read-only commands to inspect authorized client state

Read-only examples on organization-managed devices; output depends on OS and driver:

```bash
# Linux: view wireless link state if iw and driver support it
iw dev wlan0 link

# NetworkManager: list managed connection details
nmcli -f GENERAL,IP4,IP6 device show wlan0
```

```powershell
# Windows: current Wi-Fi connection information
netsh wlan show interfaces

# List locally saved Wi-Fi profiles (without displaying passwords)
netsh wlan show profiles
```

Replace `wlan0` with the actual interface name. User-facing tools may not display all negotiated PMF/AKM details; **AP/controller logs or proper management tools** are required to verify effective policy. Do not run commands that export keys/passwords or alter configuration to illustrate a read-only check.

## 23. Practical scenario: upgrading Wi-Fi for a diverse office

### 23.1. Context

An enterprise has 350 employees, 25 APs, a guest network, and 110 IoT devices. Current infrastructure uses:

- `Corp`: WPA2-Enterprise, EAP-TLS for laptops; some legacy devices do not support WPA3.
- `Guest`: Open + captive portal.
- `IoT`: WPA2-Personal using a shared password; printers and cameras connect to internal services.
- Several branch devices support Wi-Fi 6E and plan to use the 6 GHz band.

Objective: strengthen radio-link protection and authentication **without breaking legitimate operations** and preventing guests/IoT from reaching management zones.

### 23.2. Option analysis

| Zone | Objective | Implementation direction |
|---|---|---|
| Corp | Authenticate devices/users, reduce legacy config risk | Verify EAP-TLS certificates, upgrade to WPA3-Enterprise/PMF per fleet, retain app AuthZ |
| Guest | Link encryption where feasible and separate from internal | Evaluate OWE/Enhanced Open or another profile by client/portal; enforce Guest VLAN/firewall |
| IoT | Keep devices working, reduce lateral privilege | Retain time-bound WPA2-CCMP on separate SSID; isolate role, restrict targets, phase out gear |
| 6 GHz | Meet band requirements | Supported WPA3 or OWE profiles, PMF, no WPA2 transition on 6 GHz |

### 23.3. Threat model and evidence

**Risk A — Guest reaching internal:** not allowed by WPA2/WPA3 itself, but by ACL/VLAN/gateway. Required evidence is active routes/policies and denied connection tests within authorized scope.

**Risk B — Enterprise Evil twin:** client profile fails to validate the server certificate properly. Control is an MDM EAP-TLS profile pinning CA/server name and lab rejection testing against an unapproved server—never harvest real user credentials.

**Risk C — IoT using a shared password:** secret leakage can let unauthorized devices join the SSID. Controls are controlled password rotation, VLAN isolation, and restricted permissions; long-term, upgrade to hardware supporting modern security.

**Risk D — Roaming failures after PMF required:** older clients disconnect when switching APs. Pilot, measure SLOs, update drivers, and decide on a separate low-privilege legacy SSID.

### 23.4. Verifiable acceptance criteria

A rollout should be considered complete only when:

1. Compatible Corp devices are confirmed using the **correct Enterprise WPA3 profile and PMF**.
2. Unauthorized clients cannot join the Corp network, even if they know the SSID name.
3. Guests and IoT cannot reach sensitive subnets/resources outside policy.
4. Legitimate users still meet connection, roaming, and application SLOs.
5. WPA2 exceptions have an owner, purpose, review deadline, and device replacement roadmap.
6. Logs exist to correlate **principal ↔ device ↔ AP ↔ network ↔ application** over time.

## 24. Common misconceptions

1. **“WPA3 protects the entire Internet session.”** WPA3 protects the Wi-Fi link; onward data needs TLS/mTLS/VPN or appropriate controls.
2. **“WPA3-Personal identifies individual users.”** SAE is password-based and does not grant per-employee identity when shared.
3. **“Having WPA2-AES means firmware updates aren't needed.”** Key-management/driver implementation bugs can still exist.
4. **“PMF stops all deauths or jamming.”** It protects only specific management frames within its applicable scope and timing.
5. **“WPA2/WPA3 transition is as secure as WPA3-only.”** WPA2 clients can retain PSK-specific risks.
6. **“WPA3-Enterprise always gives 192-bit security.”** 192-bit is a distinct profile requiring specific cipher suites.
7. **“OWE verifies the AP belongs to the hotel/enterprise.”** OWE encrypts the link but does not authenticate the AP like Enterprise.
8. **“A captive portal replaces Wi-Fi encryption.”** Portals operate at the application layer; open Wi-Fi generally leaves the link unprotected.
9. **“Matching a saved profile's SSID/BSSID guarantees a real AP.”** Broadcast names and addresses can be spoofed.
10. **“A MAC allowlist alone stops rogue devices.”** MACs can be spoofed/randomized; use NAC/802.1X and policy.
11. **“IoT Wi-Fi has WPA2 so it can open to the entire LAN.”** Link credentials do not replace segmentation.
12. **“Enabling PMF required won't affect older clients.”** Unsupported clients may fail to connect.
13. **“A WPA3 connection means the user can access the database.”** Databases/APIs still require AuthN/AuthZ.
14. **“WIDS seeing multiple identical SSIDs proves an attack.”** They may be neighbor APs or legitimate hardware; correlate inventory and RF.
15. **“6 GHz allows keeping WPA2 transition for compatibility.”** Modern 6 GHz security profiles do not use WPA2 transition like legacy bands.
16. **“To improve usability, disable EAP server cert checks.”** This breaks a critical Enterprise trust assumption.

## 25. Self-check questions and exercises

**Question 1.** Compare WPA2-Personal/PSK and WPA3-Personal/SAE: how do they differ in password authentication and resistance to offline password guessing?

**Question 2.** If a WPA3-Personal SSID uses one company-wide password, does it know which employee just connected? How do you separate permissions per person/device?

**Question 3.** Describe the roles of supplicant, authenticator, RADIUS, and EAP-TLS in WPA2/WPA3-Enterprise. Why must the client verify the **server certificate**?

**Question 4.** Explain PMK, PTK, GTK, and the purpose of the 4-way handshake without confusing WPA3-SAE with the data-frame encryption mechanism itself.

**Question 5.** Which management frames does PMF protect conceptually? Why can it not stop RF jamming or pre-association signals?

**Question 6.** Why should standard WPA3-Enterprise not be confused with WPA3-Enterprise 192-bit? Which components must be verified when switching modes?

**Question 7.** State the risk of transition mode when the same password serves both WPA2-PSK and WPA3-SAE. Design an exit roadmap from transition mode.

**Question 8.** Compare Open, OWE/Enhanced Open, and WPA3-Personal networks. Which mechanism authenticates a specific user?

**Question 9.** A guest network uses OWE, yet the Guest VLAN has a route to the database. Where does the problem lie and which defense layer must enforce?

**Question 10.** When 50 IoT devices lack WPA3 support, outline a practical migration plan that avoids lowering employee network security.

**Question 11.** A laptop repeatedly fails to connect after enabling PMF required. Which logs should be collected and which compatibility attributes inspected before changing policy?

**Question 12.** A client connects over WPA3 and visits a non-HTTPS website. Does WPA3 protect all data to the Internet server? Explain the protection boundary.

**Exercise A — network design:** Draw a diagram for an office with Corp, Guest, IoT, controller, RADIUS, DHCP/DNS, firewall, Internet, and private API. Choose suitable WPA2/WPA3/OWE profiles; document trust boundaries, roles/VLANs, allowed paths, and logs to collect.

**Exercise B — migration plan:** Build an AP/client inventory table, WPA3/PMF support, Enterprise EAP method, and 2.4/5/6 GHz bands. Create a test matrix `valid client / invalid credential / revoked cert / legacy client / roaming / controller outage` with acceptance criteria and rollback.

**Exercise C — threat modeling:** Apply STRIDE to a Wi-Fi network with shared PSK and IoT; identify at least five threats, prerequisites, impact, detectability, and controls across Wi-Fi, NAC, network, or applications.

**Exercise D — telemetry analysis:** Design a schema with `timestamp, AP ID, SSID, BSSID, client device ID, EAP principal, AKM/cipher, PMF negotiated, VLAN/role, DHCP lease, request ID`. Explain how to distinguish legitimate roaming from unintended profile changes without relying solely on MAC/IP.

## 26. Summary

**WPA2 and WPA3** protect wireless connections while differing in authentication mechanisms, frame-management requirements, and security profiles. **WPA2-Personal** typically uses PSK, whereas **WPA3-Personal** uses SAE to mitigate PSK handshake weaknesses against weak passwords and support forward secrecy. **WPA2/WPA3-Enterprise** relies on 802.1X/EAP and can tie into identity, certificates, RADIUS, and NAC; **WPA3-Enterprise 192-bit** is a distinct mode requiring matching cryptographic support. **PMF** is a key requirement in WPA3, yet does not stop RF jamming or pre-association spoofing.

Secure network design requires device inventory, choosing **WPA3-only where feasible**, controlling transition/legacy modes, validating **EAP server certificates**, protecting APs/controllers/AAA, placing **Guest/IoT/Corp into separate zones and privileges**, and layering **firewalls, DNS security, VPN/ZTNA, IDS/IPS/WIDS, TLS, and application authorization**. Effectiveness must be proven via **negotiated security, connection SLOs, access policies, logs, and threat models**—not just an SSID name or a WPA3 logo on hardware.

**References for deeper study:** Wi-Fi Alliance materials on *WPA3* and *Wi-Fi Enhanced Open*; IEEE 802.11 (including relevant RSN/802.11w requirements); IEEE 802.1X; RFC 5216 (*EAP-TLS*); RFC 9190 (*EAP-TLS 1.3*); RFC 3748 (*Extensible Authentication Protocol*); RFC 8110 (*Opportunistic Wireless Encryption*); NIST SP 800-153 (*Guidelines for Securing Wireless Local Area Networks (WLANs)*); NIST SP 800-207 (*Zero Trust Architecture*); and technical/certification documentation for the deployed AP, controller, supplicant, and RADIUS systems.
