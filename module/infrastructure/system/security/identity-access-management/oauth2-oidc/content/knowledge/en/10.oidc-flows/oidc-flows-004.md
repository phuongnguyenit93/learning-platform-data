# Response Type, Response Mode, and Selection by Client Model

In OpenID Connect (OIDC), `response_type` tells the Authorization Server what kind of result the client wants from the authorization endpoint, while `response_mode` tells it how to deliver the response parameters back to the redirect URI. These two parameters are related but solve different problems. Choosing the right response type determines the OIDC flow; choosing the right response mode determines how the callback receives the response. For new applications, the default choice should be the Authorization Code Flow (`response_type=code`) combined with PKCE, while the response mode is typically `query` or `form_post` depending on client capabilities and architecture.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Distinguishing Response Type and Response Mode

An authorization request may include parameters such as `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, PKCE challenge, `response_type`, and `response_mode`.

- **Response type** (`response_type`) specifies the protocol result type the client requests. It determines whether the client receives an authorization code, ID token, or access token at the authorization response stage.
- **Response mode** (`response_mode`) specifies how the parameters in the authorization response are delivered to the redirect URI, such as in the query string, URI fragment, or an HTTP form POST.

For example, two requests might both use `response_type=code` while choosing different response modes:

```text
response_type=code&response_mode=query
```

```text
response_type=code&response_mode=form_post
```

Both are still the Authorization Code Flow. The difference is that the callback receives `code` and `state` via the query string in the first case, or via the body of an HTTP POST in the second case. `response_mode` does not turn a code flow into an implicit flow, does not alter token audiences, and does not grant additional scopes.

## 2. Response Types in OIDC

OIDC Core describes three main flow groups: Authorization Code Flow, Implicit Flow, and Hybrid Flow. They are distinguished by the set of values in `response_type`.

| Flow Group | Common `response_type` | Data Received at Authorization Endpoint | Is Token Endpoint Used? |
|---|---|---|---|
| Authorization Code Flow | `code` | Authorization code | Yes. Client exchanges code to receive tokens, including the ID token in OIDC. |
| Implicit Flow | `id_token`; `id_token token` | ID token and possibly access token directly from the authorization endpoint | No code exchange is used for tokens returned directly in this flow. |
| Hybrid Flow | `code id_token`; `code token`; `code id_token token` | Authorization code and one or more tokens per the requested combination | Yes. Client exchanges code at the token endpoint and processes front-channel tokens per Hybrid Flow rules. |

Values in `response_type` form a space-separated list per specification rules. A client must only request a response type supported by the Authorization Server and allowed in the client registration. Do not infer support merely because a library can serialize the parameter string.

### Authorization Code Flow: `response_type=code`

This is the appropriate choice for most new applications. The authorization endpoint returns an authorization code via the redirect URI. The client exchanges the code at the token endpoint, sends `code_verifier` if using PKCE, and authenticates the client if it is a confidential client. The token response may contain an ID token, access token, and refresh token according to scopes, grants, and Authorization Server policy.

The primary advantage is that the access token does not need to pass through the browser's front channel. The code is short-lived, single-use, and bound to the client and redirect URI; PKCE binds the code exchange to the client that initiated the transaction. These properties reduce the risk of token exposure via URLs, browser history, or front-channel components.

### Implicit Flow: `response_type=id_token` or `id_token token`

In Implicit Flow, the ID token and optionally the access token are returned directly from the authorization endpoint through the browser. Tokens traverse the front channel, increasing the surface for leaks via history, extensions, scripts, logs, URLs, and callback handlers. This flow also makes it harder to apply token protections such as back-channel code exchange.

Implicit Flow is a legacy pattern and should not be used for new applications. RFC 9700 recommends against using the Implicit Grant in new OAuth deployments; browser applications and native apps should prefer Authorization Code with PKCE. If maintaining a legacy system, plan a migration rather than continuing to expand implicit flows.

### Hybrid Flow: `response_type` Combining Code and Token

Hybrid Flow returns an authorization code along with one or more tokens from the authorization endpoint. The client may receive an ID token or access token on the front channel, then exchange the code at the token endpoint for additional tokens. In response types that include an ID token or access token in the authorization response, OIDC specifies binding verification claims such as `c_hash` or `at_hash` in the respective cases.

Hybrid Flow may appear in legacy OIDC architectures or integrations with specific requirements, but it increases complexity: the client must handle front-channel tokens, verify binding hashes, check nonce, state, and the code exchange result. For new applications, select Hybrid Flow only when there is a clear protocol requirement and both Authorization Server and client are designed and tested for it. Do not choose it just to get the ID token slightly earlier.

## 3. Response Mode: How Are Parameters Delivered to the Callback?

Response mode determines how the Authorization Server encodes and sends response parameters. Common modes include:

| Response Mode | Delivery Mechanism | Characteristics |
|---|---|---|
| `query` | Parameters are placed in the query string of the redirect URI; the browser typically performs a GET. | Common fit for code flow; the code may appear in URLs and exposure must be handled. |
| `fragment` | Parameters are placed after `#` in the URI fragment. | Browsers do not send fragments in HTTP requests to the server; browser-side scripts can read the fragment. Often associated with legacy implicit/hybrid flows. |
| `form_post` | Authorization Server returns an HTML form and the browser POSTs parameters to the redirect URI. | Parameters are in the request body instead of the URL; callback must handle POST and SameSite cookie behavior must be considered. |

`query`, `fragment`, and `form_post` do not offer equal security across every architecture. Response mode only changes parameter transport; the client must still verify state, issuer, code, PKCE, and tokens. A supported response mode does not make a legacy response type safe.

### `query`

With `response_mode=query`, the Authorization Server redirects to the callback with parameters in the query string. Example:

```text
https://planner.example.test/oidc/callback?code=<authorization_code>&state=<state_value>
```

This is the common approach for Authorization Code Flow. Because URLs can be recorded in access logs, browser history, analytics systems, or sent in Referer headers in certain scenarios, the callback should process the code promptly, avoid loading third-party resources, and redirect to a clean internal URL once finished. The authorization code still needs a short lifetime, single use, and PKCE.

One should not conclude that `query` is inherently insecure. In code flow, the code is not an access token and is protected by the constraints of the authorization transaction. Risk arises when the code is leaked and protections such as PKCE, state, redirect URI validation, or callback handling are misconfigured.

### `fragment`

With `response_mode=fragment`, the response is placed after `#`, for example:

```text
https://planner.example.test/oidc/callback#id_token=<id_token>&state=<state_value>
```

Browsers do not send fragments in HTTP requests to the web server. Page-side JavaScript can read the fragment and process the token. This was used in browser applications with Implicit Flow, yet the token still resides in the browser environment and can be accessed by malicious scripts, extensions, or third-party code. Fragment is not a defense against XSS for tokens.

Do not pick fragment merely thinking it stays out of server access logs. If the response type returns tokens directly over the front channel, the tokens still sit in an environment accessible to many components. New applications should prefer code flow with PKCE.

### `form_post`

OAuth 2.0 Form Post Response Mode allows the Authorization Server to return an HTML page with a self-submitting form using HTTP POST to the redirect URI. Response parameters, such as `code` and `state`, are placed in the form body instead of the query string.

Example callback request received by the server:

```http
POST /oidc/callback HTTP/1.1
Host: planner.example.test
Content-Type: application/x-www-form-urlencoded

code=<authorization_code>&state=<state_value>
```

This mode can reduce the chance of the code appearing in URLs and certain URL logs, though it does not eliminate exposure risk. The code still passes through the browser and can appear in body logging, monitoring tools, or be mishandled at the callback. The backend must disable sensitive body logging, validate `state`, exchange the code over TLS, and protect the callback.

An important operational point is that the application's session cookie may not be sent on a cross-site POST depending on its `SameSite` attribute and browser behavior. If the callback relies on cookies to locate the pending transaction, design a proper correlation mechanism, such as storing state transactions independently and validating state safely. Never weaken cookie attributes arbitrarily just to make a callback work.

## 4. Default Response Mode and Support

If the client omits `response_mode`, the Authorization Server uses the default mode for the response type and applicable specification/profile. For standard code flow, `query` is the common default; flows returning tokens directly via the front channel typically default to `fragment`. However, do not rely on guesswork about a provider's defaults. Check the Authorization Server's documentation and configuration.

Clients should only send a `response_mode` supported by the Authorization Server. Some modes are extensions or specific profiles; `form_post` requires support from both the provider and the callback endpoint. If the provider does not support the requested mode, the request may be rejected or handled per specification rules. Never alter a callback handler on the fly to accept an unexpected response format.

## 5. Selection by Client Model

### Backend Web Application

A backend web application is typically a confidential client. The backend can protect client credentials, retain the PKCE verifier, and process the callback server-side. Common choices:

- `response_type=code`.
- PKCE with `S256`, even when the client is confidential.
- `response_mode=query` for a GET callback, or `form_post` if the provider supports it and the backend has a securely designed POST callback.
- Exchange the code at the token endpoint over HTTPS, verify the ID token, and then create a dedicated application session.

If using `form_post`, check cookie `SameSite` settings, CSRF protections, and transaction state storage. Do not switch to form_post just to avoid URL logs if the infrastructure logs entire request bodies.

### Single Page Application (SPA)

An SPA running in the browser is a public client and cannot hold a static client secret. The appropriate choice is Authorization Code Flow with PKCE. The callback usually uses `query`; the SPA must process the callback early, strip the code parameter from the URL, and protect tokens against XSS. Consider the Backend-for-Frontend (BFF) pattern so the backend holds tokens and the browser only holds a session cookie.

Do not use Implicit Flow just because an SPA has no backend. Authorization Code + PKCE is designed to support public clients and is the modern choice for browser applications.

### Native Mobile or Desktop Application

Native apps typically open the system browser for authentication and then receive the callback via a claimed HTTPS URI, private-use URI scheme, or loopback IP redirect per RFC 8252. Common choices:

- `response_type=code`.
- PKCE is mandatory in modern security practice.
- Typically uses `response_mode=query` with an appropriate redirect URI.
- Use another response mode only when the OS, libraries, and Authorization Server all support it and the callback can handle it safely.

Never embed a client secret in a native app. Do not use fragment/implicit to avoid code exchange; PKCE and Authorization Code Flow are better suited for public clients.

### Machine-to-Machine Services

Service-to-service communication has no interactive user and typically does not use an authorization endpoint, redirect URI, or response mode. Services can use Client Credentials or workload identity to obtain access tokens at the token endpoint. If a service must act on behalf of a user, use an appropriate delegated flow rather than simulating a user callback.

## 6. Quick Decision Table

| Model | Recommended Response Type | Common Response Mode | Notes |
|---|---|---|---|
| Web backend | `code` | `query` or `form_post` | Confidential client; authenticates client at token endpoint and uses PKCE. |
| SPA | `code` | `query` | Public client; PKCE, XSS/token protection, or consider BFF. |
| Mobile/desktop native | `code` | `query` | Public client; system browser, PKCE, and redirect URI per RFC 8252. |
| Service-to-service | Do not use interactive OIDC response types | Do not use response mode | Typically uses Client Credentials/workload identity. |
| Legacy OIDC system to maintain | Implicit/Hybrid only when truly needed | Per existing profile | Plan migration to code + PKCE; do not expand legacy flows. |

This is general architectural guidance. A provider may restrict response types, response modes, or client types. Always check metadata, client registration, and Authorization Server documentation; do not enable extra response types just to make configurations more permissive.

## 7. Authorization Request Examples

### Authorization Code Flow with Query Mode

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20profile&state=<random_state>&nonce=<random_nonce>&code_challenge=<pkce_challenge>&code_challenge_method=S256&response_mode=query HTTP/1.1
Host: login.example.test
```

The Authorization Server will redirect the browser back to the callback with `code` and `state` in the query string if the request is valid.

### Authorization Code Flow with form_post Mode

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20profile&state=<random_state>&nonce=<random_nonce>&code_challenge=<pkce_challenge>&code_challenge_method=S256&response_mode=form_post HTTP/1.1
Host: login.example.test
```

If the provider supports `form_post`, the browser will submit the response to the callback via HTTP POST. The client still needs to verify state and exchange the code with the verifier at the token endpoint.

Values in the examples are placeholders. Applications must generate random state, nonce, and PKCE verifiers per transaction, encode parameters properly, and use vetted protocol libraries.

## 8. Security Checks Independent of Response Mode

Whether using query, fragment, or form_post, the client must enforce core checks:

1. **Redirect URI:** The Authorization Server matches against registered URIs; the client only uses configured and controlled callbacks.
2. **State:** Generate an unpredictable value, store it per transaction, and reject callbacks if state is missing/wrong per policy.
3. **PKCE:** Generate a fresh verifier per transaction, use `S256`, and send the verifier during code exchange.
4. **Issuer:** Bind the response to the expected Authorization Server; use issuer identification or dedicated redirect URIs when mix-up protection is needed.
5. **OIDC Nonce:** When the request includes a nonce, verify the nonce in the corresponding ID token.
6. **Authorization code:** Exchange only once, do not log it, and do not expose it to analytics or third-party resources.
7. **Token validation:** Verify the ID token at the OIDC client and the access token at the Resource Server for the right audience, issuer, expiration, and permissions.
8. **Callback hardening:** Avoid open redirectors, remove sensitive parameters from the URL after processing, and disable caching of sensitive content.
9. **Transport:** Use HTTPS and verify endpoint certificates/hostnames.
10. **Error handling:** Verify state even when the callback returns `error`; never create an application session if OIDC authentication has not completed.

## 9. Common Implementation Mistakes

- **Confusing `response_type` with `response_mode`:** response type selects the flow/result data; response mode selects how parameters are sent to the callback.
- **Using implicit for SPAs thinking SPAs cannot exchange codes:** SPAs can use Authorization Code + PKCE without needing a client secret.
- **Choosing fragment to "hide" tokens from the server:** fragment is not sent in HTTP requests, yet scripts and browser components can still read it.
- **Choosing form_post and skipping CSRF/state checks:** form_post only changes transport; the client must still verify the transaction.
- **Assuming form_post cannot leak the code:** request bodies can still be logged or captured at proxies and monitoring tools.
- **Failing to check SameSite on POST callbacks:** session cookies may not be sent in cross-site POSTs, causing pending transaction lookup to fail or leading to unsafe workarounds.
- **Enabling all response types for compatibility:** expands the attack surface and preserves unnecessary flows.
- **Using Hybrid Flow without verifying `c_hash`/`at_hash`:** tokens/codes received on the front channel are not fully bound and verified.
- **Thinking response mode replaces PKCE or state:** these mechanisms address different risks and must be applied for their respective purposes.

## 10. Test Matrix

| Test Case | Expected Result |
|---|---|
| Code + query, valid state | Callback receives code/state; client verifies state then exchanges code with PKCE. |
| Code + form_post, supported by provider | Callback receives POST; state is verified and code is exchanged safely. |
| Requesting unsupported response mode | Authorization Server rejects per protocol; client handles error cleanly. |
| Callback query gets logged | Logs do not retain raw authorization code or state. |
| Callback form_post body gets logged | Logging pipeline strips code, state, and sensitive data. |
| State mismatch in any mode | Client rejects callback and does not exchange code. |
| Wrong PKCE verifier | Token endpoint rejects code exchange. |
| Invalid ID token in implicit/hybrid | Client rejects per OIDC validation rules; no session created. |
| Hybrid response with invalid hash claim | Client rejects response per OIDC Core. |
| SPA using code + PKCE | No client secret needed; tokens protected per browser threat model. |
| Non-interactive service-to-service | Does not create redirect authorization requests; uses appropriate machine-to-machine grant. |

## 11. Key Takeaways

`response_type` selects the authorization result type and determines the OIDC flow; `response_mode` selects how response parameters are delivered back to the redirect URI. Authorization Code Flow uses `response_type=code` and is the right choice for new applications, combined with PKCE. Implicit Flow returns tokens directly over the front channel and should not be used for new deployments; Hybrid Flow should only be maintained when specifically required and with full verification of binding tokens/hashes. `query`, `fragment`, and `form_post` are different transport mechanisms and do not replace state, PKCE, issuer validation, or token validation. Backend web apps, SPAs, and native apps should generally use code flow with PKCE; service-to-service flows do not need interactive response types or response modes. The final choice must align with the client type, Authorization Server capabilities, callback handling, and system security policy.

## Reference Standards

- OpenID Connect Core 1.0 — Authentication Request, Authorization Code Flow, Implicit Flow, and Hybrid Flow.
- OAuth 2.0 Multiple Response Type Encoding Practices — representing multiple values in `response_type` and response modes.
- OAuth 2.0 Form Post Response Mode — the `form_post` mechanism.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8252 — *OAuth 2.0 for Native Apps*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
