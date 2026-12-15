# Wireless encryption: Protecting traffic and identity on Wi-Fi networks

## 1. What is wireless encryption and what does it protect?

**Wireless encryption** in Wi-Fi is the use of IEEE 802.11 and Wi-Fi ecosystem cryptographic mechanisms to protect data frames transmitted over the radio medium between a **client device (station/STA)** and an **access point (AP)**. Because Wi-Fi waves propagate through space, someone outside the physical perimeter of a wall jack can still intercept signals within coverage range. This makes protecting confidentiality, integrity, and network admission especially important.

Three objectives must be distinguished:

1. **Confidentiality:** parties lacking the proper keys cannot easily read data payloads over the wireless hop.
2. **Integrity and anti-replay:** detecting unauthorized tampering of protected data and using sequence/packet numbers to curb replays.
3. **Authentication / access control:** determining whether a device or user is permitted to join the network. This is closely related, yet **not synonymous with encryption**.

For instance, two users on an unencrypted public Wi-Fi network risk letting others observe plaintext wireless-hop traffic. If a website uses valid HTTPS/TLS, application content stays protected by TLS independently of Wi-Fi encryption; however, that **does not replace** wireless infrastructure security, segmentation policies, network authentication, or rogue-AP defenses.

In the **SECURITY_NETWORK_SECURITY** module, this topic connects to **defense in depth**, spanning guest/staff/IoT segmentation, firewalls and NAC, VPNs, IDS/IPS/WIDS, DNS security, connection authentication, and cloud operations. A network running WPA3 protects its radio link well yet remains **insecure overall** if Wi-Fi guests route straight to a database or users get phished on a fake login portal.

**After this lesson, learners can:**

- Distinguish WEP, WPA/TKIP, WPA2-CCMP, WPA3-SAE, WPA3-Enterprise, and OWE.
- Understand the architectural roles of SSID/BSSID, RSN, AKM, cipher suites, PMK/PTK/GTK, and the 4-way handshake.
- Explain why **WPA2-Personal**, **WPA2/WPA3-Enterprise**, and **Enhanced Open** carry distinct trust models.
- Evaluate the benefits and limits of **Protected Management Frames (PMF/802.11w)**.
- Design encryption policies by audience: employees, guests, BYOD, and IoT.
- Verify wireless configuration security using read-only commands, logs, and authorized connectivity tests.

> **Principle:** wireless encryption protects only **one communication hop**. Once data leaves the AP across the LAN, VPN, Internet, or backend services, continue enforcing TLS/mTLS, authorization, segmentation, monitoring, and application security.

## 2. Where Wi-Fi encryption sits in network architecture

~~~mermaid
flowchart LR
    C["Laptop / phone"] <-->|"802.11 link: WPA2/WPA3/OWE"| AP["Access point"]
    AP --> SW["Switch / VLAN"]
    SW --> FW["Segmentation firewall"]
    FW --> WEB["Web / API"]
    WEB --> DB["Database"]
    C -. "End-to-end app HTTPS / TLS" .-> WEB
    AP -. "802.1X / RADIUS for Enterprise" .-> AA["AAA / RADIUS / PKI"]
~~~

Wi-Fi encryption typically protects **data frames on the hop between client and AP**. The AP decrypts/forwards per deployment architecture, sending data onward into the backend network. When a user roams to another AP, systems can use appropriate roaming/key-management mechanisms to preserve usability and security.

### 2.1. Foundational terminology

| Term | Meaning | Why it matters? |
|---|---|---|
| **SSID** | Broadcast/configured Wi-Fi network name | Not proof of AP identity; many APs can share one SSID |
| **BSSID** | Identifier, typically the MAC address, of a basic service set/AP radio | Lets you spot a specific AP; MAC/BSSID can be spoofed |
| **STA / supplicant** | Client device participating in the connection | Holds configuration, certificates, or credentials |
| **AP / authenticator** | Device providing connectivity and gating authentication | May consult RADIUS/AAA to verify access rights |
| **RSN** | Robust Security Network: 802.11 security framework | Covers advertising AKM, ciphers, PMF, and key setup |
| **AKM** | Authentication and Key Management suite | Defines auth/key-material setup, e.g., PSK, SAE, 802.1X |
| **Pairwise cipher** | Cipher protecting unicast traffic between STA and AP | Usually CCMP or GCMP in modern configs |
| **Group cipher** | Cipher protecting eligible group multicast/broadcast frames | Managed via corresponding group keys |
| **PMF** | Protected Management Frames | Protects a subset of robust management frames; does not block all interference |
| **RADIUS / AAA** | Authentication, authorization, and accounting infrastructure | Widely used in WPA-Enterprise via 802.1X |

**Do not confuse SSID with security mechanism.** Two differently named SSIDs can share the exact same cipher; one SSID can advertise different compatibility options, especially in WPA2/WPA3 transition mode.

### 2.2. Connection stages (simplified model)

~~~mermaid
flowchart TD
    D["Discover AP/SSID and RSN capabilities"] --> A["Associate and select AKM/cipher"]
    A --> K["Authenticate / derive key material: PSK, SAE, or 802.1X"]
    K --> H["4-way handshake exchange where applicable"]
    H --> E["Transmit encrypted data frames with integrity checks"]
    E --> N["DHCP / DNS / routing / application TLS"]
~~~

This is a learning diagram: real 802.11 state machines have more transitions, and mechanisms like **OWE** use distinct key-exchange steps. Web login through a **captive portal** after receiving an IP **is not equivalent** to link-layer cryptographic authentication.

## 3. History of WEP, WPA, and why legacy mechanisms must go

### 3.1. WEP: fails modern security requirements

**WEP (Wired Equivalent Privacy)** was an early Wi-Fi protection mechanism relying on RC4 and limited IVs. Structural flaws in key management and integrity protection render WEP **unsuitable** for securing networks. Never keep WEP active merely because one legacy device lacks newer support.

### 3.2. First-generation WPA and TKIP

**WPA (pre-WPA2)** introduced **TKIP** to patch over WEP issues on older hardware. However, TKIP carries inherited limitations and is not a strong cryptographic choice for modern designs. Secure Wi-Fi policies should **disable WEP, WPA/TKIP, and unnecessary mixed legacy options**.

### 3.3. WPA2 and WPA3

**WPA2** is anchored around stronger protection via **AES-CCMP**, paired with two primary authentication models: Personal (PSK) and Enterprise (802.1X/EAP). **WPA3** adds modern requirements and mechanisms, notably **SAE** for Personal, proper PMF mandates, and stronger suites in corresponding certified modes.

| Mechanism | Auth / key management | Recommendation level |
|---|---|---|
| **Traditional Open** | No Wi-Fi-layer data auth/encryption | Avoid for sensitive traffic; add TLS and segmentation |
| **WEP** | Early mechanism using weak shared keys | Do not use |
| **WPA/TKIP** | Legacy compatibility mechanism | Do not use |
| **WPA2-Personal** | PSK, using AES-CCMP in modern configs | Acceptable for compatibility devices with strong passwords and segmentation |
| **WPA2-Enterprise** | 802.1X/EAP, typically using AES-CCMP | Suitable for enterprise when EAP and server validation are done right |
| **WPA3-Personal** | SAE, modern link protection | Preferred when clients/APs fully support it |
| **WPA3-Enterprise** | 802.1X/EAP with WPA3 security requirements | Preferred for org WLANs with suitable AAA |
| **WPA3-Enterprise 192-bit security mode** | Stronger cryptographic suite for specialized needs | Choose if mandated and fully supported by all clients/APs/AAA |
| **Enhanced Open / OWE** | Per-connection key establishment without user password | Fits guest/open networks needing radio privacy without cert-based AP auth |

**Never treat this table as a “one-dimensional scorecard.”** WPA2-Enterprise with EAP-TLS, strict server-cert validation, and tight access control can outperform a WPA3-Personal SSID using a loosely shared password. Evaluate **cryptographic protection, identity, endpoints, network paths, and operations** together.

## 4. Data ciphers: CCMP, GCMP, and key management

### 4.1. CCMP and GCMP

- **CCMP** uses AES in an appropriate 802.11 mode to provide **confidentiality and integrity authentication** for data frames.
- **GCMP** uses AES-GCM in supported suites, likewise providing confidentiality and integrity with standardized key/tag variants.

Both require **proper keys, well-managed nonces/packet numbers, anti-replay, and bug-free firmware/drivers**. Never pick a cipher solely on the name “AES,” since real strength depends on the full protocol suite, key management, and implementation integrity.

### 4.2. Pairwise and group traffic

**Unicast** traffic between STA and AP uses link/peer-specific pairwise keys and state. **Multicast/broadcast** traffic sent from the AP to multiple clients uses a **group temporal key (GTK)**, requiring group-key lifecycle management and rotation on group membership changes. Never confuse the group key with the user-facing Wi-Fi password.

### 4.3. Why replay protection matters

An attacker can capture encrypted Wi-Fi frames without decrypting payloads. If the receiver skips verifying **packet numbers/replay state**, replaying frames can trigger unintended behavior. Modern modes integrate integrity with anti-replay, though still depend on accurate configuration and implementation.

**Recommendation:** never enable legacy ciphers to “fix connectivity” when the root cause lies in drivers, association, certificates, or RADIUS. Inspect error codes and capabilities before loosening cryptographic policy.

## 5. WPA2-Personal: Pre-Shared Key

### 5.1. Principle

In **WPA2-Personal**, users enter a passphrase or PSK for the SSID. With typical passphrase workflows, root key material derives from the **passphrase and SSID**; link setup then incorporates nonces, device addresses, and key derivation to produce session keys.

~~~mermaid
flowchart LR
    P["Passphrase + SSID"] --> PMK["Root key material / PMK"]
    PMK --> H["4-way handshake + nonces + peer addresses"]
    H --> PTK["Pairwise key material"]
    H --> GTK["Group key installation"]
    PTK --> C["Protected unicast frames"]
~~~

The 4-way handshake proves both parties hold matching key material and installs session keys **without sending the passphrase in cleartext inside handshake frames**.

### 5.2. Primary risks

- **Weak or guessable passwords:** observed handshake records/metadata can enable **offline** password-guessing checks for PSK mechanisms when sufficient capture data exists, without hammering the AP with live logins.
- **One password shared across many people:** difficult to revoke one person without changing the shared password across all devices.
- **Password leakage:** past visitors, lost devices, or outsiders knowing the secret can join until credentials rotate.
- **Weak attribution:** a shared secret alone cannot tell you which individual connected, even if supplemental identity/NAC/logs help.
- **Uncontrolled WPS:** simplified pairing, especially PIN variants or insecure configs, expands risk; disable WPS when unneeded and use controlled onboarding.

### 5.3. When is WPA2-Personal still acceptable?

A small WLAN, legacy hardware lacking WPA3, or an environment without PKI/AAA may need WPA2-Personal with **AES-CCMP only**, a long random passphrase, tight sharing scope, patched firmware, and **segmentation**. Never reuse that same password across employee, IoT, and guest Wi-Fi.

If an organization scales up or needs per-person revocation, adopt **Enterprise/802.1X** instead of sharing PSKs.

## 6. WPA2-Enterprise and 802.1X/EAP authentication

### 6.1. Three-component model

**WPA2-Enterprise** typically pairs **IEEE 802.1X** with an **EAP (Extensible Authentication Protocol)** method. Three primary roles:

- **Supplicant:** software on the laptop/device holding credentials or certificates.
- **Authenticator:** AP or controller gating Wi-Fi access, relaying auth messages and admitting traffic only after success.
- **Authentication server:** AAA/RADIUS service coordinating with identity directories and access policies.

~~~mermaid
sequenceDiagram
    participant S as Client / Supplicant
    participant A as AP / Authenticator
    participant R as RADIUS / AAA
    S->>A: Connect and initiate 802.1X/EAP
    A->>R: Relay EAP details via AAA mechanism
    R-->>A: EAP challenge / next request
    A-->>S: Forward EAP message
    S->>A: EAP response / certificate if EAP-TLS
    A->>R: Relay response
    R-->>A: Success / failure + policy and keying material as appropriate
    A-->>S: Authentication outcome
    S->>A: 4-way handshake and link-key setup
    A-->>S: Data connectivity per policy
~~~

This diagram simplifies multi-round EAP exchanges and RADIUS messaging. **Account passwords or private keys are never handed arbitrarily to the AP** merely because it acts as authenticator. Protecting keying material and the AAA channel is a dedicated architectural responsibility.

### 6.2. EAP-TLS and mutual authentication

**EAP-TLS** runs TLS inside EAP, typically deployed with **client certificates and authentication-server certificate validation**. When properly deployed:

- The device verifies the server holds a valid certificate from an expected CA and **server name/identity**.
- The authentication server verifies the client certificate, validity dates, trust chain, and user/device policy.
- Systems can issue, renew, and revoke credentials **per device/user**.
- No global Wi-Fi password must be handed out to all staff.

**Limitations:** having certificates does not mean “automatically secure.” If clients accept any CA or server name, or private keys leak, authentication can be undermined. Design PKI, enrollment, revocation, cert-status checking, and policies for unmanaged gear.

### 6.3. Other EAP methods

Some networks use username/password methods protected inside a TLS tunnel, such as PEAP. Safety depends on **EAP method, protocol standard, credential policy, and especially server certificate validation**. Never skip server certificate validation just to help users connect faster.

**WPA2-Enterprise + EAP-TLS** can deliver stronger identity governance than **WPA3-Personal sharing a single passphrase**, even though WPA3-Personal has cryptographic gains on Personal auth. Weigh **identity assurance and link protection** together rather than judging solely by WPA version number.

### 6.4. Protecting the AP–AAA path

User authentication over EAP does not automatically mean the **RADIUS/AAA** leg is TLS-encrypted end-to-end. Verify message protection, management-network segmentation, RADIUS access controls, shared secrets or **RADIUS over TLS** where supported, operational traffic, and HA.

When AAA disconnects, the organization needs a clear policy covering **already-authenticated sessions** and **new devices**, plus guest/IoT handling. **Never drop back to an open SSID or skip authentication** as an outage workaround.

## 7. WPA3-Personal: SAE replaces traditional PSK authentication

### 7.1. What is SAE?

**SAE (Simultaneous Authentication of Equals)** is a password-based key-establishment method used in **WPA3-Personal**. Instead of WPA2-Personal's traditional PSK flow, SAE performs a cryptographic exchange proving both sides share the right secret and establishing unique per-session key material.

Notable improvements:

- **Curbs offline password guessing from merely recording a single auth exchange** under SAE's cryptographic model, addressing weak WPA2-PSK's main risk.
- **Forward secrecy** within valid SAE assumptions and implementations: later learning the password does not automatically decrypt old traffic protected by unique session keys.
- Avoids relying on a single fixed root derivation shared across every link in the legacy WPA2-PSK fashion.
- In compliant WPA3 deployments, PMF forms a core part of protection requirements.

**What it does not mean:** SAE does not make weak passwords safe, does not protect against compromised APs/clients, does not verify enterprise identity, and does not stop all rogue APs/phishing. Someone learning the password can still **join the SSID** as a password holder. Keep using long, random passphrases and role-based segmentation.

### 7.2. How do WPA2-PSK and WPA3-SAE differ?

| Criterion | WPA2-Personal PSK | WPA3-Personal SAE |
|---|---|---|
| Root key material setup | Passphrase/PSK used per PSK mechanism | Password-authenticated key exchange via SAE |
| Password-guessing risk from captured exchange | Weak PSK risks offline guessing given captured handshake | SAE is designed to resist such passive offline guessing |
| Forward secrecy | Lacks SAE's forward secrecy property | Provides forward secrecy for prior sessions under sound SAE |
| PMF | Optional/dependent on support and policy | Required in compliant WPA3 modes |
| Compatibility | Broad across legacy gear | Requires client, driver, firmware, and AP SAE support |
| Individual identity access | Not intrinsic to shared PSK | Not intrinsic to Personal passwords |

### 7.3. Why transition mode requires caution

An SSID can run **WPA2/WPA3 transition mode** to serve both PSK-only and SAE-capable clients. That eases migration, yet **does not turn the whole SSID into WPA3-only**:

- Legacy clients can continue using **WPA2-PSK** with its associated risks.
- Client/AP negotiation and selection must be checked to prevent unintended protection downgrades.
- Actual PMF and cipher negotiation must be inspected across client types.
- Never leave transition mode running indefinitely when security policy requires WPA3-only.

Better to rely on **hardware compatibility inventories, phased rollouts, and a deprecation date for compatibility mode**, rather than renaming an option and calling the upgrade done.

## 8. WPA3-Enterprise and 192-bit mode

**WPA3-Enterprise** inherits 802.1X/EAP identity-based authentication and adds WPA3-generation Wi-Fi safeguards. Systems must still cleanly govern server certificates, EAP methods, credentials, RADIUS/AAA, and roaming sessions.

**WPA3-Enterprise 192-bit security mode** is a distinct higher-assurance profile with stronger cryptographic/key requirements suited to demanding environments. Not every network labeled “WPA3-Enterprise” operates in 192-bit mode. Adopting it requires verifying compatibility across **every AP, client, driver, authentication server, and certificate/algorithm suite** for the chosen profile.

### 8.1. Which option fits your organization?

| Requirement | Commonly suitable choice | Added controls needed |
|---|---|---|
| Staff with managed laptops | WPA2/WPA3-Enterprise + EAP-TLS as supported | PKI, enrollment, revocation, MDM, RADIUS HA |
| Org requiring strict WPA3 posture | WPA3-Enterprise with PMF and matching suites | Full client support, roaming policy, audits |
| Systems mandating elevated crypto | WPA3-Enterprise 192-bit mode if fully supported | End-to-end cryptographic suite profile and PKI ops |
| Small team lacking AAA with modern gear | WPA3-Personal SAE | Strong random passphrase, limited sharing scope |
| Devices lacking WPA3 yet still required | WPA2-Enterprise/Personal using AES-CCMP | Segmentation and hardware replacement plan |

Never “upgrade” by flipping on WPA3-Enterprise 192-bit without verifying EAP/certificate capabilities, risking mass lockouts across critical equipment.

## 9. Enhanced Open / OWE: encryption is not authentication

### 9.1. What is OWE?

**Opportunistic Wireless Encryption (OWE)**, powering **Wi-Fi Enhanced Open**, establishes per-link data encryption keys **without requiring users to enter a Wi-Fi password**. It lowers the risk of passive onlookers directly reading wireless traffic compared to traditional open Wi-Fi.

**Key limitation:** OWE **does not authenticate AP identity** via certificates like EAP-TLS; hence, an OWE network does not itself stop an AP impersonator or active man-in-the-middle attack. Sensitive application payloads still require valid HTTPS/TLS, and guest networks still require segmentation and access policies.

~~~mermaid
flowchart LR
    G["Guest device"] <-->|"OWE: encrypted Wi-Fi link"| A["Guest AP"]
    A --> FW["Guest firewall / isolation"]
    FW --> I["Internet"]
    G -. "TLS to protect applications" .-> I
    R["Rogue AP"] -. "OWE does not authenticate AP like PKI" .-> G
~~~

### 9.2. Open, captive portal, and OWE

| Network type | Wireless link protection | Wi-Fi-layer authentication | Key takeaway |
|---|---|---|---|
| Traditional Open | No WPA/OWE link data encryption | None | App TLS and guest isolation are even more vital |
| Open + captive portal | Usually unencrypted on link pre/post-portal if traditional open | Portal is an app-layer gate, not 802.11 link security | Never confuse a login page with WPA |
| Enhanced Open / OWE | Unique per-link encryption per OWE | No AP/user authentication like EAP-TLS | Better defense against passive sniffing; still needs TLS |
| WPA3-Personal | Link encryption with SAE and matching suites | Auth via shared password | Anyone knowing the password joins; no individual ID |
| WPA-Enterprise EAP-TLS | Link encryption and cert-based identity auth | Yes, when PKI is properly deployed | Fits enterprise governance |

### 9.3. OWE transition

Some venues broadcast **OWE transition** to accommodate open-Wi-Fi-only devices. Understand that older devices still attach via an **unencrypted open network**, so protection does not equal OWE-only. For newer networks with sufficient client support, consider OWE-only and publish clear client requirements.

## 10. Protected Management Frames (PMF / 802.11w)

### 10.1. What does PMF protect?

Historically, **802.11 management frames** lacked the protections applied to data frames, creating risks of spoofing certain control messages. **PMF** adds integrity/origin protection for **robust management frames within scope**, including **deauthentication and disassociation** frames once protection is properly negotiated/established.

PMF reduces the impact of certain management-frame spoofing on supporting hardware. Yet it:

- **Does not protect all management/control frames** across all stages.
- **Does not stop radio jamming** or physical interference sources.
- **Does not replace** WPA authentication, certificate validation, or network segmentation.
- **Does not guarantee** users won't be tricked into picking a fake AP sharing an SSID.

### 10.2. Optional, capable, and required

An AP announces PMF policy per mode and capability: **capable/optional** or **required**. When PMF is required, non-supporting clients fail standard attachment. When optional, clients may operate with or without PMF.

In certified **WPA3** modes, PMF is a key mandate; however, in **transition mode**, inspect **per-connection negotiated state** rather than assuming every client uses PMF just because WPA3 appears in the AP GUI.

### 10.3. Operating and testing PMF

Operations should collect:

- Percentage of clients supporting and having negotiated PMF.
- Association failure logs caused by PMF mismatch.
- Firmware/driver versions of devices failing under PMF required.
- Deauth/disassoc events over time and per AP/BSSID.
- Indicators of **RF interference, roaming, or weak signal** so not every drop is blamed on attacks.

Never deliberately flood deauths or transmit interference to test PMF on a live network. Instead, use **vendor-supported test features or an approved isolated lab**, checking negotiation results and logs.

## 11. Handshake, session keys, and lifecycle

### 11.1. PMK, PTK, and GTK

Across common RSN models, understand these components:

- **PMK (Pairwise Master Key):** input key material for establishing link keys, derived from PSK/SAE or Enterprise authentication.
- **PTK (Pairwise Transient Key):** pairwise key material for an STA–AP session, derived from negotiated values and exchanges.
- **GTK (Group Temporal Key):** key distributed/protected by the AP so clients can receive group-addressed frames from the AP.
- **IGTK (Integrity Group Temporal Key):** involved in integrity protection for eligible group-addressed robust management frames under PMF.

In standard RSN setups, the **4-way handshake** uses the PMK and exchanged nonces to prove possession of keying material and install link keys. Exact algorithms and key hierarchies vary with the chosen AKM/cipher. **Never share or log cleartext key material** while troubleshooting.

### 11.2. Conceptual 4-way handshake

~~~mermaid
sequenceDiagram
    participant A as AP
    participant C as Client
    Note over A,C: Both sides hold matching root keying material
    A->>C: Handshake details and AP nonce
    C->>A: Client nonce + message authentication
    A->>C: Confirmation and protected group key material as appropriate
    C->>A: Installation confirmation / completion
    Note over A,C: Link keys protect subsequent data traffic
~~~

This sequence is educational and does not replace protocol specifications. Implementation flaws in **key reinstallation/replay handling** have caused severe vulnerabilities; hence patching firmware, drivers, and OSs is an integral part of cryptographic security, not merely picking the right WPA label.

### 11.3. Roaming and reusing keying material

In enterprises running many APs on one SSID, roaming clients can use auth/key optimizations such as **PMK caching or 802.11r Fast Transition** where properly designed and supported, minimizing voice/video disruption while moving.

**Trade-off:** roaming mechanisms must honor **proper trust-domain bindings, management-frame protections, keys, and firmware**. Never blast all fast-roaming options across legacy IoT without compatibility testing and security-posture review.

### 11.4. Rekeying and revoking access

Rotating group keys per policy and managing sessions helps bound key lifecycles, yet **does not revoke someone holding a shared PSK**. On Personal networks, revoking an individual typically requires changing the password and updating all authorized devices. On Enterprise, you can revoke individual certs/accounts while also managing **live sessions, caches, and enforcement timing**; disabling an account does not necessarily cut an active session instantly.

## 12. Threat modeling: Wi-Fi encryption does not solve every risk

### 12.1. Assets and trust boundaries

Assets needing protection include **over-the-air data, accounts and private keys, laptops and IoT, APs/controllers, RADIUS/AAA, PKI, internal VLANs, DNS, and management networks**. Trust boundaries do not stop at radio waves: behind the AP sit switches, gateways, firewalls, the Internet, and application backends.

For example, a device sees the SSID `CORP` at work. An unmanaged AP can broadcast that same SSID because **network names do not prove identity**. With EAP-TLS and clients configured to check the right CA plus authentication server name, a spoofed AP/server cannot easily pass validation. If users are allowed to click past certificate warnings, that benefit collapses.

### 12.2. Scenarios to analyze

| Scenario | Risk | Mitigations | Limitations |
|---|---|---|---|
| Passive sniffing | Reading unencrypted traffic | WPA2-CCMP, WPA3, OWE; app TLS | Metadata and post-AP traffic remain observable |
| Weak WPA2-PSK | Credential guessing from captured data | Strong random passwords; SAE or Enterprise | Shared passwords remain hard to revoke per person |
| Evil twin / rogue AP | Luring clients onto fake AP | EAP-TLS, pinned CA/server name, MDM, WIDS | SSID and BSSID can be spoofed |
| Spoofed EAP server | Tricking devices into accepting wrong identity | Mandatory cert chain and server name checks | Misconfigured clients neutralize protection |
| Forged deauth/disassoc | Dropping Wi-Fi sessions | PMF required where clients support | Does not stop RF jamming |
| Radio jamming | Availability outage | RF survey, channel planning, redundancy | Encryption does not prevent jamming |
| Lost device with credentials | Unauthorized access with active credentials | MDM, per-device certs, revocation, NAC | Must handle active sessions and revocation delay |
| Rogue AP plugged into LAN | Unauthorized access point outside policy | NAC, switchport security, rogue detection | WPA on legitimate SSIDs does not protect open LAN jacks |
| Post-AP interception | Inspecting/tampering traffic on wired/Internet | HTTPS/mTLS, DNS protection, firewalls | Link encryption is not end-to-end |
| Misconfigured WPA transition | Clients fall back to weaker mode | Check negotiated AKM/cipher/PMF; WPA3-only roadmap | Some legacy clients incompatible |
| Driver/firmware bugs | Broken key/handshake protection | Patching, firmware inventory, vendor advisories | Correct WPA config can still contain implementation bugs |

### 12.3. Why hidden SSIDs and MAC filtering do not replace encryption

**Hiding an SSID** creates no cryptographic secret; the network name can still surface during connection exchanges or from pre-configured clients. **MAC allowlists** aid inventory and auxiliary policies, yet MACs can be changed/spoofed, and modern devices rely on **MAC randomization** for privacy.

Never use “hidden SSID + MAC filter” in place of WPA2/WPA3, EAP-TLS, or network segmentation.

## 13. Layered architecture for CORP, GUEST, IoT, and MGMT

| WLAN | Protection method | Access goal | Supplemental network controls |
|---|---|---|---|
| **CORP** | WPA3-Enterprise or WPA2-Enterprise EAP-TLS matching clients | Managed staff/devices reaching approved apps | NAC, MDM, VLAN/role, firewall, PKI, RADIUS HA |
| **GUEST** | OWE if supported; or approved guest mode | Internet, public services | Client isolation, block internal LAN, captive portal if needed |
| **IoT** | WPA3-Personal or legacy WPA2-AES-CCMP if unavoidable | IoT controller/broker/endpoints only | Separate VLAN, allowlists, device inventory, credential rotation |
| **MGMT** | Prefer isolated admin network; if Wi-Fi required, strong Enterprise auth | AP/controller management | Bastion, MFA, RBAC, ACLs, logging, separated admin path |

~~~mermaid
flowchart TD
    E["Employees"] --> C["CORP / Enterprise EAP-TLS"]
    G["Guests"] --> W["GUEST / OWE or guest policy"]
    I["IoT"] --> T["IOT / Dedicated SSID"]
    C --> R["AAA/RADIUS + PKI"]
    C --> VC["CORP VLAN / role"]
    W --> VG["GUEST VLAN"]
    T --> VI["IOT VLAN"]
    VC --> F["Firewall / microsegmentation"]
    VG --> F
    VI --> F
    F --> A["Allowlisted applications"]
    F --> N["Internet"]
    VG -. "DENY to internal assets" .-> A
~~~

This diagram shows intended policy; only **real flow tests from each network** prove segmentation works. Naming an SSID `GUEST` does not itself stop guests from reaching DATA.

### 13.1. Client isolation

WLAN client isolation can block direct communication between devices on the same Wi-Fi network, yet effectiveness depends on topology and AP/controller features. It **does not replace** inter-VLAN/zone firewalls or protect against alternate bypass paths.

### 13.2. Dependent services

Enterprise WLANs rely on **RADIUS/AAA, PKI/CA, DNS, DHCP, NTP, directories, MDM, and sometimes cloud controllers**. An AP properly configured for WPA3 still fails to authenticate clients if RADIUS drops, certificates expire, or clocks drift. Monitor dependency health and paths, with outage handling that **never falls back to open SSIDs**.

## 14. Choosing configurations and device compatibility

### 14.1. Decision matrix

| Question | Action |
|---|---|
| Do clients/APs fully support WPA3? | Prefer WPA3 with right auth model; test firmware/drivers |
| Have PKI/AAA and need individual revocation? | Prefer Enterprise EAP-TLS for CORP |
| Legacy gear supports only WPA2? | Isolate onto dedicated SSID/segment with AES-CCMP and replacement plan |
| Passwordless guest network? | Consider OWE; never confuse with AP authentication |
| Running WPA2/WPA3 transition? | Set expiry; verify negotiated AKM and PMF per client group |
| Need management-frame protection? | PMF required where config and devices permit |
| Hosting sensitive apps? | Maintain TLS/mTLS, DNS security, firewalls, identity, and monitoring |

### 14.2. 6 GHz and newer radio generations

The **Wi-Fi 6E ecosystem on 6 GHz** mandates modern security profiles including **WPA3 or Enhanced Open/OWE and PMF** per deployment/certification modes; you cannot simply lift a legacy WPA2-Personal SSID onto 6 GHz. Check radio, AP, driver, and vendor regulatory specifics.

**Wi-Fi 6, 6E, or Wi-Fi 7 denotes radio generation, not proof the device negotiated WPA3.** On dual-band/multi-band networks, verify the effective AKM/cipher/PMF per session.

### 14.3. WPS and onboarding

On organizational WLANs, **disable WPS if unneeded**, especially uncontrolled pairing modes. Prefer provisioning via MDM, Enterprise profiles, PKI, and secrets vaults. Never send cleartext PSKs/private keys over support tickets or chat.

## 15. Secure Wireless Encryption deployment workflow

1. **Inventory:** audit APs, SSIDs, radios, client OS/drivers, active cipher/AKM/PMF modes, firmware, and legacy IoT.
2. **Classify:** assign owners, data sensitivity, and required targets for staff, guests, IoT, and admin gear.
3. **Security policy:** define WPA2/WPA3, 802.1X, EAP, PKI, RADIUS identities, PMF, guest policies, and WEP/TKIP retirement plan.
4. **AAA and segmentation:** build RADIUS redundancy, CA/server certs, client cert provisioning, DNS/DHCP/NTP, roles/VLANs, and inter-zone firewalls.
5. **Pilot:** test representative devices across 2.4/5/6 GHz where present, roaming, sleep/reconnect, PMF negotiation, and EAP-TLS.
6. **Security checks:** valid connections pass, bad credentials/certs fail, guests stay out of DATA, IoT keeps minimal privilege.
7. **Rollout:** update in waves with safe rollback, tracking helpdesk volume, clients on legacy modes, and auth failures.
8. **Maintain:** audit firmware, rogue APs, certificates, PSK rotations, user/device lifecycles, and role mappings after network edits.

**Special note:** when AAA briefly fails, know exact policy for **already-authenticated sessions** and **newly joining devices**. Never make “network-wide fail-open” the default to preserve connectivity.

## 16. Monitoring and encryption evidence

| Data source | Useful fields | Avoid |
|---|---|---|
| AP/controller | SSID, BSSID, negotiated AKM/cipher/PMF, association errors | Treating advertised capability as proof all clients used that cipher |
| RADIUS/AAA | EAP method, auth result, server health, policy/role | Logging passwords, key material, or cleartext tokens |
| PKI/MDM | Cert age, enrollment/revocation, device posture | Checking cert validity while ignoring device compromise |
| Wireless IDS/WIPS | New APs, spoofed SSIDs, RF/association anomalies | Concluding “attack” solely from matching SSID |
| Firewall/flow | Segments, source/dest, denied/allowed flows | Inferring WPA cipher from IP traffic |
| Endpoint supplicant | Negotiated security, cert validation, handshake errors | Exposing internal SSIDs, user IDs, MACs, or credentials |

Measure metrics by SSID and device group: **actual WPA3-SAE session counts, EAP-TLS/PMF ratios, clients remaining on WPA2 or legacy ciphers, cert/RADIUS errors, roam latency, connection success rates, and firmware coverage**.

Wi-Fi logs can reveal people's locations by AP/BSSID and timestamp. Protect access, minimize personal data, and anonymize shared reports.

## 17. Read-only checks from client devices

These commands inspect networks you own or administer without **generating attack traffic or dumping cleartext keys**.

### 17.1. Linux with NetworkManager

~~~bash
# List detected Wi-Fi networks and advertised security capabilities.
nmcli -f IN-USE,SSID,SECURITY,SIGNAL device wifi list

# Interface status, e.g., wlan0; adjust for actual device.
nmcli -f GENERAL.STATE,GENERAL.CONNECTION device show wlan0

# Current AP link if iw is installed.
iw dev wlan0 link
~~~

Advertised SECURITY fields in scan results **do not prove which cipher/AKM negotiated on the active session**; check the client supplicant and AP/controller.

### 17.2. Linux with wpa_supplicant

~~~bash
# Active session state if Wi-Fi is managed via wpa_supplicant.
wpa_cli -i wlan0 status
~~~

Depending on driver and version, output may show SSID, BSSID, **key_mgmt, pairwise_cipher, group_cipher, and association state**. If using iwd or another stack, use its corresponding tool.

### 17.3. Windows

~~~powershell
# Connection details including Authentication and Cipher when provided by driver.
netsh wlan show interfaces

# Visible networks at the test location.
netsh wlan show networks mode=bssid
~~~

Never pass options exporting **cleartext saved keys** during verification. Redact internal SSIDs, BSSIDs/MACs, user IDs, or sensitive data in reports. Seeing “WPA3” on Windows alone does not verify right role/VLAN or properly authenticated EAP servers.

## 18. Wi-Fi configuration and access-flow test matrix

Testing stays strictly inside **test networks or approved environments** using authorized test gear. No need to spin up uncontrolled rogue APs, emit jamming traffic, or attack third-party networks.

| Test ID | Objective | How to check | Expected outcome |
|---|---|---|---|
| **AUTH-01** | Valid-cert CORP client connects | Check supplicant/RADIUS and AP logs | EAP-TLS succeeds, right role/VLAN |
| **AUTH-02** | Untrusted-cert client rejected | Use lab client profile distrusting CA or wrong server name | Never skips cert error; association/auth fails per policy |
| **AUTH-03** | Revoked credential/cert loses new access | Test on approved lab account/cert | New auth rejected per policy; live session handled per plan |
| **CIPHER-01** | WPA3-Personal actually uses SAE | Read negotiated key management on client/AP | Shows SAE and right cipher, no silent WPA2-PSK fallback |
| **CIPHER-02** | WEP/TKIP rejected | Audit AP/controller config and test legacy client in lab | Banned ciphers cannot negotiate |
| **PMF-01** | PMF required on target SSID | Inspect config and connection state | Compatible clients negotiate PMF; incompatible handled per policy |
| **OWE-01** | Guest uses OWE as designed | Check negotiated AKM/cipher, not just SSID name | OWE link encrypted, never mislabeled as user-authenticated |
| **GUEST-01** | Guest blocked from DATA/MGMT | Limited test connection to lab services in blocked zones | Firewall denies flow; no session |
| **IOT-01** | IoT reaches only controller/broker | Valid request plus blocked lab target | Allow/deny matches matrix |
| **CORP-01** | CORP reaches approved apps | Lab TCP/TLS/app with valid identity | Connects cleanly with right app permissions |
| **ROAM-01** | Roaming preserves security/sessions within bounds | Move test device between authorized APs | AKM/PMF stays intact, roaming SLA met |
| **AAA-01** | RADIUS HA or failure handling | Lab failure drill | New/existing sessions follow design; no public fallback SSID |
| **CERT-01** | Server cert matches name and valid dates | Inspect client validation logs and CA records | Wrong name/CA servers rejected |
| **IPV6-01** | Segmentation holds on IPv6 | Test IPv4/IPv6 from each VLAN/SSID | No IPv6 firewall bypass |
| **REG-01** | No regression post firmware/SSID/AAA updates | Re-run core tests | Clients do not silently fall back to weaker modes |

### 18.1. PASS, FAIL, and INCONCLUSIVE criteria

- **PASS:** independent evidence aligns with expectation—e.g., EAP-TLS client connects via proper RADIUS, valid server cert, right role, and accesses permitted services only.
- **FAIL:** evidence breaks policy—e.g., CORP accepts TKIP or an uncertified client reaches internal networks.
- **INCONCLUSIVE:** missing data or flawed test setup—e.g., AP lacks negotiated cipher logs, test machine fell back to cellular, target DNS broke, or firewall vantage point is unknown.

**Never equate a padlock icon next to an SSID or a ping timeout with verified security.** Combine link state, auth logs, and network-path testing.

### 18.2. Sample test report template

~~~yaml
test_id: CORP-EAPTLS-LAB-01
environment: authorized-isolated-lab
ssid: CORP-LAB
mode_expected: WPA3-Enterprise
eap_method_expected: EAP-TLS
server_identity_expected: radius.example.test
client_role_expected: CORP
evidence_required:
  - client-supplicant-state
  - ap-negotiated-akm-cipher-pmf
  - radius-authentication-result
  - server-certificate-validation
  - vlan-role-and-firewall-path
  - allowed-and-denied-flow-tests
result: pending
~~~

All details above are **hypothetical**, not asserting execution. Never save real private keys or passphrases in test records.

## 19. Troubleshooting: is the failure caused by encryption?

| Symptom | Possible causes | Evidence to inspect |
|---|---|---|
| Sees SSID yet fails to connect | AKM/cipher/PMF mismatch; association failure | AP/client capabilities, association reason code |
| WPA3-Personal fails on one model only | Driver/firmware lacks SAE or roaming bug | Hardware, firmware, negotiated AKM, logs |
| Only older gear joins WPA2, fails WPA3-only | Lacks SAE or mandatory PMF | Client compatibility matrix, AP security profile |
| EAP-TLS reports untrusted certificate | Missing CA, wrong server name, expired cert, clock skew | Client validation, CA path, system time, cert metadata |
| RADIUS returns reject | Cert/client identity/role/policy mismatch | RADIUS reason, MDM enrollment, account status |
| RADIUS unresponsive | Route, firewall, AAA service, DNS, or HA | Timeouts, RADIUS health, AP–AAA network path |
| Authenticated yet no IP | DHCP/VLAN/ACL error | Role mapping, DHCP lease, VLAN, gateway logs |
| Has IP yet fails internal apps | DNS, segmentation, proxy, TLS, VPN, or firewall | DNS query, route, 5-tuple, firewall logs |
| Drops while roaming | 802.11r/PMK caching, RF coverage, AP/controller, reauth | Roam timeline, AP transitions, RADIUS events |
| Unusual deauth spike | Weak/noisy RF, client roaming, driver bug, or suspicious frames | RF telemetry, signal, reason codes, PMF state |
| Guest reaches Internet yet enters DATA | Wrong guest segmentation/ACL or bypass path | Source role, gateway, firewall allow/deny, IPv6 |
| Many users blocked after PSK change | Un-updated credentials, devices rejoining old SSID | Credential rollout, client configs, change logs |
| Controller says WPA3 yet client uses PSK | Transition mode or different band profile | Per-client negotiated AKM, AP profile |
| App times out post Wi-Fi join | DNS/DHCP/route/firewall/app fault | Positive control, packet flow, target health |

### 19.1. Ordered investigation steps

1. **Pinpoint the exact SSID, BSSID, radio/band, and client** at failure time.
2. Check if client/AP share compatible **AKM/cipher/PMF**.
3. For Enterprise, check **EAP state, CA, server identity, client cert, and RADIUS response**.
4. If association/auth succeeded, check **role/VLAN, DHCP, DNS, routing, firewall, and app TLS**.
5. For roaming failures, compare AP timelines, 802.11r/caches, and RF data—not just RADIUS rejects.
6. Compare against a working **positive control** client on the same config.
7. Lower or alter security policy only with evidence and a **rollback plan**; never blindly disable server cert validation or PMF as a “quick fix.”

## 20. Case study: upgrading enterprise Wi-Fi with legacy IoT

### 20.1. Hypothetical context

A company has three device groups:

- **Employees** on SSID `OFFICE`, historically running WPA2-Personal with a single passphrase shared for years.
- **Printers/IoT cameras** supporting only WPA2-CCMP on current firmware.
- **Guests** using open Wi-Fi plus a captive portal.

Security wants to cut PSK exposure, separate access, add PMF, and improve passive-eavesdropping defense. IT wants zero mass user disconnects and no immediate forklift replacement of all IoT.

### 20.2. Target architecture proposal

| Group | Old state | Target state | Rationale |
|---|---|---|---|
| Employees | WPA2-Personal, shared PSK | WPA3-Enterprise or WPA2-Enterprise EAP-TLS during compatibility phase | Individual credentials, cert validation, per-user/device revocation |
| IoT | Shared PSK with staff | Dedicated IoT SSID/VLAN, WPA2-AES-CCMP if mandatory | Limits blast radius and internal flows pending device replacement |
| Guests | Open + captive portal | OWE where clients support, guest isolation and firewall | Passive link encryption without requiring passwords |
| AP management | Mixed in user network | Dedicated management VLAN, RBAC/bastion | Protects management plane |

### 20.3. Execution steps

**Step 1:** inventory APs, device counts, firmware, drivers, PMF/SAE/EAP-TLS support, and app flows. Flag legacy gear limited to WEP/TKIP: schedule **replacement or strict exclusion from the main WLAN** rather than leaving WPA/TKIP open.

**Step 2:** build PKI/AAA and provision managed-laptop certs via MDM. Enforce validating **exact server name/CA** on clients instead of letting users pick “Trust this server.”

**Step 3:** pilot Enterprise SSID `CORP-LAB`, testing PMF, roaming, and certificates. Never reuse the old passphrase for IoT/guest. Verify RADIUS auth pass/fail, role mapping, and firewall rules.

**Step 4:** migrate laptops to the main SSID. Provision a dedicated IoT SSID restricted solely to the controller and required DNS/NTP. Enable guest OWE where supported, keeping guest isolation and blocking CORP/DATA.

**Step 5:** verify negotiated modes on **real clients**, not just broadcast configs. Test CORP → apps (ALLOW), GUEST → DATA (DENY), IoT → controller (ALLOW), IoT → management (DENY), IPv6, and roaming edge cases.

**Step 6:** once groups finish migrating, retire the old SSID/PSK, enforce appropriate PMF, and schedule periodic reviews for un-upgraded IoT.

### 20.4. Sample evidence checklist

~~~text
LAB EXERCISE: Wi-Fi hardening migration (hypothetical)

Expected:
  Corporate clients: Enterprise auth + correct server identity
  Guest clients: encrypted OWE where supported, internal access DENIED
  IoT clients: CCMP only, narrow allowlist
  WEP/TKIP: unavailable on production SSIDs
  PMF: negotiated per policy and device capability

Evidence:
  AP/controller security and client state
  RADIUS success/reject and certificate validation
  Segmentation firewall logs + application checks
  Roaming, firmware and service health metrics

Outcome: PENDING LAB VALIDATION
~~~

**Lesson:** adopting WPA3 and EAP-TLS is a major step forward, yet **success** is measured by revocation capability, clean segmentation, avoiding false lockouts, and real link-state evidence.

## 21. Applied exercises

### Exercise 1 — Choosing a method

A small team has modern laptops and phones only, with no RADIUS/PKI. Should they prefer WPA2-PSK or WPA3-SAE? Why?

*Hint:* WPA3-Personal SAE when all hardware supports it, paired with a strong passphrase and segmentation; if per-person privileges are needed later, evaluate Enterprise.

### Exercise 2 — Enterprise authentication

An organization manages 1,000 laptops via MDM and needs per-employee revocation. Does sharing a single WPA3-Personal passphrase meet the goal?

*Hint:* suboptimal for attribution/revocation. Use 802.1X/EAP-TLS with certificates and matching per-device/per-user roles.

### Exercise 3 — Evil twin

A client spots two APs named `CORP`. Why is checking the SSID insufficient? What on the client reduces the risk of accepting a spoofed server?

*Hint:* SSIDs are trivially copied; with EAP-TLS, validate the CA and **exact authentication server name** locked down via MDM.

### Exercise 4 — OWE

A guest network uses OWE instead of open. Can you conclude the AP is authenticated and all MITM attacks are blocked?

*Answer:* no. OWE encrypts the wireless hop without Enterprise-style AP authentication; HTTPS/TLS and network policies remain necessary.

### Exercise 5 — PMF

An AP enforces PMF required, yet an older camera fails to connect. What approach avoids lowering security for the entire employee network?

*Hint:* check firmware/support and replace the camera if viable; if it must remain, put it on a dedicated restricted IoT network with a retirement timeline.

### Exercise 6 — WPA2 handshake

What risk does WPA2-Personal with a short, guessable PSK face if outsiders capture valid handshake frames?

*Hint:* risks offline password-guessing checks. Recommend long random passphrases and moving to SAE/Enterprise where feasible without providing exploitation steps.

### Exercise 7 — Wi-Fi vs. HTTPS

A user joins WPA3 and visits a plaintext HTTP service on the Internet. Does WPA3 keep data encrypted all the way to the server?

*Answer:* no. WPA3 protects the Wi-Fi hop; HTTPS/TLS is needed to protect application payloads beyond the AP.

### Exercise 8 — Enterprise certificate

After RADIUS rotates its certificate, clients fail EAP-TLS reporting wrong server identity. Should you disable server certificate validation?

*Answer:* no. Verify server name, CA chain, validity dates, system clocks, and MDM profile, then update configs properly per workflow.

### Exercise 9 — Guest segmentation

An OWE guest connects encrypted yet still reaches TCP/5432 on an internal database. What is the verdict?

*Hint:* link encryption passed its scope, yet **network segmentation FAILED**. Fix ACLs/firewalls/routes and test other paths including IPv6.

### Exercise 10 — Layer-by-layer diagnostics

A device reports WPA3-Enterprise authentication succeeded yet cannot access internal apps. List the troubleshooting order.

*Hint:* negotiated AKM/PMF → EAP/RADIUS → role/VLAN → DHCP/DNS → route/firewall → TLS/application. Do not blame every post-connect error on WPA3.

## 22. Wireless Encryption deployment checklist

- Removed **WEP/WPA-TKIP** from production WLANs with a replacement plan for unsupported clients.
- Selected **WPA3-SAE or WPA2/WPA3-Enterprise** suited to hardware capabilities and identity requirements.
- For Enterprise, clients **validate CA, RADIUS server name, and certificate**; no arbitrary server-validation bypasses.
- Established **PKI, MDM, individual certificates, revocation, and RADIUS/AAA redundancy** for EAP-TLS.
- Verified **negotiated AKM/cipher/PMF** on real hardware, not just broadcast SSID settings.
- Bounded **WPA2/WPA3 transition and OWE transition** with scope, expiry, and retirement plans.
- Enabled/required PMF per mode and device support; tested incompatibility handling.
- Kept Guest/IoT/CORP/MGMT on **dedicated roles/VLANs with firewall allowlists/denies and verified IPv4/IPv6**.
- Paired infrastructure with **TLS/mTLS, DNS security, app hardening, firmware updates, and rogue AP detection** at proper layers.
- Ensured diagnostic commands and logs **never leak passwords, private keys, tokens, or unneeded personal data**.
- Built test suite for **ALLOW/DENY, certificate validation, roaming, RADIUS failure, WEP/TKIP rejection, and rollback**.
- Documented **owner, timestamps, pre/post configs, test status, and review cadence** for every change.

**Conclusion:** securing Wi-Fi is more than picking a “WPA2” or “WPA3” label. Real assurance depends on **negotiated AKM/ciphers, identity and key governance, PMF, implementation quality, segmentation rules, and application TLS**. A sound design clearly answers **who connects, how they authenticate, how far traffic is encrypted, what network rights apply, and what evidence proves it**.

### References

- [NIST SP 800-153 — Guidelines for Securing Wireless Local Area Networks (WLANs)](https://csrc.nist.gov/pubs/sp/800/153/final): principles for designing and operating secure Wi-Fi networks.
- [NIST SP 800-97 — Establishing Wireless Robust Security Networks: A Guide to IEEE 802.11i](https://csrc.nist.gov/pubs/sp/800/97/final): RSN, 802.11i, and encryption/authentication foundations.
- [IEEE 802.11 Wireless LAN standards](https://standards.ieee.org/ieee/802.11/): IEEE 802.11 standard family and updates.
- [Wi-Fi Alliance — Wi-Fi Security](https://www.wi-fi.org/discover-wi-fi/security): WPA2/WPA3 generations, Enhanced Open, and certification rules.
- [RFC 3748 — Extensible Authentication Protocol (EAP)](https://www.rfc-editor.org/rfc/rfc3748): EAP framework.
- [RFC 5216 — The EAP-TLS Authentication Protocol](https://www.rfc-editor.org/rfc/rfc5216): EAP-TLS and TLS/certificate roles in authentication.
- [RFC 9190 — EAP-TLS 1.3: Using the Extensible Authentication Protocol with TLS 1.3](https://www.rfc-editor.org/rfc/rfc9190): EAP-TLS 1.3.
- [RFC 8110 — Opportunistic Wireless Encryption](https://www.rfc-editor.org/rfc/rfc8110): OWE model and authentication limits.
- [RFC 6614 — Transport Layer Security (TLS) Encryption for RADIUS](https://www.rfc-editor.org/rfc/rfc6614): protecting RADIUS transport where supported.
