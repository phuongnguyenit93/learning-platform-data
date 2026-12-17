# Complete Flow from Authorization Request to API Call

## Lesson Objectives

After this lesson, learners can trace the entire Authorization Code Flow from when the client constructs the authorization request, redirects the user to the authorization server, receives the authorization code, exchanges the code for tokens, and calls the resource API; distinguish the responsibilities of the client, user agent, authorization server, and resource server; explain the roles of `state`, PKCE, `nonce`, scope, access token, and ID token; and identify the verification and protection points at each step.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and covers authorization codes, PKCE, scope, access tokens and ID tokens, token verification, session management, consent, refresh, and revocation, as well as defensive measures for web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of any programming language or framework.

## What Does the Authorization Code Flow Solve?

The Authorization Code Flow is an OAuth 2.0 flow in which the client redirects the user to the authorization server to authenticate and decide whether to grant permissions. If the user approves, the authorization server returns an **authorization code** to the registered redirect URI. The client sends the code to the token endpoint to exchange it for an access token and may also receive a refresh token. If the request is OIDC, the client can also receive an ID token.

An authorization code is only a temporary code used to exchange for tokens. It is not an access token, is not used to call APIs, and does not itself carry directly usable permissions. Separating the step of receiving the code from the step of exchanging it for tokens enables the client to perform the token exchange over an appropriate channel and, when combined with PKCE, binds the code to the client that initiated the transaction.

The Authorization Code Flow is suitable for web applications with a backend, SPAs, and mobile applications. For public clients such as SPAs or mobile apps, PKCE must be used. For confidential clients with a backend, the client authenticates at the token endpoint using its registered method; PKCE remains a useful layer of protection and is recommended.

## Participating Roles

| Component | Responsibility in the Flow |
|---|---|
| Resource owner | The user who owns the resources and decides whether to grant permissions to the client. |
| User agent | Usually a browser; displays the login/consent page and handles redirects between the client and the authorization server. |
| Client | The application that wants to access resources on behalf of the user; constructs requests, handles callbacks, exchanges the code, and uses tokens. |
| Authorization server | Authenticates the user, validates the client and redirect URI, processes consent, and issues authorization codes and tokens. In OIDC, this is typically the OpenID Provider (OP). |
| Resource server | The API protecting resources; verifies the access token and permissions before processing requests. |

In a system, the authorization server and resource server may be operated by the same provider, yet they remain two distinct logical roles. The client may also run on a backend or in the user's browser/device; where it runs affects how credentials and tokens are protected.

## End-to-End Flow Diagram

The following diagram illustrates a web application with a backend. The backend manages the PKCE verifier and tokens; the browser only transports the authorize request and callback response.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser (User Agent)
    participant C as Client / Backend
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>B: Choose connect or sign in
    B->>C: Open flow entry point
    C->>C: Generate state, PKCE verifier/challenge, nonce if OIDC
    C-->>B: Redirect to authorization endpoint
    B->>AS: Authorization request
    AS->>U: Display login and consent
    U->>AS: Authenticate and approve permissions
    AS-->>B: Redirect callback with code and state
    B->>C: Send callback
    C->>C: Verify state and pending transaction
    C->>AS: POST code + code_verifier to token endpoint
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Access token, possibly refresh token and ID token
    C->>C: Verify ID token if using OIDC
    C->>API: Call API with access token
    API->>API: Verify token and check permissions
    API-->>C: Return permitted data
    C-->>B: Return application content / establish session
```

The flow can be divided into two legs:

- **Front-channel:** the browser is redirected to the authorization endpoint and returns to the callback with the authorization code, `state`, and possibly issuer identification information. This is the part involving user interaction.
- **Back-channel:** the client communicates directly with the token endpoint to exchange the code and calls the resource API using the access token. For an SPA, the token endpoint request is sent from the browser so the token response resides in the JavaScript environment; the SPA is still a public client.

## Step 1: Client Prepares the Transaction

Before redirecting the user, the client generates values bound to a single sign-in or authorization attempt:

- **`state`:** an unpredictable value that links the callback to the initial request. The client stores the state in the transaction state and matches it upon receiving the response. It helps prevent request forgery and callback mix-ups.
- **`code_verifier`:** a random string generated by the client for PKCE. The client retains the verifier throughout the transaction and does not send it in the authorization request.
- **`code_challenge`:** a value derived from the verifier, typically using the `S256` method. The client sends the challenge to the authorization server in the authorize step.
- **`nonce`:** a random value sent in an OIDC request to bind the ID token to the authentication request. The client stores it and checks the `nonce` claim in the ID token.

`state`, `code_verifier`, and `nonce` serve different purposes. You should not use a single value for all of them or skip checks under the assumption that PKCE already protects the entire transaction.

For PKCE `S256`, the calculation conceptually is:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

`code_verifier` must be randomly generated within the length limits and character set of the PKCE specification. Do not hardcode a static verifier, reuse it across transactions, or write the verifier to logs.

## Step 2: Sending the Authorization Request

The client redirects the user agent to the authorization endpoint of a trusted issuer. A typical authorization request:

```http
GET /authorize?response_type=code
    &client_id=calendar-web
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=STATE_VALUE
    &nonce=NONCE_VALUE
    &code_challenge=CHALLENGE_VALUE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

This is an OIDC example because it includes the `openid` scope and the `nonce` parameter. For OAuth 2.0 used solely for authorization, the client may omit `openid` and `nonce`. Key parameters:

| Parameter | Role |
|---|---|
| `response_type=code` | Requests an authorization code. |
| `client_id` | Registered client identifier; this is not a secret. |
| `redirect_uri` | Registered callback address to receive the response. |
| `scope` | Permissions the client wants to request; `openid` triggers an OIDC request. |
| `state` | Binds the response to the initiated transaction. |
| `code_challenge` and `code_challenge_method` | Binds the authorization code to the PKCE verifier. |
| `nonce` | Binds the ID token to the OIDC request. |

The authorization server validates `client_id`, `redirect_uri`, response type, scope, and applicable policies. The client must use the exact registered redirect URI according to the provider's rules; do not accept an arbitrary callback from a user-controlled parameter.

## Step 3: User Authentication and Consent Processing

The authorization server displays the provider's own login page. The user can authenticate with a password, passkey, MFA, or another method supported by the provider. Credentials are entered at the provider; the client does not receive the password for that account.

After authentication, the authorization server evaluates the permission request. A consent interface may inform the user which application is requesting which permissions, such as reading the calendar or viewing profile information. The user may approve or deny according to the provider's policies.

Requested scopes are not guaranteed to be granted. The provider may deny the request, grant fewer permissions, require additional consent, or apply administrative policies. The client must check the actual scopes granted in the token response and only invoke functionality covered by those permissions.

## Step 4: Authorization Server Returns the Authorization Code

If the user approves, the authorization server generates an authorization code and redirects the user agent back to the registered `redirect_uri`. A query-based response may look like this:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/oauth/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE
```

An authorization code typically has the following characteristics:

- Short-lived.
- Single-use; after a successful exchange, the code cannot be exchanged again.
- Bound to the client and redirect URI in the transaction.
- When PKCE is used, bound to the `code_challenge` and method sent during the authorize step.
- Not an API access token and must not be sent to the resource server.

The client must verify that `state` matches the pending transaction before processing the code. If the application supports multiple authorization servers, it must bind the response to the selected issuer; when the provider supports the `iss` parameter in the authorization response, the client must verify it as part of mix-up mitigation. Never exchange a code from one provider at another provider's token endpoint.

The callback should be handled carefully because the code may appear in the URL. Do not log the full query string, do not pass callback URLs containing the code to analytics tools, and restrict loading third-party resources on the callback page. After processing, the application can redirect to a clean URL to remove the code from the address bar and subsequent history.

If the user denies, the authorization server may return an error such as `access_denied` along with `state`. The client must also verify `state` in error responses and display an appropriate outcome; do not treat a denial response as a successful callback.

## Step 5: Exchanging the Authorization Code for Tokens

After verifying the callback, the client sends the code to the token endpoint over HTTPS. Illustrative request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=ORIGINAL_CODE_VERIFIER
```

If the client is a confidential client, it must also authenticate using its registered method, such as `client_secret_basic`, `private_key_jwt`, or mTLS. Client authentication must not be placed in the URL. A public client cannot hold a static client secret and must not send an embedded secret inside the application; it proves its right to exchange the code via PKCE.

The authorization server checks:

1. Does the code exist, is it unexpired, and has it not yet been used?
2. Was the code issued to the correct `client_id`?
3. Does `redirect_uri` in the token request match the URI used during authorization as required by the protocol?
4. Has the client authenticated using the registered method if it is a confidential client?
5. Does `code_verifier` produce the `code_challenge` bound to the code?
6. Are the grant, scopes, and token issuance policies still valid?

If all checks pass, the authorization server issues tokens. If any check fails, the server rejects the request; the client must not ignore errors or arbitrarily retry using the same code multiple times.

## Step 6: Receiving and Distinguishing Tokens

A token response may look like:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_VALUE",
  "scope": "openid profile calendar.read",
  "id_token": "ID_TOKEN_VALUE"
}
```

This is an illustrative response for an OIDC flow; providers do not necessarily issue a refresh token in every case. In OAuth 2.0 without an OIDC request, the response does not contain an ID token.

| Token | What Is It Used For? | Which Party Handles It? |
|---|---|---|
| Access token | Calls the resource API within the granted scopes and audience. | Client sends it to the API; resource server verifies it and checks permissions. |
| Refresh token | Requests a new access token when the access token expires or needs renewal. | Client sends it to the token endpoint; never sent to the resource API. |
| ID token | Proves the result of user authentication in OIDC and carries claims about the authentication session. | Client verifies the signature and claims before use. Do not use an ID token in place of an access token. |

An access token may be a JWT or an opaque token. The client should not assume it can inspect the contents of the access token. A refresh token must be kept confidential and may be reissued via rotation. An ID token is typically a JWT and must be verified for issuer, audience, expiration, signature, nonce, and other OIDC requirements.

## Step 7: Verifying the ID Token When Using OIDC

When the response includes an ID token, the client must verify it before creating a login session or using user claims. Fundamental checks include:

- **Signature:** verify using public keys fetched from the JWKS URI associated with the trusted issuer. Accept only algorithms configured for the provider.
- **`iss`:** must exactly match the configured issuer.
- **`aud`:** must include the `client_id` of the receiving client. If multiple audiences are present, check `azp` per OIDC rules when applicable.
- **`exp`:** token has not expired; verify related time claims per protocol requirements.
- **`nonce`:** if a nonce was sent in the authorization request, the value in the ID token must match the pending transaction.
- **Authentication context:** check `auth_time`, `acr`, or `amr` if the application has specific requirements regarding authentication recency or assurance level.

Decoding a JWT payload only reads the data; it does not prove a valid signature. Do not accept an ID token merely because it contains a `sub` or email claim. When using the UserInfo endpoint, the client must call it with an appropriate access token and confirm that `sub` in UserInfo matches `sub` in the verified ID token.

In pure OAuth 2.0, there is no ID token. A client must not interpret an access token as proof of user authentication unless the protocol or API contract explicitly defines that.

## Step 8: Calling the Resource API with the Access Token

Once it obtains an access token, the client sends the token to the resource server as specified by the API. For a bearer token, the common method is the `Authorization` header:

```http
GET /v1/calendar/events HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
```

An access token is sensitive information. Anyone possessing a bearer token can attempt to use it within its granted scope and lifetime. Therefore:

- Transmit tokens only over HTTPS.
- Do not place tokens in query strings, fragments, logs, analytics URLs, or error messages.
- Send tokens only to the intended resource server/audience; do not arbitrarily forward tokens to other APIs.
- Use the minimum scopes needed for the feature.
- Protect token storage according to the client type; for web apps with a backend, tokens can be kept server-side with only a session cookie sent to the browser.

The resource server must verify the access token before executing the request. If the token is a JWT, the API checks the signature, issuer, audience, expiration, and permissions according to policy. If the token is opaque, the API may call an introspection endpoint or use a verification mechanism provided by the authorization server. The API must check scopes/permissions for the specific operation; a token with a valid signature does not imply all actions are permitted.

If the token is valid and has the required permissions, the resource server returns the resource. If credentials are missing or invalid, the API may return `401 Unauthorized`; if the token is valid but lacks sufficient permissions, the API typically returns `403 Forbidden`. The client must distinguish these two cases and avoid refreshing indefinitely when the actual error is a missing scope or wrong audience.

## Step 9: Creating and Managing the Application Session

After verifying the OIDC result and/or obtaining appropriate access permissions, the application can establish a local session for continued user interaction. For web apps with a backend, the backend typically issues a session cookie with protective attributes such as `Secure`, `HttpOnly`, and an appropriate `SameSite` setting. The session cookie represents the application's session; it is not an access token, refresh token, or ID token.

The application must clearly define:

- How long the local session lasts and what the expiration/revocation conditions are.
- Whether local logout deletes tokens and terminates the application session.
- When to end the session at the OpenID Provider if RP-Initiated Logout or another logout mechanism is supported.
- Where refresh tokens are stored, and how renewal and rotation are handled.
- How the application terminates sessions and blocks new requests when the user revokes consent, a token is compromised, or an account is disabled.

A refresh token only allows requesting new access tokens under an existing grant. It does not automatically extend the login session at the provider and does not turn an old ID token into a new one. Systems must manage the lifecycles of sessions and tokens as related yet distinct states.

## Implementation Differences by Client Type

| Client Type | Where Callback Is Received and Code Exchanged | Where Tokens Are Held | Security Considerations |
|---|---|---|---|
| Web with backend | Browser returns to backend callback; backend exchanges code via back-channel. | Backend holds access/refresh tokens; browser usually holds only a session cookie. | Verify state, PKCE, redirect URI; protect cookies, prevent CSRF, and do not log tokens. |
| SPA | Browser receives callback; JavaScript sends token endpoint request. | Tokens are returned to the browser environment. | Is a public client; PKCE mandatory, no embedded client secret; mitigate XSS risks and avoid long-lived token storage. |
| Mobile | System browser returns to app via registered redirect URI; app exchanges code with PKCE. | App stores tokens in OS secure storage when possible. | Do not embed shared client secrets; avoid collecting passwords in app-controlled webviews; protect callbacks and tokens on the device. |
| Background service | If a user is involved, code flow can be performed via user agent and backend. If no user is involved, consider service grants such as Client Credentials. | Service infrastructure holds tokens and credentials in a secret store. | Do not use Authorization Code Flow for non-user tasks just because a callback can be constructed; choose the grant according to the trust model. |

## Common Errors and How to Handle Them

| Scenario | Possible Cause | Handling Approach |
|---|---|---|
| `invalid_request` at authorization endpoint | Missing parameter, malformed parameter, or invalid request. | Check the request against provider metadata and documentation; do not skip parameter validation. |
| `unauthorized_client` or `unsupported_response_type` | Client is not permitted to use this response type or flow. | Check client registration configuration and supported provider capabilities. |
| `access_denied` | User denied consent or provider policy blocked the request. | Display a clear result; do not automatically repeat the request to pressure the user into agreeing. |
| `invalid_grant` during code exchange | Code expired, already used, wrong client/redirect URI, or PKCE verifier mismatch. | Abort the current transaction and initiate a new flow; do not retry the old code indefinitely. |
| `invalid_client` at token endpoint | Incorrect client authentication method or credentials. | Check client configuration on the trusted side; do not log secrets. |
| API returns `401` | Access token expired, wrong issuer/audience, invalid, or revoked. | Inspect the API response; refresh only when the error can genuinely be resolved with a new token. |
| API returns `403` | Token is valid but lacks required scope/permission or is denied by policy. | Check granted permissions; request new authorization/consent if additional permissions are truly needed. |

Do not include sensitive data such as codes, access tokens, refresh tokens, client secrets, or full Authorization headers in error logs. Logs should contain a transaction ID, timestamp, and error category sufficient for investigation without exposing credentials.

## Cross-Cutting Protective Measures

- Use only verified issuers and endpoints; use HTTPS and validate certificates.
- Register exact redirect URIs; disallow open redirects and do not accept arbitrary callbacks.
- Use Authorization Code Flow with PKCE `S256`; validate `state` at the callback and `nonce` in the ID token when using OIDC.
- With multiple providers, bind the transaction to the selected issuer and check issuer info in the response if the mechanism is supported.
- Restrict scopes and audience to what is needed; check actual granted permissions before calling APIs.
- Verify the ID token at the OIDC client; verify the access token at the resource server. Do not interchange the two token types.
- Protect codes and tokens from URLs, logs, XSS, CSRF, shared devices, and insecure storage.
- Limit token lifetimes, protect refresh tokens, apply rotation/sender constraints where appropriate, and support revocation.
- Handle errors based on actual state; do not relax checks or retry indefinitely to bypass authentication errors.

## End-to-End Example: Calendar Reader Application

A web application with a backend wants to display events from a user's calendar account. The application registers with the provider and has a `client_id`, a registered redirect URI, and PKCE configured. When the user clicks "Connect calendar", the backend generates `state`, `code_verifier`, and `code_challenge`; because the application uses OIDC to sign in, the backend also generates `nonce` and sends the request with `scope=openid profile calendar.read`.

The browser opens the provider's page. The user authenticates and approves calendar read access. The provider redirects the browser back to the callback with an authorization code and state. The backend verifies state, sends the code along with the verifier to the token endpoint, and authenticates the client using its registered method if required. The provider verifies the code and PKCE, then returns an access token, potentially accompanied by an ID token and a refresh token.

The backend verifies the ID token to establish the user's identity. Then the backend sends the access token to the calendar API. The API verifies the token, checks the audience and the `calendar.read` permission, and returns the permitted events. The backend renders the data for the browser via the application session. If the access token expires, the backend uses the refresh token to obtain a new token under the grant; if the user disconnects, the backend stops calling the API, revokes tokens when supported by the provider, and deletes stored credentials.

Throughout the entire process, passwords are entered only at the provider; the authorization code is used only to exchange for tokens; the access token is used only for the API; the ID token is verified by the client to handle authentication; and the refresh token is sent only to the token endpoint. Each piece of data flows through the right component and is protected according to its role.

## Self-Check

1. Why does the Authorization Code Flow use an authorization code instead of returning the access token directly in the redirect?
2. What security problems do `state`, PKCE `code_verifier`, and OIDC `nonce` solve?
3. What information does the authorization server validate when the client exchanges a code at the token endpoint?
4. How do an access token, a refresh token, and an ID token differ in purpose and where they are used?
5. Why must the client verify the ID token while the resource server must verify the access token?
6. If an API returns `403` due to a missing scope, why does refreshing the access token not necessarily solve the issue?
7. Describe how the Authorization Code Flow differs across a web app with a backend, an SPA, and a mobile app.

When implementing the Authorization Code Flow, trace every message from the authorization request to the resource API, explicitly noting the sender, receiver, transport channel, and data carried. Verify the transaction at the callback, bind the code with PKCE, verify tokens where they are consumed, and allow APIs to execute only granted permissions. This is the foundation for deploying OAuth 2.0 and OIDC securely across diverse application types.
