# Receiving Callbacks with a Code or Error

In the Authorization Code Flow, after the user completes or declines an authorization request, the authorization server redirects the browser or user-agent back to the client's registered **redirect URI**. The response typically contains `code` on success or `error` if the request failed. This is the authorization flow callback; the client must determine which transaction the response belongs to, which authorization server sent it, and whether it is valid before using the authorization code or displaying an outcome.

The callback is a critical boundary because parameters travel through the user's browser or device application. An authorization code can leak if the URL, logs, or callback page are left unprotected. The client must bind the response to the initial request using `state`, verify the issuer when supported, validate response structure, and exchange the code only once at the token endpoint. For public clients, PKCE binds the code to the `code_verifier` generated prior to redirecting. These principles apply to web applications, SPAs, mobile, and desktop apps; they are independent of any framework or programming language.

## 1. Where Does the Callback Fit in the Authorization Code Flow?

Before sending the user to the authorization endpoint, the client registers or configures a specific redirect URI. The authorization server must send responses only to valid URIs registered for that client. After authenticating the user and processing consent, the authorization server redirects the user-agent back to that URI.

If the user and policy approve, a successful response typically contains:

- `code`: a short-lived, single-use authorization code to exchange for tokens.
- `state`: the value previously sent by the client to correlate the response with a pending transaction.
- `iss`: the authorization server's issuer identifier if the server supports OAuth Authorization Server Issuer Identification (RFC 9207).

If the request is denied or fails, the response typically contains `error` instead of `code`, optionally accompanied by `state`, `iss`, `error_description`, or `error_uri`.

Example of a successful response using query response mode:

```http
GET /oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

Example of an error response:

```http
GET /oauth/callback?error=access_denied&state=af0ifjsldkj&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

These are illustrative examples. Actual hostnames, callback paths, codes, and state values must come from real configuration/transactions. The client must not guess the issuer or accept a redirect URI merely because the path looks familiar.

An authorization code is neither an access token nor an ID token. It is a temporary code for the client to exchange for tokens at the token endpoint. Never send the code to a resource server, never treat it as proof of sign-in, and never display it to the user.

## 2. Preparing the Transaction Before Redirecting

The client must generate and persist transaction state before redirecting the user-agent to the authorization server. Storing beforehand allows the callback to be matched against the initiated request, even when multiple browser tabs are open or the user starts multiple sign-ins.

A transaction typically stores the following data:

| Data | Purpose | How to Manage |
|---|---|---|
| `state` | Links the callback to the client-initiated request and prevents response forgery. | Generate randomly, ensure unpredictability, bind to session/transaction, and use once. |
| `code_verifier` | Proves the client exchanging the code possesses the previously generated secret. | Generate randomly per PKCE, store securely, never send in the authorization request or callback. |
| `code_challenge` | Value derived from the verifier, sent to the authorization server. | Use `S256`; do not choose `plain` when `S256` is available. |
| `nonce` | Binds the ID token to the OIDC authentication request. | Generate and store when using OIDC; check the claim in the ID token after exchanging the code. |
| Expected issuer | Identifies which authorization server the client sent the user to. | Obtain from trusted configuration, never from an unverified callback parameter. |
| Redirect URI and client ID | Binds the transaction to the initial client registration. | Store the exact value sent and reuse it when exchanging the code. |
| Creation time and transaction status | Detects expired or already-processed transactions. | Enforce a short TTL and transition to consumed state atomically. |

`state`, `code_verifier`, and `nonce` serve distinct purposes. `state` correlates the callback; PKCE protects the authorization code exchange; `nonce` binds the OIDC ID token to the authentication request. Never substitute a single value for all mechanisms.

Conceptual PKCE generation example:

```text
code_verifier  = RANDOM_HIGH_ENTROPY_STRING
code_challenge = BASE64URL(SHA256(code_verifier))
code_challenge_method = S256
```

The client sends `code_challenge` and `code_challenge_method=S256` in the authorization request, while keeping `code_verifier` in a secure location to use during code exchange. For web backends, transactions are typically stored server-side and bound to the browser session. For SPAs or native apps, transaction data must be stored appropriately for the runtime environment and bound to the exact initiation attempt.

Never store a single global `state` shared across all tabs. Each transaction needs its own state so concurrent sign-ins do not overwrite each other. When the callback arrives, the client locates the matching transaction, checks expiration, and marks the transaction used to prevent replay.

## 3. Parsing a Successful Response Containing an Authorization Code

With the default response mode of the Authorization Code Flow, the authorization server redirects the user-agent back to the redirect URI via HTTP GET with parameters in the query string. Clients may also use supported response modes such as `form_post`, where the response arrives via HTTP POST with form data. The callback must handle the exact response mode requested and supported by the authorization server; do not assume every response always arrives in the query string.

Illustrative authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Upon receiving a successful callback, the client must follow this sequence:

1. Verify the exact registered callback route and response mode; check the HTTP method and payload format.
2. Parse parameters strictly; reject missing mandatory parameters, empty values, or ambiguous duplicate parameters.
3. Look up the pending transaction by `state`; if the client sent state and the callback lacks it or mismatches, reject the response.
4. Check that the transaction is unexpired, unused, and bound to the initiating session/browser or app.
5. Verify the response's issuer if the authorization server supports `iss`; the value must match the expected issuer stored for the transaction.
6. Only after these checks pass, accept `code` for token exchange. Do not use the code if the response does not belong to a pending transaction.
7. Exchange the code at the token endpoint with the matching redirect URI, `code_verifier`, and appropriate client authentication method.

In a successful response, `code` is untrusted input until validated via the code exchange step. The client must not embed the code in other URLs, forward it to third-party apps, or write it to logs. Authorization codes are typically short-lived and single-use; the token endpoint must reject expired, already-used, wrong-client, wrong-redirect-URI, or PKCE-mismatched codes.

### Checking the Issuer to Prevent Authorization Server Mix-Up

If a client works with multiple authorization servers, a response from one server could be confused with a transaction from another. This is the authorization server mix-up risk. Clients can use the `iss` response parameter per RFC 9207 and compare it against the issuer stored in the transaction. If a provider does not support this mechanism, use appropriate mitigations such as distinct redirect URIs per issuer and explicit routing configuration. Never pick a token endpoint solely based on an unverified `iss`.

## 4. Parsing an Error Response

If the authorization request fails, the authorization server returns an `error` parameter instead of `code`. The client must never attempt to exchange a code when the response contains only an error. If the client sent `state`, error responses must also be correlated with that transaction before handling or displaying status.

Common error values:

| Error Code | Common Meaning | Client Handling |
|---|---|---|
| `access_denied` | User or policy denied the request. | End the transaction, show a concise notice, and do not automatically repeat the request. |
| `login_required` | OP requires login but no suitable session exists. | Can re-initiate interactive login per the application flow. |
| `interaction_required` | User interaction is needed to complete the request. | Guide the user into an interactive flow; avoid infinite background loops. |
| `consent_required` | Additional consent is required. | Request consent per policy and explain the needed permissions. |
| `invalid_request` | Request is missing, malformed, or invalid. | Log an internal error code, inspect configuration, and do not try exchanging a code. |
| `unauthorized_client` | Client is not permitted to use the requested response type or grant. | Check client registration and enabled grants/response types. |
| `unsupported_response_type` | Authorization server does not support the response type. | Fix flow configuration to match supported capabilities. |
| `invalid_scope` | Requested scope is invalid or disallowed. | Adjust to least-privilege scopes and grant policies. |
| `server_error` | Authorization server encountered a processing error. | Display a generic message; allow controlled retry if appropriate. |
| `temporarily_unavailable` | Service is temporarily unavailable. | Apply bounded retry or instruct the user to try again later. |

Extended error codes from OIDC or providers may appear. Clients should handle known codes and have a fallback branch for unrecognized errors. `error_description` and `error_uri` are data sent by the authorization server through the callback; do not treat descriptions as safe HTML, render them verbatim without escaping, or automatically open arbitrary URLs from `error_uri`.

Illustrative error response:

```http
GET /oauth/callback?error=access_denied&error_description=User%20denied%20the%20request&state=RANDOM_STATE&iss=https%3A%2F%2Fid.example.com HTTP/1.1
Host: app.example.com
```

The client verifies `state` and issuer just as with a success response, closes the pending transaction, clears the verifier/nonce, and displays an appropriate message. Do not create a login session, do not call the token endpoint, and do not treat `error_description` as authoritative internal diagnostics.

If a response contains both `code` and `error`, multiple `state` values, or violates protocol structure, the client should reject the response and record a security event. Never arbitrarily pick one of the values to proceed.

## 5. Exchanging the Authorization Code at the Token Endpoint

After a successful callback passes all checks, the client sends a request to the token endpoint. The request must use the exact redirect URI used in the authorization request and send the `code_verifier` matching the initial `code_challenge`.

Illustrative code exchange request:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
client_id=orders-web&
code_verifier=ORIGINAL_CODE_VERIFIER
```

This is an example for a public client; a confidential client must also authenticate at the token endpoint using its registered method, such as a protected client secret, `private_key_jwt`, or mutual TLS. Public clients must not embed a client secret in browser code or installation packages. The token request must be sent over TLS, and bodies containing codes or verifiers must never be logged.

The authorization server validates the code, client, redirect URI, expiration, usage status, and PKCE. If all conditions hold, the server issues tokens. With OIDC, the response may contain `id_token`; the client must verify the ID token per OIDC before creating a session. Receiving HTTP 200 does not replace the token verification step.

Never exchange a code multiple times. If the client times out after sending the token request and does not know whether the server consumed the code, it should not endlessly retry the same code. Depending on the error and ability to determine state, the client can check internal state or restart the Authorization Code Flow. Authorization codes are single-use; retrying may return `invalid_grant` if the server processed the first attempt.

## 6. Handling Callbacks by Application Type

### Website with Backend

The backend is typically a confidential client and receives the callback on the server. The backend looks up the transaction by `state` bound to the browser session, verifies the issuer, exchanges the code server-side, and stores access/refresh tokens in a secure store. The browser receives only an application session cookie with protective attributes. This avoids exposing OAuth tokens to browser-side JavaScript.

The callback route should perform minimal work and avoid loading analytics or third-party resources before stripping sensitive data from the URL. After reading the callback, the application can redirect internally to a controlled clean URL so the code and state do not linger in the address bar.

### SPA Running Directly in the Browser

An SPA is a public client and uses the Authorization Code Flow with PKCE. Callback JavaScript must verify state and issuer against the pending transaction before sending the code to the token endpoint. If the SPA exchanges the code directly, received tokens must be protected against XSS; do not store tokens or verifiers where untrusted code can read them. A BFF architecture can keep tokens server-side and leave the browser with only a session cookie.

With query-string callbacks, the code can appear in browser history, server logs, proxies, or analytics. The SPA should process the callback early, strip sensitive parameters from history once required transaction data is captured, avoid loading third-party scripts on the callback page, and set an appropriate `Referrer-Policy`.

### Mobile and Desktop

Native applications typically open the authorization request in the system browser or an external user-agent, then receive the callback via a registered redirect URI. Claimed HTTPS redirects/app links whose ownership is verified by the platform should be preferred; private-use URI schemes can also be used per native app guidelines, accounting for the risk of another app registering the same scheme. PKCE protects the code if another application intercepts the redirect.

The app must verify state and issuer, bind the callback to the exact pending transaction, and exchange the code with the verifier. Do not use an app-controlled embedded webview to collect user credentials. Do not embed a client secret in the installation package. If callbacks arrive via a custom URI scheme, check exact scheme/host/path and ignore deep links not belonging to a pending OAuth transaction.

## 7. Security Risks in Callbacks and Defenses

- **CSRF or login CSRF:** an attacker causes the browser to process a response not belonging to an initiated request. Generate random `state` per transaction, bind to the session, and validate strictly; use PKCE per OAuth security recommendations.
- **Authorization code interception:** the code is intercepted in redirects or by another app. Use PKCE `S256`, exact redirect URIs, and appropriate user-agents for native apps.
- **Authorization server mix-up:** client confuses issuers and sends the code to the wrong token endpoint. Validate `iss` per RFC 9207 when supported or use separate redirect URIs per issuer.
- **Open redirect:** callback or app forwards the user to an attacker-controlled URL. Never use arbitrary URLs from the query string; redirect only to allowed internal destinations.
- **Redirect URI mismatch:** authorization code is bound to another URI or sent to an unexpected endpoint. Register specific URIs, enforce strict matching, and pass the exact URI when exchanging the code.
- **Callback replay:** the same callback is resubmitted or a transaction is processed multiple times. Use single-use state, short TTL, and atomic transaction status updates before code exchange.
- **Code leakage via URLs and logs:** code appears in history, referrer, proxies, analytics, or logs. Avoid logging codes/states/verifiers/tokens; process callbacks early, clean URLs, and avoid third-party resources.
- **Ambiguous parameter handling:** duplicate parameters, double encoding, or wrong callback HTTP methods can cause proxies and apps to parse differently. Reject invalid inputs, decode strictly once, and apply consistent parsing rules.
- **Trusting error descriptions:** error text may contain unsafe payloads or leak info. Drive control flow from error codes; display sanitized messages.

## 8. Conceptual Callback Handling Logic

The following pseudocode illustrates the validation order, independent of any specific language or framework:

```text
handle_callback(request):
    response = parse_expected_response_mode(request)
    reject_if_malformed_or_duplicate_parameters(response)

    transaction = find_pending_transaction(response.state)
    if transaction is missing or expired or already_used:
        reject_callback()

    if response.iss is present and response.iss != transaction.expected_issuer:
        reject_callback()

    if response.state != transaction.state:
        reject_callback()

    mark_transaction_used_atomically(transaction)

    if response.error is present:
        clear_verifier_and_nonce(transaction)
        handle_known_error_safely(response.error)
        return

    if response.code is missing or response.code is empty:
        reject_callback()

    tokens = exchange_code(
        code = response.code,
        redirect_uri = transaction.redirect_uri,
        code_verifier = transaction.code_verifier
    )

    if transaction.uses_oidc:
        verify_id_token(tokens.id_token, transaction)

    create_application_session()
    clear_transaction_secrets(transaction)
```

The order above provides a conceptual skeleton; real implementations must ensure looking up and consuming the transaction has no race condition. If issuer validation is mandatory per client configuration, missing `iss` must also be rejected. If OIDC is not used, ID token verification does not apply. If the response is an error, the client terminates the transaction and does not call the token endpoint.

## 9. Safe Callback Checklist

Before deploying callbacks to production, verify:

1. Redirect URIs are strictly registered and the callback accepts only the configured response mode.
2. The client generates distinct `state` per transaction and stores it with the expected issuer, redirect URI, client ID, verifier, nonce, and expiration.
3. The callback validates state, issuer when supported, HTTP method, format, duplicate parameters, and whether the transaction was already used.
4. Responses with `error` are handled separately without exchanging a code; error descriptions are never trusted or rendered raw.
5. Success responses carry a valid code; the code is exchanged only once at the token endpoint with the exact redirect URI and `code_verifier`.
6. Confidential clients authenticate at the token endpoint per their registered method; public clients contain no client secret.
7. Web apps prevent codes from appearing in logs, referrers, or third-party resources; native apps use external user-agents and secure redirect URIs.
8. For OIDC, ID tokens are fully verified before creating sessions; `nonce` must match the pending transaction.
9. Completed or failed transactions purge sensitive data and cannot be replayed.
10. Tests cover missing/mismatched state, wrong issuer, expired/used codes, PKCE mismatch, user denial, server errors, and replayed callbacks.

The callback is where the client receives outcomes from the authorization server—not a place where the client can trust arbitrary incoming parameters. Only after validating the transaction, issuer, and response, then exchanging the code with PKCE, should the application proceed to receive tokens and establish sessions within the proper OAuth 2.0/OIDC security boundaries.
