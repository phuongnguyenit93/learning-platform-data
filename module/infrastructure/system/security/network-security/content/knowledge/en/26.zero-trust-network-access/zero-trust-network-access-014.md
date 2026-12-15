# Limitations of Applying Zero Trust

A company migrates from a traditional VPN to **Zero Trust Network Access (ZTNA)**. After deployment, operations observes that users must sign in via SSO, complete MFA, pass device health checks, and only receive access to authorized applications. The company begins viewing Zero Trust as a protective layer capable of stopping nearly all internal incidents.

A few weeks later, a legitimate employee account has its login session hijacked. The attacker uses the exact permissions the employee already holds to download permitted data. Meanwhile, an API still contains a **Broken Object Level Authorization (BOLA)** flaw, and a legacy server still exposes direct access over an unremoved VPN route. ZTNA may still be operating **exactly as configured**, yet the organization still loses data.

This example highlights an important boundary: **Zero Trust is a strategy for governing trust and access, not a guarantee that every action taken by an authenticated principal is safe**. It eliminates implicit trust in network location, promotes identity and context verification, enforces least privilege, and monitors access decisions. To be effective, however, an organization must combine Zero Trust with protections across endpoints, applications, data, network infrastructure, people, and operational processes.

This lesson belongs to the **Zero Trust Network Access** chapter of the **SECURITY_NETWORK_SECURITY** module, situating Zero Trust alongside network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless security, cloud security, connection authentication, monitoring, and threat modeling.

> **Core message:** **Zero Trust does not mean “never trust anyone” or “turn on one product and become secure”**. Authorization decisions must rest on appropriate evidence, yet **evidence has limits in reliability and freshness**, and every mechanism protects only the access paths within its enforcement scope.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish between **Zero Trust strategy**, **Zero Trust Architecture (ZTA)**, and a **ZTNA product**.
2. Explain why Zero Trust **reduces certain risks** without eliminating attacks using valid identities, compromised endpoints, application flaws, or data exfiltration.
3. Identify limitations across **IdPs, MFA, device posture, continuous verification, session revocation, PDPs, and PEPs**.
4. Detect **paths bypassing the enforcement point**, especially legacy VPNs, direct origins, IPv6, cloud resources, and service-to-service connections.
5. Distinguish **access to an application** from **permission to perform actions and access individual data objects**.
6. Evaluate constraints involving **legacy apps, BYOD, OT/IoT, non-HTTP protocols, workloads/CI, and hybrid environments**.
7. Analyze **availability, performance, privacy, observability, cost, and vendor lock-in** when deploying Zero Trust.
8. Propose **compensating controls**, negative/positive test matrices, phased rollout procedures, and effectiveness metrics.

## 2. Zero Trust Is an Architectural Principle, Not a Product Box

A modern Zero Trust approach typically emphasizes:

- **No implicit trust from network location:** sharing a VPC, VLAN, or VPN IP does not automatically grant permission.
- **Explicit verification of principal and request:** identity, entitlement, device, application, context, and risk level based on verifiable evidence.
- **Least privilege:** grant only the permissions needed for the appropriate resource and action within a governed timeframe.
- **Assume breach:** design to limit blast radius, detect anomalies, revoke access, and recover.
- **Re-evaluate on new evidence:** never assume a session or device remains healthy indefinitely.

**Zero Trust Architecture (ZTA)** is how an organization integrates these principles across its entire stack: identity, endpoint, network, application, data, telemetry, and operations. **Zero Trust Network Access (ZTNA)** is a specific set of capabilities that authorizes access to applications or services per policy, typically based on identity and context.

| Layer | What Does It Solve? | What Does It Not Solve Alone? |
|---|---|---|
| **Identity / IdP** | Who signed in? At what authentication assurance? | Whether a logged-in user’s actions are legitimate business behavior |
| **Device security / posture** | Did the device report compliant signals when measured? | Guaranteeing the device has no malware or zero-day compromise |
| **ZTNA / PDP / PEP** | Who can open a path to which resource under policy? | Whether the backend has BOLA, SQL injection, or broken tenant RBAC |
| **Network segmentation / firewall** | Which L3/L4 paths can physically exist? | User identity and row-level data authorization |
| **mTLS / service identity** | Do communicating peers have verified identities/channels? | Whether the calling service is authorized for a specific business operation |
| **Application AuthN/AuthZ** | Which actions on which objects may the user/workload perform? | Protecting host devices, route bypasses, and every network layer |
| **Data security / DLP** | Classification, encryption, copy restrictions, data auditing | Absolutely stopping an authorized reader from copying data manually |
| **Detection / response** | Identifying anomalies, investigating, isolating, recovering | Guaranteeing no undetected attack is occurring |

### 2.1. Three Overstated Claims to Avoid

1. **“We have MFA, so accounts cannot be compromised.”** MFA reduces risk, yet session cookies, tokens, endpoint malware, and social engineering remain serious threats.
2. **“ZTNA is enabled, so unauthorized internal access is impossible.”** Any direct origin, VPN route, SSH path, IPv6 address, or service connection outside the PEP still needs control.
3. **“We deployed microsegmentation, so data is safe.”** If a workload is allowed to call an API and the API returns unauthorized records, network segmentation cannot inspect object-level authorization.

## 3. Limitation Analysis Framework: Know the Boundaries Before Choosing Controls

For every resource, ask:

1. **Protect:** what is the asset? API, database, SSH host, dashboard, secrets, customer data?
2. **Principal:** who requests access? User, service account, container, CI runner, IoT device?
3. **Evidence:** what identity/posture evidence exists, who issues it, how fresh is it, and can it be forged or stolen?
4. **Decision:** which component decides allow/deny/step-up?
5. **Enforcement:** does actual traffic traverse that enforcement point, including secondary paths?
6. **Blast radius:** if a valid principal is compromised, what can it do?
7. **Response:** how is abuse detected and revoked, and are open sessions terminated?
8. **Failure:** if IdP/PEP/connector/DNS/CA or telemetry fails, does the system fail closed or fail open?

~~~mermaid
flowchart LR
    SUB["User / device / workload"] --> PEP["Policy Enforcement Point"]
    PEP -->|"Access to granted resource"| APP["Application"]
    PEP -.->|"Requests decision"| PDP["Policy Decision Point"]
    PDP -.-> IDP["IdP + roles"]
    PDP -.-> POST["Posture / risk signals"]
    APP --> DATA[("Data / transactions")]
    SUB -.->|"Bypass path if unblocked"| DIRECT["Legacy VPN / direct origin / IPv6"]
    DIRECT -.-> APP
    ATT["Compromised valid identity"] -.->|"Abuses granted permissions"| SUB
    AUTH["Application AuthZ"] -.-> APP
    FIRE["Network firewall / segmentation"] -.-> DIRECT
~~~

This diagram is conceptual. Some platforms place the PDP/PEP at the endpoint client, gateway, cloud edge, or connector; packets do not all have to traverse the control plane. The essential point is that **every protected access path must actually be governed by verifiable policy**.

## 4. Limitation 1 — Properly Authenticated Identities Can Still Be Abused

**Authentication (AuthN)** proves that a person, device, or workload presented an acceptable credential. It does not prove that every subsequent action is intended by the legitimate owner or benign.

### 4.1. Common Scenarios

| Scenario | What Does the System See? | Zero Trust Limitation |
|---|---|---|
| Legitimate user signs in, then gets tricked into performing an action | Session and MFA are completely valid | Cannot infer user business intent |
| Browser hit by XSS or malicious extension | Browser cookies/session used inside an authorized environment | Does not fix browser or application vulnerabilities |
| MDM-enrolled machine controlled by malware | Valid device identity; posture may still read “compliant” | Posture signals may miss the compromise |
| Workload with mTLS cert suffers runtime compromise | Valid service identity and TLS peer | Attacker operates inside the allowed scope |
| CI token with deploy rights is leaked | Valid token/role toward the control plane | Overly broad scope still causes high impact |
| Malicious insider holding real access rights | PDP allows per policy | Requires DLP, transaction controls, dual approval |

**Practical question:** if an account authorized to read a customer table is compromised, **what is the actual limit?** If that account can export the entire table, Zero Trust eliminated unnecessary paths yet cannot stop actions already permitted.

### 4.2. Compensating Controls

- **Phishing-resistant MFA** (such as passkeys/FIDO2 where appropriate) on sensitive resources, paired with session theft defenses and browser management.
- Short-lived access tokens scoped to exact audiences/scopes and proof-of-possession where supported.
- **Least privilege by resource, action, tenant, and object**, rather than broad “employee”/“admin” groups.
- Just-in-time (JIT) access, privileged access management (PAM), and multi-party approval for risky actions.
- Behavioral anomaly detection, rate limits, transaction validation, and verified session revocation.
- EDR/endpoint hardening, patching, secrets protection, and supply-chain controls.

**There is no “zero-risk identity”.** The goal is to minimize abusable privilege, detect early, and shorten the attacker’s usable window.

## 5. Limitation 2 — MFA Does Not Protect Everything After Sign-In

MFA reduces reliance on passwords, yet is insufficient against:

- **Session hijacking:** stealing cookies/access tokens after authentication completes.
- **Adversary-in-the-middle phishing:** some MFA methods can be phished to capture live sessions.
- **MFA fatigue:** users approving anomalous push prompts.
- **Weak account recovery:** attackers compromising reset workflows, helpdesks, or backup methods.
- **Stolen device / malware:** credentials or sessions abused directly on a trusted endpoint.
- **Long-lived machine secrets:** automated systems have no interactive user to satisfy MFA on each call.

### 5.1. Risk-Based MFA Rather Than Per-Packet Prompts

MFA at login may be reused for a policy-defined duration. A sensitive operation may require **step-up** or fresher authentication. That does not mean prompting for OTP before every TCP packet or every GET request.

| Operation | Potentially Appropriate Assurance | Risk of Too Little or Too Much |
|---|---|---|
| View low-sensitivity internal app | Valid SSO session and entitlement | Broad scope still exposes data |
| Read sensitive customer data | MFA, posture, app AuthZ | Stolen tokens can still be replayed |
| Modify production permissions | JIT/PAM, step-up, dual approval | Constant re-auth prompts cause fatigue and workarounds |
| Service-to-service job | Short-lived workload identity/mTLS | Human OTP has no place here |
| Admin SSH/RDP session | Host verification, PAM/session policy | Revoking an active session may lag |

### 5.2. Limits of Bearer Tokens

If an API accepts a self-contained JWT whose `exp` has not passed, a resource server without introspection or revocation integration **may not reject the token immediately** when the IdP locks the user. Security policy must define TTLs, expiry, refresh, token binding, and revocation capabilities explicitly.

**Successful MFA does not make a session safe until logout**, especially if the browser or endpoint is compromised post-login.

## 6. Limitation 3 — Device Posture Is an Imperfect Signal

Many ZTNA systems evaluate signals such as MDM enrollment, running EDR, disk encryption, OS patching, or valid device certificates. These are valuable signals, yet carry real limitations:

1. **Latency:** MDM/EDR state may reflect telemetry from several minutes or longer ago.
2. **Visibility gaps:** EDR does not detect every attack technique, zero-day, or memory-only malware.
3. **Bypass/tampering:** privileged processes or host compromise can spoof or suppress signals.
4. **Offline/unavailable signals:** losing MDM connectivity neither guarantees safety nor proves compromise.
5. **Security ≠ compliance:** a patched, disk-encrypted laptop can still be tricked by social engineering.
6. **Privacy:** collecting excessive telemetry from personal devices raises data governance and employee trust issues.

### 6.1. BYOD, Unmanaged Devices, and External Users

A company may lack permission to install agents/EDR on contractor laptops. Blocking all BYOD may hurt operations, while giving BYOD full admin rights introduces severe risk.

Tiered options can include:

- Allowing only **low-sensitivity apps** via browser with MFA and session controls.
- Using **browser isolation/VDI** if available and appropriate for the data.
- Granting read-only or restricted features, limiting exports/downloads per app.
- Requiring **managed devices and JIT approval** for production admin, databases, or secrets.
- Monitoring sessions and expiring contractor access alongside contracts.

Not every ZTNA product includes full browser isolation or DLP. **Verify actual capabilities** before designing policies around features you do not have.

### 6.2. Posture Freshness Must Be Defined

~~~text
Device verified compliant at time T0.
Sensitive application accessed at time T1.

If T1 - T0 exceeds approved freshness threshold:
  - require posture refresh,
  - trigger step-up or remediation,
  - or deny per sensitivity/risk tier.

Never assume:
  "Compliant at T0" => "Definitely compliant at T1".
~~~

**Critical limitation:** policies may only be evaluated when opening a **new session**; unless the platform supports continuous signals and active-session enforcement, a posture change may not terminate existing connections.

## 7. Limitation 4 — “Continuous Verification” Is Not Necessarily Instantaneous

In practice, multiple components maintain independent lifecycles:

- IdP login/SSO session.
- ZTNA access grant and policy decision cache.
- Application browser cookies or access tokens.
- Existing TCP/TLS/gRPC/WebSocket/SSH/RDP connections.
- Periodically updated MDM/EDR device posture signals.
- IAM/role memberships and application authorization caches.

Disabling a user in the IdP may block **new ZTNA sessions**, yet **existing TCP connections**, unexpired JWTs, or apps using local sessions can keep running without proper revocation integration.

### 7.1. Measuring the Actual Revocation Chain

~~~mermaid
sequenceDiagram
    participant E as EDR / IdP / IAM
    participant P as PDP / policy engine
    participant G as PEP / connector
    participant A as Application / backend
    E->>P: T0→T1: user disabled or posture changed event
    P->>P: T1→T2: re-evaluate entitlement/risk
    P->>G: T2→T3: deny/restrict/revoke grant
    G-->>A: T3: terminate or block flow per capability
    A->>A: T4: end session/token/transaction per app policy
~~~

Milestones to measure: **T1−T0** (signal propagation), **T2−T1** (decision evaluation), **T3−T2** (enforcement), and time to **T4** (backend consistency). Never promise “instant revocation” without testing **long-lived sessions** and caches.

### 7.2. Tokens, Caches, and Sessions Introduce Trade-Offs

| Mechanism | Benefit | Limitation |
|---|---|---|
| Cached PDP allow decision | Lower latency and IdP dependency | Policy changes while cached entry remains valid |
| JWT access token | Verified locally by API with fewer IdP calls | Pre-`exp` revocation needs extra machinery |
| Opaque session + introspection | Central state easier to check | Extra dependency, latency, HA/caching concerns |
| Short-lived tokens | Shrinks replay window | More renewals; refresh flow must be secured |
| Push revocation events | Enables faster response | Delivery, offline clients, replay, ordering are imperfect |
| PEP drops tunnel | Revokes network path | App cookies, direct origin, or side channels may remain |
| App invalidates session | Stops business API calls | Network tunnels or other apps may stay open |

### 7.3. Design Mistakes

- Seeing a user **blocked from new logins** and concluding all prior access is revoked.
- Testing only fresh HTTP requests while ignoring **open WebSocket/SSH/RDP/DB sessions**.
- Using very long TTLs on privileged tokens without reauth or revocation.
- Using overly short TTLs everywhere, triggering **MFA fatigue** or recurring outages.

**Good designs state convergence windows explicitly**, rather than advertising a single universal re-evaluation capability across all protocols and vendors.

## 8. Limitation 5 — A PEP Cannot Protect Paths That Bypass It

This is the architectural gap that causes ZTNA deployments to fail most often. Suppose an application sits behind an SSO/MFA gateway, yet the **origin server** remains reachable via:

- Legacy public IPv4/IPv6 addresses or old Load Balancers.
- Site-to-site VPNs or remote-access VPNs pushing broad routes.
- Cloud VPC peering, transit networks, or ExpressRoute/Interconnect.
- NodePorts, secondary Kubernetes Ingress/Gateways, `hostNetwork`, or direct Pod/VM IPs.
- Management networks, SSH/RDP ports, database listeners, or internal proxies.
- A secondary API hostname/service endpoint omitted from the application catalog.

When an attacker has another path to the origin, a deny decision at the ZTNA portal **is insufficient**.

### 8.1. Bypass Path Diagram

~~~mermaid
flowchart TD
    U["Client / workload"] --> Z["ZTNA PEP: AuthN + AuthZ"]
    Z -->|"Approved sessions only"| APP["Protected app / origin"]
    U -.->|"IPv6 / public IP / legacy VPN"| LEG["Legacy route"]
    LEG -.-> APP
    FW["Cloud/host firewall, private ingress, ACL"] -.->|"Blocks direct origin path"| LEG
    APP --> AUTH["App AuthZ"]
~~~

**Compensating controls:** restrict origins to accept traffic only from verified gateways/connectors; enforce TLS peer identity on the PEP→origin hop; audit IPv4/IPv6, public/private DNS, routes, firewalls, cloud security groups, and auxiliary listeners.

### 8.2. DNS Returning a Private IP Does Not Prove Safety

A laptop resolving an app name to `10.x.x.x` proves only **a single DNS response**; it does not prove:

- The origin has no alternate public IP or hostname.
- Actual traffic traverses the policy-enforcing PEP.
- Firewalls block unintended sources.
- TLS certificates validate the intended peer.
- The app authorizes per user and tenant.

Moreover, browser DoH, split DNS, IPv6 AAAA records, cached DNS, or proxies can route traffic differently from standard diagnostic lookups.

### 8.3. ZTNA and NetworkPolicy/Firewalls Should Work Together

ZTNA grants access per user/app/session; **NetworkPolicy, SG/NSG, host firewalls, and segmentation** constrain L3/L4 reachability and protect paths lacking ZTNA clients. Neither tool is a complete substitute for the other.

## 9. Limitation 6 — Application Access Is Not Data Access

A ZTNA policy typically answers: **may this user open a path to `orders-api`?** It does not inherently know:

- Which **order IDs** the user may view.
- Whether a tenant A user may read tenant B objects.
- Who is authorized to approve wire transfers, change configurations, or delete data.
- Whether a request carries valid inputs or triggers SQL injection/SSRF.
- Whether a service may use an administrative database credential.

### 9.1. BOLA/IDOR Cannot Be Fixed by ZTNA Alone

Suppose two users are both authorized for the Orders Portal:

~~~text
User A: authorized for /orders/1001
User B: authorized for /orders/2002

ZTNA:
  Both A and B may access Orders Portal.

Application must enforce:
  A GET /orders/2002 => DENY unless A owns/is authorized for it.
~~~

If the backend checks only “is the user logged in” and returns any requested `orderId`, **a completely valid ZTNA connection still causes a data breach**.

### 9.2. Coordinating Independent Decisions

| Decision Layer | Question | Example Outcome |
|---|---|---|
| ZTNA policy | May User A reach Orders Portal? | Allow |
| TLS/mTLS | Which endpoint is communicating? | Peer verified |
| API authentication | Does User A hold a valid token for this API? | Allow |
| API authorization | May User A read order 2002? | **Deny** |
| Database role | May the app DB account access the needed table? | Role-scoped |
| Data protection | Are exports/downloads rate-limited/alerted? | Rate limit, DLP, audit |

**Never accept raw client-supplied `X-User: admin` headers** as proof of identity. If an app relies on gateway identity headers, the PEP must strip/overwrite untrusted headers and the origin must accept traffic only over verified gateway channels, or use properly signed assertions/tokens.

## 10. Limitation 7 — Legacy Applications Do Not Easily Convert to Per-App Access

Many existing applications were never built for SSO/OIDC sign-in or a client → HTTPS reverse proxy model. Examples include:

- **Client/server** apps using custom TCP protocols or hardcoded IP addresses.
- Databases with proprietary drivers and long-lived sessions.
- SSH, RDP, SMB, and non-HTTP protocols—some requiring multiple ports or reverse connections.
- Legacy middleware trusting **source IP** without its own session identity.
- Apps demanding **Kerberos/NTLM**, integrated auth, or specialized client certificates.
- Systems requiring broadcast/multicast, UDP, or proxy-unfriendly service discovery.
- Industrial/OT equipment, IoT sensors, and medical devices with long upgrade lifecycles.

**Not every ZTNA product supports every protocol.** A solution strong for web apps may be limited as a gateway for SSH, RDP, databases, SIP, UDP, SMB, or multi-connection apps.

### 10.1. Three Common Migration Patterns

| Pattern | How It Works | Weaknesses to Evaluate |
|---|---|---|
| **Browser/reverse-proxy access** | Gateway authenticates user and forwards HTTPS to app | Identity header trust, cookies, CORS, WebSockets, complex redirects |
| **Client/agent-based private access** | ZTNA client/tunnel opens paths only to permitted apps | Client compatibility, OS support, DNS/routing, offline policy |
| **Bastion/VDI/PAM** | User enters an intermediary host/environment to operate legacy apps | Session recording, clipboard/file transfer, credential injection, availability |

For apps incapable of modern AuthN/AuthZ integration, ZTNA **can narrow network reachability** yet will not make the legacy system understand per-user permissions. **Modernization, application proxies, or privilege management** may also be required.

### 10.2. OT/ICS/IoT: Availability and Safety Are Hard Constraints

In operational technology environments, operational *safety* and continuous availability can outweigh deploying agents, rotating certificates, or enforcing dynamic device policies.

Do not:

- Install ZTNA agents on unsupported PLCs/devices or without vendor certification.
- Change routes or firewalls mid-process control without failover and safety validation.
- Assume every device supports interactive browser SSO/MFA.
- Break emergency connections or approved maintenance paths without tested alternatives.

Appropriate approaches may include **segmented OT zones, industrial DMZs, protocol-aware gateways, jump hosts, PAM, allowlisted management paths, passive monitoring, and strict change control**. Zero Trust applies across verifiable protective boundaries rather than forcing interactive laptop-style MFA onto every device.

## 11. Limitation 8 — Service-to-Service, Automation, and CI Have No “User Typing MFA”

Zero Trust is not only users logging into portals. In cloud and Kubernetes environments, many requests originate from **workloads, scheduled jobs, CI runners, serverless functions, and service mesh proxies**.

These workloads require **machine/workload identities** and service-scoped permissions. Yet:

- Service accounts may receive overly broad roles.
- Static API keys may be long-lived or leaked into source, images, or logs.
- A compromised node or container can wield valid certificates/service identities.
- A compromised workload identity issuer or Kubernetes API control plane can mint fraudulent identities.
- Workload sessions may be long-lived gRPC/TCP streams rather than browser cookies.
- Automated jobs cannot respond to human OTP/push prompts.

### 11.1. Appropriate Design Alternatives

- Prefer **short-lived tokens/certificates** or attestation-based workload identities where supported.
- Constrain `principal → service → operation`; avoid shared accounts across microservices.
- Use TLS/mTLS peer verification, trust-domain governance, and certificate rotation.
- Segment Pods/nodes/VPCs with CNI NetworkPolicy or firewalls to block paths around policy engines.
- Protect secrets, image supply chains, admission control, service account token projection, and CI/CD rights.
- Enforce data/object authorization in the application even after service-to-service mTLS succeeds.

**A valid certificate proves peer identity within its issuance design**; it does not prove the calling process is uncompromised or that every request is legitimate.

### 11.2. “Break-Glass” Accounts and Automation

Administrative automation or emergency procedures sometimes must function when the IdP/PDP is down. Creating permanent exceptions or shared admin keys is dangerous. If break-glass access is required:

1. Define permitted scenarios, owner, and approval requirements.
2. Restrict resources/actions, sources, duration, frequency, and observers.
3. Capture independent, tamper-resistant, auditable logs.
4. Rotate/seal credentials per procedure and test periodically.
5. Automatically revoke the exception after the event.

**Break-glass must not be a permanent backdoor bypassing all of Zero Trust.**

## 12. Limitation 9 — You Cannot Inspect and Control Everything Inside Encrypted Channels

TLS/mTLS/SSH and encrypted tunnels protect data in transit. Yet encryption also limits **what IDS/IPS and network appliances can inspect inside application payloads**.

| Observation Method | Potentially Visible | Not Reliably Visible |
|---|---|---|
| L3/L4 flow logs | IP, port, protocol, duration/bytes, verdict | User intent, HTTP path/body, object-level AuthZ |
| TLS handshake metadata | Protocol/cert/SNI fields when observable | Plaintext payload; hostnames under ECH/QUIC or tunnels |
| Gateway/PEP access logs | Principal, app/resource ID, policy decision if known | Actions inside opaque tunnels |
| Application audit logs | User, API action, object/resource, result | Connections blocked before reaching the app |
| EDR/runtime telemetry | Process/host activity within agent scope | Behavior occurring strictly on unmanaged devices |
| DLP/CASB/browser controls | Supported upload/download and UI actions | Exfiltration via alternate channels or viewing legitimate data |

### 12.1. Trade-Offs of TLS Inspection

Decrypting and inspecting traffic at a gateway enables certain L7 controls, yet:

- The gateway becomes a **TLS termination point** capable of reading sensitive payloads.
- It requires certificate lifecycle, trust store, and private key protection.
- Apps using certificate pinning, mutual TLS, or E2E protocols may break under interception.
- Privacy laws, local regulations, personal data, and employee policies must be evaluated.
- It adds latency, compute overhead, and a failure point affecting many apps if down.

Never invoke Zero Trust as an excuse to **capture all user payloads by default**. Design telemetry around purpose, minimization, and role-based access.

### 12.2. Lack of Payload Visibility Does Not Mean Lack of Access Control

Even with opaque SSH or tunneled streams, a PEP can still govern **who may connect to which resource/protocol and for how long**. What it cannot determine on its own is **which SQL queries or business actions** the user runs after the channel opens without PAM, database auditing, or application controls.

## 13. Limitation 10 — Network Protection Does Not Replace Data Protection

An employee authorized to view customer records can still—accidentally or intentionally:

- Export a CSV containing authorized data.
- Send screenshots to external parties.
- Copy data into an unauthorized SaaS tool.
- Download files to a trusted device lacking local file controls.
- Email data or store it outside retention policies.

ZTNA restricts **entry paths into systems**, yet **cannot prevent all channels by which data leaves an application**.

### 13.1. Layers That Must Work Together

| Layer | Controls to Evaluate |
|---|---|
| **Data inventory/classification** | Which data is sensitive, which tenant owns it, where does it live? |
| **Application AuthZ** | Permissions per object/row/field and action |
| **Least privilege and JIT** | Restrict export/report/admin rights to when needed |
| **DLP/managed browser/endpoint** | Control downloads, clipboard, file transfers where supported |
| **Encryption at rest/in transit** | Protect stored and transmitted data matching the threat model |
| **Audit/UEBA** | Detect anomalous exports or access volumes under clear rules |
| **Backups/recovery** | Restore data after ransomware or erroneous changes |
| **Retention/privacy** | Limit retention duration, purpose, and viewing rights |

Never promise **prevention of all exfiltration** when a user can legitimately read the content. For some apps, blocking downloads helps; for others, a user can still photograph the screen with a phone. Select **practical controls**, measure risk reduction, and document residual risk.

## 14. Limitation 11 — False Positives and False Negatives in Risk Signals

Zero Trust often incorporates contextual signals like posture, sign-in risk, location, behavior, and session history. These signals are **never infallible**.

### 14.1. False Positives: Legitimate Users Blocked

Examples:

- Traveling employees changing networks/IPs unexpectedly.
- Temporary MDM sync lag on an otherwise healthy device.
- IdP flagging “impossible travel” due to VPN/proxy egress and inaccurate geolocation.
- Slow certificate rotation locking out valid clients.
- Risk-provider glitches forcing step-up prompts across production apps.

Consequences: lost productivity, helpdesk overload, MFA fatigue, and users seeking bypasses.

### 14.2. False Negatives: Attackers Undetected

Examples:

- Attackers operating from the legitimate user’s compromised browser/device.
- Sign-ins from familiar locations driven by local malware.
- Valid tokens replayed in environments without token binding.
- Legitimate users abusing excess privileges while telemetry looks normal.
- Posture signals lagging behind an ongoing compromise.

### 14.3. Tuning to Application Sensitivity and Evidence

A sound policy distinguishes:

- **Hard constraints:** missing entitlement, disabled account, invalid token → deny.
- **Adaptive signals:** sign-in risk, offline posture, unusual location → step-up/remediation per policy.
- **Critical actions:** firewall changes, production admin, privilege grants → extra authentication/approval.
- **Low-risk access:** avoid unnecessary friction that drives workarounds.

**Never equate a risk score with identity**, nor assume “low score” means guaranteed safety. Record decision reasons and review false positives/negatives with application owners.

## 15. Limitation 12 — Availability and Control-Plane Dependencies

A Zero Trust architecture can introduce additional dependencies:

- IdP, MFA/SSO, and federation services.
- PDP/policy engine, role/entitlement stores, and MDM/EDR posture APIs.
- PEP/gateways/connectors, service discovery/DNS.
- PKI/CA, certificate rotation, and trust bundles.
- Cloud control planes, overlay networks/tunnels, and audit pipelines.
- Application origins and local reverse proxies.

An outage in a **shared service** can disrupt many healthy applications simultaneously.

### 15.1. Both Fail-Open and Fail-Closed Have Costs

| Scenario | Benefit of Fail-Closed | Availability Risk |
|---|---|---|
| IdP unreachable for new session | Never grants access without identity proof | Users locked out even with valid passwords |
| MDM posture provider unavailable | Does not assume missing signals mean compliant | Managed/BYOD devices may be blocked |
| PDP unreachable | Blocks unapproved new grants | New sessions cannot be created |
| PEP/connector failure | Does not fall back to direct origin paths | Multiple apps may lose access |
| CA/trust bundle failure | Rejects unverified peers | New TLS/mTLS connections fail |
| Risk service outage | Refuses to skip checks on sensitive apps | More step-up prompts; clear degraded mode needed |

**Fail-closed** makes sense for privileged boundaries, yet does not always mean **killing every existing flow instantly during every outage**. Existing sessions may continue within **risk-owner-approved cache/TTL limits**. Each resource tier needs explicit policy, testing, and no expectation of 100% uptime from any single component.

### 15.2. The “Recovery Path” Problem During Outages

When the IdP or PEP goes down, SREs still need to restore service. If **every** administrative path depends on that exact broken component, recovery may become impossible.

Design a **break-glass path** that:

- Genuinely **isolates dependencies** from the failing component.
- Uses strict controls, sealed credentials, and MFA/approvals where feasible.
- Restricts sources, target resources, duration, and authorized operators.
- Undergoes periodic recovery testing and audit review.
- Never leaves a public unauthenticated admin endpoint open.

**Recovery paths must be intentional**, not unmonitored standing bypasses.

### 15.3. Required HA, DR, and Failure Testing

- Run multiple PEP/connector instances across regions/AZs where architecture and vendor support allow.
- Synchronize keys and trust bundles within appropriate protection boundaries.
- Measure **policy propagation time**, login latency, and mTLS handshakes.
- Test session behavior when connectors or policy engines restart.
- Verify consistency across distributed PEPs and policy versions.
- Run IdP/PDP/MDM/CA outage tests in the lab across both authorized and denied clients.
- Never roll back by disabling MFA or opening `0.0.0.0/0` to production apps.

## 16. Limitation 13 — Cost, Performance, and Operational Overhead May Rise

Zero Trust can lower breach-investigation costs and risk exposure, yet comprehensive deployment is not free:

| Cost Category | Examples |
|---|---|
| **Licensing / services** | User, device, app, connector, bandwidth, or tier pricing |
| **Network/data** | Gateway processing, cross-region traffic, private connectivity, egress |
| **Endpoint management** | MDM, EDR, posture integrations, agent lifecycle |
| **Identity governance** | Directory cleanup, role design, PAM/JIT, joiner/mover/leaver |
| **Engineering** | Legacy app migration, DNS, routing, certificates, protocol fixes |
| **Operations** | Helpdesk, SRE on-call, policy reviews, incident response, log retention |
| **Performance** | Proxy hops, TLS setup, session checks, identity service calls |
| **Audit/compliance** | Evidence correlation, privacy reviews, exception tracking, reporting |

### 16.1. Application Performance Impact

Adding a PEP/connector hop can affect:

- p50/p95/p99 latency, especially when hairpinned through distant regions.
- Streaming, WebSocket, gRPC, long-lived sessions, and timeouts.
- Large file uploads/downloads or multi-connection protocols.
- Split-horizon DNS, TLS termination, and mTLS/PKI compatibility.
- Mobile apps, browsers, and heterogeneous client agent versions.
- Distributed tracing context across gateways.

Never assume a universal overhead figure across solutions. Measure baselines **on real workloads in production-equivalent regions and networks**, comparing against SLOs, concurrency, peak load, and budget.

### 16.2. Complexity Is a Security Risk

Too many policy exceptions, gateway rules, agent versions, and unowned IAM roles increase:

- Config drift across regions and apps.
- Helpdesk workarounds opening allow-all network rules.
- Tokens and certificates lingering past intended lifetimes.
- Difficulty determining effective permissions.
- Delayed access revocation when employees depart.

**Zero Trust requires governance and auditable automation**, not just deploying additional products.

## 17. Limitation 14 — Vendor Lock-In and Hybrid/Multi-Cloud Environments

Vendors differ substantially in:

- Definitions of “app”, “session”, “device posture”, and “trusted user”.
- How PDPs/PEPs distribute, cache, enforce, and revoke policies.
- Supported protocols (HTTPS, TCP, UDP, SSH, RDP) and client agents.
- Integrations with cloud IAM, OIDC/SAML, MDM/EDR, PKI, and proxies.
- Audit fields, decision IDs, telemetry export, and management APIs.
- HA/multi-region design, processing locations, data residency, and privacy.
- Licensing models, quotas, connector/tunnel lock-in, and policy syntax.

### 17.1. Reducing Lock-In

1. Maintain **authoritative sources of truth** for identities, app inventories, and entitlements in systems with clear ownership.
2. Prefer open standards and supported protocols where practical, while **avoiding the assumption that vendor policies translate one-to-one**.
3. Store policy-as-code at the **resource/action/risk requirement** level, separated from vendor-specific syntax.
4. Test log/decision export and migration paths before deep coupling.
5. Architect connector deployments, DNS, and routes to avoid an irreplaceable single failure domain.
6. Across multiple clouds, validate **trust domains and federation**, never sharing broad privileges simply because group names match.

### 17.2. Shared Responsibility with Cloud/SaaS Providers

Even with a cloud-hosted ZTNA gateway, the vendor typically manages service infrastructure while the customer remains responsible for:

- User/group entitlements, MFA, and access policies.
- Connector routes, origin firewalls, DNS, and certificates.
- Device posture sources and account lifecycles.
- Logs, retention, privacy, and incident response.
- Backend application permissions, tenant data, and compliance.

**“Managed Zero Trust service” does not mean the provider configured least privilege, app AuthZ, or blocked all bypass paths on your behalf.**

## 18. Limitation 15 — Zero Trust Is Not the End of Monitoring and Incident Response

A policy can deny known unauthorized patterns, yet detection is still required for:

- Valid identities accessing resources at **anomalous rates or volumes**.
- Attackers exploiting application vulnerabilities after receiving connectivity.
- Token/session reuse, impossible travel, or endpoints suddenly losing EDR coverage.
- Changes to policies, roles, connector routes, public exposure, and break-glass grants.
- Data access exceeding baselines, object enumeration, exports, or API abuse.
- Unusual internal service-to-service traffic and cloud lateral movement.

### 18.1. What to Observe

| Data Source | Signal | Limitation |
|---|---|---|
| IdP / SSO | Sign-ins, MFA, failures, account state | Limited view into app data usage |
| ZTNA PDP | Allow/deny/step-up decisions, role, policy version | Decisions do not prove traffic traversed the PEP |
| PEP/connector | Session start/end, app route, principal, revoke | Opaque protocols conceal inner actions |
| EDR/MDM | Posture, alerts, integrity signals | Misses some malware; subject to sync lag |
| Network/firewall/DNS | Direct-origin attempts, IPv6, VPN bypass, flows | Lacks object-level user/tenant visibility |
| Application audit | User, action, resource, authorization result | May miss requests dropped upstream |
| DB/data logs | Query/export volume, actor, access anomalies | Sensitive content; requires retention controls |
| CI/IaC/cloud audit | Who changed roles/routes/policies and when | Does not show blocked traffic directly |

### 18.2. “No Anomalous Logs” Does Not Mean Secure

Missing logs can result from uninstrumented bypass paths, ingestion failures, sampling, clock skew, short retention, or unexported vendor APIs. Verify **telemetry coverage** through controlled tests and cross-check events across IdP, PDP, PEP, firewalls, and applications.

Never enable full payload logging simply for extra visibility: that risks leaking tokens, customer PII, and sensitive data. Field filtering, redaction, and strict log access controls are mandatory security measures.

## 19. Boundary and Compensating Controls Matrix

No product checklist replaces identifying **which risks remain after deploying ZTNA**. Examples:

| Limitation | How Zero Trust/ZTNA Helps | Compensating Controls | Evidence to Collect |
|---|---|---|---|
| Stolen credentials/session | Scoped apps, reauth, session grants | Phishing-resistant MFA, token PoP, EDR, app rate limits | Invalid/replayed token decisions, session revocations |
| Malware on compliant-looking device | Adds context and grant expiry | EDR, OS hardening, least privilege, transaction monitoring | Endpoint alerts, user actions, data access |
| Authorized user abusing privileges | Constrains resources and time windows | App AuthZ, dual approval, DLP, UEBA | Per-object access, export audits |
| Public origin bypass | Enforces PEP where all paths converge | Firewalls, private ingress, route controls, host hardening | External negative network tests |
| Unsupported agent/protocol | Narrows selected access paths | Bastion, PAM/VDI, segmentation, modernization | Protocol-specific test results |
| Non-instant token revocation | Re-evaluates per design | Short TTLs, introspection, event-driven revocation | T0–T4 measurements, active connection probes |
| IdP/PDP/PEP outage | Governs normal access decisions | HA, cache policy, break-glass, DR | Outage tabletop and lab results |
| Opaque encrypted traffic | Logs session and target resource | App logs, DB audits, endpoint telemetry | L7 app authorization tests |
| Compromised cloud workload | Scoped workload identity | K8s RBAC, NetworkPolicy, admission, secret managers | Effective permissions, workload flow evidence |
| OT/IoT lacking modern auth | Controls jump hosts/gateways | OT segmentation, vendor-approved safety processes | Zone configs, maintenance-session logs |
| Policy drift and lingering rights | Centralized policies and audits | IaC/reviews, access recertification, grant expiry | Config diffs, role entitlements, exception inventory |
| Vendor-specific assumptions | Centralizes access governance | Protocol standards, independent architecture inventory | Cross-platform proof, migration tests |

### 19.1. Defense-in-Depth Principle

~~~mermaid
flowchart LR
    PR["Principal / device"] --> ID["Identity, MFA, posture"]
    ID --> Z["ZTNA per-app grant / PEP"]
    Z --> NET["Network firewall / segmentation"]
    NET --> SVC["Service mTLS / API identity"]
    SVC --> AUTH["Application object-level AuthZ"]
    AUTH --> DATA["Data permissions, DLP, audit"]
    SEC["Incident response & telemetry"] -.-> ID
    SEC -.-> Z
    SEC -.-> NET
    SEC -.-> AUTH
~~~

This diagram illustrates **independent decision layers**, not a mandatory packet traversal order. In many designs, firewalls filter before the PEP; mTLS terminates between proxy and backend; apps run their own gateways. The objective is **independent, testable controls**, not adding hops blindly.

## 20. Threat Modeling: 24 Scenarios Zero Trust Does Not Fully Solve

| ID | Scenario | What Can Still Happen Despite ZTNA | Controls / Evidence |
|---|---|---|---|
| L01 | **Session hijacking** | Attacker uses cookies/tokens from an MFA-authenticated user | PoP where supported, session TTL/revocation, EDR, anomaly logs |
| L02 | **Insider misuse** | Employee exports data within granted privileges | App least privilege, DLP, volume limits, auditing |
| L03 | **BOLA/IDOR** | Valid user reads another user’s objects | Object-level AuthZ tests, backend decision logs |
| L04 | **Shared admin account** | Cannot attribute actions to a specific operator | Individual identities, PAM/JIT, session recording |
| L05 | **Stale posture** | Machine infected after compliant check | Signal freshness, risk re-evaluation, endpoint hardening |
| L06 | **MDM/EDR offline** | PDP trusts outdated posture too long | Offline fallback policy, time-bound grants |
| L07 | **Origin direct bypass** | Legacy VPN/private route skips the PEP | Firewalls/private ingress, negative origin tests |
| L08 | **IPv6/secondary public endpoint** | IPv4 blocked while AAAA/IPv6 remains reachable | Dual-stack firewalls/DNS, source-specific probes |
| L09 | **Identity header spoofing** | Client injects `X-Forwarded-User` | Strip/overwrite, trusted origin paths, signed assertions |
| L10 | **JWT audience confusion** | Token issued for App A accepted by App B | Signature/issuer/audience/scope validation |
| L11 | **JWT revocation gap** | Disabled user retains unexpired self-contained token | Short TTLs, introspection/events, active session tests |
| L12 | **Long-lived SSH/RDP** | Active connections outlive revocation | PAM/PEP termination, expiry, and session-kill tests |
| L13 | **Legacy protocol bypass** | Custom TCP app bypasses web gateway | Protocol-aware client/bastion + host segmentation |
| L14 | **Workload identity misuse** | Compromised Pod uses valid mTLS cert | NetworkPolicy, service AuthZ, K8s RBAC, token rotation |
| L15 | **OT agent incompatibility** | Adding ZTNA agent disrupts equipment | OT DMZ, vendor validation, safety sign-off |
| L16 | **IdP outage** | No authentication source for new sessions | HA, fail modes, emergency access reviews |
| L17 | **PDP/PEP policy drift** | Region A and B gateways enforce different rules | Central IaC, policy version audits, cross-region tests |
| L18 | **Overly broad policy** | “All employees → all internal apps” | Per-app entitlements, deny-by-default |
| L19 | **False positive risk** | Valid users blocked; helpdesk grants broad bypass | Risk tiers, canaries, exception TTLs, UX metrics |
| L20 | **False negative risk** | Attacker uses familiar device and location | Behavioral + app data telemetry, transaction controls |
| L21 | **Opaque encrypted protocol** | PEP cannot inspect queries or file actions | Database/app auditing, safe L7 enforcement |
| L22 | **Authorized data export** | Sensitive records downloaded legally and leaked externally | Classification, DLP, watermarking, audits, training |
| L23 | **Vendor/connector compromise** | Single gateway reaches multiple networks | Scoped connectors, privileged RBAC, HA, trust verification |
| L24 | **Forgotten emergency bypass** | Break-glass account retains standing high privilege | Time-bound approvals, audits, periodic recertification |

### 20.1. Risk Prioritization

Do not rank risks purely by how “modern” a control looks. For each item, assess:

- **Likelihood:** what preconditions does an attacker need, and what is the current exposure?
- **Impact:** does blast radius stay within one user, one app, a tenant, or entire infrastructure?
- **Coverage:** does ZTNA actually govern the path in question?
- **Detectability:** which logs record the behavior, with sufficient retention and correlation?
- **Recovery:** how fast can keys/access be rotated, revoked, or rebuilt, and at what SLO/data cost?

An **origin bypass** or **overprivileged connector** may be Priority 1 even if a dashboard shows 100% user MFA adoption. Likewise, a **BOLA flaw on a data-rich API** can outweigh missing a ZTNA client on a low-sensitivity app.

## 21. Residual-Risk Policy Model (Pseudocode, Not for Deployment)

To avoid confusing **policy intent** with **product capability**, maintain a reviewable design specification:

~~~yaml
# DESIGN PSEUDO-POLICY ONLY, NOT A ZTNA VENDOR SCHEMA.
resource:
  id: production-orders-admin
  owner: platform-operations
  dataClassification: restricted
  protocols:
    - HTTPS
  exposure:
    onlyViaApprovedPEP: true
    denyDirectOrigin: true
    verifyOriginTlsPeer: true

identityRequirements:
  user:
    source: corporate-idp
    activeAccount: required
    resourceEntitlement: required
    phishingResistantMfa: required
    recentAuthentication: required
  device:
    managedDevice: required
    postureEvidenceSource: trusted-mdm-edr
    maximumPostureAge: approved-by-risk-owner
  workload:
    allowedServiceIdentities: []

sessionPolicy:
  scope: this-application-only
  maximumDuration: approved-by-risk-owner
  inactivityTimeout: approved-by-risk-owner
  evaluateBeforeNewAccessGrant: true
  evaluateOnPostureOrPrivilegeChange: true
  revokeActiveConnection: verify-product-capability
  denyOnMissingEntitlement: true
  onIdpUnavailable: deny-new-privileged-grants
  emergencyAccess:
    requiresApproval: true
    expiresAutomatically: true
    separateFromBrokenDependency: true

applicationControls:
  validateEndUserIdentity: true
  enforceObjectLevelAuthorization: true
  requireTransactionApprovalWhereNeeded: true
  auditSensitiveExports: true

observability:
  include:
    - principal-id
    - resource-id
    - decision-reason
    - effective-policy-version
    - session-lifecycle
    - revocation-timeline
  exclude:
    - raw-access-token
    - session-cookie
    - private-key
    - customer-record-body

rollout:
  firstStage: lab-and-approved-canary
  negativeTestsRequired: true
  preserveRecoveryPath: true
  exceptionsNeedOwnerAndExpiry: true
~~~

**How to read this example accurately:**

1. Values like `approved-by-risk-owner` are **placeholders**, not safe default TTLs.
2. `revokeActiveConnection: verify-product-capability` requires **empirical proof** that your platform can terminate live connections.
3. `denyDirectOrigin` must be enforced by **real network controls**, not merely declared in a portal.
4. `enforceObjectLevelAuthorization` belongs to the backend/API/DB; ZTNA does not apply row-level checks.
5. `workload.allowedServiceIdentities` is empty here because the resource is user-facing; never assume every app is user-only.
6. Never copy this structure verbatim into Terraform, gateways, or Kubernetes: it is not an executable vendor schema.

### 21.1. Design Evidence Template

| Question | Evidence to Record |
|---|---|
| Who has access? | User/workload principals, roles, approval owner, scope |
| How far does access reach? | Resource ID, app hostname/protocol/port, actions |
| How is it verified? | IdP, MFA assurance, device attestation, auth freshness |
| Under which decision? | Policy version, allow/deny/step-up reason, event ID |
| Who enforces it? | PEP/connector ID, origin firewall rule, backend AuthZ |
| How long is it valid? | Token/decision/session TTL, idle timeout, renewal |
| What happens on revoke? | Event T0, PDP T1/T2, PEP T3, backend T4 |
| What happens on failure? | Fail policy, HA, emergency path, on-call owner |
| What limits remain? | Threat scenarios, compensating controls, accepted risks |

**Filling out this table does not prove operational correctness:** every entry must be verified against **effective configs and positive/negative tests**.

## 22. Zero Trust Limitations Test Matrix

Tests must execute strictly against **authorized accounts and environments**, avoiding access to other people’s data, real session hijacking, or production disruption. Every negative test needs a **positive control** to distinguish policy enforcement from a broken target.

| ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| P01 | Authorized employee + MFA + managed device → App A | Session granted for App A only | IdP + PDP + PEP + app logs |
| N01 | Unauthenticated user → App A | No grant created | AuthN deny and no PEP session |
| N02 | Valid SSO user with wrong role → App A | PDP/resource deny | Resource entitlement evidence |
| N03 | User authorized for App A probes App B | Denied if App B unassigned | App ID, separate decision |
| P02 | User requiring step-up completes strong MFA | Session granted only post step-up | Assurance/freshness logs |
| N04 | User abandons step-up | Denied, no privileged session | Decision reason |
| N05 | Non-compliant managed device | Denied/remediated per risk tier | Trusted posture record/timestamp |
| N06 | Stale or missing device posture | Never treated as compliant indefinitely | Freshness policy decision |
| P03 | Active contractor → low-risk wiki | Allowed to exact resource | Contractor entitlement |
| N07 | Wiki-authorized contractor probes production DB | Production path denied | PDP + firewall deny |
| N08 | Expired or wrong-audience token/cookie | Resource server/PEP rejects | Token validation reason |
| N09 | Client injects `X-User: admin` | No privilege escalation | PEP header sanitization / backend checks |
| P04 | Authorized App A user reads own data | App AuthZ allow | Object authorization log |
| N10 | Authorized App A user reads another tenant’s data | **Application AuthZ deny** | Object-level decision |
| N11 | User disabled while holding unexpired JWT | Denied within designed revocation lag | T0–T4 timeline |
| N12 | Active SSH/WebSocket session revoked | Terminated/restricted per committed capability | Active session probe |
| N13 | Client probes origin public IPv4 directly | Network deny | Firewall verdict + healthy origin control |
| N14 | Client probes origin IPv6/AAAA directly | Network deny per policy | Dual-stack route/firewall evidence |
| N15 | Client probes legacy VPN route/peering | Cannot bypass PEP | Network path test, asset inventory |
| P05 | PEP connects to origin with valid TLS peer | Authorized traffic succeeds | Valid SAN/SNI/chain and app result |
| N16 | Origin presents wrong certificate | TLS client rejects; verification stays on | TLS error logs |
| P06 | Valid workload identity → authorized service | Valid mTLS/AuthZ | Principal and service policy |
| N17 | Another service identity in same trust domain | Denied without entitlement | Service-to-service AuthZ |
| N18 | Overprivileged CI/service account deploy role flagged | Detected and narrowed per policy | IAM role audit, negative permissions |
| N19 | IdP offline in lab | No unauthorized new grants | Outage decision + metrics |
| N20 | PDP/PEP connector down | No fallback to direct origin | Fail-closed and recovery evidence |
| P07 | Approved break-glass with valid owner/TTL | Restricted access and audited | Approval, session start/end |
| N21 | Break-glass expired | Auto-revoked, no standing privilege | Expiry + revocation |
| N22 | Secondary cloud/PEP region carries stale policy | Drift detected and wrong access blocked | Policy version + regression |
| P08 | Low-risk app avoids excessive MFA prompts | Access meets SLA/UX policy | Reauth rate, user outcomes |
| N23 | Risk signal false positive during canary | Reviewed/remediated, no ad-hoc bypass | Decision appeals + policy audit |
| N24 | Traces/logs tested for raw tokens/PII | Logging policy redacts properly | Sanitized log sample |
| P09 | Policy update with canary + rollback | Valid apps stay within SLO | Success/error/latency metrics |
| N25 | Authorized user performs massive data export | DLP/app monitoring alerts or throttles where supported | Data audit, rate limits |
| N26 | Legacy TCP/UDP app outside web gateway | Compensating controls enforce boundaries | Bastion/network ACL and flow evidence |

### 22.1. Do Not Misattribute Failure Causes

- A **TCP timeout** does not prove PDP deny if the server is down or routing is broken.
- An **HTTP 403** may come from application AuthZ, WAF, PEP, or backend; verify the decision source.
- **SSO/MFA success** does not prove entitlement to an app or data object.
- A **PDP deny** does not prove the origin is unreachable over an alternate VPN.
- A **valid JWT signature** does not prove the token matches the target API, remains unrevoked, or was not stolen.
- **Disabling a user** does not prove active SSH/RDP sessions closed.
- **DNS returning a private IP** does not prove the app accepts traffic exclusively from the PEP.

### 22.2. Measuring Effectiveness Beyond Counting Agent Installs

| KPI / Metric | Meaning | Careful Interpretation |
|---|---|---|
| % critical apps with enforced per-app access | Asset coverage | Not just catalog count; requires origin bypass tests |
| % user/workload principals with least-privilege mappings | Entitlement precision | Requires real privilege and expiry audits |
| Median/p95 access grant latency | UX and performance | Break down by app/region/network |
| % high-risk sessions using appropriate assurance | Identity controls | Does not guarantee immunity to session hijacking |
| Revocation latency T0→T4 | Revocation effectiveness | Measure active sessions and legacy protocols too |
| Direct-origin paths still reachable | Bypass surface | Probe from multiple sources and dual-stack |
| Unknown/unmanaged device access attempts | Posture coverage | Signals alone do not prove any device is clean |
| Overdue policy exceptions | Governance drift | Track owner, business impact, and risk |
| App AuthZ failures / data export alerts | Data protection | Correlate against false positives and workflows |
| IdP/PDP/PEP SLO + outage results | Resilience | Some fail-closed behavior during outages matches policy |
| Audit coverage / log correlation | Investigation readiness | Missing logs do not mean zero attacks |
| Access support tickets / reauth rate | Usability | Spikes drive MFA fatigue and bypass attempts |

Metrics require baselines, owners, targets, and collection methods. **“100% of users have MFA enabled” is never a sufficient KPI to prove Zero Trust effectiveness.**

## 23. Safe Inspection: Separating Network Evidence from Identity Evidence

The commands below must run strictly on **machines or environments you own or are authorized to test**. Read-only observation commands neither open ports, alter firewalls, change identity policies, harvest tokens, nor send traffic to unauthorized targets.

### 23.1. Windows — Inspecting DNS, Routes, and Interfaces

~~~powershell
# Inspect current interfaces, DNS, and routes; makes no config changes.
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric

# .test domain is illustrative: returns answers only if lab DNS is configured.
Resolve-DnsName -Name "admin.example.test" -Type A
Resolve-DnsName -Name "admin.example.test" -Type AAAA
~~~

This output reveals IPv4/IPv6 paths and DNS resolution, yet **does not prove the PDP/PEP authenticated the right user, scoped the session properly, or that the backend protects data**. A laptop with VPN and private DNS can still rightly receive a **deny** under policy.

### 23.2. Linux — Read-Only Routing and Resolver Inspection

~~~bash
# Observe current network state without creating new access paths.
ip -br address
ip -4 route show
ip -6 route show
ip rule show

# .test names are lab placeholders, not live public services.
getent ahostsv4 admin.example.test
getent ahostsv6 admin.example.test

# If systemd-resolved is active:
resolvectl status
~~~

Some ZTNA clients use per-application proxies or tunnels, so **OS routing tables do not capture every process’s real network path**. Inspect effective client/PEP/connector configurations alongside per-app logs.

### 23.3. Inspecting TLS on a Lab Endpoint

~~~bash
# Use only with a lab TLS server you control and a valid lab CA.
# Never disable hostname/certificate verification during testing.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername admin.example.test \
  -verify_hostname admin.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -brief
~~~

This command checks **TLS peer identity** on a lab endpoint at `127.0.0.1:8443`; **it does not verify ZTNA user identity, device posture, permissions, or app AuthZ**. If no lab TLS server is running, it will fail—never “fix” that by setting `verify=false`.

### 23.4. Read-Only Commands Cannot Verify All of Zero Trust

Checking DNS, routes, or TLS **cannot confirm**:

- The ZTNA client actually traversed the PEP.
- The PDP authorized the right user, resource, and action.
- Device posture assertions are MDM/EDR-signed and fresh.
- Sessions/grants carry TTLs and revoke properly.
- The origin has no bypass paths.
- The application blocks BOLA or unauthorized data exports.

For ZTNA, essential evidence resides in **IdP sign-in logs, PDP decision logs, PEP/connector session logs, endpoint posture, network/firewall evidence, and application audits**. Management APIs and CLI queries are **vendor-specific**; never invent a “generic” CLI check and treat it as policy proof.

## 24. Risk-Based Implementation Instead of Rip-and-Replace

### Step 1 — Build Inventory and Data-Flow Diagrams

Catalog apps, APIs, SSH/RDP/databases, cloud assets, OT/IoT, users, service accounts, DNS, ingress/proxies, VPNs/routes, public/private addresses, and data sensitivity. Identify app owners and tasks requiring permissions.

**Reviewable output:** a `principal → resource → action → protocol → security tier` table covering both target and legacy access paths.

### Step 2 — Choose High-Value, Controllable Boundaries and Measure Baseline

Start with a few owned **web applications** with IdP integration, standard protocols, and clean rollback. Baseline login latency, sign-in success rates, app SLOs, helpdesk tickets, rule exceptions, and existing network paths.

Avoid picking all production SSH/databases or safety-critical OT gear for an initial pilot without dedicated designs.

### Step 3 — Standardize Identity Lifecycle

- Connect IdP, federation, contractor directories, PAM, and role ownership.
- Enable risk-appropriate MFA, favoring phishing-resistant methods on critical resources.
- Eliminate shared accounts, overly broad roles, and non-expiring API keys.
- Standardize joiner–mover–leaver processes and test real-world role changes.

**A ZTNA policy cannot compensate for broken directory groups** if it trusts those groups for entitlement decisions.

### Step 4 — Design Posture and Privacy Boundaries

Define device tiers (managed, BYOD, partner, IoT), attestation sources, freshness limits, offline behavior, and minimal required telemetry. Tailor policies by sensitivity; avoid demanding full telemetry from personal devices by default.

### Step 5 — Eliminate Origin Bypasses with Network Layers

Route ingress through controlled connectors/gateways; enforce firewalls, private endpoints, segmentation, DNS, and origin TLS; close out legacy public IPv4/IPv6 addresses, old VPNs, peerings, and secondary listeners.

**Only after negative tests prove bypasses cannot be used** can you claim the app is PEP-protected across those paths.

### Step 6 — Apply Per-App Authorization and Session Lifecycles

Specify user/role, device, action, risk, TTL, step-up, and revocation conditions. Backends continue enforcing app AuthZ. Verify long-lived sessions, IdP outage/degraded modes, and cached grants.

### Step 7 — Design Compensating Controls for Non-ZTNA Systems

For SSH/RDP/DB/legacy/OT, use bastions/PAM/VDI, network segmentation, protocol-specific gateways, host firewalls, and supported logging. Document **accepted risks**, owners, and review dates rather than hiding apps from the inventory because they lack ZTNA agent support.

### Step 8 — Canary, Positive/Negative Tests, and Audits

Deploy to a constrained set of users, subnets, and apps. Run the Section 22 matrix against both authorized and denied clients, healthy origin controls, IPv4/IPv6, regional PEPs, and active revocation.

### Step 9 — Roll Out with SLOs and Rollback

Set halt thresholds: sign-in failure rate, p95 login latency, app 5xx, helpdesk escalations, token refresh errors, policy drift, connector health, and session revocation latency. Rollback must **restore availability without reopening uncontrolled public bypasses**.

### Step 10 — Recertification and Long-Term Operations

Periodically review roles, contractor access, policy exceptions, posture coverage, origin paths, connector privileges, break-glass grants, certificate rotations, and backups/DR. Revoke permissions once no longer needed.

## 25. Incident Response When Zero Trust Is Still Bypassed or Abused

If unauthorized data exfiltration occurs while the ZTNA dashboard shows valid sessions, **do not immediately conclude “ZTNA didn’t work”**. Classify the failure point:

~~~mermaid
flowchart TD
    A["Suspicious access detected"] --> B{"Did the real session traverse the PEP?"}
    B -->|"No"| BY["Inspect origin bypass, VPN/routes, cloud public endpoints"]
    B -->|"Yes"| C{"Did IdP/PDP verify and allow the right identity?"}
    C -->|"No"| ID["Inspect token validation, identity/header spoofing, policy drift"]
    C -->|"Yes"| D{"Is the principal or device compromised?"}
    D -->|"Likely"| SEC["Isolate endpoint, revoke sessions/tokens, investigate"]
    D -->|"Unclear"| E{"Is app AuthZ/tenant/resource enforcement sound?"}
    E -->|"No"| APP["Contain BOLA / business logic / data permissions"]
    E -->|"Yes"| DATA["Investigate export permissions, misuse, and data telemetry"]
    BY --> OUT["Collect evidence + shrink blast radius + remediate"]
    ID --> OUT
    SEC --> OUT
    APP --> OUT
    DATA --> OUT
~~~

### 25.1. Response Runbook

1. **Scope:** identify principal, device, session, app, token/credential, host, tenant, and data objects.
2. **Collect evidence:** IdP events, PDP/PEP decisions, connector flows, EDR alerts, app/DB audits, and cloud/VPN/host firewall logs with synchronized timestamps.
3. **Contain:** disable/restrict the compromised principal, revoke grants/tokens as supported, terminate active sessions, isolate compromised hosts, and block direct origin paths.
4. **Check lateral movement:** inspect other apps accessible to the user/service account, VPN/peering routes, and cloud IAM roles.
5. **Reduce standing access:** tighten app/DB authorizations, rotate credentials, and review group memberships and JIT approvals.
6. **Recover:** clean endpoints/apps, perform controlled cert/token rotation, verify BOLA fixes, and validate firewall paths.
7. **Verify:** re-run positive/negative tests, measure session revocation latency, and review app data logs.
8. **Post-incident review:** update threat models, policy-as-code, observability, exception reviews, training, and SLOs.

Never require logging raw cookies, passwords, access tokens, or private keys to prove identity; correlation IDs, policy decision IDs, and issuer/audience validation results are generally safer and sufficient.

### 25.2. Separating Availability Incidents from Access Bypass Incidents

| Type | Indicator | Priority |
|---|---|---|
| **Identity outage** | Valid users cannot sign in; IdP unavailable | HA / degraded mode / break-glass per policy |
| **Policy regression** | Valid apps denied after policy push | Diff and narrow rollback; never open allow-all |
| **Origin bypass** | Client reaches app directly despite PEP deny | Lock down routes/firewalls; investigate exposure |
| **Credential compromise** | Valid token/session with anomalous behavior | Revoke, rotate, EDR, app audit |
| **Application AuthZ flaw** | User enters portal and reads wrong tenant | Fix backend object-level checks; scope exposure |
| **Data misuse** | Bulk export using real permissions | DLP, volume limits, approvals, incident response |

Each category demands the **right owning team**: IAM, network/platform, endpoint, app engineering, SOC, DBA, or OT safety. Zero Trust does not eliminate clear accountability.

## 26. Case Study Exercise: ZTNA Works as Configured, Yet Data Still Leaks

**Hypothetical scenario:** an enterprise runs three services:

- **Sales Portal:** HTTPS app placed behind a ZTNA gateway with employee SSO and MFA.
- **Reporting Database:** runs on a VM previously reached via network-wide VPN, not yet fully migrated.
- **Payment Service:** internal mTLS API between workloads, called by the Orders service.

Policies in effect:

- `sales` employees may reach the Sales Portal with a managed/compliant device.
- DBAs receive JIT access to the Reporting Database from a bastion.
- The Orders workload holds a valid mTLS identity to call the Payment API.

One day, three findings emerge:

1. A sales user signs in legitimately and views numerous orders because `GET /orders/{id}` fails to check ownership.
2. When that user is disabled, an active WebSocket session stays open while a self-contained JWT access token has not reached `exp`.
3. A contractor laptop over the legacy remote VPN connects directly to the Reporting Database over IPv6, bypassing the ZTNA gateway.

### 26.1. Boundary Analysis

| Finding | Broken/Missing Boundary | What Did Zero Trust/ZTNA Do Correctly? |
|---|---|---|
| Viewing unauthorized orders | **Application object-level AuthZ** | Granted portal entry to a user with the matching role |
| WebSocket stays open after disable | **Session revocation / long-lived connection handling** | Blocked new ZTNA sessions without dropping the existing one |
| Valid JWT past disable | **Token lifecycle / resource server revocation** | IdP disabled the user, yet the API still trusted self-contained tokens |
| Contractor reaches DB over IPv6 VPN | **Origin bypass / network segmentation** | ZTNA PEP gated cataloged apps, yet was not on this path |
| Orders mTLS to Payment | **Workload peer identity** | Verified the calling service, not business-action validity |

### 26.2. Questions

1. Why was valid MFA login insufficient to protect `GET /orders/{id}`?
2. Which permissions must be enforced at **ZTNA**, and which **inside the application**?
3. How do you measure the interval from account disablement until PEP and app block all active sessions?
4. If a JWT is validly signed and unexpired, what mechanisms allow an API to enforce early revocation?
5. Why does adding a deny rule in the ZTNA portal fail to block the legacy IPv6 VPN path?
6. Which layers should be added to protect the Reporting Database while preserving emergency maintenance?
7. Does mTLS authenticating the Orders service prove Orders should initiate arbitrary payment transactions?
8. Design three positive and five negative tests specifying source, target, expected decision, and evidence.
9. Analyze a fail-closed outage that disrupts legitimate access and how to recover without weakening policy.
10. Pick at least three **measurable KPIs** to track remediation effectiveness.

### 26.3. Suggested Answers

- The API must authenticate the user and **verify per-object/tenant ownership**. ZTNA granting access to the Portal does not substitute for `orderId` authorization.
- On user disablement, correlate **IdP event → PDP decision → PEP revocation → application session/token state**, measuring T0–T4 across WebSocket/TCP connections and token refreshes.
- Self-contained JWTs may require short TTLs, introspection, session denylists, or event-driven revocation depending on architecture; never promise instant revocation without integration.
- The database needs dual-stack firewall/IPv6 rules blocking direct VPN origin paths, or migration behind a protocol-appropriate **bastion/PAM/connector** with JIT and audit.
- mTLS authenticates the **workload peer**; the Payment API still requires service-level authorization, idempotency, business validation, and data permissions.
- Positive tests: authorized sales user reads owned order; DBA uses JIT via bastion to DB; valid Orders service calls Payment. Negative tests: sales reads another tenant’s order; disabled user cannot renew; WebSocket closes within SLO; contractor over IPv6 VPN cannot reach DB; unentitled workload calling Payment is denied.
- KPIs can include **% origin bypass paths closed**, **p95 revocation latency**, **% critical apps with object-level AuthZ tests**, **% exception grants expiring on schedule**, or **policy-related availability incidents**.

## 27. Checklist: Applying Zero Trust with Realistic Expectations

- [ ] Distinguished between **Zero Trust strategy**, **ZTA**, and a **single ZTNA product**.
- [ ] Identified applications, data, user/workload identities, protocols, owners, and trust boundaries.
- [ ] Never treated “internal VPN IP”, “MFA succeeded”, “MDM compliant”, or “valid certificate” as proof an entire session is safe.
- [ ] Every app/resource enforces least-privilege entitlements rather than using an `all-employees` group everywhere.
- [ ] Mitigations exist for post-MFA session/cookie/token theft, not only password compromise.
- [ ] JWT issuer/audience/signature/expiry/scope are validated, with revocation suited to the risk tier.
- [ ] IdP, ZTNA, TCP/TLS, and application sessions are distinguished with clear TTL/renewal/revocation rules.
- [ ] Active-session revocation latency (WebSocket, SSH/RDP, DB) is measured where protocols apply.
- [ ] Device posture relies on trusted sources, defined freshness, and explicit offline/missing policies.
- [ ] BYOD/contractor policies avoid excessive telemetry collection and deny production admin access.
- [ ] The PEP sits in front of all protected paths, and origins accept traffic only from verified gateways/connectors.
- [ ] Negative tests cover public/private IPv4, IPv6, DNS, legacy VPNs, peerings, host/network paths, and auxiliary listeners.
- [ ] TLS server peer identity is verified on both client→PEP and PEP→origin hops; `verify=false` is never used.
- [ ] Backends ignore self-asserted identity headers unless authenticated/overwritten by a gateway across a trusted boundary.
- [ ] NetworkPolicy, cloud SG/NSG, host firewalls, IAM/RBAC, and segmentation complement ZTNA.
- [ ] Applications enforce object/tenant AuthZ, input validation, business controls, and DB least privilege.
- [ ] Workload identities and CI tokens are narrowly scoped, rotated, and decoupled from unsuitable human MFA flows.
- [ ] Legacy/OT/IoT/non-HTTP apps are evaluated for protocol support and compensating controls.
- [ ] Plans exist for encrypted/opaque streams whose payloads gateways cannot inspect.
- [ ] Data classification, DLP, or app-level controls align with export/copy risks.
- [ ] Risk scores, geo, and device signals are not treated as infallible; false positives/negatives are measured.
- [ ] IdP/PDP/PEP/MDM/CA outages are tested to confirm real fail-open/fail-closed behavior.
- [ ] Emergency/break-glass access has bounded scope, approval, TTL, audit, and independence from the failing dependency.
- [ ] Latency, CPU, network/data processing, licensing, and helpdesk overhead are measured.
- [ ] Policy-as-code, versioning, reviews, exception inventories, owners, and expiry enforcement are in place.
- [ ] Avoided complete lock-in to proprietary semantics or single connectors without HA/migration plans.
- [ ] Audits correlate IdP, PDP, PEP, endpoint, firewall, app, and DB events without exposing bearer tokens, cookies, or unnecessary PII.
- [ ] Positive/negative tests include valid and invalid sources, healthy target controls, and proof at the right enforcement points.
- [ ] Tracked app coverage, open bypass counts, p95 revocation, SLOs, policy drift, and data AuthZ anomalies.
- [ ] Implemented canaries, rollback, runbooks, incident response, and periodic reviews.
- [ ] Documented residual risks: **valid identities can be abused, telemetry is imperfect, and policies apply only along enforced paths**.

**Takeaway:** **The greatest pitfall in Zero Trust is not a missing dashboard toggle, but mistaking the scope of an access decision for the security of the entire system.** ZTNA can decide **who may open a session to which app under what conditions**; it does not prove on its own that **the user’s intent is benign, the device can never be compromised, data is authorized per object, old sessions were terminated, or every access path passes through the PEP**. Sound architecture combines **trustworthy identity and posture, application/data checks, segmentation and origin hardening, telemetry, real revocation, HA, and verified operational procedures**. The goal is to **reduce and govern residual risk**, never to declare “absolute security”.
