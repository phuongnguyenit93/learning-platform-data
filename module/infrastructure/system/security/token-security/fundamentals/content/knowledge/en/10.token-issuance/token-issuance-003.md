# User Consent and Policy

## Learning Objectives

In the **Token issuance** chapter of the token security module, issuing a token is not merely generating a JWT string or writing an opaque token to a datastore. **The Authorization Server (AS) must determine what permissions the client is allowed to request, what permissions the subject holds, which resource is targeted, whether user approval is required, and how far organizational policy permits access.**

After this lesson, you will be able to:

1. Explain how **user consent** in OAuth 2.0/OIDC differs from **authentication**, **authorization policy**, and **API access permissions**.
2. Describe the factors that cause the AS to **allow, deny, narrow scopes, prompt for interaction, or require administrative approval** when issuing an access token.
3. Trace an **Authorization Code + PKCE** flow with a consent step, clearly knowing which party verifies scope, audience, client, tenant, and resource.
4. Design a consent screen with clear purpose and permission boundaries, avoiding over-privileged grants and **consent phishing** risks.
5. Understand **incremental consent**, remembered consent, offline access, refresh tokens, consent withdrawal, and the limitations of JWT revocation.
6. Propose test cases for **both approved and denied flows**, ensuring tokens are issued only for permissions genuinely permitted by policy.

## 1. What Is Consent, and What Is It Not?

In a user-facing OAuth flow, **consent** is the Resource Owner (typically the user) expressing approval for a **client** to access resources under specific scopes and conditions. For example, an order management app requests **read-only** access to the order list to display purchase history.

A consent prompt might read:

> "Do you allow **Shopping Reports** to view your orders at **Orders API**? The application cannot modify or cancel orders."

This approval **does not invent new permissions that the user does not already possess**. If the user can only read their own orders, clicking "Allow" cannot grant the app permission to read the entire organization's orders.

### Four Steps Frequently Conflated

| Activity | Question Answered | Example |
|---|---|---|
| **Authentication** | Which principal is logging in, and have they authenticated as required? | User logs in using an appropriate authentication mechanism. |
| **User consent** | Does the principal approve a client using the proposed access scopes? | Approving `orders:read` for the reporting app. |
| **Authorization Server policy** | Are the client, user, tenant, resource, grant, and scope **permitted** in the system? | AS prevents an unapproved app from requesting `payments:refund`. |
| **Resource Server authorization** | Is the principal allowed to perform **this action on this specific object**? | Orders API rejects reading an order belonging to another tenant. |

**Both consent and policy must be satisfied when applicable.** Consent does not replace policy; policy does not guarantee the user has consented when the flow requires prompting them.

**Note on legal terminology:** "OAuth user consent" is a technical delegation mechanism, **not automatically valid legal consent under data protection laws**. Requirements regarding data processing purposes, legal bases, consent withdrawal, and audit trails must be evaluated independently in the actual legal context.

## 2. Why Not Issue a Token Just Because the User Logged In?

Suppose `shop-web` and `untrusted-exporter` both send the user to the same AS, and the user logs in successfully. If the AS immediately issues an access token carrying `scope=orders:read payments:refund` simply because a login session exists, a malicious app could abuse the user's identity to request unauthorized privileges.

The AS must evaluate **multiple boundaries**:

1. **Client identity:** which client is registered? Do the redirect URI, client type, and client authentication method match the flow?
2. **Permitted grant/flow:** is the client allowed to use Authorization Code, Client Credentials, or the specific requested flow?
3. **User and tenant:** the user is authenticated; do they belong to the tenant and have permissions for the intended resource?
4. **Resource Server and audience:** where will the token be used? Does the AS allow the client to request tokens for that target?
5. **Requested scopes:** which privileges is the client registered/allowed to request, and which actually correspond to the resource?
6. **Consent or approval:** has the user or administrator approved the client for the required scopes, or does policy allow issuance without showing a prompt screen?
7. **Risk and conditions:** do sensitive operations require stronger authentication, approval, short lifetimes, or additional checks?

A sound framing is: **authentication tells the AS who is participating; policy and consent decide what privileges the AS may issue to the client**.

### Necessary Conditions, Not Additive Privileges

Suppose a client requests:

~~~text
requested_scopes = {orders:read, orders:write, payments:refund}
~~~

The system knows:

~~~text
client_allowed   = {orders:read, orders:write}
user_entitled    = {orders:read, orders:write}
tenant_policy    = {orders:read}
user_consented   = {orders:read}
resource_support = {orders:read, orders:write}
~~~

In this example, the **issuable scope** is only `orders:read`. This illustrates the intersection of permission sets; **in practice, policies also include dependency rules** such as tenant, transaction type, authentication recency, client assurance, and business conditions. The AS may reject the entire request rather than always automatically issuing a subset.

What matters is not the specific calculation, but that **issued scopes must stay within policy limits**, never expanding based on self-declared client input.

## 3. Who Decides Consent and Who Enforces Policy?

Components in OAuth 2.0:

- **Resource Owner:** the entity controlling the resource; typically the user in interactive flows.
- **Client:** the application seeking access, such as a third-party reporting app.
- **Authorization Server:** performs authentication/authorization per the appropriate flow, applies policy, records relevant decisions, and issues tokens.
- **Resource Server:** the API receiving the access token, verifying it, and enforcing permissions on operations/resources.
- **Tenant administrator or organization owner:** may approve apps/scopes at the organizational level when the system supports admin consent.

~~~mermaid
flowchart TD
    A["Client requests resource + scopes"] --> B{"Client, grant, and redirect valid?"}
    B -- No --> X["Deny request"]
    B -- Yes --> C{"User/tenant permitted?"}
    C -- No --> X
    C -- Yes --> D{"Scope and resource allowed by policy?"}
    D -- No --> X
    D -- Yes --> E{"New consent/approval required?"}
    E -- Yes --> F["Prompt the authorized decision-maker"]
    F --> G{"Permitted scopes approved?"}
    G -- No --> X
    G -- Yes --> H["Determine effective granted permissions"]
    E -- No --> H
    H --> I["Issue code/token with appropriate audience, scope, TTL"]
    I --> J["Resource Server still verifies token and data permissions"]
~~~

In real implementations, some steps are combined or occur at the token endpoint, depending on the grant and profile. Do not treat the diagram as a mandatory standard protocol for every vendor; it illustrates **the security decisions that must be controlled**.

### Consent Does Not Always Require a Screen

Not every OAuth transaction displays a prompt dialog to the user:

- The client was **previously approved by the user** for the same scopes and policy allows consent reuse.
- **Internal/first-party applications** may be permitted by the AS under governance policy.
- **Admin consent** or organizational policy may pre-approve certain permissions.
- **Client Credentials** typically grants permissions to an application/service, **with no direct end user** to prompt for consent on each token request.

Conversely, prior consent **does not** automatically authorize new scopes, another tenant, or a different client. The AS must apply designed rules to decide when to re-prompt.

## 4. How Does Authorization Code + PKCE with Consent Work?

Consider an app named **Spend Insights** wanting to read a user's orders via the Orders API. The AS supports Authorization Code and PKCE; the user has never granted permissions to the app.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Client as Spend Insights
    participant AS as Authorization Server
    participant API as Orders API
    User->>Client: Select Connect orders
    Client->>AS: Authorization request (scope, resource, state, PKCE)
    AS->>User: Authenticate if needed
    AS->>AS: Verify client, redirect, tenant, scope, policy
    AS->>User: Consent: permission to read your orders
    alt Denied or prohibited by policy
        User-->>AS: Disagree / ineligible
        AS-->>Client: Return protocol error to valid redirect
    else Approved
        User-->>AS: Approve
        AS->>AS: Save grant and bound granted scopes
        AS-->>Client: Authorization code (+ state)
        Client->>AS: Exchange code with PKCE verifier at token endpoint
        AS-->>Client: Access token for Orders API
        Client->>API: Bearer access token, GET /orders
        API->>API: Verify token, audience, scope, and owner/tenant
        API-->>Client: Return only permitted orders
    end
~~~

### Illustrative Authorization Request

~~~http
GET /authorize?response_type=code&client_id=spend-insights&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<RANDOM_STATE>&code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

This is an abbreviated example, **not a complete request ready for verbatim use**. `resource` is only meaningful when the AS supports **RFC 8707**; it is not mandatory across all systems. The AS may map the resource URI to the `orders-api` audience. The `scope` value proposed by the client is **not yet a granted permission**.

### What Happens When the User Agrees?

1. The AS identifies the interacting party, validates the request, and verifies the user's session binding.
2. The AS checks the application, redirect URI, requestable scopes, and organization/tenant policy.
3. If needed, the AS presents the consent screen showing the **application, access target, purpose, requested permissions, and allow/deny choices**.
4. After approval, the AS records the grant information and generates an **authorization code** for the appropriate client.
5. The client exchanges the code at the **token endpoint**, presenting the PKCE `code_verifier`; confidential clients must also perform client authentication per configuration.
6. The AS issues an **access token** with the actually granted audience and scope, TTL, and required bindings. A refresh token is issued only if **policy permits**.
7. The Resource Server receives the access token and independently verifies and authorizes per resource.

**PKCE** protects authorization code exchange against certain forms of code interception/theft; **`state`** binds request–response and mitigates corresponding CSRF; **consent** is the authorization approval decision. These three measures **do not substitute for one another**. Do not place client secrets in browser source code or public apps and treat them as confidential.

### Token Response Reflects Effective Permissions

Illustrative **response** example:

~~~json
{
  "access_token": "<OPAQUE_ACCESS_TOKEN_PLACEHOLDER>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

The `scope` value reflects the granted scope per AS and protocol rules; in OAuth 2.0, the `scope` field in the token response **is required when it differs from the requested scope**, and may be omitted when identical depending on protocol rules. The client must read the granted scope rather than assuming that requesting `orders:write` means it received it. `expires_in` indicates the lifetime in seconds communicated by the AS in the response, and does not entitle the client to extend the token's lifetime itself.

## 5. What Should a Consent Screen Explain?

Consent is useful when users understand **who** is asking for **what permissions**, **for what purpose**, and **how they can deny or revoke access**.

### Example of Clear Presentation

~~~text
Spend Insights wants to access your orders

The application will be allowed to:
  ✓ View orders you have permission to read

The application will NOT be allowed to:
  ✗ Edit, cancel, or refund orders

More details:
  Application: Spend Insights (developer verified per policy)
  Access target: Orders API
  You can manage granted permissions under Connected Applications.

  [Deny]    [Allow reading orders]
~~~

This is merely a UI example; in practice, it must accurately display the developer's verification status and what the system genuinely enforces. Never label an unverified client as "verified."

### Design Principles

| Principle | Why It Matters | Example |
|---|---|---|
| **Clearly state client identity** | Users must know which application receives the privilege. | Application name and publisher/owning organization verified by the AS. |
| **Use understandable action language** | Technical scope names are often confusing. | "View order history" instead of just `orders:read`. |
| **State actual limits** | Prevents misconceptions of broader access. | "Cannot delete orders" if the API and scope genuinely enforce that. |
| **Least privilege** | Reduces exposed data if the client is compromised. | Ask for read permission when only a dashboard is needed. |
| **Clear approve and deny options** | Do not coerce or deceive users through UI dark patterns. | Two clear choices without hiding the deny button. |
| **Distinguish new vs. existing consent** | Users understand why the app is prompting again. | "The app is requesting additional permission to export reports." |
| **Provide a revocation path** | Meets access management expectations. | Section to manage authorized clients and revoke grants. |

Avoid unnecessary **scope bundling**: forcing users to grant read, write, and refund permissions when the app only needs read access. If the system supports approving individual permission groups, the AS must define how to handle **partial consent** and **accurately** reflect the granted scope set. Never treat clicking "Allow" for one permission as agreeing to every scope the client requested.

## 6. Coordinating Consent with Policy and User Entitlements

A token issuance policy typically evaluates **multiple conditions simultaneously**:

| Condition | Example for Spend Insights | Outcome If Unmet |
|---|---|---|
| **Recognized client** | Client ID exists, redirect URI matches configuration, grant permitted. | Reject request before issuing tokens. |
| **Permitted target resource** | Spend Insights can request tokens for `orders-api`, not Billing. | Do not issue tokens for out-of-policy audiences. |
| **Scopes client may request** | Only `orders:read`, no `payments:refund`. | Reject or reduce scopes per policy. |
| **Principal's permissions** | User can only read orders in their own tenant. | Do not create data permissions exceeding actual entitlements. |
| **Appropriate consent** | User approves client reading orders, or valid reusable prior grant exists. | Prompt for consent or deny per flow. |
| **Tenant/admin policy** | Tenant may forbid third-party apps or sensitive permissions. | Individual consent cannot override organizational policy. |
| **Risk and authentication** | Sensitive actions require recent authentication or additional policy checks. | Require interaction/stronger authentication or deny. |

In particular, **user entitlement** and **scope** are not completely identical:

- The user has permission to read their orders; `orders:read` gives the client the ability to **request read operations** within that scope.
- The user lacks permission to read tenant B's orders; consent does not "gift" the client that permission.
- If the client was not granted `orders:write`, it cannot edit orders even if the user personally has edit rights via another app.

**Consent and policy at the AS do not replace authorization at the Resource Server.** The RS still checks owner, tenant, order status, current roles/permissions, and corresponding business rules on every incoming request.

### Policy Belongs in Multiple Places

| Component | Typical Decisions |
|---|---|
| **Authorization Server** | Which clients and grants are allowed, which audience a token is issued for, maximum scopes, whether consent/MFA/admin approval is required, TTL/refresh policy. |
| **Resource Server** | Whether the token has valid issuer/audience/type/status, sufficient scope; whether the principal can perform this action on the resource. |
| **Tenant administration system** | Which apps are installed, which permission groups require admin approval, who receives organizational privileges. |
| **Client** | Request minimal scopes to complete the feature; handle cases where the user denies or the AS grants fewer permissions. |

The AS and RS must agree on **scope semantics** and audience boundaries, but should **never** assume a consent screen replaces all business authorization policy at the API.

## 7. User Consent, Admin Consent, and Non-Consent Flows

### 7.1. User-Delegated Consent

The user approves a client using specific permissions within the bounds of **the user's own permissions**. For example, the client views the user's orders but cannot view someone else's orders. The AS can store grants keyed by **issuer, client, subject, resource, scope, and tenant** or the system's equivalent key to avoid cross-context reuse.

### 7.2. Admin Consent

An organization may allow only admins to approve sensitive permissions or install trusted organizational applications. For example, reading department-wide report data may require **tenant-level approval**.

This **does not mean** admin consent grants unlimited power. The system must still constrain APIs, actions, tenant data, and service/app permissions. An admin of tenant A does not automatically have authority to approve system-wide or tenant B permissions.

### 7.3. Internal / First-Party Applications

Policy may allow skipping the prompt screen if the client is organization-controlled and permissions are appropriate. This does not mean skipping client verification, least privilege, or API authorization checks. **First-party is a policy factor, not a license to issue every scope.**

### 7.4. Client Credentials – No Per-Request User Consent

In the `client_credentials` grant, a client requests an access token under **application/service identity and permissions**. There is no end user directly approving each token issuance. The AS must still check client authentication, service permissions, audience, scope, and organizational policy.

~~~mermaid
flowchart LR
    S["Billing Worker (client)"] -->|"Client credentials + requested resource/scope"| AS["Authorization Server"]
    AS -->|"Service access token: aud=billing-api"| S
    S -->|"Access token"| B["Billing API"]
    B -->|"Verify + enforce service permissions"| R["Result"]
~~~

Do not mix **service access tokens** with **user delegated access tokens**. If a service needs to act *on behalf of a user*, appropriate delegation or token exchange rules must be used, rather than arbitrarily inserting `sub=user-123` into a service token.

## 8. Incremental Consent, New Scopes, and Offline Access

### Incremental Consent

**Incremental consent** is the practice where a client requests permissions only when a feature actually needs them. For example:

1. Initially, the app only requests `orders:read` to display order history.
2. When the user enables order tagging, the client requests an appropriate permission such as `orders:write`.
3. The AS evaluates policy and prompts for additional approval if needed.

The benefits are a less intrusive initial UI, a smaller attack surface, and helping users understand **why the new permission is requested**. Never silently treat old consent for `orders:read` as approval for `orders:write`.

### Re-Consent and OIDC Interaction Parameters

In OIDC, the `prompt=consent` parameter can be used by a client to **request that the Authorization Server display a consent interaction** per OIDC rules; it **does not** force the AS to issue any scope, override admin policy, or legitimize out-of-bounds permissions. When the AS cannot obtain required consent in a non-interactive flow, the protocol may return an error such as `consent_required` depending on the situation/profile.

**`prompt=login`, `max_age`, and `auth_time`** relate to authentication and authentication recency; they are **distinct** from consent. For sensitive operations, the AS may require both **strong or recent authentication** and **approved access permissions**.

### Offline Access and Refresh Tokens

When a client needs continued access after the user is no longer directly interacting, the design may require **offline access** and a **refresh token**.

- In OIDC, `offline_access` is a special scope used in the context of requesting offline access; granting it depends on OP/AS policy and OIDC conditions.
- **Requesting `offline_access` does not guarantee a refresh token**: the AS may withhold it or restrict it by client type, risk, policy, and authorization result.
- A refresh token is presented **only at the token endpoint** to obtain new access tokens, never sent to Orders API as an access token.
- If a refresh token is issued, secure its storage, enforce rotation or sender-constraining depending on client type, and apply appropriate lifetime/revocation policies.
- When using a refresh token, the AS must verify the grant remains valid and **never allow new scopes to exceed already-authorized permissions**.

For example, if a client is allowed to read orders but not edit them: the refresh token from that read grant is **not a shortcut** to obtain an `orders:write` access token.

## 9. Storing Consent, Revoking Consent, and Effect on Existing Tokens

### Across Which Dimensions Is Consent Stored?

An AS may store information such as:

~~~json
{
  "subject": "user-123",
  "client_id": "spend-insights",
  "tenant_id": "tenant-a",
  "resource": "orders-api",
  "approved_scopes": ["orders:read"],
  "granted_at": "2026-11-23T08:30:00Z",
  "grant_status": "active",
  "policy_version": "policy-v3"
}
~~~

This is an **illustrative schema**, not a mandatory OAuth structure or actual data storage specification. The `granted_at` value here is merely an example timestamp of recording the decision, not `auth_time` or JWT `iat`. A system can hold multiple decisions by tenant, client, user, resource, and scope; it must avoid reusing grants across different users or clients.

Consent storage requires access protection, appropriate retention periods, auditability, and modification/revocation mechanisms. There is no need to store **raw access tokens** inside consent records; tokens and grants are distinct concepts.

### Does Revoking Consent Immediately Invalidate All Old Tokens?

**Not automatically.** When a user withdraws consent or an admin revokes a grant, the AS can:

1. Mark the grant as no longer usable for issuing new tokens.
2. Revoke refresh tokens and related tokens per system capabilities.
3. Notify/update the RS or use introspection, denylists, session versions, or other stateful mechanisms if **invalidating access tokens before `exp`** is desired.
4. Manage caches and latency so the revocation policy meets security objectives.

If the Resource Server only checks the JWT signature and `exp` without checking status/revocation, access tokens issued prior to consent withdrawal **may continue to be accepted until expiration**. With opaque tokens relying on introspection, status updates can take effect faster, though **introspection caches still introduce latency**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant AS as Authorization Server
    participant C as Client
    participant API as Orders API
    AS-->>C: Access token A, refresh token R (if issued)
    U->>AS: Withdraw granted permissions for client
    AS->>AS: Invalidate grant + refresh token per policy
    C->>AS: Use R to request new token
    AS-->>C: Deny if R/grant is revoked
    C->>API: Attempt to present old access token A
    Note over API: Outcome depends on TTL and RS revocation check mechanism
    API-->>C: Deny if expired / blocked
~~~

**Logging out of the client** also does not mean the AS has erased every copy of an access token from other devices or an attacker's machine. The design must clearly specify the impact of each action: logout, disconnect client, revoke refresh token, revoke grant, disable user, and revoke access token.

## 10. How Should the AS Enforce Issuance Policy?

A system can organize a **Policy Decision Point** at the AS to compute issuable grants. Controllers should not manually "assemble" claims from request contents or treat client-supplied scope data as default permissions.

### Abbreviated Policy Example

~~~yaml
# This is an illustrative policy for discussion, NOT a standard OAuth configuration.
resource_servers:
  orders-api:
    allowed_scopes:
      - orders:read
      - orders:write
    default_access_token_ttl_seconds: 900
clients:
  spend-insights:
    allowed_grants:
      - authorization_code
    allowed_resources:
      - orders-api
    allowed_scopes:
      - orders:read
    consent_required: true
  billing-worker:
    allowed_grants:
      - client_credentials
    allowed_resources:
      - billing-api
    allowed_scopes:
      - payments:read
    consent_required: false
~~~

In a real application, part of the policy may live in a database or policy engine, but **every decision source must be managed on the AS side**, never controlled by the client.

### Token Issuance Decision Pseudocode

~~~text
issueAccessToken(request, authenticatedContext):
    client = trustedClientRegistry.find(request.client_id)
    if client missing or grant not in client.allowed_grants:
        deny "unauthorized_client"

    validateRedirectAndPkceWhenRequired(request, client)
    validateClientAuthenticationWhenRequired(client, request)

    target = normalizeAndValidateRequestedResource(request.resource)
    if target not in client.allowed_resources:
        deny "invalid_target_or_policy"

    requested = parseRequestedScopes(request.scope)
    allowed = policy.evaluate(
        client=client,
        principal=authenticatedContext.principal_if_applicable,
        tenant=authenticatedContext.tenant,
        target=target,
        requested=requested,
        grant=request.grant_type,
        risk=authenticatedContext.risk
    )
    if allowed is empty or not policy.permitsIssuance:
        deny

    if policy.requiresUserConsent:
        decision = trustedConsentStore.findApplicableGrant(
            principal, client, tenant, target, allowed
        )
        if decision insufficient:
            obtainConsentFromAuthorizedUserOrDeny(allowed)

    grantedScopes = policy.finalScopesRespectingConsent(allowed)
    if grantedScopes empty:
        deny

    return issueTokenFromTrustedServerState(
        issuer=configuredIssuer,
        subject=verifiedSubjectOrServicePrincipal,
        audience=configuredAudience(target),
        scopes=grantedScopes,
        ttl=policy.accessTokenTtl
    )
~~~

The error names and functions above **only illustrate the concept**; production code must follow the exact OAuth/OIDC profile and library/AS in use. Specifically:

- **Consent must be bound to the authenticated session/account**, avoiding misrecording grants for another user.
- **Actually granted scopes** must not exceed applicable policy and consent; handle denial cleanly rather than forcing the user to grant all requested scopes.
- **Audience and issuer** come from trusted AS configuration, never taking arbitrary JWT payloads or client headers as authoritative values.
- **Public clients** cannot prove identity with a shared secret embedded in app source code; use PKCE and corresponding controls.
- **Refresh token policy** is a separate decision, not automatically issuing a refresh token whenever an access token is issued.

### Failure Scenarios That Must Be Designed Explicitly

| Cause | Example | Safe Response Direction |
|---|---|---|
| Client not permitted to use grant | Public client requests an unregistered flow. | Deny per protocol; do not silently downgrade to a less secure flow. |
| Invalid target resource | Client requests a token for Billing while only allowed Orders. | Reject target; do not issue a catch-all token for every API. |
| Scope exceeds policy | Spend Insights requests `payments:refund`. | Deny or issue a smaller subset per policy and protocol. |
| User clicks Deny | Declines `orders:read`. | Do not issue a grant/token for the denied permission. |
| Admin policy blocks | Tenant forbids third-party clients. | Do not allow user consent to override tenant policy. |
| Old consent invalidated | New scope requested or grant revoked. | Require re-approval when applicable or deny. |
| Client attempts to switch user/tenant | Uses user A's grant to request a token for user B. | Deny; bind grant strictly to principal and tenant. |
| Unable to evaluate policy | Permission/consent store error, untrusted data. | **Fail closed**; do not issue default permissions. |

## 11. Consent Phishing and Attacks Around the Consent Screen

### How Does Consent Phishing Work?

An attacker can create an OAuth application with a misleading name or icon, lead the user to the **real AS consent screen**, and request broad scopes. If the user clicks "Allow," the AS may issue permissions to the **attacker's client** within policy limits.

This differs from password theft: **the user may log in at the genuine AS page** yet still be tricked into granting a valid access token to a malicious application. Therefore, "real login" or "validly signed token" **does not prove** the client is trustworthy or that the delegation is safe.

~~~mermaid
flowchart LR
    A["App impersonating a brand"] --> B["Requests overly broad OAuth scopes"]
    B --> C["User sees consent screen"]
    C --> D{"User agrees and policy permits?"}
    D -- Yes --> E["AS issues valid token to that client"]
    E --> F["Client uses granted permissions"]
    D -- No --> G["No corresponding grant/token"]
~~~

Mitigations at the AS/organization:

1. **Control registration and verification** of clients, redirect URIs, developer identities, and sensitive scopes.
2. **Clearly display client name and permission impact**, not just a list of cryptic technical strings.
3. **Restrict scopes per client** and allow only vetted apps to request sensitive scopes.
4. **Require admin approval** for high-impact scopes, aligned with tenant boundaries and genuine need.
5. **Anomaly detection** when a new client requests broad scopes or unusually many users grant permissions.
6. **Provide a review/revocation page** for granted permissions to support incident response.

Mitigations at the client and protocol flow:

- Use Authorization Code + PKCE and HTTPS, and validate redirect URIs per policy.
- Bind responses to initial requests via `state` or equivalent mechanisms; apply controls against authorization code injection/mix-up per profile.
- Do not embed client secrets in public apps; do not log authorization codes, tokens, or refresh tokens.
- Do not accept permissions from a token or response without verifying issuer/audience/token type upon use.

**Consent phishing is not fixed merely by increasing JWT signature key length.** The risk lies in **an inappropriate client receiving valid permissions** through social-engineered interaction.

## 12. After Issuance, the Resource Server Remains the Final Gatekeeper

The AS issuing an access token for `orders-api` with `scope=orders:read` does not mean the user can read every order. The Resource Server needs to verify:

1. The token has the right **issuer** and is verified via trusted signature/JWKS or trusted **opaque introspection**.
2. The token has the right **audience**, access token purpose, and lifetime/status.
3. The `orders:read` scope is **actually granted** in the token, not merely self-claimed by the client.
4. The principal is permitted to read the **specific order**, based on owner, tenant, current roles/permissions, and business policy.
5. DPoP/mTLS proof if the access token is **sender-constrained** and required by the profile.

Example:

~~~text
Token:
  iss   = https://auth.example.test
  sub   = user-123
  aud   = orders-api
  scope = orders:read

Request: GET /orders/order-42
Order 42: owner=user-999, tenant=tenant-b
Principal: user-123, tenant=tenant-a

=> DENY unless explicit cross-tenant authorization has been granted.
~~~

With a bearer access token, an attacker who copies an unexpired token **can replay it** at the corresponding API within its granted scope. Consent does not prevent token theft on its own; TLS, secure storage, narrow scope/audience, short TTL, revocation, and sender-constrained tokens are needed when appropriate.

### Distinguishing Errors at the AS vs. Errors at the Resource Server

| Situation | Deciding Component | Typical Outcome |
|---|---|---|
| User denies consent | AS | No grant/token issued; return authorization error per protocol. |
| Client requests scope forbidden by policy | AS | Reject request or issue smaller subset per policy. |
| Missing or invalid access token | RS | **401 Unauthorized**, optionally with `WWW-Authenticate`. |
| Valid access token but insufficient scope | RS | **403 Forbidden**, optionally indicating `insufficient_scope`. |
| Access token has scope but lacks permission on the order | RS | **403** or **404** per existence-disclosure policy. |

Avoid confusing user consent denial at the AS with an **HTTP 403 from the business API**: those are two different points in time and two different types of decisions.

## 13. Consent and Issuance Policy Test Matrix

Suppose `spend-insights` is registered only to read Orders API, while `billing-worker` is only permitted to use a service grant to view Billing. These outcomes are **expectations of an illustrative policy**, not mandatory conclusions for every AS:

| Scenario | Expectation | Basis |
|---|---|---|
| Spend Insights requests `orders:read`, user hasn't consented, policy permits | **Prompt for consent** then issue per decision. | No suitable prior grant exists. |
| User denies `orders:read` | **Do not issue access token for denied permission**. | Mandatory consent not met. |
| User approves `orders:read` | **May issue token `aud=orders-api`, read scope**. | Client, resource, user, policy, and consent all align. |
| Spend Insights requests `orders:write` | **Do not automatically grant write permission**. | Exceeds client's allowed scopes. |
| Spend Insights requests `payments:refund` and user agrees | **Deny refund permission**. | Consent cannot override client/tenant/RS policy. |
| Old scope `orders:read` was granted; client now requests `orders:write` | **Require new permission decision or deny**. | Do not infer write access from read consent. |
| Tenant admin blocks Spend Insights after user consented | **Do not issue new tokens under new policy**; evaluate revoking old tokens. | Organizational policy supersedes user consent in this example. |
| User withdraws consent, client uses refresh token | **Deny if grant/refresh was revoked**. | Refresh token does not recreate consent. |
| User withdraws consent but old JWT access token is unexpired | **May still work if RS does not check revocation**. | Requires dedicated revocation state design. |
| Billing Worker uses properly configured client credentials | **May issue service token** without user prompt. | Application permission, not delegated user consent. |
| Spend Insights token has valid scope but reads another tenant's order | **RS denies**. | Consent/scope do not replace ownership and tenant checks. |
| User agrees but AS cannot reach policy store | **Do not issue default permissions**. | Fail closed when lacking trusted basis. |

Testing must vary **client ID, user, tenant, resource, scope, policy version, grant state, retry count, and refresh token**. Verify both that the system properly grants access when the user **genuinely approves within permitted bounds** and that denied cases fail safely.

## 14. Reasoning Scenarios

**Scenario A — User allows everything.** An unapproved application requests `payments:refund`; the user clicks "Allow." Should the AS issue a refund token?

**Explanation:** No, if client/tenant policy forbids it. Consent only operates within the **intersection of issuable permissions**, never replacing the AS's security policy.

**Scenario B — User already consented to read.** Three months ago the user approved `orders:read`. Today the same client requests `orders:write`. Can it be granted automatically?

**Explanation:** No. Policy and consent must be evaluated for the new permission under current rules. Do not interpret past "read" consent as "write" permission.

**Scenario C — Client Credentials.** A backend worker requests a token `aud=billing-api` via client credentials to sync reports. Must the AS display a user consent screen?

**Explanation:** No. This flow typically has no interactive end user; the AS must verify **service/client permissions**, client authentication, and corresponding policy.

**Scenario D — Approved but wrong tenant.** A user in tenant A agrees to let an app view orders. The app calls Orders API to read an order belonging to tenant B. The token has unexpired `orders:read`. Should data be returned?

**Explanation:** No, unless cross-tenant delegation is explicitly designed. The RS must check owner/tenant for **each order**, independently of consent.

**Scenario E — Consent withdrawn.** The user revokes the app's permissions, but an attacker holds a copy of an unexpired bearer JWT access token; the RS only checks signature and `exp`. Can the token be used?

**Explanation:** Possibly. You must design RS revocation mechanisms, short TTLs, and mitigations against token leakage/replay. Simply revoking consent in the AS does not make all old JWTs immediately rejected by the RS.

**Scenario F — Consent phishing.** A user logs in at the real AS and clicks approve for a client impersonating a familiar app. Why is this still an incident?

**Explanation:** The AS may issue a **valid token to a malicious client** if policy fails to control client registration, client identity, and sensitive scopes. Real login or a valid token signature does not guarantee the consent decision is safe.

**Scenario G — Offline access.** A client requests `offline_access` and the user approves; can the client assume a refresh token is guaranteed to be issued and valid forever?

**Explanation:** No. The AS decides whether to issue a refresh token and governs its validity, rotation, and revocation conditions. Offline access does not create permissions exceeding policy or non-expiring tokens.

## Implementation Checklist for User Consent and Issuance Policy

1. **Separate stages:** authentication, consent, AS policy, token issuance, and RS authorization have distinct responsibilities.
2. **Authenticate/protect clients:** client registration, redirect URIs, grants, and PKCE; confidential clients authenticate properly, public clients embed no fake secrets.
3. **Constrain issued privileges:** by client, principal, tenant, resource, scope, grant type, risk, and interaction requirements.
4. **Ensure clear and voluntary consent:** explain the app, permissions, purpose, and denial option; avoid requesting unnecessary privileges.
5. **Bind grants to the right context:** never share consent across different clients/users/tenants/resources; evaluate validity and policy version.
6. **Manage new permissions:** incremental consent, re-prompting for approval when scopes expand, significant changes occur, or grants were revoked.
7. **Separate admin and user permissions:** verify who has authority to approve org-level scopes; user consent cannot exceed tenant limits.
8. **Control refresh/offline access:** issue only when policy permits; protect refresh tokens, apply rotation/sender-constraining, limit new scopes, and support revocation.
9. **Account for already-issued tokens:** consent withdrawal, logout, and account deletion must have clearly documented state, TTL, cache, and revocation policies.
10. **Defend against consent phishing:** verify apps/developers, monitor sensitive scopes, avoid confusing screens, and support reviewing/revoking permissions.
11. **Keep RS as the final gatekeeper:** issuer, audience, token type, scope, status, subject, tenant, owner, and proofs when needed must be verified.
12. **Test negative cases:** user denial, scope exceeding policy, unauthorized client, wrong tenant, withdrawn grant, policy store failure, stale token, and replayed bearer token.

## Key Takeaway

**User consent is a context-specific approval decision for a client; issuance policy is the rule set determining which privileges the AS is genuinely permitted to grant.** User agreement does not invent new permissions; a logged-in user does not automatically approve every client. The AS must bind grants to the right client, principal, tenant, resource, and scope, issue tokens under least privilege, and manage refresh/revocation. **The Resource Server still validates access tokens and permissions on each resource.** Withdrawing consent does not guarantee all issued JWTs immediately lose validity, and a valid bearer token can still be copied/replayed without proper lifecycle protection.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Authentication, Consent and Offline Access](https://openid.net/specs/openid-connect-core-1_0.html)
