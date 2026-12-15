# Context-Aware Policy by User and Workload

> **Chapter:** Zero Trust Network Access  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Network segmentation, firewalls, VPNs, IDS/IPS, DNS, TLS/mTLS, API gateways, Kubernetes, and cloud infrastructure security.  
> **Focus:** Designing and enforcing access policies driven by **user identity**, **workload identity**, **device posture**, **resource sensitivity**, **session context**, **risk level**, and **time**, using trusted signal evaluation, least-privilege scoping, and dynamic adjustment when context changes.

## 1. What Is a Context-Aware Policy in Zero Trust?

Traditional network controls often treat users “on the VPN” or hosts holding an internal IP as trusted to access broad sets of systems. Across cloud, hybrid work, and microservices, that assumption breaks down: laptops fall behind on patches, credentials get stolen, a compromised workload shares a subnet with sensitive services, and a single NAT IP represents thousands of users.

A **context-aware policy** makes **allow, deny, or conditional challenge** decisions using multiple verified signals evaluated at access time and, where supported, throughout the session lifecycle. Rather than asking *who is calling* alone, it asks:

- **Which principal?** An authenticated human user, service account, SPIFFE workload ID, partner, or automation?
- **Which operation?** Reading a report, modifying a firewall rule, calling a payments API, or querying sensitive records?
- **Which resource?** A specific API, internal app, database, namespace, or tenant object?
- **What state are the device and workload in?** Managed, compliant posture, verified image/provenance, and unexpired credentials?
- **What are the current conditions?** Fresh MFA, active on-call shift, recent endpoint threat alert, zone/connector, risk tier, or revoked group?
- **What is the minimal privilege?** Read-only access, specific endpoints, exact ports, and bounded duration.
- **Should access continue?** If session risk shifts, posture goes stale, or roles are revoked, can enforcement points re-evaluate and cut the session?

**Zero Trust** does not mean “never trust anyone”; it means **never granting implicit trust solely from network location**. Every access grant must be authenticated and authorized under explicit context and tight limits, as modeled in **NIST SP 800-207**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **context-aware policy, RBAC, ABAC, PBAC, network allowlists, ZTNA, and VPNs**.
2. Explain the roles of the **Policy Enforcement Point (PEP), Policy Decision Point (PDP), Policy Engine, and Policy Administrator**, along with attribute providers.
3. Combine **user identity + workload identity + device posture + resource/action + risk + signal freshness** cleanly.
4. Separate **verified signals** from source IPs, HTTP headers, and client-asserted claims.
5. Design **least-privilege access** for web apps, APIs, SSH/RDP, databases, partners, and service-to-service traffic.
6. Apply **step-up MFA, JIT, short-lived credentials, continuous/periodic re-evaluation, and revocation** within real technical limits.
7. Write **illustrative policy-as-code**, JSON decision contracts, and structured audit queries.
8. Build **ALLOW / DENY / STEP_UP / REVOKE** matrices and handle outages when context signals drop or conflict.
9. Integrate **ZTNA with TLS/mTLS, CNI NetworkPolicy, firewalls, DNS, WAFs, IAM, and SIEM** without leaving bypass paths.

## 2. Three Zero Trust Principles Governing Policy Decisions

As articulated in NIST SP 800-207, Zero Trust rests on three operational principles:

| Principle | In Context-Aware Policy | Example |
|---|---|---|
| **Verify explicitly** | Verify identity, device, trust domain, resource, and signal provenance | Never trust `device_compliant=true` sent directly by a browser |
| **Least-privilege access** | Grant minimal operations, apps, and duration | Accountants read `/finance/report` only during work shifts |
| **Assume breach** | Contain lateral movement, monitor telemetry, enable revocation | Approved laptop flagged by EDR → block sensitive sessions |

**No single product turns a system into Zero Trust.** A ZTNA gateway protects remote employee access, yet **backend permissions, workload mTLS, DNS, routing, cloud IAM, and data stores** still require dedicated controls.

### 2.1. Why “Logged In” Is Not the Final Decision

A user may sign in from a compliant machine, only for EDR to flag malware 15 minutes later, an admin to revoke a role, or an API to enter restricted mode. Policy must specify **when signals refresh**, how open sessions respond, and when **step-up** triggers.

### 2.2. Why “In the Office” Does Not Equal Safe

Connecting over an office VLAN, VPN, or private VPC reflects only **network reachability**. A malware-infected workstation on the LAN must still undergo **identity, device, action, and resource authorization** just like remote endpoints.

## 3. Reference Architecture: From Request to Decision

~~~mermaid
flowchart TB
    U[Human user + Managed or BYOD device] --> C[ZTNA client / Browser]
    C --> PEP[PEP: ZTNA Gateway / Proxy]
    W[Workload / CI / ServiceAccount] --> M[Service Mesh / API Gateway PEP]
    PEP --> PDP[PDP / Policy Engine]
    M --> PDP
    IDP[IdP / SSO / MFA / Roles] -. Verified user claims .-> PIP[PIP / Context Providers]
    UEM[MDM / EDR / Device inventory] -. Posture / managed state .-> PIP
    WI[Workload Identity / SPIFFE / Cloud IAM] -. Verified workload claims .-> PIP
    RES[Resource catalog / data classification] -. Resource and action .-> PIP
    RIS[Risk engine / threat intelligence] -. Risk and anomaly signals .-> PIP
    PIP --> PDP
    PDP --> PA[Policy Administrator / Session control]
    PA --> PEP
    PA --> M
    PEP --> A[Private application]
    M --> B[Internal API / Sensitive service]
    PEP -. Access decisions .-> SIEM[SIEM / Audit / Detection]
    M -. Peer / policy decisions .-> SIEM
    PDP -. Policy version / reason .-> SIEM
~~~

**Explanation:**

- **PEP (Policy Enforcement Point):** permits or blocks actual traffic/requests. Can be an identity-aware reverse proxy, ZTNA connector/gateway, API gateway, service mesh proxy, cloud identity-aware service, or app middleware.
- **PDP (Policy Decision Point):** computes access decisions from policies and context; in NIST models, the **Policy Engine (PE)** calculates the decision and the **Policy Administrator (PA)** establishes or tears down the communication path. Real products may bundle these; the diagram is logical.
- **PIP (Policy Information Point):** a common ABAC/policy term denoting **attribute sources** such as IdP, MDM, EDR, asset inventory, and risk engines. Used here for clarity, **not as a mandatory standalone service in every NIST deployment**.
- **Resource:** the protected target—scoped far narrower than “the entire production network” wherever feasible.
- **Telemetry:** logs requests, verified identities, signal ages, policy versions, and outcomes without storing raw credentials.

### 3.1. The PEP Must Sit on the Live Data Path

Strict PDP rules are **useless if clients can reach the backend directly**. Ensure applications cannot be reached via **public origins, NodePorts, VPN routes, secondary LBs, out-of-policy private endpoints, or mesh bypasses**.

### 3.2. Decision Plane Does Not Replace Data Plane

Even when the PDP outputs **DENY**, the PEP must actually **drop forwarding, reject connections, or terminate sessions**. Test **both policy decisions and live network behavior**; never equate dashboard verdicts with network isolation.

## 4. Contextual Signals Worth Collecting

| Attribute Group | Examples | Trusted Sources | Caveats |
|---|---|---|---|
| **Human identity** | User ID, groups/roles, account state | Authenticated IdP/IAM | Display email should not be the sole primary key |
| **Authentication strength** | MFA, phishing-resistant auth, `auth_time` | Signed IdP claims/protocols | Yesterday's MFA may not satisfy sensitive writes today |
| **Session** | Session ID, age, `issued_at`, revocation state | Auth/session service | Unexpired tokens do not prove unchanged entitlements |
| **Device** | Managed, compliant, encryption, EDR health | MDM/UEM/EDR bound to device ID | BYOD lacks managed trust guarantees by default |
| **Workload** | SPIFFE ID, Kubernetes SA, cloud role | mTLS, federation, workload attestation | Never trust an `X-Service-Name` header |
| **Runtime** | Image provenance, attested cluster/namespace, posture | Admission/attestation/control plane | Pod labels can be modified by privileged actors |
| **Resource** | App ID, route, owner, data classification | Service catalog/API router/CMDB | Never take client-asserted “classification” |
| **Action** | Read, export, delete, admin SSH, API method | Protocol-aware server/router/PEP | A TCP tunnel cannot interpret SQL query verbs |
| **Network** | Trusted proxy peer, VPN/connector path, zone | PEP/network telemetry | IP/GeoIP are supplementary, never user identity |
| **Risk** | Sign-in anomaly, EDR alert, account threat score | Bounded-age, sourced risk service | Scores shift; define handling for stale/missing data |
| **Time** | Request time, change window, on-call shift | Server clocks and approval systems | Never rely on client-supplied timestamps |
| **Business context** | Tenant, owner, approved ticket, JIT grant | Verified backend/IAM/ticketing systems | Self-claimed tickets are not approvals |
| **Policy state** | Policy version, exception expiry, resource ACL | Policy repo/PDP | Avoid serving stale cached grants after revocation |

### 4.1. Do Not Collect Signals Simply Because You Can

Collect strictly by **purpose, sensitivity, retention limits, and authorized access**. Location coordinates, device health, and behavioral logs can expose personal information; never turn Zero Trust into **unbounded surveillance**. Many policies need only verified identity, managed-device assertion, app classification, and session freshness.

### 4.2. Distinguish Signals from Conclusions

An **EDR alert=high risk** signal may warrant isolating a sensitive session; a **foreign IP address** does not inherently prove malicious intent. Use risk signals to **adjust assurance requirements**, backed by false-positive workflows and signal-source audits.

## 5. Context Trustworthiness: Provenance, Freshness, Integrity

An attribute like `device.compliant=true` helps only when the PDP knows **who attested it, when, and for which device**.

~~~json
{
  "attribute": "device_posture",
  "value": "compliant",
  "device_id": "managed-device-demo-29",
  "subject_binding": "verified-user-session-17",
  "issuer": "approved-mdm",
  "asserted_at": "2026-11-28T10:00:00Z",
  "expires_at": "2026-11-28T10:05:00Z",
  "verification": "trusted-server-to-server-or-validated-assertion",
  "confidence": "high"
}
~~~

This is an **illustrative schema**, not a mandatory MDM standard. PDPs must check **issuer, binding, timestamps, expiration, and integrity**, never treating client-sent JSON as proof.

### 5.1. Attributes Can Be Valid Yet Outdated

- A laptop passed compliance at 09:00 yet EDR went offline at 09:05.
- An IdP JWT lists `finance-admin`, though membership was revoked mid-session.
- A workload's mTLS cert stays valid after its Pod enters quarantine.
- A policy cache keeps ALLOW after a resource reclassifies from **internal** to **restricted**.

Enforce **maximum age, revalidation triggers, cache TTLs, and revocation propagation** matching sensitivity. Never define “continuous” as promising millisecond checks on every packet.

### 5.2. Missing Never Equals Compliant

If the PDP cannot fetch a critical signal, never default `compliant=true`. Separate states explicitly:

- **VERIFIED_COMPLIANT:** valid, unexpired evidence passes criteria.
- **VERIFIED_NONCOMPLIANT:** fresh evidence fails criteria.
- **UNKNOWN:** no evidence, unenrolled device, or uncertain binding.
- **STALE:** once-valid evidence past its allowed freshness TTL.
- **ERROR:** PIP/MDM/EDR unreachable or signature validation failed.

Map each outcome explicitly to **DENY, STEP_UP, READ_ONLY, REMEDIATION, or bounded exceptions** based on risk. Never allow unknown endpoints into admin tools merely because MDM went down.

### 5.3. HTTP Headers Are Untrusted Data Unless Authenticated

Headers like **X-User, X-Device-Compliance, X-Forwarded-For, X-Workload-ID, and X-Risk-Score** can be forged by clients. Trust them only when **trusted ingresses strip/overwrite untrusted headers**, relay over mTLS or signed channels, and backends cannot be reached around the ingress. Verifying header **origin** differs completely from syntax parsing.

## 6. User Identity: Authenticating Users Reliably

In workforce ZTNA, IdPs provide **OIDC/SAML, MFA, FIDO2/WebAuthn, device binding, and lifecycle controls**. PEPs/PDPs must separate **verified user assertions** from unverified claims.

### 6.1. Essential User Attributes

- **Stable subject ID** scoped to issuer/tenant; display names and emails change.
- **Account enabled/locked/revoked** plus session/token revocation status.
- **Groups/roles/scopes** mapped specifically to the application, not generic org-wide groups.
- **Authentication timestamp and method/assurance** from the IdP.
- **MFA freshness/step-up state** for high-risk actions.
- **Delegation/contractor state, sponsor owner, and expiration** when applicable.
- **Current risk** from a trusted source with timestamp and confidence.

### 6.2. Never Accept Tokens Issued for Another System

OIDC **ID tokens** convey client authentication events, whereas APIs expect **access tokens** minted for their specific resource/audience. Reject tokens with **valid signatures yet mismatched issuer, audience, or token type**. Gateways/backends using opaque tokens rely on introspection; JWT validators must enforce signature, claims, algorithm allowlists, token profile, and caching/revocation rules.

### 6.3. MFA Does Not Replace Entitlement Checks

MFA proves a stronger authentication event. It **does not grant production route modification rights** to users without roles, nor replace change approvals. Sensitive access requires **entitlement, context, fresh MFA, and JIT/approval** together.

### 6.4. Dynamic Changes to User Entitlements

When users transfer out of Finance or leave the company, PDPs must honor **session validity and group revocations** within IdP sync/event/reauth capabilities. Unexpired JWTs do not auto-reflect removed roles. Combine **short-lived sessions, token lifetimes, policy rechecks, and revocation signals** against measured latency targets.

## 7. Device Context: A Supporting Signal, Not User Identity

Laptops managed via MDM/UEM and monitored by EDR emit posture signals such as:

| Posture Signal | Meaning | What Must Not Be Assumed |
|---|---|---|
| **MDM enrolled/managed** | Device belongs to verified management fleet | Does not guarantee malware-free state |
| **Disk encryption** | Stored data meets encryption policy | Does not stop active-session credential theft |
| **OS patch level** | Meets baseline patch threshold | Does not preclude zero-day exploitation |
| **EDR running/healthy** | Agent reports running health and telemetry | Does not prove “absolute safety” |
| **Screen lock / secure boot** | Mitigates physical/boot-stage risks | Does not replace user authentication |
| **Device certificate/key** | Endpoint holds issued machine credential | Can leak or be mismanaged; requires binding |
| **Attestation/TPM support** | Can prove platform security properties | Varies by OS, hardware, and implementation |
| **Last check-in time** | Signal age/freshness | Stale data is never compliant |
| **Threat severity** | High-risk alerts can trigger quarantine | False positives require triage paths |

### 7.1. Bind Devices to the Active Session

Attackers may copy user tokens onto another machine. PDPs must not look up a registered laptop's MDM status and **inherit compliance onto every session of that user**. Enforce **device/session binding** via device-bound tokens, validated posture assertions, or trusted agent/PEP context.

### 7.2. BYOD: Avoid Uncontrolled All-or-Nothing Choices

When personal devices are permitted:

- Restrict low-sensitivity access to **web-only, browser isolation, or read-only modes**.
- Require **managed devices** or isolated virtual desktops/apps for restricted data.
- Avoid forcing invasive monitoring agents for non-sensitive apps without clear justification and legal compliance.
- On sensitive data, **watermarking/DLP/download controls** work only when enforced by the app/PEP—not merely written in policy text.

**A compliant device never grants application rights**; a clean machine can still authenticate an unentitled user.

## 8. Workload Identity: Services and Automation Are Principals Too

Zero Trust covers more than human staff. **Service-to-service calls, CI/CD runners, Kubernetes Pods, VMs, serverless functions, and B2B integration machines** all require verifiable identities.

### 8.1. Workload Identity Sources

| Workload Platform | Usable Evidence | Key Risks |
|---|---|---|
| Kubernetes ServiceAccount + mesh | SPIFFE ID/X.509-SVID over mTLS | Unauthorized Pods running under the same SA |
| SPIRE/SPIFFE | Node/workload attestation and SVIDs | Compromised selectors, agents, or CAs |
| Cloud IAM roles/service accounts | Short-lived tokens / federated credentials | Overly broad trust policies, role impersonation |
| CI/CD workload federation | Workload OIDC tokens bound to issuer/audience/subject | Repo/branch/environment condition bypasses |
| VM identity | Cloud metadata identity, instance attestation, certs | Metadata token theft or host compromise |
| External partner workloads | Client certificates or scoped OAuth client credentials | Key lifecycle, partner trust, rotation gaps |
| Service mesh proxies | Peer mTLS identity from validated certs | Mesh bypass traffic or expired certificates |

### 8.2. SPIFFE ID Is the Identity; X.509-SVID Is the Proof

~~~text
Example SPIFFE ID:
spiffe://prod.example.com/ns/payments/sa/settlement

PDP verifies:
- Certificate chain leads to the right trust bundle.
- URI SAN matches the expected SPIFFE ID.
- Certificate is unexpired and caller proves private key possession.
- Trust domain and principal appear on the allowlist.
- Workload is authorized for the target resource/action.
~~~

**Never trust self-asserted `X-SPIFFE-ID` headers.** Verify workload identity via mTLS, trusted issuers, or protected assertions—and keep it distinct from **human identities** riding through the service.

### 8.3. Never Replace Application Authorization with a Workload Identity

Authenticating **orders** via mTLS to call **payments** does not let orders authorize payments for arbitrary users. The backend must still validate **user, tenant, object, amount, and business action**. Scope service privileges narrowly to cap lateral movement if compromised.

### 8.4. Workload Posture Differs from Device Posture

Workloads rely on **image digests/provenance, admission verdicts, signed deployments, namespace/cluster identity, runtime attestation, node posture, vulnerability policies, and SA mappings**. These supplement security rather than proving binary perfection; fetch them solely from trusted control planes and bind them to the live workload instance.

## 9. Resource Context: Authorizing the Exact Target

Access decisions depend not just on who calls, but on **which resource** is targeted.

Sample classification:

| Resource | Sensitivity Tier | Illustrative Access Policy |
|---|---|---|
| Internal announcement portal | Internal | Employee read + valid token/session |
| Aggregated KPI dashboard | Confidential | Team role + basic device posture |
| Unpublished financial reports | Restricted | Finance role + managed device + recent MFA |
| Cloud IAM / network admin tools | Privileged | JIT approval + phishing-resistant MFA + managed device |
| Payments API | Highly sensitive | Exact workload principal + route + user/tenant auth |
| Data export endpoint | Restricted | Approver/role + data classification + step-up + audit |

### 9.1. Resource Identity Must Come from Trusted Sources

PEPs and API gateways should resolve **app/route/server/resource IDs** from internal router configs or service catalogs—never trusting a client header saying `resource.classification=internal` to downgrade checks. Backends must still enforce tenant and ownership rules.

### 9.2. URL Paths Are Not Complete Resource Authorization

Gateways see `GET /v1/orders/{id}`, yet rarely know whether the caller owns **that specific order ID** without app context. Never substitute a coarse ZTNA allow rule on `/v1/orders/*` for **BOLA/object-level authorization**.

### 9.3. Resource Sensitivity Upgrades Must Trigger Reviews

If an API moves from `internal` to `restricted`, cached grants and open sessions must re-evaluate under updated rules. Resource catalogs require **owners, classifications, versioning, and change audits**.

## 10. Network Context: Helpful, Never Sufficient Alone

ZTNA leverages network context to verify **safe transport paths**, without ever equating **network location with authorization**.

### 10.1. Useful Network Signals

- **Trusted ingress peers** and verified proxy chains.
- **VPN/connector bindings**, endpoint zones, and expected routing paths.
- **Device-local/private links** or verified cloud private endpoints.
- **IP reputation/ASN/GeoIP** treated strictly as bounded-confidence inputs.
- **TLS versions and SNI/hostnames** verified at appropriate boundaries.
- **Egress gateways and DNS resolver paths** when governing outbound traffic.

### 10.2. Never Treat `X-Forwarded-For` or GeoIP as Identity Proof

Traffic behind carrier NAT, VPNs, or CDNs shares source IPs. **`X-Forwarded-For`** can be spoofed unless trusted proxies sanitize it. **GeoIP is approximate**, and legitimate business travelers cross borders. Prioritize **verified identity, device/workload posture, and resource scope** for sensitive actions.

### 10.3. Edge PEPs Do Not Understand All Application Semantics

A TCP proxy protecting **`db.internal:5432`** sees **user, device, host/port, and time**, yet cannot parse **SQL statements** without database-layer integration. Never claim “read-only SELECT” enforcement inside an L4 TCP policy lacking SQL inspection. Enforce **`SELECT/UPDATE`** rights via DB RBAC or database-aware proxies.

## 11. RBAC, ABAC, PBAC, and Context-Aware Policy

| Model | Primary Inputs | Strengths | Limitations |
|---|---|---|---|
| **RBAC** | Assigned user/workload roles | Easy to audit and group | Pure roles ignore device/risk context |
| **ABAC** | Subject, object, action, environment attributes | Rich contextual precision | Depends on signal freshness/provenance |
| **PBAC** | Multi-source conditional policy logic | Decouples authZ logic, versionable | Complexity, conflicts, evaluation latency |
| **ACL/network allowlist** | IPs, groups, routes | Solid for L3/L4 segmentation | Unaware of user/workload identity |
| **Risk-adaptive access** | Dynamic risk levels tuning auth/blocks | Adapts to active threats | False positives, explainability, privacy governance |

**Context-aware policies** usually blend **RBAC + ABAC/PBAC + session/risk checks** rather than requiring mutually exclusive products.

### 11.1. Default Deny Rule

When requests fail to match an allow rule, or miss mandatory context for sensitive operations, enforce **DENY or redirect to remediation/step-up** by design. **Never equate unknown with ALLOW.**

### 11.2. Resolving Policy Conflicts

When an **ALLOW finance read** rule meets a **DENY high-risk device** rule, define clear precedence—typically **explicit deny overrides allow**—followed by constraints like JIT and posture. Never assume ZTNA vendors, OPA, cloud IAM, and service meshes share identical precedence semantics.

### 11.3. Multi-Outcome Decisions

- **ALLOW:** grant access within bounded scope and duration.
- **DENY:** block execution.
- **STEP_UP:** demand stronger assurance (e.g., fresh MFA); PEP blocks until satisfied.
- **REMEDIATION_ONLY:** permit access solely to onboarding, MDM sync, or support remediation flows.
- **READ_ONLY:** usable only where gateways/apps cleanly enforce read vs. write semantics.
- **REVOKE/TERMINATE:** terminate open sessions failing updated policies.

Some PDPs emit **permit/deny** with obligations while PEPs carry out STEP_UP/REMEDIATION; this multi-outcome contract is an **architectural pattern**, not a universal API standard.

## 12. Policy Decision Point, Policy Enforcement Point, and Policy Information Point

### 12.1. Clear Separation of Duties

| Component | Inputs | Responsibilities | On Failure |
|---|---|---|---|
| **IdP** | Logins/MFA, account/role lifecycle | Verifies users; mints tokens/assertions | Never accept tokens for wrong audiences |
| **Device posture provider** | MDM/EDR/device ID | Returns timestamped compliance/risk assertions | Handle unknown/stale per risk matrix |
| **Workload identity provider** | Attestation, SA/cloud role, CSR | Issues/validates workload certs/tokens | Never accept self-declared IDs |
| **Resource catalog** | Owners, routes, sensitivity | Maps resource/action metadata | Prevent clients altering classification |
| **PDP/Policy Engine** | Verified subject/context/resource/action | Computes ALLOW/DENY + obligations | Refuse blind allows on missing critical signals |
| **Policy Administrator** | Decision/session directives | Provisions/tears down communication paths | Handle open sessions upon revocation |
| **PEP** | Connections/API calls, decisions & obligations | Enforces inline on live paths | Eliminate direct-to-backend bypasses |
| **SIEM/Audit** | Decisions, reasons, sessions, versions | Enables forensics and detection | Never read log absence as traffic absence |

### 12.2. PIP Freshness and Signed Attributes

PDPs aggregating multiple PIPs must handle **timeouts, caches, out-of-order events, revoked sessions, clock skew, and conflicts**. If identity is revoked while cached posture says compliant, **invalid user identity must force DENY**—no other positive score can override it.

### 12.3. Layered PEPs

An organization may run a **ZTNA proxy for staff**, an **API gateway for APIs**, **service mesh mTLS/AuthorizationPolicy for workloads**, and **database RBAC for queries**. Share **policy intent and log correlation** across layers without assuming one token or policy format runs natively everywhere.

## 13. Policy Request and Decision Contracts

### 13.1. Aggregated Input Built by PEP from Verified Sources

~~~json
{
  "request_id": "req-demo-410",
  "timestamp": "2026-11-28T10:15:00Z",
  "subject": {
    "type": "human",
    "user_id": "user-pseudonymous-42",
    "issuer": "corp-idp",
    "authenticated": true,
    "role": "finance-analyst",
    "auth_time": "2026-11-28T10:10:00Z",
    "mfa_age_seconds": 300,
    "mfa_verified": true
  },
  "device": {
    "id": "device-demo-17",
    "managed": true,
    "posture": "compliant",
    "assertion_issuer": "approved-mdm",
    "assertion_age_seconds": 80,
    "bound_to_session": true
  },
  "workload": {
    "spiffe_id": "spiffe://prod.example.com/ns/ztna/sa/finance-bff",
    "mtls_verified": true,
    "trust_domain": "prod.example.com"
  },
  "resource": {
    "id": "finance-report-api",
    "classification": "restricted",
    "route": "/v1/reports/{id}",
    "action": "read"
  },
  "environment": {
    "risk": "low",
    "network_path": "approved-ztna-connector",
    "current_jit_grant": null
  }
}
~~~

All values above are **hypothetical**. In production, raw client JSON carrying these fields **cannot be trusted directly**. PEPs/PDPs must verify every assertion and provenance source; **`workload.spiffe_id`** comes from verified mTLS peer certs, never browser payloads.

### 13.2. PDP Output Enforced by PEP

~~~json
{
  "decision_id": "dec-demo-813",
  "request_id": "req-demo-410",
  "effect": "ALLOW",
  "policy_id": "finance-reports-context-v4",
  "policy_version": "4.2",
  "reason_codes": [
    "VERIFIED_USER_ROLE",
    "MANAGED_DEVICE_POSTURE_FRESH",
    "AUTHORIZED_WORKLOAD",
    "RESOURCE_ACTION_ALLOWED"
  ],
  "scope": {
    "resource_id": "finance-report-api",
    "allowed_actions": ["read"]
  },
  "obligations": {
    "max_session_seconds": 600,
    "recheck_posture_after_seconds": 120,
    "audit_level": "security"
  },
  "evaluated_at": "2026-11-28T10:15:00Z",
  "valid_until": "2026-11-28T10:17:00Z"
}
~~~

**`valid_until` and `max_session_seconds` serve different roles**: cached decisions expire before sessions end, forcing periodic re-evaluation. PEPs must **enforce scope**, honor obligations, and log rechecks; fields in JSON provide zero security unless enforced.

### 13.3. Why Record `reason_code`?

A bare 403 does not distinguish **missing role, stale device, aged MFA, policy rollout, or wrong workload identity**. Reason codes speed SOC triage and policy audits without **leaking internal logic to Internet clients**. Give users actionable remediation hints while restricting fine details to protected security logs.

## 14. Initial Evaluation, Re-Evaluation, and Session Continuity

Zero Trust evaluates access beyond initial login—though **continuous** does not mean calling the PDP on every TCP packet. Implementations evaluate:

1. **At session/connection setup:** checking user, device, workload, resource, and risk.
2. **Before sensitive actions:** exports, firewall changes, key issuance.
3. **Periodically:** rechecking posture, session policy, and token state past TTLs.
4. **Event-driven:** upon EDR high-risk alerts, IdP revocations, JIT cancellation, or classification upgrades.
5. **On context shifts:** device switches, workload trust-domain changes, different APIs, or higher resource sensitivity.

### 14.1. Session Timeline

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User / Device
    participant P as ZTNA PEP
    participant D as PDP
    participant S as Signal providers
    participant A as Private App
    U->>P: Login / request restricted report
    P->>S: Fetch verified user + device + risk
    S-->>P: Assertions with freshness/expiry
    P->>D: Evaluate resource/action/context
    D-->>P: ALLOW / scope / TTL / obligations
    P->>A: Forward authorized request
    A-->>P: Application response
    S-->>P: Event: device high risk or session revoked
    P->>D: Re-evaluate affected session
    D-->>P: REVOKE / DENY or remediation
    P-->>U: Stop access according to transport/session semantics
~~~

### 14.2. Connections That Policies Alone Do Not Cut Instantly

- Open **TCP connections** survive cached policy TTL expiry.
- **SSH/RDP/WebSocket/HTTP2 streams** persist unless PEPs support and enforce active disconnect/re-auth.
- If checks happen only at connection open, changing rights **does not automatically stop packets on existing flows**.
- Long backend jobs launched prior to revocation require **transaction and cancellation handling**.
- In-flight requests already past the proxy may finish before revocation events arrive.

**Define clear “revocation-to-enforcement” SLOs per resource class**, validate them in tests, and never promise instant cutoffs when PEPs check only at connect.

### 14.3. Scoped Step-Up Access

A fresh MFA step-up might unlock **one sensitive action for 5 minutes**, never elevating the user network-wide for hours. Afterward, the PDP/PEP must expire temporary elevated access for that exact resource/action.

## 15. Dual Conditions: Both User and Workload Must Be Authorized

Modern requests travel **user → browser → ZTNA → frontend → API gateway → microservice → database**, involving at least two principals:

- **Human subject:** who wants the data/action?
- **Workload subject:** which service handles and forwards calls under mTLS/cloud IAM?

### 15.1. Dual-Principal Matrix

| User State | Workload Identity | Device Context | Resource/Action | Expected Decision |
|---|---|---|---|---|
| Valid finance role | mTLS-verified `finance-bff` | Managed, compliant | Read monthly report | ALLOW within scope |
| Valid finance role | Debug workload | Managed | Read restricted report | DENY (unauthorized workload) |
| Guest lacking finance role | Verified `finance-bff` | Managed | Read restricted report | DENY (user lacks role) |
| Valid finance role | Verified `finance-bff` | Unmanaged | Read restricted report | DENY or remediation per policy |
| Valid finance role | Verified `finance-bff` | Compliant, stale MFA | Export restricted report | STEP_UP if supported |
| Valid finance role | Verified `finance-bff` | High-risk EDR | Export restricted report | DENY/REVOKE |
| No human user; scheduler | Verified `batch-exporter` | Attested workload | Approved internal job | ALLOW via **dedicated machine policy** |
| No human user; unknown service | Unverified identity | N/A | Payments API | DENY |

### 15.2. Never Force “Human Device” Checks Blindly onto Batch Jobs

Machine-to-machine jobs **have no employee laptop**. Never exempt them from policy just for lacking a laptop; define **separate machine-policy branches** requiring **workload attestation, mTLS, CI/Cloud IAM roles, signed deployments, resource/action scopes, and runtime risk**.

Conversely, **human-triggered flows** routed through backend services often need **both delegated user authorization and workload authorization** for sensitive data.

### 15.3. Logical Policy Expressions

~~~text
ALLOW_human_request =
    valid_human_identity
AND human_has_resource_action_permission
AND sufficient_authentication_assurance
AND fresh_and_bound_device_posture_if_required
AND risk_within_approved_threshold
AND valid_workload_identity_on_relevant_hops
AND workload_may_call_destination
AND no_explicit_deny
AND PEP_on_real_data_path

ALLOW_machine_request =
    attested_workload_identity
AND correct_trust_domain_and_audience
AND workload_has_exact_resource_action_permission
AND runtime_or_deployment_posture_if_required
AND risk_within_approved_threshold
AND no_explicit_deny
AND enforcement_on_actual_path
~~~

**These formulas illustrate intent**, not a formal standard protocol. Backends must still verify object-level permissions unseen by the PEP.

## 16. On-Behalf-Of (OBO), Delegation, and Confused Deputy Risks

A frontend microservice like **finance-bff** receives user calls and invokes **report-api**. Report API sees `finance-bff`'s mTLS certificate yet remains unaware of the original end user unless verified delegation context is passed.

### 16.1. How Confused Deputy Happens

A service holding broad read rights can be tricked into fetching records for an unentitled caller. If the backend checks only *whether the calling service is allowed* without checking *which data the human user owns*, the service acts as a **confused deputy**.

~~~mermaid
flowchart LR
    U[Human user A] --> Z[ZTNA PEP / verified identity]
    Z --> F[Finance BFF / workload identity]
    F -->|mTLS + delegated user context| G[Report API]
    G --> P{Human AND workload AND object permission?}
    P -- Yes --> D[Report data]
    P -- No --> X[Deny + audit]
~~~

### 16.2. Passing Delegation Context Safely

- Issue **audience-scoped access tokens targeting the downstream API** via IdP-supported token exchange / OBO flows.
- Bound **scopes, audiences, lifetimes, and delegation chains**—never use one omnibus token everywhere.
- Validate **token type, issuer, signature/introspection, subject, actor, and authZ claims** per profile.
- Never forward **ID tokens** as access tokens unless the API explicitly expects and safely handles that contract.
- Reject Internet-sent **`X-User-ID`/`X-Tenant-ID`** headers; verified proxy headers require stripping, authenticated channels, and bypass locks.
- Never log raw access tokens, refresh tokens, or private keys.

### 16.3. Two Independent Checks

**Report API** must answer: **(a)** may mTLS workload `finance-bff` invoke this endpoint, and **(b)** may user A read report B / tenant C? Satisfying only one is insufficient for user-scoped data.

## 17. Step-Up MFA, JIT, and Time-Based Policies

Certain operations require higher assurance than routine sessions:

| Action | Illustrative Required Context | Outcome When Missing |
|---|---|---|
| View routine portal | Active user, valid SSO | LOGIN/DENY |
| View restricted reports | Role, managed/compliant device, low risk | DENY/REMEDIATION |
| Export sensitive data | Above + fresh MFA + quota/approval | STEP_UP/DENY |
| Admin SSH bastion | JIT entitlement, managed device, short SSH cert, PAM audit | DENY |
| Edit cloud security group | Admin role, change ID, approval, phishing-resistant MFA | DENY |
| Activate break-glass | Emergency workflow, approval/monitoring, expiry | Scoped emergency access |
| CI deploy job | Protected ref/env, short-lived workload identity, approved plan | DENY on trust mismatch |

**Time is a supporting constraint**, never standalone proof. “During business hours” grants zero access when identity, device, or role fails.

### 17.1. JIT Expiry Does Not Automatically Undo Made Changes

An admin granted 10-minute firewall rights can still leave permanent rules behind after JIT expires. Pair JIT with **change expiration, reconciliation, policy-as-code, auditing, and rollback**, not just role timeouts.

### 17.2. Step-Up Must Bind to Session and Action

MFA completed on **another session, another device, or hours ago** must not count as fresh step-up for sensitive mutations. Require session/device binding and verify **`auth_time`/assurance**.

## 18. Third Parties, Contractors, and BYOD Devices

ZTNA commonly replaces broad subnet VPN access for contractors and partners.

### 18.1. Partner Policy Example

~~~text
Principal: external-contractor-verified
Identity provider: partner federation / guest identity
Account lifecycle: approved sponsor + expiration date
Device: managed-by-partner with supported assertion OR browser isolation
Resource: support-ticket-portal (not production VPC)
Actions: view + update own assigned tickets
Session: short-lived, no persistent network routes
Restrictions: no admin APIs, no bulk export, no direct database
Monitoring: access decisions + anomaly detection
~~~

**This illustrates design intent**, not automatic enforcement. The portal still requires **object ownership checks** so contractors view only assigned tickets.

### 18.2. Treating Partner Device Posture Carefully

A device attested compliant by a **partner MDM** is trustworthy only with **formal trust agreements, assertion verification, tight TTLs, identity binding, and incident/revocation procedures**. Never assume partners enforce your internal security baseline.

### 18.3. Never Grant Whole-Network VPN for a Single Portal

For web-compatible apps, prefer **per-app ZTNA access**, omitting routes to databases, admin panels, or private DNS. Non-web protocols still require scoped ZTNA TCP connectors or dedicated gateways tested end to end.

## 19. ZTNA vs. VPN, NAC, Firewalls, and API Gateways

| Technology | Primary Control Focus | Role in Context-Aware Policy |
|---|---|---|
| **Traditional VPN** | Network tunnel between clients/sites and route ranges | Can pair with identity/device checks; must restrict routes and east–west traffic |
| **ZTNA** | Per-app/service access by identity and context | Shrinks network surface; PEP evaluates inline policy |
| **NAC / 802.1X** | Network segment admission by device/identity | Complements physical/LAN admission; does not replace app AuthZ |
| **Firewall/NSG/SG** | L3/L4 allow/deny by IP, port, protocol, zone | Blocks origin bypasses and segments beneath ZTNA |
| **WAF** | HTTP threat filtering at edge | Protects inputs; does not replace identity-aware access |
| **API gateway** | Token checks, scopes, quotas, routes, logs | Strong API PEP; still needs backend object AuthZ |
| **Service mesh mTLS** | Workload-to-workload authentication and policy | Secures east–west calls; lacks end-user context by default |
| **IAM/PAM** | Cloud/control-plane rights and privileged sessions | Governs human/workload entitlements and JIT |
| **EDR/MDM** | Endpoint posture and threat telemetry | Acts as context PIP, not a network PEP |
| **DNS security** | Discovery filtering and validation | Limits malicious destinations; does not authorize callers |

### 19.1. ZTNA Does Not Render VPNs Obsolete

Site-to-site VPNs, legacy protocols, and hybrid links remain useful when properly segmented. What matters is **never equating a VPN tunnel with network-wide trust**. ZTNA can run atop or independently of private networks.

### 19.2. Never Remove Firewalls Because You Deployed ZTNA

If backends keep public IPs and open SGs, attackers **bypass PDP/PEP straight to origins**. Cloud firewalls, segmentation, origin locks, and app auth remain essential per threat model.

### 19.3. “Clientless” Does Not Cover Every Protocol

Browser-based ZTNA handles web apps well. SSH, RDP, SQL, and custom TCP typically need **native clients, brokers, connectors, or protocol-aware PEPs**. Verify exact protocol coverage, session recording, identity propagation, and revocation.

## 20. ZTNA for SSH, RDP, and Database Access

### 20.1. SSH Administration

Use **ZTNA client/gateway → bastion or SSH proxy → managed host** combining SSO, fresh MFA, JIT roles, **short-lived SSH certificates**, and host authorization. Never expose **`0.0.0.0/0:22`** assuming portal SSO shields the SSH daemon.

### 20.2. Remote Desktop

Route RDP through **authenticated gateways with session limits, logging, and source controls**; clipboard, file transfer, and recording policies work only if enforced by the gateway/desktop platform. Writing `disable_copy_paste=true` in a PDP does nothing if the RDP gateway ignores it.

### 20.3. Database Access

A TCP proxy for **`db.internal:5432`** can restrict users/roles/on-call shifts to 30 minutes, yet **`SELECT/UPDATE/DELETE`** still depends on database RBAC and credential management. Database-aware proxies can inspect SQL if verified for your deployment.

### 20.4. Long-Lived Sessions

SSH, RDP, DB pools, and streaming APIs stay open long; configure **idle timeouts, max session ages, periodic identity rechecks, network kill switches, and credential expiration**. When revoking a user, test that **active sessions block within SLO**.

## 21. ZTNA Across Cloud, On-Prem, and Hybrid

~~~mermaid
flowchart LR
    D[Managed laptop / Browser] --> E[ZTNA Edge PEP]
    E --> PDP[PDP + Verified Context]
    E --> C[Outbound Connector in Private Network]
    C --> A[Private App in VPC/VNet]
    C --> B[Legacy On-prem App]
    I[Corporate IdP] -. Identity / MFA .-> PDP
    M[EDR / MDM] -. Device posture .-> PDP
    W[Service Mesh / API Gateway] --> S[Internal Services]
    S -. App AuthZ / mTLS .-> W
~~~

Some ZTNA architectures deploy **outbound-only connectors** from private networks to cloud edges to eliminate inbound firewall ports, though note:

- Not all architectures are outbound-only.
- Connectors require authentication, destination allowlists, HA, logging, and patching.
- Backends must still block **public/direct routes** when only PEP access is intended.
- App/connector mappings must prevent a **connector turning into a subnet-wide proxy**.
- Test DNS resolution, TLS hostnames, and private endpoints independently.

### 21.1. Cloud-Native Identity Differs from ZTNA Identity

Accessing a **private portal** via ZTNA never grants rights to edit cloud security groups. Control planes (AWS/Azure/GCP IAM) need independent policies paired with SSO/PAM and correlated logs.

### 21.2. Multi-Region Failover and Policy Consistency

Region A's edge may run a newer policy version than Region B. Logs should include **PEP ID, region, policy revision, IdP/PIP freshness, and deploy timestamps**; test failover to ensure stale caches never leak permissions.

## 22. Zero Trust in Kubernetes and Service Mesh

### 22.1. Separating East–West and North–South

- **North–south:** user/partner → ZTNA/API gateway → ingress → app.
- **East–west:** app A → app B, typically using workload identity/mTLS and AuthorizationPolicy.
- **Egress:** app → external SaaS/Internet/databases, needing egress identity/policy and sometimes DNS filtering.

Passing ZTNA to reach a frontend never authorizes every Pod in a namespace to call any backend service. Enforce **per-workload identity, NetworkPolicies, service authorization, and propagated user context**.

### 22.2. Workload Identity in the Mesh

~~~text
User: finance-analyst  (verified by IdP)
ZTNA frontend: managed device and session context
Frontend workload:
  spiffe://prod.example.com/ns/finance/sa/finance-bff
Report service:
  spiffe://prod.example.com/ns/reporting/sa/report-api

Checks:
  1. User may view restricted finance report?
  2. Frontend workload may call report-api?
  3. Device/session still meets policy?
  4. Report API enforces tenant/object ownership?
  5. Network route is limited to intended paths?
~~~

**mTLS verifies the workload**, not the **end user**. Pass signed delegated user tokens or equivalent assertions rather than unverified username headers.

### 22.3. Istio/Ambient and Enforcement Points

With Istio sidecars, Envoy handles both L4 and L7 policies. In **Istio ambient**, **ztunnel** handles L4 identity/mTLS while **waypoints** handle many L7 policies. Attaching an L7 AuthorizationPolicy solely where **ztunnel cannot parse HTTP** fails to enforce as expected. Target the right proxy and **block direct-to-workload paths bypassing waypoints** whenever L7 policy is required.

### 22.4. Namespaces Are Not Comprehensive Access Controls

Kubernetes Namespaces organize resources without **blocking Pod-to-Pod traffic automatically**. Enforce and test CNI NetworkPolicies/mesh rules, and lock down Pod creation on privileged ServiceAccounts via RBAC/admission control so rogue Pods cannot impersonate trusted mTLS principals.

## 23. Policy Re-Evaluation, Caching, and Revocation

At 10,000 requests/second, calling every PIP/IdP synchronously per request is often unviable. **Caching** preserves performance while increasing context propagation lag.

### 23.1. Types of Caches

| Cache | Contents | Stale Cache Risk |
|---|---|---|
| **IdP token/JWKS** | Signing keys, user claims | Revoked tokens or group removals lag |
| **Device posture** | Compliance/risk assertions | Compromised endpoint keeps ALLOW |
| **Authorization decision** | ALLOW for specific resource/action | Policy/restriction edits lag at PEP |
| **Workload SVID/trust bundle** | Certs/CAs and trust domains | Revoked issuer/peer remains trusted |
| **Resource catalog** | Resource classification/owner | Upgraded restricted resource keeps old policy |
| **DNS/routing** | Targets/connectors | App shifts route and bypasses policy |
| **Session state** | Active connections/entitlements | Revoked users keep open TCP/WebSockets |

### 23.2. Designing Cache Keys

Never key ALLOW decisions solely on **user ID** or **source IP**. Include at least **principal, device binding, workload identity, resource, action, policy version, and context freshness**—invalidating or re-evaluating whenever any key input changes.

### 23.3. Scaling TTLs by Risk

- Low-sensitivity portals can use longer sessions while keeping revocation paths.
- Privileged/admin actions require **fresh MFA and short decision TTLs**.
- Short-lived certs cut credential theft windows yet leave active connections open until dropped/expired.
- High-risk events should trigger **event-driven re-evaluation** where supported, never merely waiting on token expiry.

**No single TTL fits every system.** Set **revocation latency SLOs**, measure them in staging, and document residual windows for risk owners.

### 23.4. Shared Signals/CAEP

Some identity ecosystems exchange **security events such as session revocation, credential shifts, or device risk** to prompt re-evaluation (see **OpenID Shared Signals / CAEP**), though support, schemas, auth, and enforcement vary by product. **Receiving an event never closes a TCP socket** unless the PEP acts on it.

## 24. When the PDP, IdP, MDM, or Connector Fails

### 24.1. Separate Authorization Outages from Logging Outages

- **PDP unavailable:** never default open for admin/restricted apps; deny or honor **bounded pre-approved sessions** per risk policy.
- **IdP unavailable:** reject unverified tokens; handle existing valid sessions strictly under explicit policy.
- **MDM/EDR unavailable:** never fabricate compliant status; use **UNKNOWN/STALE** and remediate/deny by resource class.
- **ZTNA connector unavailable:** valid requests fail as an availability outage, not an authorization deny.
- **SIEM/log exporter unavailable:** manage via audit criticality, buffering, backpressure, and alerts; **never disable AuthorizationPolicy** to keep logs moving.
- **Risk engine unavailable:** apply **pre-approved fallbacks**, keeping strict denials on admin/exports.

### 24.2. Degradation Matrix

| Resource/Action | Missing Critical Signal | Safe Fallback Suggestion |
|---|---|---|
| Public status page | Sensitive user/device context unneeded | Serve per public access policy |
| Internal low-risk portal | Risk telemetry briefly unavailable | Allow active approved sessions within short TTL if risk owner accepts |
| Restricted report | Device posture stale | DENY or remediation until re-attested |
| Admin SSH / cloud network edit | MFA/JIT/PDP unverifiable | DENY; fall back to audited emergency workflow if needed |
| Financial data export | DLP/authorization unreachable | DENY instead of unmonitored exports |
| Critical machine health path | CA/control plane outage | Bounded behavior within cert lifetime/availability plan; keep mTLS active |
| Incident break-glass | Federation/IdP outage | Owner-tracked emergency flow with logs and tight expiry |

**Never wave away restricted-access fallbacks as generic “fail open for availability”.** Every exception demands an owner, risk acceptance, expiry, and testing.

### 24.3. Caching and Availability Never Replace Origin Security

A resilient cached PEP means nothing if a public backend permits direct bypasses. Secondary failover gateways must maintain **policy parity, cryptographic identity checks, and audit logging**, never dropping down to “direct open routes”.

## 25. Preventing Bypass Paths and Lateral Movement

### 25.1. Common Bypass Vectors

| Bypass Vector | Why It Is Dangerous | Mitigation |
|---|---|---|
| **Public origin IP** | Traffic skips ZTNA/WAF | Origin firewalls, private endpoints, authenticated upstreams |
| **Direct LB/NodePort** | Skips API gateway/mTLS/waypoint | SGs/NSGs, admission control, NetworkPolicy |
| **Over-broad bastion/VPN subnet** | Users reach whole network instead of target app | Per-app access, segmentation, tight routes |
| **Untrusted forwarding headers** | Spoofs user/device/workload claims | Strip/overwrite at ingress; authenticate metadata |
| **Shared service accounts** | Compromised workload impersonates peers | Separate SAs, admission/RBAC, exact principals |
| **Broad trust-domain aliases** | Dev/partner treated as prod | Exact trust domains/principals, scoped federation |
| **Legacy admin endpoints** | Bypasses PEP and auditing | Inventory, disable, restrict to private JIT |
| **Alternate DNS / IPv6** | Secondary names or AAAA records route differently | DNS governance and dual-stack origin locks |
| **Direct service-to-service paths** | Skips L7 gateway policies | mTLS/mesh AuthZ + CNI rules |
| **Over-broad CI workload roles** | PR branches/attackers assume deploy privileges | Restrict OIDC `iss`/`aud`/`sub` to protected refs |
| **Orphaned connectors/routes** | Leftover access paths post-migration | Periodic cleanup, asset owners, expirations |

### 25.2. Never Test Only the Primary Path

Getting HTTP 200 via a browser through ZTNA **proves only the happy path works**. Test **from unauthorized sources** over backup paths, direct origins, alternate DNS names, NodePorts, IPv6, and active VPN routes **within authorized lab scope**.

### 25.3. STRIDE Threat Model

- **Spoofing:** forging user assertions, posture headers, or SPIFFE principals.
- **Tampering:** altering policies, PIP TTLs, cloud connectors, or allowlists.
- **Repudiation:** missing decision IDs, session actors, sources, or policy revisions.
- **Information Disclosure:** PEP bypasses, broad resource grants, token leaks.
- **Denial of Service:** PDP/connector outages, expired certs, synchronous PIP bottlenecks.
- **Elevation of Privilege:** self-granting admin/CI rights, privileged SAs, action-unbound step-up.

**Governance flaws break identity-aware controls too**: an actor permitted to edit policies or mint service accounts can bypass cryptography altogether.

## 26. Policy-as-Code: OPA/Rego Example for User + Device + Workload

Below is an illustrative **read-only** policy for a restricted resource. OPA/Rego can serve as a **PDP**, yet the **PEP must still query the PDP, verify inputs, and enforce decisions**.

### 26.1. Sample Rego (Rego v1)

~~~rego
package ztna.finance

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.subject.type == "human"
    input.subject.role == "finance-analyst"

    input.subject.mfa_verified == true
    input.subject.mfa_age_seconds <= 600

    input.device.managed == true
    input.device.posture == "compliant"
    input.device.bound_to_session == true
    input.device.assertion_age_seconds <= 300

    input.workload.mtls_verified == true
    input.workload.spiffe_id == "spiffe://prod.example.com/ns/ztna/sa/finance-bff"

    input.resource.id == "finance-report-api"
    input.resource.classification == "restricted"
    input.resource.action == "read"

    input.environment.risk == "low"
    input.environment.network_path == "approved-ztna-connector"
}
~~~

**Intent:** return ALLOW only when **every mandatory predicate holds**. Missing attributes fail evaluation and fall back to **`default allow := false`**. While Section 13's JSON shows both `auth_time` and `mfa_age_seconds`, implementations must **standardize input schemas** and compute `mfa_age_seconds` server-side from verified timestamps rather than client values.

### 26.2. Important Caveats

- This snippet omits **RBAC/resource ownership, explicit deny precedence, exception workflows, cryptographic device attestation, and revocation logic**.
- **MFA age** must be derived by the PEP/PDP from trusted authentication timestamps—never raw browser JSON.
- **Workload identity** must come from verified mTLS peer certificates—never unverified string fields.
- **`finance-analyst` role** requires verified IdP claims and resource scopes, plus backend object checks.
- Supporting **STEP_UP** requires explicit decisions/obligations rather than lumping every non-ALLOW into 403.
- Policy evaluation alone enforces nothing on the network; verify inline PEPs and bypass blocks.

### 26.3. Common Logic Flaw: Letting Risk Scores Override Hard Denies

Never write logic like “strong MFA + compliant device overrides missing role”. **Valid identity, granted entitlement, absence of explicit deny, and target resource match** must remain hard gates. Risk scores only add constraints or tighten responses—they never conjure missing privileges.

## 27. Policy Contracts, Ownership, and Change Control

Policies need **versioning, testing, approvals, and rollback**; never hand-edit production allowlists without tracking which gateway enforces which revision.

### 27.1. Illustrative Policy Intent in YAML

~~~yaml
# Architectural pseudocode. NOT a native ZTNA vendor configuration.
policy:
  id: "finance-reports-context-v4"
  version: "4.2"
  owner: "finance-security"
  enforcement: ["ztna-pep", "api-gateway", "report-api"]
  default_action: "DENY"
  scope:
    resource: "finance-report-api"
    actions: ["read"]
  human_requirements:
    identity:
      issuer: "corp-idp"
      role: "finance-analyst"
      active_account: true
    mfa:
      required: true
      max_age_seconds: 600
    device:
      managed: true
      posture: "compliant"
      max_assertion_age_seconds: 300
      session_binding_required: true
  workload_requirements:
    peer_mtls: true
    allowed_principals:
      - "spiffe://prod.example.com/ns/ztna/sa/finance-bff"
    required_trust_domain: "prod.example.com"
  environment_requirements:
    risk_max: "low"
    trusted_entrypoint: "approved-ztna-connector"
  deny_when:
    - "identity_unverified_or_revoked"
    - "critical_context_missing_or_stale"
    - "workload_principal_not_allowed"
    - "resource_or_action_not_allowed"
    - "explicit_security_deny"
  decisions:
    on_expired_mfa: "STEP_UP_IF_OTHER_REQUIREMENTS_PASS"
    on_noncompliant_device: "REMEDIATION_ONLY"
    on_high_risk: "DENY_OR_REVOKE"
  lifecycle:
    authorization_cache_ttl_seconds: 120
    session_absolute_max_seconds: 600
    audit_policy_decision: true
    require_post_deploy_allow_deny_tests: true
~~~

**Note:** this is a **logical contract**, not a portable DSL run natively across ZTNA vendors. Translate it into specific PEP/PDP/IdP/posture rules, align semantics (**implicit allow, deny precedence, challenge behavior, session continuity, cache TTLs**), and run production canary tests.

### 27.2. Multi-Stage Change Control Pipeline

~~~mermaid
flowchart LR
    R[Policy owner proposes PR] --> L[Schema validation + lint]
    L --> T[Positive/negative policy tests]
    T --> V[Independent security review]
    V --> D[Deploy to staging]
    D --> C[Canary PEP + PDP]
    C --> M[Compare decisions, latency, user impact]
    M --> P[Controlled production rollout]
    P --> A[Audit, drift detection, rollback readiness]
~~~

### 27.3. Separation of Duties

**Rule authors**, **exception approvers**, **PEP deployers**, and **auditors** must not silently grant themselves permissions, bypass branch protection, or disable logging. Changes touching admin access or partner/prod links require formal owners and risk-appropriate approvals.

### 27.4. Shadow Mode Helps Evaluate, Not Enforce

A PDP running in monitor/shadow mode logs **would-deny** verdicts to gauge false positives prior to rollout. **Monitor-mode hits never count as blocked traffic.** Reports must distinguish **policy matched, planned action, and enforced outcome**.

## 28. Auditing and Security Event Logs for Context-Aware Policies

Every security event should answer:

- **Who?** Verified human principal, workload principal, device ID.
- **What?** Resource ID and action—not merely raw URL/IP.
- **Where enforced?** PEP/gateway/mesh/backend and traffic path.
- **Why?** Policy ID/version, reason codes, signals checked or missing.
- **Outcome?** ALLOW, DENY, STEP_UP, REVOKE, remediation, and final disposition.
- **When?** `event_time`/`ingest_time`, session/recheck timestamps.
- **Correlatable?** `decision_id`, `request_id`, `trace_id`, and protected pseudonymous session ID.

### 28.1. Sample Security Event JSON

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-demo-313",
  "event_time": "2026-11-28T10:16:45.320Z",
  "event_type": "ZTNA_CONTEXT_DENIED",
  "event_source": "ztna-pep",
  "pep_id": "edge-pep-a",
  "region": "region-a",
  "decision_id": "dec-demo-814",
  "session_id": "session-pseudonymous-17",
  "request_id": "req-demo-411",
  "human_subject": "user-pseudonymous-42",
  "device_id": "managed-device-demo-17",
  "workload_principal": "spiffe://prod.example.com/ns/ztna/sa/finance-bff",
  "resource_id": "finance-report-api",
  "action": "export",
  "policy_id": "finance-reports-context-v4",
  "policy_version": "4.2",
  "result": "DENY",
  "final_disposition": "BLOCKED_BY_PEP",
  "reason_codes": ["MFA_NOT_FRESH", "ACTION_NOT_AUTHORIZED"],
  "signals": {
    "identity_verified": true,
    "device_posture": "compliant",
    "device_posture_age_seconds": 80,
    "risk": "low",
    "workload_mtls_verified": true
  }
}
~~~

This is an **illustrative schema**. A blocked TCP connection lacks HTTP request/trace IDs, so leave those fields **`null`/absent** rather than inventing fake values. **`final_disposition` at the PEP** differs from PDP decisions if enforcement fails.

### 28.2. Protecting Sensitive Log Fields

**Never log raw JWTs, SAML assertions, Authorization headers, refresh tokens, MFA codes, private keys, device cert secrets, full cookies, entire request bodies, or unnecessary precise user locations.** Even IPs, user IDs, device IDs, posture, and risk scores can constitute personal data; enforce retention, RBAC, tenant scoping, and access auditing.

### 28.3. Decisions Differ from Authentication Events

An IdP **login success** does not guarantee resource ALLOW. A PEP **DENY** can arise from missing entitlements despite MFA. A **backend 403** can happen post-ZTNA ALLOW due to object-level checks. Always log **`decision_source`** so all 403s do not get mislabeled as “ZTNA blocks”.

### 28.4. Log Pipelines Need Health Monitoring

Track **exporter heartbeats, queue depth, dropped events, schema parse errors, ingest lag, retention changes, and log admin access**. **Zero DENY events** never proves attacks stopped if the exporter died.

## 29. Detection Engineering and Anomalous Behavior

| Detection Hypothesis | Signal Sources | Benign Explanations / False Positives |
|---|---|---|
| **Single user gets DENY across many resources** | PEP decisions, resource IDs, reasons | Incomplete role onboarding |
| **Spike in MFA step-up failures** | IdP/PEP events, enrollment logs | User changed devices or MFA methods |
| **Device turns noncompliant right after login** | MDM/EDR timestamps + sessions | Agent upgrade, sensor lag |
| **High-risk user retains ALLOW session** | Risk events + PEP revocation state | Delayed events or approved exception |
| **Workload principal calls off-baseline APIs** | Mesh mTLS peer IDs + endpoints | New canary deploy missing from inventory |
| **CI workload role assumed from unexpected branch** | OIDC federation trust, CI audits | Legitimate workflow refactor |
| **Privileged admin access outside JIT** | PAM/IAM grants, session logs | Approved emergency access |
| **Policy flipped DENY → ALLOW** | Policy version/change logs | Planned business rollout |
| **ZTNA direct-origin bypass** | Cloud firewall/flow logs, app access logs | Approved health probes / emergency path |
| **Stale device posture reused** | Assertion age, PDP decision TTLs | Posture exporter delay / clock skew |
| **Cross-tenant access past ZTNA ALLOW** | Backend object AuthZ logs | App bug / faulty delegation |
| **PEP/PDP logging gap** | Heartbeats, expected ingress volume | Planned collector maintenance |
| **Unmeshed plaintext service calls** | Mesh telemetry + CNI flows | Migration or legacy exception |
| **Unusual exports from compliant device** | Resource audits, DLP, user & workload | Legitimate month-end bulk reporting |

### 29.1. Do Not Equate IP Shifts with Identity Compromise

Users share VPN exit/NAT IPs or switch IPs while roaming. Never fire an account-compromise alert on **a single IP change**. Rely on **verified subject/session/device/workload identities, resource/action scopes, risk trajectories, and behavior baselines**.

### 29.2. Alerts Should State Clear Hypotheses

~~~json
{
  "alert_id": "alert-demo-900",
  "detector": "session_allowed_after_high_risk_signal",
  "severity": "high",
  "confidence": "requires_timeline_validation",
  "subject": "user-pseudonymous-42",
  "affected_resource": "finance-report-api",
  "risk_signal_event": "risk-demo-81",
  "pep_decision_event": "evt-demo-313",
  "expected_action": "REVOKE_OR_DENY",
  "triage": "Compare risk assertion event time, arrival time, decision TTL and active-session behavior"
}
~~~

Late-arriving risk events often reveal **re-evaluation lag** rather than intentional PEP bypass. Always compare **`event_time`/`ingest_time`**, clock skew, and active policy versions.

### 29.3. Measure Effectiveness, Not Just Raw DENY Counts

High DENY volumes often point to **broken role mappings**, while zero DENYs may hide **bypasses or broken logging**. Evaluate coverage, incident containment speed, false-positive friction, and unauthorized reachability tests instead.

## 30. SIEM Queries for Investigating Contextual Decisions

Queries below use conceptual SQL over hypothetical tables **`normalized_ztna_decisions`** and **`normalized_identity_events`**. Adapt to your real SIEM schema and query permissions; never query out-of-scope tenants or users.

### 30.1. Tracing One Session and Decision Shifts

~~~sql
SELECT event_time, ingest_time, event_id, decision_id,
       human_subject, workload_principal, resource_id, action,
       policy_version, result, final_disposition, reason_codes
FROM normalized_ztna_decisions
WHERE session_id = 'session-pseudonymous-17'
ORDER BY event_time, event_id;
~~~

### 30.2. Detecting Stale Device Assertions

~~~sql
SELECT event_time, device_id, human_subject, resource_id,
       device_posture_age_seconds, result, policy_id
FROM normalized_ztna_decisions
WHERE device_posture_age_seconds > 300
  AND resource_id = 'finance-report-api'
  AND event_time >= TIMESTAMP '2026-11-28 10:00:00'
ORDER BY event_time;
~~~

An **ALLOW with stale signals** warrants investigation if policy demands `max_age=300`. Still check the **active policy version and cached decision age** before concluding a bug.

### 30.3. Correlating Risk Signals with Revoke Decisions

~~~sql
SELECT i.event_time AS risk_event_time,
       i.subject_id, i.event_type AS risk_event,
       z.event_time AS decision_time, z.result,
       z.policy_version, z.pep_id
FROM normalized_identity_events i
LEFT JOIN normalized_ztna_decisions z
  ON z.human_subject = i.subject_id
 AND z.event_time >= i.event_time
 AND z.event_time < i.event_time + INTERVAL '15' MINUTE
WHERE i.event_type = 'HIGH_RISK_SESSION'
  AND i.event_time >= TIMESTAMP '2026-11-28 10:00:00';
~~~

**This is not automatic proof:** joining solely by user and time can cross-match unrelated sessions. Production queries should correlate via **stable session/device IDs and verified event links**, respecting arrival lag and retention bounds.

### 30.4. Checking Policy Rollout Parity Across PEPs

~~~sql
SELECT pep_id, region, policy_version, result,
       COUNT(*) AS decision_events
FROM normalized_ztna_decisions
WHERE event_time >= TIMESTAMP '2026-11-28 10:00:00'
GROUP BY pep_id, region, policy_version, result
ORDER BY pep_id, policy_version;
~~~

**`COUNT(*)` counts decision events**, not unique users or requests. Single users generate multiple decisions and exporters replay duplicates; deduplicate by `event_id` and select proper denominators.

## 31. SLOs and Dashboards for Context-Aware Access

| Category | Recommended Metric | Notes |
|---|---|---|
| **Coverage** | % of protected apps reachable **only via PEP** | Verify via direct-route tests, not config guesswork |
| **Identity** | % of decisions with verified user/workload identity | Explicit public portals are valid exceptions |
| **Posture** | % of sensitive decisions using fresh device/workload signals | Never count Unknown as compliant |
| **Enforcement** | % of PDP DENYs blocked cleanly by PEP | Verify `final_disposition` |
| **Revocation SLO** | Elapsed time from revoke/high-risk signal to PEP teardown | Include long-lived connections |
| **Policy drift** | % of PEPs running target policy version | Multi-region failovers commonly lag |
| **Availability** | PEP/PDP/connector health, p95/p99 decision latency | Never trade unrestricted access for latency |
| **User impact** | False deny rate, step-up completion, help-desk volume | Excessive challenges drive operational friction |
| **Machine identity** | Expiring certs, attestation failures, mTLS denies | Track expiry and trust domain per env |
| **Telemetry** | Log ingestion lag, dropped events, missing heartbeats | Never rely on total DENYs alone |
| **Privilege** | JIT grant lifetimes, expired-but-active sessions | Role expiry differs from mutated-resource cleanup |
| **Privacy** | Audit reviews, retention breaches, redaction failures | Security logs themselves contain sensitive data |

### 31.1. Never Put User/Session IDs in Metric Labels

**User IDs, device IDs, IPs, request IDs, trace IDs, and token IDs** explode cardinality and risk leaking sensitive identifiers. Keep metric labels bounded—**resource class, policy ID, reason code, region, PEP version, verdict**—and keep granular IDs inside RBAC-protected logs.

### 31.2. Choose Accurate Denominators

Compute **STEP_UP rates** over step-up-eligible operations, and revocation success rates over **sessions targeted for revocation**—not all logins. Where ZTNA instruments web traffic yet misses SSH sessions, dashboards must explicitly state **coverage boundaries**.

## 32. Implementation Runbook for User and Workload Context-Aware Policies

### Step 1 — Inventory and Classify Resources

Catalog apps, APIs, admin endpoints, databases, cloud accounts, and workloads. Assign **owners, classifications, routes/protocols, network paths, identity rules, and compliance scope**, mapping public/private/VPN/NodePort exposure and TLS status.

### Step 2 — Model Principals and Threats

Identify **human users/roles, contractors/guests, CI automation, Kubernetes SAs/SPIFFE IDs, and cloud roles** alongside **credential theft, unmanaged devices, role escalation, direct origins, gateway bypasses, lateral movement, and confused deputies**.

### Step 3 — Establish Sources of Truth

Select **IdP, MFA/assertion providers, MDM/EDR, workload identity issuers, resource catalogs, policy repos, and risk engines**. Document **issuer, binding, max age, failure behavior, owner, and audit** for every signal.

### Step 4 — Place Enforcement Points

- ZTNA edge/connectors for human private-app access.
- API gateways for token/scope validation and route permissions.
- Service mesh mTLS/AuthorizationPolicies for service-to-service traffic.
- NetworkPolicies/firewalls/SGs/NSGs blocking direct origins and lateral movement.
- Backend AuthZ for object/tenant/business operations.
- PAM/DB/SSH gateways for privileged protocols.

### Step 5 — Author Least-Privilege Policies

Map **principal → device/workload posture → resource → action → contextual constraints → decisions/obligations**. Default to DENY when critical attributes are missing or stale. Separate **human policies from non-human policies**, never mixing bearer tokens.

### Step 6 — Policy-as-Code and Signal Integrity Testing

Version policies in Git with schema checks, peer review, linting, and unit tests; test **spoofed headers, wrong issuer/audience/time, group revocations, stale MDM assertions, and SPIFFE peer verification**. Ensure decision IDs and policy versions emit cleanly to logs and enforce at PEPs.

### Step 7 — Staging ALLOW / DENY / STEP_UP / REVOKE

Test legitimate calls, wrong roles, wrong workloads, unmanaged/stale devices, high risk, revoked tokens, aged MFA, and live sessions. Measure **actual PEP behavior**, not solely PDP JSON outputs.

### Step 8 — Canary and Failover

Roll out to one app/group while watching PEP/PDP latency, support volume, and app SLIs. Test multi-region PEPs, alternate DNS names, IPv4/IPv6, connector failover, session caches, and direct-origin blocks.

### Step 9 — Continuous Operations

Track policy drift, unauthorized allows, privileged grants, device compliance rates, mTLS cert expirations, risk event propagation, SIEM health, and periodic access reviews. Offboard stale rights tied to employment/contract lifecycles.

### Step 10 — Recovery and Decommissioning

Maintain policy rollbacks, HA recovery for PIP/PDP/connectors, audited emergency flows, and cleanup of retired apps, connectors, and routes—never leaving **legacy VPN/public origins** as permanent backdoors.

~~~mermaid
flowchart TD
    A[Resource inventory + classification] --> B[Verified user/workload/device sources]
    B --> C[PEP placement + network bypass inventory]
    C --> D[Least-privilege policy versioned in Git]
    D --> E[Static checks + positive/negative tests]
    E --> F{Correct ALLOW DENY STEP_UP REVOKE?}
    F -- No --> R[Correct PIP/PEP/schema/policy]
    R --> E
    F -- Yes --> G[Canary release]
    G --> H[Monitor latency, signal freshness, revocation SLO]
    H --> I[Review drift, incident lessons, rotate credentials]
~~~

## 33. Runbook for Handling Wrongful User DENYs

### Scenario

An entitled Finance employee gets **403/Access Denied** reading reports right after an EDR client upgrade, having worked fine previously. Never resolve the ticket by granting **allow-all** or stripping device posture rules.

### Phase 1 — Pinpoint the Rejection Layer

1. Pull **request/decision ID, UTC timestamp, user pseudonym, device ref, resource/action, and PEP** from authorized logs.
2. Separate **PEP deny, IdP error, stale MDM, connector outage, and backend 403**; never blame ZTNA blindly on every 403.
3. Inspect **policy ID/version, signal issuer, assertion age, current roles/MFA freshness, and risk status**.
4. Confirm whether the request hit the **right gateway** or a direct backend path.
5. Compare peers on the same app/region/policy; widespread blocks post-rollout point toward config or issuer faults.

### Phase 2 — Controlled Resolution

| Confirmed Cause | Remediation Path |
|---|---|
| Stale MDM posture | Trigger device MDM check-in/sync; never forge compliant status |
| High-risk EDR flag | Run security/endpoint triage prior to restoring sensitive access |
| Expired MFA freshness | Prompt user for step-up auth on target session/action |
| Legitimately revoked role | Keep DENY; direct user to formal access-request workflow |
| Broken role mapping | Fix IdP/group mapping under owner approval |
| Wrong workload certificate principal | Fix service identity/trust without disabling mTLS |
| Faulty policy rollout | Roll back narrowly to approved policy version + negative tests |
| Connector/PEP outage | Restore availability; never open direct-origin bypass |
| App object-level deny | Check app/tenant rights; ZTNA ALLOW never overrides app AuthZ |

### Phase 3 — Verification

Verify both **entitled Finance user/device → ALLOW** and **guest or unmanaged device → DENY**, plus **export step-up**. Confirm `reason_code` logs omit excess credentials/PII, revocation holds, and session TTLs apply.

### Phase 4 — Postmortem

For sensor/lag faults, add **staleness alerts, user remediation flows, and PIP timeout metrics**. For policy bugs, add regression tests. Never create ownerless, non-expiring exceptions merely “to shrink ticket queues”.

## 34. Incident Runbook: Compromised Account or Workload Identity

### 34.1. Compromised Account Session

SOC receives a high-risk sign-in plus an EDR alert during an active ZTNA session authorized for financial reports.

**Step 1 — Triage:** verify identity, device/session binding, timestamps, resource/action, PEP verdicts, and risk signal provenance—never judge from GeoIP alone.

**Step 2 — Containment:** use IdP/PEP controls to **revoke sessions/tokens, terminate protected connections, block the device, and restrict resource-specific permissions** per incident plan. Account for **cache propagation lag and long-lived SSH/RDP/WebSocket connections**.

**Step 3 — Investigation:** confirm data access/exfiltration via app logs, DLP, DNS, egress, proxy, and cloud audit logs; “high risk” does not automatically prove theft.

**Step 4 — Recovery:** issue fresh credentials safely, remediate endpoint compromise, close MFA/session-binding gaps, and verify **ALLOW/DENY/revoke** tests.

### 34.2. Compromised Workload Key or CI Identity

A CI role or mesh workload can be abused to call sensitive APIs under a legitimate identity.

- Identify **SPIFFE ID/cloud role, cert/credential scope, issuer/trust domain, CI repo/ref, last issuance, and usage logs**.
- Restrict resource/route rights, **block new issuance/role assumptions**, and quarantine workloads/pipelines without destroying forensic evidence.
- For leaked certs, execute **rotation/trust updates and active-session revocation** per mesh capability; **deleting Pods does not automatically invalidate leaked certs immediately**.
- Audit **user delegation**: compromised workloads may misuse service rights to fetch cross-user data despite passing mTLS.
- Harden **CI branch/environment rules, SA bindings, CA/issuers, and cloud IAM trusts**, scanning for excess rights.
- Rotate the global root CA only when incident severity/evidence warrants it; leaf compromise and issuer compromise require distinct scopes.

### 34.3. Containment Must Not Introduce New Bypasses

Never respond by **disabling mTLS, opening `0.0.0.0/0` to backends, turning off device posture, or opening all-finance access for 24 hours**. Urgent needs must use **approved, monitored, scoped, expiring emergency channels** followed by postmortems.

## 35. Twelve Practical Scenarios

### Scenario A — VPN User Reaches Entire Subnet

**Symptom:** Staff connect via VPN for one portal yet can probe databases or bastions across the same CIDR.

**Issue:** **Network segment** access got confused with **application access**. Move appropriate apps behind **per-app ZTNA**, trim VPN routes, block lateral paths via SGs/firewalls/NetworkPolicies, and require app/DB authentication. Adding VPN MFA while leaving whole subnets open fixes little.

### Scenario B — Entitled User on Unmanaged Endpoint

**Symptom:** A Finance user entitled to read reports signs in from a personal laptop lacking posture assertions.

**Decision:** For restricted data, **UNKNOWN never counts as compliant**. Deny or redirect to **managed-device onboarding/remediation**; low-sensitivity internal tools may permit browser-only access under separate policy without stranding users lacking support workflows.

### Scenario C — MDM Reports Compliant While EDR Flags High Risk

**Symptom:** Cached posture shows **compliant** while fresh EDR telemetry warns of credential theft/malware.

**Analysis:** Positive checks must never outweigh **explicit high-risk denies** when EDR severity is critical. PDPs need **source timestamps, event propagation, deny precedence, and session teardown**—never suppressing EDR alerts for older MDM state.

### Scenario D — Role Revoked Mid-Session

**Symptom:** An employee switches departments, Finance membership is removed, yet old tokens keep working briefly.

**Control:** Size **token/session TTLs, revocation events, and entitlement rechecks** by resource risk. Test open sessions and publish **revoke-to-enforcement SLOs** rather than claiming instant teardown when PEPs check only at connect.

### Scenario E — Entitled Finance User, Debug Workload Substitutes for BFF

**Symptom:** User token and device posture check out, yet the Report API call comes from a debug Pod with an unauthorized SPIFFE principal.

**Decision:** **DENY** on mismatched workload principal. Never authorize solely on human identity; enforce route, service-to-service identity, and app authorization together.

### Scenario F — Orders Workload Holds mTLS Yet Exports Another Tenant's Data

**Symptom:** Backend mTLS AuthZ permits `orders`, which then calls an export API returning another tenant's records.

**Root cause:** Backend checked **service identity** without verifying **delegated user identity and object ownership**. Add scoped token exchange, tenant/resource checks, and business audits; mTLS never prevents BOLA.

### Scenario G — Contractor Calls Admin API Over Private Connector

**Symptom:** External contractor enters the support portal, yet the connector exposes an IP/port also hosting an admin API on the same machine.

**Issue:** PEP policy mapped **host/port coarsely**, ignoring apps/routes. Split connector/resource mappings, deploy app-aware gateways, and enforce **backend authorization**—never hand contractors a broad TCP tunnel onto sensitive hosts.

### Scenario H — Failover Gateway Runs Stale Policy

**Symptom:** Region A blocks external guests, while Region B failover admits them due to pre-change cached policy.

**Fix:** Synchronize **policy versions, active rule IDs, PIP cache invalidation, and rollout health**, testing failover for both ALLOW and DENY. Unsynced standby regions must never act as unrestricted backups.

### Scenario I — SSH Session Survives User Revocation

**Symptom:** IdP revokes a user; new SSH logins fail, yet an existing interactive shell stays alive.

**Explanation:** The PEP evaluated only at tunnel establishment. Pair with **session monitoring/termination, tight max/idle timeouts**, runbook network cutoffs, and measured SLOs—never expect JWT expiry to snap open TCP sockets shut.

### Scenario J — MDM Outage Triggers Universal Denies

**Symptom:** A posture vendor outage denies every employee access to restricted portals.

**Analysis:** Denying may represent **intended fail-safe behavior**. Review availability plans—using remediation flows or bounded pre-approved exceptions if risk owners sign off—without ever flipping UNKNOWN → COMPLIANT globally. Add HA, bounded TTLs, and provider health alerts.

### Scenario K — ZTNA Allows Yet Backend Returns 403

**Symptom:** PEP logs ALLOW while backend returns 403 because the user does not own the requested record.

**Explanation:** ZTNA grants entry to the **application**; the backend governs **data rights**. That reflects healthy defense in depth, not a policy bug—use request IDs and `decision_source` to clarify quickly.

### Scenario L — Direct Origin Bypasses ZTNA

**Symptom:** An app is published privately through ZTNA yet keeps a public LB/NodePort/IPv6 endpoint directly reachable.

**Resolution:** Lock origins behind private networks, security groups, connector allowlists, and mesh/backend AuthZ, verifying exposure via **inventories and authorized tests**. Clean PDP rules cannot guard traffic skipping the PEP.

## 36. Matrix of 48 ALLOW / DENY / STEP_UP / REVOKE Tests

**Scope:** run solely in **authorized test environments** using dedicated synthetic users, devices, workloads, and tenants. Never test against other people's real accounts, brute-force MFA/logins, pull unauthorized data, or destabilize production.

| ID | Scenario | Expected Decision / Behavior | Evidence |
|---|---|---|---|
| **T-01** | Entitled user, valid SSO | ALLOW internal portal within scope | IdP + PEP decision |
| **T-02** | User lacks target role | DENY restricted app | Policy reason |
| **T-03** | Disabled/revoked account | DENY new sessions | IdP/PDP audit |
| **T-04** | ID token sent as API access token (wrong `aud`) | DENY API call | Token validation |
| **T-05** | Wrong `iss`/`aud`/signature in lab | DENY; claims rejected | IdP/API log |
| **T-06** | Entitled user + trusted compliant device | ALLOW read action | PIP assertion + PEP |
| **T-07** | Unenrolled/UNKNOWN device | DENY/REMEDIATION per classification | Posture decision |
| **T-08** | Stale device posture assertion | Not accepted as compliant | Timestamp + reason |
| **T-09** | Client-supplied posture assertion header/JSON | Ignored/rejected | PEP trusted signal check |
| **T-10** | Compliant device bound to different session | DENY/rebind per policy | Device/session binding |
| **T-11** | Disk encryption off where required | DENY/REMEDIATION | Verified MDM state |
| **T-12** | EDR high-risk flag alongside compliant MDM | DENY or REVOKE | Risk precedence check |
| **T-13** | MDM/EDR unavailable | Never defaults ALLOW | Failure matrix |
| **T-14** | Missing MFA | STEP_UP or DENY | MFA requirement |
| **T-15** | Stale MFA beyond freshness window | STEP_UP on sensitive action | Auth timestamp |
| **T-16** | Fresh MFA bound to exact session/action | ALLOW if other checks pass | IdP/PEP logs |
| **T-17** | Strong MFA lacking role entitlement | DENY; MFA never substitutes for roles | Policy rule |
| **T-18** | Right role targeting out-of-scope resource | DENY | Resource/action mapping |
| **T-19** | Read allowed while export disallowed | READ ALLOW, EXPORT DENY/STEP_UP | App/PEP |
| **T-20** | App-entitled user lacks object ownership | Backend DENY | Application AuthZ |
| **T-21** | Contractor accesses assigned ticket | ALLOW assigned ticket only | Portal object AuthZ |
| **T-22** | Contractor sponsorship expired | DENY | Contract lifecycle |
| **T-23** | BYOD opens low-risk internal portal | Browser-only policy; no broad network access | PEP scope |
| **T-24** | BYOD attempts admin API | DENY | Device classification |
| **T-25** | Verified workload with right SPIFFE ID | ALLOW exact service/port | mTLS + mesh |
| **T-26** | Workload from unfederated trust domain | DENY | Trust verification |
| **T-27** | Self-asserted `X-Workload-ID` HTTP header | Stripped/ignored; peer cert identity used | Gateway headers |
| **T-28** | Valid mTLS cert with wrong ServiceAccount | DENY service operation | Mesh AuthorizationPolicy |
| **T-29** | Unattended batch job matching machine policy | ALLOW via machine policy branch | Workload attestation |
| **T-30** | Workload cert signed by untrusted CA | DENY mTLS | PKI logs |
| **T-31** | CI from unapproved branch assumes deploy role | DENY federation trust | CI + cloud IAM |
| **T-32** | Human call via BFF lacks delegated user right | DENY restricted data | Backend + token exchange |
| **T-33** | User A token queries Tenant B record | DENY at object level | App audit |
| **T-34** | Active ALLOW session revoked at IdP | PEP terminates within SLO | Session/IdP events |
| **T-35** | Device risk turns high mid-WebSocket | Re-evaluated/dropped per capability/SLO | Open-session evidence |
| **T-36** | JIT grant expires during open SSH | Terminated/restricted per session policy | SSH gateway audit |
| **T-37** | Decision cache passes TTL | Re-evaluates instead of blind ALLOW reuse | PDP cache telemetry |
| **T-38** | Resource reclassifies `internal` → `restricted` | New policy blocks prior allowance | Resource version/PEP |
| **T-39** | Explicit DENY overlaps RBAC ALLOW | DENY wins per policy precedence | Effective policy test |
| **T-40** | PDP outage during admin SSH attempt | DENY per failure policy | Availability & decision |
| **T-41** | PEP/connector outage | Availability error; zero bypass opened | Connector & firewall |
| **T-42** | Log exporter outage | Telemetry alert fires; policy stays enforced | Exporter health/PEP |
| **T-43** | Lab probe hits public origin IP directly | Blocked from bypassing ZTNA PEP | Cloud reachability test |
| **T-44** | Lab IPv6 / alternate DNS bypass probe | No out-of-policy entry point | Dual-stack/DNS test |
| **T-45** | Standby PEP region runs stale policy | Drift flagged; no unrestricted failover | Policy revision audit |
| **T-46** | ZTNA ALLOW while DB role is SELECT-only | DB rejects UPDATE per scope | DB RBAC audit |
| **T-47** | Admin JIT grant expires | Subsequent mutations denied | IAM/PAM audit |
| **T-48** | Post-canary policy rollback | Valid access ALLOW; invalid access DENY | Regression report |

### 36.1. Inspect At Least Two Layers per Test

For instance, a **debug workload timing out** might stem from a **NetworkPolicy deny**, proving nothing about mesh identity policy; add an identity test where L3/L4 reachability works. Likewise, a **backend 403** can come from the app rather than ZTNA.

### 36.2. Test Beyond HTTP 200/403

For **SSH/RDP/TCP**, test session setup, re-authorization, teardown, and host-side authorization. For **mTLS**, verify peer certificates and trust domains. For **devices**, verify issuer, binding, and freshness. For **revocations**, clock actual lag until live teardown.

### 36.3. Rechecks and Forged Headers

Include negative lab tests sending **untrusted `X-User`, `X-Device-Posture`, `X-Workload-ID`, and `X-Forwarded-For`** headers and confirming PEPs strip/overwrite them—never simulate trust merely by toggling `verified=true` in test JSON while bypassing real validation.

## 37. Misconceptions and Counterexamples

| Misconception | Accurate Interpretation |
|---|---|
| **“On the VPN means trusted.”** | VPN builds a link; app, device, and workload rights still require evaluation. |
| **“Sitting in a private VPC satisfies Zero Trust.”** | Network placement identifies neither user, tenant, nor workload. |
| **“ZTNA replaces firewalls.”** | Firewalls/NetworkPolicies stop direct origin bypasses and lateral reachability. |
| **“Passing MFA unlocks all apps.”** | MFA proves authentication; resource, action, and role checks still govern access. |
| **“Valid roles bypass device compliance.”** | Policy-dependent; restricted apps usually require both. |
| **“Once compliant means compliant now.”** | Assertions require freshness/TTL checks and live event updates. |
| **“MDM offline means treat devices as healthy.”** | UNKNOWN/STALE states require risk-driven handling. |
| **“`X-Device-Compliant: true` counts as proof.”** | Self-asserted headers must be verified via bound provenance or stripped. |
| **“GeoIP reveals exact user identity.”** | GeoIP is noisy location context, never a principal. |
| **“One IP = one user.”** | NAT, VPNs, CDNs, and roaming break one-to-one IP assumptions. |
| **“A self-declared SPIFFE ID string is a credential.”** | IDs are just strings; SVID certs and private-key proofs establish identity. |
| **“mTLS permits every user action.”** | mTLS proves workload identity; backends must check user/tenant/objects. |
| **“Workloads lack laptops, so skip context policy.”** | Apply machine-specific policies via attestation, roles, and resources. |
| **“Entering BFF lets the BFF export anything.”** | Constrain delegation and backend AuthZ to prevent confused deputies. |
| **“Unexpired signed tokens guarantee active rights.”** | Rights can revoke mid-TTL, requiring risk-scaled rechecks. |
| **“Continuous evaluation calls the PDP on every packet.”** | Combines session/operation checks, timers, and event triggers. |
| **“Revoking a user drops all SSH immediately.”** | Requires active PEP termination and SLOs; raw TCP can persist. |
| **“PDP DENY guarantees traffic stops.”** | PEPs must enforce along live data paths without bypasses. |
| **“PEP ALLOW equals backend data permission.”** | Object/tenant authorization operates as a distinct layer. |
| **“Passing the main ZTNA path suffices.”** | Also test direct origins, NodePorts, alternate DNS/IPv6, and denials. |
| **“ZTNA TCP tunnels filter SQL queries.”** | TCP PEPs normally stay blind to SQL verbs; keep DB RBAC active. |
| **“Strong MFA offsets high risk scores.”** | Critical controls and explicit denies must never be averaged away. |
| **“Enabling a WAF gives user access control.”** | WAFs mitigate HTTP attacks, not entitlement/context policy. |
| **“No DENY logs means no attacks.”** | May indicate logging outages or PEP bypasses. |
| **“Policy-as-code blocks network traffic automatically.”** | Needs PEPs, connectors, meshes, and backend enforcement. |
| **“10-minute JIT auto-expires config edits.”** | Role expiration differs from mutated infrastructure lifecycle. |
| **“One policy set needs no per-platform testing.”** | Clouds, SaaS, and meshes differ in semantics, inputs, and session control. |
| **“Collect maximum user location and behavior data.”** | Enforce data minimization, purpose bounds, and log access governance. |

## 38. Production Design and Operations Checklist

- [ ] Resource inventory, classification, owners, and dependency graphs exist per app/API.
- [ ] Human principals, workload identities, contractors, and automation are defined separately.
- [ ] IdP uses stable subject/issuer pairs; tokens validate signatures/introspection, audience, and type.
- [ ] Fresh MFA/step-up covers privileged actions and high-risk mutations.
- [ ] User entitlements bind to exact resources/actions rather than broad VPN/subnet access.
- [ ] Device signals come from trusted MDM/EDR/attestation bound tightly to active sessions.
- [ ] Policy separates **COMPLIANT / NONCOMPLIANT / UNKNOWN / STALE / ERROR**.
- [ ] Signal freshness, TTLs, and re-evaluation events scale with risk and asset criticality.
- [ ] BYOD and unmanaged endpoints follow restricted policies, blocked from sensitive apps by default.
- [ ] Workloads carry verified identities: mTLS SPIFFE/SVID or cloud federation.
- [ ] Untrusted headers never supply workload identity, user roles, tenants, or device posture.
- [ ] Kubernetes ServiceAccount/Pod creation and mesh rules are locked behind RBAC/admission control.
- [ ] CAs/trust domains, private keys, issuers, and cert rotations have assigned owners.
- [ ] Workload principals and routes/ports obey least privilege.
- [ ] Human-initiated service calls carry verified delegation context whenever backends need user rights.
- [ ] Backends enforce tenant/object-level authorization independently of ZTNA.
- [ ] Risk engine signals track provenance, timestamps, confidence, and false-positive workflows.
- [ ] Explicit denies, missing-context fallbacks, and conflict precedence are explicitly specified.
- [ ] STEP_UP, REMEDIATION, and READ_ONLY enforce at PEPs/apps rather than remaining JSON fields.
- [ ] ZTNA PEPs sit inline with zero direct-origin bypass paths remaining.
- [ ] NodePorts, public LBs, alternate DNS/IPv6, VPN routes, and unmeshed paths are inventoried.
- [ ] Cloud firewalls/NSGs/SGs and CNI NetworkPolicies constrain lateral movement.
- [ ] TLS/mTLS server hostname and peer validation are never disabled to fix errors.
- [ ] Legacy SSH/RDP/DB access traverses gateways with session caps and protocol controls.
- [ ] Database and app roles are verified separately from TCP reachability.
- [ ] Policy definitions, action semantics, and identity trusts stay consistent across regions.
- [ ] Token/session/decision caches use tight TTLs, invalidation, and measured revocation SLOs.
- [ ] Active SSH/RDP/WebSocket teardown is tested upon user/device revocation.
- [ ] PIP/PDP/PEP outages have sensitivity-tiered failure matrices and approved emergency paths.
- [ ] Privileged access uses JIT/PAM with approvals, short sessions, auditing, and expiry.
- [ ] JIT-made infrastructure mutations undergo cleanup/reconciliation beyond role expiry.
- [ ] Policies live versioned in Git with owners, CI checks, security reviews, and rollback plans.
- [ ] PEP logs distinguish **PDP decisions** from **actual final dispositions**.
- [ ] Audit logs capture decision ID, source, policy revision, reason, principal, resource, and action.
- [ ] Raw tokens, private keys, sensitive queries/bodies, and excess location data stay out of logs.
- [ ] Logs enforce RBAC, retention, tenant boundaries, and exporter health alerts.
- [ ] Dashboards track policy coverage, false DENYs, revocation lag, PEP latency, and signal freshness.
- [ ] Detections watch for high-risk allowed sessions, trust-domain mix-ups, and off-baseline workload calls.
- [ ] Positive tests prove authorized workflows succeed post-policy change.
- [ ] Negative tests verify unauthorized users, devices, and workloads stay blocked.
- [ ] Step-up and revocation tests confirm changes take effect within committed SLOs.
- [ ] Drills cover PIP outages, compromises, failover, rollbacks, and emergency access.
- [ ] Contractor and service-account grants/exceptions hold clear owners and expiration dates.
- [ ] Device/user telemetry handling satisfies purpose, consent, and retention rules.
- [ ] Telemetry gaps never trigger silent unrestricted access.
- [ ] Legacy connectors, routes, and VPN paths are deleted once migrations complete.

## 39. Self-Check Questions

**1. How does context-aware policy differ from RBAC?**  
RBAC relies primarily on roles; context-aware policy adds device posture, workload identity, resource/action scope, risk, time, signal freshness, and other trusted contextual inputs.

**2. Why can an MFA-authenticated user still receive DENY?**  
Because the user may lack the required role, use a noncompliant device, call through an unauthorized workload, hit an out-of-scope resource, or match an active high-risk deny.

**3. How does a PEP differ from a PDP?**  
The PDP calculates decisions from policy and context; the PEP enforces flows inline on the data path. Without an inline PEP, a PDP DENY cannot block bypass traffic.

**4. What is a PIP in this context?**  
Attribute providers such as IdP, MDM/EDR, workload issuers, resource catalogs, and risk engines; it is an architectural role rather than a mandatory standalone service in every product.

**5. Can a browser-sent `device.compliant=true` claim be trusted?**  
Never at face value. Assertions must carry verified provenance, device/session binding, valid timestamps, and unexpired validity windows.

**6. Why are UNKNOWN and STALE never equated with COMPLIANT?**  
Because evidence is missing or expired; restricted resources must trigger DENY/remediation or owner-approved fallbacks.

**7. How does workload identity differ from human identity?**  
Workload identity proves the calling service/process via SVID/mTLS/cloud roles; human identity proves the user and entitlements. Requests frequently need both.

**8. What does mTLS prove?**  
That the peer holds a valid credential issued under a trusted domain; it grants neither arbitrary API operations nor cross-user data access.

**9. Why is workload authorization still required when backends validate user tokens?**  
To stop unauthorized workloads misusing user tokens or calling unexpected APIs, limiting lateral blast radius if one service gets breached.

**10. What is a confused deputy in microservices?**  
When an over-privileged service executes an action for an unentitled caller because the backend checked service identity while skipping user delegation/object ownership.

**11. What must step-up MFA bind to?**  
The authenticated subject, exact session/device, and target operation/resource, constrained to a tight freshness window.

**12. Does revoking a user terminate an open SSH shell instantly?**  
Not by default. Requires PEP active-termination/revalidation features measured against a revoke-to-enforcement SLO.

**13. Is a trusted source IP equivalent to user identity?**  
No. NAT/CDNs/VPNs and roaming prevent unique one-to-one mapping, and forwarded headers can be spoofed.

**14. Can ZTNA replace NetworkPolicy and firewalls?**  
No. Network controls block direct-origin bypasses and lateral movement while ZTNA governs identity/context admission.

**15. How should policy handle CI/CD pipelines lacking MDM devices?**  
Apply a dedicated machine-policy branch checking workload identity, signed CI federation claims, target environments, resource/action scopes, and runtime posture—never exempting them blindly.

**16. What separates a ZTNA ALLOW from a backend HTTP 403?**  
ZTNA permitted entry to the application, whereas the backend denied the specific resource/tenant action under business authorization—two independent layers.

**17. How should systems respond safely when the PDP goes down?**  
Follow a sensitivity-tiered failure matrix—typically denying admin/restricted calls without verification, limiting exceptions to owner-tracked, TTL-bounded, audited rules.

**18. Why record `policy_version` in security logs?**  
To trace which exact revision produced a verdict, detect drift across PEPs/regions, and explain ALLOW/DENY shifts post-deployment.

**19. How do you verify revocation effectiveness?**  
Inject lab revocation tests and measure when the PEP receives notice, new requests fail, and active streams close—measuring SLOs rather than staring at IdP status alone.

**20. What are the minimum requirements for production context-aware Zero Trust?**  
Fresh verified user/workload/device signals, least-privilege policies, inline PEPs, app-level AuthZ, network anti-bypass locks, logging/detections, positive/negative/step-up/revoke tests, and incident/failure runbooks.

## 40. References

- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): ZTA concepts, subject/resource access, policy engine, administrator, enforcement, and continuous evaluation.
- [NIST SP 800-207A — A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Cloud Environments](https://csrc.nist.gov/pubs/sp/800/207/a/final): identity-based access, microservices, and multi-cloud architectures.
- [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/final): ABAC model across subject, object, action, and environment attributes.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): least privilege, authorization, logging, access control, and continuous monitoring.
- [NIST SP 800-63 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): identity assurance, authentication, and federation; check the current applicable revision.
- [CISA — Zero Trust Maturity Model](https://www.cisa.gov/zero-trust-maturity-model): pillars across identity, devices, networks, applications/workloads, and data.
- [Open Policy Agent — Documentation](https://www.openpolicyagent.org/docs/): policy-as-code and Rego evaluation.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): user authentication, ID tokens, and claims.
- [OpenID Shared Signals](https://openid.net/wg/sharedsignals/): interoperable security/session signals and CAEP concepts.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): protecting access tokens, redirects, and the OAuth threat model.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token handling and threat considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token state/claims at the authorization server.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated token exchange and actor context.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound access tokens and OAuth client auth.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP and proof-of-possession-bound access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims and audiences.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): public-key credential authentication methods.
- [SPIFFE — Workload Identity Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): SPIFFE IDs, SVIDs, and trust domains.
- [SPIFFE — Workload API](https://spiffe.io/docs/latest/spiffe-specs/spiffe_workload_api/): issuing identities and trust bundles via workload attestation.
- [Istio — Security Concepts](https://istio.io/latest/docs/concepts/security/): workload identity, mTLS, AuthorizationPolicy, and cert lifecycles.
- [Istio Ambient — L4 Policy](https://istio.io/latest/docs/ambient/usage/l4-policy/): ztunnel enforcement and L7 boundaries.
- [Istio Ambient — Waypoint](https://istio.io/latest/docs/ambient/usage/waypoint/): L7 policy routing, waypoints, and bypass avoidance.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod/namespace/port network reachability constraints.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): principal privilege control and avoiding ServiceAccount misuse.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, default deny, and object-level checks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event design, privacy, security logging, and log integrity.

**Remember:** **Context-aware policy by user and workload** decides access from **verified identity**, **target resource/action**, **sourced and fresh device/workload posture**, **session risk**, and **time**—never defaulting to trust merely because of a VPN, private IP, or one earlier MFA pass. Architectures must unite **PDPs computing access, PEPs enforcing on live traffic paths, PIPs supplying trusted attributes**, alongside **mTLS/workload identity, application authorization, segmentation, TLS, auditing, and re-evaluation/revocation**. Secure access is proven only when **authorized users/workloads get ALLOW, unauthorized principals get DENY, sensitive actions trigger STEP_UP, and revoked sessions genuinely get REVOKE within SLO**—even across failovers and alternate network paths.
