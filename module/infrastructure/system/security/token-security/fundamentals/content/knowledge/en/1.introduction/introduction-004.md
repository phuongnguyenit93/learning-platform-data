# Issuer, Subject, Client, and Resource Server

## 1. Why Must These Four Concepts Be Distinguished?

In a token-based system, the question **"Who is calling the API?"** is not enough to decide whether to allow or deny a request. We also need to know **who issued the token, who the token represents, which application received and uses the token, and which API is allowed to accept the token**.

Four core concepts:

| Concept | Question to answer | Meaning in OAuth 2.0/OIDC |
|---|---|---|
| **Issuer** | Who issued the token and is responsible for the assertions inside it? | Usually the Authorization Server (AS); in OpenID Connect (OIDC), the OpenID Provider (OP) issues ID tokens. In JWTs, typically represented by the **iss** claim. |
| **Subject** | Which entity is the token talking about? | Usually a user, sometimes a service/client account. In JWTs and ID tokens, typically represented by **sub**. |
| **Client** | Which application requests, receives, and uses the token? | A web app, mobile app, SPA, backend, or another service; identified at the Authorization Server by **client_id**. |
| **Resource server** | Which API protects the data and decides whether to accept the request? | The service that receives the access token, validates it, and enforces access policies on its resources. |

**The issuer is the issuing party; the subject is the described entity; the client is the application using the token; the resource server is what protects the resources.** These are four distinct roles, even though a single physical system may fulfill multiple roles.

OAuth 2.0 also defines the **resource owner**, typically a user with authority to grant an application access to a scope of data. The resource owner and subject can be the same person in a standard login flow, though they should not be assumed always identical. **Authentication** answers which identity was verified; **authorization** decides what that identity or application is permitted to do.

## 2. An End-to-End Example

Suppose a company builds an order management system:

- **Authorization Server/Issuer:** https://login.example.com/realms/shop
- **Subject:** a user with internal identifier at the issuer **user-7821**
- **Client:** the **shop-web** application, whose **client_id** is shop-web
- **Resource Server:** the orders API **https://orders.example.com**

When the user opens the application to view their orders, the application redirects them to the Authorization Server to log in. After the authorization process finishes, the client receives an **access token** and sends it to the orders API. The API verifies that the token came from an issuer it trusts, was issued for this exact API, is still valid, and carries appropriate permissions before returning data.

We can depict the Authorization Code flow combined with PKCE as follows:

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client: shop-web
    participant AS as Issuer / Authorization Server
    participant RS as Resource Server: Orders API
    U->>C: Opens orders page
    C->>AS: Authorization request (client_id, scope, PKCE)
    AS->>U: Authenticates and requests consent if needed
    AS-->>C: Authorization code via registered redirect
    C->>AS: Exchanges code with code_verifier
    AS-->>C: Access token (and other tokens if issued)
    C->>RS: GET /orders, Authorization: Bearer access_token
    RS->>RS: Validates token, audience, scope, and data permissions
    RS-->>C: Orders or 401/403 error
    C-->>U: Displays result
~~~

In this flow:

1. **The user is not the client**: the user interacts with the application, while the shop-web app is the OAuth client.
2. **The client is not the issuer**: shop-web requests tokens; the Authorization Server decides whether to issue them and signs JWTs if JWTs are used.
3. **The issuer is not automatically the resource server**: login.example.com issues tokens; orders.example.com validates them and enforces access policies.
4. **The subject is not automatically whoever currently holds the token**: the token carries information about user-7821, yet a bearer token can be stolen and used by someone else without additional protections.

This example illustrates one deployment pattern. In practice, a client can be a non-UI application, an API can also become a client when calling another API, and the issuer/resource server can be deployed within the same product.

## 3. Issuer: Who Is Responsible for Issuing the Token?

### 3.1. Issuer Is a Trust Identifier

In a JWT, the **iss** claim identifies the issuer. For example:

~~~json
{
  "iss": "https://login.example.com/realms/shop"
}
~~~

The resource server needs a **pre-configured list of trusted issuers**. When receiving a JWT, the API checks whether the iss value exactly matches a configured issuer and verifies the signature using a key belonging to that trusted system. Typically, the Authorization Server publishes metadata and a JWKS public key set so resource servers can verify asymmetrically signed JWTs.

Crucially: **seeing an iss string inside a JWT does not prove the token came from that issuer**. Before the signature and related conditions are verified, the JWT header/payload is merely sender-provided data. The API must not arbitrarily read a JWKS URL from an untrusted token and download keys from it to validate that token.

Typically, a system has configuration along these lines:

~~~text
trusted_issuer = https://login.example.com/realms/shop
trusted_jwks   = key endpoint obtained from the issuer's trusted metadata
expected_aud   = https://orders.example.com
allowed_algs   = securely configured and supported signing algorithms
~~~

**Valid signature, valid issuer, and valid audience are all required.** A token signed by a trusted issuer for the payments API must not therefore be accepted at the orders API.

### 3.2. How Are Issuer, Authorization Server, and Identity Provider Related?

- In **OAuth 2.0**, the Authorization Server is responsible for issuing access tokens to clients once authorization conditions are satisfied.
- In **OIDC**, the OpenID Provider (OP) adds a user identity authentication layer atop OAuth 2.0 and issues **ID tokens**. The OP is typically also the Authorization Server in that flow.
- **Identity Provider (IdP)** is a broader term for an identity authentication system. An IdP may be federated or deployed alongside an OP/Authorization Server, though the terms are not strictly synonymous in every architecture.

If a system accepts multiple issuers, the same **sub** string from two issuers can refer to two different entities. Consequently, a stable user identifier key in a multi-issuer application typically must consider the **(iss, sub) pair**, plus tenant constraints if required by the security model.

## 4. Subject: Which Entity Does the Token Represent?

### 4.1. Meaning of sub

The **sub** (subject) claim identifies the subject described within the issuer's scope. In login systems, sub usually represents a user:

~~~json
{
  "iss": "https://login.example.com/realms/shop",
  "sub": "user-7821"
}
~~~

Several principles apply:

- **sub is not a display name, email, or phone number.** Those attributes can change or be recycled; sub is designed as an identifier within the issuer's scope.
- **Do not assume sub is globally meaningful.** Two issuers can both assign sub as user-7821 yet represent two completely different identities.
- In OIDC, a provider may use **pairwise subject identifiers**: the same user may have different sub values across different clients or client groups to reduce identity correlation.
- **sub does not by itself prove permission on a specific resource.** The API must still check scopes, ownership, roles, and business rules.

For example, an access token with **sub=user-7821** and **scope=orders:read** only shows the token was issued to read orders within the system's policy limits. The API must still confirm that order #42 belongs to that user or that the user is authorized to read order #42.

### 4.2. Subject Is Not Always a User

With the **Client Credentials Grant**, a backend can request an access token to act under the application's own authority without a user involved. Depending on issuer design and token type, the subject may represent a client, service account, or service entity; claim structure does not always match that of a user-representing token.

For example:

~~~text
client_id: inventory-batch
principal: service-account/inventory-batch
scope: inventory:sync
~~~

The API must distinguish permissions exercised **on behalf of a user** from permissions exercised **by an application itself**. One cannot look solely at the presence of a sub claim and infer a logged-in user. Identifying the principal type, grant, or actor must rely on the issuer's token contract and verified data, not self-reported request values.

## 5. Client: The Application Requesting and Using Tokens

In OAuth 2.0, the **client** is the application making resource access requests on behalf of the resource owner or under its own authority. A client is registered at the Authorization Server and may be assigned a **client_id**, allowed redirect URIs, and scope policies.

**client_id is an application identifier, not a user identifier and not a secret.** A client ID can appear in authorization URLs and frontend source code. Presenting a client_id does not prove a request actually originated from the registered application.

### 5.1. Public Clients and Confidential Clients

| Client type | Examples | Credential protection capability |
|---|---|---|
| **Public client** | SPA running in a browser, mobile app installed on user devices | Cannot reliably hold long-term secrets; typically uses Authorization Code + PKCE and appropriate token protections. |
| **Confidential client** | Web backend running in controlled server infrastructure | Can authenticate to the token endpoint using configured methods, such as client secret, private_key_jwt, or mTLS. |

**PKCE** binds the authorization code exchange step to the party that initiated the original request, reducing the risk of intercepted authorization codes being reused. PKCE is especially critical for public clients and is also recommended for many confidential client deployments. A client secret embedded inside a mobile app or browser-downloaded JavaScript is not a trustworthy secret.

### 5.2. Client and Subject Are Different

In the example:

~~~text
client_id = shop-web
sub       = user-7821
~~~

This represents the **shop-web application** exercising permissions granted in relation to **user user-7821**. If user-9084 logs into the same application, client_id remains shop-web while sub changes to user-9084. Conversely, one user can log in via web and mobile using two different client_ids.

Do not equate **client_id**, the **azp** claim, and **sub**:

- **client_id** is the OAuth client identifier; in standardized JWT access token profiles, it can appear in the payload to indicate which client the token was issued to.
- **azp** (authorized party) is a claim with specific semantics in OIDC ID tokens, used in certain situations such as ID tokens with multiple audiences. Not every access token contains azp.
- **sub** identifies the subject. In some service flows, the subject may correspond to the client, but the two fields should not be assumed synonymous.

## 6. Resource Server: The API Deciding Whether Requests Are Allowed

The resource server protects resources, such as **GET /orders/42**. The client sends an access token in the request:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

The token is authorization proof that the API must **validate before trusting its claims**. Then the API must enforce an access policy suited to the target resource.

### 6.1. JWT and Opaque Access Tokens Are Verified Differently

A **JWT access token** is a structured token containing claims and usually a signature. The resource server can verify it locally using trusted public keys while checking issuer, audience, expiration, token type, and permissions. JWT is a **token format**, not synonymous with OAuth and not automatically an access token.

An **opaque access token** is a string whose content the client/resource server does not need to understand. The resource server typically validates it via **token introspection** with the Authorization Server or an equivalent server-side verification mechanism. With introspection, the API must authenticate to call the endpoint if required and trust only data returned from the trusted endpoint.

Illustrative introspection response example:

~~~json
{
  "active": true,
  "iss": "https://login.example.com/realms/shop",
  "sub": "user-7821",
  "client_id": "shop-web",
  "aud": "https://orders.example.com",
  "scope": "orders:read",
  "exp": 1790000000
}
~~~

This is an **illustrative** response, not a mandatory field list for every introspection endpoint. Even when **active=true**, the resource server must still verify the token matches the audience and has sufficient permissions; active status does not mean everything is allowed.

### 6.2. Minimum Verification Chain at the API

For requests carrying an access token, the resource server should perform the following verification groups, depending on the token format and issuer contract:

1. **Authenticity verification:** for JWTs, allow only appropriate signing algorithms and verify the signature with a trusted issuer's key; for opaque tokens, validate via a trusted token verification source.
2. **Issuance context verification:** the issuer must be on the accepted list; **aud** must indicate the current API; the token must match the expected type. Never accept ID tokens as access tokens.
3. **Time and status verification:** evaluate **exp**, **nbf**, conditions related to **iat**, controlled clock skew, and active/revocation information where applicable.
4. **Permission verification:** verified scope, role/permission, or policy must allow the corresponding action; restrictions by client, tenant, and principal type may be needed.
5. **Business object verification:** whether the subject is authorized on the **exact order, account, document, or record** requested.

In Java applications using Spring Security, token verification steps generally belong to the **OAuth2 Resource Server** layer; comparing order ownership, organization, or business permissions needs to be enforced at the appropriate application authorization layer. Simply enabling JWT validation does not automatically solve all authorization rules.

The following pseudocode assumes the token has passed validation:

~~~text
function readOrder(verifiedAccessToken, orderId):
    require verifiedAccessToken.audiences contains "https://orders.example.com"
    require verifiedAccessToken.scopes contains "orders:read"

    order = database.findOrder(orderId)
    require order exists

    subjectKey = (verifiedAccessToken.issuer, verifiedAccessToken.subject)
    require order.ownerSubjectKey == subjectKey

    return order
~~~

This example applies to order-reading permissions for the **user who owns the order**. Permissions for administrators, customer support staff, or service-account clients require clearly designed separate policy branches; ownership checks should not be skipped simply because the token has a read scope.

## 7. Reading Claims to Correctly Identify the Roles

Suppose the Authorization Server issues a profiled JWT access token with an **illustrative** header/payload:

~~~json
{
  "header": {
    "alg": "RS256",
    "typ": "at+jwt",
    "kid": "key-2026-01"
  },
  "payload": {
    "iss": "https://login.example.com/realms/shop",
    "sub": "user-7821",
    "aud": ["https://orders.example.com"],
    "client_id": "shop-web",
    "scope": "orders:read orders:list",
    "iat": 1790000000,
    "exp": 1790000900,
    "jti": "tok-abc-123"
  }
}
~~~

This is JSON displaying decoded header/payload for study purposes, **not a complete signed JWT**. The timestamps are only example data.

| Field | Proper interpretation |
|---|---|
| **iss** | Which issuer takes responsibility for issuing the token |
| **sub** | Subject represented in the token; in the example, user-7821 |
| **aud** | Intended resource server/service to receive the token; here, the Orders API |
| **client_id** | Client to which the token was issued; here, shop-web |
| **scope** | Granted access scopes; must be interpreted according to API policy |
| **iat**, **nbf**, **exp** | Issuance time, valid-from time (if present), and expiration time |
| **jti** | Token identifier when provided by the issuer; useful for auditing or blocking a specific token |
| **kid** | Hint for selecting a verification key in the trusted key set; kid itself does not prove origin |
| **typ** | Hint/classification for JWT type when used by a profile; cannot replace signature and claim validation |

Not every system issues JWTs with these exact fields. The **client_id** claim and typ value **at+jwt** reflect a common access token profile; custom claims or audience naming may differ by issuer contract. Applications may rely only on fields the issuer genuinely commits to and the resource server has verified.

### 7.1. Comparing Access Token, ID Token, and Refresh Token

| Token type | Primary place of use | Purpose | Relationship to roles |
|---|---|---|---|
| **Access token** | Client sends to **resource server** | Call APIs within granted scope | Issuer issues token; subject/actor depends on grant type; **audience must match resource server** |
| **ID token** (OIDC) | **Client** receives and verifies | Convey user authentication result information to the client | Issuer is the OP; **sub** is the authenticated user; **aud usually contains client_id** |
| **Refresh token** | Client sends back to **Authorization Server's token endpoint** | Request new access tokens per policy | Never sent to resource servers; bound to client/grant and requires special protection |

Illustrative OIDC ID token example:

~~~json
{
  "iss": "https://login.example.com/realms/shop",
  "sub": "user-7821",
  "aud": "shop-web",
  "iat": 1790000000,
  "exp": 1790000900,
  "nonce": "nonce-from-login-request"
}
~~~

Comparing the two examples: **the ID token has audience shop-web (the client)**, whereas **the access token has audience Orders API**. Therefore, using the ID token to call the orders API is a misuse of purpose even when the ID token has a valid signature. The client must validate the ID token according to OIDC rules, including issuer, audience, expiration, and nonce when required by the flow. The resource server must validate the **access token** according to API rules.

A refresh token is usually represented as a secret string and does not need self-decoding. It must be sent to the proper token endpoint, kept in storage suitable for the client architecture, and lifecycle-managed via time limits, revocation policies, or rotation. Refresh token issuance depends on the grant and Authorization Server policy; not every client receives one.

## 8. Trust Boundaries Between Issuer, Client, and Resource Server

### 8.1. Trust Relationships

**Client ↔ Authorization Server:** the client registers its identifier, redirect URIs, grants, scopes, and appropriate authentication methods. The Authorization Server enforces token issuance conditions rather than blindly granting every scope requested by the client.

**Authorization Server → Resource Server:** the API trusts one or more configured issuers, verifies tokens via JWKS/metadata or introspection, and enforces audience binding. This relationship must be established in deployment configuration, not inferred from client-supplied information.

**Client → Resource Server:** the client carries the access token to call the API. With a **bearer token**, merely presenting the token can suffice to exercise its permissions while valid; thus HTTPS, secure storage, and leak prevention are vital. A token can be stolen even when the issuer and signature are completely valid.

**Resource Server → resources:** the API decides whether a principal may perform an action on a specific resource. This decision often depends on internal data unknown to the issuer, such as order ownership or organization membership.

### 8.2. One Token Used Across Multiple APIs?

Suppose the same system has an **Orders API** and a **Payments API**. An access token with **aud=https://orders.example.com** must be rejected by the Payments API, even if both APIs trust the same issuer. This limits where a stolen token can be used.

When the Orders API needs to call the Payments API, the Orders API also assumes the role of an **OAuth client** for the downstream service. It needs an access token matching the **Payments API's audience and scope** via a designed token-issuance flow (such as client credentials for service permissions, or token exchange/on-behalf-of if supported by the architecture). Access tokens received from the browser should not be arbitrarily forwarded to another API.

## 9. Token Lifecycle and Impact on the Four Roles

| Stage | Who holds primary responsibility? | What must be controlled |
|---|---|---|
| **Client registration** | Authorization Server and operations team | client_id, redirect URIs, client type, grants, scopes, and client authentication method |
| **Issuance** | Issuer / Authorization Server | identity or principal type, receiving client, audience, scope, lifetime, signing keys |
| **Storage and transmission** | Client | prevent access/refresh token exposure; use HTTPS; avoid putting tokens in URLs, logs, analytics, or source code |
| **Verification and authorization** | Resource Server | signature/active status, issuer, audience, expiration, scope, tenant, ownership, and policy |
| **Renewal** | Client and Authorization Server | refresh token, client authentication/PKCE per flow, permission limits, rotation, and reuse detection |
| **Expiration/revocation** | Authorization Server and Resource Server | token lifetime policy, revocation, introspection, denylists, or session invalidation strategy |

For JWT access tokens verified **completely offline** by the resource server, an issuer revoking a refresh token does not immediately make already-issued access tokens vanish. Tokens can continue being accepted until expiration unless the system implements additional status checks or token blocking. Conversely, checking opaque tokens via introspection generally lets the resource server see status changes sooner, subject to caching and operations.

Measures typically work together: short-lived access tokens; carefully stored refresh tokens rotated per policy; refresh token reuse detection; tight scope/audience limits; and sender-constrained token mechanisms like **DPoP** or **mTLS** where appropriate to reduce reuse of stolen tokens. No single measure replaces the resource server checking business permissions.

## 10. Common Mistakes and Self-Checks

| Mistake | Consequence | Remediation |
|---|---|---|
| Only decoding JWT, reading sub, and trusting it immediately | Attackers can forge payloads with arbitrary sub values | Verify signature/token validation source and all trust conditions before using claims |
| Verifying only the signature, skipping iss or aud | Token is cryptographically valid but issued by an unauthorized party or for another API | Enforce configured issuer and API audience |
| Using ID token as a bearer access token | Mixes login authentication with API authorization | Client validates ID token; API accepts only proper access tokens |
| Treating client_id as user ID | Confuses application permissions with user permissions or vice versa | Distinguish client, subject, and principal type |
| Having scope means allowing reading all records | Horizontal access control bugs, e.g., reading someone else's orders | Also check ownership, tenant, and object-level permissions |
| Embedding client secret in SPA/mobile | Secret gets extracted and is no longer secret | Design as public client; use Authorization Code + PKCE |
| Using one access token for all microservices | Token leaked at one service can be used at another | Use dedicated audiences and mechanisms to obtain tokens for the target service |
| Logging access/refresh tokens | Exposes access privileges even for properly issued tokens | Log only needed metadata; redact or strip raw tokens from logs |
| Assuming password change or refresh token revocation always invalidates active JWTs | Requests with unexpired JWTs may continue being accepted | Explicitly design access token lifetimes and revocation mechanisms if immediate effect is needed |

### Quick-Check Scenario

A request sends a JWT to the Orders API with:

~~~text
iss       = https://login.example.com/realms/shop
sub       = user-7821
aud       = https://payments.example.com
client_id = shop-web
scope     = orders:read
exp       = future timestamp
~~~

Assuming the signature is valid and the issuer is trusted, the **Orders API must still reject** because **aud** specifies the Payments API. The orders:read scope does not fix an audience mismatch.

If the audience is the Orders API and the token has scope orders:read, a request to read an order belonging to **user-9999** must still be rejected if user-7821 is not authorized to read that order. **A valid token does not equal a valid business operation.**

If the token has a sub representing a **service account** instead of a user, the API must apply the corresponding service policy; it must not force it into user ownership rules or arbitrarily infer permissions.

### Self-Review Questions

1. Do two JWTs with the same sub but different iss necessarily represent the same user? **No.** sub is interpreted within the issuer's scope; multi-issuer systems must distinguish the (iss, sub) pair.
2. Can an OIDC ID token with aud set to shop-web be used to call the Orders API? **No.** It is meant for the client to verify login, not as an access token for the Orders API.
3. Can the client shop-web and the resource server Orders API be the same program? **Yes.** Role is determined by behavior in each interaction: the program acts as a resource server when receiving tokens to protect endpoints and as a client when requesting tokens to call another service.
4. Is a JWT with a valid signature and scope orders:read sufficient to grant access to view order 42? **Not yet.** The API must still check issuer, audience, token type, expiration, and permissions for order 42 itself.

## 11. Takeaways When Designing Token Systems

When reading an OAuth/OIDC diagram or an access token, identify in exact order:

1. **Who is the issuer?** Was the token issued by an Authorization Server/OP trusted by the system and properly verified?
2. **Who or what is the subject?** Is this a user, service account, or other principal? Is the identifier scoped properly to the issuer?
3. **Which client requested and uses the token?** How is it identified/authenticated, where does it keep tokens, and what permissions was it granted?
4. **Which resource server receives the token?** Does the audience match the API, is the token still valid, and does policy allow the action on the specific resource?

This mental model helps interpret **iss, sub, client_id, aud, and scope** accurately, understand why **JWT/opaque** are simply ways to represent or verify access tokens, and separate the responsibilities of **access tokens, ID tokens, and refresh tokens** throughout the entire authentication and authorization lifecycle.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of resource owner, client, authorization server, resource server.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): issuer, subject, audience, and ID token validation.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims and typing of JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token status via the Authorization Server.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT validation practices.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): recommendations for protecting authorization codes, refresh tokens, and access tokens.
