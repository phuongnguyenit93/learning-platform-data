# Do Not Use ID Tokens Instead of Access Tokens to Call APIs

In an OpenID Connect (OIDC) flow, an application may receive both an ID token and an access token. Both tokens may be issued simultaneously and sometimes both have JWT format, yet they serve two different purposes. **An ID token is for the OIDC client to verify the user authentication result; an access token is for the Resource Server to grant API access.** Sending an ID token to an API instead of an access token breaks the trust boundary and can lead to token substitution, accepting the wrong intended recipient, or bypassing access permissions that the API needs to enforce.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OIDC for authentication; exploring authorization codes, PKCE, scopes, access tokens, and ID tokens; token verification, session management, consent, refresh, revocation, and defending against attacks across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Two Tokens, Two Security Contracts

OAuth 2.0 is an authorization framework. It enables clients to obtain access tokens to access protected resources. OIDC builds on OAuth 2.0 and adds a user authentication layer. When a client requests the `openid` scope, the OpenID Provider may issue an ID token so the client knows the authentication result.

| Attribute | ID token | Access token |
|---|---|---|
| Purpose | Communicates user authentication result to the OIDC client. | Represents granted permissions to call a Resource Server. |
| Intended recipient | OIDC client (Relying Party), typically identified in `aud`. | Target API or resource, per audience/resource and Authorization Server contract. |
| Primary verifier | OIDC client. | Resource Server receiving the request. |
| Common contents | `iss`, `sub`, `aud`, `exp`, `iat`, possibly `nonce`, `auth_time`, `acr`, `amr`. | May represent subject, client, scope/permission, audience, lifetime, and other details per profile. |
| Format | OIDC ID tokens are JWTs. | Can be an opaque string or JWT; OAuth 2.0 does not require access tokens to be JWTs. |
| Usage | Verify login and establish application session context. | Sent to the API via the specified mechanism, typically `Authorization: Bearer`. |

The most important distinction is **audience and issuance purpose**. An ID token is issued to a client so the client can verify identity during an authentication event. An access token is issued so a Resource Server can decide whether to accept a request. Having both tokens issued by the same provider, having valid signatures, or sharing a `sub` claim does not make them interchangeable.

## 2. ID Tokens Are for OIDC Clients

An ID token is a JWT structure issued by an OpenID Provider per OIDC Core. It conveys claims about the authentication event and the authenticated subject. An ID token typically contains the following claims:

| Claim | Meaning | How the Client Uses It |
|---|---|---|
| `iss` | Issuer that issued the token. | Match exactly against the issuer configured and trusted by the client. |
| `sub` | Subject identifier within the issuer's scope. | Combine with `iss` to identify the account; do not assume it is a global ID or email. |
| `aud` | Intended recipient of the ID token. | Must include the `client_id` of the OIDC client intended to receive the token. |
| `azp` | Authorized party, used in cases defined by OIDC. | Check per OIDC rules, especially when `aud` has multiple values. |
| `exp` | Expiration timestamp. | Reject expired tokens, accounting for reasonable clock skew policy. |
| `iat` | Issuance timestamp. | Verify reasonableness of the issuance time. |
| `nonce` | Value binding the ID token to the initial authentication request. | If the client sent a nonce, match the claim against the nonce stored for that transaction. |
| `auth_time` | Timestamp when the user was authenticated. | Used when the authentication request included `max_age` or the app checks login freshness. |
| `acr`, `amr` | Information about authentication level or methods per profile. | Interpret according to OpenID Provider policy and contract. |

The client must verify the ID token signature using the issuer's trusted keys, validate permitted algorithms, `iss`, `aud`, `exp`, `iat`, and related OIDC requirements. When `nonce` is present, it must be matched against the initiated request. If checks fail, the client must not establish a login session based on that token.

An ID token is not a blanket license to access data. The `sub` claim only identifies the subject within the issuer's scope; it does not prove that the subject has permission to read a profile, modify a record, or call every API. Resource access permissions must be expressed via access tokens and enforced by the Resource Server according to policy.

## 3. Access Tokens Are for Resource Servers

An access token is the credential a client presents to a Resource Server when calling an API. The token represents permissions granted within a specific context. That context may be delegated access on behalf of a user, app-only access for the application/service itself, or another authorization model supported by the Authorization Server.

An access token can be:

- **Opaque token:** an unstructured string that the client cannot interpret on its own. The Resource Server can verify it via introspection or an internal lookup mechanism.
- **JWT access token:** a structured, signed token following a provider profile or contract. The Resource Server can verify the signature and claims per policy.

OAuth 2.0 does not stipulate that every access token must be a JWT. Therefore, clients should not decode tokens or rely on uncommitted claim fields. The API must know clearly which type of access token the Authorization Server issues and how to verify it accordingly.

For a JWT access token, the Resource Server typically needs to check:

1. Valid signature using trusted keys bound to the configured issuer.
2. Signing algorithm on the allowlist; do not trust an algorithm suggested by the token itself.
3. `iss` matching the trusted issuer.
4. `aud` or resource indicator covering the API receiving the request.
5. `exp`, `nbf` if present, and other time conditions still valid.
6. Scopes, roles, or permissions required for the action.
7. Subject context and business policy, such as tenant, owner, sharing relationships, and resource state.

For opaque tokens, the Resource Server can call the introspection endpoint per RFC 7662 or look up status using an agreed mechanism. The Resource Server must not treat transmission over HTTPS as sufficient to accept a token; TLS protects the channel, while the API must still verify credentials and access permissions.

## 4. Why Cannot an ID Token Be Used to Call an API?

### Wrong Audience

An ID token is issued to the OIDC client's `client_id`. An API is typically a separate resource server with its own audience. If an API accepts an ID token merely because the signature is valid and `iss` is trusted, the API may accept a token issued for another recipient. This is an audience validation and trust-boundary failure.

For example, client `work-planner-web` receives an ID token with `aud` set to `work-planner-web`. API `calendar-api` should only accept access tokens issued for `calendar-api` per configuration. Having an employee's `sub` in the ID token and being signed by the same issuer does not turn it into a token for `calendar-api`.

### An ID Token Is Not an API Permission Contract

An ID token focuses on authentication results. It does not necessarily contain API scopes or permissions, and identity claims cannot substitute for authorization decisions. If an API relies on `sub` inside an ID token to permit reading or modifying data without checking scopes, audience, and resource policies, the API has invented an authorization model not guaranteed by the protocol.

### Risk of Token Substitution and Confused Deputy

If an API accepts any JWT from a trusted issuer without checking token type, audience, and issuance purpose, an attacker can present a valid token meant for another client or service. The API becomes a confused deputy: it uses its own privileges to process a request based on an authentication assertion not issued for that API.

Typical failure scenario:

1. An application logs a user in via OIDC and receives an ID token.
2. The application sends the ID token to an API because it looks like a valid JWT.
3. The API checks only the signature and issuer, skipping audience and token type.
4. The API extracts `sub` from the ID token as the verified identity and processes the request, even though the token was issued for the client rather than the API.

The result is that the API mistakenly accepts a token intended for a different purpose. Being unexpired with a valid signature does not fix this flaw.

## 5. The Right Flow: Authenticate with ID Token, Call API with Access Token

In the Authorization Code Flow with OIDC, the client requests the `openid` scope along with scopes needed for APIs. The Authorization Server returns an authorization code, which the client then exchanges at the token endpoint to receive an ID token and an access token. Each token is used according to its own contract.

```mermaid
sequenceDiagram
    actor U as User
    participant C as OIDC client
    participant OP as OpenID Provider / AS
    participant API as Resource Server
    U->>C: Initiate login
    C->>OP: Authorization request: code, openid, API scopes, PKCE
    OP->>U: Authentication and consent if needed
    OP-->>C: Authorization code via redirect
    C->>OP: Exchange code with code_verifier
    OP-->>C: ID token + access token (and possibly refresh token)
    C->>C: Verify ID token and create application session
    C->>API: API request with access token
    API->>API: Verify access token, audience, and permissions
    API-->>C: Return permitted data
```

This workflow has two verification steps on two different sides:

- **The OIDC client verifies the ID token** to confirm the login result and link the account via `(iss, sub)`.
- **The Resource Server verifies the access token** to decide whether the API request is permitted.

Do not pass an ID token to an API as a way to "prove the user logged in." If the API needs to know which user is being represented, the access token must be issued with the appropriate context, and the API must interpret the subject according to the token contract. If a multi-service system needs to propagate authorization context, use a supported token exchange or delegation mechanism rather than renaming or reusing ID tokens.

## 6. Examples of Correct and Incorrect HTTP Requests

Suppose an application has received:

- `id_token`: authentication token intended for client `work-planner-web`.
- `access_token`: token issued to call `calendar-api` with event-reading scope.

Correct request sending the access token:

```http
GET /v1/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token_for_calendar_api>
Accept: application/json
```

Incorrect request using the ID token:

```http
GET /v1/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <id_token_for_work_planner_web>
Accept: application/json
```

The API must reject the second request because the token was not issued for that audience/API and is not the access token type the API accepts. Never attempt to "fix" this by adding `sub` or scopes to the ID token on the client side; the client has no authority to alter claims signed by the issuer.

Some systems may issue access tokens as JWTs with `aud`, `scope`, or `client_id` claims; others use opaque tokens. Specific claims are not identical across all providers. The API contract must clearly state the issuer, audience/resource, token type, and verification policy.

## 7. Distinguishing Token Storage and Lifecycle

ID tokens and access tokens have different lifecycles. An ID token is typically processed by the client after login to create an application session. A backend web application can issue its own session cookie with appropriate security attributes; the browser does not need to send the ID token to each API. Mobile clients can maintain an application session and manage tokens using the platform's secure storage mechanisms.

Access tokens are stored or held only to the extent needed to call APIs. Because a bearer token can be used by whichever party holds it, it must be protected from logs, URLs, analytics, untrusted JavaScript, and easily extractable storage. Refresh tokens, if issued, have longer-term value and require strict control, potentially using rotation or client/device binding depending on platform capabilities.

Logging out of the application needs to handle both the application session and tokens per policy. Deleting an ID token from memory does not automatically revoke access tokens or refresh tokens; conversely, an expired access token does not necessarily terminate the login session at the OpenID Provider. These states must be managed separately.

## 8. How Should an API Verify Tokens?

A Resource Server needs a clear token acceptance policy. That policy should be configured from trusted issuers, not inferred from tokens sent by clients. General steps:

1. Receive the access token via an API-supported method, typically the HTTP `Authorization` header with the `Bearer` scheme.
2. Identify which issuer and profile the token belongs to per trusted configuration.
3. If the token is opaque, use introspection or the designated lookup mechanism. If the token is a JWT, verify the signature using keys bound to the issuer.
4. Check token type per profile, issuer, audience/resource, expiration, and required claims.
5. Check scopes/permissions needed for the endpoint and action.
6. Check business-layer permissions: owner, tenant, sharing relationships, status, and other constraints.
7. Process the request only when all checks pass; otherwise, return an appropriate authentication error or access denial.

With JWT access tokens per RFC 9068, the Resource Server can apply the JWT Access Token profile, where `typ` is commonly expressed as `at+jwt`. However, not every access token follows this profile; only check `typ` when specified by the issuer's contract. Regardless of the profile used, the API must verify that the token was issued for the right resource and carries the required permissions.

APIs should not share a single generic validation function for both ID tokens and access tokens and merely tweak a few optional claims. Validation policies should be clearly separated by token type and intended recipient. This reduces the risk of a token valid in one context being mistakenly accepted in another.

## 9. OIDC UserInfo Also Requires an Access Token

OIDC defines the UserInfo endpoint for clients to retrieve claims about the user. The client calls UserInfo using an access token issued for that purpose, typically with scopes such as `openid profile email` depending on need and policy. The UserInfo endpoint must not be called with an ID token as though an ID token were a general bearer token.

Upon receiving a UserInfo response, the client must verify that `sub` in the response matches `sub` in the ID token within the same authentication context. This comparison prevents mistakenly associating profile information with a different user. The client must also honor requested scopes and store only attributes truly needed.

## 10. Handling Invalid Tokens and API Responses

APIs should distinguish authentication errors from permission errors:

| Situation | Appropriate API Result | Meaning |
|---|---|---|
| Missing token or invalid token | `401 Unauthorized` | The API did not receive valid credentials. |
| Sending an ID token instead of an access token | `401 Unauthorized` or authentication error per API contract | Wrong token type or audience; must not be processed as an access token. |
| Expired or revoked access token | `401 Unauthorized` | The token is no longer accepted. The client may request a new token per policy. |
| Valid access token but missing scope | `403 Forbidden` or `insufficient_scope` response per Bearer Token Usage | Identity/token is accepted, but lacks required permissions. |
| Valid token and sufficient scope, but user lacks permission on the record | `403 Forbidden` or response not disclosing resource existence per policy | Business authorization check failed. |

Error responses should not leak internal information such as signing keys, issuer configuration, or sensitive verification details. Security logs can record the error type, involved issuer/client/resource, and correlation ID, but must not log raw tokens.

## 11. Additional Defenses

- **Audience binding:** access tokens must only be accepted by the API/resource for which the token was issued.
- **Separate validation policies:** OIDC clients verify ID tokens; Resource Servers verify access tokens. Never use an ID token as a fallback access token.
- **Use Authorization Code + PKCE:** reduces the risk of authorization codes being stolen and exchanged by another client.
- **Verify `state` and `nonce`:** `state` binds the authorization response to the client request; `nonce` binds the ID token to the OIDC authentication request.
- **Restrict scopes:** request and grant least-privilege permissions, and check specific permissions at the API.
- **Protect tokens:** transmit only over TLS, keep out of URLs, avoid logging, and restrict storage locations.
- **Verify issuer and keys:** trust only configured issuers; fetch JWKS from trusted metadata and enforce signature and algorithm allowlists.
- **Lifecycle management:** give access tokens appropriate lifetimes; protect refresh tokens with rotation/revocation when supported.
- **Do not trust self-asserted client claims:** APIs must not use headers or body fields such as `X-User-Id` as proof of identity without a separate authentication and trust-binding mechanism.

## 12. Test Matrix for Detecting Token Misuse Bugs

| Test Case | Token or Condition Sent to API | Expected Outcome |
|---|---|---|
| Valid access token | Correct issuer, audience, lifetime, scope, and resource permission | Accept request. |
| Valid client ID token | Valid signature, but `aud` is the OIDC client | Reject; do not accept as access token. |
| Valid JWT from another issuer | Signature may be valid under another key, but issuer is untrusted | Reject. |
| Access token with right issuer, wrong audience | Token intended for another API | Reject. |
| Expired access token | `exp` has passed | Reject authentication. |
| Access token missing scope | Valid token, but lacks permission for the endpoint | Deny permission. |
| Access token with sufficient scope, wrong tenant | User lacks permission for the target resource | Deny per business policy. |
| Opaque token no longer active | Introspection returns `active=false` | Reject. |
| JWT access token with tampered payload | Signature is no longer valid | Reject. |

These test cases should be included in API security testing, verifying both logs and responses. In particular, there should be an explicit negative test proving the API rejects a valid ID token issued to the very client currently in use.

## 13. Misconceptions to Avoid

- **"Both are JWTs so they can be used interchangeably."** Format does not determine purpose; audience and issuance contract determine who a token is for.
- **"The ID token has `sub`, so the API can identify the user."** `sub` is not an access permission. The API needs an appropriate access token and resource permission checks.
- **"A valid ID token signature is enough for the API to accept it."** The API must also verify token type, issuer, audience, expiration, and permissions under the access token contract.
- **"Access tokens always contain user information."** Access tokens can be opaque or represent app-only permissions; do not infer identity solely from having a token.
- **"An ID token can be sent to UserInfo."** UserInfo is called with an access token per OIDC.
- **"Logging out or deleting the ID token revokes all tokens."** Application sessions, ID tokens, access tokens, and refresh tokens have separate lifecycles.
- **"APIs can trust `X-User-Id` sent by the client."** Client-controlled headers are not proof of identity without a separate trust mechanism.

## 14. Takeaways

An ID token is proof of an authentication result intended for an OIDC client; an access token is an authorization credential intended for a Resource Server. ID tokens must be verified by the client per OIDC, including issuer, audience, signature, expiration, and `nonce` when applicable. Access tokens must be verified by the API according to the issuer's contract, including signature or status, issuer, audience/resource, expiration, scopes/permissions, and resource policies. Do not accept an ID token for API calls simply because it is a valid JWT or contains a `sub` claim. Use the ID token to establish login context on the client and use an access token with the right audience to call APIs; if authorization context needs to be passed across services, use a supported delegation/token exchange mechanism.

## Standards References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 8693 — *OAuth 2.0 Token Exchange*.
- OpenID Connect Core 1.0 — ID Token Validation and UserInfo Endpoint sections.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
