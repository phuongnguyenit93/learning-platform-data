# Why Not Put JWTs in URLs, Query Strings, or Shareable Addresses?

## 1. Core Problem: URLs Are Stored and Copied More Widely Than Expected

JSON Web Token (JWT) is a format for representing claims. In many systems, a JWT is used as a **bearer access token**: anyone holding the token can use it within the scope granted, until the token expires or is rejected by another mechanism.

If a bearer JWT is placed in a URL, such as a query string:

```text
https://api.example.com/orders?access_token=eyJhbGciOi...
```

then the token becomes part of an address that can appear in browser history, server logs, proxies, CDNs, analytics tools, monitoring systems, screenshots, emails, messages, and other copies of the URL.

This is a major risk because URLs are routinely treated as routing and diagnostic data. Many components record full URLs without recognizing that a query parameter contains a credential. Once the token is exposed, anyone who obtains it can send requests to access resources if other verification checks still pass.

**Rule:** Do not transmit bearer JWTs in URLs, query strings, paths, or shareable addresses. For OAuth 2.0 access tokens, [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700#section-4.3.2) requires clients not to pass access tokens in URI query parameters as described in RFC 6750. [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750#section-2.3) also recommends against this method because of the high risk that URLs containing tokens will be logged.

## 2. Why Are Bearer JWTs in URLs Dangerous?

### Token Holders Can Use the Token

With bearer tokens, usage rights are tied to possessing the token. If a token is copied from a URL, an attacker can send it to the resource server as a legitimate client, provided the token is still accepted and no sender-constrained binding prevents such use.

Example:

1. A user opens a URL containing a JWT to download a report.
2. The URL is saved in browser history or access logs.
3. Another person has access to the logs, synced history, or a copy of the URL.
4. That person resends the token to the API before the token expires.
5. The API may accept the request if the signature, issuer, audience, expiration, and permissions are all valid.

The attacker does not need to know the password or create a new JWT signature. They only need to obtain a usable bearer token.

### Self-Contained JWTs Do Not Revoke Immediately When Exposed

A JWT with a valid signature can often be verified independently without querying the issuer on every request. This reduces state dependency, but it also means an exposed token can continue to be used until `exp`, unless the system has a denylist, introspection, credential versioning, sender constraint, or another revocation mechanism.

Short lifetimes, audience restrictions, and narrow scopes reduce impact, but they do not make URLs a safe place to transmit tokens.

## 3. Where Can URLs Expose Tokens?

A URL can pass through many components before, during, and after a request is processed. Common locations include:

| Storage or Processing Location | How the Token Can Appear |
| --- | --- |
| Browser history | The browser stores visited addresses; anyone with device access or synced data can review them |
| Address bar, bookmarks, and autocomplete | URLs can be saved, suggested, or copied again |
| Browser sync | History or bookmarks can sync to other devices per account settings |
| Web server access logs | Logs commonly record the request target including path and query string |
| Reverse proxies, load balancers, and API gateways | May log full URLs for diagnostics or request statistics |
| CDNs, WAFs, and intermediate caches | May store or log URLs as cache keys, request metadata, or security events |
| Application logs and exception reports | Applications may log the URL when errors occur or during request tracing |
| Analytics, telemetry, and session replay | Tools may collect page URLs, navigation events, or request data |
| HTTP `Referer` | The source URL can be sent in a header when the browser loads resources or navigates, depending on Referrer Policy and context |
| Link previews, crawlers, and email scanners | Automated systems may open URLs to generate previews, check safety, or scan content |
| Email, chat, tickets, and documents | Shared URLs may be forwarded, archived, or displayed to unintended recipients |
| Screenshots, screen recordings, and clipboard | The token can be captured alongside the address on screen or in copied text |

Not all platforms store every URL the same way. The risk arises because URLs appear in many places and many systems log them by default, whereas a token is sensitive data.

### Logs Can Leak Tokens Even When Applications Do Not Intend to Log Them

Example access log:

```text
GET /orders?access_token=eyJhbGciOi... HTTP/1.1
200 OK
```

An operator with log access can see the token. Logs may also be shipped to centralized logging systems, monitoring providers, long-term archives, or investigation copies.

Even if the application omits query strings from its logs, an upstream proxy or CDN may still log the request target. Therefore, relying solely on logging configuration inside the application itself cannot solve the problem.

## 4. Query Strings, Paths, and Fragments Are All Unsafe for Bearer Tokens

URLs have different components. They have different transport behaviors, yet none of them should be used to hide a bearer token.

| Location | Example | What to Understand |
| --- | --- | --- |
| Query string | `/resource?access_token=...` | Sent in the request target and commonly appears in access logs, proxy logs, and browser history |
| Path segment | `/resource/token/...` | Sent to the server as part of the path; commonly logged and may appear in URLs/referrers |
| Fragment | `/callback#access_token=...` | Not sent in normal HTTP requests, but can still appear in browser history, clipboard, and client-side code; page JavaScript can read fragments |

### Query String

The query string is the most easily abused location because passing parameters there seems convenient. However, full URLs are commonly recorded in access logs and intermediate systems. Token parameters can also be copied when users copy links or share addresses.

### Path Segment

Moving the JWT into the path does not fix the issue. The path remains part of the request target and can be recorded in access logs, proxy logs, analytics, or referrers per applicable policy.

Insecure example:

```text
https://api.example.com/download/eyJhbGciOi...
```

Do not assume the path is less sensitive than the query string. Both are URL components that can be recorded and shared.

### Fragment

The fragment starts with `#`. Normal browsers do not send the fragment in HTTP requests to the server, but the fragment still exists on the client side:

- It can appear in browser history.
- It can be read by JavaScript on the page.
- It can leak via extensions, debug tools, screenshots, clipboard, or synced data.
- It can be mishandled if the page copies the fragment into a query string, log, or another request.

OAuth 2.0 previously included an implicit flow that returned access tokens in the fragment. [RFC 9700, Section 4.3.2](https://www.rfc-editor.org/rfc/rfc9700#section-4.3.2) notes that URLs containing fragment access tokens can also appear in browser history and recommends alternatives. Do not use the fragment as a "safer" way to put bearer JWTs in URLs.

## 5. HTTPS Does Not Eliminate URL Leakage Risks

HTTPS protects data in transit between TLS termination points. It does not prevent components at either end or authorized intermediate systems from recording the URL.

For example, when a browser sends a request over HTTPS:

```text
Browser -- TLS --> CDN -- TLS --> API Gateway -- TLS --> Application
```

The CDN, API gateway, and application can decrypt the request at TLS termination to process it. If any component logs the full URL, a query or path containing the token is still exposed within that system.

HTTPS does not automatically prevent:

- Browser history from saving the URL.
- Users from copying the URL and sending it via email/chat.
- Proxies or gateways from logging the URL after TLS termination.
- Analytics or error reporting from collecting the URL.
- The current page from sending the source URL via `Referer` in cases allowed by policy.
- Malware, extensions, or anyone with device access from reading the address.

Thus, HTTPS is a necessary condition for protecting transport, but it does not turn URLs into a safe credential store.

## 6. Risks from HTTP `Referer` and Third-Party Resources

When a browser loads a resource or navigates from one page to another, it may send a `Referer` header indicating the source URL. What gets sent depends on `Referrer-Policy`, request type, and same-origin/cross-origin relationships.

Example page URL:

```text
https://app.example.com/report?access_token=eyJhbGciOi...
```

The page loads an image or script from an external service. If the referrer policy permits sending the full URL in that context, the URL containing the token can be transmitted to the resource provider.

Modern browsers have default policies that partially restrict referrer information on cross-origin navigation, but you should not rely on those defaults to protect tokens in URLs. Configurations can change, same-origin requests can carry more detail, and the URL remains in browser history, logs, and other systems.

### Reducing Referrer Risk

If a page handles sensitive data:

- Set `Referrer-Policy: no-referrer` to avoid sending the source URL in the `Referer` header.
- Avoid loading unnecessary third-party scripts, images, pixels, fonts, or content on pages handling credentials.
- Do not treat Referrer Policy as a substitute for keeping tokens out of URLs.
- Avoid passing URLs containing credentials through redirects or external links before stripping sensitive data.

Referrer Policy only controls one leakage channel. It does not remove the URL from browser history, access logs, clipboard, or systems that have already collected it.

## 7. Link Previews, Crawlers, and Email Scanners May Consume URLs Before Users Do

Many systems automatically open URLs when a user sends or receives a link:

- Chat apps generating link previews.
- Email gateways scanning URLs to detect phishing or malware.
- Security tools inspecting link destinations.
- Crawlers or bots visiting pages to collect metadata.
- Browser prefetch/prerender accessing pages before user interaction, depending on configuration.

If a URL contains an active token, automated systems may inadvertently expose the token in logs or send it to a preview service. If the token is one-time-use, a scanner may also consume the token before the real user does.

This is especially important for login links, password reset links, or action confirmation links. A secret URL is not guaranteed to be opened only by your intended recipient.

## 8. Why Do Shareable Addresses Multiply Risk?

A URL containing a JWT can become a transferable credential. When users copy the address, they may inadvertently grant access to everyone who receives the URL.

Example:

```text
https://app.example.com/share/report?token=eyJhbGciOi...
```

This address might be:

- Pasted into a group chat instead of a private message.
- Forwarded in an email or support ticket.
- Saved in bookmarks or collaborative documents.
- Synced into browser history.
- Captured in screenshots or instructional videos.
- Sent to the sharing platform's preview system.

If the token is a bearer credential, anyone receiving the URL can use the token within its permissions. Renaming the query parameter from `token` to an obscure name does not change this risk.

**A URL is not an authorization mechanism.** Knowing an address does not prove a user is authorized, unless the system intentionally designs a capability link and tightly controls its lifecycle.

## 9. Better Ways to Transmit JWTs

### Prefer the HTTP Authorization Header

For bearer access tokens, the standard transmission method is typically the HTTP `Authorization` header:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
```

Headers are not automatically safe if systems log all request headers. Configure redaction for `Authorization`, and do not place bearer tokens in logs, traces, analytics, or error reports. Combine this with HTTPS and verify tokens by issuer, audience, expiration, token type, and permissions.

[RFC 6750, Section 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1) describes the Authorization header method, and it is the preferred method whenever possible.

### Secure Cookies for Browser Sessions

In web applications, one option is to use properly configured session cookies instead of having JavaScript attach bearer tokens to URLs. Attributes that typically need consideration:

- `Secure`: send cookies only over HTTPS.
- `HttpOnly`: page JavaScript cannot directly read the cookie.
- `SameSite`: restricts certain cross-site requests from carrying cookies automatically.
- `Path` and `Domain`: restrict cookie scope as needed.
- Cookie lifetime and session expiration/revocation mechanisms.

Because browsers send cookies automatically with requests, evaluate **CSRF (Cross-Site Request Forgery)**. CSRF tokens, `Origin`/`Referer` checks, appropriate SameSite settings, and additional architectural protections may be needed.

`HttpOnly` reduces cookie readability by JavaScript, but it does not prevent all XSS attacks from performing actions on the user's behalf within an active session. Cookies also do not eliminate the need for session management and revocation.

### Request Body Is Only a Limited Option in Special Cases

Some protocols permit sending access tokens in the request body under specific conditions. RFC 6750 describes the form-encoded body method in Section 2.2 and restricts its use; this is not a reason to arbitrarily put tokens in the body of every request.

If forced to use the body by a defined protocol:

- Only use HTTP methods with appropriate request body semantics; never use GET.
- Use the correct content type and protocol rules.
- Do not log bodies containing tokens into application logs, proxy logs, or telemetry.
- Still use HTTPS and perform full token validation.

For typical API integrations, the Authorization header remains the preferred choice.

## 10. OAuth Redirects: Use Authorization Codes Instead of Access Tokens in URLs

Some OAuth flows require the browser to redirect through the authorization server and return to the application. The redirect URI may carry an authorization code, but this code differs from an access token:

- An authorization code is a temporary, short-lived, single-use credential.
- The client exchanges the code at the token endpoint via a back-channel to receive the access token.
- The code must be bound to the client and redirect URI; public clients should use PKCE per the applicable OAuth profile.
- The client must verify `state` to bind the callback to the initiated request and prevent CSRF; apply additional authorization server/redirect URI identification measures per profile to prevent mix-up attacks, and use `nonce` when required by OpenID Connect.

Example callback with code:

```text
https://client.example.com/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

An authorization code in a URL is still sensitive data and can appear in browser history or logs. Keep the code short-lived and single-use, protect it with PKCE, avoid third-party resources on the callback page, restrict referrers, and handle the callback URL securely. Where appropriate, the `form_post` response mode can be used to avoid putting response parameters in the URL.

Do not confuse this mechanism with putting an **access token or JWT bearer token** in the query string. [RFC 9700, Section 4.3](https://www.rfc-editor.org/rfc/rfc9700#section-4.3) analyzes the risks of authorization codes and access tokens in browser history; Section 4.3.2 requires clients not to transmit access tokens in URI query parameters.

## 11. When Link-Based Tokens Cannot Be Avoided Entirely

Some business flows intentionally use links sent via email or messaging, such as email verification, password reset, or document sharing. This is a capability link model: whoever holds the URL can perform a specific action.

If the business truly requires such links, do not reuse long-lived JWT access tokens. Instead, design a narrow-scoped, single-use, short-lived random code with the following controls:

1. The code permits only one exact action on one exact resource.
2. The code has sufficient entropy, generated by a cryptographic random number generator.
3. The server stores the code state (or a hash of the code) so it can be revoked and marked as used.
4. The code expires quickly and is consumed only once via an atomic operation.
5. The link uses HTTPS only and a fixed configured host; never construct arbitrary redirects from query parameters.
6. The landing page avoids loading third-party resources, sets `Referrer-Policy: no-referrer`, and restricts logging.
7. After validating the code, exchange it for an appropriate session or credential via a subsequent request and remove the code from the address bar via a clean navigation.
8. Protect against link scanners consuming the code unintentionally; for instance, display an explicit confirmation step and only execute state-changing actions after user interaction via POST.
9. Rate-limit attempts and log anomalous usage events.

The code in the link can still be exposed; these controls limit impact and window of use. This is a dedicated design for capability links, not a reason to use a JWT access token as a shareable URL.

## 12. Additional Measures When Sensitive URLs Have Appeared

Keeping tokens out of URLs is the primary measure. The following measures help reduce risk when a system has legitimate sensitive callbacks or links:

- **Referrer Policy:** use `no-referrer` on pages handling credentials when appropriate.
- **Cache-Control:** set `no-store` for sensitive responses to prevent caches from storing responses under HTTP policy; note that this does not clear browser history or access logs.
- **No third-party loads:** avoid unnecessary analytics, tracking pixels, scripts, or images.
- **Redact logs:** strip sensitive query parameters and mask the Authorization header before logging or sending telemetry.
- **Clean redirects:** after processing a callback, navigate to a URL without the code/token; do not leave sensitive query parameters in the displayed address longer than necessary.
- **Restrict log read access:** limit people and systems permitted to access logs that may contain sensitive URLs.
- **Retention:** set reasonable log retention periods and procedures to delete/anonymize data per policy.

`Cache-Control: no-store` is a cache-restriction measure, not comprehensive protection. RFC 6750 recommended cache directives when forced to use query tokens, but RFC 9700 now requires clients not to transmit access tokens that way. Do not use `no-store` to justify placing bearer tokens in URLs.

## 13. What to Do If a JWT Has Been Exposed in a URL?

Treat a URL containing a bearer token as a potentially compromised credential. Do not simply remove the URL from the address bar and consider the incident closed.

Reference response workflow:

1. **Prevent further use:** revoke the specific token via denylist/introspection or an appropriate revocation mechanism; if a self-contained token cannot be revoked immediately, reduce acceptance lifetime per policy and handle the associated session.
2. **Handle related credentials:** if refresh tokens, session cookies, or other credentials may also be exposed, revoke/rotate them per procedure.
3. **Determine scope:** check where the URL appeared across browser history, email/chat, proxies/CDNs, access logs, analytics, error trackers, and support systems.
4. **Reduce access:** restrict read access to logs and data stores containing the URL; redact or delete copies according to retention and investigation procedures.
5. **Check for anomalous usage:** look for requests using the token from unexpected sources, devices, network addresses, or times.
6. **Fix the flow:** move the token to the Authorization header or an appropriate cookie/session mechanism; remove credentials from URLs and logs/telemetry.
7. **Re-verify:** test to confirm URLs no longer contain tokens and logging systems mask sensitive data.

It is impossible to guarantee deletion of every copy of a URL that has been sent or synced. Therefore, revoking the credential and investigating where the token appeared are critical steps.

## 14. Comparison of Transmission Methods

| Transmission Method | Assessment | Reason |
| --- | --- | --- |
| `Authorization: Bearer <JWT>` over HTTPS | Preferred | Does not place credentials in URLs; requires header redaction in logs |
| Session cookie `Secure; HttpOnly; SameSite=...` | Can be suitable for browser apps | Not exposed in URLs; requires CSRF protection and session management |
| JWT in query string | Do not use for bearer access tokens | URLs easily appear in history, logs, referrers, and shared copies |
| JWT in path | Do not use | The path is also in the request target and commonly recorded |
| JWT in fragment | Do not use | Can reside in browser history and be read by JavaScript; not a secret store |
| JWT in body where protocol permits | Limited exception | Requires proper method/content type and logging controls; Authorization header remains preferred |
| Short-lived authorization code in OAuth redirect | Defined protocol flow, still needs protection | Single-use code, client/redirect-bound, and PKCE should be used for public clients |
| Single-use capability code in business link | Only when business flow requires a link | Must have narrow scope, high entropy, short TTL, single-use, and server-side state |

## 15. Design and Testing Checklist

### Design Checklist

- [ ] Do not place bearer JWTs/access tokens in query strings.
- [ ] Do not place tokens in path segments or fragments.
- [ ] Do not create shareable links containing access tokens or long-lived session JWTs.
- [ ] Prefer `Authorization: Bearer` over HTTPS with header redaction in logs.
- [ ] If using cookies, configure `Secure`, `HttpOnly`, `SameSite`, and appropriate CSRF protection.
- [ ] If using OAuth redirects, use the authorization code flow and PKCE per profile; do not put access tokens in URIs.
- [ ] Control `Referrer-Policy`, `Cache-Control`, third-party resources, and callback redirects.
- [ ] Redact sensitive URL queries/paths from proxies, CDNs, application logs, and telemetry.
- [ ] If a capability link is strictly required, use a dedicated code that is single-use, short-TTL, narrow-scoped, and backed by server-side state.
- [ ] Maintain procedures to revoke and respond when a URL containing credentials is exposed.

### Test Scenarios

| Case | Expected Result | Objective |
| --- | --- | --- |
| Request carrying JWT in Authorization header | Verified per policy and token not logged | Preferred transmission method |
| Request with `access_token` in query string | Rejected per API policy | Prevent URI bearer tokens |
| JWT appearing in path | Rejected or route does not support this transport | Do not move tokens into paths |
| JWT appearing in fragment | Application does not use fragments as credential transport | Do not rely on client-side URL secrets |
| Logs at CDN/proxy/API gateway | Contain no tokens or redacted per rules | Verify every logging tier |
| Analytics/error reporting | Does not collect URLs containing credentials | Verify telemetry |
| Callback page loading third-party resources | Does not send sensitive URLs via Referer; ideally loads no unnecessary resources | Referrer leakage |
| URL sent in chat/email with previews | Contains no access tokens; capability links have scanner controls | Link preview/scanner |
| URL with bearer token copied to another device | Treat token as potentially compromised; revoke or re-bind credential and audit usage | Bearer credential exposure |
| OAuth callback receives authorization code | Short-lived, single-use code, PKCE/state verified, and code handled securely | Redirect flow |
| Capability link opened twice concurrently | Only one consumption succeeds | Atomic single-use |
| Response containing sensitive content | Appropriate cache policy; do not treat no-store as the sole control | Cache behavior |
| Exposed token revoked | Subsequent requests rejected at all verifiers enforcing revocation | Incident response |

## 16. Principles to Remember

1. A bearer JWT is a credential: anyone holding the token can use it within the granted scope.
2. URLs commonly appear in browser history, access logs, proxies/CDNs, telemetry, referrers, and shared copies.
3. HTTPS protects transport but does not stop endpoints or intermediate systems from logging URLs.
4. Query strings, paths, and fragments differ in transport behavior, but none are places to store bearer tokens.
5. For OAuth access tokens, RFC 9700 requires not passing tokens in URI query parameters; RFC 6750 already warned against URL logging risks.
6. Prefer the Authorization header over HTTPS; if using cookies, configure them securely and protect against CSRF.
7. An authorization code in a redirect differs from an access token yet remains sensitive; it needs single-use, short lifetime, client binding, and PKCE per profile.
8. Capability links are a business exception requiring dedicated design with single-use codes, narrow scope, short TTL, and server-side state.
9. Referrer Policy, Cache-Control, and log redaction only reduce certain leakage channels; they do not make URLs containing tokens safe.
10. If a URL containing a JWT is exposed, revoke the credential, investigate exposure scope, and fix all logging/telemetry layers.

### Standards References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage, Sections 2.1–2.3 and 5](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens via header/body, URI query parameter risks, and recommendations against placing tokens in page URLs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security, Sections 4.3.1–4.3.2](https://www.rfc-editor.org/rfc/rfc9700#section-4.3): credential leakage via browser history and the requirement not to pass access tokens in URI query parameters.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code grant, redirect URI, and token endpoint.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to clients using code verifier/challenge.
- [W3C Referrer Policy](https://www.w3.org/TR/referrer-policy/): controlling information sent in HTTP `Referer`.
- [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url): places where URLs can expose sensitive data.

**Conclusion:** Do not place bearer JWTs in URLs because addresses can be saved, logged, forwarded, and opened by many unintended components. Transmit tokens via the Authorization header or an appropriate session mechanism; for OAuth redirects, use protocol-protected authorization codes; for mandatory business links, use dedicated short-lived, single-use capability codes.
