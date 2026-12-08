# Generating Correct Redirects When TLS Terminates at the Proxy

When Java web applications running on Apache Tomcat sit behind Nginx, HAProxy, a cloud load balancer, or a Kubernetes Ingress, **browser HTTPS connections usually terminate at the proxy**. The proxy decrypts TLS and may forward requests to Tomcat over plain HTTP on an internal network. At that point, the user visits `https://app.example.com/orders`, while Tomcat sees an incoming request from the proxy to `http://127.0.0.1:8080/orders`.

If the application or Tomcat generates redirects from internal connection details, the `Location` header can contain **`http://` instead of `https://`**, expose port `8080` or a backend hostname, trigger HTTP↔HTTPS redirect loops, break login callback URLs, and prevent session cookies from working as intended. The solution is to establish **one trusted source of truth for the public URL**, let Tomcat interpret scheme/host/port accurately, and verify real redirects across the entire proxy–Connector–Servlet path.

This lesson focuses on generating accurate redirects in Tomcat when TLS offloading happens at the reverse proxy. These principles also tie into `JSESSIONID`, Servlet Security, OAuth/OIDC, virtual hosts, load balancing, and multi-layer proxy production setups.

## 1. Two connections, two views of the same request

Common topology:

```mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| P[Nginx / Load Balancer: TLS termination]
    P -->|HTTP :8080| T[Tomcat HTTP Connector]
    T --> C[Context /orders]
    C --> S[Servlet / Filter / Framework]
```

**What the browser sees:**

```text
Scheme:      https
Hostname:    app.example.com
Public port: 443
URL:         https://app.example.com/orders
```

**What Tomcat may see without proxy-aware configuration:**

```text
Scheme:       http
Remote peer:  127.0.0.1 or proxy IP
Server port:  8080 (or port inferred from Host)
Request path: /orders
```

An HTTP redirect is a 3xx response usually carrying a `Location` header indicating where the client should go next. When an application runs:

```java
response.sendRedirect(request.getContextPath() + "/login");
```

the Servlet container may construct an absolute redirect URL or emit a relative address depending on the Servlet/Tomcat version and configuration. If scheme/host/port context is wrong, the resulting URL can be wrong.

**Critical rule:** `scheme="https"` and `secure="true"` are metadata; they do not automatically encrypt the proxy–Tomcat HTTP link. Always separate **public URL** from **actual transport protocol on each hop**.

## 2. What makes a "correct redirect"?

A safe and accurate redirect must satisfy multiple requirements:

1. **Correct scheme:** use HTTPS for public URLs; never downgrade users to HTTP.
2. **Correct hostname:** use the domain the user actually visited or an approved canonical domain, never leaking container hostnames.
3. **Correct port:** omit `:8080` or `:8443` when users connect on public port `443`.
4. **Correct path:** preserve context path, public prefix, and URL encoding; never drop or duplicate `/orders`.
5. **Correct query string:** retain only needed parameters; never leak tokens in URLs.
6. **Correct method semantics:** pick 302, 303, 307, or 308 intentionally; avoid breaking `POST` flows.
7. **No arbitrary open redirects:** targets must be server-determined or allowlisted; never trust client-forged hosts.
8. **No loops:** proxy and Tomcat must agree whether the original request used HTTPS.
9. **No lost sessions:** cookies and callback paths must align with the public URL.
10. **Verifiable:** health/smoke tests must inspect `Location` over the real public path.

Seeing HTTP status `302` alone does not prove a redirect is right. Inspect the exact `Location`, the follow-up request, and browser state.

## 3. Where do broken redirects originate?

Layers capable of issuing redirects:

| Layer | Example | What to watch for |
|---|---|---|
| Reverse proxy / Ingress | HTTP→HTTPS, canonical hostname, trailing `/` | Knows the public URL when properly configured |
| Tomcat Mapper / Context | Redirects `/orders` to `/orders/` in certain cases | Uses Tomcat's view of request scheme/host/port |
| Servlet / Filter | `sendRedirect("/orders/login")` | Requires accurate Context path and public scheme |
| Spring Security / framework | Sends unauthenticated users to login | Relies on normalized request metadata |
| OAuth/OIDC client | Redirects to IdP and builds `redirect_uri` callback | URL must match registered callback |
| Business logic | Redirects to order details after order creation | Needs right HTTP status and path |
| CDN or API gateway | Canonical URL, security policy | May rewrite backend `Location` per config |

Identify **which layer actually emitted the `Location` header**. Fixing only the Servlet will not cure a proxy-generated redirect; editing Nginx may not cure an absolute URL manually concatenated by the application.

## 4. Example of a broken redirect after TLS offloading

Suppose a browser accesses:

```http
GET /orders HTTP/1.1
Host: app.example.com
```

The browser connects over HTTPS, while the proxy forwards HTTP to Tomcat. If Tomcat does not know the public request is HTTPS, an unwanted response may appear:

```http
HTTP/1.1 302 Found
Location: http://app.example.com:8080/orders/
```

or:

```http
HTTP/1.1 302 Found
Location: http://tomcat-01.internal:8080/orders/login
```

Result: the browser tries to connect to an internal port unreachable from the Internet, falls onto unencrypted HTTP, or gets bounced back to HTTPS by the proxy in a loop. Some frameworks emit relative redirects so **not every endpoint exposes the bug immediately**; test trailing-slash paths, login, logout, deep links, and external callbacks.

The right client-facing response should look like:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/orders/
```

Or a valid relative `Location`:

```http
HTTP/1.1 302 Found
Location: /orders/
```

Modern HTTP allows `Location` to be a relative URI-reference, which the browser resolves against the current public origin. However, whether redirects are emitted as relative or absolute depends on application, container, HTTP version, and configuration.

## 5. Approach 1: Let the proxy own HTTP→HTTPS upgrades

An easy-to-control pattern delegates HTTP-to-HTTPS upgrades exclusively to **a single public edge layer**. For example, Nginx listening on ports 80 and 443:

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 308 https://app.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Host  app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

In this snippet, Nginx and Tomcat run on the **same host**, so the proxy forwards to `127.0.0.1:8080`. Across separate hosts, use a private backend address restricted by firewall/NetworkPolicy—never loopback for another machine.

Safe design choices illustrated here:

- `return 308 https://app.example.com$request_uri` uses a **fixed hostname** rather than building the public host from arbitrary input.
- `308` preserves method and body per spec, though browsers/caches treat it as permanent. Test before rollout and never rely on redirects to "protect" secrets already sent over plaintext HTTP.
- The proxy pins `Host`, `X-Forwarded-Host`, and `X-Forwarded-Proto` to the approved public domain/port.
- `X-Forwarded-For: $remote_addr` assumes Nginx is the edge facing clients directly; behind a CDN/LB, configure **real client IP and trusted proxy chains** rather than trusting this peer IP blindly.
- Because the proxy block serves HTTPS, setting fixed `https` is consistent with the listener.

The proxy should reject or explicitly handle un-allowlisted hostnames rather than accepting any `Host` and redirecting using client-supplied values.

## 6. Approach 2: Make Tomcat understand the public HTTPS URL

A minimal backend HTTP Tomcat Connector looks like:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

Since this Connector receives HTTP from Nginx, Tomcat needs a way to determine the protocol/host/port used by the browser. Two common options:

1. Use **`RemoteIpValve`** with forwarded headers from trusted proxies.
2. Set static **`proxyName`, `proxyPort`, `scheme`, and `secure`** on the Connector when all Connector traffic passes through **one** fixed public HTTPS endpoint.

You do not need both. Pick one primary strategy, avoiding multiple Valves/framework filters altering scheme/host/port and conflicting.

## 7. Configuring `RemoteIpValve`

Tomcat provides `org.apache.catalina.valves.RemoteIpValve`. The Valve reads forwarding headers when the peer belongs to the trusted proxy list, adjusting request metadata seen by container and app.

Example paired with loopback Nginx overwriting headers:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="127\.0\.0\.1"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       httpsServerPort="443"
       httpServerPort="80" />
```

Place the Valve inside `Engine` or `Host` per Tomcat design. When requests arrive from a trusted proxy and `X-Forwarded-Proto: https` is processed properly, Tomcat reports:

```text
request.getScheme()     -> https
request.isSecure()      -> true
request.getServerPort() -> 443
request.getRemoteAddr() -> proxy-resolved client IP
```

`getServerName()` also depends on `Host` and host-forwarding settings. In the Nginx snippet, `Host` is pinned to `app.example.com`, keeping the hostname consistent. For multiple domains, `RemoteIpValve` supports `hostHeader`/`portHeader` on compatible Tomcat versions—provided the proxy **validates and normalizes** those values first.

Notes:

- `internalProxies` matches **the actual TCP peer address**, not client-claimed IPs. The example matches IPv4 loopback only; adjust for IPv6 or proxies on other machines.
- `protocolHeader` and `protocolHeaderHttpsValue` must match the exact header name and value emitted by the proxy.
- `httpsServerPort`/`httpServerPort` are inferred ports for those protocols; if your public endpoint uses ports other than 443/80, configure and test the matching ports.
- Do not assume all Tomcat versions share identical defaults or multi-value header handling; check documentation for your deployed version.

## 8. Why must forwarded headers be trusted data?

Any client can send:

```http
GET /orders/login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-Port: 443
```

These are just **client-supplied text lines**; they prove neither TLS nor valid hostname or IP. If Tomcat/the app trusts them directly, an attacker can manipulate redirects, absolute links, password-reset URLs, or security policies.

Boundaries to enforce:

1. Block clients from connecting directly to backend Tomcat Connectors outside controlled proxies.
2. At the edge proxy, **strip or overwrite** untrusted `X-Forwarded-*` and `Forwarded` headers.
3. Let Tomcat trust only specific proxies via `internalProxies`/`trustedProxies` and network policy.
4. Across multiple hops, establish which hop produces trusted client IP/host/scheme; never append client-supplied chains verbatim into trusted headers.
5. If a framework also handles `Forwarded`, verify compatibility with `RemoteIpValve` to prevent conflicting overrides.
6. Enforce a public host allowlist before building redirects; never trust raw `request.getHeader("Host")` or `X-Forwarded-Host` from unverified sources.

`RemoteIpValve` does not make arbitrary headers trustworthy merely because they exist. Trust policy depends on **the actual peer address** and proper edge sanitization.

## 9. Approach 3: Fixed metadata on the Connector

When **a Connector serves strictly one fixed public HTTPS origin** behind a protected proxy, you can configure:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="HTTP/1.1"
           scheme="https"
           secure="true"
           proxyName="app.example.com"
           proxyPort="443" />
```

Explanation:

- `scheme="https"` makes the container treat requests as having the HTTPS scheme.
- `secure="true"` aligns `request.isSecure()` with external HTTPS.
- `proxyName` and `proxyPort` set the hostname/port exposed on requests.
- The Connector **remains plain HTTP on loopback**; no TLS handshake happens on port 8080.

This is straightforward for single-domain, single-traffic setups. However, if the same Connector receives direct HTTP, serves both HTTPS and HTTP through the proxy, or handles multiple hostnames/ports, static metadata **lies** about some requests.

Never make this Connector public. When serving multiple public schemes/hosts, allocate separate Connectors per boundary or choose verified dynamic forwarded metadata.

## 10. `RemoteIpValve` vs. static Connector configuration

| Criterion | `RemoteIpValve` | Static Connector metadata |
|---|---|---|
| Public HTTPS scheme | Inferred from valid proxy header | Hardcoded `https` |
| Hostname | Derived from `Host` or trusted host header if configured | Fixed `proxyName` |
| Public port | Derived from SSL port config / port header | Fixed `proxyPort` |
| Multiple hosts/schemes | More flexible when properly configured | Awkward when one Connector serves multiple origins |
| Main risk | Trusting spoofed headers or wrong proxy list | Assigning `secure=true` to requests that never used HTTPS |
| Best fit | Clear proxy chain with sanitized headers | Fixed public HTTPS endpoint, Connector receives trusted traffic only |

Whichever option you pick, **network controls** must prevent clients from bypassing the proxy. Config that looks right on paper still fails security if the Connector is exposed publicly.

## 11. `redirectPort` is not a general fix for HTTPS proxies

Tomcat HTTP Connectors have `redirectPort`, for example:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           redirectPort="8443" />
```

This attribute primarily serves scenarios where the container redirects an insecure Connector request to HTTPS because a **security constraint mandates a transport guarantee**. It **does not enable TLS**, does not rewrite arbitrary Servlet redirects, and does not automatically know the proxy's public HTTPS port.

If an application defines:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Private area</web-resource-name>
        <url-pattern>/secure/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
```

Tomcat may try to redirect if it believes the incoming request is HTTP. When browsers connect over HTTPS to the proxy while Tomcat sees backend HTTP, the outcome can be needless redirects, `:8443` in URLs, or loops.

The proper fix is **configuring trusted HTTPS metadata from the proxy** so Tomcat sees public requests as secure, while enforcing HTTPS at the public entry point. Never just bump `redirectPort` to `443` while ignoring the mismatch between backend and frontend.

## 12. Why do HTTP↔HTTPS redirect loops happen?

A typical loop unfolds as follows:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as HTTPS proxy
    participant T as Tomcat
    B->>P: HTTPS /orders/secure
    P->>T: HTTP /orders/secure (missing trusted scheme)
    Note over T: isSecure() = false
    T-->>P: 302 Location: https://app.example.com/orders/secure
    P-->>B: 302 Location: https://app.example.com/orders/secure
    B->>P: HTTPS /orders/secure (starts over)
```

The browser already connected over HTTPS, yet Tomcat keeps demanding an upgrade. The proxy relays the redirect; the browser hits the exact same URL and loops endlessly.

How to resolve:

1. Identify exactly which layer generates the 3xx: Nginx, Tomcat container, or app.
2. Inspect `Location` and every hop via DevTools Network tab or an HTTP CLI client.
3. Verify public HTTPS requests show `getScheme()=https` and `isSecure()=true` inside Tomcat.
4. Inspect `RemoteIpValve`/Connector metadata, proxy headers, and network path.
5. Enforce HTTP→HTTPS upgrades at **one primary public layer**, ensuring inner layers accurately know security status.
6. Check whether trailing-slash, www/non-www, or context-prefix rules create a secondary loop.

Never "fix" loops by disabling security redirects altogether; that hides symptoms while HTTPS awareness remains broken.

## 13. Tomcat-generated redirects: context path and trailing `/`

Not only Servlets create redirects. Tomcat itself can redirect a context-root URL missing a trailing slash to the slashed form, depending on Mapper behavior and deployment config:

```text
Public request: https://app.example.com/orders
Expected:       Location: /orders/
or:             Location: https://app.example.com/orders/
```

When backend metadata is wrong, this container redirect can leak `http://...:8080` **even if the application contains zero `sendRedirect` calls**.

Therefore, test all of:

- `/orders` and `/orders/`.
- `/orders/login`.
- Servlet/JSP URLs whose mappings trigger trailing-slash redirects.
- Non-existent paths, error pages, or canonical URLs.
- Static pages and welcome files when container/framework redirects.

A simple health endpoint returning `200` with no redirect will miss this bug.

## 14. `sendRedirect` in Servlets: constructing URLs safely

A Servlet may redirect users after completing an operation:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/submit")
public class SubmitServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Validate and save data; business logic omitted in this example.

        String target = request.getContextPath() + "/result";
        response.sendRedirect(target);
    }
}
```

Guidelines:

- Build internal paths using `request.getContextPath()` so the WAR prefix is never omitted.
- Never manually prepend `http://` with port 8080 or backend socket addresses.
- With `sendRedirect`, the container may return a relative or absolute `Location` depending on version/settings; verify the actual response.
- Call `response.encodeRedirectURL(...)` only if URL-based session tracking compatibility is needed; production generally prefers cookie-only tracking to avoid leaking `;jsessionid=...`.
- Never call `sendRedirect` after the response has been committed in ways disallowed by the Servlet API.
- If a response requires an external absolute URL (OAuth, external integration), build it from a **configured/verified public base URL**, never from arbitrary client headers.

This snippet imports `jakarta.servlet.*` for Jakarta-compatible Tomcat. Older Java EE Tomcat lines use `javax.servlet.*`.

## 15. Relative `Location` helps, but does not solve everything

HTTP permits `Location` to be a URI-reference, such as:

```http
HTTP/1.1 302 Found
Location: /orders/login
```

A browser at `https://app.example.com/orders/cart` resolves that to `https://app.example.com/orders/login`. Path-root-relative URLs help avoid building wrong schemes/hosts on many internal redirects.

Still:

1. Some components convert relative URLs into absolute URLs using request metadata.
2. URLs starting with `//other.example` are network-path references; if accepted from user input, they can redirect to a third-party host.
3. Proxy path rewriting can cause `/orders/login` not to match the public prefix.
4. OAuth/OIDC redirect URIs registered with an IdP normally require **valid, consistent absolute URLs**.
5. Older clients or integrations may require absolute URLs.
6. Relative internal redirects do not fix absolute links generated in HTML/JSON/emails.

Some Tomcat versions offer Context configuration like `useRelativeRedirects` for container-generated redirects; check docs for your exact version before applying and test with real clients. Do not treat enabling relative redirects as a substitute for trusted proxy handling.

## 16. Choosing the right redirect status code

| HTTP status | Primary semantics | When to use |
|---|---|---|
| `301 Moved Permanently` | Permanent URL move; clients may cache, some historically switch method | Stable canonical host/path moves |
| `302 Found` | Temporary redirect; many clients switch `POST` to `GET` | General navigation needing legacy compatibility |
| `303 See Other` | Client accesses another resource via `GET` | Post/Redirect/Get after a successful form `POST` |
| `307 Temporary Redirect` | Temporary redirect that **preserves method/body** | Temporary endpoint move where method must stay intact |
| `308 Permanent Redirect` | Permanent redirect that **preserves method/body** | Long-term HTTP→HTTPS/canonical URLs with compatible clients |

For **Post/Redirect/Get**, you can explicitly emit `303` with a validated path:

```java
@Override
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response) throws IOException {
    // Example: order saved with a trusted orderId.
    String safePath = request.getContextPath() + "/orders/12345";
    response.setStatus(HttpServletResponse.SC_SEE_OTHER);
    response.setHeader("Location", safePath);
}
```

`303` prevents browsers from re-submitting `POST` after success. For edge HTTPS enforcement, `308` keeps method and body across HTTP→HTTPS; however, **never rely on redirects to protect secrets accidentally sent over HTTP**. Clients must send sensitive data directly to HTTPS.

Be cautious with permanent redirects because browsers and CDNs cache them aggressively, making config fixes slow to observe.

## 17. Safely building absolute URLs when required

Certain flows mandate absolute URLs: OAuth/OIDC callbacks, SAML assertion consumers, payment-provider callbacks, or emailed links.

The approach least exposed to unverified headers is configuring an environment **public base URL**:

```text
PUBLIC_BASE_URL = https://app.example.com
```

The application appends only validated internal paths instead of reading arbitrary `Host`/`X-Forwarded-Host` from clients. Conceptual example:

```java
String publicBaseUrl = "https://app.example.com"; // From trusted config.
String callbackPath = request.getContextPath() + "/auth/callback";
String redirectUri = publicBaseUrl + callbackPath;
```

With multiple tenants/domains, the public base URL can come from an approved hostname mapping. Enforce host allowlists, normalize ports, and reject invalid characters. Never convert a user-supplied `next` or `returnUrl` parameter into an absolute redirect without validation.

If an application chooses to rely on `getScheme()`/`getServerName()`/`getServerPort()` behind `RemoteIpValve`, ensure **the entire trust chain** is properly configured. Trusted request metadata helps, yet critical absolute URLs still need policy validation.

## 18. OAuth/OIDC and `redirect_uri_mismatch` errors

An OAuth/OIDC client usually must send a `redirect_uri` pre-registered with the Identity Provider. If Tomcat sees backend HTTP and constructs:

```text
http://app.example.com:8080/orders/login/oauth2/code/provider
```

while the IdP has registered:

```text
https://app.example.com/orders/login/oauth2/code/provider
```

the IdP may reject the request or fail the callback flow.

Verification steps:

1. Check the exact URI registered at the IdP.
2. Inspect the URI the application actually sends (without logging authorization codes/tokens).
3. Check `scheme`, host, port, and context path behind the proxy.
4. Configure trusted proxy or public base URL according to your framework.
5. Check `SameSite`/`Secure` cookies since returning from an IdP can be a cross-site redirect or `POST`.
6. Ensure the callback request routes to an app/node able to verify `state` and session under your architecture.

Never "solve" `redirect_uri_mismatch` by allowing wildcard callback domains or disabling redirect checks at the IdP. Align **the valid public URL** across proxy, Tomcat, framework, and identity provider.

## 19. Session cookies also depend on accurate redirects

When browsers speak HTTPS to the proxy:

- `JSESSIONID; Secure` cookies are sent by browsers only over matching HTTPS connections.
- The proxy may send HTTP to Tomcat, provided the backend hop is secured per threat model.
- Tomcat must evaluate `request.isSecure()` accurately if cookie/framework settings depend on it.
- Cookie `Path` must match the public path visited by the browser; check accordingly if the proxy rewrites prefixes.
- Cookie `SameSite` must fit OAuth/OIDC, CSRF, and allowed cross-site flows.
- Logout must invalidate `HttpSession` server-side, not merely redirect the client.

Servlet deployment descriptor example for an app served exclusively over HTTPS:

```xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Depending on Tomcat version, `SameSite` can be set via Tomcat's `CookieProcessor` or framework configuration. This configures cookies—it does not fix `Location` headers.

A broken redirect to HTTP can prevent browsers from **sending `Secure` cookies** on that URL, causing lost logins or CSRF failures. Never "fix" this by turning off `Secure` in production; fix the URL and the container's HTTPS awareness.

## 20. Proxy changing public prefix: duplicated or dropped path bugs

Suppose the browser URL is:

```text
https://app.example.com/portal/orders
```

yet the proxy strips `/portal` before forwarding to Tomcat:

```text
http://tomcat.internal:8080/orders
```

If the application returns `Location: /orders/login`, the browser navigates to `https://app.example.com/orders/login`, **losing `/portal`**. Conversely, if the proxy adds `/portal` when rewriting `Location` while the app also prepends it, the URL becomes `/portal/portal/orders/login`.

Design options:

1. **Preserve the public path when proxying**, deploying the Context at the matching path to avoid rewrites.
2. **Configure a public context/prefix** in the app/framework and rewrite in only one designated layer.
3. If using `X-Forwarded-Prefix`, trust only values set by a controlled proxy and verify the framework actually honors that header.
4. If Nginx `proxy_redirect` or `Location` rewriting is necessary, write specific, tested rules instead of broad global host/path substitutions.

Tomcat's `RemoteIpValve` does not automatically turn `X-Forwarded-Prefix` into a public context path. That typically belongs to routing/app/framework design. Test paths with trailing slashes, encoded slashes, query strings, and canonical redirects.

## 21. Multiple hostnames and virtual hosts

A reverse proxy may serve:

```text
https://shop.example.com    -> Tomcat Host /shop
https://admin.example.com   -> Tomcat Host /admin
```

Here, pinning `proxyName="shop.example.com"` for **all** requests on one Connector will generate wrong redirects for `admin.example.com`. Likewise, pinning `Host app.example.com` in Nginx fits only that specific vhost.

For multiple domains:

- Split upstreams/Connectors when separate boundaries are needed.
- Or forward a **`Host` validated by proxy allowlisting** to Tomcat, configuring `RemoteIpValve`/virtual `Host` properly.
- Never turn `$http_host` or client headers into absolute redirects without validation.
- Review Tomcat `Host`/`Engine`/default host behavior, especially for unrecognized hostnames.
- Maintain per-domain canonical redirects and HTTP→HTTPS rules for every certified hostname.

Never allow a default server block to accept arbitrary hostnames and redirect to the attacker-supplied hostname. That creates host-header injection and can enable open redirects or password-reset poisoning.

## 22. Multiple proxy layers and load balancers

Requests can traverse several hops:

```mermaid
flowchart LR
    B[Browser HTTPS] --> C[CDN HTTPS]
    C --> L[Cloud LB HTTPS]
    L --> N[Ingress/Nginx HTTP]
    N --> T[Tomcat HTTP]
```

Which layer knows the original HTTPS? Which layer creates `X-Forwarded-Proto`? If every hop inspects **its own incoming hop protocol** and overwrites the same header, Tomcat may receive `http` despite the browser using HTTPS. Conversely, if the edge leaves client-forged headers intact, the container can falsely trust HTTPS.

A proper policy specifies:

1. Clients can reach only approved public entry points.
2. The CDN/LB at the first trust boundary **strips forged headers** and sets verified metadata.
3. Internal proxies preserve/pass original metadata per contract without accidentally overwriting it with internal HTTP.
4. Tomcat trusts an explicit list of peers rather than all private addresses by default.
5. Each hop logs protocol, `Host`, request ID, and proxy routing status.
6. If TLS is re-encrypted, distinguish backend-hop TLS from the public scheme.
7. Repeat tests end-to-end across all real layers rather than calling Tomcat directly and assuming public behavior.

You may use RFC `Forwarded` or `X-Forwarded-*` according to component capabilities; standardize on **one contract** and verify which format Tomcat and the framework actually consume. Never mix two inconsistent header chains.

## 23. Frameworks may process forwarding headers a second time

In Spring or similar frameworks, built-in features may also read `X-Forwarded-*`/`Forwarded` or build public URLs. If Tomcat already runs `RemoteIpValve` while the framework adds a forwarded-header filter, **double processing** can occur—for instance overwriting host/port from another source.

Principles:

- Designate which layer owns normalizing scheme/host/port.
- If using container-native configuration, know whether the framework honors container-modified request values.
- If using a framework filter, ensure headers arrive only from trusted proxies and avoid duplicate processing.
- When debugging, log Servlet request API values **after** all processing layers and record the config source.
- Retest when upgrading Spring/Tomcat/Ingress because defaults can change.

For example, Spring Boot provides forwarded-header properties varying by version; never copy a property from docs for a different version and assume it works. Aim for **one consistent public URL**, not as many rewrite layers as possible.

## 24. Host header injection and open redirects

Dangerous anti-pattern:

```java
// DO NOT use with an unverified Host from the client.
String target = "https://" + request.getHeader("Host") + "/login";
response.sendRedirect(target);
```

If an attacker controls `Host` or forwarded host, the server can emit a `Location` pointing to an unwanted domain. That creates an **open redirect**, corrupts email links, or aids phishing/auth spoofing.

Safer alternatives:

- Use a fixed public origin per environment or an allowlisted hostname mapping.
- Accept only valid `Host` values configured for virtual hosts at proxy and backend.
- For `returnUrl`/`next` parameters, prefer internal paths starting with a single `/`, rejecting network-path references `//...`, unknown schemes, and control characters.
- For external domain redirects, use per-use-case target allowlists and validate URLs after canonicalization.
- Never append uncontrolled query strings carrying tokens/session IDs into redirects or logs.

A header read by `RemoteIpValve` from a trusted proxy does not mean the hostname itself passed **business allowlisting**; those remain two separate controls.

## 25. HSTS does not replace accurate HTTPS metadata

HSTS instructs browsers to remember that a hostname must be visited over HTTPS. It can be set on Nginx public HTTPS:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

HSTS helps curb future HTTP visits after a browser receives the policy over HTTPS, but:

- It does not alter `request.getScheme()` inside Tomcat.
- It does not fix `Location` headers with wrong ports/hostnames/paths.
- It does not encrypt proxy → Tomcat traffic.
- Not all non-browser clients/API consumers obey HSTS like browsers.
- Planning is required before enabling long-lived `includeSubDomains` or `preload`.

Never treat enabling HSTS as a cure for redirect loops. Fix the container/proxy disagreement about the public URL.

## 26. Direct verification with `curl`

In staging or endpoints you manage, observe status codes and `Location`:

```bash
# Public HTTP must redirect to HTTPS with the right hostname/port/path.
curl --silent --show-error --head \
  http://app.example.com/orders

# Check application/container redirects over HTTPS.
curl --silent --show-error --dump-header - --output /dev/null \
  https://app.example.com/orders

# Follow a bounded redirect chain to detect loops.
curl --silent --show-error --location --max-redirs 5 \
  --output /dev/null \
  --write-out 'final=%{url_effective} status=%{http_code} redirects=%{num_redirects}\n' \
  https://app.example.com/orders/login
```

Applications may handle `HEAD` differently from `GET`; to test real HTML page redirects, use `GET` and discard only the body on the client as in the second `--dump-header` command. Never use `curl --insecure` just to "make tests pass"; fix certificates/chains if TLS verification fails.

Values to verify:

- `Location` uses HTTPS and an approved hostname only.
- No internal ports `8080` or `8443` appear when the public port is `443`.
- No loop occurs within a few hops.
- Path/context root matches the public URL.
- Query string, encoding, and session behavior are sound.
- Request IDs/logs show whether 3xx came from the proxy or the application.

## 27. Staging diagnostic Servlet endpoint

You can add a test-only endpoint protected by network/role to observe how Tomcat sees requests:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/request-info")
public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("contextPath=" + request.getContextPath());
        response.getWriter().println("remoteAddr=" + request.getRemoteAddr());
    }
}
```

Expected output after traversing an HTTPS proxy from a browser:

```text
scheme=https
secure=true
host=app.example.com
port=443
contextPath=/orders
remoteAddr=<proxy-verified address>
```

`remoteAddr` is the address verified under proxy policy, not blind trust in any `X-Forwarded-For` chain. Never output `Authorization`, `Cookie`, or session IDs from the endpoint. Remove it after testing and never expose it to the Internet.

## 28. Testing header spoofing without expanding risk

Test in **authorized staging**, never unauthorized production. Test plan:

1. Send a normal request through the HTTPS proxy and record scheme/host/port from the diagnostic endpoint.
2. Add an `X-Forwarded-Proto` header contradicting the real protocol; verify the proxy overwrites it.
3. Send an un-allowlisted `X-Forwarded-Host`; verify the request is rejected or the server hostname remains the approved value.
4. Connect using an unconfigured hostname; check that the vhost/default server responds safely without redirecting to the forged host.
5. Test URLs with query strings, encoded slashes, and trailing slashes across proxies; confirm paths are not duplicated.
6. With multiple load-balanced nodes, confirm every node returns the same scheme/host/port and none emits an internal `Location`.
7. Confirm access logs and audits do not store `JSESSIONID`/tokens.

This tests **trust boundaries and consistency**. You do not need to send destructive payloads or access other users' data to verify safe redirect behavior.

## 29. Load balancing and redirects across multiple Tomcat nodes

Suppose two Tomcat instances sit behind a load balancer:

```mermaid
flowchart TD
    B[Browser HTTPS] --> LB[Load Balancer TLS termination]
    LB --> A[Tomcat A HTTP :8080]
    LB --> C[Tomcat B HTTP :8080]
    A --> WA[WAR /orders]
    C --> WC[WAR /orders]
```

If node A has `proxyName="app.example.com"` configured while node B was missed, users will experience **intermittent redirect errors** depending on which node handles the request. Standardize across nodes:

- Connectors and `RemoteIpValve` on every node.
- Host/context path and application version.
- Headers the LB sends to each backend.
- Public scheme/port applied uniformly.
- Health checks and readiness to eject misconfigured nodes from the pool.
- Session affinity/replication if the app depends on `HttpSession`.

Sticky sessions keep a session trending toward the same node; they **do not fix** wrong redirects on that node. Redirecting to an internal hostname or switching hosts can also break cookie `Domain`/`Path` and routing affinity.

## 30. Troubleshooting: symptom table

| Symptom | Possible cause | What to check |
|---|---|---|
| `Location: http://...` despite browser HTTPS | Tomcat sees backend HTTP protocol | `RemoteIpValve`, `X-Forwarded-Proto`, `isSecure()` |
| `Location` contains `:8080`/`:8443` | Tomcat uses backend port or mismatched `redirectPort` | `getServerPort()`, `proxyPort`, `httpsServerPort`, security constraints |
| Infinite redirect loop | Tomcat believes public request is still HTTP | `Location` chain, proxy policy, `isSecure()` |
| Redirect to `tomcat-01.internal` | Internal host used when building absolute URL | `Host` forwarding, `proxyName`, public base URL |
| Redirect drops `/portal` | Proxy rewrites prefix but app doesn't know public base path | Context path, proxy route, `Location` rewrite |
| URL becomes `/portal/portal/...` | Both proxy and app prepend prefix | Ensure exactly one layer owns rewriting |
| OIDC `redirect_uri_mismatch` | Wrong callback scheme/host/port | URI registered at IdP, trusted proxy, base URL |
| Session lost after login | Wrong cookie `Secure`/`SameSite`/`Path` or host switch | Browser DevTools, `Set-Cookie`, and redirect chain |
| Intermittent failure by node | LB routes to node with differing Connector/Valve config | Node ID, deployed config, and access logs |
| Forged header changes redirect | Proxy trusts client `Host`/`X-Forwarded-Host` | Edge normalization, allowlist, and network trust |
| Direct backend access still reports secure | Connector hardcodes `secure=true` while backend is public | Bind address, firewall, topology, and ACLs |
| HSTS enabled yet redirects still wrong | HSTS does not fix `Location`/container metadata | Inspect real scheme/port inside Tomcat |
| `curl -I` succeeds yet browser fails | `HEAD`/`GET`/`POST` or OAuth callbacks take different paths | Test exact method, cookies, and query strings |
| App creates right redirect yet proxy alters it | Proxy `Location` rewrite rule is wrong | Nginx `proxy_redirect`/gateway rewrite config |

When debugging, record timestamp, node, public hostname, initial URL, every 3xx response, and build ID. Never rely solely on one layer's logs; trace sequentially across **client → edge → proxy → Tomcat → application**.

## 31. Safe production remediation plan

A controlled change process:

1. **Measure baseline:** record redirect counts, 4xx, OIDC errors, failed login rate, and p95 latency.
2. **Snapshot config without secrets:** record Connectors, Hosts/Valves, proxy headers, public routes, and software versions.
3. **Choose the authoritative source:** decide whether the proxy or a single trusted request-transformation layer owns scheme/host/port.
4. **Fix in staging:** test trailing-slash redirects, Servlet redirects, login/logout, OAuth callbacks, and multiple hostnames.
5. **Test spoofing/unknown Host** to verify no Host-injection vulnerability is introduced.
6. **Roll out per node:** drain node from load balancer, apply config, restart/reload needed components, verify health, then return to pool.
7. **Monitor:** watch redirect chains, 302/307/308 rates, session errors, and TLS post-rollout.
8. **Rollback:** retain verified config; avoid caching permanent redirects prematurely right after domain/path changes.
9. **Standardize:** store config in IaC/config management so nodes cannot drift.

Updating `server.xml`/Valves may require restarting the affected component depending on how Tomcat applies config; do not assume a Servlet reload refreshes Connector/Engine settings. When changing Nginx, validate syntax, reload gracefully, and retain rollback config.

## 32. Lab: reproducing a redirect loop and fixing the right layer

**Objective:** observe the mismatch between backend HTTP and public HTTPS, then fix it with a trusted configuration.

1. Set up staging Tomcat with `/orders` WAR exposing `/login` and `/internal/request-info`, using no real data.
2. Put Nginx HTTPS `443` in front of Tomcat HTTP `8080`; restrict Tomcat to loopback.
3. Temporarily omit `RemoteIpValve`; observe `scheme`/`secure`/`port` on the test endpoint.
4. Visit `/orders` without trailing slash and an endpoint calling `sendRedirect`; record wrong `Location` headers.
5. Use a `CONFIDENTIAL` security constraint in a lab app if you want to observe an HTTP↔HTTPS loop; **never modify production apps for this**.
6. Configure Nginx to overwrite `X-Forwarded-Proto: https` and public `Host`; enable `RemoteIpValve` trusting loopback only.
7. Repeat requests and verify `scheme=https`, `secure=true`, port `443`, public hostname, and accurate `Location`.
8. Check HTTP→HTTPS at the proxy and confirm redirect chains terminate in finite steps.
9. Send spoofed headers on the staging network; confirm the proxy prevents clients from altering trusted scheme/host.
10. With two Tomcat nodes, toggle each node off/on in turn to verify identical behavior.
11. Remove diagnostic endpoints, clean up lab settings, and save valid assertions as regression tests.

Note: a single `sendRedirect` might not reproduce the bug if the container emits a relative `Location`; test multiple paths including context-root redirects, security constraints, and framework-built absolute URLs for thorough verification.

## 33. Production checklist

- [ ] Accurate diagram exists of TLS termination point and every hop from browser to Tomcat.
- [ ] Nginx/LB enforces HTTP→HTTPS on approved public hostnames.
- [ ] Tomcat backend accepts traffic only from trusted proxies; bypass is blocked.
- [ ] Proxy strips/overwrites forged client forwarded headers.
- [ ] `RemoteIpValve` or Connector metadata chosen consistently; no double processing.
- [ ] `getScheme()` and `isSecure()` are accurate when browsers use HTTPS.
- [ ] `getServerName()` and `getServerPort()` reflect public host/port without leaking backend details.
- [ ] `Location` headers from container, Servlets, and frameworks produce accurate URLs.
- [ ] `redirectPort`/`CONFIDENTIAL` does not cause redirect loops behind proxy offloading.
- [ ] Tested `/context` and `/context/`, login/logout flows, and deep links.
- [ ] If the proxy rewrites prefixes, redirects add/strip prefixes in only one controlled place.
- [ ] Absolute URLs use a public base URL or trusted host mapping, never unverified hosts.
- [ ] OAuth/OIDC `redirect_uri` matches registration and cookies travel properly across redirects.
- [ ] `JSESSIONID` cookies carry appropriate `Secure`/`HttpOnly`/`SameSite`/`Path`.
- [ ] Uses `303` where suited for Post/Redirect/Get; picks `307`/`308` deliberately.
- [ ] HSTS applied at HTTPS endpoints with clear domain policy.
- [ ] Multiple hostnames, nodes, and proxy hops produce consistent outcomes.
- [ ] No Host header injection or unapproved open-redirect targets exist.
- [ ] Monitoring tracks 3xx, `Location`, loops, login failures, and post-release health.
- [ ] Configs and tests stored in release workflows with rollback plans.

## 34. Self-check questions

1. Why can a browser visit HTTPS while Tomcat sees `request.getScheme()="http"`?
2. How does a `Location` header with the wrong scheme or port impact users?
3. Which layer should own HTTP→HTTPS redirects for a public endpoint behind Nginx?
4. Which headers does `RemoteIpValve` read to infer protocol/IP from a proxy?
5. Why should you restrict `internalProxies` and distrust client-sent `X-Forwarded-Proto`?
6. Distinguish `proxyName`, `proxyPort`, `scheme`, `secure` from `redirectPort`.
7. Explain the root cause of an HTTPS→proxy→HTTP Tomcat→HTTPS redirect loop.
8. Why can Tomcat redirect `/orders` to `/orders/` even when no Servlet calls `sendRedirect`?
9. When is a relative `Location` helpful, and when is a public absolute URL required?
10. Why is `//evil.example` dangerous if used directly as a redirect target?
11. How does choosing `303` after `POST` differ from `307`/`308`?
12. Why does OAuth/OIDC often expose wrong scheme/port bugs via `redirect_uri_mismatch`?
13. The proxy rewrites `/portal/orders` to `/orders`: how must redirect paths be handled?
14. In a CDN → LB → Ingress → Tomcat chain, who is responsible for protecting forwarded headers?
15. How do you verify all load-balanced nodes produce identical redirect behavior?
16. Why do HSTS and `Secure` cookies not automatically cure redirect loops or plaintext backend traffic?

## 35. Conclusion

When TLS terminates at a reverse proxy, **the public URL is HTTPS while the Tomcat Connector may be receiving HTTP**. Unless request scheme, hostname, port, and path are normalized accurately, Tomcat or the application can emit broken `Location` headers, expose internal ports, trigger redirect loops, break OAuth, and lose sessions. The durable fix is **choosing one public layer to enforce HTTPS**, restricting backend connectivity, feeding Tomcat metadata from **trusted proxies** via `RemoteIpValve` or static Connector config where appropriate, and managing hosts/paths from verified config sources. Then test container redirects, Servlets, frameworks, callbacks, and every node over the real user HTTPS path. A proper redirect is not just a `302` status—it is **a safe, consistent destination URL that works accurately across every proxy layer**.
