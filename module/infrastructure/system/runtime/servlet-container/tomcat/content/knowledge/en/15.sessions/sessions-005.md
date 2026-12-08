# URL Rewriting and Session ID Exposure Risks

When a user visits a Java web application on Apache Tomcat, HTTP does not automatically remember the user across requests. Tomcat uses `HttpSession` paired with a **session identifier** to bind requests to the same session. The common approach is sending the session ID in a `JSESSIONID` cookie. However, Jakarta Servlet also supports **URL rewriting**: if URL-based session tracking is enabled, the application can embed the session ID directly into link paths or redirect URLs.

A URL carrying a session ID acts as a **bearer credential**: anyone who obtains a still-valid session ID accepted by the container can send requests carrying that ID to use the same session. The risk is especially severe when URLs appear in logs, browser history, bookmarks, analytics tools, proxies, screenshots, or the `Referer` header. HTTPS protects the transport channel but does not erase copies of URLs stored across those systems.

This lesson belongs to the **Sessions** chapter of the Apache Tomcat operations module. Its goal is to understand URL rewriting accurately in Servlet, the conditions that produce `;jsessionid=...`, how to eliminate this mechanism when cookies are usable, and how to verify the entire Tomcat–reverse proxy–application chain before going to production.

## 1. What Is URL Rewriting in Session Management?

"URL rewriting" has multiple meanings in web infrastructure. Nginx can rewrite a path before forwarding to a backend; routers can transform routes; applications can generate friendly URLs. **URL rewriting for session tracking** is a specific Servlet mechanism in which the session ID is appended as a **path parameter** to the URL.

Illustrative examples, not real session IDs:

~~~text
Without session ID:
https://shop.example.test/orders/cart

With URL session tracking:
https://shop.example.test/orders/cart;jsessionid=REDACTED_SESSION_ID

With normal query parameters:
https://shop.example.test/orders/cart;jsessionid=REDACTED_SESSION_ID?view=compact
~~~

Key distinctions:

- `;jsessionid=...` is a **path parameter**, appearing before the query string `?view=compact`.
- `?jsessionid=...` is a query parameter; it is **not the standard URL session tracking format** specified by Jakarta Servlet.
- `#fragment` at the end of a URL is handled by the browser; it is not where Servlet places session IDs.
- `JSESSIONID` is the standard default cookie name; when written into a URL, the standard path parameter name is `jsessionid`.
- If an application customizes the session cookie name, the URI parameter naming rule may vary according to the Servlet specification and container configuration.

A URL containing `;jsessionid=...` can allow another party to impersonate the session while the ID remains valid. Therefore, never treat such a URL as an ordinary shareable link.

### 1.1. How Do Cookie Tracking and URL Tracking Differ?

| Criterion | Cookie tracking | URL rewriting tracking |
|---|---|---|
| Transport channel | `Cookie` header of HTTP request | URL path |
| Illustration | `Cookie: JSESSIONID=...` | `/cart;jsessionid=...` |
| Appears in address bar? | Normally no | Yes, if the user follows a rewritten URL |
| Can leak into bookmarks/copied links? | Not via ordinary URLs | Yes |
| Can leak into access logs recording URIs? | Cookie is not in the URI; logs may still record headers if configured | Yes |
| Supports `HttpOnly`/`SameSite`/`Secure`? | Cookie attributes can be configured | No equivalent cookie attributes exist for path tokens |
| When client rejects cookies | Cannot maintain session via cookies | Can use URL if container/application permits |
| Recommendation for web login sessions | Prefer `COOKIE` | Avoid when cookies are suitable |

Cookies carry their own risks if exposed, stolen via XSS/compromised devices, sent over plain HTTP, or misconfigured. The advantage of cookie tracking is separating the ID from URLs that tend to propagate widely.

## 2. How Does URL Rewriting Work in Servlet?

The container and the application cooperate to place the ID into URLs when required. The container manages the ID, while **the application must generate links/redirects through the appropriate APIs** for URL tracking to operate.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat / Servlet
    participant A as Application
    B->>T: GET /shop/cart (no session cookie yet)
    T->>A: Dispatch request
    A->>T: request.getSession()
    T-->>A: HttpSession with new ID
    A->>T: response.encodeURL("/shop/checkout")
    T-->>A: URL potentially carrying ;jsessionid=...
    T-->>B: HTML link and/or Set-Cookie
    B->>T: GET rewritten URL or request with Cookie
    T-->>A: Look up session via enabled tracking mode
~~~

This is a conceptual flow: Tomcat inserts the ID only if it determines URL encoding is necessary and URL session tracking is enabled. Simply having an `HttpSession` does not force every URL to be rewritten.

### 2.1. HttpServletResponse.encodeURL

API:

~~~java
String encoded = response.encodeURL(url);
~~~

`encodeURL(String)` may return the URL with a session ID appended or return the URL unchanged if URL tracking is unnecessary or disabled. The Servlet specification lets the container decide whether to rewrite based on tracking modes and request metadata.

Example for a **lab with URL tracking enabled**:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/demo-link")
public class DemoLinkServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {

        request.getSession(true); // Demonstrates session creation in a lab only.

        String target = request.getContextPath() + "/next";
        String encoded = response.encodeURL(target);

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(encoded);
    }
}
~~~

If the tracking mode is `COOKIE` only, `encodeURL` will not insert the ID for URL-based session tracking. Otherwise, depending on how Tomcat evaluates cookies from the client, you may see `;jsessionid=...` in the output.

**Never deploy this demo endpoint in production**: it intentionally outputs the encoded result to illustrate the mechanism, and could expose real IDs if URL tracking is enabled.

### 2.2. HttpServletResponse.encodeRedirectURL

Redirects have a dedicated API:

~~~java
String redirectUrl = request.getContextPath() + "/checkout";
response.sendRedirect(response.encodeRedirectURL(redirectUrl));
~~~

`encodeRedirectURL(String)` is meant for URLs passed to `sendRedirect`. Its decision rules for rewriting can differ from `encodeURL` because redirect conditions differ from HTML links.

Do not use `encodeURL` in place of `encodeRedirectURL` simply because both returned the same output in one test. When only cookies are permitted, neither needs to place a session ID in the path.

### 2.3. Applications Can Accidentally Output Encoded URLs in Many Places

URLs produced by `encodeURL` can end up in:

- Link `href` attributes.
- Form `action` attributes.
- Resource URLs in HTML.
- JSON payloads if the backend renders links.
- `Location` headers in redirects.
- Emails, notifications, or URLs reused later.

**Never call `encodeURL` on third-party URLs or manually append `;jsessionid=...` to URLs.** In intentionally `COOKIE`-only environments, verify that frameworks and templates are not independently rewriting links or appending session IDs.

## 3. When Does Tomcat Use URL Session Tracking?

There are three separate factors:

1. Whether a session exists.
2. Which tracking modes are enabled for the Context.
3. Whether the client sent a valid session cookie or the container can verify cookie support.

Not every cookie-less request results in rewritten URLs. Conversely, a browser's **very first request** can still receive rewritten links if the application calls `encodeURL` under a config permitting URL tracking, because the container has no proof yet that the client will return cookies on the next request.

An older application might call `encodeURL` on every link to support clients without cookies. That was a reasonable choice historically, yet it creates an exposure surface today.

### 3.1. SessionTrackingMode Options

Jakarta Servlet defines:

| Tracking mode | Meaning | Remarks |
|---|---|---|
| `COOKIE` | Track sessions via HTTP cookies | Primary choice for modern web applications |
| `URL` | Track sessions via path parameter | Carries session ID leakage risks |
| `SSL` | Track via SSL session | Less common mechanism; depends on container/connector support |

Just because a mode is defined by the Servlet API does not mean every combination of modes makes sense or is supported in your runtime. Configure according to the specification and verify against your actual Tomcat version.

### 3.2. Configuring COOKIE-Only in web.xml

This is the preferred way to eliminate URL-based session tracking:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <session-config>
        <session-timeout>20</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

</web-app>
~~~

This example is for Tomcat 10.1 / Jakarta Servlet 6.0 on an application accessed over HTTPS. When only `COOKIE` is enabled, browsers that reject cookies cannot keep a session by embedding the ID in URLs. This aligns with session protection policy; the application should prompt the user to enable cookies rather than silently downgrading security.

`<session-timeout>20</session-timeout>` is the session inactivity timeout in minutes in the example. It does not mean every session expires strictly 20 minutes after login: timeout depends on access activity and application policy.

### 3.3. Configuring via ServletContext at Startup

Applications can also select the mode programmatically during Context initialization:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.SessionTrackingMode;
import jakarta.servlet.annotation.WebListener;

import java.util.EnumSet;

@WebListener
public class SessionTrackingListener implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext().setSessionTrackingModes(
            EnumSet.of(SessionTrackingMode.COOKIE)
        );
    }
}
~~~

`setSessionTrackingModes` must be called during the phase permitted by the Servlet specification and by a listener authorized to configure it. Calling it too late can throw `IllegalStateException`; improperly registered listeners may trigger `UnsupportedOperationException`. Pick **one authoritative configuration source**, preferring descriptors if your organization manages this policy centrally.

### 3.4. Warnings About Legacy Tomcat Configurations

In modern Tomcat:

- The Context attribute `cookies="false"` **disables cookies**, forcing the app to rely on URL rewriting to maintain sessions. Never use this attribute to prevent session ID leakage.
- The Context attribute `disableURLRewriting` from very old Tomcat versions was **removed in Tomcat 7**. Use `session-config/tracking-mode` in `web.xml` or organization-controlled `$CATALINA_BASE/conf/web.xml` configuration.
- Do not assume merely omitting `encodeURL` in one servlet disables all URL tracking: frameworks, JSP tags, or other routes may still invoke it.
- Verify the effective configuration after deployment because Context descriptors, global `web.xml`, and deployment metadata can vary across servers.

## 4. Through Which Channels Do Session IDs Leak?

According to the Jakarta Servlet specification, URL session tracking places IDs anywhere URLs are recorded, such as logs, bookmarks, `Referer` headers, cached HTML, and the address bar.

| Channel | Specific Scenario | Consequence |
|---|---|---|
| Address bar | User visits `/profile;jsessionid=...` | Nearby observers, screenshots, or screen sharing can expose it |
| Browser history | Browser records full URL | ID persists in history, sync, or backups |
| Bookmarks | User bookmarks current URL | Link carrying session ID can be shared with others |
| Access logs | Proxy/Tomcat logs request URI or request line | Staff or apps reading logs can see the ID |
| APM/tracing | Span attribute `http.url` or raw target | ID propagates into observability platforms |
| Analytics | Scripts send current URL | ID may reach external analytics vendors |
| `Referer` | Page navigates or loads cross-origin resources | Current URL may be shared depending on `Referrer-Policy` |
| Redirect `Location` | Backend returns encoded URL | ID appears in response headers, proxy logs, and target URL |
| Cached HTML | Link with `;jsessionid` inside cached page | Other users may receive URLs from a prior session |
| Clipboard/chat/email | Copying link directly | ID is passed to recipients or link-scanning bots |

Severity depends on whether the ID remains valid, whether the app still accepts URL-based sessions, login/role policies, and remaining session lifetime. Never downplay the risk simply because the token has high entropy: entropy prevents guessing an ID, not **leaking an already-issued ID**.

### 4.1. Leakage via Referer

~~~mermaid
sequenceDiagram
    participant U as User browser
    participant T as Tomcat: shop.example.test
    participant X as External website/service

    U->>T: GET /account;jsessionid=REDACTED
    T-->>U: Page containing outbound links/resources
    U->>X: Request to different origin
    Note over U,X: Depending on Referrer-Policy and browser, Referer may contain source URL
    X-->>U: Response
~~~

Not every browser sends the full URL cross-origin; the value depends on active referrer policy. A mitigation such as `Referrer-Policy: no-referrer` reduces leakage through this header, yet **does not address history, bookmarks, logs, or IDs inside HTML**.

### 4.2. HTTPS Does Not Solve IDs Embedded in URLs

HTTPS encrypts traffic between TLS termination points. Once a proxy, gateway, or application decrypts the request, the URL can still be logged or forwarded to monitoring tools.

A `Secure` flag on a cookie does not secure a URL session ID either; that flag governs only how browsers transmit **cookies**.

## 5. Session Hijacking and Session Fixation: Similarities and Differences

### 5.1. Session Hijacking via a Leaked ID

Simple scenario:

1. A user logs in and holds a valid session.
2. The application emits a URL containing `;jsessionid=REDACTED`.
3. The URL is stored somewhere another party can read.
4. That party uses the URL while the session remains valid.
5. If Tomcat still accepts URL tracking and no extra controls block it, the request attaches to the user's session.

A session ID is a sensitive credential. It is not a password, yet it can grant access to an active authenticated state. A leaked token must be handled with the same urgency as a compromised session credential.

### 5.2. Session Fixation

Session fixation occurs when an attacker forces a victim to use **a session ID known to the attacker**, and that session is later elevated when the victim logs in without the ID changing.

URL rewriting makes sending a fixed ID in a link especially intuitive. Still, actual exploitability depends on whether the container accepts pre-created IDs and whether the application rotates the session ID on login.

**Essential countermeasure:** rotate the session ID upon successful authentication or privilege escalation, for example with `HttpServletRequest.changeSessionId()`.

### 5.3. Distinguishing from CSRF and XSS

- **Hijacking:** another party obtains the ID to use the session.
- **Fixation:** another party knows/plants the ID prior to privilege elevation.
- **CSRF:** the victim's browser automatically sends a request carrying authentication cookies to the server via an attacker-triggered action.
- **XSS:** untrusted script executes in the application's origin; it can act on behalf of the user and, depending on defenses, exfiltrate data.

`SameSite` cookies and anti-CSRF tokens help mitigate CSRF, yet do not replace removing IDs from URLs. `HttpOnly` prevents scripts from reading cookies directly, yet does not protect an ID placed into page links or the DOM.

### 5.4. Do Not Use IP/User-Agent as Primary Protection

Binding sessions strictly to IP addresses frequently logs out mobile, NAT, or proxy users; IPs also do not prove identity. User-Agents can be identical or spoofed. Such signals can inform risk scoring, but cannot replace session secrets, cookie protection, and session rotation.

## 6. Primary Prevention: Use COOKIE Tracking Exclusively

The most effective way to prevent leakage via `;jsessionid=...` is **never letting session IDs appear in URLs in the first place**.

Practical recommendations:

1. Configure `<tracking-mode>COOKIE</tracking-mode>` at the web application level.
2. Enable HTTPS across the entire login flow and all session-bearing requests.
3. Set `HttpOnly` and `Secure` on session cookies.
4. Choose `SameSite` based on real authentication and cross-site flows.
5. Rotate the session ID after login and privilege elevation.
6. Set appropriate timeouts and truly invalidate sessions on logout.
7. Verify no links, form actions, or redirects contain session IDs.
8. Minimize credential logging and never send sensitive URLs to analytics.

### 6.1. Should URL Rewriting Be Disabled Server-Wide?

If all hosted apps accept a `COOKIE`-only policy, you can standardize it in `$CATALINA_BASE/conf/web.xml` or Tomcat's matching deployment policy, then verify which policy each Context receives.

Keep in mind:

- Do not blindly alter global config if a legacy application genuinely requires URL tracking.
- Per-application config and container policy must be verified together.
- Switching to `COOKIE`-only means users blocking cookies can no longer maintain sessions as before.
- Changing global Tomcat config requires checking impact across every Context on the instance.

Good governance sets the policy inside the artifact, verifies it automatically, and uses infrastructure rules to catch misconfigured apps.

### 6.2. When an Application Does Not Need a Session

Do not call `getSession(true)` by default on every endpoint. On stateless endpoints, use `getSession(false)` when only checking whether a session already exists:

~~~java
HttpSession session = request.getSession(false);

if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}
~~~

Avoid creating sessions for resources that do not need state: it adds state overhead and can generate tokens on unnecessary responses.

## 7. Hardening Session Cookies Under COOKIE-Only

Cookie tracking must be properly protected. Typical attributes:

| Attribute | Effect | Notes |
|---|---|---|
| `Secure` | Browser sends cookie only over HTTPS | Requires TLS and proxy/Tomcat config reflecting accurate request scheme |
| `HttpOnly` | JavaScript cannot read cookie via standard APIs | Does not stop XSS from sending requests on the user's behalf |
| `SameSite=Lax` | Blocks most inappropriate cross-site requests | Permits certain safe top-level navigations; does not replace CSRF protection |
| `SameSite=Strict` | Stricter cross-site restriction | Can disrupt logins/navigations arriving from other sites |
| `SameSite=None` | Allows cross-site cookies | Modern browsers require `Secure`; use only when business flows require it |
| `Path` | Restricts paths receiving cookie | Scope to Context; avoid unintended broad sharing |
| `Domain` | Controls host scope | Prefer host-only unless subdomain sharing is required |

### 7.1. Tomcat CookieProcessor and SameSite

In Tomcat 10.1, `Rfc6265CookieProcessor` can be configured inside `Context`:

~~~xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

This is a **fragment** of a Context descriptor, not a complete file to overwrite blindly. `sameSiteCookies` supports values like `unset`, `none`, `lax`, and `strict`; choose based on SSO contracts, embedded apps, or cross-origin flows.

Do not set `SameSite=None` merely to stop users from having to log in again if no genuine cross-site flow exists.

### 7.2. TLS Configuration Behind a Reverse Proxy

If TLS terminates at ingress and forwards internal HTTP to Tomcat, the app may perceive a different scheme than the client's HTTPS. Inspect Connector/proxy configuration, `RemoteIpValve` if used, forwarded headers, and trust boundaries.

Never trust `X-Forwarded-Proto` supplied by Internet clients. Accept forwarded metadata only from trusted reverse proxies. Verify that live `Set-Cookie` responses include `Secure` and do not appear over public plain HTTP endpoints.

### 7.3. Do Not Hardcode JSESSIONID in Ways That Break Environments

The default cookie is usually `JSESSIONID`, yet an application or Context may configure another name. Filters, log redactors, or monitoring tools should consult effective configuration when identifying session IDs rather than assuming every environment uses one name.

## 8. Rotation, Timeout, and Logout

Changing the ID transport channel is not enough. You must also protect the session lifecycle.

### 8.1. Rotating Session IDs After Login

Example:

~~~java
HttpSession session = request.getSession(true);

// After verifying user credentials successfully:
request.changeSessionId();
session.setAttribute("authenticatedUser", authenticatedUser);
~~~

`changeSessionId()` rotates the current session's ID without necessarily wiping all attributes. This mitigates fixation risks when the pre-login ID was known.

In applications using security frameworks, prefer the framework's built-in session-fixation protection. Do not mix two rotation strategies, which can drop state or create unintended sessions.

### 8.2. Destroying the Session on Logout

~~~java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}

response.sendRedirect(request.getContextPath() + "/login");
~~~

`invalidate()` renders the server-side session invalid. Clearing the browser cookie is helpful UI cleanup, yet **does not replace** server-side invalidation.

### 8.3. Multi-Layered Timeouts

- `HttpSession.setMaxInactiveInterval` or `<session-timeout>`: inactivity timeout.
- Absolute session lifetime: enforced by the app/security framework when required.
- Authentication recheck: sensitive actions may require re-authentication.
- Token rotation/revocation: renders leaked IDs useless once the session is revoked.

Do not rely solely on long timeouts or closing tabs to end sessions. A leaked URL can remain exploitable until its ID is invalidated by runtime policy.

## 9. Links, Forms, Redirects, and External Resources

### 9.1. Manually Constructing URLs with Session IDs Is Wrong

Do not do this:

~~~java
// ANTI-PATTERN: illustrates wrong practice only.
String unsafe = "/orders/checkout;jsessionid=" + session.getId();
response.sendRedirect(unsafe);
~~~

This broadcasts the session ID and bypasses container decision logic. Never place `session.getId()` in URLs, HTML, JavaScript, emails, analytics, or logs.

### 9.2. Avoid Putting Tokens in Shareable Links

Shareable links, invoice download links, email confirmation links, and links to public resources must use dedicated identification/authorization mechanisms. Never rely on `JSESSIONID` in a URL to "stay logged in" when users share links.

If business logic truly requires a one-time link, use a dedicated single-purpose token with a short lifetime, action binding, revocation after use, and secure storage/comparison. A shared token **must never be a full login session ID**.

### 9.3. Redirects and External Origins

If the application redirects to another domain, never embed the application's session ID in the URL. Beyond leakage risks, also guard against open redirects.

For post-login return URLs, accept only validated relative paths or an approved origin allowlist. Never pass a full client-supplied URL straight into `sendRedirect`.

### 9.4. Caching and Referrer-Policy

Responses carrying private data should carry appropriate cache headers, for example:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

`Cache-Control: no-store` instructs caches not to store responses per HTTP rules; `Referrer-Policy: no-referrer` prevents sending the source page URL as a referrer. Both headers are **supplemental mitigations**, not justification to keep issuing session IDs in URLs.

## 10. Reverse Proxies, Load Balancers, and Semicolon Path Parameters

In production, Tomcat typically sits behind Nginx, Apache HTTP Server, an ingress controller, or a service mesh. A URL with `;jsessionid=...` traverses multiple layers.

~~~mermaid
flowchart LR
    A["Browser"] --> B["CDN/WAF"]
    B --> C["Reverse Proxy"]
    C --> D["Tomcat Connector"]
    D --> E["Servlet / HttpSession"]
    B -. "Access / security logs" .-> F["Log pipeline"]
    C -. "Request URI / trace" .-> F
    D -. "Access log / application trace" .-> F
    F --> G["Observability storage"]
~~~

### 10.1. Proxies May Preserve or Alter Semicolons

`;jsessionid` is a path parameter. Proxies, routers, and middleware vary in how they handle semicolons, URL normalization, or encoded paths. If legacy URL tracking remains enabled, test across the **entire request path**, not just directly against Tomcat.

However, avoid "tweaking the proxy to pass URL session IDs better" when cookies are viable. The safer direction is `COOKIE`-only and stripping tokens from all links.

### 10.2. Session Affinity Differs from URL Rewriting

A load balancer can use sticky sessions to route a client to the same Tomcat backend. This **does not require** `;jsessionid` in URLs.

Sticky sessions, session replication, and session persistence concern how session state is located across nodes. URL rewriting concerns **the client transport channel for the session ID**. Configure and test both concerns independently.

Some Tomcat clusters append a route suffix to session IDs when using `jvmRoute`. The suffix does not make the ID any less sensitive, and should not be parsed out in logs as if the rest of the ID were safe to display publicly.

### 10.3. Access Logs and APM

Log formats capturing the request line or request URI risk recording `;jsessionid`. URL/path fields can surface in access logs, CDNs, WAFs, distributed traces, and dashboards.

**Switching from logging the full request line to logging only the path is insufficient**: the path itself can still contain `;jsessionid`. Ensure pipelines redact tokens before storing/shipping logs and do not keep raw copies at another layer.

Avoid placing `getRequestedSessionId()` or `session.getId()` in metric labels or trace attributes. Such dynamic values also cause high-cardinality explosions.

## 11. Detecting Requests Using URL Session IDs

The Servlet API provides methods to inspect the source of a session ID:

~~~java
boolean fromCookie = request.isRequestedSessionIdFromCookie();
boolean fromUrl = request.isRequestedSessionIdFromURL();
String requestedId = request.getRequestedSessionId();
boolean valid = request.isRequestedSessionIdValid();
~~~

Meanings:

| API | Answers the Question |
|---|---|
| `isRequestedSessionIdFromCookie()` | Did the request supply the session ID via a cookie? |
| `isRequestedSessionIdFromURL()` | Did the request supply the ID via URL tracking? |
| `getRequestedSessionId()` | What ID did the client supply? |
| `isRequestedSessionIdValid()` | Does the supplied ID map to a valid session? |

Do not read `getRequestedSessionId()` for metrics or blocking URL tracking; use only the boolean source flags and validity state. Never log raw IDs.

### 11.1. A Filter Blocking Paths Containing ;jsessionid

If application policy is `COOKIE`-only, you can explicitly reject URLs containing session parameters to catch stale links or anomalous traffic:

~~~java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Locale;

@WebFilter(urlPatterns = "/*")
public final class RejectUrlSessionIdFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest httpRequest = (HttpServletRequest) request;
        HttpServletResponse httpResponse = (HttpServletResponse) response;

        String path = httpRequest.getRequestURI()
                .toLowerCase(Locale.ROOT);

        if (httpRequest.isRequestedSessionIdFromURL()
                || path.contains(";jsessionid=")) {
            httpResponse.sendError(
                HttpServletResponse.SC_BAD_REQUEST,
                "URL-based session tracking is not supported"
            );
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

Limitations of this example:

- The filter assumes the default parameter name `jsessionid` and expects the request path still retains that pattern.
- Containers or proxies may parse or normalize the path before the Filter sees the request.
- If the app uses a custom session parameter name, update the check accordingly.
- A reject rule could break applications using legitimate path parameters; test thoroughly on staging.
- A Filter is defense-in-depth; **configuring `tracking-mode COOKIE` remains the primary control**.

Status `400` illustrates policy non-compliance. Some systems may prefer `403` depending on API contracts. Never redirect back to a URL carrying the same old ID, as that merely moves the leak elsewhere.

### 11.2. Observing Without Storing IDs

Count rejected requests using a metric such as:

~~~text
session_tracking_rejected_total{source="url",route="orders"} 18
~~~

Never add session IDs, raw URLs, emails, customer IDs, or query strings as labels. Event logs should record violation type, general route, request correlation ID, and timestamp, redacting any token before persistence.

## 12. Preventing Leakage in Logs and Tracing

Even after disabling URL rewriting, logs may still encounter legacy URLs sent by bookmarks or bots. Protect the observability layer accordingly.

### 12.1. Fields to Audit

- HTTP request target / raw request line.
- `request.getRequestURI()` and `request.getRequestURL()`.
- `Referer` and `Location` headers.
- HTTP tracing attributes such as `url.full`, `http.target`, or APM-specific field names.
- Web server access logs and WAF events.
- Error reports with attached URLs.
- Query strings, request bodies, or `Cookie` headers if application logs record raw requests.

### 12.2. Pattern-Based Redaction

Illustrative pattern to mask default-format session IDs in URLs:

~~~text
(?i);jsessionid=[^/?#;]*

Replace with:
;jsessionid=[REDACTED]
~~~

This regex is illustrative only; if values contain encoded characters, proxies rename parameters, or custom session parameters exist, broaden the rule. Avoid logging raw IDs while debugging regex rules.

### 12.3. Defense in Depth

Sound implementation steps:

1. Prevent applications from generating tokens in URLs.
2. Omit sensitive fields from logs whenever possible.
3. Redact URLs/headers before shipping to central logging.
4. Restrict log access permissions and retention windows.
5. Inspect real sample logs after deployment using test data.
6. If a real token is ever logged, treat session lifecycle and log access as a security incident.

Do not assume a redacted access log means the CDN, load balancer, or browser never stored the raw URL.

## 13. Migrating a Legacy App from URL Tracking to COOKIE-Only

A legacy application might rely on `response.encodeURL` to support cookie-less browsers, embedded devices, or older clients. Migrating to `COOKIE`-only requires auditing client contracts.

### 13.1. Pre-Change Inventory

Search code and templates for:

- `encodeURL` and `encodeRedirectURL`.
- Manually concatenated `;jsessionid=`.
- JSP tags/framework helpers constructing links.
- Post-login, logout, and checkout redirects.
- Test clients passing IDs in paths.
- Kiosks, embedded devices, or integrations configured with cookies disabled.

You do not have to delete every `encodeURL` call immediately upon switching tracking mode: the Servlet API returns the URL unchanged under `COOKIE`-only. However, auditing code that manually appends IDs and all link-generation sites is mandatory.

### 13.2. Alternatives for Cookie-Less Clients

Depending on business needs:

- Web browsers: require essential cookies and communicate clearly.
- API clients: use header-based authentication tokens per API contract with scopes, expiry, revocation, and TLS.
- Server-to-server jobs: use client credentials or mTLS/OAuth as appropriate.
- One-time links: dedicated action-scoped tokens rather than login sessions.
- Legacy devices: evaluate upgrading clients or introducing a proxy managing state safely.

**Never replace `;jsessionid` with `?token=...` or `/token/...`** if that token still grants full session privileges. Changing a token's name or syntax in the URL does not eliminate URL leakage risk.

### 13.3. Safe Rollout Plan

1. Enable `COOKIE`-only on staging.
2. Exercise login, logout, redirects, forms, CSRF, and session timeout flows.
3. Test with cookies enabled; confirm no `;jsessionid` appears.
4. Test with cookies blocked; confirm the app does not emit URL tokens.
5. Verify API/legacy clients continue working via their replacement flows.
6. Verify logs/analytics no longer retain legacy session URLs.
7. Roll out while monitoring session errors and support tickets.
8. Maintain a configuration rollback plan, though never silently re-enable URL tracking if credential leakage has been detected.

## 14. When a Session ID Is Suspected Exposed

A session URL can represent a live sensitive credential. If one surfaces in a ticket, log, analytics, screenshot, or public channel, do not merely mask the string in one place and close the issue.

### 14.1. Incident Response Workflow

1. Identify environment, application, timestamp, and exposure channel.
2. Restrict access and stop further copying/propagation.
3. Verify whether the app accepted URL session IDs at that time.
4. Invalidate the affected session or session group per application/store capabilities.
5. Inspect protected access logs for signs of anomalous session usage.
6. Purge/redact the token across storage systems per policy and assess backups/retention.
7. Update to `COOKIE`-only config or fix URL-generating code.
8. Verify with regression tests and document the incident.

### 14.2. Never Use the Exposed ID Directly During Routine Investigation

Avoid pasting the full URL into chat/tickets or emailing it to colleagues for debugging. Use internal reference IDs, timestamps, redacted routes, and request correlation IDs instead.

If forensics strictly require handling the raw ID, store it in an access-controlled system, limit retention, and rotate/invalidate promptly.

### 14.3. Session Validity Can Span Beyond One Tomcat Instance

With session replication, Redis-backed session stores, sticky sessions, or clustered Tomcat, invalidating on one node is insufficient if synchronization is misconfigured. Verify invalidation propagation across the whole cluster.

On logout or revocation, verify in-memory sessions, session persistence if enabled, and any active security framework session registries.

## 15. Testing URL Tracking with Browsers and HTTP Tools

### 15.1. Testing with Cookies Enabled

In browser Developer Tools:

1. Open the login page over HTTPS.
2. Verify the `Set-Cookie` response for `JSESSIONID` (or custom name).
3. Check `Secure`, `HttpOnly`, `SameSite`, and `Path`.
4. Navigate across pages and inspect the address bar, `href` attributes, `form action`, and redirect `Location` headers.
5. Confirm no session IDs appear in paths/queries/bodies, analytics events, or copied URLs.

**Never screenshot or share real cookie values** in reports. When generating test artifacts, use test sessions and redact IDs.

### 15.2. Testing with Cookies Blocked

Use a dedicated browser profile or block cookies for the test domain:

1. Visit the app starting with no cookies.
2. Attempt login in a lab flow, if permitted.
3. Check whether the app appends `;jsessionid` to links or redirects.
4. Under `COOKIE`-only policy, sessions are expected not to persist when cookies are blocked; the app must handle this gracefully.
5. Do not treat "sessions fail when cookies are blocked" as a bug in the security policy.

### 15.3. Testing with curl and Cookie Jars

Lab example:

~~~bash
# Fetch page and save cookie into a dedicated test file.
curl --silent --show-error \
  --cookie-jar cookies-lab.txt \
  --dump-header headers-lab.txt \
  https://shop.example.test/orders/demo

# Send cookie back on the next request.
curl --silent --show-error \
  --cookie cookies-lab.txt \
  --dump-header headers-next.txt \
  https://shop.example.test/orders/cart
~~~

Cookie jars and header dumps may hold active IDs; **use test accounts/sessions only**, protect them, and delete them after the lab. Never commit these files to Git or paste raw output into tickets.

For cookie-less tests, call endpoints without `--cookie` and without saving a cookie jar, then inspect returned links/redirects. Never put raw session IDs in shell command history.

### 15.4. Testing URLs with a Fake Marker

A lightweight check can send a harmless invalid marker:

~~~bash
curl --path-as-is \
  --dump-header - \
  "https://shop.example.test/orders/cart;jsessionid=INVALID_TEST_MARKER"
~~~

If the app includes a Filter blocking URL session tokens, expect a `400`/`403` response per policy. Even without a Filter, `COOKIE`-only tracking must guarantee the marker cannot recover or attach to a session. **Run only against authorized test environments**; a `404` or `200` alone does not prove session handling is safe without inspecting state/cookies.

## 16. Lab: Observing Leaks and Blocking URL Rewriting

This lab compares two distinct configurations on Tomcat 10.1: a legacy URL-tracking setup for observation, and a secure `COOKIE`-only setup for comparison. Use test sessions, never real accounts.

### Step 1. Prepare the Application

Build a small WAR containing:

- `/demo` endpoint creating a test session and returning a link processed with `response.encodeURL`.
- `/redirect` endpoint using `encodeRedirectURL` to redirect to `/next`.
- `/whoami` endpoint returning only session source (`cookie`, `url`, `none`) and ID validity boolean—never returning the raw ID.
- Logout endpoint calling `invalidate()`.

### Step 2. Run in URL Tracking Observation Mode

In the lab environment, enable tracking modes allowing `URL` and `COOKIE` per Servlet/Tomcat support. Never deploy this config to production with real credentials.

Send a request to `/demo` without cookies; observe whether links/redirects append `;jsessionid`. If not, check that a session was created, the URL targets the same Context, and URL tracking is actually enabled.

**Never record real IDs in lab reports.** Replace every value after `;jsessionid=` with `[REDACTED]`.

### Step 3. Inspect Leakage Channels

Observe in the lab environment:

- Address bar and browser history.
- Redirect `Location` in the Network tab.
- Tomcat and reverse proxy access logs.
- HTML/JS containing encoded links.
- APM/tracing if configured.
- `Referer` headers under the active `Referrer-Policy`.

Note where the ID appears without copying the raw value.

### Step 4. Switch to COOKIE-Only

Add to `web.xml`:

~~~xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Redeploy and repeat tests. Confirm `encodeURL`/`encodeRedirectURL` no longer generate `;jsessionid`, valid cookie sessions still work, and browsers blocking cookies receive no URL fallback.

### Step 5. Add the URL Token Rejection Filter

Apply the Filter from Section 11 on staging using a fake marker. Verify:

- Requests with the marker are rejected per policy.
- Normal requests remain unaffected.
- Proxies do not break the Filter's logic.
- Logs never contain full session IDs.

### Step 6. Compare Results

| Scenario | Legacy URL-enabled | COOKIE-only |
|---|---|---|
| Valid cookie present | Records cookie source | Records cookie source |
| No cookie | May receive rewritten links | Emits no token in URL |
| `encodeURL` | May append `;jsessionid` | Does not use URL session tracking |
| Redirect | May contain path token | Contains no path token |
| Copied link | Risks carrying ID | Carries no session ID |
| Access log URI | May record ID | Contains no server-issued ID |
| Cookie-blocking client | Can continue via URL | Must enable cookies or use alternative flow |
| `;jsessionid` request guard | Depends on config | Blocked if Filter enabled |

### Step 7. Acceptance Criteria

The lab passes when learners can demonstrate:

- Why IDs in URLs can expose sessions.
- `encodeURL` and `encodeRedirectURL` serve different contexts.
- `COOKIE`-only eliminates URL token issuance at the tracking layer.
- Cookies carry `Secure` and `HttpOnly` over HTTPS.
- Login rotates the ID and logout invalidates the session.
- Logs/traces do not propagate test tokens.
- Reverse proxy and Tomcat enforce consistent URL policies.

## 17. Common Misconceptions

| Claim | Accurate Assessment |
|---|---|
| "We have HTTPS, so `;jsessionid` in URLs is safe" | False; URLs still land in history, logs, and monitoring systems |
| "`HttpOnly` protects IDs in URLs" | False; `HttpOnly` applies solely to cookies |
| "`SameSite=Lax` stops attackers from using leaked IDs" | No; `SameSite` governs cross-site cookies, not path tokens |
| "Just avoid calling `encodeURL` and we are done" | Insufficient; frameworks and other routes can emit URLs, so lock tracking config too |
| "`cookies=false` disables URL rewriting" | False; Tomcat uses that option to disable cookies, which can push apps onto URLs |
| "Tomcat still has `disableURLRewriting=true` on Context" | Incorrect for modern Tomcat; that old attribute was removed |
| "`;jsessionid` lives in the query string" | False; the Servlet standard uses a path parameter |
| "Renaming `jsessionid` makes URL tokens safe" | False; the underlying flaw is a bearer token in the URL |
| "Clearing the client cookie logs the user out" | False; server-side session invalidation is required |
| "Deleting logs containing the token fixes the leak" | Insufficient; the session may still be active and other copies may exist |

## 18. Production Checklist

### Configuration

- [ ] Application enables `SessionTrackingMode.COOKIE` exclusively.
- [ ] Global `web.xml`/deployment descriptors do not accidentally re-enable URL tracking.
- [ ] `cookies=false` is never used to attempt disabling URL rewriting.
- [ ] Session cookies enforce `Secure` and `HttpOnly`.
- [ ] `SameSite` is selected according to login and cross-site flows.
- [ ] All session traffic traverses HTTPS; proxy forwarding is controlled.
- [ ] Cookie Domain/Path match the Context.

### Application Code

- [ ] Never concatenate `session.getId()` into links, redirects, or payloads.
- [ ] Frameworks/Servlets/JSPs never emit `;jsessionid` under `COOKIE`-only mode.
- [ ] Never create sessions unnecessarily; stateless endpoints use `getSession(false)`.
- [ ] Session ID is rotated after login/privilege change.
- [ ] Logout invalidates the session server-side.
- [ ] CSRF/XSS defenses, open redirect checks, and cache policies are verified.
- [ ] Links containing session IDs are never used as shareable links.

### Infrastructure and Observability

- [ ] Reverse proxies/CDNs/WAFs do not log session IDs inside raw URLs.
- [ ] Access logs/APM/tracing apply redaction or avoid storing sensitive raw URLs.
- [ ] Alerts/signals detect `;jsessionid` arriving at ingress.
- [ ] Caches never reuse HTML containing links from prior sessions.
- [ ] `Referrer-Policy` aligns with sensitive pages.
- [ ] Clustered session stores enforce invalidation and timeouts.
- [ ] Browser tests cover both cookies enabled and cookies blocked.

### Release and Operations

- [ ] `encodeURL` and `encodeRedirectURL` tested on staging.
- [ ] Actual `Location` and `Set-Cookie` headers verified.
- [ ] Smoke tests cover login, logout, redirects, timeouts, and session rotation.
- [ ] Alternative strategy exists for legacy cookie-less clients.
- [ ] Runbook exists for session IDs leaked in logs/tickets.
- [ ] Raw session IDs are never included in bug reports or screenshots.

## 19. Learning Outcomes

After this lesson, learners can:

1. Explain why Servlet supports URL rewriting and recognize `;jsessionid` as a path parameter.
2. Distinguish cookie session tracking from URL session tracking and each mechanism's limitations.
3. Use `encodeURL`/`encodeRedirectURL` appropriately and understand when Tomcat may rewrite.
4. Configure `<tracking-mode>COOKIE</tracking-mode>` on Tomcat 10.1.
5. Identify leakage channels such as logs, browser history, bookmarks, `Referer`, analytics, and cached HTML.
6. Distinguish session hijacking from session fixation, and apply `changeSessionId()` and `invalidate()`.
7. Harden session cookies, TLS, reverse proxies, and log redaction.
8. Test cookie-enabled and cookie-blocked scenarios, block legacy URL tokens, and verify staging behavior.
9. Respond to potentially leaked session IDs with controlled revocation and investigation procedures.

## References

- [Jakarta Servlet 6.0 Specification — Sessions Chapter](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.html): cookies, SSL, URL rewriting, and places where session IDs can leak.
- [Jakarta Servlet 6.0 API — HttpServletResponse](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletresponse): `encodeURL` and `encodeRedirectURL`.
- [Jakarta Servlet 6.0 API — SessionTrackingMode](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/sessiontrackingmode): `COOKIE`, `URL`, and `SSL` modes.
- [Jakarta Servlet 6.0 API — ServletContext](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletcontext): `setSessionTrackingModes` and startup configuration.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `cookies`, `sessionCookieName`, `sessionCookiePath`, and Context options.
- [Apache Tomcat 10.1 — Cookie Processor](https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html): `sameSiteCookies` attribute and cookie parsing.
- [Apache Tomcat — Migration Guide 7](https://tomcat.apache.org/migration-7): note on removal of the `disableURLRewriting` Context attribute.
