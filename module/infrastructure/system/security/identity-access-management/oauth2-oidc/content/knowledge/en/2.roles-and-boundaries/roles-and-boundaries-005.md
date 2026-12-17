# User agent, browser, and back-channel communication

## Lesson objectives

After this lesson, learners can describe the role of the user agent in an OAuth 2.0/OpenID Connect (OIDC) flow, distinguish browser-based communication (front-channel) from direct server-side communication between components (back-channel), trace the path of authorization codes and tokens, and identify what data may pass through the browser as well as how to protect each channel.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module focuses on identity security and access management: OAuth 2.0 for authorization, OIDC for authentication, authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh and revocation, along with defenses for web, mobile, and service applications. The content is at the protocol and system architecture level, applying independently of programming language or framework.

## Who is the user agent in an OAuth/OIDC flow?

A **user agent** is software acting on behalf of the user when interacting with systems. In common OAuth/OIDC flows, the user agent is typically a web browser. On a mobile phone, it is typically the system browser opened by the mobile app for the user to log in. The user agent renders the identity provider's login and consent pages, navigates back to the application upon completion, and passes messages between pages as required by the protocol.

The user agent is not synonymous with the client. These are two distinct logical roles:

- **User agent:** the environment that interacts with the user and performs navigation, typically a browser.
- **Client:** the application that wants to log the user in or request permission to access resources. A client can be a web app with a backend, an SPA running in the browser, a mobile app, or a service.
- **Authorization server:** processes permission requests, authenticates the user, collects consent, and issues authorization codes or tokens. In OIDC, this provider is typically called an OpenID Provider (OP).
- **Resource server:** the API that protects data and validates access tokens before executing requests.
- **Resource owner:** the user authorized to decide on granting access to resources.

In an SPA, client code runs inside the browser, so the user agent is also the client's execution environment. In a web app with a backend, the browser is merely the interaction environment; the backend performs most of the client's work and holds the tokens. Therefore, when analyzing a flow, one must identify the role and where the code runs, not just look at the device or software name.

## Two primary communication channels

OAuth/OIDC typically uses two complementary communication paths. Their names describe the message path and the sending/receiving components, not simply whether HTTP is used.

### Front-channel: through the user agent

The front-channel is communication routed through the user agent. The client redirects the browser to the authorization endpoint; the authorization server displays login and consent UI; then the browser is redirected back to the client's redirect URI with the protocol response.

Some characteristics:

- The user can see the navigation process and interact with the authorization server's pages.
- The browser is the carrier of messages between pages. URLs, cookies, browsing history, extensions, JavaScript code, and browser settings can affect the data that appears or gets processed.
- The authorization code response usually returns to the client's callback via browser redirect. The code is sensitive data despite being short-lived and single-use.
- The front-channel is suitable for requesting login and consent because direct user interaction is needed. It should not be used to transport access tokens or refresh tokens in URLs.

### Back-channel: direct communication between components

The back-channel is direct communication between the client, authorization server, and resource server over their network connections, without needing the browser as a navigation intermediary. Common examples are the backend sending the authorization code to the token endpoint to exchange for tokens; the backend calling an API with an access token; or the resource server checking a token via an introspection endpoint.

Some characteristics:

- The user typically does not see these requests in the browser UI.
- For web apps with a backend, connections usually go from the client server to the token endpoint or API over HTTPS.
- Parties can authenticate the client at the token endpoint if the client is a confidential client and the protocol/provider requires it.
- The back-channel is not automatically secure just because it is server-side. TLS, server identity, network access permissions, client credentials, and token storage must still be verified.

In an SPA, requests to the token endpoint can be sent via `fetch` or XHR from code running in the browser. This is not a front-channel navigation like a redirect, but the token response is still returned to the browser environment and is accessible by the application's JavaScript code. Thus, an SPA is a public client and cannot keep a client secret secure. One must distinguish the communication type from the trust level of the execution environment.

## Tracing the path of the Authorization Code Flow

Authorization Code Flow with PKCE clearly illustrates how the two channels cooperate. The diagram below depicts a web application with a backend; for an SPA, the code exchange step is performed from the browser and has different security constraints.

```mermaid
sequenceDiagram
    actor U as User
    participant B as User agent / Browser
    participant C as Client backend
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>B: Chooses to log in or connect account
    B->>C: Opens login entry point
    C->>C: Generates state, nonce, and PKCE verifier/challenge
    C-->>B: Redirects to authorization endpoint (front-channel)
    B->>AS: Authorize request with scope, state, challenge
    AS->>U: Displays login and consent
    U->>AS: Authenticates and decides on permissions
    AS-->>B: Redirects to callback with authorization code, state
    B->>C: Sends response to callback (front-channel)
    C->>C: Validates state
    C->>AS: Sends code and code_verifier to token endpoint (back-channel)
    AS->>C: Returns access token and ID token if OIDC
    C->>API: Calls API with access token (back-channel)
    API->>C: Returns authorized data
    C-->>B: Returns application page and session cookie
```

The stages and data passing through each channel:

1. **Initiate login.** The user chooses to log in or connect an account. The client generates a random `state` to bind the response to the started request; if using OIDC, the client also generates a `nonce`; with PKCE, the client generates a `code_verifier` and computes `code_challenge` (typically using `S256`). These values must be tied to the specific login transaction.
2. **Authorize request via browser.** The client navigates the user agent to the authorization endpoint with parameters such as `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and `code_challenge`. With OIDC, the request includes the `openid` scope and typically `nonce`. This is the front-channel.
3. **Authentication and consent.** The authorization server displays the provider's page. The user authenticates there and reviews requested permissions. Passwords, passkeys, or MFA factors are sent directly to the provider; the client does not receive the password.
4. **Return authorization code via callback.** After granting permission, the authorization server redirects the browser to the registered `redirect_uri` with `code` and `state`. The client checks that `state` matches the pending transaction. The callback must handle the response safely, avoiding logging full URLs or sensitive parameters.
5. **Exchange code at token endpoint.** For a web app with a backend, the client backend sends the code, `code_verifier`, and necessary details to the token endpoint over back-channel HTTPS. The authorization server validates the code, the client per its registered authentication method (if any), the redirect URI, and PKCE before issuing tokens.
6. **Call API.** The client sends the access token to the resource server using the mechanism required by the API, typically over HTTPS. The resource server verifies the token, audience, expiration, and permissions before returning data. This is back-channel when the backend executes the request.
7. **Create application session.** The backend can create its own session and send a session cookie to the browser. The session cookie represents the application's session; it is neither an access token nor an ID token.

```text
Front-channel:
  Client -- redirect authorize --> Browser --> Authorization Server
  Authorization Server -- redirect callback + code/state --> Browser --> Client

Back-channel (web model with backend):
  Client backend -- code + code_verifier --> Token endpoint
  Client backend -- access token --> Resource server / API
```

The authorization code is permitted to appear in the callback response by design of the Authorization Code Flow. Access tokens and refresh tokens should not be placed in URL query strings or fragments. PKCE reduces the risk of someone else stealing the code and exchanging it for tokens: the party exchanging the code must possess the `code_verifier` matching the challenge sent in the authorize step.

## What can the browser see?

In the code flow, the browser typically sees the redirect URL to the authorization endpoint and the callback URL containing the authorization code and state. The browser also stores cookies for the involved domains per cookie policy, and can render the content of the login or consent pages. With an SPA, JavaScript code in the browser can receive tokens from the token endpoint response. With a backend web app, the browser typically only receives the application's session cookie; tokens are kept server-side.

Different data items have different sensitivity levels:

| Data | Can it appear in the browser? | How to handle it |
|---|---|---|
| `state` | Yes, in the authorize request and callback response. | Use an unpredictable value, bind it to the session/transaction, and verify it exactly when the callback returns. |
| `nonce` | Yes, in the OIDC request; the corresponding value appears in the ID token. | Bind the ID token to the login request and check the value when validating the token. |
| Authorization code | Yes, in the callback of the Authorization Code Flow. | Short-lived, single-use code; use PKCE, exact redirect URIs, state verification, and avoid logging or exposing the code. |
| Access token | May exist in an SPA's JavaScript environment; generally does not need to appear in the browser if the backend holds tokens. | Treat as a bearer secret; restrict storage location, lifetime, and permissions; never place in URLs or logs. |
| ID token | Can be received by an SPA; a backend can receive and keep it server-side. | OIDC clients must verify the signature and required claims before using authentication information. Do not use the ID token to call APIs. |
| Refresh token | May be issued to certain clients per policy; if an SPA receives it, the risk upon JavaScript compromise rises sharply. | Protect tightly, use rotation/reuse detection if supported; issue only to appropriate clients and scenarios. |
| Session cookie | Yes, sent by the browser according to domain, path, and cookie policy. | For web sessions, consider `Secure`, `HttpOnly`, `SameSite`, reasonable lifetime, and CSRF defenses. |

The browser is not an unconditionally trusted secret store. Malicious extension code, XSS, shared devices, browsing history, proxy logs, or misconfigurations can expose data. In particular, if an access token is readable from JavaScript, XSS can steal the token and use it outside the application while the token remains valid.

## Differences between backend web, SPA, and mobile

| Application type | Role of user agent | Where code exchange and token storage happen | Key security boundaries |
|---|---|---|---|
| Web with backend | The browser redirects to the provider and returns to the backend's callback. | The backend exchanges the code and holds access/refresh tokens; the browser usually holds only a session cookie. | Protect the backend, callback, session cookies, CSRF, and server-side tokens. |
| SPA | The browser both renders the UI and runs client code. | JavaScript makes the token endpoint request; tokens are returned to the browser environment. | SPA is a public client; use PKCE, do not embed client secrets, mitigate XSS risk, and protect tokens. |
| Mobile | The app opens the system browser for user authentication and receives the callback back into the app. | The mobile app performs the code exchange with PKCE over HTTPS and stores tokens using OS protection capabilities. | Use the system browser, register secure redirect URIs, protect storage areas, and do not rely on a client secret embedded in the binary. |

A web app with a backend can use the Backend for Frontend (BFF) pattern: the browser interacts only with the BFF using a session cookie; the BFF performs OAuth operations and calls APIs server-side. This reduces exposing access tokens to browser JavaScript, though cookies still need protection, CSRF defenses, and access control on BFF endpoints.

Mobile apps should use the system browser or an external user agent recommended by the platform. Embedding the login page inside an app-controlled webview can make it difficult for users to verify they are logging into the genuine provider, while also weakening the boundary between the application and the authentication page.

## Protecting the front-channel

- **Register and match redirect URIs strictly.** The authorization server should only redirect to validly registered callback addresses. Never construct redirect URIs from untrusted input and do not allow open redirects on the callback domain.
- **Use `state` to bind transactions.** Generate an unpredictable value, store it per login session, and reject responses with mismatched state. This is an important measure against request forgery and response mix-ups.
- **Use PKCE with the Authorization Code Flow.** Generate a random verifier, use the `S256` challenge, and validate the verifier during code exchange. PKCE must be applied for public clients and is a useful safeguard for many client types.
- **Use `nonce` in OIDC.** Check the nonce in the ID token against the value attached to the initial request to detect replayed tokens or tokens attached to the wrong transaction.
- **Reduce leakage via URLs.** Do not put access tokens or refresh tokens in query strings or fragments. For callbacks with an authorization code, avoid logging full URLs; navigate away from the URL containing the code promptly after processing if appropriate; configure a strict `Referrer-Policy` and avoid loading unnecessary third-party resources on the callback page.
- **Use HTTPS and appropriate cookies.** Protect all endpoints and redirects with HTTPS. Session cookies should have `Secure`, `HttpOnly`, and `SameSite` suitable for redirect flows; test how cookie policies affect callbacks and login.
- **Defend against XSS and CSRF.** JavaScript code can read data exposed to it by the application; apply encoding, Content Security Policy, and script controls per the architecture. For cookie-based actions, implement corresponding CSRF defenses.

## Protecting the back-channel

- **Secure connections.** Use HTTPS with server certificate verification; manage DNS, proxies, network policies, and TLS configurations properly. Do not disable certificate verification to work around connection errors.
- **Authenticate the client according to its type.** Confidential clients can authenticate at the token endpoint using registered methods, such as a client secret or asymmetric key mechanisms. Public clients cannot keep static secrets; do not embed client secrets in SPAs or mobile apps.
- **Perform full validation during code exchange.** Send the exact `redirect_uri` when required, use codes once, and send the correct `code_verifier`. Do not retry indefinitely or ignore verification failures when the token endpoint rejects a request.
- **Validate tokens where they are used.** The resource server verifies signatures and trusted keys if the token is a JWT; checks `iss`, `aud`, `exp`, allowed algorithms, and permissions. For opaque tokens, use introspection or mechanisms provided by the authorization server. OIDC clients must also validate the ID token before using authentication claims.
- **Keep tokens out of logs and insecure stores.** Do not write authorization codes, access tokens, refresh tokens, or client secrets into logs, traces, URLs, error reports, or analytics data. Restrict access to token stores and encrypt stored data according to the threat model.
- **Limit permissions and lifetimes.** Request minimal scopes, restrict audiences, set appropriate token lifetimes, and apply refresh token rotation or sender-constrained tokens when supported by the system and justified.
- **Monitor and revoke.** Track grant, refresh, denial, and revocation events without logging secrets. When token compromise is detected, revoke appropriate grants/tokens, terminate related sessions, and investigate the scope of impact.

## Common back-channel communications

Beyond exchanging the authorization code, OAuth/OIDC systems have other direct communications:

| Communication | Caller and recipient | Purpose |
|---|---|---|
| Token endpoint | Client to authorization server | Exchange authorization code, refresh access token with refresh token, or execute an appropriate grant. |
| Resource API | Client to resource server | Access resources using an access token. |
| Token introspection | Resource server or authorized party to authorization server | Check status and details of an opaque token or token per system configuration. |
| Token revocation | Client to authorization server | Request revocation of a token according to provider capabilities and policies. |
| UserInfo endpoint | OIDC client to OpenID Provider | Retrieve claims about the user using an access token with appropriate permissions. |
| JWKS endpoint | Client or resource server fetching public keys from provider | Obtain keys used to verify token signatures; must trust the issuer and manage caching/key rotation properly. |

Some endpoints can be accessed by a browser in specific architectures, but in a backend web model, these communications are typically performed from the backend or a service. One must not assume every request to an endpoint is back-channel: examine which component actually sends the request and where the response is processed.

## Real-world example: logging in and calling a profile API

A web application with a backend allows users to log in using an OIDC provider and view their profile.

1. The user clicks "Log in". The browser opens the provider's authorization endpoint. The user enters credentials at the provider and approves required scopes.
2. The provider redirects the browser to the application's callback with an authorization code and state. The backend verifies state and processes the code.
3. The backend sends the code and PKCE verifier to the token endpoint over HTTPS. The provider returns an ID token and an access token. The backend validates the ID token, including signature, issuer, audience, expiration, and nonce per OIDC requirements.
4. The backend creates an application session and sends a session cookie with protective attributes to the browser. The browser does not need to receive the access token to display the profile page.
5. When the user opens the profile page, the browser sends the session cookie to the backend. The backend identifies the session, uses the access token to call the resource API on the back-channel, and returns the permitted data to the browser.

In this design, the session cookie is the means by which the browser proves its session to the application; the access token is the authorization credential the backend uses when calling the API; the ID token is the authentication proof that the backend verifies in OIDC. Each piece of data serves a different role and is handled at the appropriate boundary.

## Common misconceptions

**"The browser only redirects pages, so there is no security risk."** Incorrect. The browser can expose the authorization code in callback URLs, hold cookies, and run JavaScript. XSS, malicious extensions, URL logs, and shared devices can leak data.

**"The back-channel is always safe because requests run on servers."** Incorrect. Server connections can still be eavesdropped on, endpoints spoofed, leaked through logs, or accessed by over-privileged service accounts. TLS, recipient identity, credentials, and access controls must be verified.

**"An SPA can hide a client secret in minified code."** Incorrect. Users can download and analyze client-side browser code. An SPA is a public client and requires PKCE along with appropriate protections, not a client secret embedded in the bundle.

**"If the token endpoint is called over HTTPS, tokens can be stored anywhere."** Incorrect. HTTPS protects data in transit; tokens can still be exposed via XSS, storage, logs, error dumps, or server access permissions.

**"Session cookies and access tokens are the same type of credential."** Incorrect. Session cookies typically represent an application session; access tokens grant API access; ID tokens carry OIDC authentication info for the client. They should not be used interchangeably.

## Self-check

1. How does a user agent differ from a client? In an SPA, why can both roles reside in the browser yet still need to be distinguished?
2. How do the authorization request and authorization response travel through the front-channel?
3. In a backend web app, why is the authorization code exchange typically performed over the back-channel? How does PKCE protect this step?
4. What risks arise if an access token or refresh token is placed in a URL?
5. Why is HTTPS insufficient to protect tokens if the application has an XSS vulnerability or logs tokens?
6. Describe how the browser uses a session cookie while the backend uses an access token to call an API.

When reading an OAuth/OIDC diagram, mark each arrow as either navigation through the user agent or a direct connection between components. Then identify who can read the response, what sensitive data passes through that channel, and what the recipient needs to check. Tracing the flow this way helps pinpoint the exact boundaries to protect in web apps, SPAs, mobile apps, and services.
