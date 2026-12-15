# Group-based authorization for VPN users

**Group-based authorization for VPN users** is how an organization limits resource access when users connect remotely over a **Virtual Private Network (VPN)**. Rather than letting every VPN-connected account reach the entire internal network, the system identifies which **group, role, or access condition** the user belongs to, then grants only the connections required for the right services, ports, network zones, and times.

For example, a customer support representative may need HTTPS access to CRM without direct access to databases; an operations engineer may need a bastion to administer systems via approved workflows; a contractor may access only one test application for the duration of a contract. All may share the same VPN infrastructure yet **must not receive the same access permissions**.

Within the **VPN and remote access** chapter of the **SECURITY_NETWORK_SECURITY** module, VPN authorization bridges **identity authentication, network segmentation, firewalls, application protection, IDS/IPS monitoring, and secure cloud architecture**. A sound design answers three separate questions: **who is connecting, where are they allowed to go, and which system actually enforces that decision?**

> **Foundational principle:** Connecting to a VPN successfully **does not mean** the user may access every internal service. Pushing routes or assigning client IP addresses is also **not** a complete access-control enforcement mechanism.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **authentication**, **authorization**, **accounting**, and application-layer permissions.
2. Design a **Role-Based Access Control (RBAC)** model for Employee, Developer, Finance, IT Admin, Contractor, and SOC groups.
3. Explain how VPN gateways obtain identity/group information from **IdP, Active Directory/LDAP, RADIUS, SAML, or OIDC** depending on platform.
4. Build a **group → resource → protocol/port → condition** matrix applying **least privilege** and **deny by default**.
5. Identify where policies are enforced: **VPN gateway, firewall, microsegmentation, bastion, application**.
6. Handle users belonging to multiple groups, nested groups, expired groups, role transitions, or lingering active VPN sessions.
7. Integrate MFA, device certificates, endpoint security posture, and **approved temporary privileges**.
8. Analyze risks from split tunneling, IPv4/IPv6 routing, DNS, NAT, cloud links, and non-VPN access paths.
9. Test both allowed and denied privileges, read logs, and follow a runbook when excessive VPN permissions are discovered.

## 2. How does authentication differ from authorization?

In VPN access, four concepts are often confused:

| Concept | Primary question | Example |
|---|---|---|
| **Authentication (AuthN)** | Who is the person or device? | Account verified by IdP using password and MFA, or certificate verified per policy |
| **Authorization (AuthZ)** | What may this person/device do, and on which resources? | Finance group members can reach only the accounting app over HTTPS |
| **Accounting / audit** | Who accessed what, when, and with what outcome? | VPN session logs, group edits, allow/deny rules, and app events |
| **Application authorization** | Inside the application, which data may the user view/edit? | CRM user sees only their department's customers |

For instance, a user passes MFA with the VPN gateway yet is not in the **Finance** group. The gateway should drop that session's traffic toward the accounting service if policy mandates the Finance group; the accounting app must still enforce its own roles and data permissions.

### 2.1. "On the network" is not "authorized"

A VPN can build an encrypted tunnel and assign the client an address from a VPN pool. Those two steps **carry packets and identify the session**, yet do not determine whether the user may run SSH, RDP, call internal APIs, or query databases.

If the gateway places everyone into one subnet and the firewall simply holds a rule **VPN subnet → Internal any**, low-privilege accounts gain reachability to far more services than needed, even when those services retain separate login layers.

### 2.2. Why is defense in depth needed?

- **Gateways** block unauthorized flows right at the remote access entry point.
- **Firewalls/microsegmentation** guard boundaries between the VPN zone and Application/Data/Management zones.
- **Bastions or PAM** establish controlled admin paths instead of direct SSH/RDP to many hosts.
- **Applications/APIs** authenticate and authorize by user or service account at the business layer.
- **IDS/IPS, DNS logging, and SIEM** detect anomalous post-connect activity.

These layers complement one another; **never treat a VPN group as a complete substitute for target-system authorization**.

## 3. Group, role, and attribute: which model to pick?

### 3.1. Identity groups

A **Group** is a collection of accounts managed by an identity system, such as Active Directory, LDAP, or a cloud IdP. Groups typically represent departments, operational roles, or access to a specific system.

Example groups:

- **VPN-Employees:** staff permitted to use VPN for general work applications.
- **VPN-Developers:** developers needing dev environments and internal tooling.
- **VPN-Finance:** personnel approved to use financial systems.
- **VPN-IT-Admins:** accounts permitted onto controlled administrative paths.
- **VPN-Contractors:** contractors accessing contracted services.
- **VPN-SOC:** security staff needing dashboards, logs, and selected investigation tools.

Names are illustrative. **Never turn broad departments into wide network rights**: an "AllEmployees" group should open only common services, never Data or Management zones.

### 3.2. RBAC — Role-Based Access Control

**Role-Based Access Control (RBAC)** bundles related permissions into roles and assigns roles to users. Roles can map from one or more IdP groups.

~~~mermaid
flowchart LR
    U["User"] --> G["Identity group / attributes"]
    G --> R["VPN role"]
    R --> P["Per-resource policy"]
    P --> F["Gateway / firewall / app enforcement"]
    F --> A["Permitted applications"]
    F -. "Default deny" .-> D["Out-of-scope resources"]
~~~

Benefits: easy to audit, reuse, and review permissions. Drawbacks: creating overlapping combined groups or overly broad groups makes policies confusing and triggers **role explosion**.

### 3.3. ABAC — Attribute-Based Access Control

**Attribute-Based Access Control (ABAC)** also considers conditions such as device management state, app tier, asset sensitivity, time of access, or IdP/EDR risk signals.

For example: Finance members may access the Finance Portal **only from corporate devices meeting security checks**. Device state serves as a supplemental condition, not a replacement for group membership or user auth.

### 3.4. Least privilege and time-bounded access

**Least privilege** requires granting users only the minimum access needed for tasks over the required timeframe. A partner support account needing temporary access must not sit permanently in `VPN-IT-Admins`.

**Just-in-Time (JIT)** or time-bounded approved grants shorten how long elevated rights exist. Ensure revocation affects **currently active VPN sessions**, not just future logins.

## 4. Authentication and access-decision flow

A typical architecture includes **VPN client, VPN gateway, Identity Provider (IdP), policy enforcement point, and internal resources**:

~~~mermaid
sequenceDiagram
    participant U as User / device
    participant V as VPN gateway
    participant I as IdP / AAA
    participant P as Policy / firewall
    participant A as Application
    U->>V: Initiate VPN session
    V->>I: Request authentication / identity check
    I-->>V: Result, groups, and attributes per supported protocol
    Note over V: Check VPN eligibility and device conditions
    V-->>U: Establish tunnel if permitted
    U->>V: Send request to internal service
    V->>P: Check group/role, resource, and policy
    alt Permitted
      P-->>V: Allow
      V->>A: Forward connection
      Note over A: App enforces its own business permissions
    else Denied
      P-->>V: Deny
      V-->>U: Block traffic; may return error/timeout
    end
~~~

This is a **logical diagram**, not implying every VPN runs a separate policy-engine appliance. Some solutions evaluate roles directly on the gateway, some push groups to firewalls, and many integrate SASE/ZTNA or per-application access.

### 4.1. Steps to control

1. **Verify user:** IdP/RADIUS/certificate/password and MFA per config.
2. **Verify device:** if required, gateway or endpoint agent checks cert, device management, and security posture.
3. **Obtain group/role info:** confirm results come from an **authoritative trusted source**, not client-declared strings.
4. **Evaluate VPN login eligibility:** account active, permitted to use VPN, unlocked, contract unexpired.
5. **Establish session and attach context:** link session ID, user ID, role, posture, and tunnel IP in state tracking.
6. **Enforce resource permissions:** check target, application, protocol, port, network zone, and time rules.
7. **Log and review:** attribute each allow/deny decision to specific policies and identities.

**Never trust groups inside a JWT, SAML assertion, or RADIUS attribute simply because they are present.** The receiver must validate signatures/channels, issuer, audience, lifetimes, and required policies per protocol while preventing client-supplied privilege claims.

## 5. Designing a group → resource matrix

Suppose an enterprise uses **illustrative IPv4 private networks**:

| Zone | Example range | Resources |
|---|---|---|
| VPN client pool | 10.60.0.0/24 | Addresses assigned to remote devices |
| Shared Applications | 10.20.10.0/24 | CRM, Intranet, ticket portal |
| Development | 10.20.20.0/24 | Dev portal, Git, CI |
| Finance | 10.20.30.0/24 | Finance Portal |
| Management | 10.20.90.0/24 | Bastion, admin tools |
| Data | 10.20.40.0/24 | Databases, message brokers |

**Sample authorization matrix** (all unlisted cells default to **deny**):

| Group | Resource | Protocol/port | Conditions |
|---|---|---|---|
| VPN-Employees | Intranet | HTTPS/TCP 443 | Active account, compliant endpoint policy |
| VPN-Employees | Ticket Portal | HTTPS/TCP 443 | Active account |
| VPN-Developers | Dev Portal, Git | HTTPS/TCP 443 | Managed device, MFA |
| VPN-Finance | Finance Portal | HTTPS/TCP 443 | MFA, compliant device, in-app business role |
| VPN-IT-Admins | Bastion | SSH/TCP 22 or RDP/TCP 3389 **only to approved bastion** | Dedicated privileged account, strong MFA, JIT/PAM |
| VPN-Contractors | Partner Test App | HTTPS/TCP 443 | Active contract, matching project, approved device and hours |
| VPN-SOC | Security Dashboard | HTTPS/TCP 443 | MFA, logging, matching app privileges |

Connected VPN users do not receive direct access to **10.20.40.0/24 (Data)**. Services like CRM or Finance Portal connect to databases using **dedicated backend service identities** governed separately, never the user's VPN rights.

### 5.1. Why is application-level scoping better than opening an entire subnet?

A rule like **VPN-Finance → 10.20.30.0/24:any** can accidentally expose admin UIs, databases, debug agents, or auxiliary hosts inside that subnet. If only Finance Portal is needed, restrict to the **exact policy-supported IP/VIP/FQDN on port 443**, paired with in-app permission checks.

FQDN- or application-based rules depend on gateway/firewall features; not every firewall tracks shifting FQDN IPs or HTTPS flows identically. Verify support and test in practice.

### 5.2. Why is in-app authorization still needed?

Allowing TCP 443 to Finance Portal authorizes only **network connection establishment**. The app must still decide which reports a user may read, export, or which payments they may approve.

Two people in `VPN-Finance` may hold **different business permissions** inside the app. Never try translating every business privilege into IP-based firewall rules.

## 6. Multiple groups, nested groups, and precedence

An employee can belong to **VPN-Employees**, **VPN-Developers**, and a temporary **VPN-Project-A** simultaneously. Clarify how the system merges privileges:

- **Union:** the user receives combined rights from all valid groups; convenient, yet can widen privileges unintentionally.
- **Intersection/conditional:** must satisfy multiple conditions simultaneously, e.g., in Finance **and** managed device **and** MFA.
- **Explicit deny:** some platforms support high-priority denies; evaluation order varies by platform.
- **Role priority / first-match:** some VPNs pick only a single role or first matching policy.

**Do not assume all products handle group overlaps identically.** Check product docs on rule precedence and test with multi-group accounts.

### 6.1. Clear conflict rules are essential

Suppose an account belongs to:

- **VPN-Contractors**: Partner Test App only.
- **VPN-Employees**: Intranet.
- **VPN-IT-Admins**: Bastion under special privileges.

If rules blindly union allows without evaluating account class, a contractor mistakenly added to `VPN-Employees` gains unintended internal access. For sensitive privileges like administration, require **dedicated privileged roles and additional gates** instead of inheriting broadly.

### 6.2. Group nesting and oversized claims

In AD/LDAP, groups can contain other groups; in cloud IdPs, groups may be synced, dynamic, or sent in claims. **Not every VPN gateway expands nested groups** or handles oversized group claims the same way.

Verify:

1. Which system is authoritative for final membership?
2. Does the gateway match groups by display name, immutable ID, SID, or custom mapping?
3. Is nested membership resolved, and is there a depth cap?
4. When claims are missing, truncated, or delayed, does it **deny or fall back to a broad role**?
5. Are **actual session-applied groups/roles** logged for investigation?

Make **minimum privilege** the default when group determination is uncertain.

## 7. Identity sources and AAA integration

VPNs typically integrate with one or more systems:

| Technology | Common role | Authorization notes |
|---|---|---|
| **Active Directory / LDAP** | Stores accounts, groups, attributes, user state | Group membership, nesting, and sync timing must be explicit |
| **RADIUS** | Network access AAA, passes auth outcomes and attributes per product | Attributes like Filter-Id or vendor-specific can carry policy/role; verify support |
| **SAML 2.0** | Federation login, passes assertions to service providers | Verify issuer, signature, audience, validity; trust only configured group claims |
| **OpenID Connect (OIDC)** | OAuth 2.0-based identity layer with ID tokens and claims | Validate tokens, issuer, audience, nonce/flow per platform; never trust client-set claims |
| **Client certificates / PKI** | Verifies device or user identity per design | Control issuance, private keys, lifetimes, and revocation |
| **SCIM / identity sync** | Provisions, updates, and deprovisions users/groups | Sync lag, mappings, and provisioning errors affect rights |

**SAML/OIDC does not standardize network-permission sets across all VPNs.** Which group claims, attributes, and role mappings the VPN applies depend on the receiving system's configuration.

### 7.1. Mapping rules should use stable identifiers

A group's display name may change from **Finance-VPN** to **Accounting-VPN** while its group ID stays fixed. Mapping via **IdP-guaranteed immutable identifiers** is easier to audit than matching mutable or colliding name strings. Depending on the product, protocols vary in how group IDs are carried; check data contracts and allowlisted values.

### 7.2. Never trust group data from the endpoint

Clients must not choose headers or strings like **role=admin** to acquire access. Gateways must trust **verified** IdP/AAA results over secure protocols, then bind that context to the authenticated VPN session.

### 7.3. Handling IdP unavailability

An IdP outage may block new VPN logins. Never switch to **allow-all** when privileges cannot be verified. Design for HA, decide how long existing authenticated sessions persist, and maintain approved emergency procedures.

**Fail closed on new access** is the safe goal when trusted data is missing, while separately assessing continuity for already-active sessions.

## 8. Where are VPN permissions enforced?

**Permissions exist only where an enforcement component actually blocks or permits traffic based on them.** Common points:

### 8.1. VPN gateway

Gateways can evaluate roles at login and attach ACLs/firewall policies or app resource lists to the session. Some gateways place users into different address pools or tunnels per group.

Verify: is policy bound to **real identity/session** or merely pushing client routes? Does the gateway inspect both outbound and inbound? Does it cover IPv6 and reauthentication?

### 8.2. Firewall at the VPN zone boundary

Another architecture passes VPN traffic through a firewall or NGFW using **user/group identity mappings**, source/destination zones, and app policies. If the firewall lacks identity awareness, group-specific pools can be used **when pool/session binding is strictly controlled**.

Never assume a pool source IP permanently maps to one user, as IPs are reused and NAT hides multiple sessions. When using IP-to-identity mapping, protect synchronization and prompt cleanup on session end.

### 8.3. Microsegmentation and workload policies

When applications span subnets, containers, VMs, or cloud VPCs/VNets, microsegmentation adds **per-workload deny**, preventing a single VPN session from moving laterally across reachable assets.

### 8.4. Bastion / jump host / privileged access management

Rather than giving IT Admins direct SSH/RDP to every server, mandate routing via a **bastion/PAM** with privileged accounts, MFA, session recording, and approved access. The VPN gateway allows reaching only the bastion; the bastion or PAM system governs target servers.

### 8.5. In-application authorization

Apps/APIs continue validating identity, role rights, and data records. VPN does not prevent **Broken Object Level Authorization (BOLA)** or cross-user data exposure inside an app.

## 9. Segmentation architecture design for remote access

~~~mermaid
flowchart TD
    U["Employees / contractors / admins"] -->|"Authenticated tunnel"| V["VPN Gateway"]
    V -->|"AuthN / groups / MFA"| I["IdP / AAA"]
    V -->|"Session identity / role"| P["Policy enforcement"]
    P --> F["Firewall / VPN access zone"]
    F -->|"Employees: HTTPS"| A["Intranet and Ticket Portal"]
    F -->|"Developers: HTTPS"| DEV["Dev Portal / Git"]
    F -->|"Finance: HTTPS"| FIN["Finance Portal"]
    F -->|"Admins with JIT/MFA"| B["Bastion / PAM"]
    F -->|"Contractors per contract"| C["Partner Test App"]
    F -. "No direct access" .-> DB[("Data zone / Database")]
    P -. "Session and access logs" .-> SOC["SIEM / SOC"]
    B -. "Privileged audit logs" .-> SOC
    FIN -. "App authorization logs" .-> SOC
~~~

**The dotted line to the Data zone represents deny by principle**, not a forwarding link. Application-zone servers access the Data zone under separate approved service identities and policies.

### 9.1. A sample policy scenario

Suppose Alice belongs to **VPN-Developers** and connects from a managed laptop. Policy grants Alice HTTPS TCP 443 to Dev Portal. If Alice attempts direct TCP 5432 to the database, gateway/firewall must **deny**, even if a route to the Data subnet exists on her machine.

If Alice transfers to **VPN-Finance** in HR/IAM, new rights apply per sync and update rules; old rights must be revoked in both **IdP and active sessions** as required.

### 9.2. Do not rely solely on source-IP rules

A rule **10.60.0.0/24 → 10.20.0.0/16:any allow** introduces severe risk because the whole pool inherits identical permissions. If identity cannot reach downstream firewalls, adopt controlled alternatives such as per-role pools or gateway policies, backed by anti-pool-mixing checks and revocation tests.

## 10. Split tunneling, full tunneling, and policy scope

**Full tunnel** typically routes most or all IP traffic over the VPN per config, while **split tunnel** routes only defined routes/apps via VPN and sends remaining traffic directly over the local network.

| Aspect | Full tunnel | Split tunnel |
|---|---|---|
| Traffic path | Most/all via tunnel per config | Only defined routes/apps enter tunnel |
| VPN gateway visibility | More traffic inspectable centrally | Gateway sees only tunnel-bound traffic |
| Gateway bandwidth | May need higher capacity | Can reduce gateway load |
| Risks | Central bottleneck, latency/privacy issues | Off-tunnel traffic skips centralized gateway checks |
| Internal resource permissions | Still requires ACLs/firewalls | Still requires ACLs/firewalls |

**Important:** split tunnel is a routing and visibility decision; it is **not** a permission grant/revocation mechanism. If a client holds a route to an internal network that the gateway forbids, traffic must be blocked. Conversely, lacking a route on the client right now does not guarantee tight policy if client routes or paths change.

### 10.1. Route push does not replace firewalls

Many VPN clients receive gateway-pushed routes. Users may see a subnet route in their local routing table without having permission to reach services there.

Pushing routes decides only **where packets go**; enforcement components decide **whether packets may proceed**. Never use "not pushing the Finance route" as the sole access control.

### 10.2. Split DNS and DNS leaks

VPNs can provide internal DNS resolvers and namespace-based split DNS. When misconfigured, internal names may:

- Fail to resolve despite network access to the app being allowed.
- Leak to unintended external resolvers, exposing internal hostnames or returning wrong IPs.
- Resolve to IPs misaligned with expected VPN routes/zones.

DNSSEC validates signed DNS records within scope; DoH/DoT protects client–resolver transport when properly configured. **DNS does not grant application access**, so firewalls and app authorization remain mandatory.

### 10.3. IPv6 and dual stack

Designs blocking only IPv4 while ignoring IPv6 can leave services exposed over the other address family if supported. Verify:

- Do the VPN client and gateway carry IPv6?
- Are there internal IPv6 routes and AAAA DNS records?
- Do IPv6 firewalls/ACLs match IPv4 group policies?
- Is IPv6 traffic inside or outside the tunnel per configuration?

Never assume disabling IPv6 on one interface fixes everything or increases safety. Maintain consistent dual-stack policies per platform.

### 10.4. NAT, overlapping CIDRs, and cloud

If a user's home network overlaps an internal CIDR, traffic can misroute despite valid permissions. NAT can also collapse multiple sessions onto one source IP downstream of the gateway.

In cloud/hybrid environments, enforce VPN rights alongside VPC/VNet route policies, security groups/firewalls, and IAM. **Routes advertised over BGP/VPN do not grant safe default access** to every cloud subnet.

## 11. MFA, device certificates, and posture

**MFA** mitigates password compromise yet does not scope users to the right resources. A user can pass MFA and still be denied database or management zones if lacking the corresponding role.

### 11.1. Security conditions commonly combined

| Condition | Objective | Limitation |
|---|---|---|
| MFA, preferring phishing-resistant when feasible | Protect sign-in step | Does not replace resource authorization |
| Client certificate / device identity | Identify registered devices | Does not determine user business privileges |
| MDM compliance | Check device baseline settings | Signals may lag or go missing; needs exception handling |
| EDR posture | Assess endpoint security health | Not an absolute guarantee against compromise |
| JIT/PAM | Limit duration of elevated access | Must revoke active sessions/roles on expiry |
| Conditional access | Combine user, device, risk, resource | Must verify gateway integration and real enforcement |

### 11.2. Privileged accounts

For **VPN-IT-Admins**, apply:

1. **Separate admin accounts** per organizational policy rather than daily-driver accounts.
2. **Strong MFA** and trusted/approved devices; consider privileged access workstations (PAWs).
3. **Bastion or PAM** instead of direct SSH/RDP to all servers.
4. Time-limited access, tickets, and approvers for sensitive tasks.
5. Regulated admin action logging while avoiding excessive secret capture.

### 11.3. Non-compliant devices

If a device lacks a certificate, is unmanaged by MDM, or fails mandatory checks, policy can **deny VPN** or restrict it to a dedicated remediation zone. Never grant sensitive access simply because the user is in an authorized group.

## 12. Session permissions, change propagation, and revocation

IdP groups can change **while a VPN session stays open**. Some gateways read membership only at login; others support reauthorization, reauthentication, or near-real-time revocation events.

### 12.1. Joiner–Mover–Leaver (JML)

| Event | IAM action | VPN/policy action |
|---|---|---|
| **Joiner** — new hire | Create account, assign minimum groups | Grant only approved VPN and resources |
| **Mover** — team/project transfer | Remove old groups, add approved new groups | Revoke old rights; evaluate open sessions |
| **Leaver** — departure/contract end | Lock/revoke account and related credentials | Terminate or disable sessions; strip all access |
| **Temporary escalation** | Assign time-bounded ticketed JIT | Scope narrowly and verify revocation on expiry |
| **Incident containment** | Disable rights per playbook | Terminate sessions/tokens or block at enforcement point |

**Removing someone from a group does not prove all access vanished instantly.** Check token/session caches, group sync intervals, VPN leases, firewall identity mappings, and session lifetimes.

### 12.2. Latency windows and token caches

Suppose someone is removed from Finance at 14:00, yet their VPN session runs until 18:00 with roles snapshotted at login. If the gateway misses the change or does not force reauthentication, network access to Finance Portal may linger until session refresh/termination.

Systems need **bounded session lifetimes, proactive revocation where supported**, event logs, and revocation SLAs scaled to sensitivity. Privileged accounts typically require tighter revocation than general office apps.

### 12.3. Break-glass

Emergency **break-glass** accounts must have owners, suitable MFA/controls, monitoring, and time bounds. Never create an unbounded **VPN-Emergency-All-Access** group and treat it as routine operations.

## 13. Vendor-neutral sample policy

The YAML below expresses **authorization intent**, not syntax directly usable on a specific VPN, firewall, SASE, or IdP product.

~~~yaml
vpnAccessPolicy:
  name: remote-access-group-authorization
  environment: synthetic-training
  defaults:
    vpnLogin: deny-unless-explicitly-entitled
    resourceAccess: deny
    unknownGroup: deny
    missingIdentityClaim: deny
    unmanagedDevice: deny-sensitive-resources
  identity:
    source: approved-enterprise-idp
    groupMappingKey: stable-group-identifier
    validateIssuerAudienceAndSignature: true
    verifyAccountActive: true
    multiGroupHandling: explicitly-defined-by-platform
  session:
    requireMfa: true
    bindIdentityToTunnelSession: true
    recordSessionAndPolicyVersion: true
    recheckOnRoleChangeWhereSupported: true
    limitSessionLifetimeByRisk: true
  roles:
    - name: employees
      sourceGroups: [VPN-Employees]
      access:
        - service: intranet
          destination: 10.20.10.10/32
          protocol: tcp
          port: 443
        - service: ticket-portal
          destination: 10.20.10.20/32
          protocol: tcp
          port: 443
    - name: developers
      sourceGroups: [VPN-Developers]
      conditions: [managed-device, mfa]
      access:
        - service: dev-portal
          destination: 10.20.20.10/32
          protocol: tcp
          port: 443
    - name: finance
      sourceGroups: [VPN-Finance]
      conditions: [managed-device, mfa, app-authorization]
      access:
        - service: finance-portal
          destination: 10.20.30.10/32
          protocol: tcp
          port: 443
    - name: admins
      sourceGroups: [VPN-IT-Admins]
      conditions: [privileged-identity, approved-device, strong-mfa, jit-approved]
      access:
        - service: bastion
          destination: 10.20.90.10/32
          protocol: tcp
          port: 22
    - name: contractors
      sourceGroups: [VPN-Contractors]
      conditions: [active-contract, project-approved, mfa]
      access:
        - service: partner-test-app
          destination: 10.20.20.50/32
          protocol: tcp
          port: 443
  explicitDeny:
    - direct-vpn-user-to-database
    - unmanaged-device-to-management
    - unknown-group-to-internal-services
  observability:
    logAuthenticationAndAuthorization: true
    logDeniedConnections: true
    redactSensitiveFields: true
    correlateWithIdpAndApplicationLogs: true
  governance:
    requireRoleOwner: true
    requireChangeTicket: true
    reviewMembershipPeriodically: true
    expireTemporaryAccess: true
    testRevocation: true
~~~

Values like **privileged-identity**, **jit-approved**, or **validateIssuerAudienceAndSignature** are modeling requirements: actual support and enforcement must be verified on real products. Specifically, **sourceGroups** enforces nothing unless the gateway performs valid group mapping.

### 13.1. Why does the template disallow direct DB access?

When Finance Portal or Dev Portal needs database data, connections from **application servers** to the DB should use dedicated service policies rather than opening TCP 5432 directly to VPN clients. That reduces exposure of the Data zone if a client endpoint is compromised.

### 13.2. Proving permissions through blocks

A "deny unknown" rule proves itself only when tests confirm **groupless accounts, bad claims, and ineligible sessions genuinely fail to reach targets**. Never cite a YAML `deny` line as proof of runtime enforcement.

## 14. Logging and correlating access events

In VPN environments, authorization spans **multiple logging components**. A firewall alert showing a source IP cannot pinpoint who used it if the VPN gateway reassigned IPs, NATed traffic, or expired mappings.

### 14.1. Fields to monitor

| Log source | Important fields | Purpose |
|---|---|---|
| IdP/AAA | Immutable user ID, groups/roles, MFA, token/assertion events, timestamps | Verify identity and group mapping results |
| VPN gateway | Session ID, user ID, client identity, tunnel IP, device, login/logout times | Bind network flows to VPN session |
| Policy/firewall | Rule ID, allow/deny decision, source/dest, port, role, policy version | Confirm network-layer enforcement |
| EDR/MDM | Device ID, compliance, posture update timestamp | Confirm device state |
| Bastion/PAM | Privileged session, approver, target asset | Audit administrative access |
| Application/API | Authenticated user, business role, resource action, outcome | Confirm in-app authorization |
| SIEM | Correlation ID, normalized timestamps, incidents/tickets | Join multiple sources, detect patterns |

**Never log tokens, session cookies, OTPs, private keys, or passwords** for "easier troubleshooting." Redact sensitive data, restrict viewing permissions, and enforce retention limits.

### 14.2. Simulated JSON log

~~~json
{
  "timestamp": "2026-11-28T15:20:00+07:00",
  "event": "vpn_resource_access",
  "vpn_session_id": "lab-vpn-session-0812",
  "user_id": "employee-lab-022",
  "device_id": "managed-lab-laptop-09",
  "assigned_role": "developers",
  "source_tunnel_ip": "10.60.0.22",
  "destination_ip": "10.20.40.10",
  "destination_port": 5432,
  "transport": "tcp",
  "policy_id": "deny-direct-vpn-to-data",
  "decision": "deny",
  "mfa_verified_at_login": true,
  "application_access_confirmed": false,
  "dataset": "synthetic-training-data"
}
~~~

The log shows the gateway/firewall **denied a Developers session's attempt toward the database**. It does not prove malicious intent: the user may have mistyped an address or run misconfigured software. Conversely, seeing `allow` would not prove the application let the user read data.

### 14.3. Avoid attributing identity from IP alone

Tunnel IPs are reused; behind egress NAT, many users share one source IP. Investigations must combine **timestamp + session ID + user ID + source IP + policy version** or gateway-recorded mappings.

## 15. Monitoring and evaluating authorization quality

Even a sound policy on paper can grant wrong permissions due to delayed group sync, alternate routes, overly broad rules, or gateway identity-mapping bugs.

### 15.1. Metrics to track

- VPN session counts by role, network zone, and device type.
- Login rejection rate due to missing VPN entitlement.
- Resource access denials by group/destination.
- Attempts to reach sensitive destinations from unauthorized groups.
- Accounts with **conflicting group memberships** or un-expired temporary admin groups.
- Time from HR/IAM revocation until **active sessions actually lose access**.
- Rate of failed policy updates, stale identity mappings, or missing group claims.
- Rate of legitimate clients blocked from apps by false positives.
- Visibility coverage across IPv6, split tunnels, and cloud/hybrid links.

### 15.2. Audit questions

1. Who **owns** each VPN group?
2. Which members have Management/Data access, and why?
3. Was "AllEmployees" accidentally granted excessive privileges?
4. Do any expired contractors still retain active VPN sessions or group mappings?
5. Which firewall blocks VPN traffic toward the Data zone?
6. If IdP or group sync fails, how do access permissions behave?
7. Does someone switching departments retain old rights inside an open VPN session?
8. Can unmanaged devices use the same group to reach sensitive resources?

Answer these with **live configs and test evidence**, not merely IdP group exports.

## 16. Testing VPN authorization in an authorized lab

Use only **simulated accounts, test resources, or organization-authorized environments**. Never borrow others' credentials or try accessing unauthorized production apps to "prove" a firewall flaw.

### 16.1. Test matrix

| Code | Scenario | Expected |
|---|---|---|
| T-01 | Valid Employee, full MFA, compliant device | Connects VPN and opens permitted Intranet/Ticket Portal |
| T-02 | Employee tries direct Data zone access | Connection denied at policy enforcement point |
| T-03 | Developer opens Dev Portal over HTTPS | Allowed for exact resource; session/role logged |
| T-04 | Developer requests TCP 5432 to database | Denied even if client holds route to target subnet |
| T-05 | Finance user on non-compliant laptop | VPN denied or Finance Portal blocked per policy |
| T-06 | IT Admin enters bastion with MFA/JIT and compliant device | Allowed to exact bastion; still denied direct access to unassigned servers |
| T-07 | Expired contractor | Cannot open new session; old session closed within revocation SLA |
| T-08 | User in two overlapping groups | Role/rule precedence works as designed; no unintended access |
| T-09 | Missing or invalid group claim from IdP | Never falls back to broad admin role; explicit error logged |
| T-10 | User removed from Finance mid-session | Session reauthorized/terminated per SLA; rights do not persist endlessly |
| T-11 | Finance Portal over IPv6 on dual-stack | Allow/deny matches IPv4 policy |
| T-12 | Split tunnel and internal DNS | Only intended traffic enters tunnel; firewall blocks unauthorized targets |
| T-13 | IdP/AAA outage in lab | Fail mode behaves as designed; no default broad grant |
| T-14 | Client NATed or pool IP reused | Logs still correlate right user–session–time without misattribution |

### 16.2. Harmless connectivity checks

In a self-managed lab, run **standard TCP connectivity checks** to verify allow/deny status; no exploit simulation needed:

~~~powershell
# Windows: use authorized lab addresses/services.
Test-NetConnection -ComputerName 10.20.20.10 -Port 443
Test-NetConnection -ComputerName 10.20.40.10 -Port 5432
~~~

~~~bash
# Linux/macOS if nc available: check TCP connectivity to lab endpoints.
nc -vz -w 3 10.20.20.10 443
nc -vz -w 3 10.20.40.10 5432
~~~

**A failed connection alone does not prove a deny rule worked**: the service might be stopped, routing broken, or DNS wrong. Inspect **firewall/gateway logs** for the exact rule and action while confirming the target lab listener is running.

**A successful TCP connection also does not prove application rights**: test the app separately using a lab account and business role.

### 16.3. Testing permission validity over time

With a Finance lab account, run this safe sequence:

1. Sign into VPN with the authorized test account.
2. Record session ID, role, policy, and confirm allowed Finance Portal access.
3. Have IAM remove group membership per the lab scenario and record the timestamp.
4. Observe sync, reauthorization, or session expiry mechanics as designed.
5. Confirm **Finance Portal access is genuinely revoked**, not just changed in the IdP directory.
6. Measure total elapsed time from identity change to runtime enforcement.

This is vital because many VPN authorization gaps lie in **revocation latency**, not initial allow/deny rules.

## 17. Incident response when misconfigured VPN permissions are found

Suppose SOC observes an account in **VPN-Contractors** sending flows toward the Management zone outside the approved matrix. Investigate systematically using evidence and scope.

### Phase 1 – Verification

1. Gather **session ID, user ID, group/role, timestamp, tunnel IP, and device** from VPN.
2. Read firewall events: which rule ID allowed it, and which policy version is active?
3. Cross-check IdP groups, approved policies, recent edits, and contract/JIT state.
4. Check whether traffic actually reached the resource or was merely attempted/logged.
5. Identify other accounts/sessions under the same rule potentially impacted.

### Phase 2 – Mitigation

1. If misconfiguration and risk are confirmed, **revoke the role or block at the enforcement point** per response procedure.
2. Where needed, terminate related VPN sessions and revoke tokens/credentials per policy.
3. Fix overly broad rules, identity-mapping bugs, or pool bindings; record tickets and approvers.
4. Avoid wiping entire policies or blocking all staff before assessing service impact.

### Phase 3 – Verification and recurrence prevention

1. Re-run **negative tests**: Contractor denied Management; legitimate Employee/Finance still reach their targets.
2. Verify IPv4/IPv6, split tunnels, and cloud paths cannot bypass policy.
3. Test mappings after user group changes or VPN reconnects.
4. Document timeline, root cause, blast radius, and monitoring plan.

**Do not treat a log reaching Management as proof sensitive data was read.** Inspect application/bastion logs and assess concrete impact.

## 18. Comprehensive scenario: contractor rights expanded after group change

A Project A contractor holds an account in **VPN-Contractors**, allowed into **Partner Test App (HTTPS)**. Following an IdP update, the account was mistakenly added to **VPN-Employees**. Because the VPN gateway uses **union of group permissions**, the contractor gained access to Intranet and Ticket Portal.

### 18.1. Root-cause analysis

1. **Permission source:** IdP emitted erroneous group membership; gateway combined groups via union.
2. **Missing conflict guard:** system failed to constrain contractor identities when assigned employee groups.
3. **Missing change monitoring:** no alert fired when a contractor account gained a new role or out-of-contract access.
4. **Revocation delay:** even after IAM fixed the group, active sessions could retain stale permissions until refreshed.

### 18.2. Remediation plan

- IAM removes the erroneous group and tightens membership change controls.
- VPN policy adds **explicit denial of broad privileges** for non-converted contractor identities.
- Gateway/firewall enforces narrow role- and resource-based permissions rather than exposing internal networks to the whole VPN subnet.
- Implement controlled session reauthorization or termination upon group updates.
- SOC alerts on **contractor → employee/admin role** transitions and anomalous privilege growth.
- Applications continue enforcing business-level AuthZ, ensuring HTTPS port reachability does not automatically expose all data.

### 18.3. Proof of remediation

Using a matching lab account before/after fix:

- **Partner Test App:** still reachable while contract is active.
- **Intranet:** denied if policy excludes contractors.
- **Finance Portal:** denied.
- **Bastion:** denied.
- **In-session role:** updates accurately post-change without holding stale rights beyond SLA.

**Lesson:** Group-based authorization holds up only when **group assignment, overlapping-group precedence, and session enforcement** all uphold least privilege.

## 19. Mistakes to avoid

| Mistake | Risk | Sound practice |
|---|---|---|
| "Anyone connecting to VPN enters all internal networks" | Widens lateral movement | Deny-by-default, group/role and resource allowlists |
| Pushing routes alone for authorization | Routes can change; not a blocking control | Enforce at gateway/firewall/app |
| Relying on source IP without session/identity binding | IP reuse or NAT misattributes rights | Session-aware mapping, trusted identity logs |
| Granting AllEmployees any-to-internal | Expands blast radius for regular accounts | Open only Intranet, Ticket Portal, and needed services |
| Letting VPN-IT-Admins touch every server directly | Widens admin exposure | Bastion/PAM, JIT, isolated privileged roles |
| Checking MFA without checking role | Unentitled users reach targets | Independent AuthN and AuthZ |
| Ignoring nested/overlapping groups | Unintended additive rights | Explicit precedence, conflict rules, negative tests |
| Trusting client-supplied group claims | Role spoofing | Verify tokens/AAA and approved group sources |
| Removing group membership while leaving sessions endless | Leavers/movers keep old access | Reauthorization, session TTLs, SLA teardown |
| IdP outage falls back to allow-all | Loses identity/group control | Safe fail modes and HA |
| Overlooking IPv6/split tunnel/cloud | Uncontrolled side paths | Inventory all address families, routing, and full-path policies |
| Skipping post-connect app checks | VPN allow mistaken for data read permission | Independent authorization at each service |
| Logging tokens/OTPs in VPN logs | Leaks secrets during triage | Redaction, log RBAC, and retention |
| Testing only permitted flows | Excess permissions go unnoticed | Positive + negative tests per group |

## 20. Self-check questions

### Question 1

Why does a successful VPN login not mean the user may connect to a database?

**Hint:** user authentication and resource authorization are separate steps. VPN builds a transport path; gateway/firewall decides where traffic may go, and the app enforces business permissions.

### Question 2

In RBAC, what distinguishes **identity group**, **VPN role**, and **firewall rule**?

**Hint:** groups record IdP membership; roles group permissions; firewall/gateway rules enforce traffic handling.

### Question 3

An account belongs to both VPN-Contractors and VPN-IT-Admins. Why must you know the product's permission-merging rules?

**Hint:** union/priority/explicit-deny differences can cause privilege escalation; privileged roles need independent gates and approvals.

### Question 4

Is pushing a route solely to Intranet enough to stop access to Finance Portal?

**Hint:** no. Routing is not enforcement; gateway/firewall/app controls are required.

### Question 5

Someone was removed from the Finance group yet an active VPN session still reaches Finance Portal. What should you inspect?

**Hint:** token/session caches, group sync, mappings, reauthentication/reauthorization, app permissions, and revocation policies.

### Question 6

Can MFA replace group-based VPN authorization?

**Hint:** no. MFA strengthens identity assurance; it does not define which services a user may access.

### Question 7

Why is a NATed source IP insufficient to prove which user accessed a resource?

**Hint:** multiple users share one IP and pools rotate; session IDs and time-bounded mappings are required.

### Question 8

With split tunneling, which traffic might SOC fail to see at the VPN gateway?

**Hint:** traffic exiting directly over the local network outside the tunnel; never assume the gateway inspected it.

### Question 9

Design a test confirming a VPN group actually restricts access to the Database zone.

**Hint:** lab negative test, verify deny logs at the enforcement point, and confirm the target service is listening.

### Question 10

Why route IT Admins via bastion/PAM instead of opening network-wide SSH/RDP?

**Hint:** narrows direct reachability, limits targets and time windows, and audits privileged actions.

### Design exercise

An enterprise has **Employee, Developer, Finance, IT Admin, Contractor, and SOC** groups; resources include **Intranet, Git, Finance Portal, Bastion, Security Dashboard, and Database**. VPN serves remote staff across firewall-segmented zones. Complete:

1. Build a **group → app → protocol/port** matrix; deny everything omitted by default.
2. Diagram **IdP → VPN gateway → policy/firewall → resources**, marking enforcement points.
3. Define handling for dual-group accounts and accounts with invalid group claims.
4. Design MFA, managed-device, and JIT/PAM policies for Finance and IT Admin.
5. Write at least **six tests** covering valid connections, denied access, mid-session group changes, non-compliant posture, IPv6, and cloud routes.
6. Design log correlation across user ID, session ID, tunnel IP, policy version, and application outcome.
7. Propose revocation SLAs for group transfers, departures, and expired contractor contracts.
8. State what VPN does not solve in place of application authorization, firewall segmentation, DNS protection, and IDS/IPS.

**Passing criteria:** every entitlement has an owner, rests on explainable business need, is enforced at a control point, and is proven by both **allow tests** and **deny tests**.

## 21. Key takeaways

- **Group-based VPN authorization separates authentication from authorization**: tunnel login does not grant access to all resources.
- **RBAC/ABAC, least privilege, and deny by default** restrict each group to required services, ports, and conditions.
- **Groups and roles must originate from a verified IdP/AAA source**; nested, overlapping, or missing-claim behavior must be explicitly defined.
- **Rights must be enforced at VPN gateways, firewalls, microsegmentation, or apps**, not merely via pushed routes or source IPs.
- **MFA, posture, certificates, and JIT/PAM add essential assurance**, especially for Finance, IT Admin, and external accounts.
- **Removing group membership may not instantly revoke open VPN sessions**: manage session/token caches, reauthorization, and teardown SLAs.
- **Split tunnels, IPv6, DNS, NAT, and cloud/VPN routing** can shift traffic paths and visibility; test the full path.
- **Logs must accurately link identity, session, and policy** without exposing login secrets; always verify service-level impacts.
- **Defense in depth remains necessary:** VPN groups do not replace app authorization, data protection, firewalls, DNS, IDS/IPS, or account governance.
