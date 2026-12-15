# Scope Varies by Client

A storefront application, an admin portal, and an order-processing service may all call `orders-api`, yet **should not be granted the same set of permissions**. The customer application needs to read the user's own orders; the reporting service only needs to read authorized data; the admin system may require refund privileges with stricter controls. In OAuth 2.0, **scope** is a way for the authorization server to express the permission boundary granted to an access token. This boundary can **vary by client**.

Within the **Scope** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains why a requested scope is not necessarily granted, why different clients receive different scope sets, and how the resource server must use scopes during authentication and authorization with JWT or opaque access tokens. Scenarios involving OAuth 2.0/OpenID Connect (OIDC), access tokens, refresh tokens, audience, storage, revocation, and theft/replay risks are also placed within the same trust model.

**Main point:** a client can **request** a set of scopes, the authorization server decides the **granted** set, and the resource server checks the permissions **actually required for the specific action and resource**. A client cannot grant permissions to itself by adding strings to the `scope` parameter.

## 1. What Is Scope in OAuth 2.0?

Under OAuth 2.0, scope is a set of string values representing the access boundary requested or granted for an access token. Scope naming and meaning are jointly defined by the authorization server and resource server under an integration contract.

For example, an order management API might define:

| Example Scope | Functional Permission Represented | What Must Still Be Checked at the API |
| --- | --- | --- |
| `orders:read` | Permitted to request reading order data | Order owner, tenant, which data fields may be viewed |
| `orders:create` | Permitted to request creating orders | Who may create, quotas, products, and customer status |
| `orders:cancel` | Permitted to request canceling orders | Order status, cancellation window, ownership |
| `orders:refund` | Permitted to request issuing refunds | Business role, limits, approvals, payment status |

These names **are only system-defined examples**, not a standard OAuth scope set. They must maintain **stable semantics** within the same API and token-issuance contract. If the same string `orders:refund` means "read refunds" for client A yet "execute refunds" for client B, developers will easily misconfigure access. Instead of changing a string's meaning by client, keep actions unambiguous and **restrict which clients can receive that scope**.

### 1.1. Scope Syntax

In OAuth 2.0, the `scope` parameter is a **space-delimited** list of values, where values are case-sensitive strings per contract.

```text
scope=orders:read orders:create
```

When included in a URL or form request, this list must be encoded properly:

```text
scope=orders%3Aread%20orders%3Acreate
```

In a JWT access token, the `scope` claim is usually **a space-delimited string** per the applied profile (e.g., RFC 9068). Some systems use a custom claim like an array-typed `scp`, yet the RS must handle it **according to the issuer's actual contract**, rather than guessing claim names/types or treating every `permissions` array as equivalent to `scope`.

Do not check scope using substring matching:

```java
// Wrong: "orders:read" is a substring of "orders:read:all".
if (scopeString.contains("orders:read")) {
    allow();
}
```

After **verifying the token**, the validator must parse scope into a **set of values** and perform exact comparison, avoiding bugs where `read` falsely matches `read:all` or case sensitivity is ignored.

## 2. Requested Scope, Client-Allowed Scope, and Actually Granted Scope

Three distinct permission sets must be separated:

1. **Requested scopes** — the set the client sends in the authorization request or token request.
2. **Allowed scopes** — the maximum set the authorization server permits that client to request per client registration, grant type, resource/audience, and policy.
3. **Granted scopes** — the set the authorization server actually grants for the authorization/token after evaluating resource owner permissions, consent, risk, current entitlements, and specific policies.

Under a simple model, the issuance outcome typically satisfies:

```text
GrantedScopes ⊆ RequestedScopes ∩ ClientAllowedScopes ∩
                ResourceOwnerAllowedScopes ∩ ResourcePolicyScopes
```

This expression is a **teaching model**, not a mandatory OAuth algorithm. If a client **omits `scope`**, the authorization server may apply default scopes per policy or reject; never assume `RequestedScopes = all`. With `client_credentials` where no resource owner directly authorizes, the `ResourceOwnerAllowedScopes` condition is replaced by **the client/service's permissions**.

Example:

```text
Client: partner-reporting
Requested:         {orders:read, orders:refund}
ClientAllowed:     {orders:read}
OwnerGranted:      {orders:read, orders:refund}
ResourcePermitted: {orders:read, orders:refund}
Outcome:           {orders:read} (or rejected, depending on AS policy)
```

In this case, even if the user consents to "refund," that **does not help** the partner client exceed its registration limit. The AS should grant only the permitted scope or reject the invalid request per policy.

Under OAuth 2.0, when the granted scope **differs from what the client requested**, a successful response from the token endpoint must indicate the granted scope via the `scope` parameter. The client must **read the actual outcome** rather than assuming the AS granted every requested scope.

## 3. Why Does Scope Vary by Client?

A **client** is an application or service using OAuth. Each client typically has a `client_id`, a set of allowed grant types, redirect URIs (if applicable), client type, target resources/audiences, and its own maximum permissions.

Suppose a system has three clients:

| Client | Characteristics | Scopes the AS Might Allow Requesting | Additional Business Conditions |
| --- | --- | --- | --- |
| `shop-spa` | Public client running in browser, representing the user | `orders:read`, `orders:create` | Operate only on the user's own orders; authorization code + PKCE |
| `partner-reporting` | Partner confidential web/backend accessing delegated data | `orders:read` | Consent, partner tenant, and data-sharing policy |
| `finance-batch` | Confidential service using `client_credentials` | `orders:read`, `orders:refund` if organization permits | Service principal permissions, system limits, and transaction controls |

Each client may request the same `orders:read`, yet the **actual object boundary** still differs: `shop-spa` can only view the user's orders; `partner-reporting` only views orders under the partner agreement; `finance-batch` accesses only the configured service boundary.

Those constraints usually **cannot be fully encoded in a single scope**. The resource server must check principal, owner, tenant, resource state, and business policies.

### 3.1. Public Clients and Confidential Clients

- **Public clients** such as SPAs or mobile apps cannot safely keep a `client_secret` embedded in JavaScript/mobile binaries. The client still has a `client_id`, yet that is **not a secret credential**. With the authorization code flow, use **PKCE** and appropriate flow protections.
- **Confidential clients** such as backends with secure secret storage can authenticate with the AS via supported methods, e.g., secret or private-key JWT. However, **being confidential does not automatically mean broad scopes**; permissions are still decided by the AS.
- **Machine-to-machine clients** typically use `client_credentials`. Tokens represent the client/service principal rather than meaning a human user just consented on a consent screen.

Do not grant `orders:refund` to an SPA since an SPA cannot protect a secret well, yet also do not conclude that **every confidential client is permitted to issue refunds**. Public/confidential classification concerns authentication capability and credential protection; **scope-issuance policy** is a separate authorization decision.

### 3.2. A Client Registered for a Permission Does Not Mean Every Request Gets Granted

Even if the AS configures `partner-reporting` to be eligible to request `orders:read`, the user may not be allowed to share certain tenants, or the AS may require ungranted consent. In some flows, the AS rejects if conditions are unmet; in others, it may grant a **smaller scope set** per policy.

Crucially, *maximum allowed scopes per client* is only a **permission ceiling**. On every request, the AS must still evaluate the user/principal, resource, grant, risk, and consent status.

## 4. Trust Model: Client Requests, Authorization Server Decides

In OAuth 2.0, an access token passes through three roles:

| Component | What Can It Do? | What Must It Never Decide on Its Own? |
| --- | --- | --- |
| **Client** | Choose scopes to request for needed features; present access token to API | Cannot turn requested scopes into granted scopes or edit token claims to escalate privileges |
| **Authorization Server (AS)** | Authenticate client per client type, validate grant and policy, issue tokens with proper scope/audience | Should not grant scopes exceeding client or authorizing principal permissions |
| **Resource Server (RS)** | Verify access token, check scope and resource permissions at execution time | Must not trust `scope`, `client_id`, or `user_id` self-declared in body/headers by the client |

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client (shop-spa)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)

    U->>C: Click "View orders"
    C->>AS: Authorization request (scope=openid orders:read, PKCE, state...)
    AS->>AS: Verify client, user, grant, consent, policy
    AS-->>C: Authorization code
    C->>AS: POST /token (code, code_verifier)
    AS-->>C: Access token with granted scope=orders:read
    C->>RS: GET /orders/42 (Bearer access token)
    RS->>RS: Verify token, audience, scope, and owner/tenant
    RS-->>C: 200 if authorized; otherwise 401/403
```

In an authorization code flow with OIDC, `openid` is a scope requesting OIDC identity services; `orders:read` is a resource scope defined by the application system. Whether the token response includes an ID token or which access token is returned depends on the flow and granted permissions. **The ID token has an audience intended for the client**, not a token for calling `orders-api`.

### 4.1. Why Not Trust a `scope` Parameter in an API Call Request?

Suppose a client sends:

```http
DELETE /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
X-Requested-Scope: orders:refund
```

The RS **must not** use `X-Requested-Scope` to decide permissions. This header is merely caller-supplied input. The RS must obtain scopes from the **verified access token** or trusted introspection metadata, then match against the action and resource.

Similarly, `client_id` in an authorization request is a public identifier; it does not prove a public client is the genuine application or holds a secret. The AS must apply appropriate bindings for the grant, client registration, PKCE, redirect URI, and client authentication per client type.

## 5. How Is a Scoped Access Token Represented?

A **JWT access token** following an agreed profile might contain:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "client_id": "shop-spa",
  "scope": "orders:read orders:create",
  "iat": 1893456000,
  "exp": 1893459600
}
```

This is an **illustrative payload**, lacking a JOSE header/signature; timestamps are purely examples. For JWT access tokens under RFC 9068, the full profile must be followed (including proper `typ` header and required claims). Do not treat a JSON string as a verified token.

At the RS:

1. Verify the token was issued by a **trusted issuer**, via configured signature and keys/algorithms, or through the designed mechanism.
2. Check **`aud` targets `orders-api`**, `exp`, `nbf` if present, token type/profile, and sender-constrained token bindings if applicable.
3. Parse the `scope` claim with the right **data type and semantics** per the issuer–RS contract.
4. Perform exact comparison against scopes required for the endpoint/action.
5. Check `sub` or service principal, tenant, owner, state, and business rules on the resource.

**Signed JWTs do not encrypt the payload**; Base64URL decoding only reads it and does not prove a valid signature. Scopes and other claims can be forged in fake token strings; the RS must trust them only after verification.

With **opaque access tokens**, the RS does not parse the string's contents. The AS can provide granted scopes via **token introspection** (RFC 7662), along with `active` status and agreed attributes. The RS must authenticate when calling the introspection endpoint, use a protected connection, and verify audience and corresponding permissions. `active=true` does not mean the API permits every action.

### 5.1. Scope Is a Necessary Condition, Not the Final Authorization Decision

For example, user `user-123` has an access token carrying `orders:read`. Request:

```text
GET /orders/42
```

If order 42 belongs to `user-456` or another tenant, the RS must still **deny**. Skipping resource checks creates a *Broken Object Level Authorization* (BOLA/IDOR) vulnerability.

A policy might state:

```text
allowReadOrder =
    valid_access_token
    AND token.audience contains "orders-api"
    AND token.scopes contains_exactly_member "orders:read"
    AND subject_is_allowed_on_requested_tenant
    AND (order.owner_id == subject_id OR approved_delegation_exists)
    AND order.visibility_policy_allows_read
```

For `client_credentials`, `sub`/principal may be a **service** identifier rather than an end-user. In that case, ownership rules must apply to the service principal or properly delegated permissions; never silently map a service to an arbitrary user.

## 6. Audience and Resource: Same Scope May Not Work Across All APIs

If a system has `orders-api` and `billing-api`, both might use the `read` scope string by historical convention. Yet **scope does not prove which API the token was issued for**. Therefore:

- **`scope`** represents the action/permission boundary.
- **`aud`** or resource indicator represents the intended resource server/token audience per contract.
- **`client_id`** identifies the client associated with the grant/token per profile, not a substitute for audience.

Example:

```json
{
  "iss": "https://auth.example.test",
  "aud": "orders-api",
  "client_id": "shop-spa",
  "scope": "orders:read"
}
```

**`billing-api` must not accept this token** if the audience is not intended for billing, even if billing has a data-reading endpoint.

OAuth 2.0 provides **resource indicators** (RFC 8707) so clients can specify the target resource in token requests when supported by the AS:

```text
resource=https://api.example.test/orders
scope=orders:read
```

The `resource` value is interpreted by the AS into a target resource/audience per configuration. **A client sending `resource` does not guarantee the AS will issue a token for that resource**; the AS must still check the client and policy. If an access token has multiple permitted audiences, each RS must still enforce its own scopes and policies to prevent one system's token from being abused in another.

In microservice architectures, never **blindly forward** an access token issued for service A to service B. If B is not in the audience, B must reject it. When B needs to act on behalf of a user, use an appropriate delegation/token-exchange design supported by the AS that preserves permission limits.

## 7. Consent, User Scopes, and OIDC Scopes

In **delegated authorization** flows (a client acting on behalf of a resource owner), the AS may ask the user to consent to sharing certain permissions with the client. Yet **consent is not the sole source deciding scope**:

- The user may decline part of the scopes; the AS may grant a smaller set or withhold tokens depending on policy.
- The user **cannot grant permissions they do not hold**. A regular user cannot consent to allow a client to issue refunds if the user themselves is not permitted.
- The AS might skip showing consent on every login, depending on design, client relationship, stored consent, and policy.
- In `client_credentials`, there is no interactive user consent step in that grant; permissions are determined for the client/service.

### 7.1. OIDC Scopes Are Not Business API Scopes

OIDC defines standard scopes such as:

| OIDC Scope | Purpose | Must NOT Be Inferred |
| --- | --- | --- |
| `openid` | Requests OIDC authentication service and ID token per flow | Permission to read all API resources |
| `profile` | Requests user profile claims per OIDC | Permission to edit profiles in the application |
| `email` | Requests email-related claims per OIDC | User has permission to use email as an admin account |
| `address` | Requests address claims per OIDC | Permission to read all addresses in business data |
| `phone` | Requests phone number claims per OIDC | Permission to change phone numbers or send SMS |
| `offline_access` | Requests access when user is absent, usually tied to refresh token issuance under OIDC conditions | AS is guaranteed to issue a refresh token or unlimited API rights |

`openid profile email` is an identity/claim request to the OP, **not a substitute** for `orders:read` in an `orders-api` access token. The ID token is still issued to the **client/RP**, never placed in `Authorization: Bearer` sent to an API as an access token.

In particular, the `offline_access` scope is not a way to "force" the AS to issue a refresh token; the AS still evaluates consent, grant, client type, and policy. Having a refresh token does not expand permissions beyond what the AS allows.

## 8. Scopes Change When Users, Clients, or Circumstances Change

Scopes can differ at **two levels**: (a) registered limits per client and (b) the actual scope decided by the AS at each token issuance.

### 8.1. Client Permission Configuration Changes

Suppose initially `partner-reporting` only has `orders:read`. After a new contract, the AS administrator updates the client policy to additionally allow `orders:export`. This **does not automatically add** `orders:export` to already-issued access tokens; the client must run an appropriate OAuth flow to obtain a token with the new permission if the AS approves.

Conversely, when `orders:export` is removed from client registration, **already-issued JWTs** may still contain that scope until expiration if the RS only validates tokens offline. For permissions needing rapid revocation, appropriate mechanisms such as short TTL, current permission lookups, denylists, or introspection/revocation per architecture are needed.

### 8.2. User or Consent Changes

A user might lose manager privileges after an access token is issued. A token containing `orders:refund` does not mean that permission lasts forever; the RS needs a policy defining how far stale claims are tolerated and how fast permission updates propagate.

**Revoking consent** typically must be handled by the AS alongside related grants/refresh tokens per policy; that does not guarantee every JWT access token stored on a client will be rejected immediately by every RS without additional state mechanisms.

### 8.3. Context-Restricted Scopes

In some systems, the AS also weighs risk, device, shift, or fresh authentication tier when issuing scopes. For example, `orders:refund` is granted only after **step-up authentication**.

However, remember:

- Scopes inside a token usually reflect **decisions at issuance time**.
- Current business conditions such as transaction amount, tenant, or execution time may have changed.
- The RP can request OIDC `max_age`/`acr_values` and verify `auth_time` and `acr` in the ID token for the client; if an API needs assurance, use a mechanism that **reliably conveys information** via the AS/access token/introspection or PDP.

**Never use an ID token instead of an access token**, and do not treat `amr=["pwd","otp"]` as sufficient proof to issue a refund if policy still requires business permissions and ownership.

## 9. Downscoping: Granting Only the Least Privilege Needed

The **least privilege** principle suggests clients request only scopes needed for the current operation. An application may need `orders:read` when the user opens the history page, yet request `orders:create` only in the checkout flow if the design calls for it.

Benefits:

- Reduces impact if an access token is leaked.
- Makes consent clearer to users.
- Reduces the chance a client uses one broad access token across unrelated features.
- Enables the AS/RS to apply distinct policies per action and resource.

**Downscoping** means requesting or issuing a new token with a **narrower** scope than the client/grant is permitted; exact mechanisms depend on the OAuth grant/AS and supported profile. Not every AS exposes a dedicated downscope endpoint.

In OAuth 2.0, when using a refresh token to request a new access token, the client **must not request a scope broader than the original grant**, and the AS must enforce the corresponding limit. A refresh token can obtain a narrower-scoped token per policy, yet **is not a privilege-escalation path** when the user/client lacks a new grant.

Example:

```text
Existing grant:      {orders:read, orders:create}
Refresh request:     scope=orders:read
Can be granted:      {orders:read}

Refresh request:     scope=orders:refund
Invalid if this scope is outside the grant/not permitted
```

Whether the AS rejects or returns a specific error depends on policy and scenario, yet **it must never expand the grant against OAuth rules**.

### 9.1. Broad Scopes Should Not Be Used as "Backup Permissions"

An anti-pattern is requesting `admin:*` at login "just to make sure every feature works." If that token is stolen, an attacker can attempt many more operations. Overly broad scopes also make resource restriction and auditing harder.

Design scopes with clear business meaning, granular enough to support least privilege, without abusing thousands of per-record scopes. Per-record/tenant permissions are usually better suited to **resource policies, ABAC/RBAC, or ownership relationships** rather than creating a scope for every order ID.

## 10. Example Client-Based Scope Issuance Flow

Suppose the AS stores illustrative policy configuration:

```yaml
# Pseudoconfiguration, not a standard OAuth config file
clients:
  shop-spa:
    type: public
    grants: [authorization_code]
    require_pkce: true
    allowed_resources: [orders-api]
    allowed_scopes: [openid, orders:read, orders:create]

  partner-reporting:
    type: confidential
    grants: [authorization_code]
    allowed_resources: [orders-api]
    allowed_scopes: [openid, orders:read]
    require_delegated_consent: true

  finance-batch:
    type: confidential
    grants: [client_credentials]
    allowed_resources: [orders-api]
    allowed_scopes: [orders:read, orders:refund]
    require_service_policy: true
```

The AS can resolve a request with conceptual logic:

```java
// Pseudocode: data types/services are illustrative.
TokenGrant grantScopes(
    RegisteredClient client,
    OAuthGrant grant,
    Set<String> requested,
    Resource audience
) {
    verifyGrantAllowed(client, grant);
    verifyClientAuthenticationOrPkce(client, grant);
    verifyAllowedResource(client, audience);

    Set<String> requestedOrDefault =
        requested.isEmpty()
            ? scopePolicy.defaultScopesFor(client, grant, audience)
            : requested;

    if (!client.allowedScopes().containsAll(requestedOrDefault)) {
        // An AS may reject instead of auto-reducing scopes.
        throw invalidScope();
    }

    Set<String> permitted =
        scopePolicy.permittedForPrincipal(client, grant, audience);
    Set<String> consented =
        consentPolicy.grantedOrNotRequired(client, grant, audience);

    Set<String> granted = intersect(
        requestedOrDefault, permitted, consented
    );
    if (granted.isEmpty() && policyRequiresScope()) {
        throw invalidScope();
    }
    return tokenIssuer.issue(
        client, grant, audience, granted, policyBasedLifetime()
    );
}
```

This snippet only illustrates **responsibility order and permission-limiting principles**. In real deployments, confidential client authentication, authorization code/PKCE, consent, token binding, and grant validation must be handled by a tested OAuth/AS framework; never use pseudocode as a production implementation.

AS policy must also record **why a client did not receive a scope**: unregistered, user declined, wrong grant, wrong resource, unmet authentication conditions, or organizational policy. Internally log audits with needed metadata, without logging raw authorization codes, access tokens, or refresh tokens.

## 11. How Does the Resource Server Enforce Scope?

The RS must decide based on the **actually verified token**, independent of the scope parameter the client originally requested.

Hypothetical Java API example assuming an `AccessTokenVerifier` preconfigured to check issuer, audience, token type, and expiry. Classes below are pseudocode, not a specific library's API:

```java
Response getOrder(String rawBearerToken, String orderId) {
    VerifiedAccessToken token = verifier.verify(
        rawBearerToken,
        "https://auth.example.test",
        "orders-api"
    );

    // Token verifier already parsed the scope string into an exact set of values.
    if (!token.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }

    Order order = ordersRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }

    // Prevent BOLA/IDOR: scope does not decide owner/tenant.
    if (!token.tenantId().equals(order.tenantId())) {
        return forbidden("cross_tenant");
    }
    if (!authorizationPolicy.canReadOrder(
            token.subject(), token.clientId(), order)) {
        return forbidden("not_authorized_for_resource");
    }

    return ok(order);
}
```

**Note:** the example assumes a user-delegated token with tenant from a verified source. `client_credentials` tokens require dedicated principal policies. Never trust `tenantId` from query/body if clients can modify it.

With bearer tokens, when a valid token is missing, the RS typically returns **401 Unauthorized** with an appropriate `WWW-Authenticate` header; when the token is valid yet lacks the needed scope, return **403 Forbidden** and optionally `insufficient_scope` metadata per RFC 6750. Returning 404 to hide resource existence is a specific policy choice.

### 11.1. Can an API Gateway Enforce Instead of the RS?

A gateway can validate issuer/audience/scope at the outer layer, yet the business layer must still protect **object-level permissions**. If the gateway forwards authentication results to the service via headers, the RS may trust those headers only when transport, origin, hop stripping, mTLS, and network policies guarantee clients cannot spoof them and validation responsibilities are explicitly designed.

Never blindly trust `X-Scopes: orders:refund` in requests coming from the Internet. Likewise, never rely solely on hiding buttons in the UI since clients can call APIs directly.

## 12. Scope, Refresh Tokens, and Permission Revocation

A JWT access token can remain valid after the AS removes `orders:refund` from a client. Distinguish:

| Change | What Happens? | Mechanism to Reflect Current Permissions |
| --- | --- | --- |
| Client can no longer request `orders:refund` | AS should no longer issue that permission | Update client policy, enforce on next token issuance |
| User loses refund permission | Old token may still carry granted scope | Dynamic permission check at RS, short TTL, introspection/denylist if needed |
| Refresh token is revoked | Client cannot use that refresh token for new tokens | AS enforces token revocation/rotation per policy |
| JWT access token is stolen | Attacker can attempt to use it while valid | Protect storage, HTTPS, TTL, revocation/additional state, mTLS/DPoP where appropriate |
| Opaque token marked inactive by AS | RS can detect via introspection | Introspection cache must be short enough and have risk-based invalidation |

A **refresh token** is used at the authorization server to obtain new access tokens; never send refresh tokens to business APIs. Having a refresh token does not mean the client can always obtain tokens carrying every originally requested scope: the AS must check grant, client, and current permissions upon re-issuance.

When using **refresh token rotation**, the old refresh token is invalidated after a successful exchange; reuse detection helps spot stolen tokens. Rotation **does not automatically** narrow scopes in existing access tokens or replace RS authorization checks.

## 13. Scope Security When Tokens Are Stolen or Replayed

Narrow scopes help **minimize impact** if a token leaks, yet do not prevent an attacker from **using that narrow permission itself**.

For example, a leaked token with only `orders:read` will struggle to call endpoints requiring `orders:refund` if the RS checks properly. However, the attacker can still try reading orders within the token's permitted scope. Therefore:

- Use HTTPS; never put bearer tokens in URLs, logs, analytics, or inappropriate client storage.
- For public clients, consider secure token/session flows, XSS defenses, and backend-for-frontend where appropriate; never embed client secrets in SPAs.
- Limit lifetime; consider **sender-constrained tokens** such as mTLS or DPoP to reduce stolen token usability when supported by profile/infrastructure.
- Verify `iss`, `aud`, token type, scope, and expiry at the RS. JWT signatures do not keep token contents secret; avoid placing unnecessary sensitive data in claims.
- Monitor anomalies and maintain revocation/session management commensurate with risk. Stolen tokens can be replayed before expiration; **scope is not a replay protection mechanism**.

Adding `"scope": "orders:refund"` to a JWT payload on the client side grants no new permissions, because the signature becomes invalid. If the RS only Base64URL-decodes without verifying signatures, **all scope limits can be bypassed** with forged tokens.

## 14. Common Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Client sends `scope=admin` and AS always grants it | Client self-escalates privileges | AS checks allowed/granted scopes by client, grant, and principal |
| AS treats every confidential client as having admin rights | Client has secret yet over-reaches | Separate client authentication from authorization |
| Frontend hides cancel button without API scope/owner checks | Users call endpoint directly | RS checks token and resource permissions |
| RS compares scopes using `contains()` on string | `read` falsely matches `read:all` | Parse into set and match exact values |
| RS checks only scope without checking `aud` | Tokens from other APIs are accepted | Enforce audience verification for the RS |
| RS checks only scope without checking tenant/owner | BOLA/IDOR, reading others' data | Per-resource authorization with verified principal |
| Treating requested scope as granted scope | Performs actions not approved by AS | Read response scopes and verified access token |
| Using `openid profile` ID token to call APIs | Wrong token purpose and audience | Use access tokens intended for RS; ID token is for RP only |
| Coercing `scp`/`scope` claim types without a contract | Misinterpreting permissions across issuers/profiles | Strict schema and validator per token profile |
| Refresh request asks for scopes outside grant | Privilege escalation via refresh token | AS constrains refresh scope per grant and policy |
| Removing scope from client yet trusting old JWTs forever | Revoked permissions go unreflected | TTL, introspection, denylist, or dynamic permission check |
| Using scope as proof of fresh authentication/MFA | Confuses authorization with authentication assurance | Add step-up policy and trusted evidence |
| Treating `client_credentials` token as user token | Service rights wrongly mapped to human user | Service principal policy; explicit delegation if user involved |
| Putting bearer tokens in URLs to debug scopes | Token exposed in logs/history/referrer | Use safe observability channels, never log raw tokens |

## 15. Suggested Test Suite

| Case | Expectation |
| --- | --- |
| `shop-spa` requests `orders:read` | AS grants if user/grant/policy permit |
| `shop-spa` requests `orders:refund` outside allowed scopes | AS rejects or withholds that scope per policy |
| `partner-reporting` requests `orders:read` without sufficient consent | Do not grant outside delegation policy |
| `finance-batch` requests `orders:refund` via `client_credentials` | Grant only if service permissions and client registration permit |
| Client omits `scope` | Apply clear default scope or reject per AS policy |
| AS grants smaller scope set than requested | Client recognizes actual granted scope; does not assume dropped scopes exist |
| Token has `orders:read:all` while endpoint requires `orders:read` | Must not falsely match via substring |
| Token meant for `orders-api` arrives at `billing-api` | Rejected due to audience |
| Access token has `orders:read` yet accesses another tenant's order | Rejected by resource policy |
| User token used on endpoint allowing only service principal | Rejected per grant/principal policy |
| Service token treated as user `sub` | Rejected or handled per service policy, never impersonates a user |
| JWT signature tampered to add `orders:refund` | Token rejected |
| Inactive opaque token returning `scope` from stale cache | Must not permit access past cache/state policy |
| User permissions revoked while JWT access token remains valid | Enforces defined revocation propagation policy |
| Refresh token requests scopes outside original grant | Must not expand the grant |
| API receives ID token instead of access token | Rejected |
| Token has right scope yet transaction is no longer in an allowed state | Rejected at business layer |

To verify implementation quality, test both **validly signed tokens** from a test issuer and forged/wrong-audience tokens; simultaneously test owner/tenant permissions and policy changes. All examples here are educational models, not a ready-made test suite or specific framework integration.

## 16. Checklist When Designing Scope by Client

1. **Define scopes clearly:** each scope has one stable meaning per API/resource; never reuse the same string with conflicting permissions across clients.
2. **Register client limits:** allowed scopes list tied to client, grant type, resource, client type, and authorization policy.
3. **Separate the sets:** requested, allowed, and granted scopes must be distinct; clients never assume the AS grants everything asked.
4. **Secure OAuth flows:** authorization code + PKCE for public clients; confidential clients authenticate via AS-supported methods; handle redirect URI, state, and nonce where applicable.
5. **Audience matches the API:** scope does not replace resource indicator/audience; RS verifies issuer, audience, token type, and expiry.
6. **Enforcement at the RS:** parse scopes accurately and check owner, tenant, limits, and state on real resources.
7. **Separate OAuth/OIDC:** `openid`/`profile` scopes are not API permissions; ID tokens must never replace access tokens.
8. **Lifecycle and refresh:** new/refreshed tokens cannot expand grants; permission removal, revocation, TTL, and stale-claim handling exist.
9. **Minimize privileges:** request/grant only needed scopes; consider downscoping, token protection, and sender constraints when needed.
10. **Observability and testing:** audit granted/denied scopes per policy without logging raw tokens; test wrong audience, wrong tenant, restricted clients, and changing permissions over time.

## Summary

**Scope varies by client** because each client has a different purpose, grant type, resource, trust level, and maximum permissions. In OAuth 2.0, **the authorization server decides which scopes are granted** after evaluating requested scopes, client registration, principal permissions, consent, and policy; **the resource server verifies the access token and enforces scopes on real resources**. The same scope may be used by multiple clients yet must never become unbounded permission or bypass audience, tenant, owner, and business state checks. Combining least privilege, downscoping, audience binding, token lifecycle controls, and theft/replay defenses limits risk as the number of clients grows.

**References:** RFC 6749 (The OAuth 2.0 Authorization Framework, scope and token response); RFC 6750 (Bearer Token Usage); RFC 7636 (PKCE); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
