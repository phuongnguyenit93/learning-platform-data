# OAuth Does Not by Itself Define How Users Sign In

When an application has a **Sign in with another account** button, users often think that OAuth is a sign-in protocol. This phrasing is easy to understand in product communication, but it is technically inaccurate. OAuth 2.0 is designed for **resource access authorization**. It allows users to grant an application permission to call APIs on their behalf. OAuth does not standardize how an application determines user identity, nor does it define a unified identity token.

OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0. OIDC defines how a client requests authentication information and receives an **ID token** to know which user signed in. Therefore, when user sign-in is needed, the common practice is to use OIDC; when API access authorization is needed, use the authorization mechanisms of OAuth 2.0. An OIDC flow still uses many OAuth components, but the two protocols solve two different questions.

## OAuth 2.0 Solves the Authorization Problem

Suppose a user wants a calendar management application to read events in their online calendar. The application needs permission to read the calendar, but it should not ask the user to send their calendar account password to the application. OAuth 2.0 allows the application to redirect the user to the calendar service's authorization server. The user authenticates with that service, reviews the requested permissions, and approves or denies. If approved, the application receives an **access token** to call the calendar API within the granted scope.

OAuth 2.0 describes the roles and how components exchange information:

| Component | Role |
| --- | --- |
| **Resource owner** | The owner of the resource; typically the user whose data needs to be accessed. |
| **Client** | The application wanting to access resources on behalf of the resource owner or under the application's own identity. |
| **Authorization server** | The server that authenticates authorization requests, handles consent, and issues tokens. |
| **Resource server** | The API or service protecting resources and verifying access tokens before returning data. |

In the example above, the calendar service plays the roles of authorization server and resource server; the calendar management application is the client. A large system can separate these two server roles into distinct services.

The authorization server usually has to authenticate the user before letting them approve permissions. However, OAuth does not prescribe the sign-in screen, credential type, MFA policy, or standardized meaning of a user identity. Those details belong to the policies and mechanisms of the authorization server, or are standardized by another protocol such as OIDC.

An access token is a credential the client presents to the resource server to prove granted access permissions. The token can be an opaque string that the API needs to look up, or a JWT whose signature and claims can be verified. Regardless of format, an access token is issued for the purpose of resource access. It is not by default proof of sign-in usable across all applications.

OAuth also has flows not tied to a user. For example, a background service can use client credentials to obtain an access token and call an API with the permissions of the service itself. This case shows that OAuth can grant permissions without a user signing in.

## OIDC Adds an Identity Authentication Layer

OpenID Connect builds on OAuth 2.0 and adds conventions for a client to verify that a user was authenticated by an OpenID Provider. When a client sends the `openid` scope, the request is interpreted as an OIDC request. After completing the flow, the client receives an **ID token** containing claims about the identity and the authentication event.

An ID token is typically a signed JWT. Important claims include:

| Claim | Meaning |
| --- | --- |
| `iss` | Issuer, identifying the OpenID Provider that issued the token. |
| `sub` | Subject, user identifier within the issuer's scope. This is typically a stable identifier key for linking accounts. |
| `aud` | Audience, the client or recipients for whom the ID token was issued. The client must confirm that audience contains its `client_id`. |
| `exp` | Time when the token expires. Clients must not accept expired tokens. |
| `iat` | Time when the token was issued. |
| `nonce` | Value binding the ID token to the initial authentication request if the client sent a nonce. |
| `auth_time`, `acr`, `amr` | Additional information about the time or level/method of authentication, if issued by the provider and the system has conventions for using them. |

OIDC also defines the UserInfo endpoint for a client to request additional user information using an appropriate access token. Clients should only request the claims they need. For instance, `profile` and `email` request certain groups of profile information; they do not replace business API access permissions.

When creating an internal account from OIDC information, the pair of `iss` and `sub` should be used as the provider-linked identifier. Emails can change, may be unverified, or may be reused according to provider policy; therefore, email should not be assumed by default to be an immutable identifier key. If business logic must rely on email, check verification status such as `email_verified` and apply the system's own rules.

The two tokens have different purposes and audiences:

| Criterion | Access token | ID token |
| --- | --- | --- |
| Used to | Call resource servers/APIs | Tell the client the authentication result and subject identity |
| Audience | Target API or resource | Client that requested authentication |
| Content | Permissions, scopes, subject, or info serving the API depending on design | OIDC claims about issuer, subject, audience, and authentication event |
| Format | Can be opaque or JWT | JWT per OIDC |
| Verified at | Resource server | OIDC client |

Do not send an ID token to an API in place of an access token. Conversely, do not take an access token and infer on your own that the user has signed in to the application. An access token may represent service permissions, have an audience specific to an API, or lack identity information in a format the client can understand.

## The Authorization Code Flow with PKCE

For web applications, mobile applications, and modern clients, the **Authorization Code combined with PKCE** flow is a common foundational choice. When using OIDC, the client adds the `openid` scope and processes the ID token. This flow separates authenticating the user at the provider from the application's token exchange.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Application (client)
    participant AS as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Select Sign In
    C->>C: Generate state, nonce, code_verifier
    C->>AS: /authorize with code_challenge and scope
    AS->>U: Authenticate user and handle consent
    U->>AS: Complete authentication / approve
    AS-->>C: Redirect to callback with authorization code and state
    C->>C: Verify state
    C->>AS: /token with authorization code and code_verifier
    AS-->>C: ID token, access token, and possibly refresh token
    C->>C: Verify ID token, create application session
    C->>API: Call API using access token
    API-->>C: Return data if token and permissions are valid
```

Key steps:

1. **Prepare the request.** The client generates a random, unpredictable `state` value bound to the session/browser initiating the sign-in. With OIDC, the client also generates a `nonce` to bind the ID token to the request. The client also generates a sufficiently strong random `code_verifier`, then computes `code_challenge` via SHA-256 hashing using the `S256` method.
2. **Redirect to the authorization endpoint.** The client sends a request containing `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, and `code_challenge`. With OIDC, scope must include `openid`; `profile`, `email`, or API scopes may also be requested if truly needed.
3. **Authentication and consent.** The authorization server executes its authentication process according to its policy. The user sees which permissions the application is requesting and approves or denies. Consent does not mean the application gets full access; it only grants the permissions described in the request and provider policy.
4. **Receive the authorization code.** If approved, the authorization server redirects the browser to the registered `redirect_uri`, accompanied by the authorization code and `state`. The client must match `state` against the stored value before continuing. The authorization code has a short lifetime, is single-use, and is tied to the client/redirect URI per authorization server rules.
5. **Exchange code for tokens.** The client sends the authorization code along with `code_verifier` to the token endpoint. The authorization server recomputes the challenge and issues tokens only if the verifier matches the challenge received in the first step. Confidential clients must also authenticate with the authorization server using their registered method; public clients cannot keep a confidential client secret in applications distributed to users.
6. **Verify identity and create session.** With OIDC, the client verifies the ID token before trusting its claims. Afterward, the application can create its own sign-in session. If needing to call an API, the client sends the access token to the right resource server.

PKCE ensures that an authorization code stolen during redirection is not enough to exchange for tokens: the attacker also needs the corresponding `code_verifier`. PKCE is especially important for public clients such as mobile apps and browser-executed apps; it is also a recommended layer of defense for confidential clients.

`state`, `nonce`, and PKCE are related but do not replace one another. `state` binds the response to the request initiated by the client and helps prevent CSRF/login CSRF. `nonce` binds the ID token to the OIDC request, helping detect tokens that are replayed or attached to the wrong session. PKCE binds the authorization code exchange to the client that initiated the request.

## Scopes, Consent, and Effective Permissions

Scopes describe the boundary of permissions requested by a client. Scope names and meanings are defined by the authorization server or API. For example:

- `openid`: requests performing authentication per OIDC and receiving an ID token.
- `profile`, `email`: requests profile or email claim groups per OIDC and provider rules.
- `calendar.read`: permission to read the calendar defined by the calendar API.
- `orders.read`, `orders.write`: permissions to read and update orders defined by the business API.

Scopes are not an identity, nor do they by themselves fully describe permissions on individual records. An API may also need to check whether the user owns the order or belongs to the corresponding tenant. Therefore, the resource server must check both the token and business authorization rules.

Clients should request the minimum permissions needed for the current task. Incremental authorization can be used: initially ask only for profile read permission, then later request calendar or order permissions when the user enables the corresponding feature. This helps users understand why permissions are granted and reduces impact if a token is exposed.

Consent can be approved by the user, approved by an organization administrator, or handled by the provider per configured policy. Clients should not assume every scope requires a separate consent screen, or that user consent replaces API authorization checks. APIs must still restrict actions by audience, scope, subject, tenant, and resource policies.

## Verifying Tokens in the Right Place

Decoding a JWT only reveals claim contents; it does not prove the token was issued by a trusted issuer or has not been tampered with. Systems must verify tokens according to their type and role.

**The client verifies the OIDC ID token** before using it to sign in:

- Trust only configured issuers. Metadata discovery and the issuer's JWKS over HTTPS can be used to locate verification keys; do not fetch keys from arbitrary sources indicated by the token itself.
- Verify the signature using an allowed algorithm and appropriate key. Do not accept insecure algorithms or bypassed signatures.
- Match `iss` strictly; verify `aud` contains the application's `client_id`. If there are multiple audiences, handle `azp` per OIDC rules.
- Check `exp` and related time limits; accept `nbf` only if the token has reached its valid time. Small clock skew may be permitted per configuration.
- If the request sent `nonce`, verify that the `nonce` claim in the ID token matches the stored value and is used only once. If policy requires a recent authentication time, also check `auth_time` against the requested condition.

**The resource server verifies the access token** according to the API contract:

- If the token is a JWT, verify the signature, issuer, the API's audience, expiration, and required claims/scopes according to the token profile accepted by the system.
- If the token is opaque, use the introspection endpoint or verification mechanism provided by the authorization server. Treat the token as valid only when the returned status and information meet requirements.
- After verifying the token, proceed to check permissions on specific resources. An `orders.read` scope does not mean the caller can read all orders.

APIs should accept access tokens via the `Authorization: Bearer ...` header over a TLS connection. Do not put tokens in URLs, where they can appear in browser history, server logs, referrer headers, or analytics systems. Do not write tokens, authorization codes, refresh tokens, or client secrets to logs.

## Sign-In Sessions, Refresh, and Revocation

A system typically has three distinct lifecycles:

1. **Session at the OpenID Provider.** The provider may keep a session cookie after the user signs in. Consequently, the next authorization attempt may not require re-entering credentials, depending on provider policy.
2. **Application session.** After verifying the ID token, the application typically creates its own session to maintain signed-in state. On the web, the session can be represented by a cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags; CSRF protection is needed for cookie-based operations. Session identifiers should be rotated after sign-in or privilege elevation, with inactivity and maximum lifetime limits set.
3. **Access token lifecycle.** The access token has its own expiration and is sent to APIs. The application session can remain valid while the access token has expired, or the access token can remain valid after the user signs out from the interface.

When an access token expires, the client can use a refresh token if the authorization server issued one and policy permits. Refresh tokens are sent only to the token endpoint to request new tokens; never send them to APIs. This is high-value information because it can extend access capability. Clients must store refresh tokens securely, restrict where they are used, and never log them.

With refresh tokens for public clients, **rotation** should be used: on each refresh, the server issues a new refresh token and invalidates the old one. If the old token is reused, the server can detect signs of theft and revoke the entire related token family. Where supported by the platform, sender-constrained tokens such as DPoP or mTLS can bind tokens to the client's key, reducing the risk of a stolen token being reused elsewhere.

OAuth has a token revocation mechanism for clients to request token revocation. However, revocation effectiveness depends on how the resource server validates tokens. A self-contained JWT access token verified completely offline by the API can continue to be accepted until `exp`, unless the API adds state checking, a denylist, or very short lifetimes. Therefore, if near-instantaneous revocation is needed, the architecture must account for introspection or revocation state synchronization mechanisms.

Signing out of an application typically requires clearing the local session and revoking the refresh token if appropriate. If the product needs to sign out of the provider session as well, the corresponding OIDC/provider logout mechanism must be integrated. One should not assume deleting an application cookie automatically signs the user out of the provider, or immediately revokes all issued access tokens.

## Applying by Application Type

| Application type | Common implementation approach | Points to note |
| --- | --- | --- |
| **Web with backend** | Backend acts as a confidential client, uses Authorization Code + PKCE, exchanges the code on the server, and creates an application session using a cookie. | Keep tokens server-side whenever possible; cookies need security attributes and CSRF protection. Do not let tokens appear in URLs or logs. |
| **Single-page application (SPA)** | Is a public client, uses Authorization Code + PKCE. Can use Backend-for-Frontend (BFF) so the backend holds tokens and the browser only keeps a session cookie. | Do not embed a client secret in frontend code. If the browser holds tokens, mitigate XSS risk, limit token lifetime and scope, and avoid persistent storage where JavaScript can read it if architecture permits. |
| **Native mobile app** | Uses the system browser for user authentication, then returns to the app via universal link/app link or registered callback; uses Authorization Code + PKCE. | Mobile apps are public clients; do not embed a shared client secret. Store tokens in OS secure storage and validate callback links to reduce the risk of another app hijacking the return flow. |
| **Service-to-service** | Typically uses client credentials or workload identity mechanisms to obtain an access token with a narrow audience and permissions. | These are workload permissions, not user sign-in. Protect workload credentials, limit scopes, and validate audience at the API. |

In web or mobile applications with a user sign-in UI, OIDC helps the client recognize the user; access tokens remain intended for APIs. In service-to-service communication, OAuth can grant permissions to workloads without needing a user ID token. Flow selection must be based on client type, where secrets can be kept, and which principal the token represents.

## Common Design Mistakes

- **Using an access token as proof of sign-in.** The token may be intended for another API or represent a service. Use OIDC and verify the ID token to establish user identity.
- **Only decoding a JWT and trusting claims.** Signature, issuer, audience, expiration, and relevant conditions must be verified before use.
- **Sending an ID token to an API.** The API needs an access token with an audience intended for the API and must check permissions itself.
- **Treating scopes as complete authorization.** Scopes are typically API-level permissions; ownership, tenant, and business policies must still be checked.
- **Omitting PKCE or using overly broad redirect URIs.** Always use PKCE with `S256`, register exact redirect URIs, and avoid open redirects.
- **Putting a client secret in an SPA or mobile app.** Code distributed to user devices cannot hold a shared secret; register the client as public and use PKCE.
- **Assuming logout immediately revokes all tokens.** Application sessions, provider sessions, refresh tokens, and access token lifetimes must be managed separately.
- **Asking for too many permissions upfront.** Request minimal scopes, explain the reason, and only ask for more when features require them.

In new designs, prefer Authorization Code with PKCE and avoid legacy flows unsuitable for modern applications such as the Implicit Flow or Resource Owner Password Credentials Grant. All token exchange endpoints and callbacks must use HTTPS; redirect URIs must match registered values exactly. `state`, `nonce`, PKCE, token lifetimes, audience validation, and secure storage are complementary layers of defense.

## Self-Check Through a Scenario

A retail application wants to let users sign in with an OpenID Provider and then read orders from a sales API. A reasonable design can proceed as follows:

1. The application initiates OIDC Authorization Code + PKCE with `openid profile` and a minimal API scope such as `orders.read`.
2. After receiving the authorization code, the application exchanges the code along with `code_verifier` for tokens. The application verifies the ID token, uses `iss` and `sub` to link the account, and creates its own sign-in session.
3. When needing to read orders, the application sends the access token to the sales API. The API checks that the token was issued by a trusted issuer, has an audience intended for the API, is not expired, and has the `orders.read` permission; then the API checks whether the user is permitted to view the specific order.
4. When the user signs out, the application clears its session and handles the refresh token according to revocation policy. If the access token is a JWT verified offline by the API, the API may continue accepting that token until expiration if there is no additional revocation mechanism.

This scenario illustrates the boundary of responsibilities: **OIDC helps the application verify which user signed in; OAuth 2.0 handles granting permissions for the application to call APIs; the API remains responsible for checking permissions on resources.** These principles apply generally to web, mobile, and services, independent of programming language or implementation framework.
