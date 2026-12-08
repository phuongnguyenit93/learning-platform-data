# Token lifetime, scope, and audience

In the `SECURITY_API_SECURITY` module, token management must be designed per endpoint, resource, and business flow. A valid token does not mean the bearer is allowed to do everything, and a token issued for one API is not automatically usable at another API. Three attributes that must be clearly defined are **lifetime** (usage duration), **scope** (granted set of actions), and **audience** (service receiving the token). Combining these three attributes properly helps limit damage when a token is leaked, reduce excessive permissions, and prevent tokens from being used in the wrong place.

## 1. Tokens in authentication and API access flows

A token is information representing a grant of authority or an access session. In OAuth 2.0, the authorization server issues an access token for the client to send to the resource server. The resource server verifies the token and applies access policies before processing the request.

Common components:

- **Resource owner:** usually a user with permission to allow a client to access certain resources.
- **Client:** a web application, mobile application, or service that requests tokens and calls APIs.
- **Authorization server:** authenticates the user or client, applies authorization policies, and issues tokens.
- **Resource server:** the API that receives the access token, verifies the token, and decides whether to perform the action.

Simplified flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Request access token
    AS->>AS: Authenticate and apply authorization policy
    AS-->>C: Access token with lifetime, scope, audience
    C->>API: Request with access token
    API->>API: Verify signature/status, exp, iss, aud
    API->>API: Check scope and object-level permissions
    API-->>C: Allowed response or access error
```

An access token is a credential used to access an API. Clients typically send the token in a header:

```http
GET /v1/orders/ord_123 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

With a bearer token, whoever possesses the token can attempt to use it as long as the token remains valid and within the scope accepted by the system. Therefore, protecting tokens during storage, transmission, and logging is part of security design, alongside limiting lifetime, scope, and audience.

## 2. Distinguishing access tokens, refresh tokens, and ID tokens

Not all tokens serve the same purpose. Using the wrong token type can break trust boundaries between the client, identity provider, and API.

| Token type | Purpose | Where used | Key characteristics to note |
|---|---|---|---|
| Access token | Access resource server/API | Sent to the API matching the granted audience | Has a limited lifetime and corresponding scopes or permissions |
| Refresh token | Request a new access token when the access token expires | Sent only to the authorization server | High value; requires strict storage and revocation/rotation support by design |
| ID token | Convey user authentication information to the client in OpenID Connect | Received and verified by the OIDC client | `aud` typically identifies the OIDC client; do not use an ID token instead of an access token to call APIs |

An access token answers the question: "Which resource server can the client call, and with what permissions?". A refresh token allows the client to request a new access token under an existing authorization grant/session. An ID token tells the client the authentication result and claims about the user according to OpenID Connect.

Resource servers must validate access tokens according to the API contract. Do not accept an ID token merely because its signature is valid: token type, issuer, audience, and intended purpose must match the API handling the request.

## 3. Token lifetime: duration and selection

### 3.1. Time claims in a token

With JWT, common time-related claims include:

| Claim | Meaning | How to handle |
|---|---|---|
| `iat` (Issued At) | Time when the token was issued | Can be used to check token age and investigate events; does not replace `exp` on its own |
| `nbf` (Not Before) | Time when the token begins to be valid | Reject the token before this time, accounting for small clock skew per policy |
| `exp` (Expiration Time) | Time when the token expires | Reject the token once expired |
| `jti` (JWT ID) | Unique identifier of the JWT if used | Supports auditing, replay protection, or denylisting when the system has a corresponding mechanism |

JWT time claims use NumericDate, which is the number of seconds since the Unix epoch in UTC. Do not interpret them as milliseconds or local time. A token with `exp` equal to 0 or missing `exp` should not be accepted as a time-limited access token if the system's profile and policy require an expiration time.

Illustrative payload example:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user_123",
  "aud": "https://orders-api.example.com",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "at_7f31c2",
  "scope": "orders:read orders:cancel"
}
```

In this example, timestamps are illustrative only; the access token is valid for a finite window starting at `nbf` and ending at `exp`. The resource server must verify the signature before trusting the claims. JWT header and payload contents are only Base64URL-encoded and are not encrypted for confidentiality by default.

### 3.2. Choosing lifetime based on risk

There is no single fixed lifetime suitable for all APIs. Lifetime should be based on data sensitivity, action risk, token refresh capability, client-side storage method, and incident revocation capability.

| Factor | Impact on lifetime decision |
|---|---|
| Data sensitivity | Financial, health, or sensitive personal data typically requires a shorter exposure window |
| Impact of the action | Fund transfers, permission changes, and bulk data exports need tighter control than routine read operations |
| Client type | Browsers and mobile devices have different storage risks than services running in controlled environments |
| Revocation capability | Self-contained JWTs verified offline are hard to revoke immediately without a denylist or state-check mechanism |
| Usage frequency | Overly short lifetimes increase refresh frequency and load on the authorization server |
| Business conditions | Session duration, transaction windows, and re-authentication requirements may impose specific limits |

Access tokens should generally have a short lifetime just sufficient for the client's work. High-risk actions may require re-authentication, step-up authentication, or additional checks even while the access token is still valid. Do not extend access token lifetime merely to avoid handling refresh; balance user experience, system load, and the impact if a token is stolen.

Refresh tokens typically have a longer lifetime than access tokens, but require separate policies for absolute lifetime, inactivity timeout, revocation, and rotation. Do not issue refresh tokens to clients or grants that do not need session persistence. For public clients such as mobile apps or SPAs, pay special attention to protecting refresh tokens and consider rotation with reuse detection.

### 3.3. Checking expiration and clock skew

Resource servers must check `exp` and `nbf` using a synchronized system clock. Machines can drift by a few seconds due to time synchronization, so systems may allow a small, bounded, uniformly configured clock skew window.

Clock skew must never become a way to accept long-expired tokens. If an overly large skew is allowed, effective usage time exceeds policy. Monitor time synchronization and test cases where a token has just expired, is before `nbf`, or has invalid time claims.

`iat` can help detect tokens that are too old or issued abnormally far in the future, but applying such rules must align with the issuer and token profile. Never replace `exp` checks with `iat` checks.

### 3.4. Expired access tokens and refresh tokens

When an access token expires, the client can use a refresh token to request a new access token if the grant, session, and policy are still valid. Refresh tokens must only be sent to the authorization server; never send them to resource servers or attach them to business requests.

General refresh flow:

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh_token>
```

The authorization server must verify the refresh token, client binding (if any), session status, lifetime, and current authorization policy. The new access token may only be issued with permitted scopes and audiences. Clients cannot escalate privileges by sending arbitrary scopes in a refresh request.

With refresh token rotation, each successful refresh issues a new refresh token and invalidates the old token per policy. If an old token is reused, it may indicate the token has been copied. The authorization server can revoke the entire token family or related session, then require the user to re-authenticate. Rotation must be implemented consistently on server and client to avoid concurrent refresh requests invalidating a legitimate session.

### 3.5. Revocation and limiting effective lifetime

Expiration and revocation are different mechanisms. `exp` limits the latest time a token is accepted; revocation makes a token unacceptable before that time upon events such as logout, token leak detection, account lockout, or permission changes.

Common approaches include:

- **Short access token lifetime:** limits remaining usage window if a token is leaked.
- **Token introspection:** the resource server queries the authorization server for token status, suitable for opaque tokens or systems requiring centralized status checks.
- **Denylist by `jti`:** the resource server rejects tokens whose IDs have been revoked; the list must be retained until the corresponding token expires.
- **Session or token version:** the service checks current session status or permission version when business rules require fast revocation.
- **Signing key rotation:** replaces keys through a controlled process; revoking a key can simultaneously affect many tokens signed with that key.

Self-contained JWTs allow resource servers to verify offline, reducing dependency on the authorization server per request. In exchange, a validly signed JWT may continue to be accepted until expiration if there is no additional state check. Opaque tokens typically require introspection or state lookup, centralizing revocation capability at the cost of network dependency and requiring caching considerations.

Client-side logout only removes tokens from client storage; it does not automatically invalidate issued JWT access tokens across all resource servers. The logout contract must state clearly which revocation mechanism applies and the expected effective delay.

## 4. Scope: limiting granted actions

### 4.1. What does scope mean?

Scope represents the range of permissions granted to a client in an access token. Scope names should describe actions and resources clearly enough for resource servers to enforce. Examples:

| Scope | Intended permission |
|---|---|
| `orders:read` | Read order information within permitted boundaries |
| `orders:create` | Create orders |
| `orders:cancel` | Request order cancellation when business conditions permit |
| `profile:read` | Read a published set of profile fields |
| `payments:refund` | Perform refunds according to granted functional permissions |

Scopes should follow the principle of least privilege. Avoid granting overly broad scopes such as `admin` to clients that only need to read a single resource type. If an API has actions with different risk levels, separate scopes so they can be granted, checked, audited, and revoked as needed.

### 4.2. Issuing and checking scopes

The authorization server decides which scopes may be granted based on the client, grant, user identity, consent, and system policy. A client may request a set of scopes, but that request does not obligate the authorization server to grant all of them.

The resource server must verify scopes server-side for each endpoint or operation. For example, `POST /v1/orders/{id}/cancellations` may require `orders:cancel`; an order-reading endpoint may require `orders:read`. If the token lacks the required scope, the request is rejected per contract, typically `403 Forbidden` for a valid bearer token with insufficient permissions.

Do not trust scope values sent directly by the client in headers or body. Scopes used for access decisions must come from the verified token or from a trusted introspection result. In JWTs, the `scope` claim is commonly represented as a space-delimited string; parsing and claim naming must follow the agreed token profile.

### 4.3. Scopes do not replace object-level authorization

Scopes typically express functional permissions at the API level. `orders:read` does not mean a user can read every order in the system. The resource server must still verify the relationship between the identity, tenant, and target object being accessed.

For example, a user with `orders:read` may read their own orders, but must not substitute another `orderId` to read someone else's order. Similarly, the `profile:read` scope does not by itself determine which sensitive attributes a user may view. Object-level and attribute-level authorization policies must still be enforced.

Distinguishing concepts:

| Concept | Question answered | Example |
|---|---|---|
| Scope | Which group of API actions is the client allowed to perform? | `orders:read` |
| Role | Which organizational group or function does the user belong to? | `support-agent`, `finance-manager` |
| Claim | Which attribute does the token assert about the subject or session? | `sub`, `tenant_id`, `acr` |
| Object-level permission | Does the subject have permission on this specific record? | Does the order belong to an allowed account/tenant? |
| Attribute-level permission | Which fields may the subject read or write? | May they view the address or change the status? |

Roles can serve as inputs for an authorization server or policy engine to decide scopes. However, resource servers should not infer object-level permissions solely from role names without verifying the relationship to the resource.

### 4.4. Avoiding redundant and ambiguous scopes

Scopes need consistent naming, clear documentation, and concrete mapping to endpoints or operations. Avoid overlapping scopes, names that do not clarify actions, or scopes with differing meanings across services.

When designing scopes:

- Separate read, create, update, delete, and sensitive actions when business rules require distinct control levels.
- Do not grant scopes solely because the client asks for them; the authorization server must enforce allowlists and issuance policies.
- Restrict scopes to the appropriate resource server or audience.
- Clearly define default scopes, optional scopes, and forbidden scopes per client/grant type.
- Establish a process to change and revoke scopes when roles, consent, or integration contracts change.
- Test cases where tokens contain unknown scopes, missing scopes, excess scopes, or scopes issued to the wrong client.

## 5. Audience: identifying the API allowed to receive the token

### 5.1. What is audience?

Audience (`aud`) identifies the intended recipient of a token. For access tokens, the audience is typically the resource server or API identifier. When an API receives a token, it must verify that its own identifier is among the permitted audiences.

Example:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user_123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1795000900
}
```

The token above is issued for `orders-api`. `billing-api` must not accept this token merely because it has a valid signature or was issued by the same identity provider. If a token is designed with multiple audiences, each resource server only accepts it when it is explicitly listed and policy permits such sharing.

### 5.2. Audience differs from scope

Audience and scope answer two different questions:

- `aud`: which service is this token meant to be sent to?
- `scope`: which actions does this token allow within the granted boundaries?

A token with the right `aud` but missing `scope` must still be rejected for that action. A token with the right scope but the wrong `aud` must also be rejected because the token was not issued for the API receiving the request.

| Audience | Scope | Example decision at Orders API |
|---|---|---|
| Correct `orders-api` | Has `orders:read` | May proceed to object-level authorization checks and return data if permitted |
| Correct `orders-api` | Missing `orders:read` | Reject due to missing functional permission |
| Wrong `billing-api` | Has `orders:read` | Reject due to wrong recipient |
| Wrong `billing-api` | Missing `orders:read` | Reject; both recipient and permission are invalid |

Do not use scope as a substitute for audience or audience as a substitute for scope. Verify both independently.

### 5.3. Exact audience validation

Per the JWT format, `aud` may be a single string or an array of strings. The resource server must check that its expected identifier is present according to the system's exact matching rules. Do not validate via substring matching, as similar-looking identifiers could be accepted erroneously.

Each API should have a stable audience identifier configured on the server. Do not take the expected audience from query parameters, arbitrary headers, or client-supplied data. If an API supports multiple audiences, that list must be explicitly configured with a clear business justification.

In OpenID Connect, an ID token's `aud` usually identifies the OIDC client it was issued for. An access token's `aud` identifies the resource server per the access token profile in use. Therefore, do not substitute an ID token for an access token or apply a single audience rule without distinguishing token types.

### 5.4. Isolating tokens across APIs

Suppose a system has `orders-api`, `billing-api`, and `profile-api`. If all APIs accept every token issued by a single issuer, a token stolen from one client can be tried across multiple places. Restricting audience reduces cross-service token misuse.

Design goals should include:

- Each resource server has its own audience or a clear resource identification convention.
- The authorization server only issues tokens for audiences that the client and grant are permitted to access.
- Resource servers verify `iss` and `aud` against their own trust configuration.
- A token used for one API is not automatically forwarded to another API.
- If a service must call another service, issue an appropriate token for the next target or use a token exchange mechanism per the chosen architecture; do not forward raw user tokens to every downstream service by default.

## 6. Token verification at the resource server

Before checking scopes and executing business logic, the resource server must verify the token against an explicit profile. For signed JWTs, common steps include:

1. Read the header and payload as untrusted data; do not use claims for authorization yet.
2. Select the algorithm from the server's configured allowlist; reject unsupported or disallowed algorithms.
3. Obtain the verification key from a trusted source bound to the configured issuer. `kid` is only used to select a key within that trusted key set.
4. Verify the signature before trusting the payload. Never accept a JWT merely because Base64URL decoding succeeded.
5. Verify `iss` matches the expected issuer.
6. Verify `aud` contains the resource server's audience using exact rules.
7. Verify `exp`, `nbf`, and required timing rules.
8. Verify token type and purpose per profile; do not confuse ID tokens, access tokens, or tokens for other protocols.
9. Read scopes from the verified token and verify required permissions for the operation.
10. Verify object-level permissions, attribute-level permissions, and business state before reading or modifying data.

Do not fetch key URLs such as `jku` or `x5u` from an untrusted JWT to load arbitrary keys. Never let the token dictate the verification algorithm. Issuer configuration, metadata endpoints, and JWKS must come from trusted configuration; missing `kid` handling must fail securely and log appropriately.

With opaque access tokens, the resource server typically calls an introspection endpoint over a protected channel to determine whether the token is active and retrieve needed attributes. Verify that introspection responses come from a trusted authorization server, handle timeouts and network failures according to policy, and keep cache TTLs short enough not to unduly delay revocation enforcement.

## 7. Secure token storage and transmission

Short lifetimes, narrow scopes, and exact audiences cannot protect a token if it is leaked on the client or in logs. Treat access tokens—and especially refresh tokens—as authentication secrets.

- Transmit tokens only over TLS; never place tokens in URLs, query strings, or filenames, as these easily appear in access logs, browser history, and analytics systems.
- Never write full tokens to logs, exceptions, traces, analytics, or error reports. If correlation is needed, use an event ID or a safely designed fingerprint.
- In browsers, consider the Backend for Frontend (BFF) pattern to keep tokens server-side and use session cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes; also evaluate CSRF protections for cookie-authenticated requests.
- If an SPA holds tokens in browser memory, assess XSS risk, lifetime, and session renewal capability. Avoid storing long-lived refresh tokens where JavaScript can read them if the architecture offers a safer alternative.
- On mobile devices, use OS-provided secure secret storage and control backups, logs, clipboard, and diagnostic data.
- For service-to-service communication, use a secret manager or platform credential mechanism; restrict secret read permissions and rotate according to procedure.
- Never send refresh tokens to resource servers. Only the authorization server may process refresh token grants.

If there is a requirement to reduce the risk of stolen bearer tokens, the architecture can consider sender-constrained tokens such as mTLS or DPoP depending on client and server support. These mechanisms add usage binding controls; they do not replace checking lifetime, audience, scope, or object-level permissions.

## 8. Example token policy for a multi-API system

Suppose a system has three resource servers: Orders API, Billing API, and Profile API. The policy can be described as follows:

| API | Audience | Example scopes | Additional rules |
|---|---|---|---|
| Orders API | `https://orders-api.example.com` | `orders:read`, `orders:create`, `orders:cancel` | Verify owner/tenant and order state |
| Billing API | `https://billing-api.example.com` | `payments:read`, `payments:refund` | Refund actions require dedicated functional permission and auditing |
| Profile API | `https://profile-api.example.com` | `profile:read`, `profile:update` | Filter readable/writable attributes by identity |

A shopping client application that only needs to read and create orders can be issued an access token for Orders API with `orders:read orders:create`. That token must not contain `payments:refund` and must not have Billing API's audience. If a flow requires a refund, an authorized service or user must obtain credentials issued for Billing API under a separate policy.

Example of a rejected request:

```text
Request: GET /v1/orders/ord_999
Token audience: https://billing-api.example.com
Token scope: orders:read

Result: rejected because audience does not match Orders API.
```

Even when the audience is correct and the scope includes `orders:read`, the API still needs to verify whether `ord_999` is within the subject's access scope. If not, the request must be rejected under object-level authorization policy. This prevents confusing permission to call an endpoint type with permission to access every record.

## 9. Testing lifetime, scope, and audience

Testing must cover valid tokens, invalid tokens, and cross-API boundaries. Do not verify only the HTTP status code; for rejected requests, verify that data and side effects remain unchanged.

| Test group | Case | Expected outcome |
|---|---|---|
| Lifetime | Token past `exp` | Reject; do not execute business logic |
| Lifetime | Current time before `nbf` | Reject per documented clock skew |
| Lifetime | Missing `exp` in a profile requiring expiration | Reject |
| Lifetime | Invalid `exp` or wrong-type time claim | Fail safely (reject) |
| Issuer | `iss` not in trusted issuers | Reject |
| Signature | Invalid signature, untrusted key, or algorithm outside allowlist | Reject |
| Audience | Token intended for another API | Reject even if signature is valid |
| Audience | `aud` is an array containing the correct resource | Pass audience check if profile permits; proceed with remaining checks |
| Scope | Missing endpoint-required scope | Reject due to missing functional permission |
| Scope | Unknown scope or client-supplied scope outside the token | Do not grant additional permissions |
| Object-level | Has scope but ID belongs to a different tenant | Reject per object-level authorization policy |
| Token type | Sending an ID token to an API | Reject due to wrong token purpose/type |
| Refresh | Expired or revoked refresh token | Do not issue a new access token |
| Refresh rotation | Reusing an already rotated refresh token | Detect reuse and handle session/token family per policy |
| Revocation | Token revoked before `exp` | Reject within the documented revocation window |

Beyond automated tests, verify real-world configuration: time synchronization across nodes, introspection caching, JWKS updates during key rotation, unavailable issuer handling, and how clients handle concurrent refreshes. Integration tests help catch cases where one service validates tokens differently from another.

## 10. Design and review checklist

Before releasing an API that uses tokens, the development team should confirm:

1. **Token purpose:** clearly distinguish access tokens, refresh tokens, and ID tokens; each type is used only where intended.
2. **Lifetime:** appropriate `exp`, `nbf`/`iat` rules, small clock skew, and documented refresh policy.
3. **Revocation:** define how logout, account lockout, token leakage, and permission changes affect active tokens.
4. **Refresh tokens:** restrict where they are stored and sent; define rotation, reuse detection, inactivity timeout, and absolute lifetime where appropriate.
5. **Scopes:** clear scope names, least privilege, endpoint mapping, and authorization server issuance policies.
6. **Audience:** each API has a configured recipient identifier; wrong-audience tokens are rejected.
7. **Verification:** validate signature, issuer, audience, timestamps, token type, and scope before executing business logic.
8. **Deep authorization:** verify functional, object-level, and attribute-level permissions; scopes do not replace these checks.
9. **Token protection:** TLS, secure storage, no tokens in URLs or logs, and controlled access to secrets.
10. **Testing and monitoring:** negative test cases, cross-API tests, audit logging for refresh/revoke events, and alerts for anomalous behavior.

## Conclusion

Lifetime limits the period during which a token can be used; scope limits the API actions granted; audience limits which resource servers may accept the token. Resource servers must verify all three alongside signature, issuer, token type, and object-level permissions before performing business operations. When these rules are defined per endpoint and API, tokens become clearly scoped credentials that are easy to test and manageable when leaked or in need of revocation.
