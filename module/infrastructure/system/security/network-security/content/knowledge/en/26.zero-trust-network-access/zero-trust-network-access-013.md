# Migrating from Traditional VPN to ZTNA

**Migrating from a traditional VPN to Zero Trust Network Access (ZTNA)** is the process of transforming how remote access is granted: instead of placing a device onto a network segment by default through a tunnel and relying heavily on IP addresses, routes, and firewalls, an organization moves toward **granting access based on identity, context, and each approved application or resource**. The goal is not merely to swap VPN software for ZTNA software; you must redesign **policy enforcement points, the application catalog, accounts, device posture, monitoring, and access revocation**.

For example, consider a contractor who only needs access to an order management portal. With a network-access VPN, the device might receive a route to the entire subnet containing the management portal, database, and other machines, even though firewalls may further restrict traffic. With a properly designed ZTNA deployment, policy can allow only an **authenticated contractor with strong authentication, using a compliant device, to access the designated management application** within an approved time window. Other ports do not automatically become reachable just because the user has signed in.

However, **ZTNA is not a silver bullet**. An already authorized session can still be abused; legacy applications using UDP broadcast, multi-port SMB, Kerberos, or hardcoded IPs may not work with a ZTNA connector that only proxies HTTP/TCP. Server-to-server access, infrastructure administration, recovery during an IdP outage, and offline requirements may need a separate model or require keeping VPN/IPsec over an extended period.

In the **Zero Trust Network Access** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects to network segmentation, VPNs, firewalls, TLS/PKI, DNS, IAM, cloud/Kubernetes protection, and IDS/IPS. The content focuses on **architecture, migration roadmap, verification methodology, and risk reduction**, rather than recommending a single product as the answer for every environment.

> **Core principle:** **Being connected does not mean being permitted to access everything.** Access must be decided by **subject – device – application – action – context – time**, enforced at controllable checkpoints, and re-evaluated throughout the access lifecycle according to system capabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a **network-access VPN**, a tightly segmented VPN, and **application-centric ZTNA**, without assuming every VPN is automatically a flat network.
2. Explain the roles of **Policy Engine (PE), Policy Administrator (PA), and Policy Enforcement Point (PEP)** in a Zero Trust architecture and how they are implemented via brokers, gateways, agents, or connectors.
3. Inventory **user groups, devices, VPN routes, DNS, applications, protocols, dependencies**, and privileged access paths before migration.
4. Design policies based on **least privilege**, source identity, device posture, MFA, risk, application, port, and expiration.
5. Distinguish between an **access broker, endpoint agent, clientless browser access, private application connector**, direct paths, and relay/proxy paths.
6. Evaluate constraints with **SSH/RDP, databases, SMB, VoIP/UDP, Kerberos, LDAP, applications with hardcoded IPs**, and applications using dynamic multi-port flows.
7. Resolve **split-horizon DNS, private zones, certificate hostnames, TLS validation, proxies, and route bypass** while VPN and ZTNA coexist.
8. Design **identity lifecycle, workload/service identities, posture signals, session revocation, break-glass access**, and incident response procedures.
9. Execute **pilot, canary, wave migration, and rollback** with clear criteria, without cutting off the VPN before critical business flows are measured.
10. Build **log correlation, positive/negative tests, effectiveness metrics, and runbooks** for when a cutover causes an outage or access exposure.

## 2. Where Do VPN and ZTNA Solve Different Problems?

### 2.1. Traditional VPN

A **Virtual Private Network (VPN)** establishes a connection that protects traffic between endpoints—for example, an employee device and a VPN gateway—using protocols or mechanisms such as IPsec or TLS-based VPN depending on the product. Once connected, the client typically receives a **virtual address, routes, and DNS settings** or the ability to send traffic through the gateway. Reachability to each system continues to be determined by **firewalls, ACLs, VPN policies, target system authentication, and the application**.

You should not state that **“a VPN always grants the entire network”**. Many VPNs support **per-user ACLs, segmented pools, MFA, posture checks, microsegmentation, and application-specific portals**. What must be evaluated is **effective reachability**, not the product label.

### 2.2. ZTNA

**ZTNA** is a way of organizing access to **a defined application or service** based on Zero Trust policy. The user is not necessarily placed on the same subnet as the application; an enforcement point can forward connections only to the **exact authorized FQDN, service/port, or application**.

ZTNA typically includes:

- An **Identity Provider (IdP)** and strong authentication.
- **Policy decisions** based on user, group, device, application, and context.
- **Policy enforcement** at the endpoint, broker, gateway, or connector depending on the deployment.
- **Private application connectors** that open narrowly scoped paths to backends, potentially establishing outbound connections to a broker.
- **Observability and access reviews** to evaluate who accesses which resources.

**There is no universal guarantee that every ZTNA product supports all protocols, enforces object-level authorization, revokes sessions instantaneously, or blocks all direct-IP traffic.** Those properties must be verified.

### 2.3. Attribute Comparison

| Attribute | Typical Network-Access VPN | Typical Application-Centric ZTNA |
| --- | --- | --- |
| Unit of access | Network, subnet, route, gateway ACL | App/resource/service/port and policy |
| Session establishment | Establishes tunnel first, then routes toward destinations | Access to an application permitted by the broker/PEP |
| Identity | VPN credentials/cert/MFA, plus target-side controls | IdP, context, device posture, app policy |
| Enforcement location | VPN gateway and firewalls/apps behind the gateway | PEP in the application path, endpoint, and/or connector |
| Address exposure | Client may have routes to many IPs | Can hide backend IPs, depending on proxy and client |
| Legacy protocols | Often supports IP protocols more flexibly | Depends on the ZTNA product, agent, and protocol support |
| Unmanaged device access | Difficult or controlled via a VPN portal | Some products offer restricted browser-only access |
| Continuous policy | Depends on VPN/NAC/IdP integration | Aims toward re-evaluation; reality depends on product |
| Configuration risks | Broad routes/ACLs, split tunnel, credential leaks | Broker/connector bypass, overly broad policy, stale/missing posture |
| Interchangeability | Suited for network-level access, site-to-site, some legacy use cases | Suited for inventoried, policy-governed private app access |

### 2.4. Three Migration Goals

1. **Reduce lateral movement:** users only have a path to the applications they need, rather than being able to scan or call other hosts on the same subnet.
2. **Improve access decision quality:** identity/MFA, device posture, time, role, risk, and resource ownership are evaluated consistently.
3. **Increase auditability and revocation capability:** know who has access to which application, from which device and session, and revoke within a defined SLA.

Do not adopt the goal **“remove the VPN as fast as possible”** if doing so creates massive exceptions, disables MFA, or exposes management ports publicly.

## 3. Zero Trust Architecture and Decision Points

In the NIST SP 800-207 description of Zero Trust, three logical roles can be distinguished:

| Role | Meaning | Possible Practical Realizations |
| --- | --- | --- |
| **Policy Engine (PE)** | Makes allow/deny decisions based on policy and trust signals | Access decision service, authorization engine |
| **Policy Administrator (PA)** | Establishes or terminates permission/connections based on decisions | Control plane broker, session orchestrator |
| **Policy Enforcement Point (PEP)** | Enforces decisions along the connection path | Endpoint agent, proxy, app gateway, private connector |
| **Identity source** | Supplies user/workload identity and attributes | IdP, directory, workload PKI |
| **Device posture source** | Supplies device health/compliance signals | MDM, EDR, certificate inventory |
| **Resource/application** | Protected target service | Web app, SSH/RDP host, database, internal API |
| **Telemetry/threat signals** | Context used to make and review decisions | SIEM, EDR alerts, network events, risk engine |

**PE, PA, and PEP are architectural roles, not necessarily three separate servers or three standalone products.** Many platforms combine them inside a single SaaS service or proxy cluster.

### 3.1. Control Plane and Data Plane

- **Control plane**: device/application registration, IdP integration, policy distribution, session authorization, certificate/key lifecycle.
- **Data plane**: actually carries traffic between the client and the application after authorization.

**Do not assume that if a vendor’s control plane is located abroad, every byte of application data must traverse the same location**, or vice versa. The data path may relay through a PoP, take a broker-authorized direct path, or remain inside a dedicated VPC depending on the solution. Verify topology, data residency, and log handling.

### 3.2. Typical Flow

~~~mermaid
flowchart LR
    U["Employee / device"] -->|"Login + MFA"| IDP["IdP"]
    U -->|"Application request"| PEP["ZTNA PEP / broker or endpoint agent"]
    IDP -. "Identity assertions" .-> PE["Policy Engine"]
    POST["MDM / EDR posture"] -. "Device signals" .-> PE
    RISK["Risk, time, group, app catalog"] -. "Policy context" .-> PE
    PE -->|"Allow/Deny + conditions"| PA["Policy Administrator"]
    PA -->|"Session authorization"| PEP
    PEP -->|"Authorized app only"| CONN["Private application connector"]
    CONN --> APP["Private application"]
    APP --> AUTH["App/DB authorization"]
    PEP -. "Access telemetry" .-> SOC["SOC / SIEM"]
    APP -. "Business audit" .-> SOC
~~~

**The logical diagram does not inherently require data traffic to flow through the PE or PA.** Some connections may be authorized upfront and maintained on the data plane; you must measure **the time to enforce new policies and revoke active sessions**.

### 3.3. “Do Not Trust the Internal Network” Does Not Mean Removing Firewalls

Zero Trust rejects **network location** by itself as sufficient evidence to grant access. It still requires:

- Segmentation and cloud/network firewalls to reduce blast radius.
- TLS/mTLS to protect and authenticate endpoints.
- DNS to locate the right services.
- IAM and resource authorization inside the application.
- Monitoring/IDS/IPS to detect anomalous traffic.

ZTNA can serve as the remote access control layer, **not a replacement for all network and data security policies**.

## 4. Threat Model Before Migration

### 4.1. VPN and Remote Access Threats

- **Credential phishing/session theft**: VPN or IdP accounts are compromised.
- **Malware-infected device**: once connected, malware attempts lateral movement.
- **Overly broad routes/ACLs**: users can reach many hosts beyond their job requirements.
- **Uncontrolled split tunneling**: simultaneous Internet and private network paths create a data exfiltration surface.
- **Altered DNS resolvers**: clients misresolve private hosts or leak internal names.
- **Lateral movement over RDP/SMB/SSH**: especially inside administrative subnets.
- **Expired vendor accounts lingering**: external personnel retain access after contract end.
- **VPN gateway appliance compromise**: gateways and remote access services are high-privilege assets.

### 4.2. New or Remaining Risks with ZTNA

- **Misconfigured IdP or access broker** granting broader permissions than intended.
- **MFA fatigue/session hijacking** even without password compromise.
- **Stale posture signals** or degraded trust when unmanaged devices are allowed.
- **Connectors placed in overly broad networks**, themselves having routes/privileges to many backends.
- **Applications remaining public via legacy routes**, bypassing ZTNA.
- **Misconfigured FQDNs, ports, or DNS policies**, routing requests to unintended endpoints.
- **Policies lacking tenant/object authorization** on the backend.
- **Missing session revocation and break-glass runbooks** during broker/IdP outages.
- **SaaS/data-path visibility and privacy concerns** when third-party proxies perform inspection.

### 4.3. Threats → Protective Layers

| Threat | Primary Mitigation Layer |
| --- | --- |
| Login phishing | Phishing-resistant MFA such as FIDO2/WebAuthn where feasible; IdP hardening |
| Malware on a valid device | MDM/EDR posture, least privilege, continuous monitoring, app isolation |
| Scanning/lateral movement | App-scoped PEP, firewall/microsegmentation, connector egress restrictions |
| Stolen token/session | TLS, session binding where supported, TTLs, risk-driven revocation |
| Overdue vendor access | Time-bound identity and policy, owner approval, deprovisioning |
| Backend bypassing the broker | Private exposure, network ACLs, application auth, direct-path negative tests |
| Data misuse | Object/tenant authorization and data auditing |
| DNS/proxy bypass | Managed resolver policies, route governance, IPv4/IPv6 egress controls |
| IdP/broker outage | HA, documented fail mode, scoped break-glass, tested rollback |

### 4.4. Defining Measurable Security Goals

Do not use a simplistic criterion like **“employees can log into ZTNA”**. A stronger set of goals includes:

1. User A can access only App X and has no route to App Y.
2. A user removed from a group or disabled loses access within the **published SLA**.
3. A device failing posture checks cannot call sensitive applications, even if IdP login succeeds.
4. Backends are unreachable via direct IP/port from sources outside approved paths.
5. Every privileged access grant has an **owner, expiration, MFA, and audit trail**.
6. Legitimate applications remain operational during rollout with controlled fallback.

## 5. From Network-Centric to Application-Centric

A VPN client might receive routes like:

~~~text
VPN assigned address: 10.77.0.42
Pushed routes:
  10.20.0.0/16  -> VPN gateway
  10.30.0.0/16  -> VPN gateway
Resolver: corporate DNS
~~~

This is a **simulated configuration**; it is not enough on its own to conclude the client can reach every host because firewalls and ACLs still apply. When moving to ZTNA, design an **application and dependency catalog**:

| App | Authorized Users | Granted Resource | Additional Checks Needed |
| --- | --- | --- | --- |
| Orders portal | Sales employees | orders.internal.example.test:443 | JWT, role/order ownership |
| HR portal | HR staff | hr.internal.example.test:443 | Device compliant, step-up MFA |
| Bastion SSH | Operations on-call | bastion.internal.example.test:22 | PAM/JIT, command/session audit |
| Reporting database | BI workload/team | reporting-db.internal.example.test:5432 | DB auth, approved client device |
| Vendor support portal | Active vendor group | support.internal.example.test:443 | Sponsor approval, expiry |
| Domain controller services | IT admins/legacy clients | Multiple services/ports per inventory | Not automatically suited to web-only ZTNA |

### 5.1. Units of Authorization Must Be Explicit

“Allow access to subnet 10.20.0.0/16” may need to be replaced by **app name + FQDN/service ID + port + user/group + device condition + expiry**. However, an **FQDN is not a cryptographic identity**; DNS and TLS/certificates must be verified appropriately on every connection.

### 5.2. Network Reachability Still Matters on the Connector Side

Even if the client sees only a single application, a private connector may have routes to an entire subnet if configured too broadly. **Least privilege must apply to client policy, the ZTNA broker, and connector→backend firewalls**, not just the application catalog UI.

### 5.3. Business Permissions Cannot Be Inferred from Connectivity

ZTNA may authorize opening HTTPS to the **Orders API**, but determining **which orders, which tenant, and which actions** the user may perform must be enforced by the backend. An authorization failure inside the application must never be fixed by opening broader network access.

## 6. Pre-Migration Discovery: What Is the VPN Actually Serving?

The biggest mistake is **looking only at the VPN account list** and assuming you know all applications to migrate. In practice, a VPN tunnel may carry dozens of background flows: Kerberos, DNS, NTP, certificate enrollment, file shares, dynamic RDP channels, monitoring agents, software updates, and access to unowned systems.

### 6.1. Six Inventory Groups to Collect

| Group | What to Collect | Risk if Missing |
| --- | --- | --- |
| **Identity** | Users, groups, contractors, service accounts, sponsors, dormant accounts | Misgranted access or missing support for needed users |
| **Endpoint** | OS, managed/unmanaged, MDM/EDR, certificates, mobile, BYOD | Posture policy wrongly blocks legitimate devices |
| **Application** | URL/FQDN, owner, tier, auth, business criticality, data class | No trustworthy resource catalog |
| **Protocol** | TCP/UDP, ports, DNS discovery, redirects, callbacks, Kerberos/SMB/RDP | An application only partially works over ZTNA |
| **Network** | Client pools, routes, NAT, split tunnel, internal DNS, firewall ACLs | Bypass or disruption when changing paths |
| **Operational** | Peak concurrency, latency, certificates, break-glass, incident runbooks | Outage when retiring VPN or during vendor service failures |

### 6.2. Data Sources to Correlate

A discovery workflow can use **authorized** sources:

1. VPN gateway logs: principal, device profile, assigned IP, session time.
2. Firewall/flow logs across network zones: **destination IP/port/protocol and NAT context**.
3. DNS resolver logs: queried FQDNs, private zones, and differences when off-VPN.
4. CMDB/service catalog and applications declared by business teams.
5. IdP/MDM/EDR: groups, identity lifecycle, device compliance.
6. Endpoint/user interviews: actual needs, workflows, peak times.
7. Application/server logs: authentication, dependencies, service access.

**Flow logs alone do not reveal hostnames or business principals** because of NAT, DNS caching, and shared sessions. Correlation by timestamp, source, assigned VPN IP, and identity is required where privacy policies permit.

### 6.3. “Hidden” Applications Inside the Subnet

For example, an employee reports using only **hr.internal.example.test**, yet flow logs show the client also connecting to:

~~~text
10.30.10.20:443  HR web portal
10.30.10.51:88   Kerberos authentication
10.30.10.52:389  Directory lookup
10.30.10.91:445  Document share
10.30.10.99:123  Time service dependency
~~~

This is **simulated lab data**. Actual flows depend on the system: not every web app uses client-side Kerberos, LDAP/SMB, or NTP over VPN. You must verify **whether the application server-side or the client device** initiates those dependencies, because the two cases lead to very different ZTNA architectures.

### 6.4. Do Not Turn Discovery Into Arbitrary Surveillance

Telemetry collection must match authorization and purpose, especially regarding **internal URLs, device names, user addresses, or sensitive data in DNS logs**. Define retention, redaction, and RBAC. You do not need to capture credentials or tokens to know which application a connection serves.

## 7. Building an Application Catalog and Migration Classification

Assign every application an **owner and security classification** before migration:

| Attribute | Example | Why It Matters |
| --- | --- | --- |
| App ID | app-orders-portal | Stable identity even if hostname changes |
| Owner/sponsor | sales-platform | Who approves access and handles incidents |
| Resource | orders.internal.example.test:443 | Actual target destination |
| Protocol | HTTPS/TCP | Selects the right ZTNA access mode |
| Dependencies | IdP, DB, internal DNS | Prevents migrating half an application |
| Authentication | SAML/OIDC, integrated auth, local login | Avoids double-login and auth bypass |
| Data classification | Internal/Restricted | Drives posture/MFA, logs, and DLP requirements |
| Access population | Sales staff, 24/7 vendor | Determines pilot group and schedule |
| Availability objective | Critical / tolerates short outage | Drives canaries and rollback planning |
| Current VPN policy | Source group → subnet/port | Baseline for privilege reduction |
| Proposed ZTNA policy | Group/role → named app + conditions | Target design |
| Success evidence | Allow/deny tests, SLO, owner sign-off | Goes beyond simple login success |

### 7.1. Application Grouping

**Group A – Well-suited web apps:** internal HTTPS, clear hostname, standard authentication, minimal client-side dependencies. Typically good candidates for piloting **browser-based or agent-based ZTNA** depending on the product.

**Group B – Structured TCP apps:** SSH, RDP, PostgreSQL, Git over SSH. May fit **agent-based / TCP-aware ZTNA**, bastions, or proxies, but client identity and auditing must be verified.

**Group C – Legacy/complex:** SMB, AD join/GPO, Kerberos delegation, discovery/broadcast, VoIP/UDP, dynamic ports, thick clients, or hardcoded IPs. Requires a dedicated lab, compensating design, and possibly retaining a **segmented VPN**.

**Group D – Workload/system access:** backups, monitoring, batch jobs, machine-to-machine flows. Should not all be forced through a human ZTNA agent; use **mTLS, workload identity, private network connectivity, and service-account policies**.

**Group E – Admin/break-glass:** domain controllers, hypervisors, gateways, network devices. Requires **PAM/JIT, session recording where appropriate, out-of-band recovery**, and must not depend entirely on a single IdP/browser path.

### 7.2. Ready-for-Migration Criteria

Mark an app “ready” only when:

1. The owner confirms flows and the authorized user list.
2. The protocol is genuinely supported by the ZTNA product/mode.
3. FQDN/DNS/certificates and dependencies are tested from real clients.
4. Connectors have **minimal** routes and firewall rules to the backend.
5. Backend AuthN/AuthZ is preserved or strengthened.
6. Allow/deny tests, rollback, and telemetry are in place.
7. Support teams know how to troubleshoot login and device posture errors.

## 8. Classifying Access Personas and Use Cases

ZTNA policies cannot rely on a single **employees** group for everyone:

| Persona | Need | Suggested Access Conditions |
| --- | --- | --- |
| Full-time employee | Everyday portals | SSO/MFA, managed device if data is sensitive |
| Employee on personal device | Selected web apps | Browser-only mode, download/clipboard restrictions per product |
| Short-term contractor | Specific app or workflow | Sponsor, expiry, limited hours, MFA |
| Operational partner | Support portal or API | Federated identity/client certificate, specific role |
| IT administrator | SSH/RDP/bastion/console | Privileged identity, PAM/JIT, step-up MFA, audit |
| Mobile workforce | Mobile applications | OS/MDM support, app identity, network roaming |
| Service account/workload | Jobs/APIs/backends | Workload certificate/identity and network/service policy |
| Emergency responder | Recovery when IdP/broker is down | Dedicated break-glass, multi-step approval, and audit |

### 8.1. Managed vs. Unmanaged Devices

A platform may offer **browser/clientless access** to web apps on BYOD devices, but that **does not mean the device should be permitted to use thick clients, download data, or reach databases**. If copy/paste/download restrictions exist, test their **actual effectiveness and bypass possibilities**, rather than claiming absolute leak prevention.

### 8.2. User Identity vs. Application Identity

An employee-owned device may run multiple applications. Deciding **whether a user may enter HR** differs from deciding **whether a batch service may call the HR API**. Never issue permanent machine credentials just to bypass ZTNA user MFA, and never force non-interactive services to perform unrealistic human logins.

### 8.3. External Personnel Lifecycle

For contractors and vendors, policies should include:

- Sponsor and resource owner approval.
- Start/end timestamps and group membership expiration.
- Clear MFA and device requirements.
- Only specific apps and ports.
- Logging and periodic recertification.
- Revocation of all credentials, sessions, and connector-specific permissions upon offboarding.

## 9. Identity Foundation: IdP, MFA, Provisioning, and Revocation

### 9.1. IdP Is a Critical Trust Anchor

ZTNA typically relies on an **enterprise IdP** to authenticate users via OIDC/SAML or other integrations. Errors in **federation trust, application registration, redirect URIs, group mappings, or token audience** can yield wrong access permissions even when network policy is sound.

**A successful SSO login should never grant access to all ZTNA applications by default.** The access broker must verify specific application assignments and conditions.

### 9.2. Phishing-Resistant MFA

Prefer methods such as **FIDO2/WebAuthn/passkeys or hardware security keys** when appropriate for the risk profile. SMS/OTP/push may still exist in some environments, but their limits against phishing, session theft, and push fatigue must be understood.

For administrative access, enforce **step-up MFA, privileged roles, JIT access, and session auditing** per policy.

### 9.3. Provisioning and Deprovisioning

The IAM lifecycle must be engineered end-to-end:

1. **Joiner:** create user from HR/organization source of truth, assign owned groups.
2. **Mover:** change roles, remove old permissions, and grant new ones via approval.
3. **Leaver:** disable IdP/sessions/tokens, revoke app access and endpoint credentials within SLA.
4. **Contractor:** expire permissions automatically by end date rather than relying on someone remembering to delete them.
5. **Privileged:** separate admin identity from daily user identity; avoid standing privilege.

**Disabling a user in the IdP does not guarantee every open data-plane connection terminates immediately.** Brokers, connectors, auth caching, OAuth token TTLs, and long-lived TCP sessions affect actual revocation latency.

### 9.4. User Groups Must Be Governed

If policy relies on a group like **ZTNA-Finance-Admins**, anyone authorized to add members to that group effectively controls access. Use owner approvals, audits, periodic access reviews, and protected attribute sources; do not treat group strings as independent of governance.

## 10. Device Posture and Endpoint Trust

**Device posture** supplies signals for evaluating endpoint risk: enrollment, OS state, disk encryption, EDR/AV, certificates, screen lock, or MDM compliance policies. However, posture is only useful when **signal sources are trustworthy, updated promptly, and matched to sensitivity**.

### 10.1. Typical Posture Signals

| Signal | Question | Limitation |
| --- | --- | --- |
| Managed device enrollment | Is the device in the registered inventory? | Does not prove absence of malware |
| Endpoint certificate | Does the device hold an issued key/profile? | Keys must be protected and revocable |
| MDM compliance | Do OS, disk encryption, lock, updates meet policy? | Can be stale, depends on sync frequency |
| EDR health | Is the agent healthy, any alerts/risk status? | Does not detect 100% of attacks |
| OS/security updates | Does it meet the patch baseline? | New versions do not eliminate all vulnerabilities |
| Device risk score | Aggregate risk level | Requires transparent thresholds and false-positive handling |
| Location/time | Where and when is access occurring? | Geo/IP does not prove user identity |
| Client/browser mode | What can the agent enforce? | Browser-only mode has limited visibility |

### 10.2. When Should Posture Be Checked?

- Before granting a session.
- When the session exhibits risk signals or access level changes.
- Periodically or on events from MDM/EDR depending on product capability.
- Before privileged operations if policy requires it.

**Continuous verification** is an architectural goal, not an automatic feature of every ZTNA product. Verify **posture refresh frequency, session revocation, and behavior when the posture source is unavailable**.

### 10.3. Designing Fail Modes

When MDM/EDR loses connectivity, policies for everyday apps can differ from financial admin apps. One option is **deny sensitive access**, while less sensitive apps might be allowed via a still-valid cache or short-lived approved exception. Never build **“posture service down ⇒ allow all”** as the default.

### 10.4. Privacy and BYOD

Personal device users need clarity on **which signals are collected, purpose, retention, access rights, and monitoring scope**. Do not require collecting full personal app lists if only a few posture signals are needed; offer browser-based limited access or managed devices where sensitive data is involved.

## 11. ZTNA Access Modes: Browser, Agent, and Network-Level Alternatives

### 11.1. Browser-Based/Clientless Access

In some products, users enter a **web portal or reverse proxy**, authenticate with the IdP, and reach internal apps without installing a VPN agent. This can fit **HTTPS web apps**, partners, or BYOD.

Limitations to test:

- Does the app use **absolute URLs, redirects, WebSockets, cookie domains, CSP, SSO callbacks, or client-side APIs** requiring rewriting?
- Does the web app require **integrated Windows authentication/Kerberos** that the proxy cannot appropriately translate?
- Are upload/download/copy/paste controls genuinely enforced, and how do they affect business workflows?
- Does it support **gRPC, HTTP/2, or custom TCP/UDP**, or only a subset of HTTP(S)?
- Does the user’s browser face certificate/key requirements or third-party cookie restrictions?

### 11.2. Agent-Based/Private-App Access

A client agent can intercept traffic to an **FQDN/IP/service** published in the catalog, steer it into a ZTNA channel, and connect to the PEP/connector. Routing mechanisms can rely on DNS rewriting, virtual IPs, local proxies, packet interception, or app-scoped tunnels.

**Agent-based ZTNA is not inherently tunnel-less.** Some implementations use tunneling on the data plane while **restricting access by application and policy**. Evaluate **the exposed addresses/ports and any routes reachable outside policy**, rather than drawing conclusions from the marketing term “tunnel-less”.

### 11.3. Direct Access vs. Brokered Access

Some solutions relay traffic through a **cloud PoP/relay**, whereas others can establish a **direct connection via a policy broker** when network conditions allow. Trade-offs differ:

| Attribute | Relay/Proxy Path | Broker-Authorized Direct Path |
| --- | --- | --- |
| Data plane | May traverse vendor PoPs/proxies | May travel directly between client and private edge |
| Latency | Depends on PoP/route and inspection | Depends on peering/NAT/direct path |
| Data residency | Must inspect PoP locations and processed traffic | Must inspect path and telemetry location |
| Firewall | Connector typically connects outbound to service/PoP | May require specific direct flows/ports |
| Bypass controls | Must test both connector and direct backend access | Must prove the direct path still enforces policy |

Do not infer from “direct path” that there is no policy, or from “proxy path” that TLS payloads are always decrypted. Inspect **TLS endpoints, session authorization, cipher/key custody, and packet paths**.

### 11.4. Choosing an Access Mode by Application

| Application Type | Potentially Suitable Mode | What Must Be Tested |
| --- | --- | --- |
| Standard HTTPS web portal | Clientless or agent | Auth redirects, cookies, CSP, uploads |
| Thick client over fixed TCP | Agent/TCP forwarding | DNS, certificate pinning, port mapping |
| SSH/RDP | Agent, bastion/proxy, or PAM | MFA/JIT, file transfer, clipboard, session audit |
| Database client | App-aware TCP access, DB proxy | JDBC/ODBC, TLS hostname, DB auth |
| UDP/VoIP/real-time | Only if supported by product; or dedicated VPN | Loss/jitter, NAT traversal, media flows |
| SMB/AD/GPO | Legacy-specific design, possibly segmented VPN | Dynamic ports, Kerberos, DNS, discovery |
| Site-to-site/machine workloads | IPsec/private network, workload identity/mTLS | Do not force human ZTNA agents onto servers |

## 12. Private Application Connector: Design and Privilege Boundaries

A **private application connector** is usually placed in a data center/VPC/VNet close to applications; depending on the product, it establishes outbound connections to a broker/cloud service, allowing policy-approved users to reach backends without exposing backends directly to the Internet.

### 12.1. Sample Topology

~~~mermaid
flowchart TB
    USER["Remote user / device"] -->|"IdP + MFA, ZTNA request"| BROKER["ZTNA policy broker / PEP"]
    BROKER -->|"Authorized session"| CONN["Private connector pool"]
    CONN -->|"Only FQDN/port in approved app catalog"| APP["Orders web / SSH / DB service"]
    IDP["IdP + MDM/EDR"] -. "Identity + posture" .-> BROKER
    FW["Connector egress firewall"] -. "Limits app destinations" .-> CONN
    USER -. "No general subnet route" .-> BLOCK["Other internal resources denied"]
    APP -. "App auth + audit" .-> AUDIT["SIEM / Data logs"]
    BROKER -. "Access logs" .-> AUDIT
~~~

This diagram does not claim the broker inspects every packet or that connectors must avoid all listeners; review the **exact architecture and port requirements of the chosen product**.

### 12.2. Why Connectors Are High-Trust Assets

Connectors can reach **multiple internal backends**. If compromised or granted overly broad policy, a connector becomes a pivot point for lateral movement. Therefore:

1. Run connectors in a **dedicated subnet/zone** with minimal egress rules to specific apps.
2. Restrict **service accounts, local admin/root, secrets, and API permissions**.
3. Allow connectors to talk only to approved **broker/PoP/IdP endpoints**.
4. Use **mTLS/TLS, certificate rotation**, and protect bootstrap secrets and private keys.
5. Configure **HA with multiple connectors**, health checks, capacity, and multi-zone placement where needed.
6. Update runtimes/agents, verify image supply chain, and log changes and network flows.
7. Never allow ZTNA users direct **SSH access to a connector** just because they can reach an app behind it.

### 12.3. Which Connector Serves Which Application?

Separate connector pools by **trust zone, data, and sensitivity**:

| Pool | Should Have Routes To | Should Not Have Routes To |
| --- | --- | --- |
| Corporate-web | Cataloged HR/HTTPS portals | Core database administration |
| Finance-restricted | Financial apps and exact ports | Dev/testing subnets |
| Vendor-support | Approved support apps | Network-wide AD domain controllers |
| Privileged-admin | Bastion/PAM endpoints | Public unmanaged access |
| Cloud-prod | App endpoints inside production VPC | Shared connector admin/management plane |

**Separating pools only works when firewalls, IAM, and policy truly constrain each pool**, not just by renaming connector groups.

### 12.4. Connector Availability

Evaluate **connector failure, cloud PoP outages, TLS certificate expiration, upstream DNS failures, and network route changes**. If a connector pool exhausts capacity, never “fix” it by opening a public LB directly to the backend. Use canaries, scaling, HA/health routing, and defined fallback instead.

### 12.5. When Connectors Connect Outbound

Some products require connectors to **initiate outbound TLS** to a control/relay service. This can reduce the need to open inbound Internet ports, yet:

- It does not guarantee backends are automatically locked down against inbound traffic from elsewhere.
- It does not remove the need for **connector egress allowlists, DNS governance, and TLS verification**.
- It does not by itself prevent workloads inside the same VPC from calling the app directly.

## 13. DNS and FQDN While VPN and ZTNA Coexist

With a VPN, endpoints typically receive **corporate DNS servers and split-DNS search suffixes**. With ZTNA, a client may use **local DNS interception, virtual IPs, resolver rules, or public hostname mapping**, depending on the agent and product.

### 13.1. Common Issues

- An **app FQDN** resolves only while VPN is connected.
- Private zones such as **corp.internal.example.test** are not yet handled by the ZTNA client/connector.
- IdP login/SSO redirects use a different hostname than the ZTNA-published app.
- Apps embed absolute URLs pointing to a host not registered in the catalog.
- TLS certificates match an older name while the ZTNA proxy modifies origin/Host/SNI.
- Clients cache DNS or retain TCP connections when switching between VPN and ZTNA.
- Split DNS serves **different A/AAAA records**, causing IPv6 to route outside ZTNA.
- Containerized/private apps require DNS forwarding between cloud and on-prem.

### 13.2. Name Resolution Design Process

1. List **every name users and apps actually query**, not just the primary portal.
2. Classify **public authoritative DNS, private zones, conditional forwarding, and search domains**.
3. Identify the resolver on the **client**, **ZTNA broker/agent**, and **connector**.
4. Identify the exact IP/endpoint the **connector connects to**, including the backend TLS hostname.
5. Test clients **off-VPN**, **VPN-only**, **ZTNA-only**, and **in coexistence**.
6. Check A/AAAA/IPv6 records and secondary hostnames invoked by redirects, iframes, and APIs.
7. Verify certificate SAN/SNI/trust chains and application redirects.

### 13.3. Example of Two DNS Namespaces

~~~text
Remote user:
  orders.internal.example.test -> ZTNA client mapping

Private connector inside VPC:
  orders.internal.example.test -> 10.20.10.15 (private backend)

Public Internet DNS:
  orders.internal.example.test -> public record not necessarily present
~~~

These mappings are illustrative. **Both sides resolving the same hostname differently** is not a bug if designed, monitored, and TLS-verified properly. Ensure there are no **DNS loops or unintended public destinations**.

### 13.4. DNS Does Not Grant Authorization

Even if a client resolves an internal hostname, the **PEP must deny unauthorized resources**, connector firewalls must restrict paths to backends, and backends must verify application auth. Never use **hiding DNS records** as a substitute for firewalls.

### 13.5. Connection State with Split Tunneling

When VPN and ZTNA agents both modify DNS, routes, or proxy PAC files, **races/conflicts** can occur. Run compatibility tests with other endpoint agents (EDR, SWG, DNS security, VPN, MDM) per OS and version. Never install two agents side by side and assume they cooperate cleanly.

## 14. TLS, Certificates, Proxies, and Target Verification

ZTNA typically protects transport via TLS/mTLS or another tunnel mechanism, but **the number of TLS hops and termination points** must be explicitly documented:

~~~mermaid
flowchart LR
    CLIENT["Client app/browser"] -->|"Client→ZTNA PEP TLS"| PEP["ZTNA PEP"]
    PEP -->|"Authenticated transport"| CONN["Private connector"]
    CONN -->|"Upstream TLS or mTLS per design"| API["Private application"]
    API -->|"Application authorization"| DATA[("Data")]
~~~

### 14.1. Avoid Confusing Tunnel Encryption with TLS Server Identity

A ZTNA client may establish an encrypted channel to the broker, yet if the connector opens HTTPS to the backend **without verifying certificate/hostname**, an internal-network attacker can still perform man-in-the-middle on that hop under the right conditions. Verify **both tunnel trust and upstream server identity**.

### 14.2. Certificate Pinning and Legacy Apps

Applications using **certificate pinning, mutual TLS, or native protocol encryption** may reject traffic inspection or TLS termination at a proxy. This is not a reason to disable hostname verification; select an appropriate **TCP passthrough/agent mode** or design a proxy that does not intercept application TLS.

### 14.3. HTTP Reverse-Proxy Rewriting

If a proxy publishes **https://ztna.example.test/orders** instead of **https://orders.internal.example.test**, issues may arise:

- OIDC/SAML callback/redirect URL mismatches.
- Broken Cookie Domain, Secure/SameSite, or CORS/CSP policies.
- WebSockets failing across path rewriting.
- Absolute resource URLs/embedded assets returning the old hostname.
- HTTP Host/SNI headers not forwarded cleanly to the backend.

In many cases, preserving the **original application hostname** with an appropriate published-app policy avoids code changes, though certificates and DNS still require evaluation.

### 14.4. Preventing Proxy Header Spoofing

If a backend trusts headers such as **X-Authenticated-User, X-Forwarded-User, or X-Device-Compliant**, the gateway must **strip client-supplied values**, reconstruct them from verified data, and transmit them only over a protected path. Backends must never skip authentication simply because a request arrives from a connector IP.

### 14.5. TLS Client Certificates and Browser-Based Access

Applications requiring **client mTLS certificates** may need proxies supporting client certificate propagation/identity mapping or a passthrough design. **A connector’s own certificate does not represent the end user**, unless a trusted identity binding mechanism exists and the backend authorizes the actual principal.

## 15. Legacy Protocols and Compatibility

### 15.1. SSH

SSH typically runs over TCP 22, yet securing it requires:

- IdP/role authorization, potentially with **PAM/JIT**.
- Host key verification—never disable it just to use a tunnel.
- Restriction to exact hostnames/ports/targets.
- Separation of admin and user principals.
- Policy review for SSH agent forwarding, file transfer, port forwarding, and tunneling.
- Command/session auditing where appropriate, without leaking secrets.

A ZTNA TCP tunnel merely transports SSH; **SSH authentication and host authorization remain mandatory**.

### 15.2. RDP

RDP uses various supporting channels/modes that can involve both TCP and UDP depending on client/server configuration. Before migration, check:

- NLA and Windows host authentication.
- Dynamic virtual channels, clipboard, and printer/drive redirection.
- MFA/PAM/JIT and session recording as required.
- Latency, reconnection after sleep/roaming, and multi-monitor behavior.
- Target host permissions and internal firewalls.

Never open an entire **Windows server subnet** just because an IT team needs RDP to two hosts.

### 15.3. SMB and Domain Services

SMB typically uses TCP 445, yet enterprise Windows workflows may also depend on **Kerberos, LDAP, DNS SRV, RPC dynamic ports, domain controllers, and GPO**. Working TCP 445 **does not guarantee full file share and domain logon functionality**.

Consider:

1. Moving file workflows to a **web/SaaS portal** with proper authorization where feasible.
2. Using **VDI/remote desktop** for legacy apps that cannot run directly over ZTNA.
3. Retaining a **segmented VPN** with tight ACLs while modernizing.
4. Designing protocol-aware ZTNA for verified hosts/ports if supported by the product.

### 15.4. Database Clients

BI and admin tools may use JDBC/ODBC/TDS/PostgreSQL protocols. Check:

- **Stable** ports and addresses, plus TLS server hostname/SNI.
- Connection pooling, keepalives, failover, and multi-host connection strings.
- DB roles/least privilege, service credentials, and auditing.
- Distinguishing **permitted network access** from **SELECT/DDL privileges**.

For privileged database operations, a **database proxy/PAM/JIT** may be required rather than merely opening TCP in ZTNA.

### 15.5. UDP and Real-Time Traffic

Not every ZTNA proxy supports UDP. Applications such as VoIP, video, telemetry, gaming/OT protocols, or real-time streams can suffer from **latency, jitter, loss, MTU, and NAT issues**. Retain VPN/private connectivity for unresolved use cases with appropriate segmentation and monitoring.

### 15.6. Protocols Must Not Be Forced Through Web Proxies by Guesswork

Product documentation must explicitly specify support for **ICMP, UDP, multi-port TCP, port ranges, server-initiated connections, broadcast/multicast, and service discovery**. Never “fix” gaps by publishing an entire subnet as one application if doing so defeats the goal of reducing lateral movement.

## 16. VPN and ZTNA Coexistence: Routes, DNS, Proxies, and Rollback

**Coexistence** is the riskiest phase: a single endpoint may run both VPN and ZTNA agents, receive **two sets of DNS/route/proxy settings**, and reach applications over two different paths. If an allow-all VPN remains active during a pilot, a successful ZTNA test **does not prove ZTNA actually authorized the connection**.

### 16.1. Four Coexistence Models

| Model | Usage | Risk / Check |
| --- | --- | --- |
| **User-group split** | Pilot users use ZTNA; others remain on VPN | Ensure pilot users no longer have VPN access to the evaluated app |
| **App split** | Web apps move to ZTNA; legacy apps stay on VPN | DNS/route overlap and backend reachability via both |
| **Device split** | Managed laptops use the agent; BYOD uses the browser portal | Posture differences and downloadable data exposure |
| **Dual access** | Same app available on both VPN and ZTNA briefly | Hard to prove deny; risk of inconsistent policies |

### 16.2. Mapping Connection Paths

~~~mermaid
flowchart TD
    CLIENT["Pilot laptop"] -->|"ZTNA policy"| Z["ZTNA client/broker"]
    CLIENT -->|"Legacy tunnel if active"| VPN["VPN gateway"]
    Z -->|"Approved connector"| APP["Orders application"]
    VPN -->|"Old VPN ACL/route"| APP
    VPN --> OTHER["Legacy network resources"]
    CONTROL["Migration gates"] -. "Gradually close VPN routes to migrated apps" .-> VPN
    CONTROL -. "Test ZTNA deny independently" .-> Z
~~~

During **ZTNA deny** tests, you must prevent the legacy VPN path from **overriding ZTNA’s decision**. This does not require shutting down the entire VPN immediately: apply **pilot user/group ACLs targeting that exact app** and use isolated test clients/paths with routing evidence.

### 16.3. Full Tunnel, Split Tunnel, and Application Steering

- **VPN full tunnel:** most Internet/corporate traffic flows through the VPN gateway per policy.
- **VPN split tunnel:** only traffic for designated prefixes/corporate destinations enters the VPN; other traffic goes directly.
- **ZTNA app steering:** the client sends only traffic for cataloged applications over the ZTNA path, per product mechanism.

Never assume **“ZTNA replaces VPN ⇒ all Internet traffic is filtered”**. If you need a secure web gateway, DNS security, CASB/SSE, or DLP, deploy them **as dedicated controls**.

### 16.4. Endpoint Conflicts

Common failures:

1. VPN DNS search suffixes override ZTNA resolver interception.
2. ZTNA assigns virtual IPs/FQDN mappings, while VPN routes send traffic elsewhere.
3. PAC/HTTP_PROXY/NO_PROXY and endpoint security agents steer applications onto the wrong path.
4. IPv6 traffic bypasses policy when only IPv4 is governed.
5. On-prem apps use split DNS inconsistent with cloud private zones.
6. Sleep/resume/roaming leaves cached routes or stale sessions.
7. OS updates or agent upgrades alter network filter ordering.

Maintain a **matrix across OS, agent version, network type, and app mode** and test thoroughly before broad rollout.

### 16.5. Decommissioning the VPN Is Not a Single Switch

Do not delete gateways, routes, or certificates until you have addressed:

- Site-to-site/IPsec tunnels for machine-to-machine systems.
- Remaining legacy applications.
- Emergency administration/break-glass access.
- VPN-dependent DNS, NTP, certificate enrollment, or monitoring dependencies.
- DR recovery flows and branch office systems.

**Success means eliminating unnecessary network-wide access**, not necessarily deleting every VPN connection in the organization.

## 17. Designing Least-Privilege ZTNA Policies

### 17.1. Context-Aware Decision Model

An access decision should evaluate at least:

~~~text
Subject       = verified user/workload identity
Device        = posture and device trust level
Resource      = approved application/service/FQDN/port
Action        = connect; HTTP method/operation where enforcement supports it
Context       = MFA strength, risk, location, time, sponsor
Session       = TTL, re-evaluation, revocation, and policy version
Enforcement   = PEP + connector/network policy + app auth
~~~

Every signal must have a **trusted source and defined refresh behavior**. For example, trusting an EDR state from a client-supplied HTTP header is unsafe. Nor should you pile up vague “risk scores” without understanding the underlying data and fallback behavior when signals are missing.

### 17.2. Illustrative Policy Matrix

| Policy | Subject | Device Condition | Resource | Context | Outcome |
| --- | --- | --- | --- | --- | --- |
| P-01 | sales-staff | Managed + compliant | Orders portal HTTPS | MFA | Allow |
| P-02 | hr-staff | Managed + compliant | HR portal HTTPS | Step-up when risk is high | Conditional allow |
| P-03 | finance-admin | Managed + healthy EDR | Finance admin portal | JIT + strong MFA | Time-bound allow |
| P-04 | external-vendor | Approved/browser-limited | Vendor support portal | Sponsor + expiry | Restricted allow |
| P-05 | contractor | Unmanaged | Production DB SSH/RDP | Any | Deny |
| P-06 | sales-staff | Any | Hypervisor management port | Any | Deny |
| P-07 | former-employee | Any | All internal | Disabled account | Deny |
| P-08 | workload-service | mTLS/workload identity | Approved API | Scope/audience | Dedicated service policy |

### 17.3. Least Privilege Across the Full Connection Path

Constrain at least:

1. **Who can request the app?** Group/role/identity policy.
2. **Which resource is reached?** Named app, FQDN/IP/port, connector assignment.
3. **Where can the connector go?** Firewall/route ACL between connector and backend.
4. **Whom does the backend accept?** TLS/client/service identity and application authorization.
5. **How long does access last?** Expiry, revalidation, revocation SLA.

If a user is denied at the broker yet still has a **VPN route to the same backend**, fix the **bypass path** before claiming the deny works.

### 17.4. Default-Deny Without Breaking Core Dependencies

Default-deny restricts access effectively, yet foundational flows for **IdP, DNS, NTP, certificate issuance, health, and broker/connector control** must be inventoried. Overly tight policies can break client authentication or connector updates. Never use such an incident as an excuse to open **0.0.0.0/0:any**.

### 17.5. Action-Level Permissions

A network-level ZTNA PEP may only know **connect to HTTPS app**; distinguishing **GET vs POST**, **read vs write**, or **object owner/tenant** typically belongs to the API/application or a capable L7 PEP. Never write **“read-only”** into an L4 network policy and assume the DB/API will know what that means.

## 18. PAM, Just-in-Time Access, and Emergency Access

Administrative access has a far larger blast radius than ordinary apps. For example, SSH to a bastion used to manage databases or Kubernetes clusters; a single ZTNA-permitted connection can lead to deep privileges if PAM and host authorization are weak.

### 18.1. Privileged Access Controls

| Control | Purpose |
| --- | --- |
| Separate privileged account | Never share admin and daily user identities |
| Phishing-resistant MFA | Reduces compromise from login phishing |
| Just-in-time (JIT) | Opens access only for a ticket/time window |
| Privileged Access Management (PAM) | Manages elevation, secret checkout, approvals/sessions |
| Bastion/session proxy | Prevents direct SSH/RDP to every host |
| Endpoint posture | Permits only managed, verified admin devices |
| Command/session audit | Investigates sensitive actions per privacy policy |
| Backend RBAC | Restricts admins to authorized target systems |

### 18.2. Do Not Substitute ZTNA for Privileged Identities

Permission to **connect over SSH TCP 22** does not grant **root**. Host key verification, SSH certificate/key rotation, host accounts, sudo/RBAC, and session controls remain mandatory. Likewise, permission to connect to the **Kubernetes API** does not replace cluster RBAC or admission controls.

### 18.3. Break-Glass When IdP/ZTNA Is Unavailable

Design **bounded recovery capabilities**, not a permanent public bypass:

1. Define **activation criteria** and approvers.
2. Prepare an **independent administrative path** appropriate to the infrastructure (out-of-band, console, segmented emergency VPN).
3. Enforce strong authentication, secure credential custody, clear ownership, and logging.
4. Scope strictly to **target hosts/services/ports**, time limit, and audit.
5. Test periodically in lab/DR exercises.
6. Revoke temporary access and reconcile logs after the incident.

**Break-glass must be tested while the IdP, endpoint agent, and ZTNA cloud service are unreachable.** An “emergency” account that still depends on the broken IdP is not a recovery path.

### 18.4. Never Default the Data Plane to Fail-Open

If the ZTNA broker loses connectivity, active sessions may remain alive depending on product design. Explicitly document **fail mode, session TTL, revocation limits, and monitoring**; never allow the broker to accept unauthenticated new connections merely to boost availability.

## 19. Cloud, Kubernetes, Service Mesh, and Machine-to-Machine Access

### 19.1. ZTNA for Cloud Applications

Applications in a VPC/VNet may sit behind a private load balancer, container service, or Kubernetes Service. Cloud connectors must have **private routes and firewalls** to the app, avoiding uncontrolled public LBs outside ZTNA.

Defense layers:

1. **ZTNA user policy** grants access to the app.
2. **Cloud security groups/network firewalls** permit only approved connector/broker paths.
3. **Kubernetes NetworkPolicy** restricts ingress to backend Pods where CNI enforces it.
4. **Service mesh mTLS/AuthorizationPolicy** authenticates workload peers where deployed.
5. **Application/API authorization** validates JWT/audience/scope/tenant.

### 19.2. Do Not Treat ZTNA as Kubernetes NetworkPolicy

ZTNA can govern **remote users reaching a private app**, whereas a compromised Pod inside the same cluster can still call the backend directly if network/mesh policies are permissive. Dedicated **east–west microsegmentation** is still required.

### 19.3. Machine-to-Machine Access

If an on-prem backup system needs to write data to cloud storage, a **site-to-site VPN/IPsec tunnel, private interconnect, service mesh mTLS, or workload identity** is typically more appropriate than user-facing ZTNA. Use **service principals and resource authorization**; never embed human user credentials onto batch servers to keep connections alive.

### 19.4. API Gateways and Access Tokens

A ZTNA client permitted to connect to an API still needs an **access token with the right issuer, audience, and scope**, and the backend must perform object/tenant authorization. A ZTNA path does not turn an ID token into an API access token or bypass application authentication.

### 19.5. Multi-Cloud/Multi-Region

When connectors operate across multiple regions:

- Design consistent policy/trust while constraining data paths per region.
- Test DNS, latency, PoP routing, and certificate chains.
- Verify compliance and data residency of the **broker data plane**.
- Restrict cross-region failover to approved backends.
- Correlate logs across regions according to access rights and retention rules.

### 19.6. Zero Trust and On-Premises Offices

Migrating only remote users while letting employees **on the corporate LAN reach every sensitive app directly** creates inconsistent security posture. Depending on your model, apply **consistent ZTNA access policies regardless of user location** or combine NAC and microsegmentation; never treat plugging into an office jack as proof of authorization.

## 20. Observability: Measuring Effectiveness Instead of Counting Successful Logins

### 20.1. Telemetry Sources

| Source | Information Provided | Limitations |
| --- | --- | --- |
| **ZTNA broker/PEP logs** | Identity, resource, session, policy decision, device state | Does not see every object/backend data access |
| **IdP logs** | MFA, token/session issuance, risky sign-ins | Does not prove network paths are restricted |
| **MDM/EDR** | Device compliance, detections, risk updates | Posture may be stale |
| **Connector logs/health** | App connections, transport errors, PoP/relay, backend reachability | Does not always show granular user identity |
| **VPN gateway** | User/assigned IP/routes/legacy connections | Does not prove app-level authorization |
| **Cloud firewall/flow logs** | CIDR/port/NAT/allow-deny at cloud boundaries | Does not see all payloads/user identities |
| **DNS resolver logs** | Queried FQDNs and resolution errors | Does not prove all connections used that resolver |
| **App/API/database logs** | Operation, user/tenant, authorization verdict | Does not see packets blocked before reaching the app |
| **PAM/session audit** | Privileged access actions | Covers only sessions routed through PAM |

### 20.2. Meaningful KPIs and KRIs

| Metric | Meaning |
| --- | --- |
| % apps with owner and dependency inventory | Migration readiness |
| % remote users accessing apps without broad VPN routes | Access transformation progress |
| Number of subnets/ports reachable per user post-migration | Remaining lateral movement surface |
| % apps with named-resource and conditional access policies | Least-privilege maturity |
| Number of connectors with allow-all egress | Connector overprivilege risk |
| Session revocation latency after user disable / posture failure | Enforcement effectiveness |
| ZTNA allow/deny by app, role, and posture | Policy usage profile |
| Application success rate / p95/p99 latency | User impact |
| Number of DNS/SSO/agent conflicts | Coexistence stability |
| Direct-backend bypass findings | Protection beyond the broker |
| Overdue VPN exceptions | Remaining technical debt |
| MTTR and support tickets by app/device | Rollout stability |

### 20.3. Privacy and Log Minimization

ZTNA logs can reveal **users, locations/IPs, app access history, posture, and device details**. Ensure:

- Clear usage purpose and retention policies.
- Role-based access (RBAC) for SOC, help desk, and application owners on a need-to-know basis.
- Pseudonymization/redaction during centralized analytics.
- Avoidance of storing **Bearer tokens, private keys, cookies, or sensitive payloads**.
- Auditing of who accesses or exports logs.

### 20.4. Simulated Log: Access Denied Due to Posture

~~~json
{
  "timestamp": "2026-11-28T14:15:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "ztna_access_decision",
  "subject_ref": "user-lab-0042",
  "identity_provider": "enterprise-idp-lab",
  "resource_id": "app-hr-portal",
  "requested_fqdn": "hr.internal.example.test",
  "protocol": "HTTPS",
  "device_ref": "managed-laptop-lab-17",
  "device_compliance": "non_compliant",
  "mfa_result": "pass",
  "decision": "deny",
  "reason": "device_posture_requirement_not_met",
  "policy_version": "ztna-policy-lab-07",
  "session_created": false,
  "request_id": "req-ztna-lab-042"
}
~~~

**MFA passed, yet posture failed ⇒ still denied.** This is a synthetic lab schema, not a specific vendor’s log format.

### 20.5. Simulated Log: Detecting a VPN Route Bypass

~~~json
{
  "timestamp": "2026-11-28T14:20:00+07:00",
  "dataset": "synthetic-training-event",
  "event_type": "access_path_discrepancy",
  "subject_ref": "pilot-user-lab-011",
  "resource_id": "app-orders-portal",
  "ztna_decision": "deny",
  "ztna_reason": "resource_not_assigned",
  "legacy_vpn_connected": true,
  "legacy_path_to_resource": "reachable",
  "network_source": "10.77.0.42",
  "network_destination": "10.20.10.15",
  "risk": "deny_bypassed_by_remaining_vpn_access",
  "recommended_action": "restrict_legacy_acl_before_claiming_ztna_enforcement"
}
~~~

This simulated event shows that a **ZTNA policy deny is not real protection** if the application remains reachable via another VPN route. Route and firewall logs must be correlated to prove actual paths and impact.

## 21. Vendor-Neutral ZTNA Policy Model

The YAML below expresses **security intent, approval conditions, and test evidence**. It is **not a directly deployable configuration** for any ZTNA service, firewall, VPN, IdP, or Kubernetes cluster:

~~~yaml
ztnaMigrationPolicy:
  name: remote-access-modernization
  environment: isolated-training
  ownership:
    sponsor: security-architecture
    identityTeam: identity-platform
    networkTeam: network-operations
    applicationOwner: orders-team
    serviceDesk: employee-it
  sourceOfTruth:
    identities: approved-enterprise-idp
    devicePosture: approved-mdm-and-edr
    applications: owned-application-catalog
    changeApproval: controlled-ticket-workflow
  policyDefaults:
    unauthenticated: deny
    unassignedApplication: deny
    missingRequiredDeviceSignal: deny-sensitive-access
    directBackendBypass: deny
    unknownConnectorDestination: deny
    requireTlsIdentityValidation: true
    requireApplicationAuthorization: true
  applications:
    - id: app-orders-portal
      destination:
        hostname: orders.internal.example.test
        protocol: HTTPS
        port: 443
      allowedSubjects:
        - sales-staff
      controls:
        mfa: required
        device: managed-and-compliant
        maxSessionAge: according-to-risk-policy
        actionScope: app-connect-only
      connectorPool: corporate-web
      backend:
        allowedSource: corporate-web-connectors-only
        enforceApplicationTokenAndObjectRights: true
      legacyVpn:
        mode: phased-disable
        denyLegacyPathAfterAcceptance: true
    - id: app-hr-portal
      destination:
        hostname: hr.internal.example.test
        protocol: HTTPS
        port: 443
      allowedSubjects:
        - hr-staff
      controls:
        mfa: phishing-resistant-preferred
        device: managed-and-compliant
        stepUpForSensitiveActions: true
      connectorPool: restricted-hr
      backend:
        allowedSource: restricted-hr-connectors-only
        applicationAuthorization: mandatory
    - id: admin-bastion
      destination:
        hostname: bastion.internal.example.test
        protocol: SSH
        port: 22
      allowedSubjects:
        - approved-operations-oncall
      controls:
        mfa: phishing-resistant-required
        device: privileged-managed-device
        pamApproval: required
        justInTimeAccess: required
        sessionAudit: according-to-policy
      connectorPool: privileged-admin
      backend:
        hostIdentityValidation: mandatory
        privilegedAuthorization: separate
  connectorControls:
    splitPoolsByTrustZone: true
    restrictConnectorEgressToApprovedApps: true
    restrictBrokerOutboundDestinations: true
    rotateConnectorIdentity: true
    avoidUnapprovedPublicInboundListeners: true
    requireHighAvailabilityForCriticalApps: true
  coexistence:
    prohibitUnreviewedVpnRoutesIntoMigratedApps: true
    testDualClientDnsAndProxyBehavior: true
    keepLegacyProtocolExceptionsWithExpiry: true
    requireNegativeTestsWithoutAlternateVpnPath: true
  monitoring:
    correlateIdpZtnaConnectorVpnAndAppEvents: true
    trackSessionRevocationLatency: true
    detectDirectBackendExposure: true
    logPolicyVersionAndDecisionReason: true
    redactSecretsAndSensitiveDeviceData: true
  governance:
    deployViaReviewedChangeControl: true
    requireApplicationOwnerSignOff: true
    requirePilotSuccessAndRollbackTest: true
    expireContractorAndTemporaryAccess: true
    maintainBreakGlassAccess: true
~~~

### 21.1. Enforcement Scope of the YAML

A field like **denyLegacyPathAfterAcceptance: true** does not automatically turn off a VPN route. Each requirement must be mapped into **real VPN gateway ACLs, firewalls, identity groups, and application publishing policies** in your actual products. Similarly, **maxSessionAge** or **sessionAudit** must be given security-approved concrete values rather than treating descriptive strings as enforced configuration.

### 21.2. Input Data Sources Must Be Verified

A policy is only as trustworthy as its inputs:

- IdP groups cannot have unauthorized members added.
- Device posture comes from verified agents/certificates/MDMs.
- Cataloged app resources have defined owners and endpoints.
- Connector groups/pools genuinely constrain network reachability.
- Policy versions and audit records are protected against unauthorized tampering.

### 21.3. Policy May Only Govern App Connect, Not Business Actions

If the PEP supports only **TCP connect** to an HTTPS service, it cannot distinguish **read/write/export** inside the API. **Operation- and object-level authorization belongs to the application or an L7 gateway capable of enforcing it.** Never use a YAML intent statement to skip backend checks.

## 22. Pseudocode for Access Decisions and Session Revocation

This is **defensive** logic; it is not vendor code and contains no bypass mechanisms:

~~~text
evaluateAccess(request):
    subject = verifyIdentityProviderAssertion(request.identity)
    if subject is invalid or disabled:
        return DENY("invalid_identity")

    resource = resolveApprovedApplication(request.resourceId)
    if resource does not exist:
        return DENY("unknown_application")

    if not isAssigned(subject, resource):
        return DENY("resource_not_assigned")

    if not hasRequiredAuthenticationStrength(subject, resource):
        return REQUIRE_STEP_UP("mfa_required")

    device = verifyTrustedDevicePosture(request.deviceEvidence)
    if resource.requiresManagedDevice and not device.isTrustedCompliant:
        return DENY("device_posture_noncompliant")

    if riskPolicyRequiresReview(subject, device, resource, request.context):
        return DENY_OR_REVIEW("context_risk")

    if resource.expiryReached or grantExpired(subject, resource):
        return DENY("grant_expired")

    return ALLOW_SESSION(
        resource=resource.approvedFqdnAndPort,
        policyVersion=activePolicyVersion,
        maxLifetime=approvedSessionTtl,
        monitorPostureAndIdentityChanges=true
    )

enforceConnection(session, actualDestination):
    assert session.authorized
    assert destinationMatchesApprovedResource(actualDestination, session.resource)
    assert protectedTransportAndEndpointIdentity(actualDestination)
    assert connectorNetworkPolicyAllowsOnlyApprovedBackend(actualDestination)
    forwardOnlyAuthorizedApplicationTraffic()

onIdentityDisabledOrDeviceNonCompliant(event):
    invalidateApplicableNewAccessGrants()
    revokeOrTerminateExistingSessionsWithinApprovedSla()
    verifyAtDataPlaneThatRevocationTookEffect()
    emitRedactedAuditEvent()
~~~

### 22.1. Continuity Is Not a Slogan

**monitorPostureAndIdentityChanges=true** states an intent; implementation must specify:

- Through what mechanism does the system receive events from IdP/MDM/EDR?
- What are the polling intervals and cache TTLs?
- Are open TCP/WebSocket/SSH sessions closed?
- If the event source is unavailable, how does the policy respond?
- From which event to which enforcement state is the **revocation SLA** measured?

Do not label a system **“continuous authorization”** merely because users must log in once per day.

### 22.2. Avoid Fail-Open on Policy Evaluation Errors

A missing attribute, IdP timeout, or invalid device attestation must not turn into **Allow** merely to preserve availability. Define **policy-specific fail modes**, owned and time-bound exceptions, logging, and recovery plans.

### 22.3. PEP Must Bind the Session to the Exact Resource

If a user is granted the **HR portal HTTPS**, the PEP/connector must not accept an arbitrary request to the **HR database:5432** simply because they share a subnet. FQDN/DNS/virtual-IP mappings must be bound to the **approved destination/port and actual backend connection**, including redirects and alternate addresses.

### 22.4. Resource Identity Independent of IP Addresses

IPs can change due to cloud autoscaling. Even with flexible FQDN/app IDs, you still need **DNS integrity, TLS server identity, connector routing**, and app catalog constraints so traffic cannot be redirected to unintended targets.

## 23. Phased Migration Roadmap

### Phase 0 – Sponsor, Scope, and Success Criteria

Before purchasing or deploying products, define:

- Scope: remote human access, partner access, admin access, or also workload connectivity?
- Initial target apps and excluded apps.
- Sensitive assets to protect; trust zones, compliance, and data residency.
- Who holds the **service owner, identity owner, network owner, SOC owner**, and sponsor roles.
- Targets for **latency, availability, revoke SLA, help desk tickets, and security exposure**.
- Rollback and break-glass mechanisms.

### Phase 1 – Discovery and Baseline

1. Inventory VPN routes, users, groups, DNS, apps, protocols, and dependencies.
2. Inspect authorized firewall/flow/DNS logs and validate them with application owners.
3. Document **current exposure** by user group and subnet/service.
4. Build the app catalog and classify **A/B/C/D/E** as described in Section 7.
5. Collect baseline latency, session rates, failures, and peak user counts.
6. Document existing VPN exceptions with owners and reasons.

### Phase 2 – Identity, Posture, and Connector Foundation

1. Verify IdP federation, MFA, group ownership, and lifecycle workflows.
2. Establish MDM/EDR posture sources and an exception process.
3. Deploy connector pools in the appropriate trust zones.
4. Restrict connector egress to exact resources; do not route all subnets.
5. Configure DNS/private zones, TLS trust, and certificate rotation.
6. Enable log correlation and health metrics.
7. Test HA and broker/control-plane outage modes.

### Phase 3 – Low-Risk Web App Pilot

- Choose an owned web app with standard HTTPS and manageable redirects.
- Select a user cohort **representative of OS, location, and identity profiles**.
- Execute positive tests for business workflows and **negative tests** for unauthorized apps.
- Ensure pilot connections cannot reach the tested app via the legacy VPN path.
- Measure latency, support cases, UX, and certificate errors.

### Phase 4 – Wave-Based Expansion

Migrate wave by wave:

1. Standard employee portals.
2. Restricted business apps with posture/JWT requirements.
3. Partner/vendor apps with expiry and sponsor governance.
4. SSH/RDP/database clients with PAM/JIT.
5. Legacy apps after resolving dependencies or under controlled segmented VPN exceptions.

**Do not sequence waves purely by user count**; high-risk applications need longer validation even with few users.

### Phase 5 – Reducing VPN Privileges

Once an app passes acceptance:

- Narrow **VPN ACLs/routes** for the pilot group or all migrated users.
- Audit direct IPs, alternate public LBs, and LAN-based bypasses.
- Remove legacy VPN groups granted out of habit that are no longer needed.
- Retain separately approved **site-to-site, legacy, and emergency paths**.
- Re-run negative tests to prove unauthorized sources no longer have reachability.

### Phase 6 – Optimization and Steady-State Operations

- Periodic entitlement reviews and deprovisioning audits.
- Connector pool hardening, upgrades, and certificate rotation.
- Incident/runbook drills and break-glass testing.
- Access telemetry and policy drift detection.
- Regular cost, bandwidth, latency, and availability reviews with owners.

## 24. Canaries, Change Gates, Rollback, and Cutover

### 24.1. Never Migrate the Entire Network at Once

Effective migrations use **small waves** and constrain blast radius. Illustrative plan:

| Wave | Workload | Expansion Criteria |
| --- | --- | --- |
| W0 | Lab/staging | Auth, DNS, TLS, protocol tests, and deny cases all pass |
| W1 | Single web app, pilot users | Owners sign off, tickets/latency within thresholds |
| W2 | Multiple internal portals | Connector capacity, HA, and app mappings stable |
| W3 | Sensitive apps | Managed device, strong MFA, resource authz, revoke SLA pass |
| W4 | SSH/RDP/DB via privileged controls | PAM/JIT, audit, protocol compatibility pass |
| W5 | Legacy/remaining VPN paths | Replacement design or time-bound exception in place |

### 24.2. Change Gates

Cut over each app only when:

1. **Resource owner sign-off**, app catalog, and port/dependency coverage are confirmed.
2. IdP/MFA/posture/risk policies pass testing across target device types.
3. Client DNS/TLS/app auth work **without broad VPN access**.
4. Connector/backend firewalls restrict exact sources and destinations.
5. Negative tests block **unauthorized users, non-compliant devices, direct backend IPs, and VPN bypass**.
6. App success rate, latency, and support tickets remain within approved SLOs.
7. Session revocation and break-glass are verified.
8. Telemetry, rollback, incident owner, and communication plans are ready.

### 24.3. Rollback Per Application, Never Unbounded Network Expansion

If rollback is required, prefer:

- Restoring an **app/group-specific VPN ACL** for a bounded duration.
- Reapplying minimum MFA and source/device restrictions.
- Keeping connector policies and routes intact rather than deleting them by mistake.
- Monitoring traffic shifting back to VPN and logging an exception expiry ticket.
- After remediation, re-running **ZTNA allow/deny + VPN bypass** tests before closing the exception.

**Never roll back via “allow entire RFC1918”** or by removing MFA for all users. If service continuity cannot be preserved without violating policy, escalate to owners and security for a time-bound exception decision.

### 24.4. Security Invariants

Invariants that must never change during rollout or rollback:

| Invariant | Verification Method |
| --- | --- |
| Admin endpoints are not public | Cloud firewall/asset inventory + negative tests |
| Former users cannot access apps | IdP/PEP effective deny and session revocation |
| Non-compliant devices cannot access sensitive apps | Decision logs + client test |
| Connectors reach only authorized backends | Firewalls/effective routes + flow logs |
| Apps enforce tenant/object authorization | Backend authorization tests |
| No broad VPN routes opened outside approved exceptions | VPN ACL/route reviews and reachability tests |
| Credentials are not exposed in logs | Log sampling/audit |

### 24.5. Definition of “Migrated”

An app is considered **migrated** when authorized users operate smoothly over ZTNA, unauthorized sources are blocked, **the legacy VPN path is revoked or covered by an explicit exception**, application authorization remains enforced, and the owner has signed off. **Never rely solely on a dashboard showing ZTNA login counts.**

## 25. Safe Lab Migration Test Matrix

**Scope:** use only **simulated or authorized** users, endpoints, tenant data, VPN gateways, IdPs, and applications. Never use someone else’s credentials, scan third-party subnets, attempt production bypasses outside approved scope, conduct DoS attacks, or emit sensitive data into logs. Tests that alter accounts, groups, or routes must run in a **lab with rollback**.

### 25.1. Positive and Negative Tests

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T-01 | Strongly authenticated sales employee on compliant device accesses Orders portal | Allow exact HTTPS app |
| T-02 | Same employee attempts unassigned HR portal | Deny at PEP, no backend connection |
| T-03 | Password only, missing required MFA | Deny or require step-up per policy |
| T-04 | Simulated IdP assertion with wrong issuer/audience/profile | Reject, no session created |
| T-05 | User disabled in IdP before sign-in | Deny new session grant |
| T-06 | User disabled while session is active | Revoke within approved SLA and verify at data plane |
| T-07 | User removed from app-authorized group | New access denied; active sessions handled per revoke policy |
| T-08 | Contractor accessing Support portal before expiry | Allow within scope, MFA, and device policy |
| T-09 | Contractor past grant expiration | Deny; no legacy VPN fallback path |
| T-10 | Managed device meeting baseline posture | Allow app per matching policy |
| T-11 | Non-compliant device despite passing MFA | Deny sensitive app per posture policy |
| T-12 | Posture signal stale/missing in lab | Apply sensitivity-appropriate fail mode; no auto allow-all |
| T-13 | BYOD accessing approved clientless web app | Only approved restricted features |
| T-14 | BYOD attempting thick client/out-of-policy protocol | Deny per catalog/mode |
| T-15 | User accesses published app URL/FQDN | Correct resolution/routing and successful TLS verification |
| T-16 | User attempts direct private IP to unassigned app | No route / blocked by PEP or firewall |
| T-17 | User attempts FQDN outside catalog | Deny or unrouted per policy |
| T-18 | VPN pilot group still has route to ZTNA-denied app | Test flags bypass; migration gate must fail |
| T-19 | Migrated app’s VPN ACL revoked for pilot user | No alternate VPN path to app |
| T-20 | VPN still required for standalone legacy app | Only exact legacy app/subnet/ports allowed |
| T-21 | VPN and ZTNA clients connected simultaneously in lab | No unintended DNS/route/PAC conflicts |
| T-22 | ZTNA client reconnects after sleep/roaming | Session and DNS policies hold without bypass |
| T-23 | Private DNS zone resolved correctly by connector | Correct backend private IP and TLS hostname |
| T-24 | Correct A record while AAAA routes outside ZTNA path | Detect/deny IPv6 bypass |
| T-25 | Proxy callback/redirect to secondary FQDN | Only approved routes allowed, no unintended wildcards |
| T-26 | HTTPS app presents invalid TLS cert hostname or chain | Client/connector rejects without skipping verification |
| T-27 | Backend receives spoofed `X-Authenticated-User` header from client | Untrusted header rejected/stripped |
| T-28 | `corporate-web` connector reaches only Orders/HR ports | Unauthorized backend/DB destinations blocked |
| T-29 | Connector attempts SSH to uncataloged DB admin | Denied by firewall/effective policy |
| T-30 | Connector pool loses one node/AZ in lab | Fails over within SLO; policies and logs preserved |
| T-31 | Broker/IdP temporarily unavailable in lab | Approved fail mode; no unauthorized new grants |
| T-32 | Valid connector certificate/key rotation | New connections stay authenticated; private keys not logged |
| T-33 | SSH via privileged ZTNA path with valid host key | Connects to right bastion; PAM/JIT and host auth work |
| T-34 | SSH attempt to unauthorized host | Denied even if in the same subnet as bastion |
| T-35 | RDP client requiring channels/UDP per design | Compatibility verified without opening whole network |
| T-36 | SMB/AD legacy app in lab | Required dependencies documented/evaluated; no false compatibility assumptions |
| T-37 | Database client holding pooled connection past expiry | Session/revocation behavior and DB authorization measured |
| T-38 | Orders app receives access token with wrong audience | Backend/API denies despite ZTNA network allow |
| T-39 | Valid token used to access another tenant’s object | Backend denies object authorization |
| T-40 | Machine workload attempts to use human ZTNA grant | Rejected or requires workload-specific identity |
| T-41 | Admin JIT grant expires | New sessions blocked; existing sessions follow revoke SLA |
| T-42 | Break-glass drill while IdP is unavailable in lab | Recovery path has owner/MFA/audit without opening all-network access |
| T-43 | ZTNA-only app still has public backend LB | Detected, gate fails, containment triggered |
| T-44 | ZTNA app called directly by LAN user | Evaluated against internal policy; never assumed safe |
| T-45 | IAM/connector/firewall rule modified outside IaC | Drift/audit alert handled via change control |
| T-46 | ZTNA policy canary rollout followed by rollback | Allow/deny and security invariants preserved |
| T-47 | Unauthorized client probes non-catalog app via alternate port | Denied or unrouted per policy |
| T-48 | Application p95/p99 latency check post-migration | Within SLO and signed off by app owner |

### 25.2. Minimum Evidence Per Test Case

1. **Environment and test authorization**, with personal data masked in subject/device refs.
2. **Resource ID, FQDN, port, protocol**, app owner, and policy version.
3. Identity evidence as **verification outcomes**, without storing tokens, passwords, or private keys.
4. Posture signal source, snapshot age, and policy decision.
5. **ZTNA broker/PEP decision** and session created/denied/revoked state.
6. **Legacy VPN route/ACL state** and actual data path during deny tests.
7. **Connector→backend firewall evidence**, DNS/TLS/server identity.
8. **Application authorization outcome** independent of network controls.
9. Timestamps, request ID, latency, flow logs, and **evidence source**.
10. Impact on legitimate clients and rollback ticket if changes were made.

### 25.3. Why Seeing “Access Denied” Is Not Enough

A UI error stating **Access denied** could stem from the IdP, ZTNA policy, posture, connector DNS, upstream TLS, backend 403, or missing client route. To prove **the ZTNA resource policy properly denied access**, you must verify a **PEP deny decision**, no permitted connector→backend flow, and **no alternate path** via VPN, Internet, or LAN within the protected scope.

### 25.4. Why a Successful Connection Is Not Enough

If a pilot user opens Orders successfully, the request might have **traversed the old VPN** due to DNS/route precedence rather than ZTNA. Inspect the **PEP session ID, connector flows, application logs, and legacy VPN path**. Likewise, a backend HTTP 200 does not prove the device passed a posture check.

### 25.5. Testing Real Session Revocation

An effective test:

1. Sign in as an authorized lab user and open a valid app connection.
2. Record the active session timestamp and policy version.
3. Disable the user or mark device posture non-compliant in the lab as authorized.
4. Observe **when new connections are blocked**.
5. Observe **when the active session stops working**.
6. Compare against the SLA/TTL and identify cache or long-lived session limitations.
7. Correlate application logs rather than looking only at portal UI state.

**Do not assume all TCP protocols or established sessions close at the exact same instant.** Results must reflect the product’s true capability and fail mode.

## 26. Runbook: Users Cannot Reach an Application After Cutover

**Scenario:** Sales employees migrated from VPN to ZTNA. After cutover, several users cannot reach the Orders portal while others work fine. Support reports **“ZTNA is broken”** without identifying the failing layer.

### Stage 1 – Symptom Triage

| Symptom | Suspected Cause Group |
| --- | --- |
| Cannot reach login portal | DNS/proxy/Internet reachability, IdP outage |
| MFA loop or redirect error | IdP federation, cookies/callback, clock skew |
| “Device not compliant” | MDM/EDR sync, enrollment, posture policy |
| “Application not assigned” | Group membership, catalog, user role |
| DNS NXDOMAIN or wrong private hostname | Client ZTNA DNS mapping, split DNS, resolver |
| Connection timeout after PEP allow | Connector health, route/firewall, backend listener |
| HTTPS certificate/hostname error | TLS SAN/SNI, connector upstream trust |
| HTTP 401/403 | API authentication/authorization, user/tenant rights |
| Only Windows/Mac/mobile fails | Agent compatibility, OS DNS/network filters |
| Only off-office network fails | Network path, captive portal, Internet/PoP |
| Fails only after sleep/resume | Cached DNS/route/session, agent reconnection |
| Fails only in one region | Connector pool/PoP routing/zone availability |

### Stage 2 – Collect Events Without Exposing Secrets

Record **app ID, timestamp, request ID, client OS/agent version, user ref, device compliance state, network type/location, IdP result, PEP decision, connector health, and backend status**. **Never ask users to send passwords, tokens, private keys, or screenshots containing secrets.**

### Stage 3 – Follow the Verification Chain

1. **Identity:** Did IdP login/MFA succeed and do the token/assertion target the right app?
2. **Assignment:** Does the user/group hold app entitlement under the active policy version?
3. **Device posture:** Is the endpoint compliant and is the signal fresh?
4. **Client DNS/routing:** Does the FQDN take the ZTNA path or drift to a VPN/ISP resolver?
5. **Broker/PEP:** What decision was recorded and was a session created?
6. **Connector:** Is it healthy, in the right pool/region, and able to reach the backend?
7. **Backend TLS:** Are certificate/hostname/chain valid?
8. **Application:** Is the listener healthy, and does the user/tenant hold rights?
9. **Alternatives:** Does the app have unintended Internet/VPN/LAN paths?
10. **Evidence:** Correlate logs using matching timestamps and request IDs.

### Stage 4 – Narrow Remediation

- Wrong group assignment: verify **owner approval** before fixing; never grant all-apps.
- Stale posture: fix MDM/EDR sync health; do not disable posture org-wide.
- DNS error: correct private DNS/agent config; do not arbitrarily force public resolvers.
- Connector fault: fail over pool / repair network or cert per runbook; never expose the backend publicly.
- App 401/403: escalate to the app owner to check token/resource rights; do not loosen network ACLs.
- Unsupported legacy protocol: grant a **time-bound segmented VPN exception**, rather than pretending migration succeeded.

### Stage 5 – Rollback If Necessary

If impact breaches SLO, trigger rollback **only for the affected app/wave**. Preserve identity/MFA and constrained ACLs. Record owner, expiry, user impact, and time window; after remediation, re-run both allow/deny and VPN-bypass checks.

### 26.1. Incident: ZTNA Denies Access, Yet Legacy VPN Still Permits It

If a pilot user is denied by the broker while the app remains reachable over VPN:

1. Inspect routes and the **effective VPN ACL** on the relevant gateway.
2. Correlate destination IP/NAT and backend flow logs.
3. Restrict legacy ACLs to only necessary apps/groups without disrupting unrelated tunnels.
4. Check for direct public or IPv6 paths.
5. Re-run negative tests once the VPN path is constrained.
6. Mark **security acceptance failed** until unauthorized sources lose reachability.

### 26.2. Incident: Session Revocation Fails to Take Effect

When a user has been disabled yet an existing connection still works, inspect:

- Session/token TTLs, active session binding, and broker revocation mechanisms.
- IdP group sync intervals and connector/access policy caches.
- Long-lived SSH/RDP/WebSocket/TCP sessions.
- Whether the backend checks user authorization continuously or only trusts connection startup.
- Whether the revocation SLA distinguishes between **new sessions** and **existing sessions**.

If sensitive data permissions are at risk, coordinate **app/API/token revocation and network containment** per incident response procedures rather than waiting solely on an IdP event.

## 27. Capstone Case Study: Migrating an HR Portal to ZTNA While Retaining Legacy VPN and Networks

**Scenario:** An enterprise has 800 employees, 60 contractors, two cloud VPCs, and an on-prem data center. The HR portal lives at **hr.internal.example.test** over HTTPS. Before migration, employees connecting via VPN receive a route to **10.30.0.0/16**. Firewalls allow access to the HR portal and many operational services from the VPN client pool.

The project team selects a 40-person pilot group, deploys a ZTNA connector near the HR portal, enables IdP MFA, managed-device posture, and policy **hr-staff → HR app:443**. Pilot results: everyone reaches the HR portal and the ZTNA dashboard reports 100% successful requests. The team plans to decommission the VPN immediately.

### 27.1. Unidentified Issues

1. **All pilot users still hold legacy VPN routes/ACLs** to 10.30.0.0/16. Some traffic may still traverse the VPN rather than the connector when both agents run.
2. **The connector subnet is permitted to reach all of 10.30.0.0/16** instead of only HR frontend/backend destinations.
3. The HR portal relies on an **SMB document share** accessed by a thick client during payroll workflows, omitted from the app catalog.
4. A group of contractors has local accounts inside the HR portal **outside IdP group governance**.
5. The HR backend still has an **old NodePort/public LB in the DR cloud** missed by edge asset inventory.
6. Endpoints use the right browser, yet **application object-level RBAC** fails to distinguish company-wide HR staff from unit-specific HR managers.

### 27.2. Why Login Metrics Are Insufficient

A 100% ZTNA login metric proves only that **those authentication events were observed**. It does not prove:

- Traffic actually traversed the connector in all use cases.
- The subnet is no longer reachable over the legacy VPN.
- The connector cannot be used to reach other backends.
- The payroll file workflow will survive VPN shutdown.
- Contractors are properly authorized and time-bounded.
- The HR application refuses cross-employee record access.

### 27.3. Layered Remediation Plan

| Issue | Action | Evidence |
| --- | --- | --- |
| VPN path still reaches HR | Narrow pilot routes/ACLs away from migrated app while isolating legacy apps | Negative tests + VPN/backend flows |
| Connector reaches whole subnet | Restrict connector egress to approved HR endpoints/ports only | Effective firewall + denied destinations |
| Uncataloged payroll SMB | Separate workflow/VDI or grant segmented VPN exception | End-to-end payroll test |
| Contractor local accounts | Sync under identity governance/sponsor/expiry or revoke | App/IdP user reconciliation |
| DR public LB | Inventory, lock down origin, inspect IPv6/NodePorts | External reachability tests |
| Overly broad HR role | Enforce app RBAC/tenant-object policy and audit | Cross-role negative tests |

### 27.4. Target Architecture After Remediation

~~~mermaid
flowchart TB
    H["HR employee / managed compliant device"] -->|"IdP MFA + app assignment"| Z["ZTNA broker/PEP"]
    Z -->|"Approved session"| C["Restricted HR connector"]
    C -->|"HTTPS 443, backend allowlist"| HR["HR portal"]
    HR -->|"HR role + record authorization"| D[("Personnel records")]
    V["Legacy VPN client"] -. "No route to HR for migrated cohort" .-> HR
    C -. "Cannot scan/access other systems" .-> O["Other subnet resources"]
    L["Payroll legacy workflow"] -->|"Temporary segmented access"| S["SMB/VDI path"]
    DR["Old DR public LB"] -. "Blocked/removed" .-> HR
    SOC["SOC"] -. "Review logs, exceptions, revocation" .-> Z
    SOC -. "Network and app audit" .-> HR
~~~

### 27.5. Final Decision

Never shut down the entire VPN at one stroke while payroll, DR, or legacy admin workflows depend on it. Cut over **app by app and group by group** once:

1. All access paths are inventoried.
2. Authorized HR traffic takes the intended ZTNA path.
3. Non-HR users and non-compliant devices are denied HR access.
4. Legacy VPN/client paths are restricted.
5. Connectors reach only the intended HR backend.
6. HR application role/tenant authorization is verified.
7. Time-bound fallback and comprehensive logging exist.

**Lesson learned:** migration does not succeed merely by changing the login portal; you must prove **reachability is reduced, data permissions remain protected, and legacy dependencies are not forgotten**.

## 28. Common Pitfalls When Migrating VPN to ZTNA

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| “VPN always grants the whole network; ZTNA is always safer” | Compares labels instead of effective access | Measure actual routes, ACLs, app reachability, and policy enforcement |
| “The goal is eliminating VPN at all costs” | Breaks legacy/DR/site-to-site flows or forces broad exceptions | Migrate per app; keep approved segmented VPN where needed |
| “ZTNA uses no tunnels” | Misunderstands data plane, direct/relay paths, and firewall needs | Verify how the product actually transports traffic |
| “Successful IdP login grants every app” | Omits resource assignment/authorization | Enforce policies per app, group/role, device, and expiry |
| “MFA is enough for admin access” | Compromised devices or non-JIT users still enter | Enforce posture, PAM/JIT, and backend admin auth |
| “MDM compliant means the endpoint cannot be compromised” | Over-trusts stale signals | Combine EDR, risk signals, least privilege, and revocation |
| “Allow on missing device signal to avoid disruption” | Sensitive apps fail open | Choose risk-tiered fail modes and bounded exceptions |
| “The catalog needs only the initial hostname” | Redirect/API/SMB/SSO dependencies break | Map dependencies and run end-to-end flow tests |
| “Web proxies replace all VPN protocols” | RDP/SMB/UDP and thick clients fail | Match access modes to protocol support |
| “Turn on ZTNA and leave broad VPN routes forever” | Deny policies get bypassed | Narrow VPN ACLs per wave and run negative tests |
| “No need to test path when an app works via both VPN and ZTNA” | Unclear which path traffic uses | Correlate PEP sessions, connector flows, and VPN logs |
| “FQDN resolves ⇒ user is authorized” | Confuses DNS with AuthN/AuthZ | Enforce TLS, PEP resource policy, and backend auth |
| “App in private subnet has no public path” | NodePort/LB/IPv6/origin bypasses | Maintain asset inventory, firewalls, and direct-path tests |
| “Outbound connectors need no hardening” | Connectors become lateral movement pivots | Apply egress least privilege, IAM, certificates, and HA |
| “Open connector to the whole subnet to avoid missing ports” | Recreates broad VPN access at the connector | Specify exact backend FQDN/IP/ports and dependency lists |
| “ZTNA and VPN agents always coexist cleanly” | Route/DNS/proxy conflicts | Maintain an OS/client coexistence test matrix |
| “Browser-based access delivers absolute DLP” | Data can still be captured or exfiltrated via other channels | Test limits and combine app controls with device governance |
| “SSL inspection works on every TLS app” | Breaks pinning/mTLS/QUIC | Use passthrough or compatible TLS models |
| “ZTNA TLS tunnel replaces app certificate verification” | Connector→backend lacks server identity checks | Enforce upstream TLS and peer identity verification |
| “Trust client-supplied `X-Authenticated-User`” | Identity header spoofing | Strip/overwrite at trusted proxy; enforce backend auth |
| “ZTNA authenticates the network, so API can skip tenant checks” | BOLA/cross-tenant exposure | Enforce object and business authorization |
| “Disabling IdP user instantly kills all SSH sessions” | Revocation misses SLA | Measure active-session termination and app controls |
| “Break-glass on the same IdP is sufficient” | IdP outage blocks recovery itself | Maintain independent, bounded, audited recovery path |
| “ZTNA access logs remove the need for VPN/app logs” | Cannot prove data paths or resource permissions | Correlate IdP, connector, firewall, and app logs |
| “Network firewalls are no longer needed” | East–west and non-ZTNA paths stay exposed | Pair segmentation, IDS/IPS, DNS, and TLS |
| “Migrate site-to-site VPN onto human ZTNA agents” | Workloads lack realistic human identity flows | Use workload identity/mTLS, IPsec, and private routes |
| “Connection failure proves ZTNA denied it” | Misdiagnoses DNS/TLS/route/availability failures | Verify PEP decisions and network/backend evidence |
| “HTTP 200 post-migration proves least privilege” | Tests only the allow path | Execute negative resource, device, and VPN-bypass tests |
| “Rollback means reopening all routes” | Reverts to wide flat access | Use app-specific, time-limited rollback |
| “Zero deny logs mean zero bypass paths” | Telemetry gaps or unmonitored paths | Measure observability coverage and route inventories |
| “MFA once makes infinite sessions safe” | Extended exposure to session theft or role changes | Enforce session TTLs, step-up, and event-driven re-evaluation |
| “Vendor ZTNA HA implies app/connector HA” | Connector pools or DNS remain single points of failure | Test end-to-end HA, failover, and DR drills |

## 29. Review Questions and Design Exercises

### Question 1 – How does ZTNA differ from VPN in unit of authorization?

**Hint:** A VPN typically establishes network connectivity and applies ACLs; ZTNA targets per-app/resource and context-based access. Both still require backend authorization.

### Question 2 – Why cannot a well-segmented VPN automatically be called a flat network?

**Hint:** Effective routes/ACLs, firewalls, posture, and MFA can tightly scope access; compare based on actual effective reachability.

### Question 3 – How do PE, PA, and PEP differ in role?

**Hint:** PE makes decisions, PA orchestrates session setup/teardown, and PEP enforces at the connection path; they do not have to be three separate servers.

### Question 4 – How should a user with passing MFA but a non-compliant device be handled?

**Hint:** Access depends on app risk and posture policy; sensitive applications should deny rather than automatically allowing all.

### Question 5 – When a user is disabled, why might an open SSH/RDP session stay alive?

**Hint:** Session/token TTLs, policy caches, broker data plane state, and backend connections; measure your actual revoke SLA.

### Question 6 – Why does a connector need tight egress firewalls even when users see only one app?

**Hint:** The connector may hold broad subnet routes; user-facing policy does not automatically restrict connector network reachability.

### Question 7 – Why should direct IP reachability or FQDN resolution never serve as proof of access authorization?

**Hint:** DNS and routing only locate and carry packets; TLS/server identity, PEP policy, and application authorization are distinct controls.

### Question 8 – How do you discover that an HTTPS portal still needs SMB/Kerberos during VPN migration?

**Hint:** Inventory client/server dependency flows and end-to-end workflows rather than looking only at the primary web portal.

### Question 9 – Is browser-based ZTNA suitable for all SSH/RDP/UDP/VoIP apps?

**Hint:** No; verify real protocol support or use tested agent/PAM/VDI/VPN alternatives.

### Question 10 – Why might a pilot with 100% success fail to prove ZTNA is actually carrying the traffic?

**Hint:** Legacy VPN routes/DNS may take precedence; you need PEP session evidence alongside connector and VPN path logs.

### Question 11 – If an organization has ZTNA for remote employees while the office LAN remains wide open, is it fully Zero Trust?

**Hint:** No; on-network users could bypass controls; consistent segmentation, identity, and policy are required.

### Question 12 – Does a ZTNA network allow to Orders API let a user read every order?

**Hint:** No. Access token issuer/audience/scope and Orders object/tenant authorization remain mandatory.

### Question 13 – Can device posture and application authorization replace each other?

**Hint:** No. Posture evaluates device health, while application authorization verifies the caller and permitted operations on data.

### Question 14 – Why does an IdP outage require an independent break-glass path?

**Hint:** If recovery itself requires the failing IdP, teams cannot administer infrastructure to restore it; emergency access must stay minimal and audited.

### Question 15 – Does migrating a site-to-site VPN onto human ZTNA agents make sense?

**Hint:** Not necessarily; service-to-service traffic fits workload identity, mTLS/IPsec, or private connectivity depending on the use case.

### Question 16 – Which tests must pass before revoking HR’s VPN route?

**Hint:** Allow for policy-compliant HR users, deny outside group/posture, no direct/backend/VPN bypass, login dependencies, revocation, and rollback.

### Question 17 – Why are ZTNA broker logs insufficient to conclude data was not accessed?

**Hint:** Direct VPN/Internet/LAN paths or weak backend authorization may exist; inspect firewall, app, and DB logs as well.

### Question 18 – Why do browser DLP controls not prevent all information leaks by themselves?

**Hint:** UI restrictions cannot block every copy method, screen capture, or out-of-browser channel; pair them with data policies and device controls.

### Question 19 – When coexisting ZTNA and VPN agents break DNS resolution, where do you start troubleshooting?

**Hint:** `/etc/resolv.conf` or the appropriate OS DNS config, search/split DNS, routing, proxy settings, agent versions, and actual queried FQDNs.

### Question 20 – What defines a “migrated” application from a security standpoint?

**Hint:** Authorized flows work cleanly, unauthorized sources are denied, connectors are tightly scoped, VPN paths are revoked or under time-bound exceptions, and app authorization and telemetry meet acceptance criteria.

### Comprehensive Architecture Design Exercise

A company has **1,200 employees and 150 contractors**, with a VPN currently pushing two routes: **10.20.0.0/16** (on-prem apps/data center) and **10.30.0.0/16** (cloud). Services include:

- **Orders web** and **HR web** over internal HTTPS.
- **ERP thick client** using multiple TCP ports plus auxiliary Kerberos/SMB.
- **PostgreSQL reporting** for BI over TLS.
- **SSH bastion** for the on-call team.
- **Partner support portal** accessed from external devices.
- **Kubernetes workload APIs** and site-to-site backup jobs.

Complete the following:

1. Diagram the **current VPN architecture**, analyzing which subnets/ports each group can reach under effective ACLs rather than inferring from pushed routes alone.
2. Build an **application catalog** listing owner, FQDN, port/protocol, authentication, data sensitivity, and dependencies.
3. Classify **web, TCP, legacy, workload, and privileged/break-glass** groups and explain the suitable ZTNA mode or VPN exception for each.
4. Diagram the target architecture: **IdP → Policy Engine/Administrator → PEP → private connectors → apps**, placing connector pools by trust zone.
5. Define **sales, HR, BI, IT admin, and contractor** policies specifying MFA, posture, role, expiry, and resource.
6. Write **connector→backend firewall** rules constraining ports and targets so no shared connector pool reaches all subnets.
7. Design split DNS/private zones, backend TLS hostname validation, and IPv4/IPv6 checks.
8. Address integrated auth, OIDC redirects, file shares/SMB, and handling the **incompatible ERP** without reopening network-wide VPN access.
9. Plan **pilot/waves/cutover** and specify exactly when VPN access is revoked for migrated apps.
10. Design **JIT/PAM, SSH host authentication, and emergency break-glass** for IdP/ZTNA outages.
11. Design policies for **service-to-service/Kubernetes workloads** separated from human ZTNA.
12. Design log correlation across **IdP, MDM/EDR, PEP, connector, VPN, firewall, DNS, and app/database logs**.
13. Write at least **15 positive/negative test cases**, covering wrong group, missing MFA, posture failure, direct IP, VPN bypass, cross-tenant access, active session revocation, DNS conflict, and connector HA.
14. Establish **security invariants** preserved during rollback alongside exception owner, ticket, and expiry tracking.
15. Define **SLOs/KRIs**: availability, p95 latency, session revoke SLA, count of VPN paths retired, connector overprivilege, and stale contractor grants.
16. Write a runbook for when a ZTNA-migrated app remains reachable via VPN or an IPv6 public backend.

**Acceptance criteria:** an application is reachable only via **approved paths**, non-compliant users/devices are denied, connector privileges do not exceed the app catalog, backends still enforce data permissions, legacy workflows have dedicated designs, and rollback never recreates uncontrolled network-wide access.

## 30. Key Takeaways

- **VPNs protect the connection tunnel; ZTNA targets access based on identity, context, and specific applications.** A well-segmented VPN is not automatically a flat network, and a poorly configured ZTNA setup is not automatically secure.
- **Migration is an access-architecture transformation**, not merely swapping a VPN client for a ZTNA agent or moving a login page.
- **Policy Engine, Policy Administrator, and Policy Enforcement Point** are logical roles; verify where decisions are enforced, for how long, and how sessions are revoked.
- **Inventory users, VPN routes, DNS, applications, ports, protocols, and dependencies** before choosing access modes; legacy apps may require VDI/PAM or segmented VPNs.
- **IdP, phishing-resistant MFA, device posture, group lifecycle, contractor expiry, and access reviews** govern the trustworthiness of ZTNA policy inputs.
- **Connectors are high-privilege assets**; constrain egress to exact backends, protect keys/identities, and design zone-aware HA.
- **DNS/FQDNs, TLS certificate hostnames, client proxy/route precedence, and IPv4/IPv6** are common reasons pilots work while cutovers fail or leak bypasses.
- **ZTNA broker allows do not replace application/API authorization**; token audience/scope and object/tenant rights still require backend enforcement.
- **VPN and ZTNA coexistence must be time-bound and verifiable**; a ZTNA deny bypassed by an old VPN route means least privilege has not been achieved.
- **Site-to-site, machine-to-machine, legacy UDP/SMB, and emergency administration** may continue to require dedicated connectivity with proper segmentation, identity, and audit.
- **Session revocation must be measured**, rather than assuming disabling an IdP user instantly closes all open connections.
- **Roll out app by app in waves** with owner sign-off, positive/negative tests, latency/availability measurements, and tightly scoped rollback.
- **No deny logs or a dashboard reporting 100% login success does not prove security**; correlate PEP, VPN, connector, firewall, DNS, and application logs.
- **The ultimate objective is reducing effective reachability and lateral movement**, protecting identities and data permissions, and maintaining resilience when remote access infrastructure fails.
