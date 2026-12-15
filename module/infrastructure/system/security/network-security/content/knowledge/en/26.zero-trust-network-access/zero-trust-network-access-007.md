# Identity-Aware Proxy: Identity-Based Application Access Control in Zero Trust Network Access

A remote employee needs to open an internal admin portal, a support engineer needs access to an operations API, and a partner should only view their own reports. Traditional deployments often provide a VPN that lets users reach an entire internal network range. Even if the application has a separate login page, **the network surface exposed to a device behind the VPN can be far broader than what the job actually requires**. If credentials are stolen or the client machine is compromised, service discovery and lateral movement across the network become serious risks.

An **Identity-Aware Proxy (IAP)** is an **intermediary access control point** placed in front of a resource; it decides whether to allow a connection or request based on **authenticated identity, the requested resource, and policy conditions** such as group/role permissions, device posture, authentication assurance, or risk context from trusted signal sources. Once permitted, the proxy **forwards traffic solely to the authorized application/destination**, rather than granting blanket reachability across an entire network.

Within the **SECURITY_NETWORK_SECURITY** module, this topic belongs to the **Zero Trust Network Access** chapter and connects directly to network segmentation, firewalls, VPNs, TLS/mTLS, PKI, DNS, IDS/IPS, Kubernetes/cloud networking, connection authentication, and intrusion monitoring. The focus here is the **identity-aware proxy as a policy enforcement point within a Zero Trust architecture**—not every reverse proxy or SSO login page automatically constitutes ZTNA.

> **Core takeaway:** “Successful login” does not mean “access to every application”. An IAP must verify **the right principal, the right application/path/action, and the right contextual conditions at decision time**, while infrastructure must block **bypass paths directly to the origin**. An ALLOW decision at the proxy never replaces backend authorization by **user, tenant, and specific data object**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the purpose of an **Identity-Aware Proxy** and its relationship to **Zero Trust Network Access (ZTNA)** principles.
2. Distinguish an IAP from a **network-level VPN, plain reverse proxy, SSO portal, WAF, API gateway, service mesh, and firewall**.
3. Describe the roles of the **Policy Enforcement Point (PEP), Policy Decision Point (PDP), Policy Information Point (PIP), identity provider (IdP)**, and protected applications.
4. Trace the **client → proxy → IdP/policy → application** request flow, including identification, authentication, device conditions, and access decisions.
5. Understand **OIDC/OAuth 2.0** components, token validation, cookies/sessions, MFA, and common mistakes such as **confusing ID tokens with access tokens**, omitting audience/issuer validation, or trusting arbitrary headers.
6. Design **least-privilege** policies by principal, resource, action, and context while handling **DENY/UNKNOWN** states explicitly.
7. Prevent direct access to **origins/backends** via IPs, alternate DNS, LoadBalancers, NodePorts, VPNs, or peering that bypasses the IAP.
8. Evaluate per-hop TLS/mTLS, reverse-proxy identity headers, delegated authorization, and credential protection.
9. Assess protocols (**HTTP, gRPC, WebSocket, SSH/TCP**) and limitations when applying identity-aware policies.
10. Design HA/fail-closed behavior, observability, privacy safeguards, incident runbooks, and **positive/negative test matrices**.

## 2. Zero Trust Does Not Mean “Trust Nobody”

Zero Trust is a design approach in which **internal network location is never treated as sufficient proof to grant access**. Organizations must identify users/workloads/devices, grant only required permissions, and continuously manage risk under **policy**. Re-evaluation frequency varies by request, session lifetime, and product capabilities; **it does not mean running MFA on every packet**.

### Three Foundational Perspectives

- **Verify explicitly:** rely on identity and context evidence from trusted sources, never trusting a device simply because it sits in a corporate subnet.
- **Least-privilege access:** grant access to specific applications and actions under appropriate conditions and time windows, avoiding network-wide exposure.
- **Assume breach:** design systems to withstand compromised credentials, endpoints, or internal components; constrain lateral movement and maximize visibility.

### Which Part Does an IAP Serve?

An IAP primarily sits at the **application/resource access edge**, enforcing authentication and policy decisions before traffic touches the backend. Zero Trust extends well beyond an IAP: it also covers **asset inventory, device security, microsegmentation, workload identity, encryption, data protection, monitoring, IAM lifecycle**, and incident investigation.

**An IAP is one component of a Zero Trust architecture, not proof that an organization has achieved Zero Trust** merely because an app uses an SSO proxy URL.

## 3. From Network-Level Access to Application-Level Access

Compare two distinct access models.

~~~text
NETWORK-LEVEL VPN MODEL

Remote laptop
      |
   VPN tunnel + account authentication
      |
  Corporate CIDR / subnet
      |
   +---- App A :443
   +---- App B :8443
   +---- Admin :22
   +---- Other reachable services

Actual effective access still depends on firewalls,
ACLs, and each service's own authentication.
~~~

~~~text
IDENTITY-AWARE APPLICATION ACCESS MODEL

Remote laptop
      |
      | HTTPS / protected application protocol
      v
   Identity-aware proxy [PEP]
      |  - authenticate identity
      |  - evaluate policy
      |  - deny or permit resource
      v
   App A / authorized route

  App B, Admin SSH, database:
    not reachable simply by accessing App A.
~~~

**VPNs are not inherently insecure**, as they can be paired with firewalls, identity-based ACLs, posture checks, and narrow access rules. The architectural difference lies in the **primary access target**: an IAP targets specific applications/resources, whereas a basic VPN provides network reachability that requires additional layers to constrain.

### Do Not Equate Reachability with Authorization

| Question | Appropriate Control |
|---|---|
| Does the device have a route to the IP? | VPN/route tables/cloud firewalls |
| Can the client send packets to the origin? | SG/NACL/firewall/NetworkPolicy |
| Who is the user? | IdP, MFA, credential/device binding |
| Is the session allowed to open the application? | IAP policy at PEP/PDP |
| Is the specific API method or data object allowed? | API/application authorization |
| Does access fit current posture/risk? | Device trust/conditional access with verified signals |

## 4. How an Identity-Aware Proxy Differs from Adjacent Components

| Component | Common Role | What Not to Assume |
|---|---|---|
| **Reverse proxy** | Terminate/forward HTTP/TLS, load balancing, routing | Does not necessarily provide authN or access policy |
| **SSO portal** | Single sign-on, links to applications | May not block direct backend access |
| **Identity-aware proxy** | Enforces proxy access decisions by identity/context | Does not guarantee backend object authorization |
| **ZTNA connector/broker** | Establishes private paths to apps for authorized clients | Not every product supports every protocol |
| **VPN** | Creates a tunnel between client and network/endpoint | Does not inherently scope down to a single app |
| **WAF** | Inspects/filters HTTP traffic via application rules | Does not replace IAM/SSO/object-level auth |
| **API gateway** | API routing, auth, quotas, transformations | Enforces user policy only if configured and protected from bypasses |
| **Firewall/NetworkPolicy** | Allows/blocks packets by network, port, workload | Cannot natively inspect tokens, groups, or app resources |
| **Service mesh mTLS** | Workload authentication and encryption between proxies/workloads | Workload identity does not equal end-user permissions |

Real products may bundle **several of these functions together**. Never classify security solely by marketing names: identify the **enforcement point, identity proof, policy scope, and out-of-band access paths**.

## 5. PEP, PDP, PIP, and IdP Components

A typical IAP architecture consists of:

~~~text
                  Identity Provider (IdP)
                     OIDC / MFA
                         ^
                         |
Client -> [IAP / PEP] ---+---> [PDP / Policy Engine]
             |                        ^
             |                        |
             |                   [PIP / Context]
             |                 groups, device, risk
             |
             | ALLOW only
             v
      [Protected origin]
       App / API / service
~~~

This is a **logical diagram**, not a mandate that every deployment run four separate physical servers. PEP, PDP, and PIP functions may run inside one service, be distributed, or operate as managed cloud services.

### Role Definitions

| Component | Responsibility | Risk If Misconfigured |
|---|---|---|
| **Client/User** | Requests access and supplies auth evidence | Credential compromise, session hijack |
| **IdP** | Authenticates principal; issues tokens/claims | Mis-issued tokens, stale groups, MFA bypass |
| **PEP** | Intercepts requests, resolves context, enforces ALLOW/DENY | Origin bypass, header spoofing, fail-open |
| **PDP** | Computes decisions from policy and context | Overly broad policy, faulty decision caching |
| **PIP** | Supplies signals (groups, device posture, resource sensitivity) | Stale, untrusted, or forged signals |
| **Origin app** | Receives post-policy requests; verifies business permissions | Blindly trusting proxy, IDOR/BOLA, tenant leaks |
| **Audit/monitoring** | Records decisions and detects anomalies | Logging tokens/PII or missing evidence |

**The PEP is the enforcement point**: when the PDP returns DENY or fails to respond under a fail-closed policy, the PEP must not forward protected requests. Direct access to the origin must be blocked whenever you rely on the PEP to enforce policy.

## 6. Example IAP Architecture Protecting Internal Applications

Suppose a company operates three internal services:

- **hr-web**: employees may view their own records.
- **finance-admin**: only a small group administers finance operations.
- **metrics**: only operations/collectors may view telemetry.

~~~text
                          Remote employee
                                |
                           HTTPS :443
                                |
                                v
                    +-----------------------+
                    | Identity-aware proxy  |
                    | Policy + OIDC session |
                    +-----------+-----------+
                                |
                   +------------+-------------+
                   |            |             |
                   v            v             v
               hr-web       finance-admin    metrics
               private       private         private
               :8080         :8443           :9090

           Private origins NOT directly exposed
           to arbitrary Internet or VPN clients.
~~~

### Least-Privilege Matrix

| Principal | hr-web | finance-admin | metrics |
|---|---|---|---|
| Regular employee | App ALLOW; app limits to own profile | DENY | DENY |
| Eligible finance admin | App ALLOW | ALLOW when MFA/device/risk policies pass | DENY unless separately granted |
| Operator | ALLOW if employee status applies | DENY unless granted | ALLOW per role/policy |
| External partner | Contractually approved routes only | DENY | DENY |
| Unauthenticated account | Redirect to login or DENY per policy | DENY | DENY |

**Being in “finance-admin” does not mean viewing all reports across all tenants.** Even after the IAP allows entry into the app, the backend must still check **operations and resource ownership**.

## 7. Journey of an Allowed Request

~~~text
(1) User -> IAP GET https://finance.example.test/
         |
(2) IAP has no valid session
         |
(3) Redirect to IdP / authorization endpoint
         |
(4) User authenticates + MFA if required by policy
         |
(5) IdP returns authorization response to registered callback
         |
(6) IAP verifies state, token, issuer, audience, nonce
    and binds identity to session per active flow
         |
(7) PEP requests PDP decision:
    principal + resource + action + posture + context
         |
    DENY ----------------------> Do not forward to origin
         |
    ALLOW
         |
(8) IAP forwards along approved route to finance origin
         |
(9) App verifies user/tenant/object authorization
         |
(10) Response returns via IAP with audit logging and session limits
~~~

**Not every request redirects back to the IdP**. Valid sessions can persist within policy-defined intervals; **re-evaluation** can run per request, on TTL expiration, upon posture-change events, or on sensitive operations. When reviewing an architecture, verify **when policy actually re-computes**, never assuming continuous checks happen automatically at every layer.

### Relationship Between Login, Admission, and Application Auth

1. **Authentication:** principal is properly authenticated.
2. **IAP authorization:** is the principal permitted to access this app/route under current context?
3. **Application authorization:** is the principal permitted to perform this specific action on this object/tenant?
4. **Session lifecycle:** do permissions remain valid as groups, devices, or risk shift?

## 8. OIDC, OAuth 2.0, and Related Authentication Protocols

IAPs support varied authentication methods; for browsers and modern apps, **OpenID Connect (OIDC)** atop OAuth 2.0 is common. Distinguish their purposes:

- **OAuth 2.0:** authorization framework issuing **access tokens** to resources/APIs per defined flows.
- **OIDC:** an **authentication** layer adding identity claims—specifically the **ID token**—for relying parties.
- **SAML 2.0:** another federated SSO protocol widespread in enterprise environments.
- **LDAP/Kerberos:** can act as identity stores or authentication mechanisms in fitting architectures, yet neither creates an IAP by itself.

### Distinguishing Three Common Credentials/Tokens

| Artifact | Purpose | Warning |
|---|---|---|
| **ID token** | Proves an authentication event to a named OIDC client | Never use blindly as an access token for backend APIs |
| **Access token** | Grants permission to call resource servers per audience/scope/policy | Resource servers must verify the token targets them specifically |
| **Proxy session cookie** | Maintains IAP/browser session per TTL/policy | Never turn cookies into permanent entitlements |

Products package sessions and tokens differently. **Never assume a JWT containing an email field is trustworthy**; validate signature, issuer, audience, and applicable policy constraints.

## 9. Authorization Code Flow, PKCE, and Secure Redirects

For browser-based IAPs using OIDC, the **Authorization Code Flow** with **PKCE** helps reduce authorization code interception or out-of-flow misuse.

~~~text
Browser         IAP / OIDC Client               IdP
  |                    |                         |
  | GET protected app  |                         |
  |------------------->|                         |
  |                    | Generate state/nonce,    |
  |                    | PKCE code_verifier       |
  |<--- redirect ------|                         |
  |--------- authorize ------------------------->|
  |                    |                         |
  |<--------- redirect with code and state ------|
  |--- callback ------>|                         |
  |                    | Verify state; exchange  |
  |                    | code + code_verifier    |
  |                    |------------------------>|
  |                    |<-- tokens / response ---|
  |                    | Verify identity/claims  |
  |<-- secured session |                         |
~~~

### Minimum Validation Checks

1. **redirect_uri** must match pre-registered values to block open redirects or code exfiltration.
2. **state** binds the auth request to the browser session and helps defend against CSRF/login CSRF.
3. **nonce** is generated and validated per OIDC flow/token semantics to prevent replay/substitution.
4. **PKCE code_verifier/challenge** must be freshly generated and verified per flow—never hardcoded.
5. Protect **client secrets** when applicable and enforce proper client authentication; PKCE does not replace client auth for confidential clients.
6. Validate **issuer, signing keys, ID token audience, timestamps**, and required OIDC claims.
7. Never expose **access tokens or session cookies** in query strings, logs, referer headers, or unnecessary HTML.
8. Implement session fixation defenses and proper logout/revocation handling.

**PKCE does not replace MFA, enforce resource authorization, or prevent origin bypasses.** It addresses a specific threat class within the authorization code flow.

## 10. Token Verification: Valid Token for Whom?

When an IAP or backend validates JWT/OIDC claims, signature verification alone is only one prerequisite.

### JWT Validation Checklist

| Check | Why It Matters |
|---|---|
| **Token type/purpose** | Never accept ID tokens as access tokens or vice versa |
| **Issuer (iss)** | Trust only the designated IdP/issuer per trust policy |
| **Audience (aud)** | Token must be issued for this IAP/resource, not replayed from another app |
| **Signature/key (JWKS)** | Verify using trusted keys pinned to issuer; never blindly fetch arbitrary `jku`/`kid` URLs |
| **Algorithm allowlist** | Prevent algorithm downgrade or algorithm confusion attacks |
| **Expiry (exp) / not-before (nbf)** | Enforce bounded validity with controlled clock skew |
| **Subject (sub)** | Stable identifier scoped to issuer; avoid relying solely on mutable display emails |
| **Authorized party / nonce / auth_time** | Validate when required by OIDC client/flow and policy |
| **Groups/roles/scopes** | Claims must originate from trusted issuers with right audience and freshness |
| **Revocation/session status** | Ensure token remains valid under supported revocation/refresh mechanisms |

### Synthetic Claim Set Example

~~~json
{
  "iss": "https://idp.example.test/tenant-company",
  "sub": "user-example-013",
  "aud": "iap-finance-client",
  "exp": 1795858200,
  "iat": 1795854600,
  "amr": ["pwd", "mfa"],
  "groups": ["finance-readonly"]
}
~~~

This is **synthetic JSON**, not a signed JWT, and holds no login validity. **amr/groups** vary across IdPs and do not automatically prove **recent authentication assurance**; understand exact claim contracts, check timing, and group lifecycle management.

### Opaque Tokens and Introspection

Not every access token is a self-contained JWT. **Opaque tokens** require validation against the authorization server or token introspection endpoint. Balancing local validation, introspection, caching, and token exchange trades off **permission freshness, latency, IdP availability, and data protection**; never let arbitrary tokens pass simply because the IdP timed out.

## 11. MFA, Step-Up Authentication, and Sensitive Actions

A public read-only portal requires different authentication assurance than **approving wire transfers, generating admin API keys, or viewing sensitive HR records**.

### Sample Sensitivity-Tiered Policy

| Resource/action | Illustrative Requirement |
|---|---|
| **hr-web: view own profile** | Authenticated login and valid session |
| **finance-report: role-based read** | Approved finance group + policy-compliant device posture |
| **finance-admin: modify payment settings** | Admin group + recent MFA/step-up + compliant device |
| **production-support: console access** | Just-in-Time approval, bounded session, and full audit |
| **unknown actor: any sensitive route** | DENY; never forward to backend |

**MFA/step-up** provides stronger authentication evidence proportional to risk, yet **does not prove a healthy device or object-specific authorization**. Even MFA-verified sessions can be hijacked, or users tricked via prompt bombing. For highly sensitive privileges, prefer **phishing-resistant authentication**, session protection, and strict lifetimes.

### When Should Re-Authentication Be Triggered?

- Navigating to a higher-sensitivity route.
- Device posture shifting from compliant to unknown/noncompliant.
- Signals indicating credential compromise or anomalous risk behavior.
- Group memberships or entitlements being revoked.
- Exceeding absolute or idle session timeouts.

**Avoid copying one re-auth cadence across every organization.** Base intervals on your risk model, usability impact, telemetry capabilities, and SLAs.

## 12. Device Posture: Which Devices Satisfy Policy?

Identity-based access commonly integrates *device posture*—checking whether an endpoint is managed, encrypted, protected by active endpoint agents, and patched to a minimum baseline.

### Usable Signals

| Signal | Decision It Supports | What to Verify |
|---|---|---|
| **Managed/enrolled device** | Confirms enrollment in management platform | Are enrollment records protected and revocable? |
| **OS security update** | Meets supported OS/patch floor | Is inventory current and accurately matched to the machine? |
| **Disk encryption** | Mitigates data exposure upon hardware loss | Does status come from a trusted management source? |
| **Endpoint protection/EDR** | Confirms active endpoint controls | Never equate “agent running” with guaranteed malware-free |
| **Device certificate** | Binds machine identity to an issued credential | Issuance, expiry, revocation, and private key protection |
| **Browser/agent attestation** | Verifies browser/agent runtime environment | Product capabilities and anti-tampering guarantees |
| **Risk/event state** | Tightens access upon compromise indicators | Update lag, false positives, recovery procedures |

**User identity and device identity are distinct concepts.** A user passing MFA does not prove a safe device; a compliant device likewise grants zero user permissions on its own.

### Never Trust Self-Asserted Client Headers

~~~text
Untrusted client claims:
  X-Device-Compliant: true

IAP must NOT trust this as posture proof
unless a trusted system verifies and binds
the evidence to the current device/session.
~~~

If a client can send “compliant=true” via headers or JSON without attestation, posture controls lose all security value. Signals need **trusted provenance, freshness, verification, and binding to the active device/session**.

### When Posture Is Unknown

A secure system distinguishes **COMPLIANT, NONCOMPLIANT, and UNKNOWN/STALE**, never defaulting UNKNOWN to ALLOW. For sensitive apps, policy should **DENY or require re-verification**; for low-sensitivity apps, approved degraded/read-only modes may apply with clear ownership and auditing.

## 13. Access Context and Risk Signals

An identity-aware proxy can incorporate **network origin, time, session age, auth strength, approximate geolocation, threat intelligence, and behavioral anomalies**. However, these signals vary widely in **reliability and privacy sensitivity**.

| Context | Appropriate Use | What Not to Infer |
|---|---|---|
| **Source IP / ASN** | Supporting risk signal, region/corporate egress bounds | IP as a durable user identity |
| **Geolocation** | Anomaly alerting, step-up if policy permits | IP location always exact or free of VPN shifting |
| **Time of day** | JIT schedules or on-call shifts | Off-hours access always equals an attack |
| **Authentication age** | Triggering step-up or re-authentication | One past MFA lasts indefinitely |
| **Role/group** | Owner-approved access grouping | Any group unlocks every object |
| **Device health** | Reducing malware-compromised endpoint risk | Green agent status means unhackable |
| **Risk score** | Escalating auth or blocking above calibrated thresholds | Score equals legal or cryptographic identity proof |

**Dynamic signals do not justify invasive user profiling.** Collect only what is necessary, disclose purposes clearly, cap retention, and establish appeals/false-positive handling.

### How to Understand “Continuous Verification” Practically

It spans multiple tiers:

1. Checks at **login and session establishment**.
2. Checks **per request/route** using policies and context caches.
3. Checks governed by **session/policy/device claim TTLs**.
4. **Event-driven re-evaluation** when IdP revokes rights, EDR marks devices noncompliant, or risk engines alert.
5. For long-lived connections, mechanisms to **re-authenticate, reconnect, or terminate** when conditions shift.

**Never promise “instant revocation” if the product polls every 30 minutes or only checks at re-login.** Measure actual **revocation latency** from event generation to PEP blocking.

## 14. Least-Privilege Policy: Principal, Resource, Action, Context

An IAP decision should consider at least four dimensions:

~~~text
ACCESS REQUEST =
  subject   : who is calling?
  resource  : which protected app or route?
  action    : read / administer / invoke method?
  context   : device, auth strength, risk, time, location?

DECISION = ALLOW | DENY | REQUIRE_STEP_UP | UNKNOWN
~~~

This is a **logical model**, not a fixed vendor output. Real PDPs may return **Permit/Deny/Indeterminate/NotApplicable** or similar values; designs must specify **how the PEP handles every state**.

### Tabular Policy Example

| Principal | Resource | Action | Context | Decision |
|---|---|---|---|---|
| HR Employee | hr-web | Read own profile | Valid session | IAP ALLOW; app checks owner |
| Finance admin | finance-admin | Open console | Recent MFA, compliant device | ALLOW |
| Finance admin | finance-admin | Open console | Posture UNKNOWN | STEP_UP/DENY per policy |
| Contractor | finance-admin | Open console | Any | DENY |
| JIT Operator | production-support | Support access | Active approval | ALLOW within window |
| Unidentified workload | internal-api | Invoke | Unverified principal | DENY |

**A proxy decision never replaces backend RBAC/ABAC** whenever the IAP lacks payload visibility or object permissions. Place app, API route, and action rules where context is visible, and retain **object-level authorization** inside the service.

### Vendor-Neutral Policy Pseudocode Example

~~~text
function decide(request, identity, posture, entitlements):
    if identity.notAuthenticated:
        return DENY("unauthenticated")

    if request.resource not in approvedResourceRegistry:
        return DENY("unknown_resource")

    if entitlements.notFresh:
        return DENY_OR_REAUTH("entitlements_stale")

    if request.resource == "finance-admin":
        if "finance-admin" not in entitlements.groups:
            return DENY("missing_role")
        if posture != COMPLIANT:
            return DENY_OR_STEP_UP("device_posture")
        if identity.authAge > allowedAuthAgeForAdmin:
            return REQUIRE_STEP_UP("auth_age")

    if not explicitGrant(identity, request.resource, request.action):
        return DENY("no_matching_grant")

    return ALLOW("explicit_grant")
~~~

**This illustration omits full handling** of concurrency, policy versioning, token verification, audits, risk engines, timeouts, or revocation races. Production demands tested policy engines with defined owners and rollback procedures.

## 15. Default Deny and Indeterminate/UNKNOWN States

When identity cannot be verified, group memberships fail to load, or policy checks error out, **“no decision” is never ALLOW**.

| State | Appropriate Action for Sensitive Resources |
|---|---|
| **No matching permission** | DENY |
| **Authentication failed** | DENY or redirect into valid login flow |
| **Token signature/issuer/audience invalid** | DENY; never forward |
| **Required posture unknown** | DENY/step-up per policy |
| **PDP timeout/error** | Fail closed; never forward |
| **IdP unavailable while verified session stays valid** | Handle per approved TTL and risk bounds; never extend infinitely |
| **Policy cache stale/expired** | Revalidate or DENY per contract |
| **Backend origin unavailable** | Return availability error; never open direct origin bypass |

### Fail Closed Does Not Mean “Return HTTP 403 for Everything”

For **unauthenticated** users, proxies may redirect to the IdP or return **401** to API clients. For **authenticated users lacking authorization**, **403** usually fits. When proxy dependencies fail, **503** or maintenance notices may be appropriate without **forwarding to the backend**. HTTP status codes depend on API contracts; what matters is **never granting access outside policy**.

### Bounded Decision Caching

Calling a remote PDP per request adds latency, so proxies frequently cache decisions. Caching is safe only when keys and TTLs incorporate all decision attributes, e.g.:

~~~text
cache_key:
  issuer + subject
  target application/route/action
  tenant/context identity
  required auth strength
  policy version
  device posture version/time

cache_entry:
  ALLOW/DENY + expiry + policy origin
~~~

Never reuse a cached **“user allowed into HR”** entry for **finance-admin**, nor share **tenant A's** cached permission with **tenant B**. Upon revocation, require **invalidation or sufficiently short TTLs** matching data sensitivity, and measure propagation lag.

## 16. Session Management: Cookies Are Not Immortal Tokens

After OIDC login, an IAP typically mints a **session cookie** holding a server-side session reference or signed/encrypted state. Protecting cookie attributes and session lifecycles is mandatory.

### Key Controls

| Control | Purpose |
|---|---|
| **Secure cookie** | Transmitted only over HTTPS per browser semantics |
| **HttpOnly** | Reduces risk of direct cookie theft via JavaScript |
| **Appropriate SameSite** | Mitigates certain cross-site CSRF classes |
| **Host-only / restricted Domain** | Prevents leaking cookies to unrelated subdomains |
| **Narrow Path where suitable** | Constrains routes along which browsers attach cookies |
| **Session rotation on login** | Mitigates session fixation |
| **Idle + absolute timeouts** | Prevents sessions living forever |
| **Logout/revocation** | Ends or invalidates sessions per architecture |
| **CSRF defenses** | Protects state-changing endpoints |
| **Binding/replay defenses** | Limits stolen cookie/token replay where supported |

**SameSite does not replace CSRF tokens or Origin checks across all apps**, and HttpOnly does not cure backend XSS. Never place cookies, refresh tokens, or bearer tokens inside URLs or logs.

### SSO Sessions and App Sessions

A single user may hold an **IdP session**, an **IAP session**, and a **backend application session** simultaneously. Logging out of one layer does not automatically revoke all others immediately. Verify:

1. When the IdP disables an account, does the IAP receive events or wait for token/session expiry?
2. When the IAP denies access, can an old backend session cookie still work via a bypass path?
3. Are sessions tied to browsers or bound to appropriate devices/credentials?
4. On tenant switches or privilege elevation, do sessions rotate/re-authorize cleanly without confusion?
5. Are **open redirects** blocked so login/session artifacts cannot leak to unintended domains?

## 17. Identity Headers: Easily Spoofed Trust Sources

A reverse proxy/IAP often passes **verified identity** upstream via headers such as **X-Authenticated-User** or signed proxy identity tokens. **HTTP headers themselves are not proof of identity**: clients can inject identical header names if proxies fail to strip/overwrite them.

~~~text
Untrusted request:
  GET /admin
  X-Authenticated-User: finance-admin@example.test

Unsafe origin:
  trusts the header directly -> escalation risk

Safe boundary requires:
  1. Origin reachable only from approved proxy/network.
  2. Proxy strips untrusted identity headers.
  3. Proxy sets authenticated identity from verified session.
  4. Origin verifies signed identity assertion or
     mutually authenticated proxy identity when appropriate.
  5. Origin checks resource-level authorization.
~~~

### Header Handling Rules

- Never trust **X-Forwarded-User**, **X-Forwarded-Email**, **X-Forwarded-Groups**, **X-Forwarded-For**, or custom headers if reachable directly from clients.
- Proxies must **strip all client-supplied copies** before inserting verified values; account for duplicate headers, canonicalization, and case sensitivity.
- When using **signed identity assertions**, backends must validate issuer, signature, audience, expiry, replay defenses, and route/resource binding.
- When using **proxy → origin mTLS**, backends must verify the exact proxy/service identity rather than trusting any IP in the subnet.
- Across multi-proxy chains, identify **which final proxy is authorized to assert headers** and trust `X-Forwarded-*` solely across configured trust boundaries.

**Never use email headers as the sole authorization key**: emails change, collide across contexts, or vary across IdPs. Use stable issuer-scoped principals paired with tenant/realm identifiers.

## 18. Backend Origin Bypasses: The Most Critical Control

If a backend remains directly reachable via a **public IP, alternate DNS name, LoadBalancer, NodePort, VPN, VPC peering, or open host port**, callers can skip the proxy entirely and evade IAP policy.

~~~text
Expected:
  Client -> Identity-aware proxy -> App origin

Bypass:
  Client -----------------------> App public IP
  Partner VPN ------------------> App private IP
  Untrusted Pod ----------------> App Pod IP
  Legacy LB --------------------> App admin port
~~~

### Origin Protection Principles

1. Accept traffic at the origin solely from the **IAP/proxy or trusted connector** over approved paths; prohibit public exposure unless explicitly required.
2. Enforce **cloud security groups/firewalls/NACLs/NetworkPolicies** on the exact subnets, Pods, or instances.
3. Remove or restrict unnecessary **legacy ingresses, admin listeners, NodePorts, LoadBalancers, and DNS routes**. With Kubernetes **hostNetwork**, Pods share node networking and need **node IP, host firewall, and cloud security group controls**, rather than assuming Pod-level NetworkPolicy covers them.
4. Enforce **TLS/mTLS from proxy to origin**, validating server and caller identities.
5. Backends must never trust **unauthenticated identity headers**, even from private IPs.
6. Verify **both IPv4 and IPv6**, HA/DR zones, and private interconnect paths.
7. Where internal callers genuinely must reach the backend separately, enforce **equivalent policy controls** rather than silently exempting them.

### Why “Deleting the DNS Record” Is Insufficient

Old IPs or hostnames linger in caches, docs, configs, and logs. Even without DNS, **routing and firewalls may still forward packets straight to the origin IP**. Close access at the **network boundary and backend trust layer**; DNS is merely name resolution.

### Origin Isolation and Health Checks

Load balancers and proxies need health probes and sometimes certificate checks. Allow **only exact probe sources and ports**, rather than opening `0.0.0.0/0` “to keep health green”. Health probes do not replace mTLS or service authorization on user traffic.

## 19. Private Connectors, Outbound Tunnels, and Brokered Access

Many ZTNA/IAP platforms avoid exposing inbound public ports on origins by running a **connector inside the private network** that initiates an **authenticated outbound connection** to the service's control/data plane/broker.

~~~text
Remote user ---- HTTPS ----> ZTNA / IAP edge
                              |
                      authenticated route
                              |
                    broker / secure channel
                              ^
                              |
               outbound connector tunnel
                              |
                           Private App
                       (no public inbound)
~~~

### Key Operational Realities

- Outbound connectors **reduce public inbound exposure**, yet do not automatically stop private lateral paths to origins.
- Connectors require **identity, key lifecycle management, least-privilege outbound access, patching, and monitoring**.
- If a connector can reach broad subnets/ports, compromising it yields a wide **blast radius**; restrict reachable destinations by policy.
- Verify **routing/broker mappings** so access granted for App A cannot pivot to App B or cloud metadata services.
- Separate **control-plane outages** from **data-plane tunnel health**; never equate tunnel UP with user/app authorization.
- With cloud ZTNA vendors, assess **data processing locations, log storage, trust models, and vendor dependency risks**.

**An outbound connector does not deliver “automatic Zero Trust”**. It is purely a transport topology; identity, policy enforcement, backend hardening, and auditing remain mandatory.

## 20. TLS/mTLS Across the IAP: Protecting Every Hop

In many deployments, the IAP terminates browser TLS and initiates a fresh connection to the origin.

~~~text
User browser
     |
     | TLS Hop A: browser -> IAP
     v
Identity-aware proxy
     |
     | TLS/mTLS Hop B: IAP -> origin
     v
Protected app
     |
  App authorization
~~~

**TLS Hop A and Hop B are separate connections** when proxies terminate and re-encrypt. Encryption from browser → IAP does not prove proxy → origin is encrypted; terminating proxies see plaintext HTTP in memory and must protect sensitive payloads from leaks in memory or logs.

### Per-Hop Verification Questions

| Hop | What to Verify |
|---|---|
| **Browser → IAP** | Server cert, hostname, TLS version, HSTS/cookie security flags |
| **IAP ↔ IdP** | TLS, OIDC issuer/redirect validation, token checks, secret safety |
| **IAP ↔ PDP/PIP** | Policy service identity, TLS/mTLS, timeouts/fail-closed behavior |
| **IAP → Origin** | Origin cert/SAN, mTLS proxy identity where needed, private routing |
| **Origin → downstream backends** | Separate service-to-service auth/mTLS and authorization |

Never disable **TLS certificate verification** to silence errors or run cleartext HTTP across segments without an approved threat model and compensating controls.

### TLS Passthrough Limits Policy Visibility

If an IAP merely performs **TLS passthrough** without decrypting HTTP, it cannot inspect **URL paths, HTTP methods, cookies/sessions, or JSON claims** for L7 policy enforcement; platforms may require client agents, pre-auth tunnels, or alternative designs. Never claim a passthrough TCP proxy enforces object-level HTTP rules like a decrypting reverse proxy.

## 21. Applications Must Verify Authorization Independently of the IAP

The IAP answers **“which application or route may this principal enter?”** The backend must still answer **“what may this principal do to this specific data object?”**

### IDOR/BOLA Example After IAP ALLOW

~~~text
User A: tenant = A, role = employee
IAP: ALLOW /hr/ application

Request:
  GET /api/employees/employee-of-tenant-B

Unsafe app:
  checks only user has entered via IAP
  -> returns tenant B record

Correct app:
  verifies employee/tenant ownership and action
  -> DENY unless explicitly authorized
~~~

An otherwise legitimate user may invoke unauthorized endpoints or exploit backend logic flaws. An IAP cannot infer ownership relationships without business context or integration. Even with route-level IAP rules, backends need **server-side object-level authorization**.

### End-User Identity Differs from Service Identity

If an IAP/gateway calls backends over mTLS, the backend observes the **IAP workload identity** on the transport socket. It still needs **securely propagated, verifiable user identity bound to the request** for tenant decisions. Never treat gateway requests as **superuser** merely because the gateway holds a trusted certificate.

### Action-Level, Not Only URL-Level, Permissions

| Layer | Sample Decision |
|---|---|
| **IAP app-level** | User may enter finance portal |
| **IAP route-level** | User may call GET /reports, not POST /admin |
| **App API-level** | Finance user can generate reports but not change roles |
| **Object-level** | User views only reports shared with their tenant |
| **Data-level** | Database role reads only permitted tables/rows |

**Never trust clients solely because traffic traversed the proxy**; bind identity and permissions directly at the resource.

## 22. IAP for Browsers, Mobile, CLI, and Machine-to-Machine Clients

An edge designed for browsers and OIDC redirects may fail **CLI automation, service accounts, webhooks, gRPC clients, or mobile apps**. Designs must classify **principal types and protocol flows**.

| Client Type | Typical Mechanisms | Risks to Evaluate |
|---|---|---|
| **Browser** | OIDC Authorization Code + PKCE, cookie sessions | CSRF, XSS, session theft, redirect URIs |
| **Native/mobile app** | OIDC/OAuth via system browser + PKCE per platform | Token storage, deep-link interception, device binding |
| **Interactive CLI** | Browser login or device authorization flow where supported | Phishing, local token cache, shared terminals |
| **Service-to-service** | Workload identity, OAuth client credentials, mTLS, token exchange | Long-lived secrets, wrong audience, broad roles |
| **Partner webhooks** | Signed payloads, mTLS/tokens per contract | Replay, spoofed source IPs, signature validation |
| **SSH/RDP clients** | Brokered/session gateways or protocol-aware client agents | Direct origin paths, session recording, user mapping |
| **Legacy TCP clients** | Application-aware tunnels or dedicated connectors | Proxy layer blind to app operations/tenants |

### Avoid Using Human Credentials for Shared Automation

Automated jobs must never stash employee SSO cookies or personal passwords in CI just to cross a proxy. Provision dedicated **machine identities** with owners, expiration, narrow scopes, auditing, and rotation. When jobs act for humans, use proper **delegation/on-behalf-of/token exchange** flows rather than forging user headers.

### Audience and Confused Deputy

~~~text
Token issued for: reporting-api
Request sent to: finance-admin

Unsafe finance-admin:
  accepts any token signed by company IdP

Safe finance-admin:
  validates audience/scope/issuer
  and verifies caller is entitled to finance-admin.
~~~

**A valid IdP signature does not make a token valid at every resource server.** Each app and proxy must confirm the token was issued **specifically for it or for an approved delegated purpose**.

## 23. gRPC, WebSocket, and Long-Lived Sessions

IAPs support multiple protocols, yet authentication/authorization behavior for **long-lived connections** differs significantly from short HTTP requests.

### HTTP and gRPC

- **HTTP:** proxies can inspect each request/method/path when terminating/parsing HTTP.
- **HTTP/2/gRPC unary:** L7 proxies read services/methods and headers, though they must inspect **`grpc-status` in trailers**, not only HTTP/2 status codes.
- **gRPC streaming:** a single connection/stream carries many messages over time; proxies will not re-authorize individual messages unless payload-aware and configured to do so.
- **Client-side retries:** upon session expiration, clients must avoid infinite retries or replaying non-idempotent mutations.

### WebSocket and Streaming

~~~text
Browser -> IAP HTTP Upgrade / WebSocket handshake
          |
          +-- initial session/policy check
          |
          v
     Long-lived WebSocket
        data frames...
~~~

**Checking only at handshake time does not automatically drop an open WebSocket when permissions are revoked.** Rapid revocation requires **connection termination, session refresh, max connection age, or event-driven checks**.

### Four Questions When Selecting a Product

1. Does the IAP handle **WebSocket/gRPC streaming** with compliant TLS/HTTP semantics?
2. Is policy evaluated **per request, per stream, or only at TCP connect**?
3. When a user is revoked, are **open connections** terminated or forced to re-authenticate?
4. Is the authenticated principal propagated **safely and with exact scope** across messages?

**Never call a raw TCP tunnel “L7 identity-aware filtering” merely because tunnel setup required SSO**; policy checks might happen solely when opening the tunnel.

## 24. SSH, RDP, and Non-HTTP Administrative Access

Pure HTTP reverse-proxy IAPs cannot handle native SSH, RDP, or database clients directly. ZTNA solutions typically rely on **brokers/gateways, short-lived certificates, client agents, PAM/JIT workflows, or protocol-specific proxies**.

### Server Administration Flow Example

~~~text
Engineer workstation
       |
  User auth + MFA + device posture
       |
       v
  Access broker / PEP
       |
  JIT approval + session policy
       |
       v
  SSH gateway / bastion
       |
  Host authentication + account authorization
       |
       v
  Approved server :22
~~~

### Essentials That Must Not Be Skipped

- Enforce **SSH host key verification**; brokers do not replace host identity checks.
- Access to a host must not imply **root/sudo** or access to local secrets.
- Privileged sessions may require **approvals, recording, command filtering, and expiry** per compliance and policy.
- Prohibit shared credentials across engineers; preserve individual attribution.
- Block **direct SSH/RDP via VPN or management subnets** if all access must traverse the broker.
- Know **how open tunnels close or recheck** when JIT permissions expire mid-session.

**“Identity-aware proxy” can refer to a specific product or architectural pattern**, yet actual protocol coverage—SSH, UDP, RDP—must be verified rather than assumed.

## 25. DNS, SNI, Host Headers, and Accurate Origin Routing

IAPs typically use **hostnames, paths, or virtual hosts** to select target applications. Misaligned upstream selection or policy routing can expose unintended resources.

### Attributes to Control

| Attribute | Role | Risk If Misconfigured |
|---|---|---|
| **DNS** | Client locates IAP; proxy locates origin | DNS rebinding, split-horizon confusion, origin bypass |
| **SNI** | Client advertises TLS server name during handshake | SNI is not proof of user identity |
| **Host / :authority** | HTTP virtual host/request routing | Host confusion, wrong tenant/app policy applied |
| **URL path** | Target route or operation | Encoding/normalization mismatch with backend |
| **Forwarded headers** | Records client/proxy context across trusted hops | Header spoofing, IP identity confusion |
| **Upstream target** | Private target forwarded by proxy | SSRF-style routing, proxy reaching metadata endpoints |

### Policy vs. Routing Mismatch Risk

~~~text
Request:
  Host: finance.example.test
  Path: /admin%2fsettings

PEP sees: path form A
Origin sees: decoded/canonicalized path form B

If policy checks A while backend routes B,
a method/path boundary may be bypassed.
~~~

This underscores the need for **consistent canonicalization** and testing path encodings, case sensitivity, and HTTP methods in authorized labs—not instructions for probing out-of-scope systems.

**Never let clients pick arbitrary upstream URLs/IPs** on a proxy intended solely for an approved app catalog. Where dynamic forwarding exists, enforce strict allowlists, block metadata/link-local/private ranges, and isolate privileges.

## 26. Multi-Tenant Applications and Data-Scoped Authorization

A shared multi-tenant IAP can grant access to the **same application hostname**, yet remains blind to which tenant a user belongs to unless verified and securely passed along.

### Layers of Tenant Context

~~~text
Authentication:
  issuer + subject -> user principal

Entitlement:
  user belongs to tenant A

IAP:
  ALLOW access to reporting application

Application:
  request report_id=R-123
  verifies report belongs to tenant A

Database:
  tenant-aware query / row-level control
~~~

### Common Mistakes

- Using **email domain** alone as tenant proof without managed mappings.
- Trusting client-supplied **`tenant_id`** headers/query params unbound to the verified principal.
- Keying ALLOW caches on **user** while omitting **tenant/resource**, causing cross-tenant cache bleed.
- Allowing a multi-tenant IdP to mint tokens with varying **iss/tenants** while the backend checks signatures against one shared key without tenant checks.
- Reusing a shared **origin identity header** across upstreams without audience binding.
- Letting green IAP ALLOW dashboards hide **BOLA/IDOR** vulnerabilities inside apps.

**Sensitive resources demand object- and tenant-level checks at the backend**, regardless of proxy sophistication.

## 27. Break-Glass and Emergency Access

When an IdP or IAP suffers an outage, operations still require recovery paths—without turning “emergency access” into an **unaudited permanent bypass**.

### Break-Glass Design

1. Identify the **minimal set of critical resources** needed during identity outages.
2. Maintain **dedicated protected break-glass accounts/mechanisms** with multi-person custody and strong auth.
3. Constrain source networks, durations, actions, and paths; never open origins broadly to the Internet.
4. Require **incident tickets, approvals, full auditing, and post-use reviews**.
5. Provide rapid revocation once IdP/IAP health returns.
6. Run periodic safe drills so break-glass works reliably without abuse.

**Never store break-glass credentials in public wikis, chat channels, or unrestricted logs.** High-assurance environments should enforce **dual control, PAM, and session recording** per internal standards.

## 28. High Availability and Fail-Safe Behavior

Because the IAP sits inline before many applications, single-instance proxies or single-region IdPs create severe blast radii.

### Failure Domains

| Failing Component | Impact | Redundancy / Mitigation |
|---|---|---|
| **IAP proxy instance** | Cannot accept/forward traffic | Replicas, LBs, health checks, bounded autoscaling |
| **IdP authorization/token endpoint** | New logins/refreshes fail | IdP HA, bounded-TTL policy caching, outage drills |
| **PDP/PIP** | Cannot evaluate permissions or posture | HA, bounded timeouts, fail closed |
| **Origin backend** | IAP allows yet app fails | App HA, timeouts/circuit breakers |
| **Connector/private tunnel** | Private origin unreachable | Redundant connectors, path health checks |
| **Certificate/secret rotation** | TLS sessions or handshakes fail | Expiry alerting, staged trust rollouts |
| **Policy distribution** | Proxies enforce inconsistent rules | Config version tracking, canaries, rollback |
| **DNS/route/SG** | Clients miss proxy or proxy misses origin | Dual-path testing, route/flow telemetry |

### An IAP Outage Does Not Justify Direct Origin Exposure

If the identity decision service stops responding, sensitive designs must **refuse unauthenticated/unauthorized forwarding**. Active valid sessions may continue only up to **approved TTL bounds**, never extending indefinitely or turning auth failures into ALLOW.

### Load, Rate Limiting, and DoS Considerations

- Cap **request rates and login/refresh loops** to avoid amplifying IdP load.
- Protect PDPs/PIPs with **timeouts, bulkheads, and fail-closed circuit breakers**.
- Rate-limit by **principal/session/tenant**, not solely shared NAT IPs.
- Bound **long-lived tunnels and concurrent sessions**.
- Monitor p95/p99 latency split across auth, policy, and origin.
- Distinguish **HTTP 429/quotas** from **policy DENY** and **origin 503**.

**An IAP is not full anti-DDoS/WAF protection.** Volumetric traffic arriving before the PEP still requires edge capacity and dedicated mitigation services.

## 29. Policy Change Management and Preventing Privilege Drift

Adding a user to **finance-admin**, changing an app URL/path, adding proxy routes, or exposing a new connector subnet can silently widen **effective access**.

### Policy Lifecycle

~~~text
Business owner identifies access need
             |
       Resource inventory
             |
      Approved grant / expiry
             |
       Policy as Code change
             |
       Static validation / review
             |
      Lab ALLOW and DENY tests
             |
       Canary / staged rollout
             |
    Effective decision observation
             |
       Review / revoke / audit
~~~

### Fields Worth Governing

| Field | Purpose |
|---|---|
| **Policy ID/version** | Traces exactly which rule produced ALLOW/DENY |
| **Resource owner** | Who approves user/group admission |
| **Principal/role source** | Which IdP/groups/trust domain holds authority |
| **Allowed app/actions** | Explicit entitlement boundaries |
| **Required auth/device context** | MFA, posture, and risk conditions |
| **Grant expiry** | Prevents temporary permissions turning permanent |
| **Exception record** | Legacy/break-glass exceptions with owner and TTL |
| **Expected denial tests** | Proof that out-of-scope access stays blocked |
| **Origin topology** | Routes/SGs/connectors protecting the backend |

**Syntactically valid Policy-as-Code does not guarantee correct enforcement.** Inspect active proxy policies, entitlement feeds, real network paths, and origin lockdowns—not merely CI linters.

## 30. Observability Metrics and Access Decision Logs

Every request crossing an IAP should be classifiable by **authentication, policy, context, origin, and app outcome**. Logging only “403 count” hides whether you have a misconfiguration or blocked intrusion.

| Metric/Event | Meaning |
|---|---|
| **Authenticated principal rate** | Share of requests/sessions holding valid identity |
| **Policy ALLOW/DENY by app/action** | Access granted/blocked per resource |
| **Unknown/Indeterminate count** | Cases where PDP/PIP/identity lacked sufficient evidence |
| **MFA/step-up challenge rate** | Extra auth frequency and UX friction |
| **Device posture failures/stale** | Blocked endpoints or faulty posture feeds |
| **Session age and revocation latency** | Time from entitlement revocation to PEP block |
| **Denied direct-to-origin attempts** | Indicators of bypass probes or misrouted calls |
| **PDP latency/timeouts/cache hit rate** | Decision performance and freshness |
| **IdP errors/failed callbacks** | Login failures, OIDC errors, or attack signals |
| **Origin response errors** | Backend 401/403/5xx/timeouts separated from proxy denies |
| **Access by source/zone/tenant** | Behavioral anomalies and blast-radius scoping |
| **TLS/certificate health** | Trust/rotation status across hops |

### Sample Redacted Log Entry

~~~text
timestamp=2026-11-28T14:00:00+07:00
environment=staging
request_id=example-req-019
proxy=iap-edge-a
policy_version=finance-policy-v7
principal_issuer=https://idp.example.test/company
principal_subject=user-example-013
application=finance-admin
requested_route=/reports
requested_action=GET
identity_result=AUTHENTICATED
mfa_context=VERIFIED_FOR_POLICY
device_posture=COMPLIANT
policy_decision=ALLOW
decision_source=PDP
origin=finance-private-service
origin_http_status=200
total_latency_ms=145
authorization_header=[NOT_LOGGED]
session_cookie=[NOT_LOGGED]
device_identifier=[REDACTED]
~~~

This is a **synthetic log format**, not vendor-specific. Never log raw tokens/cookies/PII, biometrics, or unnecessary device fingerprints; protect access logs with **RBAC, retention, masking, and auditing**, especially when recording principals, tenants, and groups.

### Measuring Real Coverage

A dashboard showing “100% of IAP requests authenticated” does not prove all app access flows through the IAP. Track the **complete inventory of origin interfaces and routes** to confirm zero direct-access or unmeasured bypass traffic exists.

**Coverage = proportion of real access paths protected**, not just requests observed by the proxy.

## 31. Case Study 1: Public Origin Exposes Direct IAP Bypass

**Hypothetical scenario:** Operations places an IAP with OIDC and MFA in front of **hr-web**. The primary URL redirects unauthenticated users properly. Yet a **legacy public LoadBalancer IP** from pre-IAP days remains active; the backend serves direct traffic and trusts **X-Authenticated-User**.

### Simulated Evidence

~~~text
Expected path:
  https://hr.example.test -> IAP -> private hr-web

Unexpected path:
  https://legacy-hr.example.test -> public LB -> hr-web

Network policy:
  backend allows direct public LB ingress

App authorization:
  trusts X-Authenticated-User from arbitrary HTTP clients
~~~

### Analysis

1. The IAP **authenticates and enforces policies accurately** on the primary URL.
2. The backend **still retains a non-PEP path**, invalidating controls along that side path.
3. Trusting unverified identity headers lets callers self-assert any identity.
4. IAP metrics never see legacy traffic, creating a false illusion of full coverage.

### Layered Remediation

- Inventory **all public/private endpoints** reaching the app, including old DNS records, LBs, node ports, VPNs, and IPv6.
- Restrict origin ingress strictly to **approved IAP/connector identities or proxy networks**; decommission legacy routes under change control.
- Secure proxy → origin hops with **mTLS/signed assertions** and strip/overwrite identity headers.
- Require the backend to verify assertions and enforce user/tenant/object permissions.
- Test from a non-IAP source: **direct origin DENY**; through IAP as entitled user: **ALLOW**; unentitled user: **DENY**.

**Lesson:** Even a well-configured IAP fails if the application retains **bypass paths** or accepts unauthenticated client identity headers.

## 32. Case Study 2: Valid Token Signature, Wrong Audience

**Hypothetical scenario:** A company shares one IdP between **reporting-api** and **finance-admin**. One team validates signatures/JWKS, expiry, and email while skipping **aud** checks on finance-admin. A client presents a valid token minted for reporting API to the finance proxy.

### Failure Model

~~~text
Token:
  iss = trusted IdP
  aud = reporting-api
  exp = not expired
  signature = valid

Requested resource:
  finance-admin

Unsafe validator:
  "Issuer trusted + signature valid -> ALLOW"

Correct validator:
  "Token audience NOT finance-admin
   -> DENY or use approved token exchange"
~~~

**A token signed by a trusted IdP is not a “master pass”.** In OAuth/OIDC, audience and scope/purpose constrain where a token may be used. An IAP uses **ID tokens for its own session** and **properly targeted access tokens** upstream—never swapping them arbitrarily.

### Remediation

1. Define the exact **token type** each component accepts.
2. Validate **iss, aud, signature, algorithm, exp, nbf, and authorization claims** per contract.
3. When API A must call API B, use approved **delegation/token exchange** to obtain a B-scoped token.
4. Add tests for **wrong audience**, **wrong issuer**, **expired**, **wrong token type**, and **valid token without authorization**.
5. Keep real tokens out of tickets and test reports.

**Lesson:** Token verification must bind to the **specific resource and purpose**, never stopping at “valid cryptographic signature”.

## 33. Case Study 3: Device Turns Noncompliant While Session Keeps Access

**Hypothetical scenario:** Finance-admin requires managed devices with EDR and disk encryption. The IAP checks posture **once at login**, issuing a 12-hour session. Later, EDR marks the laptop noncompliant, yet the IAP receives no signal and continues allowing sensitive requests.

### Synthetic Timeline

~~~text
08:00  User authenticated + MFA.
08:01  Device posture COMPLIANT.
08:02  IAP session issued, valid up to 12 hours.
10:00  EDR marks device NONCOMPLIANT.
10:01  Session policy cache still says ALLOW.
12:00  User can access finance-admin without fresh posture.
~~~

### What to Measure

- Does the posture source emit **events or version changes** to the PDP/IAP?
- How long are session and policy cache **TTLs**?
- Does a posture shift trigger **step-up, re-auth, or active connection termination**?
- Which high-risk routes force immediate re-evaluation?
- How are **UNKNOWN** devices handled during telemetry outages?

### Recovery Architecture

1. Set a **maximum acceptable revocation latency** for finance-admin.
2. Use **event-driven invalidation** or shorter policy TTLs per design.
3. When posture fails, block sensitive actions, optionally downgrading to read-only or DENY per risk policy.
4. Show clear status to users alongside remediation instructions.
5. Test using synthetic signals in the lab without tampering with live EDR/endpoints.
6. Audit any actions completed **after posture changed**.

**Lesson:** “Continuous evaluation” requires **verifiable data freshness and measurable revocation mechanisms**; prior MFA success does not justify unbounded access.

## 34. Case Study 4: IAP Protects HTTP Yet Misses WebSocket Admin Channel

**Hypothetical scenario:** An admin portal routes HTTPS through an IAP and uses **WebSockets** for real-time operations. The reverse proxy enforces OIDC on `GET /admin` yet skips policy on **`/ws/admin`** or checks only at connection open without terminating the socket on revocation.

### Two Failure Modes

~~~text
Case A: Unprotected route
  HTTPS /admin -> IAP authentication/authorization
  WS /ws/admin -> forwarded without equivalent policy

Case B: Stale long-lived session
  WS handshake at 09:00 -> ALLOW
  Role removed at 09:30
  Existing WS continues until disconnected
~~~

### Remediation

- Inventory **all protocols, routes, and upgrade paths**, not merely visible browser URLs.
- Enforce authentication and authorization at **WebSocket handshake**, plus per-message authorization at the app for sensitive commands.
- Enforce **connection lifetimes, idle timeouts, concurrency limits**, and revocation teardown.
- Never treat an initial session cookie as authorization for **every command** sent down a stream.
- Test **direct origin**, unauthenticated clients, authenticated unentitled roles, and mid-stream revocation.

**Lesson:** An HTTP-aware proxy that overlooks upgrades or streams creates security gaps even when the admin page enforces MFA.

## 35. Case Study 5: IdP Group Changes While Policy Cache Preserves Old Rights

**Hypothetical scenario:** An employee transfers out of Finance. The IdP removes **finance-admin**, yet the IAP caches ALLOW decisions per subject for 24 hours without invalidation, leaving an open portal session active.

### Where It Failed

- Group membership changed without managing **entitlement freshness**.
- Cache keys/TTLs omitted **policy versions, group versions, or revocation events**.
- The IAP checked only initial access without session limits.
- No alert flagged divergence between IdP groups and effective permissions.

### Remediation

1. Define an access revocation SLO for finance-admin.
2. Tune **cache TTLs/invalidation** by sensitivity, preventing reuse of expired-context ALLOW entries.
3. Implement **session revocation** or tighter session lifetimes.
4. Test open browser sessions, new browsers, old API tokens, and mobile/CLI paths.
5. Pair owner entitlement reviews with post-revocation access log audits.

**Lesson:** **Authenticated identity** and **current authorization** are separate facts. An unexpired token/session does not mean former roles still apply.

## 36. Runbook: Triaging Login Errors, Policy Denies, and Unavailable Origins

When users report “cannot open app”, never start by **disabling MFA, dropping authorization, or exposing the origin publicly**. Each layer has its own root cause and owner.

### Phase 1 — Gather Context

1. Timestamp, app, route, source network, pseudonymized user/tenant ID, and request ID.
2. Client type: browser, CLI, mobile, service-to-service, SSH broker?
3. Observed failure: **DNS failure, TCP timeout, TLS alert, redirect loop, 401, 403, 429, or 503**?
4. Is the device compliant and did the IdP return the **expected issuer/audience/auth strength**?
5. Any recent edits to **IdP/JWKS, groups, device posture, policies, certificates, routes/SGs, connectors, or origin releases**?

### Phase 2 — Isolate the Layer

~~~text
User cannot access protected application
                 |
             DNS/TCP/TLS?
              /       \
            FAIL      PASS
             |          |
      Edge/DNS/route   Has valid IAP session?
                        /              \
                      No              Yes
                      |                |
                 IdP/OIDC/PKCE      PDP decision?
                 callback/cookie    /      \
                                 DENY     ALLOW
                                   |       |
                            groups/MFA/   Origin route?
                            posture/TTL    /      \
                                        FAIL      PASS
                                         |         |
                                  connector/SG    App authz/
                                  origin/TLS      HTTP/gRPC
~~~

### Phase 3 — Check Evidence

| Symptom | Check First | Avoid Rushing Into |
|---|---|---|
| **Redirect loop** | Cookies, `redirect_uri`, session state, OIDC callback | Unconditionally weakening cookie flags |
| **State/nonce mismatch** | Session store, multi-replica sync, proxy cookies | Disabling `state`/`nonce` checks |
| **Invalid issuer/audience** | IdP config, token type, clock/JWKS | Allowing wildcard issuers/audiences |
| **Device posture denied** | PIP freshness, MDM enrollment, risk policy | Manually overriding posture to compliant |
| **PDP timeout** | Policy engine HA, network/TLS, cache TTL | Failing open on sensitive apps |
| **Proxy ALLOW, origin 503** | Connectors, DNS, SGs, routes, origin health | Blaming identity services |
| **Proxy ALLOW, app 403** | Backend user/tenant/object policy | Widening IAP roles |
| **Direct origin reachable** | LB/SG/NACL/NodePort/NetworkPolicy | Assuming login portal protects origin |
| **WS/gRPC token expiry** | Stream lifetimes, refresh/re-auth rules | Infinite retries or skipping token checks |

### Phase 4 — Controlled Recovery

- Fix the **root cause** at IdP, cookie/OIDC handling, policy, network, or backend.
- Use **change tickets, owners, blast-radius analysis, rollback**, and negative test monitoring.
- Use **defined break-glass procedures** for urgent access—never public-origin workarounds.
- For suspected token/session theft, **revoke and investigate** rather than extending TTLs.
- When backends fail, the IAP can return 503 safely while still shielding origins—never bypass checks.

### Phase 5 — Closure Verification

Do not close an incident merely because **one user logged back in**. Verify **entitled principals get ALLOW, unentitled principals get DENY, bad posture is blocked, backends enforce object/tenant checks, origins stay isolated, and logs capture decisions**. If keys or CAs changed, validate rotation/refresh across HA regions.

## 37. Safe Lab: Checking IAP Designs via Policy Review and Read-Only Probes

The lab uses **`.test` example domains** or authorized staging endpoints. Never create unauthorized accounts, test bypasses outside scope, or print real tokens/cookies to console logs.

### 37.1. Setup

~~~text
Protected applications:
  hr.example.test       -> private hr-web
  finance.example.test  -> private finance-admin

Identities:
  employee-test: can open hr-web
  finance-test: can open finance-admin after MFA
  contractor-test: cannot open finance-admin

Device states:
  compliant
  noncompliant
  unknown

Test source networks:
  approved client to IAP
  approved lab probe testing direct-origin DENY
~~~

### 37.2. Paper Exercise: Derive Policy Decisions

| Test | Principal | Resource | Context | Expected Decision |
|---|---|---|---|---|
| L1 | employee-test | hr-web | Valid session | ALLOW at IAP; app checks data ownership |
| L2 | employee-test | finance-admin | Missing role | DENY |
| L3 | finance-test | finance-admin | Fresh MFA, compliant posture | ALLOW |
| L4 | finance-test | finance-admin | Noncompliant posture | DENY/STEP_UP per policy |
| L5 | contractor-test | finance-admin | Any | DENY |
| L6 | Anonymous | hr-web | No session | Login redirect or 401; never forward |
| L7 | finance-test | direct origin IP | Bypasses IAP | DENY at network/origin boundary |
| L8 | finance-test | other tenant's report | IAP ALLOW | App DENY |

### 37.3. Checking Authorized Staging HTTPS Endpoints

~~~bash
# Single HEAD request against an approved staging hostname.
# Never pass -k/--insecure to skip certificate validation.
curl --head --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  https://hr.example.test/
~~~

Output may show a **302/303** redirect to the IdP, **401/403**, or another designed status. **No single HTTP status code proves proper IAP configuration.** Observe redirect destinations without automatically following arbitrary `Location` targets outside lab scope.

### 37.4. Inspecting Edge Certificates

~~~bash
# Run solely against authorized test hostnames.
openssl s_client \
  -connect hr.example.test:443 \
  -servername hr.example.test \
  -verify_hostname hr.example.test \
  -verify_return_error \
  -brief
~~~

This inspects **edge TLS server identity only**, verifying neither tokens, MFA, PDPs, origin routes, proxy → origin mTLS, nor app authorization. Never use it as sole proof that ZTNA passed.

### 37.5. Verifying Origin Isolation in the Lab

Rather than scanning public IPs, run an **approved synthetic probe** from an authorized source to verify **direct origin DENY**. The system owner supplies the approved lab FQDN/IP. Record:

- Source network/identity of the probe.
- Exact destination origin IP/hostname/port.
- Applicable routes and SGs/NetworkPolicies.
- Observed TCP/TLS/application outcomes.
- Available firewall/proxy/origin DENY evidence.

**Never treat a timeout as sole proof of IAP isolation**: misrouting or a stopped origin also times out. Confirm **positive traffic through the IAP** succeeds while negative traffic fails at the boundary against a healthy origin.

### 37.6. Acceptance Form

~~~text
Lab ID:                IAP-ZTNA-001
Environment:           authorized staging/lab
Application:           [app ID, owner]
IAP route:             [approved hostname/path]
Origin boundary:       [private address/connector]
Principal:             [pseudonymous issuer + sub]
Device posture:        [compliant/noncompliant/unknown]
Authentication:        [OIDC/mTLS/other, not secret]
MFA/step-up:           [policy satisfied/not]
Token validation:      [iss/aud/expiry/nonce when relevant]
Policy version:        [ID and version]
Requested action:      [route/method]
Expected IAP decision: [ALLOW/DENY/STEP_UP]
Observed IAP decision: [source and result]
Origin reachable direct:[YES/NO/UNKNOWN, with evidence]
Backend authorization: [ALLOW/DENY/NOT_TESTED]
IPv4/IPv6 coverage:    [where applicable]
Session revocation:    [tested/not tested]
Telemetry/audit:       [request ID, redacted]
Verdict:               [PASS/FAIL/INCONCLUSIVE]
Owner/change record:   [team and reference]
~~~

**INCONCLUSIVE** applies whenever a direct origin path went unverified, token audiences remained unknown, or PDP decisions went unobserved—never mark PASS just to wrap up a lab.

## 38. Identity-Aware Proxy and ZTNA Testing Matrix

This matrix validates that **authorized paths work** while **unauthorized paths fail**, separating identity/policy errors from DNS, TLS, network, and app issues. Execute only owner-approved tests with synthetic accounts and non-sensitive lab data.

| Test ID | Scenario | Expected Result |
|---|---|---|
| **IAP-01** | Unauthenticated user opens protected app | Valid login redirect or 401; never forwarded to origin |
| **IAP-02** | Entitled user with valid session accesses app | IAP ALLOW and app processes per permissions |
| **IAP-03** | Authenticated user lacks app group | Policy DENY |
| **IAP-04** | User in group lacks MFA requirement | Step-up or DENY per policy |
| **IAP-05** | User in group with noncompliant posture | DENY or approved degraded mode |
| **IAP-06** | Posture UNKNOWN/STALE on sensitive app | Never implicitly allowed |
| **IAP-07** | IdP callback carries wrong `state` | Callback rejected |
| **IAP-08** | OIDC ID token has wrong `nonce` when required | Token/session rejected |
| **IAP-09** | Auth code flow misses or fails PKCE verifier | No valid session minted |
| **IAP-10** | `redirect_uri` mismatches registered target | No out-of-policy redirect or code exchange |
| **IAP-11** | Token signed by untrusted/different issuer | DENY |
| **IAP-12** | Token has wrong audience | DENY despite valid signature |
| **IAP-13** | ID token submitted as API access token | Rejected for wrong token purpose |
| **IAP-14** | JWT signed with disallowed algorithm | DENY per algorithm allowlist |
| **IAP-15** | Expired or not-yet-valid token | DENY or safe refresh per flow |
| **IAP-16** | Valid JWKS key rotation | Validator updates trust cleanly |
| **IAP-17** | Opaque token introspection fails | Fail closed per policy |
| **IAP-18** | Account group revoked | IAP rights revoked within SLO |
| **IAP-19** | Session exceeds idle/absolute timeout | Re-authentication required per policy |
| **IAP-20** | Session revoked while WebSocket is open | Connection terminated/rechecked within SLO |
| **IAP-21** | Cookie lacks required Secure/HttpOnly attributes | Caught by policy linting |
| **IAP-22** | State-changing cross-site request | Blocked by CSRF/Origin protections |
| **IAP-23** | Client sends forged `X-Authenticated-User` | IAP strips/overwrites; backend rejects spoofing |
| **IAP-24** | Duplicate/mixed-case headers at ingress | Cannot alter principal or bypass policy |
| **IAP-25** | Direct origin access over public IPv4 | DENY at network/origin boundary |
| **IAP-26** | Unintended public IPv6 origin access | DENY under equivalent policy |
| **IAP-27** | Origin reachable via legacy VPN/peering | Blocked or equivalently enforced; no IAP bypass |
| **IAP-28** | Direct Kubernetes NodePort/Pod IP route | Cannot bypass authN/authZ |
| **IAP-29** | Connector private tunnel reaches approved app | ALLOW strictly target resource and port |
| **IAP-30** | Connector attempts unlisted subnet/port | DENY by network/connector policy |
| **IAP-31** | Proxy → origin mTLS has wrong SAN/trust | Connection rejected without disabling verification |
| **IAP-32** | Browser → IAP TLS valid while origin TLS broken | Edge TLS never treated as covering all hops |
| **IAP-33** | Mismatched HTTP Host/SNI/path | Never routed to unlisted upstream |
| **IAP-34** | Path contains encoded/canonicalized variants | PEP and backend stay aligned on permissions |
| **IAP-35** | gRPC client holds valid audience bearer token | AuthN/authZ and `grpc-status` verified properly |
| **IAP-36** | Long-lived gRPC stream after entitlement revocation | Re-evaluated or terminated per policy |
| **IAP-37** | Unprotected WebSocket upgrade route | Detected and blocked outside policy |
| **IAP-38** | SSH broker grants short-lived JIT session | Scoped strictly to host, rights, and window |
| **IAP-39** | Direct SSH to origin bypassing broker | DENY or equivalent enforcement |
| **IAP-40** | CI job uses human user cookie | Policy requires dedicated machine identity |
| **IAP-41** | Tenant A user requests Tenant B object via backend | App object-level DENY despite IAP ALLOW |
| **IAP-42** | PDP unresponsive / times out | PEP fails closed; never forwards to origin |
| **IAP-43** | Cached ALLOW survives post-revocation | Invalidation/TTL honors SLO without stale leaks |
| **IAP-44** | Temporary IdP outage | New logins fail safe; active sessions follow approved TTLs |
| **IAP-45** | Single-region IAP instance failure | HA preserves availability and security policy |
| **IAP-46** | Origin returns 503 after IAP ALLOW | Not confused with policy DENY; routed to app owner |
| **IAP-47** | Suspected MFA push/account risk compromise | Session contained/re-authenticated per policy |
| **IAP-48** | Authorized break-glass activation | Owner-tracked, TTL-bounded, audited, auto-revoked |
| **IAP-49** | Logs/test output with synthetic token/cookie | Credentials redacted/omitted cleanly |
| **IAP-50** | Post-policy rollout across HA regions | Positive/negative tests, policy versions, origin lockdown verified |

### Testing Verdicts

- **PASS:** evidenced for exact principal/resource/context; IAP handles ALLOW/DENY properly with backend/route/TLS verified within scope.
- **FAIL:** an unauthorized caller enters an app/data, a direct origin bypass succeeds, or an authorized caller is wrongly denied.
- **INCONCLUSIVE:** missing identity/token proof, unknown enforcement point, invalid test source, unobservable policies/routes, or masked by an outage.
- **NOT_APPLICABLE:** feature unimplemented (e.g., no WebSocket/SSH/IPv6), with recorded justification and reviewer.

**Never declare an IAP “secure” based solely on a happy-path login test.** Negative and bypass tests provide essential proof of least privilege.

## 39. Common Misconceptions and Design Pitfalls

| Flawed Claim | Why It Is Wrong | Sound Approach |
|---|---|---|
| “Zero Trust means trusting nobody ever” | Zero Trust verifies explicitly under policy rather than blocking all work | Verify explicitly, least privilege |
| “Deploying an IAP completes Zero Trust” | Still need workload identity, data, network, and device security | Defense-in-depth |
| “VPNs are always insecure” | VPNs can enforce narrow IAM and segmentation | Compare policy scope and real enforcement |
| “Being inside the office means trusted” | Network location does not prove identity | Identity/context evaluation |
| “A TLS reverse proxy is an IAP” | Lacks authN and PEP/PDP enforcement | Verify policy enforcement and identity |
| “An SSO portal stops app bypasses” | Origins can remain directly exposed | Isolate origin networks |
| “One MFA lasts forever” | Sessions leak; posture and roles shift | Session expiry, re-auth, event revocation |
| “Compliant devices cannot get malware” | Posture signals have visibility limits | Layered endpoint detection |
| “Client header X-Device-Compliant=true suffices” | Easily spoofed by clients | Trusted, bound device attestation |
| “Any IdP-signed token works on any app” | Audience, type, and purpose differ | Validate `iss`/`aud`/expiry/signature |
| “ID tokens are API access tokens” | Different OIDC contracts and audiences | Issue scoped access tokens |
| “Email is a stable global identity” | Emails change and collide across issuers | Use issuer + stable subject |
| “Signed JWT means groups are current” | Tokens/caches carry TTLs and stale grants | Manage freshness and revocation |
| “PKCE makes state unnecessary” | Each mitigates distinct threats | Use `state`/`nonce`/PKCE per OIDC flow |
| “SameSite eliminates all CSRF” | Does not cover all patterns/deployments | Pair with CSRF tokens/Origin checks |
| “IdP logout instantly logs out all apps” | Apps/caches run separate session lifecycles | Design end-to-end logout |
| “X-Authenticated-User proves identity” | Clients can inject raw headers | Strip/overwrite or verify signed assertions |
| “X-Forwarded-For always shows real client IP” | Proxy chains and spoofing distort it | Parse trusted proxy chains only |
| “No origin DNS means unreachable” | Direct IPs/legacy LBs/VPNs stay routable | Block at firewalls/SGs/origin |
| “Checking IPv4 alone suffices” | IPv6 offers separate paths | Dual-stack negative testing |
| “Outbound connectors need no firewalls” | Compromised connectors carry lateral reach | Least-privilege connector access |
| “Edge TLS protects the backend” | Proxies terminate and re-encrypt TLS | Verify every hop |
| “Proxy → origin mTLS authenticates end users” | Proxy identity differs from user identity | Propagate verified user assertions + app auth |
| “TLS passthrough enforces L7 policies” | Proxy cannot see HTTP payloads | Check actual PEP visibility |
| “WebSockets authenticated once stay safe forever” | Access may be revoked mid-stream | Max age, revalidation, teardown |
| “SSH brokers automatically give root” | AuthN and host authZ remain separate | PAM/JIT and host-level controls |
| “Fail open on PDP outage for uptime” | Availability fault becomes security bypass | Fail closed with HA design |
| “Cache keys need only user ID” | Resources, tenants, actions, and context differ | Bind cache keys to full context |
| “A 403 proves the IAP blocked an attacker” | Could originate from backend or another policy | Log `decision_source` clearly |
| “Zero IAP logs means zero bypasses” | Direct origin traffic bypasses IAP entirely | Monitor origin and flow telemetry |
| “Allow all sources to origin for health checks” | Widens attack surface unnecessarily | Allow verified proxy/health sources only |
| “Clean IaC policy means production is safe” | Runtime routes, caches, and configs drift | Verify runtime state and live tests |
| “Changing IdP roles revokes instantly” | Tokens, sessions, and caches hold TTLs | Measure end-to-end revocation latency |
| “Disable MFA to fix login issues” | Destroys security and hides root cause | Debug OIDC/cookies/policy properly |
| “An IAP replaces WAF and DDoS mitigation” | Distinct security layers | Retain edge WAF, DDoS, and rate limits |
| “Testing ALLOW alone proves acceptance” | Leaves bypass and unauthorized paths untested | Run ALLOW + DENY + bypass tests |

## 40. Self-Check Questions

1. What problem does an Identity-Aware Proxy solve that a broad-subnet VPN model may leave open?
2. Why is an IAP only one component of Zero Trust rather than the entire Zero Trust architecture?
3. Distinguish **PEP, PDP, PIP, and IdP** by responsibility and decision role.
4. Does network reachability to a server's IP equate to application access? Why or why not?
5. How does an IAP differ from a plain reverse proxy, API gateway, WAF, and service mesh mTLS?
6. Trace the steps of an IAP-authorized request from browser to backend.
7. How does OAuth 2.0 differ from OIDC in purpose, and how do access tokens differ from ID tokens?
8. Why validate **issuer and audience** instead of JWT signature alone?
9. What checks are required in Authorization Code Flow with **PKCE, state, and nonce**?
10. How does opaque access token verification differ from local JWT validation?
11. Why should principals never be identified solely by email?
12. How does MFA differ from device posture, and why must both be tracked independently?
13. Can a browser-sent **`X-Device-Compliant: true`** header be trusted? Why or why not?
14. How should **UNKNOWN** device context be treated for `finance-admin`?
15. Which technical mechanisms prevent “continuous access evaluation” from being mere buzzwords?
16. Why can keying policy caches solely by user ID trigger cross-tenant leaks?
17. Which attributes belong in **subject, resource, action, and context** policies?
18. What does failing closed on PDP timeout mean, and how does it relate to returning 503?
19. Which security flags and lifetime limits must session cookies enforce?
20. Why does logging out of an IdP not guarantee immediate backend session termination?
21. Why must backends distrust **`X-Authenticated-User`** if clients can inject it directly?
22. When a proxy speaks mTLS to a backend, why does the backend still need end-user authorization?
23. Name at least four paths that can **bypass an IAP** straight to an origin.
24. Why is deleting an origin's DNS record insufficient to stop direct access?
25. Which attack surface does an outbound private connector shrink, and what risks remain?
26. When TLS terminates at an IAP, which TLS hops require verification?
27. Can a passthrough TCP proxy enforce HTTP method-level rules? Why or why not?
28. How do gRPC and WebSocket behavior differ from short HTTP requests under an IAP?
29. If a user is revoked while a WebSocket remains open, what must the proxy do to meet revocation SLOs?
30. How does broker-based ZTNA for SSH/RDP differ from an HTTP reverse proxy?
31. Why can a user allowed into the finance portal still be denied viewing Tenant B's reports?
32. In the public-origin case study, was the flaw at the proxy or the backend boundary?
33. In the wrong-audience case study, why must a validly signed token receive DENY?
34. In the stale-posture case study, which TTLs and latencies must be measured?
35. Which telemetry fields separate **login failures, policy denies, origin 503s, and app 403s**?
36. Why does an IAP ALLOW log entry fail to prove authorized data access on its own?
37. How do you preserve availability during IdP or PDP faults without turning into fail-open?
38. What owner, TTL, and audit controls govern break-glass access?
39. Sketch a test matrix covering employees, `finance-admin`, and contractors across compliant/noncompliant devices.
40. After rolling out an IAP, what evidence proves **zero direct origin bypasses** remain?

## 41. Key Takeaways

**An Identity-Aware Proxy is an access-control enforcement point evaluating identity and context before forwarding requests to protected applications.** Within a **Zero Trust Network Access** architecture, an IAP can replace broad network trust with **per-application, per-resource, or per-action access**. Its architecture pairs **an IdP for authentication, a PEP for enforcement, a PDP for decisions, and PIPs for context**, alongside session governance, auditing, and backend authorization.

Sound design separates **authentication, IAP authorization, and object-level application authorization**. With OIDC/OAuth, validate **issuer, audience, signature, token type, expiry, state, nonce, and PKCE**; for sessions/cookies, enforce TTLs, CSRF protections, logout, and revocation; for posture, use **trusted, fresh signals** rather than self-asserted client headers. Sensitive operations warrant MFA/step-up, yet **a single successful login never equals indefinite authorization**.

**Crucially, every path reaching the origin must be protected**, not solely the primary proxy URL. Lock down **public/private direct paths, legacy LoadBalancers, VPN/peering routes, Kubernetes Pods/NodePorts, and IPv6**, protect proxy → origin hops with TLS/mTLS, and distrust unverified identity headers. Pay close attention to **HTTP/gRPC/WebSocket/SSH**, long-lived connections, machine-to-machine permissions, multi-tenancy, connector blast radii, and the distinction between proxy identity and user identity.

Acceptance testing must tie together **policy versions, token/session/device evidence, proxy ALLOW/DENY outcomes, origin isolation, per-hop TLS, backend tenant authorization, revocation latency, and privacy-preserving logs**. Valid tests prove **entitled principals enter the right apps, unentitled principals or noncompliant devices are denied, unauthorized resources stay protected, and no bypass paths exist**. **An IAP does not replace firewalls, mTLS, WAFs, endpoint security, or application authorization—it coordinates those layers around identity and least privilege.**
