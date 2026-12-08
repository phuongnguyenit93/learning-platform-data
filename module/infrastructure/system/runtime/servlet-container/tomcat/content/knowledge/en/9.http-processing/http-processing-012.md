# Cookies, Headers, and Redirects in HTTP Processing

## 1. Where Do Headers and Cookies Fit in the Request Lifecycle?

After Tomcat accepts a socket and parses the request line, the HTTP processor reads headers to interpret the request. Headers provide metadata such as hostname, content type, body length, authentication credentials, cookies, and connection policies. Tomcat then constructs the request object and passes it into Catalina for routing to a Servlet application.

On the outbound path, the application sets the status code, response headers, cookies, and body. Tomcat validates, frames, and writes the response to the socket. Once the response commits, headers and status can no longer be changed.

High-level flow:

```text
Client
  |
  | Request line + request headers + Cookie
  v
Tomcat Connector / Coyote
  |
  | Parse HTTP, enforce limits, and build request
  v
Servlet Filter -> Servlet
  |
  | Read headers/cookies, handle session & business logic
  | Set status, response headers, Set-Cookie
  v
Tomcat Coyote Response
  |
  | Commit headers + body
  v
Client
  |
  | May send subsequent requests carrying new cookies
  +---------------------------------------------->
```

Headers and cookies are HTTP-layer protocol data. The Servlet API gives convenient accessors, while Tomcat handles protocol-compliant parsing and serialization. Applications running inside a Servlet container should never read raw sockets or assemble raw HTTP messages manually.

## 2. Request Headers: Client-Sent Metadata

An HTTP/1.1 request normally has a request line, multiple headers, a blank line, and an optional body. Example:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
Accept-Language: vi,en;q=0.8
Authorization: Bearer <access-token>
Cookie: JSESSIONID=abc123; theme=dark
Cache-Control: no-cache

```

Header names are case-insensitive. `Content-Type` and `content-type` refer to the same field name. Some headers can appear multiple times or contain comma-separated lists; how values combine depends on each header's specification. Never fold arbitrary duplicate headers together using one uniform rule.

Primary methods on `HttpServletRequest`:

| API | Purpose |
|---|---|
| `getHeader(name)` | Returns a single header value; typically the first value if multiple exist. |
| `getHeaders(name)` | Returns all values of the header as an `Enumeration<String>`. |
| `getHeaderNames()` | Lists header names present on the request. |
| `getIntHeader(name)` | Reads a header parsed as an integer. |
| `getDateHeader(name)` | Reads an HTTP date header. |
| `getContentType()` | Returns the declared media type of the request body. |
| `getContentLengthLong()` | Returns the declared byte length of the body if known. |

Example reading headers in a Servlet:

```java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Enumeration;

public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        String userAgent = request.getHeader("User-Agent");
        Enumeration<String> languages =
                request.getHeaders("Accept-Language");

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println("User-Agent: " + userAgent);
        while (languages.hasMoreElements()) {
            response.getWriter().println(
                    "Accept-Language: " + languages.nextElement());
        }
    }
}
```

This example uses the Jakarta Servlet API. For applications on Tomcat 9 or older Servlet APIs, switch `jakarta.servlet.*` imports to `javax.servlet.*` and compile against the matching API. Never mix both namespaces in the same application.

Header values are client-controlled and must be treated as untrusted input. Validate format, length, and allowed values before using them in queries, logs, URLs, or security decisions. Never use `User-Agent`, `Referer`, or arbitrary headers to authenticate user identity.

## 3. Response Headers: Server-Returned Metadata

Response headers describe the response to clients and intermediary proxies/caches. Common headers:

| Header | Role |
|---|---|
| `Content-Type` | Specifies the media type and optional charset of the response body. |
| `Content-Length` | Specifies body size in bytes when known upfront. |
| `Cache-Control` | Governs how browsers and shared caches store or reuse responses. |
| `ETag`, `Last-Modified` | Supports cache validation and conditional requests. |
| `Location` | Specifies the target URI in redirects or certain other responses. |
| `Set-Cookie` | Instructs the browser to store or update a cookie. |
| `Vary` | Tells caches which request headers influence the response representation. |
| `WWW-Authenticate` | Issues an authentication challenge, commonly paired with status `401`. |

`HttpServletResponse` provides methods to set headers:

| API | Behavior |
|---|---|
| `setHeader(name, value)` | Sets a header value, replacing any previously set value for that name. |
| `addHeader(name, value)` | Appends another header value for the same name. |
| `setIntHeader(name, value)` | Sets an integer header value. |
| `addIntHeader(name, value)` | Appends an integer header value. |
| `setDateHeader(name, date)` | Sets an HTTP-formatted date header. |
| `addDateHeader(name, date)` | Appends a date header value. |
| `setContentType(type)` | Sets the response media type. |
| `setCharacterEncoding(encoding)` | Sets character encoding before the writer is obtained or response commits. |

Example:

```java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setHeader("X-Content-Type-Options", "nosniff");
response.getWriter().write("{\"status\":\"ok\"}");
```

Configure content type and encoding before writing the body. Use `application/json` for JSON and `text/html` with an appropriate charset for HTML. `Content-Length` is measured in bytes, not characters. If writing through a writer, handling multi-byte characters, or compressing via filters/proxies, letting the container handle framing is safer than setting an estimated length.

## 4. Ordering, Repeated Values, and Response Commit Timing

Headers must be configured before the response commits. A response commits when the buffer fills, the application calls `flushBuffer()`, closes the writer/output stream, or calls `sendRedirect()`/`sendError()` per API rules. Afterward, modifying status or headers has no effect or throws `IllegalStateException` depending on the method.

Use `setHeader` when a single header value should prevail, such as `Cache-Control`. Use `addHeader` when multiple fields with the same name are valid. A key example is `Set-Cookie`: a response may issue multiple distinct cookies, so use `response.addCookie(cookie)` or add each `Set-Cookie` separately. Never join multiple `Set-Cookie` values with commas, because `Set-Cookie` syntax and `Expires` attributes themselves contain commas.

Never build headers by concatenating untrusted user input. CR (`\r`) and LF (`\n`) characters inside header values can lead to response splitting or header injection if emitted unsanitized. While Tomcat validates headers per version, applications must still sanitize inputs and avoid echoing raw input into header names or values.

## 5. How Do Cookies Work?

Cookies let the server store small pieces of state on the client. The server sends `Set-Cookie` in a response; the browser stores the cookie according to its attributes and browser policies. On matching subsequent requests (matching domain, path, secure context, and other rules), the browser sends cookies back in the `Cookie` request header.

Example server response:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: JSESSIONID=abc123; Path=/shop; Secure; HttpOnly; SameSite=Lax
Content-Type: text/plain

Preferences saved
```

Browser sends matching cookies back on the next request:

```http
GET /shop/orders HTTP/1.1
Host: shop.example.com
Cookie: theme=dark; JSESSIONID=abc123

```

Points to remember:

- `Set-Cookie` is sent from server to client; `Cookie` is sent back by the client.
- Browsers do not echo `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, or `Max-Age` attributes inside the `Cookie` request header.
- Clients can alter or forge cookies. Never trust cookie values without server-side validation, signing, or encryption as designed.
- Browsers enforce cookie size and count limits; never store large payloads or raw secrets in cookies.

Cookies typically hold session identifiers, UI preferences, or opaque tokens. Authoritative business data and access decisions must still be verified server-side.

## 6. Important Cookie Attributes

| Attribute | Meaning | Safe usage |
|---|---|---|
| `Name=Value` | Cookie name and value. | Use clear names; avoid storing raw secrets or personal data directly. |
| `Domain` | Defines which domains may receive the cookie. | Omit for host-only cookies; avoid broadening to parent domains unless required. |
| `Path` | Restricts which URL paths receive the cookie. | Scope to the application path; do not treat `Path` as a strong security boundary. |
| `Expires` | Absolute expiration timestamp. | Use HTTP date format; browsers may clamp per policy. |
| `Max-Age` | Lifetime in seconds. | Positive values set lifetime; `0` or negative values delete the cookie. |
| `Secure` | Sent only over secure connections per browser rules. | Enable for session and sensitive cookies in HTTPS production. |
| `HttpOnly` | Prevents standard JavaScript access via `document.cookie`. | Enable on session identifiers to reduce XSS theft risk. |
| `SameSite` | Controls cookie transmission in cross-site navigation/requests. | Choose `Lax`, `Strict`, or `None` according to login and integration flows. |

Under modern cookie specifications, `Max-Age` takes precedence over `Expires` when both appear. A cookie without an expiration attribute acts as a browser session cookie; this differs from Tomcat's `HttpSession` and does not guarantee deletion immediately when a tab or browser closes.

Omitting `Domain` creates a host-only cookie. Setting `Domain=example.com` exposes the cookie to matching subdomains, widening scope and potentially sending data to applications that do not need it. Set `Domain` only when subdomain sharing is genuinely required.

`Path` controls path-based cookie matching in the browser, but does not isolate applications against same-origin scripts. Applications sharing a host must design cookie names, domains, and paths carefully; never rely on `Path` as a substitute for authentication or authorization.

## 7. Secure, HttpOnly, and SameSite

These three attributes mitigate distinct risks:

- **Secure:** restricts cookie transmission to HTTPS. When TLS terminates at a reverse proxy, configure Tomcat to recognize the original request as secure so cookies and URLs are generated properly. Never disable `Secure` just because the proxy-to-Tomcat hop uses plain HTTP on a private network.
- **HttpOnly:** blocks JavaScript from reading the cookie. It does not stop XSS from issuing authenticated requests on the user's behalf; applications still need XSS and CSRF defenses.
- **SameSite:** restricts browsers from automatically sending cookies on certain cross-site requests. `Strict` provides stronger isolation but can break inbound links from external sites; `Lax` generally allows top-level safe navigations; `None` allows cross-site contexts and modern browsers require it to be paired with `Secure`.

Production session cookie example:

```http
Set-Cookie: JSESSIONID=opaque-value; Path=/shop; Secure; HttpOnly; SameSite=Lax
```

Select `SameSite` based on real flows. Applications using SSO, payment callbacks, or cross-site iframes must test login and callback flows whenever changing policies. `SameSite` is a defense-in-depth CSRF layer, not a replacement for CSRF tokens, `Origin`/`Referer` checks, and server-side authorization.

Some browsers also enforce cookie name prefixes:

- `__Secure-`: cookie must be set from a secure context and carry `Secure`.
- `__Host-`: requires a secure context, `Secure`, `Path=/`, and no `Domain`, binding the cookie strictly to the issuing host.

These prefixes are enforced by browsers per specification; test on target browsers and do not treat them as a replacement for server-side session protection.

## 8. Reading Cookies in a Servlet

The Servlet API provides `getCookies()` to retrieve parsed cookies from a request:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Arrays;

public class PreferenceServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        Cookie[] cookies = request.getCookies();
        String theme = "light";

        if (cookies != null) {
            theme = Arrays.stream(cookies)
                    .filter(cookie -> "theme".equals(cookie.getName()))
                    .map(Cookie::getValue)
                    .findFirst()
                    .orElse("light");
        }

        if (!"dark".equals(theme) && !"light".equals(theme)) {
            theme = "light";
        }

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println("Theme: " + theme);
    }
}
```

`getCookies()` returns `null` when the request carries no valid cookies. Never assume a cookie is present, ordered predictably, or unaltered since the server issued it. Validate cookie names, formats, and allowed values before use.

Do not split the raw `Cookie` header manually when the Servlet API parses cookies for you. Cookie syntax involves escaping and browser-compatibility rules that naive string splitting can misparse relative to container parsing.

## 9. Creating, Updating, and Deleting Cookies

Use `jakarta.servlet.http.Cookie` and `HttpServletResponse.addCookie()` to emit cookies:

```java
Cookie preference = new Cookie("theme", "dark");
preference.setPath("/shop");
preference.setMaxAge(60 * 60 * 24 * 30);
preference.setSecure(true);
preference.setHttpOnly(true);
response.addCookie(preference);
```

Set attributes to match intended scope. A UI preference cookie might omit `HttpOnly` if client-side JavaScript reads it intentionally, whereas session identifiers should set `HttpOnly` in standard web apps. Sensitive cookies need `Secure` and an appropriate `SameSite` policy.

To delete a cookie, emit a cookie with the exact same name, `Domain`, and `Path`, and an expired lifetime:

```java
Cookie expired = new Cookie("theme", "");
expired.setPath("/shop");
expired.setMaxAge(0);
expired.setSecure(true);
expired.setHttpOnly(true);
response.addCookie(expired);
```

If the original cookie specified a `Domain`, deletion must match that exact `Domain`; otherwise the browser keeps the original cookie because its scope differs. Likewise, expiring a cookie at `Path=/` does not delete a cookie of the same name scoped to `Path=/shop`.

The standard `Cookie` API varies across Servlet versions in how attributes are exposed. For `SameSite`, use the mechanism supported by your running Tomcat/Servlet version rather than assuming identical setters across versions.

## 10. Configuring CookieProcessor in Tomcat

Tomcat uses a `CookieProcessor` to parse inbound cookies and format outbound cookies. A standard implementation is `Rfc6265CookieProcessor`. You can configure a default `SameSite` policy for Context cookies via `sameSiteCookies` if supported by your Tomcat version.

Example Context descriptor:

```xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
```

This applies to Tomcat versions supporting the attribute. Common values include `unset`, `none`, `lax`, or `strict`; verify version documentation before deploying. Default `CookieProcessor` settings do not replace explicitly configuring `Secure`, `HttpOnly`, `Path`, and lifetime on sensitive cookies.

Never enable legacy cookie modes or loosen parser rules server-wide just to accommodate one non-standard client without evaluating impact. Cookies are parsed at the container layer before reaching application code, so parser changes can affect multiple Contexts sharing the configuration.

## 11. Cookies and HttpSession: Role of JSESSIONID

`HttpSession` stores user state on the server. Tomcat normally uses the `JSESSIONID` cookie to carry the session identifier from the browser back to the server. The cookie carries only an opaque identifier; actual session attributes live inside the Context's session manager.

Example creating a session:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", "cart-42");
```

On subsequent requests, the browser sends `JSESSIONID` if valid and within scope. Tomcat uses that identifier to look up the Context's session. Sessions are scoped per Context; two separate web applications do not automatically share sessions simply because they run on the same Host.

Upon successful login, rotate the session identifier to prevent session fixation:

```java
HttpSession session = request.getSession(true);
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
```

`changeSessionId()` is available in supporting Servlet versions; check API support for your Tomcat version. On logout, call `session.invalidate()` and expire the cookie with matching `Path`/`Domain` if the browser should stop sending the old identifier. Server-side invalidation is what terminates the session; deleting the cookie client-side alone does not invalidate server state.

Server session timeout and cookie `Max-Age` are separate lifetimes. A cookie still present in the browser does not guarantee the server session is alive; conversely, a server session may still exist even if the browser discarded its cookie and can no longer present the ID.

## 12. URL Rewriting and encodeURL

If a client rejects cookies, the Servlet container can fall back to URL rewriting to embed the session identifier in URLs, typically as `;jsessionid=...`. The Servlet API provides:

- `response.encodeURL(url)` for ordinary URLs.
- `response.encodeRedirectURL(url)` for redirect URLs.

Example:

```java
String next = request.getContextPath() + "/checkout";
String encoded = response.encodeURL(next);
response.getWriter().println(
        "<a href=\"" + encoded + "\">Continue</a>");
```

In real HTML output, properly escape URLs inside attributes to prevent broken markup or XSS. URL rewriting can leak session identifiers into browser history, access logs, analytics, bookmarks, screenshots, and `Referer` headers when navigating to external sites. Prefer cookies for session tracking and enable URL rewriting only when compatibility strictly requires it.

Never manually append `;jsessionid=` to URLs. Use the Servlet encode APIs so the container decides whether URL rewriting is needed. When cookies work, containers normally omit session IDs from URLs.

## 13. What Is an HTTP Redirect?

A redirect is a response telling the client to send a new request to a different URI. The server returns a redirect status code and a `Location` header; the browser or HTTP client decides whether to follow the new target automatically.

Example:

```http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store
Content-Length: 0
```

A redirect is a complete HTTP response. Upon receiving it, the browser usually issues a brand-new request to the `Location` URI. This differs from `RequestDispatcher.forward()`, which executes internally on the server without asking the browser to make a new request.

## 14. Redirect Status Codes and Method Semantics

| Status | Meaning | Typical method behavior |
|---|---|---|
| `301 Moved Permanently` | Resource moved permanently. | Legacy clients may switch POST to GET; verify before redirecting write requests. |
| `302 Found` | Temporary redirect. | Many browsers historically switch POST to GET; avoid if method must be preserved. |
| `303 See Other` | Client should fetch another URI to retrieve the result. | Normally switches to GET (or HEAD if original was HEAD). |
| `307 Temporary Redirect` | Temporary redirect. | Preserves HTTP method and body. |
| `308 Permanent Redirect` | Permanent redirect. | Preserves HTTP method and body. |

For form POSTs, the Post/Redirect/Get pattern typically uses `303 See Other`: the server processes the POST and redirects the browser to a result page with GET so refreshing the result page does not resubmit the POST form.

To preserve method and body across a redirect, use `307` or `308` and confirm client support. For requests carrying large bodies or non-idempotent operations, account for clients re-sending bodies and potential side effects. Permanent redirects can also be cached aggressively; never use `301`/`308` for temporary redirects.

## 15. Issuing Redirects with HttpServletResponse

`sendRedirect()` is the standard method for issuing redirects from a Servlet:

```java
String target = request.getContextPath() + "/login";
response.sendRedirect(response.encodeRedirectURL(target));
```

`sendRedirect(String)` emits a temporary redirect (typically `302 Found`), sets `Location`, and commits the response, clearing any prior buffered response per Servlet contract. Afterward, do not continue writing content as if the response were an ordinary HTML page.

If you need a specific status code, set the status and `Location` header prior to commit:

```java
String target = response.encodeRedirectURL(
        request.getContextPath() + "/orders/confirmation");

response.setStatus(HttpServletResponse.SC_SEE_OTHER);
response.setHeader("Location", target);
response.setHeader("Cache-Control", "no-store");
```

This example issues a `303` redirect. Ensure `target` is a valid URI built from controlled paths. If redirecting to an external URL, validate scheme and host against an allowlist to prevent open redirects. Never append unvalidated client query parameters directly into `Location`.

When supporting URL rewriting for sessions, `encodeRedirectURL()` lets the container append session identifiers only when needed. Never craft `Location` with manual `jsessionid` strings.

## 16. How Do Forward, Redirect, and sendError Differ?

| Mechanism | New request from browser? | Browser address bar URL | Use cases |
|---|---|---|---|
| `RequestDispatcher.forward()` | No | Keeps original URL | Internal server dispatch to another Servlet/JSP. |
| `HttpServletResponse.sendRedirect()` | Yes, browser sends new request | Updates to `Location` | Page navigation, Post/Redirect/Get, login redirects. |
| `HttpServletResponse.sendError()` | Not necessarily | Keeps original URL | Signals HTTP error and delegates to container/error pages. |

`forward()` preserves the server-side request and response, sharing request attributes. A redirect initiates a separate request cycle so request attributes do not carry over automatically; state needed across a redirect must live in the session or server-side store. Do not use redirects merely to invoke another Servlet inside the same application when `forward()` fits.

## 17. Open Redirects and Protecting the Location Header

An open redirect happens when an application takes a destination URL from client input and redirects to it without validation. Attackers can craft links under your trusted domain that ultimately send victims to phishing or malicious sites.

Unsafe example:

```java
String next = request.getParameter("next");
response.sendRedirect(next);
```

Never pass untrusted input directly to `sendRedirect()`. A safer approach maps a selection key to known internal paths:

```java
String destination = switch (request.getParameter("next")) {
    case "orders" -> request.getContextPath() + "/orders";
    case "profile" -> request.getContextPath() + "/profile";
    default -> request.getContextPath() + "/home";
};

response.sendRedirect(response.encodeRedirectURL(destination));
```

If business rules require redirecting to external URLs, parse the URL and verify scheme, host, and port against an allowlist; never rely on naive prefix checks like `startsWith("https://trusted.example")`, which can be bypassed with crafted subdomains or extra characters. Reject CR/LF characters and malformed URIs. Never embed access tokens, session IDs, or secrets in redirect query strings.

## 18. Reverse Proxies, Forwarded Headers, and HTTPS Redirects

In production, TLS normally terminates at a reverse proxy or load balancer. Clients connect over `https://shop.example.com`, while the proxy may talk to Tomcat over plain HTTP. Unless Tomcat knows the original scheme, the application may believe the request was HTTP and issue redirects to `http://...`, or emit session cookies missing the `Secure` attribute.

Common forwarding headers:

- `Forwarded` (RFC 7239), e.g., `proto=https;host=shop.example.com`.
- `X-Forwarded-Proto`: indicates the client-facing scheme.
- `X-Forwarded-Host`: indicates the original host.
- `X-Forwarded-For`: carries client IP addresses through proxies.

Clients can spoof these headers unless the proxy strips inbound values and sets trusted ones. Tomcat should trust forwarded headers only from internal/trusted proxies. Configure `RemoteIpValve` to update remote address, scheme, secure flag, and server name from validated proxy headers.

Illustrative `server.xml` snippet:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Valve
        className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10\.20\.0\.\d+"
        remoteIpHeader="x-forwarded-for"
        protocolHeader="x-forwarded-proto"
        hostHeader="x-forwarded-host" />

    <Host name="shop.example.com" appBase="webapps" />
</Engine>
```

The IP regex is illustrative; replace it with your real proxy CIDR/IP range. Configure the proxy to overwrite client-supplied forwarding headers before proxying. Otherwise, attackers can spoof scheme, host, or IP to corrupt redirects, absolute URLs, cookies, and logs.

After configuring, verify `request.getScheme()`, `request.isSecure()`, `request.getServerName()`, and `request.getServerPort()` inside the application. Never hardcode overrides for those values inside individual Servlets to compensate for a broken proxy trust configuration.

## 19. Cookies, Caching, and Redirects

Redirects and cookies often work together during authentication. For example, upon login, the server rotates the session ID, emits a new session cookie, and redirects to the account dashboard. The browser stores the cookie from the redirect response and sends it on the subsequent request if attributes match.

For sensitive flows, login and redirect responses should carry strict caching headers, typically `Cache-Control: no-store`. Never allow shared caches to store private responses or unintended `Set-Cookie` headers. When responses vary by headers such as `Accept-Language`, include `Vary: Accept-Language` so caches do not serve the wrong representation.

Redirects do not erase old cookies. On logout, invalidate the server session and emit an expired `Set-Cookie` matching the exact name, `Domain`, and `Path`. If redirecting across different domains, browsers will not send the first domain's cookies to the new domain; never pass session IDs in query strings to work around cross-domain cookie boundaries.

## 20. Header and Cookie Limits in Tomcat

Cookies travel inside request headers, so they count toward the Connector's request header size limits. Oversized cookies or too many cookies can push a request past limits and cause Tomcat or a proxy to reject it before any Servlet runs.

Common configuration attributes:

| Attribute | Meaning |
|---|---|
| `maxHttpRequestHeaderSize` | Caps combined request line and request header bytes in supported versions. |
| `maxHeaderCount` | Caps the number of accepted headers. |
| `maxCookieCount` | Caps the number of parsed cookies; configured on `CookieProcessor` in supported versions. |

Illustrative Connector example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHeaderCount="100" />
```

Never raise limits merely to accommodate bloated cookies stuffed with client-side session state. Keep cookies small with minimal identifiers or preferences, keeping business state on the server. Also verify matching limits at your CDN, reverse proxy, load balancer, and browsers, since requests must pass every tier.

## 21. Common Errors and Investigation Guide

| Symptom | Possible cause | What to check |
|---|---|---|
| Users repeatedly logged out | Session cookie not sent, wrong `Path`/`Domain`, `Secure` mismatch behind TLS proxy, or session expired. | Inspect `Set-Cookie`, request `Cookie`, scheme seen by Tomcat, and session timeout. |
| Cookie set yet browser ignores it | `Domain`/`Path` mismatch, `SameSite=None` missing `Secure`, third-party cookie blocking, or proxy altered response. | Inspect browser DevTools and actual response received by client. |
| JavaScript cannot read cookie | Cookie has `HttpOnly`. | Expected behavior for session cookies; use a server API rather than weakening protection. |
| Cookie sent to unintended subdomains | Overly broad `Domain` attribute. | Switch to host-only cookies if subdomain sharing is unnecessary. |
| Session remains active after logout | Cookie deleted without server session invalidation, or wrong `Path`/`Domain` on deletion. | Call `session.invalidate()` and expire cookie with identical scope. |
| Redirect goes to HTTP after HTTPS login | Tomcat unaware of original scheme due to TLS termination at proxy or untrusted forwarded headers. | Check `RemoteIpValve`, proxy headers, and `request.isSecure()`. |
| POST changes to GET after redirect | Used `301`/`302` and client applied legacy behavior. | Use `303` for Post/Redirect/Get or `307`/`308` to keep method/body. |
| Redirect jumps to arbitrary external domain | Destination read directly from client input. | Enforce destination allowlist and block open redirects. |
| Request returns 400 as cookies grow | Total request headers exceed Tomcat or proxy cap. | Measure `Cookie` header size, trim cookie payload, and compare tier limits. |
| Multiple `Set-Cookie` headers collapse to the last one | Code called `setHeader` repeatedly for the same header name. | Use `addCookie()` or `addHeader("Set-Cookie", ...)` per cookie. |

When debugging cookies, inspect `Set-Cookie` on the response and `Cookie` on the next request in the browser. When debugging redirects, inspect status code, `Location`, the scheme/host observed by Tomcat, and the follow-up request after redirect. Server logs often redact cookies intentionally to protect sensitive data.

## 22. Production Deployment Checklist

- Read request headers via the Servlet API and validate all client-supplied values.
- Use `setHeader` and `addHeader` appropriately; never fold multiple `Set-Cookie` values with commas.
- Set content type, charset, and caching headers before response commit.
- Keep cookies small; never store business payloads or raw secrets client-side.
- Enable `Secure` and `HttpOnly` on session cookies; choose `SameSite` to match real auth flows.
- Scope `Domain` and `Path` strictly as needed; never treat them as security boundaries.
- Rotate session IDs after login; invalidate sessions on logout.
- Delete cookies with matching name, `Domain`, and `Path`; distinguish cookie lifetime from server session timeout.
- Use `encodeURL`/`encodeRedirectURL` if URL rewriting is needed; prefer cookie-based sessions.
- Choose redirect status codes by semantics: `303` for Post/Redirect/Get, `307`/`308` to preserve method/body.
- Never redirect to client-supplied URLs without allowlist validation.
- Accept forwarded headers only from trusted proxies and ensure proxies overwrite client-sent values.
- Align header/cookie limits across Tomcat, proxies, load balancers, and browsers.
- Never log session IDs, access tokens, or sensitive cookies.
- Test login, logout, SSO, callbacks, HTTPS redirects, and third-party cookie blocking.

Cookies, headers, and redirects work together to maintain client state, carry metadata, and navigate between HTTP resources. By using the Servlet API properly, scoping cookies tightly, protecting sessions, picking accurate redirect statuses, and enforcing proxy trust boundaries, Tomcat applications handle HTTP flows consistently and securely.
