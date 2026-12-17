# Query, Fragment, and form_post by Response Mode

In OAuth 2.0 and OpenID Connect (OIDC), the Authorization Server returns the result of an authorization request to the client's registered `redirect_uri`. The result may contain an authorization code, error details, `state`, and other parameters depending on the flow. **Response mode** determines how those response parameters are delivered to the client: in the query string, in the URL fragment, or in the body of an HTTP POST.

The three common response modes are:

- **`query`:** response parameters are placed in the query part of the callback URL. The browser sends this URL to the callback via HTTP GET.
- **`fragment`:** response parameters are placed after the `#` character. The browser does not send the fragment in HTTP requests to the server; the browser-side application or deep-link receiving app must read it.
- **`form_post`:** the Authorization Server returns an HTML form that auto-submits via HTTP POST to the callback; parameters reside in the form body as `application/x-www-form-urlencoded`.

Response mode affects how the client receives the response and where the data may appear. It does not change the purpose of OAuth 2.0/OIDC, does not automatically grant additional scopes, and does not replace PKCE, `state`, `nonce`, or token validation. When designing login flows, choose a response mode suitable for the client type while controlling where the authorization code and authentication parameters might be exposed.

## 1. Distinguishing response_type and response_mode

The two parameters often appear together but answer two different questions:

| Parameter | Question | Example |
|---|---|---|
| `response_type` | What kind of authorization result does the client want to receive? | `code`, `token`, `id_token`, or protocol-supported combinations. |
| `response_mode` | How are the result parameters delivered back to the callback? | `query`, `fragment`, `form_post`. |

For the Authorization Code Flow, the client typically sends `response_type=code`. The Authorization Server returns an authorization code to the callback. The client then exchanges the code at the token endpoint to receive an access token and, when using OIDC, may receive an ID token. Response mode only dictates how the code and related parameters return to the callback.

Example:

```text
response_type=code&response_mode=query
```

or:

```text
response_type=code&response_mode=form_post
```

Both requests above use the Authorization Code Flow; the difference is whether the response is sent via query string or HTTP POST. Response mode is not a grant type, nor does it determine whether a client is permitted to use a given grant.

In OIDC, the default response mode depends on `response_type` and OIDC rules. With `response_type=code`, the common return mechanism is `query`. Legacy implicit or hybrid flows used `fragment` to return tokens or partial results through the user agent. The client should check provider capabilities published in metadata, such as `response_modes_supported`, rather than assuming every OP supports every mode.

## 2. Query Response Mode

With `response_mode=query`, the Authorization Server redirects the browser to the callback via HTTP GET and places response parameters in the query string. An Authorization Code response may look like:

```http
GET /oidc/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj HTTP/1.1
Host: app.example.net
```

The client reads `code` and `state` from the query string, verifies state, and then sends the code along with `code_verifier` to the token endpoint. If the Authorization Server returns an error, the callback may receive parameters such as `error`, `error_description`, `error_uri`, and `state` instead of a code.

### Advantages and Limitations

- Fits web backend GET callbacks and is widely supported.
- Easy to handle with standard routers or web frameworks.
- Because parameters reside in the URL, they can appear in browser history, web server access logs, reverse proxies, analytics systems, error reports, or the `Referer` header when the callback page loads external resources.
- TLS protects data in transit, but it does not automatically prevent URLs from being stored at TLS-terminating systems or inside the browser.

An authorization code is sensitive information even though it is short-lived and single-use. If the code leaks, an attacker can attempt to exchange it at the token endpoint. PKCE significantly reduces this risk because the party exchanging the code must possess the transaction-bound verifier. Still, the client must keep the code out of logs and avoid forwarding callback URLs to third parties.

### Controls When Using Query

1. Use HTTPS and an exact registered redirect URI.
2. Validate `state` before processing a code or error; state must be bound to the proper session and transaction.
3. Use Authorization Code with PKCE S256; do not rely solely on the code being unpredictable or short-lived.
4. Do not record callback query strings in application logs, proxy logs, analytics, or traces if they contain code/state.
5. After reading and processing parameters, strip sensitive queries from the address bar via appropriate history navigation; do this only after storing necessary data.
6. Return a minimal callback page that loads no third-party scripts, images, or content before sanitizing the URL; set a strict `Referrer-Policy`, typically `no-referrer`, for the callback.

Removing the URL from the address bar cannot erase records already created earlier at proxies, servers, or the browser. Therefore, leakage must be prevented from the outset at every logging tier.

## 3. Fragment Response Mode

With `response_mode=fragment`, response parameters follow the `#` mark in the URL. Example:

```text
https://app.example.net/oidc/callback#code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

The browser does not send the fragment portion in an HTTP request to the server. The server receives a request to `/oidc/callback` without receiving the `code` or `state` located after `#`. The application running in the user agent or a native app receiving a deep link must read the fragment client-side.

### Fragments Are Not Sent to the Server, But Are Not Absolutely Secret

Not appearing in server access logs the way query strings do is a useful difference. However, fragments can still be read by JavaScript running on the page, browser extensions, analytics scripts, malware on the device, or components with access to observe the URL. XSS on the callback page can read the fragment and steal the authorization code or tokens if the response contains them.

In legacy implicit flows, access tokens were typically returned directly in the fragment. This places bearer tokens in the front channel and increases the risk of theft by scripts or components in the browser. OAuth 2.0 Security Best Current Practice recommends avoiding the implicit grant and styles that return access tokens directly in the authorization response. For new applications, prefer Authorization Code Flow with PKCE; tokens are retrieved via the token endpoint rather than placed directly in the URL.

Fragments also have architectural limitations: a backend callback cannot read fragment data because the browser does not transmit it. If the application needs the callback handled completely at the backend, `query` or `form_post` is usually more suitable. If using fragment for a code in a browser-based client, the client must have a mechanism to receive the response and keep the verifier/state secure.

### Controls When Using Fragment

- Use only when the response mode is supported by the OP and the client architecture can safely process fragments.
- Do not use fragment to receive access tokens directly in new applications; prefer Authorization Code + PKCE.
- Create a minimal callback page, avoid third-party scripts, and enforce strict XSS defenses.
- Read state and match it against the pending transaction before processing the code.
- Clean the fragment from the URL after processing; do not send the full URL to analytics or error reporting systems.
- Do not assume fragments cannot leak merely because they do not travel in HTTP requests.

## 4. Form_post Response Mode

With `response_mode=form_post`, the Authorization Server returns an HTML page containing a form. The browser automatically submits the form via HTTP POST to the client's callback. Response parameters reside in the request body as `application/x-www-form-urlencoded`, for example:

```http
POST /oidc/callback HTTP/1.1
Host: app.example.net
Content-Type: application/x-www-form-urlencoded

code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

For OIDC, the form post response mode is described in the OpenID Connect Form Post Response Mode specification. The client must register and deploy a callback capable of receiving POST; a GET-only endpoint will fail to process this response.

### Advantages and Limitations

- Code and state do not appear in the callback URL's query string, reducing exposure in browser history or URL access logs.
- The backend can receive parameters directly in the body without requiring JavaScript to read fragments.
- Request bodies may still be logged by reverse proxies, WAFs, middleware, APM, or application logs if body logging is enabled.
- The callback must accept properly formatted POST requests and safely parse the form body.
- Cookies with `SameSite=Lax` are typically not sent in cross-site POST navigations. If the application depends on a session cookie to look up the state transaction, appropriate transaction correlation and deliberate cookie configuration are required.

### Controls When Using form_post

1. The callback accepts only POST for this response mode and validates the expected `Content-Type`.
2. Limit body size, field count, and parameter lengths; reject malformed data.
3. Do not log the callback body in logs, traces, or monitoring tools because the body contains the authorization code and state.
4. Validate state against the initiated transaction. If the session cookie is not sent due to SameSite, use a server-side transaction store or another secure correlation mechanism; do not skip state validation.
5. Use PKCE and redirect URI validation; form_post does not replace these measures.
6. Treat the POST callback as a dedicated protocol endpoint; do not disable CSRF protection application-wide just so the callback can receive POSTs. Apply narrow exceptions only when necessary and rely on state/PKCE validation and protocol bindings.

Form_post reduces URL leakage, but does not inherently prevent CSRF, verify tokens, or protect codes if the body is logged or the callback is compromised.

## 5. Comparing the Three Response Modes

| Criterion | `query` | `fragment` | `form_post` |
|---|---|---|---|
| Delivery method | HTTP GET, parameters in URL query. | Fragment after `#`, not sent in HTTP request. | HTTP POST, parameters in form body. |
| Backend receives parameters directly? | Yes. | No. | Yes, via POST body. |
| Can appear in browser history? | Yes. | Yes. | Not in callback URL, though browser may retain page/navigation state per its behavior. |
| Can appear in URL access logs? | Yes, if queries are logged. | Not via request URL since fragment is not sent. | Not in URL, though body can be logged. |
| Primary risk | URL leakage via logs, history, Referer, and telemetry. | JavaScript/XSS or on-device components reading the fragment. | Request body logging, POST handling, and cookie/state binding. |
| Suitable callbacks | Backend web, GET callback; SPAs that handle query routes. | Browser-based clients or deep-link handlers capable of reading fragments. | Backend web with a POST endpoint and proper correlation management. |
| When to consider | Common, simple choice for code flow. | Only when clearly needed and supported; avoid front-channel tokens. | When avoiding response parameters in URLs and callback can process POSTs. |

No mode eliminates all risks. `query` is convenient but requires URL controls; `fragment` avoids sending parameters to the server but places them in the user agent environment; `form_post` avoids URLs but requires protecting request bodies and handling cookie/state correctly.

## 6. Choosing a Response Mode by response_type and Architecture

For new applications, the recommended foundation is Authorization Code Flow with PKCE. In this flow, the response mode typically carries only the authorization code and state back to the callback; access tokens are fetched afterward via the token endpoint.

| Scenario | Typically Suitable Choice | Rationale |
|---|---|---|
| Backend web app | `query` or `form_post` | Backend can accept GET or POST; choose form_post if avoiding URL parameters and body/cookie controls are in place. |
| SPA using Authorization Code + PKCE | Usually `query` per OP support; other modes if clearly supported by client and provider. | SPA can read callback route and exchange code; must sanitize URL, prevent XSS, and protect verifier/state. |
| Mobile app | Usually callback URI/claimed HTTPS link with Authorization Code + PKCE; query or platform/provider-supported mode. | OS routes callback to app; must protect deep links and verifier. |
| Desktop app | Authorization Code + PKCE, loopback callback or registered URI; query is usually easy to handle. | Client must verify callback matches session and transaction. |
| Service-to-service without user | Do not use redirect response modes. | Client Credentials or workload identity has no browser-based authorization response. |

Do not choose `fragment` just to avoid access logs if the client cannot safely receive fragments. Similarly, do not choose `form_post` assuming POST is inherently secret: bodies can be logged, and SameSite cookies can interfere with associating callbacks to sessions. Select a mode supported by both the OP and the callback client, then evaluate everywhere parameters pass through and may be stored.

## 7. Safe Callback Handling Across All Response Modes

Whether using query, fragment, or form_post, the client must treat the callback as a trust boundary. Fundamental steps:

1. **Match redirect URI.** Use only an exact registered redirect URI; avoid broad wildcards, open redirects, and forwarding to user-controlled URLs.
2. **Locate the pending transaction.** Use random state to correlate the response to the initiated transaction; each transaction has its own single-use state.
3. **Check for errors before proceeding.** If the response contains `error`, handle it safely and still verify state; do not assume every callback with parameters succeeded.
4. **Exchange the authorization code.** Send the code to the token endpoint along with the PKCE verifier and confidential client authentication if applicable.
5. **Verify the OIDC response.** If receiving an ID token, verify signature, issuer, audience, expiration, and nonce per OIDC before creating a login session.
6. **Clean up temporary data.** Delete state, nonce, and verifier once the transaction completes; keep codes or tokens out of logs, URLs, or telemetry.
7. **Establish a secure application session.** Rotate session ID after login, use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies; protect state-changing operations against CSRF.

If the Authorization Server supports the `iss` response parameter per RFC 9207, the client should validate this value against the transaction's issuer to mitigate authorization server mix-up. Metadata and issuer configuration must come from trusted sources.

### Do Not Treat the Callback as a Generic Navigation URL

The callback should not accept an arbitrary target URL and forward users after login. If the application needs to return users to their starting page, store a validated internal route or reference ID in the state transaction. Do not place external URLs in state and redirect without validation, as that can create an open redirect and leak codes.

Nor should the callback load third-party content before sanitizing parameters. Analytics scripts, tracking pixels, or external widgets can observe the URL, fragment, or page data. Keep the callback small, process parameters immediately, and redirect the user to a clean page once the transaction is complete.

## 8. Response Mode Pitfalls and Common Security Mistakes

| Mistake | Impact | Defense |
|---|---|---|
| Logging callback query in access logs | Authorization code/state can leak in logs. | Redact queries, disable sensitive URL logging on callbacks, and use PKCE. |
| Loading third-party scripts before processing fragment | Scripts can read codes/tokens from the fragment. | Minimal callback, proper CSP, no external scripts, and avoid front-channel tokens. |
| Treating form_post as completely secret | Request body can be recorded by proxies, WAFs, or APM. | Redact callback bodies and restrict log access. |
| Failing to handle POST callbacks | Logins fail or middleware misprocesses responses. | Create a dedicated POST endpoint, validate content type, and limit body size. |
| SameSite cookies breaking correlation | POST callback lacks session cookie so client cannot locate transaction. | Use a server-side transaction store or appropriate cookie/correlation config; always verify state. |
| Dropping state because PKCE is used | Responses could be matched to wrong transactions under other attack models. | Generate and validate state; use PKCE as an additional defense layer. |
| Using implicit to receive tokens in fragment | Access tokens travel via front channel and are easily exposed in the browser. | Use Authorization Code + PKCE and obtain tokens via the token endpoint. |
| Failing to validate OIDC issuer/nonce | Responses or ID tokens from another transaction/issuer may be accepted. | Validate issuer, audience, nonce, and `iss` parameter if supported. |
| Callback allows forwarding redirects to arbitrary URLs | Can become an open redirect and leak codes. | Redirect only to validated internal routes. |
| Sharing one callback across multiple issuers without distinction | Responses between Authorization Servers may be confused. | Bind expected issuer to state and validate `iss` per configuration. |

## 9. Example: Same Authorization Code Flow with Three Modes

Suppose a backend web application requests scopes `openid profile tasks.read`. The client generates state, nonce, and a PKCE verifier/challenge, then sends an authorization request with `response_type=code`.

**If using query**, the browser requests:

```text
GET https://app.example.net/oidc/callback?code=...&state=...
```

The backend reads code/state from the query, checks state, exchanges the code with the verifier at the token endpoint, and validates the ID token. The backend must avoid logging the query in access logs and clean the URL after handling.

**If using fragment**, the browser navigates to:

```text
https://app.example.net/oidc/callback#code=...&state=...
```

The backend receives only the request to `/oidc/callback`; the fragment is read by the browser-side app. If the architecture requires the backend to exchange the code, the SPA must forward the code to the backend over a protected channel or select a response mode the backend receives directly. Do not allow third-party JavaScript to read the fragment.

**If using form_post**, the browser submits a POST form to `/oidc/callback` with `code` and `state` in the body. The backend reads the form, locates the corresponding transaction, verifies state, and exchanges the code with the verifier. The backend must ensure middleware does not log bodies and that its cookie/correlation mechanism works with cross-site POSTs.

In all three cases, the client still uses the Authorization Code Flow with PKCE. The difference lies solely in how the callback receives the code and state. After exchanging the code, the client validates the ID token per OIDC, establishes a session, and clears temporary transaction data.

## 10. Testing Callbacks and Response Modes

Integration testing should cover both happy paths and error responses:

- `query`: GET callback parses code/state accurately; logged queries must be redacted; invalid or missing state must be rejected.
- `fragment`: server does not receive fragment; client parses parameters accurately; URL is cleaned; external scripts cannot read sensitive data.
- `form_post`: POST callback parses form body; GET is not processed as form_post; content type and body size are validated; logs do not store body.
- All modes: wrong redirect URI is rejected; code is single-use; invalid PKCE verifier is rejected; mismatched state is rejected; `access_denied` errors are handled safely.
- OIDC: mismatched nonce, wrong issuer, wrong audience, invalid signature, or expired ID token must all be rejected.
- Concurrent transactions: two tabs or two logins must not share state/verifier and must not match one transaction's callback to the other.

Check logging configurations across reverse proxies, WAFs, load balancers, web servers, application middleware, and APM. Testing only callback code while ignoring those layers can still leave codes or tokens exposed.

## 11. Principles to Remember

1. `response_type` specifies the type of result; `response_mode` specifies how the result is delivered to the callback.
2. `query` sends parameters via HTTP GET in the URL; `fragment` sits after `#` and is not sent in HTTP requests; `form_post` sends parameters in a POST body.
3. Query is easy for backends to integrate but requires URL/log/history/Referer controls; fragment suits clients reading in the user agent but requires XSS defenses; form_post needs a POST callback and body/correlation protection.
4. Prefer Authorization Code Flow with PKCE S256; avoid the implicit grant and returning access tokens directly via the front channel.
5. Verify state for every response mode; verify nonce and ID token claims when using OIDC.
6. Use exact redirect URIs, TLS, issuer validation, and PKCE; response mode does not replace any of these controls.
7. Never log codes, state, tokens, or callback form bodies; keep callbacks minimal and clean the URL after processing.
8. Select a mode based on OP capabilities, client type, callback implementation, and where parameters may be stored or observed.

When choosing a response mode, trace the actual path of `code`, `state`, and OIDC parameters from the Authorization Server through the browser to the callback. Choose a delivery mechanism the client can process safely, then thoroughly verify the transaction before exchanging the code and creating a login session.
