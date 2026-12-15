# Integrating MFA for Legacy Applications Lacking Modern Authentication Protocols

## 1. The Problem: The App Still Runs, Yet Its Login Mechanism Is Obsolete

An enterprise operates a records-management application that supports only **local accounts and passwords**. The application still meets business needs, yet understands neither OpenID Connect (OIDC), SAML, nor WebAuthn, and has no UI to add a second authentication factor. The enterprise wants to mandate MFA without replacing the application immediately.

One option is placing an **authenticated access gateway (identity-aware proxy)** in front of it. Users sign into the gateway using policy-compliant MFA before requests are forwarded to the application. This approach helps, yet a misconfiguration can turn it into *cosmetic MFA*: if the application server remains directly reachable from another network or an old API route, attackers can skip the gateway entirely.

This lesson belongs to the **Identity System Integration** chapter of general **multi-factor authentication (MFA)** knowledge, independent of programming language, operating system, or specific vendor.

**Learning objectives:**

- Identify “legacy” apps lacking modern authentication support and map their real access paths.
- Compare reverse proxies, SSO gateways, ZTNA/VPN, RADIUS, PAM/jump hosts, agents, and application upgrades.
- Design a **non-bypassable policy enforcement point** and bind accurate user identities.
- Distinguish network-gate MFA from **MFA for application identity and permissions**.
- Handle sessions, cookies, service accounts, logout, recovery, and identity-provider outages.
- Plan phased rollouts and anti-bypass test matrices.

> **Main thesis:** not every legacy application must natively speak OIDC or SAML to be protected by MFA. However, **every path to protected resources** must traverse a trusted enforcement mechanism, and **the authenticated user** must be linked accurately to **actual access permissions**.

## 2. “Lacking Modern Protocols” Can Mean Many Things

Legacy applications are not a single uniform category. Examples include:

| System Type | Current Authentication | Integration Constraints |
| --- | --- | --- |
| Internal website | Custom login form, session cookie | No OIDC/SAML; does not accept identity headers or tokens. |
| Website using HTTP Basic or Integrated Auth | Password, NTLM/Kerberos via browser | Can integrate via proxy or delegation, yet routing and permissions need close verification. |
| Desktop app (*thick client*) | Custom TCP protocol, direct server connection | HTTP reverse proxies do not apply if traffic is non-HTTP. |
| Legacy VPN or network appliance | RADIUS/PAP/CHAP or vendor mechanism | Some clients cannot display challenges or MFA prompts. |
| RDP/SSH and admin consoles | OS/host login | Needs auth policy at gateway, PAM, or host; cannot merely slap an external web form in front. |
| API or background integration | API key, technical password, client certificate | No human present to type interactive OTPs; requires a workload authentication model. |
| Legacy email/protocol services | IMAP, POP, SMTP AUTH, or legacy password schemes | May lack interactive MFA; requires modern auth migration or disabling weak paths. |

**LDAP, Kerberos, RADIUS, or TLS connections are not themselves MFA.** They may assist with identity/authentication or transport evidence, yet you must establish **which factors are actually verified** and **which service enforces the decision**.

Before picking a solution, determine at minimum: is the app **web or non-web**, where do users sign in, what secondary APIs/paths exist, can the app accept external identity assertions, how do internal permissions work, and can direct network access to the origin server be blocked?

## 3. Trust Boundaries: Which Paths Must MFA Block?

A typical architecture includes these roles:

- **Users and devices:** initiate access requests and perform authentication.
- **IdP / MFA service:** verifies identity and factors; emits results with authentication context.
- **PEP (Policy Enforcement Point):** portal/proxy/gateway blocking or permitting traffic based on policy outcomes.
- **PDP (Policy Decision Point):** component deciding required authentication level, device/context conditions, and permissions.
- **Origin application:** runs business logic, potentially still unaware of MFA.
- **Identity/permission store:** maps accounts, user status, and role memberships.

```mermaid
flowchart LR
    U["User"] --> P["Identity-aware proxy / gateway (PEP)"]
    P <-->|"MFA auth and context"| I["IdP / MFA"]
    P -->|"Controlled path"| A["Legacy application"]
    D["Direct access from other networks"] -.->|"Must be blocked"| A
    P --> L["Audit / policy"]
    A --> R["Business data"]
```

An **enforcement point** protects resources only when **every path usable to access those functions** is forced through it or an equivalent control.

For example, putting `https://legacy.example.test` behind a proxy is insufficient if:

- The origin server still opens another HTTP port for internal hosts.
- APIs at `/api`, WebSockets, file downloads, or admin tasks take another route.
- Workstations connect directly by IP address.
- Technical accounts or old protocols bypass the proxy.
- VPN access allows direct origin hits after a weak login.
- The reverse proxy checks only the homepage while leaving critical endpoints unchecked.

**Network-layer MFA does not replace application authorization.** Passing MFA to enter a VPN does not mean a user is authorized to view every user's records on that network.

## 4. Pre-Deployment Inventory: Find Every Bypass Path

The first step is not “install an OTP plugin”, but **inventorying authentication architecture and resources**.

| Question | Example Evidence to Verify | Impacted Decision |
| --- | --- | --- |
| Who uses it? | Employees, admins, partners, automated APIs. | Interactive MFA vs. workload identity. |
| How many interfaces exist? | Browser, mobile, thick client, REST API, RDP. | Need a matching PEP for each path. |
| Where does origin listen? | DNS, IP, ports, subnets, NAT, ingress, VPN. | Can direct access be blocked? |
| How does the app log in? | Local form, Basic, LDAP bind, Kerberos, certificates. | Can proxy pass identity into the right app session? |
| Who manages permissions? | Database users, directory groups, in-app roles. | Which IdP ↔ legacy account mapping is needed? |
| Are there shared accounts? | One service account used by multiple humans. | Breaks individual audit/authorization; cannot be ignored. |
| How long do sessions live? | Cookies, session stores, API tokens, remember-device. | Can sessions be revoked or stepped up after security changes? |
| Are strong levels required? | Admin tasks, role changes, payment approvals. | Any MFA, or phishing-resistant / reauthentication? |
| What if the IdP is down? | Network/vendor outage, lost device. | What are backup methods and fail-closed behavior? |

Never conclude a system is sufficiently protected solely because **the VPN has MFA**. Once inside the VPN, users may reach many distinct assets; least privilege and per-access checks remain necessary.

## 5. Integration Models and Appropriate Scope

| Option | Appropriate When | Strengths | Limitations and Risks |
| --- | --- | --- | --- |
| **Upgrade/replace app** to support OIDC/SAML | Product can be modified or upgraded to modern version. | Identity and sessions handled natively; easy action-level step-up. | Cost, compatibility, and migration effort. |
| **Identity-aware reverse proxy / SSO gateway** | HTTP(S) web app whose origin can be isolated. | Blocks access ahead of origin; reuses existing IdP and MFA. | Direct-origin bypass, header spoofing, session and account-mapping risks. |
| **Application publishing / ZTNA gateway** | Internal apps needing remote identity/device-gated access. | Shrinks public network exposure; controls routes and policy. | Does not verify in-app business permissions; harder for custom protocols. |
| **VPN + MFA** | Need to protect network entry to legacy systems. | Secures network perimeter relatively quickly. | Once connected, apps may still demand old passwords; broad network access poses risk. |
| **RADIUS MFA bridge** | Appliance/VPN/app supports RADIUS and compatible challenge flows. | Adds second-factor check at built-in integration point. | Client modes and protocols vary; may lack push/challenge or phishing resistance. |
| **PAM / bastion / jump host / VDI** | RDP, SSH, host admin, and hard-to-integrate desktop apps. | Places MFA ahead of admin sessions; supports session limits/recording. | Must block direct host access; local host accounts still need management. |
| **Vendor-supported agent or connector** | OS/app offers a vendor-maintained auth hook. | Can control the login prompt directly. | Depends on updates, agent lifecycle, and failure behavior. |
| **Custom wrapper solution** | No standard option remains, yet app has a clean hook. | Flexible for edge cases. | Error-prone security, harder auditing/maintenance; requires deep review and testing. |

Prefer **native support or standard protocols** whenever feasible. A gateway is a useful **compensating control**, yet does not turn a legacy protocol into a modern one or fix every underlying application flaw.

## 6. Web Approach: Identity-Aware Reverse Proxy

For legacy websites, a common pattern places a reverse proxy at the sole entry point, integrated with the IdP. Reference flow:

```mermaid
sequenceDiagram
    participant U as User
    participant P as Reverse proxy / PEP
    participant I as IdP / MFA
    participant O as Legacy origin
    U->>P: Open legacy app
    P->>P: Check session and policy
    alt Insufficient authentication
        P->>I: Redirect to OIDC/SAML flow
        I->>U: Prompt for MFA
        U-->>I: Authentication evidence
        I-->>P: Protected login outcome
        P->>P: Verify issuer, signature, audience, context, and freshness
    end
    P->>P: Decide access permission to application
    P->>O: Forward request over proxy-only channel
    O-->>P: Data / application session
    P-->>U: Return response
```

### 6.1. Three mandatory requirements

**First – No direct path to origin.** Block direct server access via firewalls, security groups, routing, private networks, or equivalent controls. Origin accepts connections only from authorized proxies/connectors (plus separately secured admin paths). Never treat hiding an IP from DNS as a firewall.

**Second – Proxy fully validates IdP outcomes.** For OIDC, validate signature, issuer, audience, transaction bindings, and `acr`/`amr`/`auth_time` context when required by policy. For SAML, validate signature over the exact data subtree, issuer, audience, expiry, recipient, and context. **Holding a token does not automatically mean required MFA was met.**

**Third – Identity reaches origin reliably.** If origin reads an HTTP username header, strip/overwrite any client-supplied identity headers, protect the proxy–origin link, and let origin trust headers solely from the authenticated proxy.

### 6.2. Never trust client-supplied headers

Suppose origin is configured to read `X-Authenticated-User`. If an external user can send:

```http
GET /admin HTTP/1.1
Host: legacy.example.test
X-Authenticated-User: administrator
```

and origin accepts it, an attacker can **impersonate an administrator**. Fixing this takes more than “setting a new header at the proxy”:

1. Strip **all client-controllable identity headers** at the proxy edge.
2. Generate identity headers strictly from **verified authentication results**.
3. Block direct access and accept traffic only from trusted components over protected internal links (e.g., TLS/mTLS where suitable).
4. Map using immutable/trusted internal IDs, not merely display names or mutable emails.
5. If using **signed internal assertions or tokens**, origin must verify issuer/audience, expiry, and trusted source—never just base64-decode and trust.
6. Enforce real authorization at origin or at a PEP designed to cover every function.

**Not every legacy app accepts identity headers.** If it still prompts for a local password behind the proxy, do not claim full SSO identity integration just because users passed MFA before seeing the old form.

### 6.3. “Authenticating proxy” vs. “proxy logging in on the user's behalf”

Some gateway products propagate identity to origin via headers, Integrated Authentication, or supported delegation. Others merely gate access and let the user sign in **a second time with a legacy account**.

Evaluate these two cases differently:

- **Secure identity propagation:** origin truly attributes actions to the exact individual account, enabling per-user auditing and permissions.
- **Front-door MFA layer only:** proxy gates reachability, while internal login and permissions still rely on legacy mechanisms. This can work as an interim step, yet old passwords, sessions, and bypasses still require management.

Avoid mapping everyone to **one shared account at origin** solely because the gateway knows the user. If multiple humans share one account, per-user auditing and permissions lose meaning. Where a technical account is unavoidable, enforce strict scope, secret governance, monitoring, and separate action attribution.

## 7. Apps Using Windows/Kerberos or Delegation Mechanisms

Some internal apps support Integrated Windows Authentication or Kerberos without supporting OIDC/SAML. Compatible gateways/proxies can:

1. Authenticate the user with MFA at the IdP.
2. Map the user to a trusted directory identity.
3. Use **constrained delegation** to present that identity to the legacy service, if Kerberos infrastructure and the app permit.

Mechanisms like **Kerberos constrained delegation (KCD)** impose specific requirements around SPNs, service identities, delegation bounds, trusts, and environment setup. This is a **platform-dependent option**, not an automatic capability of every proxy or NTLM application.

Limits to keep in mind:

- KCD does not turn a Kerberos ticket into an MFA factor; **MFA is enforced at the gateway/IdP**, while delegation passes identity to the backend.
- Never allow unconstrained delegation to arbitrary services.
- Block direct resource access if it allows logins bypassing MFA.
- Audit principal mappings, service account rights, proxy fallback errors, and audit trails.
- Never pass plaintext user passwords through intermediaries merely to “simulate SSO”.

When safe delegation is unsupported, recognize re-entering credentials at origin as a **remaining limitation**, rather than storing every user's password inside the proxy.

## 8. Non-Web Applications and Legacy Protocols

An HTTP reverse proxy cannot wrap every program. Desktop software sending custom TCP packets or RDP protocols needs a **matching enforcement point**.

### 8.1. RADIUS and network/VPN appliances

Some gateways or appliances query authentication servers via RADIUS. You can integrate MFA at a **RADIUS server/bridge**, provided you verify carefully:

- Does the appliance support `Access-Challenge` and multi-step challenges?
- Which PAP/CHAP/EAP variant does it send, and does the MFA adapter truly support that mode?
- Does it support push approvals, concatenated OTPs, or interactive challenges?
- Do timeouts/retries trigger push floods or accidental fail-open?
- How are RADIUS connections and shared secrets protected? For modern deployments, prefer link protection and stronger models over absolute trust in internal networks.
- Are there local auth paths on the appliance bypassing RADIUS?

**RADIUS `Access-Accept` does not prove MFA occurred.** It merely reflects the auth server's decision under active config; verify that the adapter actually checked an appropriate second factor for that exact user and session.

### 8.2. RDP/SSH and admin sessions

You can place a **bastion/PAM/remote desktop gateway** ahead of legacy servers and mandate MFA at entry.

Still verify:

- Can users reach host RDP/SSH ports directly from other network segments?
- Does the backend use individual accounts or shared accounts? Who is accountable for command/action audits?
- Do sessions opened before account revocation remain alive?
- Do privileged accounts and recovery methods satisfy strong policy?
- Are session recording/command controls appropriate for privacy and risk?

MFA at a jump host **does not replace** patching, least privilege, or host-level authentication hardening.

### 8.3. Apps using machine-to-machine accounts

A scheduled job cannot tap push prompts or type OTPs like a human. Never use **hardcoded automated OTPs** or “unmanaged technical accounts indefinitely exempt from MFA”.

Separate human identities from **workload identities**:

- Appropriate keys/certificates or client authentication protocols.
- Credential lifecycle management, rotation, and revocation.
- Restricted permissions, allowed sources, and permitted resources.
- Separate auditing for automated vs. interactive activity.
- Never grant broad human admin rights to service accounts.

For password-only protocols like IMAP/POP/SMTP AUTH, the long-term secure fix is **migrating to modern supported authentication** or restricting/disabling weak paths. Putting MFA on webmail does not protect an old client logging in via password over another protocol.

## 9. Mapping IdP Identity to Legacy Application Accounts

A proxy might know the user as `idp-user-271` while the legacy app only knows `nvan`. If mapped wrongly, a user who cleanly passed MFA can still enter **someone else's account** or gain excessive permissions.

| Attribute | What to Verify | Consequence If Missed |
| --- | --- | --- |
| **Issuer / IdP** | Trust only configured issuers. | Tokens from unintended IdPs accepted. |
| **Stable subject** | OIDC uses `(iss, sub)` pair; SAML uses trusted profile ID. | Name collisions, email changes, wrong account merges. |
| **Legacy account** | Unique 1:1 mapping to verified identity. | User A inherits User B's privileges. |
| **Account status** | Active, not disabled or terminated. | Departed staff retain backend access. |
| **Roles/groups** | Mapped from authoritative source; permissions checked at resource. | Successful MFA mistaken for admin privileges. |
| **Lifecycle** | Provisioning, role shifts, offboarding, session revocation. | Stale permissions and sessions linger after changes. |

**Never use email as a global default identity key**: emails change, get reassigned, or collide across issuers. Mapping workflows require governance, auditing, and conflict resolution.

### 9.1. Provisioning differs from authentication

MFA login answers “how was this person authenticated?”. Provisioning/deprovisioning answers “which **account and permissions** does that person hold inside the app?”. If the app lacks SCIM or sync APIs, establish lifecycle procedures and periodic reconciliation:

- Leave no orphaned accounts after offboarding.
- Never grant roles from user-editable attributes.
- Never auto-elevate privileges merely because an IdP group shares a name with an app role.
- Never ignore account/permission sync failures while allowing logins to proceed.
- When one account links multiple identities, control who may link/unlink them.

### 9.2. When origin accepts only a shared account

The gateway may know who opened the app, yet if every user enters origin under one shared account:

- Gateway logs show **who connected and when**, while origin business logs cannot identify **who edited which record**.
- Per-user permissions inside the app do not exist, even though the gateway authenticated individuals.
- You cannot claim per-transaction assurance holds if the backend lets the shared account run any action.

For sensitive apps, document this as a **limitation requiring permission/architecture upgrades**, not something solved merely by adding an OTP at the door.

## 10. Assurance Levels and Step-Up When a Proxy Stands In for the App

MFA is not merely two screens. A resource may simultaneously require:

- An appropriate **Authentication Assurance Level (AAL)**.
- **Phishing resistance** for high risk, not just relayable OTPs.
- **Authentication freshness**, e.g., before changing admin privileges.
- Device posture, connection source, or risk signals if mandated by policy.
- Privileges granted strictly to the **verified identity**.

OIDC gateways can verify `acr`, `amr`, and `auth_time` per IdP contract. SAML gateways can verify `AuthnContext` and `AuthnInstant`. Trust **verified authentication outcomes**, not merely the fact that the gateway once requested a strong method.

| Action | Illustrative Policy | Requirements at PEP and Backend |
| --- | --- | --- |
| View low-sensitivity data | Session meets employee baseline policy. | Portal checks session; app checks permissions. |
| View customer records | MFA meeting evaluated assurance tier. | Right authenticator and authorized account. |
| Change admin roles | **Phishing-resistant** MFA, fresh reauthentication. | Reject weaker methods or stale sessions. |
| Approve critical transaction | Strong auth plus, if needed, transaction binding. | Gate-entry MFA alone does not prove transaction approval. |

### 10.1. Step-up limits in business-unaware apps

If all operations traverse one URL or protocol that obscures exact actions, the gateway **cannot always distinguish** “view profile” from “transfer money”. Options include:

1. Enforcing the strong tier for the **entire session/application**; or
2. Updating the app to add step-up hooks on critical operations; or
3. Restricting high-risk features until upgraded.

Never claim gateway MFA protects individual sensitive actions if the gateway **cannot see or control** those actions.

### 10.2. VPN MFA does not replace application policy

MFA proves someone was allowed onto the network, yet backend apps may still accept separate legacy accounts, stale cookies, or shared privileges. Evaluate **identity propagation and authorization inside the app** rather than assuming anyone on the VPN may access every service.

## 11. Sessions, Cookies, and Tokens After Gateway Authentication

One user can hold **three distinct sessions**:

```text
IdP session (SSO)
    |
    +-- Proxy/gateway session (checked MFA and policy)
            |
            +-- Legacy application session (cookie, server state)
```

These sessions do not necessarily expire or revoke together. Therefore:

- Gateway cookies require `Secure`, `HttpOnly`, and appropriate `SameSite`, plus CSRF defenses where needed.
- Rotate session IDs after authentication/elevation to prevent **session fixation**.
- Enforce policy on every request path, including APIs, downloads, deep links, and WebSocket upgrades.
- Manage lifetimes and reauthentication per resource assurance level.
- On logout or account disablement, define which **IdP, gateway, and origin sessions** must be revoked.
- Never allow client cookies or identity headers to self-assert MFA status.
- Avoid writing session IDs or access/refresh tokens into logs and analytics.

### 11.1. Self-contained JWTs and revocation limits

An unexpired JWT may still be accepted by a resource server if the API checks only signature and `exp` without checking session state. Thus **deleting an authenticator** or **logging out at the IdP** does not automatically block already-issued tokens.

Depending on risk, designs can use short lifetimes, introspection, denylists, or policy session checks. Know the **maximum window during which a token can stay valid after revocation**.

### 11.2. Backend retains its own login screen

If the legacy app cannot consume identity from the gateway, users may need to log in twice. This is an **integration limitation**, not complete SSO. Keep protecting the legacy app's passwords, authorization, and sessions; never cache user passwords in the proxy just to create the illusion of “single sign-on”.

## 12. Threat Model for MFA Wrapper Solutions

| Threat | Common Design Flaw | Mitigation |
| --- | --- | --- |
| **Direct-origin bypass** | Origin IP/port remains reachable via VPN or other networks. | Isolate origin, block direct paths, test all ingresses. |
| **Unprotected APIs/subpaths** | Rules cover only homepage, missing `/api`, downloads, WebSockets. | Analyze and enforce policy across every route/protocol. |
| **Header spoofing** | Backend trusts client-supplied `X-User`. | Strip/overwrite headers, secure proxy–origin channel, verify identity. |
| **Account mapping errors** | Mapping by mutable name/email. | Use `issuer+subject`/stable IDs and govern privileges. |
| **Shared accounts** | Proxy knows user, origin sees only one admin. | Eliminate shared admins or document limits and redesign. |
| **Weak fallback methods** | Allowing SMS/old password instead of required phishing resistance. | Enforce action-level policy floors; prevent downgrades. |
| **Cookie/session theft** | Sessions retain access after MFA credential revocation. | Protect and revoke all session/token layers. |
| **Fail-open** | IdP error → proxy temporarily lets traffic through. | Grant no access without sufficient evidence; use valid backups. |
| **MFA fatigue/phishing** | Accidental push approvals or relayed OTPs. | Rate-limit prompts and prefer phishing-resistant MFA where needed. |
| **Centralized backend secrets** | Gateway holds admin passwords used for everyone. | Secret management, least privilege, auditing, migration plan. |
| **Origin vulnerabilities** | Assuming MFA stops SQL injection/IDOR. | Still require app security, authorization checks, and patching. |
| **Weak recovery** | Helpdesk removes MFA using public info. | Verified, role-restricted, audited recovery workflows. |

**Note:** phishing-resistant security keys protect far better against credential theft, yet do not immunize apps against device malware, stolen sessions, or business logic flaws.

## 13. When the IdP Is Unavailable: Never Turn Outages into MFA Bypasses

Legacy apps can be operationally critical. When the IdP, MFA service, or gateway fails, choosing **“let users in if MFA cannot be checked”** turns an availability incident into an authentication vulnerability.

| Situation | Principled Handling |
| --- | --- |
| IdP timeout, no MFA evidence | Do not issue sessions at the required assurance level. |
| Strong backup authenticator available | Allow via registered flow satisfying policy. |
| Primary gateway fails, standby exists | Fail over along tested path enforcing identical policy. |
| All factors lost | Use controlled account recovery; never casually strip MFA. |
| Emergency access needed | Follow approved **break-glass** procedure with limited rights and monitoring. |
| Low-risk resources accessible at low tier | Grant low privileges only if sufficient evidence exists; never elevate session labels. |

**Break-glass** access requires authorized individuals, activation criteria, expiration, approvals, auditing, and post-incident review. Never operate it as a permanent, unmonitored “no-MFA” account.

Also support users lacking smartphones or unable to use biometrics: backup options such as security keys/smart cards or alternatives must **meet equal assurance requirements**.

## 14. Three Reference Architectures and Their Concrete Limits

### Scenario A – Password-only records website

**Current state:** HTTP(S) web app, legacy login form, internal cookies.

**Transition design:**

- Place an identity-aware reverse proxy using IdP/MFA at the entry point.
- Block direct origin and all secondary endpoints; secure sessions at the proxy.
- If the app consumes identity safely, map per user; otherwise explicitly document **remaining legacy login**.
- Manage permissions and accounts on both sides; plan a roadmap to native SSO.

**Avoid:** protecting only `/login` while leaving API/admin ports or origin IPs directly reachable.

### Scenario B – Desktop app over custom TCP

**Current state:** client connects to a server over a proprietary protocol with no web flow.

**Approach:** ZTNA/private-access gateway, VDI, or vendor-supported mechanism; require MFA at the PEP and restrict target networking. Block direct client→server paths, enforce app permissions, and address shared accounts if present.

**Limitation:** network gateways cannot inspect business operations inside proprietary protocols.

### Scenario C – Host administration via RDP/SSH

**Current state:** admins open direct sessions to servers using OS credentials.

**Approach:** bastion/PAM/RDP gateway requiring strong MFA, locking hosts to accept connections only via approved admin paths, least privilege, and session auditing. Credential/session revocation and privileged account hardening remain mandatory.

**Avoid:** an MFA “session check-in” webpage while hosts keep RDP/SSH directly exposed with shared passwords.

## 15. MFA Rollout Roadmap for Legacy Applications

Never flip a critical app to a new gateway solely because one admin succeeded in a browser test. A phased rollout verifies **security, compatibility, and operations**.

### Phase 1 – Define target assurance

- Inventory high-risk resources, users, technical accounts, APIs, data, and functions.
- Specify MFA requirements, phishing resistance, reauthentication windows, and device posture if needed.
- Clarify **responsibilities of IdP, PEP, and application**, including who resolves identity and permissions.
- Plan handling for lost factors, IdP outages, and emergency access.

**Output:** a per-resource requirements table, not merely an `MFA=true` checkbox.

### Phase 2 – Survey access flows and integration options

- Diagram all domains, IPs, ports, API routes, protocols, and sessions.
- Check whether the app supports federation, trusted headers, Kerberos delegation, RADIUS, or other hooks.
- Match the PEP to **traffic type**; HTTP proxies cannot protect raw TCP/RDP.
- Verify ability to **isolate origin** from all non-PEP paths.
- Assess account mapping, permission sync, and shared accounts.

**Stop condition:** if direct paths to origin cannot be blocked and no equivalent control exists, do not claim the gateway enforces MFA comprehensively.

### Phase 3 – Test with dedicated lab accounts and environments

- Integrate PEP and IdP using a supported secure protocol.
- Verify real MFA, issuer, audience, signatures, context, and authentication timestamps.
- Verify mapping of each identity to the right legacy user/role.
- Test deep links, POST/uploads, APIs, WebSockets, timeouts, file downloads, and logout.
- Test every bypass/legacy protocol path, not just the web UI.

**Output:** a test matrix and list of unresolved risks, not merely a login screenshot.

### Phase 4 – Controlled cutover

- Prepare user lists, primary/backup MFA factors, and support channels.
- Roll out to pilot cohorts and monitor errors, login latency, and business impact.
- Publish updated access paths, MFA reset procedures, and outage playbooks.
- Expand only once policies, permissions, and network paths are verified.
- Control rollback: **never restore direct weak login** as a default fallback.

If an application bug requires rollback, use an approved control-preserving workaround or restricted access; never reopen a public origin port “for a few hours” and forget to close it.

### Phase 5 – Operations, measurement, and long-term migration

- Monitor failed logins, bypass attempts, sessions, latency, and IdP/proxy errors.
- Periodically review firewalls/routing, permission groups, orphaned accounts, credentials, and sessions.
- Retest after proxy, IdP, OS, or application upgrades.
- Set milestones to migrate from **compensating controls** to native authentication and authorization where feasible.
- Document what **is protected** versus what risks remain; never let temporary workarounds become permanent defaults without reassessment.

## 16. Security and Compatibility Test Matrix

Use **lab accounts, test devices, and authorized networks**. The negative tests below are not instructions for testing another organization's apps.

| Scenario | What to Test | Expected Result |
| --- | --- | --- |
| **Initial access** | Unauthenticated user visits app URL. | Redirected through policy-compliant IdP/MFA before reaching origin. |
| **Insufficient MFA strength** | IdP authenticates with weaker method than required. | High privileges denied; step-up or rejection. |
| **Wrong issuer/audience** | Test token from another IdP or client. | PEP rejects; ignores unverified claims. |
| **Direct origin by IP** | Connect to origin IP/port in lab. | Cannot bypass PEP. |
| **VPN / secondary admin paths** | Probe from various authorized network zones. | No legacy bypass paths outside governed exceptions. |
| **APIs, WebSockets, downloads** | Call endpoints directly without visiting homepage. | Equivalent auth/authorization boundaries enforced. |
| **Post-login deep link** | Open deep URL and finish auth. | Returns to valid target; no open redirect or bypass. |
| **Spoofed identity header** | Client injects test `X-Authenticated-User` header. | Stripped by proxy; origin trusts only verified proxy identity. |
| **Two-account mapping** | Two distinct users sign into legacy app. | No account/permission/session bleed; audit distinguishes both. |
| **Disabled user** | Disable access in identity source. | Access ceases within policy scope and timeframe. |
| **Wrong backend role** | Read-only user tries admin action. | Denied despite having passed MFA. |
| **Session fixation** | Start with unauthenticated session, then log in. | Untrusted session ID cannot be promoted out of policy. |
| **Logout and revocation** | Log out/revoke at IdP, gateway, and app. | Each session layer behaves per committed scope; revoked tokens stop working. |
| **IdP/MFA timeout** | Simulate disconnect. | No fail-open; safe error message and compliant backup if available. |
| **Incompatible RADIUS challenge** | Test client lacks challenge support. | Timeout not treated as success; alerts or alternate architecture selected. |
| **Kerberos/delegation** | Use backend-constrained account. | Delegates only to authorized service with accurate mapping and permissions. |
| **Legacy password client** | Test legacy client/protocol in lab. | Cannot bypass human-access MFA policy. |
| **Service account** | Run unattended workload. | Dedicated identity, permissions, and credentials; no hardcoded OTPs in scripts. |
| **Revoked security key** | Log in with revoked credential. | Rejected; remaining sessions/tokens handled per policy. |
| **Backup method** | Lose primary authenticator while holding compliant backup. | Restores authorized access without lowering policy. |
| **Config change / proxy upgrade** | Upgrade proxy/IdP or add new route. | All core enforcement tests pass before expanding rollout. |

### Clear acceptance criteria must be written down

A system is considered **protected with MFA controls at its legacy entry** only when:

1. All **in-scope access paths** must pass through the enforcement point or equivalent layer.
2. There is evidence **MFA was genuinely verified**, not inferred from page titles or UI buttons.
3. Post-MFA users are **bound to exact app identities and permissions**.
4. Sessions, logout, revocation, and recovery have tested policies.
5. No **fail-open or weak fallback** branch grants access beyond requirements.
6. Remaining backend limitations are **transparently documented**.

If only **network-gate** conditions are met without granular authorization, report “access gateway protected by MFA” rather than “application fully enforces MFA across all operations”.

## 17. Monitoring and Incident Runbooks

### 17.1. Signals to monitor

| Metric / Event | Operational Question |
| --- | --- |
| Rate of requests blocked ahead of origin | Are invalid or bypass attempts hitting the edge? |
| MFA success/failure by method | Which method is failing or under abuse? |
| Step-up pass/fail rate | Are assurance policies holding on sensitive actions? |
| Identity/role mapping errors | Are users landing in wrong accounts or missing needed roles? |
| IdP, PEP, and origin latency | Is a slowdown in auth, gateway, or app? |
| Revoked sessions staying active | Is token, cookie, or RP session revocation lagging? |
| Count of unprotected legacy paths | Did new endpoints/protocols emerge outside the PEP? |
| Shared and orphaned accounts | Are audit/authorization risks present? |
| Break-glass usage count | Are exceptions becoming routine logins? |

**Log safely:** reference IDs, issuer, applied policy, outcomes, timestamps, and correlation IDs; never log plaintext passwords, OTPs, seeds, private keys, authorization headers, or session cookies.

### 17.2. When users cannot access the application

1. Isolate whether failure sits in **MFA/IdP**, **gateway policy**, **account mapping**, **origin networking**, or **app-native login**.
2. Inspect authentication context and timestamp from verified IdP outputs without asking users to send OTP codes.
3. Check logs and correlation IDs; separate policy denials from infra timeouts.
4. If the proxy succeeded yet origin login failed, check mapping/delegation/account lifecycle—**never turn off MFA** to mask errors.
5. During an IdP outage, use approved backup gateways/authenticators or audited emergency procedures.
6. Post-fix, retest direct paths, APIs, sessions, and fallbacks to confirm no bypass was introduced.

### 17.3. When a bypass path is discovered

If origin or a legacy API is directly reachable without the PEP:

- **Restrict/block the weak route** per incident response, prioritizing data protection.
- Identify which sessions/credentials used that route and assess impact scope.
- Fix firewall/routing/proxy rules or backend logic—do not merely post a warning banner.
- Revoke exposed privileges/sessions and investigate data modifications where warranted.
- Retest from multiple network segments; update asset matrices and alerts.
- Report the exact unprotected exposure window and applied compensating controls.

## 18. Exercises and Self-Assessment Checklist

### Scenario A – Proxy has MFA yet origin port stays open

The web app runs at `legacy.internal:8080`. External users traverse a FIDO2 proxy, while hosts on the VPN can connect directly to `:8080` with legacy passwords.

**Question:** has the system enforced MFA for all access? Which routes must be checked? What if another API runs on port `8443`?

**Hint:** protecting the public URL is not enough; every in-scope route to origin must pass through the PEP or equivalent control.

### Scenario B – Right human via MFA, wrong account entered

The IdP identifies users by email. The legacy app holds account `nvan`, while that corporate email was recently reassigned to a new hire. The proxy matches accounts solely on matching email.

**Question:** can a user gain privileges not belonging to them? Why use issuer + subject/stable IDs and approved mapping workflows?

### Scenario C – Strong MFA gate, single shared admin at backend

Every administrator authenticates at the gateway with a personal security key. Afterward, the gateway uses **one shared admin password** to open the legacy app for everyone.

**Question:** can the system tell who modified data? Did gate MFA solve authorization? Propose short-term mitigations and a long-term plan.

### Scenario D – MFA provider disconnects

The gateway cannot reach the IdP. Support proposes “temporarily treating all users already on VPN as having passed MFA”.

**Question:** what is the fail-open risk? How can backup factors or break-glass be designed to preserve operations without granting out-of-policy access?

### Checklist

- [ ] Cataloged all client types, protocols, ports, APIs, and direct paths to the app.
- [ ] Selected a suitable PEP (web proxy, ZTNA, gateway, PAM, or native upgrade) for actual traffic.
- [ ] No origin route requiring MFA can bypass the PEP.
- [ ] IdP outcomes are verified for issuer, signature, audience, session, and required MFA context.
- [ ] IdP identity binds **uniquely and reliably** to the legacy account.
- [ ] Client-supplied identity headers cannot spoof identity at the backend.
- [ ] Business permissions, shared accounts, and technical accounts are governed separately.
- [ ] AAL/phishing resistance/freshness and step-up policies apply at appropriate functional tiers.
- [ ] IdP, gateway, origin, and token lifecycles/revocation are clearly defined.
- [ ] Legacy protocols and old client apps are retired or equivalently protected.
- [ ] No fail-open on IdP/MFA failure; approved recovery paths exist.
- [ ] Negative test matrix runs after every architectural change, not only happy-path login tests.
- [ ] Upgrade/replacement roadmap exists for security limitations the gateway cannot fix.

## 19. References and Conclusion

Foundational references for real-world deployment design:

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, assurance levels, reauthentication, sessions, and recovery.
- [NIST SP 800-63C – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): trust boundaries, federation, IdP–RP, and authentication assertions.
- [NIST SP 800-207 – Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): policy decision/enforcement, conditional access, and not trusting based solely on network location.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, account management, and brute-force defense.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA selection, phishing, fallbacks, and recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycles, cookies, timeouts, and revocation.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): passing authentication context via OIDC and validating ID Tokens.
- [OASIS SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0-cd-02.pdf): SAML principles in SSO.
- [IETF RFC 2865 – Remote Authentication Dial In User Service (RADIUS)](https://datatracker.ietf.org/doc/html/rfc2865): RADIUS and `Access-Challenge` mechanisms.
- [IETF RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://datatracker.ietf.org/doc/html/rfc9700): token and flow protection boundaries in integration.

**Conclusion:** MFA can be added to legacy applications via a **trusted enforcement point** such as a reverse proxy, access gateway, PAM, or appropriate RADIUS integration. Yet safety does not come from “adding another OTP screen”: it depends on **blocking all bypass paths, binding the right person to accounts and permissions, verifying actual context, and managing post-login sessions**.

Whenever the backend cannot enforce per-user authorization, lacks business-level step-up, or still admits legacy clients outside the gateway, record those as **unresolved limitations** with an upgrade roadmap. Front-door MFA is only as trustworthy as **control over the back door**.
