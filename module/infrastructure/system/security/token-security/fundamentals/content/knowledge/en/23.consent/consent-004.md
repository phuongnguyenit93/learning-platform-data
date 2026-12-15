# First-Party Consent — Approval for Internal/First-Party Applications

## 1. What Is First-Party Consent and Why Is It Easily Misunderstood?

In the **Consent** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, the **First-party consent** lesson examines issuing access tokens for **clients owned or controlled by the same organization**. For example, a company operates the `employee-portal` app, authorization server `https://auth.example.test`, and resource server `hr-api`. When employee Alice logs in to the portal, the organization may treat this as a **first-party** flow and allow the AS to process authorization under approved policy, without necessarily showing a "Do you allow this app to access your data?" screen on **every** login.

However, the following three statements **are not equivalent**:

1. **First-party client:** an application owned or controlled by the resource/AS operator within a specific trust context.
2. **Pre-authorized client:** the AS holds an established policy decision allowing the client to request **a bounded set of permissions** without a fresh interactive consent screen.
3. **End-user consent:** the user or resource owner approves an access scope through a valid mechanism; it may be collected beforehand, or require no separate OAuth consent screen because another authorization/policy basis applies.

An app labeled `first-party` **does not automatically gain rights** to obtain all scopes, act on behalf of every user, access every tenant, or receive unlimited refresh tokens. Omitting an OAuth consent screen **does not prove** compliance with privacy requirements, data-processing notices, or consent under applicable laws.

> **Core Principle:** First-party is an attribute **of a trust/governance relationship**, not an OAuth 2.0 grant type, special scope, or blanket override over policies. The AS may skip the UI re-consent step for **approved clients, permitted scopes, and appropriate contexts**, yet still must authenticate the principal and enforce client/resource/tenant policies; the RS must enforce authorization independently.

### Learning Objectives

After this lesson, you will be able to:

- Identify **who is authorized to designate a client as first-party** and how to govern registered clients.
- Distinguish **user authentication**, **OAuth authorization/consent**, **consent UI**, **admin pre-authorization**, and **privacy rights**.
- Design **Authorization Code + PKCE** flows for first-party portals/BFFs/native apps without turning "trusted client" into admin authority.
- Evaluate when to allow **silent/pre-authorized scopes**, and when **fresh consent, step-up, or explicit approval** is needed.
- Separate OIDC `openid`/`profile`/`offline_access`, OAuth API scopes, and resource server audiences.
- Manage consent lifecycles, refresh-token rotation, revocation, and changing user permissions.
- Implement policies in Java/Spring Authorization Server and test privilege escalation paths.

All `example.test` domains, scopes, client IDs, and tokens in this lesson are **fictitious data**. Never use them as production endpoints or credentials.

## 2. OAuth Roles and the Meaning of "First-Party"

OAuth 2.0 defines **resource owner**, **client**, **authorization server (AS)**, and **resource server (RS)**. First-party describes the governance relationship among these components; **it does not merge** them into a single role.

| Role | Example | Responsibility |
| --- | --- | --- |
| **Resource Owner (RO)** | Alice — authorized over her own HR data | Grants authorization where required; cannot self-grant permissions beyond policy |
| **Client** | `employee-portal` — company web app | Requests scopes, directs user to authenticate, receives tokens per registered grant |
| **AS / OP** | `https://auth.example.test` | Authenticates user when needed; checks client registration, grant, scope, audience, consent/policy; issues tokens |
| **RS** | `hr-api` | Verifies access tokens, audience, scope, and per-record read/write permissions |

Example:

~~~text
Client:          employee-portal
Owned by:        Example Company, same approved operating unit
Issuer/AS:       https://auth.example.test
Resource:        hr-api
Requested scope: profile.read
Registered scope: profile.read
User context:    Alice, tenant=company-a
Granted scope:   profile.read
Audience:        hr-api
~~~

Employee Alice can use the portal to view **her own profile** without seeing another consent screen every time. This neither lets Alice view Bob's profile, nor gives the portal scope `payroll.admin` just because the portal belongs to the same company.

### 2.1. First-Party Is a Relationship, Not a `trusted=true` Parameter Sent by the Client

An AS may serve many OAuth clients: internal apps, partner-built apps, user plugins, and publicly distributed mobile apps. Trusting a client as first-party requires **client registration and a trusted governance source**:

- Approved technical and business owners.
- Exact environment and authorized organizations/tenants.
- Managed redirect URIs, origins, client authentication, and grant types.
- Approved scope/resource allowlists and sensitive-permission limits.
- Release review processes, secret/key lifecycles, access reviews, and audits.

**Never** trust `first_party=true` from query parameters, HTTP headers, guessable `client_id` values, or `Referer`. Sharing a domain is also insufficient if attackers can self-register clients, hijack subdomains, or abuse redirects.

### 2.2. Same Company Does Not Mean Same Trust Boundary

Especially in multi-tenant or enterprise conglomerate systems:

~~~text
Company owns:
  employee-portal  → HR employee self-service
  payroll-admin    → Payroll operations
  sales-dashboard  → CRM sales data
~~~

All three are "first-party" by legal entity, yet **do not share the same permissions**. The portal only needs `hr.profile.read`; there is no reason to pre-grant `payroll.export` or `crm.customers.write`. Likewise, a user in tenant A must not access tenant B solely because both share the AS platform.

Systems should evaluate **first-party per client registration + resource + scope + tenant + purpose**, rather than a global trust flag.

### 2.3. A First-Party Client Can Still Be a Public Client

A company's official mobile app is **first-party in ownership**, yet is typically still a **public OAuth client** because secrets embedded in binaries can be extracted. Public vs. confidential concerns **ability to keep credentials confidential**, not whether the organization wrote the app itself.

| Client | First-Party? | OAuth Client Type | Implication |
| --- | --- | --- | --- |
| Company-operated internal BFF | Yes per policy | Confidential if genuinely protecting secret/private key | Authorization Code + PKCE, client auth, and server-side token store |
| Official mobile app | Yes per policy | Typically public | Authorization Code + PKCE via external browser; distrust embedded secrets |
| Official SPA | Yes per policy | Public in JS/browser layer | PKCE, XSS defense, RT policy; consider BFF |
| Approved partner app | Not necessarily first-party | Public or confidential | Consent/admin policy per registration, narrow rights |
| Internal batch job | Yes per policy | Confidential workload identity | Client Credentials for **service** rights, never impersonating users |

First-party **is not** a client authentication method; nor does it prove a public app on a device is an authentic unmodified binary.

## 3. Distinguishing Four Types of "Consent" and Authorization Bases

In engineering discussions, the word *consent* is often overloaded for distinct events.

| Concept | Actual Question | Who Evaluates? | Always an OAuth Consent Screen? |
| --- | --- | --- | --- |
| **User authentication** | Who just logged in, at what assurance level? | AS/OP and RP verifying OIDC result | **No** |
| **OAuth authorization/consent** | Which resource scopes may the client access on the RO's behalf? | AS, RO/admin, and approved policies | **Not mandatory to show every time** |
| **Admin pre-authorization** | Which scopes has the org enabled for the client in which tenant? | Administrator/IAM policy | Not necessarily, depends on model |
| **Privacy/legal consent or notice** | For what purpose, on what legal basis, and how can personal data processing be withdrawn? | Organizational policy and applicable legal obligations | **Cannot be inferred from hiding or showing an OAuth screen** |

RFC 6749 specifies that the AS may require resource owner approval, yet **does not standardize** showing a consent UI every time. An AS can enforce authorization policies for internal clients, retain prior approvals, or let authorized admins decide. Even so, never conclude "skipping the OAuth consent screen = skipping legal data-processing notices or consent".

### 3.1. "Skip Consent" Has a Narrow Meaning

In an AS product, a flag like `requireAuthorizationConsent(false)` typically means **do not force the user to confirm an OAuth consent UI** for qualifying authorization requests. It **does not** mean:

- Skipping user authentication and OIDC ID-token validation.
- Skipping client registration, `redirect_uri`, or PKCE.
- Granting every client-requested scope, including unapproved rights.
- Omitting expected audience when issuing tokens.
- Skipping object/tenant ownership checks at the RS.
- Ignoring `offline_access` rules or sensitive data risks.

### 3.2. Already Using the App Is Not Immutable Proof

A first-party app may not need to ask "Allow the app to access its own data?" for obvious self-service tasks. However, when the app **changes data-processing purpose**, requests new scopes, reaches other apps/recipients, performs sensitive sharing, or enables offline access, it needs **re-evaluation** of notices, consent, and commensurate protections.

Never turn an `openid` login action into permanent approval for unrelated data processing.

## 4. Trust Model: AS Decides Grants, RS Decides Resource Permissions

A secure first-party flow still preserves boundaries:

~~~mermaid
flowchart LR
    U["Alice / Resource Owner"] -->|"Auth at OP; policy/consent when needed"| AS["AS / OpenID Provider"]
    C["employee-portal / First-party client"] -->|"Scope + resource + PKCE"| AS
    P["Client registration + approved policy"] -->|"Allowlist"| AS
    AS -->|"Access token aud=hr-api; scope=hr.profile.read"| C
    C -->|"Bearer AT"| RS["hr-api / Resource Server"]
    RS -->|"Scope + object/tenant ACL"| D["Alice's permitted profile"]
    RS -.->|"Trusted JWKS/introspection"| AS
~~~

A first-party client may be **pre-authorized for `hr.profile.read`**, yet the AS still must verify Alice is a valid subject eligible for that grant. The RS continues verifying Alice has permission to read the **specific record**.

### 4.1. Permission Sets Must Not Be Treated as Identical

Let:

- \(R_c\): scopes/resources permitted by **client registration**.
- \(R_u\): permissions of the **resource owner/principal** under tenant/domain policy.
- \(R_p\): range permitted by **AS policy or approval** in the transaction.
- \(R_q\): scope **requested** by the client.
- \(R_g\): valid granted scope/resource in the token.

A conceptual upper bound:

\[
R_g \subseteq R_q \cap R_c \cap R_p
\]

and actions performed at the RS must further lie within \(R_u\) and object/operation policies. This is a **mental model**, not an RFC formula forcing every AS to process scopes identically; an AS may deny the entire request instead of issuing the intersection. Crucially, **there is no path from requested scopes or a first-party flag to rights above policy**.

### 4.2. A Consent Screen Does Not Replace Authorization

Suppose Alice approves `hr.profile.read` and `payroll.read` in the UI, yet the client is registered only for `hr.profile.read`. The AS must not grant `payroll.read` simply because "Allow" was clicked. Conversely, an AS skipping UI for the portal still must enforce the scope allowlist; **presence or absence of a screen** is never the sole determinant of issued tokens.

### 4.3. Binding Audience/Resource Is Required

One issuer may sign tokens for `hr-api`, `payroll-api`, and `crm-api`. A first-party token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["hr-api"],
  "client_id": "employee-portal",
  "scope": "hr.profile.read",
  "exp": 1893456000
}
~~~

must not be accepted by `payroll-api`. **A valid signature and first-party client do not replace audience validation.** With opaque access tokens, the RS needs introspection metadata or trusted resource binding to confirm the token is meant for it; `active=true` is not universal authority either.

## 5. When Can Consent UI Be Skipped vs. When Must It Be Prompted?

First-party consent is a **context-dependent policy decision**, not an immutable rule of "first-party = skip, third-party = show".

| Situation | Usually Sound Handling | Why |
| --- | --- | --- |
| Employee uses internal portal to view own profile; scope admin-approved | May pre-authorize, **skipping consent UI per login** | Purpose is clear; client/scopes/resource/tenant are bounded |
| User logs in via OIDC `openid` to org-operated app | Can log in per SSO policy without a separate OAuth consent screen | Authentication differs from API authorization; does not auto-waive privacy notice |
| Portal requests `payroll.export` for the first time | Requires explicit policy/approval, possibly interactive and step-up | Sensitive new permission lies outside baseline |
| Internal client requests `offline_access`/long-lived RT | Evaluate OIDC consent/RT policy and proper approval basis | Offline grants extend access while user is absent |
| Client adds a new resource/audience | AS must approve audience/resource and client grant, possibly fresh consent | Tokens must not silently jump from `hr-api` to `payments-api` |
| External partner requests user data | Consent/admin approval per product, scope, and policy | Independent of internal client trust |
| Organization deploys app in another tenant | Do not inherit approval from tenant A | Tenant boundaries and policies differ |
| User withdrew permission/consent | Never silent re-grant to "reduce friction" | User/admin permissions changed |
| Workload runs via client credentials | **No human OAuth consent UI** in that grant | App-only authority differs from user delegation |

### 5.1. First-Time Consent and Subsequent Logins

A system can record that a client was granted `orders.read` in tenant A. On the next authorization, the AS checks:

~~~text
same trusted issuer?
same registered client and approved owner?
same principal / tenant / organization policy?
requested scopes/resources ⊆ allowed/pre-authorized permissions?
grant/session still active, no revocation?
no required new interaction or step-up?
~~~

If all checks pass under AS policy, **skipping repeated screens** can be appropriate UX. If the app requests new scopes or a different principal/tenant, do not reuse mismatched prior approval.

### 5.2. `prompt=none` Is Not a "Skip Consent" Command

In OIDC, `prompt=none` tells the OP to process **without interactive UI**. If the user lacks a suitable session, needs fresh consent, or requires reauthentication, the OP returns errors like `login_required`, `consent_required`, or `interaction_required` per context.

**Never** let clients send `prompt=none` to bypass policy. Silent flows succeed only when authorization/consent prerequisites are already met; on failure, the client transitions to a valid interactive flow, never downgrading to password grants.

## 6. Authorization Code + PKCE for a First-Party Portal

Example first-party user-delegated flow: employee Alice visits `employee-portal` (backend/BFF), logs in at the OP, and receives permission to read her own profile.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant BFF as employee-portal / First-party RP
    participant AS as Authorization Server / OP
    participant RS as hr-api / Resource Server
    U->>BFF: Visit profile page
    BFF->>BFF: Generate state, PKCE verifier/challenge, OIDC nonce if needed
    BFF-->>U: 302 to /authorize (openid + hr.profile.read)
    U->>AS: Authorization request
    AS->>AS: Verify client, redirect, scopes, resource, tenant
    AS->>U: Login/SSO; consent UI if policy requires
    AS->>AS: Decide grant per user + pre-authorized policy
    AS-->>U: Redirect code + state
    U->>BFF: Callback code + state
    BFF->>BFF: Verify state/issuer; retrieve exact PKCE verifier
    BFF->>AS: POST /token: code + verifier + client authentication
    AS-->>BFF: ID token + AT (RT only if granted)
    BFF->>BFF: Verify ID token, establish secure session
    BFF->>RS: GET /profiles/me + AT aud=hr-api
    RS->>RS: Verify token, scope, tenant, ownership
    RS-->>BFF: Alice's authorized profile
~~~

**Note:** This flow involves both an OIDC RP and an API RS. Depending on the OP/AS, access tokens for `/userinfo` and tokens for `hr-api` may differ. Design **resource/audience issuance** explicitly; never assume one access token works across every API and UserInfo.

### 6.1. Authorization Request

~~~http
GET /oauth2/authorize?response_type=code&client_id=employee-portal&redirect_uri=https%3A%2F%2Fportal.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&scope=openid%20hr.profile.read&state=<random-state>&nonce=<random-nonce>&code_challenge=<s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Parameters are illustrative:

- `openid`: requests OIDC authentication; **not** permission to read HR profiles.
- `hr.profile.read`: OAuth API scope per `hr-api` policy.
- `state`: binds callback to authorization transaction/CSRF defense.
- `nonce`: binds ID token to authentication transaction when used/required.
- `code_challenge` + `S256`: binds authorization code redemption to PKCE verifier.
- `client_id`, `redirect_uri`: must match the registered first-party client.

If the AS supports Resource Indicators (RFC 8707), the RP can add `resource=https://hr.example.test/`. Resource requests still go through the **client/resource allowlist and user policy**, never auto-granting audiences from arbitrary URLs.

### 6.2. AS Decides Whether to Show Consent UI

Suppose the AS holds the policy:

~~~text
registeredClient = employee-portal
clientOwner      = company-security-team
authorizationGrantType = authorization_code
trustedIssuer    = https://auth.example.test
approvedResources = [hr-api]
approvedScopes   = [openid, hr.profile.read]
approvedTenants  = [company-a]
consentUiPolicy  = PREAUTHORIZED_FOR_BASELINE
stepUpPolicy     = require on sensitive scope/action
~~~

If Alice belongs to tenant A and the request stays within the baseline, the AS can process without re-showing consent UI. If the request includes `payroll.export`, policy must **deny or invoke an additional authorization workflow**; never place that scope into the token merely because the portal is flagged first-party.

### 6.3. Token Requests Still Require PKCE and Client Binding

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <registered-confidential-client-auth>

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fportal.example.test%2Flogin%2Foauth2%2Fcode%2Fcompany&code_verifier=<original-pkce-verifier>
~~~

The Basic header merely illustrates a client registered for `client_secret_basic`; the AS may also support `private_key_jwt` or mTLS. For **public first-party clients** (SPA/native), do not rely on embedded client secrets; clients must comply with public-client PKCE and redirect rules.

Pre-authorizing scopes **does not turn an authorization code into a multi-use token**, nor permit skipping redirect/client binding or reusing verifiers. Single-use codes must be atomically consumed by the AS.

### 6.4. Token Responses Are Not Blank Checks

~~~json
{
  "access_token": "<token-for-hr-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "hr.profile.read",
  "id_token": "<oidc-id-token-for-employee-portal>"
}
~~~

If the AT is a JWT:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["hr-api"],
  "client_id": "employee-portal",
  "scope": "hr.profile.read",
  "exp": 1893456000
}
~~~

This is an illustrative payload, **not a genuinely signed JWT**; timestamps are for study only. `hr-api` must verify token profile, signature/issuer, audience `hr-api`, expiration, scope, and object/tenant ACLs. Even a valid AT with `hr.profile.read` does not let Alice read Bob's profile.

## 7. First-Party Consent by Client Type

### 7.1. Backend/BFF Confidential Client

This architecture fits when a first-party app has a trusted backend and wants to **keep access/refresh tokens out of browser JavaScript**. The BFF:

1. Creates the PKCE transaction and keeps `code_verifier` server-side.
2. Sends the browser to the OP/AS and receives the callback at the exact redirect.
3. Exchanges the code at the token endpoint with registered client authentication.
4. Stores AT/RT in a protected server-side token store while the browser uses an application session cookie.
5. Calls APIs with ATs carrying the right audience and scope, enforcing domain authorization.

Do not automatically skip consent UI just because a BFF can hold a secret. Consent is a client/user/resource policy; confidential authentication proves only the **client**.

### 7.2. First-Party SPAs Remain Public Clients

A company SPA can be pre-authorized for baseline scopes, yet:

- A hardcoded `client_secret` in JS is not confidential.
- Authorization Code + PKCE and checking `state`/issuer/nonce (OIDC) remain required.
- Malicious JS via XSS can steal tokens/verifiers or send in-session requests.
- Browser RTs require protection, rotation/sender constraints, and expiry/revocation policies; consider BFF if risk is high.
- The AS must not rely solely on `Origin` or CORS to authorize APIs: non-browser callers ignore browser CORS enforcement.

Consent UI may appear less often, yet **security requirements for public clients do not shrink**.

### 7.3. First-Party Mobile/Native Apps

Official iOS/Android apps typically use **Authorization Code + PKCE via an external user-agent** per RFC 8252, avoiding embedded static secrets or embedded webviews that harvest passwords. Because apps run on user devices, risks like spoofed apps, redirect URI hijacking, and backup/token extraction persist.

Even if the AS omits consent UI for `mobile-employee-app`, it must still constrain scopes/redirects/issuer, protect credentials, and inform users of sensitive access per policy. App ownership differs from **device attestation**; never assume an app is a genuine release based on `client_id` alone.

### 7.4. First-Party Machine-to-Machine

Job `inventory-sync` uses **Client Credentials** to call `inventory-api` using **service** permissions. No Alice is consenting in a browser during that grant. The AS must verify workload/client authentication, scopes, and audience; the RS checks service principal/domain policy.

**Mistake:** a scheduler obtains a `client_credentials` token with `users.admin` and reads any user's requested data, arguing "the internal service is first-party". If acting **on behalf of a user**, check user/actor permissions or use policy-governed delegation/token exchange rather than escalating via app-only tokens.

### 7.5. Integrated Partners Do Not Become First-Party by Sharing SSO

A partner app may log in via the same OP, tenant, or federated domain, yet still be governed by another legal entity with different data handling. **Separate client registrations, owners, scopes, consent policies, and audits**; never use "can log in with corporate SSO" as the sole criterion to skip partner consent.

## 8. Scope, Consent, Audience, and Domain Permissions Must Stay Layered

Consider `employee-portal` requesting:

~~~text
requested: openid hr.profile.read hr.profile.write payroll.export
~~~

Under policy:

~~~text
registered client allowed: openid hr.profile.read hr.profile.write
pre-authorized baseline:   openid hr.profile.read
user's allowed actions:    view own profile, edit own phone
sensitive operation:       payroll.export requires special admin policy
resource binding:          hr-api, not payroll-api
~~~

The AS must withhold `payroll.export`. For `hr.profile.write`, the AS may require extra approval/step-up/interaction or deny per policy. For `hr.profile.read`, the AS may apply pre-authorization. The RS still checks **profile ID** and **editable fields**, not merely the token scope.

### 8.1. Scope Issuance Decision Table

| Request | Client Allowlist? | Pre-Authorized? | User/Domain? | Conclusion |
| --- | --- | --- | --- | --- |
| `openid` | Yes | Possibly | User auth per OIDC | Login allowed if OP/flow valid |
| `hr.profile.read` | Yes | Yes | Alice may read only her profile | AT may be issued; RS checks object |
| `hr.profile.write` | Yes | Not baseline | User may edit certain fields | AS may require fresh approval; RS blocks forbidden fields |
| `payroll.export` | No | No | Alice is not payroll admin | Not granted |
| `crm.customers.read` on another audience | No | No | Outside grant | Not granted |
| Unregistered `offline_access` | No | No | No consent | Must not auto-issue RT |

### 8.2. API Scopes Are Not OIDC Scopes

`openid` requests user authentication; `profile`/`email` request claim sets; `hr.profile.read` is an organizational API permission. Just because a first-party RP received `openid profile` does not give it the business scope `hr.profile.read`.

Similarly, `email_verified=true` or a `groups` claim in an ID token **does not** automatically authorize reading payroll. Map roles/tenants from verified sources and enforce object-level authorization.

### 8.3. Audience Independence from First-Party Status

A token with `aud=hr-api` must never be forwarded to `payroll-api`. Skipping audience validation in an "all internal APIs" system risks **cross-resource token substitution/confused deputy** attacks. When a backend calls downstream on a user's behalf, design token exchange/OBO (RFC 8693) with subject/actor/resource policies, or a separate authorized app-only grant for permitted system tasks.

### 8.4. Multi-Tenant Systems Must Block Cross-Tenant Grant Inheritance

A partner operating a multi-tenant platform may register clients with the same ID (or similar registrations) in tenant A and tenant B. Consent/approval in A **does not carry over to B**:

~~~text
tenant=company-a, principal=alice, client=portal, scope=hr.read
→ Not equivalent to
tenant=company-b, principal=bob, client=portal, scope=hr.read
~~~

Approval and policy keys must distinguish organization, client registration, principal or service context, resource, scopes, and policy version. Never record a global `consent=true` flag keyed only by `client_id`.

## 9. OpenID Connect `openid`, Claims, and Offline Access with First-Party

First-party OIDC login may request:

~~~text
scope=openid profile email
~~~

Where:

- `openid` is the mandatory scope of an **OIDC Authentication Request**.
- `profile` and `email` request end-user claim groups; the OP need not supply all of them.
- `address` and `phone` can request extra data yet require appropriate purpose/consent/privacy policies.
- `offline_access` requests access when the end user is absent, typically linked to refresh tokens and separate consent rules.

### 9.1. ID Tokens Are for the RP, ATs Are for the Resource Server

ID tokens typically carry `aud=employee-portal`, whereas ATs for `hr-api` carry `aud=hr-api`. An RS must never accept an ID token as an API credential merely because the same OP signed both.

The OP may return user claims in the ID token or via the **UserInfo Endpoint** per flow/policy. If the RP calls UserInfo, it must verify that `sub` in the UserInfo Response **matches the ID token `sub` exactly**. Never use email as an immutable identity key; use the **`(iss, sub)`** pair for external identity mapping.

### 9.2. First-Party `offline_access` Needs Independent Evaluation

In OIDC Core, `offline_access` is not implicitly granted just because an app is internal. The OP must hold an appropriate consent basis for offline access and enforce OIDC request/response-type rules; under standard conditions, `prompt=consent` is used when requesting offline access unless other criteria allow processing the request. **Never treat pre-authorized baseline scopes as a blanket license to issue unlimited RTs to every first-party client.**

Example:

~~~http
GET /oauth2/authorize?response_type=code&client_id=employee-portal&scope=openid%20offline_access%20hr.profile.read&prompt=consent&state=<random-state>&code_challenge=<s256-challenge>&code_challenge_method=S256&redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback HTTP/1.1
Host: auth.example.test
~~~

`prompt=consent` is an interaction request; **it does not prove** the user approved. Client registration, OP policy, consent, RT rotation/sender constraint, and TTL determine whether an RT is issued. Offline operations like profile syncing must halt upon revocation or user disablement per policy.

### 9.3. Never Escalate Scopes on Refresh

An RT issued under an `hr.profile.read` grant must not allow the client to send a refresh request asking for `payroll.export`. The AS must constrain scopes to the grant and client/user policy; refresh-token rotation/reuse detection and sender constraints (where present) address **credential replay**, never adding permissions.

### 9.4. Consent for Contact Claims Does Not Replace PII Processing Rights

Suppose an RP requests `openid email` to display the user's email address. Receiving `email` and `email_verified=true` does not automatically permit sharing it with third parties, sending marketing emails, or retaining it indefinitely. Policies covering **purpose, minimization, retention, and appropriate notices/consent/withdrawal** remain required independently of scope issuance mechanics.

## 10. Auditable Policy and Consent Record Models

Never store solely:

~~~json
{"client_id":"employee-portal","consent":true}
~~~

This record fails to show who decided, which scopes, which tenant and resource, or whether it expired or was revoked. For first-party, **pre-authorization bases** need a governance source and version; for user consent, approval records must bind contextually to the principal/grant.

### 10.1. Organizationally Governed Baseline Policy

Example **internal policy** (not a standard OAuth or Spring format):

~~~yaml
policy_id: employee-portal-baseline
policy_version: 7
client_registration_id: employee-portal-prod
client_owner: workforce-identity-team
classification: FIRST_PARTY_APPROVED
eligible_tenants: [company-a]
allowed_grants: [authorization_code]
allowed_resources: [hr-api]
preauthorized_scopes: [openid, hr.profile.read]
requires_interaction_scopes: [hr.profile.write]
blocked_scopes: [payroll.export]
offline_access:
  permitted: false
review_status: APPROVED
~~~

This is illustrative data: actual decisions must be enforced by the **AS policy engine, client registration, and domain authorization**. `classification` is valid only when updated via an authorized governance workflow, never from query parameters or client headers.

### 10.2. User/Admin Consent Record

~~~json
{
  "consent_id": "approval-894",
  "issuer": "https://auth.example.test",
  "registered_client_id": "partner-reporting-app",
  "subject": "alice",
  "tenant_id": "company-a",
  "resources": ["hr-api"],
  "granted_scopes": ["hr.profile.read"],
  "approval_source": "USER_INTERACTIVE",
  "policy_version": 7,
  "approved_at": "2026-11-23T02:00:00Z",
  "expires_at": "2026-12-23T02:00:00Z",
  "revoked_at": null
}
~~~

`approval_source` can represent `USER_INTERACTIVE`, `ADMIN_POLICY`, or `PREAUTHORIZED_FIRST_PARTY` depending on the IAM model, yet **never falsely label an admin or policy decision as "user consent"**. Audit retention must comply with personal data protection requirements.

### 10.3. Cache Boundaries and Versioning

Logical evaluation keys can include:

~~~text
issuer
+ registered_client_id
+ principal_or_service_context
+ tenant_id
+ audience/resource
+ granted_scopes
+ policy_version
~~~

This is a **design suggestion**, not a rigid table key. The goal is preventing Alice's approval in tenant A from applying to Bob in tenant B or a different API. When `policy_version` changes, cached decisions must be invalidated/re-evaluated under defined rules.

### 10.4. Auditing Without Leaking Credentials

~~~text
event=oauth_authorization_decision
decision=ALLOW
source=PREAUTHORIZED_FIRST_PARTY
registered_client=employee-portal-prod
principal_ref=<non-secret-reference>
tenant=company-a
resource=hr-api
granted_scope=hr.profile.read
policy_version=7
interaction_required=false
correlation_id=<opaque-correlation-id>
~~~

Never log raw access tokens, refresh tokens, authorization codes, PKCE verifiers, client secrets, passwords, or full UserInfo PII. Audits should answer **why a grant was issued**, never becoming a credential dump.

## 11. Consent Lifecycle: Policy Changes, Withdrawal, and Token Revocation

First-party pre-authorization and user consent are **decisions with lifecycles**, not permanent `true` flags.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: New client/scope/resource request
    PENDING --> APPROVED: Valid user/admin/policy authorization
    PENDING --> DENIED: User denies or policy forbids
    APPROVED --> REEVALUATE: Scope/tenant/owner/risk changes
    REEVALUATE --> APPROVED: Conditions still hold
    REEVALUATE --> DENIED: Conditions no longer hold
    APPROVED --> REVOKED: Approval withdrawn
    APPROVED --> EXPIRED: Approval expires per policy
    DENIED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

This diagram shows **application/AS policy states**, not an RFC-mandated state structure. Many systems keep registered client policies, OAuth consents, user sessions, token grants, and ATs/RTs in separate stores.

### 11.1. Before Silent/Pre-Authorized Issuance

~~~text
require trusted issuer and registered client owner
require client grant type / redirect / PKCE / authentication
require requested scopes/resources within approved policy
require correct principal, tenant and user account status
require grant not revoked and policy version still current
require no mandatory interaction / consent / step-up outstanding

if requirements pass:
    MAY skip interactive OAuth consent UI
    issue AT/ID token only within approved scope/audience
else:
    DENY or initiate policy-approved interactive authorization
~~~

No UI flag replaces these checks. Never turn a `payroll.admin` request into "first-party baseline" just because the client added a new scope.

### 11.2. User Withdraws Approval

In flows where the user may withdraw a grant:

1. The UI shows the user the **client, scopes/resources, and grant timestamp**, consistent with data privacy policy.
2. AS/IAM marks the grant/consent withdrawn and blocks issuing new tokens from the invalid grant.
3. Revoke the RT or entire grant via RFC 7009/AS revocation mechanisms where feasible.
4. Handle live ATs per SLA; disclose the actual effect of withdrawal.
5. Invalidate approval/token caches, audit, and monitor for clients attempting repeated silent re-grants.

If the first-party baseline is a **mandatory organizational policy**, the user might not hold an independent withdrawable OAuth user-consent grant. The system must describe rights and dispute/complaint channels honestly, **never building a fake "Withdraw" button that immediately re-grants silently**.

### 11.3. Logout Differs from Consent Withdrawal

| Event | Typical Effect | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **RP logout** | Clears local app session/token cache | OP session/RT/AT all revoked |
| **OP logout** | Ends OP authentication session per profile | All OAuth consents/grants invalidated |
| **Withdraw consent/grant** | AS issues no new tokens under withdrawn grant | Unexpired JWT AT immediately blocked by RS |
| **Revoke RT** | RT cannot mint new ATs | Live AT expires automatically |
| **Disable user/client** | Principal or registration invalid | Immediate status check at RS doing offline JWT verification |

### 11.4. JWT vs. Opaque Tokens When Permissions Change

With offline-verified **JWT ATs**, the AS revoking consent at `T1` does not necessarily block tokens issued at `T0` before `exp`. The RS needs a denylist/state-check or domain ACL if the SLA demands immediate revocation.

With **opaque ATs**, the RS introspecting at the AS receives `active=false`, yet an `active=true` cache can still cause delay. On introspection timeout, never fail open for an unverified token. Design freshness/caching around sensitivity and SLAs.

### 11.5. Refresh Tokens After First-Party Consent

Never default to unlimited RTs merely for first-party apps. If the AS issues RTs, enforce lifetimes, rotation/sender constraints, reuse detection, revocation, user/client/tenant policy checks on refresh, and single-flight controls preventing multi-tab/pod races. **Consent withdrawal or client policy changes must never be ignored just because an RT remains cryptographically valid.**

## 12. Threat Model: When First-Party Becomes a Privilege Escalation Shortcut

### 12.1. Spoofing the First-Party Attribute

~~~http
GET /authorize?client_id=unknown-app&scope=payroll.admin&first_party=true HTTP/1.1
Host: auth.example.test
~~~

If the AS trusts caller-supplied `first_party=true`, attackers bypass UI/approvals. Trust only **server-side registered client classifications** that have been formally approved. Matching display names or registration emails are insufficient to designate a client as first-party.

### 12.2. Dynamic Client Registration and Lookalike Names

An attacker self-registers a client named `Employee Portal` with an attacker redirect URL. If first-party policy matches on display name rather than immutable registration/owner, the AS may pre-approve scopes for the fake client.

Defenses: separate **authority to create trusted first-party registrations** from self-service registrations, verify domain/owner, enforce exact redirect allowlists, client authentication, scopes, resource grants, and versioned reviews.

### 12.3. Redirect URI Takeover and Code Interception

A first-party client uses a wildcard redirect `https://*.example.test/callback`; an attacker claims a dangling subdomain and captures the code. If PKCE was disabled because "it's a trusted client", the risk escalates. Enforce strict redirect registration, Authorization Code + PKCE S256, `state`/issuer binding, client auth for confidential clients, and TLS.

### 12.4. Silent Consent Laundering

An app with baseline `hr.profile.read` silently requests `payroll.export` in a new release. If the AS simply checks "first-party client" and issues it, user rights expand without review or approval. Defenses: allowlists by **scope/resource/policy version**, requiring review/interaction or denial for sensitive scopes.

### 12.5. Cross-Tenant Grant Reuse

Approval in tenant A must not apply in tenant B, even if the client shares the same `client_id`. Consent caches must distinguish tenant, principal, issuer, resource, scopes, and registration; the RS must enforce object tenant from trusted data.

### 12.6. Cross-Resource Confused Deputy

A token with `aud=hr-api` is forwarded to `payroll-api` because both share the same issuer/JWKS. If payroll verifies only signature, token substitution enables unauthorized access. Every RS checks expected `aud` and domain policy. For downstream delegation, use AS-approved token exchange/OBO with actor/subject policies.

### 12.7. App-Only Tokens Replacing User Authorization

A backend obtains `payments.admin` via Client Credentials and uses it to process a refund requested by Alice, regardless of whether Alice has permission. This is a **confused deputy**: app-only authority substituting for delegated user permissions. Verify Alice's domain rights or use appropriate delegation grants, never falling back to privileged service tokens.

### 12.8. Fake Consent UI Bypass and Privacy Violations

An app claims "we're first-party so consent isn't needed" yet shares PII with partners undisclosed in the original purpose. Suppressing OAuth UI **does not replace** privacy assessments, notices, data minimization, retention, and user rights under applicable laws. Never claim legal compliance from an OAuth flag.

### 12.9. Bearer Token Theft Despite Valid Consent

Tokens can leak via XSS/browser storage, APM, proxy logs, or redirects; attackers can replay unexpired ATs. Use TLS, log redaction, server-side token stores/BFFs where suitable, short AT TTLs, RT rotation/revocation, and DPoP/mTLS binding when risk warrants. PKCE protects **code redemption**, not all post-issuance replay.

### 12.10. Switching Grants to Circumvent Denied Consent

The AS returns `access_denied` or `consent_required`; the client falls back to an admin-privileged `client_credentials` flow to read user data anyway. This is **grant switching to bypass a decision**, not valid error recovery. The client must accept denial or initiate an approved authorization flow.

## 13. Java/Spring Authorization Server: Limits of `requireAuthorizationConsent(false)`

Spring Authorization Server exposes registered client settings controlling whether **authorization consent UI** is required. The following example illustrates a **first-party web backend** approved by the IAM owner with baseline `openid` + `hr.profile.read`. Never use it as a mechanism to attach a blanket trusted flag to arbitrary clients or resources.

### 13.1. First-Party `RegisteredClient`

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.oidc.OidcScopes;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

class EmployeePortalClientRegistration {
    static RegisteredClient create(
            PasswordEncoder passwordEncoder,
            String secretFromProtectedStore) {

        return RegisteredClient.withId(UUID.randomUUID().toString())
                .clientId("employee-portal")
                .clientSecret(
                        passwordEncoder.encode(secretFromProtectedStore))
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationGrantType(
                        AuthorizationGrantType.REFRESH_TOKEN)
                .redirectUri(
                        "https://portal.example.test/login/oauth2/code/company")
                .scope(OidcScopes.OPENID)
                .scope("hr.profile.read")
                .clientSettings(ClientSettings.builder()
                        .requireProofKey(true)
                        .requireAuthorizationConsent(false)
                        .build())
                .tokenSettings(TokenSettings.builder()
                        .accessTokenTimeToLive(Duration.ofMinutes(5))
                        .refreshTokenTimeToLive(Duration.ofHours(8))
                        .reuseRefreshTokens(false)
                        .build())
                .build();
    }
}
~~~

This snippet illustrates the **Spring Authorization Server API in supporting versions**; running it requires dependencies/imports and real AS configuration. The 5-minute/8-hour TTLs are **illustrative teaching values**, not fixed recommendations for every organization. `secretFromProtectedStore` is a runtime secret injected from a secret manager; **never hardcode or print it to logs**.

**Reading the settings accurately:**

| Setting | Effect | What It Does Not Mean |
| --- | --- | --- |
| `requireProofKey(true)` | Requires PKCE in Authorization Code flow per AS support | Skips client authentication or redirect validation |
| `requireAuthorizationConsent(false)` | Does not force user consent UI for this registered client under the standard mechanism | Client gets all scopes/resources/tenants |
| `scope(OidcScopes.OPENID)` | Permits requesting OIDC authentication scope | ID tokens can be used as ATs at `hr-api` |
| `scope("hr.profile.read")` | Registration allows this scope per policy | Alice can read every employee's profile |
| `accessTokenTimeToLive(...)` | AT TTL applied by AS policy to issued tokens | AT is immediately revoked upon user logout |
| `reuseRefreshTokens(false)` | Enables rotation behavior on corresponding refresh token settings | Eliminates RT replay risks or races |

**Important:** Spring `RegisteredClient` scope allowlists constrain which scopes the client is registered for, yet **do not replace** user entitlements/tenant policies, audience issuance, or legal data consent. For sensitive permissions, implement dedicated authorization policies rather than relying solely on `requireAuthorizationConsent(false)`.

### 13.2. Sensitive or Third-Party Clients

Another registration can require UI:

~~~java
RegisteredClient thirdParty = RegisteredClient
        .withId(UUID.randomUUID().toString())
        .clientId("partner-reporting")
        .clientSecret(passwordEncoder.encode(partnerSecretFromStore))
        .clientAuthenticationMethod(
                ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(
                AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("https://partner.example.test/callback")
        .scope("hr.profile.read")
        .clientSettings(ClientSettings.builder()
                .requireProofKey(true)
                .requireAuthorizationConsent(true)
                .build())
        .build();
~~~

This merely illustrates **two registrations with different policies**; never assume all third-party clients must show a popup or all first-party clients can skip. Decisions must rest on client owner, privilege level, data category, user/admin consent, applicable law, and risk policy.

### 13.3. Consent Service Is Data, Not Client Classification

Spring Authorization Server offers `OAuth2AuthorizationConsentService` to manage consent when needed:

~~~java
OAuth2AuthorizationConsent existingConsent =
        consentService.findById(
                registeredClient.getId(),
                principalName);

if (existingConsent != null) {
    boolean allowedRead =
            existingConsent.getAuthorities().contains(
                    new SimpleGrantedAuthority(
                            "SCOPE_hr.profile.read"));
    // Merely one input for policy; does not replace tenant/aud/ACL.
}
~~~

This snippet assumes objects are injected in the same context. **Do not** assume every first-party pre-authorized request must have an `OAuth2AuthorizationConsent` record: when consent UI is not required, the AS can rely on registration/policy without creating persisted user consent as above. Conversely, an existing consent record **does not automatically** permit future requests exceeding scopes/audiences/new policy versions.

### 13.4. Narrow Policy Engine by Tenant, Scope, and Resource

An independent Java 17 domain evaluator, invoked **after the AS has verified client/transaction**:

~~~java
import java.util.Set;

record FirstPartyPolicy(
        String registeredClientId,
        Set<String> eligibleTenants,
        Set<String> allowedResources,
        Set<String> allowedScopes,
        Set<String> preauthorizedScopes,
        int version) {}

record AuthorizationRequestContext(
        String registeredClientId,
        String tenantId,
        String resource,
        Set<String> requestedScopes) {}

enum UiDecision { PREAUTHORIZED, REQUIRE_APPROVAL, DENY }

final class FirstPartyConsentPolicy {
    UiDecision evaluate(
            FirstPartyPolicy policy,
            AuthorizationRequestContext context) {

        if (!policy.registeredClientId()
                .equals(context.registeredClientId())) {
            return UiDecision.DENY;
        }
        if (!policy.eligibleTenants()
                .contains(context.tenantId())) {
            return UiDecision.DENY;
        }
        if (!policy.allowedResources()
                .contains(context.resource())) {
            return UiDecision.DENY;
        }
        if (!policy.allowedScopes()
                .containsAll(context.requestedScopes())) {
            return UiDecision.DENY;
        }
        return policy.preauthorizedScopes()
                .containsAll(context.requestedScopes())
                ? UiDecision.PREAUTHORIZED
                : UiDecision.REQUIRE_APPROVAL;
    }
}
~~~

**Intentional limits:** The code above only **decides whether UI can be skipped**, not a complete OAuth authorization provider. Before invoking the evaluator, the AS still must authenticate user/client and verify registration, redirect, PKCE, grant, resource owner/session, requested scope syntax, and risk. After returning `REQUIRE_APPROVAL`, the AS must run an **authoritative** approval flow; approval UI must not allow actions the user could not otherwise grant.

`registeredClientId` in `context` must come from the **AS-resolved client registration**, not a request field `first_party`. Policy version/owner/revocation state must be verified outside this snippet. Even for apps with one user-specific resource, object permissions must be enforced by the RS against real data.

### 13.5. When Dynamic Consent UI Is Needed, Don't Rely on a Single Boolean

`requireAuthorizationConsent(false)` is a **per-registered-client** setting and cannot natively express rules like "skip for scope A, prompt for scope B". When requirements vary by scope/tenant/risk, evaluate these architectural options:

1. **Separate client registrations** by sensitivity, resource, and consent policy.
2. Implement a **policy-driven custom authorization/consent flow** inside the AS, bound to verified client registration and transaction.
3. Reject grants exceeding the baseline and require clients to use an approved flow/registration for sensitive rights.

Never mutate `RegisteredClient` in the database on user whim just to suppress UI, and never override authentication providers in ways that bypass scope/client checks. In Spring Authorization Server, customizations must integrate with the **framework version's** proper extension points and have security tests.

## 14. Spring OAuth2 Login and Resource Server Still Must Protect Tokens

### 14.1. First-Party App as an OIDC Client

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-op:
            issuer-uri: https://auth.example.test
        registration:
          employee-portal:
            provider: company-op
            client-id: employee-portal
            client-secret: INJECT_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - hr.profile.read
~~~

`INJECT_FROM_SECRET_MANAGER` is a placeholder; never commit real secrets. When performing OIDC login, Spring Security must verify the ID token (expected issuer, audience/client ID, signature/time/nonce per profile), use `(iss, sub)` for external identity mapping, and never send ID tokens as bearer ATs to APIs.

A BFF can keep OAuth tokens server-side; browsers use only `HttpOnly`/`Secure` application session cookies with CSRF/XSS defenses. **AS consent policy does not dictate client token storage.**

### 14.2. Resource Server Checks Audience Independently

~~~java
@Bean
JwtDecoder hrJwtDecoder() {
    String issuer = "https://auth.example.test";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withIssuerLocation(issuer)
            .build();

    OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(issuer);
    OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("hr-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Token not issued for hr-api",
                            null));

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    standard, audience));
    return decoder;
}
~~~

This example uses Spring Security 6.x and requires version-appropriate imports/bean wiring. Production requires access-token type/profile validation, a JWS algorithm allowlist, issuer/JWKS trust, tenant/principal policies, and key rotation handling. Never let the RS fetch a JWKS URL from an untrusted token header `jku`.

### 14.3. Business Permissions Must Be Enforced at the API

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_hr.profile.read') " +
    "and @employeePolicy.canRead(authentication, #employeeId)")
public EmployeeProfile getEmployeeProfile(String employeeId) {
    return employeeRepository.findById(employeeId)
            .map(EmployeeProfile::from)
            .orElseThrow();
}
~~~

`employeePolicy`, `employeeRepository`, and `EmployeeProfile` are domain abstractions requiring your implementation. `@EnableMethodSecurity`, method parameter naming, and Spring Security expression setup must match your version. `employeePolicy.canRead(...)` must verify authenticated subject, tenant, owner/HR role, and record loaded from a trusted store; never treat URL `employeeId` as permission proof.

If an access token belongs to a **Client Credentials** service principal, never coerce `sub` into an end user; apps need service-specific policies distinct from user-delegated access.

### 14.4. Why Should APIs Never Rely on `hasAuthority("SCOPE_openid")`?

`openid` merely requests OIDC authentication. If a payroll route uses:

~~~java
// SEMANTICALLY WRONG FOR THE PAYROLL API
.requestMatchers("/payroll/**")
    .hasAuthority("SCOPE_openid")
~~~

then any AT mapped with `openid` passes a check that does not represent payroll rights. Require **API-specific scopes** actually granted such as `payroll.read`, expected audience `payroll-api`, and employee/tenant/record authorization.

### 14.5. 401/403 and Re-Interaction

| Response | Likely Cause | Handling |
| --- | --- | --- |
| `login_required`/`interaction_required` at OP | Silent SSO prerequisites unmet | Switch to valid interactive OIDC flow |
| `consent_required` at OP | Fresh approval required | Display consent UX per policy, never auto-skip |
| `access_denied` | User/policy denied grant | Halt action or request permission via valid workflow |
| `401 invalid_token` at RS | Missing/wrong/expired/unverifiable AT | Use valid grant to acquire another AT if allowed |
| `403 insufficient_scope` at RS | Valid AT lacking required scope | Do not blindly refresh same scope; request new permission when policy allows |
| `403/404` from object ACL | User lacks record permission | Never use first-party flags or admin tokens to bypass |

**Never** treat consent errors as a reason to downgrade to password grants or broader client credentials. Recovery must respect registered grants, principals, and policies.

## 15. First-Party Consent Test Matrix (50 Cases)

The test environment should include an AS/OP with **at least two first-party registrations**, one partner registration, multiple tenants, user scopes, session/consent repositories, and two resource servers. Test tokens must use **test-only issuers/keys**. Every negative test needs a matching positive control so tests don't pass merely because the AS/RS always rejects due to broken JWKS, networking, or registration.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| C01 | Registered first-party portal requests baseline `openid hr.profile.read` | AS may issue grant without displaying a new consent UI |
| C02 | First-party client invokes user-delegated flow without user login | AS requires valid authentication; never blindly mints tokens |
| C03 | Untrusted client sends `first_party=true` | AS ignores classification override in request |
| C04 | Unknown client uses display name matching official portal | Does not inherit preauthorized policy |
| C05 | Self-service dynamic registration attempts to set trusted label | IAM policy blocks classification escalation |
| C06 | Portal requests scope outside allowed registration | AS denies or narrows grant per policy |
| C07 | Portal requests valid `hr.profile.read` for resource `payroll-api` | AS rejects audience outside allowlist |
| C08 | Client swaps redirect to attacker-owned domain | AS rejects authorization request |
| C09 | Callback `state` mismatches transaction | RP rejects, does not exchange code |
| C10 | Wrong PKCE `code_verifier` | AS rejects code redemption |
| C11 | Authorization code already consumed once | AS refuses second exchange |
| C12 | Confidential first-party client sends wrong client secret/private-key assertion | AS rejects even if baseline policy allows scope |
| C13 | First-party mobile app without secret, registered public, valid PKCE | Does not demand embedded secret; enforces public-client policy |
| C14 | Public SPA embeds secret and requests client_credentials user data | AS blocks app-only grant exceeding policy |
| C15 | Partner client authenticates via same OP and requests portal baseline | Does not inherit first-party rights |
| C16 | Existing approval covers only `hr.profile.read`, client asks `hr.profile.write` | Requires approval/step-up per policy or is denied |
| C17 | Sensitive `payroll.export` marked blocked even if user clicks Allow | Never grants permission violating client/domain policy |
| C18 | Browser sends `prompt=none` without OP session | OP returns `login_required`/appropriate interaction error |
| C19 | `prompt=none` when new scope needs consent | OP returns `consent_required` or appropriate interaction error |
| C20 | Scope stays baseline, OP session and policy valid | Silent grant succeeds without bypassing validation |
| C21 | Requests `openid`, Code + PKCE succeeds | RP receives and validates ID token per OIDC |
| C22 | Request omits `openid` yet app treats as OIDC login | RP does not demand/expect OIDC ID token |
| C23 | ID token `aud=employee-portal` sent to `hr-api` | RS rejects token purpose/audience |
| C24 | ID token has `iss` differing from trusted OP | RP rejects |
| C25 | UserInfo `sub` differs from ID token `sub` | RP refuses to use UserInfo |
| C26 | `email` scope requested yet user declines disclosure | OP respects consent/policy; RP handles missing claim |
| C27 | Client requests `offline_access` disallowed by baseline policy | Never auto-issues RT |
| C28 | Client validly requests offline access under matching consent/OP policy | RT issued only when grant/profile permits |
| C29 | RT revoked then client attempts refresh | AS denies new token issuance |
| C30 | RT rotation occurs, old RT replayed | AS applies reuse policy, never blindly mints AT |
| C31 | User withdraws consent yet client tries silent re-grant on same grant | Never silently re-issues violating withdrawal policy |
| C32 | Admin narrows baseline scopes in new policy version | Subsequent token issuance follows new version/approval |
| C33 | Old JWT AT still unexpired after policy change | RS enforces revocation/domain ACL per SLA, without assuming auto-invalidation |
| C34 | Opaque AT introspection returns `active=false` | RS rejects |
| C35 | Introspection timeout or invalid TLS cert | RS never fails open when unable to verify |
| C36 | Alice in tenant A applies approval to tenant B | AS/RS rejects cross-tenant |
| C37 | Bob in same tenant uses Alice's persisted user consent | Never grants rights from wrong principal's approval |
| C38 | Same client switches audience from HR to payroll | Token cache/AS policy refuses cross-resource reuse |
| C39 | New client has identical display name but different registration ID | Cannot borrow old client's policy/consent |
| C40 | Validly signed access token has wrong `aud` | RS rejects |
| C41 | AT has valid issuer/audience/scope, yet profile belongs to another employee | RS rejects via object-level ACL |
| C42 | AT has `scope=openid` lacking `hr.profile.read` | RS denies API authorization |
| C43 | User/admin denies sensitive scope; backend falls back to admin service token | Test catches and forbids confused deputy |
| C44 | Token `aud=hr-api` forwarded to `payroll-api` | Payroll rejects cross-resource token substitution |
| C45 | First-party app keeps RT in browser local storage, simulated XSS | Threat test detects exposure; demands mitigation/BFF/rotation |
| C46 | Token issuer/JWKS supplied by client via attacker `jku` | RP/RS trusts only configured issuer/JWKS |
| C47 | User logs out of RP while OP session stays live | Test distinguishes RP vs. OP logout; never claims all grants revoked |
| C48 | Privacy data leaks into APM logs despite valid OAuth scopes | Data minimization/log redaction tests fail |
| C49 | Consent UI skipped yet audit falsely logs `USER_INTERACTIVE` | Audit truthfully logs `PREAUTHORIZED_FIRST_PARTY` |
| C50 | Policy rolls back from newer version to older broader version | Never resurrects sensitive approvals if review/revocation policy forbids |

### 15.1. Isolating the Exact Security Boundary in Tests

To prove **scope policy** works, keep client, user, redirect, PKCE, issuer, resource, and session all valid:

~~~text
Positive test:
  client=employee-portal
  scope=openid hr.profile.read
  resource=hr-api
  tenant=company-a
  result=ALLOW per baseline

Negative test:
  identical to positive test, only adding payroll.export
  result=DENY or approval policy cannot grant outside allowlist
~~~

If both fail due to a wrong client secret, the test fails to prove the pre-authorization scope check. Similarly, audience tests require an AT with the right audience accepted by the RS and an AT with the wrong audience rejected while all other claims/keys are valid.

### 15.2. Testing Consent State in Both Directions

A first-party baseline policy does not necessarily create a persisted **user consent record**; whereas a partner flow may require an explicit approval record. Tests must verify according to the **actual authorization source**:

~~~text
First-party baseline:
  policy allows hr.profile.read
  → no required UI
  → audit source PREAUTHORIZED_FIRST_PARTY
  → no invented USER_INTERACTIVE record

Partner app:
  no existing consent for Alice, hr.profile.read
  → consent UI if policy requires
  → Alice approves
  → correct approval persisted
  → later requests still check policy and resource
~~~

Never assert "missing consent DB row = failure" across every first-party scenario. Conversely, never let partner self-registrations default into trusted policies.

### 15.3. Concurrency Testing During Revocation

Run concurrent requests:

~~~text
Thread A: admin revokes approval / disables client.
Thread B: client attempts refresh.
Thread C: client attempts new code authorization.
Thread D: RS handles a still-valid JWT AT.
~~~

Results must comply with the AS **linearization/transaction policy** and RS revocation SLA:

- New grants/RT refreshes after revocation takes effect must never be issued in violation of policy.
- Never let stale approval caches auto-regrant permissions.
- Live ATs are blocked by the RS per TTL/denylist/status-check and committed policy.
- Audits record decisions clearly with policy version and timestamp; never log raw tokens.

Never cite a single-JVM `synchronized` lock as proof of concurrency safety for multi-node AS clusters. Test real database/CAS/transactions and cache invalidation.

### 15.4. Testing UI and User Comprehension

Consent UX is more than clicking Allow/Deny buttons:

1. Trusted client/owner name and requested resource are clearly visible.
2. Scopes are explained in user-intelligible actions, not merely technical names.
3. Sensitive permissions/offline RTs explain scope and lifetime.
4. No dark patterns making "Allow" the sole visible option when users may decline.
5. Paths to inspect/withdraw rights exist where policy permits, with truthful revocation-effect info.
6. Mobile/SPA/BFF display consent in the right context without user-swapping via session mix-up.

If policy is mandatory organizational access, UX must **state that plainly** rather than pretending it is a withdrawable choice.

## 16. Four Practical Scenarios

### Scenario A: Employee Portal Skips Consent on Every Login

The organization owns portal/AS/HR API and approved `hr.profile.read` as baseline for employees viewing their own profiles. The AS skips repeating the OAuth consent screen at every SSO login.

**Conclusion:** This can be sound first-party pre-authorization provided client registration, tenant, scope, audience, user authentication, and policies are enforced. ATs still must be restricted by `hr-api` to the user's own profile. Privacy notices/data retention remain separate obligations, never "completed" just by skipping UI.

### Scenario B: Internal App Silently Requests an Added Payroll Scope

A portal update adds payroll export and appends `payroll.export` to the authorization request. Developers assume "same company means auto-grant without approval".

**Problem:** First-party was turned into blanket trust. The new scope is sensitive, likely targeting another API and role.

**Solution:** AS matches the request against registered scopes/resources/approval versions. Reject or require admin review/explicit user interaction if the user holds authority; RS enforces role/tenant/record checks. Never issue payroll tokens just because the client's display name is Portal.

### Scenario C: First-Party Mobile App Without a Secret

The official mobile app is a public client sharing a `client_id` inside its binary. Developers want the AS to disable PKCE since the company built the app and skips consent.

**Problem:** App ownership proves neither client instance authenticity nor secret confidentiality. Attackers can extract the client ID/redirect scheme and intercept authorization codes.

**Solution:** Authorization Code + PKCE S256 via system browser/external user-agent, state/issuer binding, native redirect URIs per RFC 8252, secure token storage, and registration policy. Baseline preauth may be applied **separately**, never dropping client/security controls.

### Scenario D: User Withdraws Permission Yet JWT Remains Accepted

Alice revokes `hr.profile.read` for an app, and the AS revokes RTs and consent records. However, a previously issued JWT AT has 4 minutes left before `exp`; `hr-api` checks signatures offline only and still allows access.

**Problem:** Grant/RT revocation does not necessarily revoke JWT ATs immediately. If the product promised "revocation takes effect immediately", the implementation violates its SLA.

**Solution:** Pick a revocation model upfront: appropriately short TTLs, state/denylists or domain ACL checks when immediate blocking is required, bounded opaque introspection freshness/caches, and accurate user disclosures. Never treat consent screen presence/absence as proof all ATs were revoked.

## 17. Operations: Measuring First-Party Policy Safety

Pre-authorized first-party consent improves UX yet raises AS governance responsibility. Success must never be measured solely by "fewer popups". Track both **grant appropriateness** and **ability to detect privilege expansion**.

### 17.1. Useful Metrics

| Signal | Meaning | Interpretation |
| --- | --- | --- |
| `oauth_authorize_allowed_total` by client/scope/resource/policy decision | Grants issued | Spot new scopes or sudden spikes per client |
| `oauth_authorize_denied_total` by reason | Denied grants | Distinguish policy rollouts, attacks, and client bugs |
| `consent_interaction_required_total` | Requests requiring new approval | Verify sensitive scope flows trigger UI properly |
| `consent_withdrawal_total` | Approvals/grants withdrawn | Track clients continuing to request tokens post-withdrawal |
| `refresh_token_reuse_detected_total` | RT replay/rotation race signal | Separate attacks from concurrency bugs; never log RTs |
| `resource_audience_rejected_total` | AT sent to wrong API | Detect cross-resource forwarding or token substitution |
| `authorization_policy_version_mismatch_total` | Stale cache/approval | Verify rollout/invalidation effectiveness |
| `revocation_propagation_latency` | Delay from revocation to RS rejection | Compare against SLAs for sensitive APIs |

Metric names are **illustrative**, not Spring/OAuth standards. Avoid PII or excessive cardinality on tenant/subject labels; use safe correlation IDs and appropriate sampling.

### 17.2. Alerts for Anomalous Changes

Worthwhile alerts to consider:

- A first-party client starts requesting **new scopes/resources** outside its allowlist.
- A registration changes redirect URIs, owner, client auth method, or grant type outside change windows.
- `prompt=none` failure rates due to `consent_required` spike after a rollout.
- Refresh requests persist after a grant was revoked.
- An app-only service token hits user-delegated endpoints frequently.
- RS reports rising `invalid_token` audience mismatches or cross-tenant 403s.
- A policy rollback reintroduces sensitive scopes without approval/version review.

Focus on **actionable events**; never build dashboards collecting raw JWTs, emails, phone numbers, or credentials.

### 17.3. Process for Changing Baseline Policies

Before adding `hr.profile.write` to pre-authorized scopes:

1. Confirm the **business purpose and authorized proposers**.
2. Analyze sensitive data/actions and tenant/resource limits.
3. Determine user/domain rights and whether step-up or fresh consent is required.
4. Review registered client, redirects, scopes, grants, and public/confidential type.
5. Assess privacy notices/consent, retention, and withdrawal mechanisms under applicable law/policy.
6. Run negative tests with old/new scopes, authorized/unauthorized users, and other APIs.
7. Bump policy version, roll out with monitoring, and invalidate caches as needed.
8. Ensure safe rollbacks **never restore previously revoked permissions**.

### 17.4. Token Compromise Incident Response

If a first-party AT/RT leaks:

- Isolate the leak source (logs, XSS, proxies, secret stores) and stop further exposure.
- Revoke RTs/grants or credentials per incident scope; rotate client keys/secrets if needed.
- Identify live ATs, affected audiences/scopes/tenants, and block via denylists/domain policies if SLA requires.
- Investigate audits via token fingerprints/correlation metadata **without logging raw tokens**.
- Check whether "trusted first-party" was abused to request broad scopes or forward tokens to wrong resources.
- Notify and remediate per organizational incident/privacy obligations; update baseline risk models.

Disabling consent popups after an incident **solves zero token theft**; fix credential handling, trust boundaries, and revocation.

## 18. Production Checklist for First-Party Consent

### 18.1. Registration and Permission Sources

1. **Ownership:** Is there proof the client belongs to the organization with an approved owner, beyond display name/domain?
2. **Client type:** Is first-party ownership separated from public/confidential credential capability?
3. **Grant types:** Are user-delegated flows using Authorization Code + PKCE, and app-only Client Credentials scoped separately?
4. **Redirects:** Exact registered redirects, HTTPS/native profiles, valid state/issuer/PKCE, and client auth?
5. **Tenant/resource:** Does preauthorized policy enforce tenant/audience and scope allowlists per client registration?
6. **Scope baseline:** Are approved versions, change controls, and sensitive-scope exclusions in place?
7. **Source:** Are policies/approvals truthfully audited as admin, interactive user, or pre-authorized first-party?

### 18.2. User Interaction and Privacy

8. **Skip consent UI:** Skipped only when client/subject/resource/scope/tenant/risks are policy-permitted?
9. **New permissions:** Do new scopes, new audiences, or new data-processing purposes undergo review?
10. **Silent OIDC:** Does `prompt=none` succeed only when eligible, properly handling `consent_required`/`login_required`?
11. **OIDC:** Does `openid` serve authentication and `profile`/`email` serve claim disclosure without replacing API scopes?
12. **Offline access:** Do `offline_access`/RTs have dedicated consent/policies and sound lifetimes/rotation?
13. **Privacy:** Are notices, purposes, minimization, retention, and withdrawal handled per obligations separately from OAuth UI?
14. **UX:** When shown, does consent UI accurately display app owner, scopes, resource, data recipients, and valid choices?

### 18.3. Token Issuance and Validation

15. **AS issuance:** Never issues scopes/resources exceeding registration, user/admin policy, and actual grants?
16. **ID token:** Does the RP verify OIDC issuer/audience/nonce/time and never send ID tokens to APIs?
17. **AT audience:** Does every RS check its exact expected `aud` even under a shared issuer?
18. **JWT/opaque:** Signatures/JWKS or trusted introspection, `exp`, and token type/status enforced per profile?
19. **Domain ACL:** Are tenant/owner/role and per-object permissions enforced by the RS?
20. **RT lifecycle:** Proper rotation/sender constraint, replay detection, expiry, and single-flight controls?
21. **Revocation:** Clear SLAs and blocking mechanisms for active ATs upon withdrawal/logout/user disablement?
22. **Token exchange:** Never forwards tokens to wrong audiences or falls back to app-only admin when users decline?

### 18.4. Operations/QA

23. **Monitoring:** Metrics by registration/scope/audience/decision source and alerts for policy drift?
24. **Audit:** Policy version, approved actor, principal, tenant, and resource logged safely without raw credentials/PII?
25. **Regression:** Tests for first-party UI skip, third-party consent, scope escalation, tenant reuse, revoke/refresh, and RS ACL?
26. **Key/config lifecycle:** Client secrets/private keys, signing keys, redirects, and ownership rotated/reviewed?
27. **Fail closed:** Consent cache/AS policy/issuer discovery/introspection failures never grant unverified rights?
28. **Change control:** Baseline updates require reviews, canaries, negative tests, and rollbacks that never reinstate revoked permissions?

## 19. Self-Check Questions

**Q1. Does a first-party client mean the AS must skip the OAuth consent screen?**

No. First-party describes an ownership/trust relationship. The AS **may** pre-authorize baseline scopes per policy and skip UI, yet OAuth imposes no rule saying "first-party = skip".

**Q2. With `requireAuthorizationConsent(false)`, can client, PKCE, and scope checks be skipped?**

No. That setting governs only the consent UI step in Spring Authorization Server; client registration, redirect URIs, grants, client authentication, PKCE, user, audience, and domain permissions still must be checked.

**Q3. Can an official SPA treat a secret embedded in JavaScript as confidential?**

No. The SPA/browser JS layer is a public client. First-party ownership does not make it confidential; use Authorization Code + PKCE, XSS controls, and appropriate token storage policies.

**Q4. Does an OIDC `openid` login implicitly approve `payroll.export`?**

No. `openid` requests OIDC authentication, not payroll permissions. Sensitive scopes require appropriate AS client/user/admin policy, audience, and RS authorization.

**Q5. Must a persisted `OAuth2AuthorizationConsent` record exist for every first-party baseline grant?**

Not by default. An AS may rely on registered client pre-authorization/organizational policies without a user interactive consent record. The decision source must be truthfully audited without fabricating user consent.

**Q6. If user consent already exists for `hr.profile.read`, can the client automatically add `hr.profile.write` next time?**

No. New scopes must be evaluated by the AS against registration, policy, and resource owner rights. They may require approval/step-up or be denied.

**Q7. Can a first-party client use an AT with `aud=hr-api` at `payroll-api` because they share an issuer?**

No. Every RS validates expected audience, token type, and scope/ACL. A shared signature does not make a token universally valid.

**Q8. Does `prompt=none` force the OP to perform silent consent?**

No. When a session/consent is missing or interaction is needed, the OP returns an appropriate error; the client must handle an interactive flow rather than disabling policy.

**Q9. Why must `offline_access` be reviewed separately for internal apps?**

Because RTs/offline grants extend access when the user is absent. OIDC mandates specific consent/offline-access semantics; first-party status neither grants unlimited RTs nor waives rotation/revocation.

**Q10. After a user withdraws approval, do live JWT ATs expire immediately?**

Not necessarily. If the RS validates JWTs offline only, it may accept them until `exp`. TTLs/denylists/status checks/domain policies are needed per SLA.

**Q11. If there is no consent screen, has the company automatically met privacy consent obligations?**

No. OAuth consent UI and data privacy/legal notice obligations are separate issues. Appropriate policies/assessments for data-processing purposes are required rather than inferring compliance from AS flags.

**Q12. Can an app within the same conglomerate reuse consent from tenant A to read tenant B?**

No. Policies/consents must partition by tenant/principal/client/resource/scope; the RS still enforces object-level tenant permissions.

**Q13. Can a backend use an admin service token to fulfill Alice's request after Alice denied consent?**

No. Using privileged service rights in place of delegated user permissions is confused deputy/authorization bypass, unless a separate authorized system policy applies independently.

**Q14. Does a first-party client using `client_credentials` require user consent UI?**

There is no interactive user in a Client Credentials grant. App-only permissions derive from service registration/IAM policy and **must never be treated** as user-delegated access.

**Q15. What should be logged when the AS skips consent UI?**

Log policy/client ID, decision source, principal/tenant/resource/scope, policy version, and safe timestamp/correlation ID; **never** log raw tokens or pretend the user just clicked Allow.

## 20. Standards and Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, authorization grants, client registration, scopes, and resource-owner approval.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): securing OAuth, avoiding ROPC/implicit, refresh token replay, and sender constraints.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes and client transactions.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): public native clients, external browsers, and redirect security.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for resources/audiences and preventing cross-resource substitution.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation and actor/subject trust in multi-hop services.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing bearer ATs, token theft/replay, and HTTP error semantics.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access-token profile and issuer/audience/client/scope claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token status, `active`, and introspection trust.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, limits on issued ATs, and grant lifecycles.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens mitigating token replay.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, user authentication, `prompt=none`, `offline_access`, ID tokens, UserInfo, and consent.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer/OP metadata.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): RegisteredClient, ClientSettings, OAuth2AuthorizationConsent/ConsentService, TokenSettings.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): authorization endpoint, consent handling, and extension points.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html) and [Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): OIDC client login and API token validation.

**Key Takeaway:** **First-party consent is neither a grant type nor blanket license to skip authorization steps.** For organizationally controlled clients, the AS **may** omit repeating the OAuth consent UI for **approved scopes/resources/tenants** when user/session/policy are valid. However, `requireAuthorizationConsent(false)` does not eliminate client authentication, PKCE, issuer/audience checks, user entitlements, or object ACLs. **New scopes, offline access, sensitive permissions, and changes in data-processing purpose** must be evaluated under proper consent/admin/privacy policies. Revocation, token TTLs, refresh rotation, issuer trust, and audits determine whether withdrawn rights truly cease to be usable.
