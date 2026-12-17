# Authorization server and resource server

> In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, learners explore how OAuth 2.0 grants access to resources and how OpenID Connect adds an identity authentication layer. Understanding the boundary between the **authorization server** and the **resource server** helps design consistent login, token issuance, and API protection flows across web apps, mobile apps, and backend services. The concepts in this lesson are foundational and apply independently of programming language or framework.

## 1. Four roles in OAuth 2.0

OAuth 2.0 is an authorization framework. It enables an application (client) to obtain limited access to a protected resource on behalf of a resource owner, following appropriate authorization. The core model has four roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Has authority to allow access to a resource. | A user who owns a profile or orders; sometimes an organization. |
| **Client** | Requests access and uses tokens to call APIs. | A web app, mobile app, or service calling an API on behalf of another system. |
| **Authorization server (AS)** | Establishes authorization grants and issues tokens to clients. | A service managing grants, consent, and tokens. |
| **Resource server (RS)** | Hosts or serves protected resources, validating tokens before returning data. | An orders API, profile API, or file storage service. |

The two roles focused on in this lesson are the AS and RS. The AS manages authorization grants and issues proof of access rights. The RS protects resources and decides whether to accept a specific request based on the token and resource policies.

AS and RS are **logical roles**, not necessarily two separate servers or products. A small system might deploy both within the same application. In larger architectures, they are typically separated into independent services to manage token lifecycles, scale independently, and limit blast radius during an incident.

## 2. Authorization server: where permissions are established and granted

The authorization server is responsible for verifying authorization requests and issuing tokens to clients. Common duties include:

- **Client identification:** managing registration details, client types, and allowed redirect URIs. Confidential clients can authenticate with the AS using appropriate credentials; public clients such as mobile apps or browser-based apps cannot reliably hold a long-lived secret.
- **Processing authorization requests:** validating the client, redirect URI, grant type, requested scopes, and policy conditions.
- **Authenticating the resource owner when needed:** the AS may require the user to log in to determine who is granting permission. OAuth 2.0 does not standardize a login UI or a complete user identity authentication protocol; how authentication works depends on the implementation.
- **Collecting consent and applying policies:** determining whether the user or organization permits the client to request those permissions. Some permissions may be granted by administrative policy rather than showing a consent screen every time.
- **Issuing and managing tokens:** generating authorization codes, access tokens, and, when supported, refresh tokens. The AS may also provide refresh, revocation, introspection, and public metadata endpoints.
- **Managing keys and trust configuration:** publishing verification keys when using JWT-format tokens, maintaining a stable issuer, and enabling parties to discover endpoints via an appropriate discovery mechanism.

The AS decides which tokens are issued, for which client, with what permission scope, and for which target audience. However, issuing a token does not guarantee that all subsequent API requests will be accepted. The RS must still validate the token and enforce policies on the resources it manages.

### Scope represents requested permissions

`scope` is the set of permissions a client requests or is granted, typically represented as strings such as `orders.read` or `profile.write`. The AS checks scopes against client registration, consent, and policies. Scopes in a token represent the permission range the token stands for; they do not automatically replace fine-grained authorization rules for each API.

For example, `orders.read` may allow reading orders in general. The RS still needs to check whether the caller is allowed to view **that specific order**, whether the order belongs to the right user or tenant, and whether the business state permits the operation.

## 3. Resource server: where resources are protected

The resource server is the API or service that provides data and operations requiring protection. When a client calls the API, the RS receives the access token, validates it, and decides whether to allow the request. Core responsibilities include:

1. **Accept tokens only from trusted sources:** verify allowed issuers, accepted token types, and the audience intended for the API.
2. **Validate the token:** check the signature or token status, expiration, and other mandatory conditions. Merely decoding a JWT payload does not prove the token is valid.
3. **Read granted permissions:** inspect scopes or permission claims corresponding to the API operation.
4. **Enforce per-resource authorization:** check ownership, tenant, roles, relationships between caller and object, and business rules.
5. **Protect data and record events:** return only authorized data, avoid logging tokens, and generate sufficient audit logs to investigate anomalous access.

Clients typically send access tokens in an HTTP header:

```http
GET /v1/orders/ord-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

With a bearer token, whoever possesses the token can use it. Therefore, the RS must require TLS connections, tokens must be protected at rest and in transit, and clients should not put tokens in URLs because URLs can appear in browser history, server logs, or referrer headers.

### How does the RS validate an access token?

There are two common implementation approaches, depending on token format and operational requirements:

- **JWT access token:** the RS verifies the signature using trusted public keys published by the issuer, then validates claims such as `iss` (issuer), `aud` (audience), `exp` (expiration time), and `nbf` (not-before time, if present). The RS proceeds to check scopes or permission claims per the issuer's token contract. The RS must restrict allowed signing algorithms, handle key rotation safely, and never trust claims before verifying the signature.
- **Opaque access token:** the token does not contain claims that the RS can self-verify. The RS can call the AS's introspection endpoint over a protected channel to ask whether the token is still active and receive needed details such as client, subject, audience, or scope. This creates an added dependency on the AS and requires considering latency, availability, and caching.

Not all access tokens are JWTs. The RS must follow the issuer's token contract rather than assuming a single format.

### Distinguishing token authentication from request authorization

Token verification answers the question: **is the token valid and issued for this API?** Authorization answers the question: **is the subject presenting the token allowed to perform this action on this resource?** These are two related but distinct steps.

- Return `401 Unauthorized` when the token is missing, has an invalid signature, is expired, is not intended for the API, or fails authentication conditions.
- Return `403 Forbidden` when the token is valid but lacks the required scope or the subject lacks permission on the specific resource.

The HTTP status names can be misleading: `401` indicates the request lacks valid authentication, whereas `403` indicates the identity or credentials were accepted but access is denied.

## 4. Boundary between AS and RS in an Authorization Code + PKCE flow

The Authorization Code flow is commonly used for web and mobile apps. PKCE adds a step binding the authorization code to the client that initiated the request, helping reduce the risk of an attacker intercepting the code and exchanging it for tokens. General flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource owner
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    C->>AS: Authorize request (scope, state, code_challenge)
    AS->>U: Authenticate and request consent when needed
    U-->>AS: Complete authentication / grant permission
    AS-->>C: Return authorization code via redirect URI
    C->>AS: Exchange code + code_verifier at token endpoint
    AS-->>C: Access token (and other tokens if applicable)
    C->>RS: Call API with access token
    RS->>RS: Validate token and check resource permissions
    RS-->>C: Return data or deny request
```

In this flow, each party has a clear boundary:

- **Client** initiates the request, keeps `code_verifier`, receives tokens, and sends the access token when calling the API. The client does not unilaterally decide what permissions the token holds.
- **AS** validates the authorize request, handles login/consent per policy, issues the authorization code, and only exchanges the code for tokens when validity conditions are met. The AS verifies that `code_verifier` corresponds to the previously received `code_challenge`.
- **RS** receives the access token and independently protects the API. The RS does not need to know the client's login UI or consent process; it needs to know which issuer is trusted, which API the token is meant for, and which permissions are allowed.

`state` helps the client bind the authorize response to the initiated request and defend against certain forms of CSRF. In OpenID Connect, `nonce` is used to bind the ID Token to the authentication request and reduce replay risk. The two values serve different purposes; they do not replace PKCE.

The RS can validate JWT access tokens locally or query the AS via introspection when using opaque tokens. Introspection is an exchange between the RS and AS; the client does not need to receive or process the introspection response.

## 5. OAuth 2.0 and OpenID Connect: access token vs. ID token

OAuth 2.0 focuses on resource access authorization. OpenID Connect (OIDC) builds on OAuth 2.0 to further standardize how a client authenticates a user and receives identity information. An OpenID Provider (OP) implements OIDC while also fulfilling the authorization server role in these flows.

| Aspect | Access token | ID token |
| --- | --- | --- |
| Purpose | Allows the client to call the resource server within the granted scope. | Provides user authentication information to the client under OIDC. |
| Primary consumer | Resource server. | Client / relying party. |
| Audience | Designated API or resource server. | Client with the corresponding `client_id`. |
| Typical contents | Scopes and information needed for the RS to make authorization decisions; format may be JWT or opaque. | Identity claims such as `iss`, `sub`, `aud`, `exp`, and other claims per OIDC requirements. ID Tokens are usually JWTs. |
| Usage | Sent with API requests, typically via `Authorization: Bearer`. | Client verifies it and uses it to establish a login session per OIDC rules. |

In an OIDC request, the client includes the `openid` scope in the authorize request. After the flow completes, the token response may contain an ID Token alongside an access token. The client validates the ID Token per OIDC rules, including signature, issuer, audience, expiration, and `nonce` when a nonce was sent. Afterward, the client can create an application session according to its policy.

**Do not send an ID Token to an API in place of an access token.** The ID Token is issued to the client as proof of the authentication result; its audience is the client. The RS must require an access token intended specifically for that resource server. Conversely, the client should not treat an access token as proof of user login unless a separate protocol and contract explicitly define how to interpret it.

## 6. Example: an order-viewing application

Suppose a user logs into a shopping app on their phone. The app is the client, the identity service is the AS/OP, and the orders API is the RS.

1. The app redirects the user to the AS with scope `openid orders.read` using Authorization Code + PKCE.
2. The AS authenticates the user, handles consent, and returns an authorization code. The app exchanges the code along with `code_verifier` to receive an access token and an ID Token.
3. The app validates the ID Token to complete login, then sends the access token to the orders API.
4. The orders API validates that the access token was issued by a trusted issuer, has an audience intended for the API, and has not expired. The API checks the `orders.read` scope.
5. Before returning order `ord-2048`, the API also checks whether the order belongs to the user or tenant permitted to access it.

If the access token is valid but lacks `orders.read`, the API rejects it due to missing permissions. If the scope is valid but the order belongs to someone else, the API still rejects it according to resource policy. The fact that the AS granted the scope does not permit the RS to skip data ownership checks.

## 7. Common boundary mistakes

- **RS accepts tokens from any issuer:** an attacker could present a valid token issued by a different system. Preconfigure trusted issuers and validate `iss`.
- **RS ignores audience:** a token meant for another API could be misused at the current API. Always verify `aud` matches the resource server.
- **Using an ID Token to call APIs:** the ID Token has a different audience and purpose than an access token. The API needs to validate an access token per its contract.
- **Decoding a JWT and trusting claims directly:** the payload is readable, but it has not been proven to be issued by a trusted issuer. Always verify the signature and mandatory claims.
- **Checking only scopes:** scopes typically describe permissions at a functional level. The RS still needs to check permissions on individual records, tenants, and business operations.
- **Granting overly broad scopes or overly long-lived tokens:** if a token is leaked, the damage can be much greater. Grant least privilege, set appropriate lifetimes, and protect refresh tokens.
- **Assuming token revocation takes effect immediately everywhere:** an RS performing purely local JWT verification may continue accepting a token until it expires unless additional revocation checks are in place. The risk window can be narrowed using short-lived access tokens, introspection, or appropriate revocation mechanisms.
- **Skipping PKCE or having loose redirect URI checks:** authorization codes can be stolen or redirected to the wrong destination. Use PKCE for public clients and apply strict redirect URI validation.

## 8. How to review a design

When reviewing an OAuth 2.0/OIDC architecture, answer in order:

1. Which component acts as the AS/OP, which is the RS, and which client is requesting access?
2. For which client, with what scopes, and for what audience does the AS issue tokens?
3. How does the RS verify the issuer, audience, signature or token status, and expiration?
4. Where does the RS enforce permissions on individual resources and operations?
5. How does the client distinguish access tokens from ID Tokens, and how are tokens protected during storage, transmission, refresh, or revocation?
6. When the AS is unavailable or signing keys are rotated, how does the RS handle token validation and access errors?

Clear operational boundaries give each component distinct responsibilities: the AS issues and manages proof of authorization; the client uses tokens according to their purpose; the RS verifies that proof and then enforces policies on its resources. When OIDC is added, the client gains a standardized mechanism to authenticate users, while the access token remains the credential used to access APIs.
