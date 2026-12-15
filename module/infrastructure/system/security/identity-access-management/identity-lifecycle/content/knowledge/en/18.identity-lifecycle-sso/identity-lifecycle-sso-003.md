# SSO Entry Point: Where Single Sign-On Starts in the IAM Identity Lifecycle

In **Single Sign-On (SSO)**, an **entry point** is the point where a user or application **initiates an access flow that uses SSO**: for example, opening an application's URL, selecting an application tile on the Identity Provider (IdP) portal, following a deep link to a resource, or using a corporate centralized login page. The entry point affects **how the right IdP is located, how the authentication request is initiated, how navigation state is preserved, and how the user is returned to the permitted resource**.

For example, an employee opens `https://reports.example.invalid/` and is redirected to the IdP to authenticate; another opens the employee portal, selects the "Reports" tile, and enters the same application; yet another clicks a link to a report shared in an email. All three journeys may lead to the **same authentication mechanism**, yet differ in **who initiates the flow**, **session state**, **target return URL**, and **risks that must be controlled**.

This lesson belongs to the **SSO** chapter of the **Identity and Access Management (IAM)** identity lifecycle module following the **Joiner–Mover–Leaver (JML)** model. Its content clarifies entry points in an **IdP, SAML/OIDC, SCIM, RBAC/ABAC** architecture, how application accounts/entitlements are connected, login and session handling, and auditing responsibilities so that **no residual access remains** when an employee changes roles or leaves the organization.

> **Core point:** An entry point is **where the login journey begins**, not proof of identity, nor does it grant permissions or guarantee that the application has provisioned an account. The system must verify authentication and authorization at authoritative layers.

## 1. What Is an SSO Entry Point?

### 1.1. Distinguishing the "entry point" from protocol endpoints

An SSO system may have multiple URLs serving different purposes. Not all of them should be called a "login page":

| Component | Role | Illustrative example |
| --- | --- | --- |
| **Application entry point** | URL a user opens to enter the application; can initiate SSO login when no session exists. | `https://reports.example.invalid/` |
| **Deep-link entry point** | Link to a specific resource, requiring preservation of access intent across the login flow. | `https://reports.example.invalid/reports/quarterly` |
| **IdP portal / app launcher** | Portal displaying applications configured for or permitted to the user. | Internal application portal with a "Reports" tile. |
| **IdP SSO endpoint / OIDC authorization endpoint** | Protocol endpoint receiving authentication/authorization requests from applications or appropriate initiators. | `https://login.example.invalid/.../authorize` |
| **SAML Assertion Consumer Service (ACS)** | Endpoint at the Service Provider (SP) receiving SAML responses per configuration. | `https://reports.example.invalid/saml/acs` |
| **OIDC redirect URI/callback** | Endpoint at the Relying Party (RP) receiving authorization responses in an OIDC/OAuth flow. | `https://reports.example.invalid/oidc/callback` |
| **Account activation/invitation link** | Link supporting onboarding or inviting account setup; may lead into SSO. | `https://reports.example.invalid/activate` |
| **Logout endpoint** | Point handling session termination per application/IdP or federation mechanism. | `https://reports.example.invalid/logout` |

All URLs above are **illustrative only**, using the `example.invalid` domain, and are not real addresses. In real deployments, **issuer, entity ID, client ID, redirect URI, ACS, tenant, and trust configuration** must be verified for each application.

**Do not confuse:** The OIDC **authorization endpoint** resides at the Authorization Server/OpenID Provider, whereas the **redirect URI** is where the client receives the response; with SAML, the **SSO service endpoint** usually resides at the IdP whereas the **ACS** resides at the SP. Regular users do not need to manually enter callback/ACS URLs to start logging in.

### 1.2. An SSO entry point is not "a single fixed address"

An organization may simultaneously support:

- Users opening the **application URL** first and getting redirected to the IdP.
- Users opening the **IdP portal** and selecting an application.
- Users opening a **deep link**, getting redirected to the IdP, and returning to the exact resource once permitted.
- Users being directed to an **enterprise access portal** capable of selecting the appropriate IdP/tenant.
- Mobile/desktop applications initiating a login flow via the system browser per supported mechanisms.
- Some legacy applications only supporting one type of entry point or a dedicated federated authentication protocol.

Therefore, when asking "what is the SSO entry point?", one must identify **which application**, **which protocol**, **who initiates**, **from which device**, and **for what access reason**. A portal IdP URL may serve as the primary user experience, but it does not replace the application's callback/token processing logic.

## 2. Common Ways to Initiate SSO

| Pattern | Initiator | General journey | When appropriate |
| --- | --- | --- | --- |
| **SP-initiated SAML SSO** | User enters application/SP first. | SP creates AuthnRequest → IdP authenticates → SP receives/validates response. | SAML applications capable of creating per-session requests. |
| **IdP-initiated SAML SSO** | User enters IdP portal and selects an application. | IdP sends SAML response to configured ACS; may lack a prior AuthnRequest. | Systems supporting IdP initiation, with appropriate supplemental controls. |
| **RP-initiated OIDC login** | Application/RP initiates authorization request. | RP sends browser to authorization endpoint → IdP authenticates → redirects to RP → RP validates token. | Common OIDC model for web/apps. |
| **Portal-launched OIDC** | User selects application tile in portal. | Portal navigates to RP's entry URL → **RP initiates normal OIDC flow**. | Preserves the "click from IdP" experience while keeping RP-managed state/nonce/PKCE. |
| **Deep link** | A link to specific content. | Application saves navigation state → authenticates → checks permissions → opens resource. | Reports, tickets, project pages with shareable URLs. |
| **Home realm discovery / IdP discovery** | User or policy selects identity realm. | Identifies trusted organization/tenant/IdP → initiates corresponding protocol. | Multi-enterprise applications or multiple IdPs. |

**IdP-initiated SAML is not the same as "an OIDC IdP sending an unexpected ID token to an application".** With OIDC, the standard model requires the RP to actively create the request, anti-CSRF state, and validate the callback. A portal can act as a **launcher**, but one should not infer that an application is allowed to accept an ID token unattached to a request it created.

## 3. SP-Initiated SAML: Entering the Application First

In **Service Provider (SP)-initiated SAML SSO**, the user starts at the application. Without a valid session, the SP creates an **AuthnRequest** and directs the browser to the IdP's SAML SSO endpoint. The IdP performs authentication per policy, then returns a **SAML Response** to the SP's ACS.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant SP as Application / SP
    participant IDP as IdP
    U->>B: Open application URL or deep link
    B->>SP: GET resource
    SP->>SP: Create SAML request + save state
    SP-->>B: Redirect to IdP with AuthnRequest
    B->>IDP: Send SAML login request
    IDP->>IDP: Check account, MFA, session, policy
    IDP-->>B: SAML Response to ACS
    B->>SP: POST SAML Response to ACS
    SP->>SP: Check signature, issuer, audience, time, InResponseTo when present
    SP->>SP: Map subject to account and create session
    SP-->>B: Open resource per permissions and valid return path
~~~

### 3.1. Meaning of "SP-initiated"

The SP knows **which application/resource the user wants to enter**, and can hold the **request ID**, permitted IdP configuration, and session details. When the IdP returns a response, the SP has a basis to match **InResponseTo** against the prior request if applicable to the profile/implementation.

A secure implementation must properly verify applicable SAML conditions: signature per trust config, issuer, audience, recipient/destination, validity window, request correlation if present, subject, and necessary anti-replay controls. Do not infer that every assertion is trustworthy simply because the browser passed through the IdP.

### 3.2. Deep linking via SAML and RelayState

When someone wants to open `/reports/quarterly`, the application can store the return path in **server-side state** and use a suitable `RelayState` value to correlate the flow. After authentication, the SP restores the navigation intent **if the path is valid** and the user **has permissions** for the report.

**RelayState is not an access permission** and should not be trusted as an arbitrary target URL. If an application redirects users to an unchecked `RelayState` value, **open redirect**, login flow hijacking, or redirection to phishing pages can occur.

### 3.3. Typical failures at SP entry

- Application URL is not declared for the right SAML connection/tenant.
- SP creates an AuthnRequest with mismatched issuer, ACS, NameID format, or binding compared to actual config.
- IdP rotated its signing certificate, but SP has not updated trust.
- SP cannot locate an account matching the verified NameID/attribute.
- Session cookie lost or SameSite/cross-site flow incompatible with config.
- Deep link not preserved, or application denies it due to insufficient permissions.

All of these failures might surface as "SSO failed", yet **protocol failure**, **account linking failure**, and **authorization denial** must be distinguished before altering policy.

## 4. IdP-Initiated SAML: Starting from the App Portal

With **IdP-initiated SAML**, the user accesses the IdP portal, authenticates if needed, and clicks an application tile. The IdP creates a SAML response for the SP per config, typically **without a prior SP-generated AuthnRequest**.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant P as Portal / IdP
    participant B as Browser
    participant SP as Application / SP
    U->>P: Open portal and authenticate
    U->>P: Select application tile
    P->>P: Determine SP, policy, valid assertion
    P-->>B: Form/response to configured ACS
    B->>SP: Send SAML Response
    SP->>SP: Verify issuer, signature, audience, time, recipient, replay
    SP->>SP: Map account and check session/permissions
    SP-->>B: Open valid target page
~~~

### 4.1. Difference in correlation

Because the SP might not have created an AuthnRequest, it may **lack a request ID to match `InResponseTo`**. This is a significant security difference compared to the SP-initiated flow. Do not disable all SAML checks to support IdP initiation; explicitly decide **whether unsolicited responses are permitted**, accept only from **registered IdPs**, check all other conditions thoroughly, and enforce appropriate replay, session, and navigation controls.

Some applications do not support or deliberately **disable IdP-initiated SAML** due to its risk/correlation profile. Organizations should select the initiation pattern based on security assessment and compatibility, rather than treating a portal tile's existence as reason to force acceptance of unsolicited SAML responses.

### 4.2. Displaying an app in the portal does not mean the user is permitted to use it

A portal may **hide or show application tiles** based on groups/attributes. However, this is primarily a **UX or app-assignment policy control**; users can still access the URL directly. The SP/application must **enforce authentication and authorization server-side**, rather than relying solely on tile visibility.

If an employee is removed from an app-assignment group, verify **app assignment**, **account/role at the SP**, and **existing sessions/tokens**. Removing a tile from the portal is insufficient to prove access was revoked.

## 5. OIDC: Application/RP Initiates the Login Session

**OpenID Connect (OIDC)** is an identity layer built on OAuth 2.0. For a typical web application, the **Relying Party (RP)** starts from its entry URL and creates a request to the authorization endpoint of the **OpenID Provider (OP)/Authorization Server**. In the Authorization Code flow, the OP returns a code to the **registered redirect URI**; the application exchanges the code and validates the result before establishing a session.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Application / RP
    participant OP as IdP / OpenID Provider
    U->>RP: Open application URL/deep link
    RP->>RP: Create state, nonce when used, PKCE, and store secure return path
    RP-->>U: Redirect to authorization endpoint
    U->>OP: Start authorization request
    OP->>OP: AuthN, MFA, conditional access per policy
    OP-->>U: Redirect to redirect_uri with authorization code + state
    U->>RP: Send callback
    RP->>RP: Verify state, use code + PKCE to fetch tokens
    RP->>RP: Verify ID token: issuer, audience, signature, expiry, nonce if applicable
    RP->>RP: Map subject, create session, and check permissions
    RP-->>U: Open valid path
~~~

### 5.1. Values not to confuse

| Component | Purpose | Security notes |
| --- | --- | --- |
| **Client ID** | Identifies the client/RP registered at the OP. | Not a secret by itself. |
| **Redirect URI** | Destination receiving the authorization response. | Strictly register and match per policy/protocol; avoid arbitrary endpoints. |
| **state** | Binds callback to initial request/session and helps prevent CSRF. | Unpredictable value, session-bound, and verified upon return. |
| **nonce** | Binds ID token to the request when the profile/flow uses nonce. | Verify in ID token when nonce was sent; not a replacement for state. |
| **PKCE** | Binds authorization code to the party that initiated the code challenge. | Use per modern profile suitable for client type; never disable just to fix a callback. |
| **ID token** | Contains identity/Authentication info intended for the RP. | Verify issuer, audience, signature, timestamps, and related conditions. |
| **Access token** | Grants resource/API access per scope and policy. | Do not use ID token instead of access token. |
| **RP session cookie** | Maintains application session after successful authentication. | Manage cookie protection, timeout, logout, and block access when needed. |

**Especially:** an app tile on an IdP portal can point to the **RP's entry URL**, letting the RP generate its own OIDC request and verify the callback. This differs from the OP arbitrarily **pushing an ID token** to the RP before the RP created a flow; never design such a mechanism as a substitute for a standardized login flow.

### 5.2. Annotated authorization request example

This is an **illustration of logical parameters**; values are shortened for readability and do not form a production URL usable verbatim:

~~~text
GET https://login.example.invalid/oauth2/authorize
  ?response_type=code
  &client_id=reports-web
  &redirect_uri=https%3A%2F%2Freports.example.invalid%2Foidc%2Fcallback
  &scope=openid%20profile
  &state=<unpredictable-state>
  &nonce=<request-nonce>
  &code_challenge=<derived-from-code-verifier>
  &code_challenge_method=S256
~~~

The application must manage **state, PKCE code verifier, and nonce when used** in the appropriate context, validate the callback before exchanging the code, and never log secrets/tokens. In practice, URL encoding, session/cookie management, and binding to the exact issuer/client must be handled; the example above only illustrates the concepts.

## 6. Deep Link: Entering a Resource After Completing SSO

Deep links make SSO more useful: a user clicks a link to a dashboard, ticket, report, or workflow screen and after logging in is brought to **the exact place they intended to access**. However, convenience must not replace AuthZ.

### 6.1. Safe return path restoration pattern

1. The application receives a request `GET /reports/quarterly`.
2. Without an eligible session, the application saves an **internal return path** bound to a login transaction, typically in a server-side session or protected state mechanism.
3. The application starts SAML/OIDC with properly generated protocol parameters.
4. After callback, the application validates the response, maps the user, and updates the session.
5. The application verifies the return path belongs to an **allowed list of paths/hosts**, not an arbitrary external URL supplied by the client.
6. The application checks **RBAC/ABAC on the target resource itself**; if permissions are lacking, return an appropriate `403`/Access Denied instead of opening the resource.

~~~text
User: GET /reports/quarterly
Application: stores returnPath=/reports/quarterly in login session
SSO: authentication succeeded, callback valid
Application: verifies returnPath is valid within this application
Authorization: is user allowed to view this report?
  Yes -> GET /reports/quarterly
  No  -> 403, do not leak report content
~~~

**Do not use the return URL to make authorization decisions.** A link can be legitimately shared between someone with permissions and someone without; IAM/application must still enforce policy at the resource.

### 6.2. Open redirect and callback injection

If an app accepts any `returnUrl=https://...` from the client and redirects after login, an attacker can craft a link appearing to belong to the corporate site that sends victims to a phishing page or unwanted destination. Prevent this by:

- Preferring **relative paths** within the application, canonicalized and checked before redirecting.
- When cross-domain redirects are needed, using a **specific allowlist** rather than loose string matching.
- Keeping the return target in protected **transaction state**; never trust a freely editable parameter.
- Never embedding tokens, secrets, or codes into return URLs outside registered redirect endpoints.
- Enforcing AuthZ post-login; never let deep links become a bypass around controls.

### 6.3. Deep links into mobile apps

Native/mobile applications typically initiate OIDC via the **system browser or an appropriate user-agent**, rather than embedding an IdP password form directly inside the app. Returning to the app can use app/universal links or a redirect URI registered per application type. Verify **redirect handling, PKCE, app/link ownership**, and do not treat colliding custom schemes as sole proof of application identity.

A universal link opening a mobile app likewise does not guarantee the user is AuthN/AuthZ; the app must still check session and permissions for the deep link's resource.

## 7. IdP Discovery: Selecting the Right Identity Realm

In an organization with only one IdP, the entry point can be fixed. However, for applications serving multiple companies, tenants, or distinct employee/partner groups, **Identity Provider discovery** or **home realm discovery** is needed.

For example, a user visits `portal.example.invalid` and selects a company realm or enters routing information such as an email domain. The system must map to the **IdP registered for the corresponding tenant**, and must never trust arbitrary issuers self-supplied by the user.

### 7.1. How IdP selection must rely on authoritative configuration

- **Tenant/organization ID:** references the trusted IdP configuration of the specific customer/unit.
- **Verified domain mapping:** a domain may hint at a tenant, but must be verified and lifecycle-managed by the organization.
- **Business relationship:** HRIS, contractor/sponsor, or enterprise data can determine which group of people may use an IdP.
- **Federation policy:** specifies protocol, issuer, trust keys, assurance, application mapping, and access limits.

**Warning:** an email entered at an entry point is only a routing hint; it **does not prove the enterer owns the email**. Never allow arbitrary `issuer` or `idpUrl` parameters from the browser to dictate where the application sends identity requests or which tokens it accepts.

### 7.2. Risks of selecting the wrong IdP/tenant

| Misalignment | Consequence | Control |
| --- | --- | --- |
| User sent to another tenant's IdP. | Personal data exposure, AuthN failure, or misbound accounts. | Governed tenant-to-IdP mapping; strict issuer/tenant verification. |
| RP accepts tokens from any issuer. | Risk of token confusion and trust boundary breach. | Issuer allowlist/client configuration, audience checks, and issuer-specific keys. |
| Email domain treated as proof of company membership. | User self-claims organization via entered email string. | Proofing and domain ownership verification at authoritative sources. |
| Discovery leaks too much account info. | Enables user or organization enumeration. | Neutral responses, abuse throttling, and protected logging. |
| User changes domain during Mover. | Entry point routes to wrong IdP or creates duplicate accounts. | Stable identity/account binding, aliases, and approved transition rules. |

**IdP discovery is not account provisioning.** Knowing which IdP a user should be directed to does not mean their account has been created or application entitlements are ready.

## 8. Entry Points and IdP Authentication Policies

Even when users arrive from the same entry URL, authentication decisions can differ based on **session state, application type, operation sensitivity, device, risk, and IAM policy**.

### 8.1. Having an IdP session does not exempt all supplemental authentication

The IdP may detect an existing browser session and perform SSO without prompting the user for a password again. However:

- Sensitive applications may require **fresh authentication** or **step-up MFA**.
- Certain administrative actions require **phishing-resistant MFA** or appropriate user verification.
- The organization may require risk evaluation, managed devices, network location, or specific assurance.
- The application must verify the **authentication context** provided by the IdP and the mutually agreed semantics, rather than treating every login success as the same assurance level.

With OIDC, requests like `max_age`, `prompt`, `acr_values` carry meaning per protocol and IdP support. With SAML, options like `ForceAuthn` or `RequestedAuthnContext` can be used per profile/configuration. **Do not invent strange parameters or assume a client-requested parameter proves the IdP enforced policy**; verify the actual AuthN result/claims/context.

### 8.2. Entry points must not weaken MFA

An application may be opened via direct URL, portal tile, or deep link, yet **resource protection policies must remain consistent**. If entering from the portal requires MFA while entering from a direct URL only requires a password due to misconfiguration, a user or attacker can choose the weaker path.

To reduce risk:
1. Review policies at IdP/application by **client, resource, action, and risk context**, not just the launch interface.
2. Test every supported entry point, including direct URLs and deep links.
3. Do not allow authentication bypass on IdP timeout.
4. Maintain separate, bounded, audited break-glass procedures for emergencies rather than using them as default entry paths.

## 9. SSO Entry Points Do Not Replace Account Provisioning and Access Rights

An IAM system usually has **two related yet independent flows**: the **login path** and the **account/entitlement provisioning and management path**.

~~~mermaid
flowchart LR
    HR["HRIS / authoritative workforce source"] --> IAM["IAM/IGA: Joiner–Mover–Leaver, policy"]
    IAM --> PROV["Provisioning: SCIM / API / manual"]
    PROV --> APP["Application: account + entitlement"]
    IAM --> IDP["IdP: identity, account, policy, groups"]
    PORTAL["SSO entry point: app URL / portal / deep link"] --> IDP
    IDP --> AUTH["AuthN: MFA, SAML/OIDC"]
    AUTH --> APP
    APP --> DEC["AuthZ: RBAC/ABAC per resource"]
    APP --> AUD["Readback/reconciliation + audit"]
    AUD --> IAM
~~~

The diagram depicts conceptual relationships only; in practice an application URL may pass through browser/SP/RP before the IdP, and provisioning may update the IdP or targets in various orders. Key points to remember:

- **SSO** addresses how users authenticate and deliver authentication info to applications.
- **SCIM/API/manual provisioning** determines whether accounts and groups/entitlements in target applications are created/updated accurately, per each target's capabilities.
- **RBAC/ABAC** applies permission policies based on roles and subject/resource/action/context attributes.
- **IAM/IGA** ties grant/revocation decisions to HR sources, approvals, lifecycle state, and auditing.
- **SSO login success** does not automatically prove the user holds valid entitlements.

### 9.1. Case where login succeeds but the application reports "user not found"

A Joiner may already have an IdP account and MFA, while **SCIM provisioning to the application failed**. The user enters the right URL and AuthN succeeds, but the application has no target account matching the subject/NameID.

The resolution is to inspect:
1. IAM identity/account binding.
2. Subject/NameID or OIDC `sub` configuration against the application's account key.
3. User provisioning status from SCIM/API/JIT user provisioning if supported.
4. Actual target account ID and readback results.
5. Approved entitlements and roles after the account exists.

**Do not reset passwords or downgrade MFA** to "fix" an error caused by a missing target user. If the application supports **Just-in-Time (JIT) user provisioning**, policies and controls are needed for automatic user creation at login; JIT user provisioning does not automatically mean sensitive permissions were approved.

### 9.2. App launcher assignment differs from business entitlements

The IdP might assign an application to the `finance-users` group, making the Finance Portal tile appear. Inside the Finance Portal, however, the user might only be allowed to read reports for an approved department. A portal tile is a **doorway**, not a **certificate permitting viewing all data**.

On Mover, removing a group makes the application tile vanish, yet local accounts or old tokens may remain. IAM must reconcile entitlements and related sessions rather than checking only the portal icon list.

## 10. SSO Entry Points in Joiner–Mover–Leaver

### 10.1. Joiner: portal access and app access may arrive at different times

For example, a new employee starts on December 1:

1. HRIS creates a record with source, identity reference, and effective date.
2. IAM verifies identity and prepares IdP/app accounts per policy.
3. The user is directed to the **official entry URL** and enrolls MFA per the identity assurance workflow.
4. IdP permits login only at the permitted time/state; app launcher assignments are granted when eligible.
5. SCIM/API/manual provisioning creates or links the target account with role-appropriate entitlements.
6. Verify **login path**, application account, roles, and scopes independently.

If an employee opens the URL early and is denied because the account is not yet active, that may be **policy-compliant behavior**, not an "SSO bug" requiring disabling controls. If the start date has arrived yet the app still lacks the user, fix provisioning/correlation.

### 10.2. Mover: SSO keeps working, but app lists and permissions must change

When an employee transfers from Operations to Finance:
- **IdP identity/account** may stay the same.
- Portal may stop showing operations apps and start showing finance apps.
- Operations groups/roles/entitlements must be revoked per effective time, including direct grants in apps if no longer justified.
- Finance permissions are granted only per policy, approvals, and SoD.
- Existing SSO sessions, ID tokens, or access tokens may need re-evaluation upon sensitive permission changes.

**Common mistake:** merely hiding the operations app tile from the portal. When the user keeps an old bookmarked URL, the application still grants access because local accounts/roles were not removed. That is **residual access**, not valid SSO behavior merely because the doorway was hidden.

### 10.3. Leaver: blocking new logins and closing still-valid access paths

When HRIS confirms termination of employment:
- IdP account should be disabled/blocked on time per policy.
- App assignments/group memberships and target accounts/entitlements must be deprovisioned.
- Local logins, app sessions, access/refresh tokens, or API keys may remain independently valid and must be evaluated/revoked per target capabilities.
- Verify at both IdP and targets; record status, timestamp, and error owner.
- Do not treat removing icons or portal tiles as completing offboarding.

**An IdP denying AuthN at the entry point is necessary but insufficient to prove all access paths are blocked.** Reconciliation with applications is needed, especially where local logins or independent sessions/credentials exist.

### 10.4. Rehire, contractors, and multiple concurrent relationships

A rehired person may have a new or old employee identifier per HRIS. IAM must verify person/account linking before re-granting SSO, compute fresh entitlements for the current role, and not auto-restore old permissions. Contractors have sponsors and distinct expiration dates; a login portal may route to another IdP, yet still requires policies for identity proofing, account expiry, and access reviews.

A person holding multiple valid assignments should not lose access simply because **one** role changed. Desired access must evaluate all active relationships and owner/time-bound exceptions; the entry point simply reflects the access experience after policy is applied.

## 11. Sessions, Logout, and Residual Access

SSO lets a user access multiple applications without re-entering credentials, yet **IdP sessions** and **application sessions** are two separate objects. OIDC/OAuth tokens also have their own lifecycles.

| Artifact | Where managed? | What is commonly misunderstood |
| --- | --- | --- |
| **IdP session** | IdP or authentication service. | Logging out of one application does not necessarily clear all sessions at the IdP. |
| **RP/SP application session** | Application. | Disabling IdP does not necessarily immediately terminate sessions already created at the application. |
| **OIDC ID token** | Issued by OP for RP. | Must not be used as an API access token; may reflect point-in-time info at issuance. |
| **Access token** | Authorization server/API ecosystem. | Access may remain valid until expiry/revocation depending on enforcement. |
| **Refresh token** | Client/authorization server per chosen mechanism. | Can permit minting new access tokens unless revoked and allowed by policy. |
| **Local credential/session** | Target application. | Can operate independently of SSO, especially in legacy apps. |

### 11.1. Logout is not deprovisioning

**Logout** handles sessions per product mechanisms. **Deprovisioning** updates accounts, roles, groups, credentials, and access paths per JML decisions. For a Leaver, merely letting a user "log out of the portal" does not guarantee:
- Application account is disabled;
- Sensitive groups/roles are revoked;
- Refresh tokens, API keys, and personal access tokens are invalidated;
- The person cannot use local login.

Depending on SAML/OIDC and products, SAML Single Logout, OIDC Front-Channel/Back-Channel Logout, or other session management mechanisms may exist. Each has **enforcement capabilities and limitations**; never claim federated logout always succeeds across all applications. For sensitive access, verify session/token policies and coordinate deprovisioning at targets.

### 11.2. Session fixation, replay, and cookies

A secure entry point does not just validate tokens; it also needs to:
- Protect session cookies (e.g., `Secure`, `HttpOnly`, `SameSite` policy compatible with federation flows).
- Refresh or bind sessions properly when Authentication state changes.
- Control `state`, SAML request correlation, and replay.
- Limit session lifetimes based on risk; avoid unbounded sessions.
- Reject callbacks/tokens from wrong issuers/tenants.
- Disallow open redirects or forwarding tokens to an external host.

These controls must be configured compatibly with browsers and protocols in use; setting `SameSite` arbitrarily can break SAML POST/SSO callbacks, yet that is no reason to strip all cookie or CSRF protections.

## 12. Entry Points for Service Accounts and Workloads

**Service accounts** and **workload identities** usually do not interact the way a human opens an SSO portal and clicks an app tile. Jobs can use **client credentials, mTLS, certificates, or workload identity federation** to acquire tokens in an appropriate machine-to-machine flow. This is a **workload authentication path**, not inherently a human SSO entry point.

Separate:
- **Human IAM identity**: has HR lifecycle, IdP account, MFA, SSO portal, and personal permissions.
- **Workload identity**: has owner, purpose, credential/trust binding, resources, and dedicated permissions.
- **Ownership relation**: employee or group responsible for the workload; may change on Mover/Leaver.

If a service account's owner changes roles or leaves, do not "remove the app tile on the portal" and assume the service is safe. Hand over ownership, revoke the former owner's administrative capability, inspect secrets/tokens/certificates, and evaluate workload permissions per policy. Do not disable a running service account solely because a human owner departed before workflows establish the service's actual lifecycle.

## 13. Security Risks Tied to SSO Starting Points

| Threat | Related entry point | Controls to apply |
| --- | --- | --- |
| **Fake portal/IdP page** | Login URL or link in email/chat. | Publish official URLs, verify domain/TLS, protect users with phishing-resistant MFA when possible. |
| **Open redirect** | `returnUrl`, deep link, RelayState. | Validate return target, bind to session, allowlist, and keep tokens out of untrusted URLs. |
| **Login CSRF or response injection** | OIDC callback; SAML unsolicited flow. | State/nonce/PKCE when applicable, origin/trust checks, request correlation, and replay policy. |
| **Issuer/tenant mix-up** | IdP discovery or multi-tenant entry. | Issuer allowlist, validate audience, client, and tenant-to-IdP mapping. |
| **Replay assertion/token** | SAML ACS, OIDC callback, token usage. | Validity windows, one-time usage, request correlation, and appropriate token controls. |
| **Wrong account linking** | Portal launch, SSO subject/NameID mapping. | Use clearly scoped identifiers; never grant access merely for matching names/emails. |
| **MFA bypass via another entry** | Direct app URL vs. portal tile. | App/resource-based AuthN policy; test every entry path. |
| **Portal tile hidden while permissions remain** | Mover/Leaver. | Deprovision entitlements, reconcile target accounts/roles/sessions. |
| **Tokens/credentials logged** | Authorization redirect, callback, debug. | Never log secrets/tokens; protect correlation IDs and personal data. |
| **Metadata/certificate drift** | SAML federation, IdP rotation. | Owner, trust update schedule, monitoring, and controlled change testing. |

### 13.1. "Having an official link" is not enough against phishing

A link displaying a company name in its text can point to another domain. A portal app tile can also be misconfigured. Organizations should **govern the catalog of application entry points**, confirm owners, domains, callbacks, and tenants, and educate users on finding official paths. For sensitive access, prefer phishing-resistant authentication mechanisms and session protections.

### 13.2. Do not "fix login errors" by disabling protocol verification

When an OIDC callback fails `state` or a SAML assertion fails audience/signature checks, the solution is not disabling those checks. Identify the **root cause**: session/cookie, callback URI, issuer, metadata, certificate rotation, clock skew, or app configuration. A patch making login "succeed" by accepting invalid tokens/assertions can lead to session hijacking or identity mix-up.

## 14. Designing and Operating an SSO Entry Point Catalog

In a multi-application enterprise, every entry point should have an owner and minimal configuration metadata sufficient for operations:

| Catalog attribute | Logical example | Purpose |
| --- | --- | --- |
| **Application ID / owner** | `finance-reports` / `team-finance-platform` | Know who is accountable for entry and callback. |
| **Official entry URL** | `https://reports.example.invalid/` | Direct users to the exact governed domain. |
| **Deep-link support** | `/reports/*` per safe rules | Know which paths may be preserved across SSO. |
| **SSO protocol** | SAML SP-initiated; OIDC Authorization Code | Define initiation method, trust, and verification. |
| **IdP issuer / tenant** | Verified issuer for organization | Prevent IdP or tenant mix-ups. |
| **SAML ACS/entity ID** or **OIDC redirect URI/client ID** | Product-registered values | Match federation configuration. |
| **Allowed launch methods** | App URL, IdP portal, deep link | Avoid exposing unassessed flows. |
| **Authentication policy** | Risk-based MFA/step-up/assurance | Ensure entry does not weaken protections. |
| **Account provisioning** | SCIM, API, JIT, or manual | Know how target accounts are created and updated. |
| **Authorization owner** | Business/data owner | Confirm roles, groups, ABAC, and permissions. |
| **Lifecycle hooks** | JML event, expiry, deprovisioning, review | Handle changes or termination on time. |
| **Logging/correlation** | Request ID, auth event, target account ID | Investigate errors and prove state. |

### 14.1. Runbook when onboarding a new application

1. Identify **application owner**, permission approvers, and operations team.
2. Check SAML/OIDC support, launch types, and JIT/provisioning capabilities.
3. Register issuer/tenant, client/entity ID, callback/ACS, and properly scoped trust configuration.
4. Design **account linking** with IAM identity and application account ID; avoid relying solely on display name.
5. Design app assignment and entitlements via **RBAC/ABAC**, setting JML milestones and error owners.
6. Test **SP/RP-initiated**, portal launch, deep links, unauthorized URLs, wrong tenants, and invalid callbacks.
7. Test MFA/step-up, session expiration, logout, and Leaver deprovisioning per risk.
8. Verify audit/correlation, provisioning error retries, and target state readback.
9. Publish official URL, support guidance, and phishing reporting channel.
10. Track certificates/secrets/trust metadata, rotation schedules, and periodic access reviews.

**For IdP-initiated SAML**, verify whether the SP permits unsolicited responses; if so, assess risk and appropriate anti-replay/correlation controls. **For OIDC**, the portal should launch the RP entry so the RP initiates transactions and verifies callbacks.

## 15. Troubleshooting Errors by Entry Point

| User-reported error | First layer to inspect | What not to jump to concluding |
| --- | --- | --- |
| Opens app URL but never redirects to IdP. | App route/login handler, client/SP config, and session. | Do not assume the user mistyped their password. |
| Clicks portal tile but app does not open. | App launcher target URL, tenant, SAML/OIDC launch method, browser flow. | Not yet proof the user lost app permissions. |
| IdP finishes auth, app reports callback error. | OIDC state/nonce/PKCE/redirect URI or SAML ACS/audience/issuer/signature. | Never skip validation to let it pass. |
| Opens deep link then gets sent to homepage. | Return path/session transaction and redirect logic. | Do not grant permissions just to fix navigation. |
| App cannot find user after login. | Account mapping, SCIM/API/JIT provisioning, subject/NameID. | Do not assume it is an AuthN failure. |
| Enters app but receives 403 on report. | Entitlements and RBAC/ABAC at the resource. | Do not reset passwords/MFA. |
| Mover no longer sees old app tile, yet bookmark still works. | Local account, roles, groups, sessions/tokens at the application. | Do not treat hiding a tile as deprovisioning. |
| Leaver denied by IdP, yet API token still works. | Access paths outside IdP, tokens/local credentials. | Do not treat IdP denial as complete offboarding. |
| Only one tenant encounters errors. | IdP discovery, issuer/tenant mapping, and client configuration. | Do not alter config for all tenants before scoping. |
| After certificate rotation, many SPs reject SAML. | Federation trust, metadata, signature verification, and clocks. | Never disable signature checks in a rush fix. |

### 15.1. Short investigation workflow

~~~mermaid
flowchart TD
    A["User opens SSO entry point"] --> B{"Does app create/receive a valid AuthN flow?"}
    B -->|No| C["Check launch URL, SP/RP config, IdP discovery"]
    B -->|Yes| D{"Did IdP AuthN/MFA succeed?"}
    D -->|No| E["Check JML account, credentials, MFA, policy, availability"]
    D -->|Yes| F{"Did SP/RP receive and validate response/token?"}
    F -->|No| G["Check issuer, audience, state, signature, ACS/callback, clock"]
    F -->|Yes| H{"Is application account linked?"}
    H -->|No| I["Check SCIM/API/JIT, subject mapping, and target account ID"]
    H -->|Yes| J{"Does resource permit access?"}
    J -->|No| K["Check RBAC/ABAC, entitlements, direct grants, policy"]
    J -->|Yes| L["Check safe return path, session, and audit"]
~~~

**Evidence to correlate:** HRIS/IGA event, identity ID, IdP auth event, issuer/client/entity ID, SP/RP request ID, callback validation result, target account ID, role/permission decision, and correlation ID. Never write passwords, OTP codes, full tokens, or private keys into tickets/logs.

## 16. End-to-End Scenario: Enterprise Reporting Application

**Context:** A company uses an IdP portal, an **OIDC**-supporting **Finance Reports** app, a **SAML**-supporting **Legacy ERP** app, and User/Group provisioning at certain targets via SCIM. Employee **An** has IAM identity `person-2048` and a linked IdP account.

### 16.1. Joiner: opening the app from the portal

On day one, An logs in to the IdP with MFA and clicks the **Finance Reports** tile. The portal navigates to the app's entry URL; the RP creates an OIDC authorization request, receives the callback, validates the token, and looks up the application account.

However, the app returns **"user not provisioned"** because SCIM user creation failed. This error **must not be solved by turning off MFA or changing redirect URIs arbitrarily**. IAM checks the SCIM job, fixes account mapping, creates the right user and approved permissions, then reads back the application state.

### 16.2. Mover: transferring from Finance to Operations

After An changes roles:
- The portal hides the Finance Reports tile if assignment policy requires.
- IAM must **revoke finance entitlements** and grant approved operations permissions.
- An might still use an old bookmarked Finance Reports URL. If the app still holds a finance role or old session, access may still occur.
- Reconciliation must confirm **actual access** at Finance Reports is blocked per policy, not merely rely on the portal.

At the same time, if An is granted a production admin role, the IdP/application may require **stronger step-up MFA**, never relying solely on An arriving from the IdP portal.

### 16.3. Leaver: SSO blocked while old session persists

HRIS confirms An leaves the organization. IAM disables the IdP account per policy milestone; An reopening the portal is denied. However, **Legacy ERP** still holds an old session or local account. The system must:
1. Identify An's accounts/access paths at ERP.
2. Disable/deprovision and handle related sessions/tokens/credentials per capability.
3. Verify status at the application and record results.
4. Close the workflow only when required access paths are blocked or exceptions are governed per process.

**Scenario conclusion:** entering via app URL, portal, or deep link is only the starting point of an SSO flow; **actual access rights** depend on identity state, AuthN, linked accounts, entitlements, and target sessions.

### 16.4. Example audit event linking entry point and access decision

Below is an **illustrative internal JSON schema**, not a standard OIDC, SAML, or SCIM payload:

~~~json
{
  "eventId": "sso-login-event-8001",
  "correlationId": "login-flow-2048-20261201",
  "entryPoint": {
    "type": "IDP_PORTAL_LAUNCH",
    "applicationId": "finance-reports",
    "requestedPath": "/reports/quarterly",
    "launchProtocol": "OIDC_AUTHORIZATION_CODE"
  },
  "federation": {
    "issuerRef": "corporate-idp",
    "clientId": "finance-reports-web",
    "authenticationResult": "SUCCEEDED",
    "callbackValidation": "PASSED"
  },
  "identity": {
    "identityId": "person-2048",
    "idpAccountId": "idp-user-581",
    "targetAccountRef": "finance-user-882"
  },
  "authorization": {
    "resourceRef": "report-quarterly",
    "result": "DENY",
    "reasonCode": "INSUFFICIENT_ENTITLEMENT",
    "policyRef": "finance-access-policy-v4"
  },
  "lifecycle": {
    "workItemRef": "iam-workflow-991",
    "verificationStatus": "PENDING_RECONCILIATION"
  }
}
~~~

In the example, **AuthN succeeded but AuthZ denied**. This is not "self-contradictory" data: the system accurately identified An while disallowing opening an unauthorized report. Logs must protect identifiers, exclude tokens or secrets, and preserve policy history for auditing.

## 17. Operational Metrics and Common Pitfalls

### 17.1. Reference metrics

| Metric | Measurement suggestion | What must not be inferred |
| --- | --- | --- |
| **Entry-point login success rate** | Flows starting from each entry point with valid AuthN + callback ÷ total corresponding flows. | Does not equate to the application granting the right permissions. |
| **Federation validation error rate** | Percentage of callbacks/assertions rejected due to trust/state/audience/config. | Not every failure is caused by user credentials. |
| **Deep-link return success** | Percentage of valid login sessions returning to the permitted internal path. | Never skip AuthZ to raise this rate. |
| **Portal/app entitlement drift** | Cases where tiles/assignments differ from actual target accounts/entitlements. | Hiding a tile is not deprovisioning. |
| **JML access-block verification** | Due events reconciled across all required access paths. | Seeing only IdP authentication denial is insufficient. |
| **IdP discovery routing accuracy** | Percentage of flows routed to the properly configured trusted issuer/tenant. | User-entered email domain does not self-verify identity. |
| **Session closure latency** | Time from block milestone until required sessions/access paths are invalidated. | Closing a ticket does not prove sessions expired. |
| **SSO support rework** | Tickets misdiagnosed across AuthN/SSO/SCIM/AuthZ and reopened. | Do not optimize count by prematurely closing tickets. |

### 17.2. Typical design mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Publishing only portal tiles without governing app URLs and deep links. | Users use old bookmarks, bypass UI controls, or land on wrong domains. | Inventory entry points and enforce permissions server-side. |
| Assuming OIDC can accept arbitrary ID tokens from a portal without creating a transaction. | Lacks state/nonce/request binding; raises session confusion/CSRF risk. | Portal launches RP entry; RP initiates protocol and verifies callback. |
| Permitting unsolicited SAML responses without risk assessment. | Reduces request correlation capability. | Choose flow type per policy; validate trust/replay/session. |
| Confusing SAML ACS/OIDC callback with the URL users must open. | Users hit errors or misconfiguration occurs. | Separate application entry URLs from protocol response endpoints. |
| Forwarding arbitrary `returnUrl` post-login. | Open redirect or sensitive info leakage. | Relative path/allowlist and protected session state. |
| Only hiding apps on the IdP portal during Mover/Leaver. | Old entitlements, accounts, or sessions remain usable. | Deprovision/reconcile at target and check tokens/sessions. |
| Routing any entry to whatever IdP the user enters. | Issuer/tenant mix-up, wrong trust. | Discovery grounded in verified configuration. |
| Disabling callback validation to "fix SSO errors". | May accept invalid assertions/tokens. | Fix metadata, issuer, signature, state, and redirect config. |
| Treating SSO AuthN success as business authorization. | Users view out-of-scope data or missing permissions go unhandled. | App enforces RBAC/ABAC and entitlements at resources. |
| Using human SSO entry points for service accounts. | Workloads use human credentials; hard to manage secrets. | Workload identity and appropriate machine-to-machine flows. |

## 18. Implementation Checklist and Self-Check Exercises

### 18.1. Checklist for an SSO entry point

- [ ] Define **application URL, portal launch URL, deep-link behavior, and protocol callback** as distinct concepts.
- [ ] Maintain an application owner, issuer/tenant mapping, SP/RP identifier, and governed metadata/trust.
- [ ] Distinguish SP-initiated SAML, IdP-initiated SAML, and RP-initiated OIDC; enable only policy-approved flows.
- [ ] OIDC uses state/PKCE/nonce when appropriate; callback verifies issuer, audience, signature, time, and session binding.
- [ ] SAML response verifies issuer, signature, audience, recipient, time, request correlation when present, and anti-replay.
- [ ] Deep link/RelayState/return path is protected without allowing arbitrary redirects or skipping AuthZ checks.
- [ ] IdP discovery uses only registered issuers/tenants, never trusting client-supplied IdP parameters.
- [ ] MFA/conditional access policies do not weaken when users choose a different entry path.
- [ ] Account provisioning via SCIM/API/JIT/manual is managed independently of SSO AuthN.
- [ ] Application account mapping relies on trusted identifiers; RBAC/ABAC enforces permissions at resources.
- [ ] Joiners receive accounts/MFA on time; Movers lose old permissions; Leavers have all required access paths blocked.
- [ ] IdP sessions, app sessions, local accounts, access/refresh tokens, and logout/deprovisioning are evaluated.
- [ ] Logging includes correlation, actor/owner, policy/version, and appropriate readback/reconciliation state.
- [ ] Runbooks exist for federation errors, certificate/secret rotation, and testing each supported entry type.

### 18.2. Scenario exercises

**Scenario A — OIDC tile in IdP:** A user selects "Reports" in the portal. One design proposes having the IdP send an ID token to the app even before the app created a login transaction. Explain why **portal launch to the RP entry** should be used so the RP initiates Authorization Code, state, and PKCE.

**Scenario B — Malicious deep link:** A login link contains `returnUrl=https://external.example.invalid/`. Identify the open redirect risk and how to use a **session-bound relative return path or allowlist** while still supporting internal report links.

**Scenario C — IdP-initiated SAML:** An SP receives a SAML Response without `InResponseTo`. Is this always an error? Explain how it differs from SP-initiated and the issuer, audience, expiry, signature, replay, and policy checks to evaluate before accepting.

**Scenario D — Mover still enters old app:** After a role transfer, the app tile disappeared from the portal, yet an old bookmark still opens it. Distinguish **portal visibility**, **app assignment**, **local entitlement**, and **session/token**, and describe how to reconcile.

**Scenario E — Leaver with live session:** The IdP denies all new logins for a departing employee, yet an existing ERP session still accesses data. Identify which layer was blocked, which layers remain residual, and what evidence is needed before completing deprovisioning.

**Scenario F — Two IdPs:** An app serves employees and partners. Someone enters an email from an unverified domain to redirect to an arbitrary IdP. Explain why a **domain hint** is insufficient for a trust decision, and describe safe tenant-to-IdP mapping.

**Key takeaway:** An **SSO entry point** defines the **starting journey of login**, not access rights. SP-initiated SAML, IdP-initiated SAML, RP-initiated OIDC, portal launch, and deep links carry different protocol requirements and risks. Protect **trust, callbacks, state, return paths, and sessions** while separating **authentication at the IdP**, **account creation via SCIM/API**, **RBAC/ABAC authorization**, and **Joiner–Mover–Leaver revocation**. Only with readback/reconciliation at target applications can one conclude that unjustified access paths are closed.
