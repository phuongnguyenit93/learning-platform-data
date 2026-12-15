# Audience Limits Where a Token Can Be Used

Suppose an application has two APIs: **Orders API** for managing orders and **Payments API** for managing payments. A client receives a valid access token to call the Orders API, and then tries sending that exact same token to the Payments API. Even if the token has not expired, its signature is completely valid, and the same Authorization Server issued tokens for the entire system, **the Payments API must still reject it if the token was not issued for the Payments API**.

That boundary is expressed through the concept of **audience**: the party or group of parties for which the token is intended. In JWT, audience usually appears under the **aud** claim. When used properly, audience prevents a token issued for service A from being mistakenly accepted at service B. This is an essential layer of defense in the trust model, alongside **issuer**, **signature**, **expiration**, **scope**, and resource-level authorization policies.

This lesson belongs to the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content ties into the secure token lifecycle in OAuth 2.0/OIDC, distinguishing JWT and opaque access tokens, Resource Server authorization, revocation, and risks when a bearer token is stolen or forwarded to the wrong recipient.

After this lesson, you will be able to:

- Explain how **audience identifies where a token is permitted to be received**, distinct from issuer, subject, client ID, and scope.
- Understand how the **aud** claim is represented and how a Resource Server must validate it.
- Distinguish the audience of an **OAuth access token** from an **OIDC ID token**.
- Design token issuance flows for the target API, including API-to-API calls, multi-tenant systems, and tokens with multiple audiences.
- Detect **token substitution**, **confused deputy**, and reuse of another service's token.

## 1. What Question Does Audience Answer?

In a token-based system, the following pieces of information serve different roles:

| Information | Question Answered | Example |
|---|---|---|
| **Issuer – iss** | Who issued the token that the system chose to trust? | https://auth.example.org |
| **Subject – sub** | Which subject is the token about? | user-42 or service-account-7 |
| **Client – client_id** | Which OAuth client was issued the token? | shop-web |
| **Audience – aud** | Where/for whom is the token intended to be used? | orders-api |
| **Scope** | Which permission scopes were granted to the token? | orders:read |
| **Resource policy** | Is the subject allowed to operate on a specific resource? | user-42 is allowed to view order-900 of tenant T17 |

For JWTs, the **aud** claim is defined in RFC 7519. Its value can be **a string** or **an array of strings** representing the intended recipients. Each recipient of a JWT must verify that it is itself identified in the audience; a JWT that has an aud claim where the recipient does not belong to the audience must be rejected.

Example of a JWT access token payload intended for the Orders API:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "example-token-901"
}
~~~

This is an **illustrative payload**, not a usable signed token. In a real system, the Resource Server must also verify the token format/type, signature or introspection, issuer, validity window, and revocation policy. **aud=orders-api** means the token is directed toward the Orders API per the contract between the issuer and the API; it **does not mean** that anyone holding the token has permission to view all orders.

A JWT signed only with JWS typically has a payload that is **readable via Base64url-decoding**. Audience restricts **where the token is accepted**; it does not hide token contents or by itself prevent others from copying a bearer token.

## 2. Audience Creates a Boundary Between Resource Servers

In OAuth 2.0, the **Authorization Server** issues access tokens; the **client** presents the token to the **Resource Server** to call protected resources. One Authorization Server can issue tokens for multiple Resource Servers. Therefore, simply knowing a token comes from a shared issuer is **not enough** for an API to accept the token.

~~~mermaid
flowchart LR
    AS["Authorization Server<br/>Trusted Issuer"] -->|"Access token: aud=orders-api"| C["Client"]
    C -->|"Bearer token"| O["Orders API"]
    C -.->|"Same token"| P["Payments API"]
    O --> V1["Verify signature, iss, aud,<br/>scope, and order permissions"]
    P --> V2["Verify aud: missing payments-api<br/>=> reject"]
~~~

Suppose two requests carry **the same token**:

~~~http
GET /orders HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token-for-orders-api>
~~~

~~~http
GET /payments HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token-for-orders-api>
~~~

Assume both APIs trust **https://auth.example.org**. For the Orders API, aud=orders-api may be valid. For the Payments API, **the audience does not match**, so the token is rejected **before** evaluating payment permissions. Even if a **scope=payments:read** claim were mistakenly included in a token with aud=orders-api, it still **does not make the token valid for the Payments API**.

This boundary reduces the risk of **cross-resource token reuse**: a token leaked at one service's API or client will not automatically become a usable credential at another service if each Resource Server enforces audience properly.

## 3. How Is Audience Determined at Token Issuance?

Audience is the result of **token issuance policy** and configuration between the Authorization Server and the Resource Server, not an arbitrary string that a client declares on its own and gets honored by default.

In OAuth 2.0, a client can request access to a specific resource according to what the Authorization Server supports. **Resource Indicators for OAuth 2.0 (RFC 8707)** defines the **resource** parameter to express the requested target resource in an authorization request or token request in supported flows. The Authorization Server must decide which resources are permitted to be granted and which resource the token is intended for.

Illustrative example of an authorization request with a resource indicator, omitting additional OAuth flow parameters to focus on the meaning:

~~~text
resource=https://api.example.org/orders
scope=orders:read
client_id=shop-web
~~~

The Authorization Server can map the resource indicator **https://api.example.org/orders** to the logical audience identifier **orders-api** in the access token if that is the agreed contract. There is no universal rule that the **aud** value must always be a URL, must be the exact **resource** value, or must be the request hostname. What matters is that the issuer and Resource Server agree on the identifier, and the Resource Server enforces matching according to the contract.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    C->>AS: OAuth flow, request resource=Orders, scope=orders:read
    AS->>AS: Verify client, grant, and allowed resource
    AS-->>C: Access token with aud=orders-api
    C->>O: Bearer access token
    O->>O: Validate issuer, signature, audience, expiration
    O->>O: Check scope and permissions on order
    O-->>C: Policy-compliant response
~~~

Three easy-to-confuse points:

1. **Client ID is not the default audience of an access token.** The client is issued the token; the Resource Server is the intended recipient of the access token.
2. **Scope does not determine audience on behalf of the issuer.** A scope string named after a service does not prove the token was issued for that service.
3. **A resource indicator does not grant permissions by itself.** The client can request a resource, but the Authorization Server must authenticate, apply policies for the client/subject, and reject or narrow invalid requests.

Not every Authorization Server implements RFC 8707. Other systems may choose audience based on client registration, API identifier, token endpoint, or issuance policy. Regardless of the issuance mechanism, **the Resource Server must still know its own valid audience**.

## 4. What Process Does a Resource Server Follow to Validate Audience?

### 4.1. For Self-Contained JWT Access Tokens

The Resource Server must verify the token according to the chosen profile, not just search for a string in the payload. Typical process:

1. **Identify accepted token types:** the API only accepts access tokens belonging to the configured profile/issuer; do not accept ID tokens or refresh tokens used out of context.
2. **Verify source:** validate the signature using the issuer's trusted keys, restrict allowed algorithms, and verify the **iss** claim matches the configured issuer. Do not fetch keys from arbitrary URLs supplied by the token header.
3. **Verify audience:** retrieve the audience identifier from the API's trusted configuration (e.g., **orders-api**) and verify it appears validly in the **aud** claim.
4. **Verify validity:** check **exp**, **nbf** (if present), clock skew policy, and revocation/key/issuer status per the architecture.
5. **Verify authorization:** match scopes accurately per endpoint; evaluate subject, client, tenant, ownership, and resource state before allowing access.

Do not take the aud value from the token to "reverse-configure" the name of the receiving API; the verifier must have an **expected audience independent of the token**. If the API policy requires an audience but the JWT lacks **aud**, it must **reject**, not default to treating the token as valid for all services.

Illustrative pseudocode example:

~~~text
verifyForOrdersApi(request):
    token = requireBearerAccessToken(request)
    if token missing:
        return 401

    verified = trustedJwtVerifier.verify(
        token,
        issuer = "https://auth.example.org",
        allowedAlgorithms = configuredAlgorithms,
        expectedTokenType = "access_token"
    )
    if verified invalid:
        return 401

    audiences = parseAudienceAsStringOrStringArray(verified.claims.aud)
    if audiences invalid or "orders-api" not in audiences:
        return 401

    if tokenExpiredOrNotYetValid(verified.claims):
        return 401

    if not hasExactScope(verified.claims.scope, "orders:read"):
        return 403

    resource = loadOrderWithTrustedTenantBoundary(request.orderId)
    if not hasCurrentRightToRead(verified.subject, resource):
        return 403

    return authorizedResponse(resource)
~~~

This is **architectural pseudocode**, not a complete JWT library. Real implementations should use a maintained OAuth/JWT library to verify signature, issuer, audience, profile, and timestamps **as a unified verification pipeline**; only use claims for authorization after the token has been verified.

### 4.2. Types of `aud` and Matching Rules

A JWT can represent audience as a string:

~~~json
{
  "aud": "orders-api"
}
~~~

or an array of strings:

~~~json
{
  "aud": ["orders-api", "reports-api"]
}
~~~

According to RFC 7519, audience values are **case-sensitive strings**. Do not use **contains substring**, prefix, suffix, or wildcard matching. If the expected audience is **orders-api**, values like **orders-api-v2**, **my-orders-api**, or **ORDERS-API** are not automatically equivalent. Likewise, do not automatically strip trailing slashes or transform URLs before matching unless specified by the contract.

A token with **aud** as an object, number, or mixed-type array must be rejected according to the profile and policy. If the system requires a **single unique audience**, a token with multiple audiences may be rejected even if it contains the API's audience; this is a stricter policy that must be applied consistently between issuer and recipient.

### 4.3. For Opaque Access Tokens

An opaque access token does not expose claims for the Resource Server to decode itself. The API typically calls **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted state-checking source. Example response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

In RFC 7662, **active** is the core field; other metadata, including **aud**, may be optional at the protocol level. However, **the absence of aud in the response does not mean the token can be used at every API**. The Resource Server must have **evidence binding the token to its own API**: via aud returned by the issuer, an introspection policy bound to the Resource Server, or an equivalent agreed-upon and verified trust mechanism. If the required audience condition cannot be proven, it must reject.

An introspection returning HTTP 200 and **active=true** does not automatically authorize reading all resources; the API must still check scope, subject, tenant, and current policy. If introspection fails or loses trust, do not **fail open** by skipping audience checks.

## 5. Audience Differs Between Access Tokens and ID Tokens in OIDC

This is a common mistake: an application receives an **OIDC ID token** to confirm login, and then uses the ID token to call a business API because it has **sub**, **iss**, and a valid signature.

| Token | Who is the intended recipient? | What does `aud` typically represent? | Usage |
|---|---|---|---|
| **OAuth access token** | Resource Server/API | Identifier of the granted API or resource | Client sends to API via an appropriate mechanism, e.g., Bearer |
| **OIDC ID token** | Client/Relying Party | **client_id** of the application receiving the authentication result | Client verifies user login; not used as an access token for APIs |
| **Refresh token** | Authorization Server/token endpoint | Do not arbitrarily apply access token audience rules to opaque refresh token strings | Request a new access token via a valid flow |

Example:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "shop-web",
  "iat": 1899999000,
  "exp": 1900000800
}
~~~

This payload illustrates the audience of an **ID token** intended for client **shop-web**; it is not a token for calling the Orders API. OIDC has additional rules such as **azp**, **nonce**, and **auth_time** depending on flow and context. The fact that an ID token is valid for the client **does not give the Orders API the right to accept it**. The Orders API needs an access token issued for the API itself, validating the proper token type and audience.

If a system uses JWT for both ID tokens and access tokens, it must prevent **cross-JWT confusion** through clear token types/profiles and independent validation. For example, the RFC 9068 JWT access token profile uses token type **at+jwt** per profile rules; verification components must enforce the proper context rather than accepting "any JWT with a valid signature."

## 6. Is a Multi-Audience Token Always a Good Choice?

An access token can be issued for multiple Resource Servers:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders:read reports:read",
  "exp": 1900000800
}
~~~

In terms of JWT format, an audience array is valid; whether **multi-audience is allowed** depends on the policies of the Authorization Server and Resource Servers. If both APIs validate aud properly, such a token can be accepted at both places.

However, broader reusability also creates risks:

- **Larger blast radius if a bearer token is leaked:** a copy of the token can be used at multiple APIs instead of one.
- **Harder to enforce least privilege:** when scopes are mixed across APIs, each API must strictly handle its own scopes and object-level permissions.
- **Harder to isolate incidents:** revoking the token or one audience can affect other APIs; caches and revocation mechanisms must be considered together.
- **Prone to indiscriminate token forwarding:** clients or services may assume every API should receive the same token, causing the token to appear in more logs and components.

If business requirements do not demand multi-audience, **an access token bound to a single specific Resource Server** generally keeps trust boundaries and blast radius easier to control. Cases requiring multiple audiences must have clear justification, transparent issuer policy, and independent checks at each API. Even when aud contains multiple values, **scope still does not automatically grant access to every record**.

## 7. When One API Needs to Call Another API: Do Not Forward Tokens Arbitrarily

Suppose a user calls the **Orders API** with a token having aud=orders-api. The Orders API needs to call the **Payments API** to retrieve payment status. If the Orders API forwards the user's bearer token as-is to the Payments API, that token **does not have audience payments-api** and must be rejected.

Design typically has two options, depending on context:

1. **API calls API using the service's own identity:** the Orders API uses client credentials or service identity mechanisms to obtain an access token intended for **payments-api**, with appropriate machine permissions. The Payments API authorizes the subject as the service, not automatically interpreting this token as the end user.
2. **API calls on behalf of the user:** use an intermediary delegation mechanism or **OAuth 2.0 Token Exchange (RFC 8693)** when supported by the system, obtaining a new token with audience **payments-api** and restricted permissions. The target Resource Server must verify the new token, delegation context, and delegation relationship per the contract.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant P as Payments API
    C->>O: Token A (aud=orders-api)
    O->>AS: Request suitable token for Payments API
    AS->>AS: Verify client, resource, delegation policy
    AS-->>O: Token B (aud=payments-api)
    O->>P: Token B
    P->>P: Verify aud, scope, issuer, and policy
    P-->>O: Permitted result
~~~

Token Exchange is **not an implicit right** for a service to exchange for any audience. The Authorization Server must decide whether the caller is allowed to represent the user, which scopes to use, and which Resource Server to issue the token to. Conditions such as consent, subject, and actor may need to be represented per the chosen profile.

If microservices use the same token across the internal network simply because it "passed the gateway," the audience boundary is weakened. Services receiving tokens should enforce appropriate validation, even when the system has a gateway performing initial checks.

## 8. Audience Does Not Replace Authorization or Token Protection

Audience is a condition for **where a token is accepted**, while business authorization answers **whether a specific request is permitted**.

For example, a token has:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

The Orders API can confirm the token is intended for it and granted the scope to read orders, yet still needs to verify:

- Does the order belong to a **tenant** of which user-42 is currently a member?
- Is user-42 permitted to view that order based on **owner, role, or relationship**?
- Is the account still active, have permissions been revoked, or has the resource changed state?
- Does the endpoint restrict sensitive data based on attributes or additional permissions?

If the answer does not satisfy the policy, it must reject even when aud, issuer, timestamps, and scope are all valid. **Audience is not a tenant ID**, does not represent record ownership, and does not confirm a user still holds permissions at the current time.

Audience also **does not prevent token theft or replay** within the target API. Anyone holding a bearer access token intended for orders-api can still call the Orders API within the token's permissions and lifetime unless additional controls exist. Subsequent layers of protection include HTTPS, secure token storage, short-lived access tokens, avoiding logging/URL exposure of tokens, revocation, and sender-constrained mechanisms like DPoP/mTLS when appropriate.

## 9. Common Security Bugs When Handling Audience

### 9.1. Matching Audience by Substring

Wrong:

~~~text
if token.aud contains "orders":
    allow()
~~~

This can accidentally allow aud=**orders-test**, **orders-admin**, or **my-orders-app**. You must check for the **exact audience value** within the API's valid value set, adhering to string/string-array claim types and case-sensitivity policies.

### 9.2. Checking Only Issuer and Signature

If the Orders API and Payments API both trust the same issuer, a token intended for the Orders API will also pass signature verification at the Payments API. Failing to verify audience leads to the risk of **token substitution** between Resource Servers. A valid signature proves alignment with a trusted key; it **does not prove the token was issued for every API managed by the issuer**.

### 9.3. Using `client_id` or `scope` as Audience

**client_id=shop-web** indicates which client was issued the token; **scope=orders:read** is the permission scope; neither is **proof** that the token was issued for the Resource Server. Do not infer aud from scope names or assume every token received by shop-web works at every API.

### 9.4. Treating the Request `Host` Header/URL as Automatic Audience

Audience can be a URI, a logical identifier string, or a registered set of values. Hostnames, routes, paths, and proxy rewrites do not necessarily match aud. The contract must specify **expected audience** independently of client-supplied data such as Host headers, query parameters, or custom URLs; do not automatically "fix up" aud to match the request.

### 9.5. Accepting Tokens from Another Environment

A token issued for **orders-api-staging** must not be accepted at **orders-api-production** merely because signatures can be verified using a shared key or shared issuer. Separate audiences, issuer/key policies, deployment tiers, and test negative cases across different environments.

### 9.6. Checking Audience Only at the Gateway

A gateway can reject wrong-audience tokens early. However, if the API has internal call paths, workers, batch jobs, or other routes bypassing the gateway, a bypass path exists. At independent token-receiving points, **the Resource Server must still verify its own trust boundary** or rely on a clearly designed internal authentication mechanism that cannot be forged by callers.

### 9.7. Treating Introspection `active=true` as Sufficient

An introspected opaque token may still be valid yet intended for a different API. When introspection lacks audience metadata, the Resource Server needs a binding mechanism guaranteed by the Authorization Server; do not let a missing aud become a "wildcard."

### 9.8. Trusting a JWT ID Token to Call an API

An ID token has the client ID as its aud per OIDC; using it as an access token violates recipient and purpose boundaries. The Resource Server must accept **the right token type**, right issuer, right audience, and right profile.

## 10. Example of Testing Audience Boundaries in a Multi-Service Application

Suppose a system has:

| Component | Trusted Issuer | Expected Audience | Scope for Operation |
|---|---|---|---|
| Orders API | https://auth.example.org | **orders-api** | orders:read, orders:write |
| Payments API | https://auth.example.org | **payments-api** | payments:read, payments:charge |
| Reports API | https://auth.example.org | **reports-api** | reports:read |
| Shop web client | https://auth.example.org | **shop-web** in ID token | Uses ID token to verify login |

Test cases:

| Scenario | Expected Result |
|---|---|
| Properly signed JWT access token, aud=orders-api, calls Orders API, sufficient order permissions | **Allow** |
| Same token sent to Payments API | **Reject token** due to wrong audience |
| aud=orders-api-v2, calls Orders API that only allows orders-api | **Reject token** |
| aud=["orders-api","reports-api"], calls Orders API when policy permits multi-audience | **Pass audience check**, still must verify scope and permissions |
| aud array contains orders-api but policy only accepts single-audience | **Reject token** per contract |
| aud missing or wrong type in a profile requiring aud | **Reject token** |
| JWT with right audience but wrong issuer or signature | **Reject token** |
| JWT with right audience but expired | **Reject token** |
| JWT with right audience but missing scope orders:read | **Deny authorization** |
| JWT with right audience/scope, order belongs to another tenant | **Deny authorization** |
| OIDC ID token with aud=shop-web sent to Orders API | **Reject token** due to wrong purpose/audience |
| Opaque token active=true but issued only for payments-api | **Reject at Orders API** |
| Introspection or verification source unreachable, no trusted information | **Do not fail open** |

For Bearer tokens, missing or invalid tokens typically result in **HTTP 401 Unauthorized** and an appropriate WWW-Authenticate header; valid tokens lacking permissions/scope typically result in **HTTP 403 Forbidden**. A Resource Server may return 404 when policy requires hiding resource existence, but that does not replace audience validation. Do not expose full claims or bearer tokens in error messages.

In particular, tests must reach the **data protection boundary**: confirm that a wrong-audience token receives no data and creates no side effects, even via internal paths or asynchronous requests.

## 11. Audience Design Checklist

Before issuing or accepting access tokens, answer:

1. **How is the Resource Server identified?** A URI, API identifier, or stable logical string? Where is the expected audience value configured?
2. **By what policy does the issuer decide audience?** Which resources are clients permitted to request; are RFC 8707 resource indicators supported?
3. **Does each Resource Server verify aud itself?** Are there bypass paths around the gateway, across regions, or internal flows?
4. **Are ID tokens and access tokens distinguished?** The audience of an OIDC ID token must be used for the client, not to unlock API permissions.
5. **Is multi-audience allowed?** If so, why is it needed, and what is the impact if a bearer token is leaked at one API?
6. **How are tokens forwarded between APIs?** Is a service token or context-appropriate Token Exchange needed rather than forwarding the previous API's access token as-is?
7. **Are scopes and resource permissions checked separately?** Correct audience cannot replace tenant, owner, or policy checks.
8. **If the token is opaque, where is audience binding proven?** Does introspection include aud, or is there another trusted binding contract?
9. **Does configuration properly separate environments and issuers/keys?** Can test or staging tokens be mistakenly accepted in production?
10. **Have failure cases been tested?** Missing aud, wrong aud type, partial-match aud, wrong-resource token, wrong issuer, expired token, missing scope, and revoked resource permissions.

**Audience is part of the trust contract between the Authorization Server and the Resource Server**. It must be designed at issuance, verified at every receiving point, and maintained consistently during deployments, API renames, issuer/key rotations, or when adding delegation flows.

## 12. Self-Assessment Questions

**1. Are a valid issuer and signature enough for the Payments API to accept an Orders API token?** No. The Payments API must also confirm that it is itself in the granted audience.

**2. Is `aud` always equal to the request's Host URL?** No. Audience is an identifier per the contract between the issuer and Resource Server; it may be a URI or logical name. The Host header must not automatically become the source of truth.

**3. If an access token has scope `payments:read` but `aud=orders-api`, may the Payments API accept it?** No. Scope does not replace audience restrictions.

**4. Is a JWT with `aud=["orders-api","reports-api"]` invalid JWT format?** No. An array of strings is a JWT-supported representation. However, system policy may forbid multi-audience to keep tokens scoped to a single Resource Server.

**5. If an OIDC ID token has `aud=shop-web`, should the Orders API accept it?** No. The ID token is issued to the client to verify identity, whereas the Orders API must accept an access token intended for itself.

**6. If opaque token introspection returns `active=true` without `aud`, what should the API do?** There must be another trusted mechanism proving the token is intended for the API; if no such evidence exists, reject it.

**7. Does audience prevent an attacker from reusing a bearer token at the intended target API?** No. Audience only restricts where it is accepted; token protection, revocation, short lifetimes, and sender-constraining when appropriate are needed to reduce theft/replay risk.

**8. What should the Orders API do to call the Payments API on behalf of a user?** Use an appropriate authorized mechanism, potentially token exchange if supported by the system, to obtain a new token intended for the Payments API with restricted permissions. Do not forward the `aud=orders-api` token as-is and ask the Payments API to ignore audience.

**Key takeaway:** **Audience limits where a token is used; issuer identifies the issuing source, scope limits granted permissions, and policy decides resource access.** The Resource Server must accept **the right token type, right issuer, right audience, while still valid and sufficiently authorized**. Each API must check its own boundaries so that a leaked or misrouted token does not become a shared key across the entire system.
