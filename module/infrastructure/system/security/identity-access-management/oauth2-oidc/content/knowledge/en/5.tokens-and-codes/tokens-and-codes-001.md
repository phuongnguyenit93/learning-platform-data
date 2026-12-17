# Authorization Code and Short-Lived, Single-Use Properties

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Tokens and Codes** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; explore authorization codes, PKCE, scopes, access tokens, and ID tokens; verify tokens, manage sessions, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The lesson does not depend on Java, Spring, or Spring Security.

In the Authorization Code flow, the authorization server does not send the access token directly through the browser redirect. Instead, the server returns a short-lived **authorization code**. The client receives the code and sends it to the token endpoint over a direct connection to exchange it for tokens. Splitting this into two steps reduces the exposure of tokens with resource-access value passing through the browser front-channel.

An authorization code is a temporary credential. It has a short lifetime, is issued to a specific client and redirect URI, can only be exchanged once, and in modern deployments must be protected with PKCE. If the code is leaked before the client exchanges it, another party may attempt to use it to obtain tokens. Therefore, "short-lived" and "single-use" reduce the attack window, but do not make the code harmless.

After this lesson, learners can:

- Explain the role of the authorization code in the Authorization Code grant and the differences between the code and access tokens, ID tokens, and refresh tokens.
- Describe the steps for issuing, delivering, exchanging, and consuming an authorization code.
- Explain why the code must be short-lived, single-use, and bound to the client and redirect URI.
- Describe how PKCE, `state`, `nonce`, HTTPS, and redirect validation protect different parts of the flow.
- Identify leakage, replay, and cross-transaction code exchange errors, and handle expired or already-used codes safely.

## What Is an Authorization Code?

An authorization code is a temporary code issued by the authorization server after processing an authorization request. With OIDC, the authorization server is typically also the OpenID Provider (OP). The code is delivered back to the client's redirect URI via the user agent, usually a browser. The client then calls the token endpoint to exchange the code for tokens.

The code is not an access token. It is not sent to an API to read data, nor is it an ID token used to confirm user identity. It is temporary proof allowing the client to complete the token exchange step if all transaction constraints are valid.

| Value | Purpose | Where Used |
|---|---|---|
| Authorization code | Completes token issuance after the user is processed at the authorization endpoint | Client sends to the token endpoint once |
| Access token | Represents resource access permissions under the contract between issuer and API | Verified by the resource server/API |
| ID token | Carries authentication results and identity claims in OIDC | Verified by the RP/client |
| Refresh token | Requests a new access token according to policy and granted permissions | Client sends to the token endpoint; not sent to business APIs |

An authorization code is typically an opaque string. The client does not need to—and should not—guess its internal structure, decode it, or interpret the code on its own. The meaning of the code is determined by the authorization server and the transaction data that the server stores or binds upon issuance.

## Why Is the Code Short-Lived and Single-Use?

The code must pass through the browser to return to the client. During that time, it may appear in callback URLs, navigation history, reverse proxy logs, observability tools, browser extensions, or device components. If the code were long-lived or reusable multiple times, leaking the code would create a much larger opportunity for another party to exchange it for tokens.

The authorization server therefore must enforce the following properties:

- **Short lifetime:** the code is valid for only a short period after issuance. OAuth 2.0 requires the code to expire shortly after issuance; RFC 6749 recommends a maximum lifetime of 10 minutes. Real-world systems often choose a shorter duration depending on needs and risk. There is no single fixed number applicable to every provider.
- **Single-use:** once the code has been successfully exchanged, the authorization server marks it as used. Any subsequent exchange attempt must be rejected.
- **Client binding:** the code is tied to the `client_id` of the client to which the server issued it. Another client cannot use that code as its own.
- **Redirect URI binding:** if a redirect URI was sent in the authorization request, the token request must use the matching value according to OAuth rules. The server checks for a match to prevent the code from being exchanged in a different callback context.
- **PKCE binding:** for clients using PKCE, the server stores the challenge during authorization and only exchanges the code if the verifier in the token request produces the matching challenge.

These constraints work together. A short lifetime limits the time an attacker can attempt to use the code; single-use limits replay; client and redirect URI binding limit the context; PKCE proves that the party exchanging the code holds the verifier for the initiated transaction.

## Flow for Issuing and Exchanging an Authorization Code

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Client / RP
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>C: Generate state, nonce, and PKCE verifier/challenge
    C->>U: Redirect to authorization endpoint
    U->>AS: Authorization request with response_type=code
    AS->>U: Authenticate user and process consent
    AS->>U: Redirect to redirect_uri with code and state
    U->>C: Deliver code and state to callback
    C->>C: Verify state, retrieve verifier for the exact transaction
    C->>AS: Token request: code + redirect_uri + verifier
    AS->>AS: Check expiration, status, client, redirect URI, and PKCE
    AS->>AS: Mark code as used
    AS->>C: Return access token and ID token if OIDC
    C->>C: Verify ID token if present
    C->>API: Send access token when calling API
    API->>API: Verify access token and permissions
```

The process can be divided into the following steps:

1. **Create the transaction on the client.** The client generates a random `state` to bind the callback to the pending request. With OIDC, the client also generates a `nonce`. If using PKCE, the client generates a random `code_verifier` and computes the `code_challenge` using the `S256` method. Values must be stored per transaction, rather than sharing a single variable across concurrent logins.
2. **Send the authorization request.** The client directs the user agent to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, and the required OIDC/PKCE parameters. `scope` includes `openid` if this is an OIDC request.
3. **Provider authenticates and handles consent.** The authorization server authenticates the user per policy, validates the client and request, and handles consent if needed. If approved, the server generates an authorization code tied to the transaction.
4. **Redirect back to the client.** The provider returns the browser to the registered redirect URI, including the code and state in the authorization response. The client checks `state` against the stored value before processing the code.
5. **Exchange the code at the token endpoint.** The client sends the code, the corresponding `redirect_uri`, and the `code_verifier` if using PKCE. A confidential client also authenticates using its registered method, such as a client secret or key/certificate-based method. A public client does not send a secret embedded in the application.
6. **Provider verifies and consumes the code.** The server checks that the code exists, has not expired, has not been used, belongs to the client, matches the redirect URI, and satisfies PKCE as well as client authentication requirements if applicable. If valid, the server consumes the code and returns tokens.
7. **Client processes the token response.** With OIDC, the RP verifies the ID token before using claims to establish identity and a session. When calling an API, the client sends the access token; the API independently verifies the token and permissions.

## Illustrative Authorization Request and Token Request

An authorization request may take the following form. Values inside curly braces are placeholders, not values for direct use:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20projects.read&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

After receiving the callback and verifying `state`, the client sends the code exchange request over a direct HTTPS connection to the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client-123&
code={authorization-code}&
redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
code_verifier={original-code-verifier}
```

This is an example for a public client under a provider configuration that requires `client_id` in the token request and does not require client authentication. For a confidential client, the request must also include the registered client authentication method. Exact required parameters depend on the client type, provider configuration, and applicable protocol version.

The authorization server verifies `code_verifier` by applying the transformation corresponding to the `code_challenge_method` received earlier. With `S256`:

\[
\text{code\_challenge} = \text{BASE64URL} (\text{SHA256}(\text{code\_verifier}))
\]

`code_verifier` must be a random value with sufficient entropy according to PKCE requirements; the client must not generate the verifier from predictable information such as user ID, timestamp, or a fixed string. `S256` is preferred. Do not use `plain` when `S256` can be used.

## Constraints of an Authorization Code

### Client Binding

The authorization server records which client initiated the request and issues the code to that client. When the token endpoint receives the code, the server must verify whether the code belongs to the `client_id` requesting the exchange. For confidential clients, client authentication also proves that the caller holds the registered credential. For public clients, the client ID is not a secret, so PKCE plays a key role in preventing a party that only obtained the code from exchanging it for tokens.

A code belonging to one client must not be used in another client's token request. Nor should codes be shared across different processes or applications. If an application has multiple environments or multiple redirect URIs, each transaction must be tied to the exact client and redirect URI used.

### Redirect URI Binding

The redirect URI specifies where the authorization response returns. The client must pre-register valid URIs; the authorization server must perform exact matching according to registration rules, not allowing an arbitrary URL simply because it shares the same domain or prefix.

If the client sent `redirect_uri` in the authorization request, when exchanging the code the client must resend the corresponding value, and the server verifies that it matches the URI bound to the code. The scheme, host, port, path, or query must not be arbitrarily altered between the two steps. A broad redirect URI or open redirect can cause the code to be sent to an attacker-controlled endpoint.

### PKCE Binding

PKCE binds the code to a temporary secret generated by the client for that exact transaction. The client only sends `code_challenge` in the authorization request; `code_verifier` is retained and sent in the token request. An attacker who only intercepts the authorization code without the verifier cannot exchange the code for tokens.

PKCE is especially important for public clients, where a shared client secret cannot be kept secure. For native applications, another app may attempt to intercept a custom URI scheme to receive the callback. PKCE ensures that an app receiving a valid callback still needs the verifier to exchange the code. It must be combined with secure redirect URIs—preferring HTTPS app-linking mechanisms such as Universal Links/App Links where supported by the platform—and using the system browser.

## `state`, `nonce`, and PKCE Do Not Replace One Another

These three mechanisms often appear together in the OIDC Authorization Code flow, but they protect different bindings:

| Mechanism | Where Created/Stored | At Which Step Checked | Primary Goal |
|---|---|---|---|
| `state` | Client creates and stores alongside the login transaction | Client compares when receiving the authorization response | Binds the callback to the initiated request; reduces CSRF risk and responses being attached to the wrong session. |
| `nonce` | RP creates and stores alongside the OIDC request | RP checks the `nonce` claim in the ID token | Binds the ID token to the authentication request and detects replayed tokens or swapped transactions. |
| PKCE | Client creates verifier, sends challenge; server stores challenge with code | Authorization server verifies verifier when exchanging code | Prevents a party that only obtained the code from exchanging it for tokens. |

The client needs to store values separately for each login attempt. If multiple windows or devices perform logins concurrently, a shared `state` or verifier can cause transactions to be swapped. When a callback does not match, the client must reject the transaction instead of skipping the check to "continue logging in."

## Risks and Defenses

| Risk | How It Happens | Defenses |
|---|---|---|
| Authorization code interception | The code is intercepted on redirect, via a custom URI scheme, logs, or observability tools before the client exchanges it. | HTTPS, exact redirect URI, PKCE `S256`, system browser for native apps, protecting callbacks and logs. |
| Code replay | An already-exchanged code is resent to request tokens again. | Authorization server consumes the code once, rejects subsequent uses, and applies anomaly monitoring. |
| Code injection or login CSRF | A code or response from another transaction is attached to the current user's session. | Random `state`, transaction binding, PKCE, and checking issuer/context when needed. |
| Redirect URI manipulation | An attacker exploits wildcards, open redirects, or uncontrolled callbacks to receive the code. | Specific URI registration, strict matching, eliminating open redirects, and not taking callbacks from untrusted input. |
| Code leakage via URL/logs | The code appears in browser history, access logs, analytics, referrer, or error reports. | Do not log queries containing codes, restrict third-party scripts on callbacks, use appropriate `Referrer-Policy`, clean URLs after processing if needed, and exchange the code immediately. |
| PKCE downgrade or weak verifier | The client uses `plain`, a predictable verifier, or the server does not bind the verifier to the code. | Use `S256`, a standards-compliant random verifier, enforce server challenge verification, and do not silently downgrade. |
| Confusing code with token | The client sends the code to an API or stores the code as a long-term access credential. | Only send the code to the token endpoint for the exact transaction; treat the code as sensitive temporary data. |

In addition to the measures above, the client must use TLS for endpoints, avoid putting codes into logs or telemetry, avoid loading unnecessary third-party scripts on the callback page, limit transaction storage lifetime, and clear transaction data after completion or failure. The provider must issue unpredictable codes, limit lifetimes, bind codes to client/redirect URI/PKCE, and handle reuse safely.

## When a Code Expires, Is Rejected, or a Response Is Lost

The token endpoint may reject a code for several reasons:

- The code does not exist, has expired, or has already been used.
- The code belongs to another client or the redirect URI does not match.
- The PKCE verifier does not match the initial challenge.
- A confidential client fails to authenticate via its registered method.
- The request is missing parameters, has the wrong grant type, or does not match the transaction state.

OAuth typically represents many code-exchange errors with a response such as `invalid_grant`; client authentication errors may be represented by `invalid_client`. The client should handle errors by type and avoid displaying sensitive response details to end users.

If a code has expired or been used, the client must not keep retrying indefinitely or build a new token request with the same code. The client needs to start a new authorization transaction to obtain a new code. A difficult edge case occurs when the client sends a token request, the server consumes the code and issues tokens, but the response is lost in transit. The client cannot assume the code is still unused; a retry may be rejected because the code was already consumed. The application needs to handle network errors with bounded retries and, when the outcome cannot be determined, safely re-initiate the login flow.

The authorization server should ensure that code consumption is atomic: two concurrent requests must not both succeed in exchanging the same code. When code reuse is detected, the server must reject subsequent uses; depending on protection policy, the server may revoke previously issued tokens from that same code or apply other mitigations.

## Protecting the Code by Application Type

| Application | Risk Point | Protection Approach |
|---|---|---|
| Web with backend | The code returns to the server callback; proxy and framework logs may record the query string. | The backend keeps transaction state/nonce/verifier server-side, exchanges the code via back-channel, does not log the code, and creates a secure application session after verifying the ID token. |
| SPA | The code passes through the browser URL and JavaScript can be observed by XSS or extensions. | Authorization Code + PKCE `S256`, per-transaction state/nonce, restrict third-party scripts, do not record codes/tokens in analytics; consider BFF. |
| Mobile/native | Custom URI schemes may be registered or intercepted by another app; the device may be compromised. | Use the system browser, PKCE, app-bound redirect URIs such as Universal Links/App Links when supported, and store the verifier securely for a short duration. |
| Desktop | Loopback callbacks or custom schemes may face competition from other processes; local logs may leak the code. | Use the system browser, PKCE, controlled loopback redirects with limited ports/pending transactions; do not store codes long-term. |
| Service-to-service | Usually has no user and does not need an authorization code. | Use an appropriate grant such as Client Credentials or workload identity. Do not fabricate an Authorization Code flow for workloads just to get a code. |

## Consolidated Example

A task management application allows users to log in via OIDC and read project lists via an API.

1. The application generates `state`, `nonce`, `code_verifier`, and `code_challenge` for a single login attempt.
2. The application redirects the browser to the OP with `response_type=code`, scope `openid profile projects.read`, the registered redirect URI, and the PKCE challenge.
3. The user logs in and approves permissions per policy. The OP redirects the browser back to the callback with the authorization code and `state`.
4. The application verifies `state`; if valid, it retrieves the verifier for that exact transaction and sends the code along with the redirect URI to the token endpoint over HTTPS.
5. The OP checks that the code has not expired, has not been used, belongs to the client, matches the redirect URI, and satisfies PKCE. The OP then consumes the code and returns an ID token and access token according to granted permissions.
6. The application verifies the ID token before establishing the session. When reading projects, the application sends the access token to the API; the API checks the token and scopes/permissions on the resource.

If an attacker only observes the code in the callback without the verifier, they cannot complete the code exchange in a compliant PKCE flow. If the code has already been successfully exchanged by the application, all subsequent exchange attempts must be rejected. If the code is leaked through logs, the application must still treat it as an incident and check for signs of abnormal usage instead of relying on its short lifetime to ignore it.

## Key Takeaways

- An authorization code is a temporary code for a client to exchange for tokens at the token endpoint; it is not an access token, ID token, or API-calling credential.
- The code is short-lived, single-use, and bound to both the client and redirect URI; PKCE adds binding to the exact transaction's verifier.
- An authorization code remains sensitive because it passes through browser redirects. HTTPS, exact redirect URIs, PKCE `S256`, `state`, and log/callback protection are all necessary.
- `state` binds the callback to the transaction; `nonce` binds the ID token to the OIDC request; PKCE protects the code exchange step. The three mechanisms do not replace one another.
- When a code expires, has been used, or fails binding checks, the client must start a new transaction instead of skipping checks or retrying indefinitely.
- The client only exchanges the code at the token endpoint. The RP verifies the ID token; the resource server verifies the access token and permissions before returning resources.
