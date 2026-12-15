# Enterprise authentication: authenticating enterprise Wi-Fi with 802.1X, EAP, and RADIUS

A company has hundreds of laptops, phones, and specialized devices. If every employee shares a single Wi-Fi password, whenever someone leaves or the password leaks, operations must rotate the key across countless devices. At the same time, a legitimate employee should not automatically be allowed onto the management network, and a contractor's machine must be restricted to approved services.

**Enterprise authentication** in wireless security addresses **verifying identity when a device joins the network**, combined with authorization and session key establishment. On enterprise Wi-Fi, the common architecture is **WPA2-Enterprise or WPA3-Enterprise using 802.1X/EAP with a RADIUS authentication server**. Instead of sharing one common password, individual users or devices can use distinct certificates, identities, and policies.

This is part of the **Wireless security** chapter under the **SECURITY_NETWORK_SECURITY** module. The Wi-Fi authentication layer must work alongside VLAN segmentation, firewalls, VPNs, IDS/IPS, DNS protection, monitoring, endpoint management, and cloud infrastructure. 802.1X reporting success **does not mean** a device is authorized to access every resource or that applications are already protected.

After this lesson, you will be able to:

- Distinguish WPA-Personal/PSK from WPA2/WPA3-Enterprise and understand the roles of 802.1X, EAP, and RADIUS.
- Describe the **supplicant → authenticator/AP → authentication server** path, EAPOL/RADIUS, and data-protection key establishment steps.
- Evaluate EAP-TLS, PEAP, EAP-TTLS, and other EAP methods based on authentication requirements and risk.
- Design trust stores, CAs, RADIUS server certificates, and client certificates; explain why **verifying the server certificate is mandatory**.
- Link authentication to authorization: dynamic VLANs, role-based policies, ACLs, Network Access Control (NAC), and device policies.
- Analyze risks from evil twins, credential harvesting, rogue APs, private key leakage, RADIUS misconfiguration, and roaming failures.
- Troubleshoot **association, EAP, RADIUS, four-way handshake, DHCP, DNS, routing, and TLS/application** failures layer by layer.
- Build a plan for testing, deployment, monitoring, certificate lifecycle management, and service recovery.

## 1. Why does enterprise Wi-Fi need a dedicated authentication mechanism?

Wi-Fi is a radio transmission medium: devices within coverage can detect the SSID and attempt to connect without plugging into a switch port. Therefore, the network must simultaneously answer:

1. **Authentication:** Which user or device is this, and does it have valid identity proof?
2. **Authorization:** Once authenticated, which segments and services may that subject access?
3. **Accounting:** Which sessions must be logged, at what time, via which AP, and how did they terminate?
4. **Confidentiality/integrity:** How is wireless-link traffic keyed and protected?
5. **Lifecycle:** When an employee leaves, a machine is lost, a certificate expires, or permissions change, how is access revoked or updated?

The first three are commonly called **AAA — Authentication, Authorization, Accounting**. The latter two require WPA/RSN mechanisms, key management, PKI, NAC, and device operations.

### 1.1. WPA-Personal vs. WPA-Enterprise

| Characteristic | Wi-Fi Personal | Wi-Fi Enterprise |
|---|---|---|
| Typical mechanism | WPA2-Personal/PSK or WPA3-Personal/SAE | WPA2/WPA3-Enterprise with 802.1X/EAP |
| Access identity | Usually based on a shared network key/password or equivalent | Can bind to user accounts, device certificates, and centralized policy |
| Revoking one device | Difficult when sharing a single PSK | Can disable that specific device's account/certificate/permissions |
| Large-scale administration | Simple initially; hard as staff and devices change | Requires AAA/PKI infrastructure, but offers granular governance |
| Role-based access | Not a core capability of a shared PSK | Can return suitable VLAN/role/ACL via RADIUS/NAC |
| Assets to protect | PSK or password, AP, security configuration | Certificates/keys, RADIUS/IdP, policy, supplicant, and network paths |

**WPA3-Personal with SAE is not the same as WPA3-Enterprise.** SAE improves shared-password authentication in the Personal model, whereas Enterprise uses 802.1X/EAP and AAA services.

Some vendors support **PPSK/MPSK** (per-device Personal keys) or custom identity management. Those features can fit certain IoT environments, but are not by default equivalent to 802.1X/EAP in authentication and identity assurance.

### 1.2. Enterprise Wi-Fi is not just a checkbox in the SSID list

An SSID named `CORP-WIFI` or toggling `WPA2-Enterprise` does not prove the system is secure. You must verify the **AP/controller, RADIUS server, EAP method, client certificate validation, authorization policy, key management, VLANs, firewalls, and monitoring**.

If users can bypass RADIUS server certificate verification by clicking a “Continue” button, an attacker's rogue device can exploit that to harvest credentials or force clients into an unsafe authentication flow.

## 2. 802.1X architecture: three roles and communication channels

**IEEE 802.1X** is a port-based network access control mechanism. On enterprise Wi-Fi, the three foundational components are:

- **Supplicant:** software on the laptop/phone/device using an EAP method to prove identity.
- **Authenticator:** AP or WLAN controller/NAS controlling whether the device may use the network; relays authentication messages.
- **Authentication server:** typically a RADIUS server verifying identity/certificates and policy; may integrate with directories, IdPs, PKI, and NAC.

```mermaid
flowchart LR
    C["Laptop / Supplicant"] -->|"802.11 + EAPOL<br/>over Wi-Fi"| A["AP / WLAN Controller<br/>Authenticator"]
    A -->|"RADIUS carrying EAP<br/>protected management network"| R["AAA / RADIUS Server"]
    R --- I["Identity / PKI / NAC<br/>Directory, CA, policy"]
    A -->|"After successful auth<br/>assign VLAN/role and encrypted data"| N["VLAN / Gateway / Firewall"]
    N --> S["Internal apps / Internet"]
```

During network joining:

1. The client discovers the SSID, evaluates advertised AP security modes, and performs appropriate association procedures.
2. The supplicant and authenticator exchange **EAP over LAN (EAPOL)** messages over the link.
3. The authenticator relays EAP to RADIUS; the AP normally **does not store all users' passwords or certificates** to verify locally like a user directory.
4. RADIUS processes the EAP exchange per configuration, checks credentials/certificates, and may consult identity systems.
5. If authentication and policy succeed, RADIUS returns an accept decision with appropriate authorization attributes.
6. The client and AP complete link key establishment; only then does the client gain an encrypted data path and obtain IP configuration.

**The term “802.11 authentication” does not encompass all of “802.1X/EAP authentication.”** A client may have completed an initial association step while still blocked from normal data transmission because EAP or key establishment has not completed.

### 2.1. Which segments carry EAPOL and RADIUS?

| Communication pair | Protocol | What to know |
|---|---|---|
| Client ↔ AP | EAPOL (EtherType `0x888e` in corresponding Ethernet framing) | Exchanges 802.1X/EAP messages, not DHCP or HTTP. |
| AP/controller ↔ AAA server | RADIUS, typically UDP `1812` for authentication | Carries EAP data and AAA results; can use other secure transports if supported. |
| AP/controller ↔ AAA accounting | RADIUS Accounting, typically UDP `1813` | Records start/stop/interim updates per capability and configuration. |
| Controller/NAS ↔ AAA dynamic authorization | CoA/Disconnect-Request, typically UDP `3799` where supported | Can adjust/revoke permissions after a client is already connected. |
| Client ↔ network resources | IPv4/IPv6, DHCP/SLAAC, DNS, TCP/UDP/TLS... | Works as expected only once network permissions, VLANs, and routing are right. |

Ports may vary by device or policy; some systems use legacy RADIUS ports or RADIUS over TLS/TCP. Check **actual ports and transports** rather than opening all RADIUS ports across the entire network.

### 2.2. Simplified 802.1X/EAP authentication sequence

```mermaid
sequenceDiagram
    participant C as Supplicant
    participant A as AP / Authenticator
    participant R as RADIUS / AAA
    participant N as VLAN / Network
    C->>A: Associate per SSID security
    A->>C: EAP-Request/Identity
    C->>A: EAP-Response/Identity
    A->>R: RADIUS Access-Request (EAP-Message)
    R-->>A: Access-Challenge (EAP-Message)
    A-->>C: EAP challenge
    C->>A: EAP response and EAP method exchange
    A->>R: Relay EAP response
    Note over C,R: Multiple EAP rounds may occur; EAP-TLS runs a TLS handshake
    R-->>A: Access-Accept + key material / attributes on success
    A-->>C: EAP-Success
    C->>A: Link key establishment (e.g., four-way handshake)
    A-->>C: Data protection keys complete
    A->>N: Place client into policy-assigned VLAN/role
    C->>N: DHCPv4, IPv6 RA/SLAAC/DHCPv6, application traffic
```

This diagram is logical: exact signaling order—especially EAP-Success delivery, key handshake, VLAN assignment, and accounting—varies by EAP method, WPA mode, driver, and controller; in practice, keying and authorization operations do not necessarily occur in a simple strictly linear sequence as illustrated.

## 3. EAP is a framing protocol; the EAP method determines authentication

**Extensible Authentication Protocol (EAP)** defines an authentication message-exchange framework supporting multiple **EAP methods**. 802.1X uses EAP, while RADIUS can transport EAP messages between the authenticator and the authentication server.

EAP **is not a password, a Wi-Fi encryption algorithm, or a fixed TLS protocol**. Critical security properties come from the chosen EAP method and how client and server validate identity.

### 3.1. Comparing common EAP methods

| Method | Typical authentication | Strengths | Risks/limitations |
|---|---|---|---|
| **EAP-TLS** | TLS with server certificate and client certificate | PKI-based auth; avoids sending user passwords in some models; fits managed fleets | Requires CA, cert issuance/revocation, private key protection, supplicant support |
| **PEAP**, e.g. PEAP + MSCHAPv2 | TLS tunnel verifying server; inner password auth | Integrates with existing accounts; broad device support in some settings | If client skips server cert check, evil twin/credential theft risk; MSCHAPv2 has own risks |
| **EAP-TTLS** | TLS tunnel to server, inner method like PAP inside tunnel | Flexible with password/identity systems | Must verify server/tunnel, check client support, and protect inner credentials |
| **TEAP** | Tunneled EAP supporting chaining multiple identities where capable | Can bind machine and user auth with policy | Support and configuration vary by OS/RADIUS/NAC |
| Other EAP methods | Method- and platform-dependent | Serves specialized systems | Never assume every method provides mutual authentication or suitable key derivation |

**For managed enterprise device networks, EAP-TLS is generally preferred** when PKI and provisioning capabilities exist. Final selection must still consider device capability, user/device identity requirements, certificate governance, compliance, and the deployment environment.

### 3.2. Why exercise caution with password-based authentication?

In PEAP/EAP-TTLS, a TLS tunnel can protect credentials when properly deployed, yet **the client must know it is talking to the right authentication server**. If a client trusts any certificate or clicks past a warning, a rogue AP can lure the device into authenticating against an untrusted server.

For password-based configurations:

- Enable CA verification and **allowed RADIUS server names**; never accept arbitrary certificates.
- Deploy Wi-Fi profiles via MDM/GPO/management tooling rather than having users manually pick methods and skip certificate warnings.
- Apply MFA or other identity controls at appropriate layers; application MFA **does not replace** secure EAP configuration.
- Avoid legacy EAP or inner methods not securely supported under organizational policy.

**An SSID labeled “Enterprise” does not protect credentials if the supplicant fails to verify the server.**

## 4. EAP-TLS: certificates, identity, and establishing trust

EAP-TLS uses TLS to authenticate both the **authentication server** and the **client** with certificates within the EAP method flow. It suits organizations able to provision certificates to laptops/devices and manage their lifecycle via MDM/PKI.

### 4.1. Two certificate types and who verifies them

| Certificate | Who presents it? | Who must verify it? | Purpose |
|---|---|---|---|
| **RADIUS/EAP server certificate** | AAA server or EAP-terminating component | Supplicant/client | Proves the client is talking to an **authorized authentication server**. |
| **Client certificate** | Supplicant/user/device | AAA/EAP server | Proves the client holds the private key matching an issued identity. |

Clients must not just check “certificate signed by some CA.” They should validate the **purpose-specific trusted CA, allowed RADIUS server name, validity period, key usage/EKU, revocation per policy, and certificate constraints** actually supported by the client.

For client certificates, the AAA server must check the chain, issuance policy, proper key usage/EKU, revocation status per deployment mechanism, and **mapping to an actual identity**. A cryptographically valid certificate belonging to the wrong device or tenant must not automatically grant network access.

### 4.2. Typical EAP-TLS flow

```text
Client (supplicant)       AP / authenticator       RADIUS/EAP server
        |                         |                        |
        |----- EAP identity ----->|---- Access-Request --->|
        |<---- EAP-TLS request ---|<--- Access-Challenge --|
        |                                                 |
        |  <==== TLS handshake, certificate exchange ====> |
        |  Client validates server cert/name and CA        |
        |  Server validates client cert, chain and policy  |
        |                                                 |
        |<------ EAP success -----|<--- Access-Accept ----|
        |---- 802.11 key establishment with AP ---------->|
        |                                                 |
        |        Allowed VLAN/role -> DHCP/DNS/traffic     |
```

The AP typically **relays** EAP messages between the supplicant and RADIUS. It does not need to decrypt and inspect all internals of the EAP-TLS session like the AAA server does. Passing EAP/RSN keying material must be protected per the AAA architecture and corresponding WPA mechanism.

### 4.3. Validating the RADIUS certificate on the client is critical

A flawed profile might configure:

```text
SSID:              CORP-WIFI
EAP method:        EAP-TLS or PEAP
Trusted CA:        Any CA / do not verify
Server name check: Disabled
```

**Never use the configuration above.** With a proper profile, the client must know **which AAA server names are permitted**, which CA is trusted, and how to behave on an invalid certificate. If the AAA certificate changes unexpectedly, the client must **reject or alert per policy**, rather than silently accepting.

Elements to verify:

1. Certificate chain leads to an organization-approved CA.
2. Server SAN/DNS name matches the approved RADIUS server list (as supported by the client).
3. Certificate is valid in time, uses acceptable signatures/algorithms, and is unrevoked per policy.
4. TLS version and EAP method are compatibly supported by supplicant/AAA.
5. Client certificate and private key are protected and non-exportable from the keystore where supported.

**Hostname validation in EAP server TLS and hostname validation in an application URL are two separate checks.** A browser reaching HTTPS securely does not guarantee Wi-Fi EAP verified the right server.

### 4.4. User certificate vs. machine certificate

| Option | Identity proven | Benefits | Considerations |
|---|---|---|---|
| **Machine/device EAP-TLS** | Managed device | Can connect before user login; suits updates/machine policy | Does not prove who is using the machine; requires machine and key protection |
| **User EAP-TLS** | User account with certificate | Permissions tied to individual | Login UX, user cert lifecycle, shared-device handling |
| **Chaining/multi-stage identity** | Combines machine and user where supported | Permissions based on both machine compliance and user | More complex; requires compatible supplicant, AAA, and NAC |

A machine authenticated with a device certificate may still have an unauthorized account logged into the OS. Access to sensitive apps must still be enforced by **IAM/app authorization**.

## 5. WPA2-Enterprise, WPA3-Enterprise, and link-protection keys

802.1X/EAP handles proving identity and supplying key-establishment material, while the **WPA/RSN** mechanism family organizes how data is protected on the Wi-Fi link. These two aspects are related but not identical.

### 5.1. After EAP success comes the four-way handshake

In standard WPA2-Enterprise architectures, the EAP exchange yields **keying material** so the supplicant and authenticator establish a key basis such as the **PMK (Pairwise Master Key)**. Next, the four-way handshake lets both sides verify shared possession of the PMK and install appropriate session keys such as the PTK; group keys/GTK are distributed via supported mechanisms.

```text
802.1X/EAP success → keying material → PMK
                                     |
                         AP <------> Client
                            four-way handshake
                                     |
                           PTK/GTK and data protection
                                     |
                           DHCP/IPv6 and applications
```

Exact **key hierarchy and handshake details vary** across WPA2, WPA3, security modes, and implementations. Do not assume this general handshake overview matches every step of WPA3-Enterprise 192-bit mode literally.

If EAP reports success yet the **key handshake fails**, the client may disconnect or fail to send IP data. Investigate **authentication failure** separately from **key establishment/RSN failure**.

### 5.2. WPA2-Enterprise vs. WPA3-Enterprise

| Attribute | WPA2-Enterprise | WPA3-Enterprise |
|---|---|---|
| Enterprise authentication mechanism | 802.1X/EAP | 802.1X/EAP |
| Data protection | RSN with supported cipher suites; AES-CCMP common | WPA3 requirements and cipher suites per mode/certification |
| Protected Management Frames (PMF) | May be supported/required depending on config, client, and AP | PMF required in corresponding WPA3 modes |
| EAP method | Depends on client and AAA | Depends on WPA3 mode, standard, and compatibility |
| Operations | Wider legacy compatibility; requires EAP/cert and cipher hardening | Stronger baseline per supported mode; requires client/firmware inventory |

**WPA3-Enterprise 192-bit security mode** is a specific mode with stricter cryptographic/algorithm and certificate requirements; **it does not mean** every network toggling “WPA3-Enterprise” automatically runs 192-bit mode. Verify standards and configs across AP/controller, AAA, and supplicants, including cipher suites, EAP methods, PMF, and PKI.

A WPA2-Enterprise deployment with EAP-TLS and proper certificate verification can be a secure choice during migration if devices lack full WPA3 support; maintain risk management and an upgrade plan. **Do not enable transition mode without evaluating downgrade mechanics and legacy device permissions.**

### 5.3. What does PMF protect?

**Protected Management Frames** under 802.11w/RSN protect certain **robust management frames** once an appropriate security context exists, helping reduce certain management-frame spoofing such as deauthentication/disassociation within PMF's scope.

PMF **does not encrypt all management frames**, does not block radio jamming, and does not guarantee an AP cannot be congested by wireless traffic. It is an added defensive layer, not a substitute for rogue AP detection, certificate protection, or RF design.

## 6. RADIUS and AAA: who decides post-authentication permissions?

RADIUS typically receives authentication messages relayed by the AP/controller, validates EAP against identity services, and returns an outcome:

- **Access-Request:** AP/NAS sends session info and EAP-Message to AAA.
- **Access-Challenge:** server requests additional EAP exchanges, potentially across multiple rounds.
- **Access-Accept:** AAA accepts and may return authorization/VLAN attributes and info needed for key establishment.
- **Access-Reject:** request is denied; controllers must never treat an error response as default permission.
- **Accounting-Request/Response:** session records per config, potentially including start/stop/interim.

**Access-Accept does not mean the client can enter every VLAN.** AAA policy should bind identity to device posture/role, trust level, location, time, and approved permissions.

### 6.1. A RADIUS shared secret is not a complete security mechanism

Traditional RADIUS over UDP uses a shared secret for certain protocol authentication/attribute-protection functions. **Never assume all RADIUS traffic is strongly encrypted and authenticated end-to-end merely because a shared secret is set.** Protection depends on protocol version/transport, configuration, network path, and attribute types.

Recommended practices:

1. Restrict which APs/controllers are permitted as **RADIUS clients/NASs**.
2. Use strong shared secrets, unique per device/group where appropriate; store in a secrets vault and rotate.
3. Protect the AP/controller–RADIUS path via a dedicated management network, ACLs/firewalls, VPN, or **RADIUS over TLS (RadSec)** if supported.
4. With RadSec, enforce proper certificates/PKI and server/client validation policies—do not just “turn on TCP.”
5. Never log shared secrets, client private keys, passwords, or raw EAP payloads that may contain sensitive data.
6. Restrict and audit **Change of Authorization (CoA)** capabilities; never let an untrusted party request Wi-Fi session changes.

### 6.2. RADIUS and directory/IdP are not a single service

A RADIUS server may terminate EAP-TLS and validate certificates itself, then query LDAP/Active Directory or another identity/PKI source to apply policy. Some cloud NAC/IdP platforms use different integration models.

An **identity/user management system** having MFA or strong password policies does not guarantee Wi-Fi authentication is safe if RADIUS–supplicant still accepts bad certificates or uses an unsuitable inner EAP method. Inspect the full path from device to AAA server.

### 6.3. Redundant RADIUS servers

Enterprise designs should include:

- At least two AAA endpoints or equivalent HA per SLA.
- DNS/IPs, routes, and firewalls allowing APs/controllers to reach AAA.
- Time synchronization accurate enough for certificate validity, log correlation, and policy.
- Identical CAs/trust stores, EAP method configs, and non-conflicting role mappings across nodes.
- Bounded controller timeouts/retries/failovers; monitor RADIUS latency and Reject/Timeout rates.

A backup RADIUS node can **return different policies** if configurations drift; as a result, a client sometimes lands in VLAN 10 and sometimes in quarantine. HA is meaningful only when functions and policies are tested consistently.

## 7. Authorization: dynamic VLANs, roles, and Network Access Control

After authentication, organizations can use **RADIUS authorization attributes** to assign a VLAN, role, ACL list, or other policy per AP/controller capabilities.

Logical example:

```text
EAP-TLS client authentication
           |
           v
AAA/NAC determines:
  device certificate = valid
  device posture     = compliant
  user role          = employee
           |
           v
Access-Accept + policy:
  role = EMPLOYEE
  VLAN = 10
           |
           v
AP/Controller applies VLAN 10 and connects traffic to gateway/firewall
```

Conditions like *posture compliant* or *user role* take effect only when **backed by real data sources, policies, and configured integrations**. A valid EAP-TLS certificate alone does not provide malware checks, patch levels, or the identity of the person currently logged into the OS.

### 7.1. Commonly used VLAN attributes

Standard RADIUS attributes commonly used in VLAN assignment models:

| Attribute | Illustrative logical value | Purpose |
|---|---|---|
| `Tunnel-Type` | `VLAN` | Indicates requested tunnel/assignment type. |
| `Tunnel-Medium-Type` | `IEEE-802` | Specifies Ethernet/802 medium. |
| `Tunnel-Private-Group-ID` | `"10"` | VLAN ID as a string representation in the attribute. |
| `Filter-Id` or vendor-specific attributes | `EMPLOYEE-ACL` | Requests/tags policy per product capability. |

These are **illustrative**, not copy-paste payloads for every AP/NAC. Some platforms support downloadable ACLs, role IDs, Security Group Tags, or dynamic policies via vendor-specific attributes.

### 7.2. Dynamic VLANs still rely on Layer-2/Layer-3 infrastructure

If AAA returns `VLAN=30` yet the trunk between AP and switch **does not permit VLAN 30**, the device may:

- Pass 802.1X authentication.
- Complete the Wi-Fi key exchange.
- Yet fail to get DHCP, reach the gateway, or be unexpectedly isolated.

Therefore, verify **SSID ↔ WLAN policy ↔ dynamic VLAN ↔ AP uplink/trunk ↔ switch ↔ DHCP/relay ↔ router/firewall**. Different VLANs separate Layer-2 domains; cross-VLAN reachability still depends on routing and firewall policy.

### 7.3. Role-based design instead of SSID-only design

| Subject | Recommended authentication | Illustrative segmentation | Access rights |
|---|---|---|---|
| Managed employee laptop | EAP-TLS with appropriate device certificate | `VLAN 10 - CORP` | DNS/NTP, Internet, authorized business services |
| Managed contractor device | EAP-TLS per contractor identity and policy | `VLAN 20 - CONTRACTOR` | Approved project applications only |
| Eligible BYOD | Approved EAP method and onboarding | `VLAN 30 - BYOD` | Restricted access, prefer apps via secure gateway |
| Non-compliant device | NAC policy/quarantine per supported mechanism | `VLAN 90 - REMEDIATION` | Only services needed to remediate and re-verify |
| IoT lacking 802.1X | Separate exception design; do not assume EAP-TLS | `VLAN 40 - IOT` | Required control/monitoring services only, anti-spoofing |

VLAN IDs and policies in the table are **examples**. Do not rely solely on an IoT MAC address as assured identity; if a device lacks 802.1X support, evaluate risk, segmentation, and supplemental authorization controls.

## 8. Reference architecture: from Wi-Fi to enterprise resources

Suppose a company has a managed SSID `CORP-WIFI` and a guest SSID `GUEST-WIFI`. Goals:

- Employees/devices with valid certificates run 802.1X/EAP-TLS and receive the right role.
- Guests cannot use employee identities/mechanisms without approval.
- RADIUS and WLAN management are unreachable from the guest network.
- Post-authentication, traffic still passes through network segmentation and application access policies.

```mermaid
flowchart TB
    E["Managed laptop<br/>EAP-TLS supplicant"] --> AP["AP / WLAN Controller<br/>SSID CORP-WIFI"]
    G["Guest device"] --> GP["Guest SSID / Portal<br/>separate design"]
    AP -->|"RADIUS via management network"| AAA["AAA / RADIUS HA"]
    AAA --> PKI["PKI / Identity / NAC"]
    AP --> S["Switch trunk / role mapping"]
    GP --> S
    S --> CORP["VLAN 10: CORP"]
    S --> GUEST["VLAN 20: GUEST"]
    S --> QUAR["VLAN 90: REMEDIATION"]
    CORP --> FW["L3 Gateway / Firewall"]
    GUEST --> FW
    QUAR --> FW
    FW --> APP["Internal apps / DNS / NTP"]
    FW --> NET["Internet egress"]
```

**This diagram depicts logical architecture, not the exact frame-forwarding diagram of every controller.** Systems may bridge locally at the AP or tunnel data to a controller; VLAN tagging and actual firewall placement vary by deployment.

### 8.1. Minimal access matrix

| Source | Destination | Example policy | Notes |
|---|---|---|---|
| AP/controller management | RADIUS AAA | Allow required auth/accounting/CoA transport | Restrict source/dest, protect AAA path |
| CORP clients | Internal DNS/NTP | Allow needed services | Ensure DNS path, proper IPv6 NDP/RA |
| CORP clients | Business API | Allow HTTPS to authorized endpoints | API must still check AuthN/AuthZ |
| CONTRACTOR/BYOD | Database/MGMT | Deny by default | Exceptions via approved workflow |
| GUEST clients | CORP/MGMT/AAA | Deny | Requires firewall policy and client isolation where applicable |
| REMEDIATION | Update/MDM/NAC service | Limited Allow | Do not grant broad production access |
| MGMT admin | AP/controller/AAA | Allow from authorized VPN/bastion | Strong auth and administrative audit |

If traffic between two zones routes on an L3 switch before reaching the intended firewall, that firewall **never sees and cannot block** those connections. Identify the real enforcement point, just as in any segmentation design.

### 8.2. DHCP/DNS after authentication

A classic failure: RADIUS returns `Access-Accept`, the client shows “Connected,” yet there is no Internet. Possible causes:

- Dynamic VLAN missing from allowed VLANs on the uplink.
- DHCP scope/relay or server not working.
- IPv6 RA/DHCPv6 and ICMPv6 blocked.
- Wrong DNS resolver or firewall blocking traffic to the resolver.
- Incorrect default route/ACL or proxy.

**Do not disable 802.1X** just to troubleshoot DHCP failures after auth already succeeded; investigate the right layer.

## 9. Deploying EAP-TLS: PKI, provisioning, and device lifecycle

To run EAP-TLS at scale, an organization needs a **Public Key Infrastructure (PKI)** or managed certificate service. This spans not just initial cert issuance, but the entire identity lifecycle.

### 9.1. Required components

1. **CA/trust model:** CAs issuing server and client certificates within a managed scope/trust chain.
2. **Registration/enrollment:** determines who/which device receives a certificate, checking authorization before issuance.
3. **Key generation/storage:** private keys generated/stored in TPM/Secure Enclave/OS keystore or suitable secret store; minimize exportability.
4. **Profile deployment:** distribute SSID, EAP method, CA certificate, server name, client cert selection, and PMF/RSN policy via MDM/GPO or trusted tooling.
5. **Renewal:** auto-renew ahead of expiration without mass disconnects during rollover.
6. **Revocation/disable:** mechanism to revoke certificates, cut access, and handle lost devices or departing staff.
7. **Audit:** retain issuance/revocation records and certificate → asset/user mappings over time, with restricted viewing access.

### 9.2. Server certificates and client certificates play different roles

| Attribute | Server certificate (AAA/EAP) | Client certificate |
|---|---|---|
| Who uses the private key? | AAA server | Device/supplicant |
| Name/identifier to pin | Client-approved RADIUS server name(s) | Device/user ID matching mapping policy |
| Common Extended Key Usage | `serverAuth` per capability/profile | `clientAuth` per capability/profile |
| Who checks it? | Client/supplicant | AAA/RADIUS |
| On expiry or revocation | Many clients may fail to authenticate | Relevant device or user fails to authenticate |

X.509/EKU profiles and verification mechanisms must align with the actual EAP method and platforms. **Having a seemingly valid CN is insufficient** if the client/server checks SAN/name, chain, or policy per configured settings.

### 9.3. Illustrative device onboarding workflow

```text
Device enters MDM / asset inventory
          |
          v
Verify ownership and baseline compliance
          |
          v
Enroll client certificate + secure private key
          |
          v
MDM pushes CORP-WIFI profile:
  EAP-TLS, trusted CA, allowed RADIUS server names
          |
          v
Client connects and validates server certificate
          |
          v
AAA validates client certificate + role policy
          |
          v
Assign VLAN/role, establish keys, get IP, and verify permissions
```

Do not ask employees to download private keys over email or upload keys to tickets. For devices without MDM/TPM support, evaluate appropriate enrollment and key-protection options.

### 9.4. Revocation does not instantly terminate every active session

When a user or device is revoked:

- AAA can reject **new authentication sessions** based on current account/cert status.
- An **active Wi-Fi session** may continue until reauthentication, timeout, or explicit disconnect per product behavior.
- CoA/Disconnect-Request or controller policies can terminate live sessions where supported.
- Certificate revocation checking (CRL/OCSP) varies in behavior and outage handling by configuration; test what happens when revocation status sources are unreachable.

Designs must define a **target revocation time** and real verification method, not merely delete a certificate record and assume the machine was evicted from the network.

## 10. Example supplicant configuration and inspection

The example below is for **Linux `wpa_supplicant` supporting EAP-TLS**, illustrating CA selection, RADIUS server name pinning, and client certificate. **This is not a full WPA3-Enterprise profile**; RSN/cipher/PMF selectors, key-storage methods, and interface names must match your AP/controller/OS.

```ini
# Illustrative network block in wpa_supplicant.conf.
# Files containing private key paths must have restricted read permissions.
network={
    ssid="CORP-WIFI"
    key_mgmt=WPA-EAP
    eap=TLS
    identity="device-042@corp.example.test"

    # Specific CA authorized to issue the RADIUS certificate.
    ca_cert="/etc/wifi/corp-radius-ca.pem"
    # Pin acceptable server name per supplicant capability.
    domain_match="radius.corp.example.test"

    client_cert="/etc/wifi/device-042.crt"
    private_key="/etc/wifi/device-042.key"
}
```

**Important caveats:**

- `key_mgmt=WPA-EAP` in the example reflects common WPA2-Enterprise/EAP config; it **does not automatically enable** all WPA3-Enterprise requirements. Verify the mode negotiated on client/AP and configure WPA3 appropriately if needed.
- `domain_match` must be supported by the running supplicant version and match the name in the certificate; on systems using `domain_suffix_match` or other mechanisms, check semantics so you do not inadvertently trust an overly broad scope.
- `identity` is only a logical EAP identifier; the server must map to a valid certificate/identity and never trust arbitrary self-declared strings.
- `client_cert` and `private_key` here are illustrative file paths. Production systems should favor hardware/OS keystores and managed enrollment, never storing shared private keys in repositories.
- Never add options that **skip certificate/CA validation** just because a connection is failing. Fix the trust chain, server name, or system clock instead.
- Do not apply untested configs to remotely managed production machines without a fallback connection path.

### 10.1. Client-side observation on Linux

```bash
# If using NetworkManager, inspect Wi-Fi status and connections.
nmcli device status
nmcli connection show --active

# View Wi-Fi link if the iw tool is available.
iw dev wlan0 link

# Inspect IP addresses and routes after authentication.
ip -br address
ip route
ip -6 route

# View network events (if the corresponding services are used).
journalctl -u NetworkManager --since "30 minutes ago"
journalctl -u wpa_supplicant --since "30 minutes ago"
```

`wlan0` may have another name; environments running NetworkManager, iwd, standalone wpa_supplicant, or another stack will have different commands/logs. Do not assume every system runs both `NetworkManager` and `wpa_supplicant` services.

### 10.2. Observation on Windows

```powershell
# Wi-Fi status and profiles at configuration level, read-only.
netsh wlan show interfaces
netsh wlan show profiles

# Recent WLAN AutoConfig events when logging is enabled.
Get-WinEvent -LogName 'Microsoft-Windows-WLAN-AutoConfig/Operational' -MaxEvents 20

# Check IP, gateway, and DNS after connecting.
Get-NetIPConfiguration
Get-DnsClientServerAddress
```

Windows can manage 802.1X profiles via Group Policy, MDM, and certificates in the certificate store. **Do not advise deleting profiles/reinstalling CAs** as a blind first step before diagnosing the issue, as it can destroy investigation evidence or lock the device off the network.

### 10.3. Verifying the AAA certificate on management systems

For a **readable** certificate file, an illustrative command:

```bash
openssl x509 -in radius-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

This shows what is inside the certificate file; it **does not prove** the supplicant sees that exact certificate, that the chain is trusted, that the private key matches, or that the server passes policy. Cross-check against RADIUS logs, client TLS validation, and the active certificate profile.

## 11. Roaming, reauthentication, and supporting mechanisms

In a large office, a laptop may move from a floor-1 AP to a floor-2 AP while keeping the same SSID. **Roaming** is the process of transitioning connections between BSSs/APs; good user experience may lead systems to use caching or appropriate fast-transition mechanisms.

| Mechanism | Primary function | Do not confuse with |
|---|---|---|
| **802.11r Fast BSS Transition (FT)** | Supports fast roaming via key/transition mechanisms | Not bypassing all security steps to “join Wi-Fi without authentication.” |
| **802.11k** | Assists with neighbor/radio measurement info | Not a certificate authentication mechanism. |
| **802.11v** | Supports BSS transition management/steering per client capability | Does not guarantee clients always follow AP recommendations. |
| **PMKSA caching** and related caches | Reduces repeating certain operations on reconnect/roam under conditions | Does not replace revocation, authorization, or lifetime policies. |
| **Periodic reauthentication/session timeout** | Can require re-checking identity/permissions | Should not assume one timeout value fits all devices/protocols. |

For VoWiFi/real-time calls, slow roaming can cause audio dropouts or app disruption. Yet enabling FT without verifying client/controller support can break association or key handshakes. Test across real device groups and firmware, measuring **roam latency, auth failures, and packet loss** rather than only RSSI.

If a client moves to a new VLAN after roaming without an IP-continuity design, application connections can drop even though EAP succeeded. Consider **mobility domains, L2/L3 roaming, policy continuity, DHCP/IPv6, and application sessions**.

## 12. Threat modeling for enterprise wireless authentication

The system protects multiple components: radio space, endpoints, CA, AAA, APs/controllers, switching/uplinks, DNS/DHCP, and post-authentication applications. Model threats around where spoofing or misconfiguration can occur.

| Threat | Condition/impact | Defenses to verify |
|---|---|---|
| **Evil twin / rogue AP** | Rogue AP uses lookalike SSID to lure clients | Supplicant checks cert and RADIUS name, MDM profiles, WIDS/WIPS per policy |
| **Credential harvesting** | PEAP/TTLS client skips cert verification or uses weak inner method | Pin CA/server names, prefer EAP-TLS, training, and MDM provisioning |
| **Client private key compromised** | Unauthorized party uses cert/key as a valid device | TPM/Secure Enclave/OS keystore, access controls, revocation, and lifecycle management |
| **RADIUS server/secret compromised** | AAA spoofed or policy/attributes tampered depending on context | Protect management plane, RadSec where supported, unique secrets, RBAC/audit |
| **Over-permissive RADIUS policy** | Valid client placed into management VLAN | Least privilege, role mapping, reviews, negative/positive tests |
| **Wrong trunk/VLAN** | Client authenticated, yet data lands in wrong zone or loses DHCP | Sync allowed VLANs, switch ACLs, DHCP relay, and path audits |
| **Unmanaged device uses valid account** | Only user authenticated, no posture/device binding | Device EAP-TLS, NAC/MDM, compliance-bound policies |
| **Replayed/fake management frames** | Can cause disconnects or Wi-Fi disruption if unprotected | Compatible PMF mode, firmware updates, RF monitoring |
| **Radio-layer jamming/DoS** | Wi-Fi service unavailable even while credentials remain safe | RF design, monitoring, HA, response plans; PMF does not stop jamming |
| **RADIUS unavailable** | New clients cannot auth, users lose access | AAA HA, failover testing, consistent certs/policies, runbooks |
| **Slow revocation** | Lost machine keeps an active session or unexpired credential | CoA/Disconnect, CRL/OCSP policy, session timeouts, and asset response |
| **MAC spoofing** | MAC-based access bypassed or inventory skewed | Never use MAC as strong auth; 802.1X certs and NAC |
| **IPv6 leakage** | Wi-Fi auth works yet IPv6 routes/firewalls are overly permissive | Dedicated IPv6 RA/DHCPv6, ICMPv6, and L3 policies |

### 12.1. Evil twin is an AAA identity-verification problem

Setting the same SSID as the corporate network does not give a rogue AP a trusted RADIUS certificate. If the supplicant **properly validates the CA and server name** and uses a secure EAP method, a spoofer struggles to complete authentication like legitimate AAA.

Conversely, if users can bypass certificate warnings or the profile fails to pin server names, an attacker can construct a rogue environment that exposes credentials in weaker EAP methods. **The primary defense is managed client profiles**, not merely hunting and disabling rogue APs in RF space.

### 12.2. Distinguish PMF, encryption, and authentication

- **802.1X/EAP:** verifies identity and supplies key basis.
- **WPA/RSN encryption:** protects data frames on the Wi-Fi link.
- **PMF:** protects certain robust management frames.
- **Application TLS/mTLS:** protects API connections and/or authenticates services end-to-end as designed.
- **Firewall/NAC:** controls which resources a client can reach after connecting.

No single control replaces the others. **A laptop authenticating via EAP-TLS still needs TLS and authorization when calling internal APIs.**

## 13. Investigation methodology: find the first failing step

When a user says “Wi-Fi doesn't work,” break it into verifiable states:

```mermaid
flowchart TD
    A["Client cannot reach application"] --> B{"SSID discovery / association stable?"}
    B -- No --> C["RF, SSID, band, WPA/PMF security, AP availability"]
    B -- Yes --> D{"802.1X/EAP succeeded?"}
    D -- No --> E["EAP method, server certificate, client cert, RADIUS AAA"]
    D -- Yes --> F{"Key handshake and policy/VLAN succeeded?"}
    F -- No --> G["RSN/cipher/PMF, key exchange, VLAN role, controller"]
    F -- Yes --> H{"Valid IP/gateway/DNS?"}
    H -- No --> I["Trunk, DHCP/relay, IPv6 RA, DNS resolver"]
    H -- Yes --> J{"Route/TLS/application succeeded?"}
    J -- No --> K["L3 firewall, route, VPN, TLS certificate, app auth"]
    J -- Yes --> L["Check UX, roaming, logging, and SLO"]
```

### 13.1. Symptom table by layer

| Symptom | Priority check point | Evidence needed |
|---|---|---|
| SSID not visible | RF/AP/SSID availability | AP status, radio/channel, device, and coverage |
| Sees SSID but fails association | WPA/RSN/PMF/client compatibility | AP association log, negotiated security capabilities |
| “Cannot validate server certificate” | CA trust, RADIUS server name, cert expiry, clock | Supplicant EAP/TLS logs, cert SAN/chain, allowed server names |
| EAP-TLS Rejected | Client certificate, identity mapping, CA/revocation, NAC policy | RADIUS reject reason, issuer/serial, asset/role |
| RADIUS timeout | AAA server reachability, transport, shared secret/trust | AP/controller logs, RADIUS ports, network flows, HA state |
| EAP Success then disconnect | Four-way handshake, RSN/PMF, or controller policy | EAPOL/key messages, AP logs, supplicant state |
| Connected but IP `169.254.x.x` | DHCPv4 incomplete or client fell back to link-local | VLAN assignment, DHCP Discover/Offer, relay, scope |
| IP in wrong subnet | Dynamic VLAN/RADIUS role or DHCP/SSID mapping error | Access-Accept attributes, AP VLAN, DHCP server identifier |
| Valid IP but no Internet | DNS, gateway, route, ACL/firewall, proxy | IP/mask, DNS response, traceroute, policy logs |
| Only one AP/zone fails | AP uplink, trunk, AAA connectivity, RF | AP name/BSSID, allowed VLANs, controller events |
| Call drops after roaming | FT/PMK cache/mobility, L2/L3 policy continuity | Roam timeline, key/auth logs, IP change, loss/latency |
| Only legacy devices fail to connect | WPA3/PMF/EAP method/cipher support | Client driver/OS, negotiated RSN, supported EAP |

**A RADIUS `Access-Accept` does not prove DHCP or Internet works.** **A valid DHCP lease likewise does not prove the user is authorized for the application.**

### 13.2. Distinguishing auth failures from certificate failures

Suppose a laptop reports `EAP-TLS authentication failed`. Possibilities:

1. Client does not trust the **RADIUS server certificate** (expected behavior if CA/name mismatches).
2. Client lacks a **client certificate** or cannot access its private key.
3. Server rejects the client certificate due to expiry, wrong CA, revocation, or policy mapping.
4. Client and server cannot negotiate a TLS/EAP method.
5. RADIUS did not receive required messages due to network/timeout.

Never fix this by clicking “disable validate certificate” or arbitrarily enabling a weak EAP method. Collect **supplicant and RADIUS reason codes** to pinpoint the failing step.

### 13.3. Observing EAPOL and RADIUS at the right vantage points

Example captures on authorized systems and interfaces:

```bash
# EAPOL on a link supporting visibility of these frame types.
# Interface name is illustrative; seeing EAPOL depends on capture point.
sudo tcpdump -eni wlan0 'ether proto 0x888e'

# On the management link between authenticator and RADIUS server:
sudo tcpdump -ni mgmt0 '(udp port 1812 or udp port 1813)'
```

**Notes:**

- APs/controllers may tunnel or proxy EAP exchanges, so capturing on one interface will not necessarily show every message in expected form.
- With RadSec, RADIUS runs over TLS/TCP; filtering only UDP `1812/1813` will miss that traffic.
- 802.11 capture, monitor mode, drivers, and encryption state affect observable data.
- EAP-TLS involves sensitive handshake data; packet captures and RADIUS logs must be protected per policy.
- Seeing an EAPOL packet at the client does not prove the AAA server received the EAP-Message; cross-check AP/controller/RADIUS logs.

### 13.4. Logs to correlate

| System | Useful fields | Do not infer |
|---|---|---|
| Supplicant/client | SSID/BSSID, EAP method, certificate error, state, timestamp | UI “Connected” does not mean every layer succeeded |
| AP/controller | Association, EAP/RSN result, RADIUS server, VLAN/role, disconnect reason | Association does not equal authorized app access |
| RADIUS | Appropriate username/outer identity, client cert result, Accept/Reject, policy ID, AAA node | `Access-Accept` does not prove gateway/routing works |
| DHCP/IPv6 services | Lease, client ID, VLAN, RA/DHCPv6, DNS/gateway | Current lease does not permanently tie an IP to a historical user |
| Firewall/NDR/IDS | Source/destination, flow, deny/allow, anomaly | IPs can be reassigned or NATted; flows do not authenticate users |
| MDM/PKI | Enrollment, cert serial/expiry/revocation, device compliance | An inventory record does not prove the device is clean right now |

In practice, **Calling-Station-Id** in RADIUS may hold the client MAC and **Called-Station-Id** may hold AP/BSSID/SSID in vendor-specific format. MAC randomization, adapter swaps, or shared devices can change these values; also correlate certificate serial/asset identity and **accurate event timestamps**.

## 14. Operating at scale and monitoring authentication quality

The 802.1X/RADIUS system sits on the critical path: if AAA fails, large numbers of new clients may lose network access. Metrics to measure include:

| Metric group | Question |
|---|---|
| EAP auth success/reject/timeout | Percentage of clients authenticating successfully by SSID/AP/EAP method/AAA node? |
| TLS/certificate errors | Are there CA, hostname, cert expiry, CRL/OCSP errors, or time skew? |
| RADIUS server latency | Is authentication slowing down and timing out under heavy load? |
| Retry and failover | Do APs fail over cleanly to secondary AAA, and are policies identical across nodes? |
| Unauthorized VLAN assignment | Are any clients landing in unexpected roles/VLANs? |
| Key handshake failures | On which client/firmware groups does EAP succeed yet four-way handshake fail? |
| Post-auth DHCP/DNS failure | How many devices authenticate yet fail to obtain IP/core services? |
| Roaming interruption | When switching APs, do auth/FT latency and packet loss impact real-time apps? |
| Certificates expiring | How many server/client certs are nearing expiration? Renewal success rate? |
| Policy changes / CoA | Who changed policy or issued disconnects; what were the result/rollback? |

### 14.1. Context-based alerting instead of raw counts

For instance, a **sudden spike in RADIUS Rejects at one AP** could stem from a broken new profile, radio trouble, a batch of devices with simultaneously expiring certificates, or unauthorized attempts. Break down by **SSID, AP/controller, EAP method, reason code, certificate issuer, AAA node, deploy time, and device type**.

Do not assume every Reject is a brute-force attack; nor assume high Access-Accept counts are healthy if policies are overly permissive. Metrics must tie back to **connecting into the right role**.

### 14.2. Rotating RADIUS certificates without downtime

1. Inventory AAA endpoint names, certificate SANs, CAs, expiry dates, and all supplicant/MDM profiles.
2. Issue the new certificate with the proper name and profile; prepare the authorized trust chain.
3. If changing CAs, plan an **overlap period trusting both old and new CAs** when aligned with policy—never skip validation.
4. Test EAP-TLS/PEAP across client groups, OSs, APs/controllers, and AAA nodes in staging/canary.
5. Roll out in waves, watch Reject/certificate errors, and confirm VLAN policies.
6. Verify AAA failover and roaming; avoid letting all nodes hold expired old certificates simultaneously.
7. Revoke/remove old trust on a verified schedule, keeping an administrative recovery path.

An expired server certificate can cause **thousands of clients to stop authenticating at once**; this is a very different operational blast radius than a single client certificate expiring.

## 15. Verifiable deployment plan

For networks currently using shared PSKs, roll out Enterprise in waves rather than switching the whole organization in one cutover.

### 15.1. Execution phases

1. **Inventory:** list devices, OS/drivers, Wi-Fi chipsets, EAP-TLS/WPA3/PMF support, and IoT/legacy devices.
2. **Identity & PKI:** choose method, cert enrollment, CA design, server names, trust distribution, and revocation.
3. **AAA/NAC:** build RADIUS HA, role/VLAN/ACL policies, accounting, management ACLs, and audit.
4. **WLAN design:** verify SSIDs, AP/controller security modes, RSN/PMF, roaming, VLAN trunks, firewalls, and DHCP/IPv6.
5. **Pilot:** a group of managed laptops spanning OSs/firmware, multiple APs, and a low-risk area.
6. **Positive/negative tests:** test valid and invalid users/devices, wrong/expired certs, wrong role policies, AAA node down, missing trunk VLAN.
7. **MDM rollout:** push profiles pinning CA and server names, never asking users to bypass warnings.
8. **Observation:** measure auth failures, RADIUS timeouts, key handshakes, post-auth DHCP, app connectivity, and roaming.
9. **Controlled cutover:** retire old shared PSKs on schedule; keep an administrative fallback path.
10. **Long-term operations:** rotation, revocation, threat monitoring, policy reviews, HA drills, and incident playbooks.

### 15.2. Minimum test matrix

| Scenario | Expected result | Evidence |
|---|---|---|
| Valid EAP-TLS device | Accept, enters designated role/VLAN | Client/EAP logs, RADIUS Accept + attributes, AP VLAN |
| Client distrusts RADIUS CA/name | Rejects server certificate | Supplicant TLS validation event |
| Invalid client certificate | Reject, denied CORP access | AAA reject reason, certificate mapping |
| Valid client with Contractor policy | Enters Contractor VLAN/role only | RADIUS attributes, firewall deny to sensitive zones |
| Primary RADIUS node unavailable | Client auths via backup node per design and SLA | AP failover logs, AAA node logs |
| Dynamic VLAN missing on lab uplink | Auth may succeed; DHCP/IP fails along test path | AAA Accept, AP mapping, trunk/DHCP capture |
| Roam between two APs | No severe disconnect relative to app target | Roam event, latency, key/auth state |
| Revoked certificate | New auth denied per revocation policy; live session handled per design | PKI/AAA logs and CoA/session status |
| IPv6 operation | Receives RA/default route and obeys IPv6 firewall | Interface config, RA/NDP, policy logs |

**Do not run outage-inducing negative tests on production** without an authorized change plan, dedicated test devices, and rollback. For evil twin testing, use only isolated labs and authorized synthetic data/certificates.

## 16. Practical troubleshooting scenarios

### Scenario A: Employee connected to a fake Wi-Fi yet corporate login failed

**Observation:** The device had “do not verify certificate” enabled in its PEAP profile and auto-connected to a lookalike corporate SSID in a public area.

**Problem:** An SSID name does not authenticate AP/AAA identity. When a client skips CA/server name validation, it risks talking to an authentication system controlled by someone else.

**Remediation:** Rotate/revoke credentials if exposure is suspected; investigate endpoint and identity logs; re-provision via MDM with an approved EAP method, trusted CA, and pinned server names. Do not try fixing this merely by renaming the SSID.

### Scenario B: EAP-TLS laptops fail only after RADIUS certificate renewal

**Observation:** Laptop A still connects, while laptop B reports certificate name mismatch; AP/RADIUS still works for some clients.

**Hypothesis:** The new server certificate's SAN does not match group B's allowed server names, or one AAA node is still presenting the old certificate.

**Verification:** Compare MDM profiles, CAs, SANs, validity dates, and the exact RADIUS node each client hits. Fix trust/naming/deployment; never disable certificate checking.

### Scenario C: Authentication succeeds yet no IP is assigned

**Observation:** RADIUS returns `Access-Accept` with `VLAN=30`; the supplicant reports EAP complete, yet the client gets IPv4 link-local `169.254.x.x`.

**Hypothesis:** VLAN 30 is missing on the AP uplink, VLAN 30 relay/DHCP scope is wrong, or firewall/port policy blocks DHCP.

**Verification:** Inspect AP/controller assigned VLAN, trunk allowed list, DHCP Discover/Offer, server identifier, and leases. Fix only the post-authentication data path.

### Scenario D: A regular employee lands in the management VLAN by mistake

**Observation:** AAA Access-Accept applies the management role even though the user is not in the authorized group.

**Hypothesis:** Policy group matching order is wrong, identity mapping failed, the certificate belongs to an old group, or AAA HA nodes have drifted configs.

**Verification:** Check RADIUS policy ID, user/device identity, directory groups, rule precedence, every AAA node, and actual VLAN/ACLs. Revoke improper permissions per procedure, then run **negative authorization** tests for other groups.

### Scenario E: Laptop authenticates yet slow roaming drops calls

**Observation:** When changing floors, AP association changes and full RADIUS/EAP runs every time; calls lose audio.

**Hypothesis:** FT/PMKSA caching is not working or incompatible; RF quality, client roaming algorithm, VLAN mobility, or DHCP could also contribute.

**Verification:** Measure roam timeline, EAP/RSN messages, RSSI, packet loss, and IP continuity. Do not enable 802.11r broadly without testing legacy clients.

### Scenario F: Many devices start getting EAP Reject at midnight

**Observation:** RADIUS Accepts drop sharply, with “certificate expired/not yet valid” errors rising across multiple APs.

**Hypothesis:** AAA server certificate expired, client certificates expired in a batch, system clocks skewed, or PKI revocation dependencies failed.

**Verification:** Distinguish server certificate errors from client certificate errors, check UTC/time sync, trust chain, and HA nodes. Restore valid certs/configs per process rather than disabling TLS validation.

### Scenario G: New AP works only for the Guest network

**Observation:** Guest SSID reaches the Internet normally; CORP-WIFI with 802.1X always times out.

**Hypothesis:** The AP is not properly registered as a RADIUS client/NAS, has the wrong source IP/shared secret, lacks route/firewall to AAA, or AAA policy does not recognize the AP.

**Verification:** Check AP management IP, AAA client inventory, whether Access-Request reaches the server, invalid authenticator/shared secret logs, transport, and NAS policy. **Guest working does not prove the AAA path works.**

### Scenario H: Legacy devices cannot join after enabling WPA3-Enterprise

**Observation:** New devices work fine, while old barcode scanners fail association or key handshake.

**Hypothesis:** Clients lack support for the deployed WPA3 mode, required PMF, cipher/AKM, or TLS/EAP method.

**Verification:** Inventory OS/drivers, RSN/AKM negotiation, AP/controller logs, and firmware. If legacy hardware must stay, separate its SSID/segment under a risk policy and replacement plan rather than downgrading the whole network.

## 17. Common misconceptions

| Claim | Accurate understanding |
|---|---|
| “A secret SSID is secure enough.” | An SSID is not strong authentication; SSID names can be learned or spoofed. |
| “WPA2-Enterprise is just a shared password.” | Enterprise typically uses 802.1X/EAP and AAA, distinct from Personal/PSK. |
| “EAP-TLS doesn't need server cert validation since there's a client cert.” | Clients must still verify the **RADIUS server**; otherwise they risk talking to an impostor. |
| “RADIUS Access-Accept means the Internet works.” | Four-way handshake, VLAN, DHCP/IPv6, DNS, routing, firewall, and applications still follow. |
| “Dynamic VLAN assignment protects all access.” | VLANs segment Layer 2; ACLs/firewalls and application AuthN/AuthZ are still needed. |
| “A MAC address is an authenticated device.” | MACs can change/be spoofed, especially with randomization. |
| “Setting a RADIUS shared secret encrypts all traffic.” | Traditional RADIUS transport has limits; protect the network path and consider RadSec. |
| “WPA3-Enterprise is always 192-bit mode.” | WPA3-Enterprise has specific modes/requirements; verify actual support. |
| “PMF prevents jamming.” | PMF protects only specific management frames; it does not eliminate interference/jamming. |
| “802.11r makes Wi-Fi skip authentication.” | Fast Transition has its own key mechanisms and security conditions; it does not open the network. |
| “Revoking a certificate cuts every session immediately.” | Account for active sessions, reauth intervals, and CoA/Disconnect if supported. |
| “Joining Wi-Fi means the machine is clean.” | EAP authenticates identity; compliance requires NAC/MDM/EDR signals and separate policy. |

## 18. Exercises and review questions

### Exercise 1. Why does the RADIUS certificate matter?

A laptop has a valid EAP-TLS certificate, yet its Wi-Fi profile does not pin the CA/AAA server name. What is the main risk?

**Hint:** The client cannot verify the identity of the server conducting EAP. You must trust an approved CA and check the exact RADIUS server name; a client certificate alone cannot stop evil twins.

### Exercise 2. EAP succeeds yet DHCP fails

A client is assigned `VLAN 30` by RADIUS, yet receives no IPv4 address. List at least four items to inspect.

**Hint:** RADIUS Access-Accept attributes, AP/controller VLAN assignment, trunk allowed VLANs, DHCP scope/relay, gateway, UDP traffic/policy, and DHCP logs.

### Exercise 3. WPA3 and PMF

An engineer claims “WPA3-Enterprise 192-bit is enabled,” yet all devices reuse old WPA2-Enterprise profiles and show no PMF. Can the system be confirmed in 192-bit mode?

**Hint:** No. Check negotiated AKM/cipher suite, PMF, EAP/TLS/certificate requirements, and certification/support across client/AP/controller.

### Exercise 4. User and device identity

A laptop authenticates via machine EAP-TLS, then a guest user logs into the OS. Where must that user's access to internal data be decided?

**Hint:** Machine certificates prove the device; user permissions require identity systems, appropriate NAC policies, and application-layer authorization—never relying solely on IP/VLAN.

### Exercise 5. Redundant AAA

Two RADIUS servers are both up, yet a client alternates between VLAN 10 and VLAN 90. Why?

**Hint:** Role policy, CA trust, certificate mapping, attributes, or group memberships may have drifted between the two nodes. Compare individual Access-Accepts and policy IDs.

### Exercise 6. RADIUS CoA and revocation

A device is flagged non-compliant while currently connected to Wi-Fi. Is deleting the certificate in the enrollment system enough to disconnect the session immediately?

**Hint:** Not necessarily. Check reauthentication intervals/triggers, revocation status, CoA/Disconnect, and ACL enforcement on live sessions.

### Exercise 7. Captive portal and 802.1X

Guest Wi-Fi uses a captive portal and hands out an IP before showing the login page. Can this be called EAP-TLS enterprise authentication?

**Hint:** Not by default. A captive portal is an application/web access flow; 802.1X/EAP and WPA-Enterprise have distinct authentication/key steps. Inspect the actual SSID security mode.

### Exercise 8. Monitoring visibility

SIEM sees many RADIUS Rejects for the same SSID across multiple BSSIDs. What should you correlate before declaring an attack?

**Hint:** EAP method, TLS reason code, AAA node, certificate expiry/CA, device/OS, RADIUS client identity, deploy window, roaming, RF, and anomalous identity activity.

### Exercise 9. Network segmentation

A contractor holds a valid EAP-TLS certificate and receives the Contractor VLAN, yet can still reach the database IP. Is EAP-TLS weak?

**Hint:** Not necessarily. EAP-TLS authenticates identity; controlling inter-VLAN/role traffic requires firewalls/ACLs and database/API AuthZ. Inspect the actual L3 path and rules.

### Exercise 10. Replacing a machine or rotating keys

A device receives a new certificate, yet RADIUS still rejects it. Which factors might differ?

**Hint:** CA/issuer, `clientAuth` EKU, identity mapping, certificate name, revocation, private key, clock, NAC/MDM policy, or differing server node configs. Collect evidence from supplicant and AAA logs.

## 19. Secure enterprise authentication deployment checklist

- [ ] Inventoried SSIDs, APs/controllers, client OS/drivers, and WPA2/WPA3/PMF/EAP support.
- [ ] Defined the supplicant → authenticator → RADIUS/AAA model, transport paths, and identity sources.
- [ ] Selected EAP methods by risk and manageability; prioritized EAP-TLS for managed devices where appropriate.
- [ ] Supplicant profiles **enforce CA and allowed RADIUS server name verification**; no arbitrary bypassing of certificate warnings.
- [ ] Client certificates have verified identity mapping, PKI enrollment, secure storage, revocation, and renewal.
- [ ] Server certificates across all AAA nodes have accurate SAN/EKU/CA/expiry and a zero-downtime rotation plan.
- [ ] RADIUS management plane is segmented; APs/NASs are allowlisted, using strong shared secrets and/or RadSec where capable.
- [ ] AAA HA/failover tested with synchronized policies and trust stores, not merely open ports.
- [ ] WPA/RSN negotiated modes, ciphers, PMF, and four-way handshakes verified on real clients/APs.
- [ ] Authorization binds to role/device/user/posture from authorized sources, not merely MAC or SSID.
- [ ] Dynamic VLANs/ACLs and AP uplinks/trunks, DHCP/relays, IPv6 RA, DNS, and routing/firewalls tested end-to-end.
- [ ] Guest/BYOD/IoT/remediation reside in controlled zones without arbitrary reachability to MGMT/AAA/databases.
- [ ] Roaming/802.11r/k/v and PMK caching tested with legacy gear, real-time apps, and policy continuity.
- [ ] Logs captured for association, EAP/TLS, AAA, key handshake, VLAN, DHCP, firewall, and application requests with consistent timestamps.
- [ ] Detection covers rogue APs/evil twins, and risks like credential harvesting, cert/key theft, and fake RADIUS are evaluated.
- [ ] Identity revocation verified for both new and active sessions; CoA/Disconnect controlled and audited.
- [ ] Alerts configured for certificate expiry, RADIUS Reject/Timeout, key handshake failures, wrong VLANs, auth latency, and AAA failover.
- [ ] Positive and negative tests executed within authorized scope, with pilot/canary, fallback admin access, and rollback.
- [ ] Do not confuse successful Wi-Fi connectivity with application access permissions; keep AuthN/AuthZ, TLS/mTLS, and firewalls distinct.

**Remember:** Enterprise authentication is more than toggling `WPA2-Enterprise` or `WPA3-Enterprise` on an AP. The core lies in **mutually verified identity via EAP**—especially validating the AAA certificate—**properly established Wi-Fi keys**, and **least-privilege post-authentication network access by role**. Combining PKI/MDM, RADIUS HA, NAC, VLAN/firewalls, IDS/IPS, and monitoring enables enterprise Wi-Fi to scale smoothly while reducing risks from shared passwords, rogue devices, and segmentation gaps.
