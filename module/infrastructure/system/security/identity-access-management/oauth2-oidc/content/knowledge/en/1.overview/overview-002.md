# What Is OpenID Connect and the Authentication Layer Built on OAuth

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Overview** chapter. The scope of the module is:

> Distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, then learn authorization code, PKCE, scope, access token, and ID token. Study token verification, session management, consent, refresh and revocation, defense against attacks, applied to web, mobile, and service applications.

This is cross-platform security knowledge. The mechanisms in this lesson are presented at the protocol level and can be applied to web applications, mobile applications, single-page applications, and services; they are not restricted to Java, Spring, or Spring Security.

After this lesson, learners will be able to explain why OAuth 2.0 does not by itself define a complete sign-in protocol, describe how OpenID Connect (OIDC) adds an identity and authentication layer, distinguish an ID token from an access token, and identify the key steps for an application to trust an authentication result.

## What Problem Does OAuth 2.0 Solve?

OAuth 2.0 is an authorization framework. It allows an application (client) to obtain limited access to protected resources, typically on behalf of a user, without requiring the user to provide their password to that application.

For example, a user grants a calendar application access to the list of events in their account. The calendar application redirects the user to the authorization server to sign in and approve access permissions. Afterward, the application receives an **access token** and sends this token to the calendar API (resource server). The API verifies the token and decides whether the request is allowed.

OAuth focuses on answering the question **“what is the client allowed to do with which resources?”**. It defines the roles, how permissions are granted, and how the client obtains credentials to call resources. OAuth 2.0 itself does not standardize how a client determines the end user's identity, does not mandate an ID token format, and does not define a complete sign-in flow so that an application can use that result as a session identity.

Therefore, one cannot simply look at an access token and conclude which user signed in. An access token may be an opaque string or a structured token like a JWT; it may represent client permissions, user-delegated permissions, or another principal depending on how the system is designed. Even when an access token contains claims resembling user information, its meaning and usage still depend on the contract between the issuer and the API receiving the token.

## How Does OpenID Connect Add an Authentication Layer?

OpenID Connect is an identity layer built on top of OAuth 2.0. OIDC reuses OAuth's redirect mechanisms, authorization code issuance, and token exchange, while adding standardized rules for a client to request and receive authentication information about a user.

When a client requests the `openid` scope, an OAuth request becomes an OIDC request. After the user authenticates at the OpenID Provider (OP), the client can receive an **ID token**. An ID token is a JWT containing claims confirming the authentication event and identifying the subject relative to the issuer, such as `iss`, `sub`, `aud`, `exp`, and `iat`. OIDC also defines how to retrieve user information via the UserInfo endpoint and how to discover provider configuration.

Common roles:

- **End-user**: the user who performs the sign-in and may approve sharing information or access permissions.
- **OpenID Provider (OP)**: the system that authenticates the user and issues OIDC results. In many deployments, the OP is also the OAuth authorization server.
- **Relying Party (RP)**: the application that relies on the authentication result from the OP; in OIDC, this is the client.
- **Resource server**: the API that protects data or functionality and validates the access token before serving requests.

OIDC does not replace OAuth. The two protocols solve two related but distinct questions:

| Aspect | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Primary goal | Resource access authorization | Authentication and providing identity information to the client |
| Question | What is the client allowed to access? | Which subject was authenticated by the OP? |
| Typical token info | Access token | ID token; often accompanied by an access token |
| Token consumer | Resource server/API consumes the access token | RP/client verifies the ID token; API consumes the access token |
| Scope | Scopes describe access permissions | The `openid` scope enables OIDC; other scopes request claim sets or additional permissions |

An OIDC sign-in session often creates an application session at the same time and may issue an access token to call APIs. These two matters must be managed separately: the application session determines the signed-in state at the client, while the access token represents the access permissions accepted by the resource server.

## Key OIDC Components

### ID Tokens and Claims

An ID token is structured proof of an authentication result sent by the OP to the RP. It is typically encoded as a JWT consisting of a header, payload, and signature. The payload contains claims. Core claims include:

| Claim | Meaning |
|---|---|
| `iss` | The issuer that issued the token; the RP must match it exactly against the configured trusted issuer. |
| `sub` | Subject identifier issued by the issuer. This is the appropriate identifier key for linking accounts within the issuer's scope. |
| `aud` | Intended audience of the token; for an ID token, it must include the RP's client ID. |
| `exp` | Expiration time, measured in Unix time. |
| `iat` | Issued-at time. |
| `nonce` | A value binding the response to the initial authentication request when the client sent a nonce. |
| `auth_time` | The time when the user was authenticated, if requested or provided by the provider. |
| `email`, `email_verified` | Email and email verification status, if requested and provided by the provider. |

`sub` is meaningful within the scope of the issuer. Therefore, when storing accounts linked across multiple providers, applications should use the `(iss, sub)` pair as the external identifier. Emails can change, can be reused, or can have different verification policies; email should not be assumed by default to be the sole stable identifier key.

An ID token is meant for the RP/client to verify the authentication result. Do not use an ID token as an access token to call APIs. APIs must validate access tokens according to the contract of the API itself and the issuer, including audience, scopes, or required permissions.

### Access Tokens and UserInfo

An access token is a credential sent to a resource server to access resources. The token may be opaque or a JWT; clients should not guess the format or decode the token to make authorization decisions. The resource server is the party responsible for verifying the token according to its trust configuration.

OIDC defines the UserInfo endpoint for an RP to retrieve additional claims about the user by sending a valid access token. When using this endpoint, the RP needs to verify that the `sub` claim in the response matches the `sub` of the verified ID token. UserInfo may return fewer claims than the client requested, depending on consent, provider policy, and available data.

### Scopes and Claims

Scopes are values the client sends in an authorization request to state the extent of information or permissions the client needs. OIDC requires the `openid` scope; without this scope, the request is not an OIDC request.

Common OIDC scopes include:

- `profile`: requests a group of profile claims such as display name or profile picture.
- `email`: requests the email claim and potentially `email_verified`.
- `address`: requests address information.
- `phone`: requests phone number information.
- `offline_access`: requests permission to receive a refresh token to maintain access when the user is not present; the provider may require consent or additional conditions.

Scopes do not guarantee that all corresponding claims will always appear. The provider may lack the data, the user may decline to share it, or policies may restrict the response. In addition to standard OIDC scopes, systems may also use custom scopes like `orders.read` or `calendar.events` for API access permissions. These API scopes are not synonymous with identity claims.

## The OIDC Authorization Code Sign-In Flow

For modern web applications, SPAs, and native applications, the Authorization Code flow is a common foundational choice. The client directs the user to the OP via the browser, receives an authorization code through the redirect URI, and exchanges the code for tokens at the token endpoint. For public clients such as SPAs or mobile apps, PKCE must be used to bind the code to the client that initiated the request.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Application (RP)
    participant P as OpenID Provider
    participant A as API (Resource Server)
    C->>C: Generate state, nonce, and PKCE verifier/challenge
    C->>U: Redirect to authorization endpoint
    U->>P: Sign-in request with scope=openid
    P->>U: Authenticate user and handle consent
    P->>U: Redirect back to RP with authorization code and state
    U->>C: Pass authorization code and state
    C->>C: Verify state
    C->>P: Send code, redirect_uri, and PKCE verifier to token endpoint
    P->>C: Return ID token, access token, and possibly refresh token
    C->>C: Verify ID token and create application session
    C->>A: Send access token when calling API
    A->>A: Verify token and access permissions
```

Key steps:

1. **Client registration.** The client registers with the OP, declaring its client type and exact redirect URIs. Server-side applications can be confidential clients and authenticate at the token endpoint with issued credentials. SPAs and native apps are public clients: code running on a user's device cannot safely hold a shared client secret.
2. **Creating the authentication request.** The client generates a random `state`, a random `nonce`, and a PKCE pair consisting of `code_verifier` and `code_challenge`. The client redirects the browser to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope=openid` along with any required scopes, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.
3. **Authentication and consent.** The OP authenticates the user according to its policy, potentially applying MFA or additional context checks. If data-sharing permissions are requested, the OP may display a consent screen. The user can approve, deny, or grant only partial permissions depending on the provider.
4. **Receiving the authorization code.** The OP redirects the browser back to the registered redirect URI with the code and state. The client compares the received state against the value stored for the corresponding request. The code has a short lifetime, is single-use, and is bound to the client and redirect URI per protocol rules.
5. **Exchanging the code for tokens.** The client sends the code, redirect URI, and `code_verifier` to the token endpoint. The OP checks PKCE by computing the challenge from the verifier and comparing it with the initial challenge. Confidential clients also perform client authentication according to their registered method. If valid, the OP returns the tokens.
6. **Verifying the ID token.** The RP checks the signature, issuer, audience, expiration, and request bindings such as nonce. Only after successful verification does the RP use the allowed claims to establish the signed-in identity.
7. **Creating a session and calling APIs.** The RP creates an application session according to its own policy. When needing to access an API, the client sends the access token over a protected channel; the resource server independently verifies the token and permissions before returning data.

An illustrative authorization request might contain the following parameters (values are placeholders only, not URLs for direct use):

```text
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20email&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256
```

`state`, `nonce`, and PKCE serve different purposes. `state` binds the redirect response to the request initiated by the client and helps prevent CSRF. `nonce` binds the ID token to the authentication request, helping detect replayed or swapped responses. PKCE binds the authorization code to the party holding `code_verifier`, helping prevent an attacker who intercepts the code from exchanging it for tokens. None of these mechanisms replaces the other two.

## Verifying the ID Token Before Trusting the Identity

An ID token is a signed JWT, but decoding the payload only reveals the token's contents; it does not prove the token is valid. The RP needs to verify the token using a trusted JWT/OIDC library and a pre-established issuer configuration. Do not select an issuer based solely on data sent back by the browser.

Core checks include:

- **Signature:** fetch the appropriate public key from the JWKS endpoint of the trusted issuer; verify the signature using an algorithm published by the provider and allowed by the client. Do not accept arbitrary algorithms from the token header, skip signature checks, or downgrade to `none`.
- **Issuer (`iss`):** must match the exact issuer that the client has configured and trusts. Do not accept a token from another issuer simply because its signature can be verified with some key.
- **Audience (`aud`):** must include the RP's client ID. If there are multiple audiences, additionally check `azp` (authorized party) as required by OIDC.
- **Expiration:** check `exp`; check `iat` and reasonable time bounds according to policy. A small, controlled clock skew may be applied.
- **Nonce:** if the request sent a nonce, the value in the ID token must match the nonce stored for that specific sign-in session and must be consumed once.
- **Authentication context:** if the application requested fresh authentication using `max_age`, it must check `auth_time`; if policy requires a specific assurance level, it must evaluate claims such as `acr` or `amr` when supported by the provider.
- **UserInfo binding:** if calling the UserInfo endpoint, verify that `sub` in the response matches the verified `sub` in the ID token.

OIDC Provider discovery information is typically published at the `/.well-known/openid-configuration` path associated with the issuer. This document lists endpoints and metadata such as the issuer, authorization endpoint, token endpoint, JWKS URI, supported signing algorithms, and UserInfo endpoint if available. Clients must retrieve metadata over HTTPS from a trusted issuer, verify the issuer in the metadata, and manage public key updates when the provider rotates keys. Do not fetch JWKS from an arbitrary URL embedded inside a token.

An illustrative payload might look like this:

```json
{
  "iss": "https://identity.example",
  "sub": "user-8f31",
  "aud": "web-client-123",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-0S6_WzA2Mj"
}
```

This is an illustrative payload only. The values in the JSON have no probative value unless the signature and all claims have been verified in the context of the request. Applications should not roll their own token verification logic by splitting a JWT string and comparing a few fields.

## Applying by Application Type

| Application type | Common implementation approach | Key considerations |
|---|---|---|
| Web with backend | The backend acts as a confidential client, performs the code exchange, and holds tokens server-side. The browser receives an application session cookie. | Cookies should have `Secure`, `HttpOnly`, and appropriate `SameSite` policies; protect state-changing operations against CSRF; do not put tokens in URLs or HTML. |
| Browser-based SPA | Authorization Code + PKCE; consider the Backend-for-Frontend (BFF) pattern so the backend holds tokens and the browser only holds a session cookie. | Do not embed a client secret in JavaScript. Minimize the lifetime and scope of tokens in browser memory; defend against XSS because malicious code running in the same origin can manipulate the session or steal tokens accessible to the app. |
| Native/mobile application | Authorization Code + PKCE via the system browser or an external user-agent outside the app. | Do not use an embedded WebView to collect passwords. Use a redirect URI bound to the application, preferring Universal Links/App Links when appropriate, and store sensitive information in OS-provided secure storage. |
| Service-to-service | OAuth Client Credentials is typically suitable when no end user is involved. | This is workload-to-workload authorization; typically there is no user sign-in and no OIDC ID token needed. If user identity is required, a dedicated user-context propagation flow must be designed with clear audience/permission controls. |

In web and mobile apps, the client usually creates a local session after verifying the ID token. This session has its own lifecycle, cookie, or storage mechanism. The fact that the OP still has an active sign-in session does not mean every RP still has an active session; signing out of one application also does not automatically sign the user out of all other applications.

## Consent, Refresh, Revocation, and Sign-In Sessions

Consent is the decision allowing a client to receive certain information or permissions. Applications should request only the necessary scopes, explain the purpose understandably, and handle cases where the user denies or the provider grants only partial permissions. Having signed in should not be treated as meaning the user has consented to all API permissions.

A refresh token allows a client to request a new access token without requiring the user to repeat the full interactive flow. Refresh tokens are high-value because they typically live longer than access tokens. For public clients, providers should apply refresh token rotation or an equivalent sender-constraining mechanism, detect reuse of old tokens, and revoke the related token family when anomalies are detected. Clients must store refresh tokens securely, limit permissions, and handle refresh failures by requiring re-authentication when necessary.

Token revocation can be provided via a revocation endpoint under OAuth mechanisms. Revoking a refresh token generally prevents issuing new access tokens; the immediate effect on already-issued access tokens depends on how the resource server validates tokens, token lifetimes, and the system's revocation mechanisms. With JWTs verified completely offline, an API may continue accepting a token until it expires if there is no additional state-checking mechanism.

Sign-out needs to handle at least the RP's local session: destroy the server-side session, clear cookies or local credentials, and revoke tokens when required by policy. If it is desired to also end the session at the OP, the RP can use a logout mechanism supported by the provider, such as RP-Initiated Logout. The ability to sign out of multiple applications simultaneously depends on OP configuration and support; one should not assume that clearing cookies at one RP ends SSO sessions elsewhere.

## Common Security Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Using an access token as proof of sign-in or using an ID token to call APIs | Confusing token purposes, accepting the wrong audience or permissions | Use the ID token at the RP to verify sign-in; use the access token at the right resource server. Check audience and scopes at each consumer. |
| Not verifying `state` or `nonce` | Responses can be attached to another session, forged, or replayed | Generate unpredictable random values per request, store them bound to the session, and verify them strictly on callback. |
| Not using PKCE or using a weak verifier | An attacker intercepting an authorization code can exchange it for tokens | Use PKCE with `S256`, generate a sufficiently strong random verifier, and keep the verifier secret until code exchange. |
| Overly broad redirect URI or allowing open redirects | Codes or authentication results can be sent to attacker-controlled locations | Register and match redirect URIs strictly; do not construct callbacks from untrusted data; eliminate open redirects. |
| Accepting tokens without verifying issuer, audience, signature, or expiration | Tokens from other systems or forged/expired tokens may be accepted | Use trusted issuer configuration, corresponding JWKS, and standard libraries; validate all claims per OIDC. |
| Only decoding a JWT and trusting the payload | Attackers can alter the payload without the application detecting it | Always verify signatures and claims; do not treat decoding as validation. |
| Exposing tokens in URLs, logs, analytics, or easily accessible storage | Tokens are stolen and reused | Use HTTPS, do not log tokens, avoid query strings, limit access and retention duration, protect storage. |
| Using email as the sole account identifier | Accounts may be wrongly linked when emails change or are reassigned | Use `(iss, sub)` as the identifier key from OIDC; only update emails under an explicit verification policy. |
| Embedding a client secret in an SPA or mobile app | Secrets can be extracted from code or devices | Treat SPAs/mobile apps as public clients; do not rely on embedded secrets, use PKCE, and consider BFF for SPAs. |

In addition to the mistakes above, the RP needs to prevent login CSRF, verify that responses match a pending transaction, protect callbacks and session cookies, limit token lifetimes, and monitor unusual sign-in events. APIs need to check permissions on every request; the fact that a user is signed in does not automatically allow them to access every resource.

## Comprehensive Scenario

A task management application wants to let users sign in with an identity provider account and read a list of projects via an API.

1. The application registers an HTTPS redirect URI and uses Authorization Code + PKCE. It requests `openid profile` for authentication and minimal API scopes such as `projects.read` to read projects.
2. The user authenticates at the OP. After consent, the OP returns an authorization code to the callback along with state. The application verifies state and exchanges the code with the PKCE verifier.
3. The application verifies the ID token: signature using the trusted issuer's keys, exact `iss`, `aud` containing the client ID, valid `exp`, and matching `nonce`. The application uses `(iss, sub)` to look up or create an account link.
4. The application creates its own session. When needing to read projects, it sends the access token to the API. The API verifies the token, checks the audience intended for the API, and checks the `projects.read` permission before returning data.
5. When the user signs out, the application destroys its local session and handles tokens according to policy. If the refresh token is revoked, the application stops using it to request new access tokens and may require the user to re-authenticate.

This scenario shows that OIDC helps the application know which issuer authenticated the user and how the user is identified; OAuth provides the authorization mechanism for the application to call APIs. Both results must be verified and used in their proper roles.

## Key Takeaways

- OAuth 2.0 is an authorization framework; access tokens are for resource servers to control access.
- OpenID Connect adds an authentication and identity layer on top of OAuth 2.0. The `openid` scope enables OIDC requests, and the ID token carries the authentication result for the RP.
- ID tokens and access tokens have different audiences, purposes, and consumers. Do not use them interchangeably.
- Authorization Code + PKCE is the suitable foundational flow for modern web, SPA, and native applications. `state`, `nonce`, and PKCE protect against different threats.
- The RP must verify the signature and claims of the ID token before creating a session; the API must independently verify the access token and permissions on every request.
- Consent, application sessions, OP sessions, refresh tokens, and token revocation have related but non-identical lifecycles.
