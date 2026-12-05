# Avoiding Placing Identifiers in URLs, Logs, or Shareable Data

A session ID is a secret identifier that allows the server to look up a session's state. In many systems, anyone obtaining a valid session ID can use it to continue a user's session until the session expires or is revoked. Therefore, a session ID must be handled like a bearer credential: whoever holds the value may gain the ability to use the session.

A common mistake is placing the session ID in query strings, paths, request logs, or diagnostic data. These places are frequently stored, copied, synchronized, or forwarded across multiple systems. A URL containing a session ID can appear in browser history, access logs, analytics platforms, `Referer` headers, screenshots, or support tickets. This lesson explains common leak paths, how to transmit identifiers safely using cookies or headers, how to redact data in logs and tracing, and how to test to ensure session IDs never enter shareable data.

## 1. Distinguishing Session IDs from Other Identifier Types

Not every ID in an application has the same level of sensitivity. Clearly distinguish the purpose and privileges a value represents:

| Identifier Type | Example | Can It Be Used to Continue a Session? | How to Handle |
| --- | --- | --- | --- |
| Session ID | Value of `SESSION` cookie or `X-Auth-Token` header issued by Spring Session | Yes, typically acts as a bearer credential | Secret; never put in URLs, logs, or shareable content |
| Access token | Bearer token in `Authorization` | Typically grants API access per scope/lifetime | Secret; protect as a credential and redact in logs |
| Correlation ID / Request ID | `X-Request-Id: req-8f...` | No; only correlates logs/requests | Safe to log if it contains no secret data and is not used as a credential |
| User ID | `user-204` | Usually does not authenticate a user on its own | May still be personal or internal data; share only when needed |
| Internal session label | `checkout-flow` | No; merely describes a flow type | Safe to log if it contains no sensitive data |

Session IDs are usually unpredictable random strings, yet unpredictability does not make them public. If the server accepts a session ID as proof of session ownership, anyone who obtains that ID can hijack the session. Never use a session ID as a public lookup key or a reference code for users to send to support.

A per-request correlation ID helps tie together logs across gateways, applications, and services. It must never replace a session ID, access token, or authentication credentials. During troubleshooting, ask users for a randomly generated correlation ID rather than asking them to send cookies or session IDs.

## 2. Why Not Put Session IDs in URLs?

Never transmit session IDs in query strings or URL paths, for example:

```text
https://app.example.com/account?sessionId=abc123...
https://app.example.com/session/abc123.../account
```

URLs have many opportunities to be saved and shared unintentionally:

- **History and bookmarks:** Browsers record visited URLs; users may bookmark or sync history across devices.
- **Access logs and proxies:** Web servers, reverse proxies, load balancers, CDNs, and WAFs routinely log the request line, which includes path and query string.
- **Analytics and monitoring:** Measurement tools, error reporting, session replay, or APMs may capture full URLs.
- **`Referer` header:** When a page whose URL contains a session ID loads resources or navigates elsewhere, the source URL may be sent in `Referer`, depending on `Referrer-Policy` and browser rules.
- **Shared links:** URLs can be pasted into chat, email, tickets, documents, or screenshots.
- **Search engines and link previews:** Certain tools may crawl or preview URLs submitted to them.

Even when a website uses HTTPS, URLs can still appear in logs and history at TLS termination points or observability tools. HTTPS protects data in transit between endpoints, but does not prevent servers, proxies, or browsers from storing URLs.

### 2.1. Also Avoid URL Rewriting

Some Servlet containers support URL rewriting by appending `;jsessionid=...` to the path when cookies are unavailable. For example:

```text
https://app.example.com/catalog;jsessionid=abc123...
```

This still places the session identifier in the URL and introduces the same risks as query strings. For applications using session cookies, prefer cookie-based tracking. When using Spring Session with a header resolver, let the resolver read the ID from the header instead of constructing URLs containing IDs. Do not call `response.encodeURL(...)` to propagate session IDs inside links.

Paths and query strings can also end up in browser history, proxy logs, or `Referer`; moving a session ID from the query string into the path does not solve the problem.

## 3. Transmitting Session IDs via Cookies for Browsers

For interactive browser web applications, cookies are usually the most suitable way to carry the session ID. The browser automatically sends cookies according to domain, path, expiration, `Secure`, and `SameSite`. Client-side JavaScript does not need to read the session ID if the cookie is marked `HttpOnly`.

Spring Session uses `CookieSerializer` to control cookies. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

The cookie can be issued as:

```http
Set-Cookie: SESSION=...; Path=/; Secure; HttpOnly; SameSite=Lax
```

Key attributes:

- `HttpOnly`: prevents JavaScript from reading the cookie via `document.cookie`; reduces the ability of scripts to directly steal the session ID during an XSS attack. XSS can still issue requests under the user's authority inside the compromised page.
- `Secure`: sends the cookie only over HTTPS. Enable it in production and configure proxies/TLS so the application accurately recognizes HTTPS requests.
- `SameSite`: restricts the cookie in cross-site contexts according to application needs; choose `Lax`, `Strict`, or `None` after testing login and integration flows.
- `Path` and `Domain`: restrict cookie scope. Do not set a broader domain than necessary.

Never put cookies into URLs or response bodies for JavaScript to store manually. Do not enable URL rewriting just to support browsers with cookies disabled; if special clients must be supported, design a dedicated resolver with a secure transport channel and a clear threat model.

## 4. Using Headers for Suitable Clients

Some non-browser clients, native apps, or service-to-service integrations may need to send session IDs via HTTP headers. Spring Session provides `HttpSessionIdResolver` and `HeaderHttpSessionIdResolver` for this integration style.

Example using the `X-Auth-Token` header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionIdResolverConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
```

With this resolver, the client sends the session ID in a request header:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
X-Auth-Token: <session-id>
```

Spring Session reads the ID from the configured header and uses the repository to look up the session. When creating a session, the resolver can also emit the identifier via the corresponding response header. The client must store this value in secure memory/storage and send it back in subsequent requests.

A header does not automatically become a safe zone. Reverse proxies, API gateways, WAFs, APM agents, or middleware logging request headers can record `X-Auth-Token`. Configure redaction at every layer capable of collecting that header. Always use HTTPS and never write the header value to application logs.

`X-Auth-Token` in this example is a session ID, not a standalone OAuth access token. If the system already uses `Authorization: Bearer` for Spring Security OAuth2 Resource Server, do not reuse that header for session IDs, as doing so invites confusion over authentication mechanisms and revocation policies. Choose a dedicated header, name it clearly, and restrict where it is accepted.

### 4.1. Cookies vs. Headers: Choosing by Client Type

| Client | Typically Suitable Channel | Notes |
| --- | --- | --- |
| Traditional website | `HttpOnly; Secure; SameSite=...` cookie | Browser manages it automatically; requires appropriate CSRF protection |
| SPA same-site with backend | `HttpOnly` cookie is usually a good choice | JavaScript does not need to read the session ID; configure CSRF tokens for unsafe requests |
| Native mobile app or desktop client | Header over HTTPS may be suitable | Protect the token in secure storage; never log the header |
| Service-to-service | Dedicated credentials or appropriate service auth; if using session headers, manage as secrets | Consider OAuth2 client credentials/mTLS instead of sharing user sessions |
| CLI or integration client | Header over HTTPS | Never put IDs in command-line URLs; avoid storing tokens in shell history |

Do not switch every application to headers merely for easier debugging. For browsers, `HttpOnly` cookies generally eliminate the need for JavaScript to hold the session ID. Header-based session IDs suit clients capable of managing secrets where request headers are controlled.

### 4.2. Custom Headers and CORS

If a browser sends a custom header to a cross-origin API, the browser may perform a CORS preflight. The server must permit the exact origin and required headers, for example:

```http
Access-Control-Allow-Origin: https://client.example.com
Access-Control-Allow-Methods: GET, POST, PUT, DELETE
Access-Control-Allow-Headers: Content-Type, X-Auth-Token
Vary: Origin
```

Allow only trusted origins and genuinely required headers. Never use wildcards indiscriminately. If the client uses cross-origin cookies, you also must handle `credentials`, `Access-Control-Allow-Credentials`, and `SameSite`; that is a separate flow from custom headers. Even though headers are not attached automatically like cookies, XSS on an allowed origin can still read a token from client-side storage and send it out.

## 5. Logs Must Never Contain Session IDs

Logs are commonly centralized into external systems, retained for days, or shared across multiple operations teams. If a session ID enters logs, anyone with log read access can obtain an active credential. Never log full request/response headers without filtering sensitive fields.

Fields that must be masked or stripped:

| Source | Fields to Protect |
| --- | --- |
| Request headers | `Cookie`, `X-Auth-Token`, `Authorization`, and any header carrying session/access tokens |
| Response headers | `Set-Cookie`, headers returning session IDs or tokens |
| URL | Query parameters and path segments named like `session`, `sid`, `token`, `auth`, `access_token` |
| Request/response body | Token, session ID, credential, or sensitive fields mistakenly sent in payloads |
| Exception/debug dump | Request/session objects, header maps, cookie collections, or contexts containing credentials |
| Trace/span/baggage | Tags or baggage containing session IDs, tokens, or sensitive user identifiers |

Access log configurations must avoid recording cookie and token headers. On reverse proxies or gateways, use an explicit allowlist of loggable fields instead of logging all headers. If tools support redaction, configure value masking before logs ship to central storage. Apply redaction in both production and staging environments that handle production-like data.

In application code, log only necessary metadata rather than dumping the request:

```java
log.info("Session request handled: method={}, path={}, requestId={}",
        request.getMethod(), request.getRequestURI(), requestId);
```

This example still requires ensuring `requestURI` does not contain a session ID in the path and does not log sensitive query strings. If paths may include secret codes or personal data, log only the route template such as `/accounts/{accountId}` instead of the raw URL.

Do not write:

```java
log.debug("Request headers: {}", Collections.list(request.getHeaderNames()));
log.debug("Cookie: {}", request.getHeader("Cookie"));
log.debug("Session id: {}", request.getSession().getId());
```

Header names by themselves typically do not contain secret values, yet dumping entire headers or request objects easily exposes credentials. If cookie diagnostics are needed, log presence/absence or allowlisted cookie names, never values.

## 6. Preventing Identifiers from Leaking into Tracing, Analytics, and Shared Data

Beyond application logs, session IDs can be collected by:

- **Distributed tracing:** Auto-instrumentation collects HTTP attributes or headers. Configure exclusions for `Cookie`, `Set-Cookie`, `X-Auth-Token`, `Authorization`, and custom headers containing secrets.
- **APM and error reporting:** Tools may capture request headers, URLs, breadcrumbs, exception contexts, or environment variables. Enable scrubbing/redaction and inspect actual transmitted payloads.
- **Analytics and session replay:** Never send session IDs, cookies, or tokens as event properties, URL parameters, or custom dimensions.
- **Support tickets and chat:** Ask users for a correlation ID or timestamp; never ask them to paste cookies, authentication headers, or URLs containing tokens.
- **Screenshots and videos:** Mask URL bars, DevTools request headers, cookie storage, and any region that may display credentials before sharing.
- **Shell history and scripts:** Never place real tokens directly on command lines, in URLs, or in variables echoed to terminals. Use a secret store or secure input suited to the tool.

For tracing, use a random request ID to link spans. Never put a session ID into `traceId`, `spanId`, baggage, or metric labels. Values used as metric labels multiply per session, inflating cardinality and creating yet another copy of the secret inside monitoring systems.

Understand `Referer` accurately: browsers do not automatically forward the previous page's request headers inside `Referer`, but they can forward the source URL. Thus, a session ID in a URL can leak via `Referer`, while a session ID in a cookie/header can leak via systems logging request headers. Protect both sets of leak paths.

## 7. Controlling URLs, Caching, and Response Sharing

Keeping session IDs out of URLs is the first step. You must also control how page data is cached or shared:

- For responses containing session-specific data, apply appropriate cache policies—typically `Cache-Control: no-store` for sensitive content that must not be stored in browser or proxy caches.
- Configure CDNs/reverse proxies never to cache authenticated responses or responses with `Set-Cookie` unless a dedicated caching policy has been thoroughly tested.
- Never embed session IDs into download links, reset links, callback URLs, or analytics parameters. For one-time links, generate a separate scoped, short-lived, revocable token rather than reusing the session ID.
- Choose an appropriate `Referrer-Policy` to limit source URL exposure on outbound navigation. This is an extra URL-leak mitigation layer, not an excuse to put secrets into URLs.
- When sharing error responses or debug pages, strip `Set-Cookie` headers, cookies, and session details before attaching.

Example response headers for a page containing account details:

```http
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: strict-origin-when-cross-origin
```

`no-store` instructs caches not to persist the response; `Referrer-Policy` limits source URL information during cross-origin navigation. These headers do not replace keeping session IDs out of URLs and logs.

## 8. Protecting the Session ID Across Its Lifecycle

A session ID must be protected throughout its entire lifecycle, not only at issuance:

1. **Session creation:** Use a sufficiently strong random ID generated by Spring Session/the repository. Never construct IDs from user IDs, emails, timestamps, or sequential numbers.
2. **After authentication:** Ensure the session ID rotates via Spring Security's session fixation protection or equivalent policy. Stop trusting any ID issued before the user logged in.
3. **ID transport:** Use secure cookies for browsers or headers over HTTPS for appropriate clients. Never use query strings, paths, or URL rewriting.
4. **Activity logging:** Log correlation IDs, request types, and processing outcomes; never log session IDs or credentials.
5. **Logout:** Invalidate the session on the server and clear the cookie with matching name/domain/path; for header-based clients, wipe the token from client secure storage.
6. **Incident revocation:** If session ID exposure is suspected, delete the affected session or revoke all impacted sessions while auditing logs/APM/tickets to identify where the data appeared.

A session ID is a bearer secret; clearing the cookie in the browser alone does not revoke the session in the repository. Conversely, invalidating the session on the server without clearing the cookie causes the client to keep sending the old ID, even though the server must reject it. Both steps must work together.

## 9. Testing to Detect Identifier Leaks

Use a fake session ID with a unique recognizable marker in tests, such as `TEST-SESSION-DO-NOT-USE-7f3a`, and verify that this string never appears in persisted or shareable outputs.

Test scenarios:

1. Send a request with a simulated session cookie and verify access logs do not contain the cookie value.
2. Send a request with a simulated `X-Auth-Token` header and verify application, gateway, WAF, and APM logs do not record the header value.
3. Inspect session-creation responses: the session ID appears only in the chosen cookie or resolver header, never in the body, redirect URL, or query string.
4. Verify redirects, in-page links, emails, and callbacks contain no session ID.
5. Inspect `Referer` during same-site resource loads and cross-site navigation; URLs carry no secrets, so no ID can leak via referrer.
6. Verify trace/span attributes, baggage, metric labels, analytics events, and error reports contain no session IDs or tokens.
7. Verify support workflows: correlation IDs are provided instead of cookies or session IDs.
8. Test logout and verify the session is invalidated, the cookie is cleared, or the client-side header token is removed.

For log verification in an integration test, you can attach a test appender to capture log lines and assert that the marker is absent:

```java
String fakeSessionId = "TEST-SESSION-DO-NOT-USE-7f3a";

// Send a test request with fakeSessionId via cookie or header.
// Collect logs from the test appender and verify:
assertThat(capturedLogs).doesNotContain(fakeSessionId);
```

This illustrates the testing approach; wire up the appender and HTTP test client according to your project's test framework. Never use real session IDs in test fixtures, as test logs may be saved as CI artifacts or shared among developers.

## 10. Common Mistakes

- **Putting the session ID in a query string for debugging:** The URL gets saved in history, access logs, analytics, and can appear in `Referer`.
- **Moving the ID from query string to path:** Still a URL, carrying the same leak paths.
- **Assuming HTTPS protects URLs from logs:** HTTPS protects transit, not browsers, proxies, or servers from logging URLs.
- **Masking IDs in application logs while forgetting gateways/APM:** Every request-collecting layer needs a redaction policy.
- **Using headers and assuming they cannot leak:** Headers can still be recorded by middleware, tracing, or proxies.
- **Logging full requests/responses for convenience:** Exposes `Cookie`, `Set-Cookie`, `Authorization`, and custom token headers.
- **Using the session ID as a correlation ID:** Log readers gain a credential; correlation IDs must be independent and grant no authentication.
- **Asking users to paste cookies into support tickets:** Turns support channels into broadly accessible stores of secrets.
- **Only clearing cookies on logout:** The server-side session may stay active until expiration.

## 11. Implementation Checklist

Before release, verify:

- [ ] Session IDs are treated as bearer credentials and generated with a cryptographically secure random mechanism.
- [ ] Browsers use cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` flags.
- [ ] Special clients use a header resolver over HTTPS with clear storage and revocation policies.
- [ ] No session IDs appear in query strings, paths, URL rewriting, redirects, or shared links.
- [ ] Access logs, application logs, proxies, gateways, WAFs, APMs, and tracing redact sensitive headers/cookies.
- [ ] Responses with private data are cached under appropriate policies; `Set-Cookie` is never exposed in reports.
- [ ] Correlation IDs are independent of session IDs and used for troubleshooting.
- [ ] CSRF protection is maintained for cookie-based authentication.
- [ ] Session IDs are rotated after authentication per session fixation protection.
- [ ] Logout invalidates the session and deletes client-side cookies/tokens.
- [ ] Fake marker tests exist to catch session IDs in logs, traces, analytics, and CI artifacts.

## 12. Knowledge Self-Check

You have mastered this topic if you can explain:

- Why must a session ID be protected like a bearer credential?
- Where can URLs containing session IDs be stored, and why does `Referer` increase risk?
- Why are `HttpOnly; Secure` cookies usually suitable for browsers?
- When is `HeaderHttpSessionIdResolver` appropriate, and why do headers still require redaction?
- How does a correlation ID differ from a session ID?
- Which headers and fields must be redacted in access logs, APM, and tracing?
- Why are HTTPS, CORS, or clearing a cookie alone insufficient to eliminate all risks?
- How can you test to catch session IDs being written into shareable data?

Session identifiers should appear only in controlled transport channels and only where strictly needed for the server to recognize a session. For browsers, secure cookies are generally the right choice; for special clients, a header resolver can meet requirements when protected like a secret. URLs, logs, tracing, analytics, and support tickets should use correlation IDs or non-authenticating metadata, never session IDs.
