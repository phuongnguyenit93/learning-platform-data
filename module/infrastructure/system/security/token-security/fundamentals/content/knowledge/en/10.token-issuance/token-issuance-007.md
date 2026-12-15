# Attaching Permitted Scopes and Audiences

Suppose the application `shop-web` requests an access token to **read orders**. The client sends:

~~~text
scope    = orders:read payments:refund
resource = https://api.example.com/payments
~~~

However, `shop-web` is registered only for Orders API and the user is not authorized to issue refunds. **The Authorization Server must not copy client-sent values straight into the token.** It must check the client, grant, resource, user or service principal, consent, and policy before deciding the **granted scopes** and the **permitted audience** for the token.

If the AS issues an access token with `aud=payments-api` and `scope=payments:refund` merely because the client asked for it, it has granted out-of-policy privileges. The JWT signature may still be cryptographically valid, yet **the issuance decision was wrong**.

This lesson belongs to the **Token issuance** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, focusing on how to attach scopes and audiences when issuing access tokens in OAuth 2.0/OIDC, applicable to both JWT and opaque tokens, along with boundaries around authentication, authorization, refresh tokens, tenants, revocation, and preventing token theft or replay.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **client-requested scope**, **permitted scope**, **actual AS-issued scope**, and **permissions enforced by the Resource Server on a resource**.
2. Distinguish **resource indicator**, **`aud` claim**, and **`client_id`**.
3. Build a token issuance policy based on client registration, grant type, principal, resource, consent, tenant, and risk.
4. Describe how scopes and audiences are attached in Authorization Code + PKCE, Client Credentials, and Refresh Token Grants.
5. Design JWT/opaque access token issuance and re-verification at the Resource Server.
6. Prevent scope escalation, token substitution, overly broad audiences, and cross-API token misuse.
7. Propose a test suite and operational criteria for a secure token issuance system.

## 2. Responsibility Boundaries: Who Requests and Who Decides?

| Component | Responsibility | Trust Boundary |
|---|---|---|
| **OAuth Client** | Sends scope and resource requests to obtain an access token. | Request values are **unapproved input**, never self-granting authority. |
| **Resource Owner / End User** | Authenticates and may approve delegation per the appropriate flow. | Consent cannot override client policy or business entitlements. |
| **Authorization Server (AS)** | Validates client/grant/policy and issues access tokens with chosen scope, audience, and TTL. | Must issue tokens within its authority; never trust client declarations unconditionally. |
| **OpenID Provider (OP)** | Authenticates per OIDC and issues ID tokens to OIDC Clients. | ID tokens do not replace API access tokens. |
| **Resource Server (RS)** | Receives access tokens, verifies issuer, audience, validity, scope, and enforces resource permissions. | A valid token does not prove the request can access every resource. |
| **Policy/Permission Store** | Stores client permissions, scopes, resources, memberships, status, and policies. | Requires integrity protection, freshness, and fail-closed behavior. |

There are two independent decision points:

- **AS at issuance time:** "For **which API** and with **which scopes** may this client/grant/principal receive a token?"
- **RS at usage time:** "Is this access token valid for **this API** and authorized to execute **this specific request**?"

The AS does not necessarily know whether order 42 belongs to the current user or tenant. Thus, the AS issuing `orders:read` still does not replace object-level authorization at Orders API.

## 3. Requested Scope Differs From Granted Scope

**Scope** is a string identifying an authorization boundary per OAuth policy. Examples like `orders:read`, `orders:create`, and `payments:refund` are product-defined, without universal semantics across all APIs.

Processing must distinguish:

| Stage | Example | Meaning |
|---|---|---|
| **Requested scope** | `orders:read orders:create` | Client desires two scopes. |
| **Client allowed scope** | `orders:read orders:create` | Scopes client registration allows requesting for the API. |
| **Grant/principal authorized scope** | `orders:read` | Permissions based on grant, user/consent, and policy in this context. |
| **Issued scope** | `orders:read` | Scope actually issued by the AS and verifiable by the RS after validating the token. |

This model does not mandate four database columns. It prevents the mistake of **assigning `requestedScopes` straight to `issuedScopes`**.

### 3.1. Two Ways to Handle Out-of-Scope Requests

If a client requests `orders:read orders:admin` without permission for `orders:admin`, the AS may:

1. **Deny** due to invalid/out-of-bounds scope, using an appropriate OAuth error code like `invalid_scope`.
2. **Issue a narrower scope** if the grant and policy permit, e.g., only `orders:read`. When the granted scope differs from what the client requested, the token response must reflect the **actual scope** per OAuth 2.0.

There is no rule requiring the AS to always narrow scopes automatically. For sensitive actions, explicit denial can be clearer and safer. What matters is **never over-issuing privileges**.

### 3.2. Scope Is Not Record-Level Permission

A token with `scope=orders:read` does not permit reading:

- Another user's orders.
- Orders belonging to another tenant.
- Orders protected by a separate business policy.
- Any API whose name happens to contain `orders`.

The RS must still verify **subject, tenant, action, resource, state, and policy**. Scopes limit access to a functional category; they do not replace ownership, RBAC, ABAC, or ReBAC.

### 3.3. What If the Client Omits `scope`?

The AS applies a **configured and permitted default scope** or denies per grant/policy. Never treat "no scope specified" as "grant all scopes." For endpoints requiring a specific scope, the Resource Server must reject tokens lacking proof of the appropriate scope.

In OIDC, `openid` activates OpenID Connect context; it is not itself a permission to read orders. `offline_access` relates to requesting offline access per OIDC rules, not permission to call arbitrary APIs.

## 4. Audience: Who Is the Token Actually Intended For?

`aud` (*audience*) identifies **the intended recipient of the token**. In JWTs, it can be a string or an array of strings (RFC 7519). For OAuth access tokens, the recipient is typically the corresponding Resource Server.

~~~text
Issuer:          https://login.example.com
Client ID:       shop-web
Subject:         user-742
Orders audience: orders-api
Payments aud:    payments-api
Requested scope: orders:read
~~~

Claims serve distinct purposes:

| Claim | Represents | Must Not Be Confused With |
|---|---|---|
| `iss` | Token issuer | Client or API receiving the token |
| `sub` | Principal/token subject | Client ID or scope |
| `client_id` | OAuth client bound to the token per profile | Access token recipient |
| `aud` | API/token recipient | Scope or tenant privilege |
| `scope` | Granted scope | Permission over all records |
| `exp` | Expiration timestamp | Unrevoked status |

**A token with `aud=payments-api` must not be accepted at `orders-api`**, even if signed by the same AS and carrying `orders:read`. Conversely, a token with the right `aud` but missing the required scope must not perform the unauthorized action.

### 4.1. Audience Is a Logical Identifier, Not Necessarily an HTTP URL

Suppose a system has:

~~~text
Network endpoint:   https://api.example.com/v2/orders
Resource indicator: https://api.example.com/orders
Token audience:     orders-api
~~~

These three values may differ if the AS and RS agree on the mapping. Changing DNS, hostnames, gateways, or API versions does not necessarily require changing the audience.

Audience validation must rely on **an exact list of declared identifiers**, matched case-sensitively. Avoid `startsWith`, `contains`, or wildcards, as they may accept tokens intended for another resource.

### 4.2. Do Not Issue Arbitrary Audiences From Requests

The AS should verify:

1. Is the requested resource in the catalog of APIs managed by the AS?
2. Are the client and current grant allowed to request that resource?
3. Do the requested scopes belong to that resource?
4. Do principal/consent/policy allow the corresponding permissions?
5. What canonical audience identifier should be issued?

If it cannot be resolved or the client is not allowed to request the resource, the AS must **deny rather than copying the request string into `aud`**.

## 5. Resource Indicators in OAuth 2.0

**RFC 8707 — Resource Indicators for OAuth 2.0** provides the `resource` parameter for clients to specify the target Resource Server across AS-supported grants/endpoints.

Example authorization request (wrapped for readability):

~~~http
GET /authorize?response_type=code&
  client_id=shop-web&
  redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
  scope=openid%20orders%3Aread&
  resource=https%3A%2F%2Fapi.example.com%2Forders&
  state=opaque-state&
  code_challenge=illustrative-s256-challenge&
  code_challenge_method=S256
Host: login.example.com
~~~

`state` and `code_challenge` here are illustrative only; production systems must generate valid random values/PKCE, verify `state`, and use HTTPS. The AS processes:

~~~text
requested resource = https://api.example.com/orders
resolved resource  = orders-api
client registered  = shop-web
permitted scopes   = orders:read, orders:create
requested scopes   = orders:read
issued audience    = orders-api
issued scope       = orders:read
~~~

**`resource` is a request; `aud` is the result of the issuance decision.** The AS may map a `resource` value to a different audience string as long as the contract is clear and secure.

### 5.1. When `resource` Is Absent

The AS can use a **safe, unambiguous** default resource per client/grant, or reject if the target recipient cannot be determined. Never issue an overly broad audience token simply because the client omitted the parameter.

### 5.2. Multiple Resource Indicators

RFC 8707 supports requesting multiple resources in suitable cases. However, multi-audience tokens widen exposure and increase the risk of one API's token being misused at another API. If Orders and Payments have distinct boundaries, **prefer separate tokens per audience** per policy. The AS may reject multi-resource requests; a single token should not default to accessing everything.

## 6. Policy Catalog at the Authorization Server

The AS must combine trusted data, such as:

| Policy Source | Information | Effect |
|---|---|---|
| Client registration | `shop-web` allowed only `authorization_code` and `orders-api` | Blocks requests outside registered grants/resources |
| Resource catalog | `orders-api` supports `orders:read`, `orders:create` | Defines accurate scope namespaces and audiences |
| Grant context | Validated authorization code, consent, or granted rights | Bounds scope to actual grant |
| Subject/user policy | `user-742` can only view orders in tenant Beta | Restricts privileges per user/context |
| Service policy | `orders-worker` runs syncs, no end user | Issues privileges under service principal |
| Session/security state | MFA, disabled client, expired session, risk level | May require step-up, deny, or shorten TTL |
| Token profile | JWT `at+jwt` or opaque + introspection | Determines format/claims/validation method |
| Grant/refresh store | Granted grant scopes/resources, status, and rotation | Prevents refreshes from expanding beyond the grant |

Example **descriptive policy**, not a configuration meant to be loaded directly into a product:

~~~yaml
authorizationServer:
  issuer: https://login.example.com

  resources:
    orders-api:
      resourceIndicator: https://api.example.com/orders
      availableScopes: [orders:read, orders:create, orders:cancel]
      accessTokenTtlSeconds: 600
    payments-api:
      resourceIndicator: https://api.example.com/payments
      availableScopes: [payments:read, payments:refund]
      accessTokenTtlSeconds: 300

  clients:
    shop-web:
      type: public
      grants: [authorization_code, refresh_token]
      allowedResources: [orders-api]
      scopesByResource:
        orders-api: [orders:read, orders:create]
      requirePkce: true

    orders-worker:
      type: confidential
      grants: [client_credentials]
      allowedResources: [orders-api]
      scopesByResource:
        orders-api: [orders:read]

    refunds-service:
      type: confidential
      grants: [client_credentials]
      allowedResources: [payments-api]
      scopesByResource:
        payments-api: [payments:refund]
~~~

Lists in client registration represent the **ceiling of requestable permissions**, not privileges automatically granted on every issuance. `shop-web` registered for `orders:create` may still receive only `orders:read` when the user/consent/policy does not allow order creation.

## 7. Scope and Audience Decision Algorithm

The pseudocode below outlines the AS decision order. It is a **policy model**, not a full OAuth implementation or standard error syntax for every endpoint.

~~~text
function decideAccessToken(request, authenticatedClient, grantContext):
    client = loadActiveClientRegistration(authenticatedClient.id)
    if client is missing or disabled:
        reject

    if request.grantType not in client.allowedGrantTypes:
        reject

    grant = validateGrantAndBindings(request, client, grantContext)
    if grant is invalid:
        reject

    resource = resolveResourceOrSafeDefault(request.resource, client, grant)
    if resource is unknown or not client.allowedResources.contains(resource):
        reject invalid_target

    requestedScopes = parseScopesOrSafeDefaults(request.scope, client)
    if requestedScopes contains unknown/invalid resource scopes:
        reject invalid_scope

    allowedByClient = client.scopesFor(resource)
    allowedByGrant = grant.authorizedScopesFor(resource)
    allowedByPolicy = policy.scopesFor(
        principal = grant.principal,
        client = client,
        resource = resource,
        tenant = grant.trustedTenantContext
    )

    grantedScopes = requestedScopes
        INTERSECT allowedByClient
        INTERSECT allowedByGrant
        INTERSECT allowedByPolicy

    if policy.requiresFullMatch and grantedScopes != requestedScopes:
        reject invalid_scope

    if grantedScopes violates minimum/mandatory policy:
        reject

    return issueAccessToken(
        issuer = configuredIssuer,
        subject = grant.principal,
        clientId = client.id,
        audience = resource.canonicalAudience,
        scopes = grantedScopes,
        expiresIn = policy.chooseTtl(client, grant, resource),
        trustedContext = policy.minimalTrustedClaims(grant)
    )
~~~

**Critical invariants:**

~~~text
issuedScopes ⊆ clientAllowedScopesForResource
issuedScopes ⊆ grantAuthorizedScopesForResource
issuedScopes ⊆ policyAllowedScopesForPrincipalAndTenant

issuedAudience ∈ resourcesAllowedForClientAndGrant
issuedTtl <= maximumTtlAllowedByPolicy
~~~

The scope intersection illustrates the "never exceed ceilings" principle. For grants without an end user, `grantAuthorizedScopes` reflects **service/client** permissions. Many systems also enforce policies dependent on risk, consent, organization, contracts, or transaction limits, so simple set intersection alone is insufficient.

**Never take the union of client and user permissions** and issue every scope present in either set. If the client is allowed X while the user is allowed Y, that does not confer permission to issue both X and Y.

## 8. Authorization Code + PKCE: Issuing User Access Tokens

Suppose `shop-web` requests `orders:read` for `user-742` in tenant Beta. The AS confirms the user can read orders in this tenant and processes consent/grant policies.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client shop-web
    participant AS as Authorization Server/OP
    participant P as Grant and policy store
    participant API as Orders Resource Server
    U->>C: Initiate order viewing
    C->>AS: Authorize: client_id, scope, resource, state, PKCE
    AS->>P: Check client registration and requested resource
    P-->>AS: shop-web allowed to request orders-api
    AS->>U: Authenticate and consent per policy
    U-->>AS: Complete requirements
    AS->>P: Determine grant scopes and tenant policy
    P-->>AS: orders:read, tenant-beta
    AS-->>C: Authorization code
    C->>AS: Token endpoint: code + code_verifier
    AS->>AS: Verify code binding, grant, and client
    AS-->>C: Access token aud=orders-api, scope=orders:read
    C->>API: GET /orders/42 + Bearer token
    API->>API: Verify token and order permissions
    API-->>C: 200 or deny
~~~

**An authorization code is not an access token**; the client must exchange it at the token endpoint per protocol. **PKCE** reduces the risk of code interception and unauthorized exchange; PKCE **does not enforce proper scope/audience** if AS policies are misconfigured.

### 8.1. Example Token Request

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=illustrative-auth-code&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
client_id=shop-web&
code_verifier=original-pkce-verifier
~~~

Public clients use PKCE per appropriate policy; they cannot protect an embedded `client_secret` in browsers/mobile apps like confidential clients can. Backend/confidential clients may need to authenticate at the token endpoint.

### 8.2. Token Response

Abbreviated example response:

~~~json
{
  "access_token": "<illustrative-bearer-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The AS declares the actual `scope` when it differs from what the client requested per OAuth. For valid OIDC requests, the response may include an **ID token**; when policy permits, it may include a **refresh token**. Each serves a distinct purpose; the Resource Server accepts only an **access token** with the matching audience.

If the user denies required consent or the principal is locked, the AS must not rely solely on client registration to issue permissions.

## 9. Client Credentials: Issuing Tokens for Applications/Services

Service `orders-worker` needs to read orders for a scheduled job, with no interactive logged-in user.

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <illustrative-confidential-client-credentials>

grant_type=client_credentials&
scope=orders%3Aread&
resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

The AS must **authenticate the confidential client**, verify the grant, scope, and resource. It may use client secret, `private_key_jwt`, mTLS, or another registered mechanism.

If the client is properly authorized:

~~~text
authenticated client = orders-worker
grant type           = client_credentials
principal            = orders-worker (service)
approved resource    = orders-api
issued audience      = orders-api
issued scope         = orders:read
~~~

If the worker requests `payments:refund` or `resource=payments-api` outside allowed resources, the AS **must refuse to issue that token**. Never assign `sub=user-742` to a service token since no end user authenticated in this grant.

In JWT access token profiles, `sub` follows specific rules depending on the grant; the RS must accurately determine whether the **principal is a service or a user** before granting access.

### 9.1. Service Permissions Scoped by Tenant

If `orders-worker` is allowed only to back up tenant Beta, policy must also restrict the tenant rather than opening all tenants simply because it runs on the internal network. Scope `orders:read` still does not replace object-level/tenant authorization.

## 10. JWT: Claims of an Issued Token

The AS can issue an asymmetrically signed JWT access token (JWS) with a protected header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-2026"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893453000,
  "jti": "access-9c2b",
  "tenant_id": "tenant-beta"
}
~~~

`tenant_id` in the example is a **custom claim per AS–RS contract**. `at+jwt` is used in the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); any token adopting this profile must satisfy all profile requirements.

| Claim | Source of Value | Control |
|---|---|---|
| `iss` | AS configuration | Never accept an arbitrary issuer from client request |
| `sub` | Verified principal/grant | User or service depending on grant/profile |
| `aud` | AS-approved resource | Never blindly copy `resource` |
| `client_id` | Client registration/grant | Do not confuse with audience |
| `scope` | Actual scope decision | Never copy out-of-policy scopes |
| `iat`, `nbf`, `exp` | AS clock and TTL policy | Appropriate time bounds |
| `jti` | AS if token identifier is needed | Does not prevent replay on its own |
| `tenant_id` if present | Verified tenant context | Does not auto-grant all records in tenant |

**A signed JWT does not mean an encrypted payload.** For JWS JWTs, payloads are readable via Base64URL decoding. Do not place secrets or unnecessary sensitive data inside tokens.

### 10.1. Properly Signed Tokens Can Still Grant Wrong Privileges

If an AS signs a token with `scope=payments:refund` for an unauthorized client, the signature remains valid. The flaw lies in the **issuance decision**, while the RS must still verify audience, scope, and business permissions to limit impact. Never treat "signature valid" as synonymous with "authorization valid."

### 10.2. Keys and Issuer

The AS holds the private signing key when using asymmetric signatures; the RS verifies with public keys/JWKS tied to a trusted issuer. `kid` merely helps select a key within the trusted set. Never allow tokens or clients to dictate which key URL or algorithm the AS/RS trusts.

## 11. Opaque Tokens: Scope and Audience Live in Metadata

Access tokens do not have to be JWTs. The AS can generate an **opaque random reference token** via a CSPRNG with sufficient entropy, store metadata in a token store, and return the secret string to the client.

~~~text
Token record at Authorization Server
  token_lookup_hash
  principal         = user-742
  client_id         = shop-web
  audience          = orders-api
  scopes            = [orders:read]
  issued_at
  expires_at
  revoked_at
  tenant_context    = tenant-beta (if profile supports)
~~~

The raw token itself exposes no claims for APIs to read directly. The RS can query **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted lookup store.

Example introspection response:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893453000
}
~~~

Beyond `active`, fields depend on the AS/contract. The RS must authenticate to the proper AS endpoint over TLS and verify its Resource Server identity when querying, checking `active`, audience, scope, and permissions.

**`active=true` does not mean every API or endpoint can be called.** Introspection caching can delay revocation effects; missing metadata required for policy checks must fail safely.

### 11.1. Comparing Both Formats at Issuance Time

| Criterion | JWT Access Token | Opaque Access Token |
|---|---|---|
| Who picks scope/audience | AS per policy | AS per policy |
| Where data lives | Claims inside signed token | Server-side state/token store metadata |
| RS checks | Signature, issuer, `aud`, time, scope | Introspection/lookup, `active`, `aud`, scope |
| Immediate revocation | Requires state/denylist or short TTL | Can reflect sooner on fresh lookup, cache-dependent |
| Scope/ownership at API | RS still checks | RS still checks |
| Copied bearer token | Can be replayed | Can be replayed |

Format does not replace issuance policy. Both require **explicit audience, approved scopes, and TTL/revocation strategy**.

## 12. Resource Server Must Re-Verify Upon Use

The AS is the issuer, yet the RS must not see a valid signature and immediately allow access.

~~~mermaid
flowchart TD
    A[Request with access token] --> B{Token verified?}
    B -->|No| X[401 - invalid token]
    B -->|Yes| C{Right issuer, audience, purpose?}
    C -->|No| X
    C -->|Yes| D{Token still valid?}
    D -->|No| X
    D -->|Yes| E{Has endpoint-required scope?}
    E -->|No| Y[403 - insufficient scope]
    E -->|Yes| F{Permitted on tenant and resource?}
    F -->|No| Z[403 or 404 per policy]
    F -->|Yes| G[Allow request]
~~~

Exact HTTP codes depend on protocol and policy. Missing/malformed tokens typically yield `401`; valid tokens missing scope may yield `403` with `insufficient_scope`; Resource Servers may return `404` to avoid disclosing the existence of unauthorized resources.

### 12.1. Pseudocode for Orders API

~~~text
function getOrder(request, orderId):
    access = trustedAccessTokenValidator.validate(
        request.Authorization,
        expectedIssuer = "https://login.example.com",
        expectedAudience = "orders-api",
        requiredPurpose = "access_token"
    )
    if access.invalid:
        return 401

    if "orders:read" not in access.scopes:
        return 403

    order = repository.findByAuthorizedTenantAndId(
        access.trustedTenant,
        orderId
    )
    if order is missing:
        return 404

    if not policy.canReadOrder(access.principal, order):
        return 403

    return 200 with allowed order fields
~~~

Use standard JWT libraries or introspection; never decode a JWT manually and trust its claims. In multi-tenant setups, context must come from verified tokens/policy lookups, not a raw `X-Tenant-Id` header sent by the client.

### 12.2. Distinct Failure Categories

- Token `aud=orders-api`, `scope=orders:read` calls DELETE requiring `orders:cancel` → **insufficient scope**.
- Token `aud=payments-api` with `scope=orders:read` calls Orders API → **wrong audience**.
- Token has right `aud` and scope, yet order belongs to another tenant → **resource authorization failure**.
- ID token with `aud=shop-web` sent to Orders API → **wrong token type/intended recipient**.

Each case needs dedicated validators and error handling; a single `isLoggedIn` flag cannot substitute.

## 13. Refresh Tokens: Do Not Unconditionally Expand Scope or Resource

Refresh tokens are presented by the client to the **AS token endpoint** to request new access tokens within grant bounds, never sent to business APIs.

Illustrative grant:

~~~text
subject                 user-742
client                  shop-web
authorized audience     orders-api
authorized scopes       orders:read
refresh token           bound to this client/grant
~~~

If the client sends the refresh token with:

~~~text
scope    = orders:read payments:refund
resource = payments-api
~~~

The AS **must not expand** the grant from reading orders to issuing refunds merely because the refresh token is valid. Depending on policy and AS capabilities, it must reject or issue tokens strictly within the original grant.

Per OAuth 2.0, requested scopes during refresh **must not contain any scope not originally granted**. If scope is omitted, it typically stays within the granted boundaries, though the AS can still narrow it based on current permissions/state. If the AS supports `resource` during refresh, it must likewise stay bounded by authorized resources and AS policy.

### 13.1. Refresh Token Rotation

The AS can rotate refresh tokens, invalidate old tokens, and detect suspicious reuse. This mitigates stolen refresh tokens yet:

- Does not make newly issued access tokens broader in scope.
- Does not prove the user recently logged in or performed MFA again.
- Does not by default invalidate unexpired old JWT access tokens.
- Does not replace checking scopes, audience, and client/tenant state.

A new `iat` on an access token is not equivalent to user authentication `auth_time`.

## 14. Token Exchange in Multi-API Systems

Orders Service sometimes needs to call Billing Service on behalf of a user. **Do not arbitrarily forward** an `aud=orders-api` access token to Billing and tell Billing to skip audience verification.

If the AS supports **OAuth 2.0 Token Exchange (RFC 8693)**, the service can request a new token reflecting the delegation context:

~~~text
Subject token:
  aud   = orders-api
  scope = orders:read
  sub   = user-742

Exchange request:
  requesting client = orders-service
  target audience   = billing-api
  requested scope   = invoices:read

AS policy:
  verify subject token and grant
  verify requesting actor/client
  verify delegation rights
  verify target resource and scope

Token only if authorized:
  aud   = billing-api
  scope = invoices:read
  subject and actor according to profile
~~~

**Token exchange does not automatically copy all source token privileges to the target token.** The AS must verify that the exchanger is authorized to act for the subject, the target resource is valid, and new scopes satisfy the grant and policy.

### 14.1. Multi-Audience Tokens

A JWT may contain:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api", "payments-api"],
  "scope": "orders:read payments:read",
  "exp": 1893453000
}
~~~

This token targets multiple APIs; if it is a bearer token, a leak at either API increases the abuse surface at the other. When Resource Servers have distinct authorization boundaries, **separate tokens per audience with minimal scopes are usually easier to govern**. If issuing multi-audience tokens, the AS must evaluate every resource, and each RS must still enforce its own policy and guard against token substitution.

### 14.2. Audience Aliases During API Renaming

If Orders API changes its identifier from `orders-api` to `https://api.example.com/orders` while maintaining the same trust boundary, the AS/RS may support an exact alias during migration. This is never an excuse to accept `payments-api` or any audience sharing a prefix. Set a sunset deadline for the alias and monitor still-active issued tokens.

## 15. Tenants, Changing Permissions, and Token Incidents

In SaaS systems, a user might be admin in tenant Alpha yet viewer in Beta. If the user requests `orders:create` in Beta, the AS must evaluate membership/roles and tenant context accurately when issuance depends on it.

Illustrative token:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "tenant_id": "tenant-beta",
  "iat": 1893452400,
  "exp": 1893453000
}
~~~

`tenant_id` is a custom claim that the AS must populate from **verified context**, never copying a client-sent `X-Tenant-Id` header. The RS still verifies that the record belongs to Beta and the user is authorized to view it.

### 15.1. Permissions Revoked After Issuance

A JWT with `scope=orders:create` can remain unexpired right after the user's role is downgraded. Risk-appropriate controls include:

- Short access token TTLs and narrow scopes.
- Live membership/permission checks at the API or Policy Decision Point.
- Denylist/token version/session state when early invalidation is required.
- Introspection with opaque tokens and tuned cache TTLs.
- Revoking sessions/refresh tokens to stop new token issuance.

**Logout, revoking a refresh token, and revoking an access token have different effects.** Document explicitly which tokens become invalid, when, and whether caches and clock skew affect them.

### 15.2. Stolen Bearer Tokens Remain Usable

Narrow scopes/audiences **limit the blast radius** but do not make bearer tokens replay-proof. If an attacker copies a valid `aud=orders-api`, `scope=orders:read` token, it can be replayed at Orders API until expiration.

Additional mitigations:

1. Enforce HTTPS; keep tokens out of query strings, URLs, logs, analytics, and crash reports.
2. Store tokens securely for browser, mobile, or backend environments; restrict access.
3. Short TTL, minimal scope/audience, refresh rotation, and reuse detection.
4. Revocation/introspection/denylists when early termination is required.
5. DPoP or mTLS sender-constrained access tokens where supported by the architecture; APIs must verify proofs/certificates and bindings per standard.
6. Enforce tenant, ownership, transaction policy, and risk checks per request.

The `jti` claim merely identifies a token; it **does not prevent replay** without stateful storage and additional verification.

## 16. Issuance Scenarios and Correct Decisions

Suppose the AS configuration is:

~~~text
Client shop-web:
  allowed grants = authorization_code, refresh_token
  allowed resource = orders-api
  allowed scopes = orders:read, orders:create

Client orders-worker:
  allowed grant = client_credentials
  allowed resource = orders-api
  allowed scopes = orders:read

Client refunds-service:
  allowed grant = client_credentials
  allowed resource = payments-api
  allowed scopes = payments:refund

User user-742 / tenant-beta:
  allowed business actions = read orders
  disallowed = create orders, refund payments
~~~

| Request | AS Decision | Rationale |
|---|---|---|
| `shop-web`, `user-742`, `orders-api`, `orders:read` | May issue if grant/consent valid | Resource, client, and user policy align. |
| `shop-web`, `user-742`, `orders-api`, `orders:create` | Deny or narrow scope per policy | User is not allowed to create orders. |
| `shop-web` asks for `payments-api`, `payments:refund` | Deny | Client is not allowed this resource. |
| `orders-worker` asks for `orders-api`, `orders:read` | May issue | Matches client credentials and service policy. |
| `orders-worker` asks for `orders:create` | Deny | Exceeds client allowed scopes. |
| `refunds-service` asks for `payments-api`, `payments:refund` | May issue | Matches service resource and scope. |
| `shop-web` asks for nonexistent resource | Deny | No approved resource. |
| `shop-web` refreshes asking for `payments:refund` | Deny | Expands beyond original grant. |
| Disabled client requests new token | Deny | Client state invalid. |
| User has not consented to sensitive scope | Handle consent or deny | Client registration does not replace user authorization. |
| Client sends unknown `superadmin:all` scope | Deny | Scope does not exist in policy. |

This table illustrates **issuance decisions at the AS**. When tokens are used, the RS remains responsible for verifying tokens and resource permissions.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Copying `request.scope` verbatim into JWT | Scope escalation | Check client, grant, user, consent, and resource. |
| Copying `request.resource` into `aud` unchecked | Issuing tokens for unauthorized APIs | Resolve against resource catalog and allowed audiences. |
| Treating `client_id` as access authorization | Any client can request sensitive scopes | Use registration/grant/policy; never trust client name alone. |
| Checking only global user roles | Tenant A privileges bleed into Tenant B | Verify tenant-scoped membership/roles accurately. |
| Taking union of client + user permissions | Granting privileges when only one party is authorized | Require all conditions simultaneously, never union. |
| Narrowing scope without reporting actual scope | Client misunderstands granted permissions | Return granted scope per protocol. |
| Omitting `aud` or token purpose | Another API's token or ID token misused | Issue and validate exact audience/token type. |
| Issuing long-lived JWTs with stale roles | Privileges persist after revocation | Short TTL, state checks/revocation as needed. |
| Expanding scope on refresh without new grant | Privilege escalation without consent | Constrain refresh to original grant, scope/resource. |
| RS checks only signature | Valid token missing scope/ownership passes | Verify scope and endpoint/record policy. |
| Issuing overly broad multi-audience tokens | Cross-API token reuse | Issue dedicated tokens and per-resource policies. |
| AS fails open when policy service errors | Unfounded scope issuance | Fail closed or approved fallback mode. |
| Logging bearer tokens | Attacker can replay them | Redact tokens; secure storage and transit. |

## 18. Practice Exercises

### Exercise 1 — Building Policy for Two APIs

A learning platform has:

~~~yaml
resources:
  course-api:
    scopes: [courses:read, courses:publish]
  billing-api:
    scopes: [invoices:read, invoices:refund]

clients:
  learner-web:
    resources: [course-api]
    scopesByResource:
      course-api: [courses:read]
  instructor-web:
    resources: [course-api]
    scopesByResource:
      course-api: [courses:read, courses:publish]
  billing-worker:
    resources: [billing-api]
    scopesByResource:
      billing-api: [invoices:read]
~~~

Evaluate:

1. `learner-web` requests `courses:read` for `course-api` → **may issue** when grant/user policy is valid.
2. `learner-web` requests `courses:publish` → **deny**, because client is not permitted.
3. `instructor-web` requests `courses:publish` → **may issue** when subject is entitled and other authorization checks pass.
4. `instructor-web` requests `invoices:refund` → **deny**, wrong resource and scope.
5. `billing-worker` requests `invoices:refund` → **deny**, exceeds client allowed scopes.
6. Token `aud=billing-api`, `scope=courses:read` sent to Course API → **RS must deny**, due to wrong audience.

### Exercise 2 — Finding Bugs in an AS Algorithm

A team writes:

~~~text
token.aud   = request.resource
token.scope = request.scope
token.sub   = request.userId
sign(token)
~~~

Flaws to identify:

- Client can supply a resource outside allowed audiences.
- Client can request ungranted scopes or scopes not belonging to the resource.
- `request.userId` can be spoofed if not bound to the grant's principal.
- Missing checks for client registration, consent, tenant, client status, and TTL.
- **Signing a token merely turns a mistake into a validly signed token**, it does not fix authorization.

Fix: verify grant/client/subject from trusted sources, resolve the resource, bound scopes, select the right TTL and token profile, and issue only after a valid policy decision.

### Exercise 3 — Negative Test Matrix

| Test | Input | Expectation |
|---|---|---|
| Unregistered client | Unknown `client_id` | Deny. |
| Disallowed grant | Public client requests `client_credentials` | Deny. |
| Unknown resource | `resource=https://unknown.example.com` | Deny, potentially `invalid_target` per RFC 8707. |
| Wrong client resource | `shop-web` requests `payments-api` | Do not issue payments token. |
| Unknown scope | `orders:superadmin` | Deny/appropriate `invalid_scope`. |
| Scope exceeds consent | Request order creation when user only approved read | Do not issue create scope. |
| Disabled client | Recently locked client | Do not issue new tokens. |
| Scope escalation via refresh | Refresh `orders:read` asking for `payments:refund` | Deny out-of-grant expansion. |
| JWT wrong issuer/audience | Another API's token sent to Orders API | RS denies. |
| Right `aud` token missing scope | Call endpoint needing `orders:cancel` | RS denies. |
| ID token at API | `aud=shop-web` | RS denies. |
| Different object/tenant | Order belonging to another tenant | RS denies. |
| Inactive opaque token | Introspection `active=false` | RS denies. |
| Revoked token | Unexpired JWT or stale introspection cache | Verify against published invalidation policy. |
| Stolen bearer token | Replay unexpired token | Verify TTL, sender binding, and designed risk response. |

### Exercise 4 — Issuance Auditing

Example metadata log, **without logging raw tokens**:

~~~json
{
  "event": "access_token_issued",
  "issuer": "https://login.example.com",
  "client_id": "shop-web",
  "grant_type": "authorization_code",
  "audience": "orders-api",
  "issued_scopes": ["orders:read"],
  "decision": "allowed",
  "policy_version": "2026-11",
  "correlation_id": "req-7f2a"
}
~~~

Do not log authorization codes, client secrets, PKCE verifiers, access/refresh tokens, OTPs, or unnecessary sensitive data. For denied requests, log the error code and denying policy for investigation.

## 19. Implementation Checklist

- [ ] Maintain a **resource catalog** with canonical audiences and valid scopes per resource.
- [ ] Client registrations bound grants, resources, and scopes; never treat client requests as authorization sources.
- [ ] AS verifies principal, consent, tenant, session/client state, and policy before issuing tokens.
- [ ] Explicitly define whether overbroad scopes are rejected or narrowed, and how actual granted scopes are returned.
- [ ] If supporting RFC 8707, AS validates resource indicators before mapping to audiences.
- [ ] When requests omit resource/scope, apply safe defaults or deny; never grant all privileges.
- [ ] JWTs carry profile-compliant claims and are signed with protected keys; opaque tokens have sufficient entropy and trusted metadata.
- [ ] RS checks issuer, signature/introspection, audience, timestamps, token type, scope, and object-level authorization.
- [ ] Never accept ID tokens or refresh tokens as RS access tokens.
- [ ] Refresh grants never expand scopes/resources beyond the authorized grant and policy.
- [ ] Client credentials resolve service principals, never assuming an end user.
- [ ] Token exchange or multi-audience tokens enforce policies for every resource.
- [ ] TTL, revocation, key rotation, introspection caching, and permission changes are handled per risk.
- [ ] Tokens are stored/transmitted securely, with protections against theft/replay.
- [ ] Test wrong audience, scope escalation, invalid resource, tenant mismatch, and token substitution.
- [ ] When lacking policy data, AS/RS **fail closed**.

**Key takeaway:** clients **request** scopes and resources; the Authorization Server **decides and issues** access tokens with **scopes within permitted bounds** and **audiences matching approved Resource Servers**. At usage time, the Resource Server must still **verify tokens and enforce resource permissions**. A valid signature does not turn an improperly issued scope or audience into valid authorization.

### Standard References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, grants, scopes, authorization, and refresh tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and identifying Resource Servers.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and usage of JWT access tokens.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `iat`.
- **RFC 8725 — JSON Web Token Best Current Practices:** validating issuer, audience, and algorithms.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token status and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token usage.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization codes.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegating across other resources and actors.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to sender keys.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bounding audiences/scopes, preventing abuse.
- **OpenID Connect Core 1.0:** distinguishing ID tokens and access tokens in OIDC flows.
