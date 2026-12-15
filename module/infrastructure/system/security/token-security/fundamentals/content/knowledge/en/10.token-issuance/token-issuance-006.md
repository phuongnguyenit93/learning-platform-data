# Issuing Least-Privilege Tokens on Demand

## 1. Problem: Client Requests Broader Permissions Than Needed

An order management application only needs to **read the order list** to display an overview page. Yet when requesting an access token, the client sends:

```text
scope=orders:read orders:write payments:refund users:admin
```

If the authorization server (AS) blindly grants all of those permissions without checking, the app receives **edit, refund, and user administration** rights that the current feature does not need. If the token leaks or the client is compromised, the blast radius grows dramatically.

The principle of **least-privilege token issuance** is: **each token should hold only the permissions, target resources, lifetime, and identity data required for its permitted purpose**. Just because a client requests a privilege does not mean the AS should issue it.

> **Core principle:** Privileges inside a token are **the outcome of the issuer's decision**, not a blind copy of client-sent parameters. The AS must simultaneously evaluate **client, user or workload, grant, policy, target resource, and valid authorization** before issuing a token.

This lesson belongs to the **Token issuance** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on **bounded issuance** in OAuth 2.0/OIDC, connecting to JWT and opaque tokens, access/refresh tokens, claims, scope, audience, storage, revocation, and preventing token theft or replay.

### Learning Objectives

After this lesson, you will be able to:

- Explain why **least privilege** must be enforced **at token issuance time**, not only when the API receives the token.
- Distinguish permissions the **client requests**, permissions the **client is registered to use**, permissions the **subject holds**, permissions the **user approves**, and permissions the **AS actually issues**.
- Design access tokens bounded by **scope, resource/audience, subject, context, lifetime, and claim data**.
- Know when to issue or withhold refresh tokens, ID tokens, and tokens shared across multiple APIs.
- Understand how to use Resource Indicators, Rich Authorization Requests, token exchange, and sender-constrained tokens where appropriate.
- Write a sample issuance flow, spot misconfigurations, and build a test suite for an authorization server.

## 2. Across Which Dimensions Is "Minimal" Defined?

It is not just `scope`. A "least-privilege" token spans multiple boundaries:

| Boundary Dimension | Question at Issuance Time | Safer Example |
| --- | --- | --- |
| **Actions** (*scope/permission*) | Does the client need read, write, or admin? | `orders:read` instead of `orders:*` |
| **Resource/audience** | Which API is the token meant for? | Orders API, without automatically adding Payments API |
| **Subject and client** | Who represents whom; which client receives the token? | Token for reporting workload, not an admin user |
| **Data targets** | Which resources, tenant, or transactions does the permission cover? | Only orders in the current tenant, via live policy |
| **Lifetime** | How long does the permission need to last? | Access token of a few minutes based on risk rather than days |
| **Claim data** | What information does the RS need to decide? | `sub` and `scope`, without embedding the full personal profile |
| **Reusability** | Bearer-only, or does it need proof of key possession? | DPoP/mTLS for high-risk boundaries when supported |
| **Refreshability** | Does the client truly need long-lived access? | Do not issue refresh tokens if long sessions aren't needed |

An access token with only `orders:read` whose `aud` includes **every API**, lives for a month, and carries excessive personal data **cannot be considered minimal**.

Conversely, a token with the right audience and short lifetime that unnecessarily includes `payments:refund` also creates risk. These constraints must work together.

### 2.1. Least Privilege at Issuance Does Not Replace API Authorization

A token with scope `orders:read` **does not automatically permit** reading all orders. Orders API must still verify the access token, `iss`, `aud`, lifetime, token type, scope, and **access rights to the specific record**.

Conceptually:

```text
Effective permissions on a request
    = permission bounds issued by AS in the token
    ∩ API policy
    ∩ current permissions of the subject/client
    ∩ constraints on the specific resource
```

This is a **conceptual model**, not a mandatory set-intersection formula in every ABAC/RBAC system. Real systems include dynamic conditions like tenant, order state, quotas, time, transaction context, and separation of duties.

**The AS should not predict that all data permissions will remain valid throughout the token's lifetime.** Permission claims can go stale when a user loses a role; the API must check live state where business logic requires it.

## 3. Distinguishing "Requested," "Permitted," and "Granted"

Suppose a web client sends:

```text
requested_scopes = {orders:read, orders:write, payments:refund}
```

The token issuance decision must examine:

1. **Client registration and client policy:** Is this client allowed to request those scopes/resources?
2. **Grant and flow:** Is the grant being used appropriate for the client type, subject, and requested privileges?
3. **Subject:** What permissions does the user/workload currently hold under policy?
4. **Valid authorization:** For flows requiring consent or approval from the resource owner, which permissions were approved?
5. **Resource server:** Which scopes and bounding mechanisms does the target API support?
6. **Risk and context:** Is MFA/step-up, approval, or rejection of sensitive privileges needed?
7. **Issuance policy:** Is a separate token, shorter lifetime, device/key binding, or session limit required?

Put simply:

```text
requested ⊆ parameters proposed by the client
granted = set of permissions the AS decides to allow under all conditions
granted must never exceed policy-permitted privileges
```

In a simple set-based scope model, one might think of:

```text
grantedScopes =
    requestedScopes
    ∩ clientAllowedScopes
    ∩ subjectAllowedScopes      # when context involves a user
    ∩ approvedScopes            # when consent/approval is required
    ∩ resourceSupportedScopes
    ∩ issuancePolicyScopes
```

**Warning:** This illustrates *least-privilege* thinking, not a mandatory OAuth 2.0 algorithm. Some grants have no user or consent; there may be scope dependencies, conditional grants, ABAC policies, dynamic permissions, and default scopes. The AS must follow its contract rather than naively intersecting strings when business policies are complex.

### 3.1. When Requested Privileges Cannot Be Granted

The AS has options depending on request type and policy:

- **Deny** invalid/unauthorized requests, e.g., via `invalid_scope` in the appropriate token endpoint context.
- **Issue a narrower set of scopes** when the profile/flow and policy allow, while clearly reporting the granted permissions.
- **Prompt for interaction or additional authentication** when policy requires it before issuing sensitive permissions.
- **Require a new authorization flow** if the client needs broader privileges later.

Per OAuth 2.0 (RFC 6749), if the access token response has a scope **different from the requested scope**, the `scope` field in the response is **required** so the client knows the effective permissions received. Clients must never assume "what was asked for was surely granted."

## 4. Minimal Scopes: Do Not Request Permissions "Just in Case"

### 4.1. Scope Describes Bounds, Not a Full-Access Profile

In OAuth 2.0, a scope is a string identifying an access range; when multiple values are present, they are normally represented as a **space-delimited list** per RFC 6749. For example:

```text
orders:read
orders:write
payments:refund
reports:export
```

Scope names are a **convention** between the AS and APIs, not universal keywords forcing the same meaning across all providers. Policy must clearly document what actions a scope permits and does **not** permit.

| Feature | Suggested Scope | Should Not Request by Default |
| --- | --- | --- |
| Order list page | `orders:read` | `orders:write`, `payments:refund` |
| Order status update tool | `orders:write` plus other conditions if needed | `users:admin` |
| Read-only revenue report | `reports:read` or API-specific scope | `reports:export` when export isn't needed |
| Approved refund | `payments:refund`, with transaction policy | `payments:*` |
| Service health checker | Status-read scope or dedicated internal token | System-wide admin scope |

A scope named `admin` or `*` may exist in a system, yet should be strictly restricted, never a default for every client. **A longer scope name does not automatically mean fewer privileges**: what matters is the exact privileges and conditions the scope represents.

### 4.2. Incremental Authorization

Instead of requesting all privileges at initial login:

1. The client requests **baseline scopes** for the first feature.
2. When the user triggers a new feature, the client requests **additional permissions** via an AS-supported flow.
3. The AS checks policy and consent/step-up if needed.
4. The client uses the issued token only for that feature, optionally maintaining separate tokens/resources per design.

For example, a user merely viewing orders should not have to consent to refund privileges. Only when actually opening the refund feature should elevated privileges and potentially stronger authentication be requested.

**Not every OAuth provider supports incremental authorization identically.** Check the provider's specification/contract; never blindly re-call the token endpoint with broader scopes assuming it will be accepted.

### 4.3. Scopes Are Not the Entire Transaction Policy

Even if an access token carries `payments:refund`, Payments API must still verify:

- Does the invoice/transaction exist and fall within what the user is allowed to act on?
- Does the refund amount exceed limits or require dual approval?
- Has the transaction already been refunded or is it currently disputed?
- Does the user still retain privileges at the moment of the operation?

These constraints typically reside in the **business/policy engine** and cannot be replaced by a coarse scope at token issuance time.

## 5. Constraining Audience/Resource at Access Token Issuance

One AS can serve dozens of resource servers. An access token meant for Orders API **should not automatically be valid at Payments API**.

### 5.1. Requesting Resources per RFC 8707

**Resource Indicators for OAuth 2.0** (RFC 8707) lets clients indicate which resource they intend to access via the `resource` parameter when supported by the flow. Example token request in `client_credentials` grant:

```http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client_authentication_example>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Forders-api.example.com&scope=orders%3Aread
```

Client authentication here is illustrative only: in practice, the AS authenticates the confidential client via an appropriate registered method. **The `resource` parameter is a client request**, not authority to force the AS to issue a token for an arbitrary resource.

The AS must validate this resource:

- Is it known to the AS and eligible for token issuance?
- Is the client permitted to access this resource?
- Are the grant, subject, and scope compatible with the resource?
- What must the new token's audience be per the AS–RS contract?

An example issued JWT access token might contain:

```json
{
  "iss": "https://auth.example.com",
  "sub": "reporting-service",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000300,
  "scope": "orders:read"
}
```

The payload is illustrative, **not a complete signed JWT**. In systems using logical names instead of URLs, the `resource` → `aud` mapping may be defined differently; do not assume the request URI is always copied verbatim into the token.

### 5.2. One Resource Rather Than Multiple Resources

Suppose a client needs both Orders API and Payments API. There are two designs:

| Design | Trade-off | When to Consider |
| --- | --- | --- |
| **Separate token per API** | Extra work requesting/managing tokens, yet clear boundaries | Usually preferred when APIs have distinct privileges and risks |
| **Multi-audience token** | Convenient across APIs, yet widens where a leaked token can be used | Only when AS/RS policy permits and genuinely justified |

A generally useful practice is **targeting each access token to one resource or a group of resources sharing a defined trust boundary**. Do not blindly add every audience simply because APIs share an issuer.

**Audience does not replace scope**: a token with `aud=Orders` only, yet containing unnecessary `orders:write`, remains dangerous. Conversely, a token with `orders:read` but `aud=Payments` must be rejected by Orders API.

## 6. Minimal Validity Lifetime

The longer a token lives, the larger the opportunity to abuse it after exposure or permission changes. Thus the AS must choose lifetimes based on **risk and usage requirements**, rather than issuing long-lived tokens by default.

| Credential Type | Lifetime Approach | Risks to Control |
| --- | --- | --- |
| **Access token** | Usually short-lived; duration tuned to app/API/risk | Stolen tokens continue working until no longer accepted |
| **Refresh token** | Long-lived/idle/absolute expiry policy and appropriate rotation or sender-constraining | Stolen to mint multiple access tokens |
| **Authorization code** | Short-lived and single-use per OAuth | Intercepted and exchanged improperly if lacking bindings |
| **ID token** | Lifetime matching authentication outcome; used only at OIDC client | Confusing ID tokens with access tokens; trusting stale claims |
| **Session cookie** | Appropriate TTL/idle timeout and rotation | Browser or device session hijacking |

There is no single fixed TTL guaranteed safe for all systems. An internal example might pick **5–15 minutes for high-risk access tokens**, yet that is merely an illustrative design range, **not a universal OAuth requirement**. Actual choices depend on business requirements, risk, and revocation capabilities.

### 6.1. Choosing Lifetime at the AS

The AS can compute token lifetime using the tightest constraint:

```text
accessTokenTTL = min(
    policyMaximumTTL,
    clientMaximumTTL,
    resourceMaximumTTL,
    grantRemainingLifetime,
    riskAdjustedTTL
)
```

This is a **conceptual formula**. Some constraints like grant, session, or consent lifetimes are not represented in seconds by every provider; the AS must enforce its own accurate logic.

Examples:

- A reporting service needs to read Orders API for a few minutes → issue a 5-minute access token.
- A refund token carries financial impact → may require a shorter lifetime, PoP, or step-up authentication.
- A client uses an old access token for a long time → the AS must not extend `exp` merely because the client is active.

Even while `exp` is unexpired, **current permissions may have changed**. For sensitive operations, APIs must still verify current account/permission status or use additional revocation mechanisms.

## 7. Issuing Minimal Claims: Minimal Data Yet Sufficient for Verification

A JWT access token typically contains claims that the resource server needs to inspect. For example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000300,
  "scope": "orders:read"
}
```

Per **JWT Profile for OAuth 2.0 Access Tokens** (RFC 9068), the AS and RS must adhere to the corresponding mandatory claims and profile; the example above only emphasizes data minimization and **is not a full RFC 9068 JWT template**.

Fields likely **unneeded** at Orders API:

```json
{
  "email": "user@example.com",
  "phone_number": "+84...",
  "home_address": "...",
  "full_profile": "...",
  "all_groups": ["..."],
  "admin_notes": "..."
}
```

A JWS-formatted JWT can normally **be decoded to read its payload**, even though the signature protects integrity. Never embed personal data, internal attributes, or secrets just because a client "might need them later."

### 7.1. Minimal and Stable Identifiers

- `sub` scoped by issuer is usually appropriate to identify the subject in a trusted context; distinguish users from workloads/clients.
- Emails, phone numbers, and display names can **change** and should not serve as immutable authorization identifiers.
- In multi-issuer systems, combine `iss` and `sub` context when mapping subjects.
- In multi-tenant systems, include a tenant claim only if the resource server requires it and issuance policy clearly defines it. The API must still check resource membership/permissions.
- Minimize the number of groups/roles inside tokens to avoid bloated tokens, header size errors, and stale authorization info.

### 7.2. JWT or Opaque Token?

| Format | Benefits | Issuance Considerations |
| --- | --- | --- |
| **JWT access token** | RS can verify locally; fewer introspection round-trips | Do not embed sensitive data; issued claims do not auto-update; check issuer/audience/expiry |
| **Opaque access token** | RS uses lookup/introspection to get metadata per contract | Must protect handle, expiration, and status; freshness depends on AS/cache |
| **Sender-constrained access token** | Token bound to key/cert, restricting use if only the token string leaks | Requires DPoP/mTLS support and verification across AS, client, and RS |

JWT vs. opaque is a **format** choice and does not replace deciding to issue **least privilege**. An over-privileged opaque token is equally dangerous; a JWT with minimal privileges and an appropriate lifetime can meet many needs.

## 8. Restricting Refresh Tokens and Long-Lived Access

**Access tokens** call APIs. **Refresh tokens** request new access tokens at the token endpoint and are **not** sent to Orders API or Payments API.

Issuing a refresh token introduces the ability to **maintain access** after the access token expires. Therefore, the AS must ask:

1. Does the client truly need access when the user is no longer interacting?
2. Are the grant and client type permitted to receive refresh tokens?
3. Has the user approved offline/long-lived access when policy requires it?
4. Does the AS bind the refresh token to the granted client, grant, scope, and resources?
5. Is appropriate **rotation** or **sender-constraining** in place, especially for public clients?
6. Are idle timeouts, absolute lifetimes, revocation, reuse detection, and lost-device handling implemented?

Per **OAuth 2.0 Security Best Current Practice (RFC 9700)**, refresh tokens issued to **public clients** must have appropriate replay detection mechanisms, such as **refresh token rotation or sender-constraining**. Storing a token inside an app should not be treated as enough to eliminate copying risks.

### 8.1. `offline_access` in OIDC Is Not an Automatic Right

OIDC defines the `offline_access` scope to request access that can continue when the user is absent, along with consent and refresh token issuance rules. A client requesting `offline_access` **does not force the AS to issue a refresh token**.

If an app only reads orders during an active user session, requesting `offline_access` upfront may be unnecessary. The AS must apply client type, flow, consent, and policy rather than issuing refresh tokens by default.

### 8.2. Refreshing Must Not Escalate Privileges

When a client refreshes a token, the AS must ensure the new access token does not exceed the scope allowed by the refresh token/grant and current policy.

Example:

```text
Refresh token originally issued for:
    audience = Orders API
    scopes   = orders:read

Client requests refresh for:
    audience = Orders + Payments
    scopes   = orders:read payments:refund

Safe outcome:
    Deny the unauthorized expansion;
    do not turn a refresh into a new higher-privilege grant.
```

Depending on the provider, refreshing may request **narrowing** scopes/resources, but must never expand beyond granted limits. For reduced scopes or role changes, the AS must check current permission policies before issuing a new access token if required by contract.

**Revoking a refresh token does not immediately invalidate all already-issued JWT access tokens.** The AS/RS need appropriate mechanisms to block unexpired access tokens when early termination is required.

## 9. Authorization Code + PKCE Flow: Issue Only What Was Authorized

For web/mobile applications using OAuth 2.0 with users, **Authorization Code + PKCE** is a common flow. PKCE mitigates the risk of authorization codes being intercepted and exchanged improperly, yet **does not automatically enforce least-privilege scopes/audiences**. The AS must still decide which privileges are granted.

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Orders API
    C->>AS: Request authorization code, scope=orders:read, resource=Orders, PKCE
    AS->>U: Authenticate/consent when policy requires
    U-->>AS: Complete permitted interaction
    AS->>AS: Verify client, grant, scope, resource, policy
    AS-->>C: Authorization code bound to transaction context
    C->>AS: Exchange code + code_verifier (and client auth if needed)
    AS->>AS: Verify code, redirect URI, PKCE, and issuance rights
    AS-->>C: Access token scoped to limited scope, aud, exp
    C->>API: Authorization: Bearer access_token
    API->>API: Verify token, issuer, audience, scope, and data permissions
    API-->>C: Result if permitted
```

Illustrative authorization request example:

```http
GET /authorize?response_type=code&client_id=orders-portal&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcallback&scope=openid%20orders%3Aread&resource=https%3A%2F%2Forders-api.example.com&state=<state>&code_challenge=<pkce_challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

Strings `<...>` are placeholders, not real codes/challenges. Implementations must use compliant URL/form encoders, generate secure `state` and PKCE verifiers, validate redirect URIs, and apply OIDC requirements if the scope includes `openid`.

**The `openid` scope serves OIDC purposes**; it does not mean the API granted data read/write rights. If an ID token is returned, the client must verify the ID token separately; the resource server still accepts only an appropriate access token.

### 9.1. When the User Denies or Policy Prohibits

If the user does not approve sensitive privileges, the AS must reflect that state through a **valid OAuth error flow** rather than silently granting permissions or ignoring the denial. Whether a consent screen must appear on every request is not decided by scope alone: it also depends on legal, policy, client characteristics, and grant context.

## 10. Client Credentials: No User to "Borrow Authority From"

The `client_credentials` flow is generally for confidential clients or workloads acting under the **application's own** permissions. There is no user login step in this grant.

Example of an internal reporting job that only reads orders:

```http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered_client_authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Forders-api.example.com
```

The AS must:

- Authenticate the client using its registered and allowed method.
- Verify the client is permitted to use the `client_credentials` grant.
- Issue only scopes and resources the client is permitted to use.
- Set lifetime and constraints matching the workload/API.
- Never fake `sub` as a real user when the token represents a service.

Client credentials **typically do not need refresh tokens**; the client can re-authenticate with the AS to get a new access token. Do not issue long-lived refresh tokens without a clear need and policy.

If a workload needs to call Orders and then Payments, consider **two separate access tokens per audience**, rather than issuing a single token carrying all privileges for every backend.

## 11. Rich Authorization Requests: Constraining by Transaction Details

A scope like `payments:refund` may still be too broad. **Rich Authorization Requests (RAR, RFC 9396)** defines the `authorization_details` parameter to describe structured authorization requests when supported by the AS/RS.

Conceptual example of a bounded refund permission:

```json
{
  "authorization_details": [
    {
      "type": "payment_refund",
      "actions": ["refund"],
      "locations": ["https://payments-api.example.com"],
      "transaction_id": "payment-456",
      "max_amount": "250000",
      "currency": "VND"
    }
  ]
}
```

**This is an illustrative application profile**, not a field set standardized by RAR across all providers. RFC 9396 defines the generic structure; the meaning of `type`, `actions`, `locations`, and extension attributes must be **agreed upon and enforced by the AS/RS**. The `max_amount` requested by the client must be validated by the AS; never treat a self-declared request as granted authority.

The benefit of this model is expressing *"Allow refunding up to amount X for transaction Y"* instead of merely *"Has general refund permission."* Yet to be safe, it requires:

- The AS validating/authorizing the requested details.
- The resource server checking **the exact granted decision**, metadata integrity, and transaction state.
- Rejecting client-tampered values in business requests.
- Considering permission freshness, expiration, and replay prevention on transactions.

Scopes remain useful for coarse operations; RAR is a **complementary tool**, not a replacement for audience, issuer, or data permission checks.

## 12. Downscoping and Token Exchange Between Services

Suppose Orders API receives an access token from a client to read orders, and then needs to call Reports API to fetch a report. **Do not automatically** forward the raw `aud=Orders` token to Reports API.

If the AS supports **OAuth 2.0 Token Exchange (RFC 8693)**, a service can present a valid token per policy to request a new token tailored to the downstream API.

```mermaid
flowchart LR
    A["Client: token aud=Orders"] --> B["Orders API"]
    B --> C["AS: token exchange per policy"]
    C --> D["New token aud=Reports, scope=reports:read"]
    D --> E["Reports API verifies new token"]
```

Critical conditions:

- Token exchange is **a request to the AS**, not permission to edit a JWT or copy `scope` yourself.
- The AS validates the client/actor, subject token, grant, target resource/audience, and delegation policy.
- The new token must not grant permissions outside policy; the goal may be **narrowing** actions or isolating resource boundaries.
- "On behalf of" permissions must preserve proper user/actor semantics per profile; do not conflate workload tokens with user permissions.
- The downstream token has its own TTL, audience, and scope; the downstream RS must verify it independently.

Not every system needs token exchange. For simple service-to-service calls, using the target service's **client credentials** may be more appropriate, depending on whether user context must be preserved.

## 13. Bearer, DPoP, and mTLS: Reducing Damage When Tokens Leak

Minimal privileges reduce the **scope** of abuse, yet a leaked bearer token can still be used before expiration/revocation.

In supporting systems, the AS can issue **sender-constrained access tokens**:

| Mechanism | Concept | Accompanying Responsibilities |
| --- | --- | --- |
| Bearer | Whoever holds the token string can present it | Protect transport/storage, short TTL, audience/scope, revocation |
| **DPoP** (RFC 9449) | Token bound to a public key; client signs HTTP proofs with private key | AS must bind key; RS verifies proof, `cnf.jkt`, `htm`, `htu`, `ath`, `iat`, `jti`, and nonce per profile |
| **mTLS-bound** (RFC 8705) | Token carries client certificate thumbprint | RS/gateway checks actual TLS certificate matches token binding |

Sender-constraining reduces the risk of **merely copying the token string**. It does not replace least privilege, does not fully prevent malware controlling a legitimate client, and does not solve stale claims or record-level permissions.

The AS must choose a profile based on **capabilities of the client, resource server, gateway, and policy**, never issuing a "bound" token in the payload while letting the API accept it as Bearer without verifying the proof.

## 14. Designing Issuance Policy at the Authorization Server

A conceptual policy:

```yaml
clients:
  orders-portal:
    allowed_grants: ["authorization_code"]
    allowed_resources:
      - "https://orders-api.example.com"
    allowed_scopes:
      - "openid"
      - "orders:read"
      - "orders:write"
    default_scopes:
      - "openid"
      - "orders:read"
    max_access_token_ttl_seconds: 600
    refresh_token:
      enabled: false

  reporting-service:
    allowed_grants: ["client_credentials"]
    allowed_resources:
      - "https://orders-api.example.com"
    allowed_scopes:
      - "orders:read"
    max_access_token_ttl_seconds: 300
    refresh_token:
      enabled: false
```

This is YAML **illustrating a hypothetical policy**, not configuration recognized by a specific framework/authorization server. Real servers differ in how they register clients, consent, policies, and resources. Never take client names/permissions from an unauthenticated request and treat them as trusted configuration.

### 14.1. Pseudocode of the Token Issuance Decision

```text
function issueAccessToken(validatedTokenRequest):
    # Input components must be authenticated/validated by the AS.
    client = authenticateOrValidateClientAsRequired(validatedTokenRequest)
    grant  = validateGrantAndBinding(validatedTokenRequest, client)

    if grant.type not in client.allowedGrantTypes:
        reject("unauthorized_client")

    requestedScopes = parseAndValidateScopes(validatedTokenRequest.scope)
    targetResource  = resolveAndValidateResource(validatedTokenRequest.resource)

    if targetResource not in client.allowedResources:
        rejectAccordingToOAuthProfile()

    # Apply defaults/consent/user/workload/policy per actual grant.
    granted = evaluateAuthorizationPolicy(
        client = client,
        grant = grant,
        subject = grant.authorizedSubject,
        resource = targetResource,
        requestedScopes = requestedScopes,
        currentPermissions = trustedPermissionSource(),
        approvedPermissions = grant.approvalContext
    )

    if granted.denied or granted.scopes.isEmptyWhenNotAllowed:
        rejectAccordingToOAuthProfile()

    ttl = chooseBoundedAccessTokenLifetime(
        client, grant, targetResource, granted, riskContext()
    )

    token = buildAndProtectAccessToken(
        issuer = TRUSTED_ISSUER,
        subject = granted.subject,
        audience = targetResource.configuredAudience,
        scopes = granted.scopes,
        issuedAt = now(),
        expiresAt = now() + ttl,
        minimalClaims = granted.requiredClaims,
        senderConstraint = evaluateAndBindPoPIfRequired()
    )

    recordAuditableIssuanceWithoutSecrets(client, grant, token.metadata)
    return oauthTokenResponse(
        accessToken = token.value,
        expiresIn = ttl,
        scope = granted.scopes,   # especially required if different from requested scope
        tokenType = token.scheme
    )
```

This is **academic pseudocode**, insufficient for production use. It omits many security and correctness details: client authentication, PKCE, redirect URI, `state`/`nonce` at the proper components, consent, replay prevention, grant protection, key storage, transaction handling, JSON/JWT profiles, response formatting, and revocation state.

Time calculation should draw from **a single trusted clock** when setting `iat`/`exp` and avoid letting clock skew extend tokens unnecessarily. Apply key/JWKS algorithm rules with verified security libraries.

### 14.2. Default Scopes Must Be Small and Explicit

If a client **omits `scope`**, RFC 6749 allows the AS to apply defined default scopes or reject per policy. Never pick `*` or `admin` as a default.

An appropriate default must:

- Be explicitly registered per client/grant.
- Never silently add dangerous resources.
- Exclude hard-to-revoke privileges when unneeded.
- Be tested for both requests with scopes and requests missing scopes.

## 15. End-to-End Example: Requesting Broad, Issuing Narrow

The `orders-portal` app is only permitted to read orders at Orders API on the overview screen.

### 15.1. Client Requests Broad Permissions

```text
Client: orders-portal
Resource: https://orders-api.example.com
Requested scopes:
    orders:read
    orders:write
    payments:refund
```

AS policy:

```text
Registered client allowed scopes:
    orders:read
    orders:write

User current permissions:
    orders:read

Approval/context:
    list-view screen only, no write approval
```

The AS may **deny the request** or **grant a narrower scope** per policy; assume in this scenario the profile permits narrowing.

### 15.2. AS Issues a Token With Only `orders:read`

Example token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<signed_or_opaque_access_token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

The AS must store/embed the Orders API audience and corresponding constraints, even if the access token is opaque so the client cannot inspect claims. Because the scope **differs from what the client requested**, the response explicitly reports `scope=orders:read`.

The client must:

- Read the `scope` value actually received; never assume refund permission was granted.
- Use the token only with the granted resource.
- Never alter JWT/opaque tokens to inject `orders:write`.
- When opening a feature requiring higher privileges, go through an appropriate authorization flow.

Orders API must still verify `aud`, `iss`, lifetime, scope, token type, and current permissions on the specific order. **Least-privilege token issuance and resource server validation are complementary layers, not substitutes.**

### 15.3. What Happens When a User's Permissions Change?

Suppose a user had `orders:write` when the token was issued, and then that role is revoked. Claims inside an already-issued JWT **do not update automatically**.

For sensitive write operations, the API needs to check current permissions or revocation status per policy. The AS must also check live permission sources on **subsequent token issuances**, including refreshes. **Short TTLs shrink the stale-token window**, but do not guarantee instant revocation.

## 16. Token Issuance and Lifecycle Management

"Least privilege" does not end when returning the token. You must manage **post-issuance** as well:

1. **Issuance:** constrain scope, resource, claims, lifetime, and token type.
2. **Distribution:** return credentials only over secure channels; `Cache-Control: no-store` on token responses per protocol requirements.
3. **Storage:** client stores tokens in a location matching its threat model; never put them in URLs, logs, or telemetry.
4. **Usage:** resource server verifies tokens and permissions on every request.
5. **Refresh:** AS re-evaluates grant/client/policy and prevents unauthorized expansion.
6. **Revocation/logout:** provide mechanisms to terminate tokens/sessions aligned with timing goals.
7. **Monitoring:** detect tokens used at the wrong resource, abnormal scope denials, refresh reuse, and theft indicators.

```mermaid
flowchart TD
    A["Client requests scopes + resource"] --> B["AS authenticates client/grant and evaluates permissions"]
    B --> C{"Are requested permissions allowed?"}
    C -- "No" --> D["Deny or narrow per policy"]
    C -- "Yes" --> E["Determine audience, TTL, claims, key bindings"]
    D --> F{"Can a narrower set be issued?"}
    F -- "No" --> G["Return appropriate OAuth error"]
    F -- "Yes" --> E
    E --> H["Issue least-privilege access token"]
    H --> I["Client presents token to API"]
    I --> J["RS verifies token + scope + data permissions"]
    J --> K["Allow or deny"]
```

For browser applications, a **backend-for-frontend (BFF)** architecture can hold OAuth tokens on the backend and use session cookies in the browser to limit token exposure via JavaScript. A BFF structure does not exempt the system from restricting scopes, audiences, session duration, CSRF, resource permissions, and revocation.

## 17. Common Security Mistakes When Issuing Tokens

| Mistake | Consequence | Fix |
| --- | --- | --- |
| AS issues every scope sent by client | Unneeded or out-of-policy privileges | Enforce client, grant, subject, and consent/policy allowlists |
| Default scope is `admin` or `*` | Over-privileged token from the start | Small, explicitly defined defaults per client |
| Issue shared tokens for every API | Leaked token can be tried across multiple services | Constrain resource/audience; prefer dedicated tokens |
| Ignore `resource` or copy blindly without verifying | Client hits wrong audience / blurred token boundaries | Validate resources and map per AS/RS contract |
| Access token lives too long | Copied token remains usable long after exposure | Risk-appropriate TTL, revocation, and state checks |
| Issue refresh tokens to every client | Expands persistence of unauthorized access | Issue only when needed and eligible; rotate/sender-constrain when appropriate |
| Refresh issues broader scope than original grant | Self-escalating privileges during refresh | Bind refresh to approved scopes/resources/consent and policy |
| JWT embeds full user profile | Data leaks from readable payload | Issue only minimal claims needed by the RS |
| Issue token without proper grant auth/authz | Code/grant abuse | Verify client, PKCE/redirect URI/grant per flow |
| Treat consent as equivalent to all live permissions | Using revoked privileges | Combine consent with current permissions/policies |
| Trust client-declared tenant/role/amount | Issuing tokens with forged data rights | Validate via trusted server-side sources |
| Skip resource server validation because "AS issued properly" | Wrong-audience or expired tokens still work | RS independently verifies token and data permissions |
| Issue DPoP/mTLS token yet RS skips proof | Sender-constraining loses effect | Verify bound key/certificate upon usage |
| Log access/refresh tokens for debugging | Credentials leak via logs | Redact tokens; use request IDs and minimal metadata |

## 18. Authorization Server Test Matrix

Assume `orders-portal` is registered at the AS for Orders API and at most `orders:read`, `orders:write`. Financial administration belongs to a different client. The following cases must test **issuance decisions, responses, metadata/tokens, and API consumption paths**.

| Scenario | Expected Result | What It Proves |
| --- | --- | --- |
| Client requests `orders:read`, user can read | Issue `orders:read`, right audience | Basic least privilege |
| Client requests `payments:refund` outside registration | Deny or withhold per policy | Client cannot expand scopes itself |
| User only has read access; client requests `orders:write` | Do not issue write privilege | Current user permissions cap grant |
| Consent denies sensitive scope | Do not issue denied privilege | Consent/policy respected |
| Client omits `scope` | Minimal default or deny per policy | Never default to broad scopes |
| Client requests Payments API resource | Do not issue token for unauthorized resource | Audience restriction |
| Client can use two APIs | Two separate tokens or multi-audience with clear policy | Controlled acceptance surface |
| Client requests TTL longer than policy | TTL does not exceed AS limit | Bounded validity window |
| Request includes unnecessary profile attributes | Token does not embed excess info | Data minimization |
| Public client wants refresh token lacking protection policy | Deny or require appropriate safeguard | No default long-lived access |
| Refresh token only for Orders API requests Payments API | Deny unauthorized expansion | Refresh cannot expand resource/scope |
| User locked prior to refresh | Deny new issuance per policy | Permission freshness at AS |
| Token with `aud=Orders` presented at Payments | Payments denies | RS enforces audience |
| Access token has right audience yet lacks `orders:write` | API denies write action | Cannot exceed granted scope |
| Token has wrong issuer/signature/expired | API denies | Token issuance doesn't replace validation |
| Token revoked within validity window | RS responds per committed revocation mechanism | Permission termination verified |
| Sender-constrained token missing proof | API denies | No downgrade to bearer |
| Multiple refresh requests using same rotated token | React per reuse detection policy | Mitigates refresh token replay |

### 18.1. Testing Denial Behavior and Returned Granted Scopes

For a valid token response with **narrowed scopes**, confirm:

- The `scope` field **accurately** reflects the actually granted privileges when different from the request.
- The client does not continue calling features requiring denied scopes.
- The API independently verifies the received scope rather than trusting the UI.
- No sensitive permissions are "hidden" inside tokens, introspection metadata, or downstream policies.

For denied requests, check error codes and delivery points per OAuth 2.0. Never assume every error returns HTTP 401; for instance, an `invalid_scope` error at the token endpoint can return `400` per RFC 6749. `invalid_client` has different rules when client authentication fails.

## 19. Operations, Monitoring, and Incident Response

Token issuance policies need monitoring using **secret-free data**:

- Token issuance counts by **client, grant type, resource, granted scope, TTL band**.
- Unusual spikes in denied or narrowed scope/resource requests.
- Issuance of tokens for audiences outside expected configuration.
- Refresh frequency, refresh token reuse, `invalid_grant` errors, and session changes.
- Role elevation/revocation events, client registration changes, and revocation propagation times.
- Comparing scope distributions before/after policy rollouts to detect broader-than-intended tokens.

**Never log** full `access_token`, `refresh_token`, ID tokens, client secrets, authorization codes, `Authorization` headers, or unnecessary personal claims. Use `requestId`, timestamps, client/resource IDs, and protected policy decisions for investigation.

When over-privileged token issuance is discovered:

1. Identify affected clients/grants/resources and close the faulty issuance path.
2. Restrict or revoke related tokens/sessions within architectural capabilities.
3. Assess which APIs the tokens were used at, using secret-redacted logs.
4. Fix the policy; add regression tests for scope/audience/TTL.
5. Consider PoP binding, shorter lifetimes, and improved live permission checks to reduce incident impact.

## 20. Least-Privilege Token Issuance Checklist

1. **Purpose:** What specific feature does the client need the token for right now?
2. **Client/grant:** Is the client registered, authenticated, and allowed to use this grant?
3. **Subject/workload:** Do the issued permissions represent a user or a service?
4. **Scope:** Are there any scopes not genuinely needed for the feature, or exceeding authorization/policy?
5. **Resource/audience:** Is the token targeted only at a defined API/resource group?
6. **Claims:** Is any personal data, role, or metadata unnecessary for the RS?
7. **TTL:** Does token lifetime fit the risk and client/resource/grant limits?
8. **Refresh:** Does the client truly need offline access, and are rotation/sender-constraining/revocation in place if needed?
9. **Consent and risk:** Were sensitive privileges evaluated against policy, consent, and appropriate step-up?
10. **Downstream:** Do downstream service calls use separate tokens with right audience/scope or valid token exchange?
11. **Validation:** Does the RS check issuer, audience, lifetime, token type, scope, and object-level permissions?
12. **Freshness:** When roles/grants/tenants change, does the AS issue new tokens per current rights and does the RS cut off old rights as targeted?
13. **Credential protection:** Are tokens kept out of URLs/logs/telemetry, private keys protected, and PoP verified when used?
14. **Testing:** Are there tests for over-privileged requests, wrong resources, refresh escalation, excessive TTL, narrowed scopes, and revoked tokens?

**Conclusion:** Least-privilege token issuance is **bringing the principle of least privilege directly into the authorization server's issuance decision**. Clients can propose scopes/resources, yet only the AS decides **which privileges, for whom, at which resource, for how long, and with what data**. Access tokens should bound actions, audiences, lifetimes, and claims; refresh tokens should be issued only when genuinely needed. Layers like consent, live policy checks, DPoP/mTLS, revocation, and token exchange help mitigate risk. Ultimately, the resource server must independently verify tokens and data permissions—because **a least-privilege token** is a necessary condition, not the entirety of a secure authorization system.

## Standard Reference Documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scopes, token issuance, grant types, token responses, and refresh limits.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and requesting tokens for target APIs.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and validating JWT access tokens at resource servers.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** `authorization_details` for fine-grained structured privileges.
- **RFC 8693 — OAuth 2.0 Token Exchange:** requesting new tokens for downstream actors/resources/flows per policy.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** protecting authorization code exchange with PKCE.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bounding privileges, refresh-token replay, and OAuth security hardening practices.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** key-bound access tokens and request proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking credentials per protocol.
- **OpenID Connect Core:** `openid`, ID tokens, `offline_access`, and related OIDC conditions.
