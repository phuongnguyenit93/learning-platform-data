# How Are Authentication and Authorization Related?

Successfully logging into a system does not mean a user is allowed to view all data or perform every operation. That is why **authentication** and **authorization** (access control) must always be distinguished, especially in systems using access tokens, JWTs, OAuth 2.0, and OpenID Connect (OIDC).

The two core questions are:

- **Authentication — Who is interacting with the system?** The system verifies proof of identity for a user, application, or service.
- **Authorization — What is that principal allowed to do, on which resource, and under what circumstances?** The system evaluates the request against granted permissions and actual access policies.

For example: Alice logs in with a valid account and receives an access token. The API confirms the token is valid, yet Alice still cannot read Bob's invoice. Authentication succeeded; the authorization decision for that invoice must be **deny**.

## 1. Distinguishing the Two Concepts

| Aspect | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Question | Who is the principal? Is the identity proof valid? | Does the principal have permission to perform this action on this resource? |
| Common inputs | Password, passkey, MFA, client certificate, login session; in some flows, information confirmed by a token issuer | Identified principal, action, resource, scope, roles, ownership, tenant, and policy conditions |
| Outcome | A verified identity/principal context at a given level of assurance, or authentication failure | Allow or deny a specific request |
| Scope | Logging into an app, authenticating a client with a token server, verifying token origin per system design | Checking permission to call APIs, access individual records, admin operations, contextual permissions |
| Common HTTP errors in APIs | **401 Unauthorized** when valid authentication credentials are missing | **403 Forbidden** when a valid context exists but permissions are insufficient |

**AuthN and AuthZ are closely related, not synonymous.** In many private APIs, AuthN (or verifying a trusted access token) establishes the principal context used by AuthZ to make decisions. However, public resources may still be accessible by policy without logging in; conversely, being logged in does not automatically grant permissions.

An AuthZ decision typically involves four components:

1. **Principal:** Alice, the billing application, or an internal service.
2. **Action:** read, create, update, delete, approve.
3. **Resource:** invoice #42, customer account, admin API.
4. **Context:** tenant, time, ownership relationship, organizational policy, authentication level, or risk.

Asking "Does Alice have permission to read invoices?" is not enough. The accurate question is: "Is Alice allowed to read **invoice 42 belonging to tenant A** at the time of the request?"

## 2. Where Do Tokens Sit Between AuthN and AuthZ?

A **security token** is information issued by a trusted issuer for another principal to use within a defined scope. A token can carry or reference **claims** (attributes asserted by the issuer), such as principal identity, intended recipient, expiration, and scopes.

In a typical OAuth 2.0 architecture:

| Component | Primary responsibility |
|---|---|
| **User / resource owner** | Owns protected data or access rights; may participate in authentication and consent steps |
| **Client** (web, mobile, backend) | Requests and uses access tokens according to permitted flows |
| **Authorization Server (AS)** | Authenticates users/clients through appropriate mechanisms, enforces grant policies, issues tokens |
| **Resource Server (RS)** | API receiving access tokens, validating tokens, and deciding whether to allow resource access |
| **Identity Provider (IdP)** | Provides identity/authentication services; in practice, may be the same system as the AS |

**Three things must be viewed separately:**

1. **Authentication at the AS/IdP:** For example, Alice uses a passkey and MFA to log in. This is an identity authentication event.
2. **Access token verification at the API:** The API checks whether the token was truly issued by a trusted party, is still valid, and is intended for this API. With a bearer token, the API knows the caller **possesses a valid token**, though that does not prove the current bearer is definitely Alice.
3. **Authorization at the API:** Uses verified claims and application data/policies to decide whether Alice is permitted to read invoice 42.

### Example Login-Then-API-Call Flow

The following diagram illustrates the concept using **Authorization Code + PKCE**. Browser redirect details, session management, and consent steps are omitted.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client application
    participant AS as Authorization Server / IdP
    participant API as Resource Server (API)
    participant DB as Data and policy
    U->>C: Wants to view invoice 42
    C-->>U: Redirects to login/authorize
    U->>AS: Completes authentication
    AS-->>C: Authorization code via redirect
    C->>AS: Exchanges code and code_verifier
    AS-->>C: Access token (+ ID token if using OIDC)
    C->>API: GET /invoices/42 with access token
    API->>API: Verifies signature or introspection, iss, aud, exp...
    API->>DB: Checks scope, tenant, ownership, and policy
    DB-->>API: Information for decision
    API-->>C: Returns data or denies
~~~

Key takeaway: **an AS issuing a token does not replace the API in deciding specific access permissions.** The AS may grant an invoice-reading scope; the API must still check permissions on each invoice and ensure tenant boundaries are not crossed.

## 3. Distinguishing Tokens Used for Authentication vs. Tokens Used for Access

The generic term "token" makes it easy to misuse token types:

| Token type | Purpose | Correct user/recipient | Security notes |
|---|---|---|---|
| **Access token** | Provides capability to call resources/APIs within granted scope | Resource Server | Must check expiration, issuer, audience, permission scope, and resource policies; does not imply all actions are allowed |
| **ID token (OIDC)** | Conveys information about the authentication event and user to the client | OIDC client is the intended recipient | **Do not use an ID token as an access token** to call APIs |
| **Refresh token** | Obtains new access tokens without repeating the full token issuance flow | Authorization Server when the client sends a refresh request | Do not send to resource APIs; requires strict storage, usage limits, and appropriate rotation/revocation |

**OAuth 2.0 is primarily an access delegation framework.** It defines how a client obtains and uses access tokens to reach resources. **OIDC builds on OAuth 2.0** to add a user authentication layer and ID tokens; using plain OAuth 2.0 does not mean you have a standardized login protocol for the client.

An access token **can be** either a JWT or an opaque token:

- **JWT** has a header, payload, and signature structure; the API can verify signature and claims locally if deployed in that model. The signature guarantees integrity and confirms the signer under a trusted key; **it does not encrypt or hide the payload contents**.
- **Opaque token** is a reference string with no direct meaning to the client/API. The API can call an **introspection** endpoint or use a trusted lookup mechanism to find out whether the token is active and what attributes it carries.

**JWT/opaque** is a representation or verification method; **access/ID/refresh** is a usage role. These are two different axes. One cannot conclude a string is a valid access token merely because it looks like a JWT.

## 4. Claims Establish Context, Not All Permissions Automatically

Suppose an invoice management API receives an access token with the following JWT payload (illustrative values, not a directly usable token):

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "invoices-api",
  "iat": 1800000000,
  "exp": 1800003600,
  "scope": "invoice:read",
  "tenant_id": "tenant-a"
}
~~~

Common claims and their meanings:

| Claim | Explanation | What must be checked or understood properly |
|---|---|---|
| **iss** (issuer) | Who issued the token | The API accepts only configured trusted issuers |
| **sub** (subject) | Subject of the token | Can be a user **or** a client/service depending on the flow; do not assume it is a logged-in user |
| **aud** (audience) | Intended recipient of the token | Must include the target API; a token for API A must not automatically work on API B |
| **iat / nbf / exp** | Issued at / not valid before / expiration time | Enforce applicable time boundaries; allow only small, intentional clock skew |
| **scope** | Scope of permissions granted by the AS | Only **one condition**; an invoice-reading scope does not imply permission to read all invoices |
| **tenant_id** | Tenant boundary, if the system defines this claim | Must be issued by a trusted source and matched against the actual data's tenant |

Custom claims such as **tenant_id**, **roles**, or **permissions** do not share uniform semantics across all systems. The API must agree on a claims contract with the AS, validate the token before using them, and trust only attributes guaranteed by the AS.

When receiving a token, the API must verify it according to the chosen format and architecture:

1. **Origin and integrity:** For JWTs, verify the signature using a trusted issuer's key, allow only expected algorithms, and handle key rotation; for opaque tokens, look up/introspect over a secure channel.
2. **Intended purpose:** Is this truly an access token meant for this API? Check **aud**, **iss**, and token type/profile where applicable; do not accept ID tokens as access passes.
3. **Status and time:** Is the token still valid (**exp**, **nbf**, introspection status, or revocation mechanism active in the architecture)?
4. **Scope and policy:** Does the scope match the endpoint? Does the principal have a valid relationship with the data? Does it cross tenant, organization, or business rule boundaries?

Only after the necessary trust checks succeed may you rely on **sub**, **scope**, or **tenant_id** to make authorization decisions. Reading a JWT payload without verifying its signature is not authentication.

## 5. Full Example: Reading an Invoice

The client requests:

~~~http
GET /invoices/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
~~~

Suppose the access token is valid, with **sub=user-123**, **scope=invoice:read**, **tenant_id=tenant-a**. Invoice record 42 in the database has:

~~~json
{
  "id": 42,
  "ownerId": "user-456",
  "tenantId": "tenant-a",
  "total": 2500000
}
~~~

The token is technically valid; the invoice-read scope is also present. However, **ownerId** differs from **sub**. If policy permits reading only one's own invoices, the API must deny the request.

The pseudocode below shows the **order of checks**, not a complete implementation library:

~~~text
function readInvoice(request, bearerToken, invoiceId):
    token = validateAccessToken(
        bearerToken,
        expectedIssuer = "https://login.example.test",
        expectedAudience = "invoices-api",
        enforceTimeValidity = true
    )
    if token.invalid:
        return HTTP_401

    if not token.scopes.contains("invoice:read"):
        return HTTP_403

    invoice = database.findInvoice(invoiceId)
    if invoice == null:
        return HTTP_404

    if invoice.tenantId != token.claims.tenant_id:
        return HTTP_403_or_404_by_policy

    if invoice.ownerId != token.subject:
        if not policy.permits(token.subject, "invoice:read:any", invoice):
            return HTTP_403_or_404_by_policy

    return HTTP_200_with_invoice
~~~

In multi-tenant systems, data queries should be scoped by tenant at the data access layer itself (combined with policy checks) to reduce cross-tenant data exposure risks. Returning **404** instead of **403** when a resource belongs to someone else can be chosen to avoid leaking resource existence, but it must never replace actual permission checks.

Comparing several scenarios:

| Scenario | Token validation (AuthN/trust context) | Authorization (AuthZ) | Typical result |
|---|---|---|---|
| Alice has read scope, invoice belongs to Alice and matching tenant | Pass | Pass | **200 OK** |
| Alice has read scope, invoice belongs to Bob | Pass | Denied due to ownership | **403** or **404** per policy |
| Alice lacks read scope | Pass | Denied due to scope | **403 Forbidden** |
| Token expired | Fail | Not evaluated using untrusted token data | **401 Unauthorized** |
| Token issued for another API (wrong **aud**) | Fail | Not evaluated | **401 Unauthorized** |
| Token valid for tenant A, invoice belongs to tenant B | Pass | Denied due to tenant boundary | **403** or **404** per policy |
| Service holds access token from **client_credentials** | May pass | Check **service permissions** per separate policy, do not assume it is Alice | Depends on granted permissions |

**401 and 403 are different:** APIs usually return **401** when authentication credentials are missing or invalid (with a **WWW-Authenticate** challenge for bearer tokens). If the token is valid but lacks scope/permissions, the API usually returns **403**. For example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
~~~

## 6. Scopes, Roles, and Data Permissions Solve Different Problems

**Scope** describes the boundaries of permissions granted to the client via the token (e.g., **invoice:read**, **invoice:write**). **Roles** such as **ADMIN** or **ACCOUNTANT** typically describe an organizational role. **Object-level permissions** answer who may act upon a specific invoice.

These three factors can combine:

~~~text
Permit(request) =
    valid_access_token
    AND has_required_scope
    AND role_or_business_permission_allows_action
    AND resource_belongs_to_allowed_tenant
    AND ownership_or_relationship_policy_allows_access
~~~

This is an illustrative model, not a mandatory rule for every endpoint. A public API may not require a token; an internal service might rely on client-specific permissions. What matters is that the policy explicitly specifies **principal, resource, and action**, rather than treating "having a token" or "having a role" as a sufficient condition.

For instance, an **ADMIN** of tenant A is not automatically an ADMIN of tenant B. Similarly, **invoice:read** might allow calling the invoice-reading endpoint while still requiring an ownership check; whereas **invoice:read:any** takes effect only if the API's policy actually defines and permits that broader privilege.

## 7. How Does This Relationship Change Across the Token Lifecycle?

| Stage | Relation to authentication | Relation to authorization and risks |
|---|---|---|
| **Issuance** | AS/IdP authenticates user or client depending on grant type; establishes subject | AS applies issuance policy, consent when needed, and limits scope/audience/lifetime |
| **Token transmission** | Client proves it holds a token; a bearer token can be used by anyone who steals it | TLS and secure token storage help prevent access hijacking |
| **API verification** | Resource Server verifies the token is trusted and valid | API checks scope, tenant, roles/permissions, and actual data on every protected request |
| **Expiration / renewal** | Access token expires; refresh token (if present) is sent to AS per client policy | AS can re-evaluate permissions during refresh; revoked permissions may need earlier reflection |
| **Logout / revocation** | Login session at IdP/client may end | Must not assume all issued JWT access tokens immediately become invalid; depends on verification method, lifetime, and revocation mechanism |

A self-verifying JWT access token typically lets the API process requests without calling the AS on every call. In exchange, when a user is locked out or permissions are revoked mid-lifetime, the API **does not automatically know immediately** without additional mechanisms, such as short-lived tokens, session/permission status checks, revocation lists, or an introspectable token architecture. With introspected opaque tokens, revocation effectiveness also depends on how the AS updates state and the API's cache duration.

**Refresh tokens** carry special value because they can mint new access tokens. The system must protect storage, bind them to clients, apply rotation or sender-constraining where appropriate, and revoke them upon detecting abuse. A refresh token is not direct permission to read resource server data.

## 8. Common Security Misconceptions

**"Login succeeded, so any API can be called."** False. Login only resolves identity within authentication boundaries. Each API and resource still needs an appropriate authorization policy.

**"A JWT with a valid signature means the request is safe."** False. The JWT must also have the correct **issuer**, **audience**, expiration, token type, and API conditions. A signature does not prove the current bearer of a bearer token is the legitimate principal.

**"Having read scope lets you read every record."** False. Scope does not replace ownership checks, tenant isolation, entity relationships, or business constraints.

**"An ID token is a JWT so it can be sent to APIs."** False. ID tokens serve the OIDC client and have a different audience/scope; APIs require an access token meant specifically for that API.

**"Logging out or changing passwords immediately invalidates all access tokens."** Not necessarily. Invalidation capability depends on token lifecycle policy and whether the API checks revocation status.

**"OAuth 2.0 always proves a user is logged in."** False. The **client_credentials** grant is an example where an API receives a token for a **client/service**, with no end user necessarily involved. Authorization must rely on the actual client identity rather than attributing an imaginary user's permissions.

### Protecting Trust Boundaries

- Accept access tokens only from configured **issuers**; verify signatures/algorithms/keys or introspection according to the trust model.
- Check **audience** to prevent tokens issued for other services from being misused; distinguish ID tokens from access tokens.
- Use **HTTPS/TLS**, and protect tokens from logs, URLs, malicious JavaScript, or unsuitable storage environments. For browser apps, consider token storage architectures that minimize XSS surface and protect against CSRF when using cookies.
- Mitigate the impact of stolen access tokens with **short lifetimes**, minimal scopes, monitoring, and suitable revocation mechanisms. Sender-constrained tokens (such as mTLS or DPoP) can limit reuse of leaked tokens when implemented properly.
- Enforce **per-object** authorization and tenant boundaries at the API/data layer. Do not trust roles, tenants, or user IDs self-reported by the client unless verified and matched.
- Avoid putting secrets or unnecessary personal information into JWT payloads, because standard signed JWTs are **readable**, even though they cannot be validly modified without the signing key.

## 9. Self-Check Through a Scenario

An API using JWTs accepts any token with a valid signature and the **orders:read** scope. A user belonging to organization A calls **GET /organizations/B/orders/99** and receives organization B's order.

**Question:** Both login and signature verification succeeded. What is the system missing?

**Analysis:**

1. If the API has not checked **aud**, tokens meant for other services are also at risk of being accepted: the token purpose verification step is missing.
2. Even if **aud** is correct, the API must still verify whether organization B falls within the principal's access permissions: this is a **resource/tenant authorization vulnerability**.
3. The **orders:read** scope only indicates the token has an order-reading scope as defined by the system; it **does not** grant permission to read orders from every organization.

When designing or reviewing a token-protected endpoint, answer in order:

1. **Who authenticated the principal, by what mechanism, and when?**
2. **What does the API base its trust in the token on: issuer, key/signature or introspection, audience, expiration, and status?**
3. **Does the token represent a user or a client/service?**
4. **Which scopes/permissions permit the requested action?**
5. **Which policy enforces permissions on the specific record, tenant, and business conditions?**

If only the first three questions can be answered, the system has part of a trust context, yet **has not proven that the specific request should be permitted**. That is the critical boundary between authentication, token verification, and authorization.
