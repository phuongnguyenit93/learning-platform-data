# Distinguishing JWT, Access Token, Refresh Token, and Login Session

## 1. Four Concepts Often Collectively Called "Tokens"

In an application with login, we frequently encounter the terms **JWT**, **access token**, **refresh token**, and **login session**. They are related, yet do not belong to the same conceptual layer:

- **JWT** is a format for representing claims inside a token, which can be protected by signature or encryption.
- **Access token** is a credential used to request access to resources within a granted scope. It can be a JWT or an opaque string.
- **Refresh token** is a credential used in a token issuance flow to request a new access token according to policy. It is typically kept confidential and not sent to resource APIs.
- **Login session** is the state or period during which a system maintains an authenticated interaction for a user/subject. A session can be managed server-side or based on client-side credentials.

Confusing them leads to flawed designs: treating a JWT as a login session, using a refresh token to call APIs, thinking access token expiration means the user must log in again, or assuming deleting a browser cookie revokes all issued tokens.

**It is necessary to identify which question each component answers:** JWT addresses *how data is represented*; access token addresses *what access rights are presented*; refresh token addresses *the ability to request new credentials*; session addresses *authenticated interaction state and its lifecycle*.

This article falls under the **Security - JSON Web Token (JWT)** domain from a general security perspective, independent of programming languages and frameworks.

## 2. Quick Comparison Table

| Criterion | JWT | Access token | Refresh token | Login session |
| --- | --- | --- | --- | --- |
| Nature | Token format based on JSON claims | Credential to access resources | Credential to request a new access token | State/relationship of an authenticated interaction |
| Question answered | How is token data represented? | Which resources are allowed to be called? | Can a new token issuance be requested? | Is the user still in a logged-in session? |
| Can it be a JWT? | It is itself a JWT | Yes | Possible, though typically opaque | Can use JWT as a representation medium, but session does not equate to JWT |
| Typical recipient | Component that understands and verifies JWT | API/resource server | Authorization server or token issuing service | Application, session server, or identity service |
| Purpose | Carry claims and protect data | Present granted access rights | Continue the access token issuance flow | Maintain logged-in state across multiple requests |
| Lifetime | Per token claims/policy | Usually short | Usually longer than access token, subject to separate policy | Has idle timeout, absolute timeout, and separate termination conditions |
| Revocation | Requires additional mechanism or distrusting key/policy | Can expire, be revoked, or be rejected | Can be revoked, rotated, or invalidated | Session state can be terminated or revoked |

Characteristics such as lifetime, storage method, revocation mechanism, and token form depend on the protocol as well as system policy. The table above describes common usages, not mandatory requirements for every product.

## 3. JWT Is a Format, Not a Usage Role

JWT is specified in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). A JWT carries a set of claims represented in JSON. A JWT is typically protected in one of the following ways:

- **JWS:** signature or MAC protects integrity and origin by key. With compact JWS, the header and payload are Base64url-encoded so the token holder can read them; Base64url is not confidential encryption.
- **JWE:** encrypts content to protect confidentiality and integrity according to the chosen mechanism.

A compact JWS-formatted JWT typically has three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Illustrative payload example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

In the example:

- `iss` is the issuer.
- `sub` is the subject referred to.
- `aud` is the intended recipient.
- `iat` and `exp` are issuance and expiration times in NumericDate, measured in seconds since the Unix epoch.
- `scope` is a claim per usage convention/profile; not a mandatory core JWT registered claim.

The key point is that **JWT does not indicate by itself what role the token is serving**. A JWT can be used as an access token, an ID token in OpenID Connect, an assertion between services, or another message type per contract. The recipient must know the token type and intended purpose, and then verify against the right rules.

Conversely, an access token can be an opaque string without JWT structure. Therefore:

```text
JWT != Access Token
Access Token can be a JWT or an opaque token
Refresh Token can be a JWT or an opaque credential
Login Session != JWT
```

## 4. Access Token: Credential for Accessing Resources

### 4.1. What Is an Access Token Used For?

An access token represents granted access rights within a specific scope and context. The client presents the access token to the **resource server/API** when wanting to perform a permitted operation.

Example of an HTTP request using a bearer access token:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

This is a common transmission method under the bearer token model. Any party that obtains a bearer token can present it, so the access token must be protected as a credential. Not every access token uses this exact header; transport depends on the protocol and usage profile.

### 4.2. An Access Token Is Not Necessarily a JWT

There are two common forms:

| Form | Characteristics | How the resource server validates |
| --- | --- | --- |
| **JWT access token** | Carries claims such as issuer, subject, audience, expiration, and scope; can be verified locally | Verify signature/algorithm/key, issuer, audience, time, token type, and policy |
| **Opaque access token** | Reference string that does not reveal claims on its own | Look up status/permissions via a system-supported mechanism, e.g., token introspection or internal data store |

JWT can reduce the need to call a central service on every request if the resource server already has trusted keys and policies. Opaque tokens can help centralize control and reflect updated state faster through lookups. Each choice carries trade-offs in availability, latency, revocation, and key management.

### 4.3. Access Tokens Should Limit Permissions and Audience

An access token should grant only the permissions needed for a specific purpose:

- **Audience:** which API or resource server the token is intended for.
- **Scope/permission:** permitted operations or resource scope.
- **Expiration:** the time window during which the token can be accepted.
- **Subject/client:** which user, application, or workload the token represents under the protocol.

For example, a token with `aud: "orders-api"` and `scope: "orders:read"` cannot automatically be used at `payments-api` or to perform order write operations. The resource server must verify audience, scope, and policy on the specific resource.

**A valid access token does not mean every request is allowed.** The API still needs to evaluate permissions on the action and resource the client is requesting.

## 5. Refresh Token: Credential to Request a New Access Token

### 5.1. What Problem Does a Refresh Token Solve?

Access tokens typically have short lifetimes to limit damage if leaked and reduce the window during which stale permissions remain valid. If users had to re-enter credentials every time an access token expired, the experience would be inconvenient.

A refresh token allows the client to request a new access token from the authorization server **without repeating the entire login flow**, provided the refresh token and related session/policy remain valid.

Refresh tokens typically:

- Are sent only to the authorization server or designated token endpoint.
- Are not sent to resource servers to call business APIs.
- Have separate expiration and revocation policies.
- Are strictly protected because they can be used to obtain many new access tokens.
- May be rotated, replacing the old refresh token with a new refresh token after each use.

### 5.2. Access Token Refresh Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Application
    participant AS as Authorization Server
    participant API as Resource Server
    C->>API: Call API with access token
    API-->>C: Reject because access token expired
    C->>AS: Request new token + refresh token
    AS->>AS: Verify refresh token, client, and policy
    alt Refresh token valid
        AS-->>C: New access token (possibly with new refresh token)
        C->>API: Retry API with new access token
        API-->>C: Process per granted permissions
    else Refresh token invalid
        AS-->>C: Deny new token issuance
        C-->>C: Require re-login per policy
    end
```

The diagram illustrates the general idea. How refresh tokens are sent, client authentication, rotation, and error responses must follow the specific token issuance protocol. In OAuth 2.0, refresh tokens are sent to the authorization server at the token endpoint according to protocol rules; the resource server does not use refresh tokens to access resources.

### 5.3. A Refresh Token Is Not a "Long-Lived Access Token"

The two credentials have different purposes:

| | Access token | Refresh token |
| --- | --- | --- |
| Presented to | Resource server/API | Authorization server |
| Purpose | Access resources | Request new access tokens |
| Permissions represented | Granted access scope | Ability to continue the token issuance flow |
| Lifetime | Usually short | Usually longer, yet subject to limits and separate policy |
| When compromised | Attacker can use access rights within token limits | Attacker can request new access tokens, so risk is usually higher and longer-lasting |

Refresh tokens should not be sent along with every API request. If a resource API accepts a refresh token and treats it like an access token, that is a separation-of-duties flaw.

### 5.4. Rotation and Reuse Detection

With **refresh token rotation**, after a client successfully uses the current refresh token, the authorization server issues a new refresh token and invalidates the old one. If the old token is used again, the system can treat that as a sign the token was copied and apply protective measures, such as revoking the entire related token family or terminating the session.

Rotation needs to be implemented under clear rules:

1. On each refresh, the server determines whether the refresh token is still valid and which session/client it belongs to.
2. The server issues a new access token and the next refresh token (if rotation is used).
3. The old refresh token is invalidated per policy.
4. The server records the lineage across issuances to detect reuse of old tokens.
5. When reuse is detected, the server executes the defined response action.

Rotation does not exist automatically just because a refresh token is represented as a JWT. It is a lifecycle and state management mechanism at the token-issuance layer.

## 6. Login Session: Logged-In State Across Multiple Requests

### 6.1. What Is a Login Session?

HTTP does not inherently maintain logged-in state between independent requests. After successful authentication, a system needs a way to recognize that subsequent requests belong to the same session or same authenticated context. **Login session** is the concept describing that interaction state.

A login session can contain or reference:

- User/subject identifier.
- Login time and authentication method.
- Multi-factor authentication status or assurance level.
- Last activity time.
- Absolute expiration time.
- Device/client or session context.
- Locked, terminated, or re-authentication-required state.
- Links to issued access tokens, refresh tokens, or other credentials.

A login session typically has its **own lifecycle**. A user may still have a session at the identity service while the API's access token has expired. Conversely, an access token may not have expired per `exp` yet the session has been terminated or account status has changed; the system needs a mechanism for the resource server to know this if security requirements demand it.

### 6.2. Session ID and Session Cookies

A common stateful design:

1. The user logs in successfully.
2. The server creates a session record and generates a random, unpredictable session ID.
3. The browser stores the session ID in a cookie.
4. Each subsequent request sends the cookie; the server looks up the session ID to find session state.
5. Upon logout or session expiration, the server invalidates the session record.

Example cookie header:

```http
Set-Cookie: session_id=<opaque-random-value>; Secure; HttpOnly; SameSite=Lax; Path=/
```

The cookie above carries a **reference identifier**, not necessarily all session data. The server uses this identifier to look up state. Its attributes:

- `Secure`: send the cookie only over an appropriate secure channel (HTTPS).
- `HttpOnly`: restricts accessing the cookie from client-side scripts.
- `SameSite`: partially controls sending cookies in cross-site contexts, helping reduce some CSRF risks.
- `Path` and related attributes: limit the scope where the cookie is sent.

These attributes must be chosen according to architecture and application requirements. A cookie by itself does not prove a session is still valid; the server must still check state and policy.

### 6.3. Stateful Sessions vs. Token-Based Sessions

| Characteristic | Server-side stateful session | Self-contained credentials like JWT |
| --- | --- | --- |
| Primary state | Stored on server/session store | Part of the claims reside in the token |
| Each request | Usually looks up session ID | Can verify locally if token has signature and trusted key |
| Immediate revocation | Can invalidate session record centrally | Requires additional mechanism, denylist, status check, or different design |
| Latest information | Can read current state from session store | Claims can be stale until token expires or is additionally checked |
| Operations | Requires available session store shared across instances | Requires managing keys, lifetimes, policies, and potentially still revocation state |

One should not call an architecture "completely stateless" merely because it uses JWT. If the system needs revocation lists, session state, refresh token management, or latest permission checks, it still maintains state in those components.

## 7. One Login Session Can Relate to Multiple Tokens

A login session does not necessarily correspond one-to-one with a single JWT or a single access token. After authentication, the system can:

- Maintain a session at the identity service.
- Issue access tokens for one or more resource servers with appropriate audiences and permissions.
- Issue a refresh token to continue requesting access tokens.
- Re-issue access tokens multiple times throughout the session.
- Terminate the session, revoke the refresh token, and apply policy to still-valid access tokens.

```mermaid
flowchart TD
    U["User authenticates successfully"] --> S["Login session at identity service"]
    S --> RT["Refresh token / token continuation mechanism"]
    RT --> A1["Access token #1<br/>aud = orders-api"]
    RT --> A2["Access token #2<br/>aud = profile-api"]
    A1 --> R1["Resource server: orders-api"]
    A2 --> R2["Resource server: profile-api"]
    S --> E["Logout / session expired / revoked"]
    E -.->|"Block refresh"| RT
    E -.->|"Revocation policy or wait for exp"| A1
    E -.->|"Revocation policy or wait for exp"| A2
```

The diagram shows a possible relationship, without asserting that every system issues multiple tokens or stores refresh tokens identically. Key point to remember: **a session is a broader state than a single access token**. One session can produce many access tokens at different times.

## 8. Session and Token Lifetimes Are Not Necessarily Identical

A system can enforce multiple time limits:

| Lifetime | Applies to | Meaning |
| --- | --- | --- |
| **Access token lifetime** | Access token | Duration during which an API can accept the token if other checks pass |
| **Refresh token lifetime** | Refresh token | Duration during which the credential can still be used to request new tokens, if not revoked |
| **Idle session timeout** | Login session | Ends session if there is no activity within a specified period |
| **Absolute session timeout** | Login session | Caps total session lifespan, even when the user is continuously active |
| **Reauthentication interval** | Authentication process | Requires user to re-authenticate after an interval or before sensitive operations |

Illustrative example:

- Login session has an absolute timeout of 8 hours.
- Session ends after 30 minutes of inactivity.
- Access token lives for 10 minutes.
- Refresh token can be used while the session remains valid, subject to separate policy.

During those 8 hours, the client may receive many different access tokens. When an access token expires, the client can request a new one with the refresh token. This **does not necessarily create a new login session** and does not necessarily require the user to re-enter credentials.

If the session is terminated at hour 2, the authorization server must reject subsequent refresh requests per policy. Already-issued access tokens may still pass local signature verification until expiration, unless resource servers have a mechanism to detect revocation or session termination.

## 9. Logout, Revocation, and Expiration: Three Different Actions

The following actions have different scopes:

| Action | What happens? | What is not guaranteed to happen? |
| --- | --- | --- |
| **Deleting cookie/local credential** | Client stops sending the credential stored at that location | Does not revoke stolen token copies or tokens on other devices |
| **Ending session** | Session state is invalidated at the session manager | Does not automatically invalidate all self-contained access tokens if resource servers do not check state |
| **Revoking refresh token** | Credential can no longer be used to request new access tokens | Does not necessarily invalidate previously issued access tokens |
| **Revoking access token** | Token is marked no longer acceptable via supported revocation mechanism | No universal immediate effect via JWT alone; verifier must check state |
| **Token expiration** | Token is no longer accepted after `exp` per time policy | Does not delete token from device or end the entire session |
| **Logging out at identity provider** | Session at the identity service may be ended | Does not automatically log out all applications or revoke all credentials without a coordination mechanism |

### Example When a User Logs Out

Suppose a user has:

- A login session at the identity service.
- A refresh token stored on the client.
- A JWT access token still valid for 7 minutes.

When the user clicks "Log out", the system can:

1. Delete client-side cookies/credentials.
2. Call the logout flow or terminate the session at the identity service.
3. Revoke the refresh token or related token family.
4. If the access token must be blocked immediately, update revocation state and ensure the resource server checks that state; otherwise, the token may still be accepted until `exp`.

Thus, a UI displaying "logged out" does not by itself prove that every copy of the access token everywhere has become invalid. The architecture must clearly define logout scope: local app, identity provider session, single device, all devices, or all credentials.

## 10. Risks and Protection Principles

### 10.1. Compromised Access Token

If an access token is a bearer credential, an attacker can present it while the token remains accepted. Mitigations:

- Use HTTPS/TLS.
- Limit audience, scope, and lifetime.
- Do not log raw tokens or place tokens in URLs.
- Protect token storage according to the threat model.
- Consider sender-constrained tokens when needing to bind tokens to the presenter.

### 10.2. Compromised Refresh Token

A refresh token typically has the capability to mint new access tokens, so it can carry higher value than a single access token. Need to:

- Send refresh tokens only to the authorization server strictly per protocol.
- Store with high protection.
- Apply rotation and reuse detection where appropriate.
- Bind to client/session when supported by protocol and architecture.
- Revoke when compromise is detected or when the session ends.

### 10.3. Session Fixation and Session Hijacking

If an attacker can force a victim to use a session ID known beforehand by the attacker, and the victim then logs in, the attacker can attempt to reuse that session ID. An important measure is to **generate a new session ID after authentication or privilege elevation**, while invalidating the old session identifier per policy.

For session cookies, choose appropriate Secure, HttpOnly, SameSite, and cookie scope attributes; combine anti-CSRF measures when automatic cookie submission poses risks. XSS can still perform actions on behalf of the user even when cookies are set to HttpOnly, so the application must be protected against malicious scripts.

### 10.4. Confusing ID Token with Access Token

In OpenID Connect, an **ID token** conveys authentication information to the client per OIDC rules. An **access token** is used to access resource servers. Both can be represented as JWTs, yet their audiences and purposes differ. Resource servers must not by default accept ID tokens as access tokens.

### 10.5. Assuming JWT Handles Revocation Automatically

Self-contained JWTs can be verified locally, but that prevents token data from updating automatically when sessions or permissions change. If early revocation is required, the system must have an additional state mechanism, such as a denylist, introspection, session checks, or short access token lifetimes combined with appropriate risk requirements.

## 11. How to Choose a Model for a System

No single model fits every case. You can start with these questions:

| Need | Design direction to consider |
| --- | --- |
| Need centralized session control and immediate logout | Server-side stateful session or centralized state-checking mechanism |
| Multiple APIs need local claims verification | JWT access token with clearly configured issuer, audience, keys, and policies |
| Want centralized token revocation | Opaque access token or JWT combined with introspection/denylist |
| Want to reduce re-logins when access tokens expire | Refresh token with clear lifetime, rotation, and revocation |
| Web application using session cookies | Random session ID, protected cookies, CSRF management, and session lifecycle |
| Need to reduce risk of copied tokens being reused | Sender-constrained tokens and corresponding proof verification |

A real system may combine multiple choices: stateful sessions at the identity provider, centrally managed refresh tokens, short-lived JWT access tokens for multiple APIs, and secure cookies in the web app. What matters is clearly defining **who manages which state, which credential is sent where, and what conditions terminate validity**.

## 12. Concept Distinction Exercise

An application exhibits the following behaviors:

1. The user logs in successfully and the application receives a `session_id` cookie.
2. The application uses an access token to call `orders-api`.
3. The access token expires after 10 minutes.
4. The application sends a refresh token to the authorization server and receives a new access token.
5. The user logs out; the server ends the session and invalidates the refresh token.

Classify each item:

| Component/event | Concept |
| --- | --- |
| Token string with header, claims, and signature | JWT (if formatted per RFC 7519/JWS) |
| Credential sent to `orders-api` | Access token |
| Credential sent to authorization server to obtain a new token | Refresh token |
| Logged-in state maintained after authentication | Login session |
| Cookie containing random identifier referencing a session record | Session cookie/session ID |
| Timestamp when the access token is no longer accepted | Access token expiration |
| Event where the server terminates session state | Session termination |
| Invalidating the refresh credential | Refresh token revocation |

If the new access token is also a JWT, being a JWT does not turn it into a refresh token. **Token format and credential function are two independent classification axes.**

## 13. Conclusion

JWT, access token, refresh token, and login session are related but cannot be used interchangeably:

- **JWT** describes the format for representing claims and the token protection mechanism.
- **Access token** enables the client to present access permissions to a resource server within a granted scope.
- **Refresh token** enables the client to request a new access token via the issuance flow if the credential and policy remain valid.
- **Login session** maintains authenticated interaction state and has its own lifecycle.

An access token can be a JWT or opaque. A refresh token can use another format and is usually kept confidential. One session can span multiple access token issuances. Logout, revocation, and expiration also have different scopes.

Good security design begins with clearly delineating each credential, where it is permitted to be sent, who is responsible for verifying it, how it is stored, and what conditions end its validity.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and integrity protection.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWT content encryption.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how bearer access tokens are used.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens in OAuth 2.0.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status via the authorization server.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and identity layer over OAuth 2.0.
