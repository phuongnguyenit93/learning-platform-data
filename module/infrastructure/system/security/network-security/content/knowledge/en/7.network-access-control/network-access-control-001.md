# Who Is Allowed to Connect to the Network? Network Access Control Foundations

A device plugged into an Ethernet port, connected to Wi-Fi, or logged into a VPN is not necessarily allowed to access every resource in an organization. The question **“Who is allowed to connect to the network?”** belongs to the **Network Access Control (NAC)** problem: identifying **who** or **which device** is requesting a connection, **where it is allowed to go**, **under what conditions**, and **what needs to happen when conditions change**.

In the **SECURITY_NETWORK_SECURITY** module, NAC is a defensive layer that binds **identity and device state** to network segmentation, firewalls, VPNs, IDS/IPS monitoring systems, and cloud infrastructure policies. NAC works alongside DNS protection, wireless security, and connection authentication to limit lateral movement by unauthorized entities. However, **being granted permission to join the network does not mean being granted permission to use every application**: each service must still perform appropriate authentication and authorization.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **authentication**, **authorization**, and **accounting** in network access control.
2. Explain how **IEEE 802.1X**, EAP, switches/APs, and RADIUS coordinate in an authentication session.
3. Identify access control approaches for **corporate-managed devices, BYOD, guests, IoT devices, and remote users**.
4. Build authorization policies based on **identity, role, device posture, and risk level**.
5. Interpret **allow, restrict, quarantine, deny, and revoke** decisions.
6. Analyze logs and verify whether NAC operates consistently with segmentation, VPN, and firewall designs.

## 2. What Problem Does NAC Solve?

In an office network without proper access control, simply knowing a shared Wi-Fi password or plugging into an active switch port can allow a device to obtain an IP address and see other systems on the same network. When the list of devices changes constantly, managing access solely by MAC address, IP, or static VLANs makes it difficult to maintain a consistent policy.

NAC places a **decision and enforcement point** before or during the connection establishment process:

~~~text
User / Device
         │
         ▼
Access point: switch, Wi-Fi AP, VPN gateway
         │
         ├── Collect authentication / context information
         ▼
Authentication and policy system
   ├── User / device identity?
   ├── Role / group / permissions?
   ├── Device posture / trust level?
   └── Location, time, risk level?
         │
         ▼
Decision: allow / restrict / quarantine / deny
         │
         ▼
Enforce at switch / AP / VPN / firewall
         │
         ▼
Monitor and re-evaluate when conditions change
~~~

NAC can be deployed in different forms, from **802.1X at the link layer** combined with device management systems and RADIUS, to authorization policies at a VPN or access gateway. Not every product collects every type of information; it is important to understand the exact enforcement point and level of authentication each solution supports.

### Authentication, Authorization, Accounting (AAA)

| Component | Question | Example in NAC |
|---|---|---|
| **Authentication** | Who are you, or does this device have a trusted identity? | Verifying a device certificate via EAP-TLS, authenticating an account against an identity system |
| **Authorization** | Which resources is the authenticated identity allowed to access? | Assigning an employee VLAN, applying an ACL that allows only DNS, internal HTTPS, or approved servers |
| **Accounting** | Who connected, when, from where, and for how long? | RADIUS accounting logs, switch/AP sessions, join/leave timestamps, data for investigation |

**Successful authentication does not automatically imply broad authorization.** A valid account on a device that does not meet policy may only be allowed to access a remediation network. Conversely, a connection allowed onto a guest network has only narrow permissions even though the user may have provided an email or registration details.

## 3. Factors That Determine Access Rights

A high-quality NAC decision usually evaluates multiple attributes rather than relying solely on IP or MAC:

| Factor | Illustration | Limitations to Note |
|---|---|---|
| **User identity** | Employee, administrator, contractor, guest | Accounts can be compromised; permission groups must be synchronized and revoked on time |
| **Device identity** | Organization-issued machine certificate, device enrollment record | Certificates require private key, expiration, revocation, and device lifecycle management |
| **Device posture** | Disk encryption enabled, managed device, OS version compliant with policy | Posture is a point-in-time signal; it does not prove the device is immune to attack |
| **Role or purpose** | Point-of-sale terminal, developer laptop, IP camera, printer | Devices on the same physical network may require completely different network permissions |
| **Connection point** | Switch port, SSID, VLAN, VPN, branch network | Location can be spoofed or changed; it should not be treated as identity on its own |
| **Risk context** | Unusual location, access time, EDR alerts | Avoid using untrusted signals to automatically grant overly broad permissions |
| **Destination and traffic type** | Managed DNS, internal APIs, administrative services | Must be supplemented with firewalls, ACLs, application identity, and application-level authorization |

Two key principles are **least privilege** and **default deny (denying unpermitted access by default)**. Policy should clearly define the conditions required to grant a specific set of permissions and how to handle cases where the system cannot verify those conditions.

For example, an employee using a corporate laptop with a valid machine certificate, compliant device posture, and valid login may join the employee network. That same person using an unregistered personal device may only get Internet access via a guest network or an authorized service portal. The difference stems from **context and policy**, not just the account name.

## 4. IEEE 802.1X Architecture: Authenticating Before Granting Access

**IEEE 802.1X** provides a **Port-Based Network Access Control** mechanism commonly used on Enterprise Ethernet and Wi-Fi. There are three main roles:

- **Supplicant:** authentication software on the device requesting connection, such as a laptop running an 802.1X client.
- **Authenticator:** a switch or access point that manages the port/connection session and relays authentication messages.
- **Authentication server:** the system that verifies credentials and evaluates policy, typically using **RADIUS**; it may integrate with a user directory, PKI, or other identity platform.

~~~text
Laptop (Supplicant)        Switch/AP (Authenticator)          RADIUS / Policy
        │                           │                               │
        │── EAP over LAN (EAPOL) ──>│                               │
        │<──── EAP exchange ────────│── RADIUS Access-Request ─────>│
        │                           │<── Access-Accept / Reject ────│
        │<── Result notification ───│                               │
        │                           │                               │
        │        If authorized: open the appropriate access port    │
        │───────── Traffic per VLAN / ACL / policy ────────────────>│
~~~

The diagram shows a high-level flow. In practice, the switch/AP typically encapsulates or forwards **EAP messages** between the supplicant and the server over RADIUS. The server can return attributes to assign a VLAN, ACL, or role if the authenticator supports them. Permission provisioning also depends on system configuration and vendor policies.

### 4.1. Sequence of a Connection Attempt

1. The device plugs in a cable or associates with an Enterprise SSID; the authenticator recognizes a session that is not yet fully authorized.
2. The supplicant and authenticator exchange **EAPOL/EAP** to initiate authentication. While unauthorized, the 802.1X port controls normal traffic via the **controlled port** mechanism; this should not be understood as blocking every frame unconditionally.
3. The authenticator sends authentication data to the authentication server, usually over RADIUS.
4. The server verifies credentials using the configured EAP method, then returns a result; NAC policy may also require additional device information or user attributes.
5. If accepted, the authenticator enables the connection with the returned/configured privilege level. If rejected, the device may be denied or placed into a restricted zone according to policy.
6. The device may undergo **reauthentication** or a permission change when the session, identity, certificate, device posture, or policy information changes.

**Protocol note:** EAP is a framework for exchanging authentication methods, not a password type. **EAPOL** transports EAP over a LAN between the supplicant and authenticator. **RADIUS** typically exchanges authentication, authorization, and accounting information between the authenticator and the server. Plain RADIUS and TLS-protected RADIUS (e.g., RadSec) have different transport protection characteristics and must be designed according to the organization's platform and security requirements.

### 4.2. EAP-TLS and Certificate-Based Authentication

**EAP-TLS** uses TLS and certificates for authentication; when properly configured and deployed, it binds identity to possession of the device/user's private key and verifies the authentication server. It is a strong choice in managed-device environments because it does not rely on sending shared passwords over Wi-Fi.

An EAP-TLS deployment requires:

- **PKI and certificate issuance workflow:** who is issued a certificate, whether it is issued to a user or machine, where the private key is stored, and when it is renewed or revoked.
- **The client must verify the server's identity:** configure trusted CAs and the authentication server's name/identifier; if verification is skipped, the risk of tricking clients into connecting to rogue authentication infrastructure increases.
- **Attribute-based authorization:** having a valid certificate is not enough to join every VLAN; it must map to the appropriate device, role, and posture.
- **Handling expired certificates / lost devices:** maintain revocation, renewal channels, and a limited remediation zone to avoid widespread disruption.

Other methods such as PEAP may suit certain legacy systems or practical constraints, but require evaluating server authentication capabilities, credential types, and exposure risks when users misconfigure settings. Never advertise a method as secure based solely on its name.

## 5. Policy Design: Who Gets Into Which Network?

The question “who is allowed to connect” should be translated into a testable **source–destination–condition matrix**:

| Connection Group | Accepted Conditions | Recommended Network Access | If Conditions Are Not Met |
|---|---|---|---|
| **Managed employee laptop** | Valid user/device authentication, posture compliant with policy | Employee VLAN/role; access only to required services | Remediation zone or deny depending on risk level |
| **Administrative workstation** | Admin identity, managed device, strong authentication, and stricter policy | Only approved management subnets/ports | Deny admin privileges; do not grant admin VLAN by default |
| **Personal device (BYOD)** | Enrolled per policy or accepted guest network terms | Internet and dedicated BYOD resources if permitted | Restricted guest network or deny |
| **Short-term guest/partner** | Authenticated or sponsored guest account per organizational policy | Internet; isolated from internal resources | No connection |
| **Printer/camera/IoT** | Managed identity and port/device meeting onboarding workflow | IoT VLAN and ACLs allowing only required operational servers | Quarantine VLAN or port disabled |
| **Remote employee via VPN** | Identity + MFA/strong method and device posture check if applicable | Only networks/services needed for work | Deny or restrict VPN connection |

The matrix above is a **design example**, not a standard configuration applicable to every enterprise. Specific VLAN tags and inspection levels must be tailored to assets, the risk model, and the capabilities of switches/APs/NAC.

### 5.1. How Do Role, VLAN, and ACL Differ?

- **Role** expresses a permission group from a policy perspective, such as `employee`, `contractor`, `guest`, or `managed-iot`.
- **VLAN** partitions a Layer 2 broadcast/link domain. A VLAN can help isolate some traffic, but it does not authenticate identity on its own or guarantee that routed traffic between VLANs is blocked.
- **ACL/firewall rule** enforces restrictions on source, destination, protocol, port, or other platform-supported attributes; it can be applied at a port, switch, gateway, or workload.
- **Applications** still need to enforce user/service-level authorization, especially once a connection reaches the backend.

For example, both employee machines and administrative machines may join the internal network, but only authenticated, compliant administrative machines are allowed to connect via SSH/RDP to operational systems. Assigning everyone to the same “trusted” VLAN while skipping ACLs and application authorization prevents NAC from achieving its goal of limiting blast radius if a device is compromised.

### 5.2. Decisions That Must Be Clearly Defined

A minimal policy should define:

~~~text
ALLOW:
  Identity authenticated, device compliant, role authorized.
LIMIT / REMEDIATE:
  Valid identity, but missing configuration or device needs updates.
QUARANTINE:
  Device under investigation or showing high-risk signals; minimal support channel still needed.
DENY:
  Authentication failed, unauthorized, or access revoked.
REVOKE / REEVALUATE:
  Access re-evaluated when user leaves, device is lost, posture changes, or session expires.
~~~

**Quarantine** does not always mean “complete loss of connectivity.” In many designs, a quarantine VLAN/ACL may permit minimal access to DHCP, DNS, certificate enrollment, device updates, or a support portal for remediation. This destination set must be carefully restricted so it does not become a bypass into the internal network.

## 6. Devices That Do Not Support 802.1X: The IoT and MAB Problem

Legacy printers, IP phones, measurement equipment, or cameras may lack a suitable 802.1X supplicant. Some systems use **MAC Authentication Bypass (MAB)**: the switch sends MAC address information to the control server to look up the applicable policy.

**MAB has clear security limitations:** MAC addresses can be cloned or spoofed. MAB should only be a fallback mechanism for devices incapable of strong authentication, paired with additional controls:

1. Register the device with a specific owner, location, port, and function.
2. Separate it into a **dedicated IoT VLAN/role**, avoiding direct access to the entire internal network.
3. Restrict connections to only the necessary management services using ACLs/firewalls.
4. Combine with MAC-to-port monitoring, DHCP snooping/IP Source Guard, or compatible controls; each measure has its own scope and prerequisites.
5. Periodically review the device inventory, access rights, and lifecycle; migrate to 802.1X/certificates when devices are replaced or upgraded.

A NAC system may also use **profiling** based on DHCP, DNS, traffic characteristics, or switch telemetry to infer device type. However, profiling is **signature-based classification**, not identity authentication with certificate-level assurance. Using profiling results to grant overly broad access is risky.

## 7. Enterprise Wi-Fi, Guest Networks, and Captive Portals

### 7.1. Enterprise Wi-Fi

With Enterprise Wi-Fi, devices can use 802.1X/EAP alongside appropriate wireless security modes. When properly configured, verifying the server's identity and using certificates reduces the risk of connecting to a rogue access point simply because it broadcasts the same SSID.

An SSID **is not itself an authenticated identity**. An attacker can set up an access point with an identical or similar SSID to a legitimate network. Defenses include deploying managed Wi-Fi profiles, EAP-TLS authentication with strict server certificate verification, and rogue AP monitoring.

### 7.2. Captive Portals and Guest Networks

A **captive portal** can require registration, acceptance of terms, or login before opening Internet access. It is useful for managing guest access, but **does not replace strong device authentication**, and not every captive portal protects all wireless traffic.

A guest network should:

- Only reach the Internet or explicitly published services.
- Be isolated from employee laptops, administrative machines, and IoT devices.
- Enforce session, bandwidth, or time limits when needed.
- Have DNS, DHCP, and OS update paths configured according to usage requirements.
- Log activity in accordance with the organization's security and privacy policies.

Never rely on a single long-lived shared Wi-Fi password as the sole control for a network containing sensitive systems.

## 8. NAC in VPN, Zero Trust, and Cloud

Traditional NAC typically decides whether a device can join **LAN/Wi-Fi**; modern environments extend the problem to **remote access, service-to-service connections, and cloud workloads**.

### 8.1. VPN Remote Access

A VPN can authenticate users via accounts, MFA, certificates, or equivalent configured methods. After login, the VPN typically assigns an address and routes to permitted resources. Therefore, policy must also decide:

- Which group the user belongs to, and whether the device is managed?
- Should they access administrative resources or only business applications?
- Does the user need a full-tunnel VPN or only specific routes/services?
- Is access revoked when a certificate expires, an account is locked, or a session ends?
- Is VPN traffic routed through firewalls/IDS/IPS and logged in the right places?

**Having an encrypted VPN tunnel does not mean all traffic inside it is trusted.** Internal firewalls, application authentication, authorization, and activity monitoring are still required.

### 8.2. Zero Trust and Application-Level Access

**Zero Trust** thinking emphasizes explicit verification of identity/context and granting **least-privilege access to resources**, rather than implicitly trusting everything inside a private network. A device may have to satisfy additional policy checks before opening a session to a specific application.

NAC and Zero Trust complement each other: NAC controls the network attachment point and device posture; application access proxies, identity providers, and policy enforcement points continue checking authorization to the service. One cannot simply enable 802.1X and conclude the organization has deployed a complete Zero Trust architecture.

### 8.3. Cloud and Workload Identity

Inside a VPC/VNet, a virtual machine or container having a private IP address does not make it more trustworthy than another entity. Equivalent controls include **security groups/NSGs, network ACLs, microsegmentation, workload identity, and service authentication**, depending on provider capabilities.

For example, an API only accepts connections from a workload group defined in network policy, and then requires service authentication using an issued identity and permissions. IP addresses and ports can change when workloads are redeployed; policies bound to identities/labels must stay synchronized with deployment infrastructure.

## 9. Phased NAC Rollout

Enforcing NAC across the board all at once can disrupt workstations, Wi-Fi, conferencing gear, IP phones, and specialized systems. The deployment process should minimize risk and allow verification:

| Phase | Key Activities | Required Evidence |
|---|---|---|
| **1. Discovery** | Inventory users, devices, VLANs/SSIDs, switch ports, identity systems, and resources | Device/owner list, legitimate traffic flows, and exceptions |
| **2. Policy definition** | Design roles, authentication conditions, VLANs/ACLs, guest/IoT handling, and failure modes | Permission matrix by source, destination, service, and context |
| **3. Infrastructure prep** | Verify 802.1X switch/AP support, RADIUS/AAA, PKI, certificate management, and logging | Sample configurations, integration capability, and rollback procedures |
| **4. Observe first** | Use monitor/audit mode where supported; track simulated outcomes without broad blocking | List of devices at risk of disruption and root causes |
| **5. Limited pilot** | Apply to a group of users/ports/SSIDs representing all device types | Authentication success rate, error rate, connection time, user impact |
| **6. Controlled expansion** | Gradually expand enforcement scope, configure alerts, and support remediation | Access decision logs, incident reports, and matrix validation |
| **7. Maintenance** | Manage certificate lifecycle, offboarding access, lost devices, and new hardware | Periodic reviews, reauthentication results, and revocation workflows |

### When RADIUS/PKI Fails: Fail-Open or Fail-Closed?

This is an **architectural trade-off between availability and security**, with no single answer for every port:

- **Fail-closed:** do not grant normal network access when authentication cannot be completed. Reduces unauthorized access risk but may disrupt users and services.
- **Fail-open or critical authorization:** some platforms can grant restricted permissions or a fallback VLAN when the authentication server is unavailable. **The permission scope must be explicitly defined**, because allowing full internal network access severely weakens NAC.
- **HA and redundancy:** multiple authentication servers, reasonable timeout settings, and monitoring reduce how often you have to choose between outage and policy relaxation.
- **Critical/OT assets:** fallback options and configuration change controls must be evaluated with operations teams; losing connectivity can cause major operational impact.

Do not confuse **RADIUS server unavailable** with **user authentication failed**: the two cases require different decisions and logs. A system that intentionally grants restricted access during an AAA outage must still be monitored and restored to standard policy once AAA recovers.

## 10. Monitoring, Drift Detection, and Response

NAC must integrate with logging and intrusion monitoring systems to answer: **who attempted to connect, on which port, what decision was made, and did permissions change mid-session?**

| Data Source | Example Signals | Analytical Action |
|---|---|---|
| **RADIUS authentication log** | Access-Accept/Reject, EAP method, applied policy | Check identity, certificate errors, wrong group, or anomalous access |
| **RADIUS accounting / switch session** | Session start/stop, port, VLAN/role, session info | Correlate actual session with authorization decision |
| **PKI / device management** | Expired/revoked certificate, unregistered device, non-compliant posture | Investigate reason and timestamp of state change |
| **Firewall / VPN logs** | Connections from unexpected role/zone, unauthorized admin access | Verify whether NAC enforces segmentation adequately |
| **IDS/IPS / EDR** | Network scanning, lateral movement signs, compromised endpoint | Evaluate whether to change role, quarantine, or revoke session |
| **Wi-Fi controller / switch log** | MAC flapping, repeated auth failures, unauthorized APs | Distinguish roaming, misconfiguration, new devices, and anomalous behavior |

**Sample hypothetical log (illustrative data):**

~~~text
Time:        2026-11-28T08:30:00+07:00
Client:      laptop-employee-17
Access:      switch-01 / port Gi1/0/12
Auth method: EAP-TLS
Auth result: SUCCESS
Device state: COMPLIANT
Policy:      EMPLOYEE-MANAGED
Action:      ALLOW role=employee vlan=120
Session ID:  lab-session-0042
~~~

A **SUCCESS** log alone is not enough to conclude that the firewall enforced every ACL properly or that the application blocked unauthorized permissions. You must cross-check **intended policy**, **NAC decision**, and **actual traffic outcomes**.

### Handling a Suspicious Device

1. Check signals across NAC, IDS/IPS, EDR, switch/AP, and device owner; avoid mistakenly isolating a device over a single auth failure or Wi-Fi roam.
2. Identify the identity, certificate, connection port, active session, and current permissions; compare against legitimate flow diagrams.
3. If there is evidence of an incident, request a permission change or quarantine according to procedure and enforcement device capabilities.
4. Preserve accurately timestamped logs and document the investigation; handle certificate/account lifecycle if compromised.
5. Restore access after the device meets requirements, then monitor to confirm policy operates normally.

Depending on the platform, updating permissions may require disconnecting the session, forcing reauthentication, or using **Change of Authorization (CoA)**. Never assume every switch and AP supports real-time role switching.

## 11. Practical Scenario: BYOD Attempting to Access an Internal System

**Hypothetical scenario:** A company uses Enterprise Wi-Fi for managed laptops, a separate guest network for personal devices, and an administrative VLAN for the infrastructure team. An employee logs in with a valid identity but uses an unregistered personal laptop to access an internal API.

Intended policy:

| Condition | Decision |
|---|---|
| Employee + corporate laptop with valid certificate + compliant posture | Place in employee role; firewall allows only required APIs |
| Employee + unregistered personal laptop | Do not grant employee role; may join guest network per policy |
| Admin device + admin account + additional auth conditions | Grant admin role with restricted ACLs |
| Device with revoked certificate | Deny or quarantine per procedure |

A hypothetical recorded result:

~~~text
User identity:        employee-17     -> valid
Device certificate:   no organization-accepted type present
Posture:              not evaluated
NAC decision:         DENY role=employee
Guest network access: ALLOW after satisfying guest policy
Internal API access:  DENY at firewall
~~~

### Result Analysis

The decision aligns with the principle of **not equating user identity with device trust level**. Next, the administration team should verify:

1. Can a compliant corporate laptop access the API as defined by policy?
2. Is the personal machine genuinely unable to reach the API IP/port from the guest network?
3. Do Wi-Fi, NAC, and firewall logs record enough detail to explain the difference?
4. If a corporate laptop's certificate expires, does the user have a valid renewal workflow without being mistakenly granted broad permissions?
5. If an employee leaves or a device is lost, are accounts/certificates and active sessions revoked according to procedure?

**Practice note:** This exercise can be evaluated using a **policy matrix and simulated logs**, without needing to forge credentials or tamper with live systems.

## 12. Checking Connection Status on an Administered Machine

The read-only status commands below help learners record network details before correlating them with NAC logs. They **do not by themselves prove** that the machine used EAP-TLS properly or was granted the requested role: actual authentication outcomes must be verified via connection profiles and AAA/switch/AP systems.

**Linux (if NetworkManager is present):**

~~~bash
nmcli device status
ip -br addr
ip route
~~~

**Windows (Command Prompt/PowerShell):**

~~~text
ipconfig /all
netsh wlan show interfaces
route print
~~~

**Suggested observation sheet:**

~~~text
Device type:        [managed / BYOD / guest / IoT]
Connection type:    [Ethernet / Wi-Fi / VPN]
Attachment point:   [switch port / SSID / VPN gateway]
Checked identity:   [user / device / both]
Method:             [EAP-TLS / configured method]
Intended policy:    [role / VLAN / ACL]
NAC decision:       [allow / limit / quarantine / deny]
Actual access:      [permitted resources]
Evidence:           [timestamped logs, session ID, firewall check]
Exception handling: [description and owner]
~~~

Verification actions should use **test systems and authorized accounts**, avoiding recording passwords/private keys or sensitive data in reports.

## 13. Common Mistakes When Designing NAC

| Mistake | Consequence | Correction |
|---|---|---|
| Treating IP/MAC as unspoofable identity | Can be bypassed or misattributed | Prioritize cryptographic authentication and infrastructure correlation |
| Placing all logged-in users into one trusted VLAN | Overly broad network access, increased lateral movement risk | Roles, segmentation, ACLs, per-application authorization |
| Deploying 802.1X while clients skip server certificate validation | Risk of tricking clients into authenticating to rogue servers | Distribute standardized profiles and verify server/CA |
| Treating MAB as equivalent to EAP-TLS | MAC addresses are easily cloned | Use only as an exception with minimal IoT privileges |
| Treating compliant posture as proof a machine is malware-free | Posture signals can be stale or incomplete | Combine EDR, logging, least privilege, and re-evaluation |
| Treating captive portals as strong device authentication | Client devices may still lack certificate identity | Isolate guest networks and restrict resources |
| Checking only RADIUS Accept results | Actual switch/firewall permissions may be wrong | Measure policy, session, VLAN/ACL, and live traffic |
| Failing to plan for RADIUS/PKI outages | Widespread disruption or overly permissive fallback | AAA redundancy, failover handling, and minimal emergency access |
| Lacking certificate/account revocation workflows | Lost machines or departed staff retain access | Lifecycle management and session termination |
| Assuming NAC replaces firewalls and app authentication | Devices on the network can access beyond their role | Defense in depth from attachment point to service |

## 14. Self-Check Questions

1. Why might a user who authenticates with valid account credentials still be denied entry into the employee VLAN?
2. How do the three 802.1X roles—**supplicant, authenticator, and authentication server**—differ?
3. What jobs do **EAPOL**, **EAP-TLS**, and **RADIUS** handle during the connection process?
4. How does a VLAN differ from an ACL? Why does segmentation require routing/firewall configuration as well?
5. Why should **MAB** only be a fallback option for devices without 802.1X?
6. If the RADIUS server goes offline, should full network access be granted to devices currently on ports? What factors must be considered?
7. What steps should be taken for a laptop with a valid certificate that EDR flags as compromised?
8. When NAC reports ALLOW but a machine is still denied access to an API, which control layers should be checked before blaming NAC?

## 15. Key Takeaways

**Who is allowed to connect to the network?** A user or device is granted network connectivity **when its identity and context satisfy policy**, with an access level appropriate to the assets it needs to reach. **802.1X/EAP, RADIUS, and NAC systems** authenticate and make decisions at the access point; **VLANs, ACLs, firewalls, VPNs, and application-level controls** enforce actual access limits.

Good design accounts for **employees, administrators, guests, BYOD, and IoT**; it also considers **device posture, certificate lifecycles, AAA outages, session revocation, and investigative logs**. Network access is not a single binary “yes/no” choice: **allow, restrict, quarantine, and revoke** are distinct outcomes that must be defined and tested. NAC delivers value when policy translates into enforceable permissions that are observable and adapt promptly to risk.
