# Redirect flows differ from server-to-server calls

In OAuth 2.0 and OpenID Connect (OIDC), a single workflow may use both **browser redirects** and **direct server-to-server calls**. These two communication paths serve different roles. Redirects bring the user to the Authorization Server to log in and grant permissions; server-to-server calls allow the application to exchange an authorization code for tokens or use a token to call an API.

Distinguishing the two channels accurately clarifies which component sends a request, which data passes through the browser, where secrets must be kept, and where responses must be verified. This is foundational when designing federated login, SSO, and API access for web apps, mobile apps, and services.

## 1. Two communication styles with different purposes

### Browser redirects (front-channel)

A redirect is how an application instructs the browser to navigate to another address. In OAuth/OIDC, an application typically redirects the user to the **authorization endpoint** of the Authorization Server (AS). The browser sends the request to the AS, displays login or consent pages, and is then redirected by the AS back to the registered `redirect_uri`.

This is commonly called the **front-channel** because messages pass through the user's user-agent, typically a system browser or platform-integrated browser. The browser participates in navigation and can see URLs, navigation states, and response data placed into URLs or page contents.

Redirects are suitable when user interaction is needed, for example:

- Sending the user to an IdP to log in with an organizational account.
- Displaying a multi-factor authentication prompt or requesting consent.
- Returning the user to the application after the AS finishes processing the request.

A redirect is **not** a direct API call from the application's backend to the AS's backend. The browser performs the HTTP navigation. The application receives the result at `redirect_uri` once the browser returns.

### Direct server-to-server calls (back-channel)

A server-to-server call is an HTTP(S) request sent directly by a server-side component to another system's endpoint. The user's browser does not participate in transmitting that request. In OAuth/OIDC, a classic example is the application's backend sending an authorization code to the **token endpoint** to exchange it for tokens.

The back-channel is typically used for machine-to-machine operations such as:

- Exchanging an authorization code for an ID token, access token, and possibly a refresh token.
- Sending a refresh token to the token endpoint to request a new access token.
- Calling an API with an access token from a backend or service.
- Sending introspection or revocation requests to the AS when supported by the system.
- A service authenticating directly with the AS to obtain an access token under the Client Credentials flow.

The back-channel allows server components to exchange data over protected connections and perform client authentication when needed. Confidential client secrets, such as a client secret or private key, must be kept on the server side or in an appropriate secret store.

## 2. Identifying front-channel vs. back-channel

| Criterion | Browser redirect (front-channel) | Server-to-server call (back-channel) |
|---|---|---|
| Request sender | Browser/user-agent navigating at the application's instruction | Backend, client, or service sending HTTP directly |
| Does the user interact? | Usually yes: login, MFA, consent | Usually no; automated processing between components |
| Common endpoints | Authorization endpoint, client's redirect URI | Token endpoint, introspection/revocation endpoint, API |
| Data typically traversing | Navigation URLs, query/form responses, and page contents | Direct HTTP requests/responses between servers or client and API |
| Ability to keep secrets | Data passing through the browser should not be treated as a long-term secret | Can use client authentication and store secrets in a server environment |
| Example | Browser opens IdP login page and returns to the app | Backend sends code and PKCE verifier to the token endpoint |

The two channels are not mutually exclusive. An OIDC Authorization Code flow typically combines both: front-channel for the user to authenticate and return to the application; back-channel for the client to exchange the code for tokens. This is the single most important point to remember when reading OAuth/OIDC flow diagrams.

## 3. Authorization Code: combining both channels in one workflow

With the Authorization Code Flow, the client does not receive tokens directly via the redirect URL. The AS returns a short-lived, single-use **authorization code** bound to the client and redirect URI. The client uses this code at the token endpoint to obtain tokens.

General OIDC workflow:

1. The client generates a random `state`, `nonce`, and a PKCE pair consisting of `code_verifier` and `code_challenge`.
2. The client instructs the browser to navigate to the authorization endpoint. The request includes `response_type=code`, `client_id`, `redirect_uri`, scope including `openid`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.
3. The browser sends the request to the AS. The AS authenticates the user, optionally performs MFA, checks policies, and processes consent.
4. When approved, the AS redirects the browser to `redirect_uri`, including the authorization code and original `state`. On error, the AS may return error details per the protocol.
5. The client receives the callback and compares `state` against the value stored for the transaction. If mismatched, the client must reject the response.
6. The client sends a direct HTTPS request to the token endpoint containing the authorization code, `redirect_uri`, `client_id`, and `code_verifier`. Confidential clients also authenticate using their registered method.
7. The AS checks the code, expiration, usage status, client, redirect URI, PKCE, and client authentication if applicable. If valid, the AS returns the ID token, access token, and possibly a refresh token.
8. The client validates the ID token per OIDC, creates an application session, and uses the access token for appropriate APIs.

```mermaid
sequenceDiagram
    participant U as Browser
    participant C as Application / Client
    participant AS as Authorization Server / IdP
    participant API as Resource Server
    C->>C: Generates state, nonce, and PKCE verifier/challenge
    C->>U: Instructs browser to navigate
    U->>AS: Authorization request (front-channel)
    AS->>U: Login / consent page
    U->>AS: User credentials and choices
    AS->>U: Redirects to redirect_uri with code and state
    U->>C: Callback (front-channel)
    C->>C: Checks state
    C->>AS: POST code + code_verifier to token endpoint (back-channel)
    AS->>C: ID token + access token (possibly refresh token)
    C->>C: Validates ID token and creates session
    C->>API: Sends access token when calling API
    API->>API: Validates token and access permissions
    API-->>C: API result
```

In the diagram, the segment from the browser to the authorization endpoint and back to the application is front-channel. The segment where the client sends the code to the token endpoint is back-channel. If the application's backend calls the API, that is also a direct call between server components. If an SPA calls the API using `fetch` from the browser, that is a browser-to-API request; it is still an HTTP request to the API, but not server-to-server.

## 4. Why only transfer the authorization code via redirect?

An authorization code is an intermediate artifact for the client to complete the transaction. It is not an access token and should not be used to call APIs. The AS binds the code to the client, redirect URI, and PKCE transaction; the code is single-use and short-lived.

If tokens were placed directly into redirect URLs, tokens could appear in browser history, proxy logs, traffic analytics systems, screenshots, or `Referer` headers in some situations. Third parties could capture the token and use a bearer token if no additional binding measures exist. Authorization Code Flow reduces passing tokens through the front-channel: the browser carries only the code, while tokens are returned via the token endpoint.

This does not mean the authorization code can be arbitrarily exposed. The code remains sensitive data for a short window. Applications must avoid logging codes, never forward callback URLs to third parties, and handle callbacks carefully. PKCE ensures that an attacker who only intercepts the code without the verifier cannot exchange the code for tokens.

## 5. PKCE, state, and nonce protect different parts

Three values often appear together in the Authorization Code Flow yet cannot substitute for one another:

| Value | Purpose | Where checked |
|---|---|---|
| `state` | Binds the redirect response to the initiated login request; helps prevent CSRF and login CSRF | Client checks at callback |
| `nonce` | Binds the ID token to the initial OIDC authentication request | Client checks the `nonce` claim in the ID token if sent |
| `code_verifier` / `code_challenge` | Proves the party exchanging the code holds the random secret generated at the start of the transaction | AS checks verifier against the challenge received in the authorization request |

The client generates a sufficiently strong random `code_verifier` and computes the challenge using `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

The client sends the challenge via the front-channel in the authorization request, then retains the verifier to send to the token endpoint. The AS only succeeds the code exchange when the verifier matches the challenge attached to the code. Never send the verifier in redirect URLs or store it where other parties can arbitrarily read it.

PKCE must be used for public clients such as SPAs and mobile apps because these clients cannot hold a long-term client secret. Server-side confidential clients should also use PKCE. PKCE does not replace confidential client authentication, `state` verification, ID token validation, or protecting tokens once received.

## 6. Server-to-server calls in other OAuth flows

### Code exchange and token refresh

In a web app with a backend, the backend typically sends the code to the token endpoint. When the access token expires, the backend can send a refresh token to the token endpoint to request a new access token. Both operations are back-channel; the user does not need to open the login page every time if the refresh token and policy permit it.

A refresh token is a high-value credential. The backend must store it securely, limit permissions and lifetime, avoid logging it, and support rotation and reuse detection of old tokens when provided by the AS. If a refresh token expires, is revoked, or becomes invalid, the application must ask the user to re-authenticate following an appropriate workflow.

### Client Credentials for machine-to-machine

When a service needs to call an API using its own identity, the Client Credentials flow is usually appropriate. The service sends a request directly to the token endpoint, authenticates the client using a method supported by the AS, and requests necessary scopes. The AS issues an access token; the service sends the token to the API.

```mermaid
sequenceDiagram
    participant S as Calling service
    participant AS as Authorization Server
    participant API as Resource Server
    S->>AS: Token request + client authentication
    AS->>AS: Checks client and scope policy
    AS-->>S: Access token
    S->>API: API request + Bearer access token
    API->>API: Validates token and permissions
    API-->>S: Result
```

This flow requires no browser, redirect URI, user login page, or interactive consent. It does not produce an ID token because the goal is authorizing the client/service, not authenticating a logged-in user. Therefore, never use Client Credentials to simulate user login or to prove that a specific person consented.

Client secrets, private keys, or certificates used to authenticate services must be kept in a secret management store, restricted to authorized people and processes, rotated when necessary, and never packaged inside source code or user-distributed applications.

### Calling APIs after user login

After obtaining an access token, the application can call the resource server. If the backend calls the API, that is server-to-server. If an SPA sends a request from the browser to the API, that is browser-to-API. In both cases, the API must verify the access token and permissions; never assume a request is valid simply because the user logged in at the IdP.

For delegation on behalf of a user, the access token must carry the subject context and permissions issued by the AS per the system's model. A Client Credentials token only represents the client/service identity; it does not carry the permissions of a user interacting in the UI.

## 7. Differences by application architecture

### Web app with backend

A web app with a backend typically acts as a confidential client. The browser redirects to the IdP and returns to the app's callback; the backend handles the callback, verifies `state`, sends the code along with the PKCE verifier to the token endpoint, and validates the ID token. The backend can hold tokens server-side, create a local session, and send a protected session cookie back to the browser.

When API data is needed, the backend can use the access token to call the API via the back-channel. This prevents browser JavaScript from directly accessing tokens. Session cookies still require secure configuration, and the application must still defend against CSRF, XSS, and session risks.

### Single-page application (SPA)

An SPA is a public client because application code is downloaded into the browser and users can inspect it. The SPA uses Authorization Code + PKCE; do not embed a client secret into JavaScript code. Authorization requests still go through browser redirects. The SPA receives the code at the redirect URI and exchanges the code at the token endpoint per AS configuration.

In an architecture where the SPA calls APIs directly, API requests are sent from the browser. Therefore, CORS must be configured for the exact allowed origins, methods, and headers, while protecting tokens from XSS. CORS only governs how the browser permits JavaScript to read cross-origin responses; CORS does not validate tokens, replace permission checks, or serve as a protection mechanism for server-to-server calls.

Another option is Backend for Frontend (BFF): the browser uses a session cookie to call the BFF, while the BFF holds tokens and calls APIs server-side. BFF reduces exposing tokens inside the JavaScript environment, though cookies, CSRF, XSS, and access controls still need proper design.

### Mobile application

A mobile application typically opens the system browser for the user to authenticate at the IdP. Afterward, the IdP redirects back to the app via a registered redirect URI, such as a verified universal link or app link. The app uses Authorization Code + PKCE to exchange the code at the token endpoint.

Mobile apps are public clients; never embed a client secret in the installation package because users can extract it. Tokens and refresh tokens should be saved in secure storage provided by the platform. Redirect URIs must be strictly configured and the app needs to verify `state`, PKCE, and the ID token before establishing a user session.

### Background service

Background services typically have no user or interactive browser. If a service accesses APIs with its own identity, Client Credentials enables full back-channel exchange. If a service needs to act on behalf of a user, the architecture must use an appropriate delegated authorization mechanism to preserve the user context and granted permissions; never substitute broad machine-to-machine credentials.

## 8. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| A redirect is the backend calling the AS | A redirect is the browser navigating to the AS or back to the client; a backend call is a direct HTTP request between server components |
| An authorization code is an access token | A code is merely a short-lived, single-use intermediate artifact to exchange for tokens |
| The token endpoint is called via redirect | The client sends a direct HTTP request to the token endpoint; the browser does not need to navigate to this endpoint in a backend model |
| Every step of Authorization Code Flow is server-to-server | The authorization and callback steps go through the browser; the code exchange step is back-channel |
| Client Credentials is user login | Client Credentials grants permissions to the client/service itself and produces no ID token |
| An SPA calling an API is server-to-server | If JavaScript sends the request, it is browser-to-API; a BFF is the server component calling APIs on behalf of the SPA |
| CORS protects tokens or APIs | CORS is a browser policy for cross-origin requests/responses; the API must still verify tokens and permissions |
| PKCE replaces client authentication | PKCE binds the code to the transaction; confidential clients must still authenticate per AS configuration |
| Having an access token means all operations are allowed | The API must check issuer, audience, expiration, scope, and permissions on the specific resource |

## 9. Security requirements per channel

### When using browser redirects

- Use HTTPS exclusively for the authorization endpoint and callback in production environments.
- Register exact `redirect_uri` values; avoid broad wildcards or endpoints capable of forwarding to arbitrary domains.
- Generate and check `state` per transaction; reject callbacks not tied to a pending request.
- Use PKCE with `S256`, even when the client is capable of authenticating at the token endpoint.
- Use `nonce` in OIDC requests and verify the corresponding claim in the ID token.
- Accept an authorization code only once; clearly handle errors, timeouts, and concurrent login transactions.
- Never place access tokens, refresh tokens, or client secrets in redirect URLs.
- Limit third-party scripts on callback pages; avoid logging queries containing codes into logs, analytics, or monitoring tools.
- After processing the callback, redirect the user to a clean URL if appropriate and apply a restrictive referrer policy.

### When using server-to-server calls

- Use TLS and verify target server certificates; never disable certificate verification to bypass connection errors.
- Authenticate the client using its registered method; prefer strong mechanisms such as private-key JWT or mTLS when supported by the AS and needed by the architecture.
- Store secrets and private keys in a secret management system; restrict access, rotate, and audit usage.
- Request only minimal scopes and verify the access token's audience for the intended API.
- Never log authorization codes, access tokens, refresh tokens, client secrets, or verifiers.
- Set timeouts, handle retries carefully, and never blindly retry unsafe operations.
- Validate tokens per the AS contract: signature or introspection, issuer, audience, expiration, token type, and permissions.

### When receiving callbacks and creating sessions

An OIDC client must validate the ID token per OIDC rules, including signature, issuer, audience, expiration, and nonce when sent. For apps using multiple issuers, callbacks and tokens must be bound to the exact issuer selected in the transaction. After login, the app creates a new session ID, protects cookies, and enforces session lifetimes. Application logout, IdP logout, and token revocation are distinct actions; design the scope of each action clearly.

## 10. Consolidated example: employee logging into an internal portal

An employee opens an internal portal in a browser. The portal wants to use the organization's IdP to authenticate the user and then retrieve data from an HR API.

1. The portal creates an OIDC transaction with `state`, `nonce`, and PKCE, then instructs the browser to redirect to the IdP.
2. The employee logs in at the IdP and completes MFA if required. This is front-channel interaction.
3. The IdP redirects the browser to the portal's callback with an authorization code and `state`.
4. The portal backend verifies `state`, then sends the code and verifier to the token endpoint over HTTPS. This is a back-channel call.
5. The backend receives tokens, validates the ID token, and creates an application session. The refresh token, if issued, is kept in appropriate storage.
6. When the employee opens the profile page, the backend uses the access token to call the HR API. The API validates the token, scope, and the employee's permission to view the profile.
7. When the access token expires, the backend can use the refresh token to request a new token. When the employee logs out, the portal deletes the local session and performs logout/revocation according to policy.

If the portal were a backendless SPA, the SPA's browser would receive the code and make the token request under public client configuration with PKCE; when calling APIs directly, requests originate from the browser. If the portal uses a BFF, the browser holds a session with the BFF while the BFF handles code exchange and API calls server-side. Both architectures can use OIDC, though where tokens are stored and which component sends back-channel requests differ.

## 11. Choosing the communication flow

- Need user login or permission consent: use an authorization request via the browser with appropriate OIDC/OAuth.
- Need to complete the Authorization Code Flow: receive the code via callback, verify the transaction, and send the code to the token endpoint via a direct HTTP request.
- Need to refresh tokens: call the token endpoint with the refresh token per AS policy and capabilities.
- Service needs to call an API using the service's own identity: consider Client Credentials and minimal scopes.
- Browser calling an API directly: handle CORS, protect tokens on the client, and have the API verify tokens and permissions.
- Backend calling an API on behalf of the app: keep tokens server-side and strictly control permissions, storage, logs, and token lifecycles.

When reading an OAuth/OIDC diagram, trace **who sends each HTTP request**. If the browser navigates the user to the AS or back to the app, that is front-channel. If a backend or service sends a request directly to the token endpoint or API, that is back-channel. With this perspective, you can pinpoint where to place the PKCE verifier, client authentication, token storage, callback checks, and access control.

## 12. Recommended standards references

- **OAuth 2.0 – RFC 6749:** describes the authorization endpoint, token endpoint, Authorization Code, and Client Credentials.
- **Proof Key for Code Exchange – RFC 7636:** describes PKCE and how to bind an authorization code to the client.
- **OpenID Connect Core 1.0:** describes Authorization Code Flow, ID tokens, and validation steps.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** security recommendations for modern OAuth flows and deployments.
- **OAuth 2.0 for Native Apps – RFC 8252:** guidance for implementing OAuth in native apps, including system browsers and PKCE.

Endpoints, client authentication methods, token types, and session management may vary across providers. Align on the contract between client, AS, and resource server, then verify the actual deployment configuration against standards and the documentation of the system in use.
