# Consent Is an Authorization Decision

A user logs in to an order management application and sees the screen:

> **"The Sales Report application wants to view your list of orders. Allow or Deny?"**

The user has logged in successfully, but that is **not yet** a reason for the Sales Report application to automatically be allowed to read every order. Authentication answers the question **"Who is logging in?"**; whereas **consent** in an OAuth 2.0 flow typically expresses the decision **"Do you agree to allow this OAuth client to exercise the described permissions, under specific conditions, or not?"**.

**Consent is a contextual authorization decision, not a password entry operation, not an access token, not a guarantee that the client is allowed to do everything, and not a replacement for authorization at the Resource Server.** The Authorization Server (AS) must combine the decision of the authorized principal, grants/policies, and client limits before issuing a token. When an API receives an access token, it still must verify the issuer, audience, scope, expiration, and permissions on the specific object.

This lesson belongs to the **Consent** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content links consent with the trust model and lifecycle of **JWTs, opaque tokens, access tokens, refresh tokens**, OAuth 2.0/OpenID Connect (OIDC), claims, scope, audience, storage, revocation, and preventing stolen or abused tokens/authorizations.

After this lesson, you will be able to explain what consent decides, distinguish **authentication – user approval – authorization grant – token issuance – API authorization**, design consent screens and consent records with proper boundaries, handle allow/deny outcomes, prevent OAuth consent phishing, and build security tests.

## 1. Consent Does Not Equal Login

Let us separate four steps that may appear in an OAuth flow:

| Question | Concept | Primarily Responsible Party |
|---|---|---|
| **Who is this person?** | Authentication (user authentication) | Identity Provider / Authorization Server depending on architecture |
| **Does the authorized person/mechanism approve the client requesting this permission?** | Consent / approval (approval decision) | Subject authorized to decide, via the AS and relevant policies |
| **May the AS issue a credential representing the permitted rights?** | Authorization grant evaluation and token issuance | Authorization Server |
| **Is this request allowed to read/modify a specific resource?** | Resource authorization | Resource Server and business policy |

A valid login session only proves identity at a certain level of assurance. A user may log in to view their account, yet **deny** a third-party application from reading their order history. In that case, the AS must not treat a successful login as consenting to every scope.

Conversely, clicking **"Allow"** by the user cannot grant permissions they **do not own** or are not permitted by their organization/policy to delegate. The AS must constrain permissions by **user, client, resource, and policy**; the Resource Server must continue evaluating permissions when access actually occurs.

**An easy-to-remember model:**

~~~text
Authentication      = verifying identity
Consent             = decision to approve requested permissions
Authorization grant = basis/authorization accepted by the AS to issue tokens
Access token        = credential to access an API within the granted scope
Resource policy     = decision on whether to allow an operation on a specific resource
~~~

Not every OAuth flow displays a consent screen; this will be clearly distinguished in a later section.

## 2. Where Does Consent Sit Among the Four OAuth 2.0 Roles?

OAuth 2.0 defines **Resource Owner**, **Client**, **Authorization Server**, and **Resource Server**.

| Role | Relation to Consent |
|---|---|
| **Resource Owner** | Subject with authority to grant access to a resource; usually the user, though it can be an organization/another principal depending on the model |
| **Client** | Application requesting access to resources with a set of permissions; it does not decide on its own that it has been approved |
| **Authorization Server** | Authenticates, determines authorization conditions, collects or applies authorization decisions per policy, and issues tokens |
| **Resource Server** | Accepts appropriate access tokens, validates them, and evaluates permissions for the request/resource |

Example:

~~~text
User:               user-42
OAuth client:       sales-report-app
Authorization AS:   https://auth.example.org
Resource Server:    orders-api
Requested scope:    orders:read
Requested resource: Orders API
~~~

The **sales-report-app** application wants to read orders. The AS checks whether the client is validly registered, who the authenticated user is, which permissions can be delegated, and whether fresh consent is needed or a prior grant remains valid. If approved and compliant with policy, the AS may issue an authorization code, and subsequently issue an access token when the code is validly exchanged.

A Resource Server receiving an access token **does not need to receive the consent screen itself**, but must have sufficient trusted information from the token/AS to verify the audience, scope, and subject under the contract.

## 3. Consent Is a Decision, Not a Token or Scope

An OAuth request may carry:

~~~text
client_id = sales-report-app
scope     = orders:read
resource  = https://api.example.org/orders
~~~

These values represent **what the client wants**, not what has been granted.

Distinguish the layers:

1. **Requested scope:** the permissions the client requests.
2. **Eligible scope:** the maximum permissions the AS/policy permits the client and principal to be granted.
3. **Approved/consented scope:** the scope approved by the authorized principal when consent is required.
4. **Granted scope:** the permissions the AS actually accepts in the grant/token response.
5. **Effective permissions:** the operations the Resource Server ultimately allows on a specific resource.

Example:

| Case | Sound Outcome |
|---|---|
| Client requests **orders:read**, user has permission to read orders and approves | The AS may grant **orders:read**, subject to remaining conditions |
| Client requests **orders:write** but user only has view permission | Consent cannot create write permission; AS/RS must deny or withhold that permission |
| User approves **orders:read**, client covertly requests **payments:charge** at token endpoint | The AS must not issue scopes exceeding the approved grant |
| Token has scope **orders:read** but accesses an order belonging to another tenant | The RS must deny if the user/client lacks permission for that order |

**Scope describes relatively coarse-grained permissions, whereas consent is a decision about requested permissions in a specific context.** The two are related but not synonymous. A token containing a `scope` claim does not prove that a consent screen was displayed properly in the UI; the AS must manage the decision process appropriately.

## 4. Authorization Code + PKCE Flow with Consent

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as sales-report-app
    participant A as Authorization Server
    participant T as Token endpoint
    participant R as Orders API
    U->>C: Choose to connect account
    C->>C: Generate state, code_verifier, and S256 challenge
    C->>A: Authorization request: client, scope, resource, redirect, PKCE
    A->>U: Authenticate user if needed
    A->>A: Verify client and policy permit authorization
    A->>U: Display consent: who asks, what permissions, where used
    alt Valid approval
        U->>A: Approve
        A->>A: Record appropriate grant/consent
        A-->>C: Redirect code + state
        C->>T: Exchange code + PKCE verifier + client proof
        T->>T: Verify code, redirect, client, grant, PKCE, TTL
        T-->>C: Access token and other tokens if granted
        C->>R: Bearer access token
        R->>R: Verify issuer, audience, scope, resource policy
        R-->>C: Permitted result
    else Denied
        U->>A: Deny
        A-->>C: Authorization error, e.g. access_denied
        Note over C,R: Do not issue access token for denied permissions
    end
~~~

In practice, the AS might not prompt for consent again if there is a **valid recorded grant**, an authorized organizational policy permits it, or the flow does not use screen-based consent. **Do not interpret the diagram as meaning OAuth requires an Approve button on every call.**

### Two Critical Boundaries

**Boundary 1 — Authorization endpoint:** checks **client, registered redirect URI, state/flow, scope/resource, and authorization decision**. The AS only sends the code to a trusted redirect URI.

**Boundary 2 — Token endpoint:** the client brings the code to the AS, and the AS checks **single-use code, matching client, redirect URI and PKCE**, grant status, and policy before issuing tokens. **Clicking Approve does not allow bypassing PKCE or confidential client authentication.**

Afterwards, the **Resource Server** remains a third boundary that verifies tokens and authorizes every request.

## 5. What Questions Must a Meaningful Consent Screen Answer?

Users need to understand **who is requesting what permissions, on which data, and what happens if they allow it**.

An illustrative screen:

~~~text
ALLOW APPLICATION TO CONNECT?

Application: Sales Report (identified from registered client)
Account: user-42@example.org
Data system: Orders API

Application requests:
  ✓ View order list and details

Application is NOT requesting:
  - Edit or delete orders
  - Process payments

You can review and revoke connections in Connected Applications.

[Deny]                       [Allow]
~~~

This example **does not impose a single standard UI template**. Real requirements depend on data sensitivity, the AS UI, the client, and organizational policy.

### Information That Should Be Included

| Information | Why It Matters |
|---|---|
| **Application/client name and identity** | Users must know which party receives permissions; display names must come from trusted registration |
| **Account in use** | Prevents approving on the wrong account or tenant |
| **Requested permissions, explained clearly** | Scopes like `orders:read` should be described in user-friendly actions |
| **Resource/data the permissions apply to** | Prevents interpreting "view orders" as access to every app/API |
| **Scope of impact/persistence conditions** | E.g., whether the connection can be reused, tokens refreshed, or where to revoke |
| **Clear Deny action** | Users can decline permissions without deceptive UI tricks |
| **How to manage or revoke later** | Consent is not an immutable decision |

Do not use a **self-declared application name in query parameters** to create an illusion of trust. The AS needs to retrieve the client's name and status from a **verified client registration**; for third-party apps, publisher/verification details can be added where supported.

## 6. Who May Grant Consent and When Is Re-Prompting Unnecessary?

OAuth 2.0 speaks of the **Resource Owner** and authorization grants; in many applications, the resource owner is the user. However, there are cases where an **organization, administrator, or system policy** has the authority to make authorization decisions rather than having every user click a button.

| Scenario | Where Can the Authorization Decision Come From? | Notes |
|---|---|---|
| Third-party app reading a user's personal data | Authorized user and AS policy | Requires intelligible disclosure and bounded scopes |
| Internal app pre-approved by the organization | Pre-existing organizational policy/grant | Do not assume every internal app may read all data |
| Enterprise allowing admins to approve a set of permissions | Admin with proper approval authority under org model | Admin consent does not implicitly grant cross-org/cross-tenant access |
| Client Credentials grant for a service | Policy and permissions of the client/service itself | Typically **no end-user consent screen** |
| User previously approved the same client, scope, and resource | Grant still valid under policy | May be reused; must not silently escalate scopes or switch tenants |

**Consent UI is not a mandatory condition of every OAuth grant.** RFC 6749 leaves many approval interaction details implementation-defined; the core requirement is that the AS must have a **valid authorization basis** for the permissions it grants.

An AS may rely on an **existing grant** to avoid re-prompting if the new request falls within the exact approved scope and remains valid. However, if the client changes permissions, resources, tenants, or risk conditions, the AS must apply policy to decide whether **fresh consent** is required. Never treat "consented once" as permanent authorization for all future permissions.

### OAuth Consent Differs from Consent Under Personal Data Laws

**OAuth consent** in this lesson is a **delegated access authorization mechanism/decision** under protocol and policy. It **does not automatically equate** to valid consent under personal data protection laws, contracts, marketing rules, or other data processing purposes. A system must evaluate separate obligations in its legal context; do not assume having a `scope` and an Allow button satisfies all legal requirements.

## 7. Scope, Resource, Audience, and Least Privilege

Users cannot make meaningful decisions if an app asks for overly broad or vaguely worded permissions.

Suppose an AS manages three types of resources:

| Resource | Illustrative Token Audience | Grantable Scopes |
|---|---|---|
| **Orders API** | `orders-api` | `orders:read`, `orders:write` |
| **Payments API** | `payments-api` | `payments:read`, `payments:charge` |
| **Profile API** | `profile-api` | `profile:read` |

Suppose a client only needs to display an order chart. The appropriate permission is **orders:read**, not **orders:write + payments:charge**. Apply **least privilege** from three sides:

1. **Client** requests only the permissions needed for the feature.
2. **Authorization Server** grants only the permissions allowed by client/user/policy and consent.
3. **Resource Server** enforces only the specific permissions belonging to the token and resource policy.

**Audience is not scope.** An access token with scope `orders:read` but **`aud=payments-api`** must not be accepted at the Orders API. Likewise, having the right audience does not authorize every action if the required scope or object-level permission is missing.

When an AS supports **OAuth 2.0 Resource Indicators (RFC 8707)**, a client can request a specific resource via the `resource` parameter. The AS decides which resources are permitted and how to issue the audience; **do not assume `aud` is always the verbatim `resource` parameter**. Any new resource request must be evaluated against grant/policy rather than implicitly expanding permissions.

### Consent Does Not Turn Forbidden Rights into Valid Rights

For example, a user only has permission to read orders in tenant A. Even if the user approves an app to view orders, the Orders API must still deny access to orders belonging to tenant B. Organizational policies, object permissions, and account status can change after consent is recorded.

## 8. Consent in OIDC: Login Differs from API Access Authorization

**OpenID Connect (OIDC)** adds an identity authentication layer on top of OAuth 2.0. A client can request the `openid` scope and receive an **ID token** to verify a login session. This differs from consenting to an app accessing resource APIs.

| Data/Concept | Purpose |
|---|---|
| **OIDC ID token** | Client verifies authentication outcome by issuer, client audience, expiration, and flow conditions |
| **OAuth access token** | Client calls Resource Server with the right audience/scope |
| **Refresh token** | Requests a new access token at the token endpoint per grant/client policy |
| **Consent** | Decision to approve requested permissions/claims/resources under policy |
| **Login session** | User's authentication state at the AS or application |

### What Does `prompt=consent` Mean?

In OIDC, the **`prompt=consent`** parameter tells the OpenID Provider that the client **wants the consent UI displayed to the user**, even if prior consent exists, per profile rules. This **does not mean** the client may force the AS to grant additional permissions or bypass any policy.

An illustrative OIDC authorization request:

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<random-state>&code_challenge=<S256-challenge>&code_challenge_method=S256&prompt=consent HTTP/1.1
Host: auth.example.org
~~~

This is an illustrative request with PKCE parameters. Values are **URL-encoded** and only used with a trusted registered issuer/redirect URI. The AS must verify the client, scope, prompt, and actual policy; `prompt=consent` does not authenticate the user by itself.

### `offline_access` Does Not Equal an Unlimited Refresh Token

In OIDC, the **`offline_access`** scope is a request related to access when the user is not directly present; the OpenID Provider applies flow, consent, and policy conditions before granting permission. **Requesting `offline_access` does not guarantee a refresh token**, and any refresh token issued remains subject to expiration, rotation, client binding, revocation, or sender-constraining depending on architecture.

**Do not use an ID token in place of an access token** when calling APIs; **do not use a refresh token to call a Resource Server**. Consent may lead to a granted authorization, yet which tokens are issued still depends on the flow type and AS policy.

## 9. How Are Grants Recorded?

In a system where consent persists beyond a single HTTP request, the AS can store an **authorization grant/consent record** to decide whether a new request falls within the previously approved scope.

Example logical data model:

~~~json
{
  "grant_ref": "grant-example-017",
  "issuer": "https://auth.example.org",
  "client_id": "sales-report-app",
  "subject_ref": "user-42",
  "tenant_ref": "tenant-A",
  "resource": "orders-api",
  "approved_scopes": ["orders:read"],
  "decision": "APPROVED",
  "approved_at": "2026-11-23T09:00:00Z",
  "expires_at": "2026-12-23T09:00:00Z",
  "revoked_at": null,
  "consent_policy_version": "policy-v3",
  "decision_source": "resource_owner"
}
~~~

This is an **internal example**, not an OAuth response or mandatory standard schema. Timestamps are illustrative only. A grant may have different expiration rules, other fields, or be managed without JSON storage.

**Key design attributes:**

- **Client identity:** which client is allowed to benefit from the decision; do not transfer consent to another client.
- **Subject/resource owner:** which principal approved, within the exact account/tenant.
- **Scope/resource:** exactly which permissions and resources are allowed; avoid a single `consented=true` flag for all APIs.
- **Decision source:** user, admin, or authorized policy, accurately recorded with context.
- **Time and status:** when it was granted, and whether it has expired or been revoked.
- **Policy version:** helps evaluate whether a prior decision remains valid when rules change.
- **Auditability:** record sufficient metadata for investigation without creating copies of access/refresh tokens.

**A grant record is not a bearer credential.** A client must not use `grant_ref` as a token to call an API. If a system uses an **approval reference** in an asynchronous flow, the receiver must verify that the record belongs to the client, subject, scope, resource, tenant, and current state.

## 10. A Decision Must Be Bound to the Exact OAuth Transaction

A consent request can be attacked through **session mix-up**: displaying permissions for transaction A while recording approval for transaction B, or transferring the result to another client.

Necessary binding at the AS:

~~~text
authorization_transaction:
  transaction_id  -> tx-401
  client_id       -> sales-report-app
  redirect_uri    -> https://app.example.org/oauth/callback
  subject_ref     -> user-42 (after authentication)
  tenant_ref      -> tenant-A
  requested_scope -> orders:read
  requested_aud   -> orders-api
  pkce_challenge  -> <S256 challenge>
  current_state   -> WAITING_FOR_DECISION
~~~

When the user clicks Approve, the AS must **approve the exact transaction that was displayed and verified**, without allowing the browser to arbitrarily modify `client_id`, `scope`, or `resource` via hidden inputs and have the AS record new permissions.

### Secure Approval Flow

~~~mermaid
flowchart TD
    A["AS receives authorization request"] --> B{"Valid client, redirect, flow?"}
    B -->|No| X["Reject, do not redirect to untrusted URI"]
    B -->|Yes| C["Authenticate/select account per policy"]
    C --> D["Compute max grantable scope/resource"]
    D --> E{"Existing grant still valid or consent needed?"}
    E -->|Can use valid grant| J["Record permitted rights per grant"]
    E -->|New decision needed| F["Display client, account, scope, resource"]
    F --> G{"Approve or Deny?"}
    G -->|Deny| Y["access_denied; do not issue new grant"]
    G -->|Approve| H{"Session, transaction, and policy still valid?"}
    H -->|No| X
    H -->|Yes| I["Atomically commit decision/grant"]
    I --> J
    J --> K["Issue code with PKCE/client/redirect binding"]
    K --> L["Token endpoint verifies code/grant then issues token"]
~~~

States are illustrative; real implementations may order policy checks and interactions differently per flow. However, **clicking Approve must not produce permissions exceeding eligible scope**, nor apply to an expired or modified transaction.

### Defending Against CSRF, Clickjacking, and Double Submit

- Protect sessions and enforce **anti-CSRF** on consent actions using AS mechanisms; do not treat the OAuth client's `state` as sufficient for every AS form.
- Configure **Content Security Policy** and anti-clickjacking measures on the consent page, especially for sensitive permissions.
- Do not let the browser modify critical permissions/identifiers without the AS reconciling against the trusted transaction.
- If two tabs act on the same transaction simultaneously, record only **one consistent outcome**; do not create conflicting grants or issue multiple token branches violating policy.
- Prevent approval replay: a decision for a completed transaction must not apply to a new transaction.

## 11. A Deny Decision Must Be Respected End-to-End

**Deny** is a valid outcome of a consent process; it is not an error that the client should covertly retry to bypass the user's decision.

When the Resource Owner denies a valid authorization request, the Authorization Server may return an **`access_denied`** error to the **verified redirect URI**, per authorization endpoint rules:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.org/oauth/callback?error=access_denied&state=<original-state>
~~~

This is an example; not every flow redirects with this exact URL/structure. **If client_id or redirect URI is invalid, the AS must not redirect to an untrusted URI**, even to return an error.

The client should:

1. Distinguish **user denied** from network or token endpoint errors.
2. Not display a "login failed" message if the user actually authenticated but declined permissions.
3. Not silently switch flows to broader scopes or retry repeatedly in the background.
4. Allow continuing the experience without those permissions when possible.
5. Re-initiate a consent request only upon an **explicit new action** by the user or a valid policy trigger.

The AS must ensure a Deny decision **issues no new authorization code exchangeable for the denied permissions** and **issues no access token** for that request. If an older grant already exists, how Deny affects the prior grant must be **explicitly specified**: denying a new authorization request **does not necessarily revoke all previously issued access tokens**.

## 12. What Happens When Consent Changes, Expires, or Is Revoked?

Consent should not be treated as a permanent flag. Depending on policy, a user or admin may:

- **Revoke connection** with a client.
- **Reduce permissions** from `orders:read orders:write` down to `orders:read`.
- **Stop allowing offline access** or invalidate refresh tokens.
- **Change the tenant/account** the app may access.
- **Expire a grant** based on time or policy.
- **Have underlying permissions revoked** due to account/role/membership changes.

Changes need to propagate across layers:

| Layer | Upon Revocation/Permission Reduction |
|---|---|
| **Grant/consent record at AS** | Mark revoked/expired, update permitted rights |
| **Authorization endpoint** | Do not automatically re-issue revoked permissions from the old grant |
| **Token endpoint** | Reject refresh or issue only still-permitted rights per policy |
| **Refresh token** | May require revoking the token or token family to prevent further access token requests |
| **Active unexpired access tokens** | Requires an early revocation policy or accepting the remaining validity window |
| **Resource Server** | Check token and current permissions; do not allow simply because the consent record was once APPROVED |

**Revoking consent does not immediately invalidate all previously issued JWT access tokens.** A Resource Server that only checks signature and `exp` may still accept an access token until expiration unless there is a denylist/token epoch/status check or equivalent mechanism.

With **opaque access tokens**, introspection can reflect the invalidated status, though **introspection caching** can introduce delay. With **refresh token rotation**, the AS must also handle old tokens and detect reuse per policy.

### Distinguishing Revoke from Logout

**Logging out** of an application or AS session and **revoking OAuth access permissions** are two distinct operations. Logging out in a browser does not guarantee a third-party app loses all stored access/refresh tokens. If a user wants to stop granting access, an appropriate **disconnect/revoke grant/token** mechanism is needed; token revocation under **RFC 7009** is an OAuth-layer tool, not the definition of consent itself.

## 13. Consent Cannot Replace Resource Server Authorization

A user may approve **sales-report-app** to read orders, but that **does not prove** the app may read every order in the system.

Example:

~~~text
Access token issued by AS:
  iss        = https://auth.example.org
  sub        = user-42
  client_id  = sales-report-app
  aud        = orders-api
  scope      = orders:read

Request:
  GET /tenants/tenant-B/orders/order-99

Reality:
  user-42 only has permission to read orders for tenant-A
~~~

**The Resource Server must deny** if the request accesses outside the permitted tenant or object permissions, even with a valid JWT signature and `scope=orders:read`.

~~~text
authorizeReadOrder(request):
    token = requireBearerAccessToken(request)
    principal = trustedAccessTokenValidator.validate(
        token,
        issuer = configuredIssuer,
        audience = "orders-api",
        tokenKind = "access_token"
    )
    if principal invalid:
        return 401

    if not principal.hasScope("orders:read"):
        return 403

    order = orderRepository.findInVerifiedTenant(request.orderId)
    if order missing:
        return 404

    if not currentPolicy.canRead(principal, order):
        return 403

    return 200, allowedOrderFields(order)
~~~

This pseudocode illustrates responsibilities and **is not a production-ready validator**. JWT access tokens need signature, issuer, audience, time claims, and profile checks; opaque tokens need verification via introspection/trusted state source. Resource permission checks must execute after identifying a trusted principal.

**A self-asserted `consent=true` claim inside an unverified token has no trust value.** Even when signed, claims only carry meaning under the AS–RS contract and do not replace checking current policy.

## 14. Consent Phishing: When Users Are Tricked into Granting Access to Untrusted Apps

An attack that does not require stealing passwords is **OAuth consent phishing**:

1. The attacker creates or controls an OAuth client with a misleading name/icon.
2. They send the victim a link to "view document", "sync data", or "verify security".
3. The victim is taken to the **real Authorization Server** and logs in.
4. The consent page requests high-value scopes, such as data read access.
5. If the victim approves, the AS may issue tokens to **the attacker's client** within the granted scope.

~~~mermaid
sequenceDiagram
    participant X as Attacker-controlled Client
    actor U as User
    participant AS as Real Authorization Server
    participant API as Resource Server
    X-->>U: Phishing link to connect app
    U->>AS: Log in at real AS
    AS->>U: Consent for attacker client, requested scopes
    U->>AS: Approves due to deception
    AS-->>X: Authorization code via attacker client's valid redirect
    X->>AS: Exchange code per grant/client binding
    AS-->>X: Access token if grant is valid
    X->>API: Call API with issued token
~~~

**A real login page and valid token signature do not by themselves prove an authorization decision was wise.** The AS can issue protocol-compliant tokens to an untrusted client that the user was just tricked into approving.

### Mitigating Consent Phishing Risk

- **Verify publishers/clients** where possible; do not let self-declared app names create an impression of certification.
- **Least privilege:** restrict sensitive scopes, especially write/delete or long-lived access.
- **Clear consent screen:** who asks, data types, scope, account, and how to revoke.
- **Admin/client governance:** for enterprise tenants, manage allowed apps, sensitive scopes, and admin approval policies.
- **Step-up/risk-based controls:** increase scrutiny for high-impact permissions, though do not treat MFA as proof the user understood the scopes.
- **Monitoring:** detect unusual approval spikes, new clients requesting broad scopes, and anomalous grant/token usage.
- **User awareness:** do not approve apps from unexpected links; inspect the exact app name and permissions, not just the login domain.

In the **Device Authorization Grant**, attackers can also trick victims into entering an **attacker-initiated device's `user_code`** on the real AS page. The general rule remains: **only approve transactions you actively initiated, for the expected client and permissions**.

## 15. Other Threats: CSRF, Clickjacking, Scope Tampering, and Mix-Up

| Attack / Flaw | How It Occurs | Control |
|---|---|---|
| **Consent CSRF** | Browser is tricked into submitting Approve for an unwanted transaction | CSRF protection and session/transaction binding at the AS |
| **Clickjacking** | Consent page is framed/overlaid causing accidental clicks | CSP `frame-ancestors` and policy-driven UI protections |
| **Scope tampering** | Browser alters a hidden input from read to write | AS reconciles against server-side transaction, distrusting form body |
| **Client impersonation in UI** | Client declares misleading name/logo | Display trusted registration metadata, verify publishers where needed |
| **Authorization response injection** | Client accepts a callback not belonging to its session | `state`, PKCE, issuer/AS binding, exact redirect URI |
| **AS mix-up** | Code is sent to a different issuer's token endpoint | Client binds issuer per flow and validates per profile |
| **Overbroad consent** | App requests many unnecessary scopes | Scope review, least privilege, clear per-group consent |
| **Silent permission expansion** | App uses an old grant to request new resources | AS compares approved scope/resource, requires fresh authorization when needed |
| **Replayed approval** | One Approve action affects two transactions | Atomic state transition, one-time transaction |
| **Stale membership** | Permissions were revoked yet JWT still holds old claims | RS checks current policy or uses revocation/epoch mechanism |

**No single layer suffices to replace the others.** For example, PKCE helps prevent authorization code interception but does not explain to the user why an app asks for `payments:charge`; consent UI helps the user decide but does not protect the Resource Server if the audience is wrong.

## 16. Incremental Authorization: Requesting More Permissions Only When Truly Needed

An application should start with minimal permissions and only request more when the user actively uses a feature requiring those permissions.

Example:

| Moment | Actual Need | Reasonable Permission |
|---|---|---|
| Initial link | View order list | `orders:read` |
| When user wants to update order status | Edit orders per user permissions | Request additional `orders:write` if allowed |
| When user wants to make a payment | Separate payment task | Appropriate grant/permission for Payments API, risk check, and confirmation |

**Incremental authorization** is a model for minimizing early granted scope; how an AS supports additional scope requests and interprets consent varies across providers. Do not assume every AS automatically merges a new grant into an old grant, or automatically issues the union of all previously requested scopes.

For complex structured permissions (e.g., viewing transactions only in a specific account), **OAuth 2.0 Rich Authorization Requests (RFC 9396)** defines how to carry `authorization_details` in supporting systems. However, **`authorization_details` does not generate permissions on its own**: the AS still checks policy/approval, and the API still enforces the granted constraints.

### Avoid Dark Patterns in Consent

A UI with a huge "Agree" button and a nearly invisible "Disagree" option can push users into unintended grants. Beyond protocol requirements, decision quality depends on interface design:

- Use plain language, clearly separating read and write permissions.
- Do not bundle unrelated permissions into one vague choice when narrow scoping is possible.
- Do not label consent as "mandatory security verification" when actually requesting new access permissions.
- Do not redirect to a broader permission screen right after the user denies.
- Provide a path to review/revoke connected apps.

## 17. Multi-Tenant and Admin Consent: Decisions Must Match the Exact Scope

A user may belong to **tenant-A** and **tenant-B**, yet hold admin rights only in tenant-A. When they approve an app for the organization:

~~~text
subject:      user-42
client:       sales-report-app
tenant:       tenant-A
approved:     orders:read
decision:     tenant-admin-consent
~~~

This decision must not be inferred to apply to tenant-B. Every grant/consent record must be bound to **tenant, authorized principal, permissions, and resource** per policy.

**Admin consent is not unconditional access to all resources.** For example, an organization may approve an app to call the Orders API, but the Resource Server still checks client/service principal, tenant boundaries, user delegation (if required), and data limits.

Minimum checks:

1. Does the person clicking Approve hold the **appropriate role to approve on behalf of the organization**?
2. Do those permissions belong to the **exact tenant** and stay within organizational policy?
3. Is the app registered/approved for the requested **scopes and resources**?
4. If the app acts on behalf of an end user, is **admin approval** sufficient under policy or must each request still verify the user's permissions?
5. When the admin loses privileges or the app is banned, are grants/tokens re-evaluated/revoked appropriately?

Do not mix **user delegation** and **application permission**. Client Credentials grants typically represent **service/client permissions**, not an end user. Application-level permissions may require administrative authorization workflows rather than an ordinary user's consent.

## 18. Implementation Example: State Machine and Policy Evaluation

An AS can represent an authorization transaction as follows:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: Client initiates
    REQUESTED --> WAITING_FOR_USER: AS checks client/policy
    REQUESTED --> REJECTED: Invalid request
    WAITING_FOR_USER --> APPROVED: Valid approval decision
    WAITING_FOR_USER --> DENIED: Denied
    WAITING_FOR_USER --> EXPIRED: Transaction timed out
    APPROVED --> CODE_ISSUED: Issue code bound to grant/PKCE
    CODE_ISSUED --> TOKEN_ISSUED: Valid single-use code exchange
    CODE_ISSUED --> EXPIRED: Code expired
    DENIED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    TOKEN_ISSUED --> [*]
~~~

This is a **conceptual model**, not a mandatory OAuth 2.0 state set. A grant may continue to exist after the code is consumed, and access/refresh tokens have separate lifecycles.

### Pseudocode at the Authorization Server

~~~text
handleConsentDecision(httpRequest, authenticatedSession):
    requireAsSessionAndCsrfProtection(httpRequest, authenticatedSession)
    tx = trustedTransactionStore.lock(httpRequest.transactionId)

    if tx missing or tx.expired or tx.alreadyCompleted:
        rejectWithoutGrant()

    if tx.subject != authenticatedSession.subject:
        rejectWithoutGrant()

    client = trustedClientRegistry.get(tx.clientId)
    require client.active and registeredRedirectMatches(tx.redirectUri)

    eligible = policyEngine.computeMaxAuthorizedScopeAndResource(
        subject = authenticatedSession.subject,
        tenant = tx.tenant,
        client = client,
        resource = tx.requestedResource
    )

    requireDecisionWasShownForSameTransaction(tx, authenticatedSession)
    if httpRequest.decision == DENY:
        tx.atomicallyCompleteAsDenied()
        return authorizationError("access_denied", verifiedRedirectOnly)

    require httpRequest.decision == APPROVE
    approved = intersect(tx.displayedScopes, eligible)
    require approved not empty when policy requires an allowed grant
    grant = tx.atomicallyRecordApproval(
        subject, client.id, tx.tenant, tx.resource, approved
    )
    return issueAuthorizationCodeBoundTo(
        grant, client.id, tx.redirectUri, tx.pkceChallenge
    )
~~~

**Design pseudocode**, not a complete OAuth library. In a real system, you must properly verify the **authorization request**, CSRF, session binding, single-use code, PKCE, redirect URI, issuer, persistence, concurrency, and error semantics. You cannot simply let a client send `approved=true` and sign a token.

### Atomicity When the User Clicks Twice

If **Approve** and **Deny** are submitted for the same transaction from two different tabs nearly simultaneously, the AS needs a **consistent state transition**, issuing no token from one branch after the other has completed. If the transaction is undergoing scope/resource changes, a new decision or rejection must be required rather than applying old approval to new data.

## 19. Consent and Audit: What to Log and What Not to Log?

To resolve disputes like "I never granted permission to this app", the AS may need controlled auditing:

~~~json
{
  "event": "oauth_consent_decision",
  "request_id": "req-example-519",
  "grant_ref": "grant-example-017",
  "client_id": "sales-report-app",
  "subject_ref": "user-42",
  "tenant_ref": "tenant-A",
  "requested_scope_set": "orders-read",
  "decision": "APPROVED",
  "policy_version": "policy-v3",
  "decision_source": "resource_owner"
}
~~~

Values are illustrative only. **`subject_ref`, `tenant_ref`, and `grant_ref`** are data capable of linking activity to a user; store them according to purpose, access control, retention, and privacy requirements. The `requested_scope_set` field can be an AS-controlled **normalized label** to avoid putting arbitrary raw input or high-cardinality data into metrics.

**Do not log**:

~~~text
Authorization: Bearer <access-token>
refresh_token=<refresh-token>
id_token=<id-token>
authorization_code=<code>
code_verifier=<pkce-verifier>
client_secret=<secret>
raw-consent-page-with-session-cookies
~~~

Error codes, request IDs, and trusted grant references are usually sufficient for tracing. With **JWT access tokens**, JWS payloads are readable even when signatures are valid; do not store entire tokens or unnecessary claims. **Refresh tokens can maintain access longer than access tokens** and must be kept out of analytics, APM, or logs.

Do not collect all data "just for future auditing"; define required fields, who may view them, and when they are deleted. Storing a consent record to prove a decision **does not mean copies of access tokens should be stored alongside the record**.

## 20. Three End-to-End Scenarios

### Scenario A — Allowing a Reporting App to Read

User-42 chooses to connect Sales Report to the Orders API.

1. Client requests `orders:read` via Authorization Code + PKCE.
2. AS validates client, redirect URI, and max permissions; displays information to the user.
3. User approves read permission, not edit permission.
4. AS records the appropriate grant and issues a code.
5. Client exchanges the code at the token endpoint, receiving an access token for **orders-api**.
6. Orders API verifies the token and permissions for each order.

**Key takeaway:** consent determines the grantable scope; it does not make the app the owner of every order.

### Scenario B — Denying Overbroad Permissions

The app unexpectedly requests `orders:read payments:charge`. The user only wants to view reports, so they click Deny.

- The AS does not issue a token for the denied request.
- The client displays "Not connected" instead of covertly re-requesting permissions.
- If the client wants to offer read-only functionality, it may initiate **a new request with narrow scope** upon explicit user action.
- If an old grant exists, whether that grant remains valid follows separate **revocation/permission-change procedures**; denying a new request does not automatically erase all prior tokens.

### Scenario C — User Revokes Consent

A month later, user-42 visits **Connected Applications** and revokes Sales Report.

- The AS marks the grant revoked, blocking related refresh tokens or new token issuance per policy.
- The application is denied when requesting subsequent tokens.
- Unexpired access tokens must be handled according to revocation design: JWTs may remain accepted until `exp` if the RS lacks additional status checks.
- If the app already downloaded and stored data externally, **revoking OAuth tokens does not automatically delete copied data**; that is a separate data governance issue.

## 21. Test Matrix: Consent Is an Authorization Decision

| ID | Case | Expected Result |
|---|---|---|
| **S01** | Valid client, authorized user, approves minimal scope | AS issues grant/code/token within scope if other conditions pass |
| **S02** | User already has valid grant for same client/scope/resource | AS reuses only within policy limits; does not escalate permissions |
| **S03** | User denies a valid request | Returns `access_denied` per flow, grants no permissions for that request |
| **S04** | User views list of authorized apps and revokes | AS updates grant/token state per policy |
| **F01** | User unauthenticated when request requires authentication | Does not auto-grant permissions |
| **F02** | Browser sends `approved=true` without a valid AS consent transaction | Rejects |
| **F03** | User clicks Approve on an expired transaction | Rejects, issues no code/token |
| **F04** | User A's consent applied to user B's session | Rejects |
| **F05** | Tenant-A consent applied to tenant-B | Rejects |
| **F06** | Client A attempts to use client B's grant/consent | Rejects |
| **F07** | Client requests scope outside user permissions or policy | Does not issue over-privileged scope |
| **F08** | User approves `orders:read`, client exchanges code requesting `orders:write` | Does not issue extra permissions |
| **F09** | Client requests unconsented/disallowed resource/audience | Rejects or requires new flow per policy |
| **F10** | Authorization request has unregistered redirect URI | Does not redirect code/error to untrusted URI |
| **F11** | Wrong code/PKCE verifier after successful consent | Token endpoint rejects |
| **F12** | Used authorization code is replayed | Rejects; issues no additional token |
| **F13** | User selects Deny yet client still receives access token from that request | Test must catch critical failure |
| **F14** | Consent form targeted by CSRF or clickjacking | CSRF/frame restrictions must block tampering |
| **F15** | Hidden scope input modified on consent page | AS uses server-side transaction/policy, does not issue tampered permission |
| **F16** | Simultaneous Approve and Deny on same transaction | One consistent decision, no conflicting grants |
| **F17** | User's tenant/role permissions removed before token issuance or API access | AS/RS enforces current policy as required |
| **F18** | Access token has right scope yet accesses another user's order | Resource Server denies |
| **F19** | Token with `aud=orders-api` sent to Payments API | Resource Server rejects wrong audience |
| **F20** | Client uses OIDC ID token as access token | Resource Server rejects wrong token type |
| **F21** | Client uses refresh token as Bearer at API | Resource Server rejects wrong token type |
| **F22** | Refresh token used after grant is revoked | Authorization Server rejects per revocation policy |
| **F23** | Old JWT access token after consent revocation | RS behaves per revocation/TTL policy, without assuming instant invalidation |
| **F24** | Unknown app requests broad scopes and user opens consent page | Displays accurate client name, permissions/account/resource, allows Deny |
| **F25** | OIDC `prompt=consent` or `offline_access` requested | Applies OIDC/policy rules, does not auto-issue unlimited refresh tokens |
| **F26** | Gateway/AS/APM debug enabled during consent flow | Does not log access/refresh tokens, codes, verifiers, or session cookies |
| **F27** | Policy version or client registration changes after old consent | Re-evaluates grant per rules, does not auto-expand permissions |

**Evaluate outcomes beyond HTTP 200/400.** For a negative test, verify that **the authorization grant was not expanded, no new valid token was issued, and the Resource Server performed no forbidden action**. An error HTTP response can still mask an unauthorized grant/token write side effect if the transaction is not designed consistently.

### Testing a Deny Decision

~~~text
Given:
  client = sales-report-app
  user = user-42, authenticated
  requested scope = orders:read
  authorization transaction unexpired

When:
  user clicks Deny

Then:
  AS records denial outcome for exact transaction
  authorization response has error=access_denied if redirect is valid
  no new authorization code/token for denied request
  no refresh token stored for denied request
  audit safely records decision without raw session/token
~~~

## 22. Pre-Deployment Checklist for Consent Screens

1. **Separation of concerns:** Are user authentication, consent, grant, token issuance, and API authorization separated?
2. **Authority:** Is the deciding person or mechanism actually authorized to consent for that client/resource/tenant?
3. **Trusted client:** Do the name, publisher, client_id, and redirect URI come from trusted registration, not arbitrary query params?
4. **Clear disclosure:** Does the user know the exact app, account, resource, scopes/permissions, and key risks requested?
5. **Denial:** Is there a clear Deny button, free of dark patterns or silent retries after denial?
6. **Least privilege:** Does the client request minimal permissions, the AS enforce limits, and issued tokens carry proper scope/audience?
7. **Consent reuse:** Are prior grants reused only within approved bounds, still valid, and policy-compliant?
8. **Scope expansion:** When a client requests new permissions/resources, is a fresh decision required per policy rather than silent expansion?
9. **Session binding:** Are Approve/Deny bound to the exact user/account/tenant and authorization transaction?
10. **CSRF/clickjacking:** Does the consent form have CSRF protection, CSP/frame restrictions, and double-submit protection?
11. **OAuth flow:** Does Authorization Code + PKCE have exact redirect matching, state, issuer binding, and single-use codes?
12. **OIDC:** Are ID tokens, `prompt=consent`, `offline_access`, and API access tokens properly distinguished?
13. **Token issuance:** Does the token endpoint verify grant/client/PKCE, scope/resource, and refresh policy before issuing?
14. **RS authorization:** Does the API verify issuer, audience, token type, expiration, scope, and current resource permissions?
15. **Revocation:** Is there a way to disconnect/revoke grants, refresh tokens, and handle active access tokens?
16. **Multi-tenant:** Does user/admin consent apply only within the authorized tenant and permissions?
17. **Anti-phishing:** Is there clear client identification, warnings for unknown apps and sensitive permissions, and anomalous consent monitoring?
18. **Audit:** Are decisions, clients, scopes/resources, subjects/tenants, versions, and timestamps logged with privacy protections?
19. **Secret hygiene:** Are authorization codes, PKCE verifiers, access/refresh/ID tokens, session cookies, and raw JWTs excluded from logs?
20. **Negative tests:** Have Deny, CSRF, replay, stale grants, wrong tenant/audience, scope escalation, revoked consent, and token leaks been tested?

## 23. Self-Assessment Questions

**1. Is OAuth consent the same as logging in?** No. Authentication verifies identity; consent expresses a contextual authorization decision when required by flow/policy.

**2. If a user clicks Allow, can the app read every resource?** No. Permissions remain constrained by user, client, scope, audience, tenant, and Resource Server policy.

**3. Does OAuth 2.0 require showing a consent screen on every token issuance?** No. The AS can apply existing grants, delegated policies, or flows without an end-user consent screen such as Client Credentials.

**4. Do requested scopes automatically become granted scopes?** No. The AS must verify maximum permissions and approval decisions; it can deny or limit them per contract.

**5. When a user clicks Deny, may the AS issue an access token for the denied permissions?** No. A denied request must not be granted those permissions; do not assume Deny revokes all prior tokens/grants.

**6. Does OAuth consent automatically satisfy all data-processing consent obligations under privacy laws?** No. Those are two separate domains requiring independent contextual assessment.

**7. Can an OIDC ID token be used to call a Resource Server after user consent?** No. ID tokens are for the client to verify login; APIs require access tokens with the right audience.

**8. Why can a login page on a real AS domain still be consent phishing?** Attackers can register their own client and trick users into granting permissions to that client on the genuine AS page.

**9. Does revoking consent immediately invalidate old JWT access tokens?** Not by default. Early revocation mechanisms or accepting the remaining lifetime per policy are required, while refresh tokens/grants are handled separately.

**10. Can an admin consent for tenant A grant permissions for tenant B?** No, unless the admin holds authority over tenant B. Decisions must bind to the exact tenant/client/scope/resource.

**11. Do `prompt=consent` or `offline_access` automatically allow a client to receive long-lived refresh tokens?** No. OIDC/AS still applies separate flows, consent, and issuance/revocation policies.

**12. Is receiving `access_denied` enough for a successful Deny test?** No. You must verify no unauthorized grant or new token was issued and no API side effects occurred.

**Takeaway:** **Consent is an authorization decision in a trusted context**, neither proof of login nor a token. The AS must combine **the proper authorized principal, client, scope, resource, tenant, grant status, and policy** before issuing credentials; users must understand which app they are granting what permissions to and have a path to **deny/revoke**. Once tokens are issued, the Resource Server still must verify **issuer, audience, expiration, scope, and permissions on specific resources**. Protecting consent means protecting **both the authorization decision and the enforcement that follows it**.
