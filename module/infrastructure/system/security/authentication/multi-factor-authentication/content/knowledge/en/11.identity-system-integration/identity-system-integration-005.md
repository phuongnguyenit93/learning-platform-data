# Trust Boundaries and Preventing Direct Access That Bypasses MFA

An organization places **MFA at its centralized login portal**. Employees visit the official hostname, are redirected to the Identity Provider (IdP), complete MFA, and then enter the internal application. From the UI, everything looks protected. However, if the application still exposes a public IP address, an old domain name, or an API callable directly **without passing through the authentication gateway**, an attacker can attempt to reach resources while bypassing that MFA step.

This is a **trust boundaries and MFA bypass paths** problem, not merely a question of whether users enrolled a second factor. **A login flow with MFA does not mean every access path into the system enforces MFA.**

This lesson belongs to the **Identity System Integration** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, aiming to **understand the fundamentals of multi-factor authentication and related factors**. The content covers **general security**, independent of any programming language, framework, cloud vendor, or specific IdP platform.

After this lesson, you will be able to:

1. Map trust boundaries across **users, IdPs, reverse proxies/identity-aware proxies, applications, APIs, and data stores**.
2. Explain how **direct access to origin/backend**, APIs, or administrative interfaces can bypass the MFA enforcement point.
3. Distinguish **network controls**, **identity authentication**, **session/token verification**, and **resource-level authorization**.
4. Design access paths that cannot arbitrarily skip the chosen authentication mechanism, including via legacy hosts or secondary endpoints.
5. Audit the security of **identity headers, SSO sessions, OIDC/SAML, internal services, and recovery/emergency paths**.
6. Build a test matrix proving that **every sensitive entry path enforces the same assurance requirements**.

## 1. Core of the Problem: Where Is MFA Enforced?

MFA combines multiple pieces of authentication evidence from appropriate categories—such as knowledge, possession, and biometrics. Yet for MFA to actually work, the system must **require callers to prove sufficient authentication before using resources**.

Suppose there are three components:

- **IdP:** authenticates users and can require MFA.
- **Gateway/proxy:** intercepts access and redirects users to the IdP when needed.
- **Application/backend:** serves data and executes business actions.

If the gateway is the **only** component checking MFA, yet the backend accepts external requests **without traversing the gateway**, that direct path can evade MFA policy.

~~~mermaid
flowchart LR
    U[User] -->|Official flow| G[MFA-enforcing gateway]
    G --> A[Application / backend]
    G --> I[IdP / MFA]
    T[Attacker] -.->|Unblocked direct path| A
    A --> D[(Sensitive data)]
~~~

**Security claim to prove:** no access path may reach sensitive resources **without passing through an equivalent policy enforcement mechanism**, tailored to the right identity type and required assurance level.

This **does not necessarily mean every packet must traverse the exact same proxy**. An architecture may place authentication and authorization directly inside the application or API, provided no path allows unpolicied access.

### MFA does not replace other layers

| Control Layer | Question |
| --- | --- |
| **Network reachability** | Which clients can open a connection to the service? |
| **Authentication** | Who is sending the request, and how was that proven? |
| **MFA/assurance policy** | Has that identity authenticated strongly and recently enough? |
| **Authorization** | Which **specific resources** may that identity read or modify? |
| **Session/token controls** | Is the presented evidence still valid, properly scoped/audienced, and unrevoked? |
| **Audit/monitoring** | Can you prove the access path genuinely went through controls? |

An IP address inside a private network only answers part of the **network connectivity** question; it does not prove the caller completed MFA.

## 2. Identifying Trust Boundaries Using Real Flow Diagrams

A **trust boundary** is where data or identity crosses from a less-trusted zone into a zone permitted to execute critical actions. Each boundary crossing requires **explicit evidence and verification**, rather than assuming “already inside the network means safe”.

~~~mermaid
flowchart TD
    C[Browser / user device] --> E[Public entry: WAF / LB / proxy]
    E --> P[Policy enforcement / identity-aware proxy]
    P <-->|Redirect and verification| I[IdP]
    P --> R[RP application]
    R --> API[Internal API]
    API --> DB[(Data store)]
    SA[Workload/service identity] --> API
    ADM[Admin path] --> R
~~~

In practice, there may be multiple layers of proxies, ingresses, API gateways, load balancers, private networks, identity services, and data stores. **Map every real entry path**, not just the primary domain name users see.

### Six questions for every arrow

1. **Who is allowed to make the request?** Browser, another app, service account, or administrator?
2. **Where does the request originate?** Internet, VPN, internal network, another workload, management cluster?
3. **Where is identity verified?** IdP, gateway, API, or inside the application itself?
4. **What evidence crosses the boundary?** Cookie, access token, mTLS identity, assertion, or header?
5. **What does the receiver verify?** Signature, issuer, audience, expiry, permissions, assurance, session state?
6. **Are there alternate paths?** Direct IP, legacy DNS, secondary ports, APIs, jobs, support channels, local accounts?

If you cannot answer these, you lack sufficient basis to claim the application is comprehensively protected by MFA.

## 3. Easily Overlooked Bypass Paths

| Entry Path | How It Can Happen | Consequence |
| --- | --- | --- |
| **Public origin IP** | Reaching backend directly without traversing the gateway | Skips MFA checks at the gateway |
| **Old domains / secondary subdomains** | Legacy deployment pointing to the same application | Enters through an ingress lacking policy |
| **Alternate direct ports** | Service exposes separate admin or API ports | Reaches unprotected functionality |
| **API/GraphQL/gRPC** | Web UI uses SSO while API checks only passwords or weak tokens | Manipulates data without MFA |
| **WebSockets / long-lived connections** | Insufficient checks at handshake or when permissions change | Continues acting after auth state changes |
| **File downloads/exports** | Download links, object storage URLs, or secondary endpoints outside policy | Reads data even when the main screen is blocked |
| **Legacy systems** | Local login form remains active | Provides a weaker alternative to SSO/MFA |
| **Admin/maintenance interfaces** | Dashboards, SSH, RDP, cloud consoles, rescue channels | Bypasses standard user access paths |
| **Backup/recovery accounts** | Support processes disable MFA or swap factors unverified | Takeover via recovery channel |
| **Internal or third-party paths** | Peer services allowed to call backend without authorization | Lateral movement or confused deputy |

These items are **assessment scenarios**; not every system suffers from all of them. The goal is to **verify and eliminate bypass paths with evidence**, not merely rely on an intended architecture diagram.

### Ask the right single question

Instead of asking only **“Do users see an MFA prompt?”**, ask **“If someone never visits that page, is there any other way to touch the resource?”**

## 4. Origin Bypass: Secure Gateway, Open Backend

A common deployment pattern:

~~~text
Browser
    |
    v
https://app.example.test
    |
    v
Identity-aware proxy (checks SSO/MFA)
    |
    v
http://backend.internal:8080
~~~

This flow is only safe if the backend **cannot be called out-of-policy** from another path, or if the backend enforces an equivalent independent verification layer.

### A concrete risk

During rollout, the backend keeps a public IP or a secondary ingress. The official domain enforces SSO, yet the direct path still exposes admin pages or data endpoints.

**Priority mitigations:**

1. **Reduce connection exposure:** place the backend in a private network with no public listeners beyond approved requirements.
2. **Allow only required callers:** firewalls, security groups, network policies, and ACLs guarding the backend.
3. **Authenticate callers at the app/protocol layer:** mTLS, proxy-to-origin authentication, or purpose-bound service tokens as appropriate.
4. **Do not rely solely on Host headers or DNS:** changing DNS names does not block direct connections to an IP.
5. **Never trust self-asserted headers** such as a client-supplied username.
6. **Continuously test** secondary hosts/IPs/ports after infrastructure changes.

### Is blocking with a firewall enough?

Firewalls **reduce reachability**, but do not themselves prove MFA. If an attacker compromises a workload permitted to reach the backend or an unpolicied internal route, the backend still needs **identity-based authentication and authorization for services and users** as required.

**Principle:** network controls limit **who can connect**, whereas authentication/authorization controls determine **whether the request may perform the action**.

## 5. Three Architectures for Enforcing MFA

No single architecture fits every system. You must define the **Policy Enforcement Point (PEP)** and **Policy Decision Point (PDP)**.

| Architecture | Primary Enforcement Point | Strengths | Security Conditions to Prove |
| --- | --- | --- | --- |
| **App natively integrates SSO/MFA** | The application/RP itself | Inspects every endpoint and action | No weak local auth/fallbacks; tokens/sessions meet assurance |
| **Identity-aware proxy in front of app** | Gateway/proxy | Wraps legacy apps; centralizes access policy | Backend accepts traffic only from trusted proxy; forwarded identity cannot be forged |
| **API gateway + per-service verification** | Gateway and each API | Scales for multi-service architectures | Every API validates identity/audience/scope/assurance; internal paths still enforce authorization |

**Do not confuse the PEP with the IdP.** The IdP authenticates and can supply MFA results, while **the component empowered to allow or deny requests to the resource** must enforce policy using trustworthy evidence.

### Defense in depth

A solid design may combine:

- Gateway to block unauthenticated or non-compliant traffic.
- Application to verify sessions, MFA state, or IdP-confirmed claims.
- API to verify access tokens and resource permissions.
- Private networking/mTLS to authenticate services calling the backend.
- Monitoring to detect requests arriving outside official paths.

These layers reinforce each other. **Never assume that because the gateway checked MFA, every backend can blindly trust all internal requests.**

## 6. Identity Headers: Never Let Clients Claim They Logged In

Some proxy setups pass identity downstream via HTTP headers such as:

~~~http
X-Authenticated-User: user@example.test
X-Authenticated-Groups: operators
~~~

These are illustrative header names only, **not a standard proof of identity**. If the backend trusts those headers from **any arbitrary request**, clients can self-assert identities and groups without touching the IdP.

### Anti-pattern

~~~text
Backend:
  if header X-Authenticated-User exists:
      treat user as SSO-authenticated
~~~

This pattern lacks proof that **the proxy authenticated the user and set the header**.

### What protections are required?

- Backend **only accepts connections** from authenticated proxies/gateways or tightly controlled network boundaries.
- Proxy **strips/overwrites all client-supplied identity headers** before inserting trusted values.
- Across multiple proxy hops, explicitly define the **last trusted hop** and where headers originate.
- Authenticate the proxy → backend channel, such as via **mTLS** or an equivalent assurance mechanism.
- Consider **signed identity assertions/tokens** with audience, issuer, expiry, and backend validation where warranted by architecture.
- Never trust headers like **X-Forwarded-For, X-Forwarded-User, or X-Original-URL** as MFA proof merely because their names look familiar.
- Enforce backend authorization from **verified information**, not client-supplied group strings.

**mTLS authenticates the calling proxy/service**; it does not prove the human end user completed MFA. The backend still requires **verified user identity and assurance evidence** delivered over a trusted channel.

### Preventing confused deputy

A privileged service may call a backend on behalf of a user. If the backend only inspects **service identity** and grants full access, that service can inadvertently execute unauthorized user actions.

Define **what the service may do**, **which user it acts on behalf of**, what delegated permissions are checked, and whether step-up/MFA is required at the action layer.

## 7. Verifying IdP Outcomes Before Issuing an Application Session

When a user signs in via an IdP, the application **cannot merely trust that the browser returned from the SSO page**. The RP/SP must validate messages or tokens per protocol.

### For OpenID Connect (OIDC)

Typical checks include:

- Does **issuer** match the trusted IdP?
- Does **audience/client ID** target this application?
- Are the signature and **algorithm** valid per configuration?
- Are **exp, nbf, iat**, and validity windows appropriate?
- Are **nonce, state, PKCE, and authorization code binding** handled properly for the flow?
- Is the **sub** subject properly linked to the application account?
- If policy requires MFA/step-up, do **acr/amr/auth_time** satisfy the assurance contract and freshness?

**An OIDC ID token is not an arbitrary access token for calling APIs.** APIs must validate token type, audience, scope, and dedicated conditions.

### For SAML

The SP must check signature, issuer, audience, recipient/destination, timestamps, assertion conditions, correlation such as **InResponseTo** when applicable, and **AuthnContext** if used for assurance evaluation.

**A signed assertion alone is insufficient** if it was issued for another app, expired, mismatched the request, or lacks the required authentication level.

### After IdP authentication succeeds

The application must **issue/rotate its own session** and bind identity, assurance level, authentication time, permissions, and lifetime per policy. IdP sessions and RP sessions are **two separate boundaries**; MFA at the IdP does not automatically update every application cookie or token.

## 8. Never Infer “MFA Completed” from Vague Claims

Not all IdPs use identical strings to represent MFA. Key concepts to master:

| Claim / Data | Common Meaning | Mistake to Avoid |
| --- | --- | --- |
| **acr** | Authentication context or level declared by IdP | Treating every `acr` value as high assurance |
| **amr** | Authentication methods used, if supplied by IdP | Treating any `"mfa"` string as phishing-resistant certification |
| **auth_time** | When the user authenticated per IdP | Checking only newly issued token time, ignoring auth freshness |
| **exp** | Token expiration | Equating token expiry with MFA freshness |
| **aud** | Permitted token recipient | Accepting tokens meant for other apps |
| **scope/roles** | Scopes/privileges per protocol and policy | Assuming having a role implies MFA, or vice versa |

An application needs an **explicit contract with the IdP** defining which values denote compliant policies—such as suitable MFA or **phishing-resistant MFA**. Without knowing the real method and timestamp, a valid token might **fail resource security requirements**.

### Step-up for sensitive APIs

A login session may suffice to view a profile yet fail for **changing MFA, adding keys, granting admin roles, or exporting bulk data**. The RP/API must demand a **stronger or fresher** assurance level and **verify the result server-side**.

Having a UI “Verify again” button does not guarantee the API enforces step-up.

## 9. Direct APIs: UI MFA Does Not Guarantee API MFA

A web application might call APIs such as:

~~~text
GET  /api/profile
POST /api/change-recovery-email
POST /api/create-admin-token
POST /api/export-data
~~~

If the UI hides buttons until MFA finishes, yet the API assumes **anyone calling the endpoint already went through the UI**, direct callers can bypass client-side controls.

**Principle:** action endpoints must enforce **authentication + authorization + required assurance**, never relying on UI state.

### Across other protocols and APIs

- **REST/GraphQL:** every sensitive resolver/action needs protection policy; GraphQL can batch multiple operations in one request.
- **gRPC:** verify metadata/credentials and authorization per method; do not automatically trust internal networks.
- **WebSocket:** check at handshake and protect **every message/action type** by session, permissions, and lifetime; revocations must take effect.
- **Object storage/downloads:** signed URLs or temporary credentials need proper scope, TTL, and issuance conditions; never gate the web API with MFA while leaving object URLs public.
- **Background jobs/webhooks:** use **workload identity** and proper authorization; do not mechanically force human MFA onto machine-to-machine calls.
- **Mobile/desktop clients:** never assume they traverse the web SSO page; protect tokens, redirects, and OAuth/OIDC flows accordingly.

### Common bug example

An application forces MFA before showing **“Generate admin API token”**, yet the token-issuing endpoint only checks a standard login session.

Consequently, an attacker with an older or low-assurance session can invoke the endpoint directly. The fix is **server-side verification of step-up evidence and admin permissions right at the token-minting endpoint**, while scoping and bounding the new token's lifetime.

## 10. Local Accounts and Secondary Login Methods

Many organizations integrate SSO while keeping **local logins** for legacy reasons, old integrations, or emergency support.

Inventory:

- Internal password login forms.
- Basic authentication or legacy API keys.
- Default admin accounts.
- Support paths bypassing SSO.
- Self-service invite/registration mechanisms.
- Password or MFA recovery channels.
- Legacy device sessions and long-lived tokens.
- Partner systems capable of direct login.

**If a weak method grants equivalent access, attackers will typically target that method.** Enforcing MFA on the SSO page achieves little if local login still grants high privileges with a single password.

### Protection options

1. **Disable unnecessary login paths** after verifying no business workflows break.
2. **Enforce equivalent assurance** on secondary methods that must remain.
3. Restrict scope and privileges of local accounts; never make every local account an admin by default.
4. Establish clear **break-glass** policies: activation, secret protection, monitoring, expiration, and post-use review.
5. Ensure recovery/enrollment is **never substantially weaker** than normal access policy.
6. Test local/fallback paths independently rather than inspecting only IdP settings.

## 11. Admin Paths, Servers, and Network Appliances

MFA on the main website **does not automatically protect** operational channels such as:

- SSH, RDP, hypervisor consoles, or cloud management UIs.
- VPNs, bastion/jump hosts, and remote admin tools.
- Database, message broker, and CI/CD admin dashboards.
- Network appliance and storage management portals.
- Out-of-band management recovery channels.
- Service accounts holding system configuration privileges.

### Build policy by subject type

**Interactive human administrators:** prefer phishing-resistant authentication or policy-level MFA through a controlled admin path with privilege checks. Consider **PAM/JIT access** and session recording.

**Workload/service accounts:** lack humans to type OTPs on every API call. Use **workload identity, certificates/mTLS, short-lived tokens, least privilege, and secret rotation** rather than trying to “make bots click MFA”. The risks to mitigate are stolen tokens/certificates and overly broad permissions.

**Emergency accounts:** may be needed when the IdP is down, but must be **isolated, strongly protected, strictly limited in count, alerted immediately on use, and audited**. Never let them become routine no-MFA backdoors.

**Never conclude “VPN uses MFA, so backend services can skip authentication/authorization.”** VPN establishes one network access boundary; users or devices can still be compromised or lack permissions for specific resources.

## 12. Recovery and Enrollment Paths Are Part of the Trust Boundary

Attackers do not always break MFA technically on the login page. They may try **swapping factors, changing recovery emails/numbers, or abusing support** and then logging in with their own factor.

Especially sensitive actions:

- Registering an additional passkey/security key or TOTP seed.
- Removing or resetting existing MFA methods.
- Changing recovery phone numbers or emails.
- Regenerating recovery codes.
- Disabling account protection policies.
- Linking the account to a different IdP or federated identity.

If these endpoints have a direct unpolicied path, the system can be taken over **even when regular login is well protected**.

**Protect the right to modify factors**, not merely the act of using a factor. Proving **control of a new authenticator** does not prove the caller has authority to **attach a new authenticator to a victim's account**.

When users lose an authenticator, use a verified, bounded, audited recovery process rather than letting support staff **disable MFA over a phone call without strong identity verification**.

## 13. Combining Network and Identity Controls Appropriately

Multiple layers work together:

| Layer | What Does It Help With? | What Does It Not Solve Alone? |
| --- | --- | --- |
| **Private networking** | Keeps backend off the public Internet | Lateral movement inside the network |
| **Firewall/security group/ACL** | Restricts allowed connection sources | Does not prove end-user identity |
| **Network policy / segmentation** | Limits which workloads can call a service | Does not replace per-user authorization |
| **mTLS between gateway and backend** | Authenticates and encrypts service-to-service channels | Does not prove the human user passed MFA |
| **Identity-aware proxy** | Controls user access at the entry point | Can be bypassed if origin stays open and trusts headers |
| **OIDC/SAML in the app** | App verifies IdP authentication outcomes | Must protect every endpoint, session, and fallback |
| **API token validation** | Checks audience/scope/expiry/issuer | Does not ensure token came from required MFA tier |
| **Resource-level authorization** | Blocks unauthorized actions | Requires verified identity and assurance |

### Zero-trust principle

**Never grant trust solely because a request comes from the “internal network”.** Every access must be evaluated on identity, permissions, state, and required context.

However, zero trust **does not mean every request triggers interactive MFA**. Valid sessions or verified workload credentials may operate within policy scopes and lifetimes. MFA is required **at user authentication points and whenever step-up is needed**.

## 14. Preventing Bypasses via Hosts, Paths, and Proxy Configuration

Configuration variants frequently introduce flaws:

- Primary hostname routes through SSO; an old hostname routes directly to origin.
- An ingress enforces MFA on **/** while missing **/admin**, **/api**, **/export**, or rewritten paths.
- HTTP and HTTPS listeners use differing configurations.
- A secondary admin port uses legacy authentication settings.
- Gateway checks only GET, leaving POST/PUT/DELETE open to the backend.
- Reverse proxy routes to backend using a client-controlled `Host` header.
- Health/debug endpoints inadvertently expose state-changing actions.
- DNS/CDN/proxy is protected while the cloud origin still has an independent public address.

### Audit by asset, not just primary URL

For each application, inventory **all listeners, hosts, ports, ingresses, API routes, protocols, and privileged endpoints**. Update this inventory during deployments, migrations, or scaling.

In multi-tier routing, understand **URL normalization and path rewriting**. An endpoint deemed public at the gateway might be interpreted as a sensitive route by the backend after rewriting. Consequently, **backend enforcement** is an essential safeguard when proxy policies fail to cover every path cleanly.

Never rely on a “remembered” hostname list as evidence. Use configuration data and **actual path testing**.

## 15. When the IdP or Gateway Fails: Fail-Safe Instead of Skipping MFA

An operational mistake is configuring:

~~~text
If IdP fails / gateway cannot validate token:
    skip MFA check to keep the app running
~~~

For resources requiring mandatory MFA, this is an insecure **fail-open** behavior: attackers can trigger or exploit outages and error states to enter through a less protected path.

### Safe approaches

- If evidence validity cannot be verified, **deny sensitive operations** or permit only functions explicitly allowed without authentication.
- Distinguish IdP outages from **previously verified valid sessions**; clearly define allowed scope and lifetimes.
- Never spin up non-MFA local admin accounts just to ride out an outage.
- Use **designed and tested** key/policy caching or fault-tolerance mechanisms—never drop signature/audience/expiry checks.
- Maintain isolated, tightly controlled, monitored **break-glass** access for true emergencies.
- Log degradation events, verification failures, reasons, and change approvers.

**Safety does not mean halting every system the instant an IdP disconnects**; rather, any continuity mode must be **pre-designed with clear permission boundaries**, never arbitrarily elevating unauthenticated requests.

## 16. Inventorying and Migrating Legacy Systems Without Creating Bypasses

When adding SSO/MFA to a running application, two authentication systems easily **coexist**.

### Practical migration workflow

1. **List legacy entry paths:** hostnames, IPs, ports, APIs, local auth, mobile clients, admins, and automated integrations.
2. **Document policy per subject type:** employees, partners, admins, workloads, and customers.
3. **Choose enforcement points:** gateway, RP, API, or a mix; assign clear owners per control.
4. **Lock down the origin before declaring MFA mandatory:** check firewalls, ingresses, mTLS/caller auth, and backend authorization.
5. **Disable or restrict weak paths:** local logins, legacy API keys, default accounts, secondary ports.
6. **Propagate identity securely:** prevent client header spoofing or backends accepting wrong-audience tokens.
7. **Test every entry path**, including alternate HTTP methods, mobile apps, and recovery.
8. **Monitor operations:** detect direct origin hits or traffic bypassing policy.
9. **Revoke legacy access:** lingering sessions/tokens, old secrets, and unused legacy accounts.
10. **Retest after infra changes:** load balancers, CDNs, cloud exposure, new routes, or migrations.

Migration is complete only when **every path to critical resources has verified policy enforcement**, not when the homepage displays an “SSO Login” button.

## 17. Boundaries for Service-to-Service Calls and Delegated User Access

In microservices, Service A may receive a post-MFA user request and then call Service B. B needs to know **who is calling** and **on whose behalf**.

Distinguish three patterns:

1. **Pure service identity:** Service A is authorized to perform a machine-to-machine task under its own permissions. Never fabricate human MFA status for it.
2. **Delegated user access:** Service A acts for a user using a token with proper audience, scope, subject, and lifetime; B also checks authorization.
3. **Elevated user action:** B requires stronger assurance or fresh step-up for a sensitive operation; A must not unilaterally claim the user met strong MFA.

### Boundary example

~~~text
MFA-authenticated client
   |
   v
Service A (receives verified identity)
   |
   | scoped delegation token with audience and expiry
   v
Service B (validates token, role, and required assurance)
   |
   v
Sensitive data or action
~~~

Avoid blindly forwarding browser session cookies across multiple services, and never let microservices trust an unverified `user_is_admin=true` header. Use **token exchange, service identities, or delegation mechanisms** suited to the architecture.

**MFA belongs to user authentication, while authorization must be enforced at the point of execution.**

## 18. Logging Evidence and Detecting Out-of-Portal Access

You must know which path a request traversed and how it was verified.

| Event Field | Purpose |
| --- | --- |
| **correlation/request ID** | Trace across hops without logging secrets |
| **Resource and endpoint name** | Identify which asset is being accessed |
| **Trusted entry point** | Distinguish official gateway, internal proxy, and other paths |
| **Verified identity** | User account or service principal |
| **Method, assurance, auth_time** | Confirm MFA/step-up requirements were met |
| **Policy decision** | Allow/deny and reason code |
| **Evaluated audience/scope** | Spot misused or wrong-privilege tokens |
| **Connection source** | Detect unexpected ingresses; never treat IP as identity |
| **Sensitive action and status** | Investigate privilege misuse |
| **Configuration changes** | Catch new origins/routes appearing |

### Warning signals

- Backend receives requests from **sources outside the approved gateway/service list**.
- Requests carry **identity headers** without traversing a trusted proxy channel.
- APIs receive tokens with **wrong issuer, audience, scope, or assurance**.
- A new hostname/IP reaches the same origin without corresponding auth events.
- Local logins occur for accounts mandated to use SSO.
- Endpoints add/modify MFA factors or grant privileges without valid step-up.
- Proxy policy flips from deny to **allow** during IdP errors.
- Emergency admin paths are used outside approved incidents.
- High request volume from recently revoked accounts or tokens.

**Never log passwords, OTPs, MFA seeds, session cookies, refresh/access tokens, or raw SSO assertions.** Logs should capture **metadata and verification outcomes** under proper access controls and retention.

## 19. Test Matrix for Eliminating Bypass Paths

The checks below use **authorized environments, accounts, and addresses**. Their aim is validating policy, not instructing unauthorized access to external systems.

| Test Case | Expected Result |
| --- | --- |
| Access primary hostname unauthenticated | Redirects to auth or denies per policy |
| Log in with password only when resource requires MFA | Access denied |
| Hit origin directly by IP/secondary host | Cannot reach backend or faces equivalent auth checks |
| Legacy hostname pointing to same app | Does not open a weaker path |
| Secondary backend or admin port | Network-restricted and properly authenticated/authorized |
| Direct API call without token/session | Denied |
| API called with ID token instead of access token | Rejected for wrong token type/purpose |
| API called with wrong-**audience** token | Denied |
| API called with expired/wrong-issuer token | Denied |
| API called with valid token lacking **MFA assurance** | Denied or requires step-up |
| API called with MFA session lacking resource permission | Denied |
| Client sends **X-Authenticated-User** directly | Never treated as verified identity |
| Gateway receives client-supplied identity headers | Stripped/overwritten before forwarding to backend |
| Backend receives request not from trusted proxy/service | Denied |
| Header sent over internal link without user delegation proof | Does not grant user privileges |
| Sensitive GraphQL/gRPC method called bypassing UI | Still enforces policy |
| WebSocket opened before expiry, then token/session revoked | Permissions re-checked or connection handled per policy |
| File download URLs or object storage | Data not public; no overly broad URLs issued |
| Legacy local login with password only | Cannot bypass mandatory MFA policy |
| Add/remove MFA via direct API call | Requires proper permissions and step-up |
| Support-channel recovery | Cannot skip appropriate identity verification |
| IdP unavailable | Does not unlock sensitive access for unverified requests |
| OIDC acr/amr/auth_time fails contract | RP does not elevate assurance |
| SAML assertion has wrong audience/recipient | SP denies |
| Workload token lacks scope or unauthorized service identity | Denied |
| Ingress/route changed after deploy | Test suite catches newly exposed unprotected paths |

**Test from both public paths and low-privilege network zones**, since a backend hidden from the Internet can still be called out-of-policy from a compromised internal service.

### Clear acceptance criteria

Do not stop at confirming the main page **displays an MFA form**. Require evidence that:

1. All entry paths have been **inventoried**.
2. Requests bypassing the PEP **cannot gain privileges**.
3. Identity and authentication level **are verified at the receiving side**.
4. Validly identified accounts/tokens **lacking permissions** are still denied.
5. Recovery, local auth, and admin mechanisms **do not create weaker bypasses**.
6. Policies hold under failures and infrastructure changes.

## 20. Seven Analysis Scenarios

### Scenario A — Legacy app still has a public IP

The main domain uses SSO, yet engineers discover the origin IP accepts direct requests.

**Analysis:** gateway controls can be bypassed. First reduce origin exposure, restrict allowed callers, check proxy/backend authentication evidence, and verify sensitive endpoints reject unauthenticated requests.

### Scenario B — API trusts username header

The proxy adds an identity header after MFA. The API treats any request bearing that header as logged in.

**Analysis:** a header by itself is not proof. Strip client-supplied values, trust only authenticated hops, and enforce authorization against verified identity.

### Scenario C — Website requires MFA, mobile API does not

The web app uses OIDC MFA; the mobile app calls an old login endpoint minting tokens from passwords alone.

**Analysis:** a weak auth path grants identical access. Unify resource-level assurance requirements, protect tokens, and migrate/retire the legacy flow.

### Scenario D — Valid IdP MFA, yet API is abused

A user authenticates with a FIDO key and holds a valid access token, yet the API lets them access another user's records.

**Analysis:** this is an **authorization** bug, not missing MFA. The API must check permissions for the specific resource; strong MFA never grants unrestricted access.

### Scenario E — MFA succeeds, yet factor addition lacks verification

After signing in once, the MFA management endpoint allows enrolling a new authenticator using only an existing session cookie.

**Analysis:** risk of **persistent account takeover**. Factor enrollment requires appropriate step-up/reauthentication, notifications, and auditing, even if the endpoint is internal-only.

### Scenario F — IdP outage causes proxy to skip auth

Operations toggles a flag allowing all requests while the IdP is unreachable.

**Analysis:** creates a failure-mode bypass. You need fail-safe policies and pre-approved break-glass controls; never use “allow all” on MFA-mandatory systems.

### Scenario G — SSO enabled, yet app retains local admin

Employees moved to OIDC, but the default local admin account still works.

**Analysis:** that account and login path sit outside SSO. Disable it if unneeded, or govern it as a hardened, monitored, independently reviewed privileged exception.

## 21. Self-Assessment Exercises

**Exercise 1.** Explain why a system with an MFA screen at the gateway can still have an unprotected API.

**Exercise 2.** Draw trust boundaries across user, IdP, proxy, application, API, and database. Mark where identity, assurance, and authorization checks belong.

**Exercise 3.** A backend accepts requests only from the gateway's IP. Does that prove the end user completed MFA? Why or why not?

**Exercise 4.** A proxy sends an **X-Authenticated-User** header. State the conditions required for the backend to trust it and what else must still be checked.

**Exercise 5.** Two hostnames point to one application; one goes through SSO and the other does not. Propose an inventory and remediation process.

**Exercise 6.** An API receives a valid OIDC ID token whose audience is the web client, not the API. What should the API do?

**Exercise 7.** An RP sees an **acr** claim without knowing how the IdP defines it. Can it use that to grant admin privileges requiring phishing-resistant MFA?

**Exercise 8.** Service A calls Service B using service credentials. Can B treat that as “user passed MFA”? When is delegated user evidence required?

**Exercise 9.** A user signs in via SSO with MFA, yet the endpoint to change recovery phone numbers checks only the session. What controls should be added?

**Exercise 10.** During an IdP outage, which operations may a service keep running per policy and which must be blocked? Explain the fail-safe principle.

**Exercise 11.** List at least six often-overlooked entry paths beyond the main web portal: APIs, admin ports, local auth, recovery, etc.

**Exercise 12.** Draft a test matrix covering **direct origin IP, secondary host, wrong-audience token, spoofed headers, local admin, MFA-step API, logout, and IdP failure branch**.

### Conclusion takeaways

- **A well-configured PEP** helps nothing if requests can reach resources outside the PEP **without equivalent controls**.
- **IPs and network locations** are connectivity/risk signals, not proof of user MFA.
- **Identity headers** are trustworthy only when their origin and transport channel are protected, paired with backend permission checks.
- **Valid tokens** must match **issuer, audience, expiration, scope, and assurance level** required by each resource.
- **Successful SSO login** does not automatically protect local auth, legacy APIs, admin channels, or recovery.
- **Never skip MFA when the IdP fails** just to keep availability up.

## 22. Trust Boundary Audit Checklist

- [ ] Inventoried **all entry paths**: hostnames, IPs, ports, LBs, ingresses, APIs, WebSockets, admin, and legacy paths.
- [ ] Clearly defined PEPs/PDPs and the **resources** each policy protects.
- [ ] No public origin/backend grants equivalent access without MFA or equivalent controls.
- [ ] Backend accepts connections only from authorized sources with proper caller authentication.
- [ ] Gateway strips/overwrites **client-supplied identity headers**.
- [ ] Backend rejects self-asserted usernames/groups/assurance; enforces boundary verification.
- [ ] RP/SP verifies OIDC/SAML issuer, audience, signature, expiration, and protocol correlation.
- [ ] **acr/amr/auth_time** values are interpreted per IdP contract rather than guessed.
- [ ] Application manages its own sessions, session rotation, and assurance state where needed.
- [ ] Every sensitive API/resolver/method enforces server-side authentication, authorization, and step-up.
- [ ] ID tokens are never misused as API access tokens.
- [ ] Access tokens have valid audience/scope/expiry and appropriate revocation policies.
- [ ] Workload/service identities are never treated as proof of human MFA.
- [ ] Local logins, default admins, legacy tokens, mobile apps, and third-party accounts are audited.
- [ ] Adding/removing MFA, changing recovery channels, and granting privileges cannot be bypassed via direct requests.
- [ ] Administrative paths (SSH/RDP/VPN/bastion/console) have dedicated protection policies.
- [ ] Break-glass accounts are restricted, monitored, audited, and not used for routine logins.
- [ ] IdP/gateway failures never flip sensitive resources to **allow all**.
- [ ] Network segmentation, mTLS, or channel protection exists between services where appropriate.
- [ ] Logs prove requests passed policy without recording tokens, passwords, OTPs, or session cookies.
- [ ] Alerts trigger on direct origin hits, unexpected secondary endpoints, or insufficient-assurance tokens.
- [ ] Post-deploy/migration tests run from different network zones confirming no bypasses remain.

## 23. Summary

**MFA only protects the access paths that genuinely enforce MFA.** An organization may deploy SSO cleanly yet still leak data if an app, API, origin IP, admin port, or recovery flow leaves an unpolicied route open.

Eliminating bypasses requires combining:

1. **Full inventory of entry points and trust boundaries**, rather than looking only at the main domain.
2. **Blocking direct access to origin** when policy relies on a gateway, while authenticating callers and forwarded identities.
3. **Verifying IdP outcomes at the RP/API**, including tokens, sessions, and assurance levels, not merely trusting the SSO UI.
4. **Enforcing authorization where actions execute**, with step-up for sensitive tasks.
5. **Securing secondary paths**: local auth, admin, service-to-service, enrollment/recovery, and break-glass.
6. **Testing with real evidence** that requests outside approved paths cannot gain privileges.

**Core message:** *Having MFA at the front door is not enough if a back door stands open. Trust boundaries hold only when every route to resources is controlled, identities are verified, and permissions are enforced where data is used.*

### Guiding references

- **NIST SP 800-207 — Zero Trust Architecture:** trust-boundary thinking, policy decisions, and policy enforcement.
- **NIST Digital Identity Guidelines (SP 800-63):** authenticators, assurance levels, sessions, and identity federation.
- **OWASP Authentication Cheat Sheet & Multifactor Authentication Cheat Sheet:** MFA, bypasses, reauthentication, and recovery.
- **OWASP API Security Top 10:** authentication, authorization, and API surface controls.
- **OpenID Connect Core, OAuth 2.0, and OASIS SAML 2.0:** federated authentication, tokens, audiences, scopes, and assertions.

In production, always consult the **current standard versions**, IdP/gateway platform docs, and your organization's threat model. Diagrams and examples here are educational concepts, not copy-paste configurations for every environment.
