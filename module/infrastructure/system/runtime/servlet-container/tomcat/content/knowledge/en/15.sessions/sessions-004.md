# Session Cookies with Secure, HttpOnly, and SameSite

## 1. Lesson Objectives

Apache Tomcat manages working sessions (HTTP sessions) per web application. In the most common approach, the browser stores a cookie containing a session identifier, usually named `JSESSIONID`, and sends this identifier back on subsequent requests. If the session identifier is leaked or used in the wrong context, an attacker can hijack the session even when the user's password was never compromised.

This lesson focuses on the three security attributes protecting session cookies: `Secure`, `HttpOnly`, and `SameSite`. They operate in the browser and must be configured appropriately alongside TLS, context paths, reverse proxies, and the application's authentication architecture.

After this lesson, learners can:

- Distinguish the server-side `HttpSession` object from the session ID stored in a client-side cookie.
- Accurately read `Set-Cookie` and `Cookie` headers and understand the role of `Path`, `Domain`, and `Max-Age` alongside the three security attributes.
- Explain which risk types `Secure`, `HttpOnly`, and `SameSite` prevent, along with each attribute's limitations.
- Choose `SameSite=Strict`, `Lax`, or `None` for a login, navigation, and cross-site integration flow.
- Configure session cookies in `WEB-INF/web.xml`, Tomcat `Context`, and `CookieProcessor` on Tomcat 10.1.
- Understand how HTTPS termination at a reverse proxy affects `request.isSecure()` and the `Secure` flag.
- Create, rotate the ID of, and invalidate sessions safely on login, logout, and privilege elevation.
- Test cookies with DevTools, `curl`, and controlled cross-site scenarios.
- Diagnose why browsers fail to store cookies, lose login after redirects, fail to send cookies in iframes, or why JavaScript cannot read `JSESSIONID`.

Primary examples use Tomcat 10.1, Jakarta Servlet API 6.0, and the `shop.war` application deployed at `/shop`. For Tomcat 9, Servlet classes use the `javax.servlet` namespace instead of `jakarta.servlet`, and configuration options should be cross-checked against the corresponding branch documentation.

## 2. HttpSession and JSESSIONID: Where Does State Live?

HTTP is a request/response protocol. Without an additional identification mechanism, two independent requests cannot determine on their own that they belong to the same user. `HttpSession` is the Servlet mechanism allowing a web application to associate multiple requests with one logical session.

In the cookie-based session model:

1. The client calls an endpoint requiring a session.
2. The application calls `request.getSession()` when creating or retrieving a session.
3. If a new session must be created, Tomcat generates an unpredictable session ID and stores session state in the application's Session Manager.
4. The response can send `Set-Cookie` containing `JSESSIONID` so the browser remembers the ID.
5. The browser sends `Cookie: JSESSIONID=...` on requests matching domain, path, and cookie policies.
6. Tomcat uses the received ID to look up the corresponding `HttpSession`. If no valid session exists, the application must treat the request as having no session or being unauthenticated.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Connector/Context
    participant S as Session Manager
    participant A as Web application
    B->>T: GET /shop/profile
    T->>A: Request without session ID
    A->>S: getSession() if business logic needs it
    S-->>A: New session and random ID
    A-->>T: Response
    T-->>B: Set-Cookie: JSESSIONID=...; Secure; HttpOnly; SameSite=Lax
    B->>T: GET /shop/cart + Cookie: JSESSIONID=...
    T->>S: Look up session by ID
    S-->>T: Matching HttpSession
    T->>A: Process request with session
    A-->>B: Response
~~~

Key takeaway: the cookie typically contains only the session ID, not all `HttpSession` attributes. Data such as `userId`, shopping cart, or authentication state are usually stored on the server in the Session Manager or an external session store depending on architecture. Some frameworks use self-contained token/cookie mechanisms, which must not be confused with Tomcat's standard `HttpSession` cookie.

### 2.1. Example Headers on the Wire

Response after the session is created:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=a1b2c3d4example; Path=/shop; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html;charset=UTF-8
~~~

Subsequent request:

~~~http
GET /shop/orders HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=a1b2c3d4example
~~~

The `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes are directives inside the response's `Set-Cookie`. When the browser sends a subsequent request, the `Cookie` header normally contains only `name=value` pairs; it does not send those flags back. Therefore, you cannot inspect a request's `Cookie` header and conclude which `Secure` or `SameSite` flags were originally issued with the cookie.

The ID `a1b2c3d4example` is illustrative only; never use static, sequential, or predictable values as real session IDs.

### 2.2. Having a Session Does Not Necessarily Mean Logged In

An `HttpSession` can exist before the user logs in—for example, to hold a shopping cart or multi-step wizard state. Having a `JSESSIONID` does not prove a request is authenticated.

The application must verify authentication state and authorization server-side; never grant access merely because a request includes a cookie named `JSESSIONID`. A valid ID belonging to an anonymous session still represents only an anonymous session.

## 3. Components of a Session Cookie

| Attribute | Example | Meaning |
|---|---|---|
| Name | JSESSIONID | Cookie name used by Tomcat or the app to identify the session |
| Value | Unpredictable ID | Lookup key for the session in the Session Manager |
| Path | /shop | URL path scope to which the browser sends the cookie |
| Domain | Omitted | Defaults to host-only, applying strictly to the issuing hostname |
| Secure | Present | Browser sends cookie only over a secure HTTPS channel, with browser-dependent localhost exceptions |
| HttpOnly | Present | Prevents in-page JavaScript from reading the cookie via APIs like `document.cookie` |
| SameSite | Lax | Restricts sending the cookie in cross-site requests per corresponding rules |
| Max-Age/Expires | Omitted | Typically a browser session cookie without an explicit header-defined disk expiration |

These attributes cannot substitute for one another. `Secure` does not hide cookies from JavaScript; `HttpOnly` does not stop the browser from automatically sending cookies; `SameSite` does not encrypt contents; `Path` does not establish an authorization boundary.

### 3.1. Set-Cookie vs. Cookie

`Set-Cookie` is returned by the server to create or update a cookie. `Cookie` is sent by the browser when making qualifying requests. A single response can contain multiple `Set-Cookie` headers. Do not arbitrarily merge `Set-Cookie` headers into one comma-separated header.

A cookie will not be stored if the browser rejects it under its policy—for example, `SameSite=None` without `Secure` on modern browsers, an invalid domain, or blocking by third-party cookie policies.

## 4. Secure: Sending Session IDs Only Over Protected Connections

The `Secure` flag instructs the browser to send the cookie only over connections considered secure, typically HTTPS. When an application serves over the Internet, the session ID must be protected in transit against observation or theft from unencrypted HTTP traffic.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure
~~~

With HTTPS:

~~~text
https://shop.example.com/shop/orders -> Browser can send JSESSIONID
~~~

With plain HTTP:

~~~text
http://shop.example.com/shop/orders -> Browser does not send Secure cookie
~~~

Do not treat the `Secure` flag as a replacement for TLS. Every login page, related redirect, and endpoint handling user data must use HTTPS—not just the first endpoint issuing the cookie.

### 4.1. Secure Does Not Automatically Enable HTTPS

Setting `Secure` on a cookie does not create TLS certificates, does not redirect HTTP to HTTPS, and does not guarantee other requests are secure. If the server still allows users to submit credentials over HTTP, exposure risks remain.

In production, you should:

- Use HTTPS across public user-facing paths.
- Redirect HTTP to HTTPS at the reverse proxy or appropriate application layer before establishing an authenticated session.
- Consider HSTS for hostnames running HTTPS stably, after evaluating subdomains and rollback procedures.
- Never transmit session IDs via URLs, query strings, or access logs.
- Avoid sending sensitive session IDs to unnecessary endpoints or subdomains.

### 4.2. Notes for Local Environments

Some browsers make exceptions for `localhost` when evaluating `Secure` cookies; do not rely on such exceptions for staging/production environments. When testing security, use hostnames and HTTPS matching real configuration.

If an application sets `Secure=true` while a developer accesses `http://127.0.0.1:8080`, the browser may refuse to store or send the cookie as expected. That is the intended result of the security policy, not a Session Manager bug.

## 5. HttpOnly: Reducing the Risk of JavaScript Reading Session IDs

`HttpOnly` keeps the cookie invisible to `document.cookie` and JavaScript APIs capable of reading page cookies. It helps reduce an attacker's ability to extract the session ID through a basic XSS vulnerability.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; HttpOnly
~~~

Suppose JavaScript on the page runs:

~~~javascript
console.log(document.cookie);
~~~

If `JSESSIONID` has `HttpOnly`, the `JSESSIONID` value is omitted from the `document.cookie` string. Other cookies without `HttpOnly` may still appear.

However, `HttpOnly` **does not** stop the browser from automatically attaching `JSESSIONID` to matching requests. A malicious script executing in the same origin can still call `fetch` against the application's endpoints, and the browser may attach the cookie per credentials/`SameSite` rules. Thus `HttpOnly` does not render XSS harmless and does not replace input handling, output escaping, Content Security Policy, or server-side authorization checks.

### 5.1. Default Value on Tomcat

In Tomcat 10.1, `Context` has an attribute `useHttpOnly`, which defaults to `true`. Consequently, session cookies generated by Tomcat normally carry `HttpOnly`. Still, verify the actual response because Tomcat version, Context config, application APIs, custom session handlers, and reverse proxies can alter the output.

If an application explicitly creates another cookie for preferences, the `HttpOnly` flag on the session cookie does not automatically apply to every application cookie. Set appropriate attributes on each cookie according to its purpose.

### 5.2. When Should a Cookie Not Be HttpOnly?

Some cookies holding language or UI preferences may be read by browser-side JavaScript if the design requires it. An authentication session identifier cookie should never need direct JavaScript access; information needed by the frontend should be returned via a protected API instead of reading `JSESSIONID`.

Never disable `HttpOnly` merely so the frontend can "tell whether the user is logged in." The frontend can call `/me` or `/session-status` and render the returned state while the session ID stays out of direct script reach.

## 6. SameSite: Rules for Sending Cookies Across Sites

`SameSite` controls when a browser sends a cookie in a request considered same-site versus cross-site. It is especially important for CSRF risks and flows involving login integrations or embedded applications.

The concept of "site" is not identical to "origin":

- Origin typically distinguishes scheme, hostname, and port.
- Site in modern browsers typically relies on scheme and registrable domain (eTLD+1); subdomains under the same registrable domain can be same-site while being different origins.
- Two pages with the same hostname but different HTTP/HTTPS schemes can be treated as cross-site under schemeful same-site rules.

For example, `https://app.example.com` and `https://api.example.com` are usually same-site yet different origins. Even when `SameSite` permits the cookie, JavaScript making cross-origin API calls remains governed by CORS and `fetch` credentials rules.

### 6.1. Four States to Distinguish

| Setting | Meaning | Common Consequence |
|---|---|---|
| SameSite=Strict | Send cookie only in same-site contexts | Strong cross-site restriction; users following a link from an external site may appear unauthenticated on the first request |
| SameSite=Lax | Send cookie on same-site; may send on top-level cross-site navigations using safe methods like GET | Often balances security and usability for typical web apps |
| SameSite=None | Allow cookie in cross-site contexts per browser policy | Modern browsers typically require `Secure`; still subject to third-party cookie blocking |
| Omitted SameSite | Server specifies no policy | Depends on browser defaults and versions; do not assume identical behavior to explicit `Lax` |

Tomcat's `Rfc6265CookieProcessor` uses the `sameSiteCookies` config values: `unset`, `lax`, `strict`, or `none`. In Tomcat 10.1, the default value for this attribute is `unset`, meaning Tomcat does not automatically add `SameSite` to cookies processed by it unless configured.

### 6.2. SameSite=Strict

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Strict
~~~

If a user is logged into `shop.example.com` and clicks a link from another website pointing to their orders page, the browser may withhold the session cookie on that initial navigation request because of the cross-site context. As a result, the page may appear logged out on initial load.

`Strict` fits cases prioritizing high cross-site restriction after testing real navigation flows. It can create friction for links in emails, search engines, payment gateways, or SSO portals.

### 6.3. SameSite=Lax

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

`Lax` generally sends the cookie on same-site requests and on certain top-level navigations from external sites using safe HTTP methods, typically `GET` when a user clicks a link.

Conversely, a cross-site `POST` form or cross-site `iframe` generally does not receive a `Lax` cookie by default. This provides one layer of CSRF mitigation, not a complete guarantee: `GET` can still carry cookies on top-level navigations, so all state-changing endpoints must adhere to HTTP semantics and enforce proper CSRF defenses.

Browsers may apply default heuristics to cookies omitting `SameSite`. Do not depend on browser compatibility exceptions; specify `SameSite` explicitly when predictable policy is needed.

### 6.4. SameSite=None

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=None
~~~

`None` allows the browser to send the cookie in cross-site contexts when other conditions are met. This cookie must be paired with `Secure` to be accepted by modern browsers. Even with `SameSite=None; Secure`, browsers may still reject the cookie under anti-third-party-tracking policies, privacy modes, third-party cookie blocking, or partitioned cookie rules.

Cases that may require evaluating `None`:

- A web application embedded inside an iframe on another site.
- An application required to support cookie-authenticated cross-site `POST` flows.
- A well-defined cross-domain integration where alternative mechanisms cannot be used.

Do not pick `None` blindly to fix every session-loss bug. Identify why a request is treated as cross-site, whether a cookie is truly needed in that context, and add CSRF protection, `Origin`/`Referer` verification, and other authentication controls.

### 6.5. Scenario Matrix

Assume the browser holds `JSESSIONID` for `https://shop.example.com/shop` with `Path=/shop`, `Secure`, and `HttpOnly`:

| Request Scenario | Strict | Lax | None |
|---|---|---|---|
| User navigates further within the same site | Sent if Path/Domain match | Sent | Sent |
| User clicks a GET link from another website to shop | Typically not sent on initial request | Typically sent as a safe top-level navigation | Can be sent |
| Another website auto-submits a POST to shop | No | No under explicit Lax | Can be sent |
| Shop embedded in an iframe on another website | No | No | Can be sent if browser allows third-party cookies |
| Script from another site calls fetch to shop | No | No in cross-site context | Can be sent only if credentials, CORS, and browser policy allow |

This table illustrates typical `SameSite` rules; actual behavior also depends on domain, path, scheme, cookie state, navigation type, and browser policy. `SameSite` is not a substitute for comprehensive access control.

## 7. SameSite Does Not Replace CSRF Protection

CSRF occurs when an attacker-controlled page causes a victim's browser to send a request to an application where the victim holds an authenticated session. Because the browser attaches cookies automatically, the server can mistake the request for an intentional user action.

`SameSite` helps reduce certain cross-site cases, yet:

- Same-site does not mean same-origin. Another subdomain may be same-site while remaining untrusted.
- Top-level `GET` navigations with `Lax` still carry cookies, so `GET` must never execute payments, deletions, or password changes.
- `SameSite=None` permits cross-site requests with cookies per browser policy, requiring explicit CSRF defense.
- Certain legacy contexts or browser policies behave differently.
- XSS within the application's own origin is not mitigated by `SameSite`.

Controls to combine include:

1. Server-verified anti-CSRF tokens or equivalent framework protections on state-changing requests.
2. `Origin`/`Referer` or Fetch Metadata validation aligned with endpoint policy.
3. Enforcing `GET`/`HEAD` semantics so they never alter critical state.
4. Server-side authentication and authorization on every operation.
5. Strict CORS design, never allowing arbitrary untrusted origins with credentials.

`Secure`, `HttpOnly`, and `SameSite` are complementary layers, not an automatic trio making every request safe.

## 8. Configuring Session Cookies via WEB-INF/web.xml

The Servlet Specification lets applications declare `session-config` in the deployment descriptor. This suits enforcing `Secure` and `HttpOnly` consistently on session cookies for a single web application. Example for Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Shop Web Application</display-name>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <name>JSESSIONID</name>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

</web-app>
~~~

Explanation:

- `session-timeout` is the `HttpSession` timeout, measured in minutes in `web.xml`.
- `cookie-config/name` specifies the session tracking cookie name; `JSESSIONID` is the standard default.
- `cookie-config/http-only` sets the `HttpOnly` attribute.
- `cookie-config/secure` mandates creating session cookies with `Secure`, even if the app receives HTTP at the backend.
- `tracking-mode COOKIE` mandates cookie-based session tracking, avoiding reliance on URL rewriting with session IDs in URLs.

Do not rename `JSESSIONID` or alter `Path` merely for obscurity; security relies on sufficient ID entropy, TLS, cookie attributes, and session controls. If renaming is required by policy, test load balancers, reverse proxies, authentication frameworks, and any components reading that cookie.

### 8.1. SameSite Is Not a Standard cookie-config Element in web.xml

In Tomcat 10.1, the explicit and standard way to configure `SameSite` is `Rfc6265CookieProcessor` inside `Context`, not inventing a custom `same-site` element in `web.xml`.

The following example is **not** valid configuration to copy into the Servlet 6.0 schema:

~~~xml
<!-- Wrong: do not invent this tag inside cookie-config -->
<cookie-config>
    <same-site>Lax</same-site>
</cookie-config>
~~~

Adding XML elements outside the schema can invalidate `web.xml` or cause the container to ignore the setting. Choose attributes explicitly supported by the Servlet API or Tomcat documentation.

### 8.2. Session Timeout Differs from Cookie Lifetime

`session-timeout=30` does not mean the browser deletes the `JSESSIONID` cookie after exactly 30 minutes. Session timeout is computed by the Session Manager from inactivity per server rules; the session ID may stay in the browser after the server session expires.

After session expiration, the browser can continue sending the stale `JSESSIONID`. The server must never treat that ID as an active authenticated session; the application receives a request without a valid `HttpSession` and must handle re-authentication.

Without `Max-Age` or `Expires`, browsers normally treat the cookie as a session cookie, though some browsers restore sessions across restarts via session-restore features. Therefore, never use client-side cookie lifetime as the sole boundary protecting a session.

## 9. Configuring SameSite with Rfc6265CookieProcessor

Tomcat 10.1 uses `Rfc6265CookieProcessor` to parse incoming `Cookie` headers and emit `Set-Cookie` when applications/containers create cookies via standard APIs. A dedicated `CookieProcessor` can be placed inside `Context`.

Example for `SameSite=Lax`:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Example for `SameSite=Strict`:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="strict" />
</Context>
~~~

Example for applications genuinely needing cross-site cookies:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="none" />
</Context>
~~~

When using `none`, ensure the cookie actually carries `Secure` and the entire client flow uses HTTPS; without `Secure`, modern browsers routinely reject `SameSite=None` cookies.

### 9.1. Where to Place Context

Tomcat typically supports external Context descriptors outside the WAR, for example:

~~~text
CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── shop.xml
~~~

Contents of `shop.xml`:

~~~xml
<Context useHttpOnly="true">
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

The descriptor filename `shop.xml` corresponds to Context `/shop` in standard auto-deployment. If the application packages `META-INF/context.xml` and the Host permits embedded Context configs, `CookieProcessor` can also be declared there. However, `copyXML`/`deployXML` policies and environment descriptors determine which file actually takes effect.

Configuring `CookieProcessor` in the shared `CATALINA_BASE/conf/context.xml` affects multiple web applications; prefer per-Context settings when applications require distinct `SameSite` policies.

### 9.2. Values of sameSiteCookies

| Value in Context | Expected `Set-Cookie` Header | Notes |
|---|---|---|
| unset | CookieProcessor adds no `SameSite` | Default per Tomcat 10.1 documentation |
| lax | SameSite=Lax | Usually suitable for typical web apps |
| strict | SameSite=Strict | Requires verifying external-site navigation flows |
| none | SameSite=None | Requires `Secure` and checking third-party cookie restrictions |

`CookieProcessor` applies to cookies written via the matching mechanism by the app/container, not solely `JSESSIONID`. Thus `sameSiteCookies` can affect other business cookies created via `response.addCookie`. If one application needs differing policies across multiple cookies, check your Servlet API version and how the container/framework emits headers so each cookie gets the intended policy.

Do not assume editing `CookieProcessor` automatically adds `Secure` and `HttpOnly` to every cookie. All three attributes must be controlled and verified independently.

### 9.3. Servlet 6.0 Adds an API for Custom Cookie Attributes

Jakarta Servlet 6.0 introduced `SessionCookieConfig.setAttribute` to set arbitrary attributes on the session cookie during application initialization. Illustrative example in a `ServletContextListener`:

~~~java
package com.example.shop;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class SessionCookiePolicy implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        SessionCookieConfig config = event.getServletContext()
                .getSessionCookieConfig();
        config.setHttpOnly(true);
        config.setSecure(true);
        config.setAttribute("SameSite", "Lax");
    }
}
~~~

Continuing the translation of `sessions-004.md` cleanly:

These setters can only be invoked during the `ServletContext` configuration phase before the Context finishes initialization; calling them later can throw `IllegalStateException`. This is a standard Servlet 6.0 API and is unavailable in the same form on older Servlet APIs.

If using both `SessionCookieConfig.setAttribute("SameSite", ...)` and `CookieProcessor.sameSiteCookies`, verify precedence and the actual `Set-Cookie` header emitted on your Tomcat/framework version. Avoid declaring conflicting policies at two layers and guessing which wins.

### 9.4. Configuring HttpOnly at the Tomcat Level

Tomcat's `Context` attribute `useHttpOnly` controls setting `HttpOnly` on session cookies; it defaults to `true`. Example:

~~~xml
<Context useHttpOnly="true" />
~~~

Distinguish `useHttpOnly` from `CookieProcessor.sameSiteCookies` and `cookie-config/secure`. Tomcat does not use a `sessionCookieSecure` attribute as an implicit replacement for Servlet `cookie-config/secure`. To enforce `Secure` session cookies consistently, use `<secure>` in `web.xml` or `SessionCookieConfig.setSecure(true)`, while ensuring genuine HTTPS on the client path.

## 10. Path and Domain: Controlling Session Cookie Scope

`Secure`, `HttpOnly`, and `SameSite` are only part of cookie scoping. Browsers also decide whether to send cookies based on hostname and URL path.

### 10.1. Default Path Matches Context

For application `/shop`, the session cookie normally carries a `Path` matching its Context:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

The browser then sends the cookie to qualifying URLs such as `/shop/orders`. It is not a site-wide `/` cookie by default.

Setting `Path=/` to share broadly lets multiple applications on the same hostname receive the same cookie name, creating session ID collisions and elevated session fixation risks. Tomcat specifically warns against setting `sessionCookiePath="/"` to share session IDs across multiple Contexts.

`Path` does not prevent an untrusted application on the same hostname from accessing cookies in all cases; browsers and apps sharing an origin can influence one another. To isolate untrusted applications, prefer separate hostnames or separate deployment environments.

### 10.2. Host-Only vs. Shared Domain

If `Set-Cookie` omits `Domain`, the cookie is host-only and sent solely to the issuing hostname, such as `shop.example.com`.

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

If the server sets `Domain=example.com`, the cookie may be sent to subdomains meeting browser rules:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Do not widen `Domain` merely for "convenient SSO." Doing so exposes the session ID to more hosts than necessary and increases risk if a less-trusted subdomain is compromised.

Tomcat `Context` provides `sessionCookieDomain`, `sessionCookiePath`, and `sessionCookieName` to adjust these values. When Context settings override application `cookie-config`, verify the resulting HTTP response directly.

### 10.3. Cookie Name Prefixes for Protection

Modern browsers support special cookie name prefixes:

- `__Secure-` requires the cookie to be set with `Secure` from a secure context per browser rules.
- `__Host-` requires `Secure`, `Path=/`, and no `Domain`, binding the cookie tightly to the issuing hostname.

Consider naming sensitive cookies `__Host-...` when the app uses root path, host-only cookies, and supporting architecture. Do not blindly apply `__Host-` to applications sharing a hostname across different context paths, because it mandates `Path=/` and can cause cookie scope collisions.

Renaming the session cookie to use a prefix must be tested with Servlet session tracking, proxies, and frameworks; never change cookie names via JavaScript.

## 11. HTTPS at the Reverse Proxy and the Secure Flag

Many production systems terminate TLS at Nginx, HAProxy, an ingress controller, or a load balancer:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS 443| P[Trusted reverse proxy]
    P -->|HTTP 8080 on private network| T[Tomcat Connector]
    T --> W[Web application /shop]
~~~

The browser sees HTTPS; Tomcat may see an HTTP connection from the proxy. Without configuring original-scheme recognition, `request.isSecure()` in Tomcat can return `false`. Consequences include:

- Frameworks generating redirects using `http://` instead of `https://`.
- Cookie emitters relying on `request.isSecure()` omitting `Secure` when needed.
- Checks requiring HTTPS misidentifying connection security.

If session cookies must always carry `Secure`, setting `secure=true` in `cookie-config` removes reliance on how Tomcat perceives the backend connection. Even then, configure scheme/port properly for redirects and other features.

### 11.1. Using RemoteIpValve with Trusted Proxies

Tomcat includes `RemoteIpValve` to honor forwarded metadata from reverse proxies, including `X-Forwarded-Proto`. Conceptual example at Engine or Host level:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https" />
~~~

This is an illustrative component snippet, not a complete trust policy. In production, accurately define trusted proxies using `internalProxies` or `trustedProxies` matching your topology. Reverse proxies must strip/overwrite incoming forwarded headers from untrusted clients to prevent scheme and IP spoofing.

When configured properly, Tomcat reports `request.getScheme()` as `https` and `request.isSecure()` as `true` for requests arriving via proxy TLS. Never trust `X-Forwarded-Proto` sent directly by Internet clients.

### 11.2. Explicit scheme and secure on the Connector

For a Connector dedicated strictly to traffic from a reverse proxy always accepting client HTTPS, you can configure:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           scheme="https"
           secure="true"
           proxyPort="443" />
~~~

This tells Tomcat how to represent scheme and `secure` for requests arriving on that Connector. Use it only when every request hitting the Connector genuinely corresponds to a client HTTPS connection or is tightly controlled; if the Connector also accepts direct insecure HTTP, declaring `secure=true` gives false assurance.

Never expose backend ports directly to the Internet. Use firewalls/security groups, bind addresses, or private networks to restrict access to Tomcat; if the internal network is untrusted or compliance requires it, consider TLS on the proxy–Tomcat leg as well.

### 11.3. HSTS and HTTP Redirects

HSTS is sent over HTTPS responses to instruct browsers to prefer HTTPS for that hostname going forward. It complements `Secure` cookies but does not replace `Secure`.

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Enable `includeSubDomains` or `preload` only once every subdomain and recovery procedure meets requirements, because misconfigured HSTS can cause prolonged access outages. HTTP-to-HTTPS redirection should be verified before any HTTP endpoint creates a session.

## 12. Authentication, Session ID Rotation, and Logout

Even when cookies have all three protective attributes, an application remains vulnerable to session fixation if it keeps the same session ID before and after login. An attacker can trick a victim into using a known ID and wait for the victim to authenticate.

The Servlet API provides `request.changeSessionId()` to rotate the current session's ID while preserving the session object and needed attributes.

### 12.1. Rotating the ID After Successful Authentication

Example helper invoked after credentials have been verified by a trusted authentication service:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class SessionSecurity {
    private SessionSecurity() {
    }

    public static void onAuthenticationSuccess(
            HttpServletRequest request, String userId) {
        HttpSession session = request.getSession(true);
        request.changeSessionId();
        session.setAttribute("authenticatedUserId", userId);
    }
}
~~~

In practice, when using container or framework authentication, verify whether it already performs session ID rotation to avoid redundant rotations. Issuing a fresh ID after login and on major privilege elevation is a vital defense against session fixation.

### 12.2. Logout Must Invalidate Server State

Example:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class LogoutHandler {
    private LogoutHandler() {
    }

    public static void logout(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
    }
}
~~~

Invalidating the session ensures the server no longer accepts that session ID as valid. The application can additionally send a `Set-Cookie` header to clear the browser cookie if desired:

~~~http
Set-Cookie: JSESSIONID=; Path=/shop; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

To delete the cookie cleanly, `Path` and `Domain` in the deletion header must match the stored cookie's scope. Never delete only the client cookie while ignoring the server session; a stolen session remains usable until invalidated server-side.

Do not treat logout as complete simply because frontend code cleared `localStorage` or navigated away.

### 12.3. Session Cookies and URL Rewriting

Servlet containers support URL-rewriting session tracking when permitted by the app and cookies are unused, typically encoding the ID as a path parameter:

~~~text
/shop/cart;jsessionid=opaque-id
~~~

Session IDs in URLs can land in browser history, logs, copied links, or traffic analytics. If your application supports cookies only, set:

~~~xml
<session-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Disabling URL session tracking prevents cookie-rejecting clients from maintaining sessions this way. That is normally an intentional security choice for Internet-facing authenticated applications.

## 13. Testing Set-Cookie with curl

Browsers enforce most `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` policies. `curl` lets you inspect server-issued headers, though it does not fully replace real browser testing—especially for cross-site, third-party cookie, and CORS behaviors.

Assume the system has a test-only endpoint `https://shop.example.com/shop/demo/session` dedicated to creating sessions.

### 13.1. Checking Whether the Response Issues JSESSIONID

~~~sh
curl -i https://shop.example.com/shop/demo/session
~~~

Look for `Set-Cookie` in the response. Expected policy example:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

If `Set-Cookie` is missing:

- Did the endpoint actually create an `HttpSession`? `getSession(false)` does not create a new session.
- Was the session created before the response committed?
- Is a browser or proxy modifying/stripping `Set-Cookie`?
- Is the application using a non-default cookie/session manager?

### 13.2. Testing Multiple Requests with a Cookie Jar

Use `curl`'s cookie jar to observe a client maintaining a session:

~~~sh
curl -i -c cookies.txt \
  https://shop.example.com/shop/demo/session

curl -i -b cookies.txt \
  https://shop.example.com/shop/demo/session
~~~

`cookies.txt` can contain an active session ID. Use it only in authorized test environments, restrict read permissions, never commit it to Git or post it in public tickets/chats, and delete it per procedure once testing ends.

`curl` does not fully emulate browsers regarding `SameSite` and privacy policies. If `curl` sends a cookie in a scenario where a browser does not, Tomcat is not necessarily misbehaving; check browser context.

### 13.3. Detecting Missing Secure Flag

In an HTTPS response, if you see:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; HttpOnly; SameSite=Lax
~~~

then `Secure` is missing. Check `web.xml` `cookie-config/secure`, `SessionCookieConfig.setSecure`, frameworks creating sessions, whether multiple apps/contexts match the request, and HTTPS termination at the proxy.

Never assume `Secure` is present just because the request URL starts with `https://`. The returned header is the required evidence.

### 13.4. Never Store Real IDs in Test Logs

When collecting production evidence, record only:

- Cookie name.
- `Secure`, `HttpOnly`, and `SameSite` flags.
- `Path`, `Domain`, and response status.
- A masked or irreversibly hashed session ID using an appropriate mechanism.

Never capture and share raw active `JSESSIONID` values. Anyone holding a valid ID can try to hijack the session.

## 14. Testing with Browser DevTools

In Chrome, Edge, or browsers with equivalent DevTools:

1. Access the site over HTTPS.
2. Open the Network tab and select the request issuing the cookie.
3. Inspect Response Headers, specifically `Set-Cookie` lines.
4. Check blocked/rejected cookie notices if the browser refuses to store it.
5. Open Application or Storage to inspect stored cookies and their `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` columns.
6. Send the next request and inspect Request Headers to verify `JSESSIONID` is attached.
7. Test external links, cross-site `POST` forms, or iframes if your application uses those flows.

When `HttpOnly=true`, JavaScript `document.cookie` cannot see `JSESSIONID`. However, operator DevTools still display cookie metadata and values; `HttpOnly` is not designed to hide cookies from the local machine's user or debug tools.

### 14.1. Scenario-Based SameSite Testing

Test at least three scenarios:

| Scenario | Setup | Observation |
|---|---|---|
| Top-level navigation from another site | Click a GET link on another domain pointing to `/shop` | With `Lax`, the session cookie is typically sent; with `Strict`, it may be omitted |
| Cross-site POST | Submit a POST form from an authorized test site to `/shop/action` | With explicit `Lax`/`Strict`, the session cookie is not sent in typical cross-site contexts |
| Cross-site iframe embed | Embed `/shop` inside a page on another site | `None` may be required, though browsers may still block third-party cookies |

Never run cross-site tests against systems you do not control. On authorized environments, use test accounts and harmless endpoints so real data is untouched.

### 14.2. Cross-Origin Fetch and Credentials

Suppose frontend `https://front.example.net` calls API `https://shop.example.com`. This is cross-site. With `fetch`:

~~~javascript
fetch("https://shop.example.com/shop/api/me", {
    method: "GET",
    credentials: "include"
});
~~~

`credentials: "include"` allows the browser to consider sending cookies and accepting credentialed responses. It does not override `SameSite=Strict`/`Lax` or third-party cookie blocking policies. The server must also emit matching CORS headers if JavaScript needs to read the response.

Example server headers scoped **only** to an allowed origin:

~~~http
Access-Control-Allow-Origin: https://front.example.net
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never combine `Access-Control-Allow-Origin: *` with credentialed response access. CORS is not CSRF protection; a request may still be dispatched even when the browser blocks JavaScript from reading the response, depending on request type and preflight rules.

If the API can be architected on the same site/origin as the frontend, that usually eliminates the need for `SameSite=None` and reduces dependence on third-party cookies.

## 15. Example Servlet for Testing Session Lifecycle

The example below illustrates creating a session and inspecting server-side flags. Use endpoints exposing session metadata only in local/staging environments; never expose session state diagnostics on public production endpoints.

~~~java
package com.example.shop;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/demo/session")
public class SessionDemoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        HttpSession session = request.getSession(true);
        Integer visits = (Integer) session.getAttribute("visits");
        visits = visits == null ? 1 : visits + 1;
        session.setAttribute("visits", visits);

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("visits=" + visits);
        response.getWriter().println(
                "requestedSessionIdValid="
                + request.isRequestedSessionIdValid());
        response.getWriter().println(
                "secureRequest=" + request.isSecure());
    }
}
~~~

This endpoint does not echo the session ID; the ID arrives in the `Set-Cookie` header received by browser/`curl`. Repeated calls with a cookie jar increment `visits` from 1 to 2 while the same session remains valid.

Note that `request.isRequestedSessionIdValid()` reflects the ID supplied by the client on the current request; on the very first request before the browser has a cookie, it returns `false` even though the Servlet just created a new session. Never rely on this property alone for authentication.

In multi-node deployments, if each node stores sessions solely in local memory without sticky sessions or replication/shared stores, subsequent hits may land on a different session. Do not mistake node-routing errors for `SameSite` or `Secure` failures.

## 16. Common Pitfalls and Troubleshooting

| Symptom | Common Cause | Investigation |
|---|---|---|
| Browser does not store `JSESSIONID` | `SameSite=None` missing `Secure`, invalid Domain/Path, blocked cookies, or malformed header | DevTools blocked reasons and raw `Set-Cookie` |
| Browser holds cookie but request omits it | Mismatched host, Path, scheme, `Secure`, `SameSite`, or browser privacy policy | DevTools Request Cookies and cookie storage |
| Login over HTTPS redirects back to login | Cookie omitted after redirect, expired session, different context path, or different node | Redirect chain, Path/Domain, scheme, sticky sessions |
| Session lost only inside cross-site iframe | `Lax`/`Strict` blocks it or browser blocks third-party cookies | Check top-level vs. embedded context, `SameSite`, third-party rules |
| SSO login fails on POST callback | Cookie omitted in cross-site POST due to `Lax`/`Strict` | Inspect SSO flow, callback method, state/nonce, and config |
| JavaScript cannot read `JSESSIONID` | `HttpOnly` is working as intended | Do not disable `HttpOnly`; use a `/me` endpoint for status |
| Cookie lacks `Secure` behind ingress | Backend receives HTTP without forcing `Secure` in `cookie-config`, or header overwritten | `web.xml`/`SessionCookieConfig`, `request.isSecure`, proxy, and `Set-Cookie` |
| Cookie sent to unwanted subdomains | `Domain` declared too broadly | Prefer host-only; review Context configuration |
| Two web apps mix up sessions | Same name and `Path=/`, shared `sessionCookiePath`, or proxy rewrites cookie path | Narrow `Path` and avoid sharing session IDs arbitrarily |
| Session persists after logout | `invalidate()` never called, only cookie cleared, or session store not revoking | Check server-side session lifecycle and matching Path on deletion cookie |
| New session created on every request | Browser not sending cookie, session ID not found, or session manager switching nodes | Browser network, cookies, and backend session store |
| Legacy app emits `jsessionid` in URL | URL rewriting enabled or client lacks cookies | Set `tracking-mode COOKIE` and test cookie-less clients |
| Browser shows `SameSite=Lax` despite server omitting it | Browser applies default to cookies lacking `SameSite` | Distinguish browser defaults from server-emitted headers |
| Session lost after restart | In-memory Session Manager without suitable persistence/replication | Check Manager config, restart policy, and session store |

During investigations, always record:

- The outermost URL accessed by the browser, HTTP/HTTPS scheme, hostname, and path.
- The actual URL between proxy and Tomcat, along with trusted forwarded header mechanisms.
- Response `Set-Cookie` and Request `Cookie`, with IDs redacted.
- Effective `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` attributes of the actual cookie.
- Server-side session state, timeout configuration, and whether multiple Tomcat nodes exist.
- Relevant Tomcat version, browser version, and integration flows.

Do not inspect only server-side logs: many cookie failures happen when the browser rejects a cookie before the next request is ever sent.

## 17. Policy Decision Scenarios

### 17.1. Standalone E-Commerce App on One Hostname

Application `https://shop.example.com/shop` uses same-site HTML pages and APIs without cross-site iframe embedding. Practical choices:

- `Secure=true`.
- `HttpOnly=true`.
- `SameSite=Lax` as a starting point, then consider `Strict` after testing navigation flows.
- Host-only cookie if subdomain sharing is unnecessary.
- Path scoped to Context `/shop`.
- `COOKIE` tracking, server-side authentication, and CSRF tokens for state-changing actions.

### 17.2. Authenticated App Behind a TLS Reverse Proxy

Browsers connect via HTTPS to ingress, which proxies via HTTP to Tomcat on a private network:

- Enforce HTTPS on the public listener; block direct public access to the backend.
- Set `cookie-config/secure=true` so session cookies always carry `Secure`.
- Configure `RemoteIpValve` or Connector `scheme`/`secure` matching topology, trusting forwarded headers only from the proxy.
- Test location redirects, `request.isSecure()`, and the outermost `Set-Cookie` through the proxy.

If you merely configure Nginx to append `Secure` to all `Set-Cookie` headers leaving Tomcat, evaluate risks of duplicate headers, special cookies, inconsistent policies, and framework-generated cookies. Configuring at the session-owning layer is usually cleaner, while still verifying end-to-end output.

### 17.3. Transaction Page Embedded on a Partner Site

Another website embeds the application via an iframe or uses cross-site POSTs. `SameSite=Lax` may prevent cookies from accompanying requests:

- Determine whether a session cookie is truly needed inside the iframe.
- If needed, evaluate `None` + `Secure` alongside current browser third-party cookie restrictions.
- Design CSRF protection and verify integration origins/messages.
- Consider shifting the flow to top-level redirects, OAuth/OIDC, or short-lived token exchange instead of relying on third-party cookies.
- Test across target browsers, privacy settings, and mobile modes.

Do not broaden `Domain` or drop `HttpOnly` to fix iframe issues; neither addresses `SameSite` behavior and both increase risk.

## 18. Production Security Checklist

1. End-to-end HTTPS on client-facing paths; no HTTP endpoints accepting credentials.
2. Production responses actually include `Secure` on session cookies.
3. Session cookies carry `HttpOnly`; frontend never needs direct ID access.
4. `SameSite` is chosen deliberately rather than relying on browser defaults.
5. `SameSite=None` is used only for genuine cross-site needs and always paired with `Secure`.
6. Relevant external links, SSO callbacks, iframes, and cross-origin API flows are tested.
7. Cookies use the narrowest `Path` and `Domain` that satisfy the application.
8. `JSESSIONID` is never unintentionally shared across multiple Contexts or hostnames.
9. All state-changing operations enforce proper CSRF protection.
10. `GET` is never used for state-changing transactions.
11. Session IDs are generated randomly by a trusted Session Manager.
12. Session IDs are rotated after login or major privilege transitions.
13. Logout invalidates the session server-side; client cookies are cleared with matching Path/Domain when needed.
14. Session timeouts and session stores are evaluated, especially in multi-node setups.
15. URL-based session tracking is disabled when the app supports cookies only.
16. Reverse proxies forward scheme/IP securely; backends are unreachable directly from the Internet.
17. Logs and traces never record raw `JSESSIONID` values.
18. `Set-Cookie` and request cookies are verified in DevTools over real HTTPS.
19. Tested for rejected cookies, expired sessions, node restarts, and browser restarts.
20. Cookie policies of co-located apps on the same Host are reviewed when modifying global `Context` or `CookieProcessor` settings.

## 19. Conclusion

`JSESSIONID` is the key Tomcat uses to link requests to `HttpSession`, so it must be protected like a credential capable of accessing the session. `Secure` protects transmission scope over HTTPS; `HttpOnly` prevents JavaScript from reading the ID directly; `SameSite` governs cross-site contexts in which browsers are allowed to send cookies.

None of these attributes replaces the other two. A `Secure` cookie remains readable by JavaScript without `HttpOnly`; an `HttpOnly` cookie is still sent automatically by the browser in CSRF attacks; `SameSite` does not replace HTTPS or server-side authentication.

In Tomcat, use `web.xml` or `SessionCookieConfig` to set `Secure`/`HttpOnly`, use `CookieProcessor.sameSiteCookies` or corresponding APIs to manage `SameSite`, and configure HTTPS awareness when behind proxies. Keep `Path`/`Domain` narrow, rotate IDs upon authentication, invalidate on logout, and enforce CSRF protection. Finally, declare configuration complete only after inspecting actual `Set-Cookie` headers in a browser under production-like HTTPS.

## 20. References

- Apache Tomcat 10.1 - Cookie Processor Component: https://tomcat.apache.org/tomcat-10.1-doc/config/cookie-processor.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 - Servlet API SessionCookieConfig: https://tomcat.apache.org/tomcat-10.1-doc/servletapi/jakarta/servlet/SessionCookieConfig.html
- Apache Tomcat 10.1 - Session Management: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Jakarta Servlet 6.0 SessionCookieConfig API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/SessionCookieConfig.html
- RFC 6265 - HTTP State Management Mechanism: https://www.rfc-editor.org/rfc/rfc6265
- RFC 6265bis draft (modern SameSite reference): https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html
- MDN - Set-Cookie header: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie
- OWASP - Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP - Cross-Site Request Forgery Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
