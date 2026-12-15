# Application-Level Access Instead of Network-Level Access: Designing Per-Application Zero Trust Network Access

## 1. Problem statement: Does accessing one app require accessing the entire network?

In traditional remote access models, an employee may connect to a **VPN** so the device receives routes to internal IP ranges. Once the tunnel is established, firewalls and ACLs determine which **addresses and ports** the device can reach. While very useful for legacy protocols and systems, **having a network path** does not mean the user needs every reachable destination.

For example, an accounting employee only needs an expense management website. If the VPN grants access to a subnet containing the website, file servers, test databases, and management ports, a malware-infected machine gains a **broader network discovery or attack surface than the business needs**, unless segmentation, host firewalls, and authorization tightly restrict those paths.

**Application-level access** asks a narrower question:

> Which subject, from which device and context, is permitted to access **which specific application or resource**, through which controlled connection session?

In **Zero Trust Network Access (ZTNA)**, an intermediary policy enforcement component (broker, gateway, or proxy depending on deployment) can authenticate the subject, evaluate context, and establish a flow only to the **authorized application**, instead of handing the device a blanket route to the entire private network. This shifts focus from **network location** to **identity, resource, context, and policy enforcement**.

Part of the **Zero Trust Network Access** chapter in the **SECURITY_NETWORK_SECURITY** module, this lesson connects **segmentation, firewalls, VPN, connection authentication, DNS, IDS/IPS, intrusion monitoring, and cloud network security** into a **per-application** access design. ZTNA does not mean discarding all firewalls or treating VPNs as always insecure; it is **a way to organize narrow access, verify before granting, and monitor during use**, aligned with the Zero Trust Architecture model.

### Learning Objectives

After this lesson, you can:

1. Distinguish **network reachability**, **application reachability**, **authentication**, **authorization**, and **session access**.
2. Compare L3/L4 VPNs, reverse proxies/identity-aware proxies, and ZTNA application brokers without oversimplifying into "VPN bad, ZTNA good."
3. Describe **Policy Engine (PE), Policy Administrator (PA), Policy Enforcement Point (PEP)**, and policy signal sources per NIST SP 800-207 thinking.
4. Design access based on **user/workload identity, MFA, device posture, application identity, time, risk level, and task scope**.
5. Explain **clientless browser**, **endpoint agent**, **outbound connector**, and **reverse-proxy gateway** ZTNA paths, plus differences across HTTP, SSH, RDP, and TCP.
6. Protect **direct-to-origin access paths**, distrust unverified proxy headers, session cookies, or tokens, and understand session hijacking and policy bypass risks.
7. Organize per-application migration from broad network access to least privilege, including rollback, logging, allow/deny testing, and IdP/connector outage handling.

## 2. Five conceptual layers that must be separated

| Concept | Question | Example | What it does not guarantee |
| --- | --- | --- | --- |
| **Network reachability** | Can packets route and pass firewalls to an IP/port? | Laptop opens TCP to 10.40.8.20:443 | User has permission to access data |
| **Application reachability** | Is the client forwarded to a specific service? | Proxy forwards only to expense app | Permission to perform every action in app |
| **Authentication** | What identity does the subject present, and how is it verified? | SSO + phishing-resistant MFA | Subject has rights across every tenant |
| **Authorization** | Which actions may the subject perform on which resource? | User may view their team's invoices | Request respects quotas or app is bug-free |
| **Session enforcement** | Under what policy is access maintained or revoked? | Gateway blocks session when account is locked | Old connections drop instantly if gateway never rechecks |

A firewall rule **ALLOW TCP/443** cannot express business logic like **"may view Department A expenses, but may not approve Department B payments."** Conversely, an application with complete authorization still needs network segmentation to limit reachability to unrelated ports or services.

**Permission granularity varies:** one ZTNA product may support only **allow to host:port** after authentication, while another attaches **HTTP path/method**, device checks, and download controls. Never equate every "application-level" policy with **fine-grained object authorization**. Per-record, per-tenant, or business operation permissions usually still must be enforced in the **application/API**.

### 2.1. Two symmetrical architectural mistakes

- **Mistake A:** "Connected to VPN, therefore the user is trusted." Wrong, because VPN tunnel authentication/connectivity does not implicitly grant application and data rights.
- **Mistake B:** "ZTNA proxy deployed, therefore network firewalls and app authorization are unnecessary." Wrong, because direct-to-origin paths, east–west traffic, application vulnerabilities, or misconfigured proxy routes can still exist.

The solution is ensuring **network policy, application access policy, and business authorization** reinforce one another, with explicitly documented enforcement points and test coverage.

## 3. Traditional network-level access

### 3.1. Network-level access model

~~~mermaid
flowchart LR
    USER["Employee / device"] --> VPN["VPN concentrator<br/>Tunnel authentication"]
    VPN --> ROUTE["Routes to internal subnets"]
    ROUTE --> FW["Firewall / ACL"]
    FW --> APP["Expense app :443"]
    FW --> FILE["File server :445"]
    FW --> ADMIN["Admin endpoint :22"]
    FW --> DB["Database :5432"]
~~~

**This diagram illustrates potential connectivity only**; it does not claim VPNs allow all those ports by default. A properly deployed VPN can use **per-user ACLs, microsegmentation, posture checks, MFA, and host firewalls** to narrow access nearly to application scope.

What matters is examining **which targets the device can route to after tunnel authentication**, and where **per-application authorization** happens.

### 3.2. Limitations that can arise

1. **Network location becomes too strong a trust signal:** once inside a private network, clients may have more paths than actually needed.
2. **Flat or coarse-grained segmentation:** access to a CIDR/subnet does not reflect individual applications or roles.
3. **Service discovery:** a malware-infected device can probe reachable hosts/ports.
4. **Long-lived connections and changing privileges:** identity or device state changes while the VPN tunnel stays open, depending on how tunnels and gateways re-evaluate.
5. **Third-party access:** extending VPNs to partners can yield complex, hard-to-observe routes/ACLs.
6. **Assets outside the same network:** multi-cloud/SaaS/hybrid environments make managing routes, split tunneling, and IP ranges increasingly difficult.

**However, do not blame every risk on VPNs.** Broad access usually stems from policy and topology. For apps unable to traverse proxies, network-level connections **tightened by host/port/identity** remain a reasonable choice.

### 3.3. VPNs still have a place

VPNs may still be needed for:

- Specialized protocols incompatible with the chosen ZTNA gateway/proxy.
- Infrastructure management over network management protocols with additional controls.
- **Site-to-site** links or cloud/on-prem connectivity at the infrastructure layer.
- Legacy workloads relying on discovery/broadcast/complex port ranges when apps cannot yet be decoupled.
- Certain emergency recovery or infrastructure management needs in constrained environments.

A Zero Trust strategy can **retain VPNs for specific needs** while moving suitable apps to application-level access. The goal is **least privilege and visibility**, not necessarily replacing every tunnel with a single product.

## 4. What does application-level access actually change?

### 4.1. Approved-application-only model

~~~mermaid
flowchart LR
    U["User + device"] --> PEP["ZTNA enforcement gateway<br/>Evaluate session/connection"]
    IDP["Identity provider + MFA"] -. "Identity assurance" .-> PDP["Policy decision"]
    DEV["Device posture / MDM / EDR"] -. "Device signals" .-> PDP
    CTX["App, permissions, context, risk"] -. "Policy inputs" .-> PDP
    PDP -. "Permit / deny / conditions" .-> PEP
    PEP -->|"Authorized sessions only"| A["Private expense application"]
    PEP -. "No route granted" .-> B["Other private workloads"]
    PEP -. "Access telemetry" .-> LOG["Audit / SOC"]
~~~

The user requests **expense.app.example**. The broker/gateway verifies session/identity and policy; if permitted, it creates a path only to the **expense application**, while the device needs no route to file servers, DBs, or the entire subnet hosting the app.

**Not every ZTNA proxies every HTTP request.** Some products establish authorized application TCP sessions, some operate at the endpoint/network layer for per-destination access, and some embed reverse proxies at ingress. The minimum requirement is **narrowing broad network access down to permitted resources** and enforcing decisions by identity/context rather than merely "being on the internal network."

### 4.2. Per-application access has multiple granularity levels

| Grant level | What is allowed | Example | Controls still needed |
| --- | --- | --- | --- |
| **App/host** | Access one hostname/service | expense.app.example | Per-user/resource authorization inside app |
| **App + port/protocol** | Only TCP/443 or RDP to one server | RDP to approved jump host | Strong auth, session logging |
| **App + HTTP route/method** | GET /reports but not POST /admin | Identity-aware L7 proxy | Does not replace object/tenant checks in app |
| **App + identity posture** | Finance group users from managed devices only | SSO/MFA + MDM attestation | Defenses against session/token theft and compromised devices |
| **App + session conditions** | Access during working hours only | Time-bounded privileged access | Revocation and backend permission checks |
| **Object/business authorization** | Only Tenant A's invoices | App RBAC/ABAC/BOLA prevention | Must be enforced at backend/data layer |

**ZTNA typically controls conditions for reaching an app**, while the app/API decides granular permissions inside. A PEP with good L7 policies reduces risk, yet **putting route policies in a proxy alone does not prove the backend is immune to BOLA/IDOR**.

### 4.3. Does "hiding" an app make it safe?

A private application without a public direct listener reduces attack surface. Yet **having no public DNS** or using hard-to-guess addresses is not authentication; users/attackers can discover IPs/hostnames through many sources or leaks.

Security value comes from **having no unauthorized network path** to the origin, **authenticating identity**, and **enforcing policy before session creation**. "Dark applications" are merely a reduced-discoverability effect when a real boundary exists—not a replacement for authorization.

## 5. Zero Trust per NIST SP 800-207

### 5.1. Foundational principles

Zero Trust Architecture focuses on **protecting resources** and minimizing trust inferred solely from network location. Common principles:

- **All data sources and services are treated as resources** to protect.
- **All communications are secured** appropriately regardless of network location.
- **Access to individual resources is granted per session/condition** with least privilege.
- Decisions rely on **dynamic policy** built from identity, subject/asset state, resource, and context.
- Monitor asset state, accumulate **telemetry**, and continuously evaluate and improve policy.
- Authentication and authorization are performed before resource access is granted.

Zero Trust **does not mean emotional blanket distrust** or "forcing MFA on every HTTP request." It requires evidence-based decisions, narrow scope, and policy-driven re-evaluation.

### 5.2. Roles of PE, PA, and PEP

~~~mermaid
flowchart TB
    SUBJECT["Subject<br/>User / device / workload"] --> PEP["Policy Enforcement Point<br/>Gateway / proxy / agent"]
    PEP <--> RESOURCE["Enterprise resource<br/>Protected application"]
    PEP -. "Access request + context" .-> PE["Policy Engine<br/>Makes decision"]
    PE --> PA["Policy Administrator<br/>Opens/closes control path"]
    PA -. "Session instructions" .-> PEP
    IDP["Identity + MFA"] -.-> PE
    CDM["Device security + inventory"] -.-> PE
    THREAT["Threat / activity / policy inputs"] -.-> PE
    PEP -. "Access logs" .-> AUDIT["Audit / SIEM"]
~~~

In NIST's conceptual model:

- **Policy Engine (PE):** evaluates requests and relevant inputs to emit **grant/deny/revoke** decisions per policy.
- **Policy Administrator (PA):** executes actions to establish, configure, or terminate control paths/sessions per PE decisions.
- **Policy Enforcement Point (PEP):** permits, monitors, or terminates connections between subject and enterprise resource.

These are **logical roles**, not necessarily three separate servers. One product may combine PE/PA in a cloud control plane while deploying PEPs on endpoints, at the edge, at ingress, or on connectors. Distinguish the decision-making **control plane** from the traffic-enforcing **data plane**.

### 5.3. Where does the PEP sit?

| Placement | Advantages | What must be verified |
| --- | --- | --- |
| **Cloud-edge identity-aware proxy** | No need to open laptop routes into subnets | Backend not reachable directly; TLS, headers, sessions |
| **Endpoint agent + access fabric** | Can support private TCP applications | Agent integrity, route scope, split tunnels, bypasses |
| **Application ingress/gateway** | Binds permissions by host/path/service | Direct-to-origin and L7 parsing/HTTP bypasses |
| **Service-side connector** | Outbound connection from private network | Connector identity, segmentation, permissions to upstreams |
| **Service mesh/workload PEP** | Workload-to-workload mTLS and authorization | Pods/paths outside mesh; application authz |
| **Host/process-level gateway** | Restricts a single process or endpoint | Coverage when agent stops/process changes, OS privileges |

**Supported capabilities vary across products and versions.** Never choose PEP placement from marketing slogans; choose by **protocol, threat model, origin protection capability, and deny-test evidence**.

## 6. Deployment models for application-level ZTNA

### 6.1. Reverse proxy for web applications

For internal websites, one pattern is **HTTPS client → identity-aware proxy → private web application**. The gateway receives requests, authenticates the user via IdP/SSO, evaluates policy, and opens a connection to the backend.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant G as ZTNA web gateway / PEP
    participant I as IdP + MFA
    participant D as Policy decision
    participant A as Private app
    U->>G: GET https://expense.app.example/
    G->>I: Redirect / authorization flow
    I-->>U: Login + MFA (if needed)
    U->>G: Redirect/callback per protocol
    G->>I: Verify session / token appropriately
    G->>D: User + device + app + context
    D-->>G: Permit session / conditions
    G->>A: Proxy request over protected connection
    A-->>G: App response
    G-->>U: Response and session controls
~~~

This diagram is a **simplified logical flow**, not a substitute for concrete OpenID Connect/OAuth/SAML implementation specifications. In real systems, authorization codes, PKCE, state, nonce, redirect URIs, cookies, and token validation must follow exact profiles. Browsers usually **do not send ID tokens directly to every backend**; gateway/backend architecture dictates how verified identity is passed.

**Advantages:** users can access web apps through a browser without receiving internal routes. **Limitations:** WebSockets, HTTP/2, streaming, file uploads/downloads, SPA/API calls, CORS, redirects/cookie domains, HTTP/3, and long-lived sessions must be tested against the actual gateway.

### 6.2. Outbound connector from private networks

Another pattern places a **connector** inside the VPC/VNet/on-prem network. The connector initiates an **authenticated outbound connection** to the access fabric. The gateway forwards approved sessions through the connector to the exact app.

~~~mermaid
flowchart LR
    USER["User + client"] --> EDGE["ZTNA cloud access edge"]
    PE["Policy decision + IdP/device context"] -. "Authorize" .-> EDGE
    EDGE <-->|"Control / data path per design"| CONN["Private connector<br/>Outbound authenticated connection"]
    CONN -->|"Allow only app target"| APP["Expense app 10.20.1.15:443"]
    CONN -. "No general route granted" .-> OTHER["DB / file server / admin hosts"]
    FW["Private network policy"] -. "Restrict source/ports" .-> CONN
~~~

**Not opening inbound ports from the Internet to the origin** is a potential benefit of outbound connectors, yet you must still verify real firewalls, potential connector abuse, connector–edge authentication, and internal routing.

If the connector can reach the entire `10.20.0.0/16` subnet even though policy names only one app, verify that the **broker truly prevents users from picking arbitrary target addresses/ports**. Defense in depth should restrict **connector egress to the exact backend**; a compromised connector should not implicitly be able to scan the entire VPC.

### 6.3. Agent-based access for TCP/SSH/RDP

An **endpoint agent** can coordinate with a broker to open connections only to **a single destination application or host:port**. For example, an engineer gets permission to SSH to a maintenance host for 30 minutes without reaching other hosts or ports in the same subnet.

Implementation approaches vary:

- The client creates an **app- or destination-scoped tunnel** through the access fabric.
- A gateway provides an **SSH/RDP proxy or bastion** with session controls.
- The device routes **authorized FQDNs/IPs/ports** through the agent without receiving a full-network route.
- Some systems deliver browser-based remote desktop/terminal access via a proxy.

**Note:** Agent-based products may still install OS routes or use layer-3 tunnels for a narrow address set. Do not call it **HTTP-level authorization** if the tool only restricts **TCP host:port**.

### 6.4. Identity-aware application ingress

In cloud/Kubernetes, an L7 ingress/API gateway can authenticate users/tokens and enforce policy before routing to **one service**. Well-suited for internal applications, B2B APIs, or admin UIs. However:

- Block **direct access to Services/Pods/NodePorts/alternate LBs** bypassing ingress.
- Identity headers must originate from a verified source.
- The backend still enforces **authorization by user, tenant, and resource**.
- NetworkPolicy/SG/firewalls must block traffic from sources other than the gateway.

### 6.5. Clientless does not mean every protocol

**Clientless web ZTNA** is usually convenient for browser-native applications. For SSH, RDP, databases, thick-client apps, UDP, or discovery protocols, some products require **native client agents, specialized gateways, or protocol-capable connectors**. Do not select a platform solely on the slogan "all apps without VPN" without verifying the **actual protocol list and secondary flows**.

## 7. Distinguishing identity-aware proxies, ZTNA, and API gateways

| Solution | Commonly provides | Does not inherently provide |
| --- | --- | --- |
| **Identity-aware reverse proxy** | SSO, website access policies before origin | Per-record permissions, support for all TCP/UDP |
| **ZTNA access broker** | Connects user/device to private app per policy | Full PAM, EDR, DLP, or app authorization |
| **API gateway** | Token verification, routing, rate limiting, API policies | Protection against direct-to-origin if network is open |
| **PAM / privileged session gateway** | Short-lived admin access, session recording/approval per product | Coverage for all web apps |
| **Service mesh** | mTLS/authorization among enrolled workloads | End-user SSO and non-mesh traffic |
| **VPN** | Controlled private network tunnels/routes | Per-application business authorization |
| **SASE/SSE platform** | May combine ZTNA, SWG, CASB, DLP per service | Guaranteed inclusion of every feature in every tier/plan |

**Terms overlap:** a single platform can be both an identity-aware proxy and a ZTNA PEP; an API gateway can act as an application PEP. Designs should specify **concrete controls, enforcement locations, and test cases**, not just product labels.

## 8. User identity and strong authentication

### 8.1. Where should user identity come from?

For workforce ZTNA, the identity source is typically an organization-managed **Identity Provider (IdP)** via OIDC/OAuth/SAML or equivalent. The PEP must rely on **verified authentication outcomes**, never trusting client-supplied HTTP headers.

Inputs that can factor into decisions:

- Stable user identifier and account status (active/disabled).
- Groups/roles/departments or entitlements from a governed source.
- Authentication method/assurance, whether MFA was completed.
- Session age, sign-in risk, and threat signals per policy.
- Relationship to application, project, tenant, and grant expiration.

**Email, display name, and IP address are not strong enough identifiers.** Emails can change, IPs can be NAT-shared, and groups/roles must be source-verified and updated across the lifecycle.

### 8.2. MFA and phishing resistance

MFA reduces risk when passwords leak, though assurance levels vary. **Phishing-resistant MFA** such as properly configured WebAuthn/FIDO2 binds authentication to the appropriate origin/scope, reducing phishing risk compared to manually typed OTPs.

For sensitive applications, require:

1. User belongs to an authorized group.
2. Authentication meets a defined assurance level.
3. Login session is active with no compromise signals.
4. Device satisfies baseline policy.
5. Access covers only the needed app and duration.

**MFA does not replace authorization.** An account passing MFA may still be barred from payroll, or permitted only to read rather than approve payments.

### 8.3. Avoid mis-trusting tokens

For JWTs used as **access tokens**, verify signature and accepted algorithms, issuer, audience, validity window, token type, relevant claims/bindings, and revocation state by design. **Base64-decoding the payload to read `sub` is not verification.**

An **ID token** in OpenID Connect confirms the authentication event to the **intended client**; it is not implicitly an API access token accepted by every resource server. Never accept a token simply because it contains a user ID and valid signature if its audience or purpose is wrong.

### 8.4. Token forwarding and trust boundaries

A gateway can **authorize app access** and then pass identity context to the backend using:

- A token with an audience specific to the backend, fully validated.
- Internal headers **overwritten by the gateway**, protected by mTLS/private network and blocked from the Internet.
- A signed assertion or identity propagation mechanism per profile.
- A separate backend session established from verified conditions.

Prevent **confused deputy**: the backend must never trust a header like `X-Authenticated-User: admin` if any client can call the backend directly and set it. Ingress must **strip/overwrite**, the backend trusts only authenticated sources, and **direct-to-origin is blocked**.

## 9. Device posture: supporting signal, not absolute trust

### 9.1. What can posture include?

| Signal | Example | Limitations |
| --- | --- | --- |
| **Device enrollment** | Present in MDM/UEM | Managed devices can still be compromised |
| **OS / patch level** | Version updated per baseline | Patching does not prove absence of malware |
| **EDR/AV health** | Agent reporting healthy | Telemetry can lag or be tampered with |
| **Disk encryption** | Full-disk encryption enabled | Does not protect open sessions automatically |
| **Device certificate / key binding** | Proves a registered key | Key protection and device lifecycle still matter |
| **Firewall/screen lock status** | Endpoint configured per policy | Does not ensure apps lack vulnerabilities |
| **Device risk score** | Aggregated signal from security platform | Depends on reliability, explainability, and timing |
| **Endpoint agent health** | Agent running and reporting properly | Missing privileges or lost connectivity create blind spots |

**Posture data must come from controlled sources** with appropriate verification. Never treat a User-Agent string, self-reported client-side JavaScript, or an `X-Device-Compliant: true` header as proof of compliance.

### 9.2. "Point-in-time" vs. "continuous" posture

Suppose a user is allowed at 09:00 when EDR is healthy, but at 09:15 EDR detects malware. If the PEP checks posture **once at login** and grants an 8-hour session, this change may not cut the session immediately.

Designs must specify:

- Posture refresh frequency and **acceptable latency**.
- Risk event triggers for **reauthorization/revocation**.
- Behavior when device compliance signals are lost.
- Whether open connections are **terminated, left until expiry, or only new connections blocked**.
- Exception rules for BYOD, contractors, and constrained devices.

**"Continuous verification" is an architectural goal**, not a guarantee that every packet is re-checked in real time. Test actual **revocation latency** on real protocols and gateways.

### 9.3. Managed, BYOD, and unmanaged devices

| Device | Potentially suitable policy | Notes |
| --- | --- | --- |
| **Managed employee laptop** | SSO/MFA + enrollment + patch/EDR posture | Does not mean full trust |
| **BYOD** | Low-sensitivity web apps only, short sessions, upload/download controls if supported | Avoid excessive personal telemetry collection |
| **Vendor workstation** | Single-app rights, contract/expiry, strong MFA | Partners must not get full-subnet routes |
| **Privileged admin device** | Stronger device trust, JIT approval, PAM | Control sessions/commands and out-of-band recovery |
| **Headless workload** | Workload identity/certs/short-lived tokens instead of user MFA | Lifecycle, identity binding, and mTLS |

**Never apply one policy to every person and device.** Unmanaged devices can be restricted or denied sensitive data while still permitted to access public support portals if required by business.

## 10. Application policies: Identity × resource × context

### 10.1. Policy tuple

An application access decision can be modeled as:

~~~text
Subject:
  authenticated_user_id
  groups, role, entitlements

Device:
  device_id, management_state, posture_timestamp

Resource:
  application_id, hostname, protocol, port, sensitivity

Context:
  time, session_age, risk, network signals

Action:
  connect / read route / start privileged session

Decision:
  PERMIT / DENY / REQUIRE_STEP_UP / REVOKE
~~~

These fields are a **pedagogical model**, not a formal NIST or vendor schema. Choosing the right signals matters: **network location** can be *one risk input* but **should never by itself prove the user is authorized**.

### 10.2. RBAC, ABAC, and relationship-based controls

- **RBAC:** grants permissions by role, e.g., FinanceReader → expense-app.
- **ABAC:** evaluates subject/device/resource/context attributes; e.g., managed device + active contract + app sensitivity.
- **Relationship-based policy:** subject gains access via owner/project/tenant relationship (often requiring application-level object authorization).
- **Time-bound/JIT entitlements:** elevated permissions limited by duration and approval per policy.

These can be combined. A user in FinanceReader can still be denied if their device fails posture; an admin may require **step-up MFA** before opening a privileged session.

### 10.3. Sample policies for three applications

| App | Who is allowed? | Conditions | True scope |
| --- | --- | --- | --- |
| **expense-web** | Active Finance employees | SSO + MFA, compliant device | HTTPS app; backend still enforces data rights |
| **support-portal** | Sponsor-approved contractor for 30 days | MFA, session age, support-vendor group | Portal only; no DB routes |
| **admin-ssh** | Approved operations admins | Managed device + phishing-resistant MFA + JIT | SSH to one hostname/server per session |

Any thresholds like **30 days** are examples only. Production policies need owners, entitlement expirations, revocation methods, exceptions, and test cases.

### 10.4. Policy-as-code as intent

**Simulated example, not a runnable config for any ZTNA vendor**:

~~~yaml
policy_id: expense-web-access-v1
resource:
  app_id: expense-web
  hostname: expense.app.example
  protocol: HTTPS
  port: 443
subjects:
  must_be_authenticated: true
  group_any_of:
    - finance-readers
    - finance-admins
device:
  require_managed: true
  require_compliant: true
authentication:
  require_mfa: true
session:
  max_age_minutes: 60
  reevaluate_on_risk_event: true
decision_on_unknown_device_state: DENY
default_action: DENY
~~~

Real systems express these rules in UI, JSON, CEL, Rego, YAML, or vendor APIs. **This policy means something only if the PEP actually receives and enforces those conditions.** Committing configs to Git or a console does not prove clients cannot go around to the origin.

### 10.5. At what levels must deny-by-default apply?

**Deny by default** spans multiple layers:

1. **Unauthenticated:** do not establish sessions to private applications.
2. **Authenticated yet lacking entitlement:** deny ungranted applications.
3. **Granted the application:** permit only matching routes/ports/protocols, never entire subnets.
4. **At the backend:** the app continues checking role, tenant, object, CSRF, and business rules.
5. **Network:** the backend rejects traffic from sources other than PEPs/gateways or authorized workloads.

If a system denies only at layer 1 while the backend exposes another public listener, **access containment fails** even if the dashboard displays ZTNA policy = DENY.

## 11. Protecting the origin: mandatory condition for meaningful ZTNA

### 11.1. Bypass model

~~~mermaid
flowchart LR
    U["Internet client"] --> PEP["ZTNA access gateway"]
    PEP --> APP["Private application / origin"]
    U -. "Direct public IP / alternate DNS / IPv6" .-> APP
    FW["Origin network segmentation"] -. "Block bypass path" .-> APP
    AUTH["App authn/authz"] -. "Verify authorized identity" .-> APP
~~~

An application can be published under a ZTNA hostname while the **origin remains reachable** via a public IP, old DNS, legacy load balancer, Kubernetes NodePort, or management port. Requests can then skip the broker, MFA/device checks, and PEP audits.

**A passing deny test through the gateway does not prove the origin is secure.** Inventory **every ingress path** and run negative tests from unauthorized sources.

### 11.2. Origin lockdown measures

| Measure | Goal | Limitations/notes |
| --- | --- | --- |
| **Private IP/no public route** | Unreachable directly from Internet | Peering/VPN/hybrid routes may still exist |
| **Security group/NSG/firewall** | Allow only PEP/connector or permitted workloads to app port | Requires accurate source identity/ranges, full IPv4/IPv6 |
| **Outbound-only connector** | Eliminates inbound listener from public edge into VPC | Connector can become an internal pivot if over-privileged |
| **Mutual TLS to origin** | Origin verifies gateway/connector identity | Cert trust/rotation/revocation must be correct |
| **Signed identity assertion / trusted header** | Propagate verified user context | Never trust client-supplied headers; protect channel and audience |
| **Ingress allowlist & host validation** | Accept only valid routes | Host header alone does not prove source |
| **Kubernetes NetworkPolicy / workload segmentation** | Restrict non-gateway pod-to-service paths | Requires CNI support; watch hostNetwork/alternate paths |

For CDN/ZTNA edges with changing IP ranges, **never hard-code stale ranges and forget to update them**. Solutions may use private connectivity, service identities, or controlled allowlist APIs; choose by product and threat model.

### 11.3. Attackers can forge proxy identity headers

Example of an **untrusted** request if sent directly to the backend:

~~~http
GET /admin HTTP/1.1
Host: expense.app.example
X-Authenticated-User: finance-admin
X-Device-Trusted: true
X-Forwarded-For: 198.51.100.21
~~~

**These headers prove neither identity nor posture.** Any client can fabricate those values. The backend must trust only context created by a **verified gateway/IdP**, over an authenticated channel with appropriate protections; ingress must strip/overwrite client-supplied headers.

**X-Forwarded-For** can help record client IPs when the trusted proxy chain is properly designed, yet **IP is not user identity**. Never blindly take "the first IP in XFF" as the real client.

### 11.4. DNS is not a security boundary

An architecture may use **split-horizon DNS**, private DNS zones, and ZTNA-specific FQDNs to steer clients. DNS aids discovery and routing, but:

- Omitting A/AAAA records **does not block connections** if the IP and route still exist.
- DNS queries can use other resolvers or caches.
- An app may have alternate hostnames, public IPs, or unblocked IPv6 paths.
- Service-to-service traffic can target Pod IPs/private IPs directly instead of hostnames.

Enforce **origin network restrictions** and application authorization. **DNSSEC** helps authenticate DNS responses within a proper trust chain, but does not replace PEP or TLS hostname validation.

### 11.5. Enforcement across multiple hops

When the path is **client → ZTNA edge → cloud LB → ingress controller → app**, document clearly:

- Which hop authenticates the user/device?
- Which hop verifies entitlements and session lifetime?
- Which hop checks HTTP host/path/method?
- Which hop creates identity headers/assertions?
- Which hop blocks direct IP/request bypasses?
- Which hop performs TLS termination and backend certificate validation?
- Which hop logs 401/403/429/502, or are logs missing?

**A path with multiple proxies does not mean multiple layers of authentication.** If every proxy trusts incoming Internet headers, they simply repeat the same mistake.

## 12. Session security, cookies, and access revocation

### 12.1. Access has a lifecycle

An application access session typically includes:

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Authenticating: Request protected app
    Authenticating --> Denied: Auth / policy fails
    Authenticating --> Authorized: Verify identity and policy
    Authorized --> Active: Establish scoped connection
    Active --> Reevaluate: Posture/risk/time/role change
    Reevaluate --> Active: Still permitted
    Reevaluate --> Revoked: Policy denies or revokes
    Active --> Expired: Session timeout
    Active --> Ended: Sign out / disconnect
    Denied --> [*]
    Revoked --> [*]
    Expired --> [*]
    Ended --> [*]
~~~

This is a **logical state model**; not every product implements all states or event-driven revocation. Measure **the time from when policy/user risk changes until new sessions and active sessions are denied**.

### 12.2. Session tokens differ from access tokens

- **Gateway session cookie:** may represent the SSO/authentication session at the ZTNA proxy.
- **OAuth access token:** token sent by a client to a resource server per audience/scope.
- **OIDC ID token:** confirms authentication details to the intended client.
- **Application session cookie:** separate session created by the backend.
- **Device certificate:** binds a device or workload in an mTLS mechanism.

Never swap these artifacts merely because they all "prove login." They have **different audiences, lifetimes, issuers, revocation semantics, and purposes**.

### 12.3. Cookie and redirect security

If the PEP uses browser cookies:

- Set **Secure, HttpOnly, SameSite** appropriately for the app/SSO flow.
- Restrict **Domain/Path** so cookies do not leak to untrusted subdomains.
- Protect against **CSRF**, session fixation, open redirects, and login CSRF per flow.
- Validate state/nonce/PKCE/redirect URI per login protocol.
- Never place secret tokens in URL query strings or default logs.
- Verify session expiry/logout, especially across iframes, SPAs, and multiple domains.

**SameSite does not replace CSRF protection** in all cases. A strong ZTNA session cookie can still be abused if the app suffers XSS, cookie leakage, or misconfigured cross-origin flows.

### 12.4. Lost devices and locked accounts

Scenario: a laptop is stolen while a ZTNA session is open. The runbook must answer:

1. Where is the user/device identity locked or disabled?
2. Is the gateway session revoked immediately, or does it wait for TTL?
3. Are **open TCP/SSH/RDP sessions** terminated?
4. Does the backend app hold separate unrevoked sessions/tokens?
5. Does the same user have a second valid device that should stay active?
6. Are logs sufficient to identify which apps were accessed before revocation?

**Logging out of the IdP may not immediately cut every application-side session.** Understand session propagation, back-channel logout if supported, and each PEP/app's revocation capabilities.

### 12.5. Idle timeout, absolute lifetime, and step-up

| Mechanism | Goal | Notes |
| --- | --- | --- |
| **Idle timeout** | Bound inactive sessions | WebSocket/gRPC keepalives can affect idle definitions |
| **Absolute session lifetime** | Bound session age even when active | Does not replace risk-triggered revocation |
| **Step-up MFA** | Raise assurance before sensitive actions | Must bind to the right action/session |
| **JIT access** | Grant privilege only when needed, auto-expire | Requires synchronized approval/expiration |
| **Risk-based revocation** | Terminate when account/device shows dangerous signals | Signal delay, false positives, open connections |

Timeout values must reflect data classification and application risk. **An 8-hour admin session** and **an 8-hour public-info reading session** do not carry the same consequences.

## 13. TLS, mTLS, and endpoint authentication

### 13.1. Two encryption hops when using a proxy

~~~mermaid
flowchart LR
    C["Browser / agent"] -->|"TLS #1<br/>verify app hostname"| G["ZTNA gateway"]
    G -->|"TLS #2<br/>verify origin identity"| A["Private application"]
    CA["PKI/Trust policy"] -. "Trust + rotation" .-> G
    CA -. "Trust + rotation" .-> A
~~~

If the ZTNA proxy terminates browser TLS and forwards **plaintext HTTP** to the backend, do not describe the data as encrypted **across both hops**. If the gateway connects to an HTTPS backend yet **skips SAN/hostname/trust-chain verification**, the channel may be encrypted while **backend identity is unverified**.

### 13.2. mTLS for connectors/backends

An **mTLS** connection between connector/gateway and origin proves both endpoints' identities when PKI and certificate validation are right. Manage:

- CA trust, certificate issuance policies, and SAN/identity mapping.
- Private key storage, rotation, expiry, and revocation semantics.
- Authorizing **which connector may reach which app**, not merely trusting any cert signed by one CA.
- Fail-closed behavior on invalid certificates.
- Monitoring handshake failures and certificate expirations.

**mTLS authenticates the workload/connector**, not whether the end user is permitted to read a specific record. End-user identity propagation and backend authorization remain required.

### 13.3. TLS passthrough or termination?

| Mode | Advantages | Trade-offs |
| --- | --- | --- |
| **TLS terminated at gateway** | Can apply SSO/L7 policies, HTTP routing, status logs | Gateway sees payload; must protect logs/secrets and backend hop |
| **TLS re-encrypted to app** | Protects both hops while keeping L7 at gateway | Requires backend certificate validation |
| **TLS passthrough** | Backend holds keys/decrypts | Gateway cannot inspect HTTP paths/bodies; enforcement is coarser |

Never assume a gateway can perform **full HTTP request inspection** when traffic passes through un-terminated. Choose PEP placement matching the desired **policy granularity**.

## 14. Accessing non-HTTP applications: SSH, RDP, databases

### 14.1. SSH by host, principal, and time

An SSH access model may require:

~~~text
Subject:
  admin-user-17, active, privileged entitlement
Device:
  managed + compliant
Target:
  jump-host-01.internal.example TCP/22
Conditions:
  JIT approval, MFA, 30-minute window
Decision:
  Allow SSH session through approved gateway
Denied:
  Other hosts, DB ports, arbitrary subnet routes
~~~

Network scope shrinks to one `target:22`, yet the SSH server must still check **host identity, user public-key/certificate, OS account permissions, sudo authorization**, and log admin actions per policy. ZTNA is **a layer before SSH**, not a replacement for SSH host key validation.

### 14.2. RDP and remote desktop

Remote desktop may require a specialized gateway supporting **RDP TCP/UDP, clipboard, file redirection, audio/video, and session controls**. A web-only ZTNA proxy does not automatically provide full support.

A policy can grant access to **one managed desktop** rather than an entire Windows subnet. Inside that desktop, however, OS authentication, local privileges, disk redirection, and lateral access to other systems still need controls to prevent **pivoting**.

### 14.3. Database clients

Database clients may connect via TCP to a dedicated endpoint. ZTNA can restrict **who can open a connection to the DB proxy/host**, but:

- The DB still needs **DB authentication and RBAC** on schemas/tables/rows.
- TLS DB server certificates should be verified.
- Query timeouts, connection pools, quotas, and audits are still needed.
- Allowing TCP/5432 does not mean the user may read every table.
- Shared service accounts can obscure user attribution without identity propagation.

### 14.4. Legacy applications with multiple ports or discovery

Legacy apps may use dynamic port ranges, broadcast/multicast, callbacks, or peer-to-peer connections. If a product does not fully support them, never configure "application = whole CIDR" and still call it least privilege.

Analyze the dependency map, and choose a **protocol-aware proxy** or segmented VPN/VLAN with narrow ACLs until decoupling is possible, alongside a long-term scope-reduction plan.

### 14.5. Long-lived sessions and streams

WebSockets, HTTP/2 streams, gRPC, SSH, and RDP can keep connections alive long after grant time. Questions to test:

- When a user is revoked, are **existing connections** closed?
- When device posture changes, does the PEP block **new streams** on the same connection?
- When a connector loses connectivity, do sessions fail closed or silently reconnect?
- Are timeouts/keepalives and drain behaviors well-defined?
- Can the app open secondary connections bypassing the gateway?

A test checking only that **new logins are denied** does not prove active sessions were revoked.

## 15. Workload-to-workload: Application access is not only for employees

### 15.1. Service identity instead of network addresses

In microservices/Kubernetes/multi-cloud, two services sharing a VPC should not implicitly trust each other. A policy can specify:

~~~text
Principal:
  service identity = orders-api in production

Destination:
  inventory-api, operation read-stock

Conditions:
  valid workload certificate
  authorized identity and environment

Denied:
  write-stock, admin operations, unrelated services
~~~

This is far more specific than **allow subnet 10.40.0.0/16 → TCP/443**. Workload identity can use **mTLS, SPIFFE/SPIRE per deployment, cloud workload identity, or verified service account tokens**. Never assume all Kubernetes service accounts automatically carry SPIFFE identities or mesh authorization.

### 15.2. Mesh policy and application API authorization

A service mesh can check peer workload identity and permit **orders → inventory**, yet if all GET/POST requests to inventory are allowed, an application authorization flaw can still leak tenant data.

Layers:

1. **CNI NetworkPolicy:** which workload can open connections to IP/port.
2. **mTLS/workload PEP:** which peer identity may use the service.
3. **L7 gateway/mesh:** which methods/paths/routes are permitted if supported.
4. **Application authorization:** which orders/customers/tenants may access which data.

Do not count four layers as four user authentications if all check only the same condition; each layer must have **distinct responsibilities and evidence**.

### 15.3. Workload identity needs a lifecycle

When a Pod restarts, certificates/keys/tokens must be reissued or rotated properly. Never embed long-lived API keys in container images or maintain a single shared DB account across all deployments without auditing.

Typical requirements:

- Identity issuance only from a trusted control plane and matching namespace/service account.
- Certificate/JWT **audience, issuer, TTL, and scope** per service.
- Restricted key/secret reading; protect node/container runtimes.
- Revocation/rotation and denial when identities become invalid.
- Observe connections by **workload identity + timestamp + environment**, not Pod IP alone.

### 15.4. Third-party B2B/API access

A partner can access a specific API using **OAuth client credentials, mTLS-bound client identity, or API credentials** per contract. Access decisions must include:

- Verified partner/client identity.
- API product, scope, tenant, and permitted operations.
- Contract duration or entitlement expiry.
- Rate limits/quotas/cost budgets and over-limit behavior (e.g., HTTP 429).
- Logs and revocation mechanisms when contracts end.

ZTNA can protect the network entrypoint, yet **API authorization, token audience, and tenant isolation** must still be checked in the gateway and backend. Never blindly trust a self-asserted `client_id` or tenant header sent by a partner.

## 16. Threat modeling: paths bypassing the application boundary

### 16.1. Assets and threat actors

**Assets to protect:** internal applications, backend APIs, admin endpoints, databases, connector credentials, user sessions, gateway policies, IdP, device posture signals, and audit logs.

**Actors/risks:** phished accounts, stolen browser/session tokens, compromised endpoints, expired contractors retaining access, compromised connectors, over-privileged employees, application authorization flaws, out-of-process IAM policy changes, or direct-origin bypasses.

### 16.2. Scenario matrix

| Scenario | Why does it still happen with ZTNA? | Defenses |
| --- | --- | --- |
| **Direct-origin bypass** | Public IP/NodePort/legacy hostname still open | Private origin, SG/NSG/NetworkPolicy, gateway-only mTLS |
| **Header spoofing** | Backend trusts self-asserted X-User-ID/X-Device-Trusted | Strip/overwrite, signed context, mTLS, app validation |
| **Stolen session cookie** | User authenticated before token/cookie leaked | Cookie hardening, session binding if supported, short TTL, anomaly/revoke |
| **Compromised managed device** | Healthy posture does not prove OS is clean | EDR response, least privilege, session controls, behavioral monitoring |
| **Over-broad app policy** | Overly broad groups/roles or wildcard routes | Least privilege, policy-as-code, negative testing |
| **Stale entitlement** | Contractor left yet groups/rights not revoked | JML lifecycle, expiry, periodic access reviews |
| **IdP misconfiguration** | Wrong-audience/issuer tokens still accepted | Validate protocol/token, issuer pinning, secure redirects |
| **Connector pivot** | Connector has routes to entire private subnet | Egress allowlists, connector isolation, workload IAM |
| **PEP bypass via alternate ingress** | App has two LB/ingress paths | Inventory, consistent enforcement, network deny |
| **Role/group escalation** | Identity store group changed or mis-provisioned | Entitlement governance, privileged change audits |
| **Long-lived session after revoke** | PEP checks only at login | Session re-evaluation, forced disconnect tests |
| **BOLA/IDOR in application** | Gateway admits user to app yet backend skips object checks | Application authorization, resource ownership tests |
| **Browser download/exfil** | User admitted to app extracts authorized/overbroad data | App data authorization, DLP if appropriate, logging |
| **HTTP request smuggling/confusion** | Proxies parse HTTP differently | Protocol validation, patching, reject ambiguous framing |
| **DDoS on public PEP** | Edge remains Internet-facing | Upstream DDoS/WAF/rate limits/capacity |
| **IdP/broker outage** | New access cannot be issued | HA, dependency runbook, policy fallbacks, and emergency access |

**No single control eliminates all risks.** ZTNA shrinks connectivity surfaces and improves access decisions, yet it must pair with endpoint hardening, application security, network segmentation, identity governance, and monitoring.

### 16.3. Control plane as a special target

Someone able to edit **application definitions, connector targets, access policies, groups, or certificate trust** can divert traffic to another origin, loosen allows, add admins, or create unintended egress.

Controls:

- Least-privilege IAM separating app registration, policy approval, and connector management.
- Strong MFA for the control plane and JIT/PAM as needed.
- Change approvals, policy versioning, signed/reviewed IaC, drift alerts.
- Audit policy or connector edits/deletions stored outside the editor's privilege scope.
- Consistent multi-region/multi-tenant configs, especially recovery paths.

**Locking down a public web gateway's origin is insufficient if unauthorized users can swap the target app in the console.**

### 16.4. The gateway concentrates sensitive data

An identity-aware proxy can see URLs/paths, login contexts, HTTP headers, or response metadata. If terminating TLS, it can inspect plaintext requests/responses; risks to **secrets, cookies, PII, and compliance** must be managed.

- Never log **Authorization headers, cookies, access tokens, passwords, or request bodies** by default.
- Protect credentials/key material and log-pipeline modification permissions.
- Partition data across tenants/customers on multi-tenant gateways.
- Bound retention, encrypt logs, enforce RBAC, and audit reads.
- Evaluate vendor/shared responsibility and data residency per contract.

## 17. Access graph: designing permissions from business needs

### 17.1. Build an application inventory before replacing the VPN

You cannot grant access "per application" without knowing **which services, hostnames, ports, callbacks, and dependencies compose each app**. A solid inventory includes:

| Field | Example | Purpose |
| --- | --- | --- |
| App ID/owner | expense-web / Finance IT | Business accountability |
| Frontend hostname | expense.app.example | Identity/certificate/routing |
| Origin address | private expense service | Direct access protection |
| Protocol | HTTPS/443 | Compatible PEP selection |
| User groups/roles | finance-reader/admin | Entitlement policy |
| Device requirements | managed + compliant | Posture |
| App sensitivity | internal/confidential | Risk/assurance |
| Dependencies | SSO, API, DB, file upload | Traffic design without over-opening |
| Access pattern | Browser + SPA + WebSocket | Protocol testing |
| Allowed egress | Auth/API/telemetry endpoints | Network segmentation |
| Logging/audit | Request ID, user ID, target | Investigation |
| Break-glass path | Privileged emergency runbook | Availability and audit |

**One DNS hostname does not always equal one application.** Apps may call multiple API origins, third-party IdPs, or WebSocket endpoints. Opening only the landing page can allow login to succeed while breaking core workflows.

### 17.2. From network ACLs to an application permission table

**Legacy model:** Finance group gets VPN routes to **10.20.0.0/16** and an ACL for TCP/443.

**Target model** (illustrative):

| Principal/group | Application | Protocol | Conditions | Permissions |
| --- | --- | --- | --- | --- |
| Finance employee | expense-web | HTTPS/443 | SSO/MFA + compliant device | Access app; app checks data rights |
| Finance manager | expense-approval | HTTPS/443 | Step-up MFA/JIT for approval step | Access app; app decides approve rights |
| Vendor support | ticket-portal | HTTPS/443 | Sponsor + MFA + expiry | Support portal only |
| Operations admin | jump-host-01 | SSH/22 | Managed workstation + PAM approval | Time-bound admin session |
| Unknown/disabled user | Any private app | Any | Invalid | Deny |

The new system does not grant blanket IP routes to all backends. Network firewalls keep limiting connectors/PEPs to **necessary targets**, and each application maintains its own authorization.

### 17.3. Think by resource consumers, not subnets

An application-level permission matrix should answer:

1. Who is the **authorized subject** and entitlement source?
2. Which applications are actually needed, in which environments?
3. Which sessions/methods are permitted; is JIT needed?
4. What device/risk/MFA conditions apply?
5. Which resources are **prohibited**, even in the same subnet/cluster?
6. Which apps must use a dedicated proxy/connector?
7. How is revocation verified upon group change, offboarding, or device loss?

**A good policy includes explicit allow and deny requirements.** Listing permitted apps alone is insufficient to test that users lack routes to other apps.

## 18. Comparing VPN to ZTNA during migration

### 18.1. Technical criteria comparison

| Criterion | Network-access VPN | Application-level ZTNA |
| --- | --- | --- |
| **Typical unit of access** | Tunnel/route, subnet, host:port ACL | App/resource/session, sometimes host:port or HTTP route |
| **Identity signals** | VPN user/cert/IdP by design | User/device/workload/app context at PEP |
| **Topology exposure** | Depends on assigned routes/segmentation | Can hide private network details if origin is locked |
| **Protocols** | Flexible IP traffic per VPN type | Depends on proxy/agent/protocol support |
| **Third-party access** | Requires VPN client/tunnel + ACL | Can grant just one app/browser session |
| **Network enforcement** | Firewalls, ACLs, segmentation | Still needs firewall/connector isolation |
| **Application authorization** | Enforced by backend | Still enforced by backend |
| **Session revocation** | Tunnel drop/ACL updates per capability | App session/PEP drop per capability; must test |
| **Observability** | Flows/tunnels, VPN account, network logs | App/identity/session logs; flows still needed |
| **Legacy support** | Often convenient for non-HTTP and multi-port | May need dedicated agent/proxy |
| **Operational dependencies** | VPN concentrator, routing, IdP | PEP/connector, identity, posture, control plane |
| **User experience** | Log into tunnel and access routes | Browser SSO or agent-based |

**Never use this table to claim ZTNA is inherently more secure than every VPN.** Outcomes depend on **network access scope, policy quality, client/connector hardening, origin lockdown, app authorization, HA, and monitoring**.

### 18.2. Where ZTNA brings clear benefits

Typical cases:

- Contractors needing only **one internal web portal**.
- Remote support needing time-bounded access to an **admin app**.
- Employees working from varied networks without needing internal subnet routes.
- Enterprises aiming to shrink endpoint **lateral reachability** after credential theft.
- Multiple cloud/on-prem apps where users should see only their granted app catalog.

### 18.3. When not to rush replacement

A legacy application using dozens of dynamic ports, UDP discovery, and callbacks may require **network-level connectivity**. If a platform supports only HTTPS proxies, migrating by opening a **broad CIDR through an agent** offers little improvement over a segmented VPN.

Evaluate **integration complexity, cost, latency, availability, DNS/tunnel failures, offline needs, and supportability** before choosing the path.

### 18.4. Hybrid approach

A realistic architecture may combine:

- ZTNA browser gateway for **web applications**.
- Agent-based scoped access for **SSH/RDP/internal TCP services**.
- Segmented VPN for **legacy operations** still requiring network reachability.
- Site-to-site VPN/private links for **cloud/hybrid infrastructure**.
- Service mesh/mTLS for **workload-to-workload**.
- Firewalls/NetworkPolicies at origins and app authorization in backends.

This is **division by use case**, not a demand that one product do everything.

## 19. Process for migrating an app from network-level to application-level

### Step 1 — Select a pilot application

Prioritize a **web application with a clear owner**, standard protocols, moderate user base, and easy rollback. Avoid starting with critical admin planes or complex multi-port legacy apps before mapping dependencies.

Establish a **baseline**: user groups, concurrent sessions, p95/p99 latency, error rates, upload/download/WebSocket features, SSO integrations, dependency inventory, and log destinations.

### Step 2 — Diagram before/after topologies

~~~mermaid
flowchart TB
    subgraph OLD["Before: network-level"]
      U1["User laptop"] --> VPN["VPN"]
      VPN --> SUBNET["Internal subnet reachability"]
      SUBNET --> APP1["Expense app"]
      SUBNET -. "Potentially reachable depending on ACL" .-> OTHER1["Other private services"]
    end
    subgraph NEW["After: app-level"]
      U2["User/device"] --> PEPP["ZTNA PEP + policy"]
      PEPP --> CONN["Scoped connector"]
      CONN --> APP2["Expense app"]
      NET["SG / firewall"] -. "Origin only from connector" .-> APP2
      PEPP -. "No shared network route" .-> OTHER2["Other private services"]
    end
~~~

In the diagram, "after" must be verified by **network deny paths**. If the device still holds a VPN route to the origin or the backend stays public, merely adding a PEP to the new flow **does not replace broad network permissions**.

### Step 3 — Design policies and entitlements

Document:

- Application ID, hostname, protocol/port, and backend target.
- Authorized user/partner/workload groups.
- Device compliance/MFA/risk conditions.
- Session duration, step-up, and revocation.
- Required access logs and retention.
- Owner, reviewer, change window, and rollback criteria.

Define **negative test cases**: out-of-group user, unmanaged device, disabled user, other app on the same subnet, wrong Host header, direct origin IP, invalid token, expired session.

### Step 4 — Prepare origin and connector

Place the origin in an appropriate zone, allowing only **connector/gateway → app:port**, and closing public paths and unneeded alternate listeners. Do not cut the old VPN until functional, user, and break-glass tests pass per plan.

If using outbound connectors, restrict **connector egress to the exact app**, protect connector identity/updates, and provide HA as required. **Never give a connector VPC-wide permissions** simply for configuration convenience.

### Step 5 — Integrate SSO/MFA and verify identity

Check **IdP app registration, redirect URIs, token issuer/audience, signing keys, group membership, SCIM/JML provisioning, and session/logout** per profile. Never misuse ID tokens as wrong-audience access tokens; never trust user headers from the Internet.

### Step 6 — Run parallel pilot

Have a small group use the app via ZTNA while keeping the legacy path for **authorized users** per the change plan. Avoid leaving both paths open arbitrarily: track **who uses ZTNA and who uses VPN** with corresponding logs.

Test **real workflows**, not just login:

- Login/logout, deep links, and bookmarks.
- SPA/API calls, CORS, authentication callbacks.
- File uploads/downloads and size limits.
- WebSockets/gRPC/streaming if present.
- Background requests, refresh tokens/session expiry.
- Mobile/BYOD and contractors if in scope.
- Failure/rollback when IdP, connector, or app is unavailable.

### Step 7 — Close broad VPN permissions

Once the pilot succeeds, narrow legacy ACLs/routes for migrated ZTNA users while keeping the VPN for other legacy services as needed. Verify **direct origin connections no longer work** from migrated endpoints, including IPv6, cached VPN routes, peering, and old DNS.

**Do not confuse "user doesn't know the IP" with "user cannot reach the IP."** Obtain deny evidence at the proper firewall/network enforcement point.

### Step 8 — Operations and access reviews

Establish:

- Periodic entitlement reviews, contractor expiry, and JML.
- Logs/alerts when groups, app policies, or connectors change.
- Posture signal health, authentication failures, step-up events.
- Session revocation drills and connector HA drills.
- Regression tests after gateway/IdP/app/cert/DNS updates.
- SLO, capacity, cost, and privacy reviews.

### Step 9 — Acceptance based on measurable criteria

A migration **is not complete** just because a new login screen exists. Prove that **valid identities enter the right app, wrong identities are blocked, broad network paths are gone, backend authorization cannot be bypassed, and services recover cleanly if the control plane/connector fails**.

## 20. Availability and infrastructure dependencies

### 20.1. ZTNA introduces additional dependencies

App access flows may depend on:

~~~text
Client DNS / local agent
  -> Public edge / PEP
  -> IdP / MFA service
  -> Policy decision / posture source
  -> ZTNA data plane
  -> Private connector / tunnel
  -> Origin TLS / authentication
  -> Application / database
~~~

A failure in one link can block users even while the app is healthy. Monitor **authentication errors, policy decision latency, connector health, TLS errors, backend connection rates, and app status** separately.

### 20.2. Fail-closed and fail-open are not simple

| Failed dependency | Safe viable option | Trade-off |
| --- | --- | --- |
| **IdP unavailable** | Deny new sessions; optionally preserve verified sessions within limits | Lower availability; check session age |
| **Policy engine unavailable** | Deny new grants or use TTL-bounded signed cached decisions if policy permits | Cached policy may be stale |
| **Posture source unavailable** | Deny privileged apps; low-risk apps may use defined fallbacks | Must distinguish unknown from compliant |
| **Connector unavailable** | Reroute to approved HA connector | Loss of HA makes app unreachable |
| **Control plane unreachable** | Data plane may retain granted sessions per product semantics | Revocations may be delayed |
| **Origin unavailable** | Return proper backend error; never open bypass paths | Do not "temporarily open public origin" uncontrollably |

**Fail-open** on application access can admit unauthorized users—a severe risk decision. When emergency access is needed, prefer a **dedicated break-glass path with strong authentication, time limits, approval, and audit**, rather than turning default policy into allow-all.

### 20.3. Connector HA and deployment zones

One private connector can be a **single point of failure**. For HA:

- Run multiple connector instances per platform capabilities.
- Verify selection/failover, session state, and identical target policies.
- Ensure no new connector gets an overly broad SG.
- Control certificates/secret rotation and network egress.
- Test **rolling restarts, node/AZ outages, and provider reconnects**.
- Monitor queue metrics, active connections, target errors, and connector memory/CPU.

**Two connectors on the same host/zone are not multi-zone HA.** Analyze blast radius across compute, network, DNS, identity, and backend.

### 20.4. Latency and user experience

Routing traffic through a proxy can add round trips or longer paths. Evaluate:

| Metric | What to measure |
| --- | --- |
| **Time to first authorized app response** | DNS, IdP redirect, policy check, connector |
| **SSO/MFA completion time** | Are users hit with excessive prompts? |
| **PEP processing latency** | Policy/auth middleware and reverse proxy overhead |
| **Backend latency** | Is the real origin slow or the gateway? |
| **Streaming/long-lived health** | WebSocket/gRPC disconnects, keepalives, idle timeouts |
| **Upload/download throughput** | Body limits, proxy buffers, DLP inspection |
| **Availability/SLO** | App reachability by group, device, and region |
| **Client resource use** | Agent CPU, network battery, roaming effects |

Do not conclude ZTNA is "slower than VPN" from one test on one network. Compare the **same app, same region, same workflow, and equivalent security model**, measuring distributions rather than one ping.

### 20.5. Break-glass

An emergency option for **IdP outages or admin access recovery** must:

1. Have an owner and specific app/host scope.
2. Require strong authentication via an independent, secure channel.
3. Bound entitlements, duration, logging, and approvers.
4. Never expose broad subnet access outside design.
5. Be drilled regularly in a lab, verifying revocation after incidents.

**Break-glass is a controlled recovery path**, not a permanent MFA-exempt super-admin account.

## 21. Observability: measuring policies, sessions, and paths

### 21.1. Log layers to correlate

~~~mermaid
flowchart TD
    IDP["IdP / MFA login events"] --> JOIN["Correlation + identity mapping"]
    POSTURE["Device posture / MDM / EDR"] --> JOIN
    POLICY["Policy decision + entitlement changes"] --> JOIN
    PEP["Gateway / connector session logs"] --> JOIN
    FW["Origin network deny / allow flows"] --> JOIN
    APP["App authentication / authorization logs"] --> JOIN
    JOIN --> SIEM["SIEM / investigation / alerts"]
    JOIN --> METRIC["Availability + policy metrics"]
~~~

An "access permit" event at the PEP does not prove the backend served the request; an application HTTP 403 may show app authorization blocked the request **after** the gateway granted the session. Correlate via request/session IDs, timestamps, and trusted identities.

### 21.2. Recommended event fields

| Field | Use | Security note |
| --- | --- | --- |
| **event_time_utc / ingest_time** | Build timelines and measure log lag | Time synchronization |
| **application_id / resource_id** | Identify app, target, and policy | Do not leak sensitive mappings to clients |
| **subject_ref / principal_type** | Link user/partner/workload | Can use pseudonymized IDs |
| **device_ref / posture_state** | Verify device conditions | Do not log full endpoint inventories |
| **policy_id / revision** | Trace enforced policy | Audit every edit |
| **decision / reason** | PERMIT, DENY, STEP_UP, REVOKE | Distinguish auth failure from policy deny |
| **session_id / request_id** | Link hops | Never use session secrets as log IDs |
| **PEP_id / connector_id / region** | Isolate HA failures | Do not leak internals in responses |
| **backend_target / protocol/port** | Verify exact app target | Sensitive internal metadata |
| **session_start/end/revocation cause** | Measure duration/revocation | Never log raw tokens |
| **latency / bytes / status** | Performance and errors | Bytes alone do not prove exfiltration |
| **sensor_health / logging_failure** | Check coverage | Missing data must be visible |

### 21.3. Simulated log

~~~json
{
  "event_time_utc": "2026-11-28T07:30:00Z",
  "app_id": "expense-web-lab",
  "session_ref": "session-anonymized-1042",
  "subject_ref": "user-anonymized-17",
  "device_ref": "device-anonymized-08",
  "posture": "compliant",
  "auth_assurance": "mfa",
  "policy_id": "expense-web-access-v1",
  "policy_revision": "rev-17",
  "decision": "PERMIT",
  "gateway_ref": "ztna-edge-lab-a",
  "connector_ref": "connector-lab-01",
  "target_ref": "expense-origin-01",
  "protocol": "HTTPS",
  "backend_result": 200
}
~~~

This is an **illustrative educational schema**, not a standard vendor format. User/device refs are anonymized; never store access tokens, cookies, or API secrets.

### 21.4. Useful metrics

| Metric | Meaning | Misinterpretation to avoid |
| --- | --- | --- |
| **Permits/denials by app/policy** | Which users/apps policies affect | Deny does not automatically mean attack |
| **SSO/MFA error rate** | Are IdP or UX failing? | User deny differs from IdP outage |
| **Posture failure rate** | Devices failing conditions | Agent outages can cause false positives |
| **Active/revoked session count** | Policy lifecycle | PEP-revoked session differs from app session |
| **Revocation propagation latency** | How fast rights are revoked | Measure long-lived connections too |
| **Connector health/queue/errors** | Private access bottlenecks | Healthy connector does not prove app reachable |
| **Origin direct access deny events** | Verify bypass paths | Distinguish authorized admin paths |
| **Backend 4xx/5xx and p95 latency** | Does app work behind PEP? | App 403 is not necessarily a ZTNA bug |
| **Policy changes/drift** | Did someone loosen scope/group/target? | Separate approved vs. out-of-band |
| **Access reviews and expired entitlements** | Were stale permissions revoked? | Verify backend sessions/credentials |

**Never attach unbounded per-user/device IDs as metric labels** in time-series systems. Aggregate by app/policy/team, keeping detailed logs under RBAC for investigation within retention rules.

### 21.5. Security alerts worth watching

- A user accessing **multiple new sensitive private apps** outside their entitlement baseline.
- Repeated denials/step-up failures or anomalous sign-in indicators.
- Device becoming non-compliant while a session stays active past allowed bounds.
- Application policy or connector target modified **outside an approved change**.
- App origin receiving direct connections from non-PEP sources.
- Disabled account session remaining active beyond expected revocation SLA.
- Connector suddenly opening connections to non-allowlisted destinations.
- Logging pipeline losing data right when gateway/IdP errors or policy edits occur.

**A single signal does not prove compromise.** For instance, accessing a new app may result from approved onboarding; cross-check identity governance, tickets, device context, and application events.

## 22. Lab: verifying per-application access with policy simulation

**Scope:** use only authorized test users, test apps, and lab infrastructure. Never send credential-guessing traffic, floods, port scans across out-of-scope org networks, or modify headers/tokens to bypass unauthorized services.

### 22.1. Simulated topology

~~~text
Application domain:
  expense.app.example

PEP:
  ztna-gateway-lab

Private origin:
  expense-origin-01, private HTTPS/443

Other private destinations:
  finance-db-01, TCP/5432
  admin-jump-01, TCP/22

Users and devices:
  alice: finance-reader, managed-compliant device
  bob: general-employee, managed-compliant device
  guest: unauthenticated
  alice-byod: finance-reader, unmanaged device

Policy:
  expense-web: permit finance-reader + MFA + compliant device
  finance-db: no end-user direct connection
  admin-jump: separate privileged entitlement/JIT
~~~

**Domains using `.example` are documentation placeholders**, not live DNS. Replace internal IPs/hostnames with lab endpoints you administer when running connectivity tests.

### 22.2. Expected decision table

| Scenario | Identity | Device | App target | Expected |
| --- | --- | --- | --- | --- |
| 1 | alice, valid MFA | Compliant | expense-web | **PERMIT** |
| 2 | bob, valid MFA | Compliant | expense-web | **DENY** — missing entitlement |
| 3 | guest | Any | expense-web | **Redirect/auth required or DENY** |
| 4 | alice, valid MFA | Unmanaged | expense-web | **DENY or step-up per policy; DENY here** |
| 5 | disabled alice | Compliant | expense-web | **DENY** for new sessions |
| 6 | alice, valid MFA | Compliant | finance-db TCP/5432 | **DENY** — no app grant |
| 7 | alice, valid MFA | Compliant | admin-jump TCP/22 | **DENY** — missing JIT/admin entitlement |
| 8 | ops-admin + approval | Managed/healthy | admin-jump TCP/22 | **PERMIT** per session limit |
| 9 | previously permitted alice | Device becomes noncompliant | existing expense-web session | **REVOKE/close** within defined SLA |
| 10 | previously permitted alice | Compliant | expense origin direct path | **DENY by network/origin policy** |

**Case (9) must be tested specifically**: a product may block new sessions without immediately dropping an existing WebSocket/SSH session. Acceptance tests must document acceptable **revocation propagation time**.

### 22.3. Simulated policy evaluator

A simple evaluator for learning:

~~~text
function evaluate_access(request):
    app = lookup_registered_app(request.target_app_id)
    if app is unknown:
        return DENY("unknown_app")

    principal = verify_identity(request.identity_evidence)
    if principal is invalid or disabled:
        return DENY("identity_invalid")

    if not principal.has_entitlement(app):
        return DENY("not_entitled")

    if not verify_authentication_assurance(principal, app.min_assurance):
        return REQUIRE_STEP_UP("mfa_required")

    posture = fetch_verified_device_posture(request.device_id)
    if posture is stale or posture does not meet app.policy:
        return DENY("device_posture")

    if context_risk(request) exceeds app.max_risk:
        return DENY("risk_policy")

    return PERMIT(
        resource=app.id,
        allowed_destination=app.origin,
        allowed_protocol=app.protocol,
        max_session_lifetime=app.session_limit
    )
~~~

This is **pseudocode**, not directly runnable. It deliberately omits engineering concerns like **OIDC flows, signed decisions/transport, state management, anti-replay, rate limiting, continuous evaluation, MFA enrollment, and multiple device identities**. In production, never treat a self-supplied `request.device_id` as device proof; require verified identity binding/signals.

### 22.4. Verifying application access at the HTTP layer

In an environment with a **real lab hostname** and an authorized client:

~~~bash
# Observe status and response headers with one small request.
curl --head --max-time 10 https://expense.app.example/

# Verify TLS/hostname instead of skipping validation.
openssl s_client \
  -connect expense.app.example:443 \
  -servername expense.app.example \
  -verify_hostname expense.app.example \
  -verify_return_error \
  < /dev/null
~~~

**Note:** these commands use a `.example` placeholder hostname; **run only after substituting an authorized lab hostname**. A `302` redirect to the IdP or `401/403` while unauthenticated may be valid intended behavior; a single `curl` does not complete an SSO browser flow.

Never add `-k`/`--insecure` to force a TLS test to pass, and never paste real session cookies or OAuth tokens into terminal history.

### 22.5. Verifying internal subnet routes are gone

A successful migration requires **negative network tests** from migrated endpoints: only granted app hosts have paths through the PEP; other private addresses are unreachable via VPN or public routes.

However:

- Do not scan the whole subnet to prove it. Test only **specific lab targets** approved by owners.
- Ensure targets have active listeners/traces to distinguish "not listening" from "network deny."
- Check **IPv4/IPv6, alternate ports, old DNS, and remaining VPN routes**.
- Capture **firewall/PEP deny logs** at the corresponding enforcement points.

### 22.6. Testing client-supplied headers

In an **isolated lab**, send a request with a client-supplied `X-Authenticated-User` header to the gateway and verify the PEP **never treats that header as identity**. Avoid running this test against out-of-scope Internet services.

Expectations:

1. PEP strips/overwrites untrusted identity headers.
2. Backend sees only the **authenticated principal** from a verified source or valid session/token.
3. Unauthenticated requests are still challenged/denied.
4. Direct-to-origin cannot use the same header to bypass controls.

**Proving DENY at the gateway is not enough** if the origin permits direct connections; both paths must be tested independently under authorized procedures.

### 22.7. Verifying entitlement changes

In a lab, an admin modifies **authorized groups** or disables a test account per change plan:

~~~text
T0: alice is in Finance, holding a valid expense-web session.
T1: admin revokes alice's entitlement.
T2: new session attempts are denied.
T3: existing session is revoked/expired within defined SLA.
T4: separate application sessions and tokens, if any, are also handled.
~~~

Measure **T2−T1** and **T3−T1**. If the product cannot revoke immediately for a given protocol, policy documentation must note the **enforcement limitation** and compensate with shorter TTLs/connection timeouts.

### 22.8. Testing dependency failures

Only in an isolatable lab/staging environment, simulate **IdP outage**, **connector restart**, **PEP failover**, **backend TLS cert mismatch**, and **policy engine outage** under light traffic. Verify no failure causes the gateway to **fail over to permitting all users** or opening the origin publicly.

## 23. Lab: designing application access policies (group exercise)

### 23.1. Business requirements

The company has three applications:

1. **Expense Portal:** Finance employees read data; managers approve.
2. **Vendor Tickets:** Partners use only helpdesk during contract duration.
3. **Production Jump Host:** Operations admin only under JIT.

Infrastructure uses **cloud edge + private connector + origin firewall**, with the IdP supplying user/group info. Devices may be managed laptops or BYOD.

### 23.2. Proposed policy table

| Application | Permitted groups | Conditions | Prohibited |
| --- | --- | --- | --- |
| Expense Portal | FinanceReader, FinanceManager | MFA + compliant device | Non-Finance users, direct DB access |
| Expense approval | FinanceManager | Step-up + application approval permission | FinanceReader cannot approve |
| Vendor Tickets | SponsoredVendor | MFA, unexpired entitlement, app ticket scope | Entry to HR/Expense |
| Production Jump Host | OperationsAdmin | Managed device, JIT approval, session audit | Contractors, unprivileged users |

Each row needs a **resource ID**, port/protocol, session lifetime, and trusted identity source. If vendors use BYOD, define supported posture conditions rather than demanding EDR on machines outside your management control.

### 23.3. Risk-spotting exercise

Suppose an admin creates this rule:

~~~text
Subject: AllAuthenticatedUsers
Resource: *.internal.example
Protocol: TCP
Ports: any
Device: any
Session: 24 hours
Decision: PERMIT
~~~

**Analysis:** This closely recreates **overly broad network-level access**, even though the rule sits inside a ZTNA console. It grants every logged-in user access to multiple services, any port, and unassessed devices, violating least privilege in this scenario.

**Recommendation:** Replace with **per-application resources, scoped host/port/protocol, specific groups/entitlements, posture, shorter sessions, explicit exceptions**, and ensure the connector lacks egress broader than required.

### 23.4. Grading criteria

Learners must demonstrate:

- Each application has a defined **owner and boundary**.
- Allow rules suffice for business workflows without opening subnets.
- At least **three negative cases**: wrong user, wrong device, and wrong resource/port.
- A **direct origin deny** test from a lab source.
- Verification of **app authorization** after ZTNA admits the connection.
- Metrics/logs proving **policy enforcement and session revocation** work.
- A **controlled fallback** plan for IdP/connector outages.

**Do not grade solely by line count of policy.** A concise, accurate policy with verified deny tests and clear owners beats a lengthy, unverifiable rule set.

## 24. Diagnosing application-level access incidents

~~~mermaid
flowchart TD
    A["User cannot access app via ZTNA"] --> B{"DNS / client / edge reachable?"}
    B -->|No| C["Client DNS/agent, public edge, routing"]
    B -->|Yes| D{"Identity/SSO authenticates?"}
    D -->|No| E["IdP, redirect, MFA, clock, token validation"]
    D -->|Yes| F{"Policy PERMIT?"}
    F -->|No| G["Entitlement, device posture, context, policy version"]
    F -->|Yes| H{"Connector and origin reachable?"}
    H -->|No| I["Connector health, SG/NSG, TLS backend, target"]
    H -->|Yes| J{"App response valid?"}
    J -->|No| K["App authz, cookies, headers, DB, 4xx/5xx"]
    J -->|Yes| L["Measure performance and session lifecycle"]
    C --> M["Re-verify for exact app/user/device"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

### 24.1. User sees infinite login loops

**Hypotheses:** wrong IdP redirect URI/cookie domain/SameSite, browser blocking third-party cookies, clock skew, proxy rewriting callback route incorrectly, stale session, or state/nonce failure.

**Checks:** gateway auth logs, IdP sign-in events, correlation IDs, HTTPS/Host headers, cookie attributes, and callback hostname. Never fix by **disabling state/nonce checks, dropping HTTPS, or accepting arbitrary redirect URIs**.

### 24.2. Login succeeds yet returns 403

**Two places can return 403:** PEP denying due to group/posture/entitlement, or backend denying due to app authorization. Identify **which component returned the status** via gateway/app logs, policy ID, and request ID before editing rules.

If the backend blocks due to tenant/resource ownership, **never add everyone to an admin group** just to clear the error. Fix the app entitlement or business authorization with the owner.

### 24.3. Only a few users on the same network are blocked

**Hypotheses:** differing device/compliance states, unsynced roles, session age, authentication assurance, IdP conditional access, or rate limits keyed by shared public NAT IP causing collateral blocks.

**Checks:** verified user and device identities, policy version, group update timestamps, source IP trust, gateway/IdP logs. **Never treat a shared NAT IP as proof users share identical permissions.**

### 24.4. App HTML loads, API requests fail

**Hypotheses:** SPA calling a different API hostname not routed through the right PEP, cross-origin/CORS, cookies not sent, expired tokens, unsupported WebSocket upgrades, bad backend route rewrites, request-body limits, or origin firewall drops.

**Checks:** authorized browser developer network logs, gateway app mapping, API request IDs, status codes, destinations, TLS/certs, and app logs. Never open a wildcard proxy to all domains just to make an SPA work.

### 24.5. SSH/RDP fails even though web portal works

**Hypotheses:** product grants web access only, agent inactive, wrong protocol/port, OS client opening secondary connections, SSH host key mismatch, missing PAM approval, or incompatible RDP security negotiation.

**Checks:** entitlement for the **exact target host:port**, agent routing/connector, protocol support, target firewall, server logs, and session lifecycle.

### 24.6. Connector reports healthy yet app returns 502/504

**Connector connected** proves only that the tunnel back to the access fabric is open; it does not prove the connector has the right permissions/routes/TLS to reach the backend. Check:

- Backend target IP/hostname/port and private-network DNS.
- Security group/firewall from connector to app.
- HTTPS backend certificate trust, SAN/SNI, timeouts.
- Backend readiness, connections/queues, and app dependency health.
- Any proxy hop or HTTP framing mismatches.

**Never open the VPC-wide firewall** to troubleshoot one unreachable target; pinpoint the failing hop.

### 24.7. Session continues running after user is locked

**Hypotheses:** gateway checks only at session start, long cached decision TTL, long-lived TCP never torn down, separate app session persists, or revocation event has not reached the data plane.

**Checks:** IdP disable timestamp, PE/PA/PEP event timeline, session age, connector state, application session invalidation. If immediate revocation is impossible due to product limits, document **risk acceptance, timeout policies, and improvement plans**.

### 24.8. Direct origin IP access still succeeds

This is a **suspected bypass indicator**. Inspect public IPs, public DNS/AAAA, legacy load balancers, NodePorts, alternate listeners, VPN routes, and peering. Audit SG/NSG/firewalls, proxy identity checks, and app authentication.

**Response:** close unauthorized paths safely without breaking legitimate uninventoried integrations. Never rely solely on changing DNS or Host headers.

### 24.9. After migration, p95 latency increases

Measure separately: **client→edge**, **policy/SSO**, **edge→connector**, **connector→origin**, and **app/DB time**. Distinguish wrong region selection, proxy queuing, TLS handshakes, upload buffering, or IdP redirect loops.

**Do not compare a ping to a VPN concentrator with p95 app latency through ZTNA**: those are fundamentally different measurements.

### 24.10. ZTNA control plane fails yet sessions keep working

This may be **intentional design letting already-granted sessions continue** during control-plane disconnects. Understand cache/TTL/revocation behavior and verify **no unconditional new access is granted**. Upon recovery, check for policy drift and sessions with expired entitlements.

### 24.11. Error code reference table

| Observation | Possible causes | Do not jump to conclusions |
| --- | --- | --- |
| **HTTP 302** | Login/SSO redirect | Gateway broken |
| **HTTP 401** | Missing/invalid authentication | Network firewall drop |
| **HTTP 403** | PEP policy deny or app authorization deny | User needs VPN subnet |
| **HTTP 404** | Unknown app/route, app-level response | App does not exist on network |
| **HTTP 413** | Body limit at edge/proxy/app | User lacks permission |
| **HTTP 429** | Rate quota at edge/gateway/app | Error code proves attacker |
| **HTTP 502** | Proxy/upstream protocol/connection issue | Bad MFA |
| **HTTP 503** | Unavailable gateway/connector/app targets | WAF blocking |
| **HTTP 504** | Upstream timeout, connection/processing delay | Definitely high backend CPU |
| **TCP timeout** | Route, firewall, connect/auth gateway, target down | Definitely network policy block |
| **TLS certificate error** | Wrong SAN/CA/expiry/SNI | Safe to disable verification |

Distinguish statuses **generated by the PEP** from those **returned by the app through the PEP**; looking only at browser HTTP codes is insufficient.

## 25. Case study: partner needs only the support portal, not the office network

### 25.1. Initial state

An external vendor receives VPN access with username/password/MFA to reach **support-portal**. Due to legacy integration, the VPN ACL grants access to subnet **10.60.5.0/24**, which also hosts other internal services:

~~~text
Remote contractor laptop
  -> VPN
  -> 10.60.5.0/24
      10.60.5.10:443   support-portal
      10.60.5.20:443   internal-hr-ui
      10.60.5.30:22    maintenance host
      10.60.5.40:5432  reporting database
~~~

This is a **hypothetical topology**; private addresses are illustrative only and do not represent a real network. Additional firewalls may already block some targets; having a route alone does not ensure successful connection. Still, since the **partner's business need is solely support-portal**, surface area should be minimized right at the network access layer.

### 25.2. Target policy

| Component | New policy |
| --- | --- |
| **Identity** | Sponsor-provisioned partner user with expiry and MFA |
| **Device** | BYOD or managed per data sensitivity; explicit conditions |
| **App** | support.app.example over HTTPS/443 |
| **Resource mapping** | PEP connects only to support-portal origin, not other subnets |
| **Origin networking** | Only connector/gateway can reach support origin |
| **Backend authz** | Sees only tickets within partner scope |
| **Session** | TTL, idle timeout, logout/revoke, and required logging |
| **No access** | HR, SSH maintenance, DB, and ungranted apps |

### 25.3. New path design

~~~mermaid
flowchart LR
    PARTNER["Contractor browser"] --> EDGE["ZTNA access edge"]
    IDP["Partner identity + MFA"] -. "Verify user / entitlement" .-> EDGE
    PE["Policy / expiry / device signals"] -. "Access decision" .-> EDGE
    EDGE <--> CONN["Private outbound connector"]
    CONN -->|"Only support:443"| PORTAL["Private support portal"]
    CONN -. "Denied by network policy" .-> HR["Internal HR"]
    CONN -. "Denied by network policy" .-> DB["Reporting DB"]
    APP["Support backend authorization"] -. "Ticket/tenant access" .-> PORTAL
~~~

The key verification points are that **contractors receive no subnet-wide route**, the connector reaches only the portal, and any direct/non-PEP access is rejected by network controls.

### 25.4. Common migration pitfalls

1. Portal serves **attachment downloads** from another hostname not routed through the PEP.
2. Post-login redirect points to an **internal FQDN** unresolvable on the client.
3. Backend relies on an unnormalized **X-User-ID** header at the gateway.
4. Contract expiry is enforced at ZTNA, yet **long-lived application sessions** survive.
5. Old VPN ACLs were never removed, leaving partners a network path to HR.
6. Gateway supports HTTP, yet part of the portal uses an incompatible **WebSocket**.
7. Connector has default egress to **every machine in 10.60.5.0/24**.

**Lesson:** A "correct" ZTNA diagram without negative testing, app dependency mapping, and session revocation still fails to prove privilege reduction.

### 25.5. Acceptance results

| Test | Expected |
| --- | --- |
| Valid partner opens portal with MFA | Allowed via PEP |
| Partner lacking entitlement | Deny |
| Partner with expired contract | Deny new login; revoke/expire sessions per SLA |
| Partner attempts HR/DB via gateway | Unknown/unauthorized resource denied |
| Partner attempts direct origin from lab client | Network deny |
| Connector attempts HR/DB from corresponding lab host | Egress policy deny, logged |
| Partner reads another tenant's ticket | Backend application authorization deny |
| Permitted portal upload/download/WebSocket | Works with limits and auditing |
| Temporary IdP/connector outage in lab | Does not revert to unrestricted access |
| Old VPN routes | Narrowed/removed for migrated group |

### 25.6. What if the partner's device is compromised after entry?

ZTNA can restrict **which other applications** the device can reach, yet with an active valid token/session, an attacker may still try abusing the **support portal** itself. Require **phishing-resistant MFA where appropriate, session security, app authorization, rate limits, DLP if applicable, monitoring, and fast revocation**.

**Reducing lateral network reachability does not prevent all abuse inside an authorized application.**

## 26. Acceptance checklist for an application-level access system

### 26.1. Architecture and inventory

| Item | Acceptance question | Expected evidence |
| --- | --- | --- |
| **Application inventory** | Are owner, FQDN, protocol, target, and sensitivity recorded per app? | App catalog and dependency map |
| **Resource granularity** | Does each grant correspond to an app/host/port rather than an entire subnet? | Access policy and access graph |
| **Network routes** | Do endpoints retain broad routes into private networks? | Routing/agent/VPN config and negative tests |
| **Private origin** | Can the backend be called directly via IP, IPv6, or legacy hostname? | Network deny evidence, SG/NSG/NetworkPolicy |
| **Connector scope** | Does the connector reach only approved targets? | Egress policy, target inventory, and deny tests |
| **Ingress paths** | Are all public/internal entrypoints behind a PEP or blocked by policy? | LB/ingress/NodePort inventory |
| **Cloud/multi-region** | Are policies, certificates, and origin protections consistent? | Per-region verification |
| **Legacy access** | Do apps staying on VPN use narrow ACLs per plan? | Exception register, owner, review dates |

### 26.2. Identity, posture, and authorization

| Item | Acceptance question | Expected evidence |
| --- | --- | --- |
| **Authentication** | Are IdP/tokens/SSO verified for proper audience and flow? | IdP and gateway validation tests |
| **MFA** | Do sensitive app groups enforce sufficient authentication assurance? | MFA success/failure, step-up tests |
| **Entitlement** | Are only authorized groups/roles admitted? | Allow + wrong-role deny |
| **Device posture** | Are signals from trusted sources with TTL and unknown handling? | Managed/unmanaged tests |
| **User lifecycle** | Does offboarding/contract end revoke access promptly? | JML/revocation audit |
| **Session lifecycle** | Do login, idle/absolute timeouts, logout, and revocation work? | Session timeline and old-connection tests |
| **Header integrity** | Does the backend ignore client-sent X-User-ID? | Strip/overwrite, signed assertion/mTLS tests |
| **App authorization** | Are admitted users still constrained by tenant/object? | BOLA/IDOR negative tests and app audit |
| **Service identity** | Are workload-to-workload peers authenticated per policy? | mTLS/identity and authz evidence |

### 26.3. Protocols, network security, and availability

| Item | Acceptance question | Expected evidence |
| --- | --- | --- |
| **Protocol support** | Are HTTP/2/3, WebSocket, gRPC, SSH/RDP, and TCP supported as needed? | Real workflow tests |
| **Frontend/backend TLS** | Are hostname/trust validated on every TLS hop? | Positive and certificate mismatch tests |
| **Rate/resource limits** | Are request size, RPS, quotas, concurrency, and timeouts adequate? | Boundary/light-load tests |
| **DDoS/WAF** | Is the public PEP protected upstream appropriately? | WAF/edge policy and monitoring |
| **Connector HA** | Does losing one connector fail over safely? | Controlled failover |
| **IdP/control-plane outage** | Are existing sessions and new grants handled distinctly on failure? | Dependency failure drill |
| **Performance** | Do p95/p99 and error rates meet SLOs? | End-to-end metrics |
| **Break-glass** | Is there a narrow, approved, logged, expiring recovery path? | Runbook and exercise |
| **Rollback** | Can policies be rolled back without broadly exposing origins? | Versioned change and post-tests |

### 26.4. Observability and governance

| Item | Acceptance question | Expected evidence |
| --- | --- | --- |
| **Policy-as-code** | Are access rules/targets reviewed and versioned? | PR/change logs |
| **Least-privilege IAM** | Are gateway/connector/IdP edit privileges restricted? | Role and access review |
| **Audit telemetry** | Who, which app, which policy, decision, and timestamp? | Correlated PEP/IdP/app logs |
| **Direct bypass alerts** | Is non-PEP traffic to origins detected? | Firewall/flow deny alerts |
| **Pipeline health** | Do dropped logs/collector outages trigger alerts? | Heartbeat/ingest lag tests |
| **Privacy** | Are passwords/tokens/cookies and excess PII excluded from logs? | Data handling review |
| **Entitlement reviews** | Do owners review permissions periodically and on role changes? | Review outcomes |
| **Exception control** | Do bypasses/legacy grants have owners and expiries? | Exception inventory |

**A checklist passes only with behavioral evidence**, not when a console displays "Enabled." Focus on **valid users entering the right app, invalid users denied, direct origins locked, expired rights revoked, and applications running reliably**.

## 27. Self-check questions and suggested answers

**1. Why is network-level reachability insufficient to represent permission to use an app?**

Because an IP/subnet/port describes only a network path, not whether the user has rights on the application, tenant, or data. Application-level policy binds permissions to a **specific resource and identity/context**.

**2. Is a VPN inherently a violation of Zero Trust?**

No. A VPN with MFA, posture checks, least-privilege per-user ACLs, and tight segmentation can support Zero Trust principles; the issue is **how broadly network access is granted** and whether access is verified per resource.

**3. Must ZTNA replace every VPN in an enterprise?**

No. Site-to-site links, legacy protocols, or workloads needing network-level reachability can still use segmented, monitored VPNs.

**4. Does application-level access always understand HTTP paths and object authorization?**

No. Some implementations restrict only **app/host:port/TCP sessions**. Backends usually still enforce per-object/tenant authorization.

**5. According to NIST, how do PE, PA, and PEP differ?**

PE makes policy decisions, PA establishes/closes control paths per those decisions, and PEP allows/monitors/terminates traffic between subject and resource.

**6. Does "clientless ZTNA" mean all SSH/RDP/UDP apps run inside a browser?**

No. Verify protocol capabilities; dedicated agents, bastions, session gateways, or scoped VPNs may still be required.

**7. Why is blocking direct-to-origin more important than hiding DNS?**

Because if the origin stays directly reachable, callers can bypass the gateway, MFA/device policies, or WAF even if hostnames are unpublished.

**8. Should a gateway trust `X-Authenticated-User: admin` sent by a client?**

No. Identity must be verified by the PEP/IdP, the gateway must strip/overwrite client headers, and the backend must trust only protected channels/assertions.

**9. Can users in the Finance group always approve every invoice?**

No. ZTNA may grant entry to the Finance app, yet the backend must verify roles, tenants, approval authority, and object ownership.

**10. Is a JWT with a `sub` claim and valid signature enough for every API?**

No. Verify issuer, audience, algorithm/keys, validity window, token type, scope/binding, and revocation profile. ID tokens are not inherently API access tokens.

**11. What does phishing-resistant MFA bring to ZTNA?**

It reduces credential phishing risk and raises assurance when properly configured; it does not replace app authorization, session protection, or endpoint security.

**12. Why does MDM "compliant" not prove a device is guaranteed clean?**

Because posture can lag, be tampered with, or miss compromises. It is one signal in the decision, not absolute proof.

**13. Does re-evaluating access mean checking every packet?**

Not necessarily. Evaluation/revocation cadence depends on session, protocol, PEP, and product. Actual revocation latency must be measured.

**14. Does IdP logout guarantee an open WebSocket drops immediately?**

No. The PEP/app may hold separate sessions; verify session revocation propagation and long-lived connections.

**15. Does TLS encryption from gateway to backend authenticate the backend?**

Not if the gateway skips verifying chain/SAN/identity; encryption and peer authentication are two distinct checks.

**16. Does mTLS between connector and origin replace employee MFA?**

No. That mTLS authenticates workload/connection endpoints; end-user identity/entitlement is a separate layer.

**17. Is an outbound-tunnel connector automatically safe if it has VPC-wide egress?**

No. If the connector or control plane is compromised, its reach to internal targets becomes too broad. Egress allowlists/segmentation are required.

**18. Why is multi-cloud ZTNA more than just publishing a hostname?**

App identity, origin isolation, backend network paths, DNS, regional policy parity, and per-environment logging still matter.

**19. Can a principal be admitted to an app yet still receive HTTP 403?**

Yes. The app can reject the operation for lacking business authorization; identify the source of the 403.

**20. During an IdP outage, should all users be let into apps to minimize downtime?**

No. Use fail policies, bounded cached decisions if approved, HA, and dedicated break-glass—never turn deny into allow-all.

**21. Why do browser SPAs commonly break after moving behind a proxy?**

API origins, cookies, CORS, deep links, redirect URIs, and WebSocket/streaming paths may differ from the legacy setup.

**22. What tests are needed to prove lateral reachability decreased?**

Beyond successful login, run **negative network tests** against ungranted apps/hosts/ports and direct origins, plus enforcement-point block logs.

**23. Why is one login test insufficient for acceptance?**

It fails to verify app workflows, authorization, long-lived sessions, expiry, revocation, failover, origin bypasses, or policy changes.

**24. When a partner account is locked, what may still persist?**

Gateway sessions, app sessions, cached authorization decisions, or open TCP connections; measure termination timelines and impact at every hop.

**25. If the edge logs PERMIT yet the backend returns 502, is the policy wrong?**

Not necessarily. Policy may be allowing correctly while the connector, backend TLS, route, app readiness, or dependencies failed.

**26. Does a policy allowing `*.internal.example TCP any` achieve application least privilege?**

Under most threat models, no: it is very broad, approaching network-level access. Split into explicit hosts/protocols/ports/identities and govern exceptions.

**27. Does ZTNA prevent all data exfiltration from an authorized app?**

No. Users allowed into an app can read/download data the app permits; application authorization, auditing, data policies, and appropriate DLP remain needed.

**28. Why monitor PEP and application logs together?**

The PEP knows session permit/deny; the app knows business actions/resources. Both are needed to distinguish access errors, backend authorization, and business behavior.

**29. Which application should usually be chosen as a migration pilot?**

A web application with a clear owner, supported protocols, mapped dependencies, and simple rollback, chosen by risk and testability.

**30. What is the most important measure proving a ZTNA transition succeeded?**

A body of evidence: **right subjects/devices enter the right apps**, unauthorized network paths **are blocked**, apps **function properly**, sessions **revoke within SLA**, and controls/telemetry **can be operated, investigated, and recovered**.

## 28. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "ZTNA is just a rebranded VPN." | ZTNA emphasizes resource-specific access, identity/context, and enforcement; implementations may use scoped tunnels but should not grant broad subnet access. |
| "Using a VPN is definitely not Zero Trust." | A segmented VPN with MFA and narrow policies can be part of a Zero Trust architecture. |
| "With ZTNA, firewalls are unnecessary." | Firewalls/SG/NSG/NetworkPolicy remain necessary to lock down origins, connector egress, and other paths. |
| "App-level access always checks every HTTP object." | Some products control only apps or host:port; business authorization remains the backend's job. |
| "Users on the internal network are trustworthy." | Network location is a context signal, not authorization. |
| "Users allowed into an app may access the whole subnet." | Policies should open only the granted application resource and limit lateral routes. |
| "A ZTNA app lacking public DNS means nobody can find the origin." | DNS hiding does not replace network access control. |
| "Having an identity-aware proxy prevents origin bypass." | Audit public IPs, alternate ingresses, IPv6, legacy LBs/NodePorts, and VPN routes. |
| "Client-sent `X-Authenticated-User` proves user identity." | Trust headers only when verified/generated by a gateway over a protected path. |
| "Client IP in `X-Forwarded-For` is always the real IP." | Depends on trusted proxy chains, NAT, and proper header handling. |
| "`Host` header and TLS SNI grant access." | They assist routing/certificate selection, not user entitlement. |
| "Decoding `sub` in a JWT suffices to trust the token." | Verify signature/keys, issuer, audience, expiry, scope/token purpose, and related policy. |
| "OIDC ID tokens work as bearer access tokens for any API." | Purpose and audience differ; backends must require the proper token type. |
| "Enabling MFA stops all session hijacking." | Session cookies/tokens can still leak; session controls and monitoring are needed. |
| "Managed devices cannot be compromised." | Device posture is a signal that can lag or be incomplete. |
| "Continuous verification means rechecking every packet." | Depends on re-evaluation/revocation mechanisms; actual timing must be measured. |
| "Disabling a user drops all sessions instantaneously." | Gateway/app sessions and long-lived connections can linger. |
| "Connector→origin TLS means origin identity is verified." | Proper CA/SAN/peer identity verification is required, not just encryption. |
| "Connector mTLS authenticates the end user." | It typically authenticates endpoints/workloads; end-user identity is a separate layer. |
| "Outbound connectors are automatically safe because no inbound Internet is open." | Connectors still hold privileges and paths to private apps; segment and protect keys. |
| "All apps need only a browser, never an agent." | SSH/RDP/TCP/UDP/legacy clients may need other gateways/agents. |
| "One HTTP 200 proves app migration succeeded." | Negative tests, real workflows, app authorization, revocation, and HA are required. |
| "HTTP 403 is definitely caused by ZTNA." | It may come from the app, API gateway, or WAF; identify the emitting hop. |
| "ZTNA permissions grant all resources inside an app." | The app still checks tenant/record/action to prevent BOLA/IDOR. |
| "Having an access policy stops DDoS." | Public edges still require capacity, WAF/rate limits, and upstream defenses. |
| "No deny logs means users were allowed." | Logs may be dropped, PEP bypassed, or connectors unmonitored. |
| "Break-glass should allow uncontrolled access." | Emergency paths must be narrow, with appropriate MFA/authz, logs, expiry, and audit. |
| "Allowing `*.internal.example TCP any` is least privilege because it's in ZTNA." | Wildcard + all-ports can be overly broad; decompose by app/host:port. |
| "All Internet→private app paths go through one proxy." | Peering, VPN, NodePorts, legacy LBs, private links, and internal routes can exist. |
| "Logging more HTTP bodies makes things safer." | Logs can leak credentials/PII, adding cost and compliance risk. |
| "ZTNA eliminates east–west network segmentation." | Workload-to-workload traffic and backend zones still require protection. |
| "Zero Trust cannot be used until apps are modernized." | Deploy per app/host while keeping managed, segmented legacy paths. |

## 29. Summary

**Application-level access instead of network-level access** shifts the **unit of authorization**, rather than merely swapping VPN clients or buying a proxy service. Under network access models, users/devices may receive **routes or connectivity** to many subnet addresses. Under **per-application ZTNA**, subjects receive **sessions only to specific applications/resources** when identity, permissions, device, and context satisfy policy. Paths to other applications are not opened merely because a user logged in.

Core principles:

1. **Resource-centric:** identify each application, host/protocol/port, or operation appropriately without granting whole subnets unnecessarily.
2. **Identity and context-aware:** rely on verified user/workload identities, MFA, device posture, and entitlements rather than network location alone.
3. **Explicit policy decision and enforcement:** distinguish PE/PA/PEP, know control-plane/data-plane locations, and measure grant/deny/revoke behavior.
4. **Origin isolation:** lock down direct-to-origin paths, including alternate DNS/IPs, VPNs, IPv6, cloud LBs, and other Kubernetes ingresses.
5. **Defense in depth:** firewalls/NetworkPolicies guard paths; app authorization guards business resources; TLS/mTLS guards channels and endpoint identities.
6. **Session lifecycle:** enforce TTLs, logout, step-up, and verified revocation, especially for long-lived SSH/RDP/WebSocket/streams.
7. **Protocol-aware deployment:** web proxies, endpoint agents, private connectors, PAM, and service meshes serve distinct needs.
8. **Measurable migration:** pilots, allow/deny tests, dependency mapping, performance, HA, break-glass, and controlled rollbacks.
9. **Observability and governance:** log policy decisions, actor/changes, app access, and origin network denies; monitor telemetry loss and review entitlements.

Within **SECURITY_NETWORK_SECURITY**, ZTNA integrates **VPN, network segmentation, firewalls, authentication, PKI, DNS, IDS/IPS, proxies, and cloud network security**. A successful deployment must prove **connectivity surfaces narrowed**, not merely showcase a new login portal. The direction is **right subject, right application, right conditions, right duration, and no bypass paths**, while keeping services available and incident investigation trustworthy.

### References and further reading

- **NIST SP 800-207 — Zero Trust Architecture:** Zero Trust principles, policy engine, policy administrator, policy enforcement point, and resource-focused access.
- **NIST SP 800-207A — A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Cloud Environments:** guidance on policy/identity-aware access in cloud-native and multi-cloud systems.
- **NIST SP 800-63 Digital Identity Guidelines:** identity proofing and authentication assurance; consult current revisions in concrete designs.
- **CISA Zero Trust Maturity Model:** identity, devices, networks, applications/workloads, and data pillars.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client, authorization server, and access token roles in OAuth 2.0.
- **OpenID Connect Core:** authentication flows, ID tokens, issuer/audience, and session-related design.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** mechanism protecting authorization code flows.
- **RFC 7519 — JSON Web Token (JWT)** and **RFC 8725 — JWT Best Current Practices:** token format, validation, and common usage pitfalls.
- **RFC 8446 — TLS 1.3:** handshake, encryption, and TLS connection protection requirements.
- **RFC 9110 — HTTP Semantics:** HTTP semantics, status codes, headers, and caching.
- **RFC 2606 — Reserved Top Level DNS Names:** `.example` and names reserved for documentation/testing.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** illustrative IP ranges, never to be used as production endpoints.
- **W3C Web Authentication (WebAuthn) and FIDO Alliance specifications:** phishing-resistant authentication and bound authentication.
- **OWASP Authorization Cheat Sheet, Authentication Cheat Sheet, and Session Management Cheat Sheet:** resource-based authorization, session management, MFA, and implementation pitfalls.
- **OWASP API Security Top 10 (2023):** BOLA, broken authentication, resource consumption, and misconfiguration risks.
- **Kubernetes Documentation — NetworkPolicy, Ingress, and Service:** workload segmentation and origin access points in container environments.
- **Official documentation of deployed ZTNA gateways/connectors, IdPs, MDM/EDR, PAM, and cloud providers:** verify protocol support, session revocation, connector permissions, backend TLS, logging, HA, regions/tiers, and product-specific limits.
