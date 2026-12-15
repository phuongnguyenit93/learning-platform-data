# Verifying Identity Before Every Access Session in Zero Trust Network Access

A remote employee needs to access an internal order management system. In a traditional network model, once the laptop connects to the VPN successfully, the device may have network routes to multiple internal subnets or servers, even though the person only needs to use one application. Suppose that after entering the VPN, an application token is stolen or the laptop transitions from a secure state to non-compliant with policy. **How long should previously granted access continue, and who has the authority to revoke it?**

**Zero Trust Network Access (ZTNA)** addresses part of this problem by designing access **based on identity, device, context, and the specific resource**, rather than treating presence on an "internal" network as proof of trustworthiness. Before establishing **a protected access session**, the system must verify the subject's identity, evaluate policy conditions, and open only the necessary path to the target application. During the session, policy can be re-evaluated over time or upon events when supported by the system.

This lesson belongs to the **Zero Trust Network Access** chapter of the **SECURITY_NETWORK_SECURITY** module: mastering network defense layers from segmentation, firewalls, VPN, IDS/IPS, and connection authentication to securing DNS, wireless networks, and cloud infrastructure; knowing how to analyze traffic, model threats, monitor intrusions, and build secure network architectures. The focus of this lesson is **verifying identity before every access session** and the relationship between *authentication*, *authorization*, *session establishment*, *continuous assessment*, and *revocation*.

> **Principle:** **Never grant an access session to a resource merely because a device is on the corporate network, has a VPN IP, or logged in successfully earlier.** Decisions must rely on verified identity, permitted entitlements at evaluation time, and session security conditions. **"Never trust, always verify" does not mean re-entering a password or MFA for every TCP packet.**

## 1. Learning Objectives

After this lesson, you can:

1. Explain **pre-session identity verification** in ZTNA and distinguish **authentication, authorization, and session management**.
2. Distinguish **user, device, workload, and application identities**, and identify authoritative evidence sources for each.
3. Describe the architecture of **Identity Provider (IdP), Policy Decision Point (PDP), Policy Enforcement Point (PEP), Policy Administrator**, and protected resources.
4. Explain **SSO, OIDC/OAuth 2.0, SAML, MFA/passkeys, and device posture**, along with their limitations.
5. Explain **pre-session evaluation, mid-session re-evaluation, timeout, renewal, revocation, and step-up authentication**.
6. Analyze how to prevent **session hijacking, token replay, header spoofing, trusted-machine abuse, and cross-tenant access**.
7. Design policies by **principal + resource + action + posture + context**, without relying solely on network or IP address.
8. Distinguish ZTNA from VPN, network segmentation, API gateway, mTLS, service mesh, and application authorization.
9. Build positive/negative tests, telemetry, runbooks, and safe migration procedures.

## 2. What does "before every access session" mean precisely?

The word **session** has multiple meanings in networking and identity, so context must be aligned:

| Concept | Object/scope | What is verified? |
|---|---|---|
| **TCP connection** | A transport connection to IP:port | TCP handshake does not authenticate user identity |
| **TLS session/connection** | TLS-protected connection, potentially with resumption | Server identity; sometimes client if mTLS |
| **IdP login/SSO session** | Login session with the identity provider | User authentication evidence, MFA, IdP session |
| **ZTNA access session** | Permission from a subject to an application resource per policy | Identity, entitlement, device/context, and allow/deny decision |
| **Application session** | Cookie/token and business state at the application | User permissions, app session, CSRF/session controls |
| **HTTP API request** | Individual API call | Token/credential, scope, and resource authorization by design |

**"Verify before every access session"** typically means: **before the PEP allows establishing an access session to a protected resource, there must be a policy decision based on sufficiently fresh identity and context**. Depending on the system, a ZTNA session can span many HTTP requests or TCP connections; it does not necessarily require the user to complete MFA for every request.

Examples:

- An employee logged into the IdP at 09:00 with MFA; at 09:10 they open a sensitive admin application. ZTNA still needs to **evaluate permission for that application** and authentication freshness, rather than letting them through automatically because SSO is still valid.
- At 09:20, the machine is detected as no longer policy-compliant. Depending on ZTNA integration capabilities, the system may **deny new sessions**, require additional verification, or **revoke active sessions**.
- At 09:25, the employee requests access to a different application. A **separate access decision is required for the second resource**, rather than inferring from the first session that the person can access every system.

### 2.1. Three distinct conditions

1. **Authentication (AuthN):** proves who the requesting subject is or whose credential they possess.
2. **Authorization (AuthZ):** what that subject **is allowed to do on which resource** at this time.
3. **Session enforcement:** how access is permitted, time-bounded, monitored, renewed, and **cut off** when conditions expire.

An IdP returning **"user logged in"** does not mean the finance application approved **"transfer funds from customer account X."** ZTNA and the application must separate the two decisions.

## 3. Why is "being inside the internal network" not trustworthy enough?

Network-location-based access models have several limitations:

- An internal device infected with malware can use open network paths.
- A laptop with a valid VPN IP may still be controlled by an unauthorized user or a stolen token.
- NAT, proxies, VDI, cloud workloads, and hybrid networks mean **IPs do not stably map to user identities**.
- A contractor group may only need one API, yet a VPN might route them to an entire subnet.
- Users change roles, leave, or end contracts; IP-based ACLs are difficult to revoke by identity.
- Old login sessions can persist after posture changes if not rechecked or revoked.

~~~mermaid
flowchart LR
    subgraph OLD["Overly broad trust model"]
      V["User + VPN"] --> N["Internal network"]
      N --> A["Application A"]
      N --> B["Application B"]
      N --> C["Admin subnet"]
    end
    subgraph NEW["ZTNA intent"]
      U["User / device"] --> P["Identity + policy enforcement"]
      P -->|"Only approved routes"| APP["Authorized application"]
      P -.->|"No automatic grant"| OTH["Other applications"]
    end
~~~

The diagram depicts the **access-control goal**; it does not claim every VPN opens the entire network or every ZTNA product is secure by default. A VPN can be combined with segmentation, MFA, and per-app policies; ZTNA can also be misconfigured as allow-all.

## 4. Identity entities in a session

Do not collapse all identity into a single `username` field.

| Identity / evidence | Question | Possible evidence sources | Limitations |
|---|---|---|---|
| **User identity** | Who is making the request? | IdP/SSO, directory, MFA/passkey | Valid accounts can still be compromised |
| **Device identity** | Which device is connecting? | MDM enrollment, device certificate, TPM-bound key | Machine cert does not prove a legitimate user is acting |
| **Device posture** | Does the device meet current requirements? | EDR/MDM signals, OS patch, disk encryption | Signals can be delayed, missing, or spoofed if source is untrusted |
| **Workload identity** | Which service/process initiated the connection? | ServiceAccount, mTLS certificate, SPIFFE ID | Workload credentials can still be abused |
| **Application identity** | Which target resource is being called? | App catalog, service ID, FQDN, certificate | FQDN/IP alone does not prove app owner |
| **Session identity** | Is this an issued and still-valid session? | Signed/opaque session, policy version, device binding | Tokens/sessions can be stolen if poorly stored/managed |
| **Risk context** | Are there anomaly signals or step-up needs? | Account alerts, impossible travel, posture drift, network signals | Risk score is an indicator, not identity |

A secure access decision typically relies on **multiple factors from verified sources**. Conversely, a client sending `X-Device-Compliant: true` or `X-Employee: admin` on its own **is not** trustworthy evidence.

### 4.1. Identity differs from location

- **Corporate IP** is a property of a network point; it can be shared by many users and changed via NAT.
- **Username** can be an unverified claim if taken merely from an HTTP header.
- **JWT** can carry signed claims, but issuer, audience, signature, validity, and usage context must be validated; it does not prove the device is safe.
- **Client certificate** proves the connecting party possesses the corresponding private key during the handshake; access still requires policy.

### 4.2. Contractor and privileged account identities

Contractors may need access to one application for the duration of a contract, while operations staff may need SSH/RDP/DB access during an on-call shift. The two cases should use **separate policies** for resource, role, strengthened authentication, posture, and session duration.

**Do not turn "has a corporate account" into allow-all internal apps.** Permissions should align with roles/duties and be reviewed during joiner–mover–leaver events.

## 5. ZTNA architecture: PDP, PEP, IdP, and application

A reference architecture typically separates the **policy decision component** from the **policy enforcement component**. This aligns with the Policy Engine / Policy Administrator / Policy Enforcement Point model in Zero Trust approaches.

~~~mermaid
flowchart LR
    USER["User + managed device"] --> CLIENT["Browser / ZTNA client"]
    CLIENT --> PEP["Policy Enforcement Point / connector / gateway"]
    PEP -->|"Only granted sessions"| APP["Private application"]
    PEP -.->|"Access decision"| PDP["Policy Decision Point"]
    PDP -.-> IDP["IdP / SSO / MFA"]
    PDP -.-> MDM["MDM / EDR posture signals"]
    PDP -.-> ENT["App entitlement / roles"]
    PDP -.-> RISK["Risk / session context"]
    PDP -.->|"Grant / deny / re-evaluate"| PEP
    APP -.-> AUTH["Application AuthN/AuthZ / audit"]
~~~

### 5.1. Responsibility of each component

| Component | Primary responsibility | If compromised |
|---|---|---|
| **IdP** | User authentication, sign-in conditions, IdP session | Can falsify the source of truth for identity |
| **PDP / policy engine** | Aggregates identity, entitlement, context to emit allow/deny/step-up | Can grant improper access across many applications |
| **Policy administrator / session broker** | Establishes/revokes access paths per decision (product-dependent) | Can create out-of-policy sessions if permissions are broad |
| **PEP / gateway / connector / agent** | Intercepts before access, permits only granted flows, monitors and terminates as needed | Can bypass policy or become an entry path to origin |
| **Device posture provider** | Supplies device state signals | Can cause wrong decisions if signals are spoofed/stale |
| **Application** | Business and data authentication/authorization | Object-level AuthZ flaws even when ZTNA is right |
| **Audit/telemetry** | Logs policies, decisions, sessions, revocation events | Hard to investigate and detect abuse if missing |

**The PEP must sit on the actual path to the protected resource.** A policy existing on a dashboard while users can still reach the origin IP/FQDN directly via another firewall/peering path is a **bypass**.

### 5.2. Control plane and data plane are not identical

Depending on the vendor:

- The user may log in through a cloud identity service.
- An internal PEP/connector forwards data traffic to the application.
- The PDP/console may reside in a cloud service or an enterprise-operated cluster.
- Sessions may use HTTPS reverse proxies, tunnels to private apps, or clients/agents for TCP apps.

Do not assume **every data packet** traverses the PDP or cloud control plane. The PEP typically **enforces an issued decision** in the data plane, with mechanisms to recheck per policy.

## 6. Lifecycle of a ZTNA access session

A typical session may transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Authenticated: Verify user/device/workload
    Requested --> Denied: Invalid identity
    Authenticated --> Evaluated: PDP evaluates entitlement/context
    Evaluated --> Denied: Policy not satisfied
    Evaluated --> StepUp: Additional MFA/approval needed
    StepUp --> Evaluated: Additional auth succeeded
    StepUp --> Denied: Failure / timeout
    Evaluated --> Granted: Allow decision
    Granted --> Active: PEP establishes access session
    Active --> Reevaluate: TTL / event / posture change
    Reevaluate --> Active: Still satisfies policy
    Reevaluate --> Restricted: Conditions degraded
    Reevaluate --> Revoked: Entitlement lost / high risk
    Active --> Expired: Session or inactivity timeout
    Restricted --> Revoked: Policy requires cutoff
    Revoked --> [*]
    Denied --> [*]
    Expired --> [*]
~~~

This is a **conceptual model**, not a mandatory state machine in every product. Some ZTNAs lack a `Restricted` state or immediate revocation of open TCP sessions; some only update policies upon reconnect or token expiry. **Actual capabilities must be tested.**

### 6.1. Phase A — Request and authentication

The user selects `orders-admin.example.test` in a portal, browser, or client. The system must verify a valid principal:

1. Select a corporate-approved IdP/trust federation.
2. Verify authentication form (password + MFA, passkey/FIDO2, or policy-compliant method).
3. Check account status: active, locked, disabled, application access rights.
4. Check whether the IdP session is fresh enough and whether step-up/reauthentication is needed.
5. Verify device identity/posture when required by policy, avoiding trusting self-asserted client claims.

Checks may use an **active SSO session** instead of prompting for a password again. What matters is that **the accepted authentication evidence has reliability and freshness suited** to the accessed application.

### 6.2. Phase B — Authorization and context

The PDP evaluates at minimum:

- Authenticated principal `user:employee-123`.
- Group/role/entitlement for the `orders-admin` resource.
- Requested action: open app, SSH to host, call API, or open console.
- Whether the device is managed/verified or BYOD; EDR and disk encryption when required.
- Risk signals: anomalous login, non-compliant device, expired IdP session.
- Time/location conditions if policy has grounds; **never rely solely on IP geolocation** to verify identity.

Outcomes can be **Allow**, **Deny**, or **Step-up/Require remediation**, depending on the product model.

### 6.3. Phase C — PEP establishes the access session

Only when policy permits does the PEP grant **a path to the approved resource**, with attributes:

| Session attribute | Purpose |
|---|---|
| Random/unpredictable Session ID | Log correlation, duration management; never use predictable session IDs |
| Authenticated user/service principal | Know whom the session was granted to |
| Device binding/posture reference if supported | Bind or check device context |
| Resource/application ID | Open only the right resource |
| Authorization scopes/actions | Least privilege, avoid opening whole subnets |
| Issued time, expiry, idle timeout | Bound session length |
| Risk level/assurance | Dictate MFA/reauth requirements or specific policies |
| Policy version/decision ID | Trace why the session was granted |
| Revocation handle when supported | Lock/close the session when conditions change |

**This does not mean the PEP replaces application AuthZ.** For an order-reading API, ZTNA allows entry to `orders-api`, but the backend must still check which **specific orders** the user may read.

### 6.4. Phase D — Monitoring, re-evaluation, and revocation

Triggers for re-evaluation can include:

- IdP session is too old for the application's assurance level.
- Token/access grant reaches expiration.
- MDM/EDR reports the device is no longer compliant or has been offline too long.
- User is locked, changes groups, leaves the organization, or the account is suspected compromised.
- Unusual location/network change accompanied by other risk factors.
- Access pattern indicates privilege abuse or anomalous data extraction.
- Application policy changes to allow only a different environment/tenant.

Depending on system support, outcomes may be prompting for fresh MFA, restricting rights, denying new sessions, **closing open sessions**, or waiting until the next evaluation cycle. Never promise **real-time revocation** if the PEP does not receive events or cannot terminate connections.

## 7. "Verify explicitly" is not "authenticate every packet"

Distinguish **frequency** and **granularity** of decisions:

| Timing | What should be evaluated | Execution example |
|---|---|---|
| At IdP login | User authentication, MFA, sign-in risk | Passkey, conditional access |
| When opening a new app | Per-resource entitlement and session assurance | PDP allow/deny before PEP |
| Accessing sensitive functions | Step-up and application-level AuthZ | MFA for account changes, transaction approval |
| Every API request | Token validity, scopes, tenant/object permissions | Gateway + backend AuthZ |
| When session needs renewal | TTL, posture, account state, authorization | Token refresh + policy re-evaluation |
| On risk events | Revoke/restrict if platform supports | Account disable, EDR noncompliance, CAE-like event |
| On logout or expiration | Session invalidation and cleanup | Close session, revoke credentials per capability |

**Multiple layers can verify concurrently** without forcing repetitive user interaction. For example, the browser holds an HttpOnly/Secure SSO cookie, the PDP holds a short-lived decision cache, and the API enforces token validity/authorization; these mechanisms serve **distinct decisions**.

### 7.1. Authentication freshness

A login session from yesterday **is not necessarily sufficient** for privileged admin operations today. Policies may require:

- Recent MFA/passkey within a defined time window.
- Appropriate identity assurance level.
- Device holding valid compliance evidence.
- Session re-verification when accessing high-risk resources.

Time limits should not be a single "ZTNA standard" number applied to every app. Choose based on **data classification, risk, IdP/PEP capabilities, legal requirements, and usability**, then test in practice.

### 7.2. Block all sessions when the IdP loses connectivity?

If the IdP/PDP is temporarily unavailable, the system must have a **degraded-mode/failure policy**:

- Do not issue **new sessions** if identity/policy cannot be verified as required.
- Existing sessions may continue within **designed TTL/cached decisions**, if approved for that resource.
- Privileged resources may choose stricter **fail-closed** behavior.
- Never use availability as an excuse to bypass the PEP and open the direct origin.

**Fail-closed requires proper context**: if all access is blocked during an IdP outage, critical apps may lose availability. Policy design must document **security–availability trade-offs**, governed break-glass procedures, and exception termination conditions.

## 8. Identity Provider, SSO, OIDC, and MFA

### 8.1. IdP provides identity, while ZTNA decides resource access

The IdP authenticates users, manages groups, enforces MFA, and issues assertions/tokens to client applications or gateways. However, **membership/claims do not automatically grant all permissions**: the PDP or application must properly map groups/roles to **resources/actions**.

One IdP can serve multiple applications. A user with a valid SSO session is still denied access to the database console if they lack entitlement or fail posture requirements.

### 8.2. What roles do OIDC, OAuth 2.0, and SAML play?

| Mechanism | Appropriate role | Common confusion |
|---|---|---|
| **OpenID Connect (OIDC)** | Identity layer on OAuth 2.0, supporting login and ID tokens | **ID tokens are not implicitly access tokens for all APIs** |
| **OAuth 2.0** | Authorizes clients to use access tokens with resource servers | APIs must verify token issuer/audience/scope, not merely token presence |
| **SAML 2.0** | Federation/SSO via signed assertions in many enterprise apps | Assertions have lifetime, audience, recipient, and signature to verify |
| **WebAuthn/FIDO2 passkeys** | Strong user authentication with strong phishing resistance when properly deployed | Does not replace per-resource authorization or device posture |
| **MFA via push/OTP** | Adds evidence of an extra factor possessed by the user | Carries phishing, MFA fatigue, and adversary-in-the-middle risks depending on method |
| **mTLS client certificates** | Authenticates endpoint/workload/device at the TLS channel | Does not prove the user is authorized to act on a business resource |

**OIDC/OAuth 2.0 do not "encrypt the network path"**; HTTPS/TLS is still required for transport and tokens. **SAML is not a way to directly authenticate every TCP connection.** ZTNA products can use these protocols at the identity layer and then issue separate sessions/tunnels.

### 8.3. OIDC Authorization Code + PKCE in browser-based clients

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant U as User / browser
    participant C as Client / ZTNA gateway
    participant IDP as OIDC IdP
    participant POL as PDP
    participant APP as Protected app
    U->>C: Open protected application
    C-->>U: Redirect to IdP (state, PKCE, nonce as applicable)
    U->>IDP: Login / MFA per policy
    IDP-->>C: Authorization code via valid redirect
    C->>IDP: Code exchange + PKCE verifier (and client auth if needed)
    IDP-->>C: Tokens/claims per granted permissions
    C->>POL: Validated identity + device/context + resource
    POL-->>C: Allow/Deny/Step-up
    opt Allow
        C->>APP: Access granted app only
        APP-->>U: Response after app AuthN/AuthZ
    end
~~~

This is a **conceptual diagram**, not a complete OAuth/OIDC configuration. In production deployments:

- Validate **authorization code**, `state` to prevent CSRF/login response confusion, PKCE, and `nonce` when required by the OIDC flow.
- Verify ID token **signature, issuer (`iss`), audience (`aud`), expiration (`exp`), nonce, and required claims** per OIDC.
- For access tokens, the resource server must verify **the token is intended for itself**, scopes/permissions, expiry, and accepted status; JWT and opaque tokens follow different verification workflows.
- Never place access tokens in URL queries or logs, and do not treat an unvalidated raw `email` claim as a trusted identity.
- Use fixed/allowlisted redirect URIs; avoid open redirects, token leakage, and placing client secrets in public applications.

### 8.4. Phishing-resistant MFA and session hijacking risks

MFA reduces account takeover risk, but **it does not always prevent tokens/cookies from being stolen after login**. Adversary-in-the-middle attacks can steal session artifacts when authentication methods and app session handling are weak.

Additional defense layers:

- Prefer **phishing-resistant MFA** for sensitive privileges when supported by deployment.
- Bound lifetimes, check session assurance, and step-up on sensitive actions.
- Use `Secure`, `HttpOnly`, `SameSite` cookies appropriately for browser sessions; enforce CSRF protections where needed.
- Minimize token exposure, script injection, XSS, and exposure in browser/local storage.
- Consider **proof-of-possession/device-bound** tokens or mTLS-bound tokens if the ecosystem supports them and protects private keys.
- Monitor anomalous use and enable session/token revocation per platform capabilities.

## 9. Device posture: supplemental signal, not self-asserted identity

Posture criteria often include:

| Signal | Goal | Limitations to remember |
|---|---|---|
| Device enrolled in MDM | Know the device is managed | Does not mean the current user is authenticated |
| EDR healthy / recent check-in | Reduce endpoint compromise risk | Telemetry can lag or be offline |
| Disk encryption enabled | Reduce data exposure if machine is lost | Does not prove absence of malware |
| OS patch level | Reduce known vulnerability exposure | Does not prove absence of zero-days |
| Screen lock / device key | Limit use when unattended | Does not replace user MFA when needed |
| Device certificate / TPM key | Proves possession of device identity | If attacker controls device, they can still use local credentials |
| Jailbreak/root detection | Risk signal for mobile clients | Can be bypassed; do not trust unconditionally |
| Managed browser / application | Limit token/data exposure | Protects only paths actually traversing the managed browser/app |

**Never trust posture sent by an HTTP client via arbitrary headers.** The PDP should fetch signals from **authenticated, integrity-protected sources**, along with capture timestamp, status, and confidence.

### 9.1. Unmanaged devices (BYOD)

A policy might allow BYOD to access **low-risk apps via browser isolation/remote desktop or restricted sessions**, while forbidding direct connections to databases or production environments. This is an **organization-specific risk decision**; not every ZTNA requires installing agents/MDM on every device.

If BYOD cannot provide trustworthy posture, policy can require **step-up, read-only access, session recording, data loss controls, or deny**, depending on data and tool support.

### 9.2. Posture changing mid-session

For example, MDM records a laptop changing from "compliant" to "non-compliant." To react properly:

1. The system must **receive the change signal** within an acceptable delay.
2. The PDP applies policy to the **affected session/resource**.
3. The PEP enforces **session closure, privilege reduction, or reauth** per capability.
4. **Audit** records the re-evaluation time, enforced action, and user impact.

A solution that checks posture **only at login** and ignores the next 8 hours should not be described as full "continuous verification."

## 10. Policy precision: from network access to specific applications

### 10.1. Auditable policy model

Each policy should clearly specify at least five data groups:

~~~text
Policy decision = f(
  subject identity,
  target resource,
  requested action / session type,
  device and workload security posture,
  time/risk/assurance context
)

Outcomes:
  Allow + specific constraints
  Deny + reason/category
  Step-up / Remediate + additional requirements
~~~

Do not use the formula to assume the system has an **absolutely accurate risk score**. Every signal source has differing reliability, freshness, and failure modes; decisions require a policy version and owner.

### 10.2. Sample per-application policy matrix

| Principal | Resource | Additional conditions | Expected decision |
|---|---|---|---|
| Sales employee | Orders portal | Valid MFA, active account | Allow exact portal and app permissions |
| Sales employee | Production DB | Even after SSO/MFA | Deny without DB entitlement |
| On-call DBA | Production DB | Managed device, step-up, JIT approval | Allow time-/protocol-limited session |
| Contractor | Dev wiki | Within contract period, MFA | Allow approved application |
| Contractor | Production admin console | No production privileges | Deny |
| Workload `orders-api` | Payments API | Verified service identity, proper scope | Allow service-to-service per policy |
| BYOD without posture | Console with sensitive data | Fails posture | Deny or use approved alternative access |
| Disabled user | Any new session | Account revoked | Deny; handle active sessions per runbook |

**Each row is a policy requirement, not automatically a system configuration.** Applications must enforce object-level authorization even after ZTNA admits the user to the portal.

## 11. An end-to-end example: granting an administrative access session

Suppose an operations engineer needs to access `admin.ops.example.test` over HTTPS, while SSH/RDP is opened through a separate channel. The system has:

- IdP linked to directory with MFA/passkeys.
- MDM/EDR providing verified posture of the admin device.
- PDP evaluating `production-admin` rights, risk events, and JIT requirements.
- PEP/gateway with a private path to the app/host in the management zone.
- Application continuing to enforce role, resource, and audit checks.

### 11.1. Decision flow

~~~mermaid
flowchart TD
    R["Session request to admin.ops.example.test"] --> A{"Identity verified by IdP?"}
    A -->|"No"| DENY["Deny + audit"]
    A -->|"Yes"| ENT{"Has entitlement/role for this resource?"}
    ENT -->|"No"| DENY
    ENT -->|"Yes"| POS{"Device posture meets requirements?"}
    POS -->|"No"| FIX["Remediation or deny per policy"]
    POS -->|"Yes"| RISK{"Auth assurance / risk acceptable?"}
    RISK -->|"No"| MFA["Step-up MFA / JIT approval"]
    MFA --> RISK
    RISK -->|"Yes"| G["PDP issues scoped session grant"]
    G --> PEP["PEP permits exact app/protocol and monitors"]
    PEP --> APP["Application AuthZ + audit"]
    APP --> RE["Re-evaluate on TTL / risk / revocation event"]
    RE -->|"Access lost"| CLOSE["Terminate session / deny renewal"]
~~~

At each step, identify **where the trusted source data resides**. For example, production admin rights must come from trusted identity governance/PAM/approvals, not a user-supplied `role=admin` query parameter.

### 11.2. What does "success" mean?

Not merely HTTP 200:

1. The gateway **never opens the origin directly** prior to a policy grant.
2. The session records clear **user principal, resource ID, device context, and expiry**.
3. Access paths from unauthorized sources are blocked **at the right PEP**.
4. A valid principal with the wrong role is **denied**.
5. A disabled account or expired session cannot continue creating/renewing out-of-policy access.
6. The application still rejects unauthorized actions despite a valid ZTNA session.
7. Logs record the right actor and decision without logging secrets/session tokens.

## 12. How does ZTNA differ from traditional VPNs?

| Comparison axis | Network-based VPN (traditional config) | Application/session-based ZTNA |
|---|---|---|
| Access unit granted | Typically tunnels/network routes/subnets | A specific application/service/resource per policy |
| Trust signals | VPN auth, device cert, network ACL if any | Identity, entitlement, device/context, risk, session |
| Blast radius on user compromise | Depends on segmentation; can be broad if whole subnets routed | Can be narrower if per-app access and origin are truly locked |
| Verification before access | Before VPN tunnel; apps may check further | Before every access session to a protected resource |
| Re-evaluation | Varies by VPN/vendor and IAM integration | Aims for continuous/adaptive, but actual capability must be verified |
| Legacy protocols | Usually passes broad IP/TCP/UDP | Varies by vendor/client/connector support for HTTP/TCP/SSH/RDP |
| App AuthZ | Still required | Still required |
| Monitoring | VPN sessions, firewall flows, app logs | Identity/resource/session decisions + network/app logs |

**A VPN is not inherently insecure**, and **ZTNA is not automatically Zero Trust** if configured to:

- Give every user the entire application catalog.
- Fail to verify identity sources and device posture.
- Leave direct origin access open.
- Lack least privilege or app AuthZ.
- Fail to re-evaluate when roles/accounts are revoked.

ZTNA may use **VPNs, overlays, mutual TLS, or tunnels** as underlying transport; the distinction lies in **making access decisions by identity and resource**, not merely port or protocol type.

## 13. Session tokens, cookies, and revocation capabilities

**The post-authentication weak point** is session artifacts. A system can verify a user thoroughly at the start yet still suffer session hijacking if tokens/cookies leak and can be reused from another device.

### 13.1. Bearer tokens vs. proof-of-possession

| Credential type | How it proves | Risks / limitations |
|---|---|---|
| **Bearer access token** | Anyone holding a valid token can use it within token scope | If stolen, can be replayed until expired/revoked per mechanism |
| **Opaque session ID** | Server/gateway looks up stored session state | Must protect ID, check expiration, and revoke on server |
| **Signed JWT access token** | Resource server verifies signature/claims | Self-contained; immediate revocation is not automatic without extra mechanisms |
| **mTLS-bound access token** | Token bound to client certificate/key per profile | Must verify both token binding and certificate properly at resource server |
| **DPoP-bound token** | Client proves key possession via DPoP proof per request per profile | Mitigates certain replay attacks but does not save a compromised client; must check proof and replay |
| **Browser cookie session** | Browser sends cookie; server/gateway identifies session | Requires Secure/HttpOnly/SameSite, CSRF/XSS/session fixation protections |

**Do not claim there is a single token binding standard usable across all ZTNA products.** mTLS-bound tokens and DPoP have specific use cases and protocol requirements; evaluate client support, key protection, session resumption, and integration limits.

### 13.2. Proper JWT validation is more than Base64 decoding

A gateway/resource server receiving a JWT must verify:

- Signature using an **allowlisted algorithm** and keys from a trusted issuer; never accept `alg=none`.
- `iss`, `aud`, `exp`, `nbf`, and policy claims per protocol.
- Safe `kid`/JWKS lookup and key rotation; never fetch public keys from arbitrary token-specified URLs.
- Whether `scope`/`roles` apply to the **exact resource/action**.
- If the token carries `cnf` or proof-of-possession binding, verify **actual proof of possession**.
- Revocation/session state or risk signals if the architecture requires rejection prior to `exp`.

**Reading a JWT payload** is not signature verification. An API that merely decodes claims and trusts `role=admin` has an authentication/authorization vulnerability.

### 13.3. Revocation can be slower than expected

Suppose an account is disabled at 14:05, but an API uses self-validating JWTs with 30 minutes remaining. Without a mechanism to receive revoke events, perform introspection, or check a session denylist, the API may accept the token until expiration.

| Mechanism | Advantages | What must be managed |
|---|---|---|
| Short-lived access tokens | Limits useful window of leaked tokens | Must have secure refresh/reauth |
| Server-side opaque sessions | Revocable via session store | Needs HA, consistency, cache invalidation |
| Token introspection | Resource server can query current status | Adds dependency and needs timeout/cache policy |
| Revocation events / CAE-like integration | Can push account/risk signals to PEP | Does not guarantee all apps/connections drop immediately without integration |
| Gateway terminates session | Cuts PEP path to app by scope | Direct origin paths or out-of-PEP sessions may persist |
| Credential/key rotation | Limits reuse of compromised credentials | Requires rollout, active-session handling, and incident response |

**Every session** must have an explicit expiration/re-evaluation model. When claiming "instant revocation," verify with real tests: **are already-open WebSocket, SSH, RDP, or long-lived DB sessions actually closed within the target latency?**

### 13.4. Browser sessions: common mistakes

Do not:

- Put session IDs/tokens in URL queries, Referer headers, or client logs.
- Treat a surviving cookie as sufficient proof the account is still active.
- Use client-provided user/device headers as a trusted principal.
- Automatically elevate privileges simply because the URL is `/admin` or the request came from a corporate IP.
- Let refresh tokens live indefinitely without rotation/reuse detection where context demands.

Enforce **session regeneration** after authentication-level changes, clear logout/timeouts, secure cookie attributes, appropriate CSRF protections, per-request app AuthZ, and measures keeping tokens out of untrusted channels.

## 14. Per-app access and origin protection: more than a portal policy

A critical threat is **access paths bypassing the PEP**:

~~~mermaid
flowchart LR
    U["Untrusted client"] -->|"Identity & posture"| PEP["ZTNA gateway / PEP"]
    PEP -->|"Allow after PDP decision"| APP["Private application"]
    U -.->|"Direct IP / old VPN route"| ORI["Origin listener"]
    ORI --> APP
    FW["Firewall / private ingress"] -.->|"Must DENY bypass"| ORI
~~~

If an app retains a public IP/FQDN or peering route that callers can use to reach the origin directly without traversing the PEP, PDP denials at the portal **are insufficient**. Therefore:

1. Require a **private ingress/connector** or firewall restricting the origin to accept traffic only from authenticated sources/tunnels.
2. Distinguish **user ↔ PEP** and **PEP ↔ origin**: both hops must protect TLS/identity by design.
3. Never automatically trust `X-Forwarded-User` from clients; the origin trusts only **headers overwritten by the PEP over an authenticated channel**, or validates tokens/assertions by design.
4. Legacy VPN paths, split-horizon DNS, IPv6, direct LoadBalancers, admin SSH/RDP, and cloud private endpoints must be inventoried.
5. Testing **PEP denies while origin remains directly reachable** is a crucial negative test.

### 14.1. DNS, SNI, and TLS peer identity

ZTNA often relies on application hostnames. Ensure:

- DNS returns the right target from the **right source network**; distinguish corporate resolvers, browser DoH, split DNS, and public DNS.
- The TLS certificate of the **actual endpoint the client meets** is valid for the hostname; never disable certificate/hostname verification.
- Connectors/gateways connecting to the origin also verify server identity, not just trust private IP addresses.
- If TLS terminates at the PEP, the backend needs a protected **PEP → app** channel and trustworthy identity metadata.
- If using passthrough/tunnels, clearly specify which layer **inspects HTTP requests/user claims**.

**Identity cannot replace TLS**, and private DNS/IP alone does not prove the app is the exact resource requested by the user.

### 14.2. SSH, RDP, and non-HTTP applications

Not every ZTNA session is browser HTTPS. For SSH/RDP/database clients:

- The PEP must support the corresponding **protocol and session establishment**, via agent/tunnel or bastion.
- Identity/posture decisions can grant access to **a specific host/service:port**, rather than an entire IP range.
- SSH host keys or server certificates and RDP server authentication must still be verified.
- Accounts/roles on the target still carry their own permissions; a ZTNA allow does not create DB/SSH accounts or privileges.
- Session recording/command restrictions, JIT/PAM, or step-up can be applied to privileged resources when supported by the product.
- Revoking **new** access and terminating **established long-lived TCP sessions** are two different problems; both must be tested.

### 14.3. Service-to-service identity does not use human MFA

A backend microservice calling another API does not have a human sitting at a screen entering an OTP. For workload-to-workload traffic:

- Use service accounts/workload identities/certificates with credential issuance and rotation.
- mTLS (e.g., service mesh/SPIFFE-related patterns) can verify peers.
- PDP/PEP or service authorization engines evaluate `workload principal → target service/action`.
- Do not bake static, non-expiring admin API keys into images just to "log in" per session.
- Application data permissions must still be checked independently.

The principle **verify identity before access** applies to workloads too, though the **object-appropriate authentication mechanism** differs from human MFA.

## 15. Decision caching and performance: balancing against freshness

If the PDP had to call the IdP, MDM, entitlement store, and risk service **for every HTTP request** without caching, latency and dependency coupling could be very high. ZTNA can use session grants or cached decisions for a bounded duration.

| Strategy | Benefits | Risks |
|---|---|---|
| Fresh decision on every app launch | Resource-explicit, limits implicit trust | Auth/policy overhead |
| Short-TTL cached decisions | Reduces latency and PDP load | Permission changes may not reflect immediately |
| PDP checks on every API request | Faster reaction for risky actions | Availability and performance dependency; unnecessary for all actions |
| Push revoke events | Reduces revocation latency if PEP receives and enforces | Delivery/ordering/offline gaps |
| Risk-based session reauth | Focuses MFA where needed | Risk signals have false positives/false negatives |
| Break-glass sessions | Preserves operations during emergencies | Needs approval, narrow scope, short TTL, special audit |

### 15.1. Both long and short sessions carry trade-offs

- **Sessions too long:** when a user changes roles, leaves, or suffers device compromise, permissions linger too long.
- **Sessions too short:** employees must reconnect constantly; IdP/PDP outages can halt business.
- **MFA prompted too frequently:** causes fatigue, increasing the chance users ignore prompts or seek weaker workarounds.
- **Caches without invalidation/revocation:** policy looks updated immediately while active sessions persist.

No single TTL/MFA frequency fits every resource. Use **risk tiers**, UX/SLO, regulatory requirements, and real revocation latency testing.

### 15.2. Access session differs from application session

A ZTNA access grant can expire while the application cookie remains valid. Closing the PEP path **does not automatically invalidate** the app session, and conversely, logging out of the app may not terminate tunnel permissions. Align policies:

1. On logout, do both the gateway and application need separate revocation?
2. When a user is disabled, which components receive the event?
3. If an app cookie is stolen, can the PEP block requests from an invalid device?
4. While the ZTNA session remains valid, does the backend enforce authorization **per request**?

**Never assume two separate session stores share revocation semantics simply because they share IdP SSO.**

## 16. Telemetry: proving a session was verified

An access log showing only `sourceIP` and `destinationIP` is usually **insufficient** to verify ZTNA. At minimum, capture:

| Group | Suggested fields | Use |
|---|---|---|
| **Identity** | Verified principal ID, auth method/assurance, IdP tenant | Identify whom access was granted to |
| **Device** | Pseudonymous device ID, posture status + timestamp | Verify device context |
| **Resource** | App/resource ID, protocol, hostname, approved port | Verify per-app scope |
| **Decision** | Allow/Deny/Step-up, reason category, policy ID/version | Explain the decision |
| **Session** | Secret-free session ID, start/expiry/end reason | Correlate lifecycle |
| **Revocation** | Event type, event time, decision time, enforcement time | Measure actual revocation latency |
| **Network** | Trusted peer/source, PEP/connector ID, origin path | Detect bypass or wrong connector |
| **Application** | User role/tenant, API AuthZ result, request ID | Distinguish gateway allow from app allow |
| **Risk** | Normalized risk category/score, signal freshness | Investigate step-up, posture drift |
| **Operations** | Policy deploy version, approver, change ticket | Trace policy drift |

### 16.1. What should NOT be logged?

- Raw passwords, passkeys/private keys, MFA one-time codes.
- OIDC authorization codes, ID/access/refresh tokens, session cookies.
- Unnecessary PII or detailed device fingerprints.
- Full request/response bodies containing payment data, user profiles, or secrets.

Audits require read-access restrictions, encryption at rest, retention, and purpose limits per policy. For abuse investigation, use **correlation IDs and policy decisions** rather than storing bearer tokens.

### 16.2. Measuring latency from detection to enforcement

To evaluate claims of "continuous verification," measure:

~~~text
T0: Device is marked non-compliant in EDR/MDM.
T1: PDP receives the signal (or fetches it on re-check).
T2: PDP computes new decision (deny/restrict/re-auth).
T3: PEP applies policy and blocks/closes access session.
T4: App confirms no unauthorized requests are served.

Relevant actual latencies:
  T1 - T0: signal propagation
  T2 - T1: policy evaluation
  T3 - T2: enforcement / revocation
  T4 - T3: application session consistency
~~~

Without measuring these milestones in practice, never commit to **immediate revocation**.

## 17. Threat modeling: 22 risk scenarios

| ID | Threat | Scenario | Control / evidence |
|---|---|---|---|
| Z01 | **Trusting network location** | Having VPN IP grants access to all apps | Per-resource PDP/PEP, deny direct origin |
| Z02 | **SSO login treated as app authorization** | User with IdP account accesses admin app | Per-resource entitlement/role checks |
| Z03 | **Token/cookie replay** | Attacker reuses leaked session artifact | Token storage, TTL, PoP binding if supported, revoke |
| Z04 | **MFA phishing/fatigue** | User approves unexpected push or gets OTP-phished | Phishing-resistant MFA, risk signals, and awareness |
| Z05 | **Spoofed device posture** | Client sends `X-Compliant: true` | Trusted MDM/EDR attestation, ignore client headers |
| Z06 | **Stale device compliance** | Machine loses EDR but session persists | Signal freshness, re-evaluation, expiry |
| Z07 | **Wrong audience/issuer token** | Access token for another app is accepted | Issuer/audience/signature/scope validation |
| Z08 | **Revoked JWT still accepted** | Local verification checks only signature/`exp` | Short TTL, introspection/revoke events |
| Z09 | **PEP bypass via origin** | App retains public listener/direct VPN route | Firewall/private ingress, direct-path negative tests |
| Z10 | **Overly broad group rights** | New employee gets full app catalog | Least privilege, access reviews, JIT/PAM |
| Z11 | **Role change not reflected in session** | User changes department while old grant persists | Entitlement sync, renewal/revoke policy |
| Z12 | **SSO/MFA passed but app BOLA** | User accesses API and reads another tenant's data | Object-level application AuthZ |
| Z13 | **PEP trusts client headers** | Request with `X-User: admin` bypasses policy | Strip/overwrite headers, token verification |
| Z14 | **PDP/IdP outage fails open** | Loss of identity source bypasses auth | Approved degraded-mode, fail-closed for high-risk |
| Z15 | **Session not actually terminated** | Account disabled yet SSH/RDP remains open | Active-session revocation tests, connection termination |
| Z16 | **Accumulated service account risk** | Workload identity uses long-lived admin tokens | Short-lived workload identities, scoped permissions |
| Z17 | **Valid device infected with malware** | EDR compliant at T0, process compromised at T1 | Endpoint protection, posture updates, app AuthZ, anomaly detection |
| Z18 | **DNS/TLS identity confusion** | PEP forwards to wrong origin or unverified cert | Trusted DNS, TLS peer validation, app catalog mapping |
| Z19 | **ZTNA connector over-privileged** | One connector reaches every subnet/tenant | Network segmentation, connector-specific allowlists |
| Z20 | **Multi-tenant app mis-mapping** | One identity enters another app/tenant | Per-tenant resource IDs, app AuthZ, tests |
| Z21 | **Logs leak credential/session data** | Audit logs contain raw cookies/tokens | Redaction, retention, RBAC, secret scanning |
| Z22 | **Policy drift / forgotten exceptions** | Break-glass grant lives indefinitely | Config versioning, expiry, approvals, audit and cleanup |

### 17.1. Prioritizing by blast radius

A **user with a stolen token** can be bounded by token scope, session expiry, and device binding if enforced. A **compromised PDP/PEP admin** can alter policies across many users/resources, creating a larger blast radius. An **origin bypass** can nullify the entire policy system even when the IdP functions normally.

Prioritize protecting the **control plane and mandatory path through the PEP**, while scoping identities/roles and verifying application permissions.

### 17.2. Three questions when modeling each threat

1. What does the adversary control: **network, user credentials, browser cookies, device, workload, or policy management**?
2. Does the allow decision happen at the **IdP, PDP, PEP, gateway, or backend application**? Are there bypass paths?
3. What evidence proves policy was enforced **before the session**, **during the session**, and **after revocation**?

Answer along the actual execution path rather than merely listing product names like "ZTNA + MFA + EDR."

## 18. Session monitoring and incident troubleshooting

| Symptom | Possible cause | Isolation method |
|---|---|---|
| User completes SSO login but cannot enter app | Missing entitlement, PDP deny, failing posture | IdP event + PDP decision reason |
| Compliant laptop prompted for step-up | Resource risk tier, auth freshness, or risk signal | Policy ID, assurance, requested action |
| Gateway allows, app returns 403 | Application authorization/tenant role | App logs, verified identity propagation |
| Public path closed, yet one client still enters | Alternate bypass path, IPv6, old VPN/peering | Origin firewall/routing, source-specific tests |
| IdP outage blocks user access | Session renewal, IdP/PDP fail-closed, cache expiry | IdP health, decision cache, grant TTL |
| Disabled user still has active SSH | Active-session termination not working | PEP revoke event, TCP session state |
| API reports invalid token | Issuer/audience/key rotation/expiry/clock skew | Token validation reason, JWKS/IdP config |
| Endless login loop | Redirect URI, SSO cookie, state/nonce, browser policy | OIDC logs, cookie/site rules |
| Unusual spike in MFA prompts | Password spray/MFA fatigue, overly short reauth TTL | IdP risk, policy change, user reports |
| Only BYOD encounters errors | Posture policy/agent requirements or browser support | Device class, compliance decision |
| App fails in only one region | Different connector/backend/DNS/TLS certificate | PEP ID, region, certificate/route |
| Logs do not identify who was allowed | Untrusted forwarded headers, audit config | Identity headers, token checks, PEP logs |
| Web page loads but sensitive action fails | App-level step-up/transaction AuthZ | App decision logs |

### 18.1. Runbook for revoking a compromised user or credential

1. Confirm which principal/credential/session is affected and the application scope.
2. Lock/restrict the account per IdP/IAM procedure; revoke grants/tokens where supported by the platform.
3. Instruct PDP/PEP to **re-evaluate or terminate active sessions**, not just deny new logins.
4. Check all **direct origin/VPN/remote admin sessions** outside ZTNA.
5. Rotate compromised tokens/certificates/keys; inspect apps and data for signs of abuse.
6. Record the timeline from **detection → policy decision → enforcement → backend denial**.
7. Restore with least privilege after fresh authentication, device check, and security incident closure.

**Do not log a user out of one application and assume all other ZTNA, IdP, and TCP/RDP sessions were revoked.** Verify each system's lifecycle.

## 19. Illustrative policy-as-code: granting only the needed session

An enterprise can document requirements in a **product-agnostic policy model** before translating them into ZTNA vendor syntax, IdP Conditional Access, gateways, PAM, and applications.

~~~yaml
# PSEUDO-POLICY for design review.
# NOT a deployable schema for any ZTNA vendor.
protectedResource:
  id: orders-admin
  hostname: admin.ops.example.test
  protocol: HTTPS
  environment: production
  sensitivity: high

accessPolicy:
  defaultDecision: DENY
  subjects:
    allowedRoles:
      - oncall-operations
  authentication:
    trustedIssuer: corporate-idp
    requirePhishingResistantMfa: true
    requireRecentAuthentication: true
  device:
    requireManagedDevice: true
    requireTrustedDeviceIdentity: true
    requireFreshCompliantPosture: true
  context:
    denyDisabledAccounts: true
    stepUpOnElevatedRisk: true
    requireTimeBoundApprovalForPrivilegedActions: true
  session:
    scope: this-resource-only
    expiresAt: configured-by-risk-owner
    idleTimeout: configured-by-risk-owner
    evaluateOnNewSession: true
    reevaluateOnRiskOrPolicyChange: true
    terminateOnRevokeWhenSupported: true
  enforcement:
    requirePePOnEveryApprovedPath: true
    denyDirectOriginAccess: true
    verifyOriginTlsHostname: true
    stripUntrustedIdentityHeaders: true
  application:
    requireUserAndObjectAuthorization: true
    auditPrivilegedActions: true
  operations:
    logDecisionWithoutSecrets: true
    owner: security-platform
    exceptionRequiresApprovalAndExpiry: true
~~~

**Reading this properly:**

- `requireRecentAuthentication: true` needs a **concrete freshness definition** for that resource; a raw boolean cannot be used as-is on a real system.
- `requireManagedDevice` is a policy choice for **sensitive resources**; not every BYOD user must be blocked from every application.
- `terminateOnRevokeWhenSupported` is a **capability testing requirement** for the gateway/agent; do not assume it exists automatically.
- `expiresAt: configured-by-risk-owner` is an intentional placeholder reminding you to set an approved TTL. Do not copy this YAML into production.
- `denyDirectOriginAccess` must be **realized by firewall/route/connector policies**, not merely toggled in a portal.
- `requireUserAndObjectAuthorization` is a backend requirement, not a ZTNA feature automatically enforced on individual data records.

### 19.1. Secret-free decision example

~~~json
{
  "request": {
    "subject": "user-pseudonym-42",
    "resource": "orders-admin",
    "action": "open-access-session",
    "device": "managed-device-pseudonym-07"
  },
  "evidence": {
    "idpAuthenticated": true,
    "mfaAssurance": "phishing-resistant",
    "devicePosture": "compliant-and-fresh",
    "resourceEntitlement": true,
    "riskLevel": "normal"
  },
  "decision": {
    "result": "ALLOW",
    "scope": "orders-admin-only",
    "policyVersion": "reviewed-policy-v3",
    "sessionLifetime": "per-approved-policy"
  }
}
~~~

This is **illustrative data**, not a real audit log. Never store raw access tokens, MFA proofs, device private keys, or session bearer IDs in decision records.

### 19.2. How should decisions handle missing data?

| Missing signal | Low-sensitivity resource | Privileged resource |
|---|---|---|
| No fresh device posture | May require remediation or limited session per policy | Typically deny/require managed device per risk |
| IdP temporarily unresponsive | Valid TTL sessions may continue if approved | Do not issue new grants if unverifiable |
| Missing entitlement | Deny | Deny |
| Origin certificate unverified | Do not open unsafe path; report config error | Fail closed and alert |
| Risk service delayed | Use explicit signal-freshness policy | Do not treat stale data as indefinitely healthy |

No one-size-fits-all rule applies to every organization, but **missing evidence must never silently become an implicit allow** for sensitive resources.

## 20. Identity and session test matrix

The following cases use **owner-authorized lab accounts, devices, and applications**. Never execute them against production users without consent or attempt to hijack another person's session.

| ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| P01 | Active user, right role, valid MFA/posture → orders portal | Grant session to exact resource | IdP + PDP/PEP log, policy version |
| N01 | Unauthenticated user | Do not create session to protected app | AuthN deny, no access grant |
| N02 | User has SSO but lacks app entitlement | Deny by resource | PDP deny reason, role mapping |
| N03 | User has entitlement but disabled account | Do not grant new session | IdP/account state and PEP result |
| N04 | User has right role but non-compliant posture | Deny/require remediation per policy | MDM signal freshness + PDP action |
| P02 | User requires step-up and completes valid MFA | Grant session only after step-up | Assurance/time evidence |
| N05 | Step-up canceled/expired | Do not grant session | Session state + deny |
| N06 | BYOD accessing production admin | Deny if policy requires managed device | Device class/posture decision |
| P03 | Active-contract contractor → assigned wiki | Allow wiki only | Contractor entitlement + grant |
| N07 | Wiki-authorized contractor attempts production DB | Deny other resource | Resource-scoped policy |
| N08 | User A enters portal and reads User B's order | **Application AuthZ deny** | API/resource/tenant authorization |
| N09 | Client sends `X-User: admin` or `X-Compliant: true` | Does not elevate identity/privileges | PEP sanitization, authenticated principal |
| P04 | Valid session within TTL and normal risk | Maintain per policy, do not force login every packet | Session lifecycle telemetry |
| N10 | Session exceeds TTL/inactivity | Reauth/deny renewal per policy | Expiry decision, PEP enforcement |
| N11 | User disabled during active WebSocket/SSH session | Terminate or restrict within designed latency | T0–T4 event-to-enforcement timeline |
| N12 | Posture becomes non-compliant mid-session | Re-evaluate and deny/restrict/step-up | MDM event, PDP decision, PEP action |
| N13 | Bearer token for app A sent to app B | Rejected for wrong `aud`/scope | Token validation reason |
| N14 | JWT with invalid signature/issuer/expiry | Rejected | Resource server validation |
| N15 | Token revoked before `exp` | Rejected per committed capability/latency | Introspection/events/denylist checks |
| P05 | Valid mTLS/service identity → permitted API | Allowed service session | Peer certificate/identity, policy |
| N16 | Other workload in same trust domain without entitlement | Deny despite valid certificate | Service AuthZ result |
| N17 | Client bypasses PEP via origin FQDN/IP/old VPN route | Blocked by firewall/private ingress | Origin/network deny + app health control |
| P06 | PEP connects to valid origin with TLS peer validation | Connection succeeds | Correct SNI/SAN/chain and connector path |
| N18 | Origin presents certificate with wrong hostname | TLS rejected; never `verify=false` | TLS peer verification error |
| N19 | IdP/PDP outage in lab | Do not issue out-of-policy grants; handle existing sessions per TTL | Outage test + session metrics |
| P07 | Approved break-glass | Only approved resource/time/action | JIT approval, special audit |
| N20 | Break-glass expires | Rights withdrawn, no direct path left | Revocation and gateway logs |
| P08 | User logs out properly | App/IdP/ZTNA sessions end per actual policy | Separate session-store checks |
| N21 | Token/session data in proxy logs | No raw secrets exposed | Redaction review |
| N22 | Tenant A accesses Tenant B's portal | Deny outside entitlement scope | PDP + app tenant check |
| P09 | Policy canary changes one resource | Valid permissions unaffected elsewhere | Decision IDs, config version, SLO |
| N23 | Device loses MDM connectivity too long | Signal freshness handled per policy | Posture age + decision |
| N24 | Secondary-region PEP has stale policy | Drift detected; out-of-policy paths stay closed | Gateway version / effective policy |

**Test validity depends on where it is checked.** For example:

- An **application** HTTP `403` does not prove the PEP blocked the session.
- A timeout to a downed origin does not prove the firewall blocks direct access.
- Successful MFA login does not prove tenant/resource authorization is right.
- A valid API token signature does not prove the token is **intended for that API**.
- Account disablement blocking new logins does not prove **existing TCP sessions were closed**.

### 20.1. How to prove a negative test

A credible negative test must have:

1. **Known source:** specific test user/device/workload identity, not someone else's token.
2. **Healthy destination:** a valid principal can reach the same app via the valid path.
3. **Explicit policy:** which resource/action should deny, which rule/decision ID is responsible.
4. **Observation at enforcement point:** PEP/IdP/backend/firewall logs the right reason; never look only at timeouts.
5. **Evidence of absence of bypass:** check relevant non-PEP paths within authorized scope.

## 21. Safe read-only commands for inspecting and verifying configuration

Observation commands should be run **only on authorized endpoints and environments**. The examples below do not alter firewalls, revoke accounts, log tokens, or open management ports.

### 21.1. Inspecting DNS and routes on a Windows client

~~~powershell
# Read-only: view interfaces, DNS, and routes.
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric

# Example addresses use the .test TLD; returns results only if lab DNS is configured.
Resolve-DnsName -Name "admin.ops.example.test" -Type A
Resolve-DnsName -Name "admin.ops.example.test" -Type AAAA
~~~

**Limitation:** DNS/routes do not prove the user is verified or the PEP enforced AuthZ. A DNS resolver may return a private IP for an app while **connections are still denied by the PEP/firewall**, or the app may have another origin path needing control.

### 21.2. Inspecting DNS/routes on Linux

~~~bash
# Read-only: active addresses, routes, and resolvers.
ip -br address
ip -4 route show
ip -6 route show
ip rule show

# May return nothing if the lab has no record configured.
getent ahostsv4 admin.ops.example.test
getent ahostsv6 admin.ops.example.test

# Only when the system runs systemd-resolved:
resolvectl status
~~~

Inspect from the **actual client needing access** rather than inferring paths from an administrator's laptop; VPN split-tunnels, per-process proxies, DNS-over-HTTPS, and client agents can create differences.

### 21.3. Checking TLS on a lab endpoint

~~~bash
# Use only against an authorized lab TLS server and trusted lab CA.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername admin.ops.example.test \
  -verify_hostname admin.ops.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -brief
~~~

This command checks only **TLS peer identity at that lab endpoint**; it **does not execute PDP, MFA, Device Posture, or API authorization**. A TLS PASS result does not prove a ZTNA session was granted properly.

Never use `openssl`, `curl -k`, or `verify=false` settings to weaken TLS validation while debugging.

### 21.4. Evidence to read from the ZTNA system

Depending on vendor and granted permissions, prefer **read-only audit/console/API reports** for:

- IdP sign-in event: principal, authentication assurance, time, risk signals.
- PDP effective policy: resource ID, decision, and rule version.
- PEP session table: session state, start/expiry, enforcement outcome, connector ID.
- Device provider: device compliance assertion + timestamp.
- Application: AuthN/AuthZ user/resource log and service response.
- Network: origin firewall/connector flows and direct-path negative results.

Do not try to guess one universal CLI command across all ZTNA vendors: **policy structures, state names, and audit APIs vary**. Record evidence against a product-specific checklist and avoid extracting raw credentials.

## 22. Roadmap for deploying pre-session identity verification

### Step 1 — Identify assets and risks

Inventory internal apps, HTTPS apps, SSH/RDP hosts, database consoles, cloud services, admin paths, and legacy protocols. Classify sensitivity, owners, users, devices, dependencies, and availability needs. Do not start by opening a portal to every user.

### Step 2 — Map network paths and find shortcuts

Mark DNS, IPs, VPNs, firewalls, load balancers, cloud private endpoints, ZTNA connectors, PEPs, and backends. Locate direct paths to origin, IPv6, legacy VPN routes, peering/Internet fallbacks, and app-specific proxies. Decide **mandatory PEP enforcement points**.

### Step 3 — Standardize identities and entitlements

Connect IdP/SSO, account lifecycle, groups/roles, MFA/passkeys, contractor status, service accounts, cloud identities, and JIT/PAM policies. Review overly broad groups and shared accounts. Ensure entitlements bind to **exact resources/actions**.

### Step 4 — Design posture and signal freshness

Identify trusted attestation sources, MDM/EDR check-in intervals, conditions for managed/BYOD, handling of missing/offline signals, and validity windows. Never rely on client-provided headers for compliance verdicts.

### Step 5 — Write resource-centric policies

Each rule records `subject → resource → action`, authentication strength, posture, risk signals, TTL, idle timeout, step-up, revocation behavior, and owner. Default deny without entitlement; avoid allowing whole networks/subnets for a single application's needs.

### Step 6 — Lock down direct-origin access

Create private ingresses/connectors, restrict firewalls/routes, enforce TLS verification and identity propagation; ensure the backend does not trust raw headers. Do not switch DNS to a private IP and assume public access is blocked: test the **public direct path** from an unauthorized source.

### Step 7 — Pilot and test both permissions and active sessions

Pick a subset of users/devices, one low-risk app, and one high-requirement app. Test MFA, role deny, posture fail, disabled user, session expiry, active WebSocket/SSH revocation, IdP outage, API AuthZ, direct origin, IPv4/IPv6, and multiple PEP regions. Record **T0–T4** to measure revocation.

### Step 8 — Incremental rollout and monitoring

Measure sign-in success, step-up rate, policy deny reasons, p95 login/access latency, user complaints, backend 403/5xx, connector health, and sessions still outside ZTNA. Fix narrow policy root causes instead of enabling allow-all.

### Step 9 — Prepare break-glass and incident handling

Emergency accounts/paths must be **approved, audited, minimal in scope, and auto-expiring**. Maintain runbooks for IdP/PEP/MDM outages, user compromise, token leaks, connector compromise, or direct-origin exposure.

### Step 10 — Continuous review

When users change roles, apps change hostnames/IPs, contractors are added, cloud regions expand, token TTLs change, or the IdP changes, update policy/trust mappings, session handling, negative tests, and telemetry. Remove exceptions that have served their purpose.

## 23. Case exercise: valid login yet access session is still wrong

**Hypothetical context:** an enterprise has two apps:

- `orders.portal.example.test`: order viewing portal for sales staff.
- `admin.ops.example.test`: production administration, requiring a managed laptop and strong authentication.

Employee Alice logs into the IdP with MFA at 09:00. At 09:05 Alice enters Orders Portal. At 09:30 her laptop is marked `non-compliant` by MDM, yet Alice still holds a valid SSO cookie until 17:00. At 09:40 Alice opens the Admin Console and receives HTTP 200. Meanwhile, a contractor without admin rights can still reach the origin directly via an old VPN route, bypassing ZTNA.

### 23.1. Step-by-step analysis

| Event | Decision that should have been verified | What is missing |
|---|---|---|
| Alice logs into IdP 09:00 | AuthN/MFA succeeded | Does not grant all app entitlements |
| Alice opens Orders Portal 09:05 | PDP checks app entitlement and session grant | Needs app AuthZ by order/tenant |
| Laptop non-compliant 09:30 | MDM event → PDP → PEP re-evaluation | May lack signal propagation/revocation |
| Alice enters Admin Console 09:40 | Resource-specific auth freshness, posture, entitlement/JIT | Stale SSO login does not prove compliance |
| Contractor takes old VPN route | Origin firewall must block PEP bypass | PEP is not on every path to the app |

### 23.2. Questions

1. Why does a **still-valid SSO session** not mean Alice may enter the Admin Console?
2. Distinguish **AuthN**, **ZTNA per-resource AuthZ**, and **application transaction AuthZ** in the example.
3. If the MDM event arrives late, what can the system do to reduce risk?
4. Does HTTP 200 prove both the PEP and device posture approved the request?
5. If Alice already had an open SSH session to production before becoming non-compliant, what else must be tested?
6. How can the contractor be prevented from calling the origin directly via the old VPN route?
7. Why is switching DNS to a private IP insufficient to block public/direct access?
8. Propose at least four negative tests and three positive tests with concrete evidence.
9. During an IdP outage, what policy governs existing Admin Console sessions vs. issuing new ones?
10. When a user leaves the organization, which rights must be revoked across **IdP, PDP/PEP, application, and host/DB accounts**?

### 23.3. Suggested solutions

- A **resource-specific policy** is needed for Admin Console: admin/JIT role, sufficiently fresh auth assurance, managed device compliance, and risk context; never infer from an old SSO cookie.
- MDM compliance signals need timestamps/freshness and must trigger re-evaluation; if signals are missing, apply degraded-state policy rather than "assume compliant forever."
- HTTP 200 could be a login page, a gateway response, a cache, or the app; it does not prove **who was allowed and why**.
- SSH/RDP/WebSocket are long-lived sessions: test actual connection termination, not just denying reconnects.
- The origin network must accept connections only from approved connectors/gateways with appropriate TLS/identity; check legacy VPN routes, IPv6, and all listeners.
- App AuthZ must still check permissions on each order or admin action; ZTNA only restricts entry to the right resource.
- During an IdP outage, never grant new out-of-policy rights; handle cached sessions by TTL and security tier, with a break-glass runbook and audit.
- Positive: authorized employee views Orders Portal; DBA gets JIT access to console from managed laptop; valid app accesses needed resources. Negative: contractor via VPN bypass is denied; non-compliant Alice gets step-up/deny per policy; disabled user cannot renew; another tenant's user is denied by the app.

## 24. Checklist for verifying identity before every access session

- [ ] Inventory of applications, services, SSH/RDP/DB endpoints, data sensitivity, and owners exists.
- [ ] IdP login session, ZTNA access session, application session, TLS session, and TCP connection are distinguished.
- [ ] "Verify every session" is not misinterpreted as MFA on every packet or mandatory MFA on every HTTP request.
- [ ] Trusted IdP/workload identity source exists, checking active account status and lifecycle.
- [ ] Risk-appropriate strong authentication is enforced (preferring phishing-resistant MFA on sensitive resources).
- [ ] OIDC/SAML/OAuth configured properly: issuer, audience, signature, expiration, scopes, redirects, and token handling.
- [ ] ID tokens are not misused as access tokens, nor are JWTs trusted merely because their payload decodes.
- [ ] Bearer tokens, cookies, refresh tokens, session IDs, and client private keys are protected.
- [ ] When token binding/PoP is required, both proof of possession and client/resource-server support are verified.
- [ ] Per-resource/per-action permissions are evaluated separately before granting a session, not solely from VPN IP/SSO login.
- [ ] Policies enforce least privilege for employees, contractors, privileged accounts, and workload identities.
- [ ] Device posture comes from trusted MDM/EDR/attestation with timestamps/freshness and missing-signal handling.
- [ ] Dedicated BYOD policy exists; production admin access is not implicitly granted from unmanaged devices.
- [ ] PDP/PEP/connectors are protected with IAM/RBAC, TLS, audits, HA, and change approvals.
- [ ] PEP sits on every permitted path to protected apps; origin IP/VPN/IPv6/public bypasses are blocked.
- [ ] Origin certificates/hostnames are validated properly; TLS verification is never disabled when changing routing.
- [ ] PEP does not trust self-asserted user/role/device headers; the app accepts only verified identity assertions.
- [ ] Sessions have explicit TTL, idle timeout, resource scope, risk/assurance, and policy version.
- [ ] Re-evaluation policies exist for renewal, privilege changes, risk/posture drift, and IdP revoke events.
- [ ] Revocation of **active sessions** (WebSocket/SSH/RDP/DB as applicable) has been tested, not only new logins.
- [ ] Latency from signal → PDP decision → PEP enforcement → backend denial has been measured.
- [ ] Real-time revocation is not promised if the gateway, token validation, or application session does not support it.
- [ ] Applications continue enforcing user/tenant/object authorization on every protected action.
- [ ] Positive/negative tests exist for accounts, roles, devices, origin bypass, token audience, and session lifecycle.
- [ ] Logs include identity/resource/decision/policy/session correlation without exposing tokens/cookies/PII.
- [ ] Explicit degraded-mode policy exists when IdP, PDP, posture source, or connector is unavailable.
- [ ] Break-glass/JIT privileges have approval, narrow scope, TTL, audit, and auto-expiration.
- [ ] Canary rollout is used, with rollback that does not reopen entire subnets or disable MFA/verification.
- [ ] Entitlements, app catalog, device posture, policy drift, and exceptions are reviewed periodically.

**Remember:** **Verifying identity before every access session** means **never granting a path to a resource merely because a subject previously logged in or sits inside a trusted network**. ZTNA must decide based on **verified identity, entitlement for the specific resource, sufficiently fresh posture/context, and active policy at grant time**; then continue managing **duration, re-evaluation, and revocation** as conditions change. **TLS, firewalls, segmentation, IAM, application authorization, and auditing** remain essential. A session granted properly at the start that cannot be controlled after account, device, or risk changes **does not fully meet Zero Trust goals**.
