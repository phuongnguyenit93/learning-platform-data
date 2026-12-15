# First-party and third-party clients in OAuth 2.0

A bank operates its own mobile application while also allowing an external personal-finance application, once the user consents, to read transaction history. Both applications can act as **OAuth 2.0 clients**, talk to the same authorization server (AS), and call the same resource server (RS). However, their **ownership relationships, data usage purposes, registrable permissions, and trust boundaries** differ substantially.

The application developed by the bank is commonly called a **first-party client** relative to the bank's ecosystem. The external application is commonly called a **third-party client**. These two labels describe the **relationship between the organization providing resources/services and the application**, yet **do not by themselves tell you whether a client can keep secrets or which scopes it may receive**. A third-party backend can be a confidential client with strong authentication; a first-party SPA remains a public client unable to keep a `client_secret` safe inside JavaScript code.

In the **OAuth2 roles** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson distinguishes both client models across the token lifecycle: OAuth 2.0/OIDC, access tokens and refresh tokens, JWT and opaque tokens, claims, scope, audience, issuance, storage, verification, revocation, and defenses against token theft/replay. The goal is understanding **whom to trust at which boundary**, rather than mechanically labeling "internal = safe" or "third-party = untrusted".

> **Core rule:** *first-party/third-party* describes a business and operational relationship; *public/confidential* describes client credential protection and authentication capability; *scope/audience/consent/policy* governs token permissions; **the RS must always verify access tokens and resource permissions**. No concept group can substitute for another.

## 1. Reviewing the four standard OAuth 2.0 roles

RFC 6749 describes four core roles:

| Role | Primary responsibility | Example in a banking ecosystem |
| --- | --- | --- |
| **Resource owner** | Entity capable of granting access to protected resources; typically a user | Customer owning account data |
| **Client** | Application requesting access to resources on behalf of a principal or under another grant | Bank app, budgeting app, batch service |
| **Authorization server (AS)** | Authenticates/authorizes per grant and policy, issues access tokens; may issue refresh tokens | `https://auth.bank.example.test` |
| **Resource server (RS)** | Stores/controls resources, validates access tokens and execution permissions | `accounts-api`, `payments-api` |

**OAuth 2.0 does not define "first-party" and "third-party" as formal client authentication classes parallel to `public` and `confidential`.** Consequently, there is no standard protocol setting `client_type=first_party` carrying automatic security semantics. An authorization server may track internal metadata such as `owner_organization`, `trust_tier`, or `consent_policy`, yet those are **product/organizational policies**, not built-in OAuth token checks.

**OIDC** adds an identity authentication layer: the client in OIDC is also called a **Relying Party (RP)**, and an OIDC-capable AS is an **OpenID Provider (OP)**. A client can request `openid` to receive an ID token intended for **the client itself**, distinct from an access token intended for APIs.

### 1.1. "Party" depends on the relationship being evaluated

An organization can be first-party in one context and third-party in another:

```text
Bank A
  AS/OP: auth.bank-a.example.test
  RS:    accounts.bank-a.example.test
  Client: mobile-bank-a               -> First-party to A

Fintech Company B
  Client: budget-app-b                -> Third-party to A
  When B provides APIs for B's own system:
  Client: finance-dashboard-b        -> First-party to B
```

The term "first-party" is only meaningful once you know **first-party with respect to whom and which resources**. It is not a permanent property of an app, nor can it be inferred solely from a domain, shared logo, or shared network placement.

## 2. What is a first-party client?

In common usage, a **first-party client** is an application built or controlled by the **same organization that owns/operates the service and resources** so users can work with their system.

Examples:

- An order management SPA built by an e-commerce platform, calling the platform's `orders-api`.
- A bank's official mobile app requesting authorization from the bank's AS to call banking APIs.
- An internal administrative web backend managed by the organization, using tokens with audience `admin-api`.
- An organization-owned batch service using `client_credentials` to call internal APIs under a service principal.

These examples **do not mean all first-party clients share the same client type**. SPAs/mobile apps are public clients based on secret-keeping ability; web backends/batches can be confidential clients if they can safeguard credentials.

### 2.1. Can first-party clients skip consent?

In some systems, the AS **may** simplify or omit a consent UI for organization-operated first-party apps where usage rights are already established through the service relationship and policy. However, this is a **policy, legal, and UX decision**, not a mandatory OAuth 2.0 rule.

For example, an official banking app might not repeatedly ask the user to approve viewing their own balance. Yet when the app requests access to highly sensitive data, sharing with external parties, or privileged transactions, the organization may still require explicit consent, strong authentication, or business approval.

**First-party does not mean:**

- Allowed to request `*` or arbitrary administrative scopes.
- Allowed to skip `aud`, `iss`, JWT signatures, `exp`, or owner/tenant checks.
- Allowed to store `client_secret` inside an SPA/mobile app.
- Allowed to send ID tokens to resource servers as access tokens.
- Exempt from refresh token, CSRF, or replay protections.
- Exempt from redirect URI registration, PKCE, or client-type-appropriate authentication.

### 2.2. Separating first-party apps into distinct client registrations

An organization may own a mobile app, SPA, BFF, and admin backend, yet should not necessarily grant them **the same `client_id` and same permission set**.

```text
client_id=shop-spa          -> public; orders:read, orders:create
client_id=shop-mobile       -> public; orders:read, orders:create
client_id=shop-bff          -> confidential; orders:read, orders:create
client_id=admin-console     -> confidential; orders:read, orders:refund
client_id=inventory-batch   -> confidential; inventory:sync (service principal)
```

Separating registrations allows managing redirect URIs, grant types, client authentication, maximum scopes, token lifetimes, and per-app revocation. Apps being "in the same company" is no excuse to share a single long-lived credential across all of them.

## 3. What is a third-party client?

A **third-party client** is an application managed by an **organization or entity separate** from the API/resource provider, using OAuth to request access under AS policy.

Examples:

- A partner-developed budgeting app requesting `accounts:read` from a bank's AS on a customer's behalf.
- An external calendar app requesting to read a user's calendar from a calendar platform.
- A partner shipping service requesting permitted order details from a commerce platform.
- A partner accounting system calling APIs via a registered confidential client granted service or delegated authorization.

Third-party does not mean "malicious app". It may be audited, under contract, using mTLS or `private_key_jwt`, and formally registered with the AS. Still, **control boundaries between two organizations** differ, requiring explicit design for data protection, consent, auditing, and permission boundaries.

### 3.1. A third-party client does not become the resource owner

When a customer grants transaction-read access to finance app B, **the customer remains the resource owner** in delegated authorization; B is solely a **client granted a specific scope of access**. B does not become the account owner and must not act outside the grant.

Distinguish these stages:

```text
Customer logs in at bank AS                 -> authentication
User consents to scopes for app B           -> delegated authorization
AS issues access token aud=accounts-api     -> token issuance
App B calls accounts-api                    -> token presentation
RS checks token + scope + account owner     -> resource authorization
```

Clicking "Allow" cannot grant B a permission **the user does not hold**, bypass legal limits, or eliminate RS checks.

### 3.2. Third-party clients and app marketplaces/plugins

An application listed in a platform's marketplace can still be **third-party** if an external developer owns and operates it. Platform listing review or a "verified" badge increases operational assurance, yet **does not turn** a public client into confidential, prove every request valid, or make scopes unlimited.

For vendor-built apps contracted by yet wholly operated by the API-providing organization, first/third labeling depends on governance definitions. Document clearly **which party holds credentials, processes data, operates infrastructure, and bears incident responsibility**.

## 4. How does first-party/third-party differ from public/confidential?

These are two **independent** axes:

| | **Public client** | **Confidential client** |
| --- | --- | --- |
| **First-party** | Organization's official SPA/mobile app: cannot safely keep embedded client secrets | BFF/web backend/admin service operated by the organization with protected credentials |
| **Third-party** | Partner-built mobile/desktop/SPA: cannot safely keep `client_secret` | Partner backend keeping secrets/private keys and authenticating to the AS per contract |

**Public/confidential** classifies credential protection capability and client authentication methods. **First/third-party** classifies organizational ownership and control/trust level.

### 4.1. Is `client_id` a secret?

**No.** `client_id` is a client identifier; public clients present it openly. An attacker can copy the official SPA's `client_id` and craft requests. `client_id` **is insufficient** to prove a request came from the legitimate app.

The AS must rely on appropriate mechanisms like **authorization code + PKCE**, redirect URIs, user authentication, state, client registration, policies, and—for confidential clients—**client authentication** via configured methods.

**Reject logic like:**

```java
// WRONG: a request-supplied client_id does not prove first-party privilege.
if ("bank-mobile".equals(request.clientId())) {
    return issueTokenWithScope("accounts:*");
}
```

This creates a self-escalation vulnerability if the AS treats application naming as a substitute for verifying grants, resource owners, policies, and client bindings.

### 4.2. Confidential clients do not hold unconditional privileges either

A third-party backend can use `private_key_jwt` or mTLS to prove its client identity. That only answers **who is calling the AS**, not **whether the client may read `user-123`'s account or refund Order 42**.

A confidential first-party backend can also be compromised; leaked private keys, overly broad scope configs, and wrong-audience token forwarding remain real risks.

### 4.3. First-party does not mean "trusted application" by default

An AS may maintain trust tiers like:

```text
owner_relationship: FIRST_PARTY | THIRD_PARTY
client_authentication: NONE | CLIENT_SECRET | PRIVATE_KEY_JWT | MTLS
data_access_tier: BASIC | SENSITIVE | RESTRICTED
consent_requirement: ALWAYS | CONDITIONAL | EXEMPT_BY_POLICY
```

This is **illustrative governance metadata**, not a mandatory OAuth enum. Every token issuance decision must consider all relevant inputs, never just a `FIRST_PARTY` flag.

## 5. Comparing three scenarios on the same authorization server

Suppose a platform has:

```text
Authorization Server: https://auth.shop.example.test
Resource Server:      https://api.shop.example.test/orders
Logical audience:     orders-api
```

| Client | Relationship | Client type | Typical flow | Scopes considered |
| --- | --- | --- | --- | --- |
| `shop-spa` | First-party | Public | Authorization code + PKCE | `orders:read`, `orders:create` |
| `partner-accounting` | Third-party | Confidential backend | Authorization code with client authentication and PKCE per policy | `orders:read` after authorization/consent |
| `warehouse-sync` | First-party service | Confidential | `client_credentials` | `inventory:sync` for service principal |

A third-party mobile client can be public and use authorization code + PKCE just like `shop-spa`. A contracted third-party event-processing backend can use `client_credentials` if the AS allows it. **There is no rigid mapping "third-party = authorization code" or "first-party = client credentials".**

### 5.1. Why pick grants by need?

- **Authorization code + PKCE:** suited when user login/authorization via browser or system browser is needed; the AS manages users/consent.
- **Client credentials:** intended for a client accessing under **its own permissions**, not representing direct end-user consent in that grant.
- **Refresh token grant:** obtains new access tokens from the AS within an active grant's bounds; never expands permissions beyond the grant.
- **Token exchange/delegation:** when supported by AS, obtains tokens for downstream resources/services bounded by delegated rights.

**Never use the password grant / Resource Owner Password Credentials** for third-party apps to collect user passwords as a way to "simplify" OAuth. Modern OAuth security BCP strongly discourages this grant; it destroys the separation between clients and user credentials. Implicit flow should likewise not be the default choice for new applications when authorization code + PKCE is available.

## 6. Third-party delegated authorization flow

When a user connects an external accounting app to order data, a typical flow is:

```mermaid
sequenceDiagram
    actor U as User (resource owner)
    participant C as Partner Accounting (third-party client)
    participant B as User Agent / Browser
    participant AS as Authorization Server
    participant RS as orders-api

    U->>C: Selects "Connect account"
    C->>C: Generates state, PKCE verifier/challenge
    C-->>B: Redirects to AS with client_id, scope, resource, state, PKCE
    B->>AS: Authorization request
    AS->>U: Authenticates and shows consent if policy requires
    U-->>AS: Approves presented scopes
    AS->>AS: Verifies client registration, grant, consent, user rights
    AS-->>B: Redirects with authorization code + state
    B->>C: Callback to registered redirect URI
    C->>C: Checks state, binding, and issuer response per profile
    C->>AS: Exchanges code + code_verifier + client authentication
    AS-->>C: Access token aud=orders-api, granted scope
    C->>RS: GET /orders?mine=true + access token
    RS->>RS: Validates token + aud + scope + tenant/owner
    RS-->>C: Only permitted data
```

In authorization code flow, the **authorization code** travels through the browser to the client, while access tokens are issued by the AS at the token endpoint. With a confidential backend, token exchange happens over a server-side connection after client authentication; with public clients, PKCE protects code exchange within client capabilities.

**Never ask the user to enter their bank password directly inside a third-party client form.** User authentication must occur at the AS/OP through the proper login flow so third parties never directly possess user passwords.

### 6.1. Authorization request parameters

URL wrapped onto multiple lines for readability; in real HTTP, parameters must be properly URL-encoded:

```text
GET https://auth.shop.example.test/authorize
  ?response_type=code
  &client_id=partner-accounting
  &redirect_uri=https%3A%2F%2Fpartner.example.net%2Foauth%2Fcallback
  &scope=orders%3Aread
  &resource=https%3A%2F%2Fapi.shop.example.test%2Forders
  &state=<cryptographically-random-state>
  &code_challenge=<derived-pkce-challenge>
  &code_challenge_method=S256
```

This is an **illustrative request**:

- `scope=orders:read` is only the **requested scope**, not a guarantee it was granted.
- `resource` is a resource indicator per **RFC 8707** if supported by the AS, not a self-crafted parameter to alter `aud` after token issuance.
- `state` must be unguessable and **bound to the initiating session/request**; verified upon callback.
- `code_challenge` is derived from the ephemeral secret `code_verifier` of that request, never a hardcoded string.
- Redirect URI must match registration and comply with AS policy; never let clients swap to arbitrary hosts via ad-hoc parameters.

In OIDC profiles, requests can include `openid`, `nonce`, and other identity parameters. **OIDC ID tokens** are verified by the client for login, never sent in `Authorization: Bearer` to `orders-api`.

### 6.2. Consent UI does not replace AS/RS permission checks

When a third party requests:

```text
scope = orders:read orders:refund
```

The AS may deny `orders:refund` if the client is not allowlisted, the user lacks permissions, step-up is needed, or security policy forbids it. Even if a consent UI renders and the user clicks Allow, the AS must guarantee **granted scopes never exceed permitted rights**.

If the AS issues fewer scopes than requested, the client must honor the **actually granted** set rather than assuming both permissions were granted.

## 7. Scope, audience, and claims across both client relationships

### 7.1. Three-set scope model

A simple way to model this:

```text
GrantedScopes ⊆ RequestedScopes
                ∩ ClientAllowedScopes
                ∩ PrincipalOrGrantAllowedScopes
                ∩ ResourcePolicyScopes
```

This is a **teaching model**, not a mandatory standard algorithm. If the client omits `scope`, the AS may apply a default scope or reject per policy. For `client_credentials` without an end-user resource owner granting delegated consent in the request, substitute **service principal/client permissions** for user rights.

First-party clients may be registered for broader scopes than third-party clients for business reasons, yet **never reuse the same scope string with contradictory meanings** across clients.

| Example scope | First-party app | Third-party partner | Final check at RS |
| --- | --- | --- | --- |
| `orders:read` | May be permitted per policy | May be granted after consent/contract | Which orders can be read, and in which tenant? |
| `orders:create` | May be granted for checkout flows | Only if needed and policy allows | Limits, cart state, buyer permissions |
| `orders:refund` | Only eligible clients/roles, may need step-up | Typically strictly limited or withheld | Refund rights, limits, approvals |
| `inventory:sync` | Internal service may request | Integration partner may request if contracted | Service principal and which data may sync |

Never conclude "first-party has `orders:read`" means every employee/user can view every order. **Scope is a necessary condition, not a replacement for owner, tenant, row-level policies, and action context.**

### 7.2. Audience differs from client ID

Abbreviated **JWT access token** payload example:

```json
{
  "iss": "https://auth.shop.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "partner-accounting",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
```

This is illustrative JSON, **not a signed token**. To the RS:

- `iss`: authorization server that issued the token.
- `aud`: token targets `orders-api`, not directly usable at `payments-api`.
- `client_id`: the client that requested the token is `partner-accounting`.
- `sub`: user/principal per profile; not the API identifier.
- `scope`: granted actions per contract, not permission on every Order.
- `exp`: token expiration; does not state how long a refresh token remains valid.

If the AS issues **JWT access tokens per RFC 9068**, the JOSE header and mandatory claims must match the profile, not just the abbreviated claims above. The RS must verify signature, trusted algorithm/key, `iss`, `aud`, `typ`, lifetime, and schema.

**`client_id=shop-spa` is not proof of first-party status by itself.** An RS may enforce policies referencing the AS-verified client registration, yet must never trust `X-Client-Id` or `client_id` self-supplied by the client in an API request body/header.

### 7.3. Can a third party use an access token on another API?

No, unless **the token was issued for that audience** and policy permits it. A token with `aud=orders-api` must not be presented to `payments-api` merely because they share an issuer or the partner has contracts for both APIs.

If a client needs to call multiple APIs, the AS can issue separate per-resource tokens or use a well-defined multi-audience profile. Keeping **audiences narrow** usually reduces blast radius when a token leaks.

### 7.4. Whose attribute is a role?

Keep distinct:

1. **OAuth role**: client, AS, RS, resource owner — roles within the protocol.
2. **Business role**: `ADMIN`, `ACCOUNTANT`, `SUPPORT` — business attributes of users/services.
3. **Client relation**: first-party/third-party — organizational relationship.
4. **Client authentication class**: public/confidential — credential protection capability.

A third-party client **cannot inject** `role=ADMIN` into a token and demand the RS trust it. If access tokens carry role/permission claims, they must originate from an authoritative source, be verified, and **be interpreted by the RS per policy**. Never create a rule "first-party client means any sent `role` is trustworthy".

## 8. OIDC: AS client and consumer of the ID token

OAuth 2.0 focuses on **resource access authorization**; OIDC adds an **identity authentication** protocol.

A first-party web app can be an **OIDC RP** signing users in via the organization's OP. A third-party service can also be an RP when users choose "Sign in with ...". In either case, an ID token:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "partner-accounting",
  "iat": 1893456000,
  "exp": 1893456900,
  "nonce": "request-bound-nonce"
}
```

is issued for the **client/RP with the matching `client_id`**, not an access token for `orders-api`. The RP must verify per OIDC Core: issuer, signature, audience, expiry, `nonce` when applicable, and profile constraints.

OIDC scopes like `openid`, `profile`, and `email` relate to identity services and user claims. They **are not permissions** to call business APIs.

### 8.1. "Sign in with" does not equate to delegated API access

When a user logs into a third-party app using the platform's OP, the app learns the user authenticated at the OP and receives allowed claims. That **does not mean** the app is authorized to read order history or payments from the platform's RSs.

To access resources, the client needs an **access token** with the appropriate audience/scope and an authorized grant; the RS still enforces resource permissions.

### 8.2. `offline_access` and refresh tokens

A third party may request `offline_access` in OIDC when wishing to operate while the user is absent. Yet this scope **does not guarantee the AS will issue a refresh token**; the decision still depends on client type, grant, consent, and OP policy.

The same holds for first-party apps: being organization-owned **does not make refresh tokens eternal**. The AS needs absolute/idle expiry, rotation or sender constraints where appropriate, and revocation mechanisms.

## 9. Issuing and managing permissions per client registration

The AS must record **who operates the client** and **what the client may be issued** before handling token requests. For third parties, registration typically captures extra details about the provider, redirect URIs, data handling, contractual terms, security contacts, and consent policies.

Illustrative **pseudoconfiguration**:

```yaml
# Illustrative policy only, not a standard OAuth configuration for a specific AS.
clients:
  shop-spa:
    relationship: first_party
    application_type: browser
    oauth_type: public
    allowed_grants: [authorization_code]
    require_pkce_s256: true
    allowed_scopes: [openid, orders:read, orders:create]
    allowed_resources: [orders-api]
    consent_policy: by_product_policy

  partner-accounting:
    relationship: third_party
    organization_id: partner-001
    oauth_type: confidential
    token_endpoint_auth: private_key_jwt
    allowed_grants: [authorization_code, refresh_token]
    redirect_uris:
      - https://partner.example.net/oauth/callback
    require_pkce_s256: true
    allowed_scopes: [openid, profile, orders:read]
    allowed_resources: [orders-api]
    consent_policy: explicit_or_previously_granted
    refresh_token_policy:
      rotation: true
      absolute_lifetime_days: 30

  warehouse-sync:
    relationship: first_party
    oauth_type: confidential
    token_endpoint_auth: mtls
    allowed_grants: [client_credentials]
    allowed_scopes: [inventory:sync]
    allowed_resources: [inventory-api]
    consent_policy: not_user_delegated
```

These values are **not standard enums/configs** to copy and run directly. Real AS implementations use their own schemas/frameworks. The key point is that `relationship` is only **one policy input**; `oauth_type`, authentication method, grants, redirect URIs, scopes, audience, consent, and token lifetimes must each be managed independently.

### 9.1. Client verification and partner onboarding

A third-party client may undergo:

- Verifying organization identity, domain/redirect URI ownership, security contacts, and data usage purpose.
- Reviewing sensitive scopes, refresh token storage practices, and data deletion workflows.
- Contracts, audits, quotas/rate limits, or sandbox/production environment gates.
- Processes for issuing and rotating client authentication keys; detecting token reuse and revoking compromised clients.

These steps strengthen **governance**, yet do not make an external client an unconditionally trusted source. AS/RS must **technically enforce** approved limits on every applicable flow.

### 9.2. App verification does not replace consent or resource policy

An approved app may obtain scope `orders:read`, yet only to read resources permitted by the user and contract. If an access token is presented for another tenant's order, the RS must deny it even if `client_id` belongs to an audited partner.

## 10. Client authentication is not resource authorization

For confidential clients, the AS may require:

| Method | Client proof | Risks to control |
| --- | --- | --- |
| `client_secret_basic` or suitable secret method | Client secret sent safely to token endpoint | Secret leaked in logs/configs; rotation and access control |
| `private_key_jwt` | Assertion signed by client's registered private key | Key protection, checking issuer/audience/time/`jti` of client assertion |
| mTLS client authentication | Trusted client certificate and proof in TLS handshake | PKI, renewal, proxy termination, and certificate validation |

A public client cannot become confidential simply because the API provider labels it first-party. A `client_secret` embedded in a JavaScript bundle, native app binary, or public source **cannot provide backend-grade confidentiality**.

To avoid confusion:

```text
Client authenticated?          -> AS knows which registered client is calling.
Grant/consent allowed?         -> What permissions can the client ask, and for which principal?
Access token audience valid?   -> Is this RS the intended target of the token?
Scope/resource policy valid?   -> Is this request permitted to act on the object?
```

Only when **all relevant constraints pass** may the operation proceed.

## 11. Java policy model: never escalate based on first-party status

The snippet below is **Java pseudocode**; interfaces illustrate AS responsibilities rather than an existing framework API:

```java
TokenGrant authorizeClient(
    AuthenticatedOrRegisteredClient client,
    OAuthGrant grant,
    Set<String> requestedScopes,
    Resource requestedResource
) {
    // 1. Client/grant authentication matching client type.
    clientPolicy.requireRegisteredAndEnabled(client);
    clientPolicy.requireAllowedGrant(client, grant.type());
    clientSecurity.verifyPerClientType(client, grant);

    // 2. Target/token scope cannot be unilaterally decided by the client.
    resourcePolicy.requireAllowedResource(client, requestedResource);
    Set<String> requestedOrDefault = requestedScopes.isEmpty()
        ? scopePolicy.defaultsFor(client, grant, requestedResource)
        : Set.copyOf(requestedScopes);

    if (!client.registeredAllowedScopes().containsAll(requestedOrDefault)) {
        throw invalidScope();
    }

    // 3. Policies evaluated independently of first-party label.
    Set<String> allowedByGrant = grantPolicy.allowedScopes(
        client, grant, requestedResource
    );
    Set<String> allowedByResource = resourcePolicy.allowedScopes(
        client, grant, requestedResource
    );
    Set<String> consentedOrExempt = consentPolicy.authorizedScopes(
        client, grant, requestedResource
    );

    Set<String> granted = intersection(
        requestedOrDefault,
        allowedByGrant,
        allowedByResource,
        consentedOrExempt
    );

    // An AS may reject outright if requested scopes cannot be granted.
    tokenPolicy.requireValidGrantForToken(client, grant, granted);

    // Only the AS issues tokens with decided aud/scope/lifetime.
    return tokenIssuer.issue(
        grant.subjectOrClientPrincipal(),
        client.registeredClientId(),
        requestedResource,
        granted,
        tokenPolicy.lifetimeFor(client, grant)
    );
}
```

Here `consentPolicy.authorizedScopes` must **interpret** delegated vs. non-delegated grants properly. For `client_credentials`, do not assume a resource owner directly consented; policy for the service principal supplies authorization. For first-party apps, `consentPolicy` may allow exemptions under defined conditions—never meaning permissions are always granted.

**Never copy this code into a production AS**: handling authorization codes, PKCE, redirect URIs, replay prevention, client authentication, token issuance, and security logging requires vetted frameworks or implementations matching the applicable OAuth/OIDC profile.

### 11.1. Resource server validation remains independent

```java
Response getOrder(String rawAccessToken, String orderId) {
    VerifiedAccessToken token = verifier.verify(
        rawAccessToken,
        "https://auth.shop.example.test",
        "orders-api"
    );

    if (!token.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }
    Order order = orders.find(orderId);
    if (order == null) {
        return notFound();
    }

    // Never grant blanket access just because client is first-party.
    if (!tenantPolicy.matches(token, order)
            || !authorization.canRead(token.subject(), order)) {
        return forbidden("not_authorized_for_resource");
    }
    return ok(order);
}
```

This example assumes a user-representing token. For an access token issued via `client_credentials`, `subject` may be a service principal and policy must evaluate service permissions rather than treating the service as a user. `verifier.verify` must thoroughly verify JWT signatures or opaque introspection, issuer/audience/type/time per contract.

## 12. Access tokens, refresh tokens, and storage in both models

| Factor | First-party client | Third-party client |
| --- | --- | --- |
| Access token | Must be protected even though the organization owns the client | Must be protected; leaks via a partner can cause unauthorized access |
| Refresh token | AS decides issuance; rotation, expiry, revocation per policy | Issue only when needed/permitted; usually requires strong lifecycle, consent, and audit controls |
| JWT vs. opaque | Chosen by AS/RS; client must not infer claims if token is opaque | Same; never depend on access token payloads without a contract |
| Client secret | Stored only in confidential components capable of protecting it | Confidential third party must protect secrets/private keys in its own systems |
| SPA/mobile | Public client even if "official"; PKCE, secure storage, XSS/malware defenses | Public client even if approved; requires the same appropriate protections |
| Token audience | Call only RSs present in granted `aud` | Never use a token for resource A to call resource B |
| Logging/telemetry | Never write raw tokens to logs, URLs, or traces | Same; requires auditing data sharing and partner incidents |

### 12.1. Where should tokens be kept?

- **Web backend/BFF:** prefer keeping access/refresh tokens **server-side** in a protected vault; the browser uses a `Secure; HttpOnly; SameSite` session cookie. The backend must still defend against CSRF since the browser sends session cookies automatically.
- **SPA:** if the app handles tokens in JavaScript, model XSS threats. `localStorage` is not immune to XSS; `HttpOnly` cookies reduce script-read exposure yet still introduce CSRF surface on cookie-authenticated endpoints.
- **Native mobile:** use OS-protected storage like Keychain/Keystore and avoid embedding extractable secrets in binaries.
- **Third-party backend:** client signing keys and refresh tokens stay solely on the partner backend with access controls/rotation—never sent to frontends or unrelated staff.

**Never choose token storage based solely on first-party/third-party labels.** Client type, which components access tokens, XSS/CSRF threat models, and revocation needs dictate the choice.

### 12.2. Refresh token rotation and lifetime

For public clients, OAuth 2.0 Security Best Current Practice (RFC 9700) requires the AS to protect refresh tokens via **sender-constrained refresh tokens or refresh token rotation** to detect/limit replay. For confidential clients, still enforce credential protection, client binding, expiry, and revocation.

One rotation approach:

```text
R0 issued -> valid refresh -> AS issues R1, R0 consumed
R1 used   -> AS issues R2, R1 consumed
R0/R1 reappears -> reject, evaluate reuse/family revocation
```

The AS must enforce **absolute expiry**, **inactivity expiry**, and token family state per policy. Rotation **does not automatically extend the grant or absolute deadline**, and revoking a refresh token **does not immediately invalidate all unexpired JWT access tokens** unless the RS implements supplementary state checks.

### 12.3. DPoP, mTLS, and stolen tokens

A leaked **bearer** access token can be replayed until expiration/revocation within its granted audience/scope. This applies equally to first-party and third-party clients.

The AS can issue **sender-constrained tokens** using DPoP (RFC 9449) or mTLS (RFC 8705) when architecture supports it, blocking attackers holding only the token string without the private key. However:

- Sender binding **does not replace** `aud` or `scope` checks.
- DPoP proofs must be checked per request, time, method/URI, key binding, and `jti` anti-replay; never cache "valid proof" across requests.
- mTLS proves possession of the private key during the TLS handshake; never pass self-asserted certificate headers across proxies/services and treat them as authenticated.
- Tokens compromised inside the same environment holding the private key remain at risk; storage, anomaly detection, revocation, and rate limiting are still needed.

## 13. Common risks with third-party clients

### 13.1. Consent phishing and over-scoped requests

A partner client may request broader scopes than the user expects. If the AS only shows an "Allow" button without clarifying the app, data, scope, and consequences, users are easily tricked into granting excessive access.

Mitigations:

- Clearly display app/operator identity and scopes in plain language matching actual permissions.
- Classify sensitive scopes, requiring review/verification and step-up when appropriate.
- Enforce **least privilege** and revocable consent.
- Never populate `client_name`, logo, or `scope_description` directly from unverified request parameters without checking registration.

### 13.2. Redirect URIs and code interception

Third-party clients typically have redirect URIs on partner-controlled domains. If the AS permits wildcards or unchecked open redirects, authorization codes can be sent to an attacker's endpoint.

- Register and match redirect URIs per OAuth BCP/profile rules.
- Use authorization code + PKCE `S256`.
- Protect `state`/session binding; add issuer checks (e.g., `iss` in authorization responses per RFC 9207) where appropriate to prevent mix-up.
- Avoid placing access tokens in URL fragments/queries via unnecessary flows; prevent code/token leaks in logs, history, and referrers.
- Confidential client backends must also authenticate at the token endpoint.

**PKCE and `state` are not synonymous**: PKCE binds the code to the client that created the challenge; `state` binds the authorization response to the user's request and session. Some profiles specify equivalent alternatives, yet CSRF defenses must never be dropped just because "the client is first-party".

### 13.3. Compromised partners and supply-chain risks

When a third-party backend is breached, attackers can steal **client secrets/private keys**, access tokens, and refresh tokens belonging to many users. This differs from a single user leaking their own token.

The AS/API provider must be able to:

- Disable individual `client_id`/credentials and revoke associated grants or token families.
- Rotate keys and require partners to register new credentials.
- Narrow scopes, restrict audiences/lifetimes, rate-limit, and detect anomalous traffic.
- Notify, audit, and review data permissions granted to the partner.

First-party applications also face **supply-chain risks** (CI/CD, libraries, malware), so internal apps must never be exempted from equivalent controls merely for sharing an organization.

### 13.4. Data sharing and out-of-protocol responsibilities

OAuth governs whether **a client can access resources through an API under policy**; it does not directly control how long a partner stores downloaded data, with whom they share it, or whether they delete it when a user withdraws consent. For third parties, establish contracts, privacy policies, data minimization, retention limits, audits, and revocation/erasure workflows outside the OAuth protocol.

**Revocation blocks future token access within the architecture's enforcement latency**; it cannot recall data the client already fetched without separate data-governance processes.

## 14. Common risks with first-party clients

### 14.1. "Same company" so skip API token checks

An internal microservice might trust an `X-User-Id` header set by the gateway. If the service can be called directly, an attacker or compromised workload can spoof any user/role.

Solution: the API gateway strips client-supplied identity headers, verifies tokens for exact issuer/audience/type, and uses **signed internal assertions** or authenticated mTLS service identities per the trust model. The service still enforces resource authorization.

### 14.2. Sharing one token across all APIs

A first-party app may call both `orders-api` and `billing-api`. A token with `aud=orders-api` must never be forwarded by default to `billing-api`. Use resource indicators (RFC 8707), separate tokens, or token exchange (RFC 8693) when supported to bound audience and scope.

### 14.3. Hardcoding client secrets in mobile/SPA

Because an app is "official", developers might embed `client_secret` in a mobile bundle or JavaScript. Attackers can extract the secret; the AS must never treat it as proof of a confidential client.

Classify mobile/SPA apps as **public clients**, apply authorization code + PKCE, and enforce appropriate client/device protections. If a confidential client is required, move the secret-holding component to a backend/BFF.

### 14.4. Trusting admin privileges sent from the frontend

An endpoint `POST /refund` must never trust `role=ADMIN` or `is_first_party=true` sent by the frontend. Even for first-party clients, data from a browser crosses an **untrusted boundary**. Authorization decisions must rely on verified tokens/context and backend business data.

## 15. Anti-patterns to avoid

| Mistake | Why is it dangerous? | Correct practice |
| --- | --- | --- |
| First-party = confidential | SPAs/mobile apps cannot keep secrets safe | Determine public/confidential by actual capability |
| Third-party = public | Partner backends can authenticate with keys/certificates | Classify client type independently of organizational relationship |
| Matching `client_id` suffices for official apps | `client_id` is a public identifier | Enforce grants, PKCE, redirect binding, and policy |
| First-party clients always get `admin:*` | Violates least privilege | Allowed scopes per registration and grant |
| Third parties receive whatever scopes the user clicks Allow on | Users cannot grant permissions they do not have | AS enforces client allowed scopes, user, and resource policy |
| Confidential client with secret can read all users | Client authentication is not user authorization | Verify delegated grant/consent or service principal |
| AS omits `state`/PKCE for first-party | Login CSRF/code injection/interception | Protect flows per threat model and OAuth BCP |
| Third party collects user passwords to get tokens | Exposes credentials and breaks separation of concerns | Redirect to AS with code + PKCE |
| Using ID tokens to call APIs | ID tokens target the RP, wrong token purpose | Use access tokens with right audience and scope |
| Verifying only `iss` and skipping `aud` | Tokens for other APIs are accepted erroneously | Each RS validates its own audience |
| Forwarding access tokens across every microservice | Exposes bearer tokens, wrong audiences | Target-specific tokens/exchange or protected assertions |
| Only hiding UI buttons instead of checking scope at API | Clients can invoke APIs directly | Enforce scope/tenant/owner/resource state at RS |
| Unbounded or unrevocable refresh tokens | Stolen tokens keep minting access tokens indefinitely | Expiry, rotation/sender constraints, revocation |
| Verified third parties exempt from audits | Partners can still be breached or misuse data | Monitoring, reviews, contracts, and incident response |
| Assuming consent withdrawal deletes already-downloaded data | OAuth revocation does not retroactively wipe copies | Out-of-band erasure/retention workflows |
| Same-domain first-party needs no CSRF protection | Cookies auto-attach; subdomains can be compromised | SameSite + CSRF token/Origin and XSS defenses |
| Letting `client_credentials` services impersonate users | Service principal tokens are not user logins | Clear service policy; use delegation if user context is needed |
| Assuming signed JWTs need no revocation policy | Offline JWTs remain usable until `exp` | Short TTL, dynamic permission checks, introspection/denylist if needed |

## 16. Case study: bank and budgeting application

### 16.1. Context

`Bank-A` operates an AS, an accounts API, and an official mobile app. Partner `Budget-B` wants to offer expense categorization for bank users.

```text
Bank-A
  AS: auth.bank-a.example.test
  RS: accounts-api
  First-party client: bank-a-mobile

Budget-B
  Third-party client: budget-b-backend
  Redirect: https://budget-b.example.net/oauth/callback

User U: account owner permitted to read via API
```

Business requirement: `Budget-B` may only read transactions from accounts the user authorized, never transfer funds.

### 16.2. Proper design

1. Bank-A registers `budget-b-backend` as a confidential third-party client, verifies organization/redirect URI, and restricts scope to `accounts:read`.
2. The user initiates connection from Budget-B and is redirected to Bank-A's AS via authorization code flow with PKCE.
3. The AS authenticates the user, presents accurate consent, and grants read permission only if user/policy permits.
4. Budget-B's backend authenticates at the token endpoint and receives an access token with **`aud=accounts-api`**, `scope=accounts:read`, and an appropriate lifetime.
5. Budget-B calls only `accounts-api`. The RS validates signature or opaque introspection, issuer, audience, scope, lifetime, and account ownership.
6. If issued a refresh token, Budget-B stores it on its backend with rotation, expiry, and client binding—never sending it to the browser.
7. When the user disconnects, Bank-A revokes the corresponding grant/tokens per policy; Budget-B stops syncing and handles previously fetched data per regulations.

### 16.3. Denial scenarios

| Scenario | Security outcome |
| --- | --- |
| Budget-B additionally requests `payments:write` outside registration | AS denies outside policy |
| Budget-B sends access token with valid issuer but `aud=accounts-api` to payments API | Payments API rejects wrong audience |
| Budget-B edits JWT JSON to add `accounts:admin` | Invalid signature; RS rejects |
| Budget-B holds `accounts:read` but tries to read another user's account | RS rejects per object permissions |
| User withdraws consent before refresh token reaches absolute expiry | AS rejects refresh per grant state |
| Confidential client secret is leaked | Bank-A revokes/rotates credentials and grants per playbook |
| Budget-B retains exported data after revocation | Requires data governance outside OAuth; token revocation does not delete copies |

### 16.4. How does the first-party model differ?

When `bank-a-mobile` views balances, the AS may streamline consent under first-party policy. Yet the mobile app remains a **public client**, requiring PKCE, on-device token protection, exact audience/scope, and account permission enforcement at the RS. An "official app" that gets reverse-engineered or compromised by malware can leak access tokens just like any other public client.

## 17. Test matrix for first-party and third-party clients

| Test case | Condition | Expected outcome |
| --- | --- | --- |
| First-party SPA registered public | `client_id=shop-spa`, valid code + PKCE | AS handles per grant/policy, without demanding embedded secret |
| Third-party SPA registered public | External client with valid PKCE and redirect | May be issued per policy; never blindly rejected just for being third-party |
| Third-party confidential backend | Valid private-key JWT/mTLS auth | AS identifies client; permissions still depend on grant/consent |
| First-party confidential backend | Valid client auth | Does not automatically grant administrative scopes |
| Copying official app's `client_id` | Request lacks valid session/grant/PKCE | Does not obtain first-party tokens/permissions |
| Embedding `client_secret` in SPA | Credential readable in bundle | Not treated as a safe confidential secret |
| Third party requests scope outside allowed | `accounts:read payments:write` | AS rejects or withholds out-of-policy scope |
| User consents yet lacks permission | User tries to authorize access to another's account | Does not grant access beyond user/resource policy |
| AS issues narrower scope than requested | Grants only `accounts:read` | Client uses only granted scope without assuming dropped scopes |
| Authorization code missing valid PKCE | Wrong/missing `code_verifier` per profile | Cannot exchange code |
| Redirect URI mismatch | Attacker passes redirect to another host | AS rejects |
| Wrong OAuth callback `state` | Code/response tied to wrong session | RP/client rejects |
| Client uses password grant to collect passwords | Third party asks directly for username/password | Disallowed in modern BCP designs |
| First party receives ID token | `aud=shop-spa` | Client verifies OIDC; never uses ID token to call APIs |
| Third party receives ID token | `aud=partner-accounting` | RP verifies OIDC; gains no automatic API access |
| Access token wrong issuer | `iss` untrusted by RS | RS rejects |
| Access token wrong audience | `aud=payments-api` sent to `accounts-api` | RS rejects |
| JWT scope tampered | Modified `scope` without valid signature | RS rejects |
| Opaque token `active=false` | Revoked by AS | RS rejects |
| Opaque token lacks resource binding | Introspection returns only `active=true`, contract does not confirm audience | RS does not blindly treat as valid for any API |
| Token right scope, wrong owner | Account belongs to another user | RS rejects resource access |
| Service token `client_credentials` | No end user directly consenting | Enforced per service principal policy |
| Stolen token replayed at right audience | Bearer token leaked before expiry | Replay risk exists; TTL/sender binding/revocation must mitigate |
| Old refresh token after rotation | Re-presenting consumed token | AS rejects and handles reuse per policy |
| Third party disabled | Client registration locked | Blocks new tokens/refreshes outside policy |
| First-party app breached | Internal service/token credentials stolen | Apply revocation and incident response; no exemption for first-party |
| Partner loses consent | User withdraws permission after data was fetched | Stop new access and enforce retention/erasure policy |
| Gateway forwards wrong-resource token | Token from right AS but `aud` differs from RS | Never forward/bypass audience; RS rejects |

For reliable testing, use a **real authorization server/resource server or equivalent test harness**, genuinely signed tokens, and forged tokens—never merely mutate JSON payloads and run string comparisons. Test public/confidential status, consent, grants, audiences, revocation, and owner/tenant checks independently to pinpoint exact failure sources.

## 18. Design and operations checklist

1. **Define party by context:** first-party/third-party relative to which AS/RS/organization? Who owns, operates, and processes data?
2. **Do not conflate classification axes:** is the app public or confidential based on credential-protection capability, independent of ownership?
3. **Separate client registrations:** does each SPA/mobile/backend/partner have its own `client_id`, grants, redirect URIs, auth methods, scopes, and resources?
4. **Secure authorization flows:** do public clients use code + PKCE, and confidential clients authenticate at the token endpoint with redirect/state/issuer binding per profile?
5. **Minimal scope/audience:** does the AS bound requested → allowed → granted, issue tokens to exact RSs, and avoid sharing tokens across mismatched audiences?
6. **Policy-driven consent:** are app, operator, data, and actions clear, never treating a consent click as overriding user rights or contracts?
7. **Proper OIDC roles:** does the RP validate ID tokens with `aud=client_id`, while RSs consume access tokens with valid audience, type, issuer, and expiry?
8. **API authorization:** does the RS verify scope, client/principal if needed, owner, tenant, limits, and resource state—never trusting browser-sent roles?
9. **Refresh/token lifetimes:** are issuance, storage, rotation/sender constraints, absolute/idle expiry, and revocation suited to client type and risk?
10. **Storage:** do backends hold secrets/refresh tokens server-side, SPAs/mobile apps avoid embedded secrets, and session cookies apply CSRF/XSS defenses and suitable `SameSite`?
11. **Incident response:** can individual clients/grants/token families be revoked, keys rotated, token theft/replay investigated, and revocations propagated to RSs within target latency?
12. **Third-party governance:** are sensitive scope reviews, audits, contracts, data minimization, and disconnect/erasure workflows in place?
13. **Gateway/microservices:** never trust client-asserted identity headers, never skip `aud` on internal hops, and use token exchange/internal assertions when needed?
14. **Observability/testing:** avoid logging raw tokens, track grant/consent/revoke metrics, and cover client type, relation, scope, aud, redirect, PKCE, and object-level authorization with negative tests?

## Summary

**First-party client** and **third-party client** describe an application's relationship to the organization owning/operating the resources, **not two security classes automatically validated by OAuth 2.0**. Both are clients in the four-role OAuth model; each client must still be classified as **public or confidential** and registered with proper grants, redirect URIs, permissions, and authentication methods. First-party clients may receive streamlined consent under organizational policy, yet **must never bypass token checks or auto-escalate privileges**. Third-party clients can be confidential and legitimately authorized once the AS verifies registration, grant, consent, and policy, yet never become resource owners.

In both models, **the authorization server governs issuance**, access tokens carry **issuer, audience, scope, and lifetime**, and **the resource server verifies tokens and enforces permissions on real resources**. Refresh tokens must be protected, bounded, rotated/revoked by risk; OIDC ID tokens serve the client rather than replacing access tokens. Remember that **organizational relationships provide policy context—they never replace cryptographic validation, least privilege, consent, secure token storage, and theft/replay defenses**.

**References:** RFC 6749 (The OAuth 2.0 Authorization Framework: Roles, Client Types, Client Registration, and Grants); RFC 7636 (Proof Key for Code Exchange); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6750 (Bearer Token Usage); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 8693 (Token Exchange); RFC 8705 (OAuth 2.0 Mutual-TLS); RFC 9449 (DPoP); RFC 9207 (Authorization Server Issuer Identification); OpenID Connect Core 1.0.
